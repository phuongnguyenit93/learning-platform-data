# Giới hạn phạm vi và điều kiện dừng của hành động tự phục hồi

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Công cụ và tự động hóa

Tự phục hồi (self-healing) giúp hệ thống tự phát hiện một số trạng thái bất thường và thực hiện hành động khôi phục đã được định nghĩa trước, chẳng hạn thay thế một replica lỗi, chuyển traffic khỏi một instance không khỏe hoặc điều chỉnh số worker trong giới hạn an toàn. Tự động hóa có thể rút ngắn thời gian phản ứng và giảm tải cho người trực, nhưng một hành động tự phục hồi không có giới hạn rõ ràng có thể khuếch đại sự cố: restart đồng loạt, tạo retry storm, làm cạn capacity còn lại hoặc thay đổi dữ liệu ngoài phạm vi dự kiến.

Vì vậy, mỗi hành động tự phục hồi phải có **phạm vi được phép, điều kiện bắt đầu, giới hạn tác động, tiêu chí thành công và điều kiện dừng**. Hệ thống phải biết khi nào được tự hành động, hành động tối đa tới đâu, khi nào phải dừng và chuyển quyền quyết định cho con người. Mục tiêu là phục hồi có kiểm soát, giữ an toàn cho người dùng và bảo vệ phần hệ thống còn hoạt động.

Bài học này thuộc năng lực quản lý sự cố dịch vụ: phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem, cải tiến runbook và diễn tập. Tự động hóa tự phục hồi cần được thiết kế như một phần của cơ chế ứng phó, có quan sát, kiểm toán và quyền can thiệp rõ ràng.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích lợi ích và rủi ro của hành động tự phục hồi trong môi trường dịch vụ.
2. Xác định phạm vi mục tiêu, blast radius và các tài nguyên không được phép tác động.
3. Thiết kế preconditions, invariants, giới hạn số lần thử, tốc độ và thời gian chạy.
4. Định nghĩa stop conditions dựa trên thành công, thất bại, tác động phụ và chất lượng telemetry.
5. Sử dụng circuit breaker, cooldown, deduplication, idempotency và concurrency limit để tránh khuếch đại lỗi.
6. Phân biệt hành động tự động được phép với hành động cần phê duyệt hoặc điều phối của Incident Commander.
7. Ghi log, metric, quyết định và kết quả để có thể kiểm toán và cải tiến.
8. Kiểm thử hành động trong điều kiện bình thường, lỗi một phần, telemetry thiếu và tình huống vượt giới hạn.

## 2. Hành động tự phục hồi là gì?

Hành động tự phục hồi là một thao tác tự động được kích hoạt khi hệ thống phát hiện điều kiện đã định nghĩa và thực hiện một thay đổi nhằm khôi phục hoặc duy trì dịch vụ. Ví dụ:

- Thay thế một pod không vượt qua readiness/liveness policy.
- Chuyển traffic khỏi một instance có lỗi health check.
- Tăng số worker trong giới hạn capacity đã phê duyệt.
- Mở circuit breaker để ngăn request tiếp tục tới dependency đang lỗi.
- Tạm ngừng consumer hoặc giảm tốc độ xử lý khi downstream không đáp ứng.
- Rollback một rollout khi canary gate phát hiện SLI vượt ngưỡng.
- Chuyển sang replica hoặc region dự phòng theo quy trình đã diễn tập.

Không phải mọi automation đều là self-healing. Một tác vụ gửi thông báo, tạo ticket hoặc thu thập snapshot chủ yếu hỗ trợ người vận hành. Một tác vụ thay đổi trạng thái production cần được xem là hành động có tác động và phải có guardrail tương xứng.

### Phân loại theo mức độ tác động

| Mức | Ví dụ | Cách kiểm soát gợi ý |
|---|---|---|
| **Read-only / observe** | Thu thập metrics, mở trace, chụp trạng thái | Quyền đọc, time limit và bảo vệ dữ liệu |
| **Low-impact reversible** | Đánh dấu instance unhealthy, ngừng nhận traffic mới trên một instance | Allowlist, health verification và rollback |
| **Bounded state change** | Restart một replica, tăng worker trong giới hạn | Giới hạn target, concurrency, retry và cooldown |
| **High-impact change** | Rollback diện rộng, failover region, thay đổi routing toàn dịch vụ | Phê duyệt, canary, điều phối incident và kế hoạch hoàn tác |
| **Data-affecting / hard to reverse** | Replay giao dịch, sửa dữ liệu, xóa queue hoặc thay schema | Quy trình riêng, phê duyệt có thẩm quyền và kiểm soát nhiều lớp; không tự động hóa tùy tiện |

Mức tác động phụ thuộc kiến trúc và workload. Restart một worker stateless có thể ít rủi ro; restart một tiến trình giữ state hoặc đang xử lý giao dịch có thể gây hậu quả lớn.

## 3. Nguyên tắc thiết kế guardrail

### 3.1. Giới hạn blast radius trước khi tối ưu tốc độ

Xác định chính xác automation được tác động tới service, cluster, namespace, region, tenant hoặc nhóm instance nào. Bắt đầu với phạm vi nhỏ nhất đủ giải quyết triệu chứng. Mở rộng phạm vi chỉ khi kết quả và điều kiện an toàn cho phép.

Không dùng wildcard rộng hoặc selector không được kiểm chứng cho thao tác có tác động. Một nhãn sai có thể khiến automation chạm vào hệ thống ngoài dự kiến.

### 3.2. Fail safe khi không đủ dữ liệu

Nếu telemetry cần thiết bị stale, mất kết nối hoặc không thể xác định target, automation nên dừng hoặc chuyển sang trạng thái an toàn theo thiết kế. Không giả định missing là healthy hoặc coi dữ liệu cũ là trạng thái hiện tại.

### 3.3. Một lần hành động phải có giới hạn

Mỗi lần chạy cần giới hạn số target, concurrency, số lần retry, tổng thời gian và mức thay đổi tối đa. Không để một controller lặp vô hạn hoặc liên tục mở rộng phạm vi vì điều kiện kích hoạt vẫn còn.

### 3.4. Có đường dừng và quyền can thiệp

Phải có cách dừng tự động hóa, vô hiệu hóa rule hoặc chuyển sang manual mode. Người trực và Incident Commander cần biết automation đang chạy, tác động tới đâu và cách dừng theo policy.

### 3.5. Tách phát hiện khỏi quyết định hành động

Một alert có thể kích hoạt việc thu thập dữ liệu, nhưng không phải mọi alert đều đủ điều kiện cho thay đổi production. Giữa trigger và action cần có bước xác minh preconditions, policy và phạm vi.

### 3.6. Không để automation tự mở rộng quyền

Hành động chỉ được thực hiện trong quyền đã cấp. Không tự lấy credential rộng hơn, vượt namespace/region allowlist hoặc bỏ qua approval vì đang có incident.

## 4. Xác định phạm vi hành động

Trước khi bật automation, ghi rõ target và ranh giới.

| Chiều phạm vi | Câu hỏi cần trả lời | Ví dụ giới hạn |
|---|---|---|
| **Service** | Service nào được phép tác động? | Chỉ checkout-api |
| **Environment** | Có áp dụng production, staging hay development? | Chỉ production cluster đã đăng ký |
| **Cluster / namespace** | Automation được phép thay đổi ở đâu? | Namespace commerce, cluster được allowlist |
| **Region / zone** | Có được tác động nhiều vùng cùng lúc? | Một region tại một thời điểm |
| **Instance / replica** | Tối đa bao nhiêu target mỗi lần? | Một replica trong một pool |
| **Tenant / customer segment** | Có thể ảnh hưởng nhóm khách nào? | Chỉ tenant thử nghiệm hoặc canary cohort |
| **Traffic share** | Tối đa bao nhiêu lưu lượng bị chuyển? | Một phần traffic theo rollout policy |
| **Time window** | Khi nào automation được phép chạy? | Trong thời gian policy còn hiệu lực |
| **Action class** | Loại thao tác nào được cho phép? | Restart bounded; không sửa dữ liệu |
| **Owner / approver** | Ai sở hữu và ai phê duyệt? | Service owner và duty approver theo policy |

### Blast radius và thứ tự mở rộng

Một chiến lược an toàn thường bắt đầu từ một target hoặc một phần traffic nhỏ, quan sát kết quả, rồi mới cân nhắc bước tiếp theo. Ví dụ:

1. Tác động một replica đã được xác định không khỏe.
2. Chờ readiness và request metrics ổn định.
3. Kiểm tra capacity còn lại và error rate của pool.
4. Chỉ tiếp tục với target tiếp theo nếu mọi guardrail vẫn đạt.
5. Dừng và escalates nếu lỗi lan rộng hoặc capacity giảm dưới ngưỡng.

Không được hiểu “từng bước” là luôn an toàn. Nếu một replica là thành phần duy nhất còn phục vụ một partition, ngay cả thao tác đơn lẻ cũng có thể gây outage. Phải hiểu topology, redundancy và workload trước khi đặt giới hạn.

## 5. Preconditions: điều kiện bắt buộc trước khi chạy

Precondition là điều kiện phải đúng trước khi action được phép bắt đầu. Nếu bất kỳ điều kiện quan trọng nào không đạt hoặc không thể xác minh, automation không được tự ý tiếp tục.

### Các nhóm preconditions

**Danh tính và phạm vi**

- Target thuộc allowlist và đúng environment.
- Service/namespace/region được xác định rõ.
- Action đang được phép theo policy hiện hành.
- Không có maintenance lock hoặc freeze cấm thay đổi.

**Chất lượng tín hiệu**

- Trigger được xác nhận qua nguồn dữ liệu đủ mới.
- Triệu chứng tồn tại đủ lâu hoặc có nhiều tín hiệu độc lập theo policy.
- Không phải lỗi của monitoring pipeline hoặc một mẫu đơn lẻ.
- Query và labels có dữ liệu đầy đủ cho target.

**Sức khỏe và capacity**

- Hệ thống còn đủ replica/capacity sau hành động dự kiến.
- Dependency thiết yếu đang ở trạng thái cho phép.
- Không có rollout, migration hoặc thao tác xung đột.
- Không vượt giới hạn error budget hoặc protection policy.

**Quyền và phê duyệt**

- Service account chỉ có quyền tối thiểu cần thiết.
- Approval có hiệu lực nếu action thuộc loại cần phê duyệt.
- Người chịu trách nhiệm và escalation path đang xác định được.
- Automation chưa bị disable hoặc kill switch kích hoạt.

### Ví dụ precondition

Trước khi tự động thay thế một replica, hệ thống có thể yêu cầu:

- Replica thuộc đúng deployment được quản lý.
- Replica đã fail health check liên tiếp theo policy.
- Pool còn đủ số replica healthy để phục vụ tải.
- Không có migration hoặc rollout khác đang chiếm quyền thay đổi.
- Action chưa chạy cho cùng target trong cooldown window.
- Telemetry và control plane còn hoạt động bình thường.

Các con số cụ thể phải được service owner xác định dựa trên capacity, SLO, failure mode và diễn tập; không sao chép ngưỡng chung từ ví dụ.

## 6. Invariants: điều kiện phải luôn được giữ

Preconditions kiểm tra trước khi chạy; invariants là các thuộc tính phải được duy trì trong suốt quá trình. Nếu invariant bị vi phạm, automation cần dừng hoặc chuyển sang trạng thái an toàn.

Ví dụ:

- Không giảm số replica healthy dưới mức tối thiểu đã phê duyệt.
- Không chuyển toàn bộ traffic khỏi một region nếu region đích chưa có capacity.
- Không thực hiện hai thay đổi cùng lúc trên cùng failure domain.
- Không làm mất dữ liệu đang xử lý hoặc phá vỡ thứ tự giao dịch.
- Không restart đồng loạt các consumer trong cùng một partition group.
- Không vượt mức concurrency hoặc rate limit của dependency.
- Không thay đổi resource ngoài allowlist.
- Không xóa hoặc ghi đè evidence cần cho điều tra incident.

### Invariant cần đo được

Một câu như “không làm dịch vụ xấu đi” quá mơ hồ. Hãy chuyển thành điều kiện đo được, ví dụ:

- Số replica healthy luôn lớn hơn hoặc bằng mức tối thiểu đã xác định.
- Queue oldest-message age không vượt ngưỡng bảo vệ.
- Error rate không vượt stop threshold trong cửa sổ đánh giá.
- Tỷ lệ traffic chuyển đi không vượt giới hạn rollout.
- Không có dấu hiệu tăng duplicate transaction hoặc failed commit.

Mỗi invariant cần có nguồn dữ liệu, độ mới, cửa sổ đánh giá và hành vi khi không thể đo.

## 7. Stop conditions: khi nào phải dừng?

Stop condition là điều kiện làm automation ngừng thực hiện thêm hành động. Nó cần được định nghĩa trước khi bật automation, không đợi đến khi incident xảy ra mới nghĩ ra.

### 7.1. Điều kiện dừng vì đã đạt mục tiêu

- Triệu chứng đã được cải thiện theo tiêu chí đã định.
- Health check và SLI đã ổn định trong cửa sổ quan sát cần thiết.
- Số lần hành động cần thiết đã hoàn thành.
- Target đã đạt trạng thái mong muốn.

Khi thành công, dừng automation và chuyển sang monitoring/verification. Không tiếp tục restart hoặc scale chỉ vì trigger cũ chưa kịp clear.

### 7.2. Điều kiện dừng vì không hiệu quả

- Hành động không cải thiện metric mục tiêu sau số lần thử tối đa.
- Cùng một target liên tục quay lại trạng thái lỗi.
- Kết quả không nhất quán hoặc không thể xác minh.
- Dependency vẫn lỗi dù local service đã được phục hồi.
- Action lặp lại mà không thay đổi trạng thái thực tế.

Khi đó, chuyển sang điều tra hoặc gọi owner. Không tăng số lần retry vô hạn.

### 7.3. Điều kiện dừng vì tác động phụ

- Error rate hoặc latency của pool tăng sau action.
- Capacity healthy giảm dưới ngưỡng.
- Queue backlog hoặc oldest-message age tăng nhanh.
- Dependency bị quá tải hoặc rate limit.
- Có dấu hiệu duplicate processing, data loss hoặc trạng thái giao dịch không nhất quán.
- Một failure domain khác bắt đầu suy giảm.

### 7.4. Điều kiện dừng vì mất khả năng kiểm soát

- Telemetry, control plane hoặc quyền xác minh target không khả dụng.
- Target không còn thuộc allowlist hoặc cấu hình đã drift.
- Lock/concurrency lease bị mất.
- Có rollout, migration hoặc operator action xung đột.
- Incident Commander hoặc người có thẩm quyền yêu cầu dừng.
- Kill switch được kích hoạt.
- Hết thời gian tối đa của action hoặc policy không còn hiệu lực.

### 7.5. Dừng không có nghĩa là bỏ mặc dịch vụ

Sau khi dừng automation, hệ thống cần ghi lý do, giữ trạng thái an toàn và thông báo cho owner/on-call. Runbook phải chỉ rõ bước thủ công tiếp theo hoặc escalation path. Không tự chuyển sang một action khác có tác động lớn hơn khi chưa có quyền.

## 8. Giới hạn số lần thử, tốc độ và concurrency

Automation có thể khuếch đại sự cố khi nhiều controller cùng phản ứng với một triệu chứng.

Các giới hạn cần xem xét:

- **Max attempts:** số lần thử tối đa cho cùng target trong một incident hoặc cửa sổ.
- **Cooldown:** khoảng nghỉ tối thiểu giữa hai lần action.
- **Rate limit:** số action tối đa trong một đơn vị thời gian.
- **Concurrency limit:** số action chạy đồng thời.
- **Global budget:** tổng thay đổi tối đa cho một service hoặc failure domain.
- **Deadline / TTL:** thời gian tối đa một action được phép chạy.
- **Backoff:** thời gian chờ tăng dần giữa các lần retry, nếu retry phù hợp.

Các giới hạn phải phối hợp với nhau. Ví dụ, giới hạn một action mỗi phút vẫn có thể tạo ra nhiều thay đổi nếu có hàng chục controller độc lập. Cần giới hạn cả theo target, service và failure domain.

### Tránh retry storm

- Dùng exponential backoff có jitter khi phù hợp.
- Deduplicate các trigger cùng nguyên nhân.
- Gắn idempotency key hoặc operation ID để tránh chạy lặp.
- Không retry lỗi không thể khắc phục bằng retry.
- Tách retry cho thao tác điều khiển khỏi retry của request nghiệp vụ.
- Dùng circuit breaker cho dependency không đáp ứng.
- Đặt giới hạn tổng thời gian và số lần retry.

Một action bị timeout ở phía gọi không có nghĩa action chưa xảy ra ở phía đích. Trước khi retry, kiểm tra operation status hoặc idempotency key để tránh thực hiện trùng.

## 9. Circuit breaker, cooldown và kill switch

Ba cơ chế này giải quyết các vấn đề khác nhau.

| Cơ chế | Mục đích | Khi kích hoạt |
|---|---|---|
| **Circuit breaker** | Ngăn tiếp tục gọi một hành động hoặc dependency đang thất bại | Tỷ lệ lỗi hoặc timeout vượt điều kiện policy |
| **Cooldown** | Ngăn action lặp quá nhanh sau một lần chạy | Sau khi action kết thúc hoặc trạng thái target vừa thay đổi |
| **Kill switch** | Tắt khả năng tự động thực hiện action ngay lập tức | Operator/IC phát hiện rủi ro hoặc automation hoạt động sai |

Circuit breaker cần có trạng thái rõ, ví dụ closed (cho phép), open (chặn) và half-open (thử có kiểm soát). Thời gian chuyển trạng thái và số phép thử phải dựa trên failure mode, không chọn tùy ý.

Kill switch cần:

- Có thể kích hoạt bởi người được phân quyền.
- Được kiểm tra trong mọi đường thực thi action.
- Có audit log và thông báo.
- Không phụ thuộc duy nhất vào chính automation đang gặp lỗi.
- Có cách xác nhận đã dừng tất cả action đang chờ hoặc đang chạy.
- Có quy trình bật lại với review và điều kiện rõ.

Cooldown không thay thế stop condition; circuit breaker không thay thế kiểm tra blast radius; kill switch không thay thế kế hoạch vận hành thủ công.

## 10. Phân biệt tự động hoàn toàn và human-in-the-loop

Không phải action nào cũng nên tự động thực hiện.

| Cách vận hành | Mô tả | Phù hợp với |
|---|---|---|
| **Automatic** | Hệ thống tự xác minh preconditions và chạy action trong giới hạn | Thao tác lặp lại, ít rủi ro, có thể đảo ngược và đã diễn tập |
| **Human approval** | Automation đề xuất action và chờ người có thẩm quyền xác nhận | Thay đổi có tác động đáng kể hoặc cần ngữ cảnh vận hành |
| **Human initiated** | Người trực chọn action từ runbook, automation thực hiện có guardrail | Tình huống cần phán đoán nhưng thao tác có thể chuẩn hóa |
| **Manual only** | Người có chuyên môn thực hiện theo quy trình riêng | Thao tác dữ liệu, khó đảo ngược hoặc có rủi ro cao |

Approval cần có context: target, phạm vi, lý do, dự kiến tác động, stop condition, rollback và thời hạn phê duyệt. Một nút approve không có thông tin sẽ biến human-in-the-loop thành thao tác hình thức.

Nếu người phê duyệt không phản hồi hoặc approval hết hạn, automation phải dừng ở trạng thái chờ hoặc escalates theo policy. Không tự hiểu im lặng là đồng ý.

## 11. Trình tự thực thi an toàn

Một action tự phục hồi có thể dùng trình tự sau:

1. Nhận trigger và gắn incident/event ID.
2. Deduplicate để tránh nhiều trigger cùng khởi động một action.
3. Xác minh telemetry mới, target và environment.
4. Kiểm tra preconditions, allowlist, invariants và maintenance lock.
5. Tính blast radius và giới hạn số target.
6. Yêu cầu approval nếu action cần con người xác nhận.
7. Ghi operation ID, owner và trạng thái trước khi thay đổi.
8. Thực hiện một bước bounded.
9. Quan sát kết quả và tác động phụ trong cửa sổ đã định.
10. Dừng khi thành công, stop condition xảy ra hoặc hết budget.
11. Ghi kết quả, thông báo và chuyển người nếu cần.

~~~mermaid
flowchart TD
    A["Trigger / alert"] --> B["Deduplicate và xác minh telemetry"]
    B --> C{"Target và preconditions hợp lệ?"}
    C -- "Không" --> X["Không thực hiện; ghi lý do và notify"]
    C -- "Có" --> D["Kiểm tra blast radius, invariants và budget"]
    D --> E{"Cần human approval?"}
    E -- "Có" --> F{"Đã được phê duyệt còn hiệu lực?"}
    F -- "Không" --> X
    F -- "Có" --> G["Thực hiện bounded action"]
    E -- "Không" --> G
    G --> H["Quan sát SLI, health và tác động phụ"]
    H --> I{"Stop condition hoặc mục tiêu đạt?"}
    I -- "Thành công" --> J["Dừng; xác minh và ghi kết quả"]
    I -- "Rủi ro / không hiệu quả" --> K["Dừng; circuit break và escalate"]
    I -- "Còn trong giới hạn" --> L{"Còn action budget?"}
    L -- "Có" --> G
    L -- "Không" --> K
~~~

Trình tự này cần được triển khai trong control plane hoặc automation framework phù hợp. Không dựa vào một script đơn lẻ thiếu cơ chế lock, audit, retry budget và kill switch cho hành động có tác động lớn.

## 12. Ví dụ: tự phục hồi một replica Kubernetes

Giả sử một service có nhiều replica và một pod không vượt qua health check. Automation có thể thay thế replica đó nếu policy cho phép.

### Preconditions

- Pod thuộc deployment và namespace đã allowlist.
- Pod không healthy qua nhiều lần kiểm tra theo policy.
- Deployment còn đủ replica healthy và capacity.
- Không có rollout hoặc migration xung đột.
- Control plane và telemetry đang hoạt động.
- Action cho target này chưa chạy trong cooldown.

### Giới hạn

- Chỉ một pod trong một failure domain tại một thời điểm.
- Không tác động pod đang giữ state hoặc xử lý công việc không thể retry an toàn.
- Không giảm replica healthy dưới mức tối thiểu.
- Không chạy lặp quá max attempts.
- Có operation ID và audit record.

### Stop conditions

- Pod thay thế không trở nên Ready trong thời gian cho phép.
- Error rate của service tăng hoặc capacity giảm dưới ngưỡng.
- Nhiều pod cùng chuyển unhealthy.
- Cluster API không phản hồi hoặc trạng thái target không xác định.
- Có yêu cầu dừng từ operator/IC.

Nếu action dừng, ghi trạng thái và chuyển cho on-call kiểm tra node, image, resource pressure hoặc dependency. Không tiếp tục xóa/recreate nhiều pod để “thử cho đến khi chạy”.

## 13. Ví dụ: tự động chuyển traffic khỏi một region

Đây là action có blast radius lớn hơn vì ảnh hưởng nhiều người dùng và phụ thuộc vào capacity region đích.

Trước khi thực hiện, cần xác minh:

- Region nguồn có triệu chứng thật và nguồn dữ liệu độc lập hỗ trợ.
- Region đích khỏe, có đủ capacity và dependency tương ứng.
- DNS, routing, session, data replication và consistency đáp ứng điều kiện failover.
- Traffic shift có thể thực hiện theo từng bước.
- Có giới hạn phần trăm traffic và concurrency.
- Có người phê duyệt nếu policy yêu cầu.

Sau mỗi bước chuyển, kiểm tra error rate, latency, saturation, business success và trạng thái dữ liệu. Dừng nếu region đích suy giảm, error rate tổng tăng, replication lag vượt ngưỡng hoặc phát hiện rủi ro consistency.

Không tự động failback ngay khi region nguồn báo healthy. Failback có thể gây dao động traffic và tạo thêm sự cố. Chỉ thực hiện theo điều kiện ổn định, kiểm tra dữ liệu và quy trình phê duyệt đã diễn tập.

## 14. Ví dụ: tự động scale worker khi backlog tăng

Scale worker có thể giảm backlog, nhưng nếu downstream đang quá tải, tăng consumer có thể làm tình hình xấu hơn.

### Điều kiện bắt đầu

- Backlog và oldest-message age tăng theo ngưỡng đã xác định.
- Consumer healthy và xử lý được message.
- Downstream dependency còn capacity.
- Có thể tăng worker trong giới hạn resource quota.
- Không có maintenance hoặc scaling action xung đột.

### Guardrail

- Min/max replica.
- Max scale step.
- Cooldown giữa các bước.
- Giới hạn concurrent consumer theo partition.
- Dependency rate limit.
- Error rate và retry rate của consumer.
- Queue age và duplicate processing signal.

### Điều kiện dừng

- Downstream latency/error vượt ngưỡng.
- Retry hoặc dead-letter rate tăng mạnh.
- Backlog không giảm sau số bước tối đa.
- Capacity node hoặc quota không còn đủ.
- Có dấu hiệu message được xử lý lặp hoặc mất thứ tự.

Nếu backlog vẫn tăng sau khi đạt max worker, cần điều tra throughput, lock, downstream hoặc message poison. Không tiếp tục tăng replica ngoài giới hạn để che giấu bottleneck.

## 15. Mẫu policy cho một hành động tự phục hồi

Mẫu YAML dưới đây minh họa cấu trúc policy, không phải cấu hình sẵn để áp dụng production. Tên metric, ngưỡng, target, quyền và action phải được service owner xác nhận và kiểm thử.

~~~yaml
automation_id: self-heal-checkout-replica
service: checkout-api
environment: production
owner: checkout-sre
action:
  type: replace_unhealthy_replica
  target_allowlist:
    cluster:
      - commerce-prod-a
    namespace:
      - checkout
  max_targets_per_run: 1
  max_concurrent_actions: 1
  max_attempts_per_target: 1
  cooldown: "policy-defined"
  execution_ttl: "policy-defined"
preconditions:
  - "target_is_allowlisted"
  - "telemetry_is_fresh"
  - "health_failure_confirmed"
  - "healthy_capacity_above_minimum"
  - "no_conflicting_rollout_or_migration"
invariants:
  - "healthy_replica_count >= service_minimum"
  - "error_rate_below_stop_threshold"
  - "no_data_integrity_signal"
stop_conditions:
  - "replacement_not_ready_before_deadline"
  - "service_error_rate_increases"
  - "healthy_capacity_below_minimum"
  - "telemetry_or_control_plane_unavailable"
  - "operator_or_incident_commander_stop"
approval:
  mode: "automatic_within_policy"
  escalation_on_policy_violation: true
observability:
  record_operation_id: true
  emit_audit_event: true
  record_before_after_metrics: true
  notify_on_stop: true
recovery:
  on_stop: "halt_and_escalate"
  manual_runbook: "approved-runbook-reference"
~~~

Không sao chép trực tiếp các giá trị minh họa. Policy thực cần schema validation, owner, version, review và test trong môi trường phù hợp.

## 16. Audit trail và khả năng quan sát automation

Mọi action có tác động cần để lại dấu vết đủ để người vận hành biết automation đã làm gì và vì sao.

### Thông tin cần ghi

- Automation ID, version và policy revision.
- Trigger/event ID và nguồn dữ liệu.
- Thời gian bắt đầu/kết thúc, event time và execution time.
- Target chính xác và blast radius dự kiến/thực tế.
- Preconditions và invariants đã kiểm tra.
- Approval, người phê duyệt và thời hạn.
- Operation ID, attempt count và trạng thái từng bước.
- Metric trước/sau và kết quả health check.
- Stop condition nào đã xảy ra.
- Lý do dừng, action tiếp theo và người được thông báo.

Không ghi secret, token hoặc payload nhạy cảm vào audit log. Dùng identity và reference có kiểm soát quyền.

### Metrics cho automation

Theo dõi:

- Số lần action được trigger, chạy, thành công, thất bại và bị dừng.
- Tỷ lệ action dừng do precondition hoặc stop condition.
- Số lần retry và action deduplicated.
- Thời gian từ trigger tới action và từ action tới kết quả.
- Số lần vượt budget hoặc cần human escalation.
- Tỷ lệ action có tác động phụ.
- Tỷ lệ tự phục hồi thành công được xác nhận bởi SLI.
- Số lần automation bị disable hoặc kill switch kích hoạt.

Không tối ưu chỉ theo số action tự động thành công. Một automation có tỷ lệ chạy cao nhưng gây thêm sự cố hoặc che giấu lỗi gốc là automation kém an toàn.

## 17. Kiểm thử guardrail trước khi bật production

### Các cấp kiểm thử

1. **Unit test:** kiểm tra logic precondition, scope selector, retry budget và stop condition.
2. **Simulation:** chạy trên dữ liệu giả lập để xem action sẽ chọn target nào và dừng ở đâu.
3. **Staging test:** kiểm tra quyền, API, telemetry và hành vi thực tế trong môi trường không ảnh hưởng người dùng.
4. **Failure injection / game day:** mô phỏng lỗi một phần, dependency chậm, telemetry mất, control plane gián đoạn và action lặp.
5. **Canary enablement:** bật cho một phạm vi nhỏ, có người giám sát và tiêu chí rollback.
6. **Post-enable review:** kiểm tra audit, metrics, false trigger, stop behavior và tác động thực.

### Các tình huống cần thử

| Tình huống | Hành vi mong đợi |
|---|---|
| Trigger bình thường và target hợp lệ | Chạy bounded action |
| Target ngoài allowlist | Từ chối, ghi lý do |
| Telemetry stale hoặc missing | Không chạy action; báo observability gap |
| Nhiều trigger cùng lúc | Deduplicate và giới hạn concurrency |
| Action không cải thiện triệu chứng | Dừng khi hết attempt budget |
| Dependency suy giảm trong lúc chạy | Stop theo invariant và escalate |
| Operator kích hoạt kill switch | Ngừng action mới và xử lý action đang chạy theo safe stop |
| Approval hết hạn | Không thực hiện |
| Control plane mất kết nối | Chuyển trạng thái an toàn, không giả định action thành công |
| Target thay đổi giữa pre-check và execution | Revalidate trước khi thay đổi |

### Kiểm thử đường dừng quan trọng như kiểm thử đường thành công

Một automation chỉ được coi là sẵn sàng khi chứng minh được nó dừng đúng lúc. Cần kiểm tra stop condition không bị bỏ qua do exception, timeout, retry hoặc đường thực thi phụ. Kill switch phải được thử độc lập với logic trigger.

## 18. Tích hợp với Incident Command và runbook

Automation không tự thay thế Incident Commander. IC cần biết:

- Automation nào đang được bật và version policy nào có hiệu lực.
- Trigger nào đã kích hoạt và target nào đã bị tác động.
- Action đang chạy, đã hoàn thành hay đã dừng.
- Stop condition và invariant nào đã bị chạm tới.
- Có cần người phê duyệt, owner kỹ thuật hoặc escalation không.
- Cách tắt automation và cách tiếp tục thủ công.

Runbook cần có mục “Automation behavior” với tên automation, phạm vi, trigger, giới hạn, stop conditions, link dashboard/audit, kill switch procedure và manual fallback. Nếu automation không thể chạy do precondition fail, runbook phải chỉ cách kiểm tra và chuyển cấp.

Trong incident đang được điều phối, thay đổi policy hoặc mở rộng blast radius cần theo change/approval process. Không sửa guardrail trực tiếp giữa incident nếu không có người chịu trách nhiệm và ghi nhận quyết định.

## 19. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Trigger một lần là restart mọi replica | Mất capacity và tạo outage thứ cấp | Giới hạn target, concurrency và progressive action |
| Không có max attempts | Retry loop hoặc restart loop | Attempt budget, cooldown và circuit breaker |
| Coi telemetry missing là healthy | Hành động dựa trên trạng thái không biết | Fail safe và dùng nguồn thay thế |
| Không kiểm tra dependency | Tăng tải lên dependency đang suy giảm | Preconditions và dependency stop threshold |
| Không có kill switch | Khó ngăn automation sai đang tiếp diễn | Kill switch độc lập, được test |
| Retry khi timeout mà không kiểm tra operation status | Thực hiện trùng hành động | Idempotency key và operation lookup |
| Không ghi target thực tế | Không biết blast radius sau sự cố | Audit target và before/after state |
| Scale vô hạn khi backlog tăng | Cạn quota, làm downstream quá tải | Max replicas, rate limit và dependency guardrail |
| Tự động failback ngay khi source healthy | Traffic dao động, data inconsistency | Stability window và approval |
| Không có manual fallback | Khi automation dừng, người trực không biết làm gì | Runbook và escalation path |
| Chỉ test happy path | Stop condition có thể không hoạt động | Failure injection và test từng đường dừng |
| Tự động sửa dữ liệu khó đảo ngược | Mở rộng tác động và mất khả năng phục hồi | Quy trình riêng, human approval và kiểm soát nhiều lớp |

## 20. Bài tập tự kiểm tra

**Câu 1.** Một pod liên tục fail health check. Automation có thể restart tất cả pod của deployment cùng lúc không?

**Gợi ý:** Không nên nếu chưa chứng minh capacity và topology cho phép. Giới hạn target/concurrency, kiểm tra replica healthy tối thiểu, progressive action và stop condition.

**Câu 2.** Automation không nhận được metrics mới nhưng trigger cũ vẫn firing. Có nên tiếp tục action dựa trên giá trị cuối cùng không?

**Gợi ý:** Không. Dữ liệu stale không chứng minh trạng thái hiện tại. Dừng action, ghi observability gap và chuyển sang nguồn xác minh khác hoặc người trực.

**Câu 3.** Scale worker làm backlog giảm nhưng downstream error tăng. Tiếp tục scale có hợp lý không?

**Gợi ý:** Không nếu dependency invariant hoặc stop threshold đã bị vi phạm. Dừng scale, bảo vệ downstream, kiểm tra throughput và phối hợp owner.

**Câu 4.** Action timeout ở client nhưng server có thể đã thực hiện thành công. Có nên retry ngay?

**Gợi ý:** Trước tiên kiểm tra operation status hoặc idempotency key. Timeout không chứng minh action chưa xảy ra; retry mù có thể gây thay đổi trùng lặp.

**Câu 5.** Một automation đã chạy ổn định nhiều tháng. Có cần test kill switch và stop conditions sau khi đổi metric hoặc policy không?

**Gợi ý:** Có. Thay đổi metric, selector, dependency, quyền hoặc policy có thể làm guardrail mất hiệu lực. Cần regression test và review trước khi phát hành version mới.

## 21. Checklist thiết kế và vận hành self-healing

- [ ] Mục tiêu phục hồi và failure mode được mô tả rõ.
- [ ] Service, environment, target và allowlist được xác định.
- [ ] Blast radius tối đa được giới hạn và có cơ sở capacity.
- [ ] Preconditions kiểm tra trigger, telemetry, quyền và trạng thái xung đột.
- [ ] Invariants đo được và có nguồn dữ liệu.
- [ ] Stop conditions bao gồm thành công, không hiệu quả, tác động phụ và mất khả năng kiểm soát.
- [ ] Có max attempts, cooldown, rate limit, concurrency và execution TTL.
- [ ] Có deduplication và idempotency phù hợp.
- [ ] Circuit breaker và kill switch được triển khai, kiểm thử.
- [ ] Human approval được yêu cầu với action có rủi ro tương ứng.
- [ ] Quyền automation tuân theo least privilege.
- [ ] Audit trail ghi policy, target, operation, kết quả và lý do dừng.
- [ ] Có dashboard theo dõi action và tác động lên SLI.
- [ ] Đã test stale telemetry, dependency failure, duplicate trigger và control plane loss.
- [ ] Runbook có manual fallback và escalation path.
- [ ] Incident Commander biết cách theo dõi và yêu cầu dừng automation.
- [ ] Policy có owner, version, review date và quy trình thay đổi.

**Đầu ra của một hành động tự phục hồi an toàn** không chỉ là hệ thống tự chạy được khi có lỗi. Nó phải biết mình được phép làm gì, tác động tối đa tới đâu, điều kiện nào phải luôn được giữ, khi nào phải dừng và ai sẽ tiếp nhận sau khi dừng. Guardrail tốt giúp automation giảm thời gian phục hồi mà không biến một lỗi cục bộ thành sự cố diện rộng.
