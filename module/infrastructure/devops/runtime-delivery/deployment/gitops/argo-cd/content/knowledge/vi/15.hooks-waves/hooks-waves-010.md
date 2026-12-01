# Nhận diện giới hạn hook trong selective sync và phụ thuộc xuyên Application

Hook giúp tổ chức các bước trước, trong và sau một lần sync, nhưng không phải mọi cách đồng bộ đều chạy hook. Selective sync chỉ chọn một phần resource và có giới hạn riêng về hook cùng lịch sử. Wave cũng không tự tạo thứ tự toàn cục giữa những Application độc lập.

Hiểu hai giới hạn này giúp tránh một kết luận nguy hiểm: “Deployment đã sync nên mọi bước chuẩn bị bắt buộc chắc đã chạy”. Cần biết loại operation, phạm vi resource, bằng chứng hook của đúng lần chạy và cơ chế nào thực sự điều phối phụ thuộc giữa các Application.

## 1. Ba phạm vi dễ bị trộn lẫn

| Phạm vi | Điều đang được điều khiển |
| --- | --- |
| Một sync toàn Application | Tập resource/hook của operation Application đó |
| Selective sync | Một tập con resource được chọn |
| Nhiều Application | Nhiều luồng so sánh và operation có thể độc lập |

Ví dụ, Application `database-dev` có PreSync Job migration; Application `api-dev` có Deployment sử dụng database. Sync riêng Deployment trong api-dev không tạo một yêu cầu chạy migration trong database-dev.

Ngay trong một Application, chọn Deployment bằng resource filter cũng không tương đương sync toàn bộ rồi chỉ “tối ưu vài thao tác”. Hook có thể bị bỏ qua theo semantics của selective sync.

Trước khi đánh giá kết quả, ghi rõ bạn đang thực hiện loại operation nào, ở Application nào và cần chứng minh điều gì.

## 2. Selective sync là chọn một phần resource

CLI có thể chọn resource:

~~~shell
argocd app sync catalog-dev --resource apps:Deployment:catalog-dev/catalog-api
~~~

Hoặc chọn nhiều resource:

~~~shell
argocd app sync catalog-dev --resource apps:Deployment:catalog-dev/catalog-api --resource :ConfigMap:catalog-dev/catalog-settings
~~~

Cú pháp gồm group, kind và name; có thể chỉ rõ namespace khi cần phân biệt resource trùng tên. Trong UI, việc chọn một số resource để sync cũng cần được hiểu theo phạm vi tương ứng.

Không dựa vào tên Application để suy ra danh sách đã chọn. Đọc bộ lọc, tập object khớp và resource result của operation.

Những lệnh trên có thể áp dụng thay đổi thật. Chỉ dùng sau khi đã xem revision, destination và phạm vi. [Tham chiếu app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/)

Một bộ lọc sai namespace hoặc tên có thể chọn nhầm hoặc không khớp object cần thiết. Luôn đối chiếu danh tính từ manifest render và danh sách resource.

## 3. Hook không chạy trong selective sync

Tài liệu Argo CD nêu rõ selective sync không chạy hooks. Một PreSync Job bắt buộc ở lần sync đầy đủ không trở thành rào chặn tự động cho mọi thao tác chọn riêng resource.

Đồng thời, selective sync không được ghi như một lần triển khai trong history để rollback qua mục history đó. Điều này không có nghĩa mọi dấu vết operation hoặc audit đều biến mất; nó nói về lịch sử triển khai dùng cho khả năng rollback tương ứng. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

Các hệ quả:

- Migration PreSync có thể không được chạy.
- PostSync smoke test có thể không được thực hiện.
- SyncFail hook không nên được kỳ vọng như một bước bù trừ của luồng đầy đủ.
- Một operation chọn resource thành công chưa chứng minh quy trình phát hành đầy đủ đã thành công.
- Không dựa vào revision history như một snapshot hoàn chỉnh của lần triển khai một phần.

Không dùng selective sync để thử một thay đổi rồi kết luận hook vẫn hoạt động vì Job cùng tên đã có trong cluster. Object đó có thể thuộc operation cũ.

## 4. Chọn cả một Job trong bộ lọc không tự khôi phục lifecycle hook

Một suy luận thường gặp là thêm hook Job vào danh sách `--resource` để có lại PreSync/PostSync. Không nên coi đó là cách biến selective sync thành một operation đầy đủ với các phase như trước.

Hook được phân loại và xử lý theo luồng hook của engine. Khi luồng được cấu hình skip hooks, một resource filter không phải một hợp đồng chạy lại đầy đủ phase, wave, điều kiện health và cleanup của toàn bộ Application.

Mã controller hiện tại truyền lựa chọn skip hook khi operation có resource selection; đó là một phần giải thích hành vi, không phải một lỗi chỉ cần đổi tên Job. [Cấu hình operation trong controller](https://github.com/argoproj/argo-cd/blob/master/controller/sync.go)

Nếu task cần được chạy như một công việc độc lập, thiết kế một resource/workflow cùng giao diện vận hành rõ ràng. Đừng gọi trực tiếp Job migration bằng một thao tác khác rồi mặc định nó giống lần PreSync được Argo CD quản lý.

Mục tiêu là biết thao tác thực tế làm gì, không tìm cách làm một danh sách resource trông giống quy trình cũ.

## 5. Không đồng nhất với ApplyOutOfSyncOnly

Hai cơ chế có tên dễ gây nhầm:

| Cơ chế | Cách chọn |
| --- | --- |
| Selective sync | Người gọi chọn một tập resource cụ thể |
| ApplyOutOfSyncOnly | Option tối ưu việc apply resource dựa trên trạng thái khác biệt |

Tài liệu hiện tại mô tả `ApplyOutOfSyncOnly` vẫn chạy Sync Hooks và ghi lịch sử, khác với selective sync. Vì hành vi liên quan hook và cách dùng từ có thể khác giữa phiên bản, cần đối chiếu bản đang chạy và kiểm thử thay vì suy luận chỉ từ chữ “only”. [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only)

Ví dụ cấu hình:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - "ApplyOutOfSyncOnly=true"
~~~

Không dùng option này như một cách khai báo “chỉ triển khai Deployment API và không quan tâm các resource khác”. Nó vẫn là cơ chế của kế hoạch sync Application, không phải danh sách subset tự chọn.

Nếu quyết định phát hành phụ thuộc vào một loại hook cụ thể, chạy ca kiểm chứng đúng phase của hook đó trên phiên bản đang sử dụng trước khi đưa lựa chọn tối ưu vào quy trình.

## 6. Khi nào có thể dùng selective sync có chủ đích

Selective sync có ích khi phạm vi được hiểu rõ, chẳng hạn cập nhật một resource lab hoặc một thao tác vận hành đã đánh giá phụ thuộc.

Trước khi dùng, trả lời:

| Câu hỏi | Lý do |
| --- | --- |
| Resource được chọn có phụ thuộc thay đổi khác không? | Tránh dùng ConfigMap/Secret/schema cũ |
| Có hook nào bị bỏ qua không? | Nhận diện kiểm tra hoặc migration không được thực hiện |
| Tác động của resource có thật sự hẹp không? | ClusterRole hoặc cấu hình dùng chung có phạm vi rộng |
| Đang dùng revision nào? | Tránh lấy một phần từ nguồn mới không tương thích |
| Theo dõi kết quả bằng bằng chứng nào? | History không đại diện đầy đủ lần sync này |
| Sẽ đưa Application về trạng thái nhất quán thế nào? | Tránh giữ tập resource từ nhiều revision quá lâu |

Chỉ cập nhật một Deployment có thể vẫn ảnh hưởng nhiều người dùng. Số object ít không tự đồng nghĩa thay đổi ít rủi ro.

Nếu hook là điều kiện bắt buộc của phát hành, quy trình chuẩn nên dùng luồng có chạy và kiểm chứng điều kiện đó. Không gọi hook là một ràng buộc không thể bỏ qua nếu người được phép còn có những con đường thao tác khác chưa được kiểm soát.

## 7. Hook không thay thế một bất biến của ứng dụng

Giả sử phiên bản API B chỉ chạy với schema database 12. Nếu chỉ PreSync Job trong một Application biết điều này, một thao tác bỏ qua hook có thể đưa B lên schema 11.

Một thiết kế bền vững hơn cần nhiều lớp phù hợp với hệ thống:

- Ứng dụng phát hiện và báo rõ schema không tương thích.
- Migration lưu phiên bản và có khả năng chạy lặp.
- Quy trình phát hành điều phối đúng thứ tự.
- Quyền và luồng vận hành được giới hạn theo mục tiêu thực tế.
- Bằng chứng kiểm tra được gắn với đợt triển khai.
- Những tác vụ quan trọng có status có thể quan sát, thay vì chỉ một marker cũ.

Không tự thêm một policy cluster chưa được thiết kế vào bài lab. Điều cần học là ranh giới: hook là một bước trong workflow Argo CD, không tự trở thành một quy tắc nghiệp vụ áp dụng cho mọi đường sửa Kubernetes.

## 8. Chuẩn bị lab chứng minh hook bị bỏ qua

Sử dụng Application riêng:

~~~text
Application: hook-limit-lab
Namespace chứa Application: argocd
Namespace workload: hook-limit-lab
Nguồn: một Git repository/path lab
Sync: thủ công
~~~

Namespace được tạo trước theo quy trình môi trường. Không có auto-sync, retry tùy chỉnh, ApplyOutOfSyncOnly, Force hoặc Replace trong ca cơ bản. Không có pipeline khác gửi sync đồng thời.

Bài dùng ConfigMap làm marker và PreSync Job chỉ ghi log. Không có dữ liệu nghiệp vụ, database hoặc tác vụ ngoài.

Nguồn baseline:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: release-marker
  namespace: hook-limit-lab
data:
  release: A
---
apiVersion: batch/v1
kind: Job
metadata:
  name: validation-gate
  namespace: hook-limit-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo baseline-gate-passed
~~~

Image là ví dụ phục vụ shell; xác nhận nó tải được và phù hợp policy cluster. Commit/push baseline A và ghi SHA đầy đủ.

## 9. Đồng bộ baseline đầy đủ

Xem manifest và diff rồi chạy:

~~~shell
argocd app manifests hook-limit-lab --app-namespace argocd
argocd app sync hook-limit-lab --app-namespace argocd --prune=false --dry-run=false
argocd app get hook-limit-lab --app-namespace argocd --show-operation -o yaml
kubectl -n hook-limit-lab get configmap release-marker -o yaml
kubectl -n hook-limit-lab logs job/validation-gate
~~~

Baseline cần có:

- Operation đầy đủ thành công ở revision A.
- Job validation-gate đã chạy và log marker thành công.
- ConfigMap sống có release A.
- Không còn operation đang xử lý.

Đọc UID và thời điểm Job để biết object nào thuộc baseline. Với BeforeHookCreation, operation sau có thể thay Job cùng tên; log đọc sau đó không tự là lịch sử của A.

Nếu baseline chưa thành công, giải quyết lỗi nguồn/quyền/image trước khi tạo ca bỏ qua hook.

## 10. Tạo revision B có gate thất bại

Trong Git, đổi ConfigMap:

~~~yaml
data:
  release: B
~~~

Đổi command của hook:

~~~yaml
command:
  - sh
  - -c
  - echo expected-gate-failure; exit 1
~~~

Commit/push thành B, ghi SHA đầy đủ. Giữ nguyên đầu vào trong hai ca so sánh sắp tới.

PowerShell đặt biến:

~~~powershell
$revisionB = 'YOUR_FULL_COMMIT_B'

if ($revisionB -eq 'YOUR_FULL_COMMIT_B') {
    throw 'Hay thay bang commit B day du cua repository lab'
}
~~~

Không chạy một commit khác giữa ca full sync và selective sync rồi so kết quả như cùng đầu vào. Nếu Application nhiều nguồn, phải cố định cả bộ revision; bài cơ bản dùng một nguồn Git để dễ chứng minh.

## 11. Full sync B bị chặn bởi PreSync

Chạy operation đầy đủ:

~~~powershell
argocd app sync hook-limit-lab --app-namespace argocd --revision $revisionB --prune=false --dry-run=false
$fullSyncExitCode = $LASTEXITCODE
Write-Output "Ma full sync: $fullSyncExitCode"
~~~

Đọc kết quả:

~~~shell
argocd app get hook-limit-lab --app-namespace argocd --show-operation -o yaml
kubectl -n hook-limit-lab logs job/validation-gate
kubectl -n hook-limit-lab get configmap release-marker -o yaml
~~~

Kỳ vọng hook B thất bại và ConfigMap vẫn A vì phần Sync của operation ấy chưa đi qua gate.

Lưu UID hook lỗi:

~~~powershell
$blockedHookUid = kubectl -n hook-limit-lab get job validation-gate -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc hook cua ca full sync that bai'
}
~~~

Kiểm tra operation đích đã kết thúc trước khi gửi ca kế tiếp. Không chỉ đóng terminal hoặc chờ CLI timeout rồi giả định operation đã xong.

Nếu ConfigMap đã B, kiểm tra có sync/auto-sync khác, sửa live hoặc trước đó đã từng triển khai B không. Bài cần baseline và dòng thời gian rõ.

## 12. Selective sync chỉ ConfigMap ở cùng B

Trong namespace lab đã được xác định, chạy:

~~~powershell
argocd app sync hook-limit-lab --app-namespace argocd --revision $revisionB --resource :ConfigMap:hook-limit-lab/release-marker --prune=false --dry-run=false
$partialSyncExitCode = $LASTEXITCODE
Write-Output "Ma selective sync: $partialSyncExitCode"
~~~

Đây là hành động cố ý chứng minh giới hạn, không phải cách sửa gate lỗi cho một phát hành thật.

Đọc:

~~~shell
kubectl -n hook-limit-lab get configmap release-marker -o yaml
kubectl -n hook-limit-lab get job validation-gate -o yaml
argocd app get hook-limit-lab --app-namespace argocd --show-operation -o yaml
~~~

So UID:

~~~powershell
$hookUidAfterPartial = kubectl -n hook-limit-lab get job validation-gate -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Khong doc duoc hook sau selective sync'
}

Write-Output "UID hook ca full: $blockedHookUid"
Write-Output "UID sau selective: $hookUidAfterPartial"
~~~

Kỳ vọng ConfigMap được đưa tới B trong khi hook lỗi vẫn là object cũ, không có lần PreSync mới của operation chọn resource.

UID không đổi là một phần bằng chứng trong ca này, cần đối chiếu thêm resource results, timestamp và log. Nếu một hệ thống khác cleanup/recreate Job đồng thời, không thể dùng riêng UID để suy ra toàn bộ diễn biến.

## 13. Diễn giải kết quả và lịch sử

Bảng kết quả mong đợi của lab:

| Operation | Revision | Hook PreSync | ConfigMap |
| --- | --- | --- | --- |
| Baseline đầy đủ | A | Thành công | A |
| Full sync | B | Thất bại | Vẫn A |
| Selective ConfigMap | B | Không có lượt hook mới | B |

Kết luận là thao tác chọn resource có thể đưa một phần desired state vào cluster mà không thực hiện gate của luồng đầy đủ.

Không kết luận Application đã hoàn thành quy trình phát hành B chỉ vì ConfigMap là B hoặc sync status có vẻ đã khớp phần resource thường. Hook lỗi trước đó vẫn là sự kiện cần giải thích và điều kiện kiểm tra chưa được đáp ứng.

Có thể đọc history để quan sát khác biệt:

~~~shell
argocd app history hook-limit-lab --app-namespace argocd
~~~

Không yêu cầu selective sync xuất hiện như một revision triển khai đầy đủ có thể rollback. Giữ bản ghi riêng về resource, revision và thời điểm thao tác một phần.

Nếu cần khôi phục A, kiểm tra trạng thái hiện tại và chọn desired state tại nguồn. Một thao tác rollback khác không tự undo tác vụ ngoài đã chạy, và history không tạo một snapshot nguyên tử cho mọi object.

## 14. Đưa lab về luồng đầy đủ

Sửa hook tại nguồn trở lại lệnh thành công trong một revision mới có chủ đích. Quyết định ConfigMap nên giữ B hay quay A, rồi xem manifest/diff.

Sync toàn Application, đọc operation cùng hook mới và trạng thái sống. Không dùng selective sync lặp lại để tuyên bố gate đã được sửa nếu nó vẫn chưa được chạy.

Trước khi dọn Job, giữ log của ca thất bại nếu cần cho báo cáo học tập. Named hook BeforeHookCreation có thể xóa nó khi operation mới tạo lượt hook kế tiếp.

Sản phẩm của phần lab gồm bảng kết quả, UID hook, revision và phạm vi hai operation B. Những dữ liệu này giúp người xem hiểu hạn chế mà không cần thực hiện một migration thật để chứng minh.

## 15. Wave không có trục thứ tự toàn cục giữa Application

Giả sử:

~~~text
database-dev:
  migration Job, Sync wave -10

api-dev:
  Deployment, Sync wave 10
~~~

Hai Application có operation riêng. Wave -10 trong database-dev không tự bắt api-dev chờ. Nếu api-dev được sync trước hoặc auto-sync nhìn thấy nguồn mới sớm hơn, Deployment có thể được áp dụng mà không chờ migration.

Tên phase cũng không tạo quan hệ xuyên app:

~~~text
PreSync của api-dev
~~~

không có nghĩa “chạy trước mọi Sync ở database-dev”. Nó chỉ có ý nghĩa trong operation phù hợp của api-dev.

Cần phân biệt thứ tự bên trong mỗi kế hoạch với cơ chế điều phối giữa các kế hoạch. Kubernetes và Argo CD không tự suy ra quan hệ nghiệp vụ từ hai tên Application hoặc cùng label release.

## 16. Thí nghiệm nhỏ với hai Application độc lập

Có thể mở rộng bằng hai Application lab độc lập, không có cha và không dùng Progressive Syncs:

| Application | Nội dung | Wave minh họa |
| --- | --- | --- |
| provider-lab | PreSync Job cố ý exit 1; một ConfigMap thường | ConfigMap wave -10 |
| consumer-lab | Một ConfigMap marker độc lập | ConfigMap wave 100 |

Mỗi Application dùng path và namespace lab riêng. Có thể dùng mẫu Job thất bại của phần trước, thay tên/namespace đúng nguồn. consumer-lab chỉ cần ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: independent-marker
  namespace: consumer-lab
  annotations:
    argocd.argoproj.io/sync-wave: "100"
data:
  result: applied-independently
~~~

Tạo namespace trước và cấu hình hai Application thủ công. Sync provider-lab, xác nhận PreSync thất bại và operation kết thúc. Sau đó sync consumer-lab đầy đủ:

~~~shell
argocd app sync consumer-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n consumer-lab get configmap independent-marker -o yaml
~~~

Kỳ vọng consumer-lab có thể áp dụng marker dù provider-lab chưa hoàn tất. Wave 100 không tạo việc chờ wave -10 của app khác.

Ca này chỉ chứng minh các operation không có ràng buộc toàn cục mặc định. ConfigMap consumer không thực sự sử dụng một dịch vụ provider, nên kết quả không chứng minh ứng dụng phụ thuộc sẽ hoạt động khi provider lỗi.

## 17. App-of-apps thêm một tầng quản lý

Trong app-of-apps, cha quản lý các object Application con:

~~~text
Application cha
  |
  +-- Application database-dev
  |       |
  |       +-- resource database và migration
  |
  +-- Application api-dev
          |
          +-- resource API
~~~

Wave đặt trên Application con trong nguồn của cha sắp thứ tự task của operation cha. Khi cha apply object Application, controller khác tiếp tục đối soát workload của con.

Vì thế, phải biết cha đang chờ điều gì:

- Object Application con được tạo/cập nhật?
- Status health của con đã được phản ánh và đánh giá?
- Con đã Synced tới đúng revision hay vẫn Healthy ở bản trước?
- Operation con đã kết thúc thành công?
- Điều kiện nghiệp vụ của dependency đã được xác nhận?

Tạo được object Application không tự chứng minh resource con hoàn tất. Một Application con có thể còn render lỗi hoặc vẫn đang chờ operator.

Không chỉ thêm wave vào YAML Application con rồi coi toàn bộ cây là một transaction.

## 18. Health của Application con cần được thiết kế

Tài liệu Argo CD nêu rằng health assessment mặc định cho resource `argoproj.io/Application` đã được loại bỏ từ một thế hệ trước và có hướng dẫn bổ sung lại khi dùng app-of-apps để điều phối bằng wave.

Nếu cha cần chờ con, xác nhận health check cho resource Application hiện có trong bản cài đặt hay không và nó diễn giải những trường nào. [Resource Health: Argo CD App](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#argocd-app)

Một script chỉ phản ánh `status.health` của con có giới hạn: health Healthy chưa tự chứng minh con đã đồng bộ tới revision cha vừa yêu cầu. Trong khoảng status chưa kịp cập nhật, con có thể vẫn báo Healthy của cấu hình cũ.

Kế hoạch chờ cần có yêu cầu freshness, sync status, operation hoặc revision phù hợp với quy trình thực tế. Không đặt mọi trường hợp thiếu status thành Healthy chỉ để cha chuyển wave.

Đánh giá health cũng không tự duyệt đệ quy mọi Pod trong cây. Controller con và phép health assessment phải công bố, diễn giải đúng bằng chứng cần chờ.

## 19. Auto-sync của con là một luồng riêng

Ngay cả khi cha có wave và health check, Application con đã tồn tại với auto-sync bật có thể tiếp tục quan sát nguồn của chính nó.

Ví dụ:

~~~text
Cha chưa đi tới wave cập nhật api-dev
Nhưng api-dev đang theo dõi main và auto-sync bật
main có commit mới
api-dev có thể tự khởi động operation theo chính sách riêng
~~~

Wave của cha không khóa branch con và không tự vô hiệu hóa auto-sync của con.

Muốn điều phối một đợt phát hành, cần giữ bộ revision và nguồn quản lý policy nhất quán. Nếu cần tạm dừng, sửa đúng ApplicationSet/template/nguồn cha sở hữu policy, không chỉ tắt ở một màn hình rồi để controller ghi lại.

Các thay đổi ở app cha, generator và workload repo cần được xem như những đầu vào riêng. Một trạng thái Healthy ở thời điểm trước không bảo đảm dependency sẽ không thay đổi ngay sau khi bước kế tiếp bắt đầu.

## 20. Chọn cách biểu diễn phụ thuộc

Một số hướng thiết kế:

| Đặc điểm quan hệ | Cách xem xét |
| --- | --- |
| Resource có vòng đời phát hành chung, phạm vi phù hợp | Cùng Application với phase/wave và health rõ |
| Dependency do operator quản lý | Status/condition cùng health assessment cho resource điều khiển |
| Nhiều Application cần thứ tự phát hành | Bộ điều phối có kiểm tra revision và kết quả từng app |
| Nhóm ApplicationSet cần cập nhật theo nhóm | Cơ chế Progressive Syncs nếu phiên bản và cấu hình phù hợp |
| Dependency là dịch vụ ngoài | Kiểm tra hợp đồng readiness/tác vụ riêng, không chỉ object tồn tại |
| Nhiều phiên bản cùng phục vụ | Thiết kế tương thích và rollout giảm liên kết thời điểm |

Không gom mọi hệ thống vào một Application chỉ để có wave. Phạm vi quyền, ownership, đội vận hành và tốc độ thay đổi cũng cần phù hợp.

Ngược lại, nếu tách một migration khỏi ứng dụng nhưng không có cơ chế kết nối trạng thái, cần thừa nhận phụ thuộc còn nằm ngoài luồng triển khai hiện tại.

Định nghĩa điều kiện bằng kết quả quan sát được, chẳng hạn “schema version 12 đã commit và API B kiểm tra tương thích thành công”, thay vì “đợi app database xanh một lần”.

## 21. Điều phối ngoài bằng sync và wait cần kiểm tra revision

Một quy trình theo bước có thể là:

~~~text
Chọn bộ revision của đợt phát hành
        |
        v
Sync Application dependency
        |
        v
Kiểm tra phase operation, revision và điều kiện dependency
        |
        v
Sync Application consumer
        |
        v
Kiểm tra phase, revision, health và smoke test
~~~

Nếu dùng CLI, luôn kiểm tra mã thoát ngay sau mỗi thao tác. Dừng chuỗi khi dependency chưa đạt, không để một lệnh đọc sau đó ghi đè mã lỗi.

`argocd app wait --health` chỉ chờ health theo điều kiện đã chọn. Nó không có nghĩa “chờ commit mà CI vừa tạo”. Nếu app đang Healthy ở revision cũ, bước chờ chạy sai thời điểm có thể hoàn tất mà chưa xác nhận đợt mới.

Đối chiếu thêm operationState, syncResult revision/bộ revisions, dry-run và thời gian của operation phù hợp. Khi nhiều pipeline cùng sửa một Application, cần điều phối cạnh tranh; một chuỗi lệnh tuần tự trong một job không khóa các actor khác.

Quy trình này vẫn không tạo transaction nguyên tử giữa các app. Nếu consumer thất bại sau khi dependency đã đổi dữ liệu, cần phương án tiếp tục/khôi phục theo hợp đồng tương thích, không mặc định rollback đồng loạt.

## 22. Progressive Syncs là cơ chế riêng, không phải wave toàn cục

ApplicationSet có cơ chế Progressive Syncs/RollingSync ở các phiên bản và cấu hình hỗ trợ. Nó nhóm Application theo label, kiểm soát số lượng cập nhật và điều kiện chuyển nhóm.

Đây là một cơ chế điều phối riêng cần được bật, cấu hình và kiểm thử; không xuất hiện chỉ vì resource con có annotation sync-wave. Tài liệu cũng mô tả ảnh hưởng của RollingSync tới auto-sync của Application sinh ra, nên cần đọc toàn bộ semantics trước khi chọn. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/)

Khi đánh giá, hỏi:

- Những Application nào được chọn vào mỗi bước?
- Application không khớp selector được xử lý thế nào?
- Điều kiện Healthy có đủ cho hợp đồng dependency không?
- Revision và policy nào đang được điều phối?
- Manual sync hoặc một actor ngoài luồng có thể làm gì?
- Khi dừng giữa nhóm, trạng thái còn lại được ghi nhận thế nào?

Không xem một strategy cập nhật theo nhóm như bộ giải mọi phụ thuộc nghiệp vụ. Nó chỉ hữu ích khi tín hiệu và phạm vi quản lý tương thích với yêu cầu phát hành.

## 23. Những lỗi thiết kế cần nhận ra

| Suy luận | Vấn đề |
| --- | --- |
| PreSync là kiểm tra không ai có thể bỏ qua | Selective sync và những đường thao tác khác có semantics riêng |
| Chọn ít resource luôn an toàn hơn | Có thể bỏ đầu vào hoặc kiểm tra bắt buộc |
| Job cùng tên tồn tại nên hook vừa chạy | Có thể là object của operation trước |
| Hai app có wave -1 và 1 nên có thứ tự | Wave thuộc các operation độc lập |
| Cha Synced nghĩa con đã phát hành xong | Có thể cha chỉ áp dụng spec Application |
| Con Healthy nghĩa đúng revision mới | Health có thể chưa gắn với revision đích |
| Tắt auto-sync cha ngăn con triển khai | Policy và nguồn con vẫn có thể hoạt động |
| ApplyOutOfSyncOnly luôn như selective sync | Cần phân biệt theo tài liệu/phiên bản |
| Dependency sync xong nên rollback consumer sẽ hoàn tác tất cả | Thay đổi dữ liệu và tài nguyên khác có vòng đời riêng |
| Thêm wave rất âm sẽ giải quyết phụ thuộc ngoài | Không tạo thêm cơ chế chờ hoặc tín hiệu chưa có |

Một sơ đồ phụ thuộc tốt ghi cả resource, controller và điều kiện chuyển tiếp. Nếu một mũi tên chỉ mang nghĩa “hy vọng bước trước đã xong”, workflow chưa có đủ bằng chứng.

## 24. Tiêu chí hoàn thành

Sau bài học, cần có:

- Bảng so sánh full sync, selective sync và ApplyOutOfSyncOnly.
- Kết quả lab cùng revision B: full sync bị PreSync chặn, selective ConfigMap có hành vi khác.
- Bằng chứng hook của đúng operation bằng UID, thời gian và resource result.
- Mô tả giới hạn lịch sử/rollback của selective sync.
- Một sơ đồ phụ thuộc ít nhất hai Application và bên thực sự điều phối.
- Điều kiện readiness/freshness được chọn cho dependency.
- Kế hoạch đưa nguồn lab về trạng thái nhất quán sau phép thử.

Tự kiểm tra: “Nếu người vận hành chỉ sync Deployment, migration nào được chứng minh đã chạy?”, “Wave này thuộc operation nào?” và “Healthy đang nói về revision nào?”.

Khi các câu trả lời có phạm vi và bằng chứng rõ ràng, bạn có thể dùng hook cho đúng vai trò, chọn thao tác một phần có chủ đích và thiết kế phụ thuộc xuyên Application bằng một cơ chế thật sự điều phối được chúng.
