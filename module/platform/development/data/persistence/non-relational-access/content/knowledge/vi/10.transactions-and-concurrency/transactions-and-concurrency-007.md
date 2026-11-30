# Lựa chọn retry khi xung đột và giới hạn số lần thử

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java đọc/ghi dữ liệu qua MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Khi nhiều request sửa cùng một đơn hàng, giỏ hàng hoặc bản ghi tồn kho, cơ sở dữ liệu có thể phát hiện **xung đột đồng thời**; khi cụm đổi leader, mất kết nối hoặc quá tải, một thao tác cũng có thể thất bại tạm thời. Một câu trả lời tưởng như đơn giản là “thử lại” (*retry*), nhưng retry sai có thể làm tăng tranh chấp, trừ tiền hai lần hoặc khiến API chờ vô hạn.

Vấn đề quan trọng không phải chỉ là **có retry hay không**, mà là:

- **Khi nào lỗi đáng retry?** Xung đột phiên bản khác lỗi do hết hàng; timeout khác với server xác nhận điều kiện ghi thất bại.
- **Retry điều gì?** Gửi lại nguyên lệnh ghi, đọc lại dữ liệu rồi tính toán từ đầu, chạy lại cả transaction hay chỉ thử lại bước commit?
- **Retry bao nhiêu lần và trong bao lâu?** Mỗi request phải có số lần thử tối đa, deadline chung và chính sách backoff.
- **Làm sao không nhân đôi hiệu ứng?** Thao tác có thể đã được commit trước khi response bị mất; cần idempotency, định danh lệnh và cơ chế xác minh quyết định.
- **Khi không thể tiếp tục, báo gì cho người gọi?** Phân biệt xung đột nghiệp vụ, quá tải, lỗi tạm thời và kết quả chưa xác định.

Bài tập trung vào lựa chọn retry ở **tầng ứng dụng Java và ranh giới giao dịch**, không giả định cơ chế retry của một sản phẩm có thể áp dụng nguyên vẹn cho sản phẩm khác.

## 1. Tại sao xung đột xuất hiện?

Giả sử một đơn hàng có `version = 7` và `status = "NEW"`. Hai request cùng đọc bản ghi:

~~~text
Thời điểm        Request A                 Request B
--------------------------------------------------------------
t0               đọc version = 7          đọc version = 7
t1               muốn status = PAID       muốn status = CANCELLED
t2               ghi với expected = 7    |
t3               thành công, version = 8  |
t4               |                        ghi với expected = 7
t5               |                        không khớp -> conflict
~~~

Nếu viết `UPDATE status = ...` mà không kiểm tra phiên bản hoặc bất biến, thao tác đến sau có thể ghi đè thao tác trước (*lost update*). Một cách phòng tránh là **optimistic concurrency control (OCC)**: mỗi lần sửa chỉ được chấp nhận nếu giá trị/phiên bản còn đúng như lúc đọc.

~~~text
Đọc (state, version)
       |
       v
Kiểm tra rule nghiệp vụ
       |
       v
Ghi có điều kiện: version == expected
       |
       +---- thành công: hoàn tất
       |
       +---- không khớp: có người sửa trước
                         |
                         v
                đọc trạng thái mới, đánh giá lại
                rule nghiệp vụ rồi mới quyết định retry
~~~

Trong ví dụ trên, request B **không nên tự động retry CANCELLED** sau khi A đã chuyển đơn sang `PAID` nếu chính sách nghiệp vụ cấm hủy đơn đã thanh toán. “Xung đột” là thông tin rằng điều kiện cũ không còn đúng; **nó không phải sự cho phép bỏ qua quy tắc trạng thái**.

### 1.1. Hai kiểu tranh chấp cần phân biệt

**Tranh chấp lạc quan:** nhiều client đọc chung một version, chỉ một client cập nhật thành công; client còn lại nhận kết quả điều kiện ghi thất bại và có thể xem xét đọc lại. Ví dụ MongoDB `updateOne` có predicate `version`, Cassandra lightweight transaction (LWT), Neo4j Cypher cập nhật có điều kiện, Redis `WATCH`/`MULTI`/`EXEC` hoặc Lua script so sánh trước khi sửa.

**Tranh chấp tài nguyên/khóa giao dịch:** nhiều transaction cạnh tranh lock, gặp deadlock, leader đổi, serialization conflict hoặc transaction retryable error. Khi đó có thể phải **chạy lại toàn bộ transaction** trên snapshot mới chứ không chỉ gửi lại một câu lệnh.

Một lỗi kiểu “không đủ hàng”, “đơn đã thanh toán”, “người dùng không có quyền” là **kết quả nghiệp vụ** dù phát sinh cùng thời điểm hai request cạnh tranh. Đừng retry nó như lỗi hạ tầng.

## 2. Phân loại kết quả trước khi định nghĩa retry

Phân loại là bước quan trọng nhất của chính sách retry. **Exception** của driver và **kết quả ghi có điều kiện không được áp dụng** là hai kênh tín hiệu khác nhau.

| Nhóm | Tình huống | Có nên retry? | Cần làm trước lần thử kế tiếp |
| --- | --- | --- | --- |
| **Thành công** | Ghi được xác nhận theo hợp đồng | Không | Trả kết quả; không gửi lặp |
| **Xung đột OCC** | Version/expected value không khớp | Có điều kiện | Đọc trạng thái mới, kiểm tra lại invariant; dùng version mới |
| **Trạng thái nghiệp vụ từ chối** | Hết hàng, đơn đã đóng, giới hạn quyền | Thường không | Trả conflict/rejection nghiệp vụ cho caller |
| **Lỗi tạm thời** | Đổi primary/leader, transient transaction error, unavailable replica | Có điều kiện | Bảo đảm thao tác có thể replay; áp dụng backoff và deadline |
| **Rate limit/quá tải** | Hệ thống yêu cầu giảm tải hoặc quá nhiều contention | Có thể, thường ở tầng có kiểm soát | Tôn trọng thời gian chờ được công bố, giảm concurrency, backpressure |
| **Kết quả ghi chưa xác định** | Timeout/mất response sau khi server có thể đã commit | **Không retry mù quáng** | Tra quyết định theo operation ID, hoặc chỉ retry khi cơ chế idempotency bảo đảm |
| **Lỗi vĩnh viễn** | Sai schema, sai kiểu dữ liệu, thiếu quyền, lỗi validation | Không | Sửa yêu cầu, cấu hình hoặc dữ liệu |
| **Không tìm thấy** | Bản ghi không tồn tại theo nguồn đọc có thẩm quyền | Không tự động | Trả NotFound, trừ khi workflow có quy tắc chờ xuất hiện riêng |

Có thể tạo một “retry decision” với ba kết quả: `RetryFresh` (đọc lại và tính toán), `RetrySame` (gửi lại thao tác đã chứng minh an toàn) và `Stop` (trả lỗi/kết quả). Một số thao tác cần `Reconcile`: không đủ thông tin để tiếp tục trước khi tra xem quyết định cũ đã được commit.

### 2.1. “Conflict” không đồng nghĩa “transient”

Một phiên bản bị thay đổi có thể là xung đột **có thể giải quyết**: hai người thêm hai sản phẩm khác nhau vào giỏ hàng, có thể đọc lại và áp dụng phần cập nhật còn phù hợp. Nhưng hai request cùng muốn xác nhận trạng thái đơn hàng từ `NEW` sang hai trạng thái loại trừ nhau thì kết quả thua cuộc thường là **business conflict**.

Nếu cứ retry khi version khác, một request đã hết hạn quyền có thể liên tục đọc/ghi lại dù điều kiện nghiệp vụ không còn thỏa. Các trường hợp ấy cần một phép kiểm tra **trước khi quyết định retry**, không phải thuật toán backoff đơn thuần.

### 2.2. Timeout của write không phải bằng chứng write thất bại

~~~text
Java client                  Database
    |      INSERT order#A      |
    | -----------------------> |
    |                          | commit thành công
    |      response OK         |
    | <------ X mất mạng ------ |
    |
    | timeout: client không biết server đã commit hay chưa
~~~

Nếu client tạo một `orderId` mới và gửi lại, hệ thống có thể sinh **hai đơn**. Nếu client gửi cùng một command ID nhưng server không có cơ chế chống lặp, tác động vẫn có thể nhân đôi (ví dụ `INCRBY` số dư hoặc ghi hai event).

**Tình trạng chưa xác định (*indeterminate/ambiguous outcome*)** phải là trạng thái thiết kế riêng. Trước khi retry, cần idempotency hoặc khả năng kiểm tra trạng thái quyết định đã ghi.

## 3. Bốn điều kiện để một lần thử lại là hợp lệ

Một lần retry chỉ nên diễn ra nếu đồng thời thỏa các điều kiện:

1. **Có lý do tạm thời hoặc xung đột còn giải quyết được.** Driver báo loại lỗi retryable phù hợp, hoặc OCC thất bại và nghiệp vụ vẫn cho phép thực hiện từ trạng thái mới.
2. **Replay an toàn.** Thao tác không có side effect không thể lặp, hoặc có idempotency key/conditional write và deduplication đủ mạnh.
3. **Còn ngân sách.** Chưa vượt số lần thử tối đa, deadline của request và tổng ngân sách retry của tầng gọi.
4. **Lần thử mới có cơ hội thành công.** Đọc lại state, đổi leader hoặc backoff có thể làm điều kiện thay đổi; gửi ngay cùng một điều kiện sai vào đúng trạng thái cũ chỉ tạo thêm tải.

Chỉ cần một điều kiện sai thì **dừng retry** và trả kết quả/lỗi trung thực.

Ví dụ, trong CAS:

~~~text
attempt 1: expected version 7 -> không khớp
read latest: version 8, status PAID
business rule: không được CANCEL từ PAID
=> dừng: trả Conflict, KHÔNG thử expected version 8 với CANCELLED
~~~

Ngược lại, một thao tác “cập nhật ghi chú” trên hai trường độc lập có thể cho phép đọc lại version 8, áp dụng lại thay đổi của người dùng vào object mới và thử ghi với expected 8. Sự khác biệt nằm ở **logic nghiệp vụ**, không ở số lần retry.

## 4. Giới hạn số lần thử và tổng thời gian retry

**Số lần thử tối đa (*max attempts*) tính cả lần đầu**, không chỉ số retry sau thất bại. Nếu cấu hình `maxAttempts = 3`, một request được gọi tối đa:

~~~text
attempt #1 (lần đầu)
  -> thất bại hợp lệ
  -> chờ
attempt #2 (retry 1)
  -> thất bại hợp lệ
  -> chờ
attempt #3 (retry 2)
  -> thành công hoặc dừng hẳn
~~~

Nếu framework dùng cấu hình tên `maxRetries` thì ý nghĩa có thể khác: `maxRetries = 2` có thể cho phép **3 attempts**. Khi ghi tài liệu cấu hình và metric, phải làm rõ hai khái niệm.

### 4.1. Dùng deadline chung thay vì timeout mới cho mỗi lần

Giả sử API có thời gian tối đa **900 ms**. Nếu mỗi lần gọi database được phép chờ 800 ms và có 3 attempts, cộng thêm backoff, API có thể kéo dài nhiều giây dù caller đã hết thời gian. Chính sách đúng cần phân bổ **overall deadline** xuống từng lần gọi:

~~~text
Request deadline: 900 ms

attempt 1: 0..140 ms
backoff:   140..175 ms
attempt 2: 175..420 ms
backoff:   420..510 ms
attempt 3: 510..750 ms

Tổng thực tế = 750 ms <= 900 ms
Phần còn lại được giữ cho xử lý và phản hồi.
~~~

Đây là lịch ví dụ, không phải SLA bắt buộc cho mọi nghiệp vụ. Với thao tác thanh toán, timeout và cách phục hồi có thể phải được thiết kế khác; với cache đọc thuần, budget có thể ngắn hơn.

Những ràng buộc quan trọng:

- **Một số attempts hữu hạn**, ví dụ 2–3 lần cho đường HTTP ngắn; không có quy tắc toàn hệ cố định, cần đo.
- **Overall deadline** tính từ khi nhận request, không reset ở mỗi lần thử.
- **Per-attempt timeout** không vượt thời gian còn lại của request.
- **Budget retry có thể bằng 0** khi cluster đang quá tải hoặc caller cần đáp ứng ngay.
- **Cancellation** phải được tôn trọng; client đã hủy thì không tiếp tục retry một workflow dài vô ích. Tuy nhiên hủy chờ phía client không chứng minh thao tác server chưa commit.
- Khi quá số lần hoặc deadline, **trả lỗi có phân loại** hoặc trạng thái chưa xác định; không tự báo “không có dữ liệu”.

### 4.2. Retry ở nhiều tầng làm số thao tác tăng nhanh

Giả sử cả API gateway, Java service và driver đều cho tối đa **3 attempts** độc lập. Trong tình huống xấu, một request từ người dùng có thể tạo tới:

\[
3 \times 3 \times 3 = 27
\]

lần gọi ở tầng thấp nhất, trước khi tính thêm các bước bên trong transaction. Đây là **retry amplification**: cluster đang quá tải lại nhận nhiều yêu cầu hơn và càng chậm.

Nên chọn **tầng sở hữu retry** theo loại lỗi. Ví dụ driver có thể tự xử lý failover ngắn hạn của một thao tác an toàn; service chịu trách nhiệm đọc lại state và đánh giá invariant sau CAS conflict; gateway chỉ retry endpoint idempotent theo hợp đồng, có deadline và budget chung. Khi dùng thư viện có retry tự động, cần biết **nó đã thử lại những gì và bao nhiêu lần** trước khi bổ sung vòng retry mới.

### 4.3. Retry budget theo lưu lượng tổng

Giới hạn attempts từng request vẫn không đủ khi hàng nghìn request cùng xung đột trên một khóa nóng. Một **retry budget** ở tầng service có thể giới hạn tổng số attempts phụ so với số request ban đầu trong một khoảng thời gian, kết hợp concurrency limit, queue size và circuit breaker.

Ví dụ đặt mục tiêu không cho retries chiếm quá một tỷ lệ tài nguyên đã quy định, rồi đo tỉ lệ thật trước khi chọn con số. Không nên áp dụng “20%” như định luật; bộ giới hạn phải phù hợp throughput, SLO và loại thao tác. Khi budget hết, phải dừng/lùi công việc hoặc trả lỗi có kiểm soát, chứ không tạo một vòng retry khác ở tầng phía trên.

## 5. Backoff và jitter để giảm tranh chấp

Retry ngay lập tức có thể khiến mọi worker cùng đọc một version rồi lại cùng đụng nhau. Điều này đặc biệt nguy hiểm với **hot key**, **LWT nhiều contender**, transaction deadlock hoặc database vừa phục hồi.

**Exponential backoff** tăng thời gian chờ sau những lần thất bại:

\[
b_k = \min(b_{\max}, b_0 \cdot 2^{k-1})
\]

trong đó `b_0` là delay cơ bản, `b_max` là mức trần, `k` là số retry (bắt đầu 1).

Nếu tất cả client đều chờ đúng 25, 50, 100 ms, chúng vẫn có thể retry đồng thời theo từng đợt. **Jitter** thêm ngẫu nhiên để phân tán thời điểm thử. Với *full jitter*:

\[
wait_k \sim Uniform(0, b_k)
\]

Giả sử `b_0=25 ms`, `b_max=200 ms`:

| Retry | Backoff cap | Full jitter được lấy trong |
| ---: | ---: | --- |
| 1 | 25 ms | 0–25 ms |
| 2 | 50 ms | 0–50 ms |
| 3 | 100 ms | 0–100 ms |
| 4 trở đi | Tăng tới trần 200 ms | 0–200 ms |

Backoff không được vượt deadline. Nếu server có tín hiệu **`Retry-After`** hoặc retry delay được hỗ trợ theo protocol, service có thể tôn trọng tín hiệu ấy trong giới hạn ngân sách; không nên tự phát minh giá trị khi server không cung cấp.

**Jitter không thay đổi tính đúng đắn**. Nó chỉ cải thiện hành vi tải và khả năng giảm va chạm. Với thao tác không idempotent, chờ bao lâu cũng không biến việc gửi lại thành an toàn.

## 6. Java: một vòng retry có giới hạn, không bắt mọi exception

Một helper nhỏ có thể minh họa retry cho **xung đột OCC đã được nghiệp vụ đánh giá là có thể thử lại**. Ví dụ sau cho tối đa 3 attempts trong budget 900 ms, với backoff full jitter. Nó **chỉ bắt một loại exception rõ ràng**; những exception khác đi thẳng tới caller:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class RetryableConflict extends RuntimeException {
    RetryableConflict(String message) {
        super(message);
    }
}

final class ConflictRetry {
    private static final int MAX_ATTEMPTS = 3; // Bao gồm lần đầu.
    private static final long TOTAL_BUDGET_MS = 900;

    static <T> T run(Callable<T> operation) throws Exception {
        long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(TOTAL_BUDGET_MS);

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (System.nanoTime() - deadline >= 0) {
                throw new TimeoutException("Retry deadline exceeded");
            }

            try {
                return operation.call();
            } catch (RetryableConflict conflict) {
                if (attempt == MAX_ATTEMPTS) {
                    throw conflict;
                }

                long capMillis = Math.min(
                    200L, 25L * (1L << (attempt - 1)));
                long jitterMillis = ThreadLocalRandom.current()
                    .nextLong(capMillis + 1);

                long remainingNanos = deadline - System.nanoTime();
                if (remainingNanos <= 0) {
                    throw new TimeoutException(
                        "Retry budget exhausted after conflict");
                }

                long sleepNanos = Math.min(
                    remainingNanos,
                    TimeUnit.MILLISECONDS.toNanos(jitterMillis));
                TimeUnit.NANOSECONDS.sleep(sleepNanos);
            }
        }
        throw new AssertionError("Unreachable");
    }
}
~~~

**Giới hạn có chủ đích của ví dụ:**

- Helper chỉ minh họa cách đếm attempts, đo deadline bằng đồng hồ đơn điệu và thêm jitter. **`operation.call()` vẫn cần deadline/timeout ở driver**; helper đồng bộ không thể cưỡng bức dừng một lệnh database đang block. Một thao tác hoàn tất sau deadline cũng cần quy định cách báo kết quả với caller.
- `Callable.call()` phải **đọc lại state và kiểm tra invariant bên trong mỗi attempt** nếu sử dụng cho CAS; chỉ gọi lại nguyên lệnh `expectedVersion=7` là không đủ.
- Nếu thread bị interrupt khi ngủ, `InterruptedException` được truyền ra thay vì nuốt lỗi. Tầng ứng dụng có thể khôi phục cờ interrupt nếu bắt exception đó để chuyển sang kiểu lỗi khác.
- Trong production nên truyền cấu hình, clock/scheduler và metrics qua dependency injection; tránh một retry helper toàn cục áp dụng cho cả GET cache lẫn POST thanh toán.
- Timeout của write sau khi server có thể commit **không được quy về `RetryableConflict`**. Trường hợp này cần idempotency/reconciliation riêng.

### 6.1. Vị trí đặt điều kiện retry nghiệp vụ

Ví dụ:

~~~java
OrderResult changeStatus(OrderKey key, String requestedStatus) throws Exception {
    return ConflictRetry.run(() -> {
        OrderState current = repository.loadRequired(key); // Đọc lại.

        if (!policy.canTransition(current.status(), requestedStatus)) {
            // Không retry: rule nghiệp vụ cấm chuyển trạng thái.
            throw new BusinessConflict("Invalid status transition");
        }

        boolean updated = repository.compareAndSet(
            key, current.version(), requestedStatus);

        if (!updated) {
            // Chỉ xung đột OCC còn có thể đánh giá lại.
            throw new RetryableConflict("Version changed concurrently");
        }
        return new OrderResult(key, requestedStatus);
    });
}
~~~

`OrderState`, `OrderResult`, `repository`, `policy` và `BusinessConflict` là **kiểu/abstraction do ứng dụng định nghĩa**, đoạn mã minh họa cách bố trí logic chứ không phải một file biên dịch độc lập. Một service thật phải định nghĩa xử lý khi phiên bản đã thay đổi nhưng **điều kiện mới vẫn hợp lệ**, khi đã có lệnh tương đương, hoặc khi bản ghi bị xóa.

**Không phát email, gọi cổng thanh toán hoặc publish event không có cơ chế chống lặp bên trong closure được chạy lại.** Nếu helper gọi closure 3 lần, side effect bên ngoài có thể xảy ra 3 lần trong khi chỉ một lần database update thành công.

## 7. MongoDB: optimistic concurrency và retry transaction

MongoDB hỗ trợ thao tác nguyên tử trên **một document**, có thể kết hợp điều kiện version vào filter. Đây là con đường đơn giản để tránh lost update khi sửa một đơn hàng.

### 7.1. CAS bằng `updateOne` và `version`

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import com.mongodb.client.result.UpdateResult;

// orders: MongoCollection<Document>
// key: OrderKey; expectedVersion đọc từ document trước đó.
UpdateResult result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", key.orderId().toString()),
        Filters.eq("tenantId", key.tenantId()),
        Filters.eq("version", expectedVersion)),
    Updates.combine(
        Updates.set("status", "PAID"),
        Updates.inc("version", 1L))
);

if (result.getMatchedCount() == 1L) {
    // Filter khớp và update được chấp nhận.
} else {
    // Có thể không còn document hoặc version khác.
    // Đọc lại để phân biệt NotFound với VersionConflict.
}
~~~

Khi `matchedCount == 0`, **không được suy ngay “request đã thành công ở lần trước”**. Có thể bản ghi không tồn tại, tenant không khớp hoặc version đã tăng do người khác sửa. Đọc lại, đối chiếu trạng thái, operation ID và invariant rồi mới quyết định retry.

`updateOne` với filter version là phương án tốt cho một document; nó không tự giải quyết workflow ghi nhiều collection, phát message hay thanh toán bên ngoài. Nếu điều kiện cập nhật chứa cả `available >= quantity`, cần áp dụng toán tử cập nhật phù hợp trong **cùng thao tác nguyên tử** thay vì đọc kiểm tra và cập nhật tách rời.

### 7.2. Retryable writes và transaction callbacks

MongoDB Java Driver có cơ chế **retryable writes** cho những thao tác được hỗ trợ theo topology/cấu hình; một số lỗi tạm thời có thể được driver retry mà ứng dụng không cần viết vòng lặp riêng. Cơ chế này **không thay thế idempotency của toàn bộ business command**, đặc biệt khi command gồm ghi DB, gọi dịch vụ ngoài và phát sự kiện.

Khi dùng transaction nhiều document, MongoDB phân biệt các dấu hiệu lỗi (error labels) như:

| Dấu hiệu | Ý nghĩa xử lý thường gặp | Không nên làm |
| --- | --- | --- |
| `TransientTransactionError` | Transaction có thể cần **thực thi lại toàn bộ** từ đầu với session/transaction mới theo hướng dẫn driver | Retry một statement trong transaction đã thất bại mà không tái tạo transaction |
| `UnknownTransactionCommitResult` | Kết quả commit chưa chắc chắn; có thể cần **retry commit** theo semantics của driver | Chạy lại toàn bộ business command, tạo ID hoặc side effect mới ngay lập tức |

API `withTransaction` trong MongoDB Java Driver có hỗ trợ cơ chế retry được tài liệu hóa cho các tình huống thích hợp. Nếu dùng callback transaction, **callback có thể được thực thi nhiều lần**: nó phải không chứa side effect bên ngoài transaction nếu side effect đó không được chống lặp. Nếu tự điều khiển commit, phải tuân thủ hướng dẫn error-label và giới hạn thời gian, không mặc định mọi `MongoException` đều retryable.

Một write có thể đã commit nhưng client vẫn nhận network timeout; cần **operation ID**, unique constraint hoặc bản ghi kết quả giao dịch để xác minh. MongoDB transaction chỉ bao bọc các thao tác MongoDB thuộc phạm vi transaction, không bao bọc Redis, Cassandra, Neo4j hoặc hệ thanh toán.

### 7.3. Khi contention quá cao

Nếu hàng nghìn request cùng cập nhật một document “tổng lượt xem” bằng CAS, nhiều request có thể đọc cùng version và thất bại, dù nghiệp vụ chỉ cần phép tăng. Với trường hợp thích hợp, **atomic increment** như `$inc` trên một document có thể tốt hơn tự viết read–modify–write rồi retry. Với cập nhật tồn kho, vẫn cần điều kiện ngăn vượt giới hạn nếu invariant yêu cầu.

Đừng tạo vòng retry để chữa một mô hình dữ liệu có **hot document** không phù hợp. Cân nhắc phân rã aggregate, hàng đợi serialize theo key hoặc đưa việc tính tổng sang projection, tùy yêu cầu nhất quán.

## 8. Redis: `WATCH`/`MULTI`/`EXEC`, Lua và giới hạn retry

Redis xử lý từng lệnh theo thứ tự trên một instance và có nhiều primitive nguyên tử, nhưng workflow gồm **GET rồi SET** từ client là hai thao tác riêng, có nguy cơ lost update.

### 8.1. Optimistic transaction với `WATCH`

~~~text
WATCH order:shop-7:91
HGET order:shop-7:91 version
HGET order:shop-7:91 status

... Java đánh giá business rule và tạo cập nhật ...

MULTI
HSET order:shop-7:91 status PAID
HINCRBY order:shop-7:91 version 1
EXEC
~~~

Nếu key được giám sát bị sửa trong khoảng từ `WATCH` đến `EXEC`, `EXEC` không áp dụng transaction theo semantics của Redis và client nhận tín hiệu aborted transaction. Khi đó:

1. Thoát phiên transaction cũ và đọc lại state.
2. Đánh giá lại rule với dữ liệu mới.
3. Nếu vẫn hợp lệ, thử lại bằng một `WATCH` mới, theo số attempts/deadline.
4. Nếu đã hết ngân sách hoặc business rule không còn hợp lệ, dừng.

Trong Java Lettuce/Jedis, cần giữ **cùng một connection phù hợp** cho chuỗi `WATCH–MULTI–EXEC`, quản lý transaction state và không dùng chung connection theo cách để các request khác xen vào transaction. Redis Cluster còn có các ràng buộc với thao tác nhiều key/hash slots. Nếu `WATCH`/`EXEC` không được hỗ trợ theo cách mong muốn của topology, chọn mô hình khác.

### 8.2. Một Lua script nguyên tử để giảm vòng retry

Khi điều kiện so sánh và cập nhật đều thuộc **một Redis Hash**, có thể gộp thành một script:

~~~lua
-- KEYS[1] = "order:shop-7:91"
-- ARGV[1] = expectedVersion, ARGV[2] = newStatus
local rawVersion = redis.call("HGET", KEYS[1], "version")
if not rawVersion then
    return -1 -- key/field version không có; cần phân loại ở ứng dụng
end

if tonumber(rawVersion) ~= tonumber(ARGV[1]) then
    return 0 -- conflict: version không khớp
end

redis.call("HSET", KEYS[1], "status", ARGV[2])
redis.call("HINCRBY", KEYS[1], "version", 1)
return 1 -- áp dụng trong lần thực thi script
~~~

Java với Lettuce, ví dụ:

~~~java
import io.lettuce.core.ScriptOutputType;

// redis là connection String/String được cấu hình.
Long outcome = redis.sync().eval(
    script,
    ScriptOutputType.INTEGER,
    new String[] { "order:shop-7:91" },
    Long.toString(expectedVersion),
    "PAID"
);

if (outcome == 1L) {
    // Điều kiện khớp; script đã thực thi phần cập nhật trên instance nhận lệnh.
} else if (outcome == 0L) {
    // Conflict: đọc lại và quyết định retry.
} else {
    // -1: kiểm tra key/field không tồn tại hay dữ liệu hỏng.
}
~~~

Ở đây `script` là chuỗi chứa Lua phía trên; ví dụ không trình bày cách nạp script/`EVALSHA`. Tập key trong script được truyền qua `KEYS`; không tự sinh key ẩn trong Lua. Khi dùng Redis Cluster, script nhiều key phải tuân thủ yêu cầu hash slot tương ứng.

Gộp kiểm tra và sửa vào một script làm **một attempt nguyên tử** tại Redis instance xử lý lệnh, không làm thao tác tự động bền vững qua failover. Nếu response bị mất sau khi script đã chạy, client nhận timeout và chưa biết đã áp dụng hay chưa; retry với `expectedVersion` cũ có thể báo conflict, nhưng **conflict đó không chứng minh chính command của client trước đó đã commit**. Khi cần xác định chắc, phải ghi operation ID/dedupe decision trong một ranh giới phù hợp hoặc đối soát tại nguồn thẩm quyền.

### 8.3. Ưu tiên primitive phù hợp thay vì retry quá nhiều

Nếu nghiệp vụ chỉ cần tăng số lượt, `INCRBY` có thể tránh CAS conflict. Nếu cần “đặt giá trị chỉ khi chưa có”, `SET ... NX` có thể tốt hơn đọc rồi `SET`. Nhưng với lệnh **non-idempotent** như `INCRBY`, không retry sau timeout một cách mù quáng vì thao tác có thể đã được thực hiện.

Nếu nhiều client liên tục tranh giành cùng một key, cân nhắc giới hạn concurrency theo key hoặc chuyển quyết định vào một luồng được tuần tự hóa. Backoff hữu ích nhưng không thay được việc xác định lại access pattern.

## 9. Cassandra: LWT báo `[applied]` và chi phí tranh chấp

Cassandra hỗ trợ **lightweight transaction (LWT)** cho thao tác có điều kiện, thường dùng `IF`/`IF NOT EXISTS`. Đây là một cơ chế OCC/compare-and-set theo phạm vi CQL được hỗ trợ; nó có chi phí phối hợp/consensus khác với write thông thường.

### 9.1. Ví dụ cập nhật có điều kiện

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id  uuid,
    status    text,
    version   bigint,
    PRIMARY KEY ((tenant_id, order_id))
);

UPDATE orders_by_id
SET status = ?, version = ?
WHERE tenant_id = ? AND order_id = ?
IF version = ?;
~~~

Java Driver dòng 4.x:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

// session: CqlSession đã được khởi tạo và chia sẻ đúng cách.
PreparedStatement cas = session.prepare(
    "UPDATE orders_by_id SET status = ?, version = ? " +
    "WHERE tenant_id = ? AND order_id = ? IF version = ?"
);

long expectedVersion = state.version();
Row result = session.execute(cas.bind(
    "PAID", expectedVersion + 1,
    key.tenantId(), key.orderId(), expectedVersion
)).one();

if (result == null) {
    throw new IllegalStateException("Missing conditional result");
}

boolean applied = result.getBoolean("[applied]");
if (applied) {
    // Điều kiện thỏa và LWT được áp dụng.
} else {
    // Version/condition không khớp.
    // Đọc lại trạng thái và đánh giá rule nghiệp vụ trước khi retry.
}
~~~

Đoạn minh họa giả định `state` và `key` được lấy từ một lượt đọc hợp lệ trước đó. Nếu một hàng chưa có `version` hoặc bị xóa, có thể cần xử lý riêng cho `INSERT ... IF NOT EXISTS`, trạng thái thiếu hàng và schema migration.

Khi LWT trả `[applied] = false`, đây là **kết quả điều kiện không thỏa**, không phải một network exception để driver tự động “sửa” bằng retry. Đọc lại version rồi thử lại **chỉ khi nghiệp vụ cho phép**. Không tăng version theo thông tin cũ mà không đọc lại.

### 9.2. Consistency và serial consistency

LWT có thông số nhất quán thường và **serial consistency** (như `SERIAL` hoặc `LOCAL_SERIAL` tùy topology). Với Java Driver có thể cấu hình trên statement theo API đang dùng và phải kiểm tra ranh giới replica/DC cùng tài liệu phiên bản Cassandra. Việc đặt read/write `QUORUM` cho thao tác thường **không tự thay thế LWT** khi cần compare-and-set đồng thời.

LWT dưới contention có thể gây **latency cao**, bị từ chối do không đủ điều kiện phối hợp hoặc phát sinh retry nội bộ theo protocol. Một vòng retry service không giới hạn sẽ khiến khóa nóng càng nóng hơn. Phải giới hạn attempts, đo tỷ lệ `applied=false` và thiết kế fallback khi không thể đạt quorum/serial consistency theo SLO.

### 9.3. Timeout LWT: đừng lặp một cách mù quáng

Nếu kết quả của một LWT bị timeout, client **không được mặc định biết rằng conditional update chưa áp dụng**. Ngay cả khi một retry với expectedVersion cũ trả `[applied] = false`, điều đó có thể là do chính lần thử trước đã tăng version, hoặc một client khác đã ghi.

Để quyết định nghiệp vụ quan trọng, hãy thiết kế **operation ID** và cơ chế tra cứu quyết định đã ghi, hoặc dùng một nguồn có thẩm quyền với invariant được bảo vệ rõ ràng. Phân biệt:

- `[applied] = false` nhận được hợp lệ: điều kiện không khớp ở lần thử đó.
- Timeout/Unavailable exception: outcome có thể chưa xác định theo loại lỗi và thời điểm.
- `[applied] = true` nhận được hợp lệ: update được xác nhận theo semantics LWT đã chọn.

Nếu một thao tác cần thay đổi nhiều partition, LWT cho một partition **không tạo transaction ACID đa partition** như trong database quan hệ; quy trình nghiệp vụ vẫn cần choreography/saga/ghi quyết định bền vững.

## 10. Neo4j: managed transaction có thể tự retry callback

Neo4j Java Driver có **managed transaction** như `Session.executeWrite(...)`, có thể retry transaction function khi gặp các lỗi transient được driver đánh giá có thể thử lại, theo timeout retry cấu hình. Điều này tiện lợi nhưng đòi hỏi callback **có thể thực thi nhiều lần**.

### 10.1. Cập nhật version trong Cypher

~~~cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
WHERE o.version = $expectedVersion
SET o.status = $newStatus,
    o.version = $expectedVersion + 1
RETURN o.version AS newVersion;
~~~

Trong Java:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;

boolean updateNeo4jStatus(
        Driver driver, OrderKey key,
        long expectedVersion, String newStatus) {
    try (var session = driver.session()) {
        return session.executeWrite(tx -> {
            var result = tx.run(
                "MATCH (o:Order {tenantId: $tenantId, id: $orderId}) " +
                "WHERE o.version = $expectedVersion " +
                "SET o.status = $newStatus, " +
                "    o.version = $expectedVersion + 1 " +
                "RETURN o.version AS newVersion",
                Values.parameters(
                    "tenantId", key.tenantId(),
                    "orderId", key.orderId().toString(),
                    "expectedVersion", expectedVersion,
                    "newStatus", newStatus
                )
            );
            return result.hasNext();
        });
    }
}
~~~

Trong code này, một query không trả record có thể vì **node không có** hoặc **version không khớp**; caller cần đọc lại hoặc dùng truy vấn phân loại riêng. Cần có uniqueness constraint trên khóa nghiệp vụ, nếu không nhiều node có cùng ID có thể bị cập nhật ngoài ý muốn.

### 10.2. Hai cơ chế retry khác nhau

**Retry của driver:** `executeWrite` có thể chạy lại callback khi một transaction gặp transient error. Nó cần cấu hình giới hạn thời gian retry theo driver version và phải tuân thủ timeout tổng thể từ request. Đừng bọc `executeWrite` bằng một vòng “retry mọi exception” không phân biệt, vì có thể nhân số lần thực thi.

**Retry khi CAS không khớp:** ở ví dụ `updateNeo4jStatus`, callback trả `false` bình thường nếu `MATCH` không thỏa version. Driver **không biết** đó là business conflict để tự đọc lại, đánh giá rule và thử tiếp. Nếu ứng dụng muốn retry, service phải tự làm vòng OCC có giới hạn từ trạng thái mới.

**Không làm trong transaction callback:** gửi email, gọi thanh toán, ghi Redis/Cassandra hoặc cập nhật biến không idempotent của tiến trình rồi cho rằng callback chỉ chạy một lần. Nếu có tác động ngoài Neo4j, dùng outbox hoặc một cơ chế chống lặp/đối soát phù hợp.

### 10.3. Deadlock và transaction failure

Neo4j có thể phát sinh transient errors khi khóa/transaction tranh chấp hoặc leader thay đổi. Khi được driver retry, callback cần **mở lại logic DB trong transaction mới**; không tái sử dụng entity/transaction object đã thất bại theo cách sai. Nếu một business invariant đã không còn thỏa, phải trả conflict nghiệp vụ thay vì chờ retry timeout rồi gửi lặp.

Bookmark và routing hỗ trợ một số yêu cầu đọc sau ghi trong cluster nhưng **không biến callback thành exactly-once side effect đối với hệ thống bên ngoài**. Sự an toàn vẫn đến từ hợp đồng idempotency và ranh giới commit cụ thể.

## 11. Idempotency: điều kiện sống còn khi retry thao tác ghi

**Idempotent** nghĩa là thực hiện một thao tác nhiều lần với cùng ý định không làm thay đổi kết quả nghiệp vụ vượt quá một lần. Ví dụ đặt status cố định có thể idempotent về trạng thái nếu không có side effect; cộng tiền bằng `INCRBY 100` thì không. Tuy nhiên một lệnh **`SET status=PAID`** có vẻ idempotent vẫn có thể gây gửi thông báo hoặc tạo sự kiện lặp nếu side effect nằm ngoài lệnh ghi.

Một thiết kế API thường gắn **operation ID/idempotency key** do caller tạo và giữ nguyên qua các lần retry:

~~~java
import java.util.UUID;

record ConfirmPaymentCommand(
    UUID operationId,
    UUID orderId,
    long amountMinor,
    String currency
) {}

sealed interface CommandOutcome
    permits CommandOutcome.Committed,
            CommandOutcome.Rejected,
            CommandOutcome.Indeterminate {

    record Committed(UUID operationId) implements CommandOutcome {}
    record Rejected(String reason) implements CommandOutcome {}
    record Indeterminate(UUID operationId) implements CommandOutcome {}
}
~~~

**Điều kiện bảo đảm** không nằm ở chỗ có UUID, mà ở việc backend có **bản ghi quyết định** hoặc unique constraint/dedup phù hợp, và bảo vệ **cùng một ranh giới nguyên tử/transaction** với thay đổi nghiệp vụ khi cần. Mỗi lần nhận cùng `operationId` phải:

1. Tìm quyết định đã lưu. Nếu `Committed`, trả lại cùng kết quả thay vì thực hiện lại tác động.
2. Nếu `Rejected` đã được xác định là quyết định cuối cùng, trả lại lý do theo hợp đồng.
3. Nếu còn `InProgress`/`Indeterminate`, đối soát hoặc chờ có giới hạn; không tự tạo một lệnh mới với ID khác.
4. Chỉ cho phép “bắt đầu mới” khi thực sự chưa có quyết định và thuật toán đảm bảo loại trừ cạnh tranh với request khác cùng key.

Một “dedupe record” được ghi **sau** khi trừ tiền có thể vẫn không an toàn: tiến trình có thể crash giữa hai bước. Ngược lại, ghi `InProgress` trước rồi crash cũng cần cơ chế phục hồi tránh giữ trạng thái khóa vĩnh viễn. Không có một mẹo lưu Redis key đơn lẻ nào tự động tạo **exactly-once xuyên nhiều database và external APIs**.

### 11.1. Phân biệt idempotency của câu lệnh và workflow

| Thao tác | Retry có thể an toàn theo điều kiện nào? | Mối nguy cần xét |
| --- | --- | --- |
| `GET` theo ID | Thường retry khi lỗi tạm thời, theo freshness/SLO | Tốn tải, đọc stale, giới hạn deadline |
| MongoDB `set(status)` | Có predicate/version hoặc ID giao dịch phù hợp | Gọi side effect nhiều lần ở service |
| Redis `INCRBY` | Chỉ retry khi dedupe/decision được bảo đảm | Tăng giá trị hai lần nếu mất response |
| Cassandra `IF version = ...` | Có thể đọc lại, phân loại applied và opId | Timeout không biết lần trước đã áp dụng chưa |
| Neo4j `executeWrite` | Callback chỉ chứa thao tác DB replay-safe | Tự retry trong driver cộng service, side effect ngoài transaction |
| Gọi cổng thanh toán | Dùng idempotency token do nhà cung cấp hỗ trợ và tra trạng thái quyết định | Thanh toán hai lần hoặc nhận phản hồi mâu thuẫn |

**Idempotency key có thời hạn lưu** cũng là một lựa chọn nghiệp vụ: nếu key hết TTL trong khi caller còn khả năng retry, thao tác có thể được thực hiện lần nữa. Hạn lưu, cách phân vùng ID và biện pháp đối soát phải phù hợp tuổi đời của workflow.

## 12. Ranh giới transaction và side effect ngoài cơ sở dữ liệu

Một lỗi rất phổ biến:

~~~text
begin transaction
  update order
  call payment gateway        <-- có tác động ngoài DB
  publish event               <-- có tác động ngoài DB
commit

Nếu commit/transaction bị retry:
  payment và event có thể đã diễn ra trước đó.
~~~

Ngay cả khi MongoDB transaction hoặc Neo4j managed transaction đảm bảo rollback các thay đổi **trong database tương ứng**, nó không tự rollback một yêu cầu HTTP đã đến payment gateway hay message đã được consumer khác xử lý.

Thiết kế thay thế:

~~~text
Transaction DB có thẩm quyền
  +-- kiểm tra invariant, lưu quyết định với operationId
  +-- lưu outbox event tương ứng
commit
        |
        v
Worker đọc outbox và publish với eventId cố định
        |
        v
Consumer dedupe và áp dụng idempotent
~~~

**Transactional outbox** phù hợp khi event có thể được lưu **trong cùng transaction** với quyết định nghiệp vụ. Nếu dùng các kho không hỗ trợ cùng một transaction cho dữ liệu chính và outbox, cần quy trình khác như saga, log bền vững hoặc thiết kế một nguồn quyết định có thể khôi phục. Không tự gán outbox là bảo đảm “exactly once” cho mọi consumer; delivery có thể **at-least-once** và phía nhận vẫn cần dedup.

### 12.1. Retry bên ngoài transaction vẫn phải tái xác minh bất biến

Sau khi transaction thất bại vì xung đột, dữ liệu có thể đã thay đổi sâu hơn việc tăng một version. Ví dụ giỏ hàng có ưu đãi giới hạn số lượng: phải tính lại giá/khuyến mại từ snapshot hiện hành, không chỉ thay expectedVersion rồi gửi lại một tổng tiền được tính từ dữ liệu cũ.

Khi đọc lại và tính toán, cần tôn trọng **thời hạn của chính sách nghiệp vụ** (mã giảm giá đã hết hạn, giá đã đổi, người dùng mất quyền). Điều này khiến một attempt mới **không hoàn toàn giống** attempt cũ; service phải công bố liệu kết quả có thể thay đổi so với tính toán ban đầu hay không.

## 13. Kiểm soát hot key, livelock và retry storm

Khi hàng trăm client đụng cùng một hàng, tất cả đều có thể đọc version `n`, một client thắng, các client còn lại đọc version `n+1` rồi lại tranh chấp. Dù mỗi client có backoff, tổng số attempts có thể rất lớn. Hiện tượng nhiều lần thất bại không tiến triển hữu ích có thể là **livelock** ở tầng ứng dụng.

Những hướng xử lý theo mức độ:

| Hiện tượng | Giải pháp cân nhắc | Đánh đổi |
| --- | --- | --- |
| Vài xung đột hiếm | OCC + retry 1–2 lần với jitter | Code đơn giản, latency thấp khi ít tranh chấp |
| Cùng hot order/stock key | Giới hạn concurrency theo key, queue/serialize commands | Giảm parallelism nhưng tránh đua vô ích |
| Counter không cần read–modify–write | Atomic increment / primitive phù hợp | Phải bảo đảm retry non-idempotent an toàn |
| Nhiều client cùng giữ tài nguyên cuối | Conditional update / LWT / quyết định tập trung | Có thể từ chối khi thiếu consensus |
| Transaction bị deadlock thường xuyên | Thống nhất thứ tự truy cập, rút ngắn transaction, giảm phạm vi khóa | Có thể phải đổi code/schema |
| Hệ thống đang quá tải | Backpressure, retry budget, circuit breaker, load shedding | Một số request bị từ chối sớm để giữ toàn hệ ổn định |

**Tăng `maxAttempts`** không phải cách sửa mặc định. Nếu xung đột xuất phát từ key nóng, việc tăng attempts có thể giảm tỷ lệ lỗi của một vài request nhưng làm throughput hữu ích giảm vì quá nhiều retry và I/O.

### 13.1. Tránh starvation và bất công

Một worker có thể luôn thua CAS trước các worker nhanh hơn. Jitter và giới hạn attempts cải thiện tính công bằng tương đối nhưng không bảo đảm mỗi request chắc chắn thành công. Với nghiệp vụ cần công bằng theo thứ tự, có thể cần **queue theo key, sequence hoặc cơ chế scheduling** riêng; điều này cũng cần xử lý worker crash và khả năng phát lại command.

Không dùng distributed lock với lease như một giải pháp thần kỳ cho mọi race. Nếu lock hết hạn khi worker cũ còn chạy, worker mới có thể bắt đầu và cả hai cùng ghi. Khi cần khóa bảo vệ bất biến, xem xét **fencing token** do nơi có thẩm quyền kiểm tra, cùng idempotency của thao tác.

## 14. Đưa lỗi retry ra API Java/HTTP như thế nào?

Không phải mọi kết thúc không thành công đều là HTTP `500`, cũng không phải mọi xung đột là `409`. Quy tắc phản hồi phải gắn với hợp đồng API và trạng thái quyết định.

| Tình huống | Hành vi API tham khảo | Lý do |
| --- | --- | --- |
| Cập nhật thành công | `200 OK`/`204 No Content` theo API | Đã xác nhận kết quả |
| Version của `If-Match`/ETag không khớp | `412 Precondition Failed` | Client gửi điều kiện không còn đúng |
| Xung đột quy tắc nghiệp vụ | `409 Conflict` | Trạng thái hiện tại không chấp nhận hành động |
| Thao tác bị giới hạn do quá tải | `429 Too Many Requests` hoặc `503 Service Unavailable` | Có thể trả `Retry-After` nếu xác định được |
| Không đủ quorum/không có leader | `503 Service Unavailable` hoặc mã 5xx phù hợp | Không giả vờ cập nhật thành công |
| Hết budget retry trong lúc CAS conflict | `409` hoặc lỗi concurrency riêng tùy hợp đồng | Caller có thể cần đọc lại/trình bày trạng thái mới |
| Ghi đã gửi nhưng kết quả commit không rõ | Trạng thái `PENDING`/`INDETERMINATE`, API kiểm tra theo operation ID | Không xác nhận thành công hoặc thất bại sai |
| Sai tham số/thiếu quyền | `400`/`401`/`403` thích hợp | Retry không giúp nếu input/quyền không thay đổi |

Nếu dùng `202 Accepted` cho thao tác bất đồng bộ, phải có **tài nguyên/trạng thái công việc có thể tra cứu** và cam kết rõ “đã nhận xử lý”, không dùng `202` để che một timeout không biết server đã lưu hay chưa. Với kết quả `Indeterminate`, API cần giao tiếp **ý nghĩa mơ hồ** và cách caller hỏi lại, thay vì áp một HTTP code đơn lẻ không có operation ID.

### 14.1. Không bắt lỗi rộng rồi ép về “conflict”

Ví dụ nên tránh:

~~~java
try {
    repository.save(order);
} catch (Exception ignored) {
    return ResponseEntity.status(409).build();
}
~~~

Trong khối `catch` có thể là `AuthenticationException`, timeout, lỗi codec, schema hoặc `NullPointerException`. Trả `409` cho tất cả khiến người dùng liên tục thử lại mà không giải quyết được vấn đề, đồng thời giấu lỗi vận hành khỏi monitoring.

Nên phân loại lỗi ở **adapter hoặc service error boundary**, chỉ retry các trường hợp đã kiểm tra. Khi đổi exception driver thành domain exception, giữ lại nguyên nhân và metadata hữu ích nhưng **không log bí mật kết nối hoặc payload nhạy cảm**.

## 15. Quan sát: retry có thực sự giúp không?

Chính sách retry phải được kiểm chứng bằng dữ liệu sau triển khai. Các metrics gợi ý:

- `operation_attempts_total` theo loại operation, backend, outcome và attempt number, tránh gắn `orderId` làm label.
- `operation_retry_total` theo lý do: CAS conflict, transient transaction, unavailable replica, rate limit.
- `operation_retry_exhausted_total` và `retry_budget_rejected_total`.
- `operation_indeterminate_total` và số command được đối soát thành công.
- `operation_latency`/`attempt_latency` (p50, p95, p99), đo cả thời gian backoff.
- `cas_conflict_rate` / tỷ lệ `[applied]=false` trong Cassandra, `matchedCount=0` sau CAS MongoDB hoặc `EXEC` aborted trong Redis.
- `transaction_replay_count` với các driver có callback retry; đo số side effect bên ngoài bị chặn/dedup.
- `hot_key_contention` được tổng hợp theo nhóm độ nóng, không làm nổ metric cardinality.

Định nghĩa **retry success rate**:

~~~text
retry_success_rate =
  số request thành công sau ít nhất một retry /
  số request có ít nhất một retry
~~~

Chỉ số này cần đi cùng **latency và retry amplification**. Một hệ có 99% retry success nhưng p99 latency tăng nhiều lần, DB quá tải và phía caller timeout vẫn là chính sách kém. Quan sát **useful work**: số business commands được commit hợp lệ trên tổng tài nguyên tiêu tốn.

### 15.1. Trace một operation qua nhiều attempts

~~~text
operationId: same UUID across all attempts
attempt: 1 / 2 / 3
backend: mongodb / redis / cassandra / neo4j
phase: read / condition / commit / reconcile
failureKind: OCC_CONFLICT / TRANSIENT / INDETERMINATE / PERMANENT
remainingDeadlineMs: ...
backoffMs: ...
outcome: COMMITTED / REJECTED / UNKNOWN
~~~

Trong log/tracing cần phân biệt `retrying commit` với `restarting transaction` và `recomputing after conflict`. Không log token, mật khẩu hoặc nội dung thanh toán nhạy cảm; có thể hash/ẩn thông tin định danh khi cần.

## 16. Bộ kiểm thử retry và concurrency

Chỉ test một lần ghi thành công không đủ. Nên có **unit tests** cho bộ phân loại/budget và **integration/fault-injection tests** với driver và topology thực tế.

| Ca kiểm thử | Cách tạo tình huống | Điều cần xác nhận |
| --- | --- | --- |
| Hai client sửa cùng version | Đọc chung version rồi gửi CAS cạnh tranh | Chỉ một thay đổi trái ngược được áp dụng; client thua đọc lại và kiểm tra rule |
| Xung đột không thể giải quyết | Một request chuyển sang PAID, request khác muốn CANCEL | Request thua trả business conflict, không retry vòng vô tận |
| Conflict còn hợp lệ | Hai request sửa trường độc lập | Retry lấy state mới, không làm mất cập nhật đầu tiên |
| Hết attempts | Backend luôn trả conflict | Đúng số lần thử bao gồm lần đầu, không có attempt bổ sung |
| Deadline ngắn hơn tổng backoff | Giả lập clock/latency | Dừng đúng deadline; per-attempt timeout được truyền xuống |
| Thêm 100 contender lên một key | Chạy tải đồng thời | Backoff/jitter giảm đợt đồng loạt; không tạo retry storm |
| Timeout sau server commit | Chặn response thành công | Không ghi trùng khi retry cùng operation ID; tra lại quyết định |
| Driver có retry tự động | Kích hoạt transient failure | Không tạo vòng nested retry vô kiểm soát |
| MongoDB transaction replay | Tạo transient error theo topology hỗ trợ | Callback không gọi payment/email nhiều lần |
| Redis WATCH aborted | Có client khác sửa key trước `EXEC` | Bắt đúng aborted, đọc lại state hoặc dừng theo budget |
| Cassandra LWT `[applied]=false` | Hai request tranh cùng version | Client thua không suy là server lỗi/timeout |
| Neo4j transaction transient | Gây retryable error trong staging | Callback replay-safe, constraints vẫn giữ |
| Hủy request trong lúc backoff | Cancel/interrupt worker | Không tiếp tục attempt không cần thiết; trạng thái ghi đã gửi vẫn được đối soát |
| Failover hoặc network partition | Gây lỗi có kiểm soát trong staging | Không nhầm Unknown thành Rejected hoặc NotFound |

Với retry có ngẫu nhiên, unit test nên **tiêm scheduler/random source** hoặc kiểm tra bound của backoff thay vì dựa vào thời gian sleep thực tế gây test chập chờn. Với integration test cần đo số lệnh thật tới database, không chỉ số lần callback service chạy, vì driver có thể retry bên dưới.

## 17. Bài tập: chọn chiến lược cho một hệ thống đặt hàng

Hệ thống Java dùng:

- **MongoDB:** lưu `Order` là nguồn chính, mỗi document có `version`, `status` và `operationId` khi phù hợp.
- **Redis:** cache giỏ hàng và số lượt xem; một số key dùng `WATCH` hoặc Lua script.
- **Cassandra:** lưu projection lịch sử theo khách; một thao tác nghiệp vụ phụ dùng LWT để giành quyền tạo bản ghi duy nhất.
- **Neo4j:** cập nhật quan hệ `(Customer)-[:PLACED]->(Order)` bằng managed transaction.

Ba request xảy ra gần nhau: A xác nhận thanh toán, B hủy đơn, C đọc trạng thái và chuẩn bị gửi email. Đồng thời MongoDB đổi primary đúng lúc A gửi lệnh và mất response.

**Yêu cầu:**

1. Vẽ timeline hai request A/B cùng đọc `version = 7`; nêu những cập nhật được phép sau khi một request thắng CAS. Xác định business conflict nào **không nên retry**.
2. Đề xuất chính sách `maxAttempts` và overall deadline cho endpoint tương tác, nêu rõ per-attempt timeout, full jitter và lý do không đặt retry vô hạn. Tính số attempt tối đa nếu có ba tầng retry và đề xuất cách giảm amplification.
3. Thiết kế `operationId` cho lệnh thanh toán, xác định nơi lưu quyết định/dedup cùng trạng thái đơn. Diễn giải cách xử lý **timeout sau commit** mà không tạo giao dịch thanh toán mới.
4. Viết điều kiện MongoDB `updateOne` dùng `_id`, `tenantId` và `version`. Phân biệt `matchedCount=0` với exception tạm thời.
5. Chọn giữa Redis `INCRBY`, `SET NX`, `WATCH` và Lua cho hai nghiệp vụ: tăng lượt xem và cập nhật trạng thái giỏ hàng có version. Nêu rủi ro khi response mất.
6. Viết CQL LWT `IF version = ?` và giải thích sự khác nhau giữa `[applied] = false`, unavailable và timeout. Tại sao không thể coi ba trạng thái này như nhau?
7. Viết Neo4j `executeWrite` cập nhật relationship có version/constraint phù hợp. Chỉ ra vị trí không được gọi email hoặc payment trong callback.
8. Thiết kế phép thử 100 client tranh chấp, đo conflict rate, p99 latency, số retries, số ghi hợp lệ, duplicate side effects và retry budget exhausted.

Một lời giải tốt phải chỉ ra **ai sở hữu retry**, **thao tác nào được replay**, **dữ liệu nào phải đọc lại**, **điểm dừng ở đâu** và **bằng chứng nào xác nhận command đã commit**.

## 18. Nguyên tắc vận dụng

Retry trong hệ NoSQL phân tán là một **chính sách về tính đúng đắn và tài nguyên**, không phải cơ chế che exception. Khi có OCC conflict, phải đọc lại state và đánh giá invariant; khi có transient error, chỉ retry nếu thao tác replay-safe; khi kết quả commit không rõ, phải dùng idempotency/đối soát thay vì gửi mù quáng.

Ở **MongoDB**, cần phân biệt CAS trên document, retryable writes và error labels của transaction; ở **Redis**, phân biệt `WATCH` aborted, script nguyên tử và giới hạn replication/failover; ở **Cassandra**, phân biệt `[applied] = false` của LWT với timeout/unavailable; ở **Neo4j**, nhớ managed transaction có thể replay callback nhưng không replay an toàn side effect ngoài database.

Với **Java**, hãy đặt attempts hữu hạn, deadline chung, per-attempt timeout, backoff có jitter, retry budget và metrics; dừng sớm nếu business rule không còn hợp lệ. **Thử lại đúng lúc là hữu ích; thử lại không có bằng chứng an toàn hoặc không có điểm dừng có thể làm hỏng dữ liệu và kéo sập cả hệ thống.**
