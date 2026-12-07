# Bảo đảm thứ tự cập nhật trạng thái

Trong dataflow, nhiều event có thể được xử lý đồng thời trên các nhánh hoặc worker khác nhau. Tuy nhiên, nếu nhiều event cùng thay đổi một trạng thái nghiệp vụ, thứ tự áp dụng chúng có thể làm thay đổi kết quả. Ví dụ, một tài khoản nhận lệnh ghi có, ghi nợ và khóa tài khoản; nếu các lệnh được áp dụng sai thứ tự, số dư hoặc trạng thái cuối cùng có thể không còn đúng với lịch sử nghiệp vụ.

**Bảo đảm thứ tự cập nhật trạng thái** là thiết kế pipeline sao cho các thay đổi có quan hệ thứ tự được áp dụng theo đúng quy tắc đã chọn. Thông thường, hệ thống cần giữ thứ tự theo từng khóa nghiệp vụ (per-key ordering), trong khi vẫn cho phép các khóa độc lập chạy song song. Muốn làm được điều đó, phải xác định thứ tự nào có ý nghĩa, chọn nơi tuần tự hóa, xử lý event đến sai thứ tự và bảo vệ state trước retry hoặc xử lý trùng.

Bài thuộc chương **Trạng thái và phản hồi** của module DATAFLOW_PROGRAMMING. Nội dung tập trung vào thứ tự theo khóa, partitioning, tuần tự hóa cập nhật, sequence number, version guard, reorder buffer, feedback loop và cách triển khai bằng Java 17, CompletableFuture cùng Reactor.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thứ tự nhận, thứ tự xử lý, thứ tự event time và thứ tự nhân quả.
2. Giải thích vì sao một số cập nhật trạng thái phải được áp dụng tuần tự.
3. Thiết kế single-writer hoặc keyed serialization để giữ thứ tự theo từng thực thể.
4. Dùng partition key để xử lý song song giữa các khóa nhưng tuần tự trong cùng khóa.
5. Phát hiện duplicate, stale update và sequence gap bằng sequence number hoặc version.
6. Thiết kế reorder buffer và chính sách khi event đến muộn hoặc thiếu thứ tự.
7. Giải thích vai trò của atomic state transition, optimistic concurrency và idempotency.
8. Bảo đảm thứ tự trong pipeline Java 17, CompletableFuture và Reactor.
9. Kiểm thử race condition, retry, rescale và cập nhật trạng thái trong vòng phản hồi.

## 2. “Thứ tự” có thể mang nhiều nghĩa

Trước khi chọn cơ chế đồng bộ, cần xác định hệ thống muốn bảo toàn thứ tự nào. Không phải mọi thứ tự đều giống nhau.

| Loại thứ tự | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Arrival order** | Thứ tự event đến tại một điểm nhận | Broker nhận E1 trước E2 |
| **Processing order** | Thứ tự worker bắt đầu hoặc hoàn tất xử lý | Worker xử lý E2 xong trước E1 |
| **Event-time order** | Thứ tự theo timestamp sự kiện xảy ra | E1 có event time 10:00, E2 là 10:01 |
| **Sequence order** | Thứ tự theo số thứ tự do nguồn cấp | sequence 41 phải trước 42 |
| **Causal order** | Thứ tự bắt buộc bởi quan hệ phụ thuộc | Tạo đơn phải trước xác nhận thanh toán |

Một pipeline có thể nhận E1 trước E2 nhưng do xử lý bất đồng bộ, E2 hoàn tất trước E1. Nếu hai event độc lập, điều này có thể chấp nhận được. Nếu E1 cập nhật số dư trước E2 kiểm tra hạn mức, việc đảo thứ tự có thể tạo kết quả sai.

**Thứ tự cần bảo đảm phải xuất phát từ quy tắc nghiệp vụ.** Không nên tuần tự hóa toàn bộ graph nếu chỉ các event cùng một tài khoản hoặc đơn hàng mới có quan hệ phụ thuộc.

### 2.1. Ví dụ cập nhật tài khoản

Giả sử số dư ban đầu là 100:

1. Event E1 ghi nợ 80.
2. Event E2 cũng ghi nợ 50.

Nếu áp dụng E1 rồi E2, số dư giảm từ 100 xuống 20; E2 bị từ chối vì không đủ 50. Nếu E2 được áp dụng trước, số dư giảm xuống 50; E1 bị từ chối vì không đủ 80. Kết quả cuối khác nhau dù cùng nhận hai event. Đây là lý do state transition có điều kiện cần một thứ tự nghiệp vụ rõ ràng.

### 2.2. Khi nào có thể xử lý song song?

Hai cập nhật có thể chạy song song nếu chúng không phụ thuộc lẫn nhau hoặc phép toán được thiết kế để kết hợp an toàn.

Ví dụ, đếm số lượt truy cập toàn hệ thống có thể dùng bộ đếm phân tán rồi cộng các partial count. Nhưng cập nhật trạng thái một đơn hàng theo chuỗi CREATED → PAID → SHIPPED phải giữ quy tắc chuyển trạng thái; SHIPPED không được áp dụng trước PAID nếu nghiệp vụ yêu cầu thanh toán trước khi giao.

## 3. Mẫu kiến trúc: tuần tự theo khóa, song song giữa các khóa

Một cách phổ biến là phân vùng dữ liệu theo khóa nghiệp vụ rồi xử lý tuần tự bên trong từng partition.

~~~mermaid
flowchart LR
    S["Event source"] --> K["Extract state key"]
    K --> P["Partition by key"]
    P --> A["Serial worker A"]
    P --> B["Serial worker B"]
    P --> C["Serial worker C"]
    A --> SA["State for assigned keys"]
    B --> SB["State for assigned keys"]
    C --> SC["State for assigned keys"]
~~~

Ví dụ khóa có thể là accountId, orderId, customerId hoặc deviceId. Mọi event của cùng khóa được đưa về cùng partition; partition xử lý lần lượt các event trong luồng của nó. Các partition khác nhau có thể chạy đồng thời.

### 3.1. Single-writer per key

Một nguyên tắc mạnh là mỗi state key chỉ có một writer tại một thời điểm. Các event cho key đó được đưa vào hàng đợi tuần tự hoặc một actor/worker sở hữu key.

Ưu điểm:

- Tránh nhiều worker cùng ghi đè state.
- Thứ tự cập nhật dễ quan sát và kiểm thử.
- Không cần khóa toàn cục cho mọi key.
- Có thể chạy song song giữa các key độc lập.

Single-writer không tự bảo đảm event đến theo đúng thứ tự nghiệp vụ. Nó chỉ tuần tự hóa theo thứ tự mà writer nhận được. Nếu nguồn phát event sai thứ tự, cần sequence number hoặc một bước sắp xếp trước khi cập nhật state.

### 3.2. Partitioning theo khóa

Một partitioner đơn giản có thể dùng:

\[
partition = \operatorname{floorMod}(hash(key), N)
\]

Trong đó N là số partition. Với cùng hàm hash và cùng N, cùng key đi tới cùng partition.

Tuy nhiên, thay đổi N có thể làm nhiều key chuyển partition. Nếu state nằm trong bộ nhớ worker, rescale cần checkpoint, state migration hoặc state store có khả năng truy xuất theo key. Trong lúc chuyển giao, cần ngăn hai worker cùng sở hữu và cập nhật một key.

### 3.3. Thứ tự trong partition không phải thứ tự toàn cục

Nếu partition A đang xử lý event của ACC-1, partition B có thể đồng thời xử lý ACC-2. Hệ thống chỉ cam kết thứ tự trong phạm vi đã xác định, ví dụ một key hoặc một partition.

Không nên giả định một broker hoặc executor tự tạo ra thứ tự toàn cục cho nhiều producer và nhiều partition. Nếu nghiệp vụ cần một thứ tự toàn cục, phải có sequencer hoặc một điểm điều phối chung; chi phí và giới hạn throughput sẽ cao hơn.

## 4. Cơ chế giữ thứ tự khi cập nhật state

Có nhiều cách triển khai. Chúng khác nhau về throughput, độ phức tạp và khả năng mở rộng.

| Cơ chế | Cách hoạt động | Phù hợp khi |
| --- | --- | --- |
| **Single-threaded partition** | Một worker xử lý lần lượt các event trong partition | Muốn đơn giản hóa state cục bộ |
| **Per-key serial queue** | Mỗi key có một hàng đợi/chuỗi tác vụ tuần tự | Nhiều key, cần song song giữa key |
| **Actor per entity** | Một actor sở hữu state và nhận message tuần tự | State có vòng đời, hành vi riêng |
| **Lock per key** | Khóa khi đọc, kiểm tra và cập nhật state | Cập nhật ngắn trong một tiến trình |
| **Atomic compute/CAS** | Cập nhật state nguyên tử hoặc kiểm tra version | Cập nhật ngắn, có thể retry khi xung đột |
| **Database transaction/version** | Cập nhật có điều kiện theo version trong kho state | Nhiều instance cùng truy cập state bền vững |

Không có một cơ chế tốt nhất cho mọi graph. Cần chọn ranh giới tuần tự hóa đúng với khóa nghiệp vụ và nơi state thực sự được lưu.

### 4.1. Lock phải bao phủ cả transition

Nếu thao tác gồm đọc state, kiểm tra điều kiện rồi ghi state, chỉ khóa câu lệnh ghi là chưa đủ.

Ví dụ không an toàn:

~~~text
balance = read(account)
if balance >= amount:
    write(account, balance - amount)
~~~

Hai worker có thể cùng đọc số dư 100, cùng chấp nhận ghi nợ 80 và cùng ghi 20. Kết quả cuối là 20 dù tổng ghi nợ là 160.

Cần khóa hoặc transaction bao phủ toàn bộ thao tác đọc → kiểm tra → cập nhật. Với state phân tán, khóa trong JVM không bảo vệ được worker trên node khác; cần cơ chế concurrency ở state store/database hoặc single-owner partition có fencing.

### 4.2. Atomic update

Với một thay đổi đơn giản như tăng bộ đếm, thao tác nguyên tử có thể đủ:

~~~java
counts.compute(key, (ignored, current) ->
    current == null ? 1L : current + 1L
);
~~~

ConcurrentHashMap.compute áp dụng phép tính nguyên tử cho key trong map đó. Nó không thay thế transaction khi cập nhật nhiều key, ghi database ngoài hoặc phát event sang hệ thống khác.

## 5. Sequence number và version guard

### 5.1. Gắn số thứ tự vào event

Nguồn có thể cấp một sequence tăng dần theo từng key:

| Key | Event | Sequence | Thay đổi |
| --- | --- | ---: | --- |
| ACC-1 | E-101 | 41 | Ghi nợ 20 |
| ACC-1 | E-102 | 42 | Ghi có 50 |
| ACC-1 | E-103 | 43 | Khóa tài khoản |
| ACC-2 | E-201 | 12 | Ghi có 30 |

Sequence thường chỉ có ý nghĩa trong phạm vi một key. Không cần số thứ tự toàn cục nếu state của từng tài khoản độc lập.

### 5.2. Quy tắc xử lý sequence

Giả sử state hiện tại đã áp dụng sequence 41:

- Nhận sequence 42: áp dụng nếu đúng event tiếp theo.
- Nhận sequence 41 lần nữa: xem là duplicate/stale và không áp dụng lại.
- Nhận sequence 40: event cũ; bỏ hoặc đưa vào luồng kiểm tra.
- Nhận sequence 43 trước 42: phát hiện gap; chờ, buffer hoặc yêu cầu replay sequence 42.

Điều kiện đơn giản:

\[
sequence_{incoming}=lastSequence+1
\]

Nếu sequence nhỏ hơn hoặc bằng lastSequence, event thường đã cũ hoặc trùng. Nếu lớn hơn lastSequence + 1, có khoảng trống cần xử lý.

### 5.3. Version guard trong state store

State có thể lưu cả version và giá trị:

Ví dụ giả định sequence của mỗi tài khoản bắt đầu từ 1, nên state chưa tồn tại được xem như version 0. Nếu nguồn bắt đầu từ một sequence khác, cần nạp base version/checkpoint tương ứng trước khi áp dụng event.

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class VersionGuardExample {
    record AccountState(long version, long balance) {}

    record AccountUpdate(
        String accountId,
        long sequence,
        long delta
    ) {}

    private static final ConcurrentMap<String, AccountState> states =
        new ConcurrentHashMap<>();

    static AccountState apply(
            AccountState current,
            AccountUpdate update) {
        long lastVersion = current == null ? 0 : current.version();

        if (update.sequence() <= lastVersion) {
            return current; // duplicate hoặc stale update
        }
        if (update.sequence() != lastVersion + 1) {
            throw new IllegalStateException("Sequence gap");
        }

        long balance = current == null ? 0 : current.balance();
        return new AccountState(update.sequence(), balance + update.delta());
    }

    static void applyUpdate(AccountUpdate update) {
        states.compute(update.accountId(), (key, current) ->
            apply(current, update)
        );
    }
}
~~~

Nếu sequence gap xuất hiện, phép compute ném lỗi và state cũ vẫn được giữ. Hệ thống gọi cần quyết định buffer, retry, replay hoặc đưa event vào vùng cách ly.

**Version guard bảo vệ state khỏi ghi đè bằng bản cũ**, nhưng không tự khôi phục event bị thiếu. Cần kết hợp với cơ chế phát hiện gap và lấy lại dữ liệu.

## 6. Xử lý event đến sai thứ tự

Event có thể đến sai thứ tự vì nhiều producer, retry, mạng, partition rebalance hoặc xử lý bất đồng bộ. Có ba chiến lược thường gặp:

1. **Serialize at source/partition:** đảm bảo nguồn hoặc broker giữ thứ tự trước khi event vào operator.
2. **Buffer and reorder:** giữ event đến sớm hơn sequence cần thiết trong một buffer cho tới khi gap được lấp.
3. **Reject and replay:** từ chối event vượt sequence mong đợi, sau đó lấy lại event còn thiếu từ nguồn bền vững.

~~~mermaid
flowchart TD
    E["Receive event sequence n"] --> C{"n compared with expected"}
    C -->|"n = expected"| A["Apply update"]
    A --> N["Advance expected sequence"]
    N --> B{"Buffered next event exists?"}
    B -->|"Yes"| A
    B -->|"No"| W["Wait for next event"]
    C -->|"n < expected"| D["Drop duplicate / stale"]
    C -->|"n > expected"| R["Buffer or request replay"]
~~~

### 6.1. Reorder buffer cần giới hạn

Nếu sequence 42 bị mất và event 43, 44, 45 liên tục đến, buffer có thể tăng mãi. Cần đặt:

- Dung lượng tối đa theo số event hoặc byte.
- Thời gian chờ gap.
- Số lần yêu cầu replay.
- Chính sách khi gap không được lấp: fail key, quarantine, snapshot lại state hoặc yêu cầu can thiệp.
- Metric cho gap age, buffer size và event bị từ chối.

Không nên âm thầm bỏ event thiếu sequence rồi tiếp tục cập nhật nếu các state transition phụ thuộc nhau. Làm vậy khiến state không còn phản ánh đầy đủ lịch sử.

### 6.2. Timestamp không thay thế sequence number

Sắp xếp theo event time hữu ích khi timestamp là quy tắc nghiệp vụ, nhưng hai event có thể có timestamp trùng, clock của producer lệch hoặc thời gian được ghi không phản ánh quan hệ nhân quả.

Nếu cần thứ tự chắc chắn theo một aggregate, sequence do nguồn có thẩm quyền cấp thường đáng tin hơn. Watermark giúp quyết định mức tiến triển của event time trong windowing; nó không tự bảo đảm thứ tự cập nhật state theo key.

## 7. Thứ tự, tính giao hoán và phép gộp trạng thái

Không phải mọi state update đều cần tuần tự hóa nghiêm ngặt.

### 7.1. Phép toán giao hoán

Một số cập nhật có thể được kết hợp theo nhiều thứ tự mà vẫn ra cùng kết quả:

- Cộng các số đếm.
- Cộng các phần doanh thu nếu không có quy tắc phụ thuộc trạng thái trung gian.
- Gộp tập hợp bằng phép hợp, nếu phần tử và semantics loại bỏ trùng được định nghĩa.

Với phép cộng:

\[
(a+b)+c=a+(b+c)
\]

và:

\[
a+b=b+a
\]

Những tính chất này cho phép partial aggregation và merge kết quả từ nhiều worker.

### 7.2. State transition không giao hoán

Các thao tác như reserve, cancel, ship, refund, lock account thường phụ thuộc trạng thái trước đó. Thứ tự khác nhau có thể dẫn đến quyết định khác nhau.

Ví dụ:
- SHIP_ORDER trước PAYMENT_CONFIRMED có thể bị từ chối.
- CANCEL_ORDER trước SHIP_ORDER có thể chặn giao hàng.
- SHIP_ORDER trước CANCEL_ORDER có thể cần quy trình hoàn trả.

Nếu muốn chạy song song, cần chứng minh phép cập nhật giao hoán/associative hoặc dùng mô hình dữ liệu có semantics merge rõ ràng. Không nên dựa vào giả định rằng mọi phép cập nhật cuối cùng chỉ là cộng/trừ.

## 8. Thứ tự cập nhật trong vòng phản hồi

Trong graph có feedback, output của một lần xử lý có thể trở thành input cho lần kế tiếp. Khi đó, state mới phụ thuộc state trước:

\[
state_{n+1}=f(state_n,event_n)
\]

~~~mermaid
flowchart LR
    I["Event n"] --> P["Process transition"]
    S["State n"] --> P
    P --> O["State n+1"]
    O --> F["Feedback channel"]
    F --> S
~~~

Nếu nhiều event cùng key được đưa vào vòng phản hồi đồng thời, cần xác định thứ tự token/state. Một cách là giữ một token state duy nhất cho mỗi key và chỉ cho phép một transition đang cập nhật key đó tại một thời điểm.

Trong SDF hoặc KPN, FIFO/initial token có thể giúp mô tả thứ tự và trạng thái ban đầu trên cạnh. Nhưng khi triển khai phân tán, phải giữ semantics đó qua partition, retry, checkpoint và khôi phục. Chỉ vẽ một cạnh feedback không tự bảo đảm một state transition duy nhất được thực thi.

### 8.1. Tránh vòng phản hồi tạo bản cập nhật lặp

Nếu state update phát ra event mới và event đó quay lại cùng pipeline, cần phân biệt:
- Event đầu vào từ nguồn.
- Event kết quả do chính pipeline phát.
- Event retry hoặc replay.
- Event được tạo bởi một phiên bản state cũ.

Có thể dùng eventId, causationId, correlationId, sequence và version để truy dấu. Cần đặt quy tắc để event do chính pipeline tạo không bị xử lý như input mới không giới hạn.

## 9. Java 17: tuần tự hóa tác vụ theo khóa với CompletableFuture

Ví dụ sau tạo một chuỗi future riêng cho mỗi key. Các event cùng key được thực hiện lần lượt theo thứ tự gọi submit; các key khác nhau vẫn có thể chạy song song trên executor chung.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

public class KeyedSerialProcessor implements AutoCloseable {
    record Update(String key, long sequence, long delta) {}

    private final ExecutorService executor =
        Executors.newFixedThreadPool(4);
    private final ConcurrentMap<String, CompletableFuture<Void>> tails =
        new ConcurrentHashMap<>();
    private final Consumer<Update> handler;
    private final Consumer<Throwable> errorHandler;
    private boolean accepting = true;

    public KeyedSerialProcessor(
            Consumer<Update> handler,
            Consumer<Throwable> errorHandler) {
        this.handler = handler;
        this.errorHandler = errorHandler;
    }

    public synchronized void submit(Update update) {
        if (!accepting) {
            throw new IllegalStateException("Processor is stopping");
        }
        if (update.key() == null || update.key().isBlank()) {
            throw new IllegalArgumentException("Missing key");
        }

        String key = update.key();

        CompletableFuture<Void> next = tails.compute(key, (ignored, previous) -> {
            CompletableFuture<Void> ready = previous == null
                ? CompletableFuture.completedFuture(null)
                : previous.handle((done, failure) -> null);

            return ready.thenRunAsync(() -> handler.accept(update), executor);
        });

        next.whenComplete((done, failure) -> {
            if (failure != null) {
                errorHandler.accept(unwrap(failure));
            }
            tails.remove(key, next);
        });
    }

    private static Throwable unwrap(Throwable error) {
        if (error.getCause() != null) {
            return error.getCause();
        }
        return error;
    }

    @Override
    public void close() {
        CompletableFuture<?>[] pending;
        synchronized (this) {
            accepting = false;
            pending = tails.values().toArray(CompletableFuture[]::new);
        }

        try {
            CompletableFuture.allOf(pending).join();
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException ex) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

    public static void main(String[] args) {
        try (var processor = new KeyedSerialProcessor(
                update -> System.out.println(
                    update.key() + " seq=" + update.sequence()
                        + " delta=" + update.delta()
                ),
                Throwable::printStackTrace
        )) {
            processor.submit(new Update("ACC-1", 1, -20));
            processor.submit(new Update("ACC-2", 1, 50));
            processor.submit(new Update("ACC-1", 2, 30));
            processor.submit(new Update("ACC-1", 3, -10));
        }
    }
}
~~~

Một thứ tự đầu ra hợp lệ là:

~~~text
ACC-1 seq=1 delta=-20
ACC-2 seq=1 delta=50
ACC-1 seq=2 delta=30
ACC-1 seq=3 delta=-10
~~~

Hai key có thể xen kẽ nhau tùy lịch executor; với ACC-1, thứ tự 1 → 2 → 3 được giữ.

### 9.1. Những giới hạn cần hiểu

- Thứ tự được bảo đảm theo thứ tự các lời gọi submit được chấp nhận. Nếu nhiều thread cùng gọi submit, thứ tự khóa đồng bộ hóa có thể không trùng với thứ tự nghiệp vụ; sequence number vẫn cần thiết.
- Khi một handler lỗi, chuỗi tiếp theo trong ví dụ dùng phương thức handle để bỏ qua lỗi trước đó và tiếp tục chạy. Ứng dụng phải quyết định có tiếp tục key đó hay chuyển key sang trạng thái lỗi.
- Map tails chỉ giữ các future còn đang chạy; với registry theo key lâu dài, cần thêm chính sách quản lý vòng đời.
- close ngừng nhận event mới, chờ các future đang được theo dõi rồi shutdown executor. Trong hệ thống thật cần deadline, timeout và chính sách xử lý task lỗi hoặc không dừng.
- Đây là ví dụ trong một JVM. Nhiều instance cần partition ownership, state store versioning hoặc cơ chế phân tán tương ứng.

## 10. Reactor: song song giữa partition, tuần tự trong partition

Với Reactor, có thể chia event thành một số partition cố định rồi dùng concatMap trong mỗi partition. concatMap đăng ký và xử lý publisher con lần lượt, trong khi các partition khác có thể chạy đồng thời.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class OrderedPartitionStream {
    record Update(String key, long sequence, long delta) {}

    static Mono<Void> persistState(Update update) {
        return Mono.fromRunnable(() ->
            System.out.println(update.key() + " seq=" + update.sequence())
        );
    }

    public static void main(String[] args) {
        Flux<Update> source = Flux.just(
            new Update("ACC-1", 1, -20),
            new Update("ACC-2", 1, 50),
            new Update("ACC-1", 2, 30),
            new Update("ACC-1", 3, -10)
        );

        int partitionCount = 16;
        Mono<Void> processing = source
            .groupBy(update ->
                Math.floorMod(update.key().hashCode(), partitionCount)
            )
            .flatMap(partition ->
                partition.concatMap(OrderedPartitionStream::persistState),
                partitionCount
            )
            .then();

        processing.block();
    }
}
~~~

Cùng một key luôn được ánh xạ tới cùng partition khi hàm hash và số partition ổn định. concatMap giữ thứ tự của event trong group đó; flatMap bên ngoài cho phép các group chạy đồng thời.

### 10.1. Lưu ý khi dùng groupBy

- Ví dụ giả định source phát event theo thứ tự cần bảo toàn cho mỗi key.
- Hash partition có thể khiến nhiều key khác nhau cùng một partition; chúng sẽ bị tuần tự hóa chung, giảm mức song song nhưng vẫn đúng.
- Nếu key cardinality rất cao hoặc group tồn tại lâu, groupBy có thể giữ nhiều group và buffer. Cần giới hạn số partition và theo dõi queue.
- Khi đổi số partition, mapping key có thể thay đổi; state phải được chuyển giao nhất quán.
- Nếu cần sequence order nhưng nguồn đến sai thứ tự, concatMap chỉ tuần tự hóa thứ tự đến; hãy kiểm tra sequence và reorder trước khi cập nhật.

Không nên thay concatMap bằng flatMap trong cùng partition nếu các update phụ thuộc thứ tự. flatMap cho phép inner publisher chạy đồng thời và kết quả hoàn tất có thể đảo thứ tự.

## 11. Optimistic concurrency trong state store

Khi nhiều instance có thể cập nhật cùng một bản ghi, state store hoặc database cần kiểm tra version.

Một mô hình phổ biến:

~~~sql
UPDATE account_state
SET balance = :new_balance,
    version = :next_version
WHERE account_id = :account_id
  AND version = :expected_version;
~~~

Nếu số dòng cập nhật bằng 1, transition đã áp dụng trên version mong đợi. Nếu bằng 0, state đã bị worker khác thay đổi hoặc version không khớp; ứng dụng cần đọc lại, kiểm tra sequence và quyết định retry.

Cơ chế này thường được gọi là optimistic concurrency control. Nó không giữ khóa trong suốt thời gian xử lý; thay vào đó phát hiện xung đột khi ghi.

### 11.1. Retry phải tính lại từ state mới

Không nên retry mù quáng cùng một new_balance đã tính từ state cũ. Sau xung đột, phải đọc version/state mới, kiểm tra event có còn hợp lệ theo sequence và tính lại transition.

Nếu event đã được áp dụng ở lần trước nhưng phản hồi bị mất, idempotency key hoặc event ID phải ngăn cập nhật lặp. Version guard ngăn ghi đè stale state; idempotency ngăn lặp side effect; sequence gap detection phát hiện event bị thiếu. Ba cơ chế giải quyết ba vấn đề khác nhau.

## 12. Kiểm thử và quan sát thứ tự cập nhật

### 12.1. Ma trận kiểm thử

| Kịch bản | Kết quả cần xác minh |
| --- | --- |
| Hai event cùng key đến liên tiếp | State được cập nhật theo thứ tự quy định |
| Hai key khác nhau | Có thể xử lý song song mà không dùng chung state |
| Event sequence trùng | Không áp dụng transition lần thứ hai |
| Event sequence cũ | Không ghi đè state mới |
| Event sequence bị thiếu | Phát hiện gap, buffer hoặc replay |
| Hai thread cập nhật cùng key | Không mất cập nhật hoặc vượt qua version guard |
| Handler lỗi giữa chuỗi | Chính sách tiếp tục/dừng key được thực hiện đúng |
| Retry sau timeout | Không tạo side effect trùng |
| Rebalance/rescale | Không có hai owner đồng thời ghi cùng key |
| Event time sai lệch | Không nhầm timestamp với sequence nghiệp vụ |

### 12.2. Metric và log cần theo dõi

Nên quan sát:

- Số update được áp dụng, bị bỏ do duplicate/stale hoặc chờ sequence gap.
- Độ dài per-key queue và partition lag.
- Thời gian chờ trong reorder buffer và tuổi gap lớn nhất.
- Số optimistic conflict, retry và transaction abort.
- Số key nóng, partition nóng và worker đang sở hữu partition.
- Số lần state transition bị từ chối do trạng thái trước không hợp lệ.

Log/trace nên có key, eventId, sequence, previousVersion, newVersion, partition và ownerEpoch. Không nên dùng từng key làm metric label nếu cardinality cao; metric nên dùng partition, outcome và loại transition.

## 13. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Event hoàn tất không đúng thứ tự | Dùng xử lý song song trong cùng key | Tuần tự hóa per-key hoặc per-partition |
| Cùng key bị xử lý trên hai worker | Partition ownership không rõ hoặc rebalance thiếu fencing | Dùng owner epoch/lease và state version |
| State bị ghi đè bằng dữ liệu cũ | Thiếu sequence/version guard | Kiểm tra version trước khi commit |
| Event sau được áp dụng khi event trước mất | Không phát hiện sequence gap | Buffer, replay hoặc quarantine |
| Retry làm cộng/trừ hai lần | Không có idempotency | Dùng event ID/idempotency key |
| Toàn pipeline bị chậm | Tuần tự hóa toàn cục thay vì theo key | Chọn khóa nhỏ nhất vẫn bảo toàn nghiệp vụ |
| Reorder buffer tăng không giới hạn | Gap không có deadline hoặc giới hạn | Giới hạn buffer, timeout và cảnh báo |
| Timestamp sắp xếp sai quan hệ nhân quả | Clock drift hoặc timestamp không có thẩm quyền | Dùng sequence từ nguồn có thẩm quyền |
| Rescale làm mất state | Không checkpoint/migrate state | Handoff, restore và fencing theo epoch |

## 14. Bài tập thực hành

Một hệ thống quản lý số dư nhận các event cho hai tài khoản:

| Event | Account | Sequence | Thay đổi |
| --- | --- | ---: | ---: |
| E1 | A-01 | 1 | +100 |
| E2 | A-01 | 2 | -70 |
| E3 | A-01 | 3 | +20 |
| E4 | A-02 | 1 | +50 |
| E5 | A-01 | 2 | -70 |
| E6 | A-01 | 5 | -10 |

Yêu cầu:

1. Tính số dư cuối của A-01 và A-02 nếu bỏ qua duplicate và chỉ áp dụng sequence liên tiếp.
2. Giải thích cách xử lý E5 khi sequence 2 đã được áp dụng.
3. E6 đến khi state đang ở sequence 3. Vì sao không nên áp dụng ngay?
4. Đề xuất cách buffer hoặc replay để chờ sequence 4.
5. Vẽ graph gồm source, key partitioner, serial state updater và state store.
6. Nếu hai worker cùng nhận event của A-01 sau rebalance, dùng cơ chế nào ngăn cả hai cùng commit?
7. Nếu update chỉ là tăng bộ đếm độc lập và giao hoán, khi nào có thể dùng partial aggregation thay vì tuần tự hóa từng event?
8. Viết test chứng minh các event cùng key được áp dụng đúng thứ tự trong khi key khác vẫn chạy song song.

### Gợi ý đối chiếu

- A-01 áp dụng E1, E2, E3: số dư 50. A-02 áp dụng E4: số dư 50.
- E5 là duplicate sequence 2, không áp dụng lần nữa.
- E6 có sequence 5 trong khi state đang ở 3; sequence 4 còn thiếu, vì vậy cần buffer, replay hoặc quarantine.
- Có thể dùng partition ownership với fencing epoch, hoặc optimistic version check ở state store để chỉ một transition được commit.
- Với phép cộng thuần túy, các partial sum có thể được gộp nếu không có điều kiện nghiệp vụ phụ thuộc trạng thái trung gian.

## 15. Ghi nhớ

- Trước tiên phải xác định **thứ tự nào có ý nghĩa**: arrival, processing, event time, sequence hay causal order.
- Thường chỉ cần bảo toàn thứ tự theo key; các key độc lập có thể xử lý song song.
- Single-writer, keyed queue, actor hoặc partition tuần tự giúp tránh race condition khi cập nhật state.
- Partitioning giữ cùng key ở cùng nơi trong một cấu hình; rescale cần migration và fencing để tránh hai owner.
- Sequence number/version giúp phát hiện duplicate, stale update và sequence gap.
- Reorder buffer phải có giới hạn, timeout và chính sách replay/quarantine.
- Idempotency, version guard và gap detection giải quyết các vấn đề khác nhau; cần phối hợp khi retry.
- Feedback loop phải giữ đúng quan hệ giữa state hiện tại, event và state kế tiếp.
- Chỉ tuần tự hóa phạm vi thực sự có phụ thuộc để giữ throughput cho các key độc lập.

Khi thiết kế pipeline có state, hãy xác định **khóa sở hữu trạng thái, nguồn có thẩm quyền cấp thứ tự, điểm tuần tự hóa, cách phát hiện event thiếu/trùng và cách chuyển giao state khi rescale**. Những quyết định đó giúp cập nhật trạng thái đúng thứ tự mà vẫn khai thác được xử lý song song.
