# Boxing trong phép gán, truyền đối số và collection

> **Chương:** Boxing và unboxing  
> **Module:** `JAVA_VERSION_JAVA5` — học các nền tảng xuất hiện từ Java 5 vẫn còn thiết thực trong Java hiện đại.  
> **Phạm vi:** *Autoboxing* (đóng hộp tự động) trong phép gán, lời gọi phương thức và collection; các phép *unboxing* đi kèm; cách compiler lựa chọn chuyển đổi; cách xử lý `null`, đồng nhất tham chiếu, hiệu năng và hợp đồng API. Các cú pháp hoặc API được bổ sung sau Java 5 sẽ được ghi rõ khi xuất hiện.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Mô tả boxing, unboxing và mối quan hệ giữa **primitive type** với **wrapper class**.
2. Xác định chính xác phép chuyển đổi được compiler chèn trong các phép **gán**, **truyền đối số** và **đọc/ghi collection generic**.
3. Giải thích tại sao `List<Integer>` chấp nhận `int` nhưng `List<int>` không hợp lệ.
4. Dự đoán kết quả của một số lời gọi phương thức **overload** có widening, boxing và varargs.
5. Tránh `NullPointerException` khi unboxing giá trị có thể bằng `null`, đặc biệt là kết quả từ `Map.get`.
6. So sánh wrapper theo **giá trị**, hiểu giới hạn của `==` và cơ chế tái sử dụng wrapper.
7. Nhận diện khi nào dùng primitive, wrapper hoặc API chuyên cho primitive để bảo đảm hợp đồng và hiệu năng.
8. Vận dụng kiến thức trong các API phổ biến của Java hiện đại mà không cần dùng những cách viết đã lỗi thời.

## 2. Từ Java 5 đến hiện tại: primitive và wrapper

Java có hai nhóm kiểu thường gặp khi xử lý dữ liệu đơn giản:

- **Primitive:** các giá trị cơ bản như `int`, `long`, `double` và `boolean`; bản thân chúng không phải đối tượng.
- **Wrapper:** các lớp đối tượng tương ứng, chẳng hạn `Integer`, `Long`, `Double` và `Boolean`. Wrapper cho phép các giá trị primitive được dùng tại nơi cần kiểu tham chiếu, ví dụ trong `List<T>` hoặc `Map<K, V>`.

Bảng đối ứng:

| Primitive | Wrapper | Ví dụ boxing | Ví dụ unboxing |
|---|---|---|---|
| `boolean` | `Boolean` | `Boolean b = true;` | `boolean x = b;` |
| `byte` | `Byte` | `Byte b = (byte) 7;` | `byte x = b;` |
| `short` | `Short` | `Short s = (short) 8;` | `short x = s;` |
| `char` | `Character` | `Character c = 'A';` | `char x = c;` |
| `int` | `Integer` | `Integer n = 10;` | `int x = n;` |
| `long` | `Long` | `Long n = 10L;` | `long x = n;` |
| `float` | `Float` | `Float f = 1.25f;` | `float x = f;` |
| `double` | `Double` | `Double d = 1.25;` | `double x = d;` |

**Autoboxing** là việc compiler tự thêm chuyển đổi từ primitive sang wrapper tương ứng khi ngữ cảnh cho phép. **Unboxing** là chuyển từ wrapper sang primitive. Cả hai được đưa vào Java 5 và vẫn được sử dụng trong Java hiện đại.

Điểm quan trọng: boxing không tạo ra một “kiểu primitive có thể bằng `null`”. Kết quả là **tham chiếu đến một đối tượng wrapper**, còn primitive vẫn là giá trị không thể `null`. Unboxing một tham chiếu `null` sẽ thất bại.

## 3. Boxing trong phép gán: từ `int` thành `Integer`

Trước tiên, xem một phép gán đơn giản:

~~~java
public class AssignmentBoxing {
    public static void main(String[] args) {
        int count = 12;

        Integer boxed = count;  // int -> Integer: boxing.
        int restored = boxed;   // Integer -> int: unboxing.

        System.out.println(boxed);    // 12
        System.out.println(restored); // 12
    }
}
~~~

Có thể hình dung ý tưởng compiler xử lý tương đương với:

~~~java
int count = 12;

Integer boxed = Integer.valueOf(count);
int restored = boxed.intValue();
~~~

Ví dụ diễn giải này không yêu cầu bạn phải tự gọi `valueOf` hoặc `intValue` ở mọi nơi. Việc chuyển đổi tự động giúp code ngắn và rõ ràng hơn. Tuy nhiên, hiểu phương thức tương ứng giúp nhìn ra những chi phí và điều kiện lỗi bị che bởi cú pháp.

### 3.1. Phân biệt chuyển đổi giá trị và phép gán lại biến

~~~java
int original = 10;
Integer boxed = original;

original = 20;
System.out.println(boxed); // 10

boxed = 30;
System.out.println(original); // 20
~~~

Boxing chuyển **giá trị tại thời điểm thực hiện phép gán**. Biến primitive `original` và biến tham chiếu `boxed` không trở thành hai “ô nhớ đồng bộ” với nhau. Thay đổi bên này không tự cập nhật bên kia.

Wrapper như `Integer` là **immutable**. Dòng `boxed = 30` khiến biến tham chiếu nhận một giá trị wrapper ứng với `30`; nó không sửa nội dung đối tượng `Integer` cũ.

### 3.2. Boxing kết hợp với widening reference

Phép gán không nhất thiết phải có kiểu đích là đúng wrapper:

~~~java
Number number = 42;  // int -> Integer -> Number.
Object object = 42;  // int -> Integer -> Object.

System.out.println(number.getClass().getSimpleName()); // Integer
System.out.println(object.getClass().getSimpleName()); // Integer
~~~

Compiler có thể áp dụng **boxing rồi widening reference** trong ngữ cảnh gán phù hợp. Điều đó giải thích vì sao một primitive có thể được gán cho biến `Number` hoặc `Object`. Kiểu runtime của đối tượng đóng hộp từ `int` vẫn là `Integer`.

**Không nhầm với “widening primitive rồi boxing”:**

~~~java
long primitiveLong = 5;  // int -> long: widening primitive.
Long boxedLong = 5L;     // long -> Long: boxing.

// Long notAllowed = 5;  // LỖI: int -> long -> Long không phải
//                       // một chuỗi chuyển đổi boxing được cho phép ở đây.

Integer boxedInt = 5;
long widened = boxedInt; // Integer -> int -> long: unboxing + widening.
~~~

Java cho phép một số chuỗi chuyển đổi nhất định, chẳng hạn **unboxing rồi widening primitive**. Không được suy luận rằng compiler tự do thực hiện mọi chuỗi “đổi số rồi boxing” mong muốn. Với `Long`, dùng literal hậu tố `L` hoặc chuyển đổi tường minh thành `long` trước khi boxing.

### 3.3. Phép gán wrapper có thể che giấu `null`

~~~java
Integer optionalCount = null;

// Dòng sau biên dịch được nhưng sẽ ném NullPointerException:
// int count = optionalCount;
~~~

Compiler biết `Integer` có thể unbox thành `int`, nhưng không thể bảo đảm mọi tham chiếu `Integer` đều khác `null`. Vì vậy **an toàn kiểu lúc biên dịch không tương đương an toàn null lúc chạy**.

## 4. Boxing trong biểu thức và phép toán

Boxing/unboxing không chỉ xuất hiện ở câu lệnh gán. Chúng thường xuất hiện khi wrapper tham gia tính toán:

~~~java
Integer left = 7;
Integer right = 3;

int sum = left + right;   // Hai wrapper được unbox.
int difference = left - right;
boolean greater = left > right;

System.out.println(sum);        // 10
System.out.println(difference); // 4
System.out.println(greater);    // true
~~~

Các toán tử số học trên primitive cần giá trị primitive, vì vậy compiler chèn unboxing khi phù hợp. Sau unboxing, Java tiếp tục áp dụng các quy tắc **numeric promotion** của biểu thức.

### 4.1. `Integer++` không làm đối tượng Integer thay đổi

~~~java
Integer total = 0;
total++;

System.out.println(total); // 1
~~~

Về ý tưởng, mỗi lượt tăng thực hiện:

1. Unbox `total` thành `int`.
2. Cộng thêm `1` theo quy tắc số học primitive.
3. Box kết quả thành `Integer`.
4. Gán lại biến tham chiếu `total`.

Vì vậy việc tăng một `Integer` nhiều lần có thể tạo hoạt động boxing lặp lại. Nó **không** phải một thao tác atomic an toàn khi nhiều luồng cùng cập nhật.

~~~java
private Integer count = 0;

void increment() {
    count++; // Không an toàn khi nhiều luồng cùng gọi.
}
~~~

Khi cần bộ đếm cập nhật đồng thời, cân nhắc `AtomicInteger` hoặc khóa phù hợp:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger completed = new AtomicInteger();
completed.incrementAndGet();
int result = completed.get();
~~~

`AtomicInteger` là API từ Java 5 và vẫn thiết thực. Tính atomic đến từ API này, không đến từ boxing.

### 4.2. `null` trong biểu thức số học

~~~java
Integer first = null;
Integer second = 2;

// int result = first + second;
// Ném NullPointerException khi unboxing first.
~~~

Kiểu wrapper không tự thay thế một giá trị `null` bằng `0` hay một giá trị mặc định nào khác.

### 4.3. `Boolean` trong điều kiện

~~~java
Boolean enabled = Boolean.TRUE;
if (enabled) { // Boolean -> boolean.
    System.out.println("Enabled");
}

Boolean unknown = null;
// if (unknown) { } // NullPointerException khi unboxing.
~~~

Khi `Boolean` biểu diễn **ba trạng thái** (true/false/không biết), phải quyết định chính sách rõ ràng. Chẳng hạn:

~~~java
if (Boolean.TRUE.equals(unknown)) {
    System.out.println("Được bật");
}
~~~

`Boolean.TRUE.equals(unknown)` trả `false` nếu `unknown == null`, nên không gây lỗi unboxing. Cách viết này phù hợp khi chỉ trạng thái `TRUE` mới được xem là bật.

## 5. Boxing khi truyền đối số phương thức

Autoboxing làm cho lời gọi phương thức nhận wrapper có thể sử dụng primitive trực tiếp:

~~~java
public class MethodArgumentBoxing {
    static void printCount(Integer value) {
        System.out.println("Wrapper: " + value);
    }

    static void printPrimitive(int value) {
        System.out.println("Primitive: " + value);
    }

    public static void main(String[] args) {
        int primitive = 15;
        Integer wrapper = 16;

        printCount(primitive);    // Boxing: int -> Integer.
        printPrimitive(wrapper);  // Unboxing: Integer -> int.
    }
}
~~~

Lời gọi `printCount(primitive)` có thể biên dịch vì ngữ cảnh **truyền đối số** cho phép boxing. Tương tự, `printPrimitive(wrapper)` cho phép unboxing.

### 5.1. Truyền wrapper không làm biến ở caller được cập nhật

Java truyền đối số theo **giá trị**. Khi truyền wrapper, giá trị được truyền là một bản sao của **tham chiếu**, không phải một biến ở caller có thể được gán lại từ bên trong phương thức:

~~~java
public class ParameterPassing {
    static void replace(Integer value) {
        value = 99;  // Chỉ gán lại biến cục bộ value.
    }

    public static void main(String[] args) {
        Integer count = 10;
        replace(count);
        System.out.println(count); // 10
    }
}
~~~

`Integer` lại là immutable, nên phương thức cũng không thể thay đổi phần số nguyên bên trong đối tượng.

So sánh với việc nhận một collection mutable: phương thức vẫn nhận một bản sao tham chiếu, nhưng có thể thay đổi **đối tượng collection mà cả hai cùng trỏ tới**, nếu API cho phép:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> scores = new ArrayList<>();
appendScore(scores);
System.out.println(scores); // [10]

static void appendScore(List<Integer> values) {
    values.add(10); // Boxing int -> Integer, sửa chính List được chia sẻ.
}
~~~

*Đoạn trên minh họa các câu lệnh và phương thức trong cùng một lớp; khi viết chương trình hoàn chỉnh, đặt chúng trong một lớp Java hợp lệ.*

## 6. Overloading: boxing không luôn là chuyển đổi được ưu tiên

Khi một phương thức có nhiều overload, kết quả chọn overload được quyết định **ở thời điểm biên dịch** dựa trên quy tắc áp dụng phương thức của Java. Boxing không được coi là “ưu tiên hơn mọi chuyển đổi”.

### 6.1. Widening primitive có thể thắng boxing

~~~java
public class OverloadExample {
    static void process(long value) {
        System.out.println("long");
    }

    static void process(Integer value) {
        System.out.println("Integer");
    }

    public static void main(String[] args) {
        process(5);                // long
        process(Integer.valueOf(5)); // Integer
    }
}
~~~

Giải thích:

- `process(5)` truyền một `int`. Trong giai đoạn áp dụng phương thức không boxing, `int` có thể **widening** thành `long`, nên chọn `process(long)`.
- Để gọi `process(Integer)` với `5` phải boxing; giai đoạn xét chuyển đổi đó chỉ cần thiết nếu không tìm được lựa chọn thích hợp ở giai đoạn trước.
- `process(Integer.valueOf(5))` đưa vào một `Integer`: overload nhận `Integer` khớp trực tiếp.

Đây là quy tắc quan trọng khi đọc thư viện có nhiều overload. Không suy ra rằng tên wrapper xuất hiện trong overload thì mọi literal số sẽ chọn overload đó.

### 6.2. Boxing và varargs

~~~java
public class VarargsOverload {
    static void send(Integer value) {
        System.out.println("Integer");
    }

    static void send(int... values) {
        System.out.println("varargs");
    }

    public static void main(String[] args) {
        send(7);             // Integer
        send(7, 8);          // varargs
        send(new int[] {9}); // varargs
    }
}
~~~

Với `send(7)`, overload `send(Integer)` có thể được chọn trong giai đoạn cho phép boxing, trước khi compiler cần xét `send(int...)` theo lời gọi varargs. Lời gọi có hai số `send(7, 8)` không khớp overload một đối số, nên dùng varargs.

**Thứ tự tư duy khi đọc overload:** kiểm tra các phương thức áp dụng được không cần boxing/varargs; sau đó xét boxing/unboxing; cuối cùng xét khả năng dùng tham số có độ dài biến đổi. Trên thực tế còn có quy tắc xác định phương thức “cụ thể hơn”, nên một số overload có thể gây lỗi **ambiguous invocation** và cần sửa API hoặc gọi tường minh.

### 6.3. Chuyển đổi không phải lúc nào cũng được xâu chuỗi

~~~java
static void acceptLong(Long value) {
    System.out.println(value);
}

// acceptLong(10); // Không biên dịch: int không được widen sang long rồi box Long.
acceptLong(10L);   // Hợp lệ: boxing long -> Long.

Integer number = 10;
// acceptLong(number); // Không biên dịch: Integer -> int -> long -> Long
//                     // không phải chuỗi chuyển đổi truyền đối số hợp lệ.

acceptLong(number.longValue()); // Tường minh chuyển thành long, rồi box.
~~~

Khi overload hoặc API mong đợi `Long`, cách rõ ràng nhất là tạo giá trị `long`/`Long` đúng kiểu, không ép compiler thực hiện chuỗi chuyển đổi không được quy định.

## 7. Generic method: vì sao truyền `int` có thể suy luận `T = Integer`?

Tham số kiểu generic chỉ nhận **kiểu tham chiếu**, không nhận primitive:

~~~java
static <T> T identity(T value) {
    return value;
}

Integer boxed = identity(10);
String name = identity("An");
~~~

Ở lời gọi `identity(10)`, `int` được box thành `Integer` khi cần; compiler có thể suy luận `T` là `Integer`. Nhưng không có một instantiation `identity<int>` theo cú pháp generic của Java.

~~~java
// Không hợp lệ:
 // List<int> ints = new ArrayList<int>();

// Hợp lệ:
List<Integer> ints = new ArrayList<>();
~~~

Toán tử diamond `<>` xuất hiện trong Java 7. Trên Java 5, phần khởi tạo cần ghi đầy đủ như `new ArrayList<Integer>()`. Quy tắc generic chỉ nhận kiểu tham chiếu đã có từ Java 5 và vẫn giữ nguyên.

### 7.1. Boxing không xóa kiểu tĩnh của lời gọi

~~~java
static <T> void audit(T value) {
    System.out.println(value.getClass().getSimpleName());
}

audit(10);    // Thường nhận một Integer tương ứng với 10.
audit(10L);   // Long.
audit(true);  // Boolean.
~~~

Đây là ví dụ minh họa inference. **Không** nên gọi `value.getClass()` trong hàm generic nếu `value` có thể `null`. Generic đảm bảo đúng kiểu tham chiếu theo hợp đồng compile-time, nhưng không tự loại bỏ `null`.

## 8. Boxing trong collection: `List<Integer>` lưu đối tượng wrapper

Đây là trường hợp autoboxing xuất hiện thường xuyên nhất trong Java ứng dụng. Vì `List<E>` và `Map<K,V>` dùng kiểu tham chiếu, chúng không trực tiếp chứa phần tử primitive `int` ở cấp tham số kiểu.

~~~java
import java.util.ArrayList;
import java.util.List;

public class ScoresExample {
    public static void main(String[] args) {
        List<Integer> scores = new ArrayList<>();

        scores.add(7);    // Boxing int -> Integer.
        scores.add(8);    // Boxing.
        scores.add(10);   // Boxing.

        Integer firstBoxed = scores.get(0); // Đọc tham chiếu Integer.
        int firstPrimitive = scores.get(0); // Unboxing Integer -> int.

        int total = 0;
        for (int score : scores) { // Mỗi phần tử Integer được unbox.
            total += score;
        }

        System.out.println(firstBoxed);     // 7
        System.out.println(firstPrimitive); // 7
        System.out.println(total);          // 25
    }
}
~~~

Khi gọi `scores.add(7)`, giá trị `int` được box để phù hợp với `E = Integer`. Khi đọc vào `int`, compiler phải unbox. Điều tương tự xảy ra trong vòng lặp for-each với biến lặp là kiểu primitive.

**Chi tiết quan trọng:** `List<Integer>` chứa **tham chiếu đến `Integer`**, không phải một dãy các ô nhớ kiểu `int` giống `int[]`. Vì vậy có thể phát sinh chi phí bộ nhớ, đối tượng và boxing/unboxing khi thao tác khối lượng lớn.

### 8.1. Generic collection khác mảng primitive

~~~java
int[] primitiveScores = {7, 8, 10};
Integer[] boxedScores = {7, 8, 10};

List<Integer> scores = new java.util.ArrayList<>();
scores.add(7);

// Không hợp lệ:
// List<int> invalid = new ArrayList<>();
// Integer[] wrongArray = primitiveScores;
~~~

Không có phép tự động chuyển **toàn bộ** `int[]` thành `Integer[]` chỉ vì có boxing cho **một giá trị `int`**. Nếu cần chuyển đổi giữa các cấu trúc, phải xử lý phần tử hoặc sử dụng API chuyên biệt.

### 8.2. Cẩn thận với `Arrays.asList` và primitive array

~~~java
import java.util.Arrays;
import java.util.List;

List<Integer> boxedList = Arrays.asList(1, 2, 3);
System.out.println(boxedList.size()); // 3

int[] primitive = {1, 2, 3};
List<int[]> oneArray = Arrays.asList(primitive);
System.out.println(oneArray.size()); // 1
~~~

Vì `Arrays.asList` là một phương thức generic dùng varargs, khi truyền ba đối số primitive `1, 2, 3`, chúng có thể được box thành `Integer` và kết quả là `List<Integer>`. Nhưng khi truyền **một mảng `int[]`**, mảng ấy là **một đối tượng** và được coi là một phần tử kiểu `int[]`. Java không tự chuyển từng phần tử trong mảng này thành `Integer`.

Lưu ý thêm: `Arrays.asList` trả về danh sách **có kích thước cố định** dựa trên mảng bên trong. Có thể dùng `set` nhưng `add`/`remove` thay đổi kích thước sẽ ném `UnsupportedOperationException`. Nếu muốn danh sách có thể thêm/xóa, tạo bản sao:

~~~java
List<Integer> mutable =
        new java.util.ArrayList<>(Arrays.asList(1, 2, 3));
mutable.add(4);
~~~

Đây là lựa chọn hợp lệ trong Java hiện đại; không cần tự triển khai collection chỉ để hỗ trợ boxing.

## 9. Boxing và những collection factory của Java hiện đại

Từ Java 9, các factory như `List.of` và `Set.of` cho phép tạo collection không cho phép sửa qua API của chúng:

~~~java
import java.util.List;

List<Integer> priorities = List.of(1, 3, 5);
int highest = priorities.get(2); // Unboxing Integer -> int.

// priorities.add(7); // Biên dịch được, nhưng ném UnsupportedOperationException.
~~~

Giá trị `1, 3, 5` được box khi cần. **Tính không cho sửa** đến từ implementation của `List.of`, không đến từ boxing hoặc generics.

`List.of` cũng không chấp nhận phần tử `null`. Trong khi đó, `ArrayList<Integer>` có thể chứa `null`:

~~~java
List<Integer> values = new java.util.ArrayList<>();
values.add(null); // Có thể lưu null vì E là kiểu tham chiếu Integer.

// int first = values.get(0);
// Ném NullPointerException khi unboxing null.
~~~

Sự khác biệt giữa các implementation rất quan trọng: khả năng chứa `null`, sửa đổi, sắp xếp hay thêm phần tử được xác định bởi **hợp đồng collection**, không bởi việc `Integer` là wrapper.

## 10. `Map<String, Integer>`: boxing khi đếm và đọc giá trị

`Map<K,V>` thường xuất hiện trong mã nghiệp vụ: đếm số lần, quản lý số lượng tồn kho, mã trạng thái, điểm số.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> inventory = new HashMap<>();

inventory.put("book", 5);   // Boxing int -> Integer.
inventory.put("pen", 12);   // Boxing.

Integer boxedBookCount = inventory.get("book");
int bookCount = inventory.get("book"); // Unboxing.

System.out.println(boxedBookCount); // 5
System.out.println(bookCount);      // 5
~~~

Với khóa có mặt và giá trị khác `null`, đoạn này hợp lệ. Nhưng `Map.get` còn có trường hợp không tìm thấy khóa.

### 10.1. Lỗi phổ biến: unboxing kết quả `Map.get` bị null

~~~java
Map<String, Integer> stock = new HashMap<>();
stock.put("book", 5);

// Không có khóa "tablet":
Integer maybeCount = stock.get("tablet"); // null.

// int count = stock.get("tablet"); // Ném NullPointerException.
~~~

Compiler cho phép chuyển `Integer` sang `int`; ngoại lệ xuất hiện khi runtime gặp `null`.

Cách xử lý tùy hợp đồng:

~~~java
Integer maybeCount = stock.get("tablet");

int countIfMissingIsZero =
        (maybeCount != null) ? maybeCount : 0;

if (maybeCount == null) {
    System.out.println("Không có dữ liệu tồn kho");
}
~~~

Cách này phân biệt rõ “không có dữ liệu” với “giá trị bằng không” khi nghiệp vụ cần.

### 10.2. `getOrDefault` và `merge` (Java 8+)

Java 8 bổ sung các thao tác giúp xử lý bản đồ đếm gọn hơn:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<>();

int current = counts.getOrDefault("download", 0); // 0.
counts.merge("download", 1, Integer::sum);         // 1.
counts.merge("download", 1, Integer::sum);         // 2.

System.out.println(counts.get("download")); // 2.
~~~

Trong ví dụ:

- `getOrDefault("download", 0)` nhận giá trị mặc định `0` dưới dạng `Integer` khi cần; gán kết quả vào `int` thực hiện unboxing.
- `merge` nhận giá trị `1` qua boxing; `Integer::sum` tính tổng các `int` phù hợp sau unboxing và trả `Integer`.
- `getOrDefault` và `merge` là **API Java 8**, còn boxing, `Map<K,V>` generic và unboxing là nền tảng có từ Java 5.

**Phân biệt thiếu khóa với giá trị được ánh xạ thành null:** nếu một map cho phép lưu `null` và khóa đang ánh xạ tới `null`, `getOrDefault` có thể trả **`null`** thay vì giá trị mặc định, bởi bản đồ vẫn chứa ánh xạ cho khóa ấy. Nếu sau đó gán vào `int`, vẫn có thể gặp `NullPointerException`. Vì vậy `getOrDefault` không phải công cụ tổng quát để “biến mọi `null` thành số 0”.

Ví dụ:

~~~java
Map<String, Integer> values = new HashMap<>();
values.put("unknown", null);

Integer result = values.getOrDefault("unknown", 0);
System.out.println(result); // null đối với HashMap này.

// int primitive = values.getOrDefault("unknown", 0);
// Có thể ném NullPointerException.
~~~

Khi chính sách là “coi cả null và vắng mặt như 0”, cần xử lý null tường minh hoặc dùng một mô hình dữ liệu bảo đảm không lưu null.

### 10.3. Đếm song song: boxing không đem lại atomicity

~~~java
// Không an toàn nếu nhiều luồng cùng dùng HashMap mà không đồng bộ:
Integer previous = counts.get("download");
counts.put("download", previous == null ? 1 : previous + 1);
~~~

Chuỗi thao tác đọc–tính–ghi này không tự atomic. Boxing chỉ giúp lưu giá trị trong map. Khi có truy cập đồng thời, cân nhắc `ConcurrentHashMap` với các phép cập nhật theo khóa thích hợp, `AtomicInteger`/`LongAdder` cho bộ đếm, hoặc sử dụng khóa theo nhu cầu thực tế. Kiến thức `java.util.concurrent` và Java Memory Model vẫn cần được áp dụng độc lập với generics.

## 11. For-each, stream và phép unboxing ẩn trong vòng lặp

Vòng lặp for-each được đưa vào Java 5 và thường đi cùng generic collection:

~~~java
import java.util.Arrays;
import java.util.List;

List<Integer> amounts = Arrays.asList(3, 4, 5);

int total = 0;
for (int amount : amounts) {
    total += amount; // Mỗi Integer trong danh sách được unbox thành int.
}
System.out.println(total); // 12.
~~~

Nếu danh sách có phần tử `null`, lỗi xảy ra **ngay khi gán phần tử đang duyệt sang biến primitive `amount`**:

~~~java
List<Integer> amounts = Arrays.asList(3, null, 5);

// for (int amount : amounts) { ... }
// Sẽ ném NullPointerException ở phần tử null.
~~~

Với các tập dữ liệu lớn hoặc tính toán số học nặng, Java 8+ cung cấp stream chuyên cho primitive như `IntStream`, `LongStream` và `DoubleStream`:

~~~java
import java.util.stream.IntStream;

int sum = IntStream.rangeClosed(1, 100).sum();
System.out.println(sum); // 5050.
~~~

`IntStream` giúp nhiều phép tính thao tác trực tiếp với `int` trong pipeline. Khi nguồn ban đầu vẫn là `List<Integer>`, chuyển qua `mapToInt(Integer::intValue)` vẫn phải unbox các phần tử; API mới không tự xóa bỏ chi phí đã có ở dữ liệu nguồn.

## 12. Boxing trong varargs và lời gọi dùng collection

Varargs `T...` và boxing cùng xuất hiện trong Java 5, nhưng chúng giải quyết hai nhu cầu khác nhau:

- **Varargs:** cho phép truyền số lượng đối số thay đổi.
- **Boxing:** chuyển primitive thành wrapper khi tham số thực tế yêu cầu kiểu tham chiếu.

Ví dụ:

~~~java
import java.util.Arrays;
import java.util.List;

public class BoxingVarargs {
    static void accept(Integer... values) {
        for (Integer value : values) {
            System.out.println(value);
        }
    }

    public static void main(String[] args) {
        accept(1, 2, 3); // Các int được box thành Integer trong varargs.

        List<Integer> numbers = Arrays.asList(1, 2, 3);
        System.out.println(numbers);
    }
}
~~~

Compiler có thể tạo mảng `Integer[]` và thực hiện boxing từng đối số `int` khi gọi `accept(1, 2, 3)`. Trong ví dụ `Arrays.asList(1, 2, 3)`, compiler suy luận kiểu tham số là `Integer` và xử lý các literal số theo ngữ cảnh generic varargs.

Điểm cần nhớ: varargs không phải cơ chế biến một `int[]` thành `Integer[]`. Nếu muốn nhận mảng primitive không qua boxing, khai báo API chuyên biệt `int...`:

~~~java
static long sum(int... values) {
    long total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}

long result = sum(1, 2, 3);
~~~

Đây vẫn là một cách thiết kế API hợp lý trên Java hiện đại, đặc biệt khi thao tác số học là trọng tâm.

## 13. Wrapper identity: tránh so sánh hai `Integer` bằng `==`

`Integer` là đối tượng tham chiếu. Với hai wrapper, toán tử `==` so sánh **đồng nhất tham chiếu**, không phải giá trị số theo ý nghĩa nghiệp vụ:

~~~java
Integer left = Integer.valueOf(1_000);
Integer right = Integer.valueOf(1_000);

System.out.println(left.equals(right)); // true

// Không dựa vào left == right để kiểm tra hai số bằng nhau.
~~~

Java có cơ chế tái sử dụng một số giá trị wrapper, đặc biệt các giá trị nguyên trong phạm vi nhỏ. Chính cơ chế đó khiến vài phép so sánh `==` giữa wrapper “tình cờ” trả về `true`, trong khi những giá trị khác lại không. **Kết quả đồng nhất tham chiếu không phải hợp đồng để kiểm tra giá trị số.**

Lựa chọn an toàn tùy tình huống:

~~~java
import java.util.Objects;

Integer a = 120;
Integer b = 120;

// An toàn kể cả khi có null:
boolean sameNullableValue = Objects.equals(a, b);

// Nếu chắc chắn khác null:
boolean sameNumber = a.equals(b);

// Nếu cần so sánh thứ tự:
int order = Integer.compare(a, b);
~~~

`Objects.equals` có từ Java 7; `Integer.compare` cũng được bổ sung ở Java 7. Chúng là những API hiện hành hữu ích. Đừng dùng constructor wrapper chỉ để “kiểm tra caching” hoặc cưỡng bức tạo đối tượng mới; trong mã hiện đại, boxing và các factory `valueOf` là lựa chọn thông thường.

### 13.1. `==` giữa wrapper và primitive lại có thể unbox

~~~java
Integer wrapper = 5;
int primitive = 5;

System.out.println(wrapper == primitive); // true: so sánh giá trị sau unboxing.

Integer anotherWrapper = 5;
// wrapper == anotherWrapper so sánh tham chiếu, không phải kiểm tra giá trị.
~~~

Ngữ cảnh toán tử quyết định có unboxing hay không. Nếu một toán hạng là primitive số, Java có thể unbox wrapper để thực hiện so sánh số học. Nếu cả hai đều là tham chiếu cùng nhóm wrapper, `==` là so sánh tham chiếu.

**Rủi ro:** `Integer maybe = null; if (maybe == 5) ...` có thể ném `NullPointerException` vì phép so sánh cần unbox `maybe`.

### 13.2. `equals` phân biệt kiểu wrapper

~~~java
Integer oneInt = 1;
Long oneLong = 1L;

System.out.println(oneInt.equals(oneLong)); // false.
System.out.println(oneInt.longValue() == oneLong.longValue()); // true.
~~~

Hai số có cùng giá trị toán học nhưng lớp wrapper khác nhau. `Integer.equals` kiểm tra đối tượng có đúng kiểu `Integer` và cùng giá trị hay không. Nếu cần so sánh giữa các **loại số khác nhau**, cần định nghĩa chính sách chuyển kiểu phù hợp, đồng thời cân nhắc mất độ chính xác khi dùng `float`/`double` cho dữ liệu lớn hoặc tiền tệ.

## 14. Boxing trong phép gán và lời gọi API: những trường hợp nên dự đoán trước

| Đoạn code | Hợp lệ? | Giải thích |
|---|---|---|
| `Integer x = 10;` | Có | Boxing `int` → `Integer` |
| `int x = Integer.valueOf(10);` | Có | Unboxing `Integer` → `int` |
| `Object x = 10;` | Có | Boxing sang `Integer` rồi widening reference |
| `Number x = 10;` | Có | Boxing sang `Integer` rồi widening reference |
| `long x = Integer.valueOf(10);` | Có | Unboxing sang `int` rồi widening primitive sang `long` |
| `Long x = 10L;` | Có | Boxing `long` → `Long` |
| `Long x = 10;` | Không | Không áp dụng chuỗi `int` → `long` → `Long` tự động |
| `List<Integer> xs = new ArrayList<>(); xs.add(10);` | Có | Giá trị `int` được box khi gọi `add(Integer)` |
| `List<int> xs;` | Không | Generic type argument không thể là primitive |
| `int x = map.get("missing");` | Có thể biên dịch, có thể lỗi lúc chạy | Nếu `get` trả `null`, unboxing ném `NullPointerException` |
| `Integer a = null; int b = a;` | Có thể biên dịch, lỗi lúc chạy | Unboxing `null` |
| `Integer a = 1; Integer b = 1; a.equals(b);` | Có | So sánh wrapper theo giá trị |
| `Integer a = 1; Integer b = 1; a == b;` | Có nhưng không phù hợp để so sánh giá trị | So sánh tham chiếu wrapper |

Một lưu ý tinh tế: trong phép gán **một số hằng kiểu `int` có thể được thu hẹp rồi boxing sang `Byte`, `Short` hoặc `Character`** nếu giá trị hằng nằm trong miền biểu diễn của kiểu đích. Đây là quy tắc riêng của assignment conversion, không phải căn cứ để suy đoán mọi lời gọi phương thức đều có thể tự thực hiện chuỗi narrowing + boxing. Trong API công khai, hãy truyền đối số có kiểu chính xác để tránh gây hiểu lầm.

## 15. Giá trị vắng mặt: nên dùng `null`, wrapper hay một mô hình khác?

Một lý do dùng wrapper là biểu diễn khả năng **không có giá trị**:

~~~java
Integer optionalAge = null;
Integer availableAge = 26;
~~~

Nhưng `null` cũng có giá phải trả:

- Không thể unbox khi tham chiếu đang `null`.
- Không thể gọi trực tiếp phương thức trên wrapper null.
- Một số collection hoặc API hiện đại không chấp nhận null.
- Dữ liệu mất phân biệt nếu ứng dụng không định nghĩa rõ “null”, “0” và “không có khóa”.

Với giá trị **luôn phải có**, primitive thể hiện ý định rõ hơn:

~~~java
int retryCount = 0;
boolean active = false;
~~~

Với kết quả có thể không tồn tại, có thể trả `OptionalInt` hoặc `Optional<Integer>` (Java 8+) nếu thích hợp với thiết kế API:

~~~java
import java.util.OptionalInt;

static OptionalInt findAge(boolean found) {
    return found ? OptionalInt.of(26) : OptionalInt.empty();
}

OptionalInt age = findAge(false);
System.out.println(age.isPresent()); // false.
~~~

`OptionalInt` được thiết kế cho giá trị primitive `int` có thể vắng mặt mà không cần đóng hộp trong chính đối tượng chứa kết quả. Nó không tự giải quyết mọi lựa chọn API: xem xét cách caller tiêu thụ dữ liệu, serialization và hợp đồng nghiệp vụ.

Nếu một field trong DTO nhận dữ liệu có thể vắng mặt cần dùng `Integer`, hãy mô tả rõ ý nghĩa của `null` và kiểm tra trước khi tính toán.

## 16. Chi phí boxing: khi nào cần lưu ý?

Autoboxing rất tiện cho code ứng dụng thông thường, đặc biệt khi giao tiếp với `List`, `Map` hoặc generic API. Tuy nhiên, nó có thể kéo theo:

1. **Đối tượng wrapper và tham chiếu:** `List<Integer>` thường cần lưu tham chiếu đến wrapper, khác với `int[]`.
2. **Cấp phát hoặc tái sử dụng đối tượng:** Java có thể tái sử dụng một số wrapper hoặc tối ưu hóa đối tượng; **không nên giả định** mỗi boxing luôn tạo một đối tượng mới, cũng không nên giả định boxing luôn miễn phí.
3. **Chuyển đổi lặp lại:** đọc `Integer` thành `int`, tính toán rồi ghi lại `Integer` có thể tạo thêm công việc và rác bộ nhớ.
4. **Unboxing sai dữ liệu:** `null` có thể gây lỗi runtime ngay trong phép toán hoặc vòng lặp.
5. **Giá trị toán học không thay đổi:** wrapper vẫn tuân thủ miền biểu diễn và các quy tắc tràn số của primitive tương ứng khi unboxing để tính toán.

Một ví dụ thường xuất hiện:

~~~java
Integer sum = 0;

for (int i = 0; i < 1_000_000; i++) {
    sum += i; // Unbox -> tính toán int -> box lại.
}
~~~

Nếu biến dùng chỉ để cộng số và không cần ở dạng object, cách tự nhiên hơn:

~~~java
long sum = 0;

for (int i = 0; i < 1_000_000; i++) {
    sum += i;
}
~~~

Ở đây `long` còn giúp tránh tràn số `int` với tổng lớn. Lựa chọn kiểu cần đáp ứng cả **miền giá trị** lẫn **chi phí thực thi**.

**Đừng tối ưu mù quáng.** Compiler JIT và runtime có nhiều tối ưu hóa; mức chi phí thực tế tùy ứng dụng. Hãy ưu tiên mã rõ ràng, đo đạc trên workload đại diện khi vùng xử lý thực sự là điểm nóng.

## 17. Tình huống thực tế: thống kê số lần xử lý theo trạng thái

Xét một dịch vụ thu thập trạng thái tác vụ. Mỗi lần hoàn tất tác vụ, bộ đếm theo trạng thái tăng thêm một:

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class StatusCounter {
    public static void main(String[] args) {
        List<String> events = Arrays.asList(
                "SUCCESS", "FAILED", "SUCCESS", "SUCCESS", "FAILED"
        );

        Map<String, Integer> counters = new HashMap<>();

        for (String event : events) {
            counters.merge(event, 1, Integer::sum);
        }

        int successCount = counters.getOrDefault("SUCCESS", 0);
        int unknownCount = counters.getOrDefault("UNKNOWN", 0);

        System.out.println(successCount); // 3
        System.out.println(unknownCount); // 0
    }
}
~~~

Lý do thiết kế:

- `Map<String, Integer>` là cấu trúc chuẩn có kiểu rõ ràng; `int` không thể dùng trực tiếp làm generic type argument.
- `merge(event, 1, Integer::sum)` diễn đạt thao tác cộng bộ đếm. Tham số `1` được box thành `Integer` khi cần.
- `successCount` nhận `int` nên giá trị lấy từ map được unbox.
- `getOrDefault("UNKNOWN", 0)` thể hiện chính sách **khóa không tồn tại có giá trị 0**. Trong ví dụ map không lưu null, nên việc unbox an toàn.
- `merge`, `getOrDefault` và method reference (`Integer::sum`) có từ Java 8; generic collections, boxing, unboxing và for-each có từ Java 5.

Nếu sự kiện đến từ **nhiều luồng**, `HashMap` ở ví dụ chưa đủ: việc truy cập đồng thời phải được thiết kế riêng. Với cập nhật đồng thời, có thể cân nhắc `ConcurrentHashMap<String, Integer>` cùng `merge` trên một khóa, hoặc bộ đếm chuyên dụng, tùy quy mô và yêu cầu thống kê. Việc `Integer` được boxing không làm thao tác cập nhật trên `HashMap` thành atomic.

### 17.1. Khi số lượng sự kiện cực lớn

Nếu đây là một vòng lặp xử lý hàng triệu sự kiện mỗi giây, hãy đánh giá:

- Có thật sự cần map theo chuỗi hay có thể dùng enum và `EnumMap` trong miền giá trị cố định?
- Có thể cộng số lượng ở biến `int`/`long` cục bộ rồi cập nhật map theo lô không?
- Có cần đồng thời? Nếu có, chiến lược cập nhật theo khóa đã an toàn chưa?
- Kết quả có nguy cơ vượt giới hạn `int` không? Nếu có, cân nhắc `long`/`Long` hoặc kiểu số phù hợp.
- Hiệu năng thực tế qua profiling có cho thấy boxing hoặc cấp phát đang là nút thắt không?

Những cân nhắc này vẫn có giá trị trong Java hiện đại, không phụ thuộc vào việc boxing xuất hiện từ Java 5.

## 18. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân | Cách xử lý phù hợp |
|---|---|---|
| Gán `int` vào `Integer` vẫn biên dịch | Assignment context cho phép boxing | Đây là hành vi mong đợi |
| `Long x = 5;` không biên dịch | Không tự ghép widening `int` → `long` rồi boxing `Long` | Dùng `5L` hoặc giá trị `long` tường minh |
| Overload nhận `long` được gọi thay vì `Integer` | Widening primitive có thể áp dụng trước boxing | Đọc chữ ký overload và truyền kiểu tường minh khi cần |
| `List<int>` báo lỗi | Generics yêu cầu kiểu tham chiếu | Dùng `List<Integer>` hoặc `int[]` |
| `Arrays.asList(intArray).size() == 1` | Mảng primitive được xem là **một phần tử** varargs generic | Chuyển từng phần tử hoặc dùng API cho primitive |
| `int x = list.get(i)` ném NPE | Phần tử là `null` và bị unbox | Kiểm tra null hoặc dùng nguồn không cho null |
| `int x = map.get(key)` ném NPE | Không có khóa hoặc giá trị gắn với khóa là null | Xác định chính sách thiếu dữ liệu trước khi unbox |
| `getOrDefault` vẫn trả null | Khóa tồn tại và được ánh xạ tới null | Kiểm tra/loại bỏ null trong hợp đồng dữ liệu |
| Hai `Integer` có cùng số nhưng `==` không như kỳ vọng | `==` trên wrapper so sánh tham chiếu | Dùng `equals`/`Objects.equals` hoặc chuyển sang primitive có kiểm soát |
| `Integer total++` quá chậm ở đoạn nóng | Unbox rồi box lặp lại | Dùng primitive accumulator khi thích hợp, đo đạc |
| `Integer count++` bị mất cập nhật giữa các luồng | Phép tăng không atomic | Dùng atomic type/khóa, thiết kế đồng thời phù hợp |
| `List.of(1,2).add(3)` ném ngoại lệ | `List.of` là collection không cho sửa | Chọn mutable list khi cần thêm/xóa |
| Gán lại wrapper trong method không ảnh hưởng caller | Tham số là bản sao của giá trị tham chiếu, wrapper immutable | Trả kết quả hoặc dùng đối tượng trạng thái phù hợp |

## 19. Quy trình đọc code có boxing

Khi gặp một dòng code dễ gây nhầm lẫn, phân tích theo thứ tự:

1. **Kiểu tĩnh của biểu thức nguồn là gì?** `int`, `long`, `Integer`, `Number` hay một kiểu generic?
2. **Kiểu mà vị trí sử dụng yêu cầu là gì?** Biến đích, tham số overload, `List<E>` hay kiểu trả về?
3. **Có chuyển đổi ngầm hợp lệ không?** Boxing, unboxing, widening primitive hoặc widening reference theo ngữ cảnh.
4. **Giá trị runtime có thể là `null` không?** Nếu có unboxing, đây là rủi ro cần xử lý.
5. **Đang so sánh giá trị hay tham chiếu?** Chọn `equals`, `Objects.equals` hoặc toán tử trên primitive phù hợp.
6. **Có tác động về tài nguyên và đồng thời không?** Với vòng lặp nóng hoặc dữ liệu chia sẻ, cân nhắc primitive/atomic và đo đạc.

Ví dụ câu lệnh:

~~~java
int count = stock.get("book");
~~~

Phân tích: `stock` có thể là `Map<String,Integer>`, `get` trả `Integer`, biến `count` yêu cầu `int` nên compiler thêm unboxing, và nếu kết quả `get` là `null` thì ném `NullPointerException`. Chỉ đọc được dòng code đúng khi đã hiểu **toàn bộ hợp đồng** của map và dữ liệu.

## 20. Bài tập thực hành

### Bài tập 1 — Nhận diện boxing trong phép gán

Phân loại chuyển đổi của mỗi dòng:

~~~java
int a = 5;
Integer b = a;
Number c = a;
long d = b;
Long e = 5L;
// Long f = 5;
~~~

Giải thích vì sao `f` không hợp lệ; viết một phiên bản đúng mà không cần raw type hay ép kiểu không an toàn.

### Bài tập 2 — Chọn overload

Dự đoán kết quả rồi giải thích:

~~~java
static void choose(long value) {
    System.out.println("long");
}
static void choose(Integer value) {
    System.out.println("Integer");
}

choose(7);
choose(Integer.valueOf(7));
~~~

Sau đó thêm overload `choose(int... values)` và dự đoán việc gọi `choose(7, 8)`.

### Bài tập 3 — Collection và unboxing null

~~~java
List<Integer> values = new ArrayList<>();
values.add(1);
values.add(null);
values.add(3);

int sum = 0;
for (int value : values) {
    sum += value;
}
~~~

Giải thích điểm phát sinh ngoại lệ. Viết hai giải pháp: một giải pháp **từ chối null** và một giải pháp **bỏ qua null**; mô tả rõ chính sách nào phù hợp cho từng trường hợp.

### Bài tập 4 — Primitive array và `Arrays.asList`

So sánh:

~~~java
List<Integer> a = Arrays.asList(1, 2, 3);
List<int[]> b = Arrays.asList(new int[] {1, 2, 3});
~~~

Kết quả `size()` lần lượt là bao nhiêu? Vì sao Java không tự biến `int[]` thành `Integer[]`?

### Bài tập 5 — Đếm tần suất bằng Map

Viết hàm đếm số lần xuất hiện của từng từ trong `List<String>` vào `Map<String, Integer>`. Thử cách dùng `getOrDefault` rồi `put` và cách dùng `merge`. Giải thích vị trí boxing/unboxing trong mỗi cách. Chú ý trường hợp map đã chứa giá trị `null`.

### Bài tập 6 — So sánh wrapper

Dự đoán:

~~~java
Integer a = 1000;
Integer b = 1000;
Long c = 1000L;

System.out.println(a.equals(b));
System.out.println(a.equals(c));
System.out.println(a.longValue() == c.longValue());
~~~

Vì sao không nên thay `a.equals(b)` bằng `a == b` khi cần so sánh giá trị?

### Bài tập 7 — Tối ưu bộ cộng

Viết hai phiên bản tính tổng các số nguyên từ 0 đến 999.999: một phiên bản dùng `Integer total`, một phiên bản dùng `long total`. Giải thích các chuyển đổi trong vòng lặp. Khi nào mới nên chạy benchmark để kết luận về hiệu năng?

### Bài tập 8 — Bảo vệ API trước null

Thiết kế hàm nhận một giá trị `Integer` có thể `null` và trả `int` theo hợp đồng: nếu null thì dùng `0`, nếu khác null thì giữ nguyên số. Thử với `null`, `0` và `5`. Giải thích tại sao cách này có thể không phù hợp nếu “không có dữ liệu” phải khác “dữ liệu bằng 0”.

## 21. Câu hỏi tự kiểm tra

1. Boxing và unboxing lần lượt chuyển giữa những nhóm kiểu nào?
2. `Integer x = 5;` và `int y = x;` ẩn chứa chuyển đổi gì?
3. Vì sao `Number n = 10;` hợp lệ, nhưng `Long l = 10;` không?
4. Khi overload có `long` và `Integer`, gọi bằng literal `int` thường chọn overload nào, vì sao?
5. Vì sao `List<Integer>` chấp nhận `list.add(3)` nhưng `List<int>` không tồn tại?
6. `Arrays.asList(1,2,3)` khác `Arrays.asList(new int[]{1,2,3})` ở chỗ nào?
7. Tại sao `int n = map.get("missing");` có thể ném `NullPointerException`?
8. `Map.getOrDefault` có đảm bảo trả giá trị khác `null` trong mọi trường hợp không?
9. Toán tử `==` giữa hai `Integer` kiểm tra gì? Khi một toán hạng là `int` thì sao?
10. Vì sao `Integer count++` không phải thao tác atomic?
11. Khi nào nên dùng primitive accumulator thay wrapper?
12. `IntStream` (Java 8+) giúp ích gì, và khi nguồn là `List<Integer>` thì vẫn còn chuyển đổi nào?
13. Vì sao truyền `Integer` vào method rồi gán lại tham số không làm biến của caller đổi?
14. Boxing tự động có bảo đảm rằng không hề có chi phí cấp phát không?
15. Các khái niệm Java 5 nào trong bài vẫn được dùng bên cạnh `List.of`, `Map.merge` và `OptionalInt` của Java hiện đại?

## 22. Ghi nhớ

Boxing là **chuyển primitive sang wrapper** theo ngữ cảnh được Java cho phép; unboxing chuyển **wrapper sang primitive**. Chúng được đưa vào Java 5 để code dùng collections, generic APIs và lời gọi phương thức gọn hơn, và vẫn xuất hiện trong gần như mọi ứng dụng Java hiện đại.

Ba ngữ cảnh cần nhìn rõ:

- **Phép gán:** `Integer x = 5;` box `int` thành `Integer`, còn `int y = x;` unbox. Các chuỗi widening/boxing chỉ hợp lệ theo quy tắc của ngôn ngữ, không được suy đoán tùy ý.
- **Truyền đối số:** compiler có thể box/unbox theo kiểu tham số, nhưng overload resolution thường xét widening primitive trước boxing, và varargs được xét ở giai đoạn sau.
- **Collections:** `List<Integer>`, `Map<String,Integer>` lưu wrapper. Ghi primitive có thể box; đọc vào primitive sẽ unbox. Kết quả `null` từ phần tử hoặc `Map.get` là rủi ro runtime phải được xử lý.

Hãy dùng **primitive** cho giá trị luôn có và tính toán số học; dùng **wrapper** khi hợp đồng cần kiểu tham chiếu hoặc khả năng vắng mặt; dùng `equals`/`Objects.equals` để so sánh wrapper theo giá trị; tránh unboxing `null` và tránh giả định boxing tạo ra atomicity hoặc miễn phí về hiệu năng.

Các kiến thức này liên kết trực tiếp với generics, collections, for-each, varargs, `Executor`/`Future`, atomic types và Java Memory Model trong hệ sinh thái Java hiện đại, đồng thời giúp đọc hiểu chính xác những đoạn code vốn trông rất ngắn vì được compiler chuyển đổi tự động.
