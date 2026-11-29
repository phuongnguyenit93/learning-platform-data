# Selector dựa trên nhãn và điều kiện tránh chọn nhầm Pod

Trong Kubernetes, **label selector** là một tập điều kiện dùng để tìm các đối tượng dựa trên **metadata.labels**. Selector của Service xác định Pod nào là backend; selector của Deployment/ReplicaSet tham gia cơ chế quản lý Pod; selector trong NetworkPolicy xác định những Pod chịu chính sách và những nguồn/đích lưu lượng phù hợp. Vì vậy, viết một selector đúng cú pháp chưa đủ: nó phải chọn **đúng tập Pod theo ý định**, kể cả khi ứng dụng rolling update, scale hoặc cùng namespace có nhiều workload.

Bài học thuộc chương **Namespace và metadata** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Kiến thức này nối cách Kubernetes điều phối Pod, Deployment và Service với networking, scheduling, RBAC, autoscaling, lưu trữ và vận hành theo **trạng thái mong muốn** (*desired state*). Một selector quá rộng có thể đưa traffic tới worker thay vì API; selector quá hẹp có thể làm Service không có endpoint dù các Pod vẫn chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **labels**, **label selector**, **name**, **namespace**, **UID**, annotation và field selector.
- Viết selector dạng **equality** và **set-based**; hiểu AND, In, NotIn, Exists, DoesNotExist và tác động của nhãn không tồn tại.
- Phân biệt ngữ nghĩa selector của **kubectl**, **Service**, **Deployment/ReplicaSet**, **NetworkPolicy**, PDB và nodeSelector.
- Thiết kế hệ nhãn ổn định giúp phân biệt ứng dụng, phiên bản triển khai và vai trò Pod.
- Kiểm tra chính xác các Pod được selector chọn và các EndpointSlice/endpoint sẵn sàng trước khi thay đổi traffic.
- Chẩn đoán các tình huống chọn nhầm Pod, thiếu endpoint, selector và Pod template không khớp, hoặc NetworkPolicy chọn sai đối tượng.

## 2. Label và selector hoạt động như thế nào?

Label là các cặp khóa–giá trị gắn trong metadata, ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: storefront-api-example
  namespace: selector-lab
  labels:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/instance: lab-one
    app.kubernetes.io/component: api
    environment: lab
spec:
  containers:
    - name: web
      image: nginx:1.27.5
~~~

Một label selector có thể yêu cầu:

~~~text
app.kubernetes.io/name=storefront,app.kubernetes.io/component=api
~~~

Pod được chọn khi **cả hai điều kiện** khớp. Dấu phẩy giữa các điều kiện nghĩa là **AND**, thứ tự viết không quan trọng.

Giả sử namespace **selector-lab** có ba Pod:

| Pod | app.kubernetes.io/name | app.kubernetes.io/instance | app.kubernetes.io/component |
| --- | --- | --- | --- |
| **api-1** | storefront | lab-one | api |
| **worker-1** | storefront | lab-one | worker |
| **api-2** | storefront | lab-two | api |

| Điều kiện chọn | Pod khớp | Mức chính xác |
| --- | --- | --- |
| **name=storefront** | api-1, worker-1, api-2 | Quá rộng để chỉ chọn API release lab-one |
| **name=storefront,component=api** | api-1, api-2 | Vẫn chứa hai release |
| **name=storefront,instance=lab-one,component=api** | api-1 | Đúng ứng dụng, release và vai trò |
| **component=worker** | worker-1 | Chỉ worker |
| **environment=lab** | Chưa kết luận được | Bảng chưa cho biết nhãn này |

Trong bảng, **name**, **instance**, **component** là tên rút gọn để dễ đọc. Lệnh thật phải dùng **khóa label đầy đủ**, chẳng hạn **app.kubernetes.io/component**, không phải một nhãn khác tình cờ cũng tên **component**.

### 2.1. Label không phải danh tính hoặc quyền sở hữu

| Thông tin | Mục đích |
| --- | --- |
| **metadata.name** | Tên object trong phạm vi loại resource và namespace |
| **metadata.namespace** | Phạm vi của tài nguyên có namespace |
| **metadata.uid** | Định danh một lần tồn tại của object, do API server cấp |
| **metadata.labels** | Phân nhóm và truy vấn đối tượng; không bắt buộc duy nhất |
| **metadata.ownerReferences** | Quan hệ sở hữu giữa controller/owner và đối tượng phụ thuộc |
| **Label selector** | Biểu thức tìm đối tượng theo labels |

Hai Pod có labels giống nhau có thể thuộc hai ReplicaSet khác nhau, hoặc một Pod không có owner. **Labels không chứng minh Pod thuộc Deployment nào**; cần xem **ownerReferences** và vòng đối soát của controller.

Labels cũng khác **annotations**: annotations dùng cho thông tin phụ trợ, không phải khóa truy vấn qua label selector. Đừng lưu token, mật khẩu hoặc dữ liệu nhạy cảm trong labels. Với **field selector**, Kubernetes truy vấn những trường API được hỗ trợ, ví dụ **status.phase=Running**, thay vì truy vấn metadata.labels.

~~~bash
kubectl -n selector-lab get pods -l 'environment=lab'
kubectl -n selector-lab get pods --field-selector=status.phase=Running
~~~

## 3. Thiết kế nhãn để tránh chọn nhầm

Các nhãn được khuyến nghị theo quy ước chung:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/instance: checkout-staging
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: commerce
    app.kubernetes.io/version: 1.4.0
    environment: staging
~~~

| Khóa | Diễn giải | Có nên dùng làm selector ổn định? |
| --- | --- | --- |
| **app.kubernetes.io/name** | Tên ứng dụng | Có, nhưng một mình có thể quá rộng |
| **app.kubernetes.io/instance** | Phân biệt lần triển khai/release | Thường nên dùng khi nhiều release cùng namespace |
| **app.kubernetes.io/component** | Vai trò: api, worker, cache | Thường nên dùng để tránh trộn vai trò |
| **app.kubernetes.io/part-of** | Hệ thống lớn hơn | Thường chỉ dùng khi cần truy vấn theo hệ thống |
| **app.kubernetes.io/version** | Phiên bản của ứng dụng | Cẩn trọng: có thể làm mất backend khi rollout |
| **environment** | Môi trường theo quy ước tổ chức | Tùy thiết kế; namespace có thể đã tách môi trường |

Tên label có thể kèm tiền tố DNS, ví dụ **platform.example.com/team**. Tránh tạo các khóa dưới tiền tố dành cho hệ thống **kubernetes.io/** hoặc **k8s.io/** nếu không được định nghĩa cho người dùng. Kubernetes kiểm tra độ dài và ký tự hợp lệ của key/value; giá trị có thể là chuỗi rỗng.

**Quy tắc thực tế:** chọn các nhãn đủ ổn định để bao quát Pod phiên bản cũ và mới trong rolling update, đồng thời đủ cụ thể để loại những Pod khác role hoặc release. Nếu cần canary hoặc blue/green, selector theo version/release có thể có chủ đích nhưng phải đi kèm kế hoạch traffic và rollout rõ ràng.

## 4. Cú pháp selector trong kubectl

### 4.1. Equality-based

~~~bash
kubectl get pods -A -l 'environment=staging'
kubectl get pods -A -l 'environment==staging'
kubectl get pods -A -l 'environment!=staging'
kubectl -n selector-lab get pods -l 'app.kubernetes.io/name=storefront,app.kubernetes.io/component=api'
~~~

| Toán tử | Ý nghĩa |
| --- | --- |
| **=** và **==** | Khớp chính xác giá trị |
| **!=** | Khớp khi giá trị khác hoặc **không có khóa label** |

Điểm nguy hiểm: **environment!=production** có thể trả các Pod **không mang label environment**. Nếu muốn chỉ lấy Pod **có environment** và không phải production, hãy yêu cầu thêm điều kiện tồn tại:

~~~bash
kubectl get pods -A -l 'environment,environment!=production'
~~~

### 4.2. Set-based

~~~bash
kubectl get pods -A -l 'environment in (staging,production)'
kubectl get pods -A -l 'environment notin (development,test)'
kubectl get pods -A -l 'app.kubernetes.io/component'
kubectl get pods -A -l '!app.kubernetes.io/component'
kubectl get pods -A -l 'environment,environment notin (development,test)'
~~~

| Cú pháp | Điều kiện tồn tại label | Kết quả |
| --- | --- | --- |
| **k in (a,b)** | Phải có **k** | Giá trị thuộc tập a,b |
| **k notin (a,b)** | Có hoặc không | Nếu có thì khác a,b; **thiếu k cũng khớp** |
| **k** | Phải có **k** | Bất kỳ giá trị, kể cả rỗng |
| **!k** | Không có **k** | Chỉ đối tượng thiếu khóa |

Các điều kiện phân tách bằng dấu phẩy kết hợp theo **AND**. **In** cho phép “a hoặc b” là các giá trị của **cùng một khóa**, nhưng chuỗi selector thông thường không hỗ trợ tùy ý biểu thức OR giữa hai nhóm điều kiện độc lập.

### 4.3. matchLabels và matchExpressions

Một số tài nguyên dùng kiểu **LabelSelector** của Kubernetes:

~~~yaml
selector:
  matchLabels:
    app.kubernetes.io/name: storefront
  matchExpressions:
    - key: app.kubernetes.io/component
      operator: In
      values: ["api", "gateway"]
    - key: environment
      operator: NotIn
      values: ["production"]
~~~

Các điều kiện trong **matchLabels** và **matchExpressions** đều kết hợp bằng **AND**. Các toán tử có thể dùng trong LabelSelector là **In**, **NotIn**, **Exists**, **DoesNotExist**. Với Exists/DoesNotExist, trường values phải rỗng hoặc không khai báo theo schema phù hợp.

**Không phải mọi selector đều là LabelSelector**: **Service.spec.selector** chỉ là một map nhãn bằng nhau, không có matchExpressions. Đây là điểm phải đối chiếu schema trước khi sao chép YAML giữa các kind.

## 5. Service selector: chọn đúng Pod nhận traffic

Giả sử các Pod cùng namespace có nhãn:

~~~text
api-1:    name=storefront, instance=lab-one, component=api
api-2:    name=storefront, instance=lab-one, component=api
worker-1: name=storefront, instance=lab-one, component=worker
~~~

Service sau quá rộng:

~~~yaml
spec:
  selector:
    app.kubernetes.io/name: storefront
~~~

Nó có thể chọn **worker-1** cùng với các Pod API. Nếu worker không mở đúng cổng hoặc không phục vụ cùng giao thức, ứng dụng có thể lỗi ngẫu nhiên theo endpoint mà traffic được đưa tới.

Selector an toàn hơn cho trường hợp này:

~~~yaml
spec:
  selector:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/instance: lab-one
    app.kubernetes.io/component: api
~~~

Ba điều kiện kết hợp AND, giúp chỉ chọn các Pod API của release **lab-one**.

### 5.1. Service chỉ tự chọn Pod trong cùng namespace

**Service selector** thường chỉ lấy các Pod trong **namespace của Service**. Một Pod ở namespace **production** có labels trùng với Service thuộc **staging** không tự trở thành endpoint của Service staging. Lệnh **kubectl get pods -A -l ...** có thể truy vấn xuyên namespace để kiểm tra, nhưng cơ chế này không làm Service tự chọn backend ở namespace khác.

### 5.2. Selector khớp chưa có nghĩa endpoint đã Ready

~~~mermaid
flowchart LR
    S["Service storefront-api"] --> Q["Selector: name + instance + component=api"]
    Q --> A["Pod api-1"]
    Q --> B["Pod api-2"]
    Q -. "Không chọn" .-> W["Pod worker-1"]
    A --> E["EndpointSlice"]
    B --> E
    E --> R["Điều kiện endpoint / readiness"]
    R --> N["Traffic đến backend"]
~~~

Kiểm tra cả bốn yếu tố:

1. **Service.spec.selector** khớp đúng tập Pod mong muốn.
2. Pod ở **cùng namespace**.
3. Cấu hình **port/targetPort** tương thích với container.
4. Pod/endpoint có điều kiện **Ready/serving** phù hợp với luồng traffic.

Kubernetes theo dõi các Pod và cập nhật EndpointSlice; các endpoint có thể có điều kiện **ready**, **serving**, **terminating** tùy trạng thái và API. Do đó, kết quả từ **kubectl get pods -l** không thay thế việc xem EndpointSlice hoặc Pod readiness.

**Lưu ý về selector rỗng:** Với Service, thiếu selector hoặc selector rỗng có nghĩa controller không tự sinh EndpointSlice từ Pod theo cách thông thường; hệ thống có thể dùng EndpointSlice quản lý riêng. **Service selector rỗng không có nghĩa chọn tất cả Pod**.

## 6. Deployment và ReplicaSet: selector để quản lý vòng đời

Deployment dùng **spec.selector** để ràng buộc Pod template và quản lý các ReplicaSet liên quan. Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront-api
  namespace: selector-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: storefront
      app.kubernetes.io/instance: lab-one
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: storefront
        app.kubernetes.io/instance: lab-one
        app.kubernetes.io/component: api
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
~~~

Với **apps/v1 Deployment**, selector là trường bắt buộc, không rỗng và **immutable sau khi tạo**. Nhãn trong **spec.template.metadata.labels** phải khớp **spec.selector**. Nếu sửa template nhưng làm mất nhãn bắt buộc, API có thể từ chối manifest.

### Những sai lầm dễ xảy ra

- **Hai Deployment có selector chồng lấn:** có thể dẫn tới cạnh tranh hoặc tương tác khó lường khi các controller/ReplicaSet quản lý Pod. Nên tách rõ **instance** và **component**.
- **Sửa metadata.labels của Deployment nhưng không sửa Pod template:** Service chọn nhãn **của Pod**, không đọc nhãn trên object Deployment để tìm backend.
- **Sửa trực tiếp nhãn của Pod do ReplicaSet quản lý:** có thể khiến Pod rời khỏi Service, policy hoặc tập lựa chọn của controller; thao tác đó không sửa nguồn desired state của Deployment.
- **Dùng pod-template-hash trong Service selector:** Pod của ReplicaSet mới có hash khác khi rollout, nên backend phiên bản mới có thể không được chọn.

Quan hệ owner vẫn được xác định qua **metadata.ownerReferences**, không tự phát sinh chỉ vì nhãn trùng. ReplicaSet có thể xử lý những Pod không có owner mà khớp selector theo quy tắc adoption; khi điều tra, xem cả labels lẫn ownerReferences.

## 7. NetworkPolicy: chọn sai có thể gây vấn đề bảo mật mạng

**NetworkPolicy.spec.podSelector** xác định những Pod trong namespace của policy mà policy áp dụng. **podSelector** hoặc **namespaceSelector** ở phần **ingress/egress peer** lại xác định tập nguồn/đích lưu lượng.

Khác biệt quan trọng:

- **NetworkPolicy.spec.podSelector: {}** chọn **mọi Pod trong namespace chứa policy**.
- **Service.spec.selector: {}** không khiến Service tự chọn mọi Pod.

Ví dụ một policy chỉ áp dụng cho Pod API và cho phép nguồn **gateway** cùng namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress
  namespace: storefront
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: storefront
      app.kubernetes.io/component: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/component: gateway
      ports:
        - protocol: TCP
          port: 80
~~~

Ở cấp spec, podSelector chỉ **đối tượng được bảo vệ**. Bên trong ingress.from, podSelector chỉ **Pod nguồn được phép**. Không được nhầm hai vị trí.

### 7.1. AND và OR phụ thuộc indentation của YAML

Giả sử cho phép nguồn là các Pod **role=gateway** thuộc namespace có nhãn **access=storefront**.

**Cùng một phần tử from**, hai selector kết hợp **AND**:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        access: storefront
    podSelector:
      matchLabels:
        role: gateway
~~~

Nếu chuyển thành **hai phần tử from**, kết quả trở thành **OR**:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        access: storefront
  - podSelector:
      matchLabels:
        role: gateway
~~~

Đoạn thứ hai cho phép **mọi Pod** thuộc các namespace có **access=storefront**, **hoặc** Pod **role=gateway** trong namespace của policy. Phạm vi khác đáng kể chỉ vì cách lùi dòng và dấu **-**. **namespaceSelector: {}** có thể khớp mọi namespace; cần kiểm tra ý định trước khi áp dụng.

Các NetworkPolicy có hiệu lực theo cơ chế cho phép cộng dồn; một policy khác có thể mở thêm traffic. Việc enforcement thực tế còn tùy CNI hỗ trợ NetworkPolicy.

## 8. Selector trong các cơ chế khác

| Vị trí | Đối tượng được chọn | Rủi ro nếu chọn sai |
| --- | --- | --- |
| **kubectl get pods -l** | Pod để liệt kê/truy vấn | Báo cáo sai hoặc bỏ sót Pod |
| **Service.spec.selector** | Backend trong cùng namespace | Mất endpoint, chuyển traffic nhầm |
| **Deployment/ReplicaSet.spec.selector** | Pod trong vòng điều khiển workload | Quản lý nhầm Pod, template không khớp |
| **NetworkPolicy.spec.podSelector** | Pod chịu chính sách mạng | Bảo vệ sai nhóm hoặc chọn quá rộng |
| **NetworkPolicy peer selector** | Nguồn/đích lưu lượng | Cho phép quá rộng/hẹp |
| **PodDisruptionBudget.spec.selector** | Pod tính vào ngân sách gián đoạn tự nguyện | PDB bảo vệ nhầm hoặc thiếu Pod |
| **topologySpreadConstraints.labelSelector** | Pod được tính khi phân bố topology | Scheduler cân bằng sai tập Pod |
| **Pod.spec.nodeSelector** | **Node**, không phải Pod | Pod Pending nếu không có node phù hợp |

Với **PodDisruptionBudget policy/v1**, selector rỗng có thể chọn tất cả Pod cùng namespace; không nên mặc định rỗng nghĩa là không chọn gì. **HPA** điều chỉnh workload dựa trên **scaleTargetRef** và metrics, không dùng label selector để tự tìm một Deployment đích như Service tìm Pod; dù vậy, Pod template labels sai vẫn có thể làm Service không thấy Pod mới khi HPA scale.

## 9. Lab: hai Deployment cùng ứng dụng nhưng khác vai trò

Lab mô phỏng một ứng dụng có API và worker. Cả hai dùng nginx cho bài tập đơn giản, nhưng trong thực tế hai thành phần có thể chạy image và giao thức khác nhau. Ta sẽ chứng minh selector chỉ dựa trên **name** rộng hơn dự kiến.

**Điều kiện:** kubectl trỏ đến cluster thử nghiệm; có quyền tạo namespace, Deployment và Service, hoặc có namespace lab được cấp. Kiểm tra context trước các lệnh ghi.

### Bước 1 — Chuẩn bị namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace selector-lab
kubectl auth can-i create deployments -n selector-lab
kubectl auth can-i create services -n selector-lab
~~~

Nếu namespace đã tồn tại, xác minh đây là môi trường lab của bạn. Nếu không thể tạo namespace, dùng namespace được cấp và sửa thống nhất trường metadata.namespace cùng các lệnh **-n**.

### Bước 2 — Lưu manifest selector-demo.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront-api
  namespace: selector-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: storefront
      app.kubernetes.io/instance: lab-one
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: storefront
        app.kubernetes.io/instance: lab-one
        app.kubernetes.io/component: api
        environment: lab
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront-worker
  namespace: selector-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: storefront
      app.kubernetes.io/instance: lab-one
      app.kubernetes.io/component: worker
  template:
    metadata:
      labels:
        app.kubernetes.io/name: storefront
        app.kubernetes.io/instance: lab-one
        app.kubernetes.io/component: worker
        environment: lab
    spec:
      containers:
        - name: worker-demo
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: storefront-api
  namespace: selector-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/instance: lab-one
    app.kubernetes.io/component: api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

API Deployment và worker Deployment không chồng lấn selector vì **component** khác nhau. Service cũng yêu cầu **component=api**, do đó không chọn worker.

### Bước 3 — Kiểm tra manifest và rollout

~~~bash
kubectl apply --dry-run=server -f selector-demo.yaml
kubectl apply -f selector-demo.yaml
kubectl -n selector-lab rollout status deployment/storefront-api --timeout=120s
kubectl -n selector-lab rollout status deployment/storefront-worker --timeout=120s
~~~

**--dry-run=server** kiểm tra nhiều quy tắc API và admission nhưng không chứng minh những Pod thực tế sẽ khớp đúng ý định. **rollout status** báo tiến độ Deployment; nếu Pod chưa Ready do image, resource hoặc node, cần kiểm tra events.

### Bước 4 — Chứng minh selector rộng có thể chọn nhầm

~~~bash
kubectl -n selector-lab get pods --show-labels
kubectl -n selector-lab get pods \
  -l 'app.kubernetes.io/name=storefront' \
  -o wide
~~~

Khi ba Pod đã được tạo, lệnh thứ hai dự kiến thấy **cả hai Pod API và một Pod worker**. Đây là tập backend giả định nếu Service chỉ dùng một khóa **name**.

### Bước 5 — Chứng minh selector chính xác

~~~bash
kubectl -n selector-lab get pods \
  -l 'app.kubernetes.io/name=storefront,app.kubernetes.io/instance=lab-one,app.kubernetes.io/component=api' \
  --show-labels
~~~

Lệnh này dự kiến chỉ có hai Pod API. Nếu số lượng khác, xem rollout, labels và trạng thái Pod, không đổi selector mù quáng.

~~~bash
kubectl -n selector-lab get service storefront-api -o yaml
kubectl -n selector-lab describe service storefront-api
kubectl -n selector-lab get endpointslices \
  -l 'kubernetes.io/service-name=storefront-api' \
  -o yaml
~~~

Trong EndpointSlice, xem **endpoints[*].targetRef.name**, **endpoints[*].conditions.ready**, ports và địa chỉ. Tập endpoint Ready có thể tạm thời ít hơn số Pod mong muốn khi pull image, scheduling hoặc readiness chưa hoàn tất.

Không cần sửa Service thật thành selector quá rộng để minh họa lỗi. Chỉ cần chạy **kubectl get pods -l** với cùng điều kiện là thấy nó sẽ khớp những Pod nào.

### Bước 6 — Thử điều kiện set-based

~~~bash
kubectl -n selector-lab get pods \
  -l 'app.kubernetes.io/name=storefront,app.kubernetes.io/component in (api,worker)'

kubectl -n selector-lab get pods \
  -l 'app.kubernetes.io/component,app.kubernetes.io/component notin (worker)'
~~~

Lệnh thứ nhất chọn cả API và worker; lệnh thứ hai yêu cầu khóa component tồn tại và khác worker, nên tránh chọn Pod không có khóa.

### Bước 7 — Dọn tài nguyên

~~~bash
kubectl -n selector-lab delete -f selector-demo.yaml
~~~

Chỉ xóa namespace selector-lab nếu bạn đã tạo riêng cho bài tập và nó không chứa tài nguyên của người khác.

## 10. Kiểm tra selector trước khi thay đổi production

Hãy phân biệt **tập Pod dự kiến**, **tập Pod đang khớp** và **tập endpoint sẵn sàng**.

### Bước A — Viết rõ mục tiêu

~~~text
Cluster context: staging
Namespace: checkout
Application: storefront
Release: checkout-staging
Component: api
Desired replicas: 3
~~~

Số replicas là mục tiêu của controller, không phải điều kiện label selector. Một selector trả đúng ba Pod vẫn có thể sai nếu hai Pod đúng và một Pod khác vai trò.

### Bước B — Xem labels thực tế

~~~bash
kubectl config current-context
kubectl -n checkout get pods --show-labels
kubectl -n checkout get pods \
  -l 'app.kubernetes.io/name=storefront,app.kubernetes.io/instance=checkout-staging,app.kubernetes.io/component=api' \
  -o wide
~~~

So cả **labels**, **ownerReferences**, **UID**, trạng thái Ready và namespace. Xem các Pod khác đang khớp điều kiện rộng hơn để phát hiện nguy cơ trộn release/role.

### Bước C — Đọc selector của các object liên quan

~~~bash
kubectl -n checkout get service storefront-api -o yaml
kubectl -n checkout get deployment storefront-api -o yaml
kubectl -n checkout get endpointslices \
  -l 'kubernetes.io/service-name=storefront-api' \
  -o yaml
~~~

Đối chiếu:

- **Service.spec.selector** với **Pod.metadata.labels**.
- **Deployment.spec.selector** với **Deployment.spec.template.metadata.labels**.
- **EndpointSlice** với Pod thực tế và điều kiện readiness.
- **ownerReferences** để xác định Pod thuộc controller nào.

Đừng nhầm **Deployment.metadata.labels** với labels của Pod template.

### Bước D — Xem thay đổi trước khi ghi

~~~bash
kubectl diff -f storefront.yaml
kubectl apply --dry-run=server -f storefront.yaml
~~~

Mã thoát **1** của **kubectl diff** có thể chỉ có nghĩa là có khác biệt, không nhất thiết lỗi. Dry-run không thực hiện toàn bộ vòng đối soát của controller và không tự xác nhận tập backend. Với GitOps/Helm/operator, hãy sửa nguồn cấu hình chịu trách nhiệm và xem cách quản lý field để tránh hệ thống đổi ngược lại.

Sau khi áp dụng, kiểm tra rollout, Service endpoints, readiness, traffic metrics và events. **API chấp nhận selector hợp lệ không chứng minh selector đúng ý định nghiệp vụ.**

## 11. Khi labels thay đổi, selector có thể đổi kết quả ngay

Labels của nhiều API object có thể cập nhật mà không cần chạy lại container. Ví dụ, nếu Pod worker bị đổi nhãn thành **app.kubernetes.io/component=api**, các controller theo dõi API có thể đưa Pod đó vào tập backend của Service chọn component api sau khi cập nhật EndpointSlice. Tương tự, NetworkPolicy có thể áp dụng hoặc ngừng áp dụng lên Pod đó.

Vì vậy:

- Tránh cập nhật trực tiếp nhãn dùng cho routing/policy trên Pod đang chạy mà không có quy trình kiểm soát.
- Thay đổi nhãn Pod thuộc Deployment qua **spec.template.metadata.labels** trong cấu hình nguồn và kiểm tra selector vẫn khớp.
- Đừng dùng labels thay cho hệ thống phân quyền: ai có quyền sửa Pod labels có thể ảnh hưởng selector của các tài nguyên khác.
- Khi nhiều hệ thống tự động hóa cùng ghi manifest, xác định field manager và chủ sở hữu desired state để hạn chế drift.

**Scheduler và Service giải quyết hai bài toán riêng.** Pod **spec.nodeSelector** chọn Node theo labels của Node; Service **spec.selector** chọn Pod. Một Pod Pending vì không có Node phù hợp không thể được sửa bằng cách nới Service selector.

## 12. Các lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| Service không có endpoint | Selector quá hẹp, Pod khác namespace hoặc chưa tồn tại | get pods -l, get svc -o yaml, EndpointSlice |
| Endpoint tồn tại nhưng không Ready | Readiness probe, Pod đang chấm dứt, container lỗi | Pod conditions, describe pod, EndpointSlice conditions |
| Traffic tới sai ứng dụng | Selector quá rộng hoặc các release dùng chung nhãn | Xem toàn bộ Pod đang khớp; thêm instance/component |
| Deployment bị API từ chối | Selector không khớp Pod template hoặc sửa field immutable | So spec.selector với template.labels |
| Controller quản lý Pod bất thường | Selector chồng lấn, ownerReferences hoặc labels sai | get rs/pods -o yaml, events |
| NetworkPolicy bảo vệ sai nhóm | podSelector rỗng hoặc peer selector lồng YAML sai | Kiểm tra namespace labels, policy và CNI |
| kubectl -l trả 0 Pod | Sai namespace, key/value hoặc viết hoa/thường khác | --show-labels, -n, get pods -A |
| Selector **!=** trả Pod ngoài dự kiến | Thiếu label vẫn khớp điều kiện phủ định | Thêm điều kiện Exists |
| Pod mới không được Service chọn sau rollout | Service selector chọn version/hash cũ | So labels cả ReplicaSet cũ/mới |
| HPA tăng replica nhưng Service không có backend mới | Template thiếu nhãn hoặc Pod chưa Ready | Xem HPA, labels, events, EndpointSlice |
| PDB hoặc topology spread hoạt động lạ | Selector chọn nhầm tập Pod | Xem spec.selector, template labels và Pod thực tế |

Một cây quyết định ngắn:

~~~mermaid
flowchart TD
    A["Service chưa đưa traffic tới Pod mong muốn"] --> B{"Có Pod trong đúng namespace?"}
    B -->|Không| C["Kiểm tra Deployment và scheduling"]
    B -->|Có| D{"Labels khớp Service selector?"}
    D -->|Không| E["Kiểm tra nguồn nhãn, selector và Pod template"]
    D -->|Có| F{"Có EndpointSlice phản ánh Pod?"}
    F -->|Không| G["Kiểm tra Service và endpoint controller"]
    F -->|Có| H{"Endpoint Ready và port hợp lệ?"}
    H -->|Không| I["Kiểm tra readiness, targetPort, Events"]
    H -->|Có| J["Kiểm tra CNI, NetworkPolicy và ứng dụng"]
~~~

**Không nên quy mọi lỗi truy cập Service về label selector.** Khi selector đúng và endpoint Ready, vấn đề có thể thuộc DNS, CNI, NetworkPolicy, dataplane, container hoặc ứng dụng.

## 13. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Cùng app label thì tất cả đều là API backend” | Worker và các release khác có thể dùng cùng app label |
| “Selector chỉ được xét khi Pod được tạo” | Label thay đổi có thể làm tập được chọn thay đổi |
| “Service hỗ trợ matchExpressions” | Service.spec.selector là map equality, không phải LabelSelector đầy đủ |
| “**!=production** chỉ chọn object có environment khác production” | Object thiếu environment cũng có thể khớp |
| “Service selector rỗng nghĩa là mọi Pod” | Service không tự chọn Pod khi không có selector |
| “NetworkPolicy podSelector rỗng nghĩa là không Pod nào” | Selector rỗng ở vị trí này khớp mọi Pod trong namespace |
| “namespaceSelector và podSelector luôn OR” | Cùng một peer là AND; hai peer riêng là OR |
| “Service chọn được Pod cùng nhãn ở namespace khác” | Service thông thường chỉ chọn backend cùng namespace |
| “Nhãn trên Deployment tự áp dụng cho Pod” | Pod sử dụng labels trong **spec.template.metadata.labels** |
| “Có label khớp nghĩa là Pod đã nhận traffic” | Phải kiểm tra endpoint readiness, port và networking |
| “Hai Pod có cùng label thì có cùng owner” | Owner được xác định qua ownerReferences và controller |
| “Sửa Deployment selector sau khi tạo để mở rộng nhóm Pod” | apps/v1 Deployment.spec.selector là immutable |

## 14. Câu hỏi tự kiểm tra

1. Vì sao Service chỉ có **app.kubernetes.io/name=storefront** có thể chọn nhầm worker?
2. Muốn phân biệt hai release cùng namespace, nhãn nào trong quy ước **app.kubernetes.io/** thường hữu ích nhất?
3. Sự khác nhau giữa **environment!=production** và **environment,environment!=production** là gì?
4. Tại sao **Service.spec.selector** không dùng được **matchExpressions** nhưng Deployment lại có thể?
5. **NetworkPolicy.spec.podSelector: {}** khác **Service.spec.selector: {}** ở điểm nào?
6. Trong NetworkPolicy, một peer chứa cả namespaceSelector và podSelector khác hai peer riêng như thế nào?
7. Vì sao Service selector chọn cứng **app.kubernetes.io/version** hoặc **pod-template-hash** có thể làm mất backend khi rolling update?
8. Khi Service có Pod khớp nhãn nhưng không có endpoint Ready, nên kiểm tra các thành phần nào?
9. Vì sao việc sửa **Deployment.metadata.labels** chưa chắc thay đổi nhãn của các Pod mới?
10. Trước khi thay selector production, bạn cần so sánh tập Pod nào và quan sát thông tin nào từ EndpointSlice?

**Ghi nhớ:** Label selector giúp Kubernetes tìm đúng nhóm đối tượng nhưng không tự bảo đảm đúng ý định nghiệp vụ. Hãy thiết kế nhãn ổn định, bổ sung **name + instance + component** khi cần phân biệt release/vai trò, hiểu semantics riêng của Service, Deployment và NetworkPolicy, rồi kiểm chứng trực tiếp tập Pod khớp, EndpointSlice và readiness trước và sau khi triển khai.
