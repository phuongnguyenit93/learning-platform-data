# Xác định đơn vị xử lý: giá trị, bản ghi, lô nhỏ hay tập dữ liệu

Trong một đồ thị **dataflow**, các nút nhận dữ liệu, biến đổi dữ liệu rồi chuyển kết quả qua các cạnh. Khi thiết kế mỗi nút, một câu hỏi quan trọng là: **mỗi lần tác vụ được kích hoạt, nó xử lý một đơn vị dữ liệu lớn đến đâu?**

- **Giá trị (value):** một phần tử dữ liệu đơn lẻ, chẳng hạn số tiền, điểm đo nhiệt độ hoặc chuỗi ký tự.
- **Bản ghi (record/event):** một thực thể nghiệp vụ gồm nhiều trường có quan hệ với nhau, chẳng hạn sự kiện thanh toán chứa `eventId`, `orderId`, `amount` và `occurredAt`.
- **Lô nhỏ (microbatch):** một nhóm hữu hạn các bản ghi được xử lý cùng nhau theo số lượng, thời gian hoặc một điều kiện gom lô.
- **Tập dữ liệu (dataset):** tập hợp logic các bản ghi được xử lý trong phạm vi công việc, truy vấn hoặc ảnh chụp dữ liệu; có thể được chia thành nhiều partition hay lô khi thực thi.

Không có một kích thước phù hợp cho mọi trường hợp. Chọn đơn vị quá nhỏ có thể làm chi phí lập lịch và gọi I/O tăng; chọn đơn vị quá lớn có thể làm tăng độ trễ, bộ nhớ, phạm vi phải xử lý lại khi lỗi và giảm khả năng phản hồi với backpressure.

Bài này thuộc chương **Dữ liệu và hợp đồng** trong module `DATAFLOW_PROGRAMMING`. Việc định nghĩa đơn vị xử lý giúp thiết kế đúng **pipeline**, **quan hệ phụ thuộc**, **ghép luồng**, **lập lịch**, **backpressure** và cách chia công việc trên hệ phân tán. Các ví dụ Java dưới đây minh họa cách lựa chọn đơn vị khi sử dụng tư duy `CompletableFuture` hoặc Reactive Streams.

## 1. Phân biệt đơn vị logic với cách lưu và chuyển dữ liệu

Bốn khái niệm có quan hệ với nhau, nhưng không phải bốn kiểu lưu trữ bắt buộc phải lồng nhau trong mọi triển khai.

```mermaid
flowchart LR
    V["Giá trị<br/>amount = 120000"] --> R["Bản ghi<br/>PaymentEvent"]
    R --> B["Lô nhỏ<br/>100 PaymentEvent"]
    B --> D["Tập dữ liệu logic<br/>Các thanh toán ngày D"]
```

Sơ đồ mô tả một ví dụ về **mức độ tổng hợp**:

- Một record chứa nhiều value có kiểu và ngữ nghĩa khác nhau.
- Một microbatch gom nhiều record để cùng xử lý, ghi hoặc gửi.
- Một dataset có thể bao gồm nhiều record, microbatch hoặc partition, nhưng *không nhất thiết* được lưu thành một danh sách lô trong bộ nhớ.

**Đơn vị logic** trả lời “tác vụ có nghĩa gì với dữ liệu này?”. **Đơn vị truyền/thi hành** trả lời “runtime chuyển hoặc lên lịch bao nhiêu dữ liệu cùng lúc?”. Ví dụ, nghiệp vụ kiểm tra hợp lệ của *một thanh toán* là xử lý theo record; cơ sở dữ liệu có thể nhận đồng thời 200 record trong một lệnh ghi batch. Hai quyết định này không mâu thuẫn.

Đừng đánh đồng ba thuật ngữ:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Record** | Đối tượng nghiệp vụ có schema | Một thanh toán với mã giao dịch và số tiền |
| **Microbatch** | Nhóm hữu hạn phần tử để thực thi cùng lượt | 100 thanh toán gom trong tối đa 200 ms |
| **Window** | Nhóm theo quy tắc ngữ nghĩa thời gian/khóa | Tổng tiền mỗi khách trong cửa sổ 5 phút *event time* |

Một microbatch 100 phần tử **không mặc định** tương đương cửa sổ 5 phút, ngay cả khi cả hai đều trả về danh sách record.

## 2. Giá trị: đơn vị nhỏ nhất khi phép biến đổi thực sự độc lập

Xét luồng dữ liệu nhiệt độ `[24.5, 26.0, 23.2, ...]`. Nếu tác vụ chỉ đổi đơn vị độ C sang độ F, phép tính của mỗi giá trị không cần trường nào khác:

```text
fahrenheit = celsius * 9.0 / 5.0 + 32.0
```

Một pipeline đơn giản có thể mô tả như sau:

```mermaid
flowchart LR
    S["Nguồn nhiệt độ"] --> M["Map<br/>Celsius → Fahrenheit"]
    M --> F["Luồng kết quả"]
```

**Ưu điểm:** dữ liệu nhỏ, dễ stream, phép `map` độc lập, có thể thực thi sớm và phân phối cho nhiều worker. **Rủi ro:** tách riêng từng giá trị khỏi ngữ cảnh làm mất ý nghĩa. Ví dụ, giá trị `120000` tự nó không nói đó là VND hay USD, thuộc giao dịch nào, hoặc thời điểm nào.

Hợp đồng của một value cần tối thiểu xác định **kiểu**, **đơn vị đo**, **phạm vi hợp lệ** và cách diễn giải giá trị thiếu. Với tiền tệ, không nên truyền một số `double` mơ hồ; có thể dùng số nguyên đơn vị nhỏ nhất kèm currency hoặc decimal với quy tắc làm tròn rõ ràng.

**Khi chọn value:** phép tính thực sự không cần khóa, thời gian, danh tính hoặc ràng buộc giữa các trường; ví dụ tính toán số học trên dữ liệu đã được chuẩn hóa và có ngữ cảnh cố định.

## 3. Bản ghi: giữ ngữ cảnh và tính nhất quán nghiệp vụ

Trong hệ thống thanh toán, một sự kiện có thể được mô tả bằng:

```json
{
  "eventId": "EV-101",
  "orderId": "DH-42",
  "amountMinor": 120000,
  "currency": "VND",
  "occurredAt": "2026-12-06T08:15:00Z"
}
```

Các trường này **phải được diễn giải cùng nhau**. Một nút kiểm tra có thể yêu cầu mã sự kiện không rỗng, số tiền dương, currency thuộc danh sách hỗ trợ và timestamp hợp lệ. Nếu tách số tiền khỏi `eventId` hoặc `orderId` quá sớm, các nhánh xử lý có nguy cơ ghép nhầm giá trị.

```mermaid
flowchart LR
    P["PaymentEvent"] --> V["Validate record"]
    V --> K["Partition theo orderId"]
    K --> E["Enrich record"]
    E --> O["Record kết quả"]
```

Một record thường phù hợp khi:

1. **Tính đúng đắn** dựa vào quan hệ giữa nhiều trường.
2. **Định danh** và chống trùng lặp cần một khóa như `eventId`.
3. **Phân vùng (partitioning)** cần khóa nghiệp vụ như `orderId`.
4. **Thời gian sự kiện** cần được chuyển cùng dữ liệu để xử lý đến muộn hoặc ghép theo cửa sổ.
5. **Xử lý lỗi theo từng sự kiện** cần giữ record gốc để truy vết.

Schema của record phải rõ ràng: tên trường, kiểu, nullability, đơn vị, ràng buộc, phiên bản và quy tắc tương thích khi triển khai các phiên bản producer/consumer khác nhau. *Một JSON có đúng tên trường nhưng sai ngữ nghĩa* vẫn có thể là dữ liệu không hợp lệ.

**Lưu ý:** ranh giới record không mặc nhiên là ranh giới transaction. Ghi một record xuống nhiều hệ thống vẫn có thể thất bại một phần; yêu cầu atomicity phải được đáp ứng bằng cơ chế lưu trữ hoặc giao dịch cụ thể.

## 4. Lô nhỏ: gom nhiều record để giảm chi phí cố định

Giả sử dịch vụ ghi cơ sở dữ liệu có một phần chi phí cố định cho mỗi lượt gọi: tạo request, gửi qua mạng, kiểm tra quyền, quản lý giao dịch. Ghi từng record có thể làm chi phí này lặp lại quá nhiều lần.

Microbatch gom các record lại để thực thi một lượt:

```mermaid
flowchart LR
    P["Nguồn PaymentEvent"] --> V["Validate từng record"]
    V --> B["Batcher<br/>đủ N record hoặc T ms"]
    B --> W["Bulk write"]
    W --> O["Acknowledgement / result"]
```

Một chính sách thường gặp là **flush khi đủ `N` record hoặc đã chờ `T` mili giây, tùy điều kiện nào đến trước**. Các ngưỡng này phải được đặc tả vì một luồng ít dữ liệu có thể không bao giờ đạt ngưỡng số lượng nếu không có timeout hoặc tín hiệu hoàn tất.

Ví dụ: `N = 100`, `T = 200 ms`, nguồn phát ổn định 500 record/giây. Trong điều kiện lý tưởng, việc thu đủ 100 record mất khoảng 200 ms; record đầu tiên có thể phải chờ gần mức đó trước khi batch được gửi. Trong thực tế, batch được flush theo timer có thể nhỏ hơn 100 record, và chi phí xử lý downstream tiếp tục cộng vào độ trễ.

### 4.1. Đánh đổi giữa throughput và latency

Giả sử một lượt ghi có chi phí cố định 2 ms, và mỗi record làm tăng chi phí xử lý thêm 0,1 ms:

| Kích thước lượt ghi | Thời gian mô hình cho một lượt | Thời gian trung bình/record |
|---|---:|---:|
| 1 record | `2 + 1 × 0,1 = 2,1 ms` | 2,1 ms |
| 10 record | `2 + 10 × 0,1 = 3 ms` | 0,3 ms |
| 100 record | `2 + 100 × 0,1 = 12 ms` | 0,12 ms |

Đây là **mô hình số học minh họa**, không phải phép đo của một cơ sở dữ liệu cụ thể. Batch lớn có thể cải thiện throughput nhờ chia đều chi phí cố định, nhưng có thể tăng thời gian chờ gom lô, kích thước request, bộ nhớ và chi phí retry nếu cả batch thất bại.

### 4.2. Một lô có thể thất bại một phần

Không nên mặc định `writeBatch(records)` hoặc `saveAll(records)` tạo ra một transaction nguyên tử. Hệ thống lưu trữ có thể:

- Chấp nhận toàn bộ lô.
- Từ chối toàn bộ lô.
- Chấp nhận một phần, trả kết quả thành công/thất bại **theo từng record**.
- Không trả phản hồi vì timeout, khiến producer **không biết** liệu yêu cầu đã được ghi hay chưa.

Hợp đồng cần nêu rõ cách phản hồi kết quả, retry, cách tách các bản ghi lỗi để kiểm tra và cách chống ghi trùng. Ví dụ, `eventId` kết hợp một thao tác ghi idempotent có thể giúp xử lý lại an toàn hơn; việc gom lô đơn thuần **không bảo đảm exactly-once**.

### 4.3. Batch không nhất thiết phải giữ toàn bộ trong RAM

Một batch 1.000 record có thể được tạo và xử lý trong bộ nhớ, nhưng một batch lớn cũng có thể được tuần tự hóa và ghi theo luồng. Dù vậy, thời gian chờ, capacity, kích thước byte và giới hạn số request đồng thời vẫn phải được xác định.

**Khi chọn microbatch:** một thao tác I/O hoặc tính toán có chi phí cố định đáng kể; hệ thống chấp nhận một khoảng trễ gom lô; có thể quản lý rõ bộ nhớ, flush, retry và kết quả lỗi từng phần.

## 5. Tập dữ liệu: xác định phạm vi xử lý và kết quả tổng thể

Một dataset là **phạm vi dữ liệu logic** mà một phép tính xem xét. Nó có thể là:

- Ảnh chụp của tất cả thanh toán tại một thời điểm.
- Các record thuộc một ngày kinh doanh với cutoff và quy tắc xử lý sự kiện đến muộn.
- Một tập bản ghi trong object storage được chia thành nhiều file/partition.
- Tập kết quả của một truy vấn SQL, không nhất thiết được tải toàn bộ vào bộ nhớ.

Ví dụ muốn tính **tổng doanh thu theo ngày**. Phép tính có thể nhận một dataset hữu hạn `paymentsOfDay` và trả ra bảng tổng hợp. Hệ thống phân tán thường chia dataset thành partition để map và reduce:

```mermaid
flowchart TD
    D["Dataset logic<br/>Thanh toán ngày D"] --> P1["Partition 1"]
    D --> P2["Partition 2"]
    D --> P3["Partition 3"]
    P1 --> M1["Tổng cục bộ"]
    P2 --> M2["Tổng cục bộ"]
    P3 --> M3["Tổng cục bộ"]
    M1 --> R["Combine / Reduce"]
    M2 --> R
    M3 --> R
    R --> O["Báo cáo ngày D"]
```

Không nên hiểu `Dataset` luôn tương đương một khối dữ liệu phải có đủ trước khi khởi chạy. Nhiều engine cho phép tính **lazy** và xử lý phân tán. Tuy nhiên, tác vụ tạo kết quả **đầy đủ cuối cùng** thường cần xác định ranh giới hoàn tất dữ liệu: snapshot, thời điểm cutoff, tiến độ của các partition hoặc quy tắc cửa sổ.

### Dataset khác với luồng vô hạn

Với nguồn sự kiện vô hạn, không tồn tại một thời điểm tự nhiên mà “mọi dữ liệu từ trước tới sau” đều đến đủ. Muốn xuất báo cáo cuối cùng phải đưa vào ranh giới hữu hạn (chẳng hạn cửa sổ thời gian, watermark/cutoff phù hợp hoặc checkpoint snapshot).

Một **window** dựa trên event time xác định record nào thuộc cùng phạm vi ngữ nghĩa; một **microbatch** dựa trên count/time processing xác định khi nào nhóm record được xử lý. Cả hai có thể cùng xuất hiện: một window event time kéo dài 5 phút vẫn có thể được cập nhật bằng hàng chục microbatch; một microbatch có thể chứa record thuộc nhiều window.

**Khi chọn dataset:** phép tính cần nhìn toàn bộ một phạm vi dữ liệu, như đối soát, báo cáo, huấn luyện mô hình hoặc tính toán tổng hợp. Cần đặc tả rõ snapshot/ranh giới, độ mới, phân vùng, các record trễ và cách tái lập kết quả.

## 6. Bảng lựa chọn theo yêu cầu thực tế

| Đơn vị | Phụ thuộc dữ liệu chủ đạo | Độ trễ thường kỳ vọng | Rủi ro cần chú ý | Ví dụ |
|---|---|---|---|---|
| **Giá trị** | Một input đơn lẻ | Rất thấp nếu xử lý trực tiếp | Mất ngữ cảnh/đơn vị; overhead mỗi phần tử | Chuẩn hóa số đo |
| **Bản ghi** | Nhiều trường của một thực thể | Theo từng sự kiện | Schema, dedup, thứ tự theo khóa | Kiểm tra thanh toán |
| **Lô nhỏ** | Nhiều bản ghi cho một lượt thực thi | Chờ đủ count/time và thời gian xử lý | Buffer, retry, lỗi một phần | Ghi DB theo batch |
| **Tập dữ liệu** | Một phạm vi dữ liệu logic | Tùy việc có cần dữ liệu đầy đủ | Snapshot, partition, dữ liệu trễ | Đối soát ngày |

Bảng trên là hướng dẫn thiết kế, không phải giới hạn cứng của công nghệ. Một engine xử lý dataset phân tán vẫn có thể cung cấp kết quả tăng dần; một microbatch rất nhỏ vẫn có độ trễ cao nếu downstream chậm.

## 7. Định nghĩa hợp đồng dữ liệu trước khi nối các nút

Trong dataflow, hai tác vụ nối với nhau qua một cạnh cần thỏa **hợp đồng (data contract)**: dữ liệu gì được phát, cấu trúc và ý nghĩa của nó, cách các phần tử được nhóm và giới hạn vận hành.

Một bảng đặc tả ngắn cho cạnh `Validate → BatchWrite` có thể như sau:

| Trường hợp đồng | Giá trị ví dụ | Vì sao phải nêu |
|---|---|---|
| **Payload** | `PaymentEvent` phiên bản 1 | Producer/consumer cùng hiểu schema |
| **Đơn vị logic** | Một record thanh toán | Kiểm tra tính hợp lệ theo sự kiện |
| **Đơn vị vận chuyển** | Microbatch tối đa 100 record | Giao diện bulk write |
| **Giới hạn thời gian** | Flush tối đa sau 200 ms chờ lô | Tránh chờ vô hạn khi lưu lượng thấp |
| **Khóa idempotency** | `eventId` | Nhận diện bản ghi bị gửi lại |
| **Partition key** | `orderId` | Giữ dữ liệu cùng đơn ở đúng worker khi cần |
| **Ordering** | FIFO theo một partition | Không giả định thứ tự toàn cục |
| **Error contract** | Kết quả thành công/thất bại theo record | Retry có chọn lọc |
| **Completion** | Flush lô cuối khi nguồn hoàn tất | Không bỏ record cuối |
| **Capacity** | Tối đa 4 lô đang chờ mỗi worker | Bảo vệ memory/inflight |
| **Delivery** | At-least-once với dedup ở sink | Nêu rõ khả năng gửi lặp |
| **Observability** | Kích thước lô, tuổi lô, lỗi, backlog | Xác định bottleneck và chất lượng vận hành |

Trong tài liệu thiết kế thực tế, phải tách **giới hạn record** khỏi **giới hạn byte**: 100 bản ghi có thể chỉ vài KB hoặc vài MB tùy payload. Nên xác định cả giới hạn count, byte và thời gian nếu mỗi record có kích thước biến động.

Cần phân biệt **hợp đồng schema** (kiểu và cấu trúc) với **hợp đồng ngữ nghĩa** (định danh, nghiệp vụ, thứ tự, hoàn tất). Có schema hợp lệ chưa đủ để biết một batch có bao gồm dữ liệu đầy đủ của cửa sổ hay không.

## 8. Ví dụ Java 17: record → kiểm tra → microbatch → dataset

Đoạn chương trình sau không cần thư viện ngoài. Nó nhận tập sự kiện thanh toán hữu hạn, kiểm tra từng record, gom thành batch tối đa ba record, mô phỏng ghi batch, rồi tổng hợp một dataset theo đơn hàng. Các thao tác sau được viết rõ ràng để thấy ranh giới đơn vị.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class DataUnitDemo {
    // Một record nghiệp vụ gồm các value có quan hệ với nhau.
    record PaymentEvent(
            String eventId,
            String orderId,
            long amountVnd,
            Instant occurredAt) {}

    static void validate(PaymentEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.occurredAt() == null || event.amountVnd() <= 0) {
            throw new IllegalArgumentException("PaymentEvent không hợp lệ");
        }
    }

    // Gom lô theo số lượng; lô cuối có thể nhỏ hơn maxSize.
    static List<List<PaymentEvent>> toBatches(
            List<PaymentEvent> records, int maxSize) {
        if (maxSize <= 0) {
            throw new IllegalArgumentException("maxSize phải dương");
        }

        List<List<PaymentEvent>> batches = new ArrayList<>();
        List<PaymentEvent> current = new ArrayList<>(maxSize);

        for (PaymentEvent event : records) {
            validate(event);
            current.add(event);
            if (current.size() == maxSize) {
                batches.add(List.copyOf(current));
                current.clear();
            }
        }

        if (!current.isEmpty()) {
            batches.add(List.copyOf(current)); // Flush lô cuối.
        }
        return batches;
    }

    static void writeBatch(List<PaymentEvent> batch) {
        long total = batch.stream()
                .mapToLong(PaymentEvent::amountVnd)
                .sum();
        // Mô phỏng: ứng dụng thật cần xử lý lỗi ghi từng record.
        System.out.println("Ghi lô " + batch.size()
                + " record, tổng " + total + " VND");
    }

    static Map<String, Long> totalByOrder(
            List<PaymentEvent> dataset) {
        Map<String, Long> totals = new LinkedHashMap<>();
        for (PaymentEvent event : dataset) {
            totals.merge(event.orderId(), event.amountVnd(), Long::sum);
        }
        return totals;
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-12-06T08:15:00Z");
        List<PaymentEvent> dataset = List.of(
                new PaymentEvent("EV-1", "DH-1", 100, now),
                new PaymentEvent("EV-2", "DH-2", 200, now),
                new PaymentEvent("EV-3", "DH-1", 300, now),
                new PaymentEvent("EV-4", "DH-3", 400, now),
                new PaymentEvent("EV-5", "DH-2", 500, now));

        for (List<PaymentEvent> batch : toBatches(dataset, 3)) {
            writeBatch(batch);
        }
        System.out.println("Tổng theo đơn: " + totalByOrder(dataset));
    }
}
```

Lưu thành `DataUnitDemo.java` rồi chạy `javac DataUnitDemo.java` và `java DataUnitDemo` (Java 17 trở lên). Kết quả:

```text
Ghi lô 3 record, tổng 600 VND
Ghi lô 2 record, tổng 900 VND
Tổng theo đơn: {DH-1=400, DH-2=700, DH-3=400}
```

**Điều chương trình minh họa:**

- `amountVnd` là **value**; `PaymentEvent` là **record** có ngữ cảnh.
- `toBatches(dataset, 3)` tạo hai **microbatch theo count** với kích thước 3 và 2; `List.copyOf` giữ mỗi batch là một snapshot danh sách độc lập.
- `writeBatch` biểu thị thao tác I/O ở **đơn vị batch**. Hàm mẫu chỉ in kết quả, **không thực sự ghi CSDL** hay có transaction.
- `totalByOrder(dataset)` tính toán theo **phạm vi dataset**, không đòi nạp dataset vào một batch duy nhất trong hệ phân tán thực tế.
- `validate` minh họa fail-fast. Nếu muốn tiếp tục xử lý các record hợp lệ, cần thêm kênh lỗi hoặc kết quả kiểm tra theo record thay vì dừng toàn bộ.

Hàm gom batch ở trên xử lý **danh sách hữu hạn** và chỉ flush theo `maxSize`. Với luồng vô hạn phải có thêm timer, giới hạn byte, tín hiệu hoàn tất/hủy, backpressure và quy tắc phục hồi khi một lần ghi thất bại. Ngoài ra, nếu cộng tiền dùng `long`, hệ thống thật phải tính cả nguy cơ overflow và chính sách biểu diễn tiền.

## 9. Đơn vị xử lý ảnh hưởng thế nào tới đồ thị và lập lịch?

Một đồ thị có thể đổi **đơn vị token trên cạnh** khi đi qua các node:

```mermaid
flowchart LR
    S["Nguồn<br/>PaymentEvent"] --> V["Validate<br/>1 record/lần"]
    V --> G["Group<br/>1 → N"]
    G --> W["BulkWrite<br/>1 batch/lần"]
    W --> U["Unpack result<br/>N → record results"]
    U --> O["Ack / Retry"]
```

Cần đặc tả rõ **cardinality** của node:

- **1 → 1:** chuẩn hóa một record, tạo một record.
- **1 → 0 hoặc 1:** lọc record không thỏa điều kiện.
- **1 → N:** tách một record thành nhiều sự kiện con, hoặc phát theo nhiều nhánh.
- **N → 1:** tổng hợp hoặc gom batch.
- **N → M:** phép join, window hoặc biến đổi phức tạp có khả năng thay đổi số lượng.

Nếu một node `N → 1` đợi “đủ N” mà nguồn có thể kết thúc sau N-1 phần tử, phải có quy tắc **flush lô cuối hoặc hủy lô**. Nếu node downstream đợi một kết quả cho từng record, node ghi batch phải **ánh xạ kết quả về record gốc** bằng `eventId` hoặc thứ tự có hợp đồng rõ, tránh giả định mọi batch đều ghi thành công.

### Thứ tự và khóa

Giả sử các sự kiện cùng `orderId` phải được xử lý theo trình tự. Nếu gom batch và gửi song song nhiều batch trên nhiều worker, record của cùng đơn có thể bị xử lý đảo thứ tự ngay cả khi nguồn phát đúng FIFO. Cần chiến lược partition theo khóa, cơ chế duy trì thứ tự trên mỗi partition hoặc cách giải quyết kết quả không phụ thuộc thứ tự.

### Parallelism và kích thước công việc

Batch lớn giảm số task phải lên lịch nhưng mỗi task chạy lâu hơn, có thể làm phân bố tải không đều. Batch quá nhỏ tạo nhiều task, overhead scheduler và giao tiếp tăng. Nếu có nhiều worker, cần xem cả **số partition** và **số batch có thể chạy đồng thời**; một dataset rất lớn chỉ có một partition vẫn có thể hạn chế parallelism.

## 10. Backpressure, giới hạn bộ nhớ và luồng nhiều phần tử

Kích thước một batch chưa nói đủ mức bộ nhớ cần dùng. Nếu mỗi worker cho phép `B` batch đang chờ, mỗi batch chứa tối đa `N` record, mỗi record trung bình `S` byte payload, lượng payload đang chờ xấp xỉ:

```text
M_payload ≈ B × N × S
```

Ví dụ `B = 4`, `N = 100`, `S = 2 KiB`, payload xấp xỉ `800 KiB` mỗi worker. Đây là ước lượng **chưa** tính object overhead, serialization, index, buffer của thư viện, nội dung trả về và biến động kích thước record. Không nên dùng nó làm giới hạn cấp phát RAM thực tế.

Nếu producer phát 1.000 record/giây nhưng consumer xử lý 700 record/giây, tồn đọng tăng trung bình khoảng `300 record/giây` nếu nguồn không bị điều tiết và dữ liệu không bị bỏ. Đổi batch size không tự giải quyết chênh lệch tốc độ lâu dài; cần giới hạn inflight và **truyền áp lực ngược** tới nguồn, tăng năng lực consumer hoặc có lưu trữ đệm phù hợp.

Trong **Reactive Streams**, `Subscriber` điều tiết nhu cầu bằng `Subscription.request(n)`. Cần hiểu đúng đơn vị của `n`:

- Với `Flow.Publisher<PaymentEvent>`, `request(10)` cấp quyền nhận tối đa **10 record**.
- Với `Flow.Publisher<List<PaymentEvent>>`, `request(10)` cấp quyền nhận tối đa **10 batch**, có thể tương ứng hàng trăm hoặc hàng nghìn record.
- Nếu một batch có kích thước biến động, giới hạn theo số batch **không tương đương** giới hạn theo số byte hoặc số record.

Một subscriber có thể gom record thành batch theo số lượng, nhưng chỉ nên yêu cầu thêm khi đủ năng lực giữ/ghi batch mới. Nếu `onNext` chỉ đẩy record sang một queue không giới hạn rồi gọi `request(1)` ngay, điểm quá tải đã bị chuyển vào queue nội bộ.

`CompletableFuture` phù hợp khi một tác vụ trả **một kết quả** và các bước phụ thuộc được nối bằng `thenApply`, `thenCompose`, `thenCombine`. Một future có thể đại diện kết quả của **một record**, **một batch** hoặc **một dataset**; kiểu `CompletableFuture<T>` không quyết định đơn vị nghiệp vụ. Việc tạo vô hạn future cho từng record không tự có backpressure; vẫn cần giới hạn concurrency và số task đang chờ.

## 11. Ranh giới thời gian: batch, window, watermark và checkpoint

Bốn khái niệm đều liên quan nhóm dữ liệu nhưng giải quyết những câu hỏi khác nhau:

| Khái niệm | Câu hỏi nó trả lời |
|---|---|
| **Microbatch** | Bao nhiêu dữ liệu được xử lý trong **một lượt thực thi**? |
| **Window** | Những sự kiện nào thuộc **cùng một phép tổng hợp**? |
| **Watermark** | Hệ thống ước lượng đã tiến đến đâu trong **event time**, để quyết định khi nào có thể đóng/mở rộng kết quả? |
| **Checkpoint** | Trạng thái và tiến độ nào được lưu để có thể **khôi phục** sau lỗi? |

Ví dụ luồng thanh toán có các event time `08:00:10`, `08:00:20`, `08:01:05`. Dù cả ba được nhận trong cùng một microbatch tại `08:01:10`, phép tổng hợp theo **cửa sổ một phút** có thể cần tách chúng vào hai nhóm. Một sự kiện của phút `08:00` có thể đến sau khi microbatch kế tiếp đã chạy; chính sách dữ liệu trễ và watermark phải được định nghĩa riêng.

Checkpoint cũng không mặc nhiên khớp ranh giới batch. Một engine có thể checkpoint sau nhiều batch hoặc ở các thời điểm độc lập. Các bảo đảm chống mất/trùng dữ liệu phải dựa trên giao thức nguồn–xử lý–sink và trạng thái phục hồi, thay vì kỳ vọng “ghi theo batch là exactly-once”.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chọn scalar nhưng đánh mất khóa/đơn vị | Ghép sai dữ liệu, không thể truy vết | Giữ record hoặc mang metadata tương ứng |
| Coi record là transaction | Ghi một phần dù schema hợp lệ | Nêu riêng hợp đồng atomicity/commit |
| Chỉ flush khi batch đủ N | Luồng ít tải chờ vô hạn; mất lô cuối khi đóng | Thêm timeout, completion và flush cuối |
| Batch theo count nhưng không giới hạn byte | Record lớn gây vượt bộ nhớ/request | Đặt cả max count và max bytes |
| Retry cả batch khi chỉ vài record lỗi | Ghi trùng phần đã thành công | Kết quả theo record, idempotency key |
| Fan-out cùng batch mutable cho nhiều nhánh | Nhánh thay đổi dữ liệu của nhau | Dùng dữ liệu bất biến hoặc copy có chủ đích |
| Gọi `request(n)` mà quên kiểu phần tử | Cấp quyền nhận quá nhiều record/batch | Ghi rõ đơn vị `T` của `Publisher<T>` |
| Coi microbatch là event-time window | Tổng hợp sai ở ranh giới thời gian | Định nghĩa window, event time, watermark riêng |
| Chia batch bất chấp thứ tự theo khóa | Record của cùng thực thể bị đảo | Partition theo khóa, sắp thứ tự hoặc logic idempotent |
| Tải toàn bộ dataset vào một process | OOM và điểm nghẽn parallelism | Partition, streaming aggregation hoặc distributed reduce |

## 13. Quy trình ra quyết định cho một cạnh dataflow

Khi thiết kế node mới, đặt các câu hỏi theo thứ tự:

1. **Phép biến đổi cần thông tin nào?** Một giá trị độc lập, toàn bộ trường của record, một nhóm liên quan hay cả phạm vi dataset?
2. **Ngữ nghĩa nào không thể làm mất?** Khóa, timestamp, thứ tự, đơn vị tiền tệ, phiên bản schema, quan hệ record với record?
3. **Ranh giới hoàn tất nằm ở đâu?** Một record xử lý xong, batch đủ/timeout, một window được đóng hay snapshot dataset hoàn chỉnh?
4. **Kết quả và lỗi trả theo đơn vị nào?** Một kết quả trên mỗi input hay kết quả tổng hợp, có phần tử lỗi từng phần và retry không?
5. **Nguồn và sink nhanh đến đâu?** Cần max count, max bytes, max wait, số batch inflight và backpressure bao nhiêu?
6. **Cần giữ thứ tự hoặc tính nhất quán theo khóa không?** Nếu có, định nghĩa partition và cách ghép kết quả.
7. **Có yêu cầu tái lập kết quả không?** Cần version schema, snapshot, watermark/cutoff, checkpoint và idempotency ở đâu?

Một nguyên tắc thiết kế hữu ích: **bắt đầu từ đơn vị nghiệp vụ nhỏ nhất vẫn đủ thông tin để tạo kết quả đúng**, sau đó quyết định cách gom các đơn vị đó thành batch/partition để đáp ứng hiệu năng. Cách này giúp tối ưu hệ thống mà không làm mờ hợp đồng dữ liệu.

## 14. Bài tập vận dụng

Một hệ thống nhận **2.000 giao dịch/giây**. Mỗi giao dịch chứa `eventId`, `accountId`, `amountMinor`, `currency` và `occurredAt`. Hệ thống phải: (a) từ chối sự kiện không hợp lệ, (b) ghi tất cả sự kiện hợp lệ vào kho dữ liệu, (c) tính tổng giao dịch theo `accountId` trong các cửa sổ event time 1 phút, và (d) lập báo cáo ngày.

Đề xuất đơn vị xử lý phù hợp cho từng bước và trả lời:

1. Vì sao bước kiểm tra hợp lệ nên nhận record thay vì chỉ `amountMinor`?
2. Ghi kho dữ liệu có thể nhận microbatch 200 record. Nếu trong một thời điểm chỉ còn 37 record hợp lệ rồi nguồn kết thúc, cần làm gì?
3. Với `Publisher<List<PaymentEvent>>`, `request(4)` có nghĩa là tối đa 4 record hay 4 batch?
4. Cửa sổ một phút có đồng nghĩa batch 200 record không?
5. Nếu một batch có 199 record đã ghi thành công và 1 record thất bại, có an toàn khi retry toàn bộ mà không dùng khóa chống trùng?
6. Nếu mỗi record trung bình 1 KiB payload và có 5 batch 200 record đang chờ, tổng payload xấp xỉ bao nhiêu (chưa tính overhead)?

**Đáp án gợi ý:**

1. Tính hợp lệ phụ thuộc nhiều trường: định danh, tài khoản, đơn vị tiền, thời gian và số tiền; mất ngữ cảnh làm kiểm tra thiếu.
2. Flush **lô cuối gồm 37 record**, hoặc thực hiện chính sách hoàn tất đã công bố; không được im lặng bỏ record.
3. Tối đa **4 batch** vì phần tử phát ra của publisher có kiểu `List<PaymentEvent>`.
4. Không. Window xác định nhóm theo **event time**; batch gom theo mục đích thực thi. Một window có thể trải qua nhiều batch.
5. Không an toàn nếu thao tác ghi không idempotent. Cần biết kết quả theo record hoặc dedup/idempotency để retry đúng.
6. `5 × 200 × 1 KiB = 1.000 KiB`, khoảng **0,98 MiB** payload, chưa tính object overhead và buffer khác.

### Ghi nhớ

**Value** phù hợp cho biến đổi đơn giản; **record** giữ ngữ nghĩa nghiệp vụ; **microbatch** là lựa chọn tối ưu số lượt xử lý/I/O; **dataset** xác định phạm vi logic của một phép tính. Mỗi khi đổi đơn vị giữa các nút dataflow, cần mô tả rõ kiểu dữ liệu, cardinality, khóa, thứ tự, ranh giới hoàn tất, xử lý lỗi, capacity và backpressure. Chọn đúng đơn vị giúp pipeline vừa **đúng nghĩa dữ liệu**, vừa đạt độ trễ, thông lượng và khả năng mở rộng mong muốn.
