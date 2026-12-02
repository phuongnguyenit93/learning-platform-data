# Ánh xạ một bản ghi thành một bản ghi

Trong một pipeline dữ liệu, nhiều thay đổi được thực hiện **riêng trên từng bản ghi**: đổi tên trường, chuyển kiểu, chuẩn hóa đơn vị, suy ra trường mới hoặc chuyển một DTO nguồn sang mô hình dữ liệu chuẩn. Khi một bản ghi đầu vào hợp lệ tạo ra **đúng một bản ghi đầu ra**, phép biến đổi đó gọi là **ánh xạ một-một** (*one-to-one record mapping*). Trong Java, thao tác điển hình là `Stream.map(...)`.

Ở chương **Biến đổi dữ liệu** của module **DATA_PROCESSING**, học viên cần phân biệt ánh xạ một-một với lọc, mở rộng, gom nhóm và tổng hợp; thiết kế hợp đồng đầu vào/đầu ra rõ ràng; sử dụng Java Collections và Stream API để triển khai có thể kiểm chứng. Dù dữ liệu đến theo batch, stream liên tục hay các phân vùng xử lý phân tán, ý nghĩa của mỗi phép ánh xạ phải nhất quán để tránh sai số và mất dấu vết dữ liệu.

## 1. Định nghĩa và phạm vi

Về mặt khái niệm, ánh xạ một-một là hàm:

\[
f: A \rightarrow B,\qquad \forall x \in A_{\mathrm{hợp\ lệ}},\ f(x)\in B
\]

Mỗi đầu vào hợp lệ tạo **một** đầu ra theo hợp đồng. Hai đầu vào khác nhau có thể cho các giá trị đầu ra bằng nhau; “một-một” ở đây mô tả **số bản ghi trên mỗi lần gọi**, không khẳng định hàm là đơn ánh theo nghĩa toán học.

```text
Raw A ------> map --------> Canonical A
Raw B ------> map --------> Canonical B
Raw C ------> map --------> Canonical C

N bản ghi hợp lệ       --> N bản ghi kết quả
```

Các phép biến đổi thường là:

| Loại ánh xạ | Đầu vào | Đầu ra | Điều cần xác định |
|---|---|---|---|
| Đổi tên/chiếu trường | `full_name`, `user_id` | `displayName`, `userId` | Trường nào bị bỏ, trường nào phải giữ để truy vết |
| Chuyển kiểu | `"1250"` (chuỗi) | `1250L` | Định dạng số và miền giá trị |
| Đổi đơn vị | `1.5 km` | `1500 m` | Hệ số, đơn vị, độ chính xác |
| Chuẩn hóa văn bản | `"  KH001  "` | `"KH001"` | Khoảng trắng có phải là phần của ID không |
| Chuẩn hóa thời gian | `"2026-11-29T09:00:00+07:00"` | `Instant` tương ứng 02:00 UTC | Offset/múi giờ và ý nghĩa thời điểm |
| Tạo trường dẫn xuất | `unitPrice`, `quantity` | `lineTotal` | Số học chính xác, tràn số và quy tắc làm tròn |
| Chuyển cấu trúc | `RawOrder` | `CanonicalOrder` | Schema đích, kiểu, trường bắt buộc |

**Không phải ánh xạ một-một:** `filter` có thể phát **0 hoặc 1** bản ghi; `flatMap` có thể phát **0 đến nhiều**; `groupingBy` hoặc phép tổng hợp thường kết hợp **nhiều đầu vào thành một kết quả**; join có thể làm nở số dòng. Một hàm `map` bên trong vẫn có thể kiểm tra và từ chối bản ghi sai, nhưng lúc ấy cần công bố rõ hành vi lỗi thay vì giả định mọi lần gọi đều trả đầu ra thành công.

## 2. Viết hợp đồng ánh xạ trước khi viết code

Để hai công đoạn phối hợp mà không suy đoán ý nghĩa dữ liệu, hãy mô tả:

1. **Kiểu đầu vào:** tên trường, kiểu, trường bắt buộc, trường có thể thiếu hoặc `null`, phiên bản schema và cách giải mã.
2. **Kiểu đầu ra:** tên trường chuẩn, đơn vị, độ chính xác, miền hợp lệ, phiên bản schema, trường dùng để đối soát.
3. **Quy tắc chuyển đổi:** phép tính cụ thể, cách xử lý khoảng trắng, chữ hoa/thường, ngày giờ và quy ước làm tròn.
4. **Định danh và thứ tự:** ID có giữ nguyên không, có thêm khóa nguồn hay không, thứ tự đầu ra có phụ thuộc thứ tự đầu vào không.
5. **Cardinality:** một bản ghi hợp lệ tạo đúng một kết quả; một bản ghi sai được báo lỗi hay được gói vào kết quả phân loại.
6. **Tính xác định:** cùng dữ liệu và cùng phiên bản cấu hình/bảng tham chiếu phải cho cùng kết quả.
7. **Chính sách lỗi:** từ chối trường sai, báo nguyên nhân, retry lỗi tạm thời, xử lý bản ghi thiếu trường; không âm thầm thay bằng giá trị mặc định.
8. **Khả năng tiến hóa:** consumer có chịu được schema mới không, có thể chạy lại dữ liệu cũ bằng cùng quy tắc không.

Ví dụ hợp đồng ngắn cho thanh toán:

| Thuộc tính | Quy tắc minh họa |
|---|---|
| Nguồn | `RawOrder(sourceId, orderId, customerId, amountUsd, currency, status, occurredAt)` |
| Đích | `CanonicalOrder` với `amountCents: long`, `eventTime: Instant` và trạng thái enum |
| Đồng tiền | Ví dụ này **chỉ nhận USD** và diễn giải `amountUsd` theo đơn vị USD |
| Grammar số | Dấu chấm thập phân, tối đa hai chữ số sau dấu chấm, không có dấu nhóm nghìn |
| Thời gian | `occurredAt` là thời điểm UTC ISO-8601 có ký hiệu `Z` |
| Định danh | Giữ cặp `(sourceId, orderId)`; chỉ bỏ khoảng trắng bao ngoài vì hợp đồng cho phép |
| Trạng thái | Chỉ nhận `PAID` hoặc `FAILED`; không suy đoán giá trị lạ |
| Bản ghi hợp lệ | Một `RawOrder` tạo đúng một `CanonicalOrder` |
| Bản ghi sai | Báo lỗi có mã; không phát `CanonicalOrder` không đáng tin |

Các lựa chọn “USD”, hai chữ số thập phân và việc xóa khoảng trắng bao ngoài là **quy ước riêng của ví dụ**, không phải giá trị mặc định áp dụng cho mọi đồng tiền hoặc hệ thống định danh. Nếu nguồn dùng EUR, VND, một thang đo khác hoặc định dạng phụ thuộc locale, phải có hợp đồng tương ứng trước khi đổi kiểu.

## 3. Tại sao tách mô hình nguồn và mô hình chuẩn?

Một cách viết dễ gặp là truyền nguyên `Map<String, Object>` qua mọi công đoạn rồi mỗi bước tự ép kiểu. Hệ quả là cùng trường `amount` có thể được bước A hiểu bằng USD, bước B hiểu bằng cent, bước C nhận thành `double`. Kiểu Java không còn giúp phát hiện sai phạm.

Tách kiểu nguồn và kiểu chuẩn mang lại những ranh giới cụ thể:

```text
CSV / JSON / DB row
      |
      v
RawOrder              (chuỗi từ nguồn, schema nguồn)
      |
      v
Validate + map        (hợp đồng chuyển đổi)
      |
      v
CanonicalOrder        (kiểu và ngữ nghĩa nội bộ đã chuẩn hóa)
      |
      +--> filter     (trạng thái nghiệp vụ)
      +--> group      (khách hàng, ngày)
      +--> join       (khóa và dữ liệu tham chiếu)
      +--> aggregate  (tổng tiền với cùng currency)
```

Nếu một bước downstream nhận `CanonicalOrder`, nó được phép dựa vào bất biến đã công bố (ví dụ `amountCents > 0`, thời gian là `Instant`), nhưng vẫn phải biết các bất biến đó **được kiểm ở đâu**. Đổi kiểu không tự bảo đảm dữ liệu đúng; `long` vẫn có thể âm, `String` vẫn có thể rỗng.

**Quy tắc thiết kế:** chuẩn hóa ở ranh giới đọc, đưa dữ liệu lỗi vào luồng xử lý riêng, truyền mô hình nội bộ có ngữ nghĩa ổn định cho các phép biến đổi tiếp theo.

## 4. Java 17: ánh xạ bằng hàm thuần và `Stream.map`

Ví dụ sau biểu diễn một ánh xạ có hợp đồng rõ ràng. `RawOrder` giữ dạng chuỗi của nguồn; `CanonicalOrder` biểu diễn tiền bằng cent nguyên và thời gian bằng `Instant`. Hàm `mapOne` không thực hiện I/O, không đọc đồng hồ, không sử dụng trạng thái chia sẻ và không sửa đầu vào.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

enum OrderStatus { PAID, FAILED }

record RawOrder(
    String sourceId,
    String orderId,
    String customerId,
    String amountUsd,
    String currency,
    String status,
    String occurredAt
) {}

record CanonicalOrder(
    String sourceId,
    String orderId,
    String customerId,
    long amountCents,
    String currency,
    OrderStatus status,
    Instant eventTime
) {}

class OrderMapper {
    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing field: " + field);
        }
        return value.strip();
    }

    static CanonicalOrder mapOne(RawOrder raw) {
        if (raw == null) {
            throw new IllegalArgumentException("RawOrder is null");
        }

        String source = required(raw.sourceId(), "sourceId");
        String orderId = required(raw.orderId(), "orderId");
        String customerId = required(raw.customerId(), "customerId");
        String currency = required(raw.currency(), "currency");
        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        // Chỉ nhận số không âm với tối đa hai chữ số thập phân.
        String amountText = required(raw.amountUsd(), "amountUsd");
        if (!amountText.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException("Invalid amount format");
        }
        long cents = new BigDecimal(amountText)
            .movePointRight(2)
            .longValueExact();
        if (cents <= 0) {
            throw new IllegalArgumentException("Non-positive amount");
        }

        // valueOf chỉ nhận đúng PAID hoặc FAILED theo hợp đồng.
        OrderStatus status = OrderStatus.valueOf(
            required(raw.status(), "status")
        );

        String timeText = required(raw.occurredAt(), "occurredAt");
        if (!timeText.endsWith("Z")) {
            throw new IllegalArgumentException("UTC timestamp required");
        }
        Instant eventTime = Instant.parse(timeText);

        return new CanonicalOrder(
            source, orderId, customerId, cents,
            "USD", status, eventTime
        );
    }

    static List<CanonicalOrder> mapAll(List<RawOrder> input) {
        return input.stream()
            .map(OrderMapper::mapOne)
            .toList();
    }
}
```

Ví dụ:

```java
List<RawOrder> input = List.of(
    new RawOrder(
        "gateway-A", "ORD-001", " KH01 ",
        "12.50", "USD", "PAID",
        "2026-11-29T02:03:15Z"),
    new RawOrder(
        "gateway-A", "ORD-002", "KH02",
        "8", "USD", "FAILED",
        "2026-11-29T02:04:00Z")
);

List<CanonicalOrder> output = OrderMapper.mapAll(input);
// output.size() == 2
// output.get(0).amountCents() == 1250
// output.get(0).customerId().equals("KH01")
// output.get(0).eventTime()
//   .equals(Instant.parse("2026-11-29T02:03:15Z"))
// output.get(1).amountCents() == 800
```

### Những điểm quan trọng trong ví dụ

- **`map` giữ số lượng:** với hai đầu vào hợp lệ, `mapAll` tạo hai `CanonicalOrder`. Trạng thái `FAILED` vẫn được ánh xạ, vì việc chỉ lấy thanh toán thành công thuộc trách nhiệm của `filter` sau đó.
- **Tránh số thực nhị phân cho tiền:** `BigDecimal` tạo từ chuỗi và `longValueExact()` kiểm tra có thể đổi chính xác sang `long`. Nếu tràn miền `long`, phép ánh xạ thất bại có tín hiệu rõ.
- **Không bỏ dấu phân cách theo cảm tính:** `"12,50"` bị từ chối vì hợp đồng chỉ nhận dấu chấm. Nguồn dùng locale khác cần một lớp parse với locale đã được khai báo.
- **Không đổi thời điểm thành ngày địa phương:** `Instant.parse` giữ thời điểm tuyệt đối. Chuyển sang `LocalDate` theo timezone nghiệp vụ là một phép biến đổi có hợp đồng riêng.
- **Định danh:** `sourceId` và `orderId` được giữ; không sinh ID ngẫu nhiên. `strip()` trên ID được phép **chỉ vì ví dụ đã định nghĩa quy tắc đó**.
- **Một-một không có nghĩa luôn thành công:** nếu một dòng sai, terminal operation sẽ ném ngoại lệ và không tạo danh sách kết quả hoàn chỉnh. Phần sau mô tả cách phân loại lỗi trong pipeline thực tế.

`record` trong Java giúp biểu diễn dữ liệu có cấu trúc với trường `final` và accessor rõ ràng. Tuy nhiên `record` chỉ bất biến **nông**: nếu chứa `List` hoặc đối tượng mutable, cần phòng thủ bằng bản sao/kiểu bất biến. Ở ví dụ này, thành phần đầu ra đều dùng kiểu bất biến hoặc giá trị nguyên thủy.

## 5. Hợp đồng lỗi: từ “mỗi bản ghi một đầu ra” đến “mỗi bản ghi một kết quả phân loại”

Một stream `map(OrderMapper::mapOne)` gặp bản ghi sai sẽ ném lỗi, khiến việc tính danh sách dừng và caller phải quyết định rollback/retry. Cách này phù hợp khi toàn bộ batch phải nguyên tử hoặc dữ liệu sai là lỗi không thể chấp nhận. Nếu yêu cầu **xử lý tiếp các bản ghi còn lại**, có thể ánh xạ mỗi đầu vào thành **một đối tượng kết quả phân loại**:

```text
RawOrder A --> mapWithResult --> Mapped(CanonicalOrder A)
RawOrder B --> mapWithResult --> Invalid("INVALID_AMOUNT_FORMAT")
RawOrder C --> mapWithResult --> Mapped(CanonicalOrder C)

3 đầu vào --> 3 MappingResult
             -> 2 bản ghi chuẩn + 1 bản ghi lỗi
```

Mô hình Java 17 tiếp nối các kiểu ở mục trước:

```java
import java.time.format.DateTimeParseException;
import java.util.List;

sealed interface MappingResult permits Mapped, Invalid {}

record Mapped(CanonicalOrder value) implements MappingResult {}
record Invalid(String sourceId, String orderId, String reason)
    implements MappingResult {}

class OrderMappingResults {
    static MappingResult mapWithResult(RawOrder raw) {
        try {
            return new Mapped(OrderMapper.mapOne(raw));
        } catch (IllegalArgumentException
                 | ArithmeticException
                 | DateTimeParseException ex) {
            String source = raw == null ? null : raw.sourceId();
            String id = raw == null ? null : raw.orderId();
            return new Invalid(source, id, ex.getClass().getSimpleName());
        }
    }

    static List<MappingResult> classifyAll(List<RawOrder> input) {
        return input.stream()
            .map(OrderMappingResults::mapWithResult)
            .toList();
    }
}
```

Hàm trên giữ cardinality `1 RawOrder -> 1 MappingResult` với các lỗi dự kiến đã bắt. **Cardinality của kênh thành công** sẽ nhỏ hơn hoặc bằng số đầu vào, vì phần còn lại được tách sang kênh lỗi. Khi tách nhánh:

```java
List<MappingResult> results =
    OrderMappingResults.classifyAll(input);

List<CanonicalOrder> accepted = results.stream()
    .filter(Mapped.class::isInstance)
    .map(Mapped.class::cast)
    .map(Mapped::value)
    .toList();

List<Invalid> rejected = results.stream()
    .filter(Invalid.class::isInstance)
    .map(Invalid.class::cast)
    .toList();
```

Trong một lượt xử lý hữu hạn **không phát lại và không tự nhân bản**, bất biến phân loại là:

\[
\operatorname{count}(\text{input}) =
\operatorname{count}(\text{accepted}) +
\operatorname{count}(\text{rejected})
\]

Khi triển khai thực tế, `reason` nên là mã lỗi ổn định (ví dụ `INVALID_AMOUNT_FORMAT`, `INVALID_TIMESTAMP`, `UNSUPPORTED_CURRENCY`) thay vì chỉ dựa vào tên lớp exception. Có thể gắn cả tên trường, giá trị gốc đã được bảo vệ, `sourceId`, `orderId`, schema version và trace ID để điều tra. Ví dụ trên chọn mã tạm bằng tên exception cho gọn, nên **chưa** phải một hợp đồng lỗi hoàn chỉnh. Lỗi hạ tầng hay bug lập trình bất ngờ cần làm thất bại công đoạn hoặc retry phù hợp; không nên bắt mọi `Exception` rồi coi tất cả là dữ liệu sai.

Nếu một nhánh lỗi ghi thất bại nhưng upstream đã xác nhận tiến độ, có thể mất dấu vết của bản ghi. Vì vậy trong streaming, cam kết “mỗi bản ghi được phân loại” còn đòi hỏi cơ chế ghi hai nhánh, checkpoint/acknowledgment và khả năng replay phù hợp.

## 6. Phân biệt `map` với các phép biến đổi lân cận

| Phép trong Stream API | Số đầu ra đối với một đầu vào | Ví dụ | Khi nào nên dùng |
|---|---|---|---|
| `map` | Một, nếu hàm chạy thành công | `RawOrder -> CanonicalOrder` | Đổi mô hình, kiểu, đơn vị trên từng bản ghi |
| `filter` | Không hoặc một | Chỉ giữ `status == PAID` | Loại theo điều kiện không cần tạo bản ghi mới |
| `flatMap` | Không đến nhiều | Một đơn thành nhiều dòng hàng | Tách bản ghi, tạo phần tử con |
| `mapMulti` | Không đến nhiều | Phát nhiều phần tử qua consumer | Ánh xạ phát số phần tử biến đổi |
| `distinct` | Có thể giảm toàn bộ tập | Loại phần tử bằng nhau | Khử trùng theo `equals/hashCode`, cần đúng khóa nghiệp vụ |
| `collect(groupingBy)` | Nhiều vào, một giá trị tổng hợp theo nhóm | Tổng tiền theo khách | Gom nhóm/cần trạng thái từ nhiều bản ghi |
| `reduce` | Nhiều vào, một kết quả gộp | Tổng `amountCents` | Tổng hợp theo phép gộp phù hợp |

Ví dụ nối các bước với vai trò rõ ràng:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Long> paidCentsByCustomer = input.stream()
    .map(OrderMapper::mapOne)                     // 1 -> 1
    .filter(o -> o.status() == OrderStatus.PAID)  // 1 -> 0 hoặc 1
    .collect(Collectors.groupingBy(
        CanonicalOrder::customerId,
        Collectors.reducing(
            0L, CanonicalOrder::amountCents, Math::addExact
        )
    ));
```

**Điều kiện của ví dụ tổng hợp:** danh sách phải được xử lý theo chính sách lỗi; các đơn được tính không bị trùng nghiệp vụ; đều dùng USD; khóa khách hàng đã đủ chuẩn; dữ liệu nguồn thuộc phạm vi báo cáo. `map` không tự khử bản ghi trùng, không đóng cửa sổ thời gian, không quyết định một order đã được hoàn tất hay chưa.

Trong một pipeline, có thể **gộp nhiều bước ánh xạ liên tiếp**:

```java
var canonical = rawOrders.stream()
    .map(OrderMapper::mapOne)
    .map(o -> new CanonicalOrder(
        o.sourceId(), o.orderId(), o.customerId(),
        o.amountCents(), o.currency(), o.status(), o.eventTime()
    ))
    .toList();
```

Ví dụ thứ hai cố tình tạo bản sao y nguyên và **không mang thêm ý nghĩa**; bước như vậy nên bỏ. Khi tách hàm ánh xạ thành nhiều bước, mỗi bước cần có mục đích rõ (ví dụ parse nguồn, normalize định danh, enrich từ bảng tham chiếu). Có thể kết hợp các hàm để giảm thao tác và chi phí cấp phát đối tượng, miễn không che giấu các ranh giới hợp đồng cần kiểm tra.

## 7. Giữ tính thuần, khả năng tái lập và thứ tự

Phép ánh xạ thuận lợi nhất cho kiểm thử và xử lý song song khi là **hàm xác định**: cùng giá trị nguồn và cùng cấu hình phiên bản cố định tạo cùng giá trị đích.

### Các thao tác nên tránh trong hàm `map`

```java
// Không nên: kết quả phụ thuộc thời điểm chạy.
var mapped = input.stream()
    .map(raw -> new Object[] { raw.orderId(), Instant.now() })
    .toList();

// Không nên: tích lũy side effect trên danh sách chia sẻ.
List<CanonicalOrder> shared = new java.util.ArrayList<>();
input.parallelStream()
    .map(OrderMapper::mapOne)
    .forEach(shared::add); // không an toàn với ArrayList
```

Khi cần thời gian ingest để giám sát, tạo/truyền `ingestedAt` **ở ranh giới xử lý có hợp đồng rõ**, không thay thế `eventTime` của sự kiện. Khi cần định danh mới, nên thiết kế khóa ổn định theo bản ghi và nguồn hoặc ghi rõ chiến lược phát ID; việc gọi `UUID.randomUUID()` trong `map` khiến replay tạo ID khác, dễ phá tính idempotent ở sink.

Về **thứ tự**, Stream tuần tự trên `List` có encounter order thì `map` duy trì thứ tự các phần tử của stream. `toList()` giữ encounter order **nếu stream có thứ tự**. Với `HashSet`, nguồn không có thứ tự xác định; với `unordered()` hoặc thực thi phân tán nhiều partition, không được cam kết thứ tự toàn cục. `parallelStream().map(...).toList()` vẫn có thể trả theo encounter order của nguồn có thứ tự, nhưng side effect trong `map` có thể chạy xen kẽ; hãy ưu tiên hàm thuần và tránh dựa vào thời điểm thực thi.

**Cảnh báo tính lười (laziness):** `map` là phép toán trung gian. Nó chỉ được thực thi khi có terminal operation như `toList()`, `count()` hay `forEach()`, và một số phép tối ưu có thể bỏ qua việc thực thi hàm với terminal operation không cần giá trị ánh xạ. Không đặt logic ghi DB, tăng counter bắt buộc hoặc gửi message vào `map` rồi kỳ vọng cứ tạo pipeline là chúng đã chạy.

## 8. Tính đúng đắn của các phép chuyển đổi phổ biến

### Chuyển kiểu số và giá trị thiếu

Số từ CSV/API có thể mang dấu phân nhóm theo locale. Không nên áp dụng `Double.parseDouble` trực tiếp cho tiền hoặc làm sạch bằng `replace(",", "")` khi chưa biết `1,234` có nghĩa 1234 hay 1,234. Đơn vị phải được gắn trong hợp đồng; nếu cùng đại lượng xuất hiện ở `m` và `km`, cần chuyển về một đơn vị chuẩn trước khi so sánh/tổng hợp.

`null`, chuỗi rỗng, số 0 và dữ liệu lỗi mang nghĩa khác nhau. Ví dụ đơn hàng thiếu `amountUsd` **không** nên được gán 0 rồi coi như thanh toán hợp lệ nếu hợp đồng không cho phép. Có thể dùng kiểu Optional hoặc một kết quả phân loại để diễn đạt thiếu thông tin, nhưng không coi Optional là quy tắc nghiệp vụ tự động.

### Chuyển đổi thời gian

`Instant` mô tả thời điểm tuyệt đối; `LocalDate` mô tả ngày trên lịch; `LocalDateTime` chưa đủ để biết một thời điểm tuyệt đối nếu thiếu múi giờ. Nếu nguồn gửi `2026-11-29T09:03:15+07:00`, thời điểm đó tương đương `2026-11-29T02:03:15Z`. Có thể parse qua `OffsetDateTime.parse(raw).toInstant()` khi nguồn **cam kết có offset**. Với thời gian chỉ có ngày/giờ địa phương, cần biết `ZoneId` và quy tắc xử lý giờ bị lặp hoặc bị thiếu do thay đổi giờ mùa hè.

### Chuẩn hóa khóa

Thao tác `strip()`, `toUpperCase(Locale.ROOT)` hoặc Unicode NFC có thể cần thiết, nhưng chỉ áp dụng nếu hợp đồng định danh cho phép. Tên người không nên tự động chuyển thành khóa join, vì chữ hoa/thường và dấu có thể phân biệt hai thực thể. Khi map tạo khóa cho group hoặc join, mọi producer phải dùng cùng quy tắc chuẩn hóa và phiên bản quy tắc.

### Phép biến đổi phụ thuộc dữ liệu tham chiếu

Nếu ánh xạ cần `productId -> category` từ bảng tham chiếu, hàm không còn chỉ phụ thuộc vào bản ghi đầu vào. Để kết quả tái lập, có thể truyền một snapshot bất biến của bảng tham chiếu theo phiên bản xác định hoặc thực hiện phép join/enrichment ở stage có hợp đồng riêng. Với dữ liệu lịch sử, bảng giá/nhóm sản phẩm có thể cần tra cứu theo `eventTime`; dùng bảng hiện tại cho mọi sự kiện có thể làm thay đổi kết quả quá khứ.

## 9. Khi xử lý batch, streaming và phân tán

### Batch trên tập hữu hạn

Ví dụ `input.stream().map(...).toList()` phù hợp với tập dữ liệu vừa trong bộ nhớ. Với file lớn, nên đọc theo từng trang/chunk, áp dụng mapper thuần và ghi đầu ra theo lô. **Kích thước lô không được làm đổi kết quả ánh xạ** của cùng bản ghi. Khi lỗi ở lô giữa, cần quyết định công bố toàn bộ kết quả hay rollback, và cách chạy lại không tạo bản ghi trùng ở sink.

### Streaming liên tục

Một phép ánh xạ bản ghi thuần có thể phát ra ngay khi nhận sự kiện, thường không cần giữ trạng thái giữa các bản ghi. Tuy vậy, nguồn có thể phát trùng hoặc phát lại sau khi lỗi. Ánh xạ thuần giúp **replay có cùng giá trị**, nhưng không bảo đảm hệ thống không ghi trùng; việc xác nhận offset, khôi phục checkpoint và idempotency của sink là trách nhiệm ở cấp pipeline.

Ánh xạ một-một **không tự giải quyết** event-time window, watermark, sự kiện đến muộn, join theo cửa sổ hoặc trạng thái phân tán. Những bước ấy có hợp đồng riêng. Nếu sink chậm, hệ thống phải có điều tiết tải/backpressure và giới hạn buffer; bản thân `java.util.stream.Stream` không phải hệ thống streaming có sẵn các cơ chế này.

### Phân tán nhiều worker

Mỗi worker phải sử dụng **cùng schema, cùng quy tắc map và cùng phiên bản tham chiếu** để một bản ghi cho kết quả tương đương ở mọi partition. Nếu map thay đổi khóa phân vùng (ví dụ chuẩn hóa customerId), phải chọn **khóa đầu ra** thích hợp khi phân phối lại dữ liệu trước phép group/join. Không giả định thứ tự đầu ra từ nhiều worker giống thứ tự gửi vào khi không có quy tắc sắp xếp.

Một hàm ánh xạ chi phí thấp thường có thể song song hóa theo bản ghi. Nhưng `parallelStream` không đương nhiên nhanh hơn: overhead chia việc, GC, số phần tử và cấu trúc nguồn ảnh hưởng kết quả. Với công việc cần gọi API/DB cho mỗi bản ghi, phải cân nhắc giới hạn đồng thời, timeout, retry và tách side effect khỏi phép biến đổi thuần để dễ kiểm chứng.

## 10. Kiểm thử hợp đồng và bất biến của ánh xạ

| Kiểm thử | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Bản ghi chuẩn | `"12.50" USD`, `PAID`, thời điểm UTC | Một `CanonicalOrder` với `1250` cent |
| Chuỗi số nguyên | `"8" USD` | `800` cent, không mất đơn vị |
| Trường thiếu | `customerId=null` hoặc chuỗi rỗng | Báo lỗi, không sinh ID giả |
| Giá trị sai grammar | `"12,50"`, `"12.345"`, `"abc"` | Từ chối, không tự làm tròn hoặc đổi locale |
| Miền số | `"0"`, số vượt `long` sau quy đổi | Từ chối hoặc báo tràn số |
| Ngoại tệ | `currency="EUR"` | Từ chối ở hợp đồng chỉ nhận USD |
| Enum lạ | `status="UNKNOWN"` | Báo lỗi; không tự đổi thành `FAILED` |
| Timestamp sai | Ngày thiếu `Z` hoặc timestamp không hợp lệ | Từ chối theo hợp đồng thời gian |
| Giữ danh tính | Hai nguồn có cùng `orderId` | Không làm mất `sourceId` |
| Tính xác định | Gọi mapper hai lần với cùng đầu vào | Hai giá trị đầu ra bằng nhau |
| Bất biến cardinality | N bản ghi đều hợp lệ | N đầu ra; với phân loại lỗi thì `accepted + rejected = N` |
| Bất biến theo lô | Chạy cùng dữ liệu theo lô 1, 100, 500 | Kết quả ánh xạ của từng ID không đổi |
| Replay | Gửi lại cùng bản ghi | Giá trị map không đổi; sink áp dụng chính sách idempotent |
| Phân tán | Cùng bản ghi xử lý ở hai worker cùng version | Giá trị map tương đương theo hợp đồng |

Ví dụ vài kiểm tra trực tiếp trong Java (sử dụng các kiểu đã định nghĩa ở mục 4):

```java
RawOrder row = new RawOrder(
    "gateway-A", "ORD-001", " KH01 ",
    "12.50", "USD", "PAID", "2026-11-29T02:03:15Z"
);

CanonicalOrder first = OrderMapper.mapOne(row);
CanonicalOrder second = OrderMapper.mapOne(row);

if (!first.equals(second)) {
    throw new AssertionError("Mapping must be deterministic");
}
if (first.amountCents() != 1250L) {
    throw new AssertionError("Amount conversion is incorrect");
}
if (!"gateway-A".equals(first.sourceId())
        || !"ORD-001".equals(first.orderId())) {
    throw new AssertionError("Source identity was lost");
}
```

Trong thực tế, bổ sung test theo bảng ở trên với trường hợp sai và đo các chỉ số `input_count`, `mapped_count`, `rejected_count{reason}`, `mapping_latency`. Với streaming có replay, cần phân biệt **lượt xử lý** và **sự kiện duy nhất**; không thể áp dụng phép cân bằng `accepted + rejected = unique_input` nếu counter ở mỗi nhánh dùng phạm vi đếm khác nhau.

## 11. Checklist khi thiết kế một bước `map`

Trước khi nối mapper vào pipeline, hãy tự hỏi:

1. Hàm có thực sự dựa trên **một bản ghi** và cho **một kết quả thành công**? Có tình huống nào cần `filter`, `flatMap` hoặc group không?
2. Đầu vào/đầu ra có schema, đơn vị, thời gian, khóa và trường bắt buộc được định nghĩa rõ không?
3. Kết quả có giữ đủ `sourceId`, `recordId` và timestamp để truy vết và xử lý trùng không?
4. Có phép đổi kiểu nào làm mất độ chính xác, làm tròn ngầm, tràn số hoặc suy đoán locale không?
5. Bản ghi sai được báo thế nào? Nếu tiếp tục xử lý, có một kết quả phân loại và kênh lỗi ổn định cho mỗi đầu vào không?
6. Có phụ thuộc đồng hồ, random, biến toàn cục, network hoặc bảng tham chiếu không được phiên bản hóa không?
7. Tái chạy cùng dữ liệu trên worker khác hoặc theo kích thước lô khác có cho cùng giá trị không?
8. Consumer downstream có biết phép map **không tự khử trùng**, không đóng cửa sổ và không bảo đảm commit sink không?

Ánh xạ một-một là khối xây dựng cơ bản của pipeline dữ liệu: nó chuyển **một bản ghi nguồn** thành **một bản ghi có cấu trúc và ý nghĩa rõ ràng**. Một mapper tốt giữ danh tính, dùng kiểu và đơn vị chính xác, không có side effect khó kiểm soát, phân loại lỗi minh bạch và cung cấp bất biến mà các bước lọc, join, gom nhóm và tổng hợp phía sau có thể tin cậy.
