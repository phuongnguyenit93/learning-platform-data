# Hợp luồng và giữ nguyên nguồn gốc dữ liệu

Trong **dataflow programming**, một pipeline thường có nhiều nguồn dữ liệu cùng cấp đầu vào cho một nhánh xử lý. Ví dụ, hệ thống bán hàng nhận sự kiện đơn hàng từ một dịch vụ, sự kiện thanh toán từ một broker và thông tin khách hàng từ một API. Để xử lý thống nhất, ta cần **kết hợp (compose/merge) các luồng**. Khi kết hợp, mỗi phần tử vẫn cần mang đủ thông tin để biết nó đến từ đâu, thuộc phân vùng nào, được tạo lúc nào và có thể truy vết về bản ghi gốc nào.

Thông tin đó được gọi là **nguồn gốc dữ liệu (data provenance)** hoặc **lineage**. Nếu chỉ ghép payload rồi bỏ metadata, hệ thống có thể mất khả năng kiểm tra thứ tự theo nguồn, phát hiện trùng, đối soát, điều tra lỗi và giải thích kết quả tổng hợp.

Bài này trình bày các cách kết hợp luồng phổ biến, sự khác nhau giữa merge/concat/zip/join, cách thiết kế metadata nguồn gốc và bảo toàn lineage qua các phép biến đổi. Ta cũng xem xét thứ tự, event time, backpressure, retry và thực thi phân tán, kèm ví dụ Java `Flow` trên JDK 17+.

## 1. Vì sao cần kết hợp nhiều luồng?

Giả sử hệ thống xử lý đơn hàng có ba nguồn:

- **Orders:** đơn hàng được tạo hoặc cập nhật.
- **Payments:** giao dịch thanh toán thành công, thất bại hoặc hoàn tiền.
- **Customers:** thay đổi hồ sơ khách hàng.

Mỗi nguồn có tốc độ, schema, thời gian đến và cơ chế giao nhận khác nhau. Pipeline cần kết hợp chúng để tạo trạng thái đơn hàng và báo cáo:

```mermaid
flowchart LR
    O["Orders stream"] --> M["Merge / Compose"]
    P["Payments stream"] --> M
    C["Customer updates"] --> M
    M --> N["Normalize + Tag"]
    N --> R["Route by event type"]
    R --> A["Update order state"]
    A --> S["Dashboard / Sink"]
```

Đồ thị trên thể hiện một **fan-in**: nhiều luồng đầu vào hội tụ vào một nhánh. Sau khi kết hợp, pipeline phải phân biệt loại sự kiện, nguồn phát và định danh của từng bản ghi. Nếu bỏ metadata, một sự kiện `PAYMENT_REFUNDED` có thể không còn thông tin cần thiết để truy về giao dịch thanh toán ban đầu.

Kết hợp luồng không chỉ là nối các phần tử thành một danh sách. Nó còn cần quy định:

1. Phần tử được đưa vào nhánh chung theo quy tắc nào?
2. Có cần giữ thứ tự của từng nguồn hay thứ tự toàn cục?
3. Bản ghi trùng được giữ, loại hay gộp?
4. Khi một nguồn kết thúc hoặc lỗi, các nguồn còn lại xử lý thế nào?
5. Metadata nào phải đi cùng payload để truy vết và khôi phục?

## 2. Các phép kết hợp luồng không giống nhau

Những API và framework khác nhau có thể dùng tên toán tử hơi khác nhau. Cần đọc rõ hợp đồng về số phần tử, thứ tự, lỗi và completion thay vì chỉ dựa vào tên.

| Phép kết hợp | Ý nghĩa | Điều kiện / kết quả điển hình |
| --- | --- | --- |
| **Merge** | Hợp nhất phần tử từ nhiều nguồn thành một luồng | Phần tử được phát khi nguồn tương ứng có dữ liệu; thứ tự giữa các nguồn thường phụ thuộc thời điểm đến |
| **Concat** | Nối các nguồn theo thứ tự tuần tự | Nguồn sau chỉ bắt đầu được tiêu thụ sau khi nguồn trước hoàn tất |
| **Zip** | Ghép phần tử theo vị trí | Phần tử thứ 1 của A ghép với thứ 1 của B, phần tử thứ 2 với thứ 2; thường dừng khi một nguồn không còn cặp |
| **Join** | Ghép theo khóa hoặc điều kiện tương quan | Cần quy tắc khóa, cửa sổ/thời gian, trạng thái chờ và xử lý phần tử không có đối ứng |
| **Union** | Kết hợp tập hoặc luồng theo ngữ nghĩa của API | Có thể giữ bản ghi trùng hoặc khử trùng; phải xác định rõ semantics |

### 2.1. Merge: hợp nhất theo thời điểm dữ liệu sẵn sàng

Với hai nguồn A và B:

```text
A: A1 ---- A2 -------- A3
B: ---- B1 ---- B2 -------- B3

Merge có thể tạo:
   A1, B1, A2, B2, A3, B3
```

Đây chỉ là một thứ tự đến có thể xảy ra. Nếu B nhanh hơn A, B có thể phát nhiều phần tử trước A. **Merge không tự bảo đảm thứ tự toàn cục theo timestamp hoặc theo nghiệp vụ.** Một số framework giữ thứ tự trong từng upstream, nhưng thứ tự xen kẽ giữa các upstream phụ thuộc lịch thực thi và thời điểm phát.

Merge phù hợp khi downstream có thể xử lý từng sự kiện độc lập hoặc có thể phân loại theo metadata. Nếu cần ghép một đơn hàng với khoản thanh toán tương ứng, chỉ merge hai luồng là chưa đủ; cần một bước join theo `orderId`.

### 2.2. Concat: nối tuần tự

```text
Source A: A1 -- A2 -- A3 -- complete
Source B:                         B1 -- B2 -- complete

Concat:    A1 -- A2 -- A3 -- B1 -- B2 -- complete
```

Concat hữu ích khi cần xử lý nguồn theo thứ tự ưu tiên hoặc đọc nhiều phân đoạn lần lượt. Đổi lại, B phải đợi A kết thúc; nếu A là nguồn không kết thúc, B có thể **không bao giờ được tiêu thụ**. Concat không phù hợp khi mong muốn cả hai nguồn cùng tiến triển.

### 2.3. Zip: ghép theo vị trí

```text
A: A1 ----- A2 ----- A3
B: --- B1 ----- B2

Zip: (A1,B1) -- (A2,B2)
```

Zip thích hợp khi hai luồng có cùng nhịp logic, ví dụ ghép chuỗi giá trị và chuỗi nhãn được tạo theo đúng vị trí. Nếu một nguồn nhanh hơn, toán tử cần buffer phần tử chờ; nếu một nguồn kết thúc sớm, các phần tử dư của nguồn kia có thể không tạo được cặp. Zip **không thay thế join theo khóa**.

### 2.4. Join: ghép theo khóa hoặc thời gian

Với orders và payments:

```text
Orders:   (O1, orderId=101), (O2, orderId=102)
Payments: (P2, orderId=102), (P1, orderId=101)

Join theo orderId:
  (O1, P1), (O2, P2)
```

Hai nguồn đến sai thứ tự vẫn có thể ghép đúng nếu dùng khóa tương quan. Tuy nhiên, join streaming thường cần giữ state chờ đối ứng, timeout/TTL hoặc window để tránh bộ nhớ tăng vô hạn. Với join theo thời gian, cần quy định event time, watermark và cách xử lý sự kiện đến muộn.

### 2.5. Union và bản ghi trùng

Trong một số API, `union` chỉ là hợp nhất nhiều nguồn và vẫn giữ bản ghi trùng. Trong ngữ nghĩa tập hợp, union có thể khử trùng theo equality. Do đó không nên mặc định `union` đồng nghĩa với `distinct`. Nếu nghiệp vụ cần khử trùng, phải xác định khóa so sánh, khoảng thời gian giữ trạng thái và hành vi khi dữ liệu phát lại.

## 3. Nguồn gốc dữ liệu là gì?

**Provenance** là metadata mô tả nguồn, lịch sử hoặc quan hệ tạo ra một phần tử dữ liệu. Một cấu trúc cơ bản có thể gồm:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `sourceId` | `orders-service` | Nhận diện nguồn logic |
| `partition` | `orders-03` | Biết phân vùng hoặc shard phát dữ liệu |
| `offset` / `sequence` | `84512` | Định vị bản ghi trong nguồn |
| `eventId` | `evt-7f2a` | Định danh sự kiện để truy vết hoặc chống trùng |
| `eventTime` | `2026-12-06T10:15:30Z` | Thời điểm sự kiện xảy ra theo nguồn |
| `ingestTime` | `2026-12-06T10:15:32Z` | Thời điểm hệ thống nhận dữ liệu |
| `schemaVersion` | `v3` | Xác định cấu trúc payload |
| `traceId` | `trace-91ac` | Liên kết với trace xuyên dịch vụ |

Không phải pipeline nào cũng cần tất cả trường trên. Chọn metadata dựa vào khả năng truy vết, kiểm toán, replay, xử lý thời gian và yêu cầu vận hành. Với nguồn có partition và offset, cặp `(sourceId, partition, offset)` thường hữu ích để định vị vị trí đọc; `eventId` có thể đại diện định danh nghiệp vụ ổn định hơn.

**Event ID và provenance không giống nhau.** ID định danh một sự kiện; provenance mô tả sự kiện đến từ đâu và/hoặc được tạo từ những đầu vào nào. Hai sự kiện có thể có cùng nội dung payload nhưng khác nguồn hoặc khác offset.

### 3.1. Bọc payload trong envelope

Một cách phổ biến là đặt dữ liệu nghiệp vụ trong một **envelope** bất biến:

```text
Envelope<T> {
    provenance: {
        sourceId,
        partition,
        offset,
        eventId,
        eventTime,
        schemaVersion,
        traceId
    },
    payload: T
}
```

Nhờ vậy, metadata không bị trộn lẫn vào schema nghiệp vụ. Một `Order` vẫn chỉ mô tả đơn hàng; `Envelope<Order>` mô tả đơn hàng đó đến từ đâu và được quan sát thế nào.

Ví dụ:

```json
{
  "provenance": {
    "sourceId": "orders-service",
    "partition": "orders-03",
    "offset": 84512,
    "eventId": "evt-7f2a",
    "eventTime": "2026-12-06T10:15:30Z",
    "schemaVersion": "v3",
    "traceId": "trace-91ac"
  },
  "payload": {
    "orderId": "ORD-101",
    "customerId": "CUS-8",
    "amount": 250000
  }
}
```

JSON trên là ví dụ minh họa. Schema thực tế phải quy định kiểu timestamp, tính bắt buộc của từng trường và cách xử lý khi metadata không có sẵn từ nguồn.

## 4. Giữ provenance qua các phép biến đổi

Một lỗi thường gặp là đọc envelope, lấy riêng payload để xử lý, rồi phát payload mới mà quên gắn metadata trở lại. Từ đó, downstream không còn biết bản ghi mới được tạo từ sự kiện nào.

| Phép biến đổi | Cách bảo toàn lineage |
| --- | --- |
| `map` | Giữ provenance gốc khi chỉ đổi biểu diễn payload |
| `filter` | Phần tử được giữ giữ nguyên provenance; phần tử bị loại có thể cần metric/audit hoặc lý do loại |
| `flatMap` | Mỗi phần tử con giữ liên hệ với phần tử cha; có thể bổ sung `childIndex` hoặc derived ID |
| `merge` | Mỗi phần tử giữ provenance riêng của nguồn phát |
| `join` | Kết quả ghi nhận provenance của **cả hai phía** cùng khóa ghép |
| `aggregate` | Lưu lineage tóm tắt hoặc tập tham chiếu đầu vào, không nhất thiết chép mọi metadata vào payload |
| `window` | Ghi window key, thời gian bắt đầu/kết thúc và watermark/trigger liên quan |

### 4.1. Map và filter

Nếu chỉ đổi định dạng số tiền:

```text
Envelope<OrderEvent>(provenance=P, payload=Order(amount=100))
    -- map -->
Envelope<OrderSummary>(provenance=P, payload=Summary(amount=100))
```

Provenance vẫn là P vì đây là một biểu diễn khác của cùng sự kiện nguồn. Nếu `filter` loại phần tử, nó không đi xuống nhánh chính; nhưng nếu cần kiểm toán, có thể phát một bản ghi riêng như `RejectedRecord(provenance=P, reason="BELOW_THRESHOLD")`.

### 4.2. FlatMap

Một đơn hàng có nhiều dòng hàng. `flatMap` biến một envelope đầu vào thành nhiều envelope đầu ra. Các phần tử con cần giữ quan hệ với sự kiện gốc:

```text
parent eventId = evt-100
  -> child evt-100/line-0
  -> child evt-100/line-1
  -> child evt-100/line-2
```

Không nên dùng cùng `eventId` cho mọi phần tử con nếu downstream dùng ID để deduplicate từng bản ghi đầu ra. Có thể dùng ID dẫn xuất ổn định từ `parentEventId + childKey`, đồng thời lưu `parentEventId` để truy ngược.

### 4.3. Join hai luồng

Kết quả join được tạo từ **hai sự kiện cha**:

```text
Order envelope:   provenance = P_order
Payment envelope: provenance = P_payment

Joined envelope:
  lineage = [P_order, P_payment]
  payload = PaidOrder(order, payment)
```

Nếu chỉ giữ provenance của phía order, ta sẽ mất dấu nguồn payment đã xác nhận giao dịch. Với join nhiều-nhiều, một kết quả có thể phụ thuộc nhiều sự kiện; cần quy định cách lưu lineage theo tập tham chiếu, không giới hạn một nguồn duy nhất.

### 4.4. Aggregate

Một tổng hợp có thể phụ thuộc hàng triệu sự kiện. Đính kèm toàn bộ provenance chi tiết vào mỗi kết quả sẽ làm metadata tăng rất lớn. Thay vào đó, có thể lưu:

- Khóa nhóm và window.
- Số lượng phần tử đầu vào.
- Min/max event time hoặc khoảng thời gian nguồn.
- Danh sách/bitmap offset theo partition, hoặc tham chiếu đến lineage store.
- Checkpoint/commit ID dùng để xác định trạng thái đã được chốt.

Mức chi tiết phải phù hợp yêu cầu truy vết. Báo cáo vận hành có thể chỉ cần window và số lượng; hệ thống kiểm toán có thể cần truy ngược đến từng sự kiện nguồn.

## 5. Định nghĩa envelope trong Java

Một mô hình đơn giản dùng Java record giúp metadata bất biến và tách khỏi payload:

```java
import java.time.Instant;

record Provenance(
        String sourceId,
        String partition,
        long offset,
        String eventId,
        Instant eventTime,
        String schemaVersion,
        String traceId
) {}

record Envelope<T>(
        Provenance provenance,
        T payload
) {}

record OrderEvent(String orderId, String customerId, long amount) {}

record OrderSummary(String orderId, long amount, boolean highValue) {}
```

Một phép map giữ nguồn gốc:

```java
static Envelope<OrderSummary> summarize(Envelope<OrderEvent> input) {
    OrderEvent order = input.payload();
    OrderSummary summary = new OrderSummary(
            order.orderId(),
            order.amount(),
            order.amount() >= 100_000
    );
    return new Envelope<>(input.provenance(), summary);
}
```

Một phép filter chỉ xét payload nhưng không làm mất envelope:

```java
static boolean isHighValue(Envelope<OrderSummary> item) {
    return item.payload().highValue();
}
\n// Sử dụng với Stream:
List<Envelope<OrderSummary>> highValue = items.stream()
        .filter(MyPipeline::isHighValue)
        .toList();
```

Các đoạn mã trên là thành phần có thể đặt trong lớp ứng dụng; `items` là danh sách envelope đã được tạo trước đó. Điều quan trọng là lọc trên **envelope**, thay vì tách payload rồi không biết gắn provenance trở lại ở đâu.

## 6. Ví dụ Java: fan-in hai nguồn và giữ nguồn gốc

Ví dụ sau dùng `SubmissionPublisher` và `Flow.Subscriber` của Java 17+. Hai nguồn orders và payments cùng gửi envelope vào một publisher đầu ra. Subscriber nhận luồng hợp nhất và in cả `sourceId`, `partition`, `offset`, `eventId` lẫn payload.

Để kết quả minh họa có thứ tự dễ đọc, ví dụ gửi lần lượt một phần tử từ mỗi nguồn trên cùng luồng gọi. Trong ứng dụng thật, hai producer có thể chạy đồng thời; thứ tự xen kẽ giữa các nguồn sẽ phụ thuộc thời điểm phát và scheduler.

```java
import java.time.Instant;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class StreamMergeProvenanceDemo {
    record Provenance(
            String sourceId,
            String partition,
            long offset,
            String eventId,
            Instant eventTime
    ) {}

    record Event(String key, String type, long amount) {}

    record Envelope<T>(Provenance provenance, T payload) {}

    static Envelope<Event> envelope(
            String source, String partition, long offset,
            String id, String time, Event event) {
        return new Envelope<>(
                new Provenance(source, partition, offset, id,
                        Instant.parse(time)),
                event);
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch completed = new CountDownLatch(1);

        try (SubmissionPublisher<Envelope<Event>> merged =
                     new SubmissionPublisher<>()) {
            merged.subscribe(new Flow.Subscriber<Envelope<Event>>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    subscription.request(1);
                }

                @Override
                public void onNext(Envelope<Event> item) {
                    Provenance p = item.provenance();
                    System.out.printf(
                            "source=%s partition=%s offset=%d eventId=%s payload=%s%n",
                            p.sourceId(), p.partition(), p.offset(),
                            p.eventId(), item.payload());
                    subscription.request(1);
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    completed.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("merged stream completed");
                    completed.countDown();
                }
            });

            // Fan-in: hai nguồn cùng phát vào một kênh đầu ra.
            merged.submit(envelope(
                    "orders", "orders-0", 10, "ord-10",
                    "2026-12-06T10:00:01Z",
                    new Event("ORD-10", "ORDER_CREATED", 250_000)));

            merged.submit(envelope(
                    "payments", "payments-1", 31, "pay-31",
                    "2026-12-06T10:00:02Z",
                    new Event("ORD-10", "PAYMENT_CONFIRMED", 250_000)));

            merged.submit(envelope(
                    "orders", "orders-0", 11, "ord-11",
                    "2026-12-06T10:00:03Z",
                    new Event("ORD-11", "ORDER_CREATED", 90_000)));

            merged.submit(envelope(
                    "payments", "payments-1", 32, "pay-32",
                    "2026-12-06T10:00:04Z",
                    new Event("ORD-11", "PAYMENT_FAILED", 90_000)));

            merged.close();
            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timed out");
            }
        }
    }
}
```

Lưu mã thành `StreamMergeProvenanceDemo.java`, rồi chạy:

```text
javac StreamMergeProvenanceDemo.java
java StreamMergeProvenanceDemo
```

Ví dụ kết quả:

```text
source=orders partition=orders-0 offset=10 eventId=ord-10 payload=Event[key=ORD-10, type=ORDER_CREATED, amount=250000]
source=payments partition=payments-1 offset=31 eventId=pay-31 payload=Event[key=ORD-10, type=PAYMENT_CONFIRMED, amount=250000]
source=orders partition=orders-0 offset=11 eventId=ord-11 payload=Event[key=ORD-11, type=ORDER_CREATED, amount=90000]
source=payments partition=payments-1 offset=32 eventId=pay-32 payload=Event[key=ORD-11, type=PAYMENT_FAILED, amount=90000]
merged stream completed
```

### Phân tích ví dụ

- **Fan-in:** cả hai loại sự kiện đi vào cùng publisher; subscriber chỉ có một điểm nhận.
- **Provenance:** mỗi envelope giữ `sourceId`, `partition`, `offset`, `eventId` và `eventTime`, nên downstream biết sự kiện đến từ nguồn nào.
- **Demand:** subscriber yêu cầu một phần tử, xử lý xong thì yêu cầu thêm một phần tử.
- **Completion:** `close()` phát tín hiệu hoàn tất bình thường sau các phần tử đã gửi; `onComplete()` được dùng để kết thúc ví dụ.
- **Thứ tự:** thứ tự hiển thị trên là thứ tự submit trong chương trình minh họa. Nếu hai producer chạy trên các thread khác nhau, không nên suy ra thứ tự toàn cục từ ví dụ này.

`SubmissionPublisher` là publisher có buffer và cơ chế thực thi bất đồng bộ, không phải một broker phân tán. Ví dụ minh họa fan-in ở biên producer và bảo toàn metadata; nó **chưa** thực hiện join theo `key`, deduplicate, checkpoint hoặc exactly-once.

## 7. Join và lineage của nhiều nguồn

Sau khi merge, pipeline có thể route các sự kiện theo loại rồi ghép order với payment:

```mermaid
flowchart LR
    O["Order envelope"] --> M["Merge"]
    P["Payment envelope"] --> M
    M --> R["Route by type"]
    R --> J["Join by orderId"]
    J --> I["Invoice event"]
    I --> S["Invoice sink"]
```

Một kết quả ghép cần giữ **cả hai nguồn gốc**:

```text
JoinedEvent {
  lineage: [
    { sourceId: "orders",   partition: "orders-0",   offset: 10, eventId: "ord-10" },
    { sourceId: "payments", partition: "payments-1", offset: 31, eventId: "pay-31" }
  ],
  payload: { orderId: "ORD-10", paymentStatus: "CONFIRMED" }
}
```

Đây là ví dụ rút gọn. Nếu một order được cập nhật nhiều lần hoặc có nhiều lần thử thanh toán, join cần xác định rõ ghép với **phiên bản** nào: payment mới nhất, payment thành công đầu tiên hay tất cả payment trong một khoảng thời gian. Chỉ dùng `orderId` có thể chưa đủ.

### Join không có đối ứng

Với stream dài hạn, order có thể đến mà payment chưa đến; payment có thể đến mà order bị mất hoặc bị trễ. Một join phải quy định:

- **Timeout/TTL:** giữ bản ghi chờ tối đa bao lâu?
- **Window:** hai sự kiện phải nằm trong khoảng thời gian nào để được ghép?
- **Late event:** sự kiện đến sau khi state đã hết hạn được xử lý ra sao?
- **Unmatched output:** phát sang nhánh pending/dead-letter, bỏ qua hay phát kết quả thiếu một phía?
- **State cleanup:** khi nào được phép xóa dữ liệu chờ?

Nếu không có TTL/window hoặc điều kiện kết thúc, bảng state chờ có thể tăng không giới hạn.

## 8. Thời gian, watermark và thứ tự giữa các nguồn

Khi kết hợp nhiều luồng, **thời điểm phát** không nhất thiết bằng **thời điểm sự kiện xảy ra**. Một payment có event time 10:00:02 có thể đến runtime sau order có event time 10:00:05 vì độ trễ mạng hoặc retry.

| Thời gian | Diễn giải |
| --- | --- |
| Event time | Timestamp được gắn vào sự kiện ở nơi nó xảy ra |
| Ingest time | Thời điểm hệ thống nhận sự kiện |
| Processing time | Thời điểm operator thực sự xử lý sự kiện |
| Watermark | Ước lượng tiến độ event time theo hợp đồng nguồn/runtime |

Với merge nhiều nguồn, watermark tổng hợp thường cần tính đến **nguồn chậm nhất còn hoạt động** hoặc chính sách riêng cho nguồn idle. Nếu chỉ lấy watermark của nguồn nhanh, pipeline có thể đóng window trước khi sự kiện của nguồn chậm đến. Nếu chờ mãi nguồn đã idle, window có thể không bao giờ được kích hoạt.

Các engine streaming có thể dùng watermark min giữa các input, idle timeout hoặc cơ chế phát hiện nguồn tạm nghỉ. Chi tiết không giống nhau giữa framework. Dù chọn cách nào, cần định nghĩa rõ late events: bỏ qua, cập nhật kết quả, phát bản sửa hoặc chuyển đến nhánh riêng.

**Thứ tự toàn cục** cũng cần được xem xét riêng. Offset tăng dần trong partition orders chỉ cho biết thứ tự trong partition đó; nó không thể so sánh trực tiếp với offset của partition payments. Nếu nghiệp vụ cần một thứ tự chung, phải định nghĩa khóa thứ tự hoặc timestamp và cách giải quyết sự kiện trùng thời gian.

## 9. Bản ghi trùng, retry và bảo toàn định danh

Khi nguồn hoặc worker phát lại dữ liệu, cùng một sự kiện logic có thể xuất hiện nhiều lần. Có thể phân biệt:

- **Duplicate do nguồn:** producer gửi lại cùng event vì không nhận ACK.
- **Duplicate do xử lý:** task retry sau khi thực hiện tác dụng phụ nhưng trước khi lưu checkpoint.
- **Hai sự kiện nghiệp vụ khác nhau có payload giống nhau:** không nhất thiết là duplicate.

Do đó, so sánh toàn bộ payload để khử trùng có thể loại nhầm sự kiện hợp lệ. Nên dùng event ID hoặc khóa định danh được nguồn bảo đảm ổn định, đồng thời xác định **phạm vi thời gian lưu dedup state**.

| Trường hợp | Cách xử lý cần cân nhắc |
| --- | --- |
| Cùng event ID và cùng nội dung | Bỏ qua hoặc ghi nhận lần phát lại |
| Cùng event ID nhưng payload khác | Báo lỗi chất lượng dữ liệu hoặc kiểm tra phiên bản |
| ID khác nhưng payload giống | Có thể là hai sự kiện hợp lệ; không tự khử |
| Retry sau sink timeout | Dùng idempotency key hoặc đối soát trước khi ghi lại |

**Provenance hỗ trợ dedup nhưng không tự thực hiện dedup.** Offset và event ID giúp phát hiện/định vị bản ghi; pipeline vẫn cần một chính sách state và hành động rõ ràng.

Không nên tuyên bố **exactly-once end-to-end** chỉ vì một broker có ACK hoặc một engine có checkpoint. Cần xét tính nhất quán giữa source offset, operator state và sink transaction; nếu sink ngoài không tham gia giao dịch, thường cần idempotency hoặc cơ chế đối soát.

## 10. Backpressure khi hợp nhất nhiều nguồn

Giả sử nguồn orders phát 700 sự kiện/giây, payments phát 500 sự kiện/giây, trong khi downstream chỉ xử lý được 900 sự kiện/giây. Tổng tốc độ đầu vào là 1.200 sự kiện/giây, vượt khả năng xử lý 300 sự kiện/giây. Nếu không điều tiết, queue tăng khoảng 18.000 sự kiện trong một phút.

Các câu hỏi cần trả lời:

1. Demand downstream được chia cho các upstream thế nào?
2. Một nguồn phát quá nhanh có chiếm toàn bộ buffer không?
3. Có fairness để nguồn chậm vẫn được tiêu thụ không?
4. Nếu một nguồn bị backpressure, các nguồn khác có tiếp tục không?
5. Khi queue đầy, nguồn có thể pause, retry hoặc ghi vào durable buffer không?

### Các chiến lược thường dùng

| Chiến lược | Tác dụng | Đánh đổi |
| --- | --- | --- |
| Bounded buffer riêng mỗi nguồn | Ngăn một nguồn chiếm hết bộ nhớ | Cần chọn dung lượng và chính sách khi đầy |
| Demand propagation | Downstream báo khả năng tiêu thụ ngược upstream | Cần mọi tầng hỗ trợ hoặc có adapter |
| Fair merge | Luân phiên hoặc giới hạn số phần tử lấy từ mỗi nguồn | Có thể không tối ưu khi một nguồn ít dữ liệu |
| Rate limit | Giới hạn tốc độ mỗi upstream | Có thể tăng độ trễ hoặc làm nguồn bị chậm |
| Durable queue | Lưu tải đột biến để xử lý sau | Tốn storage, tăng độ trễ và yêu cầu retention |
| Scale out | Thêm consumer/partition khi công việc chia được | Không giải quyết hot key hoặc bottleneck tuần tự |

Merge không nhất thiết công bằng. Một nguồn phát liên tục có thể lấn át nguồn khác tùy cách triển khai. Nếu downstream cần đảm bảo SLA cho payment, có thể cần ưu tiên hoặc quota riêng; nhưng phải tránh starvation của orders và customer updates.

## 11. Hợp luồng trong hệ phân tán

Khi upstream nằm trên nhiều máy, fan-in thường đi qua broker, partitioned log hoặc network exchange. Mỗi envelope nên giữ metadata đủ để xác định vị trí nguồn và hỗ trợ replay:

```text
sourceId + partition + offset + eventId + eventTime
```

Các vấn đề cần thiết kế:

- **Serialization/schema evolution:** envelope và payload phải tương thích giữa phiên bản producer/consumer.
- **Partitioning:** chọn key để các sự kiện liên quan có thể đến cùng worker khi cần join hoặc giữ thứ tự theo khóa.
- **Rebalance:** khi partition chuyển worker, state và offset phải được chuyển/khôi phục nhất quán.
- **Network failure:** timeout và retry có thể tạo duplicate; cần idempotency.
- **Ordering:** thứ tự trong một partition không tạo ra thứ tự toàn cục giữa nhiều partition.
- **Observability:** trace ID và lineage giúp nối log, metric và span qua nhiều dịch vụ.

### Correlation ID và trace ID

`eventId` định danh một sự kiện; `correlationId` nhóm các sự kiện thuộc cùng một quy trình nghiệp vụ, chẳng hạn tất cả sự kiện của `orderId=ORD-10`; `traceId` liên kết một lần thực thi xuyên dịch vụ. Ba ID có thể có quan hệ nhưng không nên dùng thay thế tùy tiện.

Ví dụ một đơn hàng có thể tạo nhiều trace: tạo đơn, thử thanh toán, hoàn tiền. Tất cả cùng correlation ID nhưng mỗi lần xử lý có thể có trace ID riêng. Metadata này giúp tìm được **sự kiện nguồn**, **quy trình nghiệp vụ** và **lần thực thi kỹ thuật** tương ứng.

## 12. Kiểm thử hợp luồng và provenance

Nên kiểm thử không chỉ payload mà cả metadata và ngữ nghĩa thời gian:

| Ca kiểm thử | Điều cần xác nhận |
| --- | --- |
| Hai nguồn phát xen kẽ | Mọi phần tử đều được nhận và giữ đúng `sourceId` |
| Một nguồn phát nhanh hơn | Nguồn còn lại không bị starvation ngoài hợp đồng |
| Offset tăng trong từng partition | Không đảo thứ tự nếu nguồn cam kết FIFO |
| Payload qua map/filter | Provenance được giữ nguyên cho phần tử được giữ |
| FlatMap tạo nhiều phần tử | Từng phần tử con truy ngược được về parent |
| Join hai nguồn | Kết quả lưu provenance của cả hai phía |
| Sự kiện đến muộn | Window/watermark và late-event policy hoạt động đúng |
| Nguồn phát lại event ID | Dedup/idempotency tuân theo chính sách |
| Một nguồn lỗi hoặc complete | Các nguồn khác và toàn pipeline có hành vi đã định nghĩa |
| Buffer đầy | Backpressure, pause hoặc từ chối xảy ra đúng hợp đồng |

Một số metric hữu ích:

- `input_rate{sourceId}`, `output_rate`, `merge_queue_depth{sourceId}`.
- `source_lag`, `event_time_lag`, `watermark_delay`.
- `duplicate_event_count`, `unmatched_join_count`, `late_event_count`.
- `backpressure_duration`, `retry_count`, `sink_commit_failure`.
- Kích thước lineage/state, số bản ghi đang chờ join và thời gian giữ state.

Không nên gắn `eventId`, `orderId` hoặc `traceId` làm label metric có cardinality cao nếu hệ thống metrics không được thiết kế cho việc đó. Dùng log/trace hoặc kho lineage để tra cứu định danh chi tiết; metrics nên ưu tiên các nhãn có tập giá trị hữu hạn như `sourceId`, `partitionGroup`, `operator`.

## 13. Bài tập áp dụng

### Bài 1 — Chọn phép kết hợp

Hai nguồn A và B đều phát giá trị đo nhiệt độ theo từng giây. Mỗi giá trị A[i] và B[i] được ghi cùng thời điểm đo và cần so sánh chênh lệch.

**Gợi ý:** `zip` chỉ phù hợp nếu hai nguồn bảo đảm cùng nhịp, cùng vị trí và chính sách phần tử thiếu đã rõ. Nếu có timestamp/ID mẫu, join theo khóa hoặc timestamp thường an toàn hơn.

### Bài 2 — Giữ nguồn gốc sau join

Một order `ORD-10` từ `orders-0/offset=10` được ghép với payment từ `payments-1/offset=31`. Kết quả cần lưu metadata nào?

**Gợi ý:** provenance của cả order và payment, join key `ORD-10`, event time hoặc window dùng để ghép, cùng ID dẫn xuất của kết quả nếu cần deduplicate.

### Bài 3 — Phân biệt merge và concat

Nguồn A là event stream không kết thúc; nguồn B là file cấu hình cần được đọc sau A. Nếu dùng concat(A, B), B có được đọc không?

**Gợi ý:** Không, nếu A không bao giờ complete. Có thể đọc cấu hình trước rồi merge/compose với stream sự kiện, hoặc dùng một cơ chế kết hợp khác phù hợp.

### Bài 4 — Aggregate lineage

Một cửa sổ có 1 triệu sự kiện từ 24 partition. Có nên chép đầy đủ 1 triệu provenance record vào kết quả tổng hợp?

**Gợi ý:** Thường không. Lưu window, số lượng, khoảng thời gian, checkpoint và tham chiếu/offset range theo partition; chỉ lưu lineage chi tiết ở nơi phù hợp với yêu cầu kiểm toán.

### Bài 5 — Thứ tự toàn cục

Orders partition 0 có offset 10, 11; payments partition 1 có offset 31, 32. Có thể so sánh offset 11 với 31 để quyết định sự kiện nào xảy ra trước không?

**Gợi ý:** Không. Offset chỉ có ý nghĩa trong phạm vi nguồn/partition của nó. Cần event time, sequence chung hoặc quy tắc đồng bộ khác nếu nghiệp vụ đòi hỏi thứ tự toàn cục.

## 14. Checklist thiết kế

Trước khi ghép nhiều nguồn vào một pipeline, hãy xác định:

1. **Chọn đúng toán tử:** merge, concat, zip, join hay union; điều kiện completion của từng nguồn là gì?
2. **Định nghĩa thứ tự:** FIFO theo nguồn, theo partition, theo khóa hay theo event time?
3. **Thiết kế envelope:** source ID, partition, offset, event ID, event time, schema version và trace/correlation ID cần thiết.
4. **Giữ lineage:** map/filter/flatMap/join/aggregate phải có quy tắc bảo toàn hoặc dẫn xuất metadata.
5. **Xử lý trùng:** định danh nào dùng để dedup, state được giữ bao lâu và sink có idempotent không?
6. **Xử lý thời gian:** window, watermark và late events được định nghĩa ra sao?
7. **Giới hạn lưu lượng:** queue bounded, demand, fairness và hành vi khi đầy là gì?
8. **Khả năng phục hồi:** offset, state, checkpoint, retry và sink commit phối hợp thế nào?
9. **Khả năng truy vết:** có thể từ kết quả quay lại các sự kiện cha và nguồn phát không?
10. **Kiểm chứng:** test cả dữ liệu, metadata, ordering, duplicate, failure và backpressure.

**Điều cốt lõi:** hợp luồng giúp nhiều nguồn cùng đóng góp dữ liệu cho một đồ thị xử lý; provenance giữ lại bằng chứng về nguồn và quan hệ tạo ra từng kết quả. Một pipeline chỉ thực sự đáng tin cậy khi nó quy định rõ cách kết hợp, thứ tự, bản ghi trùng, trạng thái và metadata lineage xuyên suốt từ nguồn đến sink.
