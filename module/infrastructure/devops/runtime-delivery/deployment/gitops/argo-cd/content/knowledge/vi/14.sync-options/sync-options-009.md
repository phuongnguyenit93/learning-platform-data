# Chặn tài nguyên bị nhiều Application cùng quản lý bằng FailOnSharedResource

## 1. Một resource có hai nguồn triển khai sẽ theo ý định nào?

Hai Application có thể vô tình render cùng một resource Kubernetes. Ví dụ, Application `owner-a` và `owner-b` đều khai báo ConfigMap `shared-settings` trong namespace `ownership-lab` của cùng cluster. Nếu hai nguồn yêu cầu dữ liệu khác nhau, những lần sync có thể liên tục sửa cùng một object theo hai ý định khác nhau.

Ngay cả khi nội dung ban đầu giống nhau, vấn đề vòng đời vẫn tồn tại: Application nào được phép thay đổi, prune hoặc tiếp tục quản lý resource đó? Hai bản sao YAML không tạo thành một thỏa thuận về quyền sở hữu.

`FailOnSharedResource=true` là một sync option giúp từ chối sync khi Argo CD phát hiện resource của Application đang được một Application khác quản lý. Nó tạo một điểm dừng để xử lý ranh giới quản lý trước khi tiếp tục triển khai.

Bài này tập trung vào cách bật tùy chọn, đọc bằng chứng tracking, phân biệt các loại xung đột và giải quyết một va chạm có chủ đích trong lab. Không dùng việc tắt guard hoặc ghi đè metadata làm cách sửa mặc định.

## 2. Va chạm được xác định bởi resource đích

Tên Application, tên thư mục Git hoặc tên Helm release khác nhau không bảo đảm các resource được tạo ra có danh tính khác nhau. Cần xem manifest đã render và destination thực tế.

| Thông tin | Vai trò trong việc xác định va chạm |
|---|---|
| Cluster đích | Hai object ở hai cluster khác nhau không phải cùng một live object |
| API group và kind | Phân biệt loại resource, ví dụ core ConfigMap và apps Deployment |
| Namespace | Phân biệt object namespaced; không tạo ranh giới cho object cluster-scoped |
| Name | Tên object thuộc loại và phạm vi đó |
| apiVersion | Phải đúng phiên bản được phục vụ; khác version không tự tạo hai resource độc lập cùng group/kind/name |

Trong ví dụ ConfigMap, cả hai Application cùng cluster, cùng namespace và cùng tên tạo va chạm. Nếu `owner-b` tạo `owner-b-settings` thì đó là một ConfigMap khác, dù vẫn nằm trong cùng namespace.

Với resource cluster-scoped như CRD, ClusterRole hoặc Namespace được khai báo trực tiếp, thay destination namespace không tạo một bản sao riêng. Đây là lý do những thành phần nền tảng dùng chung thường cần một nơi quản lý rõ ràng.

Hãy kiểm tra các đầu vào có thể sinh tên cố định: template Helm, Kustomize namePrefix/nameSuffix, manifest Namespace, chart phụ hoặc file được include từ thư mục dùng chung. Review tên file chưa đủ để biết danh tính object cuối.

## 3. Bật guard ở cấp Application

Cấu hình khai báo:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Đây là phần cấu hình của Application, không phải manifest Application đầy đủ. Giữ các field source, destination, project và sync options hiện có. Tài liệu chính thức đặt lựa chọn này trong `spec.syncPolicy.syncOptions`; không tự suy luận rằng annotation trên một resource đơn lẻ sẽ có cùng phạm vi kiểm tra.

Theo tài liệu, mặc định Argo CD vẫn có thể áp dụng manifest dù live resource đã được Application khác áp dụng. Bật tùy chọn làm sync thất bại khi phát hiện trường hợp shared tương ứng. Xem [Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

Với Application độc lập được quản lý trực tiếp, CLI có thể thêm option:

```sh
argocd app set owner-b --argocd-context lab-argocd --sync-option FailOnSharedResource=true
```

Lệnh thay đổi cấu hình và có thể ảnh hưởng operation tiếp theo. Nếu Application được quản lý trong Git hoặc sinh bởi ApplicationSet, sửa nguồn/template có thẩm quyền rồi xác nhận live spec. Đừng chỉ sửa object sinh ra và cho rằng lựa chọn sẽ được giữ.

Cờ thêm/bỏ sync option được mô tả trong [tham chiếu `argocd app set`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/). Sau cấu hình, đọc lại YAML thay vì suy luận từ một thao tác UI đã được chấp nhận.

## 4. Đọc warning và operation như hai lớp bằng chứng

Một Application có thể xuất hiện `SharedResourceWarning` khi resource của nó được nhận diện thuộc Application khác. Khi guard bật, operation cần được kiểm tra để biết sync đã bị từ chối vì điều kiện đó hay vì một lỗi khác.

```sh
argocd app get owner-b --argocd-context lab-argocd --refresh
argocd app get owner-b --argocd-context lab-argocd --show-operation
argocd app get owner-b --argocd-context lab-argocd -o yaml
```

Tìm trong conditions và operation details: resource group/kind/name/namespace nào liên quan, Application nào được nhắc tới, revision của lần thử và thông báo cụ thể. Không nhầm `OutOfSync` với một nguyên nhân lỗi duy nhất; cùng trạng thái đó có thể đi kèm nhiều điều kiện khác nhau.

Trong v3.6.3, controller kiểm tra condition shared của Application khi áp dụng option và đánh dấu operation Failed với thông báo tương ứng. Đây là một guard của luồng sync, không phải một phép tự hoàn tác thay đổi đã xảy ra trước đó. Xem [controller/sync.go tại v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/controller/sync.go).

Nếu option chỉ được bật sau khi hai Application đã từng ghi lên resource, vẫn cần đọc live state và lịch sử operation. Đừng cho rằng bật guard sẽ tự sửa dữ liệu, trả ownership về bên cũ hoặc loại những thay đổi ngoài ý định.

Cờ refresh chỉ cập nhật dữ liệu quan sát; cờ show-operation hiển thị thông tin operation theo [tham chiếu `argocd app get`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

## 5. Tracking là bằng chứng gắn resource với Application

Argo CD sử dụng resource tracking theo cấu hình của hệ thống. Những chế độ phổ biến gồm annotation, annotation kết hợp label hoặc label. Tài liệu hiện hành mô tả annotation là mặc định, nhưng hệ thống đã cài trước đó có thể dùng cấu hình khác.

Đọc live resource:

```sh
kubectl --context lab-cluster -n ownership-lab get configmap shared-settings -o yaml
```

Trong chế độ annotation, metadata có thể chứa tracking-id thể hiện Application và danh tính resource. Trong chế độ label, cần xem key tracking thực tế được cấu hình; không mặc định mọi label `app.kubernetes.io/instance` đều có cùng ý nghĩa ở mọi hệ thống.

Chế độ annotation+label có thể giữ label để phục vụ công cụ khác trong khi annotation mới là thông tin tracking. Helm chart hoặc operator cũng có thể sử dụng label instance cho mục đích của chúng. Xem [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Vì vậy, khi nghi ngờ shared resource, đối chiếu ba thứ: manifest của hai Application, destination và tracking live theo đúng cấu hình. Không kết luận chỉ từ tên hiển thị trong cây UI hoặc một label chưa biết nguồn gốc.

Không xóa hay sửa tracking metadata như bước “làm sạch” đầu tiên. Nó có thể ảnh hưởng nhận diện quyền quản lý và prune, đồng thời xóa mất bằng chứng cần cho việc bàn giao.

## 6. Phân biệt với managedFields và trùng lặp trong một Application

| Hiện tượng | Cơ chế liên quan | FailOnSharedResource có phải giải pháp trực tiếp không? |
|---|---|---|
| Hai Application render cùng live object | Argo CD resource tracking và sync | Đây là trường hợp guard nhắm tới khi được phát hiện |
| Hai source của cùng một Application sinh trùng object | Kết hợp nhiều nguồn và resource precedence | Phải xem cảnh báo trùng nguồn riêng |
| HPA và Argo CD cùng ghi replicas | Kubernetes field management/controller contract | Cần phân chia trách nhiệm field |
| Người vận hành và SSA manager ghi cùng field | managedFields và SSA conflict | Cần xử lý ownership theo field |
| Object ở namespace không thuộc Application nào | Orphan monitoring | Là bài toán quan sát/quản lý khác |

Với nhiều source trong một Application, tài liệu mô tả resource trùng group/kind/name/namespace dùng đầu ra từ source cuối và có `RepeatedResourceWarning`, nhưng vẫn có thể sync. Không coi `FailOnSharedResource` là cờ đổi cơ chế hợp nhất này. Xem [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

ManagedFields ghi nhận quyền quản lý field của các workflow Kubernetes; nó không phải danh sách Application Argo CD. Hai Application có thể sử dụng cùng cơ chế controller apply nên không thể đếm manager rồi suy ra số Application đang quản lý. Xem [Kubernetes Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Cũng không dùng orphan monitoring làm bằng chứng không có shared resource. Một object không thuộc Application nào và một object bị nhiều Application nhắm tới là hai câu hỏi khác nhau. Tài liệu [Orphaned Resources Monitoring](https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/) mô tả mục tiêu phát hiện tài nguyên không thuộc Application.

## 7. Guard không thay thế phân quyền và thiết kế ranh giới

FailOnSharedResource là lựa chọn của Application, không phải một khóa toàn cục ngăn mọi client ghi object. Nó không thay thế Argo CD RBAC, AppProject, Kubernetes authorization hoặc policy tổ chức về nơi được triển khai.

Nếu Application A bật guard nhưng B không bật, đừng suy ra toàn cluster đã có một rào cản đối xứng cho mọi operation của B. Tương tự, request trực tiếp qua Kubernetes hoặc một operator khác không bị biến thành operation Argo CD chỉ vì object có tracking metadata.

Việc phát hiện còn dựa trên thông tin live/tracking và trạng thái hệ thống. Không dùng nó như một cơ chế đặt chỗ nguyên tử để hai Application đồng thời tạo object chưa tồn tại rồi chọn người thắng. Kiểm soát cấu trúc nguồn và quyền triển khai vẫn cần thiết.

Khi nhiều Argo CD instance cùng quản lý một cluster, cấu hình installation ID, tracking và ranh giới quyền theo tài liệu tương ứng. Không mặc định một guard ở instance này cung cấp kiểm tra sở hữu toàn diện cho mọi instance khác.

AppProject có thể giới hạn nguồn, destination và loại resource được triển khai; đây là lớp kiểm soát khác hỗ trợ ranh giới quản lý. Xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

## 8. Dùng chung namespace khác với cùng quản lý một object

Nhiều Application có thể triển khai các object khác nhau vào cùng namespace nếu đó là thiết kế được phép. Hai ConfigMap `a-settings` và `b-settings` không tự trở thành shared resource chỉ vì ở chung namespace.

Tuy nhiên, nếu mỗi Application đều render manifest Namespace cùng tên hoặc cùng một ClusterRole, va chạm đã chuyển tới resource dùng chung. Khác destination namespace không giải quyết tài nguyên cluster-scoped.

Namespace đặc biệt nhạy cảm vì vòng đời của nó có thể ảnh hưởng mọi resource bên trong. Không thêm tracking hoặc chuyển quyền Namespace chỉ để làm một warning biến mất. Cần một nơi quản lý nền tảng và một chính sách vòng đời rõ ràng.

Tương tự, Application chỉ tham chiếu một ConfigMap dùng chung không cần lặp lại manifest của ConfigMap đó nếu nơi khác chịu trách nhiệm tạo nó. Việc tham chiếu là dependency; việc render và apply là trách nhiệm quản lý. Hai điều cần được biểu diễn riêng trong kiến trúc.

Nếu hai ứng dụng cần cấu hình giống nhau nhưng vòng đời độc lập, cân nhắc sinh hai object có tên riêng. Nếu thật sự dùng chung một object, chỉ định một Application sở hữu rồi thiết kế dependency và quyền đọc/sử dụng phù hợp cho các consumer.

## 9. Cách giải quyết khi guard chặn sync

Trước hết xác định xung đột là do lỗi render/tên, lỗi destination, metadata tracking không như dự kiến hay một nhu cầu bàn giao thật.

| Nguyên nhân đã xác minh | Hướng xử lý |
|---|---|
| Tên cố định bị sao chép từ template | Sửa tên và các tham chiếu phụ thuộc trong nguồn |
| Triển khai nhầm namespace/cluster | Sửa destination qua nơi quản lý đúng, đánh giá resource đã tồn tại |
| Hai chart cùng cài một component nền tảng | Tách component về một nơi quản lý, tắt phần trùng ở consumer |
| Tracking bị công cụ khác ghi ngoài ý định | Điều tra tracking method và nguồn ghi, sửa cấu hình có kiểm chứng |
| Chủ đích chuyển quyền Application | Thiết kế một quy trình bàn giao riêng, không chỉ tắt guard |

Không thêm `Force=true`, `Replace=true` hoặc chuyển sang SSA để “giành” resource qua guard. Chúng giải quyết chiến lược apply khác; không tự quyết định Application nào đúng về mặt tổ chức và vòng đời.

Không xóa live object đang dùng chung để Application mới tạo lại, trừ khi đó là một kế hoạch thay thế đã đánh giá dữ liệu và downtime. Cùng tên sau khi tạo lại không đồng nghĩa cùng UID hoặc cùng dữ liệu.

Khi nguyên nhân là tên trùng vô ý, sửa nguồn để mỗi Application tạo đúng object của mình thường cho một kết quả dễ kiểm chứng nhất. Bài lab sử dụng hướng đó và giữ guard bật.

## 10. Bài thực hành: Application B bị chặn khi nhắm vào ConfigMap của A

### Điều kiện chuẩn bị

Dùng hai Application độc lập `owner-a` và `owner-b` trong cùng Argo CD instance, cùng destination cluster và namespace lab `ownership-lab` đã tồn tại. Chúng trỏ tới hai thư mục Git riêng:

- `labs/shared-owner/a`
- `labs/shared-owner/b`

Hai Application dùng đồng bộ thủ công, không có hooks, không tự retry, không automated prune/self-heal và không quản lý Namespace. Cả hai được phép quản lý ConfigMap trong namespace lab.

Context `lab-argocd` và `lab-cluster` là tên minh họa cần thay bằng giá trị thật. Lab có thao tác tạo object và một operation cố ý bị từ chối, chỉ dùng dữ liệu chuỗi không quan trọng.

Trước khi bắt đầu, xác nhận `shared-settings` chưa tồn tại hoặc thuộc đúng lượt lab đã biết. Nếu object đã có ở môi trường dùng chung, chọn tên lab mới nhất quán thay vì chiếm quyền hay xóa nó.

### Bước 1: bật guard trên cả hai Application

Qua nơi quản lý mỗi Application, thêm:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
    retry:
      limit: 0
```

Giữ automated sync tắt theo cấu hình đang dùng. Đoạn này không chứa toàn bộ Application và không được thay thế các field source/destination hiện có. `limit: 0` giúp một lượt thử lỗi không bị lặp tự động trong lab.

Đọc lại YAML của từng Application để xác nhận option và policy thực tế:

```sh
argocd app get owner-a --argocd-context lab-argocd -o yaml
argocd app get owner-b --argocd-context lab-argocd -o yaml
```

Nếu Application được sinh từ nguồn quản lý khác, hoàn tất cấu hình ở nguồn đó trước khi thử. Không để một controller phía trên tự bật automation giữa bài.

### Bước 2: Application A tạo resource trước

Trong thư mục A, tạo `settings.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-settings
  namespace: ownership-lab
data:
  declaredBy: owner-a
  message: value-from-a
```

Commit/push, ghi lại revision A. Xem target manifests, destination và diff rồi sync đúng Application A:

```sh
argocd app get owner-a --argocd-context lab-argocd --refresh
argocd app manifests owner-a --argocd-context lab-argocd
argocd app diff owner-a --argocd-context lab-argocd
argocd app sync owner-a --argocd-context lab-argocd
argocd app get owner-a --argocd-context lab-argocd --show-operation
```

Xác nhận operation thành công. Đọc live ConfigMap và ghi lại UID, data cùng tracking metadata:

```sh
kubectl --context lab-cluster -n ownership-lab get configmap shared-settings -o yaml
```

Bằng chứng nền cần cho thấy object chứa dữ liệu A và được Argo CD nhận diện gắn với Application A theo tracking method thật của lab.

### Bước 3: Application B render cùng danh tính

Trong thư mục B, tạo `settings.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-settings
  namespace: ownership-lab
data:
  declaredBy: owner-b
  message: value-from-b
```

Commit/push, ghi lại revision B. Nội dung khác giúp dễ quan sát việc B có thực sự ghi đè hay không; bản thân vấn đề ownership không chỉ xuất hiện khi data khác.

Refresh và xem B:

```sh
argocd app get owner-b --argocd-context lab-argocd --refresh
argocd app manifests owner-b --argocd-context lab-argocd
argocd app get owner-b --argocd-context lab-argocd -o yaml
```

Kiểm tra điều kiện/cảnh báo shared liên quan đúng ConfigMap của A. Nếu chưa xuất hiện, xác minh destination và tracking, chờ/cập nhật quan sát theo cơ chế môi trường; không xóa metadata để ép tình huống.

### Bước 4: thử sync B và đọc lỗi thật

Sau khi đã xác nhận option của B và warning tương ứng:

```sh
argocd app sync owner-b --argocd-context lab-argocd
argocd app get owner-b --argocd-context lab-argocd --show-operation
argocd app get owner-b --argocd-context lab-argocd -o yaml
```

Lệnh sync dự kiến báo lỗi trong lượt lab. Không đặt nó trong một script vốn tự thử lại không giới hạn hoặc tự xóa môi trường khi gặp mã thoát khác không.

Kỳ vọng operation B thất bại vì shared resource. Đọc message để phân biệt với lỗi repository, quyền Kubernetes hoặc schema; chỉ có kết quả Failed chưa đủ chứng minh guard đã hoạt động.

### Bước 5: kiểm tra A không bị B ghi đè

```sh
kubectl --context lab-cluster -n ownership-lab get configmap shared-settings -o yaml
argocd app get owner-a --argocd-context lab-argocd --refresh
```

Đối chiếu UID, data và tracking với trạng thái nền. Trong điều kiện lab đã kiểm soát, object cần vẫn là ConfigMap của A với dữ liệu A. Nếu data/tracking đã đổi, điều tra operation của cả hai Application và tác nhân khác trước khi tiếp tục.

Không mở rộng kết luận thành “Application B chưa bao giờ có thể tác động bất kỳ object nào”. Guard đang được kiểm chứng cho lần operation và trạng thái phát hiện cụ thể của bài; các thao tác cũ hoặc tác nhân khác vẫn cần được xem riêng.

## 11. Sửa nguyên nhân bằng tên resource riêng và giữ guard

Bài này không có nhu cầu dùng chung ConfigMap thật. Sửa manifest trong thư mục B thành:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: owner-b-settings
  namespace: ownership-lab
data:
  declaredBy: owner-b
  message: value-from-b
```

Nếu có consumer tham chiếu tên cũ, cập nhật tham chiếu đó trong cùng thiết kế thay đổi. Lab chỉ có ConfigMap nên không cần Deployment hoặc Service phụ thuộc.

Commit/push revision C, giữ `FailOnSharedResource=true`, refresh và xem target B. Xác nhận B không còn khai báo `shared-settings`, rồi sync lại khi operation lỗi trước đã kết thúc:

```sh
argocd app get owner-b --argocd-context lab-argocd --refresh
argocd app manifests owner-b --argocd-context lab-argocd
argocd app sync owner-b --argocd-context lab-argocd
argocd app get owner-b --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n ownership-lab get configmap shared-settings owner-b-settings -o yaml
```

Kỳ vọng B tạo được object riêng, A tiếp tục có object cũ với dữ liệu/tracking của A. Cảnh báo shared của B cần được cập nhật phù hợp sau reconcile. Không tự xóa status conditions để làm màn hình hết cảnh báo.

| Đối tượng | Application quản lý sau khi sửa |
|---|---|
| `ConfigMap/ownership-lab/shared-settings` | A |
| `ConfigMap/ownership-lab/owner-b-settings` | B |

Kết quả cho thấy hai Application có thể dùng chung namespace mà không tranh cùng object. Bài không cần tắt guard, sửa tracking trực tiếp hoặc phát operation prune để giải quyết lỗi tên trùng.

## 12. Nếu dữ liệu giống nhau thì vẫn cần một chủ sở hữu rõ

Có thể mở một lượt đọc hiểu bằng cách cho B khai báo cùng data với A, nhưng không cần thực hiện takeover để chứng minh. Nội dung bằng nhau chỉ giảm chênh lệch giá trị tại thời điểm đó; không giải quyết câu hỏi ai được đổi hoặc xóa resource sau này.

Ví dụ, hôm nay cả hai cùng yêu cầu một giá trị, ngày mai A bỏ manifest còn B vẫn cần. Nếu quan hệ sở hữu không rõ, một thao tác prune hoặc đổi cấu hình có thể tạo tác động không như đội còn lại dự kiến.

Nếu resource là thành phần dùng chung thực sự, chọn một Application nền tảng làm owner. Các Application consumer chỉ khai báo dependency/tham chiếu cần thiết. Nơi sở hữu phải có quy trình phát hành, tương thích và vòng đời phù hợp với tất cả consumer.

Nếu hai consumer cần thay đổi độc lập, hai resource riêng có thể phù hợp hơn dù dữ liệu khởi đầu giống nhau. Ranh giới quản lý cần phản ánh vòng đời thay đổi, không chỉ cố gắng tránh warning bằng một tên khác.

## 13. Bàn giao quyền quản lý là một thay đổi riêng

Khi thật sự cần chuyển resource từ Application A sang B, lập kế hoạch ngoài lượt lab xung đột này. Những câu hỏi bắt buộc gồm:

1. A có còn operation, retry hoặc automation có thể ghi/prune object không?
2. Nguồn khai báo nào của A sẽ được cập nhật và policy giữ object trong giai đoạn bàn giao là gì?
3. B sẽ dùng manifest/strategy nào, và field/data nào cần bảo toàn?
4. Tracking được chuyển theo quy trình đã kiểm thử của đúng phiên bản bằng cách nào?
5. Khi nào có thể xác nhận A đã ngừng quản lý, B đã nhận đúng và object không bị tái tạo ngoài ý định?
6. Có consumer, dữ liệu hoặc finalizer nào chịu tác động không?

Chỉ xóa file khỏi A không đồng nghĩa quyền sở hữu tự biến mất: object live có thể vẫn mang tracking của A hoặc trở thành ứng viên prune. Chỉ thêm manifest vào B cũng chưa tạo một bàn giao hợp lệ khi guard vẫn nhận diện owner cũ.

Không đưa ra một lệnh gỡ tracking hoặc tắt guard dùng chung cho mọi resource. Cách chuyển phải được thử nghiệm với vòng đời object, tracking method, automation và dữ liệu của môi trường. Trong giai đoạn chuyển, bảo đảm không có hai vòng đồng bộ cùng khẳng định trách nhiệm ngoài kế hoạch.

Sau bàn giao, kiểm tra UID khi cần giữ object, dữ liệu, tracking, manifest đích của cả hai phía và khả năng phát hành lần tiếp theo. Đừng chỉ xem operation B thành công rồi xóa Application A có cascade mà chưa đánh giá tài nguyên còn lại.

## 14. Chẩn đoán khi guard không cho kết quả mong đợi

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Option có trong Git nhưng operation vẫn ghi | Live Application, nguồn quản lý phía trên, sync options của operation và phiên bản |
| Hai Application có warning nhưng chưa chặn | Guard có bật ở Application đang sync không, dữ liệu conditions đã được cập nhật chưa? |
| Không thấy warning dù tên giống nhau | Cluster, group/kind, namespace thật, tracking và installation boundaries |
| Warning chỉ ra owner bất ngờ | Metadata bị chart/operator/công cụ khác ghi, tên Application cũ hoặc cấu hình tracking khác dự kiến |
| Sync B Failed vì lý do khác | Đọc message cụ thể, không gộp forbidden/render/schema thành lỗi shared |
| Bỏ khai báo trùng mà warning còn | Xem revision đang được nhận, target render, conditions và reconcile; không sửa status thủ công |
| Thay đổi liên tục giữa A và B | Dừng chuỗi operation ngoài ý định, đọc trạng thái hiện tại và giải quyết nguồn quản lý chồng lấn |

Khi đang có thay đổi qua lại, thu thập revision/operation/timestamp trước khi chạy thêm thao tác. Tắt auto-sync của một phía cần được thực hiện đúng nơi quản lý; nó không tự hủy một operation đã chạy hoặc hoàn tác dữ liệu bị ghi trước đó.

Nếu nghi tracking sai, giữ bằng chứng metadata và kiểm tra cấu hình hệ thống cùng những công cụ sử dụng label. Đổi tracking method toàn instance chỉ để giải quyết một resource cần được đánh giá rộng hơn phạm vi Application; bài này không yêu cầu thao tác đó.

Biên bản kết quả nên ghi resource đầy đủ, Application được nhận diện là owner, nguồn bị trùng, option thực tế, kết quả operation và cách sửa ranh giới. Một dòng “đã bỏ warning” không cho biết resource đã được giữ, chuyển quyền hay bị tạo lại.

## 15. Câu hỏi tự kiểm tra

1. Hai Application có tên khác nhau và cùng namespace có thể tạo cùng ConfigMap không?
2. Điều gì phân biệt cùng namespace với cùng quản lý một object?
3. `FailOnSharedResource` cần được cấu hình ở Application nào để kiểm tra operation đang gửi?
4. `SharedResourceWarning` khác gì `RepeatedResourceWarning` của nhiều source trong một Application?
5. Vì sao managedFields không phải danh sách owner Application Argo CD?
6. Nếu A bật guard nhưng B không bật, có thể kết luận toàn cluster đã có khóa sở hữu chung không?
7. Vì sao xóa tracking metadata hoặc thêm Force/Replace không phải cách sửa mặc định?
8. Trong lab, bằng chứng nào xác nhận B bị chặn và A chưa bị ghi đè?
9. Trước khi chuyển resource từ A sang B, vì sao phải kiểm tra cả auto-sync và prune của A?

Tùy chọn này hữu ích nhất khi nó biến một va chạm thành tín hiệu buộc người vận hành làm rõ ranh giới quản lý. Kết quả cần đạt là một resource có nơi chịu trách nhiệm rõ ràng, nguồn khai báo phù hợp và vòng đời có thể kiểm chứng ở các lần triển khai tiếp theo.