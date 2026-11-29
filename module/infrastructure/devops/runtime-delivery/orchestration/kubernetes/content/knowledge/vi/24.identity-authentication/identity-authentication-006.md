# Kiểm soát tự động gắn token khi Pod không cần gọi API

Không phải mọi ứng dụng chạy trong Kubernetes đều cần tự gọi **Kubernetes API server**. Một HTTP server chỉ nhận request qua Service, một worker đọc message từ queue hay một Job xử lý file trong PVC thường chỉ cần mạng, cấu hình và dữ liệu nghiệp vụ. Tuy nhiên, Pod thường được gắn một **ServiceAccount**, và nếu không có cấu hình hạn chế, Kubernetes có thể **tự động mount thông tin xác thực của ServiceAccount** vào container.

Token này là **credential có thể dùng để chứng minh danh tính workload trước Kubernetes API**; nó không phải file cấu hình vô hại. Nếu ứng dụng bị khai thác lỗ hổng đọc file, lệnh thực thi từ xa hoặc một thư viện không tin cậy, credential tự động mount có thể trở thành mục tiêu bị lấy cắp. Dù các token hiện đại thường có thời hạn, audience và binding theo Pod, **giảm phát hành credential không cần thiết vẫn là một lớp phòng vệ quan trọng**.

Kubernetes cho phép kiểm soát hành vi mặc định bằng `automountServiceAccountToken: false` ở **ServiceAccount** hoặc **Pod**. Điều này phù hợp nguyên tắc **least privilege**: ứng dụng không cần gọi Kubernetes API thì không nên tự nhận một token để gọi API.

Bài học thuộc chương **Danh tính và xác thực** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong phạm vi mô-đun này, người học nắm cơ chế điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn và vận hành an toàn**. Trọng tâm bài này là **quyết định khi nào không cần token, cấu hình đúng tầng và xác minh không rò rỉ credential**.

**Sau bài học, bạn có thể:**

- Phân biệt **ServiceAccount**, **ServiceAccount token**, **authentication**, **authorization/RBAC** và quyền của node/kubelet.
- Giải thích vì sao Pod không gọi API vẫn có thể được gắn token nếu giữ cấu hình mặc định.
- Cấu hình `automountServiceAccountToken: false` trên Pod, Deployment, StatefulSet, Job, CronJob hoặc ServiceAccount; biết **cấu hình Pod được ưu tiên** khi cả hai bên đều khai báo.
- Nhận diện projected ServiceAccount token, đường mount phổ biến và những file hỗ trợ như namespace/CA, **không cần xem hoặc sao chép token**.
- Hiểu token ngắn hạn được cấp qua **TokenRequest**, có audience, thời hạn và được kubelet gia hạn; phân biệt với Secret-based token cũ.
- Nêu được những chức năng **vẫn hoạt động** khi tắt automount, và các tính năng/API client/identity integration **có thể bị ảnh hưởng**.
- Thực hành ba tình huống trong namespace lab: **Pod tắt trực tiếp**, **Pod kế thừa ServiceAccount đã tắt** và **Pod bật rõ ràng để minh họa thứ tự ưu tiên**.
- Thiết kế guardrails qua RBAC, admission, GitOps và NetworkPolicy; xử lý lỗi thiếu credential mà không bật quyền rộng tùy tiện.

## 1. ServiceAccount là danh tính gì?

**ServiceAccount** là tài nguyên Kubernetes có namespace, dùng để gán danh tính cho tiến trình/workload tương tác với Kubernetes API. Một Pod chỉ tham chiếu **ServiceAccount trong cùng namespace** bằng `spec.serviceAccountName`. Nếu không chỉ rõ, Pod thông thường sử dụng ServiceAccount tên `default` của namespace.

Ví dụ Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-demo
  namespace: shop
spec:
  serviceAccountName: web-runtime
  containers:
    - name: web
      image: nginx:stable-alpine
```

Ở đây `web-runtime` là **tên ServiceAccount**, không phải tên một Kubernetes user đăng nhập bằng `kubectl`. Pod phải được tạo trong namespace có ServiceAccount phù hợp; ServiceAccount thuộc namespace `shop` khác với một ServiceAccount cùng tên trong `billing`.

### 1.1. Ba khái niệm thường bị trộn lẫn

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Identity** | Ai đang gửi request? | `system:serviceaccount:shop:web-runtime` |
| **Authentication** | API server có tin credential chứng minh identity này không? | Xác minh bearer token được gửi đến API |
| **Authorization** | Identity đã xác thực có được làm thao tác cụ thể không? | RBAC cho phép `get configmaps` trong namespace `shop` |

Một ServiceAccount được tạo ra **không tự trở thành quyền cluster-admin**. Quyền thực tế phụ thuộc Role/ClusterRole, bindings và các cơ chế authorization/admission của cluster. Nhưng một token **dù có quyền hạn hạn chế** vẫn là credential đáng bảo vệ: nó có thể dùng để gọi API với những quyền hiện có, có thể bị lợi dụng trong tương lai nếu quyền của ServiceAccount được mở rộng.

### 1.2. Luồng Pod dùng token để gọi Kubernetes API

```mermaid
flowchart LR
    P["Pod / API client"] -->|"Bearer token"| A["Kubernetes API server"]
    A --> AUTHN["Authentication: token hợp lệ?"]
    AUTHN --> AUTHZ["Authorization: RBAC / authorizer"]
    AUTHZ --> ADMIT["Admission (khi áp dụng)"]
    ADMIT --> OBJ["Đọc hoặc thay đổi tài nguyên API"]
    SA["ServiceAccount trong namespace"] -. "Identity của token" .-> AUTHN
    K["Kubelet / TokenRequest"] -. "Cấp và làm mới projected token" .-> P
```

**Không phải request nào cũng đi qua admission theo cùng cách.** Sơ đồ mô tả logic tổng quát: API server xác thực danh tính, kiểm tra quyền và áp các bước liên quan trước khi xử lý request. Điểm quan trọng là **token chỉ là phương tiện xác thực**, không phải chính sách quyền thay cho RBAC.

### 1.3. Pod không cần token để tồn tại trong cluster

Khi Pod được lên lịch và chạy, kubelet giao tiếp với API server bằng **danh tính và credential riêng của node/kubelet**, không cần tiến trình ứng dụng đọc ServiceAccount token của nó. Các controller quản lý Deployment, ReplicaSet, Job hay StatefulSet cũng dùng quyền của **chính controller**, không yêu cầu ứng dụng có token.

Vì vậy, **tắt tự động mount token không chặn kubelet tạo/chạy Pod**, không ngăn Service route tới Pod, không làm Kubernetes ngừng reconciliation và không tự động chặn DNS discovery.

## 2. Vì sao Kubernetes mặc định có thể tự mount token?

Kubernetes có nhiều workload **thực sự cần gọi API**, ví dụ:

- Controller/operator đọc và cập nhật Kubernetes objects.
- Ứng dụng dùng leader election qua `Lease` trong Kubernetes API.
- Job cập nhật `ConfigMap`, `Job` status hoặc custom resource theo thiết kế.
- Agent thu thập topology/Pod metadata qua Kubernetes API thay vì chỉ dùng Downward API.
- Thư viện chạy in-cluster tự phát hiện API endpoint và đọc token từ đường dẫn tiêu chuẩn.

Để hỗ trợ những ứng dụng này, Kubernetes có cơ chế tự động đưa credential vào Pod khi được phép bởi cấu hình ServiceAccount/Pod.

### 2.1. Đường mount phổ biến

Trong nhiều cluster, token được nhìn thấy ở:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
```

Cùng thư mục có thể chứa:

```text
/var/run/secrets/kubernetes.io/serviceaccount/
├── token        # Bearer token của ServiceAccount
├── ca.crt       # CA bundle để xác minh API server, nếu được cấu hình
└── namespace    # Namespace của Pod
```

**Đây là đường dẫn phổ biến của automount**, không phải cam kết mọi cluster, mọi mutating webhook hoặc mọi ứng dụng dùng chính xác mount này. Một ứng dụng có thể mount token thủ công ở đường khác. Khi kiểm chứng, phải xem **Pod spec đã được admission tạo ra**, không chỉ thử một đường dẫn rồi tuyên bố “Pod không có credential”.

### 2.2. Token hiện đại thường nằm trong projected volume

Pod có automount bật thường được admission/kubelet cấu hình một volume `projected` chứa nguồn `serviceAccountToken` và các dữ liệu hỗ trợ.

Ví dụ **minh họa dạng volume do Kubernetes có thể sinh**, không nên tự apply như manifest quản trị:

```yaml
volumes:
  - name: kube-api-access-example
    projected:
      sources:
        - serviceAccountToken:
            path: token
            expirationSeconds: 3600
        - configMap:
            name: kube-root-ca.crt
            items:
              - key: ca.crt
                path: ca.crt
        - downwardAPI:
            items:
              - path: namespace
                fieldRef:
                  fieldPath: metadata.namespace
```

Tên volume, audience, thời hạn, nguồn CA và cách projection **có thể thay đổi theo cấu hình/phiên bản**. Điểm cốt lõi: token là **credential dạng file được mount vào container**, không chỉ là một trường metadata trong Pod.

### 2.3. Cơ chế TokenRequest và token có thời hạn

Với projected ServiceAccount token hiện đại:

1. Kubelet yêu cầu token phù hợp cho ServiceAccount/Pod qua cơ chế **TokenRequest**.
2. Token có thông tin identity, thời hạn và **audience** dành cho bên nhận.
3. Kubelet quản lý việc **làm mới token** trước khi hết hạn theo cơ chế hỗ trợ.
4. Ứng dụng/API client đọc token để gửi request; khi token được rotate, client cần có cơ chế **đọc lại hoặc reload credential** phù hợp.
5. Khi Pod/ServiceAccount bị xóa hoặc token hết hạn, khả năng xác thực bị ảnh hưởng theo quy tắc xác minh token và trạng thái object.

Không cố diễn giải token ngắn hạn là “an toàn để lộ ra ngoài”: token còn hiệu lực **vẫn có thể bị sử dụng trái phép** trong phạm vi audience và quyền tương ứng.

### 2.4. Token cũ dạng Secret khác projected token

Các cluster Kubernetes cũ có thể từng tạo **long-lived ServiceAccount token Secrets** tự động. Những phiên bản Kubernetes hiện đại **không còn mặc định tự tạo long-lived token Secret cho mọi ServiceAccount theo hành vi cũ**; projected tokens được ưu tiên cho Pod.

Khi audit:

- Không suy ra “không có Secret token” nghĩa là Pod **không có token**: projected token có thể vẫn tồn tại.
- Không suy ra mọi token đều short-lived nếu tổ chức vẫn tạo Secret-based token thủ công hoặc có tích hợp cũ.
- Không tạo long-lived token Secret chỉ để sửa lỗi một ứng dụng không đọc được token tự động.
- Không dùng `kubectl get secrets -o yaml` rồi chia sẻ output vào ticket vì có thể chứa credential.

## 3. `automountServiceAccountToken` ở Pod và ServiceAccount

Trường `automountServiceAccountToken` có thể được đặt tại **hai vị trí**.

### 3.1. Trên ServiceAccount

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-api-runtime
  namespace: shop
automountServiceAccountToken: false
```

Cấu hình này làm cho những Pod dùng ServiceAccount `no-api-runtime` **không tự động nhận token**, trừ khi Pod khai báo override rõ ràng.

Nó phù hợp khi nhiều workload trong namespace dùng chung một ServiceAccount và **không cần gọi Kubernetes API**. Tuy nhiên, với yêu cầu isolation tốt, nên tạo **ServiceAccount riêng cho từng ứng dụng hoặc nhóm ứng dụng có cùng nhu cầu quyền**, thay vì gom mọi workload vào một danh tính chung quá rộng.

### 3.2. Trên Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: shop
spec:
  serviceAccountName: no-api-runtime
  automountServiceAccountToken: false
  containers:
    - name: app
      image: nginx:stable-alpine
```

Trường ở **Pod spec** áp dụng trực tiếp cho Pod đó. Đối với Deployment, trường tương đương nằm bên trong `spec.template.spec`, **không phải** tại `Deployment.spec`.

### 3.3. Quy tắc ưu tiên: Pod thắng ServiceAccount

| Pod `automountServiceAccountToken` | ServiceAccount `automountServiceAccountToken` | Kết quả tự động mount dự kiến |
| --- | --- | --- |
| `false` | `true` | **Không tự động mount** |
| `false` | `false` | **Không tự động mount** |
| `false` | Không khai báo | **Không tự động mount** |
| `true` | `false` | **Tự động mount**, do Pod override |
| `true` | `true` | **Tự động mount** |
| `true` | Không khai báo | **Tự động mount** |
| Không khai báo | `false` | **Không tự động mount** |
| Không khai báo | `true` | **Tự động mount** |
| Không khai báo | Không khai báo | **Thường tự động mount theo mặc định** |

Đây là thứ tự ưu tiên **ở mức cấu hình chuẩn**. Admission policy hoặc mutating webhook riêng của tổ chức có thể thêm/hạn chế những mount khác, và vẫn cần kiểm tra trạng thái **Pod sau admission**.

**Điểm dễ nhầm nhất:** bật `automountServiceAccountToken: false` trên ServiceAccount **không khóa được** một Pod có `automountServiceAccountToken: true`. Nếu tổ chức yêu cầu không mount token cho workload không gọi API, cần kết hợp **review Pod template, admission policy, quyền tạo Pod và quyền sửa ServiceAccount**.

### 3.4. Khi không ghi `serviceAccountName`

Ví dụ:

```yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sleep", "3600"]
```

Pod vẫn có thể dùng **ServiceAccount `default`** của namespace làm danh tính được khai báo/được mặc định hóa, nhưng **không tự mount token** nhờ trường ở Pod.

Điều này không biến Pod thành “không có ServiceAccount” hoặc “không có danh tính Kubernetes”. Nó chỉ hạn chế **hành vi tự động cấp credential vào filesystem của workload**.

## 4. Khi nào ứng dụng không cần token?

Hãy khảo sát **hành vi thật của tất cả container** trong Pod, không chỉ container chính.

### 4.1. Các workload thường không cần Kubernetes API

| Loại workload | Cách nó hoạt động | Có cần Pod ServiceAccount token không? |
| --- | --- | --- |
| HTTP API stateless | Nhận traffic qua Service/Ingress/Gateway; gọi database/queue qua DNS | **Thường không** |
| Web frontend | Phục vụ trang/file, truy cập backend qua HTTP | **Thường không** |
| Consumer queue | Đọc message từ Kafka/RabbitMQ/cloud queue bằng credential riêng | **Thường không** |
| Batch processor | Đọc PVC/object storage, xử lý và xuất kết quả | **Thường không** |
| CronJob gửi báo cáo | Chạy theo lịch controller, gọi mail/API nghiệp vụ | **Thường không** |
| Database application | Chạy storage engine, phục vụ SQL/TCP | **Thường không** nếu không điều khiển Kubernetes API |
| Sidecar log/metrics | Đọc log/metrics qua filesystem/HTTP nội bộ | **Tùy**: một số agent cần API discovery |
| Controller/operator | Watch/create/patch Kubernetes resources | **Thường cần**, nhưng phải có ServiceAccount riêng + RBAC tối thiểu |
| Leader election qua Lease | Gọi API để create/update `Lease` | **Cần một cơ chế xác thực API phù hợp** |
| App dùng InClusterConfig/client-go | Thư viện đọc API endpoint/token/CA | **Cần token hoặc cơ chế auth thay thế** |

**Đừng đặt `false` chỉ vì image là NGINX/Python/Java.** Một sidecar injected, agent tự discovery hoặc thư viện trong ứng dụng có thể gọi API ngầm. Cần kiểm kê runtime, startup scripts, sidecars và dependency của cả Pod.

### 4.2. Những thứ vẫn hoạt động khi tắt automount

- Pod được scheduler đặt lên node và kubelet khởi động container.
- Deployment, ReplicaSet, StatefulSet, Job, CronJob controllers vẫn tạo/điều chỉnh Pod theo quyền riêng của controller.
- Pod vẫn có thể đọc DNS của Service và giao tiếp với backend nếu **NetworkPolicy/CNI** cho phép.
- Readiness/liveness/startup probes vẫn được kubelet xử lý theo cơ chế của nó.
- Container vẫn có thể đọc **ConfigMap/Secret/projected volume được khai báo riêng** theo policy cluster.
- Pod vẫn có thể dùng PVC, `emptyDir` và các volume khác khi đủ điều kiện.
- Kubelet vẫn có thể pull image từ registry dựa trên Pod/ServiceAccount `imagePullSecrets` hoặc cơ chế đăng nhập registry được cấu hình.
- Autoscaler và Service/EndpointSlice vẫn theo dõi trạng thái workload mà không cần process ứng dụng cầm token.

**Tắt ServiceAccount token automount không đồng nghĩa tắt Kubernetes networking, storage, DNS, image pull hoặc node-side orchestration.**

### 4.3. Điều gì có thể bị ảnh hưởng?

- Ứng dụng gọi `https://kubernetes.default.svc` bằng Kubernetes in-cluster client.
- SDK tự đọc `/var/run/secrets/kubernetes.io/serviceaccount/token` hoặc `ca.crt`.
- Operator/sidecar đọc ConfigMap, Pod, Namespace, Lease, CustomResource qua API.
- Một số cơ chế **workload identity của cloud/provider** sử dụng projected ServiceAccount token làm bằng chứng danh tính để đổi lấy cloud credential.
- External secrets/identity agent hoặc service mesh có cơ chế token projection riêng.
- Một số hệ thống chứng thực liên kết danh tính Pod với một token có audience chuyên dụng.

Những tích hợp cloud identity **không nhất thiết gọi Kubernetes API trực tiếp** nhưng vẫn **cần projected token làm đầu vào**, tùy nhà cung cấp. Vì vậy câu hỏi đúng không chỉ là “app có gọi Kubernetes API không?” mà còn là **“có cơ chế nào trong Pod cần ServiceAccount token để xác thực với hệ thống khác không?”**

## 5. Vì sao bỏ token không cần thiết giúp giảm rủi ro?

### 5.1. Token là bearer credential

Bearer token mang ý nghĩa: ai có token hợp lệ trong ngữ cảnh xác minh phù hợp có thể dùng nó để chứng minh danh tính được token đại diện. Nếu kẻ tấn công đọc được token từ filesystem container, mức độ ảnh hưởng phụ thuộc:

- Token có còn hiệu lực không?
- Token chấp nhận audience nào?
- ServiceAccount đang được bind quyền RBAC gì?
- API endpoint/đường mạng có thể truy cập được không?
- Credential đã bị thu hồi/hết hạn hay chưa?

Mặc dù token thường được mount ở chế độ **read-only**, tiến trình có quyền đọc file vẫn có thể **sao chép nội dung**. `readOnly: true` và `readOnlyRootFilesystem: true` không ngăn đọc credential.

### 5.2. Minh họa threat model

```mermaid
flowchart TD
    BUG["Ứng dụng có lỗi đọc file / RCE"] --> FS["Process đọc filesystem container"]
    FS --> TOK{"Có token tự mount?"}
    TOK -- "Có" --> EX["Kẻ tấn công có thêm bearer credential"]
    EX --> API["Có thể thử gọi API trong phạm vi audience/RBAC/network"]
    TOK -- "Không" --> LESS["Đường lấy credential mặc định này không tồn tại"]
    LESS --> OTHER["Vẫn phải xét Secret, cloud credential, IAM, NetworkPolicy"]
```

**Không tự mount token làm giảm một đường lấy credential**, chứ không phải xóa mọi rủi ro của ứng dụng. Một Pod có credential khác, mount Secret nhạy cảm hoặc có quyền đặc biệt vẫn có thể bị khai thác theo cách khác.

### 5.3. Một ServiceAccount có quyền thấp vẫn đáng bảo vệ

Không nên lý luận rằng “ServiceAccount mặc định không có role nên cứ mount cũng không sao”. Một số nguy cơ:

1. Cluster có thể có quyền discovery hoặc quyền được thêm bởi bindings sau này.
2. Có môi trường đã bind role rộng cho ServiceAccount chung mà đội ứng dụng không biết.
3. Credential có thể được dùng như danh tính cho một dịch vụ ngoài Kubernetes tin tưởng issuer/audience phù hợp.
4. Token lộ làm tăng bề mặt điều tra, rotation, audit và incident response.
5. Tập tin token tồn tại trong mọi container đủ quyền mount có thể tăng đường đọc credential từ sidecar/extension không cần thiết.

Mô hình tốt là **không cấp token khi không cần**, đồng thời **không gán quyền RBAC ngoài nhu cầu** cho ServiceAccount được sử dụng.

### 5.4. Khi token không mount, ứng dụng vẫn có thể bị gọi API?

Một Pod có thể:

- Sử dụng credential được truyền qua biến môi trường/Secret khác.
- Tự thực hiện TokenRequest nếu được cấp credential/ủy quyền phù hợp qua cơ chế khác.
- Nhận token được **project thủ công** qua `volumes[].projected.sources[].serviceAccountToken`.
- Lấy một credential từ cloud identity/workload identity provider.

Do đó `automountServiceAccountToken: false` **không phải tường lửa API**, không phải một lệnh cấm toàn bộ authentication và không ngăn manifest được phép **explicitly project token** theo cấu hình khác. Nó chỉ kiểm soát **automount mặc định**.

## 6. Cấu hình đúng tầng trong các workload controller

Nhiều ứng dụng không tạo Pod trực tiếp; chúng tạo Deployment, StatefulSet, DaemonSet, Job hoặc CronJob, rồi controller tạo Pod từ `PodTemplateSpec`.

### 6.1. Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      serviceAccountName: order-api-runtime
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/shop/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
```

Manifest này minh họa **vị trí đúng của trường**. Image là placeholder, không giả định tồn tại trên registry thật.

**Đúng:** `spec.template.spec.automountServiceAccountToken`.

**Sai:** đặt `automountServiceAccountToken` trực tiếp ở `Deployment.spec` và kỳ vọng field được Kubernetes xử lý.

### 6.2. StatefulSet

```yaml
# Mảnh StatefulSet.spec, chưa phải object đầy đủ
template:
  spec:
    serviceAccountName: db-runtime
    automountServiceAccountToken: false
    containers:
      - name: database
        image: registry.example.com/db/runtime:1.0.0
```

StatefulSet quản lý Pod theo ordinal và có thể tạo PVC theo `volumeClaimTemplates`, nhưng database engine vẫn **không cần ServiceAccount token mặc định** nếu nó chỉ đọc/ghi dữ liệu và phục vụ TCP. Nếu operator/sidecar bên trong Pod gọi Kubernetes API, phải đánh giá trường hợp riêng.

### 6.3. DaemonSet

```yaml
# Mảnh DaemonSet.spec
template:
  spec:
    serviceAccountName: node-agent
    automountServiceAccountToken: false
```

DaemonSet chạy trên nhiều node, nên token tự mount trong node agent không cần API sẽ mở rộng bề mặt credential trên **nhiều node**. Tuy nhiên không mặc định tắt với agent thật sự phải list/watch Pods hoặc Nodes; trước hết cần kiểm kê API calls.

### 6.4. Job

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: transform-data
  namespace: shop
spec:
  template:
    spec:
      serviceAccountName: batch-runtime
      automountServiceAccountToken: false
      restartPolicy: Never
      containers:
        - name: transformer
          image: registry.example.com/shop/transformer:1.0.0
```

Job controller không cần container bên trong Job có Kubernetes API token để đánh dấu trạng thái `Succeeded` hay retry Job. Những việc đó thuộc control plane/kubelet. Nếu container cần cập nhật resource API theo nghiệp vụ, xử lý như workload có quyền API thực sự.

### 6.5. CronJob

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-report
  namespace: shop
spec:
  schedule: "0 2 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          serviceAccountName: report-runtime
          automountServiceAccountToken: false
          restartPolicy: Never
          containers:
            - name: report
              image: registry.example.com/shop/report:1.0.0
```

**Đường dẫn chính xác:** `CronJob.spec.jobTemplate.spec.template.spec.automountServiceAccountToken`. Đừng đặt field dưới `CronJob.spec` hay `jobTemplate.spec` trực tiếp.

### 6.6. Điểm chung: thay Pod template là thay revision

Khi sửa Pod template của Deployment, Kubernetes thường tạo ReplicaSet mới và rollout Pod. Với StatefulSet/DaemonSet/Job/CronJob, thời điểm Pod mới nhận cấu hình còn phụ thuộc controller và chiến lược update.

**Không trông chờ việc sửa ServiceAccount automount tự động xóa token đang mount trong mọi Pod đang chạy.** Để bảo đảm cấu hình mong muốn, cần kiểm tra Pod hiện hữu, thay Pod qua quy trình rollout được phê duyệt và xác nhận sau khi admission tạo Pod mới.

## 7. Phân biệt token automount và các nguồn credential khác

Đây là nguyên nhân nhiều nhóm tưởng đã “tắt toàn bộ quyền truy cập” nhưng vẫn thấy credential trong Pod.

### 7.1. `imagePullSecrets` không phải ServiceAccount API token

ServiceAccount có thể tham chiếu `imagePullSecrets`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-runtime
  namespace: shop
automountServiceAccountToken: false
imagePullSecrets:
  - name: private-registry-pull
```

`automountServiceAccountToken: false` **không có nghĩa kubelet mất quyền pull image** dùng `imagePullSecrets`. Registry credential phục vụ image pulling qua kubelet/container runtime, khác với **ServiceAccount bearer token** mà ứng dụng có thể đọc.

Manifest chỉ minh họa cấu trúc; `private-registry-pull` phải là Secret hợp lệ trong namespace và được quản lý an toàn. Đừng tạo hoặc dán registry password thật vào tài liệu/lệnh.

### 7.2. ConfigMap/Secret volumes vẫn hoạt động

Pod có automount tắt vẫn có thể:

```yaml
volumes:
  - name: config
    configMap:
      name: app-settings
  - name: database-password
    secret:
      secretName: database-credentials
```

Đây là **mảnh Pod spec**, không phải một Pod có thể apply. **Tắt ServiceAccount token automount không chặn Secret mounts** hoặc tự phân quyền ai được dùng một Secret. Người có quyền tạo Pod tham chiếu Secret trong cùng namespace có thể khiến kubelet đưa dữ liệu Secret vào Pod theo cơ chế Kubernetes, ngay cả khi principal đó không có quyền `get secret` trực tiếp qua API.

Do đó cần giới hạn **quyền tạo/sửa Pod và Pod template**, không chỉ gỡ quyền đọc Secret.

### 7.3. DNS và biến môi trường API Service không đồng nghĩa credential

Pod có thể vẫn nhận biến môi trường kiểu:

```text
KUBERNETES_SERVICE_HOST=...
KUBERNETES_SERVICE_PORT=...
```

Và vẫn phân giải được `kubernetes.default.svc` nếu DNS/NetworkPolicy cho phép. Các biến này **chỉ tiết lộ địa chỉ API** hoặc thông tin mạng, không tự mang bearer token hợp lệ.

**Có thể truy cập TCP tới API server ≠ đã được xác thực.** NetworkPolicy egress và `automountServiceAccountToken` là hai lớp độc lập.

### 7.4. Cloud workload identity có thể cần projected token

Một số tích hợp cloud xác thực workload thông qua **service account token có audience cụ thể** hoặc một webhook chèn volume/env để trao đổi token lấy cloud credential.

Ví dụ nhu cầu nghiệp vụ:

```text
Pod → đọc projected identity token
    → cloud identity endpoint/STS
    → nhận credential giới hạn để đọc object storage
```

Ứng dụng có thể **không gọi Kubernetes API**, nhưng vẫn cần token được chèn để chứng minh identity với cloud provider. Khi tắt automount:

- Một vài tích hợp vẫn hoạt động vì **webhook/projected volume riêng** cấp token.
- Một vài tích hợp khác có thể mất đường token mà SDK đang kỳ vọng.
- Hành vi phụ thuộc nhà cung cấp, phiên bản driver/webhook, cấu hình audience và policy IAM.

**Không áp dụng “tắt automount cho mọi Pod” một cách mù quáng** khi đang dùng workload identity. Cần test đúng cách lấy credential của từng ứng dụng.

## 8. RBAC và nguyên tắc quyền tối thiểu

### 8.1. Hai lớp phải được kiểm soát độc lập

| Lớp | Cấu hình | Câu hỏi |
| --- | --- | --- |
| **Có token trong filesystem không?** | `automountServiceAccountToken` và các projected volume | Ứng dụng có credential để tự gọi API không? |
| **Danh tính đó có quyền gì?** | Role/ClusterRole + RoleBinding/ClusterRoleBinding + authorizers | Nếu có token hợp lệ, API cho phép thao tác nào? |

Một Pod có token và ServiceAccount không được gán Role vẫn **có một credential**; một Pod có automount tắt nhưng ServiceAccount bị bind quyền cluster-admin vẫn là **một cấu hình identity nguy hiểm** nếu một manifest khác có thể tự bật mount hoặc dùng API token projection.

### 8.2. Workload thật sự cần API: dùng ServiceAccount riêng

Ví dụ một controller nội bộ chỉ cần đọc ConfigMap trong namespace `shop`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-configmaps
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-configmaps
```

Đây là ví dụ quyền **chỉ đọc ConfigMap**. Không cấp `cluster-admin` cho client chỉ cần đọc namespace ConfigMap, không cấp quyền `get secrets` nếu ứng dụng không có yêu cầu rõ ràng và không dùng một ServiceAccount chung cho nhiều Pod với các nhu cầu khác nhau.

### 8.3. Kiểm tra quyền thực tế đúng cách

Đối với **danh tính hiện tại**:

```bash
kubectl auth can-i get configmaps -n shop
kubectl auth can-i list pods -n shop
```

Đối với **ServiceAccount cụ thể**, operator có quyền impersonation có thể kiểm tra:

```bash
# Chỉ chạy nếu tài khoản được phép impersonate ServiceAccount này
kubectl auth can-i get configmaps -n shop \
  --as=system:serviceaccount:shop:config-reader

kubectl auth can-i get secrets -n shop \
  --as=system:serviceaccount:shop:config-reader
```

`--as` cần **quyền impersonate**, không phải mọi developer đều có. Nếu bị `Forbidden`, không có nghĩa ServiceAccount không có quyền đó; hãy nhờ người vận hành có thẩm quyền kiểm tra RBAC, không tự nâng quyền.

### 8.4. Người có quyền tạo Pod có thể tận dụng ServiceAccount?

Trong Kubernetes tiêu chuẩn, việc chỉ có một ServiceAccount với quyền mạnh trong namespace là rủi ro nếu principal khác có quyền **tạo Pod/Deployment tùy ý trong cùng namespace** và không có admission bảo vệ việc chọn `serviceAccountName` hay automount/projection.

Tài khoản có quyền tạo Pod có thể đề xuất một Pod dùng ServiceAccount có đặc quyền, rồi process trong Pod nhận token theo cấu hình được phép. **RBAC chuẩn không tự áp một quyền “use ServiceAccount” chi tiết trên mọi field `serviceAccountName`.**

Biện pháp:

1. Tách ServiceAccount nhạy cảm và Pod controllers vào namespace có quyền tạo/sửa hạn chế.
2. Admission policy giới hạn ServiceAccount nào được workload nào dùng.
3. Kiểm soát quyền `create/patch deployment, job, daemonset, pod` chứ không chỉ `get secrets`.
4. Cấm tự bật `automountServiceAccountToken: true` ở workload bị định nghĩa là không cần API.
5. Review cả **explicit projected serviceAccountToken volume**, không chỉ trường automount.

## 9. Tự mount token rõ ràng cho ứng dụng có nhu cầu đặc biệt

`automountServiceAccountToken: false` **không cấm tuyệt đối** một workload được phê duyệt chủ động khai báo projected token riêng.

### 9.1. Ví dụ projection có chủ đích

```yaml
# Chỉ là mảnh Pod.spec cho ứng dụng được phép dùng token.
serviceAccountName: config-reader
automountServiceAccountToken: false
containers:
  - name: api-client
    image: registry.example.com/platform/api-client:1.0.0
    volumeMounts:
      - name: explicit-api-token
        mountPath: /var/run/secrets/custom-api-auth
        readOnly: true
volumes:
  - name: explicit-api-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            expirationSeconds: 3600
```

Đây là **mẫu học thuật**: đường mount khác mặc định, ứng dụng cần được cấu hình để đọc file token tại đó. Vì `audience` không chỉ rõ, projected ServiceAccount token thường được cấp cho **audience mặc định của Kubernetes API server** theo cấu hình cluster. Nếu dùng bên xác minh khác, cần chỉ rõ audience phù hợp và có quy trình kiểm tra trust.

Không mặc định client sẽ hoạt động chỉ vì có file `token`:

- Client có thể cần CA bundle/API server endpoint để thiết lập TLS.
- Driver/SDK có thể chỉ tìm token ở đường dẫn mặc định.
- Token có expiry/rotation, process cần reload token nếu lưu trong bộ nhớ.
- Quyền RBAC vẫn là điều kiện để request được chấp thuận.
- Audience chỉ giới hạn nơi token được chấp nhận, không thay authentication/authorization của API.

### 9.2. Khi nào projection riêng có giá trị?

- Muốn cấp token **chỉ cho container cần** trong một Pod có nhiều container, thay vì mount mặc định vào tất cả.
- Muốn dùng **audience chuyên biệt** để gọi một dịch vụ xác minh ngoài Kubernetes.
- Muốn mount ở đường dẫn có ý nghĩa với SDK mà không bật default automount.
- Muốn review rõ thời hạn và mục đích credential trong Pod template.

**Giới hạn:** tất cả container trong một Pod thường chia sẻ network namespace, tài nguyên namespace và mức cách ly không mạnh như các Pod độc lập. Việc chỉ mount token vào một container giúp giảm bề mặt đọc file trực tiếp, nhưng **không bảo đảm một container bị xâm nhập không thể ảnh hưởng container khác trong mọi điều kiện**. Với trust boundary quan trọng, cần tách Pod/workload/namespace và quyền API.

### 9.3. Token rotation và SDK behavior

Projected token có thể được cập nhật tự động trong filesystem bởi kubelet. Một ứng dụng:

- Đọc file mỗi lần request hoặc hỗ trợ credential reload có thể theo kịp rotation tốt hơn.
- Đọc token một lần lúc startup rồi giữ mãi trong memory có thể nhận **401 Unauthorized** khi token cũ hết hạn.
- Cần xử lý lỗi auth đúng, không log nguyên header `Authorization: Bearer ...`.

Không tăng token TTL quá dài chỉ để tránh sửa lỗi reload trong ứng dụng. Với client có thể dùng SDK Kubernetes hiện đại, nên theo hướng dẫn của SDK về token rotation/TokenRequest.

## 10. Lab an toàn: ba tình huống ưu tiên automount

Lab tạo hai ServiceAccount và hai Pod **không cần API** để xác minh token không được tự mount. Phần tùy chọn tạo Pod thứ ba có **Pod-level override = true** nhằm minh họa thứ tự ưu tiên; phần này chỉ nên làm trong sandbox được phê duyệt và **không bao giờ đọc/in nội dung token**.

**Đích lab:**

| Pod | ServiceAccount | Cấu hình Pod | Điều cần quan sát |
| --- | --- | --- | --- |
| `pod-opt-out` | `sa-default-on` với automount `true` | `automountServiceAccountToken: false` | Pod override SA: **không automount** |
| `pod-inherit-off` | `sa-default-off` với automount `false` | Không khai báo automount | Kế thừa từ SA: **không automount** |
| `pod-override-on` (tùy chọn) | `sa-default-off` với automount `false` | `automountServiceAccountToken: true` | Pod override SA: **có thể automount** |

Các ServiceAccount lab **không được tạo RoleBinding cấp quyền API**. Nếu có admission policy của cluster chặn automount `true`, đó là guardrail cần tôn trọng, không tìm cách vượt qua.

### 10.1. Điều kiện và phạm vi an toàn

Yêu cầu:

- Context sandbox với quyền tạo namespace/ServiceAccount/Pod.
- Image `busybox:1.36` có thể được pull theo chính sách registry.
- Quyền `get pods`, `get serviceaccounts` và `create pods/exec` nếu muốn kiểm tra file presence bằng `exec`.
- Không có workload/Secret nghiệp vụ trong namespace lab.

**Không thực hiện:** không `cat` token, không dùng token gọi API, không tạo RoleBinding nâng quyền, không gửi token lên chat/log, không mount hostPath/runtime socket và không sửa ServiceAccount của workload production.

### 10.2. Kiểm tra context và tạo namespace riêng

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace sa-token-lab

kubectl auth can-i create serviceaccounts -n sa-token-lab
kubectl auth can-i create pods -n sa-token-lab
kubectl auth can-i get pods -n sa-token-lab
kubectl auth can-i create pods/exec -n sa-token-lab
```

Nếu namespace `sa-token-lab` đã tồn tại hoặc thuộc người khác, chọn namespace riêng theo quy định và thay nhất quán trong manifest/lệnh. Không dùng namespace `default` của ứng dụng hoặc `kube-system` để chạy lab.

### 10.3. Tạo file `01-serviceaccounts.yaml`

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-default-on
automountServiceAccountToken: true
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-default-off
automountServiceAccountToken: false
```

Đây là hai ServiceAccount có **cùng quyền RBAC mặc định** (lab không tạo RoleBinding riêng), nhưng khác cấu hình **phát token tự động vào Pod**.

```bash
kubectl -n sa-token-lab apply --dry-run=server \
  -f 01-serviceaccounts.yaml

kubectl -n sa-token-lab apply -f 01-serviceaccounts.yaml
kubectl -n sa-token-lab get serviceaccounts
kubectl -n sa-token-lab get serviceaccount sa-default-on \
  -o jsonpath='{.automountServiceAccountToken}{"\n"}'
kubectl -n sa-token-lab get serviceaccount sa-default-off \
  -o jsonpath='{.automountServiceAccountToken}{"\n"}'
```

Kỳ vọng hai lệnh jsonpath lần lượt hiển thị `true` và `false`. **Không sử dụng `kubectl describe secret` hoặc lệnh tạo token**; chỉ cần nhìn field cấu hình.

### 10.4. Tạo hai Pod không tự mount token: `02-no-token-pods.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-opt-out
  labels:
    app: sa-token-training
spec:
  serviceAccountName: sa-default-on
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: pod-inherit-off
  labels:
    app: sa-token-training
spec:
  serviceAccountName: sa-default-off
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Lưu ý:**

- `pod-opt-out` chọn ServiceAccount **được phép automount**, nhưng **Pod khai báo false** nên kết quả dự kiến là **không tự mount**.
- `pod-inherit-off` không ghi field automount trên Pod và kế thừa **false** của ServiceAccount.
- Cả hai Pod chỉ chạy `sleep`, không cần Kubernetes API token.
- Container non-root, seccomp RuntimeDefault, drop capabilities, read-only root filesystem; không mount PVC, Secret hoặc hostPath.
- Image BusyBox chạy đủ lâu để bạn quan sát; nếu Pod kết thúc sau một giờ, có thể phải tạo lại trong namespace lab.

### 10.5. Dry-run và quan sát Pod sau admission

```bash
kubectl -n sa-token-lab apply --dry-run=server \
  -f 02-no-token-pods.yaml

kubectl -n sa-token-lab apply -f 02-no-token-pods.yaml
kubectl -n sa-token-lab wait \
  --for=condition=Ready pod/pod-opt-out --timeout=120s
kubectl -n sa-token-lab wait \
  --for=condition=Ready pod/pod-inherit-off --timeout=120s

kubectl -n sa-token-lab get pods -o wide
kubectl -n sa-token-lab get pod pod-opt-out -o yaml
kubectl -n sa-token-lab get pod pod-inherit-off -o yaml
```

Với `pod-inherit-off`, trường `spec.automountServiceAccountToken` trong Pod **có thể không được ghi ra** vì đã kế thừa ServiceAccount. **Giá trị rỗng của field trong output không đồng nghĩa automount mặc định bật**; phải xét ServiceAccount đang tham chiếu.

Kiểm tra có volume/volumeMount do ServiceAccount admission tự thêm không:

```bash
kubectl -n sa-token-lab get pod pod-opt-out \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'

kubectl -n sa-token-lab get pod pod-inherit-off \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'
```

Trong cấu hình Kubernetes chuẩn của lab, hai Pod này thường **không có `kube-api-access-*` projected volume tự chèn**. Tên volume chỉ là một dấu hiệu; hãy xem `spec.volumes[*].projected.sources` và `spec.containers[*].volumeMounts` nếu có mutating admission khác.

### 10.6. Kiểm tra **file tồn tại hay không**, không in token

```bash
kubectl -n sa-token-lab exec pod/pod-opt-out -- \
  sh -c 'if [ -e /var/run/secrets/kubernetes.io/serviceaccount/token ]; then echo TOKEN_PRESENT; else echo TOKEN_ABSENT; fi'

kubectl -n sa-token-lab exec pod/pod-inherit-off -- \
  sh -c 'if [ -e /var/run/secrets/kubernetes.io/serviceaccount/token ]; then echo TOKEN_PRESENT; else echo TOKEN_ABSENT; fi'
```

Kỳ vọng:

```text
TOKEN_ABSENT
TOKEN_ABSENT
```

Đây là **kết quả dự kiến**, không phải output của một cluster đã chạy. Lệnh chỉ dùng `test -e`, **không đọc nội dung**. Nếu cluster có cơ chế chèn token tùy biến, một Pod vẫn có thể có **explicit projected token ở đường khác**; vì thế phải đọc Pod spec thực, không chỉ kiểm tra path mặc định.

### 10.7. Thử quyền ưu tiên bằng Pod thứ ba (tùy chọn)

**Chỉ trong sandbox, nếu tổ chức cho phép minh họa automount token**, tạo file `03-pod-override-on.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-override-on
  labels:
    app: sa-token-training
spec:
  serviceAccountName: sa-default-off
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

SA `sa-default-off` có `automountServiceAccountToken: false`, nhưng Pod ghi **true**. Theo quy tắc ưu tiên, Pod có thể nhận projected token automount.

```bash
# Chỉ thực hiện nếu được cho phép trên sandbox
kubectl -n sa-token-lab apply --dry-run=server \
  -f 03-pod-override-on.yaml
kubectl -n sa-token-lab apply -f 03-pod-override-on.yaml
kubectl -n sa-token-lab wait \
  --for=condition=Ready pod/pod-override-on --timeout=120s

kubectl -n sa-token-lab get pod pod-override-on \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'

kubectl -n sa-token-lab exec pod/pod-override-on -- \
  sh -c 'if [ -e /var/run/secrets/kubernetes.io/serviceaccount/token ]; then echo TOKEN_PRESENT; else echo TOKEN_ABSENT; fi'
```

Kỳ vọng trong cluster chuẩn không có admission chặn: `TOKEN_PRESENT`. **Không chạy `cat`, `head`, `base64` hoặc đọc token để “xem thử”.** Nếu admission **từ chối Pod có `true`**, ghi nhận kết quả là guardrail hoạt động; **không vô hiệu hóa admission** chỉ để hoàn thành phần tùy chọn.

Sau khi quan sát, xóa Pod tùy chọn ngay:

```bash
kubectl -n sa-token-lab delete -f 03-pod-override-on.yaml \
  --ignore-not-found
```

### 10.8. Dọn lab và không tác động workload khác

```bash
kubectl -n sa-token-lab delete -f 02-no-token-pods.yaml \
  --ignore-not-found
kubectl -n sa-token-lab delete -f 01-serviceaccounts.yaml \
  --ignore-not-found
```

Chỉ xóa namespace nếu **chính bạn đã tạo** và xác minh không có resource của người khác:

```bash
kubectl delete namespace sa-token-lab
```

**Không xóa ServiceAccount `default` hoặc thay RBAC của namespace dùng chung** để thử nghiệm. Nếu chỉ được quyền đọc trong cluster, học bằng cách xem manifest/trạng thái workload được phép quan sát mà không tạo Pod token-bearing.

## 11. Kiểm chứng trên Deployment/Pod thực tế bằng lệnh chỉ đọc

Trong cluster có nhiều controller, cần kiểm tra **cả desired Pod template và Pod đang chạy**.

### 11.1. Kiểm tra cấu hình trong Deployment

```bash
# Thay namespace/name bằng workload bạn được phép quan sát
kubectl -n shop get deployment order-api \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}'

kubectl -n shop get deployment order-api \
  -o jsonpath='{.spec.template.spec.automountServiceAccountToken}{"\n"}'
```

Nếu field automount **không có**, phải kiểm tra ServiceAccount của Pod template và admission policy. Không suy luận từ một dòng trống rằng token chắc chắn có hoặc chắc chắn không.

### 11.2. Kiểm tra ServiceAccount

```bash
kubectl -n shop get serviceaccounts
kubectl -n shop get serviceaccount order-api-runtime -o yaml
```

Xem `automountServiceAccountToken`, `imagePullSecrets` và các thông tin cần thiết, tránh tự ý sửa ServiceAccount đang phục vụ nhiều workload vì **chỉ một thay đổi có thể ảnh hưởng nhiều Pod mới**.

### 11.3. Kiểm tra Pod sau admission

```bash
kubectl -n shop get pods -l app=order-api -o wide
kubectl -n shop get pod POD_NAME -o yaml
```

Thay `POD_NAME` bằng Pod có thật. Khi xem YAML:

- `spec.serviceAccountName` xác định SA được gán.
- `spec.automountServiceAccountToken` nếu khai báo sẽ thể hiện override.
- `spec.volumes` có thể chứa `projected.sources[].serviceAccountToken`.
- `spec.containers[].volumeMounts` chỉ ra container nào nhận mount và đường dẫn.
- `spec.initContainers[]` hoặc `ephemeralContainers[]` có thể liên quan tới phạm vi truy cập tùy Pod.

**Đừng suy ra chỉ từ tên volume `kube-api-access-*`** vì có thể có volume tên khác hoặc webhook dùng projection riêng.

### 11.4. Không cần exec khi chỉ cần audit Pod spec

Trong nhiều môi trường production, quyền `pods/exec` được giới hạn chặt. Kiểm tra **Pod spec + ServiceAccount + policy/admission + image/runtime inventory** thường đủ cho bước audit cấu hình.

Nếu ứng dụng cần debug xác thực, hãy dùng logs đã được redaction, Event hoặc test hành vi API được ủy quyền; **không nên đọc token trực tiếp để debug**. Không dùng Pod production để chạy lệnh nội bộ không thuộc runbook.

## 12. Admission và GitOps: ngăn tái bật token ngoài ý muốn

Một tổ chức có thể muốn mọi Pod thông thường không tự mount token, trừ nhóm đã được phê duyệt để gọi API.

### 12.1. Quy tắc policy nên định nghĩa

| Loại workload | Kỳ vọng | Ngoại lệ |
| --- | --- | --- |
| Stateless API / web / batch không gọi Kubernetes API | Pod template có `automountServiceAccountToken: false` | Không |
| Workload dùng SA bị đặt automount `false` | Không được tự bật true nếu không có phê duyệt | API client/workload identity có review |
| Kubernetes controller/operator | SA riêng + RBAC tối thiểu + credential phù hợp | Token mount hoặc projection có chủ đích |
| Namespace dùng chung nhiều team | Không tự patch SA/namespace labels nhạy cảm | Qua platform-owned policy |
| Workload dùng cloud workload identity | Kiểm tra projection/audience riêng | Theo hợp đồng provider và data classification |

**Không đủ** nếu policy chỉ kiểm tra ServiceAccount có automount false, bởi Pod **có thể override thành true**. Ngược lại, policy chỉ kiểm tra Pod field `false` có thể chặn một Pod kế thừa SA false mà về mặt chức năng đã an toàn; tổ chức cần chọn giữa **cấu hình bắt buộc tường minh** và **chấp nhận kế thừa**.

### 12.2. Các điểm kiểm tra trong CI

Một pipeline review manifest có thể kiểm tra:

1. Pod/PodTemplateSpec có chỉ định `serviceAccountName` phù hợp không?
2. Workload này có tài liệu chứng minh cần/không cần Kubernetes API không?
3. Nếu không cần, `automountServiceAccountToken` đã là `false` hoặc kế thừa SA false đã được phê duyệt chưa?
4. Có volume `projected.serviceAccountToken` tự khai báo ngoài luồng phê duyệt không?
5. Có init container, sidecar hoặc webhook nào cần token không?
6. ServiceAccount đang có RBAC bindings gì? Có role quá rộng không?
7. Khi thay Pod template, GitOps có reconcile đúng nguồn sự thật không?
8. Có test **không lộ token trong logs và output** không?

### 12.3. Admission policy có thể chặn ngay khi tạo Pod

Có thể dùng ValidatingAdmissionPolicy, policy engine như Kyverno/OPA Gatekeeper hoặc webhook khác để kiểm tra:

```text
IF workload thuộc nhóm "no-kubernetes-api"
THEN reject Pod nếu Pod automountServiceAccountToken=true
AND reject explicit projected serviceAccountToken không được duyệt
AND kiểm soát serviceAccountName theo danh sách được phép
```

Đây là **pseudo-policy**, không phải YAML ValidatingAdmissionPolicy có thể apply. Việc viết CEL/webhook cần xét Pod create/update, controller-generated Pods, các mutating webhook và phạm vi exception cho system components.

**Không áp một admission rule toàn cluster chặn token mà không kiểm kê controller, CSI/CNI/mesh, cloud identity và những workload thực sự cần API.** Nên rollout policy theo chế độ audit/warn/test trước khi enforce, có allowlist hẹp và rollback.

### 12.4. Namespace separation và quyền tạo Pod

Nếu một team có quyền tạo Pod tự do trong namespace chứa ServiceAccount nhiều quyền, dù những Deployment production đã tắt automount, team có thể có cách tạo **một Pod khác** dùng ServiceAccount đó với cấu hình true/trường token projection.

Để hình thành trust boundary:

- Không cho tenant không tin cậy tạo Pod tùy ý trong namespace có SA nhạy cảm.
- Hạn chế `create/patch deployments, jobs, pods` theo quy trình GitOps/CI.
- Dùng SA tách biệt cho ứng dụng và controller có quyền Kubernetes API.
- Dùng admission kiểm soát Pod template/SA selection và token projection.
- Bảo vệ quyền thay đổi RoleBinding/ClusterRoleBinding, không chỉ mount token.

**Tắt automount là giảm bề mặt credential, không thay thế thiết kế phân quyền tenant.**

## 13. NetworkPolicy, API server và lớp bảo vệ bổ sung

Một Pod không được mount token có thể vẫn tạo kết nối TCP tới Kubernetes API server nếu network cho phép. Ngược lại, Pod có token và RBAC đúng vẫn có thể thất bại khi egress NetworkPolicy chặn đường tới API.

### 13.1. Ba lớp độc lập

```text
Pod / application
  ├─ Không có automounted token? → giảm credential mặc định
  ├─ NetworkPolicy egress?       → kiểm soát đường mạng
  └─ RBAC/admission?             → kiểm soát hành động API được phép
```

| Lớp | Giải quyết | Không giải quyết |
| --- | --- | --- |
| `automountServiceAccountToken: false` | Không tự cấp token mặc định vào Pod | Không chặn mọi credential/projection/API network |
| NetworkPolicy egress | Hạn chế Pod có thể kết nối tới đích/cổng nào, nếu CNI enforce | Không phân biệt token hợp lệ hay Kubernetes RBAC |
| RBAC | Quyền API của danh tính được xác thực | Không cấm file token được mount |
| Admission | Kiểm soát nội dung Pod spec/workload theo policy | Không bảo vệ API ở runtime nếu token đã bị lộ và có quyền |
| TLS/certificate/audience | Xác thực kết nối/token theo cơ chế tương ứng | Không thay least privilege RBAC |

Một thiết kế defense-in-depth có thể áp cả ba: **không cấp token khi không cần**, **giới hạn egress/API access theo nhu cầu**, **không bind RBAC quá mức**.

### 13.2. Không chặn DNS nhầm với chặn API

Pod stateless thường cần DNS để gọi backend Service. Egress default-deny không có rule DNS UDP/TCP 53 phù hợp có thể làm app mất phân giải tên, trong khi việc tắt automount token **không tác động DNS**.

Nếu muốn giới hạn kết nối tới API:

- Xác minh API endpoint thực: ClusterIP, private endpoint, load balancer, địa chỉ node hoặc địa chỉ do cluster/provider công bố.
- Kiểm tra CNI xử lý traffic Service VIP/NAT/hostNetwork/node-local như thế nào.
- Xác định workload nào **thật sự cần API** và tạo allow rule phù hợp.
- Không mở toàn bộ `TCP/443` tới mọi đích rồi gọi đó là “API egress allowlist”.

**NetworkPolicy chuẩn không phải cơ chế xác thực ServiceAccount**, và không phải mọi CNI đều áp dụng nó cho mọi đường host/network traffic.

### 13.3. Trường hợp container bị khai thác

Một kịch bản cần xem xét:

```text
Application RCE / file-read vulnerability
       ↓
Có token tự mount?
       ├── Có → thêm một credential có thể bị lấy
       └── Không → giảm một đường exfiltration
       ↓
Kẻ tấn công vẫn có thể thử Secret mounts, cloud SDK, outbound network,
hoặc lỗi quyền runtime khác nếu tồn tại.
```

Vì vậy ngoài automount, cần:

- Non-root, `allowPrivilegeEscalation: false`, seccomp, drop capabilities.
- `readOnlyRootFilesystem`, volume mounts tối thiểu và không dùng hostPath không cần thiết.
- Kiểm soát Secret được mount, image provenance và dependencies.
- RBAC/admission/namespace isolation và audit.
- NetworkPolicy/egress gateway và bảo vệ thông tin xác thực cloud.

## 14. Troubleshooting: token không có, có ngoài ý muốn hoặc API trả lỗi

### 14.1. Bảng tình huống

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| App báo không tìm thấy file token mặc định | Pod/SA `automountServiceAccountToken: false`, projected volume bị thay đường | Xác định app có thật sự cần API; nếu cần, thiết kế SA/projection đúng |
| Pod không có token nhưng vẫn chạy/Ready | Ứng dụng không gọi API; đây có thể là **đúng chủ đích** | Không bật token chỉ vì không thấy file |
| SA là `false` nhưng Pod vẫn có token | Pod đặt `automountServiceAccountToken: true` hoặc có manual projection/webhook | Đọc Pod spec sau admission, xét precedence |
| Pod `false` nhưng vẫn có credential | Explicit projected token, Secret/env/cloud identity injected | Kiểm kê volumes, env, webhook và credential sources |
| Pod mặc định không thấy token dù không khai báo `false` | SA đặt false hoặc admission tổ chức chặn/inject khác | Đọc ServiceAccount và Pod spec đã tạo |
| App nhận HTTP `401 Unauthorized` từ Kubernetes API | Không có token, token expired/wrong audience/không hợp lệ | Xác minh auth path, audience, rotation; không in token |
| App nhận HTTP `403 Forbidden` | Đã xác thực nhưng thiếu quyền RBAC hoặc policy authorization khác | Đọc identity, action/resource/namespace; cấp quyền tối thiểu |
| API connection timeout | NetworkPolicy, routing, DNS, proxy, firewall hoặc API server availability | Kiểm tra layer mạng trước khi sửa RBAC |
| TLS certificate verification fail | Thiếu CA, sai hostname, cert chain không phù hợp | Kiểm tra trust bundle/endpoint, không tắt TLS verify |
| App dùng token được một lúc rồi lỗi 401 | SDK cache token cũ sau rotation/expiry | Reload token/SDK config; không chuyển sang long-lived Secret mặc định |
| Image pull fail sau khi tắt automount | Registry credential/imagePullSecrets sai hoặc policy registry | Debug image pull riêng, không bật API token để chữa |
| Sidecar/mesh lỗi sau khi tắt automount | Sidecar gọi API hoặc cloud identity cần token | Xem integration contract, explicit projection/SA riêng |
| GitOps báo drift/Pod mới lại bật token | Manifest nguồn khác, webhook mutate, SA policy chưa nhất quán | Sửa nguồn sự thật; kiểm tra revisions/admission |
| CronJob có token dù YAML gốc đã đặt false | Đặt field sai cấp, Pod template có override hoặc Job cũ | Xem `jobTemplate.spec.template.spec` và Pod thực |
| Token được mount nhưng app vẫn không gọi API được | Không có RBAC, wrong audience, không có đường mạng | Không coi mounted token là quyền API |
| Pod spec có volume `kube-api-access-*` dù tưởng tắt | Cấu hình thực khác dự kiến, mutation hoặc workload cũ | Đọc `serviceAccountName`, automount, projected sources |
| Nhiều workload dùng chung SA có quyền mạnh | SA không được tách theo nhiệm vụ, Pod creation quá rộng | Thiết kế SA per workload, RoleBindings hẹp và admission |

### 14.2. Runbook chẩn đoán theo thứ tự

**Bước 1 — Xem cấu hình mong muốn**

```bash
kubectl -n shop get deployment order-api -o yaml
```

Kiểm tra:

- `spec.template.spec.serviceAccountName`.
- `spec.template.spec.automountServiceAccountToken`.
- Các volume `projected.serviceAccountToken` do manifest đã chỉ rõ.
- Từng container/sidecar có thực sự cần API hay workload identity không.

**Bước 2 — Xem cấu hình ServiceAccount**

```bash
kubectl -n shop get serviceaccount order-api-runtime -o yaml
```

Nếu SA `false` và Pod `true`, **Pod thắng**. Nếu cả hai không khai báo, mặc định thường automount; kết quả thực tế còn tùy admission.

**Bước 3 — Xem Pod sau admission**

```bash
kubectl -n shop get pods -l app=order-api -o wide
kubectl -n shop describe pod POD_NAME
kubectl -n shop get pod POD_NAME -o yaml
```

Đọc projected volumes và mounts thay vì suy ra chỉ từ Pod template. Một Pod cũ có thể chưa được thay thế sau khi manifest đã chỉnh.

**Bước 4 — Phân biệt xác thực, phân quyền và kết nối**

| Lỗi | Hướng phân tích |
| --- | --- |
| Không có file token | Automount/projection/SDK path |
| 401 | Token không hợp lệ, thiếu, hết hạn, audience hoặc issuer mismatch |
| 403 | RBAC/authorizer/admission deny hành động |
| Timeout/connection refused | DNS, Service/API endpoint, network policy, firewall |
| TLS error | CA bundle, certificate hostname/trust |
| Token có nhưng tác vụ không thành công | API request/resource/namespace, RBAC, app logic |

**Bước 5 — Sửa quyền hẹp nhất** tại source of truth: SA/token projection nếu app thật sự cần credential; Role/RoleBinding nếu 403; NetworkPolicy nếu bị chặn mạng; client reload nếu token rotation lỗi.

Không phản ứng bằng việc bind `cluster-admin`, in token để copy hoặc xóa mọi NetworkPolicy của namespace.

## 15. Quy trình thay đổi trên production

### 15.1. Inventory trước khi tắt token

1. Liệt kê workload cần đánh giá theo namespace, owner, loại controller và ServiceAccount.
2. Kiểm tra API clients/sidecars/agents trong image, config, startup và code.
3. Kiểm tra cloud workload identity, external secrets, service mesh và custom token audiences.
4. Ghi nhận ServiceAccount RBAC bindings và các quyền không cần thiết.
5. Kiểm tra manifests và Pod spec thực có projected token/CA/namespace mount không.
6. Xác định mức độ rủi ro nếu tắt token: ứng dụng có cần API cho startup, readiness, leader election hay periodic tasks không?

### 15.2. Test staging có thể lặp lại

- Sửa Pod template `automountServiceAccountToken: false`, không thay thêm nhiều security control cùng lúc khi muốn xác định nguyên nhân.
- Rollout trong staging; kiểm tra Pod Ready, app logs và request nghiệp vụ.
- Test DNS/Service/network traffic, image pull và Secret mounts riêng.
- Với workload identity: xác minh cloud auth flow bằng test được cấp quyền, **không in token/credential**.
- Kiểm tra Pod YAML sau admission không còn default token projection.
- Theo dõi error rate, latency, crash/restart, 401/403 và audit.

### 15.3. Rollout dần và có rollback

```text
Inventory workload & dependencies
         ↓
Đánh dấu ứng dụng "no-Kubernetes-API"
         ↓
Staging: Pod automount false
         ↓
Verify Pod spec + app behavior + identity integrations
         ↓
Canary Deployment hoặc workload ít rủi ro
         ↓
Đo 401/403, 5xx, readiness, jobs success, logs
         ↓
Mở rộng rollout, cập nhật admission/GitOps policy
         ↓
Audit định kỳ và xử lý exception có thời hạn
```

Nếu rollout thất bại vì ứng dụng **thực sự cần token**, rollback về cấu hình đã hoạt động theo quy trình, sau đó thiết kế ServiceAccount riêng + RBAC tối thiểu và token projection/audience phù hợp. **Không “chữa nhanh” bằng quyền cluster-admin** hoặc tắt admission chung.

### 15.4. Theo dõi hậu triển khai

Các tín hiệu cần theo dõi:

| Lớp | Tín hiệu |
| --- | --- |
| Pod/Deployment | Replica Ready, restarts, rollout status |
| Application | HTTP 5xx, job failure, leader election/API client errors |
| API authn/authz | 401, 403, audit events theo ServiceAccount nếu có quyền quan sát |
| Cloud identity | Token exchange failures, STS/IAM errors |
| Admission/GitOps | Manifest bị từ chối, drift, Pod override true bất thường |
| Security | Số workload không cần API nhưng vẫn có token; SA với quyền rộng |

Không lưu raw bearer token vào log, dashboard, CI artifacts hoặc ticket để tiện debug.

## 16. Checklist bảo mật và vận hành

1. **Hỏi đúng câu hỏi:** workload có gọi Kubernetes API hay cần ServiceAccount token cho external identity không?
2. **Mặc định không tự mount cho workload không cần:** đặt `automountServiceAccountToken: false` trong Pod template.
3. **Có thể đặt false ở ServiceAccount:** đặc biệt khi mọi workload dùng SA đều không cần API, nhưng nhớ Pod-level override.
4. **Tách ServiceAccount theo nhiệm vụ:** không dùng một SA nhiều quyền cho web app, Job và controller cùng lúc.
5. **Không chỉ kiểm tra quyền RBAC:** token automount và RBAC là hai lớp khác nhau.
6. **Không chỉ kiểm tra trường ở SA:** Pod `true` được ưu tiên trước SA `false`.
7. **Kiểm tra toàn bộ Pod:** init container, sidecar, debug/ephemeral container, projected volume, webhook injection.
8. **Không đọc token để xác minh:** dùng Pod YAML và `test -e`, không `cat` hoặc decode JWT.
9. **Hiểu projected token:** TokenRequest, audience, expiry, rotation và SDK reload.
10. **Không tạo long-lived token Secret khi không cần:** tránh mở thêm credential khó thu hồi.
11. **Kiểm soát `serviceAccountName`:** Pod creation rights và admission có thể ảnh hưởng khả năng dùng identity có đặc quyền.
12. **RBAC tối thiểu cho app cần API:** Role/RoleBinding trong namespace khi đủ; không dùng cluster-admin.
13. **Giữ imagePullSecrets tách biệt:** tắt automount không nên làm thay đổi quy trình pull image.
14. **Phân biệt Secret mount:** Pod không có SA token vẫn có thể đọc Secret được mount.
15. **Review cloud workload identity:** một số tích hợp yêu cầu token projection dù app không gọi Kubernetes API.
16. **NetworkPolicy là lớp bổ sung:** egress API/DNS phù hợp, không thay cho authentication/authorization.
17. **Áp Pod Security/runtime hardening:** non-root, seccomp, drop capabilities và không mount hostPath tùy ý.
18. **Dùng admission/GitOps:** chặn true/projection ngoài danh sách đã duyệt, quản lý exception theo thời hạn.
19. **Test staging và canary:** xác nhận startup, readiness, API clients, Job completion và metrics sau thay đổi.
20. **Phân biệt 401/403/timeout/TLS:** mỗi lỗi có một nguồn khác nhau, đừng sửa automount theo phỏng đoán.
21. **Theo dõi drift và audit:** Pod sau admission, SA RBAC, token-bearing workload bất thường.
22. **Có rollback an toàn:** biết ai có thể duyệt exception/khôi phục token cho workload thực sự cần.

## 17. Câu hỏi tự kiểm tra

1. ServiceAccount khác Kubernetes user của con người ở điểm nào?
2. Pod không gọi Kubernetes API nhưng không đặt `automountServiceAccountToken` có thể tự mount token không?
3. Nếu ServiceAccount đặt `automountServiceAccountToken: false` và Pod đặt `true`, kết quả ưu tiên là gì?
4. Nếu Pod đặt `automountServiceAccountToken: false` còn ServiceAccount đặt `true` thì sao?
5. Khi cả Pod và SA không khai báo trường automount, hành vi mặc định thường là gì?
6. Pod không có `serviceAccountName` sẽ dùng danh tính nào theo hành vi thông thường?
7. Thư mục automount token thường nằm ở đâu? Vì sao không nên `cat` file đó để kiểm chứng?
8. Projected ServiceAccount token có những đặc điểm nào giúp giảm rủi ro so với long-lived Secret token?
9. Token có thời hạn có phải an toàn để lộ không? Vì sao?
10. Khi một app dùng token đọc một lần lúc startup, vì sao có thể nhận 401 sau thời gian dài?
11. Tắt automount có làm kubelet không thể tạo Pod hoặc kéo image không?
12. Vì sao tắt automount không ngăn Pod mount một Secret cùng namespace được khai báo riêng?
13. Đường dẫn `Deployment.spec.template.spec.automountServiceAccountToken` có đúng không?
14. Trong CronJob, field automount phải đặt ở đường dẫn nào?
15. Vì sao một HTTP API có cloud workload identity vẫn có thể cần projected token dù không gọi Kubernetes API?
16. `automountServiceAccountToken: false` có chặn explicit `projected.serviceAccountToken` không?
17. Token được mount có nghĩa SA tự có quyền `get secrets` không?
18. Khi API trả `401` khác gì `403`?
19. Nếu NetworkPolicy chặn API server, thêm RoleBinding có tự sửa timeout không?
20. Vì sao quyền tạo Pod trong namespace có SA đặc quyền cần được kiểm soát bằng admission?
21. Một ServiceAccount có automount false có đủ ngăn Pod tự bật true không?
22. Nêu hai cách kiểm tra token automount mà **không đọc nội dung token**.
23. Tại sao thay manifest SA/Deployment chưa chắc đổi token của tất cả Pod hiện hữu ngay lập tức?
24. Khi một ứng dụng mất Kubernetes API access sau rollout false, cần kiểm tra những lớp nào trước khi rollback?
25. Vì sao không nên bật lại automount đồng loạt hoặc cấp cluster-admin khi gặp một lỗi Kubernetes client?

**Gợi ý đáp án:** (1) SA là danh tính workload có namespace, người dùng con người được xác thực theo cơ chế khác. (2) Có, hành vi automount mặc định thường bật. (3) Pod true thắng, có thể automount. (4) Pod false thắng, không automount. (5) Thường tự mount token. (6) SA `default` cùng namespace. (7) `/var/run/secrets/kubernetes.io/serviceaccount`; token là credential, không in ra log/chat. (8) TokenRequest, expiry, audience, binding với Pod và kubelet rotation theo khả năng triển khai. (9) Không; khi còn hiệu lực vẫn là bearer credential. (10) SDK không reload token sau rotation/expiry. (11) Không; kubelet và registry có cơ chế credential riêng. (12) Tắt automount chỉ tác động token tự động, không chặn Secret volume riêng. (13) Đúng. (14) `spec.jobTemplate.spec.template.spec.automountServiceAccountToken`. (15) Cloud STS/workload identity có thể dùng token để chứng minh danh tính. (16) Không, phải review explicit projections. (17) Không; quyền phụ thuộc RBAC/authorizer. (18) 401 thường là không xác thực được; 403 là yêu cầu đã xác thực nhưng không được phép hoặc bị policy từ chối. (19) Không, cần kiểm tra mạng/CNI. (20) Người tạo Pod có thể chọn SA và yêu cầu token nếu admission cho phép. (21) Không, Pod true override. (22) Đọc Pod `spec.volumes/volumeMounts` và dùng `test -e` chỉ kiểm tra file presence. (23) Pod đã tồn tại/rollout và admission là những trạng thái riêng. (24) API/SDK, workload identity, Pod spec/SA, token projection, RBAC, network và TLS. (25) Nó mở rộng bề mặt credential và có thể cấp quyền vượt nhu cầu, không giải quyết đúng nguyên nhân.

**Ghi nhớ:** **Nếu Pod không cần gọi Kubernetes API và không có tích hợp danh tính khác cần ServiceAccount token, hãy tắt tự động mount credential** bằng `automountServiceAccountToken: false` ở **Pod template**, và cân nhắc đặt `false` trên ServiceAccount làm baseline. **Pod-level setting được ưu tiên trước ServiceAccount**, vì vậy cần kiểm soát override và explicit token projection bằng admission/GitOps. Phân biệt **token có mặt**, **danh tính đã xác thực** và **quyền RBAC**; tắt automount không chặn image pull, DNS, Service, storage hoặc sự điều phối của kubelet. Hãy kiểm tra bằng **Pod spec sau admission và phép thử tồn tại file không lộ token**, đồng thời duy trì RBAC tối thiểu, NetworkPolicy phù hợp và kiểm tra cloud workload identity trước khi rollout production.
