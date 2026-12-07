# Nút không trạng thái và nút có trạng thái

Trong một đồ thị dataflow, mỗi node nhận dữ liệu từ một hoặc nhiều cạnh, thực hiện một phép biến đổi rồi phát kết quả cho node tiếp theo. Có node chỉ cần nhìn dữ liệu hiện tại để tạo đầu ra; cũng có node phải nhớ thông tin từ những lần xử lý trước để tính kết quả đúng.

Hai loại node đó được gọi là:

- **Nút không trạng thái (stateless node):** kết quả của một lần xử lý phụ thuộc vào input hiện tại và cấu hình cố định của node, không phụ thuộc vào dữ liệu đã xử lý ở những lần trước.
- **Nút có trạng thái (stateful node):** kết quả hoặc hành vi của lần xử lý hiện tại phụ thuộc vào input hiện tại **và state được giữ lại** từ các lần xử lý trước.

Phân biệt này ảnh hưởng trực tiếp đến khả năng song song hóa, retry, phân vùng dữ liệu, bộ nhớ, checkpoint, phục hồi sau lỗi và cách triển khai feedback. Một node stateless thường dễ mở rộng theo số worker; một node stateful cần xác định state thuộc về key, partition, window hay toàn bộ operator, đồng thời bảo đảm các lần cập nhật state được phối hợp đúng.

Bài học thuộc chương **Trạng thái và phản hồi** của module `DATAFLOW_PROGRAMMING`. Nội dung tập trung vào ngữ nghĩa của stateless/stateful, vòng đời state, xử lý theo key, quản lý đồng thời và khôi phục state trong pipeline.

## 1. Hai loại node khác nhau ở dữ liệu được giữ giữa các lần xử lý

Xét pipeline nhận sự kiện thanh toán:

```mermaid
flowchart LR
    S["Payment events"] --> V["Validate"]
    V --> N["Normalize"]
    N --> A["Aggregate by account"]
    A --> O["Output totals"]
```

Node `Validate` và `Normalize` có thể xử lý từng event độc lập. Nếu cùng một event được đưa vào với cùng cấu hình, kết quả kiểm tra và chuẩn hóa không cần biết event trước đó là gì. Đây là cách xử lý stateless.

Node `Aggregate by account` phải nhớ tổng hiện tại của từng tài khoản. Khi nhận một event mới, nó đọc tổng cũ, cộng số tiền mới rồi lưu tổng mới. Đây là xử lý stateful.

| Tiêu chí | Stateless node | Stateful node |
|---|---|---|
| Dữ liệu cần cho một lần xử lý | Input hiện tại và cấu hình | Input hiện tại, state trước đó và cấu hình |
| Bộ nhớ nghiệp vụ giữa các lần xử lý | Không cần | Có |
| Ví dụ | Parse, validate, normalize, map, filter | Count, sum, join, dedup, window aggregate |
| Song song hóa | Thường dễ hơn | Cần phân chia hoặc đồng bộ state |
| Retry | Dễ tái tính nếu phép biến đổi thuần | Phải xét state đã cập nhật hay chưa |
| Phục hồi | Thường chỉ cần phát lại input | Cần khôi phục state cùng tiến độ input |
| Vòng đời | Thường gắn với từng input | Cần tạo, cập nhật, hết hạn và dọn state |

**Stateless không có nghĩa node không dùng RAM.** Node vẫn có thể có buffer, cấu hình, connection pool hoặc cache kỹ thuật. Ý nghĩa ở đây là kết quả nghiệp vụ của một input không phụ thuộc vào lịch sử input đã xử lý.

Tương tự, **stateful không đồng nghĩa state phải nằm trong RAM hoặc phải tồn tại vĩnh viễn**. State có thể nằm trong bộ nhớ, state store, database hoặc snapshot; thời hạn giữ phụ thuộc vào yêu cầu nghiệp vụ.

## 2. Stateless node: biến đổi độc lập trên từng input

Một phép biến đổi stateless thường có dạng:

```text
output = f(input, configuration)
```

Ví dụ:

- Chuẩn hóa chuỗi thành chữ thường.
- Kiểm tra số tiền dương.
- Chuyển đơn vị đo.
- Chọn trường cần thiết từ record.
- Lọc event theo một điều kiện cố định.
- Parse JSON thành một kiểu dữ liệu có cấu trúc.

```mermaid
flowchart LR
    A["Input 1"] --> F["Stateless transform"]
    B["Input 2"] --> F
    C["Input 3"] --> F
    F --> O1["Output 1"]
    F --> O2["Output 2"]
    F --> O3["Output 3"]
```

Các input có thể được xử lý trên nhiều worker vì không cần cập nhật chung một state nghiệp vụ. Nếu phép biến đổi là thuần (pure function), cùng input và cấu hình sẽ tạo cùng output, không có side effect bên ngoài.

### 2.1. Stateless không nhất thiết là một-một

Một node stateless có thể có các dạng cardinality khác nhau:

| Dạng | Hành vi | Ví dụ |
|---|---|---|
| 1 → 1 | Một input tạo một output | Chuẩn hóa record |
| 1 → 0 hoặc 1 | Có thể loại input | Filter event không hợp lệ |
| 1 → N | Một input tạo nhiều output | Tách đơn hàng thành các dòng |
| N → M | Kết hợp input trong cùng invocation | Parse một batch thành nhiều record |

Một phép biến đổi trên từng batch vẫn có thể stateless nếu kết quả của batch chỉ phụ thuộc vào chính batch đó và cấu hình, không dựa trên các batch đã xử lý trước.

### 2.2. Tính thuần và side effect

Một hàm stateless có thể vẫn tạo side effect nếu nó ghi log, gọi API hoặc ghi database. Khi đó, dù không giữ state nội bộ giữa các lần gọi, thao tác bên ngoài có thể thay đổi hệ thống.

Ví dụ node gửi email theo input không cần state nội bộ, nhưng retry cùng input có thể gửi email hai lần. Vì vậy cần phân biệt:

- **Stateless về state xử lý:** không giữ dữ liệu nghiệp vụ từ lần gọi trước.
- **Pure function:** không có side effect và cùng input/configuration cho cùng output.
- **Idempotent operation:** gọi lặp lại cùng thao tác không làm thay đổi kết quả cuối ngoài lần đầu.

Ba thuộc tính này có liên quan nhưng không đồng nghĩa.

## 3. Stateful node: kết quả phụ thuộc state trước đó

Một node stateful có thể được mô tả bằng hai hàm:

```text
(newState, output) = step(oldState, input)
```

Node đọc state hiện tại, xử lý input, sau đó cập nhật state và có thể phát output.

Ví dụ bộ đếm:

```text
state = 0

on each event:
    state = state + 1
    emit(state)
```

Với input gồm ba event, output lần lượt là 1, 2, 3. Nếu chỉ đưa event thứ ba vào một node mới có state bằng 0, output sẽ là 1, không phải 3. Muốn tiếp tục đúng cần khôi phục state trước đó hoặc replay đủ input theo cùng thứ tự.

```mermaid
flowchart LR
    I["Input event"] --> P["Stateful node"]
    S["Previous state"] --> P
    P --> O["Output"]
    P --> N["Updated state"]
    N -->|"Next firing"| P
```

Một số ví dụ stateful phổ biến:

- Tổng tiền theo tài khoản.
- Đếm số event theo cửa sổ thời gian.
- Ghi nhớ event ID đã xử lý để dedup.
- Join event đơn hàng với event thanh toán đang chờ.
- Giữ trạng thái phiên người dùng.
- Tính trung bình trượt hoặc EMA.
- Bộ điều khiển dùng kết quả vòng trước làm input tiếp theo.

Stateful node có thể không phát output ở mọi lần nhận input. Ví dụ window aggregate chỉ phát khi đủ điều kiện trigger hoặc khi window được chốt.

## 4. State cần có phạm vi rõ ràng

Câu hỏi đầu tiên khi thiết kế stateful node là: **state này thuộc về ai hoặc phạm vi dữ liệu nào?**

| Phạm vi state | Ví dụ | Cách phân chia |
|---|---|---|
| Toàn operator | Tổng số event của toàn pipeline | Một owner hoặc cơ chế tổng hợp phân tán |
| Theo key | Tổng tiền theo `accountId` | Partition theo key |
| Theo key và window | Tổng theo tài khoản trong từng 5 phút | Key + window |
| Theo session | Trạng thái tương tác của một phiên | Session ID và timeout |
| Theo partition | Offset, bộ đếm hoặc state cục bộ của shard | Partition ownership |
| Theo process instance | Cache tạm của một worker | Không tự chia sẻ giữa instance |

Nếu state được định nghĩa theo `accountId`, mọi event cần cập nhật cùng tài khoản phải đi tới cùng owner hoặc được phối hợp bằng một store có thao tác nguyên tử. Nếu hai worker cùng giữ một bản tổng riêng cho cùng tài khoản, mỗi worker có thể tạo ra một kết quả cục bộ đúng nhưng tổng toàn hệ thống lại sai hoặc thiếu.

### 4.1. Keyed state

Một mô hình phổ biến là:

```text
state[key] = value
```

Khi event có `accountId = AC-7`, node chỉ đọc và cập nhật state của key `AC-7`. Những tài khoản khác có thể xử lý độc lập nếu chúng không chia sẻ ràng buộc nghiệp vụ.

```mermaid
flowchart TD
    E["Payment event"] --> K["Extract accountId"]
    K --> P["Partition by key"]
    P --> W1["Worker 1<br/>state AC-1, AC-2"]
    P --> W2["Worker 2<br/>state AC-7, AC-8"]
    P --> W3["Worker 3<br/>state AC-9"]
```

Partitioning theo key giúp mở rộng state và giữ thứ tự cập nhật cho cùng key, nhưng cần xử lý key nóng, rebalance và chuyển state khi worker thay đổi.

## 5. State lifecycle: tạo, cập nhật, hết hạn và xóa

State không thể được giữ vô thời hạn nếu số key hoặc số window tăng liên tục. Một stateful node cần quy định vòng đời:

1. **Create:** state được tạo khi key/window/session xuất hiện lần đầu.
2. **Update:** state thay đổi theo từng input hoặc trigger.
3. **Read:** state được dùng để tính output hoặc quyết định xử lý.
4. **Expire:** state không còn hợp lệ theo thời gian hoặc quy tắc nghiệp vụ.
5. **Cleanup:** state được xóa khỏi memory/store sau khi không còn cần.
6. **Restore:** state được khôi phục sau restart hoặc di chuyển partition.

Ví dụ state dedup có thể giữ event ID trong 24 giờ. State window có thể được dọn sau khi watermark vượt qua window end cộng allowed lateness. State tài khoản có thể phải giữ lâu hơn vì tổng số dư là dữ liệu nghiệp vụ.

### 5.1. TTL và window không giống nhau

- **TTL (Time To Live):** thời hạn một entry được giữ, có thể tính từ lúc cập nhật gần nhất hoặc lúc tạo.
- **Window:** phạm vi dữ liệu theo quy tắc thời gian/khóa, ví dụ 10:00–10:05.
- **Watermark:** tín hiệu tiến độ event time để quyết định khi nào window có thể được chốt hoặc dọn state.
- **Session timeout:** khoảng im lặng hoặc điều kiện nghiệp vụ để kết thúc một session.

Không dùng TTL processing-time ngắn để thay cho allowed lateness nếu dữ liệu được phân loại theo event time. Một event đến muộn vẫn có thể thuộc window cũ; dọn state quá sớm làm hệ thống không thể cập nhật kết quả đúng theo chính sách.

## 6. State có thể là scalar, collection hoặc cấu trúc phức tạp

Một stateful node không chỉ giữ một con số. Cấu trúc state phụ thuộc phép tính:

| Phép tính | State có thể giữ | Lưu ý |
|---|---|---|
| Count | Số nguyên | Dễ cập nhật tăng |
| Sum | Tổng hiện tại | Cần xử lý overflow và correction |
| Average | Sum + count | Không chỉ lưu average nếu cần cập nhật/xóa |
| Dedup | Tập event ID hoặc index | Cần TTL/capacity |
| Join | Event đang chờ theo key | Cần timeout/window |
| Sliding window | Queue/ring buffer và aggregate | Dữ liệu cũ phải được loại đúng |
| Session | Trạng thái và thời điểm hoạt động gần nhất | Session có thể gộp/tách khi event đến muộn |
| Feedback | State vòng trước | Seed và thứ tự cập nhật rất quan trọng |

State càng giàu cấu trúc thì chi phí memory, serialization, checkpoint và migration càng cao. Nên giữ đúng thông tin cần thiết để tính output, đồng thời xác định cách tái tạo hoặc phục hồi state.

## 7. Stateless và stateful ảnh hưởng tới song song hóa

Với node stateless, các input thường có thể xử lý độc lập:

```mermaid
flowchart TD
    I["Input stream"] --> D["Distribute"]
    D --> W1["Worker 1"]
    D --> W2["Worker 2"]
    D --> W3["Worker 3"]
    W1 --> M["Merge outputs"]
    W2 --> M
    W3 --> M
```

Nếu output không phụ thuộc thứ tự và không có side effect cần tuần tự, việc tăng worker thường đơn giản hơn.

Với stateful node, song song hóa cần xem xét:

- **State ownership:** worker nào có quyền cập nhật key?
- **Ordering:** event cùng key có cần xử lý theo thứ tự không?
- **Atomicity:** hai lần cập nhật cùng lúc có thể ghi đè nhau không?
- **Hot key:** một key có nhận quá nhiều event khiến một partition nghẽn không?
- **Migration:** state được chuyển khi scale out/in ra sao?
- **Consistency:** output có phản ánh state đã commit hay mới chỉ là cập nhật trong memory?

### 7.1. Concurrency không tự an toàn cho state

Một `HashMap` dùng chung giữa nhiều thread không an toàn nếu có ghi đồng thời. Đổi sang `ConcurrentHashMap` giúp bảo vệ cấu trúc map, nhưng không tự làm cho một chuỗi thao tác nhiều bước trở thành transaction nguyên tử.

Ví dụ:

```java
long current = totals.get(accountId);
totals.put(accountId, current + amount);
```

Hai thread có thể cùng đọc một giá trị cũ rồi ghi đè nhau. Có thể dùng `merge`, `compute`, atomic operation hoặc lock theo key để thực hiện cập nhật nguyên tử. Nhưng nếu cần phối hợp với database hoặc phát event, phải xét transaction và ordering ở cấp rộng hơn.

## 8. Retry và phục hồi khác nhau giữa hai loại node

Stateless node thường có thể chạy lại trên cùng input để tạo lại output, miễn là phép biến đổi xác định và không gây side effect không được bảo vệ.

Stateful node phức tạp hơn. Giả sử node nhận event E, tăng tổng từ 100 lên 150 rồi process crash trước khi xác nhận nguồn. Khi event E được phát lại:

- Nếu state 150 đã được lưu bền vững, xử lý lại có thể tạo 200 — sai.
- Nếu state 150 chưa được commit, replay từ state 100 có thể tạo lại 150 — đúng.
- Nếu state và offset/checkpoint được khôi phục không nhất quán, hệ thống có thể bỏ event hoặc áp dụng event hai lần.

Cần phối hợp state với tiến độ nguồn:

```mermaid
flowchart LR
    I["Input + offset"] --> P["Stateful operator"]
    P --> S["State update"]
    P --> O["Output / sink"]
    S --> C["Checkpoint"]
    O --> C
```

Checkpoint thường cần ghi state và vị trí input tương ứng trong một ranh giới nhất quán. Sink bên ngoài cũng cần transaction, idempotency hoặc giao thức commit để tránh side effect lặp. Chỉ bật checkpoint không tự đảm bảo exactly-once xuyên mọi hệ thống.

### 8.1. Idempotency và dedup

Nếu cùng một event có thể được phát lại, node có thể dùng `eventId` để nhận diện event đã xử lý. Tuy nhiên, thao tác kiểm tra event ID, cập nhật aggregate và ghi kết quả cần có tính nguyên tử hoặc cơ chế phục hồi tương đương. Nếu ba thao tác tách rời, crash giữa chúng vẫn tạo khoảng trống lỗi.

## 9. Feedback là một dạng state dependency

Một vòng feedback dùng output của vòng trước làm input cho vòng sau:

```mermaid
flowchart LR
    I["Input x(k)"] --> P["Process"]
    P --> O["Output y(k)"]
    P --> D["Delay / state"]
    D -->|"y(k) làm state vòng sau"| P
```

Ví dụ:

```text
state(k+1) = f(state(k), input(k))
```

State khởi tạo (seed) cần được xác định để vòng đầu có thể chạy. Nếu process đọc state trước khi bất kỳ process nào phát seed, chu trình có thể deadlock. Khi mạng chạy, mỗi cập nhật state cần theo đúng thứ tự token/phiên bản.

Feedback state khác cache: state phản hồi là một phần ngữ nghĩa phép tính; nếu thay đổi hoặc mất state, kết quả các vòng sau có thể thay đổi. Cache thường là tối ưu có thể tái tạo. Vì vậy, không nên dùng cache hết hạn làm nguồn duy nhất cho state phản hồi cần chính xác.

## 10. Ví dụ Java 17: stateless normalization và stateful aggregate

Chương trình dưới đây có hai node:

- `normalize` là hàm stateless: kiểm tra và chuẩn hóa từng event độc lập.
- `AccountTotalNode` là node stateful: giữ tổng theo `accountId`, cập nhật mỗi khi nhận một event mới.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class ProcessingStateDemo {
    record PaymentEvent(
            String eventId,
            String accountId,
            long amountMinor) {}

    record NormalizedPayment(
            String eventId,
            String accountId,
            long amountMinor) {}

    // Stateless: output chỉ phụ thuộc input hiện tại.
    static NormalizedPayment normalize(PaymentEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()
                || event.accountId() == null || event.accountId().isBlank()
                || event.amountMinor() <= 0) {
            throw new IllegalArgumentException("Payment event không hợp lệ");
        }

        return new NormalizedPayment(
                event.eventId().trim(),
                event.accountId().trim().toUpperCase(),
                event.amountMinor()
        );
    }

    // Stateful: state được giữ giữa các lần accept.
    static final class AccountTotalNode {
        private final Map<String, Long> totals = new HashMap<>();

        // Ví dụ xử lý tuần tự; synchronized bảo vệ cập nhật trong JVM này.
        synchronized long accept(NormalizedPayment payment) {
            return totals.merge(
                    payment.accountId(),
                    payment.amountMinor(),
                    Math::addExact
            );
        }

        synchronized Map<String, Long> snapshot() {
            return Map.copyOf(totals);
        }
    }

    public static void main(String[] args) {
        List<PaymentEvent> input = List.of(
                new PaymentEvent("EV-1", "ac-7", 100_000),
                new PaymentEvent("EV-2", "ac-8", 50_000),
                new PaymentEvent("EV-3", "AC-7", 25_000)
        );

        AccountTotalNode aggregate = new AccountTotalNode();

        for (PaymentEvent event : input) {
            NormalizedPayment normalized = normalize(event);
            long currentTotal = aggregate.accept(normalized);

            System.out.println(
                    normalized.accountId() + " total=" + currentTotal);
        }

        System.out.println("State keys=" + aggregate.snapshot().size());
    }
}
```

Lưu thành `ProcessingStateDemo.java`, sau đó chạy `javac ProcessingStateDemo.java` và `java ProcessingStateDemo` (Java 17 trở lên). Kết quả:

```text
AC-7 total=100000
AC-8 total=50000
AC-7 total=125000
State keys=2
```

**Điều ví dụ thể hiện:**

- Cùng một event đưa vào `normalize` luôn tạo cùng bản ghi chuẩn hóa, không cần biết event trước đó.
- `AccountTotalNode` giữ map giữa các lần gọi. Event thứ ba cập nhật tổng AC-7 từ 100.000 lên 125.000.
- State được phân chia theo `accountId`; hai tài khoản có tổng độc lập.
- `Math.addExact` phát hiện overflow thay vì âm thầm làm sai tổng.
- `synchronized` bảo vệ thao tác trong một instance JVM. Nó không chia sẻ state giữa nhiều process và không thay thế transaction hoặc checkpoint.

Ví dụ không có dedup, persistence, TTL hay xử lý event đến sai thứ tự. Nếu EV-1 được phát lại, tổng sẽ tăng thêm lần nữa. Hệ thống thật cần idempotency/dedup và cơ chế lưu state phù hợp với delivery semantics.

## 11. State migration khi scale out hoặc scale in

Khi tăng số worker, key có thể được phân phối lại. Nếu state chỉ nằm trong memory của worker cũ, worker mới không thể tiếp tục xử lý đúng key nếu chưa nhận state tương ứng.

Một quy trình migration thường gồm:

1. Xác định partition/key sẽ chuyển.
2. Ngừng giao event mới cho owner cũ hoặc tạo ranh giới chuyển giao có thứ tự.
3. Chụp state và tiến độ input nhất quán.
4. Chuyển state sang owner mới.
5. Khôi phục state, timers và metadata cần thiết.
6. Chuyển traffic/ownership sau khi worker mới sẵn sàng.
7. Theo dõi duplicate, late event, ordering và lag trong giai đoạn chuyển.

Với state lớn, việc di chuyển có thể tốn network và gây pause. Có thể cần incremental snapshot hoặc chia partition nhỏ hơn. Nếu state không thể di chuyển, phải xem lại cách phân vùng hoặc dùng một store dùng chung.

## 12. Kiểm soát kích thước state

Stateful node cần giới hạn bộ nhớ và vòng đời:

- TTL theo key hoặc window.
- Giới hạn số key/entry.
- Giới hạn bytes hoặc kích thước collection.
- Watermark và allowed lateness cho window.
- Cleanup khi session kết thúc.
- Spill-to-disk hoặc durable state store.
- Backpressure khi state gần capacity.
- Cảnh báo key nóng và cardinality bất thường.

Ví dụ nếu một node nhận 2.000 key mới mỗi giây và giữ mỗi key trong 15 phút:

```text
active keys ≈ 2.000 × 900 = 1.800.000 keys
```

Nếu mỗi entry tốn trung bình 120 byte, payload/state cơ bản đã khoảng 216 MB, chưa tính overhead của map, object, allocator và checkpoint. Đây chỉ là ước lượng; cần đo trên runtime thực tế.

Không nên eviction state còn cần cho correctness chỉ vì bộ nhớ đầy. Nếu eviction làm mất khả năng dedup hoặc tổng hợp, retry/late event có thể tạo kết quả sai. Khi không đủ capacity, cần backpressure, durable store hoặc từ chối tải theo chính sách.

## 13. Quan sát và kiểm thử stateful node

Các chỉ số nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| Active keys | Số key đang có state |
| State bytes | Dung lượng state theo node/partition |
| State age | Tuổi của entry hoặc window |
| Updates per key | Mức tập trung tải và hot key |
| Expired/evicted entries | Số state hết hạn hoặc bị loại |
| Checkpoint duration/size | Chi phí lưu state |
| Restore duration | Thời gian phục hồi sau lỗi |
| State migration bytes/time | Chi phí scale/rebalance |
| Duplicate/conflict count | Event bị phát lại hoặc cùng key nhưng payload khác |
| Late-event count | Sự kiện đến sau watermark/window policy |

Các nhóm test hữu ích:

1. **Stateless repeatability:** cùng input/configuration tạo cùng output.
2. **State transition:** input theo thứ tự cho state/output mong đợi.
3. **Key isolation:** event của key này không làm thay đổi state key khác.
4. **Concurrency:** cập nhật đồng thời không làm mất increment.
5. **Duplicate/replay:** event phát lại không tạo side effect lặp nếu hợp đồng yêu cầu dedup.
6. **Expiry:** state hết hạn đúng theo TTL/window.
7. **Checkpoint/restore:** khôi phục state và input progress tạo cùng kết quả.
8. **Migration:** chuyển partition không bỏ sót hoặc xử lý lặp ngoài hợp đồng.
9. **Failure between steps:** thử crash giữa state update, sink commit và ACK/checkpoint.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi mọi node là stateless | Bỏ qua state cần cho aggregate/join | Xác định state dependency trước khi triển khai |
| Giữ state toàn cục không có key/partition | Khó mở rộng và dễ contention | Chọn scope và ownership rõ |
| Mỗi worker giữ bản state riêng cho cùng key | Kết quả phân tán không nhất quán | Partition theo key hoặc store dùng chung |
| Dùng `ConcurrentHashMap` nhưng cập nhật nhiều bước | Race condition và lost update | Atomic compute/transaction |
| Không có TTL hoặc cleanup | State tăng theo thời gian | Vòng đời state và capacity rõ |
| Dùng processing-time TTL thay event-time policy | Dọn state khi late event vẫn hợp lệ | Window/watermark/allowed lateness |
| Retry stateful event mà không dedup | Aggregate hoặc side effect tăng hai lần | Idempotency và transaction |
| Checkpoint state không khớp offset | Mất hoặc xử lý lặp event | Snapshot state và input progress nhất quán |
| Scale worker nhưng không migrate state | Worker mới thiếu state | Drain, snapshot, restore và ownership handoff |
| Dùng cache làm nguồn state duy nhất | Cache eviction làm thay đổi kết quả | Durable state store khi correctness yêu cầu |

## 15. Quy trình quyết định node cần stateless hay stateful

Khi thiết kế một phép biến đổi, hãy trả lời:

1. Output có thể được tính chỉ từ input hiện tại và cấu hình không?
2. Phép tính có cần biết event trước, tổng hiện tại, event đã thấy hay trạng thái phiên không?
3. Nếu cần state, state thuộc về toàn operator, key, partition, window hay session?
4. Event cùng key có cần giữ thứ tự không?
5. State được tạo, cập nhật, hết hạn và cleanup theo quy tắc nào?
6. State có cần tồn tại qua restart hoặc scale migration không?
7. Retry/replay có thể áp dụng cùng input lần thứ hai không? Cần idempotency/dedup ở đâu?
8. Có thể song song hóa giữa các key mà vẫn giữ tính đúng đắn không?
9. Capacity, checkpoint size, restore time và hot key được quan sát thế nào?

Nếu một phép tính cần state, hãy định nghĩa state transition và lifecycle như một phần của hợp đồng node. Đừng để state xuất hiện ngầm trong biến static, cache hoặc collection không có chính sách ownership và phục hồi.

## 16. Bài tập vận dụng

Một pipeline xử lý các event thanh toán có `eventId`, `accountId`, `amountMinor` và `occurredAt`. Pipeline gồm:

- Node A: kiểm tra `amountMinor > 0`.
- Node B: chuẩn hóa `accountId`.
- Node C: tính tổng tiền theo `accountId`.
- Node D: bỏ qua event đã xử lý.
- Node E: xuất tổng theo cửa sổ 5 phút.

**Câu hỏi:**

1. Node A và B có thể là stateless không? Vì sao?
2. Node C cần state gì và scope nào?
3. Node D cần giữ state gì? Có thể chỉ giữ state trong memory của một worker không nếu event có thể tới nhiều worker?
4. Node E cần giữ những thông tin nào để cập nhật tổng theo window?
5. Nếu event cùng account đến đồng thời trên hai worker, điều gì có thể xảy ra nếu state được cập nhật bằng thao tác đọc rồi ghi riêng rẽ?
6. Khi scale out và chuyển partition, cần chuyển những gì ngoài giá trị aggregate?
7. Nếu event được phát lại sau checkpoint, làm sao tránh cộng tiền hai lần?

**Đáp án gợi ý:**

1. Có. Kiểm tra và chuẩn hóa từng record có thể phụ thuộc input hiện tại và cấu hình, không cần lịch sử event.
2. Map `accountId → total`, hoặc state theo `(accountId, window)` nếu tổng được phân theo thời gian; cần cập nhật có thứ tự/atomic cho cùng key.
3. Tập event ID hoặc idempotency key cùng retention policy. Nếu nhiều worker có thể nhận cùng event, cần partition ownership chắc chắn hoặc store chia sẻ với thao tác nguyên tử.
4. Key/window boundaries, aggregate hiện tại, số liệu hỗ trợ correction, watermark, allowed lateness, version và timer/metadata cần thiết.
5. Cả hai worker có thể đọc cùng giá trị cũ rồi ghi đè, làm mất một increment. Cần atomic update hoặc một owner cho key.
6. State, timers/window metadata, watermark/offset hoặc input progress, schema/version và ownership metadata.
7. Phối hợp state với checkpoint/offset và sink transaction hoặc dùng event ID/idempotency để xử lý replay an toàn.

### Ghi nhớ

**Stateless node xử lý input độc lập; stateful node kết hợp input với state được giữ lại.** Stateless thường dễ song song hóa và tái chạy; stateful cần scope, key ownership, ordering, lifecycle, capacity và phục hồi rõ ràng. Khi thiết kế dataflow, hãy làm cho state transition và vòng đời state trở thành một phần của hợp đồng node để pipeline có thể mở rộng, replay và khôi phục mà vẫn giữ đúng kết quả.
