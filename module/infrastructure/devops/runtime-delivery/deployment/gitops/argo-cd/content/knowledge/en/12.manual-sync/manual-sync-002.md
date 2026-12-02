# Sử dụng UI hoặc `argocd app sync` để đồng bộ

## 1. Mục tiêu của một lần đồng bộ thủ công

Một thay đổi đã được merge vào Git chưa đồng nghĩa thay đổi đó đã chạy trên Kubernetes. Với Application dùng chính sách đồng bộ thủ công, Argo CD vẫn quan sát nguồn, tạo manifest mong muốn và so sánh với cluster. Người vận hành quyết định thời điểm bắt đầu một sync operation.

Ví dụ, Git đã đổi ConfigMap từ `message: release-a` sang `message: release-b`, còn cluster vẫn giữ `release-a`. Application có thể hiển thị `OutOfSync`. Người vận hành kiểm tra đúng commit, đúng môi trường và phần chênh lệch, sau đó đồng bộ bằng UI hoặc CLI. Hai cách này cùng yêu cầu Argo CD thực hiện operation; không cần thực hiện cả hai cho cùng một thay đổi.

Sau bài học, bạn cần làm được các việc sau:

- Xác định đúng Argo CD server, Application, nguồn và đích trước khi đồng bộ.
- Thực hiện một lần sync bằng UI hoặc `argocd app sync`.
- Đọc kết quả operation, kết quả từng resource và trạng thái ứng dụng sau đó.
- Nhận biết trường hợp phải sửa nguồn, quyền hoặc môi trường trước khi thử lại.

Trọng tâm là một Application đã tồn tại. Việc cài Argo CD, kết nối repository, tạo Application và thiết kế quy trình phê duyệt là các bước chuẩn bị riêng.

## 2. Phân biệt sync với các thao tác quan sát

| Thao tác | Mục đích | Có yêu cầu triển khai thay đổi lên resource đích không? |
|---|---|---|
| Refresh | Cập nhật dữ liệu so sánh và trạng thái Application | Không phải yêu cầu sync |
| Hard refresh | Làm mới thêm cache manifest đích | Không phải yêu cầu sync |
| Diff | Xem khác biệt giữa trạng thái mong muốn và trạng thái đang chạy | Không |
| Sync | Khởi tạo operation áp dụng trạng thái được chọn | Có |
| Wait | Chờ những điều kiện trạng thái được chỉ định | Không khởi tạo sync |
| Rollback | Triển khai lại một trạng thái triển khai trước đó theo cơ chế rollback | Là operation riêng, cần xem xét trạng thái nguồn |

Refresh có thể khiến bạn nhìn thấy thay đổi mới trong Git. Bấm Refresh liên tục không thay cho Sync. Ngược lại, nếu Application đang bật automated sync, một lần reconcile có thể dẫn tới đồng bộ tự động theo chính sách đó. Khi thực hành đồng bộ thủ công, hãy xác nhận chính sách thực tế trước khi quan sát hành vi. Tham khảo chức năng các cờ refresh trong [lệnh `argocd app get`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Một lần sync cũng không sửa commit trong repository. Nếu bạn triển khai một revision khác với revision Application đang theo dõi, việc so sánh tiếp theo vẫn dựa trên cấu hình nguồn hiện hành của Application.

## 3. Xác nhận danh tính và phạm vi trước khi thao tác

Tên `payment` có thể xuất hiện ở cả môi trường thử nghiệm và sản xuất. Chỉ kiểm tra tên ứng dụng là chưa đủ. Trước khi đồng bộ, ghi lại:

1. Địa chỉ Argo CD server và tài khoản đang đăng nhập.
2. Tên Application, namespace chứa Application và AppProject của nó.
3. Repository, đường dẫn hoặc chart, cùng revision của từng nguồn.
4. Cluster đích và namespace đích.
5. Sync policy, sync options và các annotation ảnh hưởng tới operation.

Namespace chứa đối tượng Application thuộc phía quản lý Argo CD. Namespace đích chứa workload được triển khai. Hai namespace này có thể khác nhau. Cờ `--app-namespace` dùng để chọn namespace của Application khi hệ thống hỗ trợ Application ở nhiều namespace; nó không đổi đích triển khai workload.

Trong chế độ CLI thông thường kết nối Argo CD API server, Argo CD context và Kubernetes context là hai cấu hình khác nhau. Lệnh sau liệt kê các Argo CD context đã cấu hình:

```sh
argocd context
```

Các ví dụ tiếp theo chỉ định `--argocd-context lab-argocd` để làm rõ server được sử dụng. Hãy thay `lab-argocd` bằng context thật đã đăng nhập. Không suy luận rằng đổi context của `kubectl` sẽ tự chuyển đích của Application. Đích đó nằm trong `spec.destination` và được Argo CD sử dụng khi đồng bộ. Cách liệt kê/chọn context được mô tả trong [tài liệu `argocd context`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_context/).

## 4. Đọc nguồn, manifest và diff

Giả sử Application lab có tên `manual-sync-lab`. Đầu tiên cập nhật dữ liệu và xem thông tin của nó:

```sh
argocd app get manual-sync-lab --argocd-context lab-argocd --refresh
argocd app get manual-sync-lab --argocd-context lab-argocd -o yaml
argocd app manifests manual-sync-lab --argocd-context lab-argocd
argocd app diff manual-sync-lab --argocd-context lab-argocd
```

Thông tin Application giúp xác nhận nguồn và đích. Manifest cho biết đầu ra thực tế sau khi Helm, Kustomize hoặc công cụ tương ứng render. Diff giúp xác định field nào sẽ thay đổi so với live resource. Không chỉ đọc file YAML nguồn rồi bỏ qua các tham số override hay quá trình render.

Khi đọc diff, trả lời ba câu hỏi: resource nào được tạo, resource nào được cập nhật và resource nào chỉ còn ở cluster nhưng không còn trong tập đích? Đặc biệt chú ý thay đổi namespace, selector, tên resource và thông tin lưu trữ. Một đổi tên có thể trở thành tạo resource mới và để lại resource cũ cần xử lý riêng.

Lệnh diff có thể trả mã khác không khi phát hiện khác biệt. Trong script, cần phân biệt trường hợp có diff với lỗi lấy dữ liệu hoặc render; tài liệu hiện hành quy định mã `1` cho khác biệt và `2` cho lỗi chung. Ngoài ra, `argocd app diff` bỏ qua Kubernetes Secret, nên không dùng việc không thấy Secret trong diff để kết luận dữ liệu Secret không thay đổi. Xem [tham chiếu `argocd app diff`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Không đưa dữ liệu bí mật từ manifest hoặc đầu ra chẩn đoán vào biên bản chia sẻ rộng rãi. Với bài lab này, chỉ dùng ConfigMap chứa chuỗi minh họa.

## 5. Đồng bộ bằng giao diện web

Luồng cơ bản trong UI là mở Application, chọn **Sync**, kiểm tra bảng tùy chọn rồi chọn **Synchronize**. Tên nút và vị trí hiển thị có thể thay đổi giữa các phiên bản. Luồng này được giới thiệu trong [Getting Started của Argo CD](https://argo-cd.readthedocs.io/en/stable/getting_started/).

Thực hiện theo trình tự sau:

1. Mở đúng địa chỉ Argo CD, tìm và mở `manual-sync-lab`.
2. Xác nhận project, repository, path/chart và destination ngay trong chi tiết Application.
3. Làm mới dữ liệu khi cần, xem diff và ghi nhận revision đang được hiển thị.
4. Bấm **Sync** để mở bảng cấu hình operation.
5. Kiểm tra revision và tập resource được chọn. Với bài lab, đồng bộ toàn bộ Application.
6. Kiểm tra các tùy chọn như prune, force, replace và dry run. Chỉ bật tùy chọn có mục đích rõ ràng.
7. Bấm **Synchronize** một lần, sau đó theo dõi operation vừa được tạo.

Nếu bảng hiển thị nhiều revision do Application có nhiều source, phải đọc đúng source tương ứng. Không xem một commit Git của kho values như thể đó là phiên bản Helm chart.

Sau khi xác nhận, mở thông tin operation và các resource liên quan. Tìm trạng thái thành công/thất bại, thông báo lỗi, resource đã áp dụng và resource chưa xử lý. Chỉ nhìn màu tổng hợp trên danh sách Applications dễ bỏ qua một hook đang chờ hoặc một resource bị từ chối.

Không mặc định mọi màn hình xác nhận đều chọn toàn bộ resource. Nếu trước đó bạn đã chọn một số resource trong cây, hãy kiểm tra phạm vi được đưa vào bảng Sync. Việc chọn một phần có ý nghĩa khác với đồng bộ toàn Application.

## 6. Đồng bộ bằng CLI

Sau khi đã kiểm tra nguồn, đích và diff, lệnh tối thiểu cho một Application là:

```sh
argocd app sync manual-sync-lab --argocd-context lab-argocd
```

Lệnh này yêu cầu Argo CD bắt đầu sync. Nó không gọi `kubectl apply` từ máy của bạn để triển khai trực tiếp vào destination cluster. Argo CD thực thi operation bằng cơ chế và quyền truy cập cluster được cấu hình cho hệ thống.

Ví dụ cố ý chọn một Application theo tên. CLI còn hỗ trợ nhiều tên, selector hoặc project. Khi mới vận hành, tránh sao chép một lệnh chọn hàng loạt chỉ để tiết kiệm thao tác: số Application nằm trong phạm vi là một phần của quyết định triển khai.

Mặc định không thêm `--async` trong luồng học này. Nếu dùng `--async`, CLI gửi yêu cầu rồi tiếp tục mà không chờ sync hoàn tất; bước quan sát và chờ kết quả vẫn cần được thực hiện sau đó. Một yêu cầu được server chấp nhận chưa chứng minh workload đã hoạt động. Các dạng lệnh và tùy chọn được mô tả trong [tham chiếu `argocd app sync`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Không giả định CLI luôn hỏi xác nhận tương tác. Hãy hoàn tất kiểm tra trước lệnh thay đổi trạng thái. Nếu phiên bản đang dùng hỗ trợ `--preview-changes`, có thể dùng nó để xem diff và xác nhận trong cùng luồng CLI; vẫn phải hiểu revision, phạm vi và sync options.

## 7. Chọn đúng revision cho operation

Khi `targetRevision` trỏ tới branch như `main`, branch có thể tiến thêm commit trong khoảng thời gian từ lúc xem diff tới lúc gửi yêu cầu sync. Người vận hành cần biết lần triển khai được duyệt là triển khai đầu branch tại thời điểm chạy hay một commit cụ thể.

Với Application một nguồn Git, có thể yêu cầu sync theo revision đã chọn:

```sh
argocd app sync manual-sync-lab --argocd-context lab-argocd --revision COMMIT_DA_DUYET
```

`COMMIT_DA_DUYET` là chỗ giữ chỗ, phải thay bằng revision thật đã kiểm tra. Dùng đầy đủ commit SHA khi quy trình cần định danh chính xác commit. Kiểm tra manifest và diff ở chính revision đó bằng các tùy chọn revision được CLI phiên bản đang dùng hỗ trợ. Không dùng diff của commit A để duyệt operation triển khai commit B.

Cờ `--revision` chọn revision cho lần sync và vẫn giữ các parameter override. Nó không tự chuyển `spec.source.targetRevision` sang commit đó và không tạo commit mới trong Git. Nếu Application tiếp tục theo `main`, một lần so sánh sau có thể hiển thị `OutOfSync` với đầu branch mới hơn. Muốn thay đổi đích mong muốn lâu dài, cập nhật cấu hình nguồn qua nơi quản lý Application.

Với nhiều nguồn, cần ánh xạ từng revision tới source tương ứng. CLI hỗ trợ `--revisions` kết hợp `--source-positions` hoặc `--source-names`; vị trí source bắt đầu từ 1. Chỉ dùng cú pháp phù hợp với phiên bản CLI/server và xác nhận đủ các nguồn liên quan. Xem các ví dụ nhiều nguồn trong [lệnh sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Một commit Git cố định cũng chưa đảm bảo image tag, dependency từ xa hay chart bên ngoài bất biến. Hồ sơ triển khai nên nhận diện những đầu vào thực tế quan trọng với ứng dụng.

## 8. Hiểu các tùy chọn trước khi bật

| Tùy chọn hoặc cơ chế | Ý nghĩa cần xem xét |
|---|---|
| Prune | Cho phép xóa resource do Application quản lý nhưng không còn thuộc tập manifest đích, theo chính sách áp dụng |
| Dry run | Xem trước việc áp dụng, giúp phát hiện một số vấn đề trước khi ghi lên cluster |
| Force / Replace | Thay đổi cách xử lý resource; có thể dẫn đến thay thế hoặc tái tạo và gây gián đoạn |
| Sync options của Application/resource | Vẫn có thể tác động dù dòng lệnh bạn gõ rất ngắn |
| Resource selection | Giới hạn operation vào tập resource được chọn |

Trong bài lab cập nhật một ConfigMap giữ nguyên tên, không cần bật prune. Ở ứng dụng thật, không prune khi đã xóa manifest khỏi Git có thể để lại tài nguyên cũ. Chọn prune là quyết định về vòng đời resource, không phải cách làm cho mọi trạng thái `OutOfSync` biến mất.

Đừng thêm force hoặc replace chỉ vì một lần sync báo lỗi. Lỗi immutable field cần được đánh giá theo vòng đời workload và dữ liệu; lỗi quyền cần sửa quyền phù hợp; lỗi render cần sửa đầu vào. Đổi cách áp dụng không giải quyết mọi nhóm lỗi.

Dry run hữu ích để thăm dò, nhưng kết quả đó không bảo đảm rollout, health check, kết nối dịch vụ và nghiệp vụ sẽ thành công khi triển khai thật. Admission, trạng thái cluster và các controller có thể thay đổi giữa hai thời điểm.

Trước operation, kiểm tra cả `spec.syncPolicy.syncOptions` và annotation `argocd.argoproj.io/sync-options` trên resource. Các tùy chọn về apply, prune, validation hoặc xử lý namespace cần được hiểu theo tài liệu của phiên bản đang chạy. Xem [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

## 9. Theo dõi operation và trạng thái sau sync

Sau khi gửi yêu cầu, dùng các lệnh quan sát:

```sh
argocd app get manual-sync-lab --argocd-context lab-argocd --show-operation
argocd app wait manual-sync-lab --argocd-context lab-argocd --sync --health --timeout 60
argocd app get manual-sync-lab --argocd-context lab-argocd --refresh
```

`app wait` ở đây chờ đồng thời điều kiện sync và health trong tối đa 60 giây theo tùy chọn đã truyền. Nó không phát lệnh sync mới. Nếu hết thời gian, quay lại đọc trạng thái và thông báo; việc chờ thất bại không phải bằng chứng rằng mọi thay đổi đã bị hủy. Chi tiết các điều kiện chờ có trong [tham chiếu `argocd app wait`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

Đọc kết quả theo ba lớp:

- **Operation:** yêu cầu vừa gửi đang chạy, đã thành công hay đã thất bại? Revision được sử dụng là gì?
- **Resource:** resource nào đã được tạo/cập nhật, resource nào lỗi và thông báo cụ thể là gì?
- **Ứng dụng:** trạng thái so sánh hiện tại, health của workload và kiểm tra chức năng thực tế ra sao?

`Synced` nói về so sánh manifest theo quy tắc của Argo CD. `Healthy` là đánh giá health theo các loại resource và customization đã cấu hình. Hai trạng thái này không thay thế kiểm tra đường đi người dùng, truy cập database hoặc tính đúng đắn của dữ liệu.

Một operation có thể thành công, rồi Git thay đổi tiếp và Application lại `OutOfSync`. Vì vậy, khi ghi nhận kết quả, luôn kèm revision và thời điểm. Không đối chiếu trạng thái hiện tại với một operation cũ mà bỏ qua thay đổi nguồn sau đó.

## 10. Không coi sync là giao dịch nguyên tử

Một Application có thể chứa nhiều resource. Resource A đã được áp dụng thành công nhưng resource B bị admission webhook từ chối. Lần sync thất bại không tự biến toàn bộ cluster về trạng thái trước operation. Người vận hành phải kiểm tra phần đã thay đổi.

Ứng dụng còn có thể sử dụng hooks, phases và waves để điều phối thứ tự và chờ điều kiện. Khi operation lâu hơn dự kiến, xác định nó đang chờ resource hoặc hook nào thay vì lập tức gửi lại lệnh. Xem [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Mất kết nối CLI, đóng cửa sổ terminal hoặc hết thời gian chờ ở máy khách không đủ để kết luận controller đã dừng operation. Hãy kết nối lại, đọc operation đang chạy và quyết định bước tiếp theo từ trạng thái thật.

Khi cần dừng operation đang chạy, Argo CD có lệnh riêng:

```sh
argocd app terminate-op manual-sync-lab --argocd-context lab-argocd
```

Chỉ sử dụng sau khi xác nhận đúng operation và tác động của việc dừng. Terminate là yêu cầu chấm dứt operation, không phải rollback những thay đổi đã được áp dụng. Các Kubernetes controller vẫn có thể tiếp tục xử lý resource đã tạo. Xem [tham chiếu `argocd app terminate-op`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

Nếu phải khôi phục, đánh giá trạng thái hiện tại rồi chọn cập nhật Git, triển khai lại revision phù hợp hoặc quy trình rollback đã thiết kế. Đừng giả định triển khai lại manifest cũ sẽ đảo ngược được migration dữ liệu hay tác động bên ngoài cluster.

## 11. Đồng bộ chọn lọc là một quyết định riêng

UI và CLI cho phép chọn một phần resource để đồng bộ. Điều đó có thể cần thiết trong một tình huống được đánh giá rõ, nhưng dễ tạo trạng thái kết hợp: Deployment mới sử dụng ConfigMap cũ hoặc workload đã đổi mà Service chưa đổi.

Theo tài liệu selective sync, operation chọn lọc không được ghi vào deployment history như một lần sync toàn bộ, nên không có bản ghi đó để rollback; hooks cũng không chạy. Vì vậy, không dùng selective sync như cách rút ngắn tùy ý một quy trình có kiểm tra trước/sau bằng hook. Xem [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

Bài thực hành dưới đây dùng một Application chỉ có ConfigMap và đồng bộ toàn bộ Application. Việc cấu hình chỉ áp dụng resource `OutOfSync` cũng cần được phân biệt với việc người vận hành tự chọn một danh sách resource; hãy đọc cơ chế cụ thể thay vì suy luận từ tên hiển thị trong UI.

## 12. Bài thực hành: đưa ConfigMap từ Git lên cluster

### Điều kiện chuẩn bị

Dùng một repository và namespace dành cho lab. Application `manual-sync-lab` đã tồn tại, trỏ tới thư mục `labs/manual-sync`, có destination namespace `manual-sync-lab` và đang dùng đồng bộ thủ công. Namespace đích đã được tạo theo cách quản trị lab của bạn. Tài khoản có quyền xem và sync Application; Argo CD có quyền quản lý ConfigMap ở đích.

Đây là bài thao tác có ghi lên cluster khi bạn thực sự chạy Sync. Chỉ thay tên/context bằng môi trường lab đã xác nhận. Những lệnh trong bài không tự tạo repository, namespace hoặc Application.

### Bước 1: chuẩn bị trạng thái A trong Git

Trong thư mục nguồn `labs/manual-sync`, tạo file `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: manual-sync-demo
data:
  message: release-a
```

Manifest không đặt namespace để Application đưa resource vào destination namespace. Commit và push file vào revision mà Application theo dõi. Ghi lại commit A. Trong UI hoặc CLI, refresh Application rồi kiểm tra manifest đã render, destination và diff.

Nếu đây là lần triển khai đầu tiên, ConfigMap sẽ chưa tồn tại ở cluster. Trạng thái ban đầu có thể cho thấy resource thiếu và Application chưa đồng bộ. Điều cần xác nhận là tập đích chứa đúng một ConfigMap lab.

### Bước 2: đồng bộ trạng thái A

Chọn một trong hai đường đi:

- **UI:** mở đúng Application, chọn Sync, kiểm tra revision và danh sách resource, giữ tùy chọn phù hợp với lab rồi Synchronize.
- **CLI:** chạy lệnh sau sau khi đã kiểm tra diff.

```sh
argocd app sync manual-sync-lab --argocd-context lab-argocd
argocd app get manual-sync-lab --argocd-context lab-argocd --show-operation
```

Xác nhận operation thành công. Dùng context Kubernetes đúng của destination cluster để đọc ConfigMap:

```sh
kubectl --context lab-cluster -n manual-sync-lab get configmap manual-sync-demo -o yaml
```

`lab-cluster` là tên context minh họa và phải thay bằng context thật. Kết quả cần chứa `data.message: release-a`. Lệnh `kubectl get` này chỉ kiểm tra live resource; nó không thay cho bước sync của Argo CD.

### Bước 3: đổi sang trạng thái B trong Git

Sửa đúng field dữ liệu trong file nguồn:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: manual-sync-demo
data:
  message: release-b
```

Commit và push thay đổi, ghi lại commit B. Refresh Application, xem diff rồi đọc lại ConfigMap trong cluster. Với chính sách thủ công và chưa có tác nhân khác triển khai thay đổi, target là `release-b` còn live vẫn là `release-a`.

Khoảng chờ này là điểm chính của bài học: Argo CD đã nhìn thấy trạng thái mong muốn mới nhưng người vận hành chưa bắt đầu operation đưa nó lên cluster. Nếu live đã thành `release-b`, kiểm tra automated sync, automation khác hoặc thao tác của người khác trước khi diễn giải kết quả.

### Bước 4: đồng bộ trạng thái B và kiểm chứng

Dùng UI hoặc CLI, kiểm tra lại commit B và sync toàn Application. Sau đó quan sát:

```sh
argocd app get manual-sync-lab --argocd-context lab-argocd --show-operation
argocd app wait manual-sync-lab --argocd-context lab-argocd --sync --health --timeout 60
kubectl --context lab-cluster -n manual-sync-lab get configmap manual-sync-demo -o yaml
```

Kết quả cần xác nhận operation đã áp dụng revision dự kiến, ConfigMap có `release-b` và phần chênh lệch tương ứng đã hết sau khi dữ liệu so sánh cập nhật. Nếu Application chỉ có ConfigMap, đừng diễn giải health thành bằng chứng một dịch vụ nghiệp vụ đã chạy: bài lab không tạo dịch vụ đó.

Không xóa namespace để kết thúc bài. Nếu cần dọn lab, xử lý qua quy trình quản lý Application/resource đã chọn và hiểu rõ chính sách xóa, prune cùng quyền sở hữu. Chỉ xóa file khỏi Git chưa chắc đã xóa live ConfigMap khi chưa thực hiện operation cho phép prune.

## 13. Xử lý các lỗi thường gặp

| Hiện tượng | Hướng kiểm tra đầu tiên |
|---|---|
| UI không có quyền Sync hoặc CLI báo permission denied | Danh tính đăng nhập, Argo CD RBAC, project và Application đúng phạm vi |
| Server nhận yêu cầu nhưng ConfigMap bị forbidden | Quyền Kubernetes của kết nối destination cluster, namespace và loại resource |
| Không lấy được repository hoặc render lỗi | Repository access, revision/path/chart, tham số render và thông báo conditions |
| Báo một operation khác đang chạy | Đọc operation hiện tại; tránh gửi thêm yêu cầu trước khi biết nó đang làm gì |
| Sync bị cửa sổ thời gian chặn | Sync windows của AppProject và chính sách cho phép manual sync |
| Apply thành công nhưng health chưa đạt | Trạng thái controller, events, hook và readiness của resource liên quan |
| Sync xong vẫn OutOfSync | Revision mới, resource chưa prune, selective sync, field bị controller khác đổi hoặc quy tắc diff |
| CLI mất kết nối | Kết nối lại rồi đọc operation và live state trước khi chạy lại |

Quyền sync ở Argo CD và quyền ghi Kubernetes là hai lớp khác nhau. Có quyền gửi operation không bảo đảm mọi resource đều được Kubernetes chấp nhận.

Manual sync cũng chịu sync windows theo cấu hình project. Một số window có thể cho phép thao tác thủ công, một số không. Không coi việc bấm nút hoặc chuyển sang CLI là cách vượt qua cửa sổ bị chặn. Xem [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

Mỗi lần thử lại nên gắn với một nguyên nhân đã hiểu và một thay đổi sửa lỗi cụ thể. Lặp lại cùng lệnh, đổi thêm force hoặc bật prune khi chưa đọc lỗi có thể làm phạm vi tác động lớn hơn mà không xử lý được nguyên nhân.

## 14. Ghi nhận một lần triển khai có thể truy vết

Một biên bản ngắn nên chứa tên server/context, Application/project/destination, revision của các nguồn, phạm vi resource, tùy chọn quan trọng, thời điểm bắt đầu/kết thúc, kết quả operation và bằng chứng kiểm tra sau triển khai. Với lab, hai commit A/B và giá trị ConfigMap trước/sau là đủ để giải thích luồng.

Phân biệt ba thông tin trong biên bản: revision Application được cấu hình theo dõi, revision operation thực sự sử dụng và trạng thái live được kiểm tra sau operation. Chúng có thể không trùng nhau khi branch tiếp tục thay đổi hoặc operation triển khai một revision cụ thể.

Giữ kết quả từng resource khi có lỗi một phần. Câu ghi nhận “sync failed” thiếu thông tin để người tiếp theo biết ConfigMap đã đổi nhưng Deployment chưa đổi. Với hệ thống có hooks hoặc dữ liệu, ghi nhận cả các bước đã chạy và tác động cần kiểm tra bên ngoài Kubernetes.

## 15. Câu hỏi tự kiểm tra

1. Refresh có đưa ConfigMap mới lên cluster trong Application dùng đồng bộ thủ công không?
2. `--argocd-context` và `kubectl --context` ảnh hưởng tới những kết nối nào?
3. Vì sao phải kiểm tra revision trong bảng Sync sau khi đã xem diff?
4. Một lần wait hết 60 giây có tự hủy operation đang chạy không?
5. Khi một resource apply thành công và resource khác lỗi, có thể xem cluster đã tự trở lại toàn bộ trạng thái trước đó không?
6. Vì sao selective sync có thể phá vỡ giả định của quy trình dùng hooks?
7. Sync thành công và `Healthy` có đủ để kết luận chức năng nghiệp vụ đúng không?

Đáp án cốt lõi: refresh chỉ cập nhật dữ liệu quan sát; context Argo CD chọn server quản lý còn context Kubernetes chọn cluster cho lệnh Kubernetes tương ứng; revision có thể di chuyển theo branch; hết thời gian chờ không chứng minh operation đã dừng; sync không phải giao dịch tự hoàn tác toàn bộ; selective sync không chạy hooks theo cơ chế đã nêu; và trạng thái Argo CD cần được bổ sung bằng kiểm tra chức năng phù hợp.