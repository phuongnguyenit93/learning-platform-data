# Chờ điều kiện đồng bộ hoặc sức khỏe bằng argocd app wait

Sau khi gửi yêu cầu sync, một quy trình triển khai cần biết khi nào có thể chuyển sang bước tiếp theo. Đợi một khoảng cố định dễ quá ngắn khi cluster bận và quá dài khi ứng dụng đã sẵn sàng. `argocd app wait` giúp chờ những điều kiện mà Argo CD đang quan sát, với giới hạn thời gian và kết quả có thể đưa vào script.

Để dùng đúng, phải tách ba câu hỏi: desired state đã khớp live state chưa, resource đã đạt health mong muốn chưa và operation còn đang xử lý không. Chờ đúng điều kiện giúp quy trình dễ giải thích; nó vẫn cần đi cùng việc xác nhận revision cùng kết quả operation của đợt triển khai.

## 1. Phân biệt sync, health và operation

Ba nhóm thông tin có liên quan nhưng không thay thế nhau:

| Nhóm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Sync status | Cấu hình sống có khớp desired state theo phép so sánh không? | `Synced`, `OutOfSync` |
| Health status | Resource đạt tiêu chí sức khỏe mà Argo CD đánh giá chưa? | `Healthy`, `Progressing`, `Degraded` |
| Operation | Yêu cầu triển khai đang được thực hiện hay đã kết thúc? | `Running`, `Succeeded`, `Failed`, `Error` |

Một Deployment có thể đã nhận đúng image từ Git nên Application Synced, trong khi Pod mới vẫn đang khởi động và health còn Progressing. Application cũng có thể Healthy nhưng OutOfSync vì cấu hình sống đang phục vụ bình thường dù khác cấu hình mong muốn.

Operation kết thúc không tự chứng minh nó thành công. Một operation Failed đã kết thúc; một dry-run thành công cũng chưa triển khai workload thật. Vì vậy, không gộp mọi kết quả vào một chữ “xong”.

Trong bài, `catalog-dev` là Application thử nghiệm; namespace chứa Application là `argocd`, còn namespace workload có thể là `catalog-dev`. Thay những giá trị này bằng môi trường thật của bạn.

## 2. Cú pháp cơ bản và điều kiện mặc định

Cú pháp thường dùng:

~~~shell
argocd app wait catalog-dev --app-namespace argocd --timeout 300
~~~

Lệnh này chờ trạng thái của Application, không tự tạo một lần sync mới. Nếu Application chưa được triển khai và auto-sync không hoạt động, chỉ chạy wait sẽ không đưa manifest xuống cluster.

Theo cơ chế CLI hiện tại, khi không chọn cờ điều kiện nào, wait mặc định kết hợp sync, health và operation. Khi đã chỉ rõ một cờ, chẳng hạn `--health`, không nên hiểu rằng hai điều kiện còn lại vẫn tự được thêm. Để ý định rõ ràng trong script, có thể ghi đầy đủ:

~~~shell
argocd app wait catalog-dev --app-namespace argocd --sync --health --operation --timeout 300
~~~

Giá trị 300 được tính bằng giây. Chọn theo thời gian thực tế của workload, không coi đây là con số phù hợp cho mọi ứng dụng.

Tài liệu CLI liệt kê các cờ chờ sync, health, operation, resource và timeout. Cách áp dụng mặc định cùng kiểm tra điều kiện được thể hiện trong mã lệnh wait; cần đối chiếu phiên bản đang sử dụng khi gặp hành vi khác. [Tham chiếu app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/), [mã lệnh CLI](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/app.go)

## 3. Chọn điều kiện phù hợp với mục đích

Các ví dụ dưới đây có phạm vi khác nhau:

~~~shell
argocd app wait catalog-dev --sync --timeout 120
argocd app wait catalog-dev --health --timeout 300
argocd app wait catalog-dev --operation --timeout 300
argocd app wait catalog-dev --sync --health --operation --timeout 300
~~~

| Lựa chọn | Dùng khi cần | Chưa tự chứng minh |
| --- | --- | --- |
| `--sync` | Chờ phép so sánh đạt Synced | Workload đã sẵn sàng phục vụ |
| `--health` | Chờ đạt Healthy theo đánh giá health | Desired state đã khớp hoặc đúng commit dự kiến |
| `--operation` | Chờ operation không còn đang xử lý | Phase Succeeded hoặc đã có operation mới |
| Cả ba | Chờ các điều kiện trên cùng thỏa mãn | Kiểm thử nghiệp vụ thành công |

Nếu mục tiêu là chờ rollout sau một lần triển khai, chỉ `--sync` thường thiếu điều kiện readiness. Nếu đang điều tra drift nhưng workload đã khỏe, chỉ `--health` có thể trả về ngay dù OutOfSync.

Các điều kiện sync, health và operation được kết hợp để quyết định hoàn tất. Đừng hiểu lệnh có cả `--sync --health` là “đạt một trong hai”. Những cờ chờ trạng thái sức khỏe khác như suspended hoặc degraded cần được dùng với mục đích riêng, được trình bày ở phần sau.

## 4. Đọc một dòng thời gian triển khai

Giả sử Application đang dùng commit A và bạn gửi sync tới commit B:

~~~text
T0  Sync request được chấp nhận
T1  Manifest của B được áp dụng
T2  Application được so sánh là Synced
T3  Deployment còn khởi động Pod mới, health Progressing
T4  Resource đạt Healthy
T5  Operation và đánh giá trạng thái đã được cập nhật xong
~~~

Đây là minh họa để phân biệt các tín hiệu, không phải thứ tự cố định của mọi Application. Hook, wave và cách health assessment hoạt động có thể làm các mốc đan xen.

Một lệnh chỉ chờ sync có thể hoàn tất ở giai đoạn workload chưa khỏe. Lệnh chờ health có thể cần tiếp tục trong thời gian Pod khởi động. Nếu đang chờ cả operation, CLI còn phải xác định operation không còn đang xử lý theo trạng thái Argo CD quan sát.

Bộ kiểm thử của CLI có các ca Application Synced và Healthy nhưng vẫn có yêu cầu operation đang chờ, hoặc operation vừa kết thúc trong khi controller chưa đối soát trạng thái tương ứng. Các ca này giải thích vì sao không chỉ nhìn hai cột màu xanh là đủ cho mọi lựa chọn wait. [Kiểm thử điều kiện app wait](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/app_test.go)

## 5. Dùng wait sau sync đồng bộ và bất đồng bộ

Có hai cách tổ chức thông dụng.

Cách thứ nhất: chạy sync theo luồng thông thường, rồi chờ thêm điều kiện mong muốn:

~~~shell
argocd app sync catalog-dev --prune=false --dry-run=false
argocd app wait catalog-dev --sync --health --operation --timeout 300
~~~

Các dòng trên bắt đầu triển khai thật. Chỉ dùng với Application thử nghiệm đã kiểm tra revision, destination và phạm vi resource. Trong script thực tế, phải kiểm tra kết quả lệnh sync trước khi chạy wait; không chạy cả khối rồi chỉ đọc mã của dòng cuối.

Cách thứ hai: gửi yêu cầu bất đồng bộ và dành một bước riêng để chờ:

~~~shell
argocd app sync catalog-dev --async --prune=false --dry-run=false
argocd app wait catalog-dev --sync --health --operation --timeout 300
~~~

`--async` cho phép lệnh sync trả về mà không chờ quá trình hoàn tất. Kết quả gửi yêu cầu thành công chỉ xác nhận bước khởi động yêu cầu đã qua, chưa xác nhận triển khai thành công. [Tham chiếu app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/)

Lựa chọn bất đồng bộ hữu ích khi hệ thống CI tách bước “gửi yêu cầu” và “quan sát”. Tuy nhiên, nó cũng khiến việc đối chiếu operation quan trọng hơn: nếu có người khác triển khai cùng Application, một lệnh wait không tự biết bạn muốn gắn với đợt triển khai nào.

## 6. Đừng đồng nhất operation hoàn tất với thành công

Ví dụ:

~~~shell
argocd app wait catalog-dev --operation --timeout 300
~~~

Ý định của cờ là chờ operation không còn đang xử lý. Lệnh không phải bộ kiểm tra riêng rằng `status.operationState.phase` bằng `Succeeded`. Nếu không có operation nào cần chờ, điều kiện cũng có thể đã thỏa mãn ngay.

Sau khi chờ, đọc operation:

~~~shell
argocd app get catalog-dev --show-operation -o yaml
~~~

Kiểm tra ít nhất:

- Có operationState phù hợp đợt triển khai đang theo dõi không?
- `phase` là `Succeeded`, `Failed` hay `Error`?
- Revision hoặc bộ revisions có đúng dự kiến không?
- Operation có phải dry-run không?
- Thời gian, nguồn và thông báo resource có phù hợp yêu cầu vừa gửi không?

Không lấy một operation Succeeded từ hôm trước để xác nhận yêu cầu hôm nay. Nếu pipeline gửi sync thất bại rồi vẫn chạy `wait --operation`, điều kiện “không còn operation” có thể thỏa mãn và tạo kết luận sai.

Cần giữ tách biệt hai kiểm tra: wait hoàn tất theo điều kiện quan sát và operation đích có kết quả chấp nhận được.

## 7. Hiểu ý nghĩa của timeout

Timeout là thời gian giới hạn cho bước chờ ở CLI. Nó không phải thời hạn mà Kubernetes buộc phải rollback hoặc Argo CD buộc phải hủy operation.

Ví dụ:

~~~shell
argocd app wait catalog-dev --sync --health --operation --timeout 180
~~~

Nếu hết 180 giây mà điều kiện chưa đạt, bước wait không thành công. Deployment, operator hoặc hook trong cluster vẫn có thể đang làm việc sau đó. Việc bạn dừng CLI hoặc CI hủy job cũng không tự khôi phục cấu hình cũ.

Chọn timeout dựa trên các phần việc có thật:

| Thành phần thời gian | Ví dụ |
| --- | --- |
| Render và gửi thao tác | Nguồn lớn, nhiều resource, API server bận |
| Phụ thuộc triển khai | PreSync Job, wave trước phải đạt điều kiện |
| Khởi động workload | Tải image, init container, readiness |
| Controller bên ngoài | Cấp volume, load balancer, certificate hoặc database |
| Đối soát trạng thái | Controller cập nhật status để Argo CD quan sát |

Đặt timeout hữu hạn cho pipeline, đồng thời đặt timeout của job CI đủ để lấy chẩn đoán sau khi wait kết thúc. Không dùng một thời gian chờ vô hạn để che một resource không bao giờ đạt health.

Một số lỗi kết nối, quyền hoặc chuyển trạng thái bất lợi có thể làm lệnh kết thúc trước timeout. Vì vậy, mã khác 0 không đồng nghĩa chắc chắn đã dùng hết toàn bộ thời gian chờ; phải đọc thông báo.

## 8. Xử lý mã thoát đúng trong PowerShell

Đối với lệnh native trong PowerShell, kiểm tra `$LASTEXITCODE` ngay sau lệnh. Đừng chỉ dựa vào việc PowerShell có dừng script hay không.

Ví dụ:

~~~powershell
$application = 'catalog-dev'
$applicationNamespace = 'argocd'

argocd app wait $application --app-namespace $applicationNamespace --sync --health --operation --timeout 300
$waitExitCode = $LASTEXITCODE

if ($waitExitCode -ne 0) {
    argocd app get $application --app-namespace $applicationNamespace --show-operation -o yaml
    throw "Buoc wait khong thanh cong. Ma goc: $waitExitCode"
}
~~~

Biến `$waitExitCode` giữ kết quả của wait trước khi lệnh chẩn đoán thay đổi `$LASTEXITCODE`. Việc lấy Application thành công sau đó không được biến toàn bộ job triển khai thành thành công.

Không áp dụng cách diễn giải mã thoát của `app diff` cho `app wait`. Diff có tình huống “có khác biệt” được biểu diễn bằng mã riêng; wait cần được đọc như kết quả có đạt điều kiện chờ hay gặp lỗi. Không cố định mọi loại lỗi thành một số duy nhất khi CLI và môi trường có thể khác.

Nếu cần truyền nguyên mã cho hệ thống CI, dùng cơ chế kết thúc script phù hợp runner đang sử dụng. Trong bài, `throw` làm bước thất bại và giữ mã gốc trong thông báo để chẩn đoán.

## 9. Gắn bước chờ với đúng revision

`app wait` không có nghĩa “chờ commit mà pipeline của tôi vừa tạo”. Nếu Application đã Healthy và Synced ở commit A trước khi pipeline gửi triển khai commit B, một bước wait chạy sai thứ tự có thể hoàn tất dựa trên A.

Quy trình cần có quan hệ rõ ràng:

~~~text
Xác định revision B
        |
        v
Gửi yêu cầu triển khai B và kiểm tra kết quả gửi
        |
        v
Chờ các điều kiện đã chọn
        |
        v
Đọc kết quả operation và đối chiếu revision B
        |
        v
Kiểm thử ứng dụng theo yêu cầu
~~~

Với Git, một commit đầy đủ giúp mô tả nguồn cụ thể hơn branch di chuyển. Tuy nhiên, phải đọc thêm parameter override và cấu hình render; commit cố định không tự loại bỏ các đầu vào bên ngoài. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/)

Nếu `spec.source.targetRevision` vẫn theo dõi main, một lần sync override tới B không làm Application vĩnh viễn theo dõi B. Phép so sánh tiếp theo có thể hướng tới commit C mà main vừa nhận. Lệnh wait cũng không khóa main hoặc giữ toàn bộ trạng thái cluster.

Đối với quy trình yêu cầu chứng minh một revision duy nhất, nên quản lý trạng thái mong muốn nhất quán tại nguồn định nghĩa Application và tránh các đợt triển khai chồng nhau. Đó là yêu cầu về tổ chức quy trình, không phải điều một cờ wait giải quyết được.

## 10. Ví dụ script cho một Application Git đã pin commit

Ví dụ sau dành cho một Application thử nghiệm có đúng một nguồn Git, đã khai báo `targetRevision` bằng commit dự kiến tại nguồn quản lý Application. Không dùng nguyên script cho chart từ Helm repository hoặc Application nhiều nguồn.

Các điều kiện trước khi chạy:

- Application và destination đã được kiểm tra.
- Không có pipeline khác hoặc người vận hành triển khai đồng thời Application đó.
- Commit có thật và đã được xem trước manifest/diff.
- Cấu hình đang theo dõi đúng commit này, không phải main.
- Các sync option và hook đã được xem xét cho lần triển khai thật.

Phần đầu xác minh cấu hình:

~~~powershell
$application = 'catalog-dev'
$applicationNamespace = 'argocd'
$expectedRevision = 'YOUR_FULL_GIT_COMMIT_SHA'

if ($expectedRevision -eq 'YOUR_FULL_GIT_COMMIT_SHA') {
    throw 'Hay dien commit day du truoc khi chay'
}

$beforeRaw = argocd app get $application --app-namespace $applicationNamespace -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc Application truoc trien khai'
}
$before = ($beforeRaw -join [Environment]::NewLine) | ConvertFrom-Json

if ($null -eq $before.spec.source -or $before.spec.sources.Count -gt 0) {
    throw 'Vi du nay chi danh cho Application co mot nguon Git'
}
if (-not [string]::IsNullOrWhiteSpace($before.spec.source.chart)) {
    throw 'Khong dung vi du Git commit cho Helm repository source'
}
if ($before.spec.source.targetRevision -ne $expectedRevision) {
    throw 'Application chua theo doi commit du kien'
}
if ($null -ne $before.operation) {
    throw 'Application dang co yeu cau operation khac'
}
~~~

Kiểm tra này không sửa spec. Nếu targetRevision chưa đúng, cập nhật định nghĩa Application theo quy trình GitOps của môi trường rồi bắt đầu lại việc xem trước. Không sửa âm thầm từ script chờ để làm điều kiện khớp.

Phần tiếp theo gửi sync thật, rồi chờ:

~~~powershell
argocd app sync $application --app-namespace $applicationNamespace --revision $expectedRevision --async --prune=false --dry-run=false
$syncExitCode = $LASTEXITCODE

if ($syncExitCode -ne 0) {
    throw "Khong gui duoc sync. Ma goc: $syncExitCode"
}

argocd app wait $application --app-namespace $applicationNamespace --sync --health --operation --timeout 300
$waitExitCode = $LASTEXITCODE

if ($waitExitCode -ne 0) {
    argocd app get $application --app-namespace $applicationNamespace --show-operation -o yaml
    throw "Khong dat dieu kien wait. Ma goc: $waitExitCode"
}
~~~

Phần cuối đối chiếu kết quả:

~~~powershell
$afterRaw = argocd app get $application --app-namespace $applicationNamespace -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc Application sau wait'
}
$after = ($afterRaw -join [Environment]::NewLine) | ConvertFrom-Json
$operationState = $after.status.operationState

if ($null -eq $operationState -or $operationState.phase -ne 'Succeeded') {
    throw 'Khong co ket qua operation Succeeded phu hop'
}
if ($operationState.operation.sync.dryRun -eq $true) {
    throw 'Ket qua dang doc la dry-run'
}
if ($operationState.syncResult.revision -ne $expectedRevision) {
    throw 'Revision operation khong dung du kien'
}
if ($after.spec.source.targetRevision -ne $expectedRevision) {
    throw 'Target revision da thay doi'
}
if ($after.status.sync.revision -ne $expectedRevision) {
    throw 'Revision so sanh hien tai khong dung du kien'
}
if ($after.status.sync.status -ne 'Synced' -or $after.status.health.status -ne 'Healthy') {
    throw 'Trang thai sau cung khong con thoa dieu kien'
}

Write-Output "Da quan sat Synced va Healthy tai revision $expectedRevision"
~~~

Đây là khung minh họa, không phải một giao dịch nguyên tử. Application vẫn có thể đổi sau lần đọc cuối. Nếu cho phép triển khai đồng thời hoặc nhiều người thao tác, cần bổ sung cơ chế điều phối cùng cách liên kết bằng chứng với đợt triển khai của hệ thống thực tế.

## 11. Chờ một số resource cụ thể

Có thể giới hạn phần resource cần quan sát bằng `--resource`:

~~~shell
argocd app wait catalog-dev --resource apps:Deployment:catalog-dev/catalog-api --sync --health --timeout 300
~~~

Cú pháp là `GROUP:KIND:NAME`; có thể thêm namespace trong phần tên như ví dụ. Resource thuộc core API group dùng phần group rỗng:

~~~shell
argocd app wait catalog-dev --resource :Service:catalog-dev/catalog-api --sync --timeout 120
~~~

Lệnh wait không đồng bộ những resource này. Việc chọn resource ở đây xác định phạm vi quan sát, khác với `argocd app sync --resource` thực hiện selective sync.

Trước khi dùng bộ lọc, đối chiếu với danh sách resource thật:

~~~shell
argocd app resources catalog-dev --app-namespace argocd
~~~

Một tên gõ sai, namespace sai hoặc resource chưa xuất hiện trong dữ liệu Application có thể làm kết quả không mang ý nghĩa mong muốn. Không dùng thành công của một bộ lọc rỗng làm bằng chứng resource cần thiết đã tồn tại và sẵn sàng. Nếu bước CI yêu cầu resource cụ thể, kiểm tra danh tính và sự tồn tại của nó riêng.

Phạm vi hẹp cũng giới hạn kết luận. Deployment API khỏe không chứng minh worker hoặc migration Job trong cùng Application đã đạt điều kiện.

## 12. Hiểu giới hạn health của resource được chọn

Không phải kind nào cũng có một phép health assessment biểu diễn đầy đủ tiến độ. Khi resource không có health status phù hợp, việc chờ health không tự tạo ra phép đánh giá còn thiếu.

Ví dụ, chờ Service tồn tại không tương đương kiểm tra HTTP endpoint trả đúng kết quả. Với custom resource, operator phải công bố status có ý nghĩa và health check phải diễn giải được status ấy.

Argo CD tính health của resource dựa trên thông tin của chính resource. Tình trạng của resource con không tự truyền đệ quy thành health của cha; nếu cần, controller phải phản ánh nó vào status của cha để phép đánh giá đọc được. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Khi chọn resource cùng `--operation`, cần hiểu operation là phạm vi toàn Application theo cơ chế CLI hiện tại. Một Deployment đã đạt điều kiện không làm một hook hoặc operation khác của Application biến mất. Cờ `--hydrated`, nếu sử dụng, cũng cần được xem theo trạng thái hydration của Application thay vì giả định chỉ gắn với resource đã lọc. Các ca này được kiểm thử trong [bộ kiểm thử CLI](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/app_test.go).

Trong quy trình quan trọng, ghi rõ đang chờ “Application Healthy” hay “Deployment catalog-api Healthy”. Hai mô tả có phạm vi khác nhau.

## 13. Chờ nhiều Application và chọn theo label

Có thể chỉ định nhiều Application:

~~~shell
argocd app wait catalog-api-dev catalog-worker-dev --sync --health --operation --timeout 300
~~~

Hoặc dùng label trên Application:

~~~shell
argocd app wait -l 'release-group=catalog-dev' --sync --health --operation --timeout 300
~~~

Label selector trong ví dụ chọn Application, không chọn Pod có cùng label. Muốn giới hạn resource trong Application thì dùng bộ lọc resource phù hợp.

Trước khi chờ theo selector, xem tập Application được chọn:

~~~shell
argocd app list -l 'release-group=catalog-dev'
~~~

Kiểm tra số lượng cùng tên cụ thể. Tập rỗng do gõ sai label không được coi là cả nhóm đã triển khai xong. Với một đợt phát hành biết trước thành viên, lưu danh sách kỳ vọng và đối chiếu đầy đủ thay vì chỉ tin vào selector tại thời điểm chạy.

Cũng không coi wait là một hệ thống liên tục phát hiện mọi Application sẽ được tạo trong tương lai. Nếu ApplicationSet đang sinh thêm Application, phải có bước xác nhận tập đối tượng cần theo dõi đã hình thành.

Với nhiều Application, tổng thời gian lệnh có thể lớn hơn timeout mà bạn hình dung cho một đối tượng, tùy cách CLI xử lý theo phiên bản. Đặt thêm giới hạn cho job tổng thể và ghi rõ đích nào chưa đạt. Khi yêu cầu quy trình có thứ tự phụ thuộc, mô tả từng bước chờ rõ ràng; một danh sách tên không thay thế mô hình phụ thuộc của ứng dụng.

## 14. Chờ trạng thái Suspended, Degraded hoặc các điều kiện khác

Trong một bài thử nghiệm có kiểm soát, có thể cần chờ trạng thái khác Healthy:

~~~shell
argocd app wait catalog-dev --suspended --timeout 120
argocd app wait catalog-dev --degraded --timeout 180
~~~

Ví dụ đầu phù hợp khi kiểm tra một thao tác tạm dừng đã được health assessment biểu diễn là Suspended. Ví dụ sau có thể phục vụ bài kiểm tra phát hiện lỗi; nếu lệnh đạt điều kiện Degraded thì đó là thành công của bước quan sát trạng thái lỗi, không phải thành công của phát hành ứng dụng.

Không đưa `--degraded` vào bước kiểm tra triển khai bình thường chỉ để lệnh dừng chờ. Cũng không ghép nhiều trạng thái health khác nhau nếu chưa xác định tập trạng thái chấp nhận được và cách phiên bản CLI kết hợp chúng.

Các phiên bản có thể cung cấp `--delete` để chờ Application bị xóa hoặc `--hydrated` cho quy trình source hydration. Chúng có mục đích riêng:

- Wait với delete không tự gửi yêu cầu xóa Application.
- Hydrated không đồng nghĩa workload đã được đồng bộ và Healthy.
- Không thêm hydrated vào mọi pipeline nếu Application không sử dụng quy trình đó.

Chọn cờ dựa trên trạng thái cần xác nhận, không chọn càng nhiều càng tốt.

## 15. Chẩn đoán khi lệnh chờ chưa đạt

Khi wait không thành công, trước tiên ghi nhận điều kiện đã chọn, timeout, Application, revision dự kiến và thông báo cuối. Sau đó đọc trạng thái thực tế:

~~~shell
argocd app get catalog-dev --app-namespace argocd --refresh --show-operation -o yaml
argocd app resources catalog-dev --app-namespace argocd
~~~

Phân loại nguyên nhân:

| Hiện tượng | Nơi cần đọc tiếp |
| --- | --- |
| OutOfSync kéo dài | Diff, revision đang theo dõi, resource cần prune, drift |
| Synced nhưng Progressing | Health message, status controller, readiness, hook hoặc wave đang chờ |
| Degraded | Resource cụ thể, condition và log của workload/controller |
| Operation Running lâu | Hook Job, bước trước trong wave, retry, thông báo operation |
| Operation Failed/Error | Kết quả resource, lỗi API, quyền, manifest và nguồn render |
| Wait trả ngay | Điều kiện vốn đã thỏa, chỉ truyền một cờ, bộ lọc không đúng hoặc không có operation |
| Không đọc/watch được Application | Context, namespace Application, xác thực, RBAC, kết nối server |

Với Deployment, có thể đọc thêm:

~~~shell
kubectl -n catalog-dev get deployment catalog-api -o yaml
kubectl -n catalog-dev describe deployment catalog-api
kubectl -n catalog-dev get pods
~~~

Chỉ dùng kubectl khi đã xác nhận kube-context trỏ đúng cluster đích. Argo CD context và kube-context là hai cấu hình khác nhau.

Deployment có các condition và thông tin tiến độ; lỗi tạo ReplicaSet, thiếu khả năng lập lịch, image hoặc readiness có thể làm rollout không đạt. Tìm nguyên nhân trong trạng thái controller thay vì tăng timeout lặp đi lặp lại. [Deployment của Kubernetes](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

Nếu cần log Pod hoặc Job, xác định đúng resource đang chặn rồi đọc log đó. Không chỉ nhìn health tổng hợp mà bỏ thông báo cụ thể tại resource.

## 16. Những kết luận cần tránh

Các suy luận sau thường làm pipeline báo kết quả thiếu chính xác:

| Suy luận | Cách diễn giải phù hợp |
| --- | --- |
| Wait thành công nên chắc commit mới đã triển khai | Đối chiếu operation, revision và nguồn của đợt triển khai |
| Synced nghĩa là người dùng truy cập được | Còn phải xem health và kiểm thử đường đi ứng dụng |
| `--operation` nghĩa là operation Succeeded | Kiểm tra phase và có đúng operation cần theo dõi không |
| Timeout làm operation dừng | Đọc lại trạng thái; CLI dừng chờ không tự hủy công việc trong cluster |
| Chọn một resource nghĩa là toàn Application khỏe | Kết luận chỉ trong phạm vi thực sự quan sát |
| Tất cả cờ bổ sung vẫn giữ mặc định ban đầu | Ghi rõ các điều kiện muốn chờ |
| Nhiều Application không thấy lỗi nghĩa là đủ thành viên | Đối chiếu tập Application kỳ vọng |
| Dry-run Succeeded nghĩa là workload đã đổi | Kiểm tra thuộc tính dry-run và triển khai thực tế |

Wait là một điểm đồng bộ trong quy trình quan sát. Nó không tự rollback, sửa manifest, chạy migration bị thiếu hoặc kiểm thử giao dịch nghiệp vụ. Nếu cần một thao tác khôi phục, xác định rõ trạng thái hiện tại và hành động được chọn trong một bước riêng.

Kết quả Healthy cũng chỉ có giá trị bằng những tín hiệu health đã được định nghĩa. Sau bước chờ, một smoke test có thể xác minh HTTP response, kết nối database hoặc luồng nghiệp vụ mà health resource không kiểm tra.

## 17. Bài thực hành có kết quả đối chiếu

Dùng Application thử nghiệm với workload có readiness rõ ràng. Nếu chưa có môi trường phù hợp, lập kế hoạch quan sát và phân tích output mẫu; không cần tạo một lỗi trên hệ thống đang phục vụ để học lệnh wait.

Thực hiện ba lượt:

**Lượt A: phân biệt sync và health.** Triển khai một thay đổi hợp lệ có thời gian khởi động quan sát được. Chạy chờ sync và chờ health ở các bước riêng, ghi lại thời điểm hoàn tất. Không yêu cầu hai thời điểm luôn khác nhau; với workload nhanh, các điều kiện có thể đạt gần như cùng lúc.

**Lượt B: giới hạn timeout.** Với một trạng thái đang Progressing đã biết nguyên nhân trong môi trường thử nghiệm, chạy wait với thời gian ngắn hơn thời gian hoàn thành dự kiến. Ghi nhận mã thoát, trạng thái sau timeout và việc workload hoặc operation có còn đang chạy không.

**Lượt C: xác minh revision.** Gửi sync tới commit đã chọn, chờ điều kiện, rồi đọc operationState và revision. So sánh với trạng thái sync hiện tại để hiểu kết quả operation và phép so sánh là hai bằng chứng cần gắn đúng ngữ cảnh.

Sản phẩm hoàn thành gồm:

- Lệnh wait có Application, namespace và điều kiện rõ ràng.
- Timeout được chọn có lý do.
- Script kiểm tra mã thoát ngay sau sync và wait.
- Bằng chứng operation đúng revision, có phase phù hợp và không phải dry-run.
- Một bản chẩn đoán khi điều kiện không đạt.
- Kết quả smoke test nếu mục tiêu phát hành đòi hỏi xác nhận ứng dụng phục vụ.

Bạn đã dùng đúng `argocd app wait` khi có thể giải thích chính xác điều gì đã được chờ, điều gì làm nó hoàn tất và bằng chứng nào còn cần đọc trước khi tuyên bố đợt triển khai thành công.
