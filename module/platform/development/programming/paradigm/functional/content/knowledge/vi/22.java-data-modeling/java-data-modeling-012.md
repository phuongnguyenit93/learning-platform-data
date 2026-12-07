# Chuyển đổi giữa mô hình bất biến và đối tượng thư viện có thể thay đổi

Trong Java, nhiều thư viện và framework cung cấp những đối tượng **có thể thay đổi** (*mutable*): JavaBean với setter, thực thể ORM, `java.util.Date`, `Calendar`, `ArrayList`, mảng, `ByteBuffer` hoặc đối tượng do API bên ngoài trả về. Trong khi đó, lõi chương trình viết theo phong cách hàm thường muốn làm việc với **giá trị ổn định**, có thể truyền qua nhiều hàm, so sánh và hợp thành mà không sợ nơi khác sửa dữ liệu phía sau.

Vấn đề xuất hiện ở **ranh giới**: ta nhận một đối tượng mutable từ thư viện, xây mô hình bất biến của mình rồi có thể cần chuyển kết quả trở lại đối tượng mutable để gọi API thư viện. Nếu chỉ gán tham chiếu hoặc bọc danh sách bằng một lớp “không cho sửa”, các thay đổi từ phía khác vẫn có thể lọt qua. Nếu sao chép mọi thứ mù quáng, chi phí bộ nhớ, hiệu năng và khả năng bảo trì lại tăng không cần thiết.

Bài học thuộc chương **Mô hình dữ liệu Java** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là hiểu cách chuyển đổi **hai chiều** giữa các mô hình, làm rõ quyền sở hữu dữ liệu (*ownership*), tránh chia sẻ tham chiếu mutable không kiểm soát, giữ các bất biến nghiệp vụ và đặt I/O ở ranh giới thích hợp. Đây là một ứng dụng cụ thể của dữ liệu bất biến, hàm thuần, hợp thành và tư duy quản lý tác dụng phụ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đối tượng bất biến**, **view không cho sửa**, **bản sao cấu trúc** (*shallow copy*) và **bản sao sâu theo miền dữ liệu** (*deep copy*).
2. Nhận diện lỗi **aliasing**: hai tham chiếu cùng trỏ vào một đối tượng mutable.
3. Xác định quyền sở hữu dữ liệu khi truyền đối tượng qua API hoặc giữa các tầng.
4. Chuyển `Date` sang `Instant`, danh sách `LegacyLine` sang danh sách giá trị `OrderLine` và ngược lại.
5. Dùng `record`, `List.copyOf` và hàm tạo có kiểm tra để giữ bất biến ở lõi ứng dụng.
6. Hiểu vì sao `record`, `final` và `Collections.unmodifiableList` **không tự tạo tính bất biến sâu**.
7. Thiết kế adapter/mapper giữa DTO, ORM entity hoặc API mutable và domain model bất biến.
8. Phân biệt lỗi đầu vào, lỗi chuyển đổi và lỗi I/O; không giả định snapshot của đối tượng đang thay đổi đồng thời luôn nhất quán.
9. Kiểm thử việc chỉnh sửa đối tượng trước/sau chuyển đổi **không làm thay đổi giá trị ở phía còn lại**.
10. Cân nhắc chi phí sao chép, phiên bản Java, tương thích framework và độ phức tạp cần thiết.

## 2. Tại sao các thư viện vẫn dùng đối tượng mutable?

Không phải thư viện mutable là “thiết kế sai”. Một số API cần:

- **JavaBean và framework binding:** tạo đối tượng rỗng rồi gán các thuộc tính từ JSON/form.
- **ORM/JPA:** quản lý identity, dirty checking, lazy loading và vòng đời thực thể.
- **Bộ sưu tập chỉnh sửa được:** thêm/xóa phần tử trước khi xây kết quả cuối.
- **API lịch sử:** `Date`, `Calendar`, nhiều thư viện xây trước Java 8.
- **Hiệu năng hoặc tương tác với hệ thống:** bộ đệm có vị trí đọc/ghi, stream, parser, builder.
- **Khả năng tương thích:** API dùng kiểu cũ theo hợp đồng đã công bố.

Lõi bất biến và biên mutable có thể cùng tồn tại:

```mermaid
flowchart LR
  A["JSON / ORM / API thư viện mutable"] -->|"validate + snapshot"| B["Domain model bất biến"]
  B --> C["Hàm biến đổi nghiệp vụ"]
  C -->|"tạo bản sao mutable mới"| D["DTO / entity / yêu cầu API"]
  D --> E["Interpreter / thư viện thực hiện I/O"]
```

**Nguyên tắc:** Không nhất thiết thay đổi toàn bộ thư viện; hãy xác định **đường biên chuyển đổi** để các hàm nghiệp vụ làm việc với dữ liệu có hợp đồng rõ ràng.

## 3. Ba khái niệm dễ bị nhầm: final, unmodifiable và immutable

Các khái niệm này liên quan nhưng không đồng nghĩa.

### `final` chỉ chặn gán lại biến hoặc trường

```java
import java.util.ArrayList;
import java.util.List;

final List<String> labels = new ArrayList<>();
labels.add("A"); // Hợp lệ.

// labels = new ArrayList<>(); // Không hợp lệ: gán lại biến final.
```

Biến `labels` không được gán sang danh sách khác, nhưng **đối tượng danh sách vẫn sửa được**.

Tương tự, trường `private final Date createdAt` giữ tham chiếu ổn định nhưng **đối tượng Date đó vẫn có thể bị sửa**.

### View không sửa được chưa chắc không đổi

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("A");

List<String> view = Collections.unmodifiableList(source);
source.add("B");

System.out.println(view); // [A, B]
// view.add("C"); // Ném UnsupportedOperationException.
```

`view` chặn người giữ **tham chiếu view** gọi phương thức sửa; nhưng mã vẫn giữ `source` có thể sửa danh sách nền. Đây là **unmodifiable view sống** (*live view*) chứ không phải snapshot độc lập.

### Immutable là thuộc tính của toàn bộ dữ liệu quan sát được

Một giá trị bất biến thực sự không đổi ý nghĩa sau khi được tạo. Điều đó đòi hỏi xem cả **đồ thị tham chiếu**:

```text
OrderSnapshot
  ├── id: String                 [bất biến]
  ├── createdAt: Instant         [bất biến]
  └── lines: List<OrderLine>     [cấu trúc không sửa]
           ├── OrderLine         [các trường bất biến]
           └── OrderLine         [các trường bất biến]
```

Nếu danh sách chỉ là view sống của danh sách mutable, hoặc `OrderLine` trỏ đến một bean mutable, mô hình vẫn có thể thay đổi qua alias. **Bất biến cần được xét đệ quy đến các thành phần quan sát được.**

## 4. Aliasing: nguồn của nhiều lỗi khó truy vết

**Aliasing** xảy ra khi hai tham chiếu trỏ cùng một đối tượng có thể thay đổi.

```java
import java.util.ArrayList;
import java.util.List;

List<String> libraryItems = new ArrayList<>();
libraryItems.add("A");

List<String> domainItems = libraryItems; // Chỉ gán tham chiếu.
libraryItems.add("B");

System.out.println(domainItems); // [A, B]
```

Hàm sử dụng `domainItems` có thể tưởng rằng đầu vào không thay đổi, nhưng mã thư viện ở nơi khác vẫn sửa được danh sách đó.

Một lỗi tương tự với `Date`:

```java
import java.util.Date;

Date fromLibrary = new Date(1_700_000_000_000L);
Date inDomain = fromLibrary; // Cùng đối tượng.

fromLibrary.setTime(0L);
System.out.println(inDomain.getTime()); // 0
```

Nếu một hàm tạo nhãn thời gian đã kiểm chứng dựa vào `inDomain`, giá trị có thể thay đổi mà không có lời gọi nào trực tiếp trên biến miền.

### Ba câu hỏi về quyền sở hữu

Khi nhận một đối tượng từ bên ngoài, hãy hỏi:

1. **Ai còn giữ tham chiếu?** Có phải thư viện, caller, cache hoặc thread khác?
2. **Ai có quyền sửa nó?** Getter có thể trả đối tượng gốc; setter có thể giữ tham chiếu đầu vào.
3. **Giá trị có cần ổn định sau thời điểm chuyển đổi không?** Nếu có, phải tạo snapshot đủ sâu hoặc dùng giao thức sở hữu khác được công bố.

Không có quy tắc Java tự động chuyển giao quyền sở hữu tham chiếu cho bên nhận. `private`, `final` hay `record` chỉ giải quyết một phần vấn đề.

## 5. Ma trận chiến lược sao chép

| Tình huống | Phương án | Điều thực sự được bảo đảm |
| --- | --- | --- |
| Nhận `List<String>`, cần snapshot | `List.copyOf(source)` | Cấu trúc danh sách không sửa được; phần tử String bất biến |
| Nhận `List<MutableLine>` | Chuyển từng bean thành giá trị bất biến, rồi `List.copyOf` | Cả cấu trúc và dữ liệu phần tử được tách khỏi bean nguồn |
| Chỉ cần chặn caller sửa qua một tham chiếu | `Collections.unmodifiableList(source)` | View chặn sửa trực tiếp; **nguồn vẫn có thể sửa** |
| Nhận `Date`, cần thời điểm bất biến | `date.toInstant()` | Giá trị thời điểm bất biến; không chia sẻ Date |
| Gửi thời điểm sang API chỉ nhận `Date` | `Date.from(instant)` | Tạo một Date mới cho phía nhận |
| Nhận mảng byte và cần giữ nội dung | `bytes.clone()` | Bản sao các byte tại thời điểm clone |
| Mảng chứa các đối tượng mutable | Sao chép từng phần tử theo ngữ nghĩa | `clone()` của mảng chỉ sao chép tham chiếu phần tử |
| Dữ liệu graph có chu kỳ hoặc shared identity quan trọng | Mapper có bảng ánh xạ identity hoặc quy trình chuyên biệt | Tránh nhân đôi/mất quan hệ tham chiếu theo yêu cầu miền |
| Đối tượng ORM được quản lý | Ánh xạ thành DTO/giá trị bên trong transaction thích hợp | Không làm lộ entity, proxy và mutable collection ra lõi |

**Không có một hàm `deepCopy` tổng quát đúng cho mọi thư viện.** Với đối tượng miền, tốt nhất thường là **chuyển sang biểu diễn giá trị rõ ràng** và sao chép đúng những thành phần cần sở hữu.

## 6. Ranh giới thời gian: `java.util.Date` và `java.time.Instant`

`Date` là kiểu lịch sử **mutable**: `setTime(long)` thay đổi giá trị. `Instant` thuộc `java.time` (Java 8+) là kiểu giá trị bất biến biểu diễn một thời điểm trên trục thời gian.

```java
import java.time.Instant;
import java.util.Date;

Date mutableDate = new Date(1_700_000_000_000L);
Instant stableInstant = mutableDate.toInstant();

mutableDate.setTime(0L);

System.out.println(stableInstant.toEpochMilli());
// 1700000000000: không thay đổi vì sửa Date.
```

Chiều ngược lại:

```java
Instant createdAt = Instant.parse("2024-01-01T00:00:00Z");

Date forLegacyApi = Date.from(createdAt);
forLegacyApi.setTime(0L);

// createdAt vẫn đại diện cho 2024-01-01T00:00:00Z.
System.out.println(createdAt);
```

### Đừng nhầm `Instant` với múi giờ địa phương

`Instant` biểu diễn thời điểm, **không phải** lịch địa phương có múi giờ. Nếu nghiệp vụ nói “9 giờ sáng tại Hà Nội”, cần quy tắc `ZoneId` và kiểu như `ZonedDateTime` hoặc `LocalDateTime` kèm múi giờ khi chuyển sang thời điểm.

```java
import java.time.*;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate appointmentDate = LocalDate.of(2026, 12, 7);
LocalTime appointmentTime = LocalTime.of(9, 0);

Instant appointment = ZonedDateTime
    .of(appointmentDate, appointmentTime, zone)
    .toInstant();
```

Đây là phép đổi **ngữ nghĩa thời gian**, không chỉ đổi kiểu. Cần thống nhất xem dữ liệu đầu vào là thời điểm tuyệt đối, ngày lịch, hay thời gian địa phương.

### Chú ý độ chính xác

`Date` lưu thời gian với độ phân giải **mili giây**. `Instant` có thể biểu diễn độ chính xác đến nano giây. Khi chuyển `Instant → Date → Instant`, phần nhỏ hơn mili giây có thể bị mất. Không nên hứa vòng chuyển đổi hai chiều **luôn bảo toàn đầy đủ độ chính xác** nếu kiểu thư viện không hỗ trợ.

## 7. Bộ sưu tập: sao chép cấu trúc khác sao chép phần tử

Hai chiến lược sau khác nhau:

```java
import java.util.*;

List<String> source = new ArrayList<>(Arrays.asList("A", "B"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source); // Java 10+

source.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
```

`List.copyOf` tạo một danh sách **không sửa được** và không phụ thuộc vào thay đổi cấu trúc sau đó của `source`. Nhưng **nó không sao chép sâu từng phần tử**. Một số implementation có thể tái sử dụng đối tượng danh sách bất biến có sẵn; không dựa vào danh tính tham chiếu của danh sách kết quả.

### Trường hợp phần tử vẫn mutable

```java
import java.util.*;

class MutableTag {
    String label;
    MutableTag(String label) { this.label = label; }
}

List<MutableTag> sourceTags = new ArrayList<>();
MutableTag shared = new MutableTag("A");
sourceTags.add(shared);

List<MutableTag> tags = List.copyOf(sourceTags);

shared.label = "B";
System.out.println(tags.get(0).label); // B
```

Cấu trúc của `tags` không sửa được, nhưng **nội dung phần tử đã thay đổi**. Nếu muốn snapshot độc lập:

```java
import java.util.*;

List<String> tagLabels = new ArrayList<>();
for (MutableTag tag : sourceTags) {
    tagLabels.add(tag.label);
}

List<String> stableLabels = List.copyOf(tagLabels);
// String là bất biến; tag thay đổi không ảnh hưởng các label đã sao chép.
```

Nếu miền cần đầy đủ đối tượng Tag, tạo một `record Tag(String label)` hoặc kiểu giá trị riêng, **không chỉ trích một trường** nếu cần những trường khác.

### `List.copyOf` và `null`

`List.copyOf` **không chấp nhận phần tử `null`**; nó ném `NullPointerException` nếu danh sách có `null`. Nếu đầu vào cho phép null, hãy thiết kế chính sách rõ: từ chối, loại bỏ, hoặc chuyển thành `Optional`/trạng thái có ý nghĩa. Không tự xóa null nếu nó biểu thị thông tin quan trọng.

Tương tự, `Map.copyOf` và `Set.copyOf` tạo collection không sửa được nhưng không sao chép sâu giá trị hoặc khóa mutable. Khi thay đổi nội dung khóa ảnh hưởng `equals`/`hashCode`, một `Map` có thể ứng xử sai dù bản thân cấu trúc map chặn sửa.

## 8. `record` không tự động tạo bất biến sâu

`record` được chính thức hỗ trợ từ **Java 16**. Nó cung cấp các component field `private final`, constructor, accessor, `equals`/`hashCode`/`toString` theo dữ liệu component. Tuy nhiên, nếu component mutable, đối tượng record vẫn có thể bộc lộ dữ liệu thay đổi:

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeOrder(List<String> items) {}

List<String> mutable = new ArrayList<>();
mutable.add("A");

UnsafeOrder order = new UnsafeOrder(mutable);
mutable.add("B");

System.out.println(order.items()); // [A, B]
order.items().add("C");            // Có thể sửa trực tiếp!
```

Tên `record` và field final không bảo đảm phần tử hoặc collection được bảo vệ.

### Sửa bằng compact canonical constructor

```java
import java.util.List;
import java.util.Objects;

record OrderCodes(List<String> items) {
    OrderCodes {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
    }
}
```

Với record constructor dạng **compact**, Java tự gán giá trị component vào field sau khi thân constructor hoàn thành. Việc gán lại tham số `items` thành snapshot khiến field lưu danh sách không sửa được.

```java
import java.util.ArrayList;
import java.util.List;

List<String> mutable = new ArrayList<>();
mutable.add("A");

OrderCodes safe = new OrderCodes(mutable);
mutable.add("B");

System.out.println(safe.items()); // [A]
// safe.items().add("C"); // UnsupportedOperationException
```

Vì `String` bất biến, mô hình trên ổn theo phạm vi dữ liệu ví dụ. Nếu component chứa `Date` hoặc `MutableTag`, phải sao chép/chuyển đổi các thành phần đó; `List.copyOf` đơn lẻ không đủ.

### Accessor cũng có thể để lộ tham chiếu mutable

```java
import java.util.Date;

record UnsafeTimestamp(Date timestamp) {}

Date date = new Date(1_700_000_000_000L);
UnsafeTimestamp wrapped = new UnsafeTimestamp(date);
wrapped.timestamp().setTime(0L); // Sửa dữ liệu bên trong record.
```

Giải pháp tốt hơn là lưu `Instant`. Nếu bắt buộc lưu `Date`, cần **defensive copy cả khi nhận vào và khi trả ra**, không chỉ một phía.

## 9. Defensive copy ở cả hai chiều cho API bắt buộc dùng `Date`

Khi không thể thay kiểu `Date` trong public API, hãy kiểm soát tham chiếu ở constructor/getter:

```java
import java.util.Date;
import java.util.Objects;

final class SafeLegacyTimestamp {
    private final Date createdAt;

    SafeLegacyTimestamp(Date createdAt) {
        Objects.requireNonNull(createdAt, "createdAt");
        this.createdAt = new Date(createdAt.getTime()); // Sao chép đầu vào.
    }

    Date getCreatedAt() {
        return new Date(createdAt.getTime());           // Sao chép đầu ra.
    }
}
```

Kiểm chứng:

```java
Date source = new Date(1_700_000_000_000L);
SafeLegacyTimestamp value = new SafeLegacyTimestamp(source);

source.setTime(0L); // Không đổi timestamp lưu trong value.

Date leaked = value.getCreatedAt();
leaked.setTime(5L); // Không đổi timestamp lưu trong value.

System.out.println(value.getCreatedAt().getTime());
// 1700000000000
```

Đây là **defensive copy tại hai ranh giới**:

1. **Khi nhận vào:** caller không thể sửa dữ liệu bên trong sau khi tạo.
2. **Khi xuất ra:** caller không được nhận tham chiếu trực tiếp để sửa trạng thái nội bộ.

Dù ví dụ này bảo vệ `Date`, cách tốt hơn cho **mô hình nghiệp vụ mới** thường là sử dụng `Instant` ngay từ đầu rồi chuyển sang `Date` ở adapter cần tương tác với thư viện cũ.

## 10. Ví dụ xuyên suốt: DTO mutable từ thư viện

Giả sử một thư viện hoặc framework nhận đơn hàng dưới dạng JavaBean. Nó dùng `Date` và các danh sách đối tượng có setter, vì vậy các tham chiếu có thể thay đổi.

Để minh họa, ta tự định nghĩa các lớp tương đương API mutable, **không phải một thư viện cụ thể**:

```java
import java.math.BigDecimal;
import java.util.Date;
import java.util.List;

// Bean giả lập thư viện: mutable, getter/setter giữ tham chiếu.
final class LegacyLine {
    private String sku;
    private int quantity;
    private BigDecimal unitPriceVnd;

    LegacyLine() {}

    LegacyLine(String sku, int quantity, BigDecimal unitPriceVnd) {
        this.sku = sku;
        this.quantity = quantity;
        this.unitPriceVnd = unitPriceVnd;
    }

    String getSku() { return sku; }
    int getQuantity() { return quantity; }
    BigDecimal getUnitPriceVnd() { return unitPriceVnd; }

    void setSku(String sku) { this.sku = sku; }
    void setQuantity(int quantity) { this.quantity = quantity; }
    void setUnitPriceVnd(BigDecimal value) { this.unitPriceVnd = value; }
}

final class LegacyOrder {
    private String id;
    private Date createdAt;
    private List<LegacyLine> lines;

    LegacyOrder() {}

    LegacyOrder(String id, Date createdAt, List<LegacyLine> lines) {
        this.id = id;
        this.createdAt = createdAt;
        this.lines = lines;
    }

    String getId() { return id; }
    Date getCreatedAt() { return createdAt; }
    List<LegacyLine> getLines() { return lines; }

    void setId(String id) { this.id = id; }
    void setCreatedAt(Date date) { this.createdAt = date; }
    void setLines(List<LegacyLine> lines) { this.lines = lines; }
}
```

Ở đây getter và setter cố ý **không** sao chép để tái hiện rủi ro tại ranh giới thư viện:

- `legacy.getCreatedAt().setTime(...)` có thể làm đổi thời điểm trong bean.
- `legacy.getLines().clear()` có thể xóa toàn bộ các dòng hàng.
- `legacy.getLines().get(0).setQuantity(...)` có thể sửa số lượng mà không thay list.
- `new LegacyOrder(id, date, lines)` chỉ giữ các tham chiếu được truyền vào.

Không nên đem `LegacyOrder` như vậy đi khắp lõi nghiệp vụ và giả định rằng nó ổn định.

## 11. Thiết kế mô hình bất biến đích

Ta muốn một mô hình theo **giá trị**: ID chuỗi, thời điểm `Instant`, danh sách dòng hàng bất biến, và số tiền `BigDecimal` bất biến.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record OrderLine(String sku, int quantity, BigDecimal unitPriceVnd) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPriceVnd, "unitPriceVnd");

        if (sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPriceVnd.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
    }
}

record OrderSnapshot(String id, Instant createdAt, List<OrderLine> lines) {
    OrderSnapshot {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(createdAt, "createdAt");

        if (id.isBlank()) {
            throw new IllegalArgumentException("Order id must not be blank");
        }

        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));

        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain lines");
        }
    }
}
```

Các component:

- `String` bất biến; `id`/`sku` được kiểm tra không rỗng.
- `Instant` bất biến; biểu diễn thời điểm chứ không giữ Date mutable.
- `BigDecimal` là kiểu bất biến; những phương thức như `add`/`multiply` trả giá trị mới.
- `OrderLine` không chứa object mutable.
- `List.copyOf` ngăn cấu trúc list bị sửa sau khi tạo; các phần tử `OrderLine` cũng bất biến theo thành phần.

**Phạm vi bảo đảm:** Mô hình chỉ bảo đảm những bất biến đã thực sự kiểm tra. Ví dụ `BigDecimal` ở đây không kiểm tra scale/precision của tiền, không kiểm tra hạn mức hóa đơn, và `String.isBlank()` không xác thực toàn bộ quy tắc SKU. Những điều kiện ấy cần được thêm nếu nghiệp vụ yêu cầu.

Các ví dụ dùng `record` và `String.isBlank`, vì vậy cần **Java 16+** cho cách viết này. Trong Java 8, có thể cài tương đương bằng `final class` với field private final và defensive copy tường minh.

## 12. Chuyển từ DTO mutable thành snapshot bất biến

Adapter chuyển **dữ liệu đã đọc từ thư viện** sang giá trị mà lõi ứng dụng sử dụng:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

final class OrderMapper {
    private OrderMapper() {}

    static OrderSnapshot toSnapshot(LegacyOrder source) {
        Objects.requireNonNull(source, "source");

        String id = Objects.requireNonNull(source.getId(), "id");
        Date date = Objects.requireNonNull(source.getCreatedAt(), "createdAt");
        List<LegacyLine> legacyLines =
            Objects.requireNonNull(source.getLines(), "lines");

        Instant createdAt = date.toInstant();
        List<OrderLine> converted = new ArrayList<>(legacyLines.size());

        for (LegacyLine legacyLine : legacyLines) {
            Objects.requireNonNull(legacyLine, "line");
            converted.add(new OrderLine(
                legacyLine.getSku(),
                legacyLine.getQuantity(),
                legacyLine.getUnitPriceVnd()
            ));
        }

        return new OrderSnapshot(id, createdAt, converted);
    }
}
```

Trong đoạn này, các lớp `LegacyOrder`, `LegacyLine`, `OrderLine` và `OrderSnapshot` được định nghĩa ở hai phần trước.

Phân tích các bước:

1. Kiểm tra `source` và các trường cần thiết có khác `null`.
2. Đọc giá trị thời gian từ `Date` và chuyển thành `Instant` **một lần**.
3. Tạo **OrderLine mới cho từng LegacyLine**, chỉ giữ giá trị `String`, `int` và `BigDecimal` bất biến.
4. Tạo `OrderSnapshot`; constructor kiểm tra điều kiện và tạo snapshot `List.copyOf`.
5. Trả dữ liệu miền không chia sẻ `Date`, `LegacyLine` hoặc danh sách mutable với phía thư viện.

### Lưu ý: phương thức chuyển đổi vẫn đọc trạng thái mutable

`toSnapshot(source)` **không phải hàm thuần tuyệt đối** nếu `source` có thể bị thay đổi giữa các lần gọi. Cùng một tham chiếu có thể cho kết quả khác khi trạng thái đối tượng đã đổi.

Nhưng **sau khi nhận `OrderSnapshot`**, các hàm tính toán bên trong có thể coi nó là giá trị ổn định, miễn không đưa thêm phụ thuộc mutable ngoài mô hình.

Sự phân biệt này quan trọng: *chuyển vào lõi bất biến* không tự làm hoạt động đọc dữ liệu ở biên thành thuần. Nó tạo **điểm cắt tác dụng phụ/trạng thái** để phần lõi có thể suy luận rõ hơn.

## 13. Kiểm chứng không rò rỉ từ nguồn vào snapshot

Giả sử đã có adapter `OrderMapper.toSnapshot`.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

LegacyLine line = new LegacyLine(
    "SKU-1", 2, new BigDecimal("125000")
);
Date date = new Date(1_700_000_000_000L);
List<LegacyLine> lines = new ArrayList<>();
lines.add(line);

LegacyOrder legacy = new LegacyOrder("A-001", date, lines);
OrderSnapshot snapshot = OrderMapper.toSnapshot(legacy);

// Sửa cả ba lớp dữ liệu mutable bên nguồn.
date.setTime(0L);
line.setQuantity(99);
lines.clear();

// Snapshot không thay đổi.
System.out.println(snapshot.createdAt().toEpochMilli());
// 1700000000000

System.out.println(snapshot.lines().size()); // 1
System.out.println(snapshot.lines().get(0).quantity()); // 2
```

Các giá trị ban đầu được **đọc và chuyển sang biểu diễn bất biến**, không chỉ giữ một alias đến bean gốc.

Nếu ta chỉ làm:

```java
// Sai về ý nghĩa snapshot:
// List<LegacyLine> snapshotLines = List.copyOf(legacy.getLines());
```

thì danh sách có thể không sửa được, nhưng bản thân `LegacyLine` vẫn là mutable object. Một nơi khác vẫn sửa được số lượng qua tham chiếu đến phần tử.

### Khi có dữ liệu lồng sâu hơn

Nếu `LegacyLine` chứa `List<Discount>`, `Date`, hoặc một địa chỉ mutable, mapper phải **đi sâu đến những thành phần cần ổn định**. Không thể tuyên bố bất biến sâu sau khi chỉ chuyển lớp ngoài cùng.

Đặt câu hỏi cho từng trường: *kiểu này có mutable không; nếu có, liệu còn alias nào ở bên ngoài; và phép chuyển đổi nào giữ đúng ý nghĩa nghiệp vụ?*

## 14. Chiều ngược: chuyển snapshot thành đối tượng thư viện mới

Một thư viện có thể buộc ta gọi API với `LegacyOrder`/`LegacyLine` và `Date`. Lúc đó phải **tạo bản sao mutable mới**, thay vì đưa thẳng đối tượng miền ra ngoài.

Bổ sung phương thức chuyển ngược vào `OrderMapper` hoặc một adapter gần với API thư viện:

```java
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

static LegacyOrder toLegacy(OrderSnapshot source) {
    Objects.requireNonNull(source, "source");

    List<LegacyLine> legacyLines = new ArrayList<>();

    for (OrderLine line : source.lines()) {
        legacyLines.add(new LegacyLine(
            line.sku(),
            line.quantity(),
            line.unitPriceVnd()
        ));
    }

    return new LegacyOrder(
        source.id(),
        Date.from(source.createdAt()),
        legacyLines
    );
}
```

Đoạn `toLegacy` ở trên là **thân phương thức để đặt trong lớp `OrderMapper`**, không phải khai báo top-level method trong Java. Java không hỗ trợ định nghĩa một phương thức `static` độc lập ngoài class (ngoại trừ các ngữ cảnh/cú pháp khác không được minh họa ở đây).

Khi thư viện sửa DTO đã nhận:

```java
OrderSnapshot stable = OrderMapper.toSnapshot(
    new LegacyOrder(
        "A-001",
        new Date(1_700_000_000_000L),
        new ArrayList<>(List.of(
            new LegacyLine("SKU-1", 2, new BigDecimal("125000"))
        ))
    )
);

LegacyOrder outgoing = OrderMapper.toLegacy(stable);

outgoing.getCreatedAt().setTime(0L);
outgoing.getLines().get(0).setQuantity(500);
outgoing.getLines().clear();

// Giá trị bên miền vẫn giữ nguyên:
System.out.println(stable.lines().get(0).quantity()); // 2
System.out.println(stable.lines().size());            // 1
```

Do `Instant`, `String` và `BigDecimal` bất biến, có thể dùng lại những giá trị này ở phía DTO mà không khiến chúng bị thay đổi tại chỗ. Nhưng `Date`, list và các bean phải được tạo mới.

**Mục tiêu là cách ly hai miền quyền sở hữu, không phải cấm hoàn toàn đối tượng mutable.** Phía thư viện vẫn được chỉnh sửa DTO theo hợp đồng của nó; phía lõi giữ dữ liệu ổn định.

## 15. Mapper hai chiều có cần bảo đảm `round-trip`?

Khi có cả hai chiều:

\[
LegacyOrder \xrightarrow{toSnapshot} OrderSnapshot
\xrightarrow{toLegacy} LegacyOrder
\]

ta nên xác định **tính tương đương ngữ nghĩa** mong muốn:

- `OrderSnapshot → LegacyOrder → OrderSnapshot` thường có thể giữ **các trường domain đã định nghĩa**, nếu dữ liệu không vượt độ chính xác/giới hạn phía thư viện.
- `LegacyOrder → OrderSnapshot → LegacyOrder` không nhất thiết cho ra cùng **object identity**, loại implementation collection, thứ tự field ngoài miền, metadata của ORM hoặc các giá trị transient.
- Các trạng thái mutable không hợp lệ trong DTO nên bị từ chối, không cần round-trip thành một DTO lỗi giống hệt ban đầu.

Ví dụ `Instant` có nano giây, `Date` chỉ đến mili giây:

```java
import java.time.Instant;
import java.util.Date;

Instant highPrecision =
    Instant.parse("2026-12-07T00:00:00.123456789Z");

Instant afterRoundTrip = Date.from(highPrecision).toInstant();

// afterRoundTrip có phần mili giây .123;
// nó không giữ .456789 micro/nanosecond còn lại.
```

Vì vậy, một bài kiểm thử round-trip cần nói rõ **những thuộc tính nào được yêu cầu bảo toàn**. Không dùng `equals` hoặc `==` một cách máy móc để khẳng định hai DTO mutable tương đương nếu thư viện không định nghĩa equality theo giá trị.

### Chú ý `BigDecimal.equals`

`BigDecimal("1.0")` và `BigDecimal("1.00")` có thể **so sánh số học bằng nhau** theo `compareTo` nhưng `equals` khác do scale. Nếu miền tiền tệ yêu cầu scale cố định, hãy chuẩn hóa trong hàm tạo hoặc ghi rõ quy tắc so sánh, không để mapper tự làm tròn/đổi scale tùy ý.

## 16. Đặt mapper ở ranh giới kiến trúc

Một sơ đồ phân tầng phù hợp:

```mermaid
flowchart TB
  EXT["Thư viện / DTO / Entity mutable"] --> A["Adapter + validation"]
  A --> CORE["Domain: giá trị bất biến"]
  CORE --> PURE["Pure functions: giá, kiểm tra, tạo lệnh"]
  PURE --> OUT["Adapter chuyển ngược"]
  OUT --> IO["Repository / API / I/O"]
```

**Lõi miền không cần biết**:

- Hibernate proxy đang hoạt động thế nào.
- Jackson cần setter hay constructor nào.
- API cũ đang dùng `Date` thay vì `Instant`.
- Đối tượng thư viện được tạo bằng builder hay JavaBean.
- Thư viện nội bộ thay đổi implementation của `List` hay không.

Mapper chịu trách nhiệm **dịch hợp đồng**. Điều này giúp nâng cấp thư viện mà ít ảnh hưởng lõi, kiểm thử logic nghiệp vụ với dữ liệu bất biến và giảm tình trạng *framework-specific type* tràn qua nhiều module.

### Không đưa tất cả trường của DTO vào miền

DTO thư viện có thể có các trường như `lastModifiedByFramework`, `dirtyFlag`, `sessionId` hoặc metadata phục vụ vận hành. Không phải trường nào cũng thuộc mô hình miền.

Hãy chuyển **những thông tin mà nghiệp vụ cần**. Với thông tin phải bảo toàn khi ghi ngược, cần quyết định lưu riêng, truy vấn lại hoặc dùng một cấu trúc adapter khác; đừng âm thầm làm mất dữ liệu quan trọng chỉ vì snapshot hiện tại không chứa nó.

## 17. ORM/JPA: entity không phải snapshot bất biến

Một entity ORM có thể có:

- Setter được framework hoặc mã ứng dụng gọi.
- Trạng thái gắn với persistence context.
- Collection có hành vi lazy loading.
- Proxy hoặc enhanced class.
- Identity và cơ chế dirty checking theo vòng đời thực thể.

Nếu đưa entity trực tiếp cho các hàm nghiệp vụ thuần, hàm đó có thể **vô tình gây I/O** khi đọc thuộc tính lazy, hoặc nhìn thấy trạng thái thay đổi khi phiên làm việc khác cập nhật.

### Cách tiếp cận thường hữu ích

1. Trong ranh giới truy vấn/transaction thích hợp, tải đúng dữ liệu cần thiết.
2. Ánh xạ từng trường/đối tượng con thành mô hình bất biến.
3. Đóng hoặc kết thúc phạm vi quản lý persistence theo kiến trúc.
4. Truyền **snapshot** cho những bước nghiệp vụ thuần.
5. Khi ghi, tạo **lệnh/cập nhật tường minh**, để repository thực hiện trong transaction của nó.

```text
JPA Entity (managed, mutable)
      |
      | đọc dữ liệu trong transaction phù hợp
      v
OrderSnapshot (detached value, immutable)
      |
      | tính toán và tạo quyết định
      v
UpdateOrderCommand
      |
      | repository thực thi + kiểm tra phiên bản
      v
Database
```

**Không mặc định** một `OrderSnapshot` có thể được đưa ngược vào `EntityManager.merge` như thể nó là entity gốc. `merge`, versioning, optimistic locking và identity thuộc hợp đồng ORM; adapter phải chuyển quyết định miền thành thao tác ghi đúng API.

### Dữ liệu có thể lỗi thời

Snapshot ổn định nghĩa là **không tự thay đổi**, không có nghĩa là dữ liệu đó còn mới so với cơ sở dữ liệu. Khi có nhiều giao dịch, cần cân nhắc version, timestamp, điều kiện cập nhật và retry có kiểm soát để tránh ghi đè thay đổi của người khác.

## 18. Serialization/JSON: deserialize không đồng nghĩa validate

Framework JSON có thể tạo JavaBean với setter hoặc tạo record qua constructor. Nhưng khi nhận dữ liệu từ bên ngoài:

- Có thể thiếu trường, sai kiểu hoặc xuất hiện `null`.
- Dữ liệu chuỗi có thể đúng kiểu nhưng sai nghiệp vụ.
- Số tiền có thể vượt miền hợp lệ.
- Đối tượng lồng nhau có thể không thỏa bất biến.

```java
// Ý tưởng kiến trúc, không phụ thuộc thư viện JSON cụ thể:
// String json -> parseJson -> LegacyOrder -> validate/convert
// -> OrderSnapshot -> domain functions
```

Sự thành công của deserialize chỉ chứng minh **thư viện đã tạo được đối tượng theo quy tắc của nó**, chưa chứng minh dữ liệu đã đúng yêu cầu ứng dụng.

### Khi dùng record trực tiếp cho API JSON

Một số framework có hỗ trợ record và constructor binding, nhưng mức hỗ trợ còn phụ thuộc **phiên bản thư viện, cấu hình module, chính sách null và kiểu trường**. Không nên tuyên bố record nào cũng deserialize được bằng mọi framework.

Ngay cả khi deserialize trực tiếp vào record, hãy đặt kiểm tra trong constructor/factory hoặc một bước validator chuyên biệt; đối tượng bất biến **không tự đồng nghĩa hợp lệ**.

### Không lạm dụng serialization để deep copy

Cách “serialize một đối tượng rồi deserialize lại” có thể tạo bản sao trong một số trường hợp, nhưng:

- Đắt hơn việc ánh xạ các trường cần thiết.
- Phụ thuộc serializer và cấu hình.
- Có thể mất kiểu, identity, trường transient hoặc metadata.
- Có thể gây lỗi khi graph có vòng hoặc chứa dữ liệu không thể serialize.
- Không tự chứng minh đã bảo toàn mọi bất biến nghiệp vụ.

Với mô hình miền, mapper có kiểu rõ ràng thường dễ kiểm soát hơn.

## 19. `byte[]`, `ByteBuffer` và đối tượng có trạng thái

Nhiều API nhị phân dùng các kiểu mutable, cần chiến lược khác với `List<String>`.

### Mảng byte cần defensive copy

```java
import java.util.Arrays;
import java.util.Objects;

final class BinaryValue {
    private final byte[] bytes;

    BinaryValue(byte[] bytes) {
        this.bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }

    int size() {
        return bytes.length;
    }
}
```

`clone()` của `byte[]` sao chép nội dung byte vì phần tử là primitive. Copy ở constructor **và** accessor tránh alias từ hai phía.

```java
byte[] input = {1, 2, 3};
BinaryValue safe = new BinaryValue(input);

input[0] = 9;
byte[] exposed = safe.bytes();
exposed[1] = 8;

System.out.println(Arrays.toString(safe.bytes())); // [1, 2, 3]
```

### `ByteBuffer.asReadOnlyBuffer` chưa chắc cách ly dữ liệu

`ByteBuffer` có vị trí, giới hạn và nội dung có thể sửa. `asReadOnlyBuffer()` tạo một **read-only view** trên dữ liệu nền, không phải bản sao độc lập của các byte. Nếu còn tham chiếu khác tới buffer nền, nội dung quan sát được có thể thay đổi.

Khi cần snapshot, đọc các byte quan trọng sang một `byte[]` riêng, rồi cất bằng lớp như `BinaryValue`. Cần cân nhắc `position`, `limit`, `slice` và kích thước dữ liệu trước khi copy.

Với dữ liệu rất lớn, sao chép toàn bộ có thể quá tốn kém; có thể dùng **quy tắc sở hữu độc quyền**, luồng xử lý theo khối hoặc một cấu trúc bất biến chia sẻ bộ nhớ có hợp đồng rõ. Quan trọng là không coi read-only view đồng nghĩa “không ai sửa dữ liệu được”.

## 20. Bản sao sâu không nhất thiết phải sao chép mọi giá trị

Một cây dữ liệu có thể chứa cả thành phần mutable lẫn immutable:

```text
MutableOrderBean
  ├── String id                  [immutable]
  ├── Date createdAt             [mutable]
  └── List<MutableLine>          [mutable]
       └── MutableLine
            ├── String sku        [immutable]
            ├── int quantity      [primitive]
            └── BigDecimal price  [immutable]
```

Khi chuyển thành `OrderSnapshot`:

- Có thể giữ giá trị `String`.
- Có thể giữ giá trị `BigDecimal`.
- Sao chép/đổi `Date` thành `Instant`.
- Tạo `OrderLine` mới thay vì giữ `MutableLine`.
- Tạo danh sách mới không sửa được.

Đây là **bản sao sâu theo nghĩa miền**: kết quả không chia sẻ **các đối tượng mutable cần cách ly**, không phải tạo bản sao vật lý vô ích của mọi `String` và `BigDecimal`.

### Còn quan hệ identity thì sao?

Với dữ liệu graph, hai node có thể cùng trỏ một đối tượng có identity quan trọng. Copy mỗi nhánh độc lập có thể biến một đối tượng thành hai đối tượng khác nhau, làm mất ràng buộc. Khi identity là một phần của nghiệp vụ, hãy mô hình hóa nó thành **ID bất biến**, hoặc dùng mapper theo graph duy trì bảng identity.

Một mapper đơn giản cho cây dữ liệu không chu kỳ không tự phù hợp với graph ORM phức tạp có vòng.

## 21. Thread safety: bất biến giúp nhưng không “đóng băng” nguồn

Giá trị bất biến có thể thuận lợi cho chia sẻ giữa các thread, vì code không sửa trạng thái sau khi tạo. Tuy nhiên, cần phân biệt hai giai đoạn:

1. **Đọc/sao chép từ nguồn mutable.**
2. **Dùng snapshot bất biến sau khi đã tạo.**

Nếu một thread đang sửa `LegacyOrder` trong lúc thread khác chạy `toSnapshot`, mapper có thể thấy **ID của phiên bản mới, Date của phiên bản cũ và danh sách đã thay một phần**. `List.copyOf` không làm toàn bộ quá trình đọc nhiều trường trở thành thao tác nguyên tử.

### Cần snapshot nhất quán bằng giao thức riêng

Các lựa chọn tùy thiết kế:

- Chỉ đọc và chuyển đổi trong **một thread sở hữu duy nhất**.
- Khóa/synchronize tại ranh giới nếu thư viện cho phép và việc khóa đúng phạm vi.
- Chụp trong **transaction** hoặc dưới cơ chế versioning được hỗ trợ.
- Nhận dữ liệu từ API đã bảo đảm snapshot nhất quán.
- Dùng immutable message thay vì đối tượng chia sẻ mutable giữa các thread.

Sau khi tạo xong snapshot, việc **công bố an toàn** cho thread khác cũng phải tuân theo quy tắc Java Memory Model. Các field final của record hỗ trợ bảo đảm khởi tạo an toàn trong những điều kiện phù hợp, nhưng không bảo vệ các đối tượng mutable bị lọt vào graph; nên giữ thực sự bất biến và tránh rò rỉ `this` trong quá trình xây dựng.

### Tính ổn định không bằng tính cập nhật

Một bản snapshot bất biến có thể hợp lý để tính giá trong một lượt nghiệp vụ, nhưng không phản ánh thay đổi kho hàng hoặc số dư sau khi chụp. Nếu bước tiếp theo dựa trên điều kiện có thể thay đổi, phải kiểm tra lại ở **thời điểm thực thi** thay vì chỉ tin trạng thái cũ.

## 22. Bảo trì: đặt adapter ở đâu và đặt tên thế nào?

Một số tên gợi ý:

- `OrderMapper.toSnapshot(LegacyOrder)`: tạo giá trị miền có thể dùng lâu.
- `OrderMapper.toLegacy(OrderSnapshot)`: tạo DTO mutable mới cho API ngoài.
- `OrderRepository.loadSnapshot(id)`: làm I/O và trả snapshot.
- `OrderCommandMapper.toUpdateCommand(snapshot)`: mô tả cập nhật, không tự ghi dữ liệu.
- `OrderValidator.validate(raw)`: kiểm tra đầu vào, có thể thất bại có cấu trúc.

Tên phải phản ánh **tác dụng thực tế**. Nếu phương thức tên `toImmutable` nhưng chỉ trả `Collections.unmodifiableList(mutableList)`, hợp đồng đang bị đặt sai.

### Đừng giấu I/O trong mapper tưởng như thuần

```java
// Rủi ro: tên không nói có thao tác mạng / database.
// OrderSnapshot toSnapshot(LegacyOrder source) {
//     Customer customer = remoteApi.fetchCustomer(source.getId());
//     ...
// }
```

Một adapter có thể gọi I/O nếu hợp đồng và kiến trúc yêu cầu, nhưng nên **đặt tên, kiểu trả về và vị trí tương ứng với hiệu ứng**. Lõi biến đổi giá trị nên được tách riêng khi có thể để kiểm thử độc lập.

## 23. Chi phí và đánh đổi của chuyển đổi hai chiều

Cách ly bằng snapshot có nhiều lợi ích nhưng cũng có chi phí:

| Lợi ích | Chi phí hoặc giới hạn |
| --- | --- |
| Không rò rỉ thay đổi từ nguồn mutable | Phải cấp phát đối tượng/danh sách mới |
| Hợp đồng miền rõ ràng, dễ kiểm thử | Cần duy trì mapper khi schema đổi |
| Lõi nghiệp vụ ít phụ thuộc framework | Có thêm tầng chuyển đổi và mã hỗ trợ |
| Dễ kiểm soát validation và chuẩn hóa | Dễ nhầm giữa lỗi parse, lỗi nghiệp vụ và lỗi I/O nếu tổ chức kém |
| Dễ dùng dữ liệu ổn định qua nhiều bước | Snapshot có thể lỗi thời so với nguồn |
| Có thể thay DTO khi nâng cấp thư viện | Round-trip không luôn giữ metadata/identity/precision |
| Giảm tình trạng aliasing | Chi phí copy lớn với graph rộng/dữ liệu nhị phân lớn |

### Tránh tối ưu sớm hoặc trừu tượng hóa quá mức

Không cần tạo bản sao sâu 100 MB chỉ để đọc một thuộc tính duy nhất một lần, nếu có thể đọc thuộc tính ấy an toàn trong phạm vi sở hữu được bảo đảm. Tương tự, không cần định nghĩa một framework mapper tổng quát với reflection và hàng chục generic type nếu chỉ có hai DTO.

Trước khi tối ưu, đo:

- Số lần chuyển đổi và kích thước dữ liệu.
- Mức phân bổ bộ nhớ và thời gian GC.
- Chi phí ORM lazy loading so với sao chép trong bộ nhớ.
- Nhu cầu bảo toàn identity, thứ tự, độ chính xác.
- Lỗi thực tế do aliasing và dữ liệu bị sửa ngoài ý muốn.

**Mục tiêu không phải “mọi thứ đều immutable”, mà là ranh giới có thể suy luận và kiểm soát được.**

## 24. Kiểm thử chuyển đổi và các bất biến

Một mapper tốt cần thử theo hai chiều, không chỉ kiểm tra một giá trị trả về ban đầu.

### 24.1. Dữ liệu đúng

- Chuỗi ID, SKU, số lượng, giá trị tiền, thứ tự dòng hàng.
- Thời điểm sau chuyển `Date → Instant`, theo độ chính xác đã công bố.
- Trường hợp một đơn có nhiều dòng và giá trị bằng không hợp lệ.

### 24.2. Dữ liệu sai

- DTO hoặc field bắt buộc bằng `null`.
- Danh sách rỗng, phần tử null.
- Số lượng ≤ 0, giá âm, SKU trắng.
- Dữ liệu thời gian không biểu diễn đúng nghĩa nghiệp vụ.
- Loại lỗi có phản hồi phù hợp nếu ứng dụng dùng `Result` hoặc validation object.

### 24.3. Không alias từ nguồn sang miền

- Sau `toSnapshot`, sửa `Date`, thêm/xóa list, sửa từng `LegacyLine`.
- Snapshot giữ nguyên giá trị ban đầu.
- Không thể gọi `snapshot.lines().add(...)` thành công.

### 24.4. Không alias từ miền sang API ngoài

- Sau `toLegacy`, sửa `Date` và bean/list của DTO xuất ra.
- `OrderSnapshot` ban đầu không đổi.
- Hai lần gọi `toLegacy` tạo các graph mutable độc lập theo hợp đồng đã định nghĩa.

### 24.5. Round-trip theo ngữ nghĩa

Kiểm tra những trường mà miền công bố cần giữ; nếu có ràng buộc mili giây, không đòi giữ nano giây không thể lưu trong `Date`.

### Ví dụ thử bằng JUnit 5

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderMapperTest {
    @Test
    void sourceMutationDoesNotAffectSnapshot() {
        LegacyLine line =
            new LegacyLine("SKU-A", 2, new BigDecimal("15000"));
        Date date = new Date(1_700_000_000_000L);
        List<LegacyLine> rows = new ArrayList<>();
        rows.add(line);

        OrderSnapshot snapshot = OrderMapper.toSnapshot(
            new LegacyOrder("A-001", date, rows)
        );

        line.setQuantity(99);
        date.setTime(0L);
        rows.clear();

        assertEquals(2, snapshot.lines().get(0).quantity());
        assertEquals(1, snapshot.lines().size());
        assertEquals(1_700_000_000_000L,
                     snapshot.createdAt().toEpochMilli());
        assertThrows(UnsupportedOperationException.class,
                     () -> snapshot.lines().clear());
    }

    @Test
    void outboundBeanMutationDoesNotAffectSnapshot() {
        OrderSnapshot snapshot = new OrderSnapshot(
            "A-001",
            java.time.Instant.ofEpochMilli(1_700_000_000_000L),
            List.of(new OrderLine("SKU-A", 2,
                                  new BigDecimal("15000")))
        );

        LegacyOrder bean = OrderMapper.toLegacy(snapshot);
        bean.getCreatedAt().setTime(0L);
        bean.getLines().get(0).setQuantity(99);

        assertEquals(2, snapshot.lines().get(0).quantity());
        assertEquals(1_700_000_000_000L,
                     snapshot.createdAt().toEpochMilli());
    }
}
```

Mẫu JUnit 5 giả định các lớp `LegacyLine`, `LegacyOrder`, `OrderSnapshot` và `OrderMapper` ở trên có mặt trong cùng phạm vi truy cập. Trong dự án thật, hãy đặt lớp/phương thức có visibility phù hợp. Đây là kiểm thử minh họa; bước QA chuyên sâu và kiểm thử tích hợp cần quy trình riêng.

## 25. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `List<Bean> domain = libraryList` | Chia sẻ trực tiếp collection mutable | Tạo danh sách và từng giá trị miền mới |
| `Collections.unmodifiableList(source)` được gọi là “snapshot” | Nguồn vẫn sửa làm view đổi | `List.copyOf` hoặc copy độc lập theo ngữ nghĩa |
| `List.copyOf(beans)` rồi coi toàn bộ bất biến | Phần tử bean vẫn mutable | Chuyển từng bean thành value |
| `record Foo(Date date)` không defensive copy | Date bên trong vẫn sửa được | Lưu `Instant` hoặc copy vào/ra |
| Chỉ copy ở constructor, getter trả thẳng Date | Caller sửa trạng thái nội bộ | Copy cả khi trả ra |
| Chỉ copy ở getter, constructor giữ Date gốc | Caller vẫn sửa từ tham chiếu ban đầu | Copy cả khi nhận vào |
| Dùng `as immutable`/ép kiểu mà không validate | Không bảo đảm dữ liệu hợp lệ | Dùng constructor/factory có kiểm tra |
| Coi Java `final` là đóng băng object | Đối tượng vẫn thay đổi | Phân biệt reference và graph |
| Đổi `Instant → Date` rồi giả định giữ nanosecond | Mất độ chính xác nhỏ hơn ms | Nêu giới hạn round-trip |
| Coi một record tự thread-safe | Graph có thể chứa mutable element | Bất biến sâu + giao thức công bố an toàn |
| Đọc DTO đồng thời với thread đang sửa | Snapshot có thể không nhất quán | Quyền sở hữu/khóa/transaction |
| Đưa JPA entity qua tầng miền | Lazy loading, dirty checking, session coupling | Mapper ở repository boundary |
| Tự serialize-deserialize để copy mọi thứ | Mất metadata, hiệu năng kém | Mapper rõ kiểu và bất biến |
| Đưa DTO mutable gốc vào API và tin bên nhận không sửa | Alias từ phía ngoài | Tạo DTO mới theo hợp đồng |
| Sao chép toàn bộ graph rất lớn không cần thiết | Tốn CPU và bộ nhớ | Chọn phạm vi/kiến trúc ownership phù hợp |
| Coi snapshot “đã kiểm tra” mãi mãi hợp lệ | Dữ liệu ngoài có thể thay đổi | Xác nhận lại điều kiện ở lúc thực thi |

## 26. Checklist thiết kế ranh giới

Khi kết nối mô hình miền bất biến với một thư viện mutable, dùng checklist sau:

1. **Xác định ranh giới:** API nào trả hoặc nhận đối tượng mutable?
2. **Liệt kê các thành phần mutable:** `Date`, list, mảng, bean, buffer, Map, object con.
3. **Đặt hợp đồng quyền sở hữu:** caller hoặc thư viện có còn giữ alias không? có khả năng sửa sau khi gọi không?
4. **Chọn mô hình miền:** kiểu bất biến phù hợp, như `Instant`, record và collection giá trị.
5. **Thiết kế validation:** reject dữ liệu sai trước khi tạo giá trị có bảo đảm.
6. **Thực hiện mapper inbound:** đọc dữ liệu trong phạm vi nhất quán, chuyển từng thành phần mutable thành giá trị.
7. **Thực hiện mapper outbound:** tạo graph mutable mới theo yêu cầu API, không lộ tham chiếu của miền.
8. **Quy định tương đương round-trip:** trường nào, độ chính xác nào, có cần giữ thứ tự/identity không?
9. **Đặt I/O ở ranh giới:** mapper chuyển giá trị không âm thầm gọi mạng nếu không có hợp đồng.
10. **Thử aliasing hai chiều:** sửa đối tượng nguồn/đích rồi xác nhận giá trị miền vẫn ổn định.
11. **Đánh giá concurrency và dữ liệu lỗi thời:** bảo vệ thời điểm chụp và kiểm tra lại điều kiện biến động.
12. **Đo chi phí:** tối ưu theo dữ liệu thực, không mặc định mọi copy luôn rẻ hoặc luôn đắt.

## 27. Bài tập thực hành

### Bài 1 — View hay snapshot?

Cho:

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> a = Collections.unmodifiableList(source);
List<String> b = List.copyOf(source);

source.add("B");
```

`a` và `b` lần lượt chứa gì, giả sử `source` là danh sách bình thường?

**Đáp án:** `a` nhìn thấy `["A", "B"]` vì là view trên nguồn; `b` giữ `["A"]` vì là bản sao cấu trúc không sửa được tại thời điểm tạo. `b` an toàn ở ví dụ vì phần tử `String` bất biến.

### Bài 2 — Record có Date

Tại sao record sau chưa bất biến sâu?

```java
record Event(java.util.Date happenedAt) {}
```

**Đáp án:** Date mutable; caller có thể sửa Date đầu vào hoặc gọi `event.happenedAt().setTime(...)`. Tốt hơn dùng `Instant`. Nếu bắt buộc giữ Date, cần defensive copy ở constructor và accessor.

### Bài 3 — Sao chép list của bean

Có `List<LegacyLine>` và mỗi `LegacyLine` có setter. `List.copyOf(lines)` có đủ để tạo danh sách dòng hàng bất biến không?

**Đáp án:** Không. Nó chỉ bảo vệ cấu trúc list, còn từng bean vẫn mutable. Chuyển mỗi dòng thành `OrderLine` bất biến trước, sau đó tạo list snapshot.

### Bài 4 — Chiều chuyển đổi ngược

Một `OrderSnapshot` đang được dùng bởi nhiều phép tính thuần. API bên ngoài chỉ nhận `LegacyOrder` có `Date` và `ArrayList<LegacyLine>`. Bạn có nên đưa một list gốc của snapshot cho API không?

**Đáp án:** Không. Tạo `LegacyOrder` mới, `Date.from(snapshot.createdAt())`, list mới và các `LegacyLine` mới. API có thể sửa DTO; snapshot miền không đổi.

### Bài 5 — Sao chép byte

Cho `byte[] buffer`. Cách nào giúp ngăn caller thay nội dung đã lưu trong `BinaryValue`?

**Đáp án:** `buffer.clone()` khi nhận vào và trả `bytes.clone()` ở getter. Với mảng primitive, clone sao chép từng byte. Một read-only `ByteBuffer` chỉ là view, không tự độc lập khỏi backing store.

### Bài 6 — Kiểm tra dữ liệu lúc chạy

Thư viện JSON đã tạo được `LegacyOrder`. Có thể kết luận `OrderSnapshot` được tạo ra từ nó chắc chắn hợp lệ không?

**Đáp án:** Không. Deserialize thành công chỉ nói framework tạo được bean. Mapper/factory cần kiểm tra null, số lượng dương, giá không âm, danh sách hợp lệ và các quy tắc miền khác.

### Bài 7 — Snapshot và thread

Thread A đang sửa `LegacyOrder.lines`; thread B gọi `toSnapshot`. `List.copyOf` có khiến toàn bộ snapshot nguyên tử không?

**Đáp án:** Không. Copy list không giải quyết sự không nhất quán giữa các field, phần tử và thời điểm đọc. Cần giao thức ownership, khóa, transaction hoặc nguồn snapshot nhất quán.

### Bài 8 — Độ chính xác thời gian

`Instant` có nano giây khác 0 ở phần nhỏ hơn mili giây. Sau `Date.from(instant).toInstant()`, liệu bằng tuyệt đối thời điểm ban đầu theo `Instant.equals`?

**Đáp án:** Không nhất thiết. `Date` chỉ giữ mili giây, nên phần độ chính xác nhỏ hơn mili giây bị mất. Cần quy định round-trip chấp nhận độ chính xác nào.

### Bài 9 — Entity và thông tin phiên bản

Bạn chuyển JPA entity thành giá trị bất biến, tính toán, rồi muốn ghi ngược nhiều phút sau. Vì sao phải cân nhắc version hoặc optimistic locking?

**Đáp án:** Snapshot không thay đổi nhưng dữ liệu DB có thể đã đổi. Ghi không kiểm tra version có thể ghi đè thay đổi của giao dịch khác. Repository/transaction cần kiểm tra tính hợp lệ ở thời điểm ghi.

### Bài 10 — Chọn mức trừu tượng hợp lý

Một hàm chỉ cần đọc một trường `String` từ một DTO thuộc quyền sở hữu độc quyền trong một đoạn mã đồng bộ ngắn. Có phải luôn tạo deep copy toàn bộ object graph trước khi đọc?

**Gợi ý đáp án:** Không. Nếu hợp đồng ownership bảo đảm không có sửa đồng thời và chỉ cần giá trị bất biến `String`, có thể đọc trực tiếp trong phạm vi phù hợp. Tạo snapshot đầy đủ khi cần bảo toàn nhiều trường qua nhiều bước, chia sẻ giữa thành phần, hoặc cần cô lập mutation.

## 28. Tổng kết

**Chuyển đổi giữa mô hình bất biến và đối tượng thư viện có thể thay đổi** là bài toán về **quyền sở hữu và ngữ nghĩa của dữ liệu**, không chỉ là đổi tên lớp. Ở chiều vào, hãy chụp snapshot và chuyển những thành phần mutable sang giá trị ổn định. Ở chiều ra, hãy tạo DTO/bean mutable mới để thư viện có thể làm việc theo hợp đồng riêng mà không sửa dữ liệu của lõi.

`final`, `record` và `Collections.unmodifiableList` không tự bảo đảm bất biến sâu; `List.copyOf` chỉ chụp cấu trúc, không sao chép sâu phần tử. `Date ↔ Instant` thể hiện cả lợi ích bất biến lẫn giới hạn độ chính xác. Với ORM, buffer, mảng và dữ liệu đồng thời, cần xem thêm vòng đời, consistency, identity và chi phí sao chép.

Trong thiết kế theo phong cách hàm, các adapter chuyển đổi được đặt tại **ranh giới hiệu ứng** để lõi nghiệp vụ có thể dùng những hàm biến đổi rõ ràng, ít phụ thuộc framework và dễ kiểm thử. **Mục tiêu là dữ liệu có thể tin cậy và dự đoán được sau khi qua ranh giới, không phải sao chép càng nhiều càng tốt.**
