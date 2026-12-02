# Xung đột giữa hai lần triển khai hoặc giữa tự động hóa với sửa tay

Trong một môi trường triển khai, nhiều tác nhân có thể cùng thay đổi một service: hai pipeline chạy gần nhau, người vận hành sửa trực tiếp trên cluster, GitOps controller đang reconcile, một script khẩn cấp cập nhật cấu hình hoặc một job hạ tầng đang áp dụng state. Mỗi tác nhân có thể hành động hợp lệ khi đứng riêng, nhưng khi cùng tác động lên một tài nguyên, chúng có thể ghi đè lẫn nhau hoặc tạo ra trạng thái mà không bên nào dự định.

Ví dụ, pipeline A chuẩn bị triển khai image 4.2.0. Trong lúc A đang chờ rollout, pipeline B triển khai image 4.2.1. A tiếp tục chạy lệnh scale hoặc apply manifest cũ và vô tình đưa image về 4.2.0. Một tình huống khác: GitOps khai báo 6 replica, người trực sự cố scale thủ công xuống 2 để giảm tải; controller phát hiện drift rồi tự scale lên 6. Nếu người vận hành không biết controller vẫn đang reconcile, thao tác giảm tải có thể chỉ tồn tại trong vài giây.

Đây là sự cố về **quyền sở hữu trạng thái, đồng thời và thứ tự áp dụng thay đổi**. Muốn xử lý đúng, cần xác định tác nhân nào đang quản lý tài nguyên, thay đổi nào là mới nhất và được phê duyệt, thao tác nào đã thực sự áp dụng, cũng như cách đưa hệ thống về một trạng thái nhất quán mà không làm mất dữ liệu hoặc bằng chứng.

## 1. Nhận diện các dạng xung đột triển khai

Xung đột có thể xuất hiện ở nhiều lớp:

- **Pipeline với pipeline:** hai release cùng deploy một service, chạy migration hoặc thay đổi cùng một resource.
- **Automation với thao tác thủ công:** người vận hành sửa trực tiếp tài nguyên trong khi GitOps, Terraform hoặc pipeline tiếp tục quản lý nó.
- **Controller với controller:** hai automation controller hoặc hai cấu hình quản lý cùng một resource/field.
- **Release mới với release cũ:** pipeline cũ tiếp tục sau khi một release mới đã supersede nó.
- **Application với migration job:** application startup hoặc nhiều job cùng thay đổi schema/dữ liệu.
- **Configuration với runtime:** thay đổi secret, flag, routing hoặc replica trong khi workload đang rollout.
- **Environment với environment:** thao tác nhầm context, cluster, namespace, account hoặc workspace làm một release ghi vào sai đích.

Dấu hiệu thường gặp:

- Image hoặc config vừa cập nhật lại quay về giá trị cũ.
- Replica count thay đổi qua lại dù không có quyết định scale tương ứng.
- Pipeline A báo thành công nhưng resource thực tế mang revision của pipeline B.
- GitOps liên tục báo drift hoặc sync lặp.
- Terraform plan thay đổi resource do một người khác vừa cập nhật.
- Hai migration runner cùng thực thi hoặc migration ledger có trạng thái bất thường.
- Một hotfix thủ công biến mất sau lần reconcile tiếp theo.
- ResourceVersion, ETag hoặc state lock báo conflict.
- Release record và trạng thái trên nền tảng không khớp.

Không phải mọi thay đổi liên tiếp đều là xung đột. Một pipeline mới có thể chủ động supersede pipeline cũ; autoscaler có thể thay đổi replica theo policy; controller có thể cập nhật metadata bình thường. Cần đối chiếu actor, intent, revision và thời điểm trước khi kết luận.

## 2. Vì sao hai tác nhân cùng thay đổi một tài nguyên?

Xung đột thường xuất hiện khi nhiều tác nhân đọc cùng một trạng thái ban đầu rồi ghi những kết quả khác nhau.

Giả sử resource đang có image A. Pipeline 1 đọc trạng thái đó và chuẩn bị ghi image B. Pipeline 2 cũng đọc trạng thái image A rồi chuẩn bị ghi image C. Nếu không có kiểm soát đồng thời, thao tác ghi sau cùng có thể thắng dù nó được tạo từ một snapshot cũ.

~~~text
Thời điểm 1: Pipeline A đọc image A
Thời điểm 2: Pipeline B đọc image A
Thời điểm 3: Pipeline B ghi image C
Thời điểm 4: Pipeline A ghi image B từ manifest cũ

Trạng thái cuối: image B
Ý định mới hơn của Pipeline B đã bị ghi đè
~~~

Đây là lost update. Nó có thể xảy ra trong database, API resource, file cấu hình, state store hoặc deployment manifest.

Một biến thể là check-then-act race:

~~~text
if no deployment is running:
    start deployment
~~~

Hai pipeline có thể cùng kiểm tra và đều thấy không có deployment đang chạy trước khi một bên tạo operation. Cần thao tác acquire/compare-and-set nguyên tử thay vì dựa vào lần đọc riêng lẻ.

Các nguyên nhân sâu hơn gồm:
- Không có khóa theo service/environment/resource.
- Pipeline không kiểm tra release revision trước khi ghi.
- Lệnh apply dùng manifest cũ nhưng không có optimistic concurrency guard.
- Tác nhân không biết resource đang do controller khác quản lý.
- Thay đổi thủ công không được ghi lại vào source of truth.
- Retry sau timeout tạo operation thứ hai trong khi operation đầu vẫn chạy.
- Một bước cleanup hoặc rollback chạy muộn hơn release mới.

## 3. Phân biệt desired state, observed state và actor

Để điều tra, cần tách ba câu hỏi:

- **Desired state:** hệ thống được yêu cầu đạt trạng thái nào?
- **Observed state:** tài nguyên thực tế đang ở trạng thái nào?
- **Actor/owner:** ai hoặc controller nào đã tạo ra thay đổi gần nhất?

Desired state có thể nằm trong Git, Terraform configuration, release manifest, API request hoặc policy. Observed state đến từ cluster, cloud API, database hoặc runtime. Actor có thể là người dùng, pipeline identity, GitOps controller, autoscaler hoặc một service account.

Một bảng điều tra nên có:

| Thành phần | Cần ghi nhận |
|---|---|
| Resource | Loại, tên, namespace/project/account |
| Desired revision | Commit SHA, config revision hoặc release ID |
| Observed revision | Generation, resourceVersion, image digest hoặc provider state |
| Actor | User, service account, pipeline run hoặc controller |
| Timestamp | Thời điểm submit, accept và apply |
| Operation | Operation ID, job ID hoặc deployment revision |
| Field ownership | Tác nhân quản lý field nào nếu nền tảng hỗ trợ |
| Result | Thành công, bị supersede, conflict, partial hoặc unknown |

Không chỉ xem ai là người cuối cùng sửa resource. Thay đổi cuối cùng có thể là controller phản ánh một thay đổi trước đó. Cần dựng timeline từ audit log và operation record để hiểu chuỗi nguyên nhân.

## 4. Xác định source of truth và quyền sở hữu

Một resource nên có nguồn quản lý có thẩm quyền được xác định rõ. Ví dụ:

- Application manifest được quản lý bởi một GitOps repository.
- Hạ tầng cloud được quản lý bởi một Terraform workspace.
- Image version được cập nhật bởi release pipeline.
- Replica count được điều khiển bởi autoscaler.
- Secret được quản lý bởi secret manager.
- Schema được quản lý bởi migration runner chuyên biệt.

Một số field có thể thuộc các owner khác nhau. Ví dụ, GitOps quản lý Deployment template nhưng Horizontal Pod Autoscaler quản lý replica count. Nếu GitOps cũng liên tục áp đặt replica count, hai controller sẽ tranh quyền trên cùng field.

Cần ghi rõ:
- Resource nào có một owner chính.
- Field nào được controller khác quản lý.
- Ai được phép thực hiện emergency override.
- Thao tác thủ công có thời hạn bao lâu.
- Làm thế nào để chuyển quyền quản lý hoặc đưa thay đổi trở lại source of truth.
- Cách phát hiện một resource bị quản lý bởi nhiều automation.

Không nên để một pipeline và một người vận hành cùng thay đổi cùng field mà không có quy tắc phối hợp. Khi một field có nhiều nguồn điều khiển, cần phân định ownership hoặc thiết kế cơ chế phối hợp rõ ràng.

## 5. Hai pipeline cùng triển khai một service

Một service có thể nhận nhiều release gần nhau. Ví dụ, commit mới được merge khi pipeline của commit trước vẫn đang rollout. Nếu pipeline cũ tiếp tục thực hiện các bước sau, nó có thể ghi đè candidate mới.

Cần định nghĩa chính sách concurrency cho mỗi phạm vi:

- **Serialize:** chỉ một deployment cho service/environment được chạy tại một thời điểm; pipeline sau chờ.
- **Cancel older:** release mới hơn hủy hoặc supersede pipeline cũ nếu thao tác cũ có thể dừng an toàn.
- **Reject stale:** pipeline cũ không được phép ghi nếu release sequence hoặc source revision đã lỗi thời.
- **Allow independent:** cho phép chạy song song khi resource và dependency hoàn toàn độc lập.

Khóa nên được đặt theo phạm vi tài nguyên thực sự tranh chấp. Ví dụ, hai service độc lập có thể deploy song song, nhưng hai pipeline cùng sửa Deployment `orders-api` ở production phải được serialize hoặc dùng cơ chế compare-and-set.

Không nên chỉ dùng một concurrency group toàn repository nếu nhiều service không liên quan cần phát hành độc lập. Ngược lại, khóa chỉ theo pipeline name có thể không ngăn hai workflow khác nhau cùng sửa một resource. Chọn khóa theo service, environment, database/schema hoặc resource scope.

## 6. Release sequence, revision và stale deployment

Mỗi lần release nên có định danh ổn định để xác định thay đổi nào mới hơn. Có thể dùng:

- Pipeline run ID.
- Release ID.
- Commit SHA.
- Artifact digest.
- Monotonic deployment sequence.
- Resource generation hoặc revision do nền tảng cấp.

Khi pipeline bắt đầu, nó ghi nhận candidate revision. Trước mỗi bước ghi quan trọng, nó kiểm tra candidate còn được phép áp dụng không. Nếu đã có release mới hơn được chấp nhận, pipeline cũ phải dừng hoặc chuyển sang trạng thái Superseded.

Không nên chỉ so sánh timestamp của máy runner. Clock skew hoặc job bắt đầu sớm nhưng kết thúc muộn có thể làm thứ tự sai. Dùng sequence hoặc revision từ nguồn có thẩm quyền nếu có thể.

Ví dụ logic:

~~~text
candidate = release sequence 108
current desired sequence = 109

if candidate < current desired sequence:
    mark candidate as SUPERSEDED
    stop before mutating target
else:
    apply candidate using concurrency guard
~~~

Kiểm tra stale revision ở đầu pipeline là chưa đủ nếu release khác có thể được merge trong lúc pipeline đang chạy. Cần kiểm tra lại gần thời điểm apply hoặc dùng cơ chế khóa/conditional update để thao tác kiểm tra và ghi không bị race.

## 7. Serialize deployment bằng lock hoặc concurrency group

Một khóa triển khai giúp chỉ một operation trong phạm vi xác định được phép thay đổi tài nguyên tại một thời điểm.

Khóa có thể nằm ở:
- CI/CD concurrency group hoặc environment lock.
- Deployment orchestrator.
- Database advisory lock cho migration.
- Distributed lock service.
- Resource lock của cloud provider.
- Một release coordinator dùng chung.

Một khóa cần có:
- Scope ổn định và thống nhất giữa mọi pipeline.
- Owner ID duy nhất cho lần chạy.
- Acquire nguyên tử.
- Timeout chờ và policy khi khóa đang bận.
- Lease/heartbeat nếu khóa có thời hạn.
- Fencing token hoặc cơ chế từ chối stale owner khi cần.
- Release trong cleanup path và xử lý khi runner bị mất.

Chỉ giới hạn số job song song trong một pipeline không ngăn được workflow khác hoặc thao tác thủ công. Tất cả tác nhân có thể thay đổi cùng resource phải tuân theo cùng protocol, hoặc target phải có cơ chế optimistic concurrency bảo vệ.

Không xóa lock record chỉ vì pipeline báo timeout. Trước khi giải phóng thủ công, xác minh owner cũ đã dừng và operation từ xa không còn chạy.

## 8. Optimistic concurrency và compare-and-set

Không phải mọi hệ thống đều cần khóa độc quyền trong suốt thời gian triển khai. Một số API hỗ trợ optimistic concurrency: client đọc resource cùng version, rồi chỉ ghi nếu version chưa thay đổi.

Ví dụ, resource có `resourceVersion` hoặc API có ETag. Client gửi conditional update với version đã đọc. Nếu một tác nhân khác thay đổi resource trước, server từ chối cập nhật với conflict hoặc precondition failure.

Mô hình:

~~~text
read resource -> version 17
prepare desired update
write only if version is still 17

if version changed:
    reject update
    read latest state
    reconcile intent
~~~

Cơ chế này ngăn lost update nhưng không tự giải quyết ý nghĩa của hai thay đổi. Khi gặp conflict, không nên chỉ retry cùng payload cũ. Cần đọc trạng thái mới, xác định field nào đã đổi và hợp nhất intent nếu hợp lệ.

Với HTTP, ETag/If-Match có thể bảo vệ update nếu API hỗ trợ. Với Kubernetes, update có thể bị từ chối khi resourceVersion đã cũ; client cần đọc lại và xử lý conflict theo semantics của controller/API. Không bỏ qua conflict bằng cách force ghi nếu chưa hiểu tác động.

## 9. Xung đột field ownership trong Kubernetes và GitOps

Trong Kubernetes, nhiều controller có thể cập nhật cùng một object. Server-side apply có field manager để ghi nhận manager nào sở hữu các field được apply. Khi hai manager cùng muốn sở hữu một field, API server có thể báo field conflict thay vì âm thầm ghi đè.

Đây là tín hiệu cần giải quyết ownership. Ví dụ:
- GitOps controller quản lý spec replicas.
- Horizontal Pod Autoscaler cũng điều chỉnh replicas.
- Một người vận hành chạy scale thủ công.
- Pipeline khác apply một manifest có replicas cũ.

Nếu replicas được điều khiển bởi HPA, manifest GitOps nên được thiết kế để không tranh chấp field đó theo cách phù hợp với công cụ và policy. Nếu có emergency override, cần hiểu lần reconcile sau sẽ làm gì và cách ghi lại trạng thái mong muốn.

Không dùng force apply như cách mặc định để xóa conflict. Force có thể chuyển ownership field và ghi đè thay đổi hợp lệ của manager khác. Chỉ dùng khi owner mới đã được xác định và thay đổi được review.

## 10. GitOps reconciliation và sửa tay khẩn cấp

Trong GitOps, controller liên tục so sánh cluster với repository. Sửa tay trên cluster có thể bị controller ghi đè trong lần sync tiếp theo. Ngược lại, nếu tạm suspend reconciliation nhưng quên bật lại, cluster có thể drift lâu dài so với source of truth.

Một quy trình emergency change nên có các bước:

1. Xác định resource và field cần thay đổi.
2. Kiểm tra GitOps application, sync status và controller đang quản lý.
3. Chọn phạm vi suspend/override phù hợp nếu runbook cho phép.
4. Ghi nhận actor, lý do, thời điểm và giá trị trước/sau.
5. Thực hiện thay đổi khẩn cấp có giới hạn.
6. Xác minh tác động runtime và theo dõi.
7. Tạo commit tương ứng vào repository hoặc revert override khi hết nhu cầu.
8. Bật lại reconciliation.
9. Xác nhận desired state và observed state hội tụ, không còn drift ngoài dự kiến.

Nếu có thể, ưu tiên thay đổi qua Git để controller thực hiện. Nhưng trong incident cần giảm tác động ngay, thao tác trực tiếp có thể được dùng theo quyền và runbook đã định. Điều quan trọng là phải có đường đưa thay đổi trở lại source of truth.

Không suspend toàn bộ controller nếu chỉ một resource bị ảnh hưởng mà công cụ cho phép giới hạn phạm vi. Không bật lại auto-sync trước khi commit phục hồi được review và kiểm tra, nếu điều đó có thể triển khai lại trạng thái gây sự cố.

## 11. Terraform và xung đột state

Với Terraform, nhiều người hoặc pipeline cùng thao tác một state có thể tạo kế hoạch dựa trên snapshot cũ hoặc ghi state cạnh tranh. Backend hỗ trợ state locking giúp chỉ một operation giữ khóa state tại một thời điểm.

Các nguyên tắc:
- Dùng remote backend có locking cho state dùng chung.
- Không dùng local state riêng cho cùng một môi trường như các nguồn độc lập.
- Chờ hoặc dừng khi state lock đang được giữ; xác minh owner trước khi xử lý stale lock.
- Không dùng force-unlock nếu operation cũ vẫn còn chạy.
- Chạy plan từ state mới nhất ngay trước apply.
- Review plan và target workspace/account trước khi thực hiện.
- Không chỉnh sửa state file thủ công trừ quy trình phục hồi được kiểm soát.

State lock ngăn một số trường hợp apply đồng thời, nhưng không giải quyết xung đột giữa Terraform và thay đổi thủ công trên cloud. Nếu người vận hành sửa resource trực tiếp, lần plan sau có thể phát hiện drift. Cần quyết định đưa thay đổi vào configuration, revert nó trên provider hoặc import/refresh theo quy trình.

Không chạy apply từ một plan cũ sau khi state đã thay đổi. Plan có thể không còn phản ánh trạng thái hiện tại và có thể đề xuất thay đổi ngoài dự kiến.

## 12. Xung đột giữa automation và thao tác thủ công

Thao tác thủ công thường xuất hiện trong incident vì cần phản ứng nhanh. Nó có thể hợp lệ nhưng cần được xem như một thay đổi production có owner và bằng chứng.

Các ví dụ:
- Scale replica để giảm tải.
- Tắt feature flag.
- Thay route hoặc backend pool.
- Chỉnh timeout hoặc connection pool.
- Tạm dừng worker hoặc queue consumer.
- Thu hồi credential.
- Sửa ConfigMap hoặc secret reference.

Rủi ro phát sinh khi automation vẫn áp đặt giá trị cũ hoặc khi thao tác thủ công không được đưa vào source of truth. Có thể xảy ra hai kết quả đối nghịch: automation ghi đè hotfix, hoặc hotfix tồn tại nhưng pipeline sau đó ghi đè một cấu hình mới đã được review.

Một emergency change record tối thiểu cần lưu:
- Incident ID và resource scope.
- Người thực hiện và người chịu trách nhiệm.
- Giá trị trước/sau.
- Lý do và thời điểm.
- Automation/controller nào có thể ghi đè.
- Thời hạn hoặc điều kiện hết hiệu lực.
- Commit hoặc change request dùng để đồng bộ source of truth.
- Kết quả xác minh và cách hoàn tất.

Không dùng shared admin account cho thao tác thủ công nếu có thể dùng identity cá nhân hoặc break-glass identity có audit. Sau sự cố, thu hồi quyền tạm và kiểm tra thay đổi còn tồn tại.

## 13. Xung đột giữa autoscaler và deployment pipeline

Một số field được điều khiển bởi controller runtime như HPA, cluster autoscaler hoặc policy controller. Pipeline có thể apply giá trị mong muốn nhưng controller khác tiếp tục điều chỉnh theo metric.

Ví dụ, pipeline deploy manifest có replicas = 4 trong khi HPA đang điều chỉnh từ 4 lên 12 theo CPU. Nếu manifest liên tục áp lại replicas = 4, autoscaling có thể bị triệt tiêu hoặc xảy ra dao động.

Cần phân định:
- Field do release pipeline sở hữu.
- Field do autoscaler sở hữu.
- Field do policy controller sở hữu.
- Field chỉ được đặt giá trị khởi tạo và sau đó do controller khác điều khiển.

Theo dõi các event và audit để phân biệt autoscaler đang hoạt động đúng với một pipeline ghi đè policy. Không xem mọi thay đổi ngoài manifest là drift cần sửa. Một số field thay đổi là hành vi dự kiến của controller.

## 14. Xung đột ở migration, job và tác vụ bất đồng bộ

Hai pipeline có thể cùng chạy migration hoặc một pipeline cũ có thể tiếp tục sau khi caller timeout. Nếu không có lock và operation tracking, các tác vụ có thể thực thi đồng thời hoặc bị submit trùng.

Cần bảo vệ:
- Migration theo database/schema scope.
- Backfill theo partition hoặc checkpoint.
- Scheduled job có khả năng chạy trùng.
- Queue consumer và replay.
- Cloud operation tạo/xóa resource.
- Task có side effect ngoài database.

Mỗi operation nên có ID, owner, release ID và trạng thái bền vững. Trước khi retry sau timeout, truy vấn trạng thái operation đầu tiên. Dùng idempotency key khi API hỗ trợ.

Với migration, tách runner khỏi startup của từng replica và dùng atomic lock. Với backfill, chia partition và claim công việc nguyên tử nếu cần chạy song song. Với job đã chạy một phần, xác minh checkpoint và side effect trước khi khởi chạy lại.

## 15. Conflict resolution: đọc lại, hợp nhất intent và áp dụng có điều kiện

Khi một update bị conflict, cách xử lý an toàn thường là:

1. Dừng bước ghi hiện tại và lưu thông tin conflict.
2. Đọc lại resource hoặc state mới nhất từ nguồn có thẩm quyền.
3. So sánh field nào đã thay đổi và actor nào thay đổi.
4. Xác định hai intent có thể hợp nhất không.
5. Nếu thay đổi của tác nhân khác hợp lệ, giữ lại field đó.
6. Tạo desired state mới từ trạng thái hiện tại cộng với phần thay đổi còn được phép.
7. Áp dụng bằng conditional update hoặc dưới khóa phù hợp.
8. Đọc lại sau khi ghi và xác minh outcome.

Không retry nguyên payload cũ vô hạn. Điều đó có thể gây conflict loop hoặc ghi đè một thay đổi mới hơn.

Ví dụ, pipeline chỉ cần cập nhật image nhưng manifest của nó còn chứa replicas = 4. Trong lúc đó HPA đã scale lên 9. Nếu apply toàn bộ manifest cũ, pipeline có thể ghi đè replicas. Có thể tách quyền quản lý field hoặc dùng cơ chế patch chỉ thay image theo API và policy phù hợp.

Nếu hai intent không thể hợp nhất, cần người có thẩm quyền quyết định thứ tự hoặc chọn trạng thái đích. Không tự động chọn “last writer wins” nếu field ảnh hưởng đến dữ liệu, bảo mật hoặc traffic production.

## 16. Phục hồi khi hai release đã ghi đè lẫn nhau

Khi phát hiện xung đột đã xảy ra, trước tiên cần ngăn các tác nhân tiếp tục ghi đè:

1. Tạm dừng hoặc serialize các pipeline liên quan.
2. Xác định release nào đang được phép làm desired state.
3. Lưu trạng thái resource hiện tại, audit log và operation ID.
4. Xác định thay đổi nào đã áp dụng và tác vụ nào còn chạy.
5. Đối chiếu với commit, release record và artifact digest đã được phê duyệt.
6. Chọn một revision đích có thẩm quyền.
7. Hợp nhất các thay đổi hợp lệ; loại bỏ thay đổi stale hoặc không được phê duyệt.
8. Áp dụng trạng thái đích qua source of truth hoặc conditional update.
9. Theo dõi reconciliation và kiểm tra runtime.
10. Mở lại pipeline theo concurrency policy mới.

Nếu xung đột ảnh hưởng đến schema hoặc dữ liệu, không chỉ đưa image về release mới nhất. Cần kiểm tra migration, message và side effect đã xảy ra trong cả hai release. Một pipeline có thể báo failed trong khi thao tác từ xa vẫn hoàn tất; phải đối soát trạng thái thật.

## 17. Ví dụ: hai pipeline cùng deploy Orders API

Giả sử pipeline A được tạo từ commit 120, muốn triển khai image `orders-api:4.2.0`. Trong lúc A đang chờ readiness, commit 121 được merge và pipeline B triển khai image `orders-api:4.2.1`.

Một tình huống xung đột:
1. A apply manifest cho 4.2.0.
2. B apply manifest cho 4.2.1.
3. B hoàn tất rollout và smoke test.
4. A tiếp tục bước post-deploy, chạy lệnh apply cũ lần nữa.
5. Deployment quay về 4.2.0 dù release 4.2.1 đã được chấp nhận.

Cách ngăn:
- Khóa deployment theo service và environment.
- Gắn release sequence hoặc commit SHA vào operation.
- Trước mỗi bước ghi, kiểm tra candidate chưa bị supersede.
- Chỉ pipeline sở hữu release hiện tại mới được phép promotion.
- Lệnh post-deploy chỉ đọc trạng thái hoặc thao tác trên operation ID của chính nó.

Cách phục hồi:
1. Dừng các pipeline đang ghi.
2. Xác định release sequence được phê duyệt mới nhất.
3. Kiểm tra schema và dữ liệu đã thay đổi giữa 4.2.0 và 4.2.1.
4. Áp dụng lại 4.2.1 qua pipeline có thẩm quyền.
5. Theo dõi đúng revision và xác minh smoke test.
6. Đánh dấu A là Superseded, không ghi nhận nó là release thành công.

## 18. Ví dụ: người vận hành scale thủ công nhưng GitOps ghi đè

Giả sử Git khai báo Orders API có 8 replica. Trong incident, on-call thấy database quá tải và scale Deployment xuống 3 replica để giảm connection. GitOps controller vẫn đang theo dõi repository và tự động sync. Vài phút sau, controller đưa replicas về 8.

Sự cố không chỉ là “GitOps ghi đè sửa tay”. Có thể giá trị 8 được khai báo bởi release trước, còn thay đổi 3 là một biện pháp khẩn cấp có chủ ý. Cần làm rõ ai sở hữu replica count và policy autoscaling.

Quy trình:
1. Xác định replica count do GitOps, HPA hay người vận hành quản lý.
2. Kiểm tra controller sync status và audit actor.
3. Nếu giảm replica là biện pháp khẩn cấp đã được phê duyệt, cập nhật desired state hoặc suspend đúng phạm vi theo runbook.
4. Theo dõi database load, request latency và capacity.
5. Tạo commit phản ánh trạng thái tạm thời hoặc policy scale mới.
6. Khi incident kết thúc, tăng capacity theo kế hoạch và cập nhật Git.
7. Bật lại reconciliation và xác nhận không còn drift.
8. Review vì sao GitOps và thao tác khẩn cấp cùng quản lý một field.

Nếu HPA nên sở hữu replicas, cấu hình cần tránh để GitOps áp đặt một giá trị cố định cạnh tranh với autoscaler. Nếu GitOps sở hữu replicas, emergency override cần được đồng bộ trở lại Git.

## 19. Kiểm soát thao tác khi trạng thái chưa rõ

Một số tình huống không thể xác định ngay operation nào đang có hiệu lực: runner mất kết nối, API trả timeout, controller event đến trễ hoặc audit log chưa cập nhật.

Khi đó:
- Gắn trạng thái release là Unknown/Needs reconciliation.
- Không submit lại thao tác có side effect khi chưa tra cứu operation cũ.
- Không force apply hoặc xóa lock chỉ để bỏ qua conflict.
- Đọc trạng thái từ nguồn có thẩm quyền và so sánh revision.
- Kiểm tra operation đang chạy, job, migration và task nền.
- Giữ traffic hoặc rollout ở phạm vi an toàn theo incident policy.
- Thu thập bằng chứng và owner cho bước xác minh tiếp theo.

Timeout của caller không chứng minh thao tác từ xa đã dừng. Một pipeline cũ có thể vẫn đang chạy trong orchestrator. Trước khi mở pipeline mới, phải biết operation cũ đã hoàn tất, bị hủy hay vẫn đang tiến hành.

## 20. Observability và audit cho xung đột triển khai

Muốn phát hiện và điều tra conflict, mỗi thay đổi cần có định danh và actor. Các trường nên được ghi nhận:

- Service, environment và resource identity.
- Release ID, pipeline run ID và commit SHA.
- Artifact digest và config revision.
- Actor identity và automation/controller name.
- Desired revision trước/sau.
- ResourceVersion, ETag, generation hoặc state serial.
- Operation ID và trạng thái.
- Acquire/release lock, lease và fencing token nếu có.
- Conflict response, retry count và resolution.
- Emergency override record.
- Kết quả rollout, health check và smoke test.

Metric có thể theo dõi:
- Số deployment conflict theo service/environment.
- Số pipeline bị supersede hoặc stale.
- Lock wait duration và lock timeout.
- Conditional update conflict rate.
- GitOps drift/sync loop.
- Terraform lock contention và stale lock.
- Tỷ lệ retry sau conflict.
- Thời gian từ emergency override đến khi source of truth được cập nhật.

Log cần có correlation ID để nối pipeline, controller và resource audit. Không ghi secret, token hoặc nội dung nhạy cảm trong metadata release.

## 21. Quy tắc thiết kế để giảm xung đột

Một số quy tắc giúp giảm khả năng nhiều tác nhân tranh quyền:

- Mỗi resource/field có owner rõ ràng.
- Dùng một source of truth cho từng lớp cấu hình.
- Serialize thay đổi trên resource dùng chung.
- Dùng optimistic concurrency cho update có thể bị stale.
- Gắn release sequence và artifact digest vào mỗi operation.
- Dừng pipeline cũ khi release mới supersede.
- Tách field do autoscaler hoặc controller quản lý khỏi manifest do pipeline áp đặt.
- Tách migration runner khỏi startup của application replicas.
- Dùng idempotency và durable operation ID cho tác vụ bất đồng bộ.
- Quy định quy trình emergency override và thời hạn.
- Đưa thay đổi thủ công trở lại source of truth.
- Kiểm thử race condition giữa pipeline, GitOps và thao tác vận hành.

Không phải mọi thay đổi cần một global lock. Khóa quá rộng làm giảm tốc độ phát hành và tạo hàng đợi không cần thiết. Dùng khóa đúng phạm vi, còn những thay đổi độc lập có thể chạy song song.

## 22. Checklist xử lý xung đột giữa hai lần triển khai hoặc sửa tay

Khi phát hiện conflict, hãy xác nhận:

- [ ] Resource, environment, namespace/account và phạm vi ảnh hưởng được xác định.
- [ ] Các pipeline, controller và người vận hành đã thay đổi resource được liệt kê.
- [ ] Release ID, commit SHA, artifact digest và revision được đối chiếu.
- [ ] Desired state và observed state được đọc từ nguồn có thẩm quyền.
- [ ] Operation cũ đã được xác định là chạy, hoàn tất, hủy hay unknown.
- [ ] Field ownership giữa GitOps, autoscaler, Terraform và thao tác thủ công được làm rõ.
- [ ] Pipeline stale hoặc superseded không còn được phép ghi.
- [ ] Lock hoặc optimistic concurrency bảo vệ thao tác cập nhật.
- [ ] Conflict được giải quyết bằng cách đọc lại và hợp nhất intent, không retry payload cũ mù quáng.
- [ ] Migration, backfill, queue và side effect đã được kiểm tra nếu có liên quan.
- [ ] Emergency override có actor, lý do, thời hạn và kế hoạch đồng bộ source of truth.
- [ ] Resource sau phục hồi khớp desired revision đã phê duyệt.
- [ ] Readiness, rollout, smoke test và metric sau thay đổi đạt.
- [ ] Audit record và quy tắc ngăn tái diễn được cập nhật.

Xung đột triển khai không được giải quyết chỉ bằng cách chạy lại pipeline hoặc force apply. Cần xác định source of truth, owner của từng field, revision nào còn hiệu lực và thao tác nào đã thực sự hoàn tất. Khóa theo đúng phạm vi, kiểm tra revision trước khi ghi và xử lý conflict bằng cách đọc lại trạng thái mới giúp tránh lost update. Với sửa tay khẩn cấp, hãy ghi nhận override, phối hợp controller và đưa trạng thái phục hồi trở lại nguồn quản lý để automation không tiếp tục ghi đè lẫn nhau.

