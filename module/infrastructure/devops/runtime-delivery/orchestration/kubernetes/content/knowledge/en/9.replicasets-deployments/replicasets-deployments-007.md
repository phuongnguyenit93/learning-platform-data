# Theo dõi rollout status, history và revision của Deployment trong Kubernetes

## Mục tiêu học tập

Khi triển khai một phiên bản mới, Kubernetes không thay toàn bộ Pod trong một thao tác tức thời. **Deployment** điều phối một hoặc nhiều **ReplicaSet**, mỗi ReplicaSet quản lý nhóm Pod theo một mẫu khai báo. Quá trình chuyển từ Pod template cũ sang Pod template mới gọi là **rollout**. Người vận hành cần biết **rollout đang ở đâu**, **phiên bản nào từng được triển khai** và **khi nào nên hoàn nguyên** mà không nhầm việc API chấp nhận thay đổi với ứng dụng đã phục vụ an toàn.

Bài này thuộc chương **ReplicaSet và Deployment** trong lộ trình điều phối Kubernetes. Các kỹ năng theo dõi rollout liên hệ trực tiếp với Pod, Service, probes, scheduling, RBAC, autoscaling, giám sát và khắc phục sự cố workload theo nguyên tắc trạng thái mong muốn.

Sau khi học, bạn có thể:

1. Giải thích quan hệ **Deployment → ReplicaSet → Pod**, cách Deployment controller hòa giải trạng thái mong muốn và vì sao cần nhiều ReplicaSet khi cập nhật.
2. Phân biệt **revision** (lịch sử Pod template), **rollout** (quá trình chuyển phiên bản), **rollout status** (tiến độ) và **rollout history** (các revision còn được lưu).
3. Dùng `kubectl rollout status`, `kubectl rollout history` và `kubectl rollout history --revision=N` để quan sát một đợt triển khai.
4. Đọc `spec`, `status`, `conditions`, `generation`, `observedGeneration`, số replica và Events để chẩn đoán rollout.
5. Hiểu điều kiện tạo revision mới, ý nghĩa `revisionHistoryLimit`, `progressDeadlineSeconds`, chiến lược RollingUpdate, pause/resume và rollback.
6. Thực hành tạo một revision mới, quan sát rollout lỗi và khôi phục có kiểm soát trong namespace thử nghiệm.

## 1. Deployment, ReplicaSet và Pod: ai làm nhiệm vụ gì?

Một Deployment khai báo mẫu Pod và số lượng replica mong muốn. Deployment controller quản lý các ReplicaSet; ReplicaSet controller duy trì số Pod phù hợp với ReplicaSet. Scheduler gán Pod vào node, kubelet và container runtime thực sự chạy container.

~~~mermaid
flowchart TD
    M["Deployment web<br/>spec.replicas: 3<br/>spec.template: v2"]
    DC["Deployment controller<br/>điều phối RollingUpdate"]
    O["ReplicaSet web-old<br/>Pod template v1<br/>spec.replicas: 1"]
    N["ReplicaSet web-new<br/>Pod template v2<br/>spec.replicas: 2"]
    P1["Pod v1"]
    P2["Pod v2 A"]
    P3["Pod v2 B"]
    M --> DC
    DC --> O
    DC --> N
    O --> P1
    N --> P2
    N --> P3
~~~

Sơ đồ minh họa **thời điểm đang chuyển phiên bản**. Deployment có mục tiêu ba replica nhưng có thể tạm thời duy trì Pod từ nhiều ReplicaSet để tránh gián đoạn. Số lượng cụ thể phụ thuộc chiến lược `maxSurge`, `maxUnavailable`, tình trạng Pod và khả năng cluster.

### Vai trò của từng đối tượng

| Đối tượng | Trạng thái mong muốn | Trạng thái được quan sát | Khi nào kiểm tra? |
|---|---|---|---|
| **Deployment** | `spec.replicas`, `spec.template`, `spec.strategy` | `readyReplicas`, `updatedReplicas`, `availableReplicas`, `conditions` | Đánh giá tiến độ rollout và mức khả dụng của ứng dụng. |
| **ReplicaSet** | `spec.replicas` và Pod template cho một revision | `status.replicas`, `readyReplicas`, `availableReplicas` | Xem phiên bản cũ/mới hiện còn bao nhiêu Pod. |
| **Pod** | Container image, resources, volumes, probes, scheduling constraints | Pod conditions, container states, restart count, Events | Tìm nguyên nhân chưa Ready, Pending, image lỗi hoặc container crash. |

**Không chỉnh ReplicaSet được Deployment quản lý như một cách triển khai thường xuyên.** Deployment controller có thể hòa giải và ghi đè một số thay đổi. Nguồn quản lý mong muốn nên là manifest Deployment hoặc pipeline/GitOps phù hợp.

## 2. Revision của Deployment là gì?

**Revision** là số thứ tự dùng để nhận diện các lần thay đổi **Pod template** của Deployment. Kubernetes lưu lịch sử các revision thông qua các ReplicaSet tương ứng và annotation do controller quản lý, thường là `deployment.kubernetes.io/revision`.

Ví dụ dòng thời gian:

| Thao tác | Deployment Pod template | Revision thường quan sát | Có cần rollout Pod mới? |
|---|---|---:|---|
| Tạo Deployment với Nginx và cấu hình v1 | v1 | 1 | Có: khởi tạo lần đầu. |
| Thay `spec.template.spec.containers[*].image` sang image mới | v2 | 2 | Có. |
| Thay annotation trong `spec.template.metadata.annotations` | v3 | 3 | Có: Pod template đã đổi. |
| Chỉ scale `spec.replicas` từ 2 sang 4 | Giữ v3 | Giữ revision Pod template | Không tạo revision mới chỉ do scale; ReplicaSet hiện tại điều chỉnh số Pod. |
| Chỉ thay `metadata.labels` hoặc `metadata.annotations` của Deployment | Giữ v3 | Giữ revision Pod template | Thông thường không tạo rollout Pod mới. |

Số **1, 2, 3** ở bảng là ví dụ với Deployment mới, không có tác nhân khác sửa cùng lúc. Số revision thực tế không phải “phiên bản ứng dụng” hay tag image; nó là số mà **Deployment controller** quản lý, không nên tự gán bằng cách chỉnh annotation revision.

### Những thay đổi thường tạo revision mới

- Đổi image, lệnh chạy, biến môi trường, resource requests/limits, probes hoặc volume mounts trong `spec.template`.
- Sửa label/annotation của **Pod template** tại `spec.template.metadata`, ngay cả khi image vẫn như cũ.
- Dùng `kubectl rollout restart`: kubectl cập nhật một annotation thời gian bên trong Pod template, từ đó tạo một đợt rollout mới.

### Những thay đổi không tự tạo revision Pod template

- Scale `spec.replicas`, kể cả do HPA thay số replica qua scale subresource.
- Sửa annotation/label ở cấp `Deployment.metadata`, không phải `spec.template.metadata`.
- Đổi tham số của Deployment không nằm trong Pod template, chẳng hạn một số thiết lập chiến lược rollout; controller có thể phản ứng về tiến độ nhưng đó không phải một revision Pod template mới.

**Phân biệt:** `metadata.generation` là thế hệ của cấu hình khai báo Deployment do API server quản lý; `revision` là lịch sử Pod template mà Deployment controller quản lý. Chúng **không phải cùng một bộ đếm**: thay `spec.replicas` có thể tăng generation mà không tạo revision mới.

## 3. RollingUpdate vận hành như thế nào?

Deployment mặc định dùng chiến lược `RollingUpdate`: tăng dần số Pod của ReplicaSet mới và giảm dần ReplicaSet cũ. Có thể điều chỉnh cách chuyển thông qua:

~~~yaml
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 5
  progressDeadlineSeconds: 180
~~~

| Trường | Ý nghĩa | Điều cần chú ý |
|---|---|---|
| `replicas` | Tổng số Pod mong muốn khi ổn định | HPA hoặc tác nhân khác có thể điều chỉnh field này. |
| `maxSurge` | Số Pod được phép vượt mức replicas mong muốn trong rollout | `1` cho phép tạo thêm tối đa một Pod theo chiến lược, cần đủ tài nguyên node/quota. |
| `maxUnavailable` | Số Pod không khả dụng được phép trong rollout | `0` hướng đến giữ đủ Pod Available nếu Pod cũ vẫn khỏe. |
| `minReadySeconds` | Thời gian Pod cần liên tục Ready để được tính là Available | Pod Ready chưa chắc đã được tính Available ngay. |
| `progressDeadlineSeconds` | Giới hạn thời gian không có tiến triển được Deployment controller theo dõi | Controller báo rollout không tiến triển, **không tự rollback**. |

Hai trường `maxSurge` và `maxUnavailable` có thể là số nguyên hoặc tỷ lệ phần trăm. Với phần trăm, cách làm tròn là khác nhau: `maxSurge` được làm tròn lên, `maxUnavailable` làm tròn xuống. Không được đặt đồng thời cả hai về 0 trong RollingUpdate.

Với `maxUnavailable: 0`, một rollout bị lỗi có thể vẫn giữ các Pod cũ để phục vụ, còn Pod mới bị kẹt ở trạng thái chưa Ready. Nhưng **không có bảo đảm tuyệt đối không gián đoạn** khi node hỏng, phụ thuộc ngoài cluster lỗi, Pod cũ bị loại bỏ bất ngờ hoặc Service dataplane có vấn đề.

### Readiness và thời điểm một Pod được tính Available

Readiness probe, startup probe và container state quyết định thời điểm Pod Ready. Sau đó `minReadySeconds` có thể yêu cầu Pod duy trì Ready một khoảng thời gian trước khi được tính vào `availableReplicas` của Deployment.

Vì vậy:

~~~text
Container đang Running
    không đồng nghĩa
Pod đã Ready
    không đồng nghĩa
Deployment đã có đủ Available replicas
    không đồng nghĩa
Ứng dụng đạt SLO / chức năng nghiệp vụ
~~~

Lệnh `kubectl apply` thành công chỉ có nghĩa thay đổi tài nguyên API được chấp nhận. Cần theo dõi `rollout status` và xác minh ứng dụng sau khi rollout.

## 4. `kubectl rollout status`: theo dõi một đợt triển khai

Lệnh cơ bản:

~~~bash
kubectl -n rollout-lab rollout status deployment/web

# Giới hạn thời gian chờ của lệnh kubectl
kubectl -n rollout-lab rollout status deployment/web --timeout=180s

# Chỉ xem trạng thái hiện tại, không tiếp tục watch
kubectl -n rollout-lab rollout status deployment/web --watch=false
~~~

`kubectl rollout status` theo dõi tiến trình Deployment đang đạt trạng thái mong muốn. Đầu ra thường có các thông báo như:

~~~text
Waiting for deployment "web" rollout to finish: 1 out of 3 new replicas have been updated...
Waiting for deployment "web" rollout to finish: 2 of 3 updated replicas are available...
deployment "web" successfully rolled out
~~~

Đây là **minh họa kiểu thông báo**, không phải kết quả từ một cluster cụ thể. Nội dung có thể khác theo trạng thái và phiên bản kubectl.

### Ý nghĩa khi lệnh kết thúc

| Kết quả | Bạn được phép kết luận | Chưa được phép kết luận |
|---|---|---|
| Exit code 0, thông báo `successfully rolled out` | Deployment thỏa điều kiện hoàn tất rollout theo Kubernetes tại thời điểm quan sát. | Toàn bộ API nghiệp vụ, database, đường Internet và SLO đều khỏe. |
| Lệnh báo timeout | `kubectl` hết **ngân sách chờ của client** trước khi rollout hoàn tất. | Deployment đã vượt `progressDeadlineSeconds` hoặc sẽ không bao giờ phục hồi. |
| Lệnh báo deployment exceeded progress deadline | Controller đã đánh dấu rollout không tiến triển trong thời hạn cấu hình. | Kubernetes đã tự rollback ứng dụng. |
| Lệnh bị Forbidden hoặc không tới API | Quyền API hoặc đường kết nối gặp vấn đề. | Có thể kết luận trực tiếp rằng Pod ứng dụng đang lỗi. |

### `--timeout` và `progressDeadlineSeconds` là hai khái niệm khác nhau

- `kubectl rollout status --timeout=60s` quy định khoảng thời gian **client đợi** để lệnh trả kết quả. Khi hết 60 giây mà chưa hoàn tất, lệnh thoát lỗi; Deployment vẫn có thể tiếp tục rollout.
- `Deployment.spec.progressDeadlineSeconds: 180` là thời hạn **Deployment controller** dùng để nhận biết không có đủ tiến triển. Khi vượt deadline, controller có thể đặt condition `Progressing=False` với reason `ProgressDeadlineExceeded`. Nó không tự động hoàn nguyên.
- Khi Deployment **đang paused**, progress deadline không được dùng để đánh dấu lỗi tiến trình theo cách của rollout đang hoạt động.

Vì vậy, một lệnh status hết 60 giây trước khi deadline 180 giây **không phải bằng chứng** controller đã đánh dấu `ProgressDeadlineExceeded`.

### Chốt theo revision bằng `--revision`

Mặc định, lệnh `rollout status` theo dõi rollout mới nhất. Nếu người khác thay Pod template ngay trong lúc bạn đang theo dõi, lệnh có thể chuyển sang rollout mới hơn. Khi muốn kiểm chứng một revision cụ thể, dùng:

~~~bash
# Thay 2 bằng revision thực tế cần theo dõi
kubectl -n rollout-lab rollout status deployment/web --revision=2 --timeout=180s
~~~

Nếu revision được chốt bị thay thế bởi rollout mới trong lúc theo dõi, lệnh có thể báo rằng revision bạn chờ đã bị superseded thay vì âm thầm tuyên bố revision cũ hoàn tất. Điều này đặc biệt hữu ích trong CI/CD khi nhiều pipeline cùng triển khai vào một Deployment.

Không mặc định revision luôn là 2: phải xem lịch sử và ReplicaSet thực tế trước khi chọn tham số.

## 5. `kubectl rollout history`: lịch sử triển khai đang được giữ

Các lệnh thường dùng:

~~~bash
# Liệt kê revision còn trong lịch sử
kubectl -n rollout-lab rollout history deployment/web

# Xem Pod template của một revision cụ thể
kubectl -n rollout-lab rollout history deployment/web --revision=2

# Xem ReplicaSet và Pod tương ứng
kubectl -n rollout-lab get replicasets -l app=web -o wide
kubectl -n rollout-lab get pods -l app=web -o wide
~~~

Ví dụ danh sách lịch sử:

~~~text
deployment.apps/web
REVISION  CHANGE-CAUSE
1         Khoi tao Deployment web v1
2         Doi Pod template sang ban v2
3         Cap nhat image cua web
~~~

**Đây là đầu ra minh họa.** Cột `CHANGE-CAUSE` có thể hiện `<none>` nếu không có metadata phù hợp; Kubernetes không tự tạo bản mô tả nghiệp vụ đầy đủ cho từng revision. `rollout history --revision=N` cho bạn xem Pod template của revision được lưu, **không tự động** tạo một bản Git diff, changelog ứng dụng hoặc bằng chứng release đã vượt qua các bài kiểm thử.

### Cách revision gắn với ReplicaSet

Deployment thường quản lý một ReplicaSet cho mỗi Pod template khác nhau còn trong lịch sử:

- ReplicaSet của bản **đang chạy** có `spec.replicas` khác 0 và các Pod của nó.
- ReplicaSet của bản **cũ** thường được scale về 0 nhưng vẫn có thể được giữ để hỗ trợ rollback.
- Annotation `deployment.kubernetes.io/revision` trên ReplicaSet giúp controller nhận diện thứ tự revision; không sửa annotation do controller quản lý theo cách thủ công.
- `ownerReferences` xác định ReplicaSet thuộc Deployment nào. Nếu trong namespace có nhiều ReplicaSet cùng label, kiểm tra owner reference trước khi quy hết cho một Deployment.

~~~bash
kubectl -n rollout-lab get rs -l app=web -o yaml
kubectl -n rollout-lab describe deployment web
~~~

Trong YAML ReplicaSet, xem `metadata.annotations["deployment.kubernetes.io/revision"]`, `metadata.ownerReferences`, `spec.replicas` và `status`. Không nhầm số revision với phần hash của tên ReplicaSet; hash phục vụ phân biệt Pod template, không phải bộ đếm revision.

### Ghi lý do thay đổi bằng `kubernetes.io/change-cause`

Khi muốn hiển thị lý do triển khai trong lịch sử, có thể đặt annotation **được Kubernetes hỗ trợ** `kubernetes.io/change-cause` trên Deployment **trước khi tạo Pod template revision mới**:

~~~bash
# Ghi change-cause ở Deployment
kubectl -n rollout-lab annotate deployment web \
  kubernetes.io/change-cause="Cap nhat Pod template v2" --overwrite

# Sau đó mới thay đổi Pod template bằng manifest hoặc patch có kiểm soát
~~~

Deployment controller có thể sao chép change-cause vào metadata của ReplicaSet tương ứng, cho phép `rollout history` hiển thị cột này. Nếu gắn annotation **sau** khi revision đã được tạo, lịch sử revision cũ không nhất thiết có mô tả bạn vừa đặt.

Không dùng `kubectl --record` như phương pháp mặc định: tùy phiên bản, tùy chọn đó đã bị deprecate/loại bỏ. Với tổ chức thực, changelog đáng tin cậy nên nằm trong Git commit, CI/CD run, artifact digest và hệ thống triển khai, không chỉ một chuỗi annotation.

### `revisionHistoryLimit` ảnh hưởng rollback

~~~yaml
spec:
  revisionHistoryLimit: 5
~~~

Giá trị mặc định phổ biến của Deployment là **10**. Sau khi một rollout hoàn tất và controller dọn dẹp các ReplicaSet cũ, `revisionHistoryLimit` giới hạn số ReplicaSet **cũ** được giữ. Một ReplicaSet đã bị dọn sẽ không còn đủ Pod template để dùng `kubectl rollout undo --to-revision=N` với revision ấy.

- Đặt giá trị nhỏ giảm số ReplicaSet cũ được lưu, nhưng thu hẹp cửa sổ rollback qua Kubernetes API.
- Đặt `0` có thể loại bỏ lịch sử rollback sau khi đã dọn dẹp, **không** xóa tệp Git/image hoặc bản sao lưu riêng của tổ chức.
- Lịch sử có thể chưa được dọn ngay khi rollout đang lỗi hoặc chưa hoàn thành; `revisionHistoryLimit` không phải cam kết rằng số ReplicaSet đúng bằng một con số tại mọi thời điểm.
- Cơ chế rollback qua lịch sử Deployment **không thay thế** chiến lược lưu bản manifest, image digest, ConfigMap/Secret và dữ liệu.

## 6. Đọc `spec`, `status` và `conditions` khi rollout

Lệnh quan sát:

~~~bash
kubectl -n rollout-lab get deployment web -o yaml
kubectl -n rollout-lab describe deployment web
kubectl -n rollout-lab get rs -l app=web
kubectl -n rollout-lab get pods -l app=web -o wide
~~~

Ví dụ trạng thái **giả định** của Deployment mong muốn ba replica:

~~~yaml
metadata:
  generation: 4
spec:
  replicas: 3
status:
  observedGeneration: 4
  replicas: 4
  updatedReplicas: 2
  readyReplicas: 3
  availableReplicas: 3
  unavailableReplicas: 1
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
    - type: Progressing
      status: "True"
      reason: ReplicaSetUpdated
~~~

Số `status.replicas: 4` có thể xuất hiện trong RollingUpdate vì `maxSurge` cho phép tạo thêm Pod. `updatedReplicas: 2` nói rằng mới có hai Pod theo Pod template mới; số `availableReplicas: 3` có thể bao gồm Pod cũ đang còn phục vụ. Đây **không phải** rollout đã hoàn thành, dù `Available=True`.

| Trường/condition | Cách đọc trong khi rollout |
|---|---|
| `spec.replicas` | Số Pod mong muốn sau khi hội tụ, không nhất thiết là số Pod ở mọi thời điểm chuyển tiếp. |
| `status.replicas` | Tổng replica được controller ghi nhận; có thể lớn hơn `spec.replicas` do surge. |
| `status.updatedReplicas` | Pod thuộc template mới; chưa đồng nghĩa Ready/Available. |
| `status.readyReplicas` | Các Pod đã đạt Ready theo báo cáo. |
| `status.availableReplicas` | Pod đủ điều kiện Available, có thể cần qua `minReadySeconds`. |
| `status.unavailableReplicas` | Tín hiệu Pod chưa khả dụng trong trạng thái controller đang quan sát. |
| `metadata.generation` | Thế hệ thay đổi spec do API server quản lý. |
| `status.observedGeneration` | Thế hệ spec mà controller đã xử lý tới mức báo cáo; có thể trễ generation. |
| `conditions[Available]` | Có đạt ngưỡng khả dụng tối thiểu không; không đảm bảo mọi Pod đã cập nhật. |
| `conditions[Progressing]` | Rollout có tiến triển, đã hoàn tất hay đã vượt deadline tùy `status`, `reason`, `message`. |
| `conditions[ReplicaFailure]` | Có lỗi tạo/xóa replica mà controller nhận biết (ví dụ quota), nếu condition xuất hiện. |

Một điều cần nhớ: có `status.observedGeneration == metadata.generation` chỉ chứng minh controller đã nhận biết thế hệ spec mới; **không chứng minh** toàn bộ Pod đã Ready. Cần xem cả số replica, conditions và rollout status.

### Nhận diện đã hoàn tất so với chỉ đang tiến triển

Deployment có thể báo `Progressing=True` với các reason khác nhau:

- `NewReplicaSetCreated` hoặc `FoundNewReplicaSet`: đã tạo/tìm được ReplicaSet tương ứng Pod template mới.
- `ReplicaSetUpdated`: ReplicaSet được điều chỉnh trong tiến trình rollout.
- `NewReplicaSetAvailable`: revision mới đã đáp ứng điều kiện available theo controller.

Nếu rollout bị kẹt quá deadline, condition có thể thành:

~~~yaml
conditions:
  - type: Progressing
    status: "False"
    reason: ProgressDeadlineExceeded
~~~

Kubernetes **không tự rollback** chỉ vì condition này xuất hiện. Người vận hành hoặc công cụ triển khai có thể quyết định sửa lỗi, rollback hoặc ngừng triển khai sau khi phân tích.

## 7. `kubectl rollout undo`: hoàn nguyên an toàn theo revision

Các lệnh:

~~~bash
# Hoàn nguyên Deployment về Pod template của revision trước phù hợp
kubectl -n rollout-lab rollout undo deployment/web

# Hoàn nguyên tới một revision còn được lưu cụ thể
kubectl -n rollout-lab rollout undo deployment/web --to-revision=2
~~~

**Không chạy cả hai lệnh liên tiếp trong cùng tình huống nếu không có mục đích rõ.** Đây là những lựa chọn khác nhau. Trước khi undo, kiểm tra:

~~~bash
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab rollout history deployment/web --revision=2
kubectl -n rollout-lab get deployment web -o yaml
~~~

### Rollback thực sự làm gì?

`rollout undo` thay `spec.template` của Deployment về Pod template của một revision cũ. Deployment controller sau đó điều phối một rollout tiếp theo. Nó **không trực tiếp** khôi phục image filesystem tại node, không tự phục hồi dữ liệu database và không hoàn nguyên mọi đối tượng liên quan.

Cụ thể:

- Rollback có thể **tái sử dụng ReplicaSet cũ** có cùng Pod template thay vì bắt buộc tạo ReplicaSet mới.
- Khi được triển khai lại, Pod template cũ có thể được gán một số revision mới hơn. Không giả định revision number sau undo luôn bằng revision number mà bạn chọn làm đích.
- Các sửa đổi ngoài Pod template (ví dụ `spec.replicas`, một số strategy field, HPA, ConfigMap/Secret riêng, Service, PVC và dữ liệu ngoài cluster) không tự quay về trạng thái lịch sử của chúng.
- Nếu image tag cũ trỏ sang nội dung khác hoặc registry đã mất image, rollback vẫn có thể thất bại. Image digest và quy trình lưu artifact cải thiện khả năng tái lập.
- Nếu database schema đã thay đổi không tương thích, chạy lại code cũ có thể không an toàn dù Pod trở về Ready.

Sau undo, luôn kiểm tra:

~~~bash
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab get pods -l app=web -o wide
kubectl -n rollout-lab get endpointslices -l kubernetes.io/service-name=web
~~~

Một rollback API thành công không phải chứng cứ dịch vụ đạt chức năng hoặc SLO; vẫn phải xác minh health check, metric, request thực và dữ liệu nghiệp vụ.

## 8. Pause, resume, restart và các lần đổi revision

### Tạm dừng để gom thay đổi

~~~bash
kubectl -n rollout-lab rollout pause deployment/web

# Thực hiện thay đổi Pod template trong quy trình đã được phê duyệt.
# Kiểm tra lại Deployment trước khi tiếp tục.

kubectl -n rollout-lab rollout resume deployment/web
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
~~~

Khi Deployment paused, controller không tiếp tục rollout Pod template theo cách bình thường cho đến khi `resume`. Tính năng này hữu ích khi cần gom nhiều thay đổi template, tránh tạo nhiều revision trung gian. Cần nhớ resume sau khi kiểm tra cấu hình; đừng để Deployment bị pause ngoài ý muốn.

Không dùng pause để che một rollout lỗi hay thay thế cơ chế ngừng release có kiểm soát trong CI/CD.

### Restart mà không đổi image

~~~bash
kubectl -n rollout-lab rollout restart deployment/web
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
~~~

`rollout restart` làm thay đổi annotation trong `spec.template.metadata.annotations` (thường là dấu thời gian restart), kích hoạt quá trình tạo/thay thế Pod theo chiến lược Deployment. Đây là một lần thay đổi Pod template, có thể được ghi nhận thành revision mới. Không dùng restart như phản xạ khi lỗi image pull, thiếu storage hoặc RBAC.

### Những thao tác có thể gây chồng rollout

Một pipeline đang theo dõi revision A có thể bị pipeline khác sửa Pod template thành revision B trước khi A hoàn tất. Nếu dùng `rollout status` mặc định, nó có thể chuyển sang quan sát revision mới; `--revision=A` hữu ích để phát hiện revision mục tiêu bị thay thế.

Nên thiết kế:

- Quy trình khóa hoặc serialize deployment vào cùng môi trường khi có nhiều CI/CD runner.
- GitOps làm nguồn khai báo duy nhất cho Pod template; tránh tác nhân khác dùng `set image`/`patch` ngoài quy trình.
- Một bước chốt image tag/digest, commit, release ID và revision thực tế để truy vết.
- RBAC tối thiểu cho phép người có trách nhiệm cập nhật Deployment, không mở quyền rộng cho mọi actor.

## 9. Thực hành từng bước: xem rollout, revision và hoàn nguyên

**Môi trường:** cluster Kubernetes thử nghiệm (kind/minikube hoặc namespace lab), `kubectl` kết nối đúng context, quyền tạo/xóa namespace và Deployment/Service. Không áp dụng thử nghiệm image lỗi trên production. Những lệnh sử dụng JSON patch và dấu nháy đơn được viết cho Bash/zsh; PowerShell/CMD có cách quoting khác.

### Bước 1 — Kiểm tra context và namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl create namespace rollout-lab
~~~

Chỉ chạy lệnh tạo namespace nếu context đúng môi trường lab. Nếu không có quyền tạo namespace, dùng namespace thử nghiệm được cấp và cập nhật cả YAML/lệnh tương ứng.

### Bước 2 — Khai báo Deployment revision đầu tiên

Lưu manifest sau thành file `web.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: rollout-lab
  labels:
    app: web
  annotations:
    kubernetes.io/change-cause: "Khoi tao Deployment web v1"
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 180
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
      annotations:
        training.example.com/release: "v1"
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: rollout-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Trước khi áp dụng:

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
~~~

`kubectl diff` có thể trả exit code `1` khi có khác biệt; đó không tự động là lỗi. `apply` được chấp nhận không bảo đảm Pod đã chạy. Nếu rollout chưa đạt, dùng `describe` và Events.

### Bước 3 — Xác nhận revision đầu tiên

~~~bash
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab get deployment web -o wide
kubectl -n rollout-lab get replicasets -l app=web -o wide
kubectl -n rollout-lab get pods -l app=web -o wide
kubectl -n rollout-lab describe deployment web
~~~

Với Deployment mới và không có actor khác tác động, lịch sử thường bắt đầu từ **revision 1**. Hãy ghi tên ReplicaSet, số revision và số Pod Ready/Available, không suy ra revision từ tên hash.

### Bước 4 — Tạo revision thứ hai bằng cách đổi Pod template

Đầu tiên cập nhật mô tả thay đổi:

~~~bash
kubectl -n rollout-lab annotate deployment web \
  kubernetes.io/change-cause="Doi Pod template sang v2" --overwrite
~~~

Sau đó chỉnh annotation **ở Pod template**, không phải Deployment top-level:

~~~bash
kubectl -n rollout-lab patch deployment web --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"training.example.com/release":"v2"}}}}}'

kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab get rs -l app=web -o wide
~~~

Vì chỉ đổi annotation trong `spec.template`, Kubernetes vẫn phải rollout Pod mới dù image Nginx không đổi. Với lab mới và không có thay đổi cạnh tranh, revision tiếp theo thường là **2**.

Nếu lịch sử xác nhận revision 2, thử xem nội dung Pod template:

~~~bash
kubectl -n rollout-lab rollout history deployment/web --revision=2
kubectl -n rollout-lab rollout status deployment/web --revision=2 --timeout=180s
~~~

Đối chiếu `training.example.com/release: v1` với `v2`, số ReplicaSet mới/cũ và các Pod được tạo. Nếu có tác nhân khác can thiệp, revision thực tế có thể khác số giả định.

### Bước 5 — Cố ý tạo rollout không thành công (chỉ trên lab)

Để xem `rollout status` khi image không tồn tại, đặt một tag giả định trong **lab**:

~~~bash
kubectl -n rollout-lab annotate deployment web \
  kubernetes.io/change-cause="Thu rollout loi do image tag gia" --overwrite

kubectl -n rollout-lab set image deployment/web \
  nginx=nginx:tag-khong-ton-tai-trong-lab

# Dừng chờ ở client sau 25 giây nếu rollout chưa xong
kubectl -n rollout-lab rollout status deployment/web --timeout=25s
~~~

Tag này chỉ để tạo tình huống lỗi có chủ đích; tùy môi trường registry có thể trả thông báo khác nhau. Khi image mới không kéo được, Pod thường hiển thị `ErrImagePull` hoặc `ImagePullBackOff`. Vì `maxUnavailable: 0` và Pod cũ đang khỏe, Deployment có thể giữ lại các Pod cũ đang phục vụ trong khi revision mới bị kẹt.

~~~bash
kubectl -n rollout-lab get deployment web -o yaml
kubectl -n rollout-lab get rs -l app=web -o wide
kubectl -n rollout-lab get pods -l app=web -o wide
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
kubectl -n rollout-lab rollout history deployment/web
~~~

Chọn Pod mới bị lỗi rồi:

~~~bash
kubectl -n rollout-lab describe pod TEN_POD_MOI
~~~

Thay `TEN_POD_MOI` bằng tên Pod từ `kubectl get pods`. Khi image chưa kéo được, có thể **không có container logs**; Events và trạng thái Waiting là điểm bắt đầu tốt hơn.

**Chú ý thời gian:** `--timeout=25s` chỉ là hết thời gian chờ ở kubectl; trong manifest, `progressDeadlineSeconds=180`. Nếu không có tiến triển đến deadline của controller, bạn có thể gặp `ProgressDeadlineExceeded`. Không cần cố chờ đủ 180 giây để học cách rollback và không khẳng định Deployment đã vượt deadline chỉ vì CLI timeout 25 giây.

### Bước 6 — Quay lại revision tốt đã kiểm chứng

Trước tiên kiểm tra revision còn lưu:

~~~bash
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab rollout history deployment/web --revision=2
~~~

Nếu revision 2 đúng là bản Pod template khỏe mạnh mà bạn đã xác nhận ở bước 4, dùng:

~~~bash
kubectl -n rollout-lab rollout undo deployment/web --to-revision=2
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab get deployment,replicasets,pods -o wide
kubectl -n rollout-lab rollout history deployment/web
~~~

Lần undo tạo một đợt điều phối về **Pod template cũ**. ReplicaSet của bản v2 có thể được dùng lại, còn số revision có thể được cập nhật thành số mới khi triển khai. Không suy rằng “rollback xong thì revision hiện tại phải bằng 2”.

Để kết luận ứng dụng đã phục hồi, còn cần kiểm tra:

~~~bash
kubectl -n rollout-lab get endpointslices -l kubernetes.io/service-name=web
kubectl -n rollout-lab get pods -l app=web -o wide
kubectl -n rollout-lab describe deployment web
~~~

Đừng thực hiện rollback tự động trên workload có thay đổi schema/database không tương thích khi chưa kiểm tra kế hoạch phục hồi dữ liệu.

### Bước 7 — Dọn dẹp

Xác nhận lại context và các tài nguyên:

~~~bash
kubectl config current-context
kubectl -n rollout-lab get deployments,replicasets,pods,services
~~~

Chỉ nếu namespace `rollout-lab` do bạn tạo và không có workload hoặc dữ liệu của người khác:

~~~bash
kubectl delete namespace rollout-lab
~~~

Xóa namespace yêu cầu xóa các tài nguyên namespaced trong đó. Không xóa cưỡng bức finalizer khi chưa hiểu các bước dọn tài nguyên và ảnh hưởng tới storage/controller.

## 10. Xử lý sự cố rollout theo tầng

Lệnh `rollout status` thường cho biết đang chờ điều gì, nhưng muốn sửa đúng nguyên nhân cần đi từ Deployment xuống ReplicaSet, Pod và node:

~~~text
Deployment: spec / status / conditions / Events
    ↓
ReplicaSet: revision nào, số replica mong muốn / hiện tại
    ↓
Pod: Pending, image pull, readiness, container state
    ↓
Node / runtime / CNI / PVC / registry / dependency
~~~

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| `rollout status` chờ `updatedReplicas` | ReplicaSet mới chưa tạo được đủ Pod, scheduler hoặc admission/quota chặn | `describe deployment`, `get rs`, Pod Events. |
| Pod mới `Pending`, `FailedScheduling` | Node thiếu tài nguyên, taint/affinity/topology không phù hợp hoặc PVC chưa bind | `describe pod`, Node allocatable, Pod requests và PVC. |
| Pod mới `ImagePullBackOff` | Image/tag sai, registry unreachable, auth hoặc TLS lỗi | `describe pod`, Events, imagePullSecrets và đường tới registry. |
| Pod mới `CrashLoopBackOff` | Ứng dụng exit/restart lặp lại, config/env/command/limits có vấn đề | `kubectl logs POD --previous` (khi có), container status và Events. |
| Pod Running nhưng chưa Ready | Readiness probe thất bại, phụ thuộc chưa sẵn sàng, readiness gate | `describe pod`, container logs và probe path/port. |
| `readyReplicas` đủ nhưng `availableReplicas` chưa đủ | Pod chưa qua `minReadySeconds`, vừa chập chờn Ready | Theo dõi condition và thời gian Pod duy trì Ready. |
| `ProgressDeadlineExceeded` | Deployment không có đủ tiến triển trong thời hạn | Conditions/Events, ReplicaSet, Pod; lựa chọn sửa nguyên nhân hoặc rollback. |
| Rollout không tiến dù Pod cũ khỏe | Pod mới không Ready; `maxUnavailable: 0` giữ Pod cũ, thiếu chỗ cho surge | Kiểm tra `maxSurge`, capacity/quota, scheduler và readiness. |
| `rollout history` không có revision cũ | ReplicaSet cũ đã bị dọn theo retention hoặc chưa từng tồn tại | `revisionHistoryLimit`, ReplicaSet ownerRefs, Git/CI artifact history. |
| Chọn revision đúng nhưng `undo` vẫn lỗi | Revision không còn, quyền hạn, admission hoặc image/dependency của bản cũ bị thay đổi | Lệnh history, RBAC, Events, registry và cấu hình môi trường. |
| Replica bị thay đổi liên tục | HPA, GitOps, người dùng và controller cùng điều chỉnh Deployment | Field manager, HPA target, pipeline và cấu hình nguồn. |
| Service vẫn lỗi dù rollout xong | Service selector/port, EndpointSlice, DNS, Ingress, network policy hoặc logic nghiệp vụ | `get svc`, EndpointSlice, request logs, metric, health check end-to-end. |

### Tách lỗi rollback khỏi lỗi phát hiện sức khỏe

Một số thao tác xử lý hay bị nhầm:

- **Pod chưa Ready:** sửa readiness/config/dependency; không nhất thiết cần rollback.
- **Image vừa đổi lỗi:** rollback Pod template có thể hợp lý nếu revision cũ tương thích và image còn sẵn.
- **Crash do thiếu memory limit:** rollback có thể tạm cứu, nhưng vẫn phải xử lý request/limit hoặc bug.
- **HPA đang scale theo tải:** scale không phải revision mới; không dùng rollback chỉ để giảm replica count.
- **PVC/data schema không tương thích:** rollback image **không** tự khôi phục trạng thái dữ liệu.

Trước quyết định, ghi rõ *revision hiện tại → revision đích*, thay đổi giữa hai template, tác động dữ liệu và cách xác minh khôi phục.

## 11. Giám sát rollout trong quy trình triển khai thực

Một pipeline triển khai an toàn có thể thực hiện những bước sau:

1. **Chuẩn bị artifact:** image có tag/digest rõ ràng, manifest đã review, kiểm tra schema và chính sách.
2. **Xác nhận đích:** `kubectl config current-context`, namespace, quyền RBAC và nguồn quản lý GitOps.
3. **Đánh giá thay đổi:** `kubectl apply --dry-run=server -f` và `kubectl diff -f` khi phù hợp; xác nhận image/probe/resources không gây rủi ro.
4. **Triển khai:** apply manifest hoặc cho GitOps controller đồng bộ; gắn release ID/changelog ở hệ thống nguồn.
5. **Chốt revision:** xem `rollout history` hoặc ReplicaSet revision; không đoán số dựa vào phiên bản CI/CD.
6. **Chờ rollout:** `kubectl rollout status --revision=N --timeout=...` khi cần đảm bảo không bị rollout khác thay thế.
7. **Đánh giá hoạt động:** Deployment conditions, Available replicas, Pod/Service endpoint, metric latency/error rate và smoke test.
8. **Quyết định tiếp:** hoàn tất release, dừng triển khai mới, sửa lỗi hoặc rollback có điều kiện.

**Điểm phân biệt:** Kubernetes rollout completion là **một cổng kiểm tra kỹ thuật**, không phải toàn bộ tiêu chí nghiệm thu sản phẩm. Sau khi Pod Ready, ứng dụng vẫn có thể bị lỗi nghiệp vụ hoặc tương thích cơ sở dữ liệu.

### Dấu hiệu quan sát nên lưu

| Dữ liệu | Dùng làm gì |
|---|---|
| Context, namespace, Deployment name | Xác định đúng nơi triển khai; ngăn nhầm môi trường. |
| Image digest, Git commit, release ID | Tái lập và truy vết artifact. |
| Revision và Pod template được lưu | Biết revision nào tương ứng cấu hình nào. |
| Thời điểm apply/rollout start/end | Đo độ trễ rollout và tương quan sự cố. |
| `updatedReplicas`, `readyReplicas`, `availableReplicas` | Phân biệt đã tạo Pod mới với Pod thực sự sẵn sàng. |
| Deployment conditions và Events | Chẩn đoán stall, progress deadline, lỗi tạo replica. |
| Error rate, request latency, logs, tracing | Đánh giá sức khỏe ứng dụng vượt ra ngoài Kubernetes status. |

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`kubectl apply` hiện `configured` tức rollout thành công.” | API đã nhận thay đổi; cần `rollout status` và kiểm thử ứng dụng. |
| “Scale replica từ 2 lên 3 là revision mới.” | Revision của Deployment gắn với **Pod template**, không chỉ số replica. |
| “`generation` và `revision` là một.” | Generation theo thay đổi spec; revision theo lịch sử template. |
| “`Available=True` chứng minh mọi Pod đã dùng image mới.” | Pod cũ có thể vẫn Available khi rollout chưa hoàn tất. |
| “`rollout history` lưu toàn bộ manifest và dữ liệu.” | Nó dựa trên lịch sử Pod template/ReplicaSet còn được giữ. |
| “`rollout undo` phục hồi cả Service, ConfigMap, Secret và database.” | Undo chủ yếu hoàn nguyên `spec.template` của Deployment. |
| “Rollback luôn tạo ReplicaSet hoàn toàn mới.” | Controller có thể **tái sử dụng ReplicaSet cũ** và cập nhật revision. |
| “`--timeout=30s` nghĩa là sau 30 giây có `ProgressDeadlineExceeded`.” | Timeout của kubectl khác deadline do controller theo dõi. |
| “`progressDeadlineSeconds` quá hạn thì Kubernetes tự rollback.” | Controller báo condition, không tự động rollback. |
| “`revisionHistoryLimit=5` nghĩa là luôn có đúng 5 revision.” | Nó giới hạn ReplicaSet cũ có thể được dọn khi phù hợp; số thực tế còn tùy vòng đời rollout. |
| “Chỉ cần Ready là ứng dụng đã đạt SLO.” | Cần metric, health check end-to-end và kiểm thử nghiệp vụ. |

## 13. Câu hỏi tự kiểm tra

1. Khi thay `spec.replicas` từ 2 lên 4, điều gì thay đổi ở Deployment và vì sao thao tác đó không bắt buộc tạo revision Pod template mới?
2. `rollout status` báo “successfully rolled out” khác điều gì với `kubectl apply` trả `configured`?
3. Vì sao `updatedReplicas: 2`, `availableReplicas: 3` vẫn có thể xảy ra trong một Deployment mong muốn ba replica?
4. Khi xem `rollout history`, cột `CHANGE-CAUSE` từ đâu mà có? Vì sao đặt annotation sau khi tạo revision có thể không điền được mô tả cho revision cũ?
5. `revisionHistoryLimit` thấp có thể ảnh hưởng khả năng `rollout undo --to-revision` như thế nào?
6. Với `maxSurge: 1` và `maxUnavailable: 0`, khi Pod mới không kéo được image, tại sao Pod cũ vẫn có thể phục vụ?
7. Sự khác nhau giữa `kubectl rollout status --timeout=25s` và `progressDeadlineSeconds: 180` là gì?
8. Khi CI/CD khác đổi Deployment giữa lúc bạn đang chờ rollout, `--revision=N` đem lại lợi ích gì?
9. Khi rollback về Pod template cũ, những đối tượng/dữ liệu nào **không** tự được hoàn nguyên?
10. Một Deployment có `Available=True` nhưng `updatedReplicas` chưa đủ. Bạn có kết luận release đã hoàn tất chưa? Cần kiểm tra thêm gì?
11. Nếu rollout đang paused, vì sao việc theo dõi tiến trình và deadline cần được hiểu khác rollout đang chạy?
12. Một Pod mới Running nhưng NotReady, còn Pod cũ vẫn Available. Bạn sẽ theo dõi Deployment, ReplicaSet, Pod và Service theo thứ tự nào để tìm nguyên nhân?

**Ghi nhớ:** `rollout status` cho biết **tiến độ**, `rollout history` cho biết **các Pod template revision còn lưu**, còn `rollout undo` thay đổi **trạng thái mong muốn** để triển khai lại một template cũ. Hãy đối chiếu số replica, generation, conditions và sự kiện ở Deployment/ReplicaSet/Pod; kiểm tra RBAC, Service và sức khỏe ứng dụng trước khi tuyên bố triển khai hoặc rollback thành công. Đây là cách vận hành Deployment có thể truy vết, kiểm soát rủi ro và phục hồi khi gặp sự cố.
