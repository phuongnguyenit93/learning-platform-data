# Luồng dữ liệu từ commit đến thay đổi trong cluster

Một commit cấu hình không trực tiếp tạo Pod. Giữa Git và workload có nhiều bước: phát hiện revision, lấy nguồn, sinh manifest, đọc trạng thái thực tế, so sánh, quyết định đồng bộ, gửi yêu cầu tới Kubernetes rồi quan sát kết quả. Mỗi bước có đầu vào, đầu ra và điểm thất bại riêng.

Bài học thuộc chương **Kiến trúc** của module Argo CD. Trọng tâm là theo dấu một thay đổi cụ thể qua các thành phần để hiểu vì sao “đã merge”, “đã sync” và “dịch vụ hoạt động” là những mốc khác nhau.

Sau bài học, bạn có thể:

- Theo dõi một commit cấu hình từ Git tới tài nguyên Kubernetes.
- Phân biệt tín hiệu thông báo thay đổi với nguồn trạng thái mong muốn.
- Giải thích vai trò của revision, manifest đã render, live state và cache.
- Xác định điều kiện khiến một thay đổi được đồng bộ hoặc dừng lại.
- Thu thập bằng chứng để tìm đoạn đường đang chậm hoặc gặp lỗi.

## 1. Kịch bản xuyên suốt

Giả sử dịch vụ `orders` đang chạy image `git-a111111` ở môi trường dev. CI đã build và xuất bản image `git-b222222`. Nhóm ứng dụng tạo pull request sửa tham chiếu image trong kho cấu hình rồi merge vào branch `main`.

Application `orders-dev` theo dõi cấu hình sau:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/platform/runtime-config.git
    targetRevision: main
    path: apps/orders/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
~~~

Địa chỉ và tên image trong bài là dữ liệu minh họa. Ví dụ giả định AppProject, namespace, quyền Git, quyền Kubernetes và truy cập registry đã được chuẩn bị. Tag image được giả định không bị ghi đè; hệ thống cần khóa artifact theo nội dung có thể dùng digest.

Thay đổi trong overlay:

~~~diff
 images:
   - name: registry.example.com/team/orders
-    newTag: git-a111111
+    newTag: git-b222222
~~~

Đây là commit của **kho cấu hình**, không nhất thiết là commit mã nguồn đã dùng để build image.

### Những dữ liệu cần theo dấu

| Dữ liệu | Ý nghĩa |
|---|---|
| Commit mã nguồn | Mã đã được CI dùng để tạo artifact |
| Image tag/digest | Artifact mà workload sẽ sử dụng |
| Commit cấu hình | Quyết định môi trường cần chạy artifact và cấu hình nào |
| Revision đã resolve | Commit thực tế của nguồn mà Argo CD đang xử lý |
| Manifest đã render | Các tài nguyên Kubernetes được sinh từ đầu vào |
| Live state | Những tài nguyên và trường dữ liệu đang tồn tại ở cluster |
| Kết quả operation | Các bước đồng bộ đã diễn ra thế nào |
| Kết quả phục vụ | Dịch vụ có đáp ứng yêu cầu thực tế không |

Nếu chỉ ghi một giá trị “version”, sẽ khó biết đang nói tới mã nguồn, artifact hay trạng thái cấu hình.

## 2. Bức tranh tổng thể

~~~mermaid
flowchart LR
    Commit["Commit cấu hình"]
    Detect["Phát hiện thay đổi"]
    Resolve["Resolve revision"]
    Render["Lấy nguồn và sinh manifest"]
    Compare["So sánh với live state"]
    Policy{"Được sync?"}
    Apply["Gửi tài nguyên tới Kubernetes"]
    Rollout["Controller Kubernetes thực hiện"]
    Observe["Quan sát trạng thái"]
    Commit --> Detect
    Detect --> Resolve
    Resolve --> Render
    Render --> Compare
    Compare --> Policy
    Policy -->|"có"| Apply
    Policy -->|"chưa"| Waiting["Báo khác biệt hoặc điều kiện chờ"]
    Apply --> Rollout
    Rollout --> Observe
    Observe --> Compare
~~~

Đây là mô hình khái niệm. Trong thực tế, Argo CD sử dụng hàng đợi xử lý, cache, watch và các vòng đối soát; những hoạt động này có thể chồng lấn hoặc được thực hiện lại. Không nên hiểu sơ đồ như một giao dịch duy nhất có thời gian hoàn tất cố định.

Luồng từ trái sang phải là thay đổi trạng thái mong muốn. Vòng từ cluster trở lại so sánh là phản hồi. GitOps cần cả hai: biết điều cần đạt và biết hệ thống đang ở đâu.

## 3. Bước 1: Commit trở thành đầu vào được theo dõi

### 3.1. Merge phải vào đúng nguồn

Một commit mới chỉ ảnh hưởng Application khi nó thuộc nguồn mà Application thực sự sử dụng.

Cần kiểm tra:

- `repoURL` có trỏ đúng kho cấu hình không.
- `targetRevision` đang theo branch, tag hay commit cố định.
- `path` có chứa hoặc phụ thuộc phần đã thay đổi không.
- Helm values, Kustomize base và các override đang có hiệu lực là gì.
- Application có nhiều nguồn hay được sinh bởi ApplicationSet không.

Nếu Application pin vào một commit cố định, commit mới xuất hiện trên `main` không tự làm điểm pin thay đổi. Nếu Application theo branch, Argo CD resolve branch đó tới commit thực tế để lấy đầu vào. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/)

### 3.2. File YAML không phải toàn bộ trạng thái mong muốn

Manifest cuối cùng có thể phụ thuộc vào:

- Nội dung Git ở revision đã chọn.
- Helm chart cùng phiên bản và values.
- Kustomize base, overlay và các biến đổi.
- Parameter override của Application.
- Các nguồn khác nếu Application dùng nhiều nguồn.
- Công cụ render và plugin được cấu hình.

Vì vậy, điều tra một image sai cần xem **đầu vào có hiệu lực**, không chỉ tìm chuỗi image trong một file thuận tiện. Một override có thể khiến kết quả khác điều người review nhìn thấy ở values mặc định.

Nếu Application do ApplicationSet quản lý, còn có một lớp trước đó: generator và template tạo hoặc cập nhật Application. Sau khi Application tồn tại với spec tương ứng, luồng đối soát workload tiếp tục như mô hình trong bài.

## 4. Bước 2: Argo CD biết cần đánh giá lại

Có ba cách phổ biến làm hệ thống đánh giá nguồn hoặc trạng thái ứng dụng:

| Cách | Thông tin mang lại | Vai trò |
|---|---|---|
| Kiểm tra định kỳ | Revision hiện tại của nguồn đang theo dõi | Phát hiện thay đổi theo lịch cấu hình |
| Git webhook | Tín hiệu từ nhà cung cấp Git về sự kiện repository | Giảm thời gian chờ phát hiện |
| Refresh hoặc sự kiện liên quan | Yêu cầu/lý do đánh giá lại một Application | Làm mới quá trình quan sát và so sánh |

Argo CD có thể nhận webhook tại `/api/webhook` để kích hoạt việc refresh ứng dụng liên quan. ApplicationSet có cơ chế webhook riêng cho những generator hỗ trợ; không nên nhầm hai endpoint và hai vòng xử lý. [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/)

### Webhook là tín hiệu, Git vẫn là nguồn

Payload webhook không được hiểu như toàn bộ manifest được phép áp dụng. Hệ thống cần lấy đầu vào từ nguồn Application đã cấu hình và thực hiện các bước kiểm tra, render, so sánh.

Do đó:

- Webhook thành công không chứng minh sync đã hoàn tất.
- Webhook không tự bật auto-sync.
- Webhook không thay quyền truy cập Git.
- Webhook không làm Application đang pin commit tự chuyển sang commit khác.

Nếu webhook bị mất nhưng cơ chế kiểm tra định kỳ vẫn được bật và nguồn còn truy cập được, hệ thống vẫn có thể phát hiện thay đổi vào lần kiểm tra sau. Nếu polling đã được điều chỉnh hoặc tắt, phải đánh giá theo cấu hình thật.

### Thời gian phát hiện không phải thời gian triển khai

Một sự kiện đến sớm chỉ giảm một phần độ trễ. Hệ thống vẫn có thể chờ hàng đợi, lấy nguồn, render, thực hiện hook hoặc chờ Pod sẵn sàng. Không nên dùng thời gian phản hồi webhook làm chỉ số thay thế cho thời gian phát hành.

## 5. Bước 3: Resolve revision, lấy nguồn và render

### 5.1. Từ tên branch tới commit cụ thể

`main` là một tham chiếu có thể di chuyển. Để tái hiện lần xử lý, cần biết commit cụ thể mà hệ thống đã resolve.

Ví dụ:

~~~text
Application theo dõi: main
Commit cấu hình trước: c111111
Commit cấu hình mới: c222222
Image trong manifest mới: registry.example.com/team/orders:git-b222222
~~~

Các SHA rút gọn chỉ dùng để minh họa. Khi lưu bằng chứng vận hành, dùng định danh đầy đủ.

Tên image có thể chứa SHA mã nguồn, còn `c222222` là SHA kho cấu hình. Hai giá trị này liên kết với nhau qua quy trình phát hành nhưng phục vụ hai mục đích khác nhau.

### 5.2. Repository server tạo manifest

Application controller yêu cầu repository server cung cấp manifest theo nguồn và tham số được chọn. Repository server sử dụng dữ liệu nguồn và công cụ render tương ứng, chẳng hạn Helm hoặc Kustomize.

Kết quả cần cho bước sau là tài nguyên Kubernetes cụ thể, ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: orders-dev
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.com/team/orders:git-b222222
~~~

Đoạn trên là manifest rút gọn để giải thích. Argo CD làm việc với Deployment được render, không áp dụng trực tiếp một file Helm values như thể nó là Deployment.

Tài liệu kiến trúc mô tả repository server duy trì dữ liệu repository và sinh manifest theo URL, revision, path cùng tham số; application controller thực hiện so sánh trạng thái và đối soát. [Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

### 5.3. Cache giúp tránh xử lý lại không cần thiết

Hệ thống không cần clone lại toàn bộ Git và render lại mọi Application cho mỗi lần người dùng mở trang. Cache giúp giảm tải nguồn và chi phí xử lý.

Khi thấy dữ liệu chưa như mong đợi, cần phân biệt:

1. Nguồn chưa được phát hiện.
2. Revision đang theo dõi khác revision dự kiến.
3. Nguồn hoặc tham số tạo ra đầu ra khác dự kiến.
4. Cache cần được làm mới.
5. Trạng thái hiển thị chưa kịp phản ánh xử lý mới.

`--refresh` và `--hard-refresh` có phạm vi làm mới khác nhau; hard refresh còn làm mới cache manifest đích. Việc gọi liên tục hard refresh không sửa được credential sai, đường dẫn sai hoặc chart không render được. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

### 5.4. Đầu ra cần có tính ổn định

Nếu cùng revision và cấu hình có thể render ra dữ liệu khác nhau ở mỗi lần chạy, việc đối soát sẽ khó ổn định. Ví dụ gồm template tạo giá trị ngẫu nhiên hoặc dependency bên ngoài không được khóa rõ.

Nhóm cần quản lý phiên bản chart/base, tham số và công cụ phù hợp để kết quả có thể tái hiện. Git giữ một commit không tự khóa mọi dependency được tham chiếu từ bên ngoài.

## 6. Bước 4: Lấy live state và tính khác biệt

Argo CD cần biết tài nguyên nào thuộc Application và trạng thái hiện tại của chúng. Thông tin này đến từ Kubernetes, được hệ thống theo dõi và cache để phục vụ đối soát.

So sánh cơ bản trong ví dụ:

~~~text
Trạng thái mong muốn:
  Deployment/orders
  image = orders:git-b222222

Trạng thái thực tế:
  Deployment/orders
  image = orders:git-a111111

Khác biệt:
  spec.template.spec.containers[orders].image
~~~

Kết quả có thể là Application OutOfSync vì trường image chưa khớp.

### So sánh tài nguyên, không so sánh chuỗi file

Kubernetes có thể thêm giá trị mặc định, controller có thể cập nhật dữ liệu và admission webhook có thể biến đổi đối tượng. Vì vậy, diff không chỉ là so hai file YAML dưới dạng văn bản.

Ví dụ, một field không hợp lệ có thể bị API loại bỏ; một webhook có thể thêm trường; một chart có thể sinh dữ liệu ngẫu nhiên. Những tình huống này có thể làm ứng dụng vẫn OutOfSync ngay sau một lần sync thành công. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

Cần hiểu bên nào sở hữu từng trường trước khi thêm quy tắc bỏ qua khác biệt. Bỏ qua quá rộng có thể che một thay đổi cần phát hiện.

### Diff và apply có chính sách riêng

`ignoreDifferences` điều chỉnh việc tính khác biệt. Không nên suy ra rằng mọi trường bị bỏ qua khi diff đều tự động được giữ nguyên khi sync. Hành vi ở bước apply cần xem sync option như `RespectIgnoreDifferences` và các điều kiện tương ứng. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

Phân biệt hai bước này đặc biệt quan trọng khi HPA hoặc operator cùng quản lý một phần dữ liệu.

### Không có diff thì không nhất thiết có rollout

Một commit chỉ sửa README, comment YAML hoặc cấu trúc template nhưng render ra cùng tài nguyên có thể không tạo thay đổi workload.

Ngay cả khi tài nguyên có thay đổi, không phải mọi trường đều tạo Pod mới. Cần xem loại tài nguyên và controller chịu trách nhiệm xử lý trường đó.

## 7. Bước 5: Quyết định có đồng bộ hay chưa

OutOfSync là kết quả so sánh. Hệ thống còn phải xét cách thực thi.

| Điều kiện | Ảnh hưởng tới luồng |
|---|---|
| Manual sync | Khác biệt được báo; cần yêu cầu sync phù hợp |
| Auto-sync | Controller có thể bắt đầu sync theo chính sách |
| Sync window hoặc giới hạn khác | Có thể phải chờ hoặc cần xử lý theo quy định |
| Nguồn không render được | Chưa có đầu ra hợp lệ để triển khai |
| Thao tác trước đang chạy hoặc đã lỗi | Cần xét trạng thái thao tác và chính sách retry |
| Quyền hoặc đích không phù hợp | Yêu cầu có thể bị từ chối |
| Tài nguyên cần prune | Hành vi phụ thuộc cấu hình xóa và giới hạn liên quan |

Trong ví dụ, auto-sync được bật nên thay đổi image có thể được xử lý tự động khi các điều kiện đáp ứng.

`selfHeal: true` liên quan sửa drift của live state. `prune: false` không cho auto-sync tự xóa các tài nguyên đã bị bỏ khỏi nguồn. Các tùy chọn này không có cùng ý nghĩa và cần được quyết định riêng.

Auto-sync cũng không có nghĩa thử lại vô hạn mọi lỗi của cùng một revision. Argo CD có quy tắc về lần sync theo revision và tham số; retry cần được cấu hình và đánh giá theo tình huống. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

### Yêu cầu sync có thể đến từ đâu?

- Quyết định tự động của controller.
- Người dùng qua UI hoặc CLI.
- Một phần mềm gọi API theo quyền đã được cấp.
- Các cơ chế quản lý tài nguyên phù hợp với mô hình triển khai.

Điểm phát lệnh khác nhau không thay đổi việc phải xác định nguồn và revision sẽ được dùng. Một công cụ gửi lệnh sync thành công vẫn cần theo dõi kết quả phía sau.

## 8. Bước 6: Thực hiện thao tác đồng bộ

Khi sync bắt đầu, controller điều phối các bước áp dụng tài nguyên theo cấu hình. Có thể bao gồm kiểm tra trước, hooks, waves, apply và xử lý tài nguyên cần xóa nếu được phép.

### Không nhất thiết áp dụng tất cả cùng lúc

Một ứng dụng có thể có:

- Hook PreSync để thực hiện kiểm tra hoặc công việc cần thiết.
- Các nhóm tài nguyên có thứ tự bằng sync wave.
- Hook PostSync để thực hiện kiểm tra sau khi các điều kiện tương ứng đạt.
- Hook xử lý lỗi khi thao tác thất bại.

Phases và waves cho phép điều phối thứ tự; một hook lỗi hoặc tài nguyên chưa đạt điều kiện có thể giữ các bước tiếp theo chưa diễn ra. Không nên mặc định rằng file đứng trước trong Git sẽ được áp dụng trước. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

### Kubernetes tiếp nhận tài nguyên

Khi Deployment mới được gửi tới Kubernetes API, yêu cầu còn chịu các cơ chế như xác thực, phân quyền, kiểm tra hợp lệ và admission theo cấu hình cluster.

Các lỗi có thể xuất hiện tại đây:

- Không đủ quyền tạo hoặc sửa một loại tài nguyên.
- Namespace chưa tồn tại.
- CRD tương ứng chưa sẵn sàng.
- Admission policy từ chối image hoặc cấu hình.
- Field không hợp lệ hoặc có xung đột theo cách apply được sử dụng.

Apply thành công nghĩa là yêu cầu đối tượng đã được chấp nhận theo kết quả API. Nó chưa chứng minh image kéo được, container khởi động được hay dependency đang sẵn sàng.

### Sync options làm thay đổi cách thực thi

Argo CD có thể sử dụng các tùy chọn khác nhau cho apply, server-side apply, replace hoặc force theo cấu hình. Vì thế, muốn giải thích chính xác điều đã xảy ra phải xem Application và annotation tài nguyên thực tế.

Không nên bật replace hoặc force chỉ vì một lần apply lỗi mà chưa đánh giá tác động tới việc tạo lại tài nguyên và dữ liệu liên quan.

## 9. Bước 7: Kubernetes chuyển spec thành workload

Sau khi Deployment được cập nhật, công việc tiếp tục trong Kubernetes:

~~~mermaid
sequenceDiagram
    participant Argo as Argo CD controller
    participant API as Kubernetes API
    participant Dep as Deployment controller
    participant RS as ReplicaSet controller
    participant Node as Scheduler và node
    participant Registry as Container registry
    Argo->>API: Cập nhật Deployment với image mới
    Dep->>API: Quan sát Pod template thay đổi
    Dep->>API: Điều chỉnh ReplicaSet cho rollout
    RS->>API: Tạo hoặc điều chỉnh Pod
    Node->>API: Quan sát và thực hiện công việc Pod
    Node->>Registry: Lấy image khi cần
    Node->>API: Cập nhật trạng thái Pod
    Dep->>API: Cập nhật trạng thái Deployment
~~~

Sơ đồ giản lược nhiều thành phần Kubernetes, nhưng làm rõ một điểm: Argo CD phân phối **cấu hình tài nguyên**, còn image được node/container runtime lấy từ registry khi thực hiện workload.

### Thay đổi nào tạo rollout?

Với Deployment, rollout được kích hoạt khi Pod template thay đổi, ví dụ image trong `spec.template` đổi. Chỉ thay số replica không có cùng ý nghĩa như thay phiên bản Pod template. [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

Một ConfigMap được cập nhật cũng không tự bảo đảm mọi ứng dụng nạp lại dữ liệu theo cách mong muốn. Cần xét cách ứng dụng đọc cấu hình, cách mount và cơ chế restart/reload của hệ thống.

### Các điểm lỗi sau apply

| Điểm | Ví dụ lỗi |
|---|---|
| Lập lịch | Không đủ tài nguyên, ràng buộc node không đáp ứng |
| Kéo image | Tag/digest không tồn tại, thiếu quyền registry, lỗi mạng |
| Khởi động | Sai command, thiếu cấu hình, lỗi quyền file |
| Readiness | Ứng dụng chưa sẵn sàng hoặc probe sai |
| Dependency | Database, hàng đợi hoặc API phụ thuộc không hoạt động |
| Chất lượng phục vụ | Tăng lỗi, độ trễ cao hoặc sai hành vi nghiệp vụ |

Argo CD có thể hiển thị thông tin health và tài nguyên giúp điều tra, nhưng nguyên nhân phải được tìm ở đoạn đường phù hợp.

## 10. Bước 8: Phản hồi trở lại trạng thái Application

Thông tin từ cluster được Argo CD quan sát rồi dùng để cập nhật trạng thái Application. UI, CLI và API đọc dữ liệu đó để trình bày kết quả.

Cần phân biệt ba loại thông tin:

| Thông tin | Câu hỏi được trả lời |
|---|---|
| Sync status | Tài nguyên đang khớp với trạng thái mong muốn theo cách so sánh được cấu hình không? |
| Health | Tài nguyên được đánh giá đang ở tình trạng nào? |
| Operation state | Thao tác đồng bộ liên quan đang chạy, đã thành công hay gặp lỗi? |

Ba thông tin này có liên quan nhưng không thay thế nhau.

Ví dụ:

- Deployment có thể đã nhận đúng image nên phần spec phù hợp, nhưng Pod chưa sẵn sàng.
- Thao tác có thể bị lỗi ở hook trong khi một số tài nguyên trước đó đã thay đổi.
- Cluster có thể trở lại khớp mà một operation cũ trong lịch sử vẫn mang kết quả thất bại.
- Commit mới có thể render ra cùng manifest nên trạng thái so sánh cập nhật mà không có rollout mới.

Đánh giá health dựa trên tài nguyên có quy tắc của từng loại; nó chưa bao phủ mọi tiêu chí nghiệp vụ của dịch vụ. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

### Không có một thời điểm cập nhật tức thì cho mọi giao diện

Git, hàng đợi, cache, Kubernetes watch và UI đều có thời điểm quan sát riêng. Trong lúc hệ thống xử lý, dữ liệu ở các điểm có thể tạm thời khác nhau.

Báo cáo phát hành cần ghi revision mong đợi và điều kiện hoàn tất. Việc nhìn thấy branch `main` trong spec hoặc thấy một lần sync thành công trước đó chưa đủ để kết luận commit vừa merge đã được triển khai.

## 11. GitOps đối soát trạng thái, không phát lại từng commit

Giả sử hai commit cấu hình vào branch rất gần nhau:

~~~text
c1: chọn image v1
c2: chọn image v2
c3: chọn image v3
~~~

Nếu Argo CD đánh giá nguồn khi branch đã ở c3, hệ thống có thể đi trực tiếp tới trạng thái v3. Không nên xây yêu cầu nghiệp vụ dựa trên giả định mọi commit trung gian đều chắc chắn được triển khai theo thứ tự.

Tương tự, webhook không nên được xem như hàng đợi phát hành bảo đảm mỗi sự kiện tương ứng với một rollout riêng. Sự kiện giúp đánh giá lại trạng thái; nguồn và revision có hiệu lực quyết định đầu vào.

Nếu bắt buộc v2 phải được kiểm tra trước khi chấp thuận v3, quy trình phát hành cần cổng và cơ chế điều phối phù hợp, chẳng hạn chỉ promotion sau khi artifact trước đạt yêu cầu. Đó là một ràng buộc bổ sung phải được thiết kế.

### Có thể có nhiều vòng đối soát cho cùng trạng thái

Một lần đối soát có thể diễn ra khi chưa có commit mới, ví dụ live state bị chỉnh trực tiếp hoặc một tài nguyên đổi trạng thái. Controller đọc lại kết quả, so sánh và có thể thực hiện hành động phù hợp.

Đây là lý do một lần deploy không phải điểm kết thúc của GitOps. Quá trình tiếp tục nhằm phát hiện lệch trạng thái và phản ánh tình hình vận hành.

## 12. Theo dõi thời gian từ commit tới phục vụ

Có thể chia độ trễ thành các khoảng để điều tra:

~~~text
Tổng thời gian quan sát được ≈
  chờ phát hiện nguồn
  + chờ xử lý và lấy nguồn
  + render và so sánh
  + chờ điều kiện sync
  + thực hiện hooks/apply
  + rollout và sẵn sàng
  + cập nhật kết quả quan sát
~~~

Công thức là mô hình phân tích; một số bước có thể chồng lấn và không có thời gian cố định.

| Mốc | Bằng chứng có thể dùng |
|---|---|
| Commit được chấp nhận | Thời điểm merge/push ở Git |
| Argo CD đã xét revision | Revision và trạng thái Application |
| Sync bắt đầu | Operation state, event hoặc log liên quan |
| Tài nguyên được cập nhật | Resource version, spec và thời điểm quan sát |
| Pod mới hoạt động | Trạng thái Pod, imageID và điều kiện sẵn sàng |
| Dịch vụ đạt tiêu chí | Smoke test và chỉ số phục vụ |

Nếu mất nhiều thời gian trước khi revision đổi, điều tra phát hiện nguồn, quyền và hàng đợi. Nếu revision đã đúng nhưng rollout chậm, cần xem hook, apply, lịch Pod và ứng dụng. Việc giảm thời gian polling sẽ không khắc phục một readiness probe luôn thất bại.

## 13. Bảng tìm đoạn đường bị đứt

| Hiện tượng | Câu hỏi tiếp theo |
|---|---|
| Git đã merge, Application chưa thấy commit | Đúng repository, target revision và path chưa? Nguồn có truy cập được không? |
| Webhook phản hồi thành công, không có sync | Đã refresh revision nào? Có diff không? Chính sách sync cho phép chưa? |
| Revision mới đã xuất hiện, image render vẫn cũ | Values/overlay/override nào đang có hiệu lực? |
| Manifest sinh lỗi | Lỗi ở cú pháp, dependency, tool hoặc tham số nào? |
| Có diff nhưng chưa áp dụng | Manual sync, cửa sổ sync hay operation đang chờ? |
| Apply bị Forbidden | Credential nào đang gọi Kubernetes và thiếu quyền gì? |
| Apply thành công, Pod kéo image lỗi | Registry có artifact và quyền pull đúng không? |
| Sync xong vẫn OutOfSync | Có mutation, field bị bỏ, tài nguyên chờ prune hoặc đầu ra không ổn định không? |
| Git không đổi nhưng tài nguyên đổi lại | Có self-heal hoặc controller khác quản lý trường đó không? |
| Deployment đã dùng image dự kiến, chức năng lỗi | Log, probe, dependency và tính tương thích ứng dụng ra sao? |

Không phải mọi lỗi đều sửa bằng sync lại. Sync lại cùng một đầu vào có thể chỉ lặp lại cùng lỗi. Hãy thay đổi đúng nguyên nhân hoặc điều kiện bị thiếu rồi xác nhận lại toàn bộ đoạn đường liên quan.

## 14. Thực hành theo dấu một thay đổi dev

Dùng Application dev và artifact đã được phép thử nghiệm. Không cần tác động production.

### Chuẩn bị bảng theo dấu

~~~text
Application:
Project:
Repository và path:
Target revision:
Commit cấu hình mong đợi:
Image mong đợi:
Thời điểm merge:
Điều kiện hoàn tất:
~~~

Điền giá trị thật trước khi bắt đầu để tránh kiểm tra nhầm phiên bản.

### Quan sát bằng CLI

~~~sh
argocd app get orders-dev --refresh
argocd app get orders-dev -o json
argocd app diff orders-dev
~~~

Ghi lại nguồn, revision so sánh, sync, health và operation liên quan. Refresh có thể dẫn tới việc phát hiện thay đổi; khi auto-sync đang bật, chính sách đồng bộ vẫn được thực thi theo cấu hình.

### Quan sát phía Kubernetes

Nếu có quyền đọc phù hợp:

~~~sh
kubectl -n argocd get application orders-dev -o yaml
kubectl -n orders-dev get deployment orders -o yaml
kubectl -n orders-dev get pods -l app=orders -o wide
kubectl -n orders-dev get events --sort-by=.metadata.creationTimestamp
~~~

Đối chiếu Deployment và Pod để biết template mong muốn đã được controller Kubernetes hiện thực hóa tới đâu. Khi kiểm tra artifact thực tế, có thể xem thêm trường imageID của container đang chạy.

### Thực hiện một thay đổi đã được cho phép

1. Tạo pull request cập nhật image trong overlay dev.
2. Xem đầu ra render bằng cùng loại công cụ mà môi trường sử dụng.
3. Merge theo quy trình và ghi commit cấu hình.
4. Quan sát lúc revision của Application phản ánh đầu vào mới.
5. Xem diff rồi theo dõi sync tự động hoặc thực hiện sync được phép.
6. Quan sát Deployment, ReplicaSet và Pod.
7. Kiểm tra dịch vụ bằng tiêu chí đã ghi.
8. Hoàn thành bảng thời gian và các bằng chứng.

### Quan sát một thay đổi không làm đổi manifest

Trong repository thực hành, có thể tạo thay đổi comment hoặc tài liệu không ảnh hưởng đầu ra tài nguyên. Đối chiếu việc Git có commit mới với việc workload có cần thay đổi hay không.

Nếu không xuất hiện Pod mới, hãy giải thích từ manifest và Pod template thay vì kết luận Argo CD bỏ sót commit. Bài tập hoàn tất khi bạn chỉ ra được dữ liệu đã đi qua những bước nào, bước nào có thay đổi và bằng chứng nào cho thấy cluster đã đạt trạng thái mong muốn.
