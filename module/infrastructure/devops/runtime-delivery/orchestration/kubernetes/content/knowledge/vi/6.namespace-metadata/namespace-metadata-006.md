# Sử dụng annotation cho thông tin bổ sung và tích hợp công cụ trong Kubernetes

## Mục tiêu học tập

Kubernetes cung cấp hệ thống **metadata** để nhận diện, phân nhóm và bổ sung ngữ cảnh cho đối tượng API. Trong đó, **annotation** là cơ chế gắn thông tin không dùng để lựa chọn đối tượng bằng selector: tài liệu vận hành, dấu vết thay đổi, thông số cho controller hoặc chỉ dẫn tích hợp công cụ. Sử dụng đúng annotation giúp kết nối quy trình triển khai, giám sát và xử lý sự cố workload với các công cụ xung quanh cluster.

Sau bài học, bạn có thể:

1. Phân biệt `metadata.name`, `namespace`, `labels` và `annotations`; chọn label hay annotation theo mục đích.
2. Đọc và viết annotation đúng cú pháp key/value trong YAML; hiểu phạm vi, giới hạn và quy tắc đặt tên.
3. Xác định annotation nằm ở Namespace, Deployment, Pod hay Pod template; hiểu annotation nào ảnh hưởng rollout.
4. Thao tác `kubectl annotate`, `apply`, `patch`, `get` và `diff` để quan sát, bổ sung, sửa hoặc xóa annotation.
5. Giải thích cách các controller/operator có thể tiêu thụ annotation để tích hợp chứng chỉ, giám sát hay service mesh và cách khắc phục lỗi khi annotation không tạo hiệu ứng mong muốn.
6. Áp dụng các nguyên tắc bảo mật, RBAC, field ownership và GitOps để tránh rò rỉ thông tin hoặc xung đột cấu hình.

## 1. Annotation nằm ở đâu trong mô hình Kubernetes?

Đối tượng Kubernetes thông thường có các trường nhận diện và cấu hình:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
  labels:
    app: web
    environment: lab
  annotations:
    docs.example.com/runbook: "https://example.com/runbooks/web"
    docs.example.com/owner: "platform-team"
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
~~~

Trong ví dụ này:

- `metadata.name` xác định tên Deployment là `web`; `metadata.namespace` chỉ ra đối tượng thuộc namespace `demo`.
- `metadata.labels` chứa các nhãn ngắn dùng để phân nhóm, lọc và lựa chọn đối tượng.
- `metadata.annotations` chứa thông tin bổ sung mà ta muốn lưu cùng đối tượng, như địa chỉ runbook hoặc nhóm phụ trách.
- `spec` khai báo trạng thái mong muốn của Deployment. Annotation tự nó **không** tạo Pod hoặc quyết định số replica.

Annotation là một map gồm các cặp **chuỗi khóa → chuỗi giá trị**, được lưu trong metadata của đối tượng Kubernetes API. Kubernetes lưu và trả về dữ liệu này; việc một annotation cụ thể có thay đổi hành vi hệ thống hay không phụ thuộc vào **thành phần biết đọc và xử lý khóa ấy**.

~~~mermaid
flowchart LR
    M["Manifest YAML<br/>metadata.annotations"]
    API["kube-apiserver<br/>lưu đối tượng API"]
    C["Controller / operator / công cụ<br/>theo dõi và diễn giải key"]
    D["Hành vi tích hợp<br/>chứng chỉ, giám sát, cấu hình"]
    M -->|"apply"| API
    API -->|"list / watch"| C
    C -->|"nếu có hỗ trợ"| D
    D -.->|"có thể cập nhật tài nguyên qua API"| API
~~~

Không phải annotation nào cũng được Kubernetes core xử lý. Ví dụ `docs.example.com/runbook` chỉ lưu thông tin tham khảo; nếu không có công cụ sử dụng khóa này, nó không làm thay đổi hành vi Pod, Service hay Deployment.

## 2. Chọn label hay annotation?

Labels và annotations cùng nằm trong `metadata`, nhưng thiết kế cho mục đích khác nhau.

| Tiêu chí | Label | Annotation |
|---|---|---|
| Chức năng chính | Phân loại, chọn tập đối tượng | Lưu thông tin bổ sung hoặc tham số cho tích hợp |
| Ví dụ | `app: web`, `environment: lab` | `docs.example.com/runbook: "https://..."` |
| Label selector | **Có**: `-l app=web`, Service selector, Deployment selector | **Không**: Kubernetes không có annotation selector chuẩn tương đương label selector |
| Kiểu dữ liệu | Map chuỗi → chuỗi | Map chuỗi → chuỗi |
| Giá trị | Bị giới hạn cú pháp hơn, phù hợp giá trị ngắn | Có thể chứa văn bản dài hoặc chuỗi được định dạng, nhưng vẫn chịu giới hạn kích thước |
| Thay đổi giá trị | Có thể ảnh hưởng đối tượng được selector chọn | Chỉ gây hiệu ứng khi thành phần liên quan đọc và xử lý |

Ví dụ Service sau dùng **label** để chọn Pod:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo
  annotations:
    docs.example.com/owner: "platform-team"
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

Service nhìn `spec.selector.app: web` và nhãn trên Pod để xác định backend. Annotation `docs.example.com/owner` ở Service không được dùng để chọn Pod. Nếu cần truy vấn tập đối tượng bằng `kubectl get pods -l ...` hoặc để controller chọn đối tượng, nên dùng label.

**Quy tắc thực hành:** thông tin cần **lọc và chọn** thì dùng label; thông tin để **giải thích, mô tả nguồn gốc, liên kết tài liệu hoặc cấu hình công cụ** thì cân nhắc annotation. Đừng cố đưa một đoạn JSON dài vào label để tiện lưu trữ.

## 3. Quy tắc key, value và phạm vi của annotation

### 3.1. Cấu trúc khóa

Một annotation key có thể có dạng:

~~~text
<dns-subdomain>/<name>
~~~

Ví dụ:

~~~yaml
metadata:
  annotations:
    docs.example.com/runbook: "https://example.com/runbooks/web"
    ops.example.com/incident-id: "INC-1042"
    example.com/owner: "team-platform"
~~~

Trong đó:

- Tiền tố trước dấu `/` là một DNS subdomain (tối đa 253 ký tự) để nhận diện chủ sở hữu quy ước. Tiền tố là tùy chọn về cú pháp nhưng nên dùng trong tích hợp và quy trình nhóm để tránh trùng tên.
- Phần tên sau dấu `/` dài tối đa 63 ký tự; phải bắt đầu và kết thúc bằng ký tự chữ hoặc số, ở giữa có thể dùng chữ, số, dấu `-`, `_`, `.`.
- Các tiền tố `kubernetes.io/` và `k8s.io/` được dành cho các thành phần Kubernetes. Không tự đặt khóa tùy ý dưới những tiền tố này.
- Không đặt một khóa chung như `owner` nếu nhiều nhóm/công cụ có thể cùng sử dụng; dùng tiền tố do tổ chức kiểm soát để chỉ rõ ai định nghĩa ý nghĩa của nó.

Các tên miền `example.com` trong bài chỉ dành cho minh họa. Ở tổ chức thực, dùng miền DNS mà tổ chức sở hữu hoặc quy ước đã được thống nhất.

### 3.2. Giá trị luôn là chuỗi

Ngay cả khi giá trị biểu thị số hoặc boolean, Kubernetes vẫn yêu cầu **annotation value là string**:

~~~yaml
metadata:
  annotations:
    ops.example.com/revision: "12"
    ops.example.com/enabled: "true"
    ops.example.com/summary: "Tạo bởi pipeline triển khai"
    ops.example.com/notes: |
      Liên hệ đội trực khi có cảnh báo.
      Xem runbook trước khi thực hiện rollback.
~~~

Tránh viết `revision: 12` hoặc `enabled: true` mà không có dấu ngoặc kép: YAML parser sẽ hiểu giá trị thành số/boolean, trong khi API schema của annotation yêu cầu chuỗi và có thể từ chối manifest. Nếu cần lưu JSON dưới một annotation, bản thân JSON phải được biểu diễn như **một chuỗi**:

~~~yaml
metadata:
  annotations:
    ops.example.com/routing: '{"tier":"frontend","priority":2}'
~~~

Giá trị annotation có thể chứa ký tự và văn bản mở rộng, nhưng nó không thay thế hệ thống lưu trữ tài liệu hoặc cấu hình lớn. Kubernetes đặt giới hạn tổng kích thước annotation trên một đối tượng (thường tối đa **256 KiB**). Giữ annotation gọn để tránh tăng kích thước đối tượng API và áp lực đồng bộ/quan sát.

### 3.3. Một namespace không tự truyền annotation xuống Pod

Annotation trên Namespace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo
  annotations:
    ops.example.com/contact: "platform-team"
~~~

Annotation này gắn với **chính đối tượng Namespace**. Kubernetes core **không tự sao chép** `ops.example.com/contact` vào mọi Deployment/Pod/Service của namespace. Một admission webhook hoặc controller được cài đặt thêm có thể chủ động đọc annotation Namespace và tạo/điều chỉnh đối tượng theo quy tắc riêng, nhưng đó là hành vi của tích hợp.

Vì vậy, khi một công cụ yêu cầu annotation trên **Pod**, đặt nó ở Namespace hoặc Deployment top-level không mặc nhiên mang lại hiệu ứng tương đương.

## 4. Annotation ở các cấp đối tượng: vì sao vị trí quan trọng?

Cùng một key có thể đặt ở những vị trí rất khác nhau:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
  annotations:
    docs.example.com/runbook: "https://example.com/runbooks/web"
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
      annotations:
        ops.example.com/config-revision: "1"
    spec:
      containers:
        - name: nginx
          image: nginx:stable
~~~

| Nơi đặt | Đối tượng mang annotation | Kết quả thực tế |
|---|---|---|
| `Deployment.metadata.annotations` | Deployment | Bổ sung metadata cho chính Deployment; thông thường không làm đổi Pod template và không tự kích hoạt rollout. |
| `Deployment.spec.template.metadata.annotations` | **Pod template** của Deployment | Pod mới do Deployment tạo sẽ có annotation đó; thay Pod template là thay đổi dẫn tới rollout Deployment. |
| `Pod.metadata.annotations` | Pod cụ thể | Áp dụng cho Pod đó; việc sửa Pod live không mặc nhiên làm Deployment thay template. |
| `Namespace.metadata.annotations` | Namespace | Thông tin mức namespace; chỉ có hiệu ứng lên đối tượng khác nếu thành phần hỗ trợ diễn giải. |
| `Service.metadata.annotations` | Service | Có thể cung cấp cấu hình cho controller mạng/LoadBalancer tương ứng, nếu triển khai đó hỗ trợ khóa đã dùng. |
| `Ingress.metadata.annotations` | Ingress | Thường được các Ingress controller hoặc công cụ chứng chỉ đọc, tùy triển khai. |

### Annotation và rollout Deployment

Deployment tạo/điều chỉnh ReplicaSet dựa trên **Pod template**. Do đó:

- Thay `metadata.annotations` ở Deployment top-level chỉ thay metadata của đối tượng Deployment; thường không thay ReplicaSet hoặc Pod đang chạy.
- Thay `spec.template.metadata.annotations` làm Pod template thay đổi, thường tạo một ReplicaSet mới và triển khai theo `strategy` của Deployment.
- Annotation ở Pod template được sao chép vào **những Pod mới tạo** từ template đó. Nó không phải lệnh ghi lại annotation lên tất cả Pod cũ ngay lập tức.

Một ví dụ quen thuộc là lệnh:

~~~bash
kubectl -n demo rollout restart deployment/web
~~~

`kubectl rollout restart` thay đổi Pod template của Deployment, thường đặt annotation `kubectl.kubernetes.io/restartedAt` vào `spec.template.metadata.annotations`. Chính **sự thay đổi template** khiến Deployment rollout Pod mới; không nên suy rộng rằng một annotation bất kỳ ở mọi cấp luôn khiến container khởi động lại.

## 5. Annotation hỗ trợ tích hợp công cụ như thế nào?

Nhiều controller/operator quan sát đối tượng qua Kubernetes API. Khi gặp annotation có key mà chúng hiểu, chúng có thể thay đổi cấu hình, tạo thêm tài nguyên hoặc điều khiển hạ tầng bên ngoài. Đây là **hợp đồng** giữa chủ sở hữu annotation và thành phần tiêu thụ; Kubernetes chỉ cung cấp cơ chế metadata chung.

### 5.1. Ví dụ tích hợp thường gặp

| Tích hợp | Annotation minh họa | Đối tượng / ý nghĩa | Điều kiện để có hiệu ứng |
|---|---|---|---|
| **Runbook / inventory nội bộ** | `docs.example.com/runbook` | Gắn liên kết xử lý sự cố ở Deployment | Công cụ vận hành hoặc con người phải đọc key này. |
| **cert-manager ingress-shim** | `cert-manager.io/cluster-issuer` | Gợi ý ClusterIssuer để tạo chứng chỉ cho Ingress tương ứng | cert-manager và cấu hình ingress-shim phải được cài; Ingress/TLS hợp lệ. |
| **Prometheus discovery kiểu annotation** | `prometheus.io/scrape` | Một số cấu hình scrape đọc key này trên Pod hoặc Service | Prometheus/agent phải **được cấu hình** để diễn giải annotation; đây không phải quy tắc tự động của mọi Prometheus Operator. |
| **Istio sidecar injection** | `sidecar.istio.io/inject` | Điều khiển injection cho Pod trong những chế độ/cấu hình Istio hỗ trợ | Cần Istio webhook/injection phù hợp và phải áp dụng khi Pod được tạo. |
| **Helm release metadata** | `meta.helm.sh/release-name` | Thông tin thuộc quyền sở hữu của Helm trên resource do Helm quản lý | Helm ghi và quản lý metadata; không tự sửa thủ công để “nhận” resource khác. |
| **kubectl chọn container mặc định** | `kubectl.kubernetes.io/default-container` | Gợi ý container mặc định cho thao tác kubectl hỗ trợ trên Pod nhiều container | Dùng key và giá trị theo phiên bản/tài liệu kubectl. |

Các ví dụ về cert-manager, Prometheus, Istio và Helm minh họa **quy ước của công cụ**. Khả năng hỗ trợ và cách diễn giải có thể khác theo phiên bản, controller và chính sách cluster. Không sao chép annotation từ một giải pháp Ingress/Service mesh/monitoring sang giải pháp khác mà chưa kiểm tra tài liệu của chính tích hợp.

### 5.2. Tích hợp cert-manager: thông tin cần đặt đúng đối tượng

Trong một cluster **đã cài cert-manager** và có `ClusterIssuer` tên `letsencrypt-prod` được cấu hình, một Ingress có thể được gắn annotation sau:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web
  namespace: demo
  annotations:
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
spec:
  ingressClassName: example-controller
  tls:
    - hosts:
        - web.example.com
      secretName: web-tls
  rules:
    - host: web.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web
                port:
                  number: 80
~~~

Đây là **ví dụ kiến trúc**, không phải manifest sẵn sàng dùng: tên `ingressClassName`, tên ClusterIssuer, host/DNS, quyền ACME và Service backend phải phù hợp cluster thực tế. Annotation không tự cấp chứng chỉ nếu controller, Issuer hoặc điều kiện chứng thực tên miền còn thiếu. Khi debug cần kiểm tra cả Ingress, Certificate, CertificateRequest, Order/Challenge (nếu dùng ACME), Events và log controller tương ứng.

### 5.3. Tích hợp Prometheus: annotation không tự tạo hệ thống giám sát

Một quy ước thường thấy:

~~~yaml
metadata:
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/path: "/metrics"
    prometheus.io/port: "8080"
~~~

Các chuỗi trên chỉ có tác dụng **khi** Prometheus hoặc collector đã được cấu hình service discovery/relabeling để đọc chúng. Trong hệ dùng Prometheus Operator, thường có tài nguyên chuyên dụng như ServiceMonitor/PodMonitor; đặt annotation không đảm bảo metric được scrape. Ứng dụng vẫn phải thực sự phục vụ endpoint metrics ở cổng đã khai báo và có đường mạng/ủy quyền phù hợp.

### 5.4. Tích hợp admission webhook và sidecar

Một admission webhook có thể đọc annotation trên đối tượng Pod ngay khi yêu cầu tạo Pod đi qua kube-apiserver, sau đó quyết định có thêm container/volume hay không. Với các cơ chế này:

1. Annotation phải đặt ở vị trí được công cụ hỗ trợ (Pod, Pod template hoặc Namespace theo quy ước).
2. Webhook/controller phải được cài, đang hoạt động và được cấu hình cho namespace liên quan.
3. Thay annotation trên **Pod đang chạy** thường không thể quay ngược thời điểm admission đã diễn ra. Có thể cần rollout hoặc tạo Pod mới, theo quy trình an toàn.

Vì vậy khi “thêm annotation nhưng không có sidecar”, cần kiểm tra **tài liệu của integration + vị trí key + thời điểm Pod được tạo + trạng thái webhook**, thay vì kết luận Kubernetes bỏ qua annotation.

## 6. Thao tác annotation bằng kubectl

Các lệnh dưới đây dùng namespace `annotations-lab` làm ví dụ. Trước khi chạy thao tác ghi, luôn xác nhận cluster/context và namespace:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i patch deployments.apps -n annotations-lab
kubectl auth can-i patch namespaces
~~~

`kubectl auth can-i` kiểm tra quyết định phân quyền liên quan request, nhưng một thao tác vẫn có thể bị từ chối do admission webhook, validation hoặc chính sách khác.

### 6.1. Xem annotation

~~~bash
kubectl -n annotations-lab get deployment web -o yaml
kubectl -n annotations-lab describe deployment web
kubectl get namespace annotations-lab -o yaml
~~~

Nếu chỉ muốn lấy map annotation bằng JSONPath, trên Bash/zsh:

~~~bash
kubectl -n annotations-lab get deployment web \
  -o jsonpath='{.metadata.annotations}'

kubectl -n annotations-lab get deployment web \
  -o jsonpath='{.spec.template.metadata.annotations}'
~~~

Hai câu lệnh trả về **hai cấp metadata khác nhau**. Với JSONPath có khóa chứa dấu chấm hoặc dấu gạch chéo, biểu thức truy cập cần escape/quote đúng cách; lấy toàn bộ map hoặc xem YAML thường dễ kiểm tra hơn.

### 6.2. Thêm, cập nhật và xóa một annotation

Thêm annotation lên **chính đối tượng Deployment**:

~~~bash
kubectl -n annotations-lab annotate deployment web \
  docs.example.com/change-ticket="LAB-1042"
~~~

Nếu key đã tồn tại, muốn ghi đè bằng giá trị mới cần chủ động chọn `--overwrite`:

~~~bash
kubectl -n annotations-lab annotate deployment web \
  docs.example.com/change-ticket="LAB-1043" --overwrite
~~~

Để xóa một key annotation khỏi đối tượng (dấu gạch ngang **ở cuối key**):

~~~bash
kubectl -n annotations-lab annotate deployment web \
  docs.example.com/change-ticket-
~~~

Ba lệnh trên chỉ tác động đến annotation của Deployment top-level; chúng không làm thay đổi `spec.template.metadata.annotations`. Lệnh `annotate` yêu cầu quyền thích hợp; trong một số môi trường policy hoặc actor khác có thể chặn/sửa lại dữ liệu.

### 6.3. Patch annotation ở Pod template

Muốn đổi `ops.example.com/config-revision` trên Pod template của Deployment:

~~~bash
# Bash/zsh: JSON Merge Patch, chỉ cập nhật map metadata.annotations trong template
kubectl -n annotations-lab patch deployment web --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"ops.example.com/config-revision":"2"}}}}}'

kubectl -n annotations-lab rollout status deployment/web --timeout=180s
kubectl -n annotations-lab get replicasets,pods -l app=web
~~~

Vì `spec.template` thay đổi, Deployment thường tạo revision/ReplicaSet mới. Nó còn phụ thuộc khả năng schedule, image, readiness và điều kiện cluster để hoàn tất rollout. Không xem lệnh `patch` thành công là bằng chứng các Pod mới đã Ready.

**Lưu ý:** cú pháp trích dẫn JSON mẫu ở trên dành cho Bash/zsh. PowerShell hoặc Windows CMD có quy tắc escape khác; có thể dùng `--patch-file` khi phiên bản kubectl hỗ trợ để tránh sai dấu nháy.

### 6.4. Khai báo trong YAML và apply có kiểm soát

Đối với annotation thuộc cấu hình ứng dụng dài hạn, nguồn quản lý nên là manifest được review qua Git/CI-CD/GitOps:

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml
~~~

`kubectl diff` có exit code `1` khi phát hiện khác biệt; đó không đồng nghĩa thao tác thất bại. Với client-side apply, sự khác nhau giữa manifest và resource live **không luôn** dẫn tới cùng một bản cập nhật nếu trường bị tác nhân khác sửa và cấu hình áp dụng trước đó không đổi. Vì vậy, khi thấy annotation “không quay về giá trị trong Git”, hãy kiểm tra field ownership và cách áp dụng, không tự động chạy lại lệnh vô hạn.

## 7. Thực hành hoàn chỉnh: Namespace, Deployment và annotation

**Mục tiêu:** tạo namespace riêng, thêm annotation dạng tài liệu vào Namespace/Deployment, kiểm chứng ảnh hưởng của annotation top-level so với Pod template, và dọn sạch sau lab. Cần một cluster thử nghiệm, kubeconfig đúng, quyền tạo/xóa namespace và triển khai workload. Không dùng các tên dưới đây trên production.

### Bước 1 — Tạo namespace có annotation

Xác nhận đúng context trước:

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
~~~

Lưu thành file `namespace.yaml`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: annotations-lab
  labels:
    purpose: training
  annotations:
    docs.example.com/purpose: "Thực hành metadata và annotation"
    docs.example.com/contact: "platform-team"
~~~

Áp dụng và kiểm tra:

~~~bash
kubectl apply --dry-run=server -f namespace.yaml
kubectl apply -f namespace.yaml
kubectl get namespace annotations-lab -o yaml
~~~

Quan sát metadata của chính Namespace. Không có Pod hay Deployment nào tự được tạo từ các annotation này.

### Bước 2 — Tạo Deployment/Service

Lưu thành file `web.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: annotations-lab
  labels:
    app: web
  annotations:
    docs.example.com/runbook: "https://example.com/runbooks/web"
    docs.example.com/owner: "platform-team"
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
      annotations:
        ops.example.com/config-revision: "1"
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: annotations-lab
  annotations:
    docs.example.com/owner: "platform-team"
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Chạy:

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl apply -f web.yaml
kubectl -n annotations-lab rollout status deployment/web --timeout=180s
kubectl -n annotations-lab get deployment,service,pods -o wide
kubectl -n annotations-lab get pods -l app=web --show-labels
~~~

Nếu rollout chưa hoàn tất vì không kéo được image, không có node đủ tài nguyên hoặc readiness chưa đạt, vẫn có thể thực hành **đọc metadata**. Bài học không giả định trạng thái production hay cluster lab luôn khỏe.

### Bước 3 — So sánh ba nơi đặt annotation

~~~bash
kubectl get namespace annotations-lab -o yaml
kubectl -n annotations-lab get deployment web -o yaml
kubectl -n annotations-lab get pods -l app=web -o yaml
~~~

Tìm các key:

| Vị trí | Key dự kiến | Điều cần nhận thấy |
|---|---|---|
| Namespace `metadata.annotations` | `docs.example.com/purpose` | Mô tả namespace, không tự lan sang Pod. |
| Deployment `metadata.annotations` | `docs.example.com/runbook` | Link runbook gắn với Deployment. |
| Deployment `spec.template.metadata.annotations` | `ops.example.com/config-revision` | Nội dung Pod template; Pod được tạo từ template có thể mang key này. |
| Pod `metadata.annotations` | `ops.example.com/config-revision` | Annotation được gắn vào Pod theo template khi Pod được tạo. |

Đối với Pod có nhiều controller/webhook, có thể xuất hiện **annotation bổ sung** không nằm trong YAML của bạn; hãy xác định nguồn của từng key trước khi xóa.

### Bước 4 — Sửa annotation top-level, kiểm tra không có rollout ngoài ý muốn

~~~bash
kubectl -n annotations-lab annotate deployment web \
  docs.example.com/change-ticket="LAB-1042"

kubectl -n annotations-lab get deployment web -o yaml
kubectl -n annotations-lab get replicasets -l app=web
~~~

Bạn vừa thay đổi `metadata.annotations` của Deployment, không thay `spec.template`. Thông thường sẽ không có ReplicaSet mới chỉ vì thao tác này. Hãy so sánh Pod/ReplicaSet trước và sau để kiểm chứng thay vì giả định từ thông báo `annotated`.

### Bước 5 — Sửa annotation trên Pod template và theo dõi rollout

~~~bash
kubectl -n annotations-lab patch deployment web --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"ops.example.com/config-revision":"2"}}}}}'

kubectl -n annotations-lab rollout status deployment/web --timeout=180s
kubectl -n annotations-lab get replicasets -l app=web
kubectl -n annotations-lab get pods -l app=web -o yaml
~~~

So sánh tên ReplicaSet, annotation trên Pod và trạng thái rollout. Nếu script GitOps/CI-CD quản lý manifest cũ với revision `"1"` thì nó có thể tạo thay đổi mới khi đồng bộ lại; đó là xung đột **nguồn quản lý**, không phải lỗi cú pháp annotation.

### Bước 6 — Dọn dẹp namespace lab

Xác minh lại context và tài nguyên:

~~~bash
kubectl config current-context
kubectl -n annotations-lab get deployments,services,pods
kubectl get namespace annotations-lab
~~~

Chỉ khi `annotations-lab` do bạn tạo cho bài học và không có dữ liệu hay workload của người khác:

~~~bash
kubectl delete namespace annotations-lab
~~~

Xóa namespace sẽ xóa các tài nguyên namespaced bên trong theo quy trình Kubernetes, có thể chờ finalizer và các thao tác cleanup. Không xóa cưỡng bức finalizer khi chưa hiểu hậu quả, đặc biệt nếu có storage, tài nguyên cloud hoặc controller bổ sung.

## 8. Bảo mật, quyền ghi và quản trị annotation

Annotation rất tiện nhưng **không phải nơi lưu thông tin bí mật**. Người có quyền đọc tài nguyên API thường có thể đọc cả annotation của tài nguyên đó. Không lưu token, mật khẩu, khóa riêng, chuỗi kết nối chứa credential hoặc thông tin người dùng nhạy cảm. Dùng Secret và các hệ thống quản lý bí mật phù hợp; ngay cả Secret cũng cần RBAC, mã hóa khi lưu và kiểm soát truy cập.

Một số quy tắc vận hành quan trọng:

1. **Quy định chủ sở hữu key:** mỗi nhóm/công cụ được cấp namespace khóa dựa trên tên miền hoặc quy ước tập trung; giải thích mục đích, kiểu giá trị và nơi đặt.
2. **Không giả định annotation vô hại:** admission webhook, controller hạ tầng hoặc công cụ CI/CD có thể coi giá trị annotation là cấu hình có hiệu lực. Thêm/sửa key nhạy cảm có thể kích hoạt thay đổi backend, bảo mật hoặc networking.
3. **Áp dụng RBAC tối thiểu:** ai được `patch`/`update` tài nguyên có thể thay metadata và ảnh hưởng công cụ tiêu thụ nó. Admission policy có thể chặn các key không được phép hoặc giá trị ngoài chuẩn.
4. **Quản lý cùng GitOps/Helm:** tránh sửa tay các annotation mà Helm, operator hoặc GitOps đang quản lý. Cập nhật nguồn cấu hình đúng nơi và tránh nhiều manager tranh cùng một field.
5. **Giới hạn dung lượng và độ phức tạp:** lưu liên kết tới runbook, issue hay hệ thống theo dõi thay vì nhúng log, cấu hình dài hoặc JSON lớn vào annotation.
6. **Không xem annotation là dữ liệu xác thực:** `ops.example.com/approved: "true"` chỉ là chuỗi; nếu dùng để kích hoạt hành vi nhạy cảm, controller phải tự kiểm tra nguồn tin, quyền và chính sách.
7. **Không dùng annotation thay selector:** Service, Deployment và lệnh `kubectl -l` dùng labels. Lưu routing metadata trong annotation không làm Service tự chọn Pod theo giá trị đó.

### Field ownership và xung đột cập nhật

Trong **server-side apply**, API server theo dõi manager của các trường qua `metadata.managedFields`. Khi hai manager cùng muốn sửa một annotation key với giá trị khác, có thể xảy ra conflict. Trong **client-side apply**, cách so sánh ba chiều và annotation `kubectl.kubernetes.io/last-applied-configuration` có thể khiến kết quả khác trực giác nếu một tác nhân khác đã sửa live.

Không giải quyết bằng cách tự động dùng `--force-conflicts` hoặc chạy `kubectl apply` lặp vô hạn. Trước tiên xác định **ai là nguồn cấu hình đáng tin cậy** cho key, sau đó thống nhất cách ghi và đồng bộ.

Đồng thời, cập nhật cùng một resource có thể gặp xung đột `resourceVersion` nếu có thay đổi đồng thời. Giá trị `resourceVersion` là mã opaque dùng cho cơ chế đồng bộ API; không tự cộng/trừ hoặc suy ra thời gian từ nó.

## 9. Chẩn đoán: annotation đã có nhưng tích hợp không hoạt động

Một lỗi phổ biến là annotation xuất hiện trong YAML nhưng không tạo ra hiệu ứng mong muốn. Lúc này phải kiểm tra cả **đối tượng có annotation** lẫn **thành phần có trách nhiệm đọc nó**.

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `kubectl apply` báo invalid annotation | Value không phải chuỗi, key sai định dạng, tổng kích thước vượt giới hạn | Xem thông báo validation; trích khóa/giá trị trong YAML và kiểm tra kiểu dữ liệu. |
| Service không chọn được backend theo annotation | Service selector dùng **labels**, không dùng annotations | So sánh `Service.spec.selector` với `Pod.metadata.labels` và EndpointSlice. |
| Thêm annotation vào Deployment nhưng Pod không đổi | Annotation đặt tại Deployment top-level, trong khi công cụ kỳ vọng Pod hoặc Pod template | Kiểm tra đường dẫn thực tế; chỉ thay Pod template nếu đúng yêu cầu và hiểu rollout. |
| Đổi annotation Namespace nhưng Pod cũ không được thay đổi | Kubernetes không tự lan metadata; admission xảy ra khi tạo Pod | Kiểm tra controller/injection policy; dùng rollout có kiểm soát nếu được hướng dẫn. |
| Annotation monitoring không có metrics | Collector không cấu hình đọc key, endpoint metrics lỗi hoặc mạng/RBAC chặn | Xem cấu hình discovery, target status, endpoint, log collector. |
| Chứng chỉ không được cấp | Thiếu controller, Issuer, quyền DNS hoặc cấu hình Ingress/TLS chưa đúng | Kiểm tra cert-manager resources, Events, log controller, thực thể DNS. |
| Annotation bị mất hoặc đổi lại sau vài giây | GitOps/Helm/operator hoặc người dùng khác đang reconcile | Xem manifest nguồn, managedFields, audit/event có sẵn và quy trình cập nhật. |
| Sửa annotation Pod nhưng không có sidecar | Webhook chỉ chạy khi Pod được tạo hoặc config chọn namespace/Pod khác | Kiểm tra vị trí annotation, thời điểm Pod creation, webhook/injector. |
| Patch annotation gây rollout ngoài dự kiến | Vô tình sửa `spec.template.metadata.annotations` | So sánh Deployment Pod template, ReplicaSet, revision và rollout conditions. |

Một quy trình kiểm tra ngắn:

~~~text
1. Key và value có đúng cú pháp, kiểu chuỗi không?
2. Annotation nằm ở đúng kind và đúng cấp metadata chưa?
3. Công cụ nào đọc annotation? Công cụ đó đã cài và hoạt động không?
4. Công cụ có quyền và cấu hình watch namespace/resource phù hợp không?
5. Tích hợp có áp dụng khi Pod được tạo hay đọc thay đổi liên tục?
6. Có manager khác ghi lại key hoặc policy từ chối thay đổi không?
7. Kết quả đã phản ánh vào resource, status, Events và log nào?
~~~

Các lệnh hữu ích:

~~~bash
kubectl -n annotations-lab get deployment web -o yaml
kubectl -n annotations-lab describe deployment web
kubectl -n annotations-lab get pods -l app=web -o wide
kubectl -n annotations-lab get events --sort-by=.lastTimestamp
~~~

Các lệnh trên chỉ giúp thấy phía đối tượng Kubernetes; khi kiểm tra cert-manager/Ingress controller/monitoring, còn cần quyền đọc namespace và tài nguyên của tích hợp tương ứng. Không kết luận lỗi thuộc về Kubernetes core chỉ vì có annotation mà công cụ chưa phản hồi.

## 10. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Annotation là label dài hơn.” | Chúng có cú pháp map tương tự, nhưng label dùng selector còn annotation phục vụ dữ liệu bổ sung/tích hợp. |
| “Thêm annotation là Kubernetes sẽ thực thi cấu hình đó.” | Phải có thành phần hỗ trợ key và có quyền xử lý. |
| “Annotation trên Namespace áp dụng tự động cho mọi Pod.” | Kubernetes core không tự sao chép; tích hợp có thể chủ động diễn giải Namespace. |
| “Annotation top-level ở Deployment sẽ restart Pod.” | Chỉ thay Pod template hoặc thao tác điều phối tương ứng mới thường kích hoạt rollout. |
| “Giá trị true/8080 trong annotation nên để boolean/số YAML.” | Annotation value trong API luôn là **chuỗi**. |
| “Annotation không nhạy cảm vì chỉ là ghi chú.” | Annotation được đọc qua API và có thể điều khiển webhook/controller. |
| “Mỗi công cụ Prometheus đều hiểu prometheus.io/scrape.” | Điều đó phụ thuộc cấu hình discovery và hệ thống giám sát cụ thể. |
| “Sửa tay key của Helm/GitOps là an toàn.” | Có thể gây tranh chấp quyền sở hữu trường hoặc bị tự động ghi đè. |

## 11. Câu hỏi tự kiểm tra

1. Bạn muốn Service chọn tất cả Pod thuộc `app=web`. Nên dùng label hay annotation? Vì sao?
2. Bạn muốn lưu URL runbook và ID phiếu thay đổi cùng Deployment. Annotation key nào phù hợp và vì sao nên có tiền tố tên miền?
3. Sự khác nhau giữa `metadata.annotations` và `spec.template.metadata.annotations` của Deployment là gì? Vị trí nào có thể gây rollout?
4. Thêm `cert-manager.io/cluster-issuer` vào Ingress nhưng không có Certificate. Bạn cần kiểm tra những thành phần nào trước khi kết luận annotation sai?
5. Vì sao `prometheus.io/scrape: "true"` không bảo đảm có metrics ngay trên cluster?
6. Một file YAML có `ops.example.com/enabled: true` trong annotations. API server có thể từ chối vì điều gì và sửa như thế nào?
7. Nếu hai nhóm cùng sửa key `ops.example.com/owner` trên Deployment qua GitOps và `kubectl annotate`, chuyện gì có thể xảy ra? Bạn sẽ xác định nguồn quản lý ra sao?
8. Sau khi thêm annotation ở Namespace, các Pod hiện có không có annotation đó. Có phải Kubernetes bị lỗi không?
9. Khi rollout do sửa annotation ở Pod template bị treo, các trường status, Events và đối tượng nào giúp tìm nguyên nhân?

**Ghi nhớ:** annotation là **metadata mở rộng theo hợp đồng**: Kubernetes lưu key/value; con người hoặc công cụ được cấu hình mới diễn giải ý nghĩa. Dùng label cho selector, annotation cho thông tin bổ sung và tích hợp; đặt annotation **đúng đối tượng, đúng cấp**, kiểm tra quyền/ownership và xác nhận hiệu ứng thực tế sau thay đổi. Đây là nền tảng cho quản lý Kubernetes nhất quán và an toàn khi triển khai, cập nhật, quan sát và khắc phục sự cố workload.
