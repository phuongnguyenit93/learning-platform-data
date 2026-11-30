# Xử lý timeout, retry và ghi lặp bằng kịch bản lỗi có thể tái hiện

Một thao tác ghi bị timeout không cho biết chắc cơ sở dữ liệu đã ghi hay chưa. Máy chủ có thể chưa nhận yêu cầu, đang xử lý, đã commit nhưng chưa gửi phản hồi, hoặc đã gửi phản hồi mà kết nối phía gọi bị ngắt. Nếu ứng dụng Java coi tất cả các trường hợp này là “chưa ghi” rồi gửi một yêu cầu mới, retry có thể trở thành nguyên nhân tạo đơn trùng, trừ tồn kho hai lần hoặc tăng bộ đếm sai.

Bài thực hành sử dụng nghiệp vụ giữ hàng để phân tích ba vấn đề riêng: giới hạn thời gian chờ, quyết định thử lại và bảo vệ tác dụng nghiệp vụ khi yêu cầu lặp. Các ví dụ liên hệ với MongoDB, Redis, Cassandra và Neo4j, nhưng không giả định rằng bốn kho có cùng ngữ nghĩa giao dịch hoặc retry.

Mục tiêu là tạo được lỗi có vị trí và lịch chạy rõ ràng, ghi nhận trạng thái trước/sau, rồi chứng minh bất biến vẫn đúng. Không chỉ kiểm tra cuối cùng API trả thành công; phải đếm số lần tác dụng nghiệp vụ thực sự được áp dụng.

## 1. Phạm vi nghiệp vụ và bất biến cần bảo vệ

Ứng dụng Java nhận yêu cầu giữ hai sản phẩm từ tồn kho ban đầu bằng 10. Trong phiên bản đơn giản của bài, một yêu cầu chỉ giữ một loại sản phẩm. Hệ thống trả một receipt chứa định danh kết quả đã lưu.

Mỗi yêu cầu có:

```text
tenantId: phạm vi đơn vị kinh doanh
customerId: người thực hiện
operationId: định danh ổn định của một ý định nghiệp vụ
productId: sản phẩm cần giữ
quantity: số lượng
```

`operationId` được tạo một lần khi bắt đầu thao tác và dùng lại trong mọi lần thử của chính thao tác đó. Mỗi lần gửi có thể có `attemptId` khác nhau để quan sát. Người dùng chủ động đặt thêm một đơn là một ý định mới và cần operation ID mới.

Các bất biến:

1. Một operation hợp lệ chỉ làm giảm tồn kho một lần.
2. Gửi lại cùng operation ID và cùng nội dung phải trả kết quả đã lưu hoặc kết quả tương đương đã được định nghĩa.
3. Cùng operation ID nhưng khác nội dung phải bị từ chối.
4. Tồn kho không âm; kiểm tra số lượng và giảm tồn kho phải nằm trong cùng ranh giới nguyên tử cần thiết.
5. Ghi dấu chống trùng, tác dụng nghiệp vụ và kết quả trả lại phải được phối hợp để không có khoảng trống lỗi.
6. Retry phải dừng theo ngân sách; hết thời gian phía gọi không có nghĩa tác dụng phía máy chủ đã được hủy.

Nếu dùng nhiều sản phẩm mỗi yêu cầu, nhiều kho hàng hoặc gọi thanh toán bên ngoài, ranh giới nghiệp vụ phức tạp hơn. Không mở rộng bảo đảm của ví dụ một sản phẩm sang những trường hợp đó mà không thiết kế thêm.

## 2. Phân biệt lỗi chắc chắn chưa áp dụng với kết quả chưa rõ

Một cách mô hình hóa kết quả:

| Nhóm | Điều đã biết | Hành động có thể cân nhắc |
|---|---|---|
| Thành công đã xác nhận | Có kết quả theo mức xác nhận ghi đã cấu hình | Trả kết quả; lưu receipt để tra lại |
| Từ chối nghiệp vụ | Đầu vào hoặc trạng thái không cho phép thao tác | Trả lỗi nghiệp vụ; không retry tự động cùng đầu vào |
| Chắc chắn chưa gửi/chưa áp dụng | Có bằng chứng ở đúng tầng rằng thao tác chưa đến điểm có tác dụng | Có thể retry trong ngân sách nếu lỗi tạm thời |
| Kết quả chưa rõ | Có thể đã áp dụng nhưng phía gọi không biết | Tra kết quả theo operation ID hoặc gửi lại cùng khóa chống trùng |

Các nhóm này phải dựa trên thông tin của driver, protocol và vị trí lỗi. Không suy ra từ một tên exception chung rằng thao tác chắc chắn chưa ghi. Ví dụ, timeout chờ kết nối từ pool trước khi gửi thường khác timeout khi đang chờ phản hồi một lệnh đã gửi. Khi thiếu bằng chứng, xử lý ghi theo hướng có thể đã áp dụng.

Một lần đọc cũng có thể tốn tài nguyên dù phía gọi đã timeout, nhưng thường không tạo tác dụng ghi nghiệp vụ. Ngược lại, một thao tác có tên “đọc” nhưng tự tăng số lượt xem hoặc gia hạn TTL đã có tác dụng phụ và cần được phân tích như ghi.

### Timeout không phải thông điệp rollback

```mermaid
sequenceDiagram
    participant C as Ứng dụng gọi
    participant A as Dịch vụ Java
    participant D as Kho dữ liệu
    C->>A: Giữ hàng, operationId = op-1
    A->>D: Ghi nghiệp vụ và kết quả chống trùng
    D-->>A: Commit thành công
    Note over A,C: Phản hồi bị mất hoặc trễ quá deadline
    C->>A: Gửi lại op-1, cùng nội dung
    A->>D: Tra kết quả hoặc áp dụng có chống trùng
    D-->>A: Receipt đã có, không trừ tồn kho lần hai
    A-->>C: Cùng kết quả nghiệp vụ
```

Một API trả lỗi timeout cần làm rõ kết quả chưa biết, thay vì khẳng định “đã hủy đơn” khi chưa có bằng chứng. Nếu hệ thống có bản ghi operation bền vững, có thể cung cấp endpoint tra trạng thái. Chỉ trả trạng thái “đã tiếp nhận để xử lý” khi thực sự có cơ chế tiếp nhận và theo dõi bền vững tương ứng.

## 3. Chống ghi lặp là hợp đồng nghiệp vụ

Idempotency không có nghĩa request chỉ được chạy một lần. Nó có nghĩa việc nhận lại cùng một ý định không tạo thêm tác dụng ngoài hợp đồng.

Một bảng hoặc collection chống trùng có thể giữ:

```text
Khóa: (tenantId, customerId, operationId)
Nội dung đã chuẩn hóa hoặc fingerprint
Trạng thái nghiệp vụ
Định danh kết quả
Receipt đã lưu hoặc dữ kiện đủ để tạo lại receipt
Phiên bản và thời điểm cần thiết cho phục hồi
```

Tenant và customer phải lấy từ ngữ cảnh xác thực có thẩm quyền. Không để một operation ID do người dùng chọn truy cập kết quả của người khác. Nếu API sử dụng UUID ngẫu nhiên toàn cục, vẫn cần kiểm tra chủ sở hữu khi tra kết quả.

Fingerprint cần bao gồm những trường làm thay đổi ý nghĩa nghiệp vụ: sản phẩm, số lượng, phiên bản giá được chấp nhận, địa điểm tồn kho nếu có. Chuẩn hóa kiểu dữ liệu và thứ tự trước khi băm; không so trực tiếp chuỗi JSON tùy ý có thể đổi thứ tự trường.

### Hai khoảng trống lỗi thường gặp

**Đánh dấu trước rồi ghi sau:**

```text
SETNX operationId
trừ tồn kho
```

Nếu tiến trình dừng giữa hai bước, lần gửi lại bị xem là đã xử lý trong khi tồn kho chưa thay đổi. Dấu `operationId` đơn lẻ không chứng minh nghiệp vụ đã hoàn tất.

**Ghi nghiệp vụ trước rồi lưu kết quả sau:**

```text
trừ tồn kho
lưu operationId và receipt
```

Nếu dừng ở giữa, lần gửi lại không thấy receipt và trừ tồn kho lần nữa. Cần giao dịch, thao tác nguyên tử hoặc một state machine có cơ chế phục hồi phù hợp với kho được chọn.

TTL của bản ghi chống trùng là một phần hợp đồng. Nếu xóa nó trong khi client vẫn được phép thử lại, một request cũ có thể được áp dụng như mới. Thời gian giữ receipt phải phù hợp thời hạn retry, hàng chờ, thao tác đối soát và vòng đời nghiệp vụ.

## 4. Chính sách retry phải nằm trong ngân sách chung

Retry chỉ nên bắt đầu khi đồng thời thỏa các điều kiện:

- Lỗi được phân loại là có thể phục hồi hoặc kết quả chưa rõ có cơ chế chống trùng.
- Còn thời gian trong deadline tổng.
- Chưa vượt số lần thử tối đa, tính cả lần đầu.
- Tác vụ không bị hủy theo yêu cầu và luồng không bị interrupt cần tôn trọng.
- Hệ thống đích còn trong chính sách cho phép nhận thêm tải.

Sử dụng đồng hồ đơn điệu như `System.nanoTime()` để đo khoảng thời gian trong tiến trình. Không tính deadline bằng đồng hồ lịch có thể bị điều chỉnh. Trước mỗi lần gọi, tính lại thời gian còn lại và truyền giới hạn phù hợp cho lớp bên dưới nếu driver hỗ trợ.

```text
ngân sách request
  = chờ tài nguyên
  + các lần gọi driver
  + thời gian backoff
  + xử lý kết quả và dự phòng
```

Nếu driver tự retry ba lần, service retry ba lần và client HTTP retry ba lần, số lần gửi xuống có thể tăng mạnh. Không để mỗi tầng có một ngân sách độc lập mà không xét deadline tổng. Một retry đã có ở driver có thể đủ cho lỗi transport được hỗ trợ; retry nghiệp vụ vẫn cần cho ý định ổn định qua nhiều request.

Dùng backoff có trần và jitter trong vận hành để tránh nhiều request cùng thử lại theo nhịp giống nhau. Trong phòng thực hành có thể cố định lịch backoff để tái hiện lỗi. Phải ghi rõ đây là lịch thử nghiệm, không phải khuyến nghị bỏ jitter cho hệ thống thật.

Không retry tự động lỗi xác thực, dữ liệu sai, thiếu tồn kho đã được xác nhận, hoặc xung đột operation ID khác nội dung. Việc tiếp tục lặp cùng đầu vào thường chỉ tăng tải. Với interrupt, giữ đúng tín hiệu ngắt; không bắt mọi `Exception` rồi ngủ và thử tiếp.

## 5. Mô phỏng Java có lịch lỗi xác định

Mô phỏng sau chạy độc lập với JDK 17 trở lên. Nó có đồng hồ ảo, kho lưu trong bộ nhớ và hai điểm chèn lỗi. Mục đích là kiểm tra hợp đồng retry mà không phụ thuộc may rủi của mạng.

- `BEFORE_WRITE`: thao tác chưa đi vào phần ghi; biết chắc chưa áp dụng.
- `AFTER_COMMIT`: phần ghi nguyên tử đã hoàn thành nhưng kết quả bị che khỏi phía gọi.
- Kho mô phỏng giữ tác dụng nghiệp vụ và receipt trong cùng phương thức `synchronized`.

Kho này không bền vững qua lần tắt tiến trình và không mô phỏng replica, failover, driver hoặc giao dịch phân tán. Kết quả của nó chỉ chứng minh logic trong mô hình đã định nghĩa. Phần sau chuyển cùng các kịch bản sang kiểm tra với cơ sở dữ liệu thật.

Lưu mã thành `RetryLab.java` trong thư mục thực hành của bạn:

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

public class RetryLab {
    record Request(String tenantId, String customerId, String operationId,
                   String productId, int quantity) {}
    record Key(String tenantId, String customerId, String operationId) {}
    record Receipt(String orderId, int quantity) {}
    record Stored(Request request, Receipt receipt) {}

    enum Fault { NONE, BEFORE_WRITE, AFTER_COMMIT }

    static final class BeforeWrite extends RuntimeException {
        BeforeWrite(String message) { super(message); }
    }

    static final class OutcomeUnknown extends RuntimeException {
        OutcomeUnknown(String message) { super(message); }
    }

    static final class Rejected extends RuntimeException {
        Rejected(String message) { super(message); }
    }

    static final class RetryStopped extends RuntimeException {
        final boolean mayHaveApplied;
        RetryStopped(boolean mayHaveApplied, String message) {
            super(message);
            this.mayHaveApplied = mayHaveApplied;
        }
    }

    static final class VirtualClock {
        long millis;
        long now() { return millis; }
        void advance(long delta) {
            if (delta < 0) throw new IllegalArgumentException("negative time");
            millis += delta;
        }
    }

    static Key key(Request r) {
        return new Key(r.tenantId(), r.customerId(), r.operationId());
    }

    static final class Store {
        private final Map<Key, Stored> operations = new HashMap<>();
        private int available = 10;
        private int effects;

        synchronized Receipt place(Request r) {
            if (r.quantity() <= 0 || !r.productId().equals("p-1")) {
                throw new Rejected("invalid product or quantity");
            }
            Stored old = operations.get(key(r));
            if (old != null) {
                if (!old.request().equals(r)) {
                    throw new Rejected("operationId reused with another payload");
                }
                return old.receipt();
            }
            if (available < r.quantity()) {
                throw new Rejected("not enough stock");
            }
            available -= r.quantity();
            effects++;
            Receipt receipt = new Receipt("order-" + effects, r.quantity());
            operations.put(key(r), new Stored(r, receipt));
            return receipt;
        }

        synchronized Receipt lookup(Request r) {
            Stored stored = operations.get(key(r));
            return stored == null ? null : stored.receipt();
        }

        synchronized int available() { return available; }
        synchronized int effects() { return effects; }
    }

    static final class Adapter {
        private final Store store;
        private final VirtualClock clock;
        private final ArrayDeque<Fault> faults;
        int calls;

        Adapter(Store store, VirtualClock clock, Fault... plan) {
            this.store = store;
            this.clock = clock;
            this.faults = new ArrayDeque<>(Arrays.asList(plan));
        }

        Receipt call(Request request, long remainingMillis) {
            calls++;
            // Trong mô hình này, chưa gửi nếu không đủ 10 ms ngân sách.
            if (remainingMillis < 10) {
                clock.advance(Math.max(0, remainingMillis));
                throw new BeforeWrite("deadline before dispatch");
            }
            clock.advance(10);
            Fault fault = faults.isEmpty() ? Fault.NONE : faults.removeFirst();
            if (fault == Fault.BEFORE_WRITE) {
                throw new BeforeWrite("injected before write");
            }
            Receipt result = store.place(request);
            if (fault == Fault.AFTER_COMMIT) {
                throw new OutcomeUnknown("reply hidden after commit");
            }
            return result;
        }
    }

    static Receipt execute(Request request, Adapter adapter, VirtualClock clock,
                           int maxAttempts, long budgetMillis) {
        if (maxAttempts < 1 || budgetMillis < 1) {
            throw new IllegalArgumentException("invalid retry policy");
        }
        long deadline = clock.now() + budgetMillis;
        boolean sawUnknown = false;
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline - clock.now();
            if (remaining <= 0) {
                throw new RetryStopped(sawUnknown, "deadline exhausted");
            }
            try {
                return adapter.call(request, remaining);
            } catch (BeforeWrite | OutcomeUnknown failure) {
                sawUnknown |= failure instanceof OutcomeUnknown;
                if (attempt == maxAttempts) {
                    throw new RetryStopped(sawUnknown, "attempt limit reached");
                }
                // Lịch cố định cho thử nghiệm; production cần chính sách jitter.
                long delay = 10L << Math.min(attempt - 1, 6);
                if (delay >= deadline - clock.now()) {
                    throw new RetryStopped(sawUnknown, "no budget for backoff");
                }
                clock.advance(delay);
            }
        }
        throw new AssertionError("unreachable");
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static Request request(String operationId, int quantity) {
        return new Request("shop-a", "c-1", operationId, "p-1", quantity);
    }

    public static void main(String[] args) {
        Store a = new Store();
        VirtualClock ca = new VirtualClock();
        Adapter aa = new Adapter(a, ca, Fault.BEFORE_WRITE, Fault.NONE);
        execute(request("op-before", 2), aa, ca, 3, 100);
        check(aa.calls == 2 && a.effects() == 1 && a.available() == 8,
              "before-write retry invariant");
        System.out.println("PASS before-write");

        Store b = new Store();
        VirtualClock cb = new VirtualClock();
        Request rb = request("op-unknown", 2);
        Adapter ab = new Adapter(b, cb, Fault.AFTER_COMMIT, Fault.NONE);
        Receipt receipt = execute(rb, ab, cb, 3, 100);
        check(ab.calls == 2 && b.effects() == 1 && b.available() == 8,
              "unknown-outcome duplicate effect");
        check(receipt.equals(b.lookup(rb)), "receipt must be stable");
        System.out.println("PASS after-commit");

        Adapter conflict = new Adapter(b, cb, Fault.NONE);
        try {
            execute(request("op-unknown", 3), conflict, cb, 3, 100);
            throw new AssertionError("expected payload conflict");
        } catch (Rejected expected) {
            check(conflict.calls == 1 && b.effects() == 1 && b.available() == 8,
                  "permanent error must not be retried");
        }
        System.out.println("PASS payload-conflict");

        Store c = new Store();
        VirtualClock cc = new VirtualClock();
        Request rc = request("op-exhausted", 2);
        Adapter ac = new Adapter(c, cc, Fault.AFTER_COMMIT, Fault.BEFORE_WRITE);
        try {
            execute(rc, ac, cc, 2, 100);
            throw new AssertionError("expected retry stop");
        } catch (RetryStopped stopped) {
            check(stopped.mayHaveApplied, "unknown must remain unknown");
            check(c.effects() == 1 && c.lookup(rc) != null,
                  "committed result must remain queryable");
        }
        System.out.println("PASS exhausted-unknown");

        Store d = new Store();
        VirtualClock cd = new VirtualClock();
        Adapter ad = new Adapter(d, cd, Fault.BEFORE_WRITE, Fault.BEFORE_WRITE);
        try {
            execute(request("op-budget", 2), ad, cd, 5, 25);
            throw new AssertionError("expected budget stop");
        } catch (RetryStopped stopped) {
            check(!stopped.mayHaveApplied && d.effects() == 0,
                  "known non-application must remain unchanged");
            check(ad.calls == 2 && cd.now() == 25, "virtual budget exceeded");
        }
        System.out.println("PASS deadline-budget");
    }
}
```

Có thể biên dịch và chạy bằng PowerShell:

```powershell
javac .\RetryLab.java
if ($LASTEXITCODE -eq 0) { java RetryLab }
```

Các dòng kết quả kỳ vọng:

```text
PASS before-write
PASS after-commit
PASS payload-conflict
PASS exhausted-unknown
PASS deadline-budget
```

### Điều cần quan sát trong mô hình

Ở kịch bản `after-commit`, số lần gọi adapter là hai nhưng số tác dụng nghiệp vụ là một. Kho trả cùng receipt từ bản ghi chống trùng. Tăng số lần gọi không đồng nghĩa tăng số đơn.

Ở kịch bản `exhausted-unknown`, lần thử sau chắc chắn chưa ghi không xóa đi sự không chắc chắn của lần thử trước. Cờ `mayHaveApplied` được giữ lại. Không kết luận thao tác thất bại hoàn toàn chỉ dựa trên lỗi cuối cùng.

Đồng hồ ảo không ngủ thật. Giới hạn 10 ms mỗi lần gọi là một quy tắc của mô hình, không mô phỏng việc driver có thể dừng tác vụ ở máy chủ. Khi tích hợp thật, deadline và cơ chế hủy có ngữ nghĩa riêng; không giả định đóng future hoặc socket sẽ rollback giao dịch đã bắt đầu.

## 6. Chuyển từ mô phỏng sang cơ sở dữ liệu thật

Tạo adapter thật với cùng hợp đồng nghiệp vụ, rồi đặt các điểm chèn lỗi bên ngoài phần ghi nguyên tử. Một điểm quan trọng là sau khi driver báo giao dịch thành công nhưng trước khi service trả response:

```text
receipt = ghi_nghiệp_vụ_và_kết_quả_chống_trùng_trong_cùng_giao_dịch()

nếu faultPlan yêu cầu AFTER_COMMIT_BEFORE_REPLY:
    che receipt hoặc phát lỗi mô phỏng một lần cho đúng operationId

trả receipt
```

Đây là lỗi mô phỏng ở ranh giới dịch vụ, không phải một exception timeout thật do MongoDB hoặc driver phát ra. Nó tái hiện chính xác trạng thái cần kiểm tra: dữ liệu đã commit nhưng phía gọi không có receipt.

Phải để hook sau callback và sau khi API giao dịch đã trả thành công. Nếu ném lỗi bên trong callback trước commit, giao dịch có thể bị abort; khi đó bạn đang kiểm tra một tình huống khác. Nếu callback có thể được driver chạy lại, bộ đếm hook phải nằm ở phạm vi phù hợp để không chèn lỗi ngoài kế hoạch.

Mỗi fault plan cần xác định:

- Operation ID được áp dụng và tầng chèn lỗi.
- Điểm chèn: trước gửi, trước commit, sau commit hay trước trả HTTP.
- Số lần kích hoạt, thường là đúng một lần cho kịch bản đơn.
- Thời điểm mở/chặn và thời hạn tự giải phóng.
- Mã lỗi hoặc hành vi phía gọi được quan sát.
- Cách dọn fixture và tắt hook sau bài thử.

Chỉ bật hook trong môi trường thực hành có cấu hình riêng. Ghi rõ hook không dùng để chứng minh ngữ nghĩa một lỗi transport cụ thể. Muốn kiểm tra failover hoặc timeout của driver thật, cần thêm bài thử mạng/cụm và thu thập lỗi thực tế từ đúng phiên bản đang dùng.

## 7. Các kịch bản lỗi có thể lặp lại trên adapter thật

Chuẩn bị fixture độc lập cho từng ca: tồn kho 10, chưa có operation cần thử, một tenant và một khách hàng được phép thao tác. Không để ca trước làm thay đổi kết quả ca sau. Dùng operation ID có tiền tố theo mã ca để đối chiếu log và dữ liệu.

### 7.1. Lỗi trước khi gửi

Lịch chạy:

1. Lần đầu gặp hook `BEFORE_DISPATCH` và trả lỗi tạm thời được phân loại chắc chắn chưa gửi.
2. Lần hai không chèn lỗi, dùng đúng operation ID và nội dung cũ.
3. Chờ adapter hoàn tất trong ngân sách.

Kỳ vọng: số lần thử là hai, số operation thành công là một, tồn kho cuối bằng 8. Log phải cho thấy lần đầu chưa gọi driver ghi. Không dùng một timeout mạng ở vị trí không rõ để giả vờ chứng minh tình huống “chưa gửi”.

### 7.2. Commit thành công nhưng phía gọi không nhận kết quả

Lịch chạy:

1. Service tạo kết quả giữ hàng trong giao dịch.
2. Sau khi API giao dịch trả thành công, hook một lần che phản hồi.
3. Phía gọi hết thời gian hoặc nhận lỗi mô phỏng và gửi lại cùng operation ID.
4. Service tra kết quả hoặc thực hiện đường ghi có chống trùng.

Kỳ vọng: cùng receipt được trả lại, tồn kho bằng 8, không có lần giữ hàng thứ hai. Bằng chứng commit của lần đầu lấy từ fixture hoặc nguồn có thẩm quyền, không chỉ từ log “bắt đầu ghi”.

### 7.3. Hai request đồng thời cùng operation ID

Dùng `CountDownLatch`, barrier hoặc bộ điều phối kiểm thử để hai request bắt đầu có kiểm soát, thay vì hy vọng hai lệnh `sleep` sẽ tạo đúng cuộc đua.

1. Chuẩn bị hai connection/session phù hợp, không chia sẻ một transaction object giữa các luồng.
2. Cả A và B gửi cùng operation ID và cùng payload.
3. Căn chỉnh điểm bắt đầu trước ranh giới giao dịch.
4. Cho cả hai hoàn tất hoặc đi qua đường retry đã định.

Kỳ vọng: một tác dụng nghiệp vụ, hai bên cuối cùng nhận cùng kết quả hoặc một bên nhận trạng thái tạm thời có thể tra lại. Lỗi unique/constraint của bên thua cuộc phải được xử lý theo hợp đồng, không lách bằng operation ID mới.

### 7.4. Request cũ tiếp tục chạy sau khi phía gọi timeout

Lịch chạy có kiểm soát:

1. A bắt đầu giao dịch và đến hook một lần `BEFORE_COMMIT`, thông báo đã tới barrier.
2. Bộ điều phối cho phía gọi của A hết deadline mà không giả định server đã hủy công việc.
3. B gửi lại cùng operation ID bằng một request độc lập.
4. Sau khi xác nhận B đã bắt đầu, bộ điều phối mở barrier của A.
5. Chờ cả tác vụ server kết thúc với thời hạn hữu hạn, rồi đối soát nguồn.

Không đợi B hoàn tất rồi mới mở A, vì khóa hoặc ràng buộc giao dịch có thể làm B phải chờ A. Hook phải có cơ chế tự giải phóng và dọn trong `finally` để ca thử không treo khi assertion thất bại. Nếu callback được driver chạy lại, hook một lần không được vô tình khóa tiếp lần chạy lại.

Kỳ vọng cuối: một operation, một tác dụng, tồn kho bằng 8. Không cần đoán request nào “thắng”; cần chứng minh trạng thái cuối đúng trong các lịch chạy đã thử.

### 7.5. Cùng khóa nhưng payload khác

Sau khi giữ hai sản phẩm thành công, gửi cùng operation ID với số lượng ba.

Kỳ vọng: lỗi xung đột nội dung, không retry tự động, tồn kho vẫn bằng 8 và receipt cũ không đổi. Kiểm tra thêm trường hợp đổi product ID hoặc phiên bản giá nếu hợp đồng có các trường này. Khóa chống trùng phải giữ nguyên phạm vi; không được xây nó theo cách đổi payload sẽ vô tình tạo một khóa mới.

### 7.6. Hai operation khác nhau tranh phần tồn kho cuối

Tồn kho 10; A và B có operation ID khác nhau, mỗi bên giữ 7. Căn chỉnh để chúng cạnh tranh.

Kỳ vọng: tối đa một operation thành công, tồn kho không âm và operation còn lại có kết quả nghiệp vụ xác định hoặc trạng thái cần tra lại theo đường lỗi đã chèn. Bài thử này kiểm tra nguyên tử của bất biến tồn kho, không chỉ cơ chế chống trùng.

### 7.7. Vượt ngân sách và thay đổi topology

Tạo một chuỗi lỗi tạm thời dài hơn giới hạn retry. Kiểm tra thời gian phía gọi, số lần gửi thực tế và trạng thái tác vụ còn chạy sau deadline. Sau đó, trong môi trường cụm thực hành, thử lỗi kết nối hoặc failover và ghi lại exception/nhãn lỗi thật của driver.

Một proxy mạng có thể giúp gây mất kết nối, trì hoãn hoặc chặn phản hồi. Tuy nhiên, đứt kết nối ở một thời điểm ước lượng không tự xác định thao tác đã commit hay chưa. Đối chiếu trạng thái nguồn theo operation ID và mức nhất quán đã chọn. Không suy ngược ngữ nghĩa commit chỉ từ việc proxy báo đã ngắt socket.

## 8. Áp dụng với MongoDB, Redis, Cassandra và Neo4j

### 8.1. MongoDB: phân biệt retryable write và chống trùng nghiệp vụ

Với bài giữ hàng, một phương án là dùng giao dịch chứa:

- Bản ghi operation với ràng buộc unique trên tenant, customer và operation ID.
- Cập nhật tồn kho có điều kiện `available >= quantity`.
- Đơn/receipt và dữ kiện phục hồi cần thiết.
- Outbox nếu cần phát sự kiện nghiệp vụ.

Khi có operation đã commit, kiểm tra fingerprint và trả kết quả đã lưu. Khi hai giao dịch cạnh tranh, ràng buộc unique cùng điều kiện tồn kho bảo vệ dữ liệu; xử lý bên bị abort theo loại lỗi và ngân sách.

MongoDB Java Driver có cơ chế retry cho các thao tác được hỗ trợ và API giao dịch có xử lý theo nhãn lỗi. Điều này không thay thế operation ID ở cấp nghiệp vụ, vì yêu cầu HTTP gửi lại có thể tạo một lệnh hoặc một session mới ngoài phạm vi retry của driver.

Callback giao dịch có thể được thực thi lại. Không gọi thanh toán, gửi email hoặc phát thông điệp ra dịch vụ bên ngoài trong callback. Lưu outbox trong giao dịch rồi để thành phần riêng phát với cơ chế chống trùng phía nhận.

Kết quả commit chưa rõ có thể cần thử lại commit của cùng giao dịch theo cơ chế driver, không tự khởi tạo một nghiệp vụ mới. Chọn read concern, write concern, topology và cấu hình đọc phù hợp; tra kết quả trên một bản sao cũ có thể làm ứng dụng tưởng operation chưa tồn tại. Khi sharding, đánh giá khả năng thực thi ràng buộc unique cùng shard key và phạm vi giao dịch.

### 8.2. Redis: nguyên tử thực thi khác với độ bền khi lỗi

Các lệnh như `INCRBY` hoặc thao tác giảm tồn kho không tự idempotent. Nếu lệnh đã chạy nhưng phản hồi bị mất, gửi lại có thể tiếp tục thay đổi giá trị.

Có thể phối hợp dấu chống trùng và tác dụng bằng Lua script hoặc Redis Function trong phạm vi nguyên tử được hỗ trợ. Khi dùng Redis Cluster, các khóa của một thao tác nhiều khóa phải đáp ứng quy tắc cùng hash slot tương ứng. Thiết kế key phải giữ đúng phạm vi operation ID, kể cả khi payload đổi sản phẩm; không đặt dấu chống trùng ở một khóa mới chỉ vì product ID thay đổi.

Pipelining chỉ giảm số lượt mạng; nó không làm chuỗi lệnh trở thành một giao dịch nghiệp vụ. `MULTI/EXEC` cũng không cung cấp rollback cho mọi lỗi lệnh theo cách một hệ quản trị giao dịch truyền thống có thể khiến người dùng mong đợi. Lua có tính nguyên tử trong thực thi, nhưng lỗi runtime sau một phần lệnh đã ghi không tự hoàn tác các ghi trước đó. Kiểm tra đầu vào, kiểu dữ liệu và thứ tự thay đổi là một phần thiết kế.

Sau timeout của script hoặc `EXEC`, kết quả vẫn có thể chưa rõ. Lần gửi lại phải nhận ra operation cũ. Eviction, TTL và failover có thể làm mất dấu chống trùng hoặc dữ liệu đã xác nhận theo cấu hình cụ thể; kiểm chứng chính sách persistence và replication cần thiết trước khi dùng Redis làm nguồn có thẩm quyền.

Nếu bất biến phải tồn tại qua vòng đời lưu trữ dài hơn cache, giữ nó ở nguồn nghiệp vụ phù hợp. Không dùng một khóa Redis có thể bị đẩy khỏi bộ nhớ làm bằng chứng duy nhất rằng thanh toán hoặc giữ hàng đã hoàn tất.

### 8.3. Cassandra: timeout không suy ra chưa có replica nào ghi

Một write timeout hoặc lỗi chưa đạt consistency level không có nghĩa mọi replica đều chưa ghi. Gửi lại một thao tác không idempotent có thể gây tác dụng thêm; cấu hình nhất quán cao hơn không tự tạo khóa chống trùng nghiệp vụ.

Cờ idempotent của statement trong Java driver là thông tin cho cơ chế retry/speculative execution, không biến phép toán không an toàn thành an toàn. Trước khi bật, đánh giá toàn bộ ngữ nghĩa: bộ đếm, append, timestamp, TTL, điều kiện và kết quả quan sát.

Một phép gán cùng giá trị có vẻ lặp an toàn vẫn có thể làm lùi trạng thái nếu một sự kiện cũ đến sau sự kiện mới. Bản chiếu trạng thái cần thứ tự phiên bản hoặc conditional update thích hợp. Không dùng counter tăng/giảm như thể có thể phát lại tùy ý.

Với LWT như `INSERT ... IF NOT EXISTS`, kết quả `not applied` sau một lần timeout có thể là do lần trước đã áp dụng. Cần đọc bản ghi có thẩm quyền theo cấu hình phù hợp, so fingerprint và kết quả, rồi quyết định. Một điều kiện không còn đúng không tự chứng minh thao tác ban đầu thất bại.

Cassandra không cung cấp một giao dịch nghiệp vụ tổng quát cho mọi tập partition. Không tách tồn kho và operation record sang các partition độc lập rồi giả định batch sẽ bảo vệ bất biến giống giao dịch nhiều document trong MongoDB. Chọn mô hình có phạm vi nguyên tử/điều kiện phù hợp hoặc dùng một dịch vụ nguồn chịu trách nhiệm cho nghiệp vụ ấy.

### 8.4. Neo4j: managed transaction có thể chạy lại callback

Neo4j Java Driver có API giao dịch được quản lý và chính sách retry cho lỗi được hỗ trợ. Callback cần an toàn khi chạy lại và giới hạn trong ngân sách phù hợp.

Với tác dụng graph như tạo một quan hệ nghiệp vụ, có thể lưu operation node có khóa unique, fingerprint và receipt cùng thay đổi graph trong một giao dịch. Ràng buộc định danh và quy tắc kiểm tra operation cũ phải được thiết kế, không chỉ thêm `MERGE` rồi coi mọi cuộc đua đã được giải quyết.

`MERGE` khớp theo pattern đã khai báo. Nếu pattern chứa thuộc tính biến đổi như thời điểm hiện tại hoặc một ID sinh mới mỗi lần thử, nó có thể không nhận ra ý định cũ. Một ràng buộc unique trên định danh ổn định giúp phát hiện xung đột mà ứng dụng phải xử lý đúng.

Không gửi email hoặc gọi HTTP từ callback có thể chạy lại. Khi receipt đã commit nhưng response mất, lần gửi lại dùng cùng operation ID phải tra được kết quả graph đã lưu. Bài thử phải xác minh số node/quan hệ nghiệp vụ đúng, không chỉ transaction cuối trả thành công.

### Bảng so sánh ranh giới bảo đảm

| Kho | Cơ chế có thể dùng | Điều cơ chế đó không tự bảo đảm |
|---|---|---|
| MongoDB | Unique constraint, conditional update, transaction, retry của driver | Chống trùng mọi HTTP request hoặc tác dụng ngoài giao dịch |
| Redis | Lệnh nguyên tử, script/function, transaction theo ngữ nghĩa Redis | Rollback mọi lỗi script, độ bền bất kể cấu hình, chống trùng sau mất khóa |
| Cassandra | Mô hình theo partition, consistency level, LWT, chính sách driver | Giao dịch nghiệp vụ tổng quát xuyên partition hoặc retry an toàn cho mọi statement |
| Neo4j | Constraint, graph transaction, managed transaction | Callback ngoài DB chạy một lần hoặc `MERGE` tự nhận diện mọi ý định nghiệp vụ |

## 9. Quan sát để phân biệt lần thử với tác dụng nghiệp vụ

Mỗi lần gọi nên có các trường quan sát sau, với chính sách che dữ liệu phù hợp:

```text
operationId hoặc dạng nhận diện an toàn của nó
attemptId và số thứ tự lần thử
tenant hoặc phạm vi được phép ghi log
loại thao tác và tên kho
pha lỗi: admission / dispatch / execute / commit / reply
phân loại: rejected / not-applied / unknown / confirmed
thời gian còn lại trong deadline
kết quả retry: scheduled / stopped / resolved
mã lỗi hoặc nhãn lỗi driver cần thiết
receipt ID khi đã xác nhận
```

Không ghi toàn bộ payload, thông tin xác thực hay dữ liệu cá nhân vào log để tiện đối soát. Fingerprint cũng cần được quản lý theo tính nhạy cảm và không được dùng thay cơ chế phân quyền.

Đo ít nhất:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Lần thử trên một operation | Retry có đang khuếch đại tải? |
| Operation thành công so với tác dụng được áp dụng | Có ghi lặp hay không? |
| Số kết quả unknown và thời gian giải quyết | Mất bao lâu để người gọi biết trạng thái thật? |
| Retry theo pha lỗi và mã lỗi | Chính sách có đang thử lại lỗi cố định? |
| Thời gian chờ pool, driver và backoff | Ngân sách bị tiêu ở đâu? |
| Tác vụ còn chạy sau deadline phía gọi | Timeout có che một hàng chờ công việc tiếp tục chạy? |
| Số payload conflict và unique conflict | Có lỗi phía client hoặc cuộc đua chưa được xử lý? |

Một endpoint có tỉ lệ thành công cuối cao vẫn có thể đang ghi trùng hoặc làm tải DB tăng gấp nhiều lần. Cần đối chiếu nguồn: số operation, receipt, đơn và biến động tồn kho.

Trong fixture đơn giản không có giao dịch khác, bất biến kiểm tra là:

```text
tồn kho ban đầu
  = tồn kho còn lại
  + tổng số lượng giữ hàng đang có hiệu lực
```

Khi có hủy hoặc hết hạn, đưa trạng thái giữ hàng và các bước hoàn tương ứng vào phép đối soát. Không cộng cả một lần giữ đã hoàn với phần tồn kho đã trả lại rồi kết luận sai.

## 10. Trình tự thực hành và mẫu biên bản

### Bước 1: Chốt ranh giới retry

Vẽ các tầng có thể gửi lại: client HTTP, gateway, service, driver và consumer nếu có. Với từng tầng, ghi điều kiện retry, số lần thử tối đa, deadline và cách giữ operation ID.

Tắt các tầng retry không cần thiết trong lần chạy nền đầu tiên để thấy rõ hành vi. Sau đó bật lần lượt từng tầng và đo số lần gửi xuống. Không chấp nhận cấu hình chỉ có dòng “retry = 3” mà không biết số đó bao gồm lần đầu hay là ba lần sau lần đầu.

### Bước 2: Chạy mô hình và giải thích từng ca

Biên dịch mô phỏng Java, chạy các ca và đọc assertion. Thay một chi tiết để quan sát lỗi logic:

- Sinh operation ID mới ở mỗi lần retry: sau mất phản hồi, tác dụng có thể lặp.
- Bỏ kiểm tra payload conflict: cùng khóa có thể trả receipt của một ý định khác.
- Quên cờ unknown của lần thử trước: lỗi cuối chưa gửi có thể khiến ứng dụng báo sai rằng không có tác dụng nào xảy ra.
- Bỏ giới hạn deadline: retry có thể tiếp tục lâu hơn thời gian người gọi cho phép.

Các biến thể gây lỗi chỉ dùng trong fixture thử nghiệm, sau đó khôi phục hợp đồng trước khi chuyển sang adapter thật.

### Bước 3: Chạy cùng kịch bản trên một kho nguồn

Chọn MongoDB hoặc một kho có thiết kế phù hợp với bất biến đã chốt. Tạo ràng buộc, transaction/conditional update và receipt bền vững. Chạy các ca 7.1 đến 7.6 với fault plan cố định.

Nếu chọn Redis, Cassandra hoặc Neo4j, phải ghi rõ phạm vi bảo đảm thực tế của phương án. Không đổi yêu cầu nghiệp vụ giữa các lần đo rồi so sánh độ trễ như thể các kết quả tương đương.

### Bước 4: Đo tải khi có lỗi

Chạy tải nền vừa phải và chèn lỗi cho một phần operation theo một lịch đã ghi lại. Đo độ trễ cuối, số lần thử, lượng kết nối, queue và tác dụng nghiệp vụ. So sánh có/không có backoff, giới hạn đồng thời và jitter.

Với thử nghiệm ngẫu nhiên, lưu seed, phân bố lỗi và trace lịch chạy. Seed cố định không bảo đảm mọi lịch luồng đều giống nhau; những cuộc đua quan trọng vẫn nên có barrier hoặc hook xác định. Giữ timeout dọn ca thử hữu hạn để một lỗi không làm cả phiên thực hành treo.

### Bước 5: Thu thập biên bản có bằng chứng

Mẫu cho một ca:

```text
Mã ca:
Phiên bản Java / driver / máy chủ:
Topology và cấu hình xác nhận ghi/đọc:
Dữ liệu ban đầu:
Operation ID và fingerprint của fixture:
Fault plan, vị trí hook, số lần kích hoạt:
Lịch barrier hoặc seed nếu có:
Chính sách retry từng tầng:
Deadline tổng và timeout từng thao tác:
Số lần gửi HTTP / service / driver:
Kết quả phía gọi:
Trạng thái nguồn sau khi mọi tác vụ kết thúc:
Receipt, số tác dụng và tồn kho cuối:
Unknown đã được giải quyết bằng cách nào:
Kết luận PASS/FAIL theo bất biến:
```

Ghi rõ dữ liệu nào là kết quả đã chạy và dữ liệu nào là kỳ vọng. Mã và bảng trong tài liệu này là hướng dẫn thực hành, không thay cho biên bản chạy trên môi trường của người học.

## 11. Các kết luận dễ sai

**“Timeout nghĩa là thất bại, nên có thể tạo yêu cầu mới.”** Timeout chỉ mô tả việc phía gọi không có kết quả đúng hạn. Dùng cùng operation ID để tìm lại hoặc tiếp tục cùng ý định.

**“Bật retry của driver là có exactly-once cho nghiệp vụ.”** Driver chỉ có phạm vi hỗ trợ cụ thể. Một request gửi lại từ tầng khác, callback có tác dụng ngoài DB hoặc một lệnh không idempotent vẫn cần thiết kế riêng.

**“Có unique operation ID thì không thể mất hoặc lặp tác dụng.”** Ràng buộc chống trùng chỉ là một phần. Nếu receipt và tác dụng nằm ở hai bước không nguyên tử, vẫn có khoảng trống lỗi.

**“Hủy future là hủy commit.”** Hủy chờ đợi trong Java không tự chứng minh công việc phía máy chủ đã rollback. Cần kiểm tra ngữ nghĩa của từng API và đối soát kết quả chưa rõ.

**“Thử lại nhiều hơn luôn tăng độ tin cậy.”** Khi nguồn đang quá tải, retry đồng loạt làm hàng chờ và timeout tăng thêm. Giới hạn đồng thời, deadline và giảm tải là một phần của cơ chế phục hồi.

**“Gửi lại cùng giá trị luôn idempotent.”** TTL có thể được gia hạn, timestamp có thể đổi, callback có thể tạo tác dụng ngoài DB, và một bản cập nhật cũ có thể ghi đè trạng thái mới. Đánh giá cả hợp đồng quan sát, không chỉ nhìn cú pháp lệnh.

**“Không thấy operation khi đọc nghĩa là chưa ghi.”** Nếu đọc từ bản sao cũ hoặc phạm vi nhất quán không phù hợp, kết luận đó có thể sai. Đường tra trạng thái phải được thiết kế cùng đường ghi.

## 12. Kết quả cần bàn giao

Bài thực hành hoàn tất khi có:

1. Hợp đồng operation ID, fingerprint, receipt và thời hạn chống trùng.
2. Phân loại lỗi nêu rõ trường hợp chắc chắn chưa áp dụng và kết quả chưa rõ.
3. Một ngân sách retry xuyên các tầng, có giới hạn số lần thử, backoff và điều kiện dừng.
4. Fault plan tái hiện được trước ghi, sau commit, request đồng thời, payload conflict và hết ngân sách.
5. Bằng chứng trạng thái nguồn cho mỗi ca: số operation, số tác dụng, receipt và bất biến tồn kho.
6. Giải thích phạm vi bảo đảm của driver và kho NoSQL được chọn, bao gồm điều kiện transaction/constraint/partition.
7. Quy trình giải quyết unknown sau khi request kết thúc, cùng log và chỉ số đủ để điều tra.

Một hệ thống xử lý retry tốt có thể nhận cùng yêu cầu nhiều lần nhưng vẫn giữ đúng ý định nghiệp vụ. Bằng chứng quan trọng là trạng thái nguồn sau những lịch lỗi đã định nghĩa và khả năng giải thích kết quả chưa rõ, chứ không chỉ là một lời gọi cuối cùng đã trả thành công.
