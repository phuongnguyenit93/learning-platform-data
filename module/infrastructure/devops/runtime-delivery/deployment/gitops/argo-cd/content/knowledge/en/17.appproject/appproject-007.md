# Thiết lập sync windows với lịch, múi giờ và quyền đồng bộ thủ công

Sync window là quy tắc thời gian trong AppProject để cho phép hoặc chặn việc đồng bộ Application. Nó phù hợp khi đội vận hành chỉ muốn triển khai trong giờ có người theo dõi, đóng băng thay đổi ở một khoảng bảo trì hoặc cho phép một ngoại lệ manual sync được quản lý.

Để cấu hình đúng, phải tách ba quyết định: window chọn Application nào, window có đang active theo lịch và múi giờ hay không, rồi việc sync tự động/thủ công có được phép theo tập window khớp hay không. Chỉ nhìn một dòng cron chưa đủ kết luận kết quả.

## 1. Sync window điều khiển điều gì?

Một window có `kind: allow` hoặc `kind: deny`, `schedule` dạng cron, `duration` và selector. Nhiều window có thể ảnh hưởng cùng một Application. Sync windows tác động cả manual và automated sync; deny đang active có ưu tiên chặn so với allow đang active, trừ ngoại lệ manual được cấu hình phù hợp. [Argo CD: Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

Sync window không phải:

- Một cron job bắt buộc triển khai vào đúng mỗi mốc mở cửa.
- Một cơ chế thay đổi nguồn Git hoặc phê duyệt nội dung commit.
- Kubernetes RBAC hay quyền đăng nhập Argo CD.
- Cơ chế chặn mọi thao tác trực tiếp vào Kubernetes API hoặc mọi controller khác.

Application vẫn có thể được refresh, render và phát hiện `OutOfSync` khi cửa sổ chặn việc áp dụng. Điều đó giúp người vận hành thấy thay đổi đang chờ. Nếu nhiều commit xuất hiện trong thời gian chờ, đừng coi window là hàng đợi bảo đảm từng commit sẽ lần lượt được triển khai; cần kiểm tra revision mà Application đang theo dõi khi sync được thực hiện.

```mermaid
flowchart LR
    G[Git có thay đổi] --> C[Render và so sánh desired/live]
    C --> O[Application có thể OutOfSync]
    O --> W{Sync window và các quyền cho phép?}
    W -->|Có| S[Thực hiện sync]
    W -->|Chưa| P[Giữ trạng thái chờ, tiếp tục quan sát]
```

## 2. Những field cần hiểu

```yaml
spec:
  syncWindows:
    - kind: allow
      schedule: "0 9 * * 1-5"
      duration: 8h
      timeZone: Asia/Ho_Chi_Minh
      applications:
        - "*-prod"
      manualSync: false
      description: "Giờ triển khai thường lệ của các ứng dụng production"
```

| Field | Ý nghĩa |
|---|---|
| `kind` | `allow` hoặc `deny` |
| `schedule` | Mốc bắt đầu lặp lại theo cron |
| `duration` | Độ dài mỗi lần mở/đóng cửa sổ |
| `timeZone` | Múi giờ dùng để diễn giải lịch |
| `applications` | Chọn theo tên Application |
| `namespaces` | Chọn theo destination namespace của Application |
| `clusters` | Chọn theo cluster đích của Application |
| `andOperator` | Dùng AND giữa các nhóm selector thay cho OR mặc định |
| `manualSync` | Cho phép ngoại lệ manual khi window lẽ ra chặn sync |
| `description` | Ghi mục đích hoặc thông tin thay đổi cần thiết |
| `syncOverrun` | Ở phiên bản hỗ trợ, cho phép operation đang chạy tiếp tục qua một chuyển tiếp window phù hợp |

Tên YAML là `andOperator`, không phải tên biến `UseAndOperator` trong mã Go. Trước khi sử dụng field mới như `syncOverrun`, kiểm tra server và CRD đã cài, không chỉ phiên bản CLI. Các field và logic đánh giá nằm trong kiểu SyncWindow của Argo CD. [Mã nguồn API SyncWindows](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/types.go).

## 3. Viết lịch cron và duration

Sync windows sử dụng lịch năm field:

```text
phút  giờ  ngày-trong-tháng  tháng  ngày-trong-tuần
```

Ví dụ:

| `schedule` | Diễn giải theo `timeZone` của window |
|---|---|
| `"0 9 * * 1-5"` | Bắt đầu lúc 09:00 từ thứ Hai đến thứ Sáu |
| `"30 22 * * *"` | Bắt đầu lúc 22:30 hằng ngày |
| `"0 0 * * 0"` | Bắt đầu lúc 00:00 Chủ nhật |
| `"*/15 * * * *"` | Có mốc bắt đầu mỗi 15 phút |

Cron xác định **mốc bắt đầu**, duration xác định khoảng có hiệu lực sau mỗi mốc. Ví dụ `schedule: "0 9 * * 1-5"` với `duration: 8h` mô tả khoảng triển khai thường lệ từ 09:00 đến khoảng 17:00 trong các ngày làm việc đã chọn. Hãy tránh dùng snapshot đúng sát biên để kết luận một lịch sai; đọc thời điểm và trạng thái window thực tế.

Duration dùng dạng thời lượng như `30m`, `1h`, `1h30m` hoặc `24h`. Không tự đổi `1d` thành một giả định được hỗ trợ. Cron của Argo CD được parse với các thành phần phút, giờ, ngày, tháng và ngày trong tuần; không thêm field giây như một lịch Quartz sáu hoặc bảy field. [Mã nguồn parse sync window](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/types.go), [tài liệu thư viện cron](https://pkg.go.dev/github.com/robfig/cron/v3).

Nếu cấu hình đồng thời ngày trong tháng và ngày trong tuần, cần kiểm tra semantics parser thay vì giả định hai điều kiện luôn được AND. Với lịch triển khai thông thường, dùng mẫu đơn giản, dễ kiểm chứng, rồi ghi một vài mốc dự kiến làm ví dụ.

### Window lặp chồng nhau

```yaml
schedule: "* * * * *"
duration: 2m
```

Lịch này có mốc bắt đầu mỗi phút, mỗi lần dài hai phút. Các khoảng chồng nhau tạo trạng thái active gần như liên tục theo phép đánh giá lịch. Nó hữu ích cho lab không phụ thuộc giờ đang chạy, nhưng không phải mẫu “chỉ cho sync hai phút mỗi giờ”.

Nếu muốn một khoảng ngắn mỗi giờ, mốc cron cần lặp mỗi giờ, chẳng hạn `"0 * * * *"` với duration phù hợp. Luôn đọc kết hợp cả tần suất lẫn độ dài; một lịch rất thường xuyên với duration dài có thể vô tình mở hoặc chặn liên tục.

## 4. Múi giờ phải được khai báo rõ

Ví dụ:

```yaml
timeZone: Asia/Ho_Chi_Minh
schedule: "0 9 * * 1-5"
duration: 8h
```

Với múi giờ Việt Nam hiện hành UTC+07:00, 09:00 tương ứng 02:00 UTC. Dữ liệu múi giờ IANA có định danh `Asia/Ho_Chi_Minh` với offset hiện hành này. [IANA Time Zone Database: Asia](https://data.iana.org/time-zones/tzdb/asia).

Không để múi giờ của trình duyệt, máy chạy CLI hoặc người xem UI quyết định cách bạn giải thích lịch. Nếu không chỉ định, Argo CD dùng UTC theo cấu hình/logic mặc định hiện hành; viết `timeZone` tường minh giúp người đọc không phải đoán.

Khi điều tra sai lệch thời gian, ghi cả:

```text
Thời điểm quan sát UTC:
Thời điểm địa phương tương ứng:
Window timeZone:
Schedule và duration:
Application/destination đang xét:
Window đang active hay inactive theo server:
```

Dùng định danh IANA hợp lệ, không dùng một nhãn tự nghĩ như `Vietnam Time`. Không giả định sai tên múi giờ luôn bị mọi đường API từ chối: hành vi validation/fallback phụ thuộc phiên bản và đường cấu hình. Đọc cấu hình live cùng trạng thái thực tế sau khi cập nhật.

Với vùng có daylight saving time, kiểm tra các mốc chuyển giờ và thời lượng nghiệp vụ mong muốn. Không thay một zone có quy tắc thay đổi theo mùa bằng offset cố định chỉ vì nó khớp trong một tuần thử nghiệm.

## 5. Selector chọn Application nào?

Ba nhóm chọn theo:

- `applications`: tên Application.
- `namespaces`: `spec.destination.namespace`, không phải namespace lưu đối tượng Application.
- `clusters`: cluster đích theo định danh được Application sử dụng.

Mỗi nhóm hỗ trợ mẫu wildcard. Mặc định, các nhóm selector được kết hợp bằng **OR**. [Argo CD: Relationship between Sync Windows and Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/#relationship-between-sync-windows-and-applications).

Ví dụ:

```yaml
applications:
  - "payments-*"
namespaces:
  - production
```

Theo OR, window ảnh hưởng Application tên `payments-dev` ngay cả khi nó deploy namespace `development`; nó cũng ảnh hưởng Application `catalog` nếu destination namespace là `production`.

Muốn yêu cầu cả tên lẫn destination namespace khớp:

```yaml
applications:
  - "payments-*"
namespaces:
  - production
andOperator: true
```

| Application | Destination namespace | OR mặc định | AND giữa hai nhóm |
|---|---|---|---|
| `payments-api` | `production` | Khớp | Khớp |
| `payments-dev` | `development` | Khớp | Không khớp |
| `catalog` | `production` | Khớp | Không khớp |
| `catalog-dev` | `development` | Không khớp | Không khớp |

AND áp dụng giữa các nhóm đã cấu hình; danh sách nhiều mẫu trong một nhóm vẫn là các lựa chọn để khớp nhóm đó. Kiểm tra Assigned Windows của một vài Application đại diện sau thay đổi. Một selector quá rộng có thể tác động nhiều ứng dụng cùng project; selector không khớp lại có thể khiến Application không được bảo vệ bởi lịch dự kiến.

## 6. Bảng quyết định cho một yêu cầu sync mới

Bảng dưới xét những window **khớp Application đang xét**, không phải mọi window có trong project. Chưa xét operation đang chạy và overrun:

| Tập window khớp tại thời điểm yêu cầu | Automated sync mới | Manual sync mới theo window |
|---|---|---|
| Không có window khớp | Được phép | Được phép |
| Có allow đang active, không có deny active | Được phép | Được phép |
| Có allow khớp nhưng không allow nào active, không deny active | Bị chặn | Chỉ có ngoại lệ nếu các allow inactive liên quan đều cho manual |
| Có deny active, không có ngoại lệ manual đầy đủ | Bị chặn | Bị chặn |
| Có deny active và tất cả deny active đều cho manual | Bị chặn | Được phép theo ngoại lệ manual |
| Chỉ có deny khớp nhưng tất cả đang inactive | Được phép | Được phép |

Một allow đang active không thắng deny đang active. Một Application không khớp bất kỳ allow nào cũng không tự bị chặn chỉ vì project có allow dành cho một Application khác.

Đặc biệt, `manualSync: false` trên một allow window **không cấm mọi manual sync**. Khi allow đang active và không có deny chặn, manual sync vẫn được phép theo window. Field đó điều khiển ngoại lệ khi việc sync lẽ ra bị window chặn.

Mã nguồn evaluator xét deny active trước, sau đó allow active, rồi trường hợp các allow đều không active. Khi nhiều deny cùng active, chỉ cần một deny không cho manual là ngoại lệ manual bị chặn. Với các allow inactive, cũng không đủ chỉ bật manual trên một cửa sổ nếu cửa sổ liên quan khác vẫn không cho ngoại lệ. [Argo CD: CanSync và các helper đánh giá window](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/types.go).

### Một ví dụ chồng cửa sổ

```yaml
spec:
  syncWindows:
    - kind: allow
      schedule: "0 9 * * 1-5"
      duration: 8h
      timeZone: Asia/Ho_Chi_Minh
      applications:
        - "payments-*"
      manualSync: false
    - kind: deny
      schedule: "0 12 * * 1-5"
      duration: 1h
      timeZone: Asia/Ho_Chi_Minh
      applications:
        - "payments-*"
      manualSync: false
```

Giả sử không có window khác khớp:

| Thời điểm địa phương | Kết quả |
|---|---|
| Thứ Hai 10:00 | Allow active, automated/manual đều được window cho phép |
| Thứ Hai 12:30 | Deny active, cả hai bị chặn theo cấu hình trên |
| Thứ Hai 18:00 | Allow không active, không có ngoại lệ manual nên bị chặn |
| Chủ nhật 10:00 | Allow khớp ứng dụng nhưng không active; bị chặn ngoài lịch |

Nếu bật `manualSync: true` trên allow, ngoại lệ manual có thể áp dụng ngoài giờ, kể cả cuối tuần; nó không chỉ có tác dụng trong các ngày nêu ở cron. Nếu muốn giữ khoảng nghỉ trưa tuyệt đối với manual, deny đang active vẫn phải không cho ngoại lệ. Hãy mô tả yêu cầu nghiệp vụ rồi kiểm tra bảng thời điểm, thay vì chỉnh bool đến khi một lần thử đi qua.

## 7. Ngoại lệ manual không tự cấp quyền người dùng

Để một người manual sync được, ít nhất phải có:

1. Quyền thao tác Application trong Argo CD phù hợp.
2. Window cho phép yêu cầu manual tại thời điểm đó.
3. Source, destination và resource policy của AppProject hợp lệ.
4. Credentials/quyền Kubernetes và admission cho phép thao tác thực tế.

`manualSync: true` không thêm một người vào nhóm triển khai, không cấp quyền sửa project và không vượt qua việc thiếu quyền API ở cluster đích. Argo CD RBAC quản lý hành động của người dùng/pipeline trên Application và các tài nguyên của Argo CD. [Argo CD: RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

Cần phân biệt hai thẩm quyền:

| Thẩm quyền | Tác động |
|---|---|
| Được sync Application | Có thể gửi yêu cầu triển khai trong điều kiện policy cho phép |
| Được sửa sync windows/AppProject | Có thể thay đổi chính điều kiện thời gian hoặc ngoại lệ |

Nếu bật manual trên một window chọn nhiều Application, ngoại lệ áp dụng cho tập được chọn theo policy; nó không chỉ dành cho một người vừa xin hỗ trợ. Muốn quản lý nhóm người nào được dùng ngoại lệ, thiết kế RBAC tương ứng và giữ bằng chứng ai thực hiện thao tác.

Một pipeline gọi API/CLI sync là một yêu cầu được khởi tạo thủ công theo luồng API, dù nó chạy từ máy tự động hóa. Không coi mọi lệnh từ CI là automated sync của application controller. Xác định đúng loại operation khi điều tra ngoại lệ manual.

## 8. Sync đang chạy qua biên cửa sổ

Một operation có nhiều tài nguyên, hook hoặc wave có thể bắt đầu trong cửa sổ rồi còn chạy khi cửa sổ đóng. Không khẳng định mọi phiên bản đều luôn cho chạy hết hoặc luôn hủy tức thì.

Ở phiên bản hỗ trợ `syncOverrun`, có thể cấu hình để operation đang chạy tiếp tục trong các trường hợp phù hợp:

```yaml
- kind: allow
  schedule: "0 9 * * 1-5"
  duration: 8h
  timeZone: Asia/Ho_Chi_Minh
  applications:
    - "payments-*"
  syncOverrun: true
```

Với deny window, overrun có thể cho operation đã bắt đầu khi được phép tiếp tục sau khi deny mở; operation mới vẫn bị chặn. Các window chồng nhau phải được xét cùng nhau, không chỉ một bool trên một window. [Argo CD: Sync Overrun](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/#sync-overrun).

Cần giữ hai giới hạn:

- Không lấy `syncOverrun` làm cách bắt đầu một operation mới ngoài giờ.
- Window không rollback các thao tác đã hoàn tất và không làm Kubernetes ngừng chạy controller cho đối tượng đã áp dụng.

Nếu tổ chức yêu cầu không có thay đổi sau giờ đóng, cần xem thời lượng triển khai, các bước đã gửi sang cluster và controller ngoài Argo CD. Lịch của Argo CD không tạo một giao dịch thời gian bao trùm mọi tác động của hệ thống.

## 9. Thực hành bằng cửa sổ active liên tục trong project riêng

Lab này không cần thay đồng hồ hay chờ đến một giờ cụ thể. Nó dùng ConfigMap riêng và hai window lặp mỗi phút để kiểm tra deny ưu tiên, manual bị chặn và manual được cho phép theo ngoại lệ.

Không đưa mẫu active liên tục vào project dùng chung. Namespace `sync-window-lab` đã được chuẩn bị, không có dữ liệu hoặc workload thật. Application standalone, không có nguồn quản lý phía trên thay đổi policy trong lúc học.

### 9.1. Baseline project và Application

`bootstrap/sync-window-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: sync-window-lab
  namespace: argocd
spec:
  description: "Observe sync window decisions with a dedicated ConfigMap"
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: sync-window-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
  syncWindows: []
```

Manifest ConfigMap trong path Git `lab/sync-window`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: sync-window-demo
  namespace: sync-window-lab
  labels:
    training.example.com/lab: sync-window
data:
  message: "baseline before window tests"
```

Manifest Application nằm ngoài path workload:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: sync-window-demo
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: sync-window-lab
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/sync-window
  destination:
    server: https://kubernetes.default.svc
    namespace: sync-window-lab
  syncPolicy: {}
```

Thay repository URL bằng môi trường lab thực tế và giữ nó khớp với sourceRepos. Lab minh họa in-cluster; nếu dùng cluster từ xa, thay server URL đúng đăng ký và xác nhận context đích riêng. Không bật automated sync ở baseline.

### 9.2. Đọc context và triển khai baseline

Các lệnh dùng Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd
PROJECT=sync-window-lab
APP=sync-window-demo
TARGET_NAMESPACE=sync-window-lab

argocd version --argocd-context "$ARGO_CONTEXT"
kubectl --context "$TARGET_CONTEXT" get namespace "$TARGET_NAMESPACE"
```

Đưa manifest qua luồng Git/bootstrap của lab. Người vận hành project có thể apply đúng file project vào cluster quản lý:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/sync-window-project.yaml
```

Sau khi Application đã được tạo và source workload đã commit/push:

```bash
argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap sync-window-demo -o yaml
```

Xác minh ConfigMap có dữ liệu baseline và chỉ tài nguyên này thuộc Application lab. Nếu có lỗi repository, project hoặc Kubernetes quyền, giải quyết trước khi thử cửa sổ. `app diff` có thể báo có khác biệt bằng exit code; đọc nội dung để phân biệt với lỗi render.

### 9.3. Thêm allow và deny cùng active

Trong đúng project lab, thay phần `syncWindows` bằng:

```yaml
syncWindows:
  - kind: allow
    schedule: "* * * * *"
    duration: 2m
    timeZone: Asia/Ho_Chi_Minh
    applications:
      - sync-window-demo
    manualSync: false
    description: "Lab: continuous allow to observe deny precedence"
  - kind: deny
    schedule: "* * * * *"
    duration: 2m
    timeZone: Asia/Ho_Chi_Minh
    applications:
      - sync-window-demo
    manualSync: false
    description: "Lab: block new manual and automated syncs"
```

Giữ nguyên các field source/destination/resource policy. Ghi thay đổi vào nguồn quản lý rồi apply lại đúng manifest project. Đọc trạng thái:

```bash
argocd proj windows list "$PROJECT" --argocd-context "$ARGO_CONTEXT"

argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get appproject "$PROJECT" -o yaml
```

Kỳ vọng hai window khớp và active, Application hiển thị sync bị chặn theo window. Trạng thái hiển thị có thể dùng các nhãn như `Sync Denied` tùy phiên bản. Phải đọc cả Assigned Windows và status, không chỉ kết luận từ file vừa lưu.

Nếu chưa có trạng thái mong đợi, kiểm tra selector, project, nguồn quản lý và lịch live. Không thay đồng hồ hệ thống để ép kết quả.

### 9.4. Tạo thay đổi và xác minh manual bị chặn

Sửa `data.message` trong Git:

```yaml
data:
  message: "change waiting behind the deny window"
```

Commit/push theo quy trình repository, rồi:

```bash
argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Kỳ vọng yêu cầu sync bị từ chối do window; live ConfigMap vẫn có message baseline. Đọc lại:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap sync-window-demo -o jsonpath='{.data.message}{"\n"}'
```

Kết quả chứng minh deny active thắng allow active. Nếu lỗi là RBAC hoặc repository, chưa thể dùng nó làm bằng chứng kiểm thử window. Đọc nội dung lỗi và trạng thái Application để phân loại đúng.

### 9.5. Cho phép ngoại lệ manual trên đúng deny window

Trong file project, đổi **deny window của bài** sang:

```yaml
manualSync: true
```

Không đổi allow, không thêm wildcard selector mới, không xóa các giới hạn project khác. Ghi/apply thay đổi theo nguồn quản lý và đọc windows list cùng Application lần nữa.

Bây giờ automated sync mới vẫn bị deny, nhưng manual được phép theo ngoại lệ nếu không có deny active khác chặn. Thực hiện:

```bash
argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$APP" --sync --timeout 120 \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap sync-window-demo -o jsonpath='{.data.message}{"\n"}'
```

Kỳ vọng message mới được áp dụng. Nếu người dùng không có quyền sync, ngoại lệ window không sửa được lỗi đó. Phải ghi riêng “window cho phép” và “người dùng được cấp quyền” trong kết quả.

### 9.6. Mở rộng tùy chọn: quan sát automated sync vẫn bị chặn

Chỉ thực hiện trong Application lab và khi server/CRD hỗ trợ cấu hình dưới đây. Giữ deny active với manual cho phép, rồi bật automated sync trong đúng nguồn bootstrap Application:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: false
```

Sau khi xác minh cấu hình live, tạo một commit mới đổi message thành `pending automated change`. Refresh Application và đọc message live. Kỳ vọng controller thấy khác biệt nhưng chưa tự áp dụng vì deny đang active; manual ngoại lệ vẫn có thể áp dụng thay đổi đó.

Không kết luận từ việc đợi vài giây mà live chưa đổi. Cần bằng chứng window active, revision mới đã được so sánh, automated policy đúng và trạng thái/log phù hợp nếu cần. Sau thử nghiệm, tắt automated sync qua nguồn quản lý trước khi kết thúc lab.

### 9.7. Khôi phục policy và dọn lab

Đưa project lab về `syncWindows: []` hoặc lịch cuối cùng đã chọn, tùy mục tiêu. Nếu đã thử automated sync, xác nhận nó đã tắt. Đọc lại windows list, Application và ConfigMap để chắc rằng không còn một cửa sổ thử nghiệm tác động về sau.

Nếu dọn Application, xác nhận chỉ có ConfigMap của bài rồi thực hiện xóa theo policy vòng đời đã chọn. Sync windows không phải chính sách giữ dữ liệu hay lựa chọn cascade/non-cascade, nên không dùng việc “đang đóng cửa sổ” làm bằng chứng tài nguyên không thể bị xóa qua một đường khác.

Cập nhật nguồn bootstrap/project để lab không tự xuất hiện lại. Không xóa Namespace do quy trình khác chuẩn bị và không sửa window của project dùng chung để dọn bài.

## 10. Quản lý bằng CLI và nguồn Git

CLI hỗ trợ đọc, thêm và chỉnh window. Ví dụ đọc:

```bash
argocd proj windows list "$PROJECT" --argocd-context "$ARGO_CONTEXT"
```

Thêm một lịch giờ làm việc qua CLI, nếu CLI là nguồn thay đổi được chọn:

```bash
argocd proj windows add "$PROJECT" \
  --kind allow --schedule "0 9 * * 1-5" --duration 8h \
  --time-zone Asia/Ho_Chi_Minh --applications "$APP" \
  --description "Regular deployment hours for the lab" \
  --argocd-context "$ARGO_CONTEXT"
```

Bật ngoại lệ manual bằng CLI cần ID từ danh sách hiện tại:

```bash
# WINDOW_ID phải lấy từ windows list vừa đọc, không đoán từ một ví dụ cũ
argocd proj windows enable-manual-sync "$PROJECT" "$WINDOW_ID" \
  --argocd-context "$ARGO_CONTEXT"
```

Lệnh tương ứng `disable-manual-sync` tắt ngoại lệ. [Argo CD CLI: windows add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_windows_add/), [enable-manual-sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_windows_enable-manual-sync/).

Không chạy cả cách chỉnh YAML trong lab và cách CLI thêm window mà không đối chiếu, vì có thể vô tình tạo thêm window chồng nhau. Nếu project được GitOps quản lý, thao tác CLI trực tiếp có thể bị nguồn Git ghi đè; sửa đúng nguồn hoặc ghi nhận thay đổi theo quy trình đã thống nhất.

ID cửa sổ phải được đọc lại sau khi sửa/thêm/xóa danh sách. Khi cập nhật một danh sách selector, kiểm tra công cụ có thay toàn bộ danh sách hay không; không giả định một giá trị mới chỉ được nối thêm mà giữ mọi giá trị cũ.

## 11. Chẩn đoán sai lịch hoặc sai quyền

| Triệu chứng | Kiểm tra |
|---|---|
| Đang giờ cho phép nhưng vẫn bị chặn | Có deny active khác không? Timezone và selector của tất cả window khớp? |
| Ứng dụng ngoài dự kiến bị chặn | OR mặc định có làm khớp namespace/cluster quá rộng không? |
| Ứng dụng cần bảo vệ vẫn sync được | Nó có thực sự khớp window nào không? Đang dùng đúng AppProject không? |
| Manual bị chặn dù một window bật manual | Có deny active khác không cho manual, hoặc allow inactive khác không cho ngoại lệ? |
| Manual được window cho phép nhưng API báo thiếu quyền | Quyền `applications, sync`, quyền xem Application và các quyền cluster đích |
| Cron chạy lệch bảy giờ | Đã khai báo UTC thay cho giờ Việt Nam, hoặc đang đọc giờ UI khác timezone policy? |
| Lịch thay đổi trong Git nhưng live quay lại cấu hình cũ | Nguồn quản lý project hoặc một quy trình khác đang ghi đè |
| Operation qua biên cửa sổ có hành vi khác kỳ vọng | Server/CRD hỗ trợ overrun không, các window chồng nhau và thời điểm bắt đầu operation |
| Bật allow nhưng không có deploy | Có thay đổi desired/live và automated policy phù hợp không? Window không tự tạo một deployment job |

Phiếu điều tra tối thiểu:

```text
Argo CD server/CLI version:
Application namespace/name và project:
Destination cluster/namespace:
Thời điểm UTC và giờ địa phương:
Tập window khớp:
Window active/inactive, schedule/duration/timeZone:
Manual hay automated operation:
manualSync/syncOverrun liên quan:
Revision, diff và message live:
Nội dung lỗi hoặc trạng thái operation:
```

## 12. Tự kiểm tra hiểu biết

**1. Một allow window đang active, `manualSync: false`, không có deny active. Manual sync bị chặn không?**

Không chỉ vì field đó. Allow đang mở đã cho phép sync; `manualSync` điều khiển ngoại lệ khi cửa sổ lẽ ra chặn.

**2. Hai deny cùng active, một bật manual và một tắt. Có đủ ngoại lệ manual không?**

Không. Cần xét toàn bộ deny active; một deny không cho manual vẫn chặn theo evaluator hiện hành.

**3. Window có `applications: payments-*` và `namespaces: production`, không có `andOperator`. Nó có chỉ áp dụng cho payments trong production không?**

Không. Mặc định OR, mỗi nhóm có thể làm window khớp. Dùng AND nếu yêu cầu thật sự cần cả hai nhóm.

**4. Đặt `timeZone` có đổi múi giờ của Pod ứng dụng không?**

Không. Đây là múi giờ diễn giải lịch sync window, không phải cấu hình thời gian của workload.

**5. Một cron allow mở lúc 09:00 có tự bảo đảm đúng 09:00 một commit được triển khai không?**

Không. Nó cho phép đối soát khi các điều kiện khác phù hợp. Controller, trạng thái Application, revision và policy vẫn tham gia quyết định triển khai.

**6. Có thể dùng manualSync để trao quyền triển khai cho một nhóm chưa có quyền Argo CD không?**

Không. Cần quyền sync độc lập; window chỉ mở điều kiện thời gian.

Một cấu hình sync window tốt có phạm vi selector rõ ràng, lịch/múi giờ dễ kiểm tra, quy tắc chồng cửa sổ có thể giải thích và ngoại lệ manual gắn với quyền vận hành phù hợp. Khi kiểm chứng, đọc quyết định trên Application cùng dữ liệu live thay vì chỉ đọc lịch trong Git.