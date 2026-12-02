# Phân biệt đồng bộ toàn Application và selective sync

## 1. Cùng một revision, phạm vi triển khai có thể khác nhau

Một commit có thể đồng thời thay đổi Deployment, Service và ConfigMap của ứng dụng. Khi Argo CD phát hiện các khác biệt này, người vận hành có thể yêu cầu đồng bộ toàn Application hoặc chỉ chọn một số resource. Hai lựa chọn tạo ra phạm vi operation khác nhau, dù đều sử dụng cùng một revision nguồn.

Giả sử commit B đổi cả ConfigMap `frontend-settings` và `backend-settings`. Nếu chỉ đồng bộ `frontend-settings`, cluster có thể ở trạng thái kết hợp: frontend đã theo B, backend vẫn theo A. Operation chọn lọc có thể thành công trong phạm vi của nó, còn Application vẫn `OutOfSync` vì backend chưa được cập nhật.

Đây là điểm cần nắm trước khi dùng selective sync: kết quả operation và mức độ đồng bộ toàn ứng dụng trả lời hai câu hỏi khác nhau. Một operation hoàn thành không tự chứng minh toàn bộ manifest của commit đã được triển khai.

Sau bài học, bạn cần biết cách chọn phạm vi phù hợp, đọc trạng thái sau operation, phân biệt resource selection với `ApplyOutOfSyncOnly`, và đưa Application trở lại trạng thái nhất quán sau một lần đồng bộ có giới hạn.

## 2. “Toàn Application” được hiểu trong phạm vi nào?

Đồng bộ toàn Application nghĩa là yêu cầu xử lý tập trạng thái đích của Application mà không tự giới hạn operation vào một danh sách resource được chọn. Mặc định, Argo CD áp dụng các object thuộc ứng dụng; sync options, hooks và chính sách prune tiếp tục ảnh hưởng tới cách operation diễn ra.

Phạm vi này không phải toàn cluster hoặc toàn namespace. Nó cũng không mặc nhiên bao gồm mọi object do Kubernetes controller tạo ra. Ví dụ, nếu manifest đích chứa Deployment thì ReplicaSet và Pod do Deployment controller tạo thường là các tài nguyên liên quan trong cây quan sát, không phải những manifest độc lập được người vận hành chọn triển khai từ Git.

| Cấp phạm vi | Ví dụ | Điều cần phân biệt |
|---|---|---|
| Argo CD server | Nơi quản lý nhiều Application | Một lần sync theo tên không tự đồng bộ tất cả Application |
| Application | `shop-lab` | Là ranh giới operation đang thảo luận |
| Resource trực tiếp trong tập đích | Deployment, ConfigMap, Service | Có thể được chọn cho selective sync |
| Resource do controller sinh ra | Pod của Deployment | Việc chọn một Pod trong cây không tương đương chọn manifest Deployment |
| Application con | Một Application được Application cha quản lý | Áp dụng object Application con không đồng nghĩa workload bên trong đã đồng bộ xong |

Nếu Application có nhiều source, tập đích được tạo từ các nguồn đó theo cấu hình của Application. “Toàn Application” không có nghĩa là chỉ một repository. Ngược lại, chọn resource không trở thành một cơ chế triển khai riêng cho từng source; phải xem resource cuối cùng được render và danh tính thực tế của nó.

Đồng bộ đầy đủ cũng không mang nghĩa bắt mọi Pod khởi động lại. Những field thực sự thay đổi và hành vi của Kubernetes controller quyết định tác động lên workload.

## 3. Selective sync là chọn resource cho một operation

Selective sync cho phép người vận hành chọn một phần resource bằng UI hoặc CLI. Các resource không được chọn có thể tiếp tục khác với trạng thái mong muốn, dù cùng thuộc một commit.

Hai đặc điểm quan trọng được tài liệu chính thức nêu rõ: hooks không chạy trong selective sync, và lần sync đó không được ghi thành bản ghi deployment history để rollback về chính trạng thái chọn lọc ấy. Xem [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

Không nên diễn giải việc thiếu deployment history thành không có bất kỳ dấu vết nào. Operation hiện tại/gần nhất, kết quả resource và log hoặc audit theo cấu hình vẫn là những nguồn quan sát khác. Deployment history có mục đích riêng; nó không phải bản sao đầy đủ của mọi hoạt động vận hành.

Lựa chọn resource không sửa commit, không xóa resource khỏi Application và không đổi đích mong muốn lâu dài. Khi đối soát tiếp theo diễn ra, Argo CD vẫn xem xét tập manifest đầy đủ theo cấu hình nguồn. Nếu resource chưa chọn còn khác biệt, Application có thể vẫn cần đồng bộ.

Do đó, selective sync phù hợp với một tác vụ có phạm vi và lý do rõ ràng, kèm kế hoạch xử lý phần còn lại. Nó không tự chia một release lớn thành nhiều release độc lập đã được kiểm chứng.

## 4. Ba cơ chế dễ bị gọi chung là “chỉ sync một phần”

Cần tách ba câu hỏi: operation nhắm tới Application nào, người vận hành có chọn resource cụ thể không, và Argo CD có bỏ qua object vốn đã đồng bộ không?

| Cách thực hiện | Cách xác định phạm vi resource | Hooks và deployment history |
|---|---|---|
| Sync toàn Application theo luồng thông thường | Không truyền danh sách resource để giới hạn operation | Sử dụng luồng sync thông thường theo cấu hình; có thể ghi history khi thành công |
| Selective sync theo resource | Người vận hành chọn resource cụ thể | Có giới hạn riêng đã nêu ở phần selective sync |
| Toàn Application với `ApplyOutOfSyncOnly=true` | Argo CD bỏ qua việc áp dụng lại object đã đồng bộ theo kết quả so sánh | Theo tài liệu hiện hành, hooks vẫn chạy và sync vẫn được ghi history |

`ApplyOutOfSyncOnly` dùng kết quả so sánh để giảm số object phải áp dụng, hữu ích khi Application lớn. Nó không phải danh sách resource do người vận hành tự chọn. Tài liệu [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only) phân biệt rõ hành vi này với selective sync.

Ví dụ khai báo tùy chọn ở Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ApplyOutOfSyncOnly=true
```

Đây là một phần cấu hình Application, không phải manifest đầy đủ. Khi sử dụng, phải giữ các field hiện có và cập nhật qua nơi thực sự quản lý Application. Nếu Application được sinh bởi ApplicationSet hoặc được một Application cha quản lý, sửa trực tiếp object sinh ra có thể bị bộ quản lý đó ghi lại.

Bật tùy chọn này không có nghĩa bật automated sync. “Khi nào bắt đầu operation” và “operation áp dụng những object nào” là hai quyết định khác nhau. Cấu hình automated sync được mô tả riêng trong [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Trong CLI hiện hành, cũng có thể yêu cầu áp dụng riêng những resource đang khác biệt cho một lần sync:

```sh
argocd app sync shop-lab --argocd-context lab-argocd --apply-out-of-sync-only
```

Nếu đồng thời thêm bộ lọc resource, đừng lấy thuộc tính của `ApplyOutOfSyncOnly` để kết luận operation đó đã trở thành sync toàn Application. Kiểm tra yêu cầu thực tế và thử nghiệm đúng phiên bản đang vận hành.

## 5. Đồng bộ toàn Application bằng CLI và UI

Ví dụ tối thiểu cho một Application:

```sh
argocd app sync shop-lab --argocd-context lab-argocd
```

Trước lệnh này, phải kiểm tra server, Application, destination, revision, diff và sync options. `lab-argocd` là tên context minh họa đã đăng nhập; nó chọn Argo CD server cho CLI thông thường, không phải namespace đích.

Trong UI, mở đúng Application, xem diff rồi mở bảng Sync. Kiểm tra tập resource được đưa vào operation. Muốn thực hiện luồng toàn Application, hãy bảo đảm không còn một bộ chọn giới hạn từ thao tác trước đó. Tên và vị trí checkbox có thể khác giữa phiên bản, nên đọc danh sách resource và tùy chọn thay vì chỉ nhớ vị trí nút.

Prune là một quyết định riêng. Lệnh tối thiểu không thể hiện yêu cầu cho phép prune bằng cờ `--prune`. Tuy nhiên, cần đọc cả cấu hình Application và annotation resource để hiểu hành vi operation; không suy luận chỉ từ độ dài dòng lệnh.

Trong luồng thông thường, hooks có thể điều phối kiểm tra trước triển khai, thao tác chính và kiểm tra sau triển khai. Ví dụ, PreSync thất bại có thể chặn việc tiếp tục áp dụng manifest chính; PostSync có thể thực hiện một bài kiểm tra sau khi điều kiện yêu cầu đã đạt. Các phase và wave được mô tả trong [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Full sync vẫn không phải một giao dịch nguyên tử. Nếu một phần đã thay đổi rồi phần khác lỗi, cần xác định trạng thái thực tế của những resource đã xử lý. Không mặc định mọi thứ đã tự hoàn tác.

## 6. Chọn chính xác resource bằng CLI

Cờ `--resource` nhận định dạng `GROUP:KIND:NAME`. Với core API group, phần group để trống nhưng giữ dấu hai chấm đầu. Namespace có thể được đưa vào phần tên khi cần phân biệt các resource trùng tên ở nhiều namespace.

```sh
argocd app sync shop-lab --argocd-context lab-argocd --resource :ConfigMap:frontend-settings
```

Ví dụ chọn hai resource:

```sh
argocd app sync shop-lab --argocd-context lab-argocd --resource :ConfigMap:frontend-settings --resource apps:Deployment:frontend
```

Ví dụ chỉ rõ namespace của resource:

```sh
argocd app sync shop-lab --argocd-context lab-argocd --resource :ConfigMap:shop-lab/frontend-settings
```

`apps` trong ví dụ Deployment là API group, không phải `apps/v1`. Kind cần đúng với resource. Hãy lấy danh tính từ manifest đã render và trạng thái Application thay vì đoán từ tên file trong Git. Cách viết bộ lọc và ví dụ namespace có trong [tham chiếu `argocd app sync`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

CLI còn hỗ trợ ký tự đại diện, biểu thức loại trừ và bộ lọc theo label của resource. Các cách đó có thể mở rộng hoặc thu hẹp tập chọn nhiều hơn dự kiến. Khi chưa cần, dùng tên cụ thể giúp việc xem xét operation dễ hơn.

Đừng nhầm `-l/--selector`, dùng để chọn các Application theo label, với `--label`, dùng để lọc resource trong lệnh sync. Một sai khác nhỏ ở đây có thể biến thao tác trên một resource thành thao tác trên nhiều Application.

Nếu Application nằm ngoài namespace Argo CD mặc định, dùng `--app-namespace` theo cấu hình hệ thống để chỉ ra namespace chứa đối tượng Application. Cờ đó không thay thế phần namespace của resource và không đổi `spec.destination.namespace`.

## 7. Đọc kỹ cả trường hợp “đã chọn đủ tất cả”

Không chỉ đếm số resource được chọn rồi kết luận operation tương đương sync thông thường. Cách yêu cầu được gửi cũng có thể ảnh hưởng tới hành vi.

Trong mã nguồn Argo CD v3.6.3, một sync request có danh sách resource không rỗng khiến luồng xử lý bỏ qua hooks; điều kiện ghi revision history của operation thành công cũng yêu cầu danh sách đó rỗng. Vì vậy, một lệnh CLI truyền tường minh bộ lọc để khớp toàn bộ resource hiện tại vẫn cần được xem xét như yêu cầu có lựa chọn resource, thay vì suy luận từ số resource trùng khớp. Xem [controller/sync.go tại v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/controller/sync.go).

Chi tiết này không phải hướng dẫn dựa vào phần triển khai nội bộ để vận hành thường ngày. Nó giải thích vì sao cần dùng đúng luồng thao tác cho mục tiêu mong muốn. Nếu cần sync toàn Application với hooks, hãy dùng luồng sync toàn Application và kiểm tra sync strategy cùng các tùy chọn đang có.

Với UI, không suy đoán payload chỉ từ chữ “Select all”. Một phiên bản giao diện có thể tối ưu cách gửi yêu cầu. Khi quy trình phụ thuộc vào hành vi hooks/history, xác nhận bằng tài liệu và kiểm thử trên phiên bản thật của hệ thống, cùng kết quả operation quan sát được.

## 8. Tác động tới phụ thuộc và tính nhất quán của release

Giả sử một release gồm ba thay đổi có quan hệ:

- ConfigMap bổ sung field cấu hình phiên bản mới.
- Deployment sử dụng image mới cần field đó.
- Service đổi cổng để phù hợp với image mới.

Nếu chỉ triển khai Deployment, Pod có thể chạy mã mới trong khi cấu hình và đường truy cập vẫn ở trạng thái cũ. Nếu chỉ triển khai Service, traffic có thể được định tuyến theo giả định chưa phù hợp với workload đang chạy. Đây là quan hệ do ứng dụng thiết kế; việc cùng nằm trong một commit không tự tạo một giao dịch đồng bộ cho chúng.

Waves chỉ có thể điều phối những gì thực sự nằm trong phạm vi operation, theo cơ chế của Argo CD. Một resource bị bỏ khỏi lựa chọn không tự được thêm lại chỉ vì resource khác cần nó. Vì vậy, trước selective sync, viết rõ tập resource phụ thuộc cần đồng bộ cùng nhau và cách xác minh tính tương thích với phần chưa thay đổi.

Cũng cần phân biệt tài nguyên tồn tại với tác động lên ứng dụng. Một ConfigMap mới trong API không bảo đảm mọi tiến trình đang chạy đã sử dụng cấu hình mới. Cách ứng dụng đọc cấu hình là một phần cần kiểm chứng riêng.

Nếu đội thường xuyên phải chọn cùng một nhóm resource để triển khai độc lập, hãy xem lại ranh giới Application và vòng đời phát hành. Một Application quá rộng có thể buộc người vận hành dùng bộ lọc như một quy trình phát hành cố định nhưng thiếu mức truy vết và kiểm soát cần thiết.

## 9. Operation thành công, Application vẫn OutOfSync

Sau selective sync, đọc trạng thái ở hai phạm vi:

| Câu hỏi | Nguồn quan sát |
|---|---|
| Những resource được chọn đã xử lý thành công chưa? | Operation details và kết quả từng resource |
| Còn resource nào khác với tập đích không? | So sánh và sync status của toàn Application |
| Workload có đạt điều kiện health không? | Resource health và trạng thái controller |
| Chức năng người dùng có đúng không? | Kiểm tra chức năng, log, metric và dữ liệu liên quan |

Các lệnh quan sát cơ bản:

```sh
argocd app get shop-lab --argocd-context lab-argocd --show-operation
argocd app get shop-lab --argocd-context lab-argocd --refresh
argocd app diff shop-lab --argocd-context lab-argocd
```

Lệnh đầu cho biết operation gần đây. Refresh cập nhật dữ liệu quan sát; nó không có nghĩa gửi một selective sync mới. Các cờ xem operation và refresh được mô tả trong [tham chiếu `argocd app get`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Không dùng một trạng thái `Healthy` để phủ nhận phần `OutOfSync`. Các resource đang chạy có thể còn khỏe theo tiêu chí health nhưng chưa đúng release mong muốn. Ngược lại, một ứng dụng có thể đồng bộ manifest xong nhưng workload chưa khỏe.

Nếu chạy `app wait --sync` cho toàn Application sau khi cố ý để một resource chưa đồng bộ, điều kiện chờ có thể chưa đạt. Đó là kết quả phù hợp với trạng thái một phần, không phải lý do tự động thử lại operation cũ. Cần kiểm tra phần còn lại trước khi quyết định bước kế tiếp. Tham khảo [các điều kiện của `argocd app wait`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

## 10. History và kế hoạch khôi phục

Deployment history nên được đọc cùng revision và thời điểm của những operation tương ứng:

```sh
argocd app history shop-lab --argocd-context lab-argocd
```

Lệnh này hiển thị lịch sử triển khai Application, theo [tham chiếu `argocd app history`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/). Không xem nó như bản chụp toàn bộ cluster hoặc cơ sở dữ liệu.

Giả sử lần full sync gần nhất ở commit A, còn một selective sync vừa đưa riêng ConfigMap sang B. Không được ghi nhận rằng toàn Application đã triển khai B chỉ vì operation chọn lọc có trạng thái thành công. Trạng thái kết hợp cần được mô tả trực tiếp trong biên bản.

Nếu cần khôi phục sau selective sync, có thể phải cập nhật Git để mô tả lại trạng thái muốn đạt hoặc dùng quy trình triển khai lại phù hợp. Một bản ghi full sync cũ vẫn có ý nghĩa theo phạm vi của nó, nhưng không có nghĩa có bản ghi rollback riêng cho trạng thái hỗn hợp vừa tạo.

Trước mọi hành động khôi phục, đọc trạng thái hiện tại, xác định resource đã thay đổi và đánh giá tác động dữ liệu. Triển khai lại YAML cũ không tự đảo ngược migration, tác động ra hệ thống bên ngoài hoặc dữ liệu đã được ứng dụng ghi.

Mục tiêu là đưa hệ thống tới một trạng thái mong muốn được hiểu và truy vết được, đồng thời xử lý nguyên nhân phải triển khai một phần. Không chỉ tìm cách làm nhãn tổng hợp chuyển màu.

## 11. Selective sync không thay thế chính sách prune và quyền

Việc không chọn một resource trong operation hiện tại không phải chính sách giữ lại resource lâu dài. Những lần sync sau, automation hoặc thao tác xóa Application vẫn tuân theo cấu hình và quyền tương ứng.

Tương tự, chọn một resource không mặc nhiên cho phép xóa nó. Prune cần được xem xét riêng, cùng vòng đời, quyền sở hữu và các tùy chọn như `Prune=false` hoặc yêu cầu xác nhận. Đừng gộp `--prune` vào một lệnh selective sync chỉ để xử lý một phần chênh lệch không liên quan.

Bộ lọc resource cũng không phải ranh giới phân quyền. Nó thể hiện ý định của operation được yêu cầu, không tự làm giảm quyền tài khoản hoặc quyền Argo CD có ở destination cluster. Những giới hạn truy cập cần được thể hiện trong RBAC, AppProject và Kubernetes authorization phù hợp.

Nếu automated sync đang bật, các resource cố ý chưa chọn có thể được operation tự động sau đó đưa về tập đích. Muốn quan sát trạng thái một phần trong lab, phải dùng Application có chính sách thủ công và không có automation khác triển khai thay đổi. Không tắt automation của hệ thống dùng chung chỉ để thử bài học.

## 12. Bài thực hành: hai ConfigMap và một lần sync có giới hạn

### Chuẩn bị môi trường

Dùng Application lab tên `selective-sync-lab`, trỏ tới thư mục Git `labs/selective-sync`, với destination namespace `selective-sync-lab`. Namespace và Application đã được tạo trước. Application dùng đồng bộ thủ công, không có hooks, không bật `ApplyOutOfSyncOnly`, không có bộ quản lý khác liên tục áp dụng các ConfigMap này.

Tài khoản đã đăng nhập đúng Argo CD context `lab-argocd`; Kubernetes context `lab-cluster` trỏ tới destination cluster để đọc kết quả. Thay hai tên context minh họa bằng giá trị thật của lab. Các lệnh Sync dưới đây sẽ ghi lên cluster khi bạn chạy; chỉ thực hiện ở phạm vi lab đã xác nhận.

Bài không cần Deployment, image hay dữ liệu bí mật. Hai ConfigMap độc lập giúp nhìn rõ phạm vi operation. Chúng không dùng để chứng minh hooks có chạy hay không; hành vi hooks phải được kiểm chứng riêng nếu quy trình triển khai thật dựa vào hooks.

### Bước 1: triển khai trạng thái A đầy đủ

Tạo file `frontend.yaml` trong thư mục nguồn:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: frontend-settings
data:
  release: release-a
```

Tạo file `backend.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: backend-settings
data:
  release: release-a
```

Manifest không đặt namespace; Application phải đưa chúng vào destination namespace đã chuẩn bị. Commit và push trạng thái này, ghi lại commit A. Sau khi refresh, kiểm tra manifest đã render và tập resource đúng hai ConfigMap.

Thực hiện full sync ban đầu:

```sh
argocd app get selective-sync-lab --argocd-context lab-argocd --refresh
argocd app diff selective-sync-lab --argocd-context lab-argocd
argocd app sync selective-sync-lab --argocd-context lab-argocd
```

Đọc operation và cả hai ConfigMap:

```sh
argocd app get selective-sync-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n selective-sync-lab get configmap frontend-settings backend-settings -o yaml
argocd app history selective-sync-lab --argocd-context lab-argocd
```

Cả hai ConfigMap phải có `release-a`. Ghi lại history ban đầu nếu hệ thống lưu deployment history; cấu hình giới hạn lịch sử có thể làm bản ghi cũ không được giữ. Không phụ thuộc vào một số ID cố định.

### Bước 2: thay đổi cả hai ConfigMap trong Git

Đổi `data.release` của cả hai file thành `release-b`, commit và push. Ghi lại commit B. Không đổi tên, namespace hoặc loại resource. Refresh Application, xem diff và đọc live ConfigMap:

```sh
argocd app get selective-sync-lab --argocd-context lab-argocd --refresh
argocd app diff selective-sync-lab --argocd-context lab-argocd
kubectl --context lab-cluster -n selective-sync-lab get configmap frontend-settings backend-settings -o yaml
```

Kỳ vọng target của cả hai đã là B, live của cả hai vẫn A. Nếu live đã đổi, kiểm tra chính sách sync và tác nhân khác trước khi tiếp tục. Giữ branch không có commit mới trong lúc thực hành để tránh so sánh hai operation sử dụng các revision khác nhau.

### Bước 3: chỉ đồng bộ frontend

Kiểm tra Application, revision và diff một lần nữa rồi gửi yêu cầu chọn đúng ConfigMap:

```sh
argocd app sync selective-sync-lab --argocd-context lab-argocd --resource :ConfigMap:selective-sync-lab/frontend-settings
```

Trong UI, thao tác tương đương là chọn đúng `frontend-settings` cho operation và kiểm tra không đưa `backend-settings` vào tập chọn. Chỉ dùng một đường đi UI hoặc CLI cho bước này.

Sau đó đọc lại:

```sh
argocd app get selective-sync-lab --argocd-context lab-argocd --show-operation
argocd app get selective-sync-lab --argocd-context lab-argocd --refresh
kubectl --context lab-cluster -n selective-sync-lab get configmap frontend-settings backend-settings -o yaml
argocd app history selective-sync-lab --argocd-context lab-argocd
```

Quan sát từng kết quả thay vì giả định lệnh thành công là đủ. Kỳ vọng frontend đã có `release-b`, backend vẫn `release-a`, và phần khác biệt của backend vẫn tồn tại khi so sánh toàn Application.

### Bước 4: giải thích trạng thái trung gian

| Resource hoặc chỉ báo | Sau trạng thái A | Sau selective sync frontend tại B |
|---|---|---|
| Target frontend | `release-a` | `release-b` |
| Live frontend | `release-a` | `release-b` |
| Target backend | `release-a` | `release-b` |
| Live backend | `release-a` | `release-a` |
| Toàn Application | Đã khớp A sau reconcile | Còn khác biệt ở backend |

Trong biên bản, ghi “đã đồng bộ frontend tới B; backend còn A”. Không ghi “đã triển khai release B đầy đủ”. Nếu một chức năng cần cả hai giá trị cùng B thì phải kiểm tra tính tương thích trước khi tạo trạng thái trung gian như vậy ở hệ thống thật.

Việc không xuất hiện một bản ghi deployment mới cho trạng thái chọn lọc phù hợp với cơ chế đã học. Đừng dùng thiếu bản ghi đó để kết luận operation chưa chạy; live resource và operation details cho biết phần thay đổi đã xảy ra.

### Bước 5: đồng bộ toàn Application tới B

Xác nhận revision nguồn vẫn là commit B, sau đó bỏ bộ lọc resource:

```sh
argocd app diff selective-sync-lab --argocd-context lab-argocd
argocd app sync selective-sync-lab --argocd-context lab-argocd
argocd app get selective-sync-lab --argocd-context lab-argocd --show-operation
argocd app get selective-sync-lab --argocd-context lab-argocd --refresh
kubectl --context lab-cluster -n selective-sync-lab get configmap frontend-settings backend-settings -o yaml
argocd app history selective-sync-lab --argocd-context lab-argocd
```

Kỳ vọng cả hai live ConfigMap đều có `release-b` và không còn chênh lệch dữ liệu lab sau khi reconcile cập nhật. Kiểm tra revision operation thực tế cùng kết quả từng resource. Nếu lịch sử được lưu, đối chiếu bản ghi triển khai đầy đủ B với trạng thái trung gian ở bước trước.

Bài không yêu cầu xóa namespace hoặc Application. Dọn môi trường theo quy trình vòng đời lab đã chọn và hiểu rõ chính sách xóa/prune trước khi thực hiện.

## 13. Chọn cơ chế theo mục đích

| Mục đích | Hướng lựa chọn |
|---|---|
| Phát hành một thay đổi có nhiều resource phụ thuộc nhau | Xem toàn bộ diff và dùng luồng sync đầy đủ cùng các bước kiểm chứng đã thiết kế |
| Giảm áp lực API của Application rất lớn | Đánh giá `ApplyOutOfSyncOnly` và tác động thực tế, đo lường trên môi trường phù hợp |
| Cần xử lý riêng một resource trong tình huống đã hiểu | Selective sync có thể phù hợp nếu đã xác định phụ thuộc, truy vết và kế hoạch đưa phần còn lại về trạng thái mong muốn |
| Muốn bỏ qua một hook đang thất bại | Điều tra nguyên nhân và hợp đồng của hook trước khi thay đổi quy trình |
| Một nhóm resource phải phát hành độc lập thường xuyên | Xem lại ranh giới Application và cấu trúc release |

Không có số lượng resource tối thiểu khiến selective sync tự an toàn. Một ConfigMap duy nhất cũng có thể là cấu hình chung của nhiều workload. Ngược lại, một Application chỉ chứa các object lab độc lập giúp thử cơ chế mà không tạo quan hệ dữ liệu khó đánh giá.

Trước selective sync, cần có câu trả lời cụ thể cho: vì sao chỉ chọn tập này, tập còn lại đang ở trạng thái nào, thành công được kiểm tra bằng gì và khi nào ứng dụng trở về một trạng thái được mô tả đầy đủ trong nguồn.

## 14. Những cách hiểu sai cần sửa

**“Operation succeeded nghĩa là toàn bộ release đã được triển khai.”** Kết luận phải gắn với phạm vi operation. Hãy kiểm tra trạng thái toàn Application và live resource còn lại.

**“Chọn hết resource bằng nhiều cờ thì chắc chắn giống lệnh không có bộ lọc.”** Cần xem cách request được biểu diễn và hành vi phiên bản. Dùng đúng luồng thao tác cho mục tiêu triển khai đầy đủ.

**“Chỉ áp dụng object OutOfSync cũng luôn bỏ qua mọi bước trước/sau.”** Không suy ra điều đó từ số lượng object. Cần phân biệt tối ưu theo kết quả so sánh với resource selection.

**“Không chọn resource đồng nghĩa bảo vệ resource khỏi mọi thay đổi sau này.”** Bộ chọn hiện tại không thay thế cấu hình vòng đời, quyền hoặc chính sách của operation sau.

**“Không có bản ghi history nghĩa là resource chưa thay đổi.”** Hãy đọc live state và operation details, không chỉ một nguồn quan sát.

**“Selective sync là cách sửa lâu dài cho Application quá lớn.”** Nếu dùng lặp lại như quy trình release thường xuyên, cần thiết kế lại phạm vi và cách truy vết thay đổi.

## 15. Câu hỏi tự kiểm tra

1. Git đổi hai ConfigMap nhưng operation chỉ chọn một. Có thể operation thành công trong khi Application vẫn `OutOfSync` không? Hãy mô tả giá trị target/live của từng ConfigMap.
2. Tại sao cần phân biệt danh sách resource trong request với số object được áp dụng thành công?
3. `--selector` chọn Application khác gì `--resource` chọn manifest trong Application?
4. `ApplyOutOfSyncOnly` giải quyết mục đích nào, và vì sao không nên dùng tên “selective” một cách chung chung cho cả hai cơ chế?
5. Nếu một Deployment mới cần ConfigMap mới nhưng chỉ Deployment được chọn, bạn phải kiểm tra hợp đồng nào của ứng dụng?
6. Sau selective sync, cần ghi nhận gì để người trực ca tiếp theo hiểu trạng thái hiện tại?
7. Khi một nhóm resource thường xuyên phải triển khai độc lập, quyết định kiến trúc nào đáng xem lại?

Một câu trả lời tốt phải chỉ ra được phạm vi operation, phần chưa đồng bộ, các đầu vào revision thực tế và kế hoạch hoàn tất hoặc khôi phục. Việc dùng đúng nút hoặc đúng cú pháp chỉ là một phần của thao tác triển khai có thể kiểm chứng.