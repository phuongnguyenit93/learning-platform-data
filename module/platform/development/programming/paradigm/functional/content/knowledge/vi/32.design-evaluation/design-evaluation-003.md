# Đánh giá tính toàn phần, thuần khiết và khả năng hợp thành

Một hàm có thể trả đúng kết quả trên dữ liệu mẫu nhưng **không xác định hành vi** cho đầu vào rỗng. Một hàm khác luôn trả về một giá trị nhưng âm thầm sửa đối tượng nguồn hoặc ghi database. Một hàm thứ ba không có tác dụng phụ và xử lý lỗi đầy đủ, song API buộc mọi caller phải tự phân loại nhiều ngoại lệ, ép kiểu và nối các bước thủ công.

Ba tình huống đó cho thấy **“hàm tốt” không phải một nhãn duy nhất**. Khi đánh giá thiết kế theo **Functional Programming**, ta cần tách ít nhất ba trục:

1. **Tính toàn phần (totality):** Hàm có kết quả được xác định cho mọi giá trị thuộc miền đầu vào đã cam kết hay không?
2. **Tính thuần khiết (purity):** Với cùng giá trị đầu vào, hàm có cùng kết quả và không gây tác dụng phụ quan sát được theo hợp đồng hay không?
3. **Khả năng hợp thành (composability):** Các hàm có thể kết nối thành một luồng xử lý rõ kiểu, rõ lỗi, ít trạng thái ẩn và dễ kiểm thử hay không?

~~~text
                   ĐÁNH GIÁ THIẾT KẾ
                          |
             +------------+------------+
             |            |            |
             v            v            v
         TOTALITY        PURITY     COMPOSABILITY
        mọi input?      mọi effect?     nối hàm?
        mọi nhánh?     mọi dependency?  kiểu/lỗi?
             |            |            |
             +------------+------------+
                          |
                          v
              HỢP ĐỒNG CÓ THỂ KIỂM CHỨNG
                          |
                          v
                  THIẾT KẾ DỄ SUY LUẬN
~~~

Bài thuộc chương **Đánh giá thiết kế** trong module **FUNCTIONAL_PROGRAMMING**. Nó vận dụng tư duy **pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation**, cũng như cách cô lập **tác dụng phụ**, các ý tưởng **Functor/Monad** và đánh đổi thực tế trong thiết kế phần mềm.

Sau bài học, bạn có thể:

- Phân biệt totality với **tính dừng**, khả năng hoạt động trong tài nguyên hữu hạn và việc không ném exception.
- Xác định **miền dữ liệu hợp lệ** và biến những tiền điều kiện ngầm thành kiểu hoặc bước validation.
- Phân tích hàm có phụ thuộc **clock, random, global state, database, alias mutable** hay không; tách functional core khỏi imperative shell.
- Đánh giá khả năng hợp thành của API bằng **kiểu đầu vào–đầu ra**, `Optional`, `Result`, `map`, `flatMap`, cơ chế tích lũy lỗi validation và các luật quan trọng.
- Dùng **ma trận đánh giá và rubric** để so sánh thiết kế theo bằng chứng, không chấm điểm tùy hứng.
- Đọc, sửa và kiểm thử một **case study Java 17** về pipeline nhận yêu cầu, kiểm hợp lệ, định giá và tạo kết quả.
- Thiết kế test cho ví dụ chuẩn, input biên, property/metamorphic testing và kiểm thử effect ở ranh giới I/O.

Bài dùng Java 17 và JUnit Jupiter 5 cho phần test minh họa. Các tiêu chí và thang điểm là **công cụ review thiết kế**, không phải tiêu chuẩn công nghiệp bắt buộc. Từng dự án vẫn cần hiệu chỉnh theo miền nghiệp vụ, rủi ro và tài nguyên thực tế.

## 1. Vì sao phải đánh giá ba trục riêng?

Giả sử một phương thức:

~~~java
static int doubleValue(int x) {
    return x * 2;
}
~~~

Trong ngữ nghĩa `int` Java, phép nhân này cho kết quả theo wraparound khi tràn số. Nếu hợp đồng **chấp nhận số nguyên 32 bit có wraparound**, kết quả xác định cho mọi `int`. Nếu hợp đồng là **“trả số nguyên toán học chính xác không giới hạn”**, phương thức không đáp ứng đặc tả với đầu vào lớn.

Một phương thức khác:

~~~java
static int doubleWithLog(int x) {
    System.out.println("double called");
    return x * 2;
}
~~~

Vẫn có kết quả với mọi `int` theo cùng ngữ nghĩa số học, nhưng không thuần trong mô hình quan sát có stdout. Một phương thức thứ ba:

~~~java
static int doubleIfPresent(Integer x) {
    return x * 2;
}
~~~

có thể ném `NullPointerException` nếu `x == null`. Nó có thể được coi là total **trên miền `Integer` khác null**, nhưng không total **trên toàn bộ giá trị có thể truyền qua chữ ký Java** nếu hợp đồng hứa trả `int` thành công kể cả khi null.

### 1.1. Một thiết kế có thể mạnh ở trục này, yếu ở trục khác

| Thiết kế | Tính toàn phần | Tính thuần khiết | Hợp thành |
| --- | --- | --- | --- |
| `x -> x * 2` với ngữ nghĩa `int` Java | Có trên `int` | Có | Cao với các hàm `int -> int` |
| Hàm trả hằng số nhưng ghi log | Có về kết quả | Không trong mô hình có log | Thấp hơn nếu log cần thứ tự |
| Hàm thuần dùng phép chia cho 0 khi input biên | Không total nếu chưa model lỗi | Có thể không có state ngoài | Thấp nếu caller phải đoán lỗi |
| Hàm nhận `Result<A>` và trả `Result<B>` với lỗi có kiểu | Có thể total trên miền đã định | Có nếu callback thuần | Cao khi có `map`/`flatMap` |
| Hàm đọc database rồi trả `Optional<T>` | Không thể tự coi total/thuần | Không vì I/O | Có thể hợp thành ở lớp effectful |

Trong thực tế, một thiết kế có thể **cố ý dùng I/O, exception và mutation**. Mục đích đánh giá không phải cấm chúng, mà là nhận ra **ở đâu chúng được phép**, trong hợp đồng nào, và chi phí chúng mang đến khi kiểm thử, refactor hay chạy đồng thời.

### 1.2. Cần có mô hình quan sát rõ

Các câu “pure” hay “tương đương” đều phải nêu phạm vi. Chẳng hạn, hai implementation cùng trả `List<String>` có nội dung bằng nhau nhưng một implementation trả **cùng mutable list dùng chung**; caller có thể sửa nó và ảnh hưởng request khác. Chúng không tương đương trong mô hình cho phép quan sát và thay đổi object qua reference.

Tương tự, một phép tính cho cùng số học nhưng có thể mất vài phút hoặc `OutOfMemoryError` dưới giới hạn heap có hợp đồng vận hành khác. **Không trộn đúng về giá trị toán học với mọi cam kết về tài nguyên và thực thi.**

## 2. Totality: một hàm được xác định trên toàn miền cam kết

Theo nghĩa mô hình toán học:

\[
f : A \to B
\]

**toàn phần** nếu với mọi \(a\in A\), ta xác định được **một kết quả** \(b\in B\) theo đặc tả. Một hàm **bộ phận** (*partial function*) có ít nhất một phần tử trong miền biểu diễn mà không có kết quả theo đặc tả.

Ví dụ phép nghịch đảo:

\[
g(x)=1/x.
\]

Nếu miền là tất cả số thực, `x=0` không có nghịch đảo thực, nên phép toán này là **partial**. Nếu miền là các số thực khác 0, nó có thể được mô tả là total trên **miền đã thu hẹp**.

### 2.1. Đừng đánh giá totality mà chưa chốt miền

~~~java
static String first(List<String> names) {
    return names.get(0);
}
~~~

Có ba cách mô tả:

- `List<String> -> String` cho phép list rỗng: **không total** về kết quả `String`, vì `get(0)` ném lỗi với list rỗng.
- `NonEmptyList<String> -> String` với `NonEmptyList` được tạo hợp lệ: có thể total trên miền chặt hơn.
- `List<String> -> Optional<String>` với logic đúng: có thể total cho cả list rỗng, nếu hợp đồng null được xác định.

~~~java
static java.util.Optional<String> firstOrEmpty(
        List<String> names) {
    if (names.isEmpty()) {
        return java.util.Optional.empty();
    }
    return java.util.Optional.of(names.get(0));
}
~~~

Ở ví dụ này, `names` được giả định **khác null**, và các phần tử được giả định khác null. Muốn khẳng định total kể cả với null reference hoặc null element, phải quy định cách xử lý những trường hợp đó.

### 2.2. Điều kiện tiên quyết có thể được đưa vào kiểu

~~~text
API yếu:
  first(List<T>) -> T
  Tiền điều kiện: list phải khác null, không được rỗng.

API tốt hơn:
  first(NonEmptyList<T>) -> T
  Kiểu NonEmptyList bảo đảm ít nhất một phần tử.

API linh hoạt:
  first(List<T>) -> Optional<T>
  Empty list được biểu diễn là Optional.empty().
~~~

Không có lựa chọn duy nhất. Với pipeline nội bộ đã được validation, kiểu `NonEmptyList` có thể làm code gọn hơn. Với API công khai nhận dữ liệu không tin cậy, `Optional` hoặc `Result` mô tả sự vắng mặt/lỗi phù hợp hơn.

### 2.3. Tổng hóa bằng kiểu tổng

Thay cho phép chia có thể lỗi:

~~~java
static int unsafeDivide(int a, int b) {
    return a / b;
}
~~~

ta biểu diễn kết quả:

~~~java
sealed interface Division permits Quotient, DivideByZero {}

record Quotient(int value) implements Division {}
record DivideByZero() implements Division {}

static Division divide(int a, int b) {
    if (b == 0) {
        return new DivideByZero();
    }
    return new Quotient(a / b);
}
~~~

Theo **ngữ nghĩa số nguyên Java**, `Integer.MIN_VALUE / -1` cho giá trị `Integer.MIN_VALUE` vì tràn theo kiểu `int`; nếu miền yêu cầu toán học chính xác, phải phát hiện hoặc dùng `BigInteger`. Ví dụ dùng `Division` để mô hình **lỗi chia 0 thành giá trị**, không khẳng định mọi yêu cầu số học đều đã được giải quyết.

### 2.4. Các mức toàn phần khác nhau

| Khái niệm | Câu hỏi | Vì sao không đồng nhất? |
| --- | --- | --- |
| **Domain-total** | Mọi giá trị hợp lệ trong `A` có kết quả kiểu `B`? | Có thể giới hạn `A` bằng validated type |
| **Total API on raw input** | Mọi payload có thể nhận đều được biểu diễn success/failure? | Phải xử lý null, blank, định dạng sai, số quá giới hạn |
| **Termination** | Phép tính có luôn kết thúc không? | Đệ quy sai có thể không hội tụ |
| **Resource boundedness** | Có hoàn thành trong giới hạn CPU/heap/stack? | Thuật toán đúng vẫn có thể tốn quá tài nguyên |
| **Exception-free success path** | Input hợp lệ có tránh exception miền không? | Ngoại lệ runtime/resource vẫn có thể xảy ra |

**Đánh giá thực dụng:** chỉ ghi “total” khi đã nêu chính xác **đầu vào hợp lệ**, **lỗi thành giá trị hay exception**, **giả thiết về tài nguyên và termination**.

## 3. Khi nào một hàm “có if cho mọi nhánh” vẫn chưa total?

Các lỗi thường nằm ở **trường hợp bị bỏ quên**, không phải ở số lượng câu lệnh `if`.

### 3.1. Null và mảng rỗng

~~~java
static int average(int[] numbers) {
    int sum = 0;
    for (int x : numbers) {
        sum += x;
    }
    return sum / numbers.length;
}
~~~

Với `numbers.length == 0`, phép chia lỗi. Với `numbers == null`, phép duyệt lỗi. Với các phần tử lớn, tổng `int` có thể overflow rồi trung bình sai.

Một hợp đồng mới có thể trả:

~~~text
average(int[]) -> Result<Mean, AverageError>
  NullArray
  EmptyArray
  Success(mean theo policy số học)
~~~

Muốn tạo `Mean` dùng số thực, phải chỉ rõ độ chính xác và rounding; nếu muốn trung bình phân số chính xác, lưu **tử số `BigInteger` và mẫu số dương**.

### 3.2. Parse số và tràn

~~~java
Integer.parseInt("999999999999999999");
~~~

Ký tự đều là chữ số nhưng giá trị vượt `int`. `parseInt` ném `NumberFormatException`; chỉ kiểm `matches("[0-9]+")` **chưa đủ** để chứng minh parse luôn thành công.

Một validator tốt phải xét **cú pháp**, **miền giá trị**, **giới hạn độ dài input**, và **cách biểu diễn lỗi**. Không nên dùng `catch (Exception)` để nuốt mọi lỗi rồi giả vờ đó là dữ liệu trống.

### 3.3. Đệ quy không kết thúc

~~~java
static long factorial(long n) {
    return n * factorial(n - 1); // Thiếu base case.
}
~~~

Dù không có `null`, hàm này không có điều kiện dừng. Trên JVM có thể kết thúc bằng `StackOverflowError`, không phải một kết quả số học hợp lệ.

Một hàm có base case vẫn phải xét tràn số và stack depth. Totality về mặt mô hình **khác** việc có thể chạy với mọi kích thước input dưới một stack hữu hạn.

### 3.4. I/O và timeout không thuộc phép tính thuần

~~~java
static String load(String id) {
    return remoteApi.get(id); // API minh họa, có thể timeout.
}
~~~

Không thể tuyên bố `load : String -> String` là total chỉ vì loại return là `String`: network có thể timeout, trả lỗi hoặc không phản hồi. Thiết kế nên mô hình hóa **effect và chính sách timeout/retry** ở shell, rồi đưa dữ liệu đã nhận vào core. Không phải mọi lỗi hạ tầng đều nên biến thành `Optional.empty()`.

## 4. Totality và API: lỗi thành giá trị, tiền điều kiện hay exception?

Không phải mọi API phải trả một kiểu `Result` cho mọi thao tác. Chọn cách thể hiện dựa vào ý nghĩa lỗi:

| Tình huống | Hợp đồng nên cân nhắc |
| --- | --- |
| Tìm một phần tử có thể không tồn tại | `Optional<T>` nếu chỉ cần có/không |
| Kiểm nhiều field của form | `Validation` tích lũy nhiều lỗi có vị trí |
| Một bước có thể thất bại theo nghiệp vụ | `Result<T,DomainError>` hoặc sealed outcome |
| Constructor nhận invariant sai do lập trình viên | Fail fast có thể hợp lý |
| Lỗi network/database | Effect boundary với exception/retry/result hạ tầng riêng |
| Hủy/timeout | Có trạng thái hủy/timeout riêng theo contract |

### 4.1. Fail fast và accumulating validation phục vụ hai mục tiêu

Với một form có ba trường sai, người dùng thường muốn biết **cả ba lỗi cùng lúc**. Trái lại, pipeline nghiệp vụ có bước 2 phụ thuộc **đầu ra hợp lệ của bước 1** cần **dừng tại lỗi đầu tiên của bước phụ thuộc**.

~~~text
Raw fields
 |      |       |
 V1     V2      V3
 |      |       |
 +------+-------+--> Validation issues [e1,e2,e3]

Valid Domain Data
       |
       v
 checkBusinessRule : Result<ValidData>
       |
       v
 quote : ValidData -> Quote
~~~

Trong mô hình FP, có thể dùng ý tưởng **Applicative** để kết hợp lỗi validation độc lập và **Monad/flatMap** để nối các bước phụ thuộc. Không cần xây một thư viện category theory đầy đủ mới áp dụng được ranh giới đó.

### 4.2. Luật thiết kế lỗi

- Không trả một **giá trị thành công giả** (như tổng tiền 0) khi thực tế parse thất bại.
- Không biến mọi lỗi hạ tầng thành “không tồn tại”.
- Không dùng exception **vừa làm kênh lỗi dự kiến, vừa làm luồng logic bình thường** mà không document rõ.
- Không bỏ rơi một nhánh của kiểu `sealed` khi business bắt buộc xử lý nó.
- Đảm bảo kết quả lỗi có **mã, đường dẫn field và ngữ nghĩa ổn định**, tránh chỉ có chuỗi log ngẫu nhiên.

## 5. Purity: kết quả và tác dụng phụ theo mô hình quan sát

Một hàm thuần theo mô hình thường có:

1. **Determinism theo giá trị:** cùng các giá trị input thì cho cùng giá trị output.
2. **Không có tác dụng phụ quan sát được** trong ranh giới đã định nghĩa.

~~~java
static long lineAmount(long unitPrice, long quantity) {
    return Math.multiplyExact(unitPrice, quantity);
}
~~~

Với miền `unitPrice>=0`, `quantity>=0`, phép tính này không đọc state ngoài hoặc sửa input. Nếu tích vượt `long`, `Math.multiplyExact` ném lỗi theo input; khi đó phải quyết định liệu hợp đồng cho lỗi này hay cần dùng `BigInteger` để mở rộng miền.

### 5.1. Cùng return value không đủ

~~~java
static int answer() {
    System.out.println("Đã tính");
    return 42;
}
~~~

Thay `answer()` bằng hằng `42` loại bỏ dòng output; chương trình có thể quan sát khác biệt qua stdout. Hàm **không thuần trong mô hình bao gồm stdout**.

### 5.2. Một hàm không ghi ra ngoài vẫn có thể impure

~~~java
static java.time.Instant nextExpiry() {
    return java.time.Instant.now().plusSeconds(3600);
}
~~~

Hai lần gọi ở thời điểm khác có thể cho giá trị khác. Clock là **đầu vào ẩn**. Tách:

~~~java
static java.time.Instant expiryAt(
        java.time.Instant issuedAt, long seconds) {
    return issuedAt.plusSeconds(seconds);
}
~~~

Việc lấy `Instant.now()` thuộc lớp biên; core nhận `Instant` bất biến. Tương tự với random, environment variables, feature flags và bảng giá live.

### 5.3. Referential transparency làm việc hợp thành dễ hơn

Khi một biểu thức `f(x)` có thể thay bằng chính giá trị của nó mà không đổi hành vi quan sát, ta có thể suy luận cục bộ. Điều này tạo điều kiện cho refactor, test, memoization, parallelism và áp các luật đại số phù hợp.

Nhưng **không được tự động** đổi thứ tự các phép toán không giao hoán hoặc các phép toán dấu phẩy động không kết hợp chính xác. **Purity không đồng nghĩa mọi phép biến đổi đều hợp lệ**.

## 6. Purity: local mutation khác side effect quan sát được

Một thiết kế không nhất thiết phải cấm mọi `ArrayList`, `for` hoặc phép gán. Điều quan trọng là **ai sở hữu state**, **reference nào bị rò ra**, và **điều gì caller có thể quan sát**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

static List<String> normalizedNames(List<String> names) {
    ArrayList<String> local = new ArrayList<>();
    for (String name : names) {
        local.add(name.strip().toUpperCase(Locale.ROOT));
    }
    return List.copyOf(local);
}
~~~

Nếu `names` là danh sách ổn định chứa `String` khác null, function **không sửa đầu vào**; `local` có vòng đời nội bộ và không rò ra. Điều đó có thể phù hợp với một **pure transformation về giá trị**, dù JVM có cấp phát và local list có mutation.

### 6.1. Phản ví dụ: sửa input

~~~java
static List<String> sortedWrong(List<String> source) {
    source.sort(String::compareTo);
    return source;
}
~~~

Caller có thể giữ `source` rồi quan sát thứ tự đã đổi. Hàm vi phạm hợp đồng **“trả sorted copy mà không sửa nguồn”**.

### 6.2. Phản ví dụ: shallow copy của mutable element

~~~java
final class MutablePoint {
    int x;
    MutablePoint(int x) { this.x = x; }
}

MutablePoint point = new MutablePoint(2);
List<MutablePoint> source = List.of(point);
List<MutablePoint> output = source.stream().toList();

point.x = 100;
System.out.println(output.get(0).x); // 100
~~~

`toList()` không cho sửa **cấu trúc list**, nhưng không tạo bản sao của `MutablePoint`. Nếu output được định nghĩa là snapshot bất biến, nó **chưa đạt contract**, và tính thuần theo giá trị của pipeline có thể bị phá khi đầu vào thay đổi giữa các lời gọi.

Giải pháp là ánh xạ sang value object:

~~~java
record PointValue(int x) {}

List<PointValue> snapshot = source.stream()
    .map(p -> new PointValue(p.x))
    .toList();
~~~

Khi nguồn ổn định trong lúc copy, snapshot giữ các giá trị `int` tại thời điểm tạo. Nếu thread khác sửa `point.x` **đồng thời** lúc đọc, cần một giao thức đọc nhất quán ngoài `toList()`.

### 6.3. Chỉ nhìn `final` hoặc `record` là thiếu

~~~java
record Box(List<MutablePoint> points) {}
~~~

Component `points` là reference final nhưng List và từng `MutablePoint` có thể mutable. Rubric phải kiểm **đường truy cập tới trạng thái bên trong**, không chỉ cấu trúc lớp ngoài.

## 7. Purity: những phụ thuộc ẩn nào cần kiểm tra?

Khi review một phương thức, hãy lập **danh mục đầu vào thực**:

| Nguồn phụ thuộc | Dấu hiệu trong code | Biện pháp thiết kế |
| --- | --- | --- |
| Thời gian | `now()`, `System.currentTimeMillis()` | Đọc trong shell, truyền `Instant` cố định |
| Ngẫu nhiên | `Random.nextInt`, UUID | Truyền giá trị/seed-state tường minh |
| Cấu hình live | static mutable config, `System.getenv` | `ConfigSnapshot` có version |
| Cơ sở dữ liệu | repository, ORM entity | Chụp dữ liệu trong transaction/snapshot |
| Network | HTTP client | Adapter I/O, retry/cancellation ở shell |
| Thread-local | Locale/user context ẩn | Đưa context có ảnh hưởng kết quả vào tham số |
| Shared cache | Global map, singleton mutable | Định nghĩa cache như optimization với key/value bất biến |
| Mutable input | `List`, `Map`, mảng, setter | Kiểm ownership/defensive copy |
| I/O quan sát | logging, metrics, audit, email | Di chuyển effect ra shell hoặc mô hình command |

### 7.1. Truyền object service bằng tham số chưa chắc làm hàm thuần

~~~java
static boolean expired(
        java.time.Clock clock,
        java.time.Instant deadline) {
    return clock.instant().isAfter(deadline);
}
~~~

Dependency injection giúp fake clock trong test, nhưng `clock.instant()` trên clock chạy thực có thể thay đổi giữa hai lần gọi cùng object `clock`. Muốn thuần về giá trị, lấy **một `Instant now`** trong shell và truyền cho `expired(now,deadline)`.

### 7.2. Caching có thể đổi ngữ nghĩa

Một function gửi email, tăng bộ đếm hoặc lấy dữ liệu live sẽ **không giữ nguyên hành vi** khi memoized tùy tiện. Memoization có thể bỏ đi những lần effect đáng lẽ phải chạy, làm stale thông tin hoặc đổi object identity.

Nếu kết quả thật sự phụ thuộc `(dataSnapshot, policyVersion, locale)` thì cả ba dependency cần được biểu diễn trong key hoặc giao thức invalidation. `ConcurrentHashMap` **không chữa** một key sai về nghiệp vụ.

### 7.3. I/O là cần thiết, nhưng nên được cô lập

Phần mềm thực vẫn cần đọc HTTP, ghi database và gửi event. Thiết kế theo FP không yêu cầu **xóa I/O**, mà yêu cầu **tách những quyết định tính toán khỏi nơi thực hiện I/O**:

~~~text
Shell: read request + config + clock
             |
             v
Core: validate -> transform -> decide
             |
             v
Shell: commit -> audit -> publish
~~~

Một đánh giá tốt phải kiểm **đường đi của dữ liệu và effect**, không chỉ đọc chữ ký return type.

## 8. Composability: khớp kiểu, khớp nghĩa và khớp hợp đồng lỗi

Hai hàm hợp thành được theo kiểu đơn giản nếu:

\[
f:A\to B,\qquad g:B\to C
\]

thì:

\[
g\circ f:A\to C.
\]

Trong Java:

~~~java
import java.util.function.Function;

Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;

Function<String, Integer> countChars =
    strip.andThen(length);

System.out.println(countChars.apply("  Java  ")); // 4
~~~

Hàm thứ nhất trả `String`, hàm thứ hai nhận `String`. Nhưng **khớp type chưa đủ** để đảm bảo nghĩa nghiệp vụ đúng.

### 8.1. Semantic composition

~~~java
Function<Long, Long> addTen = x -> x + 10;
Function<Long, Long> multiplyByTwo = x -> x * 2;
~~~

`addTen.andThen(multiplyByTwo)` và `multiplyByTwo.andThen(addTen)` đều hợp lệ về kiểu nhưng cho giá trị khác. Tương tự, “thuế sau giảm giá” và “giảm giá sau thuế” là hai chính sách khác nhau.

**Composability tốt** không phải khả năng nối bất kỳ hai hàm theo một thứ tự tùy ý; nó là khả năng **nối những phép biến đổi có ý nghĩa**, với dữ liệu và sai lệch được kiểm soát rõ.

### 8.2. Mô hình dữ liệu nên tránh boolean flags khó hiểu

~~~java
// API khó đọc:
// calculate(order, true, false, 2);
~~~

Những tham số boolean/number vô danh làm caller khó biết `true` có nghĩa “đã bao gồm thuế” hay “áp discount”. Dùng `PricingPolicy`/`TaxBasis`/`RoundingMode` có tên giúp phép hợp thành bộc lộ ý nghĩa, giảm sai sót.

### 8.3. Dữ liệu immutable giúp boundary rõ

Nếu một bước `normalize` sửa đối tượng mà bước sau vẫn tham chiếu, kết quả pipeline có thể phụ thuộc lần gọi trước hoặc thứ tự callback. Khi mỗi bước trả **value object riêng**, tác dụng của `normalize` được mô tả ngay trong output type.

## 9. `map` và `flatMap`: nối một hàm thành công với một hàm có thể thất bại

Giả sử:

~~~text
parse : String -> Result<Integer>
checkPositive : Integer -> Result<PositiveInteger>
format : PositiveInteger -> String
~~~

Nếu chỉ dùng `map` khi callback cũng trả `Result`, ta nhận cấu trúc lồng nhau:

~~~text
Result<Result<PositiveInteger>>
~~~

`flatMap` (hay `bind`) nối bước trả `Result` nhưng giữ một **lớp context**:

~~~text
Result<Integer>.flatMap(checkPositive)
    -> Result<PositiveInteger>
~~~

### 9.1. Mẫu kiểu `Result<T>`

~~~java
// Minh họa chữ ký, code hoàn chỉnh ở case study.
interface Result<T> {
    <U> Result<U> map(
        java.util.function.Function<? super T, ? extends U> f);

    <U> Result<U> flatMap(
        java.util.function.Function<
            ? super T, ? extends Result<U>> f);
}
~~~

Với `Success(value)`, `map` biến đổi value, `flatMap` nối một bước có thể lỗi. Với `Failure(issues)`, cả hai **không chạy callback** mà chuyển tiếp lỗi.

### 9.2. Vì sao một pipeline `Result` dễ suy luận?

~~~text
validate(raw)
   |
   +--> Failure(errors) -------\
   |                            |
   +--> Success(valid)          |
             |                  |
             v                  |
       checkBusinessRule        |
             |                  |
             +--> Failure ------|
             |                  |
             +--> Success       |
                     |          |
                     v          |
                   quote        |
                     |          |
                     v          v
               Result<Receipt>
~~~

Caller có **một kiểu kết quả** để xử lý thay vì bắt mỗi exception khác nhau tại một vị trí không rõ.

### 9.3. `map` và `flatMap` không biến callback impure thành pure

~~~java
result.map(x -> {
    System.out.println("processing");
    return x;
});
~~~

Callback có side effect. Mặc dù compile được và xuất hiện trong một `Result`, pipeline không tự thuần khiết. Tên trừu tượng FP không thay thế yêu cầu kiểm **phụ thuộc ẩn và side effects**.

## 10. Luật hợp thành: công cụ kiểm tra thiết kế

Một API `map`/`flatMap` tốt cần tuân theo các luật đại số tương ứng trong miền giá trị và các hàm **thuần** được hỗ trợ.

### 10.1. Luật `map` (Functor)

**Identity:**

\[
\operatorname{map}(id,m)=m.
\]

**Composition:**

\[
\operatorname{map}(g\circ f,m)
=\operatorname{map}(g,\operatorname{map}(f,m)).
\]

Điều kiện: các phép `f`, `g` được xác định và không có side effect làm thay đổi nghĩa quan sát; kiểu chứa không phá các luật equality/ordering đã định.

### 10.2. Luật `flatMap` (Monad) dưới dạng dễ kiểm thử

Với `pure(x) = Success(x)`:

- **Left identity:** `pure(x).flatMap(f) == f(x)`.
- **Right identity:** `m.flatMap(pure) == m`.
- **Associativity:** `m.flatMap(f).flatMap(g) == m.flatMap(x -> f(x).flatMap(g))`.

`==` ở đây chỉ **tương đương theo giá trị/hợp đồng**, không phải nhất thiết cùng reference Java. Luật không cam kết thứ tự logging nếu `f` và `g` có effect; muốn có ngữ nghĩa effect theo thứ tự phải dùng abstraction phù hợp, không giả vờ callback thuần.

### 10.3. Applicative validation và việc tích lũy lỗi

Để kiểm nhiều trường **độc lập**, có thể dùng kiểu `Validation<Errors,T>` với phép `mapN`/`ap` có quy tắc **gộp lỗi**, ví dụ nối danh sách lỗi theo thứ tự field.

~~~text
validateName(name)       -> Failure([name.required])
validateQuantity(qty)    -> Failure([quantity.invalid])
validatePrice(price)     -> Failure([price.invalid])

combine validation results:
  Failure([name.required, quantity.invalid, price.invalid])
~~~

Trong một implementation đơn giản, có thể dùng **danh sách Issue cục bộ** để tích lũy lỗi rồi mới tạo `Result`. Đó là cách áp dụng ý tưởng **validation độc lập có tích lũy**, dù API `Result.flatMap` riêng vẫn là fail-fast.

### 10.4. Không nói mọi `Result` tự động thỏa luật

Nếu `map` chạy callback trên `Failure`, tạo exception bất ngờ, tự thêm timestamp vào `Success`, hoặc `equals` phụ thuộc state mutable, các luật có thể không giữ. Một thiết kế có khả năng hợp thành **cần implementation và test theo luật**, không chỉ mang tên `Functor` hay `Monad`.

## 11. Ranh giới của tính hợp thành: state, effects và tài nguyên

Một pipeline biến đổi dữ liệu có thể đẹp về kiểu nhưng vẫn nguy hiểm khi runtime có:

- **I/O ngầm:** callback đọc database để tạo field khác nhau giữa các dòng.
- **State dùng chung:** nhiều thread ghi cùng `ArrayList` trong `parallelStream`.
- **Lazy evaluation:** `peek`/`map` có side effect nhưng short-circuit làm số lần gọi khác.
- **Cancellation/timeout:** bước sau chạy khi bước trước còn job chưa hủy.
- **Resource lifecycle:** trả một `Stream` gắn với connection đã đóng.
- **Overflow hoặc rounding:** refactor grouping làm đổi kết quả số thực.
- **Stack:** đệ quy sâu trong `flatMap` gây `StackOverflowError` nếu không có trampoline/loop.

### 11.1. “Tốt về kiểu” chưa đủ cho production

~~~text
API types match:
  readFile -> parse -> validate -> calculate

Nhưng:
  File stream có được đóng?
  Read có thể timeout hay bị hủy?
  Parse có limit input size?
  Errors có thể truy vết theo line/field?
  Data đã snapshot nhất quán?
~~~

Đánh giá thiết kế cần một lớp **hợp đồng effect/tài nguyên** bên ngoài luật `map`/`flatMap`.

### 11.2. Một chút imperative shell có thể cải thiện composability

Nếu core chỉ có các hàm thuần trên value object, nhiều loại adapter HTTP, CLI, batch và test có thể dùng lại nó. Lớp shell có thể là imperative để điều phối transaction, retry, timeout. Đây là **phân chia trách nhiệm**, không phải một thỏa hiệp “thất bại FP”.

## 12. Rubric đánh giá: từ lời khen chủ quan sang bằng chứng

Một rubric không phải máy chấm điểm tự động; nó giúp reviewer đặt câu hỏi lặp lại được. Đề xuất chấm mỗi tiêu chí từ **0 đến 3**:

| Điểm | Ý nghĩa | Bằng chứng tối thiểu |
| --- | --- | --- |
| **0** | Không có hợp đồng hoặc phát hiện lỗi nghiêm trọng | Ví dụ input cụ thể làm sai |
| **1** | Có ý định, nhiều giả thiết ẩn hoặc nhánh chưa xét | API/doc còn thiếu; test yếu |
| **2** | Hợp đồng khá rõ, implementation và test xử lý phần lớn trường hợp | Ví dụ chuẩn + biên + effect checks |
| **3** | Hợp đồng tường minh, bất biến được bảo vệ, test luật và ranh giới phù hợp | Code review + test độc lập + giới hạn đã nêu |

Ta dùng 9 tiêu chí, **mỗi tiêu chí tối đa 3**, tổng tối đa **27**. Tổng điểm chỉ là **tham chiếu để thảo luận**: lỗi bảo mật hoặc sai tiền không thể được “bù” bằng điểm documentation cao.

| Nhóm | Tiêu chí | Câu hỏi cần trả lời |
| --- | --- | --- |
| Totality | T1. Miền input | Đã biết null, empty, bounds, invalid encodings? |
| Totality | T2. Error model | Success/failure đủ nhánh, không giấu lỗi? |
| Totality | T3. Termination/resources | Có limit, chi phí và hành vi với input lớn? |
| Purity | P1. Input dependency | Thời gian, database, global state đã explicit? |
| Purity | P2. Side effects | Có sửa input/I/O ngoài ý định? |
| Purity | P3. Immutable ownership | Output/key có giữ alias mutable? |
| Composition | C1. Types/semantics | Dữ liệu trung gian rõ kiểu, rule thứ tự rõ? |
| Composition | C2. Error propagation | `map`/`flatMap`/validation tránh nested hoặc swallow? |
| Composition | C3. Laws/testability | Test ví dụ + luật + boundary độc lập? |

### 12.1. Khi nào chấm “không áp dụng”?

Một core function thuần không trực tiếp xử lý network timeout. Không nên cho điểm 0 vì nó không biết HTTP; thay vào đó, chấm **ràng buộc phù hợp với vai trò của function**, rồi có thêm review cho lớp shell.

### 12.2. Tiêu chí “chặn phát hành” vượt trên tổng điểm

Những vấn đề như **trộn tiền tệ**, **lộ dữ liệu giữa tenant**, **thanh toán lặp**, hoặc **phát hành tài liệu sai luật** là các rủi ro không nên “quy đổi” thành vài điểm. Rubric cần cột **Blocker** khi một invariant quan trọng bị phá.

### 12.3. Kèm bằng chứng thay vì chỉ ghi điểm

Ví dụ:

~~~text
T2 = 1/3
Bằng chứng:
  parseInt có thể ném NumberFormatException cho "9999999999".
  Caller không phân biệt invalid quantity và network timeout.
Biện pháp:
  validate raw fields -> Result<ValidOrder, Issues>
  network errors ở adapter riêng
Test:
  "9999999999" -> quantity.invalid
~~~

Nhờ vậy người sửa biết **điều gì phải thay đổi** và reviewer có thể xác minh lại.

## 13. So sánh hai thiết kế trước khi refactor

### 13.1. Thiết kế A: “làm mọi thứ trong một method”

~~~java
// Anti-pattern minh họa; không phải mẫu production:
static long handleOrder(
        List<MutableLine> lines, Database db) {
    lines.sort(java.util.Comparator.comparing(MutableLine::sku));
    long total = 0;
    for (MutableLine line : lines) {
        long unit = db.currentPrice(line.sku());
        total += unit * line.quantity();
    }
    System.out.println("total=" + total);
    db.saveTotal(total);
    return total;
}
~~~

Đây là **pseudocode Java trong ngữ cảnh các interface `MutableLine`/`Database` chưa khai báo**. Các điểm cần phản biện:

- Null/empty/negative quantity/unknown SKU xử lý thế nào?
- `total` và phép nhân `long` có thể overflow.
- Method sửa thứ tự của `lines` do caller sở hữu.
- Giá lấy **live theo từng dòng**, có thể tới từ nhiều revision.
- Logging và ghi database trộn với tính toán.
- Test cần dựng fake database và theo dõi side effect ngay cả khi chỉ muốn kiểm công thức.
- Khó nối validation lỗi có kiểu, discount, thuế, audit và refund.

### 13.2. Thiết kế B: phân tầng trách nhiệm

~~~text
HTTP request + database
        |
        v
Immutable RawOrder / snapshots
        |
        v
validate(raw) -> Result<Order>
        |
        v
checkLimit(order) -> Result<Order>
        |
        v
quote(order, policy) -> Receipt
        |
        v
Shell: persist + response + audit
~~~

Lợi ích là **có thể chỉ ra và kiểm từng hợp đồng**:

- Validation có mục tiêu xử lý input không hợp lệ mà không ném exception miền dự kiến.
- `Order` có cấu trúc bất biến; `quote` không đọc DB hay clock.
- Error propagation qua `Result` được quy định.
- Persistence/audit được kiểm riêng, có giao thức transaction.

Thiết kế B có thêm **value types, code chuyển đổi và cấp phát**. Đây là chi phí thực. Khi phép tính rất đơn giản, không cần tạo một framework quá lớn; nhưng với quy tắc phức tạp hoặc nhiều adapter, **độ rõ của hợp đồng** thường có giá trị hơn vài dòng tiết kiệm được.

## 14. Case study: đánh giá pipeline kiểm tra đơn hàng và báo giá

Ta xây một phiên bản nhỏ của thiết kế B nhằm trả lời ba câu hỏi:

1. **Totality:** dữ liệu sai (`null`, trường trống, số âm, số quá lớn) có được biểu diễn thành lỗi dự kiến, thay vì để `parseInt` hoặc `get(0)` ném ngoại lệ không giải thích?
2. **Purity:** phép tính có chỉ đọc snapshot, không sửa danh sách nguồn, không đọc đồng hồ/DB và không ghi audit?
3. **Composability:** validator, bước giới hạn nghiệp vụ và phép định giá có thể nối qua `Result` mà không tạo `Result<Result<...>>` hoặc nuốt mất lỗi?

### 14.1. Đặc tả minh họa

Input raw:

~~~text
RawOrder(
  orderId: String?,
  lines: List<RawLine>?
)

RawLine(
  sku: String?,
  quantityText: String?,
  unitPriceCentsText: String?
)
~~~

Với các giá trị nullable, dấu `?` ở đây là **ký hiệu mô tả**, không phải cú pháp Java. Dữ liệu đến từ adapter có thể thiếu trường hoặc sai định dạng.

Hợp đồng:

- `orderId` sau `strip()` phải khác rỗng.
- `sku` sau `strip()` và `toUpperCase(Locale.ROOT)` phải khớp `[A-Z0-9_-]+`.
- `quantityText` phải là 1–10 ký tự chữ số thập phân và có giá trị từ `1` đến `Integer.MAX_VALUE`.
- `unitPriceCentsText` phải là 1–20 ký tự chữ số thập phân không âm.
- Danh sách có ít nhất một dòng. Một request sau validation có tối đa **100 dòng** theo quy tắc nghiệp vụ minh họa.
- Giá được lưu bằng **đơn vị nhỏ nhất** (`BigInteger`), không dùng `double`.
- Discount và tax nằm trong 0–10000 basis points, được chốt trong một `Policy` hợp lệ.
- Discount tính cấp đơn hàng, thuế tính trên **net sau discount**; đều làm tròn HALF_UP tại **cấp tổng**.
- Output gồm `Receipt` bất biến với các tổng có phương trình đối soát.
- Lỗi dữ liệu raw là `Failure(List<Issue>)`, mỗi issue có vị trí trường và mã lỗi.

Hai loại bất biến của thiết kế:

~~~text
Validation:
  input lỗi -> Failure(issues) có kiểu.

Calculation:
  valid Order + valid Policy -> Receipt.
  subtotal - discount = net.
  net + tax = total.
~~~

**Giới hạn:** trong bài không xử lý currency conversion, nhiều mức thuế, phí vận chuyển, refund hoặc thanh toán thật. Mỗi khoản này cần chính sách có tên và test riêng trước khi mở rộng.

### 14.2. Sơ đồ hợp thành

~~~text
 RawOrder (được copy cấu trúc ở adapter)
                   |
                   v
    validate(raw) : Result<Order>
            |                |
            | Failure        | Success
            v                v
          return       checkLimit(order)
                             |
                  +----------+----------+
                  |                     |
               Failure                Success
                  |                     |
                  v                     v
                return                quote
                                        |
                                        v
                                   Receipt
                                        |
                                        v
                                 Success<Receipt>
~~~

Một `Failure` ở bất cứ bước nào được chuyển tiếp. Các bước downstream không bị gọi khi không có dữ liệu hợp lệ.

## 15. Mã Java 17 hoàn chỉnh: `DesignEvaluationDemo`

Đoạn dưới được thiết kế như **một tệp độc lập** tên `DesignEvaluationDemo.java`. Nó không cần dependency runtime ngoài JDK. Phần `main` chỉ **in kết quả để trình diễn**, còn `validate`, `checkLimit` và `quote` là các bước tính giá trị.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;

public final class DesignEvaluationDemo {
    private static final BigInteger BPS = BigInteger.valueOf(10_000);

    record Issue(String path, String code) {
        Issue {
            Objects.requireNonNull(path, "path");
            Objects.requireNonNull(code, "code");
            if (path.isBlank() || code.isBlank()) {
                throw new IllegalArgumentException("Blank issue");
            }
        }
    }

    // Result có hai nhánh; lỗi là một value object.
    sealed interface Result<T> permits Success, Failure {
        <U> Result<U> map(
            Function<? super T, ? extends U> mapper);

        <U> Result<U> flatMap(
            Function<? super T, ? extends Result<U>> mapper);
    }

    record Success<T>(T value) implements Result<T> {
        Success {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Success<>(
                Objects.requireNonNull(
                    mapper.apply(value), "mapped value"
                )
            );
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped result"
            );
        }
    }

    record Failure<T>(List<Issue> issues) implements Result<T> {
        Failure {
            issues = List.copyOf(
                Objects.requireNonNull(issues, "issues")
            );
            if (issues.isEmpty()) {
                throw new IllegalArgumentException(
                    "Failure needs at least one issue"
                );
            }
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Failure<>(issues);
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Failure<>(issues);
        }
    }

    // DTO thô; cho phép field null để validation mô tả lỗi.
    record RawLine(
        String sku, String quantityText, String unitPriceCentsText
    ) {}

    record RawOrder(String orderId, List<RawLine> lines) {
        RawOrder {
            // Không dùng List.copyOf ở đây: input raw có thể chứa null,
            // và chính validator phải báo lỗi theo field.
            // Copy mới + wrapper không sửa được hỗ trợ null element.
            if (lines != null) {
                lines = Collections.unmodifiableList(
                    new ArrayList<>(lines)
                );
            }
        }
    }

    // Sau validation, miền đã được thu hẹp.
    record Line(String sku, int quantity, BigInteger unitCents) {
        Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitCents, "unitCents");
            if (!sku.matches("[A-Z0-9_-]+")
                    || quantity <= 0 || unitCents.signum() < 0) {
                throw new IllegalArgumentException("Invalid Line");
            }
        }
    }

    record Order(String orderId, List<Line> lines) {
        Order {
            orderId = Objects.requireNonNull(orderId, "orderId").strip();
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            if (orderId.isEmpty() || lines.isEmpty()) {
                throw new IllegalArgumentException("Invalid Order");
            }
        }
    }

    record Policy(int discountBps, int taxBps) {
        Policy {
            if (discountBps < 0 || discountBps > 10_000
                    || taxBps < 0 || taxBps > 10_000) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    record LineTotal(
        String sku, int quantity, BigInteger grossCents
    ) {
        LineTotal {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(grossCents, "grossCents");
            if (sku.isBlank() || quantity <= 0
                    || grossCents.signum() < 0) {
                throw new IllegalArgumentException("Invalid LineTotal");
            }
        }
    }

    record Receipt(
        String orderId,
        List<LineTotal> lines,
        BigInteger subtotalCents,
        BigInteger discountCents,
        BigInteger netCents,
        BigInteger taxCents,
        BigInteger totalCents
    ) {
        Receipt {
            Objects.requireNonNull(orderId, "orderId");
            lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
            Objects.requireNonNull(subtotalCents, "subtotalCents");
            Objects.requireNonNull(discountCents, "discountCents");
            Objects.requireNonNull(netCents, "netCents");
            Objects.requireNonNull(taxCents, "taxCents");
            Objects.requireNonNull(totalCents, "totalCents");

            BigInteger sumGross = lines.stream()
                .map(LineTotal::grossCents)
                .reduce(BigInteger.ZERO, BigInteger::add);

            if (orderId.isBlank() || lines.isEmpty()
                    || discountCents.signum() < 0
                    || netCents.signum() < 0
                    || taxCents.signum() < 0
                    || !subtotalCents.equals(sumGross)
                    || !subtotalCents.equals(
                        discountCents.add(netCents))
                    || !totalCents.equals(
                        netCents.add(taxCents))) {
                throw new IllegalArgumentException(
                    "Receipt does not reconcile"
                );
            }
        }
    }

    private static Integer parsePositiveQuantity(String raw) {
        if (raw == null) return null;
        String text = raw.strip();
        if (!text.matches("[0-9]{1,10}")) return null;

        BigInteger parsed = new BigInteger(text);
        if (parsed.signum() <= 0
                || parsed.compareTo(
                    BigInteger.valueOf(Integer.MAX_VALUE)) > 0) {
            return null;
        }
        return parsed.intValueExact();
    }

    private static BigInteger parseNonNegativeCents(String raw) {
        if (raw == null) return null;
        String text = raw.strip();
        if (!text.matches("[0-9]{1,20}")) return null;
        return new BigInteger(text);
    }

    // Validation tích lũy nhiều lỗi độc lập.
    static Result<Order> validate(RawOrder raw) {
        if (raw == null) {
            return new Failure<>(List.of(
                new Issue("request", "required")
            ));
        }

        List<Issue> issues = new ArrayList<>();
        List<Line> accepted = new ArrayList<>();

        String id = raw.orderId() == null
            ? null : raw.orderId().strip();
        if (id == null || id.isEmpty()) {
            issues.add(new Issue("orderId", "required"));
        }

        List<RawLine> inputLines = raw.lines();
        if (inputLines == null || inputLines.isEmpty()) {
            issues.add(new Issue("lines", "required"));
        } else {
            for (int i = 0; i < inputLines.size(); i++) {
                RawLine row = inputLines.get(i);
                String path = "lines[" + i + "]";

                if (row == null) {
                    issues.add(new Issue(path, "required"));
                    continue;
                }

                String sku = row.sku() == null
                    ? null : row.sku().strip()
                        .toUpperCase(Locale.ROOT);
                if (sku == null || !sku.matches("[A-Z0-9_-]+")) {
                    issues.add(new Issue(path + ".sku", "invalid"));
                    sku = null;
                }

                Integer quantity =
                    parsePositiveQuantity(row.quantityText());
                if (quantity == null) {
                    issues.add(new Issue(
                        path + ".quantity", "invalid"
                    ));
                }

                BigInteger unit =
                    parseNonNegativeCents(row.unitPriceCentsText());
                if (unit == null) {
                    issues.add(new Issue(
                        path + ".unitPriceCents", "invalid"
                    ));
                }

                if (sku != null && quantity != null && unit != null) {
                    accepted.add(new Line(sku, quantity, unit));
                }
            }
        }

        if (!issues.isEmpty()) {
            return new Failure<>(issues);
        }
        return new Success<>(new Order(id, accepted));
    }

    // Một rule phụ thuộc vào Order đã được validate.
    static Result<Order> checkLimit(Order order) {
        Objects.requireNonNull(order, "order");
        if (order.lines().size() > 100) {
            return new Failure<>(List.of(
                new Issue("lines", "too_many")
            ));
        }
        return new Success<>(order);
    }

    // HALF_UP trên số không âm, làm tròn ở cấp tổng.
    private static BigInteger applyBps(
            BigInteger amount, int basisPoints) {
        BigInteger[] qr = amount
            .multiply(BigInteger.valueOf(basisPoints))
            .divideAndRemainder(BPS);
        return qr[1].shiftLeft(1).compareTo(BPS) >= 0
            ? qr[0].add(BigInteger.ONE)
            : qr[0];
    }

    // Pure core: trên Order/Policy hợp lệ, không đọc IO/global state.
    static Receipt quote(Order order, Policy policy) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(policy, "policy");

        List<LineTotal> totals = order.lines().stream()
            .map(line -> new LineTotal(
                line.sku(),
                line.quantity(),
                line.unitCents().multiply(
                    BigInteger.valueOf(line.quantity())
                )
            ))
            .toList();

        BigInteger subtotal = totals.stream()
            .map(LineTotal::grossCents)
            .reduce(BigInteger.ZERO, BigInteger::add);
        BigInteger discount = applyBps(
            subtotal, policy.discountBps());
        BigInteger net = subtotal.subtract(discount);
        BigInteger tax = applyBps(net, policy.taxBps());
        BigInteger total = net.add(tax);

        return new Receipt(
            order.orderId(), totals,
            subtotal, discount, net, tax, total
        );
    }

    // Hợp thành: validation -> rule -> deterministic calculation.
    static Result<Receipt> evaluate(
            RawOrder raw, Policy policy) {
        if (policy == null) {
            return new Failure<>(List.of(
                new Issue("policy", "required")
            ));
        }
        return validate(raw)
            .flatMap(order -> checkLimit(order))
            .map(order -> quote(order, policy));
    }

    // Shell minh họa: audit là effect, không nằm trong quote.
    static Result<Receipt> handle(
            RawOrder raw,
            Policy policy,
            Consumer<Result<Receipt>> audit) {
        Objects.requireNonNull(audit, "audit");
        Result<Receipt> result = evaluate(raw, policy);
        audit.accept(result);
        return result;
    }

    public static void main(String[] args) {
        RawOrder order = new RawOrder(
            " ORD-1 ",
            List.of(
                new RawLine(" java ", "2", "1000"),
                new RawLine("FP", "1", "500")
            )
        );
        Policy policy = new Policy(1_000, 800);

        Result<Receipt> good = evaluate(order, policy);
        System.out.println(good);
        // Success với subtotal=2500, discount=250,
        // net=2250, tax=180, total=2430.

        RawOrder bad = new RawOrder(
            " ",
            List.of(
                new RawLine(" ", "0", "-1"),
                new RawLine("BAD SKU", "abc", "2.3")
            )
        );
        System.out.println(evaluate(bad, policy));
        // Failure với nhiều Issue: orderId, sku,
        // quantity và unitPriceCents của từng dòng.

        handle(order, policy,
            result -> System.out.println("AUDIT: " + result));
    }
}
~~~

### 15.1. Phân tích totality theo đúng miền

`validate` xử lý:

- `raw == null` thành `Failure(request.required)`.
- `orderId == null`/blank thành lỗi field.
- List null, empty và phần tử null thành lỗi có vị trí.
- SKU null/blank/ký tự ngoài quy tắc.
- Quantity không phải số thập phân, bằng 0, âm, vượt `int` hoặc quá dài.
- Đơn giá thiếu, âm, có dấu phẩy/dấu chấm hoặc vượt 20 ký tự.

Những lỗi dữ liệu dự kiến không đi qua `NumberFormatException` không bắt được vì regex và giới hạn được kiểm trước khi parse. `validate` vẫn giả định runtime có đủ tài nguyên để tạo issue list, parse chuỗi và copy dữ liệu đầu vào. **Totality ở mức domain không phải bảo đảm không bao giờ `OutOfMemoryError`.**

`Policy` là kiểu đã validate invariant tại constructor. Nếu caller cố `new Policy(-1,800)`, constructor ném `IllegalArgumentException`: đây là lỗi **tạo giá trị miền sai**. `evaluate` tiếp nhận `policy == null` như `Failure(policy.required)`. Do đó phải mô tả đầy đủ: `evaluate` total đối với **RawOrder được biểu diễn bằng model này** và **Policy hợp lệ hoặc null**, trong điều kiện tính toán hữu hạn và đủ tài nguyên.

### 15.2. Phân tích purity

`quote` chỉ nhận `Order`/`Policy` bất biến và trả `Receipt` bất biến. Mọi con số ở đây thuộc kiểu `BigInteger` và không phụ thuộc vào clock, database hoặc random.

`validate` đọc `RawOrder` chứa các `String` và một **list được sao chép trong constructor**. Với input ổn định, các giá trị lỗi được quyết định bởi input; nó không cập nhật raw và chỉ dùng `ArrayList` cục bộ. `checkLimit` cũng không sửa Order.

`handle` **không thuần**, vì thực thi callback `audit.accept`. Nó là phần minh họa của **imperative shell**. Đưa audit vào `quote` sẽ gây khó khi memoize, retry hoặc chạy property test.

### 15.3. Phân tích khả năng hợp thành

`validate` trả `Result<Order>`, `checkLimit` có dạng `Order -> Result<Order>`, `quote` có dạng `(Order,Policy) -> Receipt`:

~~~text
validate(raw)
    .flatMap(checkLimit)
    .map(order -> quote(order, policy))

Result<Order>
  -> Result<Order>
  -> Result<Receipt>
~~~

`flatMap` tránh `Result<Result<Order>>`; `map` hợp lý vì `quote` trả một **giá trị thuần**, không trả một `Result` mới.

### 15.4. Tại sao tích lũy lỗi dùng `ArrayList` cục bộ vẫn phù hợp?

Trong `validate`, `issues` và `accepted` là List **riêng của lời gọi**, không rò mutable reference sau khi return. `Failure`/`Order` tạo snapshot bằng `List.copyOf`. Việc dùng một vòng lặp và local mutation giúp code validation rõ thứ tự và có thể nhanh hơn nhiều bản intermediate list.

Tính thuần về hành vi **không yêu cầu mọi dòng code phải là biểu thức một dòng**, miễn không có state bên ngoài bị sửa và dữ liệu đầu ra không phụ thuộc vào lịch sử gọi.

### 15.5. Bất biến của Receipt

~~~text
sum(line.grossCents) = receipt.subtotalCents
receipt.subtotalCents = receipt.discountCents + receipt.netCents
receipt.totalCents = receipt.netCents + receipt.taxCents
0 <= discountCents, netCents, taxCents
~~~

Constructor `Receipt` kiểm các phương trình này. Nó **không biết rate** dùng để tính discount và tax, nên không thể tự chứng minh hai số ấy đúng theo policy. Để audit đủ trong hệ thống thật, cần lưu **policy version hoặc snapshot policy** trong chứng từ, rồi có kiểm thử độc lập phép tính rate.

### 15.6. Bảo vệ input ở hai thời điểm

`RawOrder` cho phép input null để validator báo lỗi, nhưng nếu list khác null thì constructor tạo một **bản sao list mới** rồi bọc unmodifiable view; khác với `Collections.unmodifiableList(original)` vốn chỉ là view live lên backing mutable.

Các `RawLine` chỉ có `String` bất biến, nên không còn mutable element ở tầng đó. Nếu trong tương lai một `RawLine` chứa `List<MutableTag>`, phải snapshot sâu hơn. **Đang copy không có nghĩa có snapshot đồng thời nhất quán khi nguồn bị thread khác sửa**; đó là hợp đồng của boundary sở hữu mutable data.

### 15.7. Hạn chế có chủ ý của case study

Để tập trung đánh giá thiết kế, ví dụ chưa làm:

- Giới hạn độ lớn request **trước khi** tạo `RawOrder` (nên được thực hiện ở HTTP/decoder để tránh memory exhaustion).
- Tính thuế nhiều mức, currency conversion, promotion eligibility hoặc refund.
- Xử lý async I/O, cancellation, transaction hoặc exactly-once audit.
- Chứng minh tối ưu hiệu năng, bounded memory và mọi lịch chạy song song.

Các giới hạn này là **mục cần bổ sung khi áp dụng production**, không phải lý do gộp mọi trách nhiệm vào một hàm.

## 16. JUnit Jupiter: kiểm từng trục bằng bằng chứng độc lập

Một chương trình có vẻ đúng khi chạy `main` chưa đủ để đạt điểm cao trong rubric. Bộ test nên có:

- Giá trị mong đợi **tính bằng tay**, không phải gọi hai lần cùng implementation.
- Input lỗi và giới hạn biên.
- Bằng chứng output không alias với nguồn mutable.
- Luật `map`/`flatMap` trên **cả Success và Failure**.
- Bằng chứng audit chỉ chạy ở shell.
- Property đối soát bằng những luật độc lập.

Lớp sau dùng JUnit Jupiter 5, đặt **cùng package** với `DesignEvaluationDemo`. Các hàm helper chỉ để kiểm tra giá trị của Result, không phải API production.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class DesignEvaluationDemoTest {

    static DesignEvaluationDemo.RawOrder sample() {
        return new DesignEvaluationDemo.RawOrder(
            " ORD-1 ",
            List.of(
                new DesignEvaluationDemo.RawLine(
                    " java ", "2", "1000"),
                new DesignEvaluationDemo.RawLine(
                    "FP", "1", "500")
            )
        );
    }

    static DesignEvaluationDemo.Policy policy() {
        return new DesignEvaluationDemo.Policy(1_000, 800);
    }

    static DesignEvaluationDemo.Receipt receipt(
            DesignEvaluationDemo.Result<
                DesignEvaluationDemo.Receipt> result) {
        if (result instanceof DesignEvaluationDemo.Success<?> s) {
            return (DesignEvaluationDemo.Receipt) s.value();
        }
        fail("Expected Success but got " + result);
        throw new AssertionError("unreachable");
    }

    static List<DesignEvaluationDemo.Issue> issues(
            DesignEvaluationDemo.Result<?> result) {
        if (result instanceof DesignEvaluationDemo.Failure<?> f) {
            return f.issues();
        }
        fail("Expected Failure but got " + result);
        throw new AssertionError("unreachable");
    }

    @Test
    void totalValuesFollowDeclaredRoundingPolicy() {
        var actual = receipt(
            DesignEvaluationDemo.evaluate(sample(), policy())
        );

        assertEquals(BigInteger.valueOf(2500),
            actual.subtotalCents());
        assertEquals(BigInteger.valueOf(250),
            actual.discountCents());
        assertEquals(BigInteger.valueOf(2250),
            actual.netCents());
        assertEquals(BigInteger.valueOf(180),
            actual.taxCents());
        assertEquals(BigInteger.valueOf(2430),
            actual.totalCents());
    }

    @Test
    void independentFieldErrorsAreAccumulated() {
        var bad = new DesignEvaluationDemo.RawOrder(
            " ",
            List.of(
                new DesignEvaluationDemo.RawLine(
                    " ", "0", "-1"),
                new DesignEvaluationDemo.RawLine(
                    "BAD SKU", "abc", "2.3")
            )
        );

        assertEquals(
            List.of(
                new DesignEvaluationDemo.Issue(
                    "orderId", "required"),
                new DesignEvaluationDemo.Issue(
                    "lines[0].sku", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[0].quantity", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[0].unitPriceCents", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[1].sku", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[1].quantity", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[1].unitPriceCents", "invalid")
            ),
            issues(DesignEvaluationDemo.evaluate(bad, policy()))
        );
    }

    @Test
    void nullRawAndNullPolicyBecomeTypedFailures() {
        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "request", "required")),
            issues(DesignEvaluationDemo.evaluate(null, policy()))
        );
        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "policy", "required")),
            issues(DesignEvaluationDemo.evaluate(sample(), null))
        );
    }

    @Test
    void emptyLinesAndNullElementAreHandled() {
        var empty = new DesignEvaluationDemo.RawOrder(
            "A", List.of()
        );
        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "lines", "required")),
            issues(DesignEvaluationDemo.evaluate(empty, policy()))
        );

        List<DesignEvaluationDemo.RawLine> oneNull =
            new ArrayList<>();
        oneNull.add(null);

        var withNull = new DesignEvaluationDemo.RawOrder(
            "A", oneNull
        );
        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "lines[0]", "required")),
            issues(DesignEvaluationDemo.evaluate(withNull, policy()))
        );
    }

    @Test
    void invalidQuantityDoesNotLeakNumberFormatException() {
        var tooLarge = new DesignEvaluationDemo.RawOrder(
            "A", List.of(new DesignEvaluationDemo.RawLine(
                "X", "2147483648", "10"
            ))
        );

        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "lines[0].quantity", "invalid")),
            issues(DesignEvaluationDemo.evaluate(
                tooLarge, policy()
            ))
        );
    }

    @Test
    void aHundredAndOneLinesFailBusinessLimit() {
        List<DesignEvaluationDemo.RawLine> lines =
            new ArrayList<>();
        for (int i = 0; i < 101; i++) {
            lines.add(new DesignEvaluationDemo.RawLine(
                "X" + i, "1", "10"
            ));
        }
        var request = new DesignEvaluationDemo.RawOrder(
            "LIMIT", lines
        );

        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "lines", "too_many")),
            issues(DesignEvaluationDemo.evaluate(
                request, policy()
            ))
        );
    }

    @Test
    void halfUpRoundsOneHalfUp() {
        var request = new DesignEvaluationDemo.RawOrder(
            "HALF", List.of(new DesignEvaluationDemo.RawLine(
                "ONE", "1", "1"
            ))
        );
        var p = new DesignEvaluationDemo.Policy(
            5_000, 800
        );
        var result = receipt(
            DesignEvaluationDemo.evaluate(request, p)
        );

        assertEquals(BigInteger.ONE,
            result.discountCents());
        assertEquals(BigInteger.ZERO, result.netCents());
        assertEquals(BigInteger.ZERO, result.taxCents());
        assertEquals(BigInteger.ZERO, result.totalCents());
    }

    @Test
    void freePriceHasZeroAmountsWithoutDivisionByZero() {
        var raw = new DesignEvaluationDemo.RawOrder(
            "FREE", List.of(new DesignEvaluationDemo.RawLine(
                "GIFT", "10", "0"
            ))
        );
        var result = receipt(
            DesignEvaluationDemo.evaluate(raw, policy())
        );
        assertEquals(BigInteger.ZERO,
            result.subtotalCents());
        assertEquals(BigInteger.ZERO,
            result.totalCents());
    }

    @Test
    void bigIntegerKeepsExactProductBeyondLong() {
        var raw = new DesignEvaluationDemo.RawOrder(
            "HUGE", List.of(new DesignEvaluationDemo.RawLine(
                "BIG", "2147483647", "99999999999999999999"
            ))
        );
        var noRates = new DesignEvaluationDemo.Policy(0, 0);
        var result = receipt(
            DesignEvaluationDemo.evaluate(raw, noRates)
        );

        assertEquals(
            new BigInteger("99999999999999999999")
                .multiply(BigInteger.valueOf(Integer.MAX_VALUE)),
            result.totalCents()
        );
    }

    @Test
    void originalListChangesCannotRewriteRawSnapshot() {
        List<DesignEvaluationDemo.RawLine> source =
            new ArrayList<>(List.of(
                new DesignEvaluationDemo.RawLine(
                    "X", "2", "100")
            ));
        var frozen = new DesignEvaluationDemo.RawOrder(
            "A", source
        );
        var p = new DesignEvaluationDemo.Policy(0, 0);

        var before = DesignEvaluationDemo.evaluate(frozen, p);
        source.clear();
        source.add(new DesignEvaluationDemo.RawLine(
            "Y", "10", "999"
        ));
        var after = DesignEvaluationDemo.evaluate(frozen, p);

        assertEquals(before, after);
        assertEquals(BigInteger.valueOf(200),
            receipt(after).totalCents());
        assertThrows(UnsupportedOperationException.class,
            () -> frozen.lines().clear());
    }

    @Test
    void receiptLinesAreUnmodifiable() {
        var result = receipt(
            DesignEvaluationDemo.evaluate(sample(), policy())
        );

        assertThrows(UnsupportedOperationException.class,
            () -> result.lines().clear());
        assertEquals(2, result.lines().size());
    }

    @Test
    void failureShortCircuitsMapAndFlatMap() {
        var calls = new AtomicInteger();
        DesignEvaluationDemo.Result<Integer> failed =
            new DesignEvaluationDemo.Failure<>(List.of(
                new DesignEvaluationDemo.Issue("x", "invalid")
            ));

        var mapped = failed.map(x -> {
            calls.incrementAndGet();
            return x + 1;
        });
        var bound = failed.flatMap(x -> {
            calls.incrementAndGet();
            return new DesignEvaluationDemo.Success<>(x + 1);
        });

        assertEquals(0, calls.get());
        assertEquals(issues(failed), issues(mapped));
        assertEquals(issues(failed), issues(bound));
    }

    @Test
    void functorLawsHoldForPureMappingFunctions() {
        DesignEvaluationDemo.Result<Integer> good =
            new DesignEvaluationDemo.Success<>(3);
        DesignEvaluationDemo.Result<Integer> bad =
            new DesignEvaluationDemo.Failure<>(List.of(
                new DesignEvaluationDemo.Issue("x", "bad")
            ));

        Function<Integer, Integer> add = x -> x + 2;
        Function<Integer, String> label = x -> "N" + x;

        for (var result : List.of(good, bad)) {
            assertEquals(result, result.map(x -> x));
            assertEquals(
                result.map(add).map(label),
                result.map(add.andThen(label))
            );
        }
    }

    @Test
    void monadLawsHoldForPureResultFunctions() {
        Function<Integer, DesignEvaluationDemo.Result<Integer>> f =
            x -> new DesignEvaluationDemo.Success<>(x + 2);
        Function<Integer, DesignEvaluationDemo.Result<String>> g =
            x -> new DesignEvaluationDemo.Success<>("N" + x);

        DesignEvaluationDemo.Result<Integer> m =
            new DesignEvaluationDemo.Success<>(3);
        DesignEvaluationDemo.Result<Integer> failed =
            new DesignEvaluationDemo.Failure<>(List.of(
                new DesignEvaluationDemo.Issue("x", "bad")
            ));

        assertEquals(
            f.apply(3),
            new DesignEvaluationDemo.Success<>(3).flatMap(f)
        );
        assertEquals(
            m,
            m.flatMap(x -> new DesignEvaluationDemo.Success<>(x))
        );
        assertEquals(
            m.flatMap(f).flatMap(g),
            m.flatMap(x -> f.apply(x).flatMap(g))
        );
        assertEquals(
            failed.flatMap(f).flatMap(g),
            failed.flatMap(x -> f.apply(x).flatMap(g))
        );
    }

    @Test
    void auditIsAnExplicitEffectInShellOnly() {
        var auditCount = new AtomicInteger();
        var coreValue =
            DesignEvaluationDemo.evaluate(sample(), policy());

        assertEquals(0, auditCount.get());
        var shellValue = DesignEvaluationDemo.handle(
            sample(), policy(), result ->
                auditCount.incrementAndGet()
        );

        assertEquals(coreValue, shellValue);
        assertEquals(1, auditCount.get());
    }

    @Test
    void receiptRejectsInconsistentTotals() {
        var valid = receipt(
            DesignEvaluationDemo.evaluate(sample(), policy())
        );

        assertThrows(IllegalArgumentException.class,
            () -> new DesignEvaluationDemo.Receipt(
                valid.orderId(), valid.lines(),
                valid.subtotalCents(), valid.discountCents(),
                valid.netCents(), valid.taxCents(),
                BigInteger.ONE
            ));
    }

    @Test
    void invalidPolicyCannotBeConstructed() {
        assertThrows(IllegalArgumentException.class,
            () -> new DesignEvaluationDemo.Policy(10_001, 0));
        assertThrows(IllegalArgumentException.class,
            () -> new DesignEvaluationDemo.Policy(0, -1));
    }
}
~~~

### 16.1. Vì sao không chỉ kiểm một `assertEquals`?

Hai implementation có thể cùng trả `total=2430` cho ví dụ chuẩn mà vẫn khác ở:

- Input rỗng hoặc null.
- Quantity quá giới hạn.
- Một field lỗi trong khi field khác hợp lệ.
- Source list bị sửa sau khi tạo request.
- Success và Failure có gọi callback không.
- Audit có bị gọi ngay trong core.
- Làm tròn ở `0,5` đơn vị.

Bộ test cần **tấn công mỗi lời hứa** của hợp đồng, thay vì chỉ so đầu ra cho một vài con số dễ tính.

### 16.2. Kiểm thử luật cần cả nhánh Failure

Nếu chỉ test `Success`, một implementation `map` vô tình gọi mapper trên `Failure` vẫn có thể qua hết test luật trong miền success. Kiểm **cả hai nhánh** để thấy:

~~~text
Failure(issues).map(f) == Failure(issues)
Failure(issues).flatMap(f) == Failure(issues)
~~~

trong đó callback **không được gọi**. Các equality ở đây là equality về cấu trúc và giá trị issue, không yêu cầu cùng reference.

### 16.3. Unit test không phải bằng chứng chống mọi race

Bộ test chưa kiểm concurrency trên input bị mutate đồng thời. Trong một hệ thống HTTP/ORM thật, adapter phải đảm bảo `RawOrder` được tạo từ **một nguồn nhất quán** và policy đã được version hóa. Snapshot record cuối cùng không thể tự chữa việc đọc nhiều trường ở các thời điểm không tương thích.

### 16.4. Xác định giới hạn của bộ kiểm thử

Những ví dụ trên là **mã JUnit minh họa** cho STEP 4. Chưa thực hiện biên dịch, chạy test hoặc đo coverage trong bước soạn tài liệu này. Vòng chạy/QA tiếp theo nên kiểm code theo đúng phiên bản Java và JUnit của hệ thống, bổ sung test tích hợp với decoder/DB và benchmark nếu có SLA.

## 17. Property-based testing: kiểm totality và purity trên nhiều input

Một bộ test ví dụ cố định dễ bỏ sót ca hiếm. Property-based testing sinh nhiều input theo miền đã định và kiểm những luật **đúng với mọi input hợp lệ**.

### 17.1. Property: mọi RawOrder biểu diễn được đều cho Result có kiểu

~~~text
for each generated RawOrder:
    result = validate(raw)
    assert result is Success<Order> or Failure<Issues>
    assert result has no null value/issue
~~~

Generator nên tạo:

- `null` RawOrder.
- `orderId` null, blank, whitespace, hợp lệ.
- `lines` null, empty, chứa phần tử null.
- SKU ASCII hợp lệ, ký tự đặc biệt, Unicode, nhiều whitespace.
- Quantity `0`, số dương nhỏ, `2147483647`, `2147483648`, chữ, dấu âm.
- Price `"0"`, `"1"`, tối đa 20 chữ số, 21 chữ số, `"1.2"`, dấu âm.

**Giới hạn:** Nếu generator sinh input dài hàng gigabyte hoặc dữ liệu bị sửa đồng thời, không thể coi test thất bại vì hết heap là một bằng chứng rằng thiết kế domain validation sai theo cùng cách như input `"abc"`. Phải xác định thêm **resource budget** và guard ở boundary.

### 17.2. Property: purity theo value equality

~~~text
given immutable RawOrder raw and valid Policy p:
    result1 = evaluate(raw,p)
    result2 = evaluate(raw,p)
    assert result1 == result2 by value equality
    assert raw fields unchanged
~~~

Không kiểm bằng reference identity (`result1 == result2` trong Java) vì hai lần gọi có thể cấp phát hai `Success`/`Receipt` mới có **cùng giá trị**.

### 17.3. Property: đối soát Receipt

\[
\begin{aligned}
S &= \sum_i gross_i\\
N &= S-D\\
P &= N+T\\
D &= \operatorname{HALF\_UP}(S\cdot discountBps/10000)\\
T &= \operatorname{HALF\_UP}(N\cdot taxBps/10000).
\end{aligned}
\]

Property test nên có **một oracle độc lập** cho rounding, không chỉ gọi lại `quote` để lấy expected. Nếu `Receipt` constructor kiểm `S=D+N`, một implementation sai cả `D` và `N` vẫn có thể thỏa phương trình mà không đúng **tỷ lệ discount**. Vì vậy cần test rate logic bằng ví dụ và công thức độc lập.

### 17.4. Metamorphic relation: không đổi tổng khi đảo dòng

Trong case study, `Receipt` giữ **thứ tự dòng theo RawOrder**, nên đảo dòng có thể làm `Receipt.equals` khác. Tuy nhiên, khi mọi dòng hợp lệ và policy không phụ thuộc thứ tự:

~~~text
subtotal(permutation(lines)) == subtotal(lines)
discount(permutation(lines)) == discount(lines)
net(permutation(lines)) == net(lines)
tax(permutation(lines)) == tax(lines)
total(permutation(lines)) == total(lines)
~~~

Không khẳng định **toàn bộ `Receipt`** bằng nhau, vì `List<LineTotal>` giữ encounter order. Đây là ví dụ cần phân biệt **giá trị tổng hợp** với **thứ tự danh sách kết quả**.

### 17.5. Shrinking: phản ví dụ nhỏ dễ phân tích hơn

Nếu validator bị lỗi với một list gồm hàng trăm trường, framework property-based có thể rút xuống:

~~~text
RawOrder("A", [RawLine("X", "2147483648", "1")])
~~~

Lúc ấy reviewer thấy ngay **một lượng số vượt `Integer.MAX_VALUE`**. Test sinh ngẫu nhiên hiệu quả khi có shrinker giữ các điều kiện miền và báo đủ seed/case để tái lập.

## 18. Mutation testing: bộ test có bắt đúng lỗi review không?

Mutation testing cố ý đưa thay đổi nhỏ vào implementation rồi kiểm xem suite có fail. Với rubric này, những *mutant* đáng chú ý:

| Thay đổi lỗi | Trục bị ảnh hưởng | Test cần phát hiện |
| --- | --- | --- |
| Bỏ kiểm quantity dương | Totality/invariant | Quantity 0, âm |
| Dùng `Integer.parseInt` trực tiếp | Totality | Số quá lớn, chữ |
| Chỉ trả lỗi field đầu tiên | Validation contract | Nhiều lỗi cùng lúc |
| Giữ list nguồn trực tiếp | Purity/ownership | Sửa list sau constructor |
| Đọc clock trong `quote` | Purity | Test dependency/replay, code review |
| Gọi audit trong `map` | Purity/effect | Fake audit/side-effect test |
| Không short-circuit Failure | Composition | Counter callback trên Failure |
| `map` trả nested Result sai | Composition/type | Unit test luồng thành công/lỗi |
| Thay HALF_UP bằng floor | Numerical contract | Test biên 0,5 |
| Dùng `long` cho tổng lớn | Correctness/resource | Test BigInteger lớn |
| Bỏ một component dependency khỏi cache key | Purity/correctness | Property cùng key nhưng giá khác |
| `Receipt` không kiểm đối soát | Domain invariant | Tạo Receipt giả không hợp lệ |

Không phải mọi mutant đều có thể được một công cụ tự động tạo ra, đặc biệt các lỗi về **aliasing** và **dependency ẩn**. Một mutant có thể tương đương về hành vi với mã gốc trên miền đầu vào hợp lệ; khi đó việc nó “sống” không mặc định chứng minh test suite yếu.

## 19. Dùng rubric để review case study sau khi refactor

Một bảng review có thể trông như sau. Điểm ở đây là **minh họa cách đánh giá dựa trên code đã trình bày**, không phải kết quả audit production hay test chạy thực tế.

| Tiêu chí | Thiết kế A: method gộp | Thiết kế B: pipeline mẫu | Bằng chứng/giới hạn của B |
| --- | --- | --- | --- |
| T1. Miền input | Không có hợp đồng rõ | Có | SKU, quantity, unit price, ID đều được validate |
| T2. Error model | Exception/ngầm định | Có `Failure(Issue)` | Nhiều field lỗi được ghi lại; lỗi hạ tầng tách riêng |
| T3. Termination/resources | Không rõ | Còn thiếu | Cần guard payload size **trước** khi copy/parse |
| P1. Input dependency | Đọc giá live | Tường minh | `Order` có đơn giá, `Policy` chứa rate |
| P2. Side effects | Sửa list, ghi DB/log | Cô lập | `quote` không I/O, audit ở `handle` |
| P3. Ownership | List caller mutable | Có snapshot | `RawOrder`, `Order`, `Receipt` bảo vệ list; phần tử immutable |
| C1. Types/semantics | `long` và state hỗn hợp | Có domain types | `Order`, `Policy`, `Receipt` và basis-point rules |
| C2. Error propagation | Caller đoán lỗi | `Result` typed | `flatMap` dừng Failure, `map` nối pure quote |
| C3. Laws/testability | Khó test riêng | Có cấu trúc test | JUnit mẫu, laws và properties; chưa chạy QA |

**Kết luận review:** thiết kế B thể hiện tiến bộ rõ về 3 trục nhưng chưa nên tự gắn nhãn **“production ready”**. Thiếu resource limits ở HTTP boundary, concurrency/transaction semantics, thông tin currency và tax policy của miền thực, monitoring, performance measurements và test tích hợp.

### 19.1. Một rủi ro có thể chặn phát hành dù rubric cao

Nếu phần mềm tính **tiền thật** nhưng không có currency code và rounding policy hợp pháp, nó có thể không đáp ứng nghiệp vụ dù điểm `map`/`flatMap` rất cao. Đối với hệ thống multi-tenant, cache sai key có thể làm lộ dữ liệu. Rubric cần **nêu rủi ro chặn phát hành** và người chịu trách nhiệm xác nhận.

### 19.2. Mức phù hợp tỷ lệ với rủi ro

Một command-line tool đọc một file nhỏ có thể chỉ cần một vài hàm thuần và `Optional`, không cần tự viết generic `Result` và validation framework. Với hệ thống báo giá/định giá/ủy quyền, lỗi âm thầm nguy hiểm hơn, nên **kiểu lỗi rõ, snapshot bất biến và luật hợp thành được test** thường đáng chi phí.

### 19.3. Đừng tối ưu cho điểm số

Thay mọi exception bằng `Result` chỉ để nâng điểm “totality” có thể khiến lỗi lập trình nghiêm trọng bị ngụy trang là dữ liệu sai của khách hàng. Ngược lại, ném exception cho mọi lỗi form làm API khó giúp người dùng sửa. Đánh giá nên theo **ý nghĩa lỗi và người tiêu thụ kết quả**, không theo con số KPI của rubric.

## 20. Đánh giá ranh giới I/O và consistency

Một core đã đạt ba trục vẫn cần lớp ngoài có hợp đồng riêng:

~~~text
HTTP request
    |
    v
Bounded decode (size/time limit)
    |
    v
Capture consistent data snapshot + policy version
    |
    v
Pure validation + quote -> Result<Receipt>
    |
    v
Persist transaction / audit / outbox
    |
    v
HTTP response + retry/idempotency policy
~~~

### 20.1. Database là phụ thuộc có phiên bản

Nếu `quote` phải đọc `priceRepository.currentPrice(sku)` cho từng dòng, hai dòng có thể dùng hai phiên bản bảng giá khi có cập nhật đồng thời. Một thiết kế dễ đánh giá hơn:

~~~text
Shell:
  snapshot catalog revision R
  chuẩn bị Order với giá theo R

Core:
  quote(OrderR, PolicyR) -> ReceiptR
~~~

Lỗi khi snapshot được chụp không nhất quán là lỗi **consistency** của boundary, không được che bằng việc core dùng `record`.

### 20.2. `List.copyOf` không phải transaction

Một record có `List.copyOf` ngăn caller sửa **cấu trúc list đã chụp**, nhưng không bảo đảm mọi trường của các object nguồn được đọc cùng lúc khi writer khác đang sửa. Để có atomic snapshot, các writer/reader phải tuân thủ cùng lock, versioning protocol hoặc transaction.

### 20.3. Retry và idempotency

`Result` giúp caller phân biệt lỗi miền, nhưng không tự ngăn một email hoặc thanh toán được gửi hai lần khi retry. Shell phải định nghĩa:

- Idempotency key và uniqueness scope.
- Mốc transaction đã commit.
- Retryable vs non-retryable failure.
- Transactional outbox hoặc cơ chế giao nhận tương ứng.
- Cách trả lại kết quả cũ khi retry cùng request.

Nếu core được thiết kế thuần, việc **tính lại** cùng snapshot dễ hơn; nhưng “tính lại” khác hẳn **“thực hiện I/O một lần duy nhất”**.

### 20.4. Bảo mật là dependency của một số kết quả

Một hàm xuất báo cáo theo quyền:

~~~text
render(documentId, userRoles, policyVersion)
~~~

không thể được cache chỉ theo `documentId` nếu output đã được lọc theo vai trò. Thiếu `userRoles` hoặc policy version trong key có thể làm lộ dữ liệu giữa người dùng. Một API thỏa luật Functor không tự bảo đảm **authorization correctness**.

## 21. Lazy evaluation, parallelism và khả năng hợp thành

Các công cụ `Stream`, hàm bậc cao, Fold/reduce giúp code gọn và có thể parallelize, nhưng đánh giá phải dựa trên **hợp đồng của thao tác**.

### 21.1. Lazy pipeline có thể bỏ qua side effect

~~~java
long count = List.of(1, 2, 3).stream()
    .peek(System.out::println)
    .count();
~~~

Với nguồn có size biết được, Java có thể tối ưu `count` mà không duyệt callback `peek`. Không dùng `peek` để audit bắt buộc. Với `findFirst`/`anyMatch`, short-circuit cũng có thể không gọi mọi lambda.

**Kết luận:** một pipeline hợp thành bằng lambda nhưng có logging hoặc ghi DB trong callback có nguy cơ **khác hành vi khi đổi terminal operation**.

### 21.2. Associativity cần đúng ngữ nghĩa số học

~~~text
Integer exact sum:
  (a+b)+c = a+(b+c)

Floating point double:
  Không luôn có equality bitwise theo reassociation.
~~~

Java:

~~~java
double a = 1e16, b = -1e16, c = 1;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

Một parallel reduction dùng `double` có thể cho kết quả khác giữa các cách chia nhóm mà vẫn chỉ dùng phép tính không có side effect. **Purity không đồng nghĩa numerical determinism ở mọi strategy**, và `reduce` phải thỏa luật của accumulator/combiner với miền kiểu số và độ chính xác đã chọn.

### 21.3. Shared mutable accumulator

~~~java
List<Integer> shared = new java.util.ArrayList<>();

// Không an toàn khi nhiều worker sửa shared cùng lúc:
// source.parallelStream().forEach(shared::add);

List<Integer> good = List.of(1, 2, 3).parallelStream()
    .map(x -> x * 2)
    .toList();
~~~

`toList` giữ encounter order trên ordered stream trong ví dụ. Nhưng các callback `map` có thể chạy ở nhiều luồng không theo thứ tự input; không suy từ thứ tự kết quả rằng thứ tự side effect cũng được bảo toàn.

### 21.4. Phép toán không giao hoán

Nối chuỗi có tính kết hợp nhưng không giao hoán:

~~~text
("A" + "B") + "C" = "A" + ("B" + "C")
"A" + "B" != "B" + "A"
~~~

Một phép hợp thành đúng cần bảo toàn **order nếu order thuộc ngữ nghĩa**. Không nên đổi một ordered reduction thành unordered chỉ vì muốn nhanh hơn.

## 22. Đánh đổi giữa khả năng hợp thành và hiệu năng

Các abstraction như `Result`, `Option`, immutable DTO và pipeline `map/flatMap` có thể tăng:

- Số object trung gian.
- Số lần copy cấu trúc.
- Chi phí gọi lambda, allocation, GC.
- Số bước chuyển đổi dữ liệu hoặc code boilerplate trong Java.

Nhưng chúng cũng có thể giảm:

- Lỗi side effect và alias.
- Thời gian debug các nhánh validation.
- Chi phí sửa quy tắc nghiệp vụ.
- Số test phức tạp phải dựng database/clock.
- Tranh chấp state dùng chung khi chạy concurrent.

### 22.1. Không đo một abstraction qua số dòng code

Một API `Result<T>` thêm 100 dòng implementation có thể hợp lý khi được dùng nhất quán trong nhiều pipeline có lỗi dự kiến. Nhưng một helper `double(int)` có thể hoàn toàn không cần generic result; `Math.multiplyExact` hoặc `BigInteger` kèm contract rõ có thể đủ.

Thang đánh giá nên gồm cả:

~~~text
correctness
cost of change
reviewability
failure transparency
performance constraints
memory behavior
team familiarity
integration boundaries
~~~

### 22.2. Đo chứ không khẳng định

Với Java, JMH phù hợp để đo microbenchmark khi có warmup/fork. Trong production cần thêm:

- Throughput và p50/p95/p99 latency.
- Allocation rate, GC pressure, retained heap.
- Độ lớn input ở các phân vị thực.
- Load có nhiều tenant, version/policy, cache hit/miss.
- Số lần lỗi validation và thời gian xử lý input độc hại.

Một pipeline có kết quả đúng nhưng giữ hàng triệu item trong cache có thể vi phạm budget bộ nhớ. **Đúng về giá trị** và **đáp ứng SLA** là hai mục tiêu đều cần kiểm.

### 22.3. Local mutation có thể là quyết định tối ưu hợp lý

Trong một validator, tích lũy `Issue` vào `ArrayList` cục bộ giúp tránh tạo nhiều list trung gian. Khi tạo `Failure`, `List.copyOf` đóng lại quyền sửa ở output. Đây là **lối triển khai kết hợp FP và imperative** thường thực tế hơn việc tạo immutable list mới sau từng error chỉ vì một khẩu hiệu phong cách.

### 22.4. Caching phụ thuộc totality và purity

Nếu function có thể ném exception tạm thời hoặc đọc dữ liệu live, memoization không được tự động coi là tối ưu giữ nguyên giá trị. Cần:

1. Key chứa đủ dependency theo value/version.
2. Key/value bất biến hoặc được copy bảo vệ.
3. Chính sách cache success/absence/failure.
4. Giới hạn bộ nhớ, TTL/eviction và invalidation.
5. Thread-safe publication/single-flight khi có concurrency.

**Composability tốt** giúp đưa cache thành wrapper riêng, nhưng không tự làm cache đúng nghiệp vụ.

## 23. Những ngộ nhận khi đánh giá thiết kế FP

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Hàm có return type là `T` thì total.” | Có thể lỗi trên null/empty/overflow hoặc không kết thúc. |
| “Có `if` cho mọi nhánh là total.” | Vẫn phải xét miền dữ liệu, runtime exceptions và termination. |
| “Một hàm ném exception không bao giờ có tính thuần.” | Tính thuần và totality khác nhau; exception là quan sát cần đưa vào hợp đồng. |
| “Dùng `Result` tự làm mọi hàm total.” | Callback vẫn có thể throw, loop vô hạn, dùng quá tài nguyên hoặc đọc IO. |
| “`Optional.empty()` biểu diễn mọi lỗi.” | Vắng mặt khác lỗi validation và lỗi hạ tầng. |
| “Có `record` là bất biến sâu.” | Record có thể giữ `List`/Map/object mutable. |
| “Không có setter thì thuần.” | Hàm vẫn có thể đọc clock, random hoặc database live. |
| “Hàm trả cùng giá trị luôn thuần.” | Logging/mutation có thể quan sát dù return giống nhau. |
| “Local `ArrayList` làm mất purity.” | Mutation private không rò ra có thể phù hợp với hợp đồng thuần. |
| “`map`/`flatMap` luôn chạy callback đúng một lần.” | Phụ thuộc context và pipeline; Failure có thể không chạy callback. |
| “`map` biến mọi lambda thành pure function.” | Lambda vẫn có thể ghi I/O hoặc sửa state. |
| “API có generic type phức tạp thì composable hơn.” | Khả năng hợp thành còn phụ thuộc ý nghĩa, lỗi, luật, ergonomics. |
| “Nối được kiểu nghĩa là nối được nghiệp vụ.” | Tax trước/ sau discount có thể khác dù type cùng `Money`. |
| “Applicative và Monad đều tự tích lũy mọi lỗi.” | `Result.flatMap` thường fail-fast; accumulating validation có quy tắc riêng. |
| “Property test pass chứng minh đúng với mọi input.” | Test chỉ lấy mẫu; còn chứng minh và giới hạn miền. |
| “Parallel stream làm mọi hàm thuần nhanh hơn.” | Overhead, thứ tự và phép toán không kết hợp có thể gây vấn đề. |
| “`List.copyOf` bảo đảm atomic snapshot của nguồn đang đổi.” | Nó không thay lock/transaction hoặc giao thức version. |
| “Rubric tổng 27 điểm có thể bù mọi lỗi.” | Lỗi tài chính/bảo mật nghiêm trọng phải là blocker riêng. |
| “Chỉ cần code core tốt, không cần quan tâm shell.” | Transaction, timeout, retry, resource và audit là phần của thiết kế hệ thống. |
| “Có benchmark nhanh thì thiết kế đúng.” | Hiệu năng không thay thế correctness, và ngược lại. |

### 23.1. Câu hỏi chất lượng hơn “Có thuần không?”

Đặt câu hỏi:

> **Trong miền và mô hình quan sát nào, hàm này toàn phần, thuần khiết và có thể hợp thành; bằng chứng cụ thể là gì?**

Cách hỏi này tạo ra quyết định có điều kiện và có thể kiểm chứng. Nó cũng cho phép **đánh giá tiến bộ của một refactor** mà không buộc cả ứng dụng phải theo một phong cách duy nhất.

## 24. Bài tập đánh giá thiết kế có lời giải

Các bài tập sau yêu cầu phân biệt **tiền điều kiện**, **ngữ nghĩa lỗi**, **quyền sở hữu state** và **khả năng nối kiểu**. Khi đề không nêu chính sách thuế, dùng quy tắc minh họa của case study, không suy từ quy định pháp lý.

### Bài 1 — Một hàm có total không?

~~~java
static int head(int[] items) {
    return items[0];
}
~~~

**Câu hỏi:** Hàm có total trên mọi `int[]` có thể truyền vào không?

**Lời giải:** Không nếu miền cho phép mảng rỗng/null. Mảng rỗng gây `ArrayIndexOutOfBoundsException`, null gây `NullPointerException`. Có thể thu hẹp miền thành `NonEmptyIntArray` hoặc trả `OptionalInt`/`Result<Integer>` với nhánh empty. Cần nêu miền chính xác khi đánh giá.

### Bài 2 — Totality và determinism

Một hàm trả `Optional.empty()` cho đầu vào rỗng và `Optional.of(value)` cho đầu vào có dữ liệu. Việc này có tự làm nó thuần không?

**Lời giải:** Chưa. Nó có thể đọc clock, ghi log hoặc sửa list đầu vào. Totality chỉ nói **đã mô hình hóa mọi đầu vào cam kết**; purity cần kiểm phụ thuộc và side effect.

### Bài 3 — Chia cho 0

~~~java
static int ratio(int a, int b) { return a / b; }
~~~

**Câu hỏi:** Viết một API total theo miền số nguyên Java.

**Lời giải:** Dùng `sealed interface DivisionResult` với `Quotient(int)` và `DivideByZero`. Kiểm `b==0` trước khi chia. Đồng thời phải chọn có chấp nhận hành vi `Integer.MIN_VALUE / -1` của Java hay báo lỗi tràn theo yêu cầu số học miền.

### Bài 4 — Đệ quy có base case

~~~java
static int f(int n) {
    return n == 0 ? 0 : f(n - 1);
}
~~~

**Câu hỏi:** Có chắc kết thúc với mọi `int`?

**Lời giải:** Không. Nếu `n < 0`, phép trừ tiếp tục đi xa 0; trong số nguyên máy có thể wraparound, nhưng trước đó đệ quy sâu có thể gây `StackOverflowError`. Cần định nghĩa miền `n>=0`, guard input hoặc dùng vòng lặp/thuật toán phù hợp với resource budget.

### Bài 5 — Null trong Optional

~~~java
static java.util.Optional<String> first(List<String> xs) {
    return xs.isEmpty()
        ? java.util.Optional.empty()
        : java.util.Optional.of(xs.get(0));
}
~~~

**Câu hỏi:** Vẫn còn input nào gây lỗi?

**Lời giải:** `xs == null` làm `xs.isEmpty()` ném `NullPointerException`; phần tử đầu là null làm `Optional.of(null)` ném `NullPointerException`. Cần định nghĩa null policy hoặc dùng kiểu List không chứa null đã được validation.

### Bài 6 — Parse số quá giới hạn

`Integer.parseInt("2147483648")` có kết quả hợp lệ không?

**Lời giải:** Không; nó ném `NumberFormatException`. Một validator cần kiểm cú pháp **và miền giá trị**, chuyển lỗi dự kiến thành `Failure(quantity.invalid)` theo contract thay vì để exception parser thoát ra.

### Bài 7 — Cùng return value nhưng khác hiệu ứng

Hai hàm đều trả `10`, một hàm gọi `logger.info`. Chúng có cùng purity không?

**Lời giải:** Không trong mô hình mà logging là hiệu ứng quan sát được. Thay lời gọi có logging bằng hằng `10` làm biến mất log. Có thể cô lập logging ở shell và giữ core chỉ tính giá trị.

### Bài 8 — Local mutation

Một hàm tạo `ArrayList` cục bộ, thêm các giá trị rồi trả `List.copyOf(local)`. Có tự động vi phạm purity không?

**Lời giải:** Không, nếu không có reference mutable thoát ra và hàm không sửa input hoặc state ngoài. Cần kiểm từng phần tử: `List.copyOf` **không deep-copy mutable element**.

### Bài 9 — Dependency injection

~~~java
static boolean expired(Clock clock, Instant deadline) {
    return clock.instant().isAfter(deadline);
}
~~~

**Câu hỏi:** Hàm có thuần theo hai object tham số không?

**Lời giải:** Không nhất thiết, vì `clock.instant()` trên clock thật thay đổi theo thời gian. Shell nên đọc `Instant now` rồi truyền vào `expired(now,deadline)` để core quyết định từ **giá trị thời điểm cố định**.

### Bài 10 — Record chứa List

~~~java
record UserInfo(List<MutableRole> roles) {}
~~~

**Câu hỏi:** Có đủ bất biến để chia sẻ giữa threads không?

**Lời giải:** Chưa. List và `MutableRole` có thể đổi; record chỉ giữ reference final. Chuyển từng `MutableRole` thành immutable value, rồi defensive-copy list và publish đúng cách, hoặc quy định ownership/concurrency protocol riêng.

### Bài 11 — Chỉ copy List ngoài

Một `List<MutablePoint>` được copy bằng `List.copyOf(source)`, sau đó caller sửa `source.get(0).x`. Snapshot có đổi không?

**Lời giải:** Có thể có, vì List mới vẫn giữ **cùng MutablePoint**. Muốn snapshot sâu theo `x`, ánh xạ mỗi phần tử sang `PointValue(int x)` bất biến.

### Bài 12 — Function composition theo kiểu

~~~text
f : String -> Integer
g : Integer -> String
h : Boolean -> Long
~~~

**Câu hỏi:** Có thể tạo `g ∘ f` không? Có thể nối trực tiếp `h ∘ f` không?

**Lời giải:** `g ∘ f` hợp lệ vì output của f là input của g. `h ∘ f` không khớp kiểu (`Integer` vs `Boolean`), cần adapter chuyển nghĩa rõ, không ép kiểu tùy tiện.

### Bài 13 — Khớp kiểu nhưng sai nghiệp vụ

Hai hàm nhận/trả `Money`: `applyDiscount` và `applyTax`. Có thể đảo thứ tự mà luôn giữ kết quả không?

**Lời giải:** Không. Hai bước có thể có tax basis và rounding khác nhau. Type-check thành công **không chứng minh** phép biến đổi giao hoán; phải xét quy tắc của miền và các ca biên.

### Bài 14 — `map` hay `flatMap`?

~~~text
parse : String -> Result<Integer>
check : Integer -> Result<Integer>
double : Integer -> Integer
~~~

**Câu hỏi:** Nối ba bước như thế nào?

**Lời giải:**

~~~java
// Pseudocode với API Result của bài:
// parse(raw)
//   .flatMap(x -> check(x))
//   .map(x -> doubleValue(x));
~~~

`check` trả `Result`, cần `flatMap`. `double` trả giá trị, cần `map`. Cần bảo đảm callback thuần và có nghĩa trên miền input được validate.

### Bài 15 — Lồng `Result<Result<T>>`

Một developer viết `validated.map(this::checkLimit)` khi `checkLimit` trả `Result<Order>`. Kết quả là gì?

**Lời giải:** Nó tạo `Result<Result<Order>>` nếu generic mapping cho phép. Dùng `flatMap` để nối bước có thể lỗi và tránh lồng context không cần thiết.

### Bài 16 — Accumulating validation

Một form sai cả name, quantity và price. Người dùng cần thấy ba lỗi cùng lúc. Có nên `flatMap` ba validator độc lập rồi dừng ở lỗi đầu?

**Lời giải:** Không tối ưu trải nghiệm người dùng. Dùng validation **tích lũy lỗi độc lập** (Applicative-style `mapN`/`ap` hoặc gom các `Issue` cục bộ), sau đó mới chạy rule phụ thuộc bằng fail-fast `flatMap`.

### Bài 17 — Callback trên Failure

`Failure([Issue("qty","invalid")]).map(x -> sendEmail(x))` có chạy `sendEmail` trong Result thiết kế ở bài không?

**Lời giải:** Không. `Failure.map` chuyển tiếp danh sách issue mà không gọi callback. Tuy nhiên, không nên đặt `sendEmail` trong một phép `map` vốn được mong là pure; I/O cần shell riêng.

### Bài 18 — Functor identity

Với `Result<Integer> m`, luật `m.map(x -> x) == m` nên được hiểu thế nào trong Java?

**Lời giải:** Equality **theo giá trị** và error semantics, không phải `==` reference. Khi `m` là Failure, issue list giữ nguyên; khi Success, value giữ nguyên. Nếu map thêm timestamp hoặc đổi metadata, luật có thể sai.

### Bài 19 — Monad left identity

Cho `pure(x)=Success(x)` và `f(x)=Success(x+1)`. So `pure(3).flatMap(f)` với `f(3)`.

**Lời giải:** Cả hai phải cho `Success(4)` theo value equality. Đây là **left identity** trong miền hàm thuần.

### Bài 20 — Monad associativity

Tại sao cần kiểm `m.flatMap(f).flatMap(g)` bằng `m.flatMap(x -> f(x).flatMap(g))`?

**Lời giải:** Đó là luật kết hợp, giúp **gom nhóm các bước** mà không đổi kết quả/nhánh lỗi. Nếu implementation của `flatMap` bỏ error, chạy callback trên Failure hoặc ghi state ngoài, phép refactor có thể làm đổi hành vi.

### Bài 21 — Validation error codes

`validate` trả `Failure(Issue("lines[0].quantity","invalid"))`. Có nên trả cùng issue cho lỗi database timeout không?

**Lời giải:** Không. Sai quantity là **lỗi dữ liệu đầu vào**; database timeout là **lỗi hạ tầng** có retry/circuit-breaker semantics khác. Dùng kiểu hoặc kênh lỗi riêng phù hợp, không che timeout thành invalid input.

### Bài 22 — Rate và làm tròn

Subtotal = 2500, discount 1000 bps, tax 800 bps **trên net**. Tính total.

**Lời giải:**

~~~text
discount = HALF_UP(2500 × 1000 / 10000) = 250
net = 2500 - 250 = 2250
tax = HALF_UP(2250 × 800 / 10000) = 180
total = 2250 + 180 = 2430
~~~

Đây là quy tắc minh họa, không phải mặc định thuế của mọi quốc gia.

### Bài 23 — HALF_UP tại một nửa

Subtotal 1 đơn vị, discount 5000 bps, tax 800 bps trên net. Kết quả?

**Lời giải:** Discount = HALF_UP(0,5) = 1; net = 0; tax = 0; total = 0. Một implementation chỉ chia nguyên sẽ discount 0 và fail test.

### Bài 24 — List order và tổng

Hai RawOrder có cùng hai dòng hợp lệ nhưng đảo thứ tự. Có chắc toàn bộ `Receipt.equals` bằng nhau không?

**Lời giải:** Không, vì `Receipt.lines` giữ encounter order. Nhưng `subtotal`, `discount`, `net`, `tax`, `total` phải bằng theo `BigInteger` và policy hiện tại. Test đúng phải kiểm **thuộc tính cần bất biến theo hoán vị**, không ép cả List equality.

### Bài 25 — Chấm rubric với blocker

Một thiết kế được 24/27 điểm nhưng cache theo `documentId` làm trả báo cáo admin cho viewer. Có nên thông qua?

**Lời giải:** Không. Lộ dữ liệu là **blocker bảo mật**, không được bù bằng tổng điểm. Cần thêm context quyền/policy vào key hoặc kiểm lại authorization theo thiết kế đã chứng minh, rồi kiểm thử cross-tenant/cross-role.

### Bài 26 — Đánh giá boundedness

Validator có giới hạn 100 dòng **sau khi** đã copy toàn bộ raw List. Nó đã chống được request 10 triệu dòng chưa?

**Lời giải:** Chưa. Copy và validation có thể tiêu tốn bộ nhớ/CPU trước khi `checkLimit` được gọi. Cần limit ở HTTP/decoder hoặc trước khi tạo snapshot/copy lớn; có thể giữ rule `checkLimit` trong core để bảo vệ invariant bổ sung.

### Bài 27 — Snapshot và concurrency

Writer sửa `sku` và `quantity` trên cùng object thành hai thao tác riêng, reader tạo record snapshot. Có chắc đó là trạng thái đồng thời nhất quán không?

**Lời giải:** Không. Snapshot record có thể giữ tổ hợp trường từ hai thời điểm. Cần update/snapshot dưới lock chung, immutable publication hoặc transaction/versioning protocol.

### Bài 28 — Pure core và idempotent shell

`quote` thuần trả cùng Receipt, nhưng `handle` gọi `audit.accept` và gửi email. Có thể memoize cả `handle` không?

**Lời giải:** Không tùy tiện. Cache cả `handle` có thể làm mất hoặc thay số lần I/O. Chỉ cân nhắc memoize phần giá trị thuần với key đầy đủ; audit/email dùng giao thức transaction/outbox/idempotency ở shell.

### Bài 29 — `BigInteger` và nguồn lực

Một phép nhân `BigInteger` cho kết quả đúng về số học nhưng input có hàng triệu chữ số. Thiết kế đã đáp ứng mọi nghĩa của totality chưa?

**Lời giải:** Chưa chắc. Domain calculation có thể được xác định, nhưng hệ thống phải có **giới hạn input size, CPU, heap và deadline**. Resource-boundedness là tiêu chí vận hành độc lập.

### Bài 30 — Đề xuất refactor theo ba trục

Một method `process(request)` đọc config live, parse quantity bằng `parseInt`, sort List nguồn, tính tổng `long` và ghi DB. Hãy nêu ba thay đổi quan trọng nhất.

**Gợi ý lời giải:**

1. **Totality:** tạo bước `validate(request) -> Result<ValidOrder>` với lỗi trường có kiểu và giới hạn input.
2. **Purity:** snapshot giá/config/policy ở shell, dùng value objects bất biến, core không sửa List nguồn và tính bằng số học theo contract (`BigInteger` hoặc checked `long`).
3. **Composition:** nối `validate.flatMap(checkRules).map(quote)`, rồi shell **riêng** thực hiện DB/audit/response với transaction và idempotency phù hợp.

Ưu tiên thêm test lỗi, đối soát, state không đổi và ranh giới I/O **trước** khi tối ưu code ngắn hoặc chạy song song.

## 25. Checklist đánh giá tính toàn phần, thuần khiết và hợp thành

### 25.1. Totality và mô hình lỗi

1. **Miền đầu vào đã được mô tả chính xác chưa?** Null, empty, missing, invalid, dữ liệu quá dài?
2. **Có tiền điều kiện ngầm trong comment thay vì trong kiểu hoặc validation không?**
3. **Tất cả giá trị trong miền cam kết có một nhánh kết quả xác định không?**
4. **Các lỗi nghiệp vụ dự kiến có được biểu diễn thành giá trị hoặc kiểu lỗi phù hợp không?**
5. **Có phân biệt lỗi validation với lỗi hạ tầng và lỗi lập trình không?**
6. **Có xử lý overflow, chia cho 0, index out of bounds, parse quá miền không?**
7. **Có kiểm null ở các collection/element/field lồng nhau theo policy không?**
8. **Một nhánh `Failure` có phải chứa ít nhất một `Issue` có nghĩa không?**
9. **Validation độc lập có trả đủ lỗi khi người dùng cần sửa nhiều field không?**
10. **Có xác định termination, recursion depth, kích thước input và tài nguyên tối đa không?**

### 25.2. Purity và ownership

11. **Giá trị output có chỉ phụ thuộc input được liệt kê không?**
12. **Có đọc clock, random, global config, database live hoặc state dùng chung không?**
13. **Có mutation trên object do caller sở hữu không?**
14. **Có rò reference mutable từ output/DTO/cache không?**
15. **Các record có chứa List/Map/array hoặc object con mutable không?**
16. **Defensive copy có đủ sâu theo invariant nghiệp vụ không?**
17. **Snapshot có nhất quán trong môi trường nhiều writer không?**
18. **Có ghi stdout, log, metrics, audit, email hoặc network trong core không?**
19. **Đã tách quyết định nghiệp vụ khỏi việc thực thi I/O chưa?**
20. **Cùng input snapshot có cho cùng value equality và cùng nhánh lỗi không?**

### 25.3. Composition và luật

21. **Type output của bước trước có khớp type và *ý nghĩa* của bước sau không?**
22. **Có tránh `Result<Result<T>>` không cần thiết bằng `flatMap` không?**
23. **`map` có dành cho bước trả giá trị thuần, `flatMap` cho bước trả context không?**
24. **Có nêu rõ fail-fast và accumulating validation áp dụng tại đâu không?**
25. **Các callback có thuần và có được định nghĩa trên miền input hợp lệ không?**
26. **Các luật identity, composition và associativity được test trên cả success/failure chưa?**
27. **Có lỗi hoặc state ẩn làm thay đổi kết quả khi thay cách gom nhóm bước không?**
28. **Phép reduce có identity/associativity phù hợp với số học Java và thứ tự dữ liệu không?**
29. **Có nhầm khớp kiểu với quyền đảo thứ tự nghiệp vụ không?**
30. **API có dễ dùng/test mà không phải dựng hàng loạt fake I/O không?**

### 25.4. Bằng chứng, tài nguyên và rủi ro

31. **Có ít nhất một expected result tính độc lập với implementation không?**
32. **Có test input lỗi ở biên, null, overflows và kết quả làm tròn không?**
33. **Có property-based/metamorphic test đúng miền và luật không?**
34. **Có test nguồn không đổi và output bất biến sau source mutation không?**
35. **Có test shell bằng fake/audit counter và integration test ở boundary không?**
36. **Có kiểm cache dependencies, identity, TTL và memory nếu dùng memoization không?**
37. **Có SLA/timeout/heap/input-size limit nếu hàm chạy trên request công khai không?**
38. **Có ghi rõ điều gì chưa được test hoặc chưa được chứng minh không?**
39. **Có issue nào là blocker về bảo mật, tiền tệ, dữ liệu hoặc tuân thủ không?**
40. **Có kế hoạch đo hiệu năng trước khi hy sinh clarity/invariant không?**

Một danh sách “đã tick hết” vẫn cần reviewer kiểm tra **bằng chứng**. Nếu test chỉ so cùng một object với chính nó, hoặc chính hàm production được dùng để tạo expected, checkmark có thể không có giá trị.

## 26. Mẫu biên bản review và quyết định refactor

Khi đánh giá một method mới hoặc một PR refactor, có thể ghi ngắn gọn theo mẫu:

~~~text
Đối tượng review:
  Function / API / boundary: __________________
  Input domain và dữ liệu đã được validate: ______
  Observable effects: __________________________
  Output type và error model: ___________________

TOTALITY:
  Cases covered: _______________________________
  Missing/invalid/overflow handling: ___________
  Termination/resource assumptions: ____________
  Score T1/T2/T3: _ / _ / _

PURITY:
  Hidden dependencies: _________________________
  Mutation/alias paths: ________________________
  Boundary I/O: ________________________________
  Score P1/P2/P3: _ / _ / _

COMPOSABILITY:
  Function signatures: _________________________
  Failure propagation: _________________________
  Laws/test evidence: __________________________
  Score C1/C2/C3: _ / _ / _

BLOCKERS (không bù bằng điểm):
  _____________________________________________

Evidence:
  Example tests: _______________________________
  Boundary tests: ______________________________
  Property/mutation tests: _____________________

Decision:
  [ ] Accept within stated domain
  [ ] Refactor with specified acceptance tests
  [ ] Block pending critical invariant

Owner / follow-up:
  _____________________________________________
~~~

### 26.1. Ví dụ biên bản rút gọn

~~~text
API: evaluate(RawOrder, Policy)

Domain:
  Raw payload (nullable fields), Policy đã validate.

Totality:
  Có typed failures cho null, blank, malformed quantity/price.
  Thiếu request byte limit tại decoder.

Purity:
  validate/checkLimit/quote là phép tính trên snapshot values.
  Audit ở handle; không gọi DB trong quote.

Composability:
  validate : RawOrder -> Result<Order>
  checkLimit : Order -> Result<Order>
  quote : (Order,Policy) -> Receipt
  flatMap -> map, không nested Result.

Blocker trước production:
  Thiết lập payload size/timeout guard và kiểm snapshot
  lấy từ price source thực có cùng version.

Đề xuất:
  Giữ core, bổ sung boundary tests và resource policy.
~~~

Tài liệu review nên gắn **ca test tái hiện** vào từng blocker, ghi rõ rủi ro còn mở và người chịu trách nhiệm. Nó không cần kết luận mọi method đều đạt 3/3 ở mọi tiêu chí; mục tiêu là **quyết định kỹ thuật có lập luận, có phạm vi và có bằng chứng**.

### 26.2. Khi nào chấp nhận một hàm không thuần?

Chấp nhận khi nó có **trách nhiệm effect rõ**: đọc file, gọi HTTP, ghi database, phát audit hoặc quản lý transaction. Review nên kiểm:

- Có thể giả lập/điều khiển effect trong test không?
- Có timeout, retry, idempotency và xử lý lỗi phù hợp không?
- Có tách phần quyết định thuần thành hàm dùng lại được không?
- Có làm rò mutable state vào core hoặc caller khác không?

Điều quan trọng không phải gắn nhãn “impure = bad”, mà là **không để effect ẩn trong hàm lẽ ra chỉ tính toán**.

### 26.3. Khi nào chấp nhận một hàm partial?

Một hàm `head(NonEmptyList<T>) -> T` có thể total trên kiểu đã thu hẹp, dù phép lấy phần tử đầu **partial** trên `List<T>` tổng quát. Một parser nội bộ có thể throw khi gặp invariant bị phá **do bug**, thay vì đưa mọi bug vào Result. Chấp nhận được khi **miền và tiền điều kiện được chứng minh bởi cấu trúc chương trình**, không chỉ dựa vào may mắn.

### 26.4. Khi nào một API compose chưa tốt?

Nếu mỗi bước bắt caller:

~~~text
try/catch N loại exception
kiểm null
ép kiểu Object
đọc global config
tự khôi phục state sau mutation
~~~

thì dù từng function nhỏ, pipeline tổng thể khó suy luận. Refactor theo kiểu có nghĩa, lỗi có kiểu, snapshot rõ và boundary effect thường đem lại lợi ích lớn hơn việc chỉ chia method ra nhiều file.

## 27. Tổng kết: đánh giá bằng hợp đồng và bằng chứng

Một thiết kế Functional Programming tốt không được xác định bởi số lambda, số lần dùng `stream()` hoặc mức độ tránh vòng lặp. Nó được xác định bởi **các lời hứa mà caller có thể dựa vào**:

~~~text
             DỮ LIỆU ĐẦU VÀO
                      |
                      v
             MIỀN ĐÃ XÁC ĐỊNH
                (TOTALITY)
             success hoặc error
                      |
                      v
              PURE TRANSFORMATION
           cùng input -> cùng value
             không side effect ẩn
                      |
                      v
              TYPED COMPOSITION
           map / flatMap / validation
           lỗi truyền đúng quy tắc
                      |
                      v
              KẾT QUẢ BẤT BIẾN
                      |
                      v
              IMPERATIVE SHELL
           I/O, transaction, audit
~~~

**Tính toàn phần** yêu cầu nói rõ miền và cách xử lý mọi nhánh hợp lệ/không hợp lệ; nó không tự đảm bảo tài nguyên vô hạn hoặc không thể có runtime failure. **Tính thuần khiết** yêu cầu không phụ thuộc trạng thái ẩn hoặc làm biến đổi thế giới ngoài hợp đồng; local mutation được cô lập có thể là một lựa chọn triển khai hợp lý. **Khả năng hợp thành** yêu cầu kiểu dữ liệu, thứ tự nghiệp vụ, error semantics và luật `map`/`flatMap` phù hợp, không chỉ là code compile được.

Khi ba trục được làm rõ, ta có thể chấm rubric, viết unit/property tests, đưa ra phản ví dụ, xác định blocker và chọn refactor theo rủi ro. Case study `DesignEvaluationDemo` minh họa cách làm đó: **validation tích lũy lỗi**, **bước dependent fail-fast**, **quote trên value objects bất biến** và **audit tách ở shell**.

**Nguyên tắc thực hành:** hãy review một hàm bằng ba câu hỏi — **“Có xử lý hết miền không?”, “Có thay đổi điều gì ngoài kết quả không?”, “Có nối an toàn với bước kế tiếp không?”** — rồi yêu cầu **bằng chứng từ kiểu, invariant và kiểm thử**, đồng thời ghi rõ giới hạn tài nguyên và I/O. Đó là nền tảng để thiết kế phần mềm **đúng hơn, dễ sửa hơn và dễ suy luận hơn theo Functional Programming**.
