# Retry có giới hạn, khoảng chờ tăng dần và độ trễ ngẫu nhiên

Một API Java gọi MongoDB để lấy hồ sơ khách hàng, nhưng đúng lúc đó một node chuyển vai trò. Request có thể lỗi trong vài trăm mili-giây rồi thành công nếu thử lại. Ngược lại, nếu một nghìn instance đồng loạt gửi lại ngay lập tức, chúng có thể làm cụm vừa phục hồi tiếp tục quá tải. Một tình huống khác nguy hiểm hơn: Java gọi Redis **INCR** để tăng bộ đếm, server đã thực hiện lệnh nhưng phản hồi bị mất. Nếu service thử lại vô điều kiện, bộ đếm có thể tăng hai lần.

Vì thế, **retry không chỉ là vòng lặp bắt exception rồi chạy lại**. Một cơ chế đúng phải đồng thời trả lời: *lỗi có tạm thời không; lặp thao tác có an toàn không; còn bao nhiêu lần và bao nhiêu thời gian; nên đợi bao lâu; các client có đang thử lại cùng lúc không; làm thế nào biết kết quả ban đầu đã xảy ra?*

Bài học thuộc chương **Xử lý lỗi** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Nội dung áp dụng cho ứng dụng Java truy cập kho NoSQL document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j), liên hệ đến driver, giao dịch, nhất quán, mở rộng và xử lý lỗi ở quy mô nhiều instance.

Sau bài học, bạn có thể:

- Phân loại lỗi thành **nên retry**, **không nên retry** và **chưa rõ thao tác ghi đã xảy ra**.
- Thiết kế **số lần thử tối đa**, **deadline tổng**, **timeout mỗi lần**, **backoff tăng theo cấp số nhân** và **jitter**.
- Viết bộ thực thi retry Java đơn giản có giới hạn và xử lý interruption.
- Tránh retry trùng tầng với cơ chế tự động của MongoDB, Lettuce/Jedis, Cassandra Java Driver và Neo4j Java Driver.
- Chọn chiến lược idempotency/đối soát cho các thao tác ghi không an toàn khi lặp.
- Kiểm thử retry dưới failover, timeout và tải đồng thời, không chỉ bằng một unit test “thử lần hai thành công”.

## 1. Khi nào retry giúp ích và khi nào gây hại?

**Retry** là thực hiện lại một công việc sau khi lần trước thất bại hoặc chưa có kết quả mà caller chấp nhận được. Nó hữu ích khi nguyên nhân mang tính **tạm thời**, ví dụ một kết nối vừa bị đóng, một node tạm unavailable hay một request đọc bị timeout trong lúc thay đổi topology.

Nhưng retry không thể sửa lỗi cố định như thiếu quyền truy cập, query sai cú pháp, schema không tồn tại hoặc đầu vào không hợp lệ. Nó cũng có thể làm hại hệ thống đang quá tải, kéo dài latency và khiến tác dụng phụ bị thực hiện nhiều lần.

| Tình huống | Retry ngay có hợp lý? | Lý do |
| --- | --- | --- |
| Đọc MongoDB bị ngắt kết nối khi cluster failover | Có thể, với số lần và timeout giới hạn | Một lần đọc mới có thể tìm được node sẵn sàng |
| Redis bị timeout sau lệnh **GET** | Có thể, nếu dữ liệu đọc cho phép và còn deadline | GET không gây tác dụng ghi, nhưng kết quả có thể thay đổi giữa các lần đọc |
| Redis bị timeout sau **INCR** | **Không retry mù** | Server có thể đã tăng; chạy lại có thể tăng hai lần |
| Cassandra trả lỗi cú pháp CQL hoặc sai kiểu bind | Không | Cùng query sai vẫn sai ở lần sau |
| Cassandra LWT trả **wasApplied = false** | Không coi là lỗi mạng transient | Điều kiện không khớp là một **kết quả nghiệp vụ**, cần đọc lại/ra quyết định |
| Neo4j managed transaction gặp một lỗi transient phù hợp | Driver có thể tự retry theo API | Không cần bọc thêm một retry không kiểm soát ở service |
| Bất kỳ engine nào trả lỗi authentication | Không | Phải sửa credential/quyền hoặc cấu hình |
| Cluster đang quá tải và mọi instance đồng loạt retry | Chỉ retry có giãn cách, jitter và ngân sách tổng | Retry không kiểm soát tạo **retry storm** |

Một thao tác có thể **an toàn để thử lại** dù không chắc chắn giữ nguyên từng phản hồi. Ví dụ đọc danh sách có dữ liệu thay đổi giữa hai lần retry sẽ cho kết quả khác, nhưng không gây hai lần ghi. Tuy nhiên, với API cần một snapshot nhất quán, retry qua transaction boundary có thể làm đổi semantics; không tự động cho phép chỉ vì thao tác là đọc.

## 2. Ba điều kiện trước một lần thử lại

Hãy xét ba cổng kiểm tra:

1. **Lỗi có thể phục hồi bằng cách thử lại?** Dựa trên exception/result/driver error label và trạng thái hệ thống, không phải quy tắc “cứ Exception là retry”.
2. **Lặp lại tác vụ có an toàn về mặt nghiệp vụ?** Xét idempotency, khóa duy nhất, transaction và trường hợp kết quả ghi ban đầu chưa rõ.
3. **Còn ngân sách không?** Số attempt chưa vượt giới hạn, deadline chưa hết, còn chỗ cho backoff và một lần truy cập database có ý nghĩa.

~~~mermaid
flowchart TD
    A["Thao tác NoSQL thất bại hoặc chưa rõ kết quả"] --> B{"Lỗi thuộc loại có thể hồi phục?"}
    B -- "Không" --> F["Dừng; trả lỗi có phân loại"]
    B -- "Có" --> C{"Thử lại an toàn về nghiệp vụ?"}
    C -- "Không / outcome chưa rõ" --> R["Đối soát theo operationId hoặc xử lý riêng"]
    C -- "Có" --> D{"Còn attempt và deadline?"}
    D -- "Không" --> F
    D -- "Có" --> E["Tính capped backoff + jitter"]
    E --> W["Chờ có giới hạn và tôn trọng cancellation"]
    W --> T["Thực hiện attempt kế tiếp"]
    T --> A
~~~

**Không phải tất cả lỗi ghi đều có thể phân loại chỉ từ tên exception.** Khi kết nối đứt trong lúc chờ phản hồi, caller có thể không biết lệnh đã tới server hoặc đã được commit hay chưa. Trong trường hợp đó, **unknown outcome** cần một nhánh xử lý riêng, nhất là với tiền, quota, inventory và side effect.

## 3. Số lần thử có giới hạn: maxAttempts khác maxRetries

Quy ước trong bài:

- **maxAttempts = 4**: tối đa **4 lần thực thi**, gồm một lần đầu và nhiều nhất **3 lần thử lại**.
- **maxRetries = 3**: tối đa **3 lần thử lại sau lần đầu**; tương đương maxAttempts = 4.
- Khi ghi metric, **attemptNumber** bắt đầu từ 1; **retryCount** bắt đầu từ 0 và chỉ tăng khi chuẩn bị thực hiện lại.

Nhầm hai khái niệm này có thể dẫn đến thêm một lần gọi database ngoài dự kiến. Một retry policy nên chốt rõ tên, cách đếm và giới hạn:

| Tham số | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **maxAttempts** | 4 | Cả lần đầu, tối đa bốn lần gọi |
| **initialBackoff** | 100 ms | Độ trễ cơ sở sau thất bại đầu |
| **maxBackoff** | 1.600 ms | Trần cho mỗi lần chờ |
| **overallDeadline** | 3 giây | Ngân sách từ lúc bắt đầu tới lúc phải kết thúc |
| **perAttemptTimeout** | 700 ms | Giới hạn một lần chờ DB theo driver/API phù hợp |
| **retryableFailure** | Một tập lỗi được phân loại | Chỉ lỗi có thể phục hồi và an toàn mới thử lại |
| **operationId** | ID ổn định theo yêu cầu | Giúp đối soát/deduplicate khi ghi có kết quả chưa rõ |

Các con số là **ví dụ**, không phải cấu hình chung cho mọi workload. Một lần đọc cache có thể dùng ít attempt và deadline rất ngắn; tác vụ batch có thể chờ lâu hơn nhưng vẫn phải tuân thủ giới hạn riêng, tránh làm nghẽn mọi worker.

**Số attempt tối đa chưa đủ** nếu một attempt bị treo vô hạn. Phải cấu hình timeout ở client/driver và deadline nghiệp vụ tổng. Ngược lại, chỉ có deadline tổng nhưng không giới hạn attempt cũng có thể tạo nhiều truy vấn lỗi cực nhanh trong cùng thời gian.

## 4. Exponential backoff: tăng khoảng chờ thay vì bắn lại liên tục

**Exponential backoff** tăng khoảng chờ sau mỗi lần thất bại, thường nhân đôi cho tới khi đạt trần:

\[
d_k = \min(d_{\max},\; d_0 \cdot 2^{k-1})
\]

Trong đó:

- \(d_0\): thời gian chờ cơ sở sau thất bại đầu tiên.
- \(k\): thứ tự **lần retry**, bắt đầu từ 1, không phải số thứ tự attempt ban đầu.
- \(d_{\max}\): thời gian chờ tối đa mỗi lần.
- \(d_k\): trần backoff của lần retry thứ \(k\).

Với **initialBackoff = 100 ms** và **maxBackoff = 1.600 ms**, trần sẽ là 100, 200, 400, 800, 1.600, 1.600… ms. Chọn trần để tránh phép nhân lũy thừa tăng vô hạn hoặc tràn số nguyên.

| Attempt vừa lỗi | Retry tiếp theo | Exponential cap | Thời gian chờ cố định nếu không jitter |
| --- | --- | --- | --- |
| 1 | Retry 1 / attempt 2 | 100 ms | 100 ms |
| 2 | Retry 2 / attempt 3 | 200 ms | 200 ms |
| 3 | Retry 3 / attempt 4 | 400 ms | 400 ms |
| 4 | Retry 4 / attempt 5 | 800 ms | 800 ms |
| 5 | Retry 5 / attempt 6 | 1.600 ms | 1.600 ms |
| 6 | Retry 6 / attempt 7 | 1.600 ms | 1.600 ms |

Trong policy **maxAttempts = 4**, ứng dụng chỉ cần ba khoảng chờ đầu: trước attempt 2, 3 và 4. Bảng còn có các bước sau để thấy cách chạm trần, **không** phải đề xuất thực hiện đủ bảy attempt.

Backoff giúp giảm áp lực khi phụ thuộc đang lỗi, nhưng **chỉ exponential backoff cố định chưa đủ** khi nhiều client bắt đầu cùng lúc.

## 5. Jitter: vì sao cần độ trễ ngẫu nhiên?

Giả sử 1.000 instance cùng bị timeout lúc 10:00:00. Nếu tất cả đều chờ đúng 100 ms, chúng sẽ cùng gửi lại lúc 10:00:00.100. Sau đó đồng loạt chờ 200 ms, rồi lại tạo một đợt truy vấn dồn. Đây là **synchronization/thundering herd** do retry.

**Jitter** là phần ngẫu nhiên được thêm vào lịch retry để phân tán các lần gọi theo thời gian. Nó không giúp sửa một query sai; mục đích là giảm đỉnh tải và tránh các client khớp nhịp với nhau.

### 5.1. Full jitter

Với trần \(d_k\) đã tính:

\[
\mathrm{wait}_k \sim U(0,\;d_k)
\]

Tức là lấy ngẫu nhiên trong khoảng từ 0 đến trần cho lần retry đó. Ví dụ trần 400 ms: một request có thể chờ 37 ms, request khác 302 ms. **Full jitter** được dùng phổ biến vì đơn giản và phân tán lịch retry tốt; đổi lại một số request có thể chọn khoảng chờ gần 0.

### 5.2. Equal jitter

\[
\mathrm{wait}_k = \frac{d_k}{2} + U(0,\; d_k/2)
\]

Mỗi lần chờ ít nhất khoảng một nửa trần rồi cộng phần ngẫu nhiên. Phương pháp này tránh chờ quá ngắn nhưng có phân bố và latency khác full jitter.

### 5.3. Decorrelated jitter

Một biến thể sử dụng giá trị chờ trước làm đầu vào:

\[
\mathrm{wait}_{k} =
\min(d_{\max},\;U(d_0,\;3\cdot \mathrm{wait}_{k-1}))
\]

Với giá trị khởi tạo và khoảng ngẫu nhiên hợp lệ, lịch chờ thay đổi linh hoạt, không nhất thiết tăng đều mỗi lần. Đây là **một thuật toán khác**, cần xác định cách khởi tạo, ràng buộc và kiểm thử riêng; không tự thay công thức giữa các service nếu muốn quan sát và vận hành nhất quán.

| Chiến lược | Cách tạo thời gian chờ | Đặc điểm |
| --- | --- | --- |
| Không jitter | Chờ đúng 100, 200, 400… ms | Dễ đồng bộ thành retry storm |
| Full jitter | Ngẫu nhiên từ 0 tới trần tăng dần | Phân tán tốt; có thể chờ rất ngắn |
| Equal jitter | Chờ ít nhất một nửa trần | Chặn retry tức thì nhiều hơn; thường chờ dài hơn full jitter |
| Decorrelated jitter | Ngẫu nhiên phụ thuộc lần chờ trước, có trần | Thay đổi linh hoạt; cần kiểm soát trạng thái và giới hạn |

**Random không thay thế hard limit.** Dù jitter ra 0 ms, mỗi request vẫn phải chịu **maxAttempts**, **overallDeadline** và giới hạn đồng thời. Nếu server có phản hồi dạng **Retry-After** hoặc chỉ dẫn backoff khác được hỗ trợ, chính sách cần cân nhắc chúng theo giao thức, đồng hồ và deadline, không bỏ qua để tự tạo một khoảng random nhỏ hơn tùy ý.

## 6. Deadline tổng và timeout từng attempt phải phối hợp

Một request HTTP có **deadline 3 giây** nhưng thư viện đặt **requestTimeout 2 giây** cho mỗi lệnh. Nếu code retry bốn lần, tổng thời gian có thể vượt xa 3 giây dù từng lệnh không vượt 2 giây. Chi phí còn gồm chờ pool, DNS, TLS, server selection, backoff, giải mã dữ liệu và serialize response.

~~~mermaid
gantt
    title Một request có deadline tổng hữu hạn (minh họa)
    dateFormat X
    axisFormat %L
    section Attempt
    Lần 1 (thất bại)        :a1, 0, 600
    Backoff + jitter 1      :b1, 600, 700
    Lần 2 (thất bại)        :a2, 700, 1400
    Backoff + jitter 2      :b2, 1400, 1580
    Lần 3 (thành công)      :a3, 1580, 2180
    section Deadline
    Ngân sách tổng           :d1, 0, 3000
~~~

Sơ đồ là ví dụ về các đoạn thời gian tương đối, không phải log từ một hệ thống thực. Một cơ chế retry cần tính **thời gian còn lại theo đồng hồ đơn điệu**, dùng phần còn lại để:

1. Quyết định có đủ thời gian chờ trước retry hay không.
2. Cấp timeout cho attempt tiếp theo (nếu API driver hỗ trợ mức timeout này).
3. Dừng retry trước khi vượt deadline HTTP/job.
4. Trả lỗi có ngữ nghĩa khi hết thời gian thay vì liên tục gửi thêm request.

**Lưu ý:** đặt timer ở Java không chứng minh một lệnh đã được hủy trên server. Nếu một write timeout, server có thể vẫn đang thực thi hoặc đã commit; nhánh xử lý phải xét unknown outcome. Đối với async/reactive, cancellation cũng cần được truyền tới tác vụ thực, dọn connection và tôn trọng contract của driver.

## 7. Ví dụ Java thuần: bộ retry có giới hạn và full jitter

Đoạn Java sau minh họa một retry executor **đồng bộ**. Nó giới hạn số attempt, dùng thời gian đã trôi qua từ **System.nanoTime()**, tăng backoff có trần và random full jitter. Phần xử lý dữ liệu vẫn phải cấu hình **timeout cho từng DB operation**; đoạn code này **không thể tự ngắt một lời gọi blocking bị treo**.

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Predicate;

public final class BoundedRetry {
    private BoundedRetry() {}

    public record Policy(
            int maxAttempts,
            Duration initialBackoff,
            Duration maxBackoff,
            Duration totalBudget) {

        public Policy {
            if (maxAttempts < 1) {
                throw new IllegalArgumentException("maxAttempts < 1");
            }
            Objects.requireNonNull(initialBackoff);
            Objects.requireNonNull(maxBackoff);
            Objects.requireNonNull(totalBudget);
            if (initialBackoff.isZero()
                    || initialBackoff.isNegative()
                    || maxBackoff.compareTo(initialBackoff) < 0
                    || totalBudget.isZero()
                    || totalBudget.isNegative()) {
                throw new IllegalArgumentException(
                    "Khoảng thời gian phải dương và có trần hợp lệ");
            }
            // Policy của ví dụ chỉ hỗ trợ duration đủ nhỏ để toNanos
            // và phép cộng 1 bên dưới không gây overflow.
            if (maxBackoff.compareTo(Duration.ofMinutes(1)) > 0
                    || totalBudget.compareTo(Duration.ofMinutes(5)) > 0) {
                throw new IllegalArgumentException(
                    "Vượt giới hạn triển khai của ví dụ");
            }
        }
    }

    public static <T> T call(
            Callable<T> operation,
            Predicate<Exception> retryable,
            Policy policy) throws Exception {

        Objects.requireNonNull(operation);
        Objects.requireNonNull(retryable);
        Objects.requireNonNull(policy);

        final long started = System.nanoTime();
        final long totalNanos = policy.totalBudget().toNanos();
        Exception lastFailure = null;

        for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
            // Không bắt đầu attempt tiếp nếu đã hết ngân sách.
            // Một operation blocking đang chạy vẫn cần timeout riêng.
            if (attempt > 1
                    && System.nanoTime() - started >= totalNanos) {
                throw lastFailure;
            }
            try {
                return operation.call();
            } catch (Exception failure) {
                lastFailure = failure;
                if (!retryable.test(failure)
                        || attempt == policy.maxAttempts()) {
                    throw failure;
                }

                long elapsed = System.nanoTime() - started;
                long remaining = totalNanos - elapsed;
                if (remaining <= 0) {
                    throw failure;
                }

                long capNanos = backoffCapNanos(
                    attempt,
                    policy.initialBackoff().toNanos(),
                    policy.maxBackoff().toNanos()
                );

                // Full jitter: [0, cap] nanosecond.
                long randomWait =
                    ThreadLocalRandom.current().nextLong(capNanos + 1);
                if (randomWait >= remaining) {
                    throw failure; // Chờ xong sẽ không còn thời gian.
                }

                try {
                    TimeUnit.NANOSECONDS.sleep(randomWait);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
        throw new IllegalStateException("Không thể tới nhánh này");
    }

    private static long backoffCapNanos(
            int failedAttempt,
            long initial,
            long maximum) {

        long cap = initial;
        for (int i = 1; i < failedAttempt; i++) {
            if (cap >= maximum / 2) {
                return maximum;
            }
            cap *= 2;
        }
        return Math.min(cap, maximum);
    }
}
~~~

**Giới hạn của ví dụ** cần hiểu rõ:

- Số attempt tối đa bao gồm lần đầu. Sau attempt cuối thất bại, executor **không ngủ thêm**.
- Hàm **retryable** chỉ được trả true khi **lỗi có thể phục hồi và operation an toàn để chạy lại**. Không truyền **e -> true** cho mọi exception.
- **System.nanoTime()** dùng để đo khoảng thời gian đã trôi qua trong cùng tiến trình, không dùng làm timestamp lưu vào database.
- Nếu operation chặn 10 giây trong khi totalBudget chỉ 3 giây, executor không thể tự preempt lệnh blocking. Phải cấu hình **driver request/command timeout** nhỏ hơn ngân sách còn lại hoặc dùng API có cancellation phù hợp.
- Sleep có thể khiến thread blocking bị chiếm; với stack async/reactive nên dùng scheduler/timer bất đồng bộ, không **Thread.sleep()** trên event-loop.
- Nếu thread bị interrupt trong lúc chờ, nó giữ lại cờ interrupt và dừng; không nuốt InterruptedException để retry tiếp.
- Trong production, nên đưa nguồn random, đồng hồ/sleeper, logger và metrics qua dependency injection để test xác định và quan sát được.

### 7.1. Gọi lại một thao tác đọc idempotent

Ví dụ mã ứng dụng dùng một **MongoCollection** đã được inject (giả sử kết quả chỉ cần đọc và có cấu hình timeout phù hợp):

~~~java
import com.mongodb.MongoSocketException;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.time.Duration;

import static com.mongodb.client.model.Filters.eq;

BoundedRetry.Policy policy = new BoundedRetry.Policy(
    3, Duration.ofMillis(100),
    Duration.ofMillis(800), Duration.ofSeconds(2)
);

Document customer = BoundedRetry.call(
    () -> customers.find(eq("_id", "customer-42")).first(),
    error -> error instanceof MongoSocketException,
    policy
);
~~~

**customers** là MongoCollection<Document> tồn tại sẵn. Ví dụ chỉ minh họa điều kiện retry rất hẹp cho một số lỗi socket trên **thao tác đọc**; ứng dụng thực phải xem cụ thể loại lỗi, trạng thái driver, khả năng truy vấn chuyển node, timeout và cách driver tự retry. **MongoSocketException** không nên được coi là lý do đủ để retry mọi **thao tác ghi** vì ghi có thể đã được server thực hiện.

Mỗi lần retry ở code trên tạo một request mới, có thể nhìn thấy dữ liệu khác nếu một writer khác vừa cập nhật. Nếu nghiệp vụ cần snapshot/transaction context, phải chọn cách retry đúng **ranh giới giao dịch**, không tự gọi lại một đoạn query tùy ý bên ngoài context.

## 8. Idempotency quyết định retry ghi có an toàn không

Một phép toán **idempotent** giữ nguyên hiệu ứng sau khi thực hiện nhiều lần cùng đầu vào. Tuy nhiên, phải phân biệt **idempotency của một câu lệnh** và **idempotency của toàn nghiệp vụ**.

| Thao tác | Có thể lặp mà không gây thêm tác dụng? | Cạm bẫy |
| --- | --- | --- |
| **GET theo ID** | Thường có, xét tác dụng ghi bằng không | Dữ liệu có thể thay đổi giữa hai lần đọc |
| **SET status = "PAID" theo cùng ID** | Thường có đối với một field, nếu không ghi đè trạng thái mới hơn | Có thể che mất concurrent update; phải xét version/điều kiện |
| **MongoDB $inc(counter, 1)** | Không | Timeout rồi retry có thể tăng hai lần |
| **Redis INCR(key)** | Không | Mất phản hồi không có nghĩa lệnh chưa chạy |
| **Cassandra UPDATE status = ?** | Thường idempotent với cùng giá trị theo mục tiêu đơn giản | Timestamp/writetime, cạnh tranh và consistency cần đánh giá |
| **Cassandra counter increment** | Không | Counter update có semantics riêng, retry mù nguy hiểm |
| **Neo4j MERGE theo ID có unique constraint** | Có thể hỗ trợ tạo-nếu-chưa-tồn-tại một cách ổn định | Callback có thể chứa cập nhật tăng hoặc side effect ngoài DB |
| **Tạo event với UUID mới mỗi attempt** | Không | Mỗi lần có ID khác nên có thể tạo nhiều event |
| **Create-if-absent với operationId ổn định** | Có thể thiết kế idempotent | Phải có constraint/conditional write nguyên tử và xử lý kết quả đã tồn tại |

Một request **tạo đơn hàng** có thể mang **idempotencyKey** cố định. Trong transaction nguồn dữ liệu chính, service kiểm tra và ghi nhận operationId cùng kết quả nghiệp vụ bằng một cơ chế duy nhất; các attempt sau có thể trả lại kết quả cũ. **Không đủ** nếu chỉ gọi read("chưa có key") rồi insert ở hai request đồng thời mà không có unique constraint/conditional write.

### 8.1. Timeout sau khi server đã ghi

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant D as Driver
    participant S as DB Server
    A->>D: Ghi với operationId = op-17
    D->>S: Lệnh ghi
    S->>S: Ghi thành công
    S--xD: Phản hồi bị mất
    D-->>A: Timeout / unknown outcome
    Note over A,S: Không thể suy rằng server chưa thực hiện
    A->>A: Tra cứu op-17 / đối soát trước retry
~~~

Nếu một **commit** đã thành công nhưng client mất phản hồi, toàn bộ request có thể bị nhìn nhận là “lỗi” từ phía HTTP. Retry lại với **ID mới** tạo tác dụng nghiệp vụ mới. Muốn retry đáng tin cậy phải lưu dấu vết thao tác ổn định và hiểu semantics commit của engine.

**Đối soát** có thể gồm: truy vấn theo operationId, lấy trạng thái đơn hàng hoặc transaction, kiểm tra sequence/version và quyết định trả kết quả, retry hay chuyển sang trạng thái chờ xử lý thủ công. Khi không thể phân biệt chắc, trả kết quả **unknown/pending** theo hợp đồng nghiệp vụ thường đúng hơn tuyên bố thất bại chắc chắn.

## 9. MongoDB: chọn retry ở tầng nào?

MongoDB Java Driver có khả năng **retryable reads/writes** theo cấu hình, loại operation, topology và phiên bản. Ngoài ra, **transaction** có cơ chế lỗi/nhãn lỗi và helper **withTransaction** hỗ trợ xử lý một số lỗi retry.

### 9.1. Không nhân đôi retry một cách vô thức

Một service có thể đã bật cơ chế retry của driver, nhưng lại được bọc bởi:

~~~text
HTTP client retry (3 lần)
  └─ Spring service retry (3 lần)
       └─ MongoDB Driver retry (tùy operation/config)
~~~

Chỉ cần hai tầng cùng retry 3 lần, số request có thể tăng nhiều hơn dự kiến; cộng thêm driver attempt thì càng khó dự báo. **Tổng số phép gọi thực tế**, không phải cấu hình từng tầng riêng lẻ, mới quyết định tải.

Quy tắc:

- Ưu tiên hiểu và dùng **retry built-in** của driver khi nó giải quyết đúng lỗi ở đúng phạm vi.
- Chỉ bọc retry ở ứng dụng cho **tác vụ an toàn, có deadline và có phân loại lỗi riêng**, tránh thay đổi semantics của transaction.
- Theo dõi **retry của driver** nếu có metric/tracing tương ứng, không chỉ số lần gọi service.
- Khi thấy **duplicate key**, **validation error** hoặc lỗi schema, không mặc định retry sẽ sửa được.

### 9.2. Lỗi giao dịch có nhãn riêng

MongoDB có các nhãn lỗi như **TransientTransactionError** và **UnknownTransactionCommitResult** trong ngữ cảnh transaction. Hai tình huống không giống nhau:

| Tín hiệu | Ý nghĩa xử lý |
| --- | --- |
| **TransientTransactionError** | Có thể cần thử lại **toàn transaction** theo quy tắc của driver |
| **UnknownTransactionCommitResult** | Commit outcome chưa rõ; xử lý theo quy tắc **retry commit**, không mặc nhiên chạy lại toàn nghiệp vụ |
| **DuplicateKey** do constraint | Có thể là xung đột nghiệp vụ hoặc attempt trước đã tạo cùng ID; phải tra kết quả theo key |
| **Socket/timeout khi ghi** | Không khẳng định ghi chưa thực hiện; xét tính idempotent và khả năng retry built-in |

Với MongoDB Driver:

~~~java
import com.mongodb.MongoException;

boolean hasTransactionRetryLabel(MongoException e) {
    return e.hasErrorLabel("TransientTransactionError")
        || e.hasErrorLabel("UnknownTransactionCommitResult");
}
~~~

Đoạn code **chỉ nhận diện nhãn để minh họa**, không phải predicate để gọi lại toàn transaction vô điều kiện. **UnknownTransactionCommitResult** và **TransientTransactionError** có hành động khôi phục khác nhau. Nếu dùng helper **ClientSession.withTransaction**, tránh tự triển khai một vòng retry toàn nghiệp vụ không kiểm soát bên ngoài.

Không gọi API thanh toán, gửi email hoặc publish message không idempotent bên trong transaction callback có khả năng được retry. Nếu cần phát event sau commit, cân nhắc outbox để đảm bảo nguồn dữ liệu và sự kiện có thể đối soát.

## 10. Redis: retry trên GET khác retry trên INCR

Redis command thường có kết quả riêng theo loại lệnh. Với Lettuce/Jedis, lỗi kết nối hoặc timeout không tự nói liệu lệnh đã đến server hay chưa. Lettuce còn có cơ chế reconnect, command queue và timeout tùy API/cấu hình; nếu ứng dụng bọc retry bên ngoài, cần hiểu cách command có thể được gửi lại hoặc nằm chờ trong thư viện.

### 10.1. GET: retry đọc với số lần giới hạn

Ví dụ Spring Data Redis:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

BoundedRetry.Policy policy = new BoundedRetry.Policy(
    3,
    Duration.ofMillis(50),
    Duration.ofMillis(300),
    Duration.ofSeconds(1)
);

String status = BoundedRetry.call(
    () -> redis.opsForValue().get("order:42:status"),
    error -> error instanceof TemporaryCacheConnectionException,
    policy
);
~~~

**TemporaryCacheConnectionException** ở đây là *exception riêng của adapter*, được tạo sau khi adapter đã phân loại lỗi kết nối tạm thời từ Lettuce/Jedis/Spring Data; nó không phải class tiêu chuẩn có sẵn trong Redis client:

~~~java
public final class TemporaryCacheConnectionException
        extends RuntimeException {
    public TemporaryCacheConnectionException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Adapter cần phân loại dựa trên những exception cụ thể của phiên bản đang dùng. Mẫu này nhấn mạnh rằng **business service không bắt mọi RuntimeException để retry**. Với cache không thiết yếu, đôi khi trả **cache miss và đọc từ nguồn chính** phù hợp hơn cố retry nhiều lần.

### 10.2. INCR: tránh lặp tác dụng

Không dùng cùng retry executor để gọi:

~~~java
// Không an toàn nếu đã gửi lệnh mà mất phản hồi:
Long count = BoundedRetry.call(
    () -> redis.opsForValue().increment("quota:user-42"),
    error -> true,
    policy
);
~~~

Nếu server đã tăng quota rồi mới mất response, lần thử tiếp theo sẽ tăng nữa. Để có hành vi “mỗi operationId tối đa tăng một lần”, cần một cơ chế nguyên tử phù hợp, chẳng hạn **Lua script/Redis Function** hoặc cách tổ chức dữ liệu khác gắn operationId với kết quả. Trong Redis Cluster, thao tác nhiều key còn bị ràng buộc hash slot; không chỉ thêm một key dedup bất kỳ là đủ.

### 10.3. Khi Redis quá tải

Nếu Redis đang chậm vì lệnh tốn CPU, quét keyspace hoặc network saturation, retry có thể làm tình trạng nặng hơn. Trước khi tăng attempts, kiểm tra:

- Lệnh có độ phức tạp cao (**KEYS**, thao tác range/collection lớn) hay không.
- Kích thước payload, pool wait và command timeout của client.
- Redis eviction, memory pressure, replication/cluster failover và khả năng kết nối.
- Có nên **fail fast**, dùng circuit breaker hoặc trả degraded response với nguồn dữ liệu khác hay không.

Không dùng retry để che một lệnh vốn luôn vượt timeout do query design.

## 11. Cassandra: retry policy phải xét consistency và idempotence

Apache Cassandra Java Driver hỗ trợ các retry policy/config để xử lý một số lỗi theo tính chất request. Một query **SELECT** thông thường có thể được thử lại trong những trường hợp phù hợp, còn các thao tác không idempotent như **counter update** hoặc **LWT** cần cân nhắc riêng.

### 11.1. Đánh dấu idempotence cho statement khi phù hợp

Driver Cassandra 4.x có thể nhận thông tin **idempotent** của statement:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;

UUID customerId = UUID.fromString(
    "6f9f2d4e-94d3-47bd-94a4-55853e534d35");

SimpleStatement lookup = SimpleStatement.builder(
        "SELECT name FROM customer_by_id WHERE customer_id = ?")
    .addPositionalValue(customerId)
    .setIdempotent(true)
    .build();
~~~

Đánh dấu **idempotent** không biến query thành đúng nếu bạn đánh dấu sai. Nó chỉ cung cấp thông tin cho các thành phần của driver để quyết định retry/speculative execution theo khả năng/config tương ứng. Cần kiểm tra retry policy, request timeout, load balancing và loại query thật.

**Không** đánh dấu một câu **UPDATE counter = counter + 1** dưới semantics counter Cassandra là idempotent chỉ để driver tự retry. Với CQL thường, ghi lại cùng giá trị có thể có vẻ idempotent ở tầng dữ liệu nhưng phải xét **write timestamp**, TTL, xung đột giữa writer và các giá trị khác.

### 11.2. Timeout đọc, timeout ghi và trạng thái chưa rõ

| Trường hợp | Cách tiếp cận |
| --- | --- |
| **Read timeout** với query an toàn | Có thể thử lại có giới hạn theo policy, deadline và trạng thái cluster |
| **Write timeout** | Server có thể đã lưu ở một số replica hoặc xử lý xong; không mặc nhiên kết luận “chưa ghi” |
| **Unavailable** do không đủ replica theo consistency | Retry ngay trên cùng cluster thường không tạo thêm replica; cần backoff/circuit breaker và xem trạng thái |
| **Overloaded/Busy** | Giảm tải, backoff/jitter, giới hạn concurrency thay vì dồn thêm request |
| **LWT wasApplied=false** | Điều kiện không thỏa, không phải exception để retry vô hạn |
| **Sai partition key/query/schema** | Sửa thiết kế và dữ liệu; retry không làm query hợp lệ |

Với **LOCAL_QUORUM**, **QUORUM** hoặc mức consistency khác, retry có thể thay đổi áp lực lên replica và latency. Không tự giảm consistency khi gặp lỗi để “đọc/ghi cho thành công” nếu điều đó vi phạm yêu cầu nghiệp vụ.

Khi dùng **CqlSession.executeAsync(...)**, bảo đảm mỗi attempt có giới hạn riêng và tổng deadline; không tạo vô hạn các future còn in-flight khi request cũ đã timeout ở application layer.

## 12. Neo4j: managed transaction đã có cơ chế retry

Neo4j Java Driver có API managed transaction như **Session.executeRead(...)** và **Session.executeWrite(...)**. Driver có thể thử lại **transaction callback** khi gặp một số lỗi transient theo chính sách; vì thế callback cần an toàn khi thực thi nhiều lần.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

// driver là Neo4j Driver ứng dụng dùng chung.
try (Session session = driver.session()) {
    String result = session.executeWrite(tx -> {
        tx.run(
            "MERGE (o:Order {id: $id}) "
                + "SET o.status = $status",
            Values.parameters(
                "id", "order-42",
                "status", "PAID"
            )
        ).consume();
        return "processed";
    });
    System.out.println(result);
}
~~~

Ở đây **MERGE theo ID ổn định với constraint phù hợp** và **SET status** là ví dụ có thể thiết kế để chịu được retry. Tuy nhiên, nếu callback dùng **SET o.counter = o.counter + 1**, tạo relationship không có unique identity hoặc gọi service ngoài DB, lặp callback có thể gây tác dụng ngoài ý muốn.

Driver Neo4j có các cấu hình giới hạn **transaction retry time** và các timeout khác tùy phiên bản. Nếu đã dựa vào executeWrite để retry, tránh bọc thêm **Spring @Retryable** một cách vô thức quanh toàn use case.

Khi cần thử lại một transaction Neo4j, phải phân biệt các lỗi transient/retryable với **ConstraintViolation**, Cypher sai hoặc lỗi nghiệp vụ. Cần đóng Session đúng scope; Driver dùng chung không nên bị đóng mỗi lần attempt.

### Neo4j và side effect ngoài transaction

~~~java
// Mô hình không an toàn:
session.executeWrite(tx -> {
    tx.run("MERGE (o:Order {id:$id})", params).consume();
    sendEmail(); // Có thể được thực hiện hơn một lần khi callback retry.
    return null;
});
~~~

Gửi email sau khi transaction thành công hoặc dùng transactional outbox, kết hợp idempotency phù hợp. Chú ý “gửi sau commit” vẫn có khoảng trống giữa DB commit và việc gửi; nếu cần bảo đảm không bỏ lỡ event, outbox giúp đưa sự kiện vào cùng nguồn transaction rồi worker giao ít nhất một lần tới consumer idempotent.

## 13. Retry ở nhiều tầng: vấn đề nhân số request

Hãy xét ba lớp:

~~~text
HTTP client -> API Java -> Repository/Driver -> Database
     retry 3      retry 3          retry 2
~~~

Nếu mọi lớp tự retry mỗi lần thất bại, **một yêu cầu bên ngoài có thể tạo nhiều lệnh database hơn rất nhiều** so với con số 3 mà mỗi nhóm nghĩ mình đã cấu hình. Điều này thường xảy ra trong microservice khi gateway, SDK, Spring và driver đều có retry riêng.

~~~mermaid
flowchart LR
    C["HTTP client"] --> S["Service retry"]
    S --> D["Driver retry"]
    D --> DB["NoSQL cluster"]
    DB -.->|"Quá tải"| D
    D -.->|"Lỗi"| S
    S -.->|"Lỗi"| C
    C -.->|"Retry"| S
~~~

Nguyên tắc thiết kế:

1. **Xác định chủ sở hữu retry** của mỗi loại lỗi: driver xử lý lỗi kết nối/node ngắn hạn; service xử lý retry nghiệp vụ cần idempotency; gateway chỉ retry những request được phép theo contract.
2. **Truyền deadline còn lại** qua các tầng khi có thể, không tạo một deadline mới cho mỗi lớp.
3. **Giới hạn tổng số attempt** và concurrency; đo theo request gốc lẫn physical DB command.
4. **Không lặp lại một workflow nhiều bước** chỉ vì một thao tác phụ thất bại mà không kiểm tra các bước đã commit.
5. **Ưu tiên fail fast** khi lỗi không thể phục hồi hoặc dependency đang quá tải rõ ràng.

Một nguyên tắc đơn giản: **retry thấp nhất có thể xử lý đúng nguyên nhân tạm thời, retry cao hơn chỉ khi có ngữ nghĩa nghiệp vụ để quyết định kết quả**. Không phải mọi hệ thống đều dùng một tầng duy nhất, nhưng các tầng phải có ngân sách và trách nhiệm được phối hợp.

## 14. Retry storm, backpressure, circuit breaker và bulkhead

Backoff+jitter giảm đồng bộ hoá retry, nhưng khi traffic gốc đã vượt khả năng phục vụ, retry vẫn **tăng lượng công việc**. Ví dụ nếu 10.000 request/s đều thất bại và mỗi request được thử tối đa 4 lần, hệ thống có thể tạo tới 40.000 lần gọi ở tầng phụ thuộc nếu không có cơ chế giới hạn và hủy sớm.

| Biện pháp | Vai trò | Không thay thế |
| --- | --- | --- |
| **Backoff+jitter** | Phân tán thời điểm gọi lại | Số attempt và timeout |
| **Retry budget** | Giới hạn retry theo tỷ lệ/tài nguyên hệ thống, không chỉ mỗi request | Cấu hình idempotency |
| **Circuit breaker** | Tạm ngừng gọi dependency khi lỗi dày đặc; thử phục hồi có kiểm soát | Monitor và phục hồi nguyên nhân gốc |
| **Bulkhead/concurrency limit** | Bảo vệ pool/thread/DB khỏi quá nhiều thao tác đồng thời | Đúng query/index và resource sizing |
| **Load shedding / fail fast** | Từ chối sớm khi không thể đáp ứng | Xử lý bền vững cho yêu cầu đã chấp nhận |
| **Backpressure/queue hữu hạn** | Điều chỉnh tốc độ producer theo consumer | Exactly-once delivery |

**Retry budget toàn hệ thống** có thể quy định retry chỉ chiếm một tỷ lệ nhỏ lưu lượng gốc trong một khoảng thời gian, thay vì cho mọi request lỗi được lặp tối đa như nhau. Với mức tải cao, chính sách như vậy có thể bảo vệ node đang phục hồi tốt hơn chỉ dùng random sleep.

Khi circuit breaker mở, ứng dụng nên trả lỗi/degraded response nhanh theo contract; không tiếp tục đợi rồi retry vô hạn sau breaker. Khi mở lại half-open, giới hạn số probe để tránh tất cả instance cùng thăm dò.

## 15. Quan sát và kiểm thử retry

### 15.1. Những metric phải có

| Metric / log field | Câu hỏi được trả lời |
| --- | --- |
| **attempt_count / retry_count** | Mỗi logical request phát sinh bao nhiêu lần gọi thực? |
| **retry_reason / exception_class** | Lỗi nào thực sự kích hoạt retry? |
| **outcome_unknown_count** | Bao nhiêu write timeout/commit uncertain cần đối soát? |
| **retry_success_after_attempt** | Bao nhiêu request thành công sau attempt thứ 2, 3…? |
| **backoff_delay_ms** | Jitter phân bố như kỳ vọng hay tất cả client đồng bộ? |
| **overall_latency p50/p95/p99** | Retry có làm tail latency vượt SLO? |
| **driver_retry_metric** | Có retry ngầm trong driver ngoài tầng service? |
| **pool_wait / in_flight / connection_errors** | Retry có làm cạn pool hoặc tăng nghẽn? |
| **reconcile_pending_count** | Có bao nhiêu thao tác ghi chưa rõ kết quả đang chờ xử lý? |
| **circuit_breaker_state** | Service đang fail fast hay đang thăm dò phục hồi? |

Tránh đưa password, connection URI có credential, token hoặc toàn bộ câu query chứa PII vào log. Dùng **operationId**, traceId, tên datastore, loại thao tác và error code đủ để truy vết. Metric dạng label không nên chứa customerId/UUID riêng của từng request vì gây cardinality rất cao.

### 15.2. Test đặc tính của thuật toán

Nên tách việc **tính độ trễ**, **lấy random** và **sleep** để unit test không phải chờ thời gian thực. Những điều cần kiểm:

- **maxAttempts=1**: chỉ có một lần gọi, không sleep.
- **maxAttempts=4**: tối đa bốn lần gọi, tối đa ba khoảng chờ.
- Lỗi không retryable: thoát ngay sau lần đầu, không sleep.
- Backoff trần tăng 100, 200, 400, 800, 1.600 ms rồi giữ 1.600 ms.
- Full jitter luôn nằm trong khoảng **0..cap**, không âm, không vượt maxBackoff.
- Phần thời gian còn lại nhỏ hơn backoff: không sleep vượt deadline.
- Interruption trong sleep: dừng và bảo toàn interrupt flag.
- OperationId giữ nguyên qua retry; không tạo ID mới ở mỗi attempt.
- Thành công ở attempt N: không chạy thêm attempt và trả đúng kết quả.
- Driver đã retry nội bộ: metrics tổng phản ánh được số lệnh và thời gian.

Một test Java đơn giản kiểm tra giới hạn attempt và retry predicate:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

try {
    BoundedRetry.call(
        () -> {
            calls.incrementAndGet();
            throw new IllegalStateException("Lỗi cố định");
        },
        error -> false,
        new BoundedRetry.Policy(
            4,
            Duration.ofMillis(10),
            Duration.ofMillis(100),
            Duration.ofSeconds(1)
        )
    );
    throw new AssertionError("Phải ném exception");
} catch (IllegalStateException expected) {
    if (calls.get() != 1) {
        throw new AssertionError("Không được retry lỗi cố định");
    }
}
~~~

Đoạn test không phụ thuộc random vì predicate không cho retry. Với phép thử có retry, injection fake sleeper và nguồn random xác định giúp kiểm tra lịch chờ mà không cần **Thread.sleep** thật.

### 15.3. Integration/chaos test với NoSQL

| Kịch bản | Mục tiêu |
| --- | --- |
| MongoDB primary step-down trong lúc đọc | Read retry không vượt deadline, không tạo retry storm |
| MongoDB commit timeout hoặc lỗi nhãn giao dịch | Không tự thực hiện lại tác dụng nghiệp vụ hai lần |
| Redis chập chờn sau **GET** | Retry đọc có số lần tối đa và fallback phù hợp |
| Redis mất phản hồi sau **INCR** | Không tăng lại khi không có operationId/dedup |
| Cassandra read timeout/Unavailable | Policy không làm thay đổi consistency ngoài hợp đồng |
| Cassandra LWT wasApplied=false | Không retry vô hạn một precondition thất bại |
| Neo4j managed transaction lỗi transient | Callback không gửi side effect ngoài DB hai lần |
| 1.000 client cùng timeout | Jitter phân bố tải, giới hạn concurrency/pool ổn định |
| DB down kéo dài | Circuit breaker/fail fast, không có request chờ vô hạn |
| Thread bị cancel hoặc request timeout | Không để task/future cũ tiếp tục bắn thêm query sau deadline |

Trong môi trường test, dùng proxy mạng hoặc công cụ fault injection để mô phỏng **mất phản hồi sau khi server đã nhận lệnh**, không chỉ mô phỏng kết nối bị từ chối trước khi gửi. Hai trường hợp này có ý nghĩa retry khác nhau.

## 16. Hướng dẫn lựa chọn policy theo use case

| Use case | Retry policy khởi đầu để đánh giá | Điều kiện bắt buộc |
| --- | --- | --- |
| Đọc cache Redis, có nguồn chính | 1–2 attempt, deadline ngắn, fallback | Chấp nhận cache miss; không làm nghẽn nguồn chính |
| MongoDB read theo ID | 2–3 attempt, capped backoff + jitter, deadline theo API | Xác minh driver retry sẵn có và yêu cầu nhất quán |
| Cassandra read theo partition key | Số attempt nhỏ theo retry policy driver, có timeout | Đúng partition, CL và không đổi consistency bừa bãi |
| Neo4j managed transaction | Ưu tiên retry của driver trong giới hạn cấu hình | Callback idempotent, không có tác dụng phụ ngoài DB |
| MongoDB create với ID cố định | Có thể retry theo semantics driver/API | Unique constraint và đối soát khi duplicate/unknown outcome |
| Redis INCR / Cassandra counter | Không retry mù | Cơ chế operationId/dedup hoặc thiết kế dữ liệu khác |
| Công việc batch nền | Deadline/budget riêng, backoff có jitter, checkpoint | Retry không làm lặp side effect; có progress và dead-letter/review |
| Hệ phụ thuộc down kéo dài | Fail fast/circuit breaker, hạn chế probe | Không bão retry, quan sát và alert |

Những giá trị như “2–3 attempt” chỉ là **điểm khởi đầu để thử nghiệm**. Chọn theo độ trễ p99, khả năng phục hồi, error rate, sức chịu tải của cluster, sự phù hợp của idempotency và ngân sách lỗi. Khi hoạt động production cho thấy retry phần lớn thất bại, nên giảm retry hoặc sửa nguyên nhân gốc thay vì tăng số lần.

## 17. Các sai lầm thường gặp

**“Cứ timeout là retry.”** Sai. Với write, timeout có thể xảy ra sau khi server commit. Cần phân loại unknown outcome và đối soát.

**“Ba lần retry nghĩa là ba attempt.”** Sai nếu API định nghĩa retry là số lần *sau lần đầu*; phải đặt tên và ghi rõ quy tắc đếm.

**“Chờ lần lượt 100, 200, 400 ms thì đã đủ chống retry storm.”** Chưa đủ. Nhiều instance vẫn có thể cùng nhịp; cần jitter và giới hạn đồng thời.

**“Có maxAttempts nên không cần timeout.”** Sai. Một attempt có thể bị treo lâu hơn toàn bộ SLO.

**“Có timeout từng query nên deadline HTTP tự được tôn trọng.”** Sai. Nhiều attempt và backoff cộng lại có thể vượt deadline.

**“Driver tự retry thì service retry thêm càng an toàn.”** Không. Retry nhiều tầng có thể làm số request tăng theo cấp số nhân và lặp transaction/side effect.

**“Gọi lại cùng query luôn idempotent.”** Sai. Query có **INCR**, **$inc**, increment counter, tạo event ID mới hay callback gửi email có thể không idempotent.

**“Lỗi precondition là lỗi tạm thời.”** Không. Cassandra LWT **wasApplied=false** hoặc unique constraint conflict thường cần xử lý nghiệp vụ, không retry vô hạn.

**“Random sleep giúp tránh mọi quá tải.”** Không. Jitter giảm đồng bộ hóa, nhưng không thay thế bulkhead, retry budget, circuit breaker và tối ưu query.

**“Read retry không có tác dụng phụ nên luôn cùng kết quả.”** Không. Một lần đọc mới có thể thấy dữ liệu khác vì consistency, replica, cache hoặc writer đồng thời.

## 18. Bài tập tình huống

**Tình huống 1 — Số lần thử.** Policy quy định **maxAttempts = 4**. Sau attempt 1, 2, 3 đều lỗi transient; attempt 4 cũng lỗi. Có bao nhiêu lần gọi database, bao nhiêu khoảng chờ và có nên ngủ thêm sau lỗi cuối không?

**Tình huống 2 — Backoff.** initialBackoff = 100 ms, maxBackoff = 800 ms. Tính trần backoff của sáu lần retry đầu. Nếu dùng full jitter, lần retry thứ 4 có thể chờ trong khoảng nào?

**Tình huống 3 — Herd.** Một nghìn instance cùng gặp lỗi đúng lúc primary thay đổi. Tất cả đặt sleep cố định 200 ms rồi retry. Vì sao backoff không jitter có thể làm cluster phục hồi chậm?

**Tình huống 4 — Deadline.** API có deadline 2 giây; attempt đầu chiếm 1,6 giây, backoff dự kiến 600 ms. Có nên sleep đủ 600 ms rồi chạy attempt mới với timeout 2 giây không?

**Tình huống 5 — MongoDB.** Java bắt một lỗi socket khi update document bằng **$inc("count", 1)**. Phản hồi từ server bị mất. Chạy lại cùng lệnh có chắc không tăng hai lần không?

**Tình huống 6 — Redis.** Redis GET bị timeout và cache chỉ là lớp tăng tốc, dữ liệu gốc nằm trong MongoDB. Có nên retry 10 lần để cố lấy cache không? Nên xem xét hành vi nào?

**Tình huống 7 — Cassandra.** LWT trả **wasApplied=false** do version đã thay đổi. Nếu service retry cùng IF version cũ năm lần thì kết quả sẽ thế nào? Điều gì phải làm trước khi quyết định ghi lại?

**Tình huống 8 — Cassandra.** Driver được báo một statement **counter increment** là idempotent để tự retry. Vì sao việc đánh dấu này có thể nguy hiểm?

**Tình huống 9 — Neo4j.** Trong executeWrite, callback tạo quan hệ rồi gửi email. Một lỗi transient khiến callback được driver retry. Người dùng có thể nhận mấy email? Cách sửa?

**Tình huống 10 — Nhiều tầng.** Gateway retry, Spring Retry retry và driver retry trong cùng đường gọi. Sự cố database tăng tải đột ngột. Nên kiểm tra những cấu hình/metric nào?

**Tình huống 11 — Unknown outcome.** API tạo đơn hàng có operationId **op-42**. Database commit nhưng phản hồi mất; client gửi lại với một ID đơn hàng mới. Làm thế nào bảo đảm không có hai đơn?

**Tình huống 12 — Test.** Unit test sleep 100 ms rồi assert thành công ở lần hai. Còn những tính chất nào của retry chưa được kiểm chứng?

### Gợi ý trả lời

1. Có 4 lần gọi, tối đa 3 khoảng chờ trước attempt 2–4. Lỗi cuối được trả ngay, không ngủ thêm.
2. Trần lần lượt **100, 200, 400, 800, 800, 800 ms**. Full jitter ở lần retry thứ 4 nằm trong khoảng 0 tới 800 ms.
3. Các client cùng gửi lại sau 200 ms tạo đợt tải nhọn, có thể làm node vừa phục hồi lại quá tải. Random hóa khoảng chờ và giới hạn retry/concurrency.
4. Không. Ngân sách còn 400 ms, không đủ sleep 600 ms rồi thực thi có ý nghĩa. Phải giảm hoặc bỏ retry và giữ deadline tổng.
5. Không chắc. **$inc** không idempotent; server có thể đã tăng. Cần cơ chế ghi nhận thao tác theo operationId hoặc đối soát/thiết kế khác.
6. Không nên retry quá nhiều nếu cache là tùy chọn. Dùng rất ít attempt với deadline ngắn, có thể fallback tới nguồn chính nhưng phải bảo vệ nguồn chính khỏi stampede.
7. Retry cùng điều kiện cũ thường tiếp tục thất bại. Phải đọc trạng thái/version mới, kiểm tra bất biến và quyết định retry có cập nhật điều kiện hay trả conflict.
8. Driver có thể phát lại lệnh tăng counter sau timeout, gây tăng hai lần. Không đánh dấu idempotent sai thực tế.
9. Có thể nhiều email nếu callback được retry. Đưa side effect ra khỏi callback; khi cần đảm bảo không mất/lặp sự kiện, dùng outbox và consumer idempotent.
10. Xác định chủ sở hữu retry, tổng physical attempts, deadline thực tế, lỗi được phân loại, driver retry metrics, pool wait, concurrency, backoff/jitter và circuit breaker.
11. Giữ operationId ổn định, dùng uniqueness/transaction/conditional write tại nguồn dữ liệu chính và truy vấn kết quả của **op-42** khi có unknown outcome; không tạo ID mới mỗi retry.
12. Chưa kiểm chứng maxAttempts, deadline, jitter bounds, phân loại lỗi, ngắt thread, retry nhiều tầng, unknown commit, idempotency và tải đồng thời/failover.

## Ghi nhớ

**Retry chỉ đúng khi lỗi có thể phục hồi, thao tác an toàn để lặp và vẫn còn ngân sách.** Cấu hình nên có **số attempt tối đa**, **timeout từng attempt**, **deadline tổng**, **exponential backoff có trần** và **jitter** để phân tán tải. MongoDB, Redis, Cassandra và Neo4j có các cơ chế retry/lỗi khác nhau; hãy dùng hiểu biết về driver, transaction và tính idempotent thay vì bắt mọi exception rồi chạy lại. Khi phản hồi ghi bị mất, cần coi kết quả là **chưa rõ**, dùng operationId và đối soát, không suy ra server chưa ghi. Cuối cùng, retry phải phối hợp với concurrency limit, circuit breaker, metric và kiểm thử lỗi mạng thực để hệ thống phục hồi mà không tạo bão truy vấn.
