# Diễn tập lỗi có kiểm soát trong môi trường được phép

Một hệ thống có thể chạy ổn định trong điều kiện bình thường nhưng thất bại khi dependency chậm, mạng mất gói, node khởi động lại hoặc notification provider không phản hồi. Kiểm tra chức năng và load test không luôn bộc lộ được những tình huống này. Diễn tập lỗi có kiểm soát (controlled fault injection) chủ động tạo một lỗi có phạm vi giới hạn để xác minh hệ thống, cảnh báo và đội trực phản ứng đúng như thiết kế.

Diễn tập chỉ có giá trị khi có quyền thực hiện, mục tiêu rõ, giới hạn tác động, tín hiệu quan sát và điều kiện dừng. Một thao tác gây lỗi không có kế hoạch khôi phục có thể biến bài kiểm thử thành incident thật. Vì vậy, mọi thí nghiệm phải chạy trong môi trường được phép, với đối tượng và khoảng thời gian đã xác định; thử nghiệm trên production chỉ được tiến hành theo quy trình phê duyệt riêng, có blast radius nhỏ và người chịu trách nhiệm trực tiếp.

Sau bài học này, bạn có thể:

- Xác định mục tiêu, giả thuyết và steady state trước khi tạo lỗi.
- Phân biệt kiểm thử chức năng, fault injection, chaos engineering và diễn tập incident.
- Chọn môi trường, workload và dependency phù hợp với mức rủi ro.
- Thiết kế giới hạn blast radius, thời lượng, tỷ lệ tác động và kill switch.
- Diễn tập lỗi mạng, dependency, process, tài nguyên và notification theo cách có kiểm soát.
- Theo dõi SLI, alert, logs, traces và hành vi failover trong lúc thử nghiệm.
- Dừng thí nghiệm khi điều kiện an toàn không còn đúng và khôi phục hệ thống.
- Đánh giá kết quả, ghi bằng chứng và chuyển phát hiện thành cải tiến.

## 1. Diễn tập lỗi có kiểm soát là gì?

Fault injection là việc chủ động đưa một điều kiện lỗi vào một thành phần để quan sát hành vi của hệ thống. Ví dụ, trong staging có thể tạo độ trễ cho kết nối tới dependency giả lập, dừng một replica thử nghiệm hoặc làm receiver kiểm thử trả lỗi tạm thời.

Controlled fault injection có thêm các ràng buộc vận hành:

- Phạm vi đối tượng được xác định trước.
- Môi trường và quyền thực hiện được xác nhận.
- Tác động tối đa có giới hạn.
- Có baseline và tiêu chí thành công.
- Có người theo dõi và quyền dừng.
- Có cách khôi phục đã được thử hoặc kiểm chứng.
- Có log và bằng chứng để đánh giá sau thử nghiệm.

Chaos engineering là cách tiếp cận có hệ thống hơn: liên tục kiểm chứng các giả định về khả năng chịu lỗi trong những điều kiện thực tế, thay vì chỉ chạy một bài thử đơn lẻ. Fault injection là một kỹ thuật thường dùng trong chaos engineering; một lần diễn tập không tự động trở thành chương trình chaos engineering hoàn chỉnh.

### Phân biệt các hoạt động

| Hoạt động | Mục tiêu | Ví dụ |
|---|---|---|
| Functional test | Xác minh chức năng đúng với đầu vào hợp lệ và lỗi dự kiến. | API trả 503 khi dependency giả lập từ chối kết nối. |
| Load/stress test | Xác minh hiệu năng và giới hạn tải. | Tăng số request trong môi trường test để đo throughput. |
| Fault injection | Tạo một lỗi cụ thể để quan sát phản ứng. | Thêm latency vào một dependency test. |
| Resilience test | Kiểm tra hệ thống duy trì hoặc phục hồi dịch vụ khi lỗi xảy ra. | Xác minh retry, timeout và fallback. |
| Game day | Diễn tập phối hợp kỹ thuật và con người theo kịch bản incident. | Đội trực nhận alert, triage và thực hiện runbook trong staging. |
| Chaos engineering | Xây dựng giả thuyết và kiểm chứng liên tục khả năng chịu lỗi trong giới hạn an toàn. | Thí nghiệm có kiểm soát theo lịch, có quan sát và học hỏi. |

## 2. Bắt đầu bằng giả thuyết, không bắt đầu bằng thao tác gây lỗi

Một thí nghiệm tốt trả lời một câu hỏi có thể kiểm chứng. Ví dụ:

> Khi dependency thanh toán ở staging tăng latency trong 90 giây, checkout phải giữ error ratio dưới ngưỡng đã định, timeout request đúng hạn, phát alert có thể hành động và không tạo retry storm.

Giả thuyết này xác định:

- Dependency nào sẽ bị tác động.
- Môi trường và workload nào được phép tham gia.
- Loại lỗi và thời gian kéo dài.
- Hành vi mong đợi của ứng dụng.
- SLI và alert dùng để xác nhận.
- Điều kiện khiến thí nghiệm thất bại hoặc phải dừng.

Một giả thuyết mơ hồ như “xem hệ thống có chịu lỗi không” khó đánh giá vì không nêu trạng thái bình thường, phạm vi hay tiêu chí pass/fail.

### Mẫu giả thuyết

~~~text
Giả thuyết:
Khi một dependency test không phản hồi trong tối đa 60 giây,
checkout staging vẫn trả lỗi có kiểm soát, không treo request vô hạn,
không tăng retry vượt giới hạn và alert được route tới đội checkout.

Phạm vi:
- Environment: staging
- Service: checkout-canary
- Dependency: payment-simulator
- Tỷ lệ workload: tối đa 5%
- Thời lượng fault: tối đa 60 giây

Steady state:
- Request success ratio >= 99%
- p95 latency < 500 ms
- Queue age < 30 giây
- Không có alert critical đang firing

Kết quả mong đợi:
- Request timeout theo policy.
- Circuit breaker mở khi đủ điều kiện.
- Alert được tạo và tới receiver thử nghiệm.
- Không ảnh hưởng workload ngoài phạm vi.

Điều kiện dừng:
- Error ratio toàn staging vượt ngưỡng đã duyệt.
- p95 latency vượt ngưỡng nghiêm trọng.
- Có dấu hiệu ảnh hưởng production hoặc dependency dùng chung.
- Người điều phối yêu cầu dừng.
~~~

Các con số trên là ví dụ. Hãy chọn ngưỡng theo SLO, baseline và khả năng chịu lỗi của môi trường cụ thể.

## 3. Xác nhận quyền và môi trường trước khi thử

Tên môi trường có chữ staging hoặc test không tự chứng minh rằng nó an toàn. Staging có thể dùng chung database, identity provider, message broker, network hoặc notification channel với production. Cần kiểm tra dependency thật sự trước khi tạo lỗi.

### Phân loại môi trường

| Môi trường | Mức phù hợp | Điều kiện |
|---|---|---|
| Local/sandbox cô lập | Phù hợp cho thử nghiệm ban đầu. | Không kết nối tài nguyên dùng chung hoặc dữ liệu thật. |
| Dedicated test environment | Phù hợp cho fault injection lặp lại. | Có quota, ownership, dữ liệu thử và reset procedure. |
| Shared staging | Có thể dùng nếu được phê duyệt. | Xác định các đội cùng sử dụng và dependency dùng chung; thông báo cửa sổ thử nghiệm. |
| Pre-production gần production | Rủi ro cao hơn. | Có change approval, giới hạn tải và kiểm soát truy cập. |
| Production | Chỉ theo chương trình được phê duyệt riêng. | Có owner trực tiếp, blast radius tối thiểu, kill switch, rollback, stakeholder notification và tiêu chí dừng. |

Không thực hiện fault injection trên hệ thống, tài khoản, mạng hoặc dependency mà bạn không sở hữu hoặc không có ủy quyền rõ ràng. Nếu không xác định được owner hay phạm vi, dừng ở bước lập kế hoạch và xin phê duyệt.

### Kiểm tra dependency dùng chung

Trước khi thử, xác định:

- Database, cache, broker hoặc identity provider có được dùng chung với production không.
- DNS, network gateway, service mesh hoặc load balancer có phục vụ workload ngoài phạm vi không.
- Alert receiver có gửi tới pager hoặc chat production không.
- Storage, secret store và control plane có bị ảnh hưởng bởi thao tác không.
- Tài khoản thử nghiệm có quyền vượt khỏi namespace hoặc project dự kiến không.

Nếu một dependency dùng chung, hãy tạo dependency giả lập hoặc giới hạn fault tại client/test proxy thay vì làm hỏng dependency thật.

## 4. Xác định blast radius và giới hạn tác động

Blast radius là phạm vi hệ thống hoặc người dùng có thể chịu ảnh hưởng. Một thử nghiệm an toàn giới hạn blast radius trước khi bắt đầu, không đợi tới lúc lỗi lan rộng mới tìm cách thu hẹp.

Các chiều giới hạn:

- Environment, project, account hoặc namespace.
- Service, workload, pod hoặc instance cụ thể.
- Region, zone hoặc network segment.
- Tỷ lệ traffic hoặc số replica.
- Loại request hoặc test tenant.
- Thời lượng và thời điểm bắt đầu/kết thúc.
- Dung lượng tài nguyên được phép tiêu thụ.
- Dependency được phép tác động.

### Nguyên tắc mở rộng từng bước

1. Thử trên một instance hoặc một workload giả lập.
2. Xác minh telemetry và hành vi phục hồi.
3. Mở rộng sang một nhóm canary nhỏ nếu được duyệt.
4. Chỉ tăng phạm vi khi steady state vẫn nằm trong giới hạn.
5. Dừng tăng phạm vi khi có bất kỳ tín hiệu bất thường nào.

Không tăng đồng thời nhiều biến số. Nếu cùng lúc tăng tỷ lệ traffic, latency và packet loss, sẽ khó xác định nguyên nhân khi kết quả xấu.

### Giới hạn có thể cấu hình

| Giới hạn | Ví dụ |
|---|---|
| Target allowlist | Chỉ workload có label experiment_id đã đăng ký. |
| Namespace/account | Chỉ namespace chaos-lab hoặc project test riêng. |
| Max affected replicas | Tối đa một replica trong nhóm canary nhỏ. |
| Max duration | Fault tự hết hiệu lực sau thời hạn đã định. |
| Max traffic | Tối đa một tỷ lệ nhỏ của traffic test. |
| Dependency scope | Chỉ endpoint simulator hoặc proxy thử nghiệm. |
| Schedule | Chỉ trong cửa sổ diễn tập được phê duyệt. |
| Concurrent experiments | Một thí nghiệm tại một thời điểm cho cùng failure domain. |

Các giới hạn cần được thực thi bởi công cụ hoặc policy, không chỉ ghi trong tài liệu.

## 5. Preflight và điều kiện sẵn sàng

Trước khi tạo fault, hãy xác nhận hệ thống đang ở trạng thái có thể thử:

- Người chịu trách nhiệm và người có quyền dừng đang hiện diện.
- Ticket/change record và phạm vi thử đã được phê duyệt.
- Environment, target và dependency đã được xác minh.
- Baseline metrics đang ổn định trong khoảng thời gian đủ dài.
- Không có incident hoặc maintenance khác ảnh hưởng cùng failure domain.
- Dashboard, logs, traces và alert receiver thử nghiệm đang hoạt động.
- Có kill switch và người biết cách kích hoạt.
- Có cleanup/rollback procedure và đã xác minh đường khôi phục.
- Test data và tài khoản không chứa dữ liệu nhạy cảm không cần thiết.
- Cửa sổ thử nghiệm và thông báo tới stakeholder đã được thống nhất.

Nếu monitoring hoặc đường liên lạc bị lỗi trước khi bắt đầu, không nên tạo thêm fault. Không thể đánh giá an toàn nếu không quan sát được tác động hoặc không gọi được người chịu trách nhiệm.

### Baseline cần ghi lại

Thu thập tối thiểu:

- Request rate, error ratio và latency p50/p95/p99.
- Saturation: CPU, memory, thread pool, connection pool và queue.
- Dependency success, timeout, retry và circuit breaker state.
- SLO burn rate hoặc error budget consumption nếu có.
- Alert đang firing, pending hoặc silenced.
- Replica health và trạng thái rollout.
- Tình trạng telemetry và notification pipeline.

Baseline là mốc so sánh trước, trong và sau thí nghiệm. Nếu baseline đã bất thường, kết quả sẽ khó diễn giải.

## 6. Chọn loại fault phù hợp với giả thuyết

Chọn fault mô phỏng đúng failure mode cần kiểm tra. Ưu tiên lỗi có thể giới hạn ở test target và tự phục hồi.

| Nhóm fault | Ví dụ trong môi trường được phép | Hành vi cần quan sát |
|---|---|---|
| Dependency unavailable | Test simulator từ chối kết nối. | Timeout, fallback, error handling và alert. |
| Latency | Thêm độ trễ có giới hạn trên đường gọi test. | p95/p99, timeout budget và queue buildup. |
| Packet loss | Mô phỏng mất gói trên network namespace thử nghiệm. | Retry, connection reset và tail latency. |
| Process failure | Dừng một process/replica test. | Restart, readiness, rescheduling và capacity còn lại. |
| Resource pressure | Giới hạn CPU/memory trong container thử nghiệm. | Throttling, OOM behavior và saturation alert. |
| Storage pressure | Dùng volume test có quota nhỏ và dữ liệu giả. | Disk alert, write error và cleanup workflow. |
| DNS/service discovery | Thay đổi record trong zone test. | Cache, TTL, resolver và retry behavior. |
| Notification failure | Receiver thử nghiệm trả timeout hoặc HTTP 5xx. | Queue, retry, delivery error và escalation. |
| Credential/config fault | Dùng credential giả đã hết hạn trong integration test. | Authentication failure và secret rotation alert. |

Không mô phỏng lỗi bằng cách xóa dữ liệu thật, phá hoại hạ tầng dùng chung hoặc làm gián đoạn tài khoản ngoài phạm vi. Với thao tác có nguy cơ mất dữ liệu, dùng fixture hoặc simulator chuyên biệt.

## 7. Thí nghiệm mạng có kiểm soát

Network fault thường dùng để kiểm tra timeout, retry, circuit breaker và khả năng phục hồi. Các kiểu fault cần phân biệt:

- **Latency:** request tới đích chậm hơn bình thường.
- **Jitter:** độ trễ dao động mạnh giữa các request.
- **Packet loss:** một tỷ lệ packet bị mất.
- **Connection reset:** kết nối đang mở bị ngắt.
- **DNS failure:** phân giải tên thất bại hoặc trả kết quả test không hợp lệ.
- **Partial partition:** chỉ một cặp source-target trong test environment không liên lạc được.

### Kế hoạch kiểm thử ví dụ

~~~text
Target: checkout-canary -> payment-simulator
Fault: latency tăng có giới hạn
Duration: 60 giây
Traffic: synthetic requests only
Expected:
- Request timeout không vượt deadline.
- Retry có giới hạn và có backoff.
- Circuit breaker chuyển trạng thái theo policy.
- Alert warning xuất hiện nếu SLI vượt ngưỡng.
- Không có ảnh hưởng tới endpoint ngoài simulator.
Stop:
- Synthetic error ratio vượt ngưỡng đã duyệt.
- Queue tăng liên tục hoặc dependency khác bị ảnh hưởng.
- Telemetry hoặc kill switch không hoạt động.
~~~

Thí nghiệm này nên được triển khai bằng proxy hoặc fault simulator nằm trên đường đi của workload test. Không thay đổi route/firewall của mạng dùng chung nếu chưa có quyền và phạm vi được phê duyệt riêng.

### Kiểm tra timeout budget

Nếu một request gọi nhiều dependency tuần tự, timeout của từng bước không nên cộng vượt deadline tổng. Quan sát:

- Client timeout.
- Server timeout.
- Proxy/load balancer timeout.
- Retry count và backoff.
- Queue wait time.
- Thời gian xử lý còn lại sau mỗi lần retry.

Một retry storm có thể khiến dependency vốn chỉ chậm trở thành quá tải. Kiểm thử cần xác nhận retry có giới hạn, có jitter và có cơ chế dừng khi deadline đã hết.

## 8. Thí nghiệm process và dependency failure

### Process/replica failure

Mục tiêu là xác minh service vẫn hoạt động khi một replica thử nghiệm dừng hoặc không còn readiness:

- Chọn workload canary trong namespace được phép.
- Xác minh replica khác đủ capacity.
- Theo dõi readiness, restart count và request distribution.
- Quan sát thời gian phát hiện và thời gian phục hồi.
- Xác minh alert có phân biệt một replica lỗi với toàn service outage.

Không dừng nhiều replica cùng lúc nếu chưa có giới hạn và phê duyệt tương ứng. Với workload có quorum hoặc leader, cần hiểu điều kiện thành viên trước khi thử dừng node.

### Dependency failure

Dùng simulator hoặc test instance để mô phỏng:

- HTTP 5xx.
- Connection refused.
- Timeout.
- Response không hợp lệ.
- Slow response.
- Rate limit.

Kiểm tra ứng dụng có trả lỗi phù hợp, không lộ stack trace hoặc dữ liệu nhạy cảm, không retry vô hạn và có alert phản ánh tác động người dùng.

### Notification failure

Alerting strategy cần kiểm tra cả đường báo lỗi. Một receiver test có thể:

- Trả HTTP 500 trong một số lần gửi.
- Chậm phản hồi trong giới hạn đã định.
- Nhận webhook trùng để kiểm tra idempotency.
- Từ chối credential test đã hết hạn.

Xác minh Prometheus/Alertmanager ghi nhận lỗi, queue không tăng vô hạn, retry hoạt động và kênh dự phòng được kích hoạt theo policy. Chỉ dùng receiver thử nghiệm để tránh tạo page production.

## 9. Kiểm tra alert và SLO trong lúc diễn tập

Một thí nghiệm không chỉ cần chứng minh fault đã xảy ra. Cần chứng minh hệ thống quan sát được fault và cảnh báo có thể hành động.

Theo dõi:

- SLI chính của dịch vụ: success ratio, latency hoặc transaction completion.
- Error budget burn rate.
- Alert rule state: inactive, pending, firing.
- Evaluation error và evaluation delay.
- Alertmanager route, grouping, inhibition và silence.
- Notification success/failure và receiver latency.
- Acknowledgement và escalation ở paging platform thử nghiệm.
- Logs/traces gắn experiment ID.

### Liên kết dữ liệu bằng experiment ID

Gắn một ID ổn định vào log, trace hoặc event metadata để truy vấn dữ liệu của thí nghiệm. Chỉ dùng label trên metrics khi số lượng experiment hữu hạn và cardinality được kiểm soát. Không đưa ID ngẫu nhiên vào metric labels có tần suất cao nếu nó tạo series mới liên tục.

Ví dụ metadata:

~~~yaml
experiment:
  id: game-day-checkout-2026-12-01
  owner: team-checkout
  environment: staging
  target: checkout-canary
  fault: payment-simulator-latency
  started_at: "2026-12-01T10:00:00Z"
~~~

Đây là metadata minh họa; không ghi secret, token hoặc dữ liệu cá nhân vào experiment record.

### Tiêu chí thành công

Tiêu chí nên đo được:

- Fault được áp dụng đúng target và trong đúng thời gian.
- SLI vẫn nằm trong ngưỡng chấp nhận hoặc phục hồi trong thời gian mục tiêu.
- Alert xuất hiện trong thời gian kỳ vọng và có labels/runbook đúng.
- Notification tới receiver test và có acknowledgement.
- Không có tác động ngoài blast radius.
- Hệ thống trở về baseline sau khi fault được gỡ.

Nếu hệ thống phục hồi nhưng alert không phát, thí nghiệm vẫn phát hiện một lỗ hổng. Nếu alert phát nhưng không tới receiver, pipeline cảnh báo cần được sửa trước khi coi mục tiêu hoàn tất.

## 10. Stop conditions và kill switch

Stop condition là điều kiện bắt buộc dừng fault ngay. Kill switch là cơ chế thực thi việc dừng hoặc khôi phục nhanh.

### Các điều kiện dừng phổ biến

- Có dấu hiệu ảnh hưởng tới production hoặc tài nguyên ngoài phạm vi.
- SLI toàn môi trường thử vượt ngưỡng nghiêm trọng đã duyệt.
- Error budget burn tăng vượt giới hạn thử nghiệm.
- Dependency dùng chung bị ảnh hưởng.
- Queue, retry hoặc resource consumption tăng không kiểm soát.
- Replication lag hoặc quorum có dấu hiệu mất an toàn.
- Alerting/telemetry không còn quan sát được tác động.
- Kill switch hoặc rollback không hoạt động.
- Người điều phối, service owner hoặc người có quyền dừng yêu cầu dừng.

Ngưỡng cụ thể phải được ghi trong kế hoạch trước khi thử. Không đợi cả nhóm đồng thuận khi một stop condition đã được kích hoạt.

### Cơ chế kill switch

Một kill switch tốt:

- Có quyền truy cập giới hạn nhưng luôn có người chịu trách nhiệm.
- Dừng fault nhanh hơn thời lượng tối đa đã đặt.
- Không phụ thuộc hoàn toàn vào thành phần đang bị thử lỗi.
- Có thể kiểm tra trước khi bắt đầu.
- Ghi lại ai kích hoạt và thời điểm.
- Đưa target về trạng thái bình thường và xác minh phục hồi.

Nếu fault tự hết hạn, vẫn cần cơ chế dừng thủ công. TTL không thay thế kill switch vì scheduler hoặc control plane có thể đang gặp sự cố.

## 11. Quy trình thực hiện một thí nghiệm

### Bước 1 — Lập kế hoạch

Ghi mục tiêu, giả thuyết, owner, approver, environment, target, fault, thời lượng, traffic scope, steady state, success criteria và stop conditions.

### Bước 2 — Phê duyệt và thông báo

Xin phê duyệt theo chính sách của môi trường. Thông báo cho các đội dùng chung dependency, người trực và stakeholder cần biết. Xác định cửa sổ thử và kênh liên lạc trong suốt thí nghiệm.

### Bước 3 — Preflight

Xác minh target allowlist, dependency, dashboard, telemetry, receiver test, kill switch và rollback. Ghi baseline.

### Bước 4 — Bắt đầu với blast radius nhỏ

Áp dụng fault cho một target hoặc nhóm canary nhỏ. Xác minh fault thực sự được áp dụng và không vượt scope.

### Bước 5 — Quan sát

Theo dõi SLI, logs, traces, alerts, notification pipeline và tài nguyên. Không thay đổi thêm biến số khi chưa hiểu kết quả.

### Bước 6 — Mở rộng hoặc dừng

Chỉ mở rộng nếu steady state còn đúng và các kiểm soát hoạt động. Nếu bất kỳ stop condition nào xuất hiện, dừng ngay.

### Bước 7 — Khôi phục

Gỡ fault, xác minh cấu hình gốc, kiểm tra workload và dependency. Đợi metric ổn định và xác nhận không còn queue/retry tồn đọng nguy hiểm.

### Bước 8 — Đánh giá

So sánh với baseline, ghi timeline, xác định giả thuyết đúng/sai, vấn đề phát hiện và hành động cải tiến. Đóng thí nghiệm khi owner xác nhận môi trường đã trở về trạng thái bình thường.

~~~mermaid
flowchart TD
    A["Plan and hypothesis"] --> B["Approval and scope"]
    B --> C["Preflight and baseline"]
    C --> D{"Controls healthy?"}
    D -->|No| X["Do not start"]
    D -->|Yes| E["Inject limited fault"]
    E --> F["Observe SLI and alerts"]
    F --> G{"Stop condition?"}
    G -->|Yes| H["Kill switch and recover"]
    G -->|No| I{"Success criteria met?"}
    I -->|No| H
    I -->|Yes| J["Remove fault and verify recovery"]
    H --> J
    J --> K["Review evidence and actions"]
~~~

## 12. Mẫu kế hoạch diễn tập

~~~text
Experiment ID:
Title:
Owner:
Approver:
Observer / incident lead:

Environment:
Target allowlist:
Shared dependencies:
Excluded resources:

Hypothesis:
Fault type:
Fault parameters:
Maximum duration:
Maximum affected replicas / traffic:
Start and end window:

Baseline:
SLI and alert signals:
Success criteria:
Stop conditions:
Kill switch:
Recovery procedure:
Communication channel:

Evidence links:
Result:
Follow-up actions:
~~~

Mẫu này cần được lưu trong hệ thống change/experiment record đã được tổ chức phê duyệt. Không tạo file metadata phụ ngoài phạm vi quản lý của quy trình chỉ để thay thế hồ sơ chính thức.

## 13. Ví dụ game day: dependency chậm trong staging

**Mục tiêu:** xác minh checkout staging xử lý dependency payment chậm mà không tạo retry storm.

**Phạm vi:**

- Workload checkout-canary.
- Chỉ synthetic traffic.
- Dependency là payment-simulator riêng cho staging.
- Không dùng credential hoặc endpoint production.
- Một fault tại một thời điểm.

**Giả thuyết:** nếu payment-simulator chậm trong tối đa 60 giây, checkout timeout trong deadline, circuit breaker hoạt động, SLI và alert phản ánh sự suy giảm, notification tới receiver test.

**Trước khi thử:**

- Ghi request success, p95 latency, retry rate và queue age.
- Xác minh route alert tới receiver test.
- Kiểm tra kill switch và người quan sát.
- Xác minh payment-simulator không được service khác dùng chung.

**Trong khi thử:**

- Bắt đầu fault latency theo profile đã duyệt.
- Theo dõi timeout, retry, circuit breaker và queue.
- Xác nhận alert pending/firing đúng thời gian.
- Xác nhận receiver test nhận notification.
- Dừng nếu có traffic ngoài phạm vi hoặc telemetry mất.

**Sau khi thử:**

- Gỡ fault.
- Xác nhận latency và success ratio trở về baseline.
- Xác nhận queue được xử lý và retry giảm.
- Xác nhận alert resolved và notification cập nhật.
- Ghi lại thời gian phát hiện, delivery và phục hồi.

### Đánh giá kết quả

| Quan sát | Kết quả mong đợi | Nếu không đạt |
|---|---|---|
| Request deadline | Request kết thúc đúng hạn. | Xem timeout propagation và call chain. |
| Retry | Có giới hạn, backoff và jitter. | Kiểm tra retry policy và deadline budget. |
| Circuit breaker | Mở theo ngưỡng đã định, phục hồi có kiểm soát. | Xem failure window và half-open behavior. |
| Alert | Đúng severity, labels, runbook và thời gian. | Kiểm tra SLI, rule evaluation và for duration. |
| Notification | Tới receiver test, có delivery record. | Kiểm tra route, Alertmanager và provider. |
| Recovery | SLI trở về baseline sau khi gỡ fault. | Kiểm tra backlog, connection pool và dependency. |

## 14. An toàn dữ liệu và bảo mật

Diễn tập lỗi có thể làm phát sinh log, trace và notification chứa dữ liệu nhạy cảm. Dùng dữ liệu giả hoặc đã được làm sạch, tài khoản thử và secret riêng cho môi trường thử nghiệm.

- Không dùng dữ liệu khách hàng thật nếu không có phê duyệt và biện pháp bảo vệ phù hợp.
- Không đưa secret vào experiment metadata, command history, log hoặc alert annotation.
- Không chia sẻ credential qua chat hoặc ticket.
- Giới hạn quyền fault tool theo namespace, project hoặc target allowlist.
- Ghi audit cho người tạo, người phê duyệt và người dừng thí nghiệm.
- Đặt TTL cho quyền hoặc tài nguyên thử nghiệm khi có thể.
- Xóa test data theo quy trình sau khi xác minh không còn cần cho điều tra.
- Bảo vệ dashboard, trace và evidence link theo quyền truy cập.

## 15. Đánh giá kết quả và biến phát hiện thành cải tiến

Một thí nghiệm không chỉ có pass hoặc fail. Cần phân biệt:

- **Hypothesis confirmed:** hành vi mong đợi đã được quan sát.
- **Hypothesis rejected:** hệ thống phản ứng khác với giả thuyết.
- **Inconclusive:** telemetry hoặc phạm vi không đủ để kết luận.
- **Aborted:** stop condition kích hoạt hoặc kiểm soát an toàn không còn đúng.

Các chỉ số hữu ích:

- Time to detect fault.
- Time to alert.
- Time to notify receiver.
- Time to acknowledge.
- Time to recover.
- SLI degradation và error budget consumed.
- Retry amplification và queue backlog.
- Số lượng target ngoài blast radius bị ảnh hưởng.
- Tỷ lệ thí nghiệm có telemetry và evidence đầy đủ.

Sau thí nghiệm:

1. Tóm tắt điều đã xảy ra theo timeline.
2. Đối chiếu giả thuyết với bằng chứng.
3. Xác định alert thiếu, sai severity hoặc route không đúng.
4. Ghi nhận runbook thiếu bước hoặc thao tác không rõ.
5. Tạo action có owner và deadline.
6. Chạy lại thí nghiệm sau khi cải tiến để xác minh.

Không đánh giá cá nhân dựa trên việc họ phản ứng nhanh hay chậm trong một game day. Mục tiêu là tìm điểm yếu của hệ thống, quy trình và thông tin hỗ trợ người trực.

## 16. Lỗi thường gặp

- Bắt đầu tạo fault trước khi viết giả thuyết và success criteria.
- Cho rằng staging luôn cô lập trong khi vẫn dùng dependency production.
- Không kiểm tra quyền và owner của target.
- Tác động quá nhiều replica hoặc nhiều failure mode cùng lúc.
- Không đặt thời lượng tối đa hoặc kill switch.
- Không có người quan sát trong suốt thí nghiệm.
- Bắt đầu khi monitoring hoặc notification pipeline đang lỗi.
- Dùng alert production cho receiver thử nghiệm.
- Chỉ kiểm tra fault được tạo mà không kiểm tra recovery.
- Không xác minh queue, retry và backlog sau khi gỡ fault.
- Không ghi evidence và timestamp nên không thể tái hiện.
- Coi thí nghiệm bị abort là thất bại cá nhân thay vì tín hiệu về giới hạn an toàn.
- Không biến phát hiện thành action có owner.

## 17. Checklist trước, trong và sau diễn tập

### Trước khi thử

- [ ] Có giả thuyết và câu hỏi kiểm chứng rõ ràng.
- [ ] Có owner, approver, observer và người có quyền dừng.
- [ ] Environment và target được xác minh thuộc phạm vi được phép.
- [ ] Dependency dùng chung và tài nguyên bị loại trừ đã được xác định.
- [ ] Blast radius, thời lượng và giới hạn tác động đã được đặt.
- [ ] Baseline SLI, metrics, logs và traces đã được ghi.
- [ ] Alert và receiver thử nghiệm hoạt động.
- [ ] Kill switch và recovery procedure đã được kiểm tra.
- [ ] Có lịch, thông báo và kênh liên lạc.

### Trong khi thử

- [ ] Fault chỉ tác động target allowlist.
- [ ] Chỉ một biến số được thay đổi tại một thời điểm.
- [ ] Theo dõi SLI, error budget, resource và dependency.
- [ ] Theo dõi alert state và notification delivery.
- [ ] Không mở rộng khi có tín hiệu bất thường.
- [ ] Dừng ngay khi stop condition xuất hiện.

### Sau khi thử

- [ ] Fault đã được gỡ hoặc hết hạn.
- [ ] Cấu hình và workload trở về trạng thái mong đợi.
- [ ] SLI và dependency phục hồi.
- [ ] Queue/retry/backlog không còn tăng bất thường.
- [ ] Alert được resolve và receiver test nhận cập nhật.
- [ ] Evidence và timeline đã được lưu.
- [ ] Có kết luận, action owner và thời hạn.
- [ ] Môi trường được owner xác nhận an toàn để sử dụng lại.

## Kết luận

Diễn tập lỗi có kiểm soát giúp kiểm chứng khả năng chịu lỗi và độ tin cậy của cảnh báo trong điều kiện gần với thực tế. Bắt đầu từ giả thuyết và steady state; xác nhận quyền, môi trường và dependency; giới hạn blast radius, thời lượng và tỷ lệ tác động; theo dõi SLI cùng toàn bộ đường notification; và luôn có stop condition, kill switch cùng recovery procedure. Chỉ coi thí nghiệm hoàn tất sau khi fault được gỡ, hệ thống phục hồi và bằng chứng được đánh giá. Mọi thử nghiệm phải nằm trong phạm vi được phép và có người chịu trách nhiệm rõ ràng.
