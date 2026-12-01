# Ngăn vòng lặp giữa tự động khắc phục và cảnh báo

Tự động khắc phục giúp giảm thời gian phản ứng với những lỗi đã hiểu rõ, nhưng một automation thiếu kiểm soát có thể tạo ra chính những cảnh báo khiến nó chạy lại. Ví dụ, alert phát hiện worker không khỏe và gọi automation restart worker; quá trình restart làm health check thất bại trong vài phút, alert tiếp tục firing và notification được gửi lại; automation lại khởi động thêm worker hoặc restart lần nữa. Hệ thống có thể rơi vào vòng lặp, làm gián đoạn kéo dài, tăng tải và tạo một cơn bão cảnh báo.

Trong DEVOPS_ALERTING_STRATEGY, automation phải được thiết kế như một phần của đường truyền cảnh báo và quy trình incident. Bài học này hướng dẫn cách nhận diện vòng lặp phản hồi, giới hạn số lần thực thi, chống chạy trùng, xác minh điều kiện trước và sau hành động, dùng cooldown đúng chỗ, ngắt automation khi hành động không hiệu quả và chuyển sang người trực. Mục tiêu là để tự động khắc phục giảm tác động mà không che giấu sự cố hoặc tự khuếch đại nó.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Mô tả vòng lặp giữa alert, notification, automation, thay đổi hệ thống và alert mới.
- Phân biệt notification lặp với một lần thực thi remediation lặp hoặc song song.
- Thiết kế state machine cho một remediation có trạng thái và kết quả rõ ràng.
- Dùng idempotency key, deduplication, lock/lease và giới hạn concurrency để chống chạy trùng.
- Đặt cooldown, retry budget và circuit breaker cho automation.
- Kiểm tra precondition, blast radius, quyền thực thi, success criteria và stop condition.
- Giữ alert và telemetry quan sát được trong khi tránh gửi notification không cần thiết.
- Chuyển cấp cho người trực khi remediation thất bại, lặp lại hoặc làm tác động xấu hơn.
- Kiểm thử vòng lặp bằng fault injection và các tình huống automation thất bại.

## 1. Vòng lặp giữa tự động khắc phục và cảnh báo

### Luồng cơ bản

Một quy trình thường có các thành phần:

1. Metric hoặc event cho thấy một điều kiện bất thường.
2. Alert rule chuyển sang Pending/Firing.
3. Alertmanager hoặc nền tảng incident gửi notification hay webhook.
4. Automation nhận sự kiện và thực hiện hành động như restart, scale, failover hoặc rollback.
5. Hành động tạo ra thay đổi mới trong hệ thống và telemetry.
6. Alert rule được đánh giá lại; notification có thể tiếp tục hoặc một alert khác có thể firing.

Nếu automation không biết hành động trước đó đã bắt đầu hoặc hoàn tất, mỗi notification có thể tạo thêm một lần remediation. Hành động mới có thể làm dịch vụ xấu hơn, tạo thêm alert và kích hoạt thêm automation.

### Ví dụ vòng lặp restart

~~~mermaid
flowchart TD
    A[Worker health alert fires] --> B[Webhook starts restart automation]
    B --> C[Worker restarts and health check fails temporarily]
    C --> D[Alert remains firing or repeats]
    D --> E[Another webhook starts a second restart]
    E --> F[Capacity drops and queue backlog grows]
    F --> G[More alerts fire]
    G --> B
    C --> H[Service recovery is delayed]
~~~

Vấn đề không nằm ở việc restart luôn sai. Vấn đề là hệ thống không phân biệt một remediation đang chạy với một incident mới, không có giới hạn số lần hành động và không kiểm tra xem lần restart trước có giúp ích hay không.

### Những kiểu vòng lặp thường gặp

| Kiểu vòng lặp | Cách nó hình thành | Hậu quả |
|---|---|---|
| Notification → action lặp | Mỗi notification repeat tạo một job remediation mới | Restart hoặc failover lặp lại |
| Action → alert phụ → action mới | Hành động tạo triệu chứng tạm thời và alert phụ cũng kích hoạt automation | Nhiều automation cùng can thiệp |
| Scale lên/xuống dao động | Rule scale phản ứng với metric trễ; hành động làm metric vượt ngược ngưỡng | Autoscaling oscillation, capacity thay đổi liên tục |
| Retry khuếch đại lỗi | Automation retry ngay khi dependency đang lỗi | Tăng tải vào dependency đã quá tải |
| Rollback/roll-forward luân phiên | Hai automation hoặc hai rule có quyết định trái ngược | Phiên bản thay đổi liên tục |
| Circuit breaker đóng/mở liên tục | Health signal dao động quanh ngưỡng và automation liên tục đổi trạng thái | Request bị chặn/mở lại theo chu kỳ |
| Alert suppression che sự cố | Automation tạo silence rộng hoặc kéo dài | Sự cố mới không được page |

## 2. Phân biệt ba vấn đề khác nhau

Không phải mọi notification lặp đều đồng nghĩa automation bị lặp. Cần xác định vòng lặp nằm ở đâu:

| Vấn đề | Biểu hiện | Cách kiểm tra |
|---|---|---|
| Notification storm | Một alert hoặc nhiều alert gửi quá nhiều notification | Alertmanager group, repeat interval, receiver logs và notification count |
| Duplicate execution | Cùng một remediation được khởi chạy nhiều lần cho cùng incident/target | Automation job ID, idempotency key, lock và audit log |
| Remediation feedback loop | Hành động tạo alert mới hoặc làm điều kiện cũ tiếp tục firing, dẫn đến hành động tiếp theo | Correlation giữa alert timeline, action timeline, metric và deployment/event |

Một alert có thể vẫn firing trong lúc remediation chạy; điều đó không tự động có nghĩa phải chạy remediation lần nữa. Ngược lại, notification có thể được deduplicated đúng nhưng một automation khác vẫn chạy cùng hành động qua một webhook độc lập. Cần quan sát cả alert delivery lẫn execution history.

## 3. Thiết kế remediation thành một state machine

### Không thực thi trực tiếp mỗi lần nhận webhook

Webhook nên tạo hoặc cập nhật một remediation request có định danh. Worker xử lý request theo trạng thái, thay vì chạy lệnh ngay khi nhận mỗi sự kiện.

Các trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Chuyển tiếp hợp lệ |
|---|---|---|
| RECEIVED | Đã nhận alert event | DEDUPLICATING |
| DEDUPLICATING | Kiểm tra incident/action đã tồn tại chưa | CLAIMED hoặc IGNORED_DUPLICATE |
| CLAIMED | Đã giữ quyền xử lý target | VALIDATING |
| VALIDATING | Kiểm tra precondition và phạm vi | RUNNING hoặc REJECTED |
| RUNNING | Hành động đang thực thi | VERIFYING hoặc FAILED |
| VERIFYING | Đang đo kết quả sau hành động | SUCCEEDED, FAILED hoặc ESCALATED |
| SUCCEEDED | Kết quả đạt success criteria | COOLDOWN / CLOSED |
| FAILED | Hành động lỗi hoặc không đạt điều kiện | RETRY_ALLOWED hoặc ESCALATED |
| ESCALATED | Đã chuyển cho người trực | Chờ người xử lý |
| COOLDOWN | Chặn chạy lại hành động giống nhau trong thời gian quy định | CLOSED hoặc tạo request mới sau khi hết hạn |

Không cho phép mọi trạng thái chuyển ngược tùy ý. Ví dụ, request đã SUCCEEDED không nên tự chuyển về RUNNING chỉ vì Alertmanager gửi repeat notification cho cùng incident. Một lần chạy mới phải có incident/generation mới hoặc quyết định được người có thẩm quyền ghi nhận.

### Ví dụ luồng có kiểm soát

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> DEDUPLICATING
    DEDUPLICATING --> IGNORED_DUPLICATE
    DEDUPLICATING --> CLAIMED
    CLAIMED --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> RUNNING
    RUNNING --> VERIFYING
    RUNNING --> FAILED
    VERIFYING --> SUCCEEDED
    VERIFYING --> FAILED
    FAILED --> RETRY_ALLOWED
    FAILED --> ESCALATED
    RETRY_ALLOWED --> CLAIMED
    SUCCEEDED --> COOLDOWN
    COOLDOWN --> [*]
    ESCALATED --> [*]
    REJECTED --> [*]
    IGNORED_DUPLICATE --> [*]
~~~

Lưu trạng thái ở nơi bền vững để worker restart hoặc queue redelivery không làm mất thông tin. Mỗi lần chuyển trạng thái nên ghi timestamp, actor, reason và correlation ID.

## 4. Chống chạy trùng bằng deduplication và idempotency

### Chọn khóa idempotency ổn định

Automation cần nhận biết nhiều webhook có thể cùng mô tả một incident. Một khóa có thể được tạo từ:

- Incident ID hoặc alert fingerprint/group key ổn định.
- Tên remediation/action.
- Target cụ thể như service, cluster, region hoặc workload.
- Generation/version của incident nếu hệ thống hỗ trợ.

Ví dụ dạng khóa:

~~~text
incident=INC-2048|action=restart-worker|service=orders|region=ap-southeast-1
~~~

Không đưa timestamp notification hoặc giá trị metric thay đổi liên tục vào khóa deduplication; làm vậy sẽ biến mỗi repeat notification thành một action mới. Đồng thời, không dùng một khóa quá rộng khiến incident mới trong tương lai bị chặn nhầm. Khi một incident cũ đã đóng và một incident mới xuất hiện, cần generation hoặc incident ID mới.

### Idempotency ở cả orchestration và thao tác đích

Deduplication ở webhook chỉ là lớp đầu tiên. Action nên an toàn khi được gọi lại:

- Nếu workload đã ở trạng thái mong muốn, không thực hiện thay đổi lần nữa.
- Nếu restart đang chạy, trả về trạng thái IN_PROGRESS thay vì khởi động thêm restart.
- Nếu replica đã đủ khỏe, không tiếp tục scale lên.
- Nếu rollback đã hoàn tất, xác nhận trạng thái hiện tại trước khi chạy lại.
- Nếu thao tác không thể idempotent, dùng execution record và lock để ngăn gọi lặp.

Ví dụ, “đảm bảo deployment có ít nhất 4 replica khỏe” thường an toàn hơn “mỗi alert tăng thêm 1 replica”. Hành động đầu tiên mô tả trạng thái đích; hành động thứ hai có thể tăng vô hạn khi notification lặp.

### Dùng lock hoặc lease cho mỗi target

Khi nhiều worker nhận cùng incident, cần một cơ chế claim nguyên tử. Lock/lease nên:

- Có phạm vi rõ, ví dụ một service/region/action.
- Có thời hạn để tự giải phóng nếu worker chết.
- Có owner/execution ID để xác định ai đang giữ.
- Có fencing token hoặc version để worker cũ không ghi đè trạng thái mới sau khi lease hết hạn.
- Được gia hạn khi action vẫn chạy và có timeout tối đa.

Không giữ lock vô thời hạn. Không chỉ dựa vào một biến trong bộ nhớ của process vì nhiều worker hoặc nhiều instance có thể chạy song song.

## 5. Đặt cooldown đúng chỗ

### Cooldown giới hạn hành động, không làm alert biến mất

Cooldown là khoảng thời gian sau một action mà cùng action/target không được tự động chạy lại. Nó giúp tránh restart liên tục hoặc scale dao động. Cooldown cần được gắn với loại action và target, không nên dùng một thời gian chung cho mọi remediation.

Ví dụ:

- Restart worker: chờ thời gian khởi động và xác minh readiness trước khi cho phép restart tiếp.
- Scale consumer: chờ autoscaler và workload ổn định trước khi ra quyết định tiếp theo.
- Failover region: không tự động failback ngay khi metric vừa cải thiện.

Cooldown không được chặn việc đánh giá alert, ghi nhận tác động hoặc gửi page khi sự cố vẫn nghiêm trọng. Nếu action đang cooldown nhưng SLO tiếp tục xấu đi, hệ thống phải chuyển cấp cho người trực thay vì im lặng.

### Chọn thời lượng dựa trên thời gian hội tụ

Cooldown nên đủ dài để:

- Action hoàn tất.
- Hệ thống có thời gian khởi động và warm-up.
- Metrics và health check phản ánh trạng thái sau hành động.
- Hết độ trễ scrape, evaluation và notification cần thiết.

Nếu cooldown quá ngắn, automation có thể chạy lại trước khi biết action trước có hiệu quả không. Nếu quá dài, nó có thể chặn một lần can thiệp cần thiết trong incident mới. Dùng action timeout, verification window và incident identity để xác định phạm vi.

### Không dùng cooldown thay cho deduplication

Cooldown chỉ giới hạn tần suất theo thời gian. Deduplication ngăn cùng một event/action được thực thi nhiều lần. Một webhook lặp trong lúc action đang chạy cần bị nhận diện là duplicate ngay, không phải chờ cooldown bắt đầu sau khi action hoàn tất.

## 6. Giới hạn retry và thêm backoff

### Retry chỉ dành cho lỗi có khả năng tạm thời

Không phải mọi action thất bại đều nên retry. Phân loại:

- Lỗi tạm thời như API orchestration timeout hoặc lỗi mạng ngắn: có thể retry có giới hạn.
- Lỗi precondition như target không tồn tại hoặc quyền bị từ chối: dừng và báo lỗi.
- Lỗi nghiệp vụ hoặc dữ liệu: không retry mù quáng.
- Dependency đang quá tải: retry có thể làm tình hình xấu hơn; cần backoff hoặc mở circuit breaker.
- Action đã chạy nhưng kết quả không rõ: kiểm tra trạng thái đích trước khi gửi lại để tránh thực hiện trùng.

### Exponential backoff và jitter

Một chính sách retry có thể tăng khoảng chờ theo cấp số nhân và thêm jitter để nhiều worker không retry cùng lúc.

~~~text
delay(n) = min(max_delay, base_delay × 2^n) + random_jitter
~~~

Ví dụ minh họa: thử lại sau khoảng 5 giây, 10 giây, 20 giây, tối đa 60 giây; chỉ tối đa 3 lần và phải kiểm tra lại precondition trước mỗi lần. Con số thật phải theo loại action và response target.

### Có retry budget

Giới hạn tổng số lần thử theo incident, target và khoảng thời gian. Khi hết retry budget:

1. Đánh dấu remediation FAILED hoặc EXHAUSTED.
2. Ghi lỗi cuối cùng và các lần thử.
3. Ngừng tự động thực thi.
4. Gửi page/escalation tới owner.
5. Đưa ra bước tiếp theo hoặc runbook thủ công.

Không retry vô hạn vì mỗi lần thử có thể làm tăng tải, tạo thêm alert hoặc gây mất ổn định.

## 7. Kiểm tra precondition trước khi hành động

Automation chỉ nên chạy khi điều kiện phù hợp đã được xác minh. Một precondition có thể gồm:

- Alert đúng service, environment, region và severity.
- Alert còn firing hoặc incident còn mở.
- Dữ liệu telemetry mới và không có dấu hiệu scrape/query failure.
- Target nằm trong allowlist của remediation.
- Không có maintenance hoặc change đang làm hành động trở nên nguy hiểm.
- Không có action cùng loại đang chạy cho target.
- Capacity và dependency đủ khả năng chịu tác động.
- Người gọi có quyền và action nằm trong phạm vi đã phê duyệt.
- Có incident ID, owner và runbook hợp lệ.

Nếu precondition không đạt, không được “thử xem có chạy được không”. Ghi REJECTED hoặc ESCALATED cùng lý do để người trực biết automation đã không thực hiện hành động.

### Ví dụ precondition cho restart

~~~yaml
preconditions:
  alert_state: firing
  environment: production
  allowed_services:
    - orders-worker
  allowed_regions:
    - ap-southeast-1
  telemetry_freshness_seconds_max: 120
  require_owner: true
  deny_if:
    - maintenance_window_without_approval
    - restart_action_already_running
    - dependency_health_critical
    - target_not_in_allowlist
~~~

Đây là cấu hình chính sách minh họa, không phải schema của một công cụ cụ thể. Cần triển khai kiểm tra bằng dữ liệu đáng tin và quyền tối thiểu.

## 8. Xác minh sau hành động trước khi kết luận thành công

### Action exit code không phải bằng chứng phục hồi

Một lệnh restart trả exit code 0 chỉ chứng minh yêu cầu restart được chấp nhận. Nó không chứng minh:

- Pod hoặc process đã sẵn sàng.
- Request của người dùng đã thành công.
- Queue backlog đang giảm.
- Dependency đã phục hồi.
- SLO không còn bị đe dọa.

Sau action, chuyển sang VERIFYING và đánh giá các điều kiện đã định nghĩa trước:

- Readiness và health check ổn định.
- SLI liên quan cải thiện qua một cửa sổ đủ dài.
- Error ratio, latency và saturation trở về vùng chấp nhận.
- Completion rate vượt arrival rate nếu đang xử lý backlog.
- Không có lỗi dữ liệu, duplicate transaction hoặc DLQ bất thường.
- Alert gốc đã resolved hoặc tác động đã giảm theo tiêu chí.

### Không yêu cầu alert phải resolved ngay sau action

Một số alert có thời gian xác nhận, query window hoặc recovery threshold nên vẫn firing một thời gian sau khi dịch vụ bắt đầu phục hồi. Automation không nên restart lại chỉ vì alert chưa resolve trong vài phút đầu. Hãy dùng verification window tương ứng với semantics của SLI và rule.

Ngược lại, nếu metric xấu hơn hoặc blast radius tăng trong khi action đang chạy, không chờ hết verification window để chuyển cấp. Quy tắc escalation cần độc lập với cooldown của remediation.

### Đặt success criteria và stop condition

Ví dụ với restart worker:

| Loại | Điều kiện |
|---|---|
| Precondition | Consumer có backlog; worker target thuộc allowlist; dependency không quá tải |
| Action | Restart một worker instance theo từng bước |
| Success | Worker ready; completion rate tăng; queue age bắt đầu giảm; error rate không tăng |
| Stop | Error rate tăng, số worker khỏe giảm dưới quorum, dependency quá tải hoặc action timeout |
| Escalate | Một lần restart không cải thiện hoặc hết retry budget |

Chọn chỉ số phản ánh kết quả người dùng hoặc công việc hoàn tất. CPU giảm sau restart không đủ để kết luận queue đã phục hồi.

## 9. Ngăn automation tự kích hoạt bởi alert do chính nó tạo ra

### Gắn correlation và action context

Mỗi remediation nên có:

- Incident ID hoặc correlation ID.
- Execution ID riêng.
- Action name và target.
- Thời điểm bắt đầu/kết thúc.
- Actor/service account thực thi.
- Kết quả và trạng thái verification.
- Change/event marker để truy vết telemetry liên quan.

Các thông tin này nên nằm trong event, annotation hoặc audit record. Tránh thêm timestamp hoặc execution ID thay đổi liên tục vào labels dùng để xác định fingerprint của alert; labels động có thể tạo thêm alert instance và làm deduplication thất bại.

### Nhận diện triệu chứng do action dự kiến tạo ra

Một restart có thể tạo alert instance restart hoặc readiness failure trong khoảng warm-up. Có thể dùng event context để phân biệt triệu chứng dự kiến với sự cố mới, nhưng cần giới hạn theo:

- Target chính xác đang được action.
- Loại alert cụ thể đã biết.
- Thời gian action và verification window.
- Điều kiện sức khỏe tối đa có thể chấp nhận.

Nếu readiness không phục hồi trong thời hạn, error ratio tăng hoặc vùng khác bị ảnh hưởng, alert phải được xử lý như sự cố thật. Không dùng nhãn “automation đang chạy” để miễn trừ mọi alert của service.

### Dùng inhibition hoặc silence một cách hẹp

Inhibition phù hợp khi alert nguồn đang firing và một alert phụ là triệu chứng đã biết của cùng sự cố. Silence phù hợp với ngoại lệ có thời hạn và matcher cụ thể. Cả hai không nên được dùng để che alert gốc hoặc tất cả cảnh báo của dịch vụ trong lúc automation chạy.

Nếu cần suppress một alert phụ trong cửa sổ restart:

- Chỉ match alert phụ và target đang restart.
- Đặt thời hạn ngắn, gắn owner và action/incident ID.
- Không match data integrity, security hoặc alert độc lập quan trọng.
- Đảm bảo alert vẫn hiển thị và được đánh giá.
- Tự hết hạn hoặc expire sớm khi action kết thúc.
- Có alert theo dõi silence sắp hết hạn hoặc tồn tại quá lâu.

Không tạo silence mới mỗi lần webhook lặp. Việc tạo silence cũng cần idempotency và audit.

## 10. Bảo vệ automation bằng circuit breaker riêng

### Circuit breaker của automation

Automation cần một cơ chế tự ngắt khi nó liên tục thất bại hoặc làm hệ thống xấu hơn. Ví dụ, sau ba lần remediation cùng loại thất bại trong một cửa sổ, breaker chuyển OPEN:

- Không nhận thêm action tự động cho target đó.
- Ghi trạng thái breaker và lý do.
- Vẫn cho phép alert và page tới người trực.
- Yêu cầu người có thẩm quyền kiểm tra trước khi reset.

Trạng thái tham khảo:

| Trạng thái | Hành vi |
|---|---|
| CLOSED | Cho phép action khi precondition đạt |
| OPEN | Chặn action tự động mới; chuyển cấp cho người trực |
| HALF_OPEN | Cho phép một lần thử có kiểm soát sau khi owner xác nhận |

Circuit breaker này bảo vệ khỏi automation lặp, khác với circuit breaker trong ứng dụng dùng để bảo vệ dependency. Không để automation tự đóng breaker chỉ vì metric ngắn hạn trở lại bình thường.

### Giới hạn tốc độ và phạm vi

Đặt giới hạn:

- Số action tối đa trên một service trong một cửa sổ.
- Số target được can thiệp đồng thời.
- Số region được failover trong một lần.
- Số worker được restart theo batch.
- Tổng thời gian automation được phép chạy.
- Số lần retry cho mỗi incident.

Với cluster nhiều node, ưu tiên rolling action từng nhóm nhỏ và kiểm tra health sau mỗi nhóm. Không restart tất cả instance cùng lúc chỉ vì cùng một alert firing.

## 11. Tránh dao động giữa hai automation đối nghịch

Hai rule có thể đưa ra hành động ngược nhau. Ví dụ:

- Automation A scale out khi CPU cao.
- Automation B scale in khi chi phí hoặc replica count vượt ngưỡng.
- Cả hai dùng metric trễ và không biết action của nhau.

Kết quả là số replica dao động, cache liên tục warm/cold hoặc traffic bị chuyển qua lại giữa các vùng.

Để tránh:

1. Xác định một controller có thẩm quyền cho mỗi loại trạng thái đích.
2. Dùng desired state và reconciliation thay vì action tăng/giảm từng bước theo notification.
3. Dùng hysteresis: ngưỡng scale out và scale in khác nhau.
4. Thêm stabilization window và cooldown theo hướng thay đổi.
5. Giới hạn tốc độ thay đổi mỗi lần.
6. Kiểm tra action đang chạy và change window trước khi ra quyết định mới.
7. Ghi lý do và correlation ID cho mọi thay đổi.

Nếu autoscaler đã quản lý replica count, alert webhook không nên tự thực hiện một logic scale khác cạnh tranh với autoscaler. Alert có thể phát hiện autoscaler không đáp ứng hoặc yêu cầu người trực xem xét.

## 12. Ví dụ cấu hình chính sách remediation có giới hạn

YAML sau mô tả chính sách tham khảo; đây không phải schema trực tiếp của Alertmanager, Kubernetes hay một sản phẩm orchestration cụ thể.

~~~yaml
remediation_policy:
  name: restart-stuck-order-worker
  service: orders-worker
  enabled: true

  trigger:
    alertname: OrderWorkerNoProgress
    severity: page
    require_active_incident: true

  deduplication:
    key_fields:
      - incident_id
      - action_name
      - service
      - region
    ignore_repeat_notifications: true

  concurrency:
    lock_scope: service_region_action
    lease_seconds: 180
    max_parallel_targets: 1

  preconditions:
    require_fresh_telemetry: true
    require_target_allowlist: true
    deny_during_unapproved_maintenance: true
    deny_if_dependency_critical: true

  action:
    type: restart_one_worker
    timeout_seconds: 90
    max_attempts_per_incident: 1

  verification:
    wait_seconds: 120
    require_worker_ready: true
    require_completion_progress: true
    require_queue_age_decreasing: true

  cooldown:
    seconds: 600
    scope: service_region_action

  circuit_breaker:
    failures_to_open: 2
    window_seconds: 1800
    require_manual_reset: true

  on_failure:
    state: escalated
    notify:
      - primary_oncall
      - service_owner
    stop_automatic_retries: true
~~~

Các giá trị như timeout, cooldown và retry count chỉ là ví dụ. Hãy chọn theo thời gian khởi động, chu kỳ metric, response target và rủi ro của action. Với hành động nguy hiểm hoặc không thể đảo ngược, cần phê duyệt thủ công và kiểm tra bổ sung.

## 13. Ví dụ thực tế: automation restart worker

Giả sử alert OrderWorkerNoProgress firing vì queue có message ready nhưng không có completion trong 10 phút.

### Thiết kế chưa an toàn

1. Alertmanager gửi webhook mỗi khi notification được lặp.
2. Webhook chạy lệnh restart deployment ngay lập tức.
3. Restart làm consumer tạm ngừng và queue age tăng.
4. Alert tiếp tục firing và notification mới tới.
5. Webhook tạo thêm restart trong khi rollout trước chưa hoàn tất.
6. Tất cả worker có thể bị restart liên tục, làm backlog tăng.

### Thiết kế có kiểm soát

1. Webhook tạo remediation request gắn với incident ID và action key.
2. Orchestrator deduplicate request và claim lock cho service/region/action.
3. Kiểm tra queue còn message, telemetry mới, dependency khỏe và target nằm trong allowlist.
4. Restart một worker theo rolling policy, không restart toàn bộ consumer group.
5. Chuyển request sang VERIFYING và chờ worker readiness.
6. Kiểm tra completion rate, oldest age, retry và dependency load.
7. Nếu progress tăng và queue age giảm, đánh dấu SUCCEEDED và bắt đầu cooldown.
8. Nếu không cải thiện, dừng tự động retry và page service owner/primary on-call.
9. Alert gốc tiếp tục được đánh giá; notification có thể được group/deduplicate nhưng không bị silence rộng.

### Kết quả cần ghi

~~~text
Incident: INC-2048
Action: restart-one-order-worker
Target: orders-worker / ap-southeast-1 / worker-07
Execution: REM-8821
State: FAILED -> ESCALATED
Attempts: 1 of 1
Reason: worker became ready, but completion rate remained zero
Evidence: dependency database timeout continues
Next: stop automated restarts; page Database and Commerce on-call
~~~

Kết quả cho thấy process đã ready nhưng công việc chưa tiến triển. Automation không được coi exit code thành công là remediation thành công.

## 14. Quan sát và kiểm toán vòng đời automation

Để tìm vòng lặp, lưu và theo dõi:

- Số webhook nhận được theo alert/incident.
- Số request bị deduplicated.
- Số action bắt đầu, hoàn tất, thất bại và bị từ chối bởi precondition.
- Số lần retry và số lần breaker mở.
- Số action chạy đồng thời trên cùng target.
- Thời gian từ alert firing đến action start và verification result.
- Tỷ lệ action thành công có cải thiện SLI thực sự.
- Số alert mới xuất hiện trong verification window.
- Số lần silence/inhibition được tạo bởi automation và thời gian tồn tại.
- Số incident phải chuyển sang người trực sau remediation.

Mỗi execution log nên có incident ID, execution ID, action, target, actor, trạng thái, timestamp, kết quả và lý do. Không ghi secret, token hoặc dữ liệu người dùng nhạy cảm vào log.

### Phát hiện dấu hiệu feedback loop

Các dấu hiệu cần điều tra:

- Cùng action chạy lặp nhiều lần trong một incident.
- Action start xảy ra ngay sau repeat notification.
- Một action tạo ra alert cùng service trong vài giây/phút.
- Số lần restart tăng trong khi readiness hoặc completion không cải thiện.
- Metric dao động theo chu kỳ giống với lịch automation.
- Hai automation ghi thay đổi đối nghịch trên cùng target.
- Notification giảm nhưng alert gốc vẫn firing hoặc SLO tiếp tục xấu.

Đối chiếu timeline alert, automation, deployment và metric để xác định quan hệ nhân quả. Đừng chỉ dựa trên việc hai sự kiện xảy ra gần nhau.

## 15. Kiểm thử chống vòng lặp

Trước khi bật remediation tự động trong production, kiểm thử:

| Kịch bản | Cách mô phỏng | Kết quả mong đợi |
|---|---|---|
| Repeat notification | Gửi nhiều webhook cho cùng incident/action | Chỉ một execution được claim |
| Hai worker cùng nhận | Gửi đồng thời cùng idempotency key | Lock chỉ cho một worker thực thi |
| Worker orchestration restart | Khởi động lại automation khi action đang chạy | Trạng thái được khôi phục; không chạy action lần hai |
| Action timeout nhưng đã thành công ở target | Làm mất response sau khi target đổi trạng thái | Kiểm tra desired state trước khi retry |
| Action không cải thiện SLI | Restart thành công nhưng completion vẫn bằng 0 | Dừng retry và escalate |
| Action tạo alert phụ | Readiness alert xuất hiện trong warm-up | Không kích hoạt remediation khác ngoài policy |
| Sự cố nặng hơn | Error ratio hoặc blast radius tăng trong cooldown | Alert vẫn page; escalation không bị cooldown chặn |
| Dependency quá tải | Làm dependency trả timeout trong test | Retry có backoff hoặc breaker mở |
| Hai automation đối nghịch | Kích hoạt scale out và scale in cùng lúc | Một controller/lock quyết định; không dao động |
| Silence bị tạo lặp | Gửi webhook nhiều lần khi action chạy | Một silence có scope/time hợp lệ; có audit |
| Silence hết hạn | Để action window kết thúc | Alert và notification tiếp tục theo policy |
| Retry budget cạn | Làm action thất bại đủ số lần | Automation dừng và chuyển cấp |
| Target ngoài allowlist | Gửi event cho service không được phép | Action bị từ chối và có audit record |
| Telemetry stale | Làm sample cũ hoặc mất scrape | Precondition từ chối action nguy hiểm |

Thực hiện trong môi trường test hoặc game day được phê duyệt. Không cố tình tạo vòng lặp hoặc restart diện rộng trên production để thử policy.

## 16. Quy trình vận hành khi phát hiện vòng lặp

Khi nghi ngờ automation đang tự khuếch đại cảnh báo:

1. Xác định incident, alert fingerprint/group và các execution liên quan.
2. Dừng hoặc disable đúng automation/action gây lặp theo quyền được phê duyệt.
3. Giữ alert và telemetry hoạt động để nhìn thấy tình trạng thực.
4. Kiểm tra action nào đã chạy, target nào bị thay đổi và có action song song không.
5. Xác minh sức khỏe dịch vụ, user impact, queue/backlog và dependency.
6. Khôi phục trạng thái an toàn bằng playbook có kiểm soát; không tự động đảo ngược nếu chưa hiểu tác động.
7. Chuyển incident cho người trực hoặc incident commander.
8. Ghi timeline, execution ID, retry, lock và các notification liên quan.
9. Chỉ bật lại automation sau khi sửa nguyên nhân, thử nghiệm deduplication và xác minh giới hạn action.

Nếu cần ngăn một action nguy hiểm, có thể mở circuit breaker của automation. Không tắt toàn bộ hệ thống cảnh báo để chặn vòng lặp; điều đó có thể làm mất tín hiệu của sự cố thật.

## 17. Checklist thiết kế remediation an toàn

- [ ] Mỗi remediation có owner, mục tiêu, target và runbook rõ ràng.
- [ ] Trigger gắn với alert có ý nghĩa và incident identity ổn định.
- [ ] Có idempotency key và deduplication cho repeat notification.
- [ ] Có lock/lease để tránh chạy song song trên cùng target.
- [ ] Có precondition và allowlist trước khi thay đổi hệ thống.
- [ ] Action có timeout, concurrency limit và blast radius giới hạn.
- [ ] Có success criteria và verification window dựa trên SLI.
- [ ] Retry có backoff, jitter, giới hạn và retry budget.
- [ ] Có cooldown theo action/target; cooldown không chặn alert/escalation.
- [ ] Có circuit breaker cho automation và quy trình reset có kiểm soát.
- [ ] Inhibition/silence chỉ áp dụng hẹp, có thời hạn và audit.
- [ ] Alert gốc và telemetry vẫn được quan sát trong khi remediation chạy.
- [ ] Có đường chuyển cấp khi action thất bại hoặc làm tình hình xấu hơn.
- [ ] Có audit log và correlation giữa alert, incident, action và deployment.
- [ ] Đã kiểm thử duplicate, concurrency, timeout, stale telemetry và action không hiệu quả.

## 18. Bài tập thực hành

Một alert DatabaseConnectionSaturated kích hoạt automation restart một nhóm API worker. Sau mỗi lần restart, readiness thất bại trong 90 giây, alert vẫn firing và webhook được gửi lại. Sau ba lần restart, số worker khỏe giảm, request timeout tăng và database tiếp tục quá tải.

Hãy thiết kế lại quy trình:

1. Vẽ timeline alert, notification, execution và metric để chỉ ra vòng lặp.
2. Chọn idempotency key cho incident, action và target.
3. Định nghĩa state machine cùng lock/lease để ngăn hai execution song song.
4. Viết precondition kiểm tra database health, worker state và telemetry freshness.
5. Đặt timeout, verification window, cooldown và retry budget.
6. Định nghĩa success criteria dựa trên request success, connection saturation và worker readiness.
7. Xác định điều kiện mở circuit breaker và chuyển cấp cho người trực.
8. Quyết định alert phụ nào có thể inhibition trong warm-up và alert nào phải luôn được gửi.
9. Lập test case cho repeat notification, action timeout và tình huống SLI xấu hơn.

Sau khi hoàn thành, nhờ một người khác rà soát xem một repeat notification có thể tạo action mới không, và liệu cooldown có vô tình chặn page khi sự cố nghiêm trọng hơn không. Nếu không thể trả lời rõ hai câu hỏi này, policy chưa đủ an toàn.

Tự động khắc phục chỉ an toàn khi hệ thống biết action nào đang chạy, action đó có hiệu quả hay không và khi nào phải dừng. Deduplication, idempotency, lock, cooldown và retry budget ngăn thực thi lặp; verification và escalation bảo đảm người trực vẫn nhìn thấy sự cố thật. Thiết kế các cơ chế này cùng alert rule giúp automation giảm thời gian phục hồi thay vì tạo thêm một vòng lặp gây bão cảnh báo.
