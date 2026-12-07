# Quy tắc nắm giữ biến cục bộ final hoặc effectively final

Trong Java, một biểu thức lambda có thể sử dụng tên biến được khai báo **bên ngoài thân lambda**. Khả năng này gọi là **nắm giữ biến** (*variable capture*) và là cơ sở để tạo những hàm nhỏ có sẵn một phần dữ liệu cấu hình. Tuy nhiên, Java áp dụng một quy tắc quan trọng: **biến cục bộ, tham số phương thức và những biến tương tự thuộc phạm vi bao ngoài được lambda sử dụng phải là `final` hoặc *effectively final*.**

Ví dụ:

```java
import java.util.function.IntUnaryOperator;

class Example {
    static IntUnaryOperator addBase(int base) {
        return number -> number + base;
    }

    public static void main(String[] args) {
        IntUnaryOperator add10 = addBase(10);
        System.out.println(add10.applyAsInt(7)); // 17
    }
}
```

Lambda `number -> number + base` nhận `number` làm tham số của chính nó, đồng thời sử dụng `base` đến từ phương thức bao ngoài. `base` là một **tham số được nắm giữ**. Dù `addBase` đã kết thúc khi `add10` được gọi, lambda vẫn có thể sử dụng giá trị `base` thuộc lần gọi đã tạo ra nó.

Quy tắc này thường khiến người học thắc mắc: vì sao `base` không có từ khóa `final` mà vẫn hợp lệ? Tại sao có thể thay đổi thuộc tính của đối tượng được nắm giữ, nhưng không thể gán lại chính biến cục bộ trỏ tới đối tượng đó? Và tại sao một lambda dùng trong `Stream` vẫn có thể gây tác dụng phụ?

Bài học trong chương **Lambda trong Java** sẽ giải thích chính xác các quy tắc biên dịch, phạm vi tên, vòng đời giá trị và sự khác nhau giữa **nắm giữ một liên kết cục bộ** với **thay đổi trạng thái của một đối tượng**. Các ví dụ sử dụng Java 17 hoặc cú pháp Java đã có từ những phiên bản sớm hơn, không cần thư viện ngoài.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện biến được lambda nắm giữ và giải thích ý nghĩa của `final` và *effectively final*.
2. Xác định đoạn Java nào biên dịch được, đoạn nào báo lỗi liên quan đến capture hoặc *definite assignment*.
3. Phân biệt **gán lại biến tham chiếu** với **thay đổi đối tượng được tham chiếu**; không nhầm `final` với tính bất biến sâu.
4. Giải thích phạm vi từ vựng (*lexical scope*), việc che khuất tên (*shadowing*) và ý nghĩa của `this` trong lambda so với anonymous class.
5. Viết đúng lambda trong vòng `for`, enhanced `for`, Stream và tác vụ bất đồng bộ.
6. Tránh dùng mảng một phần tử hoặc `AtomicInteger` chỉ để lách quy tắc capture khi có giải pháp thuần khiết hơn.
7. Phân tích ảnh hưởng của việc capture dữ liệu tới vòng đời đối tượng, tính thuần khiết, kiểm thử, đồng thời và hiệu năng.

## 1. Lambda có thể tham chiếu tới tên từ phạm vi bao ngoài

Java xác định lambda theo **kiểu đích** (*target type*) là một *functional interface* — giao diện chỉ có một phương thức trừu tượng theo quy tắc SAM (*single abstract method*). Những kiểu quen thuộc là `Function<T,R>`, `Predicate<T>`, `Consumer<T>`, `Supplier<T>` và `Runnable`.

```java
import java.util.function.Function;

class Greeting {
    static Function<String, String> withPrefix(String prefix) {
        return name -> prefix + name;
    }

    public static void main(String[] args) {
        Function<String, String> hello = withPrefix("Xin chào, ");
        System.out.println(hello.apply("An")); // Xin chào, An
    }
}
```

Ta có hai nhóm tên trong ví dụ:

| Tên | Được khai báo ở đâu? | Vai trò |
| --- | --- | --- |
| `name` | Danh sách tham số của lambda | Đối số được cung cấp khi gọi `apply` |
| `prefix` | Tham số phương thức `withPrefix` | Giá trị được lambda **capture** từ phạm vi bao ngoài |
| `hello` | Biến cục bộ trong `main` | Lưu tham chiếu đến đối tượng hàm; không phải biến mà lambda phía trên capture |

Về mặt mô hình, một lambda dùng tên tự do từ phạm vi bao ngoài tạo thành một **closure**: hành vi của hàm đi kèm các giá trị cần thiết để thực hiện nó. Cụ thể Java triển khai lambda ra sao là chi tiết của trình biên dịch/runtime; người lập trình nên dựa vào **ngữ nghĩa ngôn ngữ**, không dựa vào giả định rằng lambda luôn được biến thành một anonymous class hoặc luôn lưu giá trị trong một trường có tên nhất định.

Quy tắc `final`/*effectively final* áp dụng đặc biệt cho **biến cục bộ và tham số thuộc phạm vi bao ngoài được lambda tham chiếu**. Nó không nói rằng mọi dữ liệu mà lambda sử dụng phải bất biến, cũng không cấm lambda cập nhật các trường của một đối tượng.

## 2. `final` khác *effectively final* như thế nào?

### 2.1. Biến khai báo tường minh `final`

```java
import java.util.function.IntUnaryOperator;

class FinalCapture {
    static IntUnaryOperator createAdder() {
        final int base = 10;
        return value -> value + base;
    }
}
```

Khi khai báo `final int base = 10;`, Java **không cho gán lại** `base` sau khi đã được khởi tạo. Lambda có thể sử dụng nó.

### 2.2. Biến *effectively final*

```java
import java.util.function.IntUnaryOperator;

class EffectiveFinalCapture {
    static IntUnaryOperator createAdder() {
        int base = 10; // Không viết final.
        return value -> value + base;
    }
}
```

`base` không có từ khóa `final` nhưng **không bị gán lại** sau khi nhận giá trị. Java coi nó là *effectively final* (có hiệu lực như final đối với quy tắc capture).

**Định nghĩa thực hành:** một biến cục bộ hoặc tham số không khai báo `final` được coi là *effectively final* nếu trong những trường hợp biên dịch xét tới, nó tuân theo điều kiện không bị gán lại trái với quy tắc `final`. Với biến cục bộ chưa khởi tạo tại chỗ, một phép gán khởi tạo hợp lệ khi biến còn *definitely unassigned* vẫn có thể bảo toàn trạng thái *effectively final*.

Đối với những biến đã có giá trị khởi tạo, bảng sau cho thấy các trường hợp thường gặp:

| Cách viết | Có thể capture? | Vì sao? |
| --- | --- | --- |
| `final int n = 5;` | Có | Khai báo `final` |
| `int n = 5;`, không thay đổi sau đó | Có | *Effectively final* |
| `int n = 5; n = 6;` | Không | Gán lại |
| `int n = 5; n += 1;` | Không | Phép gán tổng hợp cũng thay đổi biến |
| `int n = 5; n++;` | Không | Tăng biến là một thao tác thay đổi biến |
| `int n = 5; n = n;` | Không | Dù giá trị không đổi, vẫn có phép gán lại |
| `final List<String> xs = new ArrayList<>(); xs.add("A");` | Có | Tham chiếu `xs` không bị gán lại; đối tượng có thể mutable |
| Tham số `int offset` chưa từng được gán lại | Có | Tham số cũng có thể *effectively final* |

Việc xác định *effectively final* là **quy tắc tĩnh lúc biên dịch**, không phải kiểm tra giá trị lúc chạy. Trình biên dịch xét cú pháp điều khiển và các phép gán, không chờ chương trình chạy để xem “giá trị thực tế có thay đổi không”.

### 2.3. Đoạn mã không biên dịch được

```java
import java.util.function.IntSupplier;

class InvalidCapture {
    static IntSupplier example() {
        int counter = 0;
        IntSupplier read = () -> counter; // LỖI BIÊN DỊCH.
        counter++;
        return read;
    }
}
```

Lỗi thường có nội dung tương tự:

```text
local variables referenced from a lambda expression
must be final or effectively final
```

Đặc biệt, **gán lại sau dòng tạo lambda vẫn làm capture không hợp lệ**. Đừng hiểu “tại thời điểm tạo lambda, biến chưa thay đổi” là đủ: phải xét toàn bộ những phép gán có liên quan theo quy tắc ngôn ngữ.

Một ví dụ khác:

```java
int base = 10;
base = 10;                 // Gán lại cùng giá trị.
IntUnaryOperator f = x -> x + base; // LỖI BIÊN DỊCH.
```

Việc gán lại `10` không giúp biến giữ trạng thái *effectively final*, vì luật không xét việc hai giá trị tình cờ bằng nhau.

## 3. Khởi tạo đúng một lần và *definite assignment*

Không phải biến nào chưa khởi tạo ngay khi khai báo cũng bị cấm capture. Java phân biệt:

- **Definitely assigned:** biến chắc chắn đã có giá trị trước khi được đọc.
- **Effectively final:** biến không bị gán lại theo cách phá vỡ điều kiện capture.

Hai điều kiện này phải được thỏa **đồng thời**.

### 3.1. Khởi tạo theo hai nhánh loại trừ nhau

```java
import java.util.function.IntUnaryOperator;

class BranchCapture {
    static IntUnaryOperator build(boolean vip) {
        int bonus;
        if (vip) {
            bonus = 20;
        } else {
            bonus = 5;
        }

        return points -> points + bonus; // Hợp lệ.
    }
}
```

`bonus` chỉ được khởi tạo đúng một lần **trên mỗi đường đi** và được bảo đảm có giá trị trước lambda. Do đó nó có thể được coi là *effectively final*. Trái lại, nếu một nhánh không gán giá trị, việc đọc `bonus` có thể vi phạm *definite assignment*:

```java
import java.util.function.IntSupplier;

class MissingAssignment {
    static IntSupplier bad(boolean flag) {
        int result;
        if (flag) {
            result = 1;
        }

        return () -> result; // LỖI: result có thể chưa được khởi tạo.
    }
}
```

### 3.2. Dùng biểu thức để làm ý định rõ hơn

Một cách viết ngắn, dễ kiểm tra là xác định giá trị bằng biểu thức:

```java
int bonus = vip ? 20 : 5;
IntUnaryOperator addBonus = points -> points + bonus;
```

Khi viết hàm thuần khiết, cách này thường giúp người đọc nhận ra `bonus` là dữ liệu cấu hình **đã cố định cho lambda**, thay vì một biến dùng để tích lũy thay đổi trong nhiều bước.

### 3.3. Tham số phương thức cũng chịu quy tắc

```java
import java.util.function.Function;

class ParameterCapture {
    static Function<String, String> append(String suffix) {
        return text -> text + suffix; // suffix effectively final.
    }
}
```

Nhưng:

```java
import java.util.function.Function;

class BadParameterCapture {
    static Function<String, String> append(String suffix) {
        suffix = suffix.trim();
        return text -> text + suffix; // LỖI: suffix bị gán lại.
    }
}
```

Cách sửa là dùng **biến mới**:

```java
import java.util.function.Function;

class NormalizedParameterCapture {
    static Function<String, String> append(String suffix) {
        String normalizedSuffix = suffix.trim();
        return text -> text + normalizedSuffix;
    }
}
```

`normalizedSuffix` được gán một lần và được lambda capture. Biến `suffix` có thể tiếp tục được dùng ở phần khác nếu cần, nhưng nên tránh thay đổi tham số như một chỗ chứa trạng thái tạm khi có thể dùng tên diễn đạt ý nghĩa.

## 4. Lambda nắm giữ **giá trị của biến cục bộ**, không nắm giữ một “ô biến có thể gán lại”

Xét:

```java
import java.util.function.IntSupplier;

class CapturedValue {
    static IntSupplier create() {
        int base = 10;
        return () -> base;
    }

    public static void main(String[] args) {
        IntSupplier supplier = create();
        System.out.println(supplier.getAsInt()); // 10
    }
}
```

Phương thức `create` đã kết thúc, nhưng `supplier` vẫn cho kết quả `10`. Một mô hình tinh thần hữu ích là lambda mang theo **giá trị cần thiết** của `base`. Với kiểu nguyên thủy như `int`, đó là giá trị số; với kiểu tham chiếu, đó là **giá trị tham chiếu tới đối tượng**.

Không nên hình dung lambda giữ một đường trỏ đặc biệt đến “ô biến cục bộ trên stack” để cho phép mã ở nơi khác gán lại nó. Java không cung cấp mô hình capture biến cục bộ có thể gán lại kiểu đó. Đây là một lý do thực tế để Java giới hạn capture vào `final`/*effectively final*.

Nhưng quy tắc **không có nghĩa** đối tượng được nắm giữ phải bất biến, cũng **không có nghĩa** Java sao chép sâu đối tượng mỗi khi tạo lambda.

## 5. `final` của tham chiếu không làm đối tượng bất biến

### 5.1. Một đối tượng mutable vẫn có thể thay đổi

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

class MutableReference {
    static void example() {
        final List<String> names = new ArrayList<>();
        IntSupplier size = () -> names.size();

        System.out.println(size.getAsInt()); // 0
        names.add("An");
        System.out.println(size.getAsInt()); // 1
    }

    public static void main(String[] args) {
        example();
    }
}
```

Đoạn mã hợp lệ vì **biến tham chiếu `names` không bị gán lại**. Nhưng đối tượng `ArrayList` được tham chiếu vẫn thay đổi; lambda đọc **trạng thái hiện tại của đối tượng** mỗi lần gọi.

Thậm chí không cần từ khóa `final`:

```java
List<String> names = new ArrayList<>();
Runnable addName = () -> names.add("Bình"); // Hợp lệ về capture.
addName.run();
```

`names` vẫn *effectively final* nếu không được gán sang danh sách khác. `addName` có tác dụng phụ lên danh sách; **được phép biên dịch** không đồng nghĩa **thuần khiết** hoặc **an toàn khi chạy nhiều luồng**.

### 5.2. Gán lại tham chiếu là chuyện khác

```java
List<String> names = new ArrayList<>();
Runnable addName = () -> names.add("An"); // LỖI BIÊN DỊCH.
names = new ArrayList<>();                // Gán lại biến names.
```

Phép gán mới không sửa đối tượng cũ; nó thay đổi **liên kết của biến cục bộ** `names`. Vì thế lambda không được phép capture biến đó.

| Thao tác | Thay đổi biến tham chiếu? | Thay đổi đối tượng? | Ảnh hưởng tới *effectively final* |
| --- | --- | --- | --- |
| `names.add("A")` | Không | Có | Không phá điều kiện capture |
| `names.clear()` | Không | Có | Không phá điều kiện capture |
| `names = new ArrayList<>()` | Có | Tùy trường hợp | Phá điều kiện capture |
| `names = names` | Có (về cú pháp gán) | Không | Phá điều kiện capture |
| `names.get(0)` | Không | Không nếu chỉ đọc | Không phá điều kiện capture |

### 5.3. “Bản chụp” phải được tạo có chủ đích

Nếu muốn lambda thấy **một trạng thái đã cố định**, ta phải xây dựng dữ liệu snapshot:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

class SnapshotExample {
    static Supplier<List<String>> snapshotSupplier(List<String> source) {
        List<String> snapshot = List.copyOf(source);
        return () -> snapshot;
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>(List.of("An"));
        Supplier<List<String>> supplier = snapshotSupplier(names);

        names.add("Bình");
        System.out.println(supplier.get()); // [An]
    }
}
```

`List.copyOf` tạo một danh sách **không cho phép sửa thông qua API của nó** và, với ví dụ `String` là phần tử bất biến, dữ liệu trong snapshot được giữ ổn định. Đây vẫn là **sao chép nông**: nếu các phần tử là đối tượng mutable, danh sách kết quả có thể giữ chung tham chiếu tới chúng. `List.copyOf` không tự sao chép sâu mọi phần tử.

Vì vậy cần phân biệt ba tính chất:

1. **Biến tham chiếu không bị gán lại:** `final`/*effectively final*.
2. **Bộ chứa không cho sửa:** `List.copyOf` hoặc một kiểu immutable collection phù hợp.
3. **Cấu trúc dữ liệu bất biến sâu:** tất cả phần tử và đối tượng con liên quan cũng không thay đổi hoặc được copy phù hợp.

Ba điều này **không tương đương**.

## 6. Biến cục bộ khác trường instance và trường static

Quy tắc *effectively final* nói trên áp dụng cho **biến cục bộ và tham số được capture**, không phải mọi trường của một đối tượng.

```java
import java.util.function.IntSupplier;

class CounterService {
    private int count = 0;

    IntSupplier reader() {
        return () -> count; // Hợp lệ.
    }

    void increment() {
        count++;
    }
}
```

`count` là **trường của instance**, không phải biến cục bộ trong phương thức `reader`. Java cho phép lambda đọc trường mutable, và các phương thức khác có thể thay đổi trường đó. Điều này không vi phạm luật capture biến cục bộ.

Tương tự, một trường `static` có thể được lambda đọc hoặc ghi tùy quyền truy cập và khai báo `final` của chính trường. Ví dụ:

```java
class GlobalMetrics {
    static int hits = 0;

    static Runnable recordHit() {
        return () -> hits++; // Hợp lệ về cú pháp; có tác dụng phụ.
    }
}
```

Đừng suy từ tính hợp lệ này rằng việc tăng `hits` là an toàn khi chạy song song. `hits++` gồm các bước đọc/tính/ghi và **không phải thao tác nguyên tử** với mọi cạnh tranh luồng; còn có các yêu cầu về đồng bộ và *visibility* theo Java Memory Model.

### Capture trường thông qua `this`

```java
import java.util.function.Supplier;

class GreetingService {
    private String prefix = "Xin chào ";

    Supplier<String> greeting(String name) {
        return () -> this.prefix + name;
    }

    void changePrefix(String newPrefix) {
        this.prefix = newPrefix;
    }
}
```

`name` là tham số phương thức nên phải *effectively final*; `prefix` là trường của đối tượng nên có thể thay đổi. Lambda sử dụng `this.prefix` từ instance hiện tại. Một lời gọi `greeting("An")` có thể trả kết quả khác nhau nếu trường `prefix` bị thay đổi trước những lần gọi `Supplier.get()` về sau.

## 7. Phạm vi từ vựng, che khuất tên và `this`

Java lambda có **lexical scope**: tên được phân giải theo vị trí khai báo trong mã nguồn, không tự động tìm biến cục bộ ở hàm gọi lambda sau này.

### 7.1. Không khai báo lại tên biến cục bộ của phạm vi bao ngoài trong lambda

```java
import java.util.function.IntUnaryOperator;

class Shadowing {
    void example() {
        int offset = 10;

        IntUnaryOperator bad = offset -> offset + 1;
        // LỖI BIÊN DỊCH: tham số lambda không được đặt trùng tên
        // biến cục bộ offset ở phạm vi bao ngoài đang bao phủ nó.
    }
}
```

Đây là một khác biệt quan trọng so với việc tạo một khối mới tùy ý hoặc một anonymous class. Lambda trong Java **không tạo ra một cấp phạm vi tên có thể tự do che khuất tên biến cục bộ** đang nằm trong phạm vi bao ngoài theo cách mà nhiều người kỳ vọng.

Cách viết đúng:

```java
int offset = 10;
IntUnaryOperator addOffset = value -> value + offset;
```

Nên dùng tên biến thể hiện vai trò rõ ràng: `offset` là giá trị cấu hình của closure, `value` là đối số được cung cấp khi gọi lambda.

### 7.2. `this` trong lambda khác `this` trong anonymous class

```java
class ScopeDemo {
    private final String label = "outer";

    Runnable lambda() {
        return () -> System.out.println(this.label);
        // this là instance ScopeDemo bao ngoài.
    }

    Runnable anonymous() {
        return new Runnable() {
            private final String label = "inner";

            @Override
            public void run() {
                System.out.println(this.label);
                // this là instance anonymous Runnable.
            }
        };
    }
}
```

Trong lambda, `this` trỏ tới instance của lớp bao ngoài nơi biểu thức lambda xuất hiện. Trong anonymous class, `this` trỏ tới instance của anonymous class đó. Sự khác nhau này ảnh hưởng cách truy cập trường, phương thức, khóa đồng bộ và các tham chiếu được giữ lại.

Với anonymous class, việc tham chiếu **biến cục bộ của phương thức bao ngoài** cũng cần `final`/*effectively final*. Không được hiểu anonymous class là một cơ chế lách quy tắc capture.

## 8. Capture trong vòng lặp: vì sao `for` và enhanced `for` khác nhau?

### 8.1. Sai: capture biến đếm của vòng `for` cổ điển

```java
import java.util.ArrayList;
import java.util.List;

class WrongLoopCapture {
    static List<Runnable> build() {
        List<Runnable> tasks = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            tasks.add(() -> System.out.println(i));
            // LỖI BIÊN DỊCH: i được i++ thay đổi.
        }

        return tasks;
    }
}
```

Không thể capture `i` vì `i++` thay đổi biến `i` trong các vòng lặp. Việc “chỉ dùng nó để in” trong thân lambda không làm `i` trở thành *effectively final*.

### 8.2. Đúng: tạo một biến cục bộ mới trong từng lần lặp

```java
import java.util.ArrayList;
import java.util.List;

class FixedLoopCapture {
    static List<Runnable> build() {
        List<Runnable> tasks = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            final int index = i;
            tasks.add(() -> System.out.println(index));
        }

        return tasks;
    }

    public static void main(String[] args) {
        build().forEach(Runnable::run); // In 0, 1, 2.
    }
}
```

Mỗi lượt lặp tạo một biến `index` riêng, được gán một lần và không bị thay đổi. Các lambda tương ứng giữ các giá trị `0`, `1`, `2` theo ngữ nghĩa capture. Có thể bỏ từ khóa `final` nếu `index` vẫn *effectively final*.

### 8.3. Enhanced `for`: biến lặp của mỗi lượt có thể được capture

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

class EnhancedForCapture {
    static List<Supplier<String>> build(List<String> names) {
        List<Supplier<String>> tasks = new ArrayList<>();

        for (String name : names) {
            tasks.add(() -> name);
        }

        return tasks;
    }

    public static void main(String[] args) {
        List<Supplier<String>> tasks =
            build(List.of("An", "Bình", "Chi"));

        tasks.forEach(t -> System.out.println(t.get()));
    }
}
```

Trong enhanced `for`, biến lặp được xem như biến riêng cho từng lượt lặp theo quy tắc ngôn ngữ, nên việc capture `name` ở ví dụ này hợp lệ **nếu không gán lại `name` trong thân vòng lặp**.

Không nên dùng kết luận này để suy rằng có thể capture mọi biến được cập nhật trong bất cứ loại vòng lặp nào. Hãy xét **vị trí khai báo và số lần gán của chính biến được capture**.

## 9. Vì sao quy tắc capture không tự tạo ra pure function?

Hãy so sánh hai lambda cùng được phép biên dịch:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;
import java.util.function.IntSupplier;

class PurityContrast {
    static void example() {
        int base = 10;
        IntUnaryOperator pureAdder = x -> x + base;

        AtomicInteger counter = new AtomicInteger();
        IntSupplier stateful = () -> counter.incrementAndGet();

        System.out.println(pureAdder.applyAsInt(5)); // 15
        System.out.println(pureAdder.applyAsInt(5)); // 15

        System.out.println(stateful.getAsInt()); // 1
        System.out.println(stateful.getAsInt()); // 2
    }
}
```

`base` và `counter` đều là biến cục bộ *effectively final*. Nhưng:

- `pureAdder` chỉ đọc `base` và đối số, trả về kết quả số học. Với giả định số học phù hợp, cùng đầu vào cho cùng kết quả và không có hiệu ứng bên ngoài.
- `stateful` thay đổi **đối tượng `AtomicInteger` được tham chiếu**. Mỗi lần gọi có thể trả một giá trị khác nhau. Nó không thuần khiết.

**Tính thuần khiết** không được quyết định chỉ bằng từ khóa `final` hoặc cú pháp lambda. Cần xét toàn bộ phụ thuộc, dữ liệu mutable và tác dụng phụ như I/O, thời gian, ngẫu nhiên, cập nhật trạng thái.

### 9.1. Cách tái cấu trúc để phụ thuộc trở nên tường minh

Thay vì để lambda đọc một đối tượng `settings` có thể thay đổi:

```java
class MutableSettings {
    int discountPercent = 10;
}

MutableSettings settings = new MutableSettings();
IntUnaryOperator bad = price -> price * (100 - settings.discountPercent) / 100;
```

Ta có thể đưa số phần trăm chiết khấu vào **giá trị được chốt**:

```java
int discountPercent = settings.discountPercent;

IntUnaryOperator calculateDiscountedPrice =
    price -> price * (100 - discountPercent) / 100;
```

Giờ kết quả không đổi khi đối tượng `settings` bị sửa sau đó. Tuy nhiên, biểu thức chỉ mang tính **minh họa**: phép nhân `int` có thể tràn số, và bài toán tiền thực tế nên dùng kiểu tiền/phép tính làm tròn phù hợp. Việc tách dữ kiện thành biến cục bộ không tự giải quyết tính đúng số học.

## 10. Lambda trong Stream: *effectively final* và tác dụng phụ là hai câu hỏi riêng

Các Stream trong Java thường cho phép diễn đạt pipeline dữ liệu bằng hàm bậc cao:

```java
import java.util.List;

class StreamExample {
    static List<Integer> aboveThreshold(
        List<Integer> values,
        int threshold
    ) {
        return values.stream()
            .filter(value -> value > threshold)
            .toList();
    }
}
```

`threshold` là tham số phương thức *effectively final*, nên lambda trong `filter` có thể capture nó. Pipeline dễ suy luận vì predicate chỉ phụ thuộc `value` và `threshold`.

### 10.1. Không thể dùng biến cộng dồn cục bộ thông thường trong lambda

```java
int sum = 0;
values.forEach(value -> sum += value); // LỖI BIÊN DỊCH.
```

`sum += value` cố gán lại biến `sum` từ phạm vi bao ngoài, phá quy tắc capture. Điều này hướng người lập trình đến các phép tổng hợp rõ mục đích:

```java
int sum = values.stream()
    .mapToInt(Integer::intValue)
    .sum();
```

Không cần sửa biến ngoài lambda. Bộ thực thi Stream quản lý phép tích lũy, còn code thể hiện rõ **muốn tính tổng**, thay vì giấu accumulator mutable.

### 10.2. Dùng hộp mutable để lách quy tắc — hợp lệ nhưng dễ rủi ro

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sum = new AtomicInteger();
values.forEach(value -> sum.addAndGet(value)); // Biên dịch được.
```

`sum` là biến tham chiếu *effectively final*; các lần gọi `addAndGet` thay đổi **nội dung đối tượng**. Nhưng code:

- Có **tác dụng phụ** ở bên ngoài callback.
- Khi đổi sang Stream song song, việc thao tác với một điểm trạng thái dùng chung có thể tạo **tranh chấp hiệu năng**; `AtomicInteger` chỉ bảo đảm các thao tác nguyên tử của nó, không khiến mọi workflow liên quan tự trở thành atomic.
- Khó hơn khi áp dụng các phép biến đổi dựa trên luật của Stream hoặc yêu cầu callback **non-interfering** và thường **stateless**.

Trong đa số phép cộng thông thường, `mapToInt(...).sum()` hoặc một `reduce` đúng luật rõ hơn. Với phép tổng lớn có thể tràn `int`, hãy xem xét `mapToLong`, số nguyên chính xác lớn hơn hoặc quy tắc kiểm tra tràn phù hợp yêu cầu.

### 10.3. Không sửa nguồn dữ liệu đang được Stream xử lý

```java
List<String> names = new java.util.ArrayList<>(List.of("An", "Bình"));

// Không nên thay đổi names ngay trong pipeline duyệt names:
// names.stream().forEach(name -> names.add(name.toUpperCase()));
```

Lambda ở dòng chú thích có thể hợp lệ về **capture** vì tham chiếu `names` không bị gán lại, nhưng việc thay đổi **nguồn của Stream trong lúc đang duyệt** có thể vi phạm hợp đồng duyệt, gây lỗi hoặc kết quả khó dự đoán. Quy tắc *effectively final* **không** thay thế yêu cầu tránh can thiệp vào nguồn dữ liệu (*non-interference*).

### 10.4. Stream là pipeline có thể đánh giá lười

```java
import java.util.List;
import java.util.stream.Stream;

class LazyStream {
    static void example() {
        int multiplier = 3;

        Stream<Integer> pipeline = List.of(1, 2, 3)
            .stream()
            .map(x -> x * multiplier);

        List<Integer> result = pipeline.toList();
        // [3, 6, 9]
    }
}
```

Lệnh `map` ở Stream thường thiết lập **phép biến đổi trung gian**, còn một terminal operation như `toList()` mới yêu cầu đánh giá. `multiplier` vẫn phải *effectively final* khi được tham chiếu trong lambda; tính lười không cho phép gán lại biến cục bộ rồi kỳ vọng lambda sẽ đọc “giá trị mới” vào thời điểm terminal operation chạy.

Ngược lại, nếu lambda đọc **trường mutable hoặc đối tượng mutable**, giá trị quan sát được có thể phụ thuộc thời điểm thực sự chạy pipeline — đó là một lý do nữa để ưu tiên các hàm thuần khiết khi làm việc với Stream.

## 11. Capture trong tác vụ bất đồng bộ và môi trường nhiều luồng

Một lambda có thể được chạy **sau** thời điểm tạo ra nó, hoặc trên luồng khác. Đây là nơi phân biệt giá trị capture với trạng thái mutable trở nên đặc biệt quan trọng.

```java
import java.util.concurrent.CompletableFuture;

class AsyncCapture {
    static CompletableFuture<String> greeting(String name) {
        String prefix = "Xin chào ";

        return CompletableFuture.supplyAsync(
            () -> prefix + name
        );
    }
}
```

`name` và `prefix` là các giá trị được capture hợp lệ; phương thức `greeting` có thể trả về trước khi lambda thực thi xong. Việc chúng là *effectively final* giúp tránh một lớp nhập nhằng về **gán lại chính biến cục bộ**.

Nhưng nếu capture đối tượng mutable dùng chung:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

class SharedStateCapture {
    static CompletableFuture<Integer> example() {
        List<String> names = new ArrayList<>();

        CompletableFuture<Integer> size = CompletableFuture.supplyAsync(
            () -> names.size()
        );

        names.add("An"); // Cùng một đối tượng có thể bị đọc/ghi đồng thời.
        return size;
    }
}
```

`names` vẫn *effectively final*, nhưng `ArrayList` không bảo đảm an toàn cho việc đọc/ghi đồng thời không được đồng bộ. Kết quả của `size` có thể phụ thuộc lịch chạy; trong những tình huống có tranh chấp dữ liệu, việc thiếu quan hệ *happens-before* còn làm hỏng các giả định về *visibility*.

### 11.1. Tham chiếu `final` không thay thế *thread safety*

Ba câu cần kiểm tra độc lập:

1. **Biên dịch:** biến cục bộ được capture có `final`/*effectively final* không?
2. **Tính thuần khiết:** lambda có đọc hoặc sửa trạng thái mutable hay tạo I/O không?
3. **An toàn đồng thời:** nếu chạy trên nhiều luồng, các thao tác trên dữ liệu dùng chung có đồng bộ/happens-before và hợp đồng thread-safety phù hợp không?

Một câu trả lời “có” cho (1) **không kéo theo** “có” cho (2) hoặc (3).

### 11.2. `AtomicInteger` giải quyết điều gì — và không giải quyết điều gì?

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger completed = new AtomicInteger();
Runnable markCompleted = () -> completed.incrementAndGet();
```

`incrementAndGet` là thao tác tăng nguyên tử của chính `AtomicInteger` theo hợp đồng của nó. Điều này hữu ích khi một bộ đếm thực sự được chia sẻ giữa nhiều luồng. Tuy nhiên:

- Lambda vẫn có **tác dụng phụ**.
- Kết hợp nhiều thao tác đọc/ghi riêng lẻ không tự tạo thành một transaction.
- Dùng `AtomicInteger` thay vì `reduce` cho phép tính thuần khiết thường làm code khó hiểu hơn và tăng tranh chấp.
- `AtomicInteger` không biến đối tượng khác trong hệ thống thành thread-safe.

Khi cần bộ đếm chia sẻ thực sự, hãy dùng công cụ đồng thời phù hợp và xác định rõ chủ sở hữu trạng thái. Khi chỉ cần tổng hợp dữ liệu, ưu tiên phép tính trả kết quả thay vì cập nhật một biến toàn cục hoặc một “hộp” mutable bị capture.

## 12. Những cách “lách luật” nên cân nhắc kỹ

### 12.1. Mảng một phần tử

```java
int[] counter = {0};
Runnable increase = () -> counter[0]++;

increase.run();
System.out.println(counter[0]); // 1
```

Đoạn code hợp lệ vì `counter` là **biến tham chiếu không bị gán lại**; nội dung mảng được sửa. Nhưng `counter[0]++` không tự an toàn khi nhiều luồng tranh chấp, đồng thời che giấu một giá trị mutable trong một API tưởng như chỉ nhận biến cục bộ.

Đây không phải cách làm cho phép capture biến cục bộ mutable. Ta chỉ **thay đổi mô hình** từ “biến số nguyên được gán lại” sang “đối tượng mảng có phần tử mutable”.

### 12.2. Dùng `AtomicReference` cho mọi vấn đề

```java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<String> message = new AtomicReference<>("start");
Runnable update = () -> message.set("done");
```

Đôi khi đây là công cụ cần thiết cho trạng thái dùng chung. Nhưng nếu toàn bộ công việc diễn ra tuần tự trong một phương thức, chỉ dùng `AtomicReference` để tránh giới hạn capture thường khiến code dài hơn mà không thêm ý nghĩa nghiệp vụ.

### 12.3. Tách phép tính thành hàm có tham số rõ ràng

Thay vì gom dữ liệu vào một hộp mutable:

```java
int[] total = {0};
prices.forEach(price -> total[0] += price);
```

hãy dùng phép gấp hoặc một hàm tổng hợp có đầu vào/đầu ra rõ ràng:

```java
int total = prices.stream()
    .mapToInt(Integer::intValue)
    .sum();
```

Để tính một giá trị nhiều bước, có thể dùng một helper bình thường:

```java
static int discountedAmount(int price, int discountPercent) {
    return price * (100 - discountPercent) / 100;
}
```

Ví dụ này chỉ trình bày **đầu vào tường minh**; khi tiền thật liên quan, cần xét tràn số, đơn vị và quy tắc làm tròn. Không cần ép mọi phép biến đổi nhỏ vào một lambda có capture nếu một phương thức thuần khiết đơn giản dễ hiểu hơn.

## 13. Ví dụ thực tế: cấu hình cố định trong một bộ lọc đơn hàng

Giả sử một dịch vụ đọc cấu hình giới hạn số lượng và lọc các đơn hàng đủ điều kiện. Ta có thể dùng một **factory** nhận cấu hình, trả về `Predicate` có capture dữ liệu ấy:

```java
import java.util.List;
import java.util.function.Predicate;

record Order(String id, int itemCount, boolean paid) {}

class OrderFilters {
    static Predicate<Order> eligible(int minItems) {
        if (minItems < 0) {
            throw new IllegalArgumentException("minItems must be >= 0");
        }

        return order ->
            order.paid() && order.itemCount() >= minItems;
    }

    static List<Order> filterEligible(
        List<Order> orders,
        Predicate<Order> rule
    ) {
        return orders.stream().filter(rule).toList();
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("A", 3, true),
            new Order("B", 1, true),
            new Order("C", 5, false)
        );

        Predicate<Order> rule = eligible(2);
        List<Order> selected = filterEligible(orders, rule);
        System.out.println(selected); // Chỉ đơn A.
    }
}
```

Phân tích:

1. `minItems` là tham số của `eligible` và không bị gán lại; nó được capture hợp lệ.
2. `order` là tham số của **chính lambda**, không phải biến capture.
3. `Order` là `record` bất biến theo các thành phần nguyên thủy trong ví dụ; predicate chỉ đọc dữ liệu, không sửa đơn hàng.
4. `rule` có thể được tái sử dụng nhiều lần với cùng ngưỡng, kể cả sau khi `eligible` trả về.
5. Muốn dùng ngưỡng mới, ta có thể tạo một `Predicate` mới bằng `eligible(4)` thay vì sửa một trường mutable dùng chung.

Thiết kế này giúp kiểm thử dễ dàng:

```java
Predicate<Order> rule = OrderFilters.eligible(2);

assert rule.test(new Order("X", 2, true));
assert !rule.test(new Order("Y", 1, true));
assert !rule.test(new Order("Z", 4, false));
```

Các lệnh `assert` chỉ chạy khi được bật theo cấu hình JVM, ví dụ `-ea`; trong dự án thật nên dùng test framework với assertion hoạt động theo hợp đồng kiểm thử. Đoạn mã trên minh họa bảng trường hợp kiểm tra một predicate thuần khiết.

### Nếu cấu hình thay đổi theo thời gian?

Không nên kỳ vọng một `Predicate` đã tạo bằng `eligible(2)` tự động đổi thành ngưỡng `4` khi file cấu hình đổi. Nó capture **giá trị đã được truyền** vào lần tạo lambda.

Nếu ứng dụng cần tái cấu hình, có hai lựa chọn rõ ràng:

- **Snapshot cấu hình:** tạo một predicate mới khi phát hiện cấu hình thay đổi, rồi thay thế tham chiếu predicate ở ranh giới điều phối với cơ chế đồng bộ phù hợp.
- **Đọc cấu hình lúc đánh giá:** lambda gọi một nguồn cấu hình mutable hay thread-safe mỗi lần chạy. Cách này có thể phù hợp với yêu cầu động, nhưng predicate không còn là pure function theo mô hình đầu vào `Order` đơn thuần; phải tính tới tính nhất quán và đồng thời.

Đừng âm thầm chọn cách thứ hai rồi vẫn suy luận về predicate như một hàm thuần khiết có ngưỡng cố định.

## 14. Các góc nhìn cần tách: capture, vòng đời và hiệu năng

### 14.1. Lambda có capture có thể giữ sống đối tượng

```java
import java.util.List;
import java.util.function.Supplier;

class RetainedReference {
    static Supplier<Integer> makeReader(List<?> buffer) {
        return () -> buffer.size();
    }
}
```

Nếu chương trình giữ `Supplier` lâu, nó có thể gián tiếp giữ **tham chiếu đến danh sách `buffer`**, ngăn đối tượng được thu gom rác trong thời gian còn có thể truy cập từ closure.

Đối với callback đăng ký lâu dài, scheduler, listener hoặc cache, đây là vấn đề về **vòng đời và quyền sở hữu tham chiếu**. Khi chỉ cần một số lượng nhỏ từ đối tượng, hãy cân nhắc capture một giá trị đã tính thay vì toàn bộ đối tượng:

```java
int bufferSize = buffer.size();
Supplier<Integer> reader = () -> bufferSize;
```

Chỉ làm vậy nếu nghiệp vụ thật sự muốn giữ **kích thước tại thời điểm tạo callback**. Nếu kích thước hiện tại phải luôn mới, cần một mô hình đọc trạng thái và quản lý vòng đời khác.

### 14.2. `this` cũng có thể bị giữ lại

Một lambda dùng `this` hoặc trường của instance có thể giữ liên kết tới instance bao ngoài. Trong listener có vòng đời dài, điều đó có thể vô tình kéo dài vòng đời của đối tượng và những tài nguyên nó sở hữu. Cần cân nhắc hủy đăng ký listener và quản lý lifecycle phù hợp.

### 14.3. Không nên suy đoán mọi chi tiết triển khai

Lambda không nhất thiết tương ứng với một anonymous class được tạo mới mỗi lần. Trình biên dịch và JVM có thể dùng cơ chế như `invokedynamic` và những tối ưu thích hợp. Tránh dựa vào:

- Số lượng object được cấp phát trong từng tình huống nếu chưa đo.
- Danh tính tham chiếu `==` của hai lambda có cùng thân.
- Giả định một lambda không capture phải được tái sử dụng như singleton theo cách quan sát được.
- Bất kỳ sơ đồ field nội bộ nào của đối tượng closure.

Khi cân nhắc chi phí capture, hãy **đo trên workload thực**, ưu tiên tính rõ ràng của ranh giới dữ liệu, độ an toàn đồng thời và khả năng kiểm thử trước.

## 15. Những ngộ nhận phổ biến

| Ngộ nhận | Điều đúng cần nhớ |
| --- | --- |
| “Biến chỉ được capture khi có từ khóa `final`.” | Biến *effectively final* cũng được capture. |
| “Chỉ xét các phép gán xảy ra trước khi tạo lambda.” | Một phép gán lại có liên quan **sau** biểu thức lambda vẫn có thể khiến toàn bộ đoạn mã không biên dịch. |
| “Gán lại cùng giá trị không làm mất *effectively final*.” | Quy tắc xét thao tác gán, không chỉ so sánh giá trị. |
| “`final List` nghĩa là phần tử của List không thay đổi.” | `final` chỉ cố định biến tham chiếu; đối tượng vẫn có thể mutable. |
| “Lambda capture một bản sao sâu của đối tượng.” | Lambda capture giá trị **tham chiếu**, không tự sao chép sâu đối tượng. |
| “Có `AtomicInteger` thì lambda trở thành pure.” | `incrementAndGet` vẫn thay đổi trạng thái được chia sẻ. |
| “`AtomicInteger` làm mọi chuỗi thao tác an toàn như transaction.” | Chỉ những thao tác được bảo đảm nguyên tử theo API mới có cam kết đó. |
| “Trường instance cũng phải *effectively final*.” | Đây là quy tắc capture biến cục bộ/tham số, không áp dụng giống vậy cho trường instance hoặc static. |
| “Tham số lambda được phép đặt trùng mọi tên biến ngoài.” | Lambda Java không cho khai báo lại tên biến cục bộ đã nằm trong phạm vi bao ngoài theo cách đó. |
| “Có `final` thì đọc/ghi đa luồng chắc chắn an toàn.” | Capture hợp lệ không tự cung cấp đồng bộ hoặc happens-before cho đối tượng mutable. |
| “`Stream.map` tính ngay khi gọi.” | `Stream.map` là phép trung gian thường được đánh giá khi terminal operation yêu cầu. |
| “Cần cập nhật một biến `sum` từ lambda để tính tổng.” | Dùng `sum`, `reduce` hoặc collector phù hợp thường rõ hơn. |

## 16. Bài tập tự kiểm tra

### Bài 1 — có biên dịch được không?

```java
int number = 3;
Runnable show = () -> System.out.println(number);
number = 3;
```

**Đáp án:** không. `number` bị gán lại dù giá trị vẫn là `3`; nó không còn *effectively final*.

### Bài 2 — capture biến chưa khởi tạo ngay?

```java
int offset;
if (vip) offset = 10;
else offset = 0;

IntUnaryOperator f = x -> x + offset;
```

**Đáp án:** hợp lệ nếu `vip` là boolean trong phạm vi, các tên được khai báo đúng và `offset` không bị gán lại ở nơi khác. Hai nhánh loại trừ nhau đều khởi tạo `offset` trước khi nó được đọc.

### Bài 3 — tham chiếu `final` và thay đổi đối tượng

```java
final List<String> names = new ArrayList<>();
Supplier<Integer> size = () -> names.size();
names.add("An");
```

Hỏi: code có hợp lệ không, và `size.get()` trả bao nhiêu?

**Đáp án:** hợp lệ với các import cần thiết. `names` không bị gán lại; `names.add` thay đổi đối tượng. `size.get()` trả `1` khi không có thay đổi nào khác.

### Bài 4 — sửa capture trong vòng `for`

```java
List<Runnable> tasks = new ArrayList<>();
for (int i = 0; i < 3; i++) {
    tasks.add(() -> System.out.println(i));
}
```

**Đáp án:** khai báo `final int index = i;` bên trong thân vòng lặp, sau đó capture `index`. Mỗi lambda giữ một giá trị riêng; nếu chạy tuần tự theo thứ tự lưu, kết quả là `0`, `1`, `2`.

### Bài 5 — vì sao đây không phải pure function?

```java
AtomicInteger count = new AtomicInteger();
IntSupplier next = () -> count.incrementAndGet();
```

**Đáp án:** `count` là tham chiếu *effectively final*, nhưng `next` có tác dụng phụ thay đổi đối tượng và hai lần gọi có thể trả kết quả khác. Tính hợp lệ của capture và tính thuần khiết là hai tính chất độc lập.

### Bài 6 — Stream và accumulator

Vì sao đoạn sau lỗi biên dịch, và cách thay thế tốt hơn là gì?

```java
int sum = 0;
values.stream().forEach(v -> sum += v);
```

**Đáp án:** `sum` bị gán lại trong lambda, nên không *effectively final*. Với danh sách số nguyên hợp lệ, dùng `values.stream().mapToInt(Integer::intValue).sum()` hoặc phép `reduce` tương ứng. Cần xét tràn số nếu miền dữ liệu không được giới hạn.

### Bài 7 — callback bất đồng bộ

Một lambda capture một `ArrayList` *effectively final* rồi đọc `size()` trên một luồng khác, trong khi luồng chính thêm phần tử. Nó có chắc an toàn không?

**Đáp án:** không. Biến tham chiếu được capture hợp lệ nhưng `ArrayList` không tự an toàn cho đọc/ghi đồng thời; cần dữ liệu snapshot bất biến hoặc cơ chế đồng bộ/hợp đồng cấu trúc dữ liệu phù hợp.

### Bài 8 — thiết kế lại để phụ thuộc tường minh

Một `Predicate<Order>` dùng trường cấu hình mutable `service.minimumItems`. Hãy đề xuất cách biến ngưỡng thành dữ liệu ổn định và giảm phụ thuộc trạng thái ẩn.

**Đáp án gợi ý:** đọc `int minItems = service.minimumItems;` ở ranh giới điều phối, sau đó tạo `Predicate<Order> eligible = order -> order.itemCount() >= minItems;`. Khi yêu cầu cấu hình mới, tạo lại predicate một cách có chủ đích. Nếu muốn cập nhật theo thời gian thực, phải thiết kế đường đọc trạng thái cùng đồng bộ thích hợp và chấp nhận predicate phụ thuộc thời điểm.

## 17. Checklist khi viết lambda có capture trong Java

Khi một lambda dùng tên ngoài danh sách tham số của nó, hãy kiểm tra theo thứ tự:

1. **Tên đó là gì?** Biến cục bộ, tham số của phương thức bao ngoài, tham số ngoại lệ, trường instance hay trường static?
2. **Nếu là biến cục bộ/tham số, nó có `final` hoặc *effectively final* không?** Có phép `=`, `+=`, `++`, `--` hay phép gán lại nào khác không?
3. **Biến có chắc chắn được khởi tạo trước khi đọc không?** Xem đủ mọi nhánh điều kiện theo quy tắc *definite assignment*.
4. **Lambda capture giá trị nguyên thủy hay tham chiếu đối tượng?** Nếu là tham chiếu, đối tượng có thể thay đổi không?
5. **Lambda có dùng trạng thái mutable hoặc I/O không?** Nếu có, có cần tách phần tính thuần khiết khỏi hiệu ứng không?
6. **Lambda chạy khi nào?** Ngay trong phương thức, khi terminal operation của Stream chạy, hay bất đồng bộ sau khi phương thức trả về?
7. **Có nguy cơ chia sẻ đối tượng qua nhiều luồng không?** `final`/*effectively final* không thay thế synchronization, atomicity hoặc happens-before.
8. **Có biến đếm trong vòng lặp không?** Với `for` thường, tạo biến cục bộ riêng trong mỗi lần lặp; với enhanced `for`, tránh gán lại biến của lượt lặp.
9. **Đã chọn cách tổng hợp dữ liệu hợp lý chưa?** Đừng dùng mảng một phần tử/`AtomicInteger` để che một accumulator nếu `sum`, `reduce` hay collector phù hợp hơn.
10. **Lambda có giữ tham chiếu sống quá lâu không?** Cân nhắc capture cả đối tượng lớn, `this`, listener và các tài nguyên cần giải phóng.

**Kết luận:** Quy tắc `final` hoặc *effectively final* của Java giới hạn **việc gán lại biến cục bộ được lambda nắm giữ**, giúp các closure có ngữ nghĩa rõ ràng qua ranh giới phạm vi và thời gian. Quy tắc ấy **không tự bảo đảm bất biến sâu, tính thuần khiết hay an toàn đa luồng**. Thiết kế tốt là capture những dữ kiện ổn định khi phù hợp, đặt tác dụng phụ ở chỗ có thể kiểm soát, và sử dụng các hàm/Stream operations diễn đạt rõ phép biến đổi thay vì lách quy tắc bằng trạng thái mutable không cần thiết.
