# Kiểu khai báo, kiểu biểu thức và kiểu đối tượng khi chạy

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **kiểu khai báo** (*declared type*), **kiểu của biểu thức tại thời điểm biên dịch** (*compile-time expression type*) và **lớp thực tế của đối tượng khi chạy** (*runtime class*).
- Giải thích tại sao một biến khai báo là `Animal` có thể tham chiếu đối tượng `Dog`, và tại sao gọi phương thức quá tải (*overloading*) khác với ghi đè (*overriding*).
- Phân tích phép gán, ép kiểu, `instanceof`, `null`, kiểu nguyên thủy, `var`, generic và mảng bằng hệ kiểu Java.
- Liên hệ thông tin kiểu với phân tích tĩnh mã nguồn/bytecode: phân giải lời gọi, phân tích luồng dữ liệu, phát hiện `ClassCastException`, `NullPointerException` và cảnh báo sai.

Bài học nằm trong chương **Kiểu và ngữ nghĩa** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun nghiên cứu cách phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi, rủi ro bảo mật và việc đưa công cụ vào IDE, build, CI. Nắm rõ ba cấp độ thông tin kiểu giúp đọc kết quả phân tích mà không nhầm một khả năng ở thời điểm biên dịch với sự kiện đã xảy ra khi chạy.

## 1. Ba câu hỏi về kiểu, ba loại thông tin

Xét chương trình Java:

```java
Number number = Integer.valueOf(42);
System.out.println(number.intValue());
```

Có **ba câu hỏi** khác nhau:

| Câu hỏi | Câu trả lời trong ví dụ | Cách xác định |
|---|---|---|
| Biến `number` **được khai báo kiểu gì**? | `Number` | Đọc khai báo `Number number`; kiểu này cố định theo khai báo. |
| Biểu thức `number` **được trình biên dịch xem là kiểu gì**? | `Number` | Phân giải tên biến và kiểu của biểu thức tham chiếu biến. |
| Biểu thức khởi tạo `Integer.valueOf(42)` có **kiểu tĩnh** nào? | `Integer` | Chữ ký phương thức `Integer.valueOf(int)` trả về `Integer`. |
| Đối tượng mà `number` trỏ đến **có lớp gì lúc chạy**? | `java.lang.Integer` | Đối tượng được trả về từ `Integer.valueOf(42)` là một `Integer`. |

Như vậy, **kiểu khai báo** và **kiểu biểu thức** đều thuộc thế giới thông tin tĩnh, nhưng không phải là cùng một câu hỏi. **Kiểu đối tượng lúc chạy** phụ thuộc giá trị tham chiếu thực sự giữ tại một thời điểm thực thi.

Một biểu diễn ngắn:

```text
Mã nguồn:  Number number = Integer.valueOf(42);
                    |                |
                    |                +-- Biểu thức khởi tạo: kiểu tĩnh Integer
                    +------------------- Kiểu khai báo của number: Number

Khi chạy:  number --------> [ đối tượng java.lang.Integer ]
                  tham chiếu        lớp thực tế: Integer
```

Không có đối tượng thứ hai được tạo chỉ vì phép gán cho biến kiểu `Number`. Phép gán chuyển một **tham chiếu** đến đối tượng, miễn kiểu tương thích theo quy tắc ngôn ngữ.

### Định nghĩa chính xác

**Kiểu khai báo (*declared type*)** là kiểu được ghi trong khai báo một thực thể như biến, tham số, trường, kiểu trả về của phương thức hoặc thành phần khác. Với khai báo biến cục bộ dùng `var`, trình biên dịch **suy ra kiểu tại thời điểm biên dịch**, sau đó biến vẫn có một kiểu tĩnh cố định.

**Kiểu biểu thức (*expression type*)** là kiểu mà trình biên dịch gán cho **một biểu thức cụ thể** khi kiểm tra mã. Cùng một phép tính có thể chứa nhiều biểu thức con với các kiểu khác nhau. Kiểu biểu thức được tính từ ngữ pháp, khai báo, phép toán, lời gọi phương thức và, ở những trường hợp nhất định, **ngữ cảnh kiểu đích** (*target typing*).

**Kiểu đối tượng khi chạy** là lớp thực tế của đối tượng Java mà một tham chiếu đang chỉ đến; có thể hỏi qua `obj.getClass()` nếu `obj` khác `null`. Nó thường bằng hoặc là lớp con/lớp triển khai tương thích với kiểu tham chiếu tĩnh, nhưng **không thể suy ra luôn bằng kiểu khai báo**.

Trong ngữ cảnh Java, nên gọi chính xác là **lớp runtime của đối tượng** khi muốn nói đến `getClass()`. Các đối tượng có thể mang nhiều kiểu tương thích đồng thời: một `Integer` vừa là `Integer`, `Number`, `Object` và triển khai những giao diện nhất định.

## 2. Kiểu khai báo hạn chế những thao tác nào?

Một biến kiểu cha hoặc giao diện có thể chứa tham chiếu đến đối tượng thuộc lớp con:

```java
interface Worker {
    void work();
}

class Engineer implements Worker {
    @Override
    public void work() {
        System.out.println("Implement feature");
    }

    public void writeCode() {
        System.out.println("Writing Java");
    }
}

class Example {
    static void demo() {
        Worker staff = new Engineer();
        staff.work();       // Hợp lệ: Worker khai báo work()
        // staff.writeCode(); // Không biên dịch: Worker không khai báo writeCode()
    }
}
```

Ở `staff`:

- Kiểu khai báo: `Worker`.
- Kiểu tĩnh của biểu thức `staff`: `Worker`.
- Lớp thực tế của đối tượng được tạo: `Engineer`.

Trình biên dịch kiểm tra quyền gọi `staff.work()` từ **kiểu tĩnh `Worker`**. Khi chương trình chạy, cơ chế **dynamic dispatch** chọn hiện thực `Engineer.work()` theo đối tượng thực tế.

Việc đối tượng có phương thức `writeCode()` **không tự làm cho lời gọi qua biến `Worker` hợp lệ**. Muốn truy cập chức năng chuyên biệt, mã cần dùng tham chiếu có kiểu phù hợp, ví dụ sau khi kiểm tra `instanceof`.

```java
if (staff instanceof Engineer engineer) {
    engineer.writeCode();
}
```

Đây là cú pháp *pattern matching for instanceof* được Java hỗ trợ chính thức từ Java 16. Với phiên bản Java cũ hơn, có thể dùng `instanceof` rồi ép kiểu thủ công.

### Một biến có thể tham chiếu các lớp runtime khác nhau

```java
Object value = "Hello";
System.out.println(value.getClass().getSimpleName()); // String

value = Integer.valueOf(7);
System.out.println(value.getClass().getSimpleName()); // Integer
```

**Kiểu khai báo và kiểu tĩnh của biểu thức `value` vẫn là `Object`** sau phép gán thứ hai. Chỉ có đối tượng được tham chiếu thay đổi. Đây là một biểu hiện của **đa hình** (*polymorphism*).

Khi một bộ phân tích tĩnh xem `value` mà không biết đường đi điều khiển thực tế, nó có thể phải giữ tập khả năng `String` hoặc `Integer`. Một lần chạy cụ thể chỉ quan sát được một giá trị tại một thời điểm, trong khi phân tích tĩnh phải xét những đường đi phù hợp với chương trình.

## 3. Kiểu biểu thức có thể khác kiểu biến nhận kết quả

Đừng suy ra kiểu của vế phải chỉ từ khai báo vế trái.

```java
Object result = "hello";
Number amount = Integer.valueOf(10);
double sum = 1 + 2.5;
```

| Thành phần | Kiểu tĩnh | Giải thích |
|---|---|---|
| Biểu thức `"hello"` | `String` | Literal chuỗi mang kiểu `String`. |
| Biến/biểu thức `result` | `Object` | Tên biến được tra trong khai báo. |
| Lời gọi `Integer.valueOf(10)` | `Integer` | Phương thức trả về `Integer`. |
| Biến/biểu thức `amount` | `Number` | Biến được khai báo là `Number`. |
| Biểu thức `1 + 2.5` | `double` | Áp dụng phép nâng kiểu số (*binary numeric promotion*). |
| Biến `sum` | `double` | Kiểu khai báo ở vế trái. |

Phép gán hợp lệ vì Java cho phép chuyển đổi thích hợp, ví dụ chuyển tham chiếu từ kiểu con lên kiểu cha (*widening reference conversion*) hoặc nâng kiểu số. **Phép chuyển đổi trong ngữ cảnh gán không xóa đi sự khác biệt giữa kiểu tĩnh của biểu thức nguồn và kiểu của biến nhận.**

### Không phải mọi thay đổi kiểu đều do biểu thức tự thay đổi

```java
byte small = 100;          // Hợp lệ
// byte invalid = 200;     // Lỗi biên dịch

long count = 1 + 2;        // 1 + 2 có kiểu int; sau đó chuyển thành long
double ratio = 3 / 2;      // 3 / 2 có kiểu int, giá trị 1; gán thành 1.0
double correct = 3.0 / 2;  // Phép chia double, kết quả 1.5
```

Trong `byte small = 100`, literal `100` có kiểu `int`; Java cho phép chuyển đổi thu hẹp đặc biệt đối với **biểu thức hằng số ở thời điểm biên dịch** có giá trị nằm trong phạm vi kiểu đích. Nếu chỉ nhớ “biến khai báo byte thì biểu thức 100 có kiểu byte”, bạn sẽ hiểu sai quy tắc.

Trong `double ratio = 3 / 2`, phép chia nguyên xảy ra **trước** khi kết quả `int` được chuyển thành `double`. Hệ quả là `ratio == 1.0`, không phải `1.5`. Kiểm tra kiểu biểu thức thường giải thích được lỗi logic kiểu này ngay cả khi chương trình biên dịch thành công.

### Kiểu biểu thức đôi khi phụ thuộc ngữ cảnh

Không phải mọi biểu thức Java đều có một kiểu hoàn toàn độc lập trước khi xét nơi nó xuất hiện. Một số biểu thức là **poly expression**, được kiểm tra dựa trên kiểu đích.

```java
import java.util.function.Function;
import java.util.function.Predicate;

class TargetTyping {
    static void demo() {
        Function<String, Integer> length = s -> s.length();
        Predicate<String> nonEmpty = s -> !s.isEmpty();
    }
}
```

Cùng cú pháp lambda `s -> ...` không tự khai báo một lớp runtime hay kiểu hàm tùy ý; trình biên dịch dùng **functional interface đích** để kiểm tra tham số và kết quả. Tương tự, `new ArrayList<>()` có thể suy ra đối số kiểu nhờ ngữ cảnh:

```java
java.util.List<String> names = new java.util.ArrayList<>();
```

Khi giải thích kiểu một biểu thức có generics, lambda, method reference hoặc biểu thức điều kiện, **phải xem cả vị trí sử dụng và kỳ vọng kiểu của ngữ cảnh**.

## 4. `var` chỉ suy luận kiểu khai báo, không tạo kiểu động

Từ Java 10, `var` có thể dùng ở một số vị trí khai báo biến cục bộ với giá trị khởi tạo. `var` **không phải tên của một kiểu runtime** và không khiến biến đổi kiểu tùy theo giá trị được gán về sau.

```java
var value = Integer.valueOf(12);
// Kiểu suy ra của value là Integer.
// value = Double.valueOf(3.5); // Lỗi biên dịch: Double không phải Integer.

var number = (Number) Integer.valueOf(12);
number = Double.valueOf(3.5);    // Hợp lệ: number có kiểu tĩnh Number.
```

Điểm cần phân biệt:

- Với `var value = Integer.valueOf(12)`, kiểu của biến được **suy ra là `Integer`**; không phải kiểu “tự đổi” sang `Double`.
- Với `var number = (Number) Integer.valueOf(12)`, kiểu của **biểu thức ép kiểu** là `Number`, nên kiểu suy ra của biến cũng là `Number`. Đối tượng lúc khởi tạo vẫn là `Integer`.
- `var unknown = null;` không hợp lệ vì trình biên dịch không thể suy ra một kiểu khai báo thích hợp chỉ từ literal `null`.

Đây là khác biệt quan trọng khi công cụ phân tích tĩnh hiển thị “kiểu của biến”: kiểu được suy luận vẫn thuộc **hệ kiểu tĩnh của Java**.

## 5. Overloading chọn theo kiểu tĩnh; overriding chạy theo đối tượng

Hai cơ chế thường bị trộn lẫn khi phân tích lời gọi phương thức.

```java
class Animal {
    String sound() {
        return "Animal sound";
    }
}

class Dog extends Animal {
    @Override
    String sound() {
        return "Woof";
    }
}

class DispatchDemo {
    static String describe(Animal animal) {
        return "Animal overload";
    }

    static String describe(Dog dog) {
        return "Dog overload";
    }

    public static void main(String[] args) {
        Animal pet = new Dog();
        System.out.println(pet.sound());      // Woof
        System.out.println(describe(pet));     // Animal overload
        System.out.println(describe(new Dog())); // Dog overload
    }
}
```

Trong `pet.sound()`, trình biên dịch xác nhận phương thức `sound()` khả dụng với kiểu tĩnh `Animal`. Khi chạy, vì đối tượng là `Dog` nên phương thức ghi đè của `Dog` được gọi.

Trong `describe(pet)`, **lựa chọn giữa các overload** dựa trên kiểu tĩnh của đối số `pet` là `Animal`. Không thể chọn overload `describe(Dog)` chỉ vì đối tượng đang được tham chiếu là `Dog`. Với `describe(new Dog())`, biểu thức đối số có kiểu tĩnh `Dog` nên overload chuyên biệt được chọn.

| Cơ chế | Thời điểm quyết định điều chính | Thông tin kiểu then chốt |
|---|---|---|
| **Overloading**: nhiều phương thức cùng tên, khác tham số | Khi biên dịch, lúc phân giải lời gọi | Kiểu tĩnh của đối số, phạm vi, tính áp dụng, generic... |
| **Overriding**: lớp con triển khai lại phương thức thể hiện | Lúc chạy, với lời gọi thể hiện có điều phối động | Lớp thực tế của đối tượng nhận lời gọi |

Ngoại lệ cần nhớ: phương thức `static` không bị ghi đè theo cơ chế điều phối động như instance method; `private` cũng không tham gia overriding theo cách đó. Đừng áp dụng quy tắc “đối tượng runtime luôn chọn mọi phương thức” cho tất cả lời gọi.

### Hệ quả cho phân tích tĩnh

Nếu một quy tắc muốn biết `pet.sound()` có thể gọi những hiện thực nào, nó phải kết hợp:

1. Kiểu tĩnh `Animal` và danh sách phương thức có thể truy cập.
2. Cây kế thừa và những lớp triển khai phương thức tương ứng.
3. Thông tin về đối tượng nào có thể đến vị trí đó (*points-to analysis*, phân tích luồng dữ liệu, luồng điều khiển).

Phân tích thiếu thông tin điểm đến của tham chiếu thường phải xem xét **nhiều lớp runtime khả dĩ** để tránh bỏ sót đường đi gây lỗi.

## 6. Ép kiểu và `instanceof`: khi biết ít hơn điều mình cần

Ép kiểu tham chiếu cho phép lập trình viên yêu cầu xem một giá trị dưới kiểu cụ thể hơn:

```java
Object raw = "Hello";
String text = (String) raw;
System.out.println(text.length()); // 5
```

- Kiểu khai báo của `raw`: `Object`.
- Kiểu tĩnh của biểu thức `(String) raw`: `String`.
- Lớp runtime của đối tượng được tham chiếu: `String`.

Nếu giá trị không tương thích với phép ép kiểu xuống (*downcast*), Java kiểm tra khi chạy và có thể ném `ClassCastException`:

```java
Object raw = Integer.valueOf(9);
String text = (String) raw; // Biên dịch được, lỗi ClassCastException khi chạy.
```

Điều kiện đủ để **một phép ép kiểu được biên dịch chấp nhận** không luôn đảm bảo phép ép kiểu thành công trên mọi giá trị runtime.

Một cách an toàn hơn khi kiểu đối tượng không được bảo đảm:

```java
static int lengthIfString(Object raw) {
    if (raw instanceof String text) {
        return text.length();
    }
    return 0;
}
```

Trong nhánh đúng, pattern variable `text` có kiểu tĩnh `String`, đồng thời việc kiểm tra đã loại trừ `null` và các đối tượng không phải `String`. Phương thức vẫn cần hợp đồng rõ ràng về trường hợp đầu vào không phải chuỗi: “trả 0” chỉ là một lựa chọn nghiệp vụ.

Đặc biệt, **ép kiểu `null` sang kiểu tham chiếu không tự ném `ClassCastException`**:

```java
Object raw = null;
String text = (String) raw; // Hợp lệ; text vẫn là null.
// text.length();           // Sẽ ném NullPointerException.
```

Phân tích tĩnh tốt phải phân biệt **nguy cơ sai lớp của đối tượng** và **nguy cơ tham chiếu `null`** vì hai điều kiện và hai loại ngoại lệ khác nhau.

## 7. `null` không có lớp đối tượng khi chạy

```java
String name = null;
Object thing = null;
```

Ở đây, `name` có kiểu khai báo `String`; khi dùng `name` làm biểu thức, kiểu tĩnh của nó là `String`. Tương tự, biểu thức `thing` có kiểu tĩnh `Object`. Nhưng **không có đối tượng nào được tham chiếu**, vì thế hỏi “lớp runtime của đối tượng `name` là gì?” không có câu trả lời.

Trong Java, literal `null` có **null type** theo đặc tả ngôn ngữ và có thể chuyển đổi sang các kiểu tham chiếu phù hợp. Nó không phải một instance của `Object` hay `String`:

```java
String name = null;
System.out.println(name instanceof String); // false
// name.getClass(); // Ném NullPointerException.
```

`obj.getClass()` chỉ trả về đối tượng `Class<?>` mô tả **lớp runtime chính xác** khi `obj` khác `null`. Với `null`, lời gọi không thể thực hiện.

Kiểu tĩnh cho biết **có thể gọi phương thức nào nếu có một đối tượng hợp lệ**, còn phân tích khả năng `null` (*nullness analysis*) xem có đường đi nào khiến tham chiếu không có đối tượng. Vì vậy type checking thành công không đồng nghĩa chương trình không có `NullPointerException`.

### Phân tích luồng điều khiển bổ sung kiến thức kiểu

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Trình biên dịch biết `input` có kiểu tĩnh `String` ở cả hai nhánh. Một bộ phân tích luồng dữ liệu có thể biết thêm:

- Trong nhánh `input == null`: giá trị là `null`.
- Sau khi nhánh ấy đã trả về: `input` không bằng `null` trên đường đi còn lại.

Đây là **thông tin giá trị được tinh chỉnh theo đường đi**, khác với việc thay đổi kiểu khai báo. Diễn giải trừu tượng có thể mô hình hóa khả năng `null` thành trạng thái như `NULL`, `NON_NULL`, `MAYBE_NULL` để quyết định có đưa ra cảnh báo hay không.

## 8. Kiểu nguyên thủy và boxing: không phải giá trị nào cũng là đối tượng

Java phân biệt **kiểu nguyên thủy** như `int`, `long`, `double`, `boolean` với **kiểu tham chiếu** như `Integer`, `String` và mảng.

```java
int count = 12;
Integer boxed = count;
Number number = boxed;
```

| Biểu thức/biến | Kiểu tĩnh | Có đối tượng Java được tham chiếu? |
|---|---|---|
| `count` | `int` | Không; đây là giá trị nguyên thủy. |
| `boxed` | `Integer` | Có trong ví dụ; `Integer` là wrapper object. |
| `number` | `Number` | Có; cùng tham chiếu tới đối tượng `Integer`. |

Trong `Integer boxed = count`, Java thực hiện **boxing conversion** từ `int` sang `Integer`. Với `Number number = boxed`, phép gán kiểu tham chiếu không tự tạo thêm đối tượng `Number`.

Khi **unboxing** một wrapper bằng `null`, mã có thể ném `NullPointerException`:

```java
Integer optionalCount = null;
// int total = optionalCount + 1; // Unboxing null, ném NullPointerException.
```

Trình biên dịch cho phép biểu thức cộng về mặt kiểu vì `Integer` có thể unbox sang `int`; lỗi xảy ra do **giá trị runtime là `null`**. Công cụ phân tích tĩnh cần theo dõi nullness và các phép chuyển đổi ngầm định, không chỉ tìm lời gọi phương thức hiện rõ trong mã.

## 9. Generic: kiểu tĩnh phong phú hơn thông tin runtime

Generic cho phép biểu đạt ràng buộc kiểu khi biên dịch:

```java
import java.util.ArrayList;
import java.util.List;

class GenericsDemo {
    static void demo() {
        List<String> names = new ArrayList<>();
        names.add("Lan");
        String first = names.get(0);
        // names.add(Integer.valueOf(1)); // Lỗi biên dịch.
    }
}
```

Trong lời gọi `names.get(0)`, kiểu tĩnh của biểu thức là `String` do tham số kiểu của `List<String>`. Nhưng phần lớn thông tin tham số kiểu của generic Java được xử lý qua **type erasure** khi biên dịch. Đối tượng runtime có lớp cụ thể là `ArrayList`, và không có một lớp `ArrayList<String>` riêng khác lớp `ArrayList<Integer>`:

```java
System.out.println(
    new java.util.ArrayList<String>().getClass()
        == new java.util.ArrayList<Integer>().getClass()
); // true
```

**Không kết luận rằng runtime có thể kiểm tra trực tiếp mọi đối số kiểu generic** chỉ từ `getClass()`. Các thuộc tính/chữ ký có thể giữ lại metadata generic phục vụ công cụ hoặc reflection, nhưng đó không đồng nghĩa đối tượng `ArrayList` nhớ tham số `String` cho từng phần tử khi chạy.

### Kiểu generic không hiệp biến như mảng

```java
List<String> texts = new ArrayList<>();
// List<Object> objects = texts; // Lỗi biên dịch.

List<? extends Object> readable = texts; // Hợp lệ để đọc như Object.
Object item = readable.get(0);
// readable.add(new Object()); // Không hợp lệ với kiểu wildcard này.
```

Ngay cả khi `String` là con của `Object`, `List<String>` **không phải** kiểu con của `List<Object>`. Quy tắc bất biến (*invariance*) này giúp tránh đưa một `Object` không phải `String` vào danh sách được hứa chứa chuỗi.

Ngược lại, **mảng Java có tính hiệp biến** (*array covariance*) và thực hiện kiểm tra kiểu phần tử lúc chạy:

```java
Object[] values = new String[2]; // Hợp lệ ở thời điểm biên dịch.
values[0] = "ok";
// values[1] = Integer.valueOf(3); // Ném ArrayStoreException khi chạy.
```

Kiểu khai báo của `values` là `Object[]`, biểu thức `values[1]` được kiểm tra theo kiểu thành phần tĩnh `Object`, nhưng đối tượng mảng runtime là `String[]`. Runtime kiểm tra kiểu mảng thực tế trước khi lưu tham chiếu.

Điểm này rất có ích khi phân loại cảnh báo: một phép lưu vào mảng có thể **hợp lệ về kiểu tĩnh** mà vẫn gây `ArrayStoreException` trên một đường chạy.

### Raw type và unchecked warning

Trộn mã generic với *raw type* có thể làm suy yếu đảm bảo của trình biên dịch:

```java
import java.util.ArrayList;
import java.util.List;

class RawTypeExample {
    @SuppressWarnings({"rawtypes", "unchecked"})
    static void demo() {
        List<String> names = new ArrayList<>();
        List raw = names;          // Sử dụng raw type.
        raw.add(Integer.valueOf(9)); // Chèn phần tử không phải String.
        String first = names.get(0); // Có thể ném ClassCastException.
    }
}
```

`@SuppressWarnings` trong ví dụ **chỉ để minh họa đường đi runtime**; không phải cách sửa được khuyến nghị. Nếu một cảnh báo “unchecked operation” bị bỏ qua, điều đó không chứng minh mã an toàn; quy tắc generic bị phá có thể biến thành ngoại lệ ở một điểm đọc xa hơn.

## 10. Bytecode Java lưu được gì về kiểu?

Khi biên dịch, Java chuyển mã nguồn thành bytecode cùng các thông tin mô tả lớp và thành phần. Thông tin kiểu trong bytecode rất quan trọng đối với công cụ phân tích như SpotBugs và các bộ phân tích bytecode khác.

Ví dụ:

```java
Number number = Integer.valueOf(42);
int answer = number.intValue();
```

Ở mức khái niệm:

- Chữ ký phương thức `Integer.valueOf(int)` mô tả kiểu trả về `Integer`; lời gọi tĩnh tương ứng với thao tác như `invokestatic`.
- Lời gọi `number.intValue()` có kiểu nhận (*receiver type*) được kiểm tra từ `Number`; lời gọi instance có thể đi qua `invokevirtual`, trong khi hiện thực thực thi phụ thuộc đối tượng runtime.
- Bytecode có chỉ thị như `checkcast` cho kiểm tra một số phép ép kiểu tham chiếu, và `instanceof` cho kiểm tra tương thích kiểu khi chạy.
- Các phép toán số, truy cập trường, mô tả phương thức và cấu trúc lớp mang thông tin kiểu cần thiết cho bộ xác minh bytecode và cho công cụ phân tích.

**Không nên hiểu bytecode giữ nguyên toàn bộ kiểu nguồn, tên biến và tham số generic theo đúng dạng đã viết.** Java thường xóa đối số generic ở mô tả thực thi, trong khi thuộc tính như `Signature` có thể lưu thông tin bổ sung; thông tin biến cục bộ phục vụ gỡ lỗi cũng có thể không hiện diện. Một công cụ cần xét dữ liệu nào thực sự có trong tệp `.class`.

Phân tích mã nguồn thường có AST và khả năng kết nối tốt với mã đang sửa; phân tích bytecode có biểu diễn sau biên dịch và có thể kiểm tra thư viện đã biên dịch. Hai hướng này có điểm mạnh khác nhau, nhưng **đều phải phân biệt kiểu tĩnh của giá trị với các lớp runtime khả dĩ** khi phân tích hành vi.

## 11. Ví dụ tổng hợp: vì sao thông tin kiểu chưa đủ để khẳng định bug?

```java
class ValueReader {
    static String read(Object input) {
        return ((String) input).trim();
    }
}
```

Parser thấy đây là lời gọi `trim()` trên một biểu thức ép kiểu. Kiểm tra kiểu xác nhận `(String) input` là `String` nên `trim()` tồn tại. Mã biên dịch được.

Nhưng ở runtime:

| Đầu vào `input` | Diễn biến | Kết quả |
|---|---|---|
| `"  ok  "` | Ép kiểu `String` thành công, gọi `trim()` | `"ok"` |
| `Integer.valueOf(3)` | Đối tượng không phải `String` | `ClassCastException` |
| `null` | Ép kiểu sang `String` cho `null`, sau đó gọi `trim()` | `NullPointerException` |

Một công cụ phân tích tĩnh có thể cảnh báo *unsafe cast* hoặc *possible null dereference*. Để đánh giá đúng:

1. **Kiểu khai báo:** tham số `input` là `Object`, nên hệ kiểu cho phép nhiều lớp tham chiếu.
2. **Kiểu biểu thức:** sau ép kiểu, lời gọi `trim()` hợp lệ về cú pháp và kiểu tĩnh.
3. **Lớp runtime:** chỉ là `String` nếu hợp đồng đầu vào hoặc đường dữ liệu bảo đảm điều đó.
4. **Luồng dữ liệu:** xác định nguồn gọi và những giá trị có thể chảy tới `input`.
5. **Hợp đồng:** nếu phương thức bắt buộc nhận chuỗi, thiết kế API tốt hơn thường là khai báo `read(String input)` và quyết định rõ chính sách đối với `null`.

Một phiên bản thể hiện hợp đồng chặt chẽ hơn:

```java
import java.util.Objects;

class ValueReader {
    static String read(String input) {
        return Objects.requireNonNull(input, "input").trim();
    }
}
```

Việc thay `Object` bằng `String` ngăn đầu vào kiểu `Integer` ngay tại thời điểm biên dịch đối với mã gọi thông thường. `requireNonNull` biến điều kiện “không được `null`” thành một **tiền điều kiện tường minh**; nó vẫn ném `NullPointerException` theo thiết kế nếu bị vi phạm. Công cụ không nên mặc định coi mọi ngoại lệ do tiền điều kiện có chủ đích là lỗi trong thân hàm.

### Cảnh báo, false positive và độ chắc chắn của suy luận

Giả sử một bộ phân tích thấy:

```java
static int safeLength(Object input) {
    if (!(input instanceof String text)) {
        return 0;
    }
    return text.length();
}
```

Trong nhánh còn lại, `text` là biến pattern chỉ được tạo khi phép kiểm tra `instanceof String` thành công; vì vậy nó có kiểu `String` và không thể bằng `null`. Cảnh báo “có thể `ClassCastException` khi dùng `text`” ở đây không có cơ sở. Nếu công cụ phát cảnh báo đó do không hiểu pattern matching, đó là một **false positive đối với cảnh báo cụ thể**.

Ngược lại, không có cảnh báo không chứng minh mọi trường hợp runtime đều an toàn: công cụ có thể thiếu thông tin về lời gọi phản chiếu (*reflection*), alias, mô hình thư viện hoặc dữ liệu đầu vào.

## 12. Bài tập kiểm tra hiểu biết

Với mỗi trường hợp, hãy nêu **kiểu khai báo**, **kiểu tĩnh của biểu thức được hỏi** và **lớp runtime** nếu có. Giả sử mọi đoạn mã được đặt trong ngữ cảnh biên dịch hợp lệ trừ các dòng cố ý chú thích lỗi.

### Tình huống A: tham chiếu kiểu cha

```java
Number n = Double.valueOf(2.5);
```

Hỏi: kiểu của `n`; kiểu biểu thức `Double.valueOf(2.5)`; lớp runtime mà `n` đang trỏ tới.

### Tình huống B: thay đối tượng

```java
Object value = "a";
value = Long.valueOf(10L);
```

Hỏi: sau dòng hai, kiểu tĩnh của `value` và lớp runtime của đối tượng hiện tại.

### Tình huống C: phép chia

```java
double result = 5 / 2;
```

Hỏi: kiểu tĩnh của `5 / 2` và giá trị của `result`.

### Tình huống D: ép kiểu sau null

```java
Object input = null;
String s = (String) input;
```

Hỏi: phép ép kiểu có gây `ClassCastException` không? `s` có trỏ tới đối tượng runtime nào không?

### Tình huống E: danh sách generic

```java
java.util.List<String> items = new java.util.ArrayList<>();
String first = items.get(0);
```

Hỏi: kiểu tĩnh của `items.get(0)`, lớp runtime của chính đối tượng `items` và lỗi nào xảy ra nếu danh sách còn rỗng?

### Tình huống F: mảng hiệp biến

```java
Object[] values = new String[1];
values[0] = Integer.valueOf(2);
```

Hỏi: mã có qua kiểm tra kiểu tại biên dịch không và điều gì xảy ra khi chạy?

### Tình huống G: `var`

```java
var x = (Number) Integer.valueOf(5);
x = Double.valueOf(8.0);
```

Hỏi: kiểu suy ra của `x` có đổi sau phép gán thứ hai không? Lớp runtime ở hai thời điểm là gì?

### Đáp án có giải thích

| Trường hợp | Kết quả |
|---|---|
| **A** | Biến và biểu thức `n` có kiểu tĩnh `Number`; biểu thức khởi tạo có kiểu tĩnh `Double`; đối tượng runtime thuộc lớp `Double`. |
| **B** | Biến `value` vẫn có kiểu tĩnh `Object`; sau phép gán nó tham chiếu đối tượng `Long`. |
| **C** | `5 / 2` có kiểu `int` và cho giá trị `2`; khi gán cho `double` nhận `2.0`. |
| **D** | Ép kiểu `null` sang `String` hợp lệ, không ném `ClassCastException`; `s == null` và không có lớp đối tượng runtime. |
| **E** | `items.get(0)` có kiểu tĩnh `String`; đối tượng danh sách thuộc lớp `ArrayList`; lời gọi trên danh sách rỗng ném `IndexOutOfBoundsException` trước khi nhận được `first`. |
| **F** | Biên dịch hợp lệ nhờ `String[]` là kiểu con của `Object[]`; lưu `Integer` vào mảng thực tế `String[]` gây `ArrayStoreException` khi chạy. |
| **G** | `x` được suy ra kiểu tĩnh `Number` và giữ nguyên kiểu đó; ban đầu đối tượng thuộc lớp `Integer`, sau đó thuộc lớp `Double`. |

## 13. Checklist khi đọc cảnh báo liên quan đến kiểu

Khi thấy cảnh báo cast, lời gọi phương thức, boxing hoặc truy cập qua kiểu cha, hãy lần lượt hỏi:

1. **Thực thể được khai báo kiểu nào?** Phân biệt trường, tham số, biến cục bộ và kiểu suy ra từ `var`.
2. **Biểu thức đúng tại vị trí cảnh báo có kiểu tĩnh nào?** Xem chữ ký phương thức, phép toán, ép kiểu, generics và kiểu đích nếu cần.
3. **Những lớp đối tượng nào có thể thực sự đến đây?** Theo dõi gán, nhánh, factory, kế thừa, đường gọi và các nguồn không chắc chắn.
4. **Có đường đi mà giá trị bằng `null` không?** Không gán “lớp runtime” cho `null`.
5. **Phương thức được chọn tại biên dịch hay điều phối lúc chạy?** Phân biệt overloading với overriding.
6. **Có chuyển đổi ngầm định hoặc mất thông tin generic không?** Xem boxing/unboxing, numeric promotion, raw type, type erasure và mảng.
7. **Công cụ đang chứng minh điều gì?** Phân biệt rủi ro có thể xảy ra, lỗi đã có bằng chứng và false positive do mô hình kiểu/luồng dữ liệu thiếu chính xác.

**Ghi nhớ:** kiểu khai báo diễn tả **ràng buộc tĩnh của biến hoặc thành phần**, kiểu biểu thức diễn tả **kết quả kiểm tra kiểu ở vị trí sử dụng**, còn lớp runtime diễn tả **đối tượng thực sự được tham chiếu trong một lần chạy**. Một chương trình có thể hoàn toàn hợp lệ về hệ kiểu Java mà vẫn chứa lỗi về dữ liệu, luồng điều khiển hoặc bảo mật. Phân tích tĩnh có giá trị vì kết hợp các lớp thông tin ấy để phát hiện những đường đi nguy hiểm và giúp nhóm phát triển đánh giá cảnh báo bằng bằng chứng.
