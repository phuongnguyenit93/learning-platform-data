# Kiểm soát xung đột managedFields khi chuyển sang server-side apply

## 1. Chuyển cách apply cũng là thay đổi cách quản lý field

Một resource Kubernetes có thể được nhiều tác nhân cùng cập nhật: Argo CD, HPA, operator, mutating webhook hoặc người vận hành. Khi chuyển sang server-side apply, cần kiểm tra không chỉ giá trị cuối mà cả field nào thuộc trách nhiệm của tác nhân nào.

Ví dụ, Argo CD quản lý image và biến môi trường của Deployment, còn HPA quản lý số replica. Nếu manifest Git tiếp tục khẳng định một giá trị replica cố định và luồng apply giành lại field đó, hai bộ điều khiển có thể liên tục thay đổi cùng một field.

`metadata.managedFields` giúp quan sát lịch sử quản lý field do API server ghi nhận. Nó không tự thiết kế ranh giới trách nhiệm cho ứng dụng và không bảo đảm mọi tranh quyền đều trở thành lỗi chặn sync.

Bài học tập trung vào đọc ownership, hiểu conflict, đánh giá migration từ client-side apply và thử hành vi trên ConfigMap lab trước khi thay đổi một Application thật.

## 2. Client-side apply và server-side apply khác nhau ở đâu?

| Khía cạnh | Client-side apply | Server-side apply |
|---|---|---|
| Nơi xử lý ý định apply | Client tính toán thay đổi theo cơ chế apply | API server xử lý apply và quản lý field |
| Dấu vết quen thuộc | Annotation `kubectl.kubernetes.io/last-applied-configuration` | `metadata.managedFields` với các entry manager/field |
| Khi nhiều tác nhân ghi | Cần theo dõi lịch sử cập nhật và merge | Có cơ chế phát hiện/xử lý ownership conflict cho apply |
| Khi chuyển đổi | Phải xem annotation và manager cũ | Phải xem tập field được nhận hoặc từ bỏ |

Đừng hiểu bảng theo nghĩa client-side apply không có entry managedFields. Các request create/update/patch vẫn có thể được API server ghi nhận vào field management. Điều cần kiểm tra là `operation`, manager và tập field thật, không chỉ xem có hay không có metadata này.

Server-side apply cho phép mô tả phần ý định mà một workflow chịu trách nhiệm. Nếu client gửi thêm field chỉ vì nó có trong object export, client có thể vô tình khẳng định quyền quản lý những field không định quản lý. Cách phân chia ý định khi xây controller được giải thích trong [bài giới thiệu SSA của Kubernetes](https://kubernetes.io/blog/2021/08/06/server-side-apply-ga/).

Vì vậy, không lấy nguyên live YAML gồm status, managedFields, resourceVersion và các field runtime rồi commit thành nguồn Git để chuẩn bị migration.

## 3. Đọc managedFields theo entry và đường dẫn field

Lấy object cùng thông tin quản lý:

```sh
kubectl --context lab-cluster -n ssa-lab get configmap ownership-demo -o yaml --show-managed-fields
```

`lab-cluster`, namespace và tên resource là minh họa. Lệnh `kubectl get` thường không hiển thị managedFields trong YAML/JSON nếu không yêu cầu cờ tương ứng.

Một đoạn đầu ra rút gọn có thể có dạng:

```yaml
metadata:
  managedFields:
    - manager: lab-owner
      operation: Apply
      apiVersion: v1
      fieldsType: FieldsV1
      fieldsV1:
        f:data:
          f:shared: {}
          f:owner-note: {}
```

Đây là dữ liệu quan sát minh họa, không đưa vào manifest cần apply. Đọc các thành phần:

- `manager`: tên workflow/client được ghi trong request quản lý field.
- `operation`: phân biệt loại quản lý như `Apply` hoặc `Update`.
- `apiVersion`, `subresource` nếu có: ngữ cảnh API mà entry liên quan.
- `fieldsV1`: tập field được ghi nhận cho entry, không phải giá trị hiện tại của từng field.

Trong ví dụ, `f:data` dẫn tới map data; `f:shared` biểu diễn key shared. Với danh sách có khóa, cấu trúc có thể phức tạp hơn. Không áp dụng một quy tắc “mỗi dòng YAML là một owner” cho mọi loại resource.

Tên manager không phải danh tính đăng nhập hay một role bảo mật. Cần kết hợp authorization và audit phù hợp để xác định ai thực hiện request. Không dùng manager name như bằng chứng duy nhất về quyền hoặc độ tin cậy.

## 4. Conflict của SSA không đồng nghĩa mọi lỗi 409

Một SSA conflict xảy ra khi apply muốn thay đổi giá trị field mà manager khác đang quản lý. Khi không ép ghi đè, request có thể bị từ chối cùng thông tin field và manager liên quan.

Ba hướng cần cân nhắc là giữ quyền của manager cũ và bỏ field khỏi ý định mới; dùng cùng giá trị khi muốn chia sẻ trách nhiệm theo cơ chế SSA; hoặc chủ động nhận quyền và ghi đè khi đã thống nhất việc bàn giao. Với `--force-conflicts`, quyền trên field bị xung đột có thể được chuyển theo lần apply đó. Xem [Server-Side Apply: Conflicts](https://kubernetes.io/docs/reference/using-api/server-side-apply/#conflicts).

Không xem shared ownership là cách tránh thiết kế trách nhiệm. Khi hai bên cùng sở hữu một field ở cùng giá trị, việc một bên muốn đổi giá trị sau đó vẫn cần giải quyết quan hệ đó.

Cũng cần phân biệt conflict ownership với lỗi optimistic concurrency do resourceVersion cũ, lỗi immutable field, forbidden hoặc lỗi schema. Thêm force-conflicts không xử lý mọi nhóm lỗi này.

Những request update/patch không phải SSA còn có hành vi khác. Một controller vẫn có thể ghi field theo cơ chế của nó, khiến giá trị thay đổi dù một lần SSA đã thành công. Thành công ở thời điểm apply chưa chứng minh sẽ không còn tranh quyền sau đó.

## 5. Argo CD SSA dùng force-conflicts theo tài liệu hiện hành

Bật SSA cho Application bằng đoạn cấu hình:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
```

Hoặc giới hạn cho một resource:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=true
```

Theo tài liệu hiện hành, Argo CD áp dụng SSA với hành vi tương đương `kubectl apply --server-side --force-conflicts`. Điều đó rất quan trọng: việc resource đang có field do manager khác quản lý không phải lúc nào cũng tạo một lỗi chặn sync để người vận hành được cảnh báo trước. Xem [Server-Side Apply của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#server-side-apply).

Mã triển khai v3.6.3 cũng gắn ForceConflicts với chế độ SSA, được thể hiện trong [resource_ops.go](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/utils/kube/resource_ops.go). Khi vận hành phiên bản khác, xác minh tài liệu và hành vi tương ứng.

Vì vậy, trước khi bật SSA, phải quyết định những field Git được phép khẳng định. Không dựa vào hy vọng API server sẽ chặn mọi lần giành quyền ngoài ý định.

Một dry run SSA bằng kubectl không force rất hữu ích để phát hiện tranh quyền, nhưng nó không mô phỏng đầy đủ hành vi force của Argo CD. Phải giải thích đúng giới hạn của thử nghiệm đó.

## 6. Phân biệt force-conflicts, Force và Replace

| Cơ chế | Ý nghĩa cần hiểu |
|---|---|
| SSA force-conflicts | Giải quyết xung đột field management bằng cách ép ý định apply theo request |
| `Force=true` | Tùy chọn force của luồng sync, có hành vi theo chiến lược apply/replace tương ứng |
| `Replace=true` | Dùng create/replace thay cho apply theo cơ chế Argo CD |
| `FailOnSharedResource=true` | Kiểm tra resource đã được Application Argo CD khác quản lý |

Không dùng `Force=true` như cách gọi khác của field ownership transfer. Nó cũng không phải một cờ để tắt force-conflicts của SSA. Trong tài liệu hiện hành, Force=true đơn lẻ không có ý nghĩa giống force ở client-side khi SSA được dùng.

`Replace=true` có độ ưu tiên cao hơn `ServerSideApply=true`, nên một cấu hình chứa cả hai có thể không thực hiện luồng SSA mà bạn định kiểm tra. Hãy đọc sync options thực tế của Application và annotation resource trước khi kết luận từ một kết quả sync.

`FailOnSharedResource` giải quyết xung đột quản lý giữa các Application, không phải chính sách phân quyền theo manager của Kubernetes. Một resource chưa thuộc Application khác vẫn có thể có field do HPA, operator hoặc client khác ghi.

Không thêm replace/force để làm migration “chắc chắn thành công” khi chưa đánh giá resource bị tái tạo, downtime và dữ liệu liên quan. Mục tiêu là chuyển trách nhiệm đúng, không chỉ loại bỏ thông báo lỗi.

## 7. Migration từ client-side apply cần được xem xét riêng

Argo CD có cơ chế client-side apply migration hỗ trợ chuyển quyền field từ workflow cũ sang SSA. Theo tài liệu hiện hành, tính năng này mặc định được bật và có thể tắt bằng:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
      - ClientSideApplyMigration=false
```

Đây là đoạn cấu hình minh họa để cô lập hành vi trong lab hoặc khi đã có kế hoạch migration khác; không phải khuyến nghị tắt tính năng cho mọi Application.

Có thể chỉ định manager nguồn của migration bằng annotation trên Application:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/client-side-apply-migration-manager: legacy-deployer
```

Manager này là đầu vào của việc chuyển từ client-side workflow cũ, không phải cách tùy ý đổi tên manager SSA chính của Argo CD. Tài liệu hiện hành mô tả kiểm tra entry `operation: Update`, chuyển field ownership về manager SSA của Argo CD và thực hiện apply sau migration. Xem [Client-Side Apply Migration](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#client-side-apply-migration).

Cách triển khai chi tiết đã thay đổi giữa các phiên bản. Đừng trộn hướng dẫn migration cũ với giả định của phiên bản mới mà chưa kiểm tra. Cần thử với đúng Argo CD, Kubernetes và loại resource của môi trường.

Chỉ nhận các field của manager cũ khi đã xác nhận workflow đó không còn tiếp tục quản lý chúng hoặc có kế hoạch bàn giao. Một annotation migration không dừng một operator còn đang chạy.

## 8. Omit field có thể là bàn giao, cũng có thể là xóa ý định cũ

Không có một quy tắc đơn giản rằng “bỏ field khỏi Git thì live field luôn được giữ nguyên”. Trong SSA, kết quả còn phụ thuộc manager trước đó đã quản lý field hay chưa, có manager khác cùng quản lý không, default của API và schema của loại resource.

Ví dụ, một workflow đã sở hữu `data.temporary` rồi bỏ key đó khỏi manifest trong lần apply sau. Nếu không còn bên khác quản lý field, key có thể bị loại khỏi live object. Đây khác với việc một manager mới chưa từng quản lý field đó và chỉ gửi một manifest không chứa nó.

Vì vậy, khi bàn giao field, lập kế hoạch chuyển qua các trạng thái rõ ràng: ai đang sở hữu, bên nhận đã sẵn sàng chưa, khi nào bên cũ thôi khẳng định giá trị và live state được kiểm tra sau mỗi bước ra sao.

Bài toán `spec.replicas` khi có HPA là ví dụ thường gặp. Xóa replicas khỏi Git có thể là mục tiêu đúng về phân chia trách nhiệm, nhưng việc chuyển từ field đã có lịch sử quản lý cần được thử nghiệm để tránh một thay đổi số replica ngoài dự kiến.

Không dùng một lần tắt SSA như phép undo ownership. Chuyển ngược về client-side apply không tự khôi phục nguyên trạng manager, annotation và lịch sử điều khiển cũ.

## 9. Schema quyết định độ hạt của ownership

Không phải map hoặc list nào cũng được quản lý độc lập tới từng phần tử. Schema có thể định nghĩa một cấu trúc là atomic, granular hoặc một danh sách có khóa. Điều đó ảnh hưởng phạm vi field được ghi nhận và phạm vi xung đột.

Ví dụ, với một list atomic, việc hai workflow muốn quản lý hai phần tử khác nhau vẫn có thể đụng tới cùng một đơn vị ownership là cả list. Với list map có khóa phù hợp, những phần tử khác nhau có thể được phân biệt theo schema.

Điều này đặc biệt cần xem xét với custom resource. Không suy luận từ cách ConfigMap hoạt động trong lab rằng một CR của operator sẽ có cùng hành vi. Hãy đọc CRD schema và kiểm tra managedFields thật sau khi apply.

Nếu nâng cấp CRD làm topology field thay đổi, phải đánh giá lại ownership và các client đang ghi. Chuyển đổi API/schema có thể làm phạm vi tranh quyền thay đổi dù tên field nhìn không khác nhiều.

Tài liệu Kubernetes mô tả các marker schema và giới hạn của custom resources trong [Server-Side Apply: Merge Strategy](https://kubernetes.io/docs/reference/using-api/server-side-apply/#merge-strategy). Thiết kế ranh giới field cần dựa trên schema thực tế, không chỉ hình thức YAML.

## 10. Ignore differences không tự giải quyết quyền quản lý

Argo CD cho phép ignore theo JSON pointer, JQ hoặc managedFieldsManagers. Mặc định, điều đó điều chỉnh cách so sánh; không tự bảo đảm field không bị tác động trong mọi lần sync.

Nếu muốn tôn trọng những field bỏ qua trong bước sync, cần đánh giá `RespectIgnoreDifferences=true`. Cơ chế này xử lý đầu ra dựa trên live resource hiện có; nó không phải một giao thức chuyển quyền tổng quát giữa hai controller.

Ví dụ một phạm vi ignore hẹp cho field do controller khác chịu trách nhiệm:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: api
      namespace: application-lab
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
      - RespectIgnoreDifferences=true
```

Đây là ví dụ về điều chỉnh so sánh/sync, không phải một quy trình HPA migration đầy đủ. Phải xác nhận replicas live, manager và hành vi ở lần tạo mới cũng như lần cập nhật. Không mặc định một field đã được bỏ qua sẽ không xuất hiện trong request hoặc không còn được Argo CD chia sẻ ownership.

Mã xử lý tôn trọng ignore có thể sao chép giá trị live vào target áp dụng, nên kiểm tra ownership sau sync vẫn cần thiết. Xem [normalizeTargetResources tại v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/controller/sync.go).

Tránh ignore mọi field của một manager rộng trên toàn bộ resource chỉ để màn hình hết `OutOfSync`. Manager name không phải danh tính bảo mật và có thể bao phủ nhiều field không cùng ý nghĩa nghiệp vụ. Cách khai báo được trình bày trong [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 11. Quy trình chuyển đổi có thể kiểm chứng

Trước khi bật SSA cho Application thật, chọn một tập resource đại diện và xác định:

1. Field nào Git cần quản lý và field nào thuộc controller khác.
2. Manager hiện tại, loại operation và các annotation client-side cũ.
3. Annotation/resource option nào đang dùng Force, Replace hoặc SSA override.
4. Migration có bật không và manager nguồn được chọn là ai.
5. Schema/list topology, immutable field và các điều kiện admission liên quan.
6. Cách giữ revision, theo dõi operation và kiểm tra live state sau thay đổi.

Tạm kiểm soát automation của phạm vi cần thử để tránh tự động áp dụng trước khi review. Nếu Application được ApplicationSet sinh ra, sửa đúng nơi quản lý policy/options; đừng dựa vào thay đổi object con bị ghi lại.

Bắt đầu với một resource ít tác động, quan sát giá trị và ownership trước/sau. Khi có lỗi, phân loại đúng lỗi field ownership, schema, quyền hoặc vòng điều khiển khác trước khi thử thêm tùy chọn.

Thành công không chỉ là sync báo Succeeded. Cần xác nhận các field ngoài trách nhiệm Argo CD vẫn đúng, các controller không tranh ghi liên tục và ứng dụng vẫn hoạt động theo yêu cầu.

## 12. Bài thực hành: hai manager và một lần Argo CD nhận field

### Chuẩn bị phạm vi lab

Dùng namespace `ssa-lab` đã tạo và Kubernetes context `lab-cluster`. Application `ssa-lab` đã tồn tại, trỏ tới thư mục Git `labs/ssa-ownership`, destination đúng namespace trên, dùng đồng bộ thủ công và chưa quản lý resource trùng tên của bài.

Không sử dụng object của Application khác. Trước khi tạo, xác nhận ConfigMap `ownership-demo` chưa tồn tại hoặc là object riêng của lượt lab đã được kiểm soát. Nếu có object không rõ chủ sở hữu, chọn tên lab mới thay vì ghi đè.

Các thao tác apply/sync dưới đây sẽ ghi vào cluster khi bạn chạy. Bài chỉ dùng chuỗi dữ liệu minh họa và không tạo workload hoặc tài nguyên lưu trữ.

### Bước 1: tạo resource với manager thứ nhất

Tạo file cục bộ `owner.yaml`, không đặt trong thư mục nguồn Argo CD:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  namespace: ssa-lab
data:
  shared: owner-a
  owner-note: retained-by-owner
```

Apply bằng manager riêng:

```sh
kubectl --context lab-cluster apply --server-side --field-manager=lab-owner -f owner.yaml
kubectl --context lab-cluster -n ssa-lab get configmap ownership-demo -o yaml --show-managed-fields
```

Ghi lại UID, giá trị data và entry `lab-owner`. Xác nhận các field liên quan được ghi nhận trước khi thử manager khác.

### Bước 2: thăm dò một xung đột bằng dry run không force

Tạo file cục bộ `candidate.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  namespace: ssa-lab
data:
  shared: candidate-b
```

Thử apply phía server nhưng không lưu:

```sh
kubectl --context lab-cluster apply --server-side --dry-run=server --field-manager=lab-candidate -f candidate.yaml
```

Kỳ vọng API server báo conflict liên quan tới `data.shared` do manager khác đã quản lý. Đọc thông báo thật và kiểm tra live vẫn `owner-a`. Nếu request không báo conflict, xem lại metadata/field hiện tại; không tiếp tục trên giả định manager thứ nhất vẫn sở hữu field.

Không thêm `--force-conflicts` ở bước thăm dò này. Nó cố ý cho thấy một client SSA thông thường có thể phát hiện tranh quyền. Các cờ server-side, field-manager, force-conflicts và dry-run được mô tả trong [tham chiếu `kubectl apply`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/).

### Bước 3: thử một field không chồng lấn

Tạo file cục bộ `candidate-extra.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  namespace: ssa-lab
data:
  candidate-note: independent-field
```

Apply bằng manager thứ hai:

```sh
kubectl --context lab-cluster apply --server-side --field-manager=lab-candidate -f candidate-extra.yaml
kubectl --context lab-cluster -n ssa-lab get configmap ownership-demo -o yaml --show-managed-fields
```

Kỳ vọng `shared` và `owner-note` giữ giá trị cũ, còn `candidate-note` được thêm. Kiểm tra các entry để thấy hai workflow có thể quản lý những key data khác nhau trên cùng ConfigMap trong schema này.

Không áp dụng kết luận đó cho mọi map/list ở custom resource; giới hạn schema đã được nêu ở phần trước.

### Bước 4: chuẩn bị phần Argo CD sẽ quản lý

Trong thư mục Git `labs/ssa-ownership`, tạo duy nhất manifest lab liên quan:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  namespace: ssa-lab
data:
  shared: git-c
  git-note: managed-by-git
```

Commit/push và ghi lại revision. Manifest cố ý khẳng định `shared`, đồng thời không đưa `owner-note` hoặc `candidate-note` vào ý định Argo CD.

Trong Application lab, cấu hình:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
      - ClientSideApplyMigration=false
```

Giữ automated sync tắt trong lượt thử. Migration được tắt để bài này cô lập SSA với một resource vốn được tạo bằng SSA ở bước 1; đây không phải thí nghiệm migration client-side apply.

Đảm bảo không có `Replace=true`, `Force=true` hoặc annotation resource làm thay đổi luồng dự kiến. Đọc lại Application YAML, target manifests và diff trước khi thực hiện operation.

### Bước 5: nhận field có chủ đích trong phạm vi lab

Sau khi đã kiểm tra source, destination và việc bàn giao `shared` là chủ đích, sync Application:

```sh
argocd app get ssa-lab --argocd-context lab-argocd --refresh
argocd app manifests ssa-lab --argocd-context lab-argocd
argocd app diff ssa-lab --argocd-context lab-argocd
argocd app sync ssa-lab --argocd-context lab-argocd
argocd app get ssa-lab --argocd-context lab-argocd --show-operation
```

`lab-argocd` là context Argo CD minh họa cần thay bằng giá trị thật. Không thêm force hay replace vào lệnh để giúp bước này; cần quan sát đúng hành vi SSA của Argo CD đã cấu hình.

### Bước 6: kiểm tra giá trị và ownership sau sync

```sh
kubectl --context lab-cluster -n ssa-lab get configmap ownership-demo -o yaml --show-managed-fields
```

Đối chiếu:

| Phần kiểm tra | Kỳ vọng của lượt lab |
|---|---|
| `data.shared` | Thành `git-c` theo ý định Argo CD |
| `data.git-note` | Có giá trị từ Git |
| `data.owner-note` | Còn giá trị của manager thứ nhất |
| `data.candidate-note` | Còn giá trị của manager thứ hai |
| Ownership của shared | Được ghi nhận theo manager SSA của Argo CD sau lần nhận field |
| UID ConfigMap | Giữ nguyên nếu chỉ thực hiện SSA lên object hiện có |

Manager SSA chính của Argo CD thường được ghi là `argocd-controller` theo phiên bản/cấu hình đã xác minh. Đọc đầu ra thật thay vì chỉ tìm một chuỗi rồi kết luận toàn bộ object thuộc manager đó.

Điểm học được là: dry run không force ở bước 2 có thể báo conflict, trong khi Argo CD SSA ở bước 5 vẫn có thể đồng bộ thành công và nhận field. Hai kết quả không mâu thuẫn vì cách xử lý conflict khác nhau.

### Bước 7: chứng minh tranh quyền chưa tự biến mất

Dùng lại `candidate.yaml` để thử dry run không force trên `shared` sau khi Argo CD đã nhận quyền:

```sh
kubectl --context lab-cluster apply --server-side --dry-run=server --field-manager=lab-candidate -f candidate.yaml
```

Kỳ vọng tiếp tục thấy tranh quyền với manager hiện tại. Không biến bước này thành một vòng client liên tục force ngược lại Argo CD.

Kết thúc bằng biên bản manager/field trước và sau, revision Argo CD đã dùng và UID. Bài không yêu cầu xóa namespace hoặc sửa managedFields trực tiếp.

## 13. Thử migration client-side trong một lượt riêng

Nếu cần kiểm chứng migration, dùng một ConfigMap tên khác dành riêng cho lượt đó. Tạo bằng client-side apply với một field manager đã xác định, đọc annotation last-applied và managedFields rồi ghi lại trạng thái nền.

Sau đó cấu hình Argo CD SSA cùng migration theo tài liệu đúng phiên bản. Nếu dùng custom migration manager, bảo đảm tên khớp với workflow cũ và workflow đó đã ngừng quản lý các field được bàn giao.

Quan sát ba nhóm bằng chứng: giá trị data, entry manager cũ/mới và UID resource. Kiểm tra lại những field không có trong nguồn Argo CD để phát hiện việc nhận hoặc loại bỏ ngoài dự kiến.

Không dùng kết quả của lab hai SSA manager ở phần trước để kết luận đã thử được client-side migration. `operation: Apply` của manager SSA và `operation: Update` được cơ chế migration nhắm tới là hai trường hợp cần phân biệt.

Không xóa annotation last-applied, xóa toàn bộ managedFields hoặc đổi tên manager tùy tiện để làm một lỗi khó hiểu biến mất. Các thao tác đó có thể làm mất dấu vết cần thiết và thay đổi cách các client cũ xử lý object.

## 14. Chẩn đoán và đánh giá kết quả chuyển đổi

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Kubectl dry run báo conflict | Field cụ thể, manager sở hữu, ý định bàn giao và việc có dùng force hay không |
| Argo CD sync không báo conflict nhưng giá trị đổi | Hành vi force-conflicts của SSA, tập manifest thật và migration |
| Bật SSA nhưng object bị tạo lại | Replace/Force, strategy, immutable field và operation details |
| Sync xong field đổi qua lại | Controller khác còn ghi cùng field hoặc có nguồn quản lý chồng lấn |
| Field bị mất sau khi bỏ khỏi Git | Lịch sử ownership, default/schema và ý định của cùng manager |
| Manager cũ vẫn còn | Nó có còn sở hữu field khác, operation loại nào, migration đã áp dụng đúng trường hợp chưa? |
| Ignore làm trạng thái đẹp hơn nhưng vẫn tranh ghi | Ignore chỉ điều chỉnh quan sát/sync theo cơ chế; cần thiết kế trách nhiệm thực tế |

Một chuyển đổi đạt yêu cầu cần giữ đúng giá trị cần thiết, bảo toàn resource theo vòng đời dự kiến và tạo được ranh giới quản lý ổn định. Không cần xóa mọi manager khác khỏi object; nhiều manager là bình thường khi trách nhiệm được phân chia rõ.

Sau thay đổi, quan sát đủ để các controller liên quan có cơ hội đối soát. Kiểm tra health và chức năng ứng dụng, không chỉ một lần apply thành công.

Nếu cần quay lại cách apply cũ, đánh giá riêng cấu hình, annotation và ownership hiện tại. Đổi `ServerSideApply=false` không phải khôi phục một ảnh chụp toàn bộ trạng thái trước migration.

## 15. Câu hỏi tự kiểm tra

1. `managedFields.manager` khác gì danh tính tài khoản được Kubernetes xác thực?
2. Vì sao một object có nhiều manager không tự chứng minh đang có xung đột?
3. Tại sao dry run SSA không force có thể thất bại nhưng Argo CD SSA vẫn thành công?
4. `Force=true` có phải cách gọi khác của `--force-conflicts` không?
5. Custom migration manager trên Application có phải tên manager SSA chính mới không?
6. Khi bỏ một field đã từng được mình quản lý khỏi manifest, điều gì cần kiểm tra trước khi dự đoán kết quả live?
7. Vì sao cần đọc CRD schema trước khi chia quyền trên một list?
8. `ignoreDifferences` và `RespectIgnoreDifferences` có thay thế được một kế hoạch bàn giao HPA/operator không?

Kiểm soát xung đột khi chuyển SSA bắt đầu từ việc quyết định ai chịu trách nhiệm cho từng field. ManagedFields, manifest đã render, strategy apply và bằng chứng trước/sau giúp kiểm chứng quyết định đó thay vì chỉ dựa vào một kết quả sync thành công.