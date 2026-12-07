# Hàm thuần (pure function): kết quả phụ thuộc đầu vào và không gây tác dụng phụ

Một trong những ý tưởng nền tảng của **lập trình hàm** (*functional programming*) là viết chương trình bằng các phép biến đổi giá trị có thể suy luận độc lập. Khi đọc `calculateTotal(items, discount)`, lý tưởng là ta biết kết quả từ các đối số và quy tắc tính toán, không cần biết trước đó chương trình đã gọi những API nào, dữ liệu trong cache vừa đổi ra sao hay đồng hồ hệ thống đang chỉ mấy giờ.

Đó là tinh thần của **hàm thuần** (*pure function*). Một hàm được xem là thuần trong phạm vi hợp đồng quan sát đã xác định khi:

1. **Giá trị kết quả chỉ phụ thuộc vào giá trị các đầu vào được cung cấp**: cùng đầu vào hợp lệ, cùng kết quả theo ngữ nghĩa, không phụ thuộc trạng thái ngoài ẩn.
2. **Không gây tác dụng phụ quan sát được**: việc gọi hàm không thay đổi trạng thái thuộc bên ngoài phép tính, không phát sinh I/O hoặc tương tác ngoài ý muốn.

```java
static int square(int x) {
    return x * x;
}

System.out.println(square(3)); // 9
System.out.println(square(3)); // 9
```

`square` nhận một `int`, tính toán và trả về một `int`, không chỉnh sửa trạng thái nào ngoài lời gọi. Trái lại, một hàm vừa tính toán vừa ghi log, sửa biến toàn cục hoặc đọc giá trị từ database không còn là phép ánh xạ chỉ dựa trên đối số theo nghĩa trên.

Bài học thuộc chương **Tính thuần khiết** của module **FUNCTIONAL_PROGRAMMING**. Nó tạo nền tảng cho các chủ đề khác: dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, suy luận về side effect và cách vận dụng những kiểu như Functor/Monad. Trọng tâm ở đây là **hiểu hợp đồng của hàm thuần ở cấp ngôn ngữ và thiết kế**, không phải tuyệt đối hóa một cú pháp hay khuyến khích loại bỏ mọi hoạt động I/O khỏi ứng dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu **hai điều kiện** để một hàm được xem là thuần: phụ thuộc đầu vào và không có side effect quan sát được.
2. Phân biệt tính **thuần** với **tính xác định** (*determinism*) và với việc “không dùng setter”.
3. Nhận diện việc đọc đồng hồ, ngẫu nhiên, biến toàn cục, tệp, database và cấu hình ẩn cũng làm kết quả phụ thuộc môi trường.
4. Giải thích **tính thay thế biểu thức** (*referential transparency*) và giới hạn của nó trong Java với object identity.
5. Phân biệt đột biến trạng thái **cục bộ không rò rỉ** với đột biến dữ liệu có thể quan sát từ bên ngoài.
6. Hiểu vai trò của dữ liệu bất biến, defensive copy và ownership khi thiết kế hàm thuần.
7. Tách phép tính thuần khỏi I/O, logging, thời gian, random và thao tác lưu trữ bằng ranh giới rõ ràng.
8. Biểu diễn vắng mặt/lỗi bằng giá trị kết quả hoặc exception theo hợp đồng, không che giấu lỗi trong nhánh không rõ nghĩa.
9. Hợp thành các phép biến đổi thuần bằng method, lambda, `Function`, `Stream.map` và `flatMap`.
10. Viết kiểm thử JUnit cho tính xác định, không sửa đối số và các thuộc tính cơ bản.
11. Biết khi nào có thể dùng memoization, xử lý song song hoặc trì hoãn đánh giá, và vì sao chúng vẫn cần điều kiện riêng.
12. Đưa ra quyết định thực dụng: giữ lõi hàm thuần ở nơi có lợi, **quản lý hiệu ứng có chủ đích** ở ranh giới ứng dụng.

## 2. Định nghĩa bằng mô hình toán học

Ở góc nhìn toán học, một hàm được ký hiệu:

\[
f:A\rightarrow B
\]

Mỗi giá trị \(a\in A\) được ánh xạ thành một kết quả \(b\in B\) theo quy tắc cố định.

Với một hàm thuần lý tưởng, ta có thể coi:

\[
f(a)=b
\]

và thay lời gọi `f(a)` bằng `b` ở những nơi tương thích mà **ý nghĩa quan sát được của chương trình không đổi**.

Một hàm Java gần với mô hình ấy:

```java
static long calculateArea(long width, long height) {
    if (width < 0 || height < 0) {
        throw new IllegalArgumentException("Negative dimension");
    }
    return Math.multiplyExact(width, height);
}
```

Với hai đối số hợp lệ, kết quả chỉ dựa trên `width`, `height`. Không có thay đổi trạng thái ngoài. Ví dụ này có chính sách ném exception đối với đầu vào sai hoặc tràn số; ta sẽ phân biệt **tính thuần theo miền hợp lệ** và cách xử lý lỗi ở phần sau.

### Mô hình hàm có trạng thái ẩn

Một phép tính dựa trên biến global hoặc trạng thái ngoài có thể mô hình hóa gần hơn bằng:

\[
g(a,S)=(b,S')
\]

Trong đó `S` là trạng thái hệ thống lúc gọi và `S'` là trạng thái sau khi gọi.

Nếu `g` **đọc** trạng thái ngoài để quyết định `b`, cùng `a` có thể cho hai kết quả khác nhau khi `S` thay đổi. Nếu `g` **ghi** ra trạng thái ngoài, nó còn tạo tác dụng phụ `S'≠S`.

Tách trạng thái thành đối số tường minh:

\[
h(a,S)=b
\]

có thể giúp phần **tính toán** trở nên thuần, miễn là `S` được biểu diễn bằng giá trị bất biến trong hợp đồng và bản thân hàm không gây hiệu ứng quan sát được.

## 3. Ví dụ đầu tiên: thuần và không thuần

### Hàm thuần

```java
static int applyPercentDiscount(int price, int percent) {
    if (price < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid discount");
    }
    return price - (price * percent / 100);
}
```

Với `price=200` và `percent=10`, hàm trả `180`. Không gọi database, không sửa biến nào ngoài và không phụ thuộc thời gian.

**Lưu ý số học:** biểu thức nhân `int` có thể tràn trước khi chia. Ví dụ minh họa hợp đồng tính toán cơ bản; với dữ liệu tiền thật, phải chọn miền giá trị và kiểu số/kiểm tra tràn phù hợp. Một hàm có thể **thuần nhưng vẫn sai nghiệp vụ**.

### Hàm không thuần vì ghi state ngoài

```java
final class CartCounter {
    static int totalCalls = 0;

    static int calculate(int price, int percent) {
        totalCalls++; // Side effect.
        return price - price * percent / 100;
    }
}
```

Mỗi lần gọi, `totalCalls` đổi. Dù phần kết quả số học có thể giống nhau với cùng đối số, lời gọi tạo **thay đổi trạng thái quan sát được**.

### Hàm không thuần vì đọc state ngoài

```java
final class DiscountPolicy {
    static int currentPercent = 10;

    static int calculate(int price) {
        return price - price * currentPercent / 100;
    }
}
```

Cùng `price=200`, kết quả thay đổi khi `currentPercent` bị sửa từ `10` sang `20`. Dữ liệu ảnh hưởng kết quả không hiện trong chữ ký `calculate(int price)`.

Chuyển thành hàm thuần rõ đầu vào:

```java
static int calculate(int price, int percent) {
    return price - price * percent / 100;
}
```

Giờ caller phải cung cấp `percent`. Phần lấy chính sách chiết khấu hiện hành vẫn có thể có hiệu ứng, nhưng được đặt ở ngoài phép tính.

## 4. Hai điều kiện là độc lập

Một hàm có thể **luôn trả cùng giá trị** nhưng vẫn không thuần vì tạo side effect.

```java
static int alwaysTen() {
    System.out.println("Vừa được gọi");
    return 10;
}
```

`alwaysTen()` luôn trả `10`, nhưng mỗi lần gọi ghi thêm một dòng ra console. Nếu thay hai lời gọi bằng literal `10`, số dòng in ra sẽ thay đổi. Vì thế không có tính thay thế biểu thức đầy đủ.

Ngược lại, một hàm có thể **không ghi gì** nhưng vẫn không thuần vì đọc giá trị bên ngoài:

```java
static long currentTime() {
    return System.currentTimeMillis();
}
```

Không có mutation do hàm tạo ra, nhưng kết quả không chỉ phụ thuộc đối số; nó phụ thuộc đồng hồ hệ thống tại thời điểm gọi.

| Trường hợp | Kết quả chỉ do input? | Không side effect? | Thuần? |
| --- | --- | --- | --- |
| `square(4)` với `int` | Có | Có | Có |
| Hàm trả `10` rồi in log | Có | Không | Không |
| Hàm đọc thời gian hiện tại | Không | Có đối với việc đọc đơn thuần | Không |
| Hàm đọc và tăng counter global | Không | Không | Không |
| Hàm nhận `price` và `percent`, trả giá mới | Có theo miền hợp lệ | Có | Có |
| Hàm sửa `List` được truyền vào | Có thể tính ra kết quả xác định | Không | Không |

**Không có tác dụng phụ** và **đầu ra phụ thuộc duy nhất vào input** đều phải được xét. Kiểm tra một điều kiện không tự chứng minh điều kiện còn lại.

## 5. Tính thay thế biểu thức (*referential transparency*)

Một biểu thức có tính thay thế khi có thể thay nó bằng giá trị kết quả mà không làm thay đổi hành vi được hợp đồng coi là quan sát được.

```java
static int twice(int x) {
    return x * 2;
}

int a = twice(5) + twice(5);
int b = 10 + 10;
```

Nếu `twice` thuần, `a` và `b` tương đương về kết quả số học. Đây là cơ sở để suy luận cục bộ, tối ưu tính toán và tái sử dụng kết quả.

### Ví dụ phá tính thay thế vì side effect

```java
static int nextCounter() {
    return Counter.next();
}
```

Giả sử `Counter.next()` tăng và trả counter toàn cục. Khi viết:

```java
int result = nextCounter() + nextCounter();
```

ta không thể thay hai lời gọi bằng một giá trị duy nhất mà bảo toàn số lần cập nhật counter và kết quả. Đây là ví dụ điển hình về **phụ thuộc thứ tự thực thi**.

### Giới hạn Java: object identity và quan sát khác giá trị

Xét hàm:

```java
record Point(int x, int y) {}

static Point origin() {
    return new Point(0, 0);
}
```

Mỗi lời gọi có thể tạo **một object khác về tham chiếu** dù bằng nhau về `equals`:

```java
Point p = origin();
Point q = origin();

System.out.println(p.equals(q)); // true
// Không được đòi p == q là true.
```

Nếu caller dựa vào `==`, `System.identityHashCode`, monitor lock hoặc thông tin identity, thay lời gọi bằng một object đã có **có thể làm khác hành vi quan sát được**. Khi áp dụng lý luận hàm thuần vào Java, ta thường xác định **tương đương theo giá trị và hợp đồng miền**, đồng thời tránh dùng identity tham chiếu như ý nghĩa nghiệp vụ của value object.

Không khẳng định mọi đoạn Java tạo object mới đều thỏa referential transparency *tuyệt đối* dưới mọi cách quan sát mà ngôn ngữ cho phép. Sự chính xác này quan trọng khi phân tích aliasing, cache và concurrency.

## 6. Đọc biến bên ngoài cũng có thể phá tính thuần

Nhiều người chỉ tìm `set`, `add` hoặc `++` để phát hiện side effect. Nhưng **phụ thuộc vào giá trị ẩn** cũng là rủi ro.

```java
final class TaxConfig {
    static double rate = 0.08;

    static double withTax(double subtotal) {
        return subtotal * (1.0 + rate);
    }
}
```

`withTax(100.0)` có thể cho kết quả khác nếu `rate` thay đổi ở nơi khác. Chữ ký không cho người đọc thấy `rate` là một input của phép tính.

Thay bằng:

```java
static double withTax(double subtotal, double rate) {
    return subtotal * (1.0 + rate);
}
```

Phép tính giờ nhận đủ đầu vào cần thiết; caller chịu trách nhiệm lấy giá trị cấu hình ở ranh giới. Với số tiền chính xác nên dùng kiểu số/đơn vị phù hợp, ví dụ `BigDecimal`, không mặc định `double`.

### Trạng thái đọc có thể ẩn trong instance field

```java
final class PriceCalculator {
    private int rate;

    PriceCalculator(int rate) {
        this.rate = rate;
    }

    int calculate(int price) {
        return price + price * rate / 100;
    }

    void changeRate(int rate) {
        this.rate = rate;
    }
}
```

`calculate` không ghi gì, nhưng receiver `this` có state có thể thay đổi. Cùng tham số `price` nhưng sau `changeRate` có thể nhận kết quả khác.

Một instance **bất biến** với field `final`, tất cả thành phần bất biến và constructor kiểm tra hợp lệ có thể là một cách cố định dependency rõ trong object. Nhưng phải xem **toàn bộ graph được tham chiếu**, không chỉ riêng từ khóa `final`.

## 7. Dữ liệu bất biến hỗ trợ hàm thuần

Khi truyền một `List` có thể sửa, hàm có thể thấy hai trạng thái khác nhau ở hai lần gọi với cùng **tham chiếu**:

```java
import java.util.ArrayList;
import java.util.List;

static int total(List<Integer> values) {
    return values.stream().mapToInt(Integer::intValue).sum();
}

List<Integer> mutable = new ArrayList<>(List.of(2, 3));

System.out.println(total(mutable)); // 5
mutable.add(10);
System.out.println(total(mutable)); // 15
```

`total` không trực tiếp sửa `mutable`, nhưng đầu vào **về mặt giá trị đã đổi**. Không nên dựa vào việc cùng object reference là cùng input theo định nghĩa hàm toán học.

### Làm rõ hợp đồng

- Caller cung cấp một `List` không bị sửa trong thời gian gọi.
- Hoặc hàm nhận **snapshot bất biến**.
- Hoặc áp dụng giao thức ownership/đồng bộ để không có mutation cạnh tranh.
- Nếu chỉ cần tính một lượt và không giữ reference, việc caller truyền mutable list có thể được chấp nhận với hợp đồng không sửa đồng thời.

```java
List<Integer> stable = List.copyOf(mutable);

System.out.println(total(stable)); // 15
mutable.add(20);
System.out.println(total(stable)); // 15
```

`List.copyOf` bảo vệ **cấu trúc** danh sách; nó không deep-copy các object phần tử. Ví dụ trên dùng `Integer` là immutable nên kết quả có thể coi là snapshot giá trị trong phạm vi này.

## 8. `final` không đồng nghĩa bất biến sâu

```java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();
names.add("An"); // Hợp lệ.
```

`final` chỉ ngăn gán lại `names`, không ngăn `add` hoặc `clear`.

Ngay cả record:

```java
record Team(List<String> members) {}

List<String> source = new ArrayList<>(List.of("An"));
Team team = new Team(source);

source.add("Bình");
System.out.println(team.members()); // [An, Bình]
```

Record component tham chiếu có final field nhưng list bên trong vẫn mutable.

Một record có phòng vệ cấu trúc:

```java
import java.util.List;
import java.util.Objects;

record Team(List<String> members) {
    Team {
        members = List.copyOf(
            Objects.requireNonNull(members, "members")
        );
    }
}
```

`List.copyOf` giữ cấu trúc danh sách không sửa được, còn `String` là immutable. Nếu phần tử là một JavaBean mutable, cần map từng bean thành value object bất biến; sao chép list ngoài là chưa đủ.

**Hàm thuần dễ thiết kế hơn khi dữ liệu có ngữ nghĩa giá trị ổn định**, nhưng không thể coi mọi object có field final là immutable.

## 9. Hàm không được sửa đối số có thể quan sát được

```java
import java.util.List;

static void sortInPlace(List<Integer> values) {
    values.sort(Integer::compareTo);
}
```

`sortInPlace` đổi thứ tự `values` thuộc caller. Dù không return, nó tạo một hiệu ứng quan sát được.

Thay bằng hàm tạo dữ liệu mới:

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> sortedCopy(List<Integer> input) {
    ArrayList<Integer> copy = new ArrayList<>(input);
    copy.sort(Integer::compareTo);
    return List.copyOf(copy);
}
```

`sortedCopy` tạo một `ArrayList` riêng, sắp xếp **dữ liệu cục bộ**, rồi trả kết quả không sửa được. Với `Integer` bất biến và nguồn không thay đổi trong thời gian gọi, caller có thể so sánh giá trị đầu vào/đầu ra an toàn.

### Một so sánh cụ thể

```java
List<Integer> before = new ArrayList<>(List.of(3, 1, 2));
List<Integer> after = sortedCopy(before);

System.out.println(before); // [3, 1, 2]
System.out.println(after);  // [1, 2, 3]
```

Tạo bản mới không phải lúc nào cũng nhanh nhất, nhưng ở ranh giới API có thể giúp loại bỏ phụ thuộc vào thứ tự thực thi giữa các caller.

## 10. Đột biến nội bộ có phá tính thuần không?

**Không nhất thiết.** Nếu một hàm tạo một cấu trúc mutable cục bộ, dùng nó để tính toán, rồi chỉ trả **giá trị không rò rỉ** và không để side effect quan sát được, ta vẫn có thể xem hàm là thuần **theo giao diện và quan hệ giá trị**.

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squares(List<Integer> xs) {
    ArrayList<Integer> result = new ArrayList<>();

    for (int n : xs) {
        result.add(n * n);
    }

    return List.copyOf(result);
}
```

Bên trong có `result.add(...)`, nhưng `result` là trạng thái mới do hàm sở hữu và không bị lộ trước khi chuyển thành list không sửa được. Với `xs` có giá trị ổn định và `Integer` bất biến, việc gọi hàm không thay đổi trạng thái của caller.

### Cẩn trọng với “không rò rỉ”

Nếu trả trực tiếp `result` dưới dạng mutable list, caller có thể sửa đầu ra. Việc này **không chứng minh hàm đã sửa trạng thái ngoài trong lúc thực thi**, nhưng làm API kém ổn định khi các caller chia sẻ kết quả. Trả snapshot bất biến giúp xây được chuỗi hàm có hợp đồng giá trị dễ suy luận hơn.

Nếu accumulator local tham chiếu tới bean mutable từ input, nó có thể vẫn rò quyền sửa các bean đó. Đừng chỉ nhìn biến cục bộ: xem **đồ thị tham chiếu** và quyền sở hữu.

### Tối ưu cục bộ hợp lý

Trong collector, việc dùng `StringBuilder` hoặc một bộ tích lũy mutable nội bộ có thể giảm object trung gian. **Phần lõi có thể có implementation mệnh lệnh nhưng giao diện mang ngữ nghĩa hàm thuần**. Không phải mọi vòng `for` đều phản lại lập trình hàm.

## 11. Tác dụng phụ (*side effects*) là gì?

Tác dụng phụ là thay đổi hay tương tác được quan sát từ bên ngoài việc trả giá trị của một phép tính.

Các ví dụ:

| Hoạt động trong hàm | Có thể là side effect? | Vì sao |
| --- | --- | --- |
| Thay đổi static field | Có | Ảnh hưởng lần gọi/đối tượng khác |
| Thay đổi list của caller | Có | Caller quan sát thay đổi |
| Ghi log/`System.out.println` | Có | Tác động kênh I/O |
| Ghi tệp, gọi HTTP, cập nhật DB | Có | Tương tác hạ tầng bên ngoài |
| Gửi email, ghi hàng đợi message | Có | Tạo hành động ngoài phép tính |
| Đọc clock hoặc random | Phụ thuộc trạng thái ngoài, nên không thuần | Đầu ra khó xác định chỉ từ args |
| Tạo biến local `int sum` rồi cộng | Không theo hợp đồng giá trị | Mutation không rò ra ngoài |
| Tạo `ArrayList` cục bộ rồi trả copy bất biến | Không nhất thiết | Có thể thuần theo API nếu không rò |
| Ném exception | Cần định nghĩa chính sách lỗi | Xem phần về partial functions/validation |
| Tạo object immutable mới | Không tự là side effect miền | Nhưng identity có thể quan sát trong Java |

### Đọc không phải lúc nào là ghi, nhưng vẫn là dependency ẩn

Việc đọc database có thể không sửa database, song kết quả thay đổi theo trạng thái DB. Theo định nghĩa hai điều kiện, **đọc I/O trực tiếp trong một hàm làm kết quả không thuần**, kể cả đó là truy vấn “read-only”.

Đôi khi một hệ thống phân loại side effect rộng hơn bao gồm cả việc **phụ thuộc môi trường và tương tác I/O**, không chỉ việc làm thay đổi state. Để tránh nhầm, hãy luôn hỏi **cả hai điều kiện** của bài: đầu ra có chỉ dựa trên input không và lời gọi có tạo hiệu ứng nào quan sát được không.

## 12. Logging là side effect dù không đổi kết quả

```java
static int doubleAndLog(int value) {
    System.out.println("Đang nhân đôi " + value);
    return value * 2;
}
```

Hai lần gọi `doubleAndLog(4)` cùng trả `8`, nhưng cũng in hai dòng. Nếu compiler loại một lời gọi như thể đó là phép tính thuần, dấu vết log sẽ đổi.

Một thiết kế tách tính toán và I/O:

```java
static int twice(int value) {
    return value * 2;
}

// Phần điều phối thực hiện I/O:
int result = twice(4);
System.out.println("Kết quả: " + result);
```

Đây không phải yêu cầu “cấm log”. Trong hệ thống thật, log rất cần cho vận hành. Mục tiêu là **biết rõ nơi nào có hiệu ứng** và không ép một hàm miền thuần phải kiêm cả việc xuất log.

### Nếu cần tạo thông tin để ghi log

Một hàm có thể trả một giá trị mang dữ liệu diễn giải:

```java
record Calculation(int value, String explanation) {}

static Calculation explainDouble(int input) {
    return new Calculation(
        input * 2,
        "Nhân " + input + " với 2"
    );
}
```

Tầng điều phối quyết định dùng `explanation` để ghi log, hiển thị hay lưu audit. Lõi vẫn tạo **dữ liệu**, không tự tác động vào console hoặc file.

## 13. Đồng hồ: đưa thời gian thành đầu vào tường minh

Không thuần:

```java
import java.time.Instant;

static boolean hasExpired(Instant deadline) {
    return Instant.now().isAfter(deadline);
}
```

Cùng một `deadline`, kết quả có thể khác ở hai thời điểm.

Phiên bản thuần:

```java
import java.time.Instant;
import java.util.Objects;

static boolean hasExpired(Instant deadline, Instant now) {
    Objects.requireNonNull(deadline);
    Objects.requireNonNull(now);
    return now.isAfter(deadline);
}
```

Lõi không tự quyết định **thời gian hiện tại**; caller truyền giá trị đã lấy từ biên.

```java
Instant now = Instant.now(); // Side effect đọc clock ở biên.

boolean expired = hasExpired(
    Instant.parse("2026-12-31T23:59:59Z"),
    now
);
```

### Clock injection

Java cung cấp `Clock` cho thiết kế dễ kiểm thử:

```java
import java.time.Clock;
import java.time.Instant;

static Instant readNow(Clock clock) {
    return Instant.now(clock);
}
```

Dùng `Clock.fixed` có thể làm kết quả xác định trong test, nhưng nếu `Clock` là system clock thì `readNow(clock)` vẫn đọc một nguồn trạng thái. Chữ ký có dependency rõ **không tự biến phép đọc đồng hồ thành hàm thuần theo giá trị**; cách thuần nhất là lấy `Instant` bên ngoài và truyền nó cho logic miền.

## 14. Số ngẫu nhiên: truyền giá trị hoặc trạng thái

Không thuần:

```java
static int randomCode() {
    return java.util.concurrent.ThreadLocalRandom
        .current()
        .nextInt(1000, 10_000);
}
```

Cùng đầu vào rỗng, code sinh ra có thể khác. Có thể kiểm thử được dưới điều kiện nào đó, nhưng không phải phép ánh xạ thuần từ các đối số.

### Tách sinh ngẫu nhiên ra khỏi xử lý

```java
static String formatCode(int code) {
    if (code < 1000 || code > 9999) {
        throw new IllegalArgumentException("Invalid code");
    }
    return "CODE-" + code;
}
```

Tầng điều phối:

```java
int generated = java.util.concurrent.ThreadLocalRandom
    .current()
    .nextInt(1000, 10_000);

String label = formatCode(generated);
```

`formatCode` là phép biến đổi thuần trên `code`, còn nguồn random được khai báo ở biên.

### Truyền seed có đủ không?

Một PRNG có seed cố định có thể cho chuỗi lặp lại, nhưng nếu dùng **một đối tượng `Random` mutable**:

```java
java.util.Random random = new java.util.Random(7L);

int a = random.nextInt();
int b = random.nextInt();
```

thì hai lần `nextInt()` đọc và đổi trạng thái nội bộ, cho kết quả phụ thuộc số lần gọi. Đưa `Random` làm đối số giúp **lộ dependency**, nhưng chưa biến method gọi `nextInt()` thành một hàm thuần.

Một mô hình thuần lý tưởng trả cả **giá trị ngẫu nhiên và trạng thái mới** dưới dạng giá trị bất biến:

\[
next : Seed \rightarrow (Value,NewSeed)
\]

Đây là cách suy nghĩ về **luồng trạng thái tường minh**, sẽ liên hệ với mô hình State/Monad ở những bài nâng cao. Không cần tự viết PRNG cho hệ thống bảo mật chỉ để thực hành phong cách hàm.

## 15. Tệp, database, mạng: tách hiệu ứng ở ranh giới

Một hàm vừa đọc file vừa tính tổng số dòng không rỗng:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long countNonEmptyLines(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
```

Nó phụ thuộc **nội dung tệp, quyền truy cập và I/O tại thời điểm gọi**. Cùng `path` có thể trả kết quả khác hoặc ném exception khi file thay đổi.

Để có logic miền thuần, tách phần xử lý:

```java
import java.util.List;

static long countNonBlank(List<String> lines) {
    return lines.stream()
        .filter(s -> !s.isBlank())
        .count();
}
```

Và phần biên:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

static long countFile(Path path) throws IOException {
    List<String> lines = Files.readAllLines(path);
    return countNonBlank(lines);
}
```

`countNonBlank` thuần khi `lines` là một giá trị ổn định và các phần tử chuỗi không null; `countFile` vẫn có hiệu ứng đọc file.

**Đánh đổi:** `Files.readAllLines` materialize cả file vào bộ nhớ. Với tệp lớn, có thể đặt một Stream xử lý cục bộ ngay trong phần biên mà không lưu toàn bộ; việc tối ưu tài nguyên không đòi ép mọi pipeline qua một List bất biến. **Ranh giới hiệu ứng** và **chiến lược streaming** là hai quyết định liên quan nhưng không giống nhau.

## 16. Hàm thuần có thể gọi hàm thuần khác

Một ưu điểm của các phép biến đổi thuần là có thể **hợp thành** dễ dàng.

```java
static int addVat(int amount, int vatPercent) {
    return amount + amount * vatPercent / 100;
}

static int applyDiscount(int amount, int percent) {
    return amount - amount * percent / 100;
}

static int finalPrice(int basePrice, int discount, int vat) {
    int discounted = applyDiscount(basePrice, discount);
    return addVat(discounted, vat);
}
```

Nếu hai hàm con chỉ phụ thuộc đầu vào và không có side effect, `finalPrice` cũng có thể thuần, miễn không thêm dependency ẩn.

### Thứ tự vẫn là ý nghĩa nghiệp vụ

```java
int a = finalPrice(1000, 10, 10);
```

Tính discount trước VAT có thể khác tính VAT trước discount do **làm tròn số nguyên**. Thuần không đồng nghĩa hai phép biến đổi có thể đổi thứ tự tùy ý. Hợp thành là cách kết nối **theo thứ tự có ý nghĩa**.

### Hợp thành với Function

```java
import java.util.function.Function;

Function<Integer, Integer> doubleIt = n -> n * 2;
Function<Integer, String> label = n -> "Tổng: " + n;

Function<Integer, String> pipeline = doubleIt.andThen(label);

System.out.println(pipeline.apply(4)); // Tổng: 8
```

`andThen` diễn đạt: chạy hàm thứ nhất rồi hàm thứ hai. Nếu cả hai thuần, pipeline dễ suy luận và kiểm thử độc lập.

## 17. Luật identity và composition liên quan thế nào đến purity?

Các phép biến đổi theo phong cách hàm thường mong đợi luật:

\[
map(id,fa) \equiv fa
\]

và:

\[
map(g,map(f,fa))\equiv map(g\circ f,fa).
\]

Với `List`:

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Integer> values = List.of(1, 2, 3);

List<Integer> identityMapped = values.stream()
    .map(Function.identity())
    .collect(Collectors.toList());

System.out.println(identityMapped.equals(values)); // true
```

Nếu `f` và `g` là các hàm thuần phù hợp với miền, có thể kiểm tra hai cách áp map theo hai bước hoặc một hàm hợp thành.

Nhưng khi callback đọc/ghi state ngoài, **tương đương hành vi** không còn chỉ phụ thuộc giá trị cuối. Khi callback trả `null` cho `Optional.map`, luật composition của mô hình Functor thuần cũng cần điều kiện miền để tránh sự khác nhau giữa việc chuyển null thành empty ở bước trung gian và gọi hàm sau với null.

**Ý nghĩa đối với bài này:** purity làm cho các phép hợp thành có thể được xem như biểu thức giá trị. Nó là nền tảng quan trọng cho việc suy luận về Functor/Monad, dù mỗi kiểu vẫn có luật và giới hạn riêng.

## 18. Hàm thuần trong Stream: `map`, `filter` và `reduce`

`Stream` cho phép diễn đạt một dãy phép biến đổi:

```java
import java.util.List;

List<Integer> numbers = List.of(-3, -1, 2, 4, 5);

int sumSquaresOfPositive = numbers.stream()
    .filter(n -> n > 0)
    .mapToInt(n -> n * n)
    .sum();

System.out.println(sumSquaresOfPositive); // 45
```

Các lambda ở ví dụ chỉ đọc `n` và trả giá trị; chúng không cập nhật state chung.

### Phản ví dụ: sửa list ngoài trong `map`

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> sideEffects = new ArrayList<>();

List<Integer> results = numbers.stream()
    .map(n -> {
        sideEffects.add(n); // Side effect.
        return n * 2;
    })
    .toList(); // Java 16+.
```

Pipeline trên tạo kết quả, nhưng callback còn sửa `sideEffects`. Hành vi khó suy luận hơn, và nếu chạy song song với `ArrayList` không đồng bộ sẽ có race.

Thay thế khi cần lưu kết quả là dùng terminal collector:

```java
List<Integer> doubled = numbers.stream()
    .map(n -> n * 2)
    .toList();
```

Nếu thực sự cần audit/log từng phần tử, đặt hiệu ứng ở phần điều phối hoặc một điểm chịu trách nhiệm rõ, không trộn vào phép `map` mà mong nó chạy chính xác một số lần bất kể terminal operation.

### `reduce` cần luật kết hợp

```java
int total = numbers.stream()
    .filter(n -> n > 0)
    .reduce(0, Integer::sum);
```

`Integer::sum` là phép toán trên giá trị, không sửa state ngoài. Khi dùng `parallel`, việc gộp còn cần phù hợp **tính kết hợp và identity** của `reduce`. **Hàm thuần là điều kiện hỗ trợ quan trọng, nhưng chưa đủ để mọi toán tử gộp trở thành an toàn khi song song**; phép trừ là phản ví dụ vì không kết hợp.

## 19. Lazy evaluation: tính thuần giúp trì hoãn thực thi

Các intermediate operations trên Stream thường lười: tạo pipeline chưa thực thi callback cho từng phần tử.

```java
import java.util.stream.IntStream;

IntStream prepared = IntStream.range(0, 100)
    .map(n -> n * 2)
    .filter(n -> n > 50);

// Chỉ tới terminal operation mới kích hoạt duyệt.
long count = prepared.count();
```

Với callback thuần, hệ thống có thể trì hoãn hoặc tránh tính các phần tử không cần thiết mà vẫn giữ giá trị đầu ra theo hợp đồng. Chẳng hạn `findFirst` thường dừng sớm khi tìm được kết quả.

```java
int first = IntStream.range(0, 1_000_000)
    .map(n -> n * 2)
    .filter(n -> n >= 20)
    .findFirst()
    .orElse(-1);

System.out.println(first); // 20
```

Nếu callback dựa vào việc ghi log/mutation khi xử lý **mọi phần tử**, việc dừng sớm hoặc tối ưu pipeline có thể làm lệch kỳ vọng. **Không dùng các callback trung gian để cam kết side effect bắt buộc**.

### Optional không có cùng lazy semantics với Stream

`Optional.map` gọi mapper ngay nếu có giá trị, còn `Stream.map` thường đợi terminal operation. Đừng suy luận chỉ từ tên `map` rằng mọi cấu trúc sẽ trì hoãn việc tính giống nhau.

## 20. Đệ quy, trạng thái tường minh và hàm thuần

Một hàm đệ quy thuần dùng đối số để truyền thông tin qua từng bước:

```java
static long factorial(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("Require 0 <= n <= 20");
    }
    return factorialValue(n);
}

private static long factorialValue(int n) {
    return n <= 1 ? 1L : n * factorialValue(n - 1);
}
```

Với `n` trong miền được công bố, kết quả chỉ phụ thuộc `n`, không đụng đến counter ngoài.

### Đừng hiểu đệ quy là dấu hiệu bắt buộc của purity

Một vòng lặp với biến tích lũy cục bộ cũng có thể cung cấp cùng hợp đồng giá trị:

```java
static long factorialIterative(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("Require 0 <= n <= 20");
    }

    long result = 1L;
    for (int i = 2; i <= n; i++) {
        result *= i;
    }
    return result;
}
```

Đây là phép tính thuần theo giao diện mặc dù dùng `result` mutable cục bộ.

Đệ quy quá sâu có thể gây `StackOverflowError`; Java không cam kết tối ưu hóa tail recursion. **Chọn đệ quy hay vòng lặp theo tính đúng, độ rõ và giới hạn tài nguyên**, không chỉ theo nhãn lập trình hàm.

## 21. Exception: hàm thuần có được ném lỗi?

Vấn đề này cần phân biệt **định nghĩa toán học của hàm toàn phần** (*total function*) với **hàm có miền hợp lệ hạn chế** (*partial function*) và quan sát exception trong Java.

Một hàm như:

```java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
```

trên `denominator=0` ném `ArithmeticException`. Nó có thể xem như phép tính xác định **trên miền denominator khác 0**, nhưng không phải hàm toàn phần từ mọi cặp `int` tới `int`.

### Exception không nên bị che như giá trị bình thường

Một exception là **dòng điều khiển quan sát được** trong Java. Nó có thể mang stack trace, thông tin nơi ném, và có thể kích hoạt cleanup hoặc logging ở nơi gọi. Vì vậy, không nên tuyên bố hàm có exception luôn “pure tuyệt đối” giống một hàm toán học toàn phần.

Một cách thiết kế rõ nghĩa hơn cho đầu vào sai là trả **lỗi dưới dạng giá trị**:

```java
sealed interface DivisionResult {
    record Success(int value) implements DivisionResult {}
    record Error(String reason) implements DivisionResult {}
}

static DivisionResult divideSafely(int a, int b) {
    if (b == 0) {
        return new DivisionResult.Error("Division by zero");
    }
    return new DivisionResult.Success(a / b);
}
```

Ví dụ cần **Java 17+** do dùng `sealed interface` (và record). Với Java cũ, dùng class/interface kết quả tương đương.

`divideSafely` luôn trả một giá trị trong hai nhánh, cho phép caller xử lý lỗi mà không cần exception ở đường đi dự kiến.

### Exception cho lỗi bất biến hay input sai

Ném `IllegalArgumentException` khi constructor nhận dữ liệu sai vẫn là một lựa chọn phổ biến trong Java. Với hàm thuần có contract miền hợp lệ rõ, ta có thể suy luận về các đầu vào hợp lệ. Khi lỗi là tình huống thường xuyên cần hợp thành, `Result/Either` hoặc một kiểu sealed result có thể giúp thể hiện đầy đủ các nhánh hơn.

## 22. Cấu trúc Functional Core, Imperative Shell

Một ứng dụng thực tế vẫn cần đọc database, gửi email, xử lý HTTP và cập nhật trạng thái. Mục tiêu không phải biến tất cả việc đó thành “thuần”, mà là **tách phần quyết định khỏi phần thực thi hiệu ứng**.

```mermaid
flowchart TD
  I["HTTP / CLI / Scheduler"] --> E["Imperative shell: nhận input, đọc I/O, clock"]
  E --> V["Giá trị đầu vào đã kiểm tra"]
  V --> P["Functional core: hàm thuần"]
  P --> R["Giá trị kết quả / quyết định / lệnh"]
  R --> O["Imperative shell: ghi DB, log, gửi message"]
```

- **Functional core:** biến các giá trị hợp lệ thành giá trị mới, quyết định nghiệp vụ hoặc mô tả lệnh.
- **Imperative shell:** điều phối việc đọc, ghi, giao dịch, retry, thời gian, random và các API có trạng thái.
- **Ranh giới:** nơi biến dữ liệu bên ngoài thành value object/snapshot và nơi biến quyết định thành side effect.

### Một hàm thuần tạo quyết định thay vì tự gửi yêu cầu

```java
record Notification(String recipient, String message) {}

static Notification buildNotification(
        String email,
        long amountCents) {
    if (email == null || email.isBlank() || amountCents < 0) {
        throw new IllegalArgumentException("Invalid input");
    }
    return new Notification(
        email,
        "Thanh toán thành công: " + amountCents + " cents"
    );
}
```

`buildNotification` không gửi email; nó chỉ tạo **dữ liệu mô tả thông báo**. Phần điều phối quyết định **khi nào và có nên gửi** dựa trên trạng thái giao dịch thật.

Một lệnh bất biến làm kết quả của pure core **không tự bảo đảm** I/O đúng một lần. Gửi message có thể thất bại, bị retry hoặc bị gửi trùng; tầng shell cần idempotency và quy tắc lỗi riêng.

## 23. Không trộn quyết định nghiệp vụ với đọc/ghi repository

Một cách viết dính chặt hạ tầng:

```java
final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    long recalculate(String orderId) {
        Order order = repository.load(orderId);
        long total = order.lines().stream()
            .mapToLong(line -> line.price() * line.quantity())
            .sum();
        repository.saveTotal(orderId, total);
        return total;
    }
}
```

Ở đây `OrderRepository`, `Order` và `line` là các kiểu **minh họa**, không phải Java SE. Phương thức `recalculate` có thể phụ thuộc DB, gây ghi dữ liệu, và tính toán còn có rủi ro tràn `long`.

Cách thiết kế tách trách nhiệm:

```text
application service
  1. repository.load(orderId)       -> I/O
  2. adapter tạo List<LineValue>     -> snapshot
  3. calculateTotal(lines)          -> pure core
  4. repository.saveTotal(...)      -> I/O
```

Trong lõi:

```java
import java.util.List;

record LineValue(int quantity, long unitPriceCents) {}

static long calculateTotal(List<LineValue> lines) {
    long total = 0L;

    for (LineValue line : lines) {
        if (line.quantity() < 0 || line.unitPriceCents() < 0) {
            throw new IllegalArgumentException("Negative value");
        }
        long amount = Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        );
        total = Math.addExact(total, amount);
    }

    return total;
}
```

`calculateTotal` không có dependency repository; có thể kiểm thử bằng dữ liệu tạo tại chỗ. Nó cho kết quả xác định theo các input hợp lệ và phát hiện tràn kiểu `long`.

### Lỗi transaction không biến mất

Việc tách `load` và `save` không có nghĩa chúng trở nên nguyên tử. Khi nhiều request cùng xử lý đơn hàng, tầng lưu trữ vẫn cần transaction, optimistic locking hoặc phép ghi có điều kiện theo yêu cầu.

## 24. Dependency injection giúp lộ hiệu ứng nhưng chưa chắc biến mọi hàm thành thuần

Một cách cải thiện code là tiêm dependency:

```java
interface ExchangeRateProvider {
    java.math.BigDecimal currentRate(String from, String to);
}
```

Khi truyền `ExchangeRateProvider` cho một service, dependency đã được công bố. Nhưng provider có thể đọc mạng hoặc cache mutable; việc gọi nó **vẫn không thuần**.

### Phân biệt dependency là giá trị và capability

```java
import java.math.BigDecimal;

static BigDecimal convert(
        BigDecimal amount,
        BigDecimal exchangeRate) {
    return amount.multiply(exchangeRate);
}
```

`convert` nhận **giá trị tỷ giá** đã được lấy ở biên. Với input hợp lệ, cả hai `BigDecimal` immutable và phép toán xác định theo ngữ nghĩa số học đang dùng.

Trái lại:

```java
static BigDecimal convertNow(
        BigDecimal amount,
        ExchangeRateProvider provider) {
    BigDecimal rate = provider.currentRate("USD", "VND");
    return amount.multiply(rate);
}
```

`convertNow` lộ dependency qua interface, nhưng vẫn đọc trạng thái ngoài khi chạy.

**Dependency injection** là công cụ làm phụ thuộc có thể thay thế và kiểm thử; **purity** là thuộc tính của hành vi. Không nhầm hai khái niệm.

## 25. Một chương trình Java hoàn chỉnh: tính hóa đơn thuần, I/O ở biên

Chương trình sau sử dụng Java 17+ để có `record` và mô hình hóa **dữ liệu đầu vào bất biến**, **chính sách giá là giá trị**, **thời điểm là đối số**. Phần lõi tính tổng bằng phép toán chính xác trong giới hạn `long`; chương trình chính phụ trách lấy đồng hồ và in kết quả.

```java
import java.math.BigInteger;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public class PureFunctionsDemo {

    record Line(String sku, int quantity, long unitPriceCents) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity < 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    // 10000 basis points = 100%.
    record PricingPolicy(int discountBps, long shippingCents) {
        PricingPolicy {
            if (discountBps < 0 || discountBps > 10_000
                    || shippingCents < 0) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    record Invoice(
            long subtotalCents,
            long discountCents,
            long shippingCents,
            long payableCents,
            Instant calculatedAt) {
        Invoice {
            Objects.requireNonNull(calculatedAt, "calculatedAt");
        }
    }

    // Pure core: không đọc clock, không ghi trạng thái và không I/O.
    static Invoice calculate(
            List<Line> lines,
            PricingPolicy policy,
            Instant calculatedAt) {

        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(calculatedAt, "calculatedAt");

        long subtotal = 0L;

        for (Line line : lines) {
            Objects.requireNonNull(line, "line");
            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );
            subtotal = Math.addExact(subtotal, lineTotal);
        }

        // Tránh tràn trong subtotal * discountBps.
        long discount = BigInteger.valueOf(subtotal)
            .multiply(BigInteger.valueOf(policy.discountBps()))
            .divide(BigInteger.valueOf(10_000L))
            .longValueExact();

        long afterDiscount = Math.subtractExact(subtotal, discount);
        long payable = Math.addExact(
            afterDiscount,
            policy.shippingCents()
        );

        return new Invoice(
            subtotal,
            discount,
            policy.shippingCents(),
            payable,
            calculatedAt
        );
    }

    public static void main(String[] args) {
        // Dữ liệu miền đã xác thực; không rò object mutable.
        List<Line> lines = List.of(
            new Line("BOOK", 2, 15_000L),
            new Line("PEN",  1, 10_000L)
        );
        PricingPolicy policy = new PricingPolicy(500, 3_000L);

        // Biên: đọc clock có hiệu ứng môi trường.
        Instant now = Instant.now();

        Invoice invoice = calculate(lines, policy, now);

        // Biên: ghi console là I/O, không nằm trong calculate.
        System.out.println(invoice.subtotalCents()); // 40000
        System.out.println(invoice.discountCents()); // 2000
        System.out.println(invoice.payableCents()); // 41000
    }
}
```

### Tại sao có thể coi `calculate` là thuần?

- `lines` có các `Line` record dùng các trường immutable, và ví dụ truyền `List.of` bất biến.
- `policy` là record chứa các giá trị primitive đã được kiểm tra.
- `calculatedAt` là `Instant` bất biến do caller cung cấp; không đọc clock từ bên trong.
- Hàm không ghi tệp, console, database hoặc biến toàn cục.
- Biến `subtotal` là trạng thái tính toán **cục bộ**, không được rò ra ngoài.
- Kết quả là một record chỉ chứa các thành phần giá trị bất biến.
- Với input hợp lệ giống nhau theo giá trị, kết quả `Invoice.equals` giống nhau.

### Điều kiện và giới hạn

- Hàm không tự đồng bộ một List mutable mà caller sửa đồng thời. Hợp đồng lõi yêu cầu input **ổn định trong thời gian xử lý**.
- `Math.addExact` và `Math.multiplyExact` ném nếu `long` không chứa kết quả; đó là chính sách từ chối các số nằm ngoài miền tính toán.
- Quy tắc discount trong ví dụ sử dụng phép chia số nguyên không âm, nghĩa là **làm tròn xuống đơn vị cent**. Ứng dụng thật cần xác định cách làm tròn, thuế, hoàn tiền, tiền tệ và quyền cập nhật.
- `Invoice` bất biến không bảo đảm hóa đơn được lưu/gửi đúng một lần. Những việc đó thuộc application shell.
- `record` chính thức có từ **Java 16**; chương trình chạy trên Java 17+ theo giả định đề bài này. Java 8/11 có thể dùng `final class` và defensive copy tương đương.

### Kết quả theo thời gian cố định

```java
java.time.Instant fixed =
    java.time.Instant.parse("2026-12-07T00:00:00Z");

PureFunctionsDemo.Invoice first = PureFunctionsDemo.calculate(
    java.util.List.of(
        new PureFunctionsDemo.Line("BOOK", 2, 15_000L),
        new PureFunctionsDemo.Line("PEN", 1, 10_000L)
    ),
    new PureFunctionsDemo.PricingPolicy(500, 3_000L),
    fixed
);
```

Nếu cần tham chiếu từ test ở **package khác**, các nested record/method cần được công khai theo cấu trúc API dự án. Đoạn minh họa này thuận tiện khi đặt test cùng package hoặc khai báo visibility tương ứng.

## 26. Một đơn vị kiểm thử không phụ thuộc database

Hàm thuần cho phép viết test dựa trên giá trị mà không cần mock I/O.

Ví dụ JUnit 5 (JUnit là thư viện kiểm thử ngoài Java SE):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

class PureFunctionsDemoTest {

    @Test
    void sameInputsProduceEqualInvoices() {
        List<PureFunctionsDemo.Line> lines = List.of(
            new PureFunctionsDemo.Line("BOOK", 2, 15_000),
            new PureFunctionsDemo.Line("PEN", 1, 10_000)
        );

        PureFunctionsDemo.PricingPolicy policy =
            new PureFunctionsDemo.PricingPolicy(500, 3_000);

        Instant fixed = Instant.parse("2026-12-07T00:00:00Z");

        PureFunctionsDemo.Invoice first =
            PureFunctionsDemo.calculate(lines, policy, fixed);

        PureFunctionsDemo.Invoice second =
            PureFunctionsDemo.calculate(lines, policy, fixed);

        assertEquals(first, second);
        assertEquals(40_000L, first.subtotalCents());
        assertEquals(2_000L, first.discountCents());
        assertEquals(41_000L, first.payableCents());
    }

    @Test
    void originalDataIsStillUsableAfterCalculation() {
        List<PureFunctionsDemo.Line> lines = List.of(
            new PureFunctionsDemo.Line("BOOK", 1, 100)
        );

        var snapshot = List.copyOf(lines);

        PureFunctionsDemo.calculate(
            lines,
            new PureFunctionsDemo.PricingPolicy(0, 0),
            Instant.EPOCH
        );

        assertEquals(snapshot, lines);
    }

    @Test
    void rejectsUnsupportedArithmeticRange() {
        List<PureFunctionsDemo.Line> lines = List.of(
            new PureFunctionsDemo.Line(
                "BIG", 2, Long.MAX_VALUE
            )
        );

        assertThrows(
            ArithmeticException.class,
            () -> PureFunctionsDemo.calculate(
                lines,
                new PureFunctionsDemo.PricingPolicy(0, 0),
                Instant.EPOCH
            )
        );
    }
}
```

Test bằng giá trị dễ viết, dễ hiểu và chạy lại trên nhiều máy. Nhưng **hai lần cho cùng output không đủ để chứng minh hàm không có side effect**. Một implementation có thể in log, sửa counter hoặc gọi mạng mà vẫn trả cùng kết quả; cần đọc code, kiểm soát dependency và dùng các test thích hợp.

### Kiểm tra phép biến đổi không sửa input

Một kiểm thử tốt có thể:

1. Tạo input có giá trị biết trước.
2. Sao chép expected trước khi gọi.
3. Gọi phép tính.
4. So sánh input sau gọi với bản expected.
5. So sánh output với giá trị nghiệp vụ.
6. Nếu input chứa bean mutable, thử sửa alias nguồn trong các trường hợp được API cam kết cách ly.

Ở ví dụ `List.of(Line)`, các `Line` là immutable nên test không sửa input khá đơn giản. Với đồ thị đối tượng mutable, có thể cần snapshot sâu hoặc dữ liệu test độc lập để tránh oracle cùng bị thay đổi.

## 27. Property-based testing: thuộc tính tổng quát của hàm thuần

Hàm thuần thuận lợi cho property-based testing vì cùng một dữ liệu mẫu có thể được chạy nhiều lần và không cần đặt lại state bên ngoài.

Ví dụ phép nhân đôi:

```java
static long doubleExact(long x) {
    return Math.multiplyExact(x, 2L);
}
```

Có thể kiểm tra:

\[
doubleExact(x) = x+x
\]

nhưng chỉ trong miền mà hai phép tính không bị tràn, ví dụ `x` từ `-1_000_000` đến `1_000_000`.

### Dùng JUnit 5 với dữ liệu xác định

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Random;
import org.junit.jupiter.api.Test;

class PurePropertyTest {
    @Test
    void doublingMatchesAdditionOnChosenDomain() {
        Random random = new Random(12345L);

        for (int i = 0; i < 5_000; i++) {
            long value = random.nextInt(2_000_001) - 1_000_000L;

            assertEquals(
                Math.addExact(value, value),
                Math.multiplyExact(value, 2L)
            );
        }
    }
}
```

Seed cố định giúp tái hiện test. Nếu dùng công cụ property-based như jqwik, có thể định nghĩa generator, số lượt thử và shrinking để tìm phản ví dụ nhỏ hơn.

**Lưu ý:** Hai biểu thức trong property cùng dùng phép toán built-in của Java; đây là ví dụ minh họa thuộc tính, không phải oracle độc lập mạnh cho mọi lỗi của ứng dụng. Trong thực tế, nên kết hợp property với các ví dụ nghiệp vụ, kiểm tra miền dữ liệu và so sánh với một thuật toán tham chiếu đáng tin.

## 28. Memoization: vì sao tính thuần là điều kiện quan trọng?

**Memoization** lưu kết quả theo input để tránh tính lại:

```java
import java.util.HashMap;
import java.util.Map;

final class FactorialMemo {
    private final Map<Integer, Long> cache = new HashMap<>();

    long get(int n) {
        return cache.computeIfAbsent(n, k -> factorial(k));
    }

    private static long factorial(int n) {
        if (n < 0 || n > 20) {
            throw new IllegalArgumentException("Invalid n");
        }

        long result = 1L;
        for (int i = 2; i <= n; i++) {
            result *= i;
        }
        return result;
    }
}
```

Hàm `factorial` bên trong là phép tính thuần trên miền `0..20`. Bộ nhớ đệm `cache` dùng trạng thái mutable, nên **`FactorialMemo.get` không phải hàm thuần xét cả hiệu ứng cập nhật cache**; nhưng khi cache chỉ là chi tiết implementation và không thay đổi kết quả giá trị, nó có thể bảo toàn hợp đồng trả về của hàm thuần cho caller theo phạm vi quan sát thích hợp.

### Không cache hàm phụ thuộc môi trường mà quên key

Nếu cache:

```java
// Không đủ key nếu giá thay đổi theo ngày hoặc tỷ giá:
// cache.computeIfAbsent(productId, id -> repository.currentPrice(id));
```

thì cùng `productId` có thể có giá ở thời điểm khác nhau. Muốn caching đúng phải có chính sách version, TTL hoặc bổ sung các yếu tố vào key.

**Tính thuần hỗ trợ reuse** vì kết quả không phụ thuộc trạng thái ẩn. Nhưng cache có thể tăng retained memory, cần đồng bộ khi dùng đa luồng, và không phải tối ưu hữu ích cho những phép tính rất rẻ.

## 29. Tính thuần và thread safety

Một hàm thuần trên input bất biến thường dễ gọi đồng thời vì không có mutable shared state cần bảo vệ.

```java
static int triple(int n) {
    return n * 3;
}
```

Nhiều thread có thể gọi `triple` với các giá trị khác nhau mà không tranh chấp cùng một biến.

Trái lại:

```java
final class BadCounter {
    static int count;

    static int next() {
        return ++count;
    }
}
```

`next` thay đổi state dùng chung và không an toàn khi gọi đồng thời nếu không có đồng bộ phù hợp.

### Nhưng purity không tự chứng minh mọi cấu trúc đồng thời đúng

- Một hàm thuần có thể tính quá lâu hoặc dùng quá nhiều bộ nhớ.
- Một `List` mutable từ caller có thể bị thread khác sửa trong lúc được đọc.
- Một phép `reduce` song song cần tính kết hợp/identity đúng ngoài việc callback thuần.
- Một operation trên `double` có thể khác theo thứ tự nhóm do sai số làm tròn.
- I/O ở shell vẫn cần transaction, idempotency, cancellation và đồng bộ.

Câu đúng là: **Hàm thuần loại bỏ một nguồn lớn của race và phụ thuộc thứ tự**, không phải chứng minh tự động mọi chương trình đồng thời đều an toàn.

## 30. Tính thuần và idempotency không giống nhau

**Idempotency** là thuộc tính một thao tác có thể được thực hiện lặp lại mà hiệu ứng/ trạng thái kết quả theo hợp đồng không đổi sau lần đầu:

\[
h(h(x))=h(x).
\]

Ví dụ về phép chuẩn hóa chuỗi:

```java
static String trimValue(String value) {
    return value.trim();
}
```

`trimValue(trimValue("  A  "))` bằng `trimValue("  A  ")`, nên `trim` có tính idempotent theo giá trị. Nó cũng có thể là phép biến đổi thuần nếu input là String hợp lệ.

Nhưng một thao tác **PUT đặt trạng thái** của resource về cùng giá trị có thể idempotent ở mức API dù nó vẫn tạo I/O và ghi database; do đó **không phải hàm thuần**.

Ngược lại, hàm `doubleIt(x)=2x` là thuần nhưng không idempotent vì `doubleIt(doubleIt(3))=12` khác `doubleIt(3)=6`.

Không dùng nhãn “idempotent” thay cho “pure”, đặc biệt khi thiết kế retry một lệnh mạng.

## 31. Tính thuần và tính xác định cũng không đồng nghĩa

Một hàm **deterministic** luôn cho cùng output với cùng input trong môi trường đã xác định. Nhưng nó có thể ghi log, tăng counter hoặc gửi message mỗi lần gọi, nên không thuần.

```java
static int deterministicButImpure(int x) {
    Audit.increment();
    return x + 1;
}
```

`Audit` ở đây là một API trạng thái ngoài **minh họa**.

Một hàm không làm side effect nhưng đọc thời gian, cấu hình hoặc môi trường để quyết định kết quả cũng không thuần theo chữ ký đầu vào của nó.

Cũng cần xem đầu vào là **giá trị** hay một tham chiếu mutable: cùng `List` object sau khi bị sửa không còn là cùng giá trị logic. Điều này khiến test về “same input” sai nếu chỉ kiểm tra identity tham chiếu.

### Bảng phân biệt nhanh

| Thuộc tính | Câu hỏi trọng tâm |
| --- | --- |
| Thuần | Đầu ra chỉ phụ thuộc input và không có side effect quan sát được? |
| Xác định | Với cùng input trong hợp đồng quan sát, output có như nhau không? |
| Idempotent | Lặp lại thao tác có giữ nguyên trạng thái/giá trị sau lần đầu không? |
| Thread-safe | Có thể gọi đồng thời mà vẫn tuân hợp đồng không? |
| Bất biến | Giá trị/object có thể bị thay đổi sau khi tạo không? |
| Tổng phần (*total function*) | Mọi input trong miền đã định nghĩa có kết quả hợp lệ không? |

Các thuộc tính này có liên quan nhưng **không thể dùng thay tên cho nhau**.

## 32. Những dấu hiệu hàm không thuần trong code review

Khi xem một phương thức và các dependency mà nó gọi, tìm các dấu hiệu:

- Đọc `System.currentTimeMillis()`, `Instant.now()` hoặc thời gian theo default zone.
- Gọi `Math.random()`, `Random.next...` hoặc PRNG dùng chung.
- Truy cập env/config có thể thay đổi từ bên trong logic nghiệp vụ.
- Đọc/ghi database, file, HTTP hoặc message broker.
- Ghi `System.out`, logger, metrics counter hoặc audit sink.
- Sửa static field, singleton cache hoặc state trong receiver.
- Sửa đối số mutable, gọi setter trên object thuộc caller.
- Giữ lại tham chiếu mutable đầu vào để sử dụng ở tương lai.
- Dựa vào thread-local, session hiện hành hoặc request context ẩn.
- Gọi API mà tên nghe giống phép đọc nhưng có lazy loading/I/O.
- Callback đã capture object có state mutable.
- Khởi tạo object mới rồi đăng ký listener hoặc background job.
- Thực hiện thay đổi observable trong `finally` hoặc khi xử lý exception.

Đây là **dấu hiệu để điều tra**, không phải quy tắc từ chối mọi trường hợp. Một phép đọc hằng số bất biến, một `new` object cục bộ hoặc việc tối ưu bằng accumulator mutable nội bộ chưa tự làm hàm mất tính thuần.

## 33. Quy trình refactor từ hàm không thuần sang lõi thuần

Giả sử một method vừa đọc đồng hồ, lấy cấu hình, tính giá và ghi log.

### Bước 1: liệt kê các input thực sự ảnh hưởng kết quả

```text
price
discountPercent
taxPercent
time / deadline
customerStatus
external promotion rules
```

Nếu một yếu tố đến từ DB/clock/API, nhận diện nó là **dependency ngoài**.

### Bước 2: định nghĩa dữ liệu đầu vào có kiểu

```java
record PricingInput(
    long basePriceCents,
    int discountPercent,
    int taxPercent
) {}
```

Đặt validation trong constructor/factory phù hợp. Với nghiệp vụ phức tạp, có thể dùng các value object tên rõ hơn: `Money`, `Percent`, `CustomerState`.

### Bước 3: tách phép tính thuần

```java
static long calculatePrice(PricingInput input) {
    if (input.basePriceCents() < 0
            || input.discountPercent() < 0
            || input.discountPercent() > 100
            || input.taxPercent() < 0
            || input.taxPercent() > 100) {
        throw new IllegalArgumentException("Invalid pricing input");
    }

    long discount = Math.multiplyExact(
        input.basePriceCents(),
        input.discountPercent()
    ) / 100L;

    long discounted = Math.subtractExact(
        input.basePriceCents(),
        discount
    );

    long tax = Math.multiplyExact(
        discounted,
        input.taxPercent()
    ) / 100L;

    return Math.addExact(discounted, tax);
}
```

Hàm thuần chỉ xử lý số và quy tắc đã khai báo. Đây là **quy ước số học cụ thể**: các phép chia nguyên làm tròn xuống với số không âm. Nếu nghiệp vụ đòi làm tròn khác hoặc hỗ trợ giá trị lớn hơn, cần đổi thuật toán, nhưng side effect vẫn nên nằm ngoài.

### Bước 4: xây shell điều phối hiệu ứng

```text
get current configuration / customer data
  -> tạo PricingInput đã kiểm tra
  -> calculatePrice(input)
  -> log / persist / return HTTP response
```

Shell có thể gọi SDK, log, bắt exception và quyết định retry, nhưng nó không còn trộn việc tính giá với những thao tác ấy.

### Bước 5: bảo vệ kết quả bằng test

Test các trường hợp giảm giá 0%, 100%, thuế, đầu vào không hợp lệ, tràn số; test output không đổi với cùng input và không sửa dữ liệu input. Sau đó dùng integration test cho transaction/IO riêng.

Không refactor chỉ để “số dòng ngắn hơn”. Mục tiêu là **thấy rõ sự phụ thuộc và giới hạn hiệu ứng**.

## 34. Khi nào không nên cố ép một thao tác thành hàm thuần?

Ứng dụng vẫn có những hoạt động **về bản chất tương tác thế giới bên ngoài**:

1. Đọc tệp, mạng, database hoặc cảm biến.
2. Lấy thời gian hiện tại, số ngẫu nhiên hoặc ID từ hệ thống.
3. Gửi email, ghi log, cập nhật metrics.
4. Thay đổi trạng thái giao diện/thiết bị.
5. Điều phối transaction, retry và cancellation.
6. Quản lý vòng đời tài nguyên và callback.

Nếu nhiệm vụ chính của phương thức là **thực hiện hiệu ứng**, hãy công bố điều đó qua tên, interface và hợp đồng, chứ không cố che dưới một wrapper mang tên “pure”.

### Tên phương thức cho thấy ý định

```java
// Pure transformation:
Invoice calculateInvoice(Input input);

// Effectful boundary:
Invoice loadInvoice(String id);
void saveInvoice(Invoice invoice);
void sendReceipt(Invoice invoice);
Instant readCurrentTime();
```

Các khai báo trên là **mô tả hợp đồng**, không phải API Java SE hay các phương thức tự có sẵn trong ví dụ trước. Một chữ ký đẹp không đảm bảo pure; implementation và dependency mới quyết định.

### Việc tách hàm cũng có chi phí

Có thể tăng số model, mapper, hàm và đường truyền dữ liệu. Với chương trình rất nhỏ, việc tổ chức quá nhiều tầng có thể không đáng. Cần cân bằng giữa:

- Khả năng đọc và test.
- Độ tin cậy khi thay đổi quy tắc.
- Chi phí allocation/copy.
- Độ phức tạp kiến trúc.
- Những ràng buộc của framework hoặc legacy library.

**Mục tiêu là kiểm soát trạng thái, không phải đạt chỉ tiêu “100% method thuần”.**

## 35. Các ngộ nhận và lỗi phổ biến

| Ngộ nhận | Vì sao sai? | Hướng sửa |
| --- | --- | --- |
| “Không có setter thì hàm thuần” | Có thể đọc clock, random, DB, biến global | Kiểm tra cả dependency đầu ra |
| “Cùng input trả cùng output thì thuần” | Có thể vẫn in log hoặc tăng counter | Kiểm tra side effect |
| “`static` nghĩa là thuần” | Static method vẫn có thể truy cập global state | Xét implementation |
| “`final` nghĩa là bất biến” | Object tham chiếu có thể mutable | Kiểm tra toàn bộ graph |
| “Record luôn bất biến sâu” | Component List/Date có thể bị sửa | Defensive copy/value object |
| “Không dùng biến local mutable mới thuần” | Mutation cục bộ không rò có thể không quan sát được | Tập trung vào hợp đồng |
| “Hàm trả object mới chắc không thuần” | Tạo value object mới có thể thuần theo ngữ nghĩa giá trị | Tránh dựa vào identity |
| “Một hàm đọc dữ liệu chỉ có read nên thuần” | Kết quả phụ thuộc state ngoài | Đưa snapshot vào core |
| “Dependency injection tự làm pure” | Service được inject vẫn có thể gọi I/O | Tiêm giá trị đã đọc khi cần logic thuần |
| “`Random(seed)` tự đảm bảo pure” | `Random` mutable, state đổi khi gọi | Truyền giá trị/seed-state tường minh |
| “`Clock.fixed` làm mọi hàm Clock pure” | System Clock là capability đọc môi trường | Lấy `Instant` bên ngoài |
| “`map` luôn thực thi callback ngay” | Stream trung gian thường lazy | Hiểu terminal operation |
| “Lambda luôn là hàm thuần” | Có thể capture state hoặc side effect | Xét callback |
| “Hàm thuần luôn đúng” | Có thể chứa logic sai, overflow hoặc vòng lặp vô hạn | Test nghiệp vụ, miền, tài nguyên |
| “Đã thuần thì an toàn parallel mọi lúc” | Toán tử giảm cần associativity, dữ liệu ổn định | Kiểm tra luật reduce và nguồn |
| “Có exception thì giống hệt hàm toàn phần” | Exception là kết quả điều khiển riêng | Xác định miền hoặc Result rõ |
| “Memoization luôn làm hàm thuần” | Cache mutable và có thể stale | Key đầy đủ, boundary rõ |
| “Idempotent và pure là một” | Lệnh PUT idempotent vẫn có I/O | Phân biệt thuộc tính |
| “Chạy test hai lần giống nhau chứng minh pure” | Side effect có thể không đổi output | Kiểm tra phụ thuộc và hiệu ứng |
| “Phải biến toàn bộ ứng dụng thành pure” | I/O là nhiệm vụ thiết yếu | Functional core/imperative shell |

## 36. Checklist đánh giá một hàm có thuần không

Trước khi ghi nhãn `pure` cho một hàm, hãy tự hỏi:

1. **Đầu vào:** Tất cả giá trị ảnh hưởng kết quả đã xuất hiện trong args hoặc value object đã được định nghĩa ổn định chưa?
2. **Đọc ngoài:** Có đọc clock, random, DB, file, env, static state, session hay cache mutable không?
3. **Ghi ngoài:** Có ghi log, network, database, metrics hoặc biến dùng chung không?
4. **Đối số:** Có sửa List, Map, array, bean hoặc object do caller sở hữu không?
5. **Ownership:** Có giữ alias mutable trong kết quả hay callback cho tương lai không?
6. **Local mutation:** Nếu có, state ấy có chắc không thoát ra ngoài theo cách mutable không?
7. **Kết quả:** Equality được định nghĩa theo giá trị hay caller phụ thuộc `==`/identity?
8. **Lỗi:** Hàm có miền đầu vào hợp lệ rõ, và nhánh lỗi được công bố không?
9. **Tính đúng:** Có kiểm soát overflow, làm tròn, null, thời gian, thứ tự và đơn vị không?
10. **Hợp thành:** Các hàm được gọi bên trong có thuần theo cùng hợp đồng không?
11. **Lazy/parallel:** Có phụ thuộc callback phải chạy đủ hoặc theo thứ tự cụ thể không?
12. **Kiểm thử:** Có ví dụ biên, test không sửa đối số và kết quả ổn định khi input cố định không?
13. **Thiết kế:** Những thao tác hiệu ứng còn lại đã được đặt ở shell/adapter với trách nhiệm rõ chưa?

Nếu câu trả lời cho một mục quan trọng là “không rõ”, hãy kiểm tra implementation/dependency thay vì gắn nhãn dựa vào tên phương thức hoặc annotation.

## 37. Bài tập thực hành

### Bài 1 — Phân biệt hai điều kiện

```java
static int calculate(int x) {
    System.out.println("called");
    return x * 2;
}
```

Hàm có trả kết quả xác định không? Có thuần không?

**Đáp án:** Giá trị trả về xác định theo `x`, nhưng mỗi lần gọi còn ghi console, nên không thuần.

### Bài 2 — Đọc trạng thái ngoài

```java
static int threshold = 10;

static boolean passes(int score) {
    return score >= threshold;
}
```

Vì sao `passes(12)` chưa chắc luôn cho cùng output?

**Đáp án:** `threshold` là state ngoài có thể thay đổi. Đưa threshold thành đối số `passes(score, threshold)` để tính toán phụ thuộc đầu vào rõ ràng.

### Bài 3 — Danh sách mutable

Hàm `sum(List<Integer>)` chỉ cộng mà không sửa List. Có thể coi là thuần trong mọi tình huống Java không?

**Đáp án:** Nó có thể cung cấp ngữ nghĩa thuần nếu List giữ giá trị ổn định trong khi gọi và phần tử có nghĩa không đổi. Nếu caller/thread khác sửa cùng List trong lúc đọc, kết quả không còn xác định chỉ từ một snapshot ổn định; phải bảo đảm ownership/snapshot.

### Bài 4 — `final`

```java
final List<String> values = new ArrayList<>();
values.add("A");
```

Tại sao vẫn hợp lệ?

**Đáp án:** `final` chỉ cấm gán lại biến `values`, không biến `ArrayList` thành immutable.

### Bài 5 — Mutation nội bộ

Một hàm tạo `ArrayList` cục bộ, thêm dữ liệu, rồi trả `List.copyOf(result)`. Nó có nhất thiết không thuần chỉ vì gọi `add`?

**Đáp án:** Không. Nếu mutable state chỉ thuộc nội bộ, không bị rò và output ổn định theo input, hàm có thể thuần theo ngữ nghĩa giá trị.

### Bài 6 — Đồng hồ

`hasExpired(deadline)` gọi `Instant.now()`. Viết lại chữ ký cho logic miền thuần.

**Đáp án:** `hasExpired(Instant deadline, Instant now)`. Lấy `now` ở shell/biên và truyền vào.

### Bài 7 — Random

Vì sao truyền một đối tượng `Random` mutable cho hàm không khiến hàm gọi `nextInt()` trở thành thuần?

**Đáp án:** Lời gọi đọc và cập nhật state ẩn trong `Random`. Cần chuyển giá trị ngẫu nhiên thành input hoặc mô hình hóa trạng thái PRNG tường minh bằng giá trị.

### Bài 8 — Logging

Tại sao `calculateAndLog(x)` có thể phá tính thay thế biểu thức ngay cả khi luôn trả cùng kết quả?

**Đáp án:** Thay lời gọi bằng literal có thể bỏ mất log. Log là side effect quan sát được.

### Bài 9 — Hợp thành

Cho `f(x)=2x` và `g(x)="value="+x`. Viết hợp thành bằng `Function.andThen`.

**Đáp án:** `Function<Integer,Integer> f = x -> x*2;` và `Function<Integer,String> g = x -> "value="+x;`, sau đó `f.andThen(g)`.

### Bài 10 — Stream

Vì sao callback `map(n -> { shared.add(n); return n*2; })` có thể nguy hiểm khi chuyển sang `parallelStream`?

**Đáp án:** Nó sửa collection dùng chung; có thể gây race nếu `shared` không thread-safe. Dùng collector hoặc tách effect ở nơi chịu trách nhiệm rõ.

### Bài 11 — Đệ quy

Một hàm factorial dùng vòng `for` với biến `result` cục bộ có thể thuần không?

**Đáp án:** Có, nếu không rò state hoặc tạo side effect ngoài, và trả kết quả theo input xác định. Không bắt buộc viết đệ quy để là hàm thuần.

### Bài 12 — Exception và miền

`divide(a,b)` ném khi `b=0`. Có nên nói nó là hàm toàn phần từ `int×int` tới `int`?

**Đáp án:** Không. Nó có miền hợp lệ loại trừ `b=0` hoặc cần kiểu kết quả chứa nhánh lỗi để biểu diễn mọi input có nghĩa.

### Bài 13 — Identity của object

Hàm `new Point(0,0)` trả một record mới mỗi lần. Vì sao `==` giữa hai kết quả không phải test giá trị thuần phù hợp?

**Đáp án:** `==` kiểm tra tham chiếu; hai object có thể khác identity nhưng bằng nhau theo giá trị. Dùng `equals` và hợp đồng miền, đồng thời biết giới hạn của referential transparency dưới mọi cách quan sát Java.

### Bài 14 — Tính đúng số học

Một hàm chỉ cộng `int` rồi trả kết quả, không side effect. Nó có thể thuần nhưng sai nghiệp vụ không?

**Đáp án:** Có. Khi tràn `int`, phép tính vẫn xác định theo Java nhưng kết quả có thể sai tổng tiền thực. Pure không thay cho kiểm soát miền số và validation.

### Bài 15 — Kiểm thử

Nếu hàm trả cùng giá trị sau 100 lần gọi trong unit test, đã chứng minh nó thuần chưa?

**Đáp án:** Chưa. Nó có thể ghi log, cập nhật metrics hoặc mutate state khác mà output không đổi. Cần phân tích dependency/side effects và test phù hợp.

### Bài 16 — Memoization

Tại sao cache factorial hợp lý hơn cache một API trả tỷ giá “hiện hành” chỉ theo cặp tiền?

**Đáp án:** Factorial xác định theo `n`; tỷ giá thay đổi theo thời gian. Cache tỷ giá cần version, thời điểm hoặc TTL và chính sách consistency, nếu không dễ trả dữ liệu stale.

### Bài 17 — Idempotency

Một API đặt trạng thái đơn hàng thành `CANCELLED` có thể idempotent. Nó có phải pure function không?

**Đáp án:** Không nếu nó thực hiện ghi state/I/O. Idempotency nói về tác động khi lặp thao tác, không loại bỏ side effect.

### Bài 18 — Functional Core, Imperative Shell

Hãy chia quy trình “tải giỏ hàng, tính giảm giá, ghi đơn, gửi email” thành pure core và shell.

**Đáp án:** Shell tải giỏ hàng và chính sách, biến thành snapshot; pure core tính số tiền và tạo quyết định/giá trị đơn hàng; shell ghi transaction, gửi email sau khi xác nhận điều kiện và xử lý retry/idempotency. Pure core không gọi DB hoặc email.

## 38. Tổng kết

**Hàm thuần** là phép biến đổi có **kết quả chỉ phụ thuộc giá trị đầu vào** và **không tạo side effect quan sát được**. Hai điều kiện độc lập: hàm ghi log vẫn không thuần dù trả giá trị xác định; hàm đọc đồng hồ hoặc biến global vẫn không thuần dù không ghi trạng thái.

Tính thuần hỗ trợ **referential transparency theo hợp đồng giá trị**, suy luận cục bộ, hợp thành, kiểm thử lặp lại, tái sử dụng kết quả và chia tách xử lý. Dữ liệu bất biến, defensive copying và quyền sở hữu rõ giúp tránh state ngoài đổi trong lúc tính. Một hàm có thể dùng accumulator mutable cục bộ mà vẫn giữ ngữ nghĩa thuần khi không rò mutation; ngược lại, `static`, `final`, `record`, lambda và dependency injection không tự tạo tính thuần.

Trong Java, cần nhớ các giới hạn: caller có thể quan sát identity của object, exception là một phần của điều khiển, dữ liệu mutable có thể thay đổi giữa các lần gọi, lazy Stream có thể dừng sớm, và tính đúng số học/transaction cần hợp đồng riêng. **Thuần không đồng nghĩa tự động nhanh, đúng nghiệp vụ, thread-safe hoặc idempotent**.

Một thiết kế thực dụng sử dụng **functional core / imperative shell**: lấy dữ liệu/đồng hồ/random và thực hiện I/O ở ranh giới; đưa các giá trị đã xác định vào lõi; để lõi trả giá trị hoặc quyết định; shell thực thi hiệu ứng với xử lý lỗi và tính nhất quán phù hợp.

**Nguyên tắc quan trọng nhất:** Hãy làm cho đầu vào và hiệu ứng của mỗi phép tính trở nên rõ ràng. Khi có thể thay một lời gọi bằng kết quả theo giá trị mà không đổi ý nghĩa chương trình, ta có một nền tảng đáng tin cậy để xây phần mềm dễ suy luận, hợp thành và kiểm thử.


