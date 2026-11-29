# Tổng quan Helm và ranh giới giữa đóng gói chart với cơ chế Kubernetes

> **Chương:** Quản lý manifest
>
> **Phạm vi:** Hiểu Helm như công cụ đóng gói, tham số hóa và quản lý các bản phát hành manifest Kubernetes; phân biệt vai trò của Helm với API server, Deployment/ReplicaSet controller, scheduler, kubelet, Service, RBAC, autoscaling và các controller khác. Thực hành dựng, render, cài đặt, cập nhật và kiểm tra một chart trong cluster lab theo nguyên tắc trạng thái mong muốn và vận hành an toàn.

## 1. Tại sao cần Helm khi đã có YAML và kubectl?

Một dịch vụ đơn giản đã có thể cần nhiều resource Kubernetes:

- **Deployment** định nghĩa Pod template, số replica, resources, probes và chiến lược rollout.
- **Service** cung cấp điểm truy cập ổn định tới các Pod sẵn sàng.
- **ConfigMap/Secret** chứa cấu hình không nhạy cảm hoặc thông tin cần bảo vệ.
- **Ingress/Gateway** công bố điểm truy cập cho client.
- **ServiceAccount/RBAC** xác định quyền của workload.
- **HPA/PDB/NetworkPolicy/PVC** bổ sung autoscaling, bảo trì, hạn chế đường mạng và lưu trữ.

Nếu các môi trường **dev**, **staging**, **production** đều có những manifest gần giống nhau nhưng khác image, replica, hostname và tài nguyên, việc sao chép nguyên cả thư mục YAML sẽ tạo nhiều bản cấu hình khó đồng bộ.

**Helm** giải quyết phần **đóng gói, render template, cung cấp giá trị tham số và quản lý lịch sử phát hành**. Thay vì viết nhiều phiên bản Deployment giống nhau, nhóm có thể xây **chart** chứa mẫu manifest, rồi truyền **values** theo môi trường.

Tuy nhiên, Helm **không trở thành controller vận hành Pod**. Khi Helm gửi manifest tới Kubernetes API, chính các controller và các thành phần Kubernetes tiếp tục biến khai báo thành trạng thái thực tế.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **chart**, **template**, **values**, **release**, **revision**, chart version và app version.
2. Mô tả luồng **Helm render → Kubernetes API → controller reconcile → workload Ready**.
3. Dùng các lệnh Helm cơ bản để kiểm tra chart, cài đặt, nâng cấp, đọc lịch sử, rollback và uninstall an toàn.
4. Phân biệt kết quả **Helm release Deployed** với tính khả dụng thực của Deployment, Service và SLI.
5. Xác định các ranh giới quan trọng về CRD, hook, RBAC, Secret, ownership, drift, HPA và GitOps.
6. Thiết kế pipeline kiểm tra manifest và thực hành một chart nhỏ trong namespace lab.

## 2. Helm làm gì và không làm gì?

~~~mermaid
flowchart TD
    C["Chart: Chart.yaml, values.yaml, templates"] --> H["Helm CLI / Helm SDK"]
    V["Values theo môi trường + --set"] --> H
    H --> M["Manifest Kubernetes đã render"]
    M --> API["Kubernetes API Server"]
    API --> ETCD["Trạng thái API được lưu"]
    API --> CTRL["Deployment / ReplicaSet / EndpointSlice / HPA controllers"]
    CTRL --> SCH["Scheduler chọn node"]
    SCH --> K["Kubelet + container runtime"]
    K --> P["Pod chạy, probe, container status"]
    P --> API
    CTRL --> API
    H --> REL["Metadata của Helm release / revision"]
    REL -. "Được Helm tham chiếu ở lần upgrade/rollback" .-> H
~~~

**Phân biệt hai loại vòng đời:**

- **Vòng đời lệnh Helm:** bắt đầu khi chạy install/upgrade/rollback hoặc khi một hệ thống GitOps/automation gọi Helm. Helm kết xuất và gửi thay đổi lên Kubernetes API; công cụ ghi nhận kết quả và lịch sử release theo cơ chế của nó.
- **Vòng đời Kubernetes:** controller, scheduler và kubelet liên tục quan sát và điều chỉnh trạng thái. Chúng hoạt động **ngay cả khi lệnh Helm đã kết thúc**.

Nếu Pod bị xóa sau khi install, **ReplicaSet controller** mới là thành phần tạo Pod thay thế; Helm không cần đang chạy. Nếu Deployment báo thiếu replica vì node không đủ CPU, Helm không tự bổ sung node; phải có năng lực scheduling hoặc autoscaler tương ứng.

### Bảng ranh giới trách nhiệm

| Việc cần làm | Helm | Kubernetes / thành phần khác |
| --- | --- | --- |
| Đóng gói bộ manifest dùng lại | **Có:** chart | API server chỉ lưu resource hợp lệ |
| Dùng values thay đổi image/replicas theo môi trường | **Có:** render template | Admission/API xác thực đối tượng, controller xử lý |
| Gửi Deployment và Service vào cluster | **Có:** install/upgrade | API server nhận request theo RBAC/admission |
| Đảm bảo đúng số Pod được tạo lại khi Pod chết | **Không chạy vòng đối soát liên tục** | ReplicaSet/Deployment controller |
| Chọn node và chạy container | Không | Scheduler, kubelet, container runtime |
| Cân bằng Service tới backend khỏe | Không | EndpointSlice controller, kube-proxy/CNI/eBPF datapath |
| Scale theo CPU/custom metrics | Có thể **đóng gói HPA** | HPA controller và metrics pipeline |
| Backup/restore dữ liệu trong PVC/database | Không mặc định | CSI/DB backup hoặc hệ thống DR chuyên biệt |
| Lưu lịch sử thay đổi của Helm release | **Có**, theo storage driver | Deployment/ReplicaSet có revision riêng với semantics khác |
| Bảo đảm HTTP latency/SLO | Không | Ứng dụng, dependency, vận hành/monitoring |
| Liên tục sửa drift sau mỗi lần Git thay đổi | **Không phải Helm CLI tự làm** | GitOps operator/automation nếu được triển khai |

Helm có thể được **một GitOps controller điều khiển liên tục**, nhưng khi đó **GitOps controller** là actor thực hiện đối soát theo nguồn Git/OCI; không nên nhầm với việc bản thân một lần chạy Helm CLI là controller thường trực.

## 3. Các khái niệm cốt lõi

### Chart

**Chart** là gói quy ước chứa metadata, giá trị mặc định và các template nhằm tạo ra bộ resource Kubernetes. Chart có thể được lưu trong một thư mục, đóng gói thành tệp chart hoặc phân phối qua chart repository/OCI registry.

### Values

**Values** là dữ liệu cấu hình được truyền vào template. Ví dụ:

~~~yaml
replicaCount: 3
image:
  repository: registry.example.org/shop/checkout-api
  tag: "1.4.2"
service:
  port: 80
resources:
  requests:
    cpu: "300m"
    memory: "256Mi"
  limits:
    memory: "768Mi"
~~~

Template dùng biểu thức của Helm để đưa giá trị đó vào đúng field của Deployment/Service. **Values là đầu vào render**, không phải một Kubernetes API object tự tồn tại trong cluster. Khi thay values, cần có **một hành động phát hành** để các resource trên cluster thay đổi.

### Release

**Release** là một **instance đã được Helm cài hoặc quản lý** từ một chart với cấu hình cụ thể, có **release name** và namespace. Có thể dùng cùng một chart để tạo nhiều release khác nhau, chẳng hạn **checkout-dev** trong namespace dev và **checkout-prod** trong namespace production.

Release không phải Pod, Deployment hay Service. Nó là đối tượng quản lý ở **cấp Helm** và gắn với tập Kubernetes resources được phát hành.

### Revision

**Release revision** là số lần phiên bản release được Helm ghi nhận qua những thao tác phát hành tương ứng. **Revision của Helm không đồng nhất với Deployment revision**:

- Helm revision mô tả lịch sử của **release**.
- Deployment revision được Kubernetes dùng trong quá trình rollout giữa các ReplicaSet/Pod template.
- Một chart có nhiều tài nguyên; một Helm upgrade có thể thay Deployment, ConfigMap và Service cùng lúc.
- Một thay đổi ngoài Helm có thể làm Deployment đổi nhưng **không tạo Helm revision**.

### Chart version, appVersion và image digest

~~~yaml
apiVersion: v2
name: checkout-web
description: Chart minh họa cho ứng dụng checkout
type: application
version: 0.2.0
appVersion: "1.4.2"
~~~

- **version:** phiên bản **chart package**; dùng cho quản lý/phân phối các thay đổi cấu trúc template và default values, theo định dạng version phù hợp.
- **appVersion:** metadata mô tả phiên bản ứng dụng; **không tự quyết định image nào được deploy**, trừ khi template/chart được viết để tham chiếu.
- **image tag/digest:** được dùng trong Pod template để runtime pull image. Trong production, pin digest bất biến thường giúp tránh tag bị ghi đè.

Ví dụ chart version 0.2.0 có thể đóng gói image 1.4.2, và chart version 0.2.1 chỉ sửa readinessProbe nhưng vẫn dùng cùng image 1.4.2. Đừng dùng một biến “version” chung rồi giả định nó có cùng semantics ở mọi lớp.

## 4. Cấu trúc thư mục chart

Một chart Helm nhỏ có thể được tổ chức như sau:

~~~text
checkout-web/
├── Chart.yaml
├── values.yaml
├── values.schema.json       # tùy chọn: schema kiểm tra values
├── .helmignore              # tùy chọn: loại tệp không đóng gói
├── templates/
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── _helpers.tpl          # tùy chọn: hàm template dùng chung
│   └── NOTES.txt             # tùy chọn: hướng dẫn sau install
├── crds/                     # tùy chọn: CRD được xử lý đặc biệt
└── charts/                   # chart phụ thuộc sau khi resolve
~~~

Các thành phần chính:

| Đường dẫn | Vai trò |
| --- | --- |
| **Chart.yaml** | Metadata của chart, phiên bản chart, các dependencies khai báo |
| **values.yaml** | Giá trị mặc định để render |
| **templates/** | Các template sinh Kubernetes YAML từ values, release context và hàm template |
| **templates/_helpers.tpl** | Định nghĩa các helper/template dùng chung; không phải resource độc lập |
| **values.schema.json** | Kiểm tra cấu trúc/kiểu của values theo schema được khai báo |
| **crds/** | CRD với lifecycle đặc thù; Helm không xử lý như template thông thường |
| **charts/** | Các chart dependency được tải/đóng gói theo cơ chế Helm |
| **Chart.lock** | Ghi lại phiên bản/digest dependencies đã resolve khi làm việc với dependency locking |

Không phải mọi chart đều cần đầy đủ các mục. Nguyên tắc là **giữ biểu thức template đơn giản, resource ownership rõ và values có hợp đồng**. Một chart chứa hàng trăm điều kiện phức tạp có thể khó bảo trì hơn manifest tách lớp có quy trình kiểm soát.

## 5. Dựng chart mẫu: values → Deployment và Service

Giả sử muốn đóng gói một ứng dụng web đơn giản mang tên **hello-web**. Ví dụ này **dành cho lab**, không có Secret hoặc kết nối database. Mọi file dưới đây được tạo trên **máy thực hành** của người học, không phải một bước thay đổi production.

### 5.1. Chart.yaml

~~~yaml
apiVersion: v2
name: hello-web
description: Chart học Helm và Kubernetes reconciliation
type: application
version: 0.1.0
appVersion: "1.0.0"
~~~

### 5.2. values.yaml

~~~yaml
replicaCount: 2
image:
  repository: nginx
  tag: "1.27-alpine"
  pullPolicy: IfNotPresent
service:
  port: 80
resources:
  requests:
    cpu: "50m"
    memory: "64Mi"
  limits:
    memory: "256Mi"
~~~

Tag ở đây là giá trị minh họa; hãy thay bằng image hợp lệ đã được phép trong registry lab. Với production, nên kiểm soát image bằng digest và quy trình supply-chain của tổ chức.

### 5.3. templates/deployment.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}-hello-web
  labels:
    app.kubernetes.io/name: {{ .Chart.Name | quote }}
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
    app.kubernetes.io/managed-by: {{ .Release.Service | quote }}
spec:
  replicas: {{ .Values.replicaCount }}
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: {{ .Chart.Name | quote }}
      app.kubernetes.io/instance: {{ .Release.Name | quote }}
  template:
    metadata:
      labels:
        app.kubernetes.io/name: {{ .Chart.Name | quote }}
        app.kubernetes.io/instance: {{ .Release.Name | quote }}
    spec:
      containers:
        - name: web
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          imagePullPolicy: {{ .Values.image.pullPolicy }}
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
~~~

**Giải thích biểu thức:**

- **.Release.Name**: tên release được truyền khi install/upgrade. Tạo release **demo** sẽ sinh tên Deployment **demo-hello-web**.
- **.Chart.Name**: tên chart trong Chart.yaml.
- **.Values.replicaCount**: lấy số replica từ values.
- **quote**: bao chuỗi bằng dấu nháy khi render, giúp dùng làm nhãn/string nhất quán.
- **toYaml**: biến một cấu trúc values thành YAML.
- **nindent 12**: tạo dòng mới và thụt lề 12 khoảng trắng cho nội dung resources; YAML lồng trong container phải đúng cấp.
- **{{-**: trim khoảng trắng trước biểu thức; cần kiểm tra đầu ra render để tránh làm YAML sai khi đặt template nhầm vị trí.

**Lưu ý về selector:** những nhãn trong **spec.selector.matchLabels** của Deployment cần ổn định sau khi resource đã được tạo. Nếu thay cách đặt tên release hoặc helper label làm selector đổi trong cùng Deployment, Kubernetes có thể từ chối update vì selector là trường bất biến. Thiết kế helper và naming convention cần ổn định trước khi đưa chart vào sử dụng lâu dài.

### 5.4. templates/service.yaml

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ .Release.Name }}-hello-web
  labels:
    app.kubernetes.io/name: {{ .Chart.Name | quote }}
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: {{ .Chart.Name | quote }}
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
  ports:
    - name: http
      port: {{ .Values.service.port }}
      targetPort: http
      protocol: TCP
~~~

Service selector chọn Pod của **đúng release** nhờ nhãn instance; hai release cùng chart sẽ không vô tình trộn backend nếu nhãn được giữ đúng. Khi Pod không Ready, EndpointSlice và datapath Kubernetes quyết định backend nào được phục vụ; Helm không tự kiểm tra từng kết nối hoặc thay thế chức năng Service.

### 5.5. Dạng manifest sau khi render

Khi chạy với release name **demo**, chart sẽ tạo các manifest YAML tương đương:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-hello-web
  labels:
    app.kubernetes.io/name: "hello-web"
    app.kubernetes.io/instance: "demo"
    app.kubernetes.io/managed-by: "Helm"
spec:
  replicas: 2
  # ... selector, Pod template, image nginx:1.27-alpine, resources ...
---
apiVersion: v1
kind: Service
metadata:
  name: demo-hello-web
spec:
  type: ClusterIP
  # ... selector app.kubernetes.io/instance=demo, port 80 ...
~~~

Đoạn trên **rút gọn để giải thích**, không phải manifest đầy đủ cho kubectl apply; đầu ra thực tế phải xem bằng **helm template**.

Điểm quan trọng: API server thấy **Deployment và Service thông thường**. Nó không cần biết người viết đã dùng Chart.yaml hay values.yaml để tạo ra chúng. Các resource đó được validate/admit và reconciliation theo API Kubernetes như mọi manifest khác.

## 6. Hiểu context và thứ tự ưu tiên của values

Helm hỗ trợ nhiều nguồn giá trị, thường gồm **values.yaml**, tệp bổ sung qua **-f/--values** và override từ command line qua **--set**, **--set-string** hoặc các hình thức set tương ứng.

Ví dụ các file cấu hình cho môi trường:

~~~yaml
# values-staging.yaml
replicaCount: 2
image:
  tag: "1.4.2-rc1"
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
  limits:
    memory: "512Mi"
~~~

~~~yaml
# values-prod.yaml
replicaCount: 4
image:
  tag: "1.4.2"
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    memory: "1Gi"
~~~

Có thể render với:

~~~bash
helm template checkout ./checkout-web \
  --namespace shop \
  -f values-prod.yaml
~~~

**Quy tắc đọc values thường gặp:**

- Default values ở **values.yaml** là nền tảng; các **-f** bổ sung override theo thứ tự cung cấp (tệp về sau có độ ưu tiên cao hơn khi cùng field).
- **--set** có thể override field tương ứng; khi cần giữ kiểu chuỗi như tag có ký tự đặc biệt hoặc số 0 đầu, xem xét **--set-string**.
- Các cấu trúc **map** được merge theo quy tắc của Helm; **list/array** thường được thay thế khi override, không phải nối từng phần tử theo cách bạn mong muốn.
- Giá trị **null**, giá trị rỗng và giá trị không tồn tại có thể khiến template hoặc merge cho kết quả khác; không suy luận từ một ví dụ đơn giản.
- Các tên key trong template phải khớp chính xác với values; typo có thể cho kết quả trống/giá trị mặc định hoặc lỗi render tùy biểu thức.

**Nguyên tắc review:** luôn lưu và kiểm tra **bản manifest đã render** cho môi trường đích. Việc đọc mỗi values-prod.yaml chưa đủ để biết resource Kubernetes cuối cùng sẽ trông như thế nào.

### Kiểm soát kiểu dữ liệu và đầu vào

Một phần vấn đề của Helm đến từ việc giá trị YAML có nhiều kiểu: số, boolean, string, list và map. Ví dụ:

~~~yaml
image:
  tag: "1.4"
feature:
  enabled: true
service:
  port: 8080
~~~

Trong template, image tag nên được xử lý như **string**, cổng như **integer** và cờ điều kiện như **boolean**. Không dùng biểu thức tùy tiện chỉ để ép tất cả thành chuỗi. Mọi field Kubernetes có schema và ràng buộc riêng.

Để tránh values sai, có thể bổ sung **values.schema.json**.

~~~json
{
  "$schema": "https://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["replicaCount", "image"],
  "properties": {
    "replicaCount": {
      "type": "integer",
      "minimum": 1,
      "maximum": 20
    },
    "image": {
      "type": "object",
      "required": ["repository", "tag"],
      "properties": {
        "repository": {"type": "string", "minLength": 1},
        "tag": {"type": "string", "minLength": 1},
        "pullPolicy": {"type": "string"}
      }
    }
  }
}
~~~

Schema chỉ kiểm tra những trường đã khai báo theo constraints tương ứng; ví dụ này **không** bao phủ Service, resources hay ngữ nghĩa đầy đủ của image. Schema giúp phát hiện values sai trước khi gửi API nhưng **không thay thế validation của Kubernetes**, admission policies hoặc thử nghiệm ứng dụng.

## 7. Helm CLI: các thao tác quản lý release

Các lệnh dưới đây dùng tên chart/release ví dụ. Không thực hiện trên namespace production nếu chưa được phân quyền và xác nhận kế hoạch thay đổi.

| Lệnh | Mục đích | Điều cần kiểm tra |
| --- | --- | --- |
| **helm lint ./chart** | Kiểm tra cấu trúc/chart và một số vấn đề template/values | Không chứng minh resource được cluster hiện tại chấp nhận |
| **helm template release ./chart** | Render manifest cục bộ | Không cần áp dụng resource; output có thể chứa Secret |
| **helm package ./chart** | Đóng gói chart để phân phối | Version, dependency, artifact provenance |
| **helm dependency build ./chart** | Tái tạo dependencies dựa trên Chart.lock khi phù hợp | Nguồn chart, checksum/digest và version đã khóa |
| **helm install release ./chart** | Cài một release mới | Namespace, quyền RBAC, cluster capacity, resource conflicts |
| **helm upgrade release ./chart** | Cập nhật release hiện có | Diff, values được dùng, resource immutable, rollout |
| **helm upgrade --install release ./chart** | Upgrade nếu có, install nếu chưa có | Hữu ích trong pipeline nhưng không phải controller tự chạy liên tục |
| **helm status release** | Xem trạng thái metadata Helm release | Không phải kết luận SLO ứng dụng |
| **helm history release** | Xem revision release | Phân biệt với Deployment revision |
| **helm get values release** | Xem values đã lưu của release | Dữ liệu có thể nhạy cảm; cần quyền phù hợp |
| **helm get manifest release** | Xem manifest đã lưu của release | Không nhất thiết giống live object nếu có drift |
| **helm rollback release REVISION** | Phát hành lại trạng thái theo revision cũ | Không tự rollback dữ liệu DB hoặc mọi side effect |
| **helm uninstall release** | Gỡ các tài nguyên release do Helm quản lý theo semantics tương ứng | Có thể xóa resource đang phục vụ; CRD và retained resources là ca riêng |

### Render trước khi triển khai

~~~bash
helm lint ./hello-web
helm template demo ./hello-web --namespace helm-lab
~~~

**helm template** kết xuất YAML cục bộ và cho phép review nhanh. Nó không tự chứng minh:

- Kubernetes API trên cluster mục tiêu hỗ trợ toàn bộ **apiVersion/kind**.
- Admission policy/RBAC cho phép tạo resource đó.
- Image có thể pull ở node thực tế.
- Pod có thể schedule đủ CPU/memory/PVC/IP.
- Probes đạt Ready hoặc ứng dụng đáp ứng SLO.

Có thể kiểm tra với API server trong **cluster lab/staging** bằng cách truyền manifest render sang dry-run server, nếu quyền và môi trường cho phép. **Tạo namespace helm-lab trong cluster lab trước** (như hướng dẫn ở phần cài release), bởi dry-run không tự tạo namespace đích:

~~~bash
helm template demo ./hello-web --namespace helm-lab |
  kubectl apply --dry-run=server -n helm-lab -f -
~~~

Lệnh trên gọi đến API server để validation/admission ở chế độ dry-run và có thể bị RBAC từ chối. Một số webhook không hỗ trợ dry-run hoặc môi trường cần CRD cài trước. **Không coi dry-run là kiểm thử an toàn tuyệt đối với mọi webhook/extension**, vì những thành phần tùy biến không được thiết kế tốt có thể tạo side effect ngoài API. Kiểm tra quyền, scope và policy của cluster trước.

### Cài đặt, cập nhật và kiểm tra

~~~bash
kubectl create namespace helm-lab

helm install demo ./hello-web \
  --namespace helm-lab

helm status demo --namespace helm-lab
helm get values demo --namespace helm-lab
helm get manifest demo --namespace helm-lab

kubectl -n helm-lab get deployment,service,pods -o wide
kubectl -n helm-lab get endpointslice \
  -l kubernetes.io/service-name=demo-hello-web
~~~

Khi manifest đã vào Kubernetes, **Deployment controller và kubelet** mới duy trì vòng đời Pod. Nếu chart thiếu readiness hoặc Service selector sai, release có thể đã được Helm ghi nhận là triển khai thành công nhưng người dùng vẫn không truy cập được.

### Upgrade và revision

~~~bash
helm upgrade demo ./hello-web \
  --namespace helm-lab \
  --set replicaCount=3

helm history demo --namespace helm-lab
kubectl -n helm-lab rollout status deployment/demo-hello-web
kubectl -n helm-lab get pods -o wide
~~~

Sau upgrade, đừng chỉ xem số revision: đối chiếu số Pod mong muốn, Pod Ready, EndpointSlice và SLI. **--set** theo lệnh có thể ảnh hưởng values được lưu và được tái sử dụng ở lần sau tùy cách gọi upgrade; trong pipeline nên truyền **bộ values có version** và kiểm tra rõ cách reset/reuse values thay vì dựa vào trạng thái ngầm.

### Chờ rollout và rollback

~~~bash
helm upgrade demo ./hello-web \
  --namespace helm-lab \
  --set replicaCount=3 \
  --wait --timeout 5m

helm history demo --namespace helm-lab
# Thay REVISION bằng revision cũ có thật, đã được xem xét
helm rollback demo REVISION --namespace helm-lab
~~~

**--wait** yêu cầu Helm chờ các điều kiện readiness của những resource mà Helm theo dõi theo semantics của lệnh và phiên bản; với Jobs có thể cần cơ chế/flag phù hợp như **--wait-for-jobs**. Nó **không chứng minh HTTP SLO** hoặc transaction nghiệp vụ thành công.

**--atomic** có thể dùng để tự cleanup khi install không thành công hoặc rollback khi upgrade không thành công theo cách Helm hỗ trợ; thường kéo theo behavior chờ. Nhưng không thể bảo đảm hoàn tác những thay đổi ngoài cluster, migration đã ghi dữ liệu, hook side effects hoặc tác động lên PVC/database. Dùng **timeout và phương án rollback/mitigation** đã kiểm thử.

## 8. Helm release state lưu ở đâu, ai được phép đọc?

Trong Helm 3, metadata release mặc định thường được lưu dưới dạng **Secret** trong namespace của release, với các revision của release theo cơ chế storage driver tương ứng. Môi trường có thể cấu hình backend khác như ConfigMap hoặc SQL; không mặc định mọi triển khai có cùng storage driver.

Điều này có những hệ quả:

1. Release name và namespace quyết định phạm vi quản lý của nhiều lệnh Helm. Phải chọn **đúng Kubernetes context và namespace**.
2. Người có quyền đọc dữ liệu release storage có thể nhìn thấy **manifest và values**, bao gồm thông tin nhạy cảm nếu chart đã nhúng vào đó.
3. Nếu xóa nhầm metadata release, việc tiếp tục upgrade/rollback bằng Helm có thể phức tạp dù Deployment/Service vẫn tồn tại.
4. Sao lưu manifest GitOps/chart artifact **không luôn khôi phục đầy đủ lịch sử release**; cần có chiến lược rebuild/re-adopt đã định nghĩa.
5. Không ghi thẳng mật khẩu, token hoặc khóa bí mật vào **values.yaml** hoặc tham số **--set** trên command line, vì chúng có thể xuất hiện trong lịch sử shell, log CI, metadata release hoặc output debug.

### Secrets trong Helm

Một chart có thể sinh resource **Secret**, nhưng Helm không tự trở thành secret manager, không tự thực hiện rotation hoặc kiểm soát lưu giữ dữ liệu nhạy cảm. Các cách thiết kế có thể gồm:

- Dùng external secret operator/secret manager đã được phê duyệt và chart chỉ tham chiếu Secret được cấp.
- Dùng cơ chế mã hóa/sealed secret hoặc pipeline quản lý bí mật có phân quyền phù hợp.
- Giảm dữ liệu bí mật xuất hiện trong release manifests và log render.
- Phân quyền RBAC cho các namespace của release; tránh cấp **get/list secrets** rộng cho mọi người chỉ để xem Helm status.

**Đừng dùng helm template --debug trên môi trường CI công khai nếu values có bí mật.** Việc render để kiểm tra vẫn có thể làm lộ nội dung của Secret nếu công cụ in YAML ra terminal hoặc artifact.

## 9. Kubernetes RBAC và quyền cài đặt chart

Helm gửi request tới Kubernetes API bằng danh tính đã được xác thực từ context/kubeconfig hoặc cơ chế tích hợp tương ứng. Nếu chart muốn tạo một ClusterRoleBinding mà danh tính hiện tại không có quyền, API server vẫn trả **Forbidden**. Helm **không bỏ qua RBAC** chỉ vì resource nằm trong chart.

### Rủi ro thường gặp

- Chart từ bên thứ ba có thể chứa **ClusterRole, ClusterRoleBinding, webhook, CRD** hoặc resource cluster-scoped dù lệnh install dùng **--namespace**.
- Namespace không tự cô lập tài nguyên **cluster-scoped**.
- Hook hoặc Job trong chart có thể chạy với ServiceAccount có quyền mạnh và thực hiện thao tác bên ngoài.
- Một chart có template sử dụng **lookup** có thể đọc dữ liệu từ cluster trong quá trình render khi môi trường cho phép, nên review nguồn chart và quyền của pipeline.
- Release lưu trong một namespace không chứng minh mọi resource nó tạo đều chỉ nằm trong namespace đó.

**Chính sách an toàn:** review đầu ra render, các RBAC rules, container images, hooks, CRDs, external endpoints và chart provenance trước khi cho phép install/upgrade trong môi trường quan trọng.

### Kiểm tra quyền trước khi thay đổi

~~~bash
kubectl config current-context
kubectl auth can-i create deployments -n helm-lab
kubectl auth can-i create services -n helm-lab
kubectl auth can-i create clusterroles
kubectl auth can-i create customresourcedefinitions
~~~

Kết quả **yes/no** chỉ áp dụng cho danh tính hiện tại. Không cần cấp cluster-admin cho pipeline nếu chart chỉ tạo Deployment/Service trong namespace xác định. Quyền cluster-scoped nên được tách thành pipeline platform được kiểm soát nếu thực sự cần.

## 10. CRD, CR và Operator: vì sao Helm không thay thế controller?

**CustomResourceDefinition (CRD)** mở rộng Kubernetes API bằng một loại resource mới. **Custom Resource (CR)** là instance của kiểu đó. **Operator/controller** là tiến trình thực thi logic đối soát cho custom resource.

Helm có thể **đóng gói CRD và CR**, nhưng không tự biến CR thành Deployment, database hay cloud resource nếu chưa có controller tương ứng.

Ví dụ:

~~~yaml
apiVersion: databases.example.org/v1
kind: DatabaseCluster
metadata:
  name: checkout-db
  namespace: shop
spec:
  replicas: 3
~~~

Nếu CRD **DatabaseCluster** đã được đăng ký nhưng operator không chạy, Kubernetes API có thể lưu đối tượng mà **không có logic tự provision database**. Kubernetes không tự biết trường **replicas: 3** của custom resource phải thực hiện điều gì.

### Vòng đời đặc biệt của thư mục crds/

Trong Helm 3, CRD đặt trong thư mục **crds/** được xử lý đặc biệt:

- Khi cài chart, Helm có thể cài CRD trước các template thông thường để API biết kiểu resource mới.
- Các file trong **crds/** không được render bằng template theo cách các file **templates/** được xử lý.
- Helm **không tự upgrade hoặc delete CRD trong crds/** bằng các lệnh upgrade/uninstall thông thường; đây là quyết định vòng đời nhằm tránh xóa nhầm dữ liệu custom resources.
- CRD có thể cần quy trình riêng để nâng cấp schema, version, conversion webhook và backup trước khi đổi phiên bản.

**Đừng kỳ vọng helm upgrade operator chart sẽ tự nâng CRD schema.** Nếu chart vendor có cơ chế riêng hoặc hướng dẫn dùng Job/manifest bổ sung, phải kiểm tra theo phiên bản cụ thể.

### Một số rủi ro liên quan

| Tình huống | Vì sao nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| Cài CR trước khi CRD tồn tại | API không nhận kind/group mới | Quản lý thứ tự CRD → controller → CR |
| Nâng CRD không tương thích với CR lưu trữ | Schema/conversion lỗi, controller không hiểu data | Lập kế hoạch migration, compatibility và backup |
| Uninstall operator nhưng giữ CRD/CR | Không còn controller đối soát; dữ liệu vẫn tồn tại | Đánh giá owner và lifecycle riêng |
| Xóa CRD thủ công | Có thể xóa toàn bộ CR cùng kiểu | Chỉ thực hiện qua quy trình được phê duyệt, có backup/restore |
| Controller lỗi trong lúc Helm release vẫn Deployed | CR không hội tụ dù Helm status tốt | Theo dõi operator health, conditions và child resource |

Với phần mở rộng quan trọng, nhiều tổ chức tách chart **platform CRDs/operators** và chart **ứng dụng tạo CRs**, giúp phân quyền, kiểm thử và sắp thứ tự nâng cấp.

## 11. Helm hooks, Jobs và các hiệu ứng phụ

Helm hỗ trợ **hooks** như pre-install, post-install, pre-upgrade, post-upgrade, pre-delete và test, tùy cấu hình. Hook thường là Kubernetes Job hoặc resource khác kèm annotation.

Ví dụ hook Job phục vụ bài lab:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: "{{ .Release.Name }}-check-config"
  annotations:
    "helm.sh/hook": pre-install,pre-upgrade
    "helm.sh/hook-delete-policy": before-hook-creation,hook-succeeded
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - "echo checking deployment config"
~~~

Ví dụ này **chỉ minh họa annotation hook**, chưa có kiểm tra cấu hình thực. Trong thực tế, Job có thể thực hiện database migration, kiểm tra dependency hoặc tạo resource.

**Cẩn thận với side effects:**

- Một **migration database** có thể không rollback được khi Helm upgrade thất bại.
- Hook có thể hoàn tất thành công trước khi Deployment mới được Ready; cần phân biệt kết quả từng bước.
- Hook resource có lifecycle và chính sách cleanup riêng; không mặc định helm uninstall sẽ xóa tất cả Job đã tạo.
- Hook chạy lại có thể tạo tác động trùng nếu không idempotent.
- Hook thiếu timeout/retry phù hợp có thể làm upgrade kéo dài hoặc thất bại.
- Hook có ServiceAccount với quyền mạnh phải được review như một workload thật.

**Helm rollback không phải database rollback.** Khi có thay đổi schema, thiết kế migration **backward-compatible/expand-and-contract** và kế hoạch khôi phục dữ liệu riêng thay vì trông đợi rollback chart tự đảo ngược mọi thay đổi.

### Helm test

Chart có thể chứa hook dành cho **helm test**, thường là Job chạy kiểm tra sau cài đặt. Lệnh **helm test** chỉ thực thi các test hook có trong chart; nếu chart không định nghĩa test, nó **không tự tạo bài kiểm tra HTTP/SLO**. Nên phối hợp kiểm tra probe, synthetic transaction và metrics ở tầng vận hành.

## 12. Dependency và chuỗi cung ứng chart

Một chart có thể phụ thuộc vào chart khác, ví dụ chart ứng dụng khai báo phụ thuộc một chart được dùng chung. Helm hỗ trợ khai báo dependencies trong **Chart.yaml**, tải/đóng gói bằng **helm dependency update/build** và quản lý **Chart.lock**.

Ví dụ khai báo đơn giản:

~~~yaml
apiVersion: v2
name: checkout-stack
type: application
version: 0.3.0
dependencies:
  - name: redis
    version: "19.0.0"
    repository: "https://charts.example.org"
    condition: redis.enabled
~~~

Địa chỉ/phiên bản trên **là placeholder**, không phải kho hoặc version được xác nhận. Trong hệ thống thật cần dùng nguồn chart đáng tin, kiểm tra compatibility và quyền phân phối.

### Những điều phải kiểm soát

1. **Nguồn chart:** repository/OCI registry, quyền publish và khả năng thay đổi artifact.
2. **Version lock:** commit Chart.lock và kiểm tra artifact thực được tải; không phụ thuộc quá nhiều vào dải version mở khi release production.
3. **Chart provenance/signature:** dùng cơ chế ký/xác minh và trust policy phù hợp; không coi file được tải qua HTTPS là bảo đảm đã qua review.
4. **Image provenance:** chart tin cậy vẫn có thể trỏ tới image không tin cậy hoặc tag bị thay thế.
5. **Subchart values:** giá trị override cho dependency có cấu trúc riêng; tránh tưởng mọi key ở root ảnh hưởng tất cả subchart.
6. **Licensing/CVE:** xem lỗ hổng, vòng đời hỗ trợ và bản quyền của chart, các container images và operator bên trong.
7. **RBAC/CRD/hook:** chart phụ thuộc có thể mang quyền hoặc hành động không xuất hiện trong chart chính nếu chỉ nhìn values.

**Đừng đưa database production vào chart chung chỉ vì cài một lệnh tiện hơn**, nếu database có lifecycle, backup, quyền và thời điểm nâng cấp khác ứng dụng. Đóng gói chung không đồng nghĩa nên vận hành/chuyển phiên bản như một đơn vị nguyên tử.

## 13. Helm, kubectl apply, Kustomize và GitOps khác nhau ra sao?

| Công cụ/cơ chế | Đặc trưng | Ranh giới |
| --- | --- | --- |
| **kubectl apply** | Áp dụng resource manifests vào Kubernetes API theo cơ chế apply tương ứng | Không đóng gói chart/release history như Helm |
| **Kustomize** | Tổ hợp base/overlay, patch resource YAML mà không cần template Go theo kiểu Helm | Không tự quản lý release history như Helm CLI |
| **Helm** | Chart, Go templating, values, dependencies, release revision, hooks | CLI không tự reconcile theo Git liên tục |
| **GitOps controller** | Theo dõi nguồn declarative và đối soát cluster theo chính sách | Có thể dùng Helm/Kustomize như bước dựng manifest; phải cấu hình owner/prune/health |
| **Kubernetes controllers** | Đối soát runtime objects và hạ tầng Kubernetes theo spec | Không thay thế công tác chọn version/chart/manifest của nhóm ứng dụng |

Một hệ thống có thể phối hợp:

~~~mermaid
flowchart LR
    G["Git: chart version + values"] --> O["GitOps controller"]
    O --> H["Helm render / release actions"]
    H --> API["Kubernetes API"]
    API --> C["Kubernetes controllers"]
    C --> W["Pods / Services / volumes"]
    C --> API
    O -. "Poll/watch nguồn và đối chiếu drift" .-> API
~~~

**Không coi đây là hành vi của mọi GitOps tool:** có tool quản lý release trực tiếp qua Helm storage, có tool dùng Helm để render rồi apply resource; chiến lược ownership/pruning khác nhau. Trước khi triển khai, phải xác định **đúng actor nào đang quản lý live resources**, và tránh để nhiều controller cùng quản lý cùng một field không có thỏa thuận.

### Drift xảy ra thế nào?

Giả sử Helm chart khai báo **replicaCount: 3**, nhưng HPA đang scale Deployment thành **6** vì CPU tăng.

- Nếu chỉ cài bằng Helm CLI, Helm không liên tục ép replicas về 3; HPA có thể tiếp tục điều khiển theo policy.
- Nếu lần sau chạy Helm upgrade với template luôn render **spec.replicas: 3**, thao tác phát hành có thể làm trường đó bị đặt lại hoặc tranh chấp với HPA tùy cơ chế update/ownership.
- Nếu GitOps controller còn quản lý field này liên tục, HPA và GitOps có thể tạo **dao động** khi mong muốn mâu thuẫn.

**Thiết kế tốt:** chart hỗ trợ chế độ autoscaling để **không quản lý trường spec.replicas khi HPA đang sở hữu scale**, hoặc có cơ chế ignore differences theo đúng công cụ/field semantics và hợp đồng rõ ràng. Phải kiểm thử cách chart, HPA và GitOps tương tác trên staging.

### Mutating webhook và sự khác biệt live/manifest

Admission webhook có thể bổ sung annotation, sidecar, securityContext hoặc giá trị mặc định vào resource sau khi Helm render. Kubernetes cũng có defaulting/normalization. Vì thế:

~~~text
Manifest render từ chart
    ≠ luôn giống từng byte với
Live resource lấy bằng kubectl get -o yaml
~~~

Đó không nhất thiết là drift nguy hiểm. Hãy phân biệt **những field do Helm/GitOps quản lý**, field được admission/Kubernetes bổ sung và field do controller khác quản lý. So sánh mù quáng toàn bộ YAML có thể tạo cảnh báo giả.

## 14. Chu trình phát hành an toàn: từ pull request đến theo dõi SLO

Một quy trình tối thiểu cho Helm chart nên có các tầng kiểm tra:

~~~mermaid
flowchart TD
    A["Thay đổi chart / values trong Git"] --> B["Review thay đổi, image, dependencies, quyền"]
    B --> C["helm lint + schema validation"]
    C --> D["helm template với values môi trường"]
    D --> E["Diff + kiểm tra YAML/Kubernetes policies"]
    E --> F["Triển khai staging, chạy tests"]
    F --> G["Phê duyệt theo change policy"]
    G --> H["Install/upgrade production theo kế hoạch"]
    H --> I["Theo dõi Deployment/Pod/Service/SLI"]
    I --> J{"Đạt tiêu chí nghiệm thu?"}
    J -->|Có| K["Ghi release/đóng thay đổi"]
    J -->|Không| L["Mitigation/rollback có đánh giá data"]
~~~

### Các cổng kiểm tra quan trọng

**Trước render**

- Xác nhận chart source, pinned version, app image digest và license/security review.
- Xác nhận values môi trường đúng namespace, release name, DNS hostname và resource requests/limits.
- Kiểm tra chart dependencies, schema và giá trị mặc định mới có thể làm thay đổi deployment không chủ ý.
- Xem quyền RBAC/ServiceAccount, hooks và CRDs.

**Sau render**

- Xem toàn bộ resource YAML được sinh ra; tìm resource cluster-scoped và Secret nhạy cảm.
- Kiểm tra **Deployment selector bất biến**, service targetPort/labels, readiness/liveness, storage topology và HPA ownership.
- Diff với manifest/release hiện tại thông qua công cụ phù hợp. **helm diff** là plugin tùy chọn nếu được cài và được tin cậy, không phải lệnh built-in mặc định trong mọi môi trường.
- Validation theo Kubernetes version/API đang sử dụng; nếu có server-side dry-run, chỉ dùng trong cluster được phê duyệt.

**Khi triển khai**

- Chọn chiến lược RollingUpdate, maxSurge/maxUnavailable và capacity node phù hợp.
- Đảm bảo PDB, topology spread/affinity và ResourceQuota không khiến Pod surge bị kẹt.
- Chỉ định **timeout**, chế độ wait, cơ chế rollback/mitigation nếu hợp lệ.
- Quản lý migration, CRD/operator và external resources theo thứ tự đã thử.
- Giữ lịch sử release và build artifact dễ truy vết, nhưng bảo vệ dữ liệu nhạy cảm.

**Sau triển khai**

- Xem **helm status/history**, đồng thời kiểm tra Deployment available replicas, Pod Ready và EndpointSlice.
- Đo HTTP/gRPC error rate, latency p95/p99, throughput, synthetic transaction và SLO.
- Quan sát HPA, CPU throttling/OOMKilled, PVC/mount errors, NetworkPolicy và DNS egress nếu có thay đổi liên quan.
- Khi lỗi, xác định nguyên nhân từ app/node/control plane/Helm hook trước khi chọn rollback.
- Ghi mốc thay đổi, phiên bản chart/image, kết quả kiểm tra và người phê duyệt.

**Cảnh báo quan trọng:** Helm release đã **Deployed** chỉ nói về kết quả quản lý release theo Helm. Nó không cam kết toàn bộ backend có đủ capacity hoặc chất lượng giao dịch người dùng đã đạt SLO.

## 15. Những lỗi Helm thường gặp và cách chẩn đoán

### Lỗi render template

Triệu chứng:

~~~text
Error: YAML parse error on hello-web/templates/deployment.yaml
~~~

Nguyên nhân thường gặp: sai indentation, biểu thức template cho ra null/chuỗi không đúng kiểu, key không tồn tại hoặc whitespace trim làm dính hai dòng.

Hướng xử lý:

~~~bash
helm lint ./hello-web
helm template demo ./hello-web --namespace helm-lab --debug
~~~

**Không in manifest có Secret ra terminal/log CI không bảo vệ.** Xem file template và values tại vị trí được báo; kiểm tra YAML kết xuất, không chỉ dòng template nguồn.

### Lỗi quyền khi install

Triệu chứng:

~~~text
Error: ... is forbidden: User ... cannot create resource ...
~~~

Đây là phản hồi authorization/admission của **Kubernetes API**, không phải bằng chứng Helm không hỗ trợ kind. Đọc resource, namespace và verb bị từ chối; đối chiếu với RBAC/policy hiện hành, cấp quyền tối thiểu theo quy trình.

### Resource trùng tên hoặc đã thuộc release khác

Triệu chứng: Helm không thể tiếp quản một Service/Deployment đã tồn tại vì metadata/ownership không phù hợp.

**Không xóa resource production chỉ để helm install vượt lỗi.** Xác định resource hiện tại do ai quản lý (kubectl, Helm release khác, GitOps, operator), có lưu lượng hoặc dữ liệu nào phụ thuộc không. Việc adopt/đổi ownership chỉ thực hiện theo kế hoạch đã được phê duyệt và thử trên staging.

### Chart render hợp lệ nhưng Pod Pending

Các nguyên nhân thường không nằm ở cú pháp Helm:

- Scheduler thấy **Insufficient cpu/memory/ephemeral-storage**, taints, topology spread/affinity mismatch.
- PVC chưa bind hoặc volume có node affinity ở zone khác.
- ImagePullBackOff do registry, credentials, egress, TLS hoặc disk.
- ReadinessProbe không thành công hoặc ứng dụng crash/OOMKilled.

Chẩn đoán Kubernetes:

~~~bash
kubectl -n helm-lab get deployment,replicaset,pods -o wide
kubectl -n helm-lab describe deployment demo-hello-web
kubectl -n helm-lab get events --sort-by=.lastTimestamp
kubectl -n helm-lab describe pod POD_NAME
~~~

### Upgrade dừng vì resource immutable

Ví dụ đổi trường **Deployment selector** hoặc một số thuộc tính không được phép sửa trên resource hiện hữu. API server trả lỗi; đổi giá trị chart chưa đủ để “khôi phục” cùng object theo kiểu update.

Chọn một phương án đã đánh giá:

1. **Giữ selector/identity ổn định** trong chart.
2. Tạo resource mới với tên khác và chuyển lưu lượng có kiểm soát nếu kiến trúc cho phép.
3. Đánh giá quá trình migration dữ liệu/traffic, không xóa PVC hoặc Service đang dùng chỉ để vượt validation.

### Release Pending hoặc hook mắc kẹt

Khi một release ở trạng thái **pending-install/pending-upgrade/pending-rollback** hoặc hook Job thất bại:

- Xem **helm status**, **helm history**, Kubernetes Job/Pod/Events.
- Xác định có thao tác Helm khác đang chạy, lock trạng thái release hay Job hook chưa kết thúc không.
- Không tự xóa Secret release metadata để “mở khóa” khi chưa hiểu hậu quả.
- Với migration data, kiểm tra side effect đã xảy ra trước khi rollback chart.
- Khôi phục theo runbook release và dữ liệu đã được phê duyệt, không lặp upgrade vô hạn.

### Drift giữa Helm manifest và live resources

Dùng:

~~~bash
helm get manifest demo --namespace helm-lab
kubectl -n helm-lab get deployment demo-hello-web -o yaml
kubectl -n helm-lab get service demo-hello-web -o yaml
~~~

So sánh các field có ý nghĩa, lưu ý defaulting/admission/status/managedFields. Nếu HPA hoặc GitOps đang quản lý một field, không coi mọi khác biệt là lỗi cần ghi đè.

## 16. Lab: đóng gói, triển khai và cập nhật một chart

**Mục tiêu:** tự quan sát quá trình Helm **render/điều khiển release** và Kubernetes **điều phối Pod** là hai việc khác nhau. Chỉ thực hiện trong cluster lab/staging hoặc namespace được cấp quyền. Không ghi credentials/Secret production vào chart thực hành.

### Phần A — Chuẩn bị chart

Trên máy học có Helm và kubectl, tạo thư mục **hello-web** với bốn file đã trình bày trong phần 5:

~~~text
hello-web/Chart.yaml
hello-web/values.yaml
hello-web/templates/deployment.yaml
hello-web/templates/service.yaml
~~~

Có thể dùng **helm create hello-web** để lấy khung mặc định rồi sửa/loại bỏ các template không cần thiết, nhưng lưu ý bộ khung mà Helm tạo ra **không giống hoàn toàn** bốn file tối giản ở trên. Để so kết quả đúng bài học, tạo đúng nội dung bốn file đã cho.

Trước khi kết nối cluster:

~~~bash
helm lint ./hello-web
helm template demo ./hello-web --namespace helm-lab
~~~

Câu hỏi: sau render có bao nhiêu object? Đâu là tên Deployment/Service, giá trị replica, image và selectors? Vì sao không có đối tượng tên **Chart** được Kubernetes tạo từ Chart.yaml?

### Phần B — Cài release trong namespace riêng

~~~bash
kubectl create namespace helm-lab
kubectl config current-context

helm install demo ./hello-web \
  --namespace helm-lab \
  --wait --timeout 5m

helm status demo --namespace helm-lab
helm history demo --namespace helm-lab

kubectl -n helm-lab get deployment,service,pods -o wide
kubectl -n helm-lab get endpointslice \
  -l kubernetes.io/service-name=demo-hello-web
~~~

**Kỳ vọng:** Helm có release **demo**, Kubernetes có Deployment và Service tương ứng, Deployment tạo Pod theo số replica. Nếu image không thể pull hoặc node không đủ tài nguyên, Helm có thể timeout với **--wait**; đọc events và sửa nguyên nhân, không tăng timeout vô hạn.

### Phần C — Quan sát Kubernetes tự đối soát sau khi Helm kết thúc

Trong namespace lab, lấy tên Pod thực rồi **xóa một Pod do Deployment quản lý**:

~~~bash
kubectl -n helm-lab get pods -o wide
kubectl -n helm-lab delete pod POD_NAME
kubectl -n helm-lab get pods -w
~~~

Thay **POD_NAME** bằng tên thật chỉ thuộc namespace lab.

**Kỳ vọng:** ReplicaSet/Deployment controllers tạo Pod thay thế để duy trì **replicaCount: 2**. Không có lệnh Helm đang chạy trong quá trình đó. Đối chiếu **helm history** trước/sau: thao tác xóa Pod và controller tự phục hồi **không tạo một Helm release revision mới**.

Nếu Pod mới Pending, kiểm tra scheduling, image pull và events. Xóa Pod trực tiếp không mô phỏng đầy đủ mất node/zone và không phải phép thử PDB/eviction tự nguyện.

### Phần D — Thay đổi values và upgrade

Từ chart ban đầu, chạy:

~~~bash
helm upgrade demo ./hello-web \
  --namespace helm-lab \
  --set replicaCount=3 \
  --wait --timeout 5m

helm history demo --namespace helm-lab
helm get values demo --namespace helm-lab
kubectl -n helm-lab rollout status deployment/demo-hello-web
kubectl -n helm-lab get pods -o wide
~~~

**Kỳ vọng:** Helm ghi nhận revision mới, Deployment.spec.replicas thành 3, Kubernetes controller tạo thêm Pod. Đây là **thay đổi desired state bằng Helm**, khác với việc Pod tự được tạo lại ở phần C.

Câu hỏi: nếu Pod thứ ba bị Pending do node thiếu CPU, lỗi thuộc **giá trị requests**, scheduling/capacity hay Helm template? Các bằng chứng nào cần trước khi quyết định giảm replicas hoặc bổ sung node?

### Phần E — Xem lịch sử và rollback trong lab

~~~bash
helm history demo --namespace helm-lab
# Thay REVISION_CU bằng số revision có thật từ history
helm rollback demo REVISION_CU \
  --namespace helm-lab \
  --wait --timeout 5m

kubectl -n helm-lab get deployment demo-hello-web
kubectl -n helm-lab get pods -o wide
helm history demo --namespace helm-lab
~~~

Khi rollback về cấu hình ban đầu, số replica thường trở về 2 nếu đó là spec đã lưu trong revision cũ. Lưu ý **rollback tạo hành động release mới trong lịch sử**, không tua ngược thời gian của Pod/Deployment về byte-for-byte đúng trạng thái cũ. Nếu chart có migration hoặc Secret side effects, rollback sẽ có phạm vi hạn chế.

### Phần F — Dọn lab

~~~bash
helm uninstall demo --namespace helm-lab
kubectl -n helm-lab get deployment,service,pods
kubectl delete namespace helm-lab
~~~

Chỉ xóa namespace khi **helm-lab** được tạo riêng cho bài lab và chắc chắn không có tài nguyên cần giữ. Helm uninstall **không phải phép xóa an toàn mặc định cho mọi dữ liệu**: với chart có PV/PVC, resource-policy keep, CRD hoặc external resources, phải đánh giá lifecycle riêng. Chart lab này không khai báo PVC hoặc CRD để việc dọn dẹp đơn giản hơn.

## 17. Case study: Helm upgrade thành công nhưng checkout vẫn lỗi

**Tình huống giả định:** đội platform có chart **checkout-web**. Sau cập nhật values production, pipeline chạy **helm upgrade** thành công, release status = **Deployed**. Tuy nhiên số request 503 tăng và p99 latency xấu đi.

**Bằng chứng:**

1. Chart mới đặt **replicaCount: 3**, nhưng HPA từng scale checkout-api lên 8 ở tải đỉnh; lần upgrade đã đưa số replica về thấp hơn trong một giai đoạn.
2. **readinessProbe** của phiên bản mới trả OK trước khi connection pool database được warm-up đầy đủ; Kubernetes có thể nhận Pod vào endpoint sớm hơn mức ứng dụng chịu được.
3. Node đủ chỗ cho Pod mới, nên rollout và Kubernetes readiness ở mức cơ bản đều có thể báo thành công, nhưng throughput không đáp ứng SLO.
4. Dashboard chỉ có **helm status** và Deployment availableReplicas, thiếu HTTP error rate/latency gắn theo thời điểm release.

**Cách điều tra:**

- So **helm history/get values/get manifest** với live Deployment/HPA.
- Kiểm tra endpoint readiness, logs/traces, pool/CPU/memory và request rate.
- Phân biệt lỗi **Helm render/upgrade**, **field ownership với HPA**, và **hành vi ứng dụng**.
- Nếu cần mitigation/rollback, xác định có migration DB hoặc thay đổi external data không thể đảo ngược không.
- Điều chỉnh chart để hỗ trợ autoscaling mà không liên tục quản lý cùng replicas field, sửa readiness và thêm synthetic checks vào release gates.

**Bài học:** “Helm báo Deployed” chỉ là một tín hiệu của quy trình phát hành. **Khả dụng của dịch vụ phải được chứng minh bằng Kubernetes status và SLI người dùng**, đồng thời tránh mâu thuẫn giữa giá trị template và controller runtime.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Coi Helm là controller tự theo dõi Pod 24/7 | Chẩn đoán nhầm nguyên nhân khi Pod chết hoặc Pending | Phân biệt Helm CLI với Kubernetes reconcilers |
| Coi chart version là image/app version | Khó truy vết nội dung thật được chạy | Ghi riêng chart version, appVersion, image digest |
| Copy một chart cho mọi môi trường rồi chỉnh YAML sinh ra thủ công | Drift và khó review | Quản lý chart + values theo Git, review manifest render |
| Chỉ xem values, không xem output của template | Bỏ sót RBAC/CRD/hook và resource thừa | helm template + policy validation |
| Coi helm lint là chứng minh ứng dụng đã sẵn sàng | Pod vẫn ImagePullBackOff, NotReady hoặc 503 | Kiểm tra API, rollout, readiness và SLO |
| Đưa mật khẩu vào values và log --debug | Lộ bí mật qua CLI, metadata release, artifacts | Dùng secret manager/pipeline an toàn |
| Coi --namespace cô lập mọi tài nguyên chart | Chart vẫn có thể tạo ClusterRole/CRD | Kiểm tra cluster-scoped objects và quyền |
| Nghĩ helm uninstall xóa/khôi phục toàn bộ dữ liệu | CRD, external resources, PV có lifecycle riêng | Lập kế hoạch dữ liệu và owner riêng |
| Kỳ vọng helm upgrade tự nâng CRD trong crds/ | Schema mới không được áp dụng | Quản lý CRD upgrade theo quy trình |
| Dùng rollback chart để hoàn tác migration DB | Dữ liệu/schema không trở về an toàn | Migration tương thích + backup/DR |
| Chạy hook không idempotent | Duplicate side effects khi retry/rollback | Thiết kế hook, timeout, lifecycle và runbook |
| Helm và HPA/GitOps cùng quản lý replicas | Scale dao động, mất capacity | Quy định field ownership, chart autoscaling mode |
| Đổi selector Deployment tùy ý giữa các chart version | API từ chối cập nhật field bất biến | Giữ selector ổn định hoặc migration có kiểm soát |
| Đọc helm get manifest như live state | Bỏ qua drift/admission và status runtime | So với kubectl get và events |
| Không khóa chart dependencies | Bản build khác nhau theo thời gian | Lock version/digest và kiểm tra provenance |
| Dùng chart bên thứ ba không audit quyền | Rủi ro truy cập/side effects ở cluster | Review manifests, RBAC, hooks, images |
| Rollout có sẵn Pod Ready nhưng không kiểm tra SLI | Người dùng vẫn lỗi hoặc latency cao | Synthetic tests và metrics sau deployment |
| Xóa Pod để kiểm chứng Helm rollback | Lẫn cơ chế tự chữa của ReplicaSet với release history | Thử riêng xóa Pod và upgrade/rollback |

## 19. Checklist nghiệm thu trước khi dùng Helm trong production

**Chart và tính tái lập**

- Chart có cấu trúc hợp lệ, version rõ, dependencies được khóa và nguồn artifact được kiểm soát.
- Values cho mỗi môi trường nằm trong quy trình review/version hóa; schema đủ để bắt lỗi quan trọng.
- Image tag/digest, resource requests/limits, topology, probes và labels ổn định.
- Template render ra Kubernetes resources với tên, scope, selector, ports và securityContext đúng.

**Bảo mật và quản trị**

- Kiểm tra ServiceAccount/RBAC, Secrets, CRDs, hooks, cluster-scoped resources và nguồn chart.
- Release metadata/values không làm lộ bí mật; namespace và quyền đọc release state được kiểm soát.
- Chart không tự nhận quyền quản lý resource hoặc field do HPA, GitOps/controller khác sở hữu.

**Triển khai và vòng đời**

- Helm lint/template và validation đã được thực hiện với values thực của môi trường đích.
- Mọi thay đổi có diff, kế hoạch rollout, capacity cho surge, timeout, rollback/mitigation.
- CRD/operator/DB migration có kế hoạch nâng cấp/phục hồi riêng, không phụ thuộc mù quáng vào Helm rollback.
- Bản release và manifest được lưu vết; có quy trình xử lý release pending/hook failure và quản lý CRD/PV khi uninstall.

**Khả dụng của Kubernetes và người dùng**

- Deployment Ready/Available, Service EndpointSlice, HPA/PDB, scheduler và kubelet hoạt động theo trạng thái mong muốn.
- SLI ứng dụng (lỗi, latency, throughput, transaction) được theo dõi xuyên suốt release.
- Có on-call/runbook phân biệt lỗi template, RBAC/admission, Pod/node/network/storage và dependency.
- Đã kiểm thử trong staging việc upgrade, rollback, mất Pod, Pending và drift ownership.

**Nguyên tắc kết luận:** Helm là lớp **đóng gói và phát hành cấu hình Kubernetes**, giúp tái sử dụng manifest và quản lý lịch sử thay đổi. **Kubernetes controllers mới là cơ chế duy trì trạng thái mong muốn tại runtime**; những yêu cầu về bảo mật, dữ liệu, khả dụng, autoscaling và SLO vẫn phải được thiết kế và kiểm chứng ở các lớp tương ứng. Một quy trình tốt kết hợp Helm chart được review, Kubernetes reconciliation được quan sát và tiêu chí nghiệm thu dựa trên tác động thật tới dịch vụ.
