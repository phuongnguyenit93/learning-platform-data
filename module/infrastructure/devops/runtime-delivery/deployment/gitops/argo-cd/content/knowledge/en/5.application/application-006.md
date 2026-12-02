# Thiết lập syncPolicy và các tùy chọn đồng bộ

`syncPolicy` xác định cách Application thực thi việc đối soát: có tự bắt đầu sync không, có tự sửa drift không, có tự xóa tài nguyên đã bỏ khỏi nguồn không và thử lại lỗi theo cách nào. `syncOptions` điều chỉnh các chi tiết như cách apply, tạo namespace hoặc xử lý trường được bỏ qua khi diff.

Cần chọn các thiết lập theo hành vi mong muốn của ứng dụng. Một danh sách dài tùy chọn không tự làm triển khai đáng tin cậy hơn; mỗi tùy chọn phải giải quyết một nhu cầu cụ thể và có cách xác minh.

Bài học thuộc chương **Application**. Sau bài học, bạn có thể:

- Phân biệt chính sách tự động với tùy chọn của một lần đồng bộ.
- Khai báo manual/auto-sync, prune, self-heal và allowEmpty.
- Thiết lập retry có giới hạn.
- Chọn syncOptions phù hợp với nguồn, tài nguyên và quyền sở hữu.
- Nhận diện các tổ hợp có thể xóa hoặc tạo lại tài nguyên.
- Thay đổi chính sách qua đúng nguồn quản lý và kiểm tra kết quả.

## 1. Chia quyết định thành ba nhóm

| Nhóm quyết định | Ví dụ | Câu hỏi |
|---|---|---|
| Khi nào tự thực thi? | `automated.enabled` | Có cần người hoặc hệ thống khác phát lệnh không? |
| Tự xử lý loại chênh lệch nào? | `prune`, `selfHeal`, `allowEmpty` | Có tự xóa, sửa live hoặc chấp nhận tập desired rỗng không? |
| Thực thi bằng cách nào? | `retry`, `syncOptions` | Chờ/thử lại ra sao, apply/xóa/tạo namespace thế nào? |

Những thiết lập này không thay quyền Git, Argo CD RBAC, AppProject, Kubernetes RBAC hoặc admission.

Ví dụ, bật CreateNamespace không tự cấp quyền tạo Namespace. Bật auto-sync không có nghĩa một manifest không hợp lệ sẽ được Kubernetes chấp nhận.

### Vị trí trong Application

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
    retry:
      limit: 3
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 1m
    syncOptions:
      - CreateNamespace=true
~~~

Đây là trích đoạn minh họa, không phải cấu hình mặc định bắt buộc. Cần kiểm tra CRD và phiên bản Argo CD đang dùng có hỗ trợ các trường/tùy chọn đã chọn.

## 2. Manual sync vẫn quan sát trạng thái

Một Application không bật automated sync vẫn có thể được Argo CD lấy nguồn, render, so sánh và báo OutOfSync. Điểm khác là việc áp dụng cần một yêu cầu sync phù hợp.

Ví dụ:

~~~yaml
spec:
  syncPolicy: {}
~~~

Hoặc có thể giữ những tùy chọn cần dùng khi thao tác manual:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
~~~

Có syncOptions không tự làm auto-sync được bật.

### Khi manual có ích

- Lần tạo Application đầu tiên cần đọc diff trước.
- Một môi trường có quy trình phê duyệt trước khi áp dụng.
- Nhóm đang chuyển quyền quản lý tài nguyên.
- Bài thực hành cần quan sát drift mà chưa tự hòa giải.

Manual không tự là cơ chế review nội dung. Người gọi vẫn phải biết revision sẽ dùng, các tài nguyên có thể xóa và cách thực thi của sync.

## 3. Bật và tắt auto-sync

Khai báo rõ:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
~~~

Khi điều kiện đáp ứng, Argo CD có thể bắt đầu sync dựa trên kết quả so sánh mà không cần CI gọi API triển khai.

Một cách biểu diễn cũng gặp trong cấu hình là:

~~~yaml
spec:
  syncPolicy:
    automated: {}
~~~

Trong các phiên bản hỗ trợ trường enabled, việc để enabled null/không đặt dưới automated có ý nghĩa được mô tả trong API hiện hành; nó không nên được hiểu là “chắc chắn tắt”. Muốn biểu đạt tắt rõ ràng trên phiên bản hỗ trợ:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: false
      prune: true
      selfHeal: true
~~~

Dù prune và selfHeal còn được lưu, auto-sync bị vô hiệu hóa khi enabled là false. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

### Tắt auto-sync không phải hủy mọi công việc

Cần xem riêng operation đang chạy. Một thay đổi chính sách cho các quyết định tự động không nên được dùng như giả định rằng mọi thao tác đã bắt đầu đều dừng ngay.

Người có quyền manual sync vẫn có thể yêu cầu thao tác trong phạm vi policy và điều kiện cho phép. Nếu muốn khóa thay đổi trong một thời gian, cần thiết kế quyền và các cơ chế vận hành phù hợp.

### Auto-sync không phải mỗi commit một rollout

Controller hướng tới trạng thái có hiệu lực được theo dõi. Nhiều commit gần nhau có thể được quan sát khi branch đã đi tới revision mới hơn, và một commit không đổi manifest có thể không tạo rollout.

Quy trình cần đảm bảo mọi phiên bản trung gian đều qua kiểm tra phải có điều phối phát hành riêng.

## 4. prune: xử lý tài nguyên không còn trong nguồn

`prune` liên quan tài nguyên thuộc phạm vi quản lý nhưng không còn trong đầu ra mong muốn.

Ví dụ bật tự xóa:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
~~~

Nếu một Service được bỏ khỏi nguồn, sync có thể xử lý xóa Service theo policy cùng các giới hạn liên quan.

### Khi prune tắt

Application có thể tiếp tục báo chênh lệch vì tài nguyên cũ vẫn tồn tại. Đây không tự là lỗi apply; hệ thống đang giữ lại phần chưa được phép tự xóa.

`automated.prune: false` là quyết định về tự động pruning. Một thao tác manual có thể chọn prune nếu quyền và các chính sách tài nguyên cho phép.

### Trước khi bật prune

Cần biết:

- Những tài nguyên nào thực sự do Application quản lý.
- Có namespace hoặc tài nguyên dùng chung không.
- Đổi tên có tạo đối tượng mới và để lại đối tượng cũ không.
- Dữ liệu bền vững có chính sách giữ riêng không.
- Ai phê duyệt việc loại bỏ tài nguyên.
- Có annotation giữ hoặc yêu cầu xác nhận xóa không.

Không bật prune chỉ để ô OutOfSync đổi màu khi chưa hiểu tài nguyên đang chờ xóa.

## 5. selfHeal: sửa drift của live state

Ví dụ:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
~~~

Nếu Git khai báo một replica nhưng live Deployment bị scale thành hai, self-heal có thể đưa trường được quản lý trở về trạng thái mong muốn.

### Điều cần phối hợp

- Trường đó có bị bỏ qua khi diff không?
- Có HPA hoặc operator là chủ thể hợp lệ khác không?
- Người trực có quy trình can thiệp khi sự cố không?
- Nguồn cấu hình lâu dài đã chứa quyết định cần giữ chưa?

Self-heal thực thi cấu hình được chọn, không tự đánh giá một sửa tay có ý nghĩa nghiệp vụ tốt hơn.

### Không bật self-heal cũng không bảo đảm sửa tay được giữ

Một manual sync hoặc một lần sync vì nguồn thay đổi vẫn có thể áp dụng lại trường đó. Với nhiều nguồn, thay đổi ở một nguồn khác cũng có thể dẫn tới lần auto-sync mới.

Vì vậy, muốn thay đổi lâu dài phải sửa đúng nguồn quản lý hoặc thiết kế lại quyền sở hữu trường, thay vì dựa vào việc drift chưa bị hoàn nguyên.

## 6. allowEmpty: ý định chấp nhận tập tài nguyên rỗng

Khi auto-prune hoạt động, Argo CD có cơ chế bảo vệ liên quan đầu ra mong muốn rỗng. `allowEmpty` điều chỉnh trường hợp muốn cho phép Application đi tới không còn tài nguyên mong muốn:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
      allowEmpty: true
~~~

Chỉ dùng khi “không còn tài nguyên” là một trạng thái hợp lệ đã được thiết kế, chẳng hạn vòng đời một môi trường tạm.

### Bảo vệ rỗng không phải bảo vệ mọi trường hợp xóa

Nó không thay:

- Review từng tài nguyên bị bỏ.
- Bảo vệ namespace hoặc dữ liệu.
- Kiểm tra path/revision đúng.
- Chính sách giữ tài nguyên quan trọng.

Một nguồn bị sửa sai nhưng vẫn render ra vài tài nguyên không phải cùng trường hợp tập đầu ra hoàn toàn rỗng.

### Ba quyết định độc lập

| Thiết lập | Ý nghĩa |
|---|---|
| Auto-sync | Có tự bắt đầu thực thi khi điều kiện đáp ứng không |
| Prune | Có tự xử lý tài nguyên bị bỏ khỏi nguồn không |
| AllowEmpty | Có chấp nhận trường hợp đầu ra rỗng trong luồng liên quan không |

Không dùng một cờ để suy ra toàn bộ hành vi của hai cờ còn lại.

## 7. retry: thử lại lỗi có giới hạn

Ví dụ:

~~~yaml
spec:
  syncPolicy:
    retry:
      limit: 3
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 1m
~~~

Ý định là giới hạn số lần thử lại và tăng khoảng chờ theo backoff, với mức trần giữa các lần. `maxDuration` không nên bị hiểu là timeout tổng cho toàn bộ rollout.

Retry của sync khác với:

- Container restart policy của Kubernetes.
- Deployment controller tiếp tục tạo Pod.
- Lịch kiểm tra repository.
- Self-heal cho drift.
- Một yêu cầu sync mới từ người dùng.

### Retry không sửa đầu vào sai

Image không tồn tại, field bất biến bị thay hoặc thiếu quyền lâu dài thường cần sửa nguyên nhân. Lặp vô hạn có thể làm khó quan sát lỗi và tạo tải mà không có cơ hội thành công.

Ngược lại, một dependency tạm thời chưa sẵn sàng có thể phù hợp với retry hữu hạn.

### Refresh nguồn khi đang retry

Nếu môi trường cần xét revision mới xuất hiện trong quá trình retry, có tùy chọn tương ứng:

~~~yaml
spec:
  syncPolicy:
    retry:
      refresh: true
~~~

Cần đánh giá điều này với quy trình phát hành: công việc đang thử lại có thể chuyển sang đầu vào mới được phát hiện thay vì tiếp tục chỉ theo revision ban đầu.

Cấu trúc retry, limit và backoff được mô tả trong tham chiếu Application. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/)

### Không nhầm retry với tái kích hoạt auto-sync

Argo CD có quy tắc theo revision và tham số đối với auto-sync. Việc một operation đã thất bại không có nghĩa vòng đối soát sẽ tự tạo vô hạn các operation mới cho cùng đầu vào. Cần đọc trạng thái thao tác và chính sách retry có hiệu lực.

## 8. syncOptions được khai báo ở đâu?

Ở cấp Application:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
      - FailOnSharedResource=true
~~~

Ở cấp một tài nguyên, với các tùy chọn hỗ trợ:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
~~~

Nhiều tùy chọn trong annotation dùng chuỗi phân cách bằng dấu phẩy:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
~~~

Không phải mọi tùy chọn có cùng phạm vi hoặc quy tắc kết hợp. Cần xem tài liệu đúng phiên bản cho từng loại.

### Bắt đầu từ nhu cầu

Ví dụ:

| Nhu cầu | Tùy chọn cần xem |
|---|---|
| Tạo namespace destination nếu chưa có | `CreateNamespace=true` |
| Hạn chế tranh quản lý giữa Application | `FailOnSharedResource=true` |
| Tôn trọng một số trường được ignore khi sync | `RespectIgnoreDifferences=true` |
| Dùng Server-Side Apply | `ServerSideApply=true` |
| Chờ phần apply/health trước khi prune | `PruneLast=true` |
| Giảm apply không cần thiết | `ApplyOutOfSyncOnly=true` |
| Giữ một tài nguyên khỏi prune | `Prune=false` |
| Giữ khi xóa Application theo cơ chế tương ứng | `Delete=false` |

Bảng là chỉ dẫn đọc, không phải danh sách nên bật cùng lúc.

## 9. Tạo namespace và bảo vệ quyền sở hữu

### CreateNamespace

~~~yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
~~~

Tùy chọn nhắm namespace trong destination, không phải namespace chứa đối tượng Application và không tự tạo mọi namespace xuất hiện trong manifest.

Cần xem:

- Namespace do ứng dụng hay nền tảng sở hữu.
- Controller có đủ quyền không.
- Metadata namespace có được cơ chế khác quản lý không.
- Đầu ra tài nguyên có namespace nhất quán không.

Nếu namespace đã được nền tảng chuẩn bị, Application không nhất thiết cần tùy chọn tạo.

### FailOnSharedResource

Tùy chọn này giúp dừng sync khi phát hiện tài nguyên đã được một Application khác quản lý theo cơ chế tracking liên quan.

Nó không thay kế hoạch chuyển chủ sở hữu và không phải chứng nhận rằng mọi tài nguyên trong cluster đều không bị automation khác tác động.

Nếu một tài nguyên được chia sẻ có chủ đích, cần thiết kế một chủ thể quản lý rõ thay vì để hai Application liên tục ghi cùng đối tượng.

## 10. Apply, Server-Side Apply, Replace và Force

### Apply thông thường

Argo CD mặc định có cơ chế apply theo cấu hình và phiên bản của hệ thống. Nó không có nghĩa mọi resource đều được xóa rồi tạo lại.

### ServerSideApply

Có thể chọn:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
~~~

Cần đánh giá field ownership, lịch sử apply và các manager hiện có khi chuyển phương thức. Tài nguyên có CRD lớn hoặc có yêu cầu quản lý trường có thể cần mô hình phù hợp này.

Server-Side Apply của Kubernetes có cơ chế theo dõi manager và xung đột trường; việc chuyển quyền quản lý cần được hiểu cùng hành vi Argo CD sử dụng. [Kubernetes Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)

### Replace

`Replace=true` chuyển cách thực thi sang replace/create theo trường hợp. Nó có thể gây tạo lại tài nguyên hoặc gián đoạn.

Không thêm Replace toàn Application chỉ vì một tài nguyên gặp lỗi field bất biến. Đầu tiên cần xác định điều gì đổi, vì sao bất biến và cách chuyển đổi phù hợp.

### Force

Một tổ hợp ở tài nguyên có thể là:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Force=true,Replace=true
~~~

Tổ hợp này có ý nghĩa xóa/tạo lại trong các trường hợp được hỗ trợ. Phù hợp hay không phụ thuộc vòng đời tài nguyên; không dùng như tùy chọn “sync mạnh hơn” cho mọi lỗi.

Các tùy chọn có tương tác và độ ưu tiên, chẳng hạn Replace có thể ưu tiên hơn ServerSideApply. Đọc đúng hướng dẫn thay vì bật đồng thời rồi đoán kết quả. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

### Tiêu chí trước khi đổi phương thức

- Tài nguyên có dữ liệu hoặc endpoint cần giữ không?
- Có field manager khác đang quản lý phần hợp lệ không?
- Cách thay thế có đổi UID hoặc gây mất trạng thái không?
- Diff nhỏ có đang che một hành động xóa/tạo lớn không?
- Có thể thử trên môi trường đại diện trước không?

## 11. Diff và sync cần thống nhất về trường bỏ qua

Ví dụ HPA quản lý replica, còn GitOps quản lý Pod template. Cấu hình ignore có thể được giới hạn:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders
      namespace: orders-dev
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
~~~

`ignoreDifferences` điều chỉnh việc so sánh. `RespectIgnoreDifferences=true` liên quan cách tôn trọng cấu hình đó ở bước sync cho tài nguyên đã tồn tại; lần tạo đầu chưa có live state vẫn cần đầu vào tạo phù hợp.

Việc bỏ qua một trường phải dựa trên chủ thể sở hữu hợp lệ. Không bỏ qua toàn bộ Deployment chỉ để hết OutOfSync.

Tài liệu diff mô tả cách giới hạn khác biệt theo tài nguyên, JSON pointer và các cơ chế khác. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

Cần kiểm tra cả initial creation, cập nhật image và HPA thay replica để biết ranh giới hoạt động như dự kiến.

## 12. Prune, thứ tự xóa và xóa Application

Đây là những tình huống khác nhau:

| Tình huống | Cấu hình cần đánh giá |
|---|---|
| Tài nguyên bị bỏ khỏi nguồn | Prune cùng các ngoại lệ |
| Chờ các phần khác đạt điều kiện rồi prune | PruneLast |
| Cách xử lý tài nguyên phụ thuộc khi xóa | PrunePropagationPolicy |
| Xóa chính Application và xử lý tài nguyên con | Finalizer, Delete và chính sách liên quan |
| Dữ liệu nằm trong volume hoặc hệ thống ngoài | Kế hoạch dữ liệu riêng |

### PruneLast

`PruneLast=true` giúp chuyển việc prune tới một wave cuối theo điều kiện của cơ chế sync. Nó không thay mọi dependency nghiệp vụ và không có tác dụng xóa nếu việc prune chưa được cho phép.

### PrunePropagationPolicy

Giá trị như foreground, background hoặc orphan liên quan cách Kubernetes xử lý phụ thuộc khi xóa. Chọn theo thiết kế vòng đời; để lại tài nguyên phụ thuộc không có nghĩa chúng đã được chuyển quyền quản lý an toàn.

Kubernetes mô tả quan hệ sở hữu và garbage collection cho những trường hợp này. [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/)

### Giữ hoặc yêu cầu xác nhận theo tài nguyên

Một tài nguyên có thể được cấu hình để giữ khỏi prune, giữ khi xóa Application hoặc yêu cầu xác nhận trong những tình huống được hỗ trợ.

`Prune=false` và `Delete=false` giải quyết hai hoàn cảnh khác nhau. Không suy ra một cờ sẽ bảo vệ mọi đường xóa, controller hoặc dữ liệu bên ngoài.

## 13. Tối ưu phạm vi apply và xử lý validation

### ApplyOutOfSyncOnly

`ApplyOutOfSyncOnly=true` hướng việc apply tới các tài nguyên OutOfSync thay vì luôn apply mọi đối tượng của Application. Có thể hữu ích với tập tài nguyên lớn.

Nó không nên bị đồng nhất với việc người dùng chọn vài resource để selective sync. Tài liệu selective sync có giới hạn riêng về hook và lịch sử thao tác. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

Khi ứng dụng có hook hoặc kiểm tra phụ thuộc, xác minh hành vi của đúng phiên bản trước khi tối ưu.

### Validate=false

Chỉ dùng khi loại tài nguyên hoặc workflow thực sự cần thay đổi bước validation tương ứng. Nó không sửa YAML sai hoặc bỏ qua mọi admission policy của Kubernetes.

### SkipDryRunOnMissingResource

Tùy chọn này liên quan dry-run khi loại custom resource chưa có ở cluster. Nó không cài CRD thay bạn và không bảo đảm apply sau đó sẽ thành công.

Cần biết schema sẽ được thành phần nào đăng ký, lúc nào và theo thứ tự nào. Với CRD nằm trong cùng nguồn hoặc do operator sinh, thiết kế thứ tự phải phù hợp.

Không thêm cả hai tùy chọn để che một đường dẫn, API version hoặc manifest đang sai.

## 14. Ví dụ chính sách dev có chủ đích

Một Application dev có thể dùng:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/platform/orders-runtime.git
    targetRevision: main
    path: apps/orders/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
    retry:
      limit: 3
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 1m
    syncOptions:
      - CreateNamespace=true
~~~

Địa chỉ là minh họa. Ví dụ giả định nguồn, project và quyền đáp ứng việc triển khai cùng tạo namespace nếu cần.

Ý định:

- Tự cập nhật khi thay đổi nguồn được chấp thuận.
- Tự hòa giải drift trong phạm vi được quản lý.
- Giữ riêng quyết định tự xóa tài nguyên.
- Không cho phép tập desired rỗng trong luồng bảo vệ tương ứng.
- Có retry hữu hạn cho lỗi có khả năng tạm thời.
- Hỗ trợ namespace destination theo mô hình được chọn.

Đây là một phương án để thảo luận, không phải cấu hình production áp dụng chung. Một môi trường khác có thể dùng manual sync hoặc auto-prune sau khi quy trình xóa đã được thiết kế.

## 15. Thay đổi chính sách qua đúng nguồn quản lý

Trước khi sửa, xác định Application do ai quản lý:

| Nguồn | Nơi cần cập nhật lâu dài |
|---|---|
| Application độc lập được quản trị trực tiếp | Quy trình quản lý Application đã thống nhất |
| Application được lưu và đối soát từ Git | Manifest trong nguồn quản lý |
| ApplicationSet sinh Application | Template/dữ liệu và cơ chế kiểm soát thay đổi phù hợp |
| Application cha quản lý | Đầu vào của tầng quản lý đó |

Sửa trực tiếp policy ở đối tượng con có thể bị nguồn tầng trên đưa về giá trị cũ. ApplicationSet có cơ chế kiểm soát cập nhật và ngoại lệ riêng; phải thiết kế thay đổi tạm thời theo mô hình đang sử dụng. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)

### Những lớp còn ảnh hưởng

Auto-sync bật nhưng chưa chạy có thể liên quan sync window, lỗi nguồn, quyền, operation hoặc điều kiện khác. Cửa sổ sync của project tác động việc cho phép/chặn theo lịch và các lựa chọn cấu hình. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

Không bật thêm retry hoặc Force trước khi đọc lý do thật.

### Khôi phục chính sách và rollback

Quay về cấu hình nguồn đã chấp thuận thường cần một thay đổi Git rõ ràng. Cơ chế rollback lịch sử có các điều kiện riêng khi auto-sync bật; không nên coi rollback là hành vi tự động mặc định khi workload Degraded.

Kế hoạch khôi phục phải xét dữ liệu và tính tương thích, không chỉ image hoặc sync status.

## 16. Xác minh chính sách bằng hành vi

Quan sát cấu hình và trạng thái:

~~~powershell
argocd app get orders-dev --show-operation
argocd app get orders-dev -o json
argocd app diff orders-dev
~~~

Trong namespace dev riêng, lập bảng thử nghiệm:

| Thay đổi thực hành | Điều cần quan sát |
|---|---|
| Commit sửa ConfigMap vô hại | Manual chờ hay auto-sync áp dụng theo thiết kế |
| Sửa replica trực tiếp khi không có HPA | Self-heal có hoạt động và field có được quản lý không |
| Bỏ một ConfigMap thử nghiệm khỏi nguồn | Prune xử lý đúng quyết định đã chọn |
| Nguồn tạm thời lỗi trong môi trường thử | Retry và backoff có giới hạn phù hợp |
| Có tài nguyên do Application khác sở hữu | Kiểm tra phát hiện/chặn nếu đã chọn cơ chế đó |
| Namespace chưa tồn tại trong sandbox | Cách chuẩn bị namespace có đúng mô hình không |

Không cần tạo tình huống xóa toàn bộ workload thật để kiểm tra allowEmpty. Có thể dùng Application tạm chỉ chứa tài nguyên không có dữ liệu và kế hoạch dọn rõ ràng.

Sau mỗi bước, đối chiếu cả desired, live, operation và kết quả phục vụ. Dọn các thay đổi thử nghiệm cùng chính sách tạm.

## 17. Bản ghi quyết định cho syncPolicy

~~~text
Application và môi trường:
Nguồn quản lý Application:
Người sở hữu:

Auto-sync:
Lý do:
Prune:
Quy trình chấp thuận xóa:
Self-heal:
Cách can thiệp khẩn cấp:
AllowEmpty:
Trường hợp hợp lệ nếu bật:

Retry limit và backoff:
Lỗi dự kiến có thể thử lại:
SyncOptions:
Lý do từng tùy chọn:
Ngoại lệ ở cấp tài nguyên:

Sync windows/quyền liên quan:
Các kiểm tra đã làm:
Điều kiện khôi phục:
~~~

Bản ghi hoàn tất khi từng giá trị có lý do và kết quả kiểm tra cụ thể. Một chính sách dễ vận hành là chính sách giúp nhóm dự đoán được điều gì sẽ tự xảy ra, điều gì cần quyết định riêng và cách quan sát khi kết quả khác kỳ vọng.
