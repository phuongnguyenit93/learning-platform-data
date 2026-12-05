# Nhiễm bẩn heap và cảnh báo unchecked

> **Chương:** Xóa kiểu (Type erasure)  
> **Phạm vi:** Generics của Java được giới thiệu từ Java 5 và tiếp tục được dùng trong collections, API thư viện và mã ứng dụng hiện đại. Bài học giải thích vì sao trình biên dịch phát cảnh báo `unchecked`, khi nào dữ liệu có thể bị **heap pollution** (nhiễm bẩn heap), cách lỗi xuất hiện khi chạy và những phương pháp phòng tránh hiện còn phù hợp.  
> **Môi trường thực hành:** JDK đang được nhà cung cấp duy trì, ví dụ JDK 21 hoặc JDK 25. Không cần dùng JDK 5 hay một API đã lỗi thời.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Giải thích **type erasure** khiến JVM không kiểm tra được đầy đủ `List<String>` so với `List<Integer>` tại runtime.
2. Phân biệt **cảnh báo `unchecked`**, **heap pollution** và **`ClassCastException`**: ba khái niệm liên quan nhưng không đồng nghĩa.
3. Nhận biết nguy cơ từ **raw type**, ép kiểu generic không kiểm chứng, mảng generic và **generic varargs**.
4. Dùng `List<?>`, tham số kiểu có tên, wildcard, kiểm tra phần tử bằng `Class<T>` và collection kiểm tra kiểu để xây dựng ranh giới an toàn.
5. Áp dụng `@SafeVarargs` và `@SuppressWarnings("unchecked")` đúng phạm vi, có lý do kỹ thuật.
6. Biên dịch với `-Xlint:unchecked`, `-Xlint:rawtypes`, `-Xlint:varargs` và biết khi nào cần sửa cảnh báo.

## 2. Heap pollution thực sự là gì?

Trong bối cảnh generics Java, **heap pollution** xảy ra khi một biến có kiểu tham số hóa trỏ đến một đối tượng thực tế **không phù hợp với kiểu tham số hóa đó**. Trường hợp dễ thấy là một `List<String>` bị đưa vào phần tử `Integer` thông qua một tham chiếu dùng **raw type**:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("Lan");

List raw = names;   // Raw type; mất kiểm tra tham số <String>.
raw.add(123);       // Cảnh báo: unchecked call to add(E).

String first = names.get(0); // "Lan"
// String second = names.get(1); // ClassCastException khi chạy.
```

Một đối tượng `ArrayList` duy nhất được nhìn qua hai tham chiếu `names` và `raw`. Đường đi qua `raw` cho phép thêm một `Integer` mà không được trình biên dịch kiểm tra kiểu phần tử; khi đọc lại qua `List<String>`, một phép ép kiểu do trình biên dịch chèn vào sẽ thất bại.

**Nhiễm bẩn heap không có nghĩa là rò rỉ bộ nhớ, lỗi bộ gom rác hay heap JVM bị hỏng ở mức bit.** Đây là lỗi **tính nhất quán của hệ thống kiểu generic**: hợp đồng kiểu của biến và dữ liệu được tham chiếu không còn khớp.

### Ba khái niệm thường bị nhầm

| Khái niệm | Xảy ra khi nào? | Có tự đồng nghĩa với lỗi runtime? |
| --- | --- | --- |
| **Unchecked warning** | Trình biên dịch không chứng minh được đầy đủ tính an toàn kiểu của một phép toán. | Không. Có thể có cảnh báo nhưng dữ liệu vẫn đúng. |
| **Heap pollution** | Một đối tượng được truy cập qua kiểu tham số hóa không phù hợp với nội dung/kiểu thực tế của nó. | Không nhất thiết báo lỗi ngay. |
| **`ClassCastException`** | Một phép ép kiểu tại runtime thất bại, thường khi lấy phần tử qua tham chiếu generic đã bị nhiễm bẩn. | Là lỗi runtime cụ thể; có thể do nhiều nguyên nhân khác ngoài generics. |

Ví dụ, `(List<String>) someObject` có thể tạo cảnh báo `unchecked cast` ngay khi biên dịch. Nếu đối tượng thực tế là danh sách chỉ chứa chuỗi thì có thể không phát sinh lỗi. Nếu bên trong có số nguyên, chương trình có thể chạy qua nhiều bước rồi mới gặp `ClassCastException` khi đọc phần tử như một `String`.

## 3. Vì sao type erasure tạo ra khoảng trống kiểm tra kiểu?

Java generics chủ yếu được kiểm tra tại **thời điểm biên dịch**. Theo cơ chế *type erasure* (xóa kiểu), các đối số kiểu như `String` hoặc `Integer` không được duy trì như những tham số kiểu có thể kiểm tra tùy ý trên đối tượng `ArrayList` khi chạy.

```java
List<String> text = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

System.out.println(text.getClass() == numbers.getClass()); // true
```

Cả hai đối tượng trên có lớp runtime là `java.util.ArrayList`. Trình biên dịch kiểm tra việc thêm và lấy phần tử dựa trên tham số kiểu trong **mã nguồn**, đồng thời chèn các phép ép kiểu phù hợp tại vị trí cần thiết.

Có thể hình dung:

```java
List<String> words = new ArrayList<String>();
String item = words.get(0);
```

Sau erasure, lời gọi `get` thực tế trả một `Object`; khi sử dụng như `String`, bytecode có kiểm tra kiểu `String` tại runtime. Nếu danh sách đã nhận phần tử sai kiểu qua đường không kiểm tra, chính bước này thường ném ngoại lệ.

### Điều JVM có thể kiểm tra và không thể kiểm tra

| Biểu thức / thao tác | Có thể kiểm tra đầy đủ tham số kiểu tại runtime? | Giải thích |
| --- | --- | --- |
| `value instanceof List<?>` | Kiểm tra được lớp `List`, không kiểm tra kiểu phần tử. | `List<?>` là kiểu reifiable trong ngữ cảnh này. |
| `value instanceof List<String>` khi `value` là `Object` | Không được phép như một kiểm tra kiểu generic tùy ý. | JVM không có thông tin tham số `String` của một danh sách bất kỳ. |
| `(List<String>) value` khi `value` là `Object` | Không. | Thường báo `unchecked cast`; runtime chỉ kiểm tra phần `List`. |
| `String text = words.get(0)` với `words` là `List<String>` | Có thể kiểm tra `String` khi đọc phần tử. | Compiler chèn phép ép kiểu đối với giá trị được lấy ra. |

Không nên suy luận rằng “trong runtime mọi kiểu generic đều biến mất hoàn toàn”. Thông tin khai báo generic vẫn có thể được lưu trong metadata của class/method để reflection đọc (`getGenericReturnType()`, v.v.). Điều **không được bảo đảm** là có thể kiểm tra tham số kiểu cụ thể của mọi **đối tượng** tại runtime.

## 4. Những nguồn phát sinh unchecked warning

### 4.1. Raw type và unchecked method invocation

**Raw type** là dạng dùng tên kiểu generic nhưng bỏ các đối số kiểu: `List`, `Map`, `Class`. Java vẫn cho phép dạng này nhằm duy trì tương thích với mã cũ, nhưng nó dễ vô hiệu hóa kiểm tra generic.

```java
List<String> names = new ArrayList<String>();
List raw = names;  // -Xlint:rawtypes.
raw.add(42);       // -Xlint:unchecked.
```

Cách sửa khi thực sự muốn danh sách chuỗi:

```java
List<String> names = new ArrayList<String>();
names.add("Java"); // Kiểm tra kiểu đầy đủ.
// names.add(42);  // Lỗi biên dịch, ngăn dữ liệu sai từ đầu.
```

Nếu chỉ cần xem các phần tử của danh sách **không biết kiểu**, dùng `List<?>` thay raw type:

```java
static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

`List<?>` vẫn là kiểu generic được kiểm tra; nó cho phép **đọc** mọi phần tử dưới dạng `Object` và không cho chèn một giá trị khác `null` vào vị trí phần tử chưa biết kiểu.

### 4.2. Unchecked conversion và unchecked assignment

```java
List raw = new ArrayList();
List<String> labels = raw; // Cảnh báo unchecked conversion.
```

Trình biên dịch không thể xác minh rằng mọi phần tử có trong `raw` đều là `String`. Một khai báo đích có kiểu `List<String>` không tự động kiểm tra hay chuyển đổi từng phần tử.

**Sửa đúng:** sửa API gốc để trả về `List<String>`, hoặc giữ dữ liệu dưới dạng `List<?>` và kiểm tra từng phần tử trước khi tạo danh sách có kiểu đích.

### 4.3. Unchecked cast

```java
Object external = new ArrayList<Integer>();

// Chỉ kiểm tra được rằng external là một List.
// Không kiểm chứng được <String> trong runtime:
List<String> labels = (List<String>) external; // Unchecked cast.

// labels.get(0) sẽ thất bại nếu trong list có Integer.
```

Cảnh báo này **không biến mất** chỉ vì ta “biết chắc” dữ liệu đúng. Nếu thực sự có một bất biến bên ngoài bảo đảm kiểu, cần ghi lại và kiểm chứng bất biến đó tại ranh giới dữ liệu. Trong đa số trường hợp, thiết kế lại chữ ký hoặc kiểm tra từng phần tử an toàn hơn.

### 4.4. Generic varargs và mảng mang kiểu không reifiable

Các kiểu như `List<String>` là **non-reifiable**: tham số `String` không thể được kiểm tra đầy đủ khi chạy. Do vậy, không được tạo mảng bằng:

```java
// Sai: generic array creation.
// List<String>[] groups = new List<String>[2];
```

Một tham số varargs dạng `List<String>...` về mặt vận hành sử dụng mảng (`List<String>[]` về mặt khai báo nguồn, và mảng có thành phần bị erasure thành `List[]`). Điều này có thể tạo đường đi để nhiễm bẩn heap nếu phương thức làm lộ hoặc sửa mảng một cách không an toàn.

## 5. Ví dụ quan trọng: heap pollution qua generic varargs

Xem ví dụ **cố ý không an toàn** sau. Các dòng liên quan đến `@SafeVarargs` sẽ được giải thích ở phần tiếp theo.

```java
import java.util.Arrays;
import java.util.List;

public class UnsafeVarargsExample {

    static void breakTypeSafety(List<String>... lists) {
        Object[] array = lists;             // Mảng List[] cũng là Object[].
        array[0] = Arrays.asList(123);      // Được chấp nhận lúc chạy.
        String value = lists[0].get(0);    // ClassCastException.
        System.out.println(value);
    }

    public static void main(String[] args) {
        breakTypeSafety(Arrays.asList("Java"));
    }
}
```

Có ba bước cần hiểu:

1. Trình biên dịch không tạo trực tiếp một mảng có kiểu phần tử `List<String>` được kiểm chứng đầy đủ; nó dùng mảng sau erasure và có thể phát cảnh báo cho khai báo/cách gọi generic varargs.
2. `Object[] array = lists` tạo **một tham chiếu khác đến cùng mảng**. Phần tử của mảng runtime là một `List`; do `Arrays.asList(123)` cũng là `List`, phép gán `array[0] = ...` không bị chặn bởi kiểm tra kiểu mảng.
3. `lists[0].get(0)` được mã nguồn xem là trả `String`, nhưng thực tế là `Integer`, nên phép ép kiểu được chèn vào thất bại.

Đây là ví dụ học thuật để **chứng minh nguy cơ**, không phải mẫu thiết kế nên đưa vào sản phẩm. Phương thức không cần thực thi để hiểu lỗi: chỉ cần thấy việc alias mảng thành `Object[]` rồi ghi kiểu danh sách khác vào mảng phá vỡ ràng buộc generic.

**Phân biệt quan trọng:** không phải mọi phương thức dùng `List<T>...` đều nhiễm bẩn heap. Cảnh báo cho biết trình biên dịch **không thể bảo đảm an toàn tuyệt đối** cho kiểu varargs đó. Rủi ro trở thành lỗi khi thân phương thức ghi dữ liệu không phù hợp, lưu mảng ra nơi không được kiểm soát hoặc để mảng bị sửa qua alias.

## 6. Cách dùng `@SafeVarargs` có trách nhiệm

`@SafeVarargs` là annotation chuẩn, được giới thiệu **sau Java 5 (Java 7)** và vẫn phù hợp với Java hiện đại. Nó biểu thị **cam kết của tác giả phương thức** rằng việc sử dụng tham số varargs non-reifiable là an toàn về mặt kiểu.

Ví dụ an toàn:

```java
import java.util.ArrayList;
import java.util.List;

public final class SafeConcat {

    private SafeConcat() {
    }

    @SafeVarargs
    public static <T> List<T> concat(List<? extends T>... sources) {
        List<T> result = new ArrayList<T>();

        for (List<? extends T> source : sources) {
            result.addAll(source);
        }

        return result;
    }
}
```

Phương thức này:

- Chỉ **đọc** từng danh sách nguồn và duyệt nội dung theo kiểu `T`.
- Không gán phần tử mới vào mảng `sources`.
- Không chuyển mảng sang `Object[]` để thay đổi kiểu phần tử.
- Không trả về hay lưu mảng `sources` vào một nơi mà mã khác có thể thay đổi nó.

Đây là cơ sở để dùng `@SafeVarargs`. Annotation giúp kiểm soát cảnh báo tương ứng ở khai báo và lời gọi, nhưng **không yêu cầu JVM tự chứng minh thân phương thức an toàn**. Gắn nó vào `breakTypeSafety(...)` ở ví dụ trước sẽ là một cam kết sai.

`@SafeVarargs` hợp lệ trên constructor, phương thức `static` và `final`; từ Java 9, có thể dùng trên phương thức instance `private` không thể override. Không áp dụng nó cho phương thức instance có thể bị override, vì phương thức ghi đè có thể thực hiện thao tác không an toàn.

Nếu có thể thiết kế API nhận `List<List<T>>` hoặc `Collection<? extends List<? extends T>>` thay vì varargs thì việc xử lý generic có thể dễ kiểm soát hơn. Tuy nhiên, varargs vẫn hữu ích khi gọi phương thức với số lượng đối số linh hoạt; dùng nó khi lợi ích cú pháp rõ ràng và bảo đảm an toàn được kiểm tra kỹ.

## 7. Ví dụ hoàn chỉnh: thấy cảnh báo, tránh nhiễm bẩn và phát hiện sai kiểu

Tạo tệp **`HeapPollutionDemo.java`** với nội dung sau. Chương trình gồm cả phần **cố ý gây heap pollution** để quan sát và phần **thực hành an toàn**.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class HeapPollutionDemo {

    private HeapPollutionDemo() {
    }

    // Cố ý dùng raw type để quan sát cảnh báo và hậu quả.
    private static void demonstrateRawPollution() {
        List<String> words = new ArrayList<String>();
        words.add("Java");

        List raw = words;       // rawtypes warning
        raw.add(99);            // unchecked warning

        try {
            String word = words.get(1);
            System.out.println(word);
        } catch (ClassCastException expected) {
            System.out.println("Polluted read: ClassCastException");
        }
    }

    // Kiểm tra từng phần tử trước khi xây dựng List<T> mới.
    private static <T> List<T> validatedCopy(
            List<?> source, Class<T> elementType) {

        List<T> result = new ArrayList<T>();
        for (Object item : source) {
            result.add(elementType.cast(item));
        }
        return result;
    }

    // Dùng generic varargs an toàn: chỉ đọc, không rò rỉ mảng.
    @SafeVarargs
    private static <T> List<T> concatenate(
            List<? extends T>... sources) {

        List<T> result = new ArrayList<T>();
        for (List<? extends T> source : sources) {
            result.addAll(source);
        }
        return result;
    }

    // Wrapper kiểm tra kiểu khi ghi qua chính wrapper.
    private static void demonstrateCheckedList() {
        List<String> checked = Collections.checkedList(
                new ArrayList<String>(), String.class);
        checked.add("safe");

        List raw = checked;
        try {
            raw.add(123);
        } catch (ClassCastException expected) {
            System.out.println("Checked list rejected Integer");
        }
    }

    public static void main(String[] args) {
        List<String> first = Arrays.asList("A", "B");
        List<String> second = Arrays.asList("C");

        System.out.println("Concatenated: "
                + concatenate(first, second));

        List<?> external = Arrays.<Object>asList("X", "Y");
        List<String> validated = validatedCopy(external, String.class);
        System.out.println("Validated: " + validated);

        demonstrateRawPollution();
        demonstrateCheckedList();
    }
}
```

### Biên dịch và chạy

Kiểm tra công cụ trên máy:

```sh
java -version
javac -version
```

Sau đó biên dịch từ thư mục chứa tệp:

```sh
javac -encoding UTF-8 --release 8 -Xlint:unchecked -Xlint:rawtypes -Xlint:varargs HeapPollutionDemo.java
java HeapPollutionDemo
```

`--release 8` cho phép biên dịch cú pháp và API còn dùng được của bài với mức tương thích Java 8 trên JDK hiện đại. Bài minh họa dùng `@SafeVarargs`, được thêm vào Java 7, vì đó là công cụ sửa vấn đề varargs vẫn được sử dụng hiện nay. Không cần hay nên chuyển về dùng JDK 5. Tập phiên bản được `javac --release` hỗ trợ phụ thuộc JDK đang cài; kiểm tra `javac --help`.

**Kết quả chạy dự kiến:**

```text
Concatenated: [A, B, C]
Validated: [X, Y]
Polluted read: ClassCastException
Checked list rejected Integer
```

Hai cảnh báo `rawtypes` cho `List raw` và hai cảnh báo `unchecked` cho `raw.add(...)` là **có chủ đích**: mục tiêu của phần này là thấy được đầu ra compiler đối với mã phá vỡ an toàn generic. Thông điệp chi tiết hoặc số lượng cảnh báo liên quan có thể thay đổi giữa các phiên bản `javac`.

### Vì sao `validatedCopy` an toàn hơn unchecked cast?

`validatedCopy` duyệt từng đối tượng trong `List<?>` và dùng `Class<T>.cast(item)` để kiểm tra khả năng gán của **từng phần tử** trước khi đưa vào một `List<T>` mới. Nếu dữ liệu chứa phần tử không phải kiểu đích, nó ném `ClassCastException` **ngay tại ranh giới kiểm tra** và không trả về danh sách đã được nhận dạng sai kiểu.

Ví dụ:

```java
List<?> mixed = Arrays.<Object>asList("ok", 42);

// List<String> bad = (List<String>) mixed; // Unchecked cast.

// Kiểm tra từng phần tử; thất bại khi gặp 42:
List<String> checked = validatedCopy(mixed, String.class);
```

Lưu ý: `Class<T>` kiểm tra được kiểu runtime như `String`, `Integer` hoặc một lớp cụ thể. Nó **không thể đại diện trực tiếp** cho một loại lồng tham số như `List<String>` để kiểm tra cả phần tử bên trong; `List<String>.class` không hợp lệ. Với dữ liệu lồng nhau (`List<List<String>>` hoặc `Map<String, List<Integer>>`), phải kiểm tra từng tầng hoặc dùng bộ giải mã/schema kiểm chứng cấu trúc.

### Giới hạn của `Collections.checkedList`

`Collections.checkedList(list, String.class)` trả về wrapper thực hiện **kiểm tra kiểu lúc ghi qua wrapper**. Nhờ vậy, thậm chí khi một caller dùng raw type để gọi `add(123)` lên wrapper, phép ghi không hợp lệ sẽ bị chặn ngay.

Nhưng wrapper không tự kiểm tra và làm sạch mọi giá trị đã nằm trong backing list từ trước; đồng thời một tham chiếu riêng đến backing list có thể tiếp tục thay đổi dữ liệu mà không đi qua wrapper. Vì vậy, muốn bảo vệ ranh giới dữ liệu đáng tin cậy cần quản lý quyền truy cập backing collection hoặc tạo bản sao đã được xác thực.

## 8. Đọc và xử lý các loại cảnh báo của `javac`

| Cảnh báo thường gặp | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| `[rawtypes] found raw type: List` | Dùng `List` thay vì `List<T>` hoặc `List<?>`. | Khai báo đủ đối số kiểu; nếu không biết kiểu, ưu tiên `List<?>`. |
| `[unchecked] unchecked call to add(E)` | Gọi phương thức generic qua raw receiver. | Sửa receiver thành kiểu tham số hóa đúng; tránh ghi qua raw alias. |
| `[unchecked] unchecked conversion` | Gán raw collection vào `List<String>`. | Sửa chữ ký nguồn hoặc kiểm tra và sao chép từng phần tử. |
| `[unchecked] unchecked cast` | Ép `Object`, `List<?>` hoặc raw value sang kiểu có tham số như `List<String>`. | Chỉ cast nếu có bảo đảm được kiểm chứng; thường nên dùng dữ liệu `<?>` và validate. |
| `possible heap pollution from parameterized vararg type` | Phương thức varargs có kiểu phần tử non-reifiable. | Dùng API không varargs, hoặc chứng minh an toàn rồi cân nhắc `@SafeVarargs`. |
| `unchecked generic array creation for varargs parameter` | Trình biên dịch phải tạo mảng cho đối số varargs generic. | Xem lại thiết kế varargs và tính an toàn của phương thức được gọi. |

Các tùy chọn thường dùng:

```sh
# Quan sát warning liên quan generics và varargs.
javac -Xlint:unchecked -Xlint:rawtypes -Xlint:varargs Example.java

# Quan sát toàn bộ nhóm warning được bật bởi -Xlint:all.
javac -Xlint:all Example.java

# Khi đã loại trừ các ví dụ cố ý unsafe và muốn build thất bại vì warning:
javac -Xlint:all -Werror Example.java
```

`Example.java` trong các lệnh này là **tên tệp minh họa**, cần thay bằng source đang xây dựng. Không dùng `-Werror` với `HeapPollutionDemo.java` khi đang chủ đích quan sát raw/unchecked warnings: khi đó warning sẽ bị nâng thành lỗi biên dịch, khiến bước chạy không thực hiện được.

Cảnh báo cần được xem như **điểm cần kiểm tra và giải thích**, không tự động là bằng chứng đã có lỗi heap pollution. Dù vậy, trong mã sản phẩm mới, nên cố gắng loại bỏ các cảnh báo generic không có lý do rõ ràng.

## 9. Khi nào dùng `@SuppressWarnings("unchecked")`?

`@SuppressWarnings("unchecked")` **chỉ tắt cảnh báo trình biên dịch** trong phạm vi áp dụng. Nó không tạo kiểm tra runtime mới và không sửa bất cứ dữ liệu nào đã bị nhiễm bẩn.

Không nên:

```java
@SuppressWarnings("unchecked")
static List<String> blindlyTrust(Object value) {
    return (List<String>) value;
}
```

Đoạn trên có thể trả về `List<Integer>` được xem là `List<String>`, và lỗi sẽ xuất hiện ở một điểm sử dụng khác. Phương thức cũng khiến người đọc khó biết **vì sao** việc cast được cho là hợp lệ.

Nếu phải tương tác với API bên ngoài không thể sửa ngay, chỉ cân nhắc suppression khi:

1. Có một **bất biến cụ thể** bảo đảm kiểu dữ liệu mà compiler không thể biểu diễn/kiểm chứng.
2. Bất biến đó được xác nhận tại ranh giới thích hợp, bằng kiểm tra runtime hoặc hợp đồng có thể tin cậy.
3. Annotation đặt ở **phạm vi nhỏ nhất** (biến cục bộ, method chuyên biệt), có chú thích nêu rõ lý do.
4. Không đồng thời tắt mọi warning của cả class hoặc module chỉ để khiến build qua.

Trong phần lớn luồng dữ liệu từ nguồn không tin cậy, có thể **tránh suppression hoàn toàn** bằng cách nhận `Object` hoặc `List<?>`, kiểm tra kiểu từng phần tử và tạo bản sao `List<T>` như `validatedCopy`.

### Một ví dụ thiết kế API giữ an toàn kiểu từ đầu

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

Phương thức dùng nguyên tắc **PECS** (*Producer Extends, Consumer Super*) để bảo đảm mọi phần tử đọc từ nguồn đều có thể ghi vào đích. Nó không dùng raw type, unchecked cast hay suppression. Đây là hướng ưu tiên khi thiết kế API generic cho collections hiện đại.

## 10. Heap pollution có giống lỗi chia sẻ dữ liệu đa luồng không?

Không. Heap pollution mô tả **vi phạm hợp đồng kiểu generic**, thường do erasure kết hợp với thao tác không kiểm chứng. Một chương trình chạy chỉ trên **một luồng** vẫn có thể xảy ra như ví dụ `demonstrateRawPollution`.

Lỗi tranh chấp dữ liệu (*data race*) thuộc Java Memory Model là một vấn đề khác. Có thể xảy ra data race mà không có heap pollution, hoặc heap pollution mà không có data race. Nếu collection được dùng bởi nhiều luồng, cần áp dụng thêm chính sách đồng bộ, collection concurrent hoặc thiết kế bất biến phù hợp; chỉ khai báo `List<String>` hay dùng wildcard không khiến collection tự động thread-safe.

Việc tách riêng hai chủ đề giúp xác định đúng nguyên nhân: lỗi `ClassCastException` do dữ liệu sai kiểu có thể là hậu quả của thao tác unchecked, nhưng không đủ để kết luận lỗi liên quan tới thread, `volatile` hay bộ gom rác.

## 11. Những nguyên tắc áp dụng trong Java hiện đại

Khi viết hoặc rà soát mã Java đang được duy trì:

- **Ưu tiên tham số kiểu và wildcard đầy đủ.** Khai báo `List<String>`, `Map<String, Integer>` khi biết kiểu; dùng `List<?>` hoặc `Map<?, ?>` khi chỉ cần quan sát dữ liệu không rõ kiểu.
- **Không dùng raw type như giải pháp mặc định.** Khả năng tương thích với mã cũ không phải lý do để đưa thêm raw collection vào API mới.
- **Phòng lỗi ở nguồn ghi dữ liệu.** Để compiler chặn `names.add(123)` hiệu quả hơn đợi lỗi tại `names.get(...)`.
- **Kiểm tra dữ liệu tại ranh giới.** Với input từ reflection, JSON, plugin hoặc API không có generic type chính xác, dùng validation phù hợp trước khi gắn kiểu cụ thể.
- **Giữ generic varargs an toàn.** Không ghi vào mảng varargs thông qua alias; chỉ dùng `@SafeVarargs` khi chứng minh được hành vi an toàn.
- **Duy trì cảnh báo có ý nghĩa.** Dùng `-Xlint` khi biên dịch và xử lý từng cảnh báo; suppression phải có lý do và phạm vi hẹp.
- **Dùng API chuẩn còn phù hợp.** `List<?>`, `Collection<? extends T>`, `Collections.checkedList`, `Class<T>.cast` và `@SafeVarargs` vẫn có giá trị. Chọn phiên bản JDK và bản vá còn được nhà cung cấp hỗ trợ.

## 12. Bài tập thực hành

### Bài 1 — Phân tích một đường đi gây nhiễm bẩn

Cho đoạn sau:

```java
List<Integer> ids = new ArrayList<Integer>();
List raw = ids;
raw.add("wrong");

Integer id = ids.get(0);
```

Hãy trả lời: warning xuất hiện ở đâu? Khi nào đối tượng bắt đầu có dữ liệu không phù hợp? Khi nào ngoại lệ xuất hiện?

**Đáp án định hướng:** raw type ở khai báo `raw` phát cảnh báo `rawtypes` khi bật; `raw.add("wrong")` phát `unchecked` và chèn chuỗi sai kiểu vào list. Dòng `ids.get(0)` có thể ném `ClassCastException` khi sử dụng kết quả như `Integer`. Cảnh báo và thời điểm ngoại lệ là hai giai đoạn khác nhau.

### Bài 2 — Thay unchecked cast bằng kiểm tra thực sự

Viết lại:

```java
static List<String> parse(Object value) {
    return (List<String>) value;
}
```

Yêu cầu: kiểm tra `value` là một `List<?>`, kiểm tra **mọi phần tử là `String`** rồi tạo `ArrayList<String>` mới. Đưa ra chính sách rõ khi input là `null` hoặc chứa phần tử `null`. Tránh dùng `@SuppressWarnings("unchecked")`.

**Gợi ý:** dùng `instanceof List<?>`, duyệt `Object` và `String.class.cast(item)`, đồng thời đưa ra quy tắc chấp nhận/từ chối `null`.

### Bài 3 — Đánh giá `@SafeVarargs`

Cho:

```java
@SafeVarargs
static <T> void bad(List<T>... lists) {
    Object[] alias = lists;
    alias[0] = Arrays.asList("unexpected");
}
```

Vì sao annotation này không đáng tin cậy? Hãy sửa phương thức thành một hàm **chỉ đọc** danh sách nguồn và tạo collection mới mà không làm lộ hoặc thay đổi mảng varargs.

**Đáp án định hướng:** annotation là lời hứa của tác giả, không phải kiểm chứng tự động. Việc ghi vào mảng thông qua `Object[]` có thể phá vỡ loại phần tử list mà caller kỳ vọng.

### Bài 4 — Đối chiếu hai kiểu dữ liệu không reifiable

Phân tích:

```java
Object input = new ArrayList<Integer>();

boolean isList = input instanceof List<?>; // Hợp lệ.
List<String> words = (List<String>) input;  // Unchecked cast.
```

Vì sao `isList` đúng nhưng `words` không đảm bảo chỉ chứa chuỗi? Điều gì sẽ xảy ra nếu thêm số nguyên vào `ArrayList<Integer>` rồi lấy phần tử thông qua `words`?

### Bài 5 — Cảnh báo trong dự án thực tế

Giả sử một pull request bổ sung:

```java
@SuppressWarnings({"rawtypes", "unchecked"})
static void process(List values) {
    values.add(10);
}
```

Hãy đề xuất chữ ký có generic phù hợp nếu mục tiêu là (a) chỉ đọc mọi phần tử, hoặc (b) thêm các số nguyên vào collection được truyền tới. Giải thích sự khác biệt giữa `List<?>` và `List<? super Integer>` và vì sao không cần raw type.

## 13. Checklist tự đánh giá

| Câu hỏi | Kiến thức cần nắm |
| --- | --- |
| Heap pollution có phải lỗi quản lý bộ nhớ JVM không? | Không; đây là tình trạng vi phạm hợp đồng kiểu tham số hóa. |
| Cứ thấy `unchecked` là chương trình chắc chắn gặp lỗi? | Không; warning cho biết compiler không chứng minh được đầy đủ an toàn kiểu. |
| Tại sao có thể có lỗi muộn ở `get()`? | Vì erasure khiến kiểm tra generic bị giới hạn; ép kiểu runtime được thực hiện khi lấy và sử dụng phần tử. |
| `List<?>` có giống raw `List` không? | Không; wildcard duy trì kiểm tra an toàn và giới hạn thao tác ghi. |
| `@SafeVarargs` có tự sửa phương thức unsafe? | Không; annotation là cam kết do người viết phương thức chịu trách nhiệm. |
| `@SuppressWarnings("unchecked")` có xác minh dữ liệu lúc chạy? | Không; nó chỉ ẩn cảnh báo biên dịch. |
| Cách xử lý dữ liệu đầu vào không rõ kiểu? | Nhận `<?>` hoặc `Object`, kiểm tra cấu trúc và từng phần tử, rồi tạo kiểu đích rõ ràng. |

## 14. Tài liệu chuẩn để tra cứu

- [Java Language Specification `4.12.2 — Variables of Reference Type](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.2): mô tả chính thức về *heap pollution*.
- [Java Language Specification `4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): cách xóa tham số kiểu.
- [Java Language Specification `4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): ranh giới giữa các kiểu có thể và không thể kiểm tra đầy đủ lúc chạy.
- [Java Language Specification `5.5.2 — Checked and Unchecked Narrowing Reference Conversions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.5.2): điều kiện xuất hiện unchecked cast.
- [Java Language Specification `8.4.1 — Formal Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): varargs có kiểu non-reifiable.
- [API `SafeVarargs` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/SafeVarargs.html): trách nhiệm và điều kiện áp dụng annotation.
- [API `Collections.checkedList` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#checkedList(java.util.List,java.lang.Class)): wrapper kiểm tra kiểu khi chèn phần tử.
- [`javac` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): các tùy chọn `-Xlint` và `-Werror`.

**Ghi nhớ:** Type erasure cho phép generics Java hoạt động cùng hệ thống kiểu JVM và các thư viện hiện hữu, nhưng nó đặt giới hạn cho việc kiểm tra tham số kiểu ở runtime. Trong mã hiện đại, **cảnh báo unchecked là tín hiệu cần xem xét**, còn cách phòng tránh hiệu quả nhất là giữ dữ liệu có kiểu rõ ràng từ nguồn, sử dụng wildcard đúng chỗ và xác thực khi đi qua ranh giới không bảo đảm kiểu.
