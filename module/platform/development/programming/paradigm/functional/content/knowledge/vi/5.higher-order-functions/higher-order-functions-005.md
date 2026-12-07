# Closure: hàm cùng môi trường được nắm giữ

Một hàm bậc cao có thể nhận một hàm làm đối số hoặc trả về một hàm mới. Nhưng điều gì xảy ra khi hàm mới **sử dụng một biến được khai báo ở phạm vi bên ngoài**, ngay cả sau khi phạm vi tạo nó đã kết thúc? Câu trả lời là **closure**: một giá trị hàm đi cùng những liên kết từ môi trường từ vựng mà hàm cần để hoạt động.

Closure xuất hiện trong Java lambda, method reference, callback, bộ tạo bộ lọc, xử lý sự kiện và những API như `Stream.map`, `Predicate.and` hay `Function.compose`. Nó rất tiện để **đóng gói cấu hình vào một hàm**, xây dựng phép biến đổi chuyên biệt và hợp thành thuật toán. Tuy nhiên, môi trường được nắm giữ có thể chứa **tham chiếu mutable**, giữ object sống lâu hơn dự kiến hoặc gây tranh chấp trạng thái khi dùng chung giữa các luồng. Closure **không tự đồng nghĩa với hàm thuần**.

Bài nằm trong chương **Hàm bậc cao** của module **FUNCTIONAL_PROGRAMMING**. Nội dung giúp nắm tư duy lập trình hàm từ mô hình ngôn ngữ: hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, suy luận về tác dụng phụ cùng các đánh đổi khi triển khai bằng Java. Ví dụ chính dùng **Java 17**; một vài so sánh với JavaScript/TypeScript nhằm tách nguyên lý closure khỏi hạn chế cú pháp của Java.

**Mục tiêu học tập:** Phân biệt tham số, biến cục bộ, biến tự do và môi trường từ vựng; giải thích closure được hình thành ra sao; dùng lambda để tạo hàm cấu hình sẵn và partial application; hiểu quy tắc `final/effectively final` trong Java; nhận diện stateful closure và closure thuần; kiểm soát lifetime, memory retention và concurrency; viết kiểm thử theo cả giá trị trả về và tác dụng phụ.

> **Ý chính:** Closure có thể hiểu như **một hành vi + ngữ cảnh được nắm giữ**. Ngữ cảnh có thể gồm giá trị bất biến, tham chiếu object hoặc đường truy cập tới trạng thái. Nó tồn tại đủ lâu để hàm tiếp tục hoạt động. Muốn suy luận về tính thuần phải xem **những gì closure đọc/ghi**, không chỉ xem chữ ký của interface hàm.

## 1. Closure là gì?

Giả sử một hàm tạo ra một hàm mới:

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator addBy(int amount) {
    return x -> x + amount;
}
~~~

~~~java
IntUnaryOperator addTen = addBy(10);
IntUnaryOperator addFive = addBy(5);

System.out.println(addTen.applyAsInt(7));  // 17
System.out.println(addFive.applyAsInt(7)); // 12
~~~

Khi `addBy(10)` đã kết thúc, tham số `amount` của lần gọi đó không còn hiện diện như một tham số của lời gọi `applyAsInt(7)`. Nhưng lambda trả về vẫn **sử dụng amount=10**. Đó là hành vi closure.

Có thể mô tả:

~~~text
addBy(10)
    |
    +--> mã hành vi: x -> x + amount
    |
    '--> môi trường được nắm giữ: amount = 10
                 |
                 v
           closure addTen
                 |
                 +-- applyAsInt(7) -> 17
                 '-- applyAsInt(2) -> 12
~~~

Hai closure cùng biểu thức lambda nhưng **ngữ cảnh khác** có thể cho kết quả khác nhau. Ta có thể coi mỗi closure như một hàm đã được cấu hình sẵn từ trước.

Ở mức mô hình toán học, giả sử biểu thức hàm có một đầu vào `x` và các liên kết môi trường `e`:

\[
\operatorname{closure}=(\operatorname{code},\operatorname{environment})
\]

và lời gọi hàm dùng môi trường được gắn với closure:

\[
\operatorname{apply}(\operatorname{closure},x)
=\operatorname{evaluate}(\operatorname{code},x,\operatorname{environment}).
\]

Đây là **mô hình ngữ nghĩa**, không phải cam kết JVM sẽ luôn biểu diễn lambda bằng một object vật lý chứa field tên `amount`. JVM/JIT có quyền tối ưu cách lưu hoặc khởi tạo miễn giữ hành vi được quy định.

## 2. Biến tự do và môi trường từ vựng

Trong biểu thức:

~~~java
x -> x * multiplier + offset
~~~

`x` được khai báo là tham số của lambda. Nếu `multiplier` và `offset` được khai báo ở phạm vi ngoài, chúng là các **biến tự do đối với biểu thức lambda** (*free variables*) cần được giải quyết từ môi trường nơi lambda được tạo.

Ví dụ:

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator transform(
        int multiplier,
        int offset
) {
    return x -> x * multiplier + offset;
}
~~~

Mỗi lần gọi `transform` tạo một môi trường hợp lệ cho hai tên tự do đó. Môi trường của `transform(2,3)` có `multiplier=2` và `offset=3`; môi trường của `transform(4,0)` khác.

Các tên có thể thuộc một số phạm vi:

| Tên được dùng trong lambda | Nguồn | Có phải phụ thuộc môi trường? |
| --- | --- | --- |
| `x` trong `x -> x + 1` | Tham số lambda | Không; được truyền lúc gọi |
| `amount` trong `x -> x + amount` | Local/parameter ở phạm vi ngoài | Có; được capture theo quy tắc Java |
| `this.base` | Field của receiver hiện hành | Có; lambda có thể giữ `this` |
| `SomeClass.CONSTANT` | Hằng lớp | Phụ thuộc định nghĩa lớp; không nhất thiết cần capture object |
| `sharedCounter.get()` | Tham chiếu tới state ngoài | Có thể thấy trạng thái thay đổi khi gọi |

**Closure không nhất thiết phải capture một biến nào** theo mô hình triển khai. Lambda `x -> x * 2` không sử dụng liên kết từ scope ngoài, nên thường gọi là *non-capturing lambda*. Nó vẫn là một giá trị hàm dùng được với các hàm bậc cao.

## 3. Lexical scope khác dynamic scope

Với **lexical scope** (phạm vi từ vựng), một biến bên ngoài của closure được xác định theo vị trí khai báo trong mã, **không theo hàm nào đang gọi closure**.

~~~java
import java.util.function.Supplier;

static Supplier<String> makeGreeting(String prefix) {
    return () -> prefix + " chào bạn";
}
~~~

~~~java
Supplier<String> greeting = makeGreeting("Xin");

static String invoke(Supplier<String> callback) {
    String prefix = "Tạm biệt";
    return callback.get();
}

System.out.println(invoke(greeting)); // Xin chào bạn
~~~

Biến local `prefix` trong `invoke` **không thay thế** `prefix` mà closure được tạo từ `makeGreeting` đã nắm giữ. Điều này vẫn đúng dù hai biến trùng tên. Lambda được giải quyết theo vị trí lexical nơi nó xuất hiện, không theo call stack runtime.

~~~text
makeGreeting("Xin")        invoke(greeting)
      |                         |
      v                         v
capture "Xin"         local prefix="Tạm biệt"
      |                         |
      +----------+--------------+
                 |
           greeting.get()
                 |
                 v
          "Xin chào bạn"
~~~

Đặc tính này làm mã dễ suy luận: muốn biết `prefix` trong lambda chỉ cần nhìn phạm vi mã nơi nó được định nghĩa, không cần lần ngược tất cả caller.

## 4. Vì sao closure tồn tại sau khi hàm tạo nó đã trả về?

Một lỗi hiểu thường gặp: “local variable đã hết scope thì closure sẽ mất dữ liệu”. Điều này **không đúng về mặt ngữ nghĩa**.

~~~java
import java.util.function.Function;

static Function<String, String> suffix(String tail) {
    return head -> head + tail;
}

Function<String, String> addDotCsv = suffix(".csv");

System.out.println(addDotCsv.apply("report"));
// report.csv
~~~

Lời gọi `suffix(".csv")` đã trả về, nhưng closure tiếp tục nắm giữ đủ ngữ cảnh để vận hành. Thời gian sống **của liên kết cần dùng bởi closure** có thể vượt thời gian tồn tại của stack frame ban đầu.

Đừng suy luận rằng JVM buộc phải giữ **toàn bộ stack frame** hoặc mọi local variable mãi mãi. Chỉ những gì cần cho hành vi nắm giữ mới có thể trở thành trạng thái sống cùng closure; cách lưu là chi tiết triển khai.

**Hệ quả:** Nếu closure capture một object lớn hoặc receiver có nhiều tài nguyên, việc giữ closure trong cache hoặc scheduler lâu dài có thể giữ object đó sống lâu hơn dự tính. Bài học về *lifetime* ở các mục sau vì vậy liên quan trực tiếp đến hiệu năng và tài nguyên.

## 5. Java lambda capture local: final hoặc effectively final

Java yêu cầu biến local được tham chiếu từ lambda phải là **final hoặc effectively final**. *Effectively final* nghĩa là biến không bị gán lại sau lần khởi tạo theo quy tắc phân tích của compiler, dù không viết từ khóa `final`.

Hợp lệ:

~~~java
import java.util.function.IntUnaryOperator;

int rate = 3; // Không gán lại sau đây.

IntUnaryOperator scale = x -> x * rate;

System.out.println(scale.applyAsInt(7)); // 21
~~~

Cũng hợp lệ khi viết tường minh:

~~~java
final int rate = 3;
IntUnaryOperator scale = x -> x * rate;
~~~

Không hợp lệ:

~~~java
// Không biên dịch:
//
// int rate = 3;
// IntUnaryOperator scale = x -> x * rate;
// rate = 4; // Biến rate không còn effectively final.
~~~

Quy tắc này tránh mô hình local biến đổi theo thời gian mà lambda phải truy cập qua ô nhớ của stack frame đã kết thúc. Nó cũng giúp ngữ nghĩa capture của local trong Java rõ hơn.

**Cần phân biệt:** Quy tắc *effectively final* chỉ ràng buộc **biến local được capture**; nó **không làm bất biến object mà biến ấy trỏ tới**.

## 6. Capture giá trị primitive và capture tham chiếu object

Ví dụ primitive:

~~~java
int threshold = 50;

java.util.function.IntPredicate qualifies =
        score -> score >= threshold;
~~~

Giá trị `threshold` được chụp theo quy tắc capture local. Không có thao tác nào trong lambda làm thay đổi biến local `threshold` của scope ngoài.

Nhưng với object:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> names =
        new ArrayList<>(List.of("Lan"));

Supplier<Integer> size = () -> names.size();

System.out.println(size.get()); // 1

names.add("Minh");

System.out.println(size.get()); // 2
~~~

Biến local `names` là effectively final **theo tham chiếu**, nhưng `ArrayList` vẫn mutable. Closure giữ **giá trị tham chiếu** tới cùng object, nên nhìn thấy số phần tử thay đổi qua alias.

~~~text
 local names --------------+
                           |
                           v
                       ArrayList mutable
                           ^
                           |
 closure size -------------+

Tham chiếu local không đổi, nội dung object có thể đổi.
~~~

**Không gọi việc này là “Java tự động deep-copy môi trường”.** Closure không sao chép cả object graph. Nếu cần giá trị ổn định, hãy chủ động snapshot nội dung theo miền.

## 7. Tạo snapshot bất biến trước khi capture

Nếu callback phải luôn xử lý **một danh sách đã chốt**, hãy copy trước khi tạo closure:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

static Supplier<String> fixedSummary(
        List<String> original
) {
    List<String> snapshot = List.copyOf(original);

    return () -> String.join(", ", snapshot);
}
~~~

~~~java
List<String> mutable =
        new ArrayList<>(List.of("A", "B"));

Supplier<String> summary = fixedSummary(mutable);

mutable.add("C");

System.out.println(summary.get()); // A, B
~~~

Điểm quan trọng:

1. `List.copyOf` cắt alias tới **cấu trúc List mutable**.
2. Các phần tử `String` bất biến nên không cần copy sâu thêm.
3. Closure nắm giữ `snapshot` chứ không giữ List nguồn.
4. Kết quả của callback không thay đổi khi caller sửa List gốc **sau khi snapshot đã được tạo thành công**.

Nhưng `List.copyOf` là **sao chép nông**. Nếu snapshot chứa `List<MutableItem>`, phần tử vẫn có thể thay đổi. Và nếu thread khác sửa List nguồn **đúng lúc copy**, thao tác này không tự bảo đảm snapshot nguyên tử; cần giao thức đồng bộ thích hợp.

## 8. Capture biến cục bộ khác capture field và this

Một lambda trong method instance có thể đọc `this.field`:

~~~java
import java.util.function.IntUnaryOperator;

final class PricingService {
    private int bonus;

    PricingService(int bonus) {
        this.bonus = bonus;
    }

    IntUnaryOperator makeCalculator() {
        return amount -> amount + this.bonus;
    }

    void updateBonus(int nextBonus) {
        this.bonus = nextBonus;
    }
}
~~~

~~~java
PricingService service = new PricingService(10);
IntUnaryOperator calculator = service.makeCalculator();

System.out.println(calculator.applyAsInt(100)); // 110

service.updateBonus(20);

System.out.println(calculator.applyAsInt(100)); // 120
~~~

Lambda có thể giữ tham chiếu tới receiver `this`; field được **đọc khi callback chạy**. Vì vậy hai lần gọi cùng `amount` có thể khác kết quả khi field thay đổi. Quy tắc effectively final cho local không cấm sự thay đổi của field.

Muốn snapshot field tại thời điểm tạo callback:

~~~java
IntUnaryOperator makeFixedCalculator() {
    int capturedBonus = this.bonus;
    return amount -> amount + capturedBonus;
}
~~~

Giờ mỗi closure dùng giá trị `capturedBonus` của thời điểm tạo. Nhưng nếu `this.bonus` được cập nhật đồng thời không có đồng bộ, việc **đọc giá trị để capture** vẫn cần tuân Java Memory Model và hợp đồng concurrency.

### Lambda và anonymous inner class có this khác nhau

Trong Java:

- `this` bên trong lambda **chỉ instance bao quanh** có lexical `this`.
- `this` trong anonymous class **chỉ instance anonymous class**.

Không nhầm hai mô hình khi chuyển một anonymous class sang lambda; khác biệt này quan trọng nếu callback truy cập receiver hoặc gọi method instance.

## 9. Closure không đồng nghĩa hàm thuần

Xét hai hàm tạo callback:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;
import java.util.function.IntSupplier;

// Closure thuần trên môi trường giá trị ổn định:
static IntUnaryOperator addFixed(int delta) {
    return x -> Math.addExact(x, delta);
}

// Closure stateful:
static IntSupplier makeCounter() {
    AtomicInteger state = new AtomicInteger();

    return state::incrementAndGet;
}
~~~

Với `addFixed(4)`, cùng `x` cho cùng output trong miền hợp lệ. Với `makeCounter()`, các lần gọi `getAsInt()` trả những giá trị tăng dần: closure đọc và thay đổi state được nắm giữ.

~~~java
IntSupplier counter = makeCounter();

System.out.println(counter.getAsInt()); // 1
System.out.println(counter.getAsInt()); // 2
System.out.println(counter.getAsInt()); // 3
~~~

`AtomicInteger` bảo đảm thao tác tăng có tính nguyên tử theo hợp đồng của nó, **không biến callback thành thuần**. Nếu callback được dùng đồng thời ở nhiều thread, giá trị gắn với từng request còn phụ thuộc lịch chạy.

Một closure có thể capture snapshot bất biến nhưng **vẫn không thuần** nếu trong thân lambda gọi đồng hồ, random, I/O, ghi log hoặc sửa trạng thái khác:

~~~java
// Không thuần: phụ thuộc đồng hồ tại thời điểm gọi.
java.util.function.Supplier<java.time.Instant> now =
        () -> java.time.Instant.now();
~~~

**Kiểm tra purity cần xét cả capture và hành vi của callback**, không chỉ kiểu `Supplier<T>` hay việc có từ khóa `final`.

## 10. Stateful closure: mô hình hóa state tường minh

Một counter callback có thể được viết thành một hàm chuyển trạng thái thuần:

~~~java
record CounterStep(int value, int nextState) {}

static CounterStep increment(int state) {
    int next = Math.addExact(state, 1);
    return new CounterStep(next, next);
}
~~~

~~~java
CounterStep one = increment(0);
CounterStep two = increment(one.nextState());

System.out.println(one.value()); // 1
System.out.println(two.value()); // 2
~~~

Đây là phép tính thuần: cùng state cũ trả cùng cặp (value, state mới), không có mutable cell bị nắm giữ. Một **lớp điều phối** có thể giữ state và gọi `increment`, rồi commit state mới bằng transaction/atomic update theo hợp đồng hệ thống.

Với các kiểu FP như `State<S,A>` hoặc monad trạng thái, ta có thể mô hình hóa sự truyền state như một giá trị hợp thành. Điều này không loại bỏ trạng thái thật của hệ thống, mà **tách quy tắc chuyển trạng thái ra khỏi hiệu ứng cập nhật**.

## 11. Closure như cấu hình của một hàm bậc cao

Một ứng dụng báo cáo cần tạo bộ lọc theo ngưỡng đã cấu hình:

~~~java
import java.util.function.Predicate;

record Invoice(String id, long totalCents) {}

static Predicate<Invoice> minimumTotal(long limitCents) {
    if (limitCents < 0) {
        throw new IllegalArgumentException("Ngưỡng âm");
    }

    return invoice -> invoice.totalCents() >= limitCents;
}
~~~

~~~java
import java.util.List;

List<Invoice> invoices = List.of(
        new Invoice("A", 5_000),
        new Invoice("B", 30_000),
        new Invoice("C", 60_000)
);

Predicate<Invoice> large = minimumTotal(25_000);

List<Invoice> selected = invoices.stream()
        .filter(large)
        .toList();

System.out.println(selected);
// [Invoice[id=B, totalCents=30000], Invoice[id=C, totalCents=60000]]
~~~

`minimumTotal` là **hàm bậc cao** vì trả về `Predicate<Invoice>`. `large` là closure vì nó giữ `limitCents=25000` từ môi trường tạo. Nó thể hiện một quy tắc nghiệp vụ chuyên biệt mà không cần tạo subclass cho từng giá trị ngưỡng.

**Lợi ích thiết kế:** bộ lọc được cấu hình sẵn có thể truyền vào `Stream.filter`, ghép qua `Predicate.and`/`or`, hoặc thay bằng bộ lọc khác trong test.

## 12. Partial application: cố định trước một phần đối số

*Partial application* biến một hàm nhiều đối số thành hàm có ít đối số hơn bằng cách **cố định một số đối số từ trước**.

Giả sử ta cần tính tổng tiền sau khi áp dụng một mức phí cố định:

~~~java
import java.util.function.LongUnaryOperator;

static long addFee(long amountCents, long feeCents) {
    return Math.addExact(amountCents, feeCents);
}

static LongUnaryOperator withFee(long feeCents) {
    return amountCents -> addFee(amountCents, feeCents);
}
~~~

~~~java
LongUnaryOperator domestic = withFee(2_000);
LongUnaryOperator international = withFee(15_000);

System.out.println(domestic.applyAsLong(50_000)); // 52000
System.out.println(international.applyAsLong(50_000)); // 65000
~~~

Hàm `addFee(amount,fee)` nhận hai giá trị. `withFee(2000)` nắm giữ `fee=2000` rồi trả về hàm chỉ cần `amount`. Đây là một cách **chế tạo hàm chuyên biệt bằng closure**, tránh lập lại cùng cấu hình trên từng lời gọi.

Toán học:

\[
f:(A,B)\rightarrow C,
\qquad
\operatorname{bindB}(b):A\rightarrow C,
\qquad
\operatorname{bindB}(b)(a)=f(a,b).
\]

**Đặc tính quan trọng:** Nếu tham số được bind là value bất biến và phép tính cơ sở thuần, closure được tạo có thể thuần. Nếu tham số là một reference tới config mutable hoặc một service có I/O, việc “bind trước” không làm biến sự phụ thuộc đó thành giá trị bất biến.

## 13. Currying và closure lồng nhau

*Currying* biểu diễn một hàm nhiều đối số thành chuỗi các hàm một đối số. Ở mỗi bước, một closure có thể nắm giữ các đối số trước đó.

~~~java
import java.util.function.Function;

static Function<Integer, Function<Integer, Integer>>
curriedAdd() {
    return a -> b -> Math.addExact(a, b);
}
~~~

~~~java
Function<Integer, Function<Integer, Integer>> add =
        curriedAdd();

Function<Integer, Integer> addFive = add.apply(5);

System.out.println(addFive.apply(7)); // 12
System.out.println(add.apply(10).apply(3)); // 13
~~~

~~~text
add
  |
  +-- apply(5) -> closure giữ a=5
                     |
                     '-- apply(7) -> 12
~~~

Trong Java, currying có thể làm kiểu `Function<A,Function<B,C>>` dài và khó đọc nếu lạm dụng. Khi số đối số tăng hoặc nghiệp vụ có tên rõ, một `record Config` hoặc class domain có thể dễ hiểu hơn.

Phân biệt:

| Khái niệm | Định nghĩa | Mối quan hệ với closure |
| --- | --- | --- |
| Closure | Hàm cùng môi trường được nắm giữ | Cơ chế/ngữ nghĩa của giá trị hàm |
| Partial application | Cố định trước một số đối số | Thường tạo closure để nhớ đối số |
| Currying | Chuyển hàm nhiều đối số thành chuỗi hàm một đối số | Mỗi tầng có thể tạo closure |
| Higher-order function | Nhận hoặc trả hàm | Có thể tạo/dùng closure nhưng không bắt buộc |
| Composition | Kết hợp hàm thành hàm mới | Implementation có thể giữ tham chiếu tới các hàm thành phần |

Closure là **cách hàm nhớ môi trường**, không phải một kỹ thuật duy nhất cho mọi hoạt động với hàm.

## 14. Hợp thành các closure có cấu hình

Một callback có thể là input của một hàm bậc cao khác:

~~~java
import java.util.function.Function;
import java.util.function.UnaryOperator;

static UnaryOperator<String> prefix(String value) {
    return text -> value + text;
}

static UnaryOperator<String> suffix(String value) {
    return text -> text + value;
}
~~~

~~~java
UnaryOperator<String> withPrefix = prefix("pre-");
UnaryOperator<String> withSuffix = suffix(".txt");

Function<String, String> filename =
        withPrefix.andThen(withSuffix);

System.out.println(filename.apply("report"));
// pre-report.txt
~~~

Trong trường hợp này:

- `withPrefix` giữ môi trường `value="pre-"`.
- `withSuffix` giữ môi trường `value=".txt"`.
- `filename` là một hàm hợp thành, về mặt hành vi sử dụng hai hàm đã cấu hình.

`andThen(g)` nghĩa là **áp dụng hàm hiện tại trước, rồi áp dụng g**. `compose(g)` của `Function` thực hiện g trước rồi mới hàm hiện tại.

\[
(f\operatorname{.andThen}(g))(x)=g(f(x)).
\]

Nếu cả hai closure thuần và tổng xác định trên miền tương ứng, hàm hợp thành cũng dễ suy luận thuần. Nếu một callback ghi log, gọi API hoặc sửa state, phép hợp thành **mang theo các hiệu ứng đó**; chỉ trông vào kiểu `Function<T,R>` không đủ để bảo đảm purity.

## 15. Closure được truyền đi như một callback

Không phải closure nào cũng được gọi ngay lúc tạo:

~~~java
import java.util.function.Predicate;

static Predicate<String> longerThan(int minimum) {
    return text -> text.length() > minimum;
}
~~~

~~~java
Predicate<String> rule = longerThan(3);

// rule có thể được lưu và gọi ở nơi khác:
boolean a = rule.test("AB");      // false
boolean b = rule.test("ABCDEF");  // true
~~~

Những API thường nhận callback có thể là:

- `Stream.map` / `filter` / `flatMap`.
- `Optional.map` / `orElseGet`.
- `CompletableFuture.thenApply` / `thenCompose`.
- `Comparator.comparing`.
- Listener và bộ đăng ký sự kiện.
- Một hàm bậc cao do ứng dụng tự xây: `withRetry`, `withTimeout`, `decorate`.

### Khi nào callback thực sự chạy?

Với Stream, việc tạo pipeline không nhất thiết gọi callback ngay:

~~~java
import java.util.List;
import java.util.stream.Stream;

int offset = 10;

Stream<Integer> pipeline = List.of(1, 2, 3)
        .stream()
        .map(n -> n + offset);

// Callback map được gọi khi terminal operation tiêu thụ pipeline:
List<Integer> result = pipeline.toList();

System.out.println(result); // [11, 12, 13]
~~~

Lambda đã được tạo và capture `offset` trước khi pipeline được duyệt. **Thời điểm tạo closure** và **thời điểm thực thi nó** là hai khái niệm khác nhau. Với nguồn/lệnh bất đồng bộ, sự chênh lệch ấy có thể kéo dài nhiều giây hoặc nhiều giờ.

Nếu callback giữ reference tới một collection mutable, trạng thái collection có thể đã thay đổi trước khi callback được gọi. Để yêu cầu kết quả nhất quán theo thời điểm cấu hình, hãy capture **snapshot dữ liệu** thay vì mutable reference.

## 16. Closure trong vòng lặp và chỉ số biến đổi

Trong Java, biến điều khiển vòng `for` thường bị gán lại nên **không được capture trực tiếp** trong lambda:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

List<IntSupplier> callbacks = new ArrayList<>();

// Không biên dịch vì i không effectively final:
//
// for (int i = 0; i < 3; i++) {
//     callbacks.add(() -> i);
// }
~~~

Cách hợp lệ là tạo một biến local mới **cho mỗi vòng**:

~~~java
for (int i = 0; i < 3; i++) {
    int capturedIndex = i;
    callbacks.add(() -> capturedIndex);
}

for (IntSupplier callback : callbacks) {
    System.out.println(callback.getAsInt());
}
// 0
// 1
// 2
~~~

Mỗi lần lặp tạo một liên kết `capturedIndex` riêng, và từng lambda giữ giá trị tương ứng.

**Không giải quyết bằng một mảng mutable duy nhất** để “lách” effectively final:

~~~java
int[] sharedIndex = {0};

for (int i = 0; i < 3; i++) {
    sharedIndex[0] = i;
    callbacks.add(() -> sharedIndex[0]);
}
~~~

Khi gọi sau vòng lặp, các callback mới thêm đều nhìn cùng `sharedIndex[0]` là 2; chúng **không giữ giá trị từng vòng**.

### So sánh nhanh JavaScript: var và let

Trong JavaScript, closure cũng tuân phạm vi lexical nhưng quy tắc tạo liên kết ở vòng lặp khác Java:

~~~javascript
const shared = [];

for (var i = 0; i < 3; i++) {
  shared.push(() => i);
}

console.log(shared.map(fn => fn()));
// [3, 3, 3]
~~~

`var` dùng một binding chung của vòng lặp; sau khi vòng lặp kết thúc, giá trị là 3.

~~~javascript
const separate = [];

for (let i = 0; i < 3; i++) {
  separate.push(() => i);
}

console.log(separate.map(fn => fn()));
// [0, 1, 2]
~~~

`let` trong vòng `for` tạo liên kết riêng theo iteration theo ngữ nghĩa JavaScript. Đây là **khác biệt quy tắc ngôn ngữ**, không phải bằng chứng Java closure và JavaScript closure hoàn toàn giống cách lưu biến.

## 17. Closure nắm giữ object lớn và kéo dài lifetime

Giả sử một phương thức tạo callback chỉ cần tên hiển thị, nhưng viết lambda tham chiếu tới `this` của một object rất lớn:

~~~java
import java.util.function.Supplier;

final class ReportContext {
    private final byte[] hugeBuffer;
    private final String reportName;

    ReportContext(int size, String reportName) {
        this.hugeBuffer = new byte[size];
        this.reportName = reportName;
    }

    Supplier<String> nameSupplierCapturingThis() {
        return () -> this.reportName;
    }

    Supplier<String> nameSupplierCapturingValue() {
        String name = this.reportName;
        return () -> name;
    }
}
~~~

Ở phiên bản đầu, closure **có thể giữ receiver** sống lâu qua reference tới `this`. Receiver giữ `hugeBuffer`, nên buffer cũng có thể bị giữ lại cho tới khi receiver không còn reachable. Phiên bản sau chỉ cần giữ `String name`, không cần giữ receiver theo ngữ nghĩa.

~~~text
Registry giữ callback lâu dài
          |
          v
 callback ---> ReportContext ---> hugeBuffer (có thể rất lớn)

Thay bằng:
 callback ---> String reportName
~~~

JVM có thể thực hiện các tối ưu nội bộ; điều quan trọng là **đường tham chiếu ngữ nghĩa có khả năng giữ object sống**, không phải đảm bảo số byte sẽ luôn được giữ hoặc JVM luôn cấp phát một closure object.

### Bộ nhớ bị giữ lại không nhất thiết là memory leak theo nghĩa tuyệt đối

Nếu một registry hoặc scheduler cố ý giữ closure để dùng lại, việc giữ dữ liệu là hệ quả của **lifetime hợp đồng**. Nó trở thành vấn đề khi dữ liệu lớn, không còn cần thiết nhưng callback vẫn được tham chiếu lâu hơn dự tính. Những nơi cần rà soát:

- Listener đăng ký mà không bao giờ hủy.
- Static collection chứa callback theo request.
- Cache không giới hạn entry.
- Scheduled tasks lưu closure dài hạn.
- `CompletableFuture` chưa hoàn tất giữ chuỗi callback.
- Lambda capture một service lớn khi chỉ cần một field nhỏ.

Giảm capture bằng snapshot nhỏ và quản lý lifetime của registration thường hiệu quả hơn tối ưu vài phép toán trong callback.

## 18. Capture tài nguyên cần đóng: closure không quản lý lifecycle hộ bạn

Một lambda có thể giữ tham chiếu tới `InputStream`, `Reader`, database connection hoặc một đối tượng `AutoCloseable`. Điều đó **không** kéo theo bảo đảm tài nguyên còn hợp lệ khi callback chạy:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

// Không nên tạo callback chạy muộn rồi đóng reader ngay:
//
// Supplier<String> lazyRead;
// try (BufferedReader reader = Files.newBufferedReader(path)) {
//     lazyRead = () -> reader.readLine(); // Checked IOException,
//                                       // Supplier không cho throw.
// }
// // reader đã đóng khi lazyRead có cơ hội chạy.
~~~

Đoạn trên là **phác họa lỗi thiết kế**, không được biên dịch như chương trình nguyên vẹn vì còn cần xử lý `IOException`. Lỗi trọng tâm là vòng đời reader không trùng vòng đời callback.

Hai cách thường đúng hơn:

1. **Đọc dữ liệu và đóng resource ở biên**, sau đó đưa snapshot bất biến cho closure.
2. **Truyền một hàm thực thi trong scope sở hữu resource** (ví dụ callback được gọi ngay trong `try-with-resources`), bảo đảm không giữ callback dùng resource ra ngoài.

Nếu cần một callback thực hiện I/O nhiều lần, phải xây API quản lý mở/đóng tài nguyên cho **mỗi lần gọi** hoặc dùng resource pool có hợp đồng, không coi nó là pure closure.

Closure giữ **reference**, không tự tạo transaction, không kéo dài hợp lệ của file descriptor và không bảo đảm `close()` được gọi khi callback bị GC.

## 19. Callback giữ state mutable và tính an toàn đồng thời

Xét một closure dùng `ArrayList` làm bộ tích lũy:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

static Consumer<String> makeCollector() {
    List<String> collected = new ArrayList<>();
    return collected::add;
}
~~~

Nó dùng được nếu caller hiểu đây là callback có side effect và kiểm soát được quyền sở hữu, nhưng:

- Không phải hàm thuần.
- Kết quả phụ thuộc thứ tự gọi.
- `ArrayList` không an toàn nếu nhiều thread cùng sửa.
- Callback chỉ cung cấp `accept`, không trả trực tiếp state để quan sát theo kiểu giá trị.
- Mỗi lần tạo callback tạo một danh sách riêng, nhưng **nếu một instance callback bị chia sẻ**, state sẽ bị chia sẻ theo.

Một trường hợp nguy hiểm:

~~~java
List<Integer> output = new ArrayList<>();

// Không dùng như một collector an toàn cho parallel stream:
// List.of(1, 2, 3, 4).parallelStream()
//       .forEach(output::add);
~~~

Việc nhiều thread cùng gọi `output.add` không được đồng bộ có thể gây race hoặc kết quả sai. `forEach` song song cũng không bảo đảm thứ tự quan sát của callback.

Cách dùng API thuần hơn:

~~~java
List<Integer> result = List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * 2)
        .toList();
~~~

`map` ở đây là một phép biến đổi không sửa state ngoài. `toList()` để Stream tự quản lý việc gom kết quả theo hợp đồng của nó. Đừng suy rằng một `AtomicInteger` hoặc `Collections.synchronizedList` tự động giải quyết mọi vấn đề thứ tự, deadlock hoặc semantic purity.

## 20. Atomicity không đồng nghĩa closure thuần

Nếu một closure nắm giữ `AtomicInteger`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

AtomicInteger count = new AtomicInteger();

IntSupplier nextId = count::incrementAndGet;
~~~

Thao tác tăng có tính nguyên tử, nhưng lần gọi đầu `1`, lần sau `2`. Closure có **trạng thái ẩn** và không thể thay `nextId.getAsInt()` bằng một hằng duy nhất.

Khi nhiều thread cùng gọi `nextId`, giá trị mỗi lời gọi nhận phụ thuộc lịch thực thi, dù các số nguyên được cấp theo tính nguyên tử.

Nếu yêu cầu một kết quả ổn định từ input giống nhau, hãy:

- Truyền `state` tường minh và trả `(result,nextState)`.
- Hoặc nhận một snapshot bất biến trước khi tạo closure.
- Nếu cần cấp ID thật, giao việc đó cho tầng điều phối/transaction; không gọi cấp ID là phép tính thuần.

**Nắm giữ một giá trị nguyên tử không biến một phép tính có tác dụng phụ thành hàm thuần.**

## 21. Safe publication của closure khi đi qua thread

Không được suy rằng “lambda capture biến effectively final” là bảo đảm đầy đủ cho **mọi state mà nó có thể đọc khi chạy ở thread khác**.

Ví dụ:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

final class SharedPolicy {
    int threshold = 10; // Mutable, không đồng bộ.
}

SharedPolicy policy = new SharedPolicy();
java.util.function.IntPredicate accepted =
        x -> x >= policy.threshold;
~~~

Nếu thread A cập nhật `policy.threshold` trong khi thread B gọi `accepted.test(...)` mà không có quan hệ *happens-before* đúng, chương trình có **data race**. Capture reference effectively final không tự đồng bộ việc đọc field mutable.

Các mô hình tốt hơn:

- **Snapshot bất biến:** `int threshold = policy.threshold` được đọc ở thời điểm có đồng bộ phù hợp, rồi capture giá trị đó.
- **State rõ ràng:** nếu quy tắc phải thay đổi trực tiếp, dùng `volatile`, atomic reference hoặc lock theo yêu cầu nhất quán.
- **Giới hạn lifetime:** mỗi request nhận một closure gắn với policy snapshot đã được publish an toàn.
- **Đường cập nhật có transaction:** thay snapshot có version, bảo đảm một quyết định dùng cùng một cấu hình.

Một lời gọi submit task qua `ExecutorService` có các quy tắc chuyển trạng thái/bộ nhớ riêng theo hợp đồng executor, nhưng **điều đó không khiến các cập nhật mutable về sau tự đồng bộ**. Ngữ nghĩa capture và Java Memory Model là hai vấn đề liên quan nhưng khác nhau.

## 22. Identity, equality và serialization của closure

Trong Java, một lambda là giá trị hàm dùng qua functional interface. Không nên coi các đối tượng lambda có `equals` theo **ý nghĩa toán học của hàm**.

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator one = x -> x + 1;
IntUnaryOperator two = x -> x + 1;

// Không nên xây logic nghiệp vụ dựa vào:
// one.equals(two) == true
~~~

Hai biểu thức lambda giống văn bản không đồng nghĩa hai object có value equality. JVM cũng có thể tối ưu identity/caching của non-capturing lambda; không nên giả định “mỗi lần evaluate lambda luôn tạo một object mới”.

Nếu cần so sánh cấu hình:

~~~java
record AddRule(int increment) {
    int apply(int x) {
        return Math.addExact(x, increment);
    }
}
~~~

Có thể so sánh hai `AddRule` bằng `equals` của record vì cả hai có dữ liệu cấu hình rõ. Hàm được tạo từ rule là công cụ thực thi, không phải định danh duy nhất của rule.

**Serialization:** không mặc định lambda có thể được serialize một cách an toàn hay bền vững qua phiên bản mã. Nếu cần lưu tác vụ hoặc truyền quy tắc qua mạng, hãy serialize **dữ liệu mô tả quy tắc có schema/version**, sau đó xây lại closure ở runtime. Việc serialize lambda hoặc anonymous class phụ thuộc interface, implementation và phiên bản mã; không nên dùng như hợp đồng lưu trữ lâu dài.

## 23. Ví dụ Java 17 hoàn chỉnh: bộ lọc và bộ tính giá có cấu hình

Bài toán: một hệ thống xử lý hóa đơn theo **policy snapshot**: ngưỡng tổng tiền, tập tiền tệ được chấp nhận và phí xử lý. Ta xây hai hàm bậc cao trả về closure:

- `eligible(policy) -> Predicate<Purchase>`: kiểm tra điều kiện.
- `priceWithFee(policy) -> Function<Purchase,Long>`: tính tổng sau phí.

Policy phải bất biến để callback không bị ảnh hưởng khi caller sửa nguồn hoặc một request khác dùng policy mới.

Đặt chương trình sau trong **`ClosureWorkshopDemo.java`**, chạy bằng JDK 17:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import java.util.function.IntSupplier;
import java.util.function.Predicate;

public final class ClosureWorkshopDemo {
    private ClosureWorkshopDemo() {}

    record Purchase(
            String id,
            String currency,
            long totalCents
    ) {
        Purchase {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(currency, "currency");
            if (id.isBlank() || currency.isBlank()
                    || totalCents < 0) {
                throw new IllegalArgumentException(
                        "Purchase sai miền");
            }
        }
    }

    record Policy(
            long minimumCents,
            Set<String> acceptedCurrencies,
            long serviceFeeCents
    ) {
        Policy {
            Objects.requireNonNull(
                    acceptedCurrencies, "acceptedCurrencies");
            if (minimumCents < 0 || serviceFeeCents < 0) {
                throw new IllegalArgumentException(
                        "Số tiền không được âm");
            }
            acceptedCurrencies =
                    Set.copyOf(acceptedCurrencies);
            if (acceptedCurrencies.isEmpty()) {
                throw new IllegalArgumentException(
                        "Không có tiền tệ được chấp nhận");
            }
        }
    }

    static Predicate<Purchase> eligible(Policy policy) {
        Objects.requireNonNull(policy);
        return purchase ->
                purchase.totalCents() >= policy.minimumCents()
                && policy.acceptedCurrencies()
                        .contains(purchase.currency());
    }

    static Function<Purchase, Long> priceWithFee(
            Policy policy
    ) {
        Objects.requireNonNull(policy);
        return purchase -> Math.addExact(
                purchase.totalCents(),
                policy.serviceFeeCents()
        );
    }

    static List<Long> approvedAmounts(
            List<Purchase> purchases,
            Policy policy
    ) {
        Predicate<Purchase> selected = eligible(policy);
        Function<Purchase, Long> pricing =
                priceWithFee(policy);

        return purchases.stream()
                .filter(selected)
                .map(pricing)
                .toList();
    }

    static IntSupplier counter() {
        AtomicInteger state = new AtomicInteger(0);
        return state::incrementAndGet;
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Set<String> mutableCurrencies =
                new HashSet<>(Set.of("VND"));

        Policy snapshot = new Policy(
                5_000L, mutableCurrencies, 1_000L
        );

        Predicate<Purchase> accepted =
                eligible(snapshot);
        Function<Purchase, Long> pricing =
                priceWithFee(snapshot);

        // Sửa nguồn sau khi tạo Policy.
        mutableCurrencies.add("USD");

        Purchase vnd = new Purchase(
                "P1", "VND", 8_000L);
        Purchase usd = new Purchase(
                "P2", "USD", 8_000L);

        check(accepted.test(vnd), "VND được chấp nhận");
        check(!accepted.test(usd), "USD không thuộc snapshot");
        check(pricing.apply(vnd) == 9_000L, "Tính phí");
        check(pricing.apply(vnd).equals(pricing.apply(vnd)),
                "Cùng input cho cùng output");

        List<Purchase> purchases = List.of(
                new Purchase("A", "VND", 2_000L),
                new Purchase("B", "VND", 5_000L),
                new Purchase("C", "USD", 7_000L),
                new Purchase("D", "VND", 9_000L)
        );

        List<Long> amounts =
                approvedAmounts(purchases, snapshot);

        check(amounts.equals(List.of(6_000L, 10_000L)),
                "Pipeline đúng giá trị và thứ tự");

        Policy nextPolicy = new Policy(
                5_000L,
                Set.of("VND", "USD"),
                2_000L
        );

        Predicate<Purchase> nextAccepted =
                eligible(nextPolicy);

        check(!accepted.test(usd),
                "Closure cũ dùng snapshot cũ");
        check(nextAccepted.test(usd),
                "Closure mới dùng snapshot mới");

        IntSupplier first = counter();
        IntSupplier second = counter();

        check(first.getAsInt() == 1, "first lần 1");
        check(first.getAsInt() == 2, "first lần 2");
        check(second.getAsInt() == 1,
                "Mỗi counter có state riêng");

        System.out.println(
                "PASS: pure closures and stateful closure"
        );
        System.out.println(amounts); // [6000, 10000]
    }
}
~~~

**Phân tích code:**

| Thành phần | Môi trường được nắm giữ | Bản chất |
| --- | --- | --- |
| `eligible(snapshot)` | `Policy` bất biến | Predicate thuần khi input hợp lệ |
| `priceWithFee(snapshot)` | `Policy` bất biến | Function thuần trong miền không tràn |
| `approvedAmounts` | Dùng hai callback có sẵn | Phép biến đổi xác định nếu danh sách ổn định |
| `counter()` | `AtomicInteger` mutable riêng từng lần tạo | Closure stateful, không thuần |
| `mutableCurrencies.add("USD")` | Sửa Set nguồn đã được copy | Không đổi môi trường Policy đã snapshot |

Constructor `Policy` dùng `Set.copyOf` để tách cấu trúc Set khỏi caller. Các phần tử String bất biến nên không còn đường sửa vào snapshot. Nếu policy chứa `List<MutableRule>`, cần copy sâu theo miền. `Math.addExact` ném exception nếu tràn `long`; phạm vi dữ liệu hoặc mô hình lỗi phải được quy định trong hệ thống thực.

Ví dụ không so sánh hai lambda bằng `equals` để phán xét chúng có cùng ý nghĩa. Nó so sánh **kết quả** dưới dữ liệu đầu vào và môi trường đã được xác định.

**Vì sao closure hữu ích ở đây?** `Stream.filter` nhận `Predicate<Purchase>`, không nhận trực tiếp hàm hai tham số `eligible(purchase,policy)`. Closure “đóng gói” policy để tạo một hàm một tham số có thể đưa thẳng vào API.

## 24. Kiểm thử captured value và captured mutable reference

### A. Hai closure khác môi trường

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator addThree = addBy(3);
IntUnaryOperator addFive = addBy(5);

if (addThree.applyAsInt(10) != 13
        || addFive.applyAsInt(10) != 15) {
    throw new AssertionError("Capture sai môi trường");
}
~~~

`addBy` được định nghĩa ở mục 1. Nếu code được tách thành lớp khác, gọi đúng class chứa helper. Test nên kiểm tra **hành vi**, không đòi identity của object lambda khác nhau.

### B. Closure giữ reference tới nguồn mutable

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

List<String> source = new ArrayList<>(List.of("A"));
IntSupplier liveSize = source::size;

source.add("B");

if (liveSize.getAsInt() != 2) {
    throw new AssertionError("Live closure đọc sai state");
}
~~~

Đây là hành vi có **đầu vào ẩn là state của List**, không phải một hàm thuần.

### C. Closure giữ snapshot

~~~java
List<String> source =
        new ArrayList<>(List.of("A"));

List<String> copied = List.copyOf(source);
IntSupplier fixedSize = copied::size;

source.add("B");

if (fixedSize.getAsInt() != 1) {
    throw new AssertionError(
            "Snapshot không độc lập nguồn");
}
~~~

Vì `String` bất biến và `List.copyOf` tách cấu trúc, giá trị vẫn ổn định.

### D. Stateful closure có state tách biệt

~~~java
IntSupplier left = ClosureWorkshopDemo.counter();
IntSupplier right = ClosureWorkshopDemo.counter();

if (left.getAsInt() != 1
        || left.getAsInt() != 2
        || right.getAsInt() != 1) {
    throw new AssertionError(
            "Hai closure không có state riêng");
}
~~~

Test này nói về **ownership của trạng thái**, không chứng minh callback thuần.

## 25. Closure tạo sớm nhưng chạy muộn: cần xác định phiên bản dữ liệu

Ví dụ scheduler:

~~~text
t=0: tạo callback khi Policy revision=7
t=1: repository cập nhật Policy revision=8
t=2: scheduler gọi callback
~~~

Có hai hợp đồng khác nhau:

| Yêu cầu nghiệp vụ | Thiết kế môi trường closure |
| --- | --- |
| “Dùng policy tại thời điểm tạo job” | Capture snapshot bất biến của revision 7 |
| “Dùng policy mới nhất khi job chạy” | Capture gateway, đọc current lúc thực thi |
| “Dùng ngày/giờ của thời điểm job chạy” | Clock ở shell, truyền `Instant` vào lõi |
| “Giữ quyền truy cập theo request” | Context nhỏ hợp lệ và kiểm tra lại quyền khi cần |
| “Đọc file/transaction tạm” | Callback được thực thi trong lifetime tài nguyên |

Cả snapshot lẫn live read đều có thể đúng tùy hợp đồng. **Không được thay đổi ngầm ý nghĩa của thời điểm lấy dữ liệu** chỉ vì callback chạy bất đồng bộ.

Nếu các field cùng thuộc một policy revision, hãy chụp **một object snapshot được lấy nhất quán**. Gọi `repository.getThreshold()` rồi sau đó `repository.getDiscount()` trong lúc dữ liệu có thể reload có nguy cơ ghép giá trị của hai revision khác nhau.

### Quy tắc về retry

Nếu một job được retry, closure capture snapshot và closure đọc “latest” có thể cho quyết định khác nhau sau retry. Với nghiệp vụ cần tính xác định/idempotency, cần quy định rõ input/version được giữ xuyên retry và những điều kiện phải kiểm tra lại khi commit.

## 26. Chọn closure hay một class tường minh?

Callback ngắn:

~~~java
static java.util.function.IntPredicate atLeast(int limit) {
    return score -> score >= limit;
}
~~~

Nhưng khi cần nhiều quy tắc, validation và value equality, một record domain có thể rõ hơn:

~~~java
import java.util.function.Predicate;

record ScorePolicy(int minimum, int maximum)
        implements Predicate<Integer> {

    ScorePolicy {
        if (minimum > maximum) {
            throw new IllegalArgumentException(
                    "minimum > maximum");
        }
    }

    @Override
    public boolean test(Integer score) {
        return score != null
                && score >= minimum
                && score <= maximum;
    }
}
~~~

| Tiêu chí | Closure nhỏ | Record/class domain |
| --- | --- | --- |
| Vài tham số cấu hình | Ngắn gọn | Có thêm khai báo |
| Nhiều quy tắc cần validation | Có thể khó thấy cấu hình | Tên trường và invariant rõ |
| Cần so equality của quy tắc | Lambda không có value equality tổng quát | Record hỗ trợ so theo value |
| Cần serialize cấu hình | Không nên serialize lambda | Có thể serialize dữ liệu có schema |
| Cần lifecycle/hủy listener | Phải có hợp đồng bên ngoài | Class/interface có thể diễn đạt rõ hơn |

Closure không phải giải pháp để thay **mọi object**. Nó phù hợp nhất khi API cần một hành vi nhỏ và ngữ cảnh nắm giữ rõ ràng.

## 27. Nhầm lẫn thường gặp

| Hiểu sai | Cách hiểu đúng |
| --- | --- |
| “Closure là hàm ẩn danh.” | Closure là hàm đi cùng lexical environment; không bắt buộc ẩn danh. |
| “Mọi lambda đều capture.” | Lambda non-capturing chỉ dùng tham số và hằng. |
| “Local scope kết thúc nên callback mất giá trị.” | Giá trị/liên kết cần dùng vẫn được nắm giữ sau khi hàm tạo trả về. |
| “Caller có biến trùng tên sẽ ghi đè capture.” | Lexical scope, không theo call stack của caller. |
| “Effectively final làm cả object immutable.” | Chỉ cấm gán lại local; object tham chiếu có thể mutable. |
| “Java deep-copy object graph khi capture.” | Không; lambda có thể giữ cùng reference. |
| “Capture this là copy các field.” | Lambda có thể giữ receiver, đọc field khi được gọi. |
| “AtomicInteger làm callback thuần.” | Atomicity không loại side effect/state thay đổi. |
| “Hàm trả hàm luôn là currying.” | Factory, partial application, currying khác nhau. |
| “Ghi log trong lambda không ảnh hưởng purity.” | Log là tác dụng phụ quan sát được. |
| “Stream map chạy khi tạo pipeline.” | Thường lười, chạy khi terminal operation tiêu thụ. |
| “Một mảng mutable dùng chung capture giá trị từng vòng.” | Các callback có thể đọc cùng phần tử mới nhất của mảng. |
| “Closure tự mở/đóng resource.” | Giữ reference không quản lý resource lifetime. |
| “Hai lambda cùng thân có equals true.” | Lambda không có value equality tổng quát theo ý nghĩa hàm. |
| “Mỗi lần evaluate lambda luôn cấp phát object mới.” | JVM có thể tối ưu; không dựa vào identity. |
| “Capture effectively final đồng nghĩa thread-safe.” | Mutable state nắm giữ vẫn cần Java Memory Model và đồng bộ. |
| “Giữ object lớn trong callback luôn là lỗi.” | Chỉ là vấn đề khi lifetime/retention không đúng nhu cầu. |
| “Closure tự là một pure function.” | Có thể đọc clock, random, service hoặc sửa state. |

## 28. Checklist thiết kế và review closure

1. **Closure đọc biến nào ngoài thân?** Liệt kê local, field, `this`, service.
2. **Biến được capture là value bất biến hay mutable reference?** Cần snapshot?
3. **Callback chạy ngay, chạy lười hay chạy bất đồng bộ?** Tạo và gọi có thể cách xa nhau.
4. **Cùng input có cho cùng output không?** Có state ẩn hoặc I/O?
5. **Có side effect không?** Ghi log, mutate collection, gửi mạng...
6. **Có nhiều thread dùng chung callback không?** Data race, ordering và contention?
7. **Có resource cần close không?** Callback có sống vượt lifecycle resource?
8. **Có capture cả `this` khi chỉ cần field nhỏ không?** Giảm memory retention.
9. **Có cần kiểm thử môi trường khác nhau không?** Hai factory calls với cấu hình khác.
10. **Có cần kiểm thử nguồn mutable đổi sau lúc capture không?** Live vs snapshot.
11. **Cần version policy và retry semantics không?** Dùng cùng snapshot khi được yêu cầu.
12. **Cần equality, serialization hay audit cấu hình không?** Cân nhắc value record.
13. **Closure có làm code dễ đọc hơn không?** Nếu không, chọn hàm thường.
14. **Có dữ liệu nhạy cảm bị giữ lâu trong callback không?** Giảm capture và quản lý lifetime.
15. **Đã phân biệt purity của core và hiệu ứng ở shell chưa?** Inject gateway không tự làm callback thuần.

## 29. Quy trình gỡ lỗi khi closure cho kết quả bất ngờ

Khi callback trả kết quả khó giải thích, cần điều tra **hai thời điểm**: lúc closure được tạo và lúc nó được gọi.

~~~text
Tạo closure
  -> local nào được capture?
  -> có giữ this hoặc object mutable không?
  -> dùng snapshot hay live reference?
  -> callback được lưu ở đâu?
        |
        v
Lời gọi có thể xảy ra sau đó
  -> chạy ngay, lazy hay async?
  -> chạy ở thread nào?
  -> state/policy có đổi không?
  -> kết quả và tác dụng phụ là gì?
~~~

Một quy trình kiểm tra:

1. Tìm **method/lambda factory** nơi callback được tạo.
2. Liệt kê biến tự do và đường tham chiếu tới `this`, List/Map, service hoặc state.
3. Phân loại **primitive/value bất biến** và **mutable reference**.
4. Tìm callback được lưu trong Stream, listener, scheduler, cache hay `CompletableFuture`.
5. Xác định thời điểm gọi, thứ tự và thread thực thi.
6. Xem object nào có thể bị thay đổi giữa hai thời điểm.
7. Thử chuyển mutable reference thành một snapshot theo cùng dữ liệu để đối chiếu.
8. Kiểm tra lifecycle và đường reference nếu callback giữ bộ nhớ/tài nguyên lâu.
9. Viết test thể hiện đúng hợp đồng live-read hay fixed-snapshot.
10. Nếu callback vừa tính vừa gọi I/O, tách phần quyết định thuần ra khỏi shell.

### Một ví dụ phân biệt live và fixed

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntPredicate;

AtomicInteger liveThreshold = new AtomicInteger(10);

IntPredicate live = x -> x >= liveThreshold.get();

int thresholdSnapshot = liveThreshold.get();
IntPredicate fixed = x -> x >= thresholdSnapshot;

liveThreshold.set(20);

System.out.println(live.test(15));  // false
System.out.println(fixed.test(15)); // true
~~~

Cả hai callback được tạo lúc threshold bằng 10, nhưng `live` capture **tham chiếu tới nguồn mutable**, còn `fixed` capture **giá trị int 10**. Chúng có kết quả khác mà không cần cho rằng một trong hai sai: hợp đồng khác nhau.

## 30. Kiểm thử các đặc tính của closure

Với một closure thuần tạo bởi `withFee(fee)`, ta có thể kiểm tra:

\[
\forall a, f:\quad
\operatorname{withFee}(f)(a)=\operatorname{addFee}(a,f),
\]

với các giá trị nằm trong miền không tràn `long`.

~~~java
import java.util.function.LongUnaryOperator;

static long addFee(long amount, long fee) {
    return Math.addExact(amount, fee);
}

static LongUnaryOperator withFee(long fee) {
    return amount -> addFee(amount, fee);
}

static void verifyLaw() {
    for (long fee = 0; fee < 10; fee++) {
        LongUnaryOperator callback = withFee(fee);

        for (long amount = 0; amount < 100; amount++) {
            long expected = addFee(amount, fee);
            long actual = callback.applyAsLong(amount);

            if (actual != expected) {
                throw new AssertionError(
                        "amount=" + amount + ", fee=" + fee);
            }
        }
    }
}
~~~

Đoạn code là các static methods đặt trong một class thử nghiệm; `verifyLaw()` kiểm tra nhiều tổ hợp cố định, không phải chứng minh hình thức cho mọi số nguyên dài.

Với closure stateful, các property phải phù hợp **hợp đồng trạng thái**:

- Một counter mới trả 1 ở lời gọi đầu.
- Trong một chuỗi tuần tự, lần gọi thứ `n` trả `n` khi chưa tràn.
- Hai counter tạo độc lập không chia sẻ state.
- Khi nhiều thread cùng chia sẻ một counter atomic, mỗi increment được thực hiện nguyên tử nhưng **không bảo đảm request nào nhận số nào**.
- Việc gọi callback không sửa những object ngoài phạm vi được cấp quyền sở hữu.

Không được áp luật **“gọi hai lần cùng input phải giống nhau”** cho một bộ đếm được thiết kế stateful rồi kết luận implementation sai. Ngược lại, với closure được quảng bá là pure, test cùng input/môi trường nhiều lần phải trả giá trị bằng nhau theo hợp đồng.

### Kiểm thử vòng đời

Một test tích hợp cho listener/scheduler nên kiểm tra:

1. Callback được đăng ký và có thể hủy đăng ký.
2. Khi đối tượng sở hữu bị đóng, callback không tiếp tục dùng tài nguyên đã đóng.
3. Sau khi hủy, registry không giữ tham chiếu không cần thiết tới request hoặc context lớn.
4. Callback chạy trên executor đúng yêu cầu context và đồng bộ.
5. Lỗi callback được truyền về/log tại ranh giới có trách nhiệm, không bị nuốt.

Dùng memory profiler hoặc công cụ heap inspection cho vấn đề retention thực tế; một test tuần tự chỉ chứng minh giá trị trả về không chứng minh các object chắc chắn được thu hồi bởi GC.

## 31. Bài tập vận dụng

**Bài 1 — định nghĩa.** Giải thích closure dưới dạng hàm cùng lexical environment. Tại sao “hàm vô danh” không đủ để định nghĩa?

**Bài 2 — biến tự do.** Trong `x -> x * multiplier + offset`, đâu là biến tự do đối với biểu thức lambda?

**Bài 3 — lexical scope.** Một callback từ `makeGreeting("Xin")` được gọi ở nơi có biến local `prefix="Tạm biệt"`. Callback dùng prefix nào và vì sao?

**Bài 4 — thời gian sống.** Hàm `suffix(".csv")` trả `Function<String,String>`. Vì sao callback còn dùng được `tail` sau khi `suffix` đã trả về?

**Bài 5 — effectively final.** Vì sao `int k=2; f=x->x+k; k=3;` không biên dịch trong Java? Viết cách tạo closure giữ giá trị 2.

**Bài 6 — capture reference.** Một `Supplier<Integer>` giữ `ArrayList` rồi trả `size()`. Caller thêm item sau khi tạo callback. Kết quả có thể đổi không?

**Bài 7 — defensive snapshot.** Viết một `Supplier<List<String>>` trả List không sửa được đã chụp khi tạo closure. Nếu phần tử là object mutable thì cần thêm gì?

**Bài 8 — capture this.** Một lambda đọc `this.bonus`. Khi field thay đổi sau khi tạo lambda, kết quả ra sao? Đưa field thành local snapshot.

**Bài 9 — pure hay stateful?** So sánh `addFixed(4)` với `makeCounter()` dùng `AtomicInteger` theo hai tiêu chí: cùng input/cùng output và side effect.

**Bài 10 — partial application.** Từ `addFee(amount, fee)`, viết `withFee(fee)` và tạo hai hàm ứng với mức phí 2000 và 15000.

**Bài 11 — currying.** Viết `Function<Integer,Function<Integer,Integer>>` cho phép cộng, rồi tạo closure `addFive`.

**Bài 12 — composition.** Tạo `prefix("pre-")`, `suffix(".txt")` và hợp thành. `andThen` khác `compose` ở chỗ nào?

**Bài 13 — vòng lặp Java.** Tại sao không thể capture trực tiếp `i` đang tăng trong vòng `for`? Tạo danh sách callback trả 0,1,2 sau vòng lặp.

**Bài 14 — vòng lặp JavaScript.** Giải thích tại sao `var` và `let` có thể cho hai dãy khác nhau khi callback được gọi sau vòng lặp.

**Bài 15 — lazy evaluation.** Một `Stream.map` chứa closure nhưng chưa gọi terminal operation. Callback được thực thi khi nào?

**Bài 16 — memory retention.** Một callback chỉ cần `reportName` nhưng capture cả `this` chứa buffer 100 MB. Đề xuất cách giảm lượng dữ liệu bị giữ.

**Bài 17 — tài nguyên.** Tại sao callback giữ `BufferedReader` bị đóng trong `try-with-resources` không thể tiếp tục đọc ở bên ngoài một cách hợp lệ?

**Bài 18 — concurrency.** Capture một `SharedPolicy` mutable rồi truyền callback qua executor có bảo đảm thread-safe không? Chọn cơ chế phù hợp.

**Bài 19 — equality.** Hai lambda cùng thân `x -> x + 1` có tự bằng nhau theo nghĩa toán học không? Đề xuất kiểu dữ liệu để so rule.

**Bài 20 — tổng hợp.** Tạo `Policy` bất biến, xây `Predicate<Purchase>` và `Function<Purchase,Long>`; thử sửa Set nguồn và cập nhật policy mới. Lý giải vì sao hai closure cũ/mới có kết quả khác mà vẫn đúng.

### Gợi ý đối chiếu

1. Closure gồm hành vi và môi trường nắm giữ, không nhất thiết vô danh.
2. `multiplier` và `offset`; `x` là tham số.
3. Dùng prefix từ `makeGreeting` vì lexical scope không phụ thuộc caller.
4. Môi trường cần dùng còn sống cùng closure, không cần giữ nguyên stack frame.
5. Local bị gán lại nên không effectively final; capture một biến mới không bị gán lại.
6. Có thể đổi vì giữ cùng tham chiếu ArrayList mutable.
7. Chụp `List.copyOf(source)`; với item mutable cần immutable item snapshot.
8. Lambda đọc field khi gọi; capture `int snapshot=this.bonus` nếu cần cố định.
9. `addFixed` thuần trong miền; counter đọc/ghi state theo lịch gọi.
10. `amount -> Math.addExact(amount, fee)` giữ fee.
11. `a -> b -> a+b`, closure của `apply(5)` giữ a=5.
12. `andThen` thực hiện hàm hiện tại trước; `compose` làm ngược thứ tự.
13. i bị tăng, không effectively final; `int captured=i` trong từng vòng.
14. `var` chia sẻ binding, `let` tạo liên kết riêng cho iteration.
15. Thường khi terminal operation tiêu thụ Stream, không phải ngay lúc dựng pipeline.
16. Capture String tên thay vì receiver lớn; quản lý registration lifetime.
17. Tham chiếu còn tồn tại không làm tài nguyên tự mở lại; cần callback chạy trong scope hoặc snapshot.
18. Không; mutable state cần đồng bộ, snapshot bất biến hoặc giao thức atomic thích hợp.
19. Không có value equality tổng quát; biểu diễn thành `record AddRule(int amount)`.
20. Copy Set vào Policy; mỗi callback giữ version bất biến của lần tạo.

## 32. Tổng kết: closure là hàm cùng môi trường được nắm giữ

~~~text
            HÀM BẬC CAO
        tạo / nhận / trả hàm
                 |
                 v
               CLOSURE
        +------------------+
        | hành vi/code     |
        | lexical context  |
        +------------------+
                 |
       +---------+---------+
       |                   |
  giá trị bất biến    tham chiếu mutable
       |                   |
       v                   v
  dễ suy luận thuần   phải xét thời điểm,
                      state, concurrency,
                      ownership, lifetime
~~~

Closure là nền tảng để xây **hàm được cấu hình sẵn, partial application, currying, composition, callback và những API nhận hàm**. Trong Java, các biến local được capture phải `final` hoặc `effectively final`, nhưng điều đó **không tự làm object mà biến tham chiếu trở nên bất biến**. Closure tuân phạm vi lexical; việc có giữ object, gọi I/O, thay state hoặc sống lâu hơn request đều phải được xem xét riêng.

**Ghi nhớ:** Khi thấy một lambda hay method reference, hãy hỏi **“nó nắm giữ gì, dữ liệu đó có thể đổi không, nó chạy vào lúc nào, và ai chịu trách nhiệm về vòng đời của nó?”**. Nếu cần hàm thuần, hãy đưa snapshot bất biến vào closure hoặc truyền dữ liệu tường minh; giữ I/O ở ranh giới có hiệu ứng. Nếu cần stateful closure, hãy mô tả và kiểm thử state, tránh data race, không gọi nó là pure chỉ vì dùng functional interface. Dùng closure khi nó làm phép hợp thành rõ và linh hoạt; dùng value record/class domain khi cấu hình, identity hoặc lifecycle cần một hợp đồng tường minh hơn.







