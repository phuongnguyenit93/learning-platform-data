# invokedynamic, bootstrap method và liên kết lời gọi động

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích vì sao JVM có instruction `invokedynamic` và nó khác các lệnh gọi method truyền thống như `invokevirtual`, `invokeinterface`, `invokestatic` và `invokespecial`.
- Đọc cấu trúc `CONSTANT_InvokeDynamic` trong constant pool và attribute `BootstrapMethods` của class file.
- Mô tả vai trò của bootstrap method, `MethodHandles.Lookup`, `MethodType`, `MethodHandle` và `CallSite` trong quá trình liên kết.
- Giải thích cách lambda expression, method reference và string concatenation hiện đại sử dụng cơ chế này.
- Dùng `javap -v -c` để tìm call site, bootstrap method và các đối số liên kết trong class file.
- Chẩn đoán những lỗi thường gặp như `BootstrapMethodError`, lỗi access và lỗi không khớp kiểu method handle.

## 1. Vì sao JVM cần `invokedynamic`?

Các lệnh gọi method quen thuộc thường mô tả một cách gọi có đích tương đối rõ trong bytecode:

- `invokestatic` gọi method static được xác định bằng symbolic reference.
- `invokespecial` phục vụ một số lời gọi đặc biệt như constructor, method private và lời gọi `super`.
- `invokevirtual` gọi method instance theo cơ chế dispatch động dựa trên lớp thực tế của receiver.
- `invokeinterface` gọi method thông qua một interface.

Những cơ chế này rất phù hợp với mô hình object-oriented của Java. Tuy nhiên, các ngôn ngữ chạy trên JVM còn có thể cần những hình thức gọi linh hoạt hơn: lambda, method reference, hàm hạng nhất, dynamic language, method được chọn dựa trên ngữ cảnh runtime hoặc phép nối chuỗi cần tối ưu theo kiểu dữ liệu thực tế.

Nếu mọi tính năng như vậy đều phải chuyển thành một lớp adapter hoặc một chuỗi lời gọi reflection, compiler và runtime sẽ khó phối hợp tối ưu. JVM cần một điểm mở rộng ở cấp bytecode: compiler mô tả một call site và cung cấp một cơ chế để runtime quyết định cách liên kết call site đó.

`invokedynamic` là bytecode instruction được giới thiệu trong Java 7. Nó cho phép một lệnh gọi được liên kết thông qua **bootstrap method**. Bootstrap method nhận thông tin về lớp gọi, tên call site, kiểu method và các đối số tĩnh; sau đó trả về một `CallSite` chứa `MethodHandle` đích. JVM sử dụng đích này cho những lần thực thi call site tiếp theo.

Điểm cốt lõi là compiler không nhất thiết phải ghi sẵn một method đích cố định trong instruction. Compiler ghi một mô tả call site; bootstrap method và runtime thiết lập đích thực thi theo quy tắc mà ngôn ngữ hoặc thư viện runtime định nghĩa.

`invokedynamic` không đồng nghĩa với reflection. Cơ chế này dùng method handle và call site để liên kết lời gọi ở cấp JVM. Reflection có thể được dùng bên trong một framework hoặc bootstrap method, nhưng không phải điều kiện bắt buộc của `invokedynamic`.

## 2. Bức tranh liên kết một call site

Một call site `invokedynamic` có thể được hình dung qua ba giai đoạn:

1. **Compiler tạo mô tả:** bytecode chứa instruction `invokedynamic`; constant pool có entry `CONSTANT_InvokeDynamic`; class file có attribute `BootstrapMethods` mô tả bootstrap method và các đối số tĩnh.
2. **JVM liên kết:** khi instruction cần được thực thi lần đầu, JVM phân giải entry và gọi bootstrap method. Bootstrap method tạo hoặc chọn một `CallSite` có target method handle phù hợp.
3. **JVM thực thi:** các lần gọi sau sử dụng target của `CallSite`. Target có thể cố định hoặc thay đổi tùy loại call site.

```mermaid
flowchart TD
    A[Compiler tao bytecode invokedynamic] --> B[CONSTANT_InvokeDynamic trong constant pool]
    B --> C[BootstrapMethods attribute]
    C --> D[JVM resolve call site]
    D --> E[Goi bootstrap method]
    E --> F[CallSite voi MethodHandle target]
    F --> G[invokedynamic duoc thuc thi]
    G --> H[CallSite target xu ly loi goi]
    H --> I{Target co thay doi?}
    I -->|Khong| H
    I -->|Co| J[Cap nhat target theo loai CallSite]
    J --> H
```

Bootstrap method thường được gọi khi call site được resolve, không nhất thiết ngay tại thời điểm class được nạp. Việc liên kết có thể diễn ra theo kiểu lazy: ứng dụng chỉ chạm đến instruction nào thì JVM mới cần resolve instruction đó. Vì vậy, một lỗi bootstrap có thể chỉ xuất hiện khi một nhánh code lần đầu được chạy.

Mỗi instruction `invokedynamic` trong class file xác định một call site riêng. Hai instruction có cùng tên và descriptor vẫn có thể dùng bootstrap method, đối số tĩnh hoặc target khác nhau. Không nên hiểu rằng một bootstrap method chỉ chạy một lần cho toàn bộ class hoặc toàn bộ ứng dụng.

## 3. Cấu trúc class file liên quan

### 3.1. `CONSTANT_InvokeDynamic` trong constant pool

`invokedynamic` sử dụng entry có tag `CONSTANT_InvokeDynamic` (tag 18). Cấu trúc chính của entry gồm:

```text
CONSTANT_InvokeDynamic_info {
    u1 tag;                         // 18
    u2 bootstrap_method_attr_index;
    u2 name_and_type_index;
}
```

Hai chỉ mục có vai trò khác nhau:

- `bootstrap_method_attr_index` chọn một mục trong mảng `bootstrap_methods` của attribute `BootstrapMethods` ở cấp class. Chỉ mục này bắt đầu từ 0.
- `name_and_type_index` trỏ đến entry `CONSTANT_NameAndType`, chứa tên call site và descriptor của call site.

Tên call site là tên mà bootstrap method nhận được. Nó thường tương ứng với tên method của functional interface trong lambda, nhưng về bản chất JVM không bắt buộc tên này phải là tên một method đã tồn tại trong class gọi.

Descriptor là method descriptor theo quy tắc JVM. Nó mô tả các kiểu tham số được truyền vào call site và kiểu kết quả. Ví dụ:

```text
()Ljava/lang/Runnable;
```

Descriptor này mô tả call site không nhận đối số và trả về một `Runnable`. Với lambda có capture, descriptor có thể chứa các kiểu dữ liệu được capture như tham số đầu vào của call site.

### 3.2. Instruction `invokedynamic`

Trong bytecode, instruction có dạng:

```text
invokedynamic indexbyte1 indexbyte2 0 0
```

Hai byte đầu tạo thành chỉ mục 16 bit đến constant pool entry `CONSTANT_InvokeDynamic`. Hai byte cuối được dành riêng và phải bằng 0 trong định dạng instruction này.

Khi thực thi instruction, JVM lấy các đối số theo descriptor từ operand stack, gọi target của call site với các đối số đó, tiêu thụ các giá trị đầu vào và đẩy giá trị trả về lên operand stack nếu descriptor có kiểu trả về khác `void`.

Điểm đáng chú ý: instruction không chứa trực tiếp địa chỉ method máy hay một con trỏ đến implementation cụ thể. Nó trỏ đến metadata mô tả call site; quá trình liên kết tạo ra target method handle.

### 3.3. Attribute `BootstrapMethods`

`BootstrapMethods` là class-level attribute được thêm cùng cơ chế `invokedynamic`. Nó lưu danh sách bootstrap method và các đối số tĩnh được truyền cho bootstrap method tương ứng.

Cấu trúc khái quát:

```text
BootstrapMethods_attribute {
    u2 attribute_name_index;
    u4 attribute_length;
    u2 num_bootstrap_methods;
    {
        u2 bootstrap_method_ref;
        u2 num_bootstrap_arguments;
        u2 bootstrap_arguments[num_bootstrap_arguments];
    } bootstrap_methods[num_bootstrap_methods];
}
```

Trong đó:

- `bootstrap_method_ref` trỏ đến entry `CONSTANT_MethodHandle` mô tả bootstrap method sẽ được gọi.
- `num_bootstrap_arguments` cho biết số đối số tĩnh.
- `bootstrap_arguments[]` chứa các chỉ mục constant pool của những giá trị tĩnh được truyền vào bootstrap method.

Đối số tĩnh có thể là các kiểu constant pool được JVMS cho phép, chẳng hạn chuỗi, kiểu lớp, số nguyên, số thực, method handle, method type và một số dạng constant động tùy phiên bản class file. Chúng là dữ liệu liên kết được ghi trong class file, không phải các đối số runtime của từng lần gọi `invokedynamic`.

Ví dụ, bootstrap method của lambda có thể nhận `MethodType` mô tả method abstract của functional interface, một `MethodHandle` trỏ đến implementation method và `MethodType` mô tả kiểu đã instantiate. Các giá trị này được lưu trong constant pool và được liệt kê trong `BootstrapMethods`.

### 3.4. Phiên bản class file

`invokedynamic` và attribute `BootstrapMethods` được giới thiệu với class file major version 51, tương ứng Java 7. Một JVM cũ hơn Java 7 không hỗ trợ cơ chế này. Class file dùng `invokedynamic` cần có phiên bản phù hợp và runtime phải hiểu các cấu trúc liên quan.

Các mốc liên quan:

| Java release | Major version | Ghi chú |
|---:|---:|---|
| Java 7 | 51 | Có `invokedynamic` và `BootstrapMethods` |
| Java 8 | 52 | `javac` dùng cơ chế này cho lambda và method reference |
| Java 9 | 53 | String concatenation do `javac` phát sinh thường dùng `StringConcatFactory` |
| Java 11 | 55 | Có thêm dynamic constant `CONSTANT_Dynamic` (tag 17), dùng bootstrap linkage cho constant |

Không nên nhầm `CONSTANT_InvokeDynamic` với `CONSTANT_Dynamic`. `invokedynamic` liên kết một lời gọi method; dynamic constant (`condy`) liên kết một giá trị constant có thể được tính hoặc tạo tại runtime. Cả hai có thể dùng bootstrap method và `BootstrapMethods`, nhưng cấu trúc constant pool và kết quả bootstrap khác nhau.

## 4. Bootstrap method: điểm mở rộng của runtime

### 4.1. Bootstrap method nhận những gì?

Bootstrap method được JVM gọi với ba đối số nền tảng:

1. `MethodHandles.Lookup caller`: đối tượng lookup đại diện cho ngữ cảnh lớp đang thực hiện call site. Nó mang quyền truy cập theo quy tắc access control của JVM.
2. `String name`: tên call site lấy từ `CONSTANT_NameAndType`.
3. `MethodType type`: kiểu tham số và kiểu trả về của call site.

Sau ba đối số này là những đối số tĩnh được khai báo trong `BootstrapMethods` attribute. Bootstrap method phải trả về một đối tượng `CallSite` phù hợp với kiểu method được mô tả.

Một bootstrap method điển hình có dạng:

```java
static CallSite bootstrap(
        MethodHandles.Lookup caller,
        String name,
        MethodType type) throws Throwable {
    // Tim hoac tao MethodHandle co kieu phu hop.
    MethodHandle target = ...;
    return new ConstantCallSite(target);
}
```

Đây là chữ ký minh họa cho call site không có đối số tĩnh. Khi có bootstrap arguments, method còn nhận các tham số tương ứng sau ba tham số bắt buộc. Bootstrap method thường là method static, nhưng điều quan trọng với JVM là entry `CONSTANT_MethodHandle` phải xác định được một bootstrap method có kiểu gọi và kết quả phù hợp theo đặc tả.

### 4.2. `MethodHandles.Lookup`

`Lookup` cho phép bootstrap method tìm hoặc tạo method handle trong phạm vi quyền truy cập của lớp gọi. Nó có thể được dùng để tìm method, constructor hoặc field handle.

Ví dụ:

```java
MethodHandle target = caller.findStatic(
        MathOps.class,
        "doubleValue",
        MethodType.methodType(int.class, int.class)
);
```

Đoạn này tìm method static `doubleValue(int)` trả về `int`. Việc tìm thành công phụ thuộc method tồn tại, descriptor khớp và quyền truy cập cho phép. Nếu bootstrap method cố truy cập một member không được phép, quá trình liên kết có thể thất bại.

Không nên xem `Lookup` là một quyền truy cập toàn cục. Nó được tạo theo ngữ cảnh caller và giới hạn bởi các quy tắc truy cập của JVM. Bootstrap method cần xử lý đúng quyền truy cập thay vì giả định có thể gọi mọi method private của mọi class.

### 4.3. `MethodType` và `MethodHandle`

`MethodType` mô tả chính xác kiểu của một lời gọi: kiểu trả về và danh sách kiểu tham số. `MethodHandle` là đối tượng đại diện cho một khả năng gọi method, constructor, getter/setter hoặc một thao tác được hỗ trợ khác.

Một method handle có kiểu:

```text
(int, int)int
```

nghĩa là nhận hai tham số `int` và trả về `int`. Nếu call site có descriptor `(II)I`, target phải có kiểu phù hợp chính xác với kiểu call site khi được cài vào `CallSite`. Bootstrap method có thể dùng `asType()` hoặc các combinator để tạo target có kiểu cuối cùng đúng yêu cầu.

`MethodHandle.invokeExact()` và `MethodHandle.invoke()` là các API signature-polymorphic. Chúng thường xuất hiện dưới dạng lời gọi có descriptor đặc biệt trong bytecode và được JVM xử lý theo quy tắc riêng. Chúng không phải instruction `invokedynamic`; đây là một cơ chế khác trong thư viện `java.lang.invoke`.

### 4.4. Vì sao target phải khớp kiểu call site?

Giả sử descriptor của call site là:

```text
(int, int)int
```

Nếu bootstrap method trả về `CallSite` có target nhận `(String)String`, target đó không thể được dùng cho instruction này. JVM cần đảm bảo các giá trị trên operand stack có thể được chuyển cho target theo đúng descriptor. Bootstrap method phải xây dựng hoặc chuyển đổi method handle trước khi tạo call site.

Một ví dụ chuyển đổi:

```java
MethodHandle raw = caller.findStatic(
        MathOps.class,
        "doubleValue",
        MethodType.methodType(long.class, long.class)
);

MethodHandle adapted = raw.asType(
        MethodType.methodType(long.class, int.class)
);
```

`asType()` tạo method handle thích nghi với kiểu được yêu cầu nếu các chuyển đổi kiểu được hỗ trợ. Nó không thể biến mọi cặp kiểu tùy ý thành tương thích; nếu chuyển đổi không hợp lệ, thao tác có thể thất bại bằng lỗi kiểu.

## 5. `CallSite` và các loại liên kết

Bootstrap method trả về một `CallSite`. CallSite gắn một method handle target với một call site `invokedynamic`. JVM thực thi target này khi instruction được gọi.

Java cung cấp một số loại `CallSite` phổ biến:

| Loại | Đặc tính | Trường hợp sử dụng |
|---|---|---|
| `ConstantCallSite` | Target không thay đổi sau khi tạo | Liên kết một lần và giữ implementation ổn định |
| `MutableCallSite` | Target có thể được thay đổi bằng `setTarget()` | Runtime cần đổi implementation theo trạng thái hoặc chiến lược |
| `VolatileCallSite` | Target thay đổi với ngữ nghĩa visibility mạnh hơn thông qua volatile semantics | Cần cập nhật target và quan sát thay đổi giữa các thread |

Với `MutableCallSite`, việc cập nhật target không tự động bảo đảm mọi thread khác quan sát ngay thay đổi. API `MutableCallSite.syncAll()` có thể được dùng để đồng bộ hóa việc công bố target mới. `VolatileCallSite` cung cấp semantics volatile cho target, đổi lại có thể có chi phí khác. Việc chọn loại nào phụ thuộc yêu cầu của runtime.

Ví dụ khái niệm:

```java
MutableCallSite site = new MutableCallSite(
        MethodType.methodType(int.class, int.class)
);

site.setTarget(firstTarget);

// Khi runtime can thay implementation:
site.setTarget(secondTarget);
MutableCallSite.syncAll(new MutableCallSite[] { site });
```

Đoạn này minh họa khả năng thay target; một bootstrap method thực tế còn cần tạo method handle đúng kiểu và trả về `site` cho JVM.

Một call site mutable có thể hỗ trợ inline cache: ban đầu target kiểm tra một số điều kiện như kiểu receiver hoặc trạng thái runtime; nếu điều kiện thường gặp, target được cập nhật để xử lý nhanh trường hợp đó. Khi giả định không còn đúng, call site có thể chuyển sang target tổng quát hơn hoặc xây dựng lại chiến lược dispatch.

## 6. Lambda expression và method reference

### 6.1. Lambda được biên dịch như thế nào?

Từ Java 8, `javac` thường dùng `invokedynamic` để tạo implementation cho lambda expression và method reference. Bootstrap method thường là `java.lang.invoke.LambdaMetafactory.metafactory()` hoặc biến thể `altMetafactory()`.

Ví dụ:

```java
import java.util.function.IntUnaryOperator;

public class LambdaExample {
    static int triple(int value) {
        return value * 3;
    }

    static IntUnaryOperator operation() {
        return value -> value * 3;
    }

    static IntUnaryOperator reference() {
        return LambdaExample::triple;
    }
}
```

Compiler cần tạo một object có thể được dùng như `IntUnaryOperator`. Bytecode thường có instruction `invokedynamic` tại vị trí tạo lambda hoặc method reference. Bootstrap method của `LambdaMetafactory` nhận thông tin về:

- Ngữ cảnh lookup của lớp gọi.
- Tên method abstract của functional interface, ở đây là `applyAsInt`.
- Kiểu factory call site, mô tả các giá trị capture và kiểu functional interface được trả về.
- Kiểu method abstract của functional interface.
- Method handle trỏ đến implementation method.
- Kiểu method đã instantiate sau khi áp dụng các quy tắc generic và chuyển đổi kiểu.

Từ thông tin này, runtime tạo một implementation phù hợp với functional interface. Khi ứng dụng gọi `applyAsInt()`, implementation chuyển lời gọi đến method handle đã được liên kết.

### 6.2. Lambda capture và non-capturing lambda

Lambda không capture biến bên ngoài:

```java
IntUnaryOperator triple = value -> value * 3;
```

Call site factory có thể không cần đối số capture. Runtime có thể tái sử dụng một instance cho lambda không capture, nhưng ứng dụng không nên phụ thuộc vào identity hoặc giả định mọi lần đánh giá lambda đều trả về cùng một object.

Lambda capture biến:

```java
static IntUnaryOperator add(int offset) {
    return value -> value + offset;
}
```

Ở đây `offset` được capture. Descriptor của factory call site thường nhận giá trị `int` và trả về một `IntUnaryOperator`. Khi thực thi `invokedynamic`, giá trị `offset` hiện tại được truyền vào call site; runtime tạo hoặc lấy implementation mang theo giá trị capture đó.

Biến local được capture phải là final hoặc effectively final theo quy tắc ngôn ngữ Java. Điều đó không có nghĩa object được capture trở thành immutable. Nếu biến capture là tham chiếu đến object mutable, lambda vẫn có thể quan sát và thay đổi object đó theo quy tắc chia sẻ thông thường.

### 6.3. `metafactory` và `altMetafactory`

`LambdaMetafactory.metafactory()` xử lý trường hợp tiêu chuẩn: tạo implementation của một functional interface từ method handle implementation và các kiểu method liên quan.

`altMetafactory()` hỗ trợ các trường hợp mở rộng như:

- Functional interface implementation cần triển khai thêm marker interface.
- Cần tạo bridge method để đáp ứng các kiểu method khác nhau sau type erasure.
- Lambda cần khả năng serializable theo cơ chế được yêu cầu.

Không nên suy luận rằng mọi lambda luôn tạo một class file riêng như anonymous inner class truyền thống. Cơ chế runtime và cách tối ưu có thể khác nhau theo JDK. Khi cần biết compiler thực tế đã phát sinh gì, hãy kiểm tra bytecode bằng `javap`.

## 7. String concatenation và `StringConcatFactory`

Trước Java 9, `javac` thường chuyển phép nối chuỗi thành chuỗi thao tác `StringBuilder` hoặc cơ chế tương tự. Từ Java 9, compiler hiện đại thường phát sinh `invokedynamic` cho phép nối chuỗi và dùng bootstrap method của `java.lang.invoke.StringConcatFactory`.

Ví dụ:

```java
public class MessageExample {
    static String message(int id, String name) {
        return "id=" + id + ", name=" + name;
    }
}
```

Thay vì bắt buộc tạo chuỗi lệnh `new StringBuilder`, `append`, `toString` trong bytecode, compiler có thể mô tả phép nối thành một call site. Bootstrap method của `StringConcatFactory` nhận tên, kiểu call site và các đối số tĩnh như recipe cùng hằng số phụ trợ. Runtime tạo target phù hợp với kiểu tham số thực tế.

Recipe mô tả vị trí các giá trị động và hằng số trong chuỗi kết quả. Nhờ biết kiểu và số lượng tham số tại call site, runtime có thể chọn chiến lược nối chuỗi phù hợp. Cách triển khai chi tiết là việc của JDK; ứng dụng nên quan tâm kết quả ngữ nghĩa của phép nối chuỗi, không phụ thuộc vào dạng bytecode cụ thể.

`StringConcatFactory` là một ví dụ quan trọng cho thấy `invokedynamic` không chỉ phục vụ lambda. Nó cung cấp một cơ chế để compiler chuyển mô tả phép toán cho runtime, giúp runtime có cơ hội tối ưu dựa trên kiểu và ngữ cảnh thực thi.

## 8. `invokedynamic` trong dynamic language và framework

Một ngôn ngữ động chạy trên JVM có thể cho phép method được chọn dựa trên kiểu runtime, overload resolution linh hoạt hoặc thuộc tính của object. Bootstrap method có thể tạo một call site tổng quát lúc đầu, sau đó cập nhật target khi biết thêm thông tin về các kiểu thường xuất hiện.

Ví dụ khái niệm: một call site `add` có thể nhận hai đối số kiểu `Object`. Bootstrap method chọn một target có thể cộng số nguyên, cộng số thực hoặc nối chuỗi tùy kiểu thực tế. Khi đã quan sát một kiểu phổ biến, runtime có thể cài target chuyên biệt để giảm chi phí dispatch. Nếu gặp kiểu khác, target có thể chuyển sang nhánh tổng quát hoặc cập nhật inline cache.

Đây là cơ chế hữu ích cho dynamic language runtime, DSL, ngôn ngữ scripting, hệ thống interop và framework cần tạo hành vi lời gọi linh hoạt. Bootstrap method có thể áp dụng quy tắc của ngôn ngữ nguồn, kiểm tra quyền truy cập, chọn overload hoặc xây dựng adapter.

Tuy nhiên, `invokedynamic` không tự động làm mọi dynamic language nhanh. Hiệu năng còn phụ thuộc chất lượng bootstrap, cách quản lý call site, tính ổn định của kiểu runtime, khả năng tối ưu của JIT và mức độ polymorphic của call site.

## 9. Phân biệt liên kết với các cơ chế gọi khác

| Cơ chế | Cách xác định target | Điểm đáng chú ý |
|---|---|---|
| `invokestatic` | Symbolic reference đến method static | Không cần receiver object |
| `invokespecial` | Symbolic reference theo ngữ nghĩa gọi đặc biệt | Dùng cho constructor, private method và một số lời gọi `super` |
| `invokevirtual` | Symbolic reference kết hợp kiểu thực tế của receiver | Dispatch theo class hierarchy |
| `invokeinterface` | Symbolic reference qua interface và kiểu receiver | Dispatch theo triển khai interface |
| `invokedynamic` | Bootstrap method thiết lập `CallSite` và target `MethodHandle` | Runtime có thể định nghĩa chiến lược liên kết riêng cho call site |
| `MethodHandle.invokeExact()` | Gọi method handle đang có | API signature-polymorphic; không phải opcode `invokedynamic` |
| Reflection | Tra cứu và gọi qua API reflection | Có thể kiểm tra metadata và access; là cơ chế thư viện khác |

`invokevirtual` cũng là dynamic dispatch, nhưng nó theo quy tắc method dispatch của JVM dựa trên receiver và class hierarchy. `invokedynamic` mở rộng hơn: bootstrap method quyết định cách tạo target cho call site. Hai cơ chế đều có thể có lựa chọn runtime, nhưng nguồn gốc và quy tắc liên kết khác nhau.

## 10. Đọc `invokedynamic` bằng `javap`

`javap -c -v` hiển thị bytecode, constant pool và attribute. Đây là cách thực tế để xác nhận compiler đã phát sinh call site nào và bootstrap method nào được dùng.

### 10.1. Biên dịch ví dụ

Lưu đoạn sau vào `LambdaExample.java`:

```java
import java.util.function.IntUnaryOperator;

public class LambdaExample {
    static int triple(int value) {
        return value * 3;
    }

    static IntUnaryOperator make(int offset) {
        return value -> value + offset;
    }

    static String label(int id, String name) {
        return "id=" + id + ", name=" + name;
    }
}
```

Biên dịch bằng JDK 17 trở lên:

```bash
javac -d out LambdaExample.java
```

Sau đó xem class file:

```bash
javap -classpath out -c -v LambdaExample
```

### 10.2. Những dấu hiệu cần tìm

Trong output, tìm các mục sau:

```text
InvokeDynamic
invokedynamic
BootstrapMethods:
java/lang/invoke/LambdaMetafactory.metafactory
java/lang/invoke/StringConcatFactory.makeConcatWithConstants
```

Tên chính xác, chỉ mục constant pool, offset instruction và số lượng bootstrap entry phụ thuộc phiên bản JDK và cách compiler biên dịch. Các dòng trên là dấu hiệu cần tìm, không phải output cố định cho mọi phiên bản.

Khi đọc một entry `InvokeDynamic`, hãy lần theo:

1. Instruction `invokedynamic` trỏ đến chỉ mục constant pool nào.
2. Entry đó dùng bootstrap method index nào.
3. `NameAndType` cho biết tên và descriptor call site ra sao.
4. Mục tương ứng trong `BootstrapMethods` trỏ đến method handle nào.
5. Những bootstrap arguments tĩnh nào được truyền vào, ví dụ implementation method handle hoặc recipe nối chuỗi.

Một đoạn output minh họa có thể có dạng:

```text
BootstrapMethods:
  0: #... REF_invokeStatic java/lang/invoke/LambdaMetafactory.metafactory
    Method arguments:
      #... (I)I
      #... REF_invokeStatic LambdaExample.lambda$make$0:(II)I
      #... (I)I
  1: #... REF_invokeStatic java/lang/invoke/StringConcatFactory.makeConcatWithConstants
    Method arguments:
      #... "id=\u0001, name=\u0001"
```

Đây là ví dụ mô phỏng cách trình bày. Chỉ số `#...`, tên method tổng hợp của lambda và recipe cụ thể có thể khác giữa các JDK.

### 10.3. Đọc descriptor của lambda capture

Trong ví dụ `make(int offset)`, lambda sử dụng `offset` từ phạm vi bên ngoài. Call site factory có thể có descriptor tương tự:

```text
(I)Ljava/util/function/IntUnaryOperator;
```

Nó nhận `offset` kiểu `int` và trả về một `IntUnaryOperator`. Implementation method tổng hợp có thể có descriptor nhận cả `offset` lẫn giá trị đầu vào của `applyAsInt`. Đây là cách compiler biểu diễn dữ liệu capture; không nên nhầm descriptor factory call site với descriptor của method abstract trong functional interface.

## 11. Lỗi liên kết và cách chẩn đoán

### 11.1. `BootstrapMethodError`

`BootstrapMethodError` cho biết JVM không thể hoàn tất quá trình liên kết một dynamic call site hoặc dynamic constant. Nguyên nhân thường nằm trong bootstrap method hoặc dữ liệu mà bootstrap method sử dụng.

Một số tình huống:

- Bootstrap method ném exception trong lúc thực thi.
- Bootstrap method trả về `null` hoặc kết quả không đúng loại `CallSite`.
- Target method handle không có kiểu tương thích với descriptor của call site.
- Bootstrap arguments không đúng kiểu hoặc không đúng thứ tự mà bootstrap method mong đợi.
- Bootstrap method không thể tìm thấy implementation method hoặc không có quyền truy cập member cần thiết.
- Class file có metadata liên kết không nhất quán hoặc bị tạo sai bởi bytecode generator.

Khi gặp lỗi, hãy đọc cả `BootstrapMethodError` lẫn `Caused by`. Exception bên trong thường chỉ ra bootstrap method nào thất bại, lỗi tìm method, lỗi access hay lỗi chuyển đổi kiểu.

### 11.2. Lỗi kiểu method handle

Một lỗi phổ biến là call site yêu cầu một descriptor nhưng bootstrap method tạo target có kiểu khác. Ví dụ call site yêu cầu `(int)int`, trong khi target nhận `(String)String`. Cần kiểm tra:

- Descriptor trong `CONSTANT_InvokeDynamic`.
- Kiểu `MethodType` bootstrap method nhận được.
- Kiểu thực tế của `MethodHandle` target.
- Các chuyển đổi kiểu được tạo bằng `asType()` hoặc combinator.

Hãy làm cho target có đúng kiểu trước khi tạo `ConstantCallSite` hoặc cập nhật `MutableCallSite`. Không nên trông chờ JVM tự đoán cách chuyển đổi tùy ý.

### 11.3. Lỗi access hoặc thiếu method

Nếu bootstrap method dùng `Lookup.findStatic()`, `findVirtual()` hoặc API tương tự, lỗi có thể xuất hiện do method không tồn tại, descriptor sai hoặc quyền truy cập không đủ. Kiểm tra class loader, module boundary và access context của `Lookup`.

Một thư viện runtime được build với phiên bản API khác cũng có thể khiến bootstrap method không tìm được method mong đợi. Trong trường hợp này, cần xác nhận JAR thực sự được nạp và phiên bản thư viện trong runtime.

### 11.4. Class file sai cấu trúc hoặc sai phiên bản

Nếu class file được sinh thủ công hoặc được transform bởi agent, hãy kiểm tra:

- `CONSTANT_InvokeDynamic` có đúng tag và đủ trường hay không.
- `bootstrap_method_attr_index` có nằm trong phạm vi mảng `bootstrap_methods` hay không.
- `name_and_type_index` có trỏ đến entry hợp lệ không.
- `BootstrapMethods` có đúng độ dài và các chỉ mục bootstrap argument có hợp lệ không.
- Instruction có trỏ đến đúng loại constant pool entry và hai byte dành riêng bằng 0 không.
- Major version có tương thích với runtime không.

Lỗi cấu trúc có thể dẫn đến `ClassFormatError` hoặc lỗi xác minh/liên kết khác tùy vi phạm. Đừng mặc định mọi lỗi có chữ “bootstrap” đều là lỗi logic trong lambda.

### 11.5. Quy trình điều tra nhanh

1. Lấy stack trace đầy đủ và xác định call site hoặc lớp gây lỗi.
2. Dùng `javap -c -v` trên đúng class file đang được runtime nạp.
3. Tìm instruction `invokedynamic`, constant pool entry và mục `BootstrapMethods` tương ứng.
4. Kiểm tra bootstrap method handle, bootstrap arguments, descriptor và quyền truy cập.
5. Đọc exception trong `Caused by`; nếu bootstrap method gọi thư viện khác, xác minh phiên bản JAR và class loader.
6. Nếu bytecode được sinh hoặc biến đổi tự động, kiểm tra lại artifact sau bước transform thay vì chỉ xem file từ compiler ban đầu.
7. Chạy lại bằng cùng JDK, classpath/module path và tham số runtime của môi trường gặp lỗi.

## 12. Tác động đến hiệu năng và JIT

`invokedynamic` tạo một điểm liên kết linh hoạt, nhưng không có nghĩa mỗi lần gọi đều phải chạy lại bootstrap method. Bootstrap method được sử dụng để thiết lập call site khi liên kết; những lần thực thi tiếp theo sử dụng target của call site.

JIT có thể quan sát target và kiểu thực tế tại call site để tối ưu. Nếu call site ổn định, runtime có thể inline target hoặc tối ưu các bước trung gian. Nếu call site thường xuyên thay target hoặc nhận nhiều kiểu khác nhau, tối ưu có thể phức tạp hơn và cần guard hoặc đường thực thi tổng quát.

Khi đánh giá hiệu năng, hãy đo trong điều kiện warm-up phù hợp và quan sát bằng JFR hoặc công cụ profiling. Không nên kết luận `invokedynamic` chậm hơn `invokevirtual` hoặc reflection chỉ từ tên instruction. Kết quả phụ thuộc target, độ ổn định của call site, khả năng inline, workload và phiên bản JVM.

Với `MutableCallSite`, việc thay target có thể ảnh hưởng đến giả định tối ưu của JIT. Runtime cần cân nhắc cách công bố target và chi phí invalidation hoặc deoptimization khi chiến lược liên kết thay đổi. Đây là một lý do để chỉ dùng call site mutable khi hành vi runtime thực sự cần thay đổi.

## 13. Liên hệ với các chủ đề JVM runtime khác

- **Class loading và linking:** `invokedynamic` dựa trên constant pool và `BootstrapMethods` của class file; bootstrap method được resolve trong quá trình liên kết call site.
- **Bytecode verification:** instruction và descriptor phải tuân thủ định dạng class file và quy tắc kiểu của JVM.
- **JIT compilation:** target ổn định có thể được tối ưu, inline hoặc chuyên biệt hóa theo profile runtime.
- **Memory:** lambda capture có thể giữ tham chiếu đến object; nếu call site hoặc object lambda sống lâu, những tham chiếu đó có thể kéo dài vòng đời object.
- **Class loader:** bootstrap method và method handle có thể giữ tham chiếu đến class hoặc class loader; cần chú ý khi xây dựng plugin system hoặc runtime nạp class động.
- **Thread:** `MutableCallSite` và `VolatileCallSite` có semantics công bố target khác nhau; cập nhật target phải tuân thủ API đồng bộ tương ứng.
- **JFR và chẩn đoán:** JFR có thể hỗ trợ quan sát class loading, compilation và hành vi thread quanh thời điểm call site được sử dụng.

## 14. Tự kiểm tra sau bài học

1. `invokedynamic` khác `invokevirtual` ở điểm nào trong cách xác định target?
2. `CONSTANT_InvokeDynamic` lưu hai chỉ mục nào và mỗi chỉ mục có ý nghĩa gì?
3. `BootstrapMethods` chứa thông tin gì? Vì sao bootstrap arguments tĩnh khác các đối số được truyền trên operand stack mỗi lần gọi?
4. Ba đối số nền tảng mà JVM truyền cho bootstrap method là gì?
5. Vì sao target `MethodHandle` phải có kiểu phù hợp với descriptor của `CallSite`?
6. Phân biệt `ConstantCallSite`, `MutableCallSite` và `VolatileCallSite`.
7. Lambda capture biến `offset` được biểu diễn như thế nào trong descriptor của factory call site?
8. Vì sao `BootstrapMethodError` cần được đọc cùng exception trong phần `Caused by`?
9. Dùng `javap -c -v` để tìm bootstrap method của một lambda hoặc phép nối chuỗi trong class file của bạn.
10. Vì sao không thể kết luận `invokedynamic` luôn chậm hoặc luôn nhanh hơn các lệnh gọi khác?

## Ghi nhớ

`invokedynamic` cho phép JVM liên kết một lời gọi thông qua bootstrap method. Class file mô tả call site bằng `CONSTANT_InvokeDynamic` và `BootstrapMethods`; bootstrap method nhận `Lookup`, tên, `MethodType` cùng các đối số tĩnh rồi trả về `CallSite` chứa target `MethodHandle` đúng kiểu. JVM resolve call site khi cần và sử dụng target cho các lần gọi tiếp theo. Cơ chế này là nền tảng cho lambda, method reference, string concatenation hiện đại và nhiều dynamic language runtime. Khi chẩn đoán, hãy lần theo instruction, constant pool, bootstrap arguments, descriptor và nguyên nhân gốc trong `BootstrapMethodError` bằng `javap -c -v` và stack trace.
