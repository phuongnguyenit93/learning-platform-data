# Vai trò của application controller trong đối chiếu và đồng bộ

`argocd-application-controller` là thành phần giữ cho Argo CD vận hành như một hệ thống điều khiển liên tục. Nó quan sát Application, lấy trạng thái đích và trạng thái cluster, xác định chênh lệch, cập nhật kết quả và thực hiện sync khi có yêu cầu hoặc chính sách cho phép.

Bài học thuộc chương **Kiến trúc** của module `DEVOPS_ARGO_CD`. Mục tiêu là hiểu controller đứng ở đâu trong luồng GitOps, phối hợp với thành phần nào và cần kiểm tra điểm nào khi ứng dụng không được đối chiếu hoặc không đồng bộ như dự kiến.

## 1. Controller chịu trách nhiệm cho điều gì?

Tài liệu kiến trúc Argo CD mô tả application controller là Kubernetes controller liên tục so sánh live state với target state, phát hiện `OutOfSync` và có thể thực hiện hành động khắc phục. Nó cũng điều phối các hook trong vòng đời sync. [Argo CD Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

Có thể chia trách nhiệm thành bốn nhóm:

| Nhóm trách nhiệm | Kết quả cần có |
|---|---|
| Quan sát | Biết cấu hình Application và các tài nguyên liên quan đang ở trạng thái nào |
| Đối chiếu | Biết tài nguyên nào thiếu, thừa, khác cấu hình hoặc chưa đánh giá được |
| Điều khiển thao tác | Thực hiện sync theo phạm vi, chính sách và thứ tự được cấu hình |
| Báo cáo | Cập nhật trạng thái, thông báo và kết quả operation để người vận hành đọc được |

Hãy hình dung một Application `payments-dev` đang theo dõi thư mục `environments/dev/payments` trong Git. Khi Git chuyển từ image A sang image B, controller phải biết B là đích mới, đối chiếu với Deployment đang dùng A và xác định có được sync hay chỉ báo khác biệt. Sau khi áp dụng B, nó tiếp tục quan sát rollout thay vì coi việc gửi yêu cầu API là toàn bộ công việc.

## 2. Phân biệt controller với các thành phần xung quanh

```mermaid
flowchart TD
    U[Web UI / CLI] --> API[Argo CD API server]
    API --> APP[Application và yêu cầu thao tác]
    AS[ApplicationSet controller] --> APP
    APP --> C[Application controller]
    C --> R[Repo-server]
    R --> G[Git / Helm / nguồn cấu hình]
    R -->|Desired manifests| C
    K[Kubernetes API cluster đích] -->|Live resources / watch| C
    C -->|Sync qua API| K
    C --> ST[Trạng thái và kết quả Application]
    ST --> API
    K --> KC[Kubernetes workload controllers]
    KC --> W[Pods và tài nguyên vận hành]
```

Sơ đồ thể hiện quan hệ trách nhiệm, không mô tả mọi service, cache và lời gọi nội bộ.

| Thành phần | Vai trò cần phân biệt |
|---|---|
| API server | Cổng UI/CLI, xác thực, quyền thao tác và quản lý yêu cầu |
| Repo-server | Truy cập nguồn và sinh desired manifests từ revision/path/đầu vào cấu hình |
| Application controller | Đối chiếu ứng dụng và thực hiện quá trình sync |
| ApplicationSet controller | Sinh/quản lý các Application theo generator và template |
| Deployment/ReplicaSet controller | Điều khiển workload theo tài nguyên Kubernetes đã được khai báo |

ApplicationSet controller tạo ra Application để application controller triển khai; nó không thay thế thành phần đồng bộ tài nguyên workload. Vì thế, Application được tạo thành công chưa chứng minh Deployment đã được áp dụng hoặc khỏe. [ApplicationSet và Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/)

Hai ví dụ giúp tránh nhầm trách nhiệm:

- Template Helm lỗi: controller có thể báo lỗi so sánh, nhưng cần điều tra đầu vào dựng manifest và repo-server, không chỉ restart controller.
- Một Pod thuộc Deployment bị xóa rồi được tạo lại: đây có thể là hành động của ReplicaSet controller dù Argo CD không thực hiện sync nào.

## 3. Đầu vào của một lượt đối chiếu

### 3.1. Application mô tả đích và chính sách

Controller cần biết Application thuộc project nào, lấy nguồn nào, chọn revision/path nào và triển khai đến đâu. Những dữ kiện này định nghĩa phạm vi công việc, không chỉ là tên hiển thị trên giao diện.

Một đoạn cấu hình minh họa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-dev
  namespace: argocd
spec:
  project: team-payments
  source:
    repoURL: https://git.example.invalid/platform/gitops.git
    targetRevision: main
    path: environments/dev/payments
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-dev
```

Đây là ví dụ cấu trúc; URL repo là placeholder và project/namespace phải được chuẩn bị trong môi trường thật. Không có `syncPolicy.automated` trong ví dụ, nên đừng coi việc tạo Application này là yêu cầu tự đồng bộ mọi thay đổi.

### 3.2. Desired state là manifest sau khi dựng

Controller phối hợp với repo-server để lấy desired manifests. Với Helm/Kustomize, đó là kết quả dựng từ chart, values, base/overlay và các đầu vào được Application chọn. Khi so sánh sai revision hoặc sai đường dẫn, một vòng điều khiển hoạt động bình thường vẫn có thể duy trì một đích khác với ý định của nhóm.

Trong tình huống `payments-dev`, trước tiên cần xác minh:

```text
repo đúng?
  -> revision đã resolve đúng commit?
    -> path đúng môi trường?
      -> values/overlay/parameters đúng?
        -> desired manifests đúng?
```

### 3.3. Live state được quan sát qua Kubernetes API

Controller dùng Kubernetes watch API để duy trì cache trạng thái cluster, giúp tránh truy vấn lại toàn bộ tài nguyên cho từng lượt reconcile. Tài liệu vận hành cũng phân biệt hàng đợi đối soát ứng dụng với hàng đợi thực hiện sync. [Argo CD High Availability: Application Controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#argocd-application-controller)

Điều này có hai hệ quả thực tế:

1. “Liên tục quan sát” không có nghĩa là mọi giá trị trên giao diện đổi ngay lập tức sau một thao tác.
2. Tăng số thao tác sync đồng thời không tự giải quyết được một lượt render manifest quá chậm hoặc một cluster cache không cập nhật.

## 4. Controller nhận biết tài nguyên thuộc ứng dụng bằng cách nào?

Một namespace có thể chứa nhiều Application và các tài nguyên do operator/người vận hành tạo. Controller cần nhận biết quan hệ tài nguyên–Application, thay vì coi mọi đối tượng trong namespace đều thuộc cùng một ứng dụng.

Argo CD có các phương thức resource tracking dùng annotation, label hoặc kết hợp. Với annotation tracking, `argocd.argoproj.io/tracking-id` mang thông tin gắn tài nguyên với Application; cấu hình đang dùng phải được kiểm tra theo môi trường/phiên bản. [Argo CD Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/)

Ví dụ minh họa một giá trị tracking:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/tracking-id: payments-dev:apps/Deployment:payments-dev/api
```

Không nên tự chép annotation này sang tài nguyên khác để “đưa tài nguyên vào Argo CD”. Tracking liên quan đến danh tính, so sánh, hiển thị và khả năng prune; thay đổi tùy tiện có thể khiến cách hiểu về quyền sở hữu khác với thực tế.

Khi hai Application cùng khai báo một tài nguyên, việc xung đột quyền sở hữu không tự biến mất vì cả hai đều dùng Git. Có thể dùng tùy chọn `FailOnSharedResource=true` để làm sync thất bại khi phát hiện tài nguyên đã được Application khác áp dụng, nhưng vẫn cần thiết kế phạm vi quản lý rõ ràng. [Argo CD Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found)

## 5. Từ đầu vào đến kết quả đối chiếu

Ở mức khái niệm, một lượt xử lý có thể được đọc như sau:

```text
Đọc Application và cấu hình liên quan
    -> lấy desired manifests
    -> lấy live resources liên quan
    -> chuẩn bị dữ liệu so sánh theo chiến lược hiện hành
    -> tính diff và đánh giá health
    -> cập nhật kết quả/conditions
    -> xét yêu cầu hoặc chính sách sync
```

Đây là mô hình học tập, không phải cam kết mọi nhánh xử lý nội bộ luôn chạy theo đúng một chuỗi tuyến tính. Lỗi đầu vào, thao tác đang chạy và dữ liệu cache có thể làm luồng đi theo nhánh khác.

### 5.1. Đối chiếu không phải so sánh nguyên văn file

Live resource có UID, thời gian tạo, trường mặc định, `status` và trường do các bộ điều khiển khác quản lý. Controller cần tính khác biệt có ý nghĩa theo quy tắc Argo CD, không thể đơn giản so sánh từng dòng Git YAML với `kubectl get -o yaml`.

Một ví dụ phân tích diff:

| Quan sát | Câu hỏi controller/người vận hành cần giải quyết |
|---|---|
| Deployment chưa tồn tại | Chưa sync, bị xóa hay tạo thất bại? |
| Image live khác desired | Thay đổi mới đang chờ hay thao tác ngoài Git? |
| Tài nguyên đã bỏ khỏi desired còn ở live | Có thuộc quản lý của ứng dụng và được phép prune không? |
| Webhook thay một trường | Cần sửa nguồn, phân quyền sở hữu hay cấu hình ngoại lệ? |
| Không dựng được manifest | Chưa thể xác định đích để đánh giá đồng bộ đáng tin cậy |

### 5.2. Đối chiếu và sức khỏe là hai phép đánh giá khác nhau

Diff trả lời cấu hình có khớp không. Health trả lời tài nguyên đạt điều kiện vận hành được kiểm tra chưa. Controller có thể báo `Synced` trong khi Deployment vẫn `Progressing` hoặc `Degraded` vì cấu hình khớp Git nhưng rollout gặp lỗi.

Người vận hành cần đọc ít nhất `status.sync`, `status.health`, `status.conditions` và `status.operationState` khi chúng có mặt. Đặc biệt, một operation thành công trong lịch sử không chứng minh trạng thái hiện tại còn khớp sau commit mới.

## 6. Vì sao phát hiện OutOfSync chưa chắc dẫn đến sync?

Controller có hai loại quyết định cần tách:

- **Quyết định quan sát:** ứng dụng có khác đích không, khác ở đâu và có lỗi gì?
- **Quyết định hành động:** có yêu cầu/chính sách cho phép đưa đích vào cluster không?

Auto-sync, self-heal và prune điều khiển những hành vi khác nhau. Self-heal cho phép sửa lệch live theo cấu hình; prune cho phép xóa tài nguyên được quản lý đã không còn trong desired manifests. Auto-sync cũng có quy tắc về trạng thái ứng dụng, revision/tham số và lần thử trước; retry cần được hiểu theo cấu hình tương ứng. [Argo CD Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Ví dụ cấu hình minh họa:

```yaml
spec:
  syncPolicy:
    automated:
      selfHeal: true
      prune: false
      allowEmpty: false
```

Với đoạn này, trong điều kiện thông thường, controller có thể tự đưa một trường live bị chỉnh lệch về desired state, nhưng việc bỏ một tài nguyên khỏi Git chưa được tự động prune. Không dùng một cờ “tự động” để suy ra mọi loại thay đổi đều được thực hiện.

Ngoài chính sách sync, yêu cầu còn phải phù hợp các ràng buộc liên quan. AppProject có thể giới hạn repo nguồn, cluster/namespace đích và loại tài nguyên được triển khai. Quyền người dùng trong Argo CD và quyền danh tính mà Argo CD dùng với Kubernetes cũng là các lớp khác nhau. [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Nếu một người có quyền bấm Sync nhưng danh tính phía cluster không được tạo Deployment, yêu cầu vẫn có thể thất bại. Nếu project không cho phép cluster đích, tăng quyền Kubernetes không sửa đúng lớp lỗi đó.

## 7. Controller thực hiện một lần sync như thế nào?

Xét một yêu cầu sync hợp lệ cho `payments-dev`:

```mermaid
sequenceDiagram
    participant U as Người vận hành
    participant A as Argo CD API
    participant C as Application controller
    participant R as Repo-server
    participant K as Kubernetes API
    U->>A: Yêu cầu sync Application
    A-->>C: Ghi nhận yêu cầu thao tác
    C->>R: Lấy desired manifests theo đầu vào
    R-->>C: Manifest đã dựng hoặc lỗi
    C->>K: Thực hiện thao tác tài nguyên theo kế hoạch sync
    K-->>C: Kết quả API và trạng thái quan sát
    C->>K: Theo dõi tài nguyên và tiến trình cần chờ
    C-->>A: Cập nhật operation, sync status, health
    A-->>U: Hiển thị tiến trình/kết quả
```

Luồng minh họa bỏ qua cache và các nhánh tối ưu. Yêu cầu tự động có thể khởi phát từ chính sách thay cho thao tác người dùng; phần thực hiện vẫn thuộc vòng điều khiển của controller.

### 7.1. Áp dụng tài nguyên và điều phối hook

Controller không phải chỉ chạy một lệnh áp dụng toàn bộ YAML rồi kết thúc. Sync có thể gồm kiểm tra, áp dụng, chờ tài nguyên, chạy hook và prune theo cấu hình.

Hooks như `PreSync`, `Sync`, `PostSync` định nghĩa thời điểm tài nguyên hook tham gia. Sync waves bổ sung thứ tự giữa tài nguyên. Một hook thất bại có thể khiến operation thất bại; một tài nguyên chưa khỏe ở giai đoạn trước có thể khiến tiến trình chưa đi tiếp. [Argo CD Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

Ví dụ, khi migration được mô tả bằng một Job hook, controller tạo và theo dõi Job; mã migration chạy trong workload của Job, không phải trở thành logic nghiệp vụ bên trong tiến trình application controller.

### 7.2. Sync không phải một giao dịch nguyên tử của toàn ứng dụng

Giả sử ConfigMap được cập nhật thành công nhưng Deployment bị admission policy từ chối. Không được suy ra cluster vẫn nguyên vẹn như trước lần sync. Cần đọc kết quả từng tài nguyên và operation để biết phần nào đã thực hiện.

Tương tự, rollback manifest không tự đảo migration hoặc phục hồi dữ liệu. Trong sự cố, phải xác định trạng thái hiện tại, đích Git đang có hiệu lực và phụ thuộc dữ liệu trước khi chọn sửa tiến hoặc hoàn tác.

### 7.3. Kubernetes tiếp tục điều khiển workload

Sau khi Deployment được cập nhật, Kubernetes Deployment/ReplicaSet controller quản lý quá trình tạo và thay Pod. Application controller theo dõi kết quả ở lớp tài nguyên để tiếp tục đánh giá health/operation. Nó không thay scheduler, kubelet, container runtime hay network plugin.

Nếu Pod không kéo được image, cần kiểm tra registry, image reference, credential và mạng phía node. Restart application controller không tạo ra image bị thiếu.

## 8. Điều gì làm xuất hiện lượt xử lý mới?

Những tác nhân thường gặp gồm thay đổi Application/cấu hình liên quan, thay đổi tài nguyên live, yêu cầu refresh/sync và kiểm tra nguồn theo cấu hình. Webhook giúp rút ngắn thời gian chờ phát hiện thay đổi nguồn; webhook đi vào API server để kích hoạt xử lý phù hợp, không trực tiếp mang quyền apply manifest vào cluster. [Argo CD Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/)

Đừng giả định mỗi update của mọi trường luôn tạo ra một lần reconcile đầy đủ. Argo CD có thể bỏ qua các cập nhật trường đã được cấu hình khi health không đổi để giảm xử lý không cần thiết. Quy tắc bỏ qua resource updates cần phân biệt về mục đích với quy tắc bỏ qua khác biệt cấu hình. [Argo CD Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/)

Ví dụ: một operator cập nhật timestamp trong `status` thường xuyên. Nếu mỗi lần đổi timestamp đều khiến nhiều Application render lại, tải có thể tăng dù không có thay đổi triển khai. Cần tìm trường/tài nguyên gây sự kiện và đánh giá ý nghĩa của nó, thay vì giảm tần suất quan sát toàn hệ thống một cách mù quáng.

## 9. Hàng đợi, cache và khả năng mở rộng

Application controller xử lý nhiều ứng dụng và nhiều sự kiện, nên cần giới hạn đồng thời. Các tham số như `--status-processors` và `--operation-processors` phục vụ hai nhóm xử lý khác nhau; triển khai nhiều replica còn cần cơ chế phân phối/sharding phù hợp. [Argo CD High Availability](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/)

Một chuỗi độ trễ cần xem theo nguyên nhân:

```text
Sự kiện xuất hiện
  -> đợi được xử lý
    -> lấy/dựng manifest
      -> đối chiếu live
        -> đợi/thực hiện sync
          -> đợi tài nguyên đạt điều kiện
```

Ví dụ phân biệt:

- Hàng đợi có nhiều Application, controller dùng hết CPU: cần xem tải xử lý và nguồn sự kiện.
- Controller chủ yếu chờ repo-server dựng chart chậm: tăng operation processors có thể tăng thêm áp lực vào repo-server.
- API cluster bị giới hạn tốc độ hoặc có độ trễ cao: tăng số yêu cầu đồng thời có thể làm lỗi nặng hơn.
- Operation chờ Job migration: cần xem tiến trình Job, không suy ra hàng đợi controller bị kẹt.

Không sao chép giá trị tuning của một hệ thống lớn vào lab. Trước tiên đo workload, loại sự kiện, thời gian render, API latency và tài nguyên tiến trình; sau đó thay từng yếu tố có giả thuyết rõ ràng.

## 10. Quan sát controller qua trạng thái, log và metrics

### 10.1. Bắt đầu từ Application bị ảnh hưởng

```bash
argocd app get payments-dev --refresh --show-operation
argocd app get payments-dev -o yaml
argocd app diff payments-dev
```

`--refresh` yêu cầu làm mới dữ liệu quan sát; `--hard-refresh` còn làm mới cache target manifests. Đây là lựa chọn về dữ liệu đọc, không phải một chế độ sync mạnh hơn. [Lệnh argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

Ghi lại revision, cluster/namespace, conditions, message và giai đoạn operation. Trong môi trường auto-sync, refresh có thể dẫn đến hành động theo chính sách sau khi phát hiện khác biệt; nó không phải cơ chế tạm dừng triển khai.

### 10.2. Kiểm tra Pod controller và log đúng phạm vi

Nếu namespace cài đặt là `argocd` và dùng label chuẩn:

```bash
kubectl -n argocd get pods -l app.kubernetes.io/name=argocd-application-controller
kubectl -n argocd logs -l app.kubernetes.io/name=argocd-application-controller --all-containers=true --prefix --tail=100
```

Tên/label có thể khác theo cách cài đặt. Trong hệ thống nhiều replica, cần tìm replica phụ trách cluster và lọc log theo Application, cluster, thời điểm, operation/revision. Một lần đọc 100 dòng cuối không đủ chứng minh controller không có lỗi.

Các nhóm thông tin cần phân biệt trong log:

| Nhóm lỗi/dấu hiệu | Hướng kiểm tra |
|---|---|
| Lấy/render manifest thất bại | Nguồn, credential/CA, revision, path, values và repo-server |
| Lỗi kết nối/list/watch cluster | API endpoint, mạng, danh tính, quyền và cache |
| Tài nguyên bị từ chối khi áp dụng | Kubernetes RBAC, admission, schema, quota |
| Operation chờ tài nguyên/hook | Conditions, events và log workload tương ứng |
| Reconcile quá nhiều | Sự kiện live, trường thay đổi liên tục và phạm vi bỏ qua hợp lý |

Không đưa token hoặc nội dung Secret vào báo cáo. Điều cần chia sẻ là mã lỗi, tài nguyên, thời điểm và quan hệ với operation.

### 10.3. Metrics giúp xác định hiện tượng trên diện rộng

Các metric chính thức có thể dùng để bắt đầu:

| Metric | Câu hỏi gợi ý |
|---|---|
| `argocd_app_reconcile` | Thời gian đối soát có tăng không? |
| `argocd_app_sync_total` | Tần suất/kết quả sync có bất thường không? |
| `argocd_cluster_connection_status` | Cluster có đang được báo kết nối tốt không? |
| `argocd_cluster_api_resource_objects` | Quy mô đối tượng cache có thay đổi đáng kể không? |

Tên, label và cách bật một số metric cần đối chiếu với phiên bản đang dùng. Metric về reconcile không tự đo mức thành công nghiệp vụ của ứng dụng. [Argo CD Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/)

## 11. Tình huống thực hành: theo dấu một thay đổi qua controller

Dùng một Application lab đã ổn định, chế độ sync thủ công, không có thay đổi đồng thời. Bài này quan sát kiến trúc, không yêu cầu dừng controller hay làm gián đoạn hệ thống Argo CD.

1. Ghi lại source/revision, sync status, health và operation gần nhất.
2. Trong Git, đổi một cấu hình nhỏ dễ nhận biết, chẳng hạn giá trị trong ConfigMap mà workload lab cho phép thay.
3. Commit/push đúng nguồn được theo dõi và yêu cầu refresh nếu cần.
4. Xác nhận desired manifest đã chứa giá trị mới, Application có diff còn live chưa đổi.
5. Yêu cầu sync, quan sát operation và kiểm tra live resource.
6. Đọc log controller quanh thời điểm đó, nối sự kiện với Application và kết quả tài nguyên.
7. Hoàn tác thay đổi lab qua Git nếu cần và đưa ứng dụng về trạng thái ổn định.

Bảng ghi nhận:

| Mốc | Bằng chứng nguồn | Bằng chứng controller | Bằng chứng cluster |
|---|---|---|---|
| Ban đầu | Commit A | Sync/health đã quan sát | Giá trị cũ |
| Git đổi | Commit B và desired manifest mới | Diff/conditions sau refresh | Giá trị vẫn cũ khi chưa sync |
| Sync | Revision được yêu cầu | Operation và kết quả tài nguyên | Giá trị mới |
| Sau sync | Đích hiện hành | Sync status, health | Workload hoạt động theo cấu hình |

Nếu không thấy hành vi dự kiến, hãy xác định điểm đứt trong bảng: nguồn chưa được quan sát, chưa tính được diff, không có quyền sync, API từ chối hay workload chưa đạt điều kiện. Không gom tất cả thành “controller không chạy”.

## 12. Khi controller ngừng hoạt động, điều gì bị ảnh hưởng?

Ứng dụng đã triển khai có thể tiếp tục chạy vì workload do Kubernetes quản lý. Tuy nhiên, đối chiếu mới, phát hiện drift, thực hiện sync và cập nhật trạng thái Argo CD phụ thuộc controller sẽ bị ảnh hưởng hoặc chậm lại.

Một màn hình còn hiển thị `Healthy` có thể là kết quả quan sát trước đó. Muốn biết dữ liệu còn mới hay không, phải kiểm tra thời điểm, hoạt động controller và trạng thái tài nguyên trực tiếp khi cần. Đừng dùng trạng thái cũ làm bằng chứng rằng một thay đổi Git vừa được xử lý.

Khi tiến trình trở lại, cần theo dõi khả năng kết nối, khôi phục dữ liệu quan sát và xử lý công việc tồn đọng. Không mặc định restart đồng nghĩa mọi ứng dụng lập tức được sửa hoặc tất cả thao tác thất bại tự động được thử vô hạn.

## 13. Tự kiểm tra cách hiểu

Bạn nên giải thích được các tình huống:

- ApplicationSet đã sinh Application nhưng Deployment chưa xuất hiện: kiểm tra thành phần và trạng thái nào tiếp theo?
- Git đúng nhưng repo-server render lỗi: vì sao controller chưa thể kết luận trạng thái đồng bộ bình thường?
- Controller báo `OutOfSync` nhưng không thay cluster: chính sách/quyền nào có thể giải thích?
- Deployment đã áp dụng, Pod không kéo được image: phần việc nào của Argo CD đã thực hiện, phần nào cần điều tra ở Kubernetes?
- Một timestamp thay đổi liên tục làm nhiều lượt reconcile: nên thu thập bằng chứng nào trước khi tuning?
- Controller tạm dừng nhưng Pod vẫn phục vụ: vì sao điều này không mâu thuẫn với vai trò của controller?

Application controller gắn trạng thái đích với cluster bằng quan sát, đối chiếu và thao tác có điều kiện. Hiểu rõ các điểm giao với repo-server, API server, ApplicationSet và Kubernetes giúp bạn tìm đúng nguyên nhân khi GitOps chưa hội tụ.
