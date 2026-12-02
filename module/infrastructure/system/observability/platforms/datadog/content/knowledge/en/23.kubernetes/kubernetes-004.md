# Định danh cluster và ánh xạ namespace, pod, workload thành tags

## 1. Mục tiêu học tập

Hai cluster đều có namespace `default` và Deployment `checkout` là tình huống bình thường. Nếu truy vấn chỉ theo tên Deployment, dữ liệu có thể bị gộp ngoài ý định. Ngược lại, nếu chỉ dùng Pod name cho mọi dashboard, mỗi rollout có thể tạo tập tên mới và làm lịch sử khó theo dõi.

Một mô hình tags tốt cần hai lớp: định danh ổn định để tổng hợp theo workload và định danh cụ thể để tìm đúng instance. Cluster, namespace, workload, Pod và container không thay thế nhau; chúng mô tả các phạm vi khác nhau.

Sau bài này, bạn có thể:

- Đặt cluster name nhất quán và phân biệt nó với kubeconfig context, env hoặc region.
- Mô tả quan hệ namespace, workload owner, Pod và container.
- Phân biệt Kubernetes Service với `service` của ứng dụng trong Datadog.
- Gắn service/env/version tại đúng resource và Pod template.
- Cấu hình label extraction theo resource type cùng version được hỗ trợ.
- Kiểm chứng tags trên từng signal, kiểm soát cardinality và điều tra metadata bị thiếu hoặc mâu thuẫn.

Ví dụ sử dụng Agent/Cluster Agent trên Kubernetes. Schema chart/Operator, khả năng extraction và tập tags còn phụ thuộc phiên bản cùng nguồn dữ liệu thực tế.

## 2. Bản đồ định danh

```mermaid
flowchart TD
    C[Cluster] --> N[Namespace]
    N --> W[Workload như Deployment StatefulSet Job]
    W --> R[Controller trung gian nếu có]
    R --> P[Pod]
    P --> K[Container]
    S[Kubernetes Service] -. chọn endpoints theo cấu hình .-> P
    A[Datadog service logic] -. định danh ứng dụng có chủ đích .-> K
```

Sơ đồ là mô hình quan hệ để suy nghĩ. Namespace là phạm vi tổ chức tên và resources, không phải một owner controller của mọi object trong nó. Một số resources không namespaced. Một Pod có thể do controller khác tạo hoặc không có owner thuộc loại trong ví dụ.

Kubernetes Service là một đối tượng truy cập mạng theo cấu hình. Datadog `service` là tên logic của ứng dụng/dịch vụ được quan sát. Hai tên có thể giống để thuận tiện, nhưng không bắt buộc và không có quan hệ một đối một trong mọi hệ thống.

Đừng suy service logic chỉ bằng cách lấy namespace hoặc tên Service gần nhất. Cần quy ước rõ và bằng chứng telemetry.

## 3. Vai trò của từng lớp

| Lớp | Ví dụ | Mục đích chính |
|---|---|---|
| Cluster | acme-stg-sea-01 | Phân biệt hệ Kubernetes đang quan sát |
| Namespace | commerce | Phạm vi resource và tổ chức workload |
| Workload | Deployment checkout | Tổng hợp qua các replicas và vòng rollout |
| Pod name | checkout-... | Tìm một Pod theo tên tại một thời điểm |
| Pod UID | UID do Kubernetes cấp | Phân biệt lần tồn tại cụ thể của object |
| Container ID | ID runtime | Tìm một container cụ thể trong vòng đời |
| Service logic | checkout-api | Liên kết ứng dụng qua traces/logs/metrics |
| Env/version | staging / checkout-42 | Phân biệt môi trường và artifact |

Một Pod cùng tên có thể được tạo lại với UID mới. Tên có phạm vi theo loại resource và namespace, còn UID phân biệt object theo cơ chế Kubernetes. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

Không dùng Pod name hay container ID làm version phần mềm. Chúng đổi theo vòng đời triển khai và có vai trò khác.

## 4. Cluster name cần có hợp đồng

Một cluster name dùng trong Datadog nên:

- Phân biệt được các cluster cùng xuất dữ liệu trong phạm vi quản lý.
- Ổn định qua rollout ứng dụng và node replacement bình thường.
- Có chủ sở hữu và nguồn cấu hình rõ.
- Phù hợp quy tắc ký tự của bản cài.

Ví dụ `acme-stg-sea-01` có thể phản ánh tổ chức, môi trường và địa điểm theo quy ước nội bộ. Tuy nhiên, env và region vẫn nên được quản lý bằng tags phù hợp; không bắt người dùng parse mọi ý nghĩa từ một chuỗi cluster name.

Tên kubeconfig context là tên client dùng để chọn kết nối. Nó không tự là cluster identity mà Agent đã gửi. Tên cloud cluster, tên hiển thị hoặc giá trị suy ra tự động cũng cần kiểm tra kết quả thực tế.

Nếu hai cluster độc lập đang chạy đồng thời, đừng để chúng vô tình dùng cùng identifier. Nếu tái tạo/migration có chủ đích dùng lại tên, cần quyết định cách giữ lịch sử và tránh chồng lấn trong thời gian cả hai cùng tồn tại.

## 5. Cấu hình cluster name ở nguồn quản lý

Ví dụ fragment Helm:

```yaml
datadog:
  clusterName: acme-stg-sea-01
```

Ví dụ fragment Operator với schema tương ứng:

```yaml
spec:
  global:
    clusterName: acme-stg-sea-01
```

Datadog cũng có cấu hình `DD_CLUSTER_NAME` cho các cách triển khai liên quan. Tài liệu mô tả quy tắc cluster identifier gồm chữ thường, số và dấu gạch ngang, bắt đầu bằng chữ, kết thúc bằng chữ hoặc số, với giới hạn độ dài theo cấu hình được hướng dẫn. Đối chiếu tại [Kubernetes Agent Configuration](https://docs.datadoghq.com/containers/kubernetes/configuration/).

Đây là các fragments thể hiện cùng ý định, không phải ba nguồn cần bật đồng thời. Chọn nguồn quản lý hiện có và xác nhận nó tới các thành phần cần dùng.

Không chỉ đặt cluster name cho một Pod Agent thử nghiệm rồi coi toàn bộ node Agents, Cluster Agent và runners đã nhất quán. Kiểm tra manifest hiệu lực cùng dữ liệu nhận.

## 6. Tự phát hiện cluster name và giá trị khai báo

Một số nền tảng có cơ chế phát hiện tên cluster. Cần biết nó có hoạt động trong môi trường của mình không, nguồn nào được dùng và thứ tự ưu tiên khi có giá trị khai báo.

Không dùng tên suy ra chưa kiểm chứng cho một môi trường nhiều cluster. Một bản cài thiếu quyền hoặc metadata cloud có thể không có kết quả như mong muốn. Datadog có hướng dẫn riêng về [Kubernetes Cluster Name Automatic Detection](https://docs.datadoghq.com/containers/guide/kubernetes-cluster-name-detection/).

Sau khi cài hoặc đổi cấu hình, tìm đúng tag cluster trong dữ liệu mới. Nếu lịch sử đã gửi dưới tên khác, đổi cấu hình hiện tại không tự hợp nhất mọi lịch sử.

Cluster name cũng liên quan các views và khả năng tương quan. Nếu một trang explorer báo thiếu cluster name, cần sửa nguồn cấu hình/phát hiện thay vì chỉ thêm một tag tự đặt có tên gần giống vào vài logs.

## 7. Namespace không phải env hoặc service

Một namespace có thể chứa nhiều ứng dụng: API, workers, cache và các thành phần phụ. Nó cũng có thể đại diện một đội hoặc một ranh giới quản lý, không nhất thiết là môi trường production/staging.

Ví dụ:

```text
Cluster: acme-stg-sea-01
Namespace: commerce
Services: checkout-api, payment-worker
Env: staging
```

Nếu đặt `service=commerce` cho mọi container chỉ vì cùng namespace, bạn có thể làm mất sự phân biệt hai ứng dụng. Nếu namespace tên `prod` nhưng một workload được dùng cho thử nghiệm đặc biệt, cần đọc chính sách thực tế thay vì tự suy nghĩa.

Namespace tags hữu ích cho ownership hoặc cost allocation khi chúng phản ánh đúng toàn bộ namespace. Service/version thường cần được đặt ở workload/container để không ép mọi ứng dụng dùng cùng giá trị.

Không gắn một version namespace để đại diện mọi release trong namespace có nhiều service độc lập.

## 8. Workload identity qua owner relationships

Một Deployment thường quản lý ReplicaSets, rồi ReplicaSet quản lý Pods. StatefulSet, DaemonSet, Job và CronJob có chuỗi owner phù hợp với loại workload của chúng.

Kubernetes thể hiện quan hệ điều khiển qua owner references; chúng khác label selectors dùng để chọn một tập objects. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

Để tổng hợp bền qua rollout, dùng workload identity khi có sẵn thay vì tự cắt chuỗi hash của Pod name. Regex lấy phần trước dấu gạch có thể sai với tên ứng dụng phức tạp hoặc loại controller khác.

Không phải mọi Pod đều có tag Deployment. Một Pod của StatefulSet hoặc Job nên được đọc theo owner của nó, không điền `kube_deployment` giả để mọi dòng có cùng schema.

Khi metadata owner thiếu, kiểm tra quyền đọc, nguồn metadata và vòng đời object trước khi thay bằng một suy đoán từ tên.

## 9. Những tags thường gặp trong Datadog

| Tag hoặc nhóm | Ý nghĩa cần xác nhận |
|---|---|
| `kube_cluster_name` | Cluster identity |
| `kube_namespace` | Namespace của resource namespaced |
| `kube_deployment` | Workload Deployment liên quan nếu có |
| `kube_stateful_set`, `kube_daemon_set`, `kube_job` | Loại owner/workload tương ứng khi có |
| `pod_name` | Tên Pod theo nguồn dữ liệu |
| `container_name`, `container_id` | Container metadata theo nguồn và cardinality |
| `env`, `service`, `version` | Unified service tagging của ứng dụng |

Datadog Kubernetes Explorer mô tả tags tạo từ resource attributes, gồm cluster, namespace và workload relationships. Tập fields trong explorer không nên được coi là tập dimensions luôn có trên mọi metric. [Kubernetes Explorer](https://docs.datadoghq.com/containers/monitoring/kubernetes_explorer/).

Trước khi viết query, mở một metric/log/span/resource mẫu và kiểm tra key thật. Một nguồn OpenTelemetry hoặc integration khác có thể dùng attributes ban đầu khác rồi mới mapping.

Không tự thay `pod_name` bằng `kube_pod_name` chỉ vì tên nào trông giống quy ước hơn. Dùng schema của đúng nguồn.

## 10. Labels, annotations và selectors

Labels là key/value trên Kubernetes objects và thường được dùng để nhóm/chọn resources. Annotations phục vụ metadata khác theo cách công cụ sử dụng; không mặc định mọi annotation đều nên biến thành metric tag.

Labels còn có thể tham gia selectors của Services hoặc controllers. Khi chuẩn hóa tags, đừng sửa tùy ý các labels đang quyết định membership của ứng dụng. Giữ phần dùng cho selection ổn định, thêm metadata quan sát theo key có chủ đích. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Ví dụ cần tách:

```text
app=checkout: có thể đang được selector dùng.
tags.datadoghq.com/service=checkout-api: khai báo service quan sát.
example.com/team=commerce: ownership label theo quy ước lab.
```

Ba key có thể liên quan cùng workload nhưng không vì thế thay thế nhau. Quy tắc extraction cần ghi rõ key nào ánh xạ thành tag nào.

## 11. Unified service tagging tại workload và Pod template

Một Deployment có metadata của chính nó và metadata template cho Pods sẽ tạo. Đặt labels ở parent giúp dữ liệu của parent; đặt ở Pod template giúp Pods mới có labels cần thiết.

Ví dụ rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: commerce
  labels:
    tags.datadoghq.com/env: staging
    tags.datadoghq.com/service: checkout-api
    tags.datadoghq.com/version: checkout-42
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/version: checkout-42
        example.com/team: commerce
    spec:
      containers:
        - name: checkout
          image: registry.example.test/checkout:checkout-42
```

Image là địa chỉ minh họa, cần thay bằng artifact lab của bạn. Đây không phải cấu hình production hoàn chỉnh với resources, probes và các điều kiện vận hành.

Datadog hướng dẫn đặt các labels chuẩn trên workload cùng Pod template để có phạm vi unified tagging mong muốn. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

## 12. Cấu hình ứng dụng phải khớp labels

Labels không tự nạp tracer hoặc bảo đảm SDK trong process đã có đúng service/env/version. Dùng nguồn deploy chung hoặc injection được hỗ trợ để tránh hai bộ giá trị khác nhau.

Với tracer hỗ trợ các biến tương ứng, có thể dùng Downward API lấy labels của Pod. Fragment trong container:

```yaml
env:
  - name: DD_ENV
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['tags.datadoghq.com/env']
  - name: DD_SERVICE
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['tags.datadoghq.com/service']
  - name: DD_VERSION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['tags.datadoghq.com/version']
```

Cần kiểm tra implementation ứng dụng thật sự dùng các biến này. Với OpenTelemetry SDK, dùng resource configuration phù hợp và mapping theo đường gửi; không tự giả định biến `DD_*` luôn được mọi SDK đọc.

Giá trị environment được cấp cho process có vòng đời khác việc sửa label sau đó. Nếu labels/runtime configuration thay đổi, kiểm tra có cần rollout/restart để process nhận giá trị mới theo cơ chế đang dùng.

Đừng sửa riêng tag version ở một phía để làm một biểu đồ trông đúng trong khi artifact thực sự khác.

## 13. Trích custom labels theo resource type

Với Agent/Cluster Agent và chart hỗ trợ schema tương ứng, fragment Helm có thể khai báo:

```yaml
datadog:
  kubernetesResourcesLabelsAsTags:
    pods:
      example.com/team: team
    namespaces:
      example.com/cost-center: cost_center
    deployments.apps:
      example.com/tier: tier
```

Ý nghĩa là chọn loại object nguồn rồi map key label sang tag key. `deployments.apps` dùng dạng resource plural cùng API group; Pods/namespaces thuộc core group dùng tên tương ứng.

Đây là fragment extraction, không tự tạo labels trên các objects. Cần source labels có giá trị đúng và cấu hình được đưa tới các thành phần thu phù hợp. Tài liệu hiện hành hướng dẫn nhóm cấu hình resource labels/annotations để thống nhất các đường tagging liên quan. [Kubernetes Tag Extraction](https://docs.datadoghq.com/containers/kubernetes/tag/).

Nếu bản cài dùng schema cũ, kiểm tra phương án tương thích và kế hoạch chuyển đổi. Không trộn key Helm với key Operator hoặc thêm cả legacy/new mappings mâu thuẫn mà chưa hiểu thứ tự ưu tiên.

## 14. Cascade cần được hiểu theo phạm vi

Không mặc định label của Deployment tự xuất hiện trên logs hoặc usage metrics của Pod con. Với custom label cần dùng ở Pod data, đặt nó trên Pod template và cấu hình extraction đúng resource.

Namespace metadata có cơ chế truyền tags xuống Pods/containers ở những phiên bản và nguồn được hỗ trợ. Việc áp dụng lên `kubernetes_state.*` còn có điều kiện tương thích riêng. Kiểm tra phiên bản và thành phần thực thi state check thay vì suy từ kết quả container metrics.

Ví dụ một label `example.com/tier=backend` chỉ có trên Deployment có thể hữu ích cho dữ liệu resource Deployment. Nó không thay thế `example.com/team=commerce` trên Pod nếu câu hỏi là ownership của log/container cụ thể.

Tốt nhất duy trì ma trận:

```text
Label nguồn ở object nào?
Tag đích ở nguồn telemetry nào?
Có cascade không và dựa vào cơ chế/version nào?
Đã kiểm chứng bằng record nào?
```

Một quy tắc extraction đúng cú pháp vẫn có thể không đạt mục tiêu vì nguồn label đặt ở sai cấp.

## 15. Một Pod có nhiều container

Pod có thể chứa ứng dụng chính, proxy hoặc sidecar khác. Tags cấp Pod áp dụng theo phạm vi Pod có thể không đủ để phân biệt service logic của từng container.

Cần quyết định:

- Cả Pod là một đơn vị quan sát ứng dụng hay có nhiều service logic?
- Container nào tạo traces/logs đang xem?
- Tag service ở cấp Pod có phản ánh đúng các container không?
- Có cần cấu hình tagging theo container được nền tảng hỗ trợ không?

Không gắn version của ứng dụng chính cho sidecar như thể nó chạy cùng artifact nếu điều đó không đúng. Cũng không tạo service mới theo container ID để né việc phân biệt role.

Khi thiếu tags trên một container, kiểm tra đúng tên container trong cấu hình và nguồn metadata. Với một Pod đang rollout, tên logic, container image và identity lần chạy cần được đối chiếu riêng.

## 16. Tag của signal nào?

| Nguồn | Cần kiểm chứng riêng |
|---|---|
| Node/host metrics | Cluster/node tags; không ép mọi metric thuộc một service |
| Container usage | Cluster/namespace/workload cùng service khi cơ chế tagging đáp ứng |
| Kubernetes state metrics | Resource type, labels extraction, cluster và namespace |
| Logs | Tags sau thu/parsing, source container và service identity |
| APM spans | Tracer/resource config, metadata association và version |
| Resource explorer | Object metadata, owner relationships và fields hiển thị |
| Profiles qua đường khác | Định danh process/service/version theo cơ chế profiling |

Một tag xuất hiện ở explorer không bảo đảm có trên metric dimension để group-by. Một trace có service đúng cũng không tự chứng minh state metric của Deployment đã nhận custom label.

Cùng cluster/namespace/service giúp thu hẹp bối cảnh, nhưng log-trace correlation còn cần trace/span identifiers cùng context đúng. Đừng thay các định danh đó bằng Pod name rồi coi mọi log trong Pod là của cùng request.

## 17. Cardinality theo mục tiêu

Cluster, namespace và workload thường phục vụ tổng hợp lâu dài. Pod name, UID và container ID phục vụ lần tồn tại cụ thể, có số giá trị tăng theo rollout, jobs và autoscaling.

Ví dụ mô hình:

```text
4 cluster × 10 namespace × 20 workload = 800 tổ hợp tiềm năng
Nếu thêm 15 replicas mỗi workload: có thể có 12.000 nhóm instance
```

Đây là ví dụ không gian kết hợp, không phải số series thực tế hoặc dự báo chi phí. Quan hệ giữa dimensions và nguồn metrics quyết định kết quả cụ thể.

Không bật mọi tag high cardinality trên mọi check chỉ để một dashboard dễ drill down. Chọn signal và phép đo cần chi tiết đó, giữ đường tổng hợp theo workload.

Không dùng request ID, user ID, commit message dài hoặc timestamp làm label được trích rộng thành metric tags. Version build bất biến có ích, nhưng cần chính sách số giá trị cùng thời gian tồn tại.

Tần suất rollouts cũng ảnh hưởng cardinality lịch sử dù số Pods chạy đồng thời không lớn.

## 18. Nhiều nguồn cấu hình và tags mâu thuẫn

Một workload có thể nhận tags từ global Agent config, cloud/node, namespace, Pod labels, container config và tracer. Giá trị `env` hoặc `service` ở cấp quá rộng có thể gây mâu thuẫn.

Ví dụ:

```text
Agent global: env=production
Pod label: env=staging
Tracer: env=stage
```

Không mặc định một giá trị luôn ghi đè sạch hai giá trị còn lại. Tùy nguồn, có thể có nhiều giá trị hoặc sự khác nhau giữa signals.

Với mỗi tag quan trọng, ghi nguồn chuẩn và chính sách nếu thiếu. Sửa tại nguồn có trách nhiệm rồi kiểm tra dữ liệu mới. Đừng thêm thêm một lớp remap ở mọi pipeline chỉ để che mâu thuẫn chưa hiểu.

Các tags hạ tầng như region hoặc node pool cũng có phạm vi. Không lấy region của một gateway hoặc management component để gán cho mọi workload từ nhiều cluster.

## 19. Kiểm chứng theo một đường đi của object

Một số lệnh đọc minh họa:

```sh
kubectl get namespace commerce --show-labels

kubectl -n commerce get deployment checkout --show-labels

kubectl -n commerce get pods --show-labels

kubectl -n commerce get pod <POD> -o jsonpath='{.metadata.uid}'

kubectl -n commerce get pod <POD> -o jsonpath='{.metadata.ownerReferences}'
```

Đối chiếu nguồn Kubernetes trước, sau đó kiểm tra Agent/Cluster Agent đã nhận metadata và dữ liệu backend có tag đích chưa. Không cần xuất toàn bộ manifests hoặc environment chứa thông tin không liên quan.

Một scope kiểm tra trong giao diện Datadog có thể bắt đầu bằng:

```text
kube_cluster_name:acme-stg-sea-01
kube_namespace:commerce
kube_deployment:checkout
```

Tùy nơi truy vấn, dùng cú pháp metric scope hoặc search phù hợp. Xác nhận tag tồn tại trên đúng metric/log/resource rồi mới dùng group-by; không coi chuỗi filter này là một query hoàn chỉnh dùng được ở mọi sản phẩm.

Ghi cả thời gian dữ liệu được tạo, vì Pod mới và cũ có thể cùng xuất hiện trong cửa sổ rollout.

## 20. Lab có nhiều namespace và version

Dùng cluster lab cùng dữ liệu giả. Chuẩn bị ít nhất:

```text
Cluster acme-stg-sea-01:
    namespace commerce: checkout-api, version checkout-42
    namespace sandbox: checkout-api, version checkout-lab

Một rollout của checkout trong commerce tạo Pods mới.
```

Nếu có môi trường lab thứ hai, dùng namespace/workload cùng tên nhưng cluster name khác để kiểm tra ranh giới cluster.

Các kỳ vọng:

1. Query theo cluster không kéo nhầm cluster khác.
2. Query theo namespace tách commerce và sandbox.
3. Workload identity giữ khả năng tổng hợp khi Pods thay.
4. Version phân biệt artifact cũ/mới trong rollout.
5. Pod UID/container identity chỉ đúng lần chạy.
6. Custom team/cost tags xuất hiện đúng resource và signal đã thiết kế.
7. Sidecar nếu có không bị gán service/version sai ngoài ý định.

Không cần tạo tải cao. Mục tiêu là tính đúng identity và mapping. Khi thử rollout, xác nhận code/artifact thật tương ứng version thay vì chỉ đổi label.

## 21. Hai tình huống dễ đọc sai

### Cùng Deployment name ở hai cluster

Dashboard chỉ lọc `kube_deployment:checkout`, nên gộp hai môi trường khác nhau. Một cluster đang lỗi nhưng average chung che tác động.

Cách sửa là thêm ranh giới cluster và env phù hợp, rồi kiểm tra dữ liệu nguồn có đúng cluster identity. Không đổi tên tất cả Deployments chỉ để bù cho việc thiếu cluster scope.

### Team label có ở Deployment nhưng logs thiếu

Parent Deployment có `example.com/team`, extraction được cấu hình cho Deployment, nhưng Pod template không có label. Explorer của Deployment có tag, logs Pod không có.

Cần đặt label tại Pod template nếu đó là hợp đồng mong muốn và cấu hình extraction cho Pods. Sau rollout hoặc cập nhật phù hợp, kiểm tra Pods cùng logs mới; không suy dữ liệu lịch sử đã tự được gắn lại.

Hai tình huống đều nhắc rằng tags phải có đúng nguồn, đúng cấp và đúng phạm vi query.

## 22. Bảng chẩn đoán và hợp đồng mapping

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Nhiều cluster bị gộp | Cluster name nguồn, bản cài không nhất quán và query scope |
| Cluster name thiếu | Giá trị khai báo/phát hiện, component config và quyền metadata |
| Pod có nhưng không có workload tag | Owner relationships, resource type và metadata visibility |
| Custom tag chỉ có trên parent | Label/extraction ở parent khác Pod template và Pod data |
| Container metric có tag nhưng state metric không | Pipeline/thành phần/version và extraction cho resource state |
| Tag env có nhiều giá trị | Global/namespace/Pod/tracer sources mâu thuẫn |
| Rollout làm dashboard mất dữ liệu | Query gắn Pod name/UID hoặc version quá cụ thể |
| Pod name giữ nhưng dữ liệu lifecycle đổi | UID/container identity và việc tái tạo object |
| Group-by không có tag | Cardinality và schema metric thực tế |
| Labels đúng nhưng APM sai service | Tracer/resource configuration và association riêng |

Mẫu hợp đồng:

```text
Cluster name và nguồn quản lý:
Agent / Cluster Agent / chart hoặc Operator versions:

Mỗi cấp identity:
Cluster / namespace / kind / workload:
Pod name / UID / container identity khi cần:
Service / env / version và artifact:

Mỗi mapping:
Object type và API group:
Label/annotation nguồn:
Tag key đích:
Giá trị và nguồn chịu trách nhiệm:
Parent hay Pod template:
Cascade/version nếu có:
Signal áp dụng:
Cardinality và dữ liệu cần tránh:

Bằng chứng:
Object Kubernetes thực tế:
Metadata bộ thu:
Metric/log/span/explorer nhận được:
Hai namespaces hoặc clusters:
Rollout và Pod replacement:
Giới hạn dữ liệu lịch sử:
```

Mẫu giúp phân biệt “label tồn tại” với “tag đã có trên signal cần dùng”.

## 23. Câu hỏi tự kiểm tra

1. Vì sao cluster name trong kubeconfig context chưa chứng minh tag cluster của Agent đã đúng?
2. Namespace có luôn tương đương env hoặc service không?
3. Tên Pod và UID khác nhau khi object được tạo lại thế nào?
4. Container restart bên trong Pod có buộc mọi lớp identity đều đổi không?
5. Vì sao workload owner tốt hơn việc cắt suffix Pod name bằng regex?
6. Kubernetes Service và Datadog `service` khác nhau ở đâu?
7. Label trên Deployment khác label trong Pod template thế nào?
8. Labels đúng có tự nạp tracer và cấu hình service trong process không?
9. Vì sao extraction cho `deployments.apps` không tự có nghĩa logs Pod nhận custom tag?
10. Namespace tag cascade cần kiểm tra gì với từng signal/version?
11. Một tag có trên resource explorer có luôn là metric dimension không?
12. Khi sửa cluster name hoặc mapping hiện tại, dữ liệu lịch sử có tự thay đổi không?

Hãy dùng cluster, namespace và workload để giữ khả năng tổng hợp, rồi dùng Pod/container identity để đi tới lần chạy cụ thể. Khi mỗi tag có nguồn, phạm vi và bằng chứng rõ, bạn có thể điều tra Kubernetes trong Datadog mà không gộp nhầm môi trường hoặc đánh mất lịch sử qua mỗi rollout.
