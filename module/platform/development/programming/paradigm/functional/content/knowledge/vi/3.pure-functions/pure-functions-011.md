# Nhận diện tác dụng phụ bị che giấu trong getter, callback và pipeline

Trong Java, một lời gọi có hình thức rất “hiền lành” như `user.getName()`, `products.stream().map(Product::getPrice)` hay `optional.map(this::normalize)` có thể che giấu nhiều công việc ngoài phép tính: đọc database, truy cập bộ nhớ đệm, ghi log, thay đổi biến đếm, mở kết nối, phát sự kiện hoặc sửa một đối tượng dùng chung. Nếu chỉ nhìn vào tên `get`, `map`, `filter` hoặc ký hiệu lambda `->` để kết luận chúng thuần, ta có thể tạo ra những lỗi khó tái hiện, đặc biệt khi trì hoãn đánh giá, dùng cache hoặc chuyển pipeline sang song song.

**Tính thuần** (*purity*) đòi hai điều kiện theo hợp đồng quan sát: (1) với cùng giá trị đầu vào hợp lệ, kết quả không phụ thuộc trạng thái ngoài ẩn; (2) lời gọi không gây tác dụng phụ quan sát được. Vì vậy, một phương thức **không sửa gì** vẫn có thể không thuần nếu nó đọc thời gian hoặc trạng thái mutable; một hàm **luôn trả cùng số** vẫn không thuần nếu nó gửi email hoặc cập nhật metrics.

Bài này thuộc chương **Tính thuần khiết** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ dùng góc nhìn lập trình hàm — giá trị bất biến, hàm thuần, hàm bậc cao, hợp thành, lazy evaluation và tách hiệu ứng — để nhận diện ba nơi dễ bỏ sót tác dụng phụ nhất trong code Java: **getter, callback và pipeline**. Những khái niệm `map`/`flatMap` của Functor/Monad được nhắc tới như công cụ hợp thành, không phải bằng chứng rằng mọi callback truyền vào đều thuần.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao tên phương thức, getter, lambda và Stream không quyết định tính thuần.
2. Nhận diện **đọc phụ thuộc trạng thái**, **ghi trạng thái**, **I/O**, **điều khiển ẩn** và **rò rỉ tham chiếu mutable**.
3. Phân tích call graph để tìm tác dụng phụ trong getter lồng nhau, mapping function, comparator, predicate và collector.
4. Phân biệt getter đọc giá trị bất biến với getter đọc cache, lazy-load ORM, clock, network hoặc trạng thái có thể thay đổi.
5. Phân biệt **effect xảy ra khi tạo callback**, **khi gọi callback** và **khi terminal operation kích hoạt pipeline**.
6. Giải thích các bẫy của lazy evaluation, short-circuit, `count`, `peek`, `findFirst` và thao tác Stream có trạng thái.
7. Tránh mutation của biến capture, list dùng chung và counter trong pipeline song song.
8. Dùng `map`, `filter`, `reduce`, `collect` đúng vai trò, nhất là khi thao tác có side effect.
9. Tách **effectful boundary** khỏi logic thuần bằng snapshot, value object, port/adapter hoặc lệnh bất biến.
10. Xây kiểm thử xác minh kết quả và **các hiệu ứng quan sát được**, không chỉ kiểm tra output.
11. Nhận diện các đánh đổi thực tế: caching nội bộ, performance, audit/logging, transaction, thread safety, resource lifecycle.
12. Thực hành refactor một pipeline có getter và callback không thuần thành các bước rõ trách nhiệm.

## 2. Bản đồ tác dụng phụ ẩn

Một biểu thức trông như phép biến đổi dữ liệu có thể đi qua nhiều lớp:

```mermaid
flowchart LR
  A["List / Stream"] --> B["map(Product::getPrice)"]
  B --> C["Product.getPrice()"]
  C --> D{"Bên trong getter?"}
  D --> E["Đọc giá trị bất biến"]
  D --> F["Đọc cache/DB/clock"]
  D --> G["Làm mới cache, ghi log"]
  D --> H["Trả tham chiếu mutable"]
```

Nhìn ở mức chữ ký `getPrice()` chưa thể biết getter thuộc nhánh nào. Một mapper `product -> product.getPrice() * 2` cũng chưa chắc là pure function nếu `getPrice()` phụ thuộc môi trường.

Bảng phân loại thực dụng:

| Loại | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| Đọc trạng thái ẩn | `config.currentRate()` | Cùng args có thể cho output khác |
| Ghi trạng thái ẩn | `counter.incrementAndGet()` | Thay đổi state bên ngoài |
| I/O | `repository.findById(...)`, log, HTTP | Phụ thuộc/chỉnh môi trường |
| Rò tham chiếu mutable | `getItems()` trả list gốc | Caller có thể đổi dữ liệu ngoài |
| Tác dụng điều khiển | Ném exception, block, hủy luồng | Thay đổi dòng thực thi, timing |
| Tài nguyên có vòng đời | `Files.lines(path)`, cursor | Cần đóng resource và chịu lỗi |
| Mutation cục bộ kín | `ArrayList` nội bộ rồi trả snapshot | Không nhất thiết là side effect theo giá trị |
| Cấp phát object cục bộ | `new Point(...)` | Không tự là tác dụng phụ miền; identity có thể được quan sát |

Không nên đánh đồng **mọi thao tác nội bộ** với tác dụng phụ ở cấp hợp đồng miền. Nhưng cũng không được bỏ qua **đọc trạng thái ngoài** chỉ vì không có setter.

## 3. Hai câu hỏi luôn phải hỏi

Để đánh giá lời gọi `f(x)`, thử hai câu hỏi độc lập:

**Câu hỏi A — Đầu ra chỉ phụ thuộc input?** Nếu chạy `f(x)` lần nữa khi môi trường thay đổi, kết quả có còn tương đương theo giá trị?

**Câu hỏi B — Có tác dụng phụ quan sát được?** Có state ngoài, log, network, database, listener, số lần gọi, thread-local hoặc tài nguyên nào bị thay đổi không?

```java
static int square(int x) {
    return x * x;
}

static int squareAndLog(int x) {
    System.out.println("Computing " + x);
    return x * x;
}

static long currentTime() {
    return System.currentTimeMillis();
}
```

- `square` chỉ tính theo input và không có hiệu ứng ngoài: thuần theo hợp đồng số học Java.
- `squareAndLog` trả cùng giá trị nhưng vẫn in ra console: **không thuần**.
- `currentTime` không ghi state nhưng kết quả phụ thuộc đồng hồ: **không thuần**.

Đừng trả lời “pure vì không có lệnh gán” hoặc “pure vì là lambda” — cả hai đều thiếu căn cứ.

## 4. Getter thuần: chỉ đọc dữ liệu ổn định

Getter đơn giản từ một value object bất biến có thể được xem là thuần theo ngữ nghĩa giá trị:

```java
record Money(long cents, String currency) {
    Money {
        if (cents < 0 || currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Invalid money");
        }
    }
}

Money amount = new Money(1500L, "VND");

System.out.println(amount.cents());    // 1500
System.out.println(amount.currency()); // VND
```

Ở đây hai component là `long` và `String` bất biến. Không có callback ẩn, I/O hoặc object mutable được trả ra.

Một class Java thường cũng có thể có getter thuần:

```java
final class PersonValue {
    private final String name;

    PersonValue(String name) {
        this.name = java.util.Objects.requireNonNull(name);
    }

    String getName() {
        return name;
    }
}
```

Điều cốt yếu **không phải tên `get` hay từ khóa `record`**, mà là:

- Dữ liệu trả về có ổn định không?
- Receiver và toàn bộ đường tham chiếu liên quan có trạng thái mutable không?
- Method có gọi thêm code có hiệu ứng không?
- Có observable behavior nào ngoài giá trị kết quả không?

## 5. Getter đọc trạng thái mutable: không còn là phép ánh xạ cố định

```java
final class Product {
    private long priceCents;

    Product(long priceCents) {
        this.priceCents = priceCents;
    }

    long getPriceCents() {
        return priceCents;
    }

    void setPriceCents(long value) {
        priceCents = value;
    }
}
```

Bản thân `getPriceCents` không ghi gì, nhưng với **cùng tham chiếu `Product`**, giá có thể đổi:

```java
Product product = new Product(1000L);

System.out.println(product.getPriceCents()); // 1000
product.setPriceCents(900L);
System.out.println(product.getPriceCents()); // 900
```

Đây không nhất thiết là “getter gây side effect”; chính xác hơn, getter **đọc dữ liệu có thể thay đổi** và phép tính dùng nó **phụ thuộc vào trạng thái không được biểu diễn như giá trị bất biến**.

Nếu truyền object cho một hàm:

```java
static long discounted(Product product) {
    return product.getPriceCents() * 9 / 10;
}
```

thì kết quả phụ thuộc state hiện thời của `product`. Trong logic miền, thường nên chuyển thành snapshot:

```java
record ProductSnapshot(long priceCents) {}

static long discounted(ProductSnapshot product) {
    return product.priceCents() * 9 / 10;
}
```

Tạo snapshot từ bean cần được làm tại **ranh giới sở hữu dữ liệu**, với chính sách đọc nhất quán khi có concurrency. Việc đọc từ bean để tạo snapshot **không tự là hàm thuần**; nhưng các tính toán sau đó có thể thuần trên giá trị đã chụp.

## 6. Getter có thể che lazy loading từ ORM

Trong một entity do ORM quản lý, getter trông giống truy cập field nhưng có thể kích hoạt truy vấn khi quan hệ được nạp lười (*lazy loading*).

```java
// Pseudocode minh họa thực thể ORM; không phải Java SE.
@Entity
class OrderEntity {
    @OneToMany(fetch = FetchType.LAZY)
    private List<OrderLineEntity> lines;

    List<OrderLineEntity> getLines() {
        return lines;
    }
}
```

`getLines()` có thể dẫn đến:

- Truy vấn database khi collection được duyệt.
- Phụ thuộc persistence context hoặc transaction còn mở.
- Ngoại lệ nếu phiên làm việc không cho phép lazy loading.
- Chi phí N+1 query nếu gọi trên nhiều entity.
- Thay đổi cache hoặc state nội bộ của ORM.

Không nên kết luận **mọi getter JPA đều tạo truy vấn**: điều đó phụ thuộc mapping, proxy, trạng thái tải và hành vi framework. Nhưng không được coi một getter trên entity ORM là phép đọc thuần chỉ vì tên nó bắt đầu bằng `get`.

### Hệ quả khi dùng Stream

```java
// orders là các entity ORM đang được quản lý.
long total = orders.stream()
    .flatMap(order -> order.getLines().stream())
    .mapToLong(line -> line.getPriceCents())
    .sum();
```

Pipeline có thể phát ra nhiều truy vấn tại thời điểm terminal `sum` chạy. Đọc code phía ngoài không cho thấy các chuyến đi database đang bị che sau `getLines()`.

**Giải pháp phù hợp:** repository/adapter tải một projection hoặc snapshot rõ nhu cầu, trong phạm vi transaction và chiến lược fetch thích hợp, rồi đưa giá trị bất biến cho các phép tính miền. Cách làm này cũng giúp dễ đo và kiểm thử số truy vấn.

## 7. Getter tính toán có cache nội bộ

Một getter đôi khi tính kết quả ở lần đầu rồi ghi cache:

```java
final class Report {
    private final String rawText;
    private Integer cachedLength;

    Report(String rawText) {
        this.rawText = rawText;
    }

    int getLength() {
        if (cachedLength == null) {
            cachedLength = rawText.length(); // Mutation ẩn.
        }
        return cachedLength;
    }
}
```

`getLength` có thể trả cùng số với cùng `rawText`, nhưng lần đầu nó thay đổi `cachedLength`. Điều này là **mutation nội bộ**, không nhất thiết làm thay đổi giá trị miền quan sát được nếu cache đóng gói hoàn toàn và không có race.

Cần tách hai mức đánh giá:

- **Thuần theo nghĩa mạnh về toàn trạng thái:** getter đã sửa state nội bộ, nên không hoàn toàn không có mutation.
- **Giao diện giống hàm thuần theo quan sát giá trị:** nếu cache không lộ ra, không gây hiệu ứng ngoài, không thay đổi lỗi/timing có ý nghĩa hợp đồng và thread-safe theo cách dùng, caller có thể coi kết quả là ổn định theo giá trị.

Đừng dùng nhãn “pure” để **bỏ kiểm tra thread safety**. Hai thread cùng thiết lập `cachedLength` không đồng bộ có thể gây race; trong ví dụ đơn giản cùng ghi một kết quả có thể ít gây sai giá trị, nhưng cache phức tạp có thể hỏng cấu trúc, tái tính hoặc công bố dữ liệu sai.

### Lựa chọn thiết kế

Nếu tính toán rẻ, có thể loại bỏ cache:

```java
int getLength() {
    return rawText.length();
}
```

Nếu đắt và cần cache, giữ implementation trong lớp có **hợp đồng về ownership, đồng bộ và invalidation**. Không coi mọi lazy cache là lỗi kiến trúc, nhưng phải nhận diện nó là stateful behavior.

## 8. Getter có thể chứa logging, metrics và audit

```java
final class Profile {
    private final String name;
    private final java.util.concurrent.atomic.AtomicLong reads =
        new java.util.concurrent.atomic.AtomicLong();

    Profile(String name) {
        this.name = name;
    }

    String getName() {
        reads.incrementAndGet(); // Hiệu ứng quan sát được.
        return name;
    }

    long getReadCount() {
        return reads.get();
    }
}
```

Hai lời gọi `getName()` đều trả cùng `name`, nhưng `reads` khác đi. Nếu sửa pipeline và JVM gọi getter ít lần hơn, số liệu reads sẽ đổi.

**Vấn đề thiết kế:** một getter tên trung lập đang kiêm cả nhiệm vụ đo lường. Người đọc phải biết điều này trước khi dùng getter trong pipeline lười hoặc song song.

Không có yêu cầu mọi API logging/metrics phải bị loại bỏ. Nhưng đừng giấu thao tác bắt buộc cần chạy đúng một lần phía trong một phép biến đổi mà Stream được quyền tối ưu.

### Getter có thể gây blocking

```java
// Dạng minh họa SDK:
String getStatus() {
    return remoteClient.fetchStatus();
}
```

Một getter có thể gọi mạng và chặn thread. Tên `getStatus` không cho người gọi biết latency, failure mode hoặc timeout. API biểu đạt rõ hơn có thể là `fetchStatus()` hoặc `loadStatus()` kèm hợp đồng lỗi và cancellation.

## 9. Getter trả tham chiếu mutable: tác dụng phụ bị chuyển cho caller

Không phải getter nào tạo mutation ngay lúc gọi. Có getter **trao quyền sửa object bên trong**:

```java
import java.util.ArrayList;
import java.util.List;

final class Team {
    private final List<String> names =
        new ArrayList<>(List.of("An"));

    List<String> getNames() {
        return names; // Lộ alias mutable.
    }
}

Team team = new Team();
team.getNames().add("Bình");
```

Tác dụng phụ trong `team.getNames().add(...)` xảy ra qua tham chiếu trả về. Nếu một pipeline chỉ đọc `getNames()` ở lượt đầu nhưng callback khác thay đổi List giữa chừng, kết quả có thể thay đổi hoặc quá trình duyệt thất bại.

Một cách phòng vệ:

```java
List<String> getNames() {
    return List.copyOf(names);
}
```

Nhưng `List.copyOf` chỉ sao chép **cấu trúc**, không sao chép sâu đối tượng phần tử mutable. Nếu phần tử là bean có setter, phải chuyển thành value object hoặc áp dụng hợp đồng ownership khác.

### Getter trả Date cũng có vấn đề tương tự

```java
java.util.Date getUpdatedAt() {
    return updatedAt; // Date mutable có thể bị sửa qua alias.
}
```

Dùng `Instant` bất biến ở mô hình miền, hoặc defensive copy `new Date(updatedAt.getTime())` nếu API buộc dùng `Date`. Đừng đánh đồng “getter không có setter” với “đối tượng caller nhận không thể đổi”.

## 10. Không được bỏ qua phương thức hỗ trợ ẩn phía sau getter

Một getter có thể gọi mapper, formatter, validator hoặc helper khác:

```java
final class Customer {
    private final String name;
    private final CustomerService service;

    Customer(String name, CustomerService service) {
        this.name = name;
        this.service = service;
    }

    String getDisplayName() {
        return service.normalize(name);
    }
}
```

Đoạn này chỉ là **chữ ký minh họa**; `CustomerService` không phải class Java SE. Tính thuần của `getDisplayName()` phụ thuộc vào implementation của `normalize`:

- Nếu `normalize` chỉ trim và format String bất biến, có thể thuần.
- Nếu `normalize` đọc database, Locale mặc định có thể thay đổi, ghi log hoặc cập nhật cache dùng chung, có hiệu ứng/đầu vào ẩn.

**Quy tắc audit:** không dừng ở thân phương thức đầu tiên; phải theo **call graph** đến nơi có trạng thái hoặc I/O, nhất là ở method reference và callback.

## 11. Callback là hành vi được truyền đi, không phải chứng chỉ thuần

Một lambda chỉ là cách cung cấp implementation cho functional interface. Nó có thể thuần:

```java
import java.util.function.Function;

Function<Integer, Integer> square = n -> n * n;
```

Hoặc có thể có side effect:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> counted = n -> {
    calls.incrementAndGet();
    return n * n;
};
```

`Function<T,R>` chỉ quy định **kiểu đầu vào/đầu ra của phương thức chức năng**, không quy định implementation không đọc state ngoài, không ném exception hay không I/O.

### Callback có thể là method reference

```java
import java.util.function.Function;

Function<Customer, String> view = Customer::getDisplayName;
```

Method reference không làm `getDisplayName` thuần. Nó chỉ viết ngắn việc gọi phương thức, vẫn thực thi toàn bộ dependency và tác dụng phụ của getter.

**Thói quen tốt:** khi thấy `map(this::foo)`, `filter(obj::accept)` hoặc `sorted(service::compare)`, hãy **đọc implementation của callback**, không tin vào tên API bên ngoài.

## 12. Capturing lambda có thể đọc hoặc sửa state dùng chung

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

List<Integer> accepted = new ArrayList<>();

Predicate<Integer> predicate = n -> {
    if (n > 0) {
        accepted.add(n); // Mutation bên ngoài.
        return true;
    }
    return false;
};
```

Lúc tạo predicate, biến `accepted` không bị gán lại nên thỏa quy tắc **effectively final** của Java. Nhưng nội dung ArrayList có thể sửa; lambda đã capture **tham chiếu tới object mutable**.

Phân biệt:

- **Variable effectively final:** không gán lại biến local được capture.
- **Object immutable:** trạng thái bên trong object không thể sửa.
- **Pure callback:** đầu ra chỉ phụ thuộc input và callback không có side effect ngoài.

Ba khái niệm trên **không tương đương**.

### Chuyển callback sang pure predicate

```java
Predicate<Integer> isPositive = n -> n > 0;
```

Nếu cần danh sách các số được chấp nhận, dùng kết quả của pipeline thay vì cập nhật list ngoài:

```java
List<Integer> positive = List.of(-2, 1, 3).stream()
    .filter(isPositive)
    .toList(); // Java 16+.
```

Như vậy `filter` chỉ ra quyết định **giữ hay bỏ từng phần tử**, còn terminal operation chịu trách nhiệm tạo kết quả.

## 13. Callback có hiệu ứng đọc cũng không thuần

```java
java.util.function.Predicate<Order> canShip =
    order -> inventoryRepository.hasStock(order.sku());
```

`Order` và `inventoryRepository` là các thành phần minh họa. Predicate này có vẻ chỉ trả boolean, nhưng có thể đọc DB hoặc một kho tồn động.

**Cùng một order value**, phép `test` có thể trả kết quả khác khi tồn kho đổi. Nó không thuần theo giá trị `order`. Nếu chạy song song hoặc gọi nhiều lần, còn có thể tạo nhiều truy vấn.

Thay vì dùng predicate I/O ẩn trong Stream:

1. Tầng biên tải một snapshot tồn kho trong phạm vi nhất quán phù hợp.
2. Chuyển thành dữ liệu bất biến chứa số lượng hoặc trạng thái.
3. Pure predicate nhận cả `order` và `inventorySnapshot`.
4. Khi ghi lệnh xuất kho, tầng hạ tầng kiểm tra lại version/điều kiện nguyên tử.

### Ví dụ input tường minh

```java
record StockSnapshot(String sku, int available) {}

static boolean canShip(int requested, StockSnapshot stock) {
    return requested > 0 && stock.available() >= requested;
}
```

Hàm này không truy cập repository. Nhưng vì tồn kho biến động, việc quyết định giao hàng **không thay thế** kiểm tra và ghi tồn kho một cách nhất quán tại thời điểm thực thi.

## 14. Các callback ẩn không chỉ nằm trong `map`

Rất nhiều API có thể gọi hành vi do ứng dụng cung cấp:

| API / vị trí | Callback | Tác dụng phụ dễ bị giấu |
| --- | --- | --- |
| `Stream.map` | Mapper | Sửa field, log, network |
| `Stream.filter` | Predicate | Query DB cho từng phần tử |
| `Stream.sorted` | Comparator | Cập nhật counter, gọi service |
| `Stream.peek` | Consumer | Audit/log được kỳ vọng chạy đủ |
| `Stream.flatMap` | Mapper trả Stream | Mở file hoặc cursor mới |
| `Stream.reduce` | Accumulator/combiner | Sửa shared state |
| `Collectors.toMap` | Key/value/merge functions | Ghi log, phụ thuộc state |
| `Optional.map` | Mapper | Tạo I/O khi Optional có giá trị |
| `Optional.orElseGet` | Supplier | Gọi mạng khi Optional rỗng |
| `Map.computeIfAbsent` | Mapping function | Tải DB hoặc ghi cache |
| `List.sort` | Comparator | Đọc trạng thái ngoài |
| `CompletableFuture.thenApply` | Function | Side effect ở thread khác |
| `Iterable.forEach` | Consumer | Sửa collection đang duyệt |

Sự xuất hiện của một **functional interface** không tự đảm bảo purity. Tính thuần là thuộc tính **hành vi được cài đặt** và điều kiện sở hữu dữ liệu, chứ không phải tên kiểu.

### Comparator không thuần gây lỗi khó giải thích

```java
// Rủi ro nếu priorityService đọc giá trị biến động:
// products.sort((a, b) ->
//     Integer.compare(
//         priorityService.currentPriority(a),
//         priorityService.currentPriority(b)
//     )
// );
```

Comparator cần so sánh **nhất quán** cho cùng giá trị trong suốt thao tác sắp xếp. Nếu priority đổi giữa các lần gọi, nó có thể vi phạm hợp đồng comparator, tạo kết quả không ổn định hoặc exception tùy thuật toán.

Một cách làm rõ là lấy snapshot priority trước, rồi so sánh các số cố định.

## 15. Khi nào callback thực sự được chạy?

Cần phân biệt **ba thời điểm**:

1. **Tạo callback**: đánh giá biểu thức lambda/method reference, có thể capture receiver hoặc object.
2. **Đăng ký callback**: truyền nó cho Stream, listener, Future hoặc API khác.
3. **Thực thi callback**: API quyết định khi nào, trên thread nào và bao nhiêu lần gọi nó.

```java
import java.util.function.Supplier;

Supplier<String> supplier = () -> {
    System.out.println("Chạy thân lambda");
    return "done";
};

// Chưa có log từ thân lambda.
String value = supplier.get(); // Lúc này mới log.
```

Với một pipeline Stream:

```java
import java.util.stream.IntStream;

var pipeline = IntStream.range(0, 10)
    .map(n -> {
        System.out.println("map " + n);
        return n * 2;
    });

// Đăng ký map chưa duyệt phần tử.
int first = pipeline.findFirst().orElse(-1);
```

Ở Stream tuần tự có `findFirst`, pipeline có thể dừng sớm sau khi nhận phần tử đầu tiên. Không được suy ra callback chắc chắn chạy 10 lần.

### Optional có thời điểm khác

```java
String name = java.util.Optional.of("An")
    .map(s -> {
        System.out.println("normalize");
        return s.toUpperCase();
    })
    .orElse("NONE");
```

`Optional.map` chạy mapper khi Optional có giá trị ngay tại lời gọi `map`. Chỉ vì cả hai API đều tên `map` **không có nghĩa** chúng có cùng lazy semantics.

## 16. Stream là lazy: side effect trong intermediate operation không đáng tin để điều phối

Một Stream thường chỉ mô tả pipeline ở bước trung gian:

```java
import java.util.stream.IntStream;

IntStream stream = IntStream.range(0, 100)
    .filter(n -> n % 2 == 0)
    .map(n -> n * n);

// Cho tới khi có terminal operation, callback chưa chạy.
long count = stream.count();
```

Tuy nhiên, ngay khi có terminal operation cũng **không được kết luận mỗi callback trung gian sẽ chạy đúng một lần cho mọi phần tử**. Stream implementation có thể tối ưu một số bước khi biết kết quả, còn các thao tác như `findFirst`, `limit` và `anyMatch` dừng sớm.

Vì thế, hiệu ứng bắt buộc như “ghi audit cho mọi phần tử”, “gửi event cho mọi record” hay “tăng counter cho từng lần map” **không nên giấu trong các intermediate operations**.

### Stream là đối tượng dùng một lượt

```java
java.util.stream.Stream<String> words =
    java.util.stream.Stream.of("a", "b");

// Đã dùng cho terminal:
long n = words.count();

// Không được tái dùng stream cho terminal khác:
// words.findFirst();
```

Nếu muốn so sánh hai pipeline, tạo **hai Stream mới từ một nguồn có thể tái duyệt** hoặc dùng một supplier xây Stream mới.

## 17. Bẫy `count()`: callback `map` có thể không được gọi

Xét một Stream từ collection có kích thước đã biết:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

long count = List.of(1, 2, 3, 4).stream()
    .map(n -> {
        calls.incrementAndGet(); // Tác dụng phụ ẩn.
        return n * 10;
    })
    .count();

System.out.println(count);       // 4
System.out.println(calls.get()); // Không được dựa vào bằng 4.
```

`map` giữ số phần tử. Khi nguồn có thông tin kích thước và pipeline cho phép, một implementation có thể tính `count` mà **không cần thực thi mapper cho từng phần tử**. Vì vậy, `calls` có thể khác kỳ vọng về “đếm một lần trên mỗi phần tử”.

**Ý chính:** `count` chỉ cam kết trả số phần tử theo ngữ nghĩa Stream, không cam kết thực hiện những side effect vốn không được mô tả trong kết quả dữ liệu.

Không dùng `map` hoặc `peek` làm cơ chế **đếm lượt xử lý bắt buộc**. Nếu yêu cầu là xử lý mọi bản ghi để phát event, hãy thiết kế một pha hiệu ứng tường minh và định nghĩa rõ cách xử lý lỗi, restart và retry.

## 18. `peek` không phải công cụ audit đáng tin

`Stream.peek` thường được dùng để xem dữ liệu khi debug:

```java
import java.util.List;

List<Integer> values = List.of(1, 2, 3);

List<Integer> doubled = values.stream()
    .peek(n -> System.out.println("Before: " + n))
    .map(n -> n * 2)
    .toList();
```

Ví dụ có terminal `toList` cần xây kết quả nên nhiều JVM sẽ gọi `peek` theo đường duyệt tương ứng. Nhưng **hợp đồng của `peek` không phải “gọi mỗi phần tử đúng một lần để phục vụ audit”**.

Các trường hợp đáng lưu ý:

- `limit`, `findFirst`, `anyMatch` có thể dừng sớm.
- Một số phép terminal có thể tối ưu bỏ việc thực thi vài bước.
- Pipeline song song có thể gọi callback trên nhiều thread và theo thứ tự quan sát khác nhau.
- Khi xảy ra exception hoặc cancellation, những callback chưa chạy sẽ không thể được giả định là đã chạy.
- Việc thực thi `peek` không gắn nguyên tử với ghi database hay gửi message.

### Thay audit bằng thao tác có hợp đồng

Nếu yêu cầu ghi một audit record cho mỗi lệnh đã xử lý, **đừng giấu việc đó trong phép biến đổi**. Tầng application service nên quyết định rõ:

```text
1. Đọc và kiểm tra input
2. Tính quyết định thuần
3. Ghi transaction
4. Phát/ghi audit theo hợp đồng nhất quán
5. Xử lý retry, idempotency và failure
```

Nếu audit phải nguyên tử với transaction, hãy cân nhắc kỹ thuật như lưu audit cùng transaction hoặc outbox pattern tùy hạ tầng. Một callback `peek` không thể tạo bảo đảm nguyên tử đó.

## 19. Short-circuit làm số lần gọi callback thay đổi

Các terminal operations như `findFirst`, `findAny`, `anyMatch`, `allMatch` và `noneMatch` thường có khả năng **dừng sớm** khi đủ thông tin.

```java
import java.util.List;

boolean exists = List.of(1, 2, 3, 4, 5).stream()
    .anyMatch(n -> n > 2);

System.out.println(exists); // true
```

Với Stream tuần tự và predicate thuần, việc dừng khi gặp giá trị thỏa điều kiện **không làm sai kết quả**. Nhưng nếu predicate có side effect:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> visited = new ArrayList<>();

boolean found = List.of(1, 2, 3, 4, 5).stream()
    .anyMatch(n -> {
        visited.add(n);
        return n > 2;
    });
```

`visited` không phải danh sách “mọi input đã được xử lý theo nghĩa nghiệp vụ”. Nó chỉ ghi nhận các lượt callback tình cờ xảy ra trong quá trình đánh giá.

### `findAny` và `findFirst` không giống nhau

`findFirst` cố gắng tôn trọng encounter order nếu Stream có thứ tự; `findAny` cho phép chọn một phần tử bất kỳ, hữu ích trong một số trường hợp song song. Dùng callback có side effect rồi suy ra thứ tự từ `findAny` là đặc biệt nguy hiểm.

### `limit` không phải giới hạn số lần gọi toàn pipeline trong mọi trường hợp

`limit(n)` giới hạn số phần tử kết quả từ một giai đoạn; khi kết hợp với filter, nguồn không có thứ tự hoặc parallel, số phần tử cần kiểm tra phía trước có thể vượt `n`. Không dựa vào `limit(10)` để khẳng định một callback phía trước chỉ thực thi đúng 10 lần.

## 20. `flatMap` có thể che hiệu ứng tạo và đóng tài nguyên

`flatMap` biểu diễn biến một phần tử thành nhiều phần tử. Nhưng mapper có thể tạo Stream từ resource:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

static long countLines(List<Path> paths) throws IOException {
    long total = 0;

    // I/O ở biên và đóng resource từng tệp rõ ràng.
    for (Path path : paths) {
        try (var lines = Files.lines(path)) {
            total += lines.count();
        }
    }

    return total;
}
```

Phương thức `countLines` trên vẫn **không thuần** vì đọc file. Nhưng việc đóng `Stream` tài nguyên và lỗi I/O đã nằm ở một ranh giới rõ.

### Rủi ro khi dùng Stream trả về từ `Files.lines`

`Files.lines` trả một Stream gắn với tài nguyên I/O cần được đóng. Nếu hàm thuần nghiệp vụ nhận một Stream như vậy và âm thầm duyệt nó, phần lõi đang sở hữu tác dụng phụ cùng lifecycle resource.

Thay thế theo yêu cầu:

- Với file nhỏ: phần biên đọc và chuyển thành `List<String>` bất biến rồi đưa vào core.
- Với file lớn: phần biên duyệt từng phần/chunk, gọi hàm xử lý thuần cho từng value, quản lý resource trong `try-with-resources`.
- Nếu mapper dùng `flatMap` để mở nhiều stream con, phải hiểu quy tắc đóng stream con của Stream API và bảo đảm **stream nguồn** được đóng trong trường hợp có tài nguyên; không mặc định toàn bộ lifecycle tự biến mất.

### Đừng trộn việc tải dữ liệu vào một mapper tưởng thuần

```java
// Ý tưởng có hiệu ứng ẩn:
// paths.stream().flatMap(this::openFileStream).map(...).toList();
```

Đoạn này không thể được xem như một phép hợp thành thuần trên các value. Lời gọi `openFileStream` có thể ném, chặn, giữ file handle và phụ thuộc nội dung file ở thời điểm terminal thực thi.

## 21. Parallel Stream khuếch đại rủi ro từ callback có side effect

Một pipeline tuần tự đôi khi “trông vẫn chạy đúng” dù callback sửa list chung:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

// Không an toàn khi thêm parallel():
// List<Integer> result = List.of(1, 2, 3, 4).parallelStream()
//     .map(n -> {
//         shared.add(n);
//         return n * 2;
//     })
//     .toList();
```

`ArrayList` không hỗ trợ các lần `add` đồng thời không đồng bộ. Khi pipeline chạy song song, có thể mất phần tử, dữ liệu sai, lỗi hoặc kết quả khó tái hiện.

### `AtomicInteger` không giải quyết toàn bộ vấn đề

Thay list bằng `AtomicInteger` có thể làm phép tăng counter thread-safe, nhưng callback **vẫn có tác dụng phụ**, và số lần callback chạy vẫn chịu ảnh hưởng của tối ưu, short-circuit và điều kiện thực thi.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger calls = new AtomicInteger();

long count = IntStream.range(0, 1_000_000)
    .parallel()
    .map(n -> {
        calls.incrementAndGet();
        return n * 2;
    })
    .count();

// count có hợp đồng rõ; calls không phải số hiệu ứng bắt buộc.
```

Đừng nhầm **thread-safe mutation** với **purity** hoặc **đảm bảo đúng một lần**.

### Cách tốt hơn

```java
int[] doubled = java.util.stream.IntStream.range(0, 1000)
    .parallel()
    .map(n -> n * 2)
    .toArray();
```

Đây là cách để Stream và terminal operation tổ chức kết quả thay vì caller tự duy trì một `ArrayList` chia sẻ.

**Lưu ý:** chạy song song không tự nhanh hơn. Công việc phân chia, kết hợp, sắp xếp, cache CPU và giới hạn tài nguyên có thể làm pipeline chậm hơn. Khi dùng `reduce`, còn cần tính kết hợp và identity đúng, không chỉ callback thuần.

## 22. `forEach` không thay thế vòng lặp có thứ tự một cách vô điều kiện

`Stream.forEach` là một terminal operation **có hiệu ứng bằng thiết kế**, gọi `Consumer` cho các phần tử. Nó có thể là lựa chọn đúng khi yêu cầu là tương tác với một sink.

```java
List.of("A", "B", "C")
    .stream()
    .forEach(System.out::println);
```

Trong Stream tuần tự có thứ tự, kết quả thường in theo encounter order; nhưng khi chuyển sang `parallelStream().forEach`, **thứ tự thực thi không được bảo đảm**.

```java
List.of("A", "B", "C")
    .parallelStream()
    .forEach(System.out::println);
// Thứ tự in có thể khác A, B, C.
```

Nếu cần duy trì encounter order, API có `forEachOrdered`:

```java
List.of("A", "B", "C")
    .parallelStream()
    .forEachOrdered(System.out::println);
```

Nhưng `forEachOrdered` không làm callback thành pure function, không tạo giao dịch hay cam kết exactly-once đối với hệ thống ngoài.

### Khi nào dùng `forEach` được?

- Tại một ranh giới ứng dụng **được phép có hiệu ứng**.
- Khi đã định nghĩa được khả năng thất bại, thứ tự, retry và concurrency.
- Khi callback không phụ thuộc vào mutation dùng chung không kiểm soát.
- Khi không cố đưa những hiệu ứng có ý nghĩa nghiệp vụ vào đoạn code dễ bị tái cấu trúc thành `map`/`peek`.

**Pure core** nên trả dữ liệu/command; **imperative shell** có thể dùng vòng lặp hoặc `forEach` để thực thi những command đó với hợp đồng rõ.

## 23. `reduce`: callback không được sửa shared state

`reduce` dùng để gộp giá trị. Để suy luận đúng, phép toán phải thỏa điều kiện kết hợp, identity phù hợp và không có can thiệp trạng thái ngoài làm thay đổi kết quả.

```java
import java.util.List;

int sum = List.of(1, 2, 3, 4).stream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
```

Nhưng không nên làm:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger seen = new AtomicInteger();

int result = List.of(1, 2, 3, 4).stream()
    .reduce(0, (acc, n) -> {
        seen.incrementAndGet(); // Side effect ẩn trong combiner.
        return acc + n;
    });
```

Nếu viết lại `reduce` sang dạng song song hoặc đổi cấu trúc gom phần tử, số lần callback có thể khác. `seen` không phải một phần của ý nghĩa `sum` và cũng không có hợp đồng về số lần gọi.

### Không dùng mutable identity trong `reduce`

```java
// Thiết kế có vấn đề với parallel reduce:
//
// stream.parallel().reduce(
//     new StringBuilder(),
//     (builder, element) -> builder.append(element),
//     (left, right) -> left.append(right)
// );
```

`StringBuilder` mutable và có thể bị chia sẻ sai qua identity trong reduce. Các ràng buộc về identity, associativity và statelessness có thể bị vi phạm; kết quả không đáng tin.

Nếu cần tích lũy mutable **cục bộ**, hãy chọn `collect` với supplier tạo bộ tích lũy riêng.

## 24. `collect` có mutation nội bộ nhưng vẫn có hợp đồng đúng

Collector thường dùng mutation **được giới hạn trong một phạm vi tích lũy**, không phải side effect vào collection bên ngoài:

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> even = List.of(1, 2, 3, 4).stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());
```

Collector có thể tạo một List mới và thêm phần tử vào nó. Điều này là cách triển khai của phép **tạo kết quả**, không đồng nghĩa callback miền đang sửa List thuộc caller.

### Collector tự viết cần cẩn trọng

```java
import java.util.stream.Collector;

record Summary(long count, long sum) {}

final class MutableSummary {
    long count;
    long sum;

    void accept(int n) {
        count++;
        sum += n;
    }

    MutableSummary merge(MutableSummary other) {
        count += other.count;
        sum += other.sum;
        return this;
    }

    Summary finish() {
        return new Summary(count, sum);
    }
}

Collector<Integer, MutableSummary, Summary> collector =
    Collector.of(
        MutableSummary::new,
        MutableSummary::accept,
        MutableSummary::merge,
        MutableSummary::finish
    );
```

`MutableSummary` được collector sở hữu theo hợp đồng tích lũy. Kết quả cuối là record `Summary` bất biến. Đây là dạng **mutation cục bộ có kiểm soát**; không phải lý do để gắn mutation vào mọi mapper hoặc chia sẻ accumulator giữa các luồng.

Trong ứng dụng cần số học chính xác, `count++` và `sum += n` vẫn có thể tràn `long`; phải chọn chính sách số học phù hợp. Và collector có các quy tắc tương thích giữa accumulator/combiner/finisher, không chỉ “không sửa biến global”.

## 25. `Optional` cũng có callback có thể che hiệu ứng

`Optional.map` và `Optional.flatMap` thường giúp xử lý thiếu dữ liệu rõ hơn:

```java
import java.util.Optional;

Optional<String> email = Optional.of("  AN@EXAMPLE.COM  ");

Optional<String> normalized = email
    .map(String::trim)
    .map(String::toLowerCase);
```

Nhưng mapper cũng có thể gọi API ngoài:

```java
// Không thuần nếu client thực hiện I/O:
Optional<Customer> customer = maybeId
    .map(id -> customerClient.load(id));
```

`Customer`, `maybeId` và `customerClient` ở đây chỉ là thành phần minh họa. Khi Optional chứa ID, mapper được gọi tại chỗ và có thể chặn vì I/O.

### `orElse` và `orElseGet` có thời điểm đánh giá khác nhau

```java
import java.util.Optional;

static String expensiveFallback() {
    System.out.println("Tạo fallback");
    return "DEFAULT";
}

Optional<String> present = Optional.of("OK");

String a = present.orElse(expensiveFallback());
String b = present.orElseGet(() -> expensiveFallback());
```

- `orElse(expensiveFallback())` đánh giá biểu thức fallback trước khi gọi `orElse` dù Optional đã có giá trị.
- `orElseGet(supplier)` chỉ gọi supplier khi Optional rỗng.

Nếu fallback có I/O, điều này ảnh hưởng **số lần và thời điểm tác dụng phụ**, không chỉ hiệu năng.

### Không dùng `orElseGet` để che giao dịch

Việc viết `optional.orElseGet(() -> repository.save(...))` vẫn tạo side effect ở nhánh empty. Nó chỉ hoãn thực thi theo điều kiện, không làm transaction hoặc retry tự an toàn.

## 26. `Map.computeIfAbsent` và cache: mapping function có thể gây hiệu ứng

Một mapping function trong cache có thể trông như phép tính:

```java
import java.util.Map;
import java.util.HashMap;

Map<String, Integer> cache = new HashMap<>();

int length = cache.computeIfAbsent(
    "hello",
    String::length
);
```

Ở đây callback `String::length` thuần. Nhưng nếu thay bằng hàm đọc mạng:

```java
// Chỉ là chữ ký minh họa:
// cache.computeIfAbsent(id, key -> externalService.fetchPrice(key));
```

thì mapping function có I/O, và lời gọi `computeIfAbsent` có side effect cập nhật cache.

Cần chú ý:

- Callback có thể chỉ chạy khi key chưa có mapping theo hợp đồng Map/implementation.
- Sau khi mapping trước đó lỗi hoặc dữ liệu bị xóa, những lượt sau có thể gọi lại.
- Từng implementation concurrent Map có ràng buộc riêng về invocation, khóa và cập nhật.
- Không nên coi việc “chỉ gọi một lần” là bảo đảm về exactly-once I/O trên hệ thống bên ngoài.
- Nếu callback đệ quy cập nhật cùng Map, hành vi có thể không được hỗ trợ hoặc gây lỗi theo implementation.

**Sử dụng cache là quyết định hiệu năng/consistency**, không phải một cách biến network thành hàm thuần. Khi cần logic thuần, hãy để core nhận dữ liệu cache đã được chụp thành input rõ ràng.

## 27. Callback bất đồng bộ còn có vấn đề thời điểm và thread

`CompletableFuture` cho phép đăng ký phép biến đổi sau khi một tác vụ hoàn tất:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> original =
    CompletableFuture.completedFuture(5);

CompletableFuture<Integer> doubled =
    original.thenApply(n -> n * 2);

System.out.println(doubled.join()); // 10
```

Callback ở đây thuần. Nhưng có thể viết:

```java
// Side effect trong callback:
CompletableFuture<Integer> result = original.thenApply(n -> {
    auditService.recordRead(n);
    return n * 2;
});
```

`auditService` là ví dụ API ngoài. Mã này có các câu hỏi cần trả lời:

1. Callback chạy **khi nào**?
2. Chạy **trên thread nào**? `thenApply` không mang chữ `Async` có quy tắc thực thi khác `thenApplyAsync`.
3. Nếu `recordRead` ném exception, future kết quả ra sao?
4. Nếu caller không bao giờ `join`, callback có nhất thiết đã hoàn tất trước khi tiến trình kết thúc không?
5. Nếu retry cả pipeline, audit có bị ghi lặp lại không?
6. Có transaction hoặc cơ chế idempotency khi ghi audit không?

Một pipeline bất đồng bộ không tự làm callback thuần hay an toàn về thời điểm. Nên tách **decision pure** khỏi việc gọi sink có hiệu ứng, rồi điều phối kết quả và lỗi một cách tường minh.

## 28. Hiệu ứng ẩn trong `equals`, `hashCode`, `toString` và comparator

Không chỉ getter mới có thể chứa code bất ngờ. Các phương thức Java “trông giống tiện ích” vẫn có thể gọi I/O hoặc mutate state nếu implementation xấu.

```java
// Anti-pattern minh họa:
@Override
public int hashCode() {
    metrics.incrementHashCalls();
    return id.hashCode();
}
```

Một lời gọi `HashMap.get` có thể gọi `hashCode`; nếu `hashCode` có hiệu ứng, việc tra map vô tình thay đổi metrics hoặc trạng thái khác. Nếu hash code phụ thuộc field mutable, object còn có thể trở nên khó tìm lại sau khi được đưa vào Map.

Tương tự:

- `toString()` có thể gọi getter ORM và kích hoạt lazy loading.
- `equals()` có thể đọc một field thay đổi, khiến so sánh không ổn định.
- `Comparator.compare` đọc dữ liệu ngoài có thể vi phạm tính nhất quán khi sắp xếp.
- `Iterator.hasNext()`/`next()` có thể đọc nguồn I/O hoặc làm dịch chuyển con trỏ.
- Constructor hoặc factory có thể đăng ký listener hoặc nạp cache.
- `Supplier.get` có thể gọi một method có hiệu ứng dù bản thân interface không nói vậy.

**Đừng suy luận chỉ từ vị trí cú pháp.** Một toán tử hoặc API thuần theo ý nghĩa toán học có thể chạy callback do ứng dụng cung cấp; callback ấy cần được kiểm tra riêng.

## 29. Hiệu ứng ẩn trong exception, timing và trạng thái tài nguyên

Một phương thức có thể không ghi database nhưng vẫn có hành vi khác quan trọng:

```java
static String validate(String text) {
    if (text == null) {
        throw new IllegalArgumentException("text is null");
    }
    return text.trim();
}
```

Exception là kết quả điều khiển quan sát được. Một hàm có thể được xem là phép biến đổi thuần **trên miền đầu vào hợp lệ**, nhưng cần công bố miền và chính sách lỗi; đừng gọi nó là một hàm toàn phần từ mọi tham chiếu tới String.

Khi callback ném exception giữa pipeline:

- Các callback phía sau có thể chưa được gọi.
- Một số trạng thái ngoài đã bị sửa trước lỗi vẫn tồn tại.
- Việc retry pipeline có thể lặp lại những tác dụng phụ đã xảy ra.
- Một resource có thể phải được đóng ở `finally`/`try-with-resources`.
- Nếu có concurrency, một số tác vụ đang chạy có thể hoàn tất hay dừng theo hợp đồng.

### Blocking cũng là hành vi phải công bố

Một getter dùng lock, một callback gọi service chậm, hoặc một Stream đọc file đều có thể ảnh hưởng latency, timeout và deadlock. Dù blocking không giống mutation, nó là một **phụ thuộc vận hành quan trọng** đối với hợp đồng. Đừng để tên `normalize` hoặc `get` che một lời gọi mạng có thể mất hàng giây.

## 30. Bài toán tích hợp: biến dữ liệu mutable thành snapshot trước pipeline

Xét một SDK trả object có getter tăng biến đếm. Chúng ta muốn tính danh sách sản phẩm có tồn kho và giá đã giảm.

### Cách tiếp cận dễ mắc lỗi

```java
// products chứa object từ SDK; getPriceCents có side effect:
// List<Offer> offers = products.stream()
//     .filter(p -> p.getStock() > 0)
//     .map(p -> new Offer(
//         p.getSku(),
//         p.getPriceCents() - 10
//     ))
//     .toList();
```

Pipeline này trộn việc đọc SDK với quyết định nghiệp vụ. Nếu getter truy cập mạng hoặc làm mới cache, số lượt gọi, thời điểm thực thi và chính sách lỗi đều bị che sau `map`.

### Ranh giới khuyến nghị

```mermaid
flowchart TD
  A["SDK mutable / DB"] --> B["Adapter: đọc và kiểm tra"]
  B --> C["List<ItemSnapshot> bất biến"]
  C --> D["Pure filter/map/sort"]
  D --> E["List<Offer> bất biến"]
  E --> F["Application shell: ghi, phát sự kiện"]
```

Bản thân `B` vẫn effectful nếu đọc getter mutable hay I/O. Điểm quan trọng là sau `C`, code miền không còn phụ thuộc live object của SDK.

## 31. Chương trình Java hoàn chỉnh: bộc lộ hiệu ứng và cô lập nó

Ví dụ **Java 17+** dưới đây tạo một SDK giả lập có getter làm tăng counter. Adapter chỉ gọi getter trong bước tạo snapshot; sau đó hàm miền biến đổi dữ liệu bất biến. Mã này có thể đặt trong tệp `HiddenEffectsDemo.java`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class HiddenEffectsDemo {

    // Giả lập bean mutable của SDK.
    static final class LegacyProduct {
        String sku;
        long priceCents;
        int stock;
        int priceReads;

        LegacyProduct(String sku, long priceCents, int stock) {
            this.sku = sku;
            this.priceCents = priceCents;
            this.stock = stock;
        }

        String getSku() {
            return sku;
        }

        long getPriceCents() {
            priceReads++; // Side effect ẩn trong getter.
            return priceCents;
        }

        int getStock() {
            return stock;
        }
    }

    // Giá trị miền bất biến.
    record ItemSnapshot(String sku, long priceCents, int stock) {
        ItemSnapshot {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || priceCents < 0 || stock < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }
    }

    record Offer(String sku, long salePriceCents) {}

    // Adapter: vẫn không thuần vì đọc state mutable của SDK.
    static List<ItemSnapshot> capture(List<LegacyProduct> source) {
        ArrayList<ItemSnapshot> values = new ArrayList<>();

        for (LegacyProduct legacy : source) {
            values.add(new ItemSnapshot(
                legacy.getSku(),
                legacy.getPriceCents(),
                legacy.getStock()
            ));
        }

        return List.copyOf(values);
    }

    // Pure core: nhận List có giá trị ổn định.
    static List<Offer> calculateOffers(
            List<ItemSnapshot> items,
            long discountCents) {
        if (discountCents < 0) {
            throw new IllegalArgumentException("Negative discount");
        }

        return items.stream()
            .filter(item -> item.stock() > 0)
            .filter(item -> item.priceCents() >= discountCents)
            .map(item -> new Offer(
                item.sku(),
                Math.subtractExact(
                    item.priceCents(),
                    discountCents
                )
            ))
            .toList();
    }

    public static void main(String[] args) {
        LegacyProduct a = new LegacyProduct("A", 1000L, 2);
        LegacyProduct b = new LegacyProduct("B", 800L, 0);

        List<LegacyProduct> source = List.of(a, b);

        // Hiệu ứng getter tập trung tại bước đọc.
        List<ItemSnapshot> snapshot = capture(source);
        System.out.println(a.priceReads); // 1
        System.out.println(b.priceReads); // 1

        // SDK tiếp tục đổi dữ liệu.
        a.priceCents = 5000L;
        b.stock = 9;

        List<Offer> first = calculateOffers(snapshot, 100L);
        List<Offer> again = calculateOffers(snapshot, 100L);

        System.out.println(first.equals(again)); // true
        System.out.println(first); // [Offer[sku=A, salePriceCents=900]]
        System.out.println(a.priceReads); // Vẫn 1.
        System.out.println(b.priceReads); // Vẫn 1.
    }
}
```

### Bài học từ chương trình

- Getter `getPriceCents` bị thiết kế có side effect. Nếu đặt nó trong pure pipeline, ý nghĩa của pipeline khó thấy từ chữ ký.
- `capture` là **ranh giới effectful**: đọc từng bean, tạo `ItemSnapshot` và trả list không sửa được.
- `calculateOffers` chỉ nhận `ItemSnapshot` và giá trị giảm, không đọc SDK hay ghi log.
- SDK đổi bean **sau khi** snapshot được tạo không ảnh hưởng kết quả của core.
- Kết quả list từ `Stream.toList()` không cho sửa cấu trúc; các phần tử `Offer` là record bất biến theo dữ liệu primitive/String.
- Không có bảo đảm tạo snapshot **nguyên tử** nếu một thread khác sửa bean trong lúc `capture` đang đọc. Cần lock/transaction/ownership nếu có đồng thời.

**Giới hạn demo:** Getter có side effect tăng counter minh họa dễ quan sát, SDK thật có thể dùng network, ORM lazy loading hoặc cache. Mã chạy tuần tự và không có transaction, version conflict, cancellation hoặc xử lý lỗi hạ tầng. Những điều đó thuộc thiết kế adapter/shell, không phải một phần của pure core.

## 32. Kiểm thử cả kết quả lẫn tác dụng phụ

Một test chỉ so sánh output không thể chứng minh rằng hàm không ghi log hay gọi repository. Cần phân biệt hai lớp kiểm thử:

**Kiểm thử core:** giá trị đầu ra xác định, không sửa input, không phụ thuộc trạng thái bên ngoài.

**Kiểm thử adapter:** gọi đúng API bên ngoài, số lần truy cập theo hợp đồng, xử lý lỗi, transaction và ownership.

### JUnit 5 cho ví dụ trên

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class HiddenEffectsDemoTest {

    @Test
    void pureCoreDoesNotNeedLegacyGetter() {
        List<HiddenEffectsDemo.ItemSnapshot> input = List.of(
            new HiddenEffectsDemo.ItemSnapshot("A", 1000L, 2),
            new HiddenEffectsDemo.ItemSnapshot("B", 900L, 0)
        );

        List<HiddenEffectsDemo.Offer> expected =
            List.of(new HiddenEffectsDemo.Offer("A", 900L));

        assertEquals(
            expected,
            HiddenEffectsDemo.calculateOffers(input, 100L)
        );
        assertEquals(
            expected,
            HiddenEffectsDemo.calculateOffers(input, 100L)
        );
        assertEquals(2, input.size());
    }

    @Test
    void adapterCallsGetterAtExplicitBoundary() {
        var legacy = new HiddenEffectsDemo.LegacyProduct(
            "A", 1000L, 1
        );

        var snapshot = HiddenEffectsDemo.capture(
            List.of(legacy)
        );

        assertEquals(1, legacy.priceReads);
        assertEquals(1000L, snapshot.get(0).priceCents());

        legacy.priceCents = 9999L;
        assertEquals(1000L, snapshot.get(0).priceCents());
    }

    @Test
    void pureCoreRejectsInvalidDiscount() {
        var input = List.of(
            new HiddenEffectsDemo.ItemSnapshot("A", 100L, 1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> HiddenEffectsDemo.calculateOffers(input, -1L)
        );
    }
}
```

JUnit 5 là thư viện kiểm thử bên ngoài Java SE. Ví dụ giả định file test cùng package với `HiddenEffectsDemo` để truy cập những nested types/phương thức không có modifier `public`.

### Khi kiểm thử callback hiệu ứng

Một fake port hoặc spy có thể ghi số lần gọi `repository.load`, `audit.record` hoặc `clock.now` để đảm bảo hiệu ứng xảy ra đúng phạm vi. Nhưng không dùng số lần callback chạy trong `map`/`peek` như một hợp đồng nếu Stream API không bảo đảm số đó.

Đối với các tác dụng phụ có transaction hay chạy bất đồng bộ, cần thêm integration test xác minh trạng thái hệ thống và failure/retry, không chỉ unit test giá trị.

## 33. Quy trình audit call graph để phát hiện tác dụng phụ ẩn

Khi gặp một pipeline trông thuần, sử dụng quy trình sau:

1. **Khoanh vùng expression**: những gì xuất hiện trong `map`, `filter`, `flatMap`, `peek`, `sorted`, `reduce` hoặc callback của API khác?
2. **Xác định receiver**: `this` có state mutable không? Getter đang gọi entity ORM, SDK hay value object?
3. **Mở implementation callback**: method reference trỏ tới phương thức nào, nó gọi thêm helper nào?
4. **Tìm đọc môi trường**: DB, file, network, clock, random, env, session, thread-local, cache mutable.
5. **Tìm ghi ngoài**: setter, collection được capture, static field, log, metrics, audit, gửi event.
6. **Tìm alias mutable**: getter trả list, mảng, `Date`, bean, buffer hoặc proxy còn bị phía khác sửa.
7. **Kiểm tra thời điểm thực thi**: callback chạy lúc đăng ký hay terminal, có short-circuit/cancellation không?
8. **Kiểm tra concurrency**: có `parallel`, async, listener hoặc scheduler không? Callback/thread-safe?
9. **Kiểm tra exception/resource**: mapper có ném/chặn/mở stream hoặc cần close không?
10. **Tách boundary**: chuyển dữ liệu ngoài thành snapshot; làm phần quyết định thuần; thực hiện I/O ở shell.
11. **Kiểm thử hợp đồng**: so sánh giá trị, quan sát fake/spy của hiệu ứng và kiểm thử transaction cần thiết.
12. **Đánh giá chi phí**: việc snapshot/copy có chấp nhận được không, có làm N+1 query hoặc giữ quá nhiều dữ liệu không?

### Một quy tắc ghi nhớ

> **“API dạng hàm” không có nghĩa “hành vi của callback là hàm thuần”.** Hãy kiểm tra xuyên qua mọi lời gọi ẩn, rồi xác định ai sở hữu hiệu ứng và khi nào nó thực thi.

## 34. Phân biệt dấu hiệu, kết luận và mức độ rủi ro

| Dấu hiệu trong code | Kết luận nên đưa ra | Điều cần kiểm tra thêm |
| --- | --- | --- |
| `getId()` chỉ trả `final String` | Có thể thuần theo giá trị | Receiver có bất biến không? |
| `getLines()` trên ORM entity | Có thể lazy I/O | Fetch strategy, transaction, proxy |
| Getter tăng counter | Có hiệu ứng mutation | Được quan sát ngoài không, concurrency |
| Getter trả `ArrayList` nội bộ | Rò alias mutable | Caller còn quyền sửa không |
| Lambda capture `List` | Có khả năng hiệu ứng | Có gọi `add/remove` hoặc đọc state đổi không |
| `AtomicInteger.incrementAndGet` | Side effect thread-safe ở biến đếm | Có thực sự cần, callback chạy mấy lần? |
| `peek(System.out::println)` | Logging không đáng tin làm audit | Terminal/short-circuit/parallel |
| `map(client::fetch)` | Có thể I/O/lỗi/block | SDK contract, retry, volume |
| `count` sau `map` | Mapper có thể được bỏ qua | Có side effect đang bị dựa vào không |
| `flatMap(Files::lines)` | Có tài nguyên và I/O | Checked exception, close, lifecycle |
| `reduce` với StringBuilder mutable | Rủi ro vi phạm luật | Có dùng `collect` đúng thay thế không |
| `Optional.orElse(expensive())` | Fallback được đánh giá ngay | Có đang làm I/O không cần thiết? |
| `CompletableFuture.thenApply` | Thực thi phụ thuộc completion/thread | Exception, callback effect, timing |
| `sorted(comparator)` | Comparator phải nhất quán | Có đọc state ngoài không |
| `List.copyOf(beans)` | Không sửa cấu trúc list | Các bean có còn mutable không? |

Không phải mọi trường hợp trên đều cần refactor ngay. Điều quan trọng là **đưa ra quyết định dựa trên ngữ nghĩa và hợp đồng**, không dựa vào tên hay hình thức của API.

## 35. Đánh đổi hiệu năng: snapshot và mutation cục bộ

Để tránh hiệu ứng ẩn, một giải pháp phổ biến là biến dữ liệu ngoài thành giá trị bất biến. Nhưng nó có chi phí:

- Tạo record/DTO mới.
- Sao chép list hoặc dữ liệu lồng nhau.
- Có thể mất một số cơ hội lazy processing nếu materialize toàn bộ nguồn.
- Nếu map từ ORM entity, có thể kích hoạt nhiều query hoặc tải dư dữ liệu.
- Nếu nguồn mutable rất lớn, việc chụp tất cả có thể tốn bộ nhớ.

Một thiết kế thực dụng không sao chép mù quáng:

1. Chỉ lấy **những field nghiệp vụ cần thiết**.
2. Dùng projection ở tầng repository để tránh N+1.
3. Với dữ liệu lớn, xử lý theo chunk ở effectful boundary.
4. Giữ mutation **cục bộ và có ownership rõ** nếu giúp giảm cấp phát.
5. Trả kết quả dưới dạng value object đủ ổn định cho caller.
6. Đo allocation/GC, throughput và latency thật trước khi tối ưu.

**Đừng đổi đúng đắn lấy hiệu năng đoán mò.** Một pipeline không còn side effect ẩn nhưng dùng bộ nhớ lớn bất hợp lý vẫn cần được thiết kế tiếp; ngược lại, một accumulator cục bộ trong collector không đồng nghĩa phá tinh thần hàm thuần.

## 36. Những lỗi thường gặp

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Coi getter luôn là phép đọc field | Có thể lazy DB/cache/log | Xem implementation và hợp đồng |
| Coi `map` làm callback thuần | Lambda có thể gọi I/O | Audit callback/method reference |
| Chỉ kiểm tra setter trong hàm | Bỏ sót đọc clock, random, DB | Kiểm tra dependency đầu ra |
| Đưa `repository.find` vào `filter` | N+1 query, lỗi I/O bị giấu | Tải snapshot trước |
| Lưu audit bằng `peek` | Có thể không chạy cho mọi phần tử | Audit ở shell/transaction rõ |
| Đếm lượt bằng `map` rồi `count` | `map` có thể bị bỏ qua | Đo/đếm ở API có hợp đồng thích hợp |
| Dùng `limit(10)` để giới hạn callback trước đó | Filter/parallel có thể duyệt thêm | Hiểu thứ tự pipeline |
| Dùng `findAny` và giả định thứ tự | Không bảo đảm gặp phần tử đầu | Dùng `findFirst` nếu cần encounter order |
| Sửa `ArrayList` bên ngoài trong parallel | Race, mất dữ liệu | Collector hoặc dữ liệu cục bộ |
| Dùng AtomicInteger rồi gọi là pure | Mutation vẫn là mutation | Tách số liệu/hiệu ứng |
| Dùng mutable identity trong reduce | Sai luật gom nhóm | Dùng collector phù hợp |
| Bỏ đóng Stream có resource | Rò file handle/connection | `try-with-resources` |
| Xem `Optional.map` là lazy như Stream | Callback chạy ngay khi present | Phân biệt thời điểm thực thi |
| Dùng `orElse` với fallback I/O | Fallback luôn được đánh giá | `orElseGet` khi cần lười, nhưng vẫn hiệu ứng |
| Cache trong getter không đồng bộ | Race hoặc cache sai | Ownership/đồng bộ hoặc bỏ cache |
| Getter trả `Date`/List gốc | Caller sửa state gián tiếp | Defensive copy/value model |
| Xem snapshot immutable là mới nhất | Dữ liệu có thể stale | Kiểm tra version tại thời điểm ghi |
| Coi test output hai lần giống nhau là đủ | Side effect có thể xảy ra dù output giống | Test cả effect qua fake/spy |
| Biến mọi hàm thành nhiều layer vô nghĩa | Chi phí bảo trì tăng | Chỉ tạo boundary thật sự cần |
| Bỏ qua exception trong callback | Partial effects và retry trùng | Hợp đồng lỗi/transaction/idempotency |

## 37. Bài tập thực hành

### Bài 1 — Getter có side effect?

```java
class User {
    String name;
    int reads;

    String getName() {
        reads++;
        return name;
    }
}
```

`getName` có luôn trả cùng `name` khi name không đổi không? Có thuần không?

**Đáp án:** Có thể luôn trả cùng String, nhưng nó còn tăng `reads` nên có mutation quan sát được. Nếu `reads` có thể truy cập, getter không thuần.

### Bài 2 — Đọc field mutable

Một `Product.getPrice()` chỉ trả một field mà setter có thể thay. Getter có ghi state không? Pipeline dùng getter có luôn thuần không?

**Đáp án:** Getter không trực tiếp ghi, nhưng đọc giá có thể thay đổi theo state ngoài của cùng tham chiếu. Pipeline trên bean mutable không là phép tính ổn định theo giá trị trừ khi có snapshot/hợp đồng ownership.

### Bài 3 — ORM lazy loading

Tại sao `orders.stream().map(OrderEntity::getCustomer)` có thể tạo truy vấn database?

**Đáp án:** `getCustomer` có thể truy cập quan hệ lazy/proxy. Phụ thuộc mapping, trạng thái nạp và persistence context; dùng query/projection thích hợp ở repository boundary.

### Bài 4 — Getter trả List

```java
List<String> getTags() {
    return tags;
}
```

Vì sao getter này có thể gây side effect gián tiếp?

**Đáp án:** Nó trả alias của list mutable; caller có thể `getTags().add(...)`, sửa state bên trong object. Cần defensive copy/snapshot hoặc ownership rõ.

### Bài 5 — Lambda effectively final

```java
List<Integer> accepted = new ArrayList<>();

Predicate<Integer> p = n -> {
    accepted.add(n);
    return n > 0;
};
```

Vì sao Java cho phép capture `accepted` nhưng callback vẫn không thuần?

**Đáp án:** Biến local không bị gán lại, nhưng object list được sửa qua `add`. Effectively final khác object immutability và purity.

### Bài 6 — `map` và `count`

```java
long n = List.of(1, 2, 3).stream()
    .map(x -> {
        log.info("Visited {}", x);
        return x * 2;
    })
    .count();
```

Có được cam kết ghi đúng 3 log không?

**Đáp án:** Không. Với nguồn có kích thước biết trước, `count` có thể bỏ qua việc chạy mapper. Nếu log là yêu cầu nghiệp vụ, phải có pha hiệu ứng tường minh.

### Bài 7 — `peek`

`peek(audit::record)` có phù hợp làm audit bắt buộc cho mỗi giao dịch không?

**Đáp án:** Không. Stream có thể short-circuit/tối ưu, và callback không gắn transaction với việc ghi dữ liệu. Đặt audit vào shell/transaction hoặc outbox theo hợp đồng.

### Bài 8 — Short-circuit

`anyMatch(p)` có phải gọi `p` trên mọi phần tử không?

**Đáp án:** Không. Nó có thể dừng sớm khi tìm được phần tử thỏa. Không gắn hiệu ứng bắt buộc vào predicate.

### Bài 9 — `findFirst` và `findAny`

Với Stream có encounter order, phương thức nào cần dùng khi nghiệp vụ yêu cầu phần tử đầu tiên theo thứ tự ấy?

**Đáp án:** `findFirst`. `findAny` cho phép trả phần tử bất kỳ, đặc biệt với parallel. Nhưng cả hai vẫn không bảo đảm callback trung gian chạy trên toàn bộ nguồn.

### Bài 10 — Parallel và AtomicInteger

Thay `ArrayList` dùng chung bằng `AtomicInteger` có đủ làm callback pure không?

**Đáp án:** Không. AtomicInteger giúp thao tác counter thread-safe theo API, nhưng vẫn là side effect; số lần callback còn có thể phụ thuộc pipeline.

### Bài 11 — `reduce`

Một reducer vừa cộng số vừa sửa biến `lastSeen` global. Vì sao phép giảm trở nên nguy hiểm khi song song?

**Đáp án:** Reducer không còn stateless, cách nhóm/lịch chạy ảnh hưởng hiệu ứng, gây race. Cần phép gộp kết hợp đúng trên giá trị và tách hiệu ứng khỏi reduce.

### Bài 12 — Optional eager fallback

`optional.orElse(fetchFromDatabase())` có chạy `fetchFromDatabase` khi Optional đã có giá trị không?

**Đáp án:** Có; biểu thức tham số được đánh giá trước lời gọi. `orElseGet(() -> fetchFromDatabase())` chỉ gọi supplier khi empty, nhưng vẫn không biến I/O thành thuần.

### Bài 13 — Future callback

`thenApply(n -> audit(n))` có phải chắc chắn chạy trên thread của caller không?

**Đáp án:** Không thể giả định như vậy. Hợp đồng hoàn tất và cách chọn thread phụ thuộc API/đường completion; nếu dùng `thenApplyAsync` còn có executor. Cần xử lý callback effect và lỗi rõ ràng.

### Bài 14 — Comparator

Một comparator đọc `marketPriceNow` trong mỗi `compare`. Vì sao `sorted` có thể cho kết quả khó ổn định?

**Đáp án:** Giá thay đổi giữa các lần so sánh có thể khiến comparator không nhất quán. Chụp giá một lần trong phạm vi thích hợp, rồi sắp xếp theo snapshot.

### Bài 15 — Snapshot và concurrency

Sau khi map bean mutable thành record bất biến, record có thể thay đổi vì SDK đổi bean không?

**Đáp án:** Nếu đã sao chép đủ mọi thành phần mutable thành value bất biến, SDK đổi sau đó không đổi record. Nhưng nếu SDK đổi **trong lúc mapper đang đọc**, snapshot có thể không nhất quán nếu thiếu lock/transaction.

### Bài 16 — I/O từ Stream

`Files.lines(path)` có phải nguồn thuần chỉ vì trả Stream không?

**Đáp án:** Không. Nó đọc file phụ thuộc môi trường và giữ tài nguyên cần đóng. Đặt lifecycle trong boundary, dùng `try-with-resources` và xử lý IOException phù hợp.

### Bài 17 — Cache trong getter

Một getter lần đầu tính toán và lưu cache nội bộ, các lần sau trả cùng giá trị. Có thể bỏ qua chuyện race chỉ vì output như nhau không?

**Đáp án:** Không. Cần kiểm tra quyền sở hữu, đồng bộ và cơ chế publication; mutation nội bộ có thể ảnh hưởng concurrency và trạng thái khác dù giá trị miền không đổi.

### Bài 18 — Tách pipeline

Hãy refactor quy trình “tải sản phẩm từ SDK, kiểm tra tồn kho, tính giảm giá, ghi audit” thành hai vùng.

**Đáp án:** Adapter/shell tải và xác thực bean, chuyển thành snapshot bất biến; pure core lọc/tính giảm giá từ snapshot và trả `Offer` hoặc command; shell ghi audit/transaction ở nơi có hợp đồng rõ, không giấu audit trong `peek`.

## 38. Tổng kết

**Getter, callback và pipeline không tự bảo đảm tính thuần.** Getter có thể đọc state mutable, lazy-load ORM, cập nhật cache, ghi metrics hoặc trả một tham chiếu cho phép caller sửa dữ liệu bên trong. Lambda, method reference và functional interface chỉ đóng gói **hành vi**; chúng không cấm đọc I/O, cập nhật List hoặc ném exception. Stream có lazy evaluation, short-circuit, tối ưu hóa và parallel execution, nên không thể xem side effect trong `map`/`filter`/`peek` như công việc được cam kết chạy đúng một lần trên mỗi phần tử.

Muốn nhận diện đúng, hãy **theo dõi call graph**, đọc implementation của getter và callback, kiểm tra receiver/captured state, thời điểm thực thi, exception, resource lifecycle và concurrency. Phân biệt hai điều kiện của purity: **kết quả chỉ do input** và **không có side effect quan sát được**. Một getter không ghi gì vẫn có thể không thuần vì phụ thuộc DB; một callback trả kết quả xác định vẫn không thuần nếu ghi audit.

Thiết kế thực dụng là đặt **effectful boundary** quanh SDK/ORM/I/O, chuyển dữ liệu thành snapshot/value object bất biến, thực hiện phép biến đổi thuần trong lõi, rồi để shell điều phối logging, transaction, idempotency và lỗi. Mutation cục bộ trong collector có thể phù hợp nếu không rò state; sự an toàn không đến từ việc cấm mọi mutation, mà từ **quyền sở hữu và hợp đồng hành vi rõ ràng**.

**Quy tắc cuối:** Đừng hỏi “API này có tên hàm hay không?”; hãy hỏi **“nó đọc gì, thay đổi gì, gọi ai, chạy khi nào và ai chịu trách nhiệm cho hiệu ứng đó?”**


