# Cấu hình prune và kiểm soát tài nguyên bị xóa khỏi nguồn

## 1. Prune hoàn tất vòng đời tài nguyên trong GitOps

GitOps không chỉ tạo và cập nhật resource. Khi một resource không còn thuộc trạng thái mong muốn, cần quyết định có xóa bản đang chạy hay giữ lại để xử lý riêng. Trong Argo CD, prune là cơ chế xử lý những resource do Application quản lý nhưng không còn trong tập manifest đích.

Ví dụ, Application đã triển khai hai ConfigMap `app-settings` và `old-settings`. Sau đó Git bỏ `old-settings`. Nếu không prune, ConfigMap cũ có thể vẫn tồn tại trong cluster. Nếu automated sync cho phép prune và các điều kiện khác đáp ứng, Argo CD có thể tự gửi yêu cầu xóa ConfigMap đó khi đối soát thay đổi nguồn.

Quyết định bật prune vì thế là quyết định về vòng đời tài nguyên. Cần biết resource nào dự kiến bị xóa, ai đang sử dụng nó, dữ liệu nào gắn với nó và cơ chế nào bảo vệ những trường hợp cần xem xét riêng.

Sau bài này, bạn cần cấu hình được automated prune, giải thích `allowEmpty`, sử dụng cơ chế kiểm soát theo resource và xác minh việc xóa bằng bằng chứng thực tế.

## 2. “Bị xóa khỏi nguồn” nghĩa là không còn trong đầu ra mong muốn

Argo CD so sánh live resource với manifest đã tạo từ cấu hình nguồn. Một resource có thể biến mất khỏi tập đích mà không có thao tác xóa file YAML trực tiếp.

| Thay đổi nguồn | Tác động có thể có lên tập đích |
|---|---|
| Xóa một file manifest | Object trong file không còn được tạo |
| Helm values tắt một component | Template không còn sinh resource của component đó |
| Kustomize bỏ một resource khỏi danh sách | Resource không còn trong đầu ra overlay |
| Đổi tên resource hoặc namespace | Danh tính cũ biến mất, danh tính mới xuất hiện |
| Đổi chart version hoặc tham số render | Tập resource có thể thay đổi theo logic chart |
| Đổi path, include/exclude hoặc source | Tập manifest được chọn có thể thu hẹp hoặc thay đổi |

Vì vậy, review Git diff chỉ ở tên file chưa đủ. Cần so sánh tập manifest đã render trước và sau, theo đúng revision và tham số của Application.

Với Application nhiều source, nhìn vào tập đích tổng hợp. Xóa một manifest ở một source không luôn đồng nghĩa resource đó biến mất nếu nguồn khác vẫn tạo cùng danh tính. Ngược lại, đổi thứ tự hoặc cấu hình nguồn có thể thay đổi object cuối cùng mà Application sử dụng.

Danh tính cần kiểm tra gồm API group, kind, namespace và name. Một lần đổi tên nhìn giống chỉnh sửa nhỏ trong Git có thể trở thành tạo resource mới cộng với prune resource cũ. Không giả định dữ liệu hay kết nối sử dụng resource cũ được di chuyển tự động.

## 3. Phạm vi prune dựa vào quyền sở hữu được theo dõi

Prune không phải lệnh “xóa mọi object trong namespace mà không có trong Git”. Argo CD cần nhận diện resource thuộc Application qua cơ chế tracking đang cấu hình. Một object do công cụ khác tạo ở cùng namespace không tự trở thành ứng viên prune chỉ vì không có manifest trong repository của Application này.

Argo CD hỗ trợ tracking bằng annotation, label hoặc kết hợp theo cấu hình. Khi kiểm tra một resource sắp bị xóa, xem metadata thật và tracking method của hệ thống; đừng suy đoán chỉ từ một label quen thuộc. Tham khảo [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Cần tách hai quan hệ: Argo CD tracking cho biết resource được gắn với Application thế nào; Kubernetes ownerReferences cho biết quan hệ chủ sở hữu và tài nguyên phụ thuộc phục vụ các controller/garbage collection. Chúng có thể tác động tới cùng một lần xóa nhưng không phải một cơ chế.

Nhầm quyền sở hữu có thể làm phạm vi prune sai với dự định. Khi nhiều Application hoặc nhiều công cụ quản lý cùng resource, giải quyết ranh giới quản lý trước khi bật cơ chế xóa tự động. Không xóa hoặc giả mạo tracking metadata để che một xung đột mà chưa có kế hoạch bàn giao resource.

## 4. Cấu hình automated prune rõ ràng

Ví dụ phần cấu hình Application theo schema hiện hành:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: false
      allowEmpty: false
```

`enabled: true` bật automated sync; `prune: true` cho phép operation tự động xử lý resource cần prune. `selfHeal` liên quan tới phản ứng với drift từ cluster, còn `allowEmpty` liên quan tới trường hợp tập đích rỗng. Không cần bật self-heal chỉ để xóa resource bị loại khỏi nguồn ở một revision mới.

Mặc định, automated sync không tự xóa resource chỉ vì nó không còn trong Git; cần bật prune. Nếu `automated.enabled` là `false`, các field prune/selfHeal/allowEmpty không tự làm automated sync hoạt động. Xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Đây là đoạn trích, không phải Application đầy đủ. Hãy giữ các field hiện có và sửa qua nơi thực sự quản lý Application. Nếu Application được ApplicationSet sinh ra hoặc được một Application cha quản lý, cập nhật template/nguồn quản lý tương ứng rồi xác nhận cấu hình live đã nhận thay đổi.

Trên hệ thống phiên bản cũ, kiểm tra CRD và tài liệu đúng phiên bản trước khi dùng field mới. Đừng giả định một field xuất hiện trong file khai báo đã được API server và controller chấp nhận đúng ý định.

## 5. CLI và UI chỉ là các đường cập nhật chính sách

Với một Application lab độc lập được quản lý trực tiếp, CLI hỗ trợ cấu hình như:

```sh
argocd app set prune-lab --argocd-context lab-argocd --sync-policy automated --auto-prune
```

Lệnh này có thể làm thay đổi được triển khai và resource thừa bị xóa sau khi chính sách có hiệu lực. Chỉ chạy sau khi đã xem danh sách resource hiện đang chờ prune. Các cờ cấu hình nằm trong [tham chiếu `argocd app set`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/).

Trong UI, xem các lựa chọn automated sync và prune ở chi tiết/cài đặt Application. Tên và vị trí có thể khác giữa phiên bản. Sau khi thay đổi, đọc lại `spec.syncPolicy` của Application để xác nhận cấu hình thực tế.

Nếu cấu hình Application được quản lý trong Git, ưu tiên cập nhật nguồn đó. Một thay đổi qua UI/CLI có thể bị bộ quản lý phía trên ghi lại. Không đồng thời dùng nhiều nơi làm nguồn chính sách mà không rõ nơi nào có thẩm quyền.

Cũng cần phân biệt automated prune với manual sync có bật prune. Đặt `automated.prune: false` chỉ không cho phép prune theo chính sách tự động đó; nó không phải một lệnh cấm mọi thao tác xóa hoặc mọi manual operation sau này.

## 6. `allowEmpty` bảo vệ một trường hợp cụ thể

Khi automated prune được bật, Argo CD mặc định có cơ chế bảo vệ không để một đầu ra đích rỗng dẫn đến việc tự động loại bỏ toàn bộ tài nguyên của ứng dụng. `allowEmpty: true` cho phép trường hợp ứng dụng có tập đích bằng không theo cơ chế automated sync.

| Thay đổi số resource đích | Với prune bật và allowEmpty tắt |
|---|---|
| 10 xuống 9 | Không thuộc trường hợp tập đích rỗng |
| 100 xuống 1 | Vẫn không thuộc trường hợp tập đích rỗng |
| 1 xuống 0 | Thuộc trường hợp cần xem xét bảo vệ empty |
| Render thất bại | Là lỗi tạo manifest, không tương đương đầu ra rỗng hợp lệ |

`allowEmpty` không đặt ngưỡng phần trăm xóa, không bảo vệ riêng PVC và không kiểm tra ý nghĩa nghiệp vụ của resource còn lại. Giữ một ConfigMap trong khi bỏ hàng loạt workload vẫn tạo tập đích khác rỗng.

Chỉ bật `allowEmpty` khi việc một Application không còn resource là một trạng thái có chủ đích, có thể review và có quy trình vận hành tương ứng. Không bật chỉ để làm một thông báo lỗi biến mất mà chưa hiểu vì sao tập đích trở thành rỗng.

Nếu nguồn không truy cập được hoặc công cụ render báo lỗi, sửa nguyên nhân đó. Không coi lỗi repository là một yêu cầu xóa toàn bộ workload. Đồng thời, công cụ có thể trả đầu ra rỗng hợp lệ nhưng sai ý định; vì vậy review và kiểm tra đầu ra vẫn cần thiết.

## 7. Giữ resource bằng `Prune=false`

Có những resource cần tiếp tục tồn tại dù không còn trong tập manifest đích. Có thể khai báo tùy chọn theo resource:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-settings
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  purpose: retained-lab-example
```

Phải triển khai annotation này khi resource vẫn còn trong nguồn và xác nhận live object đã có nó trước khi loại manifest khỏi tập đích. Thêm annotation vào một file rồi xóa file đó trong cùng một thay đổi không bảo đảm live resource từng nhận được chính sách giữ lại.

Khi Argo CD dự kiến prune nhưng bị tùy chọn này chặn, Application có thể tiếp tục `OutOfSync`, với thông tin prune được bỏ qua. Đây là trạng thái cần được hiểu và quản lý, không mặc nhiên là lỗi đồng bộ. Cơ chế được mô tả trong [No Prune Resources](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#no-prune-resources).

`Prune=false` không phải bản sao lưu hoặc cơ chế chống xóa toàn cục. Nó không tự cấm người có quyền gọi Kubernetes delete, không điều khiển mọi hành động của controller khác và không thay thế thiết kế vòng đời của dữ liệu.

Khi giữ resource lâu dài, ghi rõ ai tiếp tục quản lý, trạng thái mong muốn nằm ở đâu và khi nào resource được đánh giá lại. Tránh tích lũy object không còn nguồn khai báo rõ ràng chỉ vì mọi người ngại xử lý trạng thái thừa.

## 8. Yêu cầu xác nhận với `Prune=confirm`

Một lựa chọn khác là vẫn cho phép prune nhưng yêu cầu bước xác nhận phù hợp trước khi xóa:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm
```

Cũng như chính sách giữ lại, triển khai annotation và kiểm tra live resource trước khi bỏ manifest khỏi nguồn. Khi operation chờ xác nhận, đọc rõ resource, namespace, Application và lý do trước khi thực hiện bước phê duyệt của hệ thống.

Tài liệu cho phép xác nhận qua UI/CLI hoặc annotation `argocd.argoproj.io/deletion-approved` trên Application với timestamp theo định dạng yêu cầu. Vì dấu xác nhận nằm ở Application, không mặc định đó là một cơ chế phê duyệt độc lập cho từng object trong một operation nhiều resource. Hãy review toàn bộ tập đang chờ. Xem [Resource Pruning With Confirmation](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#resource-pruning-with-confirmation).

Không lưu một dấu xác nhận cũ như thể nó là sự chấp thuận vĩnh viễn cho mọi lần xóa tương lai. Thực hiện theo lifecycle xác nhận và yêu cầu thời điểm của phiên bản đang dùng.

`Prune=confirm` phù hợp với tài nguyên có tác động cao nhưng vẫn cần được gỡ theo quy trình. `Prune=false` phù hợp khi operation hiện tại không được phép prune tài nguyên đó. Hai lựa chọn cần gắn với trách nhiệm và vòng đời, không chỉ dùng để thay đổi nhãn trạng thái.

## 9. Những cơ chế trông giống bảo vệ xóa nhưng khác mục đích

| Cấu hình | Mục đích chính | Điều không nên suy ra |
|---|---|---|
| `automated.prune: false` | Không cho phép prune theo automated policy đó | Không cấm mọi manual delete/sync |
| `Prune=false` | Bỏ qua prune theo tùy chọn áp dụng | Không là chính sách giữ dữ liệu cho mọi đường xóa |
| `Prune=confirm` | Chờ xác nhận prune | Không tự kiểm tra việc xóa đúng nghiệp vụ |
| `Delete=false` | Giữ resource trong luồng xóa Application tương ứng | Không thay thế `Prune=false` khi resource bị bỏ khỏi nguồn |
| `IgnoreExtraneous` | Loại resource thừa khỏi đánh giá sync status tổng hợp | Không tự ngăn prune |
| `ignoreDifferences` | Điều chỉnh so sánh field | Không phải chính sách giữ resource |

`Delete=false` và `Delete=confirm` liên quan tới xử lý resource khi xóa Application, được mô tả riêng trong [No Resource Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#no-resource-deletion). Không dùng tên “delete” và “prune” thay thế nhau trong biên bản chính sách.

`IgnoreExtraneous` chỉ ảnh hưởng sync status; health vẫn có thể bị tác động. Nếu muốn giữ resource, cần cơ chế vòng đời phù hợp bên cạnh việc điều chỉnh quan sát. Xem [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

Đặc biệt, không thêm ignore chỉ để làm màn hình xanh rồi bỏ qua tài nguyên không còn nguồn quản lý. Một resource vẫn tồn tại và vẫn có thể phục vụ traffic, giữ credential hoặc chiếm tài nguyên dù không còn làm Application báo lệch.

## 10. Phân biệt prune với xóa Application

Trong bài này, Application vẫn tồn tại và đối soát tập đích mới. Xóa Application là một luồng vòng đời khác. Argo CD hỗ trợ xóa có cascade hoặc không cascade; finalizer của Application có thể khiến các resource do nó quản lý được dọn theo cơ chế tương ứng.

Vì vậy, tắt automated prune không bảo đảm resource sẽ còn khi ai đó xóa Application có cascade. Cũng không được suy luận rằng gỡ một Application khỏi nguồn của Application cha chỉ là gỡ một file cấu hình vô hại. Cần xem finalizer và luồng quản lý Application con.

Tài liệu [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/) mô tả các lựa chọn này. Không thực hành xóa Application, Namespace hoặc tài nguyên lưu trữ dùng chung chỉ để kiểm tra prune.

Khi cần kết thúc một dịch vụ thật, quyết định vòng đời nên bao gồm ngừng traffic, lưu/di chuyển dữ liệu, xử lý tác vụ còn chạy và quyền sở hữu tài nguyên bên ngoài. Việc manifest không còn xuất hiện là một phần của quy trình, không phải toàn bộ quy trình.

## 11. Điều phối thời điểm xóa và tài nguyên phụ thuộc

Có thể yêu cầu prune như một wave cuối sau các bước áp dụng và điều kiện health tương ứng bằng tùy chọn:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
```

Điều này giúp điều phối thứ tự, nhưng không tự chứng minh resource cũ hết người sử dụng hoặc dữ liệu đã được di chuyển. Cần xác nhận tiêu chí riêng của ứng dụng.

Argo CD còn hỗ trợ `PrunePropagationPolicy` với các giá trị như foreground, background hoặc orphan. Cơ chế đó điều khiển cách Kubernetes xử lý đối tượng phụ thuộc theo quan hệ ownerReferences, không phải cách chuyển quyền quản lý Argo CD cho một ứng dụng khác.

Trong foreground deletion, object có thể còn hiển thị trong lúc dọn tài nguyên phụ thuộc. Trong background deletion, việc dọn phụ thuộc tiếp tục theo cơ chế nền. Orphan có thể để lại tài nguyên phụ thuộc cần quản lý riêng. Xem [Kubernetes Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Không chọn orphan để mong việc xóa “an toàn hơn” mà chưa hiểu thứ sẽ còn lại. Đối với database, volume hoặc hạ tầng bên ngoài, cần đánh giá cả controller và chính sách lưu trữ, không chỉ một cờ propagation.

## 12. Bài thực hành: kiểm chứng prune bằng hai ConfigMap

### Chuẩn bị

Dùng Application lab `prune-lab` đã tồn tại, trỏ tới thư mục Git `labs/prune`, destination namespace `prune-lab` đã được tạo. Application không quản lý Namespace, PVC, CRD hoặc tài nguyên dùng chung. Không có công cụ khác liên tục tạo/xóa các ConfigMap trong bài.

Argo CD context `lab-argocd` và Kubernetes context `lab-cluster` là tên minh họa; thay bằng context thật. Bài có bước tự động xóa ConfigMap lab khi bạn bật prune và cập nhật nguồn. Chỉ thực hiện với dữ liệu minh họa ở môi trường đã chuẩn bị.

Mỗi thay đổi Application policy phải được thực hiện qua nơi quản lý Application. Nếu không quản lý Application trong Git, có thể cập nhật bằng UI/CLI phù hợp rồi đọc lại cấu hình live. Không dùng đồng thời hai nguồn chính sách mâu thuẫn.

### Bước 1: triển khai hai resource khi prune tắt

Đặt chính sách Application lab:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: false
      allowEmpty: false
```

Tạo `keep.yaml` trong thư mục nguồn:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-demo-keep
data:
  purpose: keep-present-in-target
```

Tạo `obsolete.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-demo-obsolete
data:
  purpose: removal-test-only
```

Commit/push, ghi lại revision A và chờ automated sync. Hai manifest không đặt namespace, nên kiểm tra Application đưa chúng vào destination lab.

```sh
argocd app get prune-lab --argocd-context lab-argocd --refresh
argocd app get prune-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n prune-lab get configmap prune-demo-keep prune-demo-obsolete -o yaml
```

Chỉ tiếp tục khi cả hai live resource tồn tại và operation/trạng thái nguồn khớp với mục tiêu của bước nền.

### Bước 2: bỏ một resource khỏi Git khi prune vẫn tắt

Xóa file `obsolete.yaml` khỏi thư mục nguồn, giữ `keep.yaml`. Commit/push thành revision B. Refresh và xem diff:

```sh
argocd app get prune-lab --argocd-context lab-argocd --refresh
argocd app manifests prune-lab --argocd-context lab-argocd
argocd app diff prune-lab --argocd-context lab-argocd
kubectl --context lab-cluster -n prune-lab get configmap prune-demo-keep prune-demo-obsolete
```

Kỳ vọng tập manifest đích chỉ còn `prune-demo-keep`, còn live `prune-demo-obsolete` vẫn tồn tại vì automated prune chưa được cho phép. Application có thể báo resource cần prune hoặc chưa đồng bộ. Không bấm manual Sync với prune trong bước này, vì điều đó sẽ làm thay đổi cơ chế đang quan sát.

Nếu ConfigMap cũ đã biến mất, kiểm tra operation, chính sách live và tác nhân khác trước khi kết luận. Mục tiêu là giải thích kết quả từ bằng chứng, không ép nó khớp một ảnh chụp mẫu.

### Bước 3: khôi phục trạng thái nền rồi bật prune

Khôi phục file `obsolete.yaml` với cùng tên và dữ liệu, commit/push thành revision C. Chờ Application trở lại tập đích hai ConfigMap và kiểm tra cả hai live object.

Sau đó cập nhật Application policy thành:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: false
      allowEmpty: false
```

Trước khi policy có hiệu lực, xác nhận không có resource khác đang chờ prune. Sau thay đổi, đọc Application YAML để xác nhận cấu hình thật:

```sh
argocd app get prune-lab --argocd-context lab-argocd -o yaml
```

Việc khôi phục trạng thái nền trước khi bật prune giúp tách hai biến: thay đổi chính sách và thay đổi tập resource. Nó cũng giúp tránh diễn giải nhầm một operation đang xử lý phần dư từ bước trước.

### Bước 4: loại ConfigMap lần nữa và quan sát xóa tự động

Xóa lại `obsolete.yaml`, giữ `keep.yaml`, commit/push thành revision D. Không chạy `kubectl delete` và không phát manual sync để thay cho automation.

Quan sát sau khi Argo CD nhận revision mới:

```sh
argocd app get prune-lab --argocd-context lab-argocd --refresh
argocd app get prune-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n prune-lab get configmap prune-demo-keep
kubectl --context lab-cluster -n prune-lab get configmap prune-demo-obsolete
```

Kỳ vọng resource giữ lại vẫn tồn tại; resource obsolete không còn sau khi prune hoàn tất và lệnh get riêng trả `NotFound`. Đọc operation để xác nhận resource nào đã bị prune và revision thực tế được sử dụng. Một lỗi kết nối hoặc forbidden không phải bằng chứng resource đã biến mất.

Tập đích vẫn chứa `prune-demo-keep`, nên bước này không cần bật `allowEmpty`.

### Bước 5: ghi lại khác biệt giữa hai chính sách

| Thời điểm | Tập đích | Prune tự động | Kết quả cần quan sát |
|---|---|---|---|
| A | Hai ConfigMap | Tắt | Hai live object được triển khai |
| B | Chỉ keep | Tắt | Obsolete còn tồn tại |
| C và sau đổi policy | Hai ConfigMap | Bật sau khi nền đã khớp | Hai live object vẫn được giữ vì đều còn trong target |
| D | Chỉ keep | Bật | Obsolete bị prune theo operation tự động |

Ghi revision, thời gian và kết quả đọc live object. Bài không yêu cầu đưa tập đích về rỗng, xóa Application hoặc xóa namespace.

## 13. Mở rộng lab: giữ một ConfigMap có chủ đích

Nếu muốn thử `Prune=false`, thực hiện một chuỗi riêng trên ConfigMap lab vừa có thể tái tạo:

1. Đưa manifest `prune-demo-obsolete` trở lại Git cùng annotation `Prune=false`.
2. Chờ triển khai và đọc live object để xác nhận annotation đã có hiệu lực.
3. Loại manifest đó khỏi nguồn nhưng giữ ConfigMap keep.
4. Quan sát resource vẫn tồn tại và thông tin prune được bỏ qua.
5. Ghi rõ đây là resource được giữ theo chính sách, cùng nơi chịu trách nhiệm quản lý tiếp.

Không đặt `IgnoreExtraneous` trong lần thử đầu. Giữ nguyên tín hiệu `OutOfSync` giúp nhìn rõ sự khác nhau giữa quyết định giữ resource và việc làm thay đổi cách hiển thị trạng thái.

Nếu muốn thử xác nhận, dùng một lượt khác với `Prune=confirm`, triển khai annotation trước rồi mới bỏ nguồn. Dừng ở bước chờ để kiểm tra danh sách ứng viên. Chỉ xác nhận theo luồng của hệ thống sau khi đã nhận diện đúng các ConfigMap lab và hiểu phạm vi operation.

Đừng đổi chính sách giữ resource và xóa manifest trong cùng một bước khi chưa xác minh live object. Khi target đã thiếu resource, Argo CD không còn manifest đó để áp dụng annotation mới theo cách thông thường.

## 14. Khi prune không kết thúc như dự kiến

| Hiện tượng | Kiểm tra đầu tiên |
|---|---|
| Resource còn nhưng không có operation xóa | Automated sync có bật không, revision mới đã được nhận chưa, policy/window có chặn không? |
| Prune bị bỏ qua | Annotation/tùy chọn `Prune=false` hoặc cơ chế tracking có phù hợp không? |
| Operation chờ xác nhận | Có `Prune=confirm`, xác nhận đã đúng thời điểm/phạm vi chưa? |
| Tập đích rỗng bị chặn | Việc rỗng có chủ đích hay do nguồn/render sai ý định? |
| Forbidden khi xóa | Quyền Kubernetes cho destination và loại resource |
| Resource có deletionTimestamp nhưng chưa mất | Finalizer, ownerReferences và controller xử lý dọn phụ thuộc |
| Resource mất rồi xuất hiện lại | Controller khác, Application khác hoặc nguồn vẫn còn tạo resource đó |

Kubernetes có thể chấp nhận yêu cầu xóa rồi giữ object trong trạng thái đang xóa để chờ finalizer. `deletionTimestamp` không phải bằng chứng rằng mọi tác vụ dọn dẹp đã hoàn tất. Xem [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Đọc object và controller liên quan trước khi can thiệp. Gỡ finalizer chỉ để làm operation hết chờ có thể bỏ qua việc dọn tài nguyên hoặc bảo vệ dữ liệu mà finalizer đang thực hiện.

Nếu phát hiện ứng viên xóa ngoài ý định, hạn chế operation tiếp theo theo quy trình vận hành và xác minh operation hiện tại. Tắt policy không đủ để kết luận một yêu cầu delete đã gửi sẽ được hủy. Nếu object đã vào quá trình xóa, phải đánh giá trạng thái thực tế và kế hoạch khôi phục riêng.

Khôi phục manifest có thể tạo lại object sau đó, nhưng không tự khôi phục dữ liệu đã bị xóa hoặc tác động tới hệ thống bên ngoài. Với tài nguyên có dữ liệu, kế hoạch sao lưu/khôi phục phải tồn tại độc lập với khả năng lưu lại YAML.

## 15. Câu hỏi tự kiểm tra

1. Vì sao xóa file trong Git chưa đủ để kết luận resource sẽ bị xóa khỏi cluster?
2. Nếu Helm values làm một Service biến mất khỏi đầu ra, Service đó có thể trở thành ứng viên prune không?
3. `allowEmpty: false` có ngăn việc tập đích giảm từ 100 resource xuống 1 không?
4. Vì sao cần triển khai `Prune=false` lên live resource trước khi loại manifest khỏi nguồn?
5. `IgnoreExtraneous`, `Delete=false` và `Prune=false` giải quyết ba vấn đề nào khác nhau?
6. Tắt automated prune có bảo đảm resource còn khi Application bị xóa có cascade không?
7. Nếu object đã có deletionTimestamp, tại sao không nên giả định tắt policy là đã hủy việc xóa?
8. Những bằng chứng nào cho biết một prune operation đã xử lý đúng resource và revision dự kiến?

Một cấu hình prune tốt cần đi cùng ranh giới quản lý rõ, review tập manifest đã render, chính sách cho resource cần giữ/xác nhận và kiểm chứng live state. Mục tiêu là để tài nguyên được tạo, cập nhật và kết thúc vòng đời theo ý định có thể giải thích được.