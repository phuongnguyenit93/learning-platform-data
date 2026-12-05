# Đọc chữ ký generic của lớp cha và giao diện

## 1. Vì sao cần đọc chữ ký generic bằng reflection?

Từ Java 5, **generics** giúp mã nguồn thể hiện các ràng buộc kiểu như `Repository<Customer>` hoặc `Handler<Long>`. Khi viết một framework, thư viện ánh xạ dữ liệu hay bộ kiểm tra kiểu, đôi lúc ta cần tìm hiểu: **một lớp đang khai báo kế thừa lớp cha nào, triển khai giao diện nào, và truyền những đối số kiểu generic gì?**

Ví dụ:

~~~java
interface Repository<T> {
}

class Customer {
}

class BaseRepository<T> implements Repository<T> {
}

class CustomerRepository extends BaseRepository<Customer> {
}
~~~

Nếu chỉ gọi `CustomerRepository.class.getSuperclass()`, kết quả là đối tượng `Class` biểu diễn `BaseRepository`; thông tin `Customer` không nằm trong giá trị trả về đó. Muốn xem biểu thức kế thừa **`BaseRepository<Customer>`**, hãy dùng:

~~~java
java.lang.reflect.Type parent =
    CustomerRepository.class.getGenericSuperclass();
~~~

Đây là chủ đề của bài **“Đọc chữ ký generic của lớp cha và giao diện”**, thuộc chương **Reflection generic** trong module **JAVA_VERSION_JAVA5**. Các API chính (`Type`, `ParameterizedType`, `TypeVariable`, `Class.getGenericSuperclass` và `Class.getGenericInterfaces`) được đưa vào từ Java 5 và vẫn có giá trị trong Java hiện đại.

Mục tiêu sau bài học:

- Phân biệt `getSuperclass()` với `getGenericSuperclass()`, `getInterfaces()` với `getGenericInterfaces()`.
- Phân tích kiểu trả về `Type` thay vì mặc định ép thành `Class<?>`.
- Đọc `raw type` và các `actual type arguments` trong `ParameterizedType`.
- Nhận diện `TypeVariable` khi chữ ký vẫn chứa tham số kiểu như `T`, `E`.
- Hiểu giới hạn khi đi qua nhiều tầng kế thừa và tác động của **type erasure**.
- Viết mã reflection an toàn, dễ bảo trì và chỉ dựa trên các đặc tả API còn áp dụng hiện nay.

## 2. Hai cặp API quan trọng của Class

Lớp `java.lang.Class` cung cấp các API thường dùng khi xem quan hệ kế thừa:

| API | Kiểu trả về | Dữ liệu thu được |
|---|---|---|
| `getSuperclass()` | `Class<?>` hoặc `null` | Lớp cha trực tiếp, không có đối số generic |
| `getGenericSuperclass()` | `Type` hoặc `null` | Chữ ký generic của lớp cha trực tiếp |
| `getInterfaces()` | `Class<?>[]` | Các giao diện trực tiếp, bỏ thông tin đối số generic |
| `getGenericInterfaces()` | `Type[]` | Chữ ký generic của các giao diện trực tiếp |

Ví dụ:

~~~java
interface Identified<K> {
}

class CustomerRepository
        extends BaseRepository<Customer>
        implements Identified<Long> {
}
~~~

Khi phản chiếu trên `CustomerRepository.class`:

~~~java
Class<?> type = CustomerRepository.class;

Class<?> rawParent = type.getSuperclass();
java.lang.reflect.Type genericParent = type.getGenericSuperclass();

Class<?>[] rawInterfaces = type.getInterfaces();
java.lang.reflect.Type[] genericInterfaces = type.getGenericInterfaces();
~~~

Ta có thể đọc kết quả về mặt ý nghĩa như sau:

| Lời gọi | Thông tin về khai báo |
|---|---|
| `getSuperclass()` | `BaseRepository.class` |
| `getGenericSuperclass()` | `BaseRepository<Customer>` |
| `getInterfaces()[0]` | `Identified.class` |
| `getGenericInterfaces()[0]` | `Identified<Long>` |

**“Generic” không đồng nghĩa với “lớp có thể tạo instance”.** `Type` là giao diện mô tả kiểu được khai báo. Giá trị của nó có thể là `Class`, `ParameterizedType` và những loại biểu diễn kiểu khác. Vì vậy, phải kiểm tra kiểu thực của `Type` trước khi truy cập các thuộc tính đặc thù.

### Mỗi API chỉ đọc quan hệ trực tiếp

`CustomerRepository.class.getGenericInterfaces()` chỉ trả về `Identified<Long>` được khai báo trực tiếp. Nó **không tự liệt kê** `Repository<Customer>` mà `CustomerRepository` thừa hưởng gián tiếp thông qua `BaseRepository`.

Tương tự, `getGenericSuperclass()` chỉ đọc **một lớp cha trực tiếp**, không tự trả về cả cây kế thừa. Muốn duyệt lên nhiều tầng, ta phải chủ động lần theo các lớp và giao diện.

## 3. Những biểu diễn Type có thể gặp

`java.lang.reflect.Type` là điểm chung của nhiều cách biểu diễn kiểu tại runtime:

| Dạng `Type` | Ý nghĩa | Ví dụ |
|---|---|---|
| `Class<?>` | Kiểu thông thường không cần giữ đối số generic ở vị trí đang xét | `String`, `Object`, `Runnable` |
| `ParameterizedType` | Một kiểu có đối số generic được khai báo | `BaseRepository<Customer>`, `Repository<T>` |
| `TypeVariable<?>` | Một biến kiểu được khai báo bởi lớp, interface hoặc phương thức | `T`, `E` |
| `WildcardType` | Một đối số kiểu wildcard | `? extends Number`, `? super Integer` |
| `GenericArrayType` | Kiểu mảng có thành phần generic chưa reifiable | `List<String>[]`, `T[]` |

Khi đọc **lớp cha hoặc giao diện trực tiếp** của một khai báo Java hợp lệ, thường gặp nhất là `Class<?>` hoặc `ParameterizedType`. Tuy nhiên, các đối số **bên trong** một `ParameterizedType` có thể tiếp tục là `TypeVariable`, `WildcardType`, `GenericArrayType` hoặc `ParameterizedType` lồng nhau.

Ví dụ:

~~~java
class Holder<T> {
}

class PlainHolder extends Holder<String> {
}

class NestedHolder extends Holder<java.util.List<String>> {
}
~~~

Cả hai lời gọi:

~~~java
java.lang.reflect.Type a =
    PlainHolder.class.getGenericSuperclass();

java.lang.reflect.Type b =
    NestedHolder.class.getGenericSuperclass();
~~~

đều trả về đối tượng triển khai `ParameterizedType`. Nhưng đối số kiểu của `a` là `String.class`, còn đối số kiểu của `b` lại là một `ParameterizedType` biểu diễn `List<String>`.

Vì vậy, **không ép mọi đối số generic về `Class<?>`**. Kiểm tra `instanceof` trước khi ép kiểu là yêu cầu quan trọng nhất khi làm việc với reflection generic.

## 4. Đọc lớp cha generic bằng getGenericSuperclass()

Giả sử có hệ thống lưu dữ liệu:

~~~java
interface Repository<T> {
}

class BaseRepository<T> implements Repository<T> {
}

class Customer {
}

class CustomerRepository extends BaseRepository<Customer> {
}
~~~

Để lấy chữ ký của lớp cha:

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

Type parent = CustomerRepository.class.getGenericSuperclass();

if (parent instanceof ParameterizedType) {
    ParameterizedType parameterized = (ParameterizedType) parent;

    Type raw = parameterized.getRawType();
    Type[] arguments = parameterized.getActualTypeArguments();

    System.out.println(raw == BaseRepository.class); // true
    System.out.println(arguments.length);             // 1
    System.out.println(arguments[0] == Customer.class); // true
}
~~~

Trong đoạn này:

- `getRawType()` lấy kiểu nền `BaseRepository` của biểu thức `BaseRepository<Customer>`.
- `getActualTypeArguments()` lấy danh sách đối số kiểu ở vị trí kế thừa. Ở đây chỉ có `Customer`.
- `Customer.class` là một `Class<?>`, tức `Type` cụ thể ở vị trí này.

Sơ đồ:

~~~mermaid
flowchart TD
    A["CustomerRepository"] -->|getGenericSuperclass| B["BaseRepository<Customer>"]
    B -->|getRawType| C["BaseRepository.class"]
    B -->|getActualTypeArguments| D["Customer.class"]
~~~

### Khi kết quả không phải ParameterizedType

Nếu lớp cha được khai báo không dùng đối số generic:

~~~java
class Parent {
}

class Child extends Parent {
}
~~~

thì:

~~~java
Type parent = Child.class.getGenericSuperclass();

System.out.println(parent instanceof Class<?>); // true
System.out.println(parent == Parent.class);      // true
~~~

Đừng viết:

~~~java
// Không an toàn với mọi lớp:
// ParameterizedType p =
//     (ParameterizedType) Child.class.getGenericSuperclass();
~~~

Phép ép kiểu trên sẽ ném `ClassCastException` vì `Parent` là `Class<?>` trong trường hợp này.

### Trường hợp không có lớp cha

~~~java
Type objectParent = Object.class.getGenericSuperclass();
System.out.println(objectParent == null); // true
~~~

`getGenericSuperclass()` cũng trả về `null` với đối tượng `Class` biểu diễn giao diện, kiểu nguyên thủy và `void`. Trước khi xử lý kết quả, luôn xét khả năng `null`.

## 5. Đọc giao diện generic bằng getGenericInterfaces()

Một lớp có thể triển khai nhiều giao diện, mỗi giao diện mang các đối số generic riêng:

~~~java
interface Repository<T> {
}

interface Identified<K> {
}

class Customer {
}

class CustomerRepository
        implements Repository<Customer>, Identified<Long> {
}
~~~

Đọc các giao diện trực tiếp:

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

Type[] interfaces =
    CustomerRepository.class.getGenericInterfaces();

for (Type item : interfaces) {
    if (item instanceof ParameterizedType) {
        ParameterizedType parameterized = (ParameterizedType) item;
        System.out.println(parameterized.getRawType());

        for (Type argument : parameterized.getActualTypeArguments()) {
            System.out.println("  Kiểu tham số: " + argument);
        }
    }
}
~~~

Ta thu được mô tả tương ứng với `Repository<Customer>` và `Identified<Long>`. Hàm `getGenericInterfaces()` trả về một **mảng `Type[]`**; mỗi phần tử mô tả một giao diện trực tiếp theo khai báo nguồn/class file.

Nếu lớp không khai báo `implements` hoặc giao diện không khai báo `extends` giao diện khác, mảng có thể **rỗng**:

~~~java
System.out.println(
    Object.class.getGenericInterfaces().length
); // 0
~~~

### Giao diện kế thừa giao diện khác

Không chỉ lớp, bản thân một `interface` cũng có thể có chữ ký generic của những **giao diện cha**:

~~~java
interface Repository<T> {
}

interface ReadOnlyRepository<E> extends Repository<E> {
}

class Customer {
}

class CustomerReadOnly implements ReadOnlyRepository<Customer> {
}
~~~

Phân tích:

~~~java
Type[] direct = CustomerReadOnly.class.getGenericInterfaces();
// direct[0] biểu diễn ReadOnlyRepository<Customer>

Type[] parentOfInterface =
    ReadOnlyRepository.class.getGenericInterfaces();
// parentOfInterface[0] biểu diễn Repository<E>
~~~

`Repository<E>` trong lần đọc thứ hai vẫn có biến kiểu `E`, **chưa tự biến thành `Repository<Customer>`**. Đây là điểm then chốt khi đọc generic qua nhiều cấp.

### Không áp dụng getGenericSuperclass cho interface để tìm giao diện cha

~~~java
Type superclass =
    ReadOnlyRepository.class.getGenericSuperclass();

System.out.println(superclass == null); // true
~~~

Với interface, quan hệ `extends` các interface khác được phản ánh bằng `getGenericInterfaces()`. Nó không phải “lớp cha” cho `getGenericSuperclass()`.

## 6. ParameterizedType: bóc tách biểu thức generic

`java.lang.reflect.ParameterizedType` cung cấp ba thao tác chính:

| Phương thức | Mục đích | Ví dụ trong `Outer.Inner<String>` |
|---|---|---|
| `getRawType()` | Kiểu gốc đã bỏ đối số kiểu | Kiểu `Inner` |
| `getActualTypeArguments()` | Các đối số kiểu được sử dụng | `String` |
| `getOwnerType()` | Kiểu chứa của một kiểu thành viên, nếu có | `Outer` |

Ví dụ dễ quan sát:

~~~java
class Pair<A, B> {
}

class StringIntegerPair extends Pair<String, Integer> {
}
~~~

~~~java
ParameterizedType type = (ParameterizedType)
    StringIntegerPair.class.getGenericSuperclass();

Type raw = type.getRawType();
Type[] actual = type.getActualTypeArguments();

System.out.println(raw == Pair.class);     // true
System.out.println(actual.length);          // 2
System.out.println(actual[0] == String.class);  // true
System.out.println(actual[1] == Integer.class); // true
~~~

Mảng `actual` giữ **thứ tự khai báo tham số kiểu** của `Pair<A, B>`: `A` nhận `String`, `B` nhận `Integer`.

Khi đọc kiểu thành viên (nested/inner class), `getOwnerType()` có thể cần thiết để hiểu quan hệ với kiểu bao ngoài. Với lớp kế thừa thông thường, mục tiêu đầu tiên thường là `getRawType()` và `getActualTypeArguments()`. Không nên cho rằng `getOwnerType()` luôn bằng `null` hoặc luôn là một `Class<?>`.

### Đừng lẫn Type với kiểu của một đối tượng đang chạy

`ParameterizedType` mô tả **chữ ký đã khai báo**. Nó không có nghĩa là Java lưu trực tiếp tham số kiểu của mọi instance.

~~~java
java.util.List<String> a =
    new java.util.ArrayList<String>();

java.util.List<Integer> b =
    new java.util.ArrayList<Integer>();

System.out.println(a.getClass() == b.getClass()); // true
~~~

Cả hai đối tượng có cùng lớp runtime `ArrayList`. Từ `a.getClass()` đơn thuần, ta không thể suy ra rằng biến tham chiếu tại vị trí gọi được khai báo là `List<String>`. Đây là hệ quả của **type erasure**.

## 7. TypeVariable: khi chữ ký còn chứa T, E, K

Xét:

~~~java
interface Store<V> {
}

class GenericStore<T> implements Store<T> {
}
~~~

Lời gọi:

~~~java
Type[] interfaces = GenericStore.class.getGenericInterfaces();
ParameterizedType storeInterface =
    (ParameterizedType) interfaces[0];

Type argument = storeInterface.getActualTypeArguments()[0];
~~~

Giá trị `argument` không phải `Class<String>` hoặc `Class<Object>`; nó là một `TypeVariable` biểu diễn `T` được khai báo trên `GenericStore`.

~~~java
import java.lang.reflect.TypeVariable;

if (argument instanceof TypeVariable<?>) {
    TypeVariable<?> variable = (TypeVariable<?>) argument;

    System.out.println(variable.getName()); // T
    System.out.println(
        variable.getGenericDeclaration() == GenericStore.class
    ); // true
}
~~~

`getGenericDeclaration()` cho biết **nơi khai báo** biến kiểu: có thể là lớp, interface, constructor hoặc phương thức generic, tùy ngữ cảnh. Đây là thông tin cần thiết nếu nhiều tầng có cùng tên `T` nhưng là **hai biến kiểu khác nhau**.

### Đọc bounds của TypeVariable

~~~java
class BoundedStore<T extends Number & Comparable<T>> {
}
~~~

~~~java
TypeVariable<?> variable =
    BoundedStore.class.getTypeParameters()[0];

System.out.println(variable.getName()); // T

for (Type bound : variable.getBounds()) {
    System.out.println(bound);
}
~~~

Hai giới hạn trên tương ứng `Number` và `Comparable<T>`. Bound `Comparable<T>` là `ParameterizedType`, còn `Number` là `Class<?>`.

**Phân biệt hai API:** `Class.getTypeParameters()` đọc **các biến kiểu do chính kiểu này khai báo**; `ParameterizedType.getActualTypeArguments()` đọc **đối số kiểu trong một biểu thức sử dụng generic cụ thể**. Hai tập thông tin này có mối quan hệ nhưng không đồng nghĩa.

## 8. Nhiều cấp kế thừa: reflection không tự thế mọi biến kiểu

Đây là tình huống quan trọng nhất đối với framework dùng generic reflection.

~~~java
import java.util.List;

interface Store<T> {
}

class BaseStore<E> implements Store<List<E>> {
}

class StringStore extends BaseStore<String> {
}
~~~

Nhìn từ logic khai báo, `StringStore` có liên hệ gián tiếp với `Store<List<String>>`. Tuy nhiên các lần gọi reflection riêng lẻ trả về:

~~~java
Type parent = StringStore.class.getGenericSuperclass();
// BaseStore<String>

Type[] directInterfaces = BaseStore.class.getGenericInterfaces();
// Store<List<E>>
~~~

Chữ ký `Store<List<E>>` trên `BaseStore.class` **vẫn giữ biến `E`**. Reflection không tự diễn giải hai lời gọi thành một `Store<List<String>>` hoàn chỉnh.

Muốn suy ra tham số cuối cùng, cần:

1. Đọc `StringStore extends BaseStore<String>` và lập ánh xạ `E -> String`.
2. Đọc `BaseStore implements Store<List<E>>`.
3. Thay `E` trong `List<E>` bằng `String`.
4. Thu được biểu thức suy luận `Store<List<String>>`.

Ví dụ kiểm tra ánh xạ ở một tầng:

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.util.List;

class GenericBase<E> implements Store<List<E>> {
}

class TextStore extends GenericBase<String> {
}

// Đặt các dòng sau trong một phương thức:
ParameterizedType directParent = (ParameterizedType)
    TextStore.class.getGenericSuperclass();

Type[] concreteArguments = directParent.getActualTypeArguments();
// concreteArguments[0] là String.class

Class<?> parentClass = (Class<?>) directParent.getRawType();
TypeVariable<?>[] parameters = parentClass.getTypeParameters();
// parameters[0] là E của GenericBase

System.out.println(parameters[0].getName());    // E
System.out.println(concreteArguments[0] == String.class); // true

ParameterizedType declaredInterface = (ParameterizedType)
    GenericBase.class.getGenericInterfaces()[0];
// Store<List<E>>

ParameterizedType listArgument = (ParameterizedType)
    declaredInterface.getActualTypeArguments()[0];
// List<E>

Type variableInList = listArgument.getActualTypeArguments()[0];
// Là TypeVariable E, chưa phải String.class

System.out.println(
    variableInList.equals(parameters[0])
); // true
~~~

Đoạn mã cho thấy **chữ ký giữ được biến kiểu và nguồn khai báo**, nhưng muốn kết quả cuối cùng phải tự thực hiện phép thế. Trong ví dụ này chỉ cần ánh xạ `E -> String`. Với nhiều cấp và nhiều biến kiểu, cần duy trì ánh xạ cho từng tầng.

~~~mermaid
flowchart TD
    A["TextStore"] -->|"extends"| B["GenericBase<String>"]
    B -->|"khai báo implements"| C["Store<List<E>>"]
    B -->|"ánh xạ E → String"| D["E = String"]
    C --> E["Thế kiểu trong List<E>"]
    D --> E
    E --> F["Store<List<String>> (kết quả suy luận)"]
~~~

**Giới hạn:** phần lớn API reflection chuẩn mô tả chữ ký từng tầng; Java SE không cung cấp một phương thức duy nhất `resolveAllGenericSupertypes()` để trả về mọi quan hệ generic đã thế biến kiểu. Framework có thể tự xây thuật toán hoặc dùng công cụ xử lý kiểu phù hợp với hệ sinh thái của mình.

## 9. Type erasure: những gì đọc được và không đọc được

Generics Java thường được thực thi bằng **xóa kiểu** (*type erasure*). Có hai điều cần phân biệt:

**Chữ ký khai báo** có thể còn lưu trong metadata của class file, nên reflection trả về những kiểu như `BaseStore<String>`, `Store<List<E>>`.

**Đối tượng runtime** không mang một `Class` riêng cho từng đối số generic, nên gọi `obj.getClass()` thường không cho biết biến nguồn là `List<String>` hay `List<Integer>`.

| Câu hỏi | Câu trả lời |
|---|---|
| `Child extends Parent<String>` có đọc được `String` không? | Có, qua `Child.class.getGenericSuperclass()` nếu chữ ký generic còn hợp lệ |
| `Impl implements Interface<Long>` có đọc được `Long` không? | Có, qua `Impl.class.getGenericInterfaces()` |
| `Base<T> implements Interface<T>` có trả về `T` không? | Có, dưới dạng `TypeVariable` |
| Có thể suy ra kiểu thực của mọi `new ArrayList<T>()` từ `getClass()` không? | Không |
| `getGenericInterfaces()` có tự liệt kê toàn bộ giao diện gián tiếp không? | Không |
| Phản chiếu một lớp kế thừa qua nhiều tầng có tự thay tất cả biến kiểu không? | Không |

Thông tin chữ ký generic phụ thuộc metadata được trình biên dịch ghi trong class file (đặc biệt là thuộc tính `Signature`). Nếu class file bị biến đổi hoặc mất metadata này, khả năng quan sát bằng reflection có thể bị hạn chế. Không nên xem reflection như cách khôi phục mọi tham số generic từ một đối tượng không lưu dấu vết khai báo cần thiết.

### Vì sao không dùng Class cast để “lấy lại” generic?

Đoạn mã sau làm mất thông tin đối số kiểu ở cách nhìn của API:

~~~java
Class<?> raw = TextStore.class.getSuperclass();
// GenericBase.class
~~~

Ép `Class<?>` thành một kiểu generic ở mã nguồn **không làm xuất hiện** tham số `String` trong đối tượng `Class`. Muốn xem `GenericBase<String>`, phải dùng chữ ký qua `getGenericSuperclass()` trên `TextStore.class`.

## 10. WildcardType và GenericArrayType trong đối số lồng nhau

Đối số generic không chỉ có thể là `Class<?>` hoặc `TypeVariable`. Khi chữ ký lớp cha chứa wildcard hay kiểu mảng generic, cần xử lý sâu hơn.

~~~java
import java.util.List;

class TypeBox<T> {
}

class NumberListBox extends TypeBox<List<? extends Number>> {
}

class StringListArrayBox extends TypeBox<List<String>[]> {
}
~~~

### WildcardType

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.WildcardType;

ParameterizedType box = (ParameterizedType)
    NumberListBox.class.getGenericSuperclass();

// Đối số thứ nhất của TypeBox là List<? extends Number>.
Type nested = box.getActualTypeArguments()[0];
ParameterizedType list = (ParameterizedType) nested;

// Đối số thứ nhất của List là ? extends Number.
Type argument = list.getActualTypeArguments()[0];

if (argument instanceof WildcardType) {
    WildcardType wildcard = (WildcardType) argument;

    Type[] uppers = wildcard.getUpperBounds();
    Type[] lowers = wildcard.getLowerBounds();

    System.out.println(uppers[0] == Number.class); // true
    System.out.println(lowers.length);              // 0
}
~~~

`WildcardType.getUpperBounds()` và `getLowerBounds()` giúp kiểm tra ràng buộc. Nếu biểu thức là `? super Integer`, sẽ có cận dưới tương ứng. Không nên coi ký hiệu `?` là tên của một class.

### GenericArrayType

~~~java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

ParameterizedType box = (ParameterizedType)
    StringListArrayBox.class.getGenericSuperclass();

Type arrayArgument = box.getActualTypeArguments()[0];

if (arrayArgument instanceof GenericArrayType) {
    GenericArrayType genericArray = (GenericArrayType) arrayArgument;

    Type component = genericArray.getGenericComponentType();
    System.out.println(component instanceof ParameterizedType); // true
}
~~~

`List<String>[]` là kiểu mảng mà thành phần `List<String>` không phải kiểu reifiable, nên reflection mô tả nó bằng `GenericArrayType`. Ngược lại, `String[]` thông thường có thể được biểu diễn bằng `Class<?>` đại diện cho kiểu mảng.

**Kết luận kỹ thuật:** đọc `getActualTypeArguments()` mới là bước đầu. Khi cần giải mã đầy đủ một chữ ký generic, phải xử lý đệ quy từng dạng `Type`.

## 11. Ví dụ hoàn chỉnh: đọc lớp cha và giao diện bằng Java 5

Ví dụ dưới đây có thể lưu thành **`GenericSignatureDemo.java`**. Nó cho thấy cả lớp cha được tham số hóa, giao diện được tham số hóa và biến kiểu từ giao diện kế thừa.

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

public class GenericSignatureDemo {

    interface Repository<T> {
    }

    interface Identified<K> {
    }

    static class Customer {
    }

    static class BaseRepository<E> implements Repository<E> {
    }

    static class CustomerRepository
            extends BaseRepository<Customer>
            implements Identified<Long> {
    }

    private static void printDirectType(String label, Type type) {
        System.out.println(label + ": " + type);

        if (type instanceof ParameterizedType) {
            ParameterizedType parameterized =
                (ParameterizedType) type;

            System.out.println("  Kiểu gốc: " +
                parameterized.getRawType());

            Type[] arguments =
                parameterized.getActualTypeArguments();

            for (int i = 0; i < arguments.length; i++) {
                Type argument = arguments[i];

                if (argument instanceof Class<?>) {
                    System.out.println(
                        "  Đối số " + i + " là Class: " +
                        ((Class<?>) argument).getSimpleName()
                    );
                } else if (argument instanceof TypeVariable<?>) {
                    System.out.println(
                        "  Đối số " + i + " là TypeVariable: " +
                        ((TypeVariable<?>) argument).getName()
                    );
                } else {
                    System.out.println(
                        "  Đối số " + i + " là Type: " + argument
                    );
                }
            }
        } else if (type instanceof Class<?>) {
            System.out.println(
                "  Kiểu thông thường: " +
                ((Class<?>) type).getSimpleName()
            );
        }
    }

    public static void main(String[] args) {
        Class<?> target = CustomerRepository.class;

        // 1. Đọc lớp cha trực tiếp.
        Type superclass = target.getGenericSuperclass();
        if (superclass != null) {
            printDirectType("Superclass", superclass);
        }

        // 2. Đọc những giao diện được khai báo trực tiếp.
        Type[] interfaces = target.getGenericInterfaces();
        for (int i = 0; i < interfaces.length; i++) {
            printDirectType("Interface " + i, interfaces[i]);
        }

        // 3. Đọc giao diện mà BaseRepository khai báo.
        Type[] baseInterfaces =
            BaseRepository.class.getGenericInterfaces();

        for (Type type : baseInterfaces) {
            printDirectType("Base interface", type);
        }

        // 4. Kiểm tra TypeVariable E đến từ đâu.
        ParameterizedType repo = (ParameterizedType)
            baseInterfaces[0];

        Type argument = repo.getActualTypeArguments()[0];
        if (argument instanceof TypeVariable<?>) {
            TypeVariable<?> variable = (TypeVariable<?>) argument;

            System.out.println(
                variable.getGenericDeclaration() ==
                BaseRepository.class
            ); // true
        }
    }
}
~~~

Các dòng quan trọng trong kết quả có nội dung tương ứng:

~~~text
Superclass: ...BaseRepository<...Customer>
  Kiểu gốc: class ...BaseRepository
  Đối số 0 là Class: Customer
Interface 0: ...Identified<java.lang.Long>
  Kiểu gốc: interface ...Identified
  Đối số 0 là Class: Long
Base interface: ...Repository<E>
  Kiểu gốc: interface ...Repository
  Đối số 0 là TypeVariable: E
true
~~~

Dấu `...` đại diện cho phần tên lớp đầy đủ, có thể khác nhau tùy tên package và tên lớp bao ngoài lúc biên dịch. Bài toán không phụ thuộc cách `Type.toString()` hiển thị tên; điều cần kiểm chứng là **loại `Type`, kiểu gốc, đối số kiểu và nơi khai báo `TypeVariable`**.

**Điểm nổi bật:** đối số `E` trong `Repository<E>` không tự chuyển thành `Customer` khi đọc chữ ký trên `BaseRepository.class`. Mối liên hệ `E -> Customer` được nhìn thấy ở `CustomerRepository extends BaseRepository<Customer>` và phải được xử lý trong logic phân giải nhiều cấp nếu ứng dụng thực sự cần.

## 12. Những lỗi phổ biến khi đọc chữ ký generic

### 12.1. Ép thẳng về ParameterizedType

~~~java
class PlainParent {
}

class PlainChild extends PlainParent {
}

// Sai: getGenericSuperclass() trả về Class<PlainParent>.
// ParameterizedType type = (ParameterizedType)
//     PlainChild.class.getGenericSuperclass();
~~~

**Cách xử lý:** kiểm tra `instanceof ParameterizedType` trước khi ép, và có nhánh dành cho `Class<?>` hoặc `null`.

### 12.2. Cho rằng đối số kiểu nào cũng là Class

~~~java
class GenericBase<T> implements Repository<T> {
}

// Đối số trong Repository<T> là TypeVariable, không phải Class.
// Class<?> argument = (Class<?>)
//     ((ParameterizedType) GenericBase.class
//         .getGenericInterfaces()[0])
//             .getActualTypeArguments()[0];
~~~

**Cách xử lý:** giữ đối số dưới kiểu `Type` và phân nhánh theo dạng thực tế. Đặc biệt, đối số có thể lồng nhiều tầng `ParameterizedType`.

### 12.3. Dùng getInterfaces() và mong thấy đối số generic

~~~java
Class<?>[] interfaces =
    CustomerRepository.class.getInterfaces();
~~~

Mảng này chứa `Class<?>` của những giao diện trực tiếp, không chứa `Identified<Long>` dưới dạng có thể đọc đối số.

**Cách xử lý:** dùng `getGenericInterfaces()` khi cần cấu trúc generic.

### 12.4. Mong getGenericInterfaces() trả về toàn bộ giao diện kế thừa

~~~java
// CustomerRepository:
// extends BaseRepository<Customer>
// implements Identified<Long>

// Chỉ trả về giao diện trực tiếp Identified<Long>:
Type[] direct = CustomerRepository.class.getGenericInterfaces();
~~~

**Cách xử lý:** duyệt quan hệ lớp cha và giao diện, xây ánh xạ biến kiểu nếu cần biểu diễn generic sau khi thế tham số.

### 12.5. Nhầm chữ ký khai báo với kiểu phần tử thực tế của object

~~~java
java.util.List<String> names =
    new java.util.ArrayList<String>();

Class<?> type = names.getClass();
// type mô tả ArrayList, không mô tả riêng List<String>.
~~~

**Cách xử lý:** phân biệt metadata của *declaration* với đối số generic xuất hiện ở *use site*. Nếu API thật sự cần `String.class` tại runtime, hãy truyền một đối tượng `Class<String>` hoặc một mô tả `Type` thích hợp theo hợp đồng, thay vì đoán từ `getClass()` của danh sách.

### 12.6. Dựa vào chuỗi Type.toString() để phân giải kiểu

~~~java
Type parent = CustomerRepository.class.getGenericSuperclass();
String description = parent.toString();
~~~

`description` hữu ích cho log nhưng không nên được parse để ra quyết định kiểu. Hãy truy cập bằng API `ParameterizedType`, `Class<?>` và `TypeVariable`. Tên kiểu lồng hoặc dạng biểu diễn chuỗi có thể thay đổi giữa các môi trường và cách biên dịch.

## 13. Thiết kế helper đọc generic an toàn

Một helper thực dụng có thể tập trung vào tình huống thường gặp: “đọc đối số kiểu số 0 của **lớp cha trực tiếp**, khi nó là một lớp cụ thể”.

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

class GenericIntrospection {

    public static Class<?> firstConcreteSuperclassArgument(
            Class<?> child) {

        if (child == null) {
            throw new IllegalArgumentException("child không được null");
        }

        Type parent = child.getGenericSuperclass();
        if (!(parent instanceof ParameterizedType)) {
            return null;
        }

        Type[] args =
            ((ParameterizedType) parent).getActualTypeArguments();

        if (args.length == 0 || !(args[0] instanceof Class<?>)) {
            return null;
        }

        return (Class<?>) args[0];
    }
}
~~~

Sử dụng:

~~~java
Class<?> type =
    GenericIntrospection.firstConcreteSuperclassArgument(
        CustomerRepository.class
    );

System.out.println(type == Customer.class); // true
~~~

Giới hạn của helper được ghi rõ:

- Chỉ đọc **lớp cha trực tiếp**; không truy vết các lớp cha gián tiếp.
- Chỉ nhận đối số dạng `Class<?>`; trả về `null` khi gặp `TypeVariable`, `ParameterizedType` lồng hoặc `GenericArrayType`.
- `null` nghĩa là “không thể trả về một `Class<?>` từ trường hợp này”, **không nhất thiết** nghĩa là lớp không có thông tin generic.
- Không cố suy ra đối số từ `getClass()` của một instance generic.

Nhờ giới hạn cụ thể, helper không trả về một kết quả sai trong những tình huống mà API chưa hỗ trợ. Nếu cần kết quả đầy đủ như `List<String>`, hãy giữ kiểu trả về là `Type` hoặc xây một bộ phân giải có thuật toán thay thế biến kiểu.

## 14. Những vấn đề thực tế khi viết framework

Các hệ thống như mapper hoặc registry có thể đọc generic signature để giảm cấu hình thủ công. Tuy nhiên, mã triển khai cần làm rõ phạm vi:

**Thứ nhất, có thể có nhiều con đường kế thừa.** Một lớp chỉ có một superclass trực tiếp, nhưng có thể triển khai nhiều giao diện và tiếp nhận các giao diện khác qua những lớp/giao diện cha. Bộ phân giải tổng quát phải duyệt cả hai loại cạnh của cây kiểu và tránh xử lý lặp không cần thiết.

**Thứ hai, tham số kiểu có thể vẫn chưa cụ thể.** `Class<? extends Repository<T>>` hoặc một subclass generic có thể để lại `TypeVariable` sau khi duyệt một số tầng. Không nên tự động chọn `Object.class` như thể đó luôn là đối số ban đầu.

**Thứ ba, phải phân biệt kiểu gốc với kiểu đối số.** `List<Customer>` có kiểu gốc là `List.class` nhưng mang đối số `Customer.class`. Bỏ đối số có thể làm hệ thống chọn sai serializer, mapper hoặc validator.

**Thứ tư, metadata có thể không đầy đủ hoặc không hợp lệ.** Reflection generic có thể báo lỗi như `TypeNotPresentException`, `MalformedParameterizedTypeException` hoặc `GenericSignatureFormatError` nếu chữ ký lớp tham chiếu đến kiểu thiếu hoặc cấu trúc chữ ký không hợp lệ. Những hệ thống đọc mã biên dịch từ bên ngoài nên có chính sách báo lỗi rõ ràng.

**Thứ năm, kết quả reflection mô tả cấu trúc kiểu, không kiểm tra logic ứng dụng.** Việc tìm thấy `Repository<Customer>` không đồng nghĩa mọi đối tượng được đưa vào repository đều đã được kiểm chứng đúng dữ liệu nghiệp vụ. Phần validate và an toàn kiểu ở biên hệ thống vẫn cần được thiết kế riêng.

Đối với mã học tập và tiện ích nhỏ, thường chỉ cần `getGenericSuperclass()` hoặc `getGenericInterfaces()` cùng một vài kiểm tra `instanceof`. Chỉ viết bộ phân giải đa cấp khi thật sự có yêu cầu xử lý type variable qua kế thừa phức tạp.

## 15. Bài tập tự kiểm tra

### Bài 1 — Lớp cha với hai đối số generic

Cho:

~~~java
class Pair<K, V> {
}

class CodePair extends Pair<String, Integer> {
}
~~~

Hỏi: `CodePair.class.getGenericSuperclass()` thuộc kiểu phản chiếu nào? `getRawType()` và `getActualTypeArguments()` có giá trị gì?

**Đáp án:** kết quả thuộc `ParameterizedType`; kiểu gốc là `Pair.class`; có hai đối số theo thứ tự `String.class`, `Integer.class`.

### Bài 2 — Giao diện trực tiếp và giao diện gián tiếp

Cho:

~~~java
interface Service<T> {
}

interface AsyncService<T> extends Service<T> {
}

class MailService implements AsyncService<String> {
}
~~~

Dự đoán:

1. `MailService.class.getGenericInterfaces()[0]` mô tả biểu thức nào?
2. `AsyncService.class.getGenericInterfaces()[0]` mô tả biểu thức nào?
3. Có lần gọi đơn lẻ nào trong hai lời gọi trên tự trả về `Service<String>` không?

**Đáp án:** lần lượt là `AsyncService<String>`, `Service<T>`, và **không**. Muốn suy ra `Service<String>` phải dùng ánh xạ biến kiểu `T -> String` từ các chữ ký kế thừa.

### Bài 3 — Khi nào không thể ép sang ParameterizedType?

~~~java
class PlainParent {
}

class PlainChild extends PlainParent {
}
~~~

`PlainChild.class.getGenericSuperclass()` có phải `ParameterizedType` không?

**Đáp án:** không. Nó là một `Class<?>` đại diện `PlainParent`. Cần kiểm tra `instanceof` trước khi ép.

### Bài 4 — TypeVariable qua giao diện

~~~java
interface Store<T> {
}

class GenericStore<E> implements Store<E> {
}
~~~

Phần tử đầu tiên của `((ParameterizedType) GenericStore.class.getGenericInterfaces()[0]).getActualTypeArguments()` là `Class<?>` hay `TypeVariable<?>`? Nó được khai báo ở đâu?

**Đáp án:** đó là `TypeVariable<?>` tên `E`, được khai báo bởi `GenericStore`. Có thể kiểm tra bằng `getName()` và `getGenericDeclaration()`.

### Bài 5 — Phân biệt chữ ký generic với instance runtime

~~~java
java.util.List<String> s =
    new java.util.ArrayList<String>();

java.util.List<Integer> n =
    new java.util.ArrayList<Integer>();
~~~

Kết quả `s.getClass() == n.getClass()` là gì? Có thể lấy lại `String.class` từ `s.getClass()` chỉ nhờ kiểu generic trong biến `s` hay không?

**Đáp án:** biểu thức so sánh là `true`; không thể suy ra `String` từ chính `getClass()` vì generic bị erasure ở runtime đối với instance này.

### Bài 6 — Nhận diện kiểu generic lồng nhau

~~~java
class Box<T> {
}

class TextListBox extends Box<java.util.List<String>> {
}
~~~

Hỏi: đối số đầu tiên của `Box<...>` có trực tiếp là `Class<java.util.List>` không?

**Đáp án:** không. Đối số ấy là `ParameterizedType` biểu diễn `List<String>`; muốn biết kiểu gốc `List` phải gọi `getRawType()` trên đối số đó. Trong đối số của `List` mới có `String.class`.

### Bài 7 — Thiết kế hàm đọc kiểu

Yêu cầu viết hàm kiểm tra xem một lớp có **trực tiếp triển khai giao diện** `Repository<Customer>` hay không, chỉ cho kết quả `true` khi `getRawType() == Repository.class` và đối số đầu tiên đúng bằng `Customer.class`. Giả sử `Repository<T>` là interface đã khai báo trong các ví dụ trước.

**Gợi ý lời giải:**

~~~java
static boolean directlyImplementsCustomerRepository(Class<?> type) {
    for (java.lang.reflect.Type direct : type.getGenericInterfaces()) {
        if (!(direct instanceof java.lang.reflect.ParameterizedType)) {
            continue;
        }

        java.lang.reflect.ParameterizedType p =
            (java.lang.reflect.ParameterizedType) direct;

        if (p.getRawType() == Repository.class) {
            java.lang.reflect.Type[] args = p.getActualTypeArguments();
            if (args.length == 1 && args[0] == Customer.class) {
                return true;
            }
        }
    }
    return false;
}
~~~

Hàm chỉ kiểm tra **giao diện được khai báo trực tiếp**; nó không phát hiện `Repository<Customer>` thông qua một superclass hoặc một giao diện cha trung gian. Muốn xử lý cả các quan hệ gián tiếp, cần duyệt cây kiểu và thay các biến kiểu theo từng tầng. Đây là ví dụ về việc chọn đúng `getGenericInterfaces()` cho quan hệ `implements`.

## 16. Ghi nhớ

Để đọc **lớp cha generic**, dùng `Class.getGenericSuperclass()`. Để đọc **các giao diện generic trực tiếp**, dùng `Class.getGenericInterfaces()`. Kết quả có kiểu `Type` hoặc `Type[]`; `ParameterizedType` cho phép phân tích **kiểu gốc** bằng `getRawType()` và **các đối số kiểu** bằng `getActualTypeArguments()`. Khi đối số vẫn là `T` hoặc `E`, xử lý nó dưới dạng `TypeVariable` và tìm nơi khai báo bằng `getGenericDeclaration()`.

Reflection generic mô tả chữ ký lưu trong metadata lớp, không làm type erasure biến mất và không tự thay thế tham số kiểu qua mọi cấp kế thừa. Với Java hiện đại, hãy đọc đúng **một tầng khai báo** bằng API chuẩn khi đủ nhu cầu; khi phải theo dõi nhiều tầng, thiết kế thuật toán duyệt lớp/giao diện và ánh xạ biến kiểu rõ ràng, đồng thời giữ nguyên các trường hợp chưa phân giải được.
