# Nhận diện biến đổi do API server, admission webhook hoặc controller khác

Tài nguyên Kubernetes live thường có nhiều field hơn manifest đã render từ Git. Một phần do API server đặt mặc định hoặc chuẩn hóa, một phần do admission thay đổi khi nhận request, phần khác do controller tiếp tục đối soát sau khi tài nguyên đã được lưu. Muốn xử lý drift đúng, cần xác định biến đổi xảy ra ở đâu và ai sở hữu field, thay vì liên tục sync lại hoặc bỏ qua toàn bộ diff.

Bài học thuộc chương **Đối chiếu và sai lệch** của module **DEVOPS_ARGO_CD**, tập trung vào cách thu thập bằng chứng, phân biệt các lớp biến đổi và lựa chọn cách phối hợp với Argo CD. Mục tiêu là giải thích được một field khác nhau từ desired manifest tới trạng thái live.

## 1. Ba lớp biến đổi cần phân biệt

| Lớp | Thời điểm điển hình | Ví dụ | Bằng chứng nên tìm |
|---|---|---|---|
| API server và schema | Khi xử lý request, chuyển đổi hoặc trả dữ liệu | Default, chuẩn hóa giá trị, loại bỏ field không thuộc schema | Schema, tài liệu API, phản hồi server và dry-run |
| Admission mutating webhook | Trong đường xử lý request trước khi lưu | Thêm label, security context hoặc sidecar | Webhook rules/selectors, audit annotation và patch admission |
| Controller khác | Sau khi quan sát tài nguyên đã tồn tại | HPA đổi replicas, operator cập nhật status/tài nguyên con | Managed fields, trạng thái controller, event, log và audit |

Đây là phân loại để điều tra. Một hệ thống có thể kết hợp cả ba: webhook thêm một container, API server bổ sung default cho container đó, rồi controller tiếp tục cập nhật trạng thái workload.

Argo CD có thể báo `OutOfSync` ngay sau một sync thành công khi live bị thay đổi hoặc field desired không được lưu như dự kiến. Điều này không tự chứng minh có người thao tác thủ công. [Diff Customization của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 2. Theo dõi đường đi của một manifest

```mermaid
sequenceDiagram
    participant G as Git và công cụ render
    participant A as Argo CD
    participant K as Kubernetes API server
    participant W as Admission webhook
    participant C as Controller khác
    G->>A: Desired manifest
    A->>K: Request tạo hoặc cập nhật
    K->>W: Admission khi request thuộc phạm vi
    W-->>K: Cho phép và có thể kèm thay đổi
    K-->>A: Kết quả xử lý request
    K-->>C: Tài nguyên đã được quan sát
    C->>K: Cập nhật theo vòng điều khiển riêng
    A->>K: Quan sát live để đối chiếu
```

Sơ đồ là mô hình logic, không mô tả mọi bước nội bộ hoặc thứ tự defaulting chi tiết của từng API. Điểm quan trọng là có hai thời điểm khác nhau:

- Thay đổi đã có ngay trong kết quả request được server xử lý.
- Thay đổi xuất hiện qua một request cập nhật tiếp theo sau đó.

Quan sát thời điểm giúp đặt giả thuyết, nhưng cần bằng chứng bổ sung để kết luận thành phần cụ thể.

## 3. Biến đổi do API server: defaulting, chuẩn hóa và schema

### Defaulting và dữ liệu do hệ thống cấp

Một manifest có thể bỏ qua field có giá trị mặc định. Live object có thể chứa thêm giá trị sau khi API xử lý. Ví dụ Deployment có chiến lược mặc định, còn Service có thể nhận địa chỉ do hệ thống cấp.

Không phải mọi field live được thêm vào đều cần được sao chép về Git. UID, resourceVersion và dữ liệu vận hành không có cùng vai trò với cấu hình người dùng muốn quản lý. Tương tự, một địa chỉ do hệ thống cấp cần được đánh giá theo hợp đồng của API thay vì ghi cứng chỉ để hai đầu ra YAML trông giống nhau.

Argo CD không so YAML theo từng byte; nó có cơ chế diff và chuẩn hóa. Tuy nhiên, không nên suy ra mọi khác biệt biểu diễn đều được xử lý tự động trong mọi loại tài nguyên hoặc phiên bản.

### Chuẩn hóa giá trị

Cùng một đại lượng có thể có cách biểu diễn khác, chẳng hạn CPU `1000m` và `1`. Với những cấu trúc Kubernetes nằm trong Custom Resource, thông tin schema hoặc cách chuẩn hóa có thể ảnh hưởng việc so sánh.

Cần phân biệt:

```text
Khác cách biểu diễn cùng một đại lượng
    với
Khác giá trị cấu hình hoặc khác đơn vị có ý nghĩa
```

Đọc kiểu dữ liệu và schema trước khi kết luận. Không sắp xếp tùy tiện mọi list hoặc chuyển mọi scalar thành string để làm diff biến mất; thứ tự command args và kiểu số/boolean có thể ảnh hưởng hành vi thực tế.

### Field bị loại khỏi dữ liệu được lưu

Giả sử Git tạo một Custom Resource có:

```yaml
spec:
  mode: safe
  debugMode: true
```

Nếu schema CRD không khai báo `debugMode` và không cho phép giữ unknown field ở nhánh đó, field có thể bị pruning; tùy đường xử lý và chế độ validation, request cũng có thể bị từ chối trước khi lưu. Với CRD có structural schema, field không được khai báo mặc định chịu cơ chế pruning trừ những vùng được cho phép giữ lại. [CRD field pruning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/#field-pruning).

Dấu hiệu là desired có field, nhưng đọc lại live không có field đó. Sync lại cùng manifest không tự mở rộng schema. Hướng xử lý là sửa đúng tên field, chọn API/chart tương thích hoặc nâng cấp CRD theo kế hoạch; không lấy `ignoreDifferences` làm cách che một cấu hình chưa từng được hệ thống lưu.

## 4. Admission webhook: thay đổi trong request

Admission tham gia xử lý yêu cầu API sau các bước xác thực và phân quyền liên quan, trước khi dữ liệu được ghi nhận. Cần phân biệt:

- **Mutating admission** có thể thay đổi object.
- **Validating admission** kiểm tra và có thể từ chối, không dùng để sửa object.

Một lỗi bị validating webhook từ chối là lỗi apply/validation; nó không phải bằng chứng webhook đã âm thầm đổi field live. [Admission Control in Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/).

Ví dụ một mutating webhook của tổ chức có thể:

- Thêm label phân loại bắt buộc.
- Thêm cấu hình bảo mật mặc định.
- Bổ sung sidecar vào Pod.
- Chuyển image reference theo quy tắc registry được tổ chức sử dụng.

Một webhook chỉ được gọi khi request khớp cấu hình của nó. Khi điều tra, xem resource, API group/version, operation, namespace selector, object selector và những điều kiện matching mà phiên bản đang dùng hỗ trợ. Không kết luận webhook là nguyên nhân chỉ vì nó tồn tại trong cluster. [Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/).

### Webhook sửa Pod không đồng nghĩa sửa Deployment template

Giả sử desired Deployment có một container `api`, còn Pod live có thêm `mesh-proxy`.

```text
Deployment.spec.template: api
                  ↓ Deployment/ReplicaSet tạo Pod
Admission của Pod: thêm mesh-proxy
                  ↓
Pod live: api + mesh-proxy
```

Nếu webhook chỉ áp dụng lên `Pod`, Deployment template có thể vẫn khớp Git. Không tạo một ngoại lệ diff trên `Deployment.spec.template.spec.containers` chỉ dựa vào việc Pod con có thêm container.

Ngược lại, nếu webhook trực tiếp sửa field của Deployment hoặc template của nó, cần xem diff của chính Deployment. Đối tượng bị thay đổi và đường dẫn field phải được xác định chính xác.

## 5. Controller khác: thay đổi sau khi tài nguyên tồn tại

Controller quan sát trạng thái rồi thực hiện hành động để đưa phần hệ thống nó quản lý về mục tiêu riêng. Nó có thể tạo tài nguyên con, sửa spec hoặc cập nhật status. [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/).

Các trường hợp thường gặp:

| Controller hoặc cơ chế | Biến đổi có thể quan sát | Câu hỏi về quyền sở hữu |
|---|---|---|
| HPA | Điều chỉnh replica của workload | Git có còn đặt replica cố định không? |
| Deployment controller | Tạo ReplicaSet và Pod, cập nhật trạng thái | Đây là tài nguyên con hợp lệ hay một đối tượng Git khác đang quản lý? |
| Certificate controller | Cập nhật dữ liệu/chứng chỉ hoặc tài nguyên liên quan | Secret đầu ra có được Argo CD cùng quản lý trực tiếp không? |
| Operator ứng dụng | Tạo Service/Secret/Deployment từ Custom Resource | Git nên khai báo CR hay còn khai báo cả đầu ra sinh ra? |
| Controller cấu hình | Thêm annotation hoặc chuẩn hóa danh sách | Field có phải phần hợp đồng được controller sở hữu không? |

Status được controller cập nhật thường là hoạt động vận hành bình thường và được sử dụng để đánh giá health. Không mặc định mọi status update là drift cần ghi về Git.

### Ví dụ HPA và replica cố định

Desired:

```yaml
spec:
  replicas: 3
```

Live sau khi autoscaler xử lý:

```yaml
spec:
  replicas: 6
```

Nếu HPA được thiết kế để sở hữu việc scale nhưng Git vẫn cố đặt `3`, đây là xung đột ý định quản lý. Bật self-heal có thể làm hai vòng điều khiển ghi lại field theo mục tiêu khác nhau.

Cần xem cả manifest workload, cấu hình HPA, phương thức apply và quy trình chuyển quyền sở hữu. Chỉ nhìn một thời điểm replica là `6` chưa đủ chứng minh HPA đã sửa; đối chiếu bằng chứng của autoscaler.

## 6. Thu thập desired và live đúng đối tượng

Bắt đầu bằng các thao tác đọc trong môi trường bạn có quyền:

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
kubectl get deployment payments -n payments-staging -o yaml --show-managed-fields
```

Cần ghi lại:

1. Application và source revision đang được đối chiếu.
2. Group, kind, namespace và name của tài nguyên khác biệt.
3. Field path, desired value và live value.
4. Thời điểm quan sát cùng operation sync gần nhất.
5. Controller/webhook có khả năng tác động tới field đó.

Nếu có nhiều Deployment trong đầu ra render, chọn đúng đối tượng. Không so một Deployment mong muốn với một Pod hoặc ReplicaSet live rồi kết luận chúng phải giống nhau.

Metadata như UID, resourceVersion hoặc thời điểm cập nhật hỗ trợ nối các quan sát về cùng một object và thứ tự tương đối; chúng không tự xác định tác nhân đã ghi field.

## 7. Đọc managedFields và hiểu giới hạn của nó

Kubernetes lưu thông tin quản lý field trong `metadata.managedFields`. `kubectl get` thường ẩn phần này trong đầu ra YAML/JSON nếu không bật `--show-managed-fields`. [Server-Side Apply và managedFields](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Ví dụ rút gọn để minh họa cách đọc:

```yaml
metadata:
  managedFields:
    - manager: kube-controller-manager
      operation: Update
      fieldsType: FieldsV1
      fieldsV1:
        f:spec:
          f:replicas: {}
```

Ý nghĩa: một workflow có tên manager như trên được ghi nhận quản lý field `spec.replicas` trong record này. Tên manager thực tế, các field và thời gian phụ thuộc thao tác của hệ thống.

Các điểm cần giữ đúng:

- `manager` mô tả workflow/client quản lý field, không phải danh tính xác thực đầy đủ.
- `operation` phân biệt những dạng ghi nhận như `Apply` và `Update`.
- `fieldsV1` cho biết phạm vi field được ghi nhận, không phải một bản diff lịch sử cho mọi lần thay đổi.
- Một field có thể có lịch sử hoặc quyền sở hữu phức tạp qua nhiều thao tác.

Đặc biệt, admission mutation không nhất thiết có một managed-fields manager mang tên chính webhook. Nó xảy ra trong đường request của client; chỉ nhìn tên manager của client không đủ loại trừ tác động webhook.

Dùng managedFields để xây dựng giả thuyết và hiểu quyền sở hữu, sau đó đối chiếu audit, log và cấu hình. Không coi nó là nhật ký audit đầy đủ hoặc bằng chứng duy nhất để quy trách nhiệm một người.

## 8. Kiểm tra admission bằng server-side dry-run

Server-side dry-run gửi request qua xử lý API nhưng không lưu object. Nó hữu ích để quan sát các giá trị mà API/admission tạo ra trước khi có các vòng điều khiển bất đồng bộ tác động lên một object mới. [Kubernetes API dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run).

Ví dụ Pod probe chỉ dùng cho việc đánh giá trong namespace lab đã tồn tại:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-probe
  namespace: gitops-drift-lab
  labels:
    app.kubernetes.io/name: payments
spec:
  containers:
    - name: api
      image: registry.example.com/lab/probe:1.0.0
```

Image là dữ liệu minh họa; với dry-run, mục tiêu là xử lý request, không chạy container. Đảm bảo namespace và các điều kiện admission cần kiểm tra tương ứng với tình huống lab.

```bash
kubectl create --dry-run=client -f probe-pod.yaml -o yaml
kubectl create --dry-run=server -f probe-pod.yaml -o yaml
```

So sánh hai đầu ra để đặt câu hỏi: field nào chỉ xuất hiện sau khi request qua server? Khác biệt có thể do defaulting, schema hoặc admission, nên vẫn cần bước xác định tác nhân.

Giới hạn cần biết:

- Probe `CREATE` không tái hiện toàn bộ hành vi `UPDATE` hoặc `PATCH` trên object đang tồn tại.
- Tên, namespace, label, service account và người gửi request có thể ảnh hưởng matching của admission.
- Dry-run không chạy quá trình reconcile về sau của controller cho một tài nguyên mới không được lưu.
- Webhook phải hỗ trợ dry-run đúng quy định về side effects; request có thể bị từ chối nếu điều kiện đó không đáp ứng.

Một kết quả probe không có sidecar không chứng minh không có webhook injection trong mọi tình huống. Nó chỉ phản ánh request đã thử và các điều kiện của request đó.

## 9. Tìm bằng chứng từ cấu hình webhook và audit

Nếu được cấp quyền đọc cấu hình admission:

```bash
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfiguration WEBHOOK_CONFIG_NAME -o yaml
kubectl get namespace payments-staging --show-labels
```

Thay `WEBHOOK_CONFIG_NAME` bằng cấu hình cần điều tra. Kiểm tra rule có khớp loại tài nguyên và operation không, selector có khớp namespace/object không và webhook backend nào được gọi.

### Audit annotation của mutating webhook

Khi audit được cấu hình với mức thích hợp, Kubernetes ghi annotation cho các lần gọi mutating webhook. Record có thể cho biết webhook nào được gọi và nó có mutate request hay không; ở mức audit phù hợp còn có patch đã áp dụng.

Ví dụ rút gọn của **audit record**, không phải metadata của Deployment live:

```yaml
annotations:
  mutation.webhook.admission.k8s.io/round_0_index_0: '{"configuration":"team-defaults","webhook":"defaults.platform.example.com","mutated":true}'
```

Các annotation dạng `mutation.webhook.admission.k8s.io/...` hỗ trợ nhận diện việc mutate; dạng `patch.webhook.admission.k8s.io/...` có thể ghi patch theo audit level. Cần nối record với đúng request, tài nguyên, thời điểm và operation. [Mutating webhook auditing annotations](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/#mutating-webhook-auditing-annotations).

Không tìm thấy annotation trong `kubectl get deployment -o yaml` là điều có thể dự kiến: đây là thông tin trong hệ thống audit, không phải annotation bắt buộc được ghi lên object ứng dụng.

Audit là nguồn bằng chứng mạnh hơn phỏng đoán từ tên label, nhưng mức ghi nhận, thời gian lưu và quyền truy cập phụ thuộc cấu hình cluster. Nếu thiếu dữ liệu, ghi rõ phần nào đã chứng minh và phần nào mới là giả thuyết.

## 10. Nhận diện cập nhật từ controller theo thời gian

Với giả thuyết HPA, thu thập thêm:

```bash
kubectl get hpa -n payments-staging
kubectl describe hpa payments -n payments-staging
kubectl get deployment payments -n payments-staging --watch
kubectl get events -n payments-staging --sort-by=.metadata.creationTimestamp
```

Tên HPA cần khớp tài nguyên thật; không phải ứng dụng nào cũng có HPA cùng tên Deployment.

Đối chiếu thời điểm thay đổi replica với trạng thái, quyết định scale và thông tin controller. Với operator khác, dùng trạng thái Custom Resource, log reconcile và tài nguyên mà operator quản lý theo cùng cách.

Events không ghi lại mọi lần cập nhật API và có thời gian lưu giới hạn. Không có event tương ứng không đủ để loại trừ controller. Tương tự, đọc một snapshot sau sync chưa cho biết giá trị đã bị đổi trong admission hay qua một request tiếp theo.

Một chuỗi bằng chứng có thể là:

```text
Desired replicas = 3
    → sync gửi cấu hình
    → live được quan sát là 3
    → autoscaler ghi quyết định scale
    → request cập nhật replica
    → live được quan sát là 6
```

Khi có audit/log hỗ trợ chuỗi này, kết luận controller thay đổi replica có cơ sở hơn việc chỉ thấy manager name quen thuộc trong object.

## 11. Chọn cách xử lý theo chủ sở hữu field

| Kết luận đã kiểm chứng | Hướng xử lý nên đánh giá |
|---|---|
| Git ghi field sai hoặc không thuộc schema | Sửa manifest/template hoặc phiên bản API/CRD tương thích |
| Khác biểu diễn của kiểu dữ liệu hợp lệ | Dùng schema/chuẩn hóa phù hợp, kiểm tra khả năng của bản Argo CD |
| Một giá trị tĩnh của platform cần có trên mọi workload | Thống nhất hợp đồng Git và admission, tránh hai ý định trái nhau |
| Field động được controller sở hữu hợp lệ | Thiết kế rõ quyền sở hữu và ngoại lệ diff hẹp nếu cần |
| Argo CD và operator cùng quản lý một tài nguyên đầu ra | Xem lại ranh giới: quản lý CR đầu vào hay tài nguyên sinh ra |
| Webhook/controller thay đổi ngoài hợp đồng | Sửa rule, selector hoặc logic ở thành phần sở hữu qua quy trình nền tảng |

### Hạn chế ngoại lệ diff theo phạm vi thực sự cần thiết

Ví dụ khi đã xác nhận controller hợp lệ sở hữu replica của đúng Deployment:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: payments
      namespace: payments-staging
      jsonPointers:
        - /spec/replicas
```

Đây chỉ là cấu hình so sánh. Cần đánh giá thêm manifest desired, phương thức apply và sync options để biết Argo CD có còn ghi field trong lần sync hay không.

Argo CD cũng có cơ chế bỏ qua field theo manager trong managedFields, nhưng phạm vi manager có thể rộng hơn một field bạn đang điều tra. Không chọn cách này chỉ vì tên manager trông giống controller mong muốn. [Các cách tùy chỉnh diff](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### Phối hợp với operator

Nếu operator sinh Secret từ Custom Resource, thường nên xác định rõ Git quản lý tài nguyên khai báo đầu vào nào và operator quản lý đầu ra nào. Đưa cả Secret được sinh ra vào desired state của một Application khác có thể tạo hai chủ sở hữu mâu thuẫn.

Đây là quyết định kiến trúc quản lý, không chỉ một thay đổi `ignoreDifferences`.

## 12. Cân nhắc Server-Side Diff đúng mục tiêu

Argo CD có chiến lược Server-Side Diff để tận dụng xử lý từ phía Kubernetes khi tính trạng thái dự đoán. Việc có tính cả thay đổi của mutating webhook là lựa chọn riêng cần kiểm tra theo phiên bản và cấu hình.

Ví dụ annotation trên Application trong môi trường đã đánh giá hỗ trợ:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/compare-options: ServerSideDiff=true,IncludeMutationWebhook=true
```

Không suy ra chỉ bật Server-Side Apply đã bao gồm mọi biến đổi webhook trong mọi phép diff. Tài liệu Argo CD mô tả riêng `IncludeMutationWebhook` và yêu cầu Server-Side Diff để tùy chọn đó có hiệu lực. [Diff Strategies và Mutation Webhooks](https://argo-cd.readthedocs.io/en/stable/user-guide/diff-strategies/#mutation-webhooks).

Đây là cách cải thiện phép dự đoán khi hợp đồng mutation đã được hiểu; nó không tự xác định ai nên sở hữu một field và không thay thế điều tra xung đột controller. Webhook vẫn cần có hành vi dry-run phù hợp và khả năng đáp ứng khi tham gia đường xử lý API.

## 13. Các lỗi suy luận cần tránh

| Suy luận vội | Vấn đề |
|---|---|
| Live có field mới nên chắc chắn webhook thêm | Có thể là default, allocation hoặc controller khác |
| Manager là Argo CD nên webhook không liên quan | Mutation có thể xảy ra trong request của Argo CD |
| Pod có sidecar nên Deployment template phải có diff | Webhook có thể chỉ mutate Pod con |
| Không có event nên không ai sửa | Events không phải nhật ký đầy đủ mọi request |
| Sync lại nhiều lần sẽ giải quyết | Hai vòng điều khiển có thể tiếp tục áp mục tiêu trái nhau |
| Unknown field biến mất thì cứ ignore | Cấu hình có thể chưa từng được lưu hoặc sử dụng |
| Field là status nên luôn không cần quan tâm | Status có thể ảnh hưởng health và báo sự cố quan trọng |
| Tắt webhook toàn cluster để thử nhanh | Phạm vi thử không tương xứng; cần probe và điều kiện lab phù hợp |
| Bỏ qua cả spec sẽ giảm nhiễu | Đồng thời làm mất tín hiệu drift cấu hình quan trọng |

## 14. Bài thực hành điều tra một biến đổi

Chuẩn bị namespace lab và một Application thử nghiệm có cấu hình đơn giản. Thực hiện theo bằng chứng sẵn có của cluster:

1. Lưu lại desired manifest và live object của cùng một tài nguyên.
2. Chọn một field khác biệt; ghi rõ đường dẫn, kiểu dữ liệu và giá trị hai phía.
3. Đọc schema/tài liệu API để kiểm tra default, normalization hoặc pruning.
4. Dùng probe server-side dry-run phù hợp để xem field có xuất hiện trong xử lý request không.
5. Kiểm tra webhook rules/selectors và audit nếu được cấp quyền.
6. Đọc managedFields, trạng thái controller, event và log để tìm cập nhật về sau.
7. Kết luận mức độ chắc chắn và đề xuất chủ sở hữu field trước khi sửa cấu hình diff.

Nếu cluster không có webhook phù hợp với probe, kết quả hợp lệ là chưa quan sát được mutation webhook trong request đã thử. Không cần cài một webhook vào cluster chung chỉ để tạo ra kết quả mong đợi của bài học.

Báo cáo cuối nên trả lời được: **tài nguyên nào đổi, field nào đổi, đổi ở giai đoạn nào, bằng chứng chỉ tới thành phần nào và hệ thống nào nên sở hữu field đó**. Từ đó mới quyết định sửa Git, sửa chính sách nền tảng, chuyển quyền quản lý hay tạo ngoại lệ so sánh hẹp cho Argo CD.