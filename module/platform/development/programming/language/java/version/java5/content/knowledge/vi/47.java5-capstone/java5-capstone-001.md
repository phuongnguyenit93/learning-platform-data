# Xây dựng API generic với giới hạn kiểu và wildcard

## 1. Mục tiêu của API generic

Generics cho phép API mô tả rõ kiểu dữ liệu mà nó nhận, lưu trữ và trả về. Compiler kiểm tra quan hệ kiểu ở thời điểm biên dịch, nhờ đó người dùng API ít phải ép kiểu và có thể phát hiện nhiều lỗi trước khi chạy chương trình.

Một API generic tốt cần giải quyết ba việc:

- **Biểu đạt hợp đồng kiểu:** mô tả chính xác loại dữ liệu mà API xử lý.
- **Cho phép tái sử dụng:** cùng một abstraction làm việc với nhiều kiểu có quan hệ phù hợp.
- **Giới hạn thao tác hợp lệ:** type bound và wildcard chỉ rõ API cần những khả năng nào từ kiểu đầu vào.

Bài này tập trung vào cách thiết kế API có type parameter, giới hạn kiểu, wildcard và variance. Đây là nền tảng Java 5 vẫn được dùng trong Collections Framework, concurrency utilities, thư viện doanh nghiệp và code Java hiện đại.

Các đoạn code minh họa hợp đồng hoặc method fragment; import được lược bỏ khi không ảnh hưởng trọng tâm. Những top-level type public cần nằm ở file source riêng được ghi tên file trong comment.

## 2. Từ API không có kiểu đến API generic

Một API không có generic type thường phải trả về Object, buộc caller cast và tự chịu rủi ro sai kiểu:

```java
public final class ObjectBox {
    private Object value;

    public void set(Object value) {
        this.value = value;
    }

    public Object get() {
        return value;
    }
}
```

Caller phải cast và lỗi chỉ xuất hiện khi chạy:

```java
ObjectBox box = new ObjectBox();
box.set("Java");

String language = (String) box.get();
```

Với generic type, kiểu được xác định khi tạo object:

```java
public final class Box<T> {
    private T value;

    public void set(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}

Box<String> box = new Box<String>();
box.set("Java");

String language = box.get();
```

Compiler kiểm tra Box<String> chỉ nhận String theo hợp đồng kiểu. Không cần cast khi lấy dữ liệu.

Raw type vẫn có thể xuất hiện ở ranh giới tương thích với thư viện cũ, nhưng không nên dùng để thiết kế API mới.

## 3. Đọc cú pháp type parameter

Trong khai báo Box<T>, T là type parameter. Nó đại diện cho một kiểu cụ thể được caller chọn khi sử dụng class hoặc interface.

Tên thường dùng:

| Tên | Ý nghĩa thường gặp |
|---|---|
| T | Type |
| E | Element |
| K | Key |
| V | Value |
| N | Number |
| R | Result |
| ID | Identifier |

Đây là quy ước đặt tên, không phải từ khóa. Với API lớn, chọn tên biểu đạt vai trò nghiệp vụ thay vì dùng một chữ cái khi quan hệ kiểu phức tạp.

Một class có thể có nhiều type parameter:

```java
public final class Pair<K, V> {
    private final K key;
    private final V value;

    public Pair(K key, V value) {
        this.key = key;
        this.value = value;
    }

    public K getKey() {
        return key;
    }

    public V getValue() {
        return value;
    }
}
```

Pair<String, Integer> biểu diễn cặp khóa/giá trị với hai kiểu độc lập.

## 4. Type parameter và kiểu cụ thể

Khi khai báo Box<String>, compiler kiểm tra các lời gọi dựa trên String. Type parameter có thể xuất hiện ở field, tham số, giá trị trả về, biến cục bộ và các type argument khác.

```java
public interface Store<T> {
    void save(T value);
    T find();
    List<T> findAll();
}
```

Hợp đồng cho biết Store lưu và trả về cùng một kiểu T. Nếu method cần một kiểu khác độc lập với T, có thể khai báo generic method riêng thay vì thêm type parameter không cần thiết cho cả class.

Không dùng primitive type làm type argument. Dùng wrapper như Integer, Long, Boolean hoặc Double khi cần generic container.

## 5. Generic method

Generic method khai báo type parameter ngay trước kiểu trả về. Nó có thể xuất hiện trong class không generic hoặc class đã generic. Ví dụ là method fragment đặt trong một utility class:

```java
public static <T> T first(List<T> values) {
    if (values == null || values.isEmpty()) {
        return null;
    }

    return values.get(0);
}
```

Compiler thường suy luận T từ đối số truyền vào. Ví dụ:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Binh");

String firstName = first(names);
```

Method first trong ví dụ trả null khi list null hoặc rỗng; nếu contract không cho phép null, hãy chọn exception hoặc result abstraction rõ ràng và ghi vào Javadoc.

Method có một type parameter mới cho mỗi lần gọi. Đừng khai báo generic method chỉ để đổi tên cho một kiểu đã biết; chỉ dùng khi quan hệ kiểu thực sự cần được tổng quát hóa.

## 6. Suy luận kiểu và gọi generic method

Giả sử utility class GenericMethods có method identity:

```java
public final class GenericMethods {
    private GenericMethods() {
    }

    public static <T> T identity(T value) {
        return value;
    }
}
```

Caller thường không phải ghi type argument tường minh:

```java
String name = GenericMethods.<String>identity("Lan");
Integer number = GenericMethods.identity(Integer.valueOf(10));
```

Dạng đầu chỉ rõ T là String; dạng sau để compiler suy luận T là Integer.

Nếu compiler không suy luận được duy nhất một kiểu phù hợp, có thể cần chỉ rõ type argument hoặc làm rõ kiểu biến/đối số. Không dựa vào suy luận quá phức tạp để tạo API khó đọc.

Khả năng suy luận kiểu được cải thiện ở các phiên bản Java sau. Khi cần chạy trên Java 5, thiết kế ví dụ và source theo quy tắc compiler của baseline đó; không lấy cú pháp mới làm điều kiện để hiểu generic contract.

## 7. Giới hạn kiểu bằng extends

Type bound giới hạn những kiểu được phép thay thế type parameter. Ví dụ:

```java
public final class NumericBox<T extends Number> {
    private final T value;

    public NumericBox(T value) {
        this.value = value;
    }

    public double asDouble() {
        return value.doubleValue();
    }
}
```

T extends Number cho phép Number và các subtype như Integer, Long, Double, BigDecimal. Nhờ bound, compiler cho phép gọi method được khai báo trên Number.

Không có bound, compiler chỉ biết T là một kiểu bất kỳ và không cho gọi doubleValue().

Tên từ khóa extends được dùng cả khi giới hạn type parameter bằng interface; không thay nó bằng implements.

## 8. Giới hạn nhiều kiểu

Một type parameter có thể có intersection bound:

```java
public static <T extends Number & Comparable<T>> T larger(
        T left,
        T right) {

    return left.compareTo(right) >= 0 ? left : right;
}
```

T phải vừa là Number vừa implement Comparable<T>. Nếu bound có class, class phải đứng đầu; các bound còn lại là interface.

```java
<T extends BaseRecord & Serializable & Comparable<T>>
```

Không thể khai báo hai class bound độc lập trong cùng intersection bound. Thiết kế nhiều bound chỉ khi method thật sự cần các khả năng đó; bound quá chặt làm giảm số kiểu có thể sử dụng API.

## 9. Bound đệ quy và Comparable

Một pattern phổ biến là T extends Comparable<? super T>:

```java
public static <T extends Comparable<? super T>> T max(
        Collection<? extends T> values) {

    if (values == null || values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }

    Iterator<? extends T> iterator = values.iterator();
    T largest = iterator.next();

    while (iterator.hasNext()) {
        T candidate = iterator.next();

        if (candidate.compareTo(largest) > 0) {
            largest = candidate;
        }
    }

    return largest;
}
```

Bound cho biết T có thể so sánh với T hoặc một kiểu cha của T. ? super T giúp chấp nhận kiểu Comparable được khai báo ở superclass.

Pattern này hữu ích khi thiết kế API sắp xếp, tìm min/max hoặc cấu trúc dữ liệu dựa trên thứ tự tự nhiên. Comparator vẫn là lựa chọn khi thứ tự cần thay đổi theo ngữ cảnh.

## 10. Bound cho identifier và repository

Một API repository có thể yêu cầu entity cung cấp identifier:

```java
// Identifiable.java
public interface Identifiable<ID> {
    ID getId();
}
```

```java
// Repository.java
public interface Repository<ID, T extends Identifiable<ID>> {
    T findById(ID id);
    void save(T entity);
    void deleteById(ID id);
}
```

T extends Identifiable<ID> bảo đảm entity có method trả về ID cùng kiểu với tham số tìm kiếm và xóa.

Ví dụ implementation:

```java
// Order.java
public final class Order implements Identifiable<String> {
    private final String id;

    public Order(String id) {
        this.id = id;
    }

    public String getId() {
        return id;
    }
}
```

```java
// OrderRepository.java
public interface OrderRepository
        extends Repository<String, Order> {
}
```

Hợp đồng không bắt buộc ID là String. Repository khác có thể dùng Long hoặc UUID mà không thay đổi abstraction.

## 11. Invariance của generic type

Generic type trong Java là invariant. Dù Integer là subtype của Number, List<Integer> không phải subtype của List<Number>:

```java
List<Integer> integers = new ArrayList<Integer>();

// Không hợp lệ:
// List<Number> numbers = integers;
```

Nếu phép gán trên được cho phép, caller có thể thêm Double vào list vốn chỉ chứa Integer. Invariance bảo vệ type safety của collection.

Đừng nhầm quan hệ subtype của phần tử với quan hệ subtype của container. Wildcard là công cụ để biểu diễn cách dùng container theo hướng đọc/ghi.

## 12. Upper-bounded wildcard: ? extends T

List<? extends Number> có thể tham chiếu List<Integer>, List<Long> hoặc List<Double>:

```java
List<? extends Number> numbers =
        new ArrayList<Integer>();

Number value = numbers.get(0);
```

Có thể đọc phần tử như Number vì mọi kiểu được chấp nhận đều là subtype của Number.

Không thể thêm một Integer hoặc Double tùy ý:

```java
List<? extends Number> numbers =
        new ArrayList<Integer>();

// Không hợp lệ:
// numbers.add(Integer.valueOf(1));
// numbers.add(Double.valueOf(2.0));
```

Compiler không biết kiểu phần tử cụ thể là Integer hay Double. null là ngoại lệ về mặt type system nhưng thường không nên thêm null vào collection.

Dùng upper-bounded wildcard khi API chủ yếu đọc dữ liệu từ nguồn cung cấp subtype.

## 13. Lower-bounded wildcard: ? super T

List<? super Integer> có thể tham chiếu List<Integer>, List<Number> hoặc List<Object>:

```java
List<? super Integer> destination =
        new ArrayList<Number>();

destination.add(Integer.valueOf(10));
destination.add(Integer.valueOf(20));

Object value = destination.get(0);
```

Có thể thêm Integer vì mọi kiểu đích hợp lệ đều có thể chứa Integer. Khi đọc, compiler chỉ bảo đảm kết quả là Object vì kiểu cụ thể có thể là Integer, Number hoặc Object.

Dùng lower-bounded wildcard khi API cần nhận giá trị T và ghi vào nơi lưu trữ có thể chứa T.

## 14. Unbounded wildcard: ?

List<?> biểu diễn list của một kiểu phần tử chưa biết:

```java
public static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Method có thể nhận List<String>, List<Integer> hoặc List<Order>. Nó có thể đọc từng phần tử dưới dạng Object, nhưng không thể thêm một giá trị tùy ý vì không biết element type.

Unbounded wildcard không giống raw type. List<?> vẫn giữ type safety; raw List bỏ qua kiểm tra generic và có thể tạo unchecked warning.

Khi không cần quan hệ giữa kiểu phần tử với tham số/giá trị trả về khác, wildcard thường diễn đạt API tốt hơn việc khai báo một type parameter không dùng tới.

## 15. Quy tắc PECS: Producer Extends, Consumer Super

PECS là mẹo nhớ khi thiết kế wildcard:

- **Producer Extends:** nguồn cung cấp T nên dùng ? extends T.
- **Consumer Super:** nơi nhận T nên dùng ? super T.

Ví dụ API copy:

```java
public static <T> void copy(
        List<? super T> destination,
        List<? extends T> source) {

    for (T value : source) {
        destination.add(value);
    }
}
```

Nguồn có thể là List<Integer> khi T là Number; đích có thể là List<Number> hoặc List<Object>. Method đọc T từ source và ghi T vào destination.

PECS là hướng dẫn, không phải luật áp dụng máy móc. Nếu method cần đọc/ghi cùng kiểu cụ thể hoặc duy trì quan hệ nhiều tham số, type parameter có thể rõ ràng hơn wildcard.

## 16. Chọn wildcard hay type parameter

Hai chữ ký sau không có cùng mục đích:

```java
public static void print(List<?> values) {
    // Không cần biết element type cụ thể.
}

public static <T> T first(List<T> values) {
    return values.isEmpty() ? null : values.get(0);
}
```

Method print không cần quan hệ kiểu nào khác nên dùng wildcard. Method first phải trả về đúng kiểu phần tử của list nên cần T.

Một số dấu hiệu:

| Nhu cầu | Cách khai báo |
|---|---|
| Chỉ đọc phần tử chưa biết kiểu | List<?> |
| Đọc subtype của T | List<? extends T> |
| Ghi T vào collection có kiểu T hoặc cha | List<? super T> |
| Liên kết kiểu của nhiều tham số | Generic method <T> |
| Trả về cùng kiểu với đối số | Generic method <T> T |
| Giới hạn khả năng của kiểu | <T extends Bound> |

Không thêm wildcard vào mọi tham số chỉ để làm chữ ký linh hoạt. Wildcard lồng sâu có thể khiến API khó hiểu và khó sử dụng.

## 17. Wildcard ở tham số đầu vào và kiểu trả về

Wildcard thường hữu ích ở tham số đầu vào vì nó mở rộng các kiểu caller có thể truyền. Ở giá trị trả về, wildcard có thể khiến caller không biết chính xác kiểu cần thao tác.

Ví dụ API trả List<? extends Number> thường làm caller khó thêm phần tử và khó gán vào List<Number>. Nếu API sở hữu collection và có thể xác định kiểu phần tử, ưu tiên trả List<T>.

Dùng wildcard ở return type khi kiểu cụ thể chưa biết là một phần có chủ đích của hợp đồng, chẳng hạn API đọc dữ liệu heterogeneous. Đừng dùng nó để che giấu việc API chưa xác định được model.

## 18. Wildcard capture và helper method

Khi nhận List<?>, đôi khi cần gọi thao tác yêu cầu cùng một kiểu phần tử ở nhiều vị trí. Có thể dùng helper generic để compiler capture kiểu chưa biết:

```java
public static void swap(List<?> values, int left, int right) {
    swapCaptured(values, left, right);
}

private static <T> void swapCaptured(
        List<T> values,
        int left,
        int right) {

    T temporary = values.get(left);
    values.set(left, values.get(right));
    values.set(right, temporary);
}
```

Helper không cần biết T cụ thể. Compiler gán một kiểu capture nhất quán cho các phần tử trong lời gọi.

Pattern này hữu ích khi viết utility nhận wildcard nhưng cần thao tác nội bộ với một type parameter nhất quán.

## 19. Generic method với Comparator

Comparator cho phép API nhận chiến lược so sánh bên ngoài. Đây là method fragment đặt trong một utility class:

```java
public static <T> T max(
        Collection<? extends T> values,
        Comparator<? super T> comparator) {

    if (values == null || values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }

    Iterator<? extends T> iterator = values.iterator();
    T largest = iterator.next();

    while (iterator.hasNext()) {
        T candidate = iterator.next();

        if (comparator.compare(candidate, largest) > 0) {
            largest = candidate;
        }
    }

    return largest;
}
```

Collection có thể cung cấp subtype của T; comparator có thể so sánh T hoặc một supertype của T. Đây là cách phối hợp upper và lower bound rất phổ biến trong API chuẩn.

Đừng tạo Comparator mới trong từng vòng lặp nếu comparator có thể được tái sử dụng. Hợp đồng nên xác định cách xử lý null, thứ tự ổn định và behavior khi collection rỗng.

## 20. Generic factory và dependency injection

Generic API không nhất thiết tự tạo object bằng new T(), vì Java không cho phép khởi tạo type variable trực tiếp. Có thể nhận factory do caller cung cấp. Hai kiểu dưới đây nằm trong hai file riêng:

```java
public interface Factory<T> {
    T create();
}
```

```java
public final class Factories {
    private Factories() {
    }

    public static <T> T create(Factory<T> factory) {
        if (factory == null) {
            throw new IllegalArgumentException("factory is required");
        }

        return factory.create();
    }
}
```

Cách này để caller quyết định constructor, dependency và lifecycle. Nó cũng tránh việc API phải dùng reflection để đoán cách tạo object.

Trong ứng dụng hiện đại, framework dependency injection có thể cung cấp factory/provider abstraction. Chọn một abstraction nhất quán với kiến trúc, không tạo thêm factory layer nếu không có nhu cầu.

## 21. Class<T> làm type token

Type erasure khiến generic type argument không được giữ đầy đủ như một kiểu runtime riêng. Khi API cần biết class runtime, có thể nhận Class<T>:

```java
public static <T> T cast(
        Object value,
        Class<T> expectedType) {

    if (expectedType == null) {
        throw new IllegalArgumentException("expectedType is required");
    }

    return expectedType.cast(value);
}
```

Caller dùng String.class hoặc Order.class; Class.cast kiểm tra giá trị và trả về T. Type token này phù hợp với một class cụ thể.

Class<List<String>> không thể biểu diễn trực tiếp vì generic type argument bị erase. Nếu cần mô tả parameterized type lồng nhau, dùng type descriptor abstraction của framework hoặc tự thiết kế metadata phù hợp.

## 22. Những điều generic không thể làm ở runtime

Do type erasure, một số thao tác không hợp lệ:

```java
class GenericStore<T> {
    // Không hợp lệ: new T()
    // T value = new T();

    // Không hợp lệ: T.class
    // Class<T> type = T.class;

    // Không hợp lệ: tạo array của T
    // T[] values = new T[10];
}
```

Một số giới hạn khác:

- Không dùng instanceof List<String>; có thể kiểm tra instanceof List<?>.
- Không overload method chỉ khác nhau ở generic type argument sau erasure.
- Không khai báo static field có kiểu class type parameter như static T current.
- Không tạo generic class trực tiếp kế thừa Throwable.
- Không dùng primitive làm type argument.

Đây là giới hạn của mô hình generic Java, không phải lý do để quay lại raw type. Hãy thiết kế API dựa trên những guarantee compiler có thể kiểm tra.

## 23. Generic array và heap pollution

Array giữ component type ở runtime và có covariance, trong khi generic collection invariant. Sự khác biệt này làm generic array khó an toàn.

```java
Number[] values = new Integer[2];

// Ném ArrayStoreException lúc chạy:
// values[0] = Double.valueOf(1.5);
```

Với generic type, không tạo trực tiếp new T[]. Nếu API cần lưu danh sách phần tử, dùng List<T>; nếu caller cung cấp array có kiểu cụ thể, nhận T[] làm tham số và không làm lộ array sai kiểu.

Heap pollution xảy ra khi biến có kiểu parameterized type tham chiếu tới object không đúng kiểu element thực tế, thường do raw type, unchecked cast hoặc generic varargs. Tránh suppress warning ở phạm vi rộng; xử lý nguyên nhân và chỉ suppress tại điểm hẹp đã chứng minh an toàn.

## 24. Generic varargs và API hiện đại

Varargs được biểu diễn bằng array. Khi kết hợp với generic type không reifiable, có thể phát sinh warning hoặc heap pollution:

```java
static <T> List<T> asList(T... values) {
    return Arrays.asList(values);
}
```

Không giả định array runtime biết chính xác T. Không sửa array varargs hoặc trả nó ra ngoài nếu điều đó có thể cho caller chèn phần tử không đúng kiểu.

`@SafeVarargs` được bổ sung từ Java 7; không dùng nó như một phần của API Java 5 baseline. Trên Java hiện đại, chỉ dùng annotation này khi method thật sự an toàn theo contract và compiler cho phép ở loại method đó.

Nếu API cần một collection generic có thể thay đổi, nhận Collection<? extends T> hoặc List<? extends T> thường rõ và an toàn hơn generic varargs.

## 25. Erasure và method signature

Compiler xóa type parameter theo erasure. Ví dụ:

```java
public void process(List<String> values) {
}

public void process(List<Integer> values) {
    // Không hợp lệ: hai method có cùng erased signature.
}
```

Sau erasure, cả hai tham số đều là List. JVM không thể phân biệt hai overload chỉ dựa trên generic element type.

Khi cần overload, khác biệt phải nằm ở tên method hoặc tham số có erased type khác. Không dựa vào generic type argument để tạo một overload mà bytecode không thể biểu diễn.

## 26. Bridge method và override generic

Compiler có thể sinh bridge method để duy trì polymorphism sau type erasure. Interface và implementation dưới đây nằm trong hai file riêng:

```java
// Handler.java
public interface Handler<T> {
    void handle(T value);
}
```

```java
// StringHandler.java
public final class StringHandler implements Handler<String> {
    public void handle(String value) {
        System.out.println(value);
    }
}
```

Ở source, StringHandler triển khai handle(String). Do erasure của Handler, compiler tạo bridge method phù hợp để lời gọi qua Handler vẫn dispatch đúng.

Bridge method là chi tiết compiler/bytecode. Khi dùng reflection hoặc profiler, có thể thấy method synthetic/bridge; không coi chúng là API nghiệp vụ để gọi trực tiếp.

## 27. Không dùng raw type trong API mới

Raw type bỏ qua kiểm tra generic:

```java
List values = new ArrayList();
values.add("Java");
values.add(Integer.valueOf(5));

String first = (String) values.get(0);
```

Raw type có thể tạo unchecked warning và làm lỗi kiểu xuất hiện muộn khi cast. Dùng List<?> nếu cần nhận list chưa biết element type, hoặc List<T> nếu API cần giữ kiểu cụ thể.

Ở ranh giới thư viện cũ, cô lập raw type trong adapter nhỏ, validate dữ liệu và chuyển sang generic type ngay sau khi nhận. Không để raw type lan qua service/repository contract.

## 28. Wildcard và nullability

Generic type không tự mô tả một giá trị có thể null hay không. List<String> cho biết phần tử kỳ vọng là String, nhưng không tự cấm list null hoặc phần tử null.

Nếu null không hợp lệ, kiểm tra ở biên API và ghi rõ contract. Có thể dùng annotation nullness do hệ sinh thái dự án chọn, nhưng annotation đó cần tooling hoặc runtime policy hỗ trợ; Java 5 generics tự thân không cung cấp null-safety.

Đừng dùng wildcard để né việc xác định null contract. Type variance và nullability là hai khía cạnh riêng.

## 29. Thiết kế API batch và bulk operation

Một API batch có thể nhận collection của subtype:

```java
public interface BatchWriter<T> {
    void writeAll(Iterable<? extends T> values);
}
```

Nếu implementation chỉ đọc các phần tử từ Iterable để ghi chúng như T, upper bound cho phép caller truyền Iterable của subtype.

Nếu API cần đưa T vào một collection đích, dùng lower bound:

```java
public static <T> void appendAll(
        Collection<? super T> destination,
        Iterable<? extends T> source) {

    for (T value : source) {
        destination.add(value);
    }
}
```

Hợp đồng nên xác định behavior khi source null, phần tử null, ghi thất bại giữa chừng và collection đích không hỗ trợ mutation. Wildcard chỉ giải quyết quan hệ kiểu; nó không định nghĩa transaction hoặc atomicity.

## 30. API trả về collection generic

Khi API tạo collection do chính nó sở hữu, nên trả kiểu phần tử rõ:

```java
public List<Order> findOpenOrders() {
    List<Order> result = new ArrayList<Order>();
    // Nạp các Order đang mở.
    return result;
}
```

Không cần trả List<? extends Order> nếu implementation đã biết element type là Order. Caller có thể duyệt, truyền collection sang API khác và thao tác theo contract rõ hơn.

Nếu trả view không cho sửa, ghi rõ tính chất unmodifiable và liệu view có phản ánh thay đổi từ nguồn hay không. Generic type không nói collection có mutable hay không.

## 31. Generic API và checked exception

Type parameter có thể giới hạn exception type để method khai báo chính xác lỗi mà caller phải xử lý:

```java
public interface Operation<T, E extends Exception> {
    T execute() throws E;
}
```

Caller có thể chọn một subtype Exception cụ thể. Đây là cách mô tả contract lỗi ở compile time, nhưng không biến exception thành kiểu kết quả và không thay thế phân loại lỗi nghiệp vụ.

Java không cho khai báo generic exception class kế thừa Throwable. Nếu cần một error model linh hoạt, cân nhắc exception hierarchy không generic hoặc result abstraction được thiết kế rõ.

## 32. Generic enum utility với self-bound

Enum trong Java có thể dùng bound đệ quy:

```java
public static <E extends Enum<E>> E next(
        E value) {

    if (value == null) {
        throw new IllegalArgumentException("value is required");
    }

    E[] constants = value.getDeclaringClass().getEnumConstants();
    if (constants == null || constants.length == 0) {
        throw new IllegalArgumentException("enum has no constants");
    }

    int nextIndex = (value.ordinal() + 1) % constants.length;
    return constants[nextIndex];
}
```

E extends Enum<E> ràng buộc E là một enum type đúng với chính nó. Đây là pattern self-bound được dùng trong API chuẩn.

Ví dụ minh họa cách khai báo bound, không khuyến khích dùng ordinal làm mã nghiệp vụ hoặc lưu trữ bền vững. Thứ tự enum là chi tiết thứ tự khai báo và có thể thay đổi khi source được chỉnh sửa.

## 33. Tổ chức generic API theo lớp hợp đồng

Khi thiết kế API công khai, tách các vai trò:

- **Domain type:** biểu diễn entity/value object cụ thể.
- **Generic contract:** định nghĩa thao tác dùng chung.
- **Implementation:** thực thi persistence, memory hoặc remote call.
- **Adapter:** chuyển kiểu dữ liệu ở ranh giới hệ thống.
- **Policy:** định nghĩa validation, authorization và transaction.

Không đưa mọi concern vào generic type parameter. Một repository generic không nên cố mô tả transaction, security principal, retry strategy và serialization chỉ bằng cách thêm nhiều type parameter.

Nếu type parameter không làm hợp đồng rõ hơn, hãy bỏ nó. Generic API tốt thường có ít type parameter và bound vừa đủ.

## 34. Ví dụ tổng hợp: Catalog API

Giả sử ứng dụng quản lý nhiều loại catalog item có identifier và cần tìm kiếm, lưu batch, chọn phần tử lớn nhất theo comparator.

Model contract:

```java
// CatalogItem.java
public interface CatalogItem<ID> {
    ID getId();
}
```

```java
// Product.java
public final class Product implements CatalogItem<String> {
    private final String id;
    private final String name;

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Generic repository:

```java
public interface CatalogRepository<
        ID, T extends CatalogItem<ID>> {

    T findById(ID id);

    void save(T item);

    void saveAll(Iterable<? extends T> items);

    List<T> findAll();
}
```

Utility thao tác với nguồn/đích và comparator:

```java
public final class CatalogAlgorithms {
    private CatalogAlgorithms() {
    }

    public static <T> void copyItems(
            Iterable<? extends T> source,
            Collection<? super T> destination) {

        for (T item : source) {
            destination.add(item);
        }
    }

    public static <T> T max(
            Collection<? extends T> items,
            Comparator<? super T> comparator) {

        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }

        Iterator<? extends T> iterator = items.iterator();
        T best = iterator.next();

        while (iterator.hasNext()) {
            T candidate = iterator.next();
            if (comparator.compare(candidate, best) > 0) {
                best = candidate;
            }
        }

        return best;
    }
}
```

Trong thiết kế này:

- T là item mà repository lưu và trả về.
- ID là kiểu identifier tương ứng với item.
- Iterable<? extends T> cho phép batch input chứa subtype.
- Collection<? super T> cho phép ghi T vào collection của T hoặc kiểu cha.
- Comparator<? super T> cho phép comparator nhận T hoặc supertype của T.

API không cần biết Product là class duy nhất. Một catalog khác có thể dùng Book, Asset hoặc một kiểu CatalogItem khác.

## 35. Sử dụng Catalog API

Caller có thể dùng repository với kiểu cụ thể:

```java
CatalogRepository<String, Product> products =
        createProductRepository();

Product product = products.findById("P-100");

List<Product> imported = new ArrayList<Product>();
imported.add(new Product("P-101", "Keyboard"));
imported.add(new Product("P-102", "Monitor"));

products.saveAll(imported);
```

Caller không phải cast kết quả từ repository. Nếu truyền batch có kiểu không tương thích, compiler phát hiện ở compile time.

Hàm createProductRepository() là factory của ứng dụng. Việc tạo repository có thể phụ thuộc database, transaction manager hoặc test double; không để generic contract tự quyết định lifecycle dependency.

## 36. Kiểm thử generic contract

Kiểm thử generic API cần cả runtime test và compile-time test:

### Kiểm tra compile time

- Repository<String, Product> chấp nhận Product và String ID.
- Repository<String, Product> từ chối ID kiểu Long.
- saveAll(Iterable<? extends Product>) chấp nhận iterable của subtype Product.
- Collection<? super Product> chấp nhận collection Product, CatalogItem<String> hoặc Object.
- Comparator supertype của Product có thể được truyền vào API max.
- API không yêu cầu raw type hoặc unchecked cast từ caller.

### Kiểm tra runtime

- findById trả đúng entity hoặc behavior not-found đã định nghĩa.
- saveAll xử lý collection rỗng và nguồn lớn.
- Comparator xác định thứ tự đúng.
- Null input và null element tuân theo contract.
- Failure giữa batch được xử lý theo transaction policy.
- API không làm lộ mutable internal collection ngoài ý muốn.

Một số trường hợp âm không thể viết thành unit test chạy bình thường vì code không biên dịch. Có thể dùng compile test riêng hoặc kiểm tra mẫu source dự kiến phải bị compiler từ chối.

## 37. Tài liệu hóa type parameter

Javadoc nên mô tả ý nghĩa và constraint của từng type parameter:

```java
/**
 * Repository cho entity có identifier.
 *
 * @param <ID> kiểu identifier của entity
 * @param <T> entity được lưu, phải cung cấp ID
 */
public interface Repository<ID, T extends Identifiable<ID>> {
    /**
     * Tìm entity theo identifier.
     *
     * @param id identifier cần tìm
     * @return entity hoặc null nếu không tìm thấy
     */
    T findById(ID id);
}
```

Tài liệu hóa null behavior, exception, mutability, thread safety và transaction boundary. Generic signature chỉ mô tả quan hệ kiểu; nó không thay thế phần hợp đồng hành vi.

Nếu API public có wildcard lồng sâu, thêm ví dụ gọi API để người dùng hiểu được kiểu nào được chấp nhận và giá trị trả về có kiểu gì.

## 38. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng raw type trong API mới | Mất type safety và xuất hiện unchecked warning | Dùng type parameter hoặc wildcard |
| Dùng List<Subtype> thay cho List<? extends Base> | Caller không truyền được list subtype | Chọn upper bound khi API chỉ đọc |
| Dùng List<Base> làm tham số nhận mọi subtype | Invariance chặn List<Subtype> | Dùng wildcard phù hợp |
| Dùng ? extends khi cần add T | Compiler không biết element type cụ thể | Dùng ? super T cho consumer |
| Dùng ? super nhưng kỳ vọng đọc lại T | Kết quả chỉ được bảo đảm là Object | Dùng type parameter hoặc kiểu cụ thể |
| Khai báo type parameter không được dùng | API phức tạp không cần thiết | Dùng wildcard |
| Trả wildcard quá rộng | Caller khó sử dụng kết quả | Trả kiểu cụ thể nếu biết |
| Bound quá chặt | Nhiều kiểu hợp lệ bị loại | Chỉ yêu cầu capability method thực sự cần |
| Tạo new T hoặc T[] | Không hợp lệ do type erasure | Factory hoặc collection |
| Overload chỉ khác generic argument | Erased signature xung đột | Đổi tên hoặc khác tham số runtime |
| Suppress unchecked warning toàn class | Che giấu lỗi type safety | Thu hẹp suppression và giải thích |
| Dùng generic varargs không an toàn | Heap pollution | Collection parameter hoặc chứng minh an toàn |
| Dùng enum ordinal làm ID | Dữ liệu đổi khi thứ tự enum đổi | Mã ổn định tường minh |
| Dùng Class<T> cho nested generic type | Không giữ đủ type argument | Type descriptor phù hợp |

## 39. Checklist review API generic

- [ ] Mỗi type parameter có vai trò rõ và được dùng trong contract.
- [ ] Bound chỉ yêu cầu capability method thực sự cần.
- [ ] Nếu có nhiều bound, class bound đứng trước interface bound.
- [ ] API phân biệt invariance của generic container với subtype của element.
- [ ] Wildcard được chọn theo hướng đọc/ghi của tham số.
- [ ] Generic method được dùng khi cần liên kết kiểu giữa nhiều vị trí.
- [ ] Return type cụ thể khi API biết element type.
- [ ] Không tạo raw type hoặc unchecked cast không cần thiết.
- [ ] Không giả định generic type argument tồn tại đầy đủ ở runtime.
- [ ] Không tạo generic array hoặc generic varargs thiếu an toàn.
- [ ] Null, mutability, ordering, exception và thread-safety contract được mô tả.
- [ ] Compile-time negative cases được kiểm tra.
- [ ] API tương thích với JDK baseline và thư viện consumer.
- [ ] Type parameter và wildcard có Javadoc cùng ví dụ sử dụng.

## 40. Bài tập thực hành

**Bối cảnh:** Xây API quản lý catalog cho nhiều loại tài sản: Product, Book và ServicePlan. Mỗi item có identifier; API cần lưu, tìm, nhập batch và chọn item theo comparator.

### Phần A — Thiết kế type model

1. Tạo CatalogItem<ID> có method getId.
2. Tạo Product và Book implement CatalogItem với ID khác nhau.
3. Tạo CatalogRepository<ID, T extends CatalogItem<ID>>.
4. Viết implementation dùng Map có generic type.
5. Kiểm tra compiler từ chối kiểu ID sai.

### Phần B — Thiết kế wildcard

1. Viết saveAll nhận Iterable<? extends T>.
2. Viết copyItems nhận nguồn extends và đích super.
3. Viết max nhận Collection<? extends T> và Comparator<? super T>.
4. Viết printAll nhận List<?>.
5. Viết swap(List<?>) bằng wildcard capture helper.

### Phần C — Type bound

1. Viết method max theo Comparable<? super T>.
2. Viết một generic method có nhiều bound.
3. Viết API repository yêu cầu entity có identifier.
4. Giải thích vì sao class bound phải đứng trước interface bound.
5. Chỉ ra nơi bound quá chặt sẽ giảm khả năng tái sử dụng.

### Phần D — Type erasure và safety

1. Tìm các thao tác new T, T.class và new T[] không hợp lệ.
2. Tạo ví dụ overload clash sau erasure.
3. Phân biệt List<?> với raw List.
4. Giải thích array covariance và generic invariance.
5. Phân tích nguy cơ heap pollution từ generic varargs.

### Phần E — Kiểm thử và tài liệu

1. Viết unit test cho batch, lookup và comparator.
2. Tạo compile-time negative cases.
3. Viết Javadoc cho từng type parameter.
4. Mô tả null, mutability, exception và thread safety.
5. Đánh giá API từ góc nhìn caller: có phải cast hoặc dùng raw type không?

**Sản phẩm cần nộp:** sơ đồ quan hệ kiểu, interface generic, implementation catalog, utility class có wildcard, compile-time cases, unit tests và Javadoc.

## 41. Ghi nhớ trọng tâm

- Generics đưa quan hệ kiểu vào hợp đồng API và cho compiler kiểm tra trước runtime.
- Type bound dùng extends để giới hạn capability của type parameter; nhiều bound tạo intersection type và class bound phải đứng trước.
- Generic container invariant: List<Integer> không phải List<Number>.
- ? extends T phù hợp với producer; ? super T phù hợp với consumer; ? dùng khi element type chưa cần biết.
- Generic method dùng type parameter khi cần liên kết kiểu giữa tham số và kết quả.
- Comparable<? super T> và Comparator<? super T> giúp API làm việc với thứ tự tự nhiên hoặc comparator của supertype.
- Wildcard capture helper cho phép thao tác nội bộ với một element type chưa biết nhưng nhất quán.
- Type erasure làm giới hạn việc tạo new T, T.class, generic array, instanceof parameterized type và overload.
- Raw type và unchecked cast chỉ nên được cô lập ở ranh giới tương thích, không dùng làm nền cho API mới.
- Generic varargs có thể gây heap pollution; @SafeVarargs chỉ có từ Java 7 và phải dùng đúng điều kiện.
- Class<T> là type token cho class cụ thể, không biểu diễn đầy đủ nested parameterized type.
- Generic signature không tự mô tả nullability, mutability, thread safety, transaction hoặc authorization.
- API generic tốt có ít type parameter, bound vừa đủ, wildcard đúng chiều và Javadoc mô tả rõ contract.
- Kiểm thử generic API cần kiểm tra cả hành vi runtime lẫn những trường hợp compiler phải từ chối.

### Tài liệu tham khảo chuẩn

- [Java Language Specification — Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html)
- [Java Language Specification — Type Inference](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html)
- [Java SE API — Collection](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html)
- [Java SE API — List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [Java SE API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html)
- [Java SE API — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html)
- [Java SE API — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html)
- [Java SE API — Enum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html)
