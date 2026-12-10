# Sử dụng record trong Java và những giới hạn về tính bất biến sâu

Trong Clean Architecture, **Value Object (đối tượng giá trị)** mô tả một khái niệm nghiệp vụ được nhận diện bằng **giá trị và quy tắc của nó**, thay vì một danh tính riêng phải theo dõi qua nhiều lần thay đổi. Ví dụ, hai số tiền có cùng số đơn vị nhỏ nhất và cùng loại tiền có thể được xem là bằng nhau; không cần hỏi chúng được tạo từ hai object Java nào.

Từ Java 16, **`record`** là một cách ngắn gọn để diễn đạt kiểu dữ liệu có các thành phần cố định (*record components*), constructor, accessor và phương thức `equals()`/`hashCode()`/`toString()` được sinh theo cấu trúc. Tuy nhiên, **record không tự bảo đảm bất biến sâu** (*deep immutability*). Nếu một component chứa `List`, mảng hoặc đối tượng có thể thay đổi, giá trị quan sát được của record vẫn có thể biến đổi sau khi được tạo.

Đây là khác biệt rất quan trọng khi thiết kế domain entity, value object, use case và boundary: một value object tưởng như bất biến nhưng bị đổi nội dung bên trong có thể làm sai kết quả kiểm thử, bộ nhớ đệm, khóa trong `HashMap` hoặc các bất biến nghiệp vụ. Bài học này dùng **Java 17** làm mốc ví dụ (record đã là tính năng chính thức từ Java 16) và minh họa cách xây value object tin cậy trong lõi Clean Architecture, không phụ thuộc ORM, UI hoặc framework.

## 1. Record cung cấp những gì?

Ví dụ đơn giản nhất là một cặp tọa độ:

```java
// domain/Coordinate.java
public record Coordinate(int latitudeMicro, int longitudeMicro) {
}
```

Java cung cấp cho record này, về mặt hành vi công khai:

- Constructor chuẩn (*canonical constructor*) nhận `latitudeMicro` và `longitudeMicro`.
- Accessor `latitudeMicro()`, `longitudeMicro()`.
- `equals(Object)` và `hashCode()` dựa trên các thành phần của record.
- `toString()` thể hiện tên record và giá trị các component.
- Các trường lưu component là **`private final`**; bản thân lớp record cũng là **`final`**, không thể được kế thừa.

Điều đó giúp mô hình có ít mã lặp, nhưng không thay thế việc xác định **ý nghĩa, phạm vi hợp lệ, cách so sánh và tính bất biến của toàn bộ dữ liệu**.

```java
var a = new Coordinate(106700000, 10700000);
var b = new Coordinate(106700000, 10700000);

System.out.println(a.equals(b)); // true: so sánh theo component
System.out.println(a == b);      // false: hai object khác nhau
```

**Record không đồng nghĩa với value object:** một record có thể chỉ là DTO của API, hoặc chứa dữ liệu hoàn toàn không có quy tắc nghiệp vụ. Ngược lại, một value object miền có thể được viết bằng class thông thường nếu cần logic bất biến/phòng vệ phức tạp, kiểm soát trình bày dữ liệu hoặc tương thích với ràng buộc kỹ thuật.

### Record và entity miền

| Khía cạnh | Value object dùng record | Domain entity |
| --- | --- | --- |
| Cách nhận diện | Theo giá trị và ý nghĩa của các thành phần | Theo identity ổn định trong ngữ cảnh nghiệp vụ |
| Tính thay đổi | Thường bất biến; muốn đổi thì tạo giá trị mới | Có thể chuyển trạng thái nhưng vẫn là cùng entity |
| Equality | Thường so sánh thành phần sau chuẩn hóa | Thường so sánh identity phù hợp |
| Ví dụ | `Money`, `DateRange`, `EmailAddress`, `Quantity` | `Order`, `Enrollment`, `Customer` |
| Vị trí | Lõi domain khi mang ý nghĩa nghiệp vụ; có thể xuất hiện dưới dạng DTO ở boundary | Lõi domain khi chứa identity và hành vi |
| Framework | Không cần import ORM/HTTP ở lõi | Cũng không cần import ORM/HTTP ở lõi |

Không nên chọn record chỉ vì “có nhiều field”; hãy xem **các field có thực sự tạo nên một giá trị, có bất biến nghiệp vụ và có thể so sánh một cách ổn định không**.

## 2. Bất biến nông và bất biến sâu

**Bất biến nông** (*shallow immutability*) có nghĩa các trường tham chiếu của object không thể được gán lại sau khi khởi tạo. **Bất biến sâu** (*deep immutability*) đòi hỏi các trạng thái quan sát được có thể truy cập từ object cũng không bị thay đổi qua các tham chiếu bên ngoài trong vòng đời của giá trị.

Ví dụ, trường `final List<String> names` không thể trỏ sang một `List` khác, nhưng danh sách hiện tại vẫn có thể `add()` hoặc `clear()` nếu là danh sách mutable. Mảng cũng tương tự: `final byte[] data` không thể trỏ sang mảng khác, nhưng phần tử `data[0]` vẫn thay đổi được.

```mermaid
flowchart LR
    subgraph Outside["Mã gọi bên ngoài"]
      Source["ArrayList có thể sửa"]
      Caller["Tham chiếu của người gọi"]
    end
    subgraph Record["Record đã tạo"]
      Field["final List field"]
    end
    Source -->|"Được truyền vào constructor"| Field
    Caller -->|"Có thể giữ tham chiếu tới"| Source
    Field -->|"Cùng một đối tượng List"| Source
```

Đường tham chiếu tới `List` có thể cố định, trong khi **nội dung danh sách không cố định**. Sơ đồ thể hiện vấn đề aliasing (nhiều bên cùng tham chiếu một object có thể thay đổi), không phải hướng phụ thuộc giữa các tầng kiến trúc.

### Ví dụ lỗi: final nhưng vẫn bị thay đổi

```java
import java.util.List;

public record UnsafeOrderLines(List<String> skus) {
}
```

```java
import java.util.ArrayList;
import java.util.List;

var input = new ArrayList<>(List.of("SKU-1"));
var value = new UnsafeOrderLines(input);

input.add("SKU-2");        // thay đổi qua tham chiếu đầu vào
value.skus().clear();      // thay đổi qua accessor
System.out.println(value); // UnsafeOrderLines[skus=[]]
```

Không có lệnh nào gán lại trường `skus`, nhưng nội dung bên trong record đã thay đổi. Nếu đối tượng này được dùng làm khóa của `HashMap`, `hashCode()` (do record sinh và do `List.hashCode()` tính theo phần tử) có thể thay đổi sau khi chèn, khiến việc tra cứu khóa không còn đáng tin cậy.

**Kết luận:** `record` + `final` chỉ là **một phần** của thiết kế bất biến. Cần đánh giá tất cả component và các object có thể truy cập từ chúng.

## 3. Thiết kế value object bằng record và quy tắc nghiệp vụ

Record phát huy tác dụng tốt khi các component là kiểu bất biến, việc so sánh theo giá trị có ý nghĩa và constructor giữ được invariant.

Ví dụ tiền tệ: dùng `long minorUnits` biểu diễn **đơn vị nhỏ nhất theo loại tiền** (ví dụ 100 cent cho 1 USD, trong khi VND không có phần thập phân thông dụng). Số nguyên tránh một số lỗi biểu diễn của `double`. Trong hệ thống thật vẫn cần kiểm tra đơn vị tiền tệ và giới hạn số tiền theo từng nghiệp vụ.

```java
// domain/Money.java
import java.util.Currency;
import java.util.Objects;

public record Money(long minorUnits, Currency currency) {
    public Money {
        Objects.requireNonNull(currency, "currency");
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
        return new Money(
            Math.addExact(minorUnits, other.minorUnits()),
            currency
        );
    }
}
```

```java
var usd = java.util.Currency.getInstance("USD");
var oneDollar = new Money(100L, usd);
var sameValue = new Money(100L, usd);

System.out.println(oneDollar.equals(sameValue)); // true
System.out.println(oneDollar.add(sameValue));    // Money[minorUnits=200, ...]
```

Điều cần chú ý:

1. `Currency` và các giá trị kiểu số nguyên ở đây phù hợp với cách tạo giá trị ổn định; record không chứa component mutable.
2. Compact canonical constructor `public Money { ... }` chạy trước khi các component được tự động gán vào trường. Đây là nơi kiểm tra hoặc chuẩn hóa tham số.
3. `add()` trả về một `Money` **mới**, không sửa `this`.
4. `Math.addExact()` phát hiện tràn `long` thay vì âm thầm cuộn số.
5. Nếu nghiệp vụ chỉ cho phép số tiền không âm, nên tạo kiểu/điều kiện riêng như `ChargeAmount` hoặc bổ sung invariant theo phạm vi; không nên cấm giá trị âm một cách tùy tiện nếu miền có hoàn tiền hay bút toán đảo.

### Equality phải phù hợp với ý nghĩa nghiệp vụ

Với Java `BigDecimal`, `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` là **false**, dù `compareTo()` trả 0. Vì vậy record có component `BigDecimal` sẽ dùng đúng ngữ nghĩa `BigDecimal.equals()`, bao gồm cả *scale*.

```java
import java.math.BigDecimal;

record DecimalAmount(BigDecimal amount) {
}

var x = new DecimalAmount(new BigDecimal("1.0"));
var y = new DecimalAmount(new BigDecimal("1.00"));

System.out.println(x.equals(y)); // false
```

Nếu nghiệp vụ coi hai số này là một giá trị, có thể:

- Chuẩn hóa `BigDecimal` về một scale cố định trong constructor (với chính sách làm tròn/kiểm tra độ chính xác được xác nhận), **hoặc**
- Dùng mô hình tiền theo số đơn vị nhỏ nhất như `Money` khi thích hợp.

Không tùy tiện override `equals()` bằng `compareTo() == 0` rồi quên `hashCode()`. **Hai giá trị bằng nhau bắt buộc phải có hash code bằng nhau**, và cách chuẩn hóa phải thống nhất với phép tính, serialization và giới hạn tiền tệ. Nếu loại tiền có số chữ số thập phân khác nhau, một scale cố định cho mọi đồng tiền là giả định không đúng.

## 4. Mảng: vấn đề kép về bất biến và equality

Mảng Java là mutable. Record có component mảng không tự sao chép mảng khi tạo, và accessor mặc định trả lại **cùng tham chiếu**.

```java
public record UnsafeBytes(byte[] bytes) {
}
```

```java
byte[] source = {1, 2, 3};
var value = new UnsafeBytes(source);
source[0] = 9;            // value.bytes()[0] cũng thành 9
value.bytes()[1] = 8;    // mutation qua accessor

var a = new UnsafeBytes(new byte[]{1, 2, 3});
var b = new UnsafeBytes(new byte[]{1, 2, 3});
System.out.println(a.equals(b)); // false
```

**Lỗi thứ hai:** `equals()`/`hashCode()` mặc định của record dùng cách so sánh component; với mảng, đó là **so sánh tham chiếu**, không tự đi qua các phần tử. Vì thế hai mảng khác nhau có byte giống nhau vẫn không bằng nhau theo record mặc định.

### Giải pháp khi bắt buộc giữ một mảng

```java
// domain/ByteSequence.java
import java.util.Arrays;
import java.util.Objects;

public record ByteSequence(byte[] bytes) {
    public ByteSequence {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ByteSequence value
            && Arrays.equals(bytes, value.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }

    @Override
    public String toString() {
        return "ByteSequence[length=" + bytes.length + "]";
    }
}
```

Ở đây:

- **Copy-in:** constructor `clone()` mảng, loại bỏ aliasing từ bên truyền vào.
- **Copy-out:** accessor trả bản sao, ngăn bên gọi sửa mảng lưu bên trong.
- **Value equality:** `Arrays.equals()` và `Arrays.hashCode()` tương ứng thay vì equality theo tham chiếu.
- **Biểu diễn có kiểm soát:** tránh in toàn bộ nội dung byte ra log. Với dữ liệu nhạy cảm như secret/token, cần cân nhắc thêm việc xử lý bộ nhớ và so sánh an toàn về thời gian; ví dụ này **không tự trở thành thiết kế bảo mật cho secret**.

Nếu lưu mảng đa chiều, `clone()` chỉ sao chép **mảng ngoài cùng**, còn các mảng con vẫn được chia sẻ. Cần sao chép theo từng tầng (hoặc chuyển về một kiểu bất biến khác) và dùng cơ chế so sánh sâu tương ứng. Không có câu lệnh `clone()` tổng quát nào tự làm bất biến cả đồ thị object.

**Lưu ý hiệu năng:** mỗi lần gọi `bytes()` sẽ tạo mảng mới. Với dữ liệu nhị phân lớn, cần cân nhắc API truy cập có kiểm soát, container bất biến chuyên dụng hoặc một mô hình khác. Đừng bỏ copy-out chỉ để tối ưu trước khi định rõ yêu cầu correctness.

## 5. Collection: `List.copyOf()` giúp gì và không giúp gì?

Kể từ Java 10, `List.copyOf(collection)` tạo danh sách **không hỗ trợ sửa đổi cấu trúc** và tách nội dung tại thời điểm tạo khỏi danh sách mutable ban đầu. Đây thường là lựa chọn tốt cho record chứa `List` **của các phần tử đã bất biến**.

### 5.1. Sao chép phòng vệ trong canonical constructor

```java
// domain/OrderLine.java
import java.util.Objects;

public record OrderLine(String sku, int quantity) {
    public OrderLine {
        sku = Objects.requireNonNull(sku, "sku").strip();
        if (sku.isEmpty()) {
            throw new IllegalArgumentException("SKU_REQUIRED");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("QUANTITY_MUST_BE_POSITIVE");
        }
    }
}
```

```java
// domain/OrderLines.java
import java.util.List;
import java.util.Objects;

public record OrderLines(List<OrderLine> lines) {
    public OrderLines {
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("ORDER_LINES_REQUIRED");
        }
    }
}
```

Kết quả:

```java
import java.util.ArrayList;
import java.util.List;

var input = new ArrayList<>(List.of(new OrderLine("A-1", 2)));
var orderLines = new OrderLines(input);

input.clear();              // không làm thay đổi orderLines
System.out.println(orderLines.lines().size()); // 1
// orderLines.lines().add(new OrderLine("B-2", 1));
// -> UnsupportedOperationException
```

Trong ví dụ này **không cần tự tạo accessor `lines()`** vì danh sách đã được sao chép thành một danh sách không sửa được, và mỗi phần tử là một record chứa `String` và `int` (đều phù hợp với bất biến). Khi muốn thêm mặt hàng, hãy tạo **OrderLines mới** thay vì sửa danh sách cũ.

`List.copyOf()` từ chối phần tử `null`; các yêu cầu bổ sung như danh sách không rỗng, không lặp SKU hoặc tổng số lượng trong giới hạn phải được kiểm tra rõ trong constructor/use case nếu là chính sách của miền.

### 5.2. Không nhầm bản sao với view không sửa được

`Collections.unmodifiableList(source)` trả một **view không cho sửa qua chính view**, nhưng nếu `source` vẫn mutable, những thay đổi ở `source` sẽ hiện ra trong view.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

var source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("B");
System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
```

Bởi vậy, chỉ gói danh sách bằng một unmodifiable view **không loại bỏ aliasing đầu vào**. `List.copyOf()` là giải pháp dễ đọc cho ảnh chụp danh sách tại thời điểm tạo, với lưu ý về độ sâu tiếp theo.

### 5.3. `List.copyOf()` chỉ sao chép collection, không sao chép từng phần tử

```java
import java.util.List;

final class MutableDiscount {
    private int percent;

    MutableDiscount(int percent) {
        this.percent = percent;
    }

    int percent() {
        return percent;
    }

    void setPercent(int newPercent) {
        this.percent = newPercent;
    }
}

record UnsafeDiscountRules(List<MutableDiscount> discounts) {
    public UnsafeDiscountRules {
        discounts = List.copyOf(discounts);
    }
}
```

```java
var discount = new MutableDiscount(5);
var rules = new UnsafeDiscountRules(List.of(discount));

discount.setPercent(40);
System.out.println(rules.discounts().get(0).percent()); // 40
```

Danh sách không cho thêm/xóa phần tử, nhưng **phần tử MutableDiscount vẫn mutable**. Đây không phải bất biến sâu. `Set.copyOf()` và `Map.copyOf()` có giới hạn tương tự với phần tử, khóa và giá trị mà chúng tham chiếu.

Hướng xử lý thường rõ ràng nhất là **đổi phần tử sang value object bất biến**:

```java
public record DiscountPercent(int value) {
    public DiscountPercent {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("INVALID_DISCOUNT_PERCENT");
        }
    }
}
```

Sau đó dùng `List<DiscountPercent>` và `List.copyOf()`. Nếu bắt buộc nhận lớp mutable từ API cũ, mapper tại boundary có thể chuyển từng phần tử thành `DiscountPercent` **mới** rồi tạo danh sách không sửa được.

### 5.4. Danh sách lồng nhau cần sao chép từng cấp

Ví dụ lịch học dùng danh sách các buổi, trong mỗi buổi là danh sách mã học phần:

```java
// domain/StudyPlan.java
import java.util.List;
import java.util.Objects;

public record StudyPlan(List<List<String>> sessions) {
    public StudyPlan {
        Objects.requireNonNull(sessions, "sessions");
        sessions = sessions.stream()
            .map(session -> List.copyOf(session))
            .toList();
    }
}
```

`Stream.toList()` (Java 16+) tạo danh sách không sửa được ở lớp ngoài; `List.copyOf(session)` tạo danh sách không sửa được ở lớp trong. Cả hai cấp đều được tách khỏi những danh sách mutable đầu vào; thành phần lá là `String` bất biến.

```java
import java.util.ArrayList;
import java.util.List;

var session = new ArrayList<>(List.of("JAVA"));
var all = new ArrayList<List<String>>();
all.add(session);

var plan = new StudyPlan(all);
session.add("SQL");           // không thay đổi plan
all.clear();                 // không thay đổi plan
System.out.println(plan.sessions()); // [[JAVA]]
```

Việc này hiệu quả **vì biết trước hình dạng dữ liệu** và vì `String` bất biến. Với `List<Map<String, MutableThing>>`, phải tiếp tục phân tích/mapping các phần tử trong map. “Copy tất cả” mà không định nghĩa ranh giới object graph dễ tốn tài nguyên và có thể sai với graph có vòng tham chiếu.

## 6. Tính bất biến quan sát được và aliasing qua các kiểu khác

Không chỉ `List` và mảng mới có rủi ro. Cần kiểm tra mọi component mà code khác có thể giữ/thay đổi.

| Component | Khả năng bất biến | Cách xử lý điển hình |
| --- | --- | --- |
| `String`, primitive, enum, `UUID` | Bất biến theo ý nghĩa thông thường | Dùng trực tiếp, vẫn kiểm tra miền giá trị |
| `BigDecimal`, `BigInteger`, `LocalDate`, `Instant` | Bất biến | Có thể dùng trực tiếp; kiểm tra scale, timezone/ý nghĩa nghiệp vụ nếu liên quan |
| `java.util.Currency` | Dữ liệu tiền tệ bất biến | Dùng trực tiếp, cần xác định quy tắc đơn vị nhỏ nhất |
| `java.util.Date`, `Calendar` | Mutable | Ưu tiên `java.time`; nếu phải dùng thì copy-in và copy-out |
| `byte[]`, `int[]`, mảng object | Mutable | Clone/copy từng cấp; xử lý equality/hashCode |
| `ArrayList`, `HashMap`, `HashSet` | Mutable | Tạo snapshot không sửa được, kiểm tra cả element/key/value |
| `List.copyOf()` của các element mutable | Danh sách không sửa được nhưng element mutable | Chuyển element sang kiểu bất biến hoặc sao chép dữ liệu cần thiết |
| `StringBuilder`, `AtomicInteger`, `AtomicReference` | Mutable | Không đặt trực tiếp vào value object nếu cần tính bất biến sâu |
| Record chứa một component mutable | **Không tự trở thành bất biến sâu** | Xử lý component và ranh giới aliasing như với class thường |

### Date: ví dụ về copy-in và copy-out

Nếu một API cũ chỉ nhận `Date`, có thể bọc lại:

```java
import java.util.Date;
import java.util.Objects;

public record LegacyTimestamp(Date value) {
    public LegacyTimestamp {
        value = new Date(
            Objects.requireNonNull(value, "value").getTime()
        );
    }

    @Override
    public Date value() {
        return new Date(value.getTime());
    }
}
```

Nhưng với miền mới, `Instant` hay `LocalDate` thường đơn giản hơn vì bản thân chúng là các loại bất biến. Chọn kiểu nào phải khớp ý nghĩa: **ngày sinh** thường không cần timezone như một thời điểm tuyệt đối, còn **thời điểm giao dịch** cần mô hình khác.

### Bất biến sâu không có nghĩa không chứa bất cứ tham chiếu nào

Một record có thể chứa `List<Money>` và vẫn được coi là bất biến sâu đối với dữ liệu quan sát được nếu:

1. Danh sách được snapshot khi tạo.
2. Accessor không lộ đường sửa danh sách.
3. Các `Money` bên trong bất biến.
4. Không có đường vòng khác (callback, view, static mutable state, object phụ thuộc khác) cho phép thay đổi giá trị đã chứa.

Điều cần bảo vệ là **ý nghĩa giá trị quan sát được không tự đổi theo thời gian**. Có dữ liệu mutable làm cache nội bộ, đồng bộ hay lazy calculation có thể hợp lệ trong một class được thiết kế tinh vi, nhưng thường làm tăng độ phức tạp và không phù hợp với record dùng làm value object đơn giản.

## 7. Canonical constructor và quy tắc chuẩn hóa

Record cho phép **compact canonical constructor** để đặt invariant vào đúng một điểm tạo giá trị:

```java
// domain/EmailAddress.java
import java.util.Locale;
import java.util.Objects;

public record EmailAddress(String value) {
    public EmailAddress {
        value = Objects.requireNonNull(value, "value").strip();
        if (value.isBlank()) {
            throw new IllegalArgumentException("EMAIL_REQUIRED");
        }
        // Chỉ minh họa canonicalization theo quy tắc riêng của hệ thống.
        // Không tự mặc định lower-case toàn bộ email nếu chưa chốt policy.
    }
}
```

Đoạn mã trên **chỉ kiểm tra không rỗng**, không phải bộ kiểm tra chuẩn địa chỉ email thực tế. Việc chuẩn hóa chữ hoa/chữ thường, Unicode, khoảng trắng, số điện thoại, mã bưu chính hay tiền tệ cần dựa trên **quy tắc nghiệp vụ và hợp đồng tích hợp**, không phải tối ưu kỹ thuật tùy ý.

### Những yêu cầu cần quyết định trước khi viết constructor

| Vấn đề | Câu hỏi nghiệp vụ |
| --- | --- |
| Chuẩn hóa | “A-01” và “a-01” có cùng mã hàng không? |
| Null | Giá trị có thể thiếu hay phải có loại “chưa xác định” riêng? |
| Khoảng giá trị | Số lượng là số dương, không âm hay có thể âm để trả hàng? |
| Độ chính xác | Tiền làm tròn khi nào, theo quy tắc nào và cho đồng tiền nào? |
| Thứ tự | Hai danh sách có cùng phần tử nhưng khác thứ tự có là cùng value object không? |
| Trùng lặp | `Set` có làm mất thông tin số lần xuất hiện/ưu tiên không? |
| Trạng thái lỗi | Constructor ném exception, hay use case cần trả tập lỗi có cấu trúc? |

Record sinh `equals()` dựa trên các component thực sự được lưu. Nếu muốn equality dựa trên **giá trị đã chuẩn hóa**, phải bảo đảm chuẩn hóa trước khi trường được gán; nếu cần equality tùy biến phức tạp, hãy cân nhắc class được thiết kế rõ ràng thay vì cưỡng ép record.

### Một record được khởi tạo lại chứ không sửa tại chỗ

```java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("POSITIVE_QUANTITY_REQUIRED");
        }
    }

    public Quantity plus(int delta) {
        return new Quantity(Math.addExact(value, delta));
    }
}
```

Nếu `plus()` tạo ra số không hợp lệ, constructor mới sẽ từ chối. Người gọi nhận **Quantity mới**; giá trị trước đó không đổi. Điều này phù hợp với việc value object bảo vệ chính sách ở lõi, còn entity có thể giữ một tham chiếu `Quantity` mới khi nghiệp vụ thay đổi số lượng.

## 8. Value object trong các tầng Clean Architecture

Value object của domain nên mô tả **ý nghĩa nghiệp vụ**, không mô tả dạng lưu trữ hay framework. Ví dụ:

- `Money`, `Quantity`, `OrderLines` thuộc domain khi chúng chứa quy tắc giá trị.
- `PlaceOrder` là use case điều phối entity, value object và output port.
- `OrderRepository` là output port do phía application/domain phù hợp sở hữu.
- `SqlOrderRepository` là adapter ánh xạ giá trị ra SQL/ORM.
- HTTP adapter chuyển JSON thành dữ liệu đầu vào; composition root tạo adapter và inject vào use case.

```mermaid
flowchart LR
    Http["HTTP adapter"] --> UseCase["PlaceOrder use case"]
    UseCase --> Entity["Order entity"]
    Entity --> Money["Money / Quantity (records)"]
    UseCase --> Port["OrderRepository port"]
    Sql["SQL / ORM adapter"] --> Port
    Sql --> Entity
    Sql --> Money
    Root["Composition root"] --> Http
    Root --> UseCase
    Root --> Sql
```

**Mũi tên biểu thị phụ thuộc mã nguồn.** Record là giá trị thuộc tầng domain không phải vì cú pháp record, mà vì **nghĩa và quy tắc** của nó không phụ thuộc SQL, HTTP hoặc framework. Khi chạy, use case có thể gọi adapter SQL qua port; nhưng mã nguồn use case vẫn chỉ phụ thuộc hợp đồng và lõi.

### 8.1. Ví dụ boundary với value object

Giả sử API nhận một đơn hàng cùng số lượng và tiền. HTTP adapter có thể đọc JSON và chuyển thành `Quantity`, `Money` tại boundary phù hợp; domain và use case không cần biết `HttpServletRequest` hoặc annotation đặc thù của thư viện serialization.

```java
// application/ports/OrderRepository.java
package application.ports;

import domain.Order;

public interface OrderRepository {
    void save(Order order);
}
```

```java
// domain/Order.java (minh họa rút gọn)
package domain;

import java.util.Objects;
import java.util.UUID;

public final class Order {
    private final UUID id;
    private final Money total;

    public Order(UUID id, Money total) {
        this.id = Objects.requireNonNull(id, "id");
        this.total = Objects.requireNonNull(total, "total");
    }

    public UUID id() { return id; }
    public Money total() { return total; }
}
```

```java
// application/PlaceOrder.java
package application;

import application.ports.OrderRepository;
import domain.Money;
import domain.Order;
import java.util.Objects;
import java.util.UUID;

public final class PlaceOrder {
    private final OrderRepository orders;

    public PlaceOrder(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public UUID execute(UUID orderId, Money total) {
        var order = new Order(orderId, total);
        orders.save(order);
        return order.id();
    }
}
```

Đoạn minh họa chỉ cho thấy **hướng phụ thuộc và việc đi qua boundary**. Một nghiệp vụ đặt hàng thật phải tính tổng từ dòng hàng, áp chính sách giá, quản lý transaction, quyền thao tác và kiểm soát tính nhất quán; không nên tin vào một số tiền do client tự gửi mà không kiểm tra. Adapter SQL ánh xạ `Money.minorUnits()` và `Money.currency()` sang cột phù hợp, còn composition root nối `OrderRepository` implementation thật vào `PlaceOrder`.

### 8.2. Record có nên được dùng trực tiếp làm ORM entity?

Trong JPA truyền thống, entity thường phải đáp ứng các yêu cầu như **class không phải final và có no-arg constructor với mức truy cập phù hợp**. Record là `final`, không có no-arg constructor mặc định cho mọi component, nên **không phải lựa chọn thông thường để làm JPA-managed entity**. Một số framework/phiên bản có thể hỗ trợ record làm **projection, DTO hoặc embeddable** theo quy tắc riêng; không đồng nghĩa mọi record đều có thể thay entity JPA.

Hướng đơn giản để giữ Dependency Rule:

```text
HTTP JSON
    ↓ input adapter
PlaceOrder (use case) → Money / Order (domain)
    ↓ OrderRepository port
SqlOrderRepository (adapter)
    ↓ mapper
JPA entity / SQL row / database
```

**Không đưa annotation ORM vào `Money` chỉ để SQL dễ lưu hơn** nếu mục tiêu là domain độc lập hạ tầng. Mapper có thể đọc component record bằng accessor và tạo mô hình lưu trữ thích hợp; ở chiều đọc, mapper gọi constructor/domain factory để **kiểm tra lại invariant** của dữ liệu lưu.

### 8.3. Record làm DTO không tự biến thành policy miền

Một record như `record CreateOrderRequest(String id, long amount) {}` có thể là DTO đầu vào HTTP. Tên “record” không làm nó trở thành value object nghiệp vụ. Trong domain, `Money` thể hiện đơn vị, điều kiện cộng và equality; ở adapter, `CreateOrderRequest` chỉ gói dữ liệu của giao thức.

Tránh để domain import các kiểu request/response hoặc đối tượng ORM. Kể cả khi cả hai phía đều dùng record, **Dependency Rule vẫn xét hướng import và nghĩa của hợp đồng**, không xét keyword `record`.

## 9. Kiểm thử bất biến sâu và equality bằng JUnit

Kiểm thử record không chỉ nên kiểm tra các accessor. Cần cố tình **thử thay đổi từ mọi lối vào và lối ra**, rồi xác nhận giá trị không đổi. Những test dưới đây dùng JUnit 5, giả định các record `Money`, `OrderLine`, `OrderLines`, `ByteSequence` đã được tạo trong những file riêng như trên.

### 9.1. Tiền và bất biến miền

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Currency;
import org.junit.jupiter.api.Test;

class MoneyTest {
    @Test
    void sameValueMeansEqualMoney() {
        var usd = Currency.getInstance("USD");
        var first = new Money(125L, usd);
        var second = new Money(125L, usd);

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
        assertNotSame(first, second);
    }

    @Test
    void addingMoneyCreatesNewValue() {
        var usd = Currency.getInstance("USD");
        var original = new Money(125L, usd);
        var result = original.add(new Money(75L, usd));

        assertEquals(200L, result.minorUnits());
        assertEquals(125L, original.minorUnits());
    }

    @Test
    void cannotAddDifferentCurrencies() {
        var usd = new Money(100L, Currency.getInstance("USD"));
        var eur = new Money(100L, Currency.getInstance("EUR"));

        assertThrows(IllegalArgumentException.class, () -> usd.add(eur));
    }
}
```

### 9.2. Snapshot collection và ngăn sửa qua accessor

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderLinesTest {
    @Test
    void inputMutationCannotChangeValue() {
        var input = new ArrayList<>(List.of(new OrderLine("A-1", 2)));
        var value = new OrderLines(input);

        input.clear();
        assertEquals(1, value.lines().size());
        assertEquals("A-1", value.lines().get(0).sku());

        assertThrows(UnsupportedOperationException.class,
            () -> value.lines().add(new OrderLine("B-2", 1)));
    }

    @Test
    void equalLinesHaveEqualValues() {
        var a = new OrderLines(List.of(new OrderLine("A-1", 2)));
        var b = new OrderLines(List.of(new OrderLine("A-1", 2)));

        assertEquals(a, b);
        assertEquals(a.hashCode(), b.hashCode());
    }
}
```

### 9.3. Mảng phải được phòng vệ ở cả hai chiều

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ByteSequenceTest {
    @Test
    void bothInputAndAccessorAreDefensivelyCopied() {
        byte[] source = {1, 2, 3};
        var value = new ByteSequence(source);

        source[0] = 99;
        byte[] exposed = value.bytes();
        exposed[1] = 88;

        assertArrayEquals(new byte[]{1, 2, 3}, value.bytes());
    }

    @Test
    void equalityUsesArrayContents() {
        var a = new ByteSequence(new byte[]{1, 2, 3});
        var b = new ByteSequence(new byte[]{1, 2, 3});

        assertEquals(a, b);
        assertEquals(a.hashCode(), b.hashCode());
    }
}
```

Các test trên chứng minh **bất biến quan sát được trong những đường truy cập đã kiểm tra**. Chúng không thay thế việc xem xét các component lồng nhau chưa được test, luồng đa thread, serialization hoặc integration với ORM.

### 9.4. Kiểm thử adapter và hợp đồng

Với một `Money` được persist qua SQL adapter, cần integration test:

1. Ghi và đọc lại đúng số **minorUnits** cùng mã tiền tệ, không làm tròn vô ý.
2. Constructor/factory từ chối dữ liệu lưu trữ không hợp lệ thay vì âm thầm tạo value object sai.
3. Mapper không trả tham chiếu mutable từ driver vào domain record.
4. Khi schema thay đổi, equality và ngữ nghĩa giá trị **vẫn giữ nguyên** theo hợp đồng ứng dụng.

Khi cần kiểm tra **Dependency Rule**, thêm kiểm tra static rằng `domain` không import `infrastructure`, JPA, HTTP framework hoặc SDK lưu trữ. Một record bất biến sâu nhưng mang annotation ORM vẫn có thể **sai hướng phụ thuộc kiến trúc**.

## 10. Sai lầm phổ biến và cách sửa

| Sai lầm | Điều có thể xảy ra | Cách sửa |
| --- | --- | --- |
| “Record tự động immutable sâu.” | Mutable component vẫn thay đổi, gây lỗi ngầm | Kiểm tra toàn bộ object graph và aliasing |
| Chỉ đặt `List` trong component `final` | Danh sách có thể được thêm/xóa từ reference khác | Snapshot trong constructor, trả dữ liệu không sửa được |
| Dùng `Collections.unmodifiableList(source)` mà vẫn giữ `source` | View phản chiếu mutation của source | Dùng `List.copyOf()` cho snapshot thích hợp |
| Dùng `List.copyOf()` với phần tử mutable | Phần tử vẫn đổi sau khi tạo record | Chuyển element thành value object bất biến |
| Sao chép mảng trong constructor nhưng trả mảng gốc từ accessor | Bên ngoài sửa nội dung qua accessor | Clone ở cả copy-in và copy-out |
| Record chứa mảng nhưng dựa vào `equals()` tự sinh | Hai mảng nội dung giống nhau bị coi khác nhau | `Arrays.equals()` và `Arrays.hashCode()` đồng bộ |
| Override `equals()` mà quên `hashCode()` | Vi phạm hợp đồng collection dựa trên hash | Xác định equality và hash cùng một bộ giá trị |
| Dùng `BigDecimal` mà không quyết định scale | Giá trị số “như nhau” có thể so sánh khác nhau | Xác định biểu diễn chuẩn và quy tắc tính toán |
| Thêm setter/logic mutate vào object mà vẫn gọi là value object | Giá trị có thể thay đổi ngoài dự kiến | Tạo giá trị mới cho mỗi thay đổi nghiệp vụ |
| Dùng record cho JPA entity mà bỏ qua yêu cầu provider | Mapping/constructor/proxy có thể không hoạt động | Dùng persistence model tương thích; record cho domain/DTO khi phù hợp |
| Áp chuẩn hóa chuỗi tùy tiện | Có thể đổi ý nghĩa email, SKU, định danh | Xác nhận quy tắc nghiệp vụ trước khi chuẩn hóa |
| Dùng record như một API request và cho rằng đó là domain policy | Giao thức rò rỉ vào lõi | Tách DTO adapter với value object miền |
| Sao chép sâu mọi đối tượng bất chấp quy mô | Tăng thời gian, bộ nhớ, vẫn bỏ sót graph phức tạp | Ưu tiên thành phần bất biến; giới hạn ranh giới copy và đo chi phí |

## 11. Quy trình chọn record hoặc class cho value object

Một quy trình ngắn, thực dụng:

1. **Xác nhận ngôn ngữ miền:** đây là **giá trị** hay đối tượng có identity/vòng đời riêng? Hai instance có component bằng nhau có được coi là cùng giá trị không?
2. **Liệt kê invariant:** null, rỗng, miền giá trị, đơn vị đo, quy tắc chuẩn hóa, so sánh và trường hợp lỗi.
3. **Kiểm tra từng component:** immutable sẵn có, mutable, array, collection, object lồng nhau hay reference tới service?
4. **Thiết kế copy-in và copy-out:** nếu cần, sao chép vào khi tạo; đừng trả mutable state nội bộ cho người gọi.
5. **Định nghĩa equality/hashCode:** record mặc định đủ khi mọi component có equality phù hợp; với array hoặc canonicalization đặc biệt, cần thiết kế rõ.
6. **Đánh giá hướng phụ thuộc:** value object của domain không cần ORM, HTTP, database hoặc DI container; mapping thực hiện tại adapter.
7. **Viết test phá bất biến:** thử thay đổi input và output, null, biên số, tràn số, nested mutation, round-trip qua mapper.
8. **Cân bằng chi phí:** khi record phải chứa nhiều copy/override/hành vi đặc biệt hoặc API mutable rất lớn, **class bất biến thủ công** có thể dễ hiểu hơn.

### Bảng quyết định nhanh

| Trường hợp | Lựa chọn gợi ý | Lưu ý |
| --- | --- | --- |
| Giá trị nhỏ, component bất biến, equality theo thành phần | `record` | Tận dụng constructor và phương thức tự sinh |
| Record có `List<String>` hoặc `List<OrderLine>` bất biến | `record` + `List.copyOf()` | Bảo vệ cả component được lồng |
| Record có `byte[]` | `record` + clone ở hai chiều + equality/hash tùy chỉnh | Cân nhắc chi phí copy và biểu diễn |
| Record có `List<MutableThing>` | Chuyển sang kiểu bất biến trước khi tạo | `List.copyOf()` một mình chưa đủ |
| Giá trị có invariant/equality phức tạp, cần ẩn dữ liệu | Class bất biến tùy chỉnh | Không ép record nếu làm mã khó hiểu |
| Đối tượng có identity và chuyển trạng thái nghiệp vụ | Domain entity | Record không phải mặc định phù hợp cho entity thay trạng thái |
| Class chịu quản lý của JPA ORM | Persistence model phù hợp JPA | Record thường tốt hơn ở DTO/projection/domain value |

## 12. Bài tập tự thực hành

**Bài tập A — Phát hiện mutation:** Cho `record Cart(List<String> items) {}`. Người dùng truyền `ArrayList`, rồi xóa phần tử trong danh sách ban đầu. Giải thích vì sao `Cart` đổi nội dung mặc dù record là `final`. Viết constructor dùng `List.copyOf()` và kiểm tra bằng JUnit.

**Bài tập B — Mutable element:** Cho `record PromotionRules(List<MutableDiscount> rules)` và constructor đã dùng `List.copyOf()`. Hãy chứng minh vẫn có thể làm thay đổi `PromotionRules` qua phần tử cũ; đề xuất `DiscountPercent` bất biến để loại bỏ aliasing.

**Bài tập C — Array equality:** Hai `record HashValue(byte[] data)` được tạo từ hai mảng có các byte giống nhau. Vì sao `equals()` mặc định có thể trả `false`? Hãy bổ sung defensive copy, `Arrays.equals()` và `Arrays.hashCode()`, rồi viết test.

**Bài tập D — BigDecimal:** Thiết kế `Price` sao cho giá `1.0` và `1.00` được coi là bằng nhau khi đúng chính sách. Hãy trình bày lựa chọn chuẩn hóa scale hoặc lưu theo minor units; chỉ rõ giới hạn của mỗi lựa chọn với nhiều đồng tiền.

**Bài tập E — Record và ORM:** Một dự án lưu `Money` trong bảng `orders`, sử dụng JPA. Vẽ sự khác nhau giữa `Money` trong domain, `OrderJpaEntity` trong infrastructure và mapper. Xác định hướng import đúng theo Dependency Rule.

**Bài tập F — Nested collections:** Sửa `record Schedule(List<List<String>> slots)` để việc sửa cả danh sách ngoài lẫn danh sách trong không tác động tới record. Sau đó thay `String` bằng một class mutable và giải thích cần thay đổi thiết kế ra sao.

### Câu hỏi kiểm tra nhanh

1. Record bảo đảm điều gì ở mức **trường tham chiếu**, và không bảo đảm điều gì ở **đối tượng được tham chiếu**?
2. Tại sao `List.copyOf()` khác `Collections.unmodifiableList()` khi source bị sửa?
3. Khi nào accessor của record phải được override? Vì sao điều đó chưa đủ nếu không sao chép ở constructor?
4. `equals()` tự sinh xử lý mảng thế nào? Điều gì xảy ra nếu dùng mảng mutable trong khóa `HashMap`?
5. Vì sao `BigDecimal.equals()` cần được xét trước khi thiết kế `Money`?
6. Một record bất biến sâu có mặc nhiên là value object của domain không? Điều gì xác định ranh giới?
7. Record có phù hợp làm JPA-managed entity thông thường không, và tại sao phải phân biệt DTO/projection với entity?
8. Khi nào một class bất biến thủ công rõ ràng hơn record?

## 13. Kết luận

**Record là công cụ diễn đạt dữ liệu theo giá trị, không phải “nút bật bất biến sâu”.** Trường component là `final`, nhưng record chứa `List`, mảng, `Date` hoặc object mutable vẫn có thể đổi nội dung quan sát được. Để dùng record làm value object tin cậy, phải xác định invariant miền, chuẩn hóa ở constructor, sao chép phòng vệ ở ranh giới cần thiết, sử dụng component bất biến và bảo đảm `equals()`/`hashCode()` phản ánh đúng ý nghĩa giá trị.

Trong Clean Architecture, những value object này thuộc về **chính sách phía trong** khi chúng mang quy tắc nghiệp vụ. Use case và entity sử dụng chúng qua các kiểu độc lập framework, trong khi adapter xử lý JSON, SQL, JPA và các ánh xạ kỹ thuật. Kết hợp **bất biến đúng nghĩa** với **Dependency Rule** làm quy tắc dễ kiểm thử, giảm lỗi do aliasing và giúp hệ thống thay đổi công nghệ lưu trữ/giao diện mà không thay đổi ngữ nghĩa miền.
