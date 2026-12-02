# Phát hiện API lỗi thời và chuyển manifest trước khi phiên bản API bị loại bỏ

Nâng cấp Kubernetes không chỉ là thay phiên bản `kube-apiserver`, kubelet hoặc node pool. Một Deployment có thể đang chạy bình thường, nhưng lần triển khai kế tiếp lại thất bại vì manifest vẫn khai báo một **phiên bản API đã bị loại bỏ**. Một controller, operator hoặc pipeline GitOps vẫn gọi endpoint cũ cũng có thể ngừng reconcile sau khi nâng cấp, dù các Pod hiện tại chưa bị xóa.

Bài thuộc chương **Nâng cấp cụm** của học phần **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong phạm vi vận hành Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling, ta thực hành phát hiện API lỗi thời, sửa manifest theo trạng thái mong muốn, thử nghiệm trên cluster mục tiêu và theo dõi workload an toàn. Trọng tâm là **chuyển đổi trước thời điểm API bị loại bỏ**, có bằng chứng và phương án khôi phục.

Sau bài này, người học có thể:

- Phân biệt API `deprecated`, API không còn được `served` và tài nguyên đang lưu trữ bên trong cluster.
- Kiểm kê API được dùng trong manifest Git/Kustomize/Helm, đối tượng đang chạy, webhook, operator và client gọi API server.
- Xác định chính xác schema thay thế, thực hiện chuyển đổi Ingress, CronJob, PodDisruptionBudget và HorizontalPodAutoscaler.
- Nhận diện trường hợp CRD, conversion webhook hoặc storage version cần một kế hoạch riêng.
- Thiết lập bước kiểm tra CI, thử nghiệm trên cluster phiên bản đích và runbook nâng cấp/rollback dựa trên tín hiệu thực tế.

## 1. Hiểu vòng đời của một phiên bản Kubernetes API

Một tài nguyên Kubernetes được xác định bởi `apiVersion` và `kind`, chẳng hạn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
```

`apiVersion` chỉ **nhóm và phiên bản schema của đối tượng**, không phải phiên bản Kubernetes của cluster. Tài nguyên `apps/v1` có thể tồn tại trên nhiều bản phát hành Kubernetes. Khi một API cũ bị loại bỏ, thường là **endpoint phục vụ phiên bản đó** biến mất; bản thân đối tượng có thể vẫn được truy cập qua phiên bản mới nếu nhóm/tài nguyên còn được hỗ trợ và việc chuyển đổi hợp lệ.

| Khái niệm | Ý nghĩa | Hậu quả vận hành |
| --- | --- | --- |
| `Deprecated` | Phiên bản API được thông báo sẽ ngừng hỗ trợ trong tương lai; có thể vẫn được API server phục vụ ở bản hiện tại | Manifest và client cũ có thể vẫn chạy, nhưng phải lên kế hoạch di trú |
| `Served` | API server đang cung cấp REST endpoint cho phiên bản đó | Manifest/client có thể gửi request tới endpoint này nếu có quyền |
| `Removed`/không còn served | API server phiên bản đích không còn cung cấp endpoint cũ | `kubectl apply`, GitOps hoặc controller gọi API cũ có thể lỗi `no matches for kind`/`the server could not find the requested resource` |
| `Preferred version` | Phiên bản mà API discovery ưu tiên cho một group/resource | `kubectl get` thường hiển thị phiên bản ưu tiên, không cho biết manifest nguồn từng dùng bản nào |
| `Storage version` | Cách tài nguyên được lưu nội bộ ở etcd | Không nhất thiết trùng `apiVersion` mà client dùng; đặc biệt cần quan tâm khi chuyển version của CRD |

```text
Manifest hoặc client gọi API cũ
               |
               v
        Kubernetes API server
          /           \
   Endpoint còn    Endpoint đã
      served        bị loại bỏ
      |                |
      v                v
 Admission,       Request lỗi
 conversion           |
      |                v
      v           GitOps/controller
  Object được      không reconcile
  xử lý/lưu trữ      được
```

**Nguy cơ chính:** `kubectl get deployments` vẫn thành công **không chứng minh** mọi Git manifest và client đều đã ngừng dùng API cũ. Lệnh `get` sẽ sử dụng API server/discovery hiện tại, có thể trả đối tượng theo phiên bản mới. Phải kiểm tra cả **mã nguồn khai báo**, **manifest sau khi render** và **các request thực sự tới API server**.

Không có một mốc loại bỏ chung cho mọi API. Các mốc dưới đây là ví dụ lịch sử hữu ích; khi lập kế hoạch cho cluster cụ thể, phải đối chiếu tài liệu **API deprecation guide của từng phiên bản đích** và tài liệu của bản phân phối Kubernetes đang sử dụng.

| Tài nguyên / API cũ | Phiên bản thay thế | Bản phát hành Kubernetes loại bỏ endpoint cũ | Lưu ý khi chuyển |
| --- | --- | --- | --- |
| `extensions/v1beta1` hoặc `networking.k8s.io/v1beta1` `Ingress` | `networking.k8s.io/v1` | 1.22 | Thay cấu trúc `backend`, khai báo `pathType`, kiểm tra hành vi host/path/controller |
| `batch/v1beta1` `CronJob` | `batch/v1` | 1.25 | Kiểm tra schema, lịch chạy, job template và hành vi khi chạy trễ |
| `policy/v1beta1` `PodDisruptionBudget` | `policy/v1` | 1.25 | Cẩn thận khác biệt ngữ nghĩa khi `selector: {}` |
| `autoscaling/v2beta1`/`autoscaling/v2beta2` `HorizontalPodAutoscaler` | `autoscaling/v2` | 1.26 | Kiểm tra cấu trúc metrics/target, nhất là manifest cũ có custom metrics |
| `apps/v1beta1`, `apps/v1beta2` `Deployment` | `apps/v1` | 1.16 | `spec.selector` cần khai báo rõ và khớp label của Pod template |

Đừng suy rằng mọi API mang hậu tố `v1beta1` sẽ bị loại bỏ cùng lúc. Cũng đừng tự đổi `apiVersion` của một CRD do bên thứ ba cung cấp nếu chưa xác minh CRD/controller hỗ trợ schema đích.

## 2. Lập danh mục API phải di trú trước khi thay đổi cluster

### 2.1. Chốt phiên bản nguồn, đích và lịch nâng cấp

Trước khi sửa manifest, xác định phiên bản API server đang chạy và phiên bản **dự kiến** nâng cấp:

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
```

`kubectl version` hiển thị thông tin client/server nếu quyền và kết nối cho phép; phiên bản node không nhất thiết bằng phiên bản API server trong thời gian nâng cấp. Ghi cả phiên bản các thành phần phụ thuộc: ingress controller, CSI/CNI, metrics adapter, policy engine, GitOps controller, operator và các CLI/SDK có kết nối API server.

Tạo ma trận cho **mỗi minor version sẽ đi qua** trong kế hoạch nâng cấp (không chỉ phiên bản cuối): API nào còn served, API nào chuyển thành deprecated, API nào bị loại bỏ, yêu cầu tương thích controller/CRD ra sao. Khi nâng cấp tuần tự nhiều minor version, cần sửa trước bước đầu tiên không còn phục vụ API cũ.

### 2.2. Khảo sát API mà cluster hiện đang phục vụ

```bash
kubectl api-versions
kubectl api-resources
kubectl get --raw /apis/networking.k8s.io
kubectl get --raw /apis/networking.k8s.io/v1
kubectl explain ingress.spec.rules --api-version=networking.k8s.io/v1
```

- `kubectl api-versions` và API discovery cho biết phiên bản **đang được phục vụ ở cluster hiện tại**. Nếu API cũ có mặt tại đây, điều đó **không** chứng minh nó sẽ có trên bản đích.
- `kubectl api-resources` giúp nhận diện loại tài nguyên và API group, nhưng không thay thế danh mục deprecated API của từng release.
- `kubectl explain --api-version=...` hỗ trợ đọc cấu trúc trường từ schema được cung cấp; một số extension/CRD có thể cần OpenAPI hoặc tài liệu riêng nếu giải thích không đầy đủ.
- Quyền RBAC hoặc cấu hình API discovery có thể hạn chế một số lệnh. Không xem lỗi quyền truy cập là bằng chứng API đã bị xóa.

### 2.3. Tìm nguồn khai báo và kết quả render

Kiểm tra **Git repository là nguồn của trạng thái mong muốn**: YAML thuần, base/overlay Kustomize, Helm chart/templates, manifests do operator sinh, các workflow deploy, Jobs hoặc script `kubectl apply` được chạy theo lịch.

```bash
# Chạy tại repository chứa manifest (ví dụ có rg/ripgrep):
rg -n 'apiVersion:[[:space:]]*(extensions/v1beta1|networking.k8s.io/v1beta1|batch/v1beta1|policy/v1beta1|autoscaling/v2beta[12]|apps/v1beta[12])' .

# Nếu dùng Kustomize, kiểm tra YAML đã biến đổi:
kubectl kustomize ./deploy/overlays/staging

# Nếu dùng Helm, kiểm tra YAML đã render cho phiên bản Kubernetes đích:
helm template orders ./charts/orders --namespace shop --kube-version 1.XX.0
```

`1.XX.0` là placeholder cho phiên bản đích, phải thay trước khi chạy. Với Helm, có thể cần truyền thêm `--values`, `--set` hoặc `--api-versions` tương ứng với môi trường để template chọn đúng nhánh; Helm template có điều kiện như `.Capabilities.APIVersions.Has` và `.Capabilities.KubeVersion` có thể phát ra API **khác nhau** theo đích. Không chỉ grep source template rồi kết luận sạch, vì `apiVersion` có thể được ghép động.

Ngoài manifests sau render, cần xem **release manifests/history** do Helm hoặc GitOps đang quản lý: bản mới có thể đúng nhưng rollback bằng chart/revision cũ vẫn tạo API đã bị loại bỏ. Quy trình CI, catalog Helm charts và cấu hình môi trường dự phòng phải có cùng bản sửa.

### 2.4. Kiểm tra client và controller thực tế vẫn dùng endpoint cũ

Nguồn quan sát mạnh nhất là request tới API server: audit log (khi được bật), dashboard của API server và các metric liên quan đến deprecated API. Với hệ thống cung cấp metric `apiserver_requested_deprecated_apis`, có thể lọc theo `group`, `version`, `resource`, `subresource`, `removed_release` để biết API server **đã thấy** request deprecated.

```promql
apiserver_requested_deprecated_apis{group="networking.k8s.io",version="v1beta1"}
```

Metric này là **tín hiệu phát hiện**, thường có tính ghi nhận rằng request đã từng xuất hiện từ khi tiến trình API server chạy; giá trị còn tồn tại không chứng minh request vẫn đang được gửi liên tục. Để xác định **client nào, lúc nào, từ đâu**, dùng audit log có timestamp, `userAgent`, identity/service account, verb và request URI nếu chính sách audit ghi những trường đó. API server cũng có thể phát warning deprecation cho client; warning cần được đưa vào CI/log và xử lý, nhưng không thay thế kiểm kê runtime.

Nhóm tác nhân dễ bị bỏ quên gồm: operator dùng thư viện Kubernetes cũ, controller tự viết, cron/script ngoài cluster, webhook/policy engine, pipeline CI/CD, backup/restore tool và GitOps controller. Một manifest đã chuyển sang `apps/v1` không giải quyết việc một binary cũ vẫn WATCH `extensions/v1beta1`.

### 2.5. Không nhầm API object trả về với phiên bản object lúc tạo

```bash
kubectl get deployments -A -o yaml
kubectl get ingress -A -o yaml
```

Những lệnh này hữu ích để xem **trạng thái hiện tại**, nhưng `apiVersion` xuất hiện trong kết quả thường phản ánh phiên bản được API server trả về, **không chứng minh** trước đây đối tượng được tạo bằng manifest thuộc version nào, và cũng không chỉ ra mọi script đang gọi endpoint nào. Một inventory đủ mạnh cần kết hợp source Git, render, audit/metrics và kiểm tra client.

## 3. Chuyển Ingress sang `networking.k8s.io/v1`: phải đổi cả schema

Đây là ví dụ thường gặp khi chuẩn bị qua Kubernetes 1.22. Xét Ingress cũ:

```yaml
apiVersion: networking.k8s.io/v1beta1
kind: Ingress
metadata:
  name: storefront
  namespace: shop
spec:
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            backend:
              serviceName: storefront
              servicePort: 80
```

Ở `networking.k8s.io/v1`, cần khai báo `pathType` và chuyển cấu trúc backend từ `serviceName`/`servicePort` sang `service.name`/`service.port`. Manifest mới:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
  namespace: shop
spec:
  ingressClassName: public
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: storefront
                port:
                  number: 80
```

Ví dụ giả định cluster có `IngressClass` tên `public` được ingress controller hỗ trợ và Service `shop/storefront` công bố `port: 80`. Phải xác minh class thực tế trước khi áp dụng; một số controller cũ dùng annotation `kubernetes.io/ingress.class`, còn trường `spec.ingressClassName` có cơ chế chọn class riêng. Không tự chọn tên class chỉ vì manifest có ví dụ đó.

| Thành phần cũ | Thành phần mới | Điều phải xác minh |
| --- | --- | --- |
| `apiVersion: networking.k8s.io/v1beta1` | `networking.k8s.io/v1` | Cluster đích phục vụ v1, controller hiểu Ingress v1 |
| `backend.serviceName: storefront` | `backend.service.name: storefront` | Service tồn tại đúng namespace |
| `backend.servicePort: 80` | `backend.service.port.number: 80` | Đây là **Service port**, không mặc định là container port |
| Đường dẫn không có `pathType` | `pathType: Prefix` hoặc loại thích hợp | Hành vi routing/path sau chuyển đổi |
| Annotation class cũ, nếu có | `spec.ingressClassName` theo khả năng controller | Controller đã nhận rule và áp dụng cấu hình |

**Chú ý ngữ nghĩa đường dẫn:** `Prefix` ở Ingress v1 khớp theo thành phần path, không đồng nghĩa quy tắc regex hoặc prefix string tùy biến của mọi ingress controller cũ. `ImplementationSpecific` giữ việc diễn giải path cho controller; không phải cam kết hành vi cũ giữ nguyên. Với path có rewrite/regex/redirect hoặc annotation vendor-specific, cần kiểm tra trên **chính controller đích** bằng request thực tế, không sửa YAML theo mẫu hàng loạt.

Sau khi áp dụng trên môi trường thử nghiệm tương thích bản đích:

```bash
kubectl -n shop get ingress storefront -o yaml
kubectl -n shop describe ingress storefront
kubectl -n shop get service storefront
curl -v --resolve shop.example.com:80:203.0.113.10 http://shop.example.com/
```

`203.0.113.10` là IP ví dụ dành cho tài liệu; thay bằng IP listener thực tế. Nếu hệ thống dùng HTTPS thì thử TLS/SNI bằng URL HTTPS với `--resolve shop.example.com:443:<IP-thật>` và xác minh chứng chỉ, hostname, path. `kubectl apply` thành công chưa đủ: cần kiểm tra controller reconcile, endpoint Service và phản hồi từ phía người dùng.

## 4. Các chuyển đổi API thường gặp khác

### 4.1. CronJob: `batch/v1beta1` → `batch/v1`

Kubernetes loại bỏ endpoint `batch/v1beta1` của CronJob trong bản 1.25; `batch/v1` đã có trước đó. Với một CronJob đơn giản, nhiều trường giữ nguyên, nhưng vẫn cần đối chiếu schema và kết quả chạy Job:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: cleanup
  namespace: shop
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
            - name: cleanup
              image: registry.example.com/shop-cleanup:v2
              command: ["/app/cleanup"]
```

Image và lệnh ở đây chỉ minh họa. Trước khi di trú, ghi nhận `schedule`, `concurrencyPolicy`, deadline, timezone theo mức hỗ trợ của cluster đích, hành vi khi job chạy chậm, quyền ServiceAccount và tài nguyên giới hạn. Không kích hoạt job dọn dẹp có tác động dữ liệu chỉ để thử schema; kiểm tra qua dry-run và job vô hại ở staging.

### 4.2. PodDisruptionBudget: `policy/v1beta1` → `policy/v1`

Ví dụ PDB mới:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: storefront-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: storefront
```

**Bẫy quan trọng:** ở `policy/v1beta1`, `selector: {}` chọn **không Pod nào**; ở `policy/v1`, selector rỗng `{}` chọn **tất cả Pod trong namespace**. Vì vậy thay mỗi `apiVersion` của PDB với selector rỗng có thể bất ngờ chặn drain/bảo trì của các workload không liên quan. Kiểm tra và khai báo selector đủ rõ; xác minh `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` và số Pod được chọn trong `kubectl describe pdb`.

### 4.3. HorizontalPodAutoscaler: từ beta sang `autoscaling/v2`

HPA ở `autoscaling/v2beta1` hoặc `autoscaling/v2beta2` cần chuyển sang `autoscaling/v2` trước khi endpoint beta bị loại bỏ ở Kubernetes 1.26. Ví dụ dùng CPU utilization:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: storefront-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: storefront
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

Ở một số bản beta cũ, cấu trúc `spec.metrics[].resource`/`target` khác phiên bản v2. Kiểm tra từng field thay vì đổi `apiVersion` máy móc, đặc biệt với object/external/custom metrics. Bên cạnh schema, xác minh Metrics Server/metrics adapter, requests CPU của container, HPA conditions và việc Deployment có thể scale lên trong giới hạn quota/node.

### 4.4. Deployment API cũ và selector bất biến

Nếu chuyển `Deployment` từ `apps/v1beta1`/`apps/v1beta2`/`extensions/v1beta1` sang `apps/v1`, đảm bảo `spec.selector` được khai báo rõ và **khớp** `spec.template.metadata.labels`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: storefront
  template:
    metadata:
      labels:
        app: storefront
    spec:
      containers:
        - name: storefront
          image: registry.example.com/storefront:v4
```

Với Deployment hiện có, selector thường **bất biến** trong `apps/v1`. Nếu manifest chuyển đổi làm thay selector, API server có thể từ chối cập nhật; không vội xóa/recreate Deployment production để giải quyết lỗi schema vì thao tác đó có thể gây gián đoạn hoặc thay owner của Pod. Hãy bảo toàn selector hợp lệ từ trạng thái đang quản lý và thử cập nhật trên môi trường tương thích.

## 5. CRD, API aggregation và operator: di trú cần hơn một dòng `apiVersion`

API của bên thứ ba có vòng đời riêng với API Kubernetes built-in. `CustomResourceDefinition` (CRD) khai báo các version phục vụ và version lưu trữ, có thể dùng conversion webhook khi schema thay đổi. Một API từ aggregated API server đi qua `APIService` còn phụ thuộc service/certificate/backend của API server bổ sung.

```bash
kubectl get crd
kubectl get apiservice
kubectl get crd <crd-name> -o yaml
kubectl get crd <crd-name> -o jsonpath='{.status.storedVersions}{"\n"}'
```

`<crd-name>` là placeholder; không chạy nguyên văn dấu `<`/`>`. Với CRD, cần hiểu ba phần:

| Trường | Nội dung | Cần chú ý |
| --- | --- | --- |
| `spec.versions[].served` | Có cung cấp endpoint phiên bản này cho client? | Không tắt bản cũ trước khi tất cả client/operator đã dùng version mới |
| `spec.versions[].storage` | Phiên bản dùng để lưu các object mới/cập nhật | Một thời điểm chỉ có một storage version chính; thay đổi không tự chuyển toàn bộ object đã lưu |
| `status.storedVersions` | Danh sách version từng được dùng để lưu object và có thể vẫn còn trong storage | Không xóa version cũ khỏi status theo suy đoán khi object chưa thực sự được migrate |

Quy trình CRD thay version thường gồm: xác nhận operator hỗ trợ cả phiên bản cũ/mới; triển khai schema và conversion webhook (nếu cần); cho phép `served` cả hai trong giai đoạn chuyển tiếp; chuyển client/manifest sang version mới; cập nhật storage version và **di trú dữ liệu đã lưu đúng phương pháp của CRD/operator**; sau khi xác minh mọi object và client đã chuyển, mới cân nhắc ngừng served phiên bản cũ và làm sạch `storedVersions` theo quy trình hỗ trợ.

Nếu một conversion webhook không sẵn sàng khi API server cần chuyển version, thao tác LIST/GET/UPDATE đối tượng có thể lỗi ngay cả khi YAML mới hợp lệ. Kiểm tra health, TLS, networking, RBAC và thứ tự nâng cấp của operator/webhook trước khi thay CRD. Nhiều operator quản lý CRD của chúng; sửa CRD thủ công có thể bị operator/Helm/GitOps ghi đè hoặc làm hỏng nâng cấp sau này.

## 6. Di trú manifest và các tác nhân phụ thuộc theo một quy trình

### 6.1. Đặt đầu ra kiểm chứng cho từng API

Một mục trong kế hoạch nên có:

| Cột theo dõi | Ví dụ |
| --- | --- |
| API cũ / phiên bản bị loại bỏ | `networking.k8s.io/v1beta1`, Ingress; endpoint bị loại bỏ ở 1.22 |
| Manifest/charts liên quan | `deploy/base/ingress.yaml`, `charts/storefront/templates/ingress.yaml` |
| Client/controller liên quan | ingress controller, GitOps reconciler, script deploy, SDK trong operator |
| API mới và schema khác biệt | `networking.k8s.io/v1`, `pathType`, `backend.service` |
| Tiêu chí thử nghiệm | Server dry-run pass; rule được controller nhận; TLS/HTTP route hoạt động |
| Người phụ trách, môi trường, rollback | Owner dịch vụ; staging phiên bản đích; release/chart có schema mới |

### 6.2. Render, validate và kiểm thử đúng cluster đích

Luồng an toàn cho từng nhóm manifest:

1. **Chụp baseline:** ghi phiên bản Kubernetes và controller, danh mục resource, số Pod Ready, HPA/PDB, route, metric latency/error, lịch Jobs và sức khỏe storage.
2. **Sửa nguồn khai báo:** cập nhật YAML/Helm/Kustomize tại repository hoặc nơi thực sự được GitOps quản lý; không chỉ chạy `kubectl edit` để tạo trạng thái lệch nguồn.
3. **Render theo cấu hình thật:** kiểm tra tất cả overlay/values/conditional template được phát hành tới môi trường, kể cả rollback revision và Job định kỳ.
4. **Kiểm tra schema:** dùng linter hoặc bộ kiểm tra Kubernetes schema có catalogue phiên bản đích, sau đó `kubectl apply --dry-run=server` trên **cluster thử nghiệm chạy phiên bản đích** và có CRD/admission webhook tương ứng.
5. **Thử hoạt động:** đối với Ingress kiểm tra host/path/TLS; với HPA xem metrics/scale; với CronJob kiểm tra schedule và Job; với PDB xem Pod được chọn và eviction budget; với CRD kiểm tra conversion, reconcile và dữ liệu.
6. **Chuyển đổi có kiểm soát:** canary/nhóm dịch vụ nhỏ trước, theo dõi warning/deprecated API requests, chỉ nâng cấp cluster khi đạt các điều kiện chấp nhận.

Ví dụ kiểm tra với manifest đã render sẵn trong thư mục do quy trình build tạo ra:

```bash
kubectl --context <target-staging-context> apply \
  --dry-run=server -f ./rendered/

kubectl --context <target-staging-context> diff -f ./rendered/
```

Thay `<target-staging-context>` bằng context staging thật trước khi chạy. `--dry-run=server` gọi schema/admission của **server kết nối tới**, không dự đoán đầy đủ hành vi cluster tương lai nếu chạy trên cluster cũ. Nó không lưu đối tượng nhưng vẫn đi qua các bước xác thực/admission được hỗ trợ; có thể bị webhook từ chối nếu webhook không khai báo khả năng dry-run thích hợp. `kubectl diff` chỉ cho biết khác biệt cấu hình và có thể trả exit code khác 0 khi tìm được khác biệt; không thay thế phép thử lưu lượng.

Nếu CRD chưa được cài trên môi trường thử, thử manifest Custom Resource sẽ lỗi `no matches for kind` dù manifest đúng. Phải cài CRD/operator **đúng phiên bản và đúng thứ tự** ở staging rồi mới kiểm tra CR. Không hạ yêu cầu kiểm tra bằng cách tắt validation toàn bộ.

### 6.3. Kiểm tra tương thích binary và RBAC

Trước khi nâng cluster, nâng hoặc thay client/controller không còn hỗ trợ API mới. Trong log có thể thấy `failed to list/watch ...`, `no matches for kind`, lỗi discovery cache, hoặc request REST tới endpoint cũ; một vài lỗi chỉ xuất hiện sau restart vì watch cũ vẫn chạy đến lúc mất kết nối.

RBAC `apiGroups` thường chỉ nhóm như `networking.k8s.io`, không chứa version (`v1`/`v1beta1`), nhưng khi đổi group hoặc kind, controller có thể cần quyền bổ sung theo resource/subresource thực tế. Kiểm tra ServiceAccount, permissions và audit logs; không tự cấp `cluster-admin` chỉ để chữa lỗi API.

## 7. Runbook trước, trong và sau nâng cấp

### Trước cửa sổ thay đổi

- Xác nhận version nguồn/đích và tất cả bước trung gian trong lịch nâng cấp; rà API deprecation guide cho đúng release.
- Dừng dùng API bị loại bỏ trong Git source, Helm/Kustomize render, operator, client SDK và các script có lịch chạy. Kiểm tra warning/audit/metrics trong một khoảng quan sát có đủ hoạt động của Job chạy định kỳ.
- Hoàn tất kiểm thử `server dry-run`/conformance chức năng trên cluster staging cùng phiên bản đích, controller và CRD tương thích.
- Tính headroom cho Pod restart, rollout, node drain, HPA và PDB; xác nhận backups/restore cho tài nguyên có trạng thái và khả năng phục hồi dữ liệu.
- Chuẩn bị rollback **tương thích schema API đích**. Một chart revision cũ chứa API đã bị loại bỏ không phải phương án rollback an toàn sau khi cluster nâng cấp.

### Trong cửa sổ thay đổi

```bash
kubectl get nodes -o wide
kubectl get deployments -A
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get events -A --sort-by=.lastTimestamp
kubectl get --raw /apis/networking.k8s.io
```

Quan sát API server availability, error rate và deprecated API warnings; controller health và reconcile errors; tỷ lệ Pod ready, pending, crashloop; Service/Ingress routes, TLS, HPA, PDB và Job bị bỏ lịch. Khi gặp lỗi API, lấy **request URI/group/version/kind, userAgent và client identity** thay vì chỉ sửa object xuất hiện trong `kubectl get`.

### Sau nâng cấp

Kiểm tra GitOps/Helm sync không còn lỗi version; các controller duy trì trạng thái mong muốn; workload thực sự phục vụ request; lịch CronJob chạy đúng; HPA có metrics; PDB và drain vẫn có ngân sách; CRD/webhook conversion hoạt động. Theo dõi ít nhất một chu kỳ đủ dài cho các công việc định kỳ quan trọng, vì lỗi API cũ có thể chỉ xuất hiện khi một script ít chạy được kích hoạt.

Đừng kết luận sạch API chỉ vì không thấy metric deprecated trên cluster **đã loại bỏ endpoint đó**: request cũ có thể đang thất bại trước khi được ghi nhận dưới metric deprecated. Phải kiểm tra API errors và log của client trong cả giai đoạn sau nâng cấp.

## 8. Chẩn đoán tình huống khi kiểm thử hoặc nâng cấp thất bại

| Triệu chứng | Nghi vấn | Cách xác minh / hướng xử lý |
| --- | --- | --- |
| `no matches for kind "Ingress" in version "networking.k8s.io/v1beta1"` | Endpoint cũ không served | Kiểm tra YAML render, discovery và phiên bản đích; chuyển sang `networking.k8s.io/v1` đúng schema |
| `unknown field "serviceName"` | Mới đổi `apiVersion` nhưng giữ trường backend cũ | Chuyển thành `backend.service.name`/`service.port`, thêm `pathType` |
| Ingress apply thành công nhưng HTTP 404 | Controller/class/path hoặc precedence khác | So class, rule và logs; thử request theo hostname/path, kiểm tra Service endpoint |
| PDB sau chuyển đổi chặn nhiều Pod bất thường | `selector: {}` có ngữ nghĩa khác giữa v1beta1/v1 | Kiểm tra selector và `describe pdb`, thay bằng `matchLabels`/selector rõ ràng |
| `failed to list/watch` trong operator | Binary dùng phiên bản API đã loại bỏ | Xác định `userAgent`/resource từ log, nâng operator/client SDK và quyền nếu cần |
| `Conversion webhook failed` với Custom Resource | Webhook thiếu, lỗi TLS/service hoặc conversion không hỗ trợ | Kiểm tra CRD, endpoints của webhook, certificate và logs; khôi phục webhook trước khi di trú dữ liệu |
| HPA tồn tại nhưng metrics `<unknown>` | Chuyển schema metrics lỗi hoặc metrics adapter không đáp ứng | `describe hpa`, adapter/APIService, requests và metric source |
| Rollback Helm thất bại do API cũ | Chart/revision rollback render manifest không còn served | Dùng bản rollback đã chuyển schema hoặc phương án ứng dụng hợp lệ trên cluster đích |

### Tình huống A: Manifest mới đúng nhưng Helm vẫn tạo Ingress cũ

Source YAML đã chuyển sang `networking.k8s.io/v1`; staging test một file thành công. Tuy nhiên Helm chart có nhánh điều kiện theo `.Capabilities.KubeVersion` và environment khác render `networking.k8s.io/v1beta1`. Khi nâng cấp, GitOps báo không tạo được Ingress. Cách xử lý: tái hiện **đúng giá trị và target version** được Helm render, sửa template điều kiện và xét lại các release/rollback chart. Kiểm thử đủ matrix version đang hỗ trợ trước khi merge.

### Tình huống B: Tài nguyên vẫn tồn tại nhưng operator không cập nhật nữa

Một CRD có `v1alpha1` và `v1beta1`; manifest mới dùng beta, API server trả về CR bình thường, nhưng operator cũ vẫn gọi endpoint alpha đã tắt `served`. Không có Pod mới được reconcile. Cần nâng operator/controller theo trình tự tương thích, giữ version alpha served trong giai đoạn chuyển tiếp khi còn an toàn, xác minh webhook conversion và storage versions rồi mới tắt endpoint. Chỉ thay manifest Custom Resource là chưa đủ.

### Tình huống C: Upgrade xong CronJob không chạy theo lịch

CronJob source đã chuyển `batch/v1`, nhưng một script khởi tạo hoặc tool backup vẫn tạo Job/CronJob theo API cũ. Việc kiểm thử chỉ `kubectl get cronjobs` không phát hiện đường gọi hiếm này. Kiểm tra audit log theo thời điểm lịch chạy, script image/CLI và quyền API, rồi cập nhật tool và chạy một job kiểm thử an toàn ở staging. Giữ việc xác minh qua ít nhất một chu kỳ lịch thật trong kế hoạch release.

## 9. Quy tắc chấp nhận và tự luyện tập

Chỉ coi một nhóm API **sẵn sàng trước nâng cấp** khi có các bằng chứng: manifest nguồn và kết quả render không còn phiên bản sẽ bị loại bỏ ở bản đích; server-side validation trên staging phù hợp đã đạt; client/controller/operator đã được thử với API mới; không còn request deprecated liên quan trong khoảng quan sát có ý nghĩa; mọi chức năng chính của ứng dụng và dữ liệu đã được kiểm chứng; bản rollback cũng dùng API còn served.

### Câu hỏi tự luyện

1. Vì sao `kubectl get ingress -A -o yaml` trả `networking.k8s.io/v1` không đủ kết luận mọi manifest Ingress đã được di trú?
2. Ingress v1beta1 có `backend.serviceName`, `backend.servicePort` và không có `pathType`. Những thay đổi bắt buộc và các kiểm thử routing nào cần làm trước Kubernetes 1.22?
3. Một PDB cũ đặt `selector: {}`. Điều gì có thể xảy ra nếu chỉ đổi từ `policy/v1beta1` sang `policy/v1` và thực hiện `kubectl drain`?
4. Metric deprecated API có giá trị 1 nhiều giờ. Có thể kết luận một controller đang gọi liên tục API cũ không? Cần nguồn thông tin nào để xác định thủ phạm?
5. Với CRD có hai version, vì sao đổi `spec.versions[].storage` không đồng nghĩa tất cả object cũ đã được di trú trong etcd? Khi nào có thể xóa version cũ khỏi `status.storedVersions`?
6. Dry-run server trên cluster 1.21 có chứng minh manifest Ingress sẽ hoạt động trên cluster 1.22 không? Cần kiểm tra thêm ở đâu?
7. Một Helm rollback revision còn chứa `batch/v1beta1` CronJob sau khi cluster lên 1.25. Kế hoạch rollback nên được chuẩn bị thế nào trước nâng cấp?

### Tài liệu tham chiếu để kiểm tra theo phiên bản

- [Kubernetes Deprecated API Migration Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/) — đối chiếu mốc deprecated/removed và thay đổi schema theo release.
- [Kubernetes API Reference](https://kubernetes.io/docs/reference/kubernetes-api/) — trường và kiểu dữ liệu được API server hỗ trợ.
- [CustomResourceDefinition Versioning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/) — served/storage versions, conversion và di trú dữ liệu CRD.
- [Kubernetes Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) — giới hạn tương thích giữa API server, kubelet, `kubectl` và thành phần điều khiển.

**Điểm kết thúc của một kế hoạch di trú thành công:** API mới được dùng nhất quán trong manifests, pipeline và client; staging theo phiên bản đích xác nhận đầy đủ admission, reconcile và hành vi ứng dụng; mọi API sẽ bị loại bỏ đã được xử lý trước khi nâng cluster; và người vận hành có dữ liệu giám sát cùng phương án khôi phục tương thích. Kubernetes vẫn duy trì **trạng thái mong muốn** chỉ khi các controller và công cụ quản lý còn giao tiếp được với API server bằng schema được phục vụ.
