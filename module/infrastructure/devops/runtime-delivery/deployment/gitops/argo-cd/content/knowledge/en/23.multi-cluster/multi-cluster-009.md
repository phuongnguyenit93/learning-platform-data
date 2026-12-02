# Ngừng quản lý một cluster với đánh giá ảnh hưởng đến Application liên quan

Ngừng quản lý một cluster bằng Argo CD là thay đổi quan hệ giữa hệ thống GitOps, Application và Kubernetes API đích. Nó không nhất thiết là xóa cluster, cũng không tự nói rõ workload phải được giữ hay xóa. Cần quyết định kết quả mong muốn trước, rồi chọn thứ tự thay đổi phù hợp.

Trong module **DEVOPS_ARGO_CD**, Git lưu trạng thái mong muốn và Argo CD đối soát trạng thái đó với cluster. Vì vậy, gỡ một đăng ký cluster có thể ảnh hưởng cả những Application đang tồn tại, generator tạo Application và nguồn Git đang quản lý đăng ký. Một lệnh thành công chưa chứng minh mọi phụ thuộc đã được xử lý.

Bài học xây dựng cách kiểm kê ảnh hưởng, ba nhánh thực hiện và phép thử bằng ConfigMap dùng thử. Các tên `management`, `workload-retire`, `team-a` và URL trong bài là dữ liệu minh họa cần thay bằng môi trường lab. Các lệnh xóa chỉ được dùng sau khi chọn đúng nhánh và xác nhận các đối tượng liên quan thuộc phép thử.

## 1. Chọn đúng kết quả cần đạt

Có ít nhất bốn yêu cầu thường bị gọi chung là “remove cluster”:

| Yêu cầu thực tế | Kết quả mong muốn | Đăng ký/credential cần xử lý |
|---|---|---|
| Tạm dừng đối soát khi bảo trì | Giữ Application và workload, có thể tiếp tục sau | Thường giữ đăng ký; chưa nhất thiết thu hồi credential |
| Bàn giao sang hệ thống khác | Workload còn, ownership được chuyển rõ ràng | Gỡ quản lý cũ sau khi hệ thống mới nhận đúng phạm vi |
| Dọn ứng dụng rồi ngừng quản lý | Workload thuộc kế hoạch đã được xóa/giữ có chủ đích | Giữ kết nối tới khi hoàn tất cleanup cần thiết |
| Cluster hạ tầng đã hoặc sẽ bị hủy | Dữ liệu, phụ thuộc và đối tượng quản lý được xử lý riêng | Không suy rằng hủy hạ tầng đã dọn sạch nguồn Git và credential |

Nếu chỉ cần tạm dừng, xóa Cluster Secret có thể đưa thêm thay đổi vòng đời không cần thiết. Nếu cần xóa workload, thu hồi quyền trước có thể khiến finalizer không hoàn thành được việc xóa. Nếu cần giữ workload, một lần cascade delete Application có thể đi ngược mục tiêu.

Một bản kế hoạch nên ghi rõ: cluster ID/name/server; Argo CD instance quản lý; những namespace/workload thuộc phạm vi; giữ hay xóa dữ liệu; hệ thống nhận bàn giao; mốc cuối cùng còn cần credential cũ; và điều kiện xác nhận hoàn tất.

## 2. Hiểu chuỗi tác động từ đăng ký đến workload

```mermaid
flowchart TD
    S[Cluster Secret hoặc metadata đăng ký thay đổi] --> G[Cluster generator thay đổi tập tham số]
    G --> A[ApplicationSet có thể thêm, giữ hoặc xóa Application]
    A --> F{Application bị xóa có finalizer?}
    F -->|Có và đường cascade được thực hiện| W[Argo CD xóa resource được quản lý]
    F -->|Không hoặc non-cascade được chọn| K[Resource có thể còn nhưng cần owner mới]
    S --> C[Kết nối và cache tới API đích thay đổi]
    C --> H[Application có thể mất khả năng diff, sync, health]
```

Với Application độc lập, gỡ đăng ký không tự đồng nghĩa xóa Application. Đối tượng đó có thể tiếp tục tồn tại nhưng không còn kết nối hợp lệ để đối soát. Với ApplicationSet dùng Cluster generator, mất Secret hoặc không còn khớp selector có thể làm Application biến mất khỏi đầu ra generator; việc xử lý tiếp phụ thuộc policy hiệu lực.

Nếu Application bị xóa có `resources-finalizer.argocd.argoproj.io` hoặc biến thể `/background`, application-controller có thể thực hiện xóa resource theo cơ chế cascade. Nếu API đích đã mất kết nối hoặc credential đã bị thu hồi, bước xử lý finalizer có thể bị kẹt.

Kubernetes tại cluster đích vẫn có những controller riêng. Việc Argo CD ngừng đối soát không mặc nhiên dừng Pod hay tắt toàn bộ khả năng phục hồi của Deployment/StatefulSet. Nhưng drift detection, đồng bộ từ Git và thao tác vòng đời qua Argo CD không còn được bảo đảm như trước.

Vì có các đường tác động khác nhau, không kết luận “xóa đăng ký luôn giữ workload”, cũng không kết luận “xóa đăng ký luôn xóa workload”. Phải đánh giá theo nguồn quản lý Application và cấu hình xóa thực tế.

## 3. Kiểm kê đầy đủ Application theo tên lẫn server

Một Application có thể dùng `destination.server` hoặc `destination.name`. Chỉ tìm chuỗi tên cluster trong một namespace có thể bỏ sót nhiều đối tượng.

Bắt đầu bằng quyền đọc đủ phạm vi quản lý:

```bash
kubectl --context management auth can-i list applications.argoproj.io --all-namespaces
argocd cluster list
kubectl --context management get applications.argoproj.io --all-namespaces
```

Nếu tài khoản chỉ nhìn thấy một phần Application qua Argo CD RBAC, danh sách rỗng không chứng minh không có phụ thuộc. Khi cài Applications in any namespace, cần xét các namespace được phép chứa Application, không chỉ namespace `argocd`.

Ví dụ PowerShell lọc theo tên đăng ký và endpoint đã xác nhận:

```powershell
$retiringName = 'workload-retire'
$retiringServer = 'https://api.retire.example.com:6443'
$applicationList = kubectl --context management get applications.argoproj.io `
  --all-namespaces -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc đủ danh sách Application' }

$affectedApplications = @($applicationList.items | Where-Object {
  $_.spec.destination.server -eq $retiringServer -or
  $_.spec.destination.name -eq $retiringName
})

$affectedApplications | ForEach-Object {
  [pscustomobject]@{
    Namespace = $_.metadata.namespace
    Name = $_.metadata.name
    Project = $_.spec.project
    DestinationNamespace = $_.spec.destination.namespace
    Owners = (($_.metadata.ownerReferences | ForEach-Object {
      $_.kind + '/' + $_.name
    }) -join ',')
    Finalizers = ($_.metadata.finalizers -join ',')
    DeletingSince = $_.metadata.deletionTimestamp
    OperationPhase = $_.status.operationState.phase
  }
} | Format-Table -AutoSize
```

Đây là điểm bắt đầu kiểm kê live. Cần mở rộng danh sách tên/server nếu cùng hạ tầng có nhiều đăng ký, alias hoặc đăng ký theo project. Đồng thời xem nguồn mong muốn: một ApplicationSet hay pipeline chưa tạo Application hôm nay vẫn có thể tạo lại vào ngày mai.

Không xuất Cluster Secret credential vào báo cáo kiểm kê. Tên Secret, namespace, nhãn phân loại và nguồn sở hữu thường đủ cho việc đánh giá ảnh hưởng ban đầu.

## 4. Tìm nguồn sở hữu và các nguồn có thể tạo lại đối tượng

Với từng Application, cần biết ai quyết định sự tồn tại của nó:

| Nguồn sở hữu | Điều cần kiểm tra khi ngừng quản lý |
|---|---|
| ApplicationSet Cluster generator | Selector, nhãn Secret, policy giữ/xóa Application |
| ApplicationSet List/Git generator | Phần tử hoặc file cấu hình vẫn tham chiếu cluster |
| App of Apps | Manifest Application con và prune/finalizer của luồng cha |
| Application khai báo độc lập trong Git | File có còn được apply bởi luồng quản lý nào không |
| CLI hoặc pipeline | Job định kỳ, bootstrap hoặc script có tạo lại không |
| Hệ thống quản lý Cluster Secret | Git, secret controller, công cụ hạ tầng có phục hồi đăng ký không |

`ownerReferences` tới ApplicationSet là bằng chứng hữu ích, nhưng không có owner reference không có nghĩa không có nguồn quản lý. App of Apps và công cụ GitOps có thể dùng tracking metadata hoặc nguồn Git theo cách khác.

Đọc ApplicationSet liên quan và Application cha theo tên đã xác định. Tìm cả nguồn đăng ký cluster: nếu Secret do Git hoặc một secret controller sở hữu, xóa live có thể chỉ tồn tại tạm thời rồi bị tạo lại.

Những tham chiếu ngoài Argo CD cũng cần được kiểm kê: DNS, ingress/load balancer, kết nối database, message queue, identity cloud, backup, giám sát và các hệ thống CI. Chúng không nhất thiết xuất hiện trong resource tree của Application nhưng vẫn quyết định việc bàn giao hoặc hủy cluster có hoàn tất hay chưa.

## 5. Đọc đúng policy và finalizer trước khi thay tập cluster

Có ba câu hỏi riêng biệt:

1. ApplicationSet có được xóa Application khi phần tử generator biến mất không?
2. Application bị xóa có yêu cầu xóa workload qua finalizer không?
3. Resource cụ thể có chính sách giữ/xóa riêng nào không?

`applicationsSync: create-update` có thể ngăn ApplicationSet xóa Application trong đối soát đầu ra generator, nếu policy đó thực sự hiệu lực. Nó không đóng băng Application và không bảo vệ mọi đường xóa, chẳng hạn khi xóa owner ApplicationSet. Cần kiểm tra cờ policy/override của controller theo phiên bản, không chỉ đọc một field trong Git. Xem [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

`preserveResourcesOnDeletion: true` liên quan việc ApplicationSet không thêm resource deletion finalizer vào Application theo cấu hình đó. Khi sửa một bộ đã tồn tại, phải đọc lại finalizer **live** của từng Application; không giả định một thay đổi YAML đã tự xử lý mọi finalizer cũ hoặc mọi đường xóa khác.

```bash
kubectl --context management -n argocd get application APP_NAME \
  -o jsonpath='{.metadata.finalizers}'
kubectl --context management -n argocd get application APP_NAME \
  -o jsonpath='{.metadata.ownerReferences}'
```

Tài liệu [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/) mô tả quan hệ ownerReference, Application finalizer và workload. Đừng coi xóa ApplicationSet theo orphan là đã bỏ finalizer của Application con; đó là hai cấp vòng đời khác nhau.

Ngoài ra, xem những resource có ownerReferences Kubernetes, finalizer riêng, hook, operator hoặc cơ chế quản lý bên ngoài. Xóa một custom resource có thể yêu cầu operator dọn tài nguyên cloud; xóa operator quá sớm có thể để lại finalizer không được xử lý.

## 6. Đánh giá dữ liệu và tài nguyên cần giữ

Với workload có trạng thái, “giữ PVC” và “dữ liệu khôi phục được” là hai tiêu chí khác nhau. Cần kiểm kê PVC/PV, reclaim policy, snapshot, bản sao database, khóa mã hóa và người có quyền phục hồi. Một snapshot chưa từng thử restore chưa đủ cho kế hoạch chuyển cluster.

| Nhóm tài nguyên | Câu hỏi cần trả lời |
|---|---|
| Deployment/StatefulSet | Giữ phục vụ, di chuyển hay dừng? Ai quản lý replica sau bàn giao? |
| PVC/PV và storage asset | Xóa claim có dẫn tới xóa storage không? Có backup và khóa cần thiết không? |
| Service/Ingress/load balancer | Endpoint nào phải chuyển, ai sở hữu IP/DNS và tài nguyên cloud? |
| Secret và danh tính | Credential nào được bàn giao, credential nào phải thu hồi? |
| CR/operator | Hành động xóa CR có tác động ngoài Kubernetes không? |
| Namespace | Có chia sẻ với workload khác không? Xóa namespace kéo theo những resource nào? |

PV reclaim policy ảnh hưởng việc storage được giữ hay xóa khi claim được giải phóng. Không dùng một giả định chung cho tất cả StorageClass. Tham khảo [Persistent Volumes — Reclaiming](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#reclaiming).

Trong Argo CD, `Prune=false` liên quan prune khi resource không còn trong desired state; `Delete=false` liên quan cleanup khi Application bị xóa. Hai tùy chọn phục vụ các ngữ cảnh khác nhau. Chúng không ngăn một quản trị viên xóa namespace trực tiếp hoặc một operator khác thực hiện hành động riêng. Nếu dùng chính sách giữ resource, phải kiểm tra nó đã có trên resource live trước thao tác liên quan. Xem [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Lập danh sách ngoại lệ giữ lại cùng owner và thời hạn xử lý. Resource không bị xóa nhưng không có ai quản lý vẫn là công việc chưa hoàn tất.

## 7. Nhánh A: tạm dừng đối soát, giữ đăng ký

Nếu mục tiêu chỉ là bảo trì hoặc tạm ngừng Argo CD đối soát một cluster, tài liệu hiện hành có cơ chế annotation trên Cluster Secret:

```bash
kubectl --context management -n argocd annotate secret CLUSTER_SECRET \
  argocd.argoproj.io/skip-reconcile=true --overwrite
```

Cluster vẫn được liệt kê, còn controller bỏ qua đối soát các Application trỏ tới nó. Khi tiếp tục:

```bash
kubectl --context management -n argocd annotate secret CLUSTER_SECRET \
  argocd.argoproj.io/skip-reconcile-
```

Kiểm tra cơ chế này trong phiên bản thực cài trước khi dùng. Nếu Secret có nguồn quản lý khai báo, cập nhật theo nguồn đó hoặc cơ chế ngoại lệ được cho phép để annotation không bị ghi lại ngoài ý muốn. Xem [Skipping cluster reconciliation](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/#skipping-cluster-reconciliation).

Đây không phải thu hồi credential và không phải thay đổi selector của ApplicationSet. Cluster Secret vẫn tồn tại nên Cluster generator có thể vẫn nhìn thấy nó. Cũng không coi annotation là bằng chứng một operation đang chạy đã được hủy hay mọi đường truy cập API đã bị chặn; phải kiểm tra operation cụ thể.

Nếu cần hoàn tất cascade cleanup qua Argo CD, không giữ cơ chế skip đối soát rồi chờ controller tự xóa xong workload. Cần đưa hệ thống về trạng thái cho phép thực hiện cleanup có kiểm soát hoặc chọn đường xử lý khác đã định rõ.

## 8. Nhánh B: giữ workload và bàn giao ownership

Với mục tiêu giữ workload, điều kiện quan trọng là ngăn đường xóa resource ngoài dự định và ngăn nguồn cũ tạo lại Application sau khi đã gỡ. Chỉ tắt automated sync chưa đủ cho cả hai việc.

Thứ tự thực hiện nên gồm:

1. Chốt inventory và hệ thống/người nhận quản lý workload.
2. Ngăn promotion hoặc thao tác sync mới từ các luồng liên quan; xử lý operation đang chạy.
3. Điều chỉnh nguồn sở hữu Application/ApplicationSet để đường xóa được kiểm soát và đối tượng không bị tạo lại ngoài kế hoạch.
4. Kiểm tra finalizer live, policy giữ resource và các resource cần giữ đặc biệt.
5. Gỡ Application theo non-cascade khi đó là đường đã chọn.
6. Kiểm tra workload còn, dữ liệu và endpoint vẫn đúng, hệ thống nhận bàn giao đã nhận ownership.
7. Gỡ đăng ký và thu hồi credential cũ khi không còn cần cho đối soát/chuyển giao.

Với một Application độc lập đã kiểm soát nguồn tạo lại, lệnh non-cascade có dạng:

```bash
argocd app delete APP_NAME --cascade=false
```

Theo [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/), đây là đường xóa Application mà không cascade xóa resource. Phải phân biệt nó với lệnh xóa mặc định có cascade. Cũng không dùng một patch xóa toàn bộ mảng finalizer như thao tác tiêu chuẩn cho mọi Application; có thể làm mất finalizer của thành phần khác.

Nếu Application do nguồn cha quản lý, không xóa con rồi hy vọng cha không tạo lại. Cần điều chỉnh nguồn cha cùng cơ chế giữ/xóa trước. Với Cluster generator, việc bỏ nhãn hoặc xóa đăng ký là thay tập generator; chỉ thực hiện sau khi đã xác nhận hậu quả của thay đổi đó.

Khi hệ thống mới nhận quản lý cùng resource, đối chiếu manifest, tracking/ownership và prune trước lần sync đầu. Tránh hai Argo CD cùng tự đồng bộ và prune một tập resource mà chưa có ranh giới trách nhiệm rõ. Giữ workload chạy không đồng nghĩa đã bàn giao thành công việc sửa drift hoặc xử lý sự cố.

## 9. Nhánh C: dọn workload rồi gỡ kết nối

Với mục tiêu xóa workload thuộc phạm vi, giữ API đích reachable và giữ quyền cần thiết tới khi cleanup hoàn tất. Nếu thu hồi token hoặc xóa RoleBinding trước, controller có thể không xóa được resource và Application có thể ở trạng thái Terminating.

Đối với Application độc lập đã xác định đúng phạm vi xóa:

```bash
argocd app resources APP_NAME
argocd app delete APP_NAME --cascade
```

Không dùng danh sách tên đã lọc sơ bộ để chạy một vòng lặp xóa hàng loạt. Trước mỗi nhóm thao tác, kiểm tra resource chung, namespace, dữ liệu và hệ thống sở hữu. Một Application có Namespace hoặc CR quan trọng có thể kéo theo tác động lớn hơn số dòng trong manifest.

Nếu dùng ApplicationSet, có thể để thay đổi generator và policy thực hiện việc xóa đã định, hoặc tách đối tượng theo quy trình phù hợp. Dù chọn cách nào, phải kiểm tra trạng thái thực và không xóa ApplicationSet đang quản lý các cluster khác chỉ để loại một cluster khỏi fleet.

Với resource giữ lại bằng chính sách retention, xác nhận chúng có owner mới hoặc ngoại lệ đã ghi nhận. Application đã biến mất không chứng minh mọi tài nguyên cloud được cleanup, cũng không chứng minh dữ liệu cần giữ đã an toàn.

Nếu cần xóa cluster hạ tầng, đợi những cleanup phụ thuộc controller trong cluster hoàn tất trước. Xóa toàn bộ hạ tầng trong khi operator còn cần xử lý finalizer có thể để lại load balancer, disk hoặc tài nguyên ngoài cluster chưa được dọn.

## 10. Gỡ đăng ký và hiểu tác dụng thực tế của CLI

Sau khi xử lý Application và các nguồn tham chiếu theo nhánh đã chọn, mới gỡ đăng ký. Với đăng ký CLI, lệnh có dạng:

```bash
argocd cluster rm workload-retire
```

Không thêm `--yes` vào một thao tác cần đọc kỹ tác động. `workload-retire` ở đây là tên đăng ký trong Argo CD, không tự bảo đảm context kubeconfig cùng tên đang trỏ đúng cluster.

Hành vi dọn phía đích phụ thuộc phiên bản. Mã nguồn nhánh stable được đối chiếu cho thấy CLI lấy thông tin cluster, xóa đăng ký qua Argo CD API, rồi lấy kubeconfig theo tên cluster để gọi dọn RBAC mặc định. Hàm dọn mặc định xử lý ClusterRoleBinding, ClusterRole và ServiceAccount `argocd-manager` trong `kube-system`. Nó không đại diện cho mọi RoleBinding, ServiceAccount tùy chỉnh hoặc IAM/cloud identity đã được dùng.

Vì vậy có hai điểm phải kiểm tra trước khi chạy:

- Context kubeconfig mà bước cleanup sẽ dùng có trỏ đúng API đích, và người chạy có quyền cleanup phù hợp không.
- Các RBAC mặc định có được dùng chung bởi Argo CD instance hoặc tích hợp khác không.

Nếu bước xóa đăng ký thành công nhưng bước kubeconfig/RBAC sau đó thất bại, lệnh có thể kết thúc lỗi trong trạng thái **thành công một phần**. Không chạy lại mù hoặc suy rằng đăng ký chắc chắn còn nguyên. Đọc lại hai phía: danh sách cluster Argo CD và RBAC/danh tính tại cluster đích.

Tham khảo [cluster rm](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_rm/), [mã CLI cluster](https://github.com/argoproj/argo-cd/blob/stable/cmd/argocd/commands/cluster.go) và [hàm dọn RBAC](https://github.com/argoproj/argo-cd/blob/stable/util/clusterauth/clusterauth.go). Khi vận hành, đối chiếu tag đúng với binary đang dùng thay vì mặc định nhánh stable luôn trùng bản cài.

Với đăng ký do khai báo quản lý, gỡ từ đúng nguồn sở hữu Cluster Secret và thực hiện riêng quy trình thu hồi credential/RBAC. Xóa Secret live trong khi Git vẫn khai báo nó có thể chỉ làm đăng ký xuất hiện lại ở vòng reconcile sau. Ngược lại, xóa Secret cũng có thể kích hoạt thay đổi Cluster generator ngay; phần đánh giá ảnh hưởng phải hoàn tất từ trước.

Local cluster mặc định `in-cluster` có cơ chế riêng; tài liệu mô tả dùng cấu hình `cluster.inClusterEnabled` để vô hiệu thay vì dùng `cluster rm` như một cluster từ xa. Ngừng quản lý local cluster cũng có thể ảnh hưởng chính Argo CD hoặc luồng tự quản lý Argo CD, nên phải đánh giá riêng.

## 11. Kiểm tra sau gỡ theo từng nhánh

Bằng chứng sau cùng không chỉ là cluster biến mất khỏi một bảng. Cần kiểm tra tất cả các lớp đã thay đổi:

| Lớp | Nhánh giữ workload | Nhánh xóa workload |
|---|---|---|
| Application | Đã gỡ/chuyển quản lý theo kế hoạch; không bị tạo lại | Đã xóa hoặc có ngoại lệ giữ được ghi rõ |
| Generator/nguồn Git | Không tiếp tục sinh Application cũ ngoài kế hoạch | Không tự tái tạo ứng dụng đã dọn |
| Workload | Resource, endpoint, dữ liệu còn và có owner | Đã dọn đúng phạm vi, tài nguyên giữ lại có owner |
| Đăng ký | Không còn ở hệ thống quản lý cũ khi đã bàn giao | Không còn đăng ký không cần thiết |
| Credential/RBAC | Quyền cũ thu hồi theo kế hoạch, hệ thống mới vẫn hoạt động | Credential và quyền không cần thiết được thu hồi |
| Quan sát | Hệ thống mới theo dõi health và drift | Alert/backup/inventory được cập nhật theo việc ngừng hoạt động |

Chạy lại kiểm kê Application theo tên/server để phát hiện đối tượng sót. Đọc nguồn đăng ký và ApplicationSet liên quan sau ít nhất một vòng reconcile phù hợp để xác minh chúng không khôi phục cấu hình cũ. Thời gian chờ phụ thuộc cơ chế poll/webhook và bản cài; không đặt một khoảng ngủ tùy ý rồi xem đó là bằng chứng.

Trạng thái Unknown hoặc lỗi kết nối của Application còn sót cần được giải thích: đó có thể là dấu hiệu đối tượng chưa được bàn giao hoặc gỡ, không phải một trạng thái hoàn tất mong muốn chỉ vì đăng ký đã xóa.

Với nhánh giữ workload, ghi lại người/nhóm quản lý sau bàn giao và cách triển khai bản mới. Với nhánh xóa, kiểm tra tài nguyên ngoài cluster, dữ liệu và chi phí liên quan theo inventory. Điều chỉnh giám sát đúng đối tượng đã nghỉ, không tắt cảnh báo rộng của những cluster vẫn hoạt động.

## 12. Lab: chuẩn bị hai Application độc lập để so sánh

Lab chỉ dùng ConfigMap, không có PVC, Namespace hay resource cloud trong hai Application. Dùng một cluster được đăng ký riêng cho lab nếu muốn thực hiện đến bước gỡ đăng ký; không gỡ một đăng ký dùng chung với bài khác.

Điều kiện: namespace workload `offboard-lab` đã tồn tại trên cluster đích, Argo CD có quyền đọc/ghi ConfigMap trong namespace này, repo lab đọc được và credential còn hạn. Context cluster quản lý là `management`; context truy cập đích là `workload-retire`.

```bash
kubectl --context workload-retire create namespace offboard-lab
```

Nếu namespace đã có, kiểm tra đúng môi trường lab rồi bỏ qua lệnh tạo. Repo có hai đường dẫn:

```text
lab/
├── keep/
│   └── configmap.yaml
└── delete/
    └── configmap.yaml
```

`lab/keep/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: keep-probe
data:
  decision: retain-workload
```

`lab/delete/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: delete-probe
data:
  decision: remove-workload
```

Tạo AppProject có repo và destination cụ thể, chỉ cho ConfigMap:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: offboard-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/offboard-lab.git
  destinations:
    - server: https://api.retire.example.com:6443
      namespace: offboard-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay repo/server bằng dữ liệu thật. Hai Application được người vận hành tạo trực tiếp từ manifest, không thuộc ApplicationSet, App of Apps hoặc luồng tự apply lại. Điều kiện này giúp phép thử chỉ đo hành vi xóa Application; chưa đo các nguồn cha.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: offboard-keep
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: offboard-lab
  source:
    repoURL: https://git.example.com/platform/offboard-lab.git
    targetRevision: '<COMMIT_SHA_THUC_CUA_LAB>'
    path: lab/keep
  destination:
    name: workload-retire
    namespace: offboard-lab
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: offboard-delete
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: offboard-lab
  source:
    repoURL: https://git.example.com/platform/offboard-lab.git
    targetRevision: '<COMMIT_SHA_THUC_CUA_LAB>'
    path: lab/delete
  destination:
    name: workload-retire
    namespace: offboard-lab
```

Thay commit placeholder, tạo project rồi hai Application trong cluster quản lý. Không bật automated sync và không thêm bất kỳ Namespace/PVC nào vào repo thử. Kiểm tra diff trước khi sync:

```bash
argocd app diff offboard-keep
argocd app sync offboard-keep
argocd app diff offboard-delete
argocd app sync offboard-delete
kubectl --context workload-retire -n offboard-lab get configmaps
```

Ghi lại UID của hai ConfigMap trước thử nghiệm. UID giúp phân biệt “resource cũ vẫn còn” với “resource đã bị xóa rồi tạo lại cùng tên”.

## 13. Lab: xóa Application nhưng giữ ConfigMap

Kiểm tra `offboard-keep` không có nguồn tự tạo lại và đúng destination. Đọc finalizer live:

```bash
kubectl --context management -n argocd get application offboard-keep \
  -o jsonpath='{.metadata.finalizers}'
kubectl --context workload-retire -n offboard-lab get configmap keep-probe \
  -o jsonpath='{.metadata.uid}'
```

Xóa theo nhánh non-cascade:

```bash
argocd app delete offboard-keep --cascade=false
```

Sau đó kiểm tra hai phía:

```bash
kubectl --context management -n argocd get application offboard-keep
kubectl --context workload-retire -n offboard-lab get configmap keep-probe \
  -o jsonpath='{.metadata.uid}'
```

Kỳ vọng Application không còn, ConfigMap vẫn còn và giữ nguyên UID đã ghi. Một lỗi đọc do mất kết nối không được xem là resource đã mất hoặc còn; cần kết nối đủ để xác nhận.

ConfigMap được giữ lại nhưng không còn Application quản lý. Ghi rõ nó thuộc người vận hành lab hoặc hệ thống nhận bàn giao. Trong môi trường thật, bước này phải đi kèm kiểm tra khả năng tiếp tục triển khai, xử lý drift và giữ an toàn dữ liệu; ConfigMap chỉ minh họa cơ chế giữ resource.

Không apply lại manifest Application cũ sau thử nghiệm nếu mục tiêu là giữ trạng thái đã ngừng quản lý. Nếu có một nguồn GitOps liên tục apply manifest đó, điều kiện của lab đã không còn đúng và Application có thể được tạo lại.

## 14. Lab: cascade delete và đánh giá ApplicationSet liên quan

Với `offboard-delete`, xem resource tree và xác nhận chỉ có `delete-probe` thuộc phạm vi xóa. Giữ credential/kết nối tới đích hoạt động:

```bash
argocd app resources offboard-delete
argocd app delete offboard-delete --cascade
```

Đợi xử lý xóa hoàn tất rồi đọc lại:

```bash
kubectl --context management -n argocd get application offboard-delete
kubectl --context workload-retire -n offboard-lab get configmap delete-probe
kubectl --context workload-retire -n offboard-lab get configmap keep-probe
```

Kỳ vọng `offboard-delete` và `delete-probe` không còn, còn `keep-probe` vẫn có. Chỉ tiếp tục gỡ đăng ký khi đã kiểm kê rằng không còn Application khác hoặc nguồn nào tiếp tục cần nó. ConfigMap giữ lại cần có owner và đường truy cập sau gỡ.

Đối với ApplicationSet dùng Cluster generator, bổ sung một đánh giá riêng trước khi thay nhãn/xóa Secret:

| Thay đổi đầu vào | Policy/finalizer cần đọc | Kết quả phải dự kiến trước |
|---|---|---|
| Secret không còn hoặc không khớp selector | Policy cho phép delete, Application có finalizer | Application có thể bị xóa và dẫn tới cleanup resource |
| Mất phần tử nhưng policy hiệu lực là create-update | Application cũ vẫn tồn tại | Có thể còn Application cần xử lý thủ công |
| Application bị xóa nhưng không có resource deletion finalizer | Policy retention và các cơ chế khác | Resource có thể còn và cần owner |
| Xóa ApplicationSet cha | ownerReference, finalizer cha/con, propagation | Không suy kết quả chỉ từ applicationsSync |

Bảng này không thay phép thử thực tế trên bản cài, nhưng buộc người thực hiện giải thích trước chuỗi tác động. Nếu cần diễn tập ApplicationSet, dùng một tập riêng chỉ chứa resource lab và kiểm tra finalizer live trước khi rút phần tử. Không lấy việc hai Application độc lập vừa hoạt động đúng để suy rằng mọi luồng ApplicationSet có cùng hành vi.

Sau khi lab hoàn tất, có thể dọn riêng `keep-probe` bằng người vận hành đã nhận ownership nếu không cần giữ nữa. Đây là thao tác dọn resource được quyết định riêng, không phải một tác dụng ngầm của non-cascade delete.

## 15. Xử lý lỗi, khôi phục và tiêu chí kết thúc

| Hiện tượng | Kiểm tra nguyên nhân | Hướng xử lý theo mục tiêu đã chọn |
|---|---|---|
| Application Terminating | API đích, quyền delete, resource/finalizer con | Khôi phục điều kiện cleanup hoặc chọn retention có đánh giá |
| Cluster biến mất nhưng CLI báo lỗi | Bước xóa đăng ký và bước cleanup RBAC riêng | Xác định trạng thái hai phía, xử lý phần còn thiếu |
| Đăng ký xuất hiện lại | Git/secret controller/automation vẫn khai báo | Sửa nguồn sở hữu, không lặp lại xóa live |
| Application xuất hiện lại | ApplicationSet, App of Apps, pipeline | Điều chỉnh nguồn cha và policy vòng đời |
| Resource bị giữ ngoài dự kiến | Delete/Prune option, finalizer, operator | Xác định owner, cleanup hoặc giữ có chủ đích |
| Resource mất ngoài dự kiến | Cascade, generator removal, namespace deletion | Dừng tác động tiếp và phục hồi từ nguồn/backup phù hợp |
| Không thể diff/sync sau khi phục hồi Secret | Credential, CA, server/name, project hoặc quyền đã đổi | Đối chiếu toàn bộ cấu hình kết nối và nguồn tham chiếu |

Nếu cluster còn tồn tại và cần khôi phục quản lý, chuẩn bị lại đăng ký với đúng identity, endpoint, CA, tên tham chiếu và credential hợp lệ. Nhưng trước khi bật lại đối soát, xem desired state hiện tại có chứa thao tác prune/delete hoặc revision mới chưa được đánh giá không. Khôi phục kết nối có thể làm những thay đổi đang chờ trở nên thực thi được.

Khôi phục Cluster Secret không phục hồi tự động workload đã bị xóa, dữ liệu storage hoặc tài nguyên cloud đã cleanup. Khôi phục Application cũng không phải rollback dữ liệu. Chọn nguồn manifest và backup phù hợp rồi kiểm tra kết quả thực tế.

Không gỡ finalizer chỉ vì thấy Terminating lâu. Cần biết finalizer đang bảo đảm điều gì và hậu quả nếu bỏ qua cleanup. Nếu quyết định giữ resource và gỡ quản lý thủ công, ghi lại các resource được bỏ lại, owner mới và công việc còn thiếu. Không xóa toàn bộ finalizer của nhiều Application bằng một vòng lặp chung.

Một lần ngừng quản lý hoàn tất khi: kết quả giữ/xóa workload đúng quyết định; Application và nguồn tạo lại đã được xử lý; dữ liệu và phụ thuộc có bằng chứng bàn giao hoặc cleanup; đăng ký/credential/RBAC cũ không còn quyền ngoài kế hoạch; inventory và giám sát đã cập nhật; không còn finalizer kẹt hoặc ngoại lệ chưa có owner.

Thứ tự hợp lý thường là đánh giá ảnh hưởng, kiểm soát nguồn mong muốn, xử lý Application/workload, kiểm chứng kết quả rồi mới thu hồi kết nối không còn cần. Nếu có sự cố credential cần thu hồi ngay, ưu tiên xử lý sự cố theo quy trình tương ứng và ghi rõ cleanup còn thiếu để hoàn tất sau. Mục tiêu cuối cùng là ngừng quản lý có kết quả giải thích được, thay vì chỉ làm một dòng cluster biến mất khỏi giao diện.