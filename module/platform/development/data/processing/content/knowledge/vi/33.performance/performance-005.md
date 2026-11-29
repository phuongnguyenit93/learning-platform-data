# Giảm số lượt dữ liệu trung gian và sao chép không cần thiết

Khi xử lý một tập dữ liệu lớn, chi phí không chỉ nằm ở phép tính lọc, biến đổi, join hay tổng hợp. Mỗi lần dựng một danh sách trung gian, sao chép mảng, chuyển đổi object hoặc serialize lại dữ liệu đều có thể làm tăng cấp phát bộ nhớ, áp lực garbage collector (GC), băng thông bộ nhớ và độ trễ. Trong pipeline nhiều bước, các chi phí này cộng dồn, đặc biệt khi dữ liệu đi qua nhiều tiến trình hoặc phải xử lý liên tục.

Bài học thuộc chương **Hiệu năng** của module **DATA_PROCESSING**. Ta sử dụng Java Collections và Stream API để học cách giảm số lượt dữ liệu trung gian, đồng thời phân biệt các yêu cầu riêng của **batch, streaming và xử lý phân tán**: state có giới hạn, cửa sổ thời gian, backpressure, xử lý lỗi và kiểm chứng kết quả. Mục tiêu là giảm công việc không cần thiết **mà vẫn giữ đúng ngữ nghĩa của pipeline**.

## 1. Thế nào là dữ liệu trung gian và sao chép?

Giả sử pipeline đọc đơn hàng, loại bản ghi lỗi, chuyển sang giá trị tính tiền, join với danh mục sản phẩm và gom doanh thu theo vùng.

```mermaid
flowchart LR
    A[Đơn hàng đầu vào] --> B[Chuẩn hóa và lọc]
    B --> C[Join danh mục]
    C --> D[Gom nhóm và tổng hợp]
    D --> E[Kết quả]
```

Một phiên bản đơn giản có thể lưu toàn bộ kết quả sau **từng bước**:

```text
input List<Order>
  -> validOrders List<Order>
  -> normalizedOrders List<NormalizedOrder>
  -> joinedOrders List<JoinedOrder>
  -> grouped Map<Region, List<JoinedOrder>>
  -> summary List<RegionRevenue>
```

Nếu các collection này cùng còn được tham chiếu, bộ nhớ đỉnh có thể lớn hơn nhiều so với kích thước kết quả cuối. Nếu chúng lần lượt trở thành rác, bộ cấp phát và GC vẫn phải xử lý các object đã tạo.

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| **Một lượt duyệt (pass)** | Đọc qua các phần tử của một nguồn | `for` duyệt `List`, một terminal operation duyệt `Stream` |
| **Materialization** | Lưu nhiều phần tử trung gian thành cấu trúc trong bộ nhớ hoặc trên đĩa | `stream().filter(...).toList()` |
| **Cấp phát object tạm** | Tạo object trong lúc duyệt, có thể không cần lưu toàn bộ | `map(x -> new Row(...))` |
| **Sao chép shallow** | Tạo collection/mảng mới nhưng thường dùng lại các tham chiếu tới object cũ | `new ArrayList<>(orders)` |
| **Sao chép deep** | Tạo các object dữ liệu bên trong mới | Clone từng bản ghi sang object khác |
| **Serialization/deserialization** | Chuyển đổi biểu diễn dữ liệu giữa object và byte/string | JSON → object → JSON nhiều lần |
| **State bắt buộc** | Dữ liệu phải giữ để thực hiện đúng phép toán | Bảng hash cho join, map tổng hợp, cửa sổ streaming |

**Lưu ý về Stream API:** các thao tác trung gian như `filter`, `map`, `flatMap` thường **lazy**. Viết `orders.stream().filter(...).map(...)` không tự động tạo hai danh sách. Khi có terminal operation, các bước thông thường được thực thi theo pipeline trên từng phần tử. Danh sách dư thừa phát sinh khi dùng terminal operation như `toList()` hoặc `collect(...)` để dựng tập trung gian rồi mở stream mới.

Không phải mọi thao tác Stream đều chỉ dùng bộ nhớ hằng số. `sorted`, `distinct`, một số phép gom nhóm và thao tác cần theo dõi trạng thái có thể phải giữ dữ liệu. `map` có thể tạo object mới cho từng phần tử dù không tạo collection; JVM đôi khi loại bỏ được một số cấp phát, nhưng cần đo để biết thực tế.

## 2. Vì sao một bản sao nhỏ có thể trở thành vấn đề lớn?

Ta có thể ước lượng bộ nhớ đỉnh bằng công thức tư duy:

```text
memory_peak ≈
    dữ liệu đầu vào còn giữ
  + các collection trung gian còn sống
  + index/state của join và aggregate
  + bộ đệm đọc, ghi, truyền dữ liệu
  + object tạm, metadata và bộ nhớ JVM
```

Ví dụ, một mảng chứa một triệu tham chiếu dùng khoảng **4 MB** nếu mỗi tham chiếu chiếm 4 byte, hoặc khoảng **8 MB** nếu là 8 byte, chưa tính phần đầu mảng, dung lượng dự phòng và object mà chúng trỏ tới. Việc dựng nhiều `ArrayList` trung gian có thể tăng lượng tham chiếu cần giữ; việc dựng một triệu DTO mới sau `map` còn tăng chi phí object và GC. Kích thước thực phụ thuộc cách bố trí object, JVM và cấu hình nén tham chiếu.

Ngoài dung lượng, còn ba chi phí thường bị bỏ qua:

- **Băng thông bộ nhớ:** các lượt duyệt và bản sao mới phải đọc/ghi thêm cache line; CPU có thể phải chờ dữ liệu.
- **GC và độ trễ:** cấp phát object ngắn hạn thường rẻ trên JVM, nhưng với lưu lượng lớn vẫn có thể làm tăng tần suất thu gom và độ trễ đuôi.
- **Backpressure:** nếu mỗi stage giữ một queue hoặc list không giới hạn, stage sau chậm sẽ khiến dữ liệu chất đống, tăng latency và có thể gây `OutOfMemoryError`.

Tuy vậy, **ít cấp phát chưa chắc nhanh hơn**. Một vòng lặp thủ công khó tối ưu có thể chậm hơn Stream được JVM tối ưu; một bảng index có chủ đích lại giúp join từ bậc hai về gần tuyến tính. Quyết định cuối phải dựa trên số liệu đo với đầu vào thực tế.

## 3. Giảm các danh sách trung gian giữa filter, map và aggregate

### 3.1. Cách làm dễ đọc nhưng materialize nhiều lần

Ví dụ sau xử lý các đơn hàng hợp lệ, chuyển sang DTO chỉ gồm vùng và số tiền, sau đó tính tổng theo vùng.

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Order(String id, String region, long amountCents, boolean valid) {}
record RegionAmount(String region, long amountCents) {}

class MultipleLists {
    static Map<String, Long> revenueByRegion(List<Order> orders) {
        List<Order> valid = orders.stream()
                .filter(o -> o != null && o.valid()
                        && o.region() != null && o.amountCents() >= 0)
                .toList();

        List<RegionAmount> mapped = valid.stream()
                .map(o -> new RegionAmount(o.region(), o.amountCents()))
                .toList();

        return mapped.stream().collect(Collectors.groupingBy(
                RegionAmount::region,
                Collectors.summingLong(RegionAmount::amountCents)));
    }
}
```

Ở đây `valid` và `mapped` là hai collection được tạo thật; các `RegionAmount` mới cũng được cấp phát. Phương thức `Stream.toList()` trả về danh sách không thể sửa bằng các thao tác thay đổi cấu trúc. Nếu chỉ muốn tổng hợp, việc tạo cả hai danh sách không phục vụ đầu ra cuối cùng.

### 3.2. Gộp các thao tác trong một Stream

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

class FusedStream {
    static Map<String, Long> revenueByRegion(List<Order> orders) {
        return orders.stream()
                .filter(o -> o != null && o.valid()
                        && o.region() != null && o.amountCents() >= 0)
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.summingLong(Order::amountCents)));
    }
}
```

Luồng này không tạo `List<Order>` và `List<RegionAmount>` trung gian. Phép gom nhóm vẫn cần một `Map` để giữ tổng theo vùng; đó là **state cần thiết** cho bài toán.

Đường dữ liệu giờ được xử lý theo kiểu:

```text
Order -> predicate -> cập nhật accumulator theo region
Order -> predicate -> cập nhật accumulator theo region
...
Map<region, total>
```

Nếu có thêm phép chuẩn hóa khóa, có thể đưa phép đó vào classifier của `groupingBy` thay vì dựng DTO trung gian. Tuy nhiên, nên tách logic chuẩn hóa thành **hàm thuần** để dễ kiểm thử và tránh lặp phép tính ở nhiều vị trí.

### 3.3. Tích lũy trực tiếp trong một vòng lặp

Khi đo đạc cho thấy phép gom nhóm bằng Collector là điểm nóng hoặc cần kiểm soát rõ phép cộng, ta có thể dùng vòng lặp:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

class SinglePassAggregate {
    static Map<String, Long> revenueByRegion(List<Order> orders) {
        Map<String, Long> totals = new HashMap<>();

        for (Order order : orders) {
            if (order == null || !order.valid()
                    || order.region() == null || order.amountCents() < 0) {
                continue;
            }
            totals.merge(order.region(), order.amountCents(), Math::addExact);
        }
        return totals;
    }
}
```

Đây cũng là một lượt duyệt, chỉ giữ `Map` kết quả. `Math.addExact` ném `ArithmeticException` nếu tổng vượt giới hạn `long`; đó là thay đổi có chủ đích so với phép cộng `long` thông thường (vốn có thể overflow âm thầm). Nếu dữ liệu có thể vượt giới hạn, chọn kiểu hoặc chiến lược số học đáp ứng nghiệp vụ, chẳng hạn `BigDecimal` hay biểu diễn số nguyên lớn hơn.

Vòng lặp trên vẫn có chi phí boxing/unboxing vì `Map<String, Long>` dùng object `Long`. Nếu profiling cho thấy đây là vấn đề thực sự, mới cân nhắc một cấu trúc lưu giá trị nguyên thủy hoặc aggregator chuyên biệt. Không nên mặc định mọi `for` đều nhanh hơn `Stream`.

**Điều kiện so sánh đúng:** dữ liệu đầu vào phải giống nhau; việc lọc `null`, giá trị âm, key rỗng, xử lý overflow và thứ tự xuất kết quả phải thống nhất. `HashMap` không hứa hẹn thứ tự duyệt; nếu output yêu cầu thứ tự, cần sắp xếp ở ranh giới công bố hoặc dùng cấu trúc phù hợp.

## 4. Tránh chuyển đổi qua lại nhiều dạng dữ liệu

Một nguồn tốn tài nguyên phổ biến là chuỗi:

```text
CSV text -> Map<String, String> -> JSON string
         -> JSON object -> Domain DTO -> JSON string -> Database
```

Mỗi bước có thể tạo map, chuỗi, mảng byte hoặc object mới. Hãy thiết kế biểu diễn dữ liệu dựa trên nơi thực sự cần chuyển ranh giới:

1. **Parse một lần** từ nguồn sang cấu trúc phù hợp cho phép tính.
2. **Chuẩn hóa, lọc và tính toán** trên cấu trúc đó khi có thể.
3. **Serialize một lần** tại đích cần biểu diễn khác (file, HTTP, broker hoặc database).

Ví dụ, nếu cuối cùng cần tổng số tiền theo vùng, có thể parse từng dòng thành `region` và `amountCents` rồi cộng ngay vào map; không nhất thiết phải tạo một DTO đầy đủ chứa mọi trường của bản ghi.

Tuy nhiên, giữ một DTO có kiểu rõ ràng vẫn có thể tốt hơn khi dữ liệu phải qua nhiều phép biến đổi, kiểm tra schema hoặc tái sử dụng ở nhiều nơi. Giảm chuyển đổi có mục đích khác với né mọi abstraction. Ưu tiên khả năng kiểm tra tính đúng và đo phần chi phí thực.

### Tránh tạo chuỗi chỉ để ghi log

```java
// Tốn CPU và bộ nhớ dù mức DEBUG bị tắt:
logger.debug("processed=" + largeObject.toString());

// Logger có hỗ trợ tham số sẽ trì hoãn việc định dạng khi tắt DEBUG:
logger.debug("stage={}, processedCount={}", stage, count);
```

Ngay cả với log có tham số, tránh truyền object có `toString()` rất tốn kém hoặc chứa dữ liệu nhạy cảm. Đối với batch/streaming, ưu tiên ghi **số đếm theo stage hoặc cửa sổ** thay cho từng bản ghi; vừa giảm cấp phát, vừa tránh tăng độ trễ và lộ dữ liệu.

## 5. Phân biệt bản sao cần thiết và bản sao dư thừa

`new ArrayList<>(source)` thường tạo một list mới chứa các tham chiếu đến phần tử cũ (**shallow copy**). Nếu các phần tử có thể thay đổi, sửa trạng thái bên trong một object vẫn có thể được quan sát từ cả hai list. `List.copyOf(source)` cung cấp list không cho phép thay đổi cấu trúc và từ chối phần tử `null`, nhưng **không deep-copy từng object**; trong một số trường hợp nó có thể tái sử dụng cấu trúc bất biến sẵn có.

| Kỹ thuật | Lợi ích | Điều phải kiểm tra |
|---|---|---|
| Truyền `Collection` chỉ đọc giữa các stage đồng bộ | Tránh tạo list mới | Bên sở hữu có sửa collection trong thời gian dùng không? |
| Tái sử dụng DTO bất biến | Không cần sao chép để phòng mutation | Có tham chiếu nội bộ nào thực sự mutable không? |
| Dùng `List.subList(from, to)` làm view tạm | Tránh copy phần đoạn | View giữ liên hệ với list gốc, có thể giữ bộ nhớ gốc và bị ảnh hưởng bởi thay đổi cấu trúc |
| Dùng `ByteBuffer.slice()` cho đoạn byte | View lên dữ liệu nền, tránh copy trong bước cắt | Chung storage và có thể chung trạng thái dữ liệu; lifetime và mutation phải an toàn |
| Ghi/đọc theo lô | Giảm call và overhead protocol | Không tạo batch quá lớn, có cơ chế xả và retry |
| Sao chép có chủ đích ở ranh giới async | Bảo đảm ownership và dữ liệu nhất quán | Xác định trường nào cần snapshot, tránh copy cả object graph khi không cần |

**Không áp dụng “zero-copy” bằng mọi giá.** Nếu một worker gửi tham chiếu đến buffer cho thread khác, rồi ghi đè buffer ngay sau đó, downstream có thể đọc dữ liệu đã bị thay đổi. Bản sao hoặc cơ chế chuyển quyền sở hữu buffer là cần thiết. Với `subList`, giữ một view rất nhỏ trong thời gian dài đôi khi làm cả list gốc không được giải phóng; một bản sao nhỏ khi đó lại giảm bộ nhớ đỉnh.

Trong Java, API tạo view lên mảng/buffer có thể tránh copy ở cấp chương trình, nhưng không mặc nhiên bảo đảm **zero-copy ở cấp kernel, mạng hoặc storage**. Hãy mô tả ranh giới cụ thể, tránh coi mọi phép truyền dữ liệu là không sao chép.

## 6. Join: giảm bản sao nhưng vẫn giữ index cần thiết

Một phép join giữa `orders` và `products` thường được viết bằng hai vòng lặp lồng nhau:

```java
for (Order order : orders) {
    for (Product product : products) {
        if (product.id().equals(order.productId())) {
            // xử lý cặp khớp
        }
    }
}
```

Với `N` đơn hàng và `M` sản phẩm, cách này có thể cần tới `O(N × M)` phép so sánh. Dựng **một bảng index** `Map<productId, Product>` tốn thêm bộ nhớ `O(M)` nhưng giúp việc tìm kiếm trung bình gần `O(1)` trên mỗi đơn hàng, giảm tổng thời gian xuống gần `O(N + M)` (giả định hashing thông thường, khóa phù hợp).

Ví dụ tự chứa:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.BiConsumer;

record Product(String id, String category) {}
record OrderLine(String productId, long amountCents) {}

class IndexedJoin {
    static void joinAndConsume(
            List<OrderLine> orders,
            List<Product> products,
            BiConsumer<OrderLine, Product> receiver) {

        Objects.requireNonNull(receiver);
        Map<String, Product> byId = new HashMap<>();
        for (Product product : products) {
            if (product == null || product.id() == null) continue;
            Product previous = byId.putIfAbsent(product.id(), product);
            if (previous != null) {
                throw new IllegalArgumentException(
                        "Duplicate product ID in dimension data");
            }
        }

        for (OrderLine order : orders) {
            if (order == null || order.productId() == null) continue;
            Product match = byId.get(order.productId());
            if (match != null) receiver.accept(order, match);
        }
    }
}
```

Phương thức này không tạo `List<JoinedRow>` trung gian; cặp khớp được chuyển trực tiếp tới `receiver` (ví dụ accumulator tổng hợp). Bảng `byId` là **bộ nhớ có chủ đích** để đổi lấy tốc độ. Nếu receiver cần giữ cặp để xử lý bất đồng bộ, nó phải bảo đảm vòng đời dữ liệu và backpressure, có thể cần sao chép hoặc hàng đợi hữu hạn.

Ví dụ trên giả định **một sản phẩm duy nhất theo ID**. Nếu nhiều dòng dimension cùng một key là hợp lệ, cần `Map<String, List<Product>>` hoặc chiến lược join khác; không được tùy tiện lấy dòng đầu tiên vì sẽ thay đổi kết quả. Khi bảng dimension quá lớn để giữ trong RAM, cân nhắc sort-merge join, partition join hoặc dữ liệu lưu trên đĩa/phân tán; giảm materialization không có nghĩa ép toàn bộ dữ liệu vào một hash map trong bộ nhớ.

## 7. Batch: xử lý theo luồng và theo lô có giới hạn

Một batch lớn thường không cần giữ toàn bộ file trong RAM. Cách đọc sau tạo danh sách toàn bộ dòng:

```java
List<String> allLines = Files.readAllLines(path);
for (String line : allLines) {
    process(line);
}
```

Thay vào đó, có thể dùng `BufferedReader` và xử lý từng dòng:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Consumer;

class StreamingFileReader {
    static void processLines(Path path, Consumer<String> consumer)
            throws IOException {
        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                consumer.accept(line);
            }
        }
    }
}
```

Một cách khác là `try (Stream<String> lines = Files.lines(path, UTF_8))`; nhớ **đóng stream** vì nó sở hữu tài nguyên I/O. Đọc từng dòng không tự bảo đảm bộ nhớ hằng số nếu `process()` vẫn thêm mọi bản ghi vào một `List` hoặc tạo map có số khóa tăng vô hạn.

Khi ghi xuống database hoặc broker, việc ghi riêng từng dòng có thể làm tăng round-trip. Giải pháp thường là **micro-batch có giới hạn**, ví dụ tối đa 500–2.000 dòng mỗi lần tùy phép đo và giới hạn của sink:

```text
Đọc một phần tử
  -> validate + transform
  -> thêm vào buffer có dung lượng tối đa B
  -> đủ B phần tử: flush tới sink, xác nhận theo hợp đồng
  -> xả buffer và tiếp tục
Kết thúc nguồn: flush phần còn lại
```

Buffer giúp giảm số lời gọi I/O nhưng vẫn có giới hạn bộ nhớ `O(B)` cho phần chờ ghi. Cần xử lý riêng tình huống flush thất bại, một phần batch đã commit và retry dẫn đến ghi trùng. Không được xóa buffer hoặc xác nhận tiến độ trước khi các bản ghi bắt buộc đã bền vững theo hợp đồng.

## 8. Streaming và xử lý phân tán: quản lý state, cửa sổ, backpressure

Trong streaming, số sự kiện có thể không có điểm kết thúc. Cách viết `events.collect(toList())` hoặc gom mọi bản ghi trong một cửa sổ không giới hạn sẽ làm state tăng theo thời gian.

### 8.1. Tổng hợp tăng dần theo key

Thay vì giữ mọi giao dịch của một cửa sổ rồi mới tính tổng, duy trì accumulator theo `(windowId, key)`:

```text
state[(window=10:00-10:05, region=HN)] = {count=127, sum=...}
state[(window=10:00-10:05, region=HCM)] = {count=85, sum=...}
```

Khi cửa sổ được phép hoàn tất theo **watermark** và chính sách late events, ghi kết quả rồi loại bỏ hoặc chuyển trạng thái đã hoàn tất. Cần quy định cách xử lý sự kiện đến muộn: bỏ có báo cáo, cập nhật kết quả đã phát hay giữ thêm thời gian. Nếu late events làm sửa kết quả, sink phải hỗ trợ upsert/version hoặc cơ chế tránh cộng trùng.

Không phải phép tổng hợp nào cũng cộng dồn được với bộ nhớ nhỏ. Ví dụ:

- `count`, `sum`, `min`, `max` thường có thể cập nhật tăng dần.
- `average` có thể lưu `sum` và `count` rồi tính ở cuối.
- `median` chính xác thường cần nhiều thông tin hơn; thuật toán xấp xỉ có thể giảm state nhưng làm đổi độ chính xác.
- `distinct` chính xác cần tập khóa đã gặp trong phạm vi xác định; cấu trúc xấp xỉ như HyperLogLog giảm bộ nhớ nhưng đổi lại sai số ước lượng.

### 8.2. Bounded queues và backpressure

Giữa reader, processor và writer bất đồng bộ, dùng queue **hữu hạn** và chính sách chờ/điều tiết tải. Queue vô hạn trông có vẻ giúp các stage độc lập, nhưng khi sink chậm, nó trở thành bộ nhớ trung gian tăng không kiểm soát.

Một cấu hình cần cân nhắc:

| Tham số | Tác dụng | Rủi ro nếu đặt quá lớn |
|---|---|---|
| Số phần tử mỗi micro-batch | Giảm overhead gửi/ghi | Tăng thời gian chờ, dung lượng bộ đệm, phạm vi retry |
| Sức chứa queue giữa stage | Hấp thụ chênh lệch tốc độ ngắn hạn | Tăng memory, làm lỗi chậm biểu lộ |
| Số cửa sổ mở đồng thời | Cho phép xử lý event đến trễ | State tăng theo key và cửa sổ |
| Độ dài TTL state | Giới hạn dữ liệu quá cũ | TTL ngắn có thể loại bỏ late events hợp lệ |
| Kích thước checkpoint | Quyết định chi phí lưu/phục hồi state | Snapshot quá lớn làm tăng I/O và thời gian phục hồi |

Backpressure không được biến thành “drop” âm thầm khi hệ thống yêu cầu không mất dữ liệu. Khi queue đầy, cần chờ, giảm tốc nguồn, lưu bền vững hoặc xử lý lỗi theo chính sách của pipeline.

### 8.3. Khi xử lý phân tán

Mỗi bước `shuffle` hoặc chuyển partition có thể kéo theo serialization, truyền mạng, buffer và bản sao dữ liệu. Vì vậy:

- Đẩy lọc và chọn cột cần thiết xuống sớm, **nếu bảo toàn semantics** của join và phép tổng hợp.
- Thực hiện **partial aggregation** ở nơi dữ liệu đang nằm rồi truyền kết quả gọn hơn khi phép toán cho phép kết hợp (associative) và cách xử lý thứ tự/số học được xác định.
- Partition theo khóa có chủ đích để giảm shuffle thừa; tránh gom mọi dữ liệu về một worker gây nghẽn.
- Với dimension nhỏ và được chia sẻ nhiều lần, broadcast/index một bản phù hợp có thể rẻ hơn join phải truyền cả hai phía; hãy tính tổng bộ nhớ khi nhân bản cho mỗi worker.

Trong phân tán, một phần dữ liệu được sao chép để **chịu lỗi, checkpoint, replay hoặc bảo đảm nhất quán** là cần thiết. Không được loại bỏ chúng chỉ vì mục tiêu giảm bytes; phải phân biệt bản sao vận hành có giá trị với bản sao thừa trong logic biến đổi.

## 9. Chọn phương án tối ưu theo bài toán

| Hiện tượng quan sát | Hướng xử lý | Khi nào không nên áp dụng máy móc |
|---|---|---|
| Nhiều `toList()` nối tiếp giữa `filter/map` | Ghép thành một Stream đến terminal operation | Cần giữ snapshot trung gian để tái sử dụng hoặc debug có kiểm soát |
| `List<DTO>` được tạo chỉ để `groupingBy` | Gom trực tiếp trên dữ liệu hiện có | DTO còn phục vụ kiểm tra/định dạng ở nhiều đầu ra |
| Join lồng nhau quét lại dimension | Dựng index theo key một lần | Dimension không vừa RAM hoặc cần join nhiều-một |
| Đọc cả file vào list | Đọc tăng dần và batch có giới hạn | Cần truy cập ngẫu nhiên nhiều lần và file đủ nhỏ |
| Copy object qua từng stage | Truyền tham chiếu bất biến hoặc view an toàn | Stage khác thread/process có thể sửa hoặc giữ dữ liệu lâu |
| Queue và window state tăng dần | Giới hạn queue, TTL/window, partial aggregation | Bỏ dữ liệu sẽ làm vi phạm correctness hoặc SLA |
| Gửi rất nhiều bản ghi qua mạng | Chọn cột cần thiết, partial aggregation, batch hợp lý | Gộp sai thứ tự hoặc làm đổi phép toán không associative |
| Chạy `parallelStream()` để “giảm thời gian” | Đo workload, contention và overhead; thử nghiệm có kiểm soát | Nguồn nhỏ, phép toán nhẹ, side effect hoặc shared mutable state |

Một số phép toán **buộc phải materialize**: sắp xếp toàn bộ dữ liệu, top-k không có cấu trúc tối ưu phù hợp, full outer join, kiểm tra toàn bộ tập hoặc định dạng cuối cần truy cập ngẫu nhiên. Ở đó, nên chọn cấu trúc dữ liệu thích hợp, giới hạn phạm vi, spill sang đĩa hoặc thay thuật toán; việc chỉ thay `Stream` bằng vòng lặp không giải quyết gốc rễ.

## 10. Đo lường để xác nhận cải thiện

Đề xuất thí nghiệm với cùng một nguồn dữ liệu gồm 10 nghìn, 100 nghìn và 1 triệu bản ghi; thay đổi tỉ lệ bản ghi bị lọc, số key phân nhóm, tỉ lệ match khi join và kích thước dimension. Những biến này có thể làm thay đổi kết luận tối ưu.

### Các chỉ số cần theo dõi

| Chỉ số | Ý nghĩa | Cách đọc kết quả |
|---|---|---|
| Throughput (bản ghi/giây) | Năng lực xử lý | Cao hơn với cùng đầu vào và kết quả đúng thường là cải thiện |
| Thời gian xử lý và p95/p99 latency | Trải nghiệm với batch/streaming | Tối ưu throughput có thể làm latency tệ hơn |
| Allocation rate (byte/bản ghi) | Mức tạo object | Giảm allocation thường giảm áp lực GC nhưng chưa chắc giảm CPU |
| Số lần và thời lượng GC | Chi phí thu gom | Cần đối chiếu cùng cấu hình heap/JVM |
| Peak heap / RSS | Bộ nhớ đỉnh | Đánh giá nguy cơ vượt giới hạn container |
| CPU usage và CPU time | Chi phí tính toán | Kiểm tra mục tiêu CPU-bound hoặc memory-bound |
| Bytes truyền mạng / ghi storage | Chi phí phân tán và I/O | Giảm chuyển đổi/shuffle có thể cải thiện nhiều hơn tối ưu vòng lặp |
| Sai lệch đối soát kết quả | Tính đúng sau tối ưu | Phải bằng 0 theo hợp đồng và quy tắc số học đã chọn |

Với microbenchmark Java, dùng **JMH** thay vì tự đo một vòng ngắn bằng `System.nanoTime()`. Cần warm-up, nhiều lần đo/fork, tránh dead-code elimination bằng consumer của benchmark và kiểm tra allocation. Với ứng dụng thực, kết hợp Java Flight Recorder (JFR), công cụ phân tích GC và đo end-to-end trên dữ liệu đại diện.

Các phép đo nên thực hiện trong điều kiện tương đương: phiên bản JVM, heap, GC, phần cứng, tải nền, kích thước input và khả năng cache. Nếu thay thuật toán, đo cả chi phí khởi tạo index, serialize, checkpoint và flush; không chỉ đo phần `map` hoặc `filter` tách rời.

### Ví dụ kết quả giả định để diễn giải

| Phiên bản | Throughput | Allocation/bản ghi | Peak heap | Ghi chú |
|---|---:|---:|---:|---|
 Ba pipeline và hai list trung gian | 180.000 dòng/s | 160 B | 620 MB | Baseline giả định |
 Một Stream `filter → groupingBy` | 260.000 dòng/s | 96 B | 430 MB | Giảm materialization |
 Vòng lặp với accumulator | 275.000 dòng/s | 88 B | 400 MB | Cải thiện nhỏ so với Stream |

**Đây là số minh họa, không phải benchmark đã chạy hay kết quả mặc định của Java.** Nếu dữ liệu thật nhỏ, số key ít hoặc JVM tối ưu khác, kết quả có thể đảo chiều. Mục tiêu là đặt giả thuyết, đo, đối soát và chọn triển khai cân bằng hiệu năng với độ rõ ràng.

## 11. Kiểm thử để tránh tối ưu làm sai kết quả

Sau khi giảm dữ liệu trung gian, một bước lọc, chuyển đổi hoặc sao chép trước đây có thể đã vô tình đóng vai trò bảo vệ dữ liệu đầu vào. Bộ kiểm thử cần xác nhận:

1. **Giữ semantics:** kiểm tra null, dòng lỗi, duplicate key, số âm, zero, overflow và dữ liệu đầu vào rỗng.
2. **Giữ phép join:** đối chiếu số lượng bản ghi match/unmatch, quy tắc duplicate key và các trường hợp one-to-many.
3. **Giữ ordering khi bắt buộc:** list kết quả có thứ tự hay chỉ là tập/map? Không so sánh `HashMap` bằng thứ tự duyệt không được bảo đảm.
4. **Không xuất hiện mutation ngoài ý muốn:** thay copy bằng view/tham chiếu phải có contract ownership và immutability rõ.
5. **Đúng trên restart/retry:** với streaming hoặc batch có checkpoint, flush thất bại không mất dữ liệu hoặc nhân đôi tác động nghiệp vụ.
6. **Đúng với event-time:** window, watermark, sự kiện đến muộn và TTL state không bị thay đổi do tối ưu.
7. **Hiệu năng trên tải lớn:** không tăng không giới hạn các buffer, map theo key hoặc list chưa giải phóng.

Một dạng kiểm thử đối chiếu hữu ích là chạy **bản rõ ràng ban đầu** và **bản đã tối ưu** trên cùng các bộ dữ liệu, so sánh toàn bộ kết quả theo hợp đồng. Nếu dùng số thực hoặc phép tổng hợp phân tán, cần quy định sai số chấp nhận được và thứ tự kết hợp phép tính vì đổi thứ tự cộng số thực có thể thay đổi bit kết quả.

## 12. Bài tập thực hành

Bạn nhận 1 triệu bản ghi giao dịch với các trường `orderId`, `productId`, `region`, `amountCents`, `valid`. Bảng sản phẩm có 30 nghìn dòng. Pipeline hiện chạy theo thứ tự:

```text
loadAll
  -> filter(...).toList()
  -> map(toNewDTO).toList()
  -> joinWithProductsByNestedLoop().toList()
  -> groupByRegionAndCategory()
  -> saveResults()
```

Hãy triển khai lại theo hướng:

1. Đọc theo lô hữu hạn hoặc xử lý dữ liệu tăng dần; áp dụng validate/filter trước những phép biến đổi tốn kém.
2. Dựng index `productId → Product` cho bảng dimension nếu phù hợp bộ nhớ và quan hệ khóa.
3. Join từng đơn hàng rồi **cộng trực tiếp** vào accumulator theo `(region, category)` mà không tạo list các dòng đã join.
4. Chọn một ranh giới ghi batch có giới hạn và mô tả cách retry/đối soát để không mất hoặc cộng trùng kết quả.
5. Đo peak heap, allocation, throughput, p95 latency và so sánh kết quả nghiệp vụ với triển khai ban đầu trên các bộ dữ liệu khác kích thước.

**Câu hỏi mở rộng:** nếu số `(region, category)` tăng đến hàng chục triệu khóa, có nên tiếp tục giữ toàn bộ map trong RAM? Hãy cân nhắc partition, spill-to-disk, database aggregation hoặc hệ thống xử lý phân tán, và giải thích đánh đổi giữa lượng state, I/O, latency và khả năng replay.

**Tiêu chí hoàn thành:** chỉ loại bỏ các bước materialize/copy không cần thiết; không làm thay đổi quy tắc lọc, join, tổng hợp hoặc checkpoint; có kết quả đo và đối soát để chứng minh cải thiện trên workload mục tiêu.
