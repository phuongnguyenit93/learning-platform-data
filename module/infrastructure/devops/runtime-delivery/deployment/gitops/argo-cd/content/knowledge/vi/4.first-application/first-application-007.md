# Tạo sai lệch trực tiếp trong cluster và quan sát đối chiếu

Một trong những giá trị của Argo CD là phát hiện live state lệch khỏi trạng thái mong muốn. Để hiểu hành vi này, có thể chủ động tạo một thay đổi nhỏ trong môi trường thực hành rồi quan sát hệ thống so sánh, báo trạng thái và hòa giải.

Bài học thuộc chương **Ứng dụng đầu tiên**. Bài thực hành dùng thao tác tăng replica của Deployment từ một lên hai, giữ Git không đổi. Thay đổi có phạm vi rõ, dễ đọc diff và có đường đưa về baseline.

Sau bài học, bạn có thể:

- Tạo drift có kiểm soát trên một tài nguyên được Argo CD quản lý.
- Phân biệt thay đổi spec trong cluster với thay đổi trạng thái runtime.
- Quan sát revision, sync status, health và cây tài nguyên.
- Giải thích khác biệt giữa manual sync, auto-sync và self-heal.
- Khôi phục trạng thái thực hành hoặc đưa quyết định lâu dài về Git.
- Nhận diện các controller và quy tắc diff làm kết quả khác dự kiến.

## 1. Drift trong bài này là gì?

Giả sử Git khai báo:

~~~yaml
spec:
  replicas: 1
~~~

Deployment trong Kubernetes cũng đang có một replica. Sau đó người học chạy kubectl để đặt replica thành hai mà không sửa Git.

~~~text
Git mong muốn: Deployment/hello có 1 replica
Live spec:     Deployment/hello có 2 replica
Git revision:  không đổi
~~~

Đây là chênh lệch của trường cấu hình đang được quản lý, không phải một commit phát hành mới.

Argo CD cần so sánh live state với manifest mong muốn được tính từ nguồn có hiệu lực. Nếu trường replica không bị bỏ qua và các điều kiện quan sát bình thường, khác biệt sẽ được phản ánh trong diff cùng sync status.

### Hai vòng điều khiển nhìn hai mong muốn khác nhau

~~~mermaid
flowchart LR
    Git["Git: replicas = 1"]
    Argo["Argo CD đối soát"]
    Dep["Live Deployment: replicas = 2"]
    Kube["Controller Kubernetes"]
    Pods["Tạo và duy trì 2 Pod"]
    User["kubectl scale"]
    Git --> Argo
    Dep -->|"trạng thái cần so sánh"| Argo
    User -->|"đổi live spec"| Dep
    Dep --> Kube
    Kube --> Pods
    Argo -.->|"khôi phục nếu chính sách cho phép"| Dep
~~~

Kubernetes có thể tạo Pod thứ hai vì live Deployment yêu cầu hai replica. Đồng thời, Argo CD có thể báo OutOfSync vì Git vẫn yêu cầu một replica. Hai nhận định này không mâu thuẫn; chúng nằm ở hai vòng điều khiển.

## 2. Chọn điều kiện thực hành dễ giải thích

Dùng Application dev riêng, chẳng hạn:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Application | `hello-dev` |
| Namespace workload | `gitops-lab` |
| Deployment | `hello` |
| Replica trong nguồn | `1` |
| Replica tạo drift | `2` |
| Loại nguồn | Một nguồn Git rõ ràng |
| Chế độ phần đầu | Manual sync |
| HPA/operator quản lý replica | Không có trong bài này |

Tên cluster phải được thay bằng context thực hành đã được giao. Không thực hiện bài này trên workload đang chịu một sự cố thật hoặc nơi người khác đang đồng thời điều chỉnh replica.

### Các điều kiện cần kiểm tra

- Application đang Synced và workload đạt điều kiện hoạt động bình thường.
- Manifest render thực sự chứa `replicas: 1`.
- Không có HPA hoặc operator cùng quản lý replica.
- Không có ignoreDifferences làm bỏ qua trường replica.
- Cluster có đủ quota/tài nguyên cho thêm một Pod.
- Người học có quyền scale Deployment và xem trạng thái.
- Nhóm đã cho phép thay đổi thực hành trong namespace này.
- Git không nhận thêm thay đổi trong khoảng quan sát dự kiến.
- Có đường hòa giải về baseline sau khi xong.

Nếu môi trường không đáp ứng điều kiện, dùng Application thực hành khác hoặc điều chỉnh bài dưới sự quản lý của người sở hữu. Mục tiêu là quan sát một nguyên nhân và một hệ quả rõ ràng.

## 3. Ghi baseline trước khi thay đổi

### 3.1. Xem thông tin Application

~~~powershell
argocd app get hello-dev --refresh
argocd app get hello-dev --show-operation
argocd app diff hello-dev
~~~

Ghi lại repository, revision đã resolve, path, destination, sync policy và sync options liên quan.

Nếu diff đã có sẵn, cần hiểu và xử lý trước. Nếu có operation đang chạy, chờ hoặc phối hợp với người thực hiện; không trộn thêm thử nghiệm vào một lần phát hành.

### 3.2. Xem Deployment và HPA

~~~powershell
kubectl --context TRAINING_CONTEXT --namespace gitops-lab get deployment hello -o yaml
kubectl --context TRAINING_CONTEXT --namespace gitops-lab get hpa
kubectl --context TRAINING_CONTEXT --namespace gitops-lab get pod -l app.kubernetes.io/name=hello
~~~

`TRAINING_CONTEXT` là placeholder phải thay bằng context thật.

Không có HPA trong namespace chưa chứng minh không có controller khác; kiểm tra kiến trúc ứng dụng và các automation đang hoạt động nếu trường replica có dấu hiệu bị ghi lại.

### 3.3. Lưu các trường quan trọng trong bộ nhớ

Ví dụ PowerShell cho Application một nguồn:

~~~powershell
$labContext = 'TRAINING_CONTEXT'
$labNamespace = 'gitops-lab'
$labDeployment = 'hello'
$labApplication = 'hello-dev'

$applicationBefore = argocd app get $labApplication -o json | ConvertFrom-Json

$deploymentBefore = kubectl --context $labContext --namespace $labNamespace get deployment $labDeployment -o json | ConvertFrom-Json

$baselineRevision = $applicationBefore.status.sync.revision
$baselineReplicas = [int]$deploymentBefore.spec.replicas

if ($baselineReplicas -ne 1) {
    throw 'Bài thực hành này yêu cầu baseline là 1 replica.'
}

[pscustomobject]@{
    Application = $labApplication
    Revision = $baselineRevision
    Replicas = $baselineReplicas
    Sync = $applicationBefore.status.sync.status
    Health = $applicationBefore.status.health.status
}
~~~

Kiểm tra các lệnh lấy dữ liệu đã thành công trước khi dùng biến. Một lỗi native command hoặc JSON không hợp lệ cần được xử lý, không lấy giá trị trống làm baseline.

Các dữ liệu này giúp đối chiếu sau đó; chúng không phải một bản backup đầy đủ để khôi phục mọi loại thay đổi.

## 4. Chuẩn bị màn hình quan sát

Có thể mở hai terminal:

- Một terminal thực hiện thay đổi.
- Một terminal theo dõi Deployment và cây Application.

Ví dụ theo dõi Deployment:

~~~text
kubectl --context TRAINING_CONTEXT --namespace gitops-lab get deployment hello --watch --output custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas
~~~

Hoặc quan sát UI và gọi lại CLI tại các mốc cần thiết:

~~~powershell
argocd app resources hello-dev --output tree=detailed
~~~

Với self-heal, drift có thể tồn tại ngắn. Chuẩn bị quan sát trước khi scale giúp thấy thay đổi nhanh và tránh hiểu “không kịp nhìn thấy” thành “lệnh không có tác dụng”.

Thời gian phát hiện, xử lý hàng đợi và đồng bộ phụ thuộc cấu hình cùng tình trạng hệ thống. Không dùng một số giây cố định làm cam kết cho mọi môi trường.

## 5. Tạo một sai lệch nhỏ bằng scale

Sau khi xác nhận đúng context và baseline:

~~~powershell
kubectl --context $labContext --namespace $labNamespace scale deployment $labDeployment --current-replicas=1 --replicas=2
~~~

`--current-replicas=1` đặt điều kiện trên số replica hiện tại. Nếu môi trường đã đổi khỏi giá trị đó, lệnh có thể từ chối thay vì âm thầm thực hiện trên một baseline khác. [kubectl scale](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_scale/)

Nếu lệnh báo điều kiện không khớp, đọc trạng thái mới và tìm bên đang thay đổi. Không bỏ điều kiện rồi lặp scale liên tục để thắng một controller.

### Quan sát ngay live state

~~~powershell
kubectl --context $labContext --namespace $labNamespace get deployment $labDeployment

kubectl --context $labContext --namespace $labNamespace get pod -l app.kubernetes.io/name=hello
~~~

Kết quả có thể chuyển qua các mốc:

~~~text
Live spec đổi từ 1 sang 2.
Controller Kubernetes bắt đầu tăng số Pod.
Pod mới được lập lịch, kéo image và khởi động.
Ready/available replica cập nhật sau đó.
~~~

Các bước không diễn ra tức thì. Live spec đã là hai không có nghĩa đã có hai Pod Ready.

### Những gì không thay đổi trong hành động này

Lệnh scale không tạo commit Git. Nó cũng không thay image của Pod template.

Với Deployment, chỉ thay replica không tự tạo một phiên bản Pod template mới như khi đổi image. Số Pod có thể tăng trên ReplicaSet tương ứng với template hiện tại. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

## 6. Quan sát đối chiếu trong Argo CD

~~~powershell
argocd app get hello-dev --refresh
argocd app diff hello-dev
argocd app resources hello-dev --output tree=detailed
~~~

Trong chế độ manual và điều kiện bài thực hành, kỳ vọng:

| Dữ liệu | Kết quả dự kiến |
|---|---|
| Git revision | Giữ nguyên revision baseline |
| Desired replicas | `1` |
| Live replicas | `2` |
| Diff | Thể hiện khác biệt trường replica |
| Sync status | Có thể chuyển sang OutOfSync khi đã đánh giá |
| Health | Tùy quá trình tăng Pod và điều kiện tài nguyên |
| Cây tài nguyên | Có thể thêm Pod thuộc template hiện tại |

Một diff minh họa, giả định phía trừ là live và phía cộng là desired:

~~~diff
 spec:
-  replicas: 2
+  replicas: 1
~~~

Đọc header của công cụ diff để biết chiều thực tế. Nhận định bằng lời cần là: “cluster đang có hai replica, nguồn mong muốn vẫn là một”.

### Revision không đổi là bằng chứng gì?

Nó giúp xác nhận thay đổi này phát sinh ở live state mà không phải một lần cập nhật Git trong kịch bản đang xét. Tuy nhiên, cần kiểm tra cả parameter override và nguồn có hiệu lực nếu môi trường không còn đơn giản như giả định.

Không chỉ đọc `targetRevision: main`; đó là tên branch. Dữ liệu cần so sánh là commit đã resolve ở trạng thái tương ứng.

### Health có thể vẫn tốt

Hai Pod hoạt động bình thường không làm ứng dụng tự khớp với Git. Application có thể OutOfSync vì replica khác, đồng thời các tài nguyên vẫn đạt đánh giá health.

Ngược lại, thiếu tài nguyên để tạo Pod mới có thể làm workload chưa đạt điều kiện sẵn sàng. Khi ấy cần phân biệt lỗi runtime với nguyên nhân drift.

## 7. Phân biệt phát hiện drift và tự sửa drift

| Chính sách | Kết quả cần kỳ vọng |
|---|---|
| Manual sync | Hệ thống có thể phát hiện khác biệt; cần thao tác được phép để hòa giải |
| Auto-sync với self-heal | Hệ thống có thể tự đưa live state trở lại nguồn theo chính sách |
| Auto-sync nhưng không self-heal | Không nên giả định mọi sửa live ở cùng revision sẽ tự kích hoạt sync |
| Có thay đổi nguồn hoặc thao tác khác | Có thể xuất hiện một lần sync mới tác động cả trường đang lệch |
| Replica bị bỏ qua khi diff | Khác biệt có thể không làm sync status thay đổi như bài mẫu |

Argo CD mô tả self-heal là cơ chế cho tự đồng bộ khi live cluster lệch nguồn. Auto-sync có các quy tắc theo revision và tham số; nó không đồng nghĩa một lệnh sửa live luôn được áp lại ngay ở mọi chế độ. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

### Tắt self-heal không phải cách bảo đảm giữ sửa tay

Một lần manual sync hoặc một thay đổi nguồn mới vẫn có thể áp dụng lại cấu hình Git. Với Application nhiều nguồn, thay đổi ở nguồn khác cũng có thể dẫn tới auto-sync.

Vì vậy, một sửa tay cần được giữ lâu dài phải đi vào nguồn quản lý phù hợp. Không dùng “hiện tại chưa bị hoàn nguyên” làm bằng chứng rằng thay đổi đã được chấp thuận.

### Refresh không phải manual sync

Refresh làm hệ thống đánh giá lại dữ liệu. Ở chế độ manual, nó không tự trở thành lệnh apply chỉ vì đã phát hiện drift.

Ở chế độ auto-sync, đánh giá mới có thể dẫn tới một quyết định đồng bộ theo chính sách. Khi quan sát thí nghiệm, phải đọc chính sách trước khi diễn giải kết quả.

## 8. Hòa giải phần thực hành manual về Git

Sau khi đã thu thập bằng chứng, đưa môi trường về trạng thái được chọn. Với bài mẫu, kết quả mong muốn là một replica.

### Kiểm tra lại trước khi sync

~~~powershell
argocd app get $labApplication --refresh
argocd app diff $labApplication
~~~

Cần xác nhận:

- Nguồn vẫn là revision baseline hoặc revision được chấp thuận.
- Diff chỉ gồm thay đổi thực hành và những thay đổi đã được hiểu.
- Không có operation hoặc người khác đang can thiệp.
- Các sync options không đưa thêm hành vi ngoài dự kiến.
- Replica trong desired vẫn là một.

Nếu có commit hoặc thay đổi cấu hình khác trong thời gian thực hành, đánh giá lại thay vì ép sync một revision cũ chỉ để khớp bản ghi.

### Sync revision đã kiểm tra

Trong kịch bản nguồn không đổi và baseline còn là quyết định được chấp thuận:

~~~powershell
argocd app sync $labApplication --revision $baselineRevision
argocd app wait $labApplication --sync --health --timeout 180
~~~

Lệnh sync có thể tác động các tài nguyên trong phạm vi thao tác, không chỉ replica. Vì vậy, phải đọc diff và cấu hình trước khi dùng nó như bước khôi phục.

CLI cung cấp tùy chọn revision cho sync, còn wait cho phép theo dõi các điều kiện được yêu cầu trong thời hạn hữu hạn. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/), [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

### Xác minh sau hòa giải

~~~powershell
kubectl --context $labContext --namespace $labNamespace get deployment $labDeployment

argocd app get $labApplication
argocd app diff $labApplication
~~~

Kỳ vọng desired/live replica cùng là một, Application không còn diff của bài thực hành và workload đạt điều kiện hoạt động. Kubernetes có thể cần thời gian để Pod thừa kết thúc.

Không xóa Pod trực tiếp chỉ để cây nhìn lại giống ban đầu. Hãy để controller thực hiện giảm số lượng theo spec đã được hòa giải, trừ khi có lý do vận hành riêng đã được chấp thuận.

## 9. Quan sát bổ sung với self-heal

Phần này chỉ thực hiện trên Application thực hành đã được phép thử chính sách. Trước khi đổi, ghi lại nguồn quản lý Application và toàn bộ sync policy ban đầu.

### Cấu hình cần có

Trích đoạn chính sách:

~~~yaml
spec:
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
~~~

Đây là đoạn minh họa, không phải manifest đầy đủ. Chỉ sửa phần cần thiết qua nguồn đang quản lý Application; giữ các tùy chọn không liên quan.

Nếu phiên bản có trường bật/tắt auto-sync riêng, phải xác nhận trạng thái có hiệu lực thực sự cho phép tự đồng bộ. Không nhìn riêng `selfHeal: true` rồi bỏ qua một cấu hình đang vô hiệu hóa auto-sync.

Nếu Application do ApplicationSet hoặc Application cha quản lý, sửa ở nguồn sinh thích hợp. Một thay đổi trực tiếp lên đối tượng con có thể bị ghi đè.

### Thực hiện lại từ baseline

1. Xác nhận Git và live cùng một replica.
2. Bảo đảm không có diff hoặc thao tác khác.
3. Mở màn hình quan sát trước.
4. Scale lên hai với cùng điều kiện `--current-replicas=1`.
5. Quan sát live spec, diff, operation và replica trở về nguồn.
6. Xác nhận không có commit workload mới làm thay đổi desired replica.
7. Ghi lại thời gian và kết quả thực tế.

Kỳ vọng là hệ thống có thể tự sửa replica từ hai về một. Pod thứ hai có thể chưa kịp Ready hoặc thậm chí chưa được tạo đầy đủ trước khi desired live được đưa về một.

### Đừng cố giữ drift bằng vòng lặp scale

Nếu scale cứ bị sửa lại, đó là dữ liệu quan sát cần giải thích. Liên tục ghi hai replica có thể tạo ra một cuộc tranh quyền, gây tải và làm kết quả khó phân tích.

Kết thúc phần bổ sung bằng cách khôi phục sync policy về đúng quyết định ban đầu nếu bài thực hành chỉ cho phép thay tạm, rồi kiểm tra nguồn quản lý và live Application đã thống nhất.

## 10. Nếu muốn giữ hai replica lâu dài

Đây là một quyết định khác với việc tạo drift để quan sát.

Cách đưa quyết định vào Git:

~~~diff
 spec:
-  replicas: 1
+  replicas: 2
~~~

Nếu dùng Helm/Kustomize, sửa giá trị hoặc patch có hiệu lực rồi kiểm tra đầu ra render. Sau review và merge, Argo CD sẽ so với trạng thái mong muốn mới.

Hai trường hợp:

| Trạng thái trước khi merge | Kết quả cần hiểu |
|---|---|
| Live vẫn đang hai | Desired mới có thể khớp live mà không cần thay đổi số Pod |
| Live đã được self-heal về một | Nguồn mới tạo ra thay đổi được quản lý từ một lên hai |

Điểm phân biệt là nơi quyết định được lưu và cách nó được chấp thuận, không chỉ số replica cuối cùng.

Không commit toàn bộ YAML export từ cluster chỉ để giữ replica. Chỉ thay đúng phần cấu hình có chủ đích, tránh đưa status và metadata hệ thống vào nguồn.

## 11. Vì sao không thấy OutOfSync như dự kiến?

| Quan sát | Điều cần kiểm tra |
|---|---|
| Replica trở về một rất nhanh | Có self-heal hoặc controller khác đang ghi |
| Live đã hai nhưng diff không hiện replica | Desired có thực sự khai báo một không? Có ignoreDifferences không? |
| CLI không đọc được đối tượng | Context, namespace, tên và quyền |
| Application vẫn hiện trạng thái cũ | Đã đánh giá lại chưa, có lỗi quan sát/cache không? |
| HPA đưa replica sang giá trị khác | Bài đang có nhiều chủ thể sở hữu trường |
| Git revision đổi trong lúc thử | Có lần phát hành khác cùng diễn ra |
| Diff có nhiều trường ngoài replica | Baseline không sạch, nguồn/override đã đổi hoặc có mutation |
| Sync lỗi khi khôi phục | Đọc operation, hook, quyền và API error |
| Có thêm Pod lỗi Pending/ImagePullBackOff | Điều kiện scheduling hoặc registry, không phải bằng chứng diff sai |
| Replica khớp nhưng health chưa đạt | Workload còn đang chuyển trạng thái hoặc có lỗi runtime |

### Quy tắc diff có thể thay đổi điều được báo

Argo CD cho phép bỏ qua trường bằng JSON pointer hoặc cơ chế khác. Ví dụ, bỏ qua `/spec/replicas` làm bài thử replica không có cùng kết quả như một Application không có ngoại lệ.

Hãy đọc cấu hình diff của Application và hệ thống. Không xóa rule hợp lệ của workload dùng HPA chỉ để làm thí nghiệm hiển thị màu khác. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

Việc một trường được bỏ qua khi diff cũng không tự bảo đảm nó không bị tác động khi sync. Cần xem hành vi apply và sync option liên quan, chẳng hạn `RespectIgnoreDifferences`. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

## 12. Phân biệt với xóa một Pod

Một bài thử khác thường gặp là xóa Pod rồi chờ tạo lại. Điều đó có thể minh họa khả năng phục hồi của Kubernetes, nhưng chưa chắc minh họa drift của manifest mà Argo CD trực tiếp quản lý.

Với Deployment được khai báo trong Git:

~~~text
Git vẫn có Deployment với replicas = 1.
Live Deployment vẫn có replicas = 1.
Một Pod con bị mất.
Controller Kubernetes tạo Pod thay thế.
~~~

Ở đây, spec của tài nguyên gốc có thể vẫn khớp nguồn. Health có thể thay đổi trong giai đoạn phục hồi, trong khi sync status không nhất thiết chuyển sang OutOfSync theo cách bài scale đã làm.

Đây là lý do chọn sửa một trường spec được khai báo để quan sát drift. Nó tách rõ vai trò Argo CD đối chiếu cấu hình khỏi vòng Kubernetes duy trì tài nguyên con.

Không cần xóa Pod để hoàn thành bài học này; có thể phân tích tình huống bằng sơ đồ và trạng thái quan sát có sẵn.

## 13. Ghi lại bằng chứng và khép lại thử nghiệm

Một bảng kết quả có thể dùng:

| Mốc | Git revision | Desired replica | Live replica | Sync | Health | Ghi chú |
|---|---|---:|---:|---|---|---|
| Baseline | Revision đã ghi | 1 | 1 | Synced | Theo thực tế | Không có thao tác khác |
| Sau scale | Giữ nguyên | 1 | 2 | Chờ đánh giá/OutOfSync | Theo thực tế | Lệnh scale đã thành công |
| Sau đối chiếu | Giữ nguyên | 1 | Theo thực tế | Theo thực tế | Theo thực tế | Diff đã đọc |
| Sau hòa giải | Revision đã xác nhận | 1 | 1 | Synced nếu đã khớp | Đạt tiêu chí | Không còn thay đổi thử nghiệm |

Các ô là cấu trúc ghi nhận, không phải kết quả được tự giả định. Nếu self-heal quá nhanh để thấy một mốc, ghi đúng điều đó và bổ sung event/operation hoặc quan sát Deployment phù hợp.

### Điều kiện hoàn tất

- Deployment đã về trạng thái được chọn.
- Không còn diff chưa được giải thích từ bài thử.
- Workload phục vụ bình thường.
- Sync policy và nguồn quản lý Application đúng quyết định lâu dài.
- Không có controller đang tranh quyền do thay đổi thực hành.
- Không còn automation lặp scale hoặc terminal watch không cần thiết.
- Bản ghi mô tả rõ ai đã thay đổi, thay ở đâu và cơ chế nào hòa giải.

Không cần xóa Application, namespace hoặc repository chỉ vì kết thúc bài drift.

## 14. Liên hệ với can thiệp vận hành thật

Trong sự cố, một sửa tay có thể cần thiết để giảm ảnh hưởng. Tuy nhiên, Argo CD không tự hiểu ý nghĩa “khẩn cấp” của một lệnh kubectl.

Quy trình vận hành cần xác định:

1. Ai có quyền can thiệp trực tiếp.
2. Nguồn và controller nào quản lý trường sắp sửa.
3. Chính sách nào có thể hoàn nguyên can thiệp.
4. Ai chốt quyết định lâu dài.
5. Cách đưa quyết định đó về Git hoặc nguồn có thẩm quyền.
6. Ai khôi phục đối soát và xác nhận dịch vụ sau sự cố.

Bài thực hành hoàn tất khi bạn giải thích được vì sao live state đổi mà Git không đổi, tại sao hệ thống chỉ báo hoặc tự sửa trong từng chế độ và cách đưa môi trường về một trạng thái có chủ sở hữu rõ ràng.
