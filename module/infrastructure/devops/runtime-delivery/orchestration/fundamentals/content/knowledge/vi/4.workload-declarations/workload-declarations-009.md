# Truy vết phiên bản khai báo đến workload thực sự đang chạy

Một bản khai báo workload trong Git chỉ mô tả điều đội ngũ muốn triển khai. Để biết cluster đang chạy đúng phiên bản nào, cần lần theo toàn bộ chuỗi từ mã nguồn và artifact build, qua manifest đã render và đối tượng trong Kubernetes API, đến ReplicaSet, Pod và image mà container runtime thực sự sử dụng.

Chuỗi này có nhiều loại phiên bản khác nhau. Git commit xác định trạng thái mã nguồn; tag hoặc digest xác định image; Helm release revision xác định lần cập nhật release; Deployment revision xác định một lần thay đổi Pod template; còn generation và resourceVersion thuộc cơ chế quản lý đối tượng của Kubernetes. Nếu dùng lẫn các giá trị này, người vận hành có thể kết luận sai rằng cluster đã chạy bản khai báo mới trong khi Pod vẫn dùng image cũ.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, khả năng truy vết này giúp người học hiểu quan hệ giữa khai báo workload, trạng thái mong muốn và trạng thái thực tế trên cluster; đồng thời hỗ trợ kiểm tra rollout, phát hiện drift và chẩn đoán sự cố phát hành.

## 1. Chuỗi truy vết từ mã nguồn đến container

Một quy trình triển khai thường có các lớp sau:

1. **Mã nguồn và Git commit:** xác định thay đổi code, cấu hình triển khai và lịch sử review.
2. **Build artifact:** pipeline tạo image, gắn tag và digest, đồng thời có thể ghi metadata về commit, build ID và thời điểm build.
3. **Manifest đầu vào:** file YAML hoặc template mô tả workload. Manifest có thể được xử lý qua Helm, Kustomize hoặc công cụ render khác.
4. **Đối tượng live trong Kubernetes API:** trạng thái khai báo sau khi manifest được áp dụng, admission policy và defaulting của API server.
5. **Deployment và ReplicaSet:** Deployment controller tạo hoặc cập nhật ReplicaSet để thực hiện Pod template tương ứng với một revision.
6. **Pod và container:** ReplicaSet tạo Pod; kubelet cùng container runtime khởi chạy container trên node.
7. **Trạng thái runtime:** Pod, container status, imageID, số lần restart và trạng thái readiness cho biết workload đang hoạt động ra sao.

~~~mermaid
flowchart TD
    A["Git commit và mã nguồn"] --> B["CI build image"]
    B --> C["Image tag và digest"]
    A --> D["Manifest nguồn"]
    C --> D
    D --> E["Render Helm / Kustomize"]
    E --> F["Kubernetes API: Deployment"]
    F --> G["Deployment revision"]
    G --> H["ReplicaSet"]
    H --> I["Pod"]
    I --> J["Container runtime và imageID"]
    J --> K["Trạng thái thực tế trên node"]
~~~

Mỗi lớp trả lời một câu hỏi khác nhau:

| Lớp | Câu hỏi cần trả lời | Dữ liệu nên lưu hoặc kiểm tra |
|---|---|---|
| Source | Thay đổi đến từ commit nào? | Repository, commit SHA, pull request hoặc tag nguồn. |
| Build | Image được tạo từ lần build nào? | Build ID, image tag, image digest, OCI labels và kết quả pipeline. |
| Render | Pipeline định gửi cấu hình nào lên cluster? | Manifest sau khi render, values hoặc overlays đã dùng. |
| API object | Cluster đang lưu cấu hình mong muốn nào? | Deployment spec, metadata, generation và annotations. |
| Rollout | Deployment đang ở revision nào? | ReplicaSet, revision annotation và Pod template. |
| Pod | Pod được tạo từ ReplicaSet nào? | Owner reference, labels, template và trạng thái Pod. |
| Runtime | Container đang dùng image nào? | Container image, imageID, node, state và restart count. |

Không phải mọi hệ thống đều lưu sẵn mối liên hệ giữa tất cả các lớp. Nếu pipeline không ghi commit SHA hoặc build ID vào metadata, Kubernetes không thể tự suy ra image được build từ commit nào. Truy vết đáng tin cậy cần được thiết kế từ đầu trong quy trình build và deploy.

## 2. Phân biệt các loại phiên bản trong Kubernetes và quy trình phát hành

Một số trường có tên hoặc ý nghĩa gần nhau nhưng phục vụ mục đích khác nhau.

### 2.1. Git commit và image tag/digest

Git commit SHA xác định một snapshot của repository. Nó giúp trả lời thay đổi code hoặc manifest xuất phát từ đâu. Một commit có thể tạo ra nhiều image cho các kiến trúc hoặc thành phần khác nhau; ngược lại, một image có thể được dùng bởi nhiều lần triển khai.

Image tag như **1.4.2**, **staging** hoặc **latest** là tên tham chiếu dễ đọc. Tag có thể được cập nhật để trỏ đến image khác, tùy chính sách registry. Vì vậy, chỉ nhìn tag trong Deployment chưa đủ chứng minh byte image đang chạy là bản build nào.

Image digest là định danh nội dung theo hàm băm, thường có dạng **sha256:...**. Khi khai báo image bằng digest, tham chiếu chỉ đến nội dung tương ứng với digest đó. Đây là cách đáng tin cậy hơn để cố định artifact triển khai:

~~~yaml
containers:
  - name: api
    image: "registry.example.com/catalog-api@sha256:<64-hex-digest>"
~~~

Giá trị trong dấu ngoặc nhọn là chỗ giữ chỗ; khi triển khai phải thay bằng digest thực do registry hoặc pipeline cung cấp. Nếu dùng image đa kiến trúc, digest trong manifest có thể là digest của manifest list/index, trong khi runtime báo digest của manifest dành cho kiến trúc node. Khi so sánh cần tính đến cách registry và runtime phân giải image đa kiến trúc.

Một image tag bất biến theo chính sách registry cũng hữu ích, nhưng digest vẫn là bằng chứng định danh artifact trực tiếp hơn. Tag thuận tiện cho con người; digest thích hợp để xác nhận chính xác nội dung.

### 2.2. Deployment revision

Deployment controller tạo ReplicaSet để quản lý các Pod. Khi Pod template trong Deployment thay đổi, controller thường tạo ReplicaSet mới và ghi nhận một revision cho lần rollout đó. Annotation **deployment.kubernetes.io/revision** trên ReplicaSet thể hiện số revision tương ứng.

Có thể xem lịch sử rollout bằng:

~~~bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production --revision=4
~~~

Revision giúp phân biệt các phiên bản Pod template do Deployment quản lý. Nó không phải Git commit SHA, image tag, Helm revision hay số lần mọi thuộc tính Deployment được sửa. Ví dụ, thay đổi số replica có thể không tạo revision mới vì Pod template không đổi.

Lịch sử revision cũng có giới hạn. Deployment giữ ReplicaSet cũ theo cấu hình **revisionHistoryLimit**; khi ReplicaSet cũ bị dọn, chi tiết revision tương ứng có thể không còn để xem hoặc rollback. Vì vậy, revision trong cluster không thay thế lịch sử phát hành được lưu ở hệ thống quản lý mã nguồn và pipeline.

### 2.3. metadata.generation

Với đối tượng Kubernetes có hỗ trợ generation, **metadata.generation** tăng khi phần spec được thay đổi. Giá trị này thể hiện thế hệ cấu hình mong muốn của đối tượng.

Controller có thể ghi **status.observedGeneration** để cho biết nó đã quan sát và xử lý đến generation nào. Nếu generation lớn hơn observedGeneration, có thể controller chưa xử lý xong cấu hình mới hoặc chưa cập nhật status tương ứng.

Ví dụ:

~~~bash
kubectl get deployment catalog-api -n production \
  -o jsonpath='{.metadata.generation}{"\t"}{.status.observedGeneration}{"\n"}'
~~~

Generation không cho biết đây là commit thứ mấy hay image build thứ mấy. Nó chỉ giúp đối chiếu cấu hình mong muốn hiện tại với mức cấu hình mà controller đã quan sát.

### 2.4. metadata.resourceVersion

**metadata.resourceVersion** là giá trị do API server quản lý để hỗ trợ theo dõi thay đổi và điều khiển đồng thời trên đối tượng. Nó có thể thay đổi khi đối tượng được cập nhật, kể cả khi thay đổi không tạo một Deployment revision mới.

Không dùng resourceVersion như số phiên bản ứng dụng, số revision rollout hoặc timestamp. Giá trị này mang tính opaque đối với client; không nên tự phân tích thứ tự hoặc ý nghĩa nội bộ của nó ngoài hợp đồng API.

### 2.5. Helm release revision và Kustomize output

Nếu dùng Helm, một release có revision riêng tăng theo các lần install/upgrade/rollback. Helm revision mô tả lịch sử release của Helm. Deployment do Helm tạo vẫn có revision rollout riêng của Kubernetes. Hai số này có thể khác nhau.

Các khái niệm **Chart version**, **appVersion** và image tag cũng có vai trò khác nhau:

- Chart version xác định phiên bản gói Helm chart.
- appVersion là metadata mô tả phiên bản ứng dụng của chart; nó không tự động buộc image phải dùng cùng giá trị.
- Image tag hoặc digest xác định artifact mà container tham chiếu.
- Helm release revision xác định lần thay đổi release.

Với Kustomize, image tag có thể được thay qua overlay hoặc trường images. Vì vậy, cần xem manifest sau khi build/render, không chỉ xem file base ban đầu.

## 3. Thiết kế metadata để giữ được nguồn gốc phiên bản

Kubernetes lưu đối tượng và metadata mà người dùng cung cấp, nhưng không tự tạo đầy đủ lịch sử nguồn gốc của ứng dụng. Pipeline nên đưa các thông tin truy vết vào manifest đã render và Pod template.

Nhãn chuẩn trong nhóm **app.kubernetes.io/** giúp phân loại và tìm workload:

| Label | Ý nghĩa thường dùng |
|---|---|
| app.kubernetes.io/name | Tên ứng dụng. |
| app.kubernetes.io/instance | Tên instance của ứng dụng, hữu ích khi triển khai nhiều bản. |
| app.kubernetes.io/version | Phiên bản ứng dụng dễ đọc. |
| app.kubernetes.io/component | Thành phần, ví dụ api, worker hoặc frontend. |
| app.kubernetes.io/part-of | Hệ thống lớn hơn mà ứng dụng thuộc về. |
| app.kubernetes.io/managed-by | Công cụ quản lý, ví dụ Helm. |

Đối với thông tin build và nguồn, có thể dùng annotation theo domain do tổ chức sở hữu, chẳng hạn:

- **delivery.example.com/source-revision:** Git commit SHA.
- **delivery.example.com/build-id:** ID của pipeline build.
- **delivery.example.com/image-digest:** digest artifact đã được phê duyệt.
- **delivery.example.com/deployed-at:** thời điểm pipeline triển khai.
- **delivery.example.com/source-repository:** địa chỉ repository hoặc mã định danh repository.

Tên domain trong ví dụ cần được thay bằng domain thuộc tổ chức. Không nên đưa token, mật khẩu hoặc dữ liệu nhạy cảm vào label hay annotation vì metadata có thể được nhiều người có quyền đọc tài nguyên xem.

Ví dụ Deployment có metadata cho việc truy vết:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
  labels:
    app.kubernetes.io/name: catalog-api
    app.kubernetes.io/instance: catalog-api-production
    app.kubernetes.io/version: "1.4.2"
    app.kubernetes.io/component: api
    app.kubernetes.io/managed-by: delivery-pipeline
  annotations:
    delivery.example.com/source-revision: "7d4c9f1a"
    delivery.example.com/build-id: "build-1842"
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog-api
      app.kubernetes.io/instance: catalog-api-production
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog-api
        app.kubernetes.io/instance: catalog-api-production
        app.kubernetes.io/version: "1.4.2"
      annotations:
        delivery.example.com/source-revision: "7d4c9f1a"
        delivery.example.com/build-id: "build-1842"
        delivery.example.com/image-digest: "sha256:<64-hex-digest>"
    spec:
      containers:
        - name: api
          image: "registry.example.com/catalog-api@sha256:<64-hex-digest>"
~~~

Các giá trị trên chỉ là ví dụ minh họa. Pipeline cần điền commit, build ID và digest thực từ kết quả build. Annotation được đặt cả ở metadata Deployment và **spec.template.metadata.annotations** vì hai vị trí có mục đích khác nhau:

- Metadata của Deployment mô tả đối tượng Deployment.
- Metadata trong Pod template được sao chép sang ReplicaSet và Pod do template đó tạo ra, giúp lần ngược nguồn gốc từ workload đang chạy.

Nếu chỉ đặt commit SHA ở metadata Deployment, giá trị đó không tự động được sao chép vào Pod template. Khi cần tra từ Pod về build, phải đặt provenance ở Pod template hoặc có một cơ chế liên kết tương đương.

Không nên đưa commit SHA vào Pod template bằng một thao tác cập nhật rời rạc sau khi deploy. Pipeline nên render các giá trị provenance cùng manifest trong một artifact có thể kiểm tra, rồi áp dụng đúng artifact đó. Như vậy, thay đổi metadata trên Pod template cũng trở thành một phần có chủ đích của rollout.

## 4. Lần theo Deployment, ReplicaSet và Pod

Deployment không trực tiếp khởi chạy container. Chuỗi quản lý thông thường là Deployment → ReplicaSet → Pod → container. Mỗi tầng có metadata và trạng thái riêng.

~~~mermaid
flowchart TD
    D["Deployment catalog-api"] -->|"controller tạo"| R1["ReplicaSet revision 3"]
    D -->|"controller tạo"| R2["ReplicaSet revision 4"]
    R1 --> P1["Pod cũ"]
    R2 --> P2["Pod mới A"]
    R2 --> P3["Pod mới B"]
    R2 --> P4["Pod mới C"]
    P2 --> C2["Container imageID"]
    P3 --> C3["Container imageID"]
    P4 --> C4["Container imageID"]
~~~

Khi rollout diễn ra, hai ReplicaSet có thể cùng tồn tại: ReplicaSet cũ giảm số Pod, ReplicaSet mới tăng số Pod. Trong giai đoạn chuyển tiếp, một phần traffic có thể vẫn đến Pod cũ nếu chúng còn Ready và được Service chọn.

### 4.1. Kiểm tra Deployment đang khai báo điều gì

Trước hết, xác nhận đúng cluster context và namespace. Cùng một tên Deployment có thể tồn tại ở nhiều namespace hoặc cluster khác nhau.

~~~bash
kubectl config current-context
kubectl get deployment catalog-api -n production -o yaml
~~~

Trong Deployment, kiểm tra:

- **spec.replicas:** số Pod mong muốn.
- **spec.selector:** nhãn mà Deployment dùng để nhận diện Pod thuộc workload.
- **spec.template:** Pod template, gồm labels, annotations, image, command, environment, volume và các cấu hình container.
- **metadata.generation:** thế hệ spec hiện tại.
- **status.observedGeneration:** thế hệ controller đã quan sát.
- **status.updatedReplicas:** số replica đã cập nhật theo Pod template mới nhất.
- **status.readyReplicas:** số replica đang Ready.
- **status.availableReplicas:** số replica đã sẵn sàng và đáp ứng điều kiện available.
- **status.conditions:** điều kiện tiến triển hoặc lỗi của Deployment.

Có thể xem nhanh một số trường:

~~~bash
kubectl get deployment catalog-api -n production \
  -o jsonpath='generation={.metadata.generation} observed={.status.observedGeneration} desired={.spec.replicas} updated={.status.updatedReplicas} ready={.status.readyReplicas} available={.status.availableReplicas}{"\n"}'
~~~

Nếu **updatedReplicas** nhỏ hơn **spec.replicas**, rollout có thể chưa cập nhật hết số Pod mong muốn. Nếu **readyReplicas** hoặc **availableReplicas** thấp hơn số mong muốn, cần xem Pod mới có khởi chạy và vượt qua readiness hay không.

### 4.2. Tìm ReplicaSet và revision

Liệt kê ReplicaSet theo label của ứng dụng:

~~~bash
kubectl get replicasets -n production \
  -l app.kubernetes.io/name=catalog-api \
  -o wide
~~~

Xem thêm revision và Pod template:

~~~bash
kubectl get replicasets -n production \
  -l app.kubernetes.io/name=catalog-api \
  -o yaml
~~~

Đối chiếu từng ReplicaSet theo các thông tin:

- Owner reference trỏ về Deployment nào.
- Annotation **deployment.kubernetes.io/revision**.
- Số replica mong muốn, hiện có và Ready.
- Pod template có image, labels và provenance annotations nào.
- Template hash trong tên ReplicaSet hoặc label do controller quản lý.

Không nên chỉ chọn ReplicaSet có tên mới nhất rồi kết luận đó là phiên bản đang phục vụ. Trong rollout, ReplicaSet mới có thể chưa có Pod Ready; ReplicaSet cũ vẫn có thể đang giữ phần lớn traffic. Hãy đối chiếu số replica và trạng thái của cả hai.

### 4.3. Tìm Pod thuộc từng ReplicaSet

Có thể lọc Pod theo label ứng dụng:

~~~bash
kubectl get pods -n production \
  -l app.kubernetes.io/name=catalog-api \
  -o wide --show-labels
~~~

Để xác định quan hệ sở hữu, xem ownerReferences của Pod:

~~~bash
kubectl get pod <pod-name> -n production -o yaml
~~~

Pod do ReplicaSet tạo thường có owner reference trỏ đến ReplicaSet. ReplicaSet lại có owner reference trỏ đến Deployment. Chuỗi owner reference là căn cứ hữu ích để lần từ Pod về workload cấp cao hơn.

Labels hỗ trợ lọc và nhóm tài nguyên, nhưng không phải lúc nào cũng đủ để chứng minh quan hệ sở hữu. Selector có thể chọn nhiều Pod hơn dự định nếu được thiết kế không chặt chẽ. Khi cần truy vết một Pod cụ thể, kiểm tra ownerReferences cùng namespace và tên tài nguyên.

### 4.4. Kiểm tra image và trạng thái container thực tế

Trong Pod, có hai nhóm thông tin cần phân biệt:

- Pod template hoặc **spec.containers[].image** cho biết image được yêu cầu.
- **status.containerStatuses[].imageID** cho biết định danh image mà container runtime báo đã sử dụng.

Xem trạng thái chi tiết:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl get pod <pod-name> -n production -o yaml
~~~

Kiểm tra các trường:

- **spec.nodeName:** node đang chạy Pod.
- **spec.containers[].image:** image reference trong Pod spec.
- **status.containerStatuses[].image:** image reference được runtime báo cho container.
- **status.containerStatuses[].imageID:** định danh image thực tế theo runtime.
- **status.containerStatuses[].ready:** container đã sẵn sàng hay chưa.
- **status.containerStatuses[].restartCount:** số lần container được khởi động lại.
- **status.containerStatuses[].state:** trạng thái hiện tại, ví dụ running, waiting hoặc terminated.

Nếu Pod có init container, kiểm tra thêm **status.initContainerStatuses**. Một Pod có thể ở phase Running trong khi container chưa Ready hoặc một init container chưa hoàn tất; vì vậy cần xem trạng thái container cụ thể.

Với image đa kiến trúc, imageID của runtime có thể là digest dành cho nền tảng CPU của node, khác digest index trong manifest. Hãy đối chiếu theo thông tin registry và kiến trúc node, tránh coi hai chuỗi digest khác nhau là bằng chứng chắc chắn của sai image khi chưa kiểm tra cách phân giải.

## 5. Quy trình truy vết một lần phát hành từ đầu đến cuối

Giả sử nhóm phát hành **catalog-api 1.4.2** và muốn xác nhận toàn bộ ba replica trong namespace production đang chạy đúng build vừa được phê duyệt.

### Bước 1: Chốt nguồn phát hành

Từ pipeline hoặc hệ thống quản lý mã nguồn, ghi nhận:

- Repository và commit SHA.
- Build ID.
- Image repository, tag và digest.
- Kết quả scan hoặc phê duyệt artifact theo quy trình của tổ chức.
- Manifest hoặc package triển khai được tạo từ commit đó.

Không lấy tag image làm bằng chứng duy nhất nếu tag có thể bị ghi đè. Lưu digest trong kết quả build để so sánh ở các bước sau.

### Bước 2: Xem manifest sau khi render

Nếu dùng Helm, render đúng chart, values và phiên bản chart của release. Nếu dùng Kustomize, build đúng overlay của môi trường. Lưu kết quả render cùng thông tin commit/build trong pipeline.

Ví dụ với Helm:

~~~bash
helm template catalog-api ./chart \
  --namespace production \
  -f values-production.yaml > rendered.yaml
~~~

Ví dụ với Kustomize:

~~~bash
kubectl kustomize overlays/production > rendered.yaml
~~~

So sánh manifest được render với đối tượng live:

~~~bash
kubectl diff -f rendered.yaml
~~~

Diff giúp phát hiện khác biệt trước khi áp dụng. Kết quả có khác biệt không nhất thiết là lỗi: API server có thể thêm default, admission webhook có thể biến đổi Pod, hoặc một controller khác có thể quản lý một số trường. Cần hiểu nguồn của từng thay đổi.

### Bước 3: Xác nhận đúng cluster và Deployment live

~~~bash
kubectl config current-context
kubectl get deployment catalog-api -n production -o yaml
kubectl rollout status deployment/catalog-api -n production --timeout=120s
kubectl rollout history deployment/catalog-api -n production
~~~

Đối chiếu image, labels, annotations và generation trong Deployment live với manifest đã render. Sau đó kiểm tra **observedGeneration**, **updatedReplicas**, **readyReplicas** và **availableReplicas**.

Rollout status thành công cho biết Deployment đã đạt các điều kiện rollout của nó tại thời điểm kiểm tra. Nó không chứng minh code không có lỗi nghiệp vụ hoặc mọi replica đều dùng đúng digest nếu manifest chỉ dùng tag có thể thay đổi.

### Bước 4: Đối chiếu ReplicaSet và Pod

~~~bash
kubectl get replicasets -n production \
  -l app.kubernetes.io/name=catalog-api -o wide

kubectl get pods -n production \
  -l app.kubernetes.io/name=catalog-api -o wide
~~~

Chọn đúng ReplicaSet theo owner reference, revision, template và provenance annotation. Xác nhận các Pod được ReplicaSet đó sở hữu. Nếu còn Pod từ ReplicaSet cũ, tìm hiểu chúng còn được giữ vì rollout chưa xong, Deployment đang pause, Pod cũ chưa thể dừng hay vì một vấn đề khác.

### Bước 5: So sánh imageID với artifact đã build

Với từng Pod đang được chọn để phục vụ, kiểm tra image và imageID của tất cả container chính, sidecar và init container nếu có. Đối chiếu digest runtime với digest hoặc manifest đa kiến trúc do registry cung cấp.

Nếu Deployment khai báo tag nhưng tag đã bị di chuyển, imageID có thể khác với image từng được dùng trong lần triển khai trước dù chuỗi image trong spec giống nhau. Đây là lý do cần pin digest hoặc bảo đảm tag bất biến theo chính sách registry.

### Bước 6: Lưu bằng chứng phát hành

Một bản ghi phát hành có thể gồm:

| Trường | Ví dụ |
|---|---|
| Environment | production |
| Cluster context | prod-cluster |
| Namespace | production |
| Workload | Deployment/catalog-api |
| Source revision | 7d4c9f1a |
| Build ID | build-1842 |
| Image digest | sha256:... |
| Deployment revision | 4 |
| Deployment generation | 12 |
| ReplicaSet | catalog-api-7d8c9f1a |
| Pod | Tên từng Pod thuộc ReplicaSet |
| Runtime imageID | Image ID do từng container báo |
| Rollout result | Thành công hoặc thông tin lỗi |
| Verification time | Thời điểm kiểm tra |

Các trường trên giúp người trực ca hoặc người xử lý sự cố tái dựng đường đi của bản phát hành mà không phải suy đoán từ tên Pod.

## 6. Nhận diện drift và các tình huống không khớp

Drift là khác biệt giữa trạng thái mà hệ thống quản lý mong muốn và trạng thái đang tồn tại trên cluster. Drift có thể xuất hiện do sửa tay bằng kubectl, pipeline dùng nhầm values, admission webhook, controller khác hoặc quy trình GitOps tự đồng bộ.

| Dấu hiệu | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Manifest trong Git mới nhưng Deployment live vẫn cũ | Pipeline chưa áp dụng, deploy sai cluster/namespace hoặc bước sync chưa chạy. | Xác nhận commit, context, namespace, manifest render và trạng thái pipeline. |
| Generation lớn hơn observedGeneration | Controller chưa xử lý xong hoặc status chưa được cập nhật. | Xem conditions, events và trạng thái controller. |
| Deployment có revision mới nhưng Pod chưa dùng image mới | Rollout chưa hoàn tất, Pod mới lỗi hoặc ReplicaSet mới chưa đạt readiness. | Kiểm tra ReplicaSet, Pod, events, logs và updated/ready replicas. |
| Pod cũ và mới cùng tồn tại | Rolling update đang diễn ra hoặc Pod cũ chưa được thay thế. | So sánh owner reference, revision, replica count và rollout status. |
| Spec có tag đúng nhưng imageID khác build dự kiến | Tag đã bị ghi đè, node dùng cache hoặc registry phân giải tag sang nội dung khác. | Kiểm tra digest trong registry và imageID của runtime. |
| Sửa tay bị đổi ngược sau vài phút | GitOps controller hoặc hệ thống quản lý khác đang reconcile về nguồn khai báo. | Kiểm tra annotation/managed fields, trạng thái sync và log controller quản lý. |
| Pod có sidecar hoặc cấu hình khác manifest render | Admission webhook hoặc policy đã biến đổi Pod khi tạo. | So sánh Pod live với Pod template và kiểm tra admission configuration. |
| Helm revision khác Deployment revision | Đây là hai bộ đếm độc lập của hai hệ thống. | Kiểm tra Helm release history và Deployment rollout history riêng. |

### 6.1. Đừng nhầm Running với đúng phiên bản

Pod phase Running chỉ cho biết Pod đã được gán node và ít nhất một container đang chạy hoặc đang khởi động theo định nghĩa trạng thái Pod. Nó không chứng minh:

- Container đã Ready.
- Mọi container trong Pod đều khỏe.
- Image đang chạy đúng build được phê duyệt.
- Ứng dụng xử lý nghiệp vụ chính xác.
- Pod thuộc ReplicaSet mới nhất.

Để xác nhận rollout, cần xem Deployment conditions, replica counters, Pod owner reference, container readiness và imageID.

### 6.2. Đừng nhầm resourceVersion với lịch sử phát hành

resourceVersion phục vụ API concurrency và watch. Nó không phải số phiên bản cấu hình dễ đọc. Muốn biết Deployment đã tạo rollout revision nào, xem ReplicaSet và rollout history. Muốn biết source commit, xem provenance do pipeline ghi lại. Muốn biết image content, kiểm tra digest.

### 6.3. Đừng cho rằng Deployment revision bao quát mọi thay đổi

Deployment revision chủ yếu theo dõi thay đổi Pod template. Thay đổi số replica hoặc một số metadata ngoài template có thể không tạo revision mới. Vì vậy, revision không phải bản chụp đầy đủ của toàn bộ lịch sử đối tượng Deployment.

Ngoài ra, nếu ConfigMap hoặc Secret được cập nhật nhưng Pod template không đổi, Pod hiện có có thể tiếp tục chạy với cấu hình đã nạp trước đó hoặc nhận thay đổi theo cách mount tương ứng. Cần xác định ứng dụng đọc cấu hình qua biến môi trường, volume hay cơ chế reload riêng; không mặc định rằng mọi thay đổi cấu hình đều tạo rollout mới.

## 7. Tổ chức quy trình để truy vết được ngay từ đầu

Một quy trình phát hành có thể kiểm chứng nên tạo và giữ lại một bộ bằng chứng nhất quán:

1. **Build một lần, promote cùng artifact:** build image một lần, lưu digest rồi dùng đúng digest đó khi đưa artifact qua staging và production.
2. **Render có thể tái lập:** lưu chart version, values, overlay, tool version và manifest đã render.
3. **Gắn provenance:** đưa source revision, build ID và image digest vào annotations của workload và Pod template.
4. **Áp dụng theo một nguồn quản lý rõ ràng:** dùng pipeline hoặc GitOps controller làm chủ quy trình deploy; hạn chế chỉnh tay và ghi lại ngoại lệ.
5. **Kiểm tra sau triển khai:** xác nhận Deployment generation đã được quan sát, rollout hoàn tất, Pod thuộc ReplicaSet mong muốn và runtime imageID tương ứng artifact.
6. **Lưu bằng chứng:** ghi lại cluster, namespace, revision, digest, Pod và thời điểm xác minh.
7. **Giữ lịch sử đủ lâu:** cấu hình revision history và lưu release metadata ngoài cluster để có thể điều tra sau khi ReplicaSet cũ bị dọn.

Nếu sử dụng GitOps, cần phân biệt trạng thái sync của công cụ với trạng thái runtime. Một ứng dụng có thể báo Synced vì đối tượng live khớp với manifest được theo dõi, nhưng Pod vẫn có thể chưa Ready hoặc image runtime không đúng build mong muốn nếu provenance và digest không được xác minh. Ngược lại, chỉnh tay một đối tượng có thể tạo drift và bị GitOps controller đưa về trạng thái khai báo.

Nếu sử dụng Helm, lưu chart version, release name, namespace, release revision, values và manifest render. Đừng dùng Helm revision thay cho Deployment revision; hãy nối hai dữ liệu bằng pipeline run hoặc release metadata.

## 8. Checklist truy vết khi trực ca

Khi được yêu cầu xác nhận “production đang chạy phiên bản nào?”, hãy kiểm tra theo thứ tự:

- [ ] Đúng cluster context và namespace.
- [ ] Xác định commit SHA và build ID được phê duyệt.
- [ ] Có image digest của artifact từ registry.
- [ ] Có manifest đã render của đúng môi trường.
- [ ] Deployment live có image, labels và provenance annotations như mong đợi.
- [ ] Generation đã được controller quan sát; Deployment conditions không báo lỗi rollout.
- [ ] ReplicaSet revision và Pod template tương ứng với bản phát hành.
- [ ] Owner reference của từng Pod trỏ về ReplicaSet mong muốn.
- [ ] Các container đều có trạng thái phù hợp và Ready.
- [ ] ImageID của runtime được đối chiếu với digest artifact, tính cả trường hợp image đa kiến trúc.
- [ ] Bằng chứng xác minh được lưu kèm thời điểm, cluster và namespace.

Nếu một bước không khớp, dừng kết luận tại lớp đã xác minh được và tiếp tục điều tra lớp kế tiếp. Ví dụ, xác nhận Deployment spec chứa tag 1.4.2 mới chỉ chứng minh API đang lưu một image reference; cần kiểm tra Pod và imageID trước khi kết luận container thực sự đang chạy artifact đó.

## 9. Câu hỏi tự kiểm tra

1. Git commit, image tag, image digest, Helm release revision và Deployment revision trả lời những câu hỏi khác nhau như thế nào?
2. Vì sao **metadata.generation** và **status.observedGeneration** hữu ích khi kiểm tra controller đã xử lý cấu hình mới?
3. Vì sao **metadata.resourceVersion** không thể dùng làm số phiên bản phát hành?
4. Từ một Pod đang chạy, cần kiểm tra những quan hệ và trường nào để lần ngược về Deployment?
5. Vì sao image trong Pod spec có thể giống nhau nhưng imageID của hai lần chạy lại khác nhau?
6. Vì sao provenance annotation cần xuất hiện trong Pod template khi muốn tra nguồn build từ Pod?
7. Một rollout có thể được báo hoàn tất nhưng vẫn chưa chứng minh nghiệp vụ hoạt động đúng ở những điểm nào?

Truy vết phiên bản là việc nối các bằng chứng qua nhiều lớp, từ nguồn khai báo đến runtime. Git cho biết thay đổi xuất phát từ đâu; pipeline và registry cho biết artifact nào được tạo; Kubernetes API và Deployment revision cho biết cấu hình nào được điều phối; ReplicaSet và ownerReferences cho biết Pod thuộc lần rollout nào; imageID và container status cho biết runtime đang sử dụng gì. Khi mỗi lớp có metadata rõ ràng và được kiểm tra theo cùng một lần phát hành, đội ngũ có thể xác định chính xác cluster đang chạy gì, phát hiện sai lệch sớm và rút ngắn thời gian điều tra sự cố.

