# Đánh giá rủi ro của tác vụ tự động và khả năng dừng khẩn cấp

Tác vụ tự động giúp giảm thao tác lặp lại, phản ứng nhanh và vận hành nhất quán. Tuy nhiên, một automation có quyền rộng hoặc chạy theo lịch có thể lặp lại sai sót nhanh hơn con người: xóa nhầm tài nguyên, restart liên tục, gửi request vượt quota, triển khai phiên bản lỗi hoặc thay đổi đồng thời trên nhiều region. Khi automation gây tác động ngoài dự kiến, đội vận hành cần biết cách ngăn lần chạy tiếp theo, dừng hoặc đưa công việc đang chạy về trạng thái an toàn và xác minh hệ thống đã ngừng tác động.

Đánh giá rủi ro của tác vụ tự động phải xem cả hành động mà automation có thể thực hiện, quyền nó sở hữu, phạm vi ảnh hưởng, điều kiện kích hoạt, cách retry, khả năng đảo ngược và các dependency cần thiết. Khả năng dừng khẩn cấp (emergency stop hoặc kill switch) phải được thiết kế trước khi automation được đưa vào production, có người được quyền kích hoạt, hoạt động trong tình huống công cụ chính gặp sự cố và được kiểm thử định kỳ.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, automation là một phần của vận hành production. Service Owner cần chứng minh tác vụ tự động có owner, guardrail, telemetry, runbook, quyền tối thiểu và phương án dừng/khôi phục. Operational Readiness Review (ORR) cần xem bằng chứng về đánh giá rủi ro, kiểm thử failure mode, khả năng dừng cả trigger lẫn execution đang chạy và cách xác minh sau khi dừng. Một nút “Stop” trên giao diện chưa đủ nếu worker vẫn tiếp tục thực hiện lệnh đã nhận.

## 1. Phạm vi và vòng đời của một tác vụ tự động

Tác vụ tự động là một chương trình, workflow hoặc cơ chế điều khiển thực hiện hành động dựa trên lịch, sự kiện, trạng thái hệ thống hoặc quyết định của một quy tắc. Nó có thể chạy một lần, định kỳ hoặc liên tục.

### 1.1. Các loại automation thường gặp

| Loại | Ví dụ | Rủi ro điển hình |
|---|---|---|
| Scheduled job | Backup, cleanup, báo cáo, đồng bộ dữ liệu | Chạy sai giờ, chạy trùng, xử lý lượng dữ liệu quá lớn |
| Event-driven workflow | Xử lý message, webhook, event stream | Event trùng/lỗi thứ tự, retry storm, poison event |
| Auto-remediation | Restart pod, mở rộng replica, rotate credential | Vòng lặp remediation, che nguyên nhân, làm tăng tải |
| Deployment automation | CI/CD, canary, rollout, rollback | Phát hành diện rộng, thay đổi sai artifact hoặc config |
| Infrastructure automation | IaC apply, autoscaling, network policy | Thay đổi nhiều resource, drift, xung đột state |
| Data lifecycle task | Retention, archive, delete, migration | Mất dữ liệu, xóa nhầm scope, vi phạm retention |
| Vendor integration | Đồng bộ, thanh toán, gửi thông báo, gọi API ngoài | Vượt quota, side effect trùng, phụ thuộc vendor |
| Security automation | Chặn IP, khóa account, rotate key | Khóa nhầm người dùng, mất quyền truy cập vận hành |

### 1.2. Mô hình vòng đời

Một automation thường có các bước:

1. **Trigger:** lịch, event, metric, webhook hoặc thao tác của người dùng.
2. **Validation:** xác thực nguồn, dữ liệu đầu vào, scope và điều kiện chạy.
3. **Admission:** quyết định có cho phép bắt đầu hay phải trì hoãn/từ chối.
4. **Execution:** thực hiện một hoặc nhiều hành động.
5. **Retry/continuation:** thử lại, tiếp tục theo checkpoint hoặc chuyển sang nhánh khác.
6. **Completion:** ghi nhận kết quả và giải phóng tài nguyên.
7. **Verification:** kiểm tra trạng thái cuối và tác động lên dịch vụ.
8. **Audit:** lưu actor, input, decision, output, version và thời điểm.

Kill switch cần bao phủ vòng đời này. Chặn trigger mới nhưng không dừng execution đang chạy có thể không đủ; dừng worker nhưng scheduler vẫn phát job mới cũng không đủ.

### 1.3. Xác định ranh giới automation

Với mỗi tác vụ, ghi rõ:

- Tên, ID, phiên bản và repository/artifact nguồn.
- Service, environment, region, tenant và resource scope.
- Trigger và điều kiện kích hoạt.
- Các lệnh/API hoặc side effect có thể thực hiện.
- Danh tính và quyền mà tác vụ sử dụng.
- Dependency nội bộ và bên ngoài.
- Tần suất, concurrency, timeout và retry policy.
- Dữ liệu đầu vào/đầu ra và nơi lưu trạng thái.
- Owner, operator, approver và on-call.
- Cách pause, stop, resume, rollback và disable.

Nếu không xác định được automation nào có thể chạy và với quyền gì, tổ chức không thể đánh giá đầy đủ rủi ro hoặc bảo đảm dừng khẩn cấp.

## 2. Nhận diện rủi ro theo hành động và phạm vi ảnh hưởng

Đừng đánh giá automation chỉ dựa trên tên hoặc mục đích. Một job “cleanup” có thể xóa dữ liệu production; một workflow “self-healing” có thể restart toàn bộ service; một script “read-only” có thể truy cập và làm lộ dữ liệu nhạy cảm.

### 2.1. Phân loại hành động

| Nhóm hành động | Ví dụ | Mức cần chú ý |
|---|---|---|
| Read-only | Query trạng thái, tạo report, kiểm tra health | Quyền đọc, dữ liệu nhạy cảm, tải truy vấn |
| Reversible mutation | Scale trong giới hạn, thay đổi feature flag | Phạm vi, concurrency, điều kiện hoàn nguyên |
| Disruptive mutation | Restart, rollout, traffic shift, rotate credential | Availability, session, capacity, dependency |
| Destructive action | Delete resource/data, purge queue, revoke key | Khả năng khôi phục, backup, xác nhận scope |
| External side effect | Payment, email, webhook, vendor API | Idempotency, duplicate, contract và reconciliation |
| Security-sensitive action | Disable account, change policy, block network | Khóa nhầm quyền, mất đường truy cập, audit |

Một automation có thể kết hợp nhiều loại hành động. Đánh giá theo hành động có rủi ro cao nhất và theo chuỗi side effect mà nó có thể tạo ra.

### 2.2. Xác định blast radius

Blast radius là phạm vi tối đa có thể bị ảnh hưởng nếu automation chạy sai hoặc mất kiểm soát. Xem xét:

- Một resource hay toàn namespace/account?
- Một instance hay toàn bộ replica?
- Một tenant hay tất cả tenant?
- Một region hay nhiều region?
- Một queue/partition hay toàn bộ pipeline?
- Một bản ghi hay hàng triệu bản ghi?
- Một service hay các dependency dùng chung?
- Một lần chạy hay tất cả lần chạy định kỳ tiếp theo?

Giới hạn blast radius bằng allowlist, selector hẹp, batch size, concurrency cap, tenant quota, region scope và approval theo mức tác động. Không dùng wildcard nếu tác vụ chỉ cần một tập resource cụ thể.

### 2.3. Phân biệt tần suất và quy mô tích lũy

Một thao tác nhỏ có thể trở thành rủi ro lớn khi chạy thường xuyên. Ví dụ, mỗi lần cleanup xóa 100 bản ghi có vẻ an toàn, nhưng nếu điều kiện lọc sai và chạy mỗi phút, dữ liệu có thể bị xóa liên tục trước khi phát hiện.

Đánh giá:

- Số lần chạy trong một giờ/ngày.
- Số resource hoặc record tối đa mỗi lần.
- Tổng lượng thay đổi tối đa trong cửa sổ thời gian.
- Tốc độ tạo side effect bên ngoài.
- Thời gian phát hiện và thời gian cần để dừng.
- Số execution có thể đồng thời.

## 3. Viết risk statement cho automation

Mô tả rủi ro theo nguyên nhân, sự kiện và tác động để tránh các nhận xét chung như “automation nguy hiểm” hoặc “cần có kill switch”.

### 3.1. Cấu trúc cause-event-impact

~~~text
Do [điều kiện, lỗi thiết kế hoặc giới hạn kiểm soát],
automation có thể [hành động/sự kiện không mong muốn],
dẫn đến [tác động đối với người dùng, dữ liệu hoặc vận hành].
~~~

Ví dụ:

“Do auto-remediation dùng metric có độ trễ và không giới hạn số lần restart, khi dependency chậm automation có thể restart liên tục các pod checkout, làm giảm capacity và khiến error rate tăng trên toàn service.”

Ví dụ khác:

“Do cleanup job dùng selector theo nhãn có thể thay đổi và không có bước dry-run/approval, job có thể xóa nhầm resource còn đang phục vụ production, dẫn đến gián đoạn và mất dữ liệu cấu hình.”

### 3.2. Ghi rõ điều kiện và hậu quả

Một risk statement nên trả lời:

- Trigger nào có thể kích hoạt hành động sai?
- Input hoặc telemetry nào có thể sai, stale hoặc bị giả mạo?
- Quyền nào cho phép automation thực hiện tác động?
- Có thể xảy ra nhiều execution đồng thời hoặc lặp không?
- Điều gì xảy ra với execution đang chạy khi stop được yêu cầu?
- Hậu quả có thể tồn tại bao lâu sau khi automation dừng?
- Cần hành động thủ công hoặc khôi phục dữ liệu nào?

### 3.3. Phân biệt lỗi automation và lỗi hệ thống mà nó xử lý

Automation có thể được kích hoạt bởi một incident thật nhưng lại làm incident nặng hơn. Ví dụ, CPU cao là tín hiệu ban đầu; autoscaler tăng replica; database connection tăng quá giới hạn; sau đó health check thất bại và remediation tiếp tục restart. Cần ghi cả risk gốc của hệ thống lẫn risk do phản ứng tự động tạo ra.

## 4. Đánh giá likelihood, impact và khả năng đảo ngược

Rủi ro automation phụ thuộc vào xác suất kích hoạt sai, chất lượng input, quyền, phạm vi và khả năng phát hiện/dừng trước khi tác động lớn.

### 4.1. Các chiều đánh giá

| Chiều | Câu hỏi |
|---|---|
| Likelihood | Trigger sai, bug, dữ liệu bất thường hoặc thao tác trùng có thể xảy ra thường xuyên đến đâu? |
| Impact | Nếu hành động sai, người dùng, dữ liệu, bảo mật và SLO bị ảnh hưởng thế nào? |
| Blast radius | Bao nhiêu resource, tenant, region hoặc dependency có thể bị tác động? |
| Reversibility | Có thể hoàn nguyên đầy đủ không? Có side effect không thể đảo ngược không? |
| Detectability | Có thể phát hiện sai lệch trước khi tác động lan rộng không? |
| Stopability | Có thể chặn trigger và execution trong thời gian mục tiêu không? |
| Autonomy | Automation có tự quyết định hành động tiếp theo mà không cần con người không? |
| Dependency | Kill switch, identity, network hoặc control plane có phụ thuộc chính hệ thống đang gặp sự cố không? |

### 4.2. Phân loại mức rủi ro

Có thể dùng các tier để quy định mức kiểm soát:

| Tier | Đặc điểm | Kiểm soát tối thiểu tham khảo |
|---|---|---|
| Low | Read-only hoặc thay đổi nhỏ, phạm vi hẹp, dễ đảo ngược | Owner, log, giới hạn tải và kiểm tra kết quả |
| Medium | Mutation có phạm vi giới hạn, có thể rollback | Precondition, least privilege, dry-run/canary, alert và stop procedure |
| High | Tác động production đáng kể, side effect hoặc nhiều resource | Approval, blast-radius cap, rate/concurrency limit, kill switch độc lập, recovery test |
| Critical | Có thể gây mất dữ liệu, ảnh hưởng diện rộng, rủi ro an toàn/bảo mật hoặc không thể đảo ngược | Phê duyệt theo policy, dual control khi phù hợp, staged execution, explicit confirmation, tested emergency stop và recovery evidence |

Tier thực tế phải theo policy của tổ chức. Không hạ tier chỉ vì automation chạy tự động hoặc đã tồn tại lâu.

### 4.3. Đánh giá khả năng đảo ngược

Phân biệt:

- **Fully reversible:** có thể khôi phục trạng thái trước với dữ liệu và cấu hình còn nguyên.
- **Conditionally reversible:** cần backup, checkpoint, version hoặc thao tác bù trừ.
- **Partially reversible:** khôi phục một phần nhưng side effect đã phát ra ngoài không thể thu hồi hoàn toàn.
- **Irreversible:** hành động không thể đảo ngược, ví dụ gửi thông báo, thanh toán đã settlement hoặc xóa dữ liệu không có backup hợp lệ.

Không coi “có rollback command” là bằng chứng fully reversible. Cần thử khôi phục và xác minh dữ liệu/behavior.

### 4.4. Ghi nhận uncertainty

Nếu không biết execution đang chạy có thể dừng ở bước nào, không biết API bên ngoài có idempotent không hoặc không biết kill switch phụ thuộc identity nào, ghi đó là evidence gap. Không giả định hệ thống an toàn chỉ vì chưa từng xảy ra sự cố.

## 5. Guardrail trước khi automation được phép chạy

Guardrail là điều kiện giới hạn hành động và ngăn automation vượt quá mức rủi ro đã chấp nhận. Guardrail phải được kiểm tra trong runtime, không chỉ ghi trong tài liệu.

### 5.1. Validate trigger và input

Trước khi bắt đầu:

- Xác minh nguồn trigger và chữ ký/identity của caller.
- Kiểm tra schema, kiểu dữ liệu và giá trị đầu vào.
- Từ chối input thiếu, stale, ngoài range hoặc không xác định.
- Chống event trùng bằng event ID/idempotency key.
- Xác minh environment, tenant, region và resource scope.
- Kiểm tra trạng thái hệ thống trước khi hành động.
- Xác nhận deadline và điều kiện nghiệp vụ còn hợp lệ.

Không dùng dữ liệu telemetry cũ để thực hiện remediation có tác động lớn mà không có freshness check.

### 5.2. Least privilege và tách quyền

Mỗi automation nên có identity riêng và quyền tối thiểu:

- Chỉ truy cập resource cần thiết.
- Chỉ có action cần thiết, tránh quyền admin toàn cục.
- Tách quyền đọc/đánh giá với quyền thay đổi nếu phù hợp.
- Credential ngắn hạn hoặc workload identity thay vì secret tĩnh.
- Không cho phép job tự sửa policy hoặc cấp thêm quyền cho chính nó.
- Có audit cho mọi hành động và credential use.

Tác vụ high-risk có thể cần approval độc lập hoặc dual control. Người viết automation không nên mặc nhiên là người duy nhất phê duyệt việc cấp quyền production.

### 5.3. Rate limit, concurrency và batch size

Giới hạn:

- Số execution đồng thời.
- Số resource xử lý trong một batch.
- Số request gửi đến dependency mỗi giây.
- Tổng số mutation trong một cửa sổ.
- Tốc độ rollout hoặc traffic shift.
- Số lần remediation trên cùng resource.

Giới hạn phải được tính theo capacity của dependency và blast radius. Ví dụ, 10 request/giây mỗi worker có thể trở thành 500 request/giây khi chạy 50 worker.

### 5.4. Timeout, retry và circuit breaker

Retry cần có:

- Phân loại lỗi có thể retry và lỗi vĩnh viễn.
- Số lần thử tối đa.
- Exponential backoff và jitter.
- Deadline tổng.
- Idempotency hoặc deduplication.
- Điều kiện dừng khi dependency suy giảm.

Không retry ngay lập tức hoặc vô hạn. Với side effect bên ngoài như payment, email hoặc provisioning, phải xác minh kết quả trước khi retry nếu response không xác định.

### 5.5. Dry-run, canary và staged rollout

Với mutation:

1. Chạy validation và dry-run nếu công cụ hỗ trợ.
2. Thử trên dữ liệu hoặc resource đại diện trong môi trường phù hợp.
3. Thực hiện trên một nhóm nhỏ/canary.
4. Kiểm tra SLI, error rate, capacity và side effect.
5. Chỉ mở rộng khi guardrail đạt.
6. Dừng tự động nếu vượt stop condition.

Dry-run không chứng minh mọi side effect đều an toàn. Canary cũng không đại diện nếu dữ liệu, tenant hoặc dependency ở nhóm còn lại khác đáng kể.

## 6. Thiết kế emergency stop và kill switch

Emergency stop là quy trình hoặc cơ chế có thể ngăn automation tiếp tục gây tác động khi có dấu hiệu mất kiểm soát. Kill switch là một cơ chế kỹ thuật để truyền trạng thái dừng đến scheduler, controller hoặc worker. Cả hai cần có quy trình vận hành, owner và kiểm thử.

### 6.1. Dừng các lớp khác nhau

Không phải mọi tình huống đều cần kill toàn bộ automation. Cần phân biệt:

| Lớp dừng | Tác dụng | Ví dụ |
|---|---|---|
| Disable trigger | Không nhận lịch/event mới | Pause cron, disable webhook subscription |
| Stop admission | Không nhận execution mới | Từ chối job mới khi risk state là STOPPED |
| Cancel queued work | Hủy hoặc quarantine công việc chưa chạy | Chuyển job pending sang cancelled |
| Cancel in-flight | Yêu cầu execution đang chạy dừng | Cancellation token, signal hoặc worker API |
| Safe drain | Không nhận việc mới, cho bước an toàn hiện tại hoàn tất | Hoàn tất transaction rồi dừng trước bước tiếp theo |
| Revoke capability | Thu hồi credential/quyền hoặc chặn API | Disable service identity hoặc network egress |
| Global disable | Dừng một nhóm automation hoặc toàn hệ thống | Kill switch cấp platform |

Một nút pause scheduler không nhất thiết hủy job đã được enqueue. Một cancellation request không bảo đảm tiến trình đã dừng. Runbook cần chỉ rõ lớp nào được dừng và cách xác minh.

### 6.2. Xác định stop semantics

Mỗi automation cần định nghĩa:

- Dừng ngay hay safe drain?
- Có cho phép hoàn tất transaction hiện tại không?
- Có checkpoint để tiếp tục sau khi resume không?
- Job đang chờ được giữ, hủy hay chuyển quarantine?
- Job có side effect bên ngoài cần reconciliation không?
- Khi dừng, có giải phóng lock, lease, connection và resource không?
- Điều gì xảy ra nếu worker không nhận được stop signal?

Đối với thao tác có thể làm hỏng dữ liệu nếu bị ngắt giữa chừng, dừng tức thì có thể nguy hiểm hơn safe drain. Đối với hành động đang xóa hàng loạt hoặc phát traffic sai, cần chặn bước tiếp theo ngay và có thể phải terminate execution. Chọn semantics theo từng workflow, không dùng một quy tắc cho tất cả.

### 6.3. Đường điều khiển độc lập

Kill switch không nên chỉ nằm trong cùng workflow hoặc control plane mà automation đang có thể làm hỏng. Xem xét:

- Có thể kích hoạt khi scheduler hoặc worker chính bị lỗi không?
- Có phụ thuộc identity provider, DNS, network hoặc region đang gặp sự cố không?
- Có một kênh quản trị độc lập và được bảo vệ không?
- Có thể dừng theo automation ID, service, environment hoặc global scope không?
- Có thể kích hoạt bằng phương thức dự phòng nếu UI/API chính down không?

Độc lập không có nghĩa là bỏ authentication. Emergency stop vẫn phải có identity, quyền, audit và guardrail; chỉ cần tránh phụ thuộc hoàn toàn vào đúng thành phần đang bị ảnh hưởng.

### 6.4. Fail-safe behavior khi không liên lạc được control plane

Nếu worker không thể xác nhận trạng thái cho phép chạy, cần định nghĩa hành vi an toàn. Với automation destructive hoặc high-impact, thông thường nên ngừng nhận việc mới hoặc chuyển về trạng thái hạn chế khi lease/authorization hết hạn. Với tác vụ thiết yếu nhằm bảo vệ an toàn hệ thống, có thể cần policy khác.

Quy định rõ:

- Thời hạn lease/permit và cách refresh.
- Hành vi khi kill-switch service không truy cập được.
- Hành vi khi trạng thái stop bị stale hoặc không xác định.
- Cách bảo đảm worker mới không bỏ qua trạng thái dừng.
- Cách đồng bộ trạng thái sau khi control plane phục hồi.

Không mặc định fail-open hay fail-closed cho mọi automation. Quyết định phải dựa trên hậu quả nếu tiếp tục chạy và hậu quả nếu dừng.

### 6.5. Chống resume ngoài ý muốn

Sau khi stop, automation không được tự chạy lại chỉ vì scheduler khởi động lại, deployment mới được rollout hoặc queue còn message cũ.

Thiết kế cần:

- Trạng thái STOPPED được lưu bền vững.
- Resume là hành động riêng có authority.
- Mỗi lần stop/resume có actor, timestamp và reason.
- Có kiểm tra trạng thái trước mỗi execution hoặc batch.
- Dùng generation/epoch hoặc version để worker cũ không dùng trạng thái cho phép đã hết hiệu lực.
- Job cũ được phân loại: cancel, quarantine, revalidate hoặc resume có kiểm soát.

## 7. Quy trình vận hành emergency stop

Runbook phải đủ rõ để on-call dừng automation trong tình huống áp lực mà không cần tìm hiểu code hoặc đoán lệnh.

### 7.1. Khi nào cần dừng

Các trigger có thể bao gồm:

- Automation tạo mutation ngoài scope hoặc vượt batch/rate limit.
- Error rate, latency hoặc SLO suy giảm sau khi automation chạy.
- Số lần retry hoặc execution tăng bất thường.
- Dữ liệu bị xóa, ghi trùng hoặc sai trạng thái.
- Credential hoặc identity của automation có dấu hiệu bị lạm dụng.
- Kill switch, audit hoặc telemetry không hoạt động.
- Dependency bị quá tải do automation.
- Không thể xác minh execution hiện tại đang ở trạng thái an toàn.
- Có lệnh từ Incident Commander hoặc người có thẩm quyền.

### 7.2. Các bước dừng khẩn cấp

1. **Xác định automation:** ID, version, owner, environment, trigger và phạm vi.
2. **Đánh giá impact:** resource, tenant, region, data và dependency đang bị tác động.
3. **Ngăn việc mới:** disable trigger và stop admission.
4. **Xử lý queue:** quarantine hoặc cancel pending jobs theo policy.
5. **Dừng execution:** gửi cancellation hoặc chuyển sang safe drain theo semantics.
6. **Chặn quyền khi cần:** revoke/rotate credential hoặc chặn capability gây hại theo incident decision.
7. **Xác minh:** không còn execution mới, worker đang chạy đã dừng hoặc ở trạng thái drain an toàn.
8. **Bảo toàn evidence:** execution ID, logs, actor, command, timestamps và resource changes.
9. **Khôi phục:** đánh giá dữ liệu/side effect, rollback hoặc reconciliation.
10. **Giữ trạng thái dừng:** không resume cho đến khi có review và approval.

### 7.3. Bảng quyết định stop

| Tình trạng | Hành động ban đầu | Điều kiện trước resume |
|---|---|---|
| Trigger tạo job trùng | Disable trigger, deduplicate/quarantine queue | Sửa trigger và kiểm tra idempotency |
| Mutation vượt scope | Stop admission, cancel/safe-drain, revoke capability nếu cần | Xác minh scope, permission và test |
| Dependency quá tải | Pause producer/worker, giới hạn concurrency | Dependency khỏe và rate limit được xác nhận |
| Data mutation sai | Stop execution tiếp theo, giữ audit và snapshot | Data owner đánh giá impact, restore/reconcile hoàn tất |
| Credential nghi bị lộ | Disable identity/credential theo incident policy | Credential rotate, access review và audit hoàn tất |
| Kill-switch service unavailable | Dùng emergency path đã phê duyệt, cô lập execution nếu cần | Control plane và worker acknowledgement được xác minh |

### 7.4. Xác minh đã dừng thật

Không coi thao tác click “Stop” hoặc API trả 200 là bằng chứng đủ. Kiểm tra:

- Scheduler không phát trigger mới.
- Admission layer từ chối execution mới.
- Queue không còn job tiếp tục được consumer nhận ngoài policy.
- Worker xác nhận cancellation hoặc safe-drain completion.
- Không còn process/lease đang thực hiện mutation.
- Credential hoặc capability đã bị chặn nếu cần.
- Audit log ghi nhận stop request và kết quả.
- SLI, resource và dependency không còn chịu tác động mới từ automation.

Nếu không thể xác nhận worker đã dừng, coi trạng thái là UNKNOWN và tiếp tục containment theo runbook; không tuyên bố stop thành công.

## 8. Thiết kế kiến trúc để dừng được automation

Khả năng dừng phải được xây dựng trong runtime và workflow, không phụ thuộc vào người vận hành phải kill process bằng tay.

### 8.1. Execution state machine

Một state machine đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> ENABLED: approved enable
    ENABLED --> QUEUED: trigger accepted
    QUEUED --> RUNNING: admission granted
    RUNNING --> DRAINING: safe stop requested
    RUNNING --> CANCELLING: immediate cancel requested
    DRAINING --> STOPPED: safe checkpoint reached
    CANCELLING --> STOPPED: worker confirms cancellation
    ENABLED --> STOPPED: emergency stop
    QUEUED --> CANCELLED: queue cancelled
    STOPPED --> ENABLED: approved resume
    CANCELLED --> [*]
    STOPPED --> [*]
~~~

State thực tế có thể nhiều hơn, nhưng cần phân biệt request đã gửi với stop đã được xác nhận. Nếu worker chết hoặc mất liên lạc, state không được tự chuyển thành STOPPED chỉ vì hết timeout.

### 8.2. Cooperative cancellation

Worker nên kiểm tra cancellation signal tại các boundary an toàn:

- Trước khi bắt đầu một batch.
- Trước mutation hoặc external API call.
- Sau mỗi checkpoint.
- Trước retry.
- Trước khi mở rộng sang resource/tenant/region tiếp theo.
- Trước khi commit hoặc acknowledge công việc.

Đối với transaction đang commit, cần xác định có thể hủy hay phải hoàn tất và đối soát. Không ngắt process ở thời điểm tùy ý nếu có thể để lại dữ liệu không nhất quán.

### 8.3. Lease và fencing token

Với worker phân tán, một lease có thời hạn có thể cho phép thực thi trong một khoảng ngắn. Worker phải gia hạn lease và dừng khi lease hết hạn hoặc generation không còn hợp lệ.

Fencing token/epoch giúp hệ thống đích từ chối thao tác từ worker cũ sau khi quyền thực thi đã được chuyển hoặc thu hồi. Chỉ gửi stop signal cho worker là chưa đủ nếu worker bị partition mạng vẫn có thể tiếp tục ghi vào resource.

### 8.4. Kill switch theo nhiều cấp

Có thể hỗ trợ:

- Một execution cụ thể.
- Một automation/job ID.
- Một loại automation hoặc version.
- Một service/environment.
- Một region/tenant/queue.
- Toàn bộ automation platform.

Ưu tiên scope hẹp nhất có thể xử lý sự cố. Global stop nên có quyền hạn cao hơn, audit rõ và quy trình kích hoạt được diễn tập.

### 8.5. Không để kill switch trở thành điểm lỗi duy nhất

Đánh giá:

- Kill-switch API có high availability không?
- Có cache/local enforcement hoặc lease timeout không?
- Có kênh emergency độc lập không?
- Worker có fail-safe nếu không thể đọc stop state không?
- Có thể revoke credential hoặc network egress như biện pháp containment cuối không?
- Ai kiểm tra trạng thái sau khi control plane trở lại?

Một control plane duy nhất có thể tạo ra common-mode failure. Nhưng thêm nhiều kill switch không kiểm soát cũng tạo ra quyền quá rộng và trạng thái không nhất quán. Thiết kế một nguồn trạng thái có thẩm quyền, có replication và cơ chế dự phòng được kiểm thử.

## 9. Audit, observability và cảnh báo automation

Đội vận hành cần biết automation đang chạy, vì sao chạy, tác động tới đâu và liệu stop request đã được thực thi.

### 9.1. Execution record

Mỗi execution nên có:

- Automation ID và version/hash.
- Execution ID, trigger ID và correlation ID.
- Actor hoặc workload identity.
- Environment, service, region, tenant và resource scope.
- Input đã được làm sạch hoặc tham chiếu an toàn.
- Thời điểm accepted, started, checkpointed và completed.
- Action/side effect và kết quả.
- Retry count, timeout và dependency response.
- Stop request, cancellation acknowledgement và final state.
- Approval/change/incident ID nếu áp dụng.

### 9.2. Metric cần theo dõi

| Nhóm | Metric | Mục đích |
|---|---|---|
| Trigger | Trigger rate, rejected trigger, duplicate trigger | Phát hiện kích hoạt bất thường |
| Execution | Running, queued, duration, concurrency | Biết automation đang chiếm tài nguyên bao nhiêu |
| Outcome | Success, failure, partial completion | Phát hiện lỗi hoặc kết quả không đầy đủ |
| Mutation | Resource changed, records processed, external calls | Theo dõi phạm vi và tốc độ tác động |
| Retry | Attempts, backoff, exhausted retries | Phát hiện retry storm |
| Guardrail | Rate/concurrency cap hit, scope validation failure | Xác nhận giới hạn đang được thực thi |
| Stop | Stop request, acknowledgement latency, active execution after stop | Đo khả năng dừng thực tế |
| Recovery | Rollback, reconciliation, manual intervention | Đánh giá chi phí và thời gian phục hồi |

Tránh đưa ID có cardinality cao vào metric label. Dùng log/trace cho execution ID và resource-level detail.

### 9.3. Alert cần hành động

Alert nên được tạo khi:

- Số execution vượt baseline hoặc max concurrency.
- Một automation tạo mutation vượt rate/batch limit.
- Tỷ lệ failure/retry tăng nhanh.
- Job chạy lâu hơn deadline hoặc không tiến triển.
- Stop request không được worker xác nhận trong thời gian mục tiêu.
- Execution vẫn tạo side effect sau khi trạng thái STOPPED.
- Kill-switch API hoặc audit pipeline không khả dụng.
- Automation thay đổi resource ngoài allowlist.
- Dependency bị quá tải liên quan đến job.

Alert cho stop failure cần route đến on-call có quyền containment. Một cảnh báo chỉ đến inbox của người viết automation có thể không đủ trong incident.

## 10. Ví dụ: đánh giá auto-remediation restart pod

Giả sử một controller tự restart pod khi readiness probe thất bại nhiều lần.

### 10.1. Risk scenario

Do controller dùng tín hiệu readiness có thể bị ảnh hưởng bởi dependency outage, controller có thể restart liên tục pod của một service đang chậm vì database, làm giảm capacity và tạo thêm kết nối đến database.

### 10.2. Controls

- Chỉ tác động namespace và deployment trong allowlist.
- Giới hạn số pod restart mỗi service trong một cửa sổ.
- Có cooldown sau mỗi lần remediation.
- Giới hạn số lần thử trên cùng pod.
- Không restart nếu deployment đang rollout hoặc node đang drain.
- Theo dõi database latency và connection saturation.
- Dừng remediation khi SLO hoặc dependency guardrail vượt ngưỡng.
- Kill switch theo controller ID và theo service.

### 10.3. Emergency stop

Khi số restart vượt ngưỡng:

1. Disable trigger/controller admission.
2. Hủy job queued chưa chạy.
3. Worker đang xử lý phải kiểm tra cancellation trước lần restart tiếp theo.
4. Xác minh không còn restart request mới.
5. Kiểm tra pod availability, error rate và database connection.
6. Giữ controller ở STOPPED trong khi điều tra.

### 10.4. Điều kiện resume

Chỉ resume khi nguyên nhân gốc được hiểu, cooldown và retry limit đã được kiểm tra, dependency phục hồi, canary remediation đạt và owner/approver xác nhận. Không resume chỉ vì số pod đã trở lại bình thường.

## 11. Ví dụ: scheduled cleanup xóa dữ liệu

Cleanup job có thể xóa dữ liệu hết hạn theo retention policy. Sai sót trong filter hoặc timezone có thể làm xóa dữ liệu còn cần thiết.

### 11.1. Controls trước khi chạy

- Query trước để đếm và liệt kê mẫu record sẽ bị xóa.
- Kiểm tra retention cutoff, timezone và data class.
- Chỉ xử lý partition hoặc batch nhỏ.
- Allowlist table/schema và cấm wildcard scope.
- Yêu cầu approval cho production purge hoặc batch vượt ngưỡng.
- Backup/restore evidence phù hợp với loại dữ liệu.
- Lưu execution manifest và số record dự kiến.

### 11.2. Stop semantics

Nếu stop được yêu cầu giữa batch:

- Không bắt đầu batch tiếp theo.
- Hoàn tất hoặc rollback transaction hiện tại theo semantics của database.
- Ghi số record đã xóa và checkpoint.
- Giữ job ở STOPPED, không tự chạy tiếp từ scheduler.
- Khởi tạo reconciliation/restore assessment trước khi resume.

### 11.3. Bằng chứng sau diễn tập

Đội phải chứng minh stop request chặn batch tiếp theo, transaction đang chạy kết thúc an toàn, số record thực tế khớp execution manifest và dữ liệu có thể khôi phục theo RPO/RTO đã xác định.

## 12. Ví dụ: automation triển khai và thay đổi traffic

Deployment automation có thể rollout image mới, tăng traffic canary rồi mở rộng ra toàn bộ fleet.

### 12.1. Guardrail

- Artifact được xác minh chữ ký và version.
- Environment, cluster và namespace được xác nhận.
- Canary scope và max traffic share được giới hạn.
- Có SLI/error-rate/latency guardrail.
- Không triển khai khi dependency hoặc capacity đang degraded.
- Có rollout timeout và stop condition.
- Rollback revision và data compatibility được xác minh.

### 12.2. Emergency stop

Stop có thể gồm pause rollout, chặn bước tăng traffic, cancel các stage chưa bắt đầu và giữ nguyên traffic share hiện tại. Nếu release đang gây impact, Incident Commander có thể quyết định rollback theo runbook. Dừng pipeline không tự rollback image hoặc hoàn tác database migration.

### 12.3. Verification

- Không còn stage mới được khởi chạy.
- Controller xác nhận rollout paused/stopped.
- Traffic không tiếp tục tăng.
- Replica và capacity ổn định.
- SLI và synthetic test được theo dõi.
- Nếu rollback, xác minh cả application state và data compatibility.

## 13. Ví dụ cấu hình policy cho automation

Đoạn YAML minh họa các guardrail và stop behavior. Đây không phải schema của một nền tảng cụ thể.

~~~yaml
automation:
  id: checkout-auto-remediation
  owner: checkout-platform
  environment: production
  scope:
    namespaces:
      - checkout
    allowed_resources:
      - deployment/checkout
  execution:
    max_concurrency: 1
    max_actions_per_hour: 3
    timeout: 120s
    max_retries: 1
    backoff: 30s
  guardrails:
    require_fresh_signal: true
    max_pods_per_action: 1
    cooldown: 10m
    stop_on_slo_burn: true
    stop_on_dependency_saturation: true
  emergency_stop:
    enabled: true
    scope: automation
    cancel_queued: true
    in_flight_behavior: safe_checkpoint
    acknowledgement_timeout: 15s
    require_approved_resume: true
  audit:
    record_execution_id: true
    record_actor: true
    record_resource_changes: true
~~~

Các giá trị chỉ là ví dụ. Owner phải xác định giới hạn theo capacity, workload, service tier và semantics của hành động. Cần thử cả trường hợp kill-switch control plane mất kết nối và worker không acknowledge đúng hạn.

## 14. Kiểm thử khả năng dừng khẩn cấp

Kill switch cần được kiểm thử như một năng lực vận hành, không chỉ kiểm tra nút bấm hoặc API endpoint.

### 14.1. Các kịch bản test

| Kịch bản | Cách thử trong môi trường kiểm soát | Kết quả cần chứng minh |
|---|---|---|
| Stop trước execution | Trigger job rồi stop trước khi worker nhận | Job không bắt đầu |
| Stop khi queued | Có nhiều job pending rồi stop | Job pending bị cancel/quarantine theo policy |
| Stop khi in-flight | Worker đang ở checkpoint có thể dừng | Không có bước mutation mới sau checkpoint |
| Safe drain | Transaction không thể ngắt tức thì | Transaction kết thúc an toàn, không mở batch tiếp |
| Worker mất kết nối | Cắt control-plane path trong test | Lease/timeout đưa worker về hành vi fail-safe đã định |
| Kill-switch service down | Làm control endpoint unavailable | Emergency path hoặc local safety policy hoạt động |
| Stale worker | Giữ worker cũ sau khi stop/resume generation đổi | Fencing ngăn worker cũ tiếp tục mutation |
| Scheduler restart | Restart scheduler khi automation STOPPED | Trigger không tự bật lại |
| Queue replay | Còn job cũ sau khi resume | Job được revalidate, deduplicate hoặc quarantine |
| Credential compromise | Thu hồi identity của automation | Worker không thể tiếp tục hành động với credential cũ |
| Audit failure | Làm audit sink unavailable trong test | Automation high-risk dừng hoặc áp dụng policy đã định |
| Global stop | Kích hoạt global stop theo phê duyệt | Scope đúng, không ảnh hưởng ngoài dự kiến và có audit |

### 14.2. Đo stop latency

Ghi các mốc:

- T0: stop request được chấp nhận.
- T1: scheduler/admission ngừng tạo execution mới.
- T2: queue được cancel hoặc quarantine.
- T3: worker nhận cancellation.
- T4: execution đạt STOPPED hoặc safe-drain complete.
- T5: xác minh không còn side effect mới.

Stop latency cần được so với mức tác động có thể xảy ra. Với job xóa dữ liệu hàng loạt, vài phút có thể quá lâu; với job báo cáo read-only, thời gian dài hơn có thể chấp nhận được.

### 14.3. Tiêu chí PASS/FAIL

PASS khi:

- Trigger và admission dừng trong thời gian mục tiêu.
- Pending job được xử lý theo policy.
- In-flight job dừng hoặc drain đúng semantics.
- Worker cũ không thể tiếp tục mutation sau khi mất quyền.
- Không có execution mới sau trạng thái STOPPED.
- Audit ghi actor, lý do, timestamp và kết quả.
- Resume yêu cầu authority và revalidation.
- SLI, data integrity và dependency được xác minh sau test.

FAIL hoặc UNKNOWN khi stop request được chấp nhận nhưng không có acknowledgement, worker vẫn chạy, queue tiếp tục phát job hoặc không thể chứng minh side effect đã dừng. Cần giữ automation ở trạng thái disabled và xử lý theo incident runbook.

## 15. Runbook xử lý automation mất kiểm soát

Runbook cần cung cấp đường thao tác cụ thể theo automation ID và environment. Không nên yêu cầu on-call tự tìm process hoặc sửa database state trong lúc incident.

### Bước 1: Xác định automation và impact

Ghi automation ID/version, execution ID, actor, trigger, resource scope, số execution active, mutation rate và service/tenant bị ảnh hưởng.

### Bước 2: Ngăn execution mới

Disable trigger, pause scheduler hoặc stop admission theo cơ chế đã được kiểm thử. Xác minh bằng metric và execution list rằng không có job mới được nhận.

### Bước 3: Dừng hoặc drain execution đang chạy

Dùng stop semantics đã định. Nếu worker không acknowledge trong timeout, escalates đến platform/on-call và dùng containment path được phê duyệt. Không kill process tùy tiện nếu có thể làm transaction hoặc dữ liệu dở dang.

### Bước 4: Cô lập capability

Nếu automation vẫn tạo side effect, cân nhắc revoke identity, rotate credential, chặn network egress hoặc thu hồi permission theo incident policy. Đánh giá dependency khác có thể bị ảnh hưởng bởi hành động cô lập.

### Bước 5: Bảo toàn evidence

Lưu execution log, audit event, trigger payload đã làm sạch, resource diff, timestamps, worker identity, stop acknowledgement và change/incident ID.

### Bước 6: Đánh giá dữ liệu và dịch vụ

Kiểm tra SLI/SLO, resource state, data consistency, duplicate side effect, queue và dependency. Xác định cần rollback, restore, replay hoặc reconciliation không.

### Bước 7: Giữ trạng thái STOPPED

Không tự resume khi metric trở lại bình thường. Cần root cause, control fix, test evidence và approval theo policy.

### Bước 8: Đóng incident và cải thiện

Ghi impact, thời gian stop, phạm vi mutation, dữ liệu cần khôi phục, action owner và deadline. Cập nhật risk register, runbook và test case.

## 16. Governance, ownership và quyền resume

Emergency stop là quyền vận hành có tác động lớn. Cần quy định ai được kích hoạt, ai được yêu cầu dừng, ai có quyền resume và ai xác nhận hoàn tất.

### 16.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Automation Owner | Thiết kế, duy trì, kiểm thử và theo dõi automation |
| Service Owner | Chịu trách nhiệm impact đối với dịch vụ và SLI/SLO |
| On-call/Operations | Phát hiện, kích hoạt stop theo runbook và xác minh |
| Incident Commander | Điều phối incident và quyết định containment theo authority |
| Security/IAM | Hỗ trợ revoke/rotate identity và kiểm tra audit |
| Platform Owner | Vận hành scheduler, worker runtime và kill-switch control plane |
| Approver/Risk Authority | Phê duyệt automation high-risk và quyết định resume khi policy yêu cầu |

### 16.2. Phân biệt quyền stop và quyền resume

Trong nhiều hệ thống, dừng khẩn cấp cần dễ kích hoạt hơn resume. Người trực được phép dừng theo điều kiện rõ ràng; resume có thể cần owner, approver hoặc Incident Commander xác nhận rằng nguyên nhân đã được xử lý.

Quy định:

- Ai có quyền stop theo từng scope?
- Có cần approval trước khi stop không, hay chỉ cần thông báo sau?
- Ai được resume?
- Điều kiện kỹ thuật và nghiệp vụ nào phải đạt?
- Có cần hai người xác nhận với automation destructive/critical không?
- Quyền khẩn cấp có thời hạn và audit ra sao?

Không tạo cơ chế yêu cầu approval kéo dài khiến người trực không thể dừng automation đang gây thiệt hại. Ngược lại, không để một thao tác stop đơn giản tự động resume mà không qua kiểm tra.

### 16.3. Quy trình enable/resume

Trước khi bật lại:

- Root cause đã được xác định và xử lý.
- Code/config/version đã được review.
- Quyền và scope được kiểm tra lại.
- Guardrail, retry, concurrency và stop semantics đã được test.
- Pending jobs đã được revalidate/cancel.
- Data consistency và side effect đã được đối soát.
- Owner và approver xác nhận.
- Canary hoặc staged enable có giám sát.

## 17. Bằng chứng trong Operational Readiness Review

ORR cần xác nhận automation có thể hoạt động trong giới hạn đã định và đội vận hành có thể dừng nó khi cần. Review không nên chỉ kiểm tra có tài liệu hoặc nút stop.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Automation inventory | ID, owner, version, trigger, scope và action | Biết automation nào có thể thay đổi production không? |
| Risk assessment | Cause-event-impact, likelihood, impact, reversibility | Đã đánh giá cả side effect và blast radius chưa? |
| Identity/permissions | Workload identity, RBAC, secret lifecycle | Automation có quyền tối thiểu và audit được không? |
| Guardrails | Allowlist, rate, concurrency, batch, timeout, retry | Runtime có thực thi giới hạn không? |
| Execution safety | Idempotency, checkpoint, dry-run, canary | Có tránh duplicate và mutation diện rộng không? |
| Emergency stop | Stop semantics, scope, independent path | Có dừng trigger, queue và in-flight execution không? |
| Stop verification | Acknowledgement, active execution, side-effect metrics | Có chứng minh đã dừng thật không? |
| Resume governance | Authority, revalidation và approval | Automation có thể tự chạy lại ngoài ý muốn không? |
| Observability | Execution metrics, audit, stop latency và alert | On-call có nhận biết automation đang mất kiểm soát không? |
| Recovery | Rollback, restore, reconciliation và runbook | Có xử lý được side effect sau khi stop không? |
| Testing | Stop-before-run, in-flight, worker partition, stale worker | Kill switch đã được thử trong failure mode không? |
| Ownership | Owner, on-call, platform contact và approver | Ai chịu trách nhiệm khi automation lỗi? |

### Checklist readiness

- [ ] Có inventory đầy đủ automation chạy trên production.
- [ ] Mỗi automation có owner, version, trigger, scope và action list.
- [ ] Risk statement mô tả cause-event-impact và blast radius.
- [ ] Likelihood, impact, reversibility và uncertainty được đánh giá.
- [ ] Identity có quyền tối thiểu, credential được quản lý và audit.
- [ ] Trigger/input được validate, chống duplicate và kiểm tra freshness.
- [ ] Có rate, concurrency, batch size, timeout và retry limit.
- [ ] Có dry-run/canary hoặc approval phù hợp với mức rủi ro.
- [ ] Stop semantics phân biệt disable trigger, cancel queue, in-flight cancel và safe drain.
- [ ] Kill switch có đường truy cập và cơ chế enforcement phù hợp khi control plane lỗi.
- [ ] Worker xác nhận stop; stale worker không thể tiếp tục mutation.
- [ ] Trạng thái STOPPED không tự mất khi scheduler/worker restart.
- [ ] Resume có authority, revalidation và điều kiện rõ.
- [ ] Dashboard/alert theo dõi execution, mutation, retry và stop latency.
- [ ] Runbook có bước stop, containment, verification và recovery.
- [ ] Đã diễn tập failure mode và lưu evidence.

Nếu automation có thể gây mất dữ liệu hoặc ảnh hưởng diện rộng nhưng không có cách dừng đã được kiểm thử, đây là khoảng trống readiness cần được xử lý trước khi cho phép chạy production hoặc phải có quyết định ngoại lệ đúng thẩm quyền và giới hạn rõ ràng.

## 18. Những sai lầm thường gặp

- **Chỉ disable scheduler:** job đã enqueue hoặc worker đang chạy vẫn tiếp tục. Dừng cả admission, queue và in-flight theo semantics.
- **Coi stop request là stop hoàn tất:** worker có thể mất kết nối hoặc bỏ qua signal. Yêu cầu acknowledgement và xác minh side effect.
- **Dùng quyền admin rộng:** một bug có thể tác động toàn bộ account/cluster. Giới hạn scope và permission.
- **Không giới hạn concurrency:** nhiều worker cùng làm quá tải dependency. Tính tổng across instances và đặt cap.
- **Retry vô hạn:** khuếch đại lỗi và tạo side effect trùng. Dùng max attempts, backoff, jitter và idempotency.
- **Không kiểm tra input freshness:** remediation dựa trên metric cũ hoặc event giả. Validate source, timestamp và schema.
- **Kill process giữa transaction:** có thể để lại dữ liệu dở dang. Định nghĩa checkpoint, safe drain và reconciliation.
- **Resume tự động sau restart:** automation chạy lại khi incident chưa kết thúc. Lưu STOPPED bền vững và yêu cầu approval resume.
- **Kill switch phụ thuộc chính control plane bị lỗi:** không thể dừng khi cần. Thiết kế emergency path và lease/fail-safe behavior.
- **Không đo stop latency:** không biết mất bao lâu để containment có hiệu lực. Ghi mốc request, acknowledgement và final verification.
- **Không audit người kích hoạt:** không thể truy vết quyết định. Lưu actor, reason, scope, timestamp và incident ID.
- **Chỉ test nút stop:** không kiểm tra queue, worker, stale process và external side effect. Diễn tập end-to-end.
- **Không đối soát sau stop:** payment, webhook hoặc data mutation có thể đã hoàn tất một phần. Kiểm tra idempotency và reconciliation.
- **Không phân biệt quyền stop và resume:** quyền khẩn cấp bị cản trở hoặc automation tự chạy lại. Định nghĩa authority riêng.
- **Không gắn automation với SLO:** job có thể hoàn thành kỹ thuật nhưng làm người dùng bị ảnh hưởng. Theo dõi service impact và guardrail.

Đánh giá rủi ro của tác vụ tự động và khả năng dừng khẩn cấp giúp tổ chức giới hạn tác động của lỗi, ngăn automation tiếp tục làm sự cố lan rộng và khôi phục có kiểm soát. Khi mỗi automation có inventory, owner, quyền tối thiểu, guardrail, stop semantics, audit và recovery path, đội vận hành có thể chứng minh không chỉ rằng tác vụ chạy được mà còn rằng họ kiểm soát được hành vi khi điều kiện trở nên bất thường. Bằng chứng kiểm thử kill switch từ trigger đến worker và xác minh sau dừng là một phần quan trọng để ORR quyết định automation đã sẵn sàng tham gia vận hành production.
