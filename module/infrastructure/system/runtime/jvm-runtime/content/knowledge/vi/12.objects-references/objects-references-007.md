# String pool, intern() và phân biệt với constant pool của class file

## Mục tiêu bài học

Java thường dùng chuỗi literal như `"hello"`, tên cấu hình, key và thông điệp. Nếu cùng một nội dung chuỗi xuất hiện ở nhiều vị trí, JVM có thể dùng chung một đối tượng `String` đã được canonicalize. Cơ chế này được gọi là **string interning** và đối tượng canonical được quản lý trong string intern pool.

String pool thường bị nhầm với `constant_pool` của class file. Hai khái niệm có liên quan nhưng khác nhau: class file có bảng hằng số riêng cho từng lớp; runtime constant pool là cấu trúc runtime được tạo từ bảng đó; còn intern pool là nơi cung cấp một biểu diễn `String` canonical dùng chung trong JVM. Phân biệt chúng giúp bạn hiểu `ldc`, `String.intern()`, phép so sánh `==` và việc chia sẻ chuỗi giữa các lớp hoặc class loader.

Sau bài học, bạn có thể:

- Giải thích string literal và string-valued constant expression được intern như thế nào.
- Phân biệt class-file constant pool, runtime constant pool và string intern pool.
- Đọc `CONSTANT_String_info` và lệnh `ldc` trong output của `javap`.
- Dự đoán khi nào hai biến `String` có thể cùng tham chiếu một đối tượng.
- Sử dụng `String.intern()` và hiểu vì sao phải dùng giá trị trả về.
- Phân biệt so sánh nội dung bằng `equals()` với so sánh identity bằng `==`.
- Nhận diện chi phí và rủi ro khi intern chuỗi có cardinality lớn.

## 1. String pool giải quyết vấn đề gì?

`String` là kiểu immutable: sau khi tạo, nội dung của đối tượng không thể thay đổi. Tính bất biến giúp một đối tượng chuỗi được nhiều nơi tham chiếu an toàn. Với các giá trị lặp lại như tên trạng thái, mã loại, từ khóa hoặc literal trong chương trình, JVM có thể dùng một đối tượng canonical thay vì tạo một bản riêng cho mỗi lần xuất hiện literal.

Ví dụ:

```java
String first = "jvm-runtime";
String second = "jvm-runtime";

System.out.println(first == second);       // true
System.out.println(first.equals(second));  // true
```

Hai biến trên tham chiếu cùng một đối tượng chuỗi canonical. Điều này là hành vi được Java bảo đảm đối với string literal có cùng nội dung trong cùng JVM.

String pool không làm cho mọi đối tượng `String` tự động trở thành một đối tượng duy nhất. Bạn vẫn có thể tạo nhiều đối tượng có nội dung bằng nhau:

```java
String literal = "jvm-runtime";
String separate = new String("jvm-runtime");

System.out.println(literal == separate);       // false
System.out.println(literal.equals(separate));  // true
```

`literal` trỏ đến chuỗi canonical được dùng cho literal. `new String(...)` tạo một đối tượng `String` mới, có nội dung bằng literal nhưng identity khác. Đây là lý do không nên dùng `==` để kiểm tra hai chuỗi có cùng nội dung.

## 2. Ba khái niệm cần phân biệt

### 2.1. Constant pool trong class file

Mỗi class file có một cấu trúc nhị phân gọi là **constant pool**. Nó chứa các hằng số và tham chiếu biểu tượng cần cho lớp, chẳng hạn:

- Số nguyên, số thực, `long` và `double` dạng hằng số.
- Tên lớp, tên trường và tên phương thức.
- Field reference, method reference và interface method reference.
- Tên và descriptor kiểu.
- Chuỗi được biểu diễn bằng `CONSTANT_String_info` tham chiếu đến một `CONSTANT_Utf8_info`.

Constant pool thuộc về từng class file. Hai class file khác nhau có thể có mục chuỗi giống nhau trong constant pool của chúng. Các mục đó không phải hai đối tượng `String` Java độc lập được nhúng trực tiếp trong file; chúng là dữ liệu mô tả để JVM xử lý khi nạp và sử dụng lớp.

Trong class file, `CONSTANT_Utf8_info` lưu dãy byte theo định dạng Modified UTF-8 của class file. `CONSTANT_String_info` tham chiếu đến một mục UTF-8 chứa nội dung chuỗi. Khi bytecode dùng hằng số chuỗi, JVM phân giải mục constant pool thành giá trị `String` tương ứng.

### 2.2. Runtime constant pool

Khi JVM tạo biểu diễn runtime cho một lớp, nó có **runtime constant pool** tương ứng. Cấu trúc này được xây dựng từ constant pool trong class file và còn tham gia lưu các tham chiếu biểu tượng, kết quả resolution cùng dữ liệu runtime theo đặc tả JVM.

Runtime constant pool gắn với lớp runtime. Nó không phải một bảng toàn cục chứa mọi chuỗi của mọi lớp. Một lớp có thể có nhiều mục constant pool, nhưng các mục chuỗi bằng nhau vẫn có thể phân giải thành cùng một đối tượng interned `String`.

### 2.3. String intern pool

**String intern pool** là pool các chuỗi canonical mà `String.intern()` và quy tắc của Java string literal sử dụng. Theo hợp đồng Java, các literal và string-valued constant expression được intern; `String.intern()` trả về biểu diễn canonical của nội dung chuỗi.

Trong HotSpot, pool này được triển khai bằng một bảng tra cứu chuỗi toàn JVM thường được gọi là `StringTable`. Đây là chi tiết triển khai của HotSpot; không nên nhầm tên cấu trúc nội bộ này với `constant_pool` của class file.

```mermaid
flowchart TD
    A["Class A.class"] --> B["Constant pool của A"]
    C["Class B.class"] --> D["Constant pool của B"]
    B --> E["Runtime constant pool của A"]
    D --> F["Runtime constant pool của B"]
    E --> G["String literal / intern request"]
    F --> G
    G --> H["String intern pool của JVM"]
    H --> I["Một String canonical"]
    I --> J["A và B có thể cùng tham chiếu object này"]
```

| Khái niệm | Phạm vi | Nội dung chính |
|---|---|---|
| Class-file constant pool | Từng class file | Hằng số và tham chiếu biểu tượng được mã hóa trong file |
| Runtime constant pool | Từng lớp runtime | Dữ liệu constant pool sau khi lớp được nạp, gồm các tham chiếu và thông tin resolution |
| String intern pool | Toàn JVM theo hợp đồng intern | Biểu diễn canonical cho các nội dung `String` đã intern |
| HotSpot `StringTable` | Chi tiết triển khai HotSpot | Cấu trúc tra cứu các chuỗi interned |

Điểm cần nhớ: một chuỗi literal có thể được tham chiếu từ runtime constant pool của nhiều lớp, nhưng các tham chiếu đó có thể cùng trỏ đến một `String` canonical. Constant pool là dữ liệu của lớp; intern pool phục vụ việc canonicalize đối tượng chuỗi.

## 3. String literal được intern như thế nào?

JLS quy định string literal và các biểu thức hằng có kiểu `String` được intern. Vì vậy, các literal có cùng dãy ký tự sẽ tham chiếu cùng một đối tượng `String` trong cùng JVM.

Ví dụ:

```java
String a = "java";
String b = "java";
String c = "ja" + "va";

System.out.println(a == b); // true
System.out.println(a == c); // true
```

`"ja" + "va"` là biểu thức hằng tại thời điểm biên dịch vì cả hai toán hạng đều là constant expression kiểu `String`. Compiler có thể gộp kết quả thành literal `"java"`; kết quả string constant được intern.

### 3.1. Compile-time constant expression

Một biến `final String` được khởi tạo bằng constant expression có thể được dùng trong biểu thức hằng:

```java
final String prefix = "ja";
String result = prefix + "va";

System.out.println(result == "java"); // true
```

Trong ví dụ này, `prefix` là constant variable theo quy tắc ngôn ngữ Java, nên phép nối có thể được tính tại compile time.

Ngược lại, `final` tự nó không bảo đảm biến là compile-time constant:

```java
final String prefix = readPrefixFromConfiguration();
String result = prefix + "va";
```

Giá trị của `prefix` chỉ được xác định khi chạy. Phép nối này không phải string-valued constant expression; theo ngữ nghĩa Java, phép nối runtime tạo một đối tượng `String` mới và không tự intern chỉ vì nội dung trùng với literal. Nếu cần canonical reference, hãy gọi `intern()` và dùng reference trả về.

### 3.2. Chuỗi được tạo trong runtime

Ví dụ:

```java
String suffix = args.length == 0 ? "va" : args[0];
String runtimeValue = "ja" + suffix;
String canonical = runtimeValue.intern();

System.out.println(runtimeValue.equals("java"));
System.out.println(canonical == "java");
```

Nếu `suffix` có giá trị `"va"`, `runtimeValue` có nội dung `"java"`. `intern()` trả về reference canonical của nội dung đó. Nếu pool đã có chuỗi bằng nội dung này, nó trả về object đã có; nếu chưa có, object hiện tại có thể trở thành canonical.

Đừng dựa vào identity của chuỗi tạo từ phép nối runtime. Dùng `equals()` để so sánh nội dung, hoặc dùng kết quả `intern()` nếu thật sự cần canonical identity.

## 4. String.intern() hoạt động ra sao?

Phương thức:

```java
public native String intern();
```

trả về biểu diễn canonical của nội dung chuỗi. Có thể hiểu theo hai trường hợp:

1. Nếu intern pool đã có một `String` bằng chuỗi hiện tại theo `String.equals()`, `intern()` trả về reference của chuỗi canonical đã có.
2. Nếu pool chưa có chuỗi bằng nội dung đó, chuỗi hiện tại được đưa vào pool làm biểu diễn canonical và reference đó được trả về.

Ví dụ:

```java
String literal = "runtime";
String created = new String("run" + "time");

String canonical = created.intern();

System.out.println(created == literal);     // false
System.out.println(canonical == literal);   // true
System.out.println(created.equals(literal)); // true
```

Ở đây `created` là object riêng. Vì literal `"runtime"` đã được intern, `created.intern()` trả về object canonical được tham chiếu bởi `literal`.

### 4.1. Phải dùng giá trị trả về của intern()

`intern()` không thay đổi identity của biến gọi phương thức. Nó không “biến” object hiện tại thành object khác và không cập nhật các biến đang tham chiếu đến object đó.

```java
String value = new String("cache-key");
value.intern();

System.out.println(value == "cache-key"); // false
```

Lời gọi trên bỏ qua reference canonical được trả về. Cách đúng nếu cần giữ canonical reference:

```java
String value = new String("cache-key");
value = value.intern();

System.out.println(value == "cache-key"); // true
```

Hoặc giữ riêng hai biến để thấy sự khác biệt:

```java
String original = new String("cache-key");
String canonical = original.intern();

System.out.println(original == canonical); // false nếu literal đã tồn tại
```

### 4.2. intern() so sánh nội dung, không chuẩn hóa Unicode

Canonicalization dùng quy tắc bằng nhau của `String`, tức cùng chuỗi đơn vị mã UTF-16 theo nội dung. `intern()` không thực hiện Unicode normalization.

Ví dụ, chữ `é` có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng `e` cộng combining accent. Hai chuỗi nhìn giống nhau nhưng có dãy code unit khác nhau, vì vậy `equals()` có thể trả `false` và `intern()` cũng không hợp nhất chúng. Nếu nghiệp vụ cần chuẩn hóa Unicode, hãy chuẩn hóa rõ ràng bằng `java.text.Normalizer` trước khi so sánh hoặc intern.

## 5. So sánh `==` và `equals()`

Hai toán tử/phương thức trả lời hai câu hỏi khác nhau:

| Cách so sánh | Ý nghĩa | Dùng khi nào? |
|---|---|---|
| `a == b` | Hai reference có trỏ đến cùng object hay không? | Kiểm tra identity khi đó thật sự là yêu cầu |
| `a.equals(b)` | Hai chuỗi có cùng nội dung hay không? | So sánh giá trị chuỗi trong nghiệp vụ |
| `a.intern() == b.intern()` | Hai chuỗi có cùng canonical reference hay không? | Khi hệ thống chủ động sử dụng interning và cần identity canonical |

Ví dụ:

```java
String a = new String("order");
String b = new String("order");

System.out.println(a == b);       // false
System.out.println(a.equals(b));  // true
```

Trong ứng dụng thông thường, dùng `equals()` để so sánh nội dung. Tránh viết:

```java
if (status == "READY") {
    // Không nên dùng identity để so sánh nội dung.
}
```

Hãy viết:

```java
if ("READY".equals(status)) {
    // So sánh nội dung, đồng thời an toàn nếu status là null.
}
```

Mẫu `"READY".equals(status)` không ném `NullPointerException` khi `status` là `null`. `String.equals()` kiểm tra nội dung, không yêu cầu hai chuỗi phải được intern.

## 6. Constant pool và lệnh ldc trong bytecode

Khi bytecode cần một hằng số chuỗi, compiler thường sinh lệnh `ldc` hoặc biến thể phù hợp để nạp mục constant pool lên operand stack.

Ví dụ:

```java
public class StringConstants {
    static String first() {
        return "jvm";
    }

    static String second() {
        return "j" + "vm";
    }
}
```

Biên dịch và xem bytecode:

```bash
javac StringConstants.java
javap -c -v StringConstants
```

Trong output, bạn có thể thấy phần constant pool với một mục dạng:

```text
#7 = String             #8    // jvm
#8 = Utf8               jvm
```

Tên và chỉ số thực tế phụ thuộc compiler. Mục `String` tham chiếu đến mục `Utf8` lưu nội dung. Trong phần bytecode, phương thức có thể chứa:

```text
ldc           #7    // String jvm
areturn
```

`ldc` không có nghĩa mỗi lần chạy lệnh lại tạo một object `String` mới. Khi hằng số chuỗi được phân giải, JVM cung cấp biểu diễn `String` canonical theo quy tắc string literal. Nhiều lần thực thi cùng lệnh và các lớp khác có literal bằng nhau có thể nhận cùng reference canonical.

### 6.1. Mỗi class file có constant pool riêng

Giả sử hai lớp:

```java
class A {
    static String value() {
        return "shared";
    }
}

class B {
    static String value() {
        return "shared";
    }
}
```

`A.class` và `B.class` có constant pool riêng. Cả hai có thể chứa mục chuỗi `"shared"`. Khi JVM phân giải literal, hai lớp vẫn có thể nhận cùng object `String` canonical từ intern pool. Không cần một constant pool toàn cục để đạt được hành vi này.

### 6.2. Dùng javap để phân biệt literal với phép nối runtime

Để xem cả hai trường hợp trong cùng một file, dùng phiên bản lớp sau:

```java
public class StringConstants {
    static String literalConcat() {
        return "j" + "vm";
    }

    static String runtimeConcat(String suffix) {
        return "j" + suffix;
    }
}
```

Với `literalConcat()`, compiler thường gộp chuỗi thành một mục constant pool và dùng `ldc`. Với `runtimeConcat(String)`, bytecode phải thực hiện nối khi chạy. Tùy phiên bản Java, compiler có thể dùng `StringBuilder` hoặc `invokedynamic` với cơ chế concat của JDK. Dù cách triển khai khác nhau, `runtimeConcat` không phải string-valued constant expression.

## 7. String pool nằm ở đâu trong bộ nhớ?

Đặc tả Java định nghĩa hành vi intern nhưng không bắt buộc một cấu trúc vật lý cụ thể. Trên HotSpot, string intern table được triển khai bằng `StringTable`, còn các đối tượng `String` được lưu trên Java heap.

Một số mốc lịch sử quan trọng:

- Trong các bản HotSpot cũ trước JDK 7, interned strings được lưu trong PermGen.
- Từ HotSpot JDK 7, các chuỗi interned được chuyển sang Java heap.
- JDK 8 loại bỏ PermGen và dùng Metaspace cho class metadata; String object vẫn là object trên heap.

Vì vậy, không nên nói string pool hiện đại nằm trong Metaspace. `StringTable` là cấu trúc tra cứu của HotSpot; object `String` mà nó tham chiếu nằm trên heap.

### 7.1. Interned string có tồn tại vĩnh viễn không?

Không nên giả định mọi chuỗi từng được intern sẽ tồn tại mãi cho đến khi JVM kết thúc. Trong HotSpot hiện đại, StringTable dùng cơ chế tham chiếu yếu để các chuỗi interned không còn strong-reachable có thể được thu hồi cùng GC phù hợp. Entry stale có thể được dọn khỏi bảng.

Tuy nhiên, literal được tham chiếu bởi runtime constant pool của một lớp còn sống vẫn có đường tham chiếu mạnh từ lớp đó. Vì vậy, một literal được dùng bởi lớp đang sống sẽ tiếp tục reachable. Thời điểm object không còn reachable được thu hồi phụ thuộc GC; gọi `System.gc()` không bảo đảm một chuỗi cụ thể bị thu hồi ngay.

Chi tiết weak handle và cách dọn StringTable là implementation detail của HotSpot, có thể thay đổi theo phiên bản. Hợp đồng portable của Java là hành vi canonicalization, không phải một lịch trình thu hồi cụ thể.

### 7.2. Phân biệt String object và char/byte storage

`String` là object Java trên heap. Cách nó lưu nội dung bên trong đã thay đổi theo phiên bản JDK. Ví dụ, HotSpot/OpenJDK từ JDK 9 dùng Compact Strings: nội dung có thể được lưu trong `byte[]` cùng coder để biểu diễn Latin-1 hoặc UTF-16 khi phù hợp. Đây là tối ưu triển khai; nó không thay đổi quy tắc `equals()`, `intern()` hoặc class-file constant pool.

## 8. Khi nào nên và không nên dùng intern()?

Interning có thể hữu ích khi một hệ thống xử lý nhiều chuỗi trùng lặp với tập giá trị có giới hạn và muốn canonical identity. Tuy nhiên, gọi `intern()` cho mọi chuỗi đầu vào không tự động là tối ưu.

### 8.1. Trường hợp có thể cân nhắc

- Tập key hoặc token có cardinality thấp, lặp lại nhiều lần.
- Parser xử lý nhiều symbol trùng lặp và cần canonical reference.
- Hệ thống có dữ liệu đo cho thấy duplicate `String` chiếm đáng kể heap.
- Cần canonicalize một tập chuỗi được kiểm soát, chẳng hạn mã trạng thái hoặc tên loại đã chuẩn hóa.

### 8.2. Trường hợp nên tránh

- Intern chuỗi tùy ý từ request, user input hoặc dữ liệu có cardinality rất lớn.
- Dùng `intern()` như một cache tổng quát không có giới hạn nghiệp vụ.
- Dùng `==` thay cho `equals()` chỉ vì một số chuỗi hiện tại đang được intern.
- Gọi `intern()` lặp lại trên đường xử lý nóng mà chưa đo CPU, allocation và contention.
- Dùng interning để che giấu thiết kế dữ liệu hoặc cache không phù hợp.

`intern()` có chi phí tra cứu và canonicalization. Một tập chuỗi lớn, liên tục thay đổi có thể làm tăng chi phí hash, cạnh tranh truy cập bảng và hoạt động GC. Ngay cả khi entry có thể được thu hồi, interning vẫn có chi phí xử lý và không phải cache có giới hạn dung lượng theo chính sách ứng dụng.

Nếu cần cache chuỗi theo nghiệp vụ, một cache có giới hạn kích thước, eviction policy và metric rõ ràng thường dễ kiểm soát hơn. Hãy đo bằng workload đại diện trước khi chọn interning.

## 9. Bài thực hành: quan sát identity và intern()

Tạo file `StringPoolDemo.java`:

```java
public class StringPoolDemo {
    public static void main(String[] args) {
        String literalA = "runtime";
        String literalB = "runtime";
        String compileTime = "run" + "time";

        String constructed = new String("runtime");
        String canonical = constructed.intern();

        String suffix = args.length == 0 ? "time" : args[0];
        String runtimeConcat = "run" + suffix;
        String runtimeCanonical = runtimeConcat.intern();

        System.out.println(literalA == literalB);       // true
        System.out.println(literalA == compileTime);    // true
        System.out.println(literalA == constructed);    // false
        System.out.println(literalA.equals(constructed)); // true
        System.out.println(literalA == canonical);      // true
        System.out.println(runtimeConcat.equals(literalA));
        System.out.println(runtimeCanonical == literalA);
    }
}
```

Biên dịch và chạy:

```bash
javac StringPoolDemo.java
java StringPoolDemo
java StringPoolDemo time
```

Quan sát:

1. Hai literal giống nhau có cùng reference.
2. Nối hai literal tạo compile-time constant và được intern.
3. `new String(...)` tạo object khác literal.
4. `equals()` trả về true dù identity khác.
5. `intern()` trả về canonical reference; phải lưu kết quả để dùng.
6. Chuỗi runtime có thể bằng nội dung với literal; `intern()` trả về canonical object của nội dung đó.

Sau đó xem bytecode:

```bash
javap -c -v StringPoolDemo
```

Tìm mục `CONSTANT_String_info`, `CONSTANT_Utf8_info`, các lệnh `ldc` và lời gọi `String.intern()`. Đối chiếu `compileTime` với `runtimeConcat` để thấy compiler xử lý literal constant khác phép nối runtime như thế nào.

## 10. Bài thực hành mở rộng: kiểm tra chia sẻ giữa hai lớp

Tạo hai lớp trong cùng package:

```java
public class StringSourceA {
    public static String value() {
        return "shared-key";
    }
}
```

```java
public class StringSourceB {
    public static String value() {
        return "shared-key";
    }
}
```

Tạo lớp kiểm tra:

```java
public class CompareSources {
    public static void main(String[] args) {
        String a = StringSourceA.value();
        String b = StringSourceB.value();

        System.out.println(a == b);      // true
        System.out.println(a.equals(b)); // true
    }
}
```

Biên dịch cả ba lớp rồi chạy. Dùng `javap -v StringSourceA` và `javap -v StringSourceB` để xác nhận mỗi class file có constant pool riêng. Sau đó giải thích vì sao hai mục constant pool riêng vẫn có thể phân giải đến cùng object interned.

## 11. Các ngộ nhận cần tránh

- **“String pool chính là constant pool của class file.”** Constant pool thuộc từng class file; intern pool cung cấp canonical String dùng chung.
- **“Mỗi mục `CONSTANT_String_info` chứa một object Java.”** Nó là mục cấu trúc tham chiếu đến dữ liệu UTF-8 trong class file.
- **“Mỗi lần chạy `ldc` tạo một String mới.”** Hằng số chuỗi được phân giải thành biểu diễn canonical.
- **“Mọi String đều tự động được intern.”** String literal và string-valued constant expression được intern; object tạo tùy ý không tự động canonicalize chỉ vì có nội dung trùng.
- **“Gọi `intern()` sẽ đổi object hiện tại.”** Phải dùng reference được trả về.
- **“`==` là cách nhanh hơn để so sánh String.”** Chỉ đúng nếu identity là yêu cầu; so sánh nội dung phải dùng `equals()`.
- **“Interned String luôn tồn tại đến hết JVM.”** Khả năng thu hồi phụ thuộc reachability và implementation; không giả định pool giữ mọi chuỗi vĩnh viễn.
- **“String pool nằm trong Metaspace trên JDK hiện đại.”** Trên HotSpot hiện đại, String object nằm trên heap; Metaspace dành cho class metadata.
- **“Intern mọi chuỗi sẽ tiết kiệm bộ nhớ.”** Cardinality lớn và chi phí tra cứu có thể khiến hiệu năng xấu đi.

## Ghi nhớ

Class-file constant pool là bảng hằng số riêng của từng lớp; runtime constant pool là biểu diễn runtime của bảng đó. String intern pool cung cấp một `String` canonical cho các literal và chuỗi được gọi `intern()`. Hai class file có constant pool riêng vẫn có thể nhận cùng object chuỗi canonical. `intern()` trả về reference canonical và không thay đổi identity của object gọi phương thức. Dùng `equals()` để so sánh nội dung; chỉ dùng `==` khi cần kiểm tra cùng object. Trên HotSpot hiện đại, String object nằm trên heap, còn `StringTable` là cấu trúc tra cứu; interning chuỗi tùy ý có cardinality lớn cần được cân nhắc bằng số liệu thực tế.
