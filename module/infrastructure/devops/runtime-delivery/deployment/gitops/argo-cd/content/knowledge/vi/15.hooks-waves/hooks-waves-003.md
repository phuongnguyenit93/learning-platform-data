# Sắp xếp tài nguyên bằng sync-wave annotation

Sync wave chia những resource của một lần triển khai thành các nhóm có thứ tự. Annotation này giúp thể hiện rằng một nhóm cấu hình hoặc workload cần được xử lý trước nhóm khác, đồng thời cho người vận hành một vị trí rõ ràng để tìm khi operation đang chờ.

Một kế hoạch wave hữu ích phải mô tả được dependency và điều kiện chuyển bước. Chỉ gán số cho mọi file chưa tạo ra một quy trình triển khai đáng tin cậy.

Bài học thuộc chương **Hooks và waves** của module **DEVOPS_ARGO_CD**, tập trung vào thiết kế, khai báo và kiểm chứng thứ tự resource trong một Application Kubernetes được Argo CD phân phối theo GitOps.

## 1. Xác định dependency trước khi chọn số

Giả sử một ứng dụng có cấu hình, API và một thành phần phụ thuộc API. Có thể bắt đầu bằng sơ đồ nhu cầu:

```mermaid
flowchart LR
    A[Cấu hình nền] --> B[API và điều kiện rollout]
    B --> C[Thành phần cần API sẵn sàng]
```

Sau đó đặt câu hỏi cho từng mũi tên:

| Nhóm sau | Cần điều gì từ nhóm trước? | Bằng chứng nào đủ? |
|---|---|---|
| API | Cấu hình được cung cấp đúng tên/giá trị | Resource cấu hình có mặt, workload tham chiếu đúng |
| Thành phần phụ thuộc | API sẵn sàng theo hợp đồng | Readiness/health hoặc kiểm tra phù hợp |
| Công việc sau triển khai | Bản phát hành đã đạt tiêu chí | Kết quả kiểm tra xác định |

Nếu API chỉ cần tự retry kết nối trong thời gian khởi động, có thể không cần chia thành nhiều wave. Nếu có bước thật sự phải đợi, cần xác định dấu hiệu đợi thay vì chọn một số lớn hơn.

### Một wave cho một ranh giới có ý nghĩa

Đừng tạo wave riêng cho từng object chỉ để danh sách có thứ tự tuyệt đối. Cách đó làm kế hoạch dài, tăng chi phí chuyển nhóm và che mất những bước quan trọng.

Các resource độc lập có thể nằm cùng nhóm. Những nhóm cần chờ phải có lý do để người khác giải thích được từ manifest và tài liệu vận hành.

## 2. Cú pháp annotation và giá trị mặc định

Ví dụ ConfigMap ở wave -10:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
data:
  environment: staging
```

Annotation nằm trên metadata của resource mà Argo CD xử lý. Giá trị là số nguyên được biểu diễn dưới dạng chuỗi.

| Giá trị | Ý nghĩa trong cùng giai đoạn |
|---|---|
| `"-20"` | Trước `"-10"` |
| `"-10"` | Trước `"0"` |
| `"0"` | Nhóm mặc định thông thường |
| `"10"` | Sau `"0"` |
| `"20"` | Sau `"10"` |

Resource và hook thông thường không gán wave sẽ ở wave 0. Những số không cần liên tiếp; khoảng trống cho phép thêm nhóm sau này. Wave 20 không có nghĩa chờ 20 giây. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Với nguồn có Helm hooks/weights, cần kiểm tra mapping và kết quả cuối. Cơ chế đọc wave có xử lý annotation số nguyên và đường đọc trọng số liên quan. [Đọc sync wave](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/syncwaves/waves.go).

### Tránh các giá trị khó hiểu

Không dùng `first`, `1.5` hoặc chuỗi có ý nghĩa thời gian như `10s`. Khai báo số nguyên rõ ràng và đọc lại manifest sau render.

Để giá trị annotation trong dấu nháy cũng giúp tránh nhầm kiểu dữ liệu khi công cụ YAML xử lý đầu vào.

## 3. Wave là một phần của thứ tự, không phải toàn bộ thứ tự

Mô hình sắp xếp danh nghĩa:

```text
phase → wave → kind → name
```

Wave nhỏ được xét trước trong cùng phase. Resource thường thuộc Sync; một PreSync hook vẫn ở trước phần Sync dù wave của nó lớn hơn về số học.

Sau phase và wave, engine sắp xếp theo loại và tên, đồng thời có xử lý dependency đặc biệt như Namespace hoặc CRD. Không dùng kind/name làm hợp đồng rằng resource đầu đã sẵn sàng phục vụ resource sau. [Sắp xếp task và dependency](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_tasks.go).

Ví dụ:

| Resource | Phase | Wave |
|---|---|---|
| Job chuẩn bị | PreSync | 50 |
| ConfigMap | Sync | -20 |
| Deployment | Sync | 0 |
| Job kiểm tra | PostSync | -50 |

Thứ tự phase vẫn có ý nghĩa trước khi so wave. Không hạ wave ConfigMap để cố cung cấp một dependency cho PreSync nếu dependency ấy vẫn nằm trong Sync.

### Cùng wave không bảo đảm đợi từng object

Nếu Service, Deployment và Job cùng wave 0, tên `a-service` và `z-job` không chứng minh Job chỉ chạy khi endpoint đã có backend sẵn sàng.

Mỗi resource có controller và tiến trình riêng. Khi cần một nhóm đợi nhóm khác, thể hiện ranh giới đó bằng wave/phase phù hợp và điều kiện sẵn sàng có thể quan sát.

## 4. Chuyển wave gắn với trạng thái cần xử lý

Argo CD không coi apply là một dãy yêu cầu ghi API rồi bỏ qua kết quả. Với kế hoạch nhiều bước, trạng thái của những task trước ảnh hưởng việc tiến tới nhóm sau.

Một cách đọc khi operation đang chạy:

```text
Nhóm trước chưa được áp dụng → điều tra apply/permission/schema
Nhóm trước đã apply, còn chờ → điều tra health hoặc công việc đang chạy
Nhóm trước thất bại         → đọc nguyên nhân trước khi xét nhóm sau
```

Trong sync engine, task có thể được cập nhật theo health hoặc kết quả hook trước khi tiếp tục. Resource không có phép đánh giá health không cung cấp cùng kiểu gate như Deployment hoặc Job. [Vòng xử lý sync task](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

### Chọn tín hiệu phù hợp với dependency

| Loại bước trước | Tín hiệu cần hiểu |
|---|---|
| Deployment | Rollout/availability theo health được đánh giá |
| Job | Công việc có hoàn tất hoặc thất bại không? |
| Custom resource | Status/conditions và health check của loại đó |
| ConfigMap/Secret | Object có mặt không đồng nghĩa một hệ thống ngoài đã dùng nó |
| Service | Có object không tự chứng minh mọi request nghiệp vụ đã đạt |

Một custom resource thể hiện Ready quá sớm có thể làm quy trình đi tiếp trước thời điểm mong muốn. Một health check luôn Progressing lại có thể làm nhóm sau không được xử lý.

Cần kiểm tra hợp đồng health của controller đang dùng. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

## 5. Quy ước số nên thể hiện nhóm trách nhiệm

Ví dụ một quy ước cho một Application cụ thể:

| Wave | Nhóm | Lý do |
|---|---|---|
| -20 | Cấu hình nền được app quản lý | Cấp đầu vào cần thiết |
| -10 | Một thành phần nền có điều kiện Ready rõ | Những resource sau cần nó |
| 0 | Workload chính | Mốc rollout chính |
| 10 | Resource phụ thuộc sau rollout | Có dependency đã mô tả |

Đây là gợi ý tổ chức, không phải bảng wave chuẩn của Argo CD. Nhóm khác có thể chọn 0, 1, 2 hoặc một sơ đồ khác nếu dễ hiểu hơn.

Trong review, nên có câu giải thích cho mỗi ranh giới:

```text
“Wave 10 phải chờ Deployment ở wave 0 vì thành phần này chỉ khởi động
khi API đã đáp ứng điều kiện sẵn sàng được định nghĩa”.
```

Câu giải thích phải khớp cơ chế thật. Nếu chỉ đặt readiness giả luôn thành công, ranh giới wave không chứng minh dependency nghiệp vụ đã đạt.

### Tránh một chuỗi dependency vòng

Ví dụ:

```text
Deployment wave 0 chỉ Ready khi ConfigMap wave 10 được tạo
ConfigMap wave 10 chờ Deployment wave 0 Ready
```

Đây là một kế hoạch không thể tự tiến lên theo ý định. Sửa dependency hoặc nhóm resource, không tăng wave của ConfigMap từ 10 lên 100.

## 6. Đặt annotation ở resource được quản lý trực tiếp

Đối với Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  # Cấu hình Deployment đầy đủ của ứng dụng
```

Nếu đặt annotation chỉ trong `spec.template.metadata.annotations`, annotation đó thuộc Pod template, chưa xác định wave của Deployment mà Argo CD trực tiếp apply.

Đối với một custom resource, wave được đặt trên metadata của custom resource. Những resource con do operator tạo không tự trở thành những task có wave độc lập trong Application.

### Thứ tự file không thay annotation

```text
00-config.yaml
10-deployment.yaml
20-other.yaml
```

Tên file giúp con người đọc repository, nhưng không phải kế hoạch dependency được engine thực thi theo thứ tự đọc thư mục.

Tương tự, vị trí tài liệu trong một file YAML nhiều document không biểu đạt điều kiện chờ giữa những resource đó.

## 7. Khi Helm hoặc Kustomize sinh manifest

Mục tiêu là annotation có mặt đúng trên resource cuối. Ví dụ một template Helm:

```yaml
metadata:
  name: catalog-api
  annotations:
    argocd.argoproj.io/sync-wave: {{ .Values.delivery.wave | quote }}
```

Values minh họa:

```yaml
delivery:
  wave: "0"
```

Kiểm tra không có chart logic hoặc override khác làm thay đổi giá trị.

Ví dụ patch Kustomize nhắm đúng resource:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
patches:
  - target:
      group: apps
      version: v1
      kind: Deployment
      name: catalog-api
    patch: |-
      - op: add
        path: /metadata/annotations
        value:
          argocd.argoproj.io/sync-wave: "0"
```

Patch minh họa giả định Deployment chưa có annotations cần giữ ở đường dẫn đó. Nếu đã có annotations, bổ sung đúng key bằng kỹ thuật phù hợp để tránh thay toàn bộ map ngoài ý định.

### Không gán wave chung rồi mất phân nhóm

Nếu cấu hình generator/common annotations áp dụng cùng wave cho mọi resource, các nhóm riêng có thể bị đưa về cùng số. Review manifest cuối thay vì chỉ xem một patch định tạo khác biệt.

Những công cụ render và options cần khớp môi trường Argo CD. [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/), [Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

## 8. Giữ đúng phạm vi Application và operation

Wave điều phối những task trong scope đang thực thi. Nó không tạo một đồng hồ chung cho mọi Application của cluster.

```text
App A / wave 0
App B / wave 10
```

Hai số trên không làm App B tự chờ App A. Nếu có lớp cha quản lý Application con, phải xác định cha đang thấy resource và health nào, cùng cơ chế điều phối liên quan.

### Chọn subset có thể bỏ bước cần thiết

Một selective sync theo resource có thể chỉ tác động phần được chọn, đồng thời có semantics riêng với hooks/history. Không coi nó là cách chạy cùng kế hoạch toàn Application nhưng bỏ những việc “không quan trọng”. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

Nếu dùng một tùy chọn lọc apply theo diff, số task apply cũng có thể khác so với một lượt reapply mọi object. Khi điều tra thứ tự, ghi rõ options và resource scope của operation.

### Thêm wave không tự bắt đầu một operation

Một annotation mới là thay đổi cấu hình. Nó cần đi tới manifest/đường triển khai hiệu lực và operation phù hợp để thể hiện tác dụng.

Đừng coi một dòng YAML đã được lưu local là bằng chứng thứ tự live đã được thay đổi. Đọc revision cùng operation đã thực thi sau đó.

## 9. Xem xét cả thứ tự thu hồi tài nguyên

Kế hoạch apply tăng wave theo nhóm không có nghĩa prune cũng xóa theo chiều tăng. Tài liệu Argo CD nêu thứ tự wave khi prune được đảo lại, resource wave cao được xử lý xóa trước wave thấp trong phạm vi tương ứng.

Ví dụ thiết kế dependency:

```text
Cấu hình nền wave -10 → workload wave 0 → consumer wave 10
```

Khi thu hồi, cần đánh giá để consumer được xử lý trước thành phần nó cần. Vẫn phải kiểm tra phạm vi prune, options, finalizer và tài nguyên ngoài Application.

### Wave không phải quyền xóa

Cho phép pruning là quyết định riêng. Không bật prune chỉ để quan sát annotation và không suy wave âm khiến resource được giữ lại.

Nếu kế hoạch có Namespace, PVC hoặc custom resource quản lý tài sản ngoài cluster, tác động xóa cần được mô tả cụ thể. Việc chọn thứ tự không thay khả năng phục hồi dữ liệu.

## 10. Kiểm tra kế hoạch trước lần sync

Một bảng review ngắn:

| Câu hỏi | Bằng chứng |
|---|---|
| Resource nào có wave riêng? | Manifest sau render |
| Tất cả cùng phase hay có hooks? | Annotation hook trên resource |
| Ranh giới dependency là gì? | Mô tả nhu cầu và điều kiện Ready/Complete |
| Dependency đã tồn tại đúng phiên bản chưa? | Live, nguồn cấp và revision |
| Có resource ở namespace khác không? | Danh tính đầy đủ sau render |
| Có vòng chờ không? | Sơ đồ dependency |
| Operation sẽ chạy scope nào? | Yêu cầu sync và options |
| Có prune hoặc lifecycle cần xem thêm không? | Danh sách ứng viên xóa |

Các thao tác đọc:

```bash
argocd app manifests wave-order-lab
argocd app diff wave-order-lab
argocd app get wave-order-lab --refresh --show-operation
```

Nếu cần cố định nguồn, sử dụng revision tương ứng khi xem manifest/diff và khi yêu cầu sync. Với nhiều nguồn, giữ đầy đủ bộ revision và quan hệ của chúng với từng source.

## 11. Lab: wave sau chờ Deployment sẵn sàng

Lab dùng namespace `gitops-wave-order-lab` đã tồn tại, repository riêng và Application chưa từng triển khai những tên resource dưới đây. Mục tiêu là quan sát gate bằng readiness, không kiểm tra một dịch vụ nghiệp vụ thật.

### 11.1. ConfigMap wave -10

Trong path `labs/wave-order`, tạo ConfigMap đầu vào:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: wave-gate
  namespace: gitops-wave-order-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
data:
  gate: closed
```

### 11.2. Deployment wave 0

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: wave-worker
  namespace: gitops-wave-order-lab
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  replicas: 1
  progressDeadlineSeconds: 300
  selector:
    matchLabels:
      app: wave-worker
  template:
    metadata:
      labels:
        app: wave-worker
    spec:
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: busybox:stable
          command: ["sh", "-c", "while true; do sleep 3600; done"]
          readinessProbe:
            exec:
              command:
                - sh
                - -c
                - test "$(cat /etc/wave-demo/gate)" = open
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 1
          volumeMounts:
            - name: gate-config
              mountPath: /etc/wave-demo
              readOnly: true
      volumes:
        - name: gate-config
          configMap:
            name: wave-gate
```

Probe giả lập chỉ thành công khi file gate chứa `open`. Kubernetes dùng readiness để biểu đạt Pod có sẵn sàng nhận traffic theo cấu hình probe hay không; trong bài, nó là tín hiệu điều khiển một tình huống lab. [Readiness Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Thay image bằng artifact được phép và những cấu hình Pod bắt buộc của môi trường. Không dùng probe kiểm tra file này làm mẫu tiêu chí nghiệp vụ cho ứng dụng production.

### 11.3. ConfigMap wave 10

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: wave-after
  namespace: gitops-wave-order-lab
  annotations:
    argocd.argoproj.io/sync-wave: "10"
data:
  stage: after-worker-ready
```

Resource này chỉ đánh dấu việc wave sau được xử lý. Nó không làm Deployment ready và không được dùng làm dependency ngược của Deployment.

### 11.4. Application một nguồn, chưa bật automated sync

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: wave-order-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/wave-order
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-wave-order-lab
```

Thay repository bằng nguồn thật, kiểm tra project/quyền và tạo Application theo quy trình lab. Commit/push, ghi SHA A của cấu hình gate closed.

### 11.5. Quan sát điểm chờ

Review rồi gửi sync ở A:

```bash
argocd app diff wave-order-lab --revision REPLACE_WITH_SHA_A
argocd app sync wave-order-lab --revision REPLACE_WITH_SHA_A --async
argocd app get wave-order-lab --show-operation
kubectl get configmap wave-gate -n gitops-wave-order-lab -o yaml
kubectl get deployment wave-worker -n gitops-wave-order-lab
kubectl get pods -n gitops-wave-order-lab -l app=wave-worker
kubectl get configmap wave-after -n gitops-wave-order-lab
```

Trong lần đầu của lab, cần xác minh:

- wave-gate đã có mặt ở wave -10.
- Deployment đã được xử lý ở wave 0 nhưng Pod chưa Ready theo probe.
- wave-after ở wave 10 chưa được tạo khi bước trước còn chờ.
- Message operation giải thích việc chờ thay vì báo resource sau bị mất ngẫu nhiên.

Nếu Deployment còn lỗi image, scheduling hoặc volume, giải quyết/ghi nhận nguyên nhân đó trước. Để chứng minh gate của lab, Pod cần tới được trạng thái có container chạy nhưng readiness chưa đạt vì file đang closed.

Nếu chờ lâu, deadline rollout có thể làm Deployment bị đánh giá lỗi; điều này không tự đưa wave sau tiến lên.

### 11.6. Sửa desired rồi thực hiện một lượt mới

Thu bằng chứng điểm chờ trước khi thay đổi. Nếu operation A vẫn hoạt động, yêu cầu kết thúc nó theo quy trình lab:

```bash
argocd app terminate-op wave-order-lab
argocd app get wave-order-lab --show-operation
```

Đọc lại cho tới khi operation đã kết thúc; không coi việc lệnh terminate-op trả về là bằng chứng mọi controller Kubernetes đã dừng. Lệnh điều khiển operation Argo CD, không hoàn tác Deployment đã được áp dụng. [argocd app terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

Sửa nguồn ConfigMap trong Git:

```diff
 data:
-  gate: closed
+  gate: open
```

Commit/push thành SHA B, rồi review và sync lượt mới:

```bash
argocd app diff wave-order-lab --revision REPLACE_WITH_SHA_B
argocd app sync wave-order-lab --revision REPLACE_WITH_SHA_B --async
argocd app get wave-order-lab --show-operation
kubectl get deployment wave-worker -n gitops-wave-order-lab
kubectl get configmap wave-after -n gitops-wave-order-lab -o yaml
```

ConfigMap được mount dạng volume có cơ chế cập nhật tới Pod theo thời gian; không dùng subPath trong ví dụ này. Vì vậy, có độ trễ trước khi file và lần probe tiếp theo phản ánh giá trị mới. [ConfigMaps mounted as volumes](https://kubernetes.io/docs/concepts/configuration/configmap/).

Đối chiếu revision B, giá trị gate open, Pod Ready, Deployment health và việc wave-after được tạo. Đọc kết quả operation cuối; đừng chỉ dựa vào sự có mặt của ConfigMap wave 10.

### 11.7. Ghi lại kết luận từ hai lượt

```text
Lượt A: wave -10 xử lý, wave 0 chờ readiness, wave 10 chưa tiến tới.
Lượt B: desired sửa gate, workload đạt điều kiện, wave 10 được xử lý.
```

Cần có thời điểm và revision đi kèm. Một object còn tồn tại từ lượt cũ không tự chứng minh wave tương ứng đã được thực hiện trong lượt mới.

## 12. Điều tra khi thứ tự không giống dự đoán

| Quan sát | Kiểm tra trước |
|---|---|
| Wave âm vẫn sau một Job khác | Có khác phase hook không? |
| Mọi resource trông cùng wave | Render có ghi đè bằng common annotations không? |
| Deployment annotation đúng nhưng Pod annotation khác | Đang đọc resource cha hay Pod template? |
| Resource wave sau chưa xuất hiện | Resource trước đang chờ health hay đã lỗi? |
| Đổi số không giải quyết | Dependency có vòng chờ hoặc health sai không? |
| Hai app không chờ nhau | Có nằm cùng operation/lớp điều phối không? |
| Resource có mặt nhưng bản mới chưa tới | Nó được tạo từ lượt nào, revision/data là gì? |
| Sync subset bỏ qua bước chuẩn bị | Scope và hook semantics đã thay đổi chưa? |
| Một custom resource không giữ gate | Health check có thể hiện trạng thái cần đợi không? |
| Xóa không theo chiều apply | Đang quan sát prune và propagation như thế nào? |

Khi điều tra, tìm nhóm đầu tiên chưa đạt mục tiêu. Những resource phía sau có thể không lỗi riêng; chúng chỉ chưa đến lượt được xử lý.

### Bằng chứng hữu ích

```bash
kubectl describe deployment wave-worker -n gitops-wave-order-lab
kubectl describe pod -n gitops-wave-order-lab -l app=wave-worker
kubectl get events -n gitops-wave-order-lab --sort-by=.metadata.creationTimestamp
argocd app get wave-order-lab -o yaml
```

Đọc message cùng danh tính đầy đủ group/kind/namespace/name. Đừng kết luận chỉ từ vị trí một dòng trên màn hình.

## 13. Thay đổi kế hoạch wave có truy vết

Một PR điều chỉnh wave nên nêu dependency mới và hành vi sau thay đổi:

```text
Trước: consumer được triển khai cùng nhóm với API nên có thể khởi động
khi API chưa đạt điều kiện sẵn sàng.
Sau: consumer ở wave 10, API ở wave 0 với health đã xác minh.
```

Kèm bằng chứng phù hợp: manifest cuối, mốc chờ, kết quả rollout và tác động khi thất bại. Nếu chuyển nhiều resource cùng lúc, tách rõ ý định thay đổi thứ tự với thay đổi nội dung workload.

Khi rollback kế hoạch, cũng phải xét những resource đã áp dụng. Một số wave được đổi về giá trị trước không tự hoàn tác dữ liệu, job đã chạy hoặc yêu cầu xóa đã gửi.

## 14. Kết quả cần đạt khi dùng sync-wave

Bạn nên chỉ ra được lý do mỗi nhóm ở vị trí đó, điều kiện cho phép nhóm tiếp theo bắt đầu và bằng chứng resource đã được xử lý trong đúng revision/operation.

Sync-wave hữu ích khi nó thể hiện những ranh giới dependency có thể quan sát. Kết hợp annotation đúng chỗ, health đáng tin cậy và scope triển khai rõ ràng giúp thứ tự phân phối Kubernetes trở thành một phần có thể review và vận hành trong GitOps.