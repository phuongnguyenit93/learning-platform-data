# Exponential backoff, jitter và tránh retry đồng loạt

Khi một dependency chậm hoặc tạm thời không sẵn sàng, nhiều caller có thể cùng thất bại trong một khoảng thời gian ngắn. Nếu tất cả retry ngay hoặc dùng cùng một lịch chờ cố định, chúng sẽ gửi lại gần như đồng thời và tạo thêm tải đúng lúc dependency đang yếu nhất. Hiện tượng này thường được gọi là retry storm hoặc thundering herd.

Exponential backoff tăng dần khoảng chờ giữa các lần thử. Jitter thêm độ ngẫu nhiên vào khoảng chờ để phân tán retry theo thời gian. Hai kỹ thuật giúp giảm đồng bộ giữa các caller, nhưng phải kết hợp với deadline, retry budget, idempotency và giới hạn concurrency. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, mục tiêu là kiểm soát lượng công việc thử lại để thread, socket, connection, buffer và queue không bị tiêu thụ vượt ngân sách khi dependency suy giảm.

## 1. Retry đồng loạt xảy ra như thế nào?

Giả sử 5.000 instance client cùng gọi một API. Một đợt deploy hoặc sự cố mạng khiến các request hiện tại timeout gần như cùng lúc. Nếu mỗi client chờ đúng 1 giây rồi retry, rất nhiều request sẽ quay lại server ở cùng một thời điểm.

Nếu server vẫn chưa phục hồi, đợt retry thứ hai lại thất bại và tiếp tục tạo đợt thứ ba. Tải retry được cộng lên tải request mới, khiến queue, CPU, thread và connection pool của server ngày càng quá tải.

Các nguyên nhân thường gặp:

- Một lỗi dependency hoặc network ảnh hưởng nhiều client cùng lúc.
- Timeout được cấu hình giống nhau trên toàn fleet.
- Client retry ngay hoặc dùng fixed delay.
- Nhiều instance khởi động cùng lúc và chạy health check/refresh đồng bộ.
- Retry ở nhiều tầng cùng khuếch đại số lần gọi.
- Timer hoặc scheduler đánh thức nhiều task tại cùng một tick.

## 2. Retry storm làm cạn tài nguyên runtime

Mỗi attempt bổ sung có thể tiêu thụ:

- Một request slot hoặc worker thread.
- Connection/stream, socket buffer và TLS state.
- Request/response buffer trong heap hoặc direct memory.
- Queue slot và future/callback.
- CPU cho serialization, encryption, parsing và logging.
- Database connection hoặc transaction nếu retry ở tầng dữ liệu.

Khi dependency chậm, thời gian giữ tài nguyên của mỗi attempt tăng. Nếu retry thêm nhiều lần, số operation đồng thời có thể tăng nhanh hơn khả năng phục vụ. Vì vậy, retry là tải bổ sung cần được ngân sách hóa, không phải cơ chế phục hồi miễn phí.

## 3. Fixed delay có thể giữ các client đồng bộ

Một chính sách đơn giản là đợi cùng một khoảng thời gian sau mỗi lỗi:

~~~text
retry delay = 1 second
~~~

Nếu 2.000 client cùng nhận timeout lúc 10:00:00, tất cả có xu hướng retry lúc 10:00:01. Nếu tiếp tục dùng fixed delay, các đợt retry sau vẫn có thể tạo thành những cụm tải lớn.

Fixed delay chỉ phù hợp khi số caller nhỏ, tải không đồng bộ hoặc hệ thống có cơ chế phân tán khác. Với fleet lớn, fixed delay không giải quyết được herd effect.

## 4. Exponential backoff là gì?

Exponential backoff tăng khoảng chờ sau mỗi lần retry. Một công thức phổ biến cho giới hạn delay:

~~~text
delayCap(n) = min(maxDelay, baseDelay x multiplier^(n - 1))
~~~

Trong đó:

- **baseDelay:** khoảng chờ cơ sở cho lần retry đầu tiên.
- **multiplier:** hệ số tăng, thường là 2.
- **n:** thứ tự lần retry, bắt đầu từ 1.
- **maxDelay:** giới hạn trên để thời gian chờ không tăng vô hạn.

Ví dụ baseDelay 100 ms, multiplier 2 và maxDelay 2 giây:

| Lần retry | Delay cap |
|---|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |
| 6 trở đi | 2.000 ms |

Backoff làm các attempt sau thưa dần, tạo thời gian để dependency phục hồi. Nhưng nếu mọi client dùng cùng baseDelay và multiplier, chúng vẫn có thể tiếp tục đồng bộ.

## 5. Capped exponential backoff tránh thời gian chờ tăng vô hạn

Không nên để delay tăng vô hạn. Một request có deadline hữu hạn và một dependency có thể không phục hồi trong thời gian request còn giá trị.

maxDelay giới hạn khoảng chờ tối đa. Khi đạt cap, các lần retry tiếp theo giữ delay cap trước khi jitter được áp dụng.

Cần tránh overflow khi nhân số nguyên hoặc chuyển Duration sang nanosecond. Với cấu hình lớn, phép nhân baseDelay x 2^n có thể vượt Long.MAX_VALUE trước khi Math.min() được gọi. Hãy kiểm tra trước khi nhân hoặc dùng phép tính bão hòa.

## 6. Jitter là gì?

Jitter là phần ngẫu nhiên được thêm vào lịch retry. Thay vì mọi client chờ đúng delay cap, mỗi client chọn một thời điểm khác nhau trong một khoảng cho phép.

Ví dụ delay cap là 800 ms:

- Client A chọn 73 ms.
- Client B chọn 412 ms.
- Client C chọn 691 ms.
- Client D chọn 205 ms.

Retry được trải rộng theo thời gian thay vì dồn vào một tick. Jitter hữu ích nhất khi nhiều caller có thể cùng gặp một sự kiện lỗi và cùng chạy cùng một retry policy.

Jitter không làm dependency khỏe lại. Nó giảm sự tập trung của tải retry và giúp hệ thống có cơ hội phục hồi.

## 7. Full jitter

Full jitter chọn ngẫu nhiên một delay từ 0 đến delay cap:

~~~text
actualDelay = random(0, delayCap)
~~~

Ví dụ delay cap 800 ms thì actual delay có thể nằm trong khoảng từ gần 0 đến dưới 800 ms.

Ưu điểm:

- Phân tán rộng thời điểm retry.
- Giảm xác suất nhiều client cùng thức dậy.
- Không vượt delay cap.
- Dễ triển khai và thường là lựa chọn mặc định tốt cho fleet lớn.

Nhược điểm là một số attempt có thể retry rất sớm. Vì thế, cần retry budget, rate limit và giới hạn concurrency để các delay ngắn không tạo tải quá lớn.

## 8. Equal jitter

Equal jitter giữ một nửa delay cap làm phần chờ tối thiểu, nửa còn lại được chọn ngẫu nhiên:

~~~text
actualDelay = delayCap / 2
              + random(0, delayCap / 2)
~~~

Với delay cap 800 ms, actual delay nằm trong khoảng khoảng 400–800 ms.

Equal jitter giảm khả năng retry gần như ngay lập tức. Đổi lại, nó phân tán trong một khoảng hẹp hơn full jitter và có thể tạo lượng tải trung bình cao hơn.

Dùng equal jitter khi muốn bảo đảm một khoảng chờ tối thiểu nhưng vẫn cần tránh các caller retry cùng lúc.

## 9. Decorrelated jitter

Decorrelated jitter chọn delay mới dựa trên delay trước đó:

~~~text
nextDelay = min(
    maxDelay,
    random(baseDelay, previousDelay x 3)
)
~~~

Delay không chỉ phụ thuộc số lần retry mà còn phụ thuộc lịch sử delay của caller. Cách này tạo phân phối khác full jitter và có thể tránh các cụm retry lặp lại theo một chu kỳ cố định.

Cần giới hạn phép nhân previousDelay x 3 để tránh overflow và giới hạn kết quả bằng maxDelay. Khi bắt đầu một logical request mới, reset previousDelay về baseDelay; không mang trạng thái của request cũ sang request mới.

## 10. So sánh các chiến lược jitter

| Chiến lược | Cách chọn delay | Đặc điểm |
|---|---|---|
| No jitter | Luôn bằng delay cap | Dễ đồng bộ giữa client |
| Full jitter | Ngẫu nhiên từ 0 đến cap | Phân tán rộng, trung bình thấp |
| Equal jitter | Nửa cap cộng ngẫu nhiên nửa cap | Có khoảng chờ tối thiểu |
| Decorrelated jitter | Dựa trên delay trước đó, có giới hạn | Phân phối thay đổi theo lịch sử |

Không có một chiến lược luôn tốt nhất. Full jitter là điểm khởi đầu phù hợp cho nhiều hệ thống phân tán; equal hoặc decorrelated jitter có thể phù hợp khi cần điều chỉnh phân phối delay. Hãy benchmark hoặc mô phỏng theo số client, traffic pattern và giới hạn downstream.

## 11. Ví dụ Java tính capped exponential backoff và full jitter

Ví dụ dưới đây đánh số lần retry từ 1; attempt đầu tiên của request không có backoff:

~~~java
static long exponentialCapNanos(
        int retryNumber,
        long baseDelayNanos,
        long maxDelayNanos) {

    if (retryNumber < 1
            || baseDelayNanos <= 0
            || maxDelayNanos < baseDelayNanos) {
        throw new IllegalArgumentException("Invalid backoff settings");
    }

    long cap = baseDelayNanos;

    for (int i = 1; i < retryNumber && cap < maxDelayNanos; i++) {
        if (cap > maxDelayNanos / 2) {
            return maxDelayNanos;
        }
        cap *= 2;
    }

    return Math.min(cap, maxDelayNanos);
}

static Duration fullJitterDelay(
        int retryNumber,
        Duration baseDelay,
        Duration maxDelay) {

    long cap = exponentialCapNanos(
            retryNumber,
            baseDelay.toNanos(),
            maxDelay.toNanos()
    );

    long delay = ThreadLocalRandom.current().nextLong(cap);
    return Duration.ofNanos(delay);
}
~~~

Ví dụ lược bỏ kiểm tra Duration quá lớn trước khi gọi toNanos(). ThreadLocalRandom phù hợp cho jitter vì không cần tính khó đoán về mặt mật mã. Không dùng một seed cố định giống nhau cho mọi instance, nếu không các client có thể tạo cùng chuỗi delay.

## 12. Không dùng jitter theo một seed giống nhau trên toàn fleet

Nếu mỗi instance tự khởi tạo random generator bằng cùng một seed cấu hình, chúng có thể tạo ra chuỗi delay giống nhau dù có jitter. Điều này làm mất tác dụng phân tán.

Dùng nguồn random phù hợp với runtime, ví dụ ThreadLocalRandom trong Java cho lựa chọn delay thông thường. Jitter không cần cryptographic randomness; điều cần là các client độc lập không sinh cùng lịch một cách có hệ thống.

Không dùng hash của request ID modulo delay cap như cách duy nhất để tạo jitter nếu request ID có pattern hoặc các client dùng cùng tập ID theo đợt. Random độc lập hoặc deterministic jitter được thiết kế có chủ đích sẽ dễ kiểm soát hơn.

## 13. Thêm jitter vào thời điểm khởi động và tác vụ định kỳ

Thundering herd không chỉ xảy ra khi retry. Nhiều instance có thể cùng:

- Chạy health check sau startup.
- Refresh token hoặc credential cùng lúc.
- Làm mới cache theo TTL giống nhau.
- Gửi heartbeat hoặc metrics theo chu kỳ cố định.
- Tạo connection pool cùng thời điểm sau khi dependency phục hồi.

Có thể thêm startup jitter hoặc randomized initial delay cho các tác vụ định kỳ để tránh tất cả instance cùng chạy ở một mốc thời gian.

Với tác vụ định kỳ, cần phân biệt jitter của mỗi lần chạy với drift của lịch. Nếu nghiệp vụ yêu cầu chạy gần một thời điểm chuẩn, chọn một cửa sổ ngẫu nhiên nhỏ quanh mốc đó thay vì cộng delay không giới hạn qua mỗi chu kỳ.

## 14. Retry-After từ server

Một số API trả header Retry-After, thường trong các tình huống rate limit hoặc service tạm thời quá tải. Giá trị có thể là số giây hoặc một HTTP date.

Client cần:

1. Parse giá trị theo đúng định dạng.
2. Chuyển thành khoảng chờ không âm.
3. So sánh với deadline còn lại.
4. Không retry trước thời điểm server yêu cầu nếu contract cần tuân thủ.
5. Thêm jitter sau thời điểm tối thiểu để nhiều client không cùng thức dậy.
6. Nếu thời gian server yêu cầu vượt deadline, dừng retry cho logical request hiện tại.

Không rút ngắn Retry-After chỉ để phù hợp maxDelay nội bộ rồi retry sớm hơn hướng dẫn của server. Nếu server yêu cầu chờ lâu hơn ngân sách request, trả lỗi hoặc đưa công việc vào một cơ chế xử lý nền/durable queue phù hợp.

## 15. Kết hợp local backoff với Retry-After

Giả sử local full-jitter delay là 300 ms nhưng server yêu cầu Retry-After 2 giây. Client phải tôn trọng thời điểm tối thiểu 2 giây nếu muốn tuân thủ hướng dẫn; có thể thêm một jitter window dương sau mốc đó để phân tán caller.

Nếu server yêu cầu 100 ms nhưng local backoff là 800 ms, có thể dùng local delay dài hơn. Một policy đơn giản:

~~~text
minimumWait = max(localBackoffDelay, retryAfterDelay)
actualWait = minimumWait + positiveJitter
~~~

positiveJitter phải có giới hạn và không được vượt deadline. Nếu retryAfterDelay không thể parse hoặc là giá trị bất hợp lệ, áp dụng fallback policy có giới hạn và ghi nhận metric.

Khi Retry-After dùng HTTP date, việc đổi date thành duration cần đồng hồ lịch; sau khi tính duration, dùng monotonic scheduler để chờ và kiểm tra deadline nội bộ.

## 16. Deadline giới hạn tổng backoff và attempt

Một retry policy cần kiểm tra phần thời gian còn lại trước khi chờ và trước khi bắt đầu attempt tiếp theo.

Ngân sách còn lại phải đủ cho:

- Backoff delay.
- Queue/admission của attempt tiếp theo.
- Per-attempt timeout tối thiểu có ý nghĩa.
- Cleanup reserve và trả kết quả.

Nếu tổng các phần này vượt deadline, không retry. Không cắt backoff một cách tùy tiện nếu điều đó khiến client vi phạm Retry-After; hãy kết thúc request hiện tại.

Dùng monotonic clock như System.nanoTime() để đo remaining duration trong một process. Không truyền trực tiếp giá trị nanoTime sang process khác.

## 17. Ví dụ kiểm tra ngân sách trước khi retry

~~~java
long remaining = deadline.remainingNanos();
long cleanupReserve = cleanupBudget.toNanos();
long minimumAttempt = minimumAttemptBudget.toNanos();
long delayNanos = chosenDelay.toNanos();

if (remaining <= cleanupReserve
        || delayNanos > remaining - cleanupReserve
        || minimumAttempt > remaining - cleanupReserve - delayNanos) {
    throw new TimeoutException("No budget for another attempt");
}
~~~

Ví dụ giả định các Duration đã được xác thực dương và phép chuyển đổi không overflow. Trong code thực tế, tính toán duration cần xử lý giá trị cực lớn an toàn. Kiểm tra này tránh chờ backoff rồi mới phát hiện không còn đủ thời gian cho attempt.

## 18. Retry budget theo từng request

Per-request retry budget giới hạn số attempt cho một logical request. Phải định nghĩa rõ maxAttempts bao gồm attempt đầu hay chỉ số retry.

Ví dụ nếu maxAttempts = 3 và bao gồm attempt đầu:

- Attempt 1: gọi lần đầu.
- Attempt 2: retry lần thứ nhất.
- Attempt 3: retry lần thứ hai.
- Dừng sau tối đa 3 lần gọi.

Nếu cấu hình maxRetries = 3, tổng số attempt có thể là 4. Hai cách đặt tên không tương đương; ghi rõ semantics trong cấu hình và metrics.

Per-request budget ngăn một request lặp vô hạn nhưng chưa đủ để bảo vệ dependency khi hàng nghìn request cùng retry.

## 19. Global retry budget bảo vệ dependency

Global retry budget giới hạn tổng lượng retry của một service hoặc một dependency trong một khoảng thời gian. Một cách triển khai là token bucket:

- Bucket có burst capacity hữu hạn.
- Retry tiêu thụ token.
- Token được bổ sung theo tốc độ cấu hình.
- Khi hết token, request không tạo attempt bổ sung.

Ví dụ dùng semaphore làm minh họa cho việc kiểm tra token:

~~~java
if (!retryBudget.tryAcquire()) {
    throw new RetryBudgetExceededException(
            "Retry budget exhausted");
}

return invokeNextAttempt();
~~~

Trong hệ thống thật, token bucket cần refill theo thời gian hoặc theo tỷ lệ request thành công; Semaphore đơn thuần không tự refill. Budget nên được tách theo dependency hoặc traffic class để một dependency lỗi không tiêu thụ hết ngân sách retry của mọi dependency khác.

## 20. Retry ratio và budget theo tỷ lệ

Một policy khác giới hạn tỷ lệ retry so với request gốc hoặc request thành công. Ví dụ, service chỉ cho phép một lượng retry nhất định trên mỗi số lượng request mới trong một cửa sổ đo.

Cách này giúp lượng retry giảm khi service suy giảm và request thành công ít đi. Cần định nghĩa rõ mẫu số, cửa sổ thời gian, burst allowance và cách cập nhật metric để tránh dao động.

Dù dùng token bucket hay ratio, vẫn cần max attempts cho mỗi logical request và deadline tổng. Global budget không thay thế per-request guard.

## 21. Giới hạn concurrency của retry

Backoff phân tán thời điểm bắt đầu nhưng không giới hạn số retry đang chạy đồng thời. Nếu dependency rất chậm, nhiều retry có thể cùng in-flight trong thời gian dài.

Dùng bulkhead hoặc semaphore riêng cho retry traffic:

- Giới hạn retry attempts đang chạy.
- Dành capacity cho request mới nếu nghiệp vụ cần.
- Tách retry traffic theo dependency.
- Giảm concurrency khi error rate hoặc latency tăng.
- Reject hoặc defer retry khi retry bulkhead đầy.

Không để retry chiếm hết worker pool khiến request đầu tiên không thể chạy. Có thể dùng executor/queue riêng có capacity hữu hạn cho retry scheduling, nhưng tổng tài nguyên vẫn phải nằm trong process budget.

## 22. Không giữ resource trong lúc backoff

Khi một attempt thất bại và cần retry, hãy kết thúc resource lifetime của attempt trước khi chờ:

- Đóng response body hoặc stream.
- Trả connection lease về pool.
- Rollback/close transaction nếu cần.
- Release buffer hoặc reference-counted payload theo ownership.
- Trả permit của attempt.
- Bỏ lock trước khi schedule lần tiếp theo.

Không giữ JDBC connection, HTTP response stream, socket lease hoặc direct buffer trong lúc sleep/backoff. Nếu cần payload cho attempt tiếp theo, giữ representation có ownership độc lập và có giới hạn memory rõ ràng.

Đây là điểm quan trọng với runtime: delay 2 giây không nên đồng nghĩa với việc giữ connection database trong 2 giây.

## 23. Không sleep trên worker thread nếu có thể schedule retry

Thread.sleep() giữ worker thread trong suốt thời gian backoff. Với executor nhỏ, nhiều task retry đang ngủ có thể chiếm hết worker capacity.

Với tác vụ bất đồng bộ, có thể schedule attempt tiếp theo bằng ScheduledExecutorService hoặc một retry coordinator. Tuy nhiên, ScheduledThreadPoolExecutor mặc định sử dụng delayed work queue không có capacity hữu hạn theo kiểu ArrayBlockingQueue; cần đặt giới hạn admission và số retry pending ở tầng ứng dụng.

Nếu dùng virtual thread, sleep không nhất thiết giữ một platform thread, nhưng request context, object, payload và deadline vẫn còn sống. Virtual thread không biến retry pending thành miễn phí.

Khi retry bị cancel hoặc deadline hết trước khi lịch chạy, hủy scheduled task và release mọi state mà retry coordinator sở hữu.

## 24. Retry scheduling phải có queue bounded

Nếu hàng triệu request thất bại cùng lúc, việc schedule một delayed task cho mỗi request có thể tạo một queue retry rất lớn. Dù delay đã có jitter, số task pending vẫn có thể vượt heap budget.

Giới hạn:

- Tổng retry đang chờ.
- Tổng bytes/payload được giữ trong retry queue.
- Retry per dependency hoặc per tenant.
- Tuổi tối đa của scheduled retry.
- Số attempt đồng thời.
- Queue capacity và rejection policy.

Khi retry scheduler đầy, có thể fail fast, coalesce công việc có thể thay thế, hoặc chuyển sang durable queue nếu semantics yêu cầu. Không tạo queue unbounded chỉ để tránh rejection.

## 25. Retry ở nhiều tầng gây khuếch đại tải

Nếu gateway, service A và service B đều retry độc lập, số attempt ở tầng sâu có thể là tích số attempt của các tầng.

Ví dụ mỗi tầng cho phép 3 attempt tổng cộng:

~~~text
3 x 3 x 3 = 27 downstream attempts
~~~

Nếu cấu hình là 3 retries cộng attempt đầu, mỗi tầng có 4 attempts và trường hợp xấu có thể thành:

~~~text
4 x 4 x 4 = 64 downstream attempts
~~~

Chọn một tầng sở hữu retry policy chính hoặc truyền attempt/deadline budget xuyên suốt. Các retry nội bộ khác phải được tính vào tổng budget để không nhân tải ngoài dự kiến.

## 26. Chỉ retry lỗi transient và operation an toàn

Backoff không biến một lỗi vĩnh viễn thành lỗi tạm thời. Không retry mù quáng các trường hợp:

- Validation hoặc schema error.
- Authentication/authorization failure.
- Business rule rejection.
- Request không hợp lệ.
- Unsupported operation.
- Caller đã cancel hoặc deadline hết.

Ngay cả lỗi network cũng có thể xảy ra sau khi server đã thực hiện side effect nhưng response bị mất. Với operation ghi dữ liệu hoặc tạo giao dịch, dùng idempotency key ổn định cho cùng một logical request hoặc cơ chế deduplication ở server.

Không tạo idempotency key mới cho mỗi attempt; nếu làm vậy, server có thể coi mỗi retry là một operation mới.

## 27. Circuit breaker và backoff bổ trợ nhau

Backoff điều chỉnh thời điểm retry của một logical request. Circuit breaker ngăn request mới gọi dependency khi lỗi kéo dài vượt ngưỡng.

Khi circuit breaker mở:

- Không bắt đầu attempt mới tới dependency.
- Có thể trả lỗi nhanh hoặc dùng fallback.
- Không xếp hàng vô hạn để chờ circuit đóng.
- Half-open chỉ cho phép một số probe có giới hạn.
- Probe cũng cần timeout, jitter và concurrency cap.

Khi circuit chuyển sang half-open, nếu tất cả instance cùng probe một lúc, vẫn có thể tạo herd. Có thể thêm jitter hoặc phân tán probe schedule theo instance.

## 28. Phối hợp rate limiter, bulkhead và load shedding

| Cơ chế | Bảo vệ điều gì? |
|---|---|
| Exponential backoff + jitter | Thời điểm retry |
| Per-request retry limit | Số attempt của một logical request |
| Global retry budget | Tổng lượng retry |
| Retry concurrency bulkhead | Số retry đang chạy |
| Rate limiter | Số request theo đơn vị thời gian |
| Circuit breaker | Dependency đang thất bại kéo dài |
| Load shedding | Tổng admission khi service quá tải |
| Deadline | Tổng thời gian operation được phép tồn tại |

Không cơ chế nào thay thế toàn bộ các cơ chế còn lại. Một hệ thống có thể dùng backoff tốt nhưng vẫn quá tải nếu không giới hạn pending retry hoặc concurrency.

## 29. Thêm jitter cho periodic retry và reconnect

Một số client giữ vòng lặp reconnect hoặc refresh token. Nếu tất cả instance dùng chu kỳ 30 giây bắt đầu cùng thời điểm, chúng có thể tạo tải theo nhịp cố định.

Có thể chọn initial delay ngẫu nhiên trong một cửa sổ nhỏ, sau đó áp dụng backoff khi thất bại. Khi reconnect thành công, reset retry state theo policy. Nếu connection tiếp tục rớt, không khởi động lại một chuỗi retry quá nhanh.

Với subscription lâu dài hoặc message broker consumer, cần xem xét server-side rate limit, max reconnect attempts, session expiry và resubscription semantics. Không tạo hàng nghìn connection mới cùng lúc sau khi broker phục hồi.

## 30. Phân tán tải khi fleet restart

Một rollout hoặc restart hàng loạt có thể làm tất cả instance đồng thời:

- Mở connection pool.
- Resolve DNS.
- Thực hiện TLS handshake.
- Warm cache.
- Refresh credential.
- Đăng ký consumer hoặc subscription.
- Gọi health check tới dependency.

Startup jitter, connection warm-up có giới hạn và retry backoff có thể làm giảm đỉnh tải. Orchestrator rollout cũng nên giới hạn số instance khởi động cùng lúc.

Không warm-up toàn bộ pool đến maximum trên mọi instance nếu downstream không đủ capacity. Tính tổng connection theo số replica tối đa và tốc độ mở connection.

## 31. Quan sát retry theo cohort và theo thời gian

Metrics cần phân biệt request gốc với retry attempt:

| Metric | Ý nghĩa |
|---|---|
| retry_attempt_total | Tổng attempt bổ sung |
| retry_attempts_per_request | Số retry trên mỗi logical request |
| retry_budget_exhausted_total | Request bị chặn vì hết budget |
| retry_delay_seconds | Delay đã chọn trước attempt |
| retry_scheduled_total | Retry được đưa vào scheduler |
| retry_pending | Retry đang chờ tới thời điểm chạy |
| retry_in_flight | Retry đang thực thi |
| retry_rejected_total | Retry bị từ chối do capacity |
| retry_success_total | Retry attempt thành công |
| retry_exhausted_total | Hết attempts hoặc deadline |
| retry_after_seconds | Delay do server chỉ định |
| dependency_error_rate | Tỷ lệ lỗi dependency |
| dependency_latency_seconds | Latency dependency |
| circuit_state | Trạng thái circuit breaker |

Dùng label cardinality thấp như dependency, error class, attempt bucket và outcome. Không dùng request ID hoặc user ID làm label.

Theo dõi histogram của retry delay và số attempt theo thời gian. Nếu mọi retry tập trung ở một vài bucket hoặc cùng một tick, jitter/scheduler có thể chưa phân tán đủ.

## 32. Log và trace để hiểu một retry chain

Một logical request nên có trace liên kết các attempt. Mỗi attempt có thể ghi:

- Attempt index và tổng max attempts.
- Nguyên nhân retry.
- Delay cap và delay thực tế đã chọn.
- Retry-After nếu có.
- Deadline còn lại trước khi schedule.
- Retry budget còn hay đã cạn.
- Circuit breaker và bulkhead state.
- Attempt có bị cancel hay không.
- Resource cleanup của attempt trước đã hoàn tất chưa.

Trace cần phân biệt thời gian backoff với thời gian thực thi attempt. Nếu chỉ nhìn latency tổng, khó biết request chậm do queue, chờ retry hay dependency thực sự xử lý chậm.

Không ghi payload, credential hoặc header nhạy cảm trong log retry.

## 33. Kiểm thử jitter và chống thundering herd

Test nên kiểm tra cả tính toán và phân phối:

1. Delay cap tăng theo exponential sequence.
2. Delay không vượt maxDelay.
3. Full jitter nằm trong khoảng cho phép.
4. Equal jitter không thấp hơn nửa cap theo định nghĩa.
5. Decorrelated jitter dùng previous delay và không vượt cap.
6. Deadline hết thì không schedule attempt mới.
7. Retry-After không bị vi phạm bởi local jitter.
8. Global retry budget chặn attempt khi hết token.
9. Retry bulkhead giới hạn concurrency.
10. Cancellation hủy scheduled retry và cleanup state.
11. Scheduler queue đầy tạo rejection có kiểm soát.
12. Nhiều client giả lập không tập trung toàn bộ retry vào cùng một thời điểm.

Với phân phối jitter, không chỉ kiểm tra một giá trị ngẫu nhiên. Chạy nhiều mẫu trong test hoặc simulation để quan sát histogram và tỷ lệ collision. Tránh test dựa vào một seed ngẫu nhiên không kiểm soát được.

## 34. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Retry ngay sau timeout | Retry storm | Exponential backoff và jitter |
| Fixed delay cho fleet lớn | Client vẫn đồng bộ | Chọn jitter phù hợp |
| Exponential không có cap | Delay tăng vượt deadline | maxDelay và deadline |
| Jitter dùng seed giống nhau | Client sinh cùng lịch retry | Random độc lập phù hợp |
| Chỉ giới hạn attempts | Tổng tải retry vẫn lớn | Global retry budget |
| Không giới hạn retry concurrency | Retry chiếm worker/connection | Retry bulkhead |
| Sleep trên worker thread | Worker pool bị giữ bởi backoff | Schedule retry bất đồng bộ |
| Retry queue unbounded | Pending task giữ heap và payload | Bounded retry scheduler |
| Giữ connection trong backoff | Pool capacity bị chiếm | Cleanup attempt trước khi chờ |
| Retry mọi exception | Tăng tải cho lỗi vĩnh viễn | Phân loại transient và idempotency |
| Bỏ qua Retry-After | Vi phạm hướng dẫn rate limit | Tôn trọng server delay |
| Retry ở nhiều tầng | Attempt count nhân lên | Một owner policy và budget xuyên tầng |
| Probe đồng loạt khi circuit half-open | Dependency lại bị dồn tải | Probe limit và jitter |
| Không quan sát delay distribution | Herd effect khó phát hiện | Histogram và trace attempt |

## 35. Quy trình thiết kế backoff và retry

1. **Phân loại lỗi:** chỉ retry lỗi transient và operation có semantics an toàn.
2. **Định nghĩa attempt:** nói rõ maxAttempts bao gồm lần gọi đầu hay chỉ retries.
3. **Đặt backoff:** baseDelay, multiplier và maxDelay.
4. **Chọn jitter:** full, equal hoặc decorrelated theo workload.
5. **Tôn trọng server:** parse Retry-After và không vượt deadline.
6. **Giới hạn budget:** per-request attempts, global token bucket và retry concurrency.
7. **Giữ deadline:** backoff cộng attempt tiếp theo phải còn trong request budget.
8. **Cleanup trước chờ:** trả connection, đóng body, release buffer và permit.
9. **Schedule có giới hạn:** không block worker và không tạo delayed queue unbounded.
10. **Quan sát và kiểm thử:** delay histogram, retry amplification, pending retry, cancellation và dependency recovery.

## 36. Checklist review

- [ ] Retry chỉ áp dụng cho lỗi transient và operation an toàn.
- [ ] Max attempts được định nghĩa rõ có bao gồm attempt đầu hay không.
- [ ] Exponential backoff có baseDelay, multiplier và maxDelay.
- [ ] Công thức delay tránh integer overflow.
- [ ] Có jitter để phân tán client trong fleet.
- [ ] Chiến lược full/equal/decorrelated jitter phù hợp workload.
- [ ] Random source không dùng seed cố định chung cho mọi instance.
- [ ] Retry-After được parse và tôn trọng.
- [ ] Deadline còn đủ cho backoff, attempt và cleanup reserve.
- [ ] Có per-request retry limit và global retry budget.
- [ ] Có giới hạn retry concurrency theo dependency.
- [ ] Không giữ connection, stream, transaction, lock hoặc buffer trong backoff.
- [ ] Scheduled retry queue có bounded admission.
- [ ] Cancellation hủy retry pending và cleanup state.
- [ ] Retry policy không bị nhân lên ngoài ý muốn qua nhiều tầng.
- [ ] Circuit breaker half-open probe có giới hạn và tránh đồng bộ.
- [ ] Startup, reconnect và periodic refresh có jitter phù hợp.
- [ ] Metrics phân biệt retry pending, in-flight, rejected, delay và success.
- [ ] Đã simulation nhiều client để kiểm tra retry distribution và collision.

Exponential backoff tạo khoảng nghỉ tăng dần để dependency có thời gian phục hồi; jitter phân tán các caller để retry không dồn vào cùng một thời điểm. Hai kỹ thuật chỉ kiểm soát lịch thử lại, vì vậy vẫn cần deadline, per-request và global retry budget, giới hạn concurrency cùng idempotency. Hãy cleanup tài nguyên của attempt cũ trước khi chờ, schedule retry trong queue có giới hạn và quan sát phân phối delay trên toàn fleet để tránh retry storm làm cạn thread, socket, connection và buffer.

