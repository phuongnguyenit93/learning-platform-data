# Phương thức thuần trong một mô hình hướng đối tượng

## Mục tiêu học tập

**Lập trình hướng đối tượng** (Object-Oriented Programming, OOP) tổ chức chương trình quanh đối tượng, dữ liệu và các phương thức. **Lập trình hàm** (Functional Programming, FP) nhấn mạnh phép biến đổi có thể suy luận dựa trên đầu vào, dữ liệu bất biến và kiểm soát tác dụng phụ. Hai cách tư duy này **không loại trừ nhau**: một đối tượng có thể mang dữ liệu và cung cấp **phương thức thuần** (*pure method*) để tính kết quả mà không sửa đổi trạng thái quan sát được.

Ví dụ một `Cart` bất biến có thể cung cấp `totalCents()` để tính tổng, `containsSku(sku)` để trả lời một câu hỏi, hoặc `add(item)` để **trả về giỏ hàng mới**. Những phương thức này có hình thức quen thuộc với OOP, nhưng có các tính chất đáng quý của FP: dễ thử nghiệm, có thể hợp thành, không phụ thuộc I/O và có thể suy luận bằng những quy luật về giá trị.

Sau bài học, người học có thể:

- Định nghĩa **tính thuần**, **tính xác định**, **tác dụng phụ** và **tính minh bạch tham chiếu** đối với phương thức instance.
- Phân biệt **đọc dữ liệu bất biến của `this`** với **đọc trạng thái mutable hoặc tài nguyên môi trường**.
- Viết các phương thức query thuần và transformation thuần trong lớp Java, `record` và value object.
- Hiểu vì sao `final`, getter, constructor, `Collections.unmodifiableList` và `record` **không tự đảm bảo bất biến sâu**.
- Tách **quyết định nghiệp vụ** khỏi database, đồng hồ, RNG, logging và gửi sự kiện.
- Dùng dữ liệu tường minh hoặc snapshot để kiểm thử quy tắc ở mức đơn vị mà không cần mock I/O trong lõi.
- Phân tích exception, overflow, aliasing, caching, đồng thời và tác động hiệu năng khi áp dụng phong cách hàm vào OOP.
- Nhận ra lúc nào nên giữ mutation được quản lý trong lớp ngoài thay vì cố biến mọi API thành bất biến.

> Ví dụ chính sử dụng **Java 17 trở lên**, với `record`, `List.copyOf` và một chương trình tổng hợp độc lập. Những phần lý thuyết áp dụng rộng hơn cho các ngôn ngữ có đối tượng như C#, Kotlin hoặc TypeScript. Trọng tâm là **mô hình ngữ nghĩa của phương thức**, không phải một quy định rằng chỉ dùng `static` hoặc `record` mới được gọi là lập trình hàm.

## 1. OOP và FP có thể gặp nhau ở đâu?

Xét hai cách mô hình hóa phép tính tổng tiền đơn hàng.

Cách hướng đối tượng với phương thức:

```java
long total = cart.totalCents();
```

Cách viết như một hàm nhận dữ liệu:

```java
long total = Pricing.totalCents(cart);
```

Nếu cả hai chỉ đọc dữ liệu bất biến của `cart`, không ghi trạng thái ngoài và trả cùng kết quả khi đầu vào như nhau, thì **cả hai có thể thuần**. Chỉ riêng cú pháp `cart.method()` hay `Pricing.method(cart)` không quyết định tính thuần.

Trong OOP, đối tượng thường gắn **trạng thái** với **hành vi**; trong FP, hàm diễn đạt phép biến đổi từ giá trị đầu vào thành giá trị đầu ra. Một thiết kế kết hợp có thể dùng:

- **Value object** bất biến mang dữ liệu và các phép tính liên quan trực tiếp đến dữ liệu ấy.
- **Domain service** thuần biểu diễn quy tắc phối hợp nhiều giá trị.
- **Application service / adapter** quản lý I/O và các thao tác gây hiệu ứng.
- **Các interface** định nghĩa ranh giới trách nhiệm nhưng không tự đảm bảo implementation thuần.

### 1.1. Hai phiên bản của cùng một phương thức

Phiên bản thay đổi trạng thái:

```java
final class MutableCounter {
    private int count;

    int incrementAndGet() {
        return ++count; // Đổi trạng thái của object.
    }
}
```

Phiên bản bất biến:

```java
record Counter(int count) {
    Counter incremented() {
        return new Counter(Math.addExact(count, 1));
    }
}
```

Với `MutableCounter`, hai lần gọi trên cùng object có thể trả hai giá trị khác nhau. Với `Counter`, lời gọi `incremented()` **không sửa receiver**, mà tạo giá trị mới biểu diễn trạng thái kế tiếp:

```java
Counter before = new Counter(5);
Counter after = before.incremented();

before.count(); // 5
after.count();  // 6
```

Mỗi mô hình có chỗ dùng phù hợp; bài học này tập trung vào cách giữ các **quyết định và phép tính trong mô hình đối tượng** dễ suy luận như hàm thuần.

## 2. Thế nào là một phương thức thuần?

Ở mức khái niệm, hàm thuần có hai yêu cầu nền tảng:

1. **Kết quả chỉ phụ thuộc vào các đầu vào đã xác định**: nếu các giá trị đầu vào không đổi, phép tính cho cùng kết quả theo tiêu chí quan sát đã chọn.
2. **Không gây tác dụng phụ có thể quan sát bên ngoài**: không thay đổi trạng thái chia sẻ, không ghi I/O, không phụ thuộc vào những tương tác ngoài không được biểu diễn trong đầu vào.

Đối với một phương thức instance:

```java
result = object.method(argument);
```

đối tượng nhận lời gọi `object` (receiver, tức `this`) cũng là **một đầu vào ngầm**. Mô hình đầy đủ là:

```text
method : (ReceiverState, Argument) → Result
```

Nếu `ReceiverState` là một giá trị bất biến và phương thức chỉ sử dụng các tham số đã cung cấp, ta có thể suy luận như với một hàm thông thường.

### 2.1. Ví dụ thuần

```java
record Rectangle(long width, long height) {
    long area() {
        return Math.multiplyExact(width, height);
    }
}
```

Với một `Rectangle` nhất định, `area()` chỉ đọc `width` và `height`, không sửa trạng thái ngoài. Nếu kích thước hợp lệ và phép nhân không tràn, kết quả xác định:

```java
Rectangle r = new Rectangle(3, 4);

r.area(); // 12
r.area(); // 12
```

`Math.multiplyExact` có thể ném `ArithmeticException` trên đầu vào gây tràn số. Đó là một **hành vi lỗi xác định bởi đầu vào**, khác với việc kết quả thay đổi do đồng hồ hay mutation bên ngoài. Khi nói đến **hàm toàn phần** (*total function*), ta cần thêm chính sách cho cả đầu vào tràn/không hợp lệ; xem mục 11.

### 2.2. Ví dụ không thuần dù nhìn giống một phép tính

```java
final class Order {
    private int quantity;

    int quantity() {
        return quantity;
    }

    void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
```

`quantity()` không trực tiếp sửa dữ liệu, nhưng kết quả phụ thuộc **trạng thái mutable của receiver**:

```java
Order order = new Order();

order.setQuantity(2);
int first = order.quantity(); // 2

order.setQuantity(3);
int second = order.quantity(); // 3
```

Vì receiver thay đổi giữa hai lần gọi, không thể thay tùy ý `order.quantity()` bằng một giá trị cố định trong mọi ngữ cảnh. Theo nghĩa chặt chẽ của FP trên một mô hình object mutable, đó không phải một phép tính thuần độc lập với lịch sử trạng thái.

**Điểm tinh tế:** đọc `quantity` có thể là một *read-only query* trong thuật ngữ OOP, nhưng “không tự sửa state” **chưa đủ** để suy ra “pure function” theo nghĩa mạnh.

## 3. `this` là đầu vào ngầm: phân biệt hai cách đọc trạng thái

Trong phương thức instance, Java truyền receiver ngầm qua `this`:

```java
record Price(long cents) {
    long plus(long extraCents) {
        return Math.addExact(this.cents, extraCents);
    }
}
```

Về mặt mô hình, có thể diễn đạt:

```text
plus : (Price, long) → long

plus(price, extra) = price.cents + extra
```

Phép tính không kém thuần chỉ vì nó được viết là `price.plus(100)`. Vấn đề là **receiver có còn cùng giá trị ở những lần quan sát liên quan hay không**.

### 3.1. Receiver bất biến

```java
record Point(int x, int y) {
    Point translated(int dx, int dy) {
        return new Point(
            Math.addExact(x, dx),
            Math.addExact(y, dy)
        );
    }
}

Point origin = new Point(0, 0);
Point next = origin.translated(3, 4);

// origin vẫn là Point(0, 0).
// next là Point(3, 4).
```

`translated` là phép biến đổi rõ kiểu:

```text
(Point, dx, dy) → Point
```

Nó không thay đổi receiver, không sửa tham số, không cần thời gian hoặc tài nguyên môi trường.

### 3.2. Receiver mutable

```java
final class MutablePoint {
    private int x;
    private int y;

    MutablePoint(int x, int y) {
        this.x = x;
        this.y = y;
    }

    MutablePoint translateInPlace(int dx, int dy) {
        x += dx;
        y += dy;
        return this;
    }
}
```

`translateInPlace` thay đổi receiver. Nó có thể phù hợp cho một builder hoặc cấu trúc dữ liệu được kiểm soát sở hữu, nhưng không phải phương thức thuần.

### 3.3. Hai lời gọi trên cùng receiver khác hai lần chụp snapshot

Nếu một object mutable thay đổi, hãy coi **trạng thái tại thời điểm gọi** là một phần của đầu vào logic. Muốn kiểm thử hay tính toán độc lập với thời điểm, chuyển sang một **snapshot bất biến** rồi truyền snapshot đó cho phép tính.

Ví dụ một ứng dụng có `InventoryRepository` mutable và một kiểu `InventorySnapshot` bất biến. Quyết định “đơn có đủ hàng không?” nên đọc snapshot đã được lấy ra, còn việc lấy snapshot từ database vẫn thuộc lớp ngoài. Không thể gọi một repository để đọc trạng thái mới nhất mà xem toàn bộ lời gọi là pure chỉ vì phương thức không tự ghi database.

## 4. Tránh nhầm `final` với bất biến

`final` trong Java là một quy tắc về **gán lại biến hoặc tham chiếu**, không phải phép biến mọi object thành bất biến.

```java
final List<String> items = new ArrayList<>();
items.add("A"); // Hợp lệ.
```

Ta không thể gán `items = new ArrayList<>()` sau khi nó đã nhận giá trị, nhưng vẫn có thể thay đổi nội dung của list.

Tương tự:

```java
final class Basket {
    private final List<String> items;

    Basket(List<String> items) {
        this.items = items;
    }

    List<String> items() {
        return items;
    }
}
```

Lớp có `final`, trường cũng `final`, nhưng:

- Constructor giữ lại **cùng tham chiếu** do caller truyền.
- Caller có thể sửa list gốc.
- Getter trả list mutable cho caller sửa.
- Những lời gọi tổng hợp sau đó có thể trả kết quả khác nhau.

### 4.1. Defensive copy cho collection

```java
record Basket(List<String> items) {
    Basket {
        items = List.copyOf(items);
    }
}
```

`List.copyOf` (Java 10+) tạo hoặc tái sử dụng một list **không thể sửa qua API list**, đồng thời từ chối phần tử `null`. Nó giúp ngăn caller thay đổi nội dung cấu trúc list đã được chụp.

Tuy nhiên:

```java
record Note(StringBuilder text) {}

List<Note> notes = List.of(new Note(new StringBuilder("A")));
List<Note> copied = List.copyOf(notes);

notes.get(0).text().append("B");

// copied cũng tham chiếu đến Note chứa StringBuilder đã đổi.
```

`List.copyOf` chỉ là **sao chép nông**. Nếu phần tử chứa object mutable, tính bất biến sâu vẫn không đạt. Dùng các value object bất biến ở mọi tầng hoặc một chiến lược sao chép/phân quyền sở hữu riêng.

### 4.2. `Collections.unmodifiableList` là view, không phải snapshot

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> view =
    Collections.unmodifiableList(source);

source.add("B");

System.out.println(view); // [A, B]
```

`unmodifiableList` không cho chỉnh sửa **qua reference `view`**, nhưng `source` vẫn có thể bị sửa và làm thay đổi nội dung mà `view` quan sát. Vì vậy, nếu cần một value object ổn định theo thời gian, hãy phân biệt **view không chỉnh sửa** và **snapshot bất biến**.

## 5. `record` giúp mô hình value object, nhưng không tự bảo đảm tính thuần

`record` trong Java phù hợp cho dữ liệu có thành phần được đặt tên, các accessor, `equals`, `hashCode` và `toString` do compiler sinh.

```java
record Money(long cents, String currency) {
    Money {
        Objects.requireNonNull(currency, "currency");
        if (cents < 0 || currency.isBlank()) {
            throw new IllegalArgumentException("Giá trị tiền sai");
        }
    }

    Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Khác đơn vị tiền");
        }

        return new Money(
            Math.addExact(cents, other.cents()),
            currency
        );
    }
}
```

Trong ví dụ, `Money` có hai thành phần bất biến `long` và `String`. Phương thức `plus` đọc đầu vào, kiểm tra đơn vị rồi tạo một `Money` mới, không thay đổi receiver hay `other`.

Đây là một **value object** theo ý nghĩa mô hình: giá trị được xác định bởi các thành phần chứ không phải ID database hay tham chiếu object.

### 5.1. Equality theo giá trị khác equality theo identity

```java
Money a = new Money(1_000L, "VND");
Money b = new Money(1_000L, "VND");

a.equals(b); // true
a == b;      // false: hai object được tạo riêng.
```

`record` sinh `equals` dựa trên các thành phần. Phương thức thuần thường dễ suy luận khi làm việc với **giá trị** thay vì dựa trên `==` hoặc danh tính object.

Không có yêu cầu rằng mọi phương thức thuần phải trả **cùng reference** trong các lần gọi. `a.plus(b)` có thể tạo nhiều object có nội dung bằng nhau; đó là một quyết định cấp phát, không phải bằng chứng thiếu tính thuần.

### 5.2. Invariant nằm trong constructor/factory

```java
new Money(-1L, "VND"); // IllegalArgumentException.
```

Một record không tự kiểm tra giá trị âm; đó là quy tắc do **compact constructor** triển khai. Nếu đầu vào sai là tình huống nghiệp vụ thường gặp cần thông báo cho người dùng, cân nhắc factory trả `Result<Money, MoneyError>` thay vì chỉ ném exception.

Tính bất biến và tính hợp lệ của dữ liệu **là hai yêu cầu liên quan nhưng độc lập**.

### 5.3. Không dùng `double` tùy tiện cho tiền

`double` biểu diễn số thực bằng dấu phẩy động hữu hạn, có thể làm tròn không chính xác với phân số thập phân. Ví dụ trên dùng `long cents` để làm việc với đơn vị nhỏ nhất theo chính sách minh họa.

Điều này vẫn đòi xử lý **overflow** và xác định đồng tiền, quy tắc làm tròn, quy đổi đơn vị. Một value object bất biến không thể tự làm cho số học sai miền trở nên đúng.

## 6. Ba nhóm phương thức trong một mô hình hướng đối tượng

Một cách phân loại thực dụng:

| Loại phương thức | Ví dụ | Có thể thuần? | Lý do |
| --- | --- | --- | --- |
| Query trên value object | `line.totalCents()` | Có | Đọc dữ liệu bất biến, trả giá trị |
| Transformation trả object mới | `cart.add(item)` | Có | Không sửa receiver |
| Domain service thuần | `pricing.quote(cart, policy)` | Có | Chỉ phụ thuộc đầu vào, nếu policy bất biến |
| Mutator trên object | `cart.addInPlace(item)` | Không theo nghĩa mạnh | Sửa receiver |
| Query đọc state mutable | `account.currentBalance()` | Phụ thuộc lịch sử trạng thái | Kết quả thay đổi theo mutation |
| Repository query | `repository.findById(id)` | Thông thường không | Đọc I/O và database thay đổi |
| Clock / random | `clock.instant()`, `random.nextInt()` | Thông thường không | Phụ thuộc trạng thái môi trường |
| Logging / message | `logger.info(...)`, `publisher.send(...)` | Không | Hiệu ứng quan sát được |

Các hàng trong bảng phân loại **hành vi**, không phân loại theo tên. Một phương thức đặt tên `calculate` vẫn có thể ghi database; ngược lại, một phương thức có tên `withAddress` có thể là phép biến đổi thuần nếu nó trả snapshot mới.

### 6.1. Query thuần không chỉ là getter

```java
record Temperature(double celsius) {
    double fahrenheit() {
        return celsius * 9.0 / 5.0 + 32.0;
    }
}
```

`fahrenheit()` là một phép tính phát sinh, không chỉ trả lại trường. Với cùng `Temperature`, kết quả được xác định bởi `celsius`.

### 6.2. Instance method và static method đều có thể thuần

```java
record Box(long width, long height) {
    long area() {
        return Math.multiplyExact(width, height);
    }
}

final class Geometry {
    static long area(Box box) {
        return Math.multiplyExact(box.width(), box.height());
    }
}
```

Hai API có thể biểu diễn cùng logic. Lựa chọn nơi đặt phương thức nên dựa trên **tính gắn kết miền** (*cohesion*) và mức sở hữu trách nhiệm, không phải quy tắc “static mới là FP”.

## 7. Phương thức biến đổi trả đối tượng mới thay vì sửa receiver

Xét giỏ hàng:

```java
record LineItem(String sku, long unitPriceCents, int quantity) {
    LineItem {
        Objects.requireNonNull(sku, "sku");

        if (sku.isBlank() || unitPriceCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Dòng hàng sai");
        }
    }

    long totalCents() {
        return Math.multiplyExact(unitPriceCents, quantity);
    }
}
```

Một giỏ bất biến:

```java
record Cart(List<LineItem> items) {
    Cart {
        items = List.copyOf(items);
    }

    Cart added(LineItem item) {
        Objects.requireNonNull(item, "item");

        List<LineItem> next = new ArrayList<>(items);
        next.add(item);

        return new Cart(next);
    }

    long totalCents() {
        long total = 0L;

        for (LineItem item : items) {
            total = Math.addExact(total, item.totalCents());
        }

        return total;
    }
}
```

Ở đây:

- `Cart.added` trả `Cart` **mới**, giữ nguyên giỏ cũ.
- `Cart.totalCents` tính giá trị từ danh sách bất biến và các dòng hàng bất biến.
- Danh sách `next` chỉ được sửa **cục bộ trong thân phương thức**; nó không tồn tại bên ngoài trước khi được sao chép vào `Cart` mới.
- Phép tính không gọi database, đồng hồ, log hay thay đổi bất kỳ trạng thái chia sẻ nào.

### 7.1. Ví dụ quan sát

```java
Cart empty = new Cart(List.of());

LineItem book =
    new LineItem("BOOK", 15_000L, 2);

Cart updated = empty.added(book);

empty.items().size();    // 0
updated.items().size();  // 1

empty.totalCents();      // 0
updated.totalCents();    // 30_000
```

Điều quan trọng không phải số object được cấp phát, mà là **mỗi trạng thái được biểu diễn bằng một giá trị có thể kiểm tra độc lập**.

### 7.2. Không phải “thay đổi” nào cũng cần setter

Trong mô hình immutable:

```java
Cart next = cart.added(item);
```

là một sự **tiến hóa giá trị**. Nếu hệ thống cần lưu phiên bản mới vào database, lớp ngoài sẽ thực hiện:

```java
repository.save(next);
```

Lời gọi `save` là hiệu ứng; `added` có thể thuần. Tách hai việc này giúp kiểm thử quy tắc thêm hàng không cần khởi chạy database.

### 7.3. Đặt tên giúp công bố ý định

- `withEmail(newEmail)` thường gợi ý trả bản sao có email mới.
- `emailChangedTo(newEmail)` diễn đạt một biến đổi miền.
- `setEmail(newEmail)` thường gợi ý mutation.
- `addInPlace(item)` nêu rõ thay đổi receiver.
- `added(item)` hoặc `plus(item)` có thể gợi ý tạo giá trị mới.

Đây là **quy ước**, không phải luật ngôn ngữ. Người đọc vẫn phải kiểm tra implementation và hợp đồng của kiểu dữ liệu.

## 8. Mutation cục bộ trong phương thức có làm mất tính thuần?

Một nguyên tắc hay bị diễn đạt quá mức là “phương thức thuần không được có bất kỳ phép gán nào”. Thực tế, điều cần tránh là **tác dụng phụ có thể quan sát bên ngoài**, không phải mọi thay đổi biến local.

```java
static long sumValues(List<Integer> values) {
    long sum = 0L;

    for (Integer value : values) {
        sum = Math.addExact(sum, value);
    }

    return sum;
}
```

Biến `sum` thay đổi trong quá trình tính toán, nhưng không có tham chiếu ngoài nào quan sát được từng bước. Nếu `values` không bị đổi đồng thời và không chứa null, kết quả chỉ phụ thuộc nội dung đầu vào.

### 8.1. Local builder có thể là chi tiết triển khai thuần

```java
static List<String> normalized(List<String> inputs) {
    List<String> result = new ArrayList<>();

    for (String value : inputs) {
        result.add(value.trim().toLowerCase(Locale.ROOT));
    }

    return List.copyOf(result);
}
```

`result.add` là mutation cục bộ; caller chỉ thấy một danh sách kết quả bất biến và input không bị sửa.

**Điều kiện cần:** không rò rỉ `result` trước khi hoàn tất, không chia nó cho thread khác trong lúc xử lý, và các phần tử đã công bố cũng phải ổn định theo hợp đồng.

### 8.2. Mutation có thể rò rỉ qua alias

```java
static List<String> brokenAppend(
    List<String> input,
    String value
) {
    input.add(value);
    return input;
}
```

Dù `input` là tham số cục bộ, nó **tham chiếu đến list của caller**, nên `add` là tác dụng phụ quan sát được. Biến local khác với **object chỉ thuộc phạm vi cục bộ**. Khả năng aliasing mới là điểm cần phân tích.

### 8.3. Tối ưu bên trong hay bất biến bên ngoài?

Nếu xử lý dữ liệu rất lớn, mutation cục bộ được quản lý cẩn thận (như accumulator của `Collector`) có thể là phương án hợp lý. Điều quan trọng là **ranh giới sở hữu, vòng đời object, kiểm thử và hợp đồng trả về** cho phép caller suy luận như đang gọi một phép biến đổi thuần.

## 9. Referential transparency: có thể thay lời gọi bằng kết quả không?

**Tính minh bạch tham chiếu** (*referential transparency*) thường được diễn đạt: một biểu thức có thể được thay bằng giá trị của nó mà không đổi hành vi quan sát được của chương trình trong mô hình đang xét.

Ví dụ:

```java
record Circle(int radius) {
    long diameter() {
        return Math.multiplyExact(radius, 2L);
    }
}
```

Với `Circle c = new Circle(4)`, trong phạm vi mô hình thuần:

```java
long a = c.diameter() + c.diameter();
```

có cùng kết quả giá trị với:

```java
long d = c.diameter();
long b = d + d;
```

Phép thay này hợp lý vì không có hiệu ứng hoặc trạng thái mutable tác động lên `diameter()`.

### 9.1. Phản ví dụ đọc đồng hồ

```java
final class LiveClockView {
    long currentMillis() {
        return System.currentTimeMillis();
    }
}
```

Hai lần gọi `currentMillis()` có thể trả khác nhau, và không thể tùy ý lưu một kết quả rồi dùng thay mọi lần đọc theo hợp đồng “thời gian hiện tại”.

### 9.2. Phản ví dụ với số ngẫu nhiên

```java
final class Dice {
    private final Random random = new Random();

    int roll() {
        return random.nextInt(1, 7); // Java 17+.
    }
}
```

Mỗi lần gọi phụ thuộc vào trạng thái của bộ sinh ngẫu nhiên và còn làm thay đổi trạng thái ấy. Dùng `Dice.roll()` như một pure function sẽ dẫn đến suy luận sai.

### 9.3. Phản ví dụ với database

```java
Optional<Customer> findById(String id) {
    return repository.findById(id);
}
```

Kết quả có thể thay đổi khi database được cập nhật, chưa kể truy vấn I/O có thể thất bại. Dù tên phương thức là `findById` và không có setter, nó vẫn đọc trạng thái môi trường.

### 9.4. Quan sát được ở mức nào?

Một phương thức có thể trả object mới có cùng giá trị:

```java
record Key(String value) {}

Key key = new Key("A");

Key copy = new Key(key.value());

key.equals(copy); // true
key == copy;      // false
```

Nếu hệ thống quan sát `==`, identity hash code hoặc khóa đồng bộ, hai giá trị mới không tương đương ở mọi phương diện. Khi áp dụng quy luật FP, cần xác định tiêu chí so sánh **giá trị** và tránh để logic miền phụ thuộc vào danh tính object ngoài ý muốn.

## 10. Đưa phụ thuộc ngầm thành tham số tường minh

Nhiều phương thức trông như một phép tính nhưng phụ thuộc vào đồng hồ hoặc cấu hình global:

```java
boolean isExpired() {
    return Instant.now().isAfter(expiresAt);
}
```

Nếu `expiresAt` bất biến, kết quả vẫn thay đổi theo thời điểm. Ta có thể chuyển thời gian hiện tại thành đầu vào:

```java
record License(Instant expiresAt) {
    License {
        Objects.requireNonNull(expiresAt, "expiresAt");
    }

    boolean isExpiredAt(Instant now) {
        Objects.requireNonNull(now, "now");
        return now.isAfter(expiresAt);
    }
}
```

Phương thức mới chỉ phụ thuộc `License` và `now`:

```java
License license = new License(
    Instant.parse("2030-01-01T00:00:00Z")
);

boolean expired = license.isExpiredAt(
    Instant.parse("2030-01-02T00:00:00Z")
);

// true
```

### 10.1. Lớp ngoài lấy đồng hồ

```java
final class LicenseApplicationService {
    private final Clock clock;

    LicenseApplicationService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isCurrentlyExpired(License license) {
        Instant now = clock.instant();
        return license.isExpiredAt(now);
    }
}
```

`License.isExpiredAt` là lõi quyết định thuần; `isCurrentlyExpired` **không thuần** vì đọc `clock.instant()`. Inject `Clock` giúp kiểm thử lớp ngoài dễ hơn, nhưng **dependency injection không biến việc đọc thời gian thành một pure function**.

### 10.2. Tương tự với locale, timezone và cấu hình

Các lời gọi `Locale.getDefault()`, `ZoneId.systemDefault()`, `System.getProperty(...)` hoặc đọc biến môi trường là **phụ thuộc ngầm**.

Để tạo phép chuyển đổi xác định, truyền cấu hình rõ ràng:

```java
String normalized(
    String text,
    Locale locale
) {
    return text.toLowerCase(locale);
}
```

Nếu nghiệp vụ muốn quy tắc không phụ thuộc locale người dùng, dùng `Locale.ROOT` khi phù hợp. Việc “chọn locale nào” vẫn cần được quyết định bằng yêu cầu sản phẩm và ngữ cảnh ngôn ngữ.

## 11. Hàm toàn phần, ngoại lệ và overflow: tính thuần chưa đủ để đúng nghiệp vụ

Một phương thức có thể **không có tác dụng phụ** nhưng không định nghĩa được kết quả cho mọi giá trị về mặt nghiệp vụ.

```java
static int divide(int a, int b) {
    return a / b;
}
```

Nếu `b == 0`, Java ném `ArithmeticException`. Đây là hành vi xác định cho cùng đầu vào, nhưng không phải một hàm trả `int` thành công cho mọi cặp `(a,b)`.

### 11.1. Thiết kế kết quả có kiểu cho thất bại hợp lệ

Nếu chia cho 0 là lỗi đầu vào cần diễn đạt:

```java
sealed interface Division
    permits Quotient, DivideByZero {}

record Quotient(int value) implements Division {}

record DivideByZero() implements Division {}

static Division safeDivide(int a, int b) {
    if (b == 0) return new DivideByZero();

    return new Quotient(a / b);
}
```

Cần lưu ý: với `int`, trường hợp `Integer.MIN_VALUE / -1` trong Java có kết quả tràn theo quy tắc chia số nguyên, không tự ném `ArithmeticException`. Nếu miền nghiệp vụ không cho phép overflow, cần kiểm tra hoặc dùng phép toán phát hiện tràn, thay vì chỉ xử lý `b == 0`.

### 11.2. Optional và Result nói về hai chuyện khác nhau

```java
Optional<Customer> found = repository.findById(id);
```

Nếu không tìm thấy là trường hợp hợp lệ, `Optional.empty()` có thể đủ. Nếu muốn phân biệt `NotFound`, `InvalidId` và `StorageUnavailable`, một sealed result hoặc kiểu `Result<T, E>` mang lỗi cụ thể phù hợp hơn.

Hàm quyết định nghiệp vụ thuần có thể trả **một biến thể dữ liệu có kiểu** thay vì ném exception cho lỗi thường gặp. Nhưng không có yêu cầu rằng mọi chương trình Java đều phải tự viết Result/Monad; lựa chọn tùy mức quan trọng của lỗi và API hiện có.

### 11.3. Invariant của value object làm giảm miền đầu vào sai

```java
record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Số lượng phải dương"
            );
        }
    }
}
```

Khi xây dựng thành công `Quantity`, các phương thức trên giá trị ấy có thể dựa vào invariant `value > 0`. Ở ranh giới nhận dữ liệu người dùng, factory validation có kiểu lỗi sẽ hữu ích nếu cần hiển thị thông báo thay vì để exception lan vào UI.

## 12. Phương thức thuần trong entity, aggregate và value object

Trong thiết kế hướng đối tượng, thường phân biệt:

- **Entity**: có danh tính miền (`orderId`, `customerId`) và vòng đời.
- **Value object**: nhận diện theo nội dung các thành phần.
- **Aggregate**: nhóm dữ liệu và quy tắc nhằm bảo vệ invariant và tính nhất quán của một ranh giới nghiệp vụ.

Phương thức thuần có thể xuất hiện ở **cả ba**, nhưng cách quản lý trạng thái khác nhau.

### 12.1. Value object bất biến

```java
record Address(String street, String city) {
    Address {
        Objects.requireNonNull(street);
        Objects.requireNonNull(city);
    }

    Address withCity(String newCity) {
        return new Address(street, newCity);
    }
}
```

`withCity` trả giá trị mới, giữ nguyên receiver.

### 12.2. Entity vẫn có thể cung cấp query thuần trên snapshot

```java
record OrderSnapshot(
    String orderId,
    List<LineItem> items
) {
    OrderSnapshot {
        Objects.requireNonNull(orderId);
        items = List.copyOf(items);
    }

    long totalCents() {
        return items.stream()
            .mapToLong(LineItem::totalCents)
            .reduce(0L, Math::addExact);
    }
}
```

`OrderSnapshot` có `orderId` mang nghĩa danh tính miền, nhưng khi được biểu diễn bằng snapshot bất biến, phép tính `totalCents` vẫn có thể thuần.

**Không nhầm danh tính miền với danh tính object:** hai snapshot cùng `orderId` nhưng khác dữ liệu có thể là hai phiên bản của cùng một entity, không phải cùng một *giá trị*.

### 12.3. Aggregate có thể tiến hóa bằng hàm chuyển trạng thái

Một phương pháp là cho phép aggregate nhận một command và trả **trạng thái mới + sự kiện được mô tả bằng dữ liệu**, không tự lưu DB hoặc gửi event broker.

```text
decide : (State, Command, ContextData)
      → Result<(NewState, List<DomainEvent>), DomainError>
```

Đó là một **mô hình hóa**, không phải yêu cầu bắt buộc của OOP/DDD. Nếu hệ thống đang dùng aggregate mutable với transaction được kiểm soát, vẫn có thể đặt các **phép tính chính sách thuần** bên trong hoặc bên cạnh aggregate, thay vì lập tức viết lại toàn bộ kiến trúc.

## 13. Functional core – imperative shell trong một ứng dụng OOP

Một thiết kế tích hợp tốt thường có hai tầng trách nhiệm:

- **Functional core:** nhận giá trị, tính toán quyết định và trả kết quả có kiểu, không gây I/O.
- **Imperative shell:** nhận yêu cầu, đọc DB/clock, gọi dịch vụ, lưu dữ liệu, gửi sự kiện và báo lỗi hạ tầng.

Sơ đồ:

```mermaid
flowchart TD
    A["HTTP / CLI / Job"] --> B["Application Service"]
    B --> C["Repository / Clock / Gateway"]
    C --> D["Snapshot dữ liệu"]
    D --> E["Domain methods thuần"]
    E --> F["Decision / New State / Intent"]
    F --> B
    B --> G["Lưu / Gửi / Hiển thị"]
```

### 13.1. Phân biệt domain method và application service

Một domain method:

```java
static boolean hasEnoughCredit(
    long availableCents,
    long requiredCents
) {
    return availableCents >= requiredCents;
}
```

Đây là phép so sánh thuần theo hai giá trị đã có. Application service có thể làm:

```java
boolean mayCheckout(String accountId, Cart cart) {
    long available = creditGateway.currentCredit(accountId);
    return hasEnoughCredit(
        available,
        cart.totalCents()
    );
}
```

Lời gọi `currentCredit` là I/O/đọc state, nên `mayCheckout` không thuần ngay cả khi nó gọi một domain method thuần.

### 13.2. Interface không tự biến I/O thành hàm thuần

```java
interface CreditGateway {
    long currentCredit(String accountId);
}
```

Việc inject `CreditGateway` giúp thay adapter trong test, nhưng contract vẫn mô tả **đọc trạng thái hiện tại**, có thể thay đổi theo thời gian và có thể thất bại.

Ngược lại:

```java
record CreditSnapshot(
    String accountId,
    long availableCents
) {}
```

là dữ liệu bất biến có thể đưa vào một phép tính thuần. Đừng đánh đồng **dependency inversion** với **referential transparency**.

### 13.3. Không commit chỉ vì phép quyết định thuần trả “được phép”

Một quyết định dựa trên snapshot có thể trở nên **cũ** trước khi commit (TOCTOU: time-of-check/time-of-use). Nếu có giao dịch đồng thời, lớp ngoài vẫn cần cơ chế transaction, optimistic locking, uniqueness, idempotency hoặc kiểm tra lại theo yêu cầu.

Tính thuần làm quyết định **dễ kiểm tra**, nhưng **không thay thế bảo đảm nhất quán dữ liệu**.

## 14. Hợp thành nhiều phương thức thuần

Các phương thức thuần có thể được gọi theo chuỗi mà không phải theo dõi trạng thái bị sửa giữa các bước.

```java
record TextValue(String value) {
    TextValue {
        Objects.requireNonNull(value, "value");
    }

    TextValue trimmed() {
        return new TextValue(value.trim());
    }

    TextValue uppercased() {
        return new TextValue(value.toUpperCase(Locale.ROOT));
    }

    boolean isBlank() {
        return value.isBlank();
    }
}
```

Ví dụ:

```java
TextValue source = new TextValue("  java fp  ");

TextValue result = source
    .trimmed()
    .uppercased();

// source.value() = "  java fp  "
// result.value() = "JAVA FP"
```

Mỗi phép biến đổi tạo một value object mới; `source` không đổi.

### 14.1. Viết bằng Stream và method reference

```java
List<String> names = List.of(" An ", " Bình ", " Chi ");

List<String> normalized = names.stream()
    .map(String::trim)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();

// ["AN", "BÌNH", "CHI"]
```

`String::trim` là unbound instance method reference. Vì `String` bất biến và hai mapper trên không ghi state, pipeline dễ suy luận ở mức biến đổi dữ liệu.

### 14.2. Không phải mọi method reference trong Stream đều thuần

```java
List<String> audit = new ArrayList<>();

names.stream()
    .peek(audit::add)
    .toList();
```

`audit::add` có hiệu ứng sửa list bên ngoài. Hơn nữa, Stream pipeline có thể tối ưu, dừng sớm hoặc chạy song song; dựa vào side effect trong `peek` để thực hiện nghiệp vụ là một sai lầm.

Đừng chọn `map`, `flatMap`, `Optional.map` hoặc `forEach` chỉ vì cú pháp nhìn “functional”. **Tính thuần thuộc hành vi callback và ranh giới dữ liệu**, không thuộc tên API.

### 14.3. Predicate và pure query method

```java
record Product(String sku, boolean active) {}

List<Product> products = List.of(
    new Product("A", true),
    new Product("B", false)
);

List<Product> available = products.stream()
    .filter(Product::active)
    .toList();
```

`Product::active` là query trên record bất biến. `filter` có thể dùng nó như một `Predicate<Product>` để chọn dữ liệu mà không sửa phần tử nguồn.

## 15. Thiết kế phương thức theo quy luật: identity, composition, không can thiệp

Những phép biến đổi thuần tạo cơ sở cho các phép viết lại đại số.

### 15.1. Identity

Với một hàm đồng nhất `id(x) = x`:

```text
f(id(x)) = f(x)
id(f(x)) = f(x)
```

Trong Java:

```java
Function<TextValue, TextValue> id =
    Function.identity();

Function<TextValue, TextValue> trim =
    TextValue::trimmed;

TextValue a = trim.apply(new TextValue(" A "));
TextValue b = trim.compose(id).apply(new TextValue(" A "));

a.equals(b); // true
```

`compose` trên `Function` mô tả việc áp dụng `id` trước `trim`. Hai lời gọi tạo object có thể khác `==` nhưng bằng nhau về nội dung.

### 15.2. Composition

Với `f` và `g` thuần:

```text
map(g, map(f, xs)) ≈ map(g ∘ f, xs)
```

Ví dụ:

```java
Function<String, String> trim = String::trim;
Function<String, String> upper =
    s -> s.toUpperCase(Locale.ROOT);

List<String> twoPasses = names.stream()
    .map(trim)
    .map(upper)
    .toList();

List<String> oneComposition = names.stream()
    .map(trim.andThen(upper))
    .toList();

twoPasses.equals(oneComposition); // true
```

Đẳng thức ở mức **giá trị kết quả**, với cùng dữ liệu và callback thuần. Nếu callback ghi log hoặc gọi một service, hai pipeline có thể có khác biệt về thứ tự/điểm thực hiện khi được tối ưu hoặc chạy song song.

### 15.3. Tính không can thiệp

Một mapper hoặc predicate sử dụng cùng collection nguồn không nên thay đổi collection ấy khi Stream đang duyệt:

```java
// Không nên:
// names.stream().map(s -> {
//     names.add("extra");
//     return s.trim();
// }).toList();
```

Sửa nguồn khi duyệt có thể gây `ConcurrentModificationException` hoặc kết quả không xác định theo hợp đồng. Phương thức thuần trên các phần tử bất biến tránh được một loại rủi ro này.

## 16. Caching và memoization: tối ưu có phá tính thuần?

Một phương thức tính toán tốn thời gian có thể muốn cache kết quả:

```java
final class CachedReport {
    private final List<Integer> data;
    private Long cachedTotal;

    CachedReport(List<Integer> data) {
        this.data = List.copyOf(data);
    }

    long total() {
        if (cachedTotal == null) {
            long sum = 0;
            for (int n : data) {
                sum = Math.addExact(sum, n);
            }
            cachedTotal = sum;
        }
        return cachedTotal;
    }
}
```

Về **giá trị trả về trong bối cảnh đơn luồng và dữ liệu bất biến**, hai lần gọi `total()` có thể cho cùng kết quả. Nhưng implementation có **mutation nội bộ** trên `cachedTotal`. Điều này đặt ra các câu hỏi quan trọng:

- Có thể quan sát mutation qua reflection, profiling hoặc cách truy cập khác không?
- Có nhiều thread cùng gọi `total()` và tạo race không?
- Nếu tính toán ném exception ở lần đầu, cache có ở trạng thái nhất quán không?
- Chi phí và thời điểm tính toán có là một phần của hợp đồng không?
- Có cần snapshot khi input chứa object mutable không?

### 16.1. Phân biệt API quan sát như thuần và implementation thuần nghiêm ngặt

Một implementation có cache **được quản lý đúng** có thể giữ kết quả hàm và làm cho caller quan sát như một pure query trong miền và điều kiện được định nghĩa. Tuy nhiên, không nên kết luận **mọi cache mutable đều thuần**: nó tạo trạng thái nội bộ và có ràng buộc đồng thời.

### 16.2. Các lựa chọn tối ưu an toàn hơn

- **Tính trước** tại constructor khi dữ liệu và chi phí cho phép.
- Dùng **memoization có đồng bộ** và bảo đảm không lộ trạng thái trung gian.
- Dùng dữ liệu bất biến + bộ cache ở lớp ngoài với chính sách vòng đời rõ.
- Chấp nhận tính lại khi phép tính rẻ, ưu tiên đơn giản và tính dễ kiểm thử.

Cần đo hiệu năng trên workload thật. Cấp phát object mới không tự động là quá đắt, và cache không tự động là tối ưu đáng làm.

## 17. Phương thức thuần và an toàn khi chạy đồng thời

Với dữ liệu bất biến được chia sẻ an toàn, nhiều thread có thể gọi cùng một phương thức thuần mà không có ghi state chung.

```java
record PriceList(List<Long> cents) {
    PriceList {
        cents = List.copyOf(cents);
    }

    long sum() {
        long total = 0L;
        for (Long value : cents) {
            total = Math.addExact(total, value);
        }
        return total;
    }
}
```

Nếu `PriceList` được tạo hợp lệ và các `Long` bất biến, phép tính `sum()` không cần khóa để bảo vệ state nội bộ của chính phép tính.

### 17.1. Bất biến chưa chắc giải quyết mọi vấn đề đồng thời

Một object bất biến được xây từ object mutable có thể vẫn chứa alias tới dữ liệu đổi sau đó, ví dụ `record Config(Map<...>)` không copy dữ liệu.

Ngoài ra, **truyền object giữa các thread** cần tuân thủ quy tắc công bố và bộ nhớ của Java (*safe publication*). Record có các trường final hỗ trợ mô hình an toàn, nhưng không sửa chữa mọi vấn đề của trạng thái mutable được tham chiếu bên trong.

### 17.2. Lõi thuần không làm I/O trở nên an toàn tự động

```java
void commit(CheckoutDecision decision) {
    paymentGateway.charge(decision);
}
```

Lời gọi gateway vẫn cần xử lý retry, idempotency, đồng thời, timeout và lỗi. Dù `decision` được tạo thuần, việc thực thi nó phải được thiết kế theo cơ chế của hệ thống ngoài.

### 17.3. Mutable aggregate có thể dùng snapshot để tính toán

Trong hệ thống đang có aggregate mutable, không nhất thiết phải viết lại toàn bộ:

```text
MutableAggregate
    └── snapshot() → ImmutableState
                           ↓
                    pureDecision(state, command)
                           ↓
                    ProposedNewState + Event
                           ↓
                transaction/commit ở lớp ngoài
```

Điều kiện quan trọng là snapshot phải có ý nghĩa **nhất quán ở thời điểm lấy**. Nếu các trường được đọc giữa lúc thread khác đang sửa, dữ liệu snapshot có thể không đại diện cho một trạng thái hợp lệ. Cần locking, phiên bản hoặc transaction ở lớp ngoài khi thích hợp.

## 18. Đánh đổi khi đưa phong cách hàm vào OOP

Một thiết kế kết hợp tốt không buộc mọi object trở thành record bất biến hoặc mọi thay đổi phải copy toàn bộ đồ thị dữ liệu.

| Mục tiêu | Lợi ích của phương thức thuần | Chi phí / điều cần cân nhắc |
| --- | --- | --- |
| Kiểm thử | Không cần mock DB/clock cho lõi | Phải tách đầu vào môi trường ra trước |
| Suy luận | Kết quả phụ thuộc giá trị, ít state ẩn | Cần xác định invariant và hợp đồng |
| Đồng thời | Bớt race do mutable shared state | Phụ thuộc dữ liệu lồng, công bố object và I/O |
| Refactor | Dễ hợp thành hoặc di chuyển phép tính | Object mới có thể làm tăng cấp phát |
| Lưu trữ | Có thể lưu snapshot/trạng thái mới | ORM/entity lifecycle và transaction cần adapter |
| Hiệu năng | Mutation cục bộ vẫn có thể tối ưu | Persistent structures/cache có chi phí riêng |
| Domain model | Quy tắc gần dữ liệu liên quan | Không nên nhồi mọi nghiệp vụ vào một class |
| Tích hợp bên ngoài | Ranh giới hiệu ứng rõ | Cần code điều phối, lỗi, retry và commit |

### 18.1. Khi nào giữ mutable object là hợp lý?

- Bộ đệm tạm khi parse hoặc thu thập dữ liệu với ownership rõ ràng.
- Một builder chưa công bố ra ngoài.
- Một aggregate mutable được transaction bảo vệ và có phương thức quyết định thuần được tách riêng.
- Cấu trúc hiệu năng cao với vòng đời ngắn và concurrency contract minh bạch.

Điểm đáng tránh không phải **tất cả phép gán**, mà là **state ẩn/được chia sẻ khiến kết quả nghiệp vụ khó kiểm chứng**.

### 18.2. Không ép mô hình thành “anemic object” hoặc “god object”

Nếu mọi phương thức chỉ là getter, còn tất cả quy tắc nghiệp vụ đổ vào một service khổng lồ, OOP mất lợi ích **đóng gói invariant**. Ngược lại, nếu một entity tự gọi hàng chục repository và gateway trong mọi phương thức, lõi nghiệp vụ phụ thuộc quá nhiều hạ tầng.

Hướng cân bằng:

- Value object giữ invariant và các phép tính thuộc chính giá trị đó.
- Domain service thuần phối hợp nhiều giá trị khi quy tắc không thuộc riêng một object.
- Application service điều phối I/O và transaction.
- Adapter thực thi chi tiết hạ tầng.

## 19. Chương trình Java 17+ hoàn chỉnh: giỏ hàng và quyết định checkout

Chương trình sau minh họa một mô hình OOP chứa **phương thức thuần** và một hàm điều phối quyết định thuần. Đặt nguyên đoạn vào tệp `PureMethodsDemo.java` rồi biên dịch với JDK 17+.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class PureMethodsDemo {

    record LineItem(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        LineItem {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException("SKU rỗng");
            }
            if (unitPriceCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Giá hoặc số lượng không hợp lệ"
                );
            }
        }

        long totalCents() {
            return Math.multiplyExact(
                unitPriceCents, quantity
            );
        }
    }

    record Cart(List<LineItem> items) {
        Cart {
            items = List.copyOf(items);
        }

        Cart added(LineItem item) {
            Objects.requireNonNull(item, "item");

            List<LineItem> next = new ArrayList<>(items);
            next.add(item);

            return new Cart(next);
        }

        boolean containsSku(String sku) {
            Objects.requireNonNull(sku, "sku");

            return items.stream()
                .anyMatch(item -> item.sku().equals(sku));
        }

        long totalCents() {
            long sum = 0L;
            for (LineItem item : items) {
                sum = Math.addExact(
                    sum, item.totalCents()
                );
            }
            return sum;
        }
    }

    record Customer(String id, boolean member) {
        Customer {
            Objects.requireNonNull(id, "id");
            if (id.isBlank()) {
                throw new IllegalArgumentException(
                    "id rỗng"
                );
            }
        }
    }

    record DiscountPolicy(int percent) {
        DiscountPolicy {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException(
                    "Phần trăm phải từ 0 đến 100"
                );
            }
        }

        long discountCents(long totalCents) {
            if (totalCents < 0) {
                throw new IllegalArgumentException(
                    "Tổng tiền âm"
                );
            }

            // Chọn quy tắc làm tròn xuống theo phép chia nguyên.
            // Với số rất lớn, Math.multiplyExact ném lỗi overflow.
            return Math.multiplyExact(
                totalCents, percent
            ) / 100L;
        }
    }

    record Quote(
        long beforeDiscountCents,
        long discountCents,
        long payableCents
    ) {}

    sealed interface CheckoutDecision
        permits Accepted, Refused {}

    record Accepted(Quote quote)
        implements CheckoutDecision {}

    record Refused(String reason)
        implements CheckoutDecision {}

    static Quote quote(
        Cart cart,
        Customer customer,
        DiscountPolicy policy
    ) {
        Objects.requireNonNull(cart, "cart");
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(policy, "policy");

        long before = cart.totalCents();

        long discount = customer.member()
            ? policy.discountCents(before)
            : 0L;

        long payable = Math.subtractExact(
            before, discount
        );

        return new Quote(before, discount, payable);
    }

    static CheckoutDecision decideCheckout(
        Cart cart,
        Customer customer,
        DiscountPolicy policy,
        long availableCreditCents
    ) {
        if (availableCreditCents < 0) {
            return new Refused("Số dư không hợp lệ");
        }

        if (cart.items().isEmpty()) {
            return new Refused("Giỏ hàng rỗng");
        }

        Quote q = quote(cart, customer, policy);

        if (q.payableCents() > availableCreditCents) {
            return new Refused("Không đủ số dư");
        }

        return new Accepted(q);
    }

    static void check(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Cart empty = new Cart(List.of());

        LineItem book = new LineItem(
            "BOOK", 15_000L, 2
        );
        LineItem pen = new LineItem(
            "PEN", 20_000L, 1
        );

        // Tạo giá trị mới, giữ nguyên giỏ cũ.
        Cart oneItem = empty.added(book);
        Cart cart = oneItem.added(pen);

        check(empty.items().isEmpty(),
            "Giỏ ban đầu không được bị sửa");

        check(oneItem.totalCents() == 30_000L,
            "Sai tổng một dòng");
        check(cart.totalCents() == 50_000L,
            "Sai tổng giỏ");
        check(cart.containsSku("BOOK"),
            "Thiếu SKU BOOK");

        Customer member = new Customer("u-1", true);
        DiscountPolicy policy = new DiscountPolicy(10);

        Quote q = quote(cart, member, policy);

        check(q.beforeDiscountCents() == 50_000L,
            "Sai số tiền trước giảm");
        check(q.discountCents() == 5_000L,
            "Sai chiết khấu");
        check(q.payableCents() == 45_000L,
            "Sai số tiền phải trả");

        // Cùng đầu vào, kết quả value object giống nhau.
        check(q.equals(quote(cart, member, policy)),
            "Quote phải có kết quả xác định");

        CheckoutDecision accepted = decideCheckout(
            cart, member, policy, 45_000L
        );

        CheckoutDecision refused = decideCheckout(
            cart, member, policy, 40_000L
        );

        check(accepted instanceof Accepted,
            "Đủ tín dụng phải được chấp nhận");
        check(refused instanceof Refused,
            "Thiếu tín dụng phải bị từ chối");

        // I/O chỉ nằm ở lớp ngoài này.
        System.out.println(q);
        System.out.println(accepted);
        System.out.println(refused);
        System.out.println("Cart cũ: " + empty.items());
    }
}
```

Đầu ra đại diện:

```text
Quote[beforeDiscountCents=50000, discountCents=5000, payableCents=45000]
Accepted[quote=Quote[beforeDiscountCents=50000, discountCents=5000, payableCents=45000]]
Refused[reason=Không đủ số dư]
Cart cũ: []
```

### 19.1. Phân tích tính thuần của các phương thức

| Phương thức | Kết quả | Tính chất |
| --- | --- | --- |
| `LineItem.totalCents()` | `long` | Đọc trường bất biến và dùng số học xác định |
| `Cart.added(item)` | `Cart` mới | Không sửa receiver hoặc item |
| `Cart.containsSku(sku)` | `boolean` | Query từ snapshot danh sách |
| `Cart.totalCents()` | `long` | Chỉ tính toán trên các dòng hàng |
| `DiscountPolicy.discountCents(total)` | `long` | Chính sách giá với tham số tường minh |
| `quote(cart, customer, policy)` | `Quote` | Phối hợp các giá trị bất biến |
| `decideCheckout(..., availableCreditCents)` | `CheckoutDecision` | Quyết định theo snapshot số dư đã truyền |
| `main` | `void` | Kiểm thử và in ra console; có hiệu ứng |

Các phương thức trên có thể ném exception với đầu vào sai hoặc tràn số theo các điều kiện đã định nghĩa. Trong phạm vi giá trị hợp lệ, chúng không đọc hay sửa tài nguyên ngoài.

### 19.2. Vì sao `availableCreditCents` là tham số?

Trong ứng dụng thật, số dư cần lấy từ repository/gateway và có thể thay đổi bất kỳ lúc nào. Bằng cách truyền snapshot của nó vào `decideCheckout`, ta tách:

```text
Lấy số dư hiện tại (I/O)
          ↓
availableCreditCents
          ↓
decideCheckout(...)  (pure)
          ↓
Accepted | Refused
          ↓
Kiểm tra lại / ghi giao dịch / trừ số dư (I/O)
```

Chương trình **không** tự thực hiện giao dịch thanh toán; nó chỉ diễn đạt quyết định. Nếu chấp nhận đơn hàng, lớp ngoài còn cần cơ chế nhất quán và idempotency để tránh trừ tiền hai lần hoặc dùng snapshot đã hết hạn.

### 19.3. Giới hạn chủ đích của ví dụ

- Giảm giá tính bằng **phần trăm nguyên** và chia nguyên (làm tròn xuống). Hợp đồng thương mại thực cần quy tắc làm tròn cụ thể.
- `Math.multiplyExact` và `Math.addExact` ném exception khi vượt miền `long`; hệ thống thật có thể cần giới hạn giá trị hoặc dùng `BigDecimal`.
- `LineItem` không kiểm tra trùng SKU giữa các dòng. Đó là quyết định miền: giữ nhiều dòng hay gộp sản phẩm.
- `Quote` không có mã tiền tệ; ứng dụng nhiều loại tiền cần value object `Money` chặt chẽ hơn.
- `Accepted` trong ví dụ chỉ có nghĩa **đủ điều kiện theo số dư đầu vào**, không có nghĩa ngân hàng đã xử lý thành công.
- Ví dụ không có database/HTTP, do đó không thay thế kiểm thử tích hợp và transaction.

## 20. Kiểm thử phương thức thuần bằng ví dụ và tính chất

Phương thức thuần dễ kiểm thử vì ta chỉ cần **tạo dữ liệu đầu vào và so sánh kết quả**, không cần khởi tạo hạ tầng cho lõi.

### 20.1. Kiểm thử phép tính trên value object

```java
LineItem item = new LineItem("A", 1_000L, 3);

check(item.totalCents() == 3_000L,
    "Sai tổng dòng hàng");
```

Bài test không cần mock `Clock` hay `Database` vì phương thức không dùng chúng.

### 20.2. Kiểm tra không sửa receiver

```java
Cart original = new Cart(List.of());
Cart updated = original.added(
    new LineItem("A", 2_000L, 1)
);

check(original.items().isEmpty(),
    "original bị thay đổi");
check(updated.items().size() == 1,
    "updated phải có một item");
```

Khi mô hình dùng giá trị bất biến, dạng kiểm thử này giúp xác nhận **tính không can thiệp** (*non-interference*).

### 20.3. Kiểm tra tính xác định

```java
Quote first = quote(cart, customer, policy);
Quote second = quote(cart, customer, policy);

check(first.equals(second),
    "Cùng đầu vào phải tạo cùng quote");
```

Đẳng thức `equals` thích hợp cho record giá trị. `first == second` không cần true, vì phép tính có thể tạo hai object riêng.

### 20.4. Kiểm thử thuộc tính tổng hàng

Với những giỏ và dòng hàng có giá trị nằm trong miền không tràn:

```text
total(cart.added(item))
    =
total(cart) + item.totalCents()
```

Có thể dùng property-based testing để tạo nhiều bộ dữ liệu và kiểm tra thuộc tính này. Cần hạn chế miền để tránh overflow hoặc xác định kỳ vọng exception khi tràn.

### 20.5. Kiểm tra biên và lỗi

Những trường hợp nên có:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Giỏ rỗng | `totalCents() == 0`; checkout từ chối |
| Dòng hàng có quantity = 0 | Constructor từ chối |
| Giá âm | Constructor từ chối |
| SKU null/rỗng | Constructor từ chối |
| Tổng vượt `long` | Phép cộng/nhân `Math.*Exact` báo overflow |
| Khách không phải thành viên | Không hưởng chính sách giảm giá thành viên |
| Số dư bằng số tiền phải trả | Đủ điều kiện theo quy tắc `>=` |
| Số dư thấp hơn đúng một cent | Bị từ chối |
| Danh sách đầu vào bị sửa sau khi tạo Cart | Cart không thay đổi vì `List.copyOf` |
| Gọi `quote` nhiều lần trên cùng input | Kết quả bằng nhau theo giá trị |

### 20.6. Mock còn cần ở đâu?

Khi kiểm thử `ApplicationService` gọi `Repository`/`Clock`/`Gateway`, có thể dùng fake hoặc mock để kiểm soát I/O. Nhưng đừng kéo dependency hạ tầng vào test của value object thuần chỉ vì codebase đang tổ chức theo OOP.

**Cấu trúc test hợp lý:** nhiều unit test cho quy tắc thuần, một số integration test cho adapter và các kịch bản transaction/thực thi thật.

## 21. Những nhầm lẫn phổ biến

1. **“Phương thức instance không bao giờ thuần vì có `this`.”** Sai. `this` có thể được hiểu như một đầu vào ngầm bất biến.
2. **“Chỉ `static` method mới là hàm thuần.”** Sai. Query/transformation trên value object bất biến vẫn thuần.
3. **“Getter không có setter là thuần.”** Chưa chắc. Nó có thể đọc state mutable, cấu hình global hoặc một object lồng mutable.
4. **“Một lớp `final` tự động bất biến.”** Sai. `final` không cấm sửa object mà trường tham chiếu đang trỏ tới.
5. **“`record` bảo đảm bất biến sâu.”** Sai. Record có thể mang `List` hoặc `StringBuilder` mutable.
6. **“Trả `Collections.unmodifiableList` luôn tạo snapshot.”** Sai. Nó có thể chỉ là view qua một list mutable.
7. **“Phương thức thuần tuyệt đối không được dùng vòng lặp hoặc biến local thay đổi.”** Sai. Mutation cục bộ không lộ ra ngoài có thể là chi tiết triển khai.
8. **“`cart.added(item)` phải sửa Cart để có ý nghĩa.”** Sai. Nó có thể trả Cart mới, còn Cart cũ không đổi.
9. **“Hai object cùng giá trị phải có `==` true.”** Sai. Value equality và reference identity khác nhau.
10. **“Inject repository làm lời gọi repository thuần.”** Sai. Đảo ngược phụ thuộc không loại bỏ I/O hoặc trạng thái bên ngoài.
11. **“Truyền `Clock` vào mọi domain method là đủ để có tính thuần.”** Chưa đủ: gọi `clock.instant()` vẫn đọc trạng thái; truyền `Instant now` đã lấy ở lớp ngoài rõ hơn.
12. **“Phương thức chỉ đọc database không gây side effect nên thuần.”** Sai theo nghĩa mạnh: kết quả phụ thuộc trạng thái môi trường có thể thay đổi và truy vấn có thể thất bại.
13. **“Một snapshot bất biến làm commit trở nên nguyên tử.”** Sai. Tính nhất quán transaction và kiểm soát tranh chấp vẫn cần được thiết kế.
14. **“Ném exception đồng nghĩa chắc chắn có tác dụng phụ.”** Không đúng theo cách phân loại đơn giản; exception có thể là kết quả lỗi xác định bởi input, nhưng ảnh hưởng đến tính toàn phần và quy luật thay thế.
15. **“Có cache là luôn nhanh và an toàn.”** Sai. Cache mutable có thể tạo race, trạng thái ẩn và làm tăng chi phí quản lý.
16. **“Dùng Stream hoặc method reference khiến callback tự động thuần.”** Sai. Callback có thể ghi log, sửa list hoặc gọi API.
17. **“Pure method chỉ phù hợp cho value object, không thể dùng trong entity.”** Sai. Snapshot bất biến của entity vẫn có thể có phương thức quyết định thuần.
18. **“Bất biến nghĩa là không được phép đổi trạng thái nghiệp vụ.”** Sai. Có thể mô hình hóa trạng thái tiếp theo thành một giá trị mới.
19. **“Kết quả thuần miễn là luôn giống nhau trong một lần chạy.”** Chưa đủ. Phải xét cùng đầu vào qua lịch sử trạng thái và các phụ thuộc ẩn.
20. **“FP và OOP nhất thiết đối lập.”** Sai. Chúng giải quyết các khía cạnh khác nhau và có thể kết hợp trong một kiến trúc nhất quán.

## 22. Bài tập thực hành

**Bài 1 — Phân loại.** Xác định phương thức nào có thể thuần: `record Point(...).distanceSquared()`, `counter.incrementAndGet()`, `repository.findById(id)`, `config.getCurrentMode()` từ object mutable, và `new Price(...).plus(other)`.

**Bài 2 — Receiver là input.** Viết chữ ký khái niệm của `rectangle.area()` và `rectangle.scaled(factor)` khi receiver bất biến. Vì sao không bắt buộc đổi chúng thành static method?

**Bài 3 — final và record.** Một record `Team(List<Member> members)` giữ list mutable caller truyền vào. Chỉ ra hai đường mà dữ liệu bên trong Team có thể đổi. Đề xuất cách hạn chế aliasing.

**Bài 4 — Chuyển mutator thành transformation.** Có `MutableCart.add(LineItem)` sửa state. Viết `Cart.added(LineItem)` trả Cart mới và chứng minh giỏ cũ không bị sửa.

**Bài 5 — Mutation cục bộ.** Vì sao phương thức tính tổng bằng vòng `for` và biến `sum` có thể thuần, còn dùng `input.add(...)` không thuần?

**Bài 6 — Đồng hồ.** Chuyển `boolean isExpired() { return Instant.now().isAfter(expiresAt); }` thành một phương thức có thời gian tường minh. Chỗ nào trong ứng dụng có trách nhiệm gọi `Clock.instant()`?

**Bài 7 — Dependency injection.** Một domain service inject `InventoryRepository` và gọi `countAvailable(sku)`. Nó có thuần không? Làm thế nào tách quyết định kiểm tra tồn kho thành phép tính thuần?

**Bài 8 — Value equality.** Hai `Money(1000,"VND")` khác instance nhưng cùng thành phần. So sánh `equals` và `==`, nêu phép so sánh nào thích hợp cho kiểm thử giá trị nghiệp vụ.

**Bài 9 — Exception và kiểu kết quả.** Một phép chia nhận `(a,b)` có thể gặp `b == 0`. Viết hàm trả một sealed result hai biến thể thay vì để lỗi nghiệp vụ không được biểu diễn.

**Bài 10 — Stream.** Cho `List<Product>` gồm record với `active`. Viết pipeline lọc bằng `Product::active`. Nếu `Product` là class mutable và thread khác có thể đổi `active`, điều gì thay đổi trong lập luận về tính thuần?

**Bài 11 — Caching.** Một object bất biến về dữ liệu đầu vào nhưng dùng `cachedTotal` mutable để memoize. Hãy nêu ít nhất ba rủi ro liên quan đến quan sát, thread-safety và nhất quán.

**Bài 12 — Functional core.** Một service gọi `gateway.currentCredit(id)`, `cart.totalCents()` rồi `gateway.charge(...)`. Tách phần nào thành pure decision và phần nào giữ trong imperative shell? Điều gì cần kiểm soát khi số dư đổi giữa kiểm tra và charge?

**Bài 13 — Thuộc tính.** Với `Cart.added(item)` và `Cart.totalCents()`, viết một thuộc tính đại số có thể dùng property-based testing. Nêu miền đầu vào để tránh overflow.

**Bài 14 — Thiết kế tradeoff.** Hệ thống đang dùng một aggregate mutable được transaction bảo vệ. Có nhất thiết chuyển ngay tất cả state thành immutable record không? Đề xuất cách thêm các phương thức thuần mà vẫn giữ ranh giới transaction.

**Bài 15 — Kiểm thử.** Viết ít nhất sáu ca test cho `DiscountPolicy.discountCents` và `decideCheckout`, gồm số dư bằng ngưỡng, thiếu một cent, giỏ rỗng, discount 0%, discount 100% và overflow.

**Bài 16 — Lỗi mô hình.** Một `OrderView` ghi `System.out.println` trong `format()`. Vì sao `format()` không thuần? Đề xuất hai bước tách format dữ liệu và thực thi hiển thị.

### Gợi ý đáp án

- **Bài 1:** `Point.distanceSquared` và `Price.plus` có thể thuần khi receiver/đầu vào bất biến và chỉ làm phép tính; `incrementAndGet` sửa state; truy vấn repository hoặc config mutable phụ thuộc state ngoài.
- **Bài 2:** `area : Rectangle → long`, `scaled : (Rectangle, factor) → Rectangle` theo cách xem `this` là tham số ngầm; instance method vẫn giữ tính gắn kết của mô hình.
- **Bài 3:** Caller có thể sửa list gốc, hoặc sửa list nhận qua accessor; với phần tử mutable còn có sửa state lồng. Dùng `List.copyOf` trong constructor và value object bất biến cho từng `Member`.
- **Bài 4:** Tạo list mới từ `cart.items()`, thêm phần tử, trả `new Cart(next)`; assert danh sách của cart cũ không đổi.
- **Bài 5:** `sum` là biến local không lộ ra ngoài; `input.add` sửa object thuộc caller và tạo hiệu ứng quan sát được.
- **Bài 6:** `isExpiredAt(Instant now)` chỉ đọc `expiresAt` và `now`; application service đọc Clock rồi truyền giá trị đó xuống.
- **Bài 7:** Không, lời gọi repository phụ thuộc dữ liệu ngoài. Lớp ngoài lấy `availableQuantity` hoặc snapshot, domain method thuần so với `requestedQuantity`.
- **Bài 8:** Hai object có thể `equals == true` nhưng `== == false`; kiểm thử value object dùng `equals`.
- **Bài 9:** `sealed interface Division permits Quotient, DivideByZero` và hàm trả `DivideByZero` nếu mẫu bằng 0, hoặc `Quotient` nếu hợp lệ; xem thêm overflow.
- **Bài 10:** `products.stream().filter(Product::active).toList()`; nếu state mutable, kết quả có thể phụ thuộc vào lịch mutation và thread interleaving.
- **Bài 11:** Cache tạo mutation nội bộ, có nguy cơ race khi nhiều thread cùng tính, có thể stale nếu input lồng mutable, và có thể đổi thời điểm/chi phí/ngoại lệ.
- **Bài 12:** Lấy credit, charge và commit thuộc shell; `decideCheckout(cart,customer,policy,availableCredit)` là lõi thuần; khi commit cần transaction, versioning hoặc idempotency.
- **Bài 13:** `total(cart.added(item)) == total(cart) + item.totalCents()` khi các phép cộng/nhân không tràn; kiểm thử cart và item hợp lệ.
- **Bài 14:** Không cần viết lại toàn bộ. Có thể tạo snapshot nhất quán, tách policy tính trên snapshot và thực thi mutation/commit trong transaction hiện có.
- **Bài 15:** Test zero discount, full discount, ngưỡng đủ tín dụng, thiếu một cent, giỏ rỗng, giá trị rất lớn làm `Math.multiplyExact` báo overflow; bổ sung invariant của chính sách.
- **Bài 16:** `println` là I/O. `format(view) → String` ở lõi; `print(String)` hoặc adapter UI ở lớp ngoài.

## Kết luận

**Một phương thức không mất tính thuần chỉ vì nó nằm trong một object.** Khi receiver được xem như một đầu vào tường minh về mặt ngữ nghĩa, dữ liệu của nó bất biến và phương thức chỉ tạo kết quả từ các giá trị đã nhận, ta có thể sử dụng đầy đủ lợi ích của FP trong một mô hình OOP: suy luận theo giá trị, kiểm thử độc lập, hợp thành phép biến đổi và giảm phụ thuộc trạng thái ẩn.

Cách tích hợp thực tế là đặt **invariant và phép tính liên quan dữ liệu** vào value object, dùng **phương thức tạo trạng thái mới** thay cho mutation không cần thiết, truyền **thời gian/cấu hình/snapshot** như dữ liệu, và tách **lõi quyết định thuần** khỏi các thao tác I/O, transaction hoặc giao tiếp bên ngoài. Đồng thời cần hiểu rõ giới hạn của `final`, `record`, copy nông, overflow, caching và đồng thời; không coi bất biến là giải pháp tự động cho mọi vấn đề. Thiết kế tốt không phải chọn FP thay OOP, mà là kết hợp **đóng gói đúng trách nhiệm của đối tượng** với **tính dễ suy luận của các hàm thuần**.
