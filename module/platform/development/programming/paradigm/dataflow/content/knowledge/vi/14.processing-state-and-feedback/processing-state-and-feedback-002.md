# Trạng thái cục bộ, theo khóa và dùng chung

Một phép biến đổi dataflow có thể chỉ đọc token đầu vào rồi tạo token đầu ra mà không cần ghi nhớ lần xử lý trước. Nhưng nhiều bài toán phải nhớ thông tin giữa các sự kiện: số lượng đã nhận, tổng tiền của một tài khoản, trạng thái của một đơn hàng, các phần tử đã thấy trong cửa sổ thời gian hoặc cấu hình đang được áp dụng. Thông tin được giữ lại như vậy gọi là **processing state**.

Vị trí lưu state quyết định ai có quyền đọc/ghi, các cập nhật có thể chạy song song đến đâu, và hệ thống phục hồi ra sao khi worker lỗi hoặc dữ liệu được chuyển sang partition khác. Trong module **DATAFLOW_PROGRAMMING**, cần phân biệt ba phạm vi thường gặp:

- **State cục bộ (local/operator state):** thuộc một instance hoặc một worker của operator.
- **State theo khóa (keyed state):** thuộc về một khóa nghiệp vụ; runtime định tuyến các sự kiện cùng khóa tới đúng vùng state.
- **State dùng chung (shared state):** được nhiều worker hoặc operator cùng truy cập thông qua một cơ chế chia sẻ, chẳng hạn state store, database hoặc dịch vụ điều phối.

Ba phạm vi này khác nhau về ownership, đồng bộ, tính nhất quán, khả năng mở rộng và chi phí phục hồi.

## 1. State trong một đồ thị dataflow

Một operator stateless chỉ phụ thuộc vào token hiện tại:

```mermaid
flowchart LR
    I["Input token"] --> F["Transform"]
    F --> O["Output token"]
```

Ví dụ, operator đổi nhiệt độ từ Celsius sang Fahrenheit không cần nhớ những token đã xử lý:

\[
F = C \times \frac{9}{5} + 32
\]

Operator stateful có thêm state được giữ giữa các lần xử lý:

```mermaid
flowchart LR
    I["Input event"] --> O["Stateful operator"]
    S[("Processing state")] <--> O
    O --> R["Output / feedback"]
```

Ví dụ, một operator đếm số sự kiện đã nhận cần đọc counter hiện tại, tăng counter rồi phát giá trị mới. Với chuỗi sự kiện A, B, C, state lần lượt chuyển từ 0 sang 1, 2 và 3.

State có thể gồm counter, tổng, min/max, trạng thái nghiệp vụ, dữ liệu gần đây để deduplicate, bộ đệm cửa sổ thời gian, timer, cache hoặc metadata phục hồi.

**State không đồng nghĩa với output.** Output là dữ liệu được phát sang bước sau; state là thông tin operator giữ lại để xử lý những input tiếp theo. Một operator có thể cập nhật state mà không phát output, hoặc phát output dựa trên state hiện tại.

## 2. State cục bộ: thuộc một instance hoặc worker

Local state được sở hữu bởi một instance của operator hoặc một worker cụ thể. Nó thường được lưu trong bộ nhớ của tiến trình để truy cập nhanh:

```mermaid
flowchart TD
    S["Input stream"] --> P["Partition / scheduler"]
    P --> W1["Worker 1"]
    P --> W2["Worker 2"]
    W1 <--> L1[("Local state 1")]
    W2 <--> L2[("Local state 2")]
```

Hai worker có state riêng. Nếu Worker 1 đếm được 120 sự kiện và Worker 2 đếm được 80 sự kiện, mỗi counter chỉ phản ánh phần dữ liệu worker đó xử lý. Muốn có tổng toàn hệ thống, cần một bước aggregate hoặc một state store có phạm vi rộng hơn.

### Đặc điểm của local state

- **Ownership rõ:** một operator instance hoặc worker chịu trách nhiệm cập nhật state của nó.
- **Truy cập nhanh:** state trong heap thường tránh được round-trip tới database.
- **Dễ cô lập:** state của một worker ít gây contention trực tiếp với worker khác.
- **Khả năng mở rộng theo instance:** có thể tăng số worker và tạo thêm local state.
- **Không tự chia sẻ:** worker khác không thấy thay đổi nếu không có cơ chế truyền kết quả.
- **Dễ mất khi restart:** state trong RAM mất khi tiến trình dừng, trừ khi được checkpoint hoặc lưu bền.

Local state phù hợp với counter cục bộ, cache theo worker, bộ đệm tạm và thống kê trung gian có thể gộp sau đó.

### Ví dụ: counter cục bộ của một operator

```java
public final class LocalEventCounter {
    private long count;

    public long onEvent(String event) {
        count++;
        return count;
    }

    public long snapshot() {
        return count;
    }

    public void restore(long snapshot) {
        this.count = snapshot;
    }
}
```

Mỗi instance LocalEventCounter có counter riêng. Nếu tạo ba instance cho ba worker, ta có ba counter độc lập. Có thể cộng các snapshot để lấy tổng nếu mỗi sự kiện chỉ được tính đúng một lần trong các phạm vi đó.

Ví dụ trên giả định một luồng xử lý tuần tự gọi onEvent. Nếu nhiều thread cùng gọi trên một instance, count++ không phải thao tác atomic và có thể mất cập nhật. Cần serialize callback qua mailbox, dùng lock hoặc kiểu atomic phù hợp. Chỉ đổi sang AtomicLong giải quyết tranh chấp trong cùng JVM; nó không biến counter thành state dùng chung giữa nhiều tiến trình.

### Local state và cache

Cache trong worker cũng là local state, nhưng có thêm vấn đề nhất quán với nguồn gốc. Nếu mỗi worker cache một cấu hình và một worker cập nhật, các worker khác có thể tiếp tục dùng phiên bản cũ. Cần TTL, version, invalidation event hoặc cơ chế refresh rõ ràng.

Không nên dùng local cache làm nguồn chân lý cho dữ liệu cần cập nhật nhất quán trên toàn hệ thống, trừ khi chấp nhận được độ trễ đồng bộ và có quy tắc giải quyết xung đột.

## 3. State theo khóa: mỗi thực thể có state riêng

Keyed state gắn state với một khóa nghiệp vụ, chẳng hạn accountId, customerId, deviceId hoặc orderId. Sự kiện được định tuyến theo khóa để những sự kiện cần cập nhật cùng một state đi đến cùng partition logic:

```mermaid
flowchart LR
    I["Events"] --> K["Partition by key"]
    K --> W1["Worker 1"]
    K --> W2["Worker 2"]
    W1 <--> S1[("Keys A, C")]
    W2 <--> S2[("Keys B, D")]
```

Ví dụ, state số dư của tài khoản ACC-10 phải được cập nhật từ các giao dịch của chính tài khoản đó. Các giao dịch của ACC-20 có thể được xử lý độc lập và song song.

### Keyed state khác local state thế nào?

Keyed state thường được **lưu vật lý trên worker** như local state, nhưng **được sở hữu về mặt logic theo key**. Một worker có thể quản lý state của nhiều key; khi partition được chuyển sang worker khác, state của những key đó cũng cần được di chuyển hoặc khôi phục.

Do đó, keyed state không có nghĩa mỗi key là một tiến trình riêng. Nó là cách tổ chức và định tuyến state sao cho dữ liệu cùng khóa có thể được xử lý với ngữ nghĩa nhất quán.

### Ví dụ: trạng thái số dư theo tài khoản

```java
import java.util.HashMap;
import java.util.Map;

public final class AccountState {
    private final Map<String, Long> balanceByAccount = new HashMap<>();

    // Giả định các lời gọi cho cùng instance đã được serialize.
    public long apply(String accountId, long delta) {
        long next = balanceByAccount.getOrDefault(accountId, 0L) + delta;
        balanceByAccount.put(accountId, next);
        return next;
    }

    public long balanceOf(String accountId) {
        return balanceByAccount.getOrDefault(accountId, 0L);
    }
}
```

Đoạn code minh họa state map theo key trong một operator instance. Trong hệ thống thực, runtime có thể cung cấp keyed state API, key-group và state backend riêng; ví dụ Java trên không tự phân phối map sang nhiều máy.

Nếu nhiều thread gọi apply trên cùng instance, HashMap và phép đọc-sửa-ghi không an toàn. Có thể serialize xử lý theo key hoặc dùng cơ chế đồng bộ. Ngay cả khi dùng ConcurrentHashMap, cần bảo đảm cập nhật số dư là atomic và các quy tắc nghiệp vụ như không cho phép số dư âm được kiểm tra trong cùng transaction.

### Chọn key đúng

Khóa nên đại diện cho đơn vị state cần được cập nhật nhất quán:

| Nghiệp vụ | Key thường dùng | State ví dụ |
| --- | --- | --- |
| Số dư tài khoản | accountId | Balance, version, giao dịch gần nhất |
| Giỏ hàng | customerId hoặc cartId | Danh sách mặt hàng, tổng tiền |
| Trạng thái đơn hàng | orderId | Đã tạo, đã thanh toán, đã giao |
| Telemetry thiết bị | deviceId | Giá trị gần nhất, rolling statistics |
| Giới hạn theo khách hàng | customerId | Số request trong cửa sổ thời gian |

Nếu key quá rộng, nhiều thực thể không liên quan bị tuần tự hóa trên cùng partition và làm giảm song song. Nếu key quá hẹp, các cập nhật của cùng một thực thể có thể rơi vào nhiều state độc lập và cần join/synchronization phức tạp.

### Partitioning và key skew

Một cách phân vùng đơn giản là:

\[
partition = hash(key) \bmod N
\]

Các sự kiện cùng key đi về cùng partition khi N và quy tắc hash không đổi. Khi số partition thay đổi, ánh xạ có thể thay đổi; hệ thống cần cơ chế redistribute/migrate state, hoặc dùng key-group/consistent assignment do runtime quản lý.

Key nóng có thể làm một partition quá tải. Ví dụ, một tài khoản lớn tạo 40% tổng giao dịch. Tăng số worker không nhất thiết giúp nếu mọi giao dịch của tài khoản đó phải được xử lý tuần tự. Có thể cần tối ưu state update, batch, partial aggregation hoặc thiết kế lại nghiệp vụ nếu cho phép.

## 4. State dùng chung: nhiều worker cùng truy cập

Shared state là state được nhiều worker hoặc operator đọc/ghi. Phạm vi dùng chung có thể là nhiều thread trong cùng một tiến trình, nhiều operator instance trong một runtime, hoặc nhiều tiến trình/node trong cluster.

Ba phạm vi này không tương đương. Một static Map hoặc ConcurrentHashMap chỉ được chia sẻ trong cùng JVM; nó không tự đồng bộ sang máy khác và cũng không bền vững khi tiến trình dừng.

```mermaid
flowchart TD
    W1["Worker 1"] --> S["Shared state service / database"]
    W2["Worker 2"] --> S
    W3["Worker 3"] --> S
    S --> P["Persistent storage"]
```

Shared state hữu ích khi nhiều worker cần đọc cấu hình chung, phối hợp quota toàn cục hoặc cập nhật một thực thể không thể gắn cố định với một partition. Nhưng nó tạo thêm chi phí network, contention và yêu cầu nhất quán.

### Shared memory trong một JVM

Trong cùng JVM, có thể dùng ConcurrentHashMap, AtomicLong, lock hoặc các cấu trúc concurrent khác để chia sẻ state giữa thread. Những cấu trúc này chỉ bảo vệ các thao tác theo hợp đồng của chúng; một chuỗi thao tác nghiệp vụ gồm nhiều bước vẫn có thể cần lock hoặc transaction.

Ví dụ, tăng một counter dùng chung trong tiến trình:

```java
import java.util.concurrent.atomic.LongAdder;

public final class ProcessSharedMetrics {
    private final LongAdder acceptedEvents = new LongAdder();

    public void recordAccepted() {
        acceptedEvents.increment();
    }

    public long totalAccepted() {
        return acceptedEvents.sum();
    }
}
```

LongAdder phù hợp với counter thống kê có nhiều thread ghi đồng thời. Giá trị đọc trong lúc cập nhật có thể là snapshot tạm thời; nó không phải transaction cho state nghiệp vụ. Counter này cũng không chia sẻ giữa các JVM hoặc phục hồi sau restart nếu không được export/lưu riêng.

### Shared state qua database hoặc state service

Khi state phải được truy cập từ nhiều tiến trình, cần một cơ chế bên ngoài có hợp đồng rõ về atomicity và consistency. Ví dụ, database có thể thực hiện phép cộng trực tiếp trong một câu lệnh:

```sql
UPDATE account_balance
SET balance = balance + :delta,
    version = version + 1
WHERE account_id = :account_id;
```

Một câu lệnh cập nhật nguyên tử giúp tránh mẫu read-then-write không an toàn nếu database thực thi update theo transaction phù hợp. Nhưng ứng dụng vẫn phải kiểm tra số dòng được cập nhật, ràng buộc số dư, retry khi conflict và tính idempotent của yêu cầu.

Với shared state phân tán, hãy xác định consistency (đọc mới nhất hay eventual consistency), atomicity (trường nào đổi cùng nhau), concurrency control (version, compare-and-set, lock hay transaction), failure semantics (timeout trước hay sau commit) và availability policy khi store không truy cập được.

Không nên dùng một shared mutable object trong mọi worker như giải pháp mặc định. Nó có thể trở thành điểm nghẽn, làm tăng network round-trip hoặc tạo một single point of failure.

## 5. So sánh ba phạm vi state

| Tiêu chí | Local state | Keyed state | Shared state |
| --- | --- | --- | --- |
| Ownership logic | Operator instance/worker | Key hoặc key-group | Nhiều worker/operator |
| Nơi lưu thường gặp | RAM của worker, local state backend | State backend phân vùng theo key | Shared store, database, service hoặc shared memory |
| Truy cập | Thường nhanh, không cần network | Nhanh khi key thuộc partition hiện tại | Có thể cần lock, network hoặc transaction |
| Song song | Giữa các instance | Giữa các key/partition | Nhiều worker cùng cạnh tranh state |
| Thứ tự | Theo instance nếu runtime serialize | Có thể tuần tự theo key nếu runtime bảo đảm | Phải định nghĩa bằng transaction/version/lock |
| Scale out | Tạo thêm instance, mỗi instance có state riêng | Chia key/partition và redistribute state | Tăng năng lực shared store hoặc sharding |
| Phục hồi | Cần checkpoint hoặc persistence | Cần snapshot/restore theo key | Tùy durability và replication của store |
| Rủi ro chính | Mất state hoặc state không đồng bộ giữa worker | Hot key, sai partition, state migration | Contention, stale read, conflict, store outage |
| Phù hợp | Counter/cache cục bộ, state trung gian | State nghiệp vụ theo thực thể | Cấu hình chung, quota toàn cục, phối hợp nhiều worker |

Không có loại state nào luôn tốt nhất. Hãy chọn phạm vi nhỏ nhất đáp ứng đúng yêu cầu nhất quán. State càng được chia sẻ rộng thì việc phối hợp càng tốn kém; state càng cục bộ thì việc tổng hợp hoặc đồng bộ giữa các worker càng cần được thiết kế rõ.

## 6. Đồng bộ và tính nhất quán khi cập nhật state

Stateful operator cần xác định điều gì xảy ra khi nhiều sự kiện cùng lúc cập nhật cùng state.

### Serialize theo instance hoặc theo key

Nếu runtime bảo đảm một operator instance chỉ xử lý một callback tại một thời điểm, local state có thể được cập nhật tuần tự mà không cần lock ở mỗi field. Nếu nhiều callback chạy đồng thời, cần cơ chế đồng bộ rõ ràng.

Với keyed state, có thể serialize các sự kiện cùng key trong một mailbox hoặc một partition. Các key khác nhau vẫn chạy song song. Cách này thường giữ được tính đúng đắn mà không cần khóa toàn bộ operator.

Không nên giả định runtime nào cũng tự serialize theo key. Hãy kiểm tra hợp đồng scheduler và state API cụ thể.

### Atomic update và lost update

Giả sử hai worker cùng đọc counter bằng 10, mỗi worker tăng 1 rồi ghi lại 11. Kết quả cuối là 11 thay vì 12. Đây là lost update do thao tác đọc-sửa-ghi không nguyên tử.

Các giải pháp gồm serialize cập nhật tại một owner, dùng atomic increment/compare-and-set, transaction và lock ở database, version để phát hiện conflict rồi retry, hoặc phép aggregate có tính kết hợp/giao hoán nếu nghiệp vụ cho phép.

### Idempotency và duplicate event

Trong hệ thống phân tán, retry hoặc redelivery có thể khiến một event được xử lý nhiều lần. Nếu state cộng tiền hoặc tăng counter mỗi lần nhận, duplicate sẽ làm kết quả sai. Cần event ID/idempotency key, deduplication state hoặc transaction kết hợp ghi kết quả và đánh dấu event đã xử lý.

Exactly-once processing cần xem xét toàn bộ đường đi từ source, state backend đến sink. Snapshot state đúng không tự bảo đảm side effect ở hệ thống ngoài chỉ xảy ra một lần. Sink cần transaction, idempotency hoặc giao thức commit phù hợp.

## 7. Vòng đời state: tạo, hết hạn, checkpoint và phục hồi

State không chỉ cần được cập nhật đúng; nó còn cần được tạo và xóa đúng thời điểm.

### Khởi tạo và xóa state

- State cục bộ có thể được tạo khi operator instance khởi động.
- Keyed state thường được tạo khi key xuất hiện lần đầu hoặc khi runtime cấp state handle.
- Shared state có thể được khởi tạo bằng migration, seed data hoặc quy trình quản trị.
- State có thể hết hạn theo TTL, bị xóa khi thực thể kết thúc vòng đời hoặc được compact khi không còn cần thiết.

TTL cần gắn với ý nghĩa nghiệp vụ. Xóa state quá sớm có thể khiến sự kiện đến muộn bị coi là mới; giữ state vô hạn có thể làm tăng bộ nhớ và chi phí snapshot.

### Checkpoint

Checkpoint chụp một điểm nhất quán của state để hệ thống có thể khôi phục sau lỗi. Trong một dataflow runtime, checkpoint thường cần phối hợp state của operator với vị trí/offset của source và trạng thái các phần tử đang truyền giữa operator.

```mermaid
flowchart TD
    A["Source offsets"] --> C["Checkpoint coordinator"]
    B["Operator state"] --> C
    D["In-flight / channel state"] --> C
    C --> S["Durable checkpoint"]
    S --> R["Restore sau lỗi"]
```

Nếu chỉ snapshot state mà không ghi nhận tiến độ source hoặc dữ liệu đang trên đường truyền theo một giao thức nhất quán, khôi phục có thể bỏ sót hoặc xử lý trùng sự kiện.

### Restore và rebalancing

Khi worker restart, runtime có thể khôi phục local/operator state từ checkpoint. Khi partition được chuyển sang worker khác, keyed state tương ứng phải được di chuyển hoặc nạp lại vào owner mới. Điều này cần định danh operator và state ổn định, key/partition mapping được quản lý, snapshot có version và schema tương thích, quy tắc xử lý sự kiện trong lúc chuyển partition, và tránh hai worker cùng sở hữu một key ngoài ý muốn.

Shared state có thể được lưu bền trong database, nhưng vẫn cần xử lý connection recovery, transaction đang dở, lock hết hạn và retry sau timeout.

### Schema evolution

Khi cấu trúc state thay đổi, checkpoint cũ có thể không đọc được bằng code mới. Cần version hóa schema, default cho field mới, migration hoặc compatibility policy. Không nên thay đổi kiểu dữ liệu state mà không có kế hoạch chuyển đổi và kiểm tra restore.

## 8. State trong cửa sổ và xử lý theo thời gian

Windowed processing là ví dụ phổ biến của keyed state. Hệ thống giữ các phần tử hoặc aggregate cho từng key và từng cửa sổ:

```text
state[(customerId, windowStart)] = {
    count,
    totalAmount,
    maxEventTime
}
```

Khi watermark vượt ngưỡng đóng cửa sổ, operator có thể phát kết quả và xóa state theo chính sách. Nếu cho phép late event, cửa sổ có thể được cập nhật hoặc phát kết quả điều chỉnh.

State cửa sổ cần quản lý key và window identity, event-time timestamp và watermark, trigger/timer, allowed lateness, chính sách phát kết quả, TTL/cleanup và checkpoint của state/timer.

Nếu một key tạo quá nhiều cửa sổ hoặc event đến muộn liên tục, state có thể tăng nhanh. Cần giới hạn lateness, TTL và theo dõi số window đang mở.

## 9. Chọn phạm vi state theo yêu cầu

Trước khi chọn nơi lưu, hãy trả lời:

1. State thuộc về một worker, một key nghiệp vụ hay toàn bộ ứng dụng?
2. Những sự kiện nào bắt buộc cập nhật state theo thứ tự?
3. Nhiều worker có cần đọc/ghi cùng lúc không?
4. Độ trễ đọc/ghi tối đa chấp nhận được là bao nhiêu?
5. Mất state khi restart có chấp nhận được không?
6. Có thể tính lại state từ event log hay phải snapshot?
7. State có TTL hoặc vòng đời kết thúc rõ ràng không?
8. Khi scale out hoặc thay partition count, state được di chuyển thế nào?

| Nhu cầu | Phạm vi nên cân nhắc |
| --- | --- |
| Đếm số bản ghi mà một worker đã xử lý | Local state |
| Theo dõi số dư riêng từng tài khoản | Keyed state theo accountId |
| Tính rolling count theo từng thiết bị | Keyed state theo deviceId và window |
| Chia sẻ cấu hình đọc nhiều, cập nhật ít | Config store dùng chung kết hợp cache/version |
| Giới hạn request toàn hệ thống | Shared atomic store hoặc quota service |
| Tổng số sự kiện toàn pipeline | Local partial counters rồi aggregate, hoặc metrics backend |
| Chống xử lý trùng trên nhiều worker | Deduplication state theo event ID, có persistence/checkpoint |

Đôi khi giải pháp tốt là kết hợp: local cache cho đọc nhanh, keyed state cho logic theo thực thể, và shared store làm nguồn dữ liệu có thẩm quyền. Khi đó cần version/invalidation để cache không làm sai tính nhất quán.

## 10. Ví dụ tổng hợp: ba phạm vi state trong một pipeline

Giả sử hệ thống nhận giao dịch từ nhiều tài khoản:

```mermaid
flowchart LR
    S["Transaction source"] --> K["Partition by accountId"]
    K --> W["Account processor"]
    W <--> KS[("Keyed balance state")]
    W --> L["Local metrics counter"]
    W --> SH["Shared risk limits"]
    KS --> O["Transaction result"]
    SH --> W
```

- **Local metrics counter:** mỗi worker đếm số giao dịch nó xử lý. Các counter có thể được export rồi cộng để quan sát toàn hệ thống.
- **Keyed balance state:** mỗi accountId có số dư và version riêng. Giao dịch cùng tài khoản phải được cập nhật theo đúng quy tắc thứ tự.
- **Shared risk limits:** nhiều worker đọc hạn mức chung hoặc kiểm tra quota. Cập nhật quota cần atomic operation/transaction nếu không được phép vượt giới hạn do race condition.

Nếu một worker restart, local metrics có thể được khôi phục hoặc reset tùy mục đích đo; keyed balance cần checkpoint/restore; shared risk limit phải còn bền trong shared store. Một chính sách phục hồi không nhất thiết giống nhau cho cả ba loại state.

## 11. Kiểm thử và quan sát state

Test stateful pipeline cần kiểm tra cả giá trị lẫn vòng đời:

| Ca kiểm thử | Điều cần xác minh |
| --- | --- |
| Hai event cùng key | State được cập nhật theo đúng thứ tự/atomicity |
| Hai key khác nhau | Có thể xử lý song song mà không trộn state |
| Duplicate event | Không cộng hoặc áp dụng side effect hai lần ngoài ý muốn |
| Worker restart | State restore đúng từ checkpoint |
| Rebalance/partition migration | Key vẫn có một owner hợp lệ và state không mất |
| TTL hết hạn | State được xóa đúng thời điểm nghiệp vụ |
| Late event | Window/state được cập nhật theo allowed lateness |
| Concurrent shared update | Không có lost update hoặc vượt quota |
| Shared store timeout | Retry/fallback không tạo cập nhật trùng |
| Schema mới đọc checkpoint cũ | Migration/compatibility hoạt động |

Các metric nên theo dõi gồm số key và kích thước state theo operator/partition, state read/write latency, checkpoint duration/size/failure rate, restore duration, TTL eviction, hot key/partition skew, lock wait/conflict/retry, shared store availability và stale-read rate, duplicate/dedup hit rate.

Đừng chỉ theo dõi tổng kích thước state. Một partition có thể nhỏ về byte nhưng có một hot key tạo contention lớn; ngược lại, nhiều key nhỏ có thể làm metadata và checkpoint overhead tăng.

## 12. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Coi local state là state toàn hệ thống | Mỗi worker có giá trị khác nhau | Aggregate hoặc dùng shared store có hợp đồng rõ |
| Dùng shared mutable state cho mọi cập nhật | Contention và bottleneck | Chuyển state theo key hoặc aggregate cục bộ |
| Chọn key không đúng thực thể | Cập nhật cùng thực thể bị tách hoặc nhiều thực thể bị khóa chung | Chọn key theo đơn vị nhất quán nghiệp vụ |
| Giả định keyed state luôn được serialize | Race condition khi runtime cho phép callback đồng thời | Xác nhận scheduler semantics hoặc đồng bộ |
| Dùng ConcurrentHashMap thay cho transaction nghiệp vụ | Các bước đọc-sửa-ghi vẫn có thể race | Atomic operation, lock hoặc transaction |
| Không checkpoint state | Restart làm mất dữ liệu đã tích lũy | Snapshot/persistence và restore |
| Checkpoint state nhưng không phối hợp source progress | Có thể mất hoặc xử lý trùng event | Consistent checkpoint với source/channel state |
| TTL quá ngắn hoặc không có TTL | Mất state cần thiết hoặc state tăng vô hạn | Chọn TTL theo vòng đời nghiệp vụ |
| Không xử lý hot key | Một partition trở thành bottleneck | Tối ưu key strategy hoặc partial aggregation |
| Retry shared update không idempotent | Counter/balance bị cập nhật trùng | Idempotency key và transaction |

## 13. Bài tập tự kiểm tra

**Câu 1.** Ba worker có ba counter cục bộ lần lượt là 20, 30 và 50. Có thể đọc counter của Worker 1 rồi coi đó là tổng toàn hệ thống không?

*Đáp án:* Không. Đó chỉ là số sự kiện Worker 1 xử lý. Muốn có tổng cần aggregate các counter hoặc dùng metrics/state store có phạm vi phù hợp.

**Câu 2.** Các giao dịch cùng accountId phải cập nhật số dư theo thứ tự. Nên tổ chức state thế nào?

*Đáp án:* Dùng keyed state theo accountId, định tuyến cùng key về cùng partition logic và bảo đảm cập nhật được serialize/atomic theo hợp đồng runtime.

**Câu 3.** ConcurrentHashMap trong JVM có tự chia sẻ state sang một worker trên máy khác không?

*Đáp án:* Không. Nó chỉ chia sẻ trong cùng tiến trình/JVM. State giữa các máy cần store hoặc giao thức phân tán.

**Câu 4.** Hai worker cùng đọc quota còn 1, mỗi worker kiểm tra rồi giảm quota riêng. Điều gì có thể xảy ra?

*Đáp án:* Cả hai có thể cùng chấp nhận yêu cầu và vượt quota. Kiểm tra và giảm quota phải là thao tác atomic trong shared store hoặc được serialize tại một owner.

**Câu 5.** Checkpoint state operator nhưng không lưu tiến độ source. Rủi ro là gì?

*Đáp án:* Sau restore, source có thể phát lại hoặc bỏ qua sự kiện so với state đã khôi phục. Cần checkpoint nhất quán giữa state và source/channel progress.

**Câu 6.** Khi một key không còn hoạt động, vì sao nên có TTL hoặc cleanup policy?

*Đáp án:* Để giải phóng state không còn cần thiết, hạn chế tăng bộ nhớ/checkpoint. TTL phải đủ dài để không xóa sớm state mà sự kiện muộn vẫn cần.

## Ghi nhớ

**Local state** thuộc một operator instance/worker; **keyed state** thuộc một khóa nghiệp vụ và được định tuyến tới partition sở hữu khóa; **shared state** được nhiều worker truy cập qua một cơ chế chia sẻ. Keyed state thường nằm vật lý trên worker nhưng có ownership logic theo key. Shared memory trong một JVM không đồng nghĩa shared state giữa nhiều node.

Hãy chọn phạm vi state theo đơn vị cần nhất quán, xác định cách serialize/atomic update, quản lý key skew và vòng đời, rồi thiết kế checkpoint/restore cùng retry/idempotency. Khi ownership và consistency được mô tả rõ, pipeline có thể xử lý song song giữa các key mà vẫn giữ đúng trạng thái của từng thực thể và phục hồi được sau sự cố.
