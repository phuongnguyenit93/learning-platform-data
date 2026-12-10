# Xác minh tiến trình phục hồi thực sự phục vụ đúng

Một process khởi động lại thành công chưa chứng minh dịch vụ đã phục hồi. Process có thể mở port nhưng chưa kết nối được database, readiness có thể chuyển sang true quá sớm, load balancer vẫn định tuyến đến instance cũ, connection pool có thể giữ socket hỏng hoặc worker có thể đã chạy nhưng chưa xử lý được message. Một health check trả HTTP 200 cũng chưa chứng minh giao dịch nghiệp vụ hoàn tất đúng và dữ liệu không bị mất hoặc nhân đôi.

Kiểm thử độ tin cậy cần xác minh tiến trình sau restart thực sự phục vụ đúng chức năng mà người dùng và hệ thống phụ thuộc cần. Việc xác minh phải đi qua đường truy cập thật, dùng request hoặc operation đại diện, kiểm tra kết quả nghiệp vụ, quan sát dependency và xác nhận SLI trở lại mục tiêu. Cần phân biệt process alive, startup complete, ready to receive traffic, serving correctly và steady state.

Bài học này hướng dẫn thiết kế tiêu chí phục hồi sau restart: xác định capability cần phục vụ, kiểm tra readiness và routing, khôi phục kết nối dependency, xử lý queue và transaction đang dở, xác minh dữ liệu, chạy smoke/synthetic request, đo SLI và thu thập bằng chứng. Mục tiêu là tránh kết luận phục hồi chỉ dựa trên trạng thái process hoặc probe nội bộ.

## 1. Phục hồi thực sự có nghĩa là gì?

Phục hồi thực sự là trạng thái trong đó dịch vụ thực hiện đúng các chức năng đã cam kết, trên đường truy cập mà caller sử dụng, với dữ liệu hợp lệ và chất lượng nằm trong giới hạn. Tùy dịch vụ, điều này có thể gồm đọc, ghi, xử lý bất đồng bộ, xác thực, cập nhật trạng thái và trả kết quả có thể đối soát.

Một quy trình xác minh nên trả lời:

- Process mới đã khởi động và hoàn thành initialization chưa?
- Instance đã được phép nhận traffic chưa?
- Router hoặc load balancer đã cập nhật endpoint chưa?
- Request thật có đến đúng instance và đi qua dependency cần thiết không?
- Dependency có trả lời đúng, không chỉ trả lời nhanh không?
- Operation có commit và có thể đọc lại kết quả không?
- Queue/worker có tiếp tục xử lý công việc đang chờ không?
- Không có side effect trùng hoặc transaction ở trạng thái không xác định?
- SLI có đạt mục tiêu qua cửa sổ xác minh không?

Không phải mọi hệ thống đều cần mọi capability trước khi nhận traffic. Runbook và test plan cần xác định rõ chức năng critical, chức năng degraded được phép và phần việc nền có thể phục hồi sau.

## 2. Phân biệt process alive, ready và serving correctly

Các trạng thái này trả lời những câu hỏi khác nhau:

| Trạng thái | Ý nghĩa | Bằng chứng phù hợp |
|---|---|---|
| Process alive | Process không bị thoát hoặc treo hoàn toàn | Process state, runtime heartbeat |
| Startup complete | Các bước khởi tạo bắt buộc đã hoàn tất | Startup event và initialization checks |
| Ready | Instance đủ điều kiện nhận một nhóm traffic xác định | Readiness result và endpoint registration |
| Serving correctly | Request đại diện đi qua đường thật và cho kết quả đúng | End-to-end operation, assertion và data check |
| Steady state | Dịch vụ giữ chất lượng ổn định dưới workload đại diện | SLI, queue, dependency và resource metrics qua cửa sổ |

Một process có thể alive nhưng không ready. Một instance có thể ready nhưng request vẫn lỗi vì routing hoặc dependency. Một request đơn lẻ có thể thành công trong khi queue tiếp tục tăng hoặc p99 latency vượt SLO. Vì vậy, cần đo từng trạng thái và không dùng một trạng thái thay thế cho trạng thái khác.

## 3. Xác định capability cần được khôi phục

Trước khi restart hoặc fault injection, liệt kê capability cần xác minh:

- Đọc dữ liệu chính.
- Ghi hoặc cập nhật dữ liệu.
- Xác thực và phân quyền.
- Tạo hoặc tra cứu operation.
- Gửi và nhận message.
- Xử lý job nền.
- Truy cập dependency critical.
- Phục vụ route quan trọng và route degraded.
- Đối soát trạng thái sau operation.

Với mỗi capability, xác định:

1. Caller hoặc đường truy cập đại diện.
2. Input hợp lệ và dữ liệu fixture.
3. Kết quả mong đợi.
4. Dependency bắt buộc.
5. Side effect được phép.
6. Cách xác minh dữ liệu sau thao tác.
7. SLI hoặc deadline liên quan.

Không chọn một endpoint health chung để đại diện cho toàn bộ capability nếu endpoint đó không thực hiện hoặc xác minh những dependency quan trọng.

## 4. Các giai đoạn phục hồi sau restart

Một tiến trình phục hồi có thể được chia thành:

| Giai đoạn | Mục tiêu | Điều kiện xác minh |
|---|---|---|
| Process start | Runtime và process chạy | Process ID/container state hợp lệ |
| Initialization | Đọc config, secret và tạo client | Không còn lỗi khởi tạo bắt buộc |
| Dependency recovery | Kết nối dependency và pool | Connection, auth, query hoặc ping đạt |
| Registration | Đăng ký endpoint và consumer | Service discovery/control plane cập nhật |
| Readiness | Cho phép nhận traffic | Readiness theo capability đạt |
| Functional smoke | Thực hiện request đại diện | Response và side effect đúng |
| Backlog recovery | Tiếp tục công việc đang chờ | Completion, age và retry về giới hạn |
| Steady state | Phục vụ workload mục tiêu ổn định | SLI và resource gates đạt liên tiếp |

Các giai đoạn có thể chồng lấn, nhưng thứ tự phụ thuộc phải rõ. Ví dụ, không chạy functional write test trước khi database pool sẵn sàng; không đánh dấu worker phục hồi khi consumer chưa nhận partition.

~~~mermaid
flowchart TD
    A[Process starts] --> B[Initialization complete]
    B --> C[Dependencies connected]
    C --> D[Endpoint and worker registration]
    D --> E[Readiness gate]
    E --> F[End-to-end smoke operations]
    F --> G[Data and queue reconciliation]
    G --> H[Steady-state verification]
    H --> I[Recovery confirmed]
    F -->|Fail| J[Keep instance out of traffic]
    G -->|Fail| K[Reconcile or escalate]
~~~

## 5. Thiết kế startup, readiness và liveness probe

Probe cần có semantics riêng:

- Startup probe xác nhận process đã hoàn thành initialization trong thời hạn.
- Readiness probe xác nhận instance có thể nhận loại traffic được định tuyến.
- Liveness probe xác nhận process còn hoạt động và có khả năng tiếp tục chạy.

Không gộp mọi dependency vào liveness. Nếu database tạm thời lỗi và liveness fail trên toàn bộ instance, orchestrator có thể restart liên tục và làm database chịu thêm startup load. Nếu dependency bắt buộc cho một capability, readiness có thể phản ánh capability đó chưa sẵn sàng.

### 5.1. Readiness không nên chỉ kiểm tra port

Port mở chỉ cho biết process đang listen. Readiness có thể cần kiểm tra config đã nạp, dependency critical có thể truy cập, schema tương thích, pool có khả năng cấp connection và worker đã hoàn thành assignment.

Không nên thực hiện query nặng hoặc gọi toàn bộ dependency ở mỗi lần probe với tần suất cao. Probe itself có thể tạo tải. Dùng trạng thái nội bộ được cập nhật bởi health monitor hoặc kiểm tra nhẹ có timeout ngắn.

### 5.2. Readiness theo capability

Nếu service có nhiều route với mức phụ thuộc khác nhau, một cờ ready duy nhất có thể quá thô. Có thể biểu diễn capability:

| Capability | Dependency | Trạng thái |
|---|---|---|
| Read catalog | Cache hoặc catalog database | Ready |
| Create order | Inventory và order database | Not ready |
| View order status | Order database | Ready |
| Send notification | Notification provider | Degraded |

Gateway hoặc router chỉ được dùng trạng thái capability nếu nền tảng định tuyến hỗ trợ và hợp đồng được kiểm thử. Không tự giả định load balancer hiểu trạng thái chi tiết nếu nó chỉ nhận một readiness boolean.

### 5.3. Readiness ổn định, tránh flapping

Một probe có thể dao động khi dependency vừa phục hồi. Dùng ngưỡng duy trì, hysteresis hoặc consecutive success/failure để tránh instance liên tục vào/ra endpoint pool. Các ngưỡng phải phù hợp với SLO và tốc độ phục hồi, không làm chậm việc loại instance thực sự lỗi.

## 6. Xác minh routing và endpoint registration

Sau restart, service discovery, DNS, ingress hoặc load balancer có thể vẫn giữ endpoint cũ. Instance mới có thể ready ở local nhưng caller tiếp tục gửi request đến địa chỉ cũ.

Kiểm tra:

- Endpoint mới đã được đăng ký với đúng service identity chưa?
- Endpoint cũ đã bị loại hoặc hết TTL chưa?
- Health state trên control plane có khớp với trạng thái process không?
- DNS cache và connection pool phía caller có giữ địa chỉ cũ không?
- Load balancer có gửi traffic đến instance mới không?
- Có request bị gửi đến instance chưa ready không?
- Routing có phân phối đúng zone/region và policy không?

### 6.1. Kiểm tra từ nhiều điểm gọi

Thử request từ cùng network path với caller thật, không chỉ curl localhost trong container. Có thể kiểm tra từ gateway, service caller và client synthetic ở các vùng khác nhau. Một endpoint nội bộ hoạt động không chứng minh đường public hoặc inter-service đã hoạt động.

### 6.2. Xác minh endpoint cũ

Sau rolling restart, endpoint cũ có thể còn trong cache hoặc connection pool. Kiểm tra request đến endpoint đã bị drain có được từ chối/đóng theo kế hoạch hay không, và caller có reconnect đến endpoint mới.

### 6.3. DNS và connection reuse

DNS record có thể đã đổi nhưng connection keep-alive vẫn sử dụng socket cũ. Kiểm thử nên bao gồm client reconnect, DNS refresh và thời gian hết connection. Không kết luận routing đã phục hồi chỉ vì DNS lookup trả địa chỉ mới.

## 7. Khôi phục connection pool và dependency client

Process restart tạo client mới, nhưng một số dependency hoặc sidecar có thể giữ state riêng. Trong quá trình phục hồi, kiểm tra:

- Connection pool có mở được kết nối và xác thực không?
- Pool có giữ connection stale hoặc socket half-open không?
- DNS, TLS certificate và token đã được refresh chưa?
- Database có chấp nhận tổng connection từ các instance mới không?
- Client timeout và retry có phù hợp không?
- Circuit breaker có thoát trạng thái open theo chính sách không?
- Connection leak hoặc thread bị chờ từ lần chạy trước có được loại bỏ không?

### 7.1. Kiểm tra query thật

Một TCP connect thành công không chứng minh database phục vụ đúng. Chạy một truy vấn nhẹ qua cùng client pool mà request thật sử dụng, sau đó thực hiện một thao tác kiểm thử có thể đối soát.

### 7.2. Token và credential refresh

Process có thể khởi động nhưng token cũ, secret cache hoặc certificate không hợp lệ. Kiểm tra thời hạn credential, quyền truy cập và khả năng refresh. Không log giá trị secret; lưu version hoặc key ID.

### 7.3. Dependency degraded

Nếu dependency tùy chọn chưa phục hồi, xác minh service có thể hoạt động theo degraded contract. Ví dụ, notification có thể được đưa vào queue để gửi sau trong khi thao tác tạo đơn vẫn hoàn tất.

## 8. Cache và trạng thái tạm sau restart

Restart có thể xóa local cache, in-memory session, deduplication state hoặc worker checkpoint. Cần phân loại:

- Cache có thể tái tạo từ source.
- State tạm có thể khôi phục từ durable store.
- State không được phép mất vì nó bảo vệ invariant.
- State có thể mất nhưng caller cần được thông báo hoặc xác thực lại.

Kiểm tra cache warm-up có giới hạn, source version đúng và không tạo stampede. Với idempotency, reservation hoặc workflow state, xác minh dữ liệu bền vững vẫn tồn tại sau restart.

Nếu cache chứa bản sao cũ hơn source, không đánh dấu ready cho capability nhạy cảm chỉ vì cache đã có dữ liệu. Cần freshness hoặc consistency gate tương ứng.

## 9. Khôi phục worker và queue consumer

Một process worker có thể sống lại nhưng chưa thực sự xử lý được công việc. Consumer group có thể đang rebalance, partition chưa được assign, offset chưa khôi phục hoặc message đang ở trạng thái in-flight.

Kiểm tra:

- Consumer đã join đúng group chưa?
- Partition assignment đã ổn định chưa?
- Offset/checkpoint có hợp lệ không?
- Message in-flight trước restart được ack, retry hoặc redeliver đúng không?
- Handler có idempotent với message redelivery không?
- Retry và dead-letter queue có hoạt động?
- Completion rate có lớn hơn ingress khi cần drain backlog không?
- Oldest message age có giảm về giới hạn?

### 9.1. Không chỉ nhìn consumer count

Consumer count > 0 không chứng minh message được xử lý. Một worker có thể bị kẹt ở dependency hoặc nhận partition nhưng không commit offset. Dùng test message có ID riêng, xác minh side effect và theo dõi completion.

### 9.2. Kiểm tra redelivery

Tạo message đang xử lý rồi restart process tại một điểm có thể tái lập. Sau restart, xác minh message được redeliver hoặc tiếp tục theo semantics broker, và side effect không bị lặp ngoài hợp đồng.

## 10. Transaction và request đang dở

Restart có thể xảy ra khi request đã đến service nhưng caller chưa nhận response. Không thể suy ra transaction thất bại chỉ vì client timeout hoặc process cũ đã thoát.

Cần xác minh:

- Transaction đã commit, rollback hay ở trạng thái unknown?
- Caller retry cùng idempotency key có nhận cùng kết quả không?
- Không có side effect bị thực hiện hai lần?
- Outbox/event được phát một lần theo semantics?
- Operation status có thể truy vấn sau restart?
- Các transaction đang chờ reconciliation được xử lý?

### 10.1. Request lifecycle

Một request có thể đi qua các bước: nhận request, validate, ghi database, publish event, trả response. Restart giữa các bước tạo nhiều trạng thái một phần. Test nên inject restart tại các boundary và xác minh transaction/outbox bảo vệ tính đúng.

### 10.2. Unknown outcome

Nếu response bị mất sau commit, trạng thái operation phải có thể truy vấn. Không trả lời caller rằng operation thất bại chỉ vì không có response; cũng không tạo lại operation mới khi chưa tra cứu kết quả cũ.

## 11. Smoke test và synthetic transaction

Smoke test sau restart cần kiểm tra chức năng đại diện qua đường truy cập thực. Một smoke test tốt có:

- Input duy nhất cho lần chạy.
- Quyền và tenant phù hợp.
- Assertion trên response.
- Kiểm tra side effect hoặc read-after-write.
- Cleanup hoặc dữ liệu có retention riêng.
- Timeout rõ ràng.
- Correlation ID và experiment ID.

Ví dụ luồng:

1. Gửi một request tạo record kiểm thử.
2. Nhận operation ID.
3. Truy vấn trạng thái qua endpoint đọc.
4. Xác minh record có đúng version và nội dung.
5. Kiểm tra event/message được phát đúng số lần.
6. Thu hồi fixture nếu chính sách cho phép.

Không dùng một request GET vào trang health làm synthetic transaction nếu mục tiêu là chứng minh write path, database commit hoặc queue processing.

### 11.1. Smoke test không được tạo tải lớn

Sau restart, dependency có thể còn headroom thấp. Dùng số lượng operation nhỏ, có quota và dữ liệu riêng. Smoke test cần xác nhận chức năng, không phải tạo load test mới.

### 11.2. Phân biệt smoke test và soak

Smoke test xác nhận một số capability cốt lõi hoạt động. Soak hoặc steady-state test giữ workload đủ lâu để phát hiện queue growth, memory drift, retry accumulation và resource leak. Một smoke pass không thay thế steady-state verification.

## 12. Kiểm tra SLI và chất lượng phục vụ

Sau restart, đo:

- Success rate theo route/capability.
- Error và timeout rate.
- p50/p95/p99 latency.
- Offered, accepted và completed request rate.
- Retry attempt trên mỗi operation logic.
- Connection pool wait và dependency latency.
- Queue depth, oldest age và completion rate.
- CPU, memory, GC, disk và network.
- Replication lag và transaction pending.

So sánh với baseline ở workload tương đương. Nếu traffic sau restart thấp hơn đáng kể, latency đẹp không chứng minh hệ thống có thể phục vụ ở mức tải mục tiêu.

### 12.1. Đặt recovery gate trước khi chạy

Gate nên được xác định trước:

- Error rate dưới ngưỡng.
- Latency percentile trong SLO.
- Throughput đạt mức mục tiêu.
- Queue không tích tụ và oldest age trong giới hạn.
- Dependency và pool ổn định.
- Data integrity đạt.
- Telemetry đủ mới và đủ mẫu.

Yêu cầu các điều kiện giữ qua nhiều cửa sổ liên tiếp. Một mẫu tốt hoặc một request thành công không đủ.

### 12.2. Theo dõi error budget

Restart có thể tạo một khoảng lỗi ngắn nhưng đáng kể. Tính mức tiêu thụ error budget theo SLI đã định nghĩa. Không chỉ báo thời điểm service bắt đầu trả 200; cần báo khoảng thời gian SLI bị suy giảm.

## 13. Phục hồi một phần và graceful degradation

Một hệ thống phân tán có thể phục hồi theo từng capability. Ví dụ, đọc catalog hoạt động trước, tạo đơn cần database khác nên vẫn chưa ready, notification đang degraded nhưng có thể queue lại.

Phân loại trạng thái:

| Trạng thái | Ý nghĩa | Hành vi |
|---|---|---|
| Healthy | Các capability mục tiêu đáp ứng SLI | Phục vụ đầy đủ |
| Partially recovered | Một số capability hoạt động | Chỉ route capability ready |
| Degraded | Chức năng tùy chọn hoặc dependency phụ bị lỗi | Phục vụ theo degraded contract |
| Unavailable | Critical path không thể phục vụ đúng | Không nhận thao tác không an toàn |
| Recovery unknown | Thiếu bằng chứng hoặc transaction chưa rõ | Giữ giới hạn, điều tra và reconciliation |

Không quảng bá toàn service healthy khi chỉ một route hoạt động. Nếu nền tảng chỉ hỗ trợ readiness tổng, cần chọn tiêu chí bảo vệ critical path và báo rõ capability còn degraded qua telemetry hoặc status endpoint.

## 14. Kiểm tra restart loop và crash recovery

Restart loop có thể làm tình hình tệ hơn:

- Process crash do lỗi cấu hình hoặc dependency.
- Orchestrator restart.
- Startup burst tăng lên.
- Probe fail trước khi initialization xong.
- Process crash hoặc bị restart tiếp.

Theo dõi restart count, exit reason, startup duration, probe failure và dependency errors. Backoff của orchestrator giảm tần suất restart nhưng không sửa nguyên nhân. Runbook cần xác định khi nào pause rollout, giữ instance out of traffic hoặc yêu cầu can thiệp.

### 14.1. Restart có chủ đích

Trong test, restart process tại điểm xác định: sau khi nhận request, trước commit, sau commit nhưng trước response, khi consumer đang xử lý hoặc khi pool có connection. Mỗi điểm cần có expectation về retry, replay và data state.

### 14.2. Restart một instance và toàn cụm

Restart một instance kiểm tra khả năng thay thế node. Restart cả cụm kiểm tra cold start và startup storm. Hai bài test có blast radius và tiêu chí khác nhau; cần chạy trong môi trường phù hợp.

## 15. Thiết kế bài kiểm thử end-to-end sau restart

Một kịch bản nên mô tả:

1. Baseline và workload.
2. Trạng thái process trước restart.
3. Điểm inject restart hoặc crash.
4. Caller behavior và retry policy.
5. Expected state của transaction/queue.
6. Readiness và routing criteria.
7. Synthetic operation sau restart.
8. Reconciliation.
9. Steady-state window.
10. Stop condition và evidence.

| Kịch bản | Điểm restart | Điều cần xác minh |
|---|---|---|
| Restart trước khi nhận traffic | Sau process start | Readiness không true quá sớm |
| Restart khi request đang xử lý | Trước commit | Retry không tạo side effect sai |
| Restart sau commit trước response | Sau commit | Idempotency trả kết quả cũ |
| Restart khi consumer đang xử lý | Trước ack/offset commit | Redelivery an toàn |
| Restart khi cache lạnh | Sau process start | Warm-up có giới hạn và data freshness đúng |
| Restart khi dependency chậm | Trong reconnect | Không restart loop hoặc retry storm |
| Restart sau config rotation | Khi refresh secret/cert | Client mới dùng credential hợp lệ |
| Restart sau failover | Sau đổi primary | Pool và routing trỏ đúng dependency |
| Restart toàn cụm | Nhiều instance cùng mất | Startup load được giới hạn |

## 16. Ví dụ: xác minh API sau khi process restart

Giả sử order API được restart sau khi node gặp lỗi. Load balancer có thể vẫn giữ endpoint cũ trong một khoảng ngắn; database primary đã failover; cache local bị mất.

Quy trình xác minh:

1. Xác nhận process mới chạy đúng build và config.
2. Kiểm tra database client tạo pool và query kiểm tra thành công.
3. Xác nhận endpoint mới đăng ký, endpoint cũ được drain.
4. Gọi API đọc đơn hàng qua gateway.
5. Gửi một create-order test với idempotency key duy nhất.
6. Đọc lại order theo operation ID.
7. Xác minh reservation và event không bị nhân đôi.
8. Kiểm tra queue consumer xử lý event và oldest age giảm.
9. Duy trì workload mục tiêu qua cửa sổ steady-state.

Chỉ kết luận phục hồi đầy đủ khi đường gateway, database, queue và dữ liệu đều đạt. Nếu read hoạt động nhưng write path chưa sẵn sàng, báo cáo phục hồi một phần.

## 17. Ví dụ: xác minh worker sau khi restart

Một worker xử lý job thanh toán bất đồng bộ. Process restart khi một message đang in-flight.

Các bước:

1. Gửi message có message ID và operation ID riêng.
2. Chờ worker nhận message và bắt đầu xử lý.
3. Restart worker tại điểm đã xác định trước ack.
4. Quan sát broker redelivery hoặc cơ chế resume.
5. Kiểm tra operation store và provider transaction.
6. Xác minh một side effect logic duy nhất.
7. Kiểm tra offset/ack và queue age.
8. Giữ workload tiếp tục để xác nhận completion rate ổn định.

Worker process alive hoặc consumer connected chưa chứng minh job đã xử lý. Cần kiểm tra side effect, trạng thái operation và message acknowledgement.

## 18. Observability và bằng chứng phục hồi

Mỗi lần restart/recovery nên có experiment ID, restart event ID và correlation ID. Thu thập:

- Process start/stop time và exit reason.
- Build, image digest và config version.
- Startup, readiness và liveness transition.
- Endpoint registration và routing update.
- Dependency connect/auth/query result.
- Connection pool active, idle, wait và error.
- Cache warm-up, hit/miss và source version.
- Queue assignment, lag, in-flight, retry và completion.
- Request success/error/timeout và latency percentile.
- Operation ID, transaction state và reconciliation.
- Resource metrics và telemetry freshness.

Không ghi secret, token hoặc payload nhạy cảm. Dùng ID, version, timestamp và kết quả đã được lọc.

### 18.1. Bằng chứng từ nhiều lớp

| Lớp | Bằng chứng |
|---|---|
| Process | Startup event, runtime health, restart count |
| Control plane | Ready endpoint, route table, registration |
| Network | Request đến instance mới, không còn route đến instance cũ |
| Application | Synthetic transaction và response assertion |
| Data | Read-after-write, version, invariant và transaction state |
| Async | Message processed, offset/ack, backlog drain |
| SLI | Success rate, latency, error budget và steady-state window |

Một nguồn bằng chứng đơn lẻ có thể sai hoặc thiếu. Đối chiếu các lớp để xác nhận request thật đi qua đúng đường và kết quả cuối cùng đúng.

## 19. Đo thời gian phục hồi

Định nghĩa mốc trước khi chạy:

| Mốc | Ý nghĩa |
|---|---|
| T_restart | Process restart bắt đầu |
| T_startup | Process mới hoàn tất startup |
| T_ready | Instance được đánh dấu ready |
| T_routed | Traffic thực sự được định tuyến đến instance mới |
| T_first_success | Request đầu tiên thành công |
| T_functional | Synthetic operation hoàn tất đúng |
| T_data | Dữ liệu và side effect được đối soát |
| T_backlog | Backlog về giới hạn |
| T_steady | SLI và resource ổn định qua cửa sổ |

Có thể báo cáo nhiều duration:

\[
T_{\text{ready}} = T_{\text{ready}} - T_{\text{restart}}
\]

\[
T_{\text{functional recovery}} = T_{\text{functional}} - T_{\text{restart}}
\]

\[
T_{\text{full recovery}} = T_{\text{steady}} - T_{\text{restart}}
\]

Không dùng T_first_success làm thời gian phục hồi đầy đủ. Nếu service có nhiều capability, báo thời gian phục hồi cho từng capability và xác định mốc nào là RTO mục tiêu.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Process chạy được được coi là phục hồi | Request thật vẫn có thể lỗi | Xác minh end-to-end |
| Probe chỉ kiểm tra port | Instance nhận traffic quá sớm | Readiness theo capability |
| Liveness phụ thuộc mọi dependency | Restart loop khi backend tạm lỗi | Tách process health khỏi dependency readiness |
| Chỉ gọi localhost | Bỏ qua routing và DNS | Test qua đường caller thật |
| Chỉ chạy GET health | Không kiểm tra write, transaction hoặc queue | Synthetic operation có assertion |
| Chỉ nhìn consumer count | Worker có thể không xử lý message | Xác minh message và side effect |
| Không kiểm tra request đang dở | Duplicate hoặc unknown transaction | Idempotency và reconciliation |
| Chỉ đo first success | Bỏ sót backlog và SLI | Đo functional recovery và steady state |
| Bỏ qua stale connection | Caller vẫn gọi endpoint cũ | Kiểm tra DNS, keep-alive và drain |
| Không kiểm tra data version | Cache/replica cũ được coi là mới | Version và freshness gate |
| Chạy smoke test tải lớn | Làm dependency quá tải sau restart | Giới hạn synthetic traffic |
| Không giữ telemetry qua restart | Mất timeline cần thiết | Collector độc lập và event correlation |

## 21. Checklist trước khi kết luận

- [ ] Capability cần phục hồi được xác định rõ.
- [ ] Process alive, startup complete, ready, serving và steady state được phân biệt.
- [ ] Startup/readiness/liveness có semantics phù hợp.
- [ ] Endpoint mới đã được đăng ký và routing thực sự chuyển đến đúng instance.
- [ ] Endpoint cũ và stale connection được xử lý.
- [ ] Dependency client, pool, token và certificate hoạt động.
- [ ] Cache và state tạm được khôi phục theo freshness/consistency policy.
- [ ] Worker/consumer nhận partition và xử lý message đúng.
- [ ] Request đang dở và transaction unknown được đối soát.
- [ ] Synthetic read/write operation đi qua đường caller thật và có assertion.
- [ ] Side effect không bị lặp và dữ liệu giữ invariant.
- [ ] SLI đạt ở workload đại diện qua cửa sổ xác minh.
- [ ] Queue, retry và resource không còn xu hướng tích tụ.
- [ ] RTO được tính theo functional recovery hoặc mốc đã định nghĩa.
- [ ] Evidence từ process, control plane, network, application, data và SLI được liên kết.

Phục hồi process chỉ là một bước trong phục hồi dịch vụ. Muốn xác minh dịch vụ thực sự phục vụ đúng, cần đi từ startup và readiness qua routing, dependency, request nghiệp vụ, dữ liệu, queue và SLI. Một request đầu tiên thành công hoặc một probe xanh chưa đủ nếu transaction còn unknown, worker chưa xử lý message hoặc backlog vẫn tăng. Khi capability, recovery gate và evidence được định nghĩa trước, nhóm có thể đo thời gian phục hồi chính xác, phát hiện trạng thái phục hồi một phần và chỉ kết luận hoàn tất khi chức năng cùng dữ liệu đã được xác minh qua đường truy cập thực.
