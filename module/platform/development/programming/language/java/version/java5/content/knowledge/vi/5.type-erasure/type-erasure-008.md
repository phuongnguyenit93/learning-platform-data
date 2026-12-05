# Giới hạn tạo mảng kiểu tham số hóa

**Generics** được đưa vào Java 5 và vẫn là nền tảng của Java hiện đại. Một quy tắc thường gây bất ngờ là Java cho phép tạo `String[]`, `Integer[]` hoặc `List<?>[]`, nhưng **không cho tạo trực tiếp** `List<String>[]` bằng biểu thức `new List<String>[n]`. Tương tự, trong lớp hay phương thức generic, không được viết `new T[n]`.

Quy tắc này bắt nguồn từ sự khác biệt giữa **mảng** và **generics**: mảng biết kiểu thành phần khi chạy và kiểm tra phép gán phần tử; còn đối số kiểu generic thường bị xóa bởi **type erasure**. Nếu cho phép tạo tùy ý mảng có thành phần là một kiểu tham số hóa cụ thể, việc kiểm tra của mảng tại runtime sẽ không bảo đảm được hợp đồng generic mà trình biên dịch đã đặt ra.

Bài học này giải thích nguyên nhân, các khai báo hợp lệ, những lỗi có thể gặp, và những cách thiết kế vẫn được khuyến nghị hiện nay. Những API xuất hiện sau Java 5 được ghi rõ thời điểm bổ sung.

## 1. Hiện tượng: khai báo được nhưng không tạo trực tiếp được

Xét một chương trình muốn chứa nhiều danh sách chuỗi:

```java
import java.util.List;

class Example {
    List<String>[] groups; // Khai báo biến/trường: hợp lệ

    void create() {
        // groups = new List<String>[3]; // LỖI BIÊN DỊCH
    }
}
```

Java cho phép **khai báo kiểu biến** `List<String>[]` nhưng từ chối **biểu thức tạo mảng** `new List<String>[3]`. Tương tự:

```java
class Bucket<T> {
    private T[] elements; // Khai báo được

    Bucket(int size) {
        // elements = new T[size]; // LỖI BIÊN DỊCH: generic array creation
    }
}
```

Không có mâu thuẫn: cú pháp khai báo một biến có kiểu mảng và cú pháp cấp phát một mảng mới tuân theo các quy tắc khác nhau. Vấn đề nằm ở việc **kiểm tra kiểu thành phần** tại thời điểm tạo và sử dụng mảng.

Các ví dụ dưới đây cho thấy giới hạn cụ thể:

| Biểu thức | Hợp lệ? | Lý do |
| --- | --- | --- |
| `new String[3]` | Có | `String` là kiểu thành phần biết được ở runtime. |
| `new int[3]` | Có | Kiểu nguyên thủy `int` được biểu diễn trực tiếp ở runtime. |
| `new List<?>[3]` | Có | `List<?>` là kiểu *reifiable* theo quy tắc của Java. |
| `new Map<?, ?>[3]` | Có | Mọi đối số kiểu đều là wildcard không giới hạn. |
| `new List[3]` | Có về cú pháp | Đây là mảng của **raw type**, dễ làm mất kiểm tra kiểu; không nên dùng trong mã mới. |
| `new List<String>[3]` | Không | `List<String>` không phải kiểu thành phần reifiable. |
| `new ArrayList<Integer>[3]` | Không | Đối số kiểu cụ thể `Integer` không được giữ đầy đủ khi chạy. |
| `new List<? extends Number>[3]` | Không | Wildcard có cận trên này không phải kiểu reifiable. |
| `new List<? super Integer>[3]` | Không | Wildcard có cận dưới này không phải kiểu reifiable. |
| `new T[3]` với `<T>` generic | Không | `T` là biến kiểu, không phải kiểu thành phần reifiable. |

**Điểm then chốt:** lệnh `new List<?>[3]` hợp lệ không có nghĩa có thể bảo đảm các phần tử là `List<String>`. Chúng chỉ được bảo đảm là các đối tượng phù hợp với `List<?>`.

## 2. Vì sao mảng và generics có quy tắc khác nhau?

### 2.1. Mảng kiểm tra kiểu thành phần tại runtime

Mảng Java là **covariant**: nếu `String` là kiểu con của `Object`, thì `String[]` có thể được gán cho biến `Object[]`. Tuy nhiên, đối tượng mảng thực tế vẫn nhớ kiểu thành phần `String` và kiểm tra khi ghi:

```java
Object[] objects = new String[2];
objects[0] = "hợp lệ";

try {
    objects[1] = Integer.valueOf(42); // Biên dịch được
} catch (ArrayStoreException ex) {
    System.out.println("Mảng thực tế chỉ nhận String");
}
```

Phép gán `Object[] objects = new String[2]` hợp lệ do tính covariance. Việc ghi `Integer` không hợp lệ **theo kiểu thành phần thật của mảng** nên Java ném `ArrayStoreException`, ngăn chặn việc lưu sai kiểu.

### 2.2. Generics kiểm tra kiểu chủ yếu khi biên dịch

Ngược lại, generics Java là **invariant**:

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = new ArrayList<String>();
// List<Object> objects = words; // LỖI BIÊN DỊCH
List<?> unknown = words;         // Hợp lệ: wildcard
```

Ở runtime, `new ArrayList<String>()` và `new ArrayList<Integer>()` đều là các đối tượng của lớp `ArrayList`. Thông tin `String` hoặc `Integer` trong đối số kiểu phần lớn được sử dụng để kiểm tra mã nguồn rồi bị xóa khi biên dịch (*type erasure*). Runtime không có một lớp mảng riêng mang đầy đủ ý nghĩa “mảng chứa chính xác các `List<String>`”.

### 2.3. Nếu `new List<String>[n]` được cho phép thì sao?

Giả sử biểu thức không hợp lệ này được Java cho phép:

```java
// GIẢ ĐỊNH — đoạn mã sau không thể biên dịch nguyên trạng:
// List<String>[] array = new List<String>[1];
// Object[] aliases = array;
// aliases[0] = Arrays.asList(123);
// String item = array[0].get(0);
```

Tại runtime, mảng nhiều khả năng chỉ có khả năng kiểm tra đối tượng phần tử là `List`. Một `List<Integer>` vẫn là `List`, nên phép gán qua `Object[]` có thể vượt qua kiểm tra của mảng. Nhưng khi đọc qua biến `List<String>[]`, mã gọi lại mong đợi một `String` và có thể nhận `ClassCastException`.

Java cấm cấp phát trực tiếp kiểu mảng không *reifiable* để không tạo ra tình huống mâu thuẫn này ngay từ một phép `new` tưởng như an toàn. Quy tắc giúp giảm nguy cơ **heap pollution**: một biến có kiểu tham số hóa nhưng tham chiếu tới dữ liệu không đáp ứng hợp đồng kiểu đó.

## 3. Kiểu *reifiable* là gì?

Một kiểu được gọi là *reifiable* khi có đủ thông tin cần thiết để kiểm tra kiểu đó tại runtime. Trong bối cảnh tạo mảng, các nhóm quan trọng gồm:

- Kiểu nguyên thủy, như `int`, `double`.
- Kiểu lớp hoặc giao diện **không generic**, như `String`, `Number`.
- **Raw type**, như `List`: reifiable về mặt kỹ thuật nhưng thường làm suy yếu kiểm tra kiểu ở mã nguồn.
- Kiểu tham số hóa mà **tất cả đối số kiểu đều là wildcard không giới hạn**, như `List<?>` hoặc `Map<?, ?>`.
- Mảng có kiểu thành phần reifiable, như `String[]` hoặc `List<?>[]`.

`List<String>` **không reifiable** vì runtime không thể kiểm tra đầy đủ đối số kiểu `String`. `List<? extends Number>` cũng không reifiable: nó ràng buộc wildcard với `Number`, vượt quá dạng wildcard không giới hạn mà runtime có thể biểu diễn đầy đủ theo quy tắc này.

Ví dụ:

```java
List<?>[] unknownLists = new List<?>[2];
List<String> words = new ArrayList<String>();
words.add("Java");
unknownLists[0] = words;

List<Integer> numbers = new ArrayList<Integer>();
numbers.add(42);
unknownLists[1] = numbers;

Object firstFromSecondList = unknownLists[1].get(0);
System.out.println(firstFromSecondList); // 42
```

Đoạn trên biên dịch và chạy được khi import các kiểu collection tương ứng. Giá trị đọc qua `unknownLists[1].get(0)` được bảo đảm ở mức kiểu tĩnh `Object`; lập trình viên không được tự giả định mọi danh sách đều chứa `String`. Ngay cả khi biết một phần tử hiện đang tham chiếu `List<String>`, ta vẫn không được tự đổi kiểu của cả `unknownLists` thành `List<String>[]` mà bỏ qua kiểm tra.

**Phân biệt với `instanceof`:** `value instanceof List<?>` được phép; `value instanceof List<String>` không được phép, vì `List<String>` không reifiable. Đây cũng là hệ quả của nguyên tắc runtime không biết đầy đủ đối số kiểu cụ thể.

## 4. Nhìn thấy heap pollution và lỗi runtime trong ví dụ thực tế

Không nên tạo mảng generic bằng ép kiểu không kiểm tra. Đoạn sau **cố ý minh họa kỹ thuật nguy hiểm** để thấy lý do quy tắc tồn tại:

```java
import java.util.ArrayList;
import java.util.List;

public class UnsafeArrayDemo {
    public static void main(String[] args) {
        @SuppressWarnings("unchecked")
        List<String>[] strings =
                (List<String>[]) new List<?>[1]; // Ép kiểu unchecked

        Object[] alias = strings;
        List<Integer> numbers = new ArrayList<Integer>();
        numbers.add(123);
        alias[0] = numbers; // Runtime chỉ kiểm tra là một List

        try {
            String value = strings[0].get(0); // ClassCastException
            System.out.println(value);
        } catch (ClassCastException ex) {
            System.out.println("Mảng chứa List<Integer>, không phải List<String>");
        }
    }
}
```

Phân tích:

1. `new List<?>[1]` hợp lệ vì kiểu thành phần là reifiable.
2. Ép kiểu thành `List<String>[]` không thể được kiểm tra đầy đủ, nên trình biên dịch phát ra cảnh báo `unchecked`. Annotation ở đây chỉ dùng để giữ ví dụ tập trung vào hành vi, **không khiến ép kiểu trở nên an toàn**.
3. Biến `alias` có kiểu `Object[]`. Runtime chấp nhận đối tượng `List<Integer>` vì kiểu thành phần runtime của mảng là `List`.
4. Biểu thức `strings[0].get(0)` được trình biên dịch nhìn nhận là `String`. Khi nhận một `Integer`, phép kiểm tra kiểu trên kết quả đọc thất bại và gây `ClassCastException`.

So sánh hai trường hợp:

| Tình huống | Kiểm tra nào thất bại? | Lỗi thường thấy |
| --- | --- | --- |
| Ghi `Integer` vào đối tượng mảng `String[]` qua biến `Object[]` | Kiểu thành phần runtime `String` | `ArrayStoreException` ngay khi ghi |
| Ghi `List<Integer>` vào mảng runtime `List[]` nhưng lại sử dụng qua biến `List<String>[]` | Kiểu generic mà mã nguồn tin tưởng bị vi phạm | Có thể `ClassCastException` khi đọc phần tử bên trong |

Vì vậy, **đừng dùng unchecked cast để lách quy tắc tạo mảng generic** chỉ nhằm tránh viết một collection lồng nhau. Phần lớn trường hợp có một cách biểu diễn an toàn và dễ hiểu hơn.

## 5. Cách nên chọn: `List<List<T>>` thay cho mảng của danh sách generic

Nếu muốn quản lý một nhóm danh sách, phương án thường phù hợp nhất là **collection lồng nhau**:

```java
import java.util.ArrayList;
import java.util.List;

public class GroupsExample {
    public static void main(String[] args) {
        List<List<String>> groups = new ArrayList<List<String>>();

        List<String> teamA = new ArrayList<String>();
        teamA.add("An");
        teamA.add("Bình");
        groups.add(teamA);

        List<String> teamB = new ArrayList<String>();
        teamB.add("Chi");
        groups.add(teamB);

        String firstName = groups.get(0).get(0);
        System.out.println(firstName); // An

        for (List<String> group : groups) {
            System.out.println(group);
        }
    }
}
```

Ưu điểm:

1. `List<List<String>>` mô tả **đầy đủ hai tầng kiểu** tại nơi sử dụng mà không cần cấp phát mảng có kiểu thành phần không reifiable.
2. Có thể thêm hoặc xóa nhóm khi cần, tùy implementation.
3. Mỗi phần tử trả về từ `groups.get(index)` có kiểu tĩnh `List<String>`; giá trị bên trong cũng là `String`.
4. Không cần ép kiểu không kiểm tra hoặc suppression của cảnh báo `unchecked`.

Nếu số nhóm cố định, có thể chủ động tạo đủ các danh sách ngay từ đầu:

```java
int groupCount = 3;
List<List<String>> groups = new ArrayList<List<String>>(groupCount);

for (int i = 0; i < groupCount; i++) {
    groups.add(new ArrayList<String>());
}

groups.get(1).add("Java");
```

**Chú ý:** Tham số `groupCount` truyền vào constructor `ArrayList` chỉ đặt **dung lượng ban đầu** (*capacity*), chưa làm `size()` trở thành `groupCount`. Vòng lặp `add` mới tạo ra ba phần tử để có thể dùng `get(1)`.

Trong Java 7 trở lên, có thể viết gọn `new ArrayList<>()` nhờ cú pháp *diamond*. Ví dụ ở trên dùng cách viết tương thích Java 5.

## 6. Khi thực sự cần một mảng: ưu tiên kiểu thành phần cụ thể

Quy tắc cấm `new List<String>[n]` **không cấm** tạo mảng của kiểu thường như `String`, `Integer` hoặc `BigDecimal`. Khi API yêu cầu mảng của phần tử thông thường, hãy dùng đúng kiểu runtime:

```java
String[] names = new String[2];
names[0] = "An";
names[1] = "Bình";
```

Nếu đang có một `List<String>` và cần chuyển sang `String[]`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("An");
names.add("Bình");

String[] array = names.toArray(new String[0]);
System.out.println(array[1]); // Bình
```

`Collection.toArray(T[] array)` là API có từ trước Java 5 và được sử dụng với chữ ký generic trong Java 5. Mảng mẫu `new String[0]` cung cấp **kiểu thành phần runtime `String`**, cho phép thư viện tạo mảng có kiểu đúng khi cần.

Điều này **không giải quyết trực tiếp** bài toán tạo `List<String>[]`: viết `new List<String>[0]` làm đối số `toArray` vẫn bị cấm. Khi phần tử của collection chính là một kiểu generic tham số hóa, ưu tiên giữ cấu trúc `List<List<String>>`.

Java 11 bổ sung overload `Collection.toArray(IntFunction<T[]>)`, thường dùng dưới dạng `names.toArray(String[]::new)`. Đây là lựa chọn hiện đại khi dự án hỗ trợ Java 11+, nhưng bản chất vẫn cần một cách tạo mảng có **kiểu thành phần runtime cụ thể**.

## 7. Tham số kiểu `T` trong lớp generic: ba cách giải quyết

Giả sử một lớp generic muốn chứa `T[]`:

```java
class Buffer<T> {
    private T[] elements; // Hợp lệ

    Buffer(int size) {
        // elements = new T[size]; // Không hợp lệ
    }
}
```

Có ba hướng thiết kế phổ biến, tùy hợp đồng API.

### 7.1. Lưu `List<T>` thay vì `T[]`

```java
import java.util.ArrayList;
import java.util.List;

final class SafeBuffer<T> {
    private final List<T> values = new ArrayList<T>();

    void add(T value) {
        values.add(value);
    }

    T get(int index) {
        return values.get(index);
    }
}

SafeBuffer<String> buffer = new SafeBuffer<String>();
buffer.add("hello");
String value = buffer.get(0);
```

Đây là cách đơn giản khi không có yêu cầu bắt buộc về mảng. Trình biên dịch bảo vệ quan hệ kiểu giữa `add` và `get`.

### 7.2. Nhận sẵn mảng đúng kiểu từ người gọi

```java
final class ArrayBuffer<T> {
    private final T[] values;

    ArrayBuffer(T[] values) {
        this.values = values;
    }

    T get(int index) {
        return values[index];
    }

    void set(int index, T value) {
        values[index] = value;
    }
}

ArrayBuffer<String> buffer =
        new ArrayBuffer<String>(new String[3]);
buffer.set(0, "Java");
System.out.println(buffer.get(0)); // Java
```

Lớp không phải tự viết `new T[3]`. Người gọi đã cung cấp `String[]` với kiểu runtime cụ thể. Mảng được đưa vào constructor có thể bị chỉnh sửa qua tham chiếu khác; nếu cần kiểm soát tính bất biến hoặc quyền sở hữu dữ liệu, thiết kế nên cân nhắc **sao chép phòng vệ**.

### 7.3. Truyền `Class<T>` và tạo mảng bằng reflection

Khi cần cấp phát mảng trong mã generic và có thể biết kiểu thành phần runtime, `java.lang.reflect.Array.newInstance` là một lựa chọn:

```java
import java.lang.reflect.Array;

public final class ArrayFactory {
    private ArrayFactory() {
    }

    public static <T> T[] create(Class<T> componentType, int length) {
        @SuppressWarnings("unchecked")
        T[] result = (T[]) Array.newInstance(componentType, length);
        return result;
    }

    public static void main(String[] args) {
        String[] values = create(String.class, 3);
        values[0] = "Java";
        System.out.println(values.getClass().getComponentType()); // class java.lang.String
    }
}
```

Vì `String.class` cho biết kiểu thành phần runtime, `Array.newInstance` tạo đúng đối tượng mảng `String[]`. Phép ép kiểu sang `T[]` vẫn phát ra cảnh báo `unchecked` do `T` là tham số kiểu; annotation ở đây được giới hạn đúng trên biến cục bộ nơi phát sinh cảnh báo.

**Giới hạn quan trọng:** Không có `List<String>.class` trong Java. `List.class` chỉ mô tả lớp/giao diện `List`, không mang thông tin về đối số kiểu `String`. Vì vậy, đưa `List.class` vào factory không biến việc tạo mảng `List<String>[]` thành một thao tác kiểm tra đầy đủ kiểu generic tại runtime. Cách dùng `Class<T>` phù hợp nhất khi `T` tương ứng với kiểu runtime có thể mô tả cụ thể, như `String`.

## 8. Generic varargs: trường hợp liên quan đến mảng không reifiable

Cú pháp **varargs** xuất hiện trong Java 5. Khi gọi một phương thức có tham số cuối `T...`, trình biên dịch có thể tạo một mảng để truyền các đối số. Đây là lý do generic varargs có liên hệ chặt chẽ với giới hạn tạo mảng kiểu tham số hóa:

```java
import java.util.List;

class Reports {
    static void printGroups(List<String>... groups) {
        for (List<String> group : groups) {
            System.out.println(group);
        }
    }
}
```

Phương thức trên có thể biên dịch nhưng thường nhận **cảnh báo về kiểu varargs không reifiable** tại khai báo hoặc nơi gọi. Dù tên kiểu khai báo là `List<String>...`, tham số varargs được biểu diễn bằng mảng khi chạy, và mảng này không thể kiểm tra đầy đủ đối số kiểu `String`.

Đây không chỉ là cảnh báo hình thức. Ví dụ sau cố ý tạo **heap pollution**:

```java
import java.util.Arrays;
import java.util.List;

public class VarargsRisk {
    static void unsafe(List<String>... groups) {
        Object[] alias = groups;
        alias[0] = Arrays.asList(Integer.valueOf(99));

        String text = groups[0].get(0); // ClassCastException
        System.out.println(text);
    }

    public static void main(String[] args) {
        unsafe(Arrays.asList("safe"));
    }
}
```

Trình biên dịch có thể phát cảnh báo khi khai báo/gọi `unsafe`; đoạn mã này được đưa ra để minh họa rủi ro, không phải mẫu triển khai nên dùng. Mảng varargs có thể bị gán đối tượng `List<Integer>` qua bí danh `Object[]`, trong khi phương thức vẫn xử lý phần tử như `String`.

### 8.1. Khi cần varargs generic trong Java hiện đại

Từ **Java 7**, Java có annotation `@SafeVarargs` để tác giả xác nhận một phương thức/hàm tạo varargs không thực hiện những thao tác không an toàn với mảng varargs. Có thể dùng annotation này cho `static` và `final` methods hoặc constructors; từ **Java 9**, các phương thức instance `private` phù hợp cũng được hỗ trợ.

Ví dụ phương thức chỉ **đọc** các nhóm rồi chép phần tử sang một danh sách mới:

```java
import java.util.ArrayList;
import java.util.List;

public final class GroupJoiner {
    private GroupJoiner() {
    }

    @SafeVarargs // Java 7+
    public static <T> List<T> join(List<? extends T>... groups) {
        List<T> result = new ArrayList<T>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }
}
```

Phần thân không ghi một `List` không tương thích vào mảng `groups` và không đưa mảng `groups` ra ngoài phạm vi phương thức. Annotation giúp tránh những cảnh báo cho lời gọi an toàn; nó **không kiểm tra và sửa lỗi** cho một triển khai không an toàn. Không dùng `@SafeVarargs` để che cảnh báo khi phương thức thực sự làm lộ mảng hoặc gây heap pollution.

Nếu không cần varargs, `List<List<T>>` hoặc `Collection<? extends Collection<? extends T>>` thường dễ kiểm soát hơn vì không tạo ra mảng varargs không reifiable.

## 9. Ví dụ hoàn chỉnh: lựa chọn cấu trúc an toàn

Tệp `GenericArrayLimitsDemo.java` sau chạy được bằng các khả năng có từ Java 5. Nó cho thấy danh sách lồng nhau, mảng reifiable và mảng wildcard hợp lệ:

```java
import java.util.ArrayList;
import java.util.List;

public final class GenericArrayLimitsDemo {
    private GenericArrayLimitsDemo() {
    }

    public static void main(String[] args) {
        // 1. Nhiều danh sách chuỗi: dùng List<List<String>>.
        List<List<String>> groups = new ArrayList<List<String>>();

        List<String> firstGroup = new ArrayList<String>();
        firstGroup.add("A");
        firstGroup.add("B");
        groups.add(firstGroup);

        List<String> secondGroup = new ArrayList<String>();
        secondGroup.add("C");
        groups.add(secondGroup);

        System.out.println(groups.get(0).get(1)); // B

        // 2. Muốn mảng String[] thực sự: cấp phát hoặc toArray.
        String[] texts = firstGroup.toArray(new String[0]);
        System.out.println(texts[0]); // A

        // 3. Mảng List<?>[] được phép, nhưng không bảo đảm kiểu bên trong.
        List<?>[] unknown = new List<?>[2];
        unknown[0] = firstGroup;

        List<Integer> numbers = new ArrayList<Integer>();
        numbers.add(20);
        unknown[1] = numbers;

        Object value = unknown[1].get(0);
        System.out.println(value); // 20
    }
}
```

Chạy chương trình sẽ in:

```text
B
A
20
```

Trong ví dụ, `groups` duy trì hợp đồng `List<List<String>>` xuyên suốt hai tầng truy cập; `texts` là `String[]` có kiểm tra runtime với thành phần `String`; còn `unknown` chỉ bảo đảm mỗi phần tử là một `List<?>`, nên khi lấy phần tử từ một danh sách bên trong, kiểu an toàn chung là `Object`.

## 10. Các lỗi thường gặp và cách xử lý

| Tình huống | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| `new List<String>[10]` | Kiểu thành phần `List<String>` không reifiable. | Dùng `List<List<String>>` hoặc thay thiết kế dữ liệu. |
| `new T[10]` bên trong `class Box<T>` | Không có kiểu thành phần runtime cho biến kiểu `T`. | Lưu `List<T>`, nhận sẵn `T[]` hoặc dùng factory với `Class<T>` thích hợp. |
| `new List<? extends Number>[10]` | Wildcard có cận không reifiable. | Dùng collection lồng nhau; `List<?>[]` chỉ khi chấp nhận mất thông tin cụ thể. |
| Ép `(List<String>[]) new List<?>[n]` | Unchecked cast không đảm bảo giá trị của các phần tử phù hợp. | Tránh cast; biểu diễn bằng `List<List<String>>`. |
| Dùng `List[]` rồi gán `List<String>[]` | Dẫn đến unchecked conversion và nguy cơ heap pollution. | Dùng generics ở cả hai tầng. |
| Gọi `toArray(new List<String>[0])` | Vẫn phải tạo mảng không reifiable, nên lỗi biên dịch. | Giữ `List<List<String>>` hoặc điều chỉnh API nhận collection. |
| Tưởng `new ArrayList<List<String>>(10)` đã tạo 10 phần tử | Constructor chỉ đặt *capacity*. | Thêm 10 phần tử tường minh nếu cần kích thước thực. |
| Tưởng `List<?>[]` đảm bảo mọi danh sách chứa `String` | `?` biểu diễn một kiểu chưa biết, không cam kết `String`. | Giữ tham số kiểu trong `List<List<String>>` nếu cần hợp đồng đó. |
| Generic varargs ghi `List<Integer>` vào mảng `List<String>...` | Heap pollution có thể dẫn đến `ClassCastException`. | Không viết/làm lộ mảng varargs; cân nhắc API nhận collection. |
| Dùng `@SuppressWarnings("unchecked")` hoặc `@SafeVarargs` để bỏ mọi cảnh báo | Cảnh báo bị ẩn nhưng tính an toàn không được bảo đảm. | Thiết kế để tránh thao tác nguy hiểm; chỉ dùng annotation khi có căn cứ rõ ràng. |
| Cho rằng mảng Java và `List<T>` cùng bất biến về kiểu | Mảng có covariance, generics invariant. | Phân biệt kiểm tra kiểu runtime của mảng và kiểm tra generic khi biên dịch. |

## 11. Tự kiểm tra

### Câu 1. Chọn các biểu thức cấp phát hợp lệ

```java
new String[4]
new List<String>[4]
new List<?>[4]
new List<? extends Number>[4]
new Map<?, ?>[4]
```

**Đáp án:** `new String[4]`, `new List<?>[4]` và `new Map<?, ?>[4]` hợp lệ. Hai biểu thức còn lại không hợp lệ vì thành phần của mảng không reifiable. Với các ví dụ có `List`/`Map` cần import tương ứng.

### Câu 2. Vì sao khai báo được nhưng không tạo được?

```java
class Registry<T> {
    T[] values;

    // void init(int length) {
    //     values = new T[length];
    // }
}
```

**Đáp án:** Java cho phép biểu diễn trường kiểu `T[]` trong mã nguồn. Nhưng `T` không có thông tin kiểu thành phần cụ thể tại runtime do erasure, nên `new T[length]` bị cấm. Có thể nhận `T[]` từ người gọi hoặc dùng `List<T>`.

### Câu 3. Lỗi nào có thể xảy ra?

```java
Object[] a = new String[1];
a[0] = Integer.valueOf(1);
```

**Đáp án:** `ArrayStoreException` xuất hiện khi gán, vì đối tượng mảng thực tế có kiểu thành phần `String`. Đây là cơ chế kiểm tra runtime của mảng.

### Câu 4. Hãy sửa một thiết kế sai

Ý tưởng ban đầu:

```java
// List<Integer>[] buckets = new List<Integer>[3]; // Không hợp lệ
```

**Một cách sửa an toàn:**

```java
List<List<Integer>> buckets = new ArrayList<List<Integer>>();
for (int i = 0; i < 3; i++) {
    buckets.add(new ArrayList<Integer>());
}
buckets.get(0).add(12);
```

**Giải thích:** Cấu trúc mới cho phép truy cập theo chỉ số và giữ được kiểu `Integer` ở tầng danh sách bên trong mà không cần tạo mảng generic.

### Câu 5. `@SafeVarargs` có bảo đảm an toàn tuyệt đối không?

**Đáp án:** Không. Annotation là cam kết từ người viết rằng phần thân không làm những thao tác nguy hiểm liên quan mảng varargs. Nó không biến một phép ghi sai kiểu hoặc làm lộ mảng thành hợp lệ. Cần xem xét triển khai thực tế trước khi dùng annotation.

## 12. Ghi nhớ để áp dụng

Khi gặp lỗi **`generic array creation`**, hãy xác định kiểu thành phần của mảng có *reifiable* hay không. `String` và `List<?>` đáp ứng quy tắc đó; `T` và `List<String>` thì không. Sự khác biệt này phản ánh việc **mảng kiểm tra kiểu thành phần khi chạy**, trong khi **generics chủ yếu kiểm tra quan hệ kiểu lúc biên dịch rồi bị erasure**.

Trong đa số bài toán, dùng `List<List<T>>` thay cho mảng các `List<T>` sẽ đơn giản và giữ được tính an toàn kiểu. Nếu một API thực sự yêu cầu mảng, hãy cung cấp kiểu thành phần runtime cụ thể bằng mảng do người gọi truyền vào, `toArray(new String[0])` cho phần tử reifiable, hoặc `Class<T>` và reflection khi thích hợp. Với generic varargs, cần hiểu nguy cơ heap pollution và chỉ sử dụng `@SafeVarargs` khi phần thân thật sự an toàn.

Những quy tắc này bắt đầu cùng generics từ Java 5 và vẫn có ý nghĩa trực tiếp khi thiết kế API, sử dụng collections, varargs và mã generic trong Java hiện đại.
