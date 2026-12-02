# Thiết lập RBAC, chính sách Pod và NetworkPolicy theo quyền tối thiểu

**Mục tiêu của bài thực hành:** triển khai một ứng dụng HTTP nhỏ trong namespace thử nghiệm, cấp cho một ServiceAccount **chỉ quyền đọc đúng một ConfigMap**, yêu cầu Pod tuân thủ mức bảo mật `restricted` và chỉ cho phép Pod `frontend` kết nối tới Pod `backend` trên cổng `8080`. Sau đó, **kiểm tra cả thao tác được phép và thao tác bị từ chối**, quan sát bằng chứng ở Kubernetes API và kiểm tra ranh giới mạng thay vì chỉ nhìn trạng thái `Running`.

Bài thuộc chương **Thực hành tổng hợp** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Module bao quát Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling theo mô hình trạng thái mong muốn và vận hành an toàn. Bài lab này kết nối ba lớp kiểm soát bổ sung cho nhau: **RBAC kiểm soát hành động trên Kubernetes API; Pod Security Admission kiểm soát đặc quyền Pod lúc admission; NetworkPolicy kiểm soát kết nối mạng giữa Pod**. Một lớp không thay thế hai lớp còn lại.

> **Phạm vi an toàn:** Chỉ thực hành trên cluster dùng cho lab, có quyền tạo namespace và tài nguyên trong namespace. Tất cả tên, image, port và endpoint là ví dụ; không áp vào namespace có ứng dụng thật. Các lệnh theo cú pháp Bash/POSIX shell và phải trỏ tới đúng Kubernetes context thử nghiệm. Không làm thay đổi repo/module khác khi thực hành bài đọc này.

## 1. Kết quả cần đạt và các phép thử

Sau lab, người học phải chứng minh được:

| Kiểm soát | Đối tượng | Hành vi **cho phép** | Hành vi **từ chối** |
| --- | --- | --- | --- |
| **RBAC** | ServiceAccount `frontend-sa` | `get` ConfigMap `lab-public-settings` trong `sec-lab` | `get` Secret, sửa Deployment hoặc đọc ConfigMap khác |
| **Pod Security Admission** | Namespace `sec-lab` gắn `enforce=restricted` | Pod không root, không leo thang đặc quyền, drop capabilities, dùng `RuntimeDefault` seccomp | Pod đặc quyền (`privileged`) hoặc thiếu các security context bắt buộc |
| **NetworkPolicy ingress** | Pod `backend` | Nhận traffic TCP `8080` từ Pod `role=frontend` | Nhận traffic từ Pod `role=outsider` |
| **NetworkPolicy egress** | Pod `frontend` | Gửi tới Pod `backend` cổng `8080`; DNS được mở riêng nếu môi trường hỗ trợ | Kết nối tuỳ ý tới Pod khác/đích khác không nằm trong policy |

Các kết quả âm tính là **một phần của nghiệm thu**: nếu `outsider` truy cập `backend` được thì bài chưa đạt, dù frontend và backend đều trả HTTP thành công. Tương tự, nếu impersonate `frontend-sa` mà `get secrets` trả `yes`, phải điều tra các RoleBinding/ClusterRoleBinding ngoài tài nguyên vừa tạo.

### Sơ đồ mạng mục tiêu

```mermaid
flowchart LR
  subgraph NS[Namespace sec-lab: restricted Pod Security]
    F[frontend Pod\nrole=frontend]
    O[outsider Pod\nrole=outsider]
    S[Service backend:8080]
    B[backend Pod\napp=backend]
    F -->|Cho phép TCP 8080| S
    S --> B
    O -.->|Bị chặn TCP 8080| B
    F -->|Cho phép DNS 53 nếu đúng DNS Pod| D[CoreDNS]
  end
  R[ServiceAccount frontend-sa] -.RBAC: chỉ get 1 ConfigMap.-> A[Kubernetes API]
```

Đường `frontend → Service backend → backend Pod` cần **cả egress từ frontend và ingress vào backend** được cho phép. NetworkPolicy là cơ chế allow-list cộng gộp: nhiều policy cùng chọn một Pod sẽ **cộng quyền được phép**, không có thứ tự ưu tiên kiểu firewall deny-overrides. Nếu có policy khác từ trước cho phép rộng hơn, bài lab không thể chứng minh deny như thiết kế.

## 2. Chuẩn bị và kiểm tra điều kiện tiên quyết

Cần một cluster thử hỗ trợ `networking.k8s.io/v1` NetworkPolicy, đã cài **CNI thực thi NetworkPolicy**, và API server có **Pod Security Admission** được bật. Kubernetes `PodSecurityPolicy` (PSP) **đã bị loại bỏ từ Kubernetes v1.25**; bài này sử dụng **Pod Security Standards/Pod Security Admission**, không hướng dẫn tạo PSP cũ. Nếu cluster có thêm Kyverno/Gatekeeper/policy khác, hành vi admission có thể nghiêm ngặt hơn ví dụ.

Các công cụ cần có: `kubectl` đã xác thực, quyền tạo namespace hoặc namespace thử được admin chuẩn bị, quyền tạo Deployment/Service/Role/RoleBinding/NetworkPolicy, quyền `get/describe` resource, quyền `pods/exec` để chạy phép thử. Người vận hành cũng cần quyền **impersonate** ServiceAccount nếu muốn dùng `kubectl auth can-i --as=...`; nếu không có, cần người quản trị được phép thực hiện bước đó.

```bash
# Thay tên context bằng context CỤM THỬ thực sự của bạn.
CTX=lab-cluster
NS=sec-lab

kubectl config get-contexts
kubectl --context "$CTX" cluster-info
kubectl --context "$CTX" version
kubectl --context "$CTX" get nodes -o wide

# Quan sát quyền người vận hành trước khi tạo tài nguyên.
kubectl --context "$CTX" auth can-i create namespaces
kubectl --context "$CTX" auth can-i create networkpolicies -n "$NS"
```

Phép `can-i` thứ hai có thể cần namespace đã tồn tại để kiểm tra đúng chính sách của cluster; nếu chưa tồn tại, kiểm tra lại **sau khi tạo namespace**. `kubectl` context là tên cục bộ có thể đặt tùy ý, nên ngoài in tên, hãy kiểm tra endpoint, tài khoản cloud/project/cluster ID bằng kênh quản trị. **Không** dùng `kubectl config use-context` toàn cục nếu có thể chỉ định `--context` cho từng lệnh.

### Kiểm tra môi trường trước lab

| Câu hỏi | Lý do |
| --- | --- |
| Namespace `sec-lab` đã tồn tại chưa? | Không đè hoặc xóa namespace không do lab tạo; nếu đã tồn tại, chọn tên mới và thay đồng bộ YAML/lệnh |
| CNI có thực thi NetworkPolicy không? | API server vẫn nhận object NetworkPolicy ngay cả khi dataplane **không thực thi**; phép thử deny sẽ phát hiện vấn đề |
| Cluster có Pod Security Admission không? | Chỉ gắn label mà admission plugin bị tắt thì Pod trái chuẩn có thể được chấp nhận |
| Cluster có image registry cho `busybox:1.36.1` không? | Nếu bị chặn kéo image thì Pod `ImagePullBackOff`, không được quy lỗi cho RBAC/NetworkPolicy |
| DNS của cluster ở đâu? | Label CoreDNS/NodeLocal DNSCache có thể khác; policy DNS trong bài cần điều chỉnh theo thực tế |
| Có policy hệ thống hay service mesh bổ sung không? | Istio/Cilium policy, firewall, mTLS hoặc admission policy có thể thay đổi kết quả test |

Chọn một **namespace mới hoàn toàn** cho lab. Nếu namespace đã có NetworkPolicy khác, một policy trong bài không thể thu hồi quyền được policy khác cấp: hãy chuyển sang namespace thử sạch thay vì xóa policy của người khác.

## 3. Tạo namespace với Pod Security Admission `restricted`

Lưu YAML sau thành `00-namespace.yaml` trên máy thực hành:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sec-lab
  labels:
    purpose: security-hands-on-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

```bash
kubectl --context "$CTX" get namespace "$NS"
# Nếu trả NotFound và đã xác minh đây là cluster thử, mới tạo namespace.
kubectl --context "$CTX" apply -f 00-namespace.yaml
kubectl --context "$CTX" get namespace "$NS" --show-labels
```

`enforce` **từ chối** tạo/cập nhật Pod không đạt tiêu chuẩn được cấu hình, `warn` trả cảnh báo cho yêu cầu vi phạm và `audit` gắn annotation vào audit event khi phù hợp. `restricted` là một trong các mức của Pod Security Standards; `privileged` và `baseline` ít hạn chế hơn. Giá trị `latest` theo phiên bản server khiến tập kiểm tra có thể thay đổi khi cluster upgrade. Trong production, nên **pin phiên bản policy** sau khi kiểm thử bản Kubernetes đích, thay vì để `latest` thay đổi không được kiểm soát.

Pod Security Admission **không tự thêm `securityContext`** để sửa Pod; nó chỉ kiểm tra. Cũng không có nghĩa là mọi cấu hình an toàn được bảo đảm: `restricted` không thay RBAC, NetworkPolicy, policy registry, image signature, secret management hoặc kiểm soát kết nối ra ngoài.

## 4. Tạo ServiceAccount và RBAC chỉ đọc đúng một ConfigMap

Ta tách danh tính ứng dụng khỏi danh tính quản trị. `frontend-sa` chỉ có quyền đọc một ConfigMap không nhạy cảm; `backend-sa` không được RoleBinding riêng và các Pod mẫu **không mount API token**, vì tiến trình HTTP ở lab không cần gọi Kubernetes API. Vai trò RBAC vẫn được định nghĩa để có thể **kiểm tra quyền hiệu dụng bằng impersonation**.

Lưu YAML sau thành `10-identity-rbac.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-public-settings
  namespace: sec-lab
data:
  greeting: "Hello from sec-lab"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: frontend-sa
  namespace: sec-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: backend-sa
  namespace: sec-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: public-config-reader
  namespace: sec-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-public-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: frontend-public-config
  namespace: sec-lab
subjects:
  - kind: ServiceAccount
    name: frontend-sa
    namespace: sec-lab
roleRef:
  kind: Role
  name: public-config-reader
  apiGroup: rbac.authorization.k8s.io
```

```bash
kubectl --context "$CTX" apply -f 10-identity-rbac.yaml
kubectl --context "$CTX" -n "$NS" get sa,role,rolebinding
kubectl --context "$CTX" -n "$NS" describe role public-config-reader
kubectl --context "$CTX" -n "$NS" describe rolebinding frontend-public-config
```

**Vì sao chỉ `get`?** Một service chỉ cần đọc chính xác `lab-public-settings` không cần `list/watch` mọi ConfigMap trong namespace, càng không cần quyền truy cập `secrets`, `pods/exec`, `deployments` hoặc `cluster-admin`. `resourceNames` giới hạn tên object cho động từ như `get`; các thao tác `list/watch` có những yêu cầu về field selector nếu muốn áp `resourceNames` và không được cấp trong ví dụ này.

**Quyền RBAC có tính cộng gộp**, không có rule `deny` để vô hiệu một ClusterRoleBinding đang cấp quyền rộng cho cùng ServiceAccount. Nếu phép thử về sau cho thấy `frontend-sa` đọc được Secret, cần kiểm tra binding khác đang áp dụng; việc sửa Role ở ví dụ này **không tự thu hồi** các binding đó.

### Kiểm tra quyền được phép và bị từ chối

```bash
# Các lệnh --as cần người dùng có quyền impersonate.
SA="system:serviceaccount:sec-lab:frontend-sa"

# Kỳ vọng yes: đọc đúng ConfigMap đã đặt tên.
kubectl --context "$CTX" auth can-i get configmap/lab-public-settings \
  -n "$NS" --as="$SA"

# Kỳ vọng no: ConfigMap khác cùng namespace.
kubectl --context "$CTX" auth can-i get configmap/other-settings \
  -n "$NS" --as="$SA"

# Kỳ vọng no: không có quyền đọc Secret hoặc sửa Deployment.
kubectl --context "$CTX" auth can-i get secrets \
  -n "$NS" --as="$SA"
kubectl --context "$CTX" auth can-i update deployments.apps \
  -n "$NS" --as="$SA"
```

`kubectl auth can-i` hỏi authorizer về quyền **được phép theo danh tính impersonated**, không phải kiểm thử ứng dụng đã đăng nhập được bằng token thật. Nếu người vận hành thiếu quyền `impersonate` sẽ nhận `Forbidden`; **đừng nhầm lỗi impersonation của người thử thành bằng chứng `no` của ServiceAccount**. Tránh tạo bearer token ra stdout/log chỉ để chứng minh RoleBinding. Nếu một workload thực sự phải gọi API, hãy sử dụng cơ chế projected ServiceAccount token ngắn hạn và RBAC tối thiểu, với audience/expiration phù hợp.

## 5. Triển khai ba Pod tuân thủ Pod Security `restricted`

Ta cần một HTTP server làm backend, một client được phép và một client không được phép. Để nhìn được mạng rõ ràng, dùng `busybox:1.36.1` cho lab vì có `httpd`, `sh`, `wget`. Nếu tổ chức dùng private registry, đổi thành image tin cậy đã được kiểm định, đồng thời kiểm tra công cụ trong image hỗ trợ các lệnh ví dụ.

Lưu YAML sau thành `20-workloads.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend
  namespace: sec-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backend
  template:
    metadata:
      labels:
        app: backend
        role: backend
    spec:
      serviceAccountName: backend-sa
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: backend
          image: busybox:1.36.1
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo 'sec-lab backend OK' > /site/index.html
              exec httpd -f -p 8080 -h /site
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 96Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: site
              mountPath: /site
      volumes:
        - name: site
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: backend
  namespace: sec-lab
spec:
  type: ClusterIP
  selector:
    app: backend
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend
  namespace: sec-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: frontend
  template:
    metadata:
      labels:
        app: frontend
        role: frontend
    spec:
      serviceAccountName: frontend-sa
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: frontend
          image: busybox:1.36.1
          command: ["/bin/sh", "-c"]
          args: ["sleep 36000"]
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
  name: outsider
  namespace: sec-lab
  labels:
    role: outsider
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: outsider
      image: busybox:1.36.1
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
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

**Giải thích thiết kế:** container đều chạy UID khác `0`, `runAsNonRoot: true`, seccomp `RuntimeDefault`, `allowPrivilegeEscalation: false` và `drop: ["ALL"]`; cổng HTTP `8080` không yêu cầu bind cổng đặc quyền. `readOnlyRootFilesystem` là một biện pháp bổ sung, **không phải điều kiện bắt buộc của mọi mức `restricted`**. `emptyDir` giúp server ghi file mẫu mà không ghi vào root filesystem; `fsGroup` hỗ trợ quyền ghi vào volume với nhóm được chỉ định. Trong cluster có chính sách tổ chức khác, cần đối chiếu yêu cầu volume ownership và image.

```bash
kubectl --context "$CTX" apply --dry-run=server -f 20-workloads.yaml
kubectl --context "$CTX" apply -f 20-workloads.yaml

kubectl --context "$CTX" -n "$NS" rollout status deploy/backend --timeout=120s
kubectl --context "$CTX" -n "$NS" rollout status deploy/frontend --timeout=120s
kubectl --context "$CTX" -n "$NS" wait --for=condition=Ready pod/outsider --timeout=120s
kubectl --context "$CTX" -n "$NS" get pods -o wide --show-labels
kubectl --context "$CTX" -n "$NS" get svc,endpointslice
```

Nếu Pod bị `ImagePullBackOff`, kiểm tra kết nối registry/đúng image, **chưa** chẩn đoán NetworkPolicy. Nếu backend `CrashLoopBackOff`, đọc logs, quyền ghi `/site` và lệnh `httpd`. Nếu Pod bị từ chối ngay khi tạo, xem cảnh báo Pod Security Admission và security context. Phải đưa cả ba Pod vào trạng thái Ready trước khi đo kết nối mạng.

### Đo baseline trước khi áp NetworkPolicy

```bash
# Từ frontend: dự kiến trả "sec-lab backend OK".
kubectl --context "$CTX" -n "$NS" exec deploy/frontend -- \
  wget -qO- -T 3 http://backend:8080

# Từ outsider: cũng có thể kết nối khi namespace chưa có policy chặn.
kubectl --context "$CTX" -n "$NS" exec outsider -- \
  wget -qO- -T 3 http://backend:8080
```

Baseline giúp tách lỗi cấu hình ứng dụng/Service/DNS khỏi lỗi do policy được thêm sau đó. Nếu đã không kết nối được **trước** NetworkPolicy, kiểm tra Service selector/EndpointSlice, CoreDNS, kube-proxy hoặc dataplane tương đương, listener `8080`, security policy khác và trạng thái node; không vội coi default-deny là nguyên nhân.

## 6. Thiết lập NetworkPolicy mặc định từ chối toàn bộ

NetworkPolicy chỉ có tác dụng với Pod được chọn và các hướng được khai báo trong `policyTypes`. Ta dùng `podSelector: {}` để chọn **mọi Pod trong namespace `sec-lab`**, sau đó chỉ bật các luồng cần thiết bằng policy riêng.

Lưu thành `30-default-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: sec-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

```bash
kubectl --context "$CTX" apply -f 30-default-deny.yaml
kubectl --context "$CTX" -n "$NS" get networkpolicy

# Sau policy, cả hai lệnh dự kiến KHÔNG kết nối được.
# Lệnh wget có thể exit khác 0 do timeout hoặc DNS không phân giải được.
kubectl --context "$CTX" -n "$NS" exec deploy/frontend -- \
  wget -qO- -T 3 http://backend:8080
kubectl --context "$CTX" -n "$NS" exec outsider -- \
  wget -qO- -T 3 http://backend:8080
```

**Lưu ý quan trọng:** default-deny egress thường chặn cả DNS, nên lỗi `bad address` hoặc timeout DNS không đủ để chứng minh TCP tới backend đã bị chặn. Lúc này có thể lấy **Pod IP của backend** bằng `kubectl get pods -o wide` rồi test trực tiếp `http://<backend-pod-ip>:8080` từ frontend/outsider trong lab; nếu traffic IP vẫn thông, cần kiểm tra CNI có thực thi NetworkPolicy hay không.

NetworkPolicy không phải một firewall cho mọi loại traffic: tùy CNI và cấu hình, traffic từ node tới Pod, `hostNetwork`, NodeLocal DNSCache hoặc một số đường dataplane có đặc điểm riêng. Không kết luận mọi địa chỉ trong cluster đều bị chặn chỉ vì đã tạo `default-deny-all`.

## 7. Mở đúng luồng frontend → backend và DNS

Ta tách ba policy để dễ review: một policy cho **backend ingress**, một policy cho **frontend egress tới backend**, và một policy **DNS egress** cho frontend.

Lưu thành `40-allow-minimum.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-backend-from-frontend
  namespace: sec-lab
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: sec-lab
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: backend
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-dns
  namespace: sec-lab
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Đây là **allow-list namespace-local**: `podSelector` đơn lẻ trong `from`/`to` chỉ chọn Pod trong **cùng namespace** với NetworkPolicy. Khi cần chọn Pod khác namespace, dùng `namespaceSelector` và `podSelector` đúng cách. Trong mục DNS, **hai selector nằm trong cùng một phần tử** `to` nên mang nghĩa `namespace=kube-system` **và** `pod label k8s-app=kube-dns`; nếu tách thành hai phần tử riêng sẽ tạo quan hệ **hoặc**, mở rộng phạm vi không mong muốn.

**Điều chỉnh DNS theo cluster:** `k8s-app: kube-dns` là nhãn thường gặp cho CoreDNS nhưng không phải chuẩn đảm bảo cho mọi cluster. Trước khi áp hoặc khi DNS test lỗi, kiểm tra cấu hình CoreDNS/NodeLocal DNSCache bằng quyền phù hợp; NodeLocal DNSCache có thể dùng IP link-local và không khớp policy mẫu. Không sửa policy thành egress `0.0.0.0/0` chỉ để DNS hoạt động. Test qua Pod IP trước để cô lập vấn đề DNS khỏi vấn đề ingress/egress tới backend.

```bash
kubectl --context "$CTX" -n kube-system get pods --show-labels
kubectl --context "$CTX" apply -f 40-allow-minimum.yaml
kubectl --context "$CTX" -n "$NS" get networkpolicy

# Kỳ vọng thành công: frontend gửi HTTP tới backend:8080.
kubectl --context "$CTX" -n "$NS" exec deploy/frontend -- \
  wget -qO- -T 3 http://backend:8080

# Kỳ vọng thất bại: outsider không thuộc role=frontend.
kubectl --context "$CTX" -n "$NS" exec outsider -- \
  wget -qO- -T 3 http://backend:8080
```

Nếu frontend thành công và outsider thất bại, cả mô hình ingress/egress hợp lý cho **luồng cụ thể** đã được kiểm chứng. Tuy nhiên, không thể suy rằng mọi egress ngoài policy đều bị chặn trên mọi dataplane chỉ từ một phép thử. Nên thêm test tới một Pod đích khác trong namespace hoặc endpoint thử được kiểm soát để kiểm tra ý định deny, và kiểm tra logs/flow records của CNI nếu có.

### Phân biệt ba trường hợp lỗi

| Phép thử | Kết quả | Điều cần phân tích |
| --- | --- | --- |
| `wget http://backend:8080` từ frontend báo `bad address` | DNS thất bại | Kiểm tra DNS egress policy, nhãn/namespace CoreDNS, NodeLocal DNSCache; thử Pod IP |
| Gọi trực tiếp `backend PodIP:8080` từ frontend timeout | Khả năng ingress/egress hoặc dataplane | Kiểm tra nhãn Pod, `policyTypes`, port, listener, CNI implementation |
| Frontend thành công nhưng outsider cũng thành công | Allow quá rộng hoặc CNI không enforce | Kiểm tra policy khác, label `outsider`, namespace thực và plugin mạng |

### Vì sao ingress và egress phải được phép đồng thời?

Nếu backend bị cô lập ingress, chỉ mở **egress của frontend** sẽ chưa đủ. Nếu frontend bị cô lập egress, chỉ mở **ingress vào backend** cũng chưa đủ. Phản hồi của kết nối đã được cho phép thường được cơ chế mạng theo dõi trạng thái kết nối cho phép trở lại; không cần thêm một policy mở mọi chiều phản hồi. Hành vi cụ thể phải được xác nhận trên CNI đang sử dụng.

## 8. Kiểm thử Pod Security Admission: chặn Pod đặc quyền

Ta tạo một **manifest không an toàn nhưng chỉ dùng server-side dry-run**, không triển khai Pod đặc quyền thật. Lưu thành `50-rejected-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: must-be-rejected
  namespace: sec-lab
spec:
  containers:
    - name: unsafe
      image: busybox:1.36.1
      command: ["sleep", "60"]
      securityContext:
        privileged: true
        runAsNonRoot: false
```

```bash
# Không tạo Pod thật: chỉ gửi yêu cầu dry-run tới API server.
kubectl --context "$CTX" apply --dry-run=server -f 50-rejected-pod.yaml

# Kỳ vọng Pod không tồn tại sau phép thử.
kubectl --context "$CTX" -n "$NS" get pod must-be-rejected
```

**Kết quả kỳ vọng:** API server **từ chối** yêu cầu đầu với lỗi liên quan Pod Security `restricted`: `privileged=true`, `allowPrivilegeEscalation`, khả năng chạy root, seccomp/capabilities và các trường không đạt yêu cầu. Không cần khớp chính xác câu chữ lỗi vì nó phụ thuộc phiên bản server. Nếu dry-run **được chấp nhận**, đừng áp thật; cần điều tra label namespace, PodSecurity admission plugin, các ngoại lệ admission và quyền/phiên bản cluster. `--dry-run=client` **không** thực hiện cùng phép kiểm tra admission server như lệnh trên.

### Pod Security khác RBAC như thế nào?

RBAC xác định **ai được gửi thao tác** như `create pods` qua Kubernetes API. Pod Security Admission kiểm tra **Pod được tạo có thỏa quy chuẩn bảo mật không**, dù người tạo có quyền create Pod. Nếu user có quyền tạo Pod nhưng Pod `privileged` bị `restricted` từ chối, hai cơ chế đang phối hợp như thiết kế. Tương tự, Pod `restricted` vẫn có thể bị RBAC từ chối khi một danh tính không có quyền `create pods`; tuân thủ Pod Security không tự cấp quyền Kubernetes API.

## 9. Kiểm tra trạng thái thực tế và ghi bằng chứng

Một bài lab đạt không chỉ có YAML đúng; cần đọc trạng thái runtime và phân loại **lỗi do RBAC**, **lỗi admission** hay **lỗi networking**. Thu thập các lệnh quan sát sau:

```bash
kubectl --context "$CTX" -n "$NS" get sa,role,rolebinding
kubectl --context "$CTX" -n "$NS" get pods -o wide --show-labels
kubectl --context "$CTX" -n "$NS" describe deployment backend
kubectl --context "$CTX" -n "$NS" get svc,endpointslice
kubectl --context "$CTX" -n "$NS" get networkpolicy -o wide
kubectl --context "$CTX" -n "$NS" describe networkpolicy allow-backend-from-frontend
kubectl --context "$CTX" -n "$NS" get events --sort-by=.lastTimestamp
```

Với CNI hỗ trợ flow logs/policy tracing, có thể kiểm tra kết nối nào được allow/drop; tên metric, log và công cụ **phụ thuộc provider/CNI** (Calico, Cilium, Antrea và các giải pháp khác). Không có một lệnh `kubectl` chuẩn phổ quát cho mọi flow log. Pod Security Admission có thể ghi audit annotation cho vi phạm tùy cấu hình audit; nếu không truy cập audit log, vẫn có thể dùng lỗi từ `dry-run=server` làm bằng chứng admission.

### Bảng nghiệm thu để điền

| ID | Phép thử | Kỳ vọng | Bằng chứng cần ghi | Trạng thái |
| --- | --- | --- | --- | --- |
| T01 | `get configmap/lab-public-settings` với `frontend-sa` | `yes` | `kubectl auth can-i` hoặc kiểm tra tương đương được ủy quyền | Chưa chạy |
| T02 | `get secrets` với `frontend-sa` | `no` | Kết quả authorization; kiểm tra binding khác nếu không đúng | Chưa chạy |
| T03 | `update deployments.apps` với `frontend-sa` | `no` | Kết quả authorization | Chưa chạy |
| T04 | Pod backend/frontend/outsider được admission và Ready | Thành công | Pod conditions, `rollout status`, không có admission error | Chưa chạy |
| T05 | Pod privileged qua server-side dry-run | Bị từ chối | Thông báo `restricted`, không tạo Pod | Chưa chạy |
| T06 | Trước default-deny, frontend/outsider gọi backend | Thành công nếu không có policy khác | HTTP body hoặc chẩn đoán baseline | Chưa chạy |
| T07 | Sau default-deny, frontend/outsider gọi backend PodIP | Thất bại | Exit status/error, dataplane policy thực thi | Chưa chạy |
| T08 | Sau allow-list, frontend gọi backend | Thành công | `sec-lab backend OK` từ Service hoặc PodIP | Chưa chạy |
| T09 | Sau allow-list, outsider gọi backend | Thất bại | Timeout/drop, không do DNS-only | Chưa chạy |
| T10 | Kiểm tra DNS và luồng ngoài whitelist | Chỉ các luồng đã duyệt hoạt động | DNS lookup và trace/flow test môi trường | Chưa chạy |

Không điền `PASS` cho một bước khi thực tế chưa chạy. Khi lưu log/screenshots, **ẩn token, dữ liệu nhạy cảm, kubeconfig và Secret**. Tài liệu nghiệm thu nên ghi cluster/namespace, phiên bản Kubernetes, CNI, image digest, thời điểm UTC, lệnh thử, expected/actual và người thực hiện. Các kết quả `yes/no` trong bảng này là **kỳ vọng**, không phải kết quả đã chạy trên cluster thật.

## 10. Các bài tập mở rộng có kiểm soát

### Bài tập A — Thử sai RoleBinding subject

**Kịch bản:** Đổi tên subject trong một bản sao RoleBinding từ `frontend-sa` thành `frontend-sa-typo`. Hỏi `can-i get configmap/lab-public-settings` còn `yes` không. **Dự kiến:** không, nếu ServiceAccount thật không có quyền từ binding khác. Sau khi xác minh, khôi phục RoleBinding từ manifest chuẩn. Thực hiện trong namespace lab, không sửa binding production.

### Bài tập B — Test nhãn Pod và tính cộng gộp NetworkPolicy

**Kịch bản:** Dùng một Pod client mới có nhãn `role=outsider`; nó bị chặn, sau đó cân nhắc thay nhãn client thành `role=frontend`. **Dự kiến:** Pod có nhãn được policy chọn có thể được phép kết nối theo rule. **Bài học:** NetworkPolicy tin vào **nhãn do API ghi nhận**; nếu người dùng được tạo/sửa Pod mang nhãn `frontend`, họ có thể tìm cách hưởng chính sách mạng đó. Muốn cô lập tenant, phải phối hợp **RBAC/admission policy hạn chế việc gán nhãn nhạy cảm, namespace boundaries và CNI policy**. Không coi nhãn Pod tự nó là danh tính không thể giả mạo.

### Bài tập C — Sửa một chiều NetworkPolicy

**Kịch bản:** Xóa tạm policy `allow-frontend-to-backend` trong một namespace lab đã được phê duyệt, giữ policy backend ingress. **Dự kiến:** frontend lại không truy cập backend được vì egress còn default-deny. Khôi phục rule từ Git/YAML, kiểm tra HTTP. Không làm thử trên production vì có thể gây gián đoạn ứng dụng thật.

### Bài tập D — Pod thiếu `runAsNonRoot`

**Kịch bản:** Tạo một bản sao manifest Pod chỉ để `kubectl apply --dry-run=server`, bỏ `runAsNonRoot` và `runAsUser`, giữ mọi thứ khác. **Dự kiến:** mức `restricted` từ chối do thiếu khai báo chạy non-root (tùy phiên bản và các điều kiện tương ứng). Không hạ nhãn namespace thành `privileged` để “cho pass”.

### Bài tập E — Test DNS riêng với dataplane

**Kịch bản:** Frontend kết nối được backend qua Pod IP nhưng `wget http://backend:8080` trả lỗi DNS. **Dự kiến:** lỗi nằm ở path DNS hoặc policy egress tới DNS; đọc label/namespaces của CoreDNS, địa chỉ resolver `/etc/resolv.conf`, NodeLocal DNSCache và CNI. Mở **chỉ đường DNS cần thiết**, kiểm tra lại Service. Không dùng egress mọi địa chỉ như một cách chữa vĩnh viễn.

## 11. Xử lý sự cố thường gặp

| Triệu chứng | Giả thuyết hợp lý | Bước kiểm tra ưu tiên |
| --- | --- | --- |
| Pod bị từ chối với `violates PodSecurity` | Pod không đạt `restricted` hoặc thêm policy tổ chức | Kiểm tra UID, `runAsNonRoot`, `allowPrivilegeEscalation`, seccomp, capabilities, host namespaces, volume type |
| `can-i --as` trả `Forbidden` | Người thử thiếu quyền impersonate | Kiểm tra quyền người dùng thực, nhờ admin test; không kết luận Role sai |
| `can-i get secrets` trả `yes` | Có RoleBinding/ClusterRoleBinding khác cấp quyền | Kiểm tra binding chọn SA/nhóm và admission/policy nền tảng |
| Backend Pod `ImagePullBackOff` | Registry không truy cập hoặc image sai | `describe pod`, imagePullSecret, registry; NetworkPolicy egress của Pod không điều khiển toàn bộ image pull của node |
| Backend Pod `CrashLoopBackOff` | Lệnh shell/httpd lỗi, thiếu quyền ghi volume, OOM | Logs, Pod events, volume mount, seccomp; chưa suy là policy mạng |
| Pod `Ready` nhưng Service không có endpoint | Service selector sai, readiness chưa đạt hoặc EndpointSlice vấn đề | So sánh labels/selector, Pod Ready và EndpointSlice |
| Cả frontend và outsider bị timeout sau allow-list | DNS policy sai, CNI không hoạt động, nhãn/port sai hoặc rule thiếu một chiều | Test Pod IP, xem `spec.podSelector`, `ingress/egress`, logs CNI |
| Outsider vẫn gọi backend thành công | Có allow rule rộng khác hoặc CNI không enforce, outsider có nhãn được phép | Liệt kê toàn bộ NetworkPolicy, xác nhận namespace/labels và flow logs |
| DNS không hoạt động sau default-deny | DNS UDP/TCP 53 bị chặn, NodeLocal DNSCache hoặc nhãn CoreDNS khác | Xem resolver/config CNI, sửa DNS egress đúng đích |
| NetworkPolicy object tạo được nhưng kết quả test không đổi | CNI thiếu chức năng thực thi NetworkPolicy | Xác minh khả năng CNI và provider; API object tồn tại không bảo đảm enforce |

### Đừng dùng cách “sửa nhanh” làm mất mục tiêu bảo mật

- Không cấp `cluster-admin` cho ServiceAccount chỉ vì một lệnh API trả `Forbidden`.
- Không thêm `privileged: true`, `runAsUser: 0` hoặc tắt seccomp để vượt lỗi startup khi chưa có phân tích nguyên nhân.
- Không mở NetworkPolicy `ingress: - {}` hoặc egress mọi địa chỉ `0.0.0.0/0` chỉ để làm bài test HTTP pass.
- Không dùng một Pod đang chạy với `hostNetwork` làm client duy nhất để kiểm thử network isolation; hành vi NetworkPolicy có thể khác.
- Không chỉ test bằng tên Service: lỗi DNS có thể che lỗi ingress/egress; cần phép thử PodIP có kiểm soát.
- Không coi `Role` có các rule hạn chế là đủ nếu ServiceAccount còn được binding khác cấp quyền rộng.
- Không dùng `kubectl auth can-i` thay thế mọi phép thử thực tế: authorization, token authentication, admission và dataplane là các lớp khác nhau.

## 12. Thu dọn lab và bảo đảm không xóa nhầm tài nguyên

Các manifest trong bài chỉ tạo object có phạm vi namespace (cộng với chính Namespace đó), nên có thể dọn bằng cách xóa **namespace lab**. Đây là thao tác **phá hủy toàn bộ tài nguyên trong namespace**, bao gồm mọi PVC/Secret/Pod mà người khác có thể đã thêm; chỉ thực hiện nếu chắc chắn `sec-lab` được tạo riêng cho cuộc thực hành và không có dữ liệu cần giữ.

```bash
# Quan sát lại context/namespace trước thao tác phá hủy.
kubectl config get-contexts
kubectl --context "$CTX" get namespace "$NS" --show-labels
kubectl --context "$CTX" -n "$NS" get all
kubectl --context "$CTX" -n "$NS" get networkpolicy,role,rolebinding,serviceaccount,configmap

# CHỈ trên cluster/namespace lab do bạn sở hữu; không chạy trên production.
kubectl --context "$CTX" delete namespace "$NS" --wait=true

# Kỳ vọng NotFound sau cleanup.
kubectl --context "$CTX" get namespace "$NS"
```

Nếu namespace còn ở trạng thái `Terminating`, đừng tự ý xóa finalizer. Kiểm tra tài nguyên còn sót và controller chịu trách nhiệm; trong môi trường có PV/cloud resource, xác minh reclaim policy và các tài nguyên ngoài Kubernetes đã được dọn đúng quy trình. Nếu namespace không do bạn tạo, **không dùng lệnh xóa namespace**; thay bằng cách dọn chính những object mình sở hữu sau khi xác nhận owner.

## 13. Tổng kết và checklist vận hành thực tế

Một mô hình **least privilege** phải trả lời được ba câu hỏi độc lập:

1. **Ai được thao tác gì trên API?** → ServiceAccount, RBAC Role/RoleBinding và effective permissions; chỉ cấp verbs/resources/resourceNames thực sự cần.
2. **Pod được phép chạy với đặc quyền đến đâu?** → Pod Security Standards/Admission `restricted`, securityContext và các admission policy bổ sung; không root, không leo thang đặc quyền, seccomp và capabilities hợp lý.
3. **Pod được phép giao tiếp với ai, bằng giao thức/cổng nào?** → NetworkPolicy default-deny + allow-list hướng ingress/egress, có kiểm chứng dataplane và đường DNS thật.

| Hạng mục | Tiêu chí trước production |
| --- | --- |
| Phạm vi triển khai | Đúng context/namespace, owner và hệ thống quản lý GitOps; không nhầm môi trường |
| Danh tính | ServiceAccount riêng cho workload; không mount token nếu không dùng API |
| RBAC | Quyền tối thiểu theo namespace, resource và verb; kiểm tra cả quyền bị từ chối và binding ngoài dự kiến |
| Pod Security | Policy phù hợp mức bảo mật, kiểm chứng các Pod đang chạy và admission từ chối trường hợp trái chuẩn |
| NetworkPolicy | Deny mặc định, allow đúng nhãn, namespace, TCP/UDP port; kiểm tra cả ingress và egress |
| DNS và phụ thuộc | Chỉ mở DNS/đích thật cần thiết; cân nhắc NodeLocal DNSCache, CNI và service mesh |
| Bảo vệ label | Người dùng không được tùy ý tạo Pod mang nhãn đặc quyền vượt ranh giới tenant |
| Observability | Có event/audit và flow logs hoặc phép thử allow/deny được ghi bằng chứng |
| Khả dụng | Probes, Service/EndpointSlice, CNI, resource requests và rollout được giám sát |
| Thay đổi an toàn | Review manifest, server-side dry-run/diff, canary, phương án rollback và kiểm thử sau thay đổi |

### Câu hỏi tự kiểm tra

1. Vì sao một ServiceAccount chỉ cần `get` một ConfigMap không nên có `list` mọi ConfigMap hay `get secrets`?
2. `RoleBinding` có scope namespace khác gì `ClusterRoleBinding`? Có thể dùng ClusterRole trong RoleBinding mà vẫn giới hạn namespace không?
3. Vì sao Pod Security Admission `restricted` không thay thế RBAC hoặc NetworkPolicy?
4. `PodSecurityPolicy` còn là giải pháp phù hợp cho Kubernetes hiện đại không? Công cụ thay thế trong lab là gì?
5. Khi tạo default-deny egress, tại sao `wget http://backend:8080` có thể báo `bad address` thay vì timeout TCP?
6. Vì sao cần **cả** egress của frontend và ingress của backend? Hai policy có thứ tự ưu tiên không?
7. `namespaceSelector` và `podSelector` nằm trong cùng một phần tử `to` khác gì so với hai phần tử riêng biệt?
8. Nếu Pod `role=outsider` truy cập backend được dù đã tạo NetworkPolicy, những nguyên nhân nào phải được loại trừ?
9. `automountServiceAccountToken: false` ảnh hưởng gì đến Pod cần gọi Kubernetes API? Nó có xóa RoleBinding hay không?
10. Trong trường hợp `kubectl auth can-i --as` trả `Forbidden`, bạn phân biệt lỗi impersonation với thiếu quyền của ServiceAccount như thế nào?
11. Vì sao policy dựa trên Pod label không đủ để tạo ranh giới bảo mật giữa các tenant được phép tự gán label?
12. Các bước nghiệm thu nào chứng minh mô hình least privilege hoạt động trên **cluster thực**, chứ không chỉ có YAML hợp lệ?

### Tài liệu tham khảo chính thức

- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role, ClusterRole, RoleBinding, ServiceAccount và tính cộng gộp quyền.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): `privileged`, `baseline`, `restricted` và các security context yêu cầu.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): chế độ `enforce`, `audit`, `warn` theo namespace label.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): lựa chọn Pod, default-deny, ingress/egress và additive rules.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính workload và quản lý token.
- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID, capabilities, privilege escalation, seccomp và filesystem.
- [Kubernetes — Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): các bước xác thực/ủy quyền và quan hệ với admission.
