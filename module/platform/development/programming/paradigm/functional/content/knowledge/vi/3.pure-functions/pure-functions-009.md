# Ranh giới giữa tính thuần khiết về mô hình và hành vi thực thi

Một hàm trả đúng cùng một số mỗi lần được gọi có phải là *pure function*? Không nhất thiết. Nó có thể vừa trả `42` vừa ghi nhật ký, cập nhật bộ đếm, gửi yêu cầu mạng hoặc thay đổi một đối tượng được truyền vào. Ngược lại, một hàm có hành vi thuần theo mô hình nghiệp vụ vẫn khiến Java Virtual Machine (JVM) **cấp phát bộ nhớ, chạy bộ gom rác, lập lịch luồng, ném exception khi thiếu tài nguyên** và sử dụng thời gian CPU.

Hai nhận xét này không mâu thuẫn. **Tính thuần khiết là một cam kết về hành vi có thể quan sát trong mô hình đã chọn**, chứ không phải lời khẳng định rằng phần cứng và runtime không thực hiện thao tác nào.

~~~java
// Giá trị trả về ổn định, nhưng có tác dụng phụ:
static int impureFortyTwo() {
    System.out.println("Đã gọi");
    return 42;
}

// Phép tính không cập nhật trạng thái ngoài:
static int pureDouble(int x) {
    return Math.multiplyExact(x, 2);
}
~~~

Trong chương **Tính thuần khiết** của module **FUNCTIONAL_PROGRAMMING**, ta cần hiểu kỹ ranh giới giữa hai tầng:

1. **Tầng mô hình:** đầu vào nào quyết định kết quả, trạng thái nào có thể đổi, lỗi nào thuộc hợp đồng, phép thay thế biểu thức nào giữ nguyên ý nghĩa?
2. **Tầng thực thi:** JVM đánh giá biểu thức, phân bổ vùng nhớ, tối ưu hóa, đồng bộ hóa, sắp xếp các bước, giữ cache và xử lý tài nguyên như thế nào?

Mục tiêu của bài là dùng tư duy pure function, bất biến, hàm bậc cao, hợp thành, lazy evaluation và cách quản lý tác dụng phụ để thiết kế hệ thống **dễ suy luận** mà vẫn thực tế về hiệu năng, lỗi và giới hạn runtime.

Sau bài học, bạn có thể:

- Phát biểu một hợp đồng tính thuần khiết bằng **đầu vào tường minh**, **đầu ra**, **trạng thái được phép quan sát** và **các lỗi**.
- Phân biệt **determinism**, **referential transparency**, **observational equivalence**, **totality** và **side-effect freedom**.
- Giải thích vì sao **mutation cục bộ**, cấp phát, caching hoặc parallel evaluation có thể giữ nguyên kết quả mô hình, nhưng cũng có trường hợp làm lộ khác biệt.
- Nhận biết những quan sát biến một tối ưu tưởng vô hại thành thay đổi hành vi: **tham chiếu bằng `==`**, mutation qua alias, exception, logging, timestamp, thứ tự thao tác, floating-point và short-circuit.
- Đưa clock, random, cấu hình, dữ liệu ngoài và I/O sang **biên hệ thống** bằng snapshot/parameter hoặc effectful shell.
- Viết một **functional core Java 17** và lớp gọi bên ngoài quản lý dữ liệu/phụ thuộc, rồi kiểm thử thuộc tính tính thuần khiết.
- Xác định đâu là **đánh đổi có chủ đích** thay vì áp dụng những khẩu hiệu như “không được có biến mutable” hoặc “Stream là tự động thuần”.

Các ví dụ sử dụng Java 17, nhiều đoạn là mã nhỏ độc lập về ý tưởng; một chương trình hoàn chỉnh và bộ kiểm thử JUnit Jupiter được trình bày ở phần sau. Không cần hiểu FP chỉ qua một ngôn ngữ thuần hàm: các nguyên lý này cũng áp dụng được trong Java, TypeScript, Python và các hệ thống đa mô hình.

## 1. Pure function là một hợp đồng, không phải kiểu cú pháp

Trong mô hình thông thường, một hàm thuần:

- Cho **cùng giá trị kết quả** khi được áp dụng với **cùng các giá trị đầu vào**.
- Không tạo **tác dụng phụ quan sát được** bên ngoài phép tính đang xét.

Ta có thể biểu diễn:

\[
f : X \rightarrow Y,\qquad y=f(x).
\]

Hàm thực hiện tính toán như một phép ánh xạ từ giá trị `X` sang giá trị `Y`; không cần biết “được gọi lần thứ mấy”, “đang là mấy giờ” hay “cấu hình global vừa đổi chưa”.

~~~java
static long square(long x) {
    return Math.multiplyExact(x, x);
}
~~~

Với `x` mà tích nằm trong `long`, kết quả của `square(x)` chỉ do `x` quyết định. Với input gây overflow, `Math.multiplyExact` ném `ArithmeticException` nhất quán theo input; tính *total* và hợp đồng lỗi sẽ được bàn riêng.

### 1.1. Hai phương thức cùng trả 42 nhưng không tương đương

~~~java
static int a() {
    return 42;
}

static int b() {
    System.out.println("B");
    return 42;
}
~~~

Nếu chỉ so giá trị `int` trả về, chúng trông giống nhau. Nhưng một chương trình có đọc **stdout** có thể phân biệt chúng. Vì vậy, `b` không thuần trong mô hình mà **ghi ra console là hiệu ứng quan sát được**.

### 1.2. Tên phương thức không chứng minh tính thuần

~~~java
import java.util.List;

static List<String> normalize(List<String> xs) {
    xs.sort(String::compareTo); // Sửa dữ liệu caller sở hữu.
    return xs;
}
~~~

Dù gọi là “normalize”, hàm này **sửa List đầu vào** và trả cùng tham chiếu. Tên hàm, lambda, `stream()` hay chú thích `@Pure` không thể thay một hợp đồng được kiểm chứng.

### 1.3. Ba câu hỏi để đánh giá một hàm

1. Những dữ liệu nào có thể ảnh hưởng đến giá trị hoặc lỗi trả về?
2. Những đối tượng, biến, tệp, log, network hay bộ đếm nào có thể bị thay đổi hoặc quan sát?
3. Có thay lời gọi bằng giá trị kết quả mà **không làm đổi hành vi chương trình trong ngữ cảnh đã xét** không?

Câu hỏi thứ ba dẫn đến **referential transparency**.

## 2. Referential transparency: thay biểu thức bằng giá trị

Một biểu thức có **tính trong suốt tham chiếu** khi có thể thay nó bằng giá trị tương ứng trong cùng ngữ cảnh quan sát mà không thay đổi hành vi chương trình.

~~~java
static int addTax(int base, int tax) {
    return Math.addExact(base, tax);
}

int a = addTax(100, 8);
int b = addTax(100, 8);
~~~

Nếu đã biết kết quả `108`, trong phạm vi giá trị số học hợp lệ và không có tác dụng phụ, có thể lý giải:

~~~java
int a = 108;
int b = 108;
~~~

Việc thay thế giúp suy luận, test, tối ưu hóa và hợp thành các bước xử lý mà **không phụ thuộc lịch sử gọi hàm**.

### 2.1. Phản ví dụ: giá trị trả giống nhau nhưng phép thay thế sai

~~~java
static int nextValue(java.util.concurrent.atomic.AtomicInteger counter) {
    counter.incrementAndGet();
    return 108;
}
~~~

Thay `nextValue(counter)` bằng `108` loại bỏ lần tăng bộ đếm. Chương trình có thể quan sát sự khác biệt qua `counter.get()`; do đó không có referential transparency theo mô hình cho phép quan sát bộ đếm.

### 2.2. Phản ví dụ: clock

~~~java
static long nowMillis() {
    return System.currentTimeMillis();
}
~~~

Hai lần gọi không nhất thiết cho cùng kết quả. Không thể suy rằng `nowMillis()` là một hằng số mà không thay đổi nghĩa biểu thức.

Một phép biến đổi tốt hơn:

~~~java
static long expiresAt(long issuedAtMillis, long lifetimeMillis) {
    return Math.addExact(issuedAtMillis, lifetimeMillis);
}
~~~

Caller ở biên hệ thống **đọc clock một lần** rồi truyền `issuedAtMillis`; hàm tính expiration không tự lấy thời gian hiện tại.

## 3. Tính thuần khiết cần chỉ rõ phạm vi quan sát

Không thể nói chính xác “không có bất kỳ tác dụng nào trong vật lý” vì CPU luôn tiêu thụ năng lượng, bộ nhớ được truy cập và thread được lập lịch.

Ta thường chọn **mô hình quan sát của ứng dụng**:

~~~text
Observable domain:
  - Giá trị return và dữ liệu có thể truy cập
  - Exception hoặc nhánh lỗi theo hợp đồng
  - Mutation của object caller còn giữ reference
  - File, stdout/stderr, database, network, metric nếu có liên quan
  - Thứ tự sự kiện mà hợp đồng bảo đảm

Runtime mechanism:
  - Cấp phát và thu gom bộ nhớ
  - CPU instructions, JIT, register allocation
  - Thread scheduling không được hợp đồng ràng buộc
  - Caching nội bộ không làm rò giá trị thay đổi
~~~

Một tối ưu có thể **không đổi kết quả nghiệp vụ** nhưng làm đổi thời gian chạy, lượng nhớ và số lần thực thi. Nếu hệ thống có giới hạn tài nguyên hoặc instrumentation quan sát các thông số đó, khác biệt lại có thể quan trọng.

### 3.1. Observational equivalence

Hai implementation `f` và `g` là **tương đương về quan sát** đối với một tập ngữ cảnh nếu mọi ngữ cảnh được phép đều không phân biệt được chúng.

~~~java
static int f(int x) { return x + x; }
static int g(int x) { return x * 2; }
~~~

Với số nguyên `int` Java và cách xử lý overflow dạng wraparound của `+` và `*`, hai công thức này cho **cùng giá trị int** cho mọi `x`, không tạo side effect. Nhưng nếu thay một phép bằng `Math.multiplyExact(x, 2)`, hành vi trên input overflow có thể khác: một bên wraparound, một bên ném lỗi.

**Tính tương đương luôn đi kèm những điều được phép quan sát.** Không nên khẳng định hai thuật toán “giống nhau” chỉ vì test trên vài input nhỏ.

### 3.2. Hợp đồng giá trị có thể lược bỏ các chi tiết runtime

Khi một API chỉ cam kết `sum(numbers)` trả **tổng chính xác của một dãy nguyên**, nó không phải cam kết gọi accumulator từ trái sang phải hoặc cấp phát đúng một object. Implementation có thể dùng local mutation, chia việc, sắp xếp lại phép cộng nếu luật đại số/kiểu số và hợp đồng cho phép.

Ngược lại, API audit cần **thứ tự sự kiện** không thể bỏ qua điều đó chỉ vì output cuối cùng là cùng một số.

## 4. Determinism và không có side effect là hai điều kiện riêng

Một hàm có kết quả ổn định nhưng vẫn không thuần:

~~~java
static String greet(String name) {
    System.out.println("greet called");
    return "Xin chào " + name;
}
~~~

Một hàm không ghi ra ngoài nhưng giá trị phụ thuộc trạng thái ẩn cũng không thuần theo mô hình `String -> String`:

~~~java
static java.util.Locale language = java.util.Locale.ROOT;

static String upper(String text) {
    return text.toUpperCase(language);
}
~~~

`upper("i")` có thể đổi khi `language` đổi. Tham số `language` là **phụ thuộc ẩn**.

Thiết kế tường minh:

~~~java
static String upper(String text, java.util.Locale locale) {
    return text.toUpperCase(locale);
}
~~~

Với hai đối số cố định và kiểu dữ liệu bất biến, bước chuyển đổi này dễ suy luận hơn. Không nên coi `Locale.getDefault()` là một hằng số bất biến của toàn quá trình.

### 4.1. Pure không có nghĩa “không phát sinh exception”

Một hàm có thể được mô tả như **hàm bộ phận** (*partial function*) chỉ xác định kết quả trên một miền input:

~~~java
static int divideExactInt(int numerator, int denominator) {
    return numerator / denominator;
}
~~~

Với `denominator == 0`, phép chia ném `ArithmeticException`. Sự kiện đó có thể **xác định theo input**, nhưng nếu hợp đồng yêu cầu hàm **total** với mọi input, cần một kiểu kết quả biểu diễn cả thành công và lỗi.

### 4.2. Pure không mặc định có thời gian chạy hữu hạn

Một hàm đệ quy không có điểm dừng có thể không đọc/ghi state ngoài nhưng **không hội tụ**:

~~~java
static int loopForever(int x) {
    return loopForever(x);
}
~~~

Trong Java, recursion như vậy trên thực tế thường kết thúc bằng `StackOverflowError` trước khi “chạy mãi”. Tính thuần khiết, **termination** và **an toàn tài nguyên** là các thuộc tính khác nhau.

## 5. Mô hình toán học và giới hạn số học của Java

Các phép biến đổi đại số chỉ hợp lệ khi tương thích **ngữ nghĩa thực sự của kiểu dữ liệu**.

### 5.1. Tràn số nguyên và hai loại hợp đồng

~~~java
int a = Integer.MAX_VALUE;

System.out.println(a + 1);           // -2147483648
// Math.addExact(a, 1) ném ArithmeticException.
~~~

`+` trên `int` Java có hành vi tràn theo biểu diễn hai bù (wraparound), còn `Math.addExact` phát hiện overflow. Thay một cách tính bằng cách khác có thể thay **cả giá trị lẫn lỗi**.

Với miền tiền tệ hoặc bộ đếm cần tính đúng, có thể dùng `BigInteger` hoặc kiểu decimal với quy tắc rõ ràng, thay vì giả định mọi phép cộng số nguyên máy đại diện cho số nguyên toán học không giới hạn.

### 5.2. Floating-point không có tính kết hợp chính xác

~~~java
double x = 1.0e16;
double y = -1.0e16;
double z = 1.0;

System.out.println((x + y) + z); // 1.0
System.out.println(x + (y + z)); // 0.0
~~~

Hai biểu thức khác nhau vì làm tròn IEEE 754. Một parallel reduction có thể nhóm các phép cộng theo cây khác phép tính tuần tự. Dù các phép tính không có side effect theo nghĩa nghiệp vụ, kết quả số học **có thể khác** nếu đổi thứ tự phép cộng `double`.

### 5.3. Không nhầm purity với accuracy

Một phép tính có thể **thuần nhưng sai yêu cầu tài chính** nếu chọn sai scale, rounding mode hoặc số thực. Tính thuần giúp dự đoán **sự nhất quán của hành vi**, không tự bảo đảm thuật toán hoặc mô hình toán học đúng.

## 6. Mutation cục bộ có thể giữ hành vi thuần

Một hàm Java có thể dùng `ArrayList`, mảng hoặc biến tích lũy mutable **chỉ trong phạm vi lời gọi**, miễn không có reference mutable thoát ra theo cách caller có thể sửa hoặc quan sát side effect.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

static List<String> normalizeNames(List<String> input) {
    ArrayList<String> local = new ArrayList<>();
    for (String name : input) {
        local.add(name.strip().toUpperCase(Locale.ROOT));
    }
    return List.copyOf(local);
}
~~~

Với một `List<String>` đầu vào không bị thread khác sửa trong lúc duyệt, hàm này không thay đổi nguồn. `local` mutable nhưng không được chia sẻ với caller; đầu ra là list không cho sửa cấu trúc chứa `String` bất biến.

### 6.1. Phản ví dụ: rò alias

~~~java
static List<String> wrong(List<String> input) {
    input.sort(String::compareTo);
    return input;
}
~~~

Caller có thể quan sát việc input đổi thứ tự, hoặc sửa List trả về làm nguồn thay đổi theo. Không còn tương đương với một phép biến đổi trả danh sách đã sắp xếp **mà không sửa input**.

### 6.2. Phản ví dụ: chỉ copy List ngoài

~~~java
final class MutableItem {
    int quantity;
    MutableItem(int quantity) { this.quantity = quantity; }
}

MutableItem item = new MutableItem(2);
List<MutableItem> source = List.of(item);
List<MutableItem> result = source.stream().toList();

item.quantity = 99;
System.out.println(result.get(0).quantity); // 99
~~~

`toList()` không cho sửa cấu trúc nhưng **không deep-copy phần tử**. Để có snapshot thật, hãy chuyển mỗi phần tử mutable thành record chứa giá trị bất biến.

### 6.3. “Immutable” cần chỉ ra mức sâu

| Biểu diễn | Giữ cấu trúc không sửa được? | Có thể bị thay đổi gián tiếp? |
| --- | --- | --- |
| `new ArrayList<>(input)` | Không | Có, sửa list mới và phần tử mutable |
| `Collections.unmodifiableList(input)` | Qua view thì không | **Có**, backing list/element có thể đổi |
| `List.copyOf(input)` | Có | Phần tử mutable vẫn có thể đổi |
| `record Box(List<T> xs)` | Field reference final | List/element mutable có thể đổi |
| `record Box(List<String> xs)` + `List.copyOf` | Có | Không qua `String`/list trong mô hình này |

Một hàm chỉ thực sự độc lập với input mutable khi nó **chụp giá trị cần thiết** theo giao thức nhất quán, không chỉ đổi kiểu return sang `record` hoặc `Optional`.

## 7. Cấp phát đối tượng và tính đồng nhất tham chiếu

Giả sử một hàm luôn trả một record chứa cùng dữ liệu:

~~~java
record Point(int x, int y) {}

static Point origin() {
    return new Point(0, 0);
}

Point a = origin();
Point b = origin();

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
~~~

Theo **mô hình giá trị**, `a` và `b` tương đương. Nhưng Java cho phép so **identity** bằng `==`. Nếu thay hai lần gọi bằng cùng một object được giữ trong cache, quan sát `a == b` có thể đổi từ `false` sang `true`.

### 7.1. Vì sao “hàm trả object mới” cần hợp đồng về identity?

~~~java
static final Point SHARED_ORIGIN = new Point(0, 0);

static Point cachedOrigin() {
    return SHARED_ORIGIN;
}
~~~

Hai cách có thể cho cùng `Point.equals`, nhưng khác **đặc điểm danh tính tham chiếu**. Nếu API hứa **mỗi lần trả một object mới** hoặc caller dùng identity làm tín hiệu, thay implementation bằng cached singleton sẽ làm đổi hành vi quan sát.

Khi thiết kế functional API, nên công bố **ngữ nghĩa theo giá trị** và không khuyến khích caller dựa vào identity của value object. Khi đó việc chia sẻ cấu trúc bất biến, intern, cache hoặc bỏ cấp phát có nhiều cơ hội giữ đúng hợp đồng.

### 7.2. Một object bất biến vẫn có identity trong Java

`String`, `BigInteger`, record với component bất biến đều có thể được coi là **giá trị** ở tầng domain, nhưng các instance của chúng vẫn có identity ở mức JVM, trừ một số API value-based có quy tắc riêng. Vì vậy:

~~~java
BigInteger x = new BigInteger("123456789");
BigInteger y = new BigInteger("123456789");

System.out.println(x.equals(y)); // true
// Không nên dùng x == y để so giá trị BigInteger.
~~~

Tránh khẳng định `==` giữa hai expression *luôn* khác nhau hoặc *luôn* giống nhau chỉ dựa vào giá trị: API có thể cache hoặc trả instance chia sẻ trong những trường hợp nhất định.

### 7.3. Chia sẻ value object không đồng nghĩa chia sẻ mutable state

~~~java
import java.util.List;

record UserView(String id, List<String> roles) {
    UserView {
        roles = List.copyOf(roles);
    }
}
~~~

Với `String` bất biến và list đã được chụp, nhiều chỗ dùng chung một `UserView` có thể an toàn nếu không có mutable state ẩn. Nhưng nếu `roles` là `List<MutableRole>`, `List.copyOf` chưa đủ để chia sẻ an toàn.

## 8. Caching và memoization: thay đổi chi phí, có thể đổi quan sát

Memoization ghi nhớ kết quả:

~~~text
f(x) chưa có  -> tính rồi lưu
f(x) đã có   -> trả kết quả đã lưu
~~~

Với hàm thuần trên dữ liệu bất biến và hợp đồng **theo giá trị**, memoization thường giữ nguyên giá trị kết quả. Tuy nhiên, nó có thể thay:

- Số lần tính và thời gian thực thi.
- Số lần cấp phát object.
- Identity của object được trả.
- Thời điểm hoặc số lần một exception xuất hiện nếu hợp đồng cache có xử lý lỗi riêng.
- Bộ nhớ còn giữ đến khi cache eviction.
- Tài nguyên đồng bộ hóa khi nhiều thread gọi cùng key.

### 8.1. Cấm cache kết quả của phép tính phụ thuộc trạng thái ẩn như thể thuần

~~~java
static long currentPrice(String productId) {
    return priceRepository.lookup(productId);
}
~~~

Đây là **mã khái niệm** với `priceRepository` do ứng dụng cung cấp. Giá có thể đổi trong database, nên cache theo `productId` mà không có phiên bản/TTL/invalidation **có thể trả kết quả cũ sai hợp đồng**.

Tách:

~~~java
record PriceSnapshot(long version, long unitCents) {}

static long total(PriceSnapshot snapshot, int quantity) {
    return Math.multiplyExact(snapshot.unitCents(), quantity);
}
~~~

Trong trường hợp snapshot đã bất biến, cùng `(snapshot,quantity)` cho cùng giá trị hoặc cùng lỗi số học. Việc **tải** snapshot mới thuộc tầng I/O.

### 8.2. Cache không miễn phí

Nếu `f(x)` cực rẻ, chi phí hash key, chụp input, lock/lookup, retained memory và garbage collection có thể lớn hơn tính lại. Đừng biến một nguyên lý **đúng về ngữ nghĩa** thành khẳng định **luôn tốt hơn về hiệu năng**.

### 8.3. Bảo vệ key và value

~~~java
record Key(List<String> skus) {
    Key {
        skus = List.copyOf(skus);
    }
}
~~~

Giữ `ArrayList` mutable làm key của `HashMap` hoặc `ConcurrentHashMap` có thể làm `hashCode` thay đổi sau khi insert, khiến entry không còn được tìm thấy đúng. Kết quả cache cũng cần có **value semantics**: caller không được sửa object value đang được các lần gọi khác tái sử dụng nếu hợp đồng yêu cầu immutable.

## 9. Exception, lỗi miền và quan sát tại runtime

Một phép tính có thể không thành công. Để suy luận về sự thay thế biểu thức, phải quyết định **lỗi là một kết quả được mô hình hóa hay một hiệu ứng điều khiển luồng**.

~~~java
static int reciprocalInt(int x) {
    return 100 / x;
}
~~~

Với `x == 0`, phương thức ném `ArithmeticException`. Trong phạm vi input nguyên, việc ném lỗi là **xác định**. Nhưng nếu thay biểu thức bằng một giá trị thành công thì chắc chắn không tương đương; nếu runtime phơi **stack trace** hoặc số lần thực thi, các quan sát có thể khác khi thực hiện cache hoặc tối ưu.

### 9.1. Mô hình lỗi thành dữ liệu

Java 17 cho phép `sealed interface` và `record`:

~~~java
sealed interface DivisionResult
    permits Divided, DivisionByZero {}

record Divided(int quotient) implements DivisionResult {}
record DivisionByZero() implements DivisionResult {}

static DivisionResult safeDivide(int numerator, int denominator) {
    if (denominator == 0) {
        return new DivisionByZero();
    }
    return new Divided(numerator / denominator);
}
~~~

`safeDivide` có một **giá trị kết quả được định nghĩa** cho mọi cặp `int`: nếu mẫu số bằng 0 trả một nhánh, còn lại trả nhánh thành công. Quy tắc chia `Integer.MIN_VALUE / -1` trong Java cho một kết quả `int` theo ngữ nghĩa Java; nếu miền nghiệp vụ yêu cầu báo tràn số, phải có nhánh lỗi khác.

Đưa lỗi dự kiến vào **kiểu tổng** làm nhánh thất bại hiện diện trong return type, thuận tiện cho hợp thành `Result`/`Either` hơn việc đoán exception ở caller.

### 9.2. Exception vẫn có thể có giá trị khi đặt ở biên

Không phải cứ dùng exception là lập trình không thuần. Lỗi lập trình, invariant bị vi phạm, lỗi hạ tầng hoặc resource failure có thể được ném và xử lý ở lớp thích hợp. Điều cần tránh là **đánh tráo** lỗi mạng hoặc timeout thành một giá trị miền “không tìm thấy” chỉ để giữ bề ngoài của return type đẹp.

### 9.3. Totality là quyết định thiết kế riêng

| Đặc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Thuần về hành vi giá trị | Kết quả chỉ phụ thuộc input? | `abs` trên miền xác định |
| Total | Mọi input hợp lệ đều có kết quả? | `safeDivide` trả kiểu hai nhánh |
| Terminating | Phép tính có luôn kết thúc? | Đệ quy phải có base case |
| Resource-bounded | Có giới hạn thời gian/bộ nhớ? | Thuật toán chịu giới hạn của dịch vụ |
| Failure-transparent | Lỗi được báo đúng theo hợp đồng? | Không nuốt timeout thành empty |

Một hàm có thể thỏa một số thuộc tính mà không thỏa các thuộc tính còn lại.

## 10. Resource failure: khi mô hình lý tưởng gặp bộ nhớ và stack hữu hạn

Một phép biến đổi danh sách có thể cho cùng kết quả theo mô hình giá trị, nhưng implementation khác nhau có chi phí runtime khác nhau:

~~~java
static List<Integer> doubled(List<Integer> xs) {
    return xs.stream()
        .map(x -> Math.multiplyExact(x, 2))
        .toList();
}
~~~

JVM phải quản lý object stream, lambda, collection kết quả và dữ liệu nguồn. Với bộ nhớ hữu hạn, có thể phát sinh `OutOfMemoryError`. Một phiên bản khác tính từng phần, stream output hoặc tái sử dụng bộ đệm có thể vượt qua cùng workload mà không lỗi.

**Do đó, “hai cách giống nhau về giá trị toán học” không đảm bảo “hai cách không thể phân biệt trong mọi điều kiện tài nguyên”.**

### 10.1. Stack và đệ quy

~~~java
static long factorial(long n) {
    if (n <= 1) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

Với `n` hợp lý, hàm cho kết quả xác định hoặc báo overflow. Với đầu vào rất lớn, nhiều frame đệ quy có thể gây `StackOverflowError` trước khi tới overflow số học, tùy runtime.

Java **không cam kết tối ưu tail-call/tail-recursion**. Một biến thể iterative với local accumulator có thể **tương đương về kết quả cho miền nhỏ**, nhưng dùng stack ít hơn.

### 10.2. Khả năng chạy được là một thuộc tính kỹ thuật

Một hệ thống production có SLA, latency budget, memory limit và cancellation. Những yếu tố này không phá mục đích của pure core, nhưng chúng thuộc **hợp đồng vận hành** cần được theo dõi và kiểm thử, không được coi là “không quan trọng vì toán học đã đúng”.

## 11. Lazy evaluation: thứ tự và số lượng phép tính có thể đổi

Stream API của Java có các **intermediate operations** được đánh giá lười:

~~~java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi");

var pipeline = names.stream()
    .map(String::toUpperCase)
    .filter(s -> s.length() >= 3);

// Chưa có terminal operation: pipeline chưa tạo List kết quả.
List<String> result = pipeline.toList();
~~~

Không thể suy rằng `map` chạy ngay khi biến `pipeline` được gán. `toList()` kích hoạt traversal để tạo kết quả cần thiết.

### 11.1. Short-circuiting có thể không gọi mọi callback

~~~java
boolean found = List.of(1, 2, 3, 4).stream()
    .anyMatch(n -> n == 2);
~~~

Một khi đã tìm thấy phần tử thỏa predicate, không cần gọi predicate cho mọi phần tử phía sau. Với parallel stream, một số tác vụ đang chạy đồng thời có thể vẫn thực thi thêm trước khi cơ chế dừng được quan sát.

Nếu predicate **thuần**, việc không xử lý những phần tử không cần thiết không đổi kết quả boolean. Nếu predicate **ghi log hoặc thanh toán**, số lần gọi/ thứ tự hiệu ứng trở thành vấn đề.

### 11.2. `peek` không phải cơ chế audit

~~~java
long n = names.stream()
    .peek(System.out::println)
    .count();
~~~

Với nguồn có size biết được, Java có thể tính `count` mà **không chạy mọi callback `peek`**. Đặt I/O bắt buộc trong `peek` hoặc `map` là không đáng tin: tối ưu hóa và short-circuit được phép thay số lần thực thi trong những điều kiện phù hợp.

### 11.3. Biến đổi thuần dễ tái sắp xếp hơn

Giả sử hai phép biến đổi `normalize` và `encode` đều thuần. Ta có thể hợp thành `encode(normalize(x))` và thay implementation theo các quy tắc đã chứng minh mà không lo callback ghi I/O hoặc sửa biến bên ngoài. Nhưng **thứ tự của hai phép biến đổi vẫn quan trọng nếu chúng không giao hoán**; purity không cho phép tùy ý đảo mọi phép toán.

## 12. Parallel execution và thứ tự quan sát được

Một ordered source có thể được xử lý song song:

~~~java
List<Integer> values = List.of(1, 2, 3, 4);

List<Integer> squares = values.parallelStream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]
~~~

Hàm `map` có thể thực thi trên các worker khác nhau, nhưng `toList()` giữ **encounter order** của List. Thứ tự **thực thi** và thứ tự **kết quả** là hai thuộc tính khác nhau.

~~~java
values.parallelStream().forEach(System.out::println);
// Không cam kết in theo 1, 2, 3, 4.
~~~

Khi side effect được đưa vào `forEach`, thứ tự stdout có thể thay đổi. Nếu cần thứ tự terminal action, `forEachOrdered` trên ordered stream quy định thứ tự ấy, nhưng **không khiến mọi thao tác trung gian tự động tuần tự** và có thể có chi phí phối hợp.

### 12.1. Không chia sẻ mutable accumulator

~~~java
List<Integer> shared = new java.util.ArrayList<>();

// KHÔNG AN TOÀN: nhiều thread sửa cùng ArrayList.
// values.parallelStream().forEach(shared::add);

List<Integer> safe = values.parallelStream()
    .map(n -> n * 2)
    .toList();
~~~

Ngay cả `Collections.synchronizedList` chỉ bảo vệ từng `add`, không tự bảo toàn encounter order của các callback hoặc làm một phép tính có side effect trở thành pure.

### 12.2. Associativity giúp song song nhưng không đồng nghĩa giao hoán

~~~text
Associativity: (a op b) op c = a op (b op c)
Commutativity: a op b = b op a
~~~

Nối chuỗi kết hợp nhưng không giao hoán: `"A"+"B"` khác `"B"+"A"`. Một reduction trên ordered stream phải giữ thứ tự phân đoạn nếu kết quả yêu cầu `"ABC"`; không thể đảo các đoạn tùy ý.

Các phép toán số thực còn phải xét làm tròn, overflow và tính tái lập, như đã minh họa.

## 13. Thời gian và tính ngẫu nhiên: biến trạng thái ngoài thành dữ liệu

Thời gian và random thường làm một hàm “trông như tính toán” thực ra phụ thuộc vào lịch sử thực thi.

~~~java
static boolean isExpired(java.time.Instant expiresAt) {
    return java.time.Instant.now().isAfter(expiresAt);
}
~~~

Với cùng `expiresAt`, kết quả có thể đổi theo thời gian. Một cách tách tốt hơn:

~~~java
import java.time.Instant;

static boolean isExpired(Instant now, Instant expiresAt) {
    return now.isAfter(expiresAt);
}
~~~

**Lớp biên** nhận `Instant.now()` hoặc `clock.instant()` rồi truyền giá trị thời điểm vào **functional core**. `Instant` là immutable; với cùng `(now,expiresAt)`, phép so cho cùng kết quả.

### 13.1. Truyền `Clock` không tự làm hàm thuần

~~~java
static boolean check(java.time.Clock clock, Instant expiresAt) {
    return clock.instant().isAfter(expiresAt);
}
~~~

Tiêm `Clock` giúp **test dễ hơn** (dùng `Clock.fixed`), nhưng `clock.instant()` có thể đổi giữa hai lần gọi nếu clock chạy theo thời gian thực. Hợp đồng của `check(clock,expiresAt)` vì thế **không trở thành thuần chỉ vì dependency được tiêm bằng tham số**.

Để có một phép tính thuần thực sự, boundary phải **đọc thời gian thành một giá trị cố định** rồi truyền `Instant now`, không truyền object cung cấp thời gian động vào core.

### 13.2. Random cũng có trạng thái

~~~java
static int randomDiscount() {
    return new java.util.Random().nextInt(10);
}
~~~

Hàm không được xác định chỉ bởi input (vốn không có). Dùng `new Random(seed)` trong từng lời gọi có thể cho kết quả tái lập theo seed trong một implementation, nhưng `Random` object bên trong bản thân là **stateful**, mỗi lần `nextInt` tiến trạng thái.

Thiết kế có trạng thái explicit:

~~~text
nextRandom : GeneratorState -> (GeneratedValue, NextGeneratorState)
~~~

Khi mọi state và seed là **dữ liệu đầu vào/đầu ra được mô hình hóa**, phép biến đổi có thể được reasoning như một pure state transition. Đây là nền tảng liên hệ với **State monad** hoặc functional state passing; không cần biến toàn bộ ứng dụng thành một ngôn ngữ thuần hàm để áp dụng.

### 13.3. Bắt đầu từ giá trị thay vì service

| Nhu cầu | Boundary effect | Pure core |
| --- | --- | --- |
| Tính hết hạn | `clock.instant()` | `isExpired(now,expiresAt)` |
| Tính giá đơn hàng | Đọc catalog hiện tại | `quote(orderSnapshot,catalogSnapshot)` |
| Chọn mức ưu đãi ngẫu nhiên | Lấy số ngẫu nhiên có chính sách | `evaluateDiscount(randomValue,policy)` |
| Định dạng theo locale | Chọn locale cho request | `format(value,locale)` theo chính sách |
| Kiểm quyền | Đọc policy/roles hiện hành | `authorize(principalSnapshot,policySnapshot)` |

Đổi service thành **value snapshot** giúp phép tính dễ test, replay, memoize và kiểm tra các nhánh.

## 14. I/O boundary: functional core và imperative shell

Một kiến trúc thực dụng:

~~~text
HTTP / Scheduler / CLI
          |
          v
  IMPERATIVE SHELL
  - decode JSON
  - đọc clock
  - gọi database
  - lấy cấu hình
  - quản lý transaction
          |
          | các input snapshot bất biến
          v
    FUNCTIONAL CORE
  - validate quy tắc miền
  - map/filter/fold
  - tính giá, thuế, trạng thái
  - trả value hoặc error value
          |
          | kết quả được mô hình hóa
          v
  IMPERATIVE SHELL
  - encode response
  - ghi audit
  - lưu dữ liệu
  - phát event
~~~

Điều cốt lõi là **phụ thuộc có hướng**: core không tự gọi network, database, clock hay một global mutable singleton. Nó nhận dữ liệu đã chuẩn bị và trả **quyết định/giá trị**, còn shell chịu trách nhiệm hành động.

### 14.1. Ranh giới không bắt buộc phải là file hoặc module riêng

Có thể viết hai hàm trong cùng một class:

~~~java
static int calculate(int base, int bonus) {
    return Math.addExact(base, bonus);
}

static void printResult(int base, int bonus) {
    System.out.println(calculate(base, bonus));
}
~~~

`calculate` là phép tính giá trị; `printResult` là hàm có effect. Việc tách bằng **giao diện và trách nhiệm** quan trọng hơn tên thư mục `core`/`shell`.

### 14.2. API hiệu ứng có thể được mô tả như dữ liệu

Thay vì core trực tiếp gửi email:

~~~text
evaluate(order) -> Decision(
    invoice = ...,
    commands = [SendReceiptEmail(...)]
)
~~~

Shell thực thi các command sau khi có transaction hoặc policy phù hợp. Điều này giúp test quyết định **“có nên gửi email hay không”** mà không gửi email thật.

Tuy nhiên, tạo command không tự giải quyết exactly-once, retry hoặc transaction. Những thuộc tính đó vẫn thuộc biên thực thi.

## 15. Dependency injection khác đưa dependency thành giá trị

Hai phong cách thường gặp:

~~~java
// Tiêm dịch vụ, dễ fake trong test nhưng vẫn effectful:
static long price(String sku, PriceRepository repository) {
    return repository.findCurrentPrice(sku);
}
~~~

~~~java
// Truyền chính dữ liệu được snapshot:
static long price(String sku, java.util.Map<String, Long> prices) {
    Long result = prices.get(sku);
    if (result == null) {
        throw new IllegalArgumentException("Unknown SKU");
    }
    return result;
}
~~~

Ví dụ thứ hai có thể được coi là phép tính thuần khi `prices` là **map bất biến chứa các giá trị bất biến**, và không bị thay đổi trong suốt lời gọi. Nếu caller truyền một `HashMap` rồi luồng khác sửa trong lúc `get`, hàm không còn có hợp đồng ổn định.

### 15.1. Snapshot và quyền sở hữu đầu vào

~~~java
record CatalogSnapshot(java.util.Map<String, Long> centsBySku) {
    CatalogSnapshot {
        centsBySku = java.util.Map.copyOf(centsBySku);
    }
}
~~~

Khi key/value là `String`/`Long` bất biến, `Map.copyOf` cắt alias đối với cấu trúc Map. Nhưng nếu dữ liệu đang bị writer khác sửa **trong lúc** constructor copy, không có bảo đảm snapshot là một trạng thái atomic nhất quán.

Snapshot đúng phải có **giao thức chụp nhất quán** ở boundary: lock chung, transaction phù hợp, hoặc immutable reference đã publish an toàn.

### 15.2. Tách validation và normalization khỏi IO

~~~java
static String normalizeSku(String text) {
    String sku = text.strip().toUpperCase(java.util.Locale.ROOT);
    if (sku.isEmpty()) {
        throw new IllegalArgumentException("SKU trống");
    }
    return sku;
}
~~~

Hàm chuẩn hóa này dễ test bằng input cụ thể. Khi cần báo nhiều lỗi thay vì throw, có thể trả kiểu `Result` hoặc danh sách `ValidationIssue`. Không nên trộn `repository.save` vào cùng mapper rồi gọi nó là biến đổi thuần.

## 16. Kiểu kết quả tường minh: tổng hóa lỗi miền

Một lỗi miền dự kiến như **SKU không có trong catalog** không phải lỗi hạ tầng. Nó có thể được đưa thành một nhánh của kiểu tổng:

~~~java
sealed interface LookupOutcome permits Found, Missing {}

record Found(long cents) implements LookupOutcome {}
record Missing(String sku) implements LookupOutcome {}

static LookupOutcome lookup(
        String sku, java.util.Map<String, Long> centsBySku) {
    Long cents = centsBySku.get(sku);
    return cents == null
        ? new Missing(sku)
        : new Found(cents);
}
~~~

Caller phải xử lý hai trạng thái; không cần bắt exception từ một phép tính miền bình thường. Trong Java 17, `sealed interface` với `record` là cách diễn đạt kiểu **algebraic data type**; nó tương tự ý tưởng `Either`/`Result` trong các thư viện và ngôn ngữ FP.

### 16.1. `Optional<T>` chỉ phân biệt có hoặc không

~~~java
java.util.Optional<Long> maybePrice =
    java.util.Optional.ofNullable(centsBySku.get(sku));
~~~

Nếu API chỉ cần “có giá hay không”, Optional là đủ. Nhưng nếu phải phân biệt **SKU không tồn tại**, **catalog chưa tải**, **giá âm không hợp lệ** hoặc **database timeout**, một Optional.empty duy nhất thường không truyền đạt đủ thông tin.

### 16.2. Error value không thay lỗi hạ tầng

~~~text
Core:
  MissingSku("X") -> một nhánh kết quả miền hợp lệ

Shell:
  Database connection timeout -> lỗi truy cập dữ liệu/hạ tầng
~~~

Không nên catch mọi exception rồi trả `MissingSku` vì cách ấy khiến lỗi hệ thống bị hiểu thành thông tin sản phẩm không tồn tại.

### 16.3. Hợp thành các phép biến đổi có lỗi

~~~text
decode : Bytes -> Result<RawOrder, DecodeError>
validate : RawOrder -> Result<Order, ValidationError>
quote : (Order, CatalogSnapshot) -> QuoteOutcome
encode : Quote -> ResponseDto
~~~

Mỗi bước có input/output rõ, có thể dùng `map`/`flatMap` hoặc các phép nối tương đương để chuyển success và dừng khi error. Lợi ích của FP là **lỗi và dữ liệu được biểu diễn bằng kiểu**, không chỉ nằm ở convention ngầm.

## 17. Memoization, identity và side effect không mong muốn

Một wrapper cache có thể làm một hàm *trông* thuần:

~~~java
int cachedValue = cache.computeIfAbsent(key, k -> expensive(k));
~~~

Nhưng cần đặt các câu hỏi:

- `key` có thật sự chứa đủ thông tin làm thay đổi kết quả của `expensive`?
- Key/value có immutable không?
- `expensive` có đọc clock, database live, hoặc ghi log bắt buộc không?
- Kết quả có yêu cầu **mỗi lần trả object mới** không?
- Nếu mapper throw, cache có chính sách retry giống yêu cầu không?
- Cache có giữ bộ nhớ vô hạn hoặc làm tăng latency khi nhiều luồng cùng miss không?

### 17.1. Cache thay đổi số lần effect

~~~java
static int counted(java.util.concurrent.atomic.AtomicInteger calls) {
    calls.incrementAndGet();
    return 7;
}
~~~

Nếu chỉ thực thi một lần rồi cache kết quả, tổng số lần `calls.incrementAndGet()` thay đổi. Bởi vậy, memoization **không bảo toàn ngữ nghĩa** của một API mà caller có quyền dựa vào side effect đó.

### 17.2. Cache thành công không có nghĩa transaction thành công

Nếu tính toán có một bước ghi database và bước sau ném lỗi, cache có thể không lưu entry nhưng database đã bị thay đổi. Retry có thể lặp side effect. **Exactly-once** cần giao thức idempotency, transaction hoặc cơ chế điều phối tương ứng, không thể được đảm bảo chỉ bằng `computeIfAbsent`.

## 18. Compiler, JVM và tự do tối ưu hóa

JVM có thể thực hiện **JIT compilation**, *escape analysis*, inlining, tối ưu biểu thức, loại bỏ allocation trong điều kiện phù hợp và các tối ưu khác khi chúng tương thích **Java Memory Model và ngữ nghĩa quan sát được**.

Ta không được suy rằng:

~~~java
int x = f(10);
int y = f(10);
~~~

**chắc chắn** gọi body của `f` đúng hai lần ở mức machine instructions nếu `f` có thể được tối ưu và không có side effect liên quan. Ngược lại, cũng **không được giả định JIT chắc chắn cache kết quả** của mọi hàm thuần.

### 18.1. Ngôn ngữ xác định phạm vi phép biến đổi hợp lệ

Các tối ưu hợp lệ phải giữ đúng hành vi theo Java spec: exception có thể quan sát được, thứ tự side effect quan trọng, memory model xác định ràng buộc giữa thread. JVM không có quyền xóa việc ghi ra console chỉ vì giá trị return không đổi.

### 18.2. Phân biệt benchmark với test nghiệp vụ

Test chức năng thường khẳng định:

~~~text
f(input) == expectedValue
source state unchanged
no unintended I/O
error branch correct
~~~

Benchmark quan tâm:

~~~text
CPU time, allocations, GC, throughput, p95/p99 latency,
contention, cache hit/miss và bộ nhớ giữ lại
~~~

Không dùng “chạy nhanh hơn” làm lý do để bỏ qua correctness; cũng không dùng “pure theo mô hình” làm lời cam kết rằng độ trễ không bao giờ thay đổi.

## 19. Concurrency: bất biến, safe publication và state ẩn

Immutable data giúp nhiều thread đọc chung dễ hơn, nhưng **không tự đảm bảo toàn bộ ứng dụng thread-safe**.

~~~java
record Amount(long cents) {}

static Amount add(Amount left, Amount right) {
    return new Amount(Math.addExact(left.cents(), right.cents()));
}
~~~

Hai instance `Amount` chỉ chứa primitive và không có mutation; nhiều thread có thể gọi `add` mà không cần khóa cho chính phép tính, miễn dữ liệu đầu vào được truyền và publish theo những quy tắc bình thường của Java.

### 19.1. Mutable object được bao trong record vẫn nguy hiểm

~~~java
record Context(java.util.Map<String, String> settings) {}
~~~

Một thread có thể sửa `settings` trong lúc thread khác đọc. Record không tự copy Map. Cần bất biến sâu vừa đủ, publication an toàn hoặc cơ chế đồng bộ nếu bản chất model cho phép cập nhật.

### 19.2. `volatile` không biến nhiều field thành một snapshot atomic

~~~java
final class Rates {
    volatile long taxBps;
    volatile long version;
}
~~~

Hai field volatile riêng không bảo đảm việc đọc `(taxBps,version)` ở hai lần truy cập khác nhau sẽ cùng một phiên bản logic. Một lựa chọn là publish **một immutable record** qua `AtomicReference`:

~~~java
record RatesSnapshot(long version, long taxBps) {}

java.util.concurrent.atomic.AtomicReference<RatesSnapshot> current =
    new java.util.concurrent.atomic.AtomicReference<>(
        new RatesSnapshot(1, 800)
    );

RatesSnapshot snapshot = current.get();
~~~

Reader nhận một cặp dữ liệu của một snapshot đã publish. Việc chuyển từ version 1 sang 2 được thực hiện bằng **thay reference tới object mới**, không sửa hai field tách rời.

### 19.3. Ràng buộc giữa determinism và scheduler

Một pure calculation trên input immutable cho cùng giá trị về mô hình, dù chạy ở thread nào. Nhưng nếu computation phụ thuộc thứ tự cập nhật một bộ đếm chung, lock, `ThreadLocal`, hoặc làm phép cộng `double` theo nhóm khác nhau, kết quả có thể phụ thuộc lịch chạy.

Khi đó cần xác định **giữ thứ tự**, **dùng phép reduce đúng luật**, hoặc **đưa state thành tham số có phiên bản**, thay vì chỉ thêm synchronized vào mọi chỗ.

## 20. Các mức hợp đồng quan sát: chọn đủ chặt, không giả định quá mức

Một hệ thống có thể có các mức yêu cầu khác nhau:

| Mức | Yêu cầu | Ví dụ |
| --- | --- | --- |
| Giá trị miền | Cùng input cho cùng nội dung kết quả | Tổng tiền theo snapshot giá |
| Lỗi miền | Cùng input phân nhánh success/error giống nhau | Missing SKU được biểu diễn rõ |
| Không rò mutation | Không sửa input hoặc output đã publish | Immutable DTO/report |
| Thứ tự observable | Output hoặc sự kiện có order đã định nghĩa | Báo cáo sort theo khóa |
| Tài nguyên/SLA | Không vượt memory/latency budget | p99 latency và max heap |
| Tác dụng phụ I/O | Giao dịch/retry/idempotency đúng | Không gửi hóa đơn lặp |
| Bảo mật | Không tiết lộ dữ liệu hay phụ thuộc side channel ngoài quy định | Không để cache trả dữ liệu sai tenant |

Không phải mọi pure core phải tự đảm bảo tất cả những điều này. Nhưng **kiến trúc toàn hệ thống** cần chỉ rõ lớp nào chịu trách nhiệm mỗi cam kết.

### 20.1. Side channel có thể mở rộng phạm vi quan sát

Trong hệ thống nhạy cảm, thời gian xử lý, lượng bộ nhớ, mẫu truy cập cache hoặc phản hồi lỗi đôi khi làm lộ thông tin. Một thuật toán “cùng giá trị trả về” chưa chắc phù hợp với yêu cầu **constant-time** hoặc bảo mật chống timing side channel.

Do đó, không nên suy từ purity của domain function rằng mọi kênh quan sát ở mức bảo mật đều được kiểm soát. Các yêu cầu như constant-time cần **thiết kế chuyên biệt và đánh giá riêng**, không chỉ test equality của output.

### 20.2. Tính thuần khiết là công cụ chia nhỏ độ phức tạp

Ta cố gắng đặt **số lượng nhỏ những điểm effectful được đặt tên rõ** xung quanh một core gồm nhiều hàm trên giá trị bất biến. Điều này giảm số trạng thái cần suy luận đồng thời, cho phép test core bằng ví dụ đơn giản và test shell bằng fake/integration tests.

## 21. Case study Java 17: báo giá thuần và vỏ thực thi có hiệu ứng

### 21.1. Bài toán

Một ứng dụng bán hàng nhận giỏ hàng, đọc bảng giá hiện tại và tính báo giá:

- Mỗi dòng có `sku`, `quantity`.
- Bảng giá có một **revision** và map `SKU -> giá đơn vị tính bằng đơn vị tiền nhỏ nhất`.
- Chính sách giảm giá và thuế được biểu diễn theo **basis point** (`10000` bps = 100%).
- Tổng tiền tính bằng `BigInteger` để không bị overflow khi cộng nhiều dòng hoặc nhân số lượng.
- **Giảm giá** áp vào subtotal; **thuế** tính trên số tiền **sau giảm giá**.
- Mọi phép chia cho `10000` dùng **làm tròn xuống cho số không âm** theo quy tắc minh họa.
- SKU không có trong catalog là **kết quả miền `MissingSku`**, không bị đổi thành một tổng tiền mặc định.
- `quote` phải không đọc clock, database, `System.out`, không sửa input, không phụ thuộc số lần gọi.
- `handle` có thể gọi nguồn dữ liệu hiện tại và ghi audit, nên là **imperative shell**, không được ngụy trang là pure.

Luồng xử lý:

~~~text
       Mutable HTTP/Repository data
                   |
          adapter + validation
                   |
                   v
     OrderSnapshot, PricingSnapshot
            (immutable values)
                   |
                   v
          quote(order, catalog)
          PURE FUNCTIONAL CORE
                   |
            +------+-------+
            |              |
            v              v
          Quoted       MissingSku
            |              |
            +------+-------+
                   |
                   v
        HTTP/Audit/Persistence Shell
~~~

### 21.2. Chương trình hoàn chỉnh

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class PureExecutionBoundaryDemo {

    private static final BigInteger BPS =
        BigInteger.valueOf(10_000L);

    // Input model: immutable line.
    record OrderLine(String sku, int quantity) {
        OrderLine {
            sku = Objects.requireNonNull(sku, "sku")
                .strip()
                .toUpperCase(Locale.ROOT);
            if (sku.isEmpty() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }

    // Không giữ mutable List của caller.
    record OrderSnapshot(List<OrderLine> lines) {
        OrderSnapshot {
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
        }
    }

    // Chính sách và giá là một value snapshot duy nhất.
    record PricingSnapshot(
        String revision,
        Map<String, BigInteger> unitPriceCents,
        int discountBps,
        int taxBps
    ) {
        PricingSnapshot {
            revision = Objects.requireNonNull(revision, "revision");
            Objects.requireNonNull(unitPriceCents, "unitPriceCents");

            if (revision.isBlank()
                    || discountBps < 0 || discountBps > 10_000
                    || taxBps < 0 || taxBps > 10_000) {
                throw new IllegalArgumentException("Invalid policy");
            }

            for (Map.Entry<String, BigInteger> entry :
                    unitPriceCents.entrySet()) {
                String sku = Objects.requireNonNull(
                    entry.getKey(), "price sku"
                );
                BigInteger cents = Objects.requireNonNull(
                    entry.getValue(), "unit cents"
                );
                if (sku.isEmpty()
                        || !sku.equals(sku.strip().toUpperCase(Locale.ROOT))
                        || cents.signum() < 0) {
                    throw new IllegalArgumentException("Invalid price entry");
                }
            }

            // String/BigInteger là immutable; copy Map cắt alias.
            unitPriceCents = Map.copyOf(unitPriceCents);
        }
    }

    record Quote(
        String revision,
        BigInteger subtotalCents,
        BigInteger discountCents,
        BigInteger taxCents,
        BigInteger totalCents
    ) {
        Quote {
            Objects.requireNonNull(revision, "revision");
            Objects.requireNonNull(subtotalCents, "subtotalCents");
            Objects.requireNonNull(discountCents, "discountCents");
            Objects.requireNonNull(taxCents, "taxCents");
            Objects.requireNonNull(totalCents, "totalCents");
        }
    }

    // Lỗi nghiệp vụ là một nhánh giá trị.
    sealed interface QuoteOutcome permits Quoted, MissingSku {}

    record Quoted(Quote quote) implements QuoteOutcome {
        Quoted {
            Objects.requireNonNull(quote, "quote");
        }
    }

    record MissingSku(String sku) implements QuoteOutcome {
        MissingSku {
            Objects.requireNonNull(sku, "sku");
        }
    }

    // Pure core: input gồm hai immutable value snapshots.
    static QuoteOutcome quote(
            OrderSnapshot order,
            PricingSnapshot catalog) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(catalog, "catalog");

        BigInteger subtotal = BigInteger.ZERO;

        for (OrderLine line : order.lines()) {
            BigInteger unit =
                catalog.unitPriceCents().get(line.sku());

            if (unit == null) {
                return new MissingSku(line.sku());
            }

            BigInteger lineTotal = unit.multiply(
                BigInteger.valueOf(line.quantity())
            );
            subtotal = subtotal.add(lineTotal);
        }

        // Chính sách chỉ dùng số không âm, chia lấy phần nguyên.
        BigInteger discount = subtotal
            .multiply(BigInteger.valueOf(catalog.discountBps()))
            .divide(BPS);

        BigInteger afterDiscount = subtotal.subtract(discount);
        BigInteger tax = afterDiscount
            .multiply(BigInteger.valueOf(catalog.taxBps()))
            .divide(BPS);

        BigInteger total = afterDiscount.add(tax);

        return new Quoted(new Quote(
            catalog.revision(),
            subtotal,
            discount,
            tax,
            total
        ));
    }

    // Hai interface ghi rõ các effect của lớp ngoài.
    interface PricingSource {
        PricingSnapshot current();
    }

    interface AuditSink {
        void record(QuoteOutcome outcome);
    }

    // Imperative shell: đọc nguồn live và phát sinh I/O/audit.
    static QuoteOutcome handle(
            OrderSnapshot order,
            PricingSource source,
            AuditSink audit) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(audit, "audit");

        PricingSnapshot captured = Objects.requireNonNull(
            source.current(), "pricing snapshot"
        );

        QuoteOutcome result = quote(order, captured);
        audit.record(result);
        return result;
    }

    public static void main(String[] args) {
        // Mô phỏng mutable data ở ranh giới request.
        List<OrderLine> draft = new ArrayList<>(List.of(
            new OrderLine(" java ", 2),
            new OrderLine("FP", 1)
        ));

        OrderSnapshot order = new OrderSnapshot(draft);

        Map<String, BigInteger> livePrices = new HashMap<>();
        livePrices.put("JAVA", BigInteger.valueOf(10_000));
        livePrices.put("FP", BigInteger.valueOf(5_000));

        PricingSnapshot catalog = new PricingSnapshot(
            "v1", livePrices, 1_000, 800
        );

        QuoteOutcome first = quote(order, catalog);
        QuoteOutcome second = quote(order, catalog);

        System.out.println(first.equals(second)); // true

        if (first instanceof Quoted priced) {
            System.out.println(priced.quote().subtotalCents());
            // 25000
            System.out.println(priced.quote().discountCents());
            // 2500
            System.out.println(priced.quote().taxCents());
            // 1800
            System.out.println(priced.quote().totalCents());
            // 24300
        }

        // Caller sửa nguồn sau khi snapshot đã được tạo.
        draft.clear();
        livePrices.put("JAVA", BigInteger.valueOf(99_000));

        System.out.println(quote(order, catalog).equals(first));
        // true: snapshot không đổi.

        // Shell làm điều không thuộc pure core: ghi audit.
        QuoteOutcome handled = handle(
            order,
            () -> catalog,
            outcome -> System.out.println("AUDIT: " + outcome)
        );
        System.out.println(handled.equals(first)); // true
    }
}
~~~

### 21.3. Kiểm tra phép tính số học bằng tay

Các dòng:

~~~text
JAVA: 2 × 10.000 = 20.000
FP:   1 ×  5.000 =  5.000
subtotal          = 25.000
discount 10%      =  2.500
after discount    = 22.500
tax 8%            =  1.800
total             = 24.300
~~~

Trong chương trình, các con số là **đơn vị tiền nhỏ nhất** theo chính sách minh họa, không mặc định thuộc loại tiền tệ nào. Phép nhân, cộng và chia trên `BigInteger` có giá trị số nguyên chính xác theo quy tắc được chọn.

### 21.4. Biên snapshot: đủ cho mô hình hiện tại, không giải quyết mọi concurrency

`OrderSnapshot` nhận `List<OrderLine>` rồi `List.copyOf`; `OrderLine` chứa `String` và `int` bất biến. `PricingSnapshot` bảo vệ map giá bằng `Map.copyOf`; key là `String`, value là `BigInteger` đều bất biến.

Nhờ đó, **sau khi snapshot được tạo thành công**, việc sửa `draft` hay `livePrices` không thay đổi kết quả của `quote(order,catalog)`.

Tuy nhiên, nếu một thread khác sửa `draft` **ngay trong khi** constructor đang copy, hoặc sửa `livePrices` khi constructor kiểm tra và copy, có thể gặp lỗi traversal hoặc snapshot không nhất quán. Trong hệ thống thực, adapter phải tạo input snapshot dưới **giao thức lock/transaction/immutable publication** phù hợp.

### 21.5. Ranh giới exception

Constructor báo lỗi bằng `IllegalArgumentException` khi dữ liệu không hợp lệ; `quote` trả `MissingSku` cho trường hợp sản phẩm chưa có giá. Đây là hai lựa chọn minh họa:

- **Invariant sai khi tạo model:** fail fast trong constructor.
- **Lỗi miền dự kiến ở phép báo giá:** trả nhánh kết quả `MissingSku`.

Trong production, có thể dùng `Result<OrderSnapshot,ValidationErrors>` để tích lũy lỗi validation thay vì ném exception. Lỗi database/HTTP vẫn phải được phân biệt với hai loại trên.

### 21.6. Quy tắc “không ghi audit” nằm đúng chỗ

`quote` không nhận `AuditSink`, không gọi `System.out` và không đếm số lần thực thi. `handle` gọi `source.current()` rồi `audit.record(result)`; caller có thể quan sát những hiệu ứng đó.

Nếu hệ thống cần audit **chỉ sau khi transaction commit**, hay audit **đúng một lần**, phải thay đổi workflow của shell. `quote` thuần không tự đảm bảo thứ tự commit, rollback hoặc cơ chế giao nhận audit.

### 21.7. Memoization được phép ở đâu?

Có thể memoize `quote` theo `(OrderSnapshot,PricingSnapshot)` với **key/value bất biến** và giới hạn bộ nhớ được thiết kế. Không nên memoize `handle` rồi bỏ các lần gọi `source.current()` hoặc `audit.record`: làm vậy sẽ thay đổi hành vi I/O theo hợp đồng.

Nếu trong ứng dụng `revision` được coi là định danh duy nhất của bảng giá, vẫn cần bảo đảm `revision` **không bị dùng lại cho nội dung khác**. Case study chứa cả map giá trong snapshot nên kiểm theo **giá trị thực**, không chỉ string revision.

## 22. Kiểm thử Java 17/JUnit: giá trị, mutation và hiệu ứng

Với một pure core, test không nên chỉ xác nhận tổng tiền đúng. Một bộ kiểm thử tốt còn xem:

1. Cùng input snapshot cho **cùng value outcome**.
2. Lời gọi không thay đổi input.
3. Output không giữ mutable alias từ dữ liệu đã chụp.
4. Khi dữ liệu nguồn **sau khi chụp** bị sửa, kết quả trên snapshot cũ **không đổi**.
5. Lỗi miền được biểu diễn đúng, không gây side effect.
6. Shell được test độc lập bằng fake source/audit.
7. Các trường hợp biên như list rỗng, số lớn và làm tròn có quy tắc rõ.

Ví dụ dưới giả định lớp test nằm **cùng package** với `PureExecutionBoundaryDemo`, dùng JUnit Jupiter 5 đã được cấu hình trong dự án.

### 22.1. Bộ kiểm thử JUnit minh họa

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class PureExecutionBoundaryDemoTest {

    private static PureExecutionBoundaryDemo.OrderSnapshot order() {
        return new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of(
                new PureExecutionBoundaryDemo.OrderLine("java", 2),
                new PureExecutionBoundaryDemo.OrderLine("FP", 1)
            )
        );
    }

    private static PureExecutionBoundaryDemo.PricingSnapshot catalog() {
        return new PureExecutionBoundaryDemo.PricingSnapshot(
            "v1",
            Map.of(
                "JAVA", BigInteger.valueOf(10_000),
                "FP", BigInteger.valueOf(5_000)
            ),
            1_000,
            800
        );
    }

    private static PureExecutionBoundaryDemo.Quote value(
            PureExecutionBoundaryDemo.QuoteOutcome outcome) {
        return ((PureExecutionBoundaryDemo.Quoted) outcome).quote();
    }

    @Test
    void expectedFinancialValues() {
        var quote = value(PureExecutionBoundaryDemo.quote(
            order(), catalog()
        ));

        assertEquals(BigInteger.valueOf(25_000),
            quote.subtotalCents());
        assertEquals(BigInteger.valueOf(2_500),
            quote.discountCents());
        assertEquals(BigInteger.valueOf(1_800),
            quote.taxCents());
        assertEquals(BigInteger.valueOf(24_300),
            quote.totalCents());
    }

    @Test
    void sameValueSnapshotsProduceEqualOutcomes() {
        var a = PureExecutionBoundaryDemo.quote(order(), catalog());
        var b = PureExecutionBoundaryDemo.quote(order(), catalog());

        assertEquals(a, b);
        // Không yêu cầu cùng identity; Quote là value object.
    }

    @Test
    void mutableSourceChangesDoNotChangeOldSnapshots() {
        var mutableLines = new ArrayList<>(List.of(
            new PureExecutionBoundaryDemo.OrderLine("JAVA", 2)
        ));
        var mutablePrices = new HashMap<String, BigInteger>();
        mutablePrices.put("JAVA", BigInteger.valueOf(10_000));

        var capturedOrder =
            new PureExecutionBoundaryDemo.OrderSnapshot(mutableLines);
        var capturedCatalog =
            new PureExecutionBoundaryDemo.PricingSnapshot(
                "v1", mutablePrices, 0, 0
            );

        var before = PureExecutionBoundaryDemo.quote(
            capturedOrder, capturedCatalog
        );
        mutableLines.clear();
        mutablePrices.put("JAVA", BigInteger.valueOf(99_000));

        var after = PureExecutionBoundaryDemo.quote(
            capturedOrder, capturedCatalog
        );
        assertEquals(before, after);
        assertEquals(BigInteger.valueOf(20_000),
            value(after).totalCents());
    }

    @Test
    void resultCollectionCannotBeChangedThroughSnapshot() {
        var captured = order();

        assertThrows(UnsupportedOperationException.class,
            () -> captured.lines().clear());
        assertEquals(2, captured.lines().size());
    }

    @Test
    void missingSkuIsAnExplicitDomainOutcome() {
        var unknown = new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of(new PureExecutionBoundaryDemo.OrderLine(
                "UNKNOWN", 1
            ))
        );

        assertEquals(
            new PureExecutionBoundaryDemo.MissingSku("UNKNOWN"),
            PureExecutionBoundaryDemo.quote(unknown, catalog())
        );
    }

    @Test
    void emptyOrderHasZeroTotal() {
        var empty = new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of()
        );

        var quote = value(PureExecutionBoundaryDemo.quote(
            empty, catalog()
        ));
        assertEquals(BigInteger.ZERO, quote.totalCents());
        assertEquals(BigInteger.ZERO, quote.taxCents());
    }

    @Test
    void largeIntegerArithmeticDoesNotOverflowLong() {
        BigInteger huge = BigInteger.TEN.pow(40);
        var prices = new PureExecutionBoundaryDemo.PricingSnapshot(
            "huge", Map.of("X", huge), 0, 0
        );
        var large = new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of(new PureExecutionBoundaryDemo.OrderLine(
                "X", Integer.MAX_VALUE
            ))
        );

        var actual = value(PureExecutionBoundaryDemo.quote(
            large, prices
        ));

        assertEquals(
            huge.multiply(BigInteger.valueOf(Integer.MAX_VALUE)),
            actual.totalCents()
        );
    }

    @Test
    void discountAndTaxUseDeclaredIntegerRoundingPolicy() {
        var one = new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of(new PureExecutionBoundaryDemo.OrderLine("X", 1))
        );
        var prices = new PureExecutionBoundaryDemo.PricingSnapshot(
            "round",
            Map.of("X", BigInteger.valueOf(11)),
            3_333,
            800
        );

        var result = value(PureExecutionBoundaryDemo.quote(
            one, prices
        ));

        // 11 × 3333 / 10000 = floor(3.6663) = 3
        // net = 8; tax = floor(8 × 800 / 10000) = 0
        assertEquals(BigInteger.valueOf(3),
            result.discountCents());
        assertEquals(BigInteger.valueOf(8),
            result.totalCents());
    }

    @Test
    void shellEffectsAreExplicitAndCoreDoesNotPerformThem() {
        var loadCalls = new AtomicInteger();
        var auditCalls = new AtomicInteger();

        PureExecutionBoundaryDemo.PricingSource source = () -> {
            loadCalls.incrementAndGet();
            return catalog();
        };

        PureExecutionBoundaryDemo.AuditSink audit =
            outcome -> auditCalls.incrementAndGet();

        var first = PureExecutionBoundaryDemo.quote(
            order(), catalog()
        );
        var second = PureExecutionBoundaryDemo.handle(
            order(), source, audit
        );

        assertEquals(first, second);
        assertEquals(1, loadCalls.get());
        assertEquals(1, auditCalls.get());
    }

    @Test
    void invalidInputFailsDuringModelConstruction() {
        assertThrows(IllegalArgumentException.class,
            () -> new PureExecutionBoundaryDemo.OrderLine(" ", 1));
        assertThrows(IllegalArgumentException.class,
            () -> new PureExecutionBoundaryDemo.OrderLine("X", 0));
        assertThrows(IllegalArgumentException.class,
            () -> new PureExecutionBoundaryDemo.PricingSnapshot(
                "v1", Map.of(), -1, 0
            ));
    }
}
~~~

### 22.2. Điều gì *không* được chứng minh bởi bộ test?

Các test trên **không** chứng minh:

- JVM không cấp phát object hay không chạy GC.
- Hai lần gọi `quote` dùng cùng một reference hoặc một số instruction CPU giống nhau.
- Hệ thống HTTP/database có transaction hoặc exactly-once audit.
- Dữ liệu nguồn đang bị luồng khác sửa trong lúc snapshot được tạo vẫn nhất quán.
- Mọi lịch thực thi đa luồng không bao giờ có race ở tầng hạ tầng.
- Chi phí runtime nằm dưới SLA hoặc bộ nhớ không tăng.

Những tính chất ấy có **hợp đồng và công cụ kiểm tra riêng**: integration testing, stress/concurrency reasoning, profiler, benchmark, transaction tests hoặc phân tích bảo mật.

### 22.3. Oracle phải độc lập với actual

Một assertion:

~~~java
var result = PureExecutionBoundaryDemo.quote(order(), catalog());
assertEquals(result, result);
~~~

không đem lại bằng chứng hữu ích. Nó chỉ so một object với chính nó. Cần expected **tính bằng tay** hoặc theo một reference implementation độc lập, như `24_300` ở ví dụ báo giá.

### 22.4. Kiểm input không bị sửa

Với `OrderSnapshot` chứa `Line` immutable, caller không thể sửa cấu trúc trong lúc dùng nó. Nhưng với API nhận trực tiếp một `List<MutableOrderLine>`, test cần:

~~~text
snapshot trạng thái nguồn theo immutable DTO
gọi hàm
so từng trường và thứ tự nguồn trước/sau
thay nguồn sau lời gọi
đảm bảo kết quả đã công bố không đổi
~~~

Một test `before = source` rồi so `before.equals(source)` có thể pass kể cả source bị sửa, vì hai biến giữ **cùng reference**.

## 23. Property-based và metamorphic testing cho pure core

Kiểm thử ví dụ hữu ích nhưng khó bao phủ mọi số lượng và mọi tổ hợp SKU. Property-based testing sinh nhiều dữ liệu hợp lệ; metamorphic testing kiểm **quan hệ phải đúng** khi biến đổi đầu vào.

### 23.1. Property: cùng giá trị thì cùng kết quả

~~~text
For all valid OrderSnapshot o, PricingSnapshot p:
  quote(o,p) == quote(o,p)
  quote(copyByValue(o), copyByValue(p)) == quote(o,p)
~~~

Đây là **giá trị equality**, không buộc `==` về identity. Test cần tạo các object khác instance nhưng có cùng nội dung để phát hiện một implementation vô tình dựa vào reference identity.

### 23.2. Property: thay nguồn mutable sau snapshot không ảnh hưởng kết quả

~~~text
given mutableOrder, mutablePrices
  o = snapshot(mutableOrder)
  p = snapshot(mutablePrices)
  before = quote(o,p)

when
  mutate mutableOrder
  mutate mutablePrices

then
  quote(o,p) == before
~~~

Nếu phép tính đọc global current prices thay vì chính `PricingSnapshot` được truyền vào, property này có thể giúp phát hiện sự phụ thuộc ẩn.

### 23.3. Property: cộng dòng hàng theo bất kỳ thứ tự nào

Với case study này, `Quote` chỉ lưu các tổng theo giá và revision, **không lưu thứ tự dòng**. Nếu mọi SKU tồn tại trong catalog:

~~~text
quote(permutation(order.lines), catalog)
  == quote(order.lines, catalog)
~~~

Điều này hợp lệ vì:

- Subtotal dùng cộng `BigInteger` chính xác.
- Discount và tax tính sau khi có subtotal.
- Không áp dụng rounding ở từng dòng.

**Giới hạn:** nếu một SKU thiếu, nhánh `MissingSku` trả **SKU thiếu đầu tiên theo thứ tự dòng**. Khi có nhiều SKU thiếu, đảo dòng có thể làm đổi `MissingSku`. Vì vậy property trên phải **giới hạn ở input mọi SKU hợp lệ**, hoặc định nghĩa lại policy lỗi để trả danh sách SKU thiếu đã sắp xếp.

### 23.4. Metamorphic relation: thêm một dòng khi chưa có discount/tax

Nếu `discountBps=0`, `taxBps=0`, mọi SKU tồn tại, và bổ sung một dòng có giá `u`, số lượng `q`:

\[
\operatorname{total}(order+[line])
=\operatorname{total}(order)+u \times q.
\]

Khi có discount/tax với rounding theo **tổng**, quan hệ cộng đơn giản ấy không còn đúng cho mọi input: thêm một dòng có thể thay đổi **bước làm tròn chung**.

### 23.5. Kiểm luật mà không phụ thuộc timing

Các test về tính thuần khiết nên so **giá trị và state có thể quan sát** thay vì yêu cầu:

~~~text
quote phải luôn chạy dưới 1 ms
quote phải không tạo object
quote phải dùng đúng 1 thread
quote phải gọi lambda đúng N lần
~~~

Đây không phải các luật pure-function chung. Nếu hiệu năng/thread count là một phần SLA, phải có benchmark/operational tests riêng và ngưỡng phù hợp môi trường.

### 23.6. Mutation testing cho ranh giới thuần/không thuần

Một số *mutant* nhỏ đáng đưa vào kiểm:

| Implementation đúng | Mutant sai | Test có thể phát hiện |
| --- | --- | --- |
| `List.copyOf(lines)` | Giữ lại List mutable nguồn | Source-mutation snapshot test |
| `Map.copyOf(prices)` | Giữ map live | Price-mutation test |
| `quote` dùng `catalog` | Dùng global current price | Repeatability/snapshot test |
| `quote` không audit | Gọi audit trong mapper | Fake side-effect test |
| `Math`/`BigInteger` đúng | Tính bằng `double`, làm tròn sai | Numeric/large-input/rounding test |
| `MissingSku` khi thiếu | Trả tổng 0 mặc định | Error-branch test |
| `handle` audit đúng một lần | Audit hai lần | Shell call-count test |

Mutation testing không tự chứng minh mọi thuộc tính: có mutant tương đương về ngữ nghĩa, có mutant đặc thù aliasing cần viết thủ công. Giá trị chính là kiểm bộ test **có khả năng bắt những sai lệch hợp đồng mà ta quan tâm**.

## 24. Bảng ngộ nhận phổ biến về tính thuần khiết

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Một hàm trả cùng giá trị là pure.” | Còn phải xét logging, counter, mutation, I/O và phụ thuộc ẩn. |
| “Có cấp phát object nghĩa là không pure.” | Allocation là cơ chế runtime; tính thuần xét những gì được phép quan sát theo hợp đồng. |
| “Cấp phát không bao giờ là observable.” | Identity, memory limit, timing, profiler hay side channel có thể phân biệt cách thực thi. |
| “`final` làm object bất biến sâu.” | Final field ngăn gán lại reference; object con có thể mutable. |
| “`record` tự tạo deep immutable object.” | Record không tự deep-copy component như List/Map/array. |
| “Dùng Stream/lambda là thuần.” | Callback vẫn có thể gọi setter, ghi I/O hoặc đọc state ngoài. |
| “Không dùng vòng lặp mới được gọi là FP.” | Local mutation không thoát ra ngoài có thể triển khai hành vi thuần. |
| “Có exception thì không thể có tính thuần.” | Cần phân biệt hàm bộ phận, nhánh lỗi dự kiến và hiệu ứng exception; hợp đồng quan sát quyết định. |
| “Pure function luôn total.” | Một hàm có thể không xác định với một số input hoặc không kết thúc. |
| “Pure function luôn nhanh, không cần giới hạn tài nguyên.” | Không có cam kết hiệu năng/termination/memory từ riêng purity. |
| “Chỉ cần DI một `Clock` là hàm thuần.” | Gọi `Clock.instant()` trên clock chạy thực tế vẫn phụ thuộc thời gian. |
| “Dùng seed là mọi thao tác random thuần.” | PRNG mutable vẫn có state; cần đưa state/seed vào mô hình nhất quán. |
| “Chỉ cần bọc map bằng `Map.copyOf` là có snapshot sâu.” | Value chứa mutable object vẫn có thể bị thay đổi. |
| “Snapshot bất biến luôn atomic khi nguồn có luồng ghi.” | Cần cùng lock/transaction hoặc immutable publication. |
| “Dùng `ConcurrentHashMap` làm mọi phép tính được cache đều đúng.” | Key/value có thể mutable, dependency có thể thiếu, cache có thể stale. |
| “Memoization không bao giờ đổi hành vi.” | Có thể đổi identity, số lần effect, exception policy, tài nguyên hoặc freshness. |
| “Thay mọi `Optional.empty` bằng lỗi giúp kiểm soát hiệu ứng.” | Optional chỉ mô tả 0/1 value; lỗi miền và hạ tầng cần model riêng. |
| “Trong `map` luôn có đúng một lần callback mỗi phần tử.” | Lazy evaluation/short-circuit và một số tối ưu có thể bỏ những callback không cần thiết. |
| “`forEachOrdered` làm mọi bước song song chạy tuần tự.” | Nó kiểm thứ tự terminal action, không biến toàn pipeline thành một thread. |
| “Cộng số thực có thể đổi cách nhóm mà luôn đúng cùng bit.” | Floating-point không có tính kết hợp chính xác. |
| “Nếu hai phép tính bằng nhau trên `int` thì cũng bằng nhau với `addExact`.” | Một phép có wraparound, phép kia có thể ném exception. |
| “Một JUnit test pass chứng minh không có data race.” | Concurrency còn phụ thuộc các lịch chạy chưa được quan sát. |
| “Pure core tự bảo đảm đúng một lần ghi database.” | Transaction, idempotency và retry thuộc imperative shell. |
| “Nếu kết quả bằng nhau, timing side channel luôn vô hại.” | Hệ thống nhạy cảm cần chính sách bảo mật về timing riêng. |
| “Mọi tối ưu JVM đều có thể dự đoán từ source code.” | JIT và runtime được phép chọn chiến lược khác trong phạm vi hợp đồng ngôn ngữ. |

### 24.1. Câu hỏi quan trọng nhất khi review

Thay vì hỏi “đây là hàm thuần hay không?” như một nhãn tuyệt đối, hãy hỏi:

> **Trong phạm vi quan sát nào, phép tính này có thể được thay bằng kết quả của nó mà không thay đổi hành vi?**

Nếu câu trả lời phải loại trừ clock, network, mutation qua alias, identity, hoặc thứ tự hiệu ứng, hãy viết rõ **những điều kiện và giới hạn ấy**. Đó là cách dùng khái niệm tính thuần khiết một cách chính xác.

## 25. Bài tập thực hành có lời giải

### Bài 1 — Cùng return value, khác side effect

~~~java
static int f() { return 5; }

static int g() {
    System.out.println("called");
    return 5;
}
~~~

**Câu hỏi:** Có thể thay `g()` bằng `f()` ở mọi ngữ cảnh không?

**Lời giải:** Không. Nếu ngữ cảnh quan sát `stdout`, `g()` ghi một dòng còn `f()` không. Chúng cùng return value nhưng không observationally equivalent trong mô hình có console output.

### Bài 2 — Một phép tính sử dụng clock

~~~java
static boolean expired(Instant expiry) {
    return Instant.now().isAfter(expiry);
}
~~~

**Câu hỏi:** Làm sao tạo pure core?

**Lời giải:**

~~~java
static boolean expired(Instant now, Instant expiry) {
    return now.isAfter(expiry);
}
~~~

Lớp ngoài chụp `now` **một lần** rồi truyền vào core; `Instant` bất biến. Dùng `Clock` có thể cải thiện testability nhưng việc **gọi clock đang chạy bên trong core** vẫn là phụ thuộc thời gian.

### Bài 3 — Input ẩn qua cấu hình

Một method `tax(amount)` đọc `System.getenv("TAX_RATE")` mỗi lần. Vì sao không thuần theo chữ ký `amount -> total`?

**Lời giải:** Kết quả phụ thuộc môi trường ngoài `amount`; trong mô hình chương trình, giá trị cấu hình có thể khác giữa tiến trình/deploy hoặc sau khi thay policy. Chuyển chính **tax rate/policy snapshot** thành tham số tường minh, và thực hiện việc đọc cấu hình ở boundary.

### Bài 4 — Local mutation

~~~java
static List<Integer> doubled(List<Integer> values) {
    List<Integer> tmp = new ArrayList<>();
    for (int n : values) {
        tmp.add(n * 2);
    }
    return List.copyOf(tmp);
}
~~~

**Câu hỏi:** Có phải vì `tmp.add` mà hàm nhất định không thuần?

**Lời giải:** Không. `tmp` là mutable state **chỉ tồn tại trong lời gọi**, không bị chia sẻ hay rò reference, và output là list bất biến ở mức cấu trúc chứa `Integer` immutable. Với input ổn định, hàm không sửa nguồn. Cần phân biệt local implementation mutation với side effect observable.

### Bài 5 — Alias làm rò mutation

~~~java
static List<String> sort(List<String> input) {
    input.sort(String::compareTo);
    return input;
}
~~~

**Lời giải:** Hàm sửa nguồn do caller sở hữu và trả cùng reference. Nếu hợp đồng yêu cầu một bản đã sort nhưng không sửa input, hãy dùng `input.stream().sorted().toList()` và test trạng thái nguồn trước/sau.

### Bài 6 — Cấu trúc bất biến nhưng phần tử mutable

Cho `List<MutableItem>` và `.stream().toList()`. Sau khi tạo output, caller đổi field `quantity` của một `MutableItem` nguồn. Output có đổi không?

**Lời giải:** Có thể đổi, vì list output giữ **cùng reference phần tử**. `toList()` không deep-copy. Cần chuyển từng phần tử sang một immutable value object trước khi tạo list nếu yêu cầu snapshot.

### Bài 7 — Identity và memoization

~~~java
record P(int x) {}
static P p() { return new P(1); }
~~~

Nếu cache kết quả của `p()` rồi trả cùng object cho mọi lần gọi, điều gì có thể khác?

**Lời giải:** `.equals` của các record vẫn bằng nhau, nhưng phép so tham chiếu `a == b` có thể khác. Vì vậy memoization giữ ngữ nghĩa **theo giá trị** khi identity không thuộc hợp đồng; không tự khẳng định tương đương trong mọi context Java.

### Bài 8 — Một lỗi số học xác định

`Math.addExact(Integer.MAX_VALUE,1)` có thể được coi là tính toán không phụ thuộc trạng thái ngoài không?

**Lời giải:** Có, nó ném `ArithmeticException` theo input một cách xác định, không đọc clock hay sửa state ngoài. Nhưng nó không trả giá trị int thành công với input đó; cần phân biệt **thuần**, **total**, và việc **exception là hiệu ứng quan sát được**. Nếu API yêu cầu total, trả kiểu Result/Failure rõ.

### Bài 9 — Wraparound và checked arithmetic

So `Integer.MAX_VALUE+1` với `Math.addExact(Integer.MAX_VALUE,1)`.

**Lời giải:** Biểu thức `+` cho `Integer.MIN_VALUE` theo ngữ nghĩa Java; `addExact` ném `ArithmeticException`. Không được thay thế hai phép toán vì chúng khác hợp đồng trên input overflow.

### Bài 10 — Floating-point

~~~java
double a = 1e16, b = -1e16, c = 1;
~~~

**Câu hỏi:** `(a+b)+c` có luôn bằng `a+(b+c)` không?

**Lời giải:** Không. Thông thường chúng cho `1.0` và `0.0`. Phép cộng `double` không kết hợp chính xác; parallel reduction hoặc reassociation có thể làm khác giá trị theo cách nhóm.

### Bài 11 — Lazy stream

~~~java
long n = List.of(1,2,3).stream()
    .peek(System.out::println)
    .count();
~~~

**Câu hỏi:** Có thể dùng nó để bảo đảm in ba dòng không?

**Lời giải:** Không. Với nguồn có size biết được, `count()` có thể tính kết quả mà không traversal qua `peek`. Một side effect bắt buộc không nên nằm trong intermediate callback với kỳ vọng số lần thực thi cố định.

### Bài 12 — Short-circuit

`values.stream().anyMatch(x -> x > 10)` có bắt buộc kiểm tra tất cả phần tử không?

**Lời giải:** Không. Nó có thể dừng sau khi đã thấy phần tử phù hợp. Với predicate thuần, điều này không đổi kết quả boolean; với predicate ghi database hoặc cập nhật state, việc bỏ một số lần gọi thay đổi hiệu ứng.

### Bài 13 — Bất biến có đủ thread-safe?

~~~java
record Config(Map<String, String> values) {}
~~~

Hai luồng dùng chung `Config` có chắc an toàn nếu một luồng sửa map gốc không?

**Lời giải:** Không. Record giữ reference map; cần copy/immutable publication hoặc đồng bộ hóa. `Map.copyOf` bảo vệ cấu trúc nhưng không tạo atomic snapshot nếu nguồn đang bị thread khác sửa trong lúc copy.

### Bài 14 — Version và consistency

Một cache key là `(sku,version=3)` nhưng mapper đọc giá mới nhất của version 4. Cache có thể trả sai theo mô hình nào?

**Lời giải:** Phép tính phụ thuộc vào **giá thực tế được đọc**, không chỉ version key. Mapper phải tính từ **snapshot ứng với version 3** hoặc key phải chứa đúng snapshot đã dùng. Thread-safe map không sửa thiếu dependency.

### Bài 15 — `Optional` có đủ cho mọi lỗi?

Một repository có thể trả entity, không tìm thấy entity, hoặc lỗi database. Nên dùng `Optional<Entity>.empty()` cho cả hai tình huống cuối không?

**Lời giải:** Không. Empty có thể mô tả truy vấn thành công nhưng không thấy entity; lỗi database là hạ tầng cần báo qua exception/Result có hợp đồng. Không đổi lỗi thành vắng mặt chỉ để có return type gọn.

### Bài 16 — Functional core và shell

Một hàm vừa đọc bảng giá từ HTTP vừa tính tổng và gửi email. Hãy tách thành các bước.

**Lời giải:** Shell đọc **bảng giá snapshot**, giải mã/validate input, gọi `quote(orderSnapshot,pricingSnapshot)` thuần, nhận `Quoted` hoặc `MissingSku`, sau đó điều phối HTTP response, lưu dữ liệu và gửi email **theo transaction/idempotency policy**. Core không tự đọc thời gian, mạng, ghi log hoặc gửi email.

### Bài 17 — Chọn quy tắc làm tròn

Với case study, một món có giá 11 đơn vị nhỏ nhất, giảm giá 3333 bps và thuế 800 bps. Kết quả có gì?

**Lời giải:** Giảm giá = `floor(11*3333/10000)=3`; sau giảm = `8`; thuế = `floor(8*800/10000)=0`; tổng = `8`. Đây là quy tắc minh họa, không tự là chuẩn pháp lý cho mọi loại thuế.

### Bài 18 — SKU không có giá

`quote(order,catalog)` nhận SKU `"UNKNOWN"` không có trong map. Nó nên trả 0 để vẫn có `Quote` hay báo lỗi?

**Lời giải:** Theo hợp đồng của case study, nó trả **`MissingSku("UNKNOWN")`**. Đổi thành tổng 0 là làm thay đổi ngữ nghĩa và có thể che lỗi cấu hình.

### Bài 19 — Hoán vị thứ tự dòng hàng

Nếu mọi SKU của giỏ đều có giá, đảo thứ tự các dòng có làm thay đổi `Quote` không?

**Lời giải:** Không trong mô hình case study: subtotal cộng `BigInteger` chính xác, discount/tax áp sau tổng, Quote chỉ chứa các tổng và revision. **Nhưng nếu có nhiều SKU thiếu**, việc đảo dòng có thể làm `MissingSku` trả một SKU thiếu khác; property cần giới hạn miền hợp lệ.

### Bài 20 — Shell có effect

`handle` gọi `PricingSource.current()` và `AuditSink.record()`. Hai lần gọi `handle` với cùng OrderSnapshot có bắt buộc observationally equivalent với một lần gọi không?

**Lời giải:** Không. Source có thể cung cấp snapshot khác, và audit được gọi thêm một lần. Chỉ `quote` trên **cùng hai snapshot bất biến** có hợp đồng giá trị thuần.

### Bài 21 — Dữ liệu nguồn bị sửa trong lúc chụp

Một thread sao chép map giá bằng `Map.copyOf` trong khi thread khác cập nhật `HashMap` gốc. Có chắc snapshot mang toàn bộ một phiên bản hợp lệ không?

**Lời giải:** Không. `HashMap` không có hợp đồng cập nhật/duyệt đồng thời không đồng bộ, và `Map.copyOf` không thay một lock/transaction chung. Cần chụp dữ liệu trong một giao thức nhất quán hoặc nhận một immutable snapshot đã publish.

### Bài 22 — Resource behavior

Hai thuật toán tạo cùng danh sách theo giá trị, nhưng một thuật toán có thể `OutOfMemoryError` khi dữ liệu rất lớn. Có thể gọi chúng là tương đương tuyệt đối về runtime không?

**Lời giải:** Không. Chúng có thể **tương đương theo giá trị trên miền có đủ tài nguyên**, nhưng khác về tiêu thụ heap và hành vi thất bại dưới giới hạn thực thi. Cần test/benchmark resource contract riêng.

### Bài 23 — Side channel

Một thuật toán xác thực luôn trả đúng `true/false`, nhưng thời gian thực thi phụ thuộc vào vị trí ký tự sai đầu tiên của bí mật. Chỉ test boolean đã đủ chứng minh an toàn chưa?

**Lời giải:** Chưa. Thời gian có thể là **kênh quan sát** trong mô hình bảo mật. Việc kiểm constant-time/timing behavior cần thiết kế và đánh giá chuyên biệt, không suy từ tính thuần của giá trị kết quả.

### Bài 24 — Đánh đổi khi tối ưu

Có thể thay `quote` bằng phiên bản dùng mutable `BigInteger` accumulator cục bộ và cache mà không đổi ý nghĩa không?

**Lời giải:** `BigInteger` bản thân bất biến; có thể dùng biến tích lũy gán lại cục bộ, hoặc một cấu trúc tính trung gian private, miễn mọi phép toán giữ **đúng số học, chính sách lỗi và snapshot**, không rò mutable alias và caller chỉ quan sát kết quả đã công bố. Memoization cần key/value ổn định và phải cân nhắc identity, freshness và tài nguyên. “Nhanh hơn” không đủ để cho phép đổi hợp đồng.

## 26. Checklist đặt ranh giới tính thuần khiết

Trước khi gọi một hàm là thuần hoặc refactor vì mục tiêu FP, hãy trả lời:

1. **Đầu vào thật sự là gì?** Có clock, random, config, database, locale, user/tenant hoặc trạng thái global ẩn?
2. **Cùng giá trị input có cùng return value và cùng nhánh lỗi miền không?**
3. **Có tác dụng phụ nào caller quan sát được không?** Logging, metric, I/O, mutation, gửi event?
4. **Có sửa object caller sở hữu không?** List, Map, nested object, array, entity ORM?
5. **Có giữ alias mutable bên trong output hoặc cache value không?**
6. **Các input snapshot có được tạo nhất quán, trước phép tính không?**
7. **Có đang nhầm `record`/`final` với deep immutability không?**
8. **Có cần giữ object identity hay chỉ value equality?**
9. **Việc memoize/canonicalize object có đổi identity mà contract cho phép quan sát không?**
10. **Có phân biệt totality, termination và lỗi runtime với purity không?**
11. **Có phép toán tràn số, dấu phẩy động, rounding hoặc comparator bất ổn không?**
12. **Có dựa vào thứ tự callback `map`/`filter`/`peek` hoặc số lần chúng chạy không?**
13. **Có side effect trong Stream intermediate operation không?** Có short-circuit/lazy optimization?
14. **Parallel reduction có associative identity/combiner phù hợp không?**
15. **Có nhu cầu thứ tự output/side-effect đặc biệt không?** Encounter order hay timestamp?
16. **Có dữ liệu mutable dùng chung giữa thread không?** Race/visibility/atomic snapshot?
17. **Có dùng một object Clock/Random/Repository được tiêm như thể đó là immutable input không?**
18. **Core có tự đọc tài nguyên ngoài hay shell đã cung cấp dữ liệu bất biến?**
19. **Lỗi miền có được đưa vào kiểu kết quả khi phù hợp không?** Có nuốt lỗi hạ tầng?
20. **Có tách kiểm thử pure core khỏi kiểm thử I/O, transaction, audit không?**
21. **Có test nguồn trước/sau, alias isolation và output bất biến không?**
22. **Có test các thuộc tính trên input sinh ngẫu nhiên và miền hợp lệ không?**
23. **Có dùng test về hiệu ứng để phát hiện logging/clock/database access ngoài ý định không?**
24. **Nếu có cache, key chứa đủ mọi dependency và value có an toàn để chia sẻ không?**
25. **Có giới hạn bộ nhớ, thời gian, recursion, cache và p99 latency không?**
26. **Có side channel liên quan bảo mật không?** Timing hoặc access pattern có yêu cầu riêng?
27. **Đã ghi rõ mức quan sát được bảo đảm chưa?** Value, exception, order, state, resource hay I/O?

## 27. Tổng kết: thuần ở mô hình, minh bạch về thực thi

Tính thuần khiết không có nghĩa là JVM không dùng CPU, không cấp phát, không bị GC hoặc luôn hoàn thành trong một khoảng thời gian cố định. Nó có nghĩa: **với những đầu vào và quan sát đã được định nghĩa rõ**, phép tính không bị ảnh hưởng bởi lịch sử gọi hàm hay trạng thái ngoài, và không tạo tác dụng phụ làm đổi hành vi của chương trình.

~~~text
                 REAL WORLD / RUNTIME
       Clock, DB, network, memory, threads
                       |
             IMPERATIVE SHELL
         Chụp giá trị, xử lý lỗi/I-O
                       |
               immutable snapshots
                       |
                       v
                 FUNCTIONAL CORE
        f(inputValues) -> outputValues
          map / fold / compose / ADT
                       |
                       v
           deterministic domain result
                       |
             IMPERATIVE SHELL
        Commit, audit, encode, publish
~~~

Để suy luận chính xác, hãy phân biệt **return value giống nhau** với **observational equivalence**; **hàm không có hiệu ứng** với **hàm total**; **bất biến ở mức giá trị** với **khả năng quan sát identity/alias**; và **đúng về toán học** với **chạy được trong tài nguyên hữu hạn**.

Trong Java, local mutation, `Stream`, cache, JIT, concurrency và object allocation đều có chỗ đứng trong một thiết kế mang phong cách FP, miễn các tối ưu **không phá vỡ hợp đồng mà caller được phép dựa vào**. Không cần xóa bỏ imperative code; cần đặt tác dụng phụ ở những **ranh giới có tên, có giao thức, có test và có trách nhiệm**.

**Nguyên tắc chốt:** mô hình hóa phụ thuộc thành **dữ liệu đầu vào bất biến**, dùng hàm thuần để quyết định **giá trị và lỗi miền**, rồi để lớp ngoài quản lý **thực thi, tài nguyên và I/O**. Nhờ đó ứng dụng có thể đồng thời **dễ suy luận theo Functional Programming** và **trung thực với hành vi thực tế của JVM và hệ thống phần mềm**.





