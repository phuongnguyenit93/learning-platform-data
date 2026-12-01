# Đọc status, conditions và operationState khi vận hành

Khi một Application có vấn đề, thông tin cần đọc không chỉ là Synced hoặc Healthy. `status` chứa kết quả quan sát, `conditions` mô tả những điều kiện lỗi/cảnh báo đang được ghi nhận, còn `operationState` cho biết thao tác đồng bộ đang hoặc đã diễn ra thế nào.

Đọc kết hợp các phần này giúp phân biệt lỗi lấy nguồn, khác biệt cấu hình, lỗi apply, công việc đang chờ và lỗi runtime. Mỗi phần trả lời một câu hỏi riêng; không nên dùng một nhãn trạng thái làm đại diện cho toàn bộ dịch vụ.

Bài học thuộc chương **Application**. Sau bài học, bạn có thể:

- Đọc cấu trúc status của Application theo mục đích.
- Phân biệt trạng thái so sánh, health và kết quả operation.
- Dùng conditions để chọn nhánh điều tra.
- Đối chiếu revision và thời gian để tránh đọc nhầm một thao tác cũ.
- Lấy một snapshot bằng CLI/JSON và đi tới tài nguyên lỗi.
- Xác định điều kiện hoàn tất vận hành mà không chỉnh tay status.

## 1. Bốn câu hỏi nên trả lời đầu tiên

| Câu hỏi | Dữ liệu bắt đầu đọc |
|---|---|
| Cluster có khớp đầu vào mong muốn không? | `status.sync` |
| Tài nguyên đang hoạt động ra sao? | `status.health` và dữ liệu tài nguyên |
| Có điều kiện lỗi hoặc cảnh báo gì? | `status.conditions` |
| Thao tác đồng bộ đã diễn ra thế nào? | `status.operationState` |

Luôn đọc cùng thông tin định danh:

- Instance Argo CD.
- Tên và namespace Application.
- Project.
- Repository/path hoặc các nguồn.
- Cluster và namespace workload.
- Revision mong đợi của lần phát hành.

Nếu thiếu ngữ cảnh này, có thể điều tra rất kỹ một Application hoặc một lần sync không liên quan.

### Bản đồ khái niệm

~~~mermaid
flowchart TD
    Source["Nguồn và tham số có hiệu lực"]
    Live["Trạng thái Kubernetes"]
    Compare["So sánh"]
    Sync["status.sync"]
    Health["status.health và resource health"]
    Conditions["status.conditions"]
    Operation["Thực hiện thao tác"]
    OpState["status.operationState"]
    Source --> Compare
    Live --> Compare
    Compare --> Sync
    Live --> Health
    Compare -->|"lỗi hoặc cảnh báo liên quan"| Conditions
    Operation --> OpState
    Operation -->|"kết quả tài nguyên"| Live
    Operation -->|"điều kiện liên quan"| Conditions
~~~

Sơ đồ cho thấy các phần cùng phản ánh một hệ thống đang thay đổi. Chúng không phải các bản sao của một trạng thái duy nhất.

## 2. Cấu trúc status cần biết

Các nhóm thường dùng:

| Trường | Mục đích |
|---|---|
| `sync` | Kết quả so sánh cùng nguồn/revision liên quan |
| `health` | Đánh giá health tổng quan |
| `resources` | Thông tin các tài nguyên do Application quản lý |
| `conditions` | Điều kiện hiện được quan sát, thường là lỗi/cảnh báo |
| `operationState` | Trạng thái của operation đang hoặc gần nhất được ghi nhận |
| `reconciledAt` | Mốc liên quan lần đối soát nguồn |
| `history` | Lịch sử đồng bộ được lưu theo cấu hình |
| `summary` | Thông tin tóm tắt hỗ trợ trình bày |

Các trường và cách lưu chi tiết có thể thay đổi theo phiên bản. Khi cần viết tích hợp, đối chiếu schema/định nghĩa API của đúng phiên bản, không dùng ví dụ rút gọn như hợp đồng đầy đủ. [Application API Types](https://raw.githubusercontent.com/argoproj/argo-cd/master/pkg/apis/application/v1alpha1/types.go)

### Status không phải nơi đặt mong muốn

`spec` diễn đạt cấu hình Application, còn status do hệ thống cập nhật. Không sửa status để làm dashboard xanh hoặc để “xóa lỗi” mà chưa sửa nguyên nhân.

Một giá trị bị patch vào status có thể bị controller ghi lại, đồng thời làm bằng chứng vận hành khó hiểu hơn. Thay đổi lâu dài phải đi vào nguồn hoặc cấu hình có thẩm quyền.

## 3. Đọc status.sync

Ví dụ rút gọn:

~~~yaml
status:
  sync:
    status: OutOfSync
    revision: "<commit-cau-hinh-da-resolve>"
    comparedTo:
      destination:
        server: https://kubernetes.default.svc
        namespace: orders-dev
      source:
        repoURL: https://git.example.com/platform/orders-runtime.git
        targetRevision: main
        path: apps/orders/overlays/dev
~~~

Dữ liệu và URL chỉ minh họa.

### Các kết quả so sánh chính

| Giá trị | Ý nghĩa vận hành |
|---|---|
| `Synced` | Desired và live khớp theo cách so sánh đang có hiệu lực |
| `OutOfSync` | Có chênh lệch liên quan cần đọc |
| `Unknown` | Chưa xác định được kết quả so sánh đáng tin cậy |

Unknown không nên được xử lý như “không có khác biệt”. Trước tiên cần đọc conditions và lỗi nguồn/quan sát.

### Revision là revision nào?

- `spec.source.targetRevision` có thể là tên branch như `main`.
- `status.sync.revision` liên quan commit/revision mà lần so sánh đã dùng.
- Với nhiều nguồn, cần đọc các revision tương ứng và ánh xạ lại từng nguồn.

Branch có thể tiến thêm sau snapshot. Vì vậy, lưu commit mong đợi của công việc và đối chiếu giá trị đã resolve, không chỉ so tên branch.

### Synced không đồng nghĩa rollout mới đã thành công

Một Application có thể Synced nhưng tài nguyên đang Progressing hoặc Degraded. Live spec đã nhận đúng cấu hình nhưng workload chưa đạt điều kiện.

Ngoài ra, các trường bị bỏ qua khi diff có thể không làm sync status thay đổi. Khi cần kết luận artifact đang chạy, phải đối chiếu Deployment/Pod và các quy tắc so sánh liên quan.

## 4. Đọc status.health

Health trả lời câu hỏi tài nguyên đang ở tình trạng nào theo đánh giá được cấu hình.

| Giá trị thường gặp | Cách bắt đầu điều tra |
|---|---|
| `Healthy` | Xác nhận revision và tiêu chí dịch vụ ngoài manifest |
| `Progressing` | Xem tài nguyên/điều kiện đang chờ |
| `Degraded` | Tìm resource health message, event và lỗi runtime |
| `Missing` | Tài nguyên cần có chưa được quan sát thấy |
| `Suspended` | Kiểm tra trạng thái tạm dừng có chủ đích |
| `Unknown` | Kiểm tra dữ liệu hoặc health assessment phù hợp |

Argo CD có health check cho nhiều loại tài nguyên chuẩn và cơ chế tùy chỉnh cho loại khác. Health của custom resource phụ thuộc cách đánh giá được cung cấp; không nên mặc định mọi CRD đều có cùng semantics. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

### Đọc cả message

Một trạng thái Progressing có thể liên quan:

- Deployment chưa có đủ replica cập nhật/sẵn sàng.
- Job đang chạy.
- PVC chưa đạt điều kiện.
- LoadBalancer/Ingress chưa có thông tin cần thiết.
- Custom resource còn trong một bước riêng của operator.

Cùng nhãn nhưng nguyên nhân và cách xử lý khác nhau.

### Không giả định health luôn nằm cùng một chỗ

Tùy phiên bản và cấu hình lưu dữ liệu, health chi tiết của resource có thể được đọc từ status inline hoặc qua cây tài nguyên. Một trường health không hiện trong một JSON path không tự có nghĩa tài nguyên Healthy.

Dùng CLI/UI tree hoặc API phù hợp của phiên bản để đi tới dữ liệu chi tiết.

## 5. conditions: điểm chỉ dẫn nguyên nhân

Trích đoạn:

~~~yaml
status:
  conditions:
    - type: ComparisonError
      message: "<thong-bao-loi-lay-nguon-hoac-sinh-manifest>"
      lastTransitionTime: "2026-11-30T03:00:00Z"
~~~

Đây là dữ liệu giả lập để đọc cấu trúc, không phải output của một cluster đã kiểm tra.

Các thành phần cần đọc:

- **type:** nhóm điều kiện.
- **message:** nội dung có ngữ cảnh cụ thể.
- **lastTransitionTime:** mốc thời gian khi có trường này.

Không giả định conditions của Application luôn có đúng cấu trúc Ready=True/False như một số loại Kubernetes khác. Cần dùng schema của Application.

### Những type thường gặp

| Type | Hướng xem trước |
|---|---|
| `InvalidSpecError` | Source/spec/project/destination và tính hợp lệ cấu hình |
| `ComparisonError` | Khả năng lấy nguồn, render và so sánh |
| `SyncError` | Lỗi liên quan tự đồng bộ và thao tác tương ứng |
| `SharedResourceWarning` | Tài nguyên liên quan nhiều Application |
| `RepeatedResourceWarning` | Nguồn có tài nguyên trùng danh tính |
| `OrphanedResourceWarning` | Tài nguyên orphaned trong phạm vi theo dõi |
| `ExcludedResourceWarning` | Tài nguyên bị loại theo cấu hình |
| `DeletionError` | Lỗi trong quá trình xóa Application/tài nguyên liên quan |

Tên type định hướng điều tra, không tự là nguyên nhân gốc. Ví dụ ComparisonError có thể do DNS, credential, path, cú pháp chart hoặc một dependency không đọc được.

### Đọc message theo bốn thành phần

1. Thao tác nào không làm được.
2. Nguồn hoặc resource nào liên quan.
3. Lớp nào trả lỗi.
4. Điều kiện cụ thể cần sửa.

Ví dụ một message nói destination không được project cho phép nên dẫn tới kiểm tra policy, không phải tăng retry hay restart Pod ứng dụng.

### Conditions không phải nhật ký đầy đủ

Đây là các điều kiện hiện được lưu, không phải kho lưu mọi sự kiện từng xảy ra. Một lỗi được giải quyết có thể không còn ở snapshot sau.

Khi điều tra, ghi lại bằng chứng trước khi nó thay đổi; kết hợp event, log và hệ thống lưu vết phù hợp. Conditions rỗng không tự chứng minh toàn bộ dịch vụ chưa từng lỗi hoặc đang đáp ứng mọi yêu cầu.

## 6. operationState: đọc thao tác đang hoặc đã chạy

Trích đoạn rút gọn:

~~~yaml
status:
  operationState:
    phase: Running
    message: "<cong-viec-dang-duoc-thuc-hien-hoac-dang-cho>"
    startedAt: "2026-11-30T03:02:00Z"
    retryCount: 1
    operation:
      initiatedBy:
        username: operator
      sync:
        revision: "<revision-duoc-yeu-cau>"
    syncResult:
      revision: "<revision-dang-duoc-thuc-hien>"
      resources:
        - group: apps
          version: v1
          kind: Deployment
          namespace: orders-dev
          name: orders
          status: Synced
          message: deployment.apps/orders configured
~~~

Đây là ví dụ giả lập; output thật có thể chứa trường khác và không phải trường nào cũng hiện ở mọi giai đoạn.

### Các phase chính

| Phase | Cách hiểu |
|---|---|
| `Running` | Thao tác đang tiến hành hoặc đang chờ điều kiện |
| `Terminating` | Thao tác đang trong quá trình kết thúc theo yêu cầu |
| `Succeeded` | Thao tác đã kết thúc thành công theo cơ chế operation |
| `Failed` | Thao tác kết thúc không đạt yêu cầu |
| `Error` | Có lỗi xử lý operation cần đọc chi tiết |

Các mã phase được định nghĩa riêng với mã sync và health. Không dùng health Degraded như thể nó là một giá trị operation phase. [Sync Operation Types](https://raw.githubusercontent.com/argoproj/argo-cd/master/gitops-engine/pkg/sync/common/types.go)

### Running chưa chắc là kẹt

Cần xem:

- Operation bắt đầu từ lúc nào.
- Message đang chờ gì.
- Hook hoặc sync wave nào đang xử lý.
- Có tài nguyên chưa sẵn sàng không.
- Retry/backoff có đang có hiệu lực không.
- Các mốc và resource result có tiến triển không.

Thời gian dài hơn bình thường là lý do điều tra, không tự là bằng chứng cần hủy hoặc Force sync.

### Failed và Error không đủ để kết luận lớp lỗi

Cả hai đều cần message, syncResult và log có ngữ cảnh. Đừng áp một quy tắc cứng như “Failed luôn do người dùng, Error luôn do hạ tầng”.

Có thể đã apply thành công một phần tài nguyên trước khi operation không thành công. Phải kiểm tra live state trước khi chọn bước tiếp theo.

## 7. Phân biệt operation request và operationState

Đối tượng Application có thể có một yêu cầu ở trường top-level `operation`. Trong `status.operationState.operation` là thông tin của operation được controller ghi nhận trong trạng thái.

Hai nơi không nên được đọc như một trường duy nhất:

| Vị trí | Câu hỏi |
|---|---|
| `operation` | Có yêu cầu thao tác đang được gửi/đợi xử lý không? |
| `status.operationState` | Controller đang hoặc gần nhất đã xử lý thao tác nào, kết quả gì? |
| `status.history` | Những mục lịch sử được giữ lại theo cơ chế hiện hành là gì? |

Trong giai đoạn chuyển tiếp, một yêu cầu mới có thể xuất hiện trong khi status còn phản ánh thao tác trước đó. Cần đối chiếu revision và thời gian.

### Không có operationState có thể là bình thường

Application vừa tạo chưa có operation được ghi nhận không nhất thiết là lỗi. Với manual sync, hệ thống có thể đã so sánh nhưng chưa ai yêu cầu áp dụng.

Một policy không cho phép hoặc điều kiện nguồn chưa hợp lệ cũng cần được đọc riêng trước khi kết luận controller không hoạt động.

## 8. Đọc kết quả từng resource trong operation

Trong `operationState.syncResult.resources`, chú ý:

- Group, kind, namespace, name.
- Status và message.
- Sync phase nếu có.
- Hook type và hook phase nếu có.
- Những tài nguyên đã xử lý trước điểm thất bại.

Mã kết quả tài nguyên thường gặp:

| Kết quả | Điều cần hiểu |
|---|---|
| `Synced` | Tài nguyên được xử lý theo kết quả sync được báo |
| `SyncFailed` | Có lỗi đồng bộ tài nguyên; đọc message |
| `Pruned` | Tài nguyên đã được xử lý xóa trong thao tác |
| `PruneSkipped` | Việc prune chưa được thực hiện; đọc lý do |

Với hook, các trường hook phase/type có ý nghĩa riêng. Không giả định status trống của một hook có nghĩa “không có lỗi” hoặc “chưa được hệ thống biết tới”.

### Ví dụ apply bị từ chối

~~~yaml
syncResult:
  resources:
    - group: apps
      kind: Deployment
      namespace: orders-dev
      name: orders
      status: SyncFailed
      message: "<loi-Forbidden-hoac-admission-cua-Kubernetes>"
~~~

Hướng điều tra là quyền của danh tính thực thi hoặc policy tại Kubernetes theo nội dung thật. Người gọi có quyền sync ở Argo CD không tự giải quyết quyền API cluster.

### Ví dụ hook chưa xong

Một Job PreSync hoặc PostSync có thể giữ operation chưa hoàn tất. Cần đọc phase của hook rồi kiểm tra Job/Pod tương ứng, thay vì chỉ nhìn Deployment đang chạy.

Phases và waves quyết định điều kiện và thứ tự áp dụng; position của file trong Git không thay cơ chế này. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

## 9. status.resources và syncResult.resources khác nhau

| Dữ liệu | Ý nghĩa |
|---|---|
| `status.resources` | Trạng thái các tài nguyên được quản lý đang được phản ánh |
| `operationState.syncResult.resources` | Kết quả các tài nguyên trong operation liên quan |
| Cây tài nguyên | Quan hệ và dữ liệu tài nguyên gốc/con phục vụ quan sát |
| Live object trong Kubernetes | Đối tượng và status thực tế tại cluster ở thời điểm đọc |

Một resource result thành công từ operation hôm qua không chứng minh Pod hiện tại đang khỏe.

Ngược lại, live resource có thể đã được sửa hoặc khôi phục sau một operation thất bại. Kết quả operation cũ vẫn cần được hiểu như thông tin lịch sử của thao tác đó.

### Tài nguyên con và health

ReplicaSet/Pod thường do Kubernetes sinh từ Deployment, không phải mỗi đối tượng đều có một manifest Git riêng. Muốn điều tra lỗi container, đi từ tài nguyên được quản lý xuống cây hoặc đọc Kubernetes trực tiếp với quyền phù hợp.

Tùy policy project, tracking và bộ lọc, cây có thể không hiển thị mọi thứ mà người dùng kỳ vọng. Không thấy một node chưa đủ để kết luận đối tượng đã bị xóa.

## 10. Đọc revision và thời gian cùng nhau

Một lần vận hành có ít nhất các mốc:

~~~text
T0: Commit cấu hình được chấp nhận
T1: Argo CD so sánh với revision mới
T2: Operation bắt đầu
T3: Các tài nguyên được xử lý
T4: Operation kết thúc hoặc báo lỗi
T5: Quan sát health và kết quả phục vụ
~~~

Không phải mọi luồng có thứ tự mốc hiển thị hoàn toàn như trên. Một số cập nhật xảy ra chồng lấn, và nguồn có thể đổi tiếp.

### Những trường nên đối chiếu

| Trường | Dùng để làm gì? |
|---|---|
| Revision mong đợi của công việc | Chuẩn đối chiếu lần phát hành |
| `status.sync.revision/revisions` | Nguồn đã được so sánh |
| `operationState.operation.sync` | Revision/tham số được yêu cầu |
| `operationState.syncResult` | Revision của thao tác được ghi nhận |
| `startedAt/finishedAt` | Khoảng thời gian operation |
| `conditions[].lastTransitionTime` nếu có | Mốc liên quan điều kiện |
| `reconciledAt` nếu có | Mốc liên quan lần đối soát |

Một giá trị resourceVersion Kubernetes không phải timestamp và không phải Git SHA.

### Không dùng một timestamp làm heartbeat tuyệt đối

Các trường thời gian có semantics riêng theo API và phiên bản. Chẳng hạn, mốc đối soát không tự chứng minh mọi health check, request người dùng hoặc dependency bên ngoài đều vừa được kiểm tra.

Khi nghi dữ liệu cũ, xác định controller còn hoạt động không, có lỗi quan sát không và lần refresh phù hợp thay đổi dữ liệu thế nào.

## 11. Lấy snapshot bằng CLI và PowerShell

Trước hết đọc trạng thái hiện có:

~~~powershell
argocd app get orders-dev --show-operation
argocd app get orders-dev -o json
~~~

CLI hỗ trợ hiển thị operation cùng đầu ra JSON/YAML để xem chi tiết. Cờ refresh và hard-refresh có phạm vi khác nhau; không cần luôn dùng hard refresh cho mọi lần quan sát. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

### Một snapshot cho nhiều trường

~~~powershell
$applicationJson = argocd app get orders-dev -o json | Out-String

if ($LASTEXITCODE -ne 0) {
    throw 'Không lấy được Application; đọc lỗi CLI trước khi phân tích.'
}

$application = $applicationJson | ConvertFrom-Json

[pscustomobject]@{
    Name = $application.metadata.name
    AppNamespace = $application.metadata.namespace
    Project = $application.spec.project
    Sync = $application.status.sync.status
    ComparedRevision = $application.status.sync.revision
    Health = $application.status.health.status
    ReconciledAt = $application.status.reconciledAt
    OperationPhase = $application.status.operationState.phase
    OperationStarted = $application.status.operationState.startedAt
    OperationFinished = $application.status.operationState.finishedAt
    OperationRevision = $application.status.operationState.syncResult.revision
    OperationMessage = $application.status.operationState.message
}
~~~

Ví dụ tập trung vào Application một nguồn. Với nhiều nguồn, bổ sung danh sách revisions và thông tin nguồn tương ứng.

Một số trường có thể trống trước operation đầu hoặc do mô hình dữ liệu phiên bản. Không chuyển giá trị thiếu thành kết luận thành công.

### Conditions

~~~powershell
$application.status.conditions |
    Select-Object type, message, lastTransitionTime
~~~

### Kết quả tài nguyên của operation

~~~powershell
$application.status.operationState.syncResult.resources |
    Select-Object group, kind, namespace, name, status, message, syncPhase, hookType, hookPhase
~~~

### Tài nguyên đang được quản lý

~~~powershell
$application.status.resources |
    Select-Object group, kind, namespace, name, status, requiresPruning
~~~

Dữ liệu Application hoặc message có thể chứa thông tin hạ tầng, tên nguồn và tham số. Chỉ chia sẻ những trường cần thiết theo quyền của môi trường, không kèm credential hoặc toàn bộ output Secret.

## 12. Ma trận tình huống vận hành

| Sync | Health | Operation | Nhận định ban đầu |
|---|---|---|---|
| OutOfSync | Healthy | Chưa có thao tác mới | Workload có thể đang phục vụ, cấu hình mới hoặc drift chưa được áp dụng |
| Synced | Progressing | Running | Có thể đang chờ rollout/hook hoặc điều kiện tiếp theo |
| Synced | Degraded | Xem message và thời gian | Spec có thể khớp nhưng workload gặp lỗi |
| Unknown | Unknown hoặc dữ liệu cũ | Có thể chưa chạy | Đọc conditions về nguồn/so sánh |
| OutOfSync | Bất kỳ | Failed/Error | Xác định phần đã apply và nguyên nhân operation |
| Synced | Healthy | Failed cũ | Có thể đã khôi phục sau lỗi; đối chiếu revision và timeline |
| OutOfSync | Healthy | Succeeded trước đó | Có thay đổi mới hoặc drift sau lần thành công |
| Synced | Healthy | Succeeded | Cần xác nhận đúng revision và tiêu chí phục vụ để khép lại |

Bảng không phải quy tắc cố định về mọi tổ hợp có thể xuất hiện. Nó giúp chọn câu hỏi tiếp theo thay vì ép các trạng thái khác nhau thành một tín hiệu “xanh/đỏ”.

## 13. Quy trình điều tra từ tổng quan tới nguyên nhân

### Bước 1: Chốt đối tượng và công việc

Ghi instance, Application namespace, source/destination và revision mong đợi. Hỏi liệu đang điều tra lần phát hành mới hay một sự cố của workload đã chạy.

### Bước 2: Đọc điều kiện ngăn so sánh

Nếu Unknown hoặc có ComparisonError, ưu tiên nguồn, render và khả năng quan sát. Chưa có manifest mong muốn đáng tin thì sync lại có thể chỉ lặp lỗi.

### Bước 3: Đọc operation có liên quan

Đối chiếu revision và thời gian. Nếu Running, tìm điều kiện chờ. Nếu Failed/Error, tìm resource/hook đầu tiên có message hữu ích.

Không kết luận chỉ từ một dòng tổng hợp nếu còn danh sách tài nguyên chi tiết.

### Bước 4: Đi tới tài nguyên và Kubernetes

~~~powershell
argocd app resources orders-dev --output tree=detailed

kubectl --namespace orders-dev get deployment,replicaset,pod
kubectl --namespace orders-dev get events --sort-by=.metadata.creationTimestamp
kubectl --namespace orders-dev describe deployment orders
~~~

Các lệnh kubectl cần đúng kubecontext destination. Nếu lỗi ở Pod, xem Pod/event/log được phép truy cập của đúng phiên bản container.

### Bước 5: Sửa đúng nguồn và lớp lỗi

- Lỗi manifest: sửa Git/values/overlay có hiệu lực.
- Lỗi quyền: sửa policy hoặc credential của đúng chủ thể.
- Lỗi kết nối: xử lý mạng/CA/proxy/credential tương ứng.
- Lỗi runtime: nhóm ứng dụng xử lý cấu hình, artifact hoặc dependency.
- Sai quyền sở hữu: thiết kế lại nơi quản lý trường hoặc tài nguyên.

### Bước 6: Xác nhận kết quả mới

Sau thay đổi, đọc lại revision, conditions, operation và health. Không chỉ kiểm tra message cũ đã biến mất.

Nếu dùng refresh, nhớ auto-sync có thể thực thi theo policy khi đánh giá mới phát hiện khác biệt.

## 14. Chờ điều kiện trong automation

Ví dụ:

~~~powershell
argocd app wait orders-dev --sync --health --timeout 180
~~~

CLI hỗ trợ chờ sync, health, operation và một số điều kiện khác với timeout. Chọn điều kiện đúng mục tiêu và xử lý mã thoát của lệnh. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

### Chưa đủ nếu branch đang di chuyển

Một job có thể thấy Application Healthy nhưng ở revision khác revision công việc đang muốn xác nhận.

Automation cần:

1. Biết revision hoặc bộ revisions mong đợi.
2. Xác nhận kết quả so sánh/operation liên quan.
3. Chờ điều kiện tài nguyên.
4. Thực hiện kiểm tra dịch vụ cần thiết.
5. Báo rõ lý do nếu không đạt trong thời hạn.

### Timeout không tự là nguyên nhân gốc

Nếu hết thời gian, thu thập snapshot và thông báo đang chờ. Không chỉ tăng timeout hoặc retry vô hạn nếu một Pod luôn CrashLoopBackOff hoặc một quyền luôn bị từ chối.

## 15. Các cách đọc sai cần tránh

| Cách đọc | Vấn đề |
|---|---|
| Chỉ xem Synced | Bỏ qua health, revision và lỗi nghiệp vụ |
| Chỉ xem Healthy | Có thể bỏ qua cấu hình mới chưa được áp dụng |
| Coi operationState là thao tác vừa gửi | Có thể đang đọc kết quả cũ |
| Coi conditions là log đầy đủ | Các điều kiện có thể được cập nhật/xóa |
| Tự map mọi Error thành lỗi Argo CD nội bộ | Cần message và điểm thất bại cụ thể |
| Coi không có operationState là hỏng | Có thể chưa có operation đầu |
| Thấy một resource Synced rồi kết luận mọi resource thành công | Operation có thể thành công một phần trước khi lỗi |
| Dùng timestamp không rõ semantics để kết luận controller chết | Cần nhiều bằng chứng và hiểu trường |
| Patch status để hết cảnh báo | Che bằng chứng và không sửa nguyên nhân |
| Chạy Force/Replace khi chưa đọc lỗi | Có thể làm thay đổi phạm vi và vòng đời tài nguyên |

## 16. Thực hành đọc một snapshot

Dùng Application dev hoặc dữ liệu giả lập được cung cấp. Không cần tạo sự cố trên hệ thống thật.

1. Ghi nguồn–đích và revision mong đợi.
2. Lấy một JSON snapshot.
3. Giải thích sync, health và operation bằng ba câu riêng.
4. Đọc toàn bộ conditions có trong snapshot.
5. Xác định operation đang chạy hay là kết quả đã hoàn tất.
6. Tìm resource/hook cần điều tra đầu tiên.
7. Vẽ timeline dựa trên các mốc thật có sẵn.
8. Chọn lệnh đọc tiếp theo và giải thích mục đích.
9. Ghi điều kiện cần đạt để coi vấn đề đã được giải quyết.

Mẫu kết quả:

~~~text
Application và instance:
Nguồn/đích:
Revision mong đợi:
Revision đang so sánh:
Revision operation:

Sync:
Health:
Conditions cần xử lý:
Operation phase và khoảng thời gian:
Resource/hook liên quan:
Nhận định có bằng chứng:
Điều chưa biết:
Bước đọc tiếp theo:
Điều kiện xác minh hoàn tất:
~~~

Bài thực hành hoàn tất khi bạn có thể nói rõ hệ thống đang không khớp cấu hình, đang chờ một thao tác, gặp lỗi ở một lớp cụ thể hay đã đạt điều kiện phục vụ cần thiết, đồng thời chỉ ra dữ liệu hỗ trợ cho nhận định đó.
