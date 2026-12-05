# Thiết kế lớp chứa dữ liệu generic

## Mục tiêu học tập

**Lớp chứa dữ liệu generic** (*generic data container*) là một lớp biểu diễn cấu trúc và hành vi chung nhưng cho phép người dùng chọn kiểu của giá trị được lưu. Cơ chế này có từ **Java 5** và vẫn là nền tảng của API Java hiện đại, từ `List<E>`, `Map<K,V>` cho tới các lớp chứa giá trị do ứng dụng tự định nghĩa.

Sau bài học, bạn có thể:

1. Chọn tham số kiểu `<T>`, `<K,V>` cho lớp chứa dữ liệu; giải thích vì sao thiết kế generic an toàn hơn kiểu `Object` và raw type.
2. Thiết kế API cho lớp chứa **một giá trị**: constructor, getter, factory method, bất biến (*immutable*) hoặc có thể sửa (*mutable*).
3. Thiết kế lớp chứa **nhiều phần tử** bằng `Collection<? extends T>`, `Collection<? super T>` và **defensive copy** nhằm quản lý quyền sở hữu dữ liệu.
4. Phân biệt tham số kiểu **cấp lớp** với tham số kiểu **cấp phương thức**; áp dụng type inference, wildcard và PECS cho chữ ký dễ sử dụng.
5. Quyết định rõ hợp đồng về `null`, tính thay đổi được, bình đẳng giá trị, đồng thời nhận diện các giới hạn do **type erasure**.
6. Dựng và chạy một ví dụ Java hoàn chỉnh, hiểu tính tương thích phiên bản của từng cú pháp/API.

**Phạm vi:** Đây là bài thuộc chương **Thiết kế API generic** của module `JAVA_VERSION_JAVA5`. Các nguyên tắc generic bắt đầu từ Java 5 tiếp tục được áp dụng; ví dụ sẽ ghi rõ nơi dùng tiện ích từ Java 7/8. Bài chỉ đề cập cơ chế, API và cách thiết kế vẫn hữu ích trong Java hiện nay.

---

## 1. Vì sao nên tạo lớp chứa dữ liệu generic?

Một phương án chưa dùng generics có thể lưu mọi giá trị bằng `Object`:

```java
class ObjectBox {
    private final Object value;

    ObjectBox(Object value) {
        this.value = value;
    }

    Object get() {
        return value;
    }
}
```

Người gọi cần tự ép kiểu:

```java
ObjectBox box = new ObjectBox("Java");

String text = (String) box.get(); // Ép kiểu thủ công
// Integer count = (Integer) box.get(); // Biên dịch được, lỗi ClassCastException khi chạy
```

Vấn đề ở đây không phải `Object` là kiểu sai: `Object` biểu diễn mọi kiểu tham chiếu. Vấn đề là API **không diễn đạt được quan hệ** giữa kiểu giá trị truyền vào và kiểu nhận về. Trình biên dịch không thể ngăn người dùng thực hiện cast không phù hợp.

Giải pháp generic:

```java
class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

Cách dùng:

```java
Box<String> word = new Box<>("Java");
String text = word.get();

Box<Integer> quantity = new Box<>(42);
Integer number = quantity.get();

// Integer invalid = word.get(); // Lỗi ngay khi biên dịch
```

Ở đây, `T` là **tham số kiểu cấp lớp** (*class type parameter*). Mỗi cách sử dụng `Box<String>`, `Box<Integer>` chỉ rõ kiểu giá trị hợp lệ cho API của đối tượng. Trình biên dịch duy trì ràng buộc này mà người dùng không cần tự cast.

### Ba quyết định cần có trước khi viết mã

Đặt tên lớp `Box<T>` mới chỉ giải quyết phần **kiểu dữ liệu**. Một API chứa dữ liệu có ích còn phải trả lời:

- **Số lượng và vai trò dữ liệu:** một `T`, một cặp `K,V`, hay một tập hợp `T`?
- **Quyền sửa dữ liệu:** người gọi có được thay giá trị, thêm phần tử, hoặc sửa collection trả về không?
- **Tính hợp lệ:** `null` có được chấp nhận không; dữ liệu rỗng có hợp lệ không; có cần kiểm tra điều kiện nghiệp vụ không?

Những quyết định này phải thể hiện bằng constructor, tên phương thức, kiểu trả về và mô tả hợp đồng của lớp.

## 2. Bắt đầu từ một lớp chứa giá trị đơn giản

Xét một lớp chỉ chứa đúng **một giá trị** và không cho thay thế sau khi tạo:

```java
public final class ValueBox<T> {
    private final T value;

    public ValueBox(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
```

Ý nghĩa các thành phần:

| Thành phần | Vai trò trong API |
| --- | --- |
| `ValueBox<T>` | Một khuôn mẫu lớp có tham số kiểu `T` |
| `private final T value` | Chỉ gán tham chiếu ở lúc khởi tạo; không cho mã ngoài sửa trực tiếp trường |
| `ValueBox(T value)` | Constructor yêu cầu giá trị tương thích với `T` |
| `public T get()` | Getter giữ nguyên quan hệ kiểu với lớp |
| `final class` | Ngăn subclass thay đổi những bảo đảm do lớp đưa ra thông qua kế thừa |

Việc dùng `final` ở trường và lớp giúp xây dựng API ổn định, nhưng **chưa đủ để khẳng định mọi dữ liệu bên trong bất biến**. Nếu `T` là một đối tượng có thể sửa, trạng thái của chính đối tượng ấy vẫn có thể thay đổi qua tham chiếu khác.

Ví dụ:

```java
java.util.List<String> names = new java.util.ArrayList<>();
names.add("An");

ValueBox<java.util.List<String>> box = new ValueBox<>(names);
names.add("Binh");

System.out.println(box.get()); // [An, Binh]
```

Tham chiếu trường `value` không thay đổi, nhưng đối tượng `List<String>` mà nó trỏ tới đã bị sửa. Muốn bảo vệ **nội dung collection**, cần chính sách *defensive copy*, sẽ được trình bày ở mục 6.

### Hợp đồng null cần rõ ràng

Với constructor `ValueBox(T value)` ở trên, `null` là một giá trị hợp lệ ở mức kiểu tĩnh:

```java
ValueBox<String> emptyValue = new ValueBox<>(null);
System.out.println(emptyValue.get() == null); // true
```

Nếu nghiệp vụ yêu cầu giá trị **không null**, cần kiểm tra trong constructor hoặc factory. Ví dụ với `java.util.Objects.requireNonNull` (có từ **Java 7**):

```java
public ValueBox(T value) {
    this.value = java.util.Objects.requireNonNull(value, "value");
}
```

Lựa chọn cho phép hay cấm `null` phụ thuộc hợp đồng thực tế. Không để caller phải đoán: hãy tài liệu hóa hoặc áp dụng kiểm tra rõ ràng, nhất quán cho mọi đường khởi tạo.

## 3. Thiết kế static generic factory method

Một lớp generic thường cung cấp factory method để người dùng không cần lặp type argument ở constructor.

```java
public final class ValueBox<T> {
    private final T value;

    private ValueBox(T value) {
        this.value = value;
    }

    public static <E> ValueBox<E> of(E value) {
        return new ValueBox<>(value);
    }

    public T get() {
        return value;
    }
}
```

Cách gọi:

```java
ValueBox<String> title = ValueBox.of("Generics");
ValueBox<Integer> count = ValueBox.of(15);

System.out.println(title.get()); // Generics
System.out.println(count.get()); // 15
```

Điểm quan trọng là **`<E>` được khai báo riêng cho phương thức `of`**. Phương thức `static` không thể dùng trực tiếp `T` của lớp generic, vì nó được gọi mà không cần có một instance `ValueBox<T>` nào.

Cách viết sau **không hợp lệ**:

```java
class InvalidBox<T> {
    // Không hợp lệ: static context không có T cấp lớp
    // static T makeDefault() { return null; }
}
```

Cách viết đúng:

```java
public static <E> ValueBox<E> of(E value) {
    return new ValueBox<>(value);
}
```

Cũng có thể đặt tên tham số kiểu của factory là `T`:

```java
public static <T> ValueBox<T> of(T value) {
    return new ValueBox<>(value);
}
```

Dạng này hợp lệ vì `T` ở `<T>` là **tham số kiểu mới của phương thức**, che khuất tên `T` cấp lớp. Trong một bài học về phạm vi kiểu, chọn `E` giúp tránh nhầm. Trong thư viện thực tế, tên `T` cho factory generic cũng rất phổ biến nếu API đã đủ rõ.

### Suy luận kiểu và diamond operator

Java 7 bổ sung cú pháp diamond `<>`, nên ở Java 7+ có thể viết:

```java
ValueBox<String> a = new ValueBox<>("Java"); // nếu constructor public
```

Java 8 cải thiện khả năng suy luận kiểu theo ngữ cảnh. Với factory ở trên, trình biên dịch thường suy luận `E` từ đối số và kiểu đích:

```java
ValueBox<Number> score = ValueBox.of(10);
ValueBox<String> text = ValueBox.of("hello");
```

Đây là **cơ chế ở cấp biên dịch**, không tạo một class runtime khác nhau cho `ValueBox<Number>` và `ValueBox<String>`.

**Thiết kế nên chọn một cách khởi tạo rõ ràng:** constructor public phù hợp khi tạo đối tượng đơn giản và không có yêu cầu kiểm soát; static factory phù hợp khi muốn đặt tên nghiệp vụ, xác thực đầu vào, hoặc che giấu chi tiết khởi tạo. Không nhất thiết đưa cả hai vào API nếu chúng có cùng vai trò và không thêm lợi ích.

## 4. Phương thức của container: khi nào cần thêm tham số kiểu?

Trong một lớp `ValueBox<T>`, phương thức đọc giá trị dùng **chính `T` đã khai báo ở lớp**:

```java
public T get() {
    return value;
}
```

Không cần viết `public <T> T get()`. Cách viết có `<T>` mới sẽ khai báo **một tham số kiểu hoàn toàn khác**, làm mất liên hệ mong muốn với trường `value`.

Khi phương thức cần tạo **kiểu kết quả mới**, dùng tham số kiểu cấp phương thức, thường đặt là `<R>`:

```java
import java.util.function.Function;

public <R> ValueBox<R> map(Function<? super T, ? extends R> mapper) {
    R result = mapper.apply(value);
    return ValueBox.of(result);
}
```

Ví dụ:

```java
ValueBox<String> input = ValueBox.of("Java");
ValueBox<Integer> length = input.map(String::length);

System.out.println(length.get()); // 4
```

Ở lời gọi này:

- `T = String` đến từ `ValueBox<String>`.
- `R = Integer` được suy luận cho **riêng lời gọi `map`**; `String.length()` trả về `int`, được boxing khi tương thích với `Function`.
- `Function<? super T, ? extends R>` chấp nhận hàm xử lý `T` hoặc kiểu cha của `T` và trả `R` hoặc subtype của `R`.
- Kiểu của hộp gốc vẫn là `ValueBox<String>`; hộp mới có kiểu `ValueBox<Integer>`.

**Phiên bản:** `Function`, lambda và method reference có từ **Java 8**. Cơ chế generic method và wildcard trong chữ ký trên là những nền tảng từ Java 5 vẫn tiếp tục được sử dụng.

### Có nên thêm `set(T)`?

Nếu container cần thay giá trị trong vòng đời:

```java
public final class MutableBox<T> {
    private T value;

    public MutableBox(T initial) {
        this.value = initial;
    }

    public T get() {
        return value;
    }

    public void set(T next) {
        this.value = next;
    }
}
```

`MutableBox<String>` chỉ nhận giá trị `String` (hoặc `null` nếu cho phép). Thiết kế này phù hợp khi đối tượng thực sự cần **thay đổi trạng thái**. Tuy nhiên, `get()/set()` thông thường **không an toàn khi nhiều luồng truy cập đồng thời mà không có cơ chế đồng bộ**.

Nếu nghiệp vụ chỉ cần giữ một giá trị nhất quán, cách thiết kế bất biến thường giúp người dùng API dễ hiểu và dễ chia sẻ dữ liệu hơn. Không đưa `set(T)` vào chỉ vì container có thể viết được.

## 5. Lớp generic có nhiều vai trò kiểu

Một lớp chỉ có một loại giá trị dùng `<T>`. Khi dữ liệu có **hai vai trò kiểu khác nhau**, dùng nhiều tham số, ví dụ `Pair<L,R>`:

```java
public final class Pair<L, R> {
    private final L left;
    private final R right;

    private Pair(L left, R right) {
        this.left = left;
        this.right = right;
    }

    public static <A, B> Pair<A, B> of(A left, B right) {
        return new Pair<>(left, right);
    }

    public L left() {
        return left;
    }

    public R right() {
        return right;
    }
}
```

Cách dùng:

```java
Pair<String, Integer> entry = Pair.of("attempts", 3);

String key = entry.left();
Integer value = entry.right();
```

`L` và `R` là **hai tham số kiểu độc lập**. Từng getter trả đúng loại giá trị nó đại diện. Factory `of` có `<A,B>` riêng vì phương thức là `static`.

Một mô hình nghiệp vụ có ý nghĩa rõ ràng (ví dụ `UserId` và `VisitCount`) có thể xứng đáng với **một lớp có tên miền nghiệp vụ** riêng thay vì mọi nơi đều truyền `Pair<String,Integer>`. Generic container hữu ích khi nó mô tả một cơ chế tái sử dụng thực sự.

## 6. Thiết kế container chứa nhiều phần tử

Với một tập giá trị cùng loại, Java đã cung cấp `Collection<E>`, `List<E>`, `Set<E>` và các implementation chuẩn. Chỉ nên tạo một lớp bao ngoài nếu nó mang **hợp đồng hoặc hành vi bổ sung**: ví dụ snapshot không cho sửa, thông tin validation, hành vi chuyển đổi, hoặc API định hướng nghiệp vụ.

Một mục tiêu thực tế: giữ lại **ảnh chụp danh sách phần tử tại thời điểm khởi tạo**, không để caller sửa thông qua danh sách đầu vào hoặc getter.

### 6.1. Cách viết có vấn đề: giữ nguyên tham chiếu

```java
import java.util.List;

class UnsafeSnapshot<T> {
    private final List<T> items;

    UnsafeSnapshot(List<T> items) {
        this.items = items;
    }

    List<T> items() {
        return items;
    }
}
```

Người dùng có thể sửa qua **hai đường**:

```java
List<String> original = new java.util.ArrayList<>();
original.add("A");

UnsafeSnapshot<String> snapshot = new UnsafeSnapshot<>(original);
original.add("B");            // Sửa qua tham chiếu đầu vào
snapshot.items().add("C");    // Sửa qua getter
```

Dù trường `items` là `final`, nội dung danh sách không được bảo vệ. Nếu yêu cầu là “snapshot”, code trên **vi phạm hợp đồng**.

### 6.2. Defensive copy và unmodifiable view

Một hướng thiết kế dùng API có từ lâu trong Java Collections:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;

public final class Snapshot<T> {
    private final List<T> items;

    private Snapshot(Collection<? extends T> source) {
        List<T> copy = new ArrayList<>(source);
        this.items = Collections.unmodifiableList(copy);
    }

    public static <E> Snapshot<E> of(Collection<? extends E> source) {
        return new Snapshot<>(source);
    }

    public List<T> items() {
        return items;
    }
}
```

Ở constructor:

1. `new ArrayList<>(source)` **sao chép phần tử** sang danh sách do container sở hữu.
2. `Collections.unmodifiableList(copy)` tạo một **view không cho phép thao tác sửa qua view đó**.
3. Vì `copy` chỉ nằm trong constructor, không bị chia sẻ ra ngoài dưới một tham chiếu có thể sửa, caller không thể sửa danh sách snapshot thông qua đầu vào hoặc getter.
4. Getter trả `List<T>` để người gọi **đọc đúng kiểu**. Hợp đồng “không cho sửa” phải được mô tả và hành vi thao tác sửa sẽ ném `UnsupportedOperationException`.

Cách dùng:

```java
List<Integer> original = new ArrayList<>();
original.add(10);

Snapshot<Integer> saved = Snapshot.of(original);
original.add(20);

System.out.println(saved.items()); // [10]

// saved.items().add(30); // Biên dịch được nhưng ném UnsupportedOperationException
```

**Phân biệt bất biến của collection và bất biến sâu:**

- Snapshot giữ độc lập **cấu trúc danh sách**: thêm/xóa/sắp xếp danh sách nguồn không làm thay đổi danh sách đã sao chép.
- Snapshot **không sao chép sâu từng phần tử**. Nếu phần tử là đối tượng mutable và một tham chiếu khác sửa trạng thái của phần tử, thay đổi đó vẫn quan sát được qua snapshot.
- Việc không cho phép sửa danh sách không làm các phần tử bên trong tự động trở nên bất biến.

Ví dụ:

```java
List<StringBuilder> data = new ArrayList<>();
StringBuilder builder = new StringBuilder("A");
data.add(builder);

Snapshot<StringBuilder> saved = Snapshot.of(data);
builder.append("B");

System.out.println(saved.items().get(0)); // AB
```

Để có bất biến sâu, cần thiết kế dữ liệu phần tử bất biến hoặc sao chép phòng vệ **theo đặc tính của từng kiểu phần tử**. Một container generic `Snapshot<T>` không thể tự biết cách sao chép sâu mọi kiểu `T`.

### 6.3. Có nên dùng `List.copyOf`?

Trên **Java 10 trở lên**, `List.copyOf(Collection<? extends E>)` trả về danh sách không sửa được và không chấp nhận phần tử `null`. Đây là lựa chọn gọn khi hợp đồng yêu cầu **không null**:

```java
// Chỉ áp dụng Java 10+:
this.items = List.copyOf(source);
```

Nhưng hai cách **không hoàn toàn giống nhau**:

- `Collections.unmodifiableList(new ArrayList<>(source))` tạo bản sao cấu trúc và **có thể giữ `null`** nếu nguồn chứa `null`.
- `List.copyOf(source)` **từ chối `null`**; API có thể tái sử dụng danh sách đã là unmodifiable thay vì luôn cấp phát bản sao vật lý mới.
- Cả hai đều **không tự sao chép sâu** các đối tượng phần tử.

Lựa chọn dựa trên **JDK tối thiểu mà sản phẩm hỗ trợ** và hợp đồng về null; không thay đổi giữa hai cách nếu chưa cân nhắc hành vi.

## 7. Vì sao constructor/factory nên nhận `Collection<? extends T>`?

Generic Java **bất biến** (*invariant*): `List<Integer>` không phải subtype của `List<Number>`. Dù `Integer extends Number`, phép gán sau vẫn lỗi:

```java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers; // Lỗi biên dịch
```

Nếu factory của snapshot nhận chính xác `Collection<T>`:

```java
// Chữ ký hẹp hơn:
static <T> Snapshot<T> of(Collection<T> source) { /* ... */ }
```

Nó gây khó khăn khi người dùng muốn tạo `Snapshot<Number>` từ `List<Integer>`, dù container chỉ **đọc** dữ liệu để sao chép.

Chữ ký linh hoạt hơn:

```java
public static <E> Snapshot<E> of(Collection<? extends E> source) {
    return new Snapshot<>(source);
}
```

Cho phép:

```java
List<Integer> ids = new ArrayList<>();
ids.add(1);
ids.add(2);

Snapshot<Integer> sameType = Snapshot.of(ids);
Snapshot<Number> widened = Snapshot.of(ids);
```

Trường hợp thứ hai hợp lệ vì danh sách `Integer` là **nguồn cung cấp** các phần tử có thể sử dụng như `Number`; Java có thể suy luận `E = Number` từ ngữ cảnh kiểu đích.

Đây là nửa đầu của nguyên tắc **PECS — Producer Extends, Consumer Super**:

- **Nguồn đọc** phần tử kiểu `T`: `? extends T`.
- **Đích nhận** phần tử kiểu `T`: `? super T`.

Không nên đặt `? extends T` vào **mọi** thành viên. Ví dụ getter nội bộ đã có `List<T>` và cung cấp danh sách không cho sửa: trả `List<T>` giúp caller đọc với kiểu rõ ràng; wildcard ở kiểu trả về có thể làm API khó dùng hơn mà không mang lại lợi ích.

## 8. Thiết kế API ghi dữ liệu vào nơi nhận: `? super T`

Lớp snapshot giữ danh sách không sửa được, nhưng có thể cung cấp phương thức **sao chép phần tử sang collection do caller cung cấp**:

```java
public void copyInto(Collection<? super T> destination) {
    for (T item : items) {
        destination.add(item);
    }
}
```

Nếu `T = Integer`, caller có thể truyền `Collection<Integer>`, `Collection<Number>` hoặc `Collection<Object>`:

```java
Snapshot<Integer> source = Snapshot.of(
        java.util.Arrays.asList(1, 2, 3));

List<Number> numbers = new ArrayList<>();
source.copyInto(numbers);

System.out.println(numbers); // [1, 2, 3]
```

`Collection<? super T>` mô tả **đích nhận**: mọi phần tử có kiểu `T` có thể được thêm vào collection mà đối số kiểu là `T` hoặc một kiểu cha của nó.

Chữ ký `Collection<T>` hẹp hơn không cần thiết: nó từ chối `List<Number>` dù đủ khả năng chứa `Integer`. Ngược lại, `Collection<?>` không cho phép thêm các phần tử kiểu `T` khác `null`, nên không phù hợp làm tham số đích ghi.

**Giới hạn runtime:** chữ ký `Collection<? super T>` bảo đảm **an toàn kiểu**, nhưng không bảo đảm collection cho sửa, không đầy, hoặc chấp nhận `null`. Nếu `destination` là collection unmodifiable hoặc có quy tắc riêng, `add` vẫn có thể ném ngoại lệ. Nếu muốn đảm bảo thao tác tất cả hoặc không có phần tử nào được thêm, cần thiết kế transaction riêng; vòng lặp ở trên có thể đã ghi một số phần tử trước khi có lỗi.

### Phương thức copy generic độc lập với lớp

Khi thao tác không cần trạng thái instance, một utility generic method là lựa chọn tự nhiên:

```java
public static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

`<T>` của phương thức liên kết nguồn và đích. Thiết kế này dùng lại ý tưởng trong API Collections của Java, ví dụ `Collections.copy(List<? super T>, List<? extends T>)`. Lưu ý `Collections.copy` **ghi đè vào vị trí sẵn có** và yêu cầu danh sách đích đủ phần tử; còn `appendAll` ở trên **thêm** phần tử.

## 9. Thiết kế chuyển đổi dữ liệu với method-level generic `<R>`

Nếu container hỗ trợ ánh xạ phần tử sang một kiểu khác, tham số kiểu **cấp phương thức** rất phù hợp:

```java
import java.util.function.Function;

public <R> Snapshot<R> map(
        Function<? super T, ? extends R> mapper) {

    List<R> result = new ArrayList<>();
    for (T item : items) {
        result.add(mapper.apply(item));
    }
    return Snapshot.of(result);
}
```

Ví dụ:

```java
Snapshot<Integer> ids = Snapshot.of(
        java.util.Arrays.asList(10, 20));

Snapshot<String> labels = ids.map(id -> "ID-" + id);

System.out.println(labels.items()); // [ID-10, ID-20]
```

Giải thích:

- `T = Integer` đến từ lớp `Snapshot<Integer>` đang nhận lời gọi.
- `R = String` được suy luận riêng cho lời gọi `map`.
- `? super T` ở **đầu vào** của `Function`: mapper chấp nhận `Integer` hoặc kiểu cha của `Integer`.
- `? extends R` ở **đầu ra** của `Function`: mapper có thể trả `R` hoặc một subtype của `R`.
- Container mới sở hữu danh sách kết quả riêng, không sửa danh sách ban đầu.

**Về phiên bản:** `Function` và biểu thức lambda có từ **Java 8**; việc đặt `<R>` trước kiểu trả về và dùng wildcard là nền tảng generics từ Java 5. Ví dụ này minh họa cách các cơ chế Java 5 tiếp tục được dùng trong API Java hiện đại.

**Về null và ngoại lệ:** nếu mapper trả `null`, thiết kế snapshot dùng `ArrayList` và `Collections.unmodifiableList` như ở mục 6 vẫn có thể chứa `null`. Nếu chọn `List.copyOf`, kết quả `null` sẽ bị từ chối. Ngoại lệ từ mapper được truyền ra ngoài, danh sách snapshot ban đầu vẫn giữ nguyên.

## 10. Ví dụ hoàn chỉnh: `Snapshot<T>` an toàn kiểu và bảo vệ cấu trúc dữ liệu

Lưu toàn bộ ví dụ sau vào **một tệp** `GenericContainerDemo.java`. Ví dụ sử dụng JDK 17 để thực hành; generics, bounded wildcard và Collections API cốt lõi xuất hiện từ Java 5 hoặc sớm hơn. Phần `Function` và lambda dùng Java 8+, `Objects.requireNonNull` dùng Java 7+.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public class GenericContainerDemo {

    public static final class Snapshot<T> {
        private final List<T> items;

        private Snapshot(Collection<? extends T> source) {
            Objects.requireNonNull(source, "source");
            List<T> copy = new ArrayList<>(source);
            this.items = Collections.unmodifiableList(copy);
        }

        public static <E> Snapshot<E> of(Collection<? extends E> source) {
            return new Snapshot<>(source);
        }

        public int size() {
            return items.size();
        }

        public List<T> items() {
            return items;
        }

        public void copyInto(Collection<? super T> destination) {
            Objects.requireNonNull(destination, "destination");
            for (T item : items) {
                destination.add(item);
            }
        }

        public <R> Snapshot<R> map(
                Function<? super T, ? extends R> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            List<R> mapped = new ArrayList<>();
            for (T item : items) {
                mapped.add(mapper.apply(item));
            }
            return Snapshot.of(mapped);
        }
    }

    public static void main(String[] args) {
        List<Integer> original = new ArrayList<>(
                Arrays.asList(3, 1, 2));

        Snapshot<Integer> saved = Snapshot.of(original);
        original.add(99);

        List<Number> destination = new ArrayList<>();
        saved.copyInto(destination);

        Snapshot<String> labels = saved.map(id -> "ID-" + id);
        Snapshot<Number> numeric = Snapshot.of(original);

        System.out.println(saved.items());
        System.out.println(destination);
        System.out.println(labels.items());
        System.out.println(numeric.items());
        System.out.println(saved.size());

        try {
            saved.items().add(7);
        } catch (UnsupportedOperationException expected) {
            System.out.println("Snapshot khong cho sua danh sach");
        }
    }
}
```

Biên dịch và chạy:

```sh
javac --release 17 -Xlint:unchecked,rawtypes GenericContainerDemo.java
java GenericContainerDemo
```

Kết quả dự kiến:

```text
[3, 1, 2]
[3, 1, 2]
[ID-3, ID-1, ID-2]
[3, 1, 2, 99]
3
Snapshot khong cho sua danh sach
```

Giải thích theo các quyết định API:

1. `Snapshot.of(original)` dùng **static generic factory** để suy luận `T = Integer`.
2. Constructor dùng `Collection<? extends T>` vì chỉ cần **đọc** nguồn và sao chép.
3. `original.add(99)` không sửa `saved`, vì `saved` có một bản sao danh sách độc lập.
4. `saved.copyInto(destination)` dùng `Collection<? super T>` nên đích `List<Number>` nhận được các `Integer`.
5. `saved.map(...)` thêm kiểu `R = String` mà không thay đổi `T = Integer` của snapshot gốc.
6. `Snapshot<Number> numeric = Snapshot.of(original)` thể hiện khả năng suy luận **kiểu đích rộng hơn** từ nguồn `List<Integer>`.
7. `saved.items()` trả `List<T>` đúng kiểu, nhưng các thao tác sửa qua view ném `UnsupportedOperationException`.
8. `size()` không cần generic method riêng vì chỉ trả một số nguyên.

**Tính chất đã bảo đảm:** bảo vệ cấu trúc danh sách snapshot trước sửa đổi thông qua nguồn và getter, bảo đảm type safety ở API, và cung cấp phép ánh xạ sang snapshot mới. **Điều chưa được bảo đảm:** bất biến sâu của từng phần tử, việc đích `copyInto` luôn cho phép thêm, hoặc an toàn luồng khi caller tự sửa các đối tượng phần tử.

## 11. Có cần giới hạn `T extends ...` không?

Với lớp chỉ **lưu rồi trả lại** giá trị, nên ưu tiên khai báo không giới hạn:

```java
class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

Thêm `extends Number` vào lớp trên sẽ khiến `Holder<String>` không dùng được, mặc dù các phương thức chưa hề cần khả năng nào riêng của `Number`.

Chỉ thêm bound khi **hợp đồng hoặc phép toán** của container yêu cầu. Ví dụ, nếu lớp cần gọi `doubleValue()`:

```java
public final class NumericBox<N extends Number> {
    private final N value;

    public NumericBox(N value) {
        this.value = value;
    }

    public double asDouble() {
        return value.doubleValue();
    }

    public N get() {
        return value;
    }
}
```

Khi đó `NumericBox<Integer>` và `NumericBox<Double>` hợp lệ, `NumericBox<String>` không hợp lệ. Bound bảo đảm `doubleValue()` khả dụng trong thân lớp.

Nếu container cần sắp xếp hoặc so sánh một `T`, ràng buộc thường được đặt ở **phương thức cần so sánh**, chẳng hạn:

```java
public static <T extends Comparable<? super T>> T max(
        Collection<? extends T> values) {

    java.util.Iterator<? extends T> it = values.iterator();
    if (!it.hasNext()) {
        throw new IllegalArgumentException("values must not be empty");
    }
    T best = it.next();

    while (it.hasNext()) {
        T item = it.next();
        if (item.compareTo(best) > 0) {
            best = item;
        }
    }
    return best;
}
```

Ràng buộc `Comparable<? super T>` là mẫu vẫn phổ biến trong thuật toán Java generic. Ví dụ giả định các phần tử không phải `null`. Một bound cấp phương thức chỉ nên được đưa vào nếu logic phương thức cần; tránh làm toàn bộ container bị giới hạn kiểu không cần thiết.

## 12. Type erasure ảnh hưởng thiết kế container như thế nào?

Java generics sử dụng **type erasure**: type argument như `String`, `Integer` thường không trở thành một lớp runtime riêng. Với `class ValueBox<T>` không có bound, nhiều vị trí dùng `T` bị xóa thành `Object` trong bytecode.

```java
ValueBox<String> text = ValueBox.of("Java");
ValueBox<Integer> number = ValueBox.of(10);

System.out.println(text.getClass() == number.getClass()); // true
```

Vì vậy, một số cách viết tưởng như hợp lý **không hợp lệ**:

```java
class Incorrect<T> {
    // static T defaultValue;       // Không thể dùng T cấp lớp ở static field
    // T create() { return new T(); } // Không thể tạo instance bằng new T()
    // T[] createArray() { return new T[10]; } // Không thể new T[]
}

// if (any instanceof ValueBox<String>) { ... } // Không hợp lệ
```

Có thể kiểm tra `instanceof ValueBox<?>` nếu cần kiểm tra lớp runtime, nhưng thao tác đó không xác nhận type argument `String`. Nếu việc khởi tạo đối tượng cần thông tin runtime, API có thể nhận **factory** hoặc **type token** như `Class<T>`, thay vì kỳ vọng một `T.class` tự tồn tại.

### Raw type không phải cách thay thế wildcard

```java
ValueBox raw = ValueBox.of("text"); // Raw type: nên tránh
ValueBox<?> unknown = ValueBox.of("text"); // Biết có kiểu nào đó, nhưng không biết cụ thể
```

Với `ValueBox<?>`, `get()` có thể đọc thành `Object` một cách an toàn. Raw type bỏ bớt kiểm tra generic và dễ tạo các thao tác không an toàn. Hãy dùng wildcard khi không cần biết chính xác type argument.

### Không overload chỉ dựa vào type argument

Hai chữ ký sau có cùng erasure:

```java
// void save(List<String> strings) {}
// void save(List<Integer> integers) {}
```

Cả hai đều trở thành `save(List)` ở mức erasure, nên không thể cùng khai báo như hai overload trong một lớp. Thiết kế một generic method, đổi tên theo nghiệp vụ hoặc dùng kiểu tham số thật sự khác thay vì cố phân biệt bằng `<String>`/`<Integer>`.

**Thiết kế API công khai:** đừng giả định thay bound hoặc chữ ký generic luôn chỉ là thay đổi ở mã nguồn. Bound đầu tiên ảnh hưởng erasure của type variable và có thể ảnh hưởng tương thích nhị phân với mã client đã biên dịch.

## 13. Bình đẳng giá trị, `hashCode` và `toString`

Với container bất biến, người dùng có thể muốn so sánh **giá trị** thay vì so sánh **danh tính đối tượng**. Mặc định `Object.equals` so sánh theo danh tính. Nếu lớp cần value equality, phải quyết định rõ:

- Hai container được xem là bằng nhau khi nào: cùng loại container và các giá trị thành phần bằng nhau hay còn cần thêm metadata?
- Có cho phép so sánh container có các type argument khác nhau nhưng chứa giá trị bằng nhau không?
- `equals` và `hashCode` phải nhất quán: hai đối tượng bằng nhau phải có cùng hash code.
- Phần tử được chứa có mutable không? Nếu có, dùng đối tượng đó làm key trong `HashMap` có thể nguy hiểm khi giá trị hash thay đổi sau khi chèn.

Ví dụ một `ValueBox<T>` đơn giản với value equality:

```java
public final class ValueBox<T> {
    private final T value;

    private ValueBox(T value) {
        this.value = value;
    }

    public static <E> ValueBox<E> of(E value) {
        return new ValueBox<>(value);
    }

    public T get() {
        return value;
    }

    @Override
    public boolean equals(Object candidate) {
        if (this == candidate) {
            return true;
        }
        if (!(candidate instanceof ValueBox<?>)) {
            return false;
        }
        ValueBox<?> other = (ValueBox<?>) candidate;
        return java.util.Objects.equals(value, other.value);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(value);
    }

    @Override
    public String toString() {
        return "ValueBox[" + value + "]";
    }
}
```

`instanceof ValueBox<?>` hợp lệ vì `ValueBox<?>` là kiểu *reifiable* cho phép kiểm tra runtime; `instanceof ValueBox<String>` thì không. `Objects.equals/hashCode` có từ Java 7; kỹ thuật triển khai generics/wildcard vẫn hữu ích trong Java hiện đại.

**Giới hạn cần nhớ:** đây là bình đẳng theo `value`. Nếu `value` là đối tượng mutable, kết quả `equals/hashCode` có thể thay đổi khi nó thay đổi. Dùng một container chứa dữ liệu có thể sửa làm key của hash collection đòi hỏi thiết kế kỹ hơn.

Nếu lớp chỉ dùng để bọc tạm một tham chiếu mà không có ngữ nghĩa giá trị riêng, không bắt buộc override `equals/hashCode`. Hãy chọn theo hợp đồng miền nghiệp vụ.

## 14. Tham số kiểu không thay thế các quy tắc runtime

Generic đảm bảo quan hệ kiểu ở **thời điểm biên dịch**. Nó không tự làm các công việc sau:

| Yêu cầu | Có tự được generics bảo đảm? | Cần thiết kế thêm |
| --- | --- | --- |
| Chỉ nhận phần tử phù hợp `T` trong mã Java có kiểm tra kiểu | Có | Bật cảnh báo khi tích hợp mã legacy/raw; tránh unchecked cast |
| Không nhận `null` | Không | Xác thực dữ liệu, ghi hợp đồng rõ ràng |
| Không cho sửa container qua getter | Không | Defensive copy, unmodifiable view hoặc API bất biến |
| Phần tử được chứa không bị sửa | Không | Dùng kiểu phần tử bất biến hoặc quy tắc sao chép phù hợp |
| Có thể chia sẻ đối tượng giữa nhiều thread | Không | Thiết kế đồng bộ hoặc an toàn công bố/truy cập |
| Giữ type argument cụ thể của từng instance tại runtime | Không | Type token hoặc thiết kế metadata khi thực sự cần |
| Luôn copy/add thành công vào collection caller cung cấp | Không | Kiểm tra ràng buộc runtime của collection đích, xử lý lỗi |
| Container thực sự có ý nghĩa nghiệp vụ | Không | API theo nghiệp vụ, invariant và naming rõ ràng |

### Ghi chú về concurrency

Một `ValueBox<T>` có trường `final` và không có setter vẫn có thể chứa `ArrayList<T>` hoặc đối tượng mutable mà luồng khác sửa. **Bất biến của wrapper không tự động kéo theo an toàn luồng của toàn bộ đồ thị đối tượng**.

Với `Snapshot<T>` sao chép danh sách và trả unmodifiable view, cấu trúc list sau khởi tạo không đổi qua API. Tuy nhiên phần tử bên trong vẫn có thể mutable và cập nhật đồng thời. Nếu yêu cầu thread safety thực sự, cần mô tả mô hình chia sẻ, quyền sở hữu, safe publication và/hoặc cơ chế đồng bộ phù hợp theo Java Memory Model.

Cũng cần phân biệt `AtomicInteger` với container generic bất kỳ: `AtomicInteger` là một API chuyên biệt cho phép những thao tác nguyên tử trên `int`, **không** có nghĩa `Box<Integer>` hay `MutableBox<Integer>` tự có tính atomic.

## 15. Những lỗi thiết kế thường gặp

### Lỗi 1 — Trả trực tiếp collection nội bộ có thể sửa

```java
class MyBag<T> {
    private final List<T> internal = new ArrayList<>();

    public List<T> items() {
        return internal; // Caller có thể thêm/xóa tùy ý
    }
}
```

Nếu mục đích là bảo vệ trạng thái nội bộ, cần trả view thích hợp hoặc snapshot theo hợp đồng. Ngược lại, nếu chủ đích muốn caller có quyền sửa trực tiếp danh sách, hãy coi đó là một **quyền công khai của API** và tài liệu hóa nhất quán.

### Lỗi 2 — Cho rằng `List<? extends T>` cho phép thêm `T`

```java
static void wrong(List<? extends Number> list) {
    // list.add(1); // Lỗi: không biết kiểu phần tử thực tế
}
```

`List<? extends Number>` có thể là `List<Double>`, nên thêm `Integer` là không an toàn. Dùng `List<? super Number>` khi mục tiêu là ghi các `Number`; dùng `List<? extends Number>` khi mục tiêu là đọc.

### Lỗi 3 — Dùng `<T>` của lớp ở static method

```java
class DataBox<T> {
    // static DataBox<T> of(T value) { ... } // Không hợp lệ

    static <E> DataBox<E> of(E value) {
        return new DataBox<>();
    }
}
```

Ví dụ trên chỉ minh họa **phạm vi kiểu**; để hoàn chỉnh cần constructor và nơi lưu `E`. Trong API thực tế, static factory phải tự khai báo tham số kiểu riêng.

### Lỗi 4 — Chọn bound quá rộng hoặc quá hẹp

- `class Box<T extends Serializable>` chỉ để chứa giá trị thông thường làm hạn chế người dùng không cần thiết.
- `class NumericBox<T>` mà lại ép kiểu `T` sang `Number` ở runtime để gọi `doubleValue()` là dấu hiệu cần bound nếu hợp đồng thực sự đòi dữ liệu dạng `Number`.

**Tiêu chí:** chỉ ràng buộc `T` khi hành vi của API thật sự cần khả năng đó.

### Lỗi 5 — Thiết kế container generic khi `List<T>` đã đủ

Nếu code chỉ lưu/dọc danh sách không có invariant, validation, metadata hay hành vi bổ sung, dùng trực tiếp `List<T>` hoặc các API Collections thường đơn giản hơn. Tạo lớp generic mới mang đến trách nhiệm duy trì API, hành vi sửa được và tài liệu tương thích.

### Lỗi 6 — Hiểu nhầm primitive và type argument

`T` trong Java generics là kiểu tham chiếu (*reference type*). Không thể khai báo:

```java
// ValueBox<int> invalid; // Không hợp lệ
ValueBox<Integer> valid = ValueBox.of(10); // int được boxing thành Integer
```

Autoboxing có từ Java 5 và vẫn hoạt động, nhưng khi dữ liệu kiểu primitive có số lượng rất lớn hoặc thao tác chuyên biệt, nên cân nhắc cấu trúc chuyên dụng như `int[]`, `IntStream` hoặc kiểu API tương ứng. Không nên kỳ vọng một container generic tự loại bỏ mọi chi phí boxing.

### Lỗi 7 — Trả wildcard quá rộng khiến caller khó dùng

```java
// Getter ít hữu ích nếu caller cần xử lý đúng T:
public List<? super T> items() { ... }
```

Đọc phần tử qua `List<? super T>` chỉ được bảo đảm kiểu `Object`. Nếu lớp đã sở hữu `List<T>` và hợp đồng cho phép caller đọc phần tử đúng kiểu, `List<T>` thường là kiểu trả về tự nhiên hơn. Wildcard chủ yếu có ích ở **tham số tiếp nhận dữ liệu**.

## 16. Checklist thiết kế trước khi công bố API

1. **Xác định vai trò dữ liệu:** một giá trị `T`, nhiều phần tử `T` hay các vai trò độc lập `K,V`?
2. **Đặt tên theo miền nghiệp vụ:** tên container có nói rõ việc lưu, snapshot, validate hay chuyển đổi không?
3. **Chọn quyền sửa:** immutable wrapper, snapshot cấu trúc hay mutable container? Setter có thật sự cần?
4. **Quy định null và empty:** chấp nhận `null`, từ chối ngay khi tạo, hay biểu diễn thiếu vắng bằng API khác?
5. **Cân nhắc defensive copy:** có cần tách collection khỏi nguồn và getter không? Phần tử mutable cần giải pháp gì?
6. **Thiết kế type parameter hợp lý:** dùng `<T>` cấp lớp cho dữ liệu; `<R>` cấp phương thức cho kết quả khác; bound chỉ khi cần khả năng cụ thể.
7. **Áp dụng PECS ở đầu vào:** `? extends T` cho nguồn cung cấp, `? super T` cho đích tiêu thụ.
8. **Giữ kiểu trả về hữu dụng:** ưu tiên `T`, `List<T>` khi đúng hợp đồng; tránh wildcard rộng làm mất thông tin không cần thiết.
9. **Xét runtime:** type erasure, equality/hash, các ràng buộc collection đích, thread safety và chi phí copy.
10. **Kiểm tra phiên bản JDK:** xác nhận API như `Objects` (Java 7), `Function` (Java 8), `List.copyOf` (Java 10) phù hợp phiên bản mục tiêu.
11. **Biên dịch với warnings:** dùng `javac --release <version> -Xlint:unchecked,rawtypes` khi phù hợp để phát hiện sự mất an toàn của generic.
12. **Viết thử ví dụ dùng API từ phía caller:** có tạo, đọc, chuyển đổi, sao chép sang kiểu cha và hiểu được hành vi khi dữ liệu nguồn thay đổi không?

## 17. Bài tập có gợi ý

### Bài 1 — Thiết kế `Box<T>` có factory

Yêu cầu: tạo lớp chứa một giá trị, không cho thay đổi sau khi tạo, và có `static <E> Box<E> of(E value)`. Hãy thử:

```java
Box<String> first = Box.of("hello");
Box<Integer> second = Box.of(10);
```

**Gợi ý:** `private final T value`; constructor private; `get()` trả `T`; factory khai báo `<E>`. Đặt chính sách `null` và thể hiện bằng một đoạn mã kiểm tra hoặc tài liệu.

### Bài 2 — Sửa container bị rò dữ liệu

Cho:

```java
class Report<T> {
    private final List<T> rows;

    Report(List<T> rows) {
        this.rows = rows;
    }

    List<T> rows() {
        return rows;
    }
}
```

**Yêu cầu:** người dùng không được làm thay đổi cấu trúc danh sách báo cáo sau khi khởi tạo.

**Gợi ý đáp án:**

```java
class Report<T> {
    private final List<T> rows;

    Report(java.util.Collection<? extends T> source) {
        this.rows = java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source));
    }

    List<T> rows() {
        return rows;
    }
}
```

Bản sửa bảo vệ **cấu trúc danh sách**; nó vẫn không sao chép sâu từng phần tử. Nếu muốn loại trừ `null`, cần thêm chính sách kiểm tra rõ ràng.

### Bài 3 — Chọn chữ ký đúng cho nguồn và đích

Yêu cầu: phương thức nhận `List<Integer>` làm nguồn, thêm phần tử sang `List<Number>` hoặc `List<Object>` làm đích, không cast.

**Gợi ý:**

```java
static <T> void append(
        Collection<? extends T> source,
        Collection<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

Giải thích vì sao đổi cả hai thành `Collection<T>` gây hạn chế và vì sao `Collection<?>` ở đích không thể ghi `T` tùy ý.

### Bài 4 — Chỉ ra giới hạn của `final`

Cho `ValueBox<List<String>>` chứa một `ArrayList<String>`. Hỏi: trường `final` có ngăn người gọi sửa danh sách không? Nếu không, bạn sẽ thay hợp đồng ra sao?

**Đáp án:** không; `final` ngăn gán lại tham chiếu trường, không khóa trạng thái đối tượng tham chiếu. Có thể chọn lớp chứa tập phần tử có defensive copy, dùng kiểu phần tử bất biến, hoặc kiểm soát rõ API sửa đổi.

### Bài 5 — Đọc và dự đoán kết quả ví dụ hoàn chỉnh

Ở mục 10, tại sao `saved.items()` không chứa `99` nhưng `numeric.items()` chứa `99`? Vì sao `Snapshot<Number> numeric = Snapshot.of(original)` biên dịch được dù `original` là `List<Integer>`?

**Đáp án:** `saved` sao chép danh sách trước khi `99` được thêm; `numeric` sao chép sau đó. Factory nhận `Collection<? extends E>` nên `List<Integer>` có thể cung cấp các phần tử cho `Snapshot<Number>`; compiler suy luận `E = Number` theo kiểu đích.

### Bài 6 — Thử API lỗi

Thử uncomment các dòng sau và giải thích lỗi:

```java
Snapshot<Integer> snap = Snapshot.of(
        java.util.Arrays.asList(1, 2));

// Snapshot<Number> x = snap; // Generic invariance
// snap.items().add(3);      // Biên dịch được, nhưng ném exception khi chạy
// ValueBox<int> y = null;    // Primitive không thể làm type argument
```

**Đáp án:** dòng thứ nhất lỗi compile vì `Snapshot<Integer>` không phải subtype của `Snapshot<Number>`; dòng thứ hai chỉ lỗi runtime vì `List<T>` không mang thuộc tính “unmodifiable” trong hệ thống kiểu; dòng thứ ba lỗi cú pháp kiểu vì type argument phải là kiểu tham chiếu.

---

## Tài liệu tham khảo chính thức

- [Java Language Specification — Java SE 25, §4.4 Type Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): tham số kiểu và bound.
- [Java Language Specification — Java SE 25, §4.5 Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): kiểu tham số hóa, wildcard và quan hệ kiểu.
- [Java Language Specification — Java SE 25, §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): giới hạn runtime của generics.
- [Java Language Specification — Java SE 25, §8.1.2 Generic Classes and Type Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.2): phạm vi tham số kiểu cấp lớp.
- [Java Language Specification — Java SE 25, §8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): static generic factory và tham số kiểu cấp phương thức.
- [Java SE 25 API Documentation — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html) và [`List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): hợp đồng collection/generic.
- [Java SE 25 API Documentation — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): view không cho sửa.
- [Java SE 25 API Documentation — `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): lựa chọn snapshot không cho sửa từ Java 10 và các ràng buộc về null.
- [Java SE 25 API Documentation — `Function<T,R>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html), [`Objects`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html): chuyển đổi dữ liệu và kiểm tra null.
- [Java SE 25 javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): dùng `--release` và `-Xlint` để kiểm tra mã theo JDK mục tiêu.

**Điều cần ghi nhớ:** một lớp generic tốt không chỉ có `<T>`. Nó giữ được quan hệ kiểu từ đầu vào tới đầu ra và diễn đạt rõ **quyền sở hữu, quyền sửa, ràng buộc giá trị và hành vi runtime**. Sử dụng generics của Java 5 cùng Collections API và các bổ sung phù hợp với JDK dự án giúp container an toàn, dễ dùng và dễ bảo trì trong Java hiện đại.
