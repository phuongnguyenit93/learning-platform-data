# Chuẩn bị namespace, CRD và custom resource theo phụ thuộc

Một custom resource có thể chỉ vài dòng YAML nhưng cần nhiều điều kiện nền tảng trước khi hoạt động: namespace phù hợp, API đã được đăng ký, phiên bản/schema đúng, controller có quyền và những webhook liên quan sẵn sàng. Sắp thứ tự chỉ có ý nghĩa khi phân biệt rõ những dependency đó.

Bài học thuộc chương **Hooks và waves** của module **DEVOPS_ARGO_CD**. Bạn sẽ chuẩn bị Namespace, CustomResourceDefinition và custom resource trong kế hoạch GitOps, hiểu giới hạn của dry-run và xây bằng chứng cho từng mốc trước khi triển khai tài nguyên phụ thuộc.

## 1. Phân biệt định nghĩa API với object và controller

| Thành phần | Vai trò | Phạm vi cần nhớ |
|---|---|---|
| Namespace | Nơi chứa resource có phạm vi namespace | Bản thân Namespace là resource cấp cluster |
| CustomResourceDefinition, viết tắt CRD | Đăng ký loại API cùng schema/versions | Resource cấp cluster |
| Custom resource, viết tắt CR | Một object thuộc loại API đó | Namespaced hoặc cluster-scoped theo CRD |
| Controller/operator | Đối soát CR thành hành vi thực tế | Có phạm vi theo dõi/quyền riêng |

Ví dụ một CRD định nghĩa loại DeliveryCheck. Một object DeliveryCheck có thể được lưu trong API sau khi CRD sẵn sàng, nhưng chưa tự chạy kiểm tra nếu chưa có controller triển khai chức năng đó.

Kubernetes phân biệt custom resource với custom controller: API mở rộng lưu và cung cấp dữ liệu; controller bổ sung vòng điều khiển để thực hiện trạng thái mong muốn. [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/).

### Ba mốc cần đọc riêng

```text
API có thể nhận object
Controller có thể xử lý object
Kết quả nghiệp vụ của object đã đạt mục tiêu
```

Không dùng một lần `kubectl get` thành công để chứng minh cả ba mốc.

## 2. Vẽ dependency theo điều kiện thật

Một sơ đồ khái niệm:

```mermaid
flowchart TD
    A[Namespace cần thiết] --> C[Controller và cấu hình nền]
    B[CRD và phiên bản API] --> D[Custom resource được chấp nhận]
    C --> E[Controller xử lý custom resource]
    D --> E
    F[Webhook và certificate phù hợp] --> D
    E --> G[Status hoặc tiêu chí Ready]
    G --> H[Workload phụ thuộc]
```

Không phải hệ thống nào cũng có webhook. Nếu có, nhánh này cần được kiểm tra theo thiết kế admission/conversion thực tế.

Bảng dependency mẫu:

| Resource hoặc bước | Cần gì trước? | Cần bằng chứng nào? |
|---|---|---|
| CR namespaced | Namespace và API tương ứng | Namespace đúng, API được phục vụ |
| Controller Deployment | Namespace, RBAC, cấu hình, API cần dùng | Rollout và trạng thái controller |
| CR có admission webhook | Webhook endpoint/certificate và rule phù hợp | API request được chấp nhận đúng chính sách |
| Workload dùng kết quả CR | CR đã được xử lý tới trạng thái yêu cầu | Conditions/health có ý nghĩa |

Bắt đầu từ bảng này trước khi gán một chuỗi wave. Nếu điều kiện chưa được xác định, wave chỉ biểu đạt thứ tự gửi yêu cầu.

## 3. Namespace của CR khác namespace của Application

Ví dụ:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: dependency-lab
  namespace: argocd
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-crd-lab
```

Object Application nằm ở `argocd`. CR namespaced của bài thực hành nằm ở `gitops-crd-lab`. CRD đăng ký API nằm ở phạm vi cluster và không có namespace.

Khi CRD có `spec.scope: Namespaced`, mỗi CR cần namespace thích hợp. Với scope Cluster, không đặt namespace trên CR như một cách giới hạn nó; phạm vi được quyết định bởi định nghĩa API.

Namespace không chứa CRD dù operator được cài trong namespace đó. Đây là điểm quan trọng khi quyết định ai quản lý API dùng chung. [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

### Chọn nguồn cấp Namespace rõ ràng

Có thể để platform cấp trước, khai báo Namespace trong nguồn Application hoặc dùng CreateNamespace cho destination phù hợp. Chọn một mô hình quản lý metadata/lifecycle rõ ràng; tránh hai nguồn cùng tranh giá trị trên namespace dùng chung.

Nếu dùng manifest Namespace, đặt thứ tự trước resource namespaced để người review nhìn thấy dependency. Nếu namespace được cấp ngoài, giữ bằng chứng provisioning đã hoàn tất trước rollout phụ thuộc.

## 4. Lập kế hoạch wave theo từng mốc

Một bố trí minh họa cho một Application có cùng quyền sở hữu:

| Wave | Nhóm tài nguyên | Điều phải kiểm tra |
|---|---|---|
| -30 | Namespace được quản lý trong kế hoạch | Tên, metadata, quyền và trạng thái |
| -20 | CRD | API/schema/version được thiết lập |
| -10 | Controller, RBAC và thành phần nền | Controller/webhook thực sự sẵn sàng |
| 0 | Custom resources | API chấp nhận và controller xử lý |
| 10 | Workload phụ thuộc kết quả CR | Health của dependency phản ánh đúng tiêu chí |

Đây là sơ đồ thiết kế tham khảo, không phải số wave bắt buộc. Một số operator có quy trình bootstrap riêng, cần làm theo gói cài đặt và hợp đồng của nó thay vì áp sơ đồ một cách máy móc.

Wave nhỏ được xét trước trong cùng phase; phase vẫn đứng trước wave. Không dùng CR PreSync với CRD thông thường Sync rồi cho rằng số âm đã giải quyết mọi dependency. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### Engine có xử lý dependency nhưng kế hoạch vẫn phải đọc được

Sync engine có logic sắp xếp và điều chỉnh task cho quan hệ Namespace/resource cùng CRD/CR. Điều này hỗ trợ triển khai, nhưng không diễn đạt thay dependency webhook, quyền, phạm vi watch hoặc readiness nghiệp vụ. [Dependency adjustment trong sync tasks](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_tasks.go).

Không cố tình khai báo thứ tự trái dependency để dựa vào một chi tiết implementation. Dùng nguồn dễ review và kiểm chứng đúng phiên bản thực tế.

## 5. CRD được tạo chưa đủ: kiểm tra Established và discovery

Sau khi CRD được áp dụng, API server cần hoàn tất đăng ký loại API. `Established` cùng việc xuất hiện trong discovery là những bằng chứng cần đọc.

Kubernetes mô tả độ trễ giữa tạo CRD và việc endpoint được phục vụ. Discovery giúp xác minh loại API đã có thể được dùng. [CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/).

Lệnh đọc minh họa:

```bash
kubectl get crd deliverychecks.learning.example.com -o yaml
kubectl wait --for=condition=Established crd/deliverychecks.learning.example.com --timeout=60s
kubectl api-resources --api-group=learning.example.com
```

`kubectl wait` chờ điều kiện với thời gian giới hạn. Nếu hết timeout, đọc conditions và lỗi thực tế trước khi triển khai tiếp. [kubectl wait](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_wait/).

### So khớp danh tính API đầy đủ

```text
CRD group:    learning.example.com
Version:      v1alpha1 được served
Kind:         DeliveryCheck
Plural:       deliverychecks
Scope:        Namespaced
```

CR phải sử dụng `apiVersion` và `kind` phù hợp. Có CRD trong cluster nhưng không phục vụ đúng version mà CR yêu cầu vẫn có thể gây lỗi mapping/API.

Khi điều tra, phân biệt lỗi chưa có loại API với object tên cụ thể chưa tồn tại.

## 6. Controller Ready là một gate khác

CRD Established không chứng minh operator đang chạy, có quyền hoặc đang theo dõi namespace chứa CR.

Những câu hỏi về controller:

| Câu hỏi | Dữ liệu quan sát |
|---|---|
| Pod/controller đã chạy chưa? | Deployment, Pod, events và log |
| Có quyền đọc/ghi loại CR không? | RBAC và lỗi Forbidden |
| Có watch đúng namespace không? | Cấu hình scope/watch của operator |
| Có hỗ trợ API version/spec này không? | Phiên bản operator và hợp đồng API |
| Có ghi conditions/status đúng không? | CR status và log reconcile |
| Có dependency ngoài cluster không? | Kết nối, credential, trạng thái hệ thống liên quan |

Một operator Pod Ready mới cho biết điều kiện Pod mà operator khai báo. Nếu chức năng cần một tiến trình phụ hoặc webhook, tiếp tục kiểm tra mốc tương ứng.

### Health của CR phải có ý nghĩa

Muốn wave workload sau chờ CR sẵn sàng, cần health assessment của CR phản ánh đúng trạng thái controller, gồm tính cập nhật của điều kiện khi phù hợp.

Không tạo health check luôn Healthy để operation hết chờ. Thay vào đó, xác định condition nào thể hiện trạng thái mong muốn và cách nhận diện lỗi. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Nếu chưa có controller/status/health, hãy giới hạn kết luận ở việc API đã chấp nhận object. Không gọi đó là dependency nghiệp vụ hoàn tất.

## 7. Webhook có thể tạo một chuỗi bootstrap riêng

Một số API dùng admission hoặc conversion webhook. Khi đó CRD có thể tham chiếu một Service/certificate do thành phần khác cung cấp.

Những vấn đề có thể thấy:

- Webhook Service chưa có endpoint sẵn sàng.
- Certificate hoặc CA bundle chưa phù hợp.
- Conversion cần gọi thành phần chưa được triển khai.
- Quy tắc admission đã có hiệu lực trước khi backend sẵn sàng.
- Operator chỉ Ready sau khi tạo resource mà chính webhook đang chặn.

Wave có thể hỗ trợ thứ tự nhưng không tự tạo certificate đúng hoặc giải quyết vòng chờ. Cần đọc thiết kế bootstrap/upgrade của operator và chia mốc phù hợp.

### Không đổi cơ chế admission chỉ để làm sync xanh

Nếu lỗi nằm ở webhook, thu message API, Service/EndpointSlice, log và certificate liên quan theo quyền. Chọn cách sửa dựa trên nguyên nhân, không mặc định bỏ validation hoặc nới chính sách là giải pháp của thứ tự triển khai.

Với bước PreSync cần dùng CR, cách đơn giản để lý luận thường là dependency API/controller đã được cấp và xác minh ở lớp nền tảng trước đó.

## 8. Dry-run khi loại CR chưa tồn tại

Trước apply thật, Argo CD thực hiện những bước kiểm tra. Nếu loại CR chưa có trong cluster, công cụ có thể chưa tìm được API tương ứng.

Có hai tình huống cần phân biệt:

| Tình huống | Cách đọc |
|---|---|
| CRD tương ứng nằm trong cùng sync | Argo CD có hỗ trợ nhận diện dependency và bỏ dry-run phù hợp cho loại chưa có |
| CRD được tạo từ bên ngoài hoặc do controller khác | Phải làm rõ nguồn cấp API và điều kiện nó sẵn sàng |

Với trường hợp có lý do cụ thể, có tùy chọn:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true
```

Nó có thể khai báo cho resource hoặc ở cấp Application. Tài liệu nêu dry-run vẫn diễn ra khi CRD đã có. [Skip Dry Run for new custom resources types](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#skip-dry-run-for-new-custom-resources-types).

### Bỏ dry-run không tạo API

Tùy chọn không cài CRD, không khởi động operator và không bảo đảm request apply thật sẽ thành công. Nếu API vẫn chưa được phục vụ lúc cần ghi CR, lỗi dependency còn nguyên.

Không thêm tùy chọn toàn Application như bước đầu tiên cho mọi lỗi custom resource. Đọc nguyên nhân và dùng phạm vi nhỏ khi thực sự cần.

Trong implementation sync, có những bước riêng cho discovery, xử lý CRD và chờ nó được thiết lập. Đó vẫn không thay gate domain readiness của controller. [Sync context](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

## 9. Chia Application theo quyền sở hữu, không theo số wave tùy ý

Một hệ thống có thể tách:

```text
Application nền tảng: CRDs, operator và thành phần dùng chung
Application nghiệp vụ: CRs cùng workload của một môi trường
```

Mô hình này giúp quản lý quyền và lifecycle riêng, nhưng hai Application độc lập không tự chờ nhau chỉ vì app nền tảng dùng wave -10 và app nghiệp vụ dùng wave 0.

Cần một cơ chế cung cấp dependency đã xác định: quy trình provisioning, lớp điều phối có health thích hợp hoặc một mốc kiểm chứng trước khi cho phép triển khai phần phụ thuộc.

### CRD dùng chung cần một chủ sở hữu

Đừng để mỗi ứng dụng nghiệp vụ mang một bản CRD khác phiên bản cho cùng API. Hai bên có thể tranh schema/versions của một resource cấp cluster dù CR của họ nằm ở namespace khác.

Bảng trách nhiệm gợi ý:

| Thành phần | Nguồn sở hữu dự kiến | Phạm vi review |
|---|---|---|
| CRD | Đội nền tảng hoặc chủ operator | Toàn cluster và mọi CR dùng API |
| Operator | Chủ hệ thống điều khiển | Quyền, watch scope, runtime và nâng cấp |
| CR môi trường | Đội sử dụng API theo hợp đồng | Namespace, spec và dữ liệu liên quan |
| Workload dùng kết quả | Đội ứng dụng | Tiêu chí phục vụ và dependency |

Nếu ứng dụng thật cần quyền cài CRD, quyền đó phải được cấp có mục tiêu. Quyền create CR namespaced không tự bao gồm quyền quản lý API cấp cluster.

## 10. Nâng cấp API cần xét tương thích, không chỉ thứ tự tạo

Khi CRD đã tồn tại, một thay đổi schema/version có thể ảnh hưởng CR hiện hành. Trước nâng cấp cần kiểm tra:

- Phiên bản API đang được CR sử dụng.
- Những version được served và version storage tương ứng.
- Khả năng chuyển đổi và dependency webhook nếu có.
- Những field thay đổi kiểu, validation hoặc giá trị mặc định.
- Operator mới có đọc được trạng thái/CR đã có không.
- Phương án khôi phục phù hợp với dữ liệu đang lưu.

Wave giúp tổ chức các bước triển khai đã được thiết kế. Nó không biến hai version không tương thích thành một upgrade an toàn.

### Tạo mới và nâng cấp là hai bài kiểm chứng khác nhau

Một bộ manifest chạy trên cluster sạch chưa chứng minh nâng cấp từ trạng thái cũ thành công. Khi review operator/CRD, cần tái hiện những CR và dữ liệu đại diện mà môi trường thật đang giữ.

Đừng đổi CRD từ scope Namespaced sang Cluster như thể chỉ di chuyển vị trí resource. Thay đổi mô hình API đòi hỏi kế hoạch migration phù hợp với những gì hệ thống cho phép.

## 11. Lab: Namespace, CRD và CR ở ba wave

Lab minh họa đăng ký API và lưu một CR namespaced. Nó không cài controller cho loại CR tự tạo, nên không chứng minh có một tác vụ nghiệp vụ đã được thực thi.

Dùng cluster lab cho phép tạo Namespace và CRD, tên API chưa có chủ sở hữu khác. Không thử trên một CRD hoặc namespace đang dùng chung.

### 11.1. Namespace wave -30

Trong path `labs/crd-dependency`, tạo:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gitops-crd-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-30"
  labels:
    learning.example.com/purpose: crd-dependency-lab
```

Namespace được khai báo trực tiếp trong lượt này. Không đồng thời dùng managedNamespaceMetadata để đặt những giá trị cạnh tranh cho cùng namespace.

### 11.2. CRD wave -20

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: deliverychecks.learning.example.com
  annotations:
    argocd.argoproj.io/sync-wave: "-20"
spec:
  group: learning.example.com
  scope: Namespaced
  names:
    plural: deliverychecks
    singular: deliverycheck
    kind: DeliveryCheck
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required:
                - message
              properties:
                message:
                  type: string
                owner:
                  type: string
```

CRD chỉ định schema đơn giản cho bài thực hành. Không có webhook hoặc status controller ở đây, nhằm tách nhu cầu đăng ký API khỏi nhu cầu điều khiển nghiệp vụ.

### 11.3. CR wave 0

```yaml
apiVersion: learning.example.com/v1alpha1
kind: DeliveryCheck
metadata:
  name: first-check
  namespace: gitops-crd-lab
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  message: created-after-api-registration
  owner: training
```

Không cần thêm SkipDryRunOnMissingResource chỉ theo thói quen: CRD tương ứng nằm trong cùng kế hoạch sync. Nếu môi trường báo lỗi, xác định nguồn/render và message của đúng phiên bản trước khi đổi options.

### 11.4. Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: crd-dependency-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/crd-dependency
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-crd-lab
```

Thay repository bằng nguồn thật. Xác minh AppProject và credential/danh tính triển khai cho phép đúng Namespace, CRD và CR của lab. Application tồn tại ở namespace Argo CD đã được cấp trước.

Không bật automated sync hoặc prune trong ví dụ để quan sát một lượt chủ động và tách việc tạo khỏi việc thu hồi.

### 11.5. Review và thực hiện

Commit/push, ghi revision cần triển khai, tạo Application theo quy trình lab rồi đọc:

```bash
argocd app manifests crd-dependency-lab
argocd app diff crd-dependency-lab
argocd app sync crd-dependency-lab --async
argocd app get crd-dependency-lab --show-operation
```

Trong khi theo dõi, lấy bằng chứng từng lớp:

```bash
kubectl get namespace gitops-crd-lab -o yaml
kubectl get crd deliverychecks.learning.example.com -o yaml
kubectl wait --for=condition=Established crd/deliverychecks.learning.example.com --timeout=60s
kubectl api-resources --api-group=learning.example.com
kubectl get deliverychecks.learning.example.com -n gitops-crd-lab -o yaml
```

Đối chiếu schema, scope, phiên bản served và object first-check. Nếu lệnh đọc trả lỗi, phân biệt API type chưa có với CR tên cụ thể chưa có hoặc lỗi quyền.

### 11.6. Kết luận đúng phạm vi lab

Bằng chứng cần thu:

| Mốc | Kết quả cần thấy |
|---|---|
| Namespace | Đúng tên/cluster và có thể chứa resource |
| CRD | Định nghĩa API phù hợp đã được thiết lập |
| Discovery | Loại DeliveryCheck được phục vụ |
| CR | Spec được API lưu theo khai báo |
| Operation | Kết quả resource và message phù hợp |
| Nghiệp vụ | Chưa có controller nên không kết luận công việc đã chạy |

Một CR không có status trong lab này là điều cần được giải thích bằng thiết kế. Không tự patch một nhãn Healthy hoặc dữ liệu status để làm báo cáo giống một operator hoàn chỉnh.

## 12. Thử lỗi có mục tiêu để nhận diện đúng lớp

Trong một lượt lab riêng sau khi trạng thái ban đầu đã được ghi nhận, tạo commit đổi CR thành:

```yaml
spec:
  message: 123
  owner: training
```

`message` trong schema đã khai báo string, trong khi ví dụ trên cung cấp số. Review/apply theo quy trình lab và đọc lỗi từ bước kiểm tra hoặc API.

Câu hỏi cần trả lời:

1. Namespace và CRD có còn tồn tại không?
2. API version của CR có khớp không?
3. Lỗi có phải do thiếu CRD hay do dữ liệu không hợp schema?
4. Đổi wave có sửa được kiểu dữ liệu không?
5. Sau commit sửa thành chuỗi, revision và kết quả operation mới là gì?

Không bật Validate=false hoặc SkipDryRunOnMissingResource để che nguyên nhân dữ liệu sai. Một request không hợp schema vẫn cần được sửa đúng theo hợp đồng API.

Nếu thử lỗi version, chỉ thực hiện trong branch/lượt riêng và ghi phiên bản nào thực sự được served. Thay nhiều loại lỗi cùng lúc sẽ làm việc xác định dependency khó hơn.

## 13. Thu hồi theo dependency và giữ controller cleanup tới đúng lúc

Kế hoạch tạo mới cần đi cùng cách thu hồi. Với CR có finalizer hoặc tài sản ngoài cluster, cần giữ controller cần thiết hoạt động cho tới khi cleanup tương ứng hoàn tất.

Một trình tự khái niệm:

```text
Dừng/di chuyển bên sử dụng
Thu hồi CR theo quy trình dữ liệu
Xác minh cleanup và không còn CR dùng API
Thu hồi controller/API theo quyền sở hữu
Thu hồi namespace khi toàn bộ nội dung đã được đánh giá
```

Trong operation có pruning, wave order được xử lý theo chiều phù hợp với thu hồi, nhưng vẫn phải xét scope, options và những dependency khác. Không lấy một chuỗi số làm bằng chứng tất cả cleanup ngoài cluster đã hoàn tất.

Kubernetes dùng finalizer để giữ resource cho tới khi điều kiện cleanup được giải quyết. Xóa finalizer tùy tiện có thể bỏ qua nghĩa vụ mà controller đang thực hiện. [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

### CRD là tài nguyên có tác động toàn API

Xóa CRD gỡ endpoint và xóa những custom object được lưu trong API đó; tạo lại CRD cùng tên không khôi phục các object trước. Do đó, kiểm kê CR ở toàn phạm vi phù hợp trước khi quyết định thu hồi CRD dùng chung.

Đối với lab, chỉ dọn những resource thuộc bài thực hành sau khi xác minh không có bên khác sử dụng. Với hệ thống thật, lưu dữ liệu/khả năng phục hồi theo thiết kế ứng dụng trước khi gỡ API.

## 14. Chẩn đoán theo lớp dependency

| Dấu hiệu | Vùng điều tra |
|---|---|
| Namespace not found | Nguồn cấp namespace, tên và scope operation |
| Forbidden cho Namespace/CRD | Quyền cấp cluster của danh tính triển khai |
| No matches for kind hoặc API chưa có | Group/version/kind, CRD và discovery |
| CRD đã có nhưng CR version không dùng được | Served versions và cấu hình nguồn |
| Validation từ chối field | Schema cùng kiểu/giá trị CR |
| Webhook timeout hoặc certificate error | Backend, endpoint, certificate và bootstrap |
| CR được lưu nhưng status không tiến | Controller, watch scope, quyền và dependency ngoài |
| Wave sau không tới lượt | Health/conditions của dependency trước |
| CR ở Terminating | Finalizer và controller cleanup |
| Đổi wave không sửa được lỗi | Có thể nguyên nhân ở quyền, schema hoặc hành vi controller |

Thu revision, manifest cuối, operation message và kết quả API cùng thời điểm. Tìm lớp đầu tiên chưa đáp ứng điều kiện; không coi resource ở nhóm sau chưa xuất hiện là một lỗi độc lập khi dependency trước còn thiếu.

## 15. Kết quả cần đạt khi chuẩn bị API mở rộng

Bạn nên chỉ ra được namespace được cấp bởi ai, CRD nào phục vụ phiên bản API cần dùng, controller nào xử lý CR và tín hiệu nào cho biết kết quả dependency đã sẵn sàng.

Khi phân biệt được API được đăng ký, object được chấp nhận và công việc được hoàn tất, việc dùng hooks/waves trở thành một kế hoạch triển khai có thể giải thích. Git giữ ý định và revision, còn operation cùng trạng thái cluster cung cấp bằng chứng rằng từng dependency đã được đáp ứng.