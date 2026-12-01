# Phân biệt triển khai đồng loạt, RollingSync và điều phối phát hành ngoài Argo CD

Một thay đổi GitOps có thể làm nhiều Application có desired state mới. Nhưng thời điểm cập nhật spec Application, thời điểm bắt đầu sync và thời điểm workload thực sự khỏe là các sự kiện khác nhau. Chọn cơ chế phát hành cần dựa trên sự kiện nào phải được điều khiển và bằng chứng nào phải đạt trước khi đi tiếp.

Trong ApplicationSet, `AllAtOnce` không đặt trình tự nhóm như RollingSync. `RollingSync` điều phối sync Application theo nhóm và trạng thái. Một hệ thống phát hành bên ngoài có thể kiểm soát thêm artifact, approval, kiểm thử, metric và các thay đổi ngoài Argo CD.

Bài này so sánh ba hướng, làm rõ ranh giới với sync waves/Deployment RollingUpdate/traffic canary, rồi xây lab để quan sát một bước bị giữ bằng `maxUpdate: 0`.

## 1. Tách các đơn vị điều phối

Có nhiều lớp cùng mang từ “rolling” hoặc “progressive”:

| Cơ chế | Đơn vị chính | Điều không nên suy ra |
|---|---|---|
| ApplicationSet AllAtOnce | Tập Application được tạo/cập nhật theo desired | Không tự là một giao dịch workload đồng thời |
| ApplicationSet RollingSync | Nhóm Application và sync operation của chúng | Không đếm phần trăm Pod hoặc traffic |
| Sync phases/waves | Resource trong một Application sync | Không tự điều phối mọi Application độc lập |
| Deployment RollingUpdate | ReplicaSet/Pod của một Deployment | Không quản lý promotion giữa môi trường |
| Argo Rollouts | Rollout workload, chiến lược canary/blue-green theo cấu hình | Không đồng nghĩa ApplicationSet RollingSync |
| Điều phối bên ngoài | Release/candidate, Git changes, operations và các gate tích hợp | Không nên tạo một desired state thứ hai mâu thuẫn với Git |

Argo Rollouts là controller và cơ chế riêng cho progressive delivery của workload. Nó có thể kết hợp với Argo CD, nhưng không phải tên khác của RollingSync. [Argo Rollouts concepts](https://argo-rollouts.readthedocs.io/en/stable/concepts/).

Một hệ thống có thể dùng RollingSync cho nhiều cluster, rồi mỗi Application triển khai một Deployment RollingUpdate hoặc Rollout canary bên trong. Các lớp phải có trách nhiệm rõ, không cộng gộp chúng thành một “rollout tự an toàn”.

## 2. Ba thời điểm phải quan sát riêng

~~~text
Application spec được cập nhật
    → Application phát hiện desired/live khác nhau
    → sync operation được khởi động
    → resource được áp
    → workload/report health thay đổi
    → kiểm thử và metric nghiệp vụ đủ bằng chứng
~~~

Ví dụ:

~~~text
prod-a:
  spec.targetRevision = R2
  live ConfigMap vẫn từ R1
  chưa có operation cho R2
~~~

Đó có thể là trạng thái đang chờ hợp lệ. Không được báo “prod-a đã triển khai R2” chỉ từ `spec.source.targetRevision`.

Với RollingSync, không nên mặc định spec của các Application ở bước sau luôn giữ revision cũ. Trong Argo CD `v3.6.0` được đối chiếu, luồng controller vẫn cập nhật các desired Application theo update policy; logic progressive sync quyết định Application nào được gắn sync operation ở bước đó. [ApplicationSet controller v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/applicationset_controller.go), [progressive sync manager](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/progressivesync/progressive_sync.go).

Khi đánh giá phiên bản khác, kiểm chứng hành vi thay vì dùng một ảnh chụp spec làm bằng chứng runtime.

## 3. AllAtOnce: không có barrier giữa các nhóm Application

Cấu hình:

~~~yaml
spec:
  strategy:
    type: AllAtOnce
~~~

Đây là lựa chọn mặc định được tài liệu ApplicationSet mô tả. Những Application thuộc tập desired có thể được tạo/cập nhật mà không có cơ chế từng bước theo nhóm như RollingSync.

“Đồng loạt” ở đây không bảo đảm mọi Kubernetes write xảy ra cùng một thời điểm hoặc mọi workload chuyển phiên bản trong cùng một giây. Controller, queue, target API và workload có độ trễ riêng. Cũng không có rollback giao dịch nếu một target lỗi sau khi target khác đã thành công.

### Khi child không có autosync

AllAtOnce có thể cập nhật source spec của nhiều Application, nhưng workload vẫn chờ operation thủ công hoặc từ công cụ khác.

~~~text
Template đổi R1 → R2
    → các Application có desired R2
    → chưa chắc có workload nào sync R2
~~~

### Khi child có autosync

Các Application có thể tự sync khi đáp ứng điều kiện autosync. Không có một gate nhóm mặc định buộc production phải đợi canary qua kiểm thử nghiệp vụ.

Một Application có sync window, quyền hoặc lỗi target riêng có thể bị giữ trong khi các Application khác tiếp tục. AllAtOnce không làm mất các điều kiện đó.

### Phù hợp khi nào?

Có thể phù hợp với các thay đổi độc lập, phạm vi tác động đã được chấp nhận hoặc khi thứ tự sync được một bên ngoài quyết định. Nó cũng có thể là nền để pipeline trigger từng Application thủ công, miễn child không có automation khác vượt kế hoạch.

Không chọn AllAtOnce rồi dựa vào “controller có lẽ xử lý tên canary trước” làm cơ chế phát hành.

## 4. RollingSync: ApplicationSet cấp sync theo nhóm

RollingSync cho phép chọn Application theo label trên chính Application được sinh, tổ chức thành các bước và giới hạn số Application cùng tiến hành cập nhật trong một bước.

Ví dụ:

~~~text
Bước 1: canary
    → đạt điều kiện tiến bước
Bước 2: qa, giữ để thao tác có kiểm soát
    → đạt điều kiện tiến bước
Bước 3: prod, tối đa một Application đang cập nhật theo cơ chế
~~~

Theo tài liệu được đối chiếu:

- Progressive Syncs cần được bật tường minh và được mô tả là experimental theo release/tài liệu tương ứng.
- RollingSync tắt autosync của các Application nó quản lý để chính set điều phối operation.
- Nó theo dõi thay đổi/OutOfSync, bao gồm thay đổi nguồn bên ngoài manifest set.
- Sync được khởi động qua operation Application và tôn trọng sync windows theo cơ chế được mô tả.
- Application không thuộc bước nào không được rolling sync tự xử lý; cần quy trình riêng.
- Gate trạng thái không tự bao gồm mọi kiểm thử hoặc SLO nghiệp vụ.

Cần đối chiếu image/controller flags/CRD và tài liệu đúng release trước khi dùng. Không chỉ thêm `strategy.type: RollingSync` rồi giả định tính năng đã có hiệu lực. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/).

### Bật tính năng

Một cách cấu hình được tài liệu mô tả là hợp nhất vào `argocd-cmd-params-cm`:

~~~yaml
data:
  applicationsetcontroller.enable.progressive.syncs: "true"
~~~

Ngoài ra có flag/env tương ứng theo cách cài đặt. Đây không phải lệnh thay toàn bộ ConfigMap dùng chung. Quản trị viên cần áp qua nguồn cài đặt, xác nhận rollout/runtime đã dùng cấu hình mới và kiểm tra trong lab.

`kubectl apply --dry-run=server` có thể hỗ trợ kiểm tra schema, nhưng không chứng minh scheduler rollout đã bật hoặc hoạt động đúng.

## 5. Label và maxUpdate quyết định Application nào tiến

Đoạn strategy:

~~~yaml
strategy:
  type: RollingSync
  rollingSync:
    steps:
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["canary"]
        maxUpdate: 1
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["qa"]
        maxUpdate: 0
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["prod"]
        maxUpdate: 1
~~~

Label phải có trên `template.metadata.labels` hoặc output Application tương ứng. Label chỉ có trên Pod hoặc cluster Secret không tự trở thành label Application; cần mapping rõ nếu nguồn là metadata cluster.

### Ý nghĩa maxUpdate

| Giá trị | Ý nghĩa trong nhóm |
|---|---|
| Không đặt | Mặc định cho phép toàn nhóm theo semantics tài liệu |
| `1` | Giới hạn một Application cập nhật theo cơ chế đếm của controller |
| `"10%"` | Giới hạn theo tỷ lệ số Application của nhóm |
| `0` | Không tự cấp cập nhật cho các Application khớp bước này |

Với phần trăm dương, tài liệu mô tả làm tròn xuống nhưng tối thiểu một Application. Ví dụ 10% của nhóm ba Application vẫn có thể cho một Application. Nó không phải 0,3 Application.

Quan trọng:

- Đơn vị là Application, không phải Pod, số replica, request hay người dùng.
- Một Application có thể chứa nhiều workload lớn hơn mọi Application khác trong nhóm.
- Giới hạn controller không tự bao gồm mọi operation thủ công hoặc tác nhân ngoài cơ chế.
- `maxUpdate: 0` là điều khiển rollout, không phải ACL cấm người có quyền sync.
- Cấu hình selector/maxUpdate sai cần bị kiểm tra; đừng mặc định mọi cấu hình không hợp lệ đều khóa an toàn.

Dùng các ring rời nhau và kiểm tra mỗi Application thuộc đúng bước mong muốn. Tránh selector trống hoặc chồng lấn làm một Application khớp nhiều bước; xem conditions/log validation của phiên bản.

## 6. Health gate và các giới hạn cần hiểu

RollingSync dùng trạng thái Application để quyết định tiến bước. Với implementation `v3.6.0` được đối chiếu, các trạng thái nội bộ như Waiting, Pending, Progressing và Healthy được lưu ở ApplicationSet status; chuyển từ Progressing tới Healthy xét sync/health Application theo logic của release.

Không nhầm ba thứ:

~~~text
ApplicationSet.status.applicationStatus
Application.status.sync / health
Bằng chứng dịch vụ/SLO ngoài Argo CD
~~~

Một Application Healthy có thể chưa đủ để kết luận:

- Đúng artifact đã qua staging đang chạy trên mọi Pod.
- Error rate sau rollout đã ổn định.
- Migration dữ liệu đã đạt điều kiện nghiệp vụ.
- Traffic canary đã nhận đủ mẫu để đánh giá.
- Một hệ thống ngoài Kubernetes đã hoàn tất thay đổi.
- Approval của con người còn hiệu lực với đúng candidate.

Nếu cần các gate đó, tích hợp kiểm chứng phù hợp hoặc dùng điều phối bên ngoài. Resource hooks có thể hỗ trợ một số kiểm tra trong vòng sync, nhưng phải thiết kế timeout, idempotency và side effect; không coi mọi hook thành một hệ thống release approval hoàn chỉnh. [Resource hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_hooks/).

Không dựa vào mô tả timeout của một phiên bản cũ để kết luận bước sẽ tự được coi là thành công sau một số giây. Đối chiếu chính xác release đang chạy và các health checks hiện có.

## 7. RollingSync không tự đóng băng candidate

Nếu source theo branch, branch có thể tiến trong khi rollout chưa xong. Phải biết candidate nào đang được rollout và operation nào đang dùng revision nào.

Trong code `v3.6.0` được đối chiếu, sync operation do RollingSync tạo được gắn revision/revisions đã ghi nhận cho Application tại thời điểm bước được mở. Đây là chi tiết implementation đáng kiểm chứng, không nên biến thành cam kết chung cho mọi phiên bản hoặc mọi đầu vào ngoài Git.

Quy trình release vẫn nên:

- Ghi artifact/config revision ứng viên.
- Giữ hoặc serialize thay đổi trong thời gian rollout cần kiểm soát.
- Kiểm tra operation thực tế và runtime.
- Xử lý một candidate mới tới giữa chừng theo chính sách rõ.
- Không dùng cùng nhãn “release hiện tại” để trộn bằng chứng của hai candidate.

Nếu mục tiêu là promotion một artifact đã kiểm chứng, giữ artifact identity ở từng Application/source input; RollingSync chỉ là cơ chế điều phối sync, không tự tạo provenance hoặc approval cho artifact.

## 8. Điều phối phát hành bên ngoài Argo CD

Một pipeline hoặc hệ thống release có thể điều phối:

~~~text
Chọn candidate
    → kiểm tra provenance/artifact
    → tạo PR cập nhật dev
    → chờ deploy và test dev
    → approval staging
    → PR/operation staging
    → metric/functional gate
    → approval prod
    → PR/operation prod
    → kiểm chứng và đóng release
~~~

Argo CD vẫn chịu trách nhiệm đối soát resource Kubernetes. Hệ thống ngoài chịu trách nhiệm orchestration đa bước và bằng chứng mà Argo CD không tự có.

### Hai cách tích hợp phổ biến

| Cách | Desired state thay lúc nào? | Ai bắt đầu sync? |
|---|---|---|
| Pipeline cập nhật Git theo từng nhóm, child có autosync | Khi nhóm được phép nhận candidate | Argo CD sau khi Git thay và policy cho phép |
| Pipeline giữ source được kiểm soát, child không autosync | Theo mô hình pin/config đã chọn | Pipeline yêu cầu sync từng nhóm |

Với cách thứ hai, dùng AllAtOnce hoặc cơ chế tạo Application không tự cạnh tranh cấp operations. Không đồng thời để pipeline và RollingSync cùng tự quyết định sync mọi bước mà không phân vai.

Có thể kết hợp có chủ đích: RollingSync quản lý canary/prod, một bước `maxUpdate: 0` chỉ được pipeline sync sau gate ngoài. Khi đó phải ghi rõ pipeline chỉ được mở bước nào và quyền nào ngăn tác nhân khác vượt quy trình.

### Điều phối ngoài cần giữ Git là nguồn điều khiển rõ ràng

Tránh mô hình pipeline dùng `kubectl set image` trên target còn Argo CD vẫn desired artifact cũ. Self-heal hoặc sync khác có thể đưa lại trạng thái cũ.

Cập nhật đúng Git/Application source do hệ thống quản lý, rồi quan sát Argo CD. Nếu dùng operation theo revision, hiểu đó có thể là chọn revision cho operation, không tự thay desired tracking policy của Application.

## 9. So sánh ba lựa chọn

| Câu hỏi | AllAtOnce | RollingSync | Điều phối ngoài |
|---|---|---|---|
| Có thứ tự nhóm Application tích hợp? | Không theo cơ chế RollingSync | Có | Do workflow định nghĩa |
| Tự sync child? | Phụ thuộc autosync/operation | Set có thể cấp operation dù child autosync bị tắt | Phụ thuộc cách tích hợp |
| Giới hạn mức cập nhật theo Application | Không có step maxUpdate tương ứng | Có trong nhóm | Do workflow/concurrency policy |
| Approval người dùng | Không tự có | maxUpdate 0 cần quy trình bổ sung | Có thể tích hợp |
| SLO/metric/functional gate | Không tự có | Không tự bao phủ mọi gate | Có thể tích hợp |
| Điều khiển traffic theo tỷ lệ | Không | Không | Cần hệ thống/traffic controller phù hợp |
| Thay đổi ngoài Kubernetes | Không tự điều phối | Không tự bao phủ | Có thể tích hợp |
| Độ phức tạp | Ít cấu hình nhóm | Thêm feature/labels/status/policy | Thêm workflow, credential, retry và audit |
| Trách nhiệm khi lỗi một phần | Cần quy trình riêng | Giữ/tiến theo trạng thái và kế hoạch sự cố | Workflow phải xử lý rõ |
| Giao dịch rollback mọi target | Không | Không | Không tự có chỉ vì workflow tồn tại |

“Bên ngoài” không mặc định tốt hơn. Nếu chỉ cần một tập Application độc lập, thêm workflow phức tạp có thể không có lợi. Nếu cần approval, kiểm thử tích hợp và SLO xuyên hệ thống, health gate của RollingSync có thể chưa đủ.

## 10. Lab: quan sát AllAtOnce và RollingSync

Lab dùng ConfigMap để nhìn rõ operation và revision, không giả lập đầy đủ health/runtime của dịch vụ. Các ring chỉ là tên lab.

### 10.1. Chuẩn bị

Cần:

- Instance Argo CD lab có ApplicationSet/CRD tương thích.
- Progressive Syncs đã được quản trị viên bật và kiểm chứng.
- Policy `create-update` có hiệu lực.
- Bốn namespace: `rollout-canary`, `rollout-qa`, `rollout-prod-a`, `rollout-prod-b`.
- Project `rollout-lab` cho đúng repo/destination và ConfigMap.
- Target rights/quan sát phù hợp.
- Một repo có `workload/configmap.yaml`.
- Không có tác nhân khác sync hoặc sửa các Application lab.

Nguồn ban đầu:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rollout-proof
data:
  release: "one"
~~~

Commit/push và ghi full SHA R1. Sau đó có một commit R2 đổi `release: "two"`. Placeholder trong manifest phải được thay bằng SHA thực.

### 10.2. Baseline AllAtOnce, chưa autosync

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: rollout-comparison
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - id: canary
            ring: canary
            namespace: rollout-canary
          - id: qa
            ring: qa
            namespace: rollout-qa
          - id: prod-a
            ring: prod
            namespace: rollout-prod-a
          - id: prod-b
            ring: prod
            namespace: rollout-prod-b
  strategy:
    type: AllAtOnce
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'rollout-{{.id}}'
      labels:
        delivery.example.com/lab: rollout-comparison
        delivery.example.com/ring: '{{.ring}}'
    spec:
      project: rollout-lab
      source:
        repoURL: https://github.com/example/rollout-comparison.git
        targetRevision: "<FULL_R1_COMMIT>"
        path: workload
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

Thay repo/SHA, lưu `rollout-comparison.yaml`, preview rồi apply:

~~~bash
argocd appset generate rollout-comparison.yaml -o yaml

kubectl --context=argocd-lab apply -f rollout-comparison.yaml
~~~

Kỳ vọng bốn Application được tạo. Không có automated sync trong template, nên không mặc định bốn ConfigMap đã được triển khai.

Sync baseline rõ ràng:

~~~bash
argocd app sync rollout-canary
argocd app sync rollout-qa
argocd app sync rollout-prod-a
argocd app sync rollout-prod-b
~~~

Kiểm tra bốn namespace có `rollout-proof` với `release: one` và các Application đã phản ánh revision R1 phù hợp.

Điểm quan sát: AllAtOnce đã tạo/cập nhật Application nhưng không tự làm workload sync trong cấu hình baseline này.

### 10.3. Chuyển sang RollingSync khi vẫn giữ R1

Thay `strategy` bằng:

~~~yaml
strategy:
  type: RollingSync
  rollingSync:
    steps:
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["canary"]
        maxUpdate: 1
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["qa"]
        maxUpdate: 0
      - matchExpressions:
          - key: delivery.example.com/ring
            operator: In
            values: ["prod"]
        maxUpdate: 1
~~~

Apply qua nguồn quản lý lab. Kiểm tra status/log không có lỗi feature, selector hoặc validation. Vì baseline đang khớp R1, không được suy mọi Application phải luôn có operation mới chỉ vì đổi strategy.

Bây giờ đổi `template.spec.source.targetRevision` sang R2 đã publish rồi apply.

### 10.4. Quan sát spec, operation và runtime riêng

~~~bash
kubectl --context=argocd-lab -n argocd get applications \
  -l delivery.example.com/lab=rollout-comparison -o json |
  jq '.items[] | {
    name: .metadata.name,
    ring: .metadata.labels["delivery.example.com/ring"],
    desired: .spec.source.targetRevision,
    sync: .status.sync,
    health: .status.health,
    operation: .operation,
    lastOperation: .status.operationState
  }'

kubectl --context=argocd-lab -n argocd \
  get applicationset rollout-comparison -o json |
  jq '{
    conditions: .status.conditions,
    rollout: .status.applicationStatus
  }'
~~~

Kết quả kỳ vọng cần kiểm chứng trên release:

1. Canary được controller cấp operation theo rollout.
2. Canary đạt điều kiện trạng thái tương ứng với R2.
3. QA còn chờ vì `maxUpdate: 0`.
4. Prod chưa tự tiến qua QA.
5. Spec của QA/prod có thể đã là R2, trong khi live ConfigMap vẫn là `one`.

Đọc runtime:

~~~bash
kubectl --context=argocd-lab -n rollout-canary \
  get configmap rollout-proof -o jsonpath='{.data.release}'

kubectl --context=argocd-lab -n rollout-qa \
  get configmap rollout-proof -o jsonpath='{.data.release}'

kubectl --context=argocd-lab -n rollout-prod-a \
  get configmap rollout-proof -o jsonpath='{.data.release}'
~~~

ConfigMap sync rất nhanh nên có thể không bắt được từng trạng thái trung gian bằng một lần list. Dùng log, timestamps và operation record. Lab không chứng minh khoảng soak hay SLO vì ConfigMap không cung cấp các tín hiệu đó.

### 10.5. Mở QA bằng thao tác được cho phép

Sau gate lab đã định:

~~~bash
argocd app diff rollout-qa
argocd app sync rollout-qa
argocd app wait rollout-qa --sync --health --timeout 120
~~~

QA đã được sync thủ công và đạt trạng thái phù hợp thì các bước sau có thể tiến theo RollingSync. Prod có hai Application, `maxUpdate: 1`; controller cấp tiến theo hạn mức và trạng thái.

Không cam kết prod-a luôn trước prod-b nếu không có hợp đồng thứ tự cụ thể. Cần quan sát log/operation thay vì dựa vào tên.

Với sync nhanh, để kiểm thử concurrency sâu hơn có thể dùng workload lab có health Progressing được kiểm soát, nhưng đó là bài thử riêng với timeout và cleanup rõ. Không gây chậm hoặc làm hỏng workload production để thử.

### 10.6. maxUpdate 0 không phải quyền cấm sync

Người có quyền sync một Application ở bước sau có thể yêu cầu operation riêng. Vì vậy không thử bypass trên production; trong lab, chỉ ghi nhận đây là quyền cần quản trị.

Nếu quy trình bắt buộc QA approval trước prod, phải kết hợp RBAC, quyền Git/set update, policy và audit để kiểm soát ai có thể sync prod hoặc đổi ring/strategy. Một field rollout không thay thế ACL.

## 11. Đối chiếu với điều phối bên ngoài

Để hệ thống ngoài sở hữu thứ tự sync thay cho RollingSync, chuẩn bị một mô hình không có scheduler cạnh tranh. Ví dụ:

~~~text
ApplicationSet AllAtOnce
    +
child không autosync
    +
pipeline chỉ sync từng nhóm sau gate
~~~

Pseudocode:

~~~text
candidate = artifact/config đã được chọn
lock rollout cho phạm vi này

assert desired inputs vẫn là candidate
sync nhóm canary
wait sync + health + đúng revision
run smoke test và quan sát
require gate canary PASS

request/validate approval QA
sync QA
verify đúng candidate và test tích hợp

require production gate PASS
sync prod-a
verify
sync prod-b
verify

ghi bằng chứng và kết thúc rollout
~~~

Điều phối ngoài phải xử lý:

- Timeout, retry và kết quả một phần.
- Gate không có dữ liệu khác gate PASS.
- Candidate mới xuất hiện trong lúc đang chạy.
- Approval gắn đúng artifact/config/target.
- Idempotency khi job bị chạy lại.
- Quyền chỉ trong phạm vi cần thiết.
- Hoàn tác desired và tác động dữ liệu nếu cần.

Nếu chọn cập nhật Git theo từng nhóm và dùng autosync, pipeline có thể không cần quyền sync qua Argo CD API. Nhưng quyền merge desired state vẫn là quyền triển khai và cần quản trị.

Không chỉ chuyển strategy từ RollingSync sang AllAtOnce để “pause”. Nếu template còn autosync cấu hình từ trước, thay strategy có thể làm behavior child đổi. Đọc desired/live policy và thử trong lab trước khi chuyển quyền điều phối.

## 12. Tương tác với waves, hooks và sync windows

### Sync waves trong một Application

Có thể dùng wave để triển khai ConfigMap, Deployment, migration hoặc resource khác theo thứ tự trong một Application. RollingSync chọn Application nào được bắt đầu; wave điều khiển bên trong operation đó.

Wave trên resource không tự đặt hàng đợi giữa mọi Application độc lập. Với App of Apps và health customization, cần thiết kế riêng; không suy từ một annotation là đã có gate toàn hệ thống. [Sync phases and waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### Hooks

Một hook chạy migration/test có thể tham gia operation của Application. Cần biết khi nào hook chạy lại, retry có lặp side effect không và điều gì xảy ra nếu controller hoặc target mất kết nối.

Đừng đưa một migration không idempotent vào nhiều Application rồi giả định maxUpdate bảo đảm chỉ có một tác động dữ liệu toàn hệ thống.

### Sync windows

RollingSync tôn trọng sync windows theo cơ chế được tài liệu mô tả. Một bước có thể được chọn nhưng operation vẫn chưa thực thi do điều kiện thời gian/quyền.

Window không tự là approval nghiệp vụ và không chứng minh artifact đã được kiểm chứng. Pipeline bên ngoài cũng phải tôn trọng hoặc xử lý quyền override theo chính sách. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

## 13. Khi rollout dừng hoặc lỗi một phần

Trước khi retry hoặc mở bước:

~~~text
Candidate nào?
Application nào?
Desired spec nào?
Operation đang dùng revision nào?
Sync/health và timestamp nào?
Live artifact/resource nào?
Gate nào chưa đạt?
Ai đang có quyền điều phối?
~~~

Bảng chẩn đoán:

| Hiện tượng | Kiểm tra |
|---|---|
| Không có operation RollingSync | Feature flag, strategy, selector, OutOfSync, status và update policy |
| QA chờ mãi | maxUpdate 0 có chủ đích, manual operation và health/sync chưa đạt |
| Prod chạy quá sớm | Label/step chồng lấn, manual sync, autosync/tác nhân khác |
| maxUpdate không giống dự kiến | Đơn vị Application, percent rounding, nhóm thực tế, trạng thái Pending/Progressing |
| App spec mới nhưng workload cũ | Có thể là đang chờ operation, không chỉ lỗi source update |
| Canary Healthy nhưng dịch vụ lỗi | Health check chưa bao phủ nghiệp vụ hoặc sai candidate |
| Bước đã chọn nhưng sync không chạy | Sync window, quyền, operation khác hoặc target issue |
| Một commit mới làm trạng thái đổi | Desired input/candidate đổi trong rollout, cần đối chiếu version và operation |

Không giải quyết mọi lỗi bằng manual sync cả fleet. Việc đó có thể bỏ qua cơ chế giảm phạm vi ảnh hưởng ban đầu.

Nếu cần phục hồi release cũ, sửa nguồn desired đúng, kiểm tra automation và dữ liệu. RollingSync không cung cấp một giao dịch rollback mọi Application. Resource đã thay hoặc hook đã thực thi có thể cần xử lý riêng.

## 14. Kiểm soát nguồn và một chủ thể quyết định mỗi bước

Một thiết kế nên trả lời:

| Quyết định | Chủ thể |
|---|---|
| Artifact/config nào được phát hành? | Quy trình candidate/promotion |
| Application thuộc ring nào? | Inventory/template được kiểm soát |
| Khi nào được bắt đầu sync nhóm? | RollingSync hoặc workflow ngoài theo phân vai |
| Trong Application áp resource theo thứ tự nào? | Sync phase/wave/hook và workload controller |
| Traffic chuyển thế nào? | Hệ thống traffic/rollout được cấu hình |
| Gate dịch vụ đạt chưa? | Bộ kiểm chứng/approval đã định |

Có thể nhiều hệ thống hợp tác, nhưng mỗi quyết định cần một nguồn chịu trách nhiệm. Không để manual sync, autosync, RollingSync và pipeline cùng tự phát hành một nhóm mà không có hợp đồng.

Quyền sửa ring/strategy/template có thể thay đường triển khai. Cần review như thay đổi vận hành, không chỉ metadata trang trí.

## 15. Tiêu chí hoàn tất lab

Người học cần có bằng chứng:

1. AllAtOnce tạo/cập nhật Application nhưng không tự sync workload khi child không autosync.
2. Progressive Syncs thực sự được bật trên release lab.
3. Mỗi Application thuộc đúng một bước mong muốn.
4. RollingSync cấp operation cho canary dù template không có autosync.
5. QA bị giữ bởi maxUpdate 0 theo cơ chế.
6. Desired spec và live resource được phân biệt rõ.
7. Sau sync QA được cho phép, prod tiến theo maxUpdate.
8. Không suy Application percentage thành traffic percentage.
9. Có quy trình ngăn tác nhân ngoài vượt gate ngoài ý muốn.
10. Biết khi nào cần điều phối/gate bên ngoài và cách tránh writer cạnh tranh.

Dọn lab sau khi xác định controller nào còn có thể sinh operation hoặc tạo lại Application. Kiểm kê resource được giữ bởi preserve policy, cleanup đúng namespace và giữ target credential cho tới khi tác vụ cần kết nối đã hoàn tất.

## 16. Câu hỏi tự kiểm tra

1. Vì sao AllAtOnce chưa chắc làm mọi workload tự triển khai?
2. RollingSync điều phối spec, operation và runtime ở những mức nào?
3. maxUpdate 10% tính trên Application khác 10% traffic ra sao?
4. Vì sao maxUpdate 0 chưa phải một gate bảo mật?
5. Label ở Pod có tự được dùng để chọn step không?
6. Tại sao Healthy chưa đủ cho mọi kiểm chứng release?
7. Khi branch tiến giữa rollout cần ghi và kiểm tra gì?
8. Vì sao pipeline và RollingSync không nên cùng tự quyết định mọi operation?
9. Sync waves và Deployment RollingUpdate khác RollingSync thế nào?
10. Khi rollout lỗi một phần, vì sao không có rollback giao dịch tự động cho tất cả target?

## Tài liệu tham khảo

- [ApplicationSet Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/): AllAtOnce, RollingSync, maxUpdate và feature enablement.
- [Progressive sync manager v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/progressivesync/progressive_sync.go), [ApplicationSet controller v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/applicationset_controller.go): đối chiếu spec updates, trạng thái và operation.
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): policy quản lý Application.
- [Sync phases and waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/), [Resource hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_hooks/): thứ tự và tác vụ trong Application sync.
- [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/): điều kiện thời gian của sync.
- [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/): chờ trạng thái Application theo điều kiện.
- [Argo Rollouts concepts](https://argo-rollouts.readthedocs.io/en/stable/concepts/): workload progressive delivery và khác biệt phạm vi.
