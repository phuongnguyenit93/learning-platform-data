# Phối hợp HPA và operator để tránh tranh chấp quyền quản lý trường

## Mục tiêu bài học

Sau bài này, bạn có thể phân công rõ Argo CD, HPA và operator quản lý resource/field nào, nhận diện một vòng ghi đè qua lại và chọn cách sửa tại nguồn sở hữu. Bạn cũng sẽ kiểm tra được rằng autoscaling tiếp tục hoạt động trong khi những thay đổi ứng dụng vẫn được GitOps kiểm soát.

Bài thuộc chương **Đối chiếu và sai lệch** của module `DEVOPS_ARGO_CD`. Mục tiêu là phối hợp các vòng điều khiển, không loại mọi thay đổi của controller khỏi quan sát chỉ để Application hiện Synced.

## 1. Nhiều controller có thể tham gia nhưng cần khác trách nhiệm

Một hệ thống Kubernetes có nhiều vòng điều khiển. Mỗi vòng quan sát trạng thái và thực hiện hành động để đạt ý định của nó. [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/).

Ví dụ phối hợp thường gặp:

```text
Git/Argo CD: khai báo image, Pod template và chính sách HPA
HPA:        điều chỉnh số replica theo metrics và chính sách
Deployment: quản lý ReplicaSet/Pod theo spec được yêu cầu
Operator:   quản lý tài nguyên sinh từ một custom resource
```

Nhiều bên cùng xuất hiện không có nghĩa đã tranh chấp. Vấn đề xảy ra khi các vòng cùng ghi một field theo các ý định khác nhau mà chưa có cơ chế phối hợp.

Ví dụ Git muốn replicas luôn là 2, HPA tính cần 4, operator lại ép về 3. Các vòng đều có thể đang làm đúng cấu hình của riêng mình nhưng kết quả chung dao động và khó truy vết.

## 2. Phân công ở cả cấp resource và cấp field

| Đối tượng/field | Bên quyết định trong một thiết kế minh họa |
| --- | --- |
| Deployment image và cấu hình Pod | Git/Argo CD nếu Deployment được quản lý trực tiếp |
| HPA min/max/metric target | Git/Argo CD |
| Deployment replicas khi có HPA | HPA theo cơ chế hỗ trợ |
| ReplicaSet và Pod của Deployment | Deployment/ReplicaSet controller |
| Custom resource spec | Git/Argo CD theo API của operator |
| Custom resource status | Operator/controller tương ứng |
| Resource con do operator sinh | Operator theo hợp đồng của nó |

Đây là bảng thiết kế để áp dụng theo từng hệ thống, không phải một quy tắc mọi operator đều giống nhau. Một operator có thể hỗ trợ người dùng điều chỉnh một số field con; operator khác yêu cầu mọi thay đổi đi qua CR.

Trước khi thêm ignore rule, viết được bảng tương tự cho ứng dụng thật: ai tạo đối tượng, ai được cập nhật field và nguồn nào lưu ý định bền vững.

## 3. HPA thay đổi scale của workload, Git giữ chính sách autoscaling

HPA tham chiếu workload hỗ trợ scale subresource, ví dụ Deployment. Controller dùng metrics để tính số replica trong giới hạn chính sách. Khi có HPA cho Deployment, HPA quản lý replicas của Deployment, còn Deployment controller quản lý các ReplicaSet bên dưới. [Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/).

```mermaid
flowchart TD
    G[Git: image, cấu hình và HPA policy] --> A[Argo CD]
    A --> D[Deployment Pod template]
    A --> P[HorizontalPodAutoscaler spec]
    M[Metrics API] --> H[HPA controller]
    P --> H
    H --> S[Scale của Deployment]
    D --> K[Deployment controller]
    S --> K
    K --> R[ReplicaSet và Pod]
```

Git vẫn quản lý giới hạn và metric target qua HPA spec. Giao quyền scale cho HPA không đồng nghĩa bỏ việc kiểm soát image, tài nguyên request/limit hay toàn bộ Deployment.

Cần ghi nhận sự khác nhau này khi review: thay minReplicas là thay chính sách, còn số replica live thay theo tải có thể là kết quả vận hành được dự kiến.

## 4. Nhận diện vòng tranh chấp bằng thời gian và field cụ thể

Một chuỗi minh họa:

```text
T0: Git/manifest có replicas=2
T1: HPA tính theo metrics và cập nhật replicas=4
T2: Argo CD sync desired có replicas=2
T3: HPA tiếp tục tính và cập nhật replicas=4
```

Không kết luận chỉ từ một snapshot replicas=4. Cần quan sát thay đổi theo thời gian, operation sync và trạng thái HPA để biết có hai nguồn ý định đang ghi qua lại hay không.

Những dấu hiệu cần điều tra gồm replica giảm đúng lúc sync image, diff replicas lặp lại, Pod liên tục tăng/giảm hoặc log controller ghi lại field vừa sửa. Chúng là đầu mối, chưa thay cho bằng chứng nguyên nhân.

Replica dao động cũng có thể do metrics/tuning HPA, không nhất thiết do Argo CD. Tắt một controller theo phỏng đoán có thể che nguyên nhân và làm mất chức năng cần thiết.

## 5. Thu thập bằng chứng mà chưa sửa live

Với context/namespace thật của môi trường được phép quan sát:

```bash
argocd app get catalog-autoscale-lab --refresh
argocd app get catalog-autoscale-lab --show-operation
argocd app diff catalog-autoscale-lab
kubectl --context lab-cluster -n catalog-lab get deployment catalog -o yaml --show-managed-fields
kubectl --context lab-cluster -n catalog-lab get hpa catalog -o yaml
kubectl --context lab-cluster -n catalog-lab describe hpa catalog
```

Xác định:

- Desired có khai báo replicas ở đâu: YAML, chart, overlay hay Application override?
- HPA đang target đúng tên/kind/namespace không?
- Metrics và conditions của HPA có hợp lệ không?
- Operation gần nhất có thay field scale vào thời điểm liên quan không?
- Có operator hoặc công cụ khác cùng ghi resource không?

managedFields hỗ trợ đọc manager và field management, nhưng không phải audit log đầy đủ hoặc bằng chứng danh tính độc lập. Đối chiếu thêm event/log/audit có sẵn theo quyền, đặc biệt khi muốn quy trách nhiệm một thay đổi. [Server-Side Apply và field management](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

## 6. Tránh sinh replicas cố định khi đã giao scale cho HPA

Một thiết kế cần ưu tiên đánh giá là không đưa spec.replicas cố định vào manifest workload đang được HPA quản lý. Với chart, thường cần dùng tùy chọn autoscaling của chart hoặc chỉnh template đúng cách; đặt replicaCount thành một con số khác không tự giải quyết tranh chấp.

Kubernetes khuyến nghị bỏ replicas khỏi manifest khi chuyển sang HPA, đồng thời nêu giới hạn chuyển đổi: bỏ field ở tài nguyên đang có có thể gây thay đổi replica một lần tùy lịch sử apply. Cần xử lý việc chuyển ownership/last-applied phù hợp, không chỉ xóa dòng rồi sync production. [Migrating to horizontal autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/#migrating-deployments-and-statefulsets-to-horizontal-autoscaling).

Phân biệt hai trường hợp:

| Tình huống | Cách chuẩn bị |
| --- | --- |
| Workload lab mới | Thiết kế nguồn không cố định replicas, HPA policy hợp lệ và kiểm tra tạo mới |
| Workload đang chạy | Ghi nhận replica/ownership hiện tại, dự kiến apply, kế hoạch chuyển và kiểm chứng |

Không có một lệnh chuyển ownership đúng cho mọi cách cài/phiên bản. Xem cơ chế apply thực tế và hướng dẫn phù hợp trước thay đổi ảnh hưởng tải đang phục vụ.

## 7. Ignore replicas phải hẹp và có policy sync phù hợp

Nếu cần bỏ qua khác biệt scale đã được HPA quản lý, rule có thể giới hạn vào đúng Deployment:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: catalog
      namespace: catalog-lab
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
```

ignoreDifferences ảnh hưởng so sánh. RespectIgnoreDifferences điều khiển việc tôn trọng field bỏ qua trong sync theo cơ chế hỗ trợ; resource phải đã tồn tại để dùng live state, còn khi tạo mới desired được áp dụng như khai báo. [Respect Ignore Differences](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Đây là một phương án phối hợp cần kiểm chứng theo hệ thống, không phải yêu cầu mọi Deployment dùng HPA đều phải copy thêm rule. Nếu nguồn đã không khai báo replicas và kết quả đối soát đúng, đánh giá nhu cầu thực tế trước khi thêm cấu hình.

Không bỏ qua toàn bộ spec hoặc mọi field do kube-controller-manager quản lý trên mọi resource chỉ vì một field scale. Những rule rộng có thể che image, cấu hình hoặc quyền cần GitOps kiểm soát. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 8. Chuẩn bị bài lab HPA mới có điều kiện rõ ràng

Bài lab yêu cầu một cluster thử nghiệm có metrics phù hợp, tài nguyên đủ cho giới hạn đã chọn, namespace catalog-lab và Argo CD/project/quyền đã chuẩn bị. Dùng image thật được phép và workload có hành vi đo được nếu muốn thử tăng tải.

Deployment minh họa không khai báo replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: catalog-lab
spec:
  selector:
    matchLabels:
      app: catalog-autoscale-lab
  template:
    metadata:
      labels:
        app: catalog-autoscale-lab
    spec:
      containers:
        - name: catalog
          image: registry.example.com/apps/catalog:1.0.0
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
```

Image ở example registry là placeholder, không phải gói có sẵn. Thay bằng image lab tương thích trước khi sync. Các giá trị tài nguyên là minh họa, phải phù hợp workload và sức chứa môi trường.

HPA cùng namespace:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
  namespace: catalog-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: 2
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
```

Mục tiêu utilization CPU cần requests thích hợp và metrics sẵn có trong môi trường. HPA không tự cung cấp Metrics Server hay image pull credential. Tham khảo quy trình Kubernetes để kiểm tra HPA trước khi kết luận autoscaling đã hoạt động. [HPA walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/).

## 9. Kiểm chứng HPA và GitOps cùng hoạt động

Đặt hai manifest lab trong nguồn mà Application quản lý. Trước sync, đọc đầu ra để xác nhận không có chart/overlay khác sinh lại replicas cố định hoặc đổi tên target của HPA.

Bắt đầu bằng manual sync trong lab để quan sát rõ từng lượt. Sau triển khai, kiểm tra HPA conditions, desired/current replicas và Deployment. Nếu có công cụ tạo tải được chuẩn bị, chạy trong giới hạn môi trường và kết thúc theo quy trình thử nghiệm; bài không yêu cầu tạo một vòng tải vô hạn.

Bằng chứng phối hợp cần có:

```text
HPA hoạt động và điều chỉnh scale khi điều kiện phù hợp
Một thay đổi ứng dụng từ Git được sync thành công
Lượt sync không ép replica về một giá trị cạnh tranh ngoài ý định
Drift ở field không giao cho HPA vẫn được phát hiện
```

Không cần ép replica phải tăng ngay sau một khoảng chờ cố định để đạt bài. Khi chưa scale, xem metrics, threshold, điều kiện và thời gian ổn định thực tế.

Cũng không kiểm tra bằng một lệnh scale tay rồi gọi đó là bằng chứng HPA. Nó chỉ xác nhận một bên khác đã ghi scale; phải có trạng thái HPA/metrics giải thích việc điều khiển.

## 10. Operator thường quản lý resource thông qua custom resource

Operator mở rộng Kubernetes bằng controller và API phù hợp cho một lĩnh vực vận hành. Người dùng khai báo ý định theo API, operator thực hiện các bước để đưa hệ thống tới trạng thái đó. [Operator pattern](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/).

Mô hình thường cần ưu tiên xem xét:

```mermaid
flowchart TD
    G[Git: custom resource spec] --> A[Argo CD]
    A --> C[Custom resource]
    C --> O[Operator]
    O --> W[Deployment/StatefulSet/Service/Secret do operator quản lý]
    O --> T[Status của custom resource]
```

Nếu Argo CD đồng thời khai báo lại các child resource mà operator sinh theo một ý định khác, hai vòng có thể tranh cùng resource/field.

Ví dụ operator tạo StatefulSet từ một CR database. Muốn đổi cấu hình database, tìm field CR được operator hỗ trợ trước; sửa StatefulSet con trực tiếp có thể bị operator ghi lại.

Không có một schema CR chung cho mọi operator. Bài không đưa YAML database giả làm lệnh chạy thật; cần tài liệu đúng operator, version và CRD đang cài.

## 11. Phối hợp operator và HPA cần đúng điểm mở rộng

Một operator có thể có trường autoscaling trong CR, hỗ trợ scale subresource của CR hoặc cho phép HPA target một workload cụ thể. Operator khác có thể luôn đồng bộ replicas của workload từ spec CR.

Vì vậy, trước khi gắn HPA vào Deployment con, xác minh:

- Tài liệu operator cho phép scale workload đó trực tiếp không?
- Operator có tiếp tục ghi replicas theo CR không?
- Có cơ chế autoscaling tích hợp hoặc API scale được hỗ trợ không?
- Field CR nào là nguồn ý định cho min/max/metrics hoặc replica?
- Quy trình nâng operator có giữ nguyên hợp đồng này không?

Nếu operator ép child replicas=3 trong khi HPA target child muốn 5, thêm ignore replicas vào Argo CD chưa giải quyết tranh chấp operator–HPA. Argo CD không phải một trong hai bên đang ghi field ở vòng đó.

Cần thay thiết kế theo API được operator hỗ trợ, chọn một bên có thẩm quyền scale và điều chỉnh nguồn cấu hình tương ứng. Không mặc định tắt reconcile của operator là giải pháp lâu dài.

## 12. Ownership, managedFields và tracking có ý nghĩa khác nhau

| Dấu vết/cơ chế | Thông tin hữu ích |
| --- | --- |
| ownerReferences | Quan hệ chủ sở hữu/phụ thuộc phục vụ Kubernetes, gồm garbage collection |
| managedFields | Field management của các manager theo thao tác/API |
| Argo CD tracking | Liên hệ resource với Application theo phương thức hệ thống |
| CR spec/status | Ý định và trạng thái theo hợp đồng API của operator |

Một child có ownerReference về CR không tự chứng minh mọi field của nó cấm người dùng thay đổi; cần hợp đồng operator. Ngược lại, gắn tracking Argo CD vào child không tạo một thỏa thuận phối hợp với operator. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

managedFields có thể giúp nhận ra manager đang ghi replicas hoặc một phần spec, nhưng manager name không phải chính sách ủy quyền. Không thay Role/Binding bằng một ignore rule theo manager.

Điều cần kết luận từ các dấu vết là: field nào bị ghi, đường điều khiển nào tạo ra thay đổi và nơi đúng để sửa ý định. Không chỉ tìm một annotation rồi coi đó là bằng chứng quyền quản lý duy nhất.

## 13. Tránh dùng force apply để chữa một tranh chấp thiết kế

Server-Side Apply hỗ trợ field management và có cơ chế xử lý conflict; nó không tự quyết định ý định nào đúng về nghiệp vụ. Nếu hai bên tiếp tục muốn hai giá trị khác nhau, giành quyền ghi một lần không làm nhu cầu cạnh tranh biến mất.

Tương tự, sync Force/Replace có thể thay vòng đời tài nguyên, nhưng không làm operator ngừng sinh lại cấu hình hoặc HPA ngừng tính scale. Trước những thao tác đó, cần hiểu field bất biến, workload/dữ liệu và cơ chế sở hữu thực tế.

Một thiết kế có thể phối hợp nhiều manager khi các phần được phân công rõ và công cụ hỗ trợ. Không suy rằng mọi field của resource phải do cùng một bên, cũng không suy rằng SSA cho phép mọi bên tự ghi cùng field mà không có hệ quả.

Khi chuyển ownership ở workload đang chạy, chuẩn bị ở môi trường kiểm tra và đọc diff/operation/live sau từng bước. Giữ lại dữ liệu và cách quay về cấu hình đã được kiểm chứng nếu cần.

## 14. Trình tự xử lý một sự cố tranh chấp

Một quy trình điều tra có thể theo thứ tự:

1. Xác định resource, field và những giá trị đang qua lại.
2. Ghi revision/source, operation và trạng thái tải/metrics liên quan.
3. Tìm tất cả bên ghi: Argo CD, HPA, operator, pipeline hoặc thao tác trực tiếp.
4. Đọc hợp đồng API/controller và chọn bên có thẩm quyền cho field.
5. Sửa nguồn sở hữu hoặc cấu hình controller đúng điểm mở rộng.
6. Thêm rule compare/sync hẹp nếu đó là một phần của thiết kế đã chọn.
7. Kiểm chứng chức năng điều khiển và phát hiện drift ở field còn lại.

Không xóa resource con chỉ để operator tái tạo trong khi chưa hiểu nguồn ý định. Với tài nguyên lưu trữ, CR finalizer hoặc hệ thống có dữ liệu, một thao tác dọn có thể có tác động vượt quá field đang tranh chấp.

Nếu cần thay tạm trong xử lý sự cố, ghi nhận nơi kiểm soát bền vững sau đó. Một giá trị live vừa phục hồi dịch vụ chưa chắc là cấu hình nên copy nguyên vào Git.

## 15. Trạng thái Synced chưa đủ để kết luận phối hợp thành công

| Bằng chứng | Phần cần kiểm chứng thêm |
| --- | --- |
| Diff replicas đã được bỏ qua | HPA có scale đúng theo chính sách không? |
| Application Synced | Workload/CR/operator có hoạt động và cập nhật status không? |
| Operator child resource tồn tại | Có được tạo đúng từ CR và phục vụ đúng không? |
| Sync image thành công | Replica có bị ép lại ngoài ý định và rollout có hoàn thành không? |
| managedFields có nhiều manager | Mỗi bên có đúng phạm vi field được giao không? |

Với CR của operator, health assessment phù hợp có thể cần dựa trên status/conditions của API đó; không chỉ xét đối tượng tồn tại. Cơ chế health và kiểm tra chức năng là những bằng chứng riêng với sync. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Nên ghi lại bảng phân công, rule đã dùng, nguồn policy và điều kiện review lại khi nâng chart/operator. Nếu controller bắt đầu quản lý thêm field, một manager-based ignore cũ có thể trở nên rộng hơn ý định ban đầu.

Khi ngừng dùng HPA hoặc chuyển operator, cũng lập kế hoạch nhận lại ownership. Không bỏ controller rồi để nguồn thiếu giá trị/không có bên nào quản lý scale cần thiết.

## 16. Tự kiểm tra

Git khai báo một CR database và cả StatefulSet con lấy từ bản export live. Operator muốn replicas=3 theo CR, HPA được gắn trực tiếp vào StatefulSet muốn 5, còn một chart khác sinh replicas=2. Đội định bỏ qua toàn bộ spec của StatefulSet để hết cảnh báo.

Hãy đề xuất:

1. Cần xác minh những bên ghi field và hợp đồng operator nào?
2. Tài nguyên nào nên được khai báo trực tiếp trong Git theo thiết kế đã chọn?
3. Điểm tích hợp autoscaling nào được operator hỗ trợ?
4. Vì sao rule Argo CD không tự chữa tranh chấp giữa operator và HPA?
5. Sau khi sửa, phải kiểm chứng scale, image/configuration drift, CR status và workload thế nào?

Hoàn thành bài khi bạn chỉ rõ được **bên quyết định từng field, nơi lưu ý định và bằng chứng các vòng điều khiển phối hợp đúng**. Khi đó autoscaling và operator trở thành những thành phần của GitOps có ranh giới rõ, thay vì nguồn thay đổi live bị bỏ qua hàng loạt.