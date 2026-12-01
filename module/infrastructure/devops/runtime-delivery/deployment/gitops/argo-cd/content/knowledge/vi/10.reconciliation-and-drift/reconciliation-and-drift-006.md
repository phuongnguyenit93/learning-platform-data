# Giới hạn bỏ qua theo tài nguyên hoặc trường do thành phần khác quản lý

## Mục tiêu bài học

Sau bài này, bạn có thể giới hạn ignore rule vào đúng tài nguyên và field, xác minh thành phần đang quản lý giá trị đó, đồng thời phân biệt bỏ qua khi so sánh với hành vi sync và prune. Bạn cũng sẽ biết cách kiểm tra rằng rule không che mất những thay đổi vẫn cần GitOps quản lý.

Bài thuộc chương **Đối chiếu và sai lệch** của module `DEVOPS_ARGO_CD`. Một rule hợp lý mô tả ranh giới sở hữu đã được hiểu, không chỉ làm trạng thái Application chuyển sang Synced.

## 1. Bắt đầu từ quyền quyết định một field

Ví dụ một Deployment có replica do HPA điều chỉnh, một webhook điền annotation hoặc một operator cập nhật cấu hình động. Những thay đổi đó có thể làm live khác manifest trong Git dù là hành vi được thiết kế.

Cần trả lời:

```text
Tài nguyên nào?
Field nào?
Thành phần nào được quyết định giá trị?
Git còn cần quản lý những field nào khác?
Khi sync, Argo CD phải xử lý field được giao ra sao?
```

Nếu chưa biết nguyên nhân diff, việc thêm ignore có thể che một manifest sai hoặc cuộc tranh chấp giữa hai controller. Trước tiên kiểm tra source, revision, dữ liệu render và live field đang khác.

Tài liệu Argo CD mô tả ignoreDifferences để xử lý những khác biệt có nguyên nhân đã xác định, gồm thay đổi bởi controller/webhook hoặc vấn đề không thể sửa ở upstream trong phạm vi hiện tại. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 2. Chọn phạm vi resource trước, rồi chọn field

Ví dụ chỉ bỏ qua replicas của một Deployment:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: catalog
      namespace: catalog-prod
      jsonPointers:
        - /spec/replicas
```

Rule nằm ở spec của Application. `group` là API group, không gồm version; ở đây dùng apps, không phải apps/v1.

| Phần | Tác dụng |
| --- | --- |
| group/kind | Chọn loại tài nguyên |
| name | Thu hẹp vào tên tài nguyên |
| namespace | Thu hẹp namespace khi phù hợp |
| jsonPointers hoặc cơ chế chọn field | Chỉ định phần được bỏ qua |

Bỏ name/namespace có thể mở phạm vi tới nhiều resource cùng loại trong Application. Dùng wildcard rộng hơn nữa cần một lý do tương ứng, không chỉ để tránh điền thông tin.

Với resource cấp cluster, không đặt một namespace giả để cố định phạm vi. Kiểm tra tên và loại thực tế sau render, nhất là khi chart/overlay biến đổi name.

## 3. JSON Pointer phải nhắm đúng đường dẫn

Với một ConfigMap cụ thể:

```yaml
ignoreDifferences:
  - group: ""
    kind: ConfigMap
    name: catalog-runtime-config
    namespace: catalog-lab
    jsonPointers:
      - /data/runtimeNote
```

Group rỗng biểu diễn core API group trong ví dụ. Rule này không tự bỏ qua toàn bộ data và không cấp quyền ghi cho ai.

Nếu field là annotation có dấu slash trong key, cần escape JSON Pointer. Ví dụ key `example.com/runtime-note`:

```yaml
jsonPointers:
  - /metadata/annotations/example.com~1runtime-note
```

Dấu `/` trong tên key dùng `~1`; dấu `~` trong tên key dùng `~0` theo quy tắc JSON Pointer. Không đổi slash phân cách các cấp đường dẫn thành một chuỗi escape toàn bộ.

Một pointer sai có thể không trỏ tới field mong muốn. Vì vậy, kiểm tra cả trường hợp field được bỏ qua đúng và field lân cận vẫn còn được so.

## 4. Với list, chọn theo nội dung thường rõ hơn chỉ số cố định

Nếu cần chọn một phần tử do thành phần khác sinh, JQ path expression có thể dựa vào tên thay vì vị trí list.

Ví dụ minh họa một init container do nền tảng quản lý:

```yaml
ignoreDifferences:
  - group: apps
    kind: Deployment
    name: catalog
    namespace: catalog-prod
    jqPathExpressions:
      - '.spec.template.spec.initContainers[]? | select(.name == "platform-init")'
```

Biểu thức này chọn cả phần tử có tên platform-init. Nó không chỉ bỏ qua một image field; những khác biệt nằm trong phần tử được chọn đều cần được xem là nằm trong phạm vi rule.

Chỉ áp dụng kiểu rule đó khi ranh giới sở hữu thực sự là toàn bộ phần tử. Nếu chỉ một field được giao, cần chọn hẹp hơn bằng cách phù hợp và kiểm chứng biểu thức trên cấu trúc thực tế.

Đường dẫn theo index như phần tử 0 dễ đổi nghĩa nếu list được thêm/sắp xếp lại. Tuy vậy, một JQ expression quá rộng cũng có thể chọn nhiều phần tử ngoài ý định. Ghi rõ điều kiện và giới hạn của công cụ/phiên bản.

## 5. managedFieldsManagers chọn theo field management, không theo người dùng

Kubernetes lưu thông tin field management trong metadata.managedFields. Nó hỗ trợ hiểu manager nào đang quản lý những phần của đối tượng, đặc biệt trong các luồng apply. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Argo CD cho phép bỏ qua field thuộc manager cụ thể:

```yaml
ignoreDifferences:
  - group: ""
    kind: ConfigMap
    name: catalog-runtime-config
    namespace: catalog-lab
    managedFieldsManagers:
      - platform-config-controller
```

Tên manager là minh họa; phải dùng thông tin thật đã kiểm tra. Rule có thể bỏ qua mọi field manager đó sở hữu trong resource được chọn, không chỉ field bạn tình cờ đang nhìn trên diff.

Manager name không phải một ServiceAccount, role hay bằng chứng xác thực danh tính độc lập. Không coi việc ignore theo manager là cách phân quyền Kubernetes cho controller.

Trước khi dùng, đọc managedFields và xác minh hành vi controller, phạm vi field và cách chúng thay đổi qua phiên bản. Nếu manager được dùng cho nhiều chức năng, rule theo manager có thể rộng hơn một pointer cụ thể.

## 6. Có nhiều lớp rule cần được kiểm tra

| Vị trí | Phạm vi cần hiểu |
| --- | --- |
| Application spec.ignoreDifferences | Resource của Application theo điều kiện rule |
| Resource-level annotation được phiên bản hỗ trợ | Đối tượng mang annotation theo cơ chế đó |
| argocd-cm resource customization | Nhiều Application theo group/kind hoặc phạm vi cấu hình |

Tài liệu hiện hành còn mô tả annotation `argocd.argoproj.io/ignore-differences` để khai báo JSON Pointers ở cấp resource. Khả năng và giới hạn cần đối chiếu phiên bản; không mặc định annotation đó hỗ trợ mọi kiểu JQ/manager rule giống spec. [Resource-level ignore configuration](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Ví dụ key cấu hình hệ thống cần nhận diện:

```yaml
data:
  resource.customizations.ignoreDifferences.apps_Deployment: |
    jsonPointers:
      - /spec/replicas
```

Đây là ví dụ về độ rộng ảnh hưởng, không phải bước cần áp dụng cho bài lab. Một cấu hình theo loại resource ở hệ thống có thể che replicas của nhiều Deployment, kể cả những workload không dùng HPA.

Đọc rule Application mà không xem cấu hình hệ thống có thể bỏ sót nguyên nhân một field không xuất hiện trong diff. Khi không có quyền đọc, cần thông tin chính xác từ bên quản lý nền tảng thay vì thêm rule chồng theo phỏng đoán.

## 7. Bỏ qua diff và tôn trọng khi sync là hai quyết định

```mermaid
flowchart TD
    D[Manifest desired và live] --> I[Ignore rule khi tính diff]
    I --> S[Trạng thái sync theo phần được so]
    D --> A[Thao tác sync]
    P[Sync options và cơ chế apply] --> A
    A --> L[Live sau thao tác]
```

Mặc định, ignoreDifferences phục vụ phép so. Khi sync diễn ra do một thay đổi khác hoặc thao tác người dùng, desired vẫn có thể được áp dụng theo cơ chế hiện hành.

Nếu muốn Argo CD tôn trọng field đã bỏ qua trong bước sync, tài liệu hướng dẫn:

```yaml
syncPolicy:
  syncOptions:
    - RespectIgnoreDifferences=true
```

Điều kiện quan trọng: cơ chế này có hiệu lực khi resource đã tồn tại để lấy live state. Khi tạo resource mới chưa có live, desired được áp dụng như khai báo. [Respect Ignore Differences](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Vì vậy, vẫn cần giá trị khởi tạo hợp lệ và kế hoạch controller tiếp nhận. Không xóa resource rồi cho rằng rule ignore sẽ tự cung cấp dữ liệu còn thiếu khi tạo lại.

## 8. Ignore không giải quyết prune, health hoặc quyền

| Điều chỉnh | Không tự thay thế |
| --- | --- |
| ignoreDifferences theo field | Quyền Kubernetes hoặc quy trình giao quyền sở hữu |
| RespectIgnoreDifferences | Policy retention/xóa resource |
| IgnoreExtraneous | Bảo vệ resource khỏi prune |
| Rule bỏ qua diff | Health check và kiểm tra chức năng |
| Rule controller-owned field | Cơ chế xác minh controller hoạt động đúng |

IgnoreExtraneous chỉ ảnh hưởng trạng thái sync của resource dư theo cơ chế so sánh; health degraded vẫn có thể ảnh hưởng Application. Chính sách prune/đletion là lớp khác. [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

Cũng không dùng ignore để giải quyết hai Application cùng có thẩm quyền quản lý một resource. Cần sửa ranh giới Application/tracking và nguồn sở hữu trước.

Nếu một field liên quan quyền, image hoặc kết nối thay đổi ngoài nguồn, hãy xác minh đó là hành vi được giao rõ ràng trước khi quyết định không phát hiện khác biệt của nó.

## 9. Thiết kế bài lab: giao một annotation, vẫn quản lý dữ liệu ứng dụng

ConfigMap trong source:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime-config
  namespace: catalog-lab
  annotations:
    example.com/runtime-note: bootstrap
data:
  featureMode: passive
```

Ý định bài lab:

```text
Argo CD quản lý:       data.featureMode
Bên vận hành lab mô phỏng controller: annotation example.com/runtime-note
```

Annotation bootstrap là giá trị khởi tạo khi resource chưa tồn tại. Trong môi trường thật, chỉ giao field khi đã có thành phần và quy trình sở hữu rõ; bài dùng thao tác lab để quan sát giới hạn rule, không cài một controller giả.

Đặt file tại `apps/catalog-ignore/lab/configmap.yaml` trong repository thật mà Argo CD đọc được. Không có dữ liệu bí mật trong ví dụ.

## 10. Application lab có rule hẹp và sync option rõ ràng

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-ignore-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog-ignore/lab
    directory: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
  ignoreDifferences:
    - group: ""
      kind: ConfigMap
      name: catalog-runtime-config
      namespace: catalog-lab
      jsonPointers:
        - /metadata/annotations/example.com~1runtime-note
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
```

Thay repoURL giả định bằng nguồn thật. Chuẩn bị project/quyền/namespace và bảo đảm không có Application khác quản lý ConfigMap đó. Ví dụ không bật automated sync để người học quan sát từng bước.

Đưa Application vào hệ thống theo quy trình lab, kiểm tra source revision và manifest rồi sync lần đầu khi được phép. Vì resource mới chưa có live, annotation bootstrap có thể được tạo từ desired như đã mô tả.

## 11. Thay field được giao và field phải tiếp tục được phát hiện

Chỉ thực hiện với resource lab đã chuẩn bị và context thật đã xác nhận. Lệnh dưới đây mô phỏng một bên khác thay annotation, đồng thời chủ động tạo drift ở dữ liệu ứng dụng:

```bash
kubectl --context lab-cluster -n catalog-lab patch configmap catalog-runtime-config --type merge --field-manager=lab-runtime-owner -p '{"metadata":{"annotations":{"example.com/runtime-note":"runtime-managed"}},"data":{"featureMode":"active"}}'
```

Thay lab-cluster bằng kubeconfig context đích. Manager name trong lệnh giúp quan sát thông tin ghi field, không có nghĩa rule hiện tại dựa vào manager; bài đang dùng đúng pointer của annotation.

Đọc kết quả:

```bash
argocd app get catalog-ignore-lab --refresh
argocd app diff catalog-ignore-lab
kubectl --context lab-cluster -n catalog-lab get configmap catalog-runtime-config -o yaml --show-managed-fields
```

Kỳ vọng cần giải thích:

- Annotation live khác bootstrap nhưng nằm trong rule bỏ qua.
- data.featureMode active khác desired passive và vẫn phải được phát hiện theo cấu hình lab.
- Một rule hẹp không che toàn bộ ConfigMap chỉ vì một field của nó do bên khác quản lý.

Nếu kết quả khác, kiểm tra revision, policy thực tế, pointer, resource identity và rule hệ thống trước khi nới rộng rule.

## 12. Kiểm chứng hành vi khi sync resource đã tồn tại

Khi đã đọc diff và được phép khôi phục dữ liệu lab về desired:

```bash
argocd app sync catalog-ignore-lab
```

Đọc operation rồi kiểm tra ConfigMap. Với rule và RespectIgnoreDifferences của bài trên resource đã tồn tại, mục tiêu là:

```text
data.featureMode: passive
annotation runtime-note: runtime-managed
```

Giá trị nghiệp vụ trở về desired, còn field đã giao được tôn trọng theo cơ chế hỗ trợ. Đừng chỉ xem Application Synced; đọc hai field để xác nhận ranh giới hoạt động đúng.

Có thể chuẩn bị một lượt thử riêng trong lab để hiểu khác biệt khi không có RespectIgnoreDifferences, nhưng không đổi policy production chỉ để thí nghiệm. Cơ chế apply/phiên bản và trạng thái quản lý field cũng cần được ghi nhận khi so kết quả.

Nếu sau này loại bỏ rule, cần review field live hiện tại và desired, vì một lần sync tiếp theo có thể tiếp tục quản lý giá trị từng được giao. Việc thu hồi giao quyền cũng là thay đổi cần kiểm chứng.

## 13. Kiểm tra rule không lan sang resource hoặc field khác

Một rule được chấp nhận nên có bằng chứng cả hai chiều:

| Trường hợp | Kết quả cần kiểm tra |
| --- | --- |
| Field đã giao trên đúng resource | Được bỏ qua theo ý định |
| Field khác trên cùng resource | Vẫn được phát hiện nếu lệch |
| Resource tên khác | Không vô tình nằm trong rule theo tên |
| Namespace khác | Không tự bị bỏ qua bởi rule namespace cụ thể |
| Resource chưa tồn tại | Cấu hình tạo mới vẫn hợp lệ |
| Resource hiện có được sync | Field được giao được xử lý đúng policy |

Bài lab dùng featureMode làm field kiểm soát để chứng minh phát hiện drift vẫn còn. Nếu chỉ kiểm tra annotation biến mất khỏi diff, bạn mới chứng minh được nửa đầu yêu cầu.

Với rule JQ, kiểm tra phần tử được chọn có đúng tên/điều kiện sau render không. Với manager rule, xem manager thực sự sở hữu những field nào thay vì chỉ kiểm tra tên manager xuất hiện.

## 14. Điều gì nên được sửa ở nguồn thay vì ignore?

| Nguyên nhân diff | Hướng xử lý cần ưu tiên đánh giá |
| --- | --- |
| Field sai schema bị API loại bỏ | Sửa manifest/schema |
| File render chứa dữ liệu thay đổi không kiểm soát | Làm ổn định đầu vào/cơ chế render |
| Chọn sai overlay hoặc revision | Sửa source đúng ý định |
| Hai bên cùng ghi field không có phân công | Thiết kế lại quyền quản lý |
| Controller có hành vi dự kiến trên field cụ thể | Cân nhắc rule hẹp và policy sync phù hợp |
| Tài nguyên dư sau đổi tên | Xem desired, ownership và prune/retention |

Ignore rule không sửa lỗi gốc của những trường hợp đầu. Nó có thể làm thông báo yên hơn trong khi desired vẫn không hợp lệ hoặc vẫn bị một controller khác ghi lại.

Cũng phân biệt ignoreDifferences với cấu hình bỏ qua một số update để tối ưu reconcile. Một cơ chế giảm lần xử lý sự kiện không tự có cùng ý nghĩa với ngừng so/sync một field. [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/).

## 15. Ghi lại và xem lại ranh giới sở hữu

Mỗi rule nên gắn với một mô tả có thể review:

```text
Resource và field cụ thể
Thành phần có quyền quyết định giá trị
Bằng chứng về nguồn diff và field management
Phạm vi Application hoặc hệ thống
Hành vi khi tạo mới, sync và thay đổi controller
Field kiểm soát vẫn cần phát hiện drift
Điều kiện xem lại hoặc loại bỏ rule
```

Khi nâng controller/chart hoặc đổi cách apply, xác nhận ranh giới còn đúng. Một rule theo manager có thể trở nên rộng hơn nếu manager bắt đầu quản lý thêm field; một tên resource thay đổi có thể làm rule theo name không còn khớp.

Sửa tại nguồn sở hữu Application hoặc cấu hình nền tảng phù hợp. Với ApplicationSet, không chỉ chỉnh Application con rồi bỏ qua việc template có thể ghi lại.

Đừng giải thích rule bằng câu “bỏ qua để hết OutOfSync”. Cần chỉ được thành phần nào chịu trách nhiệm cho giá trị được giao và cách vẫn phát hiện thay đổi ngoài phạm vi đó.

## 16. Tự kiểm tra

Một đội bỏ qua toàn bộ spec cho mọi Deployment vì HPA thay replicas. Họ cho rằng rule này cấp quyền cho HPA, ngăn sync sửa replica và bảo vệ resource khỏi prune. Sau đó image bị đổi trực tiếp nhưng Application vẫn Synced.

Hãy đề xuất cách sửa thiết kế:

1. Rule resource/field nào là phạm vi thực tế cần giao?
2. Những field nào như image vẫn phải nằm trong phát hiện drift?
3. Vì sao ignore không phải quyền Kubernetes hoặc chính sách prune?
4. Cần cấu hình và kiểm chứng gì ở bước sync, kể cả tạo mới?
5. Bằng chứng nào cho thấy controller đúng là bên quản lý replica và rule không che thay đổi khác?

Hoàn thành bài khi bạn mô tả được **field được giao, resource được chọn, hành vi compare/sync và phần vẫn được GitOps kiểm soát**. Một giới hạn bỏ qua tốt làm ranh giới vận hành rõ hơn và có thể kiểm chứng sau mỗi thay đổi.