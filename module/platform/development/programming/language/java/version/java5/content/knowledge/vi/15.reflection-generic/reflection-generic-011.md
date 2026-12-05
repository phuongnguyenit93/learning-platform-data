# Nhận diện phương thức bridge, synthetic và varargs

## 1. Vì sao reflection nhìn thấy các phương thức không giống mã nguồn?

Khi dùng Java Reflection, `Class.getDeclaredMethods()` có thể trả về nhiều phương thức hơn số phương thức lập trình viên trực tiếp viết trong lớp. Ví dụ, một lớp triển khai interface generic có thể xuất hiện cả phương thức nhận `String` lẫn một phương thức cùng tên nhận `Object`, dù mã nguồn chỉ khai báo một phương thức nhận `String`.

Trong một tình huống khác, phương thức khai báo `String... values` được reflection báo là có tham số kiểu `String[]`; vì vậy chỉ nhìn `getParameterTypes()` không thể phân biệt varargs với phương thức nhận mảng thông thường.

Từ Java 5, `java.lang.reflect.Method` cung cấp ba phép kiểm tra rất hữu ích:

| API | Câu hỏi được trả lời |
| --- | --- |
| `method.isBridge()` | Phương thức có được đánh dấu là **bridge method** để giữ tương thích lời gọi/ghi đè ở mức bytecode không? |
| `method.isSynthetic()` | Phương thức có được đánh dấu **synthetic** — không phải thành phần được khai báo tường minh như một phương thức thông thường trong mã nguồn — hay không? |
| `method.isVarArgs()` | Phương thức có khai báo tham số cuối theo kiểu **variable arity** (`...`) hay không? |

Ba đặc điểm này **không đồng nghĩa**:

- **Bridge** mô tả một vai trò đặc biệt, thường liên quan đến generic type erasure hoặc kiểu trả về hiệp biến.
- **Synthetic** mô tả nguồn gốc/đặc tính do trình biên dịch hoặc công cụ sinh mã đánh dấu.
- **Varargs** mô tả cách phương thức chấp nhận đối số ở mã nguồn, mặc dù tham số cuối biểu diễn bằng mảng ở runtime.

Bài học tập trung vào **nhận diện chính xác qua reflection và diễn giải kết quả**, thay vì phụ thuộc vào tên hoặc cấu trúc bytecode do một trình biên dịch cụ thể tạo ra.

## 2. Kiến thức nền: type erasure và hợp đồng ghi đè

Java 5 giới thiệu generics với cơ chế **type erasure**: tham số kiểu như `T` thường được thay bằng kiểu giới hạn của nó khi biên dịch, hoặc `Object` nếu không có giới hạn cụ thể. Trong khi đó, mã nguồn vẫn có thể khai báo một triển khai chuyên biệt theo kiểu `String`.

Xét chương trình:

```java
interface Converter<T> {
    T convert(T input);
}

class StringConverter implements Converter<String> {
    @Override
    public String convert(String input) {
        return input.trim();
    }
}
```

Ở mức mã nguồn:

- `Converter<T>.convert(T)` là hợp đồng generic.
- `StringConverter.convert(String)` là triển khai hợp lệ cho `Converter<String>`.
- Người gọi có thể dùng `Converter<String>` để giữ một `StringConverter` mà vẫn được kiểm tra kiểu khi biên dịch.

Sau erasure, mô tả phương thức trong interface gần tương đương với `Object convert(Object)`, còn phương thức chuyên biệt của lớp triển khai có tham số `String`. Nếu không có cơ chế bổ sung, lời gọi đã biên dịch theo chữ ký bị xóa của interface sẽ không khớp với phương thức chuyên biệt.

Để giữ đúng tính đa hình và hợp đồng ghi đè, trình biên dịch Java thường sinh một **bridge method** trong `StringConverter`.

Hình dung luồng gọi:

```text
Mã gọi:
    Converter<String> c = new StringConverter();
    c.convert("  ok  ");

Chữ ký đã bị xóa của interface:
    Object convert(Object)

Bridge do trình biên dịch tạo trong StringConverter:
    Object convert(Object)
        -> ép input thành String
        -> gọi String convert(String)

Phương thức do người viết:
    String convert(String)
        -> "ok"
```

Đây là **sơ đồ khái niệm**, không phải các khai báo cần chép thêm vào lớp. Không được tự viết `convert(Object)` cạnh `convert(String)` để mô phỏng bridge trong mã nguồn generic ở trên: việc tự viết có thể gây xung đột chữ ký sau erasure.

## 3. Nhận diện bridge method bằng `Method.isBridge()`

Ví dụ hoàn chỉnh sau có thể lưu trong tệp `BridgeDemo.java`. Nó không dựa vào thứ tự các phương thức do reflection trả về.

```java
import java.lang.reflect.Method;
import java.util.Arrays;

interface Processor<T> {
    T process(T input);
}

final class TextProcessor implements Processor<String> {
    @Override
    public String process(String input) {
        return input.strip();
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        for (Method method : TextProcessor.class.getDeclaredMethods()) {
            if (!method.getName().equals("process")) {
                continue;
            }

            System.out.println(
                    method.getName()
                    + " " + Arrays.toString(method.getParameterTypes())
                    + " -> " + method.getReturnType().getSimpleName()
                    + " | bridge=" + method.isBridge()
                    + " | synthetic=" + method.isSynthetic()
                    + " | varargs=" + method.isVarArgs()
            );
        }

        Processor<String> processor = new TextProcessor();
        System.out.println(processor.process("  ready  ")); // ready
    }
}
```

**Yêu cầu phiên bản:** `String.strip()` được bổ sung ở Java 11. Nếu muốn chạy trên Java 8, thay `input.strip()` bằng `input.trim()`; cơ chế bridge được minh họa không thay đổi.

Với `javac` thông dụng, chương trình thường in hai dòng về phương thức `process`, tương tự:

```text
process [class java.lang.String] -> String | bridge=false | synthetic=false | varargs=false
process [class java.lang.Object] -> Object | bridge=true | synthetic=true | varargs=false
ready
```

Thứ tự hai dòng đầu **không được cam kết**. Những điều cần quan sát:

1. Phương thức nhận `String` là phương thức được khai báo trong `TextProcessor`.
2. Phương thức nhận `Object` được đánh dấu `bridge=true` trong bản biên dịch điển hình, phục vụ việc thực thi hợp đồng sau erasure.
3. Bridge thường được đánh dấu `synthetic=true` bởi `javac`, nhưng **không nên định nghĩa bridge và synthetic là cùng một khái niệm**.
4. Các phương thức này không phải varargs vì không khai báo tham số cuối bằng `...`.

Bản thân `isBridge()` kiểm tra cờ bridge của phương thức trong thông tin runtime; không cần phỏng đoán chỉ dựa vào tên, số lượng tham số hoặc kiểu `Object`.

### 3.1. Vì sao `getDeclaredMethods()` thấy bridge?

`getDeclaredMethods()` trả về những phương thức được khai báo trong kiểu theo metadata runtime, bao gồm các phương thức compiler-generated được biểu diễn như phương thức của kiểu. Vì vậy, bridge có thể xuất hiện trong kết quả dù mã nguồn không viết nó.

Khi duyệt `getMethods()`, ta có thể thấy cả phương thức `public` từ kiểu hiện tại lẫn phương thức được kế thừa phù hợp. Hai API có phạm vi tra cứu khác nhau; lựa chọn API phải căn cứ vào mục tiêu của trình quét.

## 4. Bridge cũng có thể xuất hiện do kiểu trả về hiệp biến

Generic erasure không phải tình huống duy nhất tạo bridge. Java còn cho phép phương thức override trả về **kiểu con** của kiểu trả về trong lớp cha (*covariant return type*).

```java
class ValueSource {
    public Number value() {
        return 1;
    }
}

class IntegerSource extends ValueSource {
    @Override
    public Integer value() {
        return 2;
    }
}
```

Trong mã nguồn, `IntegerSource.value()` override hợp lệ `ValueSource.value()`. Nhưng ở mức JVM, descriptor của phương thức bao gồm cả **kiểu trả về**. Trình biên dịch Java thông thường có thể tạo một bridge cho chữ ký trả về `Number` để bảo toàn khả năng tương thích gọi phương thức.

Kiểm tra:

```java
for (java.lang.reflect.Method method :
        IntegerSource.class.getDeclaredMethods()) {
    if (method.getName().equals("value")) {
        System.out.println(
                method.getReturnType().getSimpleName()
                + " | bridge=" + method.isBridge()
        );
    }
}
```

Ở bản biên dịch `javac` thường gặp, ta có thể thấy một phương thức `value` trả `Integer` với `bridge=false` và một phương thức cầu nối trả `Number` với `bridge=true`.

**Kết luận:** không thể suy ra rằng “cứ `bridge=true` thì mã nguồn chắc chắn có generic”. Khi đọc kết quả reflection, hãy xem cả quan hệ kế thừa, kiểu trả về và chữ ký đã bị erasure.

## 5. `isSynthetic()`: phương thức do công cụ sinh mã đánh dấu

`Method.isSynthetic()` trả `true` nếu phương thức có **cờ synthetic** trong metadata runtime. Cờ này được sử dụng cho các thành phần không tương ứng với khai báo thông thường mà công cụ biên dịch hoặc tạo bytecode cần bổ sung.

Những trường hợp thường gặp:

- **Bridge method** do `javac` sinh để duy trì tính đa hình; trong các bản biên dịch điển hình, bridge đồng thời synthetic.
- Một số **phương thức trợ giúp** do trình biên dịch tạo để triển khai cú pháp Java, tùy phiên bản trình biên dịch và lựa chọn biên dịch.
- Phương thức bổ sung do công cụ **tạo/sửa bytecode** đánh dấu là synthetic.

Tuy nhiên, không có quy tắc rằng **mọi thành phần trình biên dịch sinh ra đều phải có `isSynthetic() == true`**. Ví dụ, các phương thức tiện ích được ngôn ngữ quy định cho enum như `values()` và `valueOf(String)` không nên được nhận diện bằng cách suy đoán tên hoặc mặc định coi là synthetic.

### 5.1. Không dựa vào tên phương thức để nhận diện synthetic

Ở một số cách biên dịch lambda, công cụ có thể sinh phương thức trợ giúp có tên dạng `lambda$...` và đánh dấu synthetic. Nhưng **tên, số lượng và cách tạo những phương thức trợ giúp là chi tiết triển khai**, có thể thay đổi theo JDK và compiler.

Vì vậy, trong một trình quét:

```java
for (Method method : SomeClass.class.getDeclaredMethods()) {
    if (method.isSynthetic()) {
        System.out.println("Synthetic: " + method.getName());
    }
}
```

đây là cách kiểm tra có ý nghĩa hơn việc chỉ tìm tên bắt đầu bằng `lambda$` hoặc một tiền tố đặc biệt.

Cần phân biệt thêm:

- `isBridge() == true`: phương thức mang cờ bridge, nên xem xét quan hệ với chữ ký override.
- `isSynthetic() == true`: phương thức mang cờ synthetic, **chưa chắc** là bridge.
- `isBridge() == false` **không khẳng định** phương thức do lập trình viên viết, cũng không khẳng định `isSynthetic() == false`.

Ba cờ phản ánh thông tin về metadata, không phải một đánh giá về tính an toàn hay ý nghĩa nghiệp vụ của phương thức.

## 6. `isVarArgs()`: phân biệt varargs với mảng thông thường

Từ Java 5, cú pháp `T... args` cho phép gọi một phương thức bằng số lượng đối số cùng kiểu thay đổi. Tuy nhiên, kiểu tham số trong bytecode và qua `getParameterTypes()` vẫn là **mảng `T[]`**.

Hai phương thức dưới đây khác tên để không trùng chữ ký:

```java
class Messages {
    public static void send(String prefix, String... values) {
        System.out.println(prefix + ": " + values.length);
    }

    public static void sendArray(String prefix, String[] values) {
        System.out.println(prefix + ": " + values.length);
    }
}
```

Tại runtime:

```java
import java.lang.reflect.Method;
import java.util.Arrays;

public class VarargsFlagsDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        Method variable = Messages.class.getDeclaredMethod(
                "send", String.class, String[].class
        );
        Method arrayOnly = Messages.class.getDeclaredMethod(
                "sendArray", String.class, String[].class
        );

        System.out.println(Arrays.toString(variable.getParameterTypes()));
        // [class java.lang.String, class [Ljava.lang.String;]

        System.out.println(variable.isVarArgs());  // true
        System.out.println(arrayOnly.isVarArgs()); // false
    }
}
```

Ví dụ trên sử dụng lớp `Messages` được khai báo ngay trước đó. Không thể phân biệt hai chữ ký chỉ bằng `getParameterTypes()`, bởi vì cùng nhận `String` và `String[]`. **`isVarArgs()` là phép kiểm tra đúng để hỏi phương thức có được khai báo theo dạng biến độ dài hay không.**

Với `getDeclaredMethod`, phải truyền **lớp mảng `String[].class`** cho tham số varargs; không truyền `String.class` thay thế.

### 6.1. Varargs không có nghĩa là phương thức synthetic

Với `javac` thông thường, một phương thức do lập trình viên viết như `send(String, String...)` có:

```text
bridge=false
synthetic=false
varargs=true
```

Varargs là một đặc điểm của chữ ký, không phải một phương thức tự động sinh ra. Phương thức compiler-generated có thể mang các cờ khác tùy công cụ, nên không áp dụng quy tắc “`varargs` thì luôn `synthetic`”.

### 6.2. Constructor và tham số varargs

`Constructor` cũng có thể có tham số varargs:

```java
class TaskGroup {
    TaskGroup(String... names) {
    }
}

java.lang.reflect.Constructor<TaskGroup> constructor =
        TaskGroup.class.getDeclaredConstructor(String[].class);

System.out.println(constructor.isVarArgs()); // true
```

API `Executable.isVarArgs()` là phép kiểm tra dùng chung cho `Method` và `Constructor`. Nếu sử dụng `Parameter` (Java 8+), `Parameter.isVarArgs()` cũng giúp nhận diện **tham số varargs cuối cùng**.

## 7. Phân biệt hai lớp varargs khi gọi bằng reflection

Một điểm dễ gây lỗi là `Method.invoke` **cũng có cú pháp varargs**:

```java
Object invoke(Object target, Object... args)
```

Tuy nhiên, `Method.invoke` không tự biến một dãy đối số bất kỳ thành mảng varargs của **phương thức đích** giống như lời gọi trực tiếp ở mã nguồn. Ta cần chuẩn bị danh sách đối số reflection đúng với **số lượng tham số khai báo** của phương thức đích.

Giả sử:

```java
public static String join(String prefix, String... parts) {
    return prefix + String.join(",", parts);
}
```

Trong Java, gọi trực tiếp:

```java
join("tags=", "A", "B"); // "tags=A,B"
```

Khi sử dụng reflection, đối số thứ hai của phương thức `join` phải là **một mảng `String[]`**:

```java
import java.lang.reflect.Method;

Method joinMethod = MyFormatter.class.getDeclaredMethod(
        "join", String.class, String[].class
);

// Hai tham số mà phương thức đích yêu cầu:
//   1. String prefix
//   2. String[] parts
Object[] arguments = {
        "tags=",
        new String[] {"A", "B"}
};

String output = (String) joinMethod.invoke(null, arguments);
System.out.println(output); // tags=A,B
```

Đoạn reflection này giả định phương thức `join` ở trên được đặt trong lớp `MyFormatter` và là `public static`. Có thể dùng `joinMethod.invoke(null, "tags=", new String[] {"A", "B"})` vì đúng hai tham số, nhưng dùng `Object[] arguments` làm cấu trúc tường minh hơn khi xây trình gọi động.

**Không** viết `joinMethod.invoke(null, "tags=", "A", "B")` và mong `Method.invoke` tự gom `"A"`, `"B"` thành `String[]`. Lời gọi đó truyền **ba tham số** cho một phương thức chỉ khai báo **hai tham số**, và có thể ném `IllegalArgumentException` do số đối số không khớp.

### 7.1. Một tham số mảng và phép ép kiểu trong `Method.invoke`

Nếu phương thức đích có duy nhất một tham số `String...`:

```java
static void printAll(String... values) {
    System.out.println(values.length);
}
```

Có thể dùng:

```java
Method print = MyFormatter.class.getDeclaredMethod(
        "printAll", String[].class
);

print.invoke(null, (Object) new String[] {"A", "B"}); // 2
```

Ép `(Object)` làm cho mảng `String[]` được truyền như **một đối số** của lời gọi reflection, thay vì được mở thành mảng đối số của chính `Method.invoke`. Đây là cách đọc hiểu rất quan trọng khi debug lời gọi bằng reflection.

## 8. Ví dụ hoàn chỉnh: quan sát cả ba cờ trong một chương trình

Chương trình dưới đây độc lập, dùng cú pháp Java 5 và các API reflection vẫn hoạt động trong các JDK hiện đại. Lưu vào tệp `ReflectionFlagsDemo.java`.

```java
import java.lang.reflect.Method;
import java.util.Arrays;

interface Converter<T> {
    T convert(T value);
}

final class StringConverter implements Converter<String> {
    @Override
    public String convert(String value) {
        return value.trim();
    }
}

public class ReflectionFlagsDemo {
    public static String format(String prefix, String... values) {
        return prefix + String.join(",", values);
    }

    public static String formatArray(String prefix, String[] values) {
        return prefix + String.join(",", values);
    }

    private static void inspect(Class<?> type) {
        for (Method method : type.getDeclaredMethods()) {
            System.out.println(
                    method.getName()
                    + Arrays.toString(method.getParameterTypes())
                    + " -> " + method.getReturnType().getSimpleName()
                    + " | bridge=" + method.isBridge()
                    + ", synthetic=" + method.isSynthetic()
                    + ", varargs=" + method.isVarArgs()
            );
        }
    }

    public static void main(String[] args) throws Exception {
        inspect(StringConverter.class);
        inspect(ReflectionFlagsDemo.class);

        Method formatMethod = ReflectionFlagsDemo.class.getDeclaredMethod(
                "format", String.class, String[].class
        );
        Method arrayMethod = ReflectionFlagsDemo.class.getDeclaredMethod(
                "formatArray", String.class, String[].class
        );

        System.out.println("format varargs? " + formatMethod.isVarArgs());
        System.out.println("formatArray varargs? " + arrayMethod.isVarArgs());

        Object[] targetArguments = {
                "labels=",
                new String[] {"one", "two"}
        };
        System.out.println(formatMethod.invoke(null, targetArguments));
    }
}
```

Các kết quả **cần kiểm tra**, không phụ thuộc thứ tự duyệt:

- Trong `StringConverter`, `javac` thường tạo hai phương thức tên `convert`: phương thức nhận `String` thông thường và bridge nhận `Object` với `bridge=true`, `synthetic=true`.
- Trong `ReflectionFlagsDemo`, `format` có `varargs=true`; `formatArray` có `varargs=false` dù tham số cuối của cả hai có kiểu `String[]`.
- Lời gọi reflection của `format` in `labels=one,two`.
- `inspect(ReflectionFlagsDemo.class)` cũng liệt kê cả `main` và `inspect`, bởi vì đó là các phương thức khai báo trong lớp. **Không suy đoán toàn bộ output chính xác hoặc thứ tự phương thức từ mã nguồn.**

**Lưu ý phiên bản:** `String.join` có từ Java 8; đây là API hiện đại còn phù hợp. Thay phần nối chuỗi bằng `StringBuilder` nếu cần biên dịch riêng trên Java 5; các cờ reflection vẫn hoạt động như nhau.

## 9. Thiết kế trình quét API: có nên loại bridge và synthetic?

Một framework có thể duyệt reflection để tự động đăng ký handler, ánh xạ phương thức hoặc đọc annotation. Nếu quét mọi `Method` mà không xét bridge, công cụ có thể **xử lý cùng một hành vi hai lần** ở lớp generic chuyên biệt.

Một điểm khởi đầu cho trình quét **chỉ quan tâm đến những phương thức do lập trình viên khai báo**:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.List;

public final class DeclaredApiScanner {
    public static List<Method> publicDeclaredApi(Class<?> type) {
        List<Method> methods = new ArrayList<>();

        for (Method method : type.getDeclaredMethods()) {
            if (method.isBridge() || method.isSynthetic()) {
                continue;
            }
            if (!Modifier.isPublic(method.getModifiers())) {
                continue;
            }
            methods.add(method);
        }
        return methods;
    }
}
```

**Giới hạn của ví dụ:** đây chỉ là **bộ lọc theo chính sách đã chọn**, không phải quy tắc đúng cho mọi framework.

- Nếu ứng dụng muốn mô tả các phương thức người dùng trực tiếp khai báo, loại bridge/synthetic có thể giúp tránh bản ghi trùng.
- Nếu công cụ phân tích **tương thích nhị phân**, đường dispatch, bytecode hoặc các thành phần được sinh có chủ đích, **không nên loại chúng**: bridge và synthetic có thể mang ý nghĩa thực thi.
- Nếu framework xử lý **annotation** và kế thừa generic, có thể cần quy tắc bổ sung để xác định phương thức nguồn tương ứng, xét override và annotation trên interface/lớp cha. Chỉ bỏ bridge một cách máy móc có thể làm mất thông tin mà framework cần.
- Nếu framework dùng proxy, bytecode enhancement hoặc code generation, phương thức synthetic có thể là một phần hợp đồng của công cụ đó, và cần đánh giá theo tài liệu của công cụ.

Một scanner cần xử lý phương thức được kế thừa có thể phải bắt đầu từ `getMethods()` hoặc tự duyệt hệ phân cấp kiểu; `getDeclaredMethods()` chỉ xét thành viên khai báo trong kiểu được truyền.

### 9.1. Lọc trùng nhưng vẫn giữ đúng ngữ nghĩa

Không nên định danh mọi phương thức bằng **tên đơn thuần**. Java cho phép overload, ví dụ `process(String)` và `process(int)` là hai phương thức khác nhau.

Khi phải xây bảng ánh xạ, cần xem ít nhất **tên và danh sách kiểu tham số**; tùy mục tiêu bytecode còn phải chú ý **kiểu trả về** vì bridge liên quan đến covariant return có thể khác nhau ở kiểu trả về trong descriptor JVM.

Với xử lý annotation, ngoài tên và kiểu tham số, cần hiểu annotation được khai báo trên phương thức nào, có kế thừa hay không và có liên quan đến bridge nào. Không tự suy ra cấu trúc generic chỉ từ việc `isBridge()` là `true`.

## 10. Kết hợp với generic reflection: đọc chữ ký đúng mức

Bridge method và phương thức do người viết có thể báo các kiểu tham số và kiểu trả về khác nhau. `getParameterTypes()` và `getReturnType()` biểu diễn các **kiểu runtime sau erasure**; để xem thông tin khai báo generic còn lưu, cần các phương thức khác:

| API | Dữ liệu |
| --- | --- |
| `getParameterTypes()` | `Class<?>[]` của các tham số sau erasure |
| `getGenericParameterTypes()` | `Type[]` có thể chứa `TypeVariable`, `ParameterizedType` và kiểu khác |
| `getReturnType()` | `Class<?>` của kiểu trả về sau erasure |
| `getGenericReturnType()` | `Type` mô tả kiểu trả về như đã khai báo nếu metadata tồn tại |
| `isBridge()` | Phương thức mang cờ bridge hay không |
| `isSynthetic()` | Phương thức mang cờ synthetic hay không |
| `isVarArgs()` | Phương thức mang cờ varargs hay không |

Ví dụ, với interface `Converter<T>` ở đầu bài:

```java
Method interfaceMethod =
        Converter.class.getDeclaredMethod("convert", Object.class);

System.out.println(interfaceMethod.getParameterTypes()[0]);
// class java.lang.Object

System.out.println(interfaceMethod.getGenericParameterTypes()[0]);
// T (tham số kiểu được khai báo trong interface)
```

Dù kiểu tham số ở runtime bị xóa về `Object`, metadata của **khai báo interface** vẫn có thể mô tả `T`. Ngược lại, không nên mong mọi bridge do trình biên dịch tạo chứa đầy đủ generic signature gốc để có thể suy diễn tất cả tham số generic.

**Type erasure không đồng nghĩa mọi thông tin generic biến mất hoàn toàn.** Dữ liệu generic ở khai báo có thể còn trong class file, nhưng không có class token runtime riêng cho `List<String>` so với `List<Integer>`. Reflection phải được hiểu theo ranh giới đó.

## 11. Giới hạn kỹ thuật và lưu ý sử dụng trong Java hiện đại

### 11.1. Compiler và bytecode có thể khác nhau

Tên phương thức, số phương thức được sinh, vị trí annotation và cờ synthetic/bridge có thể khác theo **trình biên dịch, cách sinh mã và công cụ xử lý bytecode**. Ví dụ minh họa bridge dựa trên hành vi phổ biến của `javac`, không phải lời hứa rằng mọi compiler đều sinh danh sách `Method` theo cùng thứ tự và cùng số lượng.

Khi làm công cụ introspection hoặc kiểm thử tương thích, nên **kiểm tra cờ bằng API reflection** và dựa vào hợp đồng mong muốn thay vì hard-code rằng một lớp luôn có đúng hai phương thức cùng tên.

### 11.2. Annotation trên bridge không nhất thiết giống annotation trên phương thức nguồn

Một số compiler hoặc framework có thể sao chép, bổ sung hoặc diễn giải annotation khác nhau giữa bridge và phương thức gốc. Vì vậy, khi ứng dụng phụ thuộc annotation trên method generic, cần xác định rõ **phương thức khai báo trong nguồn nào là điểm mang metadata** và chính sách tìm kiếm trong cây kế thừa.

Đừng kết luận rằng một bridge có hoặc không có annotation chỉ bằng suy đoán từ `isBridge()`; hãy đọc annotation thực tế trên `Method` tương ứng, rồi áp dụng hợp đồng framework.

### 11.3. Reflection không tự bỏ qua quyền truy cập

`getDeclaredMethods()` có thể liệt kê cả phương thức `private`, nhưng việc gọi qua `Method.invoke` chịu kiểm tra truy cập. Với Java module system, thao tác mở quyền truy cập sâu qua `setAccessible(true)` còn có thể bị giới hạn bởi ranh giới module.

Trong ứng dụng thông thường, ưu tiên API public, interface hoặc factory. Reflection nên được dùng có mục đích, và không dùng tên lớp/phương thức tùy ý từ dữ liệu không tin cậy để gọi mã mà thiếu kiểm tra quyền.

### 11.4. Không biến cờ thành quyết định bảo mật

`synthetic=true` không có nghĩa là phương thức nguy hiểm; `synthetic=false` cũng không chứng minh phương thức an toàn. Tương tự, `bridge=true` không xác nhận rằng một lời gọi có thể được phép với mọi đối tượng.

Kiểm soát quyền, xác thực dữ liệu và chính sách thực thi phải được thiết kế riêng, không dựa trên ba cờ reflection.

## 12. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đếm số `getDeclaredMethods()` để suy ra số phương thức viết trong mã | Bridge hoặc helper được sinh làm số đếm cao hơn dự kiến | Kiểm tra `isBridge()`, `isSynthetic()` và mục đích quét |
| Xem `isBridge()` và `isSynthetic()` là hai tên cho cùng một phép kiểm tra | Phân loại sai các phương thức synthetic không phải bridge | Đọc và hiểu riêng từng cờ |
| Tìm bridge bằng tên `convert` hoặc tham số `Object` | Phương thức người dùng cũng có thể có các đặc điểm đó | Dùng `Method.isBridge()` |
| Nghĩ `isSynthetic() == false` chắc chắn là phương thức do người dùng viết | Không phải mọi phần tử được sinh đều synthetic | Đánh giá theo mục đích và contract compiler/runtime |
| Gọi `getDeclaredMethod("send", String.class, String.class)` cho `send(String, String...)` | `NoSuchMethodException` | Tra cứu với tham số cuối là `String[].class` |
| Phát hiện varargs chỉ bằng cách thấy tham số cuối là mảng | Nhầm với phương thức nhận mảng thường | Dùng `Method.isVarArgs()` |
| Gọi `Method.invoke` với từng phần tử varargs của đích | Sai số lượng đối số reflection | Truyền **một mảng** cho tham số varargs của phương thức đích |
| Loại mọi bridge khi quét annotation hoặc phân tích bytecode | Có thể mất metadata hoặc thông tin đường dispatch cần thiết | Chọn chính sách scanner theo mục tiêu |
| Giả định `getDeclaredMethods()` có thứ tự ổn định | Output thay đổi giữa runtime/compiler | Sắp xếp rõ ràng khi cần thứ tự |
| Suy ra kiểu generic runtime từ một bridge | Erasure làm mất phân biệt nhiều tham số kiểu | Dùng `Type` và metadata khai báo khi có thể |

## 13. Bài tập thực hành

**Bài tập 1 — Quan sát bridge.** Tạo `interface Supplier<T> { T get(); }` và `class TextSupplier implements Supplier<String>` với `String get()`. Dùng `getDeclaredMethods()` in tên phương thức, kiểu trả về, `isBridge()` và `isSynthetic()`. Vì sao `javac` có thể tạo một phương thức bổ sung trả về `Object`?

**Bài tập 2 — Covariant return.** Tạo lớp cha có `Number value()` và lớp con override bằng `Integer value()`. So sánh các phương thức `value` được reflection trả về trong lớp con. Giải thích vì sao có thể xuất hiện bridge dù không có generic trong hai khai báo.

**Bài tập 3 — Phân biệt varargs và mảng.** Khai báo `void print(String... values)` và `void printArray(String[] values)`. Dùng `getDeclaredMethod`, `getParameterTypes()` và `isVarArgs()`. Chứng minh hai phương thức có cùng dạng tham số runtime nhưng cờ varargs khác nhau.

**Bài tập 4 — Gọi qua reflection.** Viết phương thức `join(String prefix, String... parts)`. Dùng `Method.invoke` và một `Object[]` chứa `prefix` cùng `String[]` để nhận kết quả. Thử truyền nhiều chuỗi rời rạc trực tiếp vào `invoke`; giải thích vì sao không tương đương lời gọi `join(prefix, "A", "B")`.

**Bài tập 5 — Scanner có chính sách.** Từ một lớp generic tạo bridge, viết hai chế độ quét: chế độ A in mọi `Method`, chế độ B chỉ in các phương thức `public` không bridge và không synthetic. Nêu một tình huống chế độ B có ích và một tình huống cần chế độ A.

## 14. Ghi nhớ

- `Method.isBridge()` xác định phương thức mang cờ **bridge**, thường được trình biên dịch sinh để duy trì tính đa hình khi generic bị erasure hoặc khi override có kiểu trả về hiệp biến.
- `Method.isSynthetic()` xác định phương thức được đánh dấu **synthetic**; bridge thường đồng thời synthetic trong `javac`, nhưng hai cờ có ý nghĩa khác nhau.
- `Method.isVarArgs()` cho biết phương thức khai báo tham số cuối bằng `...`; kiểu tham số runtime vẫn là **mảng**. Không dùng `getParameterTypes()` một mình để phân biệt varargs và mảng thường.
- `getDeclaredMethods()` có thể trả cả phương thức compiler-generated, không cam kết thứ tự; hãy thiết kế scanner theo mục tiêu thay vì lọc mù quáng.
- Khi gọi phương thức varargs bằng `Method.invoke`, cần **tự chuẩn bị mảng** tương ứng với tham số cuối của phương thức đích.
- Hiểu bridge cùng **type erasure**, chữ ký generic và quy tắc ghi đè; không dùng ba cờ reflection thay thế kiểm soát quyền hoặc xác thực dữ liệu.

