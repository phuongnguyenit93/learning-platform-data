# So sánh tracking bằng annotation, label hoặc kết hợp

Argo CD cần biết một tài nguyên Kubernetes thuộc Application nào để đối soát trạng thái mong muốn từ Git với trạng thái đang chạy và xác định tài nguyên dư có thể được prune. Thông tin liên kết đó được gọi là **resource tracking**. Chọn cách tracking ảnh hưởng đến cách controller nhận diện tài nguyên trong suốt vòng đời triển khai, đặc biệt khi dùng Helm, nhiều Application hoặc nhiều bản cài Argo CD trên cùng cluster.

Trong bài này, ta so sánh `annotation`, `label` và `annotation+label`, đọc dấu vết trên tài nguyên thật, rồi xây dựng cách chuyển cấu hình có kiểm soát. Mục tiêu là giải thích được bằng chứng về Application quản lý tài nguyên, thay vì chỉ nhìn thấy một label quen thuộc và kết luận quyền sở hữu.

## 1. Tracking trả lời câu hỏi nào?

Giả sử Git khai báo ConfigMap `tracking-demo` trong namespace `tracking-lab`. Sau sync, tài nguyên live có thêm metadata phục vụ Argo CD. Khi một commit sau bỏ ConfigMap, controller cần liên hệ tài nguyên live với Application trước khi quyết định nó là tài nguyên dư của ứng dụng.

Ba câu hỏi liên quan nhưng khác nhau là:

| Câu hỏi | Cơ chế cần xem |
|---|---|
| Argo CD liên hệ đối tượng này với Application nào? | Resource tracking, cấu hình của bản cài Argo CD, trạng thái Application |
| Kubernetes controller nào tạo hoặc sở hữu đối tượng phụ thuộc này? | `metadata.ownerReferences`, tên và UID của owner |
| Ai đang quản lý các field của đối tượng qua API? | `metadata.managedFields`, thao tác apply/update |
| Service chọn những Pod nào? | `spec.selector` của Service và labels trên Pod |
| Controller có quyền đọc, sửa hoặc xóa tài nguyên không? | Kubernetes RBAC, credentials của cluster đích và các giới hạn liên quan |

Ví dụ, Deployment thuộc Application `store-staging`; ReplicaSet và Pod xuất hiện do Deployment controller. Không được suy ra rằng Argo CD phải ghi tracking annotation độc lập lên mọi Pod do controller sinh ra thì cây tài nguyên mới hợp lệ. Hãy đọc thêm `ownerReferences` để hiểu quan hệ phụ thuộc. Kubernetes dùng tham chiếu owner gồm danh tính đối tượng, trong đó có UID, cho cơ chế quản lý dependent và garbage collection. [Kubernetes: Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

Tương tự, thấy manager `argocd-controller` trong `managedFields` chưa đủ kết luận Application cụ thể nào sở hữu tài nguyên. Field ownership của Server-Side Apply mô tả quyền quản lý từng field, không thay cho thông tin liên kết với Application. [Kubernetes: Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

## 2. Ba phương thức và nguồn thông tin có giá trị quyết định

Các tên cấu hình là `annotation`, `label`, `annotation+label`. Bảng sau dùng label mặc định; nếu bản cài có `application.instanceLabelKey`, phải thay bằng key đang cấu hình.

| Phương thức | Metadata dùng để tracking | Vai trò của instance label | Điều cần cân nhắc |
|---|---|---|---|
| `annotation` | Annotation `argocd.argoproj.io/tracking-id` | Không phải nguồn tracking của phương thức này | Phù hợp khi muốn tách định danh Argo CD khỏi label do chart hoặc công cụ khác dùng |
| `label` | Label `app.kubernetes.io/instance`, hoặc key tùy chỉnh | Chính là nguồn tracking | Phải kiểm soát tên Application, giới hạn label và những công cụ cùng ghi key đó |
| `annotation+label` | Annotation `argocd.argoproj.io/tracking-id` | Thông tin bổ sung cho công cụ khác | Vẫn cần kiểm tra xung đột label với selector hoặc chart |

Điểm thường nhầm nhất: `annotation+label` **không phải hai phiếu bầu quyền sở hữu**. Label có thể hữu ích để lọc tài nguyên, nhưng annotation mới là dữ liệu tracking trong phương thức này. Không dùng label để thay thế annotation bị thiếu hoặc hỏng. [Argo CD: Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Ví dụ quan sát dưới đây dành cho Application ngắn tên `tracking-lab` và ConfigMap namespaced. Đây là metadata minh họa sau sync, không phải yêu cầu tự chép tracking metadata vào Git:

```yaml
# annotation
metadata:
  name: tracking-demo
  namespace: tracking-lab
  annotations:
    argocd.argoproj.io/tracking-id: tracking-lab:/ConfigMap:tracking-lab/tracking-demo
```

```yaml
# label, dùng instanceLabelKey mặc định
metadata:
  name: tracking-demo
  namespace: tracking-lab
  labels:
    app.kubernetes.io/instance: tracking-lab
```

```yaml
# annotation+label, dùng instanceLabelKey mặc định
metadata:
  name: tracking-demo
  namespace: tracking-lab
  labels:
    app.kubernetes.io/instance: tracking-lab
  annotations:
    argocd.argoproj.io/tracking-id: tracking-lab:/ConfigMap:tracking-lab/tracking-demo
```

Các tài nguyên có thể chứa thêm labels, annotations hoặc metadata từ lần triển khai trước. Vì vậy, việc nhìn thấy cả hai key trên tài nguyên live không chứng minh bản cài đang dùng `annotation+label`. Cần đối chiếu cấu hình hiệu lực và lịch sử sync.

## 3. Đọc tracking annotation đúng cách

Với ví dụ namespaced đơn giản, cấu trúc có dạng:

```text
<Application>:<API group>/<Kind>:<namespace>/<resource name>
```

Trong chuỗi:

```text
tracking-lab:/ConfigMap:tracking-lab/tracking-demo
```

- Application là `tracking-lab`.
- API group rỗng vì ConfigMap thuộc core API group.
- Kind là `ConfigMap`, không phải tên số nhiều `configmaps`.
- Namespace là `tracking-lab` và tên đối tượng là `tracking-demo`.

Với Deployment thuộc group `apps`, một chuỗi minh họa là:

```text
store-staging:apps/Deployment:store-staging/api
```

Annotation mang thêm danh tính của tài nguyên, thay vì chỉ chứa tên Application. Mã nguồn Argo CD xây dựng và đọc thông tin Application, group, kind, namespace và name theo cấu trúc này. [Mã nguồn chính thức: resource_tracking.go](https://github.com/argoproj/argo-cd/blob/stable/util/argo/resource_tracking.go).

Hãy dùng các ví dụ để giải mã thông tin quan sát được. Không biến việc sửa chuỗi bằng tay thành quy trình nhận tài nguyên. Trường hợp Application ở namespace khác namespace quản lý mặc định hoặc tài nguyên cluster-scoped cần đối chiếu hành vi của phiên bản đang chạy, thay vì suy diễn mọi chuỗi từ ví dụ ConfigMap này. Quản lý tài nguyên qua manifest Git và sync giúp controller tạo đúng metadata cho ngữ cảnh thực tế.

### Annotation không tự tham chiếu

Xét một công cụ sao chép ConfigMap sang namespace khác nhưng giữ nguyên annotation:

```yaml
metadata:
  name: tracking-demo
  namespace: copied-lab
  annotations:
    argocd.argoproj.io/tracking-id: tracking-lab:/ConfigMap:tracking-lab/tracking-demo
```

Namespace của đối tượng là `copied-lab`, còn namespace trong tracking annotation là `tracking-lab`. Đây là annotation không tự tham chiếu đối tượng đang mang nó. Với `annotation` hoặc `annotation+label`, trường hợp này không ảnh hưởng sync status của Application và không được đánh dấu prune theo tracking annotation đó. Cơ chế này hỗ trợ các công cụ sao chép tài nguyên, ví dụ giữa namespace. [Argo CD: Non self-referencing annotations](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/#non-self-referencing-annotations).

Từ đó không được suy ra mọi bản sao đều an toàn để xóa hoặc sửa. Bản sao có thể đang phục vụ workload khác; một controller khác có thể tiếp tục sao chép; Git của Application khác có thể khai báo cùng danh tính. Khi điều tra, ghi nhận cả nguồn sao chép và đối tượng đích. Không sửa annotation cho “khớp” trước khi xác định ai chịu trách nhiệm quản lý bản sao.

## 4. Label thuận tiện nhưng có giới hạn

Labels là dữ liệu để nhóm và chọn tập đối tượng; chúng không bảo đảm tính duy nhất. Kubernetes giới hạn giá trị label tối đa 63 ký tự và có quy tắc ký tự hợp lệ. [Kubernetes: Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Hệ quả thực hành khi dùng `label`:

1. Một quy ước tên Application dài không thể mặc nhiên dùng nguyên vẹn làm label hợp lệ.
2. Một operator hoặc công cụ chép lại label có thể tạo thông tin liên kết không đúng ý định.
3. Một truy vấn theo label có thể trả về cả đối tượng không do Application trực tiếp khai báo.
4. Một label hợp lệ không chứng minh người dùng hoặc controller có quyền sửa tài nguyên.

### Không thiết kế dựa vào giả định mọi phiên bản đều cắt tên dài

Tài liệu resource tracking có mô tả việc cắt label ở giới hạn 63 ký tự. Tuy nhiên, mã nguồn nhánh `stable` tại thời điểm tra cứu phân biệt hai nhánh: `annotation+label` cắt label thông tin; `label` giữ giá trị và để Kubernetes phản hồi lỗi kiểm tra nếu giá trị không hợp lệ. Đây là điểm cần đối chiếu với đúng release đã triển khai. [Argo CD: Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/), [mã nguồn SetAppInstance và TruncateLabel](https://github.com/argoproj/argo-cd/blob/stable/util/argo/resource_tracking.go).

Quy tắc vận hành của bài này là: **giữ tên Application phù hợp giới hạn nếu cần label tracking; dùng annotation khi cần định danh không bị ràng buộc bởi độ dài giá trị label**. Không dựa vào tên rút gọn để phân biệt hai Application có tiền tố dài giống nhau. Với `annotation+label`, một label đã rút gọn vẫn chỉ là thông tin hỗ trợ, không phải chuỗi định danh đầy đủ.

Ví dụ tự đánh giá, không cần tạo tài nguyên:

```text
Tên A: nhóm + môi trường + vùng + dịch vụ + hậu tố A
Tên B: nhóm + môi trường + vùng + dịch vụ + hậu tố B

Nếu phần phân biệt chỉ nằm sau giới hạn label:
- một bản triển khai cắt label có thể làm mất phần phân biệt;
- một bản triển khai giữ nguyên label có thể bị API từ chối;
- annotation tracking không cần dùng giá trị label rút gọn để nhận diện Application.
```

## 5. Helm, selector và lý do phương thức kết hợp vẫn cần kiểm tra

Giả sử Application tên `checkout-prod`, còn chart render với `releaseName: checkout`. Chart dùng `app.kubernetes.io/instance: checkout` trong labels và selector. Nếu Argo CD cũng ghi key này thành `checkout-prod`, các thành phần phụ thuộc giá trị cũ có thể không còn khớp nhau. Tài liệu Helm của Argo CD cảnh báo về tình huống tên release khác tên Application và label tracking tác động selector. [Argo CD: Helm Release Name](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-release-name).

Để điều tra, đọc đồng thời:

- Tên Application và `spec.source.helm.releaseName`, nếu có.
- Manifest chart render: labels trên workload, Pod template, Service selector.
- Metadata live sau sync, kể cả giá trị do admission hoặc operator sửa.
- Phương thức tracking và instance label key của Argo CD.

Chỉ đổi sang `annotation+label` chưa chắc giải quyết vấn đề: phương thức này vẫn có thể ghi instance label để cung cấp thông tin. Nếu một selector dựa vào chính key đang bị ghi lại, cần xử lý tương tác đó. Đừng xem nhãn “thông tin” là cam kết rằng nó không ảnh hưởng workload.

Một phương án là `annotation` để tracking không cần ghi instance label cho mục đích này. Phương án khác là dùng label key riêng cho Argo CD khi còn cần label. Chọn cách nào phụ thuộc chart, công cụ quan sát và các tài nguyên đã triển khai. Việc đổi selector của Deployment có thể bị ràng buộc bởi tính bất biến; cần đọc diff và lập kế hoạch phù hợp, không xóa Deployment để vượt lỗi trong bài thực hành tracking.

### Label key tùy chỉnh

Cấu hình minh họa sau chỉ thể hiện các field liên quan của ConfigMap quản lý Argo CD:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  application.resourceTrackingMethod: label
  application.instanceLabelKey: argocd.argoproj.io/instance
```

Khi đó, truy vấn chỉ theo `app.kubernetes.io/instance` không còn đủ để kiểm tra tracking label. Key tùy chỉnh được cấu hình ở bản cài Argo CD, không phải một tùy chọn độc lập cho từng Application. Ví dụ cấu hình chính thức cũng mô tả `application.instanceLabelKey` và ba giá trị tracking method. [Argo CD: argocd-cm configuration](https://github.com/argoproj/argo-cd/blob/stable/docs/operator-manual/argocd-cm.yaml).

Không áp dụng đoạn ConfigMap rút gọn này như một manifest thay thế toàn bộ cấu hình hiện có. Trong môi trường thực tế, sửa đúng nguồn quản lý cấu hình Argo CD và giữ các field đang phục vụ hệ thống.

## 6. Mặc định phiên bản và nhiều bản cài Argo CD

Argo CD 3.0 thay đổi mặc định từ label sang annotation. Vì vậy, ConfigMap không có `application.resourceTrackingMethod` phải được diễn giải theo phiên bản server thực tế; không kết luận “thiếu key nghĩa là label” cho mọi bản cài. Một hệ thống mới nâng cấp còn cần kiểm tra tài nguyên đã được sync với metadata mới hay chưa. [Argo CD: hướng dẫn nâng cấp 2.14 lên 3.0](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/2.14-3.0/#use-annotation-based-tracking-by-default).

Nếu hai bản cài Argo CD cùng quản lý một cluster, tên Application giống nhau tạo thêm khả năng nhầm lẫn. Với annotation tracking, cấu hình `installationID` cung cấp dấu nhận diện bản cài; tài nguyên được quản lý có annotation `argocd.argoproj.io/installation-id`. [Argo CD: Installation ID](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/#installation-id).

```yaml
# Các field cấu hình minh họa của một bản cài
metadata:
  name: argocd-cm
  namespace: argocd-team-a
data:
  application.resourceTrackingMethod: annotation
  installationID: delivery-team-a
```

```yaml
# Metadata minh họa trên một tài nguyên sau sync
metadata:
  annotations:
    argocd.argoproj.io/installation-id: delivery-team-a
    argocd.argoproj.io/tracking-id: tracking-lab:/ConfigMap:tracking-lab/tracking-demo
```

Cần thiết kế installation ID khác nhau và ổn định cho các bản cài liên quan. ID này không phải Kubernetes RBAC, không ngăn controller có quyền ghi cố tình tác động cùng tài nguyên, và không thay thế việc phân chia phạm vi quản lý.

Ví dụ, hai Application vẫn có thể cùng khai báo ConfigMap có cùng group/kind/namespace/name. Khi đó cần loại bỏ việc khai báo trùng hoặc thiết kế bàn giao rõ ràng. `FailOnSharedResource=true` là một lớp bảo vệ riêng có thể dùng khi phù hợp; tracking method tự nó không phải khóa phân tán bảo đảm chỉ một writer. Với tài nguyên cluster-scoped, chia namespace cho các đội cũng không làm danh tính tài nguyên trở nên khác nhau.

## 7. Thực hành: kiểm tra tracking trên ConfigMap riêng

Thực hành này dùng **phương thức hiện có** của bản cài, không đổi cấu hình tracking toàn instance để phục vụ một bài học. Phần thao tác có ghi chỉ dành cho Application lab riêng và một ConfigMap không chứa thông tin bí mật.

### 7.1. Điều kiện và ba ngữ cảnh cần phân biệt

Chuẩn bị:

- Argo CD đã hoạt động và bạn có quyền xem, sync Application lab.
- Một Git repository được phép sử dụng và đường dẫn chỉ chứa manifest lab.
- Namespace đích `tracking-lab` đã được chuẩn bị riêng.
- Application `tracking-lab` nằm trong namespace quản lý Argo CD, chỉ quản lý ConfigMap của bài này; automated sync và automated prune đã tắt.
- Quyền đọc `argocd-cm` nếu bạn phụ trách vận hành bản cài. Nếu không có, nhờ người vận hành cung cấp ba giá trị liên quan; không mở rộng quyền chỉ để hoàn thành lab.

Có ba loại context:

| Biến | Ý nghĩa |
|---|---|
| `CONTROL_CONTEXT` | Kubernetes context của cluster chứa bản cài Argo CD và `argocd-cm` |
| `TARGET_CONTEXT` | Kubernetes context trỏ đúng cluster đích của Application |
| `ARGO_CONTEXT` | Context của Argo CD CLI, trỏ đúng server Argo CD |

Cluster quản lý và cluster đích có thể là một hoặc hai cluster khác nhau. Không lấy kết quả `kubectl config current-context` làm bằng chứng duy nhất rằng bạn đang đọc đúng nơi.

Các lệnh sau dùng Bash; thay giá trị ví dụ bằng tên thực tế:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-target
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd
APP=tracking-lab
TARGET_NAMESPACE=tracking-lab

kubectl config get-contexts
argocd context
argocd version --context "$ARGO_CONTEXT"
argocd app get "$APP" --context "$ARGO_CONTEXT"
```

Đối chiếu destination của Application với `TARGET_CONTEXT`, project, repository, revision và path. Dừng phần ghi nếu Application có thêm tài nguyên ngoài bài hoặc destination chưa xác nhận được. Ghi lại phiên bản **server**; phiên bản CLI không đủ để giải thích mặc định controller.

### 7.2. Đọc đúng các cấu hình liên quan

```bash
kubectl --context "$CONTROL_CONTEXT" \
  -n "$ARGO_NAMESPACE" get configmap argocd-cm \
  -o go-template='trackingMethod={{index .data "application.resourceTrackingMethod"}}{{"\n"}}instanceLabelKey={{index .data "application.instanceLabelKey"}}{{"\n"}}installationID={{index .data "installationID"}}{{"\n"}}'
```

Ghi lại đầu ra cùng phiên bản server. Giá trị rỗng hoặc không có key cần được diễn giải theo mặc định phiên bản; lỗi `Forbidden` là thiếu quyền đọc, không phải bằng chứng rằng instance dùng mặc định. Nếu không đọc được, tiếp tục quan sát metadata nhưng đánh dấu cấu hình hiệu lực là chưa được xác nhận.

Ví dụ phiếu ghi chép:

```text
Argo CD server version:
Kubernetes context chứa Argo CD:
Argo CD namespace:
Application namespace/name:
Destination cluster/namespace:
Tracking method cấu hình hoặc mặc định đã xác minh:
Instance label key:
Installation ID nếu có:
Revision dự kiến sync:
```

Không sao chép toàn bộ cấu hình chứa các phần không cần thiết vào báo cáo công khai. Bài này chỉ cần các field trên và thông tin định danh môi trường lab.

### 7.3. Manifest trong Git

Trong path chỉ dành cho Application lab, thêm `tracking-demo.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: tracking-demo
  namespace: tracking-lab
  labels:
    app.kubernetes.io/name: tracking-demo
    training.example.com/purpose: resource-tracking
data:
  message: "Inspect tracking metadata after Argo CD sync"
```

Không thêm `argocd.argoproj.io/tracking-id` hoặc instance label để giả lập kết quả. Để Argo CD ghi thông tin tracking theo cấu hình của bản cài. Label `training.example.com/purpose` chỉ giúp nhận biết bài lab.

Đưa thay đổi qua luồng Git của repository. Nếu Application đang khóa commit SHA, cần cập nhật revision theo quy trình quản lý của lab. Không dùng một commit mới trên nhánh khác rồi chờ Application đang theo SHA cũ tự nhìn thấy thay đổi.

### 7.4. Xem diff và sync

```bash
argocd app get "$APP" --refresh --context "$ARGO_CONTEXT"
argocd app diff "$APP" --context "$ARGO_CONTEXT"
```

Kỳ vọng diff chỉ liên quan ConfigMap của bài. `argocd app diff` có thể trả exit code khác 0 khi có khác biệt; đọc nội dung để phân biệt diff dự kiến với lỗi đọc repository hoặc render. Nếu có thay đổi/xóa tài nguyên khác, dừng lại để sửa phạm vi Application.

Sau khi xác nhận revision và phạm vi:

```bash
argocd app sync "$APP" --context "$ARGO_CONTEXT"
argocd app wait "$APP" --sync --timeout 120 --context "$ARGO_CONTEXT"
```

Ở bước này không bật prune, force, replace hoặc selective sync để “làm cho chạy”. Application lab đã được chuẩn bị không có automated prune. Nếu hệ thống yêu cầu những tùy chọn khác để sync một ConfigMap đơn giản, cần điều tra nguyên nhân trước.

### 7.5. Đọc tài nguyên live ở cluster đích

```bash
kubectl --context "$TARGET_CONTEXT" \
  -n "$TARGET_NAMESPACE" get configmap tracking-demo -o yaml
```

Hoặc chỉ đọc các phần cần đối chiếu:

```bash
kubectl --context "$TARGET_CONTEXT" \
  -n "$TARGET_NAMESPACE" get configmap tracking-demo \
  -o go-template='name={{.metadata.name}}{{"\n"}}namespace={{.metadata.namespace}}{{"\n"}}trackingID={{index .metadata.annotations "argocd.argoproj.io/tracking-id"}}{{"\n"}}installationID={{index .metadata.annotations "argocd.argoproj.io/installation-id"}}{{"\n"}}labels={{printf "%v" .metadata.labels}}{{"\n"}}'
```

Đối chiếu kết quả với bảng:

| Cấu hình đã xác minh | Bằng chứng chính cần có sau sync |
|---|---|
| `annotation` | Tracking annotation chỉ đúng Application và ConfigMap lab |
| `label` | Instance label ở đúng key cấu hình, giá trị tương ứng Application ngắn tên `tracking-lab` |
| `annotation+label` | Tracking annotation hợp lệ và instance label thông tin |
| Annotation tracking có `installationID` | Đối chiếu thêm installation annotation với ID bản cài |

Nếu dùng annotation, không coi việc thiếu `app.kubernetes.io/instance` là thất bại. Ngược lại, label hiện diện do chart, Git hoặc lịch sử triển khai không làm nó trở thành nguồn tracking của phương thức annotation.

Đọc lại trạng thái Application để nối bằng chứng ở hai phía:

```bash
argocd app get "$APP" --refresh --context "$ARGO_CONTEXT"
argocd app resources "$APP" --context "$ARGO_CONTEXT"
```

Kết quả mong đợi là ConfigMap đúng danh tính xuất hiện trong danh sách tài nguyên của Application, dữ liệu `message` đúng với revision đã sync, và metadata phù hợp cấu hình. `Synced` tự nó không chứng minh mọi controller khác trong cluster đã hoạt động tốt; lab này tập trung vào tracking của ConfigMap.

### 7.6. Kết thúc và ghi nhận

Báo cáo gồm phiên bản, cấu hình tracking, instance label key, installation ID nếu có, revision, danh tính ConfigMap, metadata quan sát và kết quả trạng thái Application. Nếu chưa đọc được cấu hình, ghi rõ giới hạn đó thay vì đoán method chỉ từ một ảnh chụp metadata.

Có thể giữ ConfigMap trong Git để dùng tiếp. Nếu cần dọn, kiểm tra lại đúng Application lab chỉ quản lý tài nguyên của bài, rồi xóa manifest khỏi Git và thực hiện sync/prune theo quy trình lab. Đọc danh sách tài nguyên dự kiến xóa trước thao tác. Không xóa `argocd-cm`, không đổi installation ID và không xóa Application dùng chung để dọn một ConfigMap.

## 8. Chuyển phương thức tracking là một thay đổi vận hành

Thay đổi `application.resourceTrackingMethod` trong `argocd-cm` tác động bản cài, không chỉ một Application. Ngoài cấu hình mới, còn có trạng thái metadata đã ghi lên tài nguyên ở các lần sync trước. Một thay đổi cấu hình đã được lưu không đồng nghĩa mọi tài nguyên live đã mang dấu tracking mới.

Quy trình đề xuất khi được giao chuyển đổi một môi trường:

1. **Lập danh sách phạm vi.** Ghi phiên bản, method, label key, installation ID, Application liên quan, sync policy và công cụ nào đọc instance label.
2. **Kiểm tra phụ thuộc.** Tìm chart, selector, dashboard, policy hoặc script đang dựa vào key/value cũ. Chú ý tài nguyên do operator sao chép hoặc sinh thêm.
3. **Xử lý khai báo trùng.** Hai Application cùng khai báo một danh tính tài nguyên cần có quyết định chủ quản; đổi tracking không giải quyết được mâu thuẫn mong muốn.
4. **Chuẩn bị canary ở bản cài cô lập hoặc phạm vi vận hành được kiểm soát.** Chụp danh sách tài nguyên và metadata trước thay đổi, giữ thông tin revision và các chính sách xóa.
5. **Đổi cấu hình qua nguồn quản lý chính thức.** Nếu Argo CD tự quản lý cấu hình của mình, sửa đúng manifest hoặc values trong Git để tránh controller ghi đè thao tác tay.
6. **Sync các Application cần chuyển metadata.** Kiểm tra cả tài nguyên đang `Synced`; đừng chỉ chờ một commit sửa workload mới kích hoạt.
7. **Đối chiếu trước khi cho phép xóa.** So sánh danh sách mong muốn, tài nguyên live và ownership đã được xác nhận. Điều tra tài nguyên biến mất khỏi cây hoặc thành orphan.
8. **Mở rộng và theo dõi.** Ghi lại kết quả, cảnh báo, thay đổi selector và các ngoại lệ còn cần xử lý.

Hướng dẫn nâng cấp 3.0 nêu một tình huống đáng chú ý: nếu lần sync đầu sau khi chuyển từ label sang annotation đồng thời bỏ tài nguyên khỏi desired state, tài nguyên đó có thể chưa được nhận diện để xóa. Application có `ApplyOutOfSyncOnly=true` cũng cần chú ý vì resource đang đồng bộ có thể chưa được cập nhật metadata; cần thực hiện sync đầy đủ theo hướng dẫn đúng phiên bản. [Argo CD: migration sang annotation tracking](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/2.14-3.0/#use-annotation-based-tracking-by-default).

Vì thế, nên tách lượt ghi metadata mới khỏi lượt loại bỏ tài nguyên khỏi Git trong kế hoạch chuyển đổi. Đây là cách làm cho bằng chứng dễ kiểm tra: xác nhận tài nguyên còn tồn tại và đã được nhận diện đúng trước khi yêu cầu prune ở một thay đổi sau.

### Rollback cấu hình cần kiểm tra lại metadata

Đổi ConfigMap về method cũ có thể là một phần khôi phục, nhưng chưa đủ chứng minh các tài nguyên đã trở lại trạng thái trước chuyển đổi. Cần xem lại Application nào đã sync, metadata nào đang có, label/selector có thay đổi không và có tài nguyên nào đã bị xóa hay trở thành orphan.

Nếu đã prune hoặc sửa dữ liệu ứng dụng, đổi tracking method không phục hồi tài nguyên hay dữ liệu đó. Giữ bản ghi danh tính, revision và phương án khôi phục phù hợp loại tài nguyên. Không xóa hàng loạt tracking annotations hoặc labels để “reset” trước khi xác định tác động.

## 9. Chẩn đoán từ triệu chứng đến bằng chứng

| Triệu chứng | Điều cần kiểm tra trước | Hướng xử lý |
|---|---|---|
| Có instance label nhưng tài nguyên không được gắn với Application như mong đợi | Method hiệu lực có dùng label không? Có custom key không? | Đối chiếu cấu hình, version, annotation và lần sync gần nhất |
| Sau đổi method, có tài nguyên trở thành orphan | Tài nguyên đã được sync để ghi metadata mới chưa? Có `ApplyOutOfSyncOnly` không? | Xác minh inventory, thực hiện chuyển metadata có kiểm soát; không prune mù |
| `annotation+label` nhưng instance label khác mong đợi | Giá trị có bị rút gọn, bị chart/operator ghi lại hoặc dùng custom key? | Dùng annotation để xác minh tracking, rồi điều tra riêng phụ thuộc label |
| Sync lỗi vì label không hợp lệ | Độ dài, ký tự, tên Application, phiên bản xử lý label | Chọn quy ước tên hợp lệ hoặc kế hoạch annotation tracking |
| Tracking annotation chỉ namespace khác | Có công cụ sao chép tài nguyên hoặc chuỗi metadata cũ? | Đọc nguồn sao chép và nhận diện đối tượng; không tự sửa chuỗi để nhận quyền quản lý |
| Hai bản cài có Application cùng tên | Installation ID, method và phạm vi quản lý của từng bản cài | Thiết kế ID/phạm vi rõ ràng, loại bỏ việc cùng khai báo một tài nguyên |
| Service không có endpoint sau đổi cấu hình | Selector của Service, labels trên Pod template/live, Helm release name | Xử lý sự không khớp selector trong nguồn manifest, không quy toàn bộ cho tracking |
| Người dùng sửa được tracking metadata của tài nguyên khác | Kubernetes RBAC và phạm vi credentials | Sửa mô hình quyền; tracking metadata không phải cơ chế phân quyền |

Một chuỗi điều tra tốt bắt đầu bằng bản cài và Application cụ thể, đi qua desired manifest ở revision xác định, rồi mới đến tài nguyên live đúng cluster. Đọc label đơn lẻ trên một đối tượng thiếu ngữ cảnh sẽ bỏ qua các lớp cần thiết để kết luận.

## 10. Tự kiểm tra hiểu biết

**1. Có thể lọc theo `app.kubernetes.io/instance=tracking-lab` để kết luận toàn bộ kết quả đều là tài nguyên Argo CD sẽ prune không?**

Không. Cần biết method, label key và Application đang xét. Label có thể là thông tin bổ sung hoặc do công cụ khác ghi. Prune còn phụ thuộc desired state và các chính sách xóa, không chỉ một truy vấn label.

**2. Với `annotation+label`, nếu label và annotation biểu diễn hai tên Application khác nhau, nên tin trường nào để giải thích tracking?**

Annotation là nguồn tracking của phương thức này. Tuy nhiên, vẫn cần điều tra vì sao label khác: đó có thể là dấu hiệu công cụ khác ghi metadata hoặc một chuyển đổi chưa hoàn chỉnh, và label có thể đang được selector hoặc công cụ quan sát sử dụng.

**3. Chuyển sang annotation có sửa lỗi quyền xóa ConfigMap không?**

Không. Tracking giúp liên hệ tài nguyên với Application. Kubernetes kiểm tra quyền API riêng; cần đọc lỗi quyền và credentials của cluster đích.

**4. Tại sao không nên xóa một manifest trong cùng lượt sync đầu chuyển từ label sang annotation?**

Tài nguyên bị bỏ khỏi desired state có thể chưa được ghi nhận bằng metadata mới. Một lượt xác nhận đầy đủ trước giúp tránh nhầm lẫn giữa chuyển tracking và chủ đích xóa.

**5. Có cần gắn thủ công tracking annotation cho từng Pod do Deployment sinh ra không?**

Không áp dụng cách làm đó trong quy trình này. Phải hiểu tài nguyên Git quản lý trực tiếp và các quan hệ controller/dependent. Cây tài nguyên, owner references và tracking giải thích những quan hệ khác nhau.

**6. Vì sao bài lab không yêu cầu lần lượt patch cả ba method trên bản cài dùng chung?**

Đó là thay đổi cấu hình toàn instance, trong khi mục tiêu lab là đọc và đối chiếu bằng chứng trên tài nguyên riêng. Nếu cần so sánh thực nghiệm cả ba, chuẩn bị bản cài Argo CD cô lập, lặp lại cùng ConfigMap và ghi rõ cấu hình/metadata sau mỗi lượt sync.

Khi chọn phương thức, hãy quyết định rõ nguồn tracking, ai còn dùng instance label, phạm vi bản cài và cách chuyển metadata. Một lựa chọn tốt cần giữ được tính nhất quán giữa cấu hình Argo CD, manifest trong Git và đối tượng live trong các lần sync sau.