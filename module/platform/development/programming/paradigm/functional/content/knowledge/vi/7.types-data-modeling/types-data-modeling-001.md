# Kiểu dữ liệu như tập giá trị và hợp đồng của phép biến đổi

## 1. Tại sao kiểu dữ liệu quyết định cách suy luận về hàm?

Khi đọc chữ ký của một hàm:

```java
static int calculatePrice(int value) {
    return value * 2;
}
```

Ta biết phương thức nhận `int` và trả `int`. Nhưng chưa biết `value` biểu diễn **giá tiền, số lượng, tỷ lệ chiết khấu hay nhiệt độ**. Cũng chưa biết miền hợp lệ có cho phép số âm, số không, tràn số hay không. Đối với nghiệp vụ, chữ ký này còn thiếu nhiều thông tin.

So sánh với một API định hướng miền:

```java
static TotalPrice calculateTotal(
    UnitPrice unitPrice,
    Quantity quantity
) {
    // ...
}
```

Bây giờ kiểu của tham số và kết quả giúp truyền đạt **điều kiện dữ liệu hợp lệ**. Nếu `UnitPrice` và `Quantity` chỉ cho phép tạo những giá trị phù hợp, code bên trong sẽ có ít trường hợp phải xử lý hơn. Nếu `TotalPrice` có mô hình rõ ràng cho overflow hoặc lỗi, người gọi cũng có thể suy luận hành vi chính xác hơn.

Đó là trọng tâm của bài: **xem kiểu dữ liệu như một tập các giá trị có thể có, và xem hàm như một phép biến đổi có hợp đồng từ tập này sang tập khác**.

Bài thuộc chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu của module là nắm tư duy lập trình hàm ở mức mô hình ngôn ngữ, từ pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation đến suy luận về tác dụng phụ, Functor/Monad và các đánh đổi khi áp dụng phong cách hàm vào thiết kế phần mềm.

Ví dụ chủ yếu sử dụng **Java 17** và mô hình giá trị bằng `record`, `sealed interface`, `Optional`, functional interface và kết quả có kiểu. Các minh họa toán học là **mô hình tư duy**, không phải khẳng định rằng mọi đặc điểm của JVM có thể được mô tả hoàn toàn bằng lý thuyết tập hợp.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải một kiểu như một **tập giá trị** và nhận biết giới hạn của trực giác này.
2. Phân biệt kiểu tĩnh, tập giá trị biểu diễn được và **miền nghiệp vụ hợp lệ**.
3. Đọc `f : A → B` như một hợp đồng đầu vào/đầu ra, không chỉ như cú pháp.
4. Phân biệt **hàm toàn phần** và **hàm từng phần**, ngoại lệ và lỗi được mô hình bằng giá trị.
5. Hiểu **kiểu tích (product type)**, **kiểu tổng (sum type)** và số lượng trạng thái có thể biểu diễn.
6. Thấy cách `record`, `sealed`, `Optional` và `Result` mô hình hóa dữ liệu.
7. Dùng constructor invariant để **loại bỏ trạng thái không hợp lệ ngay tại biên**.
8. Nhận diện các giới hạn của Java `null`, `final`, aliasing, generics, overflow và mutable state.
9. Hợp thành các phép biến đổi theo đúng kiểu và chính sách lỗi.
10. Viết kiểm thử theo hợp đồng kiểu, miền giá trị, dữ liệu biên và các quy luật.
11. Giải thích vì sao “kiểu tốt” hỗ trợ nhưng **không tự bảo đảm** tính thuần, bảo mật hay hiệu năng.
12. Đánh giá khi nào một wrapper type làm rõ miền và khi nào nó chỉ tăng độ phức tạp.

## 2. Một kiểu có thể được hình dung như một tập

Trong mô hình đơn giản, một kiểu `A` tương ứng với tập các giá trị mà một biểu thức kiểu `A` có thể đại diện:

```text
A = {a₁, a₂, ..., aₙ}

f : A → B
```

Ví dụ về tập nhỏ:

```text
Boolean = {false, true}

TrafficLight = {RED, YELLOW, GREEN}
```

Với Java:

```java
enum TrafficLight {
    RED, YELLOW, GREEN
}
```

Ta có thể coi kiểu `TrafficLight` có **ba hằng enum được khai báo**, và một biến tham chiếu kiểu này có thể được gán một trong ba hằng đó.

Nhưng Java cho phép:

```java
TrafficLight current = null;
```

Vì vậy cần phân biệt **tập các instance hợp lệ của kiểu** với **những giá trị có thể xuất hiện trong một biến tham chiếu Java**, trong đó có `null`. Nếu bỏ qua null, lập luận “có đúng ba trường hợp” có thể chưa đầy đủ.

### 2.1. Mô hình toán học là một phép trừu tượng

Trong Java thực tế còn có:

- `null` với các biến kiểu tham chiếu.
- Exception và việc một phép tính không hoàn thành bình thường.
- Mutable object và identity của các instance.
- Trạng thái của heap, thread và tài nguyên.
- Những giá trị runtime có kiểu con phù hợp với kiểu tĩnh.
- Class loading, reflection, serialization và framework.

Khi suy luận theo tập giá trị, phải nêu **phạm vi**: thông thường ta xét **các giá trị hợp lệ, không null, bất biến, quan sát theo nội dung**. Những yếu tố ngoài phạm vi cần được mô hình hoặc kiểm soát tại ranh giới.

## 3. Kiểu primitive: đếm được nhưng không đồng nghĩa miền nghiệp vụ

`boolean` có hai giá trị logic:

```text
|boolean| = 2
```

`byte` có 256 giá trị:

```text
byte = {-128, -127, ..., 126, 127}

|byte| = 2^8
```

`int` trong Java có \(2^{32}\) biểu diễn bit, tương ứng các số nguyên từ `Integer.MIN_VALUE` đến `Integer.MAX_VALUE`:

```text
-2^31 <= int <= 2^31 - 1

|int| = 2^32
```

Tuy nhiên kiểu `int` của **số lượng vé** có thể chỉ nhận số dương không vượt 10.000. Nếu lưu giá trị đó bằng một `int` trần, kiểu tĩnh **vẫn cho phép** số âm, zero và hàng tỷ.

### 3.1. Tập biểu diễn và tập hợp lệ

```text
Representable(int)
    = toàn bộ số nguyên Java 32-bit

ValidTicketCount
    = {1, 2, ..., 10000}

ValidTicketCount ⊂ Representable(int)
```

Khi thiết kế kiểu riêng với constructor kiểm tra điều kiện, ta cố đưa **miền hợp lệ** gần hơn với **tập giá trị mà chương trình có thể tạo**.

### 3.2. Không được coi primitive là số nguyên toán học vô hạn

```java
int x = Integer.MAX_VALUE;
int y = x + 1;

// y == Integer.MIN_VALUE
```

Phép cộng `int` thông thường có overflow theo ngữ nghĩa Java. Phép cộng số nguyên toán học không bị giới hạn như vậy. Muốn phát hiện overflow dùng `Math.addExact`; muốn biểu diễn số nguyên không bị giới hạn bởi 32/64 bit, dùng `BigInteger` với chính sách giới hạn tài nguyên thích hợp.

**Luật toán học nào áp dụng được phụ thuộc kiểu, biểu diễn và miền tính toán cụ thể.**

## 4. Kiểu tĩnh, kiểu runtime và điều kiện nghiệp vụ là ba lớp khác nhau

Xét:

```java
Object item = "Java";
```

- **Kiểu tĩnh của biến `item`**: `Object`.
- **Kiểu runtime của object đang được tham chiếu**: `String`.
- **Ý nghĩa nghiệp vụ**: chưa biết; chuỗi có thể là tên, mã hay nội dung.

Một kiểu tĩnh rộng có thể chứa nhiều loại giá trị thực tế. Việc dùng cast:

```java
String text = (String) item;
```

không tạo ra một String mới; nó yêu cầu runtime kiểm tra object có tương thích với `String` không. Nếu không, Java ném `ClassCastException`.

### 4.1. Không nhầm kiểu con với “tập con theo mọi nghĩa”

Quan hệ subtyping của Java cho phép gán object kiểu con vào biến kiểu cha theo quy tắc ngôn ngữ. Nhưng mô hình Java còn có generic invariance, array covariance và nullable references. Câu “kiểu con là tập con” chỉ là trực giác về các giá trị thỏa quan hệ có thể gán, **không thay thế quy tắc type checking cụ thể**.

### 4.2. Kiểu nghiệp vụ được chọn để giới hạn ý nghĩa

```java
record UserId(String value) {
    UserId {
        java.util.Objects.requireNonNull(value);

        if (value.isBlank()) {
            throw new IllegalArgumentException(
                "UserId must not be blank"
            );
        }
    }
}
```

Một `UserId` không nên bị nhầm với `OrderId` chỉ vì cả hai dùng String bên trong. Đóng gói ý nghĩa vào kiểu giúp compiler phân biệt những dữ liệu vốn khác mục đích.

## 5. Hàm là phép ánh xạ từ miền xác định sang đối miền

Trong ký hiệu:

```text
f : A → B
```

`A` là **miền xác định** (*domain*), `B` là **đối miền** (*codomain*).

Một hàm toán học toàn phần gán **đúng một giá trị thuộc B** cho **mỗi giá trị thuộc A**.

Ví dụ:

```text
square : Int → Int
square(x) = x × x
```

Nếu `Int` được hiểu là số nguyên toán học, công thức này luôn có kết quả. Nếu hiểu là Java `int`, phép nhân có thể overflow; phải lựa chọn ngữ nghĩa phù hợp với hợp đồng.

Java biểu diễn kiểu hàm bằng functional interface:

```java
java.util.function.Function<String, Integer>
    length = String::length;
```

Ta đọc:

```text
String → Integer
```

Nhưng chữ ký Java **không biểu diễn trực tiếp** điều kiện “chuỗi không null” và không cấm implementation ném exception. Vì thế chữ ký là một phần quan trọng của hợp đồng, **chưa phải toàn bộ hợp đồng**.

### 5.1. Domain và codomain khác tập kết quả thực tế

```java
Function<Integer, Integer> abs =
    Math::abs;
```

Đối miền là `Integer`, nhưng mọi giá trị đầu ra không nhất thiết đạt tới khi chỉ xét những input nhất định. Ngoài ra, `Math.abs(Integer.MIN_VALUE)` trả chính `Integer.MIN_VALUE` do không biểu diễn được trị tuyệt đối dương của số nhỏ nhất.

**Image/range** của hàm là tập các giá trị nó thực sự tạo ra trên một miền. **Codomain** là kiểu tập kết quả mà chữ ký cho phép. Chúng không nhất thiết bằng nhau.

## 6. Hàm toàn phần và hàm từng phần

Một **hàm toàn phần** (*total function*) trên A có kết quả hợp lệ cho mọi `a ∈ A` trong mô hình được định nghĩa.

Một **hàm từng phần** (*partial function*) không có kết quả hợp lệ đối với một số phần tử của A.

Ví dụ toán học:

```text
reciprocal : Real \ {0} → Real
reciprocal(x) = 1/x
```

Nếu viết miền là toàn bộ số thực, phép chia tại 0 không được xác định theo số học thực thông thường.

Trong Java:

```java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
```

Phương thức được khai báo nhận mọi `int`, nhưng khi `denominator == 0`, nó ném `ArithmeticException`. Còn `Integer.MIN_VALUE / -1` trong Java không tạo lỗi tràn số mà có kết quả `Integer.MIN_VALUE` theo ngữ nghĩa đặc biệt của phép chia nguyên.

### 6.1. Một cách tổng quát hóa khi cần API không ném cho lỗi dự kiến

```java
static OptionalInt divideIfNonZero(
    int numerator,
    int denominator
) {
    if (denominator == 0) {
        return OptionalInt.empty();
    }

    return OptionalInt.of(
        numerator / denominator
    );
}
```

Khi đó mọi cặp `int` được xử lý thành **một giá trị OptionalInt**, nếu bỏ qua sự cố môi trường/JVM bất thường. Nhánh empty mô hình hóa “không thể chia vì mẫu số zero”, nhưng **không nói rõ nguyên nhân** nếu API sau này có nhiều lý do thất bại. Khi cần phân biệt lỗi, hãy dùng `Result` với error type.

### 6.2. Totality còn liên quan đến kết thúc

Một hàm có thể không ném exception nhưng **không kết thúc** trên một số input:

```java
static int loopForever(int x) {
    while (true) {
        // không trả giá trị
    }
}
```

Về mô hình toán học “mọi input đều ánh xạ tới một output”, đây không phải hàm toàn phần. Java type checker thông thường không chứng minh termination.

## 7. Ba cách đối phó miền không hợp lệ

Cho phép tính cần `denominator != 0`.

**Cách A — Kiểm tra và ném lỗi ở runtime:**

```java
static int divide(int a, int b) {
    if (b == 0) {
        throw new IllegalArgumentException(
            "denominator is zero"
        );
    }

    return a / b;
}
```

**Cách B — Trả một kiểu có thể vắng mặt:**

```java
static OptionalInt divide(int a, int b) {
    return b == 0
        ? OptionalInt.empty()
        : OptionalInt.of(a / b);
}
```

**Cách C — Đưa precondition thành một kiểu được xác thực:**

```java
record NonZeroInt(int value) {
    NonZeroInt {
        if (value == 0) {
            throw new IllegalArgumentException(
                "must not be zero"
            );
        }
    }
}

static int divide(int a, NonZeroInt b) {
    return a / b.value();
}
```

Ở cách C, method chỉ chấp nhận những denominator đã qua constructor check. **Việc xây NonZeroInt từ input thô vẫn có thể thất bại**, nhưng sau khi có một instance hợp lệ, method không cần kiểm lại zero ở mỗi lời gọi.

### 7.1. Có một đánh đổi quan trọng

- Với một phép dùng cục bộ, check đơn giản có thể dễ đọc hơn tạo nhiều wrapper type.
- Với một invariant xuất hiện ở nhiều hàm và rất quan trọng, kiểu riêng giúp ngăn trạng thái sai lan sâu.
- Với lỗi dữ liệu người dùng nhập, một `Result<NonZeroInt,Error>` thường phù hợp hơn ném exception để điều khiển dòng xử lý bình thường.

Không phải mọi điều kiện đều cần một kiểu mới. Chọn nơi giá trị mang ý nghĩa nghiệp vụ và nơi *invalid state* có chi phí cao.

## 8. Product type: kết hợp nhiều thành phần bằng “và”

Kiểu tích (*product type*) mô hình hóa một giá trị có **đồng thời** các thành phần.

Ví dụ:

```java
record Point(int x, int y) {}
```

Mỗi `Point` gồm một `x` **và** một `y`.

Theo tập hợp:

```text
Point = Int × Int
```

Nếu `A` có `m` phần tử và `B` có `n` phần tử thì:

```text
|A × B| = |A| × |B|
```

Một Boolean có hai giá trị; cặp Boolean trong mô hình không-null có bốn tổ hợp:

```text
(false, false)
(false, true)
(true, false)
(true, true)
```

### 8.1. Record thể hiện product type trong Java

```java
record Credentials(
    String username,
    String password
) {}
```

Dữ liệu có cả username và password. Nhưng ở mức API, constructor mặc định có thể nhận null, blank hoặc dữ liệu dài bất thường; muốn biểu diễn giá trị hợp lệ phải thêm validation và chính sách bảo vệ thông tin nhạy cảm.

### 8.2. Product type có thể tạo nhiều trạng thái sai

Một struct gồm bốn field nullable:

```java
record PaymentData(
    String cardNumber,
    String bankAccount,
    String walletId,
    String cashReceipt
) {}
```

cho phép rất nhiều trạng thái vô nghĩa: mọi field cùng null hoặc nhiều phương thức thanh toán cùng xuất hiện. Nếu nghiệp vụ yêu cầu **chính xác một phương thức**, đây là dấu hiệu cần **sum type**, không phải product type với nhiều trường tùy chọn.

## 9. Sum type: lựa chọn một trong nhiều trường hợp

Kiểu tổng (*sum type*) mô hình hóa **một trong những dạng giá trị**.

Ví dụ thanh toán:

```text
PaymentMethod
    = Card(CardDetails)
    | BankTransfer(BankDetails)
    | CashOnDelivery
```

Ở mức lý tưởng, nếu ba trường hợp rời nhau và số giá trị trong mỗi trường hợp là `a`, `b` và `c`:

```text
|PaymentMethod| = a + b + c
```

Một cách biểu diễn bằng Java 17:

```java
sealed interface PaymentMethod
    permits CardPayment, BankTransfer, CashOnDelivery {
}

record CardPayment(String token)
    implements PaymentMethod {}

record BankTransfer(String accountId)
    implements PaymentMethod {}

record CashOnDelivery()
    implements PaymentMethod {}
```

`sealed` chỉ cho phép những subtype được liệt kê (và ràng buộc quy tắc kế thừa tương ứng); một record mặc định `final` nên có thể dùng làm trường hợp cuối.

### 9.1. Sum type giúp loại trạng thái “cả hai cùng có”

Mỗi giá trị `PaymentMethod` là một subtype cụ thể. Không cần một object giữ hai field `cardNumber` và `bankAccount` rồi cố kiểm xem “chỉ một field được điền”.

### 9.2. Null vẫn cần quản lý

Vẫn có thể viết:

```java
PaymentMethod method = null;
```

Trong Java, một `sealed interface` không tự cấm null cho mọi biến tham chiếu. Vì vậy **thiết kế API phải chủ động từ chối null** ở các boundary nếu invariant yêu cầu “có một phương thức thanh toán”.

### 9.3. Không đưa thông tin thẻ nhạy cảm vào record demo tùy tiện

Ví dụ `CardPayment(String token)` sử dụng **token minh họa**, không phải số thẻ thật. Trong hệ thống thực tế, token, quyền truy cập, logging, PCI DSS và vòng đời dữ liệu cần thiết kế riêng; type modeling không thay thế các quy tắc bảo mật.

## 10. Product và sum kết hợp thế nào?

Một đơn hàng có:

```text
Order =
    OrderId × Amount × PaymentMethod
```

Còn phương thức thanh toán:

```text
PaymentMethod =
    Card | Bank | Cash
```

Kết hợp:

```text
Order =
    OrderId × Amount × (Card + Bank + Cash)
```

Nếu chỉ xét số lượng trạng thái có thể biểu diễn trong mô hình hữu hạn:

```text
|Order|
    = |OrderId| × |Amount|
      × (|Card| + |Bank| + |Cash|)
```

**Kiểu tích** mô tả thành phần có mặt cùng nhau. **Kiểu tổng** mô tả lựa chọn giữa các dạng dữ liệu. Đây là hai khối xây dựng quan trọng của **algebraic data types (ADT)**.

### 10.1. Tại sao gọi là “đại số”?

Vì ta có thể tính và biến đổi **số trạng thái** qua các phép cộng/nhân trên cardinality của kiểu. Điều này giúp thấy một thiết kế có thể biểu diễn quá nhiều trạng thái sai trước khi viết một dòng thuật toán.

### 10.2. Những giới hạn của phép đếm

Với kiểu có String, List và object có identity, tập trạng thái thực tế rất lớn hoặc không hữu hạn theo mô hình toán học đơn giản. Phép đếm thường hữu ích nhất khi phân tích các case **hữu hạn**, optional flag hoặc record nhỏ. Không được nhầm cardinality lý tưởng với số object thực có thể cấp phát trên JVM.

## 11. Optional: biến trạng thái “có hoặc không” thành một lựa chọn rõ

Trong mô hình đại số:

```text
Maybe<A> = None | Some(A)

|Maybe<A>| = 1 + |A|
```

Trong Java:

```java
Optional<String> email =
    Optional.of("user@example.test");

Optional<String> missing =
    Optional.empty();
```

`Optional` biểu diễn **có giá trị hoặc vắng giá trị** mà không yêu cầu caller truyền một `null` để diễn tả thiếu.

### 11.1. Optional không phải mô hình lỗi đầy đủ

```java
Optional<Integer> parsePositive(String text) {
    // empty có thể do sai số,
    // số âm, zero hoặc overflow.
}
```

Nếu API trả empty với mọi lỗi, caller không biết nguyên nhân. Đối với tìm kiếm mà “không tìm thấy” là tình huống bình thường, Optional thường hợp lý. Đối với validation cần báo “sai định dạng”, “ngoài phạm vi”, dùng **Result có error type**.

### 11.2. Optional không phải thuốc chữa mọi null

`Optional.of(null)` ném `NullPointerException`; `Optional.ofNullable(null)` trả empty. Nhưng **biến Optional bản thân vẫn là kiểu tham chiếu Java và có thể bị gán null**:

```java
Optional<String> unexpected = null;
```

Điều này là lý do hợp đồng cần yêu cầu **không trả Optional null** và phải được thực thi/kiểm thử ở biên.

## 12. Result: thành công hoặc một lỗi có ý nghĩa

Một kiểu Result đơn giản:

```text
Result<A,E> = Ok(A) | Err(E)

|Result<A,E>| = |A| + |E|
```

Đây là kiểu tổng: một kết quả hoặc là `Ok` có payload thành công, hoặc là `Err` có payload lỗi.

Trong Java 17:

```java
sealed interface Result<T, E>
    permits Ok, Err {
}

record Ok<T, E>(T value)
    implements Result<T, E> {}

record Err<T, E>(E error)
    implements Result<T, E> {}
```

Đây là *mô hình tối giản*; chưa có constructor check hay `map`/`flatMap`. Các ví dụ hoàn chỉnh ở phần sau sẽ thêm invariant và cách xử lý.

### 12.1. Vì sao phải có error type?

```text
parseQuantity :
    String → Result<Quantity, QuantityError>
```

Chữ ký nói: đầu vào là chuỗi, output **luôn là một trạng thái được phân biệt rõ** giữa giá trị hợp lệ và lỗi dự kiến, thay vì làm caller phải đoán thông qua null hoặc exception chung.

### 12.2. Result không biến lỗi hạ tầng thành điều không thể xảy ra

Ngay cả một API trả Result có thể gặp `OutOfMemoryError`, lỗi lập trình, sai concurrency hoặc runtime exception không được dự kiến. Khi nói “hàm toàn phần” với Result trong bài, ta đang nói **toàn phần theo các lỗi nghiệp vụ đã mô hình và trong điều kiện vận hành bình thường**, không phải cam kết bất khả thất bại đối với mọi trạng thái JVM.

## 13. Kiểu đơn vị: một giá trị có đúng một trường hợp

Trong mô hình toán học, một **unit type** có một giá trị duy nhất:

```text
Unit = {unit}

|Unit| = 1
```

Java không có một unit value type phổ quát giống `Unit` của một số ngôn ngữ FP. Nhưng ta có thể minh họa:

```java
enum Unit {
    INSTANCE
}
```

Hoặc một record rỗng:

```java
record Done() {}
```

Về nội dung, mọi instance `new Done()` có cùng tập component rỗng, và `equals` của record rỗng coi chúng bằng nhau theo giá trị; về **object identity Java**, nhiều instance vẫn có thể tồn tại. `Unit.INSTANCE` biểu diễn một giá trị enum duy nhất trong phạm vi thông thường.

### 13.1. Vì sao Unit hữu ích?

Một kết quả chỉ cần báo **thành công mà không có payload**:

```text
Result<Unit, SaveError>
```

Nó khác với việc dùng `null` làm thành công một cách ngầm định.

### 13.2. `void` khác Unit

Một method `void` không có biểu thức kết quả có thể được dùng như một giá trị `Unit` trong Java. Muốn trả thông tin thành công/lỗi dưới dạng dữ liệu, một result wrapper chứa Unit giúp compose theo kiểu. Đừng coi `void` và `Unit` hoàn toàn hoán đổi được ở type system Java.

## 14. Kiểu rỗng: diễn tả “không có giá trị hợp lệ”

Ở mức lý thuyết, một **empty type** có cardinality 0:

```text
Never = ∅

|Never| = 0
```

Trong một số ngôn ngữ, kiểu này mô tả một code path **không thể trả thành công** hoặc một trạng thái bất khả đạt.

Java có thể minh họa ý tưởng bằng một sealed hierarchy không có implementation nếu cấu trúc khai báo cho phép theo quy tắc ngôn ngữ, nhưng Java thông thường không có bottom type chuyên dụng cho mọi ngữ cảnh theo cách các ngôn ngữ FP khác cung cấp. Trong Java 17, nên xem `Never` là **một khái niệm mô hình**, không cố dựng một hierarchy không hợp lệ để “bắt chước” cú pháp.

### 14.1. “Không thể có giá trị” khác với null

`null` là sentinel của reference trong Java, không phải phần tử được công bố thuộc một empty type toán học. Nếu một API dùng `null` để nói “trường hợp bất khả đạt”, không có bảo đảm từ type checker rằng không ai truy cập sai.

### 14.2. Khi thiết kế cần trạng thái bất khả đạt

Đưa điều kiện vào constructor hoặc sum type. Ví dụ, tách `UnvalidatedOrder` và `ValidatedOrder` để không có instance `ValidatedOrder` sai được tạo qua public constructor, thay vì đặt cờ `isValid` rồi hy vọng mọi method nhớ kiểm.

## 15. Từ nhiều Boolean đến một kiểu tổng rõ nghĩa

Xét:

```java
record ConnectionState(
    boolean connecting,
    boolean connected,
    boolean closed
) {}
```

Ba Boolean cho:

```text
2 × 2 × 2 = 8 trạng thái
```

Nhưng một kết nối thường chỉ ở **một trong ba pha**:

```text
Connecting
Connected
Closed
```

Năm trong tám tổ hợp Boolean có thể vô nghĩa nếu quy tắc yêu cầu đúng một cờ true.

### 15.1. Chuyển từ product flag sang sum type

```java
enum ConnectionPhase {
    CONNECTING,
    CONNECTED,
    CLOSED
}
```

Nếu cần payload riêng từng trạng thái:

```java
sealed interface ConnectionState
    permits Connecting, Connected, Closed {}

record Connecting(String endpoint)
    implements ConnectionState {}

record Connected(String sessionId)
    implements ConnectionState {}

record Closed(String reason)
    implements ConnectionState {}
```

Giờ mỗi instance có một nhánh rõ, không còn “connecting=true, closed=true” trong cùng record. Constructor từng record vẫn cần kiểm null/blank/payload nếu domain yêu cầu.

### 15.2. Đúng một trạng thái không đồng nghĩa transition nào cũng hợp lệ

`Connected → Connecting` có thể bị cấm theo workflow, nhưng kiểu sum độc lập **chưa mô hình toàn bộ quy tắc chuyển trạng thái**. Muốn kiểm transition, có thể dùng hàm:

```text
transition :
    ConnectionState × Event
    → Result<ConnectionState, TransitionError>
```

Hàm và lỗi có kiểu giúp đưa workflow vào mô hình.

## 16. Tập con hợp lệ bằng invariant của record

Một yêu cầu: số lượng phải nằm trong khoảng 1..1000.

```java
record Quantity(int value) {
    Quantity {
        if (value < 1 || value > 1_000) {
            throw new IllegalArgumentException(
                "quantity must be 1..1000"
            );
        }
    }
}
```

Nhờ constructor, không thể tạo `new Quantity(0)` bằng cách gọi constructor thông thường.

Ta đã mô hình hóa:

```text
Quantity =
    { n ∈ int | 1 ≤ n ≤ 1000 }
```

Trong Java, đây là một **refinement type được mô phỏng bằng wrapper và runtime check**, không phải native refinement type mà compiler tự chứng minh biểu thức bất kỳ.

### 16.1. Bảo vệ toàn bộ đường tạo giá trị

Nếu class cho phép một setter hoặc một constructor khác không check, invariant bị thủng. Với record:

- Component field là private và final.
- Compact constructor có thể kiểm điều kiện.
- Nhưng component có kiểu mutable vẫn có thể bị sửa qua alias bên trong.
- Phải quản lý serialization/reflection/framework theo yêu cầu hệ thống.

Đừng nói một wrapper “bất khả sai trong mọi hoàn cảnh” chỉ từ một constructor check.

### 16.2. Việc parse vào Quantity là một phép biến đổi có thể lỗi

```text
String
  │ parse số
  ▼
int
  │ kiểm trong [1,1000]
  ▼
Quantity
```

Một `String` không phải lúc nào cũng có biểu diễn Quantity hợp lệ. Phép chuyển từ dữ liệu thô sang giá trị miền cần mô hình lỗi rõ.

## 17. Đưa ý nghĩa đơn vị đo vào kiểu

```java
record PriceCents(long value) {
    PriceCents {
        if (value < 0) {
            throw new IllegalArgumentException(
                "negative price"
            );
        }
    }
}

record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}
```

Hai wrapper này giúp tránh các lỗi như:

```java
// Tất cả đều là long/int, dễ gọi nhầm:
calculate(quantity, price, discount);

// Có kiểu riêng:
calculate(new PriceCents(100L), new Quantity(2));
```

Nếu method yêu cầu `PriceCents`, một `Quantity` không được truyền thay vào chỉ vì cùng giữ số nguyên.

### 17.1. “Make illegal states unrepresentable” cần hiểu đúng

Một khẩu hiệu thường gặp là **làm cho trạng thái sai không thể biểu diễn**. Trong Java, ta có thể **giảm đáng kể** trạng thái sai bằng kiểu riêng và kiểm constructor, nhưng vẫn có:

- `null` ở biến kiểu tham chiếu.
- Reflection/framework có thể vi phạm giả định nếu sử dụng sai.
- Dữ liệu lồng nhau mutable.
- Overflow khi biến đổi.
- Lỗi phụ thuộc DB/time/context không thể chỉ do một value type nội bộ giải quyết.

Mục tiêu thực dụng là **đưa bất biến vào ranh giới và làm đường đúng dễ hơn đường sai**.

## 18. Product type: dùng record có bất biến để xây “giá trị đáng tin”

Một dòng đơn hàng gồm mã sản phẩm, đơn giá, số lượng:

```java
record OrderLine(
    String sku,
    PriceCents unitPrice,
    Quantity quantity
) {
    OrderLine {
        java.util.Objects.requireNonNull(
            sku, "sku"
        );

        java.util.Objects.requireNonNull(
            unitPrice, "unitPrice"
        );

        java.util.Objects.requireNonNull(
            quantity, "quantity"
        );

        if (sku.isBlank()) {
            throw new IllegalArgumentException(
                "sku must not be blank"
            );
        }
    }
}
```

Mô hình:

```text
OrderLine =
    ValidSku × PriceCents × Quantity
```

Ở đây `sku` vẫn là String được kiểm blank trong constructor `OrderLine`, nên chưa có kiểu `ValidSku` riêng. Nếu SKU được dùng rộng ở nhiều nơi, có thể cân nhắc wrapper cho nó.

### 18.1. Một khi có OrderLine hợp lệ, hàm xử lý đơn giản hơn

```java
static long lineTotal(OrderLine line) {
    return Math.multiplyExact(
        line.unitPrice().value(),
        (long) line.quantity().value()
    );
}
```

Không cần kiểm quantity <=0 hay price âm **mỗi lần** nếu các wrapper được tạo hợp lệ, nhưng vẫn cần kiểm **overflow ở phép nhân**. Invariant về đầu vào không tự bảo đảm mọi phép tính tiếp theo có kết quả biểu diễn được.

## 19. Tính bất biến và aliasing: record không đóng băng object graph

Record:

```java
record DraftOrder(List<OrderLine> lines) {}
```

là một product type có một component List, nhưng **không tự copy List**:

```java
List<OrderLine> original =
    new ArrayList<>();

DraftOrder order = new DraftOrder(original);

original.add(line);
```

Nội dung `order.lines()` đổi theo alias `original`.

### 19.1. Defensive copy tại constructor

```java
record Order(List<OrderLine> lines) {
    Order {
        lines = List.copyOf(lines);
    }
}
```

`List.copyOf` ngăn việc sửa **cấu trúc danh sách nguồn** sau khi tạo làm thay đổi cấu trúc `Order.lines`, và cấm các thao tác sửa thông qua List trả ra.

Vì `OrderLine`, `PriceCents` và `Quantity` trong ví dụ là record chỉ gồm String/primitive hoặc immutable wrappers, các giá trị phần tử không lộ trạng thái mutable trong miền đang xét.

### 19.2. Shallow vs deep

`List.copyOf` là **copy nông theo phần tử**. Nếu `OrderLine` chứa `List<MutableTag>`, việc copy List ngoài không làm `MutableTag` bất biến. Đừng xem `record` hoặc `final` là bằng chứng về **deep immutability**.

### 19.3. Vì sao điều này quan trọng cho FP?

Một hàm toán học `f : Order → Total` giả định input là một giá trị ổn định. Nếu object graph thay đổi giữa hai lời gọi, cùng reference `order` có thể cho hai kết quả khác nhau. Chặn aliasing ở ranh giới giúp **referential transparency** và kiểm thử theo luật trở nên khả thi hơn.

## 20. Kiểu cho phép hợp thành phép biến đổi một cách an toàn

Cho hai phép:

```text
parse : String → Result<Quantity, QuantityError>

price : Quantity → TotalPrice
```

Không thể nối tùy tiện như `String → TotalPrice` mà bỏ qua nhánh lỗi; phải chọn cách xử lý Result.

Trong trường hợp hai hàm thuần, không có hiệu ứng ngữ cảnh:

```text
f : A → B
g : B → C

g ∘ f : A → C
```

Ở Java:

```java
Function<String, String> normalize =
    String::strip;

Function<String, Integer> length =
    String::length;

Function<String, Integer> composed =
    normalize.andThen(length);
```

Compiler đảm bảo output String của `normalize` phù hợp với input String của `length`. Nếu thay `length` bằng một `Function<Long, Boolean>`, phép ghép không khớp kiểu.

### 20.1. Type safety là cần nhưng không đủ

Hai hàm đều kiểu `Function<String,String>` nhưng một hàm trả SKU còn một hàm trả token bảo mật. Compiler vẫn cho phép ghép sai ý nghĩa nghiệp vụ vì cả hai là String.

Dùng wrapper như `Sku`, `Token` và những kiểu miền khác khi cần **compiler hỗ trợ phân biệt nghĩa**.

## 21. Kiểu cũng thể hiện thứ tự các giai đoạn

Một pipeline xử lý đăng ký:

```text
RawRegistration
       │ validate
       ▼
ValidatedRegistration
       │ price
       ▼
PricedRegistration
       │ authorize
       ▼
AuthorizedRegistration
```

Nếu mỗi stage có kiểu input/output cụ thể:

```java
ValidatedRegistration validate(
    RawRegistration input
);

PricedRegistration price(
    ValidatedRegistration input
);

AuthorizedRegistration authorize(
    PricedRegistration input
);
```

thì code không thể gọi trực tiếp `authorize(raw)` nếu chưa có giá trị `PricedRegistration`.

### 21.1. Typestate: encode một phần workflow bằng kiểu

Cách này thường được gọi **typestate**: những pha trạng thái khác nhau được mô hình thành các kiểu riêng. Compiler ngăn một số chuyển pha sai.

Giới hạn: một hệ thống thực tế còn có các điều kiện runtime như quyền của người dùng, timeout, tồn kho hoặc giao dịch DB. Dù một `AuthorizedRegistration` đã được xây, quyền có thể bị thu hồi về sau. Type safety không thay consistency và security.

### 21.2. Không tạo hàng chục kiểu chỉ vì có nhiều method nhỏ

Nếu một stage không mang invariant mới và chỉ đổi cách trình bày tạm thời, việc tạo thêm record có thể làm code khó đọc. Ưu tiên kiểu riêng khi nó thể hiện **cam kết miền quan trọng** hoặc chặn một đường lỗi thực tế.

## 22. Null: một lỗ hổng trong cách xem reference type là tập không rỗng

Trong Java:

```java
String name = null;
Order order = null;
Result<String, String> result = null;
```

các dòng trên đều có thể biên dịch. Vì thế type của biến tham chiếu không cho phép kết luận “luôn có một instance hợp lệ”.

### 22.1. Những giải pháp thực dụng

- Kiểm `Objects.requireNonNull` trong constructor/boundary.
- Dùng `Optional` khi thiếu giá trị là trạng thái có ý nghĩa.
- Dùng `Result` khi validation có thể thất bại với lý do cụ thể.
- Dùng annotation nullability và static analysis trong dự án nếu có, **không coi annotation là phép chứng minh tuyệt đối**.
- Không trả `null` từ method được đặc tả là luôn trả `Optional` hoặc `Result`.

### 22.2. `Optional.ofNullable` có làm mất thông tin?

```java
Optional<String> maybe =
    Optional.ofNullable(raw);
```

Nếu `raw == null`, ta nhận Optional.empty. Điều này hợp lý nếu `null` có nghĩa **thiếu**. Nhưng nếu `null` có nghĩa “cấu hình hỏng”, việc biến nó thành empty có thể **che một lỗi lập trình**. Hợp đồng quyết định cách xử lý.

### 22.3. Java không có non-null reference type phổ quát trong cú pháp thông thường

Khác một số ngôn ngữ có phân biệt `String`/`String?` trong type system, Java 17 không cưỡng chế không-null cho mọi reference bằng syntax chuẩn. Thực hành “kiểu như tập giá trị” phải thừa nhận giới hạn này.

## 23. Generics: một kiểu được tham số hóa bởi kiểu khác

`List<String>` và `List<Integer>` có cùng generic class nhưng ràng buộc element type khác nhau.

```java
List<String> names =
    List.of("Lan", "Minh");

List<Integer> ages =
    List.of(21, 30);
```

Generic parameter giúp compiler ngăn việc đưa `Integer` vào `List<String>` qua API có kiểu đúng.

### 23.1. Generics invariance

Trong Java:

```java
List<Integer> ints = new ArrayList<>();

// Không hợp lệ:
// List<Number> numbers = ints;
```

Nếu cho gán như vậy, caller qua `numbers` có thể thêm `Double`, làm `ints` chứa phần tử không phải Integer. Do đó generic `List<T>` không tự có quan hệ subtype theo parameter.

### 23.2. Wildcard theo vai trò

```java
static double sumNumbers(
    List<? extends Number> values
) {
    double total = 0.0;

    for (Number n : values) {
        total += n.doubleValue();
    }

    return total;
}
```

`? extends Number` cho phép **đọc** Number từ danh sách kiểu con, nhưng không cho thêm Number tùy ý vào nguồn.

```java
static void addDefaults(
    List<? super Integer> destination
) {
    destination.add(0);
    destination.add(1);
}
```

`? super Integer` phù hợp khi **ghi** Integer vào một collection có kiểu phần tử là Integer hoặc supertype thích hợp.

Nguyên tắc gợi nhớ là **PECS: Producer Extends, Consumer Super**. Dùng nó theo vai trò API, không coi wildcard là giải pháp cho bất biến hay lỗi runtime của mọi collection.

## 24. Kiểu hàm có hướng input/output: giải thích variance qua Java `Function`

Một hàm:

```text
f : A → B
```

**nhận** A (vị trí tiêu thụ input) và **sinh** B (vị trí tạo output). Vì vậy trong các API generic hợp thành, Java thường biểu diễn:

```java
Function<? super A, ? extends B>
```

Ví dụ:

```java
static <A, B> List<B> transform(
    List<A> source,
    Function<? super A, ? extends B> f
) {
    return source.stream()
        .map(f)
        .toList();
}
```

Tại sao:

- `? super A`: mapper có thể nhận A hoặc một supertype của A.
- `? extends B`: mapper có thể trả B hoặc subtype của B.

### 24.1. Điều kiện generic không thay nghĩa của domain

Một `Function<Object,String>` có thể được dùng để xử lý `String` vì Object nhận được String. Nhưng nếu implementation bên trong giả định mọi Object là một `Order` rồi cast, nó vẫn có thể fail runtime. Type signature phù hợp không cứu **một implementation có tiền điều kiện ẩn không đúng**.

## 25. Kiểu kết quả và lỗi: thực hiện hợp đồng thay vì trả sentinel

Một API cũ:

```java
static int parseQuantity(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
```

Lỗi là `-1`. Nhưng khi caller chỉ nhìn kiểu `int`, nó không biết `-1` có nghĩa gì, có thể truyền tiếp vào phép nhân hoặc tính tổng.

Một kiểu Result rõ:

```text
parseQuantity :
    String → Result<Quantity, ParseQuantityError>
```

Lợi ích:

- Thành công luôn mang `Quantity` đã qua kiểm.
- Lỗi có loại được đặt tên rõ.
- Caller phải phân biệt `Ok` và `Err` khi muốn xử lý đầy đủ.
- Không vô tình coi sentinel là số lượng hợp lệ.
- Các phép `map`/`flatMap` có thể được định nghĩa theo chính sách lỗi nhất quán.

### 25.1. Không có Result generic chuẩn trong Java 17

Java 17 có `Optional`, nhưng không có `Result<T,E>` chuẩn như trong một số ngôn ngữ FP. Có thể tự xây bằng `sealed interface` và `record` hoặc dùng thư viện phù hợp với convention dự án.

### 25.2. Thiết kế error cũng là mô hình kiểu

Không phải chỉ kiểu dữ liệu thành công mới có ý nghĩa. Các kiểu lỗi như:

```text
BlankQuantity
NotANumber
OutOfRange
```

là một **sum type** của các trường hợp lỗi. Khi caller cần xuất mã lỗi chính xác, phân biệt case lỗi bằng kiểu/enum giúp tránh phụ thuộc một thông báo String tự do có thể đổi theo bản địa hóa.

## 26. Kiểu chỉ giảm trạng thái sai nếu invariant được bảo toàn qua mọi phép biến đổi

Một `Quantity` hợp lệ với `1 ≤ value ≤ 1000` chưa bảo đảm phép cộng hai Quantity vẫn hợp lệ:

```text
Quantity(900) + Quantity(200) = 1100
```

`1100` nằm ngoài miền đã chọn.

Nếu muốn:

```text
add : Quantity × Quantity → Quantity
```

thì hàm **không toàn phần** trên mọi cặp Quantity theo ý nghĩa nghiệp vụ. Một số lựa chọn:

1. Đổi codomain thành `Result<Quantity,QuantityError>`.
2. Chọn một kiểu kết quả rộng hơn, như `TotalUnits`.
3. Giới hạn miền input bằng một điều kiện mà type system có thể biểu đạt hoặc validation runtime.
4. Định nghĩa phép toán saturating `min(1000,a+b)`, **nhưng phải là chính sách thật**, không chỉ cách né lỗi.

**Thiết kế kiểu cần xét cả việc tập giá trị có đóng dưới các phép toán được cung cấp hay không.**

## 27. Phép biến đổi thuần và referential transparency

Một hàm thuần (*pure function*) cho cùng kết quả với cùng giá trị đầu vào và không tạo tác dụng phụ quan sát được ngoài kết quả theo mô hình.

```java
static boolean isLarge(Quantity quantity) {
    return quantity.value() >= 500;
}
```

Khi `Quantity` bất biến và không có dependency ngoài, caller có thể thay lời gọi bằng kết quả đã tính trước trong ngữ cảnh tương đương (**referential transparency**).

Nhưng chữ ký:

```java
Function<Quantity, Boolean>
```

**không bảo đảm** callback thuần. Java cho phép:

```java
AtomicInteger calls = new AtomicInteger();

Function<Quantity, Boolean> impure =
    quantity -> {
        calls.incrementAndGet();
        return quantity.value() >= 500;
    };
```

Hai lambda có **cùng kiểu**, có thể cùng trả Boolean, nhưng hành vi về tác dụng phụ khác nhau.

### 27.1. Tính thuần là hợp đồng hành vi, không được chứng minh chỉ bằng kiểu Java

Kiểu có thể giúp ngăn truyền nhầm dữ liệu, nhưng side effects, clock, I/O, random và shared mutable state cần phân tích riêng. Với imperative shell, những hành vi ấy có thể chính đáng; điều quan trọng là **đưa chúng ra ranh giới có hợp đồng rõ ràng**.

## 28. “Giữ nguyên kiểu” vẫn có thể phá hợp đồng biến đổi

Hai hàm đều:

```text
String → String
```

Ví dụ:

```java
Function<String, String> normalize =
    String::strip;

Function<String, String> token =
    s -> "TOKEN:" + s;
```

Cùng kiểu không có nghĩa cùng ý nghĩa. Đảo thứ tự có thể tạo kết quả khác. Một phép biến đổi cần hợp đồng:

- Điều kiện đầu vào.
- Kết quả đầu ra mong đợi.
- Invariant cần giữ.
- Thứ tự/thời điểm nếu có.
- Error policy.
- Tác dụng phụ hoặc cam kết không có tác dụng phụ.

### 28.1. Dùng kiểu miền để chặn biến đổi sai thứ tự

```text
RawSku → NormalizedSku → DisplayLabel
```

Nếu mỗi loại là một wrapper khác nhau, trình biên dịch có thể ngăn truyền `DisplayLabel` vào nơi đòi `RawSku`. Đây là lý do “types as sets” quan trọng cho **hợp đồng của phép biến đổi**, không chỉ là cách đặt tên dữ liệu.

## 29. Mô hình tập giá trị và trạng thái hợp lệ: bảng quyết định

| Tình huống | Mô hình thường phù hợp | Lưu ý |
| --- | --- | --- |
| Hai thành phần luôn cùng có | `record A(B,C)` | Constructor kiểm null/invariant |
| Chính xác một trong nhiều trường hợp | `sealed interface` + records | Tránh nhiều nullable flags |
| Có hoặc không có giá trị | `Optional<T>` | Không mang lý do lỗi |
| Thành công hoặc lỗi có cấu trúc | `Result<T,E>` | Cần định nghĩa nhánh Ok/Err |
| Số lượng 1..1000 | `record Quantity(int)` | Xác thực lúc tạo |
| Giá tiền có đơn vị cents | `record PriceCents(long)` | Chọn overflow/rounding |
| ID miền khác nhau cùng là String | Wrapper types | Ngăn truyền nhầm |
| Dữ liệu được sửa liên tục bên trong | Mutable state có ownership rõ | Snapshot khi qua pure core |
| Danh sách các giá trị bất biến | `List.copyOf` + immutable elements | Copy nông theo phần tử |
| Một stage biến đổi có thể lỗi | `A → Result<B,E>` | Nối bằng `flatMap`/bind |
| Một stage thuần không lỗi dự kiến | `Function<A,B>` | Không tự bảo đảm thuần |
| Nhiều kiểm tra độc lập cần tích lũy lỗi | Validation/Applicative | Không đánh đồng fail-fast |

## 30. Case study: từ văn bản số lượng đến báo giá có kiểu

Một API nhận số lượng từ biểu mẫu:

```text
rawQuantity : String
unitPrice   : PriceCents
```

Yêu cầu:

- Số lượng là số nguyên thập phân sau khi loại whitespace ở hai đầu.
- Số lượng hợp lệ thuộc **1..1000**.
- Đơn giá là số nguyên không âm tính bằng **cent**.
- Thành tiền bằng đơn giá nhân số lượng.
- Nếu phép nhân vượt `long`, trả mã lỗi, **không wraparound**.
- Lỗi biểu mẫu dự kiến phải có kiểu, không dùng `-1`/`null` làm sentinel.
- Mọi phép biến đổi trong core không ghi DB hoặc đọc trạng thái global.

Hợp đồng mong muốn:

```text
parseQuantity:
    String → Result<Quantity, DomainError>

lineTotal:
    PriceCents × Quantity
        → Result<TotalCents, DomainError>

quote:
    String × PriceCents
        → Result<TotalCents, DomainError>
```

### 30.1. Vẽ sơ đồ các tập giá trị

```text
               Raw text
                  │
                  ▼
             parseQuantity
                  │
         ┌────────┴────────┐
         ▼                 ▼
   Ok(Quantity)      Err(DomainError)
         │
         ▼
  lineTotal(PriceCents)
         │
    ┌────┴─────┐
    ▼          ▼
 Ok(Total)   Err(Overflow)
    │
    ▼
  UI / application shell
```

Với một Result fail-fast, bước nhân giá chỉ chạy nếu bước parse thành công. Hợp đồng này khác với phép tính trực tiếp `String × long` không có điều kiện miền.

### 30.2. Ví dụ tính tay

```text
rawQuantity = " 3 "
unitPrice   = 2500 cents

parse:
    " 3 " → Quantity(3)

multiply:
    2500 × 3 = 7500 cents

result:
    Ok(TotalCents(7500))
```

Các trường hợp lỗi:

| Input | Kết quả theo đặc tả |
| --- | --- |
| `null` | `MISSING_QUANTITY` |
| `""` hoặc toàn whitespace | `MISSING_QUANTITY` |
| `"abc"` | `INVALID_INTEGER` |
| `"1.5"` | `INVALID_INTEGER` |
| `"0"` | `QUANTITY_OUT_OF_RANGE` |
| `"-2"` | `QUANTITY_OUT_OF_RANGE` |
| `"1001"` | `QUANTITY_OUT_OF_RANGE` |
| `"3"` và giá 2500 | `Ok(TotalCents(7500))` |
| `"2"` và giá `Long.MAX_VALUE` | `MULTIPLICATION_OVERFLOW` |

**Chính sách cụ thể:** nếu chuỗi có chữ số nhưng giá trị vượt phạm vi `int`, phép `Integer.parseInt` cũng báo lỗi parse và chúng ta phân loại `INVALID_INTEGER`. Nếu nghiệp vụ muốn phân biệt “định dạng hợp lệ nhưng lớn hơn phạm vi”, hãy parse bằng `BigInteger` rồi áp giới hạn.

## 31. Định nghĩa các tập giá trị miền bằng record

Ba wrapper:

```java
public record Quantity(int value) {
    public Quantity {
        if (value < 1 || value > 1_000) {
            throw new IllegalArgumentException(
                "quantity must be 1..1000"
            );
        }
    }
}

public record PriceCents(long value) {
    public PriceCents {
        if (value < 0L) {
            throw new IllegalArgumentException(
                "negative price"
            );
        }
    }
}

public record TotalCents(long value) {
    public TotalCents {
        if (value < 0L) {
            throw new IllegalArgumentException(
                "negative total"
            );
        }
    }
}
```

Trong ba record này, mỗi kiểu có invariant khác nhau:

```text
Quantity
    = { n ∈ int | 1 ≤ n ≤ 1000 }

PriceCents
    = { n ∈ long | n ≥ 0 }

TotalCents
    = { n ∈ long | n ≥ 0 }
```

`PriceCents` và `TotalCents` có cùng miền số học trong demo, nhưng **khác vai trò**. Không truyền một giá trị tổng vào tham số yêu cầu đơn giá chỉ vì cả hai cùng là long.

### 31.1. Dữ liệu là giá trị; thao tác là phép biến đổi

Không đặt một hàm gọi payment gateway vào `PriceCents`. Record giá trị nên giữ dữ liệu ổn định. Phép tính nằm trong hàm thuần; hành vi I/O đặt ở shell.

### 31.2. Khi giá trị âm có ý nghĩa riêng

Hoàn tiền, bút toán đảo hoặc điều chỉnh có thể có số âm. Đừng phá invariant của `PriceCents` chỉ để chứa hoàn tiền. Thiết kế một kiểu `SignedDeltaCents`/`Adjustment` với hợp đồng phù hợp.

## 32. Tập các lỗi cũng là một kiểu

Với case study, ta dùng enum hữu hạn:

```java
enum DomainError {
    MISSING_QUANTITY,
    INVALID_INTEGER,
    QUANTITY_OUT_OF_RANGE,
    MULTIPLICATION_OVERFLOW
}
```

Ở mức mô hình:

```text
DomainError =
    Missing
    + InvalidInteger
    + OutOfRange
    + Overflow
```

Bốn trường hợp có nhãn rõ ràng. UI có thể ánh xạ mã lỗi sang nội dung tiếng Việt hoặc nhiều ngôn ngữ khác mà không cần parse text exception.

### 32.1. Mã lỗi không phải mọi thông tin lỗi

Nếu cần vị trí field, giá trị đầu vào đã làm sạch hoặc lỗi chi tiết, dùng một sum type có payload:

```java
sealed interface QuantityError
    permits Missing, Invalid, OutOfRange {
}

record Missing()
    implements QuantityError {}

record Invalid(String reason)
    implements QuantityError {}

record OutOfRange(int min, int max)
    implements QuantityError {}
```

Với dữ liệu nhạy cảm, không nên đặt mật khẩu/token thô vào error payload hay log. Tham số lỗi phải phù hợp chính sách bảo mật và quyền truy cập.

### 32.2. Số trường hợp lỗi có thể phát triển

Thêm một lỗi mới ảnh hưởng mapping UI, thống kê và API contract. Dùng enum phù hợp với lỗi nhỏ, đồng nhất; dùng sealed hierarchy khi các nhánh có payload và hành vi khác nhau.

## 33. Vì sao `Result<T,E>` là hợp đồng tốt hơn `T` hoặc `null`?

Giả sử:

```text
parseQuantity : String → Quantity
```

Một chuỗi `"xyz"` không có Quantity tương ứng. Ta buộc phải:

- Ném exception.
- Trả null.
- Dùng giá trị sentinel.
- Hoặc thay kiểu kết quả thành một **tập tổng** có nhánh lỗi.

Chọn:

```text
Result<Quantity, DomainError>
    = Ok(Quantity) | Err(DomainError)
```

Khi đó mọi input thông thường đều có một outcome nằm trong kiểu Result (theo miền nghiệp vụ đã mô hình). Caller xử lý nhánh rõ ràng.

### 33.1. Không nên lạm dụng Result cho mọi phép tính

Một `Quantity.value()` chỉ trả `int` đã hợp lệ; bọc nó thành `Result<Integer,Error>` là thừa nếu không có lý do lỗi. Mục tiêu của Result là diễn đạt **sự thất bại dự kiến** chứ không phải mọi lời gọi Java đều phải tạo thêm object lỗi.

### 33.2. Không lẫn lỗi dữ liệu với lỗi hạ tầng

Lỗi parse/số lượng/overflow là các outcome miền. Lỗi network timeout khi lưu quote là một phạm trù khác, cần kiểu/chính sách xử lý riêng tại I/O boundary.

## 34. Chương trình Java 17 hoàn chỉnh: kiểu giá trị và typed result

Đặt mã dưới đây trong file `TypedValueContractDemo.java` ở một dự án Java 17 thực hành riêng. Đây là ví dụ **tự chứa**, không yêu cầu thêm thư viện ngoài JDK và không tạo file mới trong module bài học.

```java
import java.util.Objects;
import java.util.function.Function;

public final class TypedValueContractDemo {
    private TypedValueContractDemo() {}

    // Miền giá trị: [1, 1000].
    public record Quantity(int value) {
        public Quantity {
            if (value < 1 || value > 1_000) {
                throw new IllegalArgumentException(
                    "quantity must be 1..1000"
                );
            }
        }
    }

    // Đơn giá không âm, đơn vị cent.
    public record PriceCents(long value) {
        public PriceCents {
            if (value < 0L) {
                throw new IllegalArgumentException(
                    "negative unit price"
                );
            }
        }
    }

    // Tổng tiền không âm, đơn vị cent.
    public record TotalCents(long value) {
        public TotalCents {
            if (value < 0L) {
                throw new IllegalArgumentException(
                    "negative total"
                );
            }
        }
    }

    // Những lỗi được công bố là outcome nghiệp vụ.
    public enum DomainError {
        MISSING_QUANTITY,
        INVALID_INTEGER,
        QUANTITY_OUT_OF_RANGE,
        MULTIPLICATION_OVERFLOW
    }

    // Kiểu tổng có hai trường hợp:
    // Ok(T) hoặc Err(E).
    public sealed interface Result<T, E>
        permits Ok, Err {

        <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        );

        default <U> Result<U, E> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            return this.<Result<U, E>>fold(
                error -> new Err<>(error),
                value -> new Ok<>(
                    Objects.requireNonNull(
                        mapper.apply(value),
                        "mapped value"
                    )
                )
            );
        }

        default <U> Result<U, E> flatMap(
            Function<? super T,
                     ? extends Result<U, E>> next
        ) {
            Objects.requireNonNull(next, "next");

            return this.<Result<U, E>>fold(
                error -> new Err<>(error),
                value -> Objects.requireNonNull(
                    next.apply(value),
                    "flatMap result"
                )
            );
        }
    }

    public record Ok<T, E>(T value)
        implements Result<T, E> {

        public Ok {
            Objects.requireNonNull(
                value, "ok value"
            );
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(
                onError, "onError"
            );
            Objects.requireNonNull(
                onSuccess, "onSuccess"
            );

            return onSuccess.apply(value);
        }
    }

    public record Err<T, E>(E error)
        implements Result<T, E> {

        public Err {
            Objects.requireNonNull(
                error, "error"
            );
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(
                onError, "onError"
            );
            Objects.requireNonNull(
                onSuccess, "onSuccess"
            );

            return onError.apply(error);
        }
    }

    // String -> Result<Quantity, DomainError>.
    public static Result<Quantity, DomainError>
    parseQuantity(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Err<>(
                DomainError.MISSING_QUANTITY
            );
        }

        final int parsed;
        try {
            parsed = Integer.parseInt(
                raw.strip()
            );
        } catch (NumberFormatException ex) {
            return new Err<>(
                DomainError.INVALID_INTEGER
            );
        }

        if (parsed < 1 || parsed > 1_000) {
            return new Err<>(
                DomainError.QUANTITY_OUT_OF_RANGE
            );
        }

        return new Ok<>(
            new Quantity(parsed)
        );
    }

    // Chỉ nhận giá trị miền đã hợp lệ.
    public static Result<TotalCents, DomainError>
    lineTotal(
        PriceCents unitPrice,
        Quantity quantity
    ) {
        Objects.requireNonNull(
            unitPrice, "unitPrice"
        );
        Objects.requireNonNull(
            quantity, "quantity"
        );

        try {
            long cents = Math.multiplyExact(
                unitPrice.value(),
                (long) quantity.value()
            );

            return new Ok<>(
                new TotalCents(cents)
            );
        } catch (ArithmeticException ex) {
            return new Err<>(
                DomainError.MULTIPLICATION_OVERFLOW
            );
        }
    }

    // Chỉ gọi lineTotal khi parse thành công.
    public static Result<TotalCents, DomainError>
    quote(
        String rawQuantity,
        PriceCents unitPrice
    ) {
        Objects.requireNonNull(
            unitPrice, "unitPrice"
        );

        return parseQuantity(rawQuantity)
            .flatMap(quantity ->
                lineTotal(unitPrice, quantity)
            );
    }

    // Boundary trình bày, không làm biến đổi domain.
    public static String render(
        Result<TotalCents, DomainError> result
    ) {
        Objects.requireNonNull(result, "result");

        return result.fold(
            error -> "ERR:" + error.name(),
            total -> "OK:" + total.value()
        );
    }

    public static void main(String[] args) {
        PriceCents price =
            new PriceCents(2_500L);

        Result<TotalCents, DomainError> result =
            quote(" 3 ", price);

        String actual = render(result);

        if (!actual.equals("OK:7500")) {
            throw new AssertionError(
                "unexpected result: " + actual
            );
        }

        String invalid = render(
            quote("0", price)
        );

        if (!invalid.equals(
            "ERR:QUANTITY_OUT_OF_RANGE"
        )) {
            throw new AssertionError(
                "unexpected error: " + invalid
            );
        }

        System.out.println(actual);
        System.out.println(invalid);
    }
}
```

Kết quả mong đợi:

```text
OK:7500
ERR:QUANTITY_OUT_OF_RANGE
```

### 34.1. Kiểu thể hiện những điều gì?

- `Quantity` luôn có giá trị từ 1 đến 1000 khi được tạo hợp lệ.
- `PriceCents` và `TotalCents` biểu diễn hai ý nghĩa miền riêng.
- `parseQuantity` công bố khả năng lỗi bằng `Result`.
- `lineTotal` nhận **giá và số lượng đã được kiểm tra**.
- `quote` dùng `flatMap` để nối hai phép tính có thể thất bại.
- `render` dùng `fold` để xử lý đúng hai nhánh.

### 34.2. Kiểu chưa bảo đảm điều gì?

- Dữ liệu đầu vào ở nơi khác vẫn có thể null, cần kiểm tại boundary.
- Compiler Java không chứng minh bất biến 1..1000; constructor kiểm tra ở runtime.
- `Result` generic vẫn có thể bị thao túng sai bằng raw types/unchecked casts hoặc framework.
- `Result` không tự bắt mọi exception/runtime failure.
- Code chưa có currency, chính sách thuế, giao dịch DB hoặc định dạng hiển thị đa ngôn ngữ.
- Hệ thống lớn cần xử lý số lượng giao dịch/cộng tổng và consistency riêng.

### 34.3. Vì sao dùng `fold` thay vì pattern-switch?

Java 17 có sealed class/interface và pattern matching cho `instanceof`, nhưng pattern matching `switch` trên kiểu sealed **chưa là tính năng ổn định mặc định** trong Java 17. `fold` xử lý được mọi nhánh qua hai callback và tương thích Java 17 không bật preview features.

## 35. Tính đúng đắn của `flatMap`: bảo toàn nhánh lỗi

Với:

```java
Result<Quantity, DomainError> parsed =
    parseQuantity("abc");
```

kết quả là `Err(INVALID_INTEGER)`.

Gọi:

```java
Result<TotalCents, DomainError> finalResult =
    parsed.flatMap(quantity ->
        lineTotal(new PriceCents(2500), quantity)
    );
```

Callback `lineTotal` **không được gọi** trên nhánh Err. Trong chương trình ví dụ, `Err.fold` chỉ chạy `onError`; kết quả của `flatMap` vẫn là `Err(INVALID_INTEGER)`, nhưng với generic thành công là `TotalCents`.

### 35.1. Khác `map` như thế nào?

`map` biến:

```text
Result<A,E> + (A → B)
    → Result<B,E>
```

`flatMap` biến:

```text
Result<A,E> + (A → Result<B,E>)
    → Result<B,E>
```

Nếu dùng `map` với callback đã trả Result, ta nhận **Result lồng Result** thay vì nối chuỗi outcome.

### 35.2. Hợp đồng thống nhất error type

Mã ví dụ dùng cùng `DomainError` cho parse và nhân tiền. Trong hệ thống lớn, các bước có thể có error type khác nhau; phải thống nhất qua sum type hoặc mapping rõ ràng, không dùng unchecked cast để ghép.

## 36. Kiểu result cũng có những quy luật có thể kiểm thử

Với `Ok`/`Err` có nghĩa tương đương theo giá trị, các luật Functor/Monad quen thuộc có thể giúp kiểm tra implementation `map`/`flatMap` khi callback **thuần, tổng và không trả null**.

**Functor identity:**

```text
result.map(id) = result
```

**Functor composition:**

```text
result.map(f).map(g)
    = result.map(f.andThen(g))
```

**Monad right identity:**

```text
result.flatMap(Ok::new) = result
```

**Monad left identity:**

```text
Ok(x).flatMap(f) = f(x)
```

**Monad associativity:**

```text
result.flatMap(f).flatMap(g)
    = result.flatMap(x -> f(x).flatMap(g))
```

Ở Java 17, method reference `Ok::new` generic có thể cần type witness tùy ngữ cảnh; trong bài tập có thể viết lambda rõ kiểu thay vì ép compiler suy ra một nested generic phức tạp.

### 36.1. Những luật này cần miền hàm phù hợp

Nếu mapper ném exception không dự kiến, trả null hoặc ghi state bên ngoài, ta không thể áp dụng phép chứng minh giá trị một cách vô điều kiện. Mẫu `Result` trong bài cố ý từ chối `null` ở Ok/Err và `flatMap` result, nên callback phải tuân hợp đồng đó.

### 36.2. Tính đúng không chỉ từ luật Monad

Nếu `parseQuantity("0")` trả Ok(Quantity(0)) bằng một cách bypass constructor, các luật map/flatMap có thể vẫn đúng nhưng **hợp đồng miền Quantity sai**. Phải test cả constructor invariant và **semantics nghiệp vụ**.

## 37. JUnit 5: kiểm tra boundary và hợp đồng kết quả

Đặt test trong `TypedValueContractDemoTest.java` cùng package với chương trình mẫu và thêm JUnit Jupiter 5 vào dự án thực hành.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class TypedValueContractDemoTest {

    @Test
    void validInputProducesTypedTotal() {
        var result =
            TypedValueContractDemo.quote(
                " 3 ",
                new TypedValueContractDemo.PriceCents(
                    2_500L
                )
            );

        assertEquals(
            "OK:7500",
            TypedValueContractDemo.render(result)
        );
    }

    @Test
    void missingInputIsExplicitError() {
        var price =
            new TypedValueContractDemo.PriceCents(
                2_500L
            );

        assertEquals(
            "ERR:MISSING_QUANTITY",
            TypedValueContractDemo.render(
                TypedValueContractDemo.quote(
                    null, price
                )
            )
        );

        assertEquals(
            "ERR:MISSING_QUANTITY",
            TypedValueContractDemo.render(
                TypedValueContractDemo.quote(
                    "  ", price
                )
            )
        );
    }

    @Test
    void invalidIntegerIsNotSentinel() {
        var result =
            TypedValueContractDemo.parseQuantity(
                "one"
            );

        assertEquals(
            new TypedValueContractDemo.Err<
                TypedValueContractDemo.Quantity,
                TypedValueContractDemo.DomainError
            >(
                TypedValueContractDemo.DomainError
                    .INVALID_INTEGER
            ),
            result
        );
    }

    @Test
    void outOfRangeHasDifferentErrorCode() {
        var result =
            TypedValueContractDemo.parseQuantity(
                "1001"
            );

        assertEquals(
            new TypedValueContractDemo.Err<
                TypedValueContractDemo.Quantity,
                TypedValueContractDemo.DomainError
            >(
                TypedValueContractDemo.DomainError
                    .QUANTITY_OUT_OF_RANGE
            ),
            result
        );
    }
}
```

### 37.1. Kiểm tra một nhánh lỗi không che nhánh khác

Test `"one"` và `"1001"` đòi **hai mã lỗi khác nhau**. Điều này kiểm tra rằng việc parse và việc kiểm miền không bị gộp thành một sentinel mơ hồ.

### 37.2. Test không yêu cầu so identity object

Records có `equals` theo component; các instance `Err` cùng error code được so bằng giá trị. Không dùng `assertSame` khi hợp đồng chỉ yêu cầu equality theo nội dung.

## 38. JUnit 5: invariant và tràn số

```java
@Test
void invalidDomainValuesCannotBeConstructed() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new TypedValueContractDemo
            .Quantity(0)
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new TypedValueContractDemo
            .Quantity(1001)
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new TypedValueContractDemo
            .PriceCents(-1L)
    );
}

@Test
void arithmeticOverflowIsTypedFailure() {
    var price =
        new TypedValueContractDemo.PriceCents(
            Long.MAX_VALUE
        );

    var result =
        TypedValueContractDemo.quote(
            "2", price
        );

    assertEquals(
        "ERR:MULTIPLICATION_OVERFLOW",
        TypedValueContractDemo.render(result)
    );
}

@Test
void zeroPriceIsValidButZeroQuantityIsNot() {
    var price =
        new TypedValueContractDemo.PriceCents(
            0L
        );

    assertEquals(
        "OK:0",
        TypedValueContractDemo.render(
            TypedValueContractDemo.quote(
                "5", price
            )
        )
    );

    assertEquals(
        "ERR:QUANTITY_OUT_OF_RANGE",
        TypedValueContractDemo.render(
            TypedValueContractDemo.quote(
                "0", price
            )
        )
    );
}
```

### 38.1. Hai kiểu cùng chứa zero nhưng có hợp đồng khác

- `PriceCents(0)` hợp lệ: hàng miễn phí.
- `Quantity(0)` không hợp lệ: quy tắc demo yêu cầu tối thiểu một đơn vị.

Đó là lý do wrapper miền có ý nghĩa hơn việc mọi tham số chỉ là một `long` hoặc `int`.

### 38.2. Lỗi overflow là một phần của phép biến đổi

Ngay cả khi cả hai input hợp lệ, kết quả có thể vượt miền long. Bởi vậy `lineTotal` trả Result thay vì luôn trả TotalCents.

## 39. Test luật `map` và `flatMap` trên hai nhánh

```java
@Test
void mapIdentityPreservesResult() {
    TypedValueContractDemo.Result<
        TypedValueContractDemo.Quantity,
        TypedValueContractDemo.DomainError
    > ok =
        TypedValueContractDemo.parseQuantity("3");

    var error =
        TypedValueContractDemo.parseQuantity("bad");

    assertEquals(
        ok,
        ok.map(java.util.function.Function.identity())
    );

    assertEquals(
        error,
        error.map(
            java.util.function.Function.identity()
        )
    );
}

@Test
void flatMapSkipsContinuationForError() {
    var parsed =
        TypedValueContractDemo.parseQuantity(
            "bad"
        );

    var invoked =
        new java.util.concurrent.atomic.AtomicInteger();

    var result = parsed.flatMap(quantity -> {
        invoked.incrementAndGet();

        return TypedValueContractDemo.lineTotal(
            new TypedValueContractDemo.PriceCents(
                2_500L
            ),
            quantity
        );
    });

    assertEquals(0, invoked.get());

    assertEquals(
        "ERR:INVALID_INTEGER",
        TypedValueContractDemo.render(result)
    );
}
```

### 39.1. Vì sao dùng AtomicInteger trong test không biến logic miền thành stateful?

Counter ở đây là **instrumentation của test** để quan sát callback có bị gọi sai không. Hàm miền chính vẫn được thiết kế thuần; không nên đặt counter như vậy vào production callback rồi cho rằng type system đã bảo đảm purity.

### 39.2. Test property mạnh hơn

Sinh nhiều Quantity hợp lệ và nhiều PriceCents, kiểm tra rằng:

- Nếu `price × quantity` nằm trong long, quote trả giá trị đúng theo oracle.
- Nếu vượt long, quote trả `MULTIPLICATION_OVERFLOW`.
- Với input không parse được, callback tính giá không chạy.
- `map(identity)` giữ Ok và Err.
- `flatMap` giữ Err và chỉ gọi tiếp ở Ok.

Test luật không thay thế test nghiệp vụ; nó bổ sung một dạng bằng chứng khác.

## 40. Property-based testing: sinh dữ liệu theo tập giá trị

Nếu coi kiểu như tập, ta có thể thiết kế generator theo hai nhóm.

**Generator cho giá trị hợp lệ:**

```text
Quantity:
  1
  2
  100
  999
  1000

PriceCents:
  0
  1
  2500
  Long.MAX_VALUE
```

**Generator cho dữ liệu thô ngoài miền:**

```text
null
""
"  "
"abc"
"1.5"
"0"
"-1"
"1001"
"99999999999999999999999"
" 3 "
```

### 40.1. Partition đầu vào giúp tìm lỗi hiệu quả

Đừng chỉ sinh random số giữa 1 và 1000. Test cần những phân hoạch có ý nghĩa:

- Hợp lệ rõ ràng ở giữa miền.
- Giá trị sát biên dưới và biên trên.
- Sai một đơn vị ngoài miền.
- Text rỗng và blank.
- Chữ không phải số.
- Số lớn hơn phạm vi parser.
- Tràn số khi nhân.
- Giá 0 hợp lệ.
- Locale/Unicode policy nếu sản phẩm hỗ trợ dữ liệu đa ngôn ngữ.

### 40.2. Shrinking phản ví dụ

Một property-based framework có thể thu nhỏ một input dài gây lỗi về dạng `"0"`, `"-1"` hoặc một cặp số tràn nhỏ nhất theo cách generator định nghĩa. Bằng chứng dễ hiểu hơn nhiều so với chỉ ghi “100.000 test pass”.

## 41. Một ví dụ kiểm luật bằng phân hoạch tập giá trị

Đối với một hàm parse:

```text
parseQuantity : String → Result<Quantity,Error>
```

ta có thể chia các chuỗi thành các nhóm:

```text
S_missing:
    null, blank

S_invalid:
    không biểu diễn được int theo quy tắc

S_out_of_range:
    số nguyên biểu diễn được nhưng ngoài 1..1000

S_valid:
    biểu diễn được số trong 1..1000
```

Theo chính sách demo, mỗi input thông thường thuộc **một nhóm** và có một outcome mong đợi. Lưu ý, **null không là String instance**, nhưng vẫn có thể đi vào tham số reference Java; ta đưa nó vào tập input runtime được kiểm soát ở boundary.

### 41.1. Không đưa mọi trường hợp vào cùng một case

Nếu cả `"abc"`, `"0"` và `null` đều trả `Optional.empty()`, test chỉ phân biệt Success/Failure chứ không kiểm tra được **mã lỗi**. Khi hợp đồng cần thông tin lỗi, kiểu Result giúp biểu diễn các nhóm cụ thể hơn.

### 41.2. Kiểm tính bao phủ và không chồng lấn

Một validation đúng nên định nghĩa điều kiện theo thứ tự rõ:

1. Null/blank → missing.
2. Parse lỗi → invalid integer.
3. Đã parse nhưng ngoài miền → out of range.
4. Còn lại → Quantity hợp lệ.

Nhờ thứ tự này, một chuỗi blank không bị tùy tiện ghi là “invalid integer” trong implementation hiện tại.

## 42. Kiểu và phép biến đổi trong Functor: giữ ngữ cảnh

Hàm:

```text
f : A → B
```

có thể được áp dụng cho một giá trị **bên trong ngữ cảnh**:

```text
map(f) : Optional<A> → Optional<B>
```

Ví dụ:

```java
Optional<String> maybeName =
    Optional.of(" Lan ");

Optional<Integer> length =
    maybeName.map(String::strip)
        .map(String::length);
```

Nếu Optional empty, mapper không được gọi để tạo B. Đây là ngữ nghĩa của Optional.

### 42.1. Hai luật Functor

**Identity**

```text
fa.map(id) = fa
```

**Composition**

```text
fa.map(f).map(g)
    =
fa.map(f.andThen(g))
```

với hàm thích hợp, thuần, không null nếu muốn suy luận ngoại diên.

### 42.2. Vì sao không dùng `map` để biến lỗi thành thành công?

Với Result, `map` trên `Err` giữ Err. Muốn xử lý phục hồi lỗi phải dùng một operation có hợp đồng riêng như `recover`/`orElse`, không dùng `map` rồi mong callback chạy trên error branch.

## 43. Monad và phép nối các biến đổi có thể thất bại

Khi:

```text
parse : String → Result<Quantity,Error>
total : Quantity → Result<TotalCents,Error>
```

hàm `String → Result<TotalCents,Error>` được tạo bằng **flatMap**.

```java
return parseQuantity(raw)
    .flatMap(quantity ->
        lineTotal(price, quantity)
    );
```

Không phải:

```java
parseQuantity(raw)
    .map(quantity ->
        lineTotal(price, quantity)
    );
```

vì cách thứ hai có kiểu:

```text
Result<Result<TotalCents,Error>,Error>
```

nếu type parameters được suy ra đúng.

### 43.1. Luật Monad hỗ trợ refactor

Nếu `f` và `g` là những phép biến đổi trả cùng context Result và error type phù hợp, luật associativity của `flatMap` giúp ta nhóm chuỗi tính mà không đổi giá trị khi tiền điều kiện được thỏa.

### 43.2. Không đánh đồng Monad fail-fast với Applicative tích lũy lỗi

`Result.flatMap` trong demo **dừng ở lỗi đầu tiên**. Nếu kiểm email, tên và mật khẩu độc lập và muốn thu thập **mọi lỗi** trong một lượt, cần một mô hình Validation/Applicative có phép gộp lỗi. Đây là một **hợp đồng khác**, không thể đạt bằng cách đổi tên `flatMap`.

## 44. “Hàm thuần” và “dữ liệu bất biến” bổ trợ nhưng không đồng nhất

Với:

```java
record Counter(int value) {}

static Counter increment(Counter counter) {
    return new Counter(
        Math.addExact(counter.value(), 1)
    );
}
```

`Counter` là một value object bất biến theo nội dung; `increment` không sửa Counter cũ. Đây là một mô hình phù hợp để suy luận:

```text
Counter(3) → Counter(4)
```

Nhưng `increment` vẫn có thể ném `ArithmeticException` ở `Integer.MAX_VALUE`. Nếu muốn hàm toàn phần trên tất cả Counter, cần:

- Chọn kiểu kết quả rộng hơn.
- Chọn policy saturating/wraparound có chủ đích.
- Trả `Result<Counter,Overflow>`.
- Hoặc thu hẹp miền đầu vào.

### 44.1. Một hàm trên dữ liệu bất biến vẫn có thể không thuần

```java
static long nextVersion(Counter counter) {
    return System.currentTimeMillis();
}
```

Đầu vào bất biến nhưng kết quả phụ thuộc clock. Thực hành “kiểu như tập giá trị” không được tự động suy ra mọi function of record là pure.

### 44.2. Ngược lại, có mutation cục bộ mà API vẫn thuần

```java
static long sumQuantities(
    List<Quantity> quantities
) {
    long total = 0L;

    for (Quantity quantity : quantities) {
        total = Math.addExact(
            total, quantity.value()
        );
    }

    return total;
}
```

Biến `total` được gán lại trong phạm vi cục bộ, không thoát ra ngoài. Với input ổn định và miền không lỗi, hàm không tạo side effect bên ngoài. FP không đồng nghĩa cấm mọi biến cục bộ mutable.

## 45. Kiểu dữ liệu và đánh đổi hiệu năng

Tạo record cho mỗi đơn vị có thể gây allocation/boxing và áp lực GC. Các trade-off thường gặp:

| Lựa chọn | Điểm mạnh | Đánh đổi |
| --- | --- | --- |
| `int`/`long` primitive | Gọn và nhanh | Ít ý nghĩa miền |
| `record Quantity(int)` | Invariant và tên miền rõ | Wrapper/đối tượng |
| `OptionalInt` | Không boxing Integer cho thiếu int | Không mang lý do lỗi |
| `Optional<Quantity>` | Dễ compose với object | Có thể allocation, không mang lỗi |
| `Result<Quantity,Error>` | Outcome có kiểu, mã lỗi rõ | Thêm nhiều object/nhánh |
| `sealed` + records | Mô hình nhiều case rõ | Thêm case/type cần bảo trì |
| `BigInteger` | Số nguyên chính xác lớn | Allocation/CPU cao hơn primitive |
| `List.copyOf` | Snapshot cấu trúc | Có thể copy O(n) |

### 45.1. Tính đúng trước, benchmark sau

Nếu domain yêu cầu phát hiện overflow, không thay `Math.multiplyExact` bằng `*` wraparound chỉ để tiết kiệm CPU mà không đổi đặc tả. Với workload lớn, đo benchmark đại diện và cân nhắc thiết kế value wrappers, batch processing, primitive collections hoặc representations phù hợp.

### 45.2. Không suy ra chắc chắn chi phí object ở mọi JVM

JIT có thể inline và loại một số allocation trong những tình huống cụ thể. Tương tự, nhiều wrapper trong heap không tự nói lên latency thực tế. Dùng profiler/JMH nếu performance là yêu cầu.

## 46. Khả năng đọc: khi nào thêm một kiểu riêng là quá nhiều?

Một thiết kế cực đoan:

```text
UserNameInput
UserNameTrimmed
UserNameNormalized
UserNameValidated
UserNameStored
UserNameDisplayed
...
```

có thể tạo hàng loạt kiểu gần như chỉ đổi tên, làm API phức tạp. Nên đặt câu hỏi:

1. Kiểu mới có **invariant** hoặc **mức độ tin cậy** mới không?
2. Có ngăn một lỗi truyền nhầm đã xảy ra hoặc rất dễ xảy ra không?
3. Có được dùng ở nhiều nơi không?
4. Constructor có thể bảo đảm invariant rõ không?
5. Có cần phân biệt error policy cho stage không?
6. Giá trị có đi qua public API cần tài liệu/ổn định lâu dài không?

Nếu chỉ là một bước format nhỏ trong method cục bộ, một `Function<String,String>` có tên rõ có thể đủ.

### 46.1. Kiểu không thay thế ngôn ngữ nghiệp vụ

`record Id(String value)` ít rõ hơn `record ProductId(String value)` khi có UserId và OrderId. Đặt tên theo miền để người đọc hiểu **tập giá trị biểu diễn cái gì**, không chỉ kiểu bọc primitive.

## 47. Một ví dụ thiết kế sai: nhiều flag thay cho sum type

```java
record ApiResponse(
    boolean success,
    String payload,
    String errorCode
) {}
```

Kiểu này cho phép:

- `success=true`, nhưng `payload=null`.
- `success=false`, nhưng `errorCode=null`.
- `success=true`, đồng thời `errorCode` có giá trị.
- `success=false`, đồng thời `payload` có giá trị.

Nếu nghiệp vụ chỉ có **thành công mang payload** hoặc **thất bại mang error**, mô hình đúng hơn:

```java
sealed interface ApiResponse
    permits ApiSuccess, ApiFailure {}

record ApiSuccess(String payload)
    implements ApiResponse {}

record ApiFailure(String code)
    implements ApiResponse {}
```

Thêm constructor checks để payload/code không null, không blank nếu contract yêu cầu.

### 47.1. Một trường optional chưa chắc sai

Có những trường hợp thật sự có thể có hoặc không, ví dụ nickname. `Optional<String>` ở boundary hoặc field tùy chính sách có thể phù hợp. Điều cần tránh là **nhiều trường tùy chọn có ràng buộc liên đới phức tạp** mà model không thể hiện.

## 48. Một ví dụ thiết kế sai khác: kiểu quá rộng cho trạng thái chuyển tiếp

Giả sử API nhận:

```java
static void ship(Order order) {
    if (!order.isPaid()) {
        throw new IllegalStateException(
            "not paid"
        );
    }
}
```

Nếu việc gửi hàng chỉ hợp lệ với đơn **đã thanh toán**, ta có thể cân nhắc:

```text
UnpaidOrder
    │ pay
    ▼
PaidOrder
    │ ship
    ▼
ShippedOrder
```

Khi:

```java
static ShippedOrder ship(PaidOrder order)
```

compiler ngăn caller truyền `UnpaidOrder` trực tiếp.

### 48.1. Nhưng ngoại giới vẫn thay đổi

Thanh toán có thể bị hoàn tiền, chargeback hoặc đổi trạng thái ở hệ thống ngoài. Một `PaidOrder` snapshot không bảo đảm tài khoản thật đang ở trạng thái mới nhất. Tại imperative shell vẫn cần consistency check, transaction và chính sách idempotency.

## 49. Kiểu dữ liệu là một hợp đồng giữa nhiều tầng

Một ứng dụng thường có:

```text
HTTP JSON / Database / CLI
          │
          ▼
      Raw values
          │ parse / validate
          ▼
    Domain values
          │ pure transforms
          ▼
  Result / domain events
          │
          ▼
Persistence / UI / messaging
```

Ở **biên**, dữ liệu đáng ngờ có thể null, sai format hoặc thiếu trường. Ở **core**, ta làm việc với các kiểu miền có invariant.

### 49.1. Không tái sử dụng entity database làm mọi kiểu

Một entity ORM có setter, lazy loading và lifecycle DB thường không phù hợp để xem như immutable value object. Projection sang record value ở boundary giúp giải phóng phép tính khỏi trạng thái ngoài và làm rõ hợp đồng.

### 49.2. Không nhầm contract miền với serialization schema

Một record Java có invariant không tự bảo đảm mọi payload HTTP được reject đúng cách hoặc lỗi được trả status code chính xác. Adapter parse JSON, mapping enum/versioning và thông báo lỗi là một tầng khác phải kiểm thử.

## 50. Checklist đánh giá phép biến đổi dựa vào kiểu

Trước khi viết hoặc refactor một hàm, hãy trả lời:

| Câu hỏi | Bằng chứng mong muốn |
| --- | --- |
| Miền đầu vào là gì? | Mô tả tập các giá trị hợp lệ |
| Đối miền đầu ra là gì? | Kiểu và điều kiện kết quả |
| Input nào không hợp lệ? | Boundary validation/constructor |
| Có thể null không? | Hợp đồng rõ, check tại biên |
| Hàm toàn phần trên miền chưa? | Mọi input hợp lệ cho outcome đã công bố |
| Có overflow/precision không? | Chính sách số học rõ |
| Khi thất bại thì thế nào? | `Result`, `Optional` hay exception có nghĩa |
| Có nhầm product và sum? | Chỉ biểu diễn các case hợp lệ |
| Có aliasing không? | Snapshot/ownership |
| Hàm thuần không? | Không phụ thuộc I/O, mutable global |
| Có hợp thành đúng kiểu không? | Không cần unchecked casts |
| Có case mới làm vỡ consumer không? | Kế hoạch versioning/exhaustiveness |
| Có test biên và trạng thái sai? | Test null, blank, range, overflow |
| Có test luật không? | Identity, composition, Result laws |
| Tên kiểu có phản ánh nghiệp vụ? | Phân biệt ID/đơn vị/pha |
| Chi phí có chấp nhận được? | Benchmark khi cần |

### 50.1. Định nghĩa “đúng” phải xuất phát từ yêu cầu

Một API chấp nhận `Quantity(0)` không nhất thiết sai; nó sai **trong đặc tả demo này**, nơi Quantity được định nghĩa 1..1000. Nếu nghiệp vụ cho phép giỏ hàng rỗng, có thể cần `NonNegativeQuantity` hoặc một kiểu riêng cho số lượng khả dụng.

Không có tập giá trị “đúng” ngoài bối cảnh: **miền nghiệp vụ chọn invariant; kiểu giúp thực thi invariant đó**.

## 51. Bài tập thực hành từng bước

### Bài 1 — Tập giá trị của Boolean và enum

Viết tập giá trị của `boolean` và một enum ba hằng. Đếm cardinality không xét null; sau đó giải thích tại sao biến reference Java vẫn có thể null.

### Bài 2 — Kiểu và miền nghiệp vụ

Cho `int` đại diện số lượng người tham gia từ 1 đến 100. Viết tập giá trị hợp lệ và record `ParticipantCount` kiểm invariant.

### Bài 3 — Kiểu tích

Thiết kế `record Point2D(int x,int y)`. Nếu mỗi tọa độ bị giới hạn vào 0..9, có bao nhiêu cặp giá trị hợp lệ?

### Bài 4 — Ba Boolean

Một trạng thái có `draft`, `published`, `archived`. Đếm 8 tổ hợp, xác định các trạng thái nghiệp vụ hợp lệ rồi thay bằng enum hoặc sealed hierarchy.

### Bài 5 — Sum type có payload

Mô hình hóa `PaymentMethod = Card(token) | Bank(account) | Cash`. Thêm constructor check cho dữ liệu có ý nghĩa, và test từng nhánh.

### Bài 6 — Nullable fields

Một record chứa `cardToken` và `bankAccount` cùng nullable. Liệt kê các trạng thái sai và so với sum type có hai nhánh.

### Bài 7 — Hàm toàn phần/từng phần

Cho phép chia `a/b`. Phân tích miền của mẫu số, lỗi chia zero, và viết phiên bản `OptionalInt`.

### Bài 8 — Result có typed error

Viết `Result<ParsedPort,PortError>` để parse chuỗi port nằm trong 1..65535. Phân biệt Missing, InvalidNumber, OutOfRange.

### Bài 9 — Invariant bị phá qua phép cộng

Tạo `Quantity` giới hạn 1..1000. Tính 900+200, giải thích vì sao `Quantity×Quantity→Quantity` không toàn phần.

### Bài 10 — Đổi codomain hợp lý

Sửa phép cộng ở bài 9 thành `Result<Quantity,OverflowError>` hoặc `TotalUnits`. So rõ hai hợp đồng.

### Bài 11 — Wrapper đơn vị

Tạo `Meters` và `Seconds` đều chứa long. Viết hàm nhận đúng `Meters` và `Seconds` để tính vận tốc có chính sách chia zero rõ.

### Bài 12 — Optional và Result

Cài đặt hàm tìm user bằng ID trả `Optional<User>`, và hàm parse ID trả `Result<UserId,ParseError>`. Giải thích vì sao hai nhánh thất bại khác ý nghĩa.

### Bài 13 — Record và aliasing

Tạo record chứa `List<Line>`, chứng minh danh sách nguồn sửa làm nội dung đổi. Sửa bằng `List.copyOf` và immutable Line.

### Bài 14 — Generic invariance

Giải thích vì sao `List<Integer>` không gán cho `List<Number>`. Viết một hàm đọc `List<? extends Number>` và một hàm ghi vào `List<? super Integer>`.

### Bài 15 — Raw type bypass

Dùng một List raw trong môi trường thực hành để quan sát nguy cơ heap pollution/`ClassCastException`. Không áp dụng unchecked operations vào production.

### Bài 16 — Hợp thành Function

Viết `String→QuantityText→Quantity` với những kiểu domain rõ. Phân biệt bước có thể lỗi và bước không lỗi.

### Bài 17 — Java 17 Result

Sao chép chương trình `TypedValueContractDemo` vào dự án thực hành. Test kết quả `quote(" 3 ", PriceCents(2500))` là `Ok(7500)`.

### Bài 18 — Overflow

Dùng `PriceCents(Long.MAX_VALUE)`, `Quantity(2)`. Test `MULTIPLICATION_OVERFLOW`, không chấp nhận wraparound.

### Bài 19 — Null policy

Test `parseQuantity(null)`, `parseQuantity("")` và `new PriceCents(-1)`. Chỉ ra sự khác nhau giữa lỗi từ input thô và constructor invariant.

### Bài 20 — map và flatMap

Viết hai chuỗi từ `parseQuantity` tới `lineTotal` bằng `map` và `flatMap`. So kiểu kết quả và giải thích vì sao cần flatten.

### Bài 21 — Luật Functor

Test `Result.map(identity)` trên Ok và Err, rồi kiểm tra composition với hai mapper thuần.

### Bài 22 — Luật Monad

Test left identity, right identity và associativity của `flatMap` trên cả Ok và Err, dùng các hàm luôn trả Result không null.

### Bài 23 — Kiểm thử dữ liệu biên

Tạo property test cho Quantity với 1, 1000, 0, 1001, -1, String không parse được và chuỗi có whitespace.

### Bài 24 — Thiết kế typestate

Mô hình hóa `DraftOrder`, `ConfirmedOrder` và `ShippedOrder`. Viết các hàm chỉ nhận kiểu hợp lệ cho từng pha; so với một record có nhiều cờ.

### Bài 25 — Review một API thực tế

Chọn một method có ba tham số primitive cùng kiểu. Đánh giá nguy cơ truyền nhầm, trạng thái sai, sentinel/null, lỗi runtime. Đề xuất kiểu miền, Result hoặc lựa chọn đơn giản hơn với lý do.

## 52. Câu hỏi tự đánh giá

1. “Kiểu dữ liệu như tập giá trị” là một mô hình tư duy gì?
2. Tập các giá trị `boolean` trong Java gồm gì?
3. `byte` có bao nhiêu giá trị?
4. `int` có bao nhiêu biểu diễn bit và giới hạn là gì?
5. Phân biệt tập biểu diễn được và miền hợp lệ của ứng dụng?
6. Vì sao `int` trần chưa đủ cho số lượng 1..1000?
7. Hàm `f : A→B` nói gì về domain và codomain?
8. Image/range khác codomain như thế nào?
9. Hàm toàn phần khác hàm từng phần như thế nào?
10. Vì sao `parseInt` không toàn phần trên mọi String?
11. Hàm không kết thúc có thể được coi là toàn phần theo nghĩa toán học không?
12. Ba cách biểu diễn lỗi dự kiến ở boundary là gì?
13. Product type có ý nghĩa “và” hay “hoặc”?
14. Cardinality của `A×B` với các tập hữu hạn là gì?
15. Sum type có ý nghĩa “và” hay “hoặc”?
16. Cardinality của `A+B` với hai tập rời nhau là gì?
17. Khi nào nhiều cờ Boolean gây trạng thái không hợp lệ?
18. `sealed interface` hỗ trợ mô hình sum type thế nào?
19. `record` có thể mô hình product type thế nào?
20. Java record có deep immutable tự động không?
21. Null tạo ra giới hạn nào cho mô hình reference type?
22. `Optional<T>` có mấy loại outcome và chứa lỗi nguyên nhân không?
23. `Optional.ofNullable(null)` trả gì?
24. Có thể có biến `Optional<T>` bằng null không?
25. `Result<T,E>` khác Optional như thế nào?
26. `Ok` và `Err` là product, sum hay cả hai theo tầng?
27. Khi nào dùng Unit thay vì null như kết quả thành công?
28. Tại sao `void` không hoàn toàn giống Unit type?
29. Empty type khác null như thế nào?
30. Typestate giúp chặn thao tác sai pha ra sao?
31. Vì sao constructor invariant không chứng minh mọi phép tính luôn hợp lệ?
32. `Math.multiplyExact` xử lý overflow ra sao?
33. Vì sao PriceCents và Quantity nên là hai kiểu riêng?
34. Vì sao List.copyOf không đóng băng mutable elements?
35. Alias mutable có thể ảnh hưởng pure function thế nào?
36. Java generics có invariant không?
37. Tại sao `List<Integer>` không tự thành `List<Number>`?
38. `? extends Number` thích hợp với producer hay consumer?
39. `? super Integer` thích hợp khi nào?
40. Vì sao `Function<? super A,? extends B>` thể hiện variance theo input/output?
41. Loại lỗi nào được phân biệt trong case study parse quantity?
42. `"0"` và `"abc"` nhận hai lỗi gì?
43. Chương trình demo xử lý overflow như thế nào?
44. `Result.map` khác `Result.flatMap` như thế nào?
45. Tại sao `map` khi callback trả Result có thể tạo Result lồng?
46. Functor identity và composition phát biểu thế nào?
47. Monad associativity của flatMap có ý nghĩa gì?
48. Vì sao luật Monad không thay test invariant nghiệp vụ?
49. Vì sao type checking Java không tự đảm bảo tính thuần?
50. Vì sao các giá trị record immutable vẫn có thể được tính bằng hàm đọc clock không thuần?
51. Mô hình functional core/imperative shell đưa validation vào đâu?
52. Một immutable snapshot có bảo đảm DB luôn mới nhất không?
53. Khi nào kiểu riêng là hữu ích và khi nào nó chỉ thêm complexity?
54. Vì sao unit tests cần kiểm cả output và lỗi?
55. Điều gì quan trọng hơn một “kiểu đẹp” khi thiết kế hợp đồng phép biến đổi?

## 53. Bản đồ liên hệ với các khái niệm FP khác

```text
TYPE AS VALUE SET
        │
        ├── Product / Sum types
        │         │
        │         ├── record / sealed
        │         └── algebraic data types
        │
        ├── Domain / Codomain
        │         │
        │         ├── Function composition
        │         └── Higher-order functions
        │
        ├── Optional / Result
        │         │
        │         ├── Functor: map
        │         ├── Monad: flatMap
        │         └── Applicative: independent validation
        │
        ├── Constructor invariants
        │         │
        │         ├── Immutability
        │         └── Fewer invalid states
        │
        └── Runtime reality
                  │
                  ├── null / exceptions
                  ├── overflow / precision
                  ├── aliasing / concurrency
                  └── side effects / I/O
```

Một kiểu tốt giúp **định nghĩa giá trị nào được phép xuất hiện**. Một phép biến đổi tốt giúp **định nghĩa giá trị hợp lệ được chuyển sang giá trị nào**, trường hợp nào trả lỗi, và có tác dụng phụ gì không.

Chúng kết hợp thành một phong cách thiết kế: **đưa dữ liệu từ biểu diễn thô vào kiểu miền đáng tin, tính toán trên các giá trị ổn định, rồi xử lý I/O tại ranh giới**.

## 54. Tổng kết: từ tên kiểu đến cam kết của phép biến đổi

Tư duy “kiểu dữ liệu như tập giá trị” không chỉ để đếm trạng thái. Nó đưa ra một quy trình thiết kế hữu ích:

```text
1. Xác định tập dữ liệu có ý nghĩa nghiệp vụ.
                   │
                   ▼
2. Chọn product/sum/wrapper type phù hợp.
                   │
                   ▼
3. Bảo vệ invariant khi xây dựng giá trị.
                   │
                   ▼
4. Viết chữ ký hàm với domain/codomain rõ.
                   │
                   ▼
5. Mô hình lỗi dự kiến bằng Optional/Result
   hoặc exception theo chính sách.
                   │
                   ▼
6. Đảm bảo hàm giữ invariant và tính thuần
   trong phạm vi core.
                   │
                   ▼
7. Test các phân hoạch hợp lệ/không hợp lệ,
   overflow, null, luật map/flatMap.
```

Những điều cần ghi nhớ:

- **Kiểu tĩnh** giúp compiler kiểm tra một phần hợp đồng, nhưng không hoàn toàn đồng nghĩa với **tập giá trị nghiệp vụ hợp lệ**.
- **Product type** diễn đạt “cùng có”; **sum type** diễn đạt “một trong những trường hợp”.
- **Record** và **sealed interface** là những công cụ Java 17 hữu ích để diễn đạt kiểu tích/tổng, nhưng `null`, aliasing và invariant vẫn cần được xử lý.
- **Optional** hợp cho có/không; **Result** hợp cho thành công/lỗi có ý nghĩa; không thay một loại bằng loại kia nếu cần giữ nguyên thông tin lỗi.
- **Hàm toàn phần trên miền** đòi xác định điều kiện input và outcome phù hợp; type signature Java đơn lẻ không chứng minh được termination, purity hay mọi trường hợp runtime.
- **Hợp thành hàm** cần đầu ra/đầu vào khớp kiểu; các biến đổi có ngữ cảnh lỗi dùng `map`/`flatMap` theo hợp đồng.
- **Invariant có thể bị phá bởi phép tính tiếp theo**, chẳng hạn cộng số lượng vượt miền hoặc nhân tiền overflow. Kiểu kết quả phải phản ánh khả năng đó.
- **Tính thuần và tính bất biến** được hỗ trợ bởi data modeling nhưng cần kỷ luật hiệu ứng, ownership và kiểm thử.

**Câu hỏi cuối cùng trước khi chấp nhận một chữ ký hàm:** “Mọi giá trị mà kiểu đầu vào cho phép có thực sự thuộc miền phép biến đổi không; nếu không, dữ liệu sai được chặn ở đâu, và đầu ra/lỗi nào thể hiện đúng hợp đồng?” Khi câu trả lời được biểu đạt bằng kiểu, invariant và test có bằng chứng, code sẽ dễ hiểu, dễ hợp thành và ít phải xử lý trạng thái sai hơn.
