# Tính xác định và vì sao kết quả ổn định chưa đủ để một hàm thuần

Một hàm được gọi hai lần với cùng đối số và đều trả về `42`. Liệu ta đã có thể kết luận đây là **hàm thuần** (*pure function*)? **Chưa.** Hàm ấy có thể âm thầm ghi log, tăng bộ đếm, gửi thông điệp, sửa dữ liệu được chia sẻ hoặc đọc một cấu hình bên ngoài tình cờ chưa thay đổi. **Giá trị trả về ổn định chỉ là một dấu hiệu, không phải bằng chứng đầy đủ của tính thuần khiết.**

Trong chương **Tính thuần khiết** thuộc module **`FUNCTIONAL_PROGRAMMING`**, chúng ta học cách phân biệt **tính xác định** (*determinism*), **tính không gây tác dụng phụ** (*absence of observable side effects*) và **tính trong suốt tham chiếu** (*referential transparency*). Đây là nền tảng để suy luận về hợp thành hàm, dữ liệu bất biến, memoization, Stream API, kiểm thử và cả các quy luật Functor/Monad ở những bài sau.

Bài sử dụng Java 17 làm ngôn ngữ minh họa. Java cho phép I/O, đối tượng mutable, ngoại lệ, đồng thời và nguồn dữ liệu ẩn; vì vậy, tính thuần là **hợp đồng của phép tính và phạm vi quan sát được**, không phải một từ khóa mà compiler tự động gắn lên method.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa **“trả cùng giá trị”**, **“tính toán xác định”** và **“hàm thuần”**.
- Xác định đầu vào tường minh, **phụ thuộc ẩn**, trạng thái mutable và các tác dụng phụ mà một method có thể gây ra.
- Diễn giải **referential transparency**: trong phạm vi ngữ nghĩa đã chọn, một biểu thức có thể được thay bằng giá trị của nó mà không làm đổi hành vi quan sát được.
- Nhận ra vì sao các method dùng `System.currentTimeMillis()`, `Random` dùng chung, `System.getenv` hoặc `Locale.getDefault()` có thể không thuần ngay cả khi kết quả ổn định trong vài lần chạy.
- Phân biệt **biến cục bộ được cập nhật** với **trạng thái chia sẻ bị cập nhật**; hiểu giới hạn của `final`, `record` và unmodifiable collections.
- Tách **functional core** khỏi **imperative shell** để logic nghiệp vụ dễ kiểm thử và các hiệu ứng có nơi quản lý rõ ràng.
- Kiểm thử giá trị đầu ra **và** các hiệu ứng quan sát được; tránh nhầm determinism, idempotence, caching hoặc thread-safety với tính thuần.

## 2. Cùng kết quả chưa có nghĩa cùng hành vi

Xét hai method:

```java
static int doublePure(int value) {
    return value * 2;
}

static int doubleAndPrint(int value) {
    System.out.println("Calculating: " + value);
    return value * 2;
}
```

Với `value = 21`:

```java
System.out.println(doublePure(21));     // 42
System.out.println(doubleAndPrint(21)); // In log, rồi in 42
```

**Giá trị trả về** là `42` ở cả hai trường hợp. Nhưng hai lời gọi **không có cùng hành vi**:

- `doublePure` chỉ tính từ `value` và trả kết quả.
- `doubleAndPrint` còn thực hiện **I/O lên stdout**, một hiệu ứng quan sát được.

Nếu gọi `doubleAndPrint(21)` mười lần, mười dòng log có thể xuất hiện. Nếu thay lời gọi bằng hằng số `42`, những dòng log biến mất. Do đó phương thức thứ hai **không trong suốt tham chiếu**, dù trả cùng một số mỗi lần.

Một phương thức khác còn rõ ràng hơn:

```java
import java.util.concurrent.atomic.AtomicInteger;

static final AtomicInteger COUNTER = new AtomicInteger();

static int alwaysFortyTwo() {
    COUNTER.incrementAndGet();
    return 42;
}
```

`alwaysFortyTwo()` **luôn trả `42`**, nhưng mỗi lần gọi làm thay đổi `COUNTER`. Một chương trình khác có thể đọc `COUNTER.get()` và phân biệt số lần hàm được gọi. Giá trị đầu ra ổn định không đủ để khẳng định tính thuần.

### 2.1. “Có thể quan sát” nghĩa là gì?

Trong bối cảnh lập trình ứng dụng, **observable effect** có thể bao gồm:

- Ghi file, stdout/stderr, gửi mạng, truy vấn có ghi dữ liệu, phát sự kiện.
- Sửa biến toàn cục, trường đối tượng hoặc collection mà bên khác giữ tham chiếu.
- Tạo/tiêu thụ trạng thái ngẫu nhiên dùng chung, cập nhật cache có trạng thái bị lộ.
- Đọc môi trường, thời gian hoặc dữ liệu bên ngoài làm kết quả phụ thuộc điều không xuất hiện trong tham số.
- Gây thay đổi quan sát được về thứ tự xử lý, bộ đếm, sự kiện hoặc trạng thái tài nguyên.

Không nhất thiết tất cả các hiệu ứng đều là “xấu”. Ghi log, lưu đơn hàng và gửi email là nhu cầu bình thường. Vấn đề là **không được gọi một bước có hiệu ứng là hàm thuần chỉ vì giá trị trả về trông ổn định**.

## 3. Ba khái niệm cần phân biệt

| Khái niệm | Câu hỏi cốt lõi | Chưa bảo đảm điều gì? |
| --- | --- | --- |
| **Giá trị đầu ra ổn định** | Trong những lần thử đã quan sát, kết quả có giống nhau không? | Không chứng minh sự ổn định với mọi trạng thái/môi trường |
| **Tính xác định** (*determinism*) | Với cùng **trạng thái đầu vào đầy đủ** và quy tắc thực thi, kết quả/hành vi có xác định không? | Một hệ thống xác định vẫn có thể sửa trạng thái hoặc ghi I/O |
| **Tính thuần** (*purity*) | Kết quả được quyết định bởi đầu vào được mô hình hóa rõ và phép tính không có tác dụng phụ quan sát được? | Không bảo đảm thuật toán nhanh, luôn kết thúc hoặc dùng ít bộ nhớ |

Điểm quan trọng là định nghĩa “**đầu vào**”. Với một hàm toán học như `f(x) = x × 2`, `x` là toàn bộ thông tin cần tính. Với một method đọc database hoặc cấu hình, tham số Java không nhất thiết chứa toàn bộ thông tin mà kết quả phụ thuộc vào.

Một cách kiểm tra thực dụng cho tính thuần:

1. **Phụ thuộc đầu vào:** nếu cùng các **giá trị đầu vào hợp lệ** được cung cấp, phép tính có luôn cho cùng kết quả theo hợp đồng?
2. **Không hiệu ứng quan sát được:** gọi phép tính có làm đổi điều gì bên ngoài phạm vi của nó không?
3. **Không rò rỉ trạng thái mutable gây biến đổi ngữ nghĩa:** kết quả hay đầu vào có phụ thuộc vào alias có thể bị sửa sau đó không?
4. **Hợp đồng lỗi rõ ràng:** nếu thất bại, nguyên nhân và đường lỗi có phải là phần được mô hình hóa, thay vì một phụ thuộc bất ngờ vào môi trường?

Một mô hình ngắn gọn:

```text
Hàm thuần (với miền đầu vào và mô hình quan sát xác định)
    = Kết quả chỉ phụ thuộc đầu vào được mô hình hóa
    + Không có tác dụng phụ quan sát được

Giá trị trả về ổn định trong vài lần chạy
    ≠ Bằng chứng đủ của tính thuần
```

**Lưu ý về thuật ngữ:** Trong khoa học máy tính, “deterministic” có thể mô tả toàn bộ quá trình chuyển trạng thái, chứ không chỉ giá trị trả về. Ví dụ bộ máy trạng thái có thể hoàn toàn xác định dù mỗi lần gọi vẫn sửa trạng thái. Trong bài này, ta luôn nói rõ đang xét **đầu ra**, **trạng thái** hay **toàn bộ hành vi**.

## 4. Referential transparency: phép thay thế có làm đổi ý nghĩa không?

**Tính trong suốt tham chiếu** là khả năng thay một biểu thức bằng **giá trị mà biểu thức đó biểu diễn**, trong cùng ngữ cảnh phù hợp, mà không làm đổi hành vi quan sát được của chương trình.

Với hàm thuần:

```java
static int square(int n) {
    return n * n;
}

int result = square(4) + square(4);
```

Ta có thể suy luận:

```text
square(4) + square(4)
        = 16 + 16
        = 32
```

Không có dòng log biến mất, bộ đếm thay đổi hay tài nguyên bị bỏ sót khi thay `square(4)` bằng `16`. Sự suy luận này giúp ta hợp thành và refactor biểu thức.

Nhưng nếu `square` có thêm `System.out.println`, phép thay sẽ bỏ mất hiệu ứng in. Nếu `square` tăng một biến đếm, phép thay sẽ khiến số lần tăng biến đổi. Đó là lý do giá trị cuối cùng bằng nhau **không đủ** để bảo đảm phép thay có cùng nghĩa.

### 4.1. Sơ đồ tư duy

```mermaid
flowchart TD
    A["Một lời gọi trả giá trị ổn định"] --> B{"Có phụ thuộc trạng thái/môi trường ẩn?"}
    B -->|Có| C["Chưa đủ điều kiện coi là thuần"]
    B -->|Không| D{"Có tác dụng phụ quan sát được?"}
    D -->|Có| C
    D -->|Không| E{"Dữ liệu đầu vào/đầu ra có ngữ nghĩa giá trị ổn định?"}
    E -->|Chưa rõ| F["Xem aliasing, mutability và hợp đồng"]
    E -->|Có| G["Ứng viên phù hợp với tính thuần"]
    F --> G
```

Sơ đồ là một **quy trình rà soát thiết kế**, không phải phép chứng minh tự động. Java có những chi tiết như ngoại lệ, object identity và tương tác đồng thời khiến “thay thế mà không đổi nghĩa” luôn cần nói rõ **phạm vi quan sát** và **miền giá trị**.

### 4.2. Không dùng `==` làm định nghĩa tính thuần

Một hàm có thể tạo đối tượng giá trị mới:

```java
record Point(int x, int y) {}

static Point moved(Point point, int dx, int dy) {
    return new Point(point.x() + dx, point.y() + dy);
}

Point a = moved(new Point(1, 2), 3, 4);
Point b = moved(new Point(1, 2), 3, 4);

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
```

Hai kết quả có **giá trị tương đương** theo `record.equals`, dù không cùng object identity. Không nên tuyên bố hàm không thuần chỉ vì nó cấp phát đối tượng mới. Nhưng nếu ứng dụng dựa vào `System.identityHashCode`, khóa theo identity hoặc thao tác mutable trên đối tượng được chia sẻ, phạm vi quan sát cần được phân tích kỹ hơn.

Trong thiết kế theo hàm, ta ưu tiên **ngữ nghĩa giá trị** và không xây business rule dựa vào identity của đối tượng kết quả mới tạo.

## 5. Tính xác định không loại trừ trạng thái mutable

Một **state machine** có thể hoàn toàn xác định: biết trạng thái ban đầu và sự kiện đầu vào thì biết trạng thái kế tiếp. Nhưng method thực thi state machine vẫn có thể sửa đối tượng:

```java
final class Counter {
    private int value;

    int incrementAndGet() {
        value++;
        return value;
    }
}

Counter counter = new Counter();

System.out.println(counter.incrementAndGet()); // 1
System.out.println(counter.incrementAndGet()); // 2
```

Không có yếu tố ngẫu nhiên. Chương trình có thể được dự đoán chính xác: từ `value = 0`, hai lần tăng sẽ ra `1` rồi `2`. Nhưng `incrementAndGet()` **không phải hàm thuần theo tham số tường minh**: nó phụ thuộc và cập nhật `this.value`.

Nếu muốn mô hình hóa phép chuyển trạng thái theo kiểu giá trị:

```java
record CounterState(int value) {}

static CounterState increment(CounterState current) {
    return new CounterState(
            Math.addExact(current.value(), 1)
    );
}
```

Với cùng `CounterState(0)`, hàm luôn trả một giá trị `CounterState(1)` mới, không sửa `current`. Trạng thái tồn tại như **dữ liệu đầu vào và đầu ra**, thay vì nằm ẩn trong đối tượng dịch vụ.

Đây là cách nhìn nền tảng khi học **State** như một mô hình hợp thành trong lập trình hàm: sự chuyển trạng thái vẫn được mô tả, nhưng **việc cập nhật thế giới bên ngoài** không xảy ra trong hàm tính toán.

## 6. Phụ thuộc ẩn: nguyên nhân khiến kết quả “tạm thời ổn định”

Một method có thể trả cùng giá trị trong suốt buổi thử nghiệm, nhưng chỉ vì những phụ thuộc ẩn chưa thay đổi.

### 6.1. Đọc thời gian

```java
import java.time.Instant;

static boolean isExpired(Instant deadline) {
    return !Instant.now().isBefore(deadline);
}
```

Tham số `deadline` không thay đổi, nhưng `Instant.now()` thay đổi theo thời gian thực. Hai lần gọi có thể nằm ở hai phía của thời điểm hết hạn.

Tách thời gian thành **tham số tường minh**:

```java
static boolean isExpiredAt(
        Instant deadline,
        Instant currentTime
) {
    return !currentTime.isBefore(deadline);
}
```

Giờ phép tính có thể suy luận từ `deadline` và `currentTime`. Ở application shell, ta đọc đồng hồ một lần:

```java
Instant now = clock.instant(); // clock là dependency do bên ngoài cung cấp.
boolean expired = isExpiredAt(deadline, now);
```

Hàm `isExpiredAt` là lõi thuần; `clock.instant()` là ranh giới đọc thời gian. Khi test, có thể cung cấp một `Instant` cố định.

### 6.2. Đọc cấu hình hoặc biến môi trường

```java
static String endpointFor(String path) {
    return System.getenv("BASE_URL") + path;
}
```

Trong một tiến trình, `BASE_URL` có thể không thay đổi nên lời gọi trông có vẻ xác định. Nhưng kết quả phụ thuộc **môi trường chạy**, không chỉ `path`. Tốt hơn, truyền cấu hình dưới dạng giá trị:

```java
static String endpointFor(String baseUrl, String path) {
    return baseUrl + path;
}
```

Bản ví dụ chỉ minh họa tính tường minh của dependency; ứng dụng thật còn phải xử lý nối URL, encode ký tự, dấu `/`, scheme hợp lệ và chống đầu vào độc hại.

### 6.3. Locale và múi giờ mặc định

```java
static String lowercaseImplicit(String input) {
    return input.toLowerCase(); // Dựa vào default Locale.
}
```

Thao tác này có thể cho kết quả khác nhau tùy default locale của tiến trình, nhất là với ký tự như `I`. Cách làm có chủ đích:

```java
import java.util.Locale;

static String lowercaseForIdentifiers(String input) {
    return input.toLowerCase(Locale.ROOT);
}
```

`Locale.ROOT` phù hợp khi xử lý định danh không có ngôn ngữ người dùng. Nếu bài toán thật sự cần quy tắc ngôn ngữ, hãy **truyền Locale đúng của nghiệp vụ**, không mặc định mọi văn bản đều dùng ROOT.

Tương tự, đọc `ZoneId.systemDefault()` trong lõi nghiệp vụ có thể làm kết quả phụ thuộc máy chủ. Truyền một `ZoneId` hoặc mốc thời gian đã xác định nếu quy tắc cần múi giờ.

### 6.4. Đọc database mà dữ liệu tình cờ chưa thay đổi

```java
static int inventoryOf(String sku) {
    return repository.findQuantity(sku);
}
```

Đây là mã phác họa với `repository` do ứng dụng cung cấp. Dù một lần thử gọi mười lần đều trả `100`, kết quả vẫn phụ thuộc database, transaction hoặc mạng. Phép truy vấn có thể không ghi dữ liệu, nhưng nó là **phụ thuộc thế giới ngoài** và có thể thất bại/đổi kết quả.

Để tách lõi thuần:

```java
record Stock(int availableUnits) {}

static boolean canReserve(Stock stock, int requested) {
    return requested >= 0
            && stock.availableUnits() >= requested;
}
```

Repository lấy `Stock` ở ranh giới; hàm `canReserve` chỉ nhận **snapshot dữ liệu có nghĩa** và trả quyết định.

## 7. Ngẫu nhiên: chuỗi xác định theo seed vẫn có trạng thái

Một `Random` được tạo với seed cố định sinh một chuỗi có thể tái hiện theo hợp đồng thích hợp:

```java
import java.util.Random;

Random random = new Random(12345L);

int first = random.nextInt(100);
int second = random.nextInt(100);
```

Nhưng `random.nextInt(100)` làm tiến triển trạng thái bên trong `random`. Lời gọi không có tham số tường minh phản ánh **toàn bộ trạng thái bộ sinh**, và thứ tự gọi ảnh hưởng đến kết quả. Do đó không được gọi `random.nextInt` trên một đối tượng dùng chung là “hàm thuần” chỉ vì seed cố định.

Có thể chuyển từ “công việc tạo số ngẫu nhiên” sang “quyết định từ một giá trị đã được sinh”:

```java
static int chooseBucket(int randomValue, int bucketCount) {
    if (bucketCount <= 0) {
        throw new IllegalArgumentException("bucketCount must be positive");
    }

    return Math.floorMod(randomValue, bucketCount);
}
```

Ở shell:

```java
int draw = random.nextInt();
int bucket = chooseBucket(draw, 5);
```

`chooseBucket` là phép biến đổi thuần từ hai giá trị. Nguồn ngẫu nhiên nằm bên ngoài. Nếu cần tái hiện toàn bộ quá trình, có thể mô hình hóa trạng thái generator thành dữ liệu đầu vào/đầu ra, nhưng phải nêu rõ **thuật toán sinh số**, seed và phiên bản/hợp đồng tương ứng.

**Lưu ý:** Seed cố định làm chuỗi có thể tái hiện, không biến PRNG thành nguồn ngẫu nhiên an toàn mật mã. Những yêu cầu an ninh cần cơ chế và threat model phù hợp.

## 8. Vì sao “không sửa tham số” vẫn chưa đủ?

Một phương thức không gán lại tham số vẫn có thể sửa đối tượng mà tham số trỏ tới.

```java
import java.util.List;

static int countAndMark(List<String> items) {
    items.add("CHECKED");
    return items.size();
}
```

Method không ghi `items = ...`, nhưng `items.add` thay đổi collection mà bên ngoài cũng có thể nhìn thấy. Đây là tác dụng phụ.

Ngược lại, thao tác tính thuần:

```java
static int countLongNames(List<String> items) {
    return (int) items.stream()
            .filter(name -> name.length() >= 5)
            .count();
}
```

Nó không sửa `items`. Tuy nhiên, để suy luận cùng giá trị đầu vào thì kết quả cố định, phải coi **nội dung danh sách là giá trị đầu vào được quản lý đúng**. Nếu thread khác sửa list đồng thời, hoặc phần tử bên trong là đối tượng mutable bị thay đổi, đầu vào thực sự đang thay đổi.

### 8.1. Final reference không có nghĩa immutable object

```java
final List<String> names = new java.util.ArrayList<>();
names.add("Lan"); // Hợp lệ: final chỉ ngăn gán lại 'names'.
```

`final` bảo vệ **liên kết tham chiếu**, không bảo đảm nội dung đối tượng bất biến.

### 8.2. Record cũng không tự bất biến sâu

```java
record Group(List<String> names) {}

List<String> mutable = new java.util.ArrayList<>();
mutable.add("A");

Group group = new Group(mutable);

mutable.add("B");
System.out.println(group.names()); // [A, B]
```

Record ngăn gán lại field sau khi xây dựng, nhưng vẫn giữ tham chiếu tới danh sách mutable. Có thể dùng constructor phòng vệ:

```java
record ImmutableGroup(List<String> names) {
    ImmutableGroup {
        names = List.copyOf(names);
    }
}
```

`List.copyOf` tạo danh sách không cho sửa ở mức container, **không sao chép sâu phần tử mutable**. Trong ví dụ `String` bất biến, nó đủ để biểu diễn giá trị nhóm một cách ổn định.

### 8.3. Đầu vào là giá trị hay là tham chiếu có thể đổi?

Xét:

```java
final class Box {
    int amount;
    Box(int amount) { this.amount = amount; }
}

static int doubled(Box box) {
    return box.amount * 2;
}

Box box = new Box(10);
System.out.println(doubled(box)); // 20

box.amount = 30;
System.out.println(doubled(box)); // 60
```

Người gọi đã truyền **cùng một tham chiếu `box`**, nhưng **trạng thái mà tham chiếu đó trỏ tới đã khác**. Điều này nhắc ta rằng “cùng tham số” theo object identity không phải “cùng giá trị đầu vào” nếu đối tượng mutable.

Khi cần phân tích theo hàm thuần, nên dùng kiểu giá trị bất biến hoặc snapshot được quản lý rõ ràng, không dựa vào một tham chiếu có thể đổi nội dung giữa các lần chạy.

## 9. Biến cục bộ mutable có làm hỏng tính thuần không?

Không phải mọi thao tác gán là tác dụng phụ **quan sát được**.

```java
static long sum(int[] input) {
    long total = 0L;

    for (int value : input) {
        total = Math.addExact(total, value);
    }

    return total;
}
```

`total` thay đổi qua mỗi vòng lặp, nhưng chỉ tồn tại trong lời gọi. Nếu `input` là dữ liệu ổn định trong thời gian hàm chạy, hàm không sửa `input` và không đưa `total` ra ngoài như một tham chiếu mutable. Theo mô hình giá trị thông thường, đây là phép tính thuần trên nội dung mảng.

Tuy nhiên, mảng vẫn mutable và có thể bị sửa từ một thread khác. Một method thực sự dựa vào snapshot bất biến sẽ dễ suy luận hơn ở các ranh giới đồng thời.

Đoạn tương đương qua Stream:

```java
static long sumStream(int[] input) {
    return java.util.Arrays.stream(input)
            .mapToLong(value -> value)
            .reduce(0L, Math::addExact);
}
```

Cả hai có thể là **hàm thuần theo dữ liệu đầu vào ổn định**. Vòng lặp không kém thuần hơn chỉ vì nó cập nhật biến cục bộ.

### 9.1. Tính thuần là ranh giới quan sát, không phải cấm mọi cấp phát

Một hàm có thể tạo một `ArrayList` tạm để tính kết quả:

```java
static List<String> cleanedNames(List<String> source) {
    List<String> buffer = new java.util.ArrayList<>();

    for (String name : source) {
        buffer.add(name.strip());
    }

    return List.copyOf(buffer);
}
```

`buffer` không thoát khỏi hàm; kết quả được công bố là list không cho sửa chứa `String` bất biến. Dùng mutation **cục bộ và được đóng kín** có thể là một kỹ thuật hiện thực hiệu quả mà không làm thay đổi ngữ nghĩa giá trị của hàm.

Đừng nhầm “không dùng toán tử `=` sau khai báo” với “không có observable side effect”. Ngược lại, việc **một method có nhiều lambda** không bảo đảm nó thuần nếu các lambda truy cập hoặc sửa trạng thái dùng chung.

## 10. Tính thuần không đồng nghĩa idempotence

Một hàm/operation **idempotent** khi thực hiện lặp lại có kết quả hoặc trạng thái cuối tương đương với thực hiện một lần, theo nghĩa mà hợp đồng quy định.

Ví dụ chuẩn hóa chuỗi:

```java
import java.util.Locale;

static String normalize(String input) {
    return input.strip().toLowerCase(Locale.ROOT);
}

String x = "  JAVA  ";

System.out.println(normalize(x));            // java
System.out.println(normalize(normalize(x))); // java
```

Ta có thể kiểm tra:

\[
normalize(normalize(x)) = normalize(x)
\]

Đây là **tính lũy đẳng của phép chuẩn hóa** trong miền dữ liệu được đặc tả.

Nhưng một thao tác **có tác dụng phụ** cũng có thể idempotent xét theo trạng thái cuối:

```java
final class FlagStore {
    private boolean enabled;

    void enable() {
        enabled = true;
    }

    boolean isEnabled() {
        return enabled;
    }
}

FlagStore store = new FlagStore();

store.enable();
store.enable();

System.out.println(store.isEnabled()); // true
```

Gọi `enable` hai lần có thể để lại cùng trạng thái cuối như gọi một lần, nhưng phương thức đã **sửa trạng thái bên ngoài**. Vì vậy:

- **Idempotence** nói về quan hệ giữa một và nhiều lần áp dụng.
- **Purity** nói về phụ thuộc đầu vào và tác dụng phụ quan sát được.
- Hai thuộc tính có thể cùng tồn tại, nhưng **không suy ra lẫn nhau**.

Trong HTTP hoặc database, operation idempotent không đồng nghĩa “không có side effect”. Thao tác ghi cùng một trạng thái nhiều lần vẫn là thao tác ghi.

## 11. Tính thuần không đồng nghĩa thread-safety

Một hàm thuần trên dữ liệu bất biến thường dễ chạy song song vì không chia sẻ mutable state giữa các lần gọi. Nhưng **một method thread-safe không mặc nhiên thuần**:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class SafeCounter {
    private final AtomicInteger counter = new AtomicInteger();

    int increment() {
        return counter.incrementAndGet();
    }
}
```

`AtomicInteger` hỗ trợ cập nhật nguyên tử trong ngữ cảnh này, nên việc tăng bộ đếm có thể được thực hiện an toàn với nhiều thread theo hợp đồng. Nhưng method `increment` **có side effect**, phụ thuộc vào trạng thái hiện tại và không phải hàm thuần.

Ngược lại, một phép tính thuần có thể vẫn **không phù hợp về mặt tài nguyên**: đệ quy quá sâu có thể gây `StackOverflowError`; tạo mảng rất lớn có thể cạn bộ nhớ. Tính thuần không phải cam kết rằng mọi đầu vào đều có thể xử lý trong tài nguyên hữu hạn.

### 11.1. Stream API không tự làm callback thuần

```java
List<Integer> values = List.of(1, 2, 3);
AtomicInteger counter = new AtomicInteger();

List<Integer> output = values.parallelStream()
        .map(value -> {
            counter.incrementAndGet(); // Side effect quan sát được.
            return value * 2;
        })
        .toList();
```

Kết quả `output` có thể vẫn là `[2, 4, 6]`. `AtomicInteger` giúp thao tác tăng thread-safe, nhưng **callback không thuần**. Thứ tự callback có thể khác, và việc dùng biến đếm làm logic nghiệp vụ có thể khiến kết quả phụ thuộc vào thứ tự thực thi.

Cách thuần:

```java
List<Integer> output = values.parallelStream()
        .map(value -> value * 2)
        .toList();
```

Nếu cần số lượng phần tử, hãy tính nó như **dữ liệu kết quả** bằng `count()` hoặc một collector phù hợp, không nhất thiết dùng side effect của mapper.

## 12. Memoization và cache: một trường hợp cần phân tích tinh tế

**Memoization** lưu kết quả của phép tính để tránh tính lại:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class Squarer {
    private final ConcurrentMap<Integer, Long> cache =
            new ConcurrentHashMap<>();

    long square(int value) {
        return cache.computeIfAbsent(
                value,
                v -> (long) v * v
        );
    }
}
```

Ở đây đối tượng `cache` được cập nhật nội bộ, nên nếu hiểu “không sửa bất kỳ vùng nhớ nào” theo nghĩa tuyệt đối thì implementation có mutation. Nhưng nếu:

- Cache không bị lộ ra ngoài.
- Key/value là giá trị bất biến.
- Hàm tính toán và chính sách tra cache không làm sai kết quả.
- Không có hiệu ứng phụ khác, callback không đọc trạng thái ngoại vi.
- Đồng thời được xử lý theo hợp đồng.
- Ngữ nghĩa công bố chỉ là **giá trị của `square(value)`**.

thì `square` có thể được xem là **thuần theo quan sát giá trị nghiệp vụ** (*observationally pure*): thay một lần gọi bằng giá trị bình phương không đổi kết quả nghiệp vụ.

Cần nói rõ **phạm vi quan sát**. Khi ứng dụng có thể đọc số lần cache miss, xem kích thước cache, hoặc điều chỉnh chính sách theo trạng thái cache, những hiệu ứng đó trở nên quan sát được. Ngoài ra, thời gian phản hồi, bộ nhớ và khả năng lỗi tài nguyên vẫn là thuộc tính vận hành quan trọng, dù ta thường tách chúng khỏi mô hình thuần của giá trị.

### 12.1. Cache không tự làm một hàm không thuần trở thành thuần

```java
long nowCached(int key) {
    return cache.computeIfAbsent(
            key,
            ignored -> System.currentTimeMillis()
    );
}
```

Đây là đoạn phác họa với `cache` do ứng dụng quản lý. Kết quả cho một `key` có thể ổn định **sau lần đầu** vì cache lưu một thời điểm. Nhưng giá trị đó phụ thuộc vào **thời gian lần truy cập đầu tiên**, một đầu vào ẩn. Cùng `key` trong hai phiên mới có thể cho kết quả khác. Cache chỉ **che** phụ thuộc ẩn, không xóa nó.

Mẹo kiểm tra: khi thấy memoization, hãy hỏi **hàm gốc có thuần không?**. Caching chỉ là một chiến lược tối ưu an toàn về ngữ nghĩa khi nó giữ được hợp đồng giá trị và lifecycle của dữ liệu.

## 13. Ngoại lệ và tính thuần: nói rõ miền hợp lệ

Xét:

```java
static int inverseLike(int n) {
    if (n == 0) {
        throw new IllegalArgumentException("n must not be zero");
    }

    return 100 / n;
}
```

Một quan niệm cực đoan có thể nói “cứ ném exception là không thuần”. Trong thực tế thiết kế Java, cần **nêu rõ mô hình lỗi**:

- Trên miền `n != 0`, đây là phép tính xác định không có side effect.
- Với `n == 0`, method ném ngoại lệ có thể dự đoán được từ đầu vào; điều đó khác căn bản với lỗi I/O hoặc một trạng thái ngoại vi không đoán được.
- Trong lý thuyết hàm thuần chặt chẽ, ngoại lệ và phép tính không toàn phần cần được mô hình hóa cẩn thận; không thể mặc nhiên xem mọi phép thay thế vẫn hợp lệ trong mọi ngữ cảnh Java có exception.

Khi muốn **lỗi cũng là dữ liệu**, có thể trả một kiểu kết quả:

```java
sealed interface DivisionResult
        permits DivisionSuccess, DivisionFailure {}

record DivisionSuccess(int value) implements DivisionResult {}

record DivisionFailure(String reason) implements DivisionResult {}

static DivisionResult divide(int numerator, int denominator) {
    if (denominator == 0) {
        return new DivisionFailure("DIVISION_BY_ZERO");
    }

    if (numerator == Integer.MIN_VALUE && denominator == -1) {
        return new DivisionFailure("INTEGER_OVERFLOW");
    }

    return new DivisionSuccess(numerator / denominator);
}
```

Giờ mọi trường hợp đã được mô hình hóa thành **giá trị**, không cần dựa vào exception để mô tả nhánh thiếu kết quả. Điều đó hỗ trợ hợp thành và kiểm thử. Tuy nhiên, không nhất thiết mọi chương trình Java đều phải dùng `Result`; điều quan trọng là **hợp đồng lỗi tường minh** và không âm thầm biến lỗi hạ tầng thành giá trị thành công giả.

## 14. Hàm thuần không bảo đảm “đáp án đúng”

Một method có thể thuần nhưng sai yêu cầu nghiệp vụ:

```java
static long incorrectDiscount(long amountVnd) {
    return amountVnd / 100; // Luôn tính 1%, dù yêu cầu là 10%.
}
```

Nó xác định, không có side effect, và thỏa một số quan hệ số học. Nhưng kết quả vẫn **sai** theo đặc tả nếu cần giảm `10%`.

Do đó, tách ba mục tiêu:

| Mục tiêu | Câu hỏi |
| --- | --- |
| **Purity** | Logic có phụ thuộc và làm thay đổi trạng thái bên ngoài không? |
| **Correctness** | Logic có hiện thực đúng đặc tả nghiệp vụ không? |
| **Performance/resource safety** | Logic có kết thúc và dùng tài nguyên chấp nhận được không? |

Tính thuần giúp correctness **dễ chứng minh và kiểm thử hơn**, không tự thay thế yêu cầu nghiệp vụ, xử lý overflow, đo hiệu năng hay giới hạn dữ liệu.

### 14.1. Deterministic overflow vẫn có thể sai

```java
int total = Integer.MAX_VALUE + 1;
System.out.println(total); // -2147483648
```

Java `int` có hành vi tràn số theo quy tắc xác định. Kết quả không “ngẫu nhiên”, nhưng nếu nghiệp vụ yêu cầu số tiền dương và không được tràn, chương trình vẫn sai.

Hàm thuần có thể chủ động dùng `Math.addExact`/`Math.multiplyExact` để phát hiện overflow, hoặc dùng một mô hình số lớn hơn. Quyết định này thuộc **hợp đồng tính toán**, không phải kết luận rút ra từ việc “hàm có thuần hay không”.

## 15. Thiết kế functional core và imperative shell

Một ứng dụng luôn cần tác dụng phụ ở đâu đó: đọc yêu cầu HTTP, lấy giá từ database, ghi đơn hàng, gửi thông báo hoặc đọc đồng hồ. Thiết kế thực dụng là **đưa hiệu ứng ra một ranh giới rõ**, còn phần logic quyết định dựa trên dữ liệu là hàm thuần.

```mermaid
flowchart TD
    A["Request / DB / Clock / Config"] --> B["Imperative shell: đọc và xác thực"]
    B --> C["Giá trị đầu vào bất biến"]
    C --> D["Pure core: tính toán / ra quyết định"]
    D --> E["Kết quả giá trị bất biến"]
    E --> F["Imperative shell: ghi DB / HTTP / log"]
```

Mô hình:

```text
Dữ liệu từ bên ngoài
     ↓
Adapter thu thập + kiểm tra
     ↓
PureFunction(đầu vào đã xác thực, quy tắc rõ ràng)
     ↓
Giá trị kết quả / mô tả lệnh cần thực hiện
     ↓
Adapter áp dụng tác dụng phụ và phản hồi
```

### 15.1. Ví dụ nghiệp vụ: tính báo giá

Giả sử cần tính tiền hàng và vận chuyển. Yêu cầu:

- Dòng hàng có mã `sku`, giá đơn vị VND không âm và số lượng dương.
- Lấy tổng tiền hàng, áp dụng phần trăm giảm giá.
- Dùng phí vận chuyển nếu tổng **sau giảm** thấp hơn ngưỡng.
- Không âm thầm cho tràn `long`.
- Giá đã được xác thực và cấp bởi server; client không tự quyết định giá thanh toán.

Các phần **thuần**:

1. Validate bất biến đơn giản của các giá trị.
2. Tính tiền từng dòng.
3. Gộp tổng, giảm giá, phí vận chuyển.
4. Trả `Quote` dưới dạng giá trị.

Các phần **không thuần**:

1. Nhận HTTP request.
2. Truy vấn catalog giá hiện hành.
3. Đọc chính sách/cấu hình đang hiệu lực.
4. Ghi đơn hàng, gửi email hoặc log.
5. Đọc thời gian để xác định chính sách theo ngày.

Với cấu trúc này, cùng một bộ **giá và quy tắc đã chốt**, hàm tính báo giá không cần biết khi nào request tới hoặc database đang có bao nhiêu kết nối.

## 16. Chương trình Java 17 hoàn chỉnh: cùng giá trị, khác tính thuần

Lưu đoạn sau thành `PureFunctionBoundariesDemo.java`. Mục tiêu là cho thấy ba tầng:

1. **Dữ liệu giá trị** được kiểm tra trong constructor.
2. **Pure core** trả `Quote`, không log hay truy vấn hệ thống.
3. **Imperative shell** gọi lõi thuần rồi thực hiện I/O/log riêng.

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;

public class PureFunctionBoundariesDemo {

    public record Line(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    unitPriceVnd < 0L ||
                    quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    public record PricingPolicy(
            int discountPercent,
            long freeShippingAtVnd,
            long shippingFeeVnd
    ) {
        public PricingPolicy {
            if (discountPercent < 0 ||
                    discountPercent > 100 ||
                    freeShippingAtVnd < 0L ||
                    shippingFeeVnd < 0L) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long discountVnd,
            long shippingFeeVnd,
            long totalVnd
    ) {}

    // Pure core: không đọc đồng hồ, không log,
    // không ghi DB, không sửa source.
    public static Quote calculate(
            List<Line> source,
            PricingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<Line> lines = List.copyOf(source);

        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty cart");
        }

        long subtotal = lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        line.quantity()
                ))
                .reduce(0L, Math::addExact);

        long discount = Math.multiplyExact(
                subtotal,
                policy.discountPercent()
        ) / 100L;

        long afterDiscount =
                Math.subtractExact(subtotal, discount);

        long shippingFee =
                afterDiscount >= policy.freeShippingAtVnd()
                        ? 0L
                        : policy.shippingFeeVnd();

        long total = Math.addExact(
                afterDiscount,
                shippingFee
        );

        return new Quote(
                subtotal,
                discount,
                shippingFee,
                total
        );
    }

    // Pure core: thời điểm hiện tại là đầu vào tường minh.
    public static boolean validAt(
            Instant expiresAt,
            Instant checkedAt
    ) {
        Objects.requireNonNull(expiresAt, "expiresAt");
        Objects.requireNonNull(checkedAt, "checkedAt");
        return checkedAt.isBefore(expiresAt);
    }

    // Dù trả đúng Quote, method này có side effect:
    // nó gọi một Consumer có thể ghi log hoặc I/O.
    public static Quote calculateAndAudit(
            List<Line> lines,
            PricingPolicy policy,
            Consumer<Quote> audit
    ) {
        Objects.requireNonNull(audit, "audit");
        Quote quote = calculate(lines, policy);
        audit.accept(quote);
        return quote;
    }

    // Kết quả ổn định tuyệt đối nhưng vẫn không thuần.
    static int stableButImpure(AtomicInteger counter) {
        counter.incrementAndGet();
        return 42;
    }

    public static void main(String[] args) {
        List<Line> cart = List.of(
                new Line("BOOK", 100_000L, 2),
                new Line("PEN", 40_000L, 1)
        );

        PricingPolicy policy =
                new PricingPolicy(10, 300_000L, 30_000L);

        Quote first = calculate(cart, policy);
        Quote second = calculate(cart, policy);

        System.out.println(first);
        // Quote[subtotalVnd=240000,
        //       discountVnd=24000,
        //       shippingFeeVnd=30000,
        //       totalVnd=246000]

        System.out.println(first.equals(second)); // true

        AtomicInteger calls = new AtomicInteger();

        System.out.println(stableButImpure(calls)); // 42
        System.out.println(stableButImpure(calls)); // 42
        System.out.println(calls.get());           // 2

        calculateAndAudit(
                cart,
                policy,
                quote -> System.out.println(
                        "AUDIT total=" + quote.totalVnd()
                )
        );

        Instant expiry =
                Instant.parse("2027-01-01T00:00:00Z");
        Instant checked =
                Instant.parse("2026-12-07T00:00:00Z");

        System.out.println(validAt(expiry, checked)); // true
    }
}
```

### 16.1. Đọc ví dụ theo ba lớp ý nghĩa

| Thành phần | Giá trị trả ổn định? | Có hiệu ứng quan sát được? | Đánh giá |
| --- | --- | --- | --- |
| `calculate(cart, policy)` | Có, với cùng dữ liệu hợp lệ | Không, theo mô hình giá trị đã chọn | Pure core |
| `validAt(expiry, checked)` | Có, vì thời gian là tham số | Không | Pure core |
| `stableButImpure(calls)` | Luôn trả 42 | Có, tăng counter | Không thuần |
| `calculateAndAudit(..., audit)` | Quote vẫn giống `calculate` khi audit thành công | Có, gọi callback audit | Không thuần nếu callback gây hiệu ứng |
| `main` | Không xem là phép tính thuần | Có, in stdout | Imperative shell |

Việc gọi `calculateAndAudit` tách rõ **kết quả tính toán** và **lệnh audit**. `calculate` không cần biết stdout hoặc database là gì, còn application shell có thể quyết định ghi log ở đâu.

**Giới hạn ví dụ:** Chương trình minh họa chiết khấu tính theo phần nguyên VND, không xử lý thuế/hoàn tiền, không cho phép giỏ rỗng và không tự xác thực rằng giá đến từ catalog đáng tin cậy. `Math.multiplyExact` có thể ném `ArithmeticException` nếu `subtotal × discountPercent` vượt `long` dù tổng tiền vẫn vừa `long`; một hệ thống tài chính thật cần mô hình tính tiền, quy tắc làm tròn và xử lý lỗi số học đã được thiết kế đầy đủ.

### 16.2. Snapshot không tự bảo đảm an toàn khi nguồn đổi đồng thời

`List.copyOf(source)` đưa danh sách vào một cấu trúc không cho sửa về mặt container, nhưng nếu `source` đang bị thread khác sửa **ngay trong lúc tạo snapshot**, không có lời hứa rằng việc sao chép sẽ là một transaction nguyên tử. Với nguồn mutable dùng chung, ứng dụng cần quản lý quyền sở hữu, đồng bộ hoặc lấy snapshot nhất quán trước khi gọi lõi.

Trong ví dụ, `Line` và `PricingPolicy` chỉ chứa `String`/primitive, nên không có thành phần mutable ẩn trong record. Với record chứa `List<MutableItem>` hoặc `byte[]`, cần phòng vệ sâu hơn.

## 17. Kiểm thử: hai lần trả giống nhau chưa phải kiểm chứng tính thuần

Kiểm thử phổ biến:

```java
int a = stableButImpure(counter);
int b = stableButImpure(counter);

assertEquals(a, b); // Pass!
```

Bài test này **đúng về giá trị trả về**, nhưng không thể kết luận method thuần. Nếu `counter` thay đổi, test không phát hiện tác dụng phụ.

Nên kết hợp ít nhất ba loại kiểm tra:

1. **Giá trị:** kết quả phù hợp expected và giữ các quy luật nghiệp vụ.
2. **Đầu vào/đối tượng liên quan:** method không sửa dữ liệu mà nó không sở hữu.
3. **Ranh giới hiệu ứng:** pure core không thực hiện log, ghi DB, truy cập đồng hồ hoặc gọi adapter ngoài ý muốn.

### 17.1. JUnit 5: test trực tiếp pure core

Đoạn sau dùng những kiểu public lồng trong `PureFunctionBoundariesDemo`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class PureFunctionBoundariesDemoTest {

    private final List<PureFunctionBoundariesDemo.Line> cart =
            List.of(
                    new PureFunctionBoundariesDemo.Line(
                            "BOOK", 100_000L, 2
                    ),
                    new PureFunctionBoundariesDemo.Line(
                            "PEN", 40_000L, 1
                    )
            );

    private final PureFunctionBoundariesDemo.PricingPolicy policy =
            new PureFunctionBoundariesDemo.PricingPolicy(
                    10, 300_000L, 30_000L
            );

    @Test
    void sameValuesProduceSameQuote() {
        var first = PureFunctionBoundariesDemo.calculate(
                cart, policy
        );

        var second = PureFunctionBoundariesDemo.calculate(
                cart, policy
        );

        assertEquals(first, second);
        assertEquals(246_000L, first.totalVnd());
    }

    @Test
    void calculationDoesNotMutateSourceList() {
        List<PureFunctionBoundariesDemo.Line> source =
                new java.util.ArrayList<>(cart);

        List<PureFunctionBoundariesDemo.Line> before =
                List.copyOf(source);

        PureFunctionBoundariesDemo.calculate(source, policy);

        assertEquals(before, source);
    }

    @Test
    void stableReturnDoesNotImplyPurity() {
        AtomicInteger counter = new AtomicInteger();

        int first = PureFunctionBoundariesDemo
                .stableButImpure(counter);

        int second = PureFunctionBoundariesDemo
                .stableButImpure(counter);

        assertEquals(first, second);
        assertEquals(42, first);
        assertEquals(2, counter.get()); // Side effect đã xảy ra.
    }

    @Test
    void auditIsOutsidePureCalculation() {
        List<PureFunctionBoundariesDemo.Quote> audit =
                new java.util.ArrayList<>();

        var expected = PureFunctionBoundariesDemo.calculate(
                cart, policy
        );

        assertTrue(audit.isEmpty());

        var actual = PureFunctionBoundariesDemo.calculateAndAudit(
                cart, policy, audit::add
        );

        assertEquals(expected, actual);
        assertEquals(List.of(expected), audit);
    }
}
```

Những test này giúp kiểm tra hợp đồng **giá trị**, **không sửa đầu vào** và **tác dụng phụ được tách ở callback audit**. Chúng vẫn không phải chứng minh hình thức rằng implementation không bao giờ đọc một biến toàn cục. Vì thế còn cần **xem xét dependency, code review và thiết kế API**.

### 17.2. Property/metamorphic testing hữu ích nhưng có giới hạn

Với một hàm thuần `square`:

```java
static long square(int n) {
    return (long) n * n;
}
```

Ta có thể kiểm tra tính chất:

```text
square(-n) == square(n)
```

trong miền `int` hợp lệ và khi biểu diễn `-n` không tràn. Nếu dùng `int` và kiểm tra `n == Integer.MIN_VALUE`, `-n` tràn; cần xác định miền hoặc chuyển `n` sang `long` trước khi đổi dấu.

Nhưng một hàm sai luôn trả `0` cũng thỏa quan hệ đối xứng. Tương tự, một hàm có tác dụng phụ vẫn có thể tạo kết quả tuân theo mọi đẳng thức số học. Do đó:

- **Property test** kiểm tra những thuộc tính đã chọn.
- **Metamorphic test** kiểm tra quan hệ giữa các lần chạy có đầu vào liên hệ.
- **Purity review** còn phải kiểm tra cả nguồn dữ liệu, aliasing và hiệu ứng quan sát được.

Không nên gọi “hai kết quả bằng nhau” là một kiểm thử đầy đủ của tính thuần.

## 18. Dấu hiệu cảnh báo khi review mã

Khi một method được giới thiệu là “pure”, hãy rà soát những mẫu sau:

| Mẫu trong code | Câu hỏi phải đặt ra |
| --- | --- |
| `System.out.println`, logger, metric recorder | Có ghi hiệu ứng ra ngoài không? |
| `System.currentTimeMillis`, `Instant.now` | Thời gian có được truyền tường minh không? |
| `Math.random`, `Random` chia sẻ | Trạng thái ngẫu nhiên có đang ẩn không? |
| `System.getenv`, `System.getProperty` | Kết quả có phụ thuộc môi trường không? |
| `Locale.getDefault`, `ZoneId.systemDefault` | Có phụ thuộc cấu hình máy/người dùng không? |
| Repository, HTTP client, file I/O | Dữ liệu ngoài có được chuyển thành input trước khi tính không? |
| `static` mutable fields, `AtomicInteger` | Có trạng thái dùng chung được đọc/ghi không? |
| `List.add`, `Map.put`, setter | Đang sửa object thuộc quyền sở hữu ai? |
| `record` chứa mảng hoặc collection | Có defensive copy và ngữ nghĩa giá trị chưa? |
| `Stream.map` gọi log/ghi DB | Side effect có bị giấu trong callback không? |
| Cache bên trong method | Cache có giữ nguyên hợp đồng giá trị và không lộ trạng thái không? |
| `try/catch` trả mặc định cho mọi lỗi | Có đang che lỗi môi trường thành kết quả hợp lệ giả không? |

Đây là **dấu hiệu để đặt câu hỏi**, không phải quy tắc “thấy API nào là cấm tuyệt đối”. Ví dụ logger có thể cần thiết ở application shell, cache có thể là một tối ưu an toàn về ngữ nghĩa, và biến cục bộ mutable có thể không phải side effect bên ngoài.

## 19. Ranh giới khi áp dụng trong hệ thống thực tế

### 19.1. Truy vấn dữ liệu: lấy snapshot trước khi tính

Đừng đặt logic phức tạp trong một hàm vừa đọc database vừa tính báo cáo rồi tự nhận nó là thuần:

```java
// Một use case có I/O, không phải hàm thuần.
Report buildReport() {
    List<Order> orders = repository.loadOrders();
    return calculateReport(orders);
}
```

Phân biệt:

- `repository.loadOrders()`: adapter đọc dữ liệu, phụ thuộc trạng thái hệ thống.
- `calculateReport(orders)`: phép tính có thể thuần nếu dữ liệu được mô hình hóa rõ, bất biến và không có hiệu ứng ẩn.
- `buildReport()`: orchestration/use case có I/O, **không** phải một pure function toàn bộ.

### 19.2. Các phụ thuộc được inject chưa chắc là đầu vào thuần

Một service có thể dùng constructor injection:

```java
final class ReportService {
    private final Clock clock;
    private final Repository repository;

    ReportService(Clock clock, Repository repository) {
        this.clock = clock;
        this.repository = repository;
    }
}
```

Đây là đoạn cấu trúc, với `Repository` do ứng dụng định nghĩa. Dependency injection làm phụ thuộc **hiển thị trong kiến trúc**, nhưng **không tự làm các method đọc clock hoặc repository thành pure**. Muốn có lõi thuần, method tính toán vẫn cần nhận **giá trị đầu vào** đã được chụp/đọc ở ranh giới.

### 19.3. Retry, cache và hiệu ứng

Một phép tính thuần có thể được **gọi lại** hoặc memoize theo đầu vào mà không tạo thêm tác dụng phụ nghiệp vụ. Một lời gọi gửi email hoặc thu tiền thì khác:

```text
calculateQuote(input)  → có thể lặp lại để tính theo cùng dữ liệu

chargeCard(command)     → có tác dụng phụ bên ngoài
                         → retry có thể trừ tiền hai lần
```

Không nên suy ra “kết quả lần đầu và lần hai giống nhau” thì retry an toàn. Với thao tác có side effect, cần idempotency key, transaction, outbox hoặc cơ chế tra soát phù hợp.

### 19.4. Dữ liệu bất biến và xử lý song song

Khi các hàm map/filter/reduce thuần trên dữ liệu ổn định, pipeline song song có ít rủi ro race ở tầng business logic hơn. Nhưng vẫn phải xét:

- Hàm gộp có **tính kết hợp** và phần tử đơn vị phù hợp không?
- Nguồn có được sửa đồng thời không?
- Kết quả có ràng buộc encounter order không?
- Có overflow hoặc sai số floating-point khi gộp khác thứ tự không?
- Chi phí chia tác vụ và gộp kết quả có đáng để chạy song song không?

Tính thuần giúp suy luận tốt hơn, **không phải bảo đảm hiệu năng hay thứ tự lịch thực thi**.

## 20. Những nhầm lẫn thường gặp

**“Hai lần gọi trả cùng số nghĩa là pure.”** Không. Hàm vẫn có thể ghi log, tăng counter hoặc sửa database.

**“Hàm xác định thì luôn thuần.”** Không. Một state machine cập nhật trạng thái có thể xác định nhưng vẫn có side effect.

**“Hàm đọc database không ghi dữ liệu thì pure.”** Không theo mô hình hàm thuần từ tham số; kết quả phụ thuộc trạng thái dữ liệu ngoài, transaction và lỗi I/O.

**“Môi trường chưa đổi nên `System.getenv` là đầu vào cố định.”** Sự ổn định tình cờ không biến dependency ẩn thành tham số tường minh.

**“Dùng seed cố định làm mọi `Random.nextInt` thuần.”** Không. Generator có trạng thái tiến triển; mỗi lần gọi tiêu thụ trạng thái.

**“`final` bảo đảm object không thể đổi.”** Không. `final` chỉ ngăn gán lại tham chiếu, không đóng băng đối tượng.

**“Java record luôn bất biến sâu.”** Không. Record chứa mảng hoặc collection mutable vẫn có thể bị sửa qua alias.

**“Dùng biến cục bộ `total += value` là có side effect theo nghĩa làm hàm không thuần.”** Không nhất thiết. Mutation nội bộ không quan sát được có thể là một chi tiết hiện thực.

**“Cache có mutable map nên không thể bao giờ xem phép tính là observationally pure.”** Cần xét ranh giới quan sát và hợp đồng. Cache nội bộ có thể không đổi ngữ nghĩa giá trị, nhưng nó vẫn có chi phí vận hành.

**“Dùng cache thì hàm phụ thuộc thời gian trở thành thuần.”** Không. Cache có thể chỉ giữ lại kết quả phụ thuộc thời điểm gọi đầu tiên.

**“Idempotent nghĩa là không có side effect.”** Không. Ghi cùng một trạng thái nhiều lần vẫn có tác dụng phụ.

**“Thread-safe đồng nghĩa pure.”** Không. `AtomicInteger.incrementAndGet` là thread-safe nhưng có thay đổi trạng thái.

**“Stream.map làm mọi lambda thuần.”** Không. Lambda có thể làm I/O hoặc cập nhật trạng thái dùng chung.

**“Hàm thuần luôn đúng và nhanh.”** Không. Một công thức sai vẫn có thể thuần; một thuật toán thuần vẫn có thể chậm, tràn số hoặc tràn stack.

**“Không có exception nghĩa là không có hiệu ứng.”** Không. Một method có thể âm thầm sửa trạng thái và trả về bình thường.

## 21. Bài tập vận dụng

### Bài 1 — Phân loại method theo hành vi

Cho:

```java
static int a(int x) { return x * 2; }

static int b(int x) {
    System.out.println(x);
    return x * 2;
}

static int c(int x) {
    return x + GLOBAL_OFFSET;
}

static int d(int x, int offset) {
    return x + offset;
}
```

Giả sử `GLOBAL_OFFSET` là một biến mutable dùng chung. Phân loại theo **đầu ra có thể xác định**, **phụ thuộc ẩn** và **side effect**. Phát biểu rõ điều kiện cần để `a` và `d` được xem là thuần.

**Gợi ý:** `b` có hiệu ứng in; `c` phụ thuộc biến ngoài. `a` và `d` là các phép tính trên primitive không gây hiệu ứng bên ngoài trong miền số học Java.

### Bài 2 — Stable but impure

Viết method luôn trả `"OK"` nhưng tăng một `AtomicInteger` dùng chung. Viết hai test:

1. Test chỉ so sánh giá trị trả về hai lần — có pass không?
2. Test kiểm tra biến đếm trước/sau — phát hiện điều gì?

Giải thích vì sao test thứ nhất **không chứng minh tính thuần**.

### Bài 3 — Thay tham chiếu biểu thức

Với `int result = square(7) + square(7)`, hãy thay lời gọi bằng giá trị số. Sau đó thêm `System.out.println` vào `square` rồi giải thích vì sao phép thay chỉ còn bảo toàn **giá trị số học** mà không bảo toàn **hành vi quan sát được**.

### Bài 4 — Tách Clock khỏi logic

Một method `isPromotionActive(Instant expiresAt)` gọi `Instant.now()` bên trong. Hãy đổi thành:

```java
boolean isPromotionActive(
        Instant expiresAt,
        Instant checkedAt
)
```

Viết test với một `Instant` trước hạn và một `Instant` đúng tại hạn. Chỉ rõ quy tắc có tính bao gồm hay không bao gồm thời điểm hết hạn.

### Bài 5 — State machine theo kiểu giá trị

Từ `Counter.incrementAndGet` có mutable field, hãy thiết kế:

```java
record CounterState(int value) {}

CounterState increment(CounterState state)
```

So sánh khả năng gọi lại, caching và kiểm thử của hai mô hình. Lưu ý `Math.addExact` khi tăng vượt `Integer.MAX_VALUE`.

### Bài 6 — Dữ liệu bất biến và aliasing

Một `record Team(List<String> members)` được tạo từ `ArrayList` rồi nguồn bị thêm phần tử. Hãy dự đoán `team.members()` trước và sau thay đổi. Viết constructor dùng `List.copyOf`. Giải thích vì sao kết luận vẫn phải xem xét **phần tử mutable** nếu thay `String` bằng một đối tượng có setter.

### Bài 7 — Memoization có thật sự giữ hợp đồng?

So sánh cache của `square(x)` với cache của `System.currentTimeMillis()` theo khóa người dùng. Trường hợp nào có thể bảo toàn ngữ nghĩa giá trị qua các lần gọi? Vì sao trạng thái môi trường ở lần gọi đầu có thể làm trường hợp thứ hai không thuần?

### Bài 8 — Idempotence và purity

Cho hai phép:

1. `normalize(normalize(text)) == normalize(text)`.
2. `store.setEnabled(true)` gọi hai lần, trạng thái cuối vẫn `true`.

Hàm/operation nào có thể thuần? Operation nào vẫn có side effect? Vì sao chỉ kiểm tra **trạng thái cuối** chưa đủ để phát hiện mọi hiệu ứng?

### Bài 9 — Đánh giá callback của parallel Stream

Một mapper trong `parallelStream()` tăng `AtomicInteger` rồi trả `value * 2`. Hãy giải thích:

- Vì sao `toList()` vẫn có thể trả dữ liệu đúng?
- Vì sao mapper không thuần?
- Thread-safety của `AtomicInteger` giải quyết điều gì, không giải quyết điều gì?
- Viết lại pipeline chỉ trả danh sách biến đổi và tính số phần tử bằng kết quả riêng.

### Bài 10 — Phân biệt ba tiêu chí

Một hàm thuần tính `1_000_000!` bằng `long` và đệ quy tuyến tính. Hãy đánh giá riêng **purity**, **correctness với dữ liệu lớn** và **resource safety**. Đề xuất mô hình `BigInteger` và thuật toán lặp hoặc giải pháp có giới hạn dữ liệu phù hợp, thay vì chỉ nói “hàm thuần nên an toàn”.

### Bài 11 — Tạo biên giới core/shell

Thiết kế một ứng dụng tạo báo giá:

1. Shell lấy giá từ catalog và chính sách giảm giá hiệu lực.
2. Core nhận danh sách dòng giá bất biến và quy tắc.
3. Core trả `Quote` mà không ghi log hoặc gọi database.
4. Shell ghi sự kiện báo giá và trả HTTP response.
5. Test core không cần khởi động Spring hoặc mock database.

Chỉ ra chính xác method nào thuần, method nào điều phối hiệu ứng và cách truyền dữ liệu từ shell sang core.

### Bài 12 — Kiểm thử tính thuần có giới hạn gì?

Một test chạy một hàm hai lần, so sánh `equals` của kết quả và kiểm tra đầu vào không thay đổi. Hãy liệt kê những side effect mà test ấy vẫn có thể bỏ sót (log, file, biến toàn cục, metric, mạng). Đề xuất cách review dependency và tách adapter để kiểm soát các hiệu ứng này.

### Câu hỏi tự kiểm tra

**Nếu `f(x)` luôn trả cùng kết quả với cùng `x` trong mọi test đã viết, có thể kết luận `f` là hàm thuần không?**

**Không.** Các test ấy mới quan sát một phần hành vi. Hàm còn có thể phụ thuộc trạng thái/môi trường ẩn, sửa đối tượng dùng chung hoặc gây hiệu ứng mà test không kiểm tra. Muốn kết luận theo một mô hình rõ ràng, phải xét **tất cả đầu vào có ý nghĩa**, **tác dụng phụ quan sát được**, quyền sở hữu dữ liệu và **tính trong suốt tham chiếu**.

## 22. Tổng kết

**Tính xác định và tính thuần khiết có liên quan nhưng không đồng nhất.** Một phương thức có thể **xác định** vì mọi bước cập nhật trạng thái đều tuân theo quy tắc, hoặc có thể **trả một giá trị ổn định** trong hàng nghìn lần gọi. Nhưng nếu nó âm thầm ghi log, thay đổi bộ đếm, đọc trạng thái ngoài hoặc ảnh hưởng đến đối tượng được chia sẻ, nó không đáp ứng hợp đồng của một hàm thuần theo ngữ nghĩa giá trị thông thường.

Ba ý cần giữ:

1. **Xét toàn bộ hành vi, không chỉ return value.** Hỏi lời gọi có thể được thay bằng giá trị tương ứng mà không làm đổi điều gì bên ngoài hay không.
2. **Làm rõ đầu vào và quyền sở hữu dữ liệu.** Đưa thời gian, cấu hình, giá từ database và dữ liệu ngẫu nhiên ra ranh giới; truyền giá trị bất biến vào lõi tính toán.
3. **Cho phép tối ưu nội bộ nhưng không che hiệu ứng nghiệp vụ.** Mutation cục bộ và cache kín có thể phù hợp với ngữ nghĩa thuần theo quan sát; log, ghi DB, trạng thái chung và I/O cần được quản lý ở shell.

Khi phân biệt đúng những điều này, chúng ta có thể thiết kế phần lõi vừa **dễ suy luận**, vừa **dễ kiểm thử, hợp thành và chạy song song an toàn theo hợp đồng**. Đó mới là giá trị thực dụng của pure function — chứ không phải việc một method tình cờ trả cùng một con số trong nhiều lần chạy.
