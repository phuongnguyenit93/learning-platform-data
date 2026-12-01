# Phân biệt refresh và hard refresh

Refresh yêu cầu Argo CD đối chiếu lại Application. Hard refresh bổ sung yêu cầu làm mới các cache liên quan, đặc biệt là cache manifests dùng để tạo desired state. Hai thao tác giúp có dữ liệu so sánh mới; sync mới là thao tác đưa desired state vào cluster theo chính sách triển khai.

Điểm cần nhớ trong vận hành: refresh có thể phát hiện một diff mới. Nếu Application đang bật auto-sync, controller có thể tiếp tục triển khai theo chính sách đó. Vì vậy, cần hiểu cả loại refresh lẫn chính sách của Application trước khi dùng để điều tra.

Bài học hướng dẫn chọn thao tác phù hợp, đọc bằng chứng sau refresh và thực hành bằng ConfigMap trong môi trường lab.

## 1. Tách dữ liệu nguồn, desired và live

Một lần so sánh liên quan ba lớp:

| Lớp | Ví dụ | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Nguồn được khai báo | Repository, revision, path, chart, values | Argo CD đang được yêu cầu đọc gì? |
| Desired manifests | ConfigMap được tạo từ nguồn | Kết quả render mong muốn hiện là gì? |
| Live resources | ConfigMap đang có trong Kubernetes | Cluster hiện có cấu hình nào? |

Argo CD dùng cache để giảm chi phí tải nguồn, tạo manifests và quan sát cluster. Không phải mỗi lần mở trang Application đều tải và render lại toàn bộ mọi thứ từ đầu.

Có thể hình dung:

~~~mermaid
flowchart LR
    A["Source và revision"] --> B["Render hoặc lấy manifests cache"]
    B --> C["Desired manifests"]
    D["Cluster và cache quan sát live"] --> E["Compare"]
    C --> E
    E --> F["Sync status, health, conditions"]
    F --> G["Sync nếu có yêu cầu/chính sách phù hợp"]
~~~

Khi thông tin hiển thị có vẻ cũ, cần xác định lớp nào chưa đúng. Sửa cache không thay thế việc sửa URL nguồn, revision, quyền truy cập hay lỗi workload.

## 2. Refresh thông thường làm gì?

CLI:

~~~powershell
argocd app get orders-dev --refresh
~~~

`--refresh` yêu cầu làm mới dữ liệu Application khi lấy thông tin. Controller thực hiện quá trình reconcile/compare liên quan; các cache còn hợp lệ vẫn có thể được sử dụng.

Vì vậy, refresh thông thường phù hợp khi muốn Argo CD kiểm tra lại nguồn và trạng thái mà không chủ động yêu cầu bỏ cache manifests hợp lệ của lần render trước.

Một commit mới trên branch đang theo dõi thường cung cấp revision mới để tạo hoặc chọn desired manifests tương ứng. Không cần dùng hard refresh như nghi thức bắt buộc cho mọi commit.

Tuy nhiên, refresh không hứa rằng:

- Revision được pin sẽ tự chuyển sang branch mới nhất.
- Tất cả dependency bên ngoài được tải lại theo cách bạn kỳ vọng.
- Lỗi auth hoặc lỗi template sẽ được sửa.
- Live resources sẽ được cập nhật ngay lập tức.

Ý nghĩa chính thức của các flag được mô tả trong [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

## 3. Hard refresh khác ở cache nào?

CLI:

~~~powershell
argocd app get orders-dev --hard-refresh
~~~

CLI mô tả hard refresh là làm mới dữ liệu Application cùng target manifests cache. Tài liệu annotation hiện tại mô tả giá trị `hard` yêu cầu invalidation manifest cache và target cluster state cache trước khi refresh. Xem [annotation refresh](https://argo-cd.readthedocs.io/en/stable/user-guide/annotations-and-labels/#refresh).

Có thể đọc khác biệt như sau:

| Điểm | Refresh | Hard refresh |
| --- | --- | --- |
| Yêu cầu đối chiếu lại Application | Có | Có |
| Có thể tái sử dụng manifests cache còn hợp lệ | Có | Yêu cầu làm mới cache manifests liên quan |
| Hữu ích khi nghi kết quả render/cache không phản ánh đầu vào hiện tại | Bước kiểm tra ban đầu | Bước kiểm tra có chủ đích |
| Tự thay đổi targetRevision trong spec | Không | Không |
| Là lệnh yêu cầu sync thủ công | Không | Không |
| Có thể dẫn đến auto-sync theo chính sách hiện có | Có | Có |

Hard refresh không phải lệnh xóa toàn bộ Redis, restart repo-server hoặc clone lại mọi repository trên hệ thống. Nó gửi yêu cầu cho Application được chọn; cách làm mới dữ liệu bên dưới do controller và cơ chế cache của phiên bản triển khai xử lý.

Tương tự, không coi hard refresh là bảo đảm mọi plugin, credential helper hoặc dịch vụ ngoài đều bỏ cache riêng. Nếu có tooling tùy biến, cần hiểu cả hành vi cache của tooling đó.

## 4. Vì sao có cache manifests?

Sinh manifests có thể cần clone Git, tải chart, đọc dependencies, chạy Helm, Kustomize hoặc plugin. Nếu đầu vào không đổi, tái sử dụng kết quả giúp giảm tải đáng kể.

Argo CD giả định manifests thường thay đổi theo nguồn và những đầu vào đã biết. Tài liệu vận hành nêu remote base Kustomize hoặc chart bị thay nội dung mà không tăng version có thể khiến nội dung mong muốn đổi trong khi revision/version ở nguồn chính không đổi. Xem [High Availability — repo-server](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#argocd-repo-server).

Điều này giải thích một trường hợp dùng hard refresh:

~~~text
Revision ứng dụng chính: không đổi
Remote base mà ứng dụng tham chiếu: đã đổi
Kết quả render được cache: có thể vẫn là bản trước
Hard refresh: yêu cầu tính lại theo cơ chế làm mới cache
~~~

Cache có thời gian sống và điều kiện invalidation; chu kỳ kiểm tra nguồn không đồng nghĩa thời gian sống manifests cache. Không suy ra rằng controller chỉ có thể thấy commit mới sau khi toàn bộ cache hết hạn.

Nếu phải hard refresh thường xuyên vì dependency thay đổi sau cùng một revision, nên đánh giá tính bất biến của đầu vào. Pin remote base, giữ chart version đúng nội dung và quản lý dependency giúp kết quả dễ tái tạo hơn.

## 5. Refresh khác sync như thế nào?

Giả sử Git mong muốn:

~~~yaml
data:
  MESSAGE: from-git-v2
~~~

Live ConfigMap vẫn là:

~~~yaml
data:
  MESSAGE: from-git-v1
~~~

Refresh có thể cập nhật kết quả so sánh thành `OutOfSync`. Nó chưa phải yêu cầu sync thủ công để đổi ConfigMap live sang v2.

Lệnh sync là thao tác khác:

~~~powershell
argocd app sync orders-dev
~~~

Lệnh này thay đổi cluster theo phạm vi, lựa chọn và chính sách tương ứng. Không chạy chỉ để xem trạng thái nếu mục tiêu hiện tại là điều tra.

Tuy vậy, khi auto-sync bật, quy trình có thể tiếp tục:

~~~text
Refresh → phát hiện desired/live khác nhau → controller xét auto-sync → sync
~~~

Vì vậy, cách nói chính xác là refresh không phải nút apply thủ công, nhưng không có bảo đảm “refresh luôn không thể dẫn đến thay đổi workload”. Cần kiểm tra auto-sync, sync windows và các chủ thể quản lý Application.

Chính sách tự động và self-heal được mô tả tại [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 6. So sánh với các thao tác dễ nhầm

| Thao tác | Phạm vi chính |
| --- | --- |
| Tải lại trang trình duyệt | Làm mới giao diện và các yêu cầu đọc của trình duyệt |
| Application refresh | Yêu cầu Argo CD đối chiếu lại Application |
| Application hard refresh | Đối chiếu lại cùng yêu cầu làm mới cache liên quan |
| Application sync | Triển khai desired manifests vào cluster |
| Restart Deployment workload | Tạo hoạt động rollout của workload |
| Restart repo-server/controller | Tác động tiến trình dịch vụ Argo CD |
| Refresh ApplicationSet | Yêu cầu controller ApplicationSet cập nhật việc sinh Application |

F5 trong trình duyệt không tương đương annotation `refresh: hard` trên Application. Ngược lại, hard refresh không restart Pod ứng dụng như một rollout restart.

Refresh Application không tự làm ApplicationSet thay template hoặc chọn lại danh sách cluster. Nếu source hoặc policy của Application bị ApplicationSet ghi lại, cần xử lý ở nguồn tạo Application.

Không dùng restart dịch vụ Argo CD như bước tiếp theo mặc định sau khi một refresh chưa cho kết quả mong đợi. Trước hết đọc conditions, revision và lỗi xử lý để xác định vấn đề.

## 7. Dùng CLI theo một chuỗi quan sát ngắn

Bắt đầu bằng trạng thái hiện có:

~~~powershell
argocd app get orders-dev
argocd app get orders-dev --show-operation
~~~

Nếu cần dữ liệu comparison mới:

~~~powershell
argocd app get orders-dev --refresh
~~~

Sau đó đọc desired manifests và diff:

~~~powershell
argocd app manifests orders-dev
argocd app diff orders-dev
~~~

Nếu bằng chứng cho thấy cần làm mới cache render:

~~~powershell
argocd app get orders-dev --hard-refresh
argocd app manifests orders-dev
argocd app diff orders-dev
~~~

Thay `orders-dev` bằng Application cần kiểm tra. Với Applications ngoài namespace control plane, chọn đúng namespace bằng tùy chọn CLI phù hợp, ví dụ:

~~~powershell
argocd app get orders-dev --app-namespace team-orders --refresh
~~~

Không cần truyền cả `--refresh` và `--hard-refresh` cho cùng một yêu cầu. Chọn rõ mục tiêu của lần kiểm tra và ghi loại refresh đã thực hiện.

Lệnh có thể chờ xử lý hoặc gặp timeout. Một lỗi timeout khi lấy kết quả refresh không đồng nghĩa một operation sync đã thất bại; cần xem controller, conditions và trạng thái operation thật.

## 8. Dùng annotation khi thao tác qua Kubernetes API

Refresh thông thường:

~~~powershell
kubectl -n argocd annotate application orders-dev argocd.argoproj.io/refresh=normal --overwrite
~~~

Hard refresh:

~~~powershell
kubectl -n argocd annotate application orders-dev argocd.argoproj.io/refresh=hard --overwrite
~~~

Các lệnh sửa metadata Application để gửi yêu cầu cho controller; namespace phải là nơi Application tồn tại, không nhất thiết là namespace workload.

Controller gỡ annotation sau khi xử lý theo cơ chế refresh. Tài liệu còn mô tả annotation timestamp đi kèm cho việc nhận diện yêu cầu; không cần tự đặt một timestamp tùy ý để sử dụng hai lệnh mẫu. Xem [Annotations and Labels](https://argo-cd.readthedocs.io/en/stable/user-guide/annotations-and-labels/).

Không đưa annotation `refresh: hard` vào template Git duy trì lâu dài như một cấu hình thường trực. Một nguồn quản lý liên tục thêm lại annotation sau khi controller gỡ có thể tạo nhiều yêu cầu không cần thiết.

Việc annotation biến mất không chứng minh ứng dụng Healthy hoặc sync thành công. Cần kiểm tra kết quả comparison và conditions. Một yêu cầu đã được xử lý vẫn có thể kết thúc bằng lỗi sinh manifests.

Nếu Application đang bị skip reconcile hoặc controller không xử lý được hàng đợi, chỉ thêm annotation chưa bảo đảm yêu cầu sẽ được hoàn tất.

## 9. Dùng UI và hiểu dữ liệu đang hiển thị

Trong màn hình chi tiết Application, giao diện thường có thao tác Refresh và lựa chọn Hard Refresh trong khu vực tương ứng. Vị trí có thể khác theo phiên bản, nên kiểm tra đúng tên thao tác trước khi chọn.

Sau khi yêu cầu:

1. Xác nhận không còn trạng thái đang xử lý yêu cầu, nếu UI có hiển thị.
2. Kiểm tra source/revision mà Application đang quan sát.
3. Đọc sync status, health và conditions.
4. Xem diff và manifests của những resource liên quan.
5. Nếu có operation, đối chiếu thời điểm với lần refresh.

Không kết luận refresh lỗi chỉ vì nhãn vẫn là `OutOfSync`. Nếu desired và live thật sự khác nhau, giữ trạng thái đó là kết quả đúng.

Tương tự, một Application có thể tiếp tục `Degraded` sau hard refresh vì Pod vẫn lỗi. Refresh giúp đánh giá lại tình trạng; nó không sửa image, cấu hình ứng dụng hay kết nối cơ sở dữ liệu.

## 10. Đọc bằng chứng sau refresh

Có thể xem một snapshot chọn lọc:

~~~powershell
$appState = kubectl -n argocd get application orders-dev -o json | ConvertFrom-Json

[pscustomobject]@{
  ReconciledAt = $appState.status.reconciledAt
  SyncStatus = $appState.status.sync.status
  Revision = $appState.status.sync.revision
  Health = $appState.status.health.status
  OperationPhase = $appState.status.operationState.phase
  OperationStarted = $appState.status.operationState.startedAt
  OperationFinished = $appState.status.operationState.finishedAt
}

$appState.status.conditions | Select-Object type, message
~~~

Với multi-source, kiểm tra `status.sync.revisions` cùng `status.sync.comparedTo.sources` thay cho chỉ một revision. Một source Git values hoặc dependency thay đổi có thể ảnh hưởng desired state dù source đầu tiên không đổi.

`operationState` có thể là operation trước đó. Không dùng một phase `Succeeded` cũ để chứng minh lần refresh hiện tại đã render đúng hoặc đã triển khai một revision mới.

`reconciledAt` là dấu mốc tham khảo của quá trình reconcile, không phải một bảng kiểm độc lập cho mọi loại lỗi. Đối chiếu cùng revision, conditions và nội dung manifests. Hành vi cập nhật status chi tiết có thể khác theo phiên bản và cấu hình.

Khi thông tin live có vẻ không đúng, kiểm tra resource trực tiếp bằng đúng kube context và namespace. Việc nhìn nhầm cluster hoặc resource trùng tên không được sửa bằng hard refresh.

## 11. Khi nào nên dùng hard refresh?

Một số trường hợp có lý do rõ ràng:

**Nghi cache manifests đang phản ánh đầu vào trước.** Ví dụ source chính giữ revision nhưng dependency mutable đã đổi. Hard refresh giúp kiểm tra lại kết quả render.

**Đã sửa nguyên nhân lỗi sinh manifests và cần kiểm tra lại.** Chẳng hạn credential hoặc môi trường render được sửa nhưng kết quả cũ còn xuất hiện. Hard refresh có thể yêu cầu lại bước tạo manifests; nó không thay thế việc sửa auth/trust thật.

**So sánh local và Argo CD không khớp sau khi đã xác nhận cùng đầu vào.** Kiểm tra revision, path, values, phiên bản công cụ và override trước. Nếu vẫn nghi cache, hard refresh là một phép kiểm tra có chủ đích.

**Nghi dữ liệu quan sát target không còn phù hợp.** Hard refresh được mô tả có yêu cầu làm mới target cluster state cache. Nhưng nếu watch, quyền hoặc mạng cluster đang hỏng, cần sửa nguyên nhân đó thay vì liên tục refresh.

Không cần hard refresh chỉ vì muốn chuyển trạng thái sang màu xanh. Kết quả đúng có thể là OutOfSync, Unknown hoặc một condition lỗi cần được điều tra.

## 12. Những trường hợp hard refresh không giải quyết

| Trường hợp | Vì sao refresh không đủ? |
| --- | --- |
| Application pin commit A nhưng người dùng muốn commit B | Cần cập nhật source revision có thẩm quyền |
| File values bị parameter ghi đè | Phải sửa hoặc bỏ override đúng chỗ |
| AppProject không cho phép source/destination | Cần sửa chính sách hoặc chọn nguồn/đích phù hợp |
| Git token không có quyền đọc | Cần credential và scope đúng |
| Image không tồn tại hoặc node thiếu quyền kéo | Cần xử lý image/workload |
| Live drift đang bị ignore trong diff | Refresh vẫn áp dụng quy tắc so sánh hiện có |
| ApplicationSet ghi lại spec cũ | Cần cập nhật template hoặc generator có thẩm quyền |
| Cluster watch hoặc API không truy cập được | Cần xử lý kết nối, quyền và cache observer |
| Template sinh dữ liệu ngẫu nhiên | Cần đầu vào render ổn định |
| Operation đang lỗi apply hoặc hook | Cần đọc lỗi operation, không chỉ làm mới comparison |

Argo CD có cấu hình bỏ qua một số khác biệt hoặc giảm những update kích hoạt reconcile. Hard refresh không tự xóa các quy tắc đó. Tham khảo [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/) và [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/).

Một raw object lấy từ Kubernetes chứa nhiều status và metadata hệ thống. Không phải mọi khác biệt so với file Git đều được Argo CD coi là drift. Đọc phép so sánh và cấu hình ignore trước khi kết luận cache sai.

## 13. Polling, webhook và cache có vai trò khác nhau

Refresh có thể xuất phát từ nhiều nguyên nhân: kiểm tra định kỳ, sự kiện resource, thay đổi Application, webhook hoặc yêu cầu thủ công.

Webhook giúp thông báo có sự kiện nguồn để Argo CD xử lý sớm hơn so với chỉ đợi chu kỳ kiểm tra. Nó không phải lệnh sync trực tiếp và không mặc định biến mọi yêu cầu thành hard refresh. Tham khảo [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/).

Nếu commit mới chỉ được nhận sau khi người dùng bấm refresh, cần kiểm tra:

- Application có theo đúng branch và path không.
- Webhook có tới đúng endpoint và khớp repository không.
- Có cấu hình giới hạn path làm sự kiện bị bỏ qua không.
- Chu kỳ reconcile và hàng đợi có phù hợp không.
- Controller hoặc repo-server có lỗi không.

Đừng lập lịch hard refresh tất cả Application mỗi vài giây chỉ để che lỗi webhook hoặc dependency không bất biến. Sinh lại manifests và làm mới quan sát cluster có chi phí CPU, mạng, API và thời gian xử lý.

Trong sự cố ảnh hưởng nhiều Application, thu thập dữ liệu rồi xác định phạm vi trước khi tạo một đợt hard refresh đồng loạt. Một Application nhỏ build nhanh không đại diện cho chi phí của repository lớn hay plugin nặng.

## 14. Bài thực hành: refresh phát hiện khác biệt nhưng chưa sync

Repository lab:

~~~text
runtime-config/
└── refresh-lab/
    └── configmap.yaml
~~~

`configmap.yaml` ban đầu:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: refresh-demo
data:
  MESSAGE: from-git-v1
~~~

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: refresh-lab
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/runtime-config.git
    targetRevision: main
    path: refresh-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: refresh-lab
~~~

Thay URL, chuẩn bị project, kết nối repo và namespace đích. Application mẫu chưa bật auto-sync.

Các bước:

1. Tạo Application và kiểm tra desired ConfigMap v1.
2. Sync lần đầu trong môi trường lab để có baseline live v1.
3. Đổi Git thành `MESSAGE: from-git-v2`, commit và push.
4. Chạy refresh thông thường.
5. Xem desired manifests, diff và live ConfigMap.
6. Chỉ sync sau khi đã quan sát sự khác biệt.

Các lệnh quan sát:

~~~powershell
argocd app get refresh-lab --refresh
argocd app manifests refresh-lab
argocd app diff refresh-lab
kubectl -n refresh-lab get configmap refresh-demo -o yaml
~~~

Kết quả cần giải thích: desired có thể là v2 trong khi live vẫn là v1 và Application OutOfSync. Sau đó hard refresh có thể tiếp tục cho cùng kết quả, vì cache không phải nguyên nhân giữ live ở v1.

Nếu một cơ chế tự động đã sync, kiểm tra policy thật của Application và nguồn quản lý nó. Đừng sửa mô tả quan sát thành “refresh tự apply” khi thực tế là auto-sync.

## 15. Bài thực hành bổ sung: drift và đầu vào ngoài revision

**Thử drift live.** Sau khi baseline được xác nhận và auto-sync vẫn tắt, sửa `data.MESSAGE` của ConfigMap lab thành `live-only` bằng công cụ quản lý Kubernetes, ví dụ:

~~~powershell
kubectl -n refresh-lab edit configmap refresh-demo
~~~

Chạy refresh rồi đọc diff. Desired cần tiếp tục đến từ Git, live thể hiện thay đổi trực tiếp. Hard refresh không chuyển `live-only` thành trạng thái mới trong Git.

**Thử dependency mutable trong một lab riêng.** Một Kustomization có thể tham chiếu remote base theo branch:

~~~yaml
resources:
  - 'https://git.example.com/labs/shared-base.git//config?ref=lab-moving-base'
~~~

Giữ nguyên commit source chính, thay nội dung branch base rồi so sánh refresh thông thường và hard refresh. Tùy cache hiện tại, refresh thông thường có thể đã thấy nội dung mới hoặc còn dùng kết quả trước; không có yêu cầu rằng hai thao tác luôn phải cho output khác nhau.

Mục tiêu là xác định hard refresh có làm tính lại desired manifests trong điều kiện đang điều tra và ghi lại dependency đã dùng. Sau bài thử, chọn ref bất biến phù hợp nếu cần tái lập cấu hình.

Không retag chart hoặc đổi dependency dùng chung của môi trường thật chỉ để tạo tình huống cache. Các thử nghiệm phải dùng nguồn dành riêng cho lab.

## 16. Quy trình lựa chọn trong vận hành

Có thể dùng chuỗi quyết định:

~~~text
Dữ liệu trông cũ?
  → Xác nhận đúng Application, cluster, namespace và source revision
  → Kiểm tra policy tự động và operation
  → Refresh thông thường
  → Đọc conditions, desired manifests và live state
  → Nếu có lý do nghi cache render/target: hard refresh
  → So sánh bằng chứng trước/sau
  → Sửa nguồn, quyền hoặc workload theo nguyên nhân thực tế
~~~

Bằng chứng tối thiểu nên gồm:

~~~text
Application and namespace:
Argo CD version:
Requested source/revision:
Resolved revision(s):
Refresh type and time:
Sync policy:
Comparison result:
Conditions:
Desired/live difference:
Operation phase and time:
Reason hard refresh was used:
Observed result:
~~~

Bài học hoàn thành khi bạn chọn được refresh phù hợp với giả thuyết đang kiểm tra, phân biệt được việc làm mới comparison với triển khai và giải thích kết quả bằng revision, manifests, live state cùng chính sách của Application.
