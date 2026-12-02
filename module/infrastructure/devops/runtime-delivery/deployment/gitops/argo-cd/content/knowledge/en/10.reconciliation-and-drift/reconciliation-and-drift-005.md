# Cấu hình ignoreDifferences bằng JSON pointer hoặc JQ expression

Một tài nguyên có thể khác Git vì một controller được giao quyền thay đổi một phần cấu hình. Ví dụ HPA điều khiển số replica, webhook thêm một init container hoặc một controller cập nhật checksum. Khi khác biệt đó có chủ đích, Argo CD có thể được cấu hình bỏ qua đúng trường trong phép so sánh.

`ignoreDifferences` cần thể hiện ranh giới quản lý đã hiểu rõ. Nó không sửa lỗi manifest, không cấp quyền cho controller khác và không tự ngăn mọi lần sync ghi lại trường đang bị bỏ qua.

Bài học hướng dẫn chọn resource, viết JSON Pointer/JQ chính xác và kiểm chứng rule bằng cả thay đổi được phép lẫn thay đổi vẫn phải bị phát hiện.

## 1. Hiểu rule tác động vào đâu

Có thể hình dung phép so sánh:

~~~mermaid
flowchart LR
    A["Desired manifests"] --> C["Chuẩn hóa theo cấu hình diff"]
    B["Live resource"] --> C
    C --> D["So sánh phần còn lại"]
    D --> E["Sync status và diff"]
    A --> F["Sync theo policy và sync options"]
    B --> F
~~~

Khi bỏ qua một đường dẫn, Argo CD loại khác biệt đó khỏi cách tính diff theo cấu hình. Nó không xóa trường tương ứng khỏi live resource chỉ vì rule chứa đường dẫn đó.

Ví dụ Git có `replicas: 2`, HPA đã đưa live thành `5`. Nếu chỉ khác replicas và rule phù hợp, phép so sánh có thể không coi khác biệt đó là drift. Nếu image thay đổi ngoài ý định, image vẫn phải được so sánh.

Argo CD cho phép chọn đường dẫn bằng `jsonPointers`, `jqPathExpressions` hoặc dựa trên field manager. Bài tập trung vào hai cách chọn đường dẫn; xem [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 2. Chọn đúng resource trước khi chọn field

Một rule cấp Application:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders-api
      namespace: orders-dev
      jsonPointers:
        - /spec/replicas
~~~

Bốn trường đầu xác định phạm vi:

| Trường | Ý nghĩa |
| --- | --- |
| `group` | API group, không gồm version |
| `kind` | Loại tài nguyên |
| `name` | Tên resource cụ thể nếu cần thu hẹp |
| `namespace` | Namespace của resource nếu cần thu hẹp |

Với Deployment `apps/v1`, dùng `group: apps`, không dùng `group: apps/v1`. Với core API như ConfigMap, có thể ghi `group: ""`.

`namespace` trong rule là namespace của workload, không phải namespace chứa Application. Một Application ở `argocd` quản lý Deployment trong `orders-dev` thì rule cần khớp `orders-dev`.

Nếu bỏ name và namespace, rule có thể tác động nhiều resource cùng group/kind của Application. Điều này cần có chủ đích. Không bắt đầu bằng `group: '*'`, `kind: '*'` chỉ để chắc rằng rule được áp dụng.

Đọc identity từ manifests đã render và live state. Nếu Kustomize thêm prefix hoặc Helm sinh tên từ release, tên trong file nguồn chưa chắc là tên resource cuối cùng.

## 3. JSON Pointer phù hợp với đường dẫn cấu trúc cố định

JSON Pointer đi từ gốc object bằng các phần ngăn bởi `/`:

~~~text
/spec/replicas
/metadata/annotations/platform.example.com~1runtime-id
/data/RUNTIME_CHECKSUM
~~~

Đây không phải JSONPath của kubectl và không phải một JSON Patch chứa `op`, `path`, `value`. Trong `jsonPointers`, bạn chỉ khai báo chuỗi đường dẫn.

Ví dụ bỏ qua một khóa ConfigMap:

~~~yaml
spec:
  ignoreDifferences:
    - group: ""
      kind: ConfigMap
      name: orders-runtime
      namespace: orders-dev
      jsonPointers:
        - /data/RUNTIME_CHECKSUM
~~~

Rule này không bỏ qua toàn bộ `data`. Những khóa khác, chẳng hạn `BUSINESS_MESSAGE`, vẫn được so sánh.

JSON Pointer có thể dùng chỉ số array, ví dụ `/spec/template/spec/containers/0/image`. Nhưng chỉ số là vị trí, không phải tên container. Nếu thứ tự container thay đổi, rule có thể tác động sai đối tượng. Với list có danh tính theo nội dung, nên xem JQ.

Cú pháp tiêu chuẩn được định nghĩa trong [RFC 6901 — JSON Pointer](https://datatracker.ietf.org/doc/html/rfc6901).

## 4. Escape dấu / và ~ trong tên khóa

Một annotation có tên:

~~~yaml
metadata:
  annotations:
    platform.example.com/runtime-id: "instance-42"
~~~

Đường dẫn đúng:

~~~yaml
jsonPointers:
  - /metadata/annotations/platform.example.com~1runtime-id
~~~

Phần `platform.example.com/runtime-id` là một tên khóa. Dấu `/` bên trong khóa phải viết thành `~1` để không bị hiểu là bước xuống một object con.

Quy tắc:

| Ký tự trong tên khóa | Biểu diễn trong token JSON Pointer |
| --- | --- |
| `/` | `~1` |
| `~` | `~0` |

Ví dụ khóa `a~b/c` trở thành token `a~0b~1c`.

Không thay toàn bộ dấu `/` của đường dẫn bằng `~1`. Những dấu `/` dùng để phân chia object vẫn giữ nguyên; chỉ escape ký tự nằm bên trong một tên khóa.

Đường dẫn sai có thể không khớp trường mong muốn. Trước khi mở rộng phạm vi ignore, hãy kiểm tra escape và tên resource.

## 5. JQ chọn phần tử list theo nội dung

Giả sử webhook thêm init container `platform-bootstrap`. Rule có thể chọn theo tên:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders-api
      namespace: orders-dev
      jqPathExpressions:
        - >-
          .spec.template.spec.initContainers[]?
          | select(.name == "platform-bootstrap")
~~~

Biểu thức đi qua các init container và chọn phần tử có tên chính xác. `[]?` giúp xử lý trường hợp list không có theo cú pháp optional iteration.

Rule trên chọn **toàn bộ object init container**. Mọi khác biệt trong phần tử đó, gồm image, command, env và securityContext, có thể nằm trong phạm vi bị bỏ qua. Chỉ dùng khi đó đúng là đơn vị cấu hình controller khác được giao quản lý.

Nếu chỉ image của một init container đã tồn tại ở cả hai phía được giao cho controller khác, có thể thu hẹp:

~~~yaml
jqPathExpressions:
  - >-
    .spec.template.spec.initContainers[]?
    | select(.name == "platform-bootstrap")
    | .image
~~~

Hai rule không tương đương. Bỏ qua một field không nhất thiết che được sự xuất hiện của cả object mới chỉ có ở live.

Không dùng `.spec.template.spec.initContainers` nếu mục tiêu chỉ là một init container. Rule đó bỏ qua cả list, bao gồm những phần tử do đội ứng dụng quản lý.

## 6. Chọn env hoặc webhook theo danh tính

Ví dụ bỏ qua một biến môi trường được inject vào đúng container `api`:

~~~yaml
jqPathExpressions:
  - >-
    .spec.template.spec.containers[]?
    | select(.name == "api")
    | .env[]?
    | select(.name == "PLATFORM_INSTANCE_ID")
~~~

Biểu thức chọn toàn bộ phần tử env có tên đó, không bỏ qua các biến còn lại hoặc các container khác.

Nếu webhook thay đổi `caBundle` trong một webhook configuration, có thể chọn phần tử theo tên rồi chọn field:

~~~yaml
spec:
  ignoreDifferences:
    - group: admissionregistration.k8s.io
      kind: MutatingWebhookConfiguration
      name: platform-injector
      jqPathExpressions:
        - >-
          .webhooks[]?
          | select(.name == "inject.platform.example.com")
          | .clientConfig.caBundle
~~~

Đối tượng này cluster-scoped nên ví dụ không đặt namespace. Rule chọn một webhook và một field, thay vì toàn bộ danh sách webhooks.

JQ trong `jqPathExpressions` cần là biểu thức chọn vị trí cần bỏ qua. Không coi nó như chương trình tùy ý để tạo một bản manifest mới. Các khái niệm iteration, pipe và `select` có trong [jq manual](https://jqlang.org/manual/).

Môi trường Argo CD đánh giá biểu thức qua implementation của nó. Thử cú pháp bằng jq local giúp xem phần tử được chọn, nhưng kiểm chứng cuối cùng vẫn là diff do phiên bản Argo CD thực tế tạo.

## 7. Kiểm tra JQ bằng file biểu thức

Để tránh nhầm escape giữa YAML, shell và JQ, tạo file `ignore-preview.jq`:

~~~jq
.spec.template.spec.initContainers[]?
| select(.name == "platform-bootstrap")
~~~

Với Deployment lab hiện có:

~~~powershell
kubectl -n orders-dev get deployment orders-api -o json | jq -f ./ignore-preview.jq
~~~

Lệnh chỉ in phần tử được chọn. Nó không cập nhật Deployment và chưa kích hoạt rule trong Argo CD.

Cần kiểm tra ít nhất ba tình huống:

1. List có phần tử đúng tên: chỉ phần tử đó được chọn.
2. List đổi thứ tự: vẫn chọn đúng tên.
3. List không có phần tử đó: không chọn nhầm phần tử khác.

Có thể tạo một fixture JSON local thay vì đọc workload thật:

~~~json
{
  "spec": {
    "template": {
      "spec": {
        "initContainers": [
          {
            "name": "platform-bootstrap",
            "image": "registry.example.com/bootstrap:1.0.0"
          },
          {
            "name": "app-migration",
            "image": "registry.example.com/migration:2.0.0"
          }
        ]
      }
    }
  }
}
~~~

Lưu thành `deployment-fixture.json` rồi chạy:

~~~powershell
jq -f ./ignore-preview.jq ./deployment-fixture.json
~~~

Đây là fixture cho bộ lọc, không phải Deployment đầy đủ để apply. Đổi thứ tự hai phần tử và xác nhận kết quả chọn vẫn đúng. Sau đó so sánh với một JSON Pointer dùng index để thấy khác biệt.

## 8. ignoreDifferences mặc định chỉ điều khiển diff

Đây là ranh giới quan trọng:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders-api
      namespace: orders-dev
      jsonPointers:
        - /spec/replicas
~~~

Rule có thể làm thay đổi trạng thái so sánh. Nhưng trong sync mặc định, desired state vẫn được áp dụng theo cơ chế sync hiện có. Trường bị ignore trong diff có thể vẫn bị ghi lại khi resource được sync vì một lý do khác.

Ví dụ replicas live là `5` do HPA. Bạn đổi image trong Git và sync. Chỉ có rule diff chưa đủ để kết luận replicas sẽ luôn được giữ `5` trong mọi apply mode.

Nếu cần Argo CD xét rule ở bước sync, khai báo:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders-api
      namespace: orders-dev
      jsonPointers:
        - /spec/replicas

  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
~~~

Tùy chọn thực hiện việc chuẩn bị desired state theo rule trước khi apply. Nó có hiệu lực khi live resource đã tồn tại; lần tạo mới chưa có live thì desired được apply như khai báo. Xem [Respect ignore differences configs](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Tùy chọn không tự cấp ownership Kubernetes cho HPA, operator hoặc người dùng khác. Cần thiết kế cả nguồn manifests và phân công field. Với HPA, cũng cần xem có nên bỏ replicas khỏi nguồn cấu hình hay không.

## 9. Các cơ chế khác có tên gần giống

| Cơ chế | Vấn đề chính được giải quyết |
| --- | --- |
| `ignoreDifferences` | Bỏ một số khác biệt khỏi phép so sánh |
| `RespectIgnoreDifferences=true` | Xét cấu hình ignore trong bước sync theo điều kiện hỗ trợ |
| `ignoreResourceUpdates` | Giảm update kích hoạt reconcile theo cấu hình |
| `managedFieldsManagers` | Chọn các field theo manager trong managedFields |
| Bỏ qua/exclude một loại resource | Thay đổi phạm vi theo dõi hoặc quản lý resource theo cấu hình |
| Bỏ một field khỏi Git | Thay đổi cấu hình desired mà nguồn chịu trách nhiệm |

Không dùng rule diff thay cho mọi cơ chế trên. Một field không tạo diff không có nghĩa không còn sự kiện reconcile hoặc không thể ảnh hưởng health.

Argo CD có cấu hình liên hệ một số ignoreDifferences hệ thống với việc bỏ qua resource update; cần đọc cấu hình của cài đặt thay vì giả định chúng hoàn toàn độc lập hoặc luôn đồng nhất. Xem [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/).

Bài không sử dụng manager wildcard như một cách rút gọn mọi path. Một manager có thể sở hữu nhiều field hơn bạn muốn bỏ qua; cần đọc managedFields thực tế nếu chọn cách đó.

## 10. Chọn cấp Application trước khi mở rộng hệ thống

Rule trong `spec.ignoreDifferences` giới hạn ở tài nguyên của Application. Đây thường là phạm vi dễ thử nghiệm và review khi nguyên nhân chỉ liên quan một ứng dụng.

Rule hệ thống nằm trong `argocd-cm` có thể ảnh hưởng mọi Application phù hợp group/kind. Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  resource.customizations.ignoreDifferences.admissionregistration.k8s.io_MutatingWebhookConfiguration: |
    jqPathExpressions:
      - '.webhooks[]? | select(.name == "inject.platform.example.com") | .clientConfig.caBundle'
~~~

Đây là đoạn minh họa cấu hình cần được hợp nhất với ConfigMap hiện có, không phải file thay thế toàn bộ dữ liệu cài đặt.

Dù biểu thức chọn một tên webhook, phạm vi cấu hình vẫn là hệ thống cho kind đó. Chỉ chuyển rule lên đây khi nguyên nhân chung, chủ sở hữu và kiểm tra hồi quy đã rõ.

Kiểm tra các rule ở nhiều cấp khi điều tra: một rule Application đã xóa nhưng rule hệ thống còn tồn tại có thể tiếp tục làm một khác biệt không xuất hiện.

Một số phiên bản còn hỗ trợ cấu hình ignore bằng annotation resource với phạm vi cú pháp riêng. Không chuyển nguyên JQ expression vào một cơ chế chỉ hỗ trợ JSON Pointer; đối chiếu schema và tài liệu đúng phiên bản trước khi dùng.

## 11. Giữ biểu thức đủ hẹp và đủ nhanh

Một rule cần trả lời:

- Ai chịu trách nhiệm field này?
- Vì sao desired và live khác nhau?
- Chọn chính xác resource và phần tử nào?
- Rule có che image, quyền, endpoint hoặc dữ liệu cần kiểm soát không?
- Bằng chứng nào cho thấy các field khác vẫn được phát hiện?

Ví dụ không phù hợp cho một khác biệt replicas đơn lẻ:

~~~yaml
jsonPointers:
  - /spec
~~~

Rule đó bỏ qua cả cấu hình chức năng của resource, vượt xa mục đích ban đầu.

Tương tự, `.spec.template.spec.containers[]?` chọn mọi container. Chỉ cần một `select` thiếu hoặc chọn nhầm tên cũng có thể mở rộng phạm vi.

Argo CD giới hạn thời gian đánh giá JQ; tài liệu hiện tại nêu mặc định một giây và cấu hình `ignore.normalizer.jq.timeout` trong `argocd-cmd-params-cm`. Trước khi tăng timeout, thu hẹp resource và biểu thức, tránh duyệt đệ quy không cần thiết. Tham khảo [JQ expression timeout](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/#jq-path-expression-timeout).

Tăng timeout là lựa chọn vận hành có ảnh hưởng tài nguyên xử lý, không phải bước bắt buộc cho các biểu thức đơn giản trong bài.

## 12. Bài thực hành JSON Pointer bằng ConfigMap

Repository lab có:

~~~text
runtime-config/
└── ignore-lab/
    └── configmap.yaml
~~~

`configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ignore-demo
data:
  BUSINESS_MESSAGE: from-git-v1
  RUNTIME_CHECKSUM: init-0
~~~

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: ignore-lab
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/runtime-config.git
    targetRevision: main
    path: ignore-lab

  destination:
    server: https://kubernetes.default.svc
    namespace: ignore-lab

  ignoreDifferences:
    - group: ""
      kind: ConfigMap
      name: ignore-demo
      namespace: ignore-lab
      jsonPointers:
        - /data/RUNTIME_CHECKSUM
~~~

Thay URL, chuẩn bị project cho phép nguồn/đích/ConfigMap và namespace lab. Manifest chưa bật auto-sync; cũng chưa bật RespectIgnoreDifferences để tách phép so sánh khỏi hành vi sync.

Tạo và sync baseline trong lab, rồi sửa live:

~~~powershell
kubectl -n ignore-lab edit configmap ignore-demo
~~~

Đổi riêng `RUNTIME_CHECKSUM` thành `runtime-99`. Thao tác thủ công này mô phỏng field do controller khác quản lý; bài không triển khai một checksum controller thật.

Kiểm tra:

~~~powershell
argocd app get ignore-lab --refresh
argocd app diff ignore-lab
kubectl -n ignore-lab get configmap ignore-demo -o yaml
~~~

Nếu chỉ có khác biệt checksum và rule khớp, khác biệt đó không nên làm resource OutOfSync. Giá trị live vẫn là `runtime-99`; rule không xóa hoặc đưa nó vào Git.

Tiếp tục đổi live `BUSINESS_MESSAGE` thành `unexpected-live`. Refresh và xem diff: thay đổi nghiệp vụ vẫn phải được phát hiện. Nếu không, điều tra rule rộng hơn hoặc cấu hình hệ thống trước khi kết luận bài đạt.

## 13. Kiểm chứng khác biệt giữa diff và sync

Sau khi đã hiểu phép so sánh:

1. Giữ checksum live là `runtime-99`.
2. Trong Git, đổi `BUSINESS_MESSAGE` thành `from-git-v2`.
3. Refresh và xem diff để xác nhận chỉ thay đổi nghiệp vụ được thể hiện.
4. Thực hiện sync đã được xác nhận trong lab.
5. Đọc lại cả hai trường data và ghi kết quả.

Không có RespectIgnoreDifferences, checksum có thể được apply lại từ desired trong một lần sync. Quan sát hành vi theo phiên bản và apply mode thực tế; không suy ra từ việc field bị ẩn ở diff rằng nó chắc chắn được bảo toàn.

Tiếp theo thêm vào nguồn quản lý Application:

~~~yaml
syncPolicy:
  syncOptions:
    - RespectIgnoreDifferences=true
~~~

Sửa lại checksum live nếu cần, tạo một thay đổi nghiệp vụ mới trong Git và sync lần nữa. Kiểm tra checksum hiện có được giữ theo rule trong khi BUSINESS_MESSAGE được cập nhật.

Đây là resource đã tồn tại. Với lần tạo đầu tiên, không có live field để bảo toàn; giá trị `init-0` trong manifest vẫn có thể được tạo.

Không bật auto-sync chỉ để chứng minh tùy chọn hoạt động. Kiểm tra từng thao tác giúp phân biệt nguyên nhân của kết quả.

## 14. Bài thực hành JQ và kiểm tra phạm vi

Dùng fixture hoặc Deployment lab có hai init container:

- `platform-bootstrap` là phần được giao controller nền tảng quản lý.
- `app-migration` do đội ứng dụng quản lý.

Thực hiện:

1. Viết JQ chọn chính xác `platform-bootstrap` và preview bằng file filter.
2. Đổi thứ tự initContainers, xác nhận vẫn chọn đúng phần tử.
3. Thử tên không tồn tại, xác nhận không chọn nhầm.
4. Nếu tạo rule trong Application, dùng name/namespace cụ thể.
5. Đổi một field của phần tử được ignore trong live lab, kiểm tra diff.
6. Đổi một field tương ứng của `app-migration`, xác nhận diff vẫn phát hiện.
7. Thu hẹp xuống `.image` nếu quyền quản lý chỉ bao gồm image và cấu trúc hai phía phù hợp.

Không cần apply fixture JSON thiếu cấu trúc Kubernetes. Nếu dùng workload thật, phải chuẩn bị manifest đầy đủ, image phù hợp và phạm vi môi trường thực hành riêng.

Kiểm tra âm tính ở bước 6 quan trọng như việc “không còn diff” ở bước 5. Nó chứng minh rule chưa che mất phần đội ứng dụng cần kiểm soát.

## 15. Điều tra rule không hoạt động như dự kiến

| Quan sát | Điều cần kiểm tra |
| --- | --- |
| Field vẫn xuất hiện trong diff | Rule có khớp group, kind, name và namespace đã render không? |
| Annotation có dấu / vẫn khác | Đã dùng `~1` trong đúng token JSON Pointer chưa? |
| JQ không chọn gì | Tên phần tử, đường dẫn và cấu trúc live/desired có đúng không? |
| Rule chọn nhầm container sau đổi thứ tự | Có đang dùng index cố định thay vì select theo name không? |
| Cả list biến mất khỏi diff | Expression có chọn list hoặc mọi phần tử quá rộng không? |
| Field không tạo diff nhưng vẫn đổi sau sync | Có RespectIgnoreDifferences và live resource tồn tại không? |
| Xóa rule Application mà vẫn không có diff | Có rule hệ thống, annotation hoặc chuẩn hóa khác không? |
| JQ báo timeout | Có selector rộng hoặc biểu thức tốn chi phí không? |
| Application Synced nhưng health lỗi | Diff và health là hai câu hỏi khác nhau |
| Hard refresh không khôi phục drift đã ignore | Refresh vẫn áp dụng cấu hình diff hiện tại |

Thu thập desired manifests và live object cùng revision, đồng thời xem conditions/lỗi normalizer. Không sửa nhiều rule cùng lúc rồi chỉ nhìn trạng thái tổng quát.

Đối với dữ liệu nhạy cảm, chỉ chia sẻ field cần điều tra sau khi loại bỏ bí mật. Một biểu thức bỏ qua không làm dữ liệu gốc biến mất khỏi quyền đọc Kubernetes hoặc mọi output khác.

## 16. Ghi nhận ranh giới quản lý và rà soát rule

Một rule nên được lưu cùng lời giải thích trong nguồn cấu hình hoặc hồ sơ vận hành:

~~~text
Application:
Resource group/kind/name/namespace:
Ignored path or JQ expression:
Selected field/item:
Field owner:
Reason desired differs from live:
Diff-only or respected during sync:
First-create behavior:
Positive verification:
Negative verification:
Version/configuration tested:
Review condition or removal plan:
~~~

Khi controller inject đổi cấu trúc, chart đổi tên resource hoặc ứng dụng thêm container mới, kiểm tra lại rule. Một rule từng đúng có thể trở nên không khớp hoặc quá rộng sau thay đổi nguồn.

Bài học đạt yêu cầu khi bạn viết được rule chọn đúng field hoặc phần tử, giải thích được tác động lên diff và sync, đồng thời chứng minh một thay đổi ngoài phạm vi vẫn được Argo CD phát hiện.
