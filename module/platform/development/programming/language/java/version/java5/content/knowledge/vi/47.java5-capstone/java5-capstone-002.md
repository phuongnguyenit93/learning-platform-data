# Kiểm tra xóa kiểu và phương thức bridge bằng javap

## 1. Mục tiêu bài thực hành

**Type erasure (xóa kiểu)** là cơ chế triển khai generics của Java: trình biên dịch kiểm tra kiểu ở mức source, sau đó chuyển các kiểu tham số hóa thành biểu diễn phù hợp ở bytecode. Một số thông tin generic vẫn được lưu trong thuộc tính metadata `Signature`; tuy nhiên descriptor mà JVM dùng để liên kết phương thức không chứa trực tiếp các đối số kiểu như `<String>`.

**Bridge method (phương thức cầu nối)** là phương thức do trình biên dịch sinh ra để duy trì tính đa hình khi xóa kiểu hoặc kiểu trả về hiệp biến làm descriptor của phương thức ghi đè khác với phương thức cha.

Sau bài này, người học có thể:

- Viết một ví dụ Java 5 có generic superclass và subclass ghi đè phương thức.
- Dùng `javac`, `java` và `javap` để quan sát bytecode mà không cần thư viện ngoài.
- Phân biệt **descriptor** sau xóa kiểu với thuộc tính **Signature** chứa generic metadata.
- Tìm `ACC_BRIDGE`, `ACC_SYNTHETIC`, `checkcast` và lời gọi tới phương thức chuyên biệt.
- Kiểm tra bridge bằng Reflection: `Method.isBridge()` và `Method.isSynthetic()`.
- Giải thích vì sao một biến kiểu lớp cha vẫn gọi đúng implementation của lớp con.
- Biết các giới hạn của generics ở runtime và tránh phụ thuộc vào giả định sai về bridge.

Đây là bài thực hành tổng hợp thuộc module Java 5. Tất cả mã nguồn chạy chính dùng cú pháp có từ Java 5; các công cụ `javac` và `javap` vẫn áp dụng trên JDK hiện đại.

## 2. Điều kiện thực hành và quy ước

Cần có JDK với bộ công cụ `java`, `javac`, `javap`, một terminal và thư mục làm việc có quyền ghi. Có thể dùng JDK hiện đại để biên dịch mã nguồn sử dụng tính năng Java 5.

Kiểm tra công cụ:

~~~text
java -version
javac -version
javap -version
~~~

Phiên bản JDK hiển thị có thể khác giữa các máy. Output `javap -v` cũng có thể khác về thứ tự, chỉ số constant pool và vị trí dòng mã; các **descriptor**, flag và ý nghĩa bytecode quan trọng mới là điều cần đối chiếu.

Không nhất thiết phải dùng `--release 5`: nhiều trình biên dịch JDK mới không còn hỗ trợ target Java 5. Bài này yêu cầu *source tương thích về mặt ngôn ngữ*, không giả định bạn đang chạy một JVM Java 5 cũ.

## 3. Dự án nhỏ: một generic superclass

Tạo file `ErasureBridgeDemo.java` với nội dung đầy đủ dưới đây. Trong một file có một public class cùng tên file và hai class package-private để dễ kiểm tra bằng javap:

~~~java
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

class Converter<T> {
    public T convert(T value) {
        return value;
    }
}

final class StringConverter extends Converter<String> {
    @Override
    public String convert(String value) {
        return value.trim();
    }
}

public final class ErasureBridgeDemo {
    public static void main(String[] args) {
        Converter<String> converter = new StringConverter();
        System.out.println("result=" + converter.convert("  java  "));

        for (Method method : StringConverter.class.getDeclaredMethods()) {
            if ("convert".equals(method.getName())) {
                System.out.println(
                    "param=" + method.getParameterTypes()[0].getSimpleName()
                    + ", return=" + method.getReturnType().getSimpleName()
                    + ", bridge=" + method.isBridge()
                    + ", synthetic=" + method.isSynthetic());
            }
        }

        List<String> names = new ArrayList<String>();
        List<Integer> ages = new ArrayList<Integer>();
        System.out.println(
            "same runtime class=" + (names.getClass() == ages.getClass()));
    }
}
~~~

`@Override` hợp lệ ở đây ngay từ Java 5 vì `StringConverter.convert(String)` ghi đè phương thức của một **superclass** sau khi thay `T` bằng `String`. Không dùng các cú pháp mới như `var`, record, pattern matching hay switch expression.

## 4. Biên dịch, chạy và kiểm tra hành vi

Trong thư mục chứa source, tạo thư mục output rồi biên dịch:

~~~text
mkdir out
javac -Xlint:unchecked -d out ErasureBridgeDemo.java
java -cp out ErasureBridgeDemo
~~~

Kết quả minh họa:

~~~text
result=java
param=String, return=String, bridge=false, synthetic=false
param=Object, return=Object, bridge=true, synthetic=true
same runtime class=true
~~~

**Thứ tự hai dòng `param=...` không được bảo đảm**, vì `Class.getDeclaredMethods()` không có quy định trả phương thức theo thứ tự source.

Điểm đáng chú ý: source của `StringConverter` chỉ khai báo **một** `convert(String)`, nhưng Reflection thấy **hai** phương thức `convert`. Phương thức nhận `Object` là bridge mà compiler tự tạo. Đồng thời `ArrayList<String>` và `ArrayList<Integer>` cùng có runtime class `ArrayList`.

## 5. Type erasure: trình biên dịch thay thế kiểu nào?

Các quy tắc xóa kiểu cơ bản:

| Trong source Java | Kiểu/biểu diễn sau erasure |
| --- | --- |
| `T` không có bound | `Object` |
| `T extends Number` | `Number` |
| `T extends Number & Comparable<T>` | Bound đầu tiên `Number` |
| `List<String>` | Raw class/interface `List` |
| `List<? extends Number>` | Raw class/interface `List` |
| Generic method `<T> T echo(T v)` | Descriptor nhận và trả `Object`, nếu `T` không có bound |

Trình biên dịch còn chèn cast ở những vị trí cần để khôi phục ràng buộc kiểu ở phía sử dụng và có thể tạo bridge để giữ đúng quy tắc overriding.

Đây không phải việc JVM xóa mọi dấu vết generics khỏi classfile. Compiler có thể giữ generic declarations trong `Signature`; tuy nhiên hai `List<String>` và `List<Integer>` không trở thành hai runtime class riêng biệt.

## 6. Xem descriptor của generic superclass

Chạy:

~~~text
javap -classpath out -p -s Converter
~~~

Một phần output có dạng:

~~~text
class Converter<T> {
  Converter();
    descriptor: ()V

  public T convert(T);
    descriptor: (Ljava/lang/Object;)Ljava/lang/Object;
}
~~~

Cú pháp hiển thị `public T convert(T)` được javap dựng lại từ metadata generic, còn descriptor **thực tế** của method là:

~~~text
(Ljava/lang/Object;)Ljava/lang/Object;
~~~

Trong descriptor, `L...;` mô tả reference type; phần giữa ngoặc tròn là kiểu tham số và phần sau là kiểu trả về. Không có token `T` hay `String` trong descriptor của `Converter.convert`.

## 7. Xem Signature trong classfile

Chạy lệnh chi tiết:

~~~text
javap -classpath out -p -v Converter
~~~

Trong output, tìm method `convert`. Trích đoạn minh họa:

~~~text
public T convert(T);
  descriptor: (Ljava/lang/Object;)Ljava/lang/Object;
  flags: (0x0001) ACC_PUBLIC
  ...
  Signature: #...  // (TT;)TT;
~~~

Với class `Converter<T>`, metadata class cũng có dạng generic Signature tương ứng với `<T:Ljava/lang/Object;>Ljava/lang/Object;`. Con số đứng sau dấu `#` tùy constant pool của bản build.

- **Descriptor:** kiểu JVM dùng để nhận diện và liên kết method trong bytecode.
- **Signature:** metadata bổ sung cho trình biên dịch, công cụ và Generic Reflection API.
- **Source declaration:** cách người lập trình nhìn thấy `T convert(T)`.

Phân biệt ba lớp này giúp tránh kết luận rằng generic parameter `T` được JVM kiểm tra khi mọi lệnh gọi chạy.

## 8. Vì sao subclass cần bridge method?

Trong source, `StringConverter extends Converter<String>`, do đó method được ghi đè ở mức ngôn ngữ là `String convert(String)`.

Nhưng sau erasure, method của superclass có descriptor:

~~~text
Converter.convert(Object): Object
~~~

Trong khi method do người lập trình khai báo ở subclass có descriptor:

~~~text
StringConverter.convert(String): String
~~~

Hai descriptor này khác nhau. Một lời gọi được biên dịch qua biến kiểu `Converter<String>` sử dụng descriptor của superclass, nghĩa là bytecode tìm `convert(Object):Object`.

Để bảo toàn dispatch đa hình, javac tạo method `StringConverter.convert(Object):Object`, rồi method đó kiểm tra/cast đầu vào và gọi `convert(String):String`.

Sơ đồ:

~~~text
Converter<String> ref = new StringConverter();
           |
           | lời gọi convert qua descriptor của Converter
           v
StringConverter.convert(Object): Object   [bridge]
           |
           | checkcast java/lang/String
           v
StringConverter.convert(String): String  [method thực]
           |
           v
        "java"
~~~

Không có bridge, method `convert(String)` của subclass có descriptor khác method `convert(Object)` của superclass và hành vi overriding qua reference lớp cha có thể bị sai.

## 9. Tìm bridge bằng javap -v

Chạy:

~~~text
javap -classpath out -p -c -v StringConverter
~~~

Tìm hai method có tên `convert`. Một method là khai báo nguồn:

~~~text
public java.lang.String convert(java.lang.String);
  descriptor: (Ljava/lang/String;)Ljava/lang/String;
  flags: (0x0001) ACC_PUBLIC
~~~

Method còn lại do compiler sinh:

~~~text
public java.lang.Object convert(java.lang.Object);
  descriptor: (Ljava/lang/Object;)Ljava/lang/Object;
  flags: (0x1041) ACC_PUBLIC, ACC_BRIDGE, ACC_SYNTHETIC
~~~

Các flag quan trọng:

- `ACC_BRIDGE`: đánh dấu bridge method do compiler tạo.
- `ACC_SYNTHETIC`: thành phần sinh ra không khai báo như method thông thường trong source.
- `ACC_PUBLIC`: method public để duy trì quyền truy cập phù hợp.

Đừng dựa vào số `0x1041` như cách duy nhất tìm bridge; dùng tên flag trong `javap -v` và `Method.isBridge()`.

## 10. Đọc bytecode của bridge: checkcast và invokevirtual

Tiếp tục xem `Code` của method `convert(Object)`. Bạn sẽ thấy cấu trúc tương tự:

~~~text
0: aload_0
1: aload_1
2: checkcast     #...  // class java/lang/String
5: invokevirtual #...  // Method convert:(Ljava/lang/String;)Ljava/lang/String;
8: areturn
~~~

Giải thích:

1. `aload_0` đưa reference `this` lên operand stack.
2. `aload_1` đưa tham số `Object` lên stack.
3. `checkcast java/lang/String` xác nhận giá trị có thể dùng như `String`.
4. `invokevirtual` gọi method `convert(String)` do người lập trình viết.
5. `areturn` trả reference kết quả, dưới chữ ký trả `Object` của bridge.

Các chỉ số constant pool `#...` và offset có thể thay đổi theo compiler. **Ý nghĩa luồng kiểm tra kiểu rồi chuyển tiếp** mới là bằng chứng của bridge.

## 11. Quan sát lời gọi từ lớp cha

Chạy:

~~~text
javap -classpath out -c -p ErasureBridgeDemo
~~~

Ở method `main`, phần gọi qua biến `Converter<String>` có thể hiển thị tương tự:

~~~text
invokevirtual #... // Method Converter.convert:(Ljava/lang/Object;)Ljava/lang/Object;
checkcast     #... // class java/lang/String
~~~

Descriptor của lời gọi vẫn là `(Object)Object`. JVM thực hiện virtual dispatch tới implementation ứng với runtime object `StringConverter`; đó chính là bridge `convert(Object)` được tạo thêm.

Một `checkcast String` khác có thể xuất hiện ở **call site** vì code sau lời gọi mong đợi kết quả kiểu `String`. Phân biệt cast ở call site với cast **bên trong bridge**; chúng đảm nhận những vị trí kiểm tra khác nhau.

## 12. Reflection xác nhận bridge và synthetic

`java.lang.reflect.Method` cung cấp hai phương thức có từ Java 5:

- `isBridge()`: true khi method là bridge.
- `isSynthetic()`: true khi method được đánh dấu synthetic trong classfile.

Trong chương trình chính, hãy kiểm tra:

~~~java
for (Method method : StringConverter.class.getDeclaredMethods()) {
    if ("convert".equals(method.getName())) {
        System.out.println(method.toGenericString());
        System.out.println("bridge=" + method.isBridge());
        System.out.println("synthetic=" + method.isSynthetic());
    }
}
~~~

Với ví dụ, method `convert(Object)` là bridge/synthetic còn `convert(String)` là method source thông thường.

**Không suy luận rằng mọi synthetic method đều là bridge.** Trình biên dịch có thể tạo synthetic member cho những mục đích khác. Khi dùng Reflection trong framework, cần chọn logical method theo đúng signature/policy; lọc toàn bộ synthetic một cách mù quáng có thể gây lỗi chức năng.

## 13. getReturnType và getGenericReturnType không giống nhau

Ở `Converter.convert`, Reflection có hai cách nhìn:

~~~java
Method baseMethod = Converter.class.getDeclaredMethod(
        "convert", Object.class);

System.out.println(baseMethod.getReturnType());         // class java.lang.Object
System.out.println(baseMethod.getGenericReturnType());  // T
~~~

`getReturnType()` phản ánh kiểu sau erasure; `getGenericReturnType()` có thể đọc thông tin generic từ `Signature`.

Điều này không có nghĩa Reflection khôi phục được một tham số kiểu runtime riêng cho mọi instance `Converter<String>`. Class generic dùng cùng một class metadata, và cách phân giải `T` thành `String` có thể cần xét generic superclass hoặc binding trong ngữ cảnh cụ thể.

## 14. Bound thay đổi descriptor sau erasure

Tạo thêm một file thử nghiệm `BoundExample.java`:

~~~java
class BoundExample<T extends Number & Comparable<T>> {
    private T value;

    public T getValue() {
        return value;
    }

    public void setValue(T value) {
        this.value = value;
    }
}
~~~

Biên dịch rồi kiểm tra:

~~~text
javac -d out BoundExample.java
javap -classpath out -p -s -v BoundExample
~~~

Kỳ vọng descriptor của field `value` và hai method dùng `Number`, vì **bound đầu tiên** của `T` là `Number`:

~~~text
descriptor: Ljava/lang/Number;
descriptor: ()Ljava/lang/Number;
descriptor: (Ljava/lang/Number;)V
~~~

Trong khi `Signature` vẫn có dấu vết `T` và bound `Comparable<T>`. Nếu biến kiểu chỉ có interface bound đầu tiên, erasure sẽ dùng interface đó thay vì `Object`.

## 15. Generic method và xóa kiểu

Ví dụ một generic method độc lập:

~~~java
final class Identity {
    public static <T> T echo(T value) {
        return value;
    }
}
~~~

Biên dịch và xem descriptor:

~~~text
javac -d out Identity.java
javap -classpath out -p -s -v Identity
~~~

Method `echo` có descriptor tương tự:

~~~text
(Ljava/lang/Object;)Ljava/lang/Object;
~~~

Generic `Signature` thể hiện type parameter của method, ví dụ `<T:Ljava/lang/Object;>(TT;)TT;`. Đây là ví dụ **type erasure nhưng không cần bridge**: `echo` không ghi đè method tương ứng của một superclass.

Vì thế, **generics không đồng nghĩa luôn sinh bridge**. Bridge xuất hiện khi compiler cần duy trì overriding/interface implementation hoặc quan hệ kiểu trả về tương ứng.

## 16. Type erasure và những giới hạn ở runtime

Hai kiểu `List<String>` và `List<Integer>` có cùng runtime class khi được tạo từ cùng `ArrayList`. Điều này giải thích các hạn chế quen thuộc:

- Không thể dùng `instanceof List<String>` để kiểm tra kiểu phần tử thực ở runtime; có thể kiểm tra `instanceof List<?>`.
- Không thể tạo trực tiếp `new T()` với type variable.
- Không thể tạo trực tiếp `new List<String>[10]` vì generic array creation không hợp lệ.
- Không thể overload hai method có signature chỉ khác đối số kiểu nhưng cùng erasure.
- Raw type và unchecked cast có thể bỏ qua một phần kiểm tra kiểu compile-time và đưa lỗi về runtime.

Những giới hạn này vẫn đúng trong Java hiện đại. Không đề xuất raw type như cách triển khai ứng dụng mới; chỉ dùng để nhận biết sự tương thích với API cũ hoặc tái hiện lỗi trong môi trường kiểm thử.

## 17. Name clash: hai overload có cùng erasure

Đoạn sau **cố ý không biên dịch**:

~~~java
import java.util.List;

class ClashingMethods {
    void accept(List<String> values) { }
    void accept(List<Integer> values) { } // Lỗi: cùng erasure
}
~~~

Sau erasure, hai method đều có descriptor kiểu:

~~~text
(Ljava/util/List;)V
~~~

JVM không thể phân biệt hai method chỉ bằng đối số kiểu generic của `List`; javac báo lỗi name clash. Cách thiết kế đúng là dùng tên khác, tham số thực có kiểu phân biệt được hoặc cấu trúc API rõ ràng hơn.

Không chạy đoạn lỗi này cùng file thực hành chính; đặt trong file riêng nếu muốn quan sát thông báo compiler.

## 18. Raw type có thể gây ClassCastException trong bridge

Bridge `StringConverter.convert(Object)` thực hiện `checkcast String`. Vì vậy, nếu code cố tình đi vòng qua type safety bằng raw type, cast có thể thất bại:

~~~java
@SuppressWarnings("unchecked")
static void demonstrateRawHazard() {
    Converter raw = new StringConverter();
    raw.convert(Integer.valueOf(7)); // ClassCastException từ bridge
}
~~~

Compiler có thể phát cảnh báo unchecked khi gọi method trên raw type. Ở runtime, bridge nhận `Integer`, cố cast sang `String` và ném `ClassCastException`.

Đây là ví dụ chẩn đoán, **không phải cách lập trình khuyến nghị**. Không dùng raw type để né generic contract. Khi cần giao tiếp với dữ liệu không tin cậy, hãy kiểm tra/parse kiểu đầu vào bằng API rõ ràng thay vì trông chờ bridge ném lỗi.

## 19. Bridge cũng có thể xuất hiện vì covariant return

Java 5 còn hỗ trợ **covariant return type**: subclass được phép trả về kiểu cụ thể hơn superclass. Điều này cũng có thể yêu cầu bridge, dù không có generic type parameter.

Ví dụ tạo file `CovariantExample.java`:

~~~java
class NumberFactory {
    public Number make() {
        return Integer.valueOf(1);
    }
}

final class IntegerFactory extends NumberFactory {
    @Override
    public Integer make() {
        return Integer.valueOf(2);
    }
}
~~~

Chạy:

~~~text
javac -d out CovariantExample.java
javap -classpath out -p -c -v IntegerFactory
~~~

Có thể thấy method source `Integer make()` và bridge `Number make()` mang `ACC_BRIDGE`, `ACC_SYNTHETIC`. Bridge duy trì descriptor mà lời gọi qua `NumberFactory` mong đợi.

Kết luận: **không phải mọi bridge đều do generic erasure**, và **không phải mọi generic method đều có bridge**.

## 20. Đừng nhầm bridge với overloaded method thông thường

Nếu subclass tự khai báo hai overload nhận `String` và `Object` mà không tạo ra overriding hợp lệ, đó chưa chắc là bridge. Một method chỉ được coi là bridge khi classfile có `ACC_BRIDGE` và Reflection xác nhận `isBridge()`.

Phân biệt:

| Đặc điểm | Method source | Bridge compiler-generated |
| --- | --- | --- |
| Có khai báo rõ trong source | Có | Không |
| `ACC_BRIDGE` | Thông thường không | Có |
| `ACC_SYNTHETIC` | Thông thường không | Có |
| Công việc | Logic nghiệp vụ | Chuyển tiếp tới implementation thực |
| Tác động tới Reflection | Xuất hiện như declared method | Cũng xuất hiện khi truy vấn declared methods |
| Khi nào có | Theo khai báo source | Khi cần bảo toàn quan hệ override sau biên dịch |

Không xóa, chỉnh bytecode hoặc gọi bridge trực tiếp chỉ vì thấy thêm một method lạ. Nó là một phần của hợp đồng binary compatibility mà compiler tạo ra.

## 21. Kỹ thuật đọc javap theo từng bước

Một quy trình đọc output hiệu quả:

1. Chạy `javap -p -s Converter` để biết descriptor của phương thức generic ở lớp cha.
2. Chạy `javap -p -s StringConverter` và đếm các phương thức `convert`.
3. Chạy `javap -p -v StringConverter` để tìm `ACC_BRIDGE` và `ACC_SYNTHETIC`.
4. Thêm `-c` để xem các instruction `checkcast` và `invokevirtual` trong bridge.
5. Dùng `javap -p -v Converter` để xem generic `Signature`.
6. Dùng Reflection để đối chiếu `Method.isBridge()`.
7. Chạy chương trình để xác nhận hành vi gọi qua reference lớp cha.

Giá trị mỗi cờ:

| Cờ | Công dụng |
| --- | --- |
| `-classpath out` | Chọn nơi javap tìm class đã biên dịch |
| `-p` | Hiển thị mọi member, kể cả private |
| `-s` | Hiển thị internal type descriptor |
| `-c` | Disassemble bytecode instruction |
| `-v` | Thông tin chi tiết: flags, constant pool, Signature, Code |

Có thể thêm `-l` để xem line number table nếu đã có debug metadata. Các số dòng và constant pool index không phải kết quả ổn định để dùng làm assertion xuyên JDK.

## 22. Kiểm tra bridge và binary compatibility

Bridge tồn tại để code sử dụng kiểu lớp cha, interface hoặc binary descriptor cũ tiếp tục hoạt động đúng với implementation của subclass sau khi compiler áp dụng quy tắc kiểu Java.

Điểm cần hiểu:

- Source code đã type-check theo generic signature.
- Bytecode của lời gọi cần descriptor cụ thể mà JVM hiểu.
- Erasure có thể làm descriptor của phương thức superclass khác phương thức chuyên biệt ở subclass.
- Bridge tạo điểm vào có descriptor tương thích, rồi gọi method thật.
- Nếu thiếu bridge, hành vi virtual dispatch có thể không khớp quan hệ ghi đè trong source.

Vì vậy, bridge không chỉ là chi tiết thừa của javap. Nó giúp duy trì hành vi đa hình và khả năng tương tác với mã đã biên dịch bằng những descriptor mà Java binary linkage sử dụng.

## 23. Kiểm thử tự động những gì?

Trong bài thực hành, không cần assert toàn bộ output `javap -v` vì nó phụ thuộc phiên bản compiler. Nên kiểm tra những bất biến logic:

- `Converter.convert` có descriptor `(Object)Object`.
- `StringConverter` có cả `convert(String)String` và `convert(Object)Object`.
- Method `convert(Object)` của subclass có `ACC_BRIDGE`, `ACC_SYNTHETIC`.
- Reflection tìm đúng một bridge trong ví dụ này.
- Gọi qua `Converter<String>` trả kết quả đã xử lý bởi subclass.
- Raw call truyền kiểu sai ném `ClassCastException` (trong một test riêng).
- Generic bound `Number` tạo descriptor dựa trên `Number`.
- Generic method không override thì không nhất thiết có bridge.

Nếu viết test, tránh phụ thuộc thứ tự `getDeclaredMethods()`, hash code, constant-pool index, thứ tự dòng `javap` hoặc số lượng synthetic member không liên quan trên compiler khác.

## 24. Bài tập thực hành có tiêu chí nghiệm thu

**Bài tập 1 — Erasure của T không bound.** Biên dịch `Converter<T>`; dùng javap và ghi lại descriptor của field/method nếu bổ sung field kiểu `T`. Kỳ vọng sử dụng `Object`.

**Bài tập 2 — Xem generic Signature.** So sánh output của `-s` và `-v` cho `Converter.convert`; giải thích vì sao descriptor là Object nhưng Signature vẫn có `TT;`.

**Bài tập 3 — Tìm bridge.** Với `StringConverter`, chỉ ra đầy đủ hai chữ ký method, flag `ACC_BRIDGE` và instruction `checkcast`.

**Bài tập 4 — Virtual dispatch.** Gọi `convert` qua biến `Converter<String>`; dùng javap main để tìm `invokevirtual Converter.convert(Object)` và giải thích vì sao kết quả đến từ lớp con.

**Bài tập 5 — Generic bound.** Dùng `BoundExample<T extends Number & Comparable<T>>`; kiểm tra descriptor dựa trên `Number` và giải thích bound đầu tiên.

**Bài tập 6 — Không phải generic nào cũng có bridge.** Biên dịch `Identity.echo`; tìm `Signature`, xác minh không có `ACC_BRIDGE` ở method này.

**Bài tập 7 — Name clash.** Biên dịch riêng `ClashingMethods`, ghi lại compiler error, đề xuất hai phương án sửa mà không dùng raw type.

**Bài tập 8 — Raw type.** Tạo test cố tình truyền `Integer` cho `StringConverter` qua raw reference. Xác minh `ClassCastException` phát sinh ở `checkcast`.

**Bài tập 9 — Covariant return.** Biên dịch `IntegerFactory`, xác minh bridge `Number make()` dù ví dụ không dùng generic type parameter.

**Bài tập 10 — Reflection.** Viết hàm đếm bridge method của một class bằng `isBridge()`, in parameter/return type và xác minh với javap.

**Bài tập 11 — Nhiều cấp thừa kế.** Tạo chuỗi `Parent<T> -> Middle<U> -> Child extends Middle<String>`; ghi lại bridge được tạo tại lớp nào và so sánh descriptor. Không giả định mọi lớp đều có đúng một bridge.

**Bài tập 12 — So sánh compiler.** Biên dịch cùng source bằng hai JDK được dự án hỗ trợ; so sánh các descriptor/bridge cần thiết, bỏ qua sự khác nhau vô hại của constant pool và debug metadata.

## 25. Câu hỏi tự kiểm tra

1. Vì sao `List<String>` và `List<Integer>` không có hai runtime class riêng?
2. Nếu `T extends Number`, JVM dùng kiểu nào trong descriptor sau erasure?
3. `Signature` trong classfile khác gì descriptor?
4. Vì sao `StringConverter` có `convert(Object)` dù source chỉ khai báo `convert(String)`?
5. Hai flag nào giúp nhận biết bridge trong javap?
6. `Method.isBridge()` khác `Method.isSynthetic()` thế nào?
7. Bridge có phải lúc nào cũng được tạo do generics không?
8. Tại sao truyền Integer qua raw reference lại gây ClassCastException?
9. Vì sao không nên so sánh toàn bộ text javap như một golden file cứng?
10. Làm thế nào xác minh một lời gọi qua superclass vẫn tới method của subclass?

Đáp án cốt lõi nằm trong các mục 5–23; hãy xác nhận bằng bytecode thực tế, thay vì chỉ ghi nhớ khái niệm.

## 26. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Generics bị xóa nghĩa là không còn metadata nào | Descriptor bị erasure nhưng `Signature` có thể giữ khai báo generic |
| Mỗi `List<String>` là một runtime class khác `List<Integer>` | Cùng raw runtime class khi cùng implementation |
| Bridge là method người lập trình phải viết tay | Javac sinh bridge khi cần bảo toàn overriding |
| Mọi method generic đều có bridge | Chỉ trường hợp cần bridge mới được sinh |
| Mọi bridge đều do generics | Covariant return cũng có thể sinh bridge |
| `ACC_SYNTHETIC` luôn có nghĩa là bridge | Synthetic còn dùng cho cơ chế compiler khác |
| `getDeclaredMethods()` chỉ thấy method trong source | Có thể thấy compiler-generated method |
| Raw type làm kiểm tra kiểu biến mất hoàn toàn | Checkcast do compiler/bridge tạo vẫn có thể ném ClassCastException |
| `javap -v` có output giống nhau trên mọi JDK | Chỉ dựa vào descriptor, flags và hành vi cần kiểm tra |
| Việc xuất hiện bridge làm method chạy nhanh hơn | Bridge chủ yếu phục vụ compatibility/dispatch, không phải tối ưu tốc độ |
| Có thể sửa/xóa bridge tùy ý | Có thể phá binary linkage và overriding |
| Dùng JDK mới bắt buộc phải biên dịch `--release 5` | Modern javac có thể đã ngừng hỗ trợ release 5; chỉ cần ví dụ dùng Java 5 syntax |

## 27. Tổng kết

- **Erasure** chuyển type parameter thành bound đầu tiên hoặc `Object` trong bytecode descriptor, đồng thời compiler có thể bổ sung cast.
- **Signature** là generic metadata; **descriptor** là định danh kiểu mà JVM dùng cho field/method linking.
- **Bridge** là phương thức compiler-generated có `ACC_BRIDGE` và thường `ACC_SYNTHETIC`, dùng để duy trì polymorphism khi descriptor khác nhau sau erasure hoặc do covariant return.
- Với `Converter<T>` và `StringConverter`, bridge `convert(Object):Object` cast đầu vào sang `String` rồi chuyển tiếp tới `convert(String):String`.
- `javap -p -s -c -v` giúp nhìn descriptor, Signature, flag và instruction; Reflection `Method.isBridge()` cung cấp cách xác minh tại runtime.
- Không mọi generic method đều có bridge; không mọi synthetic method đều là bridge.
- Raw type và unchecked code vẫn có thể gây lỗi kiểu runtime; ưu tiên generics có kiểm tra kiểu compile-time.
- Các cơ chế type erasure, bridge method, `javap` và Reflection API trong bài có từ Java 5 và vẫn hữu ích khi đọc bytecode hoặc phát triển framework trên Java hiện đại.

