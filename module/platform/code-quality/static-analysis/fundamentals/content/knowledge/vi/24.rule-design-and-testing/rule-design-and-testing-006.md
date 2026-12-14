# Kiểm tra kiểu trùng tên, overload, generic, kế thừa và alias

## Mục tiêu học tập

Trong phân tích tĩnh, một quy tắc tìm lỗi có thể hoạt động đúng với ví dụ đơn giản nhưng báo sai khi dự án dùng **hai lớp trùng tên**, **các phương thức overload**, **generic type**, **kế thừa/override** hoặc **nhiều tham chiếu trỏ cùng một object** (*alias*). Những trường hợp này rất phổ biến trong Java, nơi cùng một chuỗi tên method chưa đủ để xác định lời gọi, kiểu khai báo chưa chắc là kiểu runtime, và một thao tác sao chép collection chưa chắc sao chép các phần tử.

Bài thuộc chương **Thiết kế và kiểm thử luật** trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là biết thiết kế một bug pattern có **ngữ nghĩa rõ ràng**, chuyển nó thành kiểm tra trên AST/symbol hoặc bytecode/dataflow, rồi dùng các ca kiểm thử phản ví dụ để đánh giá false positive/false negative trước khi đưa rule vào IDE, build hoặc CI.

Sau bài học, bạn có thể:

1. Phân biệt **simple name**, **tên kiểu đầy đủ (fully qualified name)** và **symbol identity** khi có lớp/phương thức trùng tên.
2. Phân giải **overload** theo kiểu tham số tại compile time, phân biệt với **override/dynamic dispatch** tại runtime.
3. Giải thích cách **type erasure**, raw types, wildcards, generic bounds và bridge methods ảnh hưởng cách viết rule.
4. Dùng khái niệm **points-to, alias, escape, heap read/write** để phát hiện việc trả hoặc lưu trực tiếp tham chiếu mutable.
5. Thiết kế một rule minh họa kiểm tra **lộ mảng byte[]** với các trường hợp đúng, sai và chưa thể kết luận.
6. Tạo ma trận fixture gồm positive, negative, boundary và metamorphic tests; kiểm tra rule sau refactor và khi đổi compiler/classpath.
7. Báo rõ giới hạn detector để không lẫn “không có finding” với “đã chứng minh an toàn”.

## 1. Bài toán xuyên suốt: không để lộ trạng thái mutable của object

Ta sẽ phát triển một rule học thuật tên **EXPOSE_MUTABLE_BYTES**. Đây là **tên do bài học đặt ra**, không phải bug pattern ID được bảo đảm có trong SpotBugs, Error Prone hay bất kỳ công cụ cụ thể nào.

**Chính sách mẫu:** với các lớp ứng dụng được đánh dấu là cần bao đóng dữ liệu, phát hiện những đường có thể:

- **OUT — đi ra:** một method trả trực tiếp hoặc gián tiếp **chính mảng byte[] thuộc trạng thái nội bộ** cho caller; hoặc
- **IN — đi vào:** một constructor/method giữ **tham chiếu byte[] do caller cung cấp** trong field nội bộ mà không tạo bản sao.

Hai trường hợp có chung nguy cơ: người ngoài giữ được alias của một vùng nhớ mutable bên trong object. Rule này **không** cố chứng minh deep immutability của mọi kiểu Java, không tự đánh giá toàn bộ thiết kế ownership và không coi mọi getter mảng là lỗi.

### 1.1. Ví dụ dương tính rõ ràng

Tệp `LeakyBuffer.java`:

```java
package example.rulelab;

import java.util.Objects;

public final class LeakyBuffer {
    private final byte[] data;

    public LeakyBuffer(byte[] input) {
        this.data = Objects.requireNonNull(input, "input");
        // IN: field giữ nguyên reference mà caller đã truyền vào.
    }

    public byte[] bytes() {
        return data;
        // OUT: trả trực tiếp reference của mảng nội bộ.
    }
}
```

Mặc dù field có modifier `private final`, **chỉ tham chiếu field là không được gán lại**, còn từng phần tử mảng vẫn sửa được:

```java
byte[] original = {10, 20};
LeakyBuffer box = new LeakyBuffer(original);

original[0] = 99;           // Đổi mảng nằm trong box qua alias đầu vào.
box.bytes()[1] = 77;        // Đổi mảng nằm trong box qua alias đầu ra.

System.out.println(box.bytes()[0]); // 99
System.out.println(box.bytes()[1]); // 77
```

Ở đây có hai con đường gây hỏng bao đóng, tương ứng hai rule con **IN** và **OUT**. Nếu chỉ sửa getter nhưng không sửa constructor, người có `original` vẫn thay được trạng thái bên trong.

### 1.2. Ví dụ âm tính cần công nhận

Tệp `DefensiveBuffer.java`:

```java
package example.rulelab;

import java.util.Objects;

public final class DefensiveBuffer {
    private final byte[] data;

    public DefensiveBuffer(byte[] input) {
        this.data = Objects.requireNonNull(input, "input").clone();
    }

    public byte[] bytes() {
        return data.clone();
    }
}
```

Với mảng **một chiều kiểu phần tử primitive `byte`**, `clone()` tạo một mảng mới có giá trị phần tử giống mảng nguồn nhưng không cùng identity. Caller sửa `input` hoặc mảng trả về không sửa được `data` nội bộ qua hai đường đó.

**Phạm vi kết luận:** đây chỉ là bài toán alias mảng `byte[]`. Với mảng object hoặc mảng nhiều chiều, clone thường **shallow** và không sao chép sâu đối tượng/phần tử lồng nhau; cách đánh giá phải khác.

### 1.3. Phân loại kết quả của rule

| Kết quả | Ý nghĩa cụ thể |
| --- | --- |
| **Finding OUT** | Có đường khả thi trả alias của mảng nội bộ ra ngoài |
| **Finding IN** | Có đường khả thi giữ alias input mutable vào field |
| **No finding trong phạm vi đã chứng minh** | Analyzer đã xét những đường liên quan và không thấy escape theo mô hình đủ mạnh |
| **Unknown / inconclusive** | Không đủ thông tin về helper, alias, dispatch, scope hoặc analysis budget |
| **Not analyzed** | Target/rule chưa chạy; không được đánh đồng với an toàn |

Rule có thể được thiết kế theo hướng **bảo thủ**: khi không chứng minh được helper tạo bản sao, báo “possible exposure” hoặc `UNKNOWN` tùy chính sách. Nhưng phải công bố rõ điều này vì độ bảo thủ ảnh hưởng false positive và công việc triage.

## 2. Tại sao so khớp theo chuỗi tên là không đủ?

Một cách viết rule sai thường bắt đầu:

```text
if (class.simpleName == "BufferBox" &&
    method.name == "bytes"):
    report()
```

Đoạn trên không biết:

- `BufferBox` nằm ở package nào?
- Method `bytes` là overload nào?
- Method ấy thuộc class nào, được kế thừa hay overridden?
- Nó trả bản sao hay cùng một reference?
- Nó có được gọi đến theo một đường runtime khả thi không?

**Tên đơn giản là thông tin trình bày, không phải identity đủ mạnh để suy luận ngữ nghĩa.**

### 2.1. Simple name, fully qualified name và symbol

Giả sử dự án có hai file riêng:

```java
// File: example/domain/Record.java
package example.domain;

public final class Record {
    private final byte[] payload;

    public Record(byte[] payload) {
        this.payload = payload;
    }

    public byte[] payload() {
        return payload;
    }
}
```

```java
// File: example/vendor/Record.java
package example.vendor;

public final class Record {
    private final byte[] payload;

    public Record(byte[] payload) {
        this.payload = payload.clone();
    }

    public byte[] payload() {
        return payload.clone();
    }
}
```

Cả hai có **simple name `Record`** và method `payload()`, nhưng mang ý nghĩa khác nhau:

| Kiểu đầy đủ | Tình trạng IN | Tình trạng OUT |
| --- | --- | --- |
| `example.domain.Record` | Lưu input trực tiếp | Trả field trực tiếp |
| `example.vendor.Record` | Clone ở constructor | Clone ở getter |

Nếu áp rule cho cả hai class, kết quả dự kiến: class thứ nhất có findings, class thứ hai không có finding của hai đường alias đã định nghĩa. Nếu chính sách chỉ xét `example.domain`, phải dùng **scope bằng tên đầy đủ hoặc symbol/package**, không chỉ tìm `Record`.

### 2.2. Java không có cú pháp import alias tùy ý

Trong một file muốn dùng hai `Record`, có thể viết tên đầy đủ:

```java
package example.test;

final class CompareRecords {
    static int combinedLength(
            example.domain.Record a,
            example.vendor.Record b) {
        return a.payload().length + b.payload().length;
    }
}
```

Người viết rule nên truy cập **resolved type symbol** hoặc binary type identity. Không giả định hai lần gọi `payload()` cùng một target chỉ vì source có cùng text.

Lưu ý thêm: **class loader khác nhau có thể nạp hai class trùng binary name** thành hai runtime class khác nhau. Hầu hết phân tích Java truyền thống giả định một không gian classpath/toolchain cụ thể; trường hợp đa class loader hoặc plugin nạp động cần được ghi là giả định hay giới hạn riêng.

### 2.3. Nested class và trùng tên kiểu

```java
package example.scope;

final class Outer {
    static final class Record {
        byte[] bytes() {
            return new byte[] {1, 2};
        }
    }
}
```

Tên nguồn dạng `Outer.Record` và tên binary thường dạng `Outer$Record`; không được đồng nhất class lồng với top-level `example.domain.Record`. Khi đọc bytecode, cần xử lý **binary name** đúng thay vì tách chuỗi ở dấu chấm cuối một cách tùy tiện.

### 2.4. Trùng tên biến: local shadow field

```java
final class ShadowedField {
    private final byte[] data = {1, 2};

    byte[] copy() {
        byte[] data = this.data.clone();
        return data;
    }

    byte[] leak() {
        byte[] data = this.data;
        return data;
    }
}
```

Hai method cùng có `return data`. Nhưng `data` ở `copy()` là local trỏ đến **mảng mới**, còn ở `leak()` là local trỏ tới **mảng field**.

Rule chỉ so token `return data` hoặc thấy tên `data` trùng tên field sẽ **false positive ở `copy()`** hoặc không hiểu đúng nguồn gốc. Cần **symbol resolution + dataflow/points-to**.

## 3. Overload: cùng tên, nhiều method có chữ ký khác nhau

Trong Java, **overloading** cho phép các method cùng tên trong một class nhưng khác danh sách **kiểu tham số** (bao gồm số lượng/thứ tự/kiểu), không thể chỉ khác kiểu trả về.

### 3.1. Overload với kết quả alias khác nhau

```java
package example.rulelab;

import java.nio.charset.Charset;

public final class OverloadBuffer {
    private final byte[] data;

    public OverloadBuffer(byte[] input) {
        data = input.clone();
    }

    public byte[] bytes() {
        return data;                 // OUT: leak.
    }

    public byte[] bytes(boolean copy) {
        return copy ? data.clone() : data;
        // copy=false: leak; copy=true: no OUT leak.
    }

    public String bytes(Charset charset) {
        return new String(data, charset);
        // Trả String thay vì mảng mutable.
    }
}
```

Một checker chỉ dùng tên `bytes` sẽ đánh đồng ba method. Một checker chỉ dùng **return type** cũng chưa đủ: cả `bytes()` và `bytes(boolean)` đều trả `byte[]`, nhưng điều kiện gây leak khác nhau.

| Overload | Return type | Đường OUT |
| --- | --- | --- |
| `bytes()` | `byte[]` | Luôn trả alias field |
| `bytes(boolean)` | `byte[]` | Leak khi tham số `copy=false` |
| `bytes(Charset)` | `String` | Không trả alias byte[] qua giá trị return |

**Không khẳng định method `bytes(Charset)` không có lỗi thuộc mọi loại khác.** Nó chỉ không vi phạm chính sách OUT đang định nghĩa bằng cách trả alias `byte[]`.

### 3.2. Overload resolution là quyết định compile time

```java
final class OverloadResolution {
    static byte[] view(Object value) {
        return new byte[] {0};  // Mảng mới, không alias input.
    }

    static byte[] view(byte[] value) {
        return value;           // Trả alias input.
    }

    static byte[] demo(byte[] data) {
        Object asObject = data;

        byte[] a = view(data);      // Chọn view(byte[]).
        byte[] b = view(asObject);  // Chọn view(Object).
        return a;                  // Alias của data.
    }
}
```

**Kiểu biểu thức tại call site** quyết định overload phù hợp. `asObject` có runtime value là `byte[]` nhưng compile-time type là `Object`, nên compiler chọn `view(Object)`.

Lưu ý `demo` cũng tạo `b` nhưng không sử dụng; đây là ví dụ về lựa chọn overload, không phải khuyến nghị để code production có biến thừa.

### 3.3. Khi viết matcher phải so điều gì?

Một method identity thường cần:

```text
owner type / binary class
method name
parameter descriptor, including order and array dimensions
static versus instance / invocation kind
resolved target / possible dynamic targets
return descriptor and generic metadata when relevant
```

Ở bytecode JVM, **method descriptor có chứa cả return type**, nhưng **quy tắc overloading của Java không cho phép hai method cùng tên và cùng danh sách tham số chỉ khác return type** ở source. Đừng dùng sự hiện diện của return descriptor trong class file để suy ra Java overload theo return type.

### 3.4. Autoboxing, widening và varargs

```java
final class SelectOverload {
    static String pick(long number) {
        return "long";
    }

    static String pick(Integer number) {
        return "Integer";
    }

    static String pick(int... numbers) {
        return "varargs";
    }

    static String demo() {
        return pick(1);  // Chọn pick(long) bằng primitive widening.
    }
}
```

Trong Java overload resolution, những method áp dụng bằng primitive widening có thể được chọn trước phương án cần boxing hoặc varargs, theo các pha phân giải lời gọi. Matcher phải dựa vào **resolved method symbol / bytecode invocation**, không tự đoán bằng chuỗi tên và kiểu runtime.

### 3.5. Overload không phải override

```java
class BasePrinter {
    String display(Object input) {
        return "base-object";
    }
}

class ChildPrinter extends BasePrinter {
    String display(String input) {
        return "child-string";
    }
}
```

`ChildPrinter.display(String)` là **overload**, không phải override của `BasePrinter.display(Object)`. Lời gọi `display(Object)` trên receiver `ChildPrinter` vẫn có thể dùng implementation ở base class. Nếu checker cho rằng method trùng tên ở subclass luôn ghi đè method của base, rule sẽ chọn sai đích.

## 4. Generic: type arguments quan trọng nhưng có thể bị erasure

Java generics hỗ trợ type checking ở source; khi biên dịch, phần lớn thông tin type arguments bị **erasure** khỏi method descriptor và representation runtime. Vì vậy analyzer trên AST và analyzer bytecode có thể có lượng thông tin generic khác nhau.

### 4.1. Raw type và generic type không đồng nghĩa

```java
import java.util.List;

final class GenericExamples {
    static int firstLength(List<String> names) {
        return names.get(0).length();
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    static List<String> unsafeCast(List input) {
        return input;
    }
}
```

Method `unsafeCast` chấp nhận raw `List` rồi coi là `List<String>`, có thể đưa `Integer` vào nơi caller kỳ vọng `String`. Suppression chỉ tắt chẩn đoán compiler, **không sửa runtime**.

Một static rule có thể cần xem nguồn giá trị, generic type bounds và unchecked conversions, không chỉ nhìn `List` trong descriptor.

### 4.2. Hai overload generic có cùng erasure không hợp lệ

**Ví dụ sau cố ý không biên dịch được:**

```java
// Ví dụ lỗi biên dịch, không đặt hai method này vào fixture Java chạy được.
void consume(java.util.List<String> values) {}
void consume(java.util.List<Integer> values) {}
// Name clash: both methods have the same erasure.
```

Cả hai danh sách tham số đều erasure thành `List`. Vì vậy, đây **không phải** hai overload hợp lệ chỉ vì type arguments khác nhau. Khi thiết kế test harness, phải phân loại fixture: **valid Java** để chạy detector và **invalid Java** để kiểm tra compiler/diagnostic, không trộn lẫn rồi cho rằng analyzer thất bại vì không tạo bytecode.

### 4.3. Generic container và alias phần tử

```java
import java.util.List;

final class GenericContainer<T> {
    private final List<T> values;

    GenericContainer(List<T> values) {
        this.values = List.copyOf(values);
    }

    List<T> values() {
        return values; // Không trả list structure mutable.
    }
}
```

Nếu `T=String`, bản thân `String` immutable. Nhưng nếu `T=byte[]`:

```java
byte[] original = {1, 2};
GenericContainer<byte[]> box =
        new GenericContainer<>(List.of(original));
box.values().get(0)[0] = 9; // Sửa phần tử byte[] qua alias.
```

**`List.copyOf` tạo bản sao cấu trúc list nhưng không sao chép sâu phần tử.** Vì thế kết quả khác nhau theo **cấp độ ownership**:

| Thuộc tính đang kiểm tra | Kết luận |
| --- | --- |
| Caller có thêm/bớt phần tử qua `values()` không? | Không, list không hỗ trợ mutator |
| Caller có đổi phần tử là `byte[]` không? | Có, mảng byte[] vẫn mutable và aliased |
| Việc trả `List<T>` có luôn là leak không? | Không; còn phụ thuộc T, cách tạo/sở hữu và contract |
| `List.copyOf` có deep-copy `byte[]` không? | Không |

Nếu rule của ta chỉ phát hiện **trả trực tiếp `byte[]` từ field**, nó có thể **bỏ qua** trường hợp nested alias này một cách có chủ đích. Nếu muốn phát hiện **deep representation exposure**, cần một rule/mô hình khác, tốn kém hơn và phải mô tả phạm vi rõ.

### 4.4. Generic wrapper có thể che kiểu runtime của array

```java
final class GenericHolder<T> {
    private final T value;

    GenericHolder(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

Với `GenericHolder<byte[]>`, `get()` trả một reference array có thể mutable. Với `GenericHolder<String>`, chuỗi là immutable.

Một analyzer chỉ nhìn bytecode method `get()Ljava/lang/Object;` không đủ để quyết định có phải `byte[]` hay không trong mọi caller. Nó có thể:

- Dùng generic `Signature` metadata khi tồn tại.
- Xem type instantiation và casts ở call site.
- Dùng points-to/heap model để biết object nào được lưu.
- Hoặc trả `UNKNOWN` nếu không chứng minh được kiểu runtime.

**Không được gắn cứng mọi `T` là mutable và báo trên mọi generic getter**; điều đó dễ tạo false positive.

### 4.5. Wildcard, bounds và phương sai kiểu

```java
import java.util.List;

static int totalLength(List<? extends CharSequence> values) {
    int total = 0;
    for (CharSequence value : values) {
        total += value.length();
    }
    return total;
}
```

`? extends CharSequence` cho phép đọc các phần tử như `CharSequence`, nhưng **không** bảo đảm từng phần tử là `String` hay immutable; `StringBuilder` cũng implements `CharSequence` và mutable.

Một rule nhận diện “object immutable” chỉ vì generic upper bound là `CharSequence` sẽ sai. Phải phân biệt **upper-bound type information** với **concrete allocation types và ownership**.

## 5. Bridge methods và synthetic bytecode

Compiler Java có thể sinh **bridge method** để duy trì polymorphism sau type erasure hoặc covariant return. Đây là tình huống đặc biệt với công cụ phân tích bytecode.

### 5.1. Ví dụ hợp lệ

```java
class Cell<T> {
    T value() {
        return null;
    }
}

final class ByteCell extends Cell<byte[]> {
    private final byte[] data = {1, 2};

    @Override
    byte[] value() {
        return data; // Trả alias field.
    }
}
```

Sau erasure, declaration ở `Cell<T>` có signature descriptor kiểu trả `Object`, còn override `ByteCell.value()` trả `byte[]`. Compiler có thể sinh bridge synthetic method trong `ByteCell` chuyển từ descriptor trả `Object` đến implementation trả `byte[]`.

Một detector bytecode ngây thơ có thể:

- Báo **hai finding** cho cùng một đường lộ mảng: một ở implementation và một ở bridge.
- Bỏ qua implementation vì chỉ dò descriptor `()Ljava/lang/Object;` hoặc chỉ dò `()[B`.
- Ghép bridge với method không cùng lời gọi trong class hierarchy.

### 5.2. Cách xử lý đúng

1. Phân biệt **source-declared method** với **compiler-generated bridge/synthetic method**.
2. Dùng thông tin `ACC_BRIDGE`, `ACC_SYNTHETIC` hoặc metadata tương ứng khi có.
3. Theo dõi bridge delegate tới method nào.
4. **De-duplicate findings theo hành vi/nguồn code** nhưng không xóa mất đường lỗi thực.
5. Kiểm tra polymorphic call qua `Cell<byte[]>` có đến được implementation `ByteCell` hay không.

Lệnh minh họa để người học tự quan sát:

```sh
javap -c -p -v ByteCell
```

Không phải phương thức generic nào cũng tạo bridge; việc bridge xuất hiện phụ thuộc quan hệ override và bytecode compiler sinh ra. **Bài học này không thực thi `javap` hoặc biên dịch fixture**, vì công đoạn đang làm là soạn Knowledge, không phải Content QA.

## 6. Kế thừa: override, hiding và dynamic dispatch

**Overload** được chọn bằng kiểu compile time và danh sách tham số. **Override** cho phép implementation instance method được chọn theo runtime class của receiver.

### 6.1. Base class leak, subclass override tạo bản sao

```java
class BaseBuffer {
    protected final byte[] data;

    BaseBuffer(byte[] input) {
        data = input.clone();
    }

    byte[] bytes() {
        return data;             // OUT ở BaseBuffer.
    }
}

final class SafeChildBuffer extends BaseBuffer {
    SafeChildBuffer(byte[] input) {
        super(input);
    }

    @Override
    byte[] bytes() {
        return super.bytes().clone();
    }
}
```

Hai lời gọi sau khác nhau:

```java
BaseBuffer base = new BaseBuffer(new byte[] {1});
BaseBuffer childAsBase = new SafeChildBuffer(new byte[] {1});

byte[] exposed = base.bytes();        // BaseBuffer.bytes: alias field.
byte[] copied = childAsBase.bytes();  // SafeChildBuffer.bytes: clone.
```

**Kết luận theo method target:**

- `BaseBuffer.bytes` có đường trả alias field.
- `SafeChildBuffer.bytes` trả một mảng mới trong code này.
- Tại call site có receiver khai báo `BaseBuffer` nhưng runtime có thể là nhiều subtype, phải xét **tập dynamic targets khả thi**.

Nếu một analyzer chỉ nhìn declaration type `BaseBuffer`, nó có thể báo false positive ở call site mà receiver chắc chắn là `SafeChildBuffer`. Nếu chỉ nhìn `SafeChildBuffer` nhưng runtime cũng có thể là `BaseBuffer`, nó có thể bỏ sót đường leak.

### 6.2. `super` gọi method nào?

Ở `SafeChildBuffer.bytes()`, `super.bytes()` **gọi implementation của base class** rồi `clone()` kết quả. Lời gọi `super` không dispatch trở lại override của subclass.

Quy tắc cần mô hình:

```text
BaseBuffer.bytes():
    return alias field data

SafeChildBuffer.bytes():
    temp := BaseBuffer.bytes() via super
    return clone(temp)
    => return fresh byte[]
```

Không kết luận “method safe vì gọi method safe” hay “method unsafe vì gọi method unsafe”: phải **theo dõi giá trị trả về sau lời gọi và trước khi escape**.

### 6.3. Method `static` là hiding, không phải override

```java
class ParentUtility {
    static String label() {
        return "parent";
    }
}

class ChildUtility extends ParentUtility {
    static String label() {
        return "child";
    }
}
```

`static` method ở subclass **hides** method ở base; nó không tham gia virtual dispatch như instance override. Analyzer không được lấy kiểu runtime của receiver để chọn `static` target theo logic override. Tương tự, `private` method không được override theo quy tắc virtual dispatch thông thường.

### 6.4. Interface default method và đa implementation

```java
interface BytesProvider {
    byte[] bytes();
}

final class FreshProvider implements BytesProvider {
    public byte[] bytes() {
        return new byte[] {1, 2};
    }
}

final class SharedProvider implements BytesProvider {
    private final byte[] data = {1, 2};

    public byte[] bytes() {
        return data;
    }
}
```

Với `BytesProvider provider`, tập đích có thể gồm nhiều implementation. Nếu receiver từ dependency injection hoặc `ServiceLoader`, call graph cần xem các class thật sự khả thi theo cấu hình; reflection/plugin có thể làm thiếu hoặc thừa đích.

**Finding tại implementation và finding tại call site là hai quyết định khác nhau.** Rule source-level có thể báo trực tiếp tại `SharedProvider.bytes()`, không cần chứng minh một caller cụ thể. Rule call-site-level muốn biết nguy cơ trong một entry point thì cần kiểm tra reachability và dispatch.

## 7. Alias: cùng object, nhiều tên tham chiếu

Một chương trình có thể có nhiều biến trỏ cùng mảng:

```java
byte[] first = {1, 2};
byte[] second = first;
second[0] = 9;

System.out.println(first[0]); // 9
```

Không có mảng mới sau `second = first`; hai biến cùng trỏ tới một heap object.

### 7.1. Heap graph và points-to

Giả sử allocation site của mảng trong `LeakyBuffer` là `ℓ1`:

```text
caller.input ─┐
              ├──> ℓ1 : byte[]{10,20}
box.data ─────┤
              │
getter.result ┘
```

**Points-to set** của một biểu thức là tập abstract heap locations mà nó có thể trỏ tới:

```text
Pt(caller.input)   = {ℓ1}
Pt(box.data)       = {ℓ1}
Pt(getter.result)  = {ℓ1}
```

Một tiêu chí **có thể** cảnh báo OUT:

```text
Exists feasible path:
    Pt(returnValue) ∩ Pt(internalMutableField) ≠ ∅
    AND returned alias is accessible to an external caller
```

Đây là một tiêu chí trừu tượng. **Giao của hai points-to sets khác rỗng là tín hiệu “may alias”**, không tự chứng minh có một execution thực nếu phân tích gộp trạng thái quá rộng. Rule có thể báo “possible exposure” hoặc cần thêm path feasibility để giảm false positive.

### 7.2. Truyền alias qua local và helper

```java
final class AliasThroughLocal {
    private final byte[] data = {1, 2};

    byte[] unsafe() {
        byte[] local = data;
        return local;
    }

    byte[] safe() {
        byte[] local = data.clone();
        return local;
    }
}
```

Một rule chỉ tìm AST pattern `return this.data` sẽ **bỏ sót `unsafe()`**. Cần dataflow liên kết `local` với field.

Thêm helper:

```java
final class ByteHelpers {
    static byte[] identity(byte[] input) {
        return input;
    }

    static byte[] duplicate(byte[] input) {
        return input.clone();
    }
}

final class AliasThroughCall {
    private final byte[] data = {1, 2};

    byte[] unsafe() {
        return ByteHelpers.identity(data);
    }

    byte[] safe() {
        return ByteHelpers.duplicate(data);
    }
}
```

Rule cần summary liên phương thức:

```text
identity(x): returns alias(x)
duplicate(x): returns fresh copy of x
```

Nếu helper chưa có source/bytecode hoặc summary, không nên tự mặc định nó “luôn trả bản sao”. Có thể chọn cảnh báo bảo thủ, `UNKNOWN` hoặc policy khác, nhưng phải nhất quán và được kiểm thử.

### 7.3. Branch và join có thể làm alias “có thể”

```java
final class ConditionalAlias {
    private final byte[] data = {1, 2};

    byte[] bytes(boolean defensive) {
        return defensive ? data.clone() : data;
    }
}
```

| Điều kiện | Giá trị trả về | Đánh giá OUT |
| --- | --- | --- |
| `defensive=true` | Fresh clone | Không leak |
| `defensive=false` | Original field reference | Có leak |

Nếu analyzer gộp hai nhánh, nó có thể giữ:

```text
Pt(return) = {freshAllocation, internalData}
```

Điều này đủ để tạo warning **possible exposure** trên phạm vi input boolean tự do. Nhưng ở call site mà `defensive` luôn true, nếu analyzer mất ràng buộc caller thì có thể tạo false positive **cho call site đó**, dù method vẫn có một đường nguy hiểm khi gọi với false.

**Phải xác định rule báo về “method có khả năng leak” hay “call site này chắc chắn/có thể leak”.** Hai mục tiêu dùng điều kiện đánh giá khác nhau.

### 7.4. Strong update, weak update và alias

Ví dụ:

```java
byte[] first = {1};
byte[] second = first;
first = new byte[] {2};
```

Sau gán lại `first`, `second` vẫn trỏ mảng cũ. Gán một **local reference** không sửa mảng cũ; còn `second[0]=7` sẽ sửa nội dung của mảng mà second trỏ tới.

Phân tích heap có thể dùng:

- **Strong update** khi biết chính xác một location được sửa, thay thế thông tin cũ cho location đó.
- **Weak update** khi chưa biết chắc location nào bị sửa, gộp trạng thái cũ/mới bảo thủ.

Một rule alias không thể suy rằng `first=new byte[]{2}` làm `second` tự động trỏ mảng mới. Nhầm lẫn này sẽ gây false negative hoặc false positive trong escape analysis.

### 7.5. Wrapper không phải lúc nào cũng là copy

```java
import java.nio.ByteBuffer;

final class ByteBufferView {
    private final byte[] data = {1, 2};

    ByteBuffer view() {
        return ByteBuffer.wrap(data);
    }
}
```

`ByteBuffer.wrap(data)` tạo một buffer có **backing array là chính mảng `data`**. Caller có thể viết vào buffer và làm đổi mảng nội bộ (khi buffer writable).

Nếu rule mở rộng để bắt **alias qua view**, phải có summary cho `ByteBuffer.wrap`. Rule chỉ tìm return type `byte[]` sẽ bỏ sót dạng này.

**Không suy rằng `asReadOnlyBuffer()` tạo snapshot độc lập**: read-only view cấm sửa thông qua view đó, nhưng có thể vẫn phản ánh thay đổi do những alias khác sửa backing storage. Phải phân biệt **quyền ghi qua reference** với **sự chia sẻ trạng thái**.

## 8. Mảng nhiều chiều và shallow copy

Xét:

```java
final class MatrixHolder {
    private final byte[][] rows;

    MatrixHolder(byte[][] input) {
        rows = input.clone();
    }

    byte[][] rows() {
        return rows.clone();
    }
}
```

Đối với `byte[][]`, `clone()` ở cả hai nơi chỉ tạo bản sao của **mảng ngoài**, vẫn giữ alias tới từng `byte[]` bên trong.

```java
byte[][] source = { {1, 2} };
MatrixHolder box = new MatrixHolder(source);

source[0][0] = 8;        // Inner array được chia sẻ.
System.out.println(box.rows()[0][0]); // 8

box.rows()[0][1] = 7;   // Có thể sửa inner array của box.
```

Nếu rule chỉ chuyên biệt cho `byte[]` một chiều và **không xét nested arrays**, không được nói `MatrixHolder` an toàn chỉ vì có `clone`. Nếu mở rộng rule đến deep exposure, cần phân biệt số chiều và từng allocation/alias level.

Một phép deep copy dành cho mảng hai chiều đơn giản có thể là:

```java
static byte[][] deepCopy(byte[][] source) {
    byte[][] copy = new byte[source.length][];
    for (int i = 0; i < source.length; i++) {
        copy[i] = source[i].clone();
    }
    return copy;
}
```

Ví dụ này giả định `source` và từng hàng `source[i]` khác null. Nếu hợp đồng cho phép hàng null, cần xử lý trường hợp đó riêng. Tính đúng của một **deep-copy summary** phải bám sát các tiền điều kiện thực, không suy từ tên method `deepCopy`.

## 9. Từ ngữ nghĩa sang implementation của detector

Trước khi viết code rule, nên chốt **hợp đồng phát hiện**:

```text
Rule name: EXPOSE_MUTABLE_BYTES (minh họa)

Target:
    Application classes thuộc phạm vi đã chọn.

OUT:
    Method có một đường khả thi trả reference đến chính byte[]
    mutable được giữ ở field nội bộ hoặc reachable mutable state.

IN:
    Constructor/method có đường khả thi lưu reference byte[]
    do caller kiểm soát vào field nội bộ mà không copy/transfer
    ownership hợp lệ.

Safe exemplars:
    byte[].clone(), Arrays.copyOf(...) với length đúng,
    fresh byte[] xây mới mà không giữ alias mutable.

Unknown:
    External helper/dispatch/heap model không đủ thông tin.
```

**Cần tuyên bố giới hạn của rule**: chỉ `byte[]` một chiều trực tiếp hay cả container/generic/ByteBuffer; có xét truyền qua callback và reflection không; có chấp nhận ownership transfer theo annotation/hợp đồng không; rule phát **possible** hay **proven** exposure?

### 9.1. Mô hình triển khai khái niệm

```mermaid
flowchart TD
    S["Parse source / load bytecode"] --> T["Resolve type symbols and method descriptors"]
    T --> M["Identify candidate fields, parameters, returns"]
    M --> C["Build CFG and call/heap summaries"]
    C --> P["Track points-to + path conditions"]
    P --> D{"May alias escape across boundary?"}
    D -- "Yes" --> F["Finding with rule ID, location, trace"]
    D -- "No, sufficient proof" --> N["No finding for this rule"]
    D -- "Unknown / budget exhausted" --> U["Unknown or conservative possible finding"]
```

Không nhất thiết mọi analyzer đều có đúng pipeline như sơ đồ. Một checker AST có thể nhận dạng các pattern đơn giản mà không xây points-to graph; một bytecode analyzer có thể yêu cầu CFG và interprocedural summaries. **Năng lực detector phải khớp với mức bao phủ mà tài liệu công bố.**

### 9.2. Pseudocode chú trọng symbol, không chú trọng tên

```text
for each candidate class C in actualAnalysisTargets:
    determine type identity: package/binary name/symbol
    for each method M with resolved signature:
        if M is compiler-generated bridge:
            map to its delegated source implementation when possible

        CFG := buildControlFlow(M)
        state := analyzeReferencesAndHeap(CFG, summaries, callTargets)

        for each return statement or return instruction R:
            if mayReturnAliasOfMutableInternalByteArray(state, R):
                report OUT with origin, path, call chain, confidence

        for each field store W:
            if mayStoreExternalByteArrayAlias(state, W):
                report IN with origin, path, field, confidence

        if state is incomplete or unknown:
            record completeness limitation explicitly
```

Pseudocode này **không phải code thực thi**. Nó cho thấy rule cần trả lời những câu hỏi về nguồn gốc giá trị, không chỉ so chuỗi `getBytes` hoặc `return data`.

### 9.3. Thiết kế dữ liệu trung gian

Một abstract value đơn giản có thể mang:

```text
AbstractReference {
    staticTypeSymbol
    possibleRuntimeTypes
    pointsToLocations
    ownership: INTERNAL | EXTERNAL | FRESH | UNKNOWN
    mutability: MUTABLE | IMMUTABLE | UNKNOWN
    pathCondition
}
```

Tập trạng thái có thể được join giữa các nhánh. Nếu `pointsToLocations` chứa cả internal và fresh allocation, rule OUT có thể báo **possible escape** nhưng cần đánh dấu điều kiện gây ra để reviewer kiểm chứng.

Định nghĩa trên là mô hình gợi ý; trong hệ thống thật cần xem *may-alias* và *must-alias*, độ nhạy theo field/context, lifetime, heap effects và chi phí tính toán.

### 9.4. Dataflow và interprocedural summaries

Ví dụ:

```text
ByteHelpers.identity(arg0):
    returnAliases = {arg0}
    writes = none

ByteHelpers.duplicate(arg0):
    returnAliases = {freshAllocation}
    reads = {arg0 contents}
    writes = none
```

Sau refactor của một helper, **summary cũ có thể không còn hợp lệ**. Nếu analyzer có incremental cache, những caller phụ thuộc phải được invalidated theo dependency graph. Không được giữ kết luận safe chỉ vì source caller không đổi.

## 10. Phân tích cùng một finding từ source và bytecode

Một rule chạy trên source có symbol table/AST; một rule chạy trên bytecode thấy instruction, class names, method descriptors và các metadata còn được giữ sau compilation.

### 10.1. Những điểm source-based checker cần xác minh

| Cấu trúc source | Dữ liệu cần dùng | Rủi ro khi chỉ dùng text |
| --- | --- | --- |
| `Record` trùng simple name | Resolved fully qualified type | Trộn class ở package khác |
| `return data` | Local/field symbol + reaching definitions | Nhầm local copy với alias field |
| `bytes(...)` overload | Resolved method symbol | Áp rule cho overload sai |
| `List<T>` | Instantiated type, bounds, conversions | Coi mọi T như immutable hoặc mutable |
| `@Override`/hierarchy | Override relationship + dynamic targets | Gán nhầm method subclass |
| Helper call | Summary và side effects | Coi lời gọi không rõ là bản sao |

### 10.2. Những điểm bytecode-based checker cần xác minh

| Tình huống bytecode | Dữ liệu cần dùng | Điểm dễ sai |
| --- | --- | --- |
| Hai `Record` | Internal/binary class names | So theo simple name |
| Overload | Method name + descriptor + invocation kind | Nhầm `bytes()` và `bytes(Z)` |
| Generic erasure | Signature metadata + callsite types/heap | Bỏ mất `T=byte[]` |
| Bridge/synthetic | Access flags, delegate relation | Báo trùng finding |
| Override | Class hierarchy + possible receiver types | Thiếu dynamic call targets |
| Alias | Load/store references, heap/points-to | Nhầm `clone` với identity |
| Source mapping | Line number / source metadata | Gắn issue vào nhầm dòng sau build cũ |

Một lệnh `areturn` trong bytecode chỉ cho biết method trả **một reference**, không cho biết reference đó là **fresh** hay alias. Cần theo dõi các instruction tạo/gán/truyền giá trị đến return.

### 10.3. Tên descriptor cần hiểu

JVM dùng descriptor ngắn gọn:

```text
I                int
Z                boolean
[B               byte[]
Ljava/lang/String; String
Ljava/lang/Object; Object

bytes() returns byte[]:
    ()[B

bytes(boolean) returns byte[]:
    (Z)[B

bytes(Charset) returns String:
    (Ljava/nio/charset/Charset;)Ljava/lang/String;
```

Generic type arguments thường không thể hiện trong descriptor ở dạng `List<String>` hay `List<byte[]>`; thông tin thêm có thể nằm trong `Signature` attribute hoặc được suy từ các call sites. Matcher bytecode phải hiểu **descriptor là gì và thiếu gì**.

## 11. Ma trận kiểm thử rule: phải có ca đối chứng âm tính

Một rule không thể được đánh giá chỉ bằng việc tạo một ví dụ mà nó báo finding. Cần kiểm tra **false positive**, **false negative**, tình huống biên và khả năng lặp lại sau refactor.

### 11.1. Ma trận cốt lõi

| ID | Trường hợp | Kết quả mong đợi | Lý do |
| --- | --- | --- | --- |
| P01 | Constructor giữ `byte[] input` trực tiếp | Finding **IN** | Caller còn alias mutable |
| P02 | Getter trả `this.data` | Finding **OUT** | Trả reference field |
| N01 | Constructor dùng `input.clone()` | Không IN | Field giữ mảng mới |
| N02 | Getter dùng `data.clone()` | Không OUT | Return mảng mới |
| P03 | Local `temp=data; return temp` | OUT | Alias qua local |
| N03 | Local `temp=data.clone(); return temp` | Không OUT | Local trỏ fresh array |
| P04 | `identity(data)` | OUT | Summary trả alias |
| N04 | `duplicate(data)` | Không OUT | Summary trả bản sao |
| P05 | `condition ? data : data.clone()` | Possible OUT | Có đường trả field |
| N05 | Method trả `new byte[]{...}` | Không OUT | Fresh array |
| P06 | Method return `Object` nhưng giá trị là `data` | OUT nếu policy theo runtime alias | Return type không loại trừ leak |
| P07 | `ByteBuffer.wrap(data)` | Finding nếu rule bao phủ mutable views | Backing array dùng chung |
| P08 | Generic `Holder<byte[]>` trả field | Finding nếu rule bao phủ generic objects | Kiểu cụ thể có mutable array |
| N06 | Generic `Holder<String>` | Không finding byte[] | String không phải byte[] |
| P09 | Base method trả field | OUT | Có đường return alias |
| N07 | Override của child trả `super.bytes().clone()` | Không OUT tại implementation child | Bản sao mới |
| P10 | Mảng `byte[][]` clone chỉ mảng ngoài | Deep-exposure finding nếu rule mở rộng | Inner arrays còn alias |
| N08 | Class trùng tên ở package khác nhưng copy an toàn | Không finding | Type identity phải phân biệt |

**Không phải mọi hàng đều thuộc scope của một rule phiên bản tối thiểu.** Khi chọn một phạm vi nhỏ, phải đánh dấu hàng ngoài phạm vi là **NOT_SUPPORTED**, không lặng lẽ gọi chúng là test pass. Các hàng có “nếu rule bao phủ” là yêu cầu mở rộng tùy mục tiêu thiết kế.

### 11.2. Ma trận theo trục kết hợp

Không nhất thiết thử toàn bộ tích Descartes nếu số tổ hợp quá lớn, nhưng ít nhất nên có những giao điểm quan trọng:

| Trục A | Trục B | Ca quan trọng |
| --- | --- | --- |
| Trùng simple name | Khác package | Một class leak, một class safe |
| Overload | Khác tham số | Cùng tên, kết quả alias khác |
| Overload | Boxing/widening | Resolved target khác suy đoán text |
| Generic | `byte[]` vs `String` | Mutable array khác immutable String |
| Generic | Bridge method | Không báo trùng finding |
| Kế thừa | Base leak/child safe | Dynamic dispatch và override |
| Alias | Local shadowing | Same variable name, heap origin khác |
| Alias | Helper summary | Identity vs defensive copy |
| Alias | Nhánh CFG | May-alias có path condition |
| Copy | `byte[]` vs `byte[][]` | Shallow copy khác deep copy |

**Pairwise testing** giúp giảm số fixture khi các trục có nhiều giá trị, nhưng không bảo đảm tìm lỗi chỉ bộc lộ khi có 3–4 yếu tố đồng thời. Hãy giữ các ca kết hợp quan trọng theo threat model của rule và codebase thực tế.

## 12. Fixture Java có thể thực thi để chứng minh alias

Để kiểm chứng hành vi runtime, hãy dùng các class `LeakyBuffer` và `DefensiveBuffer` ở mục 1. Hai class có API tương tự để so sánh, khác chính sách copy.

Ví dụ JUnit 5:

```java
package example.rulelab;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ByteArrayExposureTest {
    @Test
    void leakyConstructorRetainsExternalAlias() {
        byte[] input = {1, 2};
        LeakyBuffer box = new LeakyBuffer(input);
        input[0] = 8;
        assertEquals(8, box.bytes()[0]);
    }

    @Test
    void leakyGetterExposesInternalArray() {
        LeakyBuffer box = new LeakyBuffer(new byte[] {1, 2});
        byte[] exposed = box.bytes();
        exposed[1] = 7;
        assertEquals(7, box.bytes()[1]);
    }

    @Test
    void defensiveConstructorIsolatedFromInput() {
        byte[] input = {1, 2};
        DefensiveBuffer box = new DefensiveBuffer(input);
        input[0] = 8;
        assertArrayEquals(new byte[] {1, 2}, box.bytes());
    }

    @Test
    void defensiveGetterDoesNotShareArray() {
        DefensiveBuffer box = new DefensiveBuffer(new byte[] {1, 2});
        byte[] result = box.bytes();
        result[1] = 7;
        assertArrayEquals(new byte[] {1, 2}, box.bytes());
    }
}
```

**Bốn runtime test trên kiểm chứng alias ở các ví dụ cụ thể, không chứng minh detector đã tìm được lỗi.** Cần chạy analyzer trên cùng fixture rồi kiểm tra **rule ID và finding location**.

### 12.1. Kiểm thử một overload không tương đương

```java
package example.rulelab;

import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class OverloadBufferTest {
    @Test
    void zeroArgumentMethodExposesAlias() {
        OverloadBuffer box = new OverloadBuffer(new byte[] {65, 66});
        byte[] live = box.bytes();
        live[0] = 67;
        assertEquals(67, box.bytes()[0]);
    }

    @Test
    void conditionalOverloadIsSafeOnlyForTrue() {
        OverloadBuffer box = new OverloadBuffer(new byte[] {65, 66});

        byte[] safe = box.bytes(true);
        safe[0] = 70;
        assertEquals(65, box.bytes()[0]);

        byte[] unsafe = box.bytes(false);
        unsafe[0] = 90;
        assertEquals(90, box.bytes()[0]);
    }

    @Test
    void charsetOverloadReturnsStringNotByteArray() {
        OverloadBuffer box = new OverloadBuffer(new byte[] {65, 66});
        assertEquals("AB", box.bytes(StandardCharsets.US_ASCII));
    }
}
```

Khi chạy rule:

- `OverloadBuffer.bytes()` phải được nhận dạng đúng như method không tham số.
- `bytes(boolean)` cần hỗ trợ phân tích nhánh nếu rule tuyên bố path sensitivity.
- `bytes(Charset)` **không nên** bị báo OUT chỉ vì cùng tên.

### 12.2. Test kế thừa phải xét identity của receiver

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class InheritanceAliasTest {
    @Test
    void baseReturnsLiveArray() {
        BaseBuffer box = new BaseBuffer(new byte[] {1});
        byte[] exposed = box.bytes();
        exposed[0] = 9;
        assertEquals(9, box.bytes()[0]);
    }

    @Test
    void childOverrideReturnsCopyEvenViaBaseReference() {
        BaseBuffer box = new SafeChildBuffer(new byte[] {1});
        byte[] copied = box.bytes();
        copied[0] = 9;
        assertEquals(1, box.bytes()[0]);
    }
}
```

Do override là instance method, `box.bytes()` trên receiver có runtime type `SafeChildBuffer` sẽ dispatch đến override, dù biến `box` khai báo kiểu `BaseBuffer`.

## 13. Kiểm thử chính rule: oracle, expected findings và harness

Runtime JUnit chỉ chứng minh một số hành vi. Để kiểm thử **static analysis rule**, cần một oracle cho **findings mong đợi**.

### 13.1. Cấu trúc fixture

```text
rule-tests/
  positive/
    InboundAlias.java
    OutboundAlias.java
    LocalAlias.java
    OverloadAlias.java
    BridgeAlias.java
  negative/
    DefensiveCopies.java
    ShadowedLocalCopy.java
    SafeOverload.java
    SafeOverride.java
    SameSimpleNameDifferentPackage.java
  boundary/
    GenericByteArray.java
    NestedByteArrays.java
    DynamicImplementation.java
    UnknownExternalHelper.java
  expected/
    findings-by-rule-and-location.txt
```

**Đây là cấu trúc đề xuất cho người học**, không phải các file được tạo trong workspace hiện tại. Một bài Knowledge chỉ ghi nội dung vào đúng Markdown và YAML đã giao; không tạo thư mục fixture hay chạy các bước build.

### 13.2. So khớp expected findings chính xác

Ví dụ định dạng oracle minh họa:

```text
IN  example.rulelab.LeakyBuffer.<init>(byte[])  field:data
OUT example.rulelab.LeakyBuffer.bytes()         return
OUT example.rulelab.OverloadBuffer.bytes()      return
OUT example.rulelab.OverloadBuffer.bytes(boolean) when copy=false
```

Một test harness hữu ích:

1. Biên dịch đúng các fixture **hợp lệ** bằng cùng JDK/toolchain đã pin.
2. Xác minh compiled class files là **analysis targets** của rule.
3. Chạy analyzer với đúng version, rule set, classpath và filter.
4. Thu **raw findings**, trước khi baseline/quality gate ẩn bớt.
5. Chuẩn hóa identity theo rule ID, owner/method signature, vị trí và đường trace nếu có.
6. So sánh tập finding với oracle — **đủ findings và không có findings ngoài dự kiến**.
7. Đối với `UNKNOWN`, ghi rõ state/target thay vì mặc định PASS.
8. Lưu regression cho mỗi bug đã sửa trong matcher/points-to/call graph.

### 13.3. Tại sao chỉ kiểm tra số lượng warnings là yếu?

```text
Expected: {IN@constructor, OUT@getBytes}
Actual:   {IN@constructor, OUT@otherMethod}

Số lượng: 2 == 2
Nhưng bộ findings KHÔNG tương đương.
```

So sánh phải dựa trên **rule identity và location ngữ nghĩa**, không chỉ count. Sau refactor, line number có thể đổi; khi đó dùng class/method signature và source anchor đủ ổn định, đồng thời review những thay đổi mà một fingerprint chưa biểu diễn đúng.

## 14. Metamorphic testing cho rule

Khi không dễ viết oracle cho mọi chương trình, có thể kiểm tra quan hệ giữa hai phiên bản code. Đây gọi là **metamorphic testing**.

| Phép biến đổi | Kỳ vọng nếu semantics giữ nguyên | Nguy cơ lộ bug của checker |
| --- | --- | --- |
| Đổi tên local `data` thành `copy` | Finding không đổi | Matcher phụ thuộc tên biến |
| Đổi package/class simple name nhưng giữ policy scope tương đương | Finding không đổi với rule alias tổng quát | Matcher hard-code simple name |
| Thêm overload `bytes(Charset)` trả String | Finding của `bytes()` không đổi; không báo method mới | Gộp nhầm overload |
| Đổi return trực tiếp thành `temp=data; return temp` | Vẫn OUT | Chỉ dò AST direct return |
| Đổi thành `return data.clone()` | OUT biến mất | Points-to không hiểu clone |
| Đổi static type của reference thành base nhưng runtime child cố định | Kết quả call-site phụ thuộc dispatch vẫn giữ | Đánh đồng static type với target runtime |
| Thêm generic wrapper nhưng giữ alias `byte[]` | Finding giữ nếu rule hỗ trợ wrapper | Type erasure làm mất thông tin |
| Recompile có bridge method mới | Một đường leak chỉ có một finding ngữ nghĩa | Báo trùng synthetic method |

**Đổi tên package không phải phép biến đổi ngữ nghĩa bảo toàn đối với mọi quy tắc**: nếu policy chủ ý giới hạn theo package hoặc có reflection/config dựa vào tên, kỳ vọng phải được điều chỉnh. Metamorphic tests cần ghi rõ **điều kiện bất biến** trước khi kết luận rule sai.

### 14.1. Mutation testing cho negative controls

Một phép đột biến nhỏ có thể biến ca an toàn thành không an toàn:

```diff
 public byte[] bytes() {
-    return data.clone();
+    return data;
 }
```

Rule OUT nên đổi từ **không finding** sang **finding** khi toàn bộ cấu hình/scope giữ nguyên. Đột biến ngược lại nên xóa finding.

Nhưng nếu một detector không hỗ trợ interprocedural flow, đột biến `return duplicate(data)` → `return identity(data)` có thể không đổi kết quả của nó. Khi đó cần ghi rõ **limitation** hoặc mở rộng analyzer; không tuyên bố đã kiểm tra thành công thuộc tính liên phương thức.

## 15. Ma trận false positive, false negative và UNKNOWN

| Thiếu sót ở rule | False positive tiềm năng | False negative tiềm năng |
| --- | --- | --- |
| Chỉ so class simple name | Báo class cùng tên ở package khác | Bỏ class có tên khác nhưng cùng hành vi nguy hiểm |
| Chỉ so method name | Báo overload safe | Bỏ overload unsafe với parameter khác |
| Không có generic instantiation | Coi `Holder<String>` như mảng mutable | Bỏ `Holder<byte[]>` trả alias |
| Không xử lý bridge | Báo hai lần một hành vi | Bỏ implementation thật hoặc call qua bridge |
| Thiếu class hierarchy | Báo base leak ngay cả khi receiver chắc chắn child safe | Bỏ override unsafe có thể gọi |
| Chỉ nhìn `return field` | Báo nhầm shadow local tên giống field | Bỏ alias qua local/helper |
| Nhầm clone với alias | Báo bản sao mảng một chiều là leak | Bỏ shallow-copy leak của mảng lồng |
| Thiếu heap/side effects | Báo dựa vào trạng thái không thể xảy ra | Bỏ đường setter/alias làm mutable data thoát |
| Chỉ dùng source diff | Báo finding cũ không liên quan | Bỏ caller không đổi nhưng phụ thuộc callee |
| Suppression hoặc rule disabled | Có thể làm report khó so sánh | Ẩn finding mới mà không có bằng chứng |

Không phải mọi trường hợp sinh FP/FN trong mọi rule. Bảng chỉ ra **kiểu sai lầm có thể xảy ra**, và mỗi lỗi cần một fixture cụ thể để tái hiện.

### 15.1. Triage một false positive do overload

Giả sử report gắn OUT cho `OverloadBuffer.bytes(Charset)`. Quy trình:

1. Xem **rule ID và source location**.
2. Kiểm tra **method descriptor**: `(Charset)String`, không phải `()byte[]`.
3. Truy ngược return: `new String(data,charset)`, trả object String.
4. Xác nhận rule OUT được định nghĩa về alias `byte[]` trực tiếp và không có đường return mảng.
5. Nếu detector match theo tên `bytes` rồi bỏ qua kiểu trả và body, sửa matcher/dataflow.
6. Tạo negative regression cho overload này.

Đó là phản chứng **theo ngữ nghĩa của rule đã định nghĩa**. Không phải vì method không có lỗi khác.

### 15.2. Triage một false negative do alias helper

Nếu `AliasThroughCall.unsafe()` không bị báo:

1. Xác minh class và method có nằm trong analysis target.
2. Xem tool đã resolve đúng `ByteHelpers.identity(byte[])` chưa.
3. Kiểm tra summary của helper: return aliases input.
4. Theo dõi `Pt(data)` đến `Pt(return)` qua call site.
5. Kiểm tra worklist/timeout/unknown và suppression.
6. Nếu detector công bố có hỗ trợ lời gọi này nhưng thiếu finding, bổ sung regression và sửa summary/invalidation.

Nếu detector **không tuyên bố** hỗ trợ helper không được inline, hãy ghi đây là **coverage limitation** trước khi quy kết bug trong implementation.

## 16. Kiểm tra kết quả dưới nhiều cấu hình build Java

### 16.1. Source/AST và bytecode không cho cùng thông tin

- AST analyzer có thể dùng resolved generic symbols và source declarations, nhưng cần compiler model đúng và module classpath đủ.
- Bytecode analyzer có thể dựa trên JVM descriptors, `Signature` metadata, bridge methods và class hierarchy.
- Chỉ có source mà chưa build đủ dependencies có thể làm unresolved symbols.
- Chỉ có bytecode cũ có thể khiến report không khớp code mới, dù analyzer chạy bình thường.

Khi nâng JDK hoặc plugin, cần so sánh fixtures ở các cấu hình được hỗ trợ, vì compiler-generated structure và tool handling có thể khác.

### 16.2. Không chạy “một build xanh” rồi coi rule đã được kiểm thử

Một lần kiểm tra rule trong CI nên ghi:

```text
Commit / compiled artifact digest:
JDK vendor / version:
Analyzer + rule version:
Source-based or bytecode-based mode:
Targets / classpath:
Enabled rule IDs and filters:
Fixture compile results:
Expected positive / negative findings:
Actual raw findings:
Unknown / skipped / timeout:
Completion status:
Suppression and baseline effects:
```

**Không ghi 0 cho trường mà tool không báo.** Nếu không có method-level telemetry, ghi `NOT_REPORTED` và giới hạn mức chứng minh.

### 16.3. Tự động hóa với Gradle hoặc Maven

Người học có thể tích hợp một task kiểm thử plugin/checker ở pipeline tương ứng; cách làm phụ thuộc rule được viết cho API nào. Nếu dùng một rule compiler plugin, phải kiểm tra compiler invocation; nếu dùng detector bytecode, phải compile fixture trước và bảo đảm class là analysis target.

Các bước chung:

```text
Compile valid Java fixtures
    ↓
Run target analyzer/rule on the compiled or source inputs
    ↓
Collect raw findings and completion evidence
    ↓
Compare with expected positive + negative oracle
    ↓
Fail test on missing/unexpected/unknown results per policy
    ↓
Publish machine-readable report
```

Không có **một** lệnh Gradle/Maven duy nhất phù hợp mọi cách triển khai custom rule. Dùng đúng tài liệu API/plugin và version thực tế để tạo task, thay vì sao chép một lệnh giả không thể chạy.

## 17. Các bẫy cần nhớ khi tối ưu một rule

| Tối ưu/giả định | Có thể làm tốt hơn | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Chỉ xét return type `byte[]` | Giảm candidate methods | Bỏ `Object` hoặc generic return chứa byte[] |
| Chỉ duyệt public getters | Ít method | Bỏ protected/package-private escape thông qua caller |
| Không phân tích helper | Nhanh hơn | Bỏ identity/alias qua callee |
| Gộp objects theo type | Ít heap nodes | Mất precision, FP từ points-to quá rộng |
| Dùng call graph thô | Bao phủ nhiều virtual targets | FP từ implementation không thể được nạp |
| Chỉ chọn một virtual target | Nhanh | FN do subclass/DI/plugin mới |
| Bỏ synthetic methods | Ít findings trùng | Phải chuyển đúng tới source implementation |
| Cache summaries | Giảm tính toán | Stale sau đổi helper/hierarchy/rules |
| Giới hạn path budget | Giữ thời gian ổn định | Cần báo UNKNOWN hoặc chính sách conservative |

**Tăng tốc có ý nghĩa nếu giữ đúng hợp đồng phát hiện đã công bố.** Không được định nghĩa lại “an toàn” chỉ để rule chạy nhanh hơn hoặc giảm số findings.

## 18. Quy trình thiết kế và kiểm thử từ đầu tới cuối

**Bước 1 — Viết thuộc tính chính xác.** Ví dụ “không trả/live-store alias của `byte[]` nội bộ qua boundary công khai” và làm rõ IN/OUT có được áp cho private helper hay không.

**Bước 2 — Xác định phạm vi.** Cần phân tích trực tiếp `byte[]` hay cả nested arrays, generic containers, ByteBuffer và ownership annotations?

**Bước 3 — Chọn thông tin ngữ nghĩa.** AST symbols, method descriptors, generic signatures, class hierarchy, points-to, CFG và interprocedural summaries.

**Bước 4 — Xây positive và negative fixtures.** Bắt đầu với `LeakyBuffer`/`DefensiveBuffer`, giữ source và expected findings trong test harness độc lập.

**Bước 5 — Thêm trường hợp gây nhầm.** Class trùng tên, local shadow, overload, static/virtual target, generic erasure, bridge, subclass override, helper và alias branch.

**Bước 6 — So khớp raw finding identities.** Không chỉ so số lượng; yêu cầu đúng rule ID, method signature và đường gốc của alias.

**Bước 7 — Kiểm tra runtime behavior khi cần.** JUnit giúp chứng minh một đường alias thật, nhưng không thay thế static rule tests.

**Bước 8 — Đo false positive/false negative.** Chỉ đánh giá theo phạm vi rule đã công bố; ghi unknown và giới hạn model riêng.

**Bước 9 — Kiểm tra incremental.** Sửa helper từ `duplicate` sang `identity`, bảo đảm các caller phụ thuộc được invalidated nếu analyzer hỗ trợ cache.

**Bước 10 — Đưa vào CI với completeness gate.** Nếu rule bị tắt, class không được quét, task timeout hoặc report bị filter, không được tuyên bố kiểm thử đạt.

**Bước 11 — Đánh giá báo cáo thực.** Bắt đầu review từ symbol, call target, points-to, path condition và policy; suppress chỉ khi có bằng chứng, phạm vi nhỏ và lý do cụ thể.

**Bước 12 — Duy trì regression suite.** Mỗi ca FP/FN mới trở thành fixture; khi nâng compiler/analyzer, chạy lại oracle trên class files của revision hiện tại.

## 19. Bài tập tự kiểm tra

**Câu 1.** Vì sao hai class đều tên `Record` không nhất thiết là cùng một type?

**Đáp án:** Package, nesting/binary name và symbol identity có thể khác. Một rule cần phân giải loại thực, không so simple name.

**Câu 2.** `@SuppressWarnings` có làm `List<String>` an toàn nếu dùng raw list chứa `Integer` không?

**Đáp án:** Không. Nó chỉ có thể chặn chẩn đoán compiler; runtime vẫn có thể gặp `ClassCastException` khi caller lấy phần tử với kỳ vọng String.

**Câu 3.** Hai method `consume(List<String>)` và `consume(List<Integer>)` có overload hợp lệ không?

**Đáp án:** Không. Cả hai có cùng erasure `consume(List)` và gây name clash ở Java source.

**Câu 4.** Với hai overload `view(Object)` và `view(byte[])`, biến khai báo `Object x = new byte[2]` sẽ chọn method nào ở `view(x)`?

**Đáp án:** `view(Object)`, vì overload resolution dựa trên static type của biểu thức `x`.

**Câu 5.** Vì sao `return data` chưa đủ để kết luận trả alias field?

**Đáp án:** `data` có thể là local shadow field, và local có thể trỏ bản sao. Cần resolved symbol, reaching definitions và points-to.

**Câu 6.** `private final byte[] data` đã ngăn mọi thay đổi phần tử chưa?

**Đáp án:** Chưa. Modifier final ngăn gán lại reference field, không làm nội dung mảng immutable.

**Câu 7.** Khi `ChildPrinter` khai báo `display(String)` còn `BasePrinter` có `display(Object)`, đó là override hay overload?

**Đáp án:** Overload. Danh sách kiểu tham số khác nhau, không override cùng signature.

**Câu 8.** Khi biến khai báo `BaseBuffer` trỏ instance `SafeChildBuffer`, lời gọi instance `bytes()` chạy implementation nào?

**Đáp án:** Theo dynamic dispatch, gọi override `SafeChildBuffer.bytes()`.

**Câu 9.** Vì sao bridge method có thể làm rule bytecode báo trùng?

**Đáp án:** Compiler có thể sinh một method synthetic/bridge ủy quyền cho implementation nguồn; nếu detector coi cả hai là hai lỗi độc lập, một đường escape bị báo hai lần.

**Câu 10.** `List.copyOf(List<byte[]>)` có ngăn caller sửa từng mảng phần tử không?

**Đáp án:** Không. Nó tạo list không sửa cấu trúc qua API nhưng không deep-copy các mảng bên trong.

**Câu 11.** `byte[][]` được clone có sao chép các hàng `byte[]` không?

**Đáp án:** Không. `clone()` ở mức mảng ngoài là shallow copy, nên các inner arrays vẫn có thể được chia sẻ.

**Câu 12.** `ByteBuffer.wrap(data)` có tạo một bản sao độc lập của `data` không?

**Đáp án:** Không. Nó tạo view backed by cùng array; một buffer writable có thể sửa array.

**Câu 13.** Rule OUT muốn phát hiện `return identity(data)` cần thông tin gì?

**Đáp án:** Summary hoặc phân tích body của `identity` chứng minh giá trị trả là alias của tham số, và dataflow nối tham số tới field nội bộ.

**Câu 14.** Một finding tại method mang tên `bytes` có đủ để biết overload bị lỗi chưa?

**Đáp án:** Chưa. Cần owner symbol, parameter descriptor, call target và path/alias của return.

**Câu 15.** Vì sao unit test cho thấy `LeakyBuffer` bị thay đổi từ ngoài chưa chứng minh checker static hoạt động đúng?

**Đáp án:** Unit test thực thi một số đầu vào; cần chạy analyzer và đối chiếu raw finding IDs/locations theo expected oracle.

**Câu 16.** Sau refactor `return data` thành `return data.clone()`, oracle OUT nên thay đổi thế nào?

**Đáp án:** Finding OUT của method đó phải biến mất nếu chỉ có đường trả clone và tool phân tích đúng ngữ nghĩa `byte[]` clone.

**Câu 17.** Nếu detector bỏ qua generic wrapper, có được gọi `Holder<byte[]>` “an toàn” không?

**Đáp án:** Không. Phải báo phạm vi không hỗ trợ hoặc UNKNOWN; thiếu finding vì detector chưa xét không phải bằng chứng an toàn.

**Câu 18.** Vì sao thêm subtype mới có thể làm rule call-site-level thay đổi kết quả dù source caller không đổi?

**Đáp án:** Tập dynamic targets của virtual call thay đổi; implementation mới có thể trả alias hoặc có side effect khác, nên summaries và findings ở caller cần tính lại.

**Câu 19.** Trong test harness, vì sao `expected 2 findings` và `actual 2 findings` chưa đủ để PASS?

**Đáp án:** Hai tập có thể chứa identity/location khác nhau. Cần so đúng rule, owner, signature, trace và scope.

**Câu 20.** Nếu analyzer timeout ở một method nhưng report không có finding, trạng thái đúng là gì?

**Đáp án:** Partial/UNKNOWN hoặc incomplete theo tool, không phải “đã chứng minh không có lỗi”. Cần xác minh rule/target completion.

## Ghi nhớ

- **Kiểu và phương thức phải được nhận diện bằng symbol/chữ ký**, không chỉ bằng chuỗi tên: trùng simple name, local shadow và overload dễ khiến rule match sai.
- **Generic erasure và bridge methods** làm bytecode khác source; matcher cần xử lý descriptors, generic metadata và compiler-generated methods mà không báo trùng.
- **Overload được chọn ở compile time; override/dynamic dispatch phụ thuộc runtime receiver.** Lẫn hai cơ chế gây sai call targets.
- **Alias là quan hệ giữa references và heap objects**: `final` không làm mảng immutable, copy nông không bảo đảm deep isolation, và helper/branch có thể giữ hoặc cắt alias.
- **Kiểm thử rule phải có positive, negative, boundary, metamorphic và regression cases**, so raw finding identities, bảo toàn scope/rules/completion trong IDE, build và CI.
- **Không có finding chỉ có ý nghĩa trong phạm vi rule đã hỗ trợ và đã thực sự chạy**; với unknown, timeout hoặc thiếu model, phải báo giới hạn thay vì khẳng định an toàn.
