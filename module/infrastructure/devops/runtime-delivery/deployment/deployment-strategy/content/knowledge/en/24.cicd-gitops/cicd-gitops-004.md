# Khóa hoặc điều phối các lần triển khai cùng tác động một phạm vi

> **Chương:** CI/CD và GitOps  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao hai pipeline cùng thay đổi một service, cluster, database hoặc traffic route có thể gây xung đột.
2. Xác định phạm vi cần điều phối và chọn lock granularity phù hợp.
3. Phân biệt mutex/exclusive lock, queue tuần tự, lease, optimistic concurrency và single-writer model.
4. Thiết kế lock có owner, TTL, heartbeat, fencing token, timeout và cơ chế giải phóng an toàn.
5. Phát hiện stale lock, split-brain, deadlock, pipeline bị treo và thao tác từ kênh ngoài pipeline.
6. Phối hợp CI/CD với GitOps reconciler để tránh nhiều writer cùng sửa desired state.
7. Điều phối migration database, rollout service, traffic shift và thay đổi shared dependency.
8. Thiết kế thứ tự triển khai khi một release cần nhiều scope và có dependency.
9. Xử lý cancellation, retry, rollback và emergency deployment mà không để release cũ ghi đè release mới.
10. Xây dựng metrics, audit trail, runbook và bài thực hành kiểm tra concurrency.

## 1. Vì sao phải khóa hoặc điều phối deployment?

Trong một hệ thống có nhiều team và pipeline, các lần triển khai có thể được kích hoạt gần như đồng thời:

- Một pipeline cập nhật Catalog API.
- Pipeline khác thay ConfigMap của cùng service.
- Một GitOps controller đang reconcile manifest production.
- Một job database chạy migration trên schema dùng chung.
- Một release khác chuyển traffic giữa stable và candidate.
- Một thao tác thủ công được thực hiện trong lúc pipeline vẫn chạy.

Nếu các thay đổi tác động tới cùng một tài nguyên hoặc cùng một phạm vi, chúng có thể ghi đè trạng thái của nhau hoặc tạo ra một trạng thái trung gian không hợp lệ.

Ví dụ, pipeline A triển khai image v12 và đặt replica count thành 6. Pipeline B triển khai cấu hình v13 và cập nhật cùng Pod template. Nếu cả hai cùng sửa một Deployment, thứ tự ghi và reconcile có thể làm một thay đổi mất đi hoặc rollout chạy với tổ hợp image/config chưa được kiểm thử.

Một ví dụ nghiêm trọng hơn là hai pipeline cùng chạy migration trên một database. Chúng có thể tranh lock, làm tăng tải, chạy DDL theo thứ tự sai hoặc khiến ứng dụng quan sát schema ở trạng thái chuyển tiếp.

**Khóa deployment nhằm điều phối quyền thay đổi một phạm vi tại một thời điểm.** Mục tiêu là bảo đảm thay đổi được thực hiện theo thứ tự có thể dự đoán, kiểm tra được và có thể phục hồi.

Không phải mọi pipeline đều cần một global lock. Điều quan trọng là xác định tài nguyên nào thực sự xung đột, ai là writer có thẩm quyền và điểm nào trong quy trình phải được bảo vệ.

## 2. Xác định phạm vi cần điều phối

### 2.1. Deployment scope là gì?

Deployment scope là tập hợp tài nguyên hoặc trạng thái mà một lần triển khai có thể thay đổi và có thể xung đột với lần triển khai khác.

Một scope có thể là:

- Một service trong một environment.
- Một Deployment hoặc StatefulSet trong một namespace.
- Một cluster hoặc region.
- Một database/schema dùng chung.
- Một gateway/Ingress hoặc traffic routing rule.
- Một nhóm feature flags hoặc configuration bundle.
- Một tập tài nguyên được cập nhật cùng nhau trong một release.

Ví dụ scope key:

```text
production/cluster-a/namespace-catalog/service-catalog-api
production/database/customer-schema
production/region-ap-southeast-1/traffic/catalog-api
production/feature-flags/checkout
```

Scope key phải ổn định và được tạo từ danh tính tài nguyên chuẩn hóa. Không dùng tên hiển thị tùy ý có thể thay đổi theo pipeline.

### 2.2. Khóa quá rộng và khóa quá hẹp

| Granularity | Ưu điểm | Rủi ro |
|---|---|---|
| Global production lock | Dễ hiểu, tránh hầu hết xung đột | Chặn các service độc lập, giảm throughput |
| Cluster lock | Bảo vệ thay đổi cấp cluster | Có thể chặn các namespace/service không liên quan |
| Namespace lock | Giảm xung đột trong namespace | Vẫn khóa quá rộng nếu nhiều service độc lập |
| Service lock | Điều phối release của một service | Không bảo vệ database hoặc gateway dùng chung |
| Resource lock | Tăng concurrency cho tài nguyên độc lập | Phải nhận diện chính xác mọi dependency |
| Shared dependency lock | Bảo vệ database/gateway/queue dùng chung | Cần phối hợp nhiều service consumer |

Khóa quá rộng làm pipeline phải chờ dù không có xung đột. Khóa quá hẹp bỏ sót shared dependency và tạo cảm giác an toàn giả.

### 2.3. Lập conflict map

Trước khi chọn scope, liệt kê tài nguyên mà release có thể thay đổi:

| Thay đổi | Tài nguyên trực tiếp | Shared dependency có thể bị ảnh hưởng |
|---|---|---|
| Deploy image service | Deployment/Pods của service | Database, cache, queue |
| Thay ConfigMap | ConfigMap và Pod template | Tất cả Pod đọc config đó |
| Migration schema | Database/schema/table | Mọi service/worker đọc ghi schema |
| Traffic shift | Ingress/Gateway/Service mesh route | Stable và candidate cùng nhận traffic |
| Xoay credential | Secret/credential provider | Connection pool và mọi consumer |
| Thay cluster policy | Cluster-scoped object | Nhiều namespace/service |

Scope cần bao phủ tài nguyên thực sự bị thay đổi và những thao tác không thể chạy đồng thời an toàn.

### 2.4. Lock scope và rollout scope có thể khác nhau

Một Canary có thể chỉ mở 5% traffic, nhưng nó vẫn thay đổi shared database hoặc gateway route. Vì vậy, lock scope không nhất thiết bằng tỷ lệ traffic hoặc nhóm Pod được triển khai.

Ngược lại, hai service có thể chạy rollout cùng lúc nếu chúng dùng tài nguyên độc lập và dependency đã được thiết kế để tương thích.

Đừng suy luận rằng mỗi pipeline triển khai một service thì không thể xung đột. Xung đột thường nằm ở database, config, secret, routing hoặc cluster resource dùng chung.

## 3. Các cơ chế điều phối phổ biến

### 3.1. Exclusive lock / mutex

Mutex bảo đảm chỉ một owner được phép giữ quyền thay đổi một scope tại một thời điểm.

Luồng cơ bản:

1. Pipeline yêu cầu lock theo scope key.
2. Lock manager xác minh scope chưa có owner hợp lệ.
3. Một pipeline nhận lock và token sở hữu.
4. Pipeline thực hiện các bước thay đổi được bảo vệ.
5. Pipeline giải phóng lock sau khi hoàn tất hoặc thất bại.
6. Pipeline khác chờ hoặc nhận kết quả lock đang bận.

Ưu điểm là mô hình đơn giản và dễ giải thích. Hạn chế là pipeline có thể chờ lâu và lock bị giữ quá hạn nếu owner chết mà không giải phóng.

### 3.2. Queue tuần tự

Queue nhận các yêu cầu deployment và thực hiện theo thứ tự được xác định.

Có thể dùng:

- FIFO theo thời điểm yêu cầu.
- Priority queue cho emergency fix.
- Merge queue cho thay đổi Git.
- Queue theo service/environment.
- Queue có coalescing để bỏ qua release trung gian đã lỗi thời.

Queue giúp tránh nhiều pipeline cùng chạy trên một scope. Tuy nhiên, queue không tự bảo vệ tài nguyên nếu có một đường thay đổi khác bỏ qua queue.

### 3.3. Lease có thời hạn

Lease là quyền sở hữu tạm thời có thời hạn. Owner phải gia hạn định kỳ để tiếp tục giữ quyền.

Một lease thường có:

- Scope key.
- Owner identity.
- Lease ID hoặc generation.
- Thời điểm acquire.
- Thời điểm hết hạn.
- Thời điểm gia hạn gần nhất.
- Fencing token hoặc generation tăng dần nếu hệ thống hỗ trợ.
- Trạng thái và audit metadata.

Lease phù hợp với pipeline dài vì lock có thể tự hết hạn khi owner mất khả năng gia hạn. Tuy nhiên, chỉ có TTL chưa đủ để ngăn một owner cũ tiếp tục ghi sau khi lease đã hết hạn.

### 3.4. Optimistic concurrency

Optimistic concurrency không giữ lock trong toàn bộ thời gian. Writer đọc revision hiện tại, chuẩn bị thay đổi và chỉ commit nếu revision chưa bị thay đổi bởi writer khác.

Ví dụ:

- Đọc resourceVersion hoặc Git commit SHA.
- Tạo patch dựa trên revision đó.
- Commit với điều kiện revision vẫn khớp.
- Nếu có conflict, đọc lại state và tính toán lại thay đổi.

Cơ chế này phù hợp với cập nhật ngắn, có thể retry và không cần giữ quyền độc quyền lâu. Nó không thay thế lock cho chuỗi thao tác nhiều bước có side effect không thể đảo ngược.

### 3.5. Single-writer model

Single-writer nghĩa là một hệ thống hoặc controller được chỉ định làm writer có thẩm quyền cho một phạm vi. Các actor khác chỉ gửi desired change tới writer đó.

Ví dụ:

- Developer tạo pull request.
- Merge queue tuần tự hóa thay đổi.
- GitOps controller duy nhất reconcile cluster.
- Pipeline không chạy lệnh apply trực tiếp song song với controller.
- Thay đổi ngoài GitOps được thực hiện qua quy trình break-glass có audit.

Single-writer giảm số nơi có thể ghi desired state. Nó không tự giải quyết các tác động runtime tới database hoặc dependency ngoài phạm vi controller.

### 3.6. So sánh nhanh

| Cơ chế | Bảo vệ điều gì? | Khi phù hợp |
|---|---|---|
| Mutex | Một owner thay đổi scope tại một thời điểm | Release cùng service/resource có chuỗi thao tác dài |
| Queue | Thứ tự thực hiện nhiều yêu cầu | Nhiều pipeline cùng chờ một environment |
| Lease | Quyền sở hữu tạm thời có renew/expiry | Pipeline dài hoặc coordinator phân tán |
| Optimistic concurrency | Không ghi nếu state đã đổi | Cập nhật ngắn dựa trên revision |
| Single writer | Một nguồn có thẩm quyền ghi desired state | GitOps và controller-driven deployment |

Một hệ thống có thể kết hợp các cơ chế: queue chọn thứ tự, lease cấp quyền thực thi, fencing token chặn owner cũ và optimistic concurrency bảo vệ từng lần ghi.

## 4. Thiết kế lock an toàn trong môi trường phân tán

### 4.1. Vì sao distributed lock khó hơn mutex trong một process?

Trong một process đơn, mutex được quản lý bởi runtime và owner không thể tiếp tục chạy ở một máy khác sau khi process kết thúc.

Trong hệ thống phân tán:

- Pipeline có thể bị pause lâu do network hoặc runner suspension.
- Lock manager có thể mất kết nối.
- Một worker có thể không nhận được thông báo lease đã hết hạn.
- Hai coordinator có thể quan sát trạng thái khác nhau trong một khoảng thời gian.
- Request acquire/release có thể timeout dù server đã xử lý.
- Một pipeline cũ có thể tiếp tục chạy sau khi pipeline mới đã nhận lease.

Vì vậy, distributed lock cần định danh owner, thời hạn, thao tác compare-and-set và cơ chế ngăn stale owner ghi tiếp.

### 4.2. Lease TTL và heartbeat

Ví dụ một lease có TTL 60 giây, owner gia hạn mỗi 20 giây. Nếu owner không gia hạn, lease có thể được cấp cho pipeline khác sau khi hết hạn.

Các giá trị chỉ là ví dụ. TTL cần xét:

- Thời gian pause tối đa của runner.
- Độ trễ network.
- Thời gian xử lý request tới lock manager.
- Khả năng gia hạn khi hệ thống quá tải.
- Mức độ nghiêm trọng nếu lock bị thu hồi sớm.
- Thời gian phát hiện owner đã chết.

TTL quá ngắn làm lease hết hạn nhầm khi pipeline vẫn hoạt động. TTL quá dài làm scope bị khóa lâu khi owner thực sự đã chết.

### 4.3. Fencing token

Một lease hết hạn không thể buộc process cũ dừng ngay. Ví dụ:

1. Pipeline A nhận lease generation 41.
2. A bị pause do runner/network.
3. Lease A hết hạn.
4. Pipeline B nhận lease generation 42.
5. A hoạt động trở lại và cố ghi thay đổi.

Nếu hệ thống chỉ kiểm tra owner lúc acquire, A có thể ghi sau B. Fencing token là số generation tăng đơn điệu được cấp mỗi lần quyền sở hữu thay đổi. Tài nguyên được bảo vệ phải từ chối thao tác mang token cũ hơn token đã chấp nhận.

Ví dụ logic:

```text
if incoming_fencing_token < resource.last_accepted_token:
    reject_write("stale lock owner")
else:
    accept_write()
    resource.last_accepted_token = incoming_fencing_token
```

Fencing chỉ có hiệu lực nếu mọi thao tác ghi quan trọng đi qua resource/gateway có kiểm tra token. Một token nằm trong log nhưng không được downstream kiểm tra không ngăn stale writer.

### 4.4. Compare-and-set và ownership check

Khi acquire/renew/release, dùng thao tác có điều kiện:

- Acquire chỉ khi lock chưa tồn tại hoặc lease đã hết hạn theo policy.
- Renew chỉ khi owner ID và generation vẫn khớp.
- Release chỉ khi owner ID và generation vẫn khớp.
- Không xóa lock chỉ dựa trên scope key.
- Không cho pipeline khác release lock của owner hiện tại.

Nếu pipeline A timeout khi acquire, nó cần đọc lại trạng thái trước khi retry để tránh hiểu nhầm request trước chưa thành công.

### 4.5. Lock timeout và fail-closed

Nếu lock manager không thể xác nhận quyền sở hữu, pipeline không nên tiếp tục mutation trong scope được bảo vệ.

Một policy có thể:

- Chờ trong giới hạn.
- Retry với exponential backoff và jitter.
- Hủy hoặc đưa request về queue.
- Escalate khi quá thời gian.
- Fail closed đối với production/destructive change.

Không chuyển sang best effort deploy khi không lấy được lock trừ khi đây là một quy trình emergency riêng đã được phê duyệt.

## 5. Tránh stale lock, deadlock và split-brain

### 5.1. Stale lock

Stale lock xuất hiện khi owner đã chết hoặc không còn khả năng thực hiện nhưng lock vẫn được giữ.

Cách xử lý:

- Dùng lease TTL.
- Có heartbeat và last-renew timestamp.
- Hiển thị owner, pipeline URL, release ID và thời điểm acquire.
- Chỉ reclaim sau khi kiểm tra lease expiry theo quy tắc nhất quán.
- Ghi audit event khi reclaim.
- Dùng fencing token để chặn owner cũ.
- Không xóa lock thủ công nếu chưa biết owner còn hoạt động hay không.

### 5.2. Deadlock khi khóa nhiều scope

Giả sử pipeline A khóa database rồi chờ service. Pipeline B khóa service rồi chờ database. Cả hai giữ một phần lock và chờ nhau.

Các biện pháp:

1. Sắp xếp scope key theo thứ tự chuẩn và luôn acquire cùng thứ tự.
2. Hoặc yêu cầu coordinator cấp tất cả lock như một thao tác nguyên tử.
3. Nếu không lấy được lock tiếp theo, release lock đã có rồi retry toàn bộ.
4. Đặt acquisition timeout.
5. Không giữ lock trong lúc chờ người duyệt hoặc chờ deployment window quá dài.
6. Ghi lock dependency để phát hiện vòng chờ.

Ví dụ thứ tự chuẩn:

```text
1. production/cluster-a
2. production/database/catalog
3. production/service/catalog-api
4. production/traffic/catalog-api
```

Thứ tự phải được định nghĩa nhất quán trong mọi pipeline.

### 5.3. Split-brain

Split-brain xảy ra khi hai actor tin rằng mình đang có quyền sở hữu cùng một scope. Có thể do lock service không nhất quán, lease expiry, network partition hoặc cơ chế failover sai.

Giảm rủi ro bằng:

- Lock store có consistency phù hợp cho compare-and-set.
- Owner identity và generation duy nhất.
- Fencing token được kiểm tra ở resource đích.
- Không cho deploy khi mất kết nối lock manager.
- Theo dõi duplicate owner và lease transition.
- Diễn tập failover, pause runner và network partition.

Không tuyên bố lock an toàn chỉ vì có Redis key với TTL. Cần xác định consistency, failover semantics và downstream enforcement.

## 6. Chọn thời điểm acquire và release lock

### 6.1. Không khóa quá sớm

Nếu acquire lock trước khi build, test hoặc chờ approval, pipeline có thể giữ scope trong thời gian dài dù chưa thay đổi tài nguyên.

Các bước thường có thể chạy song song trước khi acquire:

- Build artifact immutable.
- Unit test.
- Static analysis.
- Security scan.
- Tạo manifest diff.
- Chuẩn bị release plan.
- Thu thập approval cho một scope/digest đã cố định.

Trước khi mutation bắt đầu, pipeline acquire lock và xác minh release vẫn đúng revision, approval còn hiệu lực và evidence chưa stale.

### 6.2. Không release quá sớm

Nếu release lock ngay sau apply, nhưng rollout, traffic shift hoặc migration vẫn đang diễn ra, pipeline khác có thể bắt đầu một thay đổi xung đột.

Lock nên được giữ qua các giai đoạn cần tính tuần tự:

- Apply thay đổi được bảo vệ.
- Chờ rollout hoặc migration đạt điều kiện.
- Kiểm tra health/guardrail.
- Promotion traffic nếu cùng scope.
- Hoàn tất hoặc rollback về trạng thái đã xác định.

Tuy nhiên, không nhất thiết giữ exclusive lock trong toàn bộ cửa sổ quan sát dài nếu candidate đang chạy ổn định và thay đổi khác có thể an toàn. Khi đó có thể dùng release coordinator với trạng thái reservation/active rollout, hoặc khóa riêng thao tác promotion. Phải xác định rõ những thao tác nào được phép chạy song song trong giai đoạn observe.

### 6.3. Lock lifetime theo stage

| Stage | Cần lock? | Lý do |
|---|---|---|
| Build/test | Thường không | Chưa mutate production scope |
| Approval wait | Thường không giữ exclusive lock | Tránh khóa tài nguyên khi chờ người |
| Preflight production | Có thể acquire ngắn | Kiểm tra state không bị thay đổi trước mutation |
| Apply manifest | Có | Tránh concurrent writer |
| Database migration | Có lock database/schema riêng | Tuần tự hóa DDL/backfill có xung đột |
| Rollout health check | Tùy scope/policy | Có thể giữ active rollout reservation |
| Traffic promotion | Có nếu cùng route/scope | Tránh hai release cùng thay routing |
| Long observation | Có thể dùng reservation hoặc coordinator state | Không giữ lock cứng không cần thiết |
| Contract/destructive change | Có, thường là lock chặt | Ngăn consumer/release khác tạo dependency |
| Cleanup | Khóa scope bị cleanup tác động | Tránh xóa tài nguyên release mới |

### 6.4. Release trong finally/cleanup

Pipeline cần có cơ chế release lock khi:

- Thành công.
- Thất bại.
- Bị hủy.
- Hết deadline.
- Runner bị terminate.
- Lease mất hiệu lực.

Dùng cleanup/finally trong workflow để release nếu owner/generation vẫn khớp. Nếu process bị kill và không chạy cleanup, TTL/lease expiry là lớp phục hồi bổ sung.

Không release lock nếu pipeline không còn chứng minh mình là owner. Nếu lease đã được cấp cho owner mới, thao tác release cũ phải bị từ chối.

## 7. Điều phối nhiều pipeline trong CI/CD

### 7.1. Concurrency group

Nhiều CI/CD platform có cơ chế concurrency group hoặc environment lock. Ý tưởng là mọi job cùng một key được tuần tự hóa hoặc chỉ một job được chạy.

Ví dụ khóa theo service/environment:

```text
concurrency_key = "deploy:production:catalog-api"
```

Pipeline cho Catalog API production dùng cùng key sẽ không chạy mutation đồng thời. Pipeline cho Billing API có key khác nên có thể chạy song song nếu không dùng chung scope xung đột.

Tên cấu hình và semantics khác nhau theo CI provider. Cần xác minh:

- Job mới chờ hay hủy job cũ?
- Có FIFO không?
- Có cho phép nhiều pending job?
- Lock có tồn tại qua runner restart không?
- Lock bao phủ toàn job hay chỉ một stage?
- Cancellation có chạy cleanup không?
- Scope key có áp dụng cho mọi repository/team không?

### 7.2. Cancel-in-progress có thể nguy hiểm

Một số hệ thống cho phép job mới hủy job đang chạy trong cùng concurrency group. Điều này hữu ích cho build/test hoặc preview environment, nhưng có thể nguy hiểm nếu job cũ đang:

- Chạy migration.
- Thực hiện traffic shift.
- Drain connection.
- Cập nhật shared secret.
- Thay đổi resource theo nhiều bước.
- Đang phục hồi sau một lần deploy lỗi.

Không hủy một deployment đang mutation chỉ vì có commit mới hơn. Cần cho job cũ dừng an toàn, xác định trạng thái thực tế và chuyển ownership có kiểm soát.

### 7.3. Queue và coalescing

Nếu có nhiều commit liên tiếp cho cùng service, không phải lúc nào cũng cần triển khai mọi commit trung gian.

Có thể coalesce pending request:

- Giữ job đang chạy tới điểm an toàn.
- Bỏ qua pending release đã superseded.
- Chọn release mới nhất đã build/test đầy đủ.
- Giữ lại lịch sử request và lý do bỏ qua.
- Không gộp hai migration hoặc side effect nếu thứ tự nghiệp vụ bắt buộc.

Coalescing không đồng nghĩa xóa commit hay bỏ qua migration cần thiết. Release manifest phải xác định state đích và các migration phụ thuộc.

## 8. GitOps: một nguồn desired state, một writer có thẩm quyền

### 8.1. GitOps reconcile hoạt động như thế nào?

Trong GitOps, repository lưu desired state. Controller theo dõi repository và reconcile cluster để đưa actual state gần desired state.

Một pipeline có thể tạo pull request hoặc commit thay đổi manifest. GitOps controller sau đó apply trạng thái đã merge.

Điều này tạo ra một mô hình điều phối tốt nếu:

- Có một nguồn desired state có thẩm quyền.
- Thay đổi được review và merge theo thứ tự.
- Controller là writer chính cho các resource trong scope.
- Các thao tác thủ công không tạo drift ngoài quy trình.
- Release được theo dõi tới khi controller sync và health đạt.

### 8.2. Git merge tuần tự chưa đủ cho mọi runtime conflict

Hai pull request có thể merge tuần tự nhưng hai rollout vẫn có thể overlap nếu controller reconcile nhanh và release đầu chưa hoàn tất health/promotion.

Ví dụ:

1. Commit A cập nhật image v12.
2. Controller bắt đầu rollout v12.
3. Commit B cập nhật config hoặc image v13.
4. Controller tiếp tục reconcile desired state mới.
5. Rollout v12 có thể bị superseded khi chưa hoàn tất quan sát.

Nếu quy trình yêu cầu v12 phải qua Canary gate trước khi v13 được promotion, cần release coordinator hoặc merge/promotion gate giữ thứ tự qua toàn bộ lifecycle cần thiết.

### 8.3. Tránh hai writer cùng quản lý một resource

Không nên để:

- GitOps controller quản lý Deployment.
- Pipeline khác chạy lệnh apply trực tiếp cùng Deployment.
- Một operator khác sửa cùng field mà không có field ownership rõ ràng.
- Người vận hành sửa trực tiếp production rồi GitOps lập tức revert hoặc ghi đè.

Chọn một writer có thẩm quyền cho mỗi field/resource. Nếu cần emergency manual change, ghi nhận change, cập nhật source of truth và reconcile lại theo quy trình.

### 8.4. Merge queue và promotion queue

Có thể dùng:

- Pull request review để xác nhận change.
- Merge queue để tuần tự hóa cập nhật repository.
- Release queue để tuần tự hóa promotion.
- GitOps controller để apply desired state.
- Health gate để quyết định có được merge/promote revision kế tiếp không.

Merge queue kiểm soát thứ tự thay đổi Git; release queue kiểm soát thứ tự tác động runtime. Hai queue giải quyết hai vấn đề liên quan nhưng khác nhau.

## 9. Kubernetes Lease và optimistic concurrency

### 9.1. Lease API

Kubernetes cung cấp resource Lease trong API group coordination.k8s.io, thường được dùng cho leader election và coordination.

Các field quan trọng gồm:

- holderIdentity: identity của holder.
- leaseDurationSeconds: thời lượng lease.
- acquireTime: thời điểm acquire.
- renewTime: lần renew gần nhất.
- leaseTransitions: số lần chuyển holder.

Ví dụ object minh họa:

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: deploy-catalog-api-production
  namespace: deployment-coordination
spec:
  holderIdentity: pipeline-8421
  leaseDurationSeconds: 60
  acquireTime: "2026-11-30T10:00:00Z"
  renewTime: "2026-11-30T10:00:20Z"
  leaseTransitions: 7
```

Đây là ví dụ minh họa trạng thái Lease. Một coordinator cần quản lý cập nhật bằng API, resourceVersion và quy tắc ownership; không nên copy timestamp/generation tĩnh này vào manifest và xem như lock hoạt động.

Lease API không tự cung cấp fencing token cho mọi resource được bảo vệ. Nếu cần ngăn stale owner ghi, coordinator phải cấp generation tăng đơn điệu và resource/gateway đích phải kiểm tra token đó.

### 9.2. ResourceVersion và compare-and-set

Kubernetes API sử dụng resourceVersion để hỗ trợ optimistic concurrency. Khi cập nhật object, client dựa trên revision đã đọc; nếu object bị thay đổi bởi writer khác, update có thể bị conflict và cần đọc lại.

Điều này giúp tránh lost update ở cấp object. Nó không tự tuần tự hóa toàn bộ quy trình gồm nhiều object, database migration, traffic shift và health gate.

### 9.3. RBAC và namespace

Nếu dùng Lease để điều phối:

- Chỉ coordinator/service account được tạo, đọc và cập nhật Lease liên quan.
- Không cấp quyền ghi Lease cho mọi workload.
- Chuẩn hóa tên scope và namespace.
- Không cho pipeline tự thay holderIdentity để chiếm quyền.
- Audit acquire, renew, takeover và release.
- Có policy cleanup Lease cũ nhưng không xóa Lease đang còn hiệu lực.

### 9.4. Khi nào nên dùng external coordinator?

Nếu release cần khóa nhiều cluster, database, cloud resource hoặc nhiều GitOps controller, một Kubernetes Lease trong một cluster có thể không đủ làm nguồn điều phối toàn cục.

Có thể dùng release orchestration service hoặc lock store có consistency và durability phù hợp. Dù chọn công cụ nào, cần giữ cùng nguyên tắc: scope chuẩn, owner, lease, generation/fencing, audit và downstream enforcement.

## 10. Điều phối database migration và shared dependency

### 10.1. Vì sao migration cần lock riêng?

Một service lock không bảo vệ database nếu nhiều service cùng chạy migration trên một schema.

Database migration có thể:

- Tạo hoặc drop index.
- Thêm/drop column.
- Thay đổi constraint.
- Backfill dữ liệu lớn.
- Chuyển dữ liệu giữa bảng.
- Thay stored procedure hoặc view.
- Thay đổi transaction/locking behavior.

Các thao tác này có thể xung đột hoặc tạo tải đáng kể dù pipeline triển khai service khác nhau.

### 10.2. Migration lock

Migration framework thường có migration history table hoặc cơ chế lock riêng. Một số database hỗ trợ advisory lock. Cần xác minh semantics của tool/engine:

- Lock có theo database/schema hay theo migration set?
- Lock có tự hết khi connection/process chết?
- Có thể có hai migration runner cùng lúc không?
- Migration có transaction hay không?
- DDL nào không thể chạy trong transaction?
- Lock timeout và retry behavior là gì?

Không dùng lock pipeline thay cho migration lock nếu có thể có người chạy migration từ một đường khác.

### 10.3. Phối hợp app release với migration

Một release có thể gồm:

1. Acquire service scope.
2. Acquire database/schema scope.
3. Apply expand migration.
4. Deploy app tương thích.
5. Backfill theo job riêng có checkpoint.
6. Kiểm tra data correctness.
7. Mở traffic/promotion.
8. Giữ schema cũ trong rollback window.
9. Contract sau khi đủ điều kiện và approval riêng.

Không nhất thiết giữ database lock độc quyền suốt toàn bộ rollback window. Sau khi DDL hoàn tất, database có thể được dùng bình thường nếu schema tương thích. Cần phân biệt lock cho DDL/migration với release reservation cho các bước promotion.

### 10.4. Shared dependency khác

Áp dụng cùng cách nghĩ với:

- Message broker topic/schema.
- Shared cache namespace.
- API gateway route.
- TLS certificate/secret.
- Service mesh policy.
- Cluster-wide CRD/operator.
- DNS record.
- Feature flag namespace.

Scope phải bao phủ dependency được thay đổi và consumer có thể bị ảnh hưởng.

## 11. Điều phối nhiều scope và dependency graph

### 11.1. Một release có thể cần nhiều lock

Ví dụ release Checkout API có thể cần:

- production/cluster-a/namespace-checkout
- production/database/checkout-schema
- production/gateway/checkout-route
- production/secrets/payment-credentials

Nếu các lock được lấy rời rạc, pipeline có thể giữ một phần và chờ phần còn lại. Dùng thứ tự chuẩn hoặc coordinator có khả năng acquire một tập scope.

### 11.2. Dependency graph

Biểu diễn quan hệ phụ thuộc:

```mermaid
flowchart TD
    A[Expand database schema] --> B[Deploy compatible app]
    B --> C[Backfill and reconcile]
    C --> D[Promote traffic]
    D --> E[Observe rollback window]
    E --> F[Contract old schema]
```

Các bước có thể chạy song song nếu độc lập. Các bước có dependency cần được sắp thứ tự. Lock không thay thế dependency graph; nó chỉ ngăn một số hoạt động đồng thời.

### 11.3. Deterministic lock ordering

Nếu nhiều release cần database và service lock, tất cả phải lấy theo cùng một thứ tự. Ví dụ:

1. Organization/environment scope.
2. Cluster/region scope.
3. Shared dependency scope.
4. Service scope.
5. Traffic route scope.

Định nghĩa một canonical ordering trong coordinator. Không để mỗi pipeline tự sắp thứ tự theo cách khác.

### 11.4. Ưu tiên và fairness

Nếu một release dài liên tục giữ scope, các release khác có thể chờ vô hạn. Cần policy:

- FIFO hoặc weighted fairness.
- Priority cho emergency fix.
- Giới hạn thời gian chờ.
- Giới hạn thời gian giữ lease.
- Thông báo queue age.
- Cơ chế hủy pending release đã superseded.
- Tránh emergency priority làm starvation mọi release thường xuyên.

Emergency priority không được bỏ qua compatibility hoặc safety check. Nó chỉ thay đổi thứ tự chờ và yêu cầu approval theo quy trình khẩn cấp.

## 12. Pipeline điều phối mẫu

### 12.1. Luồng tổng quát

1. Build artifact immutable và chạy test.
2. Tạo release manifest gồm digest, config revision và scope set.
3. Phân loại risk và hoàn tất approval cần thiết.
4. Xác định tất cả scope xung đột.
5. Acquire lock/lease theo canonical order.
6. Xác minh owner/generation và desired state chưa bị thay đổi.
7. Thực hiện mutation.
8. Theo dõi rollout, migration và health gate.
9. Ghi deployment result và trạng thái thực tế.
10. Release lock/reservation đúng ownership.
11. Nếu thất bại, thực hiện rollback/forward recovery theo plan trước khi cho release tiếp theo vào scope.

### 12.2. Pseudocode acquire/renew/release

```text
release = load_immutable_release_manifest()
scopes = canonical_sort(release.mutation_scopes)

assert automated_checks_pass(release)
assert approvals_valid_for(release)

leases = []

try:
    for scope in scopes:
        lease = acquire_lease(
            scope = scope,
            owner = release.pipeline_id,
            ttl = 60
        )
        leases.append(lease)

    assert all_leases_owned_by_current_pipeline(leases)
    assert desired_state_revision_matches(release)

    start_lease_renewal(leases)

    apply_release_changes(release)
    wait_for_rollout_and_health_gates(release)

    record_release_success(release)
finally:
    stop_lease_renewal()
    for lease in reverse(leases):
        release_if_still_owned(lease)
```

Đây là pseudocode mô tả policy. Implementation cần xử lý lỗi khi acquire scope thứ hai thất bại: release các lease đã lấy rồi retry toàn bộ theo backoff. Không tiếp tục mutation khi chỉ có một phần scope được bảo vệ.

### 12.3. Xử lý mất lease giữa chừng

Nếu heartbeat thất bại hoặc coordinator xác nhận lease đã mất:

- Ngừng bắt đầu mutation mới.
- Không tiếp tục traffic promotion.
- Kiểm tra fencing generation.
- Chuyển pipeline sang trạng thái ownership-lost.
- Ghi trạng thái mutation đã hoàn tất/chưa hoàn tất.
- Chỉ resume khi acquire quyền mới và kiểm tra actual state.
- Không giả định job có thể tiếp tục từ dòng lệnh kế tiếp.

Với một DDL đã commit hoặc side effect không thể hủy, cần ghi lại trạng thái và dùng recovery plan. Không cố rollback tự động khi chưa biết tác động đã xảy ra.

## 13. Rollback, cancellation và release mới hơn

### 13.1. Rollback cũng cần được điều phối

Rollback thay đổi cùng scope như deploy. Nếu pipeline cũ rollback trong lúc pipeline mới đang triển khai, trạng thái có thể bị ghi đè qua lại.

Quy trình:

1. Dừng promotion của release đang lỗi.
2. Xác định release nào hiện là owner và actual state.
3. Acquire hoặc giữ lock scope theo policy.
4. Kiểm tra release mới hơn có được áp dụng hay chưa.
5. Rollback về revision được chọn hoặc thực hiện forward fix.
6. Xác minh health và data compatibility.
7. Ghi rollback event và release lineage.
8. Chỉ release lock khi scope ở trạng thái được xác nhận.

Không để job rollback dùng manifest cũ ghi đè một release mới hơn đã được phê duyệt.

### 13.2. Cancellation không đồng nghĩa mutation chưa xảy ra

Pipeline bị cancel có thể đã:

- Apply một phần manifest.
- Tạo migration.
- Thay traffic weight.
- Rotate một phần credential.
- Drain một số Pod.
- Cập nhật feature flag.

Khi cancel, cần kiểm tra trạng thái thực tế trước khi nhường scope. Đừng chỉ đánh dấu job cancelled rồi xóa lock ngay.

### 13.3. Superseded release

Nếu release R2 thay thế R1 trong queue:

- Nếu R1 chưa mutation, có thể hủy và đánh dấu superseded.
- Nếu R1 đang mutation, cho tới điểm an toàn rồi dừng hoặc hoàn tất recovery.
- Nếu R1 đã promote một phần, R2 phải dựa trên actual state và dependency của R1.
- Không xóa evidence/audit của R1.
- Ghi quan hệ supersedes để truy vết.

### 13.4. Rollback có thể cần priority cao

Một incident có thể yêu cầu rollback trước release đang chờ. Queue có thể cho phép priority emergency, nhưng phải kiểm tra:

- Lock owner hiện tại.
- Có đang ở giữa thao tác không thể ngắt không.
- Rollback target có tương thích với state hiện tại không.
- Có cần dừng writer hoặc drain traffic trước không.
- Người có thẩm quyền đã phê duyệt emergency action chưa.

Không chiếm lock bằng cách xóa owner record đang còn hiệu lực.

## 14. Observability và audit cho deployment coordination

Theo dõi trạng thái lock và queue như một phần của hệ thống triển khai:

| Metric/event | Ý nghĩa |
|---|---|
| Active locks by scope | Scope nào đang bị khóa |
| Lock wait duration | Pipeline phải chờ bao lâu |
| Lease renew success/failure | Owner có duy trì lease được không |
| Lease expiry/takeover count | Số lần lease hết hạn hoặc đổi owner |
| Duplicate owner attempt | Nhiều actor cùng yêu cầu một scope |
| Fencing rejection count | Ghi bị từ chối do token cũ |
| Queue depth/age | Số request và tuổi request đang chờ |
| Lock hold duration | Thời gian giữ lock |
| Lock acquisition timeout | Pipeline không lấy được lock |
| Ownership lost | Pipeline mất quyền trong lúc chạy |
| Deployment overlap prevented | Số lần coordinator chặn xung đột |
| Reconcile lag | Desired state chưa converge |
| Rollout superseded count | Release bị thay thế khi đang chờ/chạy |
| Manual override count | Số thao tác ngoài luồng chuẩn |

### 14.1. Audit record

Mỗi lock event nên lưu:

- Scope key.
- Owner identity và pipeline/run ID.
- Release ID và artifact digest.
- Acquire/renew/release/expire/reclaim event.
- Lease generation/fencing token.
- Timestamp.
- Kết quả và lý do.
- Resource revision trước/sau.
- Approval/change/incident ID nếu có.

Không lưu secret hoặc token xác thực. Owner identity nên là service identity hoặc pipeline identity có thể truy vết.

### 14.2. Alert

Cảnh báo khi:

- Lock bị giữ quá thời gian policy.
- Lease renew failure liên tiếp.
- Có duplicate owner.
- Pipeline mất lease trong khi đang mutation.
- Queue age vượt SLA.
- Stale lock reclaim xảy ra thường xuyên.
- GitOps drift kéo dài.
- Có thao tác production ngoài coordinator.
- Rollback hoặc migration bị block bởi lock không rõ owner.

### 14.3. Dashboard theo scope

Một dashboard tốt cần trả lời:

- Scope đang bị khóa là gì?
- Ai đang giữ?
- Release nào đang chạy?
- Đã ở stage nào?
- Lease còn hiệu lực bao lâu?
- Các release nào đang chờ?
- Có emergency request không?
- Actual state có khớp desired state không?
- Có thể hủy an toàn hay cần recovery?

## 15. Ví dụ thực hành: hai pipeline cùng cập nhật Catalog API

### 15.1. Bối cảnh

Production có:

- Catalog API Deployment trong namespace catalog.
- ConfigMap dùng chung cho 5 Pod.
- Database catalog được dùng bởi API và worker.
- Gateway route cho stable/candidate.
- GitOps controller reconcile Deployment và ConfigMap.

Hai pipeline bắt đầu gần như cùng lúc:

- **Pipeline A:** phát hành image v12 và thay đổi ConfigMap timeout.
- **Pipeline B:** cập nhật ConfigMap log level và tăng Canary traffic lên 25%.
- Một migration job khác đang tạo index trong database.

### 15.2. Xác định conflict

| Tài nguyên | Pipeline A | Pipeline B | Migration |
|---|---|---|---|
| Catalog API Deployment | Ghi image | Có thể ảnh hưởng qua promotion | — |
| ConfigMap | Ghi timeout | Ghi log level | — |
| Gateway route | — | Ghi traffic weight | — |
| Catalog database | Dùng runtime | Dùng runtime | DDL/index |
| Git desired state | Sửa manifest | Sửa manifest | Có thể không liên quan |

Nếu A và B cùng ghi ConfigMap, một patch có thể ghi đè field hoặc revision của bên kia tùy cách update. Nếu B mở traffic trước khi A rollout xong, candidate/stable có thể chạy với config chưa đồng nhất.

### 15.3. Thiết kế điều phối

- Service scope production/catalog-api tuần tự hóa image/config rollout.
- Config scope production/config/catalog-api bảo vệ revision dùng chung.
- Traffic scope production/gateway/catalog-api bảo vệ promotion.
- Database scope production/database/catalog chỉ khóa DDL/migration có xung đột.
- GitOps là writer duy nhất cho Deployment/ConfigMap; pipeline tạo PR/commit thay vì apply trực tiếp.
- Release coordinator giữ active rollout reservation cho tới khi health/promotion gate kết thúc.
- Migration runner dùng database migration lock riêng.

### 15.4. Thứ tự xử lý

1. Cả hai pipeline build/test song song.
2. Pipeline A vào queue service/config scope trước.
3. A merge desired state qua merge queue; GitOps reconcile image v12 và config revision mới.
4. A chờ rollout Ready và health gate.
5. Nếu A cần Canary, A giữ traffic reservation khi mở các bước promotion.
6. Pipeline B chờ tới khi scope được giải phóng hoặc coordinator cho phép stage độc lập.
7. Migration runner acquire database scope và kiểm tra app compatibility trước khi chạy DDL.
8. Sau khi migration hoàn tất, release phụ thuộc có thể tiếp tục.
9. Mọi bước ghi nhận release/config/database revision để đối chiếu.

Nếu B chỉ đổi log level và policy cho phép update dynamic độc lập, có thể tách log-level scope khỏi rollout scope. Tuy nhiên, nếu ConfigMap được đọc như một snapshot chung hoặc Pod template checksum thay đổi, nó vẫn có thể kích hoạt rollout và phải được điều phối như thay đổi service.

### 15.5. Khi A mất runner giữa chừng

- Lease A hết hạn sau khi không renew.
- Coordinator kiểm tra generation và cấp lease mới cho pipeline recovery.
- Pipeline B không được tiếp tục chỉ vì lock đã hết hạn; cần kiểm tra actual Deployment, ConfigMap, Git revision và rollout state.
- Nếu A đã apply image nhưng chưa xong health gate, recovery quyết định tiếp tục health check, rollback hoặc supersede.
- Fencing token/generation mới ngăn A cũ ghi tiếp nếu nó hoạt động trở lại và mọi write path đều kiểm tra token.

## 16. Những lỗi thường gặp

1. **Một global lock cho mọi production service.** Giảm concurrency không cần thiết; chọn scope theo conflict map.
2. **Khóa theo service nhưng quên database dùng chung.** Hai service vẫn có thể chạy migration xung đột; tạo database/schema scope riêng.
3. **Chỉ dùng CI concurrency group nhưng có đường deploy ngoài CI.** Thao tác thủ công hoặc GitOps vẫn ghi song song; thống nhất writer và kiểm soát mọi entry point.
4. **Lease TTL hết nhưng owner cũ vẫn chạy.** Có thể stale write; dùng fencing token và kiểm tra ở resource đích.
5. **Release lock theo scope key mà không kiểm tra owner.** Có thể xóa lock của pipeline khác; compare owner ID và generation.
6. **Acquire nhiều lock theo thứ tự tùy ý.** Tạo deadlock; dùng canonical ordering hoặc atomic acquire.
7. **Giữ lock trong lúc chờ approval.** Pipeline chờ người làm tắc scope; hoàn tất approval trước khi acquire exclusive lock.
8. **Release lock ngay sau apply.** Rollout/traffic shift vẫn đang diễn ra; giữ reservation qua stage có xung đột.
9. **Cancel-in-progress cho job đang migration.** Có thể dừng giữa side effect; dùng graceful cancellation và recovery state.
10. **Hai writer cùng sửa resource GitOps quản lý.** Controller và pipeline ghi đè nhau; dùng single-writer.
11. **Cho rằng Git merge queue đảm bảo runtime rollout tuần tự.** Commit có thể merge trong lúc rollout cũ chưa xong; cần release/promotion coordinator.
12. **Xóa stale lock thủ công khi chưa xác minh.** Owner có thể còn hoạt động; kiểm tra lease/generation và audit trước reclaim.
13. **Không có queue fairness.** Release thường có thể chờ vô hạn; định nghĩa FIFO/priority và queue SLA.
14. **Emergency bypass không ghi audit.** Không thể truy vết thay đổi; gắn incident, scope và người có quyền.
15. **Rollback không acquire lock.** Rollback và deploy mới có thể ghi đè nhau; điều phối rollback như một mutation.
16. **Pipeline timeout nhưng không biết mutation đã xảy ra chưa.** Retry có thể lặp side effect; dùng idempotency và actual-state reconciliation.
17. **Không quan sát lock owner/age.** Pipeline treo khó điều tra; hiển thị owner, release, stage và lease expiry.
18. **Coi lock là thay thế compatibility.** Tuần tự hóa không làm schema/protocol tương thích; vẫn cần expand-contract và version skew policy.

## 17. Checklist thiết kế deployment coordination

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Conflict map | Đã liệt kê resource và shared dependency? | Scope inventory |
| Scope granularity | Lock có đủ hẹp nhưng bao phủ xung đột? | Scope design |
| Canonical key | Mọi pipeline tạo cùng key cho cùng resource? | Key specification |
| Coordination mode | Mutex, queue, lease hay optimistic concurrency? | Architecture decision |
| Owner identity | Có release/pipeline/run ID duy nhất? | Lock metadata |
| TTL/heartbeat | Lease có TTL và renew policy? | Coordinator config |
| Fencing | Stale owner có bị downstream từ chối? | Fencing test |
| CAS | Acquire/renew/release có kiểm tra owner/generation? | Concurrency test |
| Timeout | Có acquisition timeout và fail-closed? | Pipeline policy |
| Multi-lock | Có canonical ordering hoặc atomic acquire? | Lock-order spec |
| GitOps writer | Có một writer có thẩm quyền cho resource? | GitOps ownership map |
| Database lock | Migration có lock riêng? | Migration tool config |
| Queue policy | Có fairness, priority và supersede? | Queue policy |
| Cancellation | Có xử lý mutation đã xảy ra? | Recovery runbook |
| Rollback | Rollback cũng được điều phối? | Rollback test |
| Observability | Có lock age, owner, queue và renew metrics? | Dashboard/alerts |
| Audit | Acquire/release/reclaim có event record? | Audit log |
| Emergency | Bypass có scope, authority và incident ID? | Break-glass policy |
| Rehearsal | Đã thử hai pipeline cùng scope và runner mất kết nối? | Concurrency test report |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao hai pipeline triển khai hai service khác nhau vẫn có thể xung đột?

*Gợi ý trả lời:* Chúng có thể cùng thay đổi database, gateway, ConfigMap, Secret, queue, cluster policy hoặc shared dependency.

**Câu 2.** Khi nào nên dùng service lock và khi nào cần database lock riêng?

*Gợi ý trả lời:* Service lock điều phối thay đổi service. Database lock cần thiết khi nhiều service hoặc migration runner cùng thay đổi schema/database dùng chung.

**Câu 3.** Lease TTL có tự ngăn pipeline cũ tiếp tục ghi sau khi hết hạn không?

*Gợi ý trả lời:* Không. Owner cũ có thể hoạt động trở lại. Cần fencing token/generation được resource đích kiểm tra hoặc một cơ chế tương đương.

**Câu 4.** Vì sao cần canonical ordering khi acquire nhiều lock?

*Gợi ý trả lời:* Để các pipeline không giữ lock theo thứ tự ngược nhau và chờ nhau vô hạn, gây deadlock.

**Câu 5.** GitOps merge queue và release queue khác nhau thế nào?

*Gợi ý trả lời:* Merge queue tuần tự hóa thay đổi trong repository. Release queue tuần tự hóa tác động runtime qua rollout, health gate và promotion.

**Câu 6.** Có nên giữ exclusive lock trong toàn bộ rollback window?

*Gợi ý trả lời:* Thường không cần nếu các thay đổi khác có thể chạy an toàn. Có thể giữ reservation hoặc điều phối riêng stage promotion; phải định nghĩa rõ thao tác nào vẫn xung đột.

**Câu 7.** Pipeline bị cancel sau khi apply một phần thì có thể release lock ngay không?

*Gợi ý trả lời:* Không mặc định. Cần xác định actual state, side effect và recovery; chỉ nhường scope khi trạng thái đã được ghi nhận và an toàn.

**Câu 8.** Vì sao rollback cũng phải qua coordination?

*Gợi ý trả lời:* Rollback là một mutation trên cùng scope và có thể ghi đè release mới hơn. Cần xác minh owner, actual state và rollback target trước khi thực hiện.

## Kết luận

Điều phối deployment bắt đầu bằng việc xác định chính xác những tài nguyên có thể xung đột. Chọn lock scope theo service, cluster, database, traffic route hoặc shared dependency; dùng mutex/queue/lease khi cần tuần tự hóa, optimistic concurrency cho cập nhật ngắn và single-writer cho desired state GitOps.

Một distributed lock cần owner identity, TTL, heartbeat, compare-and-set và fencing để ngăn stale owner. Với nhiều scope, dùng canonical ordering hoặc atomic acquisition để tránh deadlock. GitOps merge queue không tự bảo đảm rollout runtime tuần tự; migration database cần lock riêng; rollback và cancellation cũng phải kiểm tra actual state trước khi nhường quyền.

Giữ lock qua các thao tác thực sự xung đột, giải phóng khi owner/generation còn hợp lệ và quan sát lock age, queue, renew, takeover cùng audit trail. Khi lock service không thể xác nhận quyền sở hữu, dừng mutation production theo policy. Điều phối tốt giúp nhiều team triển khai song song ở những phạm vi độc lập trong khi các thay đổi dùng chung tài nguyên vẫn diễn ra theo thứ tự có thể kiểm soát.

