# Triển khai cùng ứng dụng tới nhiều cluster bằng ApplicationSet

ApplicationSet cho phép mô tả một mẫu Application và sinh nhiều Application từ danh sách cluster được chọn. Mỗi Application có nguồn Git, project và destination rõ ràng; Application controller tiếp tục đồng bộ từng ứng dụng với cluster đích tương ứng.

Cách làm này giảm việc sao chép manifest Application, nhưng không biến nhiều cluster thành một giao dịch triển khai duy nhất. Một cluster có thể Synced và Healthy trong khi cluster khác thiếu quyền, không tải được image hoặc chưa có phiên bản API cần thiết. Người vận hành phải kiểm soát cả tập cluster được chọn lẫn bằng chứng triển khai ở từng cluster.

Bài này dùng Cluster generator để triển khai một ứng dụng từ cùng một Git commit tới hai cluster lab, kiểm tra rollout từng nơi, rồi mở rộng sang cấu hình theo môi trường và vòng đời thêm/bớt cluster.

## 1. Mô hình: một ApplicationSet, nhiều Application, nhiều trạng thái độc lập

~~~mermaid
flowchart TD
    R["Cluster registration và label được quản lý"] --> G["Cluster generator + selector"]
    T["Template Application + Git commit đã chọn"] --> S["ApplicationSet controller"]
    G --> S
    S --> A["Application fleet-demo-west"]
    S --> B["Application fleet-demo-east"]
    A --> C["Cluster west / namespace fleet-demo"]
    B --> D["Cluster east / namespace fleet-demo"]
    C --> E["Sync và health của west"]
    D --> F["Sync và health của east"]
~~~

Ví dụ đầu ra:

| Application | Nguồn | Destination | Namespace |
|---|---|---|---|
| `fleet-demo-west` | Cùng repo, path và Git SHA | API server west | `fleet-demo` |
| `fleet-demo-east` | Cùng repo, path và Git SHA | API server east | `fleet-demo` |

Hai Deployment tại hai cluster có thể cùng tên `fleet-demo`. Chúng ở hai Kubernetes API khác nhau. Hai Application trong namespace quản lý Argo CD phải có tên khác nhau.

Các lớp cần phân biệt:

- **ApplicationSet:** chọn cluster và sinh/cập nhật Application.
- **Application:** đại diện một lần triển khai của ứng dụng tại một destination.
- **Workload:** Deployment, Service, ConfigMap và resource khác trên cluster đích.
- **Traffic/data:** cân bằng tải liên cluster, DNS toàn cục và sao chép dữ liệu cần thiết kế riêng.

ApplicationSet không tự thiết lập kết nối mạng giữa cluster, không đồng bộ database và không tự chuyển traffic khi một vùng lỗi.

## 2. Chọn generator phù hợp

| Nguồn danh sách cluster | Lựa chọn phù hợp | Đặc điểm |
|---|---|---|
| Cluster đã đăng ký trong Argo CD với metadata rõ ràng | Cluster generator | Dùng inventory đăng ký và selector |
| Danh sách ngắn, cố định được review trực tiếp | List generator | Ghi tường minh tên/server và tham số |
| Inventory trong repository riêng | Git generator hoặc kết hợp phù hợp | Cần nối inventory với registration và policy |
| Nhiều ứng dụng nhân với nhiều cluster | Matrix của nguồn ứng dụng và Cluster generator | Cần kiểm soát tích số lượng và tên không trùng |

Với một ứng dụng và các cluster đã đăng ký, Cluster generator thường là điểm bắt đầu rõ ràng nhất. Không cần Matrix chỉ để tạo hai Application của cùng một ứng dụng.

Cluster generator dùng thông tin đăng ký cluster của Argo CD, thường được lưu trong Secret ở namespace Argo CD. Nó cung cấp các tham số như `name`, `nameNormalized`, `server` và metadata để template sử dụng. [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/).

Một cluster không tự trở thành destination hợp lệ chỉ vì có một dòng tên trong Git. Argo CD vẫn phải có kết nối, credential, quyền target và chính sách project phù hợp.

## 3. Hợp đồng metadata của fleet

Trước khi viết ApplicationSet, định nghĩa metadata có ý nghĩa vận hành:

~~~yaml
metadata:
  labels:
    argocd.argoproj.io/secret-type: cluster
    fleet.example.com/name: fleet-demo-lab
    fleet.example.com/enabled: "true"
    fleet.example.com/id: west
    fleet.example.com/environment: lab
    fleet.example.com/rollout-ring: canary
~~~

Các label này nằm trên **Secret đăng ký cluster**, không phải trên Node hoặc Namespace của target.

| Label | Ý nghĩa | Ai nên thay |
|---|---|---|
| `fleet.example.com/name` | Fleet ứng dụng được tham gia | Platform hoặc chủ sở hữu inventory |
| `fleet.example.com/enabled` | Có được chọn cho lần sinh hiện tại không | Luồng onboarding/offboarding |
| `fleet.example.com/id` | ID ngắn, ổn định, duy nhất cho công thức tên | Luồng đăng ký cluster |
| `fleet.example.com/environment` | Chọn cấu hình môi trường khi cần | Luồng cấu hình được review |
| `fleet.example.com/rollout-ring` | Metadata phục vụ phân nhóm rollout | Luồng release |

Đổi label membership có thể làm xuất hiện hoặc biến mất Application. Đổi ID có thể tương đương xóa Application tên cũ và tạo tên mới. Những thay đổi này cần được review như thay đổi triển khai, không chỉ như thao tác trang trí metadata.

Label ID nên:

- Ngắn và phù hợp với tên Kubernetes khi ghép vào công thức.
- Không chứa thông tin có thể đổi như địa chỉ IP hay tên hiển thị của nhân viên.
- Duy nhất trong phạm vi ApplicationSet.
- Được giữ ổn định suốt vòng đời cluster registration dự kiến.

`nameNormalized` giúp chuẩn hóa tên cluster nhưng không bảo đảm tính duy nhất sau chuẩn hóa hoặc chiều dài sau khi ghép hậu tố. Hai chuỗi khác nhau có thể trở thành cùng một tên. Nếu dùng ID riêng, vẫn phải kiểm tra trùng và độ dài.

Với key label có dấu `/` hoặc `.`, Go Template thường truy cập bằng `index`:

~~~gotemplate
{{ index .metadata.labels "fleet.example.com/id" }}
~~~

`missingkey=error` có ích nhưng không thay thế kiểm tra dữ liệu: truy cập map qua `index` không nên được coi là đã kiểm tra đủ mọi key rỗng hoặc mọi giá trị sai nghiệp vụ. Trong lab, selector cho phép tường minh hai ID `west` và `east` để làm rõ phạm vi.

## 4. Chọn cluster phải tường minh

Một selector có thể kết hợp điều kiện nhãn:

~~~yaml
generators:
  - clusters:
      selector:
        matchLabels:
          argocd.argoproj.io/secret-type: cluster
          fleet.example.com/name: fleet-demo-lab
          fleet.example.com/enabled: "true"
        matchExpressions:
          - key: fleet.example.com/id
            operator: In
            values: ["west", "east"]
~~~

Các điều kiện `matchLabels` và các biểu thức phải cùng thỏa mãn. Hai giá trị trong `In` thể hiện lựa chọn một trong hai ID.

Cách này có hai lớp chọn:

1. Cluster phải chủ động thuộc fleet và được bật.
2. Cluster ID phải nằm trong allowlist của lab.

Cluster mới có label fleet đúng nhưng ID `north` chưa tự được triển khai. Cần review và thêm ID vào manifest ApplicationSet. Với một fleet lớn, có thể thay allowlist bằng hợp đồng inventory khác, chẳng hạn ID tồn tại và membership được platform kiểm soát; khi đó việc sửa label trở thành một đường cấp triển khai trực tiếp và phải được quản trị tương ứng.

### Local cluster

Cluster mặc định nơi Argo CD đang chạy có thể không có Secret đăng ký tường minh. Một selector dựa trên label Secret có thể không chọn local cluster mặc định này.

Tuy nhiên, nếu local cluster đã có registration Secret và các label khớp, nó có thể được chọn. Không coi `secret-type: cluster` là bảo đảm “chỉ remote trong mọi cấu hình”. Kiểm tra tập endpoint thực tế trước apply.

### Một endpoint không phải hai cluster độc lập

Không tạo hai Secret cùng trỏ một API endpoint rồi gọi đó là hai target vật lý độc lập. Việc đó có thể tạo hai Application quản lý cùng namespace/resource và dẫn đến tranh chấp ownership.

Trước khi sinh, kiểm tra:

~~~text
mỗi cluster ID → đúng một registration dự kiến
mỗi registration → đúng endpoint dự kiến
mỗi Application → một destination không chồng lấn ngoài ý muốn
~~~

## 5. Điều kiện trước khi triển khai

Đối với từng target, chuẩn bị độc lập:

| Nhóm | Kiểm tra |
|---|---|
| Đăng ký | Name/server đúng; credential không hết hạn và có đường rotation |
| Mạng | Pod Argo CD truy cập được API endpoint; private route/proxy đúng |
| TLS | CA và hostname hợp lệ |
| Quyền | Đọc trạng thái và tạo/sửa/xóa các kind ứng dụng cần trong namespace |
| Namespace | `fleet-demo` đã tồn tại, có quota và policy phù hợp |
| API | Các kind/API version trong output render được hỗ trợ |
| Runtime | Image kéo được; registry credential và admission phù hợp |
| Project | Cho phép đúng repo, server/namespace và kind |
| Tải | Cluster có tài nguyên cho rollout và số replica cần thiết |

Không mặc định credential của hai cluster có cùng quyền chỉ vì đều mang tên service account `argocd-manager`. Cũng không mặc định một chart render được ở west sẽ được admission của east chấp nhận.

Trong lab dưới, namespace được platform tạo trước để tránh cấp quyền tạo Namespace cho danh tính triển khai. Nếu chọn `CreateNamespace=true` ở hệ thống khác, phải cấp và kiểm chứng quyền cấp cluster tương ứng; destination namespace không tự cấp quyền đó.

## 6. Lab: chuẩn bị nguồn ứng dụng chung

Lab dùng:

- Một instance Argo CD có ApplicationSet controller.
- Hai cluster thật sự độc lập, đã đăng ký là west và east.
- Namespace `fleet-demo` đã được bootstrap trên mỗi target.
- Một Git repository thử nghiệm mà Argo CD đọc được.
- Đồng bộ thủ công, chưa bật autosync.
- Policy `create-update` của ApplicationSet đã được xác nhận có hiệu lực.

Nếu controller không cho override policy theo ApplicationSet, manifest per-set không tự quyết định policy hiệu lực. Quản trị viên phải chuẩn bị môi trường lab theo cấu hình controller thực tế. Không tự đổi policy dùng chung để phục vụ một lab chưa được đánh giá.

### 6.1. Cấu trúc repository

~~~text
apps/
└── fleet-demo/
    └── base/
        ├── kustomization.yaml
        ├── deployment.yaml
        └── service.yaml
~~~

`kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
configMapGenerator:
  - name: fleet-demo-page
    literals:
      - 'index.html=<h1>fleet-demo release one</h1>'
~~~

`deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fleet-demo
  labels:
    app.kubernetes.io/name: fleet-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: fleet-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: fleet-demo
    spec:
      containers:
        - name: web
          image: nginx:1.28.0
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          volumeMounts:
            - name: page
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: page
          configMap:
            name: fleet-demo-page
~~~

`service.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: fleet-demo
  labels:
    app.kubernetes.io/name: fleet-demo
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: fleet-demo
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Image là ví dụ cho lab. Trước sync, chọn image/tag hoặc digest được chấp thuận và có thể kéo ở cả hai cluster; nếu admission yêu cầu non-root hoặc chính sách khác, chuẩn bị image và manifest đáp ứng chính sách đó. Khi cần tái lập chính xác artifact, pin digest thay vì chỉ dựa vào một tag có thể thay đổi.

Kustomize đổi tên ConfigMap được sinh bằng hậu tố hash và viết lại reference tương ứng trong Deployment. Thay nội dung trang làm thay đổi tham chiếu trong Pod template, giúp có rollout để quan sát. Kiểm tra output:

~~~bash
kubectl kustomize apps/fleet-demo/base
~~~

Commit toàn bộ nguồn và ghi lại SHA thực tế:

~~~bash
git rev-parse HEAD
~~~

Dùng SHA đó cho `targetRevision` của ApplicationSet. Placeholder `<APP_COMMIT_SHA>` trong ví dụ tiếp theo phải được thay trước apply. Pin Git commit ổn định nội dung Git; artifact bên ngoài Git như image tag vẫn có vòng đời riêng.

## 7. Chuẩn bị registration metadata và AppProject

### 7.1. Kiểm kê registration mà không in credential

Trong Bash, dùng context của cluster quản lý:

~~~bash
management_context=argocd-lab

kubectl --context="$management_context" -n argocd get secrets \
  -l argocd.argoproj.io/secret-type=cluster -o json |
  jq '.items[] | {
    secret: .metadata.name,
    cluster: (.data.name | @base64d),
    server: (.data.server | @base64d),
    labels: .metadata.labels
  }'
~~~

Lệnh chọn tên, endpoint và labels; không dump `config` chứa credential. Xác định đúng Secret west/east trước khi ghi label.

Ví dụ sau giả sử hai Secret tên `cluster-west` và `cluster-east`; thay bằng tên thật:

~~~bash
kubectl --context="$management_context" -n argocd label secret cluster-west \
  fleet.example.com/name=fleet-demo-lab \
  fleet.example.com/enabled=true \
  fleet.example.com/id=west \
  fleet.example.com/environment=lab \
  fleet.example.com/rollout-ring=canary --overwrite

kubectl --context="$management_context" -n argocd label secret cluster-east \
  fleet.example.com/name=fleet-demo-lab \
  fleet.example.com/enabled=true \
  fleet.example.com/id=east \
  fleet.example.com/environment=lab \
  fleet.example.com/rollout-ring=stable --overwrite
~~~

Nếu một controller hoặc Git đã quản lý metadata Secret, cập nhật nguồn đó theo quy trình lab để thay đổi không bị đối soát ngược. Không tạo Secret mới chỉ để thêm label cho một registration đã tồn tại.

### 7.2. AppProject giới hạn đúng hai target

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: fleet-demo-lab
  namespace: argocd
spec:
  description: Same application on two lab clusters
  sourceRepos:
    - https://github.com/example/fleet-demo-config.git
  destinations:
    - server: https://api.west.example.com:6443
      namespace: fleet-demo
    - server: https://api.east.example.com:6443
      namespace: fleet-demo
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
~~~

Thay repo và endpoint bằng giá trị registration thực tế. Đừng lấy URL API của west điền cho east vì tên hiển thị trông giống nhau.

Project cố định trong template giúp tập quyền không phụ thuộc vào label do cluster inventory cung cấp. Policy của project là lớp Argo CD; target principal vẫn phải có quyền Kubernetes phù hợp. Nếu đang dùng project-scoped registration hoặc tính năng bổ sung destination hiệu lực, kiểm tra toàn bộ chính sách thực tế thay vì chỉ một manifest project.

## 8. ApplicationSet triển khai cùng nguồn tới hai cluster

Lưu manifest đã thay placeholder thành `fleet-demo-appset.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: fleet-demo
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - clusters:
        selector:
          matchLabels:
            argocd.argoproj.io/secret-type: cluster
            fleet.example.com/name: fleet-demo-lab
            fleet.example.com/enabled: "true"
          matchExpressions:
            - key: fleet.example.com/id
              operator: In
              values: ["west", "east"]
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'fleet-demo-{{ index .metadata.labels "fleet.example.com/id" }}'
      labels:
        fleet.example.com/application: fleet-demo
        fleet.example.com/cluster-id: '{{ index .metadata.labels "fleet.example.com/id" }}'
        fleet.example.com/rollout-ring: '{{ index .metadata.labels "fleet.example.com/rollout-ring" }}'
    spec:
      project: fleet-demo-lab
      source:
        repoURL: https://github.com/example/fleet-demo-config.git
        targetRevision: "<APP_COMMIT_SHA>"
        path: apps/fleet-demo/base
      destination:
        server: '{{.server}}'
        namespace: fleet-demo
~~~

Các quyết định của lab:

- **Cùng repo/path/SHA:** cùng đầu vào Git cho hai Application.
- **Server từ registration:** dùng endpoint của cluster đã chọn.
- **Namespace cố định:** tránh inventory tự chuyển namespace ngoài phạm vi.
- **Project cố định:** không cho label tùy ý chọn project.
- **Tên theo ID:** mỗi Application có danh tính riêng.
- **Không automated sync:** chọn thứ tự triển khai chủ động.
- **create-update:** giữ Application khi membership bị co lại, nếu policy đó có hiệu lực.
- **preserveResourcesOnDeletion:** chọn hành vi giữ resource theo cơ chế finalizer của ApplicationSet; phải kiểm tra live state.

Label ở `template.metadata` nằm trên **Application**. Nó không tự sao chép vào tất cả resource workload. Workload labels được định nghĩa trong source hoặc công cụ render.

`preserveResourcesOnDeletion` không phải cơ chế bảo vệ không cho xóa Application. Nó liên quan tới resources finalizer và việc giữ resource khi Application bị xóa. Còn `create-update` không dừng cập nhật spec hay tự dừng autosync của Application đã có. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/), [Application deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

### 8.1. Preview trước apply

~~~bash
argocd appset generate fleet-demo-appset.yaml -o yaml
~~~

Kết quả kỳ vọng là đúng hai Application:

~~~text
fleet-demo-west → đúng API west / fleet-demo
fleet-demo-east → đúng API east / fleet-demo
~~~

Kiểm tra toàn bộ source, project, destination và labels. Không chỉ đếm hai tên. Nếu số lượng khác dự kiến, dừng apply và điều tra selector/registration.

Preview vẫn phụ thuộc server Argo CD, quyền gọi API và dữ liệu registration tại thời điểm chạy. Một preview thành công không khóa metadata khỏi bị thay ngay sau đó.

Áp dụng AppProject đã chuẩn bị và ApplicationSet:

~~~bash
kubectl --context="$management_context" apply -f fleet-demo-project.yaml
kubectl --context="$management_context" apply -f fleet-demo-appset.yaml
~~~

### 8.2. Kiểm chứng Application sinh ra

~~~bash
kubectl --context="$management_context" -n argocd get applications \
  -l fleet.example.com/application=fleet-demo \
  -o json |
  jq '.items[] | {
    name: .metadata.name,
    uid: .metadata.uid,
    owners: .metadata.ownerReferences,
    project: .spec.project,
    source: .spec.source,
    destination: .spec.destination,
    sync: .status.sync.status,
    health: .status.health.status
  }'
~~~

So sánh owner UID với UID của đúng ApplicationSet `fleet-demo`. Label tiện cho truy vấn, nhưng không thay thế bằng chứng sở hữu.

Khi chưa sync, Application có thể OutOfSync vì workload chưa tồn tại; đây không đồng nghĩa ApplicationSet không sinh được Application. Kiểm tra riêng:

~~~bash
kubectl --context="$management_context" -n argocd \
  get applicationset fleet-demo -o json |
  jq '.status.conditions // []'
~~~

Một condition thành công ở parent không chứng minh Pod đã Ready ở cả hai cluster.

## 9. Sync canary rồi sync cluster còn lại

Bắt đầu bằng west:

~~~bash
argocd app get fleet-demo-west
argocd app diff fleet-demo-west
argocd app sync fleet-demo-west
argocd app wait fleet-demo-west --sync --health --timeout 180
~~~

`app diff` có thể dùng mã thoát biểu thị có khác biệt; đọc nội dung và stderr, không nhầm mọi mã khác 0 với lỗi credential.

Kiểm tra target độc lập bằng context west đã được xác nhận:

~~~bash
kubectl --context=target-west -n fleet-demo \
  rollout status deployment/fleet-demo --timeout=180s

kubectl --context=target-west -n fleet-demo \
  get deployment,pods,service,configmap
~~~

Có thể kiểm tra HTTP bằng port-forward trong terminal riêng:

~~~bash
kubectl --context=target-west -n fleet-demo \
  port-forward service/fleet-demo 18080:80
~~~

Từ terminal khác, gọi `http://127.0.0.1:18080` và xác nhận nội dung `release one`, sau đó kết thúc port-forward. Với môi trường có monitoring hoặc test dịch vụ, dùng kiểm tra phù hợp thay cho chỉ nhìn Pod Ready.

Khi west đạt yêu cầu:

~~~bash
argocd app get fleet-demo-east
argocd app diff fleet-demo-east
argocd app sync fleet-demo-east
argocd app wait fleet-demo-east --sync --health --timeout 180
~~~

Lặp lại kiểm tra trên `target-east`. Có thể dùng cổng local khác nếu còn port-forward trước đó.

Lưu bằng chứng:

| Cluster | Application | Git SHA thực tế | Sync | Health | Kiểm tra dịch vụ |
|---|---|---|---|---|---|
| west | fleet-demo-west | SHA đã chọn | Synced | Healthy | Nội dung đúng |
| east | fleet-demo-east | Cùng SHA | Synced | Healthy | Nội dung đúng |

Trạng thái nguồn có thể xem bằng:

~~~bash
argocd app get fleet-demo-west -o json
argocd app get fleet-demo-east -o json
~~~

Với Application single-source của lab, đối chiếu `spec.source.targetRevision` và `status.sync.revision` sau sync. Nguồn desired đã đổi không chứng minh runtime đã ở revision đó.

Nếu east thất bại, west không tự rollback chỉ vì cả hai cùng một ApplicationSet. Xác định lỗi chung của release hay lỗi riêng target trước khi quyết định tiếp tục, dừng hoặc phục hồi.

## 10. Phát hành phiên bản mới mà không cập nhật mù cả fleet

### 10.1. Pin một revision mới

Trong source Git, đổi nội dung trang:

~~~yaml
configMapGenerator:
  - name: fleet-demo-page
    literals:
      - 'index.html=<h1>fleet-demo release two</h1>'
~~~

Commit, ghi SHA mới và render lại để xem tên ConfigMap/reference thay đổi. Sau đó cập nhật `template.spec.source.targetRevision` của ApplicationSet sang SHA mới bằng nguồn quản lý manifest của nó.

Nếu ApplicationSet và ứng dụng ở cùng repository, không cố viết một commit tự tham chiếu SHA của chính nó. Có thể publish commit ứng dụng trước, rồi commit cập nhật pin trong cấu hình triển khai, hoặc dùng repository cấu hình riêng.

ApplicationSet có thể cập nhật desired source của cả hai Application. Vì lab chưa có autosync, việc này không tự đồng bộ workload ở cả hai nơi. Kiểm tra cả hai Application vẫn đúng destination rồi phát hành theo thứ tự:

~~~bash
argocd app diff fleet-demo-west
argocd app sync fleet-demo-west --prune
argocd app wait fleet-demo-west --sync --health --timeout 180
~~~

Xem diff trước prune để chỉ xóa resource cũ thuộc ứng dụng, chẳng hạn ConfigMap hash cũ. Kiểm tra HTTP của west hiển thị `release two`; kiểm tra east còn ở phiên bản trước cho đến khi được sync.

Sau canary và khoảng quan sát đã định:

~~~bash
argocd app diff fleet-demo-east
argocd app sync fleet-demo-east --prune
argocd app wait fleet-demo-east --sync --health --timeout 180
~~~

### 10.2. Cùng desired revision không phải cùng thời điểm runtime

Trong một khoảng rollout hợp lệ:

~~~text
Desired:
  west = SHA2
  east = SHA2

Runtime:
  west = SHA2, đã kiểm tra
  east = SHA1, đang chờ quyết định sync
~~~

Dashboard nên thể hiện đây là trạng thái chuyển tiếp có chủ đích. Nếu chỉ dùng một ô “fleet đang ở SHA2” dựa trên template, báo cáo sẽ sai.

Nếu cần mỗi nhóm giữ desired revision khác nhau trong thời gian dài, dùng mô hình promotion tường minh, chẳng hạn generator branches có selector không chồng lấn và `values.revision` riêng. Khi đó “cùng ứng dụng” vẫn có thể có release khác nhau được kiểm soát; phải ghi rõ đây là chủ đích chứ không gọi là tất cả đã đồng nhất.

### 10.3. Không dùng sync waves như bộ điều phối liên cluster

Sync waves sắp thứ tự resource trong một Application. Gắn wave cho resource của west và east không tự tạo một hàng đợi liên cluster trong mô hình hai Application độc lập.

Nếu muốn tự động triển khai theo nhóm cluster:

- Có thể dùng pipeline điều phối các Application và giữ bằng chứng.
- Có thể đánh giá Progressive Syncs/RollingSync của ApplicationSet nếu phiên bản và feature flag phù hợp.
- Cần định nghĩa gate theo health, metric và kiểm thử nghiệp vụ.

Tài liệu Progressive Syncs mô tả cách nhóm Application theo label và điều khiển mức cập nhật. Tính năng cần bật tường minh theo release; RollingSync có tương tác riêng với autosync. Không thêm một đoạn `strategy` vào production rồi mặc định hành vi giống lab manual. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/), [Sync waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

## 11. Cùng ứng dụng nhưng cấu hình khác nhau giữa môi trường

Điểm chung cần giữ có thể là cùng artifact ứng dụng, còn replica, domain, storage hoặc resource request khác theo môi trường.

### 11.1. Kustomize overlays

Ví dụ mở rộng source:

~~~text
apps/fleet-demo/
├── base/
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        └── kustomization.yaml
~~~

Overlay `prod/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
replicas:
  - name: fleet-demo
    count: 3
~~~

Sau khi bổ sung hợp đồng label environment chỉ nhận `dev` hoặc `prod`, có thể chọn path:

~~~yaml
source:
  repoURL: https://github.com/example/fleet-demo-config.git
  targetRevision: "<APP_COMMIT_SHA>"
  path: 'apps/fleet-demo/overlays/{{ index .metadata.labels "fleet.example.com/environment" }}'
~~~

Đồng thời thêm selector allowlist environment và preview toàn bộ tập. Không áp đoạn này lên lab đang dùng `environment=lab` khi chưa có overlay tương ứng.

Đổi environment label có thể đổi render và số replica dù Git SHA không đổi. Vì vậy label phục vụ lựa chọn overlay là đầu vào cấu hình triển khai có quyền lực, cần audit và review.

Đừng giả định destination namespace tự ghi đè mọi `metadata.namespace` đã được source render ra. Kiểm tra manifest để tránh overlay hardcode namespace khác ngoài dự kiến.

### 11.2. Helm values

Với chart trong Git, có thể giữ chart/revision chung và chọn values theo môi trường:

~~~yaml
source:
  repoURL: https://github.com/example/fleet-demo-config.git
  targetRevision: "<APP_COMMIT_SHA>"
  path: charts/fleet-demo
  helm:
    valueFiles:
      - values-common.yaml
      - 'values-{{ index .metadata.labels "fleet.example.com/environment" }}.yaml'
~~~

Các file phải tồn tại theo đúng path và semantics nguồn của cấu hình. Nếu dùng external values repository, quản lý thêm revision nguồn values; “cùng chart version” chưa chứng minh toàn bộ input giống nhau.

Không đưa secret thật vào cluster labels hoặc Helm values công khai để phân biệt môi trường. Cần cơ chế quản lý Secret phù hợp trên từng target.

### 11.3. Dùng values của Cluster generator

Có thể thêm string values vào generator để dùng tại template:

~~~yaml
generators:
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/environment: dev
      values:
        revision: "<DEV_COMMIT_SHA>"
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/environment: prod
      values:
        revision: "<PROD_COMMIT_SHA>"
template:
  spec:
    source:
      targetRevision: '{{.values.revision}}'
~~~

Đây là đoạn minh họa, cần ghép lại đầy đủ các điều kiện fleet, ID và project của cấu hình thực tế. Các selector phải tránh chồng lấn sinh cùng tên Application. Values của generator xuất hiện dưới tiền tố `values.`, không phải trực tiếp `revision`.

Không dùng nhiều generator như một cơ chế fallback ngầm. Nếu cả hai cùng chọn một cluster và công thức tên giống nhau, cần xử lý lỗi trùng hoặc thiết kế tập rời nhau; không mặc định “nhánh sau thắng”.

## 12. Thêm, tạm giữ và loại cluster khỏi fleet

### 12.1. Onboarding một cluster mới

Một quy trình có thể gồm:

1. Đăng ký cluster với credential và scope đã kiểm chứng.
2. Bootstrap namespace, quota, policy và dependency.
3. Gắn ID ổn định, environment và rollout ring.
4. Giữ membership chưa bật trong lúc kiểm tra.
5. Review thay đổi selector/allowlist theo mô hình fleet.
6. Preview danh sách Application và destination.
7. Bật membership theo luồng đã duyệt.
8. Sync canary và thu bằng chứng target mới.

Trong lab, cluster ID `north` chỉ được triển khai khi thêm vào allowlist ngoài việc gắn label. Số Application mong muốn sẽ tăng từ hai lên ba. Kiểm tra tên mới không trùng và không làm thay đổi tên cũ.

ApplicationSet không thay thế bootstrap target. Nếu cluster mới chưa có CRD hoặc namespace cần thiết, sinh được Application vẫn chưa đủ để workload chạy.

### 12.2. Tạm ngừng rollout

Đổi `enabled=false` làm cluster không còn thuộc tập sinh, nhưng không phải cơ chế pause Application đang tồn tại.

Nếu `create-update` có hiệu lực, Application cũ có thể còn lại và tiếp tục dùng spec cũ. Nếu nó có autosync, nó vẫn có thể đối soát workload theo nguồn riêng. Nếu policy cho phép xóa, việc bỏ membership có thể xóa Application.

Muốn tạm giữ một cluster đang có sự cố, chọn cách kiểm soát nguồn/revision, auto-sync, operations hoặc nhóm rollout phù hợp, rồi kiểm chứng live state. Ghi rõ thời hạn và cách đưa cluster trở lại.

### 12.3. Offboarding có kiểm soát

Không xóa cluster Secret đầu tiên. Mất credential hoặc registration trong khi resource đang cần cleanup có thể làm quá trình xóa/finalizer thất bại.

Trình tự cần được thiết kế theo hệ thống:

~~~text
Xác định workload/traffic/data cần chuyển
    → ngừng cấp thay đổi mới và giữ chính sách phù hợp
    → loại cluster khỏi tập sinh bằng thay đổi có review
    → xử lý Application/resource theo quyết định giữ hoặc xóa
    → kiểm chứng cleanup khi còn kết nối và quyền
    → gỡ registration và thu hồi credential
~~~

Với `create-update`, có thể giữ Application để điều tra nhưng phải ghi nhận nó không còn được cập nhật từ tập sinh hiện tại. Với `preserveResourcesOnDeletion: true`, xóa Application có thể để workload lại. Kiểm kê đúng các resource đó trước khi tuyên bố đã offboard.

Xóa Application khi cluster vẫn còn khớp selector có thể khiến controller sinh lại nó. Ngược lại, bỏ selector khi policy cho xóa có thể kích hoạt cleanup ngay. Cần kiểm soát thứ tự và policy hiệu lực.

## 13. Điều tra khi chỉ một số cluster thành công

| Triệu chứng | Kiểm tra |
|---|---|
| Không có Application cho east | Registration, label đúng Secret, selector, local cluster semantics, tên trùng |
| Có hai Application nhưng cùng server | Inventory/registration endpoint và template destination |
| Parent báo lỗi template | Key thiếu, Go Template, công thức tên, giá trị label |
| Application bị project từ chối | Repo, server, namespace và resource whitelist hiệu lực |
| Sync Forbidden ở một cluster | Target principal, RBAC/cloud authorization và admission |
| Deployment không Ready | Image pull, quota, scheduling, probe, policy, runtime |
| Cùng SHA nhưng output khác | Helm/Kustomize version/options, values, cluster API, live mutation |
| East không đổi khi Git có commit mới | Pin SHA chưa được cập nhật, manual sync, desired/runtime khác nhau |
| Bỏ label rồi Application mất | Policy cho phép xóa; kiểm tra finalizer và resource ngay |
| Bỏ label nhưng Application còn và vẫn sync | Policy giữ Application; autosync là vòng riêng |
| Một cluster không quan sát được | Network, credential expiry, discovery/cache quyền |

Theo dõi theo một chuỗi rõ ràng:

~~~text
Cluster có thuộc tập chọn không?
    ↓
Application đúng tên và destination đã được sinh chưa?
    ↓
Source render được và project cho phép chưa?
    ↓
Operation sync có thành công chưa?
    ↓
Workload có Healthy và phục vụ đúng chưa?
~~~

Đừng sửa đồng loạt template cả fleet chỉ vì một target có lỗi quota hoặc registry credential. Cũng đừng coi lỗi ở một cluster luôn là cục bộ: một API deprecated hoặc image không hỗ trợ kiến trúc có thể báo trước lỗi sẽ xảy ra ở các cluster còn lại.

## 14. Drift, rollback và tính đúng đắn của fleet

### Drift

Drift ở west không tự có nghĩa east cũng drift. Mỗi Application so sánh desired với live target của nó. Ghi rõ cluster, Application, resource và field thay đổi.

Nếu đã bật self-heal, thay đổi thủ công có thể bị đưa về Git. Nếu cần hotfix, chọn luồng có kiểm soát và cập nhật nguồn tương ứng; patch một Application được sinh có thể bị ApplicationSet ghi lại spec.

### Rollback

Với GitOps, một hướng phục hồi thường là cập nhật pin hoặc revert source về revision tốt rồi sync các target theo kế hoạch. Không chỉ rollback runtime của một cluster trong khi template vẫn yêu cầu revision lỗi và automation vẫn có thể áp lại.

Trước rollback, xác định:

- Release có thay đổi schema/data không?
- Cluster nào đã nhận revision mới?
- Cluster nào mới đổi desired nhưng chưa sync?
- Tác động có yêu cầu dừng traffic hoặc migration ngược không?
- Automation nào có thể tiếp tục rollout trong lúc phục hồi?

Một cluster rollback thành công không chứng minh dữ liệu liên vùng đã đồng nhất. ApplicationSet quản lý cấu hình triển khai, không cung cấp giao dịch rollback database nhiều cluster.

### Báo cáo đúng trạng thái

Với mỗi target, báo ít nhất:

~~~text
cluster ID / API endpoint dự kiến
Application / owner ApplicationSet
desired Git revision
revision được ghi nhận sau sync
sync status / health / operation mới nhất
kiểm tra dịch vụ
ngoại lệ và hành động còn lại
~~~

Khi có overlay hoặc values riêng, thêm định danh cấu hình đầu vào. Dùng cùng image artifact không đồng nghĩa mọi cấu hình runtime giống nhau.

## 15. Tiêu chí hoàn tất bài thực hành

Lab được xem là đạt khi người học có bằng chứng:

1. Đúng hai registration độc lập được chọn và không có target ngoài dự kiến.
2. Hai Application có tên ổn định, owner đúng, project và destination đúng.
3. Cả hai dùng cùng Git SHA đầu vào đã chọn.
4. West được sync và kiểm tra trước east.
5. Cả hai target chạy ứng dụng và trả nội dung mong muốn.
6. Release mới được promotion có kiểm chứng; desired/runtime không bị báo lẫn.
7. Hành vi bỏ membership và cleanup đã được giải thích theo policy/finalizer.
8. Credential, namespace và quyền target được giữ riêng khỏi source ứng dụng.
9. Không có bản sao Application khác cùng quản lý chồng lấn resource ngoài ý muốn.
10. Mọi resource lab cần dọn được kiểm kê theo cluster trước khi gỡ kết nối.

Để dọn lab, quyết định giữ hay xóa workload trước, thực hiện khi kết nối target còn hoạt động, chờ thao tác hoàn tất rồi mới gỡ AppProject/registration riêng nếu không còn consumer. Không xóa hàng loạt namespace Argo CD hoặc các Secret cluster chỉ vì có cùng tiền tố.

## 16. Câu hỏi tự kiểm tra

1. Vì sao cùng một Git commit chưa bảo đảm hai cluster rollout cùng lúc hoặc cùng thành công?
2. Label trên Node có được Cluster generator dùng như label trên registration Secret không?
3. Vì sao đổi cluster ID có thể tạo ra một thao tác xóa và tạo Application?
4. Điều kiện nào khiến local cluster có thể bị chọn vào một selector tưởng chỉ dành cho remote?
5. Vì sao cần kiểm tra server/namespace chứ không chỉ số Application sinh ra?
6. Tại sao `create-update` không phải cơ chế pause autosync?
7. Khi nào cần Matrix, và tại sao một ứng dụng nhân nhiều cluster chưa nhất thiết cần nó?
8. Sync waves trong một Application khác điều phối rollout giữa cluster như thế nào?
9. Vì sao không nên gỡ credential target trước khi cleanup?
10. Cần báo cáo thêm gì khi cùng artifact nhưng mỗi cluster dùng overlay khác nhau?

## Tài liệu tham khảo

- [Cluster Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/): registration parameters, selectors và local cluster.
- [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/): truy cập metadata và giới hạn template theo field.
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): policy tạo/cập nhật/xóa Application.
- [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/): owner reference, finalizer và giữ resource.
- [Kustomize với Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/): source Kustomize và tùy chọn render.
- [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/): lựa chọn điều phối Application theo nhóm khi đã đánh giá tính năng.
- [Sync phases and waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/): thứ tự resource trong một Application.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout và trạng thái Deployment trên từng cluster.
