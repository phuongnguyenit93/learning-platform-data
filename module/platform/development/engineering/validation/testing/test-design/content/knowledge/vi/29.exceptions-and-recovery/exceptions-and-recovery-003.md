# Timeout, retry, fallback và kết quả khi hết số lần thử

Trong **VALIDATION_TESTING_TEST_DESIGN**, các thao tác phụ thuộc mạng, database, message broker hoặc dịch vụ bên ngoài có thể không hoàn tất trong thời gian dự kiến. Một request có thể bị chậm, mất phản hồi, nhận lỗi tạm thời hoặc thất bại lặp lại. Hệ thống cần có chính sách timeout, retry và fallback rõ ràng để xử lý các tình huống này mà vẫn bảo vệ dữ liệu và hợp đồng nghiệp vụ.

Timeout xác định khoảng thời gian một thao tác được phép chờ. Retry quyết định có thử lại sau một lỗi hay không, thử bao nhiêu lần và chờ bao lâu giữa các lần. Fallback xác định hành vi thay thế khi thao tác chính không khả dụng hoặc đã thất bại. Khi hết số lần thử, hệ thống phải tạo ra một kết quả cuối có thể hiểu và kiểm tra được, chẳng hạn trả lỗi, chuyển trạng thái chờ xử lý, đưa message vào dead-letter queue hoặc kích hoạt quy trình bù trừ.

Các cơ chế này có thể làm lỗi nặng hơn nếu thiết kế sai. Retry một thao tác không idempotent có thể tạo giao dịch trùng; timeout ở client không có nghĩa server đã dừng xử lý; fallback có thể trả dữ liệu cũ hoặc làm mất tính năng quan trọng. Vì vậy, test cần kiểm tra cả kết quả trả về, trạng thái dữ liệu, side effect và timeline thực thi.

Sau bài học, người học có thể:

- Phân biệt timeout, deadline, retry, fallback và terminal outcome.
- Xác định loại lỗi nào có thể retry và lỗi nào cần dừng ngay.
- Thiết kế retry limit, backoff, jitter và retry budget.
- Kiểm tra idempotency khi client hoặc worker gửi lại request.
- Phân biệt timeout của client, gateway, ứng dụng, database và queue.
- Xác minh fallback trả kết quả phù hợp với hợp đồng và mức độ dữ liệu cho phép.
- Xác định hành vi khi hết số lần thử: lỗi cuối, pending, dead letter hoặc compensation.
- Thiết kế test xác định cho timeout và retry bằng clock, scheduler và dependency giả lập.
- Kiểm tra không tạo side effect trùng, mất dữ liệu hoặc trạng thái mơ hồ.
- Thu thập bằng chứng và truy vết từ chính sách phục hồi tới test case.

## 1. Timeout, retry và fallback giải quyết vấn đề gì?

Một hệ thống phân tán không thể giả định mọi lời gọi đều hoàn tất thành công. Dịch vụ có thể chậm, mạng có thể gián đoạn, worker có thể dừng hoặc phản hồi có thể bị mất sau khi tác động đã xảy ra.

### Timeout

Timeout là giới hạn thời gian chờ cho một thao tác hoặc một phần của workflow. Khi vượt giới hạn, caller ngừng chờ và xử lý tình huống theo chính sách.

Timeout không tự chứng minh thao tác phía server đã bị hủy. Request có thể đã được xử lý và commit, nhưng response đến muộn hoặc bị mất.

### Retry

Retry là thực hiện lại thao tác sau một lỗi được xem là có khả năng tạm thời. Retry chỉ hữu ích khi lần thử tiếp theo có cơ hội thành công và việc gửi lại không gây tác động sai.

### Fallback

Fallback là hành vi thay thế khi thao tác chính không thể hoàn tất:

- Dùng dữ liệu cache gần nhất.
- Trả kết quả mặc định đã được nghiệp vụ cho phép.
- Chuyển sang nhà cung cấp dự phòng.
- Giảm chức năng nhưng vẫn giữ luồng chính.
- Ghi nhận yêu cầu để xử lý bất đồng bộ.
- Trả lỗi có thể xử lý cho người dùng.

Fallback không phải lúc nào cũng có nghĩa trả thành công. Với hành động tài chính hoặc thay đổi dữ liệu quan trọng, từ chối an toàn có thể là fallback đúng.

### Kết quả khi hết số lần thử

Khi retry limit đạt tới, hệ thống cần dừng thử lại và chuyển sang kết quả đã quy định:

- Trả lỗi cuối cùng cho caller.
- Lưu trạng thái PENDING_RETRY hoặc MANUAL_REVIEW.
- Đưa message vào dead-letter queue.
- Kích hoạt compensation nếu workflow đã thực hiện một phần.
- Ghi nhận failure và phát cảnh báo.

Không được để request ở trạng thái không xác định hoặc tiếp tục retry vô hạn ngoài ngân sách.

## 2. Phân biệt timeout, deadline và thời gian xử lý

Một request có thể đi qua nhiều tầng. Mỗi tầng có timeout riêng và cần phối hợp để tránh một bước tiếp tục chạy sau khi caller đã từ bỏ.

### Các loại timeout

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Connect timeout | Thời gian tối đa để thiết lập kết nối | Mở kết nối tới payment gateway |
| Read/response timeout | Thời gian chờ dữ liệu phản hồi | Chờ response từ API |
| Request timeout | Giới hạn tổng thời gian cho một request | API tạo đơn phải hoàn tất trong 5 giây |
| Database query timeout | Giới hạn thời gian một truy vấn | Truy vấn báo cáo |
| Queue visibility/processing timeout | Thời gian message được giữ hoặc xử lý trước khi có thể giao lại | Consumer không acknowledge |
| Job timeout | Giới hạn thời gian cho một tác vụ nền | Tạo báo cáo |
| Overall deadline | Mốc cuối cùng cho toàn workflow | Hoàn tất checkout trong một khoảng thời gian |

### Timeout không đồng nghĩa deadline

Timeout thường áp dụng cho một thao tác cụ thể. Deadline là mốc thời gian cuối cùng mà toàn bộ workflow phải hoàn tất. Nếu mỗi dependency có timeout riêng, tổng thời gian có thể vượt deadline nếu không truyền ngân sách thời gian còn lại.

Ví dụ:

~~~text
overall deadline = 5 seconds

inventory call budget = 2 seconds
payment call budget = 2 seconds
notification call budget = remaining time only
~~~

Sau khi inventory tiêu thụ 1,8 giây, payment không nên nhận lại toàn bộ 2 giây nếu deadline tổng chỉ còn 3,2 giây.

### Kiểm tra deadline được truyền xuyên tầng

Test nên xác minh:

- Caller truyền deadline hoặc remaining budget.
- Dependency không tiếp tục nhận thời gian vượt ngân sách.
- Retry không đặt lại deadline tổng.
- Khi deadline đã hết, không bắt đầu thao tác mới.
- Kết quả timeout được ánh xạ theo hợp đồng.

### Dùng monotonic clock cho duration

Đo thời gian chờ bằng monotonic clock để tránh thay đổi đồng hồ hệ thống làm duration âm hoặc sai. Wall-clock time phù hợp để ghi thời điểm nghiệp vụ; monotonic time phù hợp để tính thời gian trôi qua.

## 3. Phân loại lỗi có thể retry

Không phải mọi lỗi đều nên retry. Quy tắc cần dựa trên loại lỗi, khả năng tạm thời, tính idempotent và hợp đồng của dependency.

### Lỗi thường có thể retry

Ví dụ:

- Kết nối tạm thời bị reset.
- DNS hoặc network lỗi thoáng qua.
- Service trả mã quá tải hoặc unavailable theo hợp đồng.
- Rate limit trả retry-after.
- Deadlock hoặc serialization conflict có thể thử lại toàn transaction.
- Timeout khi chưa biết kết quả và thao tác có cơ chế idempotency an toàn.

### Lỗi thường không nên retry tự động

Ví dụ:

- Request sai schema hoặc thiếu trường bắt buộc.
- Không có quyền truy cập.
- Giá trị nằm ngoài miền nghiệp vụ.
- Tài nguyên không tồn tại và không có quy tắc eventual creation.
- Business rule từ chối rõ ràng.
- Credential sai hoặc hết hạn nếu không có cơ chế refresh.

Retry các lỗi này thường chỉ lặp lại cùng kết quả và tăng tải.

### Lỗi không rõ kết quả

Một trường hợp khó là caller timeout sau khi server đã commit nhưng response bị mất. Caller không biết thao tác đã xảy ra hay chưa.

Với thao tác có side effect, cần:

- Idempotency key hoặc request ID ổn định.
- Tra cứu kết quả theo key.
- Giao thức retry có thể trả lại kết quả đã ghi nhận.
- Bất biến ngăn tạo tác động trùng.

Không retry một lệnh thanh toán, hoàn tiền hoặc tạo đơn với key mới chỉ vì caller không nhận được response.

### Bảng quyết định retry

| Kết quả | Có retry? | Điều kiện |
|---|---|---|
| Network reset trước khi gửi request | Có thể | Còn deadline và retry budget |
| Timeout sau khi gửi request | Có điều kiện | Có idempotency hoặc cách xác định kết quả |
| HTTP 429 | Theo hợp đồng | Tôn trọng Retry-After và budget |
| HTTP 503 | Thường có thể | Lỗi tạm thời, có giới hạn |
| HTTP 400 do dữ liệu sai | Không | Sửa input trước khi gửi lại |
| HTTP 401 do token hết hạn | Có điều kiện | Refresh token thành công, request an toàn |
| HTTP 403 | Thường không | Không retry khi quyền không đổi |
| Business rule declined | Không | Cần thay đổi điều kiện nghiệp vụ |
| Conflict/version mismatch | Có điều kiện | Đọc lại trạng thái và tính lại thao tác |

Mã status không đủ để quyết định. Cần dùng error code và semantics trong API contract; một mã 500 có thể đại diện lỗi vĩnh viễn hoặc tạm thời tùy dịch vụ.

## 4. Retry limit và cách đếm số lần thử

Retry policy phải định nghĩa rõ số lần thử. Một số hệ thống dùng maxAttempts bao gồm lần đầu; hệ thống khác dùng maxRetries chỉ tính số lần gửi lại.

### Phân biệt attempts và retries

Ví dụ:

- maxAttempts = 3: tổng cộng tối đa ba lần gọi, gồm lần đầu.
- maxRetries = 3: một lần gọi ban đầu cộng tối đa ba lần gọi lại, tổng cộng bốn lần.

Không dùng hai tên này thay thế nhau trong cấu hình hoặc tài liệu.

### Bảng đếm

| Cấu hình | Lần gọi đầu | Số lần retry | Tổng số attempts |
|---|---:|---:|---:|
| maxAttempts = 1 | 1 | 0 | 1 |
| maxAttempts = 2 | 1 | 1 | 2 |
| maxAttempts = 3 | 1 | 2 | 3 |
| maxRetries = 3 | 1 | 3 | 4 |

### Các test biên của retry limit

Với maxAttempts = 3:

- Thành công ngay lần đầu: chỉ một attempt.
- Thành công ở attempt thứ hai: hai attempts.
- Thành công ở attempt thứ ba: ba attempts.
- Thất bại cả ba attempts: dừng và trả terminal outcome.
- Không được có attempt thứ tư.

### Kiểm tra off-by-one

Test phải xác minh chính xác số lần gọi, đặc biệt khi tên cấu hình có thể gây nhầm lẫn. Ghi số lần gọi thực tế và số lần retry riêng trong evidence.

### Retry budget

Ngoài giới hạn từng request, hệ thống có thể giới hạn tổng lượng retry theo service, tenant hoặc khoảng thời gian. Retry budget giúp tránh nhiều request cùng retry tạo thành retry storm.

Test có thể xác minh:

- Budget còn thì request được retry theo chính sách.
- Budget cạn thì request chuyển sang fallback hoặc terminal failure.
- Một tenant quá tải không làm tiêu hết ngân sách của tenant khác nếu policy yêu cầu tách biệt.
- Budget được reset hoặc refill đúng chu kỳ.

## 5. Backoff, exponential backoff và jitter

Gửi lại ngay lập tức có thể làm dịch vụ đang quá tải càng quá tải. Backoff tăng khoảng chờ giữa các lần thử.

### Fixed delay

Mỗi lần retry chờ cùng một khoảng:

~~~text
attempt 1 -> fail
wait 500 ms
attempt 2 -> fail
wait 500 ms
attempt 3
~~~

Fixed delay dễ hiểu nhưng nhiều client có thể đồng bộ retry cùng thời điểm.

### Exponential backoff

Khoảng chờ tăng theo cấp số nhân:

\[
delay_n = min(maxDelay,\ baseDelay \times 2^{n-1})
\]

Ví dụ baseDelay = 200 ms và maxDelay = 2.000 ms:

| Lần chờ | Delay |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 2.000 ms |

### Jitter

Jitter thêm độ ngẫu nhiên vào delay để nhiều client không cùng retry một lúc. Có thể dùng full jitter:

\[
delay_n = random(0,\ min(maxDelay,\ baseDelay \times 2^{n-1}))
\]

Test cần kiểm tra delay nằm trong miền cho phép, không đòi một giá trị chính xác nếu jitter là ngẫu nhiên.

### Retry-After

Nếu dependency trả Retry-After, client có thể phải tôn trọng giá trị đó theo contract. Test cần kiểm tra:

- Giá trị giây hoặc HTTP-date được parse đúng.
- Không retry sớm hơn giới hạn nếu contract cấm.
- Delay vẫn nằm trong overall deadline và retry budget.
- Giá trị quá lớn được xử lý theo policy, không giữ worker vô hạn.

### Kiểm tra backoff mà không làm test chậm

Dùng fake clock hoặc scheduler giả lập để quan sát thời điểm retry. Không cần chờ thật nhiều giây trong unit test. Với integration test, dùng giới hạn thời gian thực phù hợp và ghi rõ mục tiêu.

## 6. Idempotency và side effect khi retry

Idempotency bảo đảm việc gửi lại cùng một yêu cầu không tạo thêm tác động nghiệp vụ ngoài dự kiến.

### Ví dụ thanh toán

Client gửi:

~~~text
POST /payments
Idempotency-Key: PAY-ORDER-42
amount = 195000
~~~

Server có thể đã tạo payment nhưng response bị mất. Client retry với cùng key. Expected:

- Không tạo payment thứ hai.
- Trả lại kết quả đã ghi nhận hoặc trạng thái đang xử lý theo contract.
- Không capture hai lần.
- Cùng key nhưng payload khác được xử lý theo chính sách xung đột.

### Các test cần có

- Cùng key, cùng payload, request lặp tuần tự.
- Cùng key, cùng payload, request đồng thời.
- Cùng key, payload khác.
- Khác key nhưng cùng business operation.
- Retry sau timeout khi lần đầu đã commit.
- Retry sau lỗi trước khi side effect xảy ra.
- Key hết hạn hoặc bị xóa khỏi store theo TTL.

### Phạm vi key

Key có thể được scope theo user, merchant, tenant hoặc endpoint. Test phải xác minh hai chủ thể không vô tình dùng chung namespace hoặc truy cập kết quả idempotency của nhau.

### Không giả định mọi thao tác tự idempotent

Đọc dữ liệu thường không tạo side effect nghiệp vụ, nhưng vẫn có thể tốn tài nguyên. Tạo đơn, gửi email, capture, refund hoặc phát message cần thiết kế idempotency hoặc deduplication riêng.

## 7. Fallback: chọn hành vi thay thế đúng

Fallback cần được mô tả bằng hợp đồng. Một fallback thành công về kỹ thuật nhưng trả dữ liệu sai hoặc gây hiểu nhầm vẫn là lỗi.

### Các kiểu fallback

| Kiểu | Hành vi | Ví dụ |
|---|---|---|
| Cached/stale response | Trả dữ liệu gần nhất | Trang thông tin đọc |
| Default value | Trả giá trị mặc định được chấp nhận | Cấu hình hiển thị tùy chọn |
| Secondary provider | Chuyển sang dependency dự phòng | Nhà cung cấp định tuyến |
| Reduced functionality | Tắt phần không thiết yếu | Ẩn đề xuất khi dịch vụ gợi ý lỗi |
| Deferred processing | Ghi nhận để xử lý sau | Đưa yêu cầu vào queue |
| Safe rejection | Từ chối thay vì tạo kết quả không an toàn | Không xác nhận thanh toán khi không biết trạng thái |

### Điều kiện fallback

Xác định:

- Lỗi nào kích hoạt fallback.
- Có cần chờ retry trước không.
- Dữ liệu fallback tối đa cũ bao lâu.
- Có cần gắn nhãn degraded/stale không.
- Fallback có được áp dụng cho mọi user hoặc tenant không.
- Khi dependency phục hồi, hệ thống quay lại đường chính như thế nào.

### Fallback dữ liệu cũ

Nếu trả dữ liệu cache cũ:

- Xác minh timestamp/version của dữ liệu.
- Không trả dữ liệu quá giới hạn freshness.
- Phân biệt dữ liệu stale với dữ liệu mới.
- Không dùng stale data cho quyết định tài chính hoặc quyền truy cập nếu policy không cho phép.

### Fallback sang provider khác

Kiểm tra:

- Provider dự phòng nhận đúng request đã chuẩn hóa.
- Không gửi trùng side effect nếu provider đầu đã xử lý nhưng response mất.
- Kết quả được ánh xạ về cùng contract.
- Provider dự phòng không vượt phạm vi dữ liệu hoặc quyền.
- Ghi nhận provider thực sự xử lý để điều tra.

### Fallback không an toàn

Ví dụ, nếu không xác định được thanh toán đã thành công hay chưa, tự động tạo payment mới ở provider thứ hai có thể thu tiền hai lần. Expected an toàn có thể là giữ trạng thái PENDING_RECONCILIATION, tra cứu giao dịch hoặc chuyển người xử lý.

## 8. Kết quả khi hết số lần thử

Hết retry limit là một nhánh nghiệp vụ cần được đặc tả, không chỉ là exception cuối cùng.

### Terminal failure

Trả lỗi cuối cho caller:

- Error code ổn định.
- Thông điệp có thể xử lý.
- Có correlation ID để tra cứu.
- Không để request tiếp tục retry ngầm ngoài policy.
- Không làm lộ stack trace hoặc thông tin bí mật.

### Pending hoặc deferred

Một số workflow chấp nhận ghi nhận yêu cầu và xử lý sau:

- Trạng thái PENDING hoặc RETRY_SCHEDULED.
- NextAttemptAt được lưu.
- Retry count và error category được ghi.
- Client nhận mã tra cứu hoặc operation ID.
- Worker tiếp tục xử lý theo budget riêng.

### Dead-letter queue

Message không thể xử lý sau số lần delivery cho phép có thể được chuyển vào dead-letter queue:

- Giữ payload hoặc reference an toàn.
- Giữ error và delivery count.
- Giữ correlation ID và thời điểm.
- Không tiếp tục vòng lặp retry vô hạn.
- Có quy trình redrive hoặc xử lý thủ công.

### Compensation

Nếu workflow đã thực hiện một phần, hệ thống có thể cần bù trừ:

- Hủy reservation.
- Hoàn tác trạng thái tạm.
- Tạo refund hoặc compensation record.
- Đánh dấu MANUAL_REVIEW nếu không thể bù trừ tự động.

Compensation không nhất thiết khôi phục đúng trạng thái ban đầu; nó tạo hành động nghiệp vụ mới để đưa hệ thống về trạng thái nhất quán.

### Bất biến sau khi hết retry

Tùy workflow, kiểm tra:

- Không có side effect trùng.
- Trạng thái không bị báo thành công khi chưa xác nhận.
- Không mất yêu cầu cần xử lý sau.
- Retry count không vượt giới hạn.
- Message hoặc operation có trạng thái terminal rõ.
- Dữ liệu có thể được đối soát hoặc xử lý thủ công.

## 9. Circuit breaker và retry phối hợp

Circuit breaker ngăn gọi liên tục tới dependency đang lỗi. Nó thường có các trạng thái:

- CLOSED: cho phép request đi qua.
- OPEN: chặn lời gọi trong một khoảng thời gian.
- HALF_OPEN: cho phép một số probe để kiểm tra phục hồi.

### Không retry khi circuit đang OPEN

Nếu breaker OPEN, retry loop không nên tiếp tục gọi dependency bị chặn. Expected có thể là fallback hoặc lỗi nhanh theo contract.

### Test chuyển trạng thái

- Đủ số lỗi hoặc ngưỡng để mở breaker.
- Khi OPEN, request không gọi dependency.
- Sau thời gian reset, chuyển HALF_OPEN.
- Probe thành công làm breaker đóng lại.
- Probe thất bại làm breaker mở lại.

### Tránh retry storm

Retry và circuit breaker cần phối hợp:

- Retry limit thấp và có budget.
- Backoff và jitter.
- Breaker mở khi dependency không khỏe.
- Bulkhead hoặc concurrency limit nếu cần.
- Deadline được giữ xuyên suốt.

Test nên xác minh tổng số lời gọi dependency và thời gian chờ, không chỉ kết quả cuối.

## 10. Ví dụ: gọi payment gateway với timeout và retry

Giả sử policy:

- Overall deadline là 4 giây.
- Tối đa 3 attempts, gồm lần đầu.
- Chỉ retry lỗi network tạm thời và HTTP 503.
- Dùng cùng idempotency key cho mọi attempt.
- Backoff là 200 ms rồi 400 ms, có jitter trong giới hạn cấu hình.
- Nếu hết attempts mà chưa xác định kết quả, trạng thái là PENDING_RECONCILIATION.
- Không tạo payment mới bằng key khác.

### Test thành công ở attempt thứ hai

| Attempt | Kết quả | Hành vi |
|---:|---|---|
| 1 | Network reset | Được retry |
| 2 | CAPTURED | Dừng retry và xác nhận kết quả |

Expected:

- Hai attempts.
- Cùng idempotency key.
- Payment chỉ được tạo/capture một lần.
- Order chuyển trạng thái theo kết quả CAPTURED.

### Test hết số lần thử

| Attempt | Kết quả | Hành vi |
|---:|---|---|
| 1 | HTTP 503 | Retry |
| 2 | Timeout | Retry nếu còn deadline |
| 3 | HTTP 503 | Dừng |

Expected:

- Không có attempt thứ tư.
- Operation được ghi PENDING_RECONCILIATION nếu kết quả chưa rõ.
- Có correlation ID và thông tin attempt.
- Không tạo payment với key mới.
- Có cơ chế tra cứu hoặc đối soát sau đó.

### Test timeout sau khi provider đã xử lý

1. Provider ghi nhận payment thành công.
2. Response bị trì hoãn quá client timeout.
3. Client gửi lại cùng key.
4. Provider trả kết quả đã ghi nhận.

Expected:

- Chỉ một payment.
- Client nhận được kết quả đã lưu.
- Không capture lần thứ hai.
- Timeline cho thấy lần đầu timeout nhưng side effect đã xảy ra.

## 11. Ví dụ: fallback dữ liệu đọc

Giả sử API trang hồ sơ có thể dùng cache khi profile service tạm thời không khả dụng.

Chính sách:

- Cache được xem là fresh trong 5 phút.
- Dữ liệu từ 5 đến 30 phút có thể trả dưới trạng thái STALE.
- Dữ liệu cũ hơn 30 phút không được dùng.
- Nếu không có dữ liệu hợp lệ, trả lỗi tạm thời.

### Bảng test

| Tuổi dữ liệu cache | Dependency | Expected |
|---|---|---|
| 2 phút | Up | Trả dữ liệu mới theo đường chính hoặc cache policy |
| 2 phút | Down | Có thể trả cache fresh |
| 10 phút | Down | Trả cache kèm trạng thái STALE |
| 31 phút | Down | Không trả dữ liệu; lỗi tạm thời |
| Không có cache | Down | Lỗi tạm thời |
| 10 phút | Up trở lại | Refresh và trả dữ liệu mới theo policy |

Test cần điều khiển clock và xác minh timestamp/version của cache. Không chỉ kiểm tra HTTP 200.

## 12. Thiết kế test xác định cho timeout và retry

Test timeout không nên phụ thuộc vào tải máy hoặc sleep dài nếu có thể điều khiển thời gian.

### Fake clock

Dùng clock giả lập để kiểm tra deadline, expiry và backoff. Ghi rõ wall-clock hoặc monotonic clock đang được thay thế.

### Fake scheduler

Scheduler giả lập cho phép kiểm tra:

- Thời điểm retry được lên lịch.
- Số task được tạo.
- Task có bị hủy khi deadline hết không.
- Retry không chạy sau terminal state.

### Fake dependency

Dependency giả lập có thể trả chuỗi kết quả:

~~~text
responses = [
    NETWORK_RESET,
    HTTP_503,
    CAPTURED
]
~~~

Test xác minh thứ tự, số lần gọi và tham số. Với lỗi timeout sau side effect, fake cần mô phỏng “đã xử lý nhưng response bị mất”, không chỉ ném timeout trước khi làm gì.

### Điều khiển concurrency

Dùng barrier hoặc latch để:

- Cho hai request cùng bắt đầu.
- Giữ response của request đầu.
- Gửi retry trước khi request đầu hoàn tất.
- Xác minh idempotency và deduplication.

### Không dùng sleep cố định làm đồng hồ

Sleep làm test chậm và dễ flaky. Dùng fake clock/scheduler cho unit test; integration test chỉ dùng thời gian thật khi cần xác minh timeout của stack thực và có giới hạn phù hợp.

## 13. Ma trận test cho timeout, retry, fallback và exhaustion

Một bộ test cần bao phủ cả đường thành công, lỗi tạm thời, lỗi vĩnh viễn và trạng thái không rõ.

| Nhóm | Tình huống | Expected |
|---|---|---|
| Timeout | Connect timeout | Xử lý theo policy; không có side effect nếu chưa gửi |
| Timeout | Response timeout sau khi server commit | Tra cứu/retry idempotent; không tạo duplicate |
| Retry | Thành công lần đầu | Một attempt |
| Retry | Thành công lần cuối được phép | Dừng đúng limit |
| Retry | Lỗi vĩnh viễn | Không retry |
| Retry | Hết retry budget | Fallback hoặc terminal outcome |
| Backoff | Delay tăng đúng policy | Lịch retry trong giới hạn |
| Jitter | Delay ngẫu nhiên | Nằm trong khoảng cho phép |
| Fallback | Cache còn fresh | Trả cache theo contract |
| Fallback | Cache quá cũ | Không trả dữ liệu không an toàn |
| Exhaustion | Hết attempts, kết quả rõ thất bại | Trả lỗi cuối hoặc trạng thái thất bại |
| Exhaustion | Hết attempts, kết quả chưa rõ | Pending/reconciliation theo policy |
| Circuit breaker | Breaker OPEN | Không gọi dependency |
| Recovery | Dependency phục hồi | Probe và quay lại đường chính |

### Test biên số lần thử

Với maxAttempts = 3, phải có các trường hợp:

- Thành công ở attempt 1.
- Thành công ở attempt 2.
- Thành công ở attempt 3.
- Thất bại ở cả 3 attempts.
- Deadline hết trước attempt tiếp theo.
- Retry budget cạn trước maxAttempts.

### Test biên thời gian

Nếu timeout là 2 giây:

- Response ngay trước deadline.
- Response đúng deadline theo quy tắc so sánh.
- Response ngay sau deadline.
- Deadline tổng hết trong khi backoff đang chờ.
- Dependency trả Retry-After dài hơn thời gian còn lại.

Quy tắc tại đúng biên cần được xác định bằng contract, chẳng hạn response được chấp nhận nếu hoàn tất trước deadline hay trước hoặc bằng deadline.

## 14. Triage khi retry hoặc fallback cho kết quả bất ngờ

Khi test thất bại, cần giữ dữ liệu đủ để phân biệt lỗi policy với lỗi timing.

### Thông tin cần giữ

- Request và payload.
- Idempotency key.
- Overall deadline và timeout từng tầng.
- MaxAttempts/maxRetries.
- Attempt number và error từng lần.
- Backoff, jitter và Retry-After.
- Clock source và timeline.
- Dependency response.
- Circuit breaker state.
- Fallback source và data age.
- Final state, side effect và correlation ID.

### Phân loại lỗi

- Retry lỗi vĩnh viễn.
- Không retry lỗi tạm thời theo policy.
- Retry vượt giới hạn.
- Retry sau khi deadline đã hết.
- Tạo side effect trùng.
- Fallback dùng dữ liệu quá cũ.
- Hết attempts nhưng không tạo terminal state.
- Client báo timeout nhưng server vẫn tiếp tục tác động không được kiểm soát.
- Circuit breaker không chặn lời gọi.

### Tái lập

Ưu tiên fake clock, fake scheduler và fake dependency để dựng chuỗi phản hồi. Với lỗi chỉ xảy ra ở môi trường phân tán, lưu trace và timeline của lần lỗi gốc, sau đó tái tạo lịch tương tự trong integration test.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Retry mọi exception | Lặp lỗi vĩnh viễn và tăng tải | Phân loại transient/permanent/unknown |
| Không phân biệt maxAttempts và maxRetries | Off-by-one | Ghi rõ lần đầu có tính vào giới hạn không |
| Retry ngay lập tức | Retry storm | Backoff, jitter và budget |
| Mỗi retry có timeout đầy đủ mới | Vượt overall deadline | Truyền remaining deadline |
| Đổi idempotency key khi retry | Tạo side effect trùng | Giữ key ổn định cho cùng operation |
| Coi timeout là server đã hủy | Retry tạo giao dịch thứ hai | Xử lý kết quả không rõ và tra cứu theo key |
| Fallback luôn trả dữ liệu cache | Trả dữ liệu quá cũ hoặc sai quyền | Đặt freshness và scope rõ |
| Hết attempts nhưng không có terminal state | Request treo hoặc mất dấu | Ghi lỗi cuối, pending hoặc dead-letter |
| Retry cả khi breaker OPEN | Tăng tải dependency đang lỗi | Phối hợp retry với circuit breaker |
| Chỉ test response | Bỏ sót side effect và trạng thái cuối | Kiểm tra database, event và dependency calls |
| Dùng sleep dài trong unit test | Test chậm và flaky | Fake clock/scheduler |
| Không lưu từng attempt | Khó xác định lần đầu đã xử lý chưa | Lưu timeline và kết quả mỗi attempt |

## 16. Mẫu đặc tả retry/fallback và test case

### Mẫu retry policy

| Trường | Nội dung |
|---|---|
| Policy ID | Mã chính sách |
| Target operation | Thao tác được bảo vệ |
| Timeout/deadline | Timeout từng tầng và deadline tổng |
| Retryable errors | Lỗi được phép retry |
| Non-retryable errors | Lỗi phải dừng |
| Max attempts/retries | Cách đếm rõ ràng |
| Backoff | Fixed hoặc exponential |
| Jitter | Thuật toán và giới hạn |
| Retry budget | Ngân sách theo request/service/tenant |
| Idempotency | Key, scope, TTL và deduplication |
| Fallback | Điều kiện và kết quả thay thế |
| Exhaustion outcome | Lỗi cuối, pending, DLQ hoặc compensation |
| Observability | Attempt, correlation ID, metric và log |

### Mẫu test case

~~~text
Test ID:
Policy ID:
Requirement / Risk ID:
Operation:

Initial state:
Input:
Idempotency key:

Timeout:
- Connect:
- Read:
- Overall deadline:

Retry policy:
- Retryable errors:
- Non-retryable errors:
- Max attempts:
- Backoff:
- Jitter:
- Retry budget:

Dependency response sequence:
1.
2.
3.

Expected interactions:
- Attempt count:
- Arguments:
- Delay/schedule:
- Calls that must not occur:

Fallback:
- Trigger:
- Source:
- Freshness:
- Expected result:

Exhaustion outcome:
- Final status:
- Error/operation ID:
- Pending/DLQ/compensation:

State assertions:
Side-effect assertions:
Evidence:
~~~

### Ma trận truy vết ví dụ

| Requirement / Risk | Test ID | Chính sách | Bằng chứng |
|---|---|---|---|
| RULE-PAY-01: Không tạo payment trùng | TC-RETRY-PAY-01 | Retry cùng idempotency key | Payment record count, attempt log |
| RULE-RETRY-02: Không retry lỗi validation | TC-RETRY-VALIDATION-01 | Permanent error | Dependency call count = 1 |
| RULE-FALLBACK-01: Cache không quá freshness limit | TC-FALLBACK-CACHE-01 | Fresh/stale cutoff | Cache version, age và response |
| RULE-EXHAUST-01: Hết attempts chuyển đối soát | TC-EXHAUST-PAY-01 | MaxAttempts = 3 | Operation state, correlation ID |
| RULE-CB-01: Breaker OPEN chặn dependency | TC-CB-OPEN-01 | Circuit breaker | Dependency call count và breaker state |

Các ID là ví dụ minh họa. Dự án cần liên kết với policy, requirement và risk đang được quản lý.

## 17. Quy trình thiết kế test cho timeout, retry và fallback

1. **Xác định thao tác:** ghi rõ dependency, side effect và mức độ quan trọng.
2. **Đặt deadline:** xác định timeout từng tầng và ngân sách tổng.
3. **Phân loại lỗi:** transient, permanent và unknown outcome.
4. **Định nghĩa retry:** attempts/retries, backoff, jitter và retry budget.
5. **Bảo vệ side effect:** chọn idempotency key, deduplication hoặc reconciliation.
6. **Đặc tả fallback:** điều kiện kích hoạt, dữ liệu thay thế và freshness.
7. **Đặc tả exhaustion:** lỗi cuối, pending, DLQ hoặc compensation.
8. **Thiết kế test xác định:** fake clock, scheduler, dependency và barrier.
9. **Kiểm tra kết quả:** response, state, số lần gọi và side effect.
10. **Thu thập bằng chứng:** timeline, attempt log, correlation ID và dependency response.
11. **Truy vết:** liên kết Policy ID, Requirement ID, Risk ID và Test ID.

## 18. Checklist trước khi hoàn tất

- [ ] Timeout từng tầng và overall deadline được phân biệt.
- [ ] Clock phù hợp được dùng để đo duration.
- [ ] Lỗi retryable và non-retryable được xác định.
- [ ] Unknown outcome sau timeout được xử lý rõ.
- [ ] MaxAttempts hoặc maxRetries có cách đếm không mơ hồ.
- [ ] Có test thành công ở lần đầu và lần cuối được phép.
- [ ] Không có attempt vượt giới hạn.
- [ ] Backoff, jitter và Retry-After được kiểm tra.
- [ ] Retry budget được xác minh nếu hệ thống sử dụng.
- [ ] Idempotency key ổn định qua các lần retry.
- [ ] Không tạo side effect trùng khi response bị mất.
- [ ] Fallback có điều kiện kích hoạt và freshness rõ.
- [ ] Fallback không vượt phạm vi quyền hoặc trả dữ liệu không an toàn.
- [ ] Hết attempts tạo terminal outcome có thể quan sát.
- [ ] Pending, DLQ hoặc compensation được kiểm tra nếu áp dụng.
- [ ] Circuit breaker phối hợp đúng với retry.
- [ ] Test dùng fake clock/scheduler thay cho sleep khi phù hợp.
- [ ] Log, trace và attempt timeline đủ để tái lập.
- [ ] Test liên kết với policy, requirement, risk và bằng chứng.

## Kết luận

Timeout giới hạn thời gian chờ; retry chỉ nên áp dụng cho lỗi phù hợp và phải nằm trong deadline, retry limit và budget; fallback xác định hành vi thay thế; còn exhaustion phải tạo ra kết quả cuối rõ ràng. Test cần bao phủ cả lỗi tạm thời, lỗi vĩnh viễn, kết quả không rõ sau timeout, idempotency, dữ liệu fallback và hành vi khi hết attempts. Khi điều khiển clock, scheduler và dependency, nhóm có thể kiểm tra chính xác số lần thử, lịch retry, trạng thái cuối và side effect mà không phụ thuộc vào thời gian chạy ngẫu nhiên.
