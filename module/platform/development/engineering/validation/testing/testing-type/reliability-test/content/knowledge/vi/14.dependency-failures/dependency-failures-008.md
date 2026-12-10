# Xác minh fallback vẫn giữ quy tắc nghiệp vụ

Khi một dependency chậm, lỗi hoặc tạm thời không truy cập được, service có thể dùng fallback để tiếp tục cung cấp một phần chức năng. Fallback có thể là dữ liệu cache, giá trị mặc định, replica, kết quả gần nhất, hàng đợi xử lý sau hoặc một capability thay thế. Tuy nhiên, việc trả về một response thành công về mặt kỹ thuật chưa chứng minh hệ thống vẫn đúng về mặt nghiệp vụ. Một giá trị dự phòng có thể cũ, thiếu quyền, không nhất quán hoặc vi phạm một invariant quan trọng.

Ví dụ, nếu dịch vụ kiểm tra tồn kho không phản hồi, trả về “còn hàng” theo mặc định có thể dẫn đến oversell. Nếu dịch vụ xác thực không sẵn sàng, bỏ qua kiểm tra quyền để giữ availability có thể cho phép truy cập trái phép. Nếu dịch vụ định giá lỗi, dùng giá cache cũ có thể tạo giao dịch với giá đã hết hiệu lực. Nếu dịch vụ chống gian lận timeout, tự động cho phép mọi giao dịch có thể làm mất hàng rào rủi ro. Những fallback này có thể làm dashboard availability đẹp hơn trong khi tính đúng đắn và an toàn của nghiệp vụ suy giảm.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Dependency gặp sự cố, nội dung hướng dẫn cách xác định fallback contract, phân biệt fail-open và fail-closed, bảo vệ business invariant, kiểm soát dữ liệu stale, giới hạn degraded mode, kiểm tra tính nhất quán và idempotency, đồng thời đo lường tác động đến người dùng bằng fault injection có kiểm soát.

## 1. Fallback giải quyết điều gì và không giải quyết điều gì?

Fallback là đường xử lý thay thế được kích hoạt khi đường xử lý chính không thể hoàn thành trong điều kiện đã định. Mục tiêu thường là duy trì một capability giới hạn, giảm tác động đến người dùng hoặc trì hoãn công việc đến khi dependency phục hồi.

Fallback có thể gồm:

- Đọc dữ liệu từ cache hoặc replica đã biết trạng thái freshness.
- Trả kết quả gần nhất trong giới hạn tuổi dữ liệu cho phép.
- Tắt tạm một capability phụ, ví dụ recommendation hoặc analytics.
- Chuyển request sang replica/region khác.
- Đưa command vào durable queue để xử lý sau.
- Dùng thuật toán đơn giản hơn đã được kiểm chứng.
- Giảm chất lượng hoặc số lượng kết quả trong một giới hạn rõ ràng.
- Từ chối có kiểm soát và hướng dẫn người dùng thử lại khi không có fallback an toàn.

Fallback không tự sửa lỗi dependency, không bảo đảm dữ liệu luôn mới và không biến một thao tác không an toàn thành an toàn. Nó chỉ là một lựa chọn xử lý khác. Mỗi lựa chọn phải có contract, điều kiện kích hoạt, giới hạn thời gian, quyền sử dụng dữ liệu và hành vi khi không thể đáp ứng invariant.

### 1.1. Availability và correctness là hai chiều độc lập

Một response HTTP 200 có thể vẫn sai về nghiệp vụ. Ví dụ hệ thống trả về giá trị mặc định `available=true` trong khi tồn kho thực tế bằng 0. Availability của endpoint có vẻ tăng, nhưng correctness giảm.

Đánh giá fallback trên ít nhất hai trục:

1. **Khả năng phục vụ:** request có nhận được kết quả trong deadline không?
2. **Tính đúng đắn:** kết quả có giữ đúng invariant, quyền hạn, freshness và semantics nghiệp vụ không?

Với capability có rủi ro cao, correctness là điều kiện bắt buộc. Không được bù trừ một vi phạm invariant bằng tỷ lệ response thành công cao hơn.

### 1.2. Fallback phải là hành vi được thiết kế trước

Không nên phát sinh fallback ngẫu hứng trong exception handler chung. Cần xác định rõ:

- Dependency nào có fallback.
- Lỗi nào kích hoạt fallback: timeout, connection refused, 5xx, stale replica hay overload.
- Lỗi nào không được fallback: authentication failure, schema mismatch, invalid request hoặc data corruption.
- Dữ liệu/thành phần thay thế đến từ đâu.
- Điều kiện freshness, version và authorization.
- Thời gian degraded mode tối đa.
- Điều kiện quay lại đường xử lý chính.
- Metric, alert và evidence để chứng minh fallback đang hoạt động đúng.

## 2. Xác định business invariant trước khi chọn fallback

Business invariant là điều kiện phải luôn đúng trong trạng thái hợp lệ của hệ thống. Fallback chỉ an toàn nếu giữ được các invariant áp dụng cho capability đó.

Ví dụ:

| Nghiệp vụ | Invariant cần giữ | Fallback nguy hiểm |
|---|---|---|
| Tồn kho | Không xác nhận số lượng vượt khả năng cung ứng theo policy | Mặc định `in_stock=true` khi inventory timeout |
| Thanh toán | Không capture hai lần cùng operation; amount/currency phải khớp | Retry payment không idempotency hoặc dùng amount cũ |
| Phân quyền | Chỉ principal có quyền mới được thực hiện hành động | Cho phép truy cập khi authorization service lỗi |
| Định giá | Giá áp dụng phải thuộc policy/version có hiệu lực | Dùng giá cache không có expiry hoặc version check |
| Hạn mức | Không vượt quota/credit limit | Mặc định còn hạn mức khi risk/limit service lỗi |
| Đơn hàng | State transition phải hợp lệ và không lùi version | Ghi trạng thái từ dữ liệu stale |
| Queue | Message đã ACK phải có durable handoff hoặc side effect đã commit | ACK trước khi lưu công việc |
| Dữ liệu cá nhân | Không tiết lộ dữ liệu vượt quyền | Fallback sang cache không phân vùng theo tenant |

### 2.1. Invariant cấp dữ liệu

Một số invariant có thể biểu diễn trực tiếp:

- Số lượng tồn kho khả dụng không âm.
- Tổng ledger debit/credit cân bằng theo quy tắc kế toán.
- Một operation ID chỉ tạo một side effect có tính chất đơn nhất.
- Version trạng thái chỉ tăng, không bị ghi lùi bởi dữ liệu cũ.
- Một bản ghi tenant A không được trả cho principal của tenant B.
- Giá/thuế/tiền tệ dùng trong một transaction phải cùng bộ policy/version hợp lệ.
- Một message chỉ được ACK sau khi đã được xử lý hoặc chuyển giao bền vững theo contract.

Invariant cần được kiểm tra tại nguồn dữ liệu cuối cùng, không chỉ trên response được tạo bởi fallback. Nếu fallback trả một giá trị không thể ghi nhận an toàn, cần phân biệt rõ đó là preview/read-only result hay quyết định nghiệp vụ có hiệu lực.

### 2.2. Invariant cấp quy trình

Một quy trình nhiều bước có thể cần bảo đảm thứ tự. Ví dụ chỉ capture payment sau khi order được xác nhận; chỉ phát `OrderShipped` sau khi shipment record được commit; chỉ cấp quyền sau khi kiểm tra policy và tenant context.

Fallback không được bỏ qua một bước bắt buộc chỉ vì dependency của bước đó lỗi. Nếu không thể hoàn tất toàn bộ quy trình, có thể chuyển sang trạng thái `PENDING`, `REQUIRES_REVIEW` hoặc `DEGRADED` theo state machine đã thiết kế. Trạng thái trung gian phải có owner, timeout và reconciliation.

## 3. Fail-open và fail-closed

Fail-open tiếp tục cho phép hành động khi dependency kiểm soát không khả dụng. Fail-closed từ chối hoặc trì hoãn hành động nếu không thể xác minh điều kiện bắt buộc. Không có lựa chọn nào phù hợp cho mọi dependency; quyết định phải dựa trên hậu quả khi cho phép sai và khi từ chối đúng.

| Loại capability | Hướng thường an toàn | Lý do cần đánh giá |
|---|---|---|
| Authorization/permission | Fail-closed | Không xác minh được quyền thì không nên cấp quyền mới |
| Payment capture | Fail-closed hoặc pending | Tránh capture không rõ kết quả/duplicate |
| Inventory reservation | Fail-closed hoặc reservation pending | Tránh oversell và double reservation |
| Recommendation | Degraded/fail-open với capability phụ | Có thể bỏ recommendation mà vẫn phục vụ nội dung chính |
| Analytics event | Durable queue/buffer có giới hạn | Có thể xử lý sau nếu không làm mất dữ liệu bắt buộc |
| Search suggestion | Cache/fallback đơn giản | Kết quả có thể giảm chất lượng nhưng phải phân quyền đúng |
| Fraud/risk decision | Theo policy rủi ro; thường fail-closed hoặc review | Cho phép giao dịch khi không đánh giá được có thể tăng tổn thất |

### 3.1. Không dùng fail-open chỉ để đạt availability

Nếu authorization service lỗi, một response thành công không được tạo bằng cách bỏ qua quyền. Nếu fraud service timeout, không mặc định mọi giao dịch hợp lệ. Nếu kiểm tra quota không thể chạy, không mặc định quota vô hạn.

Có thể có policy ngoại lệ được phê duyệt cho một số hành động rủi ro thấp, nhưng policy phải được định nghĩa trước, có scope, thời hạn, audit và giới hạn. Ví dụ cho phép đọc một số nội dung public khi entitlement service lỗi có thể hợp lệ; cho phép sửa dữ liệu nhạy cảm mà không xác minh quyền thường không.

### 3.2. Fail-closed cũng cần thiết kế để không gây lỗi dây chuyền

Fail-closed không có nghĩa giữ request vô hạn hoặc làm cạn thread. Khi không thể xác minh điều kiện bắt buộc:

- Trả lỗi có phân loại và retry guidance.
- Dùng timeout hữu hạn và bulkhead.
- Không giữ connection/lock trong lúc chờ dependency.
- Ghi nhận trạng thái pending nếu nghiệp vụ hỗ trợ.
- Cho phép người dùng tra cứu trạng thái operation.
- Có quy trình phục hồi/reconciliation khi dependency trở lại.

Một hệ thống từ chối an toàn nhưng giữ hàng nghìn request chờ vô hạn vẫn có thể tạo outage lớn hơn.

## 4. Phân loại fallback theo nguồn thay thế

### 4.1. Cache fallback

Cache có thể cung cấp kết quả gần nhất khi dependency gốc không phản hồi. Cần biết cache chứa dữ liệu nào, được tạo khi nào, version nào, tenant/authorization scope nào và có thể stale tối đa bao lâu.

Cache fallback an toàn hơn với dữ liệu ít thay đổi hoặc chỉ dùng để hiển thị. Với quyết định ghi, giá, hạn mức, tồn kho hoặc quyền truy cập, stale data có thể làm vi phạm invariant. Cần giới hạn theo capability: cache có thể phục vụ màn hình đọc nhưng không được tự động dùng để xác nhận giao dịch.

### 4.2. Replica hoặc region thay thế

Replica có thể có replication lag. Chuyển read sang replica cần kiểm tra consistency requirement, watermark/version và read-after-write. Chuyển write sang region khác cần xác minh fencing, single-writer ownership và khả năng tránh split-brain.

Không coi replica healthy là replica đủ mới. Health check cần kết hợp lag và role. Với dữ liệu yêu cầu read-your-writes, có thể cần route về primary hoặc chờ replica vượt qua commit watermark.

### 4.3. Giá trị mặc định

Default value phù hợp khi giá trị đó thật sự trung tính theo semantics. Ví dụ số recommendation bằng 0 có thể chấp nhận nếu recommendation là optional. Default `authorized=true`, `stock=unlimited` hoặc `credit_limit=unbounded` thường phá vỡ quy tắc nghiệp vụ.

Đừng nhầm `null`, `unknown` và `false`. Nếu không thể xác minh một điều kiện, biểu diễn trạng thái unknown rõ ràng thay vì ép thành true/false để code dễ chạy.

### 4.4. Thuật toán thay thế

Một thuật toán đơn giản hơn có thể thay thế mô hình hoặc dependency phức tạp trong thời gian outage. Cần kiểm tra giới hạn miền đầu vào, độ chính xác tối thiểu, version và các invariant. Nếu thuật toán thay thế chỉ là ước lượng, response phải đánh dấu là estimate và không được dùng làm quyết định cuối nếu policy yêu cầu kết quả chính xác.

### 4.5. Queue/buffer và xử lý sau

Nếu dependency nhận lệnh tạm thời không sẵn sàng, có thể lưu command vào durable queue. Cần xác định thời điểm xác nhận với người dùng: đã tiếp nhận hay đã hoàn tất. Không báo `completed` khi chỉ mới enqueue.

Queue fallback cần có capacity limit, retention, ordering, deduplication, backpressure và deadline. Nếu queue đầy, từ chối có kiểm soát thay vì nhận vô hạn rồi mất dữ liệu.

## 5. Fallback contract

Mỗi fallback nên có một contract rõ ràng, có thể review và test được. Contract mô tả đầu vào, điều kiện kích hoạt, kết quả thay thế và invariant phải giữ.

Một fallback contract tối thiểu gồm:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Capability | Fallback phục vụ chức năng nào? |
| Trigger | Lỗi nào kích hoạt fallback? |
| Exclusions | Lỗi nào không được fallback? |
| Source | Dữ liệu/thành phần thay thế đến từ đâu? |
| Freshness | Dữ liệu tối đa được cũ bao lâu? |
| Version | Có kiểm tra schema/policy/version không? |
| Authorization | Principal/tenant scope được giữ thế nào? |
| Invariants | Điều kiện nghiệp vụ nào phải luôn đúng? |
| Side effects | Fallback có ghi dữ liệu/gửi lệnh không? |
| Idempotency | Retry/redelivery được xử lý ra sao? |
| Duration | Degraded mode tối đa bao lâu? |
| Exit condition | Khi nào quay lại primary? |
| Observability | Metric, log, trace và alert nào chứng minh hành vi? |
| Recovery | Dữ liệu tạm được reconcile thế nào? |

### 5.1. Trigger phải phân biệt lỗi tạm thời và lỗi logic

Timeout, connection reset hoặc 503 có thể là lỗi tạm thời. 401/403, schema validation failure, invalid signature hoặc payload conflict thường không phải tín hiệu để dùng fallback thay thế kết quả. Nếu fallback được kích hoạt cho mọi exception, một lỗi lập trình hoặc security denial có thể bị che giấu.

Nên có error taxonomy và mapping rõ:

- Transient dependency failure: retry/fallback theo policy.
- Dependency overload: backpressure, circuit breaker hoặc degraded mode.
- Authentication/authorization denial: giữ nguyên denial.
- Invalid input/schema: reject và báo lỗi dữ liệu.
- Data corruption/invariant violation: fail closed, alert và điều tra.
- Unknown outcome: giữ pending/unresolved, reconcile trước khi retry side effect.

### 5.2. Fallback response cần biểu diễn provenance

Response nên cho biết dữ liệu đến từ primary, cache, replica hay estimate; thời điểm cập nhật; version; mức freshness; và capability bị giới hạn. Không cần phơi bày chi tiết nội bộ cho mọi người dùng, nhưng hệ thống và operator phải phân biệt được nguồn kết quả.

Ví dụ metadata nội bộ:

```json
{
  "source": "cache",
  "source_version": 1842,
  "observed_at": "2026-12-10T04:00:00Z",
  "fallback": true,
  "capability": "read-only",
  "freshness_budget_seconds": 300
}
```

Đây là ví dụ cấu trúc; schema thực tế cần dùng timestamp/version phù hợp. Không dùng metadata do client tự gửi để quyết định provenance.

## 6. Freshness, version và consistency của dữ liệu fallback

Dữ liệu fallback thường không mới bằng nguồn chính. Cần định nghĩa freshness budget theo nghiệp vụ thay vì chọn một TTL chung cho mọi dữ liệu.

Ví dụ:

- Nội dung mô tả sản phẩm có thể chấp nhận cache cũ vài phút.
- Giá đang hiển thị có thể cần version và thời hạn hiệu lực.
- Tồn kho cho phép hiển thị ước lượng nhưng không xác nhận reservation từ dữ liệu cũ.
- Quyền truy cập có thể cần trạng thái mới nhất khi quyền vừa bị thu hồi.
- Balance/ledger không nên dùng cache stale để xác nhận số dư có thể chi tiêu.

### 6.1. Freshness budget

Freshness budget là tuổi dữ liệu tối đa mà capability cho phép sử dụng. Nó phải được xác định theo tác động của stale data.

Một kiểm tra cơ bản:

\[
data\_age = now - source\_observed\_at
\]

Chỉ sử dụng fallback nếu `data_age` nằm trong budget của capability và version/policy vẫn hợp lệ. Dùng monotonic clock cho deadline trong process; timestamp nguồn cần được đồng bộ và có xử lý clock skew.

### 6.2. Version và monotonicity

Version giúp ngăn dữ liệu cũ ghi đè dữ liệu mới. Khi nhận fallback result, so sánh version với version đã quan sát/commit. Nếu version thấp hơn, có thể chỉ cho phép hiển thị thông tin cũ có gắn nhãn; không dùng để cập nhật state hoặc đưa ra quyết định không được phép.

Một state transition cần kiểm tra expected version hoặc conditional update. Ví dụ chỉ cập nhật order từ version 12 lên 13; response cache version 11 không được phép ghi lùi state.

### 6.3. Read-your-writes và session consistency

Người dùng vừa cập nhật dữ liệu có thể đọc lại ngay. Nếu primary lỗi và fallback sang replica lag, người dùng có thể thấy trạng thái cũ. Cần hỗ trợ read-your-writes bằng commit token/watermark, route về nguồn có version đủ mới hoặc trả trạng thái pending thay vì giả vờ cập nhật chưa xảy ra.

### 6.4. Stale-while-revalidate

Stale-while-revalidate có thể trả cache cũ trong khi làm mới nền. Chỉ áp dụng cho capability cho phép dữ liệu cũ. Cần giới hạn stale age, không trả stale sau expiry, và không dùng kết quả nền chưa xác minh để thực hiện side effect. Nếu refresh thất bại, phải giữ provenance và stale status.

### 6.5. Cache key và authorization scope

Cache key cần chứa mọi yếu tố ảnh hưởng đến kết quả: tenant, principal scope, locale, currency, policy version, feature flag hoặc resource identity. Nếu cache key bỏ tenant hoặc permission context, fallback có thể trả dữ liệu của người khác.

Không được coi cache là trusted authorization decision nếu cache không có version/expiry và cơ chế invalidation tương ứng. Khi quyền bị thu hồi, stale positive authorization có thể tạo truy cập trái phép.

## 7. Bảo vệ quy tắc nghiệp vụ trong từng miền

### 7.1. Authorization và entitlement

Khi authorization dependency không sẵn sàng, fallback phải giữ nguyên ranh giới quyền. Có thể dùng policy snapshot có chữ ký, version và TTL ngắn nếu threat model cho phép; nếu không xác minh được policy, từ chối hoặc yêu cầu thử lại.

Kiểm thử:

- Principal có quyền trước outage nhưng bị thu hồi trong outage.
- Principal thuộc tenant khác yêu cầu cùng resource.
- Cache có policy version cũ.
- Permission service timeout so với trả 403 thật.
- Fallback không phân biệt read và write scope.
- Audit log ghi rõ quyết định được đưa ra từ nguồn nào.

### 7.2. Inventory và reservation

Cache tồn kho có thể dùng để hiển thị số lượng ước tính, nhưng reservation cần atomic check tại nguồn có thẩm quyền hoặc cơ chế reservation token có giới hạn. Nếu inventory service lỗi, có thể nhận yêu cầu vào trạng thái pending nhưng không được xác nhận đã giữ hàng khi chưa có durable reservation.

Invariant ví dụ:

\[
available\_quantity = on\_hand - reserved - allocated
\]

Không để `available_quantity` âm. Concurrent request và fallback từ nhiều instance phải được kiểm tra bằng transaction/conditional update hoặc cơ chế phân bổ được thiết kế.

### 7.3. Pricing, tax và currency

Giá cache cần chứa currency, price list version, effective time, region, customer segment và tax context. Không dùng giá của tenant/segment khác. Nếu giá hết hiệu lực, có thể hiển thị quote cũ với cảnh báo nhưng không xác nhận order theo quote đó nếu policy yêu cầu giá mới.

Kiểm thử daylight/timezone, promotion expiry và policy update trong lúc dependency giá lỗi. Fallback phải tránh kết hợp giá từ version mới với thuế từ version cũ nếu chúng không tương thích.

### 7.4. Payment và ledger

Không dùng fallback để tự kết luận payment thành công khi provider timeout. Kết quả có thể là unknown: provider đã capture nhưng response bị mất. Dùng idempotency key, query trạng thái hoặc reconciliation. Không phát `PaymentSucceeded` khi chưa có evidence đủ theo contract.

Ledger entry cần idempotent theo operation ID và không bị ghi hai lần do retry. Nếu provider không thể xác nhận, chuyển sang pending/review thay vì trả một trạng thái cuối không có căn cứ.

### 7.5. Quota, rate limit và fraud/risk

Nếu quota service lỗi, default unlimited có thể làm hệ thống bị abuse hoặc vượt chi phí. Có thể dùng local budget được cấp trước theo lease/token có giới hạn, nếu thiết kế có thể bảo đảm tổng quota. Nếu không, fail closed hoặc giảm capability.

Fraud/risk fallback phải theo policy đã phê duyệt. Một số giao dịch có thể chuyển sang manual review; một số loại rủi ro thấp có thể dùng rule set snapshot đã version hóa. Không tự động bỏ qua risk check chỉ để duy trì throughput.

### 7.6. Search, recommendation và nội dung phụ

Các capability phụ thường có fallback đơn giản hơn: danh sách phổ biến, kết quả cache hoặc bỏ module recommendation. Tuy nhiên, vẫn cần giữ tenant isolation, visibility/entitlement và lọc nội dung. Search fallback không được trả document mà principal không có quyền xem.

## 8. Degraded mode và giới hạn thời gian

Degraded mode là trạng thái hệ thống phục vụ một tập capability nhỏ hơn khi một hoặc nhiều dependency không sẵn sàng. Nó phải được định nghĩa như một mode vận hành chính thức, không phải trạng thái mơ hồ.

Mô tả mỗi mode:

- Capability còn hoạt động.
- Capability bị tắt hoặc chuyển pending.
- Quy tắc dữ liệu stale.
- Quyền và tenant scope.
- Giới hạn request/concurrency.
- Thời gian tối đa.
- Điều kiện exit/recovery.
- Owner và alert.

### 8.1. Degraded mode không được kéo dài vô hạn

Cache stale lâu dần có thể vượt freshness budget; queue buffer có thể đầy; local quota token có thể hết; policy snapshot có thể bị thu hồi. Cần đặt maximum degraded duration và hành vi khi hết hạn: fail closed, chuyển manual review, từ chối write hoặc yêu cầu operator action.

### 8.2. Hysteresis và tránh flapping

Nếu fallback bật/tắt theo một lỗi đơn lẻ, hệ thống có thể flapping giữa primary và fallback. Dùng threshold, consecutive success/failure, circuit breaker state và recovery window. Nhưng hysteresis không được trì hoãn việc chặn một kết quả sai hoặc nguy hiểm.

### 8.3. Capability-specific readiness

Service có thể vẫn sẵn sàng cho read-only nhưng không sẵn sàng cho write. Có thể dùng route/capability status hoặc response state rõ ràng. Không báo toàn bộ service healthy khi một capability quan trọng đang degraded mà không có metric/alert riêng.

## 9. Circuit breaker, timeout, retry và bulkhead

Fallback thường được kích hoạt cùng với resilience mechanism. Cần phối hợp để tránh fallback trở thành nguồn quá tải thứ hai.

### 9.1. Timeout

Timeout phải nhỏ hơn request deadline còn lại và phản ánh latency budget của dependency. Nếu chờ primary quá lâu rồi mới fallback, fallback có thể không còn giá trị. Timeout quá ngắn lại gây fallback không cần thiết khi dependency chỉ chậm nhẹ.

### 9.2. Circuit breaker

Circuit breaker có thể mở khi dependency lỗi vượt ngưỡng, ngăn request tiếp tục dồn vào dependency. Trong trạng thái open, service có thể trả fallback nếu contract cho phép. Half-open chỉ cho một số probe có giới hạn để xác minh phục hồi.

Không coi breaker open là bằng chứng fallback an toàn. Phải kiểm tra nguồn fallback, freshness và business invariant trong trạng thái open.

### 9.3. Retry

Retry chỉ phù hợp với lỗi transient và operation có thể lặp an toàn. Retry trước fallback có thể làm tăng latency; retry sau fallback có thể gây side effect trùng nếu không có idempotency. Đặt attempt budget và deadline chung giữa các lớp.

### 9.4. Bulkhead và concurrency limit

Tách pool/thread/queue cho primary và fallback nếu chúng có resource khác nhau. Giới hạn số request fallback để cache, replica hoặc local computation không bị quá tải. Nếu fallback dùng chung database, nó có thể làm dependency đang yếu hơn nữa.

### 9.5. Tránh retry/fallback amplification

Một request có thể gọi primary, retry hai lần, fallback, rồi retry refresh cache. Nếu mỗi lớp độc lập, số thao tác và thời gian có thể vượt xa budget. Ghi attempt trace, đặt global deadline và giới hạn tổng công việc cho một logical request.

## 10. Khi fallback có side effect hoặc lưu công việc chờ

Fallback queue/buffer không đơn giản là response thay thế. Nó tạo một trạng thái công việc cần theo dõi đến khi hoàn tất.

### 10.1. Accepted khác với completed

Nếu command được lưu vào queue, response nên biểu diễn `accepted/pending` với operation ID, không báo `completed`. Người dùng và downstream cần biết trạng thái có thể thay đổi sau đó.

### 10.2. Durable handoff

Trước khi xác nhận đã tiếp nhận, command phải được lưu bền vững theo durability contract. Nếu buffer chỉ nằm trong memory của process, crash có thể làm mất command. Cần xác minh replication, persistence, retention và behavior khi queue đầy.

### 10.3. Idempotency và ordering

Command có thể được gửi lại khi client timeout. Dùng operation ID/idempotency key ổn định. Nếu nhiều command liên quan một aggregate, giữ ordering hoặc version check để không áp dụng trạng thái cũ sau trạng thái mới.

### 10.4. Reconciliation sau khi dependency phục hồi

Khi primary trở lại, không replay mù toàn bộ buffer. Đối chiếu command đã hoàn tất, command pending, duplicate, expired và conflict. Replay theo batch/concurrency giới hạn để tránh tạo recovery storm.

## 11. Chuyển từ fallback về primary

Recovery path cũng có thể phá invariant nếu chuyển đổi không kiểm soát. Dependency có thể báo healthy nhưng dữ liệu chưa đồng bộ, replica chưa theo kịp hoặc circuit breaker vừa half-open.

Một quy trình phục hồi an toàn:

1. Xác minh dependency đáp ứng readiness và role đúng.
2. Kiểm tra schema/version/policy compatibility.
3. Đo lag/freshness và xác minh watermark.
4. Đối soát các operation pending/unknown.
5. Giảm hoặc dừng nhận công việc mới vào fallback nếu cần.
6. Chuyển một phần traffic/probe sang primary.
7. So sánh output primary/fallback trên dữ liệu an toàn nếu phù hợp.
8. Mở rộng traffic theo batch và theo dõi guardrail.
9. Drain queue/buffer có giới hạn và giữ idempotency.
10. Tắt degraded mode khi SLI và invariant ổn định đủ thời gian.

### 11.1. Không để stale fallback ghi đè dữ liệu mới

Nếu fallback cho phép ghi tạm, dữ liệu tạm cần version, operation ID và merge/reconciliation policy. Khi primary phục hồi, không ghi toàn bộ snapshot cũ lên primary. Dùng conditional update, event sequence hoặc conflict resolution rõ ràng.

### 11.2. Split-brain và dual write

Nếu primary và fallback đều nhận write trong outage, có thể tạo hai nguồn ghi. Cần single-writer ownership, fencing token hoặc conflict resolution có quy tắc. Không chỉ dựa trên DNS hoặc health check để bảo đảm chỉ có một writer.

### 11.3. Circuit breaker recovery

Half-open probe cần ít và có kiểm soát. Nếu probe thành công một lần rồi mở toàn bộ traffic, dependency có thể chưa đủ capacity. Tăng traffic dần, theo dõi latency/error và tự đóng lại breaker nếu lỗi tái diễn.

## 12. Thiết kế fault injection để xác minh fallback

Fault injection cần kiểm tra cả trigger lẫn kết quả nghiệp vụ. Mục tiêu là tạo failure mode có kiểm soát trong môi trường an toàn, sau đó chứng minh fallback giữ đúng contract.

### 12.1. Fault profile

| Profile | Cách tạo lỗi | Câu hỏi kiểm thử |
|---|---|---|
| Dependency timeout | Trễ response vượt deadline | Fallback có kích hoạt đúng và trong thời gian không? |
| Connection refused/reset | Từ chối hoặc reset kết nối | Error classification có đúng không? |
| HTTP 5xx | Dependency trả lỗi server | Có fallback cho lỗi được phép không? |
| HTTP 401/403 | Dependency từ chối xác thực/quyền | Hệ thống có giữ denial thay vì fallback sai không? |
| Stale replica | Tạo replication lag có kiểm soát | Read/write có giữ consistency requirement không? |
| Cache stale | Ngừng refresh hoặc dùng version cũ | Freshness budget có được áp dụng không? |
| Cache miss storm | Làm cache miss đồng loạt | Fallback/source có bị quá tải không? |
| Dependency overload | Giới hạn capacity hoặc tăng latency | Circuit breaker/backpressure có ngăn khuếch đại không? |
| Partial response | Thiếu field hoặc schema/version cũ | Validation có reject dữ liệu không hợp lệ không? |
| Unknown outcome | Drop response sau khi đích đã commit | Retry có idempotent và reconciliation được không? |
| Recovery/flapping | Dependency lên xuống liên tục | Mode transition có ổn định và có hysteresis không? |

### 12.2. Baseline trước khi fault

Ghi lại:

- Dependency name/version, endpoint/region/role và health baseline.
- Fallback source, cache age/version, policy version và TTL.
- Business invariants và expected result cho mỗi test case.
- Principal/tenant/authorization context.
- Request mix, SLI/SLO, latency, error rate và capacity.
- Circuit breaker, retry, timeout, bulkhead và concurrency config.
- Side effect marker, operation ID và idempotency key.
- Queue depth, buffer capacity và pending operation baseline.

Không bắt đầu fault nếu có pending operation chưa được reconcile hoặc fallback cache không rõ provenance. Một baseline sai sẽ làm test không xác định được kết quả do fault mới hay trạng thái tồn dư.

### 12.3. Tiêm lỗi theo từng dependency

1. Chọn một dependency và capability bị ảnh hưởng.
2. Ghi run ID, fault ID, thời điểm và scope.
3. Tạo lỗi đúng loại: timeout, 5xx, stale data hoặc unknown outcome.
4. Gửi workload đại diện với các tenant/principal khác nhau.
5. Quan sát primary path, fallback trigger và provenance.
6. Đối chiếu output với business invariant.
7. Kiểm tra side effect, duplicate, authorization và version.
8. Khôi phục dependency và xác minh transition về primary.
9. Đối soát queue/cache/pending operation và cleanup.

Không kết hợp nhiều dependency fault ngay từ đầu. Xác định hành vi của từng fallback trước, rồi mới thử lỗi kết hợp để tìm tương tác và cascading failure.

### 12.4. Test matrix theo loại dữ liệu

Với mỗi capability, thử:

- Data fresh và dependency unavailable.
- Data vừa hết freshness budget.
- Data vượt freshness budget.
- Version cache/replica thấp hơn version đã commit.
- Permission vừa bị thu hồi.
- Tenant/principal khác nhau.
- Payload schema cũ hoặc field bắt buộc thiếu.
- Side effect thành công nhưng response bị drop.
- Queue fallback đầy hoặc quá hạn.
- Primary phục hồi trong khi fallback đang nhận request.

## 13. Oracle: chứng minh fallback vẫn giữ quy tắc nghiệp vụ

Oracle là nguồn xác định kết quả đúng/sai độc lập với implementation fallback. Không chỉ kiểm tra HTTP status hoặc response schema.

Các lớp oracle:

1. **Response contract:** status, fields, provenance, stale indicator và pending/completed semantics.
2. **Authorization oracle:** principal/tenant/resource permission vẫn đúng.
3. **Data oracle:** version, freshness, invariant và source of truth.
4. **Side-effect oracle:** operation/ledger/reservation/payment được ghi đúng số lần.
5. **State-machine oracle:** transition hợp lệ, không skip/rollback version.
6. **Recovery oracle:** pending work được reconcile và primary/fallback hội tụ.
7. **Operational oracle:** SLI/SLO, error budget, RTO/RPO và capacity.

### 13.1. Expected-result matrix

| Dependency state | Fallback source | Expected behavior | Business assertion |
|---|---|---|---|
| Primary healthy | Primary | Normal path | Invariant đạt |
| Timeout, cache fresh | Cache | Read-only/degraded theo policy | Không tạo write từ cache nếu không được phép |
| Timeout, cache stale | Không dùng cache | Pending/fail closed | Không dùng dữ liệu quá hạn |
| Authorization unavailable | Policy snapshot hợp lệ hoặc deny | Theo security policy | Không cấp quyền ngoài scope/TTL |
| Inventory unavailable | Estimate hoặc pending | Không xác nhận reservation giả | Available không âm; reservation atomic |
| Payment unknown | Status lookup/idempotent retry | Pending cho đến khi xác định | Không capture trùng |
| Replica lag | Primary hoặc reject stale read | Theo consistency requirement | Read-your-writes/version giữ đúng |
| Primary recovered | Primary sau validation | Gradual recovery | Không ghi lùi version, reconcile xong |

### 13.2. Kiểm tra response và trạng thái cuối

Response có thể hợp lệ về schema nhưng sai nghiệp vụ. Với một lệnh đặt hàng, kiểm tra cả response và order/inventory/payment state sau đó. Với authorization, kiểm tra dữ liệu thực sự được truy cập chứ không chỉ response `allowed=false/true`. Với queue fallback, kiểm tra operation cuối cùng được thực hiện một lần và status chuyển đúng từ pending sang completed/failed.

### 13.3. Property-based và invariant testing

Có thể sinh nhiều combination của dependency state, cache age, tenant, version và retry schedule rồi kiểm tra invariants sau mỗi run. Ví dụ:

```text
for each generated scenario:
    result = execute_request_with_dependency_profile(scenario)

    assert no_unauthorized_access()
    assert no_negative_inventory()
    assert no_duplicate_operation_effect()
    assert no_state_version_regression()
    assert stale_data_never_confirms_write()
    assert every_accepted_command_has_durable_status()
```

Pseudocode cần được hiện thực với oracle đọc từ nguồn dữ liệu có thẩm quyền. Không dùng chính fallback response làm oracle duy nhất cho fallback.

## 14. SLI/SLO cho fallback và degraded mode

Fallback có thể làm tăng endpoint availability nhưng làm giảm correctness hoặc freshness. Cần đo riêng các chiều này.

| SLI | Cách đo | Ý nghĩa |
|---|---|---|
| Fallback activation rate | Requests dùng fallback / eligible requests | Fallback đang được dùng bao nhiêu? |
| Fallback success rate | Requests fallback hoàn tất theo contract / fallback requests | Fallback có thực sự phục vụ được không? |
| Invariant violation rate | Operations vi phạm business invariant / operations | Fallback có làm sai nghiệp vụ không? |
| Stale response rate | Responses vượt freshness threshold / fallback responses | Dữ liệu cũ có vượt policy không? |
| Authorization denial correctness | Denials/allow decisions khớp policy | Fallback có giữ quyền không? |
| Duplicate side-effect rate | Duplicate logical effects / operations | Retry/fallback có gây lặp không? |
| Pending age | Tuổi operation pending lâu nhất/percentile | Công việc chờ có bị kẹt không? |
| Recovery time | Từ first impact đến stable primary/fallback service | Phục hồi mất bao lâu? |
| Reconciliation backlog | Operations cần đối soát chưa hoàn tất | Nợ phục hồi còn bao nhiêu? |
| Capacity headroom | CPU/connection/queue/fallback source usage | Fallback có tự quá tải không? |

### 14.1. Không gộp correctness vào availability

Có thể báo hai SLI riêng:

\[
Availability = \frac{Eligible\ requests\ served\ within\ deadline}{Eligible\ requests}
\]

\[
Correctness = \frac{Eligible\ operations\ satisfying\ business\ invariants}{Eligible\ operations}
\]

Một request fallback trả nhanh nhưng sai dữ liệu có thể được tính là response served theo transport metric, nhưng không được tính là successful business operation.

### 14.2. Error budget và fallback budget

SLO có thể giới hạn tỷ lệ request lỗi, nhưng fallback cũng có thể có budget riêng: stale response rate, degraded duration, pending operation age hoặc số operation cần manual review. Nếu fallback được kích hoạt quá thường xuyên, dependency chính có thể đang không đáp ứng SLO ngay cả khi endpoint vẫn trả response.

### 14.3. RTO/RPO và reconciliation

RTO cần đo đến lúc capability nghiệp vụ phục hồi ổn định, không phải lúc fallback đầu tiên trả response. RPO phải xét các command/event được chấp nhận, side effect đã commit và dữ liệu tạm có thể mất. Nếu fallback queue nhận command, durability của queue và thời điểm ACK với người dùng quyết định điểm khôi phục.

## 15. Ví dụ thực hành: inventory service lỗi

Một storefront gọi inventory service để hiển thị tồn kho và tạo reservation. Cache cập nhật mỗi 30 giây. Khi inventory service timeout, fallback có thể đọc cache.

### 15.1. Contract

- Cache được phép hiển thị ước lượng tồn kho tối đa 2 phút.
- Cache không được dùng để xác nhận reservation.
- Reservation phải được tạo atomic tại inventory authority hoặc durable reservation service.
- Nếu không thể xác nhận reservation, order chuyển `PENDING_INVENTORY`.
- Không xác nhận `ORDER_CONFIRMED` khi chưa có reservation ID.

### 15.2. Fault scenarios

1. Inventory timeout khi cache mới 10 giây.
2. Inventory timeout khi cache 90 giây.
3. Cache vượt freshness budget 2 phút.
4. Hai khách hàng đồng thời đặt sản phẩm cuối cùng.
5. Cache báo 1 item nhưng primary đã giảm về 0 trước outage.
6. Inventory phục hồi trong lúc order đang pending.

### 15.3. Assertions

- Cache fresh có thể hiển thị số lượng ước tính và provenance.
- Không tạo reservation dựa trên cache stale.
- Không có inventory âm hoặc reservation trùng.
- Order pending có operation ID và trạng thái tra cứu được.
- Sau phục hồi, pending order được xử lý theo thứ tự/policy và chỉ confirm khi có reservation.
- SLI phân biệt read availability với reservation success.

## 16. Ví dụ thực hành: authorization service lỗi

Một API cần kiểm tra entitlement trước khi cho phép người dùng đọc hoặc cập nhật resource. Authorization service tạm thời không phản hồi.

### 16.1. Policy

Nếu có signed policy snapshot, policy version, tenant scope và TTL còn hiệu lực, hệ thống có thể dùng snapshot cho một tập hành động đã được phê duyệt. Nếu snapshot hết hạn, chữ ký sai, principal/tenant không khớp hoặc action nhạy cảm không nằm trong policy, request phải fail closed.

### 16.2. Test scenarios

- User có quyền trong snapshot và policy còn hạn.
- User vừa bị revoke nhưng cache chưa invalidate.
- Snapshot thuộc tenant khác.
- Policy version không tương thích với application version.
- Authorization service trả 403 thực sự.
- Authorization service timeout.
- Dependency phục hồi trong lúc snapshot đang được dùng.

### 16.3. Assertions

- 403 thực sự không bị chuyển thành allow bằng fallback.
- Snapshot chỉ được dùng trong scope/TTL cho phép.
- Quyền bị revoke không vượt quá maximum revocation propagation budget.
- Mọi quyết định fallback có audit/provenance.
- Không có cross-tenant data exposure.
- Khi snapshot không hợp lệ, API từ chối có kiểm soát và không giữ request vô hạn.

## 17. Ví dụ thực hành: payment provider timeout sau khi đã xử lý

Payment provider nhận capture request và thực hiện thành công, nhưng response về service bị mất. Nếu service fallback bằng cách báo thất bại rồi cho phép client tạo operation mới, có thể capture hai lần.

Quy trình an toàn:

1. Tạo operation ID/idempotency key ổn định cho payment attempt.
2. Gửi capture request với key.
3. Nếu timeout, đánh dấu kết quả `UNKNOWN`, không kết luận failed.
4. Query provider theo key/reference hoặc retry cùng key theo contract.
5. Chỉ chuyển `CAPTURED` khi có evidence từ provider.
6. Chỉ chuyển `FAILED` khi provider xác nhận thất bại cuối cùng.
7. Reconcile operation pending quá hạn và cảnh báo.

Assertions:

- Không có hai capture cho cùng operation.
- Amount/currency/customer reference khớp manifest.
- Timeout không bị diễn giải thành rollback.
- Client có thể tra cứu pending state.
- Fallback không phát event `PaymentSucceeded` trước khi xác minh.

## 18. Kết hợp fallback với failover và dependency recovery

Fallback và failover có thể cùng xảy ra. Ví dụ service đọc từ cache trong khi database failover; khi primary mới lên, dữ liệu có thể chưa đồng bộ. Cần kiểm tra:

- Primary/replica role và fencing.
- Replication lag/watermark.
- Cache invalidation và version.
- Pending write và operation reconciliation.
- Read-your-writes và monotonic read.
- Circuit breaker half-open và traffic ramp-up.
- Retry/backoff không tạo recovery storm.

Không chuyển traffic/write chỉ vì endpoint primary trả health 200. Cần xác minh role, consistency và capacity trước khi tăng traffic.

## 19. Ma trận kiểm thử tổng hợp

| Kịch bản | Fallback kỳ vọng | Invariant/oracle |
|---|---|---|
| Primary timeout, cache fresh | Read-only cached result | Tenant, version, freshness đúng |
| Primary timeout, cache stale | Pending/deny | Không dùng dữ liệu vượt budget cho quyết định |
| Authorization timeout | Signed snapshot hợp lệ hoặc deny | Không cấp quyền ngoài scope/TTL |
| Authorization 403 | Giữ denial | Không fail-open trên lỗi nghiệp vụ |
| Inventory timeout | Estimate display/pending reservation | Không oversell, reservation atomic |
| Pricing timeout | Quote có version/expiry hoặc pending | Currency, tax, effective time đúng |
| Payment unknown | Pending + idempotent query/retry | Không duplicate capture |
| Replica lag | Route/deny theo consistency policy | Không đọc version cũ khi yêu cầu read-your-writes |
| Queue fallback | Durable accepted/pending | Không báo completed trước side effect |
| Queue full | Backpressure/reject | Không ACK command chưa lưu bền vững |
| Cache stampede | Single-flight/rate limit | Dependency source không bị overload |
| Primary recovery | Gradual traffic return | Không ghi lùi version, reconcile xong |
| Dependency flapping | Hysteresis/circuit breaker | Không dao động mode vô hạn |
| Fallback duration exceeded | Fail closed/escalate | Không dùng stale data vô thời hạn |

## 20. Những sai lầm thường gặp

- **Fallback mọi exception:** che lỗi cấu hình, authorization và data corruption.
- **Dùng default tích cực:** mặc định authorized, unlimited hoặc in-stock có thể vi phạm invariant.
- **Không có freshness budget:** dữ liệu stale được dùng vô thời hạn.
- **Cache key thiếu tenant/permission:** rò dữ liệu giữa người dùng.
- **Dùng replica healthy nhưng lag:** trả dữ liệu cũ hoặc ghi sai role.
- **Báo completed khi chỉ enqueue:** người dùng hiểu sai trạng thái nghiệp vụ.
- **Retry unknown payment như operation mới:** duplicate side effect.
- **Fallback không có capacity limit:** cache/replica/queue bị quá tải.
- **Không giới hạn degraded duration:** hệ thống ở chế độ giảm chất lượng quá lâu.
- **Chuyển về primary quá sớm:** primary chưa đủ capacity hoặc dữ liệu chưa đồng bộ.
- **Cho primary và fallback cùng ghi:** tạo split-brain hoặc conflict.
- **Không quan sát provenance:** operator không biết kết quả đến từ nguồn nào.
- **Chỉ đo HTTP success:** bỏ qua business correctness và user journey.
- **Không reconcile pending work:** command bị kẹt hoặc xử lý trùng sau recovery.
- **Không test revoke/expiry:** fallback giữ quyền hoặc policy đã hết hiệu lực.

## 21. Quy trình kiểm thử fallback

1. **Xác định capability và dependency:** service nào phụ thuộc, loại thao tác read/write và failure boundary.
2. **Liệt kê business invariants:** authorization, consistency, uniqueness, ordering, freshness và state transition.
3. **Viết fallback contract:** trigger, exclusions, source, freshness, scope, duration, exit condition.
4. **Chọn oracle độc lập:** source of truth, operation manifest, audit, version và side-effect state.
5. **Đo baseline:** SLI/SLO, dependency latency, cache/replica version, capacity và pending work.
6. **Chọn fault profile:** timeout, 5xx, stale data, overload, unknown outcome hoặc flapping.
7. **Tiêm fault có kiểm soát:** scope/run ID, timeout, kill switch và cleanup.
8. **Kiểm tra fallback trigger:** đúng lỗi mới kích hoạt; lỗi không được phép phải giữ nguyên.
9. **Kiểm tra business result:** invariants, authorization, freshness, version, idempotency và side effect.
10. **Đo degraded mode:** activation rate, success/correctness, stale rate, pending age và capacity.
11. **Khôi phục primary:** verify readiness/role/lag, reconcile pending, ramp traffic và kiểm tra stable window.
12. **Cleanup và báo cáo:** dọn fault, buffer/fixture, đối soát dữ liệu và lưu evidence.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Định nghĩa capability và invariant] --> B[Fallback contract và oracle]
    B --> C[Baseline dependency/data/SLI]
    C --> D[Tiêm dependency fault]
    D --> E{Lỗi có được phép fallback?}
    E -->|Không| F[Giữ denial/error hoặc pending]
    E -->|Có| G[Chọn fallback có freshness/scope]
    G --> H[Kiểm tra business invariant và side effect]
    F --> I[Đối soát và đo kết quả]
    H --> I
    I --> J[Dependency phục hồi]
    J --> K[Validate primary và reconcile pending]
    K --> L[Gradual traffic return và stable window]
    L --> M[Cleanup và báo cáo]
```

## 22. Bằng chứng và báo cáo

Một báo cáo có thể review lại cần lưu:

- Service/build, dependency/version/region/role và fallback implementation.
- Fallback contract: trigger, exclusions, source, freshness, scope và maximum duration.
- Business invariant và expected-result matrix.
- Principal/tenant/action context đã dùng trong test.
- Cache/replica/policy version, source timestamp, watermark và age.
- Fault ID, run ID, fault profile, start/end timestamp và blast radius.
- Primary/fallback decision, provenance và circuit breaker state.
- Response status, capability mode, pending/completed semantics.
- Side-effect manifest, operation ID, idempotency key và reconciliation result.
- Invariant violation, stale response, duplicate, missing, mismatch và unresolved.
- SLI/SLO, latency, fallback activation, capacity, queue age và RTO/RPO.
- Recovery timeline, traffic ramp, stable window và cleanup result.
- Log, metric, trace, query version và giới hạn timestamp/telemetry.

Phân biệt rõ kết quả `observed`, `derived` và `estimated`. Một response được trả từ cache là observed; tuổi dữ liệu tính từ timestamp là derived; thời điểm một API ngoài thực hiện side effect có thể estimated nếu không có record độc lập. Không dùng log của fallback làm bằng chứng duy nhất cho chính tính đúng đắn của fallback.

## 23. Tiêu chí hoàn tất

Một fallback test đạt khi:

- Fallback chỉ kích hoạt với error class đã định; lỗi authorization/validation/data corruption không bị che.
- Business invariants vẫn đúng cho mọi operation đã hoàn tất.
- Cache/replica có provenance, version và freshness trong budget.
- Tenant/principal scope và permission được giữ nguyên.
- Không có side effect duplicate hoặc unknown outcome bị kết luận sai.
- Queue/buffer chỉ xác nhận accepted khi dữ liệu đã durable; không báo completed sớm.
- Degraded mode có capacity, duration và exit condition.
- Circuit breaker/retry/bulkhead không tạo amplification hoặc overload.
- Khi primary phục hồi, role/consistency/capacity được xác minh trước khi tăng traffic.
- Pending work được reconcile; không mất, lặp hoặc ghi lùi state.
- SLI availability được xem cùng correctness, freshness và RTO/RPO.
- Evidence đủ để tái hiện fault và chứng minh invariant.
- Fault, fixture và degraded mode thử nghiệm được cleanup; môi trường trở về baseline.

Không kết luận fallback an toàn chỉ vì response thành công. Hãy chứng minh nguồn dữ liệu phù hợp, đúng tenant và version, còn trong freshness budget, quyết định được phân quyền đúng, side effect không bị lặp và state cuối vẫn thỏa business invariant. Nếu không thể xác minh một điều kiện bắt buộc, fallback phải chuyển sang pending hoặc fail closed theo policy. Khi dependency phục hồi, chỉ trở lại primary sau khi kiểm tra consistency, reconcile công việc đang chờ và tăng traffic có kiểm soát.

Xác minh fallback vẫn giữ quy tắc nghiệp vụ giúp hệ thống duy trì một phần capability trong outage mà không đánh đổi tính đúng đắn. Kết hợp fallback contract, invariant oracle, fault injection, provenance, freshness budget, idempotency và recovery reconciliation sẽ cho thấy degraded mode có thực sự an toàn và đáng tin cậy hay chỉ đang trả response nhanh hơn trong khi tạo ra lỗi nghiệp vụ khó phát hiện.
