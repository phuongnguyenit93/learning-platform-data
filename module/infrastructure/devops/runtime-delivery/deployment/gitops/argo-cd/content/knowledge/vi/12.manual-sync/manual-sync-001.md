# Xem trước phạm vi và revision trước khi chạy sync

Một lần sync thủ công cần trả lời rõ hai câu hỏi: “Argo CD sẽ lấy cấu hình nào?” và “Những resource nào sẽ chịu tác động?”. Nút Sync hoặc lệnh `argocd app sync` chỉ là điểm bắt đầu operation. Quyết định triển khai phải dựa trên Application, nguồn đã render, revision cụ thể, trạng thái sống và các lựa chọn thực thi.

Trong bài này, bạn xây dựng quy trình xem trước cho một Application thử nghiệm, từ xác minh môi trường tới đọc diff, chốt revision và kiểm tra lựa chọn sync. Trọng tâm là làm cho việc sắp thực hiện có thể mô tả được bằng bằng chứng. Những lệnh có thể bắt đầu operation được tách khỏi phần chỉ đọc để người thực hành biết chính xác mình đang ở bước nào.

## 1. Hiểu phạm vi của việc xem trước

Trước sync, cần xác định ít nhất các thông tin sau:

| Nhóm thông tin | Câu hỏi cần trả lời |
| --- | --- |
| Danh tính | Đúng Argo CD server, Application và project chưa? |
| Đích triển khai | Cluster nào, namespace nào, có resource cấp cluster không? |
| Nguồn | Repository, path hoặc chart nào đang sinh manifest? |
| Revision | Branch/tag đang trỏ tới đâu, commit hoặc phiên bản nào sẽ được dùng? |
| Dữ liệu render | Helm values, parameter override, Kustomize overlay có đúng không? |
| Resource | Tạo mới, cập nhật, có thể prune những đối tượng nào? |
| Cách thực thi | Có hook, wave, replace, force hay lựa chọn đặc biệt nào không? |

Một lần xem trước tốt có thể mô tả ngắn gọn: “Đồng bộ toàn bộ catalog-dev vào cluster dev, namespace catalog-dev, từ commit X của repository Y; cập nhật image Deployment và một ConfigMap; không prune; có một PreSync Job kiểm tra tương thích”.

Mô tả “đưa bản mới nhất lên dev” còn thiếu revision, phạm vi resource và hành vi thực thi. Khi có sự cố, cũng khó xác định “mới nhất” là thời điểm nào.

## 2. Chuẩn bị môi trường thực hành

Sử dụng một Application thử nghiệm đã được tạo và có quyền đọc nguồn, đọc resource cùng quyền sync phù hợp. Ví dụ trong bài dùng:

~~~text
Application: catalog-dev
Namespace chứa Application: argocd
Namespace workload: catalog-dev
Nguồn: một Git repository chứa manifest hoặc overlay
Revision: một commit đầy đủ đã tồn tại trong repository
~~~

Tên Application và namespace trong ví dụ chỉ là giá trị minh họa. Thay bằng giá trị thật của môi trường thử nghiệm; bài không cung cấp một repository công khai để chạy nguyên trạng.

Với bài thực hành đồng bộ thủ công, nên dùng Application được cấu hình cho quy trình thủ công, không có operation khác đang chạy. Nếu auto-sync đang hoạt động, controller có thể triển khai revision mới trong khi bạn đang xem diff. Ghi nhận chính sách đó và phối hợp cách thực hành trong môi trường phù hợp; không mặc định rằng việc bạn chưa bấm Sync giữ nguyên toàn bộ cluster.

Kiểm tra phiên bản CLI và server, rồi xem trợ giúp của các lệnh sử dụng:

~~~shell
argocd version
argocd app get --help
argocd app diff --help
argocd app manifests --help
argocd app sync --help
~~~

Các cờ và cách hiển thị có thể thay đổi theo phiên bản. Đặc biệt, hãy kiểm tra khả năng chọn revision cho nhiều nguồn, tùy chọn preview và những giá trị mặc định mà bản cài đặt áp dụng.

## 3. Xác minh đúng Argo CD và đúng Application

Đầu tiên xem các context Argo CD đã cấu hình:

~~~shell
argocd context
~~~

Context Argo CD xác định nơi CLI gửi yêu cầu. Nó khác với kube-context của `kubectl`. Chuyển kube-context không tự chứng minh CLI Argo CD đang trỏ tới server tương ứng. Lệnh `argocd context` hỗ trợ liệt kê và chuyển context; có thể dùng `--argocd-context` để chỉ định context cho một lệnh khi cần. [Tham chiếu argocd context](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_context/)

Đọc Application cụ thể:

~~~shell
argocd app get catalog-dev --app-namespace argocd -o yaml
~~~

Trong kết quả, kiểm tra:

- `metadata.name` và `metadata.namespace`: danh tính của Application.
- `spec.project`: project áp dụng quyền và ràng buộc.
- `spec.destination`: cluster đích và namespace mặc định.
- `spec.source` hoặc `spec.sources`: một nguồn hay nhiều nguồn.
- `spec.syncPolicy`: auto-sync, retry và các sync option.
- `operation` cùng `status.operationState` nếu có: đang có yêu cầu hay operation nào liên quan.

Đừng suy ra môi trường từ hậu tố `-dev` trong tên. Một Application tên dev vẫn có thể được cấu hình trỏ nhầm cluster hoặc dùng values của production.

Namespace chứa Application cũng khác namespace workload. Cờ `--app-namespace argocd` định danh đối tượng Application; nó không giới hạn mọi resource được triển khai vào namespace `argocd`.

## 4. Đọc các revision theo đúng ngữ cảnh

Trong Application có thể đồng thời xuất hiện nhiều trường liên quan tới revision. Chúng trả lời những câu hỏi khác nhau:

| Vị trí thường gặp | Ý nghĩa cần đọc |
| --- | --- |
| `spec.source.targetRevision` | Revision mà cấu hình Application yêu cầu theo dõi |
| `status.sync.revision` | Revision được dùng trong lần so sánh trạng thái tương ứng |
| `status.sync.comparedTo` | Cấu hình nguồn/đích gắn với phép so sánh |
| `operation.sync.revision` | Revision của yêu cầu operation đang được ghi nhận, nếu có |
| `status.operationState.syncResult.revision` | Revision gắn với kết quả operation đang xem |
| `status.history` | Thông tin các lần triển khai được lưu trong lịch sử |

Không lấy revision của operation cũ rồi gắn cho spec vừa được sửa. Cũng không xem `status.sync.revision` như bằng chứng rằng toàn bộ tài nguyên sống đã triển khai thành công revision ấy. Đây là thông tin của phép so sánh; phải đọc thêm sync status, operation và resource cụ thể.

Với nhiều nguồn, các trường tương ứng thường là danh sách `revisions` và `sources`. Cần giữ ánh xạ giữa revision và đúng nguồn của cùng lần so sánh hoặc operation.

Ví dụ, `targetRevision: main` nói Application theo dõi branch main. Trạng thái so sánh có thể đã phân giải main thành commit A, trong khi operation gần nhất từng triển khai commit B. Cả hai cùng xuất hiện là điều có thể giải thích được; phải xác định bạn đang xem hiện tại hay lịch sử.

## 5. Nhận diện revision có thể thay đổi

Branch là một tham chiếu có thể di chuyển. Tag cũng có thể được chuyển nếu repository cho phép. Phiên bản chart là tên phiên bản của chart, không phải Git commit của repository chứa values.

Xét tình huống:

~~~text
09:00  Bạn xem diff với main -> commit A
09:03  Một pull request được merge, main -> commit B
09:05  Bạn chạy sync với main
~~~

Nếu operation phân giải main thành B, phần xem trước ở 09:00 không còn mô tả đúng manifest sẽ được dùng. Việc đã xem diff không khóa branch hoặc ngăn người khác merge.

Khi cần triển khai đúng nội dung đã xem, dùng cùng một Git commit đầy đủ cho các bước render, diff, dry-run và sync. Git commit pinning cố định nội dung trong repository ở commit đó, nhưng các parameter override của Application vẫn có thể ảnh hưởng kết quả. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/)

Cờ `--revision` của một operation không phải cách sửa vĩnh viễn `spec.source.targetRevision`. Sau operation, Application vẫn có thể tiếp tục theo dõi branch đang khai báo. Nếu mục tiêu là thay đổi nguồn trạng thái mong muốn lâu dài, sửa định nghĩa Application tại nguồn đang quản lý nó và xem xét lại chính sách đối soát.

Một commit cố định cũng chưa đóng băng mọi phụ thuộc: image tag có thể đổi nội dung, remote base có thể chưa pin, plugin có thể gọi nguồn ngoài hoặc chart dependency chưa được quản lý ổn định. Vì vậy, cần xem manifest render thực tế và những đầu vào liên quan.

## 6. Chốt bộ đầu vào sinh manifest

Revision chỉ có ý nghĩa khi đi cùng nguồn và các tham số render. Với một Application Git, bộ thông tin tối thiểu thường gồm:

~~~text
repoURL + revision + path
+ cấu hình Helm/Kustomize/plugin
+ giá trị override
+ destination và thông tin môi trường render có liên quan
~~~

Với chart từ Helm repository, kiểm tra `repoURL`, `chart` và `targetRevision` của chart. Với chart nằm trong Git, kiểm tra repository, commit và path tới chart. Đừng điền chart version vào chỗ cần Git SHA hoặc dùng Git branch làm phiên bản chart chỉ vì cả hai cùng nằm ở `targetRevision`.

Các điểm thường gây xem trước nhầm:

| Cấu hình | Ví dụ sai lệch |
| --- | --- |
| Path/overlay | Dùng `overlays/prod` trong Application dev |
| Helm valueFiles | Đọc đúng chart nhưng chọn file values khác môi trường |
| valuesObject/parameters | Override trên Application làm giá trị trong Git không còn là kết quả cuối |
| Kustomize images/patches | Image hoặc replicas được thay ở lớp khác |
| Plugin | Kết quả phụ thuộc biến môi trường hoặc nguồn ngoài |
| Multiple sources | Chart và values lấy từ hai revision không cùng đợt thay đổi |

Có thể dùng `argocd app get catalog-dev --show-params` để xem những tham số CLI hỗ trợ hiển thị, nhưng vẫn cần đọc cấu hình Application đầy đủ. Một màn hình parameters không thay thế toàn bộ nguồn render. [Tham chiếu argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

## 7. Cập nhật dữ liệu và xem manifest sẽ dùng

Yêu cầu cập nhật thông tin Application trước khi đọc kết quả:

~~~shell
argocd app get catalog-dev --app-namespace argocd --refresh --show-operation
~~~

Refresh phục vụ cập nhật đánh giá. Nó không đồng nghĩa bắt đầu một sync thủ công. Trong Application có auto-sync, controller vẫn có thể phản ứng theo chính sách tự động sau khi phát hiện thay đổi; đây là lý do phải biết chính sách đang hoạt động.

Chọn một commit thật từ repository triển khai. Các ví dụ PowerShell sau dùng biến để giữ cùng giá trị giữa các bước:

~~~powershell
$application = 'catalog-dev'
$applicationNamespace = 'argocd'
$revision = 'YOUR_FULL_GIT_COMMIT_SHA'

if ($revision -eq 'YOUR_FULL_GIT_COMMIT_SHA') {
    throw 'Hay thay revision bang commit day du co that trong repository'
}

argocd app manifests $application --app-namespace $applicationNamespace --revision $revision
~~~

`argocd app manifests` mặc định hiển thị manifest nguồn, có cờ chọn revision; lệnh cũng hỗ trợ chọn nguồn live hoặc các revision của nhiều source. [Tham chiếu argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

Đọc manifest đã render để trả lời:

- Tên, kind, namespace của resource có đúng ý định không?
- Image, replicas, cổng và selector có đúng không?
- ConfigMap/Secret reference có khớp đối tượng đã tồn tại hoặc sẽ được tạo không?
- Có Namespace, CRD, ClusterRole hay resource dùng chung nào không?
- Có annotation hook, wave hoặc sync option trên từng resource không?

Nếu lưu manifest làm bằng chứng, dùng nơi lưu phù hợp với nội dung thực tế. Manifest có thể chứa Secret hoặc cấu hình nhạy cảm; không đưa nguyên output vào một ghi chú công khai chỉ vì lệnh mang tính đọc.

## 8. Đọc diff theo tác động cụ thể

Với cùng biến revision:

~~~powershell
argocd app diff $application --app-namespace $applicationNamespace --revision $revision
~~~

Diff so sánh desired state ở revision đã chọn với live state theo cơ chế so sánh của Argo CD. Nó không phải phép so sánh hai commit Git. Một thay đổi trong diff có thể do commit mới, drift trực tiếp trong cluster hoặc cấu hình render thay đổi.

Phân loại từng đối tượng:

| Loại khác biệt | Cần xác minh |
| --- | --- |
| Chỉ có desired | Resource sẽ được tạo nếu thuộc phạm vi sync |
| Có cả hai, nội dung khác | Trường nào sẽ được cập nhật và tác động tới runtime |
| Chỉ có live, thuộc quản lý Application | Có phải ứng viên prune khi bật prune không? |
| Không thấy diff | Có đúng revision, đúng nguồn và đúng quy tắc so sánh không? |

Một bản diff image từ `catalog:1.4` sang `catalog:1.5` khác về tác động với diff selector của Service, quyền của ClusterRole hoặc kích thước volume. Đếm số dòng thay đổi không mô tả được mức ảnh hưởng.

Lệnh diff có mã thoát riêng cho “có khác biệt”; đó không tự động là lỗi render hay lỗi kết nối. Có thể chọn mã riêng bằng `--diff-exit-code` để script phân biệt kết quả. Tham chiếu CLI cũng ghi rằng Kubernetes Secret được bỏ qua trong output diff này; diff rỗng không chứng minh Secret không thay đổi. [Tham chiếu argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/)

Không dùng kết quả diff như một danh sách đầy đủ mọi thao tác sẽ xảy ra. Hook, chính sách sync và việc áp dụng lại resource còn cần được đọc riêng.

## 9. Xử lý mã thoát diff trong PowerShell

Nếu quy trình có script, không coi mọi mã khác 0 là “không nên có khác biệt”. Với một đợt triển khai, có diff thường là kết quả đang mong đợi.

Ví dụ đặt mã “có diff” thành 10, rồi kiểm tra ngay mã của lệnh:

~~~powershell
argocd app diff $application --app-namespace $applicationNamespace --revision $revision --diff-exit-code 10
$diffExitCode = $LASTEXITCODE

switch ($diffExitCode) {
    0 {
        Write-Output 'Khong thay khac biet theo phep so sanh nay'
    }
    10 {
        Write-Output 'Co khac biet; can doc va xac nhan pham vi'
    }
    default {
        throw "Khong the hoan tat diff. Exit code: $diffExitCode"
    }
}
~~~

Đoạn này chỉ phân loại kết quả. Nó không tự xác nhận nội dung phù hợp và không gọi sync. Vẫn phải đọc output cùng các đầu vào đã ghi nhận.

Nếu CLI đang dùng không hỗ trợ `--diff-exit-code` như ví dụ, xem trợ giúp của phiên bản đó và điều chỉnh cách xử lý. Không bỏ qua một mã lỗi chung rồi tiếp tục triển khai với giả định rằng “chắc chỉ là có diff”.

## 10. Xem phạm vi resource ngoài namespace mặc định

`spec.destination.namespace` là thông tin quan trọng nhưng không phải rào chắn bảo đảm Application chỉ tác động một namespace. Manifest có thể chỉ rõ namespace khác; resource cấp cluster vốn không thuộc namespace.

Đọc danh sách resource của Application:

~~~shell
argocd app resources catalog-dev --app-namespace argocd
~~~

Đối chiếu với manifest mục tiêu, vì danh sách hiện tại có thể khác với những đối tượng mới được thêm ở revision sắp triển khai. Xác định resource bằng group, kind, namespace và name; chỉ tên ngắn có thể bị trùng giữa nhiều namespace hoặc kind.

Ví dụ:

~~~text
apps / Deployment / catalog-dev / catalog-api
     / Service    / catalog-dev / catalog-api
     / ConfigMap  / catalog-dev / catalog-config
rbac.authorization.k8s.io / ClusterRole / <cluster> / catalog-reader
~~~

Cập nhật ClusterRole có thể ảnh hưởng nhiều workload đang dùng quyền đó. Tạo Namespace hay sửa CRD cũng có phạm vi khác với thay một ConfigMap riêng của ứng dụng.

Một lần sync toàn Application thường có phạm vi lớn hơn những resource đang hiển thị OutOfSync. Cần kiểm tra lựa chọn chỉ áp dụng resource khác biệt, các sync option và hook đang có. Đừng tự suy ra rằng “chỉ Deployment đỏ” nghĩa là operation chỉ chạm Deployment.

## 11. Đọc hook, wave và các phụ thuộc

Tìm các annotation sau trong manifest render:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "-1"
~~~

Một PreSync Job có thể chạy kiểm tra hoặc migration trước workload chính. Một PostSync Job có thể kiểm tra sau khi các điều kiện của phase trước hoàn tất. Vì vậy, scope phải tính cả hành vi của Job, chẳng hạn truy cập cơ sở dữ liệu hay gọi dịch vụ khác, không chỉ resource Kubernetes được tạo.

Hook và wave xác định thứ tự thực hiện. PreSync chạy trước phần sync chính; PostSync có điều kiện chờ các bước trước và tài nguyên đạt sức khỏe theo quy trình. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

Nếu người dùng chọn riêng một vài resource trong hộp thoại hoặc dùng `--resource`, đó là selective sync. Theo tài liệu, selective sync không chạy hook và không được ghi như một lần sync có thể rollback trong history. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

Ví dụ cú pháp chọn resource, chỉ dùng khi đã xác định cần phạm vi ấy:

~~~shell
argocd app sync catalog-dev --resource apps:Deployment:catalog-dev/catalog-api
~~~

Đây là lệnh bắt đầu sync, không phải lệnh xem trước. Nó được đưa ở đây để nhận diện phạm vi khi đọc một kế hoạch hoặc lệnh do người khác đề xuất.

Chọn riêng Deployment có thể bỏ mất ConfigMap, Secret hoặc hook migration mà bản phát hành cần. Thu hẹp số resource không tự bảo đảm sự nhất quán. Cũng không đồng nhất lựa chọn resource thủ công với `ApplyOutOfSyncOnly`: hành vi hook và lịch sử cần đọc theo tài liệu của đúng phiên bản, không suy ra chỉ từ chữ “only”.

## 12. Kiểm tra các lựa chọn làm đổi cách sync

Có thể có tùy chọn ở cấp Application, annotation trên resource và cờ của lệnh. Đọc toàn bộ cấu hình liên quan trước khi kết luận kế hoạch thực thi.

| Lựa chọn | Điều cần xác minh trước operation |
| --- | --- |
| Prune | Resource live nào không còn trong desired và có thể bị xóa? |
| Replace | Vì sao cần create/replace thay vì cách apply đang dùng? |
| Force | Resource nào có thể phải xóa và tạo lại theo cấu hình tương ứng? |
| Server-side apply | Quyền sở hữu trường và hành vi áp dụng có thay đổi không? |
| ApplyOutOfSyncOnly | Phần nào được giới hạn; hook có hành vi gì ở bản đang chạy? |
| RespectIgnoreDifferences | Trường bị bỏ qua khi diff có được bảo toàn lúc sync không? |
| Retry và refresh khi retry | Có thay revision hoặc đầu vào trong lúc thử lại không? |

Không dùng force hoặc replace như cách mặc định để “cho sync chắc thành công”. Tài liệu Argo CD mô tả replace và force có thể dẫn tới việc tạo lại resource; cách áp dụng còn phụ thuộc tổ hợp sync option. Cùng tài liệu cũng phân biệt `ignoreDifferences` dùng cho so sánh với `RespectIgnoreDifferences` dùng khi đồng bộ. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

Giá trị mặc định cần được kiểm tra theo phiên bản và cấu hình. Chẳng hạn, mã nguồn hiện tại có cơ chế `syncPolicy.manualDefaults` cho một số lựa chọn sync thủ công; sự tồn tại trong nhánh phát triển không chứng minh bản của bạn đã hỗ trợ. Không suy luận “không gõ cờ” luôn đồng nghĩa một lựa chọn bị tắt. [Xử lý yêu cầu sync tại API server](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go)

Trong ví dụ thực hành không prune, bài sẽ chỉ rõ `--prune=false`. Điều đó kiểm soát lựa chọn prune của operation, nhưng không phủ nhận khả năng resource bị tạo lại do force/replace, bị hook thay đổi hoặc bị controller khác xử lý. Vẫn phải đọc các mục còn lại.

## 13. Phân biệt diff, dry-run và preview-changes

Ba công cụ có mục đích khác nhau:

| Công cụ | Giúp trả lời |
| --- | --- |
| `argocd app diff` | Desired và live khác nhau ở đâu theo phép so sánh? |
| `argocd app sync --dry-run` | Operation xem trước việc apply cho ra kết quả gì? |
| `argocd app sync --preview-changes` | Hiển thị diff trước rồi chờ người dùng quyết định có tiếp tục sync không? |

Dry-run không phải một lần triển khai workload thành công. Nó không chứng minh image tải được, readiness đạt, migration chạy đúng hay dịch vụ ngoài phản hồi được. Nó cũng không khóa live state cho một lần chạy sau.

Cần xem dry-run là yêu cầu thuộc luồng sync của Argo CD. Nó có thể tạo thông tin operation, cần quyền hoặc bị các ràng buộc sync chặn; không nên coi nó giống một lệnh chỉ in file tại máy cá nhân. Ý nghĩa xem trước việc apply của cờ và hành vi preview được mô tả trong [tham chiếu argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

`--preview-changes` là lệnh có thể dẫn tới sync thật sau khi người dùng tiếp tục. Nó không phải lựa chọn để chạy vô tư trong một script chỉ khảo sát. Trong một số phiên bản, nếu không tìm thấy diff thì luồng preview có thể kết thúc mà không khởi động operation; kiểm tra output thực tế thay vì mặc định operation đã chạy.

Ngay cả có bước hỏi xác nhận, preview cũng không phải giao dịch khóa Git, Application và cluster. Revision cố định cùng việc kiểm tra lại spec và scope giúp giảm sai lệch; trạng thái sống vẫn có thể thay đổi trong khoảng chờ.

## 14. Thực hiện một lượt xem trước có thể đối chiếu

Dùng lại biến của phần trước. Trước hết đọc dữ liệu Application mới nhất và giữ một bản ghi nội bộ về revision, source, destination và option:

~~~powershell
argocd app get $application --app-namespace $applicationNamespace --refresh --show-operation
argocd app get $application --app-namespace $applicationNamespace -o yaml
argocd app manifests $application --app-namespace $applicationNamespace --revision $revision
argocd app diff $application --app-namespace $applicationNamespace --revision $revision
~~~

Nếu đọc được toàn bộ kết quả và phạm vi đã rõ, có thể thực hiện dry-run trong Application thử nghiệm theo lựa chọn không prune:

~~~powershell
argocd app sync $application --app-namespace $applicationNamespace --revision $revision --dry-run --prune=false
~~~

Đọc từng resource, thông báo lỗi và revision của operation dry-run. Sau đó kiểm tra lại Application để phân biệt operation dry-run với lần sync thật trước đó:

~~~powershell
argocd app get $application --app-namespace $applicationNamespace --show-operation -o yaml
~~~

Không lấy phase Succeeded của một dry-run làm bằng chứng workload đã được cập nhật. Kiểm tra thuộc tính dry-run của operation và nguồn revision đi kèm.

Chỉ khi bước tiếp theo đã là triển khai thật trong môi trường được sử dụng cho bài thực hành, dùng lệnh sau với cùng revision và lựa chọn đã xem:

~~~powershell
argocd app sync $application --app-namespace $applicationNamespace --revision $revision --prune=false --dry-run=false --preview-changes
~~~

Lệnh này có thể áp dụng thay đổi sau bước tương tác. Đọc lại phần hiển thị; nếu revision, Application, scope hoặc tùy chọn khác với hồ sơ đã chuẩn bị, dừng luồng thực hành và xem lại đầu vào. Không thêm `--assumeYes` khi mục tiêu của bước này là xem và quyết định dựa trên nội dung cụ thể.

Nếu bài chỉ yêu cầu lập kế hoạch sync, kết thúc sau khi ghi nhận kết quả xem trước và không chạy lệnh triển khai thật. Sản phẩm của bước xem trước là kế hoạch có bằng chứng, không phải bắt buộc tạo thêm một operation.

## 15. Với Application có nhiều nguồn

Một Git SHA không đủ mô tả Application ghép chart với values từ repository khác. Lập bảng ánh xạ trước:

| Vị trí source | Danh tính | Revision phải ghi nhận |
| --- | --- | --- |
| 1 | Repository/chart cung cấp tài nguyên | Chart version hoặc Git commit phù hợp loại nguồn |
| 2 | Repository values dùng `ref` | Git commit đầy đủ |
| 3, nếu có | Nguồn manifest bổ sung | Revision cụ thể của chính nguồn đó |

Vị trí trong cờ `--source-positions` bắt đầu từ 1. Nếu thứ tự `spec.sources` bị thay đổi, phải lập lại ánh xạ; không dùng nguyên số vị trí từ một bản ghi cũ.

Ví dụ PowerShell xem trước hai nguồn, sau khi thay các giá trị giả định bằng revision thật:

~~~powershell
$chartRevision = 'YOUR_CHART_VERSION'
$valuesRevision = 'YOUR_VALUES_GIT_COMMIT_SHA'

argocd app manifests $application --app-namespace $applicationNamespace --revisions $chartRevision --source-positions 1 --revisions $valuesRevision --source-positions 2

argocd app diff $application --app-namespace $applicationNamespace --revisions $chartRevision --source-positions 1 --revisions $valuesRevision --source-positions 2
~~~

Để dry-run cùng bộ nguồn:

~~~powershell
argocd app sync $application --app-namespace $applicationNamespace --revisions $chartRevision --source-positions 1 --revisions $valuesRevision --source-positions 2 --dry-run --prune=false
~~~

Nếu chỉ cố định source 1 và bỏ source 2 đang theo dõi main, values vẫn có thể thay đổi giữa xem trước và sync. Ghi nhận toàn bộ bộ revision liên quan; không dùng một trường `revision` đơn để kết luận cả Application đã được cố định.

Các cờ chọn nhiều source có trong các tham chiếu [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/) và [app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/). Với bản CLI khác, xác nhận cú pháp trước khi dùng. Thêm nguồn thứ ba thì quy trình phải theo dõi cả nguồn đó, thay vì giữ nguyên ví dụ hai nguồn.

## 16. Đọc hộp thoại Sync trong giao diện

Tên tab và cách bố trí có thể khác theo phiên bản, nhưng trình tự kiểm tra vẫn tương tự:

1. Mở đúng Application và đọc project, cluster đích, namespace cùng nguồn.
2. Cập nhật thông tin khi cần, xem diff và manifest của revision dự kiến.
3. Mở hộp thoại Sync, kiểm tra revision của từng source.
4. Kiểm tra đang chọn toàn Application hay một tập resource.
5. Đọc trạng thái các lựa chọn prune, force, replace, apply và các option khác được hiển thị.
6. Đối chiếu resource sẽ tạo, cập nhật hoặc xóa với kế hoạch đã ghi.
7. Chỉ bắt đầu operation khi các giá trị đang hiển thị khớp phạm vi đã xác định.

Không chỉ nhìn trạng thái một checkbox. Một tùy chọn có thể được đặt ở Application hoặc annotation resource mà hộp thoại không trình bày toàn bộ chi tiết. Vì vậy, bước đọc manifest và cấu hình vẫn cần thiết.

Nếu thay revision trong hộp thoại, phần diff bạn xem trước đó có thể không còn tương ứng. Xem lại dữ liệu theo revision vừa chọn thay vì dựa vào ảnh chụp diff của giá trị cũ.

Nếu quyền sync hoặc sync window chặn thao tác, đọc thông báo và chính sách project. Sync windows có thể ảnh hưởng cả sync thủ công; quyền thực hiện thủ công trong một cửa sổ phải được cấu hình tương ứng. Không coi thao tác từ UI là đường bỏ qua các ràng buộc đó. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

## 17. Xác minh revision sau khi operation chạy

Xem trước giúp định nghĩa ý định; sau sync vẫn cần đối chiếu kết quả. Đọc lại:

~~~shell
argocd app get catalog-dev --app-namespace argocd --show-operation -o yaml
~~~

Trong kết quả operation vừa thực hiện, kiểm tra revision, nguồn, lựa chọn dry-run/prune, phase, thời gian và thông báo resource. Với nhiều nguồn, đối chiếu cả danh sách revisions và sources của cùng operation.

Không dựa riêng vào trạng thái Synced ở đầu màn hình để chứng minh đã triển khai commit đã chọn. Nếu Application tiếp tục theo dõi branch đang di chuyển, phép so sánh mới có thể hướng tới revision khác ngay sau operation. Giữ riêng bằng chứng operation và trạng thái so sánh hiện tại.

Có thể chờ sức khỏe với lệnh hỗ trợ bởi phiên bản đang dùng:

~~~shell
argocd app wait catalog-dev --app-namespace argocd --health --timeout 300
~~~

Lệnh wait giúp chờ điều kiện health, còn kết quả operation và kiểm thử ứng dụng vẫn cần được kiểm tra riêng. [Tham chiếu argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

Nếu operation thành công nhưng còn resource cần prune trong khi bạn chủ động tắt prune, Application có thể tiếp tục OutOfSync. Điều đó cần được giải thích từ kế hoạch, không tự bật prune để làm trạng thái chuyển xanh. Xem lại resource thừa, quan hệ sở hữu và quyết định xử lý phù hợp.

## 18. Bài thực hành và tiêu chí hoàn thành

Thực hành với một thay đổi nhỏ trong repository thử nghiệm, chẳng hạn đổi một image đã được xác nhận tồn tại và sửa một giá trị ConfigMap. Không thêm force, replace hoặc hook có tác động ngoài để hoàn thành bài cơ bản.

Thực hiện các bước sau:

1. Ghi nhận Application, namespace chứa Application, project và destination.
2. Chọn commit đầy đủ; ghi lại nguồn và các override ảnh hưởng render.
3. Xem manifest và diff ở đúng commit đó.
4. Liệt kê từng resource dự kiến tạo, cập nhật và có thể prune.
5. Xác nhận có hook, wave hoặc resource cấp cluster nào không.
6. Thực hiện dry-run nếu môi trường thực hành cho phép, đọc đúng operation dry-run.
7. Nếu có bước triển khai thật, chạy với cùng revision và lựa chọn đã ghi.
8. Đối chiếu revision operation, trạng thái resource và sức khỏe sau khi chạy.

Hoàn thành bài khi bạn có thể đưa cho một người khác bản ghi ngắn gồm nguồn/revision cụ thể, resource chịu tác động, các option thực thi và bằng chứng xem trước. Người đọc bản ghi phải phân biệt được branch được theo dõi, commit được chọn và revision của operation thực tế.

Câu hỏi tự kiểm tra:

- Nếu main có commit mới sau khi xem diff, lệnh sync hiện tại sẽ lấy commit nào?
- Nếu chỉ chọn Deployment, những phụ thuộc hoặc hook nào bị bỏ qua?
- Nếu diff không hiển thị Secret, bằng chứng nào còn cần đọc?
- Nếu đã dry-run thành công, điều gì vẫn phải kiểm chứng khi triển khai thật?
- Nếu bỏ prune, vì sao vẫn phải đọc force/replace và hành vi hook?

Khi trả lời được bằng dữ liệu của Application đang làm việc, thao tác sync thủ công trở thành một quyết định triển khai có phạm vi rõ ràng và có thể kiểm chứng sau đó.
