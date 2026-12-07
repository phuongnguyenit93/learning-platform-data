# Phân biệt tính toán gia tăng với xử lý streaming nói chung

Trong **dataflow programming**, dữ liệu có thể được xử lý theo lô hữu hạn (batch) hoặc đến liên tục dưới dạng luồng (stream). Kết quả có thể được tính lại từ toàn bộ dữ liệu đầu vào, hoặc được cập nhật từ kết quả đã có bằng cách áp dụng phần thay đổi. Hai lựa chọn này liên quan đến nhau nhưng mô tả hai khía cạnh khác nhau của hệ thống.

**Xử lý streaming** mô tả cách dữ liệu đi vào và được xử lý theo thời gian: sự kiện đến liên tục, có thể không biết trước điểm kết thúc, và pipeline phản ứng khi có dữ liệu mới. **Tính toán gia tăng (incremental computation)** mô tả cách duy trì kết quả: khi đầu vào thay đổi, hệ thống tái sử dụng trạng thái/kết quả trước đó và chỉ tính phần bị ảnh hưởng thay vì tính lại toàn bộ.

Một pipeline streaming có thể chỉ thực hiện map/filter từng sự kiện mà không duy trì kết quả tổng hợp. Ngược lại, một báo cáo batch chạy mỗi giờ có thể đọc change log và cập nhật kết quả từ delta mà không quét lại toàn bộ bảng. Vì vậy, streaming và incremental computation thường kết hợp với nhau, nhưng không đồng nghĩa.

Thuật ngữ incremental đôi khi được dùng theo nghĩa rộng để chỉ mọi phép xử lý từng phần tử khi nó đến. Trong bài này, **incremental computation** được dùng theo nghĩa hẹp hơn: duy trì một kết quả dẫn xuất hoặc state đã có và cập nhật nó từ delta của dữ liệu nguồn. Cách định nghĩa này giúp phân biệt rõ với một stream stateless chỉ biến đổi rồi chuyển tiếp từng event.

## 1. Hai câu hỏi khác nhau

Khi thiết kế pipeline, hãy tách hai câu hỏi:

1. **Dữ liệu được cung cấp như thế nào?** Một tập dữ liệu hữu hạn được đọc theo batch, hay sự kiện đến liên tục theo stream?
2. **Kết quả được tính như thế nào?** Mỗi lần chạy tính lại từ đầu, hay giữ kết quả trước và cập nhật từ phần thay đổi?

Hai câu hỏi tạo thành hai trục độc lập:

| | Tính lại toàn bộ (full recomputation) | Tính toán gia tăng (incremental computation) |
| --- | --- | --- |
| Batch | Đọc toàn bộ dữ liệu và tính lại báo cáo | Đọc change set, cập nhật materialized result từ delta |
| Streaming | Xử lý từng event bằng map/filter hoặc phép tính không giữ kết quả dẫn xuất | Duy trì state và cập nhật aggregate/view khi event hoặc delta đến |

Đây là phân biệt quan trọng nhất của bài học. Một hệ thống có thể thuộc bất kỳ ô nào tùy mục tiêu và cách triển khai.

## 2. Xử lý streaming là gì?

Streaming xử lý dữ liệu khi dữ liệu đến, thường theo một chuỗi sự kiện không có kích thước cố định. Nguồn có thể là message broker, CDC log, telemetry, clickstream, file tail hoặc event bus.

```mermaid
flowchart LR
    S["Event source"] --> B["Broker / stream"]
    B --> O["Operator"]
    O --> D["Downstream / sink"]
    O -. "request / backpressure" .-> B
```

Đặc điểm thường gặp:

- Dữ liệu được tiếp nhận liên tục hoặc theo đợt nhỏ.
- Pipeline xử lý khi event đến thay vì chờ tập dữ liệu hoàn chỉnh.
- Có thể có độ trễ thấp và kết quả được cập nhật thường xuyên.
- Nguồn có thể không kết thúc; pipeline cần quản lý lifecycle, checkpoint và cancellation.
- Sự kiện có thể đến trễ, trùng lặp hoặc sai thứ tự.
- Queue, concurrency và backpressure ảnh hưởng trực tiếp đến vận hành.

### 2.1. Streaming không nhất thiết phải giữ state

Ví dụ pipeline stateless:

```text
Event -> validate -> map fields -> filter invalid -> emit
```

Mỗi event được xử lý độc lập. Operator không cần biết tổng số event trước đó, không duy trì tổng doanh thu hoặc số lượng theo khách hàng. Đây vẫn là streaming vì dữ liệu được xử lý liên tục.

Ví dụ:

- Chuẩn hóa tên trường trong từng message.
- Lọc event không hợp lệ.
- Chuyển đổi định dạng JSON sang Avro.
- Gắn metadata tiếp nhận vào mỗi event.
- Chuyển tiếp event đến một topic khác.

Các phép biến đổi này có thể rất hữu ích mà không cần duy trì một kết quả dẫn xuất tích lũy.

### 2.2. Streaming có thể giữ state

Một stream processor cũng có thể giữ state:

```text
Incoming order event
    -> identify customer
    -> update customer order count
    -> emit current count
```

Ở đây mỗi event làm thay đổi một aggregate đã có. Operator không cần quét lại mọi đơn hàng của khách hàng sau mỗi event; nó cập nhật state bằng phần thay đổi mới. Đây vừa là xử lý streaming vừa là tính toán gia tăng.

## 3. Tính toán gia tăng là gì?

Tính toán gia tăng duy trì một kết quả đã được tính trước. Khi dữ liệu nguồn thay đổi, hệ thống xác định phần thay đổi và cập nhật kết quả bị ảnh hưởng.

Gọi:

- \(D\): dữ liệu hiện tại.
- \(F\): phép tính tạo ra kết quả.
- \(V=F(D)\): kết quả đã được duy trì.
- \(\Delta D\): phần thay đổi của dữ liệu.
- \(\Delta V\): thay đổi cần áp dụng vào kết quả.

Thay vì tính lại:

\[
V'=F(D+\Delta D)
\]

hệ thống tìm cách cập nhật:

\[
V'=V+\Delta V
\]

Trong đó \(\Delta V\) được suy ra từ \(\Delta D\), kết quả hiện tại và có thể cả state phụ trợ. Ký hiệu cộng ở đây biểu thị phép cập nhật phù hợp với cấu trúc dữ liệu; với deletion hoặc correction, delta có thể mang giá trị âm hoặc thao tác loại bỏ.

### 3.1. Ví dụ tổng doanh thu

Giả sử doanh thu hiện tại của cửa hàng là 1.000.000 đồng. Có một đơn hàng mới trị giá 200.000 đồng:

**Full recomputation**

1. Đọc toàn bộ đơn hàng liên quan.
2. Cộng lại giá trị của tất cả đơn.
3. Ghi tổng mới là 1.200.000 đồng.

**Incremental computation**

1. Đọc sự kiện đơn hàng mới.
2. Lấy tổng hiện tại 1.000.000 đồng.
3. Cộng delta 200.000 đồng.
4. Ghi tổng mới là 1.200.000 đồng.

Nếu mỗi ngày có hàng triệu đơn nhưng mỗi lần chỉ có vài thay đổi, cách gia tăng có thể giảm đáng kể lượng dữ liệu phải đọc.

### 3.2. Không phải phép tính nào cũng có delta đơn giản

| Phép tính | State gia tăng thường dùng | Khi có thay đổi |
| --- | --- | --- |
| Count | Số đếm | Tăng/giảm 1 |
| Sum | Tổng | Cộng/trừ giá trị thay đổi |
| Average | Sum và count | Cập nhật cả tổng lẫn số phần tử |
| Min/Max | Giá trị cực trị và có thể cấu trúc phụ trợ | Thêm giá trị dễ; xóa cực trị hiện tại cần tìm giá trị kế tiếp |
| Distinct count | Set hoặc sketch | Thêm dễ hơn xóa; cần biết giá trị còn xuất hiện ở nơi khác không |
| Top-K | Heap/index hoặc cấu trúc xếp hạng | Cần cập nhật thứ hạng và ứng viên thay thế |
| Join | Index/state của hai phía | Thay đổi một phía có thể tạo/xóa nhiều cặp kết quả |

Incremental computation không đơn giản là cộng thêm event mới. Khi có update, delete, correction hoặc retraction, hệ thống phải loại bỏ đóng góp cũ và thêm đóng góp mới. Nếu phép tính không hỗ trợ delta hiệu quả, recompute một phần hoặc toàn bộ có thể là lựa chọn đúng hơn.

## 4. Bốn trường hợp kết hợp batch/stream và recompute/incremental

### 4.1. Batch + full recomputation

Một báo cáo doanh thu chạy lúc nửa đêm:

```mermaid
flowchart LR
    D["All order rows"] --> Q["Aggregate from scratch"]
    Q --> V["Daily sales report"]
    V --> DB["Replace report table"]
```

Hệ thống đọc lại toàn bộ dữ liệu cần thiết và tạo kết quả mới. Cách này dễ hiểu, dễ kiểm tra và có thể phù hợp khi dữ liệu không quá lớn hoặc báo cáo không cần cập nhật liên tục.

### 4.2. Batch + incremental computation

Một job chạy mỗi 5 phút đọc change log từ vị trí đã checkpoint:

```mermaid
flowchart LR
    C["CDC / changed rows"] --> I["Compute deltas"]
    V["Existing materialized view"] --> I
    I --> U["Apply updates"]
    U --> N["New materialized view"]
```

Job vẫn chạy theo batch, nhưng mỗi lần chỉ xử lý các thay đổi mới. Đây là incremental batch processing; không cần một stream vô hạn đang hoạt động liên tục.

### 4.3. Streaming + xử lý stateless

Một consumer nhận từng message và chuyển đổi schema:

```text
Message -> parse -> validate -> map -> publish
```

Consumer xử lý liên tục nhưng không cần giữ kết quả tổng hợp trước đó. Đây là streaming, nhưng không phải ví dụ điển hình của incremental maintenance một view.

### 4.4. Streaming + incremental computation

Một consumer nhận sự kiện đơn hàng và cập nhật tổng theo cửa hàng:

```mermaid
flowchart LR
    E["Order event"] --> K["Extract storeId"]
    K --> S["Read aggregate state"]
    S --> U["Apply delta"]
    U --> V["Updated store total"]
    V --> O["Emit / persist"]
```

Đây là sự kết hợp phổ biến trong hệ thống dataflow: event đến liên tục và mỗi event cập nhật state đã duy trì.

## 5. Phân biệt bằng ví dụ cụ thể

Giả sử cần tính số đơn và tổng giá trị đơn hàng theo cửa hàng.

| Tình huống | Streaming? | Incremental? | Lý do |
| --- | --- | --- | --- |
| Mỗi đêm đọc toàn bộ bảng Orders và tính lại | Không nhất thiết | Không | Batch full recomputation |
| Mỗi 5 phút đọc CDC từ offset trước và cập nhật bảng tổng | Không nhất thiết | Có | Batch incremental |
| Consumer đọc event rồi đổi tên trường và chuyển tiếp | Có | Không theo nghĩa duy trì aggregate | Stream stateless |
| Consumer đọc event và cập nhật count/sum theo store | Có | Có | Stream incremental state |
| API nhận request rồi cập nhật cache tổng từ delta | Không nhất thiết | Có | Incremental update theo request |
| Job streaming cứ mỗi event lại quét toàn bộ bảng để tính tổng | Có | Không hiệu quả | Streaming input nhưng full recomputation |

Một hệ thống thực tế còn có thể kết hợp nhiều cách: streaming cập nhật view nhanh, batch định kỳ đối soát và sửa sai, rồi checkpoint state để phục hồi.

## 6. Delta: phần thay đổi cần được truyền qua đồ thị

Trong dataflow graph, một node nhận dữ liệu từ upstream và tạo kết quả cho downstream. Với full recomputation, node có thể nhận toàn bộ input hiện tại. Với incremental computation, node nhận delta và cập nhật output hiện tại.

```mermaid
flowchart TD
    A["Source data"] --> B["Transform A"]
    B --> C["Aggregate B"]
    C --> D["Materialized result"]
    A -. "delta input" .-> A2["Incremental path"]
    A2 --> B2["Update affected state"]
    B2 --> C2["Compute output delta"]
    C2 --> D2["Apply delta to result"]
```

Ví dụ dữ liệu đầu vào thay đổi từ:

```text
Orders before:
O1 = 100
O2 = 200
Total = 300
```

Sau đó O2 được sửa từ 200 thành 250:

```text
Delta:
remove old contribution: -200
add new contribution:    +250
net delta:                +50

Updated total = 300 + 50 = 350
```

Nếu chỉ nhận event "O2 changed to 250" mà không biết đóng góp cũ là 200, hệ thống cần đọc state hiện tại của O2 hoặc event phải mang cả old/new value. Nếu không, không thể trừ đúng phần cũ.

### 6.1. Insert, update và delete

Một change stream thường cần biểu diễn:

| Thay đổi | Delta logic |
| --- | --- |
| Insert row mới | Thêm đóng góp mới |
| Update row | Gỡ đóng góp cũ, thêm đóng góp mới |
| Delete row | Gỡ đóng góp cũ |
| Correction/retraction | Thu hồi kết quả trước và áp dụng kết quả sửa |

Với aggregate sum, update từ 200 lên 250 có thể biểu diễn thành \(-200,+250\). Với count, update một row vẫn có thể có delta count bằng 0 nếu row tiếp tục thuộc cùng nhóm; nhưng nếu row chuyển từ store A sang store B, count của A giảm 1 và count của B tăng 1.

### 6.2. Multiset/bag semantics

Trong nhiều hệ thống dữ liệu, hai row giống nhau vẫn có thể là hai lần xuất hiện riêng. Khi đó dữ liệu có semantics dạng multiset (bag), không phải set thuần túy. Một retraction phải thu hồi đúng một lần xuất hiện hoặc đúng số lượng multiplicity, không xóa mọi row có cùng giá trị.

Đây là lý do delta trong hệ thống dữ liệu có thể cần trọng số dương/âm hoặc ID/version của bản ghi, thay vì chỉ truyền giá trị mới.

## 7. Tính toán gia tăng có thể chạy trên batch

Không cần một stream vô hạn để dùng incremental computation. Nhiều hệ thống batch duy trì checkpoint/offset của change log:

1. Lần chạy đầu đọc toàn bộ dữ liệu và tạo materialized view.
2. Lưu vị trí change log đã xử lý.
3. Lần chạy tiếp theo chỉ đọc thay đổi sau vị trí đó.
4. Tính delta và cập nhật view.
5. Commit kết quả cùng vị trí đã xử lý theo cơ chế nhất quán.

Ví dụ:

```text
01:00  Full snapshot -> sales_by_store
01:05  CDC batch 1    -> apply deltas
01:10  CDC batch 2    -> apply deltas
01:15  CDC batch 3    -> apply deltas
```

Batch incremental phù hợp khi:

- Không cần phản hồi từng millisecond.
- Có thể gom thay đổi thành micro-batch.
- Nguồn dữ liệu cung cấp CDC, change table, sequence hoặc offset có thể tiếp tục từ lần chạy trước.
- Muốn giảm chi phí đọc toàn bộ dữ liệu.
- Có cửa sổ bảo trì hoặc lịch chạy định kỳ.

Điều quan trọng là không bỏ sót thay đổi giữa hai lần chạy. Offset, checkpoint và commit của output cần được phối hợp để không đánh dấu dữ liệu đã xử lý trước khi kết quả được lưu bền.

## 8. Streaming không tự động có incremental state

Một stream consumer có thể xử lý từng event nhưng không tái sử dụng kết quả trước:

```java
event -> validate(event)
      -> mapToOutput(event)
      -> publish(output)
```

Mỗi event được biến đổi độc lập. Không có aggregate state cần duy trì.

Một ví dụ khác: consumer nhận event "refresh report" rồi truy vấn toàn bộ bảng để tính lại báo cáo. Input là streaming command, nhưng phép tính bên trong vẫn là full recomputation.

Do đó, không nên suy ra rằng một ứng dụng dùng Kafka, Reactive Streams, Flow hoặc một message broker thì mọi phép tính của nó đều là incremental computation. Framework vận chuyển/điều phối dữ liệu không tự quyết định thuật toán cập nhật kết quả.

## 9. Khi nào incremental computation đáng dùng?

Incremental computation có lợi khi chi phí cập nhật nhỏ hơn đáng kể so với tính lại toàn bộ:

- Dataset lớn nhưng mỗi lần chỉ có ít thay đổi.
- Kết quả được đọc nhiều lần và cần duy trì gần thời gian thực.
- Phép tính có thể cập nhật bằng delta.
- Có thể xác định chính xác dependency bị ảnh hưởng.
- Có cơ chế lưu state và phục hồi đáng tin cậy.

Full recomputation vẫn có thể phù hợp khi:

- Dataset nhỏ hoặc phép tính rẻ.
- Hầu hết dữ liệu thay đổi trong mỗi lần chạy.
- Logic delta quá phức tạp hoặc khó kiểm chứng.
- Cần đối soát định kỳ với kết quả chuẩn.
- State incrementally maintained đã mất đồng bộ và cần rebuild.

### 9.1. So sánh chi phí

Gọi:

- \(N\): tổng số bản ghi đầu vào.
- \(k\): số bản ghi thay đổi trong một chu kỳ.
- \(C_f(N)\): chi phí tính lại toàn bộ.
- \(C_\Delta(k,S)\): chi phí áp dụng delta trên k thay đổi với state hiện tại S.

Full recomputation có chi phí gần:

\[
C_{\text{full}}=C_f(N)
\]

Incremental maintenance có chi phí gần:

\[
C_{\text{inc}}=C_\Delta(k,S)+C_{\text{state}}+C_{\text{coordination}}
\]

Nếu \(k\ll N\) và delta rẻ, incremental có thể tiết kiệm đáng kể. Nhưng nếu mỗi thay đổi ảnh hưởng đến phần lớn kết quả hoặc state rất lớn, chi phí delta và coordination có thể không thấp hơn recompute.

Ví dụ, một thay đổi tên sản phẩm có thể chỉ ảnh hưởng vài cache entry; nhưng một thay đổi quy tắc thuế có thể ảnh hưởng mọi đơn hàng lịch sử. Khi đó một rebuild có kiểm soát có thể đơn giản và an toàn hơn việc phát hàng tỷ delta nhỏ.

## 10. Các yêu cầu đúng đắn của incremental processing

Khi tái sử dụng state, hệ thống phải giữ state đồng bộ với dữ liệu nguồn. Những vấn đề quan trọng:

### 10.1. Idempotency và duplicate events

Một event có thể được phát lại sau retry hoặc recovery. Nếu cộng sum hai lần, aggregate bị tăng sai. Cần event ID, version, deduplication hoặc giao thức exactly-once phù hợp.

Exactly-once ở một broker không tự bảo đảm side effect bên ngoài chỉ xảy ra một lần. Output và offset/checkpoint cần được commit nhất quán; sink cần idempotency hoặc transaction phù hợp.

### 10.2. Ordering và out-of-order updates

Nếu update version 3 đến trước version 2, không được để version cũ ghi đè state mới. Có thể dùng sequence/version đơn điệu theo entity hoặc khóa nghiệp vụ.

### 10.3. Delete và retraction

Incremental aggregate phải biết đóng góp cũ để trừ khỏi kết quả. Với min/max, distinct count hoặc join, xóa có thể cần state phụ trợ lớn hơn sum/count.

### 10.4. State checkpoint và recovery

State cần được checkpoint cùng vị trí nguồn đã xử lý. Nếu chỉ khôi phục state mà không khôi phục offset tương ứng, có thể bỏ sót hoặc áp dụng lặp delta.

### 10.5. Schema và logic thay đổi

Khi công thức aggregate hoặc schema đầu vào đổi, state cũ có thể không còn tương thích. Cần version state, migration hoặc rebuild từ nguồn chuẩn.

## 11. Ví dụ Java: cập nhật aggregate từ thay đổi đơn hàng

Ví dụ Java 17 dưới đây duy trì tổng số đơn và tổng giá trị theo khách hàng. Mỗi event có order ID và version:

- Insert: thêm đóng góp của đơn.
- Update: trừ đóng góp cũ rồi cộng đóng góp mới.
- Delete: trừ đóng góp cũ.
- Event có version không mới hơn version đã áp dụng sẽ bị bỏ qua, giúp chống replay cũ và duplicate cùng version.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

public class IncrementalSalesViewDemo {
    record OrderChange(
            String orderId,
            long version,
            String customerId,
            long amountCents,
            boolean deleted
    ) {}

    record OrderSnapshot(String customerId, long amountCents) {}

    record CustomerSummary(
            long orderCount,
            long totalCents,
            double averageCents
    ) {}

    static final class Totals {
        long count;
        long sumCents;
    }

    static final class SalesView {
        private final Map<String, OrderSnapshot> activeOrders =
                new HashMap<>();
        private final Map<String, Long> latestVersion =
                new HashMap<>();
        private final Map<String, Totals> totals =
                new HashMap<>();

        boolean apply(OrderChange change) {
            if (change.orderId() == null
                    || change.orderId().isBlank()) {
                throw new IllegalArgumentException("orderId is required");
            }
            if (change.version() <= 0) {
                throw new IllegalArgumentException("version must be positive");
            }
            if (!change.deleted()
                    && (change.customerId() == null
                    || change.customerId().isBlank()
                    || change.amountCents() < 0)) {
                throw new IllegalArgumentException("invalid order data");
            }

            long previousVersion =
                    latestVersion.getOrDefault(change.orderId(), 0L);
            if (change.version() <= previousVersion) {
                return false; // Duplicate hoặc event cũ.
            }

            OrderSnapshot oldOrder = activeOrders.remove(change.orderId());
            if (oldOrder != null) {
                adjust(oldOrder.customerId(), -1, -oldOrder.amountCents());
            }

            if (!change.deleted()) {
                OrderSnapshot newOrder = new OrderSnapshot(
                        change.customerId(), change.amountCents());
                activeOrders.put(change.orderId(), newOrder);
                adjust(newOrder.customerId(), 1, newOrder.amountCents());
            }

            // Giữ version kể cả khi delete để chặn event cũ làm sống lại đơn.
            latestVersion.put(change.orderId(), change.version());
            return true;
        }

        private void adjust(
                String customerId, long countDelta, long amountDelta) {
            Totals value = totals.computeIfAbsent(
                    customerId, ignored -> new Totals());
            value.count += countDelta;
            value.sumCents += amountDelta;

            if (value.count == 0) {
                totals.remove(customerId);
            }
        }

        Map<String, CustomerSummary> snapshot() {
            Map<String, CustomerSummary> result = new TreeMap<>();
            totals.forEach((customerId, value) -> {
                double average = value.count == 0
                        ? 0.0
                        : (double) value.sumCents / value.count;
                result.put(customerId, new CustomerSummary(
                        value.count, value.sumCents, average));
            });
            return result;
        }
    }

    public static void main(String[] args) {
        SalesView view = new SalesView();

        view.apply(new OrderChange("O-1", 1, "alice", 10_000, false));
        view.apply(new OrderChange("O-2", 1, "alice", 5_000, false));
        view.apply(new OrderChange("O-3", 1, "bob", 7_000, false));

        // Sửa O-1: loại đóng góp 10.000 cũ, thêm 12.000 mới.
        view.apply(new OrderChange("O-1", 2, "alice", 12_000, false));

        // Xóa O-2: trừ đóng góp cũ 5.000 của alice.
        view.apply(new OrderChange("O-2", 2, null, 0, true));

        // Duplicate version 2: không được cộng O-1 lần thứ hai.
        boolean duplicateApplied =
                view.apply(new OrderChange("O-1", 2, "alice", 12_000, false));

        System.out.println("duplicateApplied=" + duplicateApplied);
        view.snapshot().forEach((customer, summary) ->
                System.out.printf(
                        "%s count=%d totalCents=%d averageCents=%.1f%n",
                        customer,
                        summary.orderCount(),
                        summary.totalCents(),
                        summary.averageCents()));
    }
}
```

Lưu thành `IncrementalSalesViewDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac IncrementalSalesViewDemo.java
java IncrementalSalesViewDemo
```

Kết quả:

```text
duplicateApplied=false
alice count=1 totalCents=12000 averageCents=12000.0
bob count=1 totalCents=7000 averageCents=7000.0
```

### Phân tích ví dụ

- State aggregate chỉ giữ count và sum cho từng khách hàng; không quét lại mọi đơn hàng để tính tổng sau mỗi event.
- Map activeOrders lưu đóng góp hiện tại của từng order để có thể trừ đúng khi update/delete.
- latestVersion chặn duplicate và event cũ; version của delete được giữ như tombstone để event cũ không làm sống lại đơn.
- Mỗi update thay thế đóng góp cũ bằng đóng góp mới; delete chỉ loại đóng góp cũ.
- Tiền được lưu bằng số nguyên cents để tránh sai số floating-point trong phép cộng tiền.

Đây là ví dụ một JVM, xử lý event tuần tự. Production cần lưu state và source offset/checkpoint bền vững, xử lý đồng thời theo order ID, giới hạn vòng đời version tombstone và phối hợp commit output với offset. Nếu update và delete có thể đến từ nhiều partition, cần bảo đảm version/ordering theo order ID.

## 12. Cùng một dữ liệu thay đổi, hai cách cập nhật kết quả

Giả sử materialized view đang có tổng doanh thu theo cửa hàng:

```text
store-A = 1.000.000
store-B =   500.000
```

Một đơn hàng trị giá 100.000 chuyển từ store-A sang store-B.

**Full recomputation**

- Đọc lại tất cả đơn hàng hiện tại.
- Group theo store.
- Tính lại tổng cho mọi cửa hàng.

**Incremental computation**

- Trừ 100.000 khỏi store-A.
- Cộng 100.000 vào store-B.
- Các cửa hàng khác giữ nguyên.

Kết quả:

```text
store-A = 900.000
store-B = 600.000
```

Nếu chỉ cộng 100.000 cho store-B mà không trừ khỏi store-A, view sẽ sai. Khi một row đổi key/group, delta phải cập nhật cả nhóm cũ lẫn nhóm mới.

## 13. Tính toán gia tăng trên các phép toán phổ biến

### 13.1. Filter

Với điều kiện cố định, insert row thỏa điều kiện sẽ thêm row vào output; delete row thỏa điều kiện sẽ loại row khỏi output. Nếu một field tham gia predicate đổi từ không thỏa sang thỏa, output cần thêm row; chiều ngược lại cần retract.

### 13.2. Map/projection

Nếu một field nguồn thay đổi, chỉ output tương ứng cần được cập nhật. Nếu map là hàm thuần và row có identity ổn định, có thể tính lại projection của row đó.

### 13.3. Group-by aggregate

Sum/count/average thường hỗ trợ delta tốt. Với average, phải giữ sum và count; chỉ lưu average hiện tại là không đủ để cập nhật chính xác khi có insert/delete.

### 13.4. Join

Khi một row ở phía A thay đổi, có thể cần tìm các row khớp ở phía B để thêm hoặc loại bỏ các cặp join. Vì vậy hệ thống thường duy trì index/state của cả hai phía. Một thay đổi đơn lẻ có thể tạo ra nhiều output delta nếu có nhiều match.

### 13.5. Sort, top-K và distinct

Các phép toán phụ thuộc thứ hạng hoặc tính duy nhất thường cần cấu trúc phụ trợ. Xóa phần tử đang đứng đầu top-K có thể yêu cầu tìm ứng viên tiếp theo; xóa một giá trị distinct chỉ làm count distinct giảm nếu không còn bản ghi nào khác chứa giá trị đó.

Không phải mọi operator đều có delta rẻ. Khi chi phí state và maintenance cao, full recomputation hoặc recompute theo partition có thể là lựa chọn hợp lý.

## 14. Streaming, window và incremental aggregate

Streaming window aggregation thường là ví dụ của incremental computation:

1. Mỗi event đến được gán vào window.
2. Operator tìm state của window/key.
3. Aggregate được cập nhật bằng event mới.
4. Trigger/watermark quyết định khi nào phát kết quả.
5. State được giữ thêm nếu cho phép late event rồi cleanup theo lifecycle.

Tuy nhiên, không phải mọi window operator đều chỉ cập nhật bằng một phép cộng đơn giản. Late event, correction, delete, session merge hoặc join có thể làm thay đổi state và kết quả đã phát.

Nếu một framework phát early result nhiều lần, sink phải hiểu đây là update của cùng một window, không phải nhiều kết quả độc lập cần cộng dồn. Có thể cần upsert key gồm group key và window boundary, hoặc phát changelog có loại INSERT/UPDATE/DELETE.

## 15. Khi nào dùng streaming, khi nào dùng incremental?

Hai lựa chọn phục vụ mục tiêu khác nhau:

| Nhu cầu | Hướng tiếp cận |
| --- | --- |
| Phản ứng ngay khi event đến | Streaming |
| Giảm thời gian tính lại view lớn khi ít row thay đổi | Incremental computation |
| Xử lý sự kiện liên tục và cập nhật aggregate | Streaming + incremental |
| Chạy báo cáo định kỳ từ change log | Batch + incremental |
| Chuyển đổi từng message độc lập | Stateless streaming |
| Logic thay đổi nhiều, delta khó kiểm chứng | Có thể chọn recomputation |
| Cần rebuild hoặc đối soát toàn bộ | Batch full recomputation |

Không nên chọn streaming chỉ vì muốn nhanh nếu downstream không thể theo kịp hoặc nghiệp vụ không cần kết quả liên tục. Không nên chọn incremental chỉ để tránh full scan nếu việc duy trì state, xử lý delete và recovery phức tạp hơn lợi ích thu được.

## 16. Các trade-off của incremental computation

### Lợi ích

- Tái sử dụng kết quả đã có.
- Giảm lượng dữ liệu cần đọc và số phép tính lặp lại.
- Cập nhật kết quả nhanh khi delta nhỏ.
- Có thể giảm chi phí I/O, CPU và độ trễ của view.
- Cho phép duy trì materialized view hoặc derived state gần thời gian thực.

### Chi phí và rủi ro

- Phải giữ state và metadata dependency.
- Cần xử lý duplicate, out-of-order, update, delete và retraction.
- State có thể tăng theo key cardinality hoặc thời gian lưu giữ.
- Checkpoint, migration và recovery phức tạp hơn.
- Delta bug có thể tích lũy sai lệch lâu dài.
- Một số thay đổi có fan-out rất lớn, làm mất lợi thế incremental.

### Full recomputation vẫn có vai trò

Recompute toàn bộ hoặc theo partition hữu ích để:

- Tạo baseline ban đầu.
- Đối soát incremental result.
- Phục hồi sau lỗi logic hoặc mất state.
- Áp dụng thay đổi lớn về schema/công thức.
- Đơn giản hóa những phép tính không có delta dễ kiểm chứng.

Nhiều hệ thống trưởng thành dùng cả hai: incremental update cho đường chạy thường ngày và periodic rebuild/reconciliation để phát hiện sai lệch.

## 17. Đo lường và kiểm tra tính đúng đắn

Các metric giúp so sánh incremental với recomputation:

| Metric | Ý nghĩa |
| --- | --- |
| input_change_rate | Tốc độ thay đổi dữ liệu |
| delta_size | Số row/event thay đổi trong mỗi chu kỳ |
| recompute_rows_scanned | Số row đọc khi tính lại |
| incremental_updates_applied | Số delta đã áp dụng |
| state_size | Dung lượng state đang giữ |
| dependency_fanout | Số kết quả bị ảnh hưởng bởi một thay đổi |
| checkpoint_duration | Thời gian lưu state/offset |
| replay_count | Số event phải phát lại |
| duplicate_or_stale_events | Số event trùng hoặc cũ bị bỏ qua |
| reconciliation_diff | Chênh lệch giữa incremental result và full recompute |
| end_to_end_lag | Độ trễ từ nguồn đến kết quả |

Một cách kiểm tra quan trọng là định kỳ tính lại một mẫu hoặc toàn bộ view từ nguồn chuẩn rồi so sánh với kết quả incremental. Nếu khác nhau, cần điều tra delta bị mất, duplicate, ordering, delete, version hoặc bug trong logic aggregate.

### Kiểm thử nên bao gồm

- Insert, update và delete.
- Duplicate event và replay sau restart.
- Event cũ đến sau event mới.
- Một row chuyển key/group.
- Một thay đổi ảnh hưởng nhiều derived nodes.
- State được checkpoint nhưng output chưa commit và ngược lại.
- Schema hoặc công thức aggregate đổi.
- Rebuild toàn bộ cho kết quả khớp với incremental result.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Streaming đồng nghĩa incremental | Streaming nói về cách dữ liệu đến; incremental nói về cách cập nhật kết quả |
| Có message broker là có incremental computation | Broker vận chuyển dữ liệu; thuật toán phía consumer quyết định có duy trì delta/state hay không |
| Mỗi event được xử lý ngay là incremental | Stateless map/filter cũng xử lý từng event mà không duy trì kết quả dẫn xuất |
| Incremental bắt buộc phải chạy liên tục | Batch job có thể đọc delta và cập nhật view |
| Chỉ cần cộng event mới | Update/delete cần thu hồi đóng góp cũ; duplicate cần được chống |
| Incremental luôn nhanh hơn | State, coordination và delta fan-out có thể đắt hơn recompute |
| Exactly-once broker bảo đảm view đúng | Cần phối hợp state, offset, output và side effect |
| Có state là có thể khôi phục | Cần checkpoint nhất quán với vị trí nguồn và schema/version tương thích |

## 19. Bài tập áp dụng

### Bài 1 — Phân loại pipeline

Một job chạy mỗi giờ, đọc CDC từ offset lần trước và cập nhật bảng tổng doanh thu. Đây là streaming hay incremental computation?

**Gợi ý:** Đây là batch incremental nếu job đọc một lô change record theo lịch và cập nhật view từ delta. Không cần stream chạy liên tục.

### Bài 2 — Stateless stream

Một consumer nhận JSON liên tục, kiểm tra schema rồi chuyển thành Avro. Consumer không giữ aggregate hoặc kết quả trước đó. Đây có phải incremental computation không?

**Gợi ý:** Đây là streaming stateless. Nó xử lý từng event, nhưng không duy trì một derived result bằng delta.

### Bài 3 — Update một đơn hàng

Tổng doanh thu hiện tại là 1.000.000 đồng. Đơn hàng đang đóng góp 100.000 đồng được sửa thành 80.000 đồng. Delta cần áp dụng là bao nhiêu?

**Gợi ý:** Trừ 100.000 rồi cộng 80.000; net delta là -20.000. Tổng mới là 980.000 đồng.

### Bài 4 — Chuyển nhóm

Một đơn 200.000 đồng chuyển từ store-A sang store-B. Cần cập nhật những aggregate nào?

**Gợi ý:** Trừ count 1 và sum 200.000 khỏi store-A; cộng count 1 và sum 200.000 cho store-B.

### Bài 5 — Chọn recompute

Một thay đổi quy tắc tính thuế ảnh hưởng đến mọi giao dịch lịch sử. Có nên cố áp dụng delta cho từng giao dịch không?

**Gợi ý:** Có thể không. Full rebuild hoặc recompute theo partition thường dễ kiểm chứng hơn khi thay đổi ảnh hưởng gần như toàn bộ dữ liệu.

### Bài 6 — Phục hồi sau crash

Consumer đã cập nhật state trong RAM nhưng crash trước khi commit offset nguồn. Khi restart, event được phát lại. Rủi ro là gì?

**Gợi ý:** Nếu state đã được phục hồi từ checkpoint có chứa update nhưng offset chưa tương ứng, event có thể được áp dụng lần hai. State, output và offset cần được checkpoint/commit nhất quán hoặc update phải idempotent.

## 20. Checklist lựa chọn mô hình

Trước khi thiết kế pipeline, hãy xác định:

1. Nguồn là batch hữu hạn, micro-batch hay stream liên tục?
2. Kết quả cần tính lại toàn bộ hay duy trì từ delta?
3. Có bao nhiêu dữ liệu thay đổi so với tổng dataset?
4. Có thể xác định chính xác row/key/derived node bị ảnh hưởng không?
5. Phép tính hỗ trợ insert, update, delete và retraction như thế nào?
6. State cần lưu gì và vòng đời của state ra sao?
7. Duplicate, ordering, replay và idempotency được xử lý thế nào?
8. Source offset, checkpoint và sink commit có nhất quán không?
9. Có cần event-time window, watermark hoặc late-event handling không?
10. Khi nào nên rebuild hoặc reconciliation toàn bộ?
11. Metric nào so sánh chi phí delta với recomputation?
12. Độ trễ, throughput và consistency nào là yêu cầu thực tế?

## 21. Tổng kết

**Xử lý streaming** mô tả cách dữ liệu đến và được xử lý liên tục. **Tính toán gia tăng** mô tả cách kết quả được duy trì bằng cách áp dụng phần thay đổi lên state/kết quả đã có. Streaming có thể stateless hoặc stateful; incremental computation có thể chạy theo stream, micro-batch hoặc batch định kỳ.

Hãy chọn mô hình theo hai câu hỏi riêng: dữ liệu đến theo cách nào và kết quả nên được tính/cập nhật ra sao. Incremental có lợi khi delta nhỏ và có thể cập nhật đúng; recomputation có thể tốt hơn khi thay đổi lớn hoặc logic delta quá phức tạp. Trong cả hai trường hợp, state, version, ordering, checkpoint và recovery phải được thiết kế để kết quả không bị mất, lặp hoặc sai lệch.

Một pipeline dataflow tốt có thể kết hợp streaming để tiếp nhận dữ liệu kịp thời, incremental computation để cập nhật kết quả hiệu quả, và recomputation định kỳ để đối soát cũng như phục hồi độ tin cậy.
