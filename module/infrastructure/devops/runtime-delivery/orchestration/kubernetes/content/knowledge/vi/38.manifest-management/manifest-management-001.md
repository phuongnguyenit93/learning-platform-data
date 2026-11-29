# Tổ chức manifest theo ứng dụng, môi trường và chủ sở hữu

Một cluster Kubernetes có thể chứa hàng trăm Deployment, Service, ConfigMap, Secret, Ingress, NetworkPolicy và custom resource. Nếu mọi manifest nằm chung trong một thư mục hoặc được sao chép thủ công giữa `dev`, `staging` và `prod`, rất khó trả lời ba câu hỏi vận hành cơ bản: **tài nguyên này thuộc ứng dụng nào, đang triển khai ở môi trường nào và ai chịu trách nhiệm khi cần thay đổi hoặc khắc phục sự cố?** Khi cấu hình thiếu tổ chức, một thay đổi tưởng nhỏ ở nhãn Pod, tham số Service hoặc quyền truy cập có thể gây gián đoạn cho nhiều workload.

Bài thuộc chương **Quản lý manifest** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Trong phạm vi điều phối Pod, Deployment, Service, networking, storage, scheduling, RBAC và autoscaling, cách tổ chức manifest phải giúp Kubernetes và con người cùng duy trì **trạng thái mong muốn**: xác định được nguồn cấu hình chuẩn, tạo khác biệt giữa các môi trường có chủ đích, kiểm soát quyền thay đổi và phục hồi an toàn. Bài này trình bày các nguyên tắc, cấu trúc repository và ví dụ Kustomize, đồng thời liên hệ với Helm, GitOps và quy trình review/triển khai.

## 1. Ba chiều tổ chức manifest

Manifest không chỉ là một tệp YAML. Nó là phần khai báo của một **đối tượng được quản lý** trong hệ thống có controller, namespace, cluster và người chịu trách nhiệm. Khi tổ chức repository, cần biểu diễn tối thiểu ba chiều:

| Chiều | Câu hỏi cần trả lời | Ví dụ | Rủi ro nếu không rõ |
| --- | --- | --- | --- |
| **Ứng dụng (application/workload)** | Tập tài nguyên phục vụ năng lực nghiệp vụ nào? | `checkout`: Deployment, Service, ConfigMap, HPA, PDB, NetworkPolicy | Không biết tài nguyên nào phải thay đổi hoặc rollback cùng nhau |
| **Môi trường (environment/target)** | Bộ cấu hình đó chạy ở cluster/namespace và chính sách nào? | `dev`, `staging`, `prod`; region, cluster hoặc node pool khác nhau | Sao chép cấu hình production vào dev hoặc deploy nhầm namespace/cluster |
| **Chủ sở hữu (ownership)** | Nhóm nào sửa, duyệt và trực xử lý sự cố? | Nhóm `team-checkout` sở hữu workload; platform sở hữu namespace/CNI/CSI | Không ai chịu trách nhiệm, quyền quá rộng, thay đổi thiếu review |

Ba chiều này không thay thế nhau. Một team có thể sở hữu nhiều ứng dụng; cùng ứng dụng có thể chạy ở nhiều môi trường; mỗi môi trường có nhiều team. **Không nên coi namespace, folder hoặc một nhãn `owner` đơn lẻ là bằng chứng đầy đủ về tất cả ba chiều.**

### Mô hình từ Git tới cluster

```mermaid
flowchart TD
    A[Ứng dụng và hợp đồng cấu hình] --> B[Manifest base hoặc chart]
    B --> C[Overlay hoặc values theo môi trường]
    D[Team owner và CODEOWNERS] --> E[Review, CI và phê duyệt]
    C --> E
    E --> F[Git commit/revision đã duyệt]
    F --> G[Pipeline hoặc GitOps reconciler]
    G --> H[Cluster và namespace đích]
    H --> I[Deployment, Service, policy và phụ thuộc]
    I --> J[Quan sát trạng thái thực tế]
    J -->|Phản hồi, sửa nguồn chuẩn| A
```

Git hoặc kho cấu hình được quản lý là nơi ghi nhận **ý định triển khai**. Kubernetes API lưu object và trạng thái đang chạy; một GitOps controller hoặc pipeline sẽ áp dụng ý định từ Git lên cluster. Nếu người vận hành chỉnh trực tiếp object bằng `kubectl edit` mà không cập nhật nguồn chuẩn, thay đổi có thể bị GitOps ghi đè hoặc tạo **configuration drift** khó điều tra.

## 2. Ranh giới ứng dụng: gom những gì thay đổi cùng nhau

Một nhóm tài nguyên nên được tổ chức quanh **vòng đời của ứng dụng**: phát hành image, thay đổi cấu hình, kiểm thử, rollback, đo availability và xác định owner. Ví dụ dịch vụ `checkout` có thể gồm:

- Deployment hoặc StatefulSet chạy tiến trình chính, Service và resource routing (Ingress/Gateway/HTTPRoute nếu được sử dụng).
- ConfigMap, tham chiếu Secret, ServiceAccount và RBAC mà ứng dụng thực sự cần.
- HPA, PDB, resource requests/limits, topology spread và probe theo mục tiêu khả dụng.
- NetworkPolicy cho luồng cần thiết; PVC/volume hoặc tham chiếu tới database và hệ thống phụ thuộc.
- Alert, dashboard và cấu hình đo lường nếu quy trình tổ chức coi chúng là thành phần triển khai của ứng dụng.

**Không gom mọi thứ vào cùng một package chỉ vì chúng cùng nằm ở một namespace.** CRD, CNI, CSI, StorageClass, admission webhook dùng chung, ClusterRole dùng chung và chính sách quản trị toàn cụm thường thuộc platform. Ngược lại, một resource như `HTTPRoute` phục vụ riêng `checkout` có thể thuộc team ứng dụng nhưng cần hợp đồng rõ với Gateway do platform quản lý.

Một nguyên tắc hữu ích là *đơn vị triển khai* (*deployment unit*) phải vừa đủ nhỏ để review/rollback độc lập, nhưng đủ trọn vẹn để không có phần cấu hình quan trọng bị bỏ quên. Ví dụ Service và Deployment thay selector cần được kiểm tra trong cùng một thay đổi hoặc trong một chuỗi phát hành đã phối hợp; tách chúng thành hai repository không liên kết có thể gây mất endpoint.

### Ma trận ownership nên được viết rõ

| Tài nguyên hoặc trách nhiệm | Owner chính thường gặp | Cần phối hợp với |
| --- | --- | --- |
| Deployment, Service, ConfigMap ứng dụng | Nhóm ứng dụng | Platform, SRE, QA |
| ServiceAccount và Role/RoleBinding dùng riêng ứng dụng | Nhóm ứng dụng đề xuất; security/platform phê duyệt theo chính sách | Security, chủ sở hữu namespace |
| PDB, HPA, requests, scheduling constraints ứng dụng | Nhóm ứng dụng chịu SLO; platform rà soát capacity | SRE/cluster autoscaling |
| Namespace, ResourceQuota, LimitRange, Pod Security admission | Platform hoặc nhóm quản trị môi trường | Nhóm ứng dụng, security |
| CRD và controller dùng chung, CNI/CSI, CoreDNS | Platform/operator owner | Các nhóm dùng tài nguyên đó |
| Gateway/listener dùng chung và DNS public | Platform/network owner | Nhóm ứng dụng, security |
| Backup dữ liệu và secret store | Chủ sở hữu dữ liệu hoặc security/platform theo thỏa thuận | Nhóm ứng dụng, DR owner |

Không có một ma trận đúng cho mọi tổ chức. Điều quan trọng là mỗi loại tài nguyên có **người quyết định, người phê duyệt và người chịu trách nhiệm khi xảy ra sự cố**. Các quyền này cần được thể hiện qua cơ chế review, IAM/RBAC và runbook, không chỉ qua tên thư mục.

## 3. Chọn cấu trúc repository dựa trên ranh giới thay đổi

Có hai mô hình phổ biến:

| Mô hình | Lợi ích | Hạn chế và lúc nên cân nhắc |
| --- | --- | --- |
| **Monorepo cấu hình nhiều ứng dụng** | Nhìn toàn bộ môi trường, cùng công cụ kiểm tra, review thay đổi xuyên nhiều dịch vụ dễ | Repository lớn, cần CODEOWNERS và pipeline lọc đường dẫn để tránh team can thiệp ngoài phạm vi |
| **Repository ứng dụng + repository môi trường/cluster** | Team tự phát triển ứng dụng; platform kiểm soát revision nào được triển khai vào từng môi trường | Quản lý liên kết giữa application artifact, chart/overlay và repository triển khai phải rõ ràng |

Không có lý do kỹ thuật bắt buộc mọi đội phải dùng một monorepo hoặc mọi ứng dụng phải tách repo. Chọn dựa trên **số nhóm owner, chu kỳ release, yêu cầu compliance và công cụ triển khai**, rồi áp dụng thống nhất.

### Cấu trúc tham khảo dùng Kustomize

```text
k8s/
  apps/
    checkout/
      base/
        deployment.yaml
        service.yaml
        kustomization.yaml
      overlays/
        dev/
          kustomization.yaml
        staging/
          kustomization.yaml
        prod/
          kustomization.yaml
    catalog/
      base/
      overlays/
  platform/
    namespaces/
      dev/
      staging/
      prod/
    shared-controllers/
    cluster-policies/
  clusters/
    dev-cluster/
      apps/
    prod-cluster/
      apps/
.github/
  CODEOWNERS
```

Ý nghĩa của các vùng thư mục:

- `apps/<app>/base`: phần cấu hình dùng chung theo ứng dụng; không chứa hostname, credential hoặc node name riêng môi trường.
- `apps/<app>/overlays/<env>`: **khác biệt có chủ đích** ở replica, image revision, tài nguyên, endpoint hoặc policy cho từng môi trường.
- `platform/`: những resource nền tảng có vòng đời/owner khác với ứng dụng; phải định nghĩa rõ dependency để ứng dụng không apply trước khi namespace/operator sẵn sàng.
- `clusters/<cluster>`: khai báo **cái gì được triển khai vào đúng cluster**, chẳng hạn GitOps Application/Kustomization tham chiếu tới overlay được phép.
- `.github/CODEOWNERS`: ánh xạ đường dẫn sang nhóm có quyền review theo quy trình repository. Tên file này là ví dụ cho hệ thống Git có hỗ trợ CODEOWNERS; các nền tảng khác có cơ chế tương đương.

**Không nhầm đường dẫn với namespace Kubernetes.** `apps/checkout/overlays/prod` không tự làm cho lệnh `kubectl apply` chọn đúng production; cluster/context và namespace trong cấu hình hoặc reconciler mới quyết định đích. Vì vậy, cần xác định đích ngay trong cấu hình triển khai và kiểm tra trước khi apply.

## 4. Thiết kế base: khai báo hợp đồng ổn định của ứng dụng

Ví dụ một dịch vụ HTTP `checkout` có container nghe cổng `8080`, trả readiness tại `/ready`. Các tên image và hostname dưới đây là **dữ liệu minh họa**, không phải hạ tầng tồn tại sẵn.

Tệp `k8s/apps/checkout/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    app.kubernetes.io/component: api
    platform.example.com/owner: team-checkout
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout
        app.kubernetes.io/part-of: commerce
        app.kubernetes.io/component: api
        platform.example.com/owner: team-checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/commerce/checkout:v1.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
```

Tệp `k8s/apps/checkout/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    platform.example.com/owner: team-checkout
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/component: api
  ports:
    - name: http
      port: 80
      targetPort: http
```

Tệp `k8s/apps/checkout/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

`spec.selector.matchLabels` trong Deployment **phải khớp** Pod template. Service selector cũng phải khớp nhãn Pod để có EndpointSlice. Không đưa `environment=dev` vào selector ở base rồi đổi sang `prod` bằng patch tùy tiện: selector của Deployment về cơ bản là **immutable** sau khi tạo, và thay đổi thiếu đồng bộ có thể làm Service mất endpoint. Base ưu tiên các nhãn nhận dạng **ổn định**, còn namespace và khác biệt theo môi trường được khai báo qua overlay.

Khi dùng image tag, nhớ rằng tag có thể bị ghi đè trong registry. Vận hành production nên **pin image theo digest** và quản lý promotion qua commit được review; bài minh họa tag để dễ đọc. Các resource trong ví dụ chưa gồm mọi kiểm soát production như liveness, securityContext, topology spread, PDB và NetworkPolicy; chúng cần được bổ sung theo SLO, bảo mật và nhu cầu cụ thể, không sao chép cấu hình mặc định cho mọi workload.

## 5. Overlays: khai báo khác biệt giữa dev, staging và prod

Kustomize ghép **base** với các điều chỉnh trong overlay mà không cần sao chép toàn bộ Deployment/Service. Ví dụ mỗi môi trường chạy trong namespace khác nhau, do platform tạo và áp RBAC/quota riêng.

Tệp `k8s/apps/checkout/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: checkout-dev
replicas:
  - name: checkout
    count: 1
images:
  - name: registry.example.com/commerce/checkout
    newTag: v1.4.2
```

Tệp `k8s/apps/checkout/overlays/prod/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: checkout-prod
replicas:
  - name: checkout
    count: 4
images:
  - name: registry.example.com/commerce/checkout
    newTag: v1.4.1
```

`staging` có thể dùng overlay tương tự với namespace `checkout-staging`, replica và image revision đã được thử nghiệm. **`namespace:` trong Kustomize không tự tạo Namespace**: manifest Namespace, ResourceQuota, RoleBinding, NetworkPolicy và chính sách Pod Security có thể được platform quản lý/triển khai trước theo dependency rõ ràng. Không chạy cùng một overlay vào nhiều cluster một cách ngầm định nếu chính sách hoặc dữ liệu môi trường khác nhau.

Kiểm tra kết quả build mà chưa thay đổi cluster:

```bash
kubectl kustomize k8s/apps/checkout/overlays/dev
kubectl kustomize k8s/apps/checkout/overlays/prod
```

Đầu ra được render phải chứa `Deployment` và `Service` với namespace tương ứng; Deployment dev có `replicas: 1`, prod có `replicas: 4`, và image được thay theo overlay. Ví dụ hai environment dùng tag khác nhau để mô tả **thứ tự promotion**; khi triển khai thật, ưu tiên đưa **cùng image digest đã kiểm thử** qua dev → staging → prod, không build lại image khác nội dung cho từng môi trường.

### Phân loại khác biệt được phép và không nên có

| Thuộc tính | Cách tổ chức hợp lý | Cảnh báo |
| --- | --- | --- |
| `replicas`, HPA min/max | Overlay theo traffic và SLO | Đừng đặt replica production thấp đến mức PDB không cho drain |
| CPU/memory requests/limits | Overlay khi năng lực node khác nhau | Giữ một baseline có thể kiểm chứng, tránh patch mâu thuẫn |
| Image revision | Pin digest hoặc release ID ở target/overlay | Dùng tag `latest` làm mất khả năng xác định bản chạy và rollback |
| Hostname, Ingress/Gateway routes | Mỗi môi trường có FQDN/LB rõ ràng | Đừng đưa hostname production vào dev/test |
| ConfigMap non-secret | Giá trị chung trong base, phần khác trong overlay | Tránh sửa thủ công dữ liệu đã được render trên cluster |
| Secret reference | Tên Secret/ExternalSecret và quyền truy cập theo môi trường | **Không commit** plaintext credential vào overlay |
| PDB, topology, NetworkPolicy | Tham số theo khả dụng và ranh giới mạng | Staging/prod cần đủ replica và kiểm thử luồng mạng thực |
| StorageClass, PVC, node affinity | Overlay khi hạ tầng khác nhau | Không ghim `volumeHandle`/node name từ một cluster sang cluster khác |

Không phải môi trường nào cũng khác **mọi trường**. Các khác biệt phải có lý do: quy mô, endpoint, isolation, security hoặc cấp phát tài nguyên. Một overlay chứa gần như toàn bộ YAML gốc được copy lại nhiều lần là dấu hiệu mất lợi ích của cơ chế base/patch.

## 6. Đặt chủ sở hữu bằng metadata, CODEOWNERS và quyền thực thi

Cần có **ít nhất ba lớp ownership nhất quán nhưng độc lập**:

1. **Metadata trên object:** giúp tìm/nhóm tài nguyên khi xử lý sự cố và tính chi phí.
2. **Quyền review/merge trong repository:** quy định ai được sửa desired state và ai phê duyệt thay đổi quan trọng.
3. **Quyền triển khai/thao tác trong cluster:** RBAC, service account của pipeline/GitOps, policy admission và giới hạn namespace.

### Nhãn chuẩn và nhãn tổ chức

Kubernetes khuyến nghị bộ nhãn chung `app.kubernetes.io/*`:

| Nhãn | Ý nghĩa điển hình |
| --- | --- |
| `app.kubernetes.io/name` | Tên ứng dụng, ví dụ `checkout` |
| `app.kubernetes.io/instance` | Danh tính một lần cài đặt/release cụ thể khi cần phân biệt nhiều instance |
| `app.kubernetes.io/component` | Thành phần như `api`, `worker`, `database` |
| `app.kubernetes.io/part-of` | Hệ thống lớn hơn, ví dụ `commerce` |
| `app.kubernetes.io/version` | Phiên bản ứng dụng để quan sát; không thay thế digest image |
| `app.kubernetes.io/managed-by` | Công cụ quản lý, ví dụ Helm hoặc GitOps controller tùy cơ chế triển khai |
| `platform.example.com/owner` | **Nhãn tùy chỉnh**, ánh xạ nhóm trực vận hành; chỉ dùng prefix tên miền thuộc quyền quản lý của tổ chức |

Nhãn owner là **thông tin mô tả**, không phải cơ chế cấp quyền. Giá trị của nhãn có thể do người có quyền sửa object thay đổi; không dùng nó làm hàng rào authorization thay RBAC. Cũng không giả định nhãn `app.kubernetes.io/managed-by` chứng minh GitOps đang là owner: cần kiểm tra controller và công cụ thực tế. Nếu muốn lưu đường runbook, pager hoặc ID cost center dài, cân nhắc annotation do tổ chức định nghĩa với quy tắc bảo mật phù hợp; tránh đưa thông tin cá nhân/secret vào label hay annotation.

Ví dụ tìm nhanh những Deployment có owner đã thống nhất:

```bash
kubectl get deployments -A -l platform.example.com/owner=team-checkout
kubectl -n checkout-prod get pods \
  -l app.kubernetes.io/name=checkout -o wide --show-labels
kubectl -n checkout-prod get svc -l app.kubernetes.io/name=checkout
```

Nếu một object không có nhãn owner, đó là tín hiệu cần điều tra **nguồn quản lý**; không được tự xóa object chỉ vì nhãn thiếu. Các hệ thống third-party có nhãn khác; cần ánh xạ chủ sở hữu theo tài liệu của nền tảng.

### CODEOWNERS và review đường dẫn

Ví dụ `.github/CODEOWNERS` minh họa (tên team phải tồn tại và có quyền phù hợp trong nền tảng Git thực):

```text
/k8s/apps/checkout/              @org/team-checkout
/k8s/apps/catalog/               @org/team-catalog
/k8s/platform/                   @org/platform
/k8s/clusters/prod-cluster/      @org/platform @org/sre
```

CODEOWNERS chỉ hiệu quả khi cấu hình **branch protection/required review** được bật và người/nhóm có quyền review. Nó không ngăn ai đó có quyền cluster-admin dùng `kubectl edit` ngoài Git. Với thay đổi cross-team (ví dụ `checkout` đổi route qua Gateway dùng chung), cần review của cả owner ứng dụng lẫn platform/network, kể cả khi file thay đổi nằm dưới thư mục một team.

Nên gắn một entry trong service catalog (hoặc hồ sơ dịch vụ) với `app`, Git path, môi trường, SLO, on-call, dependency, release pipeline và tài liệu rollback. Đây là hợp đồng vận hành giúp sự cố `Service không có endpoint` được chuyển đúng team trong thời gian ngắn.

## 7. Ownership của namespace, cluster-scoped resource và thứ tự phụ thuộc

Namespace là ranh giới đặt tên và phân quyền trong Kubernetes, **không đồng nghĩa cách ly bảo mật tuyệt đối**. Hai namespace cùng cluster vẫn có thể chia sẻ node, control plane và một số đường mạng; NetworkPolicy phụ thuộc CNI và policy thực tế. Khi production yêu cầu isolation mạnh, có thể cần cluster/account riêng bên cạnh namespace, IAM, policy network và quota.

### Tài nguyên thuộc phạm vi namespace và toàn cluster

| Nhóm | Ví dụ | Quy tắc ownership |
| --- | --- | --- |
| Namespaced workload | Deployment, Service, ConfigMap, Secret, RoleBinding, NetworkPolicy, PVC | Team ứng dụng trong namespace được phân quyền, với review bắt buộc tùy mức rủi ro |
| Cluster-scoped foundation | Namespace, Node, StorageClass, ClusterRole/Binding, CRD | Platform/security phải quản lý hoặc đồng duyệt vì ảnh hưởng nhiều namespace |
| Cross-namespace routing | Gateway, HTTPRoute, ReferenceGrant trong Gateway API khi dùng | Chia rõ owner route và owner listener; chỉ cho phép tham chiếu theo policy |
| Shared operator | cert-manager, external-secrets, policy engine và CRD | Platform quản lý vòng đời operator; team ứng dụng quản lý CR riêng theo hợp đồng |

Ví dụ các bước phụ thuộc:

```mermaid
flowchart LR
    A[Platform: namespace, RBAC và policy] --> D[Application: Deployment và Service]
    B[Platform: CRD, operator và webhook] --> E[Application: custom resources]
    C[Platform: CNI, CSI, Gateway] --> D
    D --> F[Ingress hoặc HTTPRoute và Service discovery]
    E --> F
    F --> G[Kiểm tra readiness, endpoint và SLO]
```

Nếu GitOps tạo custom resource trước khi CRD hoặc webhook tồn tại, reconciliation có thể thất bại. Nếu PVC xuất hiện trước khi CSI/StorageClass hoạt động, Pod có thể Pending. Vì vậy tổ chức thư mục cần đi kèm **thứ tự triển khai và health dependency**, không chỉ đặt tên đẹp. Flux Kustomization có cơ chế `dependsOn`; Argo CD có thể tổ chức Applications, sync waves/phases theo khả năng phù hợp. Đừng tùy tiện dựa vào thứ tự alphabet của file YAML làm cơ chế điều phối duy nhất.

### Tránh hai nguồn cùng ghi một object

Khi Helm, Kustomize, GitOps và thao tác tay cùng cố ghi một Deployment, field ownership và quá trình reconcile có thể xung đột. Xác định rõ một **nguồn chuẩn cho mỗi object** và một quy trình chuyển giao ownership. Đối với server-side apply, `managedFields` và field manager giúp xác định bên đang quản lý các trường, nhưng điều đó không thay cho chính sách đội nào có quyền ra quyết định.

## 8. Quản lý ConfigMap, Secret và phụ thuộc ngoài cluster

Một repository manifest tốt **không lưu credential thuần văn bản** để tiện copy giữa môi trường. Manifest có thể tham chiếu tên Secret, nhưng dữ liệu Secret cần đến từ hệ thống quản lý bí mật hoặc công cụ mã hóa được tổ chức phê duyệt. Kubernetes `Secret` base64 **không phải mã hóa**; commit `data:` base64 vào Git công khai vẫn làm lộ nội dung.

Các hướng phổ biến:

- **External Secret integration:** Secret được đồng bộ từ secret manager theo identity riêng mỗi môi trường, có kiểm soát quyền và rotation.
- **Encrypted manifests:** SOPS, Sealed Secrets hoặc cơ chế được phê duyệt; quyền giải mã và khóa phải tách biệt, không commit private key cùng encrypted data.
- **Runtime identity thay vì static credential:** ServiceAccount và workload identity/OIDC để truy cập phụ thuộc, giảm mật khẩu dài hạn trong file.

Ví dụ Deployment tham chiếu một Secret **đã được tạo trong đúng namespace**:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: checkout-db
        key: password
```

Đây là **đoạn con** trong `containers[]`, không phải manifest độc lập. Nếu Secret `checkout-db` chưa tồn tại hoặc không có key `password`, container có thể không khởi động như dự kiến; kiểm tra Pod events thay vì tạo password tạm trong ConfigMap. Secret name có thể giống nhau giữa các namespace, nhưng giá trị, quyền, backend và rotation phải khác theo môi trường.

### ConfigMap không nhất thiết là dữ liệu vô hại

ConfigMap có thể chứa endpoint production hoặc tên bucket thật. Đưa ConfigMap production nguyên trạng sang dev có thể khiến ứng dụng thử tác động hệ thống ngoài ý muốn. Cần kiểm tra FQDN, URL, region, queue topic, bucket, feature flag và webhook callback. Quy tắc tốt: **base giữ cấu trúc hợp đồng cấu hình, overlay/secret integration chọn giá trị đúng environment** và CI có kiểm tra cấm endpoint production ở môi trường thử.

## 9. Kustomize, Helm và GitOps: phân biệt trách nhiệm công cụ

| Công cụ/cơ chế | Vai trò chính | Điều cần tránh |
| --- | --- | --- |
| **Kustomize** | Tổng hợp resources, patches, images, namespace từ base/overlays | Overlay chồng quá nhiều patch hoặc dùng selector không ổn định |
| **Helm** | Đóng gói chart, template cấu hình và phát hành qua values | Copy nhiều chart giống nhau, hard-code Secret trong values, thiếu version pin |
| **Argo CD/Flux** | Theo dõi Git/OCI/Helm và reconcile trạng thái mong muốn trên cluster | Cho nhiều Application/Kustomization cùng sở hữu resource hoặc bật prune thiếu guardrail |
| **CI/CD** | Build image, kiểm tra manifest, đề nghị/promotion phiên bản, ghi nhận kết quả | Lẫn quyền deploy dev/prod, apply bản chưa review, sinh cấu hình không thể tái tạo |

Helm và Kustomize là **hai cách sinh manifest**; GitOps là **cách vận hành reconcile**. Có thể dùng Helm chart với các `values-dev.yaml`/`values-prod.yaml`, hoặc dùng Kustomize overlays, hoặc một kết hợp đã được thiết kế có chủ đích. Không cần bọc nhiều lớp chỉ vì các công cụ đều phổ biến. Điều quan trọng là **đầu ra render có thể kiểm tra, nhất quán và truy ngược được từ Git revision**.

### Helm theo môi trường, nếu tổ chức chọn Helm

Một layout thay thế có thể là:

```text
charts/checkout/
  Chart.yaml
  values.yaml
  templates/
environments/
  dev/checkout-values.yaml
  staging/checkout-values.yaml
  prod/checkout-values.yaml
```

```bash
# Kiểm tra chart và render trước khi phát hành.
helm lint charts/checkout
helm template checkout charts/checkout \
  --namespace checkout-prod \
  -f environments/prod/checkout-values.yaml
```

File values từng môi trường chỉ nên chứa **giá trị không bí mật và tham chiếu tới Secret**, trừ khi dữ liệu đã được mã hóa/quản lý an toàn trong pipeline. Giữ chart version, application image digest và values revision có thể truy ra trong báo cáo phát hành; `helm template` thành công chưa đảm bảo schema/API server đích chấp nhận object hoặc webhook sẵn sàng.

### GitOps và `prune` cần quyền sở hữu rất rõ

GitOps reconciler có thể tự khôi phục drift, nhưng đồng thời có thể **xóa resource đã biến mất khỏi source** nếu tính năng prune/delete được bật. Di chuyển manifest từ thư mục này sang thư mục khác trong một PR có thể bị hiểu là *xóa ở ứng dụng cũ và tạo mới ở ứng dụng mới* nếu identity thay đổi hoặc scope ownership bị tách. Với PVC, Namespace, CRD và tài nguyên có dữ liệu, phải xem kỹ retention/finalizer/prune policy và chiến lược migration.

Không đặt cùng một object `apps/v1 Deployment/checkout` trong cùng namespace dưới cả hai GitOps Applications: hai reconciler có thể liên tục ghi đè replica, image hay annotation của nhau. Quản lý chuyển giao bằng kế hoạch tuần tự, bằng chứng diff và chính sách xóa rõ ràng.

## 10. Kiểm tra manifest từ local đến API server

Tổ chức file hiệu quả khi đội ngũ có thể **xác minh tự động** từ commit trước khi trạng thái cluster thay đổi. Nên có nhiều cổng kiểm tra với mục tiêu khác nhau:

| Cổng | Mục đích | Ví dụ |
| --- | --- | --- |
| YAML parse/schema | Phát hiện cú pháp, sai kiểu field, lỗi indentation | YAML parser, kubeconform với schema đúng phiên bản |
| Render | Đảm bảo Kustomize/Helm sinh đúng tài nguyên, namespace, image và replica | `kubectl kustomize` hoặc `helm template` |
| Policy/ownership | Chặn privileged Pod, `latest` tag, thiếu resource requests, thiếu owner hoặc production endpoint | Admission/policy-as-code, OPA/Conftest hoặc công cụ tương đương |
| API dry-run | Kiểm tra API server đích, schema/admission trong điều kiện phù hợp | `kubectl apply --dry-run=server -k ...` |
| Diff | Thấy những field sẽ thay đổi hoặc đối tượng bị xóa trước khi chấp nhận | `kubectl diff -k ...`, GitOps diff |
| Smoke test | Đo kết quả triển khai: Pod Ready, Service endpoints, request và lỗi | `kubectl rollout status`, EndpointSlice và kiểm thử nghiệp vụ |

Ví dụ chuỗi **chỉ đọc hoặc dry-run** từ máy đã có kubeconfig, khi đã xác định context là cụm dev:

```bash
kubectl config get-contexts
kubectl --context dev-cluster get namespace checkout-dev

# Render manifest từ overlay dev; không gọi API server.
kubectl kustomize k8s/apps/checkout/overlays/dev

# Server-side dry-run: gửi yêu cầu kiểm tra tới API server dev.
kubectl --context dev-cluster apply --dry-run=server \
  -k k8s/apps/checkout/overlays/dev

# Diff giữa manifest đích và trạng thái cluster dev.
kubectl --context dev-cluster diff \
  -k k8s/apps/checkout/overlays/dev
```

**Các lệnh trên là ví dụ**, không tự chạy trên môi trường thực. `kubectl diff` thường trả exit code `1` khi có khác biệt, khác với thất bại kết nối/validation. Server-side dry-run vẫn truy cập API và admission nên cần RBAC; môi trường phải cấu hình webhook phù hợp với dry-run. Dry-run trên **cluster dev hiện tại không chứng minh** object tương thích với phiên bản Kubernetes đích khác. Các custom resource cần CRD/schema và webhook tương ứng trong môi trường kiểm thử.

Khi triển khai bằng GitOps, ưu tiên kiểm tra và merge Pull Request rồi để reconciler đồng bộ. Tránh chạy `kubectl apply -k` thủ công đồng thời trên các resource do reconciler quản lý, trừ quy trình khẩn cấp được chấp thuận và có bước cập nhật Git sau đó.

### Những kiểm tra nên chạy tự động trong CI

1. Bảo đảm mọi overlay render được, không có duplicate object cùng GVK/namespace/name trong một target.
2. Kiểm tra nhãn và annotation bắt buộc, owner mapping có tồn tại, image pin/release provenance hợp lệ.
3. Kiểm tra namespace/cluster destination theo allowlist và hạn chế quyền GitOps service account.
4. So sánh diff nhạy cảm: RBAC, NetworkPolicy, PVC/PV, Service selector, PDB, Ingress/Gateway và CRD/webhook cần review theo nhóm tương ứng.
5. Chặn Secret plaintext, URL production trong non-prod, quyền rộng (`cluster-admin`) ngoài trường hợp được chấp thuận và drift không có nguồn chuẩn.
6. Khi release tới production, xác minh health/rollout/endpoint và có phương án rollback dựa trên bản image/config đã kiểm thử.

## 11. Promotion theo môi trường mà không tạo configuration drift

Một chiến lược tốt không đồng nhất **dev và prod** tuyệt đối: chúng có thể khác replica, quota hoặc domain. Nhưng chúng cần dùng **cùng contract ứng dụng và cùng artifact build** khi một release được promote. Ví dụ:

```mermaid
flowchart LR
    A[Build một image và ghi digest] --> B[PR cập nhật overlay dev]
    B --> C[Test deploy, DNS, Service, readiness]
    C --> D[PR cập nhật overlay staging cùng digest]
    D --> E[Integration và load/security test]
    E --> F[Phê duyệt overlay prod cùng digest]
    F --> G[Canary/rollout và quan sát SLO]
    G --> H[Đóng release, lưu manifest revision]
```

Một đợt release cần ghi nhận tối thiểu Git commit/config revision, image digest, chart version nếu dùng Helm, namespace/cluster đích, người duyệt và kết quả kiểm thử. Khi rollback, quay lại **revision/config cụ thể đã biết tốt**, không đoán rằng thay tag `v1.4.2` thành `latest` sẽ khôi phục được trạng thái trước đó.

Với workload có dữ liệu, rollback image/config không nhất thiết rollback schema database. Migration cần kế hoạch tương thích ngược hoặc rollout hai bước. Với Service/selector và NetworkPolicy, phải đảm bảo các Pod cũ/mới tiếp tục có đường traffic hợp lệ trong giai đoạn chuyển đổi.

## 12. Tình huống thực hành

### Tình huống A — Service không có EndpointSlice sau đổi nhãn

**Bối cảnh:** Team checkout sửa `app.kubernetes.io/component: api` thành `web` trong Pod template overlay dev nhưng Service vẫn chọn `component: api`. Pod mới Ready, Service vẫn tồn tại, nhưng không có endpoint Ready.

**Phân tích:** Selector của Service và nhãn của Pod không khớp. Việc patch riêng một phần manifest đã phá hợp đồng giữa Deployment và Service; Kubernetes không tự suy đoán Pod cần được chọn.

**Xử lý:** Render overlay, so sánh `spec.selector` của Service với `spec.template.metadata.labels` và các Pod hiện tại; sửa nguồn cấu hình theo cùng PR, kiểm tra EndpointSlice và request qua Service. Nếu đổi Deployment selector, lưu ý selector immutable và cần kế hoạch migration, không chỉ `kubectl apply` một patch.

### Tình huống B — Dev kết nối nhầm database production

**Bối cảnh:** Base chứa ConfigMap `DATABASE_HOST=postgres.prod.internal`; dev overlay chỉ đổi replica, image. Khi deploy, Pod dev sẵn sàng và bắt đầu ghi dữ liệu vào production.

**Phân tích:** Environment đã bị trộn vào base. Namespace dev không ngăn một Pod có credential/mạng hợp lệ truy cập database production; tình huống này có nguy cơ gây thay đổi dữ liệu thật.

**Xử lý:** Dừng traffic/side effect theo quy trình sự cố, cô lập egress/IAM, đánh giá tác động và thay ConfigMap/Secret theo môi trường. Kiểm tra CI cấm endpoint production trong non-prod và kiểm thử quyền chỉ ghi vào DB thử. Không dùng việc Pod Ready làm bằng chứng rằng cấu hình đúng.

### Tình huống C — Hai nhóm cùng quản lý một ClusterRole

**Bối cảnh:** Repository của `checkout` và `catalog` đều chứa manifest `ClusterRole/shared-reader`, với rule khác nhau. Hai pipeline GitOps có auto-sync nên resource thường xuyên bị ghi đè.

**Phân tích:** Đây là **xung đột ownership** trên tài nguyên cluster-scoped. Nhãn owner hoặc đường dẫn repo không tạo ranh giới ghi độc quyền tại API server.

**Xử lý:** Chọn owner nền tảng cho ClusterRole dùng chung hoặc tách Role namespaced theo quyền thực tế. Chuyển giao bằng PR và thứ tự sync rõ ràng, xem audit/managedFields, kiểm tra RBAC least privilege. Không dùng quyền `cluster-admin` cho cả hai pipeline để “tránh lỗi”.

### Tình huống D — Promotion production lấy nhầm image chưa kiểm thử

**Bối cảnh:** Dev sử dụng tag `v1.4.2`, staging đã được kiểm thử, nhưng production tự build lại image với cùng tag từ nhánh khác. Bản chạy production có digest khác staging, dù các manifest hiển thị cùng version.

**Phân tích:** Tên tag không chứng minh byte của artifact giống nhau; pipeline đã mất chuỗi bằng chứng *build once, promote many*. Rollback cũng khó vì registry có thể thay tag.

**Xử lý:** Ghi và pin image digest bất biến, đưa cùng digest qua các overlay bằng PR được duyệt, xác minh digest thực trên Pod sau rollout, lưu provenance và release record. Tách thay đổi quy mô môi trường khỏi thay đổi binary khi có thể.

### Tình huống E — GitOps xóa PVC khi dời ứng dụng sang repo mới

**Bối cảnh:** Team chuyển StatefulSet và PVC manifest từ một Application GitOps cũ sang Application mới. Prune vẫn bật ở nơi cũ; resource biến mất khỏi source nên công cụ chuẩn bị xóa object, có thể ảnh hưởng dữ liệu tùy reclaim policy.

**Phân tích:** Thay đổi folder hoặc owner không chỉ là rename trên Git nếu các reconciler coi đó là thay đổi tập object được quản lý. Xóa PVC/PV có thể tạo tác động khó phục hồi hơn xóa một Deployment stateless.

**Xử lý:** Dừng kế hoạch chuyển giao, kiểm tra chính sách prune/delete và PV reclaim, backup dữ liệu, xác định bước giao quyền ownership rõ ràng rồi mới thực hiện. Kiểm tra diff của cả Application cũ và mới; không xóa finalizer hoặc ép DELETE PVC để hoàn thành migration nhanh.

## 13. Checklist áp dụng trong dự án

| Hạng mục | Tiêu chí đạt trước khi merge hoặc deploy |
| --- | --- |
| Nhận diện | Mỗi workload có app name, component, owner, namespace và môi trường đích rõ |
| Source of truth | Mỗi object có một nguồn cấu hình được quản lý và một luồng deploy/reconcile chính |
| Repository | Base dùng chung, khác biệt environment đặt đúng overlay/values; tài nguyên platform được tách theo owner |
| Ownership | CODEOWNERS/required review, service catalog, runbook/on-call và người duyệt thay đổi nhạy cảm được định nghĩa |
| IAM/RBAC | Quyền pipeline, team, ServiceAccount theo nguyên tắc tối thiểu; không dùng label owner làm authorization |
| Namespace/cluster | Môi trường không dùng nhầm context, hostname, namespace; ranh giới production phù hợp mức rủi ro |
| Config/Secret | Không có plaintext secret trong Git; URL, credential và secret backend đúng môi trường |
| Render và schema | Kustomize/Helm render được, schema/CRD/admission tương thích với target, không có duplicate resource |
| Diff | Đánh giá selector, PDB, routing, NetworkPolicy, quota, RBAC, PVC/CRD và những thay đổi có thể prune |
| Rollout | Số Pod Ready, EndpointSlice, request thực tế và SLO đạt; image digest/revision truy ngược được |
| Recovery | Rollback/config revision, backup dữ liệu, retention/finalizer và kế hoạch chuyển ownership được diễn tập |

### Sai lầm thường gặp

- **Tách ứng dụng chỉ bằng namespace:** các resource platform hoặc shared controller có scope toàn cluster và owner khác.
- **Copy toàn bộ YAML từ dev sang prod:** dễ mang sai credential, endpoint, replica, storage hoặc security policy.
- **Đưa nhãn môi trường vào selector bất biến mà không có kế hoạch:** có thể gây Deployment immutable-field error hoặc Service mất endpoint.
- **Cho rằng CODEOWNERS là RBAC:** review trên Git không tự cấp/giới hạn quyền thao tác trong Kubernetes.
- **Đưa Secret base64 vào Git:** base64 có thể giải mã trực tiếp, không phải bảo vệ bí mật.
- **Để Helm, GitOps và kubectl sửa cùng một object:** dẫn tới drift, field conflict và sự cố khó truy vết.
- **Bật prune mà chưa phân loại dữ liệu:** di chuyển file có thể kéo theo xóa PVC/Namespace hoặc tài nguyên dùng chung.
- **Chỉ kiểm tra YAML parse:** vẫn có thể sai namespace, API removed, webhook, selector, image hoặc quyền runtime.
- **Dùng image tag mutable để promotion:** staging và prod có thể chạy mã khác nhau dù ghi cùng tên tag.

### Câu hỏi tự kiểm tra

1. Vì sao phải phân biệt **ứng dụng**, **môi trường** và **owner** khi quản lý manifest? Namespace đã thể hiện đủ cả ba chiều chưa?
2. Tài nguyên nào của `checkout` nên đặt trong `apps/checkout/base`, tài nguyên nào nên ở `platform`?
3. Mục đích của Kustomize `base` và `overlays` là gì? Vì sao không nên copy Deployment YAML đầy đủ vào mỗi môi trường?
4. Nếu Service selector không khớp Pod template, bạn sẽ nhìn resource và trường nào để tìm nguyên nhân?
5. `platform.example.com/owner` và `CODEOWNERS` giải quyết hai vấn đề nào khác nhau? Chúng có thay RBAC được không?
6. Vì sao `kubectl kustomize` thành công chưa đủ để đảm bảo deploy được trên Kubernetes API server đích?
7. Khi chuyển một StatefulSet/PVC từ GitOps Application này sang Application khác, phải kiểm tra chính sách prune/retention gì?
8. Thế nào là *build once, promote many* và tại sao image digest đáng tin cậy hơn tag mutable?
9. Vì sao không được coi namespace dev là hàng rào tuyệt đối ngăn ứng dụng gọi tới database production?
10. Nếu một operator cần CRD trước khi tạo custom resource, repository và luồng sync nên biểu diễn dependency đó như thế nào?

### Tài liệu tham khảo chính thức

- [Kubernetes — Configuration Best Practices](https://kubernetes.io/docs/concepts/configuration/overview/): nguyên tắc cấu hình resource, metadata và quản lý manifest.
- [Kubernetes — Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/): `app.kubernetes.io/*` và cách nhận diện workload.
- [Kubernetes — Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): `resources`, `namespace`, `images`, `replicas`, patches và render.
- [Kubernetes — Declarative Management of Objects](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/): mô hình desired state, apply và kiểm soát thay đổi.
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/): quản lý field ownership và xung đột khi apply.
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): phạm vi namespace và tài nguyên toàn cluster.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): bảo mật Secret và giới hạn của base64.
- [Argo CD — Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/): quản lý Applications/Projects và desired state theo GitOps.
- [Flux — Kustomization](https://fluxcd.io/flux/components/kustomize/kustomizations/): reconciliation và phụ thuộc giữa các Kustomization.
