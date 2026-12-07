# Tính trong suốt tham chiếu (referential transparency) và phép thay thế biểu thức

Trong lập trình hàm, một trong những cách kiểm tra tư duy quan trọng nhất là tự hỏi:

> **Tôi có thể thay một biểu thức bằng giá trị mà nó biểu thị, hoặc ngược lại, mà không làm thay đổi hành vi có thể quan sát của chương trình không?**

Nếu có, trong ngữ cảnh và theo tiêu chí quan sát đã xác định, biểu thức mang tính **trong suốt tham chiếu** (*referential transparency*, viết tắt **RT**). Tính chất này là nền tảng của **suy luận bằng phép thế** (*substitution*), **suy luận đẳng thức** (*equational reasoning*), hợp thành hàm, chia nhỏ bài toán, tái cấu trúc mã, ghi nhớ kết quả và nhiều phép tối ưu hóa.

Ví dụ với một hàm không gây tác dụng phụ:

```java
static int square(int x) {
    return x * x;
}

int total = square(3) + square(3);
```

Vì `square(3)` luôn biểu thị giá trị `9` với các giả định đã nêu, ta có thể suy luận:

```text
square(3) + square(3)
    = 9 + square(3)
    = 9 + 9
    = 18
```

Điểm mấu chốt không phải một câu thần chú “hàm thuần luôn nhanh hơn”, mà là **mỗi bước biến đổi vẫn giữ nguyên ý nghĩa quan sát được**.

Ngược lại:

```java
static int next() {
    return ++counter; // counter: trạng thái dùng chung, ví dụ minh họa.
}
```

Với `counter` ban đầu bằng `0`, biểu thức `next() + next()` có thể tăng biến hai lần rồi cho `3` nếu thực thi tuần tự (`1 + 2`). Không thể thay cả hai lời gọi bằng cùng một số `1` mà giữ hành vi. Đó là một ví dụ điển hình về **phụ thuộc trạng thái và tác dụng phụ phá phép thế**.

Bài thuộc chương **Tính thuần khiết** của module **FUNCTIONAL_PROGRAMMING**. Nội dung dùng Java 8+ làm ngôn ngữ ví dụ chủ đạo, đồng thời trình bày mô hình chung đủ dùng cho các ngôn ngữ hàm: **pure function, dữ liệu bất biến, higher-order function, composition, lazy evaluation, recursion, Functor/Monad** và đặc biệt là **cách suy luận về tác dụng phụ**.

**Phạm vi và lưu ý:** nhiều định nghĩa RT được phát biểu trong một mô hình ngôn ngữ thuần, nơi giá trị và hành vi quan sát được được định nghĩa rõ. Java có exception, identity tham chiếu, số thực, luồng và tài nguyên; vì thế một biến đổi đẳng thức đúng trong toán học **chưa đủ** để kết luận luôn hợp lệ trong mọi ngữ cảnh Java. Bài sẽ liên tục nêu giả định để tránh đánh đồng tính đúng toán học với tính tương đương của chương trình thực.

## Mục tiêu học tập

Sau bài, người học có thể:

1. Diễn giải **referential transparency** bằng phép thế một biểu thức với giá trị/kết quả tương đương trong các ngữ cảnh phù hợp.
2. Phân biệt **pure function**, **determinism**, **immutability**, **absence of visible side effects** và **RT**.
3. Áp dụng **equational reasoning** để chứng minh/tái cấu trúc một phép tính không phải chạy chương trình ở mọi bước.
4. Chỉ ra nguyên nhân khiến phép thế sai: mutable state, I/O, thời gian, ngẫu nhiên, reference identity, exception, đánh giá lại.
5. Phân biệt việc **thay bằng giá trị** với việc **lặp lại đánh giá** một biểu thức, nhất là với lazy/eager evaluation.
6. Hiểu rằng **tương đương quan sát được** khác với `==` trên tham chiếu hoặc chỉ so nội dung một phần kết quả.
7. Giải thích điều kiện an toàn của **common-subexpression elimination**, memoization, caching và parallelism.
8. Thiết kế API đưa hiệu ứng ra ranh giới bằng **truyền dữ liệu đầu vào tường minh**, value object bất biến và các kiểu kết quả.
9. Kiểm thử tính thuần/RT bằng trường hợp lặp lại, input snapshot, bài kiểm tra luật và kiểm tra không mutate.
10. Nhận diện các giới hạn thực tế của thay thế biểu thức trong Java như overflow, floating-point, `null`, object identity, exception và concurrency.

## 1. Định nghĩa cốt lõi: thay thế mà không đổi ý nghĩa

Một cách phát biểu thường dùng:

> Một biểu thức là **referentially transparent** nếu có thể thay nó bằng giá trị mà nó biểu thị mà **không làm thay đổi hành vi có thể quan sát** của chương trình.

Ở dạng ký hiệu, nếu biểu thức `e` cho giá trị `v` trong miền được xét, thì:

\[
e \simeq v
\]

và trong những **ngữ cảnh hợp lệ** `C[ ]` có thể chứa biểu thức ấy:

\[
C[e] \simeq C[v]
\]

Dấu `\simeq` biểu thị **tương đương về quan sát**, không nhất thiết là hai object có cùng identity bộ nhớ.

Ví dụ:

```java
static int add(int a, int b) {
    return a + b;
}

int price = add(40, 2);
```

Nếu miền phép cộng đã hợp lệ và không có hiệu ứng ngoài:

```text
add(40, 2)   ≃ 42

2 * add(40, 2)  ≃ 2 * 42
```

**Điều kiện quan trọng:** ý nghĩa của `e`, `v` và `C` phải được đánh giá trong **cùng mô hình ngôn ngữ và cùng điều kiện đầu vào**. Nếu thay đổi thứ tự gây exception mới, thay đổi lượng I/O hoặc thay đổi identity quan sát được, không thể gọi là tương đương.

### Đừng nhầm referential transparency với “tham chiếu trong Java”

Từ *referential* trong thuật ngữ RT **không có nghĩa** “đang nói về con trỏ hoặc tham chiếu object”. Nó nói tới việc **một biểu thức có thể được thay thế bởi ý nghĩa của nó**. Trong Java, ngược lại, `==` trên object reference là phép kiểm tra identity, không phải tiêu chuẩn RT tổng quát.

## 2. Vì sao RT quan trọng hơn một mẹo viết mã?

Nếu phép tính có thể được thay bằng kết quả, ta có thể:

- **Suy luận cục bộ:** hiểu `calculateSubtotal(input)` bằng input và quy tắc mà không dựng database.
- **Hợp thành:** đặt một phép tính vào bên trong phép tính khác.
- **Tái cấu trúc:** tách một biểu thức thành hàm nhỏ hoặc inline lại khi giữ nguyên ngữ nghĩa.
- **Ghi nhớ:** tính một lần rồi dùng lại kết quả khi miền và chính sách phù hợp.
- **Tối ưu hóa:** thay thế biểu thức chung, chia bước tính, song song hóa độc lập trong giới hạn hợp lệ.
- **Kiểm thử:** dùng bảng `input → output`, kiểm tra luật và so các cách biến đổi cùng một dữ liệu.
- **Giải thích:** chứng minh công thức/tính chất mà không phải mô phỏng mọi lệnh và mọi biến mutable.

RT **không tự chứng minh** rằng phép tính đúng yêu cầu nghiệp vụ. Một hàm thuần vẫn có thể tính sai:

```java
static long discount(long cents) {
    return cents * 2; // Thuần nhưng có thể sai chính sách.
}
```

Tính thuần giúp **lỗi tính toán được cô lập và tái lập**, chứ không thay thế đặc tả và test nghiệp vụ.

## 3. Hai ví dụ đối chiếu: hàm thuần và hàm có trạng thái

Ví dụ thuần trên miền số phù hợp:

```java
static int triple(int n) {
    return n * 3;
}

int a = triple(5); // 15
int b = triple(5); // 15
```

Có thể hiểu cả hai lời gọi bằng cùng kết quả `15`, vì hàm chỉ sử dụng `n`.

Ví dụ có trạng thái:

```java
final class TicketGenerator {
    private int current = 0;

    int next() {
        current++;
        return current;
    }
}

TicketGenerator generator = new TicketGenerator();

int a = generator.next(); // 1
int b = generator.next(); // 2
```

Cùng cú pháp lời gọi, nhưng output phụ thuộc **lịch sử đã gọi**. Ngoài trả số, `next()` còn sửa field `current`.

| Đặc tính | `triple(5)` | `generator.next()` |
| --- | --- | --- |
| Kết quả phụ thuộc đối số tường minh? | Có | Không đủ |
| Gọi hai lần có luôn cùng kết quả? | Có, cùng miền | Không |
| Sửa trạng thái bên ngoài phép tính? | Không | Có |
| Có thể thay mọi lời gọi bằng cùng một giá trị? | Có trong ngữ cảnh phù hợp | Không |
| Dễ cache không đổi ngữ nghĩa? | Thường có | Không, nếu yêu cầu ID tăng |

Nếu muốn một **phép chuyển trạng thái tường minh**, ta có thể biến lịch sử thành đầu vào:

```java
static int nextValue(int current) {
    return current + 1;
}

int first = nextValue(0);  // 1
int second = nextValue(1); // 2
```

Phép `nextValue` mang tính hàm, nhưng **ai lưu và cập nhật state thực tế** vẫn là một trách nhiệm riêng tại ranh giới hệ thống.

## 4. RT và hàm thuần liên quan thế nào?

Một *pure function* thường được mô tả bằng hai tính chất:

1. **Kết quả được quyết định bởi các đầu vào tường minh**, với các giả định môi trường/miền đã cố định; không có phụ thuộc ẩn vào trạng thái mutable, thời gian, random, I/O.
2. **Không gây side effect quan sát được** như sửa dữ liệu bên ngoài, in thông tin, ghi file, gửi mạng, cập nhật database.

Khi những điều kiện này được đáp ứng trong mô hình phép tính nhất quán, **lời gọi hàm có thể được suy luận bằng phép thế** và là một nguồn quan trọng của RT.

Đừng đảo ngược thành luật cú pháp:

- `static` không bảo đảm thuần.
- `final` không bảo đảm object bất biến sâu.
- `record` không tự làm mọi phần tử lồng bất biến.
- Lambda/`Function<T,R>` không tự bảo đảm callback thuần.
- Một instance method trên value object bất biến vẫn có thể thuần.
- Một hàm thuần có thể ném lỗi cho đầu vào không hợp lệ; cần phát biểu **miền mà phép thế đang xét**.

Ví dụ một instance method có tính chất hàm:

```java
final class Money {
    private final long cents;

    Money(long cents) {
        this.cents = cents;
    }

    long cents() {
        return cents;
    }

    Money add(Money other) {
        return new Money(
            Math.addExact(cents, other.cents)
        );
    }
}
```

Khi `Money` được dùng như giá trị, `add` không sửa object gốc. Tuy nhiên khi client **quan sát reference identity** của object mới (bằng `==`), câu hỏi tương đương cần được phát biểu tinh tế hơn; bài sẽ làm rõ ở phần sau.

## 5. Determinism chưa đủ để thành thuần

Một hàm có thể luôn trả cùng một giá trị nhưng vẫn **không trong suốt tham chiếu** nếu gây tác dụng phụ:

```java
static int answer() {
    System.out.println("Đang tính câu trả lời");
    return 42;
}
```

Mọi lời gọi `answer()` trả `42`. Nhưng:

```java
int x = answer() + answer();
```

in thông báo **hai lần**. Thay hai lời gọi bằng `42 + 42` làm mất hai dòng output.

```text
Giá trị số:
  answer() + answer() = 84

Hành vi quan sát:
  Có 2 lần in console.

Thay bằng:
  42 + 42 = 84

Hành vi quan sát:
  Không in console.
```

Hai chương trình có cùng **giá trị trả về** nhưng **không tương đương về I/O**.

Vì vậy:

\[
\text{cùng kết quả số} \not\Rightarrow \text{RT}
\]

Nếu đối tượng quan sát chỉ quan tâm số mà cố ý bỏ qua console, hai chương trình có thể tương đương trong một phép quan sát hẹp. Nhưng trong thiết kế phần mềm thông thường, **log, I/O, thay đổi state và lỗi** có thể là phần của hành vi cần giữ.

## 6. Không có ghi dữ liệu vẫn có thể có phụ thuộc ẩn

Một phép tính chỉ **đọc** trạng thái ngoài có thể không ghi gì nhưng vẫn không có kết quả ổn định theo đầu vào.

### Thời gian

```java
static long nowMillis() {
    return System.currentTimeMillis();
}
```

Hai lần gọi có thể trả số khác nhau.

### Ngẫu nhiên

```java
static double sample() {
    return Math.random();
}
```

Kết quả không quyết định bởi tham số tường minh.

### Cấu hình có thể thay đổi

```java
static long calculate(long amount) {
    return amount * currentMultiplier; // field mutable ngoài hàm.
}
```

Cùng `amount`, nhưng `currentMultiplier` có thể đổi.

### Đọc trạng thái hạ tầng

```java
static long currentBalance(String accountId) {
    return database.readBalance(accountId);
}
```

Đây là pseudocode: `database` là phụ thuộc hạ tầng giả định. Balance có thể khác giữa hai lần gọi dù `accountId` giống nhau.

**Giải pháp thường dùng:** tách việc **đọc thế giới** thành một hành động có hiệu ứng, rồi đưa kết quả đã đọc vào một hàm thuần:

```java
static boolean expired(
    java.time.Instant deadline,
    java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

Caller lấy `now` bằng `Clock` hoặc một nguồn thời gian ở boundary; riêng phép quyết định `expired(deadline, now)` có thể suy luận bằng đầu vào tường minh.

## 7. Từ lịch sử thực thi sang dữ liệu đầu vào

Một chương trình mệnh lệnh có thể có state ẩn:

```java
final class Counter {
    private int value;

    int increment() {
        value++;
        return value;
    }
}
```

Muốn suy luận bằng phép thế, ta biểu diễn **trạng thái trước/sau** như dữ liệu:

```java
final class Step {
    final int output;
    final int nextState;

    Step(int output, int nextState) {
        this.output = output;
        this.nextState = nextState;
    }
}

static Step increment(int state) {
    int next = Math.addExact(state, 1);
    return new Step(next, next);
}
```

Khi đó:

```text
increment(0) -> (output = 1, state = 1)
increment(1) -> (output = 2, state = 2)
```

Hàm không tự sửa một `Counter`; state mới được **trả thành một giá trị**.

Phân biệt hai khái niệm:

- **State transition thuần:** `S -> (A, S)`, mô tả kết quả và state mới.
- **State storage có hiệu ứng:** nơi lưu state thật trong database, session hoặc đối tượng mutable có chủ sở hữu.

Đây là một bước đệm tư duy dẫn tới *State Monad*: hiệu ứng thay đổi trạng thái có thể được **mô hình hóa thành phép tính nhận và trả trạng thái**, để ta hợp thành các transition bằng luật thay vì che mọi thứ trong mutation.

## 8. Phép thế không chỉ là thay chuỗi ký tự

Trong lambda calculus và các mô hình hàm, *substitution* là một thao tác có quy tắc với **biến tự do, phạm vi và liên kết biến**. Không được thay chữ một cách máy móc làm đổi nơi một biến được liên kết.

Ví dụ toán học:

\[
(\lambda x.\ x+1)(4) \longrightarrow 4+1 \longrightarrow 5
\]

Đây là *beta reduction* — thay tham số `x` bằng đối số `4` trong thân hàm, khi phép thế hợp lệ.

Nhưng với các biến có tên trùng nhau, phải tránh **variable capture**. Xét biểu thức:

\[
(\lambda x.\ \lambda y.\ x+y)(y)
\]

Nếu thế một cách máy móc, ta có thể viết sai thành `λy. y+y`, khiến `y` vốn **tự do** trong đối số bị *lambda* bên trong **bắt giữ**.

Phép thế đúng phải đổi tên biến liên kết trước (*alpha conversion*):

\[
\lambda z.\ y+z
\]

với `z` là tên mới không gây xung đột. Hai biểu thức lambda chỉ khác tên biến liên kết có thể **alpha-equivalent**.

Trong Java, compiler đã quản lý scope và ràng buộc capture, nhưng khi tự refactor hoặc viết macro/code generation, tư duy **phép thế tránh capture** vẫn quan trọng.

## 9. Ví dụ suy luận đẳng thức từng bước

Cho một công thức tính tiền trên miền `long` hợp lệ:

```java
static long subtotal(long unitPrice, int quantity) {
    return Math.multiplyExact(unitPrice, quantity);
}

static long delivery(long subtotal) {
    return subtotal >= 100_000L ? 0L : 15_000L;
}

static long grandTotal(long price, int quantity) {
    long sub = subtotal(price, quantity);
    return Math.addExact(sub, delivery(sub));
}
```

Với `price = 20_000`, `quantity = 3`:

```text
grandTotal(20_000, 3)

= let sub = subtotal(20_000, 3)
  in sub + delivery(sub)

= let sub = 60_000
  in sub + delivery(sub)

= 60_000 + delivery(60_000)

= 60_000 + 15_000

= 75_000
```

Mỗi bước có thể được biện luận **cục bộ**, không cần theo dõi database hay biến toàn cục.

Nếu đổi `delivery` thành:

```java
static long delivery(long subtotal) {
    return remoteShippingApi.quote(subtotal);
}
```

`remoteShippingApi` là phụ thuộc giả định; phép toán mới có I/O và có thể phụ thuộc thời gian/trạng thái dịch vụ. Dù chữ ký vẫn là `long -> long`, **suy luận thuần theo phép thế không còn mặc nhiên hợp lệ**.

### Một giới hạn về số học

Các phép biến đổi kiểu:

\[
(a+b)+c = a+(b+c)
\]

đúng cho số nguyên toán học, nhưng trong Java phải xét kiểu dữ liệu và chính sách lỗi. Với phép cộng `int` tràn vòng theo quy tắc Java, các biểu thức chỉ chứa phép cộng `int` thuần vẫn có tính kết hợp theo **arithmetic modulo \(2^{32}\)**; còn dùng `Math.addExact` có thể khiến **nhóm phép cộng khác nhau ném exception ở các bước khác nhau**.

Không tự đưa mọi luật đại số của số nguyên vô hạn vào Java mà bỏ qua miền, overflow hoặc quan sát lỗi.

## 10. Phân biệt phép thế với việc đánh giá lại biểu thức

Xét:

```java
int v = square(3);
int total = v + v;
```

Nếu `square(3)` thuần và rẻ, ta có thể suy luận về giá trị `9`. Nhưng ở cấp vận hành, thay một binding bằng biểu thức:

```java
int total = square(3) + square(3);
```

có thể làm số lần **thực hiện tính toán** tăng từ một lên hai. Hai cách vẫn có thể cho **cùng kết quả chức năng** nếu phép tính thuần và không có exception/giới hạn tài nguyên gây khác biệt trong mô hình quan sát.

Trong chương trình thật, **thời gian chạy, allocation, OOM hoặc giới hạn deadline** cũng có thể được quan sát. Vì vậy khi triển khai một phép tối ưu, phải nói rõ **mình muốn giữ tương đương ngữ nghĩa ở mức nào**, chứ không suy rằng số lần đánh giá không bao giờ quan trọng.

### Khi có hiệu ứng, sự khác nhau không chỉ là hiệu năng

```java
int v = next();
int total = v + v;
```

không tương đương với:

```java
int total = next() + next();
```

Phương án thứ nhất gọi `next()` **một lần**, phương án thứ hai gọi **hai lần**. Nếu `next()` cập nhật state, sự khác biệt lan tới cả kết quả và state cuối.

**Kết luận:** phép thế thuận lợi nhất khi biểu thức **thuần, ổn định và có miền đánh giá rõ**, còn vấn đề **tính một hay nhiều lần** cần được xử lý riêng khi có hiệu ứng hoặc ràng buộc tài nguyên.

## 11. Thứ tự đánh giá: hàm thuần không biến Java thành lazy language

Java thông thường đánh giá đối số phương thức **trước khi gọi phương thức**.

```java
static int expensive() {
    System.out.println("Đã chạy expensive");
    return 10;
}

static int chooseFirst(int first, int second) {
    return first;
}

int result = chooseFirst(1, expensive());
// expensive vẫn chạy, dù chooseFirst bỏ qua tham số thứ hai.
```

Điều đó khác một API nhận `Supplier<Integer>`:

```java
static int chooseFirst(
    int first,
    java.util.function.Supplier<Integer> second
) {
    return first;
}

int result = chooseFirst(1, () -> expensive());
// Thân supplier không chạy nếu không ai gọi get().
```

Ở đây `expensive` có hiệu ứng để quan sát sự khác nhau về thời điểm gọi.

Khi suy luận bằng phép thế trong một ngôn ngữ **strict/eager** như Java, không được xóa tùy tiện việc đánh giá một đối số có hiệu ứng hoặc có thể ném exception. Một phép viết lại hợp lệ ở cấp kết quả toán học có thể không giữ cùng I/O/exception ở cấp Java.

## 12. Ngữ cảnh quan sát và “tương đương” nghĩa là gì?

Giả sử hai cách viết cùng trả một số:

```java
int a = 20 + 22;
int b = calculate();
```

Nếu `calculate()` vừa trả `42` vừa ghi database, hai biểu thức **không tương đương** khi xét database.

Các quan sát có thể bao gồm:

| Loại quan sát | Ví dụ |
| --- | --- |
| Giá trị trả về | `42`, `Some(42)`, `Result.ok(...)` |
| Exception hoặc lỗi | Loại exception, khả năng xảy ra, thời điểm thất bại |
| Mutation có thể truy cập | Field object, list truyền vào, biến chia sẻ |
| I/O | File, network, database, console, audit |
| Thứ tự hiệu ứng | Gửi email trước hay sau khi commit? |
| Identity object | `a == b` trên reference Java |
| Liveness/termination | Có trả về hay chạy vô hạn? |
| Resource/time (trong mô hình có xét) | Timeout, OOM, deadline, chi phí hệ thống |

Trong toán học và các mô hình FP, ta thường cố **loại các hiệu ứng ngoài** khỏi lõi, hoặc **mô hình hóa chúng thành giá trị**. Nhờ đó, tương đương trở nên dễ phát biểu hơn.

**Không phải cứ có bộ nhớ được cấp phát, lời gọi phương thức hay stack frame là “có side effect” theo nghĩa nghiệp vụ**. Các chi tiết triển khai không quan sát được có thể khác mà kết quả vẫn tương đương trong mô hình được chọn.

## 13. Immutable data giúp phép thế, nhưng tự nó chưa đủ

Một đối tượng bất biến không bị sửa sau khi tạo, nhờ đó phép tính nhận object ấy có nguồn dữ liệu ổn định hơn.

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    Point move(int dx, int dy) {
        return new Point(
            Math.addExact(x, dx),
            Math.addExact(y, dy)
        );
    }
}
```

`move` không sửa `this`; trong mô hình **giá trị tọa độ**, có thể suy luận đầu ra từ input và phép cộng.

Nhưng:

```java
final class Box {
    final java.util.List<String> items;

    Box(java.util.List<String> items) {
        this.items = items;
    }
}
```

`final` **không** làm list bất biến. Nếu caller còn giữ reference và gọi `items.add(...)`, một method đọc `box.items.size()` sẽ trả khác sau mutation.

Để tạo snapshot cấu trúc:

```java
this.items = java.util.Collections.unmodifiableList(
    new java.util.ArrayList<>(items)
);
```

Cách đó sao chép cấu trúc list, **không deep copy các phần tử mutable**.

**Nhớ phân biệt:** bất biến hỗ trợ sự ổn định của dữ liệu; RT còn đòi **không có hiệu ứng ẩn và tương đương trong ngữ cảnh quan sát**.

## 14. Reference identity và value equality: một bẫy tinh vi của Java

Xét:

```java
final class UserId {
    final String value;

    UserId(String value) {
        this.value = value;
    }
}

UserId first = new UserId("u-1");
UserId second = new UserId("u-1");
```

Hai object có cùng dữ liệu `value` nhưng:

```java
System.out.println(first == second); // false
```

Bởi vì `==` trên object reference kiểm tra **cùng tham chiếu**, không so dữ liệu bên trong.

Bây giờ xem biểu thức:

```java
new UserId("u-1")
```

Nếu thay hai lần tạo object bằng **một object đã lưu và dùng lại**, chương trình quan sát `==` có thể thay đổi. Vì vậy **cấp phát object có identity quan sát được** là một ranh giới cần cân nhắc khi nói về RT trong Java.

### So sánh theo giá trị

Với các kiểu **value object** được thiết kế có `equals`/`hashCode` đúng, ta có thể so ý nghĩa dữ liệu thay vì identity. Với Java 17+, `record UserId(String value) {}` giúp cung cấp so sánh thành phần theo giá trị, nhưng vẫn **không tự làm sâu các field mutable**.

Ví dụ:

```java
String a = new String("FP");
String b = new String("FP");

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
```

**Không nên diễn giải rằng mọi phép tạo `new` là hàm thuần theo mọi ngữ cảnh Java.** Trong một API công khai, việc caller có thể quan sát identity/mutation quyết định có thể coi những object mới là những giá trị tương đương hay không.

## 15. Aliasing: hai tên có thể cùng chỉ một object mutable

Một nguyên nhân phổ biến khiến “cùng đầu vào” vẫn cho kết quả khác là **aliasing** — nhiều biến giữ tham chiếu đến cùng một object.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<Integer> first = new ArrayList<>(
    Arrays.asList(10, 20)
);
List<Integer> second = first;

int before = first.size(); // 2
second.add(30);
int after = first.size();  // 3
```

`first` và `second` là hai tên cho **một list**. Một phương thức:

```java
static int count(List<Integer> values) {
    return values.size();
}
```

không trực tiếp mutate list, nhưng hai lời gọi `count(first)` ở hai thời điểm có thể khác nếu **cùng object đầu vào đã đổi trạng thái**.

Điều này không chứng minh `count` là một phép toán có hiệu ứng ghi; nó cho thấy **giả định về tính ổn định của input** là cần thiết khi lập luận RT. Nếu diễn giải input là một giá trị bất biến, phải **đảm bảo nó thực sự ổn định**.

### Sửa bằng snapshot độc lập khi phù hợp

```java
List<Integer> snapshot =
    java.util.Collections.unmodifiableList(
        new ArrayList<>(first)
    );
```

Sau khi copy, các sửa đổi cấu trúc `first` không ảnh hưởng cấu trúc `snapshot`. Tuy nhiên:

- Copy `List<T>` chỉ tạo bản sao **nông**.
- Nếu `T` là object mutable, phần tử bên trong vẫn có thể thay đổi.
- Nếu `first` đang bị sửa đồng thời **ngay trong lúc copy**, một snapshot nhất quán chưa được bảo đảm.
- Dữ liệu không nhất thiết phải copy toàn bộ nếu hệ thống đã có mô hình immutable/persistent data structure phù hợp.

**Mục tiêu của bất biến:** giúp suy luận theo **giá trị** thay vì theo lịch sử chỉnh sửa object.

## 16. Exception và hàm bộ phận: phép thế cần miền xác định

Xét một hàm:

```java
static int reciprocalScaled(int x) {
    return 100 / x;
}
```

Với `x != 0`, kết quả được xác định và không có mutation/I/O:

```text
reciprocalScaled(5) -> 20
```

Với `x == 0`, Java ném `ArithmeticException`. Trong toán học, đây là một **hàm bộ phận** (*partial function*) nếu ta chỉ xét giá trị trả về thường. Trong lập trình Java, nó còn có **hành vi exceptional**.

Có thể nói hàm **thuần trên miền `x != 0`**, hoặc chọn mô hình kết quả có kiểu để **nêu rõ cả trường hợp thất bại**:

```java
static java.util.OptionalInt reciprocalScaled(int x) {
    return x == 0
        ? java.util.OptionalInt.empty()
        : java.util.OptionalInt.of(100 / x);
}
```

Khi đó giá trị trả về có dạng:

```text
x = 5  -> OptionalInt[20]
x = 0  -> OptionalInt.empty
```

Từ góc nhìn suy luận đẳng thức, **kiểu kết quả thể hiện đầy đủ các nhánh dự kiến** giúp ta dễ phát biểu luật hơn.

### Có phải cứ ném exception là “không thuần”?

Không nên trả lời bằng một quy tắc tuyệt đối không nêu mô hình. Trong một số ngữ nghĩa hình thức, **phép tính luôn ném cùng một exception và không có hiệu ứng ngoài** vẫn có thể được mô hình hóa nhất quán, nhưng **thay nó bằng một giá trị thông thường** là sai; việc thay đổi thứ tự đánh giá có thể làm đổi exception nào được quan sát.

Trong thiết kế ứng dụng Java, khi một nhánh thất bại là **dự kiến**, trả `Optional`, `Result<T,E>` hoặc một kiểu lỗi miền thường làm hợp đồng rõ hơn so với để exception ẩn trong một chuỗi biến đổi.

## 17. Không kết thúc cũng là một phần của ngữ nghĩa

Xét pseudocode:

```java
static int neverReturns() {
    while (true) {
        // Vòng lặp không kết thúc.
    }
}
```

Không thể đơn giản thay `neverReturns()` bằng một số nguyên nếu chương trình có thể quan sát **không bao giờ trả kết quả**.

Trong logic và lý thuyết ngôn ngữ, *termination* (kết thúc) hoặc *divergence* (không kết thúc) có thể là một phần ngữ nghĩa của biểu thức. Một phép biến đổi làm chương trình từ **không kết thúc** thành **trả kết quả** không phải tương đương quan sát thông thường.

### Eager evaluation làm khác biệt rõ hơn

```java
static int first(int a, int b) {
    return a;
}

// Lời gọi dưới sẽ không thể hoàn thành vì phải tính đối số thứ hai:
int value = first(1, neverReturns());
```

Ngược lại, biểu thức sử dụng thunk:

```java
static int first(
    int a,
    java.util.function.Supplier<Integer> b
) {
    return a;
}

int value = first(1, () -> neverReturns());
// value = 1 nếu supplier không được gọi.
```

Điều này cho thấy trong một ngôn ngữ strict, **không được xóa phép đánh giá một đối số bất kỳ** chỉ vì đầu ra toán học của hàm không sử dụng đối số đó.

Với `Stream` và `Supplier`, cách thức đánh giá được **trì hoãn** nên các giả định về thời điểm thực hiện cũng phải được nêu rõ.

## 18. Số thực: cùng công thức toán học chưa chắc cùng kết quả máy

Phép cộng trên số thực toán học có tính kết hợp:

\[
(a+b)+c = a+(b+c)
\]

Nhưng `double` IEEE 754 có **làm tròn hữu hạn**, nên không thể mặc định đổi cách nhóm phép cộng mà vẫn cho cùng kết quả.

Ví dụ Java:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Giải thích: `a+b` triệt tiêu đúng về `0.0` trong ví dụ này, sau đó cộng `1.0`; còn `b+c` làm tròn thành khoảng `-1e16`, rồi cộng `a` thành `0.0`.

Hai biểu thức khác nhau **không phải vì có side effect**, mà vì **luật đại số toán học không chuyển nguyên vẹn sang phép toán máy**.

### NaN và dấu của số không

Java `double` còn có:

- `NaN`: `Double.NaN == Double.NaN` là `false`.
- Dương không và âm không: `0.0 == -0.0` là `true`, nhưng một số phép tính có thể phân biệt dấu.
- Vô cực và overflow/underflow.
- Quy tắc thứ tự/nhóm phép tính và các thư viện toán học có contract riêng.

Do đó, khi phát biểu **“hai giá trị tương đương”**, cần chọn tiêu chuẩn: so toán học gần đúng, `Double.compare`, raw bits, sai số số học hay một chính sách miền dữ liệu.

**RT không có nghĩa được tùy tiện đổi mọi phép toán số thực theo đại số số thực vô hạn.** Nó chỉ hỗ trợ thay những biểu thức **thật sự tương đương trong ngữ nghĩa đang xét**.

## 19. Closure có thể che trạng thái mutable

Một `Function<Integer,Integer>` trong Java không tự bảo đảm thuần.

```java
import java.util.function.Function;

final class Multiplier {
    int factor = 2;

    Function<Integer, Integer> operation() {
        return x -> x * factor;
    }
}

Multiplier source = new Multiplier();
Function<Integer, Integer> f = source.operation();

int first = f.apply(10); // 20

source.factor = 3;

int second = f.apply(10); // 30
```

Lambda giữ đường tham chiếu tới `source`; field `factor` có thể thay đổi. Dù kiểu nhìn giống `Integer -> Integer`, đầu ra còn phụ thuộc **trạng thái ngoài tham số `x`**.

### Capture giá trị tại thời điểm tạo closure

```java
final class Multiplier {
    int factor = 2;

    Function<Integer, Integer> operation() {
        int snapshotFactor = factor;
        return x -> x * snapshotFactor;
    }
}
```

Giờ mỗi `Function` được tạo **dùng cùng một hệ số đã capture**. Đối với từng instance của `Function`, phép tính `f.apply(x)` ổn định theo đầu vào `x` (trong miền phép toán phù hợp), bất kể field `factor` đổi sau đó.

**Đánh đổi ngữ nghĩa:** phiên bản đầu dùng hệ số **tại lúc gọi**; phiên bản sau dùng hệ số **tại lúc tạo**. Không thể gọi hai thiết kế là tương đương nếu nghiệp vụ muốn thay đổi cấu hình tức thời.

### Effectively final không đồng nghĩa immutable object

Java chỉ cho lambda capture biến local `final` hoặc *effectively final*:

```java
final int[] shared = {2};

Function<Integer, Integer> f =
    x -> x * shared[0];

shared[0] = 3;
```

Biến `shared` không bị gán lại, nhưng **nội dung mảng bị thay đổi**. Vì thế `f.apply(10)` có thể lần lượt trả `20`, `30`.

## 20. Hợp thành hàm và suy luận từng bước

Với các phép biến đổi thuần:

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> uppercase =
    s -> s.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;
```

Ta có pipeline:

```java
Function<String, Integer> normalizedLength =
    trim.andThen(uppercase).andThen(length);

int result = normalizedLength.apply("  fp  ");
// 2
```

Suy luận:

```text
normalizedLength("  fp  ")

= length(uppercase(trim("  fp  ")))
= length(uppercase("fp"))
= length("FP")
= 2
```

Phép hợp thành viết:

\[
(g \circ f)(x) = g(f(x))
\]

Nếu `f`, `g`, `h` là các hàm có kiểu khớp nhau và không có hiệu ứng ngoài ý muốn, ta có thể dùng **tính kết hợp của composition**:

\[
h \circ (g \circ f) \simeq (h \circ g) \circ f
\]

Chỉ đổi **cách nhóm**, không đổi thứ tự áp dụng.

### Không suy ra giao hoán

Nhìn hai hàm:

```java
Function<Integer, Integer> addThree = x -> x + 3;
Function<Integer, Integer> doubleIt = x -> x * 2;
```

```text
doubleIt(addThree(5)) = 16
addThree(doubleIt(5)) = 13
```

**Composition không giao hoán nói chung**. RT cho phép thay **biểu thức tương đương**, không cho phép đảo mọi bước chỉ vì cả hai bước đều thuần.

## 21. Hàm bậc cao giữ nguyên tính thuần khi các thành phần phù hợp

Một hàm bậc cao nhận một hàm khác:

```java
static <A, B> java.util.List<B> mapList(
    java.util.List<A> input,
    java.util.function.Function<? super A, ? extends B> f
) {
    java.util.List<B> out = new java.util.ArrayList<>();

    for (A a : input) {
        out.add(f.apply(a));
    }

    return out;
}
```

Với `input` ổn định, các phần tử phù hợp và callback thuần, `mapList` tạo kết quả từ dữ liệu nhận được. Nó dùng **mutation cục bộ** trên `out`, nhưng nếu `out` không bị lộ trước khi hoàn tất và không sửa input, đây có thể là chi tiết triển khai không quan sát được trong mô hình giá trị kết quả.

Tuy nhiên:

```java
mapList(numbers, n -> {
    database.save(n);
    return n * 2;
});
```

Callback có hiệu ứng DB, nên **pipeline không còn thuần** chỉ vì `mapList` có tên “map”.

**Tính thuần của một tổ hợp phụ thuộc vào tính thuần của các thành phần thực tế**, không phải vào interface có tên `Function`.

## 22. Stream pipeline và cơ hội suy luận theo giá trị

Một pipeline đơn giản:

```java
List<Integer> result = numbers.stream()
    .filter(n -> n > 0)
    .map(n -> n * n)
    .collect(java.util.stream.Collectors.toList());
```

Trong đó `numbers` là một `List<Integer>` không bị sửa trong lúc duyệt.

Nếu predicate và mapper thuần, ta dễ mô tả:

```text
Với mỗi số n trong nguồn:
  nếu n > 0
    đưa n*n vào kết quả
```

Cách này độc lập với việc implementation có dùng vòng lặp, Stream tuần tự hay một số chiến lược tối ưu thích hợp.

### Stream lười không chứng minh callback thuần

Stream trung gian thường *lazy*: `map` không nhất thiết chạy tại lúc khai báo pipeline, mà theo nhu cầu của terminal operation.

```java
Stream<Integer> pipeline = numbers.stream()
    .map(n -> n * 2);
```

Một số terminal operation và thông tin kích thước nguồn có thể cho phép runtime tối ưu, **không thực thi callback không cần thiết** để xác định kết quả. Vì thế đưa audit/ghi log bắt buộc vào `map` hoặc `peek` sẽ tạo thiết kế khó bảo đảm.

### Trên parallel stream

Với callback thuần, không phụ thuộc mutable shared state, các nhánh xử lý có thể tính độc lập hơn:

```java
List<Integer> squares = numbers.parallelStream()
    .map(n -> n * n)
    .collect(java.util.stream.Collectors.toList());
```

Điều đó **không bảo đảm tăng tốc**; overhead, kích thước nguồn, phép toán số và yêu cầu encounter order vẫn quan trọng.

Nếu callback dùng bộ đếm toàn cục hoặc ghi vào `ArrayList` chung, reasoning bằng phép thế và tính an toàn song song có thể hỏng. RT **giúp giảm điểm phải đồng bộ**, nhưng không tự quản lý transaction, cancellation hay race trong dữ liệu nguồn mutable.

## 23. Common-subexpression elimination: tính một lần thay vì nhiều lần

Một dạng tối ưu phổ biến là **common-subexpression elimination (CSE)**: khi hai biểu thức tương đương, tái sử dụng kết quả của một phép tính thay vì đánh giá lặp.

Ví dụ:

```java
static long expensivePure(long x) {
    return Math.multiplyExact(x, x);
}
```

Trước:

```java
long total =
    expensivePure(123L) + expensivePure(123L);
```

Sau:

```java
long part = expensivePure(123L);
long total = part + part;
```

Với input trong miền hợp lệ, hai cách cho cùng kết quả chức năng, nhưng cách sau **chỉ gọi hàm một lần**. Compiler/JIT có thể thực hiện những tối ưu tương tự khi có thể chứng minh chúng an toàn theo ngữ nghĩa Java, nhưng không được khẳng định compiler **luôn** làm điều ấy.

### Khi không được gom phép tính

```java
long total = System.currentTimeMillis()
    + System.currentTimeMillis();
```

Hai lời gọi có thể cho hai giá trị khác nhau. Gom thành một lần đọc rồi nhân đôi sẽ đổi ngữ nghĩa.

Tương tự:

```java
int a = generator.next();
int b = generator.next();
```

có chủ đích sinh **hai ID khác nhau**. Gom thành `int a = generator.next(); int b = a;` không tương đương.

**Tiêu chí:** tối ưu không chỉ cần cùng kiểu và cùng biểu thức văn bản, mà cần **cùng ý nghĩa tại thời điểm sử dụng**.

## 24. Memoization: dùng kết quả cũ có điều kiện

Memoization ghi nhớ output theo input:

```text
f(x) lần đầu  → tính và lưu
f(x) lần sau  → trả giá trị đã lưu
```

Đây là một tối ưu thường thuận lợi cho **hàm thuần** vì cùng input biểu thị cùng kết quả.

Một ví dụ hàm Fibonacci đệ quy ngây thơ:

```java
static long fib(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n < 2) {
        return n;
    }
    return fib(n - 1) + fib(n - 2);
}
```

Hàm này tính lặp nhiều bài toán con. Có thể dùng memoization để giảm thời gian cho `n` hợp lệ trong miền không tràn, nhưng phải quyết định phạm vi cache, key, giới hạn bộ nhớ và concurrency.

### Những điều kiện quan trọng

- **Input xác định kết quả:** không cache `currentBalance(userId)` như hàm thuần nếu dữ liệu DB thay đổi mà không có chính sách freshness.
- **Key ổn định:** không dùng object mutable làm cache key khi `equals/hashCode` có thể đổi.
- **Value phù hợp:** nếu trả object mutable, caller có thể sửa **giá trị dùng chung trong cache**.
- **Thời gian sống của cache:** cache không giới hạn có thể giữ nhiều input và output không cần thiết.
- **Thread safety:** nếu nhiều thread gọi cùng key, cần nêu rõ “at most once”, “possibly multiple computations” hay chính sách khóa.
- **Exception:** có cache lỗi hay thử lại? Hai cách có ngữ nghĩa khác ở mức lỗi/tài nguyên.

**RT hỗ trợ lập luận về cache, nhưng không thiết kế cache thay chúng ta.**

### Memoization có phá tính thuần không?

Một memoizer thường **sửa cache nội bộ**. Nếu mutation được đóng gói, không lộ ra ngoài và tất cả lời gọi quan sát giá trị thuần tương đương, ta có thể coi cache là **tối ưu implementation không đổi ngữ nghĩa giá trị**. Trong mô hình quan sát rộng bao gồm thời gian, bộ nhớ, lỗi tài nguyên hoặc identity object, phải xem lại giả định.

Đừng kết luận rằng một hàm bỗng “toán học thuần tuyệt đối” chỉ vì cache được giấu trong một trường `private`.

## 25. Lazy evaluation không đồng nghĩa ghi nhớ

Trong Java, `Supplier<T>` thường diễn đạt **một công thức sẽ tính khi gọi**, không phải cache:

```java
java.util.function.Supplier<Integer> compute =
    () -> expensiveCalculation();

int first = compute.get();
int second = compute.get();
```

Nếu `expensiveCalculation()` là phép tính nặng nhưng thuần, hai kết quả theo giá trị có thể giống nhau, nhưng CPU có thể trả chi phí **hai lần**.

Memoization là một quyết định bổ sung:

```text
Lazy:        chưa chạy trước khi cần.
Memoized:    đã chạy một lần thì có thể dùng lại kết quả.
Lazy+memo:   tính ở lần cần đầu, lưu cho lần cần sau.
```

### `Optional.orElse` và `orElseGet`

```java
String value = optional.orElse(expensiveFallback());
```

Đối số của `orElse` được đánh giá **trước lời gọi**, kể cả khi Optional có giá trị.

```java
String value = optional.orElseGet(
    () -> expensiveFallback()
);
```

`orElseGet` chỉ gọi supplier khi Optional rỗng, nhưng **không memoize fallback** giữa những lần gọi riêng.

Trong hai snippet, `optional` là `Optional<String>` và `expensiveFallback()` là hàm giả định.

**Kết luận:** dùng lazy khi muốn tránh công việc **chưa cần**, dùng cache khi muốn tránh **lặp công việc đã cần**; hai nhu cầu khác nhau.

## 26. Các luật Functor giúp làm rõ phép thế trong ngữ cảnh

Nếu một kiểu `F<A>` có `map`, ta mong các luật Functor trên các hàm hợp lệ.

**Identity:**

\[
map(id,fa) \simeq fa
\]

**Composition:**

\[
map(g,map(f,fa)) \simeq map(g\circ f,fa)
\]

Với `Optional` trong Java 8:

```java
Optional<String> word = Optional.of("fp");

Optional<Integer> first = word
    .map(String::trim)
    .map(String::length);

Optional<Integer> second = word
    .map(s -> s.trim().length());

// Cả hai chứa 2.
```

Mối quan hệ này là một dạng **suy luận đẳng thức trong ngữ cảnh**: ta không phải tự viết mọi `if (x != null)` trong một chuỗi biến đổi.

### Java Optional và callback trả `null`

Một giới hạn tinh vi: Java `Optional.map` xử lý mapper trả `null` bằng cách tạo `Optional.empty()`.

```java
Function<String, String> f = s -> null;

Function<String, String> g =
    s -> s == null ? "fallback" : s;

Optional<String> left = Optional.of("x")
    .map(f)
    .map(g);

Optional<String> right = Optional.of("x")
    .map(f.andThen(g));
```

Ở đây:

```text
left  = Optional.empty
right = Optional["fallback"]
```

Vậy không được áp dụng **Functor composition một cách vô điều kiện** với các hàm Java cho phép `null` rồi còn dùng `null` như input hợp lệ. Quy luật cần được hiểu trên **miền callback hợp lệ với kiểu**, thường ưu tiên các hàm **không trả `null`**, không có tác dụng phụ và không dựa vào trạng thái biến thiên.

**Đây là giới hạn của hợp đồng Java Optional**, không có nghĩa bản thân suy luận đẳng thức sai.

## 27. Monad và phép thế qua các bước có thể thất bại

Một hàm:

```java
static Optional<Integer> parsePositive(String raw) {
    try {
        int value = Integer.parseInt(raw);
        return value > 0
            ? Optional.of(value)
            : Optional.empty();
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}
```

`parsePositive` biến một chuỗi thành `Optional<Integer>`. Trong ví dụ, sự thất bại dự kiến được mô hình hóa như **không có giá trị**; nếu nghiệp vụ cần lý do lỗi, phải dùng kiểu lỗi có cấu trúc hơn.

Với `Optional<String> input`:

```java
Optional<Integer> parsed =
    input.flatMap(MyClass::parsePositive);
```

`MyClass` là class giả định chứa `parsePositive`.

`flatMap` hợp thành phép tính kiểu:

```text
A -> Optional<B>
B -> Optional<C>
```

mà không tạo `Optional<Optional<B>>` và không cần kiểm tra từng tầng thủ công.

### Các luật Monad trong miền thuần hợp lệ

**Left identity:**

\[
pure(a)\mathbin{>>=}f \simeq f(a)
\]

**Right identity:**

\[
m\mathbin{>>=}pure \simeq m
\]

**Associativity:**

\[
(m\mathbin{>>=}f)\mathbin{>>=}g
\simeq
m\mathbin{>>=}(\lambda x.f(x)\mathbin{>>=}g)
\]

Ba luật nói về **cách nhóm và thay thế biểu thức**. Chúng không tuyên bố có thể **đổi thứ tự hai bước tùy ý**, và cần giới hạn callback tuân hợp đồng về `null`, exception, tác dụng phụ, v.v.

### Monad không phải lá chắn tự động cho tác dụng phụ

Tên `flatMap` không làm một callback ghi database trở nên thuần. Trong các thư viện FP có kiểu biểu diễn I/O, ta thường **xây giá trị mô tả tác vụ** và giao **thời điểm thực hiện** cho runtime/interpreter; lúc đó phải phân biệt **dựng mô tả** với **thực thi hiệu ứng**. Java `Optional` tự nó không biểu diễn một IO runtime kiểu ấy.

## 28. Functional core, imperative shell: đặt hiệu ứng ra ngoài

Trong ứng dụng thật, không thể bỏ qua database, network, đồng hồ hoặc log. Một cách tổ chức có ích là:

- **Functional core:** nhận dữ liệu đã được chuẩn bị, trả kết quả/quyết định không tự thực hiện I/O.
- **Imperative shell:** đọc input từ thế giới ngoài, quyết định thời điểm gọi core và thực thi hành động cần thiết.

```mermaid
flowchart TD
    A["HTTP / CLI / Job"] --> B["Shell: nhận yêu cầu"]
    B --> C["Đọc DB, clock, config"]
    C --> D["Snapshot dữ liệu đã xác thực"]
    D --> E["Pure function / functional core"]
    E --> F["Value / Decision / Error"]
    F --> G["Shell: ghi DB, log, response"]
```

Ví dụ một quy tắc khuyến mãi phụ thuộc số ngày còn hiệu lực:

```java
static boolean promotionActive(
    java.time.Instant startsAt,
    java.time.Instant endsAt,
    java.time.Instant now
) {
    return !now.isBefore(startsAt)
        && now.isBefore(endsAt);
}
```

Đây là hàm quyết định từ **ba thời điểm đã cho**, không tự đọc đồng hồ. Shell có thể làm:

```java
java.time.Instant now = clock.instant();

boolean active = promotionActive(
    promotion.startsAt(),
    promotion.endsAt(),
    now
);
```

`clock` và `promotion` là các phụ thuộc/giá trị giả định. Đọc clock và dữ liệu được **thực hiện ở boundary**; quyết định `active` có thể tái lập cho cùng snapshot.

### Điều này không làm I/O biến mất

Một service có thể đọc cùng ID ở hai thời điểm và thấy hai trạng thái DB khác nhau. Tách core chỉ giúp ta biết **điểm bất định nằm ở đâu**. Tính nhất quán, transaction, idempotency, authorization và retry vẫn cần thiết tại ranh giới thực thi.

**RT là công cụ suy luận cho phần giá trị; không phải lý do lược bỏ những nghĩa vụ hệ thống phân tán.**

## 29. Ví dụ suy luận từ một quy tắc nhỏ đến một use case

Giả sử hệ thống tính giá:

```text
Đơn giá = 20_000 cent
Số lượng = 3
Ngưỡng miễn phí giao = 100_000 cent
Phí giao khi dưới ngưỡng = 15_000 cent
```

Quy tắc toán học:

\[
subtotal(p,q) = p \times q
\]

\[
shipping(s,t,f) =
\begin{cases}
0, & s \ge t \\
f, & s < t
\end{cases}
\]

\[
total(p,q,t,f) =
subtotal(p,q) + shipping(subtotal(p,q),t,f)
\]

Với đầu vào đã cho:

```text
subtotal(20_000, 3) = 60_000

shipping(60_000, 100_000, 15_000)
  = 15_000

total(20_000, 3, 100_000, 15_000)
  = 60_000 + 15_000
  = 75_000
```

Điểm đáng chú ý là **không bước nào phải đọc môi trường bên ngoài**. Có thể thay `subtotal(...)` bằng `60_000` ở những bước có cùng input và tiếp tục suy luận.

Khi code đọc đơn giá từ DB:

```text
lookupUnitPrice(sku)     -- có I/O, không mặc định RT
subtotal(unitPrice, qty) -- phép tính theo dữ liệu đã đọc
shipping(sub, policy)    -- phép tính theo policy đã đọc
saveQuote(quote)         -- có I/O
```

ta giữ **đường đi của tác dụng phụ** minh bạch, đồng thời có thể kiểm thử các quy tắc giá một cách độc lập.

## 30. Chương trình Java 8 đầy đủ: tính giá có thể thế biểu thức

Chương trình sau đặt tại file `ReferentialTransparencyDemo.java`, dùng Java 8+. Nó tạo một **value object** cho input, áp dụng hàm thuần tạo báo giá và dùng `Clock` tại ranh giới để gắn thời điểm phát hành.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;

public final class ReferentialTransparencyDemo {

    static final class QuoteInput {
        final long unitPriceCents;
        final int quantity;
        final long freeShippingThresholdCents;
        final long deliveryFeeCents;

        QuoteInput(
            long unitPriceCents,
            int quantity,
            long freeShippingThresholdCents,
            long deliveryFeeCents
        ) {
            if (
                unitPriceCents < 0 ||
                quantity <= 0 ||
                freeShippingThresholdCents < 0 ||
                deliveryFeeCents < 0
            ) {
                throw new IllegalArgumentException(
                    "Invalid quote input"
                );
            }

            this.unitPriceCents = unitPriceCents;
            this.quantity = quantity;
            this.freeShippingThresholdCents =
                freeShippingThresholdCents;
            this.deliveryFeeCents = deliveryFeeCents;
        }
    }

    static final class Quote {
        final long subtotalCents;
        final long shippingCents;
        final long totalCents;

        Quote(
            long subtotalCents,
            long shippingCents,
            long totalCents
        ) {
            this.subtotalCents = subtotalCents;
            this.shippingCents = shippingCents;
            this.totalCents = totalCents;
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Quote)) return false;
            Quote other = (Quote) obj;

            return subtotalCents == other.subtotalCents
                && shippingCents == other.shippingCents
                && totalCents == other.totalCents;
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                subtotalCents,
                shippingCents,
                totalCents
            );
        }

        @Override
        public String toString() {
            return "Quote{subtotal=" + subtotalCents
                + ", shipping=" + shippingCents
                + ", total=" + totalCents + "}";
        }
    }

    // Pure: chỉ tính trên số đã nhận, không có I/O.
    static long subtotal(long unitPrice, int quantity) {
        return Math.multiplyExact(unitPrice, quantity);
    }

    // Pure: lựa chọn theo chính sách đã nhận.
    static long shipping(
        long subtotal,
        long threshold,
        long fee
    ) {
        return subtotal >= threshold ? 0L : fee;
    }

    // Pure trên miền QuoteInput hợp lệ không tràn.
    static Quote calculate(QuoteInput input) {
        Objects.requireNonNull(input);

        long sub = subtotal(
            input.unitPriceCents,
            input.quantity
        );
        long ship = shipping(
            sub,
            input.freeShippingThresholdCents,
            input.deliveryFeeCents
        );
        long total = Math.addExact(sub, ship);

        return new Quote(sub, ship, total);
    }

    static final class IssuedQuote {
        final Quote quote;
        final Instant issuedAt;

        IssuedQuote(Quote quote, Instant issuedAt) {
            this.quote = Objects.requireNonNull(quote);
            this.issuedAt = Objects.requireNonNull(issuedAt);
        }
    }

    // Shell: phụ thuộc đồng hồ; không tuyên bố thuần.
    static final class QuoteService {
        private final Clock clock;

        QuoteService(Clock clock) {
            this.clock = Objects.requireNonNull(clock);
        }

        IssuedQuote issue(QuoteInput input) {
            Quote quote = calculate(input);
            Instant now = clock.instant();

            return new IssuedQuote(quote, now);
        }
    }

    private static void check(
        boolean condition,
        String explanation
    ) {
        if (!condition) {
            throw new AssertionError(explanation);
        }
    }

    public static void main(String[] args) {
        QuoteInput input = new QuoteInput(
            20_000L,
            3,
            100_000L,
            15_000L
        );

        Quote first = calculate(input);
        Quote second = calculate(input);

        check(first.equals(second),
            "Pure calculation changed its value");

        check(first.subtotalCents == 60_000L,
            "Wrong subtotal");
        check(first.shippingCents == 15_000L,
            "Wrong shipping");
        check(first.totalCents == 75_000L,
            "Wrong total");

        long left = calculate(input).totalCents;
        long right = 75_000L;

        check(left == right,
            "Substitution changed the result");

        Clock fixed = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );

        QuoteService service = new QuoteService(fixed);
        IssuedQuote issued = service.issue(input);

        check(issued.quote.equals(first),
            "Shell changed pure price");
        check(
            issued.issuedAt.equals(
                Instant.parse("2026-01-01T00:00:00Z")
            ),
            "Unexpected timestamp"
        );

        System.out.println(first);
        // Quote{subtotal=60000, shipping=15000, total=75000}

        System.out.println("Checks passed");
    }
}
```

### Tại sao phần này minh họa RT?

- `QuoteInput` chứa dữ liệu ổn định (`long`, `int`) và constructor kiểm tra điều kiện cơ bản.
- `subtotal`, `shipping`, `calculate` không đọc thời gian, không gửi mạng và không mutate input.
- Hai lời gọi `calculate(input)` có **giá trị Quote tương đương qua `equals`**.
- Có thể thay `calculate(input).totalCents` bằng `75_000L` trong tình huống đã biết cùng input.
- `QuoteService.issue` **không được gọi là hàm thuần tổng quát** vì đọc `clock.instant()`.
- Dùng `Clock.fixed` trong test khiến **thời gian có thể kiểm soát**, nhưng không tự biến mọi production `QuoteService` thành thuần.

### Một nuance về identity

Mỗi lần `calculate(input)` tạo một **object `Quote` mới**:

```java
Quote first = calculate(input);
Quote second = calculate(input);

// Không kỳ vọng:
// first == second
```

Code kiểm thử **so giá trị có chủ đích**. Nếu hợp đồng client yêu cầu phải quan sát reference identity, hai object mới không mặc định tương đương ở mọi ngữ cảnh Java. Đây là lý do không nên coi **`equals`** là một phép chứng minh đầy đủ về RT trong mọi tình huống.

## 31. Kiểm thử RT: cùng input, cùng kết quả chưa đủ

Một kiểm thử đơn giản:

```java
Quote a = calculate(input);
Quote b = calculate(input);

assert a.equals(b);
```

có thể phát hiện hàm thay đổi output trên cùng snapshot. Nhưng nó chưa chứng minh hàm **không có side effect**: một implementation ghi log mỗi lần có thể vẫn cho hai Quote bằng nhau.

Nên kiểm tra nhiều khía cạnh:

1. **Giá trị:** cùng input bất biến có cùng kết quả quan sát.
2. **Không mutate input:** dữ liệu hoặc trạng thái domain trước/sau lời gọi không đổi.
3. **Không phụ thuộc nguồn ẩn:** time, random, DB, global mutable state không bị gọi từ core.
4. **Khả năng thế:** thay một biểu thức con bằng kết quả đã tính có giữ đầu ra/hiệu ứng mong muốn không?
5. **Miền đầu vào:** xử lý giá trị biên, overflow, null hoặc lỗi theo hợp đồng.
6. **Hợp thành:** các luật về composition/map/flatMap đúng với callback hợp lệ.
7. **Concurrency nếu có:** dùng cùng object input immutable trong nhiều thread không tạo race ở các thành phần liên quan.

### Một kiểm thử theo phép biến đổi tương đương

```java
long left =
    subtotal(2_000L, 3)
    + shipping(
        subtotal(2_000L, 3),
        10_000L,
        500L
    );

long sub = subtotal(2_000L, 3);
long right =
    sub + shipping(sub, 10_000L, 500L);

// left == right == 6500
```

Kiểm thử này trực tiếp kiểm tra **một phép chia sẻ kết quả biểu thức con**. Cần lưu ý rằng đây là trường hợp không tràn số và đã xác định rõ input.

### Property-based testing

Với một miền giá trị lớn, có thể sinh dữ liệu hợp lệ và kiểm tra các tính chất như:

```text
subtotal(price, qty) >= 0 khi price >= 0 và qty > 0,
nếu phép nhân không tràn.

total = subtotal + shipping trong miền không tràn.

calculate(input) cho cùng giá trị khi input ổn định.
```

Những test này giúp phát hiện lỗi, nhưng **không phải chứng minh toán học** rằng hàm không có side effect hay RT trong mọi ngữ cảnh.

## 32. Kết hợp kiểm thử với review phụ thuộc

Một anti-pattern:

```java
static int calculate(int x) {
    metrics.increment(); // Side effect ẩn.
    return x * 2;
}
```

Test:

```java
calculate(3) == calculate(3)
```

vẫn có thể trả `true`, trong khi counter metrics đã tăng hai lần.

Do đó, ngoài kiểm thử giá trị, cần review:

- Hàm có gọi `System.out`, logger, metrics, telemetry, HTTP/DB không?
- Có sửa field `static` hoặc singleton không?
- Có mutate input hoặc phần tử lồng không?
- Có gọi `Instant.now`, `System.nanoTime`, `Math.random` không?
- Có phụ thuộc locale, timezone, encoding hoặc cấu hình môi trường mặc định không?
- Có đọc file hoặc trạng thái hệ thống không?
- Closure có capture `this` và các field mutable không?
- Callback nhận từ caller có **hợp đồng thuần** không?
- Có thể có exception/termination khác nhau khi refactor không?

Nếu mục tiêu là **functional core**, có thể chuyển telemetry/logging ra vỏ. Nếu log là **kết quả nghiệp vụ cần giữ**, mô hình hóa nó trong một kiểu trả về, ví dụ `(value, logEvents)`, thay vì âm thầm ghi tại lúc tính.

**Không biến việc “hàm có thể kiểm thử” thành tuyên bố rằng nó chắc chắn thuần.** Một hàm có I/O vẫn có thể kiểm thử bằng fake, nhưng đó là tính **testability**, không phải RT.

## 33. Quy trình refactor bằng suy luận đẳng thức

Khi muốn thay một biểu thức lặp bằng biến trung gian hoặc tách hàm:

1. **Viết rõ miền hợp lệ**: kiểu dữ liệu, nullability, overflow, các điều kiện đặc biệt.
2. **Liệt kê quan sát**: giá trị, exception, mutation, I/O, identity, thứ tự.
3. **Kiểm tra phụ thuộc** của biểu thức: nó có nhận đủ input không?
4. **Kiểm tra số lần và thứ tự đánh giá**: có thay từ hai lần thành một lần, hoặc từ không chạy thành chạy không?
5. **Kiểm tra dữ liệu mutable**: các lời gọi có thật sự dùng cùng snapshot không?
6. **Áp dụng phép biến đổi có luật**: substitution, composition, CSE, `map`, `flatMap`.
7. **Đưa hiệu ứng ra boundary** khi cần để làm vùng áp dụng luật rõ hơn.
8. **Viết test đối chiếu** đầu ra và hiệu ứng, gồm ca biên.
9. **Đo hiệu năng riêng** nếu mục tiêu là tối ưu CPU/bộ nhớ.
10. **Giữ nguyên hợp đồng** với caller và những hệ thống ngoài.

```mermaid
flowchart TD
    A["Biểu thức lặp / code khó suy luận"] --> B{"Có phụ thuộc ẩn hoặc I/O?"}
    B -->|Có| C["Tách effect ở boundary hoặc mô hình hóa"]
    B -->|Không| D["Kiểm tra miền và ngữ nghĩa"]
    C --> D
    D --> E{"Có giữ quan sát khi thay thế?"}
    E -->|Không| F["Đổi thiết kế / giữ cách đánh giá"]
    E -->|Có| G["Tái cấu trúc theo luật đẳng thức"]
    G --> H["Kiểm thử giá trị và hiệu ứng"]
    H --> I["Đo performance nếu cần"]
```

**Nếu một phép viết lại không giữ identity, exception hoặc side effect theo hợp đồng**, đừng cố ép nó là một đẳng thức bằng cách bỏ qua những quan sát ấy.

## 34. Những lỗi lập luận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Cùng giá trị trả về là RT.” | Cần xét I/O, mutation, exception và các quan sát liên quan. |
| “Deterministic thì chắc chắn pure.” | Có thể luôn trả `42` nhưng vẫn ghi log/DB. |
| “`static` là pure.” | `static` vẫn có thể đọc clock/DB hoặc sửa global state. |
| “Lambda là hàm toán học.” | Lambda Java có thể capture mutable state hoặc gọi I/O. |
| “`final` nghĩa toàn bộ object bất biến.” | `final` không deep-immutable các tham chiếu. |
| “Hai lời gọi cùng tham số chữ nghĩa là cùng input.” | Object đầu vào có thể đã mutate giữa hai lần. |
| “RT nghĩa cùng object reference.” | RT là tương đương ngữ nghĩa, không mặc định `==`. |
| “`new` không ảnh hưởng tới quan sát.” | Allocation identity có thể được quan sát bằng `==`. |
| “Có thể thay mọi biểu thức bằng một hằng số.” | Chỉ khi hằng số là kết quả tương đương trên miền/ngữ cảnh hợp lệ. |
| “Hàm thuần luôn tính nhanh.” | Hàm thuần có thể rất tốn CPU/bộ nhớ; RT hỗ trợ tối ưu có điều kiện. |
| “Memoization luôn an toàn.” | Cache cần input ổn định, key đúng, policy freshness/concurrency. |
| “`Supplier` tự memoized.” | `get()` thường thực thi lại phép tính mỗi lần gọi. |
| “Pure function cho phép đổi thứ tự mọi bước.” | Composition có tính kết hợp nhưng không giao hoán nói chung. |
| “Luật số thực toán học luôn đúng với double.” | Floating-point rounding có thể phá tính kết hợp. |
| “Mọi exception đều làm hàm hoàn toàn không thuần.” | Phụ thuộc mô hình; phải nêu miền và ngữ nghĩa lỗi. |
| “Không có side effect nghĩa luôn kết thúc.” | Divergence vẫn là một khả năng riêng. |
| “`Optional.map` đúng mọi luật với hàm trả null.” | Java Optional có xử lý null đặc thù; cần ràng buộc miền callback. |
| “`Stream.map` chắc chắn gọi callback cho mọi phần tử.” | Một số tối ưu/terminal có thể bỏ qua đánh giá không cần thiết. |
| “Functional core loại bỏ nhu cầu transaction.” | Core ra quyết định, boundary vẫn phải xử lý concurrency và nhất quán. |
| “Test cùng input hai lần là chứng minh RT.” | Có thể bỏ lọt side effect ẩn; cần review và test hợp đồng rộng hơn. |

## 35. Bài tập áp dụng phép thế và lời giải mẫu

### Bài 1. Tính biểu thức thuần bằng phép thế

Cho:

```java
static int square(int n) {
    return n * n;
}

int result = square(4) + square(2);
```

Hãy viết các bước thay thế.

**Lời giải:**

```text
square(4) + square(2)
= (4 * 4) + (2 * 2)
= 16 + 4
= 20
```

Trong miền số đang xét, cả hai lời gọi chỉ phụ thuộc đối số và không có tác dụng phụ.

### Bài 2. Hai biểu thức cùng trả số nhưng có RT như nhau không?

```java
static int number() {
    System.out.println("Called");
    return 5;
}
```

So `number() + number()` với `5 + 5`.

**Lời giải:** Cùng giá trị số `10`, nhưng chương trình đầu **in hai dòng**, chương trình sau không in. Vì console là quan sát có ý nghĩa, chúng không tương đương về hành vi.

### Bài 3. Phép tăng dùng chung phá phép thế thế nào?

Giả sử `counter = 0`:

```java
static int next() {
    return ++counter;
}

int a = next() + next();
```

Nếu đánh giá tuần tự trái sang phải, `a` là bao nhiêu? Có thể thay cả hai lời gọi bằng cùng một `1` không?

**Lời giải:** Lời gọi đầu trả `1`, lời gọi sau trả `2`, nên `a = 3` và `counter = 2`. Thay bằng `1 + 1` tạo `2` và không thực hiện hai lần mutation; không tương đương.

### Bài 4. “Chỉ đọc” có đủ để thuần không?

```java
static long ageInMillis(long createdAtMillis) {
    return System.currentTimeMillis() - createdAtMillis;
}
```

**Lời giải:** Không. Hàm đọc đồng hồ hệ thống, nên cùng `createdAtMillis` tại hai thời điểm có thể trả khác.

Một cách tách:

```java
static long ageInMillis(
    long createdAtMillis,
    long nowMillis
) {
    return nowMillis - createdAtMillis;
}
```

Caller lấy `nowMillis` ở boundary. Cần cân nhắc tràn `long`/miền giá trị khi hợp đồng thời gian đòi hỏi.

### Bài 5. Đọc số dư từ DB có thể memoize như hàm thuần không?

```java
long balance = repository.currentBalance(accountId);
```

**Lời giải:** Không nên coi `currentBalance(accountId)` là phép tính thuần nếu số dư có thể thay đổi. Cache chỉ hợp lý với **chính sách freshness, version, invalidation và consistency** được xác định. Có thể đưa số dư đã đọc thành **snapshot** rồi dùng hàm thuần để quyết định một bước nghiệp vụ cụ thể.

### Bài 6. Không mutate nhưng input mutable thì sao?

```java
static int size(List<Integer> list) {
    return list.size();
}
```

Cùng tham chiếu `list` được truyền hai lần, nhưng một thread khác thêm phần tử giữa hai lần gọi.

**Lời giải:** Kết quả có thể khác vì **trạng thái của object đầu vào thay đổi**. Muốn suy luận theo giá trị, cần snapshot/immutability hoặc đồng bộ thích hợp. Chữ ký không tự bảo đảm rằng “cùng reference” nghĩa là “cùng giá trị”.

### Bài 7. Alias có nghĩa là gì?

```java
List<String> a = new ArrayList<>();
List<String> b = a;

b.add("X");
System.out.println(a.size());
```

**Lời giải:** In `1`. `a` và `b` là hai tên giữ **cùng reference**. Sửa qua `b` làm kết quả quan sát qua `a` thay đổi.

### Bài 8. So `==` có phải so nghĩa của giá trị?

```java
String a = new String("hello");
String b = new String("hello");
```

Hãy cho biết `a == b` và `a.equals(b)`.

**Lời giải:** `a == b` là `false`, còn `a.equals(b)` là `true`. Hai chuỗi có cùng nội dung nhưng khác identity reference. Khi áp dụng phép thế trong Java, cần biết liệu caller quan sát **nội dung** hay **identity**.

### Bài 9. Có nên hoán đổi hai hàm thuần?

```java
static int addOne(int n) { return n + 1; }
static int twice(int n) { return n * 2; }
```

Với `n=3`, so `twice(addOne(n))` và `addOne(twice(n))`.

**Lời giải:**

```text
twice(addOne(3)) = twice(4) = 8
addOne(twice(3)) = addOne(6) = 7
```

Hai hàm đều có thể thuần nhưng **không giao hoán**. Tính kết hợp của composition không cho phép đổi thứ tự áp dụng.

### Bài 10. CSE khi nào an toàn?

```java
int x = cube(4) + cube(4);
```

Trong đó `cube` là một hàm thuần có kết quả hợp lệ.

**Lời giải:** Có thể viết:

```java
int part = cube(4);
int x = part + part;
```

để giảm số lần tính nếu không có khác biệt có ý nghĩa về hiệu ứng và miền. Không được tự áp tối ưu tương tự với `nextId()` hoặc `System.currentTimeMillis()`.

### Bài 11. Eager và lazy có cùng số lần thực hiện không?

```java
Optional<String> existing = Optional.of("A");

String a = existing.orElse(expensiveFallback());
String b = existing.orElseGet(() -> expensiveFallback());
```

Giả định `expensiveFallback()` có một lần ghi log khi chạy. Mỗi biểu thức gọi fallback mấy lần?

**Lời giải:** `orElse(...)` **đánh giá fallback** để truyền làm đối số, nên chạy một lần dù Optional có giá trị. `orElseGet(...)` không chạy supplier vì Optional đã có giá trị. Cả hai cùng trả `"A"` nhưng **khác tác dụng phụ**.

### Bài 12. Lazy có mặc định memoized không?

```java
Supplier<Integer> supplier =
    () -> expensivePureCalculation();

int x = supplier.get();
int y = supplier.get();
```

**Lời giải:** Không. Supplier thường gọi lại phép tính hai lần. Nếu muốn chia sẻ kết quả, cần chủ động tính trước hoặc dùng memoization với chính sách phù hợp. Các giá trị `x` và `y` có thể bằng nhau dù chi phí thực hiện xảy ra hai lần.

### Bài 13. Nêu một phản ví dụ số thực

Cho:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;
```

Tại sao `(a+b)+c` khác `a+(b+c)`?

**Lời giải:** Phép cộng dấu phẩy động làm tròn ở các bước trung gian. Trường hợp này vế trái là `1.0`, vế phải là `0.0`. Đây là **khác ngữ nghĩa số học máy**, không phải do tác dụng phụ.

### Bài 14. Ngữ cảnh lambda cần tránh capture gì?

Xét:

\[
(\lambda x.\lambda y.x+y)(y)
\]

Tại sao không thể thế đơn giản thành `λy.y+y`?

**Lời giải:** Tên `y` ở đối số vốn **tự do**, nhưng phép thế máy móc khiến nó bị lambda bên trong bắt giữ. Cần *alpha-renaming* tên biến liên kết, cho kết quả tương đương `λz.y+z` với `z` mới.

### Bài 15. Với đầu vào không hợp lệ, phép thế có được phát biểu tùy ý?

```java
static int hundredOver(int x) {
    return 100 / x;
}
```

Có thể kết luận `hundredOver(x) ≃ 100 / x` cho mọi `x`?

**Lời giải:** Ở mức mở rộng thân hàm, hai biểu thức mô tả cùng phép toán Java trong cùng ngữ cảnh đánh giá. Nhưng không thể kết luận **luôn có một giá trị số** để thay thế: `x=0` ném `ArithmeticException`. Khi suy luận bằng **giá trị trả về thường**, nên giới hạn miền `x != 0` hoặc mô hình hóa thất bại bằng kiểu kết quả.

### Bài 16. Không kết thúc có thể thay bằng kết quả giả không?

```java
static int loopForever() {
    while (true) {}
}
```

Có thể thay `loopForever()` bằng `0` trong một lời gọi eager không?

**Lời giải:** Không. Lời gọi ban đầu không kết thúc; thay bằng `0` làm chương trình có thể hoàn tất. Liveness là một quan sát quan trọng.

### Bài 17. RT trong Stream có yêu cầu gì ở callback?

```java
List<Integer> result = numbers.parallelStream()
    .map(n -> n * n)
    .collect(Collectors.toList());
```

Cần giả định gì để suy luận độc lập với lịch xử lý?

**Lời giải:** Nguồn ổn định/non-interfering; mapper không mutate shared state và chỉ phụ thuộc `n`; không có phụ thuộc ẩn vào thứ tự thread; phép biến đổi hợp đồng với kiểu số và giá trị được quan sát. `parallel` không tự biến một callback có I/O thành thuần.

### Bài 18. Functor composition và `null`

Cho:

```java
Function<String, String> f = s -> null;

Function<String, String> g =
    s -> s == null ? "fallback" : s;
```

So `Optional.of("x").map(f).map(g)` với `Optional.of("x").map(f.andThen(g))`.

**Lời giải:** Vế trái là `Optional.empty()`, vế phải là `Optional.of("fallback")` (in ra `Optional[fallback]`). `Optional.map` biến output `null` thành empty, nên cần **giới hạn miền callback** khi áp dụng luật Functor tổng quát.

### Bài 19. Vì sao `flatMap` làm suy luận qua các bước dễ hơn?

Cho:

```java
Optional<String> rawId = Optional.of("5");
```

Một hàm `parsePositive : String -> Optional<Integer>` và `findUser : Integer -> Optional<User>`.

**Lời giải:**

```java
Optional<User> user = rawId
    .flatMap(MyClass::parsePositive)
    .flatMap(MyClass::findUser);
```

`MyClass` là lớp giả định chứa hai phương thức trên. Nếu bước trước trả `empty`, bước sau không chạy. Cách hợp thành phản ánh **luật nối các phép tính có thể vắng mặt**, thay vì tạo `Optional<Optional<T>>`.

### Bài 20. Kiểm thử kết quả hai lần có chứng minh thuần không?

```java
assertEquals(calculate(5), calculate(5));
```

**Lời giải:** Không. `calculate` có thể ghi file, tăng metrics hoặc đọc dữ liệu ngoài nhưng vẫn trả cùng số. Cần kiểm tra/thiết kế phụ thuộc, side effects, dữ liệu mutable và miền hợp đồng; unit test giá trị chỉ là một mảnh bằng chứng.

### Bài 21. Locale mặc định có thể tạo phụ thuộc ẩn không?

```java
static String normalize(String name) {
    return name.toLowerCase();
}
```

**Lời giải:** `String.toLowerCase()` không đối số phụ thuộc **default locale** của JVM; thay đổi locale môi trường có thể đổi kết quả cho một số ký tự. Nếu muốn chính sách chuẩn hóa không phụ thuộc default locale, cân nhắc:

```java
static String normalize(String name) {
    return name.toLowerCase(java.util.Locale.ROOT);
}
```

Điều này vẫn đòi hợp đồng rõ về Unicode/case mapping, nhưng loại được một phụ thuộc môi trường thường gặp.

### Bài 22. Phân tích một use case tính giá có IO

Một chương trình:

```text
1. Đọc giá từ database.
2. Tính số tiền = giá × số lượng.
3. Ghi kết quả vào database.
```

Hãy phân chia shell/core.

**Lời giải:** Bước 1 và 3 là hiệu ứng ở **imperative shell**. Bước 2 có thể là hàm thuần `subtotal(price, quantity)` với input tường minh. Shell phải giữ transaction, bảo đảm giá/số lượng hợp lệ và kiểm soát thay đổi đồng thời nếu nghiệp vụ yêu cầu.

### Bài 23. Hai giá trị bằng nhau nhưng object khác reference

Một phương thức tạo hai value object `Money` mới có cùng `cents`. Tại sao dùng `==` làm test “pure function” có thể thất bại?

**Lời giải:** Nếu mỗi lần trả object mới, `==` thường là `false` vì khác identity. Kiểm thử theo dữ liệu có thể dùng `equals` đúng. Tuy nhiên nếu client **có quyền quan sát identity** và phụ thuộc vào đó, việc thay hai lần cấp phát bằng một instance cũng có thể đổi hành vi; cần nêu phạm vi tương đương.

### Bài 24. Memoization và input thay đổi

Một cache nhớ `getLatestPrice(sku)` cho đến khi ứng dụng khởi động lại. Giá thật có thể đổi trong ngày. Có nên tuyên bố cached lookup tương đương mọi lần gọi live lookup không?

**Lời giải:** Không. Sự thay đổi nguồn ngoài làm phép lookup không có RT theo riêng `sku`. Cần hợp đồng snapshot/version/freshness, thời gian hết hạn hoặc invalidation. Cache có thể là quyết định **nghiệp vụ/hiệu năng được chấp nhận**, không phải phép thế tự do cho mọi trạng thái.

## 36. Checklist phân tích tính trong suốt tham chiếu

Khi đánh giá một biểu thức hoặc muốn tái cấu trúc bằng phép thế, hãy tự hỏi:

1. **Đang xét biểu thức nào?** `f(x)`, `map(f)`, `new Value(...)`, một command hay cả use case?
2. **Đầu vào nào quyết định kết quả?** Có phụ thuộc ẩn vào giờ, random, DB, locale, timezone, cấu hình?
3. **Các object đầu vào có thực sự ổn định không?** Hay đang thay đổi qua alias, thread khác hoặc mutable field?
4. **Có side effect quan sát được không?** File, console, metrics, audit, network, DB hoặc mutation?
5. **Có reference identity quan sát được không?** Caller có so `==` hoặc dựa trên identity?
6. **Có exception trong miền đang xét không?** Loại exception và thời điểm phát sinh có thể thay đổi?
7. **Có nontermination, blocking hoặc timeout không?** Việc xóa/trì hoãn biểu thức có đổi liveness không?
8. **Đang sử dụng ngữ nghĩa số nào?** `int` overflow, `Math.addExact`, `double`, `BigDecimal`, rounding?
9. **Phép thế có hợp lệ về scope không?** Có variable capture hoặc shadowing gây đổi nghĩa?
10. **Có làm đổi số lần đánh giá không?** Từ hai lời gọi thành một lần, hay ngược lại?
11. **Có làm đổi thứ tự đánh giá không?** Java eager, lazy `Supplier`, Stream, short-circuit?
12. **Kết quả được so bằng gì?** `equals`, field, logs, state mới, dữ liệu lỗi, identity?
13. **Có cần mô hình hóa hiệu ứng thành giá trị không?** Ví dụ `(newState, result)` hoặc `Result<T,E>`?
14. **Có nên đọc nguồn ngoài ở boundary trước không?** Dùng snapshot thay vì để core tự truy vấn?
15. **Có thể đưa thời gian/random/config thành đối số không?** Để quyết định tái lập được?
16. **Hàm bậc cao có nhận callback thuần theo hợp đồng không?** Hay callback ghi I/O?
17. **Khi áp dụng Functor/Monad, callback có tuân miền và luật không?** `null`, exception có làm sai phép hợp thành?
18. **Có dùng cache không?** Key, lifetime, invalidation, concurrency, mutable output đã được giải quyết?
19. **Có lạm dụng `get()`/`peek`/`forEach` cho side effect cần chạy đúng một lần không?** Nếu có, phải tách luồng thực thi.
20. **Đã đối chiếu cả kết quả và hiệu ứng chưa?** Một test bằng giá trị không chứng minh thiếu side effect.
21. **Có bất biến giữ invariant nghiệp vụ không?** Value object có hợp đồng input hợp lệ và kết quả rõ?
22. **Có được phép tối ưu không?** CSE, memoization hoặc parallelization có giữ ngữ nghĩa và giới hạn tài nguyên?
23. **Đã tách chi phí hiệu năng khỏi sự đúng sai chức năng chưa?** Một phép thế đúng về giá trị vẫn có thể đổi thời gian chạy.
24. **Có ràng buộc transaction và concurrency không?** Pure core không bảo đảm dữ liệu ngoài còn đúng lúc ghi.
25. **Có thể giải thích một bước bằng phép thế cụ thể không?** Nếu không, hãy xác định phần phụ thuộc/hiệu ứng chưa rõ.

## 37. Tổng kết: dùng phép thế như một phép thử thiết kế

Có thể nhớ bài bằng ba câu hỏi:

**Câu 1 — Tôi có thể thay biểu thức bằng kết quả của nó không?** Nếu không, hãy hỏi điều gì bị mất: console, mutation, thời gian, lỗi, identity, thứ tự hay kết thúc.

**Câu 2 — Kết quả phụ thuộc những gì?** Nếu phụ thuộc vào clock, database, random hoặc object mutable, hãy đưa những dữ liệu cần thiết thành input tường minh hoặc tách hành động có hiệu ứng ra boundary.

**Câu 3 — Tôi đang giữ tương đương ở mức nào?** Một phép biến đổi có thể giữ **giá trị** nhưng đổi **hiệu năng**; có thể giữ **nội dung object** nhưng đổi **identity**; hoặc giữ output trên miền hợp lệ nhưng đổi **exception** ngoài miền. Phải viết rõ phạm vi tuyên bố.

**Kết luận:** **Tính trong suốt tham chiếu** không đơn giản là một khẩu hiệu “viết hàm không đổi biến”. Nó là **tiêu chuẩn cho phép thế biểu thức mà không làm đổi ngữ nghĩa quan sát được**, giúp lập trình hàm có cơ sở để chia nhỏ, hợp thành, tái cấu trúc và kiểm thử phép tính. **Pure function** và **dữ liệu bất biến** làm điều kiện ấy dễ đạt hơn; **lazy evaluation, higher-order function, Functor/Monad** mở rộng khả năng hợp thành nhưng không tự xóa side effect. Trong Java và các hệ thống thực, phải xét thêm object identity, exception, overflow, concurrency và vòng đời I/O. Khi biết **đưa tác dụng phụ tới ranh giới và giữ phép biến đổi bên trong rõ đầu vào/đầu ra**, ta có thể suy luận về chương trình bằng các bước thay thế dễ kiểm tra, thay vì phải nhớ toàn bộ lịch sử thay đổi của thế giới xung quanh.
