# Varargs kết hợp với kiểu nguyên thủy và boxing

## 1. Bài toán và mục tiêu

Trong Java, đôi khi một phương thức cần nhận số lượng đối số không cố định. Chẳng hạn, thao tác tính tổng có thể nhận hai số, năm số hoặc không có số nào:

```java
sum(10, 20);
sum(10, 20, 30, 40);
sum();
```

Tính năng **variable arity parameters**, thường gọi là **varargs**, được giới thiệu từ Java 5. Cùng thời điểm đó, Java bổ sung **autoboxing/unboxing** để chuyển tự động giữa kiểu nguyên thủy như `int` và lớp bao tương ứng như `Integer`. Hai tính năng này phối hợp được với nhau nhưng **không biến mảng nguyên thủy thành mảng lớp bao**, đồng thời có ảnh hưởng đáng kể đến việc chọn phương thức nạp chồng (*overloading*).

Bài học thuộc chương **Varargs** của module `JAVA_VERSION_JAVA5`, chỉ tập trung vào những quy tắc và thói quen lập trình vẫn thiết thực trong Java hiện đại. Sau bài này, bạn cần giải thích được:

- `int...` khác `Integer...` ở kiểu mảng, chuyển đổi boxing và cách xử lý `null` như thế nào;
- những lời gọi có thể tự boxing, unboxing hoặc mở rộng kiểu số, và những lời gọi không hợp lệ;
- vì sao phương thức nhận đối số cố định có thể được chọn trước overload varargs;
- khi nào mảng được chuyển thẳng vào phương thức và khi nào trình biên dịch tạo mảng chứa các đối số;
- cách thiết kế API varargs rõ ràng, tránh lỗi hiệu năng, mơ hồ overload và xử lý null.

## 2. Cú pháp varargs và bản chất là mảng

Khai báo varargs đặt dấu ba chấm sau **kiểu phần tử**:

```java
static long sum(int... numbers) {
    long total = 0;
    for (int number : numbers) {
        total += number;
    }
    return total;
}
```

Có thể gọi phương thức với không, một hoặc nhiều đối số kiểu `int`:

```java
sum();                   // 0
sum(7);                  // 7
sum(7, 8, 9);            // 24
sum(new int[] {7, 8, 9}); // 24
```

**Bên trong thân phương thức, `numbers` có kiểu `int[]`.** Hai khai báo dưới đây tương đương về mặt chữ ký tại mức phương thức, nên không thể khai báo cả hai trong cùng một lớp:

```java
static void inspect(int... values) {
    System.out.println(values.length);
}

// Không thể bổ sung một overload cùng tên với:
// static void inspect(int[] values) { ... }
// Lỗi khai báo trùng chữ ký.
```

Lời gọi `inspect(1, 2, 3)` được xử lý tương đương với việc tạo mảng `int[]` chứa ba phần tử để truyền vào phương thức. Lời gọi `inspect()` cung cấp một mảng không có phần tử. Nếu đã truyền một biểu thức kiểu `int[]`, mảng đó có thể được dùng trực tiếp, không bắt buộc tạo mảng mới.

Quy tắc khai báo vẫn có hiệu lực trong Java hiện đại:

- Một phương thức có nhiều nhất **một tham số varargs** và tham số đó phải đứng **cuối danh sách tham số**.
- Các tham số đứng trước varargs là tham số cố định: `void log(String prefix, Object... args)`.
- Từng phần tử được kiểm tra và chuyển đổi theo kiểu mà varargs khai báo; Java không biến mọi đối số thành `Object` một cách tự động.

Ví dụ:

```java
static void log(String prefix, int... codes) {
    for (int code : codes) {
        System.out.println(prefix + ": " + code);
    }
}

log("HTTP", 200, 201, 204);
log("HTTP"); // Không có phần tử nào.
```

## 3. `int...` và `Integer...` khác nhau ở đâu?

Hai khai báo sau nhận **hai kiểu mảng khác nhau**:

```java
static int totalPrimitive(int... numbers) {
    int total = 0;
    for (int value : numbers) {
        total += value;
    }
    return total;
}

static int totalWrapper(Integer... numbers) {
    int total = 0;
    for (Integer value : numbers) {
        total += value; // Unboxing Integer thành int khi cộng.
    }
    return total;
}
```

| Tiêu chí | `int...` | `Integer...` |
| --- | --- | --- |
| Kiểu tham số trong thân phương thức | `int[]` | `Integer[]` |
| Phần tử mảng | Giá trị nguyên thủy `int` | Tham chiếu `Integer` |
| Gọi bằng `(1, 2, 3)` | Các phần tử ở dạng `int` | Boxing từng `int` sang `Integer` |
| Gọi bằng `Integer` riêng lẻ | Có thể unboxing phần tử | Khớp kiểu tham chiếu |
| Truyền nguyên mảng `int[]` | Được | Không tự đổi thành `Integer[]` |
| Truyền nguyên mảng `Integer[]` | Không tự đổi thành `int[]` | Được |
| Một phần tử là `null` | Không biểu diễn được | Có thể có và cần kiểm tra |
| Nguy cơ boxing/unboxing khi tính toán | Không phát sinh từ phần tử kiểu `int` | Có khi truyền primitive và khi dùng số trong phép toán |

Cả hai phương thức đều là varargs. Khi gọi `totalWrapper(1, 2, 3)`, Java có thể thực hiện boxing cho từng đối số:

```java
System.out.println(totalPrimitive(1, 2, 3)); // 6
System.out.println(totalWrapper(1, 2, 3));   // 6
```

Nhưng không có cơ chế **tự chuyển đổi toàn bộ mảng nguyên thủy sang mảng lớp bao**, hoặc ngược lại:

```java
int[] raw = {1, 2, 3};
Integer[] boxed = {1, 2, 3};

totalPrimitive(raw); // Hợp lệ: int[].
totalWrapper(boxed); // Hợp lệ: Integer[].

// totalWrapper(raw);      // Lỗi biên dịch: int[] không phải Integer[].
// totalPrimitive(boxed);  // Lỗi biên dịch: Integer[] không phải int[].
```

Nguyên nhân: Java chỉ thực hiện boxing/unboxing cho những **biểu thức phần tử** phù hợp trong lời gọi varargs, không chuyển hàng loạt các phần tử của một mảng sang một loại mảng khác. `int[]` và `Integer[]` không có quan hệ kế thừa hoặc chuyển đổi boxing ở cấp độ mảng.

### 3.1. Truyền wrapper riêng lẻ vào primitive varargs

Phép unboxing vẫn có thể xảy ra khi đưa một biến `Integer` làm **một phần tử** của `int...`:

```java
Integer count = Integer.valueOf(5);
System.out.println(totalPrimitive(count, 2)); // 7
```

Về ngữ nghĩa, đối số `count` được unbox sang `int` để trở thành phần tử của mảng `int[]`.

Nếu `count == null`, quá trình unbox sẽ ném `NullPointerException` trước khi thân phương thức có thể xử lý phần tử đó. Việc thay tham số `Integer...` bằng `int...` không tự bảo đảm mọi lời gọi có wrapper đều an toàn với null.

### 3.2. Truyền primitive riêng lẻ vào wrapper varargs

Ở chiều ngược lại:

```java
int count = 5;
System.out.println(totalWrapper(count, 2)); // 7
```

Mỗi đối số nguyên thủy có thể boxing thành `Integer` khi tạo `Integer[]`. Trong `totalWrapper`, biểu thức `total += value` lại cần unboxing. Mã chạy đúng nhưng có thêm các chuyển đổi kiểu và có thể phát sinh chi phí tạo đối tượng/mảng, tùy tối ưu hóa của JVM.

Nếu không có nhu cầu biểu diễn `null` hay dùng đối tượng wrapper, ưu tiên `int...` cho phép tính toán thuần số nguyên.

## 4. Widening, boxing và những lời gọi được phép

Java có hai nhóm chuyển đổi dễ bị lẫn khi gọi varargs:

- **Widening primitive**: mở rộng kiểu nguyên thủy, chẳng hạn `int` sang `long`.
- **Boxing/unboxing**: chuyển giữa một kiểu nguyên thủy và wrapper tương ứng, chẳng hạn `int` ↔ `Integer`.

Khi xem xét từng phần tử của varargs, Java có thể sử dụng các chuyển đổi được phép trong *invocation context*, bao gồm boxing rồi mở rộng tham chiếu, hoặc unboxing rồi mở rộng nguyên thủy. Tuy nhiên, **không phải mọi chuỗi chuyển đổi đều hợp lệ**.

Xét các phương thức:

```java
static void takeInt(int... values) { }
static void takeLong(long... values) { }
static void takeInteger(Integer... values) { }
static void takeLongWrapper(Long... values) { }
static void takeNumber(Number... values) { }
```

| Lời gọi | Hợp lệ? | Lý do |
| --- | --- | --- |
| `takeInt(1, 2)` | Có | Phần tử là `int` |
| `takeInt(Integer.valueOf(1))` | Có | Unboxing `Integer` → `int` |
| `takeLong(1)` | Có | Widening `int` → `long` |
| `takeInteger(1)` | Có | Boxing `int` → `Integer` |
| `takeNumber(1)` | Có | Boxing `int` → `Integer` rồi widening reference → `Number` |
| `takeLongWrapper(1L)` | Có | Boxing `long` → `Long` |
| `takeLongWrapper(1)` | **Không** | Không tự widening `int` → `long` rồi boxing `Long` |
| `takeLongWrapper(Integer.valueOf(1))` | **Không** | Không tự unbox rồi widening rồi boxing lại sang `Long` |
| `takeInteger(new int[] {1, 2})` | **Không** | Không chuyển mảng `int[]` thành `Integer[]` |
| `takeInt(new Integer[] {1, 2})` | **Không** | Không chuyển mảng `Integer[]` thành `int[]` |

Ví dụ cần truyền `Long`, hãy làm rõ kiểu:

```java
takeLongWrapper(1L);                 // long -> Long.
takeLongWrapper(Long.valueOf(1L));  // Long trực tiếp.
takeLong(1);                        // int -> long, không boxing.
```

Đừng diễn giải sai việc `takeLong(1)` hợp lệ thành quy tắc “`int` có thể tự biến thành bất kỳ wrapper số nào”.

### 4.1. Vì sao một mảng có thể trở thành một phần tử của Object varargs?

Với `Object...`, kiểu tham số thực chất là `Object[]`. Một đối số riêng lẻ có kiểu `int[]` vẫn là **một đối tượng** vì mọi mảng trong Java đều là đối tượng, nhưng `int[]` **không phải `Object[]`**:

```java
static int argumentCount(Object... args) {
    return args.length;
}

System.out.println(argumentCount(1, 2));                 // 2
System.out.println(argumentCount(new int[] {1, 2}));     // 1
System.out.println(argumentCount(new Integer[] {1, 2})); // 2
```

Giải thích:

1. Với `argumentCount(1, 2)`, hai số được boxing thành các `Integer` rồi đặt vào `Object[]`.
2. Với `argumentCount(new int[] {1, 2})`, `int[]` không thể thay cho toàn bộ tham số `Object[]`; lời gọi được xử lý như một phần tử kiểu `Object`. Kết quả là mảng varargs có **một** phần tử, chính là đối tượng `int[]`.
3. Với `argumentCount(new Integer[] {1, 2})`, `Integer[]` có thể chuyển thành `Object[]` bằng phép mở rộng tham chiếu giữa các kiểu mảng. Vì thế mảng được truyền như **toàn bộ đối số varargs**, và `args.length == 2`.

Nếu bạn muốn truyền nguyên `Integer[]` như **một phần tử Object**, ép kiểu rõ ràng:

```java
Integer[] numbers = {1, 2};
System.out.println(argumentCount((Object) numbers)); // 1
```

Đây là lỗi thực tế thường gặp với các API ghi log, tạo thông điệp hoặc API nhận `Object...`: mảng nguyên thủy và mảng wrapper có thể cho kết quả varargs khác nhau.

## 5. Varargs kết hợp với phương thức nạp chồng

Java chọn overload ở **thời điểm biên dịch** dựa trên các phương thức áp dụng được. Theo Java Language Specification (JLS), quá trình xét phương thức gồm ba pha theo thứ tự:

| Pha | Loại lời gọi được xét | Ví dụ |
| --- | --- | --- |
| 1 — Strict invocation | Phương thức nhận số đối số cố định; không cần boxing/unboxing | `int` → `long`, `Integer` → `Object` |
| 2 — Loose invocation | Phương thức nhận số đối số cố định; cho phép boxing/unboxing | `int` → `Integer`, `Integer` → `int` |
| 3 — Variable arity | Trải các đối số vào phần tử varargs | `takeInteger(1, 2, 3)` |

**Ngay khi tìm thấy ứng viên áp dụng được ở một pha, trình biên dịch không xét các pha sau.** Trong pha đó, Java tiếp tục chọn phương thức cụ thể nhất; nếu không xác định được duy nhất một lựa chọn, lời gọi có thể bị báo mơ hồ.

### 5.1. Widening primitive thắng overload phải trải varargs

```java
static String select(long value) {
    return "long";
}

static String select(Integer... values) {
    return "Integer...";
}

System.out.println(select(5)); // long
```

Lời gọi `select(5)` có một đối số kiểu `int`. `select(long)` áp dụng ngay ở pha 1 bằng widening `int` → `long`, còn `select(Integer...)` cần trải đối số vào mảng nên chỉ là ứng viên ở pha 3. Kết quả chọn `select(long)`.

Nếu đối số có kiểu `Integer`, overload `select(long)` vẫn có thể thắng ở pha 2 nhờ unboxing rồi widening, trước khi xét varargs mở rộng.

### 5.2. Boxing sang tham số cố định có thể thắng primitive varargs

```java
static String dispatch(Integer value) {
    return "Integer";
}

static String dispatch(int... values) {
    return "int...";
}

System.out.println(dispatch(5));                // Integer
System.out.println(dispatch(new int[] {5, 6})); // int...
```

`dispatch(5)` không khớp `dispatch(Integer)` ở pha 1 nhưng khớp ở pha 2 nhờ boxing. `dispatch(int...)` với **một số nguyên riêng lẻ** cần pha 3 nên bị bỏ qua. Khi truyền sẵn `new int[] {5, 6}`, `dispatch(int...)` lại áp dụng theo kiểu mảng ở pha 1.

**Điểm mấu chốt:** varargs không phải lúc nào cũng được xét ở pha 3. Nếu đối số cuối đã là một mảng tương thích với kiểu tham số mảng của varargs, phương thức có thể áp dụng theo dạng **fixed arity** ở pha 1 hoặc pha 2.

### 5.3. Hai overload varargs có thể gây mơ hồ

```java
static void record(int... values) {
    System.out.println("primitive");
}

static void record(Integer... values) {
    System.out.println("wrapper");
}

// record();   // Lỗi biên dịch: hai phương thức đều áp dụng được.
// record(1);  // Lỗi biên dịch: không có overload cụ thể nhất.
// record(null); // Lỗi biên dịch: null hợp lệ với int[] và Integer[].

record(new int[] {1});             // Chọn record(int...).
record(new Integer[] {1});         // Chọn record(Integer...).
```

Với `record(1)`, cả hai cách trải varargs đều có thể áp dụng ở pha 3: một cách dùng phần tử `int`, cách kia boxing sang `Integer`. Không có quy tắc phổ quát “primitive luôn thắng wrapper” để phá thế mơ hồ trong trường hợp này.

Với `record()`, cả hai đều nhận được mảng rỗng tương ứng. `int[]` và `Integer[]` không có quan hệ làm một overload cụ thể hơn overload còn lại. Dùng tên phương thức riêng hoặc bỏ một trong hai overload thường dễ bảo trì hơn.

## 6. Ba tình huống null khác nhau

Vì varargs thực chất là mảng, cần phân biệt **mảng null**, **mảng có phần tử null** và **wrapper null bị unbox**.

### 6.1. Cả mảng varargs bằng null

```java
static void printCount(Integer... values) {
    System.out.println(values.length);
}

// Biên dịch được, nhưng thường có cảnh báo gọi kiểu non-varargs:
printCount(null); // Truyền một Integer[] null, gây NullPointerException.
```

`null` tương thích với kiểu tham số mảng `Integer[]` ở dạng lời gọi fixed arity. Không có mảng rỗng nào được tạo cho lời gọi này. Khi thân phương thức truy cập `values.length`, Java ném `NullPointerException`.

Để diễn đạt rõ ý định:

```java
printCount();                    // Mảng rỗng; in 0.
printCount(new Integer[] {});    // Mảng rỗng; in 0.
printCount((Integer[]) null);    // Mảng null; sẽ ném NPE nếu dùng length.
```

### 6.2. Mảng chứa một phần tử null

```java
static void inspect(Integer... values) {
    System.out.println("Số phần tử: " + values.length);
    System.out.println("Phần tử đầu: " + values[0]);
}

inspect((Integer) null);
// Số phần tử: 1
// Phần tử đầu: null
```

Ở đây, biểu thức có kiểu tĩnh `Integer`. Java tạo `Integer[]` độ dài 1 và đặt phần tử null vào đó. Đây không giống `inspect((Integer[]) null)`.

Nếu thân phương thức dùng `values[0].intValue()`, toán tử số học hoặc gán phần tử vào `int`, quá trình **unboxing phần tử null** sẽ ném `NullPointerException`.

### 6.3. Wrapper null truyền cho primitive varargs

```java
static void check(int... values) {
    System.out.println(values.length);
}

Integer missing = null;
// check(missing); // Hợp lệ lúc biên dịch nhưng unboxing gây NPE.
// check(null);    // Truyền int[] null; NPE nếu truy cập values.length.
```

Với `check(missing)`, `Integer` phải unbox thành `int` để trở thành phần tử varargs; lỗi xảy ra **trước khi vào thân phương thức**. Với `check(null)`, `null` đóng vai trò đối số `int[]` của lời gọi fixed arity, nên phương thức được gọi với mảng null.

### 6.4. Null còn có thể làm lời gọi overload mơ hồ

Trở lại hai chữ ký:

```java
static void choose(Integer value) { }
static void choose(int... values) { }

// choose(null); // Lỗi biên dịch: null có thể là Integer hoặc int[].
choose((Integer) null); // Chọn choose(Integer).
choose((int[]) null);   // Chọn choose(int...) với mảng null.
```

Ép kiểu giúp trình biên dịch phân biệt chữ ký, nhưng không làm dữ liệu null tự trở nên an toàn. Khi thiết kế API, nên quy định rõ null có hợp lệ hay không, và cân nhắc dùng `Objects.requireNonNull` ở ranh giới xử lý.

## 7. Ví dụ hoàn chỉnh: tổng hợp mã số và định tuyến lời gọi

Tệp `VarargsBoxingDemo.java` sau chạy trên Java hiện đại mà không cần thư viện ngoài. Mẫu này tách tên phương thức theo ý nghĩa, tránh khai báo overload varargs dễ mơ hồ.

```java
import java.util.Objects;

public class VarargsBoxingDemo {
    static long sumPrimitive(int... values) {
        Objects.requireNonNull(values, "values");

        long result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }

    static long sumWrapper(Integer... values) {
        Objects.requireNonNull(values, "values");

        long result = 0;
        for (Integer value : values) {
            result += Objects.requireNonNull(value, "element");
        }
        return result;
    }

    static String route(long value) {
        return "long";
    }

    static String route(Integer... values) {
        return "Integer...";
    }

    static String tag(Integer value) {
        return "Integer";
    }

    static String tag(int... values) {
        return "int...";
    }

    static int countObjects(Object... args) {
        Objects.requireNonNull(args, "args");
        return args.length;
    }

    public static void main(String[] args) {
        int[] raw = {1, 2, 3};
        Integer[] boxed = {1, 2, 3};

        System.out.println(sumPrimitive(raw));           // 6
        System.out.println(sumPrimitive(4, 5));          // 9
        System.out.println(sumWrapper(boxed));           // 6
        System.out.println(sumWrapper(4, 5));            // 9

        System.out.println(route(7));                    // long
        System.out.println(tag(7));                      // Integer
        System.out.println(tag(new int[] {7, 8}));       // int...

        System.out.println(countObjects(raw));           // 1
        System.out.println(countObjects(boxed));         // 3
        System.out.println(countObjects((Object) boxed)); // 1
    }
}
```

Chạy:

```bash
javac VarargsBoxingDemo.java
java VarargsBoxingDemo
```

Kết quả:

```text
6
9
6
9
long
Integer
int...
1
3
1
```

Giải thích liên hệ giữa các khái niệm:

1. `sumPrimitive(raw)` nhận nguyên mảng `int[]`; `sumPrimitive(4, 5)` nhận hai phần tử và có thể cần một mảng `int[]` mới.
2. `sumWrapper(boxed)` nhận `Integer[]`; `sumWrapper(4, 5)` boxing các đối số `int` khi tạo phần tử cho `Integer[]`.
3. `route(7)` chọn overload `long` bằng widening ở pha 1, trước `Integer...`.
4. `tag(7)` chọn overload `Integer` qua boxing ở pha 2, trước `int...` phải trải ở pha 3.
5. `countObjects(raw)` là **một** đối số kiểu đối tượng `int[]`; `countObjects(boxed)` có thể truyền cả `Integer[]` như `Object[]`, nên thấy **ba** phần tử.
6. `countObjects((Object) boxed)` chủ động ép kiểu thành `Object` để xem toàn bộ `Integer[]` là **một phần tử** của varargs.

## 8. Bẫy thực tế khi dùng API generic varargs

Một ví dụ thường gặp liên quan đến `Arrays.asList(T... elements)`:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> a = Arrays.asList(1, 2, 3);
System.out.println(a.size()); // 3

List<int[]> b = Arrays.asList(new int[] {1, 2, 3});
System.out.println(b.size()); // 1
System.out.println(b.get(0).length); // 3
```

`Arrays.asList` nhận varargs của kiểu tổng quát `T`. Với ba đối số `1, 2, 3`, `T` được suy ra là `Integer` (có boxing). Nhưng khi truyền nguyên một `int[]`, `T` được suy ra là `int[]`: **toàn bộ mảng nguyên thủy là một phần tử của `List<int[]>`**.

Điều này giải thích vì sao không nên giả định một phương thức generic varargs sẽ tự biến `int[]` thành `List<Integer>`. Nếu cần danh sách các số nguyên có thể duyệt theo kiểu đối tượng, hãy chuyển đổi phần tử một cách tường minh hoặc dùng API thích hợp:

```java
int[] numbers = {1, 2, 3};

List<Integer> boxedNumbers =
    Arrays.stream(numbers).boxed().toList(); // Java 16+.

System.out.println(boxedNumbers); // [1, 2, 3]
```

`Arrays.stream(numbers)` tạo luồng `IntStream` cho các giá trị nguyên thủy; `boxed()` chuyển từng phần tử sang `Integer`; `toList()` tạo danh sách kết quả. Nếu cần hỗ trợ mức Java thấp hơn Java 16, có thể dùng `collect(java.util.stream.Collectors.toList())` (Java 8+). Với bài toán thuần tính toán, không cần boxing chỉ để rồi tính lại trên wrapper.

Một lưu ý khác: generic varargs như `List<String>...` có thể sinh cảnh báo *heap pollution* vì kiểu phần tử không phải kiểu *reifiable*. `@SafeVarargs` chỉ thích hợp khi người viết phương thức đã kiểm chứng thao tác varargs thật sự an toàn; không dùng annotation để che cảnh báo một cách máy móc. Trường hợp `int...` và `Integer...` thông thường không có vấn đề *heap pollution* do generic element type.

## 9. Hiệu năng và thiết kế API hợp lý

### 9.1. Ưu tiên primitive varargs cho dữ liệu số thuần túy

Với tính toán thường xuyên trên dữ liệu nguyên thủy, `int...` hoặc `long...` tránh nhu cầu tạo một đối tượng wrapper cho từng phần tử. `Integer...` có thể cần boxing khi truyền `int` và unboxing khi cộng, đồng thời cho phép phần tử null.

Tuy nhiên, mọi lời gọi varargs dạng trải đối số đều có ngữ nghĩa tương đương việc cung cấp một mảng. Trình biên dịch/JIT có thể tối ưu hóa một phần chi phí thực thi; không nên khẳng định varargs luôn cấp phát một mảng vật lý trong mọi lần gọi ở mã máy. Khi hiệu năng quan trọng, đo đạc trên đường chạy thực tế.

### 9.2. Với dữ liệu số lượng lớn, cân nhắc nhận sẵn mảng hoặc luồng

Nếu đã có `int[]`, hãy truyền trực tiếp cho `sumPrimitive(int...)`. Với bài toán xử lý luồng số, một API nhận `IntStream` có thể phù hợp hơn để tránh boxing không cần thiết. Nếu cần dữ liệu tăng dần, thay đổi liên tục, một collection có thể phù hợp hơn varargs.

Không dùng một phương thức `Object...` làm điểm nhận mọi kiểu dữ liệu nếu API cần cam kết rõ phần tử là số nguyên: ép kiểu, kiểm tra runtime và khác biệt giữa mảng nguyên thủy/wrapper làm lời gọi khó hiểu.

### 9.3. Kiểm soát việc sửa mảng đối số

Khi caller truyền sẵn mảng tương thích, tham số varargs có thể trỏ tới **chính mảng của caller**. Ví dụ:

```java
static void overwriteFirst(int... values) {
    if (values.length > 0) {
        values[0] = 99;
    }
}

int[] source = {1, 2};
overwriteFirst(source);
System.out.println(source[0]); // 99
```

Hãy coi varargs đầu vào như dữ liệu chỉ đọc nếu không có hợp đồng cho phép thay đổi. Nếu cần chỉnh sửa nội bộ, sao chép mảng trước bằng `Arrays.copyOf`. Với `Integer...`, việc thay đổi **phần tử trong mảng** vẫn có thể ảnh hưởng caller, dù bản thân đối tượng `Integer` là bất biến.

### 9.4. Không tạo các overload mà lời gọi khó dự đoán

Tránh công khai đồng thời `process(int...)` và `process(Integer...)` trừ khi có lý do rõ ràng và đã đánh giá tính mơ hồ của lời gọi. Tên phương thức khác nhau thường tốt hơn nếu hai biến thể thực hiện hành vi khác nhau hoặc có quy ước null khác nhau.

Khi một phương thức yêu cầu tối thiểu một số, có thể định nghĩa `sum(int first, int... rest)`, để lời gọi `sum()` không hợp lệ ngay ở thời điểm biên dịch. Đây là lựa chọn API nhằm thể hiện rõ điều kiện đầu vào.

## 10. Checklist phân tích lời gọi varargs

Khi gặp một lời gọi khó dự đoán, đi theo trình tự sau:

1. **Xác định kiểu phần tử** trong khai báo: `int...`, `Integer...`, `Long...`, `Number...` hay `Object...`.
2. **Viết lại kiểu mảng tương ứng**: `int[]`, `Integer[]`, `Long[]`, `Number[]`, `Object[]`.
3. **Xét xem đối số cuối đã là mảng tương thích chưa.** Nếu có, phương thức có thể áp dụng như một lời gọi fixed arity mà không phải trải varargs.
4. **Nếu phải trải varargs, kiểm tra từng đối số**: có cần widening primitive, boxing, unboxing hoặc boxing rồi widening reference không?
5. **Nếu có overload, xét lần lượt ba pha** strict invocation → loose invocation → variable arity. Chọn phương thức cụ thể nhất **trong pha đầu tiên có ứng viên**.
6. **Xác định chính xác vị trí của null**: null ở tham số mảng, một phần tử wrapper null hay wrapper null cần unboxing.
7. **Kiểm tra tác động của mảng caller**: có thể bị sửa trực tiếp không, có chi phí boxing đáng quan tâm không?

## 11. Bài tập tự kiểm tra

Cho chương trình (đọc và dự đoán, không cần thêm các dòng gây lỗi vào chương trình chạy được):

```java
class Exercise {
    static String f(long value) { return "long"; }
    static String f(Integer... values) { return "Integer..."; }

    static int g(Object... values) { return values.length; }

    static void h(int... values) { }
    static void h(Integer... values) { }

    public static void main(String[] args) {
        System.out.println(f(3));
        System.out.println(g(new int[] {1, 2}));
        System.out.println(g(new Integer[] {1, 2}));
        System.out.println(g((Object) new Integer[] {1, 2}));

        // h();              // Có biên dịch được không?
        // h(3);             // Có biên dịch được không?
        // h(new int[] {3}); // Có biên dịch được không?
    }
}
```

**Câu hỏi:**

1. Bốn dòng `println` lần lượt in gì?
2. Vì sao `f(3)` không chọn `f(Integer...)` dù `3` có thể boxing?
3. Vì sao `g(new int[] {1, 2})` và `g(new Integer[] {1, 2})` khác nhau?
4. Ba lời gọi `h()`, `h(3)`, `h(new int[] {3})`: lời gọi nào hợp lệ, lời gọi nào mơ hồ?
5. Với phương thức `static void x(Long... values)`, lời gọi `x(1)` và `x(1L)` có cùng hợp lệ không? Giải thích.

**Đáp án:**

1. Kết quả lần lượt là `long`, `1`, `2`, `1`.
2. `f(long)` áp dụng ngay ở pha 1 nhờ widening `int` → `long`; `f(Integer...)` theo dạng trải phải đợi pha 3.
3. `int[]` là một `Object` đơn lẻ, còn `Integer[]` tương thích với `Object[]` và có thể được truyền như toàn bộ mảng varargs. Ép kiểu `(Object)` buộc mảng wrapper trở thành một phần tử.
4. `h()` và `h(3)` mơ hồ vì cả `int...` và `Integer...` áp dụng qua varargs mà không có overload cụ thể nhất. `h(new int[] {3})` hợp lệ và chọn `h(int...)`.
5. `x(1)` không hợp lệ: không tự widen `int` thành `long` rồi boxing thành `Long`. `x(1L)` hợp lệ nhờ boxing `long` → `Long`.

## 12. Nguồn tham khảo

- [Java Language Specification — Variable Arity Method Declarations, mục 8.4.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): khai báo và quy tắc tham số varargs.
- [Java Language Specification — Method Invocation Expressions, mục 15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): ba pha phân giải overload và lời gọi variable arity.
- [Java Language Specification — Invocation Contexts, mục 5.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.3): các chuyển đổi kiểu khi truyền tham số.
- [Java Language Specification — Boxing/Unboxing Conversions, mục 5.1.7–5.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7): quy tắc boxing và unboxing.
- [Java SE API — java.util.Arrays](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html): `asList` và các API xử lý mảng.

**Ghi nhớ:** `int...` là `int[]`, còn `Integer...` là `Integer[]`. Boxing/unboxing áp dụng cho **từng đối số phần tử** theo quy tắc lời gọi phương thức, không tự chuyển toàn bộ mảng này thành mảng kia. Đối với overload, pha fixed arity được xét trước variable arity; với `null`, phải phân biệt mảng null và phần tử null. Chọn kiểu varargs dựa trên hợp đồng API, khả năng chấp nhận null và nhu cầu xử lý dữ liệu, thay vì dựa vào sự tiện tay của cú pháp ba chấm.
