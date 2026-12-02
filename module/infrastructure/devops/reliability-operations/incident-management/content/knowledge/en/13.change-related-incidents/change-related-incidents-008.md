# Tránh chồng nhiều bản sửa khi chưa đánh giá kết quả bản trước

Trong một incident checkout, đội trực phát hiện tỷ lệ timeout tăng sau khi thay đổi retry policy. Một kỹ sư giảm retry từ 5 xuống 2. Hai phút sau, SLI vẫn chưa cải thiện. Một nhóm khác đồng thời tăng timeout, nhóm gateway đổi route, nhóm database tăng connection pool, còn release owner bắt đầu deploy hotfix. Năm phút sau, checkout success tăng trở lại.

Dịch vụ có thể đã hồi phục, nhưng **đội không biết thay đổi nào đã giúp, thay đổi nào không cần thiết, hay một thay đổi đang che lấp tác động xấu của thay đổi khác**. Nếu lỗi quay lại, nhóm khó biết nên giữ, đảo hay sửa tiếp phần nào. Tệ hơn, các thay đổi có thể tương tác: retry tăng tải, pool lớn làm database cạn tài nguyên, timeout dài giữ request và connection lâu hơn, route shift đưa tải tới một vùng chưa warm-up.

Đây là vấn đề **chồng nhiều bản sửa (stacking changes)**: tiếp tục đưa thêm thay đổi vào cùng hệ thống trước khi quan sát và đánh giá kết quả của thay đổi trước. Trong incident, tốc độ quan trọng, nhưng các thao tác liên tiếp không có checkpoint có thể tạo thêm rủi ro, làm mất khả năng quy kết tác động và khiến rollback trở nên khó hơn.

Bài **“Tránh chồng nhiều bản sửa khi chưa đánh giá kết quả bản trước”** thuộc chương **Ứng phó thay đổi**, module **DEVOPS_INCIDENT_MANAGEMENT**. Bài giúp đội ứng phó tổ chức thay đổi theo thứ tự có thể kiểm chứng: phát hiện và phân cấp tác động, điều phối Incident Command, chọn mitigation, theo dõi kết quả, quyết định bước tiếp theo, xác nhận phục hồi, truyền thông và học hỏi qua postmortem/runbook/diễn tập.

> **Nguyên tắc thực hành:** Khi có thể, thực hiện một thay đổi có mục tiêu rõ, quan sát kết quả trong khoảng phù hợp, rồi mới chọn thay đổi tiếp theo. Khi phải hành động song song để ngăn thiệt hại nghiêm trọng, hãy ghi rõ lý do, owner, phạm vi, phụ thuộc và tín hiệu riêng của từng hành động.

Tình huống, mốc thời gian, con số, truy vấn và mẫu dưới đây là ví dụ học tập, không phải chính sách hoặc lệnh production của một tổ chức cụ thể. Mọi thay đổi thực tế cần tuân theo thẩm quyền, runbook, quy tắc dữ liệu và bảo mật của hệ thống.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Nhận diện **change stacking**, thay đổi chồng lấn và các thao tác có khả năng tương tác trong cùng incident.
2. Giải thích vì sao nhiều thay đổi chưa được đánh giá làm giảm khả năng xác định tác động, tăng blast radius và gây khó khăn khi rollback.
3. Xây dựng **baseline**, giả thuyết, expected signal, stop condition và observation window trước mỗi thay đổi.
4. Phân biệt các loại thay đổi: mitigation, config adjustment, traffic shift, feature flag, deploy/rollback, data repair, failover và thay đổi bảo mật.
5. Lập change ledger liên kết incident ID, change ID, owner, approval, phạm vi, thời gian và kết quả.
6. Quyết định khi nào nên tuần tự hóa thay đổi và khi nào có thể chạy song song vì chi phí chờ hoặc nguy cơ đang lan.
7. Đánh giá độ trễ telemetry, cache, retry, queue, session và hiệu ứng tích lũy trước khi kết luận một thay đổi không hiệu quả.
8. Phát hiện thay đổi một phần, controller ghi đè, config drift và trạng thái runtime không đồng nhất.
9. Dùng Incident Command để điều phối thay đổi, giao tiếp trạng thái và xác nhận phục hồi theo bằng chứng.
10. Chuyển bài học thành guardrail, runbook, change freeze có phạm vi, diễn tập và cải tiến quy trình.

## 2. Change stacking là gì?

**Change stacking** xảy ra khi nhiều thay đổi được thực hiện trong một khoảng thời gian mà kết quả của từng thay đổi trước chưa được quan sát hoặc đánh giá đủ. Các thay đổi có thể thuộc cùng một đội hoặc nhiều đội khác nhau, cùng một service hoặc các thành phần phụ thuộc.

Ví dụ:
- Giảm retry count nhưng chưa xem attempts/transaction và provider load.
- Tăng timeout ngay sau đó vì request vẫn thất bại.
- Tăng connection pool để bù latency.
- Chuyển traffic sang region khác.
- Deploy hotfix trước khi biết route shift có hiệu quả không.
- Xóa cache để “làm mới trạng thái”.
- Chạy data repair để xử lý những record phát sinh trong lúc các thay đổi kia chưa ổn định.

Mỗi hành động có thể hợp lý khi đứng riêng, nhưng **tổ hợp của chúng có thể tạo hành vi chưa được thử**.

### 2.1. Không phải mọi thay đổi gần nhau đều là stacking

Hai thay đổi có thể độc lập, được thiết kế và kiểm thử để chạy song song. Ví dụ, nhóm communications cập nhật thông báo khách hàng trong khi nhóm kỹ thuật thực hiện một config revert; việc cập nhật thông tin không làm thay đổi runtime. Hoặc một hệ thống tự dừng rollout theo guardrail đã được phê duyệt, đồng thời on-call thu thập trace chỉ đọc.

Cần phân biệt:

| Trường hợp | Có phải change stacking rủi ro? | Lý do |
|---|---|---|
| Hai thao tác ghi cùng config key, không có phối hợp | **Có** | Tranh chấp trạng thái, thao tác sau ghi đè thao tác trước |
| Revert retry rồi tăng timeout ngay trước khi đo | **Có** | Không biết thay đổi đầu đã có tác dụng chưa; hai tham số tương tác |
| Pause promotion trong khi đọc dashboard | Thường không | Pause là mitigation có mục tiêu; đọc dashboard không đổi runtime |
| Scale stable pool theo kế hoạch trong lúc chuẩn bị route shift | Có thể được kiểm soát | Hai thay đổi có phụ thuộc, cần owner và checkpoint |
| Tắt flag và chạy data repair đồng thời | Rủi ro cao | Flag thay đổi luồng ghi trong khi data repair sửa trạng thái |
| Hai nhóm thay đổi độc lập ở hai dịch vụ không chia sẻ phụ thuộc | Có thể không | Cần xác nhận thực sự không có dependency chung |
| Failover vùng đồng thời đổi DNS và writer | Rủi ro cao | Routing và quyền ghi phải phối hợp, dễ split-brain |
| Thông báo khách hàng trong lúc kỹ thuật xử lý | Không phải runtime stacking | Nhưng thông tin phải bám trạng thái đã xác minh |

### 2.2. Thay đổi không chỉ là deploy code

Trong incident, “change” bao gồm mọi hành động làm thay đổi trạng thái hoặc hành vi hệ thống:
- Config, environment variable, feature flag, retry, timeout, rate limit.
- Traffic routing, DNS, load balancer, service mesh, failover.
- Scale replica, connection pool, quota, resource limits.
- Application image, hotfix, rollback, dependency version.
- Database schema, data migration, direct data repair.
- Queue consumer, replay, DLQ, scheduler, background job.
- IAM, secret, certificate, WAF, network policy.
- Cache purge, index rebuild, session invalidation.
- Tắt/bật alert, sampling, telemetry hoặc autoscaling.

Một hành động “chỉ thay config” vẫn có thể thay đổi hàng triệu request và tạo tác dụng phụ dữ liệu.

### 2.3. Khác biệt giữa thay đổi, quan sát và quyết định

- **Thay đổi:** làm runtime/desired state/hành vi khác đi.
- **Quan sát:** đọc telemetry, logs, traces, audit hoặc trạng thái; nếu chỉ đọc và không tạo tải đáng kể thì không phải change stacking.
- **Quyết định:** chọn hành động tiếp theo dựa trên bằng chứng.
- **Xác minh:** đo hiệu lực và kết quả theo scope.

Cần tách các bước này trong incident log để biết nhóm đang **thực sự thay đổi** hay chỉ đang thu thập thông tin.

## 3. Vì sao chồng thay đổi làm incident khó xử lý hơn?

### 3.1. Mất khả năng quy kết tác động

Nếu thay retry, timeout và route cùng lúc rồi SLI cải thiện, nhóm không biết:
- Retry giảm có phải nguyên nhân chính?
- Route shift có đưa request khỏi vùng provider lỗi?
- Timeout dài hơn chỉ che lỗi chậm?
- Một thay đổi có hiệu quả nhưng thay đổi khác gây hại ở cohort khác?
- Tác động cải thiện do provider bên ngoài tự phục hồi?

Không có câu trả lời làm giảm chất lượng postmortem và khiến lần sau phải thử lại từ đầu.

### 3.2. Các thay đổi có thể tương tác phi tuyến

Ví dụ:
- Tăng timeout làm request giữ connection lâu hơn.
- Tăng retry làm số request tới provider cao hơn.
- Tăng pool làm nhiều query đồng thời hơn và database quá tải.
- Shift traffic sang stable làm số connection tăng vượt headroom.
- Purge cache gây cache miss đồng loạt, tạo tải lên DB.
- Tắt flag giữa transaction khiến bước cuối chạy logic khác bước đầu.

Tác động tổng hợp không nhất thiết bằng tổng tác động riêng. Một thay đổi có thể làm thay đổi điều kiện mà thay đổi tiếp theo dựa vào.

### 3.3. Tạo trạng thái trung gian không được thiết kế

Một thao tác có thể chỉ apply một phần. Nếu nhóm tiếp tục thao tác khác, trạng thái trung gian trở thành nền cho thay đổi sau:
- 12/20 Pod nhận config mới, 8 Pod còn env override.
- 60% traffic đã chuyển, 40% còn sticky sessions.
- Backfill hoàn thành một số partition, job khác bắt đầu đọc dữ liệu trộn.
- GitOps reconcile một phần resource, kỹ sư sửa tay resource khác.
- Consumer đã dừng nhưng producer vẫn tiếp tục enqueue.

**Không biết trạng thái thực của thay đổi trước là lý do để dừng mở rộng thay đổi tiếp theo**, trừ khi hành động song song là biện pháp bảo vệ khẩn cấp đã được đánh giá.

### 3.4. Rollback sau nhiều thay đổi trở nên mơ hồ

Nếu đã đổi năm tham số, câu hỏi “quay lại bản cũ” không còn đơn giản:
- Revision nào là trạng thái cuối cùng tốt?
- Có thay đổi nào cần giữ vì đã khắc phục một vấn đề độc lập?
- Có dữ liệu được ghi trong khoảng thay đổi không?
- Các thay đổi có phụ thuộc thứ tự đảo ngược?
- Rollback một phần có phá điều kiện của phần còn lại?

Một change ledger tốt giúp tránh phải tái dựng từ chat rời rạc.

### 3.5. Tăng tải điều phối và lỗi thao tác con người

Nhiều nhóm có thể cùng chỉnh một resource. Người A revert, người B deploy hotfix, controller C tự reconcile, người D scale. Khi kết quả xấu đi, không rõ ai đang sở hữu trạng thái. Số lượng lệnh và context switching tăng, dễ nhầm region, revision hoặc giá trị.

## 4. Một thay đổi tại một thời điểm: nguyên tắc và giới hạn

**“Một thay đổi tại một thời điểm” là nguyên tắc giúp đo tác động**, không phải luật cứng buộc cả đội phải chờ tuần tự trong mọi tình huống.

### 4.1. Khi nên tuần tự hóa

Nên ưu tiên một hành động rồi quan sát khi:
- Các thay đổi cùng tác động một service, config key, dependency hoặc user journey.
- Chưa biết nguyên nhân và cần phép thử phân biệt giả thuyết.
- Hành động có side effect hoặc khó đảo ngược.
- Có độ trễ propagation/cache/session cần quan sát.
- Stable pool đang gần giới hạn, mỗi thao tác có thể thay đổi capacity.
- Có migration, queue, writer hoặc transaction state chưa rõ.
- Nhiều nhóm cùng thao tác một resource.

### 4.2. Khi có thể chạy song song

Có thể thực hiện song song nếu:
- Hai công việc độc lập và không chia sẻ resource/side effect.
- Một hành động chỉ đọc, thu thập bằng chứng, không gây tải đáng kể.
- Một hành động bảo vệ người dùng khẩn cấp đã được ủy quyền và cần làm ngay, trong khi nhóm khác chuẩn bị phương án.
- Có hai owner riêng, scope và expected signals riêng.
- Thứ tự/phụ thuộc đã được thiết kế, thử nghiệm và ghi rõ.
- Chờ tuần tự sẽ khiến tác động nghiêm trọng tiếp tục lan, và risk assessment chứng minh song song an toàn hơn.

Ví dụ: IC có thể giao một nhóm dừng promotion theo runbook đã pre-authorize, đồng thời nhóm khác kiểm tra provider health và nhóm communications chuẩn bị thông báo. Nhưng không nên để hai nhóm cùng thay retry/timeout trên một config service mà không phối hợp.

### 4.3. Nguyên tắc “một writer cho một trạng thái”

Với một resource/state cụ thể, cần biết ai là **owner duy nhất của thao tác thay đổi đang diễn ra**. Điều này không có nghĩa chỉ một người làm việc trong incident; nó ngăn nhiều người ghi đè trạng thái của nhau.

- Một owner điều phối thay đổi route.
- Một owner điều phối config key.
- Một owner điều phối data repair.
- Một nguồn quyết định duy nhất về incident priority và change ledger.

Nếu công cụ tự động là writer, phải biết controller nào sở hữu desired state và ai được phép thay đổi nguồn đó.

### 4.4. Trường hợp cần thay đổi đồng thời vì an toàn

Giả sử một credential đang bị khai thác và hệ thống cần:
1. Thu hồi credential.
2. Chuyển workload sang credential mới.
3. Cô lập route đang bị lạm dụng.

Thực hiện tuần tự thiếu kế hoạch có thể làm service outage hoặc kéo dài thời gian bị khai thác. Có thể cần **một kế hoạch phối hợp nhiều thao tác**, nhưng mỗi thao tác có owner, thứ tự, điều kiện trước/sau và bằng chứng riêng. “Không chồng thay đổi” không được dùng làm lý do trì hoãn hành động bảo vệ khẩn cấp.

## 5. Phân biệt change stacking với điều tra song song

Incident response tốt cần nhiều luồng làm việc đồng thời. Điều cần tránh là **nhiều thay đổi runtime không được điều phối**, chứ không phải cấm mọi công việc song song.

| Luồng công việc | Có thể chạy song song? | Cách kiểm soát |
|---|---|---|
| Thu logs/traces chỉ đọc | Thường có | Kiểm soát quyền và tải truy vấn |
| Xác minh SLI/impact | Có | Định nghĩa chung về mẫu số/cửa sổ |
| Kiểm tra config revision | Có | Chỉ đọc, không tự sửa |
| Chuẩn bị hotfix trong branch | Có | Chưa deploy, có owner/review |
| Soạn thông báo khách hàng | Có | Dùng facts đã xác minh, chưa gửi nếu chưa được duyệt |
| Scale stable pool | Có thể | Kiểm tra capacity và coordination |
| Revert config cùng key | Không nên để hai writer | Một owner và decision ID |
| Data repair cùng lúc với replay queue | Rủi ro cao | Phải thiết kế thứ tự và idempotency |
| Route shift cùng failover writer | Chỉ theo runbook phối hợp | Kiểm tra fencing/replication |
| Hai nhóm deploy cùng service | Chỉ khi release system hỗ trợ và có kế hoạch | Change ledger, serialization/lock |

**Điều tra song song làm tăng tốc độ hiểu incident. Thay đổi song song chỉ nên diễn ra khi quan hệ phụ thuộc và tác động đã được quản lý.**

## 6. Change ledger: nguồn trạng thái chung trong incident

Một **change ledger** là bảng hoặc record theo dõi mọi thay đổi liên quan đến incident. Nó giúp IC biết điều gì đang chạy, ai sở hữu, phạm vi nào đã thay và kết quả đã được đánh giá chưa.

### 6.1. Trường thông tin tối thiểu

| Trường | Mục đích |
|---|---|
| Incident ID | Liên kết với incident chính |
| Change ID | Định danh riêng cho từng thao tác |
| Proposed time / owner | Ai đề xuất, khi nào |
| Approval / authority | Ai duyệt hoặc preauthorization nào áp dụng |
| Exact action | Key, artifact, route, resource, data scope |
| Before state | Revision/giá trị/traffic/runtime trước thao tác |
| Expected effect | Tín hiệu dự kiến thay đổi |
| Risk/dependencies | Dữ liệu, capacity, security, automation, các change khác |
| Execution time/status | Requested, running, partial, applied, failed |
| Effective evidence | Runtime/traffic thực đã đổi ở đâu |
| Observation window | Cần quan sát tới khi nào và vì sao |
| Outcome | Improved, unchanged, worsened, inconclusive |
| Next decision | Giữ, dừng, đảo, mở rộng hoặc hành động mới |
| Residual work | Pending data/jobs/tickets, owner và checkpoint |

### 6.2. Ví dụ change ledger

| ID | Thời điểm | Thay đổi | Owner | Trạng thái hiệu lực | Kết quả/đánh giá |
|---|---|---|---|---|---|
| CHG-01 | 09:15 | Pause promotion v4.8 | Release Owner | Controller xác nhận pause | Không mở rộng cohort |
| CHG-02 | 09:18 | Retry count 5 → 2 ở region A | Config Owner | 24/24 Pod báo revision mới | Đang quan sát attempts/transaction |
| CHG-03 | 09:20 | Tăng timeout 1s → 3s | Không được duyệt | **Chưa thực hiện** | Đề xuất chờ kết quả CHG-02 |
| CHG-04 | 09:22 | Read-only query provider status | Data Owner | Đã thu dữ liệu tổng hợp | Xác định pending transactions |
| CHG-05 | 09:27 | Scale stable pool +2 replicas | Platform Owner | Đã apply, warm-up | Capacity đủ cho route shift nếu cần |

Ledger giúp mọi người thấy CHG-03 đang là **đề xuất**, không phải thay đổi đã chạy. Nếu một nhóm tự thực hiện, ledger phải cập nhật ngay bằng dữ kiện thật; không che thao tác.

### 6.3. Trạng thái change không nên chỉ có “done/not done”

Nên phân biệt:
- **Proposed:** đã nêu phương án.
- **Approved / preauthorized:** có quyền thực hiện trong scope.
- **Queued:** công cụ nhận yêu cầu.
- **Running:** thao tác đang thực hiện.
- **Partially applied:** một phần resource đã đổi.
- **Applied:** công cụ hoàn thành thao tác theo trạng thái của nó.
- **Effective:** runtime/traffic/state thật áp dụng.
- **Verified:** expected outcome đã được đánh giá.
- **Stopped/failed/denied:** không tiếp tục hoặc không đạt.
- **Reverted/compensated:** có hành động đưa trạng thái về hoặc bù đắp.
- **Closed with residuals:** hành động đã đóng nhưng hậu quả tồn còn owner.

Không chuyển thẳng từ **Approved** sang **Verified**.

## 7. Baseline trước mỗi thay đổi

Không có baseline, nhóm không thể biết kết quả thay đổi có tốt hơn. Baseline không cần là báo cáo lớn; cần đủ để so sánh **cùng định nghĩa, cùng phạm vi và cửa sổ thời gian hợp lý**.

### 7.1. Baseline kỹ thuật

- Request volume và eligible transactions.
- Error/success rate, latency p50/p95/p99.
- CPU, memory, thread/connection pool, queue depth.
- Database active/waiting connections, lock, I/O.
- Provider latency, quota, retry attempts.
- Routing weights, version distribution, config revision.
- Queue lag, retries, DLQ, worker state.
- Telemetry freshness và missing samples.

### 7.2. Baseline nghiệp vụ và dữ liệu

- Good business events theo định nghĩa.
- Đơn/giao dịch pending/unknown.
- Duplicate, invalid transition, mismatch ledger.
- Cohort/tenant/region có ảnh hưởng.
- Support reports và synthetic journey.
- Side effects đã gửi ra ngoài.
- Backlog và thời gian hoàn tất nghiệp vụ.

### 7.3. Baseline thay đổi

- Artifact/config revision trước thao tác.
- Desired state và effective state.
- Các thay đổi gần đây có liên quan.
- Owner của từng change đang mở.
- Automation/controller có thể tiếp tục ghi đè.
- Mốc thời gian có timezone và nguồn đo.

### 7.4. So sánh đúng phạm vi

Không so tổng lỗi toàn hệ thống trước và sau nếu traffic mix thay đổi mạnh. Ví dụ sau route shift, tenant enterprise có thể chiếm tỷ trọng traffic khác. Nên so:
- Cùng cohort/region/version khi khả thi.
- Cùng định nghĩa eligible transaction.
- Cùng khoảng thời gian có độ trễ telemetry tương tự.
- Tổng thể và phân đoạn riêng.
- Tử số, mẫu số và số mẫu cùng hiển thị.

## 8. Giả thuyết và expected signal trước khi sửa

Mỗi thay đổi nên có một giả thuyết kiểm chứng được:

> **Nếu** thay đổi X là yếu tố đang góp phần gây triệu chứng Y, **thì sau khi** thực hiện action Z và chờ thời gian hiệu lực T, tín hiệu M sẽ thay đổi theo hướng dự đoán trong phạm vi S; nếu không, chúng ta sẽ dừng và xem lại giả thuyết.

Ví dụ:
- Giả thuyết: retry count tăng làm provider bị khuếch đại tải.
- Action: giảm retry từ 5 về 2 tại một vùng theo approval.
- Expected: attempts per business transaction giảm, provider saturation giảm, checkout success tăng mà request volume không biến mất.
- Stop: duplicate payment tăng, latency ở stable tăng hoặc provider saturation không giảm.
- Review: sau propagation và cửa sổ đủ bao phủ retry/transaction timeout.

### 8.1. Expected signal phải gắn với cơ chế

| Thay đổi | Expected signal trực tiếp | Expected outcome người dùng |
|---|---|---|
| Giảm retry | Attempts/transaction giảm | Provider bớt bão hòa, giao dịch mới hoàn tất đúng |
| Tăng timeout | Client timeout giảm nếu phụ thuộc có thể đáp ứng | Tỷ lệ thành công tăng mà connection occupancy không gây nghẽn |
| Shift traffic | Actual requests B giảm, A tăng tương ứng | User journey tổng thể phục hồi, A không quá tải |
| Tắt feature flag | Evaluations/exposures của nhánh lỗi giảm | Lỗi theo cohort giảm, dữ liệu không bị sai |
| Scale replicas | Capacity tăng sau warm-up | Latency/queue giảm, dependency vẫn ổn |
| Read-only mode | Writes nguy hiểm giảm/không phát sinh | Dữ liệu được bảo vệ, chức năng hạn chế rõ |
| Hotfix | Runtime digest mới và lỗi mục tiêu giảm | Hành trình nghiệp vụ đúng, không regression |

Nếu expected signal không thay đổi, **đừng mặc định cần thêm một thay đổi khác ngay**. Trước tiên kiểm tra thao tác đã effective chưa, metric có đủ mẫu/độ trễ không, giả thuyết có đúng không.

## 9. Thay đổi có tương tác: lập bản đồ phụ thuộc

Một thay đổi có thể tác động tới nhiều thành phần. Trước khi thêm change thứ hai, hãy hỏi nó có **phụ thuộc, xung đột hay che lấp** kết quả của change thứ nhất không.

| Change A | Change B tiếp theo | Tương tác có thể xảy ra |
|---|---|---|
| Giảm retry | Tăng timeout | Số lần gọi giảm nhưng mỗi request giữ tài nguyên lâu hơn |
| Tăng connection pool | Scale replicas | Tổng connection tiềm năng tăng vượt DB cap |
| Shift traffic | Scale stable pool | Thứ tự warm-up và chuyển tải quyết định saturation |
| Tắt flag | Data repair | Luồng ghi mới có thể tiếp tục trong khi dữ liệu cũ đang sửa |
| Pause consumer | Replay queue | Cạnh tranh consumer và duplicate side effects |
| Purge cache | Shift traffic | Cache miss storm ở vùng nhận traffic |
| Rollback binary | Schema migration | Binary cũ không đọc/ghi được schema hiện tại |
| Revert IAM | Rotate secret | Workload có thể mất quyền hoặc dùng credential không hợp lệ |
| Failover region | DNS change | Route tới vùng chưa được fencing/replication an toàn |
| Tăng rate limit | Autoscaling | Tải dồn lên backend trước khi capacity sẵn sàng |

### 9.1. Ma trận tương tác đơn giản

Có thể phân loại quan hệ:
- **Độc lập:** không cùng resource, dependency hoặc user journey; có thể chạy song song nếu đã xác nhận.
- **Phụ thuộc:** B chỉ nên chạy sau khi A đạt điều kiện (ví dụ scale xong mới shift).
- **Xung đột:** A và B thay cùng key/resource; cần serialization hoặc một owner.
- **Tác động lẫn nhau:** hai thay đổi khác resource nhưng cùng ảnh hưởng capacity/traffic/data.
- **Che lấp:** B làm metric thay đổi khiến khó đánh giá A.
- **Không rõ:** chưa có bằng chứng; xử lý như rủi ro cần kiểm tra trước khi song song.

### 9.2. Ví dụ phụ thuộc: scale rồi shift

Nếu stable pool chưa đủ capacity, kế hoạch có thể:
1. Kiểm tra DB/provider headroom.
2. Scale thêm replica theo quyền.
3. Chờ warm-up/readiness và xác minh capacity.
4. Chuyển một phần traffic.
5. Đo saturation và user SLI.
6. Chuyển tiếp hoặc dừng theo guardrail.

Nếu shift trước scale, A có thể overload; nếu scale mà không kiểm tra database, tổng connection có thể vượt giới hạn. Hai thay đổi liên quan nên có **điều kiện trước/sau** rõ, không phải thực hiện ngẫu nhiên cùng lúc.

### 9.3. Ví dụ che lấp: timeout và retry

Tăng timeout có thể làm ít request thất bại sớm, nhưng request giữ connection lâu hơn. Giảm retry cùng lúc có thể làm provider bớt tải. Nếu SLI cải thiện, không thể nói timeout tốt hơn hay retry giảm mới là yếu tố quyết định. Nếu hai thay đổi phải chạy cùng nhau vì safety, ghi chúng là **một gói mitigation có nhiều action**, đo tín hiệu riêng khi có thể và không giả định đã xác định được nguyên nhân riêng lẻ.

## 10. Thứ tự và cửa sổ quan sát

Không có một khoảng thời gian chờ cố định cho mọi thay đổi. Observation window phải phù hợp với **độ trễ hiệu lực, nhịp lưu lượng, TTL, thời gian transaction, retry và batch**.

### 10.1. Những nguồn trễ phổ biến

| Nguồn | Độ trễ có thể xuất hiện |
|---|---|
| Config service polling | SDK chỉ nhận ở lần poll tiếp theo |
| Proxy/mesh propagation | Một số proxy nhận rule muộn |
| Cache TTL | Giá trị cũ tồn tại tới hết TTL hoặc invalidation |
| DNS resolver/client cache | Client còn route cũ sau thay đổi DNS |
| Long-lived connection | Request mới không đổi nhưng kết nối cũ còn tới backend |
| Retry/backoff | Tác động của request cũ tiếp tục sau thay đổi |
| Queue/batch | Job đã enqueue tiếp tục được xử lý theo snapshot cũ |
| Replication | Read replica nhận dữ liệu trễ |
| Metrics aggregation | Dashboard hiển thị muộn so với event time |
| Business cycle | Tác động chỉ thấy khi có giao dịch/chu kỳ phù hợp |

### 10.2. Observation window phải đủ để trả lời câu hỏi

Ví dụ:
- Muốn biết route đã đổi: đo proxy generation và actual request distribution; không nhất thiết chờ một giờ.
- Muốn biết retry storm giảm: quan sát qua một số chu kỳ retry/backoff và provider metrics.
- Muốn biết batch job ổn: chờ checkpoint/chu kỳ job liên quan.
- Muốn biết lỗi thanh toán: theo dõi đủ giao dịch mới và trạng thái provider/ledger.
- Muốn biết cache hết stale: xét TTL, invalidation và client/region thực tế.

**Chờ đủ bằng chứng không đồng nghĩa để người dùng tiếp tục chịu tác động.** Nếu có nguy cơ nghiêm trọng, có thể áp dụng biện pháp bảo vệ thứ hai song song, nhưng phải ghi rõ vì sao không thể chờ và cách tách đánh giá.

### 10.3. Phân biệt chưa có hiệu lực và chưa có kết quả

- Nếu revision chưa được runtime nhận, chưa thể đánh giá giả thuyết ở runtime.
- Nếu revision đã effective nhưng metric chưa thay đổi, kiểm tra lag/sample và cơ chế.
- Nếu metric trực tiếp thay đổi nhưng user outcome chưa đổi, xem dependency hoặc side effect.
- Nếu user outcome tốt lên nhưng dữ liệu pending còn, trạng thái mới chỉ phục hồi một phần.

## 11. Khi thay đổi trước chưa có kết quả: quy trình quyết định bước tiếp

Trước khi làm change thứ hai, đi qua trình tự:

1. **Xác minh change thứ nhất:** requested, applied, effective hay partial?
2. **Xác minh phạm vi:** những instance, cohort, region, worker và client nào đã nhận?
3. **Kiểm tra telemetry:** metric mới, đủ mẫu, không mất traffic và không bị aggregation delay?
4. **So với expected signal:** đã thay đổi đúng chiều, chưa đủ thời gian hay không đổi?
5. **Kiểm tra tác dụng phụ:** dữ liệu, dependency, capacity, queue, retries có tốt/xấu?
6. **Đánh giá giả thuyết:** vẫn còn hợp lý hay đã bị bằng chứng phản bác?
7. **Chọn bước tiếp:** giữ, dừng, đảo, mở rộng hoặc change mới với decision ID.
8. **Xin phê duyệt/scope mới nếu cần:** không dùng approval cũ vượt phạm vi.
9. **Ghi lý do:** tại sao change thứ hai cần thiết ngay lúc này, và rủi ro của việc chờ.

### 11.1. Bốn kết quả của một change

| Kết quả | Ý nghĩa | Quyết định thường cần |
|---|---|---|
| **Effective + improved** | Thao tác có hiệu lực, tín hiệu tốt theo dự đoán | Giữ và tiếp tục quan sát; chưa vội thêm change |
| **Effective + unchanged** | Đã áp dụng nhưng tín hiệu không đổi | Xem lại giả thuyết, metric và dependency trước change mới |
| **Effective + worsened** | Đã áp dụng, tác động xấu hơn | Dừng/mở quyết định rollback/fallback theo safety |
| **Not effective / partial** | Runtime chưa nhận hoặc chỉ một phần | Khắc phục propagation/scope trước khi kết luận cơ chế |

Một change có thể **cải thiện một metric và làm xấu metric khác**. Ví dụ giảm retry làm provider load giảm nhưng số transaction pending tăng; kết luận phải xét mục tiêu nghiệp vụ và rủi ro, không chỉ một dashboard.

### 11.2. Không lặp thao tác chỉ vì chưa thấy dashboard đổi

Trước khi nhấn lại:
- Có idempotent không?
- Thao tác đầu đã chạy một phần chưa?
- Revision có đổi nhưng runtime chưa nhận?
- Dashboard có độ trễ hoặc truy vấn sai scope?
- Một automation có đang ghi đè?
- Việc lặp có gây duplicate job, notification, payment hoặc failover không?

Nếu không biết, **đọc trạng thái và audit trước**. Không gửi lại lệnh mù.

## 12. Cây quyết định: có nên thực hiện change tiếp theo?

~~~mermaid
flowchart TD
    A["Change hiện tại đã được thực hiện"] --> B["Xác minh applied/effective/partial"]
    B --> C{"Có tác động nghiêm trọng đang tiếp diễn?"}
    C -- "Có" --> D["Bảo vệ người dùng ngay trong phạm vi an toàn"]
    C -- "Không / đã giảm" --> E["Đọc baseline, telemetry và expected signal"]
    D --> F["Ghi rõ lý do không thể chờ và action owner"]
    F --> G["Có thể chạy song song an toàn?"]
    G -- "Có" --> H["Kế hoạch phối hợp: scope, dependency, signals, stop"]
    G -- "Không" --> I["Ưu tiên một mitigation, quan sát ngắn có mục tiêu"]
    E --> J{"Change trước đã có kết quả đủ đánh giá?"}
    J -- "Chưa" --> K["Chờ propagation/observation hoặc bổ sung bằng chứng"]
    J -- "Có" --> L{"Expected signal đạt?"}
    L -- "Đạt" --> M["Giữ trạng thái và theo dõi ổn định"]
    L -- "Không / xấu hơn" --> N["Xem lại giả thuyết, rollback/fallback hoặc change mới"]
    K --> O["Kiểm tra nguy cơ nếu chờ"]
    O --> G
    H --> P["Thực hiện có điều phối và change ledger"]
    I --> P
    N --> P
    M --> Q["Bàn giao, restored scope và residual work"]
    P --> R["Đánh giá hiệu quả từng action"]
    R --> Q
~~~

Cây quyết định không phải yêu cầu chờ đủ mọi metric trước khi giảm hại. Nếu một thao tác có thể ngăn mất dữ liệu đang diễn ra và đã được ủy quyền, **thực hiện bảo vệ trước** rồi tiếp tục đánh giá. Điều cần tránh là thêm một thay đổi không có mục tiêu/owner/điều kiện chỉ vì change trước chưa làm dashboard đổi màu.

## 13. Change hold/freeze có phạm vi trong incident

Khi có nhiều thay đổi liên tiếp, IC có thể áp dụng **change hold** để giữ trạng thái đủ ổn định cho điều tra và phục hồi. Đây là biện pháp điều phối, không phải lệnh cấm mọi hoạt động.

### 13.1. Change hold nên mô tả rõ

- **Phạm vi:** service, region, cluster, resource, repo hoặc dependency.
- **Loại thay đổi bị giữ:** release không thiết yếu, config tuning, migration, route change.
- **Ngoại lệ:** emergency mitigation, security action, autoscaling/backup/monitoring cần thiết.
- **Owner:** ai có quyền cho phép ngoại lệ.
- **Thời điểm bắt đầu và review:** không để hold vô thời hạn.
- **Điều kiện gỡ:** SLI ổn định, change ledger đầy đủ, nguyên nhân/guardrail đã được đánh giá theo policy.

### 13.2. Vì sao freeze quá rộng có thể gây hại?

Một freeze không phân biệt có thể:
- Ngăn autoscaling cần thiết để nhận tải sau route shift.
- Chặn rotation chứng chỉ đang sắp hết hạn.
- Ngăn backup hoặc bảo vệ dữ liệu.
- Giữ một config lỗi vì người trực nghĩ không được đổi.
- Ngăn rollback đã được phê duyệt trước.

Vì vậy, **hold phải giữ các thay đổi làm nhiễu và rủi ro**, đồng thời cho phép những mitigation cần thiết theo quyền.

### 13.3. Cách công bố change hold

> **INC-EXAMPLE-808 — Change hold từ 09:25 UTC+7:** tạm dừng các release tính năng và config tuning không liên quan trên checkout production region A/B. Các emergency mitigation theo runbook, hành động bảo vệ bảo mật, backup và điều chỉnh capacity do IC/authority được chỉ định xem xét. Mọi thay đổi vào checkout hoặc dependency chung phải có Change ID, owner và expected signal trong ledger. Review hold tại checkpoint 09:45.

Mẫu này làm rõ **phạm vi và ngoại lệ**, tránh việc các nhóm tự diễn giải khác nhau.

## 14. Kế hoạch phối hợp khi bắt buộc có nhiều thay đổi song song

Có tình huống không thể tuần tự hóa vì tác động đang lan. Ví dụ một vùng vừa bị lỗi routing vừa có credential bị lộ. Một kế hoạch song song vẫn phải có cấu trúc.

### 14.1. Phân tách thành các workstream có ranh giới

| Workstream | Ví dụ hành động | Owner | Phụ thuộc/điều kiện |
|---|---|---|---|
| **Containment** | Dừng promotion, giới hạn traffic | Release/Traffic Owner | Đã xác minh quyền và scope |
| **Security** | Thu hồi credential bị lộ, cấp credential hợp lệ | Security/IAM Owner | Identity, dependency và rollout mới |
| **Capacity** | Warm-up stable pool | Platform Owner | DB/provider headroom |
| **Data safety** | Xác định transaction unknown | Data Owner | Source of truth và quyền chỉ đọc |
| **Observation** | Theo dõi SLI, traffic, audit | Observability/Scribe | Baseline và labels thống nhất |
| **Communication** | Cập nhật nội bộ/khách hàng | Communications Lead | Chỉ dùng facts đã xác minh |

Mỗi workstream có một **action owner**, nhưng tất cả báo trạng thái cho IC và dùng cùng incident timeline.

### 14.2. Ghi phụ thuộc giữa các action

~~~mermaid
flowchart TD
    A["Pause promotion"] --> B["Kiểm tra stable capacity"]
    B --> C["Scale/warm-up stable pool nếu cần"]
    C --> D["Verify readiness và dependency headroom"]
    D --> E["Shift new traffic"]
    E --> F["Drain in-flight canary work"]
    F --> G["Verify SLI và data invariants"]
    H["Data Owner: kiểm tra transaction unknown"] --> G
    I["Scribe: ghi approval và audit"] -. "Xuyên suốt" .-> A
    J["Communications: cập nhật trạng thái"] -. "Theo facts" .-> G
~~~

Sơ đồ minh họa phụ thuộc, không phải thứ tự duy nhất. Trong sự cố bảo mật, thu hồi credential có thể phải chạy đồng thời với chuyển traffic; trong sự cố mất dữ liệu, chặn đường ghi nguy hiểm có thể được ưu tiên trước cả warm-up.

### 14.3. Định nghĩa “done” riêng cho mỗi workstream

Không ghi “mitigation done” khi một workstream chỉ gửi yêu cầu:
- Pause: controller đã dừng promotion.
- Capacity: replica đã ready và dependency còn headroom.
- Shift: actual request distribution đổi theo scope.
- Drain: in-flight sessions/jobs đã kết thúc hoặc có owner/plan.
- Data: unknowns được phân loại hoặc giao đối soát.
- Security: quyền/credential mới hiệu lực và quyền tạm được thu hồi.
- Communications: nội dung được phát hành theo quyền và đúng trạng thái.

## 15. Một thay đổi có thể gồm nhiều thao tác con

Không phải lúc nào cũng tách từng lệnh thành change độc lập. Một **gói mitigation có cấu trúc** có thể chứa nhiều thao tác cần thiết để đạt một mục tiêu chung, nhưng phải nêu rõ thứ tự và điều kiện.

Ví dụ: “đưa checkout khỏi region A đang lỗi” có thể gồm:
1. Warm-up stable capacity ở region B.
2. Xác nhận replication lag và writer ownership.
3. Thay traffic routing.
4. Drain session và worker.
5. Theo dõi data consistency.

Đây không phải năm thao tác tùy ý; đó là **một kế hoạch có dependency** với mỗi bước được ghi nhận. Nếu bước 2 không đạt, không tự tiến tới bước 3.

### 15.1. Phân biệt package với stacking

| Gói thay đổi được kiểm soát | Stacking thiếu kiểm soát |
|---|---|
| Mục tiêu chung rõ | Nhiều mục tiêu rời rạc |
| Thứ tự/điều kiện trước sau xác định | Chạy lệnh tiếp vì lệnh trước chưa thấy kết quả |
| Owner cho từng thao tác | Không rõ ai đang đổi resource |
| Expected signal cho từng bước | Chỉ nhìn một dashboard tổng |
| Scope và authority bao trùm hoặc tách đúng | Dùng approval cũ cho action mới |
| Stop condition/fallback | Không có điều kiện dừng |
| Change ledger và audit | Ghi rải rác trong chat |

### 15.2. Thao tác nguyên tử và thao tác từng phần

Nếu công cụ đảm bảo atomicity cho một nhóm resource, có thể dùng một transaction/change unit. Nếu không, phải xử lý trạng thái từng phần:
- Xác định resource nào đã đổi.
- Không chạy lại toàn bộ chỉ vì job trả lỗi.
- Đọc audit/state trước.
- Quyết định tiếp tục, bù đắp hoặc dừng theo quyền.
- Ghi outcome của từng phần.

## 16. Xử lý khi một thay đổi bị apply một phần hoặc automation ghi đè

Đây là một nguồn change stacking thường bị bỏ sót: nhóm nghĩ change A thất bại, bắt đầu change B, trong khi một phần A vẫn có hiệu lực.

### 16.1. Những trạng thái dễ gặp

- 12/20 Pod đã nạp config mới.
- Một số route proxy đã nhận generation mới, một số còn cũ.
- IaC apply đổi 3/5 resource rồi lỗi.
- Migration đã commit một số batch nhưng chưa đánh dấu completed.
- GitOps reconciler tiếp tục đưa desired state cũ vào runtime.
- Một scheduled job tiếp tục ghi config sau thao tác thủ công.
- Client SDK giữ cached flag trong khi server đã tắt.

### 16.2. Trình tự xử lý

1. **Ngừng gửi lại lệnh mù** nếu chưa biết trạng thái.
2. Đọc audit/job status và observed state theo resource.
3. Lập danh sách expected vs confirmed.
4. Xác định writer/controller nào còn hoạt động.
5. Chọn một owner để đưa trạng thái về điểm kiểm soát.
6. Chỉ tiếp tục/compensate khi đã biết phần nào đổi và có quyền.
7. Xác minh runtime và user impact sau khi hội tụ.

### 16.3. Ví dụ truy vấn chỉ đọc

Tên metric dưới đây là giả định. Chúng minh họa cách đối chiếu **số instance báo revision** với **tổng instance mong đợi**; không phải metric chuẩn của mọi nền tảng.

~~~promql
# Count reporting instances by config revision.
count by (config_revision) (
  process_config_info{service="checkout", environment="production"}
)
~~~

~~~promql
# Count all reporting checkout instances.
count(
  up{service="checkout", environment="production"} == 1
)
~~~

Hai con số không tự cho biết inventory đầy đủ nếu một node mất telemetry. Cần so với service discovery/orchestrator inventory theo quyền và độ mới, không coi số series đang báo là tổng thực.

### 16.4. Automation là một actor thay đổi trạng thái

Trong change ledger, ghi controller/job như một actor:
- Pipeline promotion controller.
- GitOps reconciler.
- Autoscaler.
- Feature flag scheduler.
- Certificate rotation job.
- Database migration runner.

Nếu một controller tự động revert lại thay đổi vừa thực hiện, cần điều tra **desired state và owner của controller**, không lặp lệnh thủ công để đấu với automation.

## 17. Khi phải đảo một chuỗi thay đổi

Nếu nhiều change đã được thực hiện và phát hiện chúng làm hệ thống xấu hơn, không phải lúc nào cũng đảo theo thứ tự ngược máy móc. Cần xem dependency và side effects.

### 17.1. Chuỗi ví dụ

1. Scale stable pool từ 10 lên 20 replicas.
2. Shift traffic từ B sang A.
3. Tăng timeout từ 1s lên 3s.
4. Tắt retry flag.
5. Restart workers.

Nếu cần quay lại:
- Có thể giữ replicas tăng thêm để duy trì capacity.
- Route có thể chuyển lại từng phần nếu stable đang lỗi, nhưng phải cân nhắc dữ liệu/session.
- Timeout và retry phải được đánh giá cùng nhau.
- Restart workers có thể đã làm mất snapshot cũ; không thể “restart ngược”.
- Dữ liệu và side effects đã xảy ra không được tự đảo bằng config.

**Rollback chuỗi thay đổi là một quyết định mới**, không phải thao tác undo tổng thể.

### 17.2. Xây rollback map trước khi thực hiện

| Change | Có thể revert? | Phụ thuộc | Bằng chứng trước khi revert |
|---|---|---|---|
| Scale replicas | Thường có thể điều chỉnh lại | Capacity/queue | Headroom sau giảm |
| Traffic shift | Có điều kiện | Session/data/replication | Stable và canary compatibility |
| Timeout | Có thể đổi lại | Retry, downstream latency | Effective value, request duration |
| Feature flag | Có thể retarget | State đã tạo, SDK cache | Exposure và transaction boundary |
| Data migration | Có thể không đảo được | Checkpoint, data loss | Data Owner, backup, invariants |
| External payment | Không thể hoàn tác như config | Provider/ledger | Reconciliation/compensation |

### 17.3. Không xóa một change chỉ vì nó không phải nguyên nhân

Nếu scale pool giúp capacity tốt và vẫn cần thiết, có thể giữ. Nếu một flag được tắt để bảo vệ người dùng, không bật lại chỉ để khôi phục “trạng thái trước incident”. Đánh giá từng change theo **mục tiêu, rủi ro hiện tại và trạng thái cần đạt**, không theo thứ tự lịch sử đơn thuần.

## 18. Dữ liệu và side effects trong chuỗi thay đổi

Các thay đổi liên tiếp có thể khiến trạng thái dữ liệu khó hiểu:
- Bản mới ghi enum mới, bản cũ đọc sai.
- Một config làm retry, một config khác làm timeout, cùng một transaction có nhiều lần thử.
- Queue consumer được đổi version trong lúc message cũ vẫn tồn.
- Data repair chạy trước khi worker ngừng ghi.
- Cache purge trong lúc phiên cũ còn hoạt động.
- Failover vùng xảy ra khi replication chưa theo kịp.

### 18.1. Một nguồn sự thật cho trạng thái nghiệp vụ

Trước khi sửa hoặc replay:
- Xác định source of truth: ledger, provider, database, event store hay domain system.
- Phân biệt request, attempt, transaction và business outcome.
- Kiểm tra idempotency key và deduplication.
- Không coi HTTP timeout hoặc queue ack là trạng thái nghiệp vụ cuối.
- Ghi pending/unknown và owner; không map chúng thành failed để làm dashboard sạch.

### 18.2. Chặn write trước data repair

Nếu data repair cần một tập record ổn định, có thể phải:
1. Ngừng nhận write mới vào đường bị lỗi theo runbook.
2. Để transaction đang chạy đạt safe checkpoint.
3. Ghi snapshot/marker và xác định phạm vi record.
4. Thực hiện dry-run và kiểm tra hậu điều kiện.
5. Chỉ chạy repair sau khi có authority/data owner.
6. Xác minh ledger/record/event sau thao tác.
7. Mở write lại theo điều kiện được duyệt.

Nếu sửa dữ liệu trong khi write lỗi vẫn tiếp tục, repair có thể bị ghi đè hoặc tạo thêm mismatch.

### 18.3. Queue replay không phải cách dọn backlog

Một replay có thể kích hoạt side effect lần nữa. Nếu có nhiều thay đổi consumer/producer liên tiếp, phải biết:
- Message đã được ack chưa?
- Side effect đã commit chưa?
- Event version có được consumer mới đọc?
- Idempotency/deduplication có hiệu lực?
- Replay range có được xác định và audit?
- DLQ có được giữ làm bằng chứng?

Không purge hoặc replay mù để làm chỉ số queue giảm.

## 19. Thẩm quyền và Incident Command khi có nhiều change owner

Khi nhiều đội tham gia, IC không cần biết mọi chi tiết lệnh nhưng phải giữ **một bức tranh chung về các thay đổi đang tác động tới incident**.

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Xác định ưu tiên, SEV, change hold, checkpoint, điều phối parallel actions và trạng thái restored |
| **Technical/Operations Lead** | Xây giả thuyết, đánh giá tương tác, sequencing, expected signals và stop/fallback |
| **Change/Release Owner** | Quản lý approval, release/rollback, config, version và deployment state |
| **Service/Platform Owner** | Nắm dependency, capacity, controller, routing và runtime inventory |
| **Data/Domain Owner** | Kiểm tra transaction, migration, queue, side effects, idempotency và reconciliation |
| **Security Lead** | Kiểm tra IAM/secret/WAF và quyền break-glass |
| **Action Owner** | Một người chịu trách nhiệm cho từng thao tác/resource đang đổi |
| **Scribe/Change Ledger Owner** | Ghi decision/change IDs, scope, timestamps, trạng thái và kết quả |
| **Communications Lead** | Cập nhật facts, hypothesis, phạm vi và thời điểm tiếp |
| **Support/Business Liaison** | Phản ánh khách hàng, hậu quả còn tồn và hướng dẫn an toàn |

### 19.1. Một owner cho từng resource, một ledger cho cả incident

Có thể có nhiều action owner đồng thời, nhưng:
- Hai nhóm không cùng sửa một config key nếu không có coordination.
- Một người sở hữu quyết định route; một người sở hữu config.
- Data repair có owner riêng và approval riêng.
- Scribe/IC giữ danh sách thay đổi chung, không để mỗi team dùng một bảng riêng.

### 19.2. Change approval không thay thế incident command

Một emergency change có thể được duyệt bởi Change Authority nhưng IC vẫn phải đánh giá **tác động toàn dịch vụ**, tương tác với các action khác và communications. Ngược lại, IC điều phối không tự có thẩm quyền chấp nhận mọi thay đổi data/security.

## 20. Truyền thông khi có nhiều thay đổi đang diễn ra

Mỗi cập nhật cần nói rõ:
- Thay đổi nào đã đề xuất, đã duyệt, đang chạy hay đã effective.
- Kết quả của thay đổi trước đã được đánh giá hay chưa.
- Hành động song song nào cần thiết và vì sao.
- Còn unknowns hoặc tác dụng phụ nào.
- Ai là owner và checkpoint tiếp theo.

### 20.1. Mẫu cập nhật nội bộ

> **09:30 UTC+7 — INC-EXAMPLE-808.** CHG-01 (pause promotion) đã được xác minh. CHG-02 (retry 5 → 2 tại region A) đã effective; attempts/transaction giảm nhưng checkout SLI mới cải thiện một phần. CHG-03 (tăng timeout) đang giữ ở trạng thái đề xuất để đánh giá tác động lên connection occupancy. CHG-04 là truy vấn chỉ đọc về payment pending do Data Owner thực hiện. IC giữ change hold cho các config tuning khác và sẽ đánh giá tiếp sau cửa sổ quan sát hiện tại.

### 20.2. Khi cần chạy song song

> **09:35 UTC+7.** Hai workstream đang chạy song song vì tác động tiếp tục lan: Platform Owner warm-up stable capacity; Security Owner thu hồi credential nghi lộ theo quyền. Các thao tác độc lập, mỗi nhóm có Change ID và expected signal riêng. Traffic shift chỉ thực hiện sau khi capacity và data compatibility gate đạt.

### 20.3. Thông báo khách hàng

> Chúng tôi đang triển khai các biện pháp khôi phục có kiểm soát sau khi phát hiện một số giao dịch bị ảnh hưởng. Đội kỹ thuật đang theo dõi kết quả của từng biện pháp và xác minh các giao dịch có trạng thái chưa rõ. Nếu yêu cầu của bạn chưa có kết quả cuối cùng, vui lòng kiểm tra qua kênh hỗ trợ trước khi gửi lại cùng yêu cầu. Chúng tôi sẽ cập nhật tiếp vào mốc đã công bố.

Không đưa chi tiết nội bộ về quyền, topology hoặc security control vào thông báo khách hàng nếu không cần thiết; vẫn phải minh bạch về tác động và hướng dẫn.

## 21. Case study A: ba thay đổi liên tiếp che lấp nguyên nhân

**Kịch bản giả định:** checkout success giảm sau một config release. Đội trực giảm retry, tăng timeout rồi scale connection pool trong vòng sáu phút. SLI tổng thể sau đó tốt lên nhưng database latency tăng và một tenant vẫn lỗi.

### 21.1. Timeline

| Thời gian UTC+7 | Thay đổi/quan sát | Điều có thể kết luận |
|---|---|---|
| **09:10** | Checkout success bắt đầu giảm ở region A | Impact bắt đầu; chưa biết nguyên nhân |
| **09:12** | Retry attempts tăng từ 2 lên 5 sau config revision | Có tương quan thời gian, cần kiểm tra effective config |
| **09:14** | CHG-01 giảm retry 5 → 2 | Cần xác minh propagation và attempts/transaction |
| **09:16** | Chưa thấy dashboard tổng đổi, CHG-02 tăng timeout 1s → 3s | Đã thêm biến số trước khi đánh giá CHG-01 |
| **09:18** | CHG-03 tăng DB pool 30 → 80 trên worker fleet | Có nguy cơ tăng đồng thời connection pressure |
| **09:20** | Checkout global success tăng; DB p99 tăng; tenant T vẫn lỗi | Tác động hỗn hợp, không thể gán cho một change |
| **09:23** | Scribe tái dựng ledger; phát hiện một số worker còn revision cũ | Runtime chưa đồng nhất |
| **09:26** | Đội dừng tuning không thiết yếu, xác minh từng revision | Khôi phục khả năng quan sát trạng thái |
| **09:32** | Attempts/transaction giảm; DB connections gần giới hạn | CHG-01 có tín hiệu tích cực; CHG-03 cần đánh giá riêng |
| **09:38** | Điều chỉnh pool theo capacity đã kiểm chứng, tenant T được xử lý qua rule riêng | Mỗi thay đổi mới có owner/scope |
| **09:50** | SLI theo tenant/region và data checks đạt | IC xác nhận restored trong phạm vi đã kiểm |

Số liệu chỉ phục vụ đào tạo. Không khẳng định các thay đổi là nguyên nhân duy nhất.

### 21.2. Vì sao kết quả 09:20 không đủ?

Ba thay đổi đã xảy ra, một số worker còn config cũ, dashboard có độ trễ và tenant T khác nhóm. Không thể kết luận:
- Timeout tăng đã sửa lỗi.
- Retry giảm đã sửa lỗi.
- Pool tăng đã giúp thành công.
- Tất cả ba thay đổi đều cần giữ.

Cần xem effective revision theo instance, attempts/transaction, connection utilization, per-tenant SLI và các tác dụng phụ.

### 21.3. Phương án tốt hơn nếu quay lại thời điểm 09:14

1. Giảm retry theo change đã được duyệt.
2. Ghi baseline, owner, expected signal và stop condition.
3. Xác minh runtime đã nạp ở worker/API nào.
4. Quan sát attempts/transaction, provider load và checkout SLI đủ qua chu kỳ retry.
5. Nếu attempts giảm nhưng checkout vẫn lỗi, điều tra tenant/region và provider; **không tự động tăng timeout**.
6. Nếu stable capacity là blocker, chuẩn bị scale như một change riêng có dependency/approval.
7. Nếu cần nhiều thao tác song song vì thiệt hại tiếp tục lan, ghi lý do và tín hiệu riêng.

### 21.4. Bài học

**Dashboard chưa đổi không có nghĩa change vừa thực hiện vô hiệu.** Có thể metric chậm, propagation chưa xong, mẫu số thiếu hoặc tác động nằm ở phân đoạn khác. Trước khi thêm change, hãy xác minh state và expected signal.

## 22. Case study B: thay đổi song song có điều phối để ngăn thiệt hại

**Tình huống giả định:** một credential production bị phát hiện có nguy cơ lộ. Đồng thời một route cho traffic bất thường đang tiếp tục gọi service dùng credential đó. Chờ xong rotation mới chặn route có thể kéo dài nguy cơ; chặn route trước có thể gây gián đoạn chức năng quan trọng.

### 22.1. Mục tiêu và các workstream

- **Security containment:** hạn chế đường gọi bị lạm dụng và thu hồi credential theo kế hoạch.
- **Credential replacement:** cấp credential hợp lệ mới cho workload được phép.
- **Traffic/service continuity:** xác định luồng thiết yếu và route an toàn.
- **Verification:** kiểm tra auth, traffic, security signals và lỗi người dùng.
- **Communication:** cập nhật theo scope mà không tiết lộ secret.

### 22.2. Vì sao đây không phải stacking ngẫu nhiên?

Các hành động phải phối hợp theo dependency graph:
1. Xác định identity/resource bị ảnh hưởng và authority.
2. Chuẩn bị credential mới, xác nhận quyền tối thiểu.
3. Cô lập đường lạm dụng theo phương án Security duyệt.
4. Chuyển workload hợp lệ sang credential mới.
5. Xác minh tất cả instance/consumer đã nhận credential.
6. Thu hồi quyền tạm và theo dõi auth/security events.

Một số bước có thể chạy song song, nhưng không thể đảo thứ tự tùy ý. Nếu thu hồi credential cũ trước khi workload nhận credential mới, service có thể mất kết nối; nếu chậm cô lập, nguy cơ bảo mật kéo dài. **Security Lead/authority phải quyết định trade-off và thứ tự**, không để mỗi nhóm tự tối ưu riêng.

### 22.3. Bằng chứng theo workstream

| Workstream | Expected signal | Stop condition |
|---|---|---|
| Cô lập route | Request bất thường giảm trong scope | Luồng hợp lệ trọng yếu bị chặn ngoài dự kiến |
| Credential mới | Workload được phép auth thành công | Secret/identity mới không được cấp đúng quyền |
| Thu hồi credential cũ | Credential cũ không còn được chấp nhận | Workload hợp lệ vẫn phụ thuộc credential cũ |
| User outcome | Hành trình hợp lệ phục hồi | Error rate tăng hoặc có dấu hiệu truy cập ngoài scope |
| Security | Không còn dấu hiệu lạm dụng theo telemetry | Telemetry/audit không đủ để đánh giá |

### 22.4. Bài học

Nhiều thao tác song song có thể cần thiết, nhưng chúng vẫn cần **một incident plan, dependency, owner và stop conditions riêng**. Nguyên tắc tránh stacking không được làm chậm containment bảo mật đã được đánh giá.

## 23. Case study C: data repair chạy cùng queue replay gây duplicate

**Giả định:** một release lỗi làm worker xử lý đơn hàng hai lần. Đội có 260 order records cần phân loại. Một nhóm chuẩn bị cập nhật trạng thái đơn, nhóm khác replay DLQ để xử lý backlog. Cả hai bắt đầu mà không chia sẻ ledger.

### 23.1. Tương tác xảy ra

- Data repair chuyển một số order về PENDING.
- Queue replay phát lại event ORDER_CONFIRMED.
- Worker nhận event và phát shipment request.
- Provider vận chuyển đã nhận lệnh trước đó nhưng response timeout.
- Một số đơn tạo shipment trùng; audit cho thấy trạng thái không đồng nhất.

### 23.2. Vì sao hai thao tác riêng đều có vẻ hợp lý?

- Data repair muốn làm trạng thái database nhất quán.
- Queue replay muốn giảm backlog và khôi phục event chưa xử lý.
- Nhưng cả hai cùng ảnh hưởng **một state machine và một side effect ngoài hệ thống**.

### 23.3. Quy trình an toàn hơn

1. Ngừng enqueue/replay mới theo runbook đã duyệt, bảo vệ dữ liệu.
2. Xác định consumer đã dừng ở safe checkpoint chưa.
3. Xác định source of truth cho shipment/order.
4. Đối soát theo order ID, event ID và provider reference.
5. Chia tập record thành confirmed, pending, unknown và duplicate.
6. Data Owner review repair plan; Messaging Owner review replay range.
7. Chỉ thực hiện từng bước theo thứ tự đã kiểm chứng; giữ idempotency/deduplication.
8. Kiểm tra external side effects và giao ticket còn tồn cho business owner.

### 23.4. Bài học

**Data repair và queue replay không được xem là hai thay đổi độc lập** khi chúng cùng thay đổi một trạng thái nghiệp vụ. Cần dependency map, một source of truth, idempotency và owner điều phối.

## 24. Case study D: nhiều thay đổi nhưng vẫn giữ được khả năng đánh giá

**Giả định:** canary v5 làm tăng lỗi checkout. Stable pool chưa đủ capacity để nhận toàn bộ traffic. Đội cần scale stable, pause promotion và chuẩn bị route shift.

### 24.1. Kế hoạch theo điều kiện

| Bước | Action | Dependency | Dấu hiệu đủ điều kiện bước tiếp |
|---|---|---|---|
| 1 | Pause promotion | Quyền release/on-call | Controller dừng mở rộng |
| 2 | Scale stable replicas | DB/provider headroom | Pod ready, capacity ổn định |
| 3 | Kiểm tra tương thích A với dữ liệu B | Data/Domain Owner | Test đọc/ghi và state machine đạt |
| 4 | Shift một phần traffic mới | Bước 2 và 3 đạt | A chịu tải, user SLI không xấu |
| 5 | Shift tiếp hoặc dừng | Bước 4 đạt guardrail | Actual routing và tổng SLI phù hợp |
| 6 | Drain in-flight canary work | Session/worker plan | Không còn công việc chưa có owner |
| 7 | Xác minh data và restored | Mọi luồng liên quan | Invariants, queue, transaction và SLI đạt |

Pause promotion và chuẩn bị capacity có thể chạy song song. Nhưng route shift phải đợi capacity và compatibility gate. Đây là **parallel work có điều phối**, không phải stacking.

### 24.2. Bài học

Một incident plan có thể có nhiều action đồng thời, miễn là:
- Có dependency và gate rõ.
- Mỗi action có owner, scope và expected signal.
- Các thay đổi cùng resource không tranh chấp.
- IC biết trạng thái từng workstream.
- Kết quả của mỗi bước được đánh giá trước khi mở rộng bước phụ thuộc.

## 25. Mẫu change ledger và decision record

Mẫu dưới đây dùng để minh họa việc nối nhiều thay đổi trong cùng incident; không phải schema ITSM hay công cụ thực thi.

~~~yaml
incident:
  id: INC-EXAMPLE-808
  service: checkout
  severity: SEV2
  commander: incident-commander
  impact:
    started_at: "2026-12-01T09:10:00+07:00"
    affected_journey: "checkout confirmation"
    scope: ["region-a", "tenant-t"]
  baseline:
    success_rate: "degraded"
    eligible_transactions: 12000
    sample_window: "5m"
    provider_attempts_per_transaction: 4.8
    db_connection_utilization: 0.82
    data_unknowns: 18

change_ledger:
  - id: CHG-01
    action: "pause canary promotion"
    owner: release-owner
    status: effective
    approval: "preauthorized rollout guardrail"
    expected:
      - "No new rollout stage"
    observed:
      - "Controller paused at stage 10 percent"
    outcome: "promotion stopped; current exposure remains"

  - id: CHG-02
    action: "retry_count 5 -> 2"
    owner: config-owner
    status: effective_pending_observation
    approval: DEC-17
    expected:
      - "Attempts per transaction decrease"
      - "Provider saturation improves"
    observed:
      - "Runtime revision 48 on target instances"
    observation:
      window: "after propagation and retry cycle"
      outcome: "improving; continue monitoring"
    next_decision: "do not change timeout yet"

  - id: CHG-03
    action: "increase timeout 1s -> 3s"
    owner: technical-lead
    status: proposed
    approval: null
    dependency:
      - "Evaluate CHG-02 outcome"
      - "Check connection occupancy and provider latency"
    decision: "held"

  - id: CHG-04
    action: "read-only payment reconciliation query"
    owner: data-owner
    status: completed
    approval: "authorized read-only investigation"
    outcome:
      - "18 unknown transactions identified for follow-up"
    data_mutation: false

decision:
  current_state: "CHG-02 effective; CHG-03 held pending evidence"
  reason: "Avoid overlapping timeout change before retry effect is evaluated"
  next_checkpoint: "after representative provider and checkout observation"

residual:
  owner: payment-operations
  action: "reconcile unknown transactions"
  status: open
~~~

### 25.1. Những trường có giá trị nhất

- **status:** phân biệt proposed, approved, effective, verified, held.
- **dependency:** giải thích vì sao change sau phải chờ change trước.
- **observation:** nêu cửa sổ và outcome, không chỉ timestamp.
- **next_decision:** cho biết bước nào được giữ lại và vì sao.
- **residual:** bảo đảm hậu quả không bị bỏ khi incident phục hồi.

### 25.2. Không dùng ledger để hợp thức hóa thao tác chưa duyệt

Nếu một change đã xảy ra ngoài kế hoạch, ghi sự thật: actor, thời điểm, scope, trạng thái và tác động. Mở decision/incident follow-up theo policy. Không ghi ngược nó thành proposed/approved trước đó.

## 26. Runbook: không chồng change khi chưa đánh giá kết quả

~~~text
RUNBOOK — Prevent uncontrolled change stacking during an incident

PURPOSE
  Keep incident changes observable, attributable and safe while reducing
  ongoing user impact.

TRIGGER
  Multiple changes proposed or executed before the previous action has
  an effective-state and outcome assessment.

1. ESTABLISH COMMAND AND BASELINE
   - Confirm impact, SEV, user journey and data/security risk.
   - Assign IC, Technical Lead, action owners and change-ledger scribe.
   - Capture baseline SLI, traffic, dependencies, data and runtime versions.

2. INVENTORY ACTIVE CHANGES
   - List proposed, approved, running, partial, effective and held actions.
   - Identify owners, scope, resources, automation and approvals.
   - Detect concurrent CI/CD, GitOps, IaC, migrations, workers and flags.
   - Identify conflicting writers and shared dependencies.

3. CLASSIFY EACH CHANGE
   - Is it mitigation, observation, deployment, config, routing, data,
     security, capacity or background-work control?
   - Does it share state, dependency or user journey with another change?
   - Is it reversible? What side effects already happened?
   - Is it authorized and within scope?

4. SET BASELINE AND EXPECTED SIGNAL
   - Record before-state, sample, traffic, effective revision and timestamp.
   - State hypothesis and mechanism; label facts and unknowns.
   - Define expected signals, stop condition, fallback and observation window.

5. DECIDE SEQUENTIAL OR PARALLEL
   - Serialize changes that conflict, interact or obscure the same signal.
   - Parallelize only with clear independence or urgent containment need.
   - For parallel actions, record dependencies, separate owners and signals.
   - Use a single action owner for each shared mutable resource.

6. EXECUTE AND READ BACK
   - Confirm approval/preauthorization and exact scope.
   - Perform one controlled action or approved work package.
   - Record job/revision/actor/time; detect partial apply.
   - Do not repeat commands until actual state is known.

7. OBSERVE THE PREVIOUS CHANGE
   - Confirm desired, applied and effective state.
   - Account for propagation, cache, retries, queues, sessions and metric lag.
   - Compare expected vs actual, total traffic and cohort/business SLI.
   - Check data integrity, capacity and dependency side effects.

8. DECIDE NEXT CHANGE
   - Keep, stop, revert, expand or propose a new action based on evidence.
   - If outcome is inconclusive, identify missing evidence or urgent risk.
   - Do not stack a new change solely because a dashboard has not refreshed.
   - Reapprove if scope, risk category or action changes.

9. VERIFY RECOVERY AND HAND OFF
   - Distinguish executed/effective/mitigated/restored.
   - Confirm user journey, traffic, data and stability.
   - Assign pending work, owner and next checkpoint.
   - Communicate verified scope and remaining uncertainty.

10. LEARN
   - Preserve change ledger and audit trail.
   - Run blameless postmortem on interactions and missing guardrails.
   - Improve runbook, preauthorization, telemetry and change serialization.
   - Drill the safe parallel-work path and the partial-apply scenario.
~~~

Runbook là khung phối hợp. Các thao tác thực tế phải dùng công cụ và quy trình đã được phê duyệt. Đặc biệt, **data repair, replay, failover và security changes** cần owner/thẩm quyền chuyên biệt.

### 26.1. Mẫu checkpoint sau mỗi change

~~~text
CHANGE CHECKPOINT

Incident / Change ID:
Action owner:
Approval / preauthorization:
Exact scope:
Before state:
Applied state:
Effective state:
Expected signal:
Observed signal:
Sample / observation window:
Data and dependency side effects:
Stop condition reached?:
Outcome: improved / unchanged / worsened / inconclusive / partial
Decision: keep / stop / revert / expand / new change
Next owner and checkpoint:
~~~

Một checkpoint có thể chỉ mất một phút để ghi, nhưng ngăn nhóm chuyển từ “chưa thấy kết quả” sang “thêm ba thay đổi” mà không có lý do.

## 27. Diễn tập: thay đổi trước chưa có kết quả

### 27.1. Kịch bản tabletop tám lượt

**Lượt 1 — Alert:** checkout success giảm sau config retry. Người học ghi baseline, impact, SEV, giả thuyết và change owner.

**Lượt 2 — Change đầu:** retry 5 → 2 đã được duyệt và thực hiện. Dashboard chưa đổi trong một phút. Người học phải kiểm tra propagation, attempts/transaction và observation lag.

**Lượt 3 — Đề xuất change thứ hai:** một kỹ sư muốn tăng timeout ngay. Người học xác định tương tác với connection occupancy và quyết định giữ hay thực hiện theo safety.

**Lượt 4 — Automation:** GitOps ghi đè config trên 4 Pod. Người học xác minh partial state và một writer/controller còn hoạt động.

**Lượt 5 — Tín hiệu hỗn hợp:** provider load giảm nhưng pending transactions tăng. Người học không chỉ nhìn metric tốt; Data Owner xác định unknowns.

**Lượt 6 — Tác động tiếp diễn:** một tenant vẫn lỗi. Người học quyết định có cần hành động song song để cô lập tenant hay đợi observation chung, có owner/scope riêng.

**Lượt 7 — Data repair và replay:** hai nhóm đề xuất chạy đồng thời. Người học lập dependency/sequence và chặn replay mù.

**Lượt 8 — Restored:** giao dịch mới phục hồi, pending cũ còn owner. Người học công bố scope và cập nhật ledger/postmortem.

### 27.2. Kịch bản diễn tập kỹ thuật trong môi trường cô lập

- Tạo một dịch vụ mẫu với hai config keys có tương tác.
- Cho một controller cập nhật một phần instance.
- Giả lập metrics có độ trễ khác nhau.
- Gửi một change request thứ hai trước khi change đầu effective.
- Quan sát ledger có ngăn được xung đột writer và scope không.
- Tạo queue message với side effect giả lập, kiểm tra repair/replay không trùng.
- Đưa vào một hành động song song độc lập để đánh giá khả năng điều phối.
- Kiểm tra stop condition, fallback, readback và báo cáo restored.

Không sử dụng giao dịch khách hàng, credential thật hoặc destructive operation trên production chỉ để thử bài học này.

### 27.3. Tiêu chí đánh giá

| Năng lực | Bằng chứng đạt |
|---|---|
| **Baseline** | Có cùng định nghĩa, mẫu số, traffic và timestamp |
| **Change ledger** | Mỗi action có ID, owner, scope, approval và trạng thái |
| **Attribution** | Không gán kết quả cho change khi có yếu tố gây nhiễu |
| **Observation** | Biết propagation/metric lag và cửa sổ cần thiết |
| **Interaction** | Phát hiện timeout/retry/pool/route tương tác |
| **Concurrency** | Phân biệt parallel investigation và parallel mutation |
| **Partial apply** | Không lặp lệnh mù; kiểm tra actual state/controller |
| **Data safety** | Không sửa/replay unknown state thiếu idempotency |
| **Command** | Có checkpoint, owner và quyết định tiếp theo |
| **Recovery** | Xác minh SLI, traffic, data và residuals |
| **Learning** | Action items có phép thử và người sở hữu |

## 28. Những phản xạ tạo thêm change stacking

| Phản xạ | Vì sao dễ gây hại | Cách thay thế |
|---|---|---|
| “Metric chưa đổi, thử thêm một config nữa.” | Có thể change đầu chưa effective hoặc dashboard trễ | Xác minh state, sample, lag và expected signal |
| “Cứ sửa tất cả tham số liên quan cho chắc.” | Tương tác và khó attribution | Chọn một mitigation có mục tiêu hoặc gói có dependency rõ |
| “Hai nhóm cùng sửa sẽ nhanh hơn.” | Cùng resource có thể bị ghi đè | Một action owner cho mỗi mutable resource |
| “Pipeline failed nghĩa là chưa có gì đổi.” | Có thể partial apply | Đọc audit và observed state trước khi retry |
| “Job success nghĩa là dịch vụ đã ổn.” | Runtime, traffic, data và user outcome có thể chưa đổi | Kiểm tra từng lớp bằng chứng |
| “Pause promotion là đủ.” | Bản đang chạy vẫn nhận traffic | Kiểm tra exposure và route |
| “Tăng timeout luôn giảm lỗi.” | Giữ connection lâu hơn, tăng concurrency và saturation | Kiểm tra latency/dependency/connection occupancy |
| “Tăng pool để xử lý chậm.” | Tổng pool có thể vượt DB cap | Đo active/waiting connections và capacity |
| “Purge cache để loại bỏ dữ liệu cũ.” | Cache miss storm và DB overload | Selective invalidation/versioned key theo kế hoạch |
| “Replay DLQ để giảm backlog.” | Có thể lặp side effects | Kiểm tra ack/commit/idempotency và replay range |
| “Sửa record rồi cho worker chạy tiếp.” | Worker có thể ghi đè hoặc replay state cũ | Safe stop/checkpoint và source of truth |
| “Cứ rollback hết về trạng thái trước.” | Một số thay đổi đã tạo dữ liệu/side effects không đảo được | Rollback map, data compatibility và residual handling |
| “Tắt mọi automation trong freeze.” | Có thể tắt autoscaling/backup/bảo vệ cần thiết | Change hold có scope và ngoại lệ |
| “Global SLI xanh là ổn.” | Tenant/region nhỏ vẫn lỗi hoặc traffic đã mất | SLI theo cohort, mẫu số và support evidence |
| “Một thay đổi mới đã cải thiện nên giữ tất cả.” | Không biết change nào có tác dụng, change nào gây hại | Ledger và đánh giá từng action |
| “Postmortem chỉ cần ghi ai đã sửa.” | Bỏ qua điều kiện hệ thống và thiếu guardrail | Phân tích tương tác, quyền, telemetry, runbook và test |

### 28.1. Dấu hiệu incident đang mất khả năng kiểm soát thay đổi

- Không ai trả lời chắc được những thay đổi nào đang chạy.
- Một config key có nhiều người/automation cùng ghi.
- Scribe không phân biệt proposed, approved và effective.
- Mỗi nhóm dùng một baseline hoặc một định nghĩa SLI khác.
- Nhiều lần retry lệnh được gửi vì không biết lần trước có apply một phần không.
- Tác động tăng nhưng không ai nêu expected signal/stop condition cho change mới.
- Data repair, queue replay và worker deployment không có dependency map.
- IC chỉ nghe “đã xong” nhưng không có runtime/user evidence.

Khi thấy các dấu hiệu này, **tạm dừng thay đổi không thiết yếu và tái lập change ledger**. Nếu cần hành động bảo vệ khẩn cấp, thực hiện theo quyền và ghi rõ vì sao phải chạy song song.

## 29. Postmortem không đổ lỗi: vì sao đội chồng nhiều bản sửa?

Postmortem không nên kết luận đơn giản “kỹ sư thiếu kiên nhẫn” hoặc “đội không tuân thủ một change at a time”. Cần tìm hiểu **điều kiện nào khiến việc thêm thay đổi có vẻ là lựa chọn hợp lý lúc đó**, và hệ thống có thể giúp đội đánh giá nhanh hơn ra sao.

### 29.1. Các câu hỏi điều tra

- Dashboard có đủ nhanh và đủ phân đoạn để đánh giá change đầu không?
- Expected signal có được định nghĩa trước thao tác?
- Config revision/runtime state có quan sát được theo instance?
- Có biết propagation, cache, retry, queue và batch lag?
- Change ledger có sẵn và được dùng trong bridge?
- Nhiều đội có quyền thay cùng resource mà không có lock/owner?
- Pipeline/controller có thể partial apply hoặc ghi đè mà không cảnh báo?
- Stable capacity và data compatibility có được kiểm tra trước shift?
- Người trực có áp lực thời gian khiến họ phải thêm change mà không có checkpoint?
- Preauthorized runbook có đủ cho mitigation thường gặp?
- Data Owner, Security Owner và approver dự phòng có sẵn trong ca trực?
- Có thay đổi song song nào thật sự cần thiết để giảm hại nhưng bị ghi nhầm là stacking?
- Incident communication có làm các nhóm tưởng change trước đã hoàn tất khi chỉ mới requested?
- Có sự kiện bên ngoài (provider, traffic spike, network) làm metric đổi độc lập với change?
- Những giao dịch/side effects nào vẫn còn sau khi dịch vụ phục hồi?

### 29.2. Phân tích hệ thống thay vì phán xét

| Kết luận đổ lỗi | Câu hỏi hệ thống tốt hơn |
|---|---|
| “Người trực quá vội.” | Tín hiệu/áp lực nào khiến họ không thể chờ đánh giá? |
| “Team không đọc dashboard.” | Dashboard có freshness, sample và cohort phù hợp không? |
| “DevOps không phối hợp.” | Change ownership/ledger có rõ và dễ truy cập không? |
| “Người deploy sửa sai.” | Guardrail/approval/test có phát hiện tương tác trước production không? |
| “DBA tăng pool không hỏi.” | Ai sở hữu dependency chung, cơ chế lock/notification có tồn tại? |
| “Không nên chạy song song.” | Có thể tách workstream và điều phối dependency an toàn hơn không? |

Blameless không có nghĩa bỏ qua trách nhiệm thao tác. Cần giữ timeline, actor, scope và quyết định để hiểu chuyện gì đã xảy ra; đồng thời tránh quy toàn bộ incident cho một cá nhân khi thiếu guardrail và observability.

### 29.3. Action items có thể kiểm chứng

| Lỗ hổng | Cải tiến | Owner theo vai trò | Bằng chứng hoàn thành |
|---|---|---|---|
| Không có change ledger | Tích hợp change list vào incident record | Incident Process Owner | Tabletop tái dựng được mọi action đang mở |
| Không biết effective state | Runtime config/version telemetry và inventory | Platform Owner | Drill phát hiện partial apply |
| Dashboard chậm | Ghi freshness, event time, sample count và cohort | Observability Owner | Test không cho kết luận từ stale metric |
| Nhiều writer cùng resource | Ownership/locking/coordination cho change đang mở | Service/Platform Owner | Drill phát hiện xung đột trước khi apply |
| Không có expected signal | Bổ sung template hypothesis/expected/stop | SRE/Release Owner | Mọi emergency change trong drill có tín hiệu đo |
| Không biết observation window | Định nghĩa theo TTL/retry/queue/business cycle | Service Owner | Diễn tập chờ đúng checkpoint hoặc nêu lý do không thể chờ |
| Partial apply không rõ | Audit resource-level và reconcile procedure | IaC/Release Owner | Drill không gửi lặp lệnh mù |
| Data repair và replay chồng lấn | Data/queue dependency map, idempotency | Data/Messaging Owner | Test không tạo duplicate side effect |
| Change approval bị trễ | Authority map, backup và preauthorized actions | Change Authority | Drill ngoài giờ tìm được tuyến đúng |
| Parallel work thiếu phối hợp | Incident workstream plan và dependency graph | IC/Technical Lead | Tabletop có hai mitigation song song an toàn |
| Không rõ restored scope | Status model và user/data evidence gate | Incident Process Owner | Drill phân biệt effective và restored |
| Hậu quả tồn không owner | Residual work register và reconciliation handoff | Domain/Business Owner | Pending items có owner và checkpoint |

Mỗi action cần owner, mức ưu tiên, hạn và phép kiểm chứng. **Đóng ticket tài liệu không phải bằng chứng năng lực đã cải thiện**; cần thử runbook, telemetry hoặc quy trình mới trong một bài diễn tập.

## 30. Bài tập áp dụng có lời giải

### Bài A — Chưa thấy metric đổi

Retry count vừa giảm từ 5 xuống 2. Sau một phút dashboard checkout vẫn đỏ. Một người muốn tăng timeout ngay.

**Câu hỏi:** Bước tiếp theo?

**Gợi ý:** Kiểm tra change đã applied/effective chưa, propagation, attempts/transaction, sample/freshness và cửa sổ retry. Nếu không có nguy cơ khẩn cấp đòi hành động song song, chưa thêm timeout trước khi đánh giá CHG đầu.

### Bài B — Thay đổi độc lập hay stacking?

Trong incident, một nhóm truy vấn read-only để kiểm tra provider status; nhóm khác pause rollout theo runbook. Hai nhóm không cùng ghi resource.

**Câu hỏi:** Có phải change stacking nguy hiểm?

**Gợi ý:** Không nhất thiết. Một hoạt động là đọc, hoạt động kia là containment đã được ủy quyền. Vẫn cần kiểm soát tải truy vấn và ghi action vào timeline, nhưng không nên cấm điều tra song song.

### Bài C — Hai người cùng sửa config

Người A đổi retry count 5 → 2. Người B thấy metric chưa đổi nên đổi tiếp 2 → 1. Sau đó config controller đưa giá trị 5 trở lại.

**Câu hỏi:** Cần xác minh gì?

**Gợi ý:** Change ledger, audit từng revision, owner/controller, effective value theo instance, source of truth và attempts/transaction. Không gửi lệnh lần nữa trước khi biết trạng thái hiện tại.

### Bài D — Pipeline báo failed

IaC apply 5 resources, báo lỗi ở resource thứ tư. Một kỹ sư bấm apply lại ngay.

**Câu hỏi:** Rủi ro?

**Gợi ý:** Ba resource đầu có thể đã đổi. Đọc audit và observed state từng resource, xác định partial apply và controller, rồi mới tiếp tục hoặc compensate theo quyền.

### Bài E — Timeout và retry

Đội giảm retry và tăng timeout cùng lúc. Checkout success tăng, nhưng provider latency cũng tăng.

**Câu hỏi:** Có thể kết luận thay đổi nào đúng?

**Gợi ý:** Chưa. Hai biến số có tương tác; xem attempts/transaction, request duration, connection occupancy, provider saturation và cohort. Có thể cần giữ một gói mitigation, nhưng không gán nguyên nhân riêng khi thiếu bằng chứng.

### Bài F — Tăng pool rồi scale

Pool tối đa 30 connections mỗi Pod. Đội tăng từ 10 lên 40 Pods và pool từ 30 lên 60 đồng thời.

**Câu hỏi:** Tổng khả năng connection tối đa thay đổi thế nào?

**Gợi ý:** Trước: 10 × 30 = 300. Sau: 40 × 60 = 2.400 connections tiềm năng, gấp 8 lần. Đây không phải số kết nối thực; cần đối chiếu DB cap, pool behavior và headroom trước khi giữ thay đổi.

### Bài G — Metric tổng thể cải thiện

Sau hai config changes, global checkout success tăng 99,5%, nhưng tenant T vẫn lỗi 100%.

**Câu hỏi:** Đã restored?

**Gợi ý:** Chưa cho toàn bộ. Phân đoạn tenant, actual exposure, sample và data checks; công bố partial restored nếu các nhóm khác đạt và tenant T có owner xử lý.

### Bài H — Data repair và replay

Một nhóm sửa 100 order records về PENDING, nhóm khác replay DLQ có event ORDER_CONFIRMED cho cùng đơn.

**Câu hỏi:** Vì sao phải dừng và phối hợp?

**Gợi ý:** Hai action cùng thay state machine và side effect shipment. Xác định source of truth, event/transaction ID, idempotency, in-flight consumer; lập thứ tự và phê duyệt riêng.

### Bài I — Scale song song với pause

Canary đang mở rộng, stable thiếu capacity. Đội pause promotion và đồng thời warm-up stable pool.

**Câu hỏi:** Có vi phạm nguyên tắc tránh stacking không?

**Gợi ý:** Không nếu hai action có owner, scope, expected signal và không xung đột. Route shift chỉ tiến hành sau capacity/compatibility gate.

### Bài J — Credential lộ

Một credential nghi lộ, nhóm security cần cô lập route trong khi nhóm platform chuẩn bị credential mới.

**Câu hỏi:** Có nên bắt security chờ platform xong?

**Gợi ý:** Không nếu nguy cơ đang diễn ra và phương án containment đã được Security authority đánh giá. Lập workstream song song có dependency, stop conditions và user continuity plan.

### Bài K — Change đầu partial

Config service báo revision mới đã lưu; chỉ 16/20 Pod nạp, 4 Pod còn env override.

**Câu hỏi:** Có nên tăng thêm timeout toàn bộ?

**Gợi ý:** Không. Trước tiên xử lý partial effective state/override và đánh giá change đầu. Nếu tiếp tục thay key khác, trạng thái không đồng nhất càng khó hiểu.

### Bài L — Metric có độ trễ

Dashboard tổng hợp trễ 3 phút. Change vừa effective 30 giây trước. Người trực muốn revert lại vì chưa thấy improvement.

**Câu hỏi:** Cần làm gì?

**Gợi ý:** Đánh giá nguồn telemetry freshness, metric trực tiếp và stop condition. Nếu không có tác động xấu mới, không đảo chỉ vì dashboard chưa cập nhật. Nếu data/security risk nghiêm trọng, dùng mitigation an toàn khác trong lúc đo.

### Bài M — Một thay đổi cải thiện metric nhưng xấu dữ liệu

Giảm retry làm 5xx giảm, nhưng số transaction UNKNOWN tăng.

**Câu hỏi:** Có coi là thành công?

**Gợi ý:** Không chỉ dựa vào 5xx. Xác định provider/ledger state, idempotency, giao dịch pending và owner đối soát. Có thể mitigation giảm tải nhưng user/business outcome chưa restored.

### Bài N — Hai team deploy cùng service

Team A hotfix API, team B revert image toàn service. Cả hai không biết nhau.

**Câu hỏi:** Rủi ro?

**Gợi ý:** Artifact/desired state có thể ghi đè, một deploy xóa hotfix hoặc tạo version skew. IC/Release Owner giữ change ledger, một owner cho release resource và xác định sequencing.

### Bài O — Hủy job có partial apply

Migration job bị cancel, kỹ sư nghĩ không có thay đổi và deploy binary cũ.

**Câu hỏi:** Điều cần xác minh?

**Gợi ý:** Migration checkpoint và các batch đã commit, schema thực, dữ liệu đã chuyển, old-reader/new-data, queue/consumer. Cancel không đồng nghĩa rollback nguyên tử.

### Bài P — Change freeze quá rộng

IC freeze mọi thay đổi, khiến autoscaling không tăng capacity sau khi shift traffic.

**Câu hỏi:** Cải thiện?

**Gợi ý:** Change hold có scope và exception; giữ release/config tuning không thiết yếu nhưng cho phép emergency capacity, backup, monitoring và security action theo quyền.

### Bài Q — Change mới có expected signal riêng

Đội cần chạy hai thay đổi song song vì lỗi đang gây mất dữ liệu. Một là chặn writes nguy hiểm; hai là cô lập traffic tới vùng lỗi. Có thể làm không?

**Gợi ý:** Có thể nếu hai action độc lập hoặc dependency đã thiết kế, authority phù hợp, mỗi action có owner/expected/stop condition và IC điều phối. Không chờ tuần tự nếu delay làm mất dữ liệu nhiều hơn.

### Bài R — SLI xanh nhưng chưa ổn định

Sau change, checkout success tốt trong 2 phút, nhưng retry backlog và cache TTL chưa qua chu kỳ.

**Câu hỏi:** Có nên công bố permanent fix?

**Gợi ý:** Không. Có thể công bố mitigated/restored trong phạm vi nếu tiêu chí chính đạt, nhưng tiếp tục quan sát backlog/TTL và không gọi permanent fix khi chưa kiểm chứng ổn định dài hơn.

## 31. Checklist: trước khi chồng thêm một bản sửa

Trước mỗi change tiếp theo trong incident, hãy kiểm tra:

- [ ] **Change trước:** Đã biết proposed/approved/applied/effective/verified hay partial?
- [ ] **Baseline:** Có metric trước thay đổi, traffic, sample, version và dữ liệu liên quan?
- [ ] **Expected signal:** Đã nêu điều gì phải cải thiện nếu giả thuyết đúng?
- [ ] **Observation window:** Đã tính propagation, cache, retries, sessions, queue và metrics lag?
- [ ] **Freshness:** Dashboard/log có mới và đủ mẫu, hay đang hiển thị dữ liệu cũ?
- [ ] **Scope:** Những instance, region, tenant, worker và client nào đã nhận?
- [ ] **Side effects:** Có data drift, duplicate, pending, provider calls hoặc capacity changes?
- [ ] **Interaction:** Change mới có cùng resource, dependency, user journey hoặc che lấp metric?
- [ ] **Ownership:** Có action owner cho từng resource, không có hai writer tranh chấp?
- [ ] **Authority:** Approval/preauthorization có bao phủ đúng action và scope?
- [ ] **Parallelism:** Nếu chạy song song, lý do khẩn, dependency, owner và expected signals rõ?
- [ ] **Partial apply:** Đã kiểm tra job/audit/observed state trước khi lặp lệnh?
- [ ] **Change hold:** Các thay đổi không thiết yếu có được giữ đúng phạm vi, ngoại lệ có rõ?
- [ ] **Stop/fallback:** Có điều kiện dừng, rollback/compensation và người quyết định?
- [ ] **Data safety:** Source of truth, idempotency, queue/event và giao dịch unknown được bảo vệ?
- [ ] **Capacity/security:** Stable pool, DB/provider, IAM/secret/WAF có rủi ro mới?
- [ ] **Ledger:** Change ID, owner, scope, time, approval, state và outcome được cập nhật?
- [ ] **Outcome:** User SLI, total traffic, cohort, data invariants có thay đổi đúng hướng?
- [ ] **Next decision:** Có lý do bằng chứng để giữ, đảo, mở rộng hoặc thêm change?
- [ ] **Residual:** Pending work có owner và checkpoint sau khi dịch vụ phục hồi?

Năm câu hỏi ngắn trước khi gửi thêm lệnh:

> **Thay đổi trước đã thật sự có hiệu lực ở phạm vi nào?**  
> **Tín hiệu dự kiến đã xuất hiện, chưa đủ thời gian hay đã bị bằng chứng phản bác?**  
> **Thay đổi mới có tương tác hoặc che lấp kết quả của thay đổi trước không?**  
> **Nếu phải chạy song song, ai sở hữu từng action, dependency và stop condition là gì?**  
> **Bằng chứng nào sẽ cho biết người dùng và dữ liệu đã tốt lên sau cả chuỗi thay đổi?**

## 32. Kết luận thực hành

Tránh chồng nhiều bản sửa không có nghĩa làm incident chậm đi. Nó giúp mỗi hành động **có mục tiêu, owner, phạm vi, điều kiện an toàn và kết quả có thể đánh giá**. Một đội tốt vẫn có thể điều tra, chuẩn bị hotfix, warm-up capacity và truyền thông song song; điều cần kiểm soát là các thao tác cùng thay đổi runtime/data mà không hiểu quan hệ giữa chúng.

Khi có thể, hãy:
1. Ghi baseline và giả thuyết.
2. Chọn mitigation ít rủi ro nhất có thể giảm tác động.
3. Thực hiện trong đúng quyền và scope.
4. Xác minh applied/effective state.
5. Quan sát expected signal cùng dữ liệu, capacity và traffic.
6. Quyết định giữ, dừng, đảo hoặc thêm thay đổi dựa trên bằng chứng.
7. Cập nhật change ledger và bàn giao residual work.

Khi không thể chờ vì thiệt hại đang lan, hãy tổ chức nhiều workstream **có dependency, owner và stop conditions**, không biến emergency thành nhiều lệnh không kiểm soát. Incident Command giữ một bức tranh chung; từng action owner chịu trách nhiệm thao tác; Data/Security/Service Owner xác nhận phần rủi ro của mình; Scribe bảo toàn bằng chứng.

**Một incident được xử lý tốt không phải là incident có nhiều bản sửa nhất hoặc ít bản sửa nhất. Đó là incident trong đó mỗi thay đổi được thực hiện có lý do, được đánh giá đúng thời điểm, và chuỗi hành động đưa dịch vụ cùng dữ liệu về trạng thái có thể xác minh.** Postmortem sau đó phải biến những gì đã học thành guardrail, telemetry, quyền được ủy quyền trước, change ledger và diễn tập giúp ca trực tiếp theo quyết định nhanh hơn với ít bất định hơn.
