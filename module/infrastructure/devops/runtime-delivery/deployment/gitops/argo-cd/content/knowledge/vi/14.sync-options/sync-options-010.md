# Đặt sync option theo Application hoặc theo từng tài nguyên

Một sync option có thể thay đổi cách Argo CD áp dụng, xác thực, tạo namespace hoặc xử lý việc xóa resource. Đặt option ở đâu quyết định phạm vi tác động: một cấu hình trên Application có thể trở thành hành vi chung của nhiều resource, còn annotation trên một resource chỉ có ý nghĩa khi cơ chế tương ứng đọc nó cho object ấy.

Chọn đúng vị trí giúp ý định dễ kiểm tra và tránh biến một ngoại lệ nhỏ thành thay đổi cho toàn Application. Bài này hướng dẫn hai dạng cấu hình, cách xác định option hiệu lực và một bài lab chứng minh phạm vi bằng ConfigMap.

## 1. Bắt đầu từ yêu cầu thay vì tên option

Trước khi sửa YAML, viết rõ hành vi cần thay đổi:

| Yêu cầu | Phạm vi dự kiến |
| --- | --- |
| Tạo namespace đích khi triển khai | Application và destination của nó |
| Giữ một ConfigMap khi bỏ khỏi nguồn | Resource cụ thể |
| Dùng server-side apply cho phần lớn resource | Application, kèm ngoại lệ nếu được hỗ trợ |
| Bỏ schema check cho một CR đã xác minh | Resource cụ thể |
| Tái tạo một Job thử nghiệm | Job đó, có đánh giá vòng đời riêng |
| Không áp dụng resource không có diff | Cách lập kế hoạch operation |
| Chờ prune tới giai đoạn sau | Chính sách thứ tự đồng bộ |

Không đặt option rộng chỉ vì lỗi xuất hiện khi sync Application. Thông báo tổng hợp có thể đến từ duy nhất một resource.

Ví dụ, một custom resource cần `Validate=false` không phải lý do tắt validation cho mọi Deployment và Service đi cùng. Một Job cần chạy lại không phải lý do force toàn bộ resource của Application.

Ngược lại, một yêu cầu thuộc cấp Application như tạo namespace đích cần được đặt ở nơi điều khiển Application; thêm chuỗi vào annotation Pod không tự mở rộng phạm vi của option.

## 2. Hai vị trí cấu hình chính

Cấp Application dùng danh sách chuỗi:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - "CreateNamespace=true"
      - "PruneLast=true"
~~~

Cấp resource dùng annotation chứa chuỗi option:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
~~~

Nếu resource có nhiều option, dùng một key với các mục phân cách bằng dấu phẩy:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,PruneLast=true
~~~

Đó là hai cấu trúc dữ liệu khác nhau:

| Vị trí | Kiểu giá trị |
| --- | --- |
| `Application.spec.syncPolicy.syncOptions` | Danh sách chuỗi |
| `metadata.annotations["argocd.argoproj.io/sync-options"]` | Một chuỗi |

Tài liệu Argo CD mô tả cả hai vị trí và cách ghép nhiều option trong annotation. Không phải mọi option đều hỗ trợ cả hai vị trí. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

Giữ đúng tên và chữ hoa/thường, chẳng hạn `ServerSideApply=true`. Không biến thành `serverSideApply: true` bên trong syncOptions rồi kỳ vọng controller hiểu cùng một cấu hình.

## 3. Cấp Application là phạm vi chung, không phải mọi hành vi của cluster

Ví dụ đầy đủ minh họa:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scope-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/argocd-labs.git
    targetRevision: lab-scope
    path: apps/scope-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: scope-lab
  syncPolicy:
    syncOptions:
      - "CreateNamespace=true"
~~~

Repository trên là địa chỉ mẫu, phải thay bằng nguồn thật. `CreateNamespace=true` hướng tới namespace trong `spec.destination.namespace` nếu cần tạo; nó không tạo tùy ý mọi namespace xuất hiện trong manifest.

Một option trên Application không tự cấp thêm quyền cho controller. Project, quyền cluster và admission vẫn giới hạn thao tác.

Phạm vi Application cũng không phải một namespace tuyệt đối. Application có thể quản lý resource cấp cluster hoặc manifest có namespace cụ thể khác, tùy định nghĩa và ràng buộc. Vì vậy, khi bật một phương thức áp dụng rộng, đọc toàn bộ danh sách resource thay vì chỉ tên namespace đích.

Không suy ra rằng mọi resource thuộc namespace scope-lab đều bị option của Application này điều khiển. Quan hệ quản lý và kế hoạch sync của Application mới là phạm vi cần đối chiếu.

## 4. Annotation phải đặt trên đúng object

Giả sử muốn bảo vệ một ConfigMap khỏi prune:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-settings
  namespace: scope-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  mode: lab
~~~

Annotation nằm trên ConfigMap. Đặt nó trong Pod template của một Deployment sẽ không làm ConfigMap được bảo vệ.

Một lỗi khác là đặt annotation ở metadata của Application rồi kỳ vọng nó được truyền xuống workload:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scope-lab
  namespace: argocd
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
spec:
  # Cấu hình Application...
~~~

Đoạn trên không tương đương `spec.syncPolicy.syncOptions` cho workload mà scope-lab quản lý. Nếu chính Application là resource của một Application cha, annotation có thể có ý nghĩa khi cha xử lý việc prune resource Application đó. Đây là một quan hệ khác.

Cần đọc object theo hai vai trò:

| Object Application | Cơ chế liên quan |
| --- | --- |
| Là controller input quản lý workload | Policy trong spec của chính nó |
| Là một resource được Application cha triển khai | Annotation mà cha đọc trên resource Application |

Không có cơ chế mặc định tự sao chép mọi annotation của Application xuống từng Deployment, Service hoặc ConfigMap của nó.

## 5. Một số option thường đặt ở đâu

Bảng dưới là hướng dẫn đọc các trường hợp phổ biến, không thay thế tham chiếu của phiên bản đang chạy:

| Option | Vị trí cần xem xét | Lý do chọn phạm vi |
| --- | --- | --- |
| `CreateNamespace=true` | syncOptions của Application | Gắn với destination namespace |
| `RespectIgnoreDifferences=true` | syncOptions của Application | Liên quan cấu hình ignore và bước sync |
| `FailOnSharedResource=true` | syncOptions của Application | Kiểm soát operation khi gặp resource dùng chung |
| `Validate=false` | Annotation của resource có ngoại lệ | Hạn chế phạm vi bỏ kiểm tra |
| `SkipDryRunOnMissingResource=true` | Annotation hoặc cấp Application theo tài liệu | Phụ thuộc loại resource chưa được discovery |
| `Prune=false` | Resource cần giữ; có default cấp Application ở bản hỗ trợ | Mô tả ngoại lệ xóa |
| `ServerSideApply=true` | Cấp Application hoặc từng resource được hỗ trợ | Chọn phương thức áp dụng |
| `Replace=true` | Thường thu hẹp vào resource đã đánh giá | Có tác động tới cách cập nhật/vòng đời |

Một option được tài liệu hỗ trợ ở cấp resource không có nghĩa mọi option khác cùng nhận được bằng cách đặt vào cùng chuỗi.

Ví dụ, đặt `CreateNamespace=true` trên một ConfigMap không phải cách yêu cầu Argo CD tạo namespace cho nó. Nếu namespace cần được tạo, cấu hình Application tương ứng hoặc quản lý Namespace bằng manifest phù hợp với thiết kế.

Khi phiên bản không hỗ trợ một dạng cấu hình cấp rộng mới, không dùng việc API vẫn lưu chuỗi làm bằng chứng controller thực thi chuỗi đó.

## 6. Không có quy tắc ưu tiên chung cho mọi option

Câu “resource annotation luôn thắng cấu hình Application” quá rộng. Mỗi option có logic kết hợp riêng.

Các trường hợp đáng phân biệt:

| Trường hợp | Cách đọc |
| --- | --- |
| ServerSideApply=true cấp Application và ServerSideApply=false trên resource | Tài liệu hỗ trợ ngoại lệ tắt SSA cho resource đó |
| Prune default cấp Application và Prune trên resource | Bản hỗ trợ default có quy tắc resource cụ thể ghi đè default |
| Validate=false cấp Application và Validate=true trên resource | Không tự suy ra resource khôi phục được kiểm tra đã tắt ở cấp chung |
| Replace/Force ở nhiều nơi | Phụ thuộc phương thức, tổ hợp option, phiên bản và có thể cả live annotation |
| Replace=true cùng ServerSideApply=true | Replace được ưu tiên theo cơ chế tài liệu mô tả |

Với SSA, nhánh xử lý hiện tại kiểm tra annotation tắt ở target trước khi xét giá trị bật chung hoặc bật cục bộ. [Cách chọn server-side apply](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

Với validation, controller đưa lựa chọn chung vào sync context, sau đó annotation tắt trên resource có thể làm giảm phạm vi kiểm tra tiếp. Một chuỗi Validate=true không tự đảo logic đó. [Cấu hình sync context](https://github.com/argoproj/argo-cd/blob/master/controller/sync.go)

Cách làm rõ nhất là tránh các khai báo trái nhau không cần thiết. Nếu chỉ một resource cần ngoại lệ, bỏ option rộng rồi khai báo ngoại lệ đúng chỗ.

## 7. Ví dụ default SSA và ngoại lệ cục bộ

Application:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - "ServerSideApply=true"
~~~

Một ConfigMap cần giữ phương thức khác theo thiết kế đã kiểm chứng:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: legacy-settings
  namespace: scope-lab
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=false
data:
  mode: legacy
~~~

Trong cấu hình được hỗ trợ, resource này có ngoại lệ SSA=false, còn các resource khác vẫn theo lựa chọn chung khi được đưa vào xử lý.

Đây là ví dụ về phạm vi, không phải đề nghị tắt SSA cho mọi ConfigMap. Chọn phương thức phải dựa vào ownership, migration và đặc điểm API của môi trường.

Kiểm tra cả Replace: nếu cùng object có Replace=true hiệu lực, việc thảo luận SSA true/false chưa đủ mô tả nhánh áp dụng. Cũng không xem managedFields có một manager nào đó là bằng chứng duy nhất của operation vừa chạy; trạng thái có thể có lịch sử từ những lần trước.

Bằng chứng nên gồm policy nguồn, manifest render, option operation và thông báo/log của đường thực thi khi cần.

## 8. Phân biệt sync option với automated policy

Hai cấu hình dưới khác nhau:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - "CreateNamespace=true"
~~~

`automated` điều khiển chính sách tự khởi động sync và các lựa chọn tương ứng. `syncOptions` điều chỉnh các khía cạnh của quá trình xử lý.

Những mục không phải sync option cùng kiểu danh sách:

| Cấu hình | Vai trò |
| --- | --- |
| `automated.enabled` | Bật/tắt chính sách tự đồng bộ |
| `automated.selfHeal` | Tự sửa drift theo cơ chế self-heal |
| `automated.prune` | Prune trong automated sync |
| `retry` | Giới hạn và backoff thử lại |
| `managedNamespaceMetadata` | Metadata của namespace theo cơ chế tương ứng |
| Annotation sync-wave | Thứ tự wave của resource |
| Annotation hook | Phase/vòng đời hook |

Không thêm `SelfHeal=true` vào chuỗi sync-options để thay cho trường selfHeal của automated policy.

Tương tự, `Prune=false` trên resource và việc một operation chưa bật prune là hai điều kiện khác nhau. Resource không thể được prune chỉ vì một annotation cho phép nếu operation không thực hiện pruning; resource được bảo vệ có thể vẫn được giữ dù operation có prune.

## 9. Phân biệt cấu hình lâu dài với cờ operation

Có ba nhóm cần đọc khi đánh giá hành vi:

~~~text
Application spec hiện hành
          +
Annotation resource trong manifest/live tương ứng
          +
Lựa chọn của operation
          |
          v
Hành vi hiệu lực cho resource được xử lý
~~~

Một cờ CLI có thể chỉ ảnh hưởng lần sync đang gửi. Một lệnh app set thay đổi Application spec. Hai loại lệnh cần được ghi khác nhau trong kế hoạch.

Ví dụ thay đổi spec bằng CLI:

~~~shell
argocd app set scope-lab --app-namespace argocd --sync-option CreateNamespace=true
~~~

Gỡ mục cụ thể:

~~~shell
argocd app set scope-lab --app-namespace argocd --sync-option '!CreateNamespace=true'
~~~

Dấu `!` ở đây là cú pháp gỡ option trong lệnh app set, không phải giá trị đưa vào YAML syncOptions. Quote chuỗi khi dùng shell để giữ nguyên ký tự. [Tham chiếu app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/)

Đọc trợ giúp của đúng lệnh và phiên bản. Không suy ra một cờ tồn tại ở app set thì cũng là cờ cùng nghĩa ở app sync.

Khi cần cấu hình tái lập được, đưa thay đổi vào nguồn quản lý Application. Nếu Application do ApplicationSet hoặc cha quản lý, sửa trực tiếp bằng CLI có thể bị ghi đè.

## 10. Giữ cú pháp không mâu thuẫn

Cấu hình rõ ràng:

~~~yaml
syncOptions:
  - "CreateNamespace=true"
  - "ServerSideApply=true"
~~~

Cấu hình cần sửa:

~~~yaml
syncOptions:
  - "ServerSideApply=true"
  - "ServerSideApply=false"
~~~

Không dùng vị trí đầu/cuối của các chuỗi trái nhau như một quy tắc ưu tiên tự đặt. Cách code tìm option có thể không coi chúng là map có key duy nhất.

Với annotation, không lặp key YAML:

~~~yaml
# Không viết hai key cùng tên để chứa hai option
annotations:
  argocd.argoproj.io/sync-options: Prune=false
  argocd.argoproj.io/sync-options: PruneLast=true
~~~

Dùng một chuỗi kết hợp:

~~~yaml
annotations:
  argocd.argoproj.io/sync-options: Prune=false,PruneLast=true
~~~

Cũng không dùng danh sách YAML làm giá trị annotation. Kubernetes annotation là cặp key/value chuỗi; Argo CD mới diễn giải nội dung chuỗi theo cơ chế option.

Duy trì một cách biểu diễn ổn định để diff dễ đọc. Khi thu hồi, bỏ đúng mục không còn cần thiết và giữ các mục khác có chủ đích.

## 11. Đặt option tại nguồn render đúng

Manifest mà Argo CD nhận có thể được sinh từ nhiều lớp:

| Nguồn | Vị trí có thể cần sửa |
| --- | --- |
| YAML thông thường | metadata.annotations của resource |
| Helm chart | Template hoặc values được chart dùng để sinh annotation |
| Kustomize | Patch trúng group/kind/name/namespace hoặc cấu hình nguồn phù hợp |
| Nhiều nguồn | Object cuối cùng sau khi ghép nguồn |
| ApplicationSet | Template/đầu vào sinh Application spec |
| App-of-apps | Manifest hoặc values của cha sinh Application con |

Không giả định một key values tên `annotations` sẽ tự được mọi chart đưa lên đúng resource. Đọc template hoặc output render.

Với Kustomize, dùng patch có target rõ nếu chỉ một resource cần option. Đặt common annotation cho toàn bộ overlay có thể mở rộng ngoại lệ sang nhiều object không được đánh giá.

Ví dụ ý định cần đạt sau render là:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-settings
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
~~~

Cách tạo ra đoạn đó tùy công cụ; kiểm chứng cuối cùng vẫn là manifest target của Application đúng revision.

## 12. Đọc trạng thái hiệu lực trước sync

Các lệnh đọc thông dụng:

~~~shell
argocd app get scope-lab --app-namespace argocd -o yaml
argocd app manifests scope-lab --app-namespace argocd
argocd app diff scope-lab --app-namespace argocd
argocd app resources scope-lab --app-namespace argocd
~~~

Nếu điều tra một operation cụ thể:

~~~shell
argocd app get scope-lab --app-namespace argocd --show-operation -o yaml
~~~

Cần phân biệt spec hiện tại với snapshot/lựa chọn của operation đang xem. Sửa policy sau khi operation đã bắt đầu không tự chứng minh operation đó đổi mọi lựa chọn theo spec mới.

Resource bị bỏ khỏi desired chỉ còn live object để đọc một số annotation liên quan prune. Đây là lý do phải đưa annotation bảo vệ xuống trước khi bỏ manifest khỏi nguồn.

Với Replace/Force, mã một số phiên bản còn xét annotation live. Gỡ khỏi target chưa đủ để dự đoán lần kế tiếp nếu lựa chọn vẫn còn tại nơi code đọc. Đối chiếu phiên bản khi thu hồi phương thức có khả năng tái tạo.

Lưu ý quyền: đọc hoặc sửa Application qua Argo CD API và đọc/sửa workload qua kubectl dùng các luồng quyền/context khác nhau.

## 13. Thiết kế bài lab hai phạm vi

Bài lab dùng một Application riêng và ba ConfigMap:

~~~text
Application: scope-lab
Namespace chứa Application: argocd
Namespace workload: scope-lab

anchor: luôn còn trong nguồn
retained-settings: có Prune=false
temporary-settings: không có ngoại lệ prune
~~~

Application dùng `CreateNamespace=true` ở syncOptions để minh họa cấu hình cấp Application. Chỉ retained-settings có annotation để minh họa phạm vi resource.

Điều kiện:

- Repository và branch thử nghiệm riêng.
- Sync thủ công, không auto-sync/CI khác cùng thao tác.
- Project cho phép tạo namespace và ConfigMap đúng phạm vi.
- Không có Prune=false hoặc Prune=confirm cấp rộng ngoài ý định.
- Không có Force/Replace, hook hoặc resource dữ liệu.
- File định nghĩa Application nằm ngoài path mà chính nó render.

Không dùng Namespace, PVC, CRD hoặc Secret nghiệp vụ cho phép thử prune. Bài chỉ xóa ConfigMap lab không được ứng dụng nào sử dụng.

Giữ anchor trong desired để không biến bài scope thành bài empty application/allowEmpty.

## 14. Baseline nguồn của bài lab

File ConfigMap nguồn:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: anchor
  namespace: scope-lab
data:
  purpose: sync-option-scope
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-settings
  namespace: scope-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  lifecycle: retained-in-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: temporary-settings
  namespace: scope-lab
data:
  lifecycle: disposable-in-lab
~~~

Application có cấu hình:

~~~yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: scope-lab
  syncPolicy:
    syncOptions:
      - "CreateNamespace=true"
~~~

Đây là phần bổ sung vào Application đầy đủ đã trỏ đúng nguồn. Không bỏ các trường project/source hiện có khi cập nhật.

Commit/push baseline, ghi revision rồi đọc manifest và sync trong lab:

~~~shell
argocd app manifests scope-lab --app-namespace argocd
argocd app sync scope-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n scope-lab get configmaps
~~~

Lệnh sync bắt đầu thao tác thật. Kiểm tra mã thoát và kết quả operation trước khi coi baseline hoàn tất.

## 15. Xác minh annotation đã có trên live

Trước khi thử bỏ resource khỏi Git, đọc:

~~~shell
kubectl -n scope-lab get configmap retained-settings -o yaml
kubectl -n scope-lab get configmap temporary-settings -o yaml
argocd app get scope-lab --app-namespace argocd --show-operation -o yaml
~~~

Baseline cần có:

| Đối tượng | Kết quả cần kiểm tra |
| --- | --- |
| Application | CreateNamespace=true ở spec.syncPolicy.syncOptions |
| Namespace | Tồn tại theo cách tạo được phép của lab |
| Anchor | Đã tạo và sẽ còn trong desired |
| retained-settings | Live annotation Prune=false đã hiện diện |
| temporary-settings | Không có ngoại lệ bảo vệ ngoài ý định |
| Operation | Đúng revision baseline, không dry-run |

Có thể lưu UID của hai ConfigMap để phân biệt resource được giữ với một resource khác cùng tên được tạo lại sau đó.

Không chỉ nhìn manifest Git rồi xóa file ngay. Nếu annotation chưa được đồng bộ xuống live, khi resource không còn trong desired thì cơ chế prune không có annotation live như bạn dự kiến.

Bài cần chứng minh pipeline nguồn → manifest render → live annotation đã hoàn tất trước khi kiểm tra hành vi xóa.

## 16. Bỏ hai resource khỏi desired rồi xem trước

Sửa nguồn chỉ còn anchor. Loại bỏ manifest retained-settings và temporary-settings khỏi path được Application render; không xóa namespace hoặc object Application.

Commit/push revision mới rồi đọc:

~~~shell
argocd app get scope-lab --app-namespace argocd --refresh
argocd app manifests scope-lab --app-namespace argocd
argocd app diff scope-lab --app-namespace argocd
~~~

Xác nhận manifest target chỉ còn anchor. Nếu vẫn còn một trong hai ConfigMap, kiểm tra chart, kustomization, directory recursion hoặc nguồn thứ hai.

Desired không còn hai object nhưng live vẫn có chúng. Operation chưa prune có thể chưa xóa gì. Không kết luận Prune=false hiệu lực chỉ vì bạn mới bỏ file trong Git và chưa chạy một operation có pruning.

Trước bước thực thi, ghi danh tính hai ứng viên prune. Kiểm tra chúng đúng resource lab, không có người dùng ngoài bài và không có namespace/cluster khác trùng tên gây nhầm.

## 17. Prune có chủ đích và so sánh kết quả

Trong Application lab đã xác định phạm vi, chạy:

~~~shell
argocd app sync scope-lab --app-namespace argocd --prune --dry-run=false
~~~

Đọc kết quả từng resource và mã thoát. CLI có thể báo trạng thái chưa Synced hoặc vẫn cần prune do resource được giữ có chủ đích; không bật thêm Force để làm mất thông báo đó.

Kiểm tra:

~~~shell
kubectl -n scope-lab get configmap anchor -o yaml
kubectl -n scope-lab get configmap retained-settings -o yaml
kubectl -n scope-lab get configmap temporary-settings -o yaml
argocd app get scope-lab --app-namespace argocd --show-operation -o yaml
~~~

Kết quả dự kiến:

| Đối tượng | Kỳ vọng |
| --- | --- |
| Anchor | Vẫn được quản lý và tồn tại |
| retained-settings | Được giữ vì annotation Prune=false có hiệu lực |
| temporary-settings | Bị prune khi thao tác xóa thành công |
| Application | Có thể OutOfSync do resource vẫn cần prune theo so sánh |
| Operation/resource message | Cho biết phần nào được giữ và lý do |

Thông báo NotFound cho temporary-settings là bằng chứng mong đợi sau khi prune thành công. Nếu vẫn có object cùng tên, so UID/timestamp để biết có thành phần khác tái tạo nó không.

Tài liệu giải thích rằng giữ object khỏi prune có thể làm Application tiếp tục OutOfSync. Không ignore mọi khác biệt chỉ để bài có màu xanh; trước hết giải thích đúng vòng đời mà policy đang yêu cầu.

## 18. Vì sao ca thử chứng minh đúng phạm vi

Hai ConfigMap cùng thuộc Application, cùng namespace và cùng bị bỏ khỏi desired. Điểm khác có chủ đích là retained-settings có annotation Prune=false đã được áp dụng trước đó.

Nếu chỉ retained-settings được giữ, đó là bằng chứng phù hợp rằng ngoại lệ resource đã tác động hẹp trong ca thử. CreateNamespace ở Application lại có vai trò khác: tạo namespace đích để các resource có nơi tồn tại.

Nếu cả hai đều được giữ, các giả thuyết cần kiểm tra là:

- Operation chưa bật prune hoặc chưa thực hiện.
- Application có default Prune=false.
- Có Prune=confirm đang chờ xác nhận.
- Quyền xóa hoặc API bị lỗi.
- Cả hai thực ra vẫn tồn tại trong target.
- Bạn đang đọc sai cluster hoặc namespace.

Nếu cả hai bị xóa, kiểm tra annotation retained-settings có thực sự ở live trước khi xóa nguồn, đúng key/giá trị và resource có được xóa bởi operation này hay bởi một actor khác.

Không dùng một quan sát sau cùng để bỏ qua các điều kiện trước đã nêu.

## 19. Trả bài lab về trạng thái nhất quán

Có thể đưa retained-settings trở lại desired cùng annotation có chủ đích. Sau sync, nó không còn là resource thừa chỉ vì trước đó được giữ.

Nếu mục tiêu là thu hồi ngoại lệ và xóa ConfigMap lab, thực hiện hai giai đoạn rõ ràng:

1. Đưa retained-settings trở lại nguồn, bỏ Prune=false, đồng bộ khi resource vẫn còn trong desired.
2. Đọc live để xác nhận option bảo vệ đã được thu hồi.
3. Bỏ resource khỏi nguồn lần nữa.
4. Xem danh sách ứng viên và thực hiện prune trong lab.
5. Kiểm tra object đã vắng mặt.

Nếu annotation key còn chứa option khác, chỉ bỏ mục Prune=false. Trong bài key chỉ có một mục nên việc không còn key là kết quả dễ quan sát.

Không xóa cả namespace để thay cho việc chứng minh scope. Cách đó xóa nhiều object qua vòng đời namespace và không kiểm tra được hành vi prune từng resource.

Nguồn sau cùng cần thể hiện trạng thái lab muốn giữ; không để patch live hoặc một ngoại lệ không ghi nhận làm người thực hành sau nhầm.

## 20. Khi đặt default Prune ở Application

Trong phiên bản hỗ trợ, có thể đặt mặc định:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - "Prune=false"
~~~

Điều này có phạm vi khác với một annotation trên retained-settings. Các resource không có override được xét theo default tương ứng.

Một ngoại lệ được hỗ trợ khác có thể yêu cầu xác nhận:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm
~~~

Không xem ví dụ này là yêu cầu thực hiện thêm ca xóa. Nó minh họa phải đọc ý nghĩa từng giá trị và cách override được thiết kế. Việc có prune trong operation, chính sách giữ/xác nhận và kết quả resource vẫn là những phần khác nhau.

Phần mặc định Prune cấp Application và cách ưu tiên có thể khác giữa các thế hệ Argo CD. Nếu bản đang chạy không hỗ trợ, giữ cách annotation resource đã kiểm chứng; đừng thêm một chuỗi không được thực thi rồi xem nó như lớp bảo vệ.

Mã hiện tại đọc option resource trước rồi mới dùng default nếu chưa có giá trị cục bộ. [Xử lý default và annotation Prune](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

## 21. Thu hồi một option rộng cần đánh giá resource mới

Một option cấp Application có thể đã tồn tại trước khi nhóm thêm một loại resource mới. Sau thời gian dài, scope thực tế có thể rộng hơn lúc viết cấu hình.

Khi rà soát, hỏi:

| Câu hỏi | Tác động |
| --- | --- |
| Resource mới nào đã được thêm? | Có đang nhận option chưa được đánh giá không |
| Ngoại lệ còn cần không? | Có thể thu hẹp hoặc thu hồi |
| Công cụ/API đã nâng cấp chưa? | Semantics và khả năng tương thích có thể đổi |
| Có option mâu thuẫn không? | Kế hoạch khó dự đoán |
| Live còn annotation cũ không? | Một số hành vi có thể còn hiệu lực |
| ApplicationSet/cha quản lý cấu hình ở đâu? | Sửa đúng nguồn để không bị trả lại |
| Operation đang chạy dùng gì? | Không nhầm spec hiện tại với lựa chọn đã gửi |

Khi chuyển từ cấp Application xuống resource, liệt kê những object thật sự cần giữ option, render lại và kiểm tra những object còn lại theo phương thức bình thường.

Khi chuyển từ resource lên Application, coi đó là mở rộng phạm vi. Đánh giá đầy đủ nhóm resource thay vì chỉ sao chép chuỗi từ object từng dùng thành công.

## 22. Chẩn đoán theo vị trí cấu hình

| Hiện tượng | Kiểm tra |
| --- | --- |
| Option không có tác dụng | Đúng key, giá trị, vị trí và phiên bản hỗ trợ chưa |
| Chỉ một resource cần nhưng nhiều resource bị ảnh hưởng | Option cấp Application hoặc cờ operation rộng |
| Annotation Application không đổi workload | Có đang nhầm metadata của Application với spec.syncPolicy không |
| Ngoại lệ bị ghi lại | Nguồn Helm/Kustomize, ApplicationSet hoặc cha |
| Resource false không phủ nhận default true | Quy tắc của chính option, không dùng ưu tiên chung |
| Gỡ source nhưng object còn | Prune option, operation, quyền và live annotation |
| Gỡ option nhưng hành vi cũ còn | Lựa chọn operation, live annotation hoặc nguồn khác |
| App vẫn OutOfSync sau sync | Resource được giữ có chủ đích, drift hoặc lỗi còn lại |
| Các resource nhận annotation không đúng | Patch target quá rộng hoặc template annotation chung |
| Cấu hình API lưu được nhưng controller bỏ qua | Chuỗi không hợp lệ hoặc tính năng chưa được phiên bản hỗ trợ |

Bắt đầu bằng đọc Application và manifest render đúng revision. Sau đó đọc live resource và operation tương ứng. Giữ bốn nguồn bằng chứng đó theo cùng ngữ cảnh giúp tránh nhiều kết luận sai.

Bài hoàn thành khi bạn có thể giải thích option nằm ở đâu, actor nào quản lý nó, resource nào chịu tác động và cách kiểm chứng sau sync. Chọn phạm vi rõ cùng quy tắc riêng của từng option giúp cấu hình có thể duy trì khi Application và môi trường tiếp tục thay đổi.
