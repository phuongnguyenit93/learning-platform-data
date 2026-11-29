# Đối tượng bất biến và quyền sở hữu dữ liệu giữa các công đoạn

> **Chương:** Mô hình dữ liệu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections, Stream API; mở rộng sang xử lý batch, streaming và phân tán.

Một pipeline nhận dữ liệu ở công đoạn này, xử lý rồi chuyển cho công đoạn kế tiếp. Nếu hai công đoạn cùng giữ tham chiếu đến một đối tượng có thể thay đổi, kết quả có thể phụ thuộc vào **thời điểm** mỗi bên đọc hoặc ghi dữ liệu. Trong batch, lỗi thường xuất hiện dưới dạng tổng hợp sai hoặc dữ liệu đầu vào bị sửa ngoài ý muốn. Trong streaming, lỗi có thể chỉ xuất hiện khi chạy đồng thời, xử lý lại sự kiện hoặc đóng cửa sổ thời gian.

Để kiểm soát vấn đề, cần phân biệt hai khái niệm:

- **Tính bất biến (immutability):** trạng thái quan sát được của đối tượng không thay đổi sau khi tạo.
- **Quyền sở hữu dữ liệu (ownership):** công đoạn nào được phép sửa dữ liệu, công đoạn nào chỉ được đọc và tại thời điểm nào quyền sửa được bàn giao.

Hai khái niệm bổ trợ nhau: đối tượng bất biến an toàn để nhiều nơi cùng tham chiếu; đối tượng khả biến vẫn hữu ích cho hiệu năng nếu **chỉ một chủ sở hữu** được sửa và không để lộ tham chiếu khi bàn giao kết quả.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Giải thích vì sao việc chia sẻ đối tượng khả biến giữa các bước `normalize → filter → transform → group → aggregate` gây lỗi.
2. Phân biệt `final`, bộ sưu tập không cho sửa qua tham chiếu hiện tại (*unmodifiable*), bản chụp dữ liệu (*snapshot*) và đối tượng bất biến sâu.
3. Thiết kế DTO, `record` và các hợp đồng đầu vào/đầu ra để công đoạn sau không vô tình sửa dữ liệu công đoạn trước.
4. Dùng `List.copyOf`, `Map.copyOf`, `Stream.toList` và phép biến đổi không gây tác dụng phụ trong Java.
5. Biết lúc nào có thể dùng trạng thái khả biến nội bộ cho phép gom nhóm, cửa sổ và xử lý phân tán; biết lúc nào phải tạo snapshot.

## 2. Vì sao chia sẻ dữ liệu khả biến dễ gây lỗi?

Giả sử một bước đọc đơn hàng trả về `List<Order>`. Bước chuẩn hóa giữ nguyên danh sách rồi sửa phần tử; bước báo cáo đồng thời tính tổng trên chính danh sách ấy. Bước báo cáo lúc này không biết dữ liệu nào là nguyên bản, dữ liệu nào đã chuẩn hóa. Khi chạy lại một batch, đầu ra có thể khác lần đầu nếu batch cũ đã bị chỉnh sửa.

Một ví dụ ngắn:

```java
List<String> source = new ArrayList<>(List.of("hcm", "hn"));
List<String> forwarded = source; // Cả hai tên trỏ đến cùng một List

forwarded.set(0, "HCM");
System.out.println(source); // [HCM, hn]: dữ liệu ở phía nguồn đã đổi
```

Lỗi không nằm ở việc gọi `set` có hợp lệ hay không. Lỗi nằm ở **hợp đồng bàn giao không xác định ai được sửa**. Kể cả khi chỉ có một luồng, alias (nhiều tham chiếu đến cùng đối tượng) đã đủ tạo ra tác dụng phụ khó phát hiện. Khi nhiều luồng cùng truy cập, vấn đề có thể trở thành data race; dùng `parallelStream()` không tự động giải quyết quyền sở hữu.

### Hình dung ranh giới sở hữu

```mermaid
flowchart LR
    A["Nguồn dữ liệu có thể thay đổi"] -->|"Snapshot / kiểm tra đầu vào"| B["DTO đầu vào bất biến"]
    B -->|"Chỉ đọc"| C["Normalize + Filter + Transform"]
    C -->|"Kết quả bất biến"| D["Group / Aggregate"]
    D -->|"Trạng thái tạm chỉ thuộc stage"| E["Accumulator khả biến nội bộ"]
    E -->|"Đóng gói kết quả"| F["Snapshot bất biến cho sink"]
```

Đường biên quan trọng nằm ở **lúc nhận dữ liệu từ nơi không kiểm soát được** và **lúc xuất dữ liệu cho công đoạn khác**. Trong phạm vi riêng của một stage, có thể sửa bộ đệm hoặc accumulator để giảm cấp phát, miễn là không chia sẻ chúng khi còn đang thay đổi.

## 3. Những mức độ “không thay đổi” trong Java

| Cơ chế | Điều được bảo đảm | Điều không được bảo đảm |
| --- | --- | --- |
| `final List<Item> items` | Không gán lại biến/trường `items` sau khi khởi tạo | Bản thân `List` hoặc từng `Item` có thể vẫn bị sửa |
| `Collections.unmodifiableList(source)` | Không gọi phương thức sửa thông qua view trả về | Nếu bên khác sửa `source`, view có thể thấy nội dung thay đổi |
| `List.copyOf(source)` | Danh sách kết quả không sửa được; thay đổi cấu trúc danh sách nguồn sau đó không tác động đến kết quả | Phần tử được giữ theo tham chiếu; phần tử khả biến vẫn đổi được |
| `stream.toList()` (Java 16+) | Danh sách kết quả không hỗ trợ `add`, `set`, `remove` | Không tự sao chép sâu các phần tử |
| `record` với các thành phần bất biến | Giữ cấu trúc dữ liệu gọn, trường `final`, truy cập rõ ràng | `record` không tự làm bất biến `List`, mảng, `Date` hoặc object lồng nhau |
| DTO bất biến sâu | Không có đường đi qua các API công khai để đổi trạng thái mà consumer quan sát | Có thể phải tốn chi phí sao chép ở ranh giới hệ thống |

Ví dụ về khác biệt giữa view và snapshot:

```java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("B");
System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
```

`List.copyOf` và `Map.copyOf` không cho phép phần tử `null` (và `Map.copyOf` cũng không cho phép khóa hoặc giá trị `null`). Khi nhận đầu vào có thể thiếu trường, phải định nghĩa chính sách xử lý lỗi, bỏ qua hoặc chuyển đổi dữ liệu **trước khi** tạo snapshot.

### Bất biến nông không đồng nghĩa bất biến sâu

```java
StringBuilder note = new StringBuilder("pending");
List<StringBuilder> notes = List.copyOf(List.of(note));

note.append("-paid");
System.out.println(notes.get(0)); // pending-paid

// Chuyển từng phần tử thành giá trị bất biến rồi mới chuyển cho stage sau:
List<String> safeNotes = notes.stream()
    .map(StringBuilder::toString)
    .toList();
```

Danh sách `notes` không đổi được **cấu trúc**, nhưng nội dung `StringBuilder` đã đổi. Để xây dựng mô hình dữ liệu bất biến, hãy dùng các kiểu giá trị như `String`, `BigDecimal`, `Instant` và các `record` chỉ chứa thành phần bất biến; nếu buộc phải dùng mảng, `Date` hoặc đối tượng khả biến, cần sao chép phòng vệ khi nhận **và khi trả về**.

## 4. Xác định hợp đồng bàn giao cho mỗi stage

Một hợp đồng rõ ràng trả lời bốn câu hỏi: dữ liệu có thể bị sửa không, ai được sửa, vòng đời của tham chiếu kéo dài đến đâu và khi nào công đoạn tiếp theo có thể sử dụng nó?

| Ranh giới | Đầu vào / trạng thái | Quy tắc sở hữu | Kết quả bàn giao |
| --- | --- | --- | --- |
| Nguồn → Ingest | JSON parser, JDBC row, buffer hoặc list có thể tái sử dụng | Ingest kiểm tra và snapshot dữ liệu cần giữ lâu hơn lần đọc | DTO bất biến |
| Ingest → Normalize | DTO bất biến | Normalize chỉ đọc đầu vào, tạo giá trị mới cho trường thay đổi | DTO mới hoặc danh sách bất biến |
| Normalize → Filter/Join | Giá trị đã chuẩn hóa | Không sửa object được dùng làm khóa join hoặc group; tránh chia sẻ cấu trúc đang chỉnh sửa | Tập kết quả ổn định |
| Filter → Aggregate | Các sự kiện được đọc nhiều lần | Aggregate được sửa accumulator **riêng** trong lúc xử lý | Tổng hợp bất biến / bản chụp trạng thái |
| Aggregate → Sink | Kết quả cho ghi file, API, queue hoặc DB | Sink nhận dữ liệu ổn định, không phụ thuộc các lần cập nhật tiếp theo | Snapshot có thể lưu, retry hoặc kiểm chứng |

Có hai cách bàn giao an toàn:

- **Chia sẻ giá trị bất biến:** nhiều consumer đọc cùng một object, không bên nào thay đổi trạng thái của nó. Đây thường là mặc định đơn giản nhất cho đầu ra của stage.
- **Chuyển giao quyền sở hữu độc quyền:** một bên bàn giao buffer khả biến và cam kết không truy cập/sửa nữa; bên nhận trở thành chủ sở hữu duy nhất. Java không có cơ chế kiểm tra quyền sở hữu ở mức kiểu như một số ngôn ngữ khác, nên hợp đồng này cần được áp dụng nghiêm ngặt và kiểm thử cẩn thận.

Đặc biệt, việc truyền một `ArrayList` cho bước kế tiếp **không tự tạo ra** chuyển giao độc quyền nếu bên gửi hoặc callback khác còn giữ tham chiếu đến danh sách ấy.

## 5. Ví dụ Java 17: pipeline chỉ xuất bản giá trị bất biến

Tình huống: nhận đơn hàng, chuẩn hóa mã khu vực, loại đơn rỗng và tổng hợp doanh thu theo khu vực. Mã bên dưới có thể đặt vào `ImmutablePipelineDemo.java` và chạy với Java 17+. `record Line` dùng các kiểu thành phần bất biến; `record Order` sao chép danh sách khi khởi tạo. Hàm tổng hợp chỉ dùng các giá trị bất biến ở đầu ra.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class ImmutablePipelineDemo {

    record Line(String sku, int quantity, BigDecimal unitPrice) {
        Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        BigDecimal amount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    record Order(String id, String region, List<Line> lines) {
        Order {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
        }
    }

    // Stage 1: tạo Order mới, không sửa Order đầu vào.
    static List<Order> normalize(List<Order> orders) {
        return orders.stream()
            .map(order -> new Order(
                order.id().strip(),
                order.region().strip().toUpperCase(Locale.ROOT),
                order.lines()))
            .toList();
    }

    // Stage 2: chỉ giữ tham chiếu đến các Order bất biến.
    static List<Order> keepNonEmpty(List<Order> orders) {
        return orders.stream()
            .filter(order -> !order.lines().isEmpty())
            .toList();
    }

    // Stage 3: phép cộng theo region; không trả về Map accumulator.
    static Map<String, BigDecimal> totalsByRegion(List<Order> orders) {
        Map<String, BigDecimal> totals = orders.stream()
            .collect(Collectors.toMap(
                Order::region,
                order -> order.lines().stream()
                    .map(Line::amount)
                    .reduce(BigDecimal.ZERO, BigDecimal::add),
                BigDecimal::add)); // Gộp các Order trùng region
        return Map.copyOf(totals);
    }

    public static void main(String[] args) {
        List<Line> incomingLines = new ArrayList<>();
        incomingLines.add(new Line("SKU-A", 2, new BigDecimal("12.50")));

        List<Order> batch = List.of(
            new Order(" 001 ", " hcm ", incomingLines),
            new Order("002", "HCM",
                List.of(new Line("SKU-B", 1, new BigDecimal("5.00"))))
        );

        incomingLines.clear(); // Không tác động đến Order(" 001 ", ...)

        List<Order> normalized = normalize(batch);
        List<Order> accepted = keepNonEmpty(normalized);
        Map<String, BigDecimal> result = totalsByRegion(accepted);

        System.out.println(result); // {HCM=30.00}
    }
}
```

Giải thích từng ranh giới:

1. `Order` chụp lại danh sách `lines` ngay trong compact constructor. Do `Line` chỉ chứa `String`, số nguyên và `BigDecimal`, các phần tử cũng bất biến. Lệnh `incomingLines.clear()` không làm mất dòng hàng đã lưu trong `Order`.
2. `normalize` tạo `Order` mới thay vì gán trực tiếp lên đơn hàng đầu vào. Chuẩn hóa chữ hoa dùng `Locale.ROOT` để tránh phụ thuộc locale của máy chạy.
3. `keepNonEmpty` chỉ lọc; `Stream.toList()` cung cấp danh sách đầu ra không sửa được. Các phần tử được chia sẻ an toàn vì bản thân `Order` bất biến.
4. `Collectors.toMap` có thể dùng cấu trúc khả biến trong quá trình gom dữ liệu; tham chiếu ấy chỉ tồn tại trong stage. `Map.copyOf` đóng gói kết quả cho consumer. Khi nhiều đơn có cùng khu vực, hàm gộp `BigDecimal::add` tránh lỗi trùng khóa.
5. Dùng `BigDecimal` để biểu diễn tổng tiền chính xác theo số thập phân; không nên dùng `double` cho giá trị tiền tệ.

Lưu ý: việc gọi `Map.copyOf` bảo đảm kết quả không bị sửa qua `Map` trả về; không bảo đảm thứ tự duyệt khóa. Nếu đầu ra cần thứ tự cố định để xuất báo cáo, phải thiết kế rõ việc sắp xếp ở bước xuất dữ liệu.

## 6. Snapshot cho dữ liệu lồng nhau

Khi mô hình là `Map<String, List<Event>>`, copy mỗi `Map` chưa đủ nếu `List` bên trong còn sửa được. Ví dụ:

```java
// Giả sử Event là record bất biến.
Map<String, List<Event>> grouped = new HashMap<>();
grouped.put("HCM", new ArrayList<>(List.of(eventA, eventB)));

Map<String, List<Event>> shallow = Map.copyOf(grouped);

// Sao chép từng danh sách trước, sau đó đóng gói Map.
Map<String, List<Event>> snapshot = grouped.entrySet().stream()
    .collect(Collectors.toUnmodifiableMap(
        Map.Entry::getKey,
        entry -> List.copyOf(entry.getValue())));

grouped.get("HCM").clear();
// shallow.get("HCM") rỗng; snapshot.get("HCM") vẫn có 2 Event.
```

Trong ví dụ, `eventA`, `eventB` và kiểu `Event` là các giá trị minh họa đã được giả định là bất biến. Đoạn `snapshot` chụp trạng thái **tại thời điểm gọi**; việc `clear` sau đó không làm mất dữ liệu snapshot. Phải chụp đúng thời điểm ranh giới bàn giao, trước khi nguồn có thể tiếp tục thay đổi.

Với object graph phức tạp, hãy đặt chính sách sao chép ở constructor/factory của DTO:

- Copy cấu trúc danh sách, tập hợp, map và các giá trị con còn khả biến.
- Chuyển kiểu cũ như `java.util.Date` sang `Instant` hoặc sao chép giá trị thời gian; với `byte[]`, copy khi nhận và khi lấy.
- Xác định trường nào thực sự được phép là `null`; không ngầm thay `null` bằng danh sách rỗng nếu hai trạng thái mang ý nghĩa nghiệp vụ khác nhau.
- Tránh để getter trả về buffer nội bộ còn sửa được.

### Bất biến của khóa khi group và join

Khóa của `HashMap`/`HashSet` phải có `equals` và `hashCode` ổn định trong suốt thời gian nằm trong collection. Sửa một trường tham gia `hashCode` sau khi đưa object vào map có thể làm việc tìm khóa thất bại, ngay cả khi object vẫn tồn tại. Với khóa join nhiều trường, có thể dùng `record JoinKey(String customerId, LocalDate day)` và chỉ chứa các thành phần bất biến.

## 7. Mutable state vẫn có chỗ đứng trong batch và streaming

“Đầu ra bất biến” **không có nghĩa** “không bao giờ được dùng biến khả biến”. Cấu trúc cộng dồn nội bộ thường là cách hiệu quả hơn cho một batch lớn:

```java
static Map<String, BigDecimal> aggregate(List<Order> orders) {
    Map<String, BigDecimal> working = new HashMap<>();

    for (Order order : orders) {
        BigDecimal amount = order.lines().stream()
            .map(Line::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        working.merge(order.region(), amount, BigDecimal::add);
    }

    // Không trao tham chiếu working cho stage sau.
    return Map.copyOf(working);
}
```

Ở đây `working` thuộc độc quyền hàm `aggregate`. Nó không được giữ trong DTO đầu vào, không được phát ra cho listener và không được chuyển cho callback xử lý đồng thời. Trong một collector của Stream, accumulator khả biến cũng có thể hợp lệ khi collector tuân theo quy tắc thực thi của Stream; không được tự ý ghi vào một `HashMap` dùng chung từ `parallelStream().forEach(...)`.

Trong **streaming**, một operator có thể cần giữ trạng thái cho từng khóa hoặc cửa sổ thời gian, chẳng hạn tổng doanh thu cho `(region, windowStart)`. Chủ sở hữu là operator/partition quản lý khóa ấy:

```text
Sự kiện bất biến
    -> phân vùng theo key
    -> operator sở hữu state(key, window)
    -> cập nhật state tuần tự hoặc theo cơ chế đồng bộ rõ ràng
    -> đóng cửa sổ / checkpoint
    -> xuất snapshot bất biến
```

Các nguyên tắc áp dụng:

- **State nội bộ** được phép thay đổi khi sự kiện đến; đối tượng sự kiện đã phát cho downstream không được bị cập nhật ngầm.
- **Checkpoint hoặc kết quả cửa sổ** cần có nội dung ổn định để retry, replay và so sánh sau lỗi. Nếu cửa sổ cho phép late event, phát kết quả mới có phiên bản/revision hoặc changelog rõ ràng, không sửa âm thầm object kết quả đã phát.
- **Phân tán** cần phân định chủ sở hữu theo key/partition và quá trình chuyển trạng thái khi rebalance. Không được giả định hai JVM chia sẻ cùng một tham chiếu object; dữ liệu qua network được serialize/deserialize và cần hợp đồng về schema, phiên bản và tính xác định của phép tính.
- **Backpressure** có thể khiến buffer sống lâu hơn dự kiến. Nếu nguồn tái sử dụng mảng byte hoặc DTO khả biến trước khi downstream đọc xong, phải copy/snapshot hoặc dùng cơ chế chuyển giao buffer có vòng đời và xác nhận hoàn tất rõ ràng.

`ConcurrentHashMap` chỉ bảo vệ một số thao tác đồng thời trên map; nó không tự khiến các object giá trị bên trong bất biến, cũng không thay thế hợp đồng sở hữu của toàn pipeline.

## 8. Lựa chọn giữa copy và chuyển giao sở hữu

Sao chép toàn bộ dữ liệu tại mọi bước có thể gây tốn bộ nhớ và thời gian GC, đặc biệt trong luồng sự kiện tốc độ cao. Chọn biện pháp theo rủi ro chia sẻ thực tế.

| Bối cảnh | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| DTO bất biến từ bước trước | Truyền tham chiếu, chỉ biến đổi thành giá trị mới khi cần | Không cần copy vô ích |
| Nhận collection có thể sửa từ thư viện/SDK | Sao chép phòng vệ tại điểm nhận | Cắt alias với bên không kiểm soát được |
| Gom nhóm/tổng hợp batch | Accumulator khả biến nội bộ, snapshot khi xuất | Giảm cấp phát ở vòng lặp nóng mà vẫn có kết quả ổn định |
| Message đưa vào queue bất đồng bộ | Message bất biến hoặc snapshot trước enqueue | Tránh người gửi sửa dữ liệu trước khi consumer đọc |
| Buffer lớn cần tái sử dụng | Chuyển quyền sở hữu độc quyền với quy định vòng đời chặt chẽ | Giảm copy nhưng đòi hỏi đảm bảo không còn alias |
| Kết quả checkpoint, cache hoặc retry | Bản chụp ổn định, có version khi cần | Đảm bảo việc đọc lại không bị tác động bởi cập nhật sau này |

Quy tắc thực dụng: **copy tại ranh giới với dữ liệu khả biến không thuộc quyền kiểm soát; tái sử dụng an toàn các giá trị đã bất biến**. Với pipeline rất lớn, đo allocation rate, throughput và độ trễ thực tế trước khi tối ưu bằng object pooling hoặc chuyển giao buffer.

## 9. Kiểm chứng hợp đồng bất biến và sở hữu

Một bài kiểm thử hữu ích phải kiểm tra tình huống alias thật sự, không chỉ kiểm tra kết quả trong điều kiện đầu vào không đổi.

| Trường hợp kiểm chứng | Kỳ vọng |
| --- | --- |
| Thay đổi `List` nguồn ngay sau khi tạo `Order` | `Order.lines()` không thay đổi |
| Gọi `order.lines().clear()` | Ném `UnsupportedOperationException` |
| Thay đổi object con trong cấu trúc lồng nhau | Không ảnh hưởng snapshot nếu DTO được thiết kế bất biến sâu |
| Hai đơn hàng cùng khu vực | Tổng được gộp, không lỗi duplicate key |
| Chạy lại batch với cùng đầu vào logic | Kết quả bằng nhau, không phụ thuộc lần chạy trước |
| Pipeline xử lý song song hoặc bất đồng bộ | Không có stage ghi vào dữ liệu chung chưa được bảo vệ |
| Đóng cửa sổ và tiếp tục nhận late event | Kết quả đã phát không tự đổi; bản cập nhật mới được thể hiện tường minh |

Có thể thử trực tiếp hợp đồng quan trọng nhất:

```java
List<Line> input = new ArrayList<>();
input.add(new Line("SKU-A", 1, new BigDecimal("10")));
Order order = new Order("001", "HCM", input);

input.clear();
assert order.lines().size() == 1;

try {
    order.lines().clear();
    throw new AssertionError("Expected an unmodifiable list");
} catch (UnsupportedOperationException expected) {
    // Đúng: consumer không thể thay đổi collection qua accessor.
}
```

Trong kiểm thử tự động, dùng assertion của framework để luôn kiểm tra được điều kiện; `assert` của Java chỉ chạy khi bật cờ `-ea`. Đồng thời kiểm thử tính bất biến của **phần tử**, không chỉ collection bao ngoài.

## 10. Lỗi thiết kế thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân | Hướng sửa |
| --- | --- | --- |
| `record` có `List` nhưng dữ liệu vẫn “tự đổi” | `record` giữ tham chiếu tới list khả biến | Copy ở constructor; đảm bảo phần tử cũng bất biến |
| `Collections.unmodifiableList` vẫn thấy dữ liệu mới | View vẫn trỏ tới collection gốc | Dùng snapshot bằng `List.copyOf` khi cần cắt alias |
| `Map.copyOf` rồi mà list giá trị vẫn thay đổi | Copy nông; các value là list khả biến | Snapshot từng giá trị trước khi tạo map |
| `parallelStream` cho tổng đôi khi sai | Dùng accumulator hoặc object đầu vào khả biến chung | Dùng collector đúng hợp đồng, dữ liệu đầu vào bất biến; tránh shared mutation |
| Khóa join/group tìm lại không thấy | Sửa các trường tham gia `equals`/`hashCode` | Dùng khóa giá trị bất biến |
| Retry sink xuất dữ liệu khác bản cũ | Snapshot trễ hoặc cache giữ object tiếp tục bị sửa | Chốt dữ liệu ở thời điểm phát, gắn ID/version khi cần |
| Bộ nhớ tăng mạnh sau mỗi stage | Copy lặp lại dữ liệu đã bất biến | Chỉ copy khi thực sự cần cô lập quyền sửa |

## 11. Bài tập vận dụng

Thiết kế pipeline tiêu thụ sự kiện giao dịch gồm `transactionId`, `customerId`, `amount`, `eventTime` và `tags`. Dữ liệu được deserializer cung cấp qua một `List` và các map/list có thể tái sử dụng. Pipeline phải chuẩn hóa mã khách hàng, lọc giao dịch không hợp lệ, gom theo khách hàng và cửa sổ 5 phút, rồi phát kết quả tổng hợp.

Yêu cầu:

1. Định nghĩa một DTO bất biến cho sự kiện. Nêu cách xử lý `tags` khi list nguồn hoặc phần tử của nó có thể bị sửa.
2. Chỉ ra ai sở hữu bộ nhớ ở từng ranh giới: deserializer → normalize → filter → keyed window operator → sink.
3. Cho phép operator cập nhật tổng trong bộ nhớ nhưng bảo đảm kết quả cửa sổ đã gửi không thay đổi khi sự kiện đến trễ.
4. Xác định hai kiểm thử phát hiện alias và một kiểm thử phát hiện kết quả không ổn định khi replay.

**Tiêu chí hoàn thành:** nhìn vào API và hợp đồng của từng stage, người khác xác định được giá trị nào được chia sẻ để đọc, giá trị nào được sửa, thời điểm snapshot được tạo và ai chịu trách nhiệm quản lý vòng đời dữ liệu.

## Ghi nhớ

Trong xử lý dữ liệu với Java Collections và Stream API, **bất biến là thuộc tính của mô hình dữ liệu và toàn bộ graph đối tượng được công bố**, còn **quyền sở hữu là quy tắc điều khiển ai được phép thay đổi dữ liệu trong từng thời điểm**. Một pipeline dễ kiểm chứng thường nhận DTO bất biến, biến đổi bằng các phép không có tác dụng phụ, giữ accumulator khả biến trong phạm vi stage và chỉ xuất bản snapshot ổn định. Cách này giúp batch có kết quả lặp lại được và giúp streaming, xử lý song song, phân tán có ranh giới trạng thái rõ ràng.
