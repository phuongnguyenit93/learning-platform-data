# Vì sao hàm thuần và dữ liệu bất biến giúp giảm chia sẻ trạng thái?

## Mục tiêu học tập

Khi ứng dụng xử lý nhiều yêu cầu, nhiều luồng hoặc nhiều tác vụ đồng thời, vấn đề khó nhất thường không phải là **tạo thêm thread**, mà là **kiểm soát dữ liệu có thể thay đổi và được nhiều tác vụ cùng nhìn thấy**. Nếu hai luồng cùng sửa một biến đếm, một danh sách đơn hàng hoặc một đối tượng cấu hình, kết quả có thể phụ thuộc vào thứ tự xen kẽ các thao tác. Việc đọc–ghi thiếu đồng bộ có thể gây *data race*, mất cập nhật, nhìn thấy dữ liệu cũ hoặc phá vỡ invariant nghiệp vụ.

Hai tư tưởng trung tâm của **Functional Programming** giúp thu hẹp vấn đề ấy:

- **Hàm thuần** (*pure function*) tính đầu ra chỉ từ các đầu vào đã xác định, không sửa trạng thái chia sẻ hoặc thực hiện I/O trong thân phép tính.
- **Dữ liệu bất biến** (*immutable data*) không thay đổi trạng thái quan sát được sau khi được tạo hợp lệ, nên nhiều tác vụ có thể **đọc cùng một giá trị** mà không tranh chấp để sửa nó.

Kết hợp hai yếu tố, ta thường chuyển từ mô hình **nhiều thread cùng đọc–ghi một object** sang mô hình **mỗi tác vụ nhận dữ liệu đầu vào ổn định, tính một kết quả riêng, rồi có bước gộp kết quả được quy định rõ**. Đây là nền tảng để suy luận về đồng thời, song song, giảm khóa và viết bài kiểm thử tin cậy.

Sau bài này, người học có thể:

- Phân biệt **concurrency** (đồng thời), **parallelism** (song song) và **asynchrony** (bất đồng bộ).
- Giải thích shared mutable state, race condition, data race, lost update, visibility và atomicity.
- Chỉ ra tại sao một pure function có thể được gọi đồng thời trên dữ liệu bất biến mà không cần khóa để bảo vệ chính phép tính ấy.
- Thiết kế **snapshot bất biến**, kiểm soát aliasing và không nhầm `final`, `record` hoặc unmodifiable view với bất biến sâu.
- Hiểu giới hạn của **Java Memory Model**, safe publication, `volatile`, `AtomicInteger` và các ranh giới giao dịch.
- Viết Stream pipeline tuần tự và song song không sửa state bên ngoài, gộp kết quả bằng phép toán có tính kết hợp.
- Biết khi nào vẫn cần synchronization, transaction, idempotency hoặc giao thức sở hữu dữ liệu.
- Cân nhắc chi phí sao chép, bộ nhớ, độ trễ và giới hạn khi chuyển thiết kế OOP hiện có sang phong cách hàm.

> Các ví dụ chính viết bằng **Java 17 trở lên**. Bài tập trung vào mô hình ngôn ngữ và thiết kế phần mềm, không khẳng định rằng “bất biến = tự động an toàn cho mọi hệ thống” hay “parallel stream luôn nhanh hơn”. Tính thuần của **lõi tính toán** khác với tính đúng đắn của **toàn bộ hệ thống có I/O, trạng thái bên ngoài và giao dịch**.

## 1. Đồng thời, song song và bất đồng bộ: ba khái niệm liên quan nhưng khác nhau

Trong thực tế, các thuật ngữ này hay được dùng lẫn, dẫn đến hiểu sai về tác dụng của hàm thuần.

**Concurrency (đồng thời)** là khả năng xử lý nhiều công việc trong các khoảng thời gian chồng lấn, có thể bằng cách đan xen chúng trên một CPU. **Parallelism (song song)** là thực sự thực thi nhiều công việc tại cùng thời điểm trên nhiều lõi hoặc đơn vị xử lý. **Asynchrony (bất đồng bộ)** mô tả cách phát lệnh mà không cần chặn luồng gọi để đợi kết quả; nó không tự bảo đảm các công việc chạy song song.

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Đồng thời | Nhiều công việc cùng tiến triển ra sao? | Server phục vụ nhiều request |
| Song song | Các công việc có chạy đồng thời trên phần cứng? | Chia tập dữ liệu cho nhiều CPU core |
| Bất đồng bộ | Người gọi có cần đợi ở cùng vị trí thực thi không? | `CompletableFuture` biểu diễn kết quả về sau |
| Chia sẻ trạng thái | Những tác vụ có thể thấy và sửa cùng dữ liệu không? | Hai thread cùng cập nhật `Account.balance` |

Ba khái niệm đầu nói về **cách tổ chức thực thi**; dòng cuối nói về **cách tổ chức dữ liệu**. Hàm thuần và dữ liệu bất biến chủ yếu giúp giải quyết **vấn đề chia sẻ trạng thái**, nhờ đó nhiều hình thức thực thi trở nên dễ suy luận hơn.

### 1.1. Hai nhiệm vụ độc lập

```text
Tác vụ A: tính giá cho đơn hàng A
Tác vụ B: tính giá cho đơn hàng B
```

Nếu mỗi tác vụ chỉ đọc `Order` và `PricingPolicy` bất biến, sau đó tạo `Quote` riêng, chúng không cần cập nhật cùng một vùng nhớ để tính giá. Hệ thống có thể chạy tuần tự, đồng thời hoặc song song mà giữ được **hàm biến đổi nghiệp vụ** giống nhau.

### 1.2. Hai nhiệm vụ tranh chấp

```text
Tác vụ A: trừ 100 vào số dư X
Tác vụ B: trừ 200 vào số dư X
```

Nếu cả hai sửa cùng một số dư mutable, thứ tự thực thi và cơ chế đồng bộ **có ảnh hưởng trực tiếp đến kết quả**. Việc chuyển phép tính chiết khấu thành hàm thuần không làm thao tác trừ tiền trên database trở nên nguyên tử. Đây là ranh giới quan trọng giữa **tính toán** và **thực thi hiệu ứng**.

## 2. Shared mutable state gây khó khăn như thế nào?

*Shared mutable state* là trạng thái có thể thay đổi và được nhiều luồng/tác vụ truy cập thông qua cùng một tham chiếu, một biến toàn cục, một cache, một object hoặc một tài nguyên ngoài.

Một ví dụ tối giản:

```java
final class Counter {
    private int value;

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}
```

Nếu hai thread cùng gọi `increment()`, người mới học dễ nghĩ mỗi lời gọi chắc chắn tăng đúng một đơn vị. Nhưng biểu thức `value++` về mặt logic bao gồm nhiều bước:

```text
1. Đọc value hiện tại.
2. Cộng 1 với giá trị đọc được.
3. Ghi giá trị mới về value.
```

Đây **không phải một phép tăng nguyên tử**.

### 2.1. Lost update: hai lần tăng nhưng chỉ ghi nhận một lần

Giả sử ban đầu `value = 0`:

| Thời điểm | Thread A | Thread B | Giá trị lưu |
| --- | --- | --- | --- |
| 1 | Đọc 0 | | 0 |
| 2 | | Đọc 0 | 0 |
| 3 | Tính 0 + 1 | | 0 |
| 4 | | Tính 0 + 1 | 0 |
| 5 | Ghi 1 | | 1 |
| 6 | | Ghi 1 | 1 |

Hai lần gọi hoàn tất nhưng bộ đếm chỉ là **1**, không phải 2. Đây là một dạng **race condition** và **lost update**.

### 2.2. Race condition khác data race

Hai thuật ngữ liên quan nhưng không đồng nghĩa hoàn toàn:

- **Race condition:** tính đúng đắn phụ thuộc vào thứ tự/thời điểm xảy ra các thao tác; có thể xảy ra ngay cả khi từng thao tác đọc–ghi riêng lẻ là atomic.
- **Data race:** các truy cập xung đột đến cùng vùng nhớ xảy ra thiếu quan hệ đồng bộ cần thiết; ví dụ một thread ghi `int value`, thread khác đọc/ghi nó mà không có quan hệ *happens-before* thích hợp.

`value++` không đồng bộ là một ví dụ dễ thấy của cả hai vấn đề. Nhưng một hệ thống có thể không có data race mà **vẫn có race condition logic**, chẳng hạn hai giao dịch đọc cùng số lượng tồn kho rồi cùng quyết định bán món hàng cuối.

### 2.3. Chỉ thêm nhiều thread không khắc phục được bài toán

```java
Counter counter = new Counter();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(ignored -> counter.increment());

// counter.value() không được bảo đảm là 100_000.
```

Đoạn trên cố ý minh họa một thiết kế sai. Tùy lịch thực thi, máy và JVM, kết quả có thể khác nhau. Đừng coi việc vài lần chạy trả đúng 100.000 là bằng chứng thread-safety.

Bài toán nên được đặt lại: **có thật sự cần nhiều worker sửa cùng một counter không, hay chỉ cần tổng hợp số lượng đầu vào?**

## 3. Hàm thuần loại bỏ nhu cầu sửa state ngoài trong phép tính

Một pure function được mô hình hóa:

```text
f : Input → Output
```

Với cùng input hợp lệ, nó tạo kết quả tương ứng và **không thay đổi trạng thái có thể quan sát bên ngoài**. Trong phương thức instance, trạng thái receiver bất biến cũng là một phần của input:

```text
method : (ImmutableReceiver, Arguments) → Result
```

Ví dụ tính tổng giá một dòng hàng:

```java
record LineItem(long unitPriceCents, int quantity) {
    long totalCents() {
        return Math.multiplyExact(unitPriceCents, quantity);
    }
}
```

Nếu dữ liệu được tạo hợp lệ, `totalCents()` không đọc biến toàn cục, không gọi I/O và không sửa receiver. Hai thread cùng gọi:

```java
LineItem item = new LineItem(15_000L, 3);

long a = item.totalCents();
long b = item.totalCents();
```

không tranh chấp để thay đổi trạng thái của `item`. Để bảo đảm bài toán đúng hoàn toàn, ứng dụng vẫn cần xử lý giá âm, số lượng không hợp lệ và tràn số theo hợp đồng miền; **tính thuần không tự đảm bảo tính đúng đắn nghiệp vụ**.

### 3.1. Tại sao tính thuần giúp suy luận song song?

Giả sử:

```text
f(A) = resultA
f(B) = resultB
```

Nếu `f` thuần và `A`, `B` ổn định, tính `f(A)` trước `f(B)` hay đồng thời thường không thay đổi **giá trị hai kết quả**:

```text
Tuần tự:        f(A) → f(B)
Song song:      f(A) ─┐
                      ├→ hai kết quả độc lập
                f(B) ─┘
```

Không có “biến đếm bên ngoài” bị cả hai lời gọi cập nhật, nên loại bỏ được một nguồn tranh chấp. Điều đó không bảo đảm mọi loại song song hóa đều hiệu quả hoặc không có lỗi; nó chỉ giảm phần state cần điều phối.

### 3.2. Pure function không đồng nghĩa chỉ có biểu thức một dòng

```java
static long total(List<LineItem> items) {
    long sum = 0L;

    for (LineItem item : items) {
        sum = Math.addExact(sum, item.totalCents());
    }

    return sum;
}
```

Biến local `sum` thay đổi, nhưng nó **không được chia sẻ** ra ngoài lời gọi. Vòng lặp và phép gán cục bộ có thể là chi tiết triển khai của một phép tính thuần, miễn đầu vào ổn định và không có hiệu ứng bên ngoài.

Đừng đánh đồng “không có biến local mutable” với “không có shared mutable state”.

## 4. Dữ liệu bất biến giúp nhiều tác vụ cùng đọc mà không tranh chấp ghi

Một object bất biến được tạo và công bố đúng có thể được nhiều thread sử dụng **để đọc** mà không cần khóa nhằm ngăn các thread sửa chính object ấy, vì không có hành vi sửa trạng thái đã công bố.

Ví dụ:

```java
record PricingPolicy(int discountPercent) {
    PricingPolicy {
        if (discountPercent < 0 || discountPercent > 100) {
            throw new IllegalArgumentException("Chiết khấu ngoài miền");
        }
    }

    long discountCents(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Tổng tiền âm");
        }

        return Math.multiplyExact(
            subtotalCents, discountPercent
        ) / 100L;
    }
}
```

`PricingPolicy` chỉ chứa một `int` final và phương thức tính toán. Nhiều request có thể cùng đọc một policy đã được xây dựng hợp lệ, thay vì mỗi request khóa policy để lấy cấu hình.

### 4.1. Thay đổi chính sách bằng giá trị mới

Thay vì:

```java
// Biểu diễn mutable:
// policy.setDiscountPercent(20);
```

ta có thể tạo giá trị:

```java
PricingPolicy oldPolicy = new PricingPolicy(10);
PricingPolicy nextPolicy = new PricingPolicy(20);

oldPolicy.discountPercent();  // 10
nextPolicy.discountPercent(); // 20
```

Một phép tính đang dùng `oldPolicy` tiếp tục dùng một chính sách ổn định. Một phép tính mới có thể nhận `nextPolicy` một cách tường minh. Việc **chọn phiên bản policy nào** cho request thuộc trách nhiệm lớp điều phối.

### 4.2. Không phải bất biến sâu chỉ vì class có trường final

```java
record Order(String id, List<LineItem> items) {}
```

Trường `items` của record là final, nhưng bản thân list được truyền vào có thể mutable:

```java
List<LineItem> source = new ArrayList<>();
source.add(new LineItem(10_000L, 1));

Order order = new Order("O-1", source);
source.add(new LineItem(20_000L, 1));

// order.items() bây giờ quan sát được thêm phần tử.
```

Hai thread cùng đọc `order.items()` trong lúc một thread khác sửa `source` có thể gặp vấn đề an toàn đồng thời. **Record không tự thực hiện defensive copy**.

## 5. Defensive copy, aliasing và giới hạn của bất biến sâu

Để biểu diễn snapshot ổn định, có thể dùng compact constructor:

```java
record Order(String id, List<LineItem> items) {
    Order {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id rỗng");
        }
        items = List.copyOf(items);
    }
}
```

`List.copyOf` tạo hoặc tái sử dụng một list không thể chỉnh sửa qua API list và **không cho phép phần tử null**. Khi các `LineItem` cũng bất biến, một `Order` như trên có cấu trúc ổn định để chia sẻ trong tính toán.

### 5.1. Phân biệt shallow copy với deep immutability

```java
record Entry(StringBuilder text) {}

List<Entry> entries = new ArrayList<>();
entries.add(new Entry(new StringBuilder("A")));

List<Entry> snapshot = List.copyOf(entries);

entries.get(0).text().append("B");

// snapshot vẫn trỏ tới Entry chứa StringBuilder đã bị sửa.
```

Copy list mới **không tự sao chép sâu** mọi object bên trong. Một snapshot đáng tin cậy cần:

- Các phần tử con thật sự bất biến, hoặc
- Quy tắc sao chép sâu/đóng gói được định nghĩa, hoặc
- Cơ chế sở hữu ngăn đối tượng được sửa từ bên ngoài.

### 5.2. Unmodifiable view không phải snapshot

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> view = Collections.unmodifiableList(source);

source.add("B");

System.out.println(view); // [A, B]
```

`view` chặn thao tác `add` qua chính tham chiếu view, nhưng phản ánh thay đổi của `source`. Với concurrency, đây không phải bằng chứng list ổn định theo thời gian.

### 5.3. Tránh rò rỉ tham chiếu mutable

Một cách thiết kế không tốt:

```java
final class Report {
    private final List<String> rows;

    Report(List<String> rows) {
        this.rows = rows;  // Giữ alias của caller.
    }

    List<String> rows() {
        return rows;       // Lộ alias.
    }
}
```

Nếu cần mô hình bất biến, sao chép trong constructor và trả một API chỉ đọc đúng hợp đồng. Với cấu trúc sâu phức tạp, chỉ sao chép collection không đủ; phải kiểm soát cả các object mà phần tử trỏ tới.

## 6. Java Memory Model: bất biến và safe publication là hai vấn đề khác nhau

Không nên rút gọn thành mệnh đề “object không bị sửa, vậy có thể chuyển sang mọi thread tùy ý”. Trong Java, **Java Memory Model (JMM)** quy định khi nào một thread được bảo đảm nhìn thấy các thay đổi từ thread khác.

Một số khái niệm:

- **Visibility:** thread đọc có thấy giá trị thread khác đã ghi hay không?
- **Ordering:** các thao tác được phép tái sắp xếp ở mức compiler/CPU ra sao?
- **Happens-before:** quan hệ đồng bộ mà JMM dùng để bảo đảm quan sát cần thiết.
- **Safe publication:** làm cho một object đã khởi tạo được các thread khác nhìn thấy theo một cơ chế hợp lệ.

### 6.1. Trường final giúp gì?

`record` và class có trường `final` hỗ trợ việc xây dựng object bất biến. JMM có những bảo đảm đặc biệt cho **final fields** sau khi constructor hoàn tất đúng, với điều kiện không để `this` thoát ra khỏi constructor.

Tuy nhiên, điều đó **không** đồng nghĩa mọi object reachable từ một final field đều tự bất biến hoặc mọi cách chia sẻ tham chiếu đều lý tưởng. Cần kiểm tra trạng thái lồng nhau và cách công bố đối tượng.

### 6.2. Một cách công bố snapshot qua volatile reference

```java
final class PolicyStore {
    private volatile PricingPolicy current =
        new PricingPolicy(10);

    PricingPolicy snapshot() {
        return current;
    }

    void replace(PricingPolicy next) {
        current = Objects.requireNonNull(next);
    }
}
```

Ở đây:

1. Mỗi `PricingPolicy` là giá trị bất biến.
2. Trường `current` là **tham chiếu volatile**, giúp các thread thấy cập nhật tham chiếu theo các quy tắc bộ nhớ của Java.
3. Mỗi request lấy **một bản tham chiếu** rồi dùng nhất quán trong tính toán của nó.
4. Việc thay policy không sửa object cũ; chỉ đổi tham chiếu đang trỏ tới policy mới.

Ví dụ:

```java
PricingPolicy selected = policyStore.snapshot();
long fee = selected.discountCents(100_000L);
```

Nếu policy được thay đồng thời, `selected` vẫn trỏ tới một giá trị đã chọn. **Không có bảo đảm tất cả request chọn đúng cùng một phiên bản**, và nếu policy gồm nhiều cấu hình liên quan, nên gom chúng thành một snapshot nguyên vẹn.

### 6.3. volatile không biến thao tác phức hợp thành atomic

```java
volatile int count;

// count++ vẫn là đọc–tính–ghi, không atomic.
```

`volatile` cung cấp cơ chế visibility và ordering liên quan, nhưng **không biến `count++` thành phép tăng nguyên tử**. Với bộ đếm có chia sẻ thực sự, dùng `AtomicInteger.incrementAndGet()` hoặc khóa đúng hợp đồng. Xem mục 14 để biết khi nào vẫn cần mutation đồng bộ.

### 6.4. Không để `this` thoát khi constructor chưa hoàn tất

Đừng đăng ký callback, khởi chạy thread hoặc công bố object chứa `this` từ constructor trước khi các trường đã khởi tạo và invariant được thiết lập đầy đủ. Một instance thoát sớm có thể bị thread khác quan sát ở trạng thái chưa hoàn chỉnh. **Immutable design phải đi cùng construction và publication đúng cách**.

## 7. Giảm shared state bằng cách tách dữ liệu đầu vào và kết quả riêng

Giả sử một hệ thống cần tính báo giá cho 10.000 đơn hàng. Thiết kế dễ gặp:

```java
List<Quote> output = new ArrayList<>();

orders.parallelStream().forEach(order -> {
    Quote quote = pricing.quote(order);
    output.add(quote); // Sai: ArrayList dùng chung, không thread-safe.
});
```

Ở đây `output` là **mutable shared state**. Các lời gọi `add` đồng thời có thể làm mất phần tử, tạo kết quả không nhất quán hoặc phá cấu trúc nội bộ.

Thiết kế tốt hơn:

```java
List<Quote> output = orders.parallelStream()
    .map(order -> pricing.quote(order))
    .toList();
```

Nếu `orders` và `pricing` chứa dữ liệu bất biến, còn `quote` là hàm thuần:

- Mỗi worker chỉ **đọc** đầu vào.
- Mỗi worker tạo `Quote` của riêng mình.
- **Terminal operation** chịu trách nhiệm thu thập kết quả theo hợp đồng, thay vì callback tự ghi một `ArrayList` dùng chung.

`Stream.toList()` có từ Java 16 và trả danh sách không thể chỉnh sửa qua API chuẩn. Với ordered stream như `List.parallelStream()`, kết quả của `toList()` theo **encounter order**, dù các callback không nhất thiết chạy theo thứ tự đó.

### 7.1. Mô hình fan-out / fan-in

```mermaid
flowchart TD
    A["Danh sách Order bất biến"] --> B["Chia các phần dữ liệu"]
    B --> C["Worker 1: quote(order)"]
    B --> D["Worker 2: quote(order)"]
    B --> E["Worker 3: quote(order)"]
    C --> F["Quote riêng"]
    D --> G["Quote riêng"]
    E --> H["Quote riêng"]
    F --> I["Gộp qua terminal operation"]
    G --> I
    H --> I
    I --> J["List<Quote> kết quả"]
```

Mô hình này không loại bỏ mọi cơ chế đồng bộ bên dưới JDK; nó **loại bỏ nhu cầu người viết callback tự quản lý một vùng nhớ output chia sẻ**.

### 7.2. Thuần trong worker khác với thuần trong scheduler

Bộ thực thi song song vẫn quản lý queue, thread, scheduling và memory. Những cơ chế đó có state nội bộ. Lợi ích của functional core là **logic nghiệp vụ từng worker không cần biết hoặc sửa state điều phối ấy**.

## 8. Kết hợp kết quả phải có quy luật phù hợp

Không chia sẻ trạng thái trong lúc tính từng phần là một nửa vấn đề. Nửa còn lại là **gộp kết quả** đúng, bất kể dữ liệu được phân chia thành nhóm nào.

Phép gộp lý tưởng cho parallel reduction có:

- **Identity:** một giá trị trung tính không làm đổi kết quả.
- **Associativity:** cách nhóm các phần không đổi kết quả theo ngữ nghĩa đã chọn.

### 8.1. Tổng số đơn vị bán

```java
long totalUnits = orders.parallelStream()
    .flatMap(order -> order.items().stream())
    .mapToLong(LineItem::quantity)
    .sum();
```

Ở đây, phép tổng hợp về mặt ý tưởng dùng:

```text
Identity: 0
Combine:  a + b

0 + a = a
(a + b) + c = a + (b + c)
```

Trong Java, kiểu `long` có miền hữu hạn; phép cộng có thể tràn và `LongStream.sum()` không tự báo tràn. Cần đảm bảo miền tổng hợp hợp lệ hoặc dùng kiểu và chính sách xử lý overflow phù hợp.

### 8.2. Phép trừ không thích hợp để chia–gộp tùy ý

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Một phép giảm dùng trừ theo cách chia nhóm tùy ý không có tính kết hợp. Kết quả có thể phụ thuộc cấu trúc cây thực thi, nên **không thể xem nó như phép gộp song song an toàn**.

### 8.3. Tính kết hợp không có nghĩa giao hoán

Nối danh sách:

```text
([A] ++ [B]) ++ [C] = [A, B, C]
[A] ++ ([B] ++ [C]) = [A, B, C]
```

là kết hợp, nhưng:

```text
[A] ++ [B] ≠ [B] ++ [A]
```

Nếu kết quả có yêu cầu encounter order, phải chọn phép gộp và terminal operation bảo đảm thứ tự đó. Không thể hoán đổi hai phần tùy ý chỉ vì phép nối là associative.

### 8.4. Dấu phẩy động làm câu chuyện phức tạp hơn

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c; // 1.0.
double right = a + (b + c); // Thường là 0.0.
```

Phép cộng `double` **không kết hợp chính xác theo biểu diễn hữu hạn**. Parallel reduction có thể thay cách nhóm, gây sai khác làm tròn. Với dữ liệu tiền tệ hoặc thống kê yêu cầu độ chính xác chặt chẽ, chọn kiểu số, thuật toán tổng và chính sách tolerance phù hợp. **Pure callback không tự làm số thực chính xác tuyệt đối**.

## 9. Vì sao Collectors hoạt động với parallel stream mà không cần list chung?

`collect` của Java dùng một **Collector** để quản lý việc tích lũy. Một Collector có bốn thành phần quan trọng:

```text
supplier    : ()       → Accumulator
accumulator : (Accumulator, Item) → void
combiner    : (Accumulator, Accumulator) → Accumulator
finisher    : Accumulator → Result
```

Một collector **không có đặc tính `CONCURRENT`** có thể được Stream dùng với parallel pipeline bằng cách tạo những vùng chứa trung gian **riêng biệt**, xử lý các phần dữ liệu rồi gộp thông qua `combiner`.

### 9.1. Collector tạo list

```java
List<String> names = people.parallelStream()
    .map(Person::name)
    .collect(Collectors.toList());
```

`Collectors.toList()` mô tả một chiến lược collect phù hợp, không đòi mỗi mapper ghi vào một list chia sẻ do người dùng tự tạo. Tuy nhiên, hợp đồng `Collectors.toList()` **không cam kết loại list cụ thể, khả năng sửa hay thread-safety** của list kết quả; nếu cần kết quả không thể chỉnh sửa, chọn giải pháp có hợp đồng đó.

### 9.2. Collector tùy biến phải gộp đúng các phần

```java
Collector<String, ArrayList<String>, ArrayList<String>> c =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

Mỗi container được supplier tạo riêng. Nếu combiner chỉ trả `left` mà bỏ `right`, parallel collect có thể mất dữ liệu, dù một phép collect tuần tự ngắn vẫn có vẻ đúng.

### 9.3. CONCURRENT không đồng nghĩa “dùng được với parallel”

`Collectors.groupingBy(...)` thường không phải concurrent collector, nhưng vẫn dùng được trong parallel pipeline theo cơ chế chia và gộp. `Collectors.groupingByConcurrent(...)` thiết kế cho cách thu thập concurrent, có những đặc tính và đánh đổi về thứ tự khác.

Không tự gắn `Collector.Characteristics.CONCURRENT` cho accumulator dùng `ArrayList.add` hoặc `count++` trên vùng chứa chung. Đặc tính này cho phép nhiều thread cùng tích lũy trên **một container**, nên phải có triển khai thật sự thread-safe.

## 10. Pure mapping và Stream: tránh side effect trong callback

Java Stream rất thuận tiện để mô tả phép tính:

```java
List<String> upperNames = names.stream()
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();
```

Nếu `names` ổn định, mapper trên `String` bất biến và không có I/O, kết quả có thể suy luận từ input.

Ngược lại:

```java
List<String> audit = new ArrayList<>();

List<String> result = names.parallelStream()
    .map(name -> {
        audit.add(name); // Không thread-safe.
        return name.toUpperCase(Locale.ROOT);
    })
    .toList();
```

`audit.add` tạo state chia sẻ và có thể gây race. Ngay cả khi đổi sang `Collections.synchronizedList(...)` để tránh hỏng list, **thứ tự side effect** không phải encounter order mà code kỳ vọng.

### 10.1. Lambda không tự động thuần

```java
Function<String, String> normalize =
    text -> text.trim().toLowerCase(Locale.ROOT);
```

Phần này thuần trên input `String` khác null theo tiêu chí giá trị.

```java
Function<String, String> addTimestamp =
    text -> text + ":" + System.currentTimeMillis();
```

Phần này phụ thuộc đồng hồ, dù cú pháp vẫn là lambda và cùng interface `Function<String,String>`.

**Tính thuần là tính chất của hành vi**, không phải từ khóa `map`, `flatMap`, `lambda` hoặc `::`.

### 10.2. peek và forEach không phải cơ chế bảo đảm audit

`peek` chủ yếu phục vụ quan sát/debug; các tối ưu và terminal operation có thể làm số lần đánh giá khác dự đoán. Với parallel stream, `forEach` không đảm bảo encounter order. `forEachOrdered` giữ thứ tự hành động theo encounter order khi nguồn có thứ tự, nhưng có thể hạn chế lợi ích song song và vẫn không biến I/O bên trong thành hàm thuần.

Nếu audit là một yêu cầu bắt buộc, cần thiết kế **một bước ghi nhận có hợp đồng riêng**, không dựa vào số lần callback trong một pipeline đang được tối ưu.

### 10.3. Stream source không được bị can thiệp

```java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

// Không được thiết kế kiểu này:
// values.parallelStream().map(v -> {
//     values.add(v * 2);
//     return v;
// }).toList();
```

Thay đổi nguồn đang được duyệt có thể gây `ConcurrentModificationException` hoặc vi phạm hợp đồng non-interference của Stream. Với dữ liệu nguồn bất biến, loại lỗi này được giảm đáng kể.

## 11. Bất biến giúp tính xác định, nhưng chưa bảo đảm thứ tự thực thi

Một phép `map` thuần tạo các kết quả riêng biệt, song:

- Các lời gọi mapper có thể chạy trên các thread khác nhau.
- Thứ tự **thực thi** callback không nhất thiết là thứ tự của nguồn.
- Một terminal operation có thể dừng sớm, ví dụ `findAny` hoặc `anyMatch`.
- Kết quả có thể có encounter order hoặc không, tùy nguồn và terminal operation.

### 11.1. Thứ tự của kết quả và thứ tự chạy callback

```java
List<Integer> values = List.of(1, 2, 3, 4);

List<Integer> squared = values.parallelStream()
    .map(n -> n * n)
    .toList();

// [1, 4, 9, 16] theo encounter order của List.
```

Đoạn trên **không** chứng minh callback `n -> n * n` được thực thi theo thứ tự 1, 2, 3, 4. Nó chỉ cho thấy API `toList` trên một ordered stream bảo toàn thứ tự kết quả.

### 11.2. findFirst và findAny

```java
Optional<Integer> first = values.parallelStream()
    .filter(n -> n > 1)
    .findFirst(); // 2 với nguồn List có thứ tự.

Optional<Integer> any = values.parallelStream()
    .filter(n -> n > 1)
    .findAny();   // Có thể là 2, 3 hoặc 4.
```

`findAny` cố ý cho phép chọn kết quả bất kỳ nhằm hỗ trợ thực thi hiệu quả hơn trong một số trường hợp. Dù predicate thuần, **lựa chọn kết quả của `findAny` không cần có tính xác định** như `findFirst`.

Đừng tuyên bố “mọi chương trình dùng pure function đều deterministic” nếu chương trình còn dùng các operation có hợp đồng không xác định thứ tự, nguồn không ổn định hoặc tác dụng ngoài.

### 11.3. Đúng về giá trị vẫn có thể khác về chi phí

`parallelStream` có chi phí chia công việc, scheduling, gộp kết quả và bộ nhớ. Với tập nhỏ hoặc callback rẻ, tuần tự thường đơn giản và có thể nhanh hơn. Cần benchmark trên workload và JDK thực tế trước khi lựa chọn.

## 12. Ownership và thread confinement: giảm chia sẻ thay vì đồng bộ mọi thứ

Một hướng khác để giảm cạnh tranh là **trao quyền sở hữu trạng thái mutable cho đúng một tác vụ**.

Ví dụ, mỗi worker có thể tạo một `ArrayList` cục bộ, xử lý phần dữ liệu của nó, rồi trả kết quả cho bước gộp. Trong lúc xử lý, list đó **không bị chia sẻ**:

```java
static List<Integer> transformed(List<Integer> source) {
    List<Integer> local = new ArrayList<>();

    for (int value : source) {
        local.add(value * 2);
    }

    return List.copyOf(local);
}
```

Trong phương thức này, `local` là container riêng cho một lời gọi. Kết quả được đóng gói thành một list không thể chỉnh sửa, còn `source` được giả định ổn định trong lúc đọc.

### 12.1. Local variable không tự bảo đảm object không bị chia sẻ

```java
static void change(List<String> input) {
    input.add("new"); // Sửa object của caller.
}
```

Tham số `input` là biến cục bộ nhưng trỏ tới object **có thể đang được chia sẻ**. Vì vậy, cần xem **ownership và aliasing**, không chỉ phạm vi khai báo biến.

### 12.2. ThreadLocal không đồng nghĩa pure function

`ThreadLocal<T>` cho mỗi thread một vùng dữ liệu riêng theo cơ chế Java, giúp giảm chia sẻ trực tiếp trong một số trường hợp. Nhưng nó vẫn là **trạng thái ẩn** và có các vấn đề vòng đời, khả năng tái sử dụng thread và truyền ngữ cảnh. Hàm đọc `ThreadLocal` không tự trở nên thuần chỉ vì dữ liệu không bị hai thread sửa đồng thời.

### 12.3. Truyền message hoặc snapshot thay vì chia sẻ object mutable

Có thể thiết kế các worker nhận **message bất biến** chứa dữ liệu cần tính, trả về một kết quả bất biến. Một thành phần điều phối nhận các kết quả và áp dụng thay đổi trạng thái tại một vị trí được kiểm soát.

Mô hình này gợi đến actor/message passing, nhưng **gửi message giữa thread** vẫn cần cơ chế queue và đồng bộ; bất biến giảm rủi ro ở payload, không thay thế mọi bảo đảm hạ tầng.

## 13. Những trường hợp vẫn cần shared mutable state

Không thể biến mọi hoạt động thực tế thành các hàm chỉ đọc snapshot. Ví dụ:

- Cập nhật số dư ví.
- Đặt ghế cuối cùng trong phòng.
- Ghi số lượng tồn kho sau khi có đơn mới.
- Chuyển trạng thái job từ `PENDING` sang `RUNNING`.
- Thay cấu hình đang được các request dùng.

Trong những trường hợp này, **nơi commit thay đổi** phải có cơ chế đồng bộ hoặc transaction thích hợp.

### 13.1. Phân biệt quyết định thuần và commit

Một lõi quyết định:

```java
record StockSnapshot(int available) {}

static boolean canReserve(
    StockSnapshot stock,
    int requested
) {
    return requested > 0 &&
           stock.available() >= requested;
}
```

Với cùng `StockSnapshot` và `requested`, kết quả xác định. Nhưng nếu hai request đều thấy `available = 1` rồi cùng gọi `canReserve(stock, 1)`, cả hai sẽ nhận `true`.

Nếu sau đó cả hai cùng trừ kho mà không đồng bộ, tồn kho có thể trở thành âm hoặc bán vượt số lượng.

### 13.2. TOCTOU: tính thuần không giải quyết khoảng trống kiểm tra–sử dụng

**Time-of-check to time-of-use (TOCTOU)** là tình huống trạng thái có thể đổi giữa lúc kiểm tra điều kiện và lúc thực hiện hành động.

```text
Request A đọc stock = 1
Request B đọc stock = 1

A tính pure canReserve(...) = true
B tính pure canReserve(...) = true

A commit giảm stock
B commit giảm stock
```

Tính thuần giúp xác minh **logic quyết định**, nhưng commit vẫn cần một bảo đảm như transaction có điều kiện, optimistic locking với version, constraint của database hoặc một cơ chế serialized command phù hợp.

### 13.3. Snapshot là một phiên bản của sự thật, không phải trạng thái mới nhất mãi mãi

Một snapshot bất biến cho phép tính nhất quán **trên dữ liệu đã chụp**, không biến dữ liệu ngoài trở thành bất biến. Chọn thời điểm chụp, độ mới của snapshot, tính nhất quán giữa các trường và điều kiện commit đều là trách nhiệm kiến trúc.

## 14. Atomic, volatile, synchronized: công cụ khi chia sẻ là bắt buộc

Nếu yêu cầu phải có một bộ đếm toàn cục, chỉ chuyển dữ liệu đầu vào sang record không giải quyết phép tăng bộ đếm. Java có các công cụ bảo đảm phù hợp từng loại tác vụ.

### 14.1. AtomicInteger cho một phép tăng nguyên tử

```java
AtomicInteger count = new AtomicInteger();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(ignored -> count.incrementAndGet());

System.out.println(count.get()); // 100000
```

`AtomicInteger.incrementAndGet` là phép cập nhật nguyên tử cho giá trị int của nó. Nhưng cách viết vẫn sửa **state chia sẻ**, và với bài toán chỉ cần đếm số phần tử, tốt hơn là:

```java
long total = IntStream.range(0, 100_000).count();

// 100000, không cần một atomic counter do callback cùng sửa.
```

Không nên chuyển mọi giảm/tổng hợp thành `AtomicInteger` chỉ vì nó thread-safe: cập nhật chung có thể gây **contention**, làm giảm lợi ích song song.

### 14.2. synchronized cho invariant có nhiều bước

```java
final class BankAccount {
    private long balance;

    BankAccount(long openingBalance) {
        if (openingBalance < 0) {
            throw new IllegalArgumentException("Số dư âm");
        }
        balance = openingBalance;
    }

    synchronized boolean withdraw(long amount) {
        if (amount <= 0 || balance < amount) {
            return false;
        }
        balance -= amount;
        return true;
    }

    synchronized long balance() {
        return balance;
    }
}
```

Hai lời gọi `withdraw` trên **cùng instance** được bảo vệ bởi monitor của object, nên kiểm tra `balance < amount` và cập nhật `balance` diễn ra trong một critical section đối với những truy cập tuân thủ cùng khóa.

Hạn chế quan trọng:

- Đây là bảo đảm **trong một JVM và trên một instance**, không tự là transaction giữa nhiều process hay database.
- Nếu có nhiều tài khoản/nguồn dữ liệu, invariant xuyên object cần cơ chế rộng hơn.
- Phải thiết kế trường hợp overflow, chính sách transfer và error tương ứng.

### 14.3. Atomic reference cho thay thế snapshot

```java
AtomicReference<PricingPolicy> current =
    new AtomicReference<>(new PricingPolicy(10));

PricingPolicy policy = current.get();
current.set(new PricingPolicy(20));
```

Việc thay thế **tham chiếu** là atomic. Nhưng nếu cần cập nhật dựa trên giá trị cũ theo quy tắc “nếu version vẫn đúng”, phải dùng `compareAndSet` hoặc phương pháp transaction tương ứng.

### 14.4. Các công cụ bổ sung

`ReentrantLock`, `ConcurrentHashMap`, `LongAdder`, immutable message queues và các thư viện điều phối đều có chỗ dùng. Chúng giải quyết những yêu cầu cụ thể về synchronization, contention hoặc throughput.

**Thiết kế tốt không phải là tránh mọi khóa**, mà là giảm **phạm vi bắt buộc phải chia sẻ và đồng bộ** để phép tính lõi đơn giản hơn.

## 15. Functional core – imperative shell cho xử lý nhiều request

Một kiến trúc kết hợp FP và OOP có thể phân chia:

- **Functional core:** nhận snapshot, command và policy; trả quyết định hoặc trạng thái tiếp theo có kiểu.
- **Imperative shell:** lấy dữ liệu từ repository, chụp snapshot, phân lịch, kiểm tra version, commit transaction, phát sự kiện và gửi response.

Sơ đồ:

```mermaid
flowchart TD
    A["N request đồng thời"] --> B["Application service"]
    B --> C["Đọc snapshot / policy"]
    C --> D["Pure domain function"]
    D --> E["Decision / Proposed state"]
    E --> F{"Commit hợp lệ?"}
    F -->|"Có"| G["Transaction / ghi trạng thái"]
    F -->|"Không"| H["Retry / Conflict / Error"]
    G --> I["Phát sự kiện / trả kết quả"]
```

### 15.1. Mô hình hóa quyết định dưới dạng dữ liệu

```java
sealed interface ReserveDecision
    permits Reserved, Rejected {}

record Reserved(int remaining) implements ReserveDecision {}

record Rejected(String reason) implements ReserveDecision {}

static ReserveDecision decide(
    StockSnapshot stock,
    int requested
) {
    if (requested <= 0) {
        return new Rejected("Số lượng không hợp lệ");
    }
    if (stock.available() < requested) {
        return new Rejected("Không đủ tồn kho");
    }

    return new Reserved(stock.available() - requested);
}
```

Phương thức `decide` không sửa repository; nó chỉ tạo **một đề xuất** dựa trên snapshot đã nhận. Nhánh `Reserved` không phải bằng chứng đã ghi thành công. Lớp ngoài còn phải kiểm tra version và commit đúng cơ chế.

### 15.2. Khi exception và I/O vẫn tồn tại

Lỗi mạng, timeout, DB conflict hoặc ngắt kết nối có thể xảy ra dù phần quyết định thuần. Không nên đổi mọi lỗi thành `Optional.empty()` hoặc `false` làm mất thông tin. Dùng exception hạ tầng hoặc kiểu `Result<T,E>`/sealed result có lý do rõ ràng theo hợp đồng.

### 15.3. Pure function giúp test, không thay thế integration test

Test của `decide` chỉ cần `StockSnapshot` và `requested`; không cần DB. Nhưng còn cần integration/concurrency test cho việc hai request cùng cố commit, transaction rollback và idempotency ở lớp ngoài.

## 16. Khi chạy nhiều tác vụ bất đồng bộ thì sao?

Sử dụng `CompletableFuture` để điều phối hai phép tính độc lập:

```java
CompletableFuture<Long> first =
    CompletableFuture.supplyAsync(() -> 10_000L * 2);

CompletableFuture<Long> second =
    CompletableFuture.supplyAsync(() -> 15_000L * 3);

CompletableFuture<Long> total =
    first.thenCombine(second, Math::addExact);

System.out.println(total.join()); // 65000
```

Hai supplier trong ví dụ chỉ trả các phép tính số; `thenCombine` hợp nhất hai kết quả. **Cách biểu diễn bằng CompletableFuture không tự làm callback thuần**: chúng vẫn có thể gọi mạng, ghi file hoặc sửa state ngoài nếu được lập trình như vậy.

### 16.1. Những điều cần tách bạch

- `supplyAsync` là một API điều phối tác vụ; mặc định thường dùng common pool nếu không cung cấp executor phù hợp.
- `join` đợi kết quả; nếu một stage thất bại, exception có thể được bọc trong `CompletionException`.
- Tính thuần giúp **logic callback dễ suy luận**; việc đặt executor, giới hạn tài nguyên, cancellation, timeout và quản lý vòng đời vẫn là trách nhiệm của lớp điều phối.
- Với tác vụ I/O, không mặc định `parallelStream` hoặc common pool là lựa chọn đúng; cần xem đặc điểm workload và cơ chế chặn.

### 16.2. Đừng dùng nhiều task để che shared state

```java
List<String> shared = new ArrayList<>();

CompletableFuture.runAsync(() -> shared.add("A"));
CompletableFuture.runAsync(() -> shared.add("B"));
```

Ví dụ trên có thể gây race do cả hai task sửa cùng `ArrayList`. Chỉ thay cú pháp Thread bằng CompletableFuture **không giải quyết bài toán chia sẻ mutable state**.

Thay vào đó, mỗi task có thể **trả giá trị riêng**, rồi một stage hợp nhất theo hợp đồng:

```java
CompletableFuture<String> a =
    CompletableFuture.supplyAsync(() -> "A");

CompletableFuture<String> b =
    CompletableFuture.supplyAsync(() -> "B");

CompletableFuture<List<String>> combined =
    a.thenCombine(b, (x, y) -> List.of(x, y));
```

Không có danh sách ngoài nào bị hai callback cùng cập nhật.

## 17. Hiệu năng: dữ liệu bất biến có chi phí và lợi ích gì?

Bất biến thường giảm số khóa cần viết ở tầng nghiệp vụ, nhưng có thể tăng **cấp phát object, bản sao dữ liệu và GC pressure** nếu áp dụng thiếu cân nhắc.

### 17.1. Copy toàn bộ List ở mỗi lần thêm

```java
record Basket(List<String> items) {
    Basket {
        items = List.copyOf(items);
    }

    Basket added(String item) {
        List<String> next = new ArrayList<>(items);
        next.add(item);
        return new Basket(next);
    }
}
```

Mỗi lần `added` tạo một list mới với nội dung cũ cộng thêm phần tử. Với một list dài và hàng nghìn lần thêm, cách này có thể đắt. Nó có lợi thế về ngữ nghĩa snapshot, nhưng **không phải tối ưu vạn năng**.

### 17.2. Những lựa chọn khác

- Tạo một **builder mutable cục bộ** trong giai đoạn dựng dữ liệu, sau đó chốt thành immutable snapshot.
- Dùng **persistent data structures** có *structural sharing* khi số phiên bản lớn và thao tác cập nhật nhiều.
- Thiết kế các phép biến đổi theo **lô** thay vì copy sau mỗi phần tử.
- Giữ mutable state **riêng cho một worker** nếu vòng đời và ownership rõ, rồi xuất kết quả bất biến.
- Tối ưu bằng benchmark thay vì giả định rằng immutability luôn nhanh hoặc luôn chậm.

Trong thư viện chuẩn Java, `List.copyOf` tạo interface list không thể chỉnh sửa, nhưng không tự cung cấp một cấu trúc persistent tree có khả năng chia sẻ cấu trúc cho mọi phép cập nhật.

### 17.3. Song song cũng có overhead

`parallelStream()` phù hợp nhất khi dữ liệu đủ lớn, phép tính trên mỗi phần tử đủ đáng kể, dễ phân chia và không bị nghẽn I/O. Với pipeline ngắn hoặc xử lý rất rẻ, overhead scheduling/gộp kết quả có thể khiến song song chậm hơn.

Lợi ích trước tiên của pure functions trong concurrency là **đúng đắn và dễ suy luận hơn**, sau đó mới là cơ hội tối ưu hóa.

## 18. Chương trình Java 17+ hoàn chỉnh: báo giá không dùng output mutable chung

Đặt mã sau trong tệp `ImmutableParallelDemo.java` và biên dịch/chạy bằng JDK 17+. Chương trình minh họa cách biến nhiều đơn hàng thành báo giá bằng phương thức thuần, kiểm tra không sửa input và so sánh kết quả tuần tự với song song.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ImmutableParallelDemo {

    record LineItem(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                unitPriceCents < 0 ||
                quantity <= 0) {
                throw new IllegalArgumentException(
                    "Dòng hàng không hợp lệ"
                );
            }
        }

        long totalCents() {
            return Math.multiplyExact(
                unitPriceCents, quantity
            );
        }
    }

    record Order(String id, List<LineItem> items) {
        Order {
            Objects.requireNonNull(id, "id");
            if (id.isBlank()) {
                throw new IllegalArgumentException("id rỗng");
            }
            items = List.copyOf(items);
        }

        long subtotalCents() {
            long sum = 0L;

            for (LineItem item : items) {
                sum = Math.addExact(
                    sum, item.totalCents()
                );
            }

            return sum;
        }
    }

    record PricingPolicy(int percent) {
        PricingPolicy {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException(
                    "Chiết khấu phải từ 0 đến 100"
                );
            }
        }
    }

    record Quote(
        String orderId,
        long subtotalCents,
        long discountCents,
        long payableCents
    ) {}

    static Quote quote(Order order, PricingPolicy policy) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(policy, "policy");

        long subtotal = order.subtotalCents();

        // Chính sách mẫu: làm tròn xuống theo phép chia nguyên.
        long discount = Math.multiplyExact(
            subtotal, policy.percent()
        ) / 100L;

        long payable = Math.subtractExact(
            subtotal, discount
        );

        return new Quote(
            order.id(), subtotal, discount, payable
        );
    }

    static List<Quote> sequential(
        List<Order> orders,
        PricingPolicy policy
    ) {
        return orders.stream()
            .map(order -> quote(order, policy))
            .toList();
    }

    static List<Quote> parallel(
        List<Order> orders,
        PricingPolicy policy
    ) {
        return orders.parallelStream()
            .map(order -> quote(order, policy))
            .toList();
    }

    static void check(boolean value, String message) {
        if (!value) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<LineItem> draft = new ArrayList<>();
        draft.add(new LineItem("BOOK", 20_000L, 2));

        Order first = new Order("A", draft);

        // Sửa list gốc không thay đổi snapshot trong Order.
        draft.add(new LineItem("PEN", 5_000L, 1));
        check(first.items().size() == 1,
            "Order phải giữ snapshot bất biến");

        List<Order> orders = List.of(
            first,
            new Order(
                "B",
                List.of(new LineItem("PEN", 10_000L, 3))
            ),
            new Order(
                "C",
                List.of(new LineItem("NOTE", 5_000L, 4))
            )
        );

        PricingPolicy policy = new PricingPolicy(10);

        List<Quote> oneThread =
            sequential(orders, policy);

        List<Quote> manyThreads =
            parallel(orders, policy);

        check(oneThread.equals(manyThreads),
            "Kết quả tuần tự/song song phải giống nhau");

        check(orders.get(0).subtotalCents() == 40_000L,
            "Đơn gốc không được bị sửa");

        check(oneThread.get(0).payableCents() == 36_000L,
            "Quote A sai");
        check(oneThread.get(1).payableCents() == 27_000L,
            "Quote B sai");
        check(oneThread.get(2).payableCents() == 18_000L,
            "Quote C sai");

        long totalPayable = oneThread.stream()
            .mapToLong(Quote::payableCents)
            .sum();

        check(totalPayable == 81_000L, "Tổng báo giá sai");

        System.out.println(oneThread);
        System.out.println(manyThreads);
        System.out.println("Total: " + totalPayable);
    }
}
```

Đầu ra mang ý nghĩa tương đương:

```text
[Quote[orderId=A, subtotalCents=40000, discountCents=4000, payableCents=36000],
 Quote[orderId=B, subtotalCents=30000, discountCents=3000, payableCents=27000],
 Quote[orderId=C, subtotalCents=20000, discountCents=2000, payableCents=18000]]
[Quote[orderId=A, subtotalCents=40000, discountCents=4000, payableCents=36000],
 Quote[orderId=B, subtotalCents=30000, discountCents=3000, payableCents=27000],
 Quote[orderId=C, subtotalCents=20000, discountCents=2000, payableCents=18000]]
Total: 81000
```

Phần in danh sách có thể xuất hiện trên một dòng mỗi list khi chạy `println`; ví dụ trên xuống dòng để dễ đọc.

### 18.1. Vì sao mô hình này giảm tranh chấp?

- `LineItem`, `PricingPolicy` và `Quote` chỉ chứa dữ liệu bất biến ở phạm vi ví dụ.
- `Order` thực hiện `List.copyOf` và các phần tử `LineItem` bất biến, nên không giữ alias mutable đến danh sách input.
- `quote(order, policy)` chỉ tính toán và tạo `Quote` mới; không sửa object của caller.
- `parallelStream().map(...)` không có callback ghi vào một `ArrayList` ngoài.
- `toList()` thu thập kết quả theo hợp đồng Stream; ứng dụng không phải tự khóa một vùng chứa kết quả.
- Với nguồn `List` có encounter order, cả hai kết quả có cùng thứ tự khi thu bằng `toList()`.

### 18.2. Vì sao chưa thể xem đây là hệ thống bán hàng hoàn chỉnh?

- Chính sách giảm giá mẫu dùng phép nhân `long` và chia nguyên; có giới hạn overflow và cần quy tắc làm tròn theo sản phẩm thực tế.
- Chưa có tiền tệ, thuế, quyền truy cập hoặc cập nhật tồn kho.
- Không dùng DB/HTTP, vì vậy không có commit, retry, lock hay transaction thực sự.
- `parallelStream` chưa chắc nhanh hơn vì số đơn nhỏ.
- Phép tổng bằng `sum()` có thể tràn khi tổng rất lớn.
- Việc đồng nhất kết quả ở ví dụ dựa trên hàm thuần, dữ liệu bất biến và hợp đồng ordered stream, **không phải bảo đảm mọi pipeline trong Java luôn có cùng kết quả khi chuyển sang parallel**.

## 19. Kiểm thử tính đúng đắn khi áp dụng concurrency

Một pure function dễ kiểm thử bằng **input → expected output**:

```java
LineItem item = new LineItem("A", 2_000L, 3);
check(item.totalCents() == 6_000L, "Sai phép tính");
```

Nhưng một hệ thống concurrent cần nhiều lớp kiểm thử:

### 19.1. Unit test cho lõi thuần

- Cùng đầu vào bất biến cho kết quả giá trị bằng nhau.
- Không làm đổi input sau lời gọi.
- Đúng ở giá trị biên, dữ liệu rỗng và trường hợp overflow.
- Luật kết hợp đúng trên miền dữ liệu cho phép, nếu có parallel reduce.
- Nếu có loại kết quả lỗi, từng lỗi được kiểm thử riêng.

### 19.2. Kiểm tra tương đương tuần tự và song song

```java
List<Quote> a = sequential(orders, policy);
List<Quote> b = parallel(orders, policy);

check(a.equals(b), "Kết quả phải tương đương");
```

Đây là một bài test quan trọng, nhưng **không chứng minh không có race trong mọi lịch chạy**. Race có thể chỉ xảy ra trên một kích thước input hoặc mức tải cụ thể; cần kết hợp lập luận ownership, hợp đồng API và kiểm thử concurrency phù hợp.

### 19.3. Kiểm tra hợp đồng của trạng thái bất biến

```java
List<LineItem> source = new ArrayList<>();
source.add(new LineItem("A", 1_000L, 1));

Order snapshot = new Order("O-1", source);
source.add(new LineItem("B", 2_000L, 1));

check(snapshot.items().size() == 1,
    "Snapshot bị thay đổi ngoài ý muốn");
```

Bài test này giúp phát hiện thiếu defensive copy, nhưng nếu phần tử bên trong còn mutable, cũng phải kiểm tra các đường alias sâu.

### 19.4. Test giao dịch và xung đột

Với chức năng đặt chỗ hoặc trừ tiền, cần integration test chạy nhiều request cố cập nhật cùng tài nguyên, bao gồm:

- Hai request cùng đọc một snapshot.
- Một request commit trước, request khác bị version conflict hoặc được retry đúng quy tắc.
- Timeout/retry không làm tính phí hai lần.
- Không có lost update hoặc tồn kho âm.
- Sau khi process khởi động lại, trạng thái vẫn nhất quán.

Đây là phần **functional core không thể tự bảo đảm**.

### 19.5. Không dùng Thread.sleep làm bằng chứng duy nhất

Thử chèn `Thread.sleep` để “ép” thread tranh chấp có thể giúp quan sát trong một thí nghiệm, nhưng không phải bằng chứng tổng quát. Để kiểm chứng đồng thời tốt hơn cần thiết kế test với barrier/latch hoặc công cụ phù hợp, kiểm tra invariant và lặp trên các lịch chạy khác nhau — đồng thời giữ kiểm chứng bằng lý luận về happens-before/atomicity.

## 20. Những hiểu nhầm thường gặp

1. **“Concurrency và parallelism là một.”** Không: concurrency là tổ chức tiến triển nhiều công việc; parallelism là chạy thực sự cùng thời điểm.
2. **“Nhiều thread chắc chắn làm code nhanh hơn.”** Sai: overhead và contention có thể làm chậm.
3. **“Hàm thuần bắt buộc phải là `static`.”** Sai: instance method trên receiver bất biến có thể thuần.
4. **“Mọi biến local thay đổi đều là shared mutable state.”** Sai: biến chỉ thuộc một lời gọi không bị chia sẻ.
5. **“Record luôn bất biến sâu.”** Sai: thành phần có thể trỏ tới list hoặc object mutable.
6. **“Trường `final` làm list được trỏ tới không đổi.”** Sai: final chặn gán lại tham chiếu, không đóng băng nội dung.
7. **“Unmodifiable view là snapshot bất biến.”** Sai nếu nguồn bên dưới còn mutable.
8. **“Object bất biến có thể công bố tùy ý mà không xét JMM.”** Không: cần hiểu construction, final fields, visibility và cơ chế công bố phù hợp.
9. **“`volatile int count` làm `count++` atomic.”** Sai: ++ là read–modify–write.
10. **“`AtomicInteger` biến callback cập nhật state chung thành pure function.”** Sai: nó tạo thao tác atomic, nhưng vẫn có shared mutation.
11. **“Không có data race thì không có race condition.”** Sai: race logic có thể xảy ra giữa các bước kiểm tra–commit riêng biệt.
12. **“Bất biến làm transaction DB không cần thiết.”** Sai: commit trạng thái bên ngoài vẫn cần nhất quán.
13. **“Mọi phép giảm song song đều được vì callback thuần.”** Sai: combiner cần identity/associativity và hợp đồng thứ tự phù hợp.
14. **“Phép cộng `double` luôn associative như toán thực.”** Sai do làm tròn.
15. **“Kết quả của parallel stream được sắp theo thứ tự callback chạy.”** Sai: encounter order khác execution order.
16. **“`findAny` phải luôn trả phần tử đầu tiên nếu predicate thuần.”** Sai: API cho phép trả bất kỳ phần tử phù hợp.
17. **“Dùng `parallelStream().forEach(sharedList::add)` vẫn ổn nếu stream là ordered.”** Sai: order nguồn không làm `ArrayList` thread-safe.
18. **“`Collectors.toList` có nghĩa mọi thread cùng ghi một ArrayList.”** Không: Stream có thể dùng các container riêng và combiner theo hợp đồng Collector.
19. **“Gắn `CONCURRENT` cho collector luôn tăng tốc.”** Sai và có thể làm sai nếu accumulator không thread-safe.
20. **“`CompletableFuture` tự biến mọi lambda thành không có side effect.”** Sai: lambda vẫn có thể sửa dữ liệu ngoài.
21. **“Copy mỗi lần cập nhật không tốn chi phí.”** Sai: cần xét cấp phát, băng thông bộ nhớ và cấu trúc dữ liệu.
22. **“Pure function bảo đảm kết quả chương trình luôn deterministic.”** Chỉ trong phạm vi phép tính với đầu vào xác định và quan sát đã chọn; scheduling, `findAny`, I/O và nguồn dữ liệu ngoài còn có ngữ nghĩa riêng.
23. **“Hệ thống chỉ cần unit test pure functions, bỏ integration test.”** Sai: transaction, idempotency và concurrency ở lớp ngoài vẫn cần test.
24. **“Mục tiêu FP là cấm mọi shared mutable state ở mọi tầng.”** Không: mục tiêu thực dụng là **giới hạn và kiểm soát vùng cần chia sẻ**, giúp phần lớn logic độc lập và dễ suy luận.

## 21. Bài tập thực hành

**Bài 1 — Thuật ngữ.** Giải thích bằng một ví dụ cho từng khái niệm concurrency, parallelism và asynchrony. Vì sao một lời gọi API bất đồng bộ không bảo đảm công việc đang chạy song song trên nhiều CPU core?

**Bài 2 — Lost update.** Với `value++` trên một `Counter` dùng chung, hãy mô tả lịch chạy khiến hai thread tăng nhưng chỉ lưu một lần. Nêu ít nhất hai phương án sửa tùy yêu cầu.

**Bài 3 — Hàm thuần.** Phân loại `LineItem.totalCents()` trên record bất biến, `Account.balance()` trên object mutable, `System.currentTimeMillis()` và một hàm `calculateDiscount(price, fixedRate)` chỉ dùng input.

**Bài 4 — Shallow immutability.** Một `record Order(List<LineItem> items)` giữ list từ caller. Nêu cách dữ liệu bị thay đổi và cách viết compact constructor để giảm aliasing. Điều gì còn sai nếu `LineItem` mutable?

**Bài 5 — Safe publication.** Giải thích vai trò của trường `final`, việc không để `this` thoát sớm và một tham chiếu `volatile` khi công bố policy snapshot giữa các thread.

**Bài 6 — volatile và atomic.** Vì sao `volatile int count; count++;` không atomic? Viết cách dùng `AtomicInteger.incrementAndGet()`. Trong bài toán chỉ cần đếm phần tử một Stream, vì sao `count()` hợp hơn?

**Bài 7 — Stream.** Sửa đoạn `orders.parallelStream().forEach(o -> shared.add(quote(o)))` để không có list mutable được nhiều mapper cùng ghi. Nêu điều kiện để kết quả tuần tự và song song tương đương.

**Bài 8 — Thứ tự.** Với `List.of(1,2,3).parallelStream().map(n -> n*n).toList()`, kết quả có thứ tự nào? Có thể kết luận thứ tự chạy của callback không?

**Bài 9 — findFirst/findAny.** Với Stream có encounter order, phân biệt `findFirst` và `findAny` trong parallel pipeline. Khi nào tính thuần của predicate không đủ để bảo đảm kết quả bằng nhau?

**Bài 10 — Reduction.** Cho phép gộp `(a,b) -> a-b` và ba số 10,3,2. Chứng minh nó không associative. Nêu phần tử đơn vị và phép gộp phù hợp nếu chỉ cần tổng.

**Bài 11 — Collector.** Một collector tạo `ArrayList` mới cho mỗi phần nhưng combiner chỉ trả list bên trái. Vì sao chạy tuần tự có thể có vẻ đúng và song song sai?

**Bài 12 — Đồng thời trong DB.** Hai request cùng thấy tồn kho 1, đều được pure function chấp nhận đặt 1. Vì sao vẫn có nguy cơ bán quá số lượng? Đề xuất một cách commit có điều kiện.

**Bài 13 — Ownership.** So sánh mutable builder local trong mỗi task với một `ArrayList` global được nhiều task cùng thêm phần tử. Khi nào một bản snapshot bất biến nên được tạo?

**Bài 14 — Async.** Dùng `CompletableFuture.supplyAsync` tạo hai `Long` và `thenCombine` cộng kết quả. Vì sao biểu thức này không tự bảo đảm toàn bộ ứng dụng thuần?

**Bài 15 — Hiệu năng.** Khi một giỏ hàng chứa 100.000 phần tử, việc copy toàn bộ list sau mỗi lần thêm có nhược điểm gì? Nêu một phương án thay thế và đánh đổi.

**Bài 16 — Thiết kế tổng hợp.** Thiết kế pipeline tính báo giá cho nhiều đơn bằng `parallelStream`: đầu vào bất biến, mapping thuần, thu thập kết quả có thứ tự và một bước commit nằm bên ngoài. Liệt kê các test cần có cho lõi và cho commit.

### Gợi ý đáp án

- **Bài 1:** Concurrent request có thể đan xen trên một core; parallel computation chạy trên nhiều core; async callback cho phép caller không chặn. Các khái niệm không tương đương.
- **Bài 2:** Cả A và B cùng đọc 0 rồi cùng ghi 1. Có thể dùng `AtomicInteger.incrementAndGet` hoặc `synchronized`; nếu chỉ cần tổng dữ liệu, dùng reduction không phải counter chia sẻ.
- **Bài 3:** `totalCents` và `calculateDiscount` có thể thuần nếu input ổn định; getter đọc object mutable phụ thuộc lịch mutation; `currentTimeMillis` phụ thuộc đồng hồ.
- **Bài 4:** Dùng `items = List.copyOf(items)`; các phần tử phải bất biến hoặc sao chép sâu nếu chứa state mutable.
- **Bài 5:** Final fields hỗ trợ bảo đảm sau construction đúng; không publish `this` trước khi hoàn tất; volatile reference giúp công bố phiên bản policy mới theo quy tắc visibility của JMM.
- **Bài 6:** ++ gồm đọc–tính–ghi; `AtomicInteger` cung cấp cập nhật atomic. `IntStream.count()` tổng hợp số phần tử mà không cần callback ghi chung.
- **Bài 7:** `orders.parallelStream().map(order -> quote(order, policy)).toList()` nếu `quote` thuần, `policy` bất biến và đầu vào ổn định. Ở đây `quote` cần cả `order` và `policy` nên không thể dùng `this::quote` như một mapper một tham số khi chưa cố định chính sách. Cần để ý encounter order và exceptions.
- **Bài 8:** `[1,4,9]` theo encounter order của List và `toList`; không thể suy ra callback chạy 1,2,3.
- **Bài 9:** `findFirst` bảo toàn phần tử đầu phù hợp theo encounter order; `findAny` có thể chọn phần tử khác.
- **Bài 10:** `(10-3)-2=5` khác `10-(3-2)=9`. Với tổng, identity 0 và phép cộng phù hợp khi xử lý overflow đúng chính sách.
- **Bài 11:** Khi không gọi combiner ở luồng tuần tự, lỗi bị che; lúc chia phần, bỏ right làm mất dữ liệu.
- **Bài 12:** Snapshot bị stale giữa kiểm tra và commit. Dùng transaction với điều kiện tồn kho đủ/khớp version, optimistic locking hoặc một cơ chế cập nhật nguyên tử phù hợp.
- **Bài 13:** Builder local có ownership rõ và không bị nhiều worker cập nhật; danh sách global tạo contention/race. Chốt thành immutable result trước khi chia sẻ cho bên khác khi cần.
- **Bài 14:** `thenCombine(second, Long::sum)` hoặc `Math::addExact` có thể tính thuần, nhưng việc tạo/scheduling future, I/O trong supplier, exception và cancellation vẫn có ngữ nghĩa riêng.
- **Bài 15:** Copy thường xuyên gây cấp phát và chi phí theo kích thước list. Có thể dùng builder theo lô rồi chốt snapshot, hoặc persistent structure nếu workload phù hợp.
- **Bài 16:** Core test: tính đúng giá, không sửa input, sequential=parallel trên dữ liệu hợp lệ, biên số; shell test: xung đột commit, retry/idempotency, transaction và lỗi hạ tầng.

## Kết luận

**Hàm thuần và dữ liệu bất biến giúp giảm chia sẻ trạng thái bằng cách làm cho phép tính chủ yếu đọc những đầu vào ổn định, tạo kết quả riêng và tránh việc nhiều tác vụ cùng ghi một object mutable.** Khi không còn các tác dụng phụ ẩn giữa những lời gọi, ta dễ phân chia dữ liệu để xử lý song song, suy luận về kết quả, kiểm tra quy luật của phép gộp và viết unit test độc lập với lịch chạy.

Lợi ích này **không** có nghĩa mọi vấn đề concurrency tự biến mất. Chương trình Java vẫn cần safe publication, hợp đồng bộ nhớ, xử lý atomicity khi có state phải cập nhật, bảo toàn tính kết hợp và thứ tự ở phép giảm, cùng transaction/idempotency ở biên hệ thống. Bất biến cũng có chi phí sao chép và cấp phát cần đánh giá theo workload thực.

Một thiết kế Functional Programming thực dụng thường chọn **functional core – imperative shell**: dùng các phương thức thuần trên snapshot bất biến để **quyết định**, còn lớp điều phối có quyền sở hữu rõ ràng để **thực thi và commit** những thay đổi cần thiết. Nhờ vậy, phạm vi phải đồng bộ được thu nhỏ, còn phần lớn logic nghiệp vụ trở nên dễ hiểu, dễ kiểm thử và đáng tin cậy hơn khi ứng dụng phát triển theo hướng đồng thời và song song.
