# TypeVariable và danh sách giới hạn

## 1. Bài toán: nhìn thấy gì của generic khi chạy Java?

Trong Java, khai báo generic như `class Repository<T extends Number>` cho trình biên dịch biết rằng các giá trị kiểu `T` phải thuộc một miền kiểu nhất định. Khi ứng dụng cần đọc cấu trúc khai báo này để sinh schema, kiểm tra plugin, lập tài liệu API hoặc phân tích kiểu dữ liệu, Reflection cung cấp đối tượng **`TypeVariable`** mô tả tham số kiểu `T` và các **giới hạn trên (*upper bounds*)** của nó.

Ví dụ:

~~~java
import java.io.Serializable;

class NumericStore<T extends Number & Comparable<T> & Serializable> {
    public T select(T left, T right) {
        return left.compareTo(right) >= 0 ? left : right;
    }
}
~~~

Ở đây, `T` là *type variable* được khai báo trên lớp `NumericStore`. Danh sách giới hạn là `Number`, `Comparable<T>`, `Serializable`. Reflection có thể lấy danh sách này bằng `getBounds()`; tuy nhiên nó **không thể suy ra một cách tổng quát rằng mọi đối tượng `NumericStore<Integer>` ở runtime đang mang đối số kiểu `Integer`**. Sự phân biệt này là trọng tâm khi kết hợp Reflection với cơ chế *type erasure*.

Bài thuộc module `JAVA_VERSION_JAVA5`, trong đó generics và các API đọc metadata generic vẫn được sử dụng trong Java hiện đại. Sau bài, bạn có thể:

- Tìm `TypeVariable` qua `Class`, `Method` và `Constructor`, đồng thời xác định nguồn khai báo bằng `getGenericDeclaration()`.
- Đọc `getName()` và `getBounds()`, bao gồm nhiều giới hạn với toán tử `&` và trường hợp không khai báo giới hạn.
- Phân loại từng `Type` thành `Class`, `ParameterizedType` hoặc `TypeVariable` khi đọc một bound.
- Phân biệt danh sách upper bounds, erasure của tham số kiểu và đối số kiểu cụ thể của lớp con.
- Đọc annotation trên giới hạn kiểu bằng `getAnnotatedBounds()` khi API cần metadata bổ sung.
- Nhận biết giới hạn của Reflection để tránh ép kiểu sai và thiết kế API có hợp đồng rõ ràng.

## 2. `TypeVariable` nằm trong mô hình kiểu Reflection như thế nào?

Java Reflection có hai nhóm API cần phân biệt: các phương thức cho biết **kiểu lớp ở runtime** (chẳng hạn `Field.getType()`) và các phương thức cho biết **khai báo generic được lưu trong metadata** (chẳng hạn `Field.getGenericType()`).

Những giao diện chính trong `java.lang.reflect`:

| Kiểu Reflection | Đại diện cho | Ví dụ |
| --- | --- | --- |
| `Type` | Giao diện chung của các mô tả kiểu Java | Kiểu bất kỳ trả về từ API generic |
| `Class<?>` | Một lớp, interface, array type hoặc primitive type | `String.class`, `Number.class` |
| `ParameterizedType` | Kiểu tham số hóa có đối số kiểu cụ thể/biến kiểu | `List<String>`, `Comparable<T>` |
| `TypeVariable<D extends GenericDeclaration>` | Tham số kiểu được **khai báo** trong class/method/constructor | `T` trong `class Store<T>` |
| `WildcardType` | Dấu hỏi wildcard và giới hạn của nó | `? extends Number`, `? super Integer` |
| `GenericArrayType` | Mảng có component type là kiểu generic không biểu diễn được bằng `Class` | `T[]` |

Đừng đánh đồng `TypeVariable` với một đối tượng `Class`. Ví dụ, bound `Comparable<T>` là **`ParameterizedType`**, còn đối số `T` của `Comparable<T>` lại là `TypeVariable`. Những cấu trúc này có thể lồng nhau nhiều cấp.

Sơ đồ của `T extends Number & Comparable<T> & Serializable`:

~~~text
TypeVariable T
  |
  +-- getName() ----------------------> "T"
  |
  +-- getGenericDeclaration() --------> NumericStore.class
  |
  +-- getBounds() --------------------> Type[]
       |
       +-- [0] Class<?> -------------> Number.class
       +-- [1] ParameterizedType ----> Comparable<T>
       |          |
       |          +-- actualTypeArguments[0] --> TypeVariable T
       |
       +-- [2] Class<?> -------------> Serializable.class
~~~

Danh sách bound mô tả **ràng buộc khai báo** đối với `T`, không phải danh sách mọi lớp cụ thể có thể được dùng làm `T`.

## 3. Khai báo giới hạn: một, nhiều và không có giới hạn tường minh

Với một tham số kiểu, có thể khai báo giới hạn bằng cú pháp `extends`. Trong generic, từ `extends` cũng áp dụng khi giới hạn là interface.

~~~java
class AnyBox<T> { }

class NumberBox<N extends Number> { }

class ComparableBox<E extends Comparable<E>> { }

class NumericBox<
        T extends Number & Comparable<T> & java.io.Serializable> { }
~~~

| Khai báo | `getBounds()` (theo thứ tự) | Erasure của biến kiểu |
| --- | --- | --- |
| `<T>` | `Object` (giới hạn ngầm định) | `Object` |
| `<N extends Number>` | `Number` | `Number` |
| `<E extends Comparable<E>>` | `Comparable<E>` | `Comparable` dạng raw |
| `<T extends Number & Comparable<T> & Serializable>` | `Number`, `Comparable<T>`, `Serializable` | `Number` |

Những quy tắc cần nhớ:

1. Danh sách ràng buộc có thể chứa **tối đa một class cụ thể**, và nếu có thì class đó phải đứng **đầu tiên**. Các giới hạn còn lại là interface.
2. Khi mọi bound đều là interface, interface đứng đầu là **bound đầu tiên** và được dùng để xác định erasure của type variable.
3. `getBounds()` trả về từng giới hạn theo **đúng thứ tự khai báo**. Thứ tự này có ý nghĩa với erasure, dù các ràng buộc giao diện về mặt nghiệp vụ có thể đồng thời áp dụng.
4. Nếu hoàn toàn không khai báo bound, Reflection trả về một mảng có **một phần tử `Object`**, chứ không trả mảng rỗng.
5. `&` ở đây là phép giao kiểu (*intersection bounds*) trong khai báo generic, không phải toán tử AND của số nguyên hoặc biểu thức boolean.

Khai báo `<T extends String & Runnable>` không hợp lệ nếu `String` là class `final` không triển khai `Runnable`; ràng buộc giao kiểu phải tạo ra miền kiểu thỏa các quy tắc Java. Một generic không thể tùy ý liệt kê nhiều class làm bounds.

### Vì sao giới hạn đầu tiên quan trọng?

Java generic sử dụng *type erasure*. Với `T extends Number & Comparable<T> & Serializable`, kiểu erased của `T` là `Number`. Do đó, ở chữ ký bytecode, một phương thức `T select(T, T)` tương ứng với `Number select(Number, Number)` ở mức biểu diễn erasure, dù generic signature vẫn có thể mô tả `T` và các giới hạn.

Nếu danh sách chỉ gồm interface, ví dụ `<T extends Runnable & AutoCloseable>`, erasure của `T` là `Runnable`. Đừng lấy erasure làm danh sách ràng buộc đầy đủ: `getBounds()` vẫn cho phép đọc các interface còn lại khi metadata generic có sẵn.

## 4. API chính của `TypeVariable`

`TypeVariable<D>` có tham số `D` là kiểu khai báo generic, thuộc họ `GenericDeclaration`. Một type variable có thể thuộc class, interface, generic method hoặc generic constructor.

| API | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `getName()` | Trả tên khai báo, như `"T"` hoặc `"E"` | Tên có thể giống nhau ở các phạm vi khác nhau |
| `getBounds()` | Trả `Type[]` mô tả các upper bounds theo thứ tự | Không được ép toàn bộ thành `Class<?>[]` |
| `getGenericDeclaration()` | Trả về `Class`, `Method` hoặc `Constructor` đã khai báo biến kiểu | Phân biệt hai `T` ở hai khai báo khác nhau |
| `getAnnotatedBounds()` | Trả `AnnotatedType[]` của từng bound | Dùng khi có annotation trên vị trí sử dụng kiểu, từ Java 8 |
| `getTypeName()` | Tên dạng chuỗi thuận tiện để hiển thị | Không thay thế kiểm tra cấu trúc `Type` |
| `getAnnotations()`/`getDeclaredAnnotations()` | Annotation gắn **trực tiếp trên khai báo tham số kiểu** | Khác annotation đặt trên bản thân bound |

Để lấy `TypeVariable`, dùng `getTypeParameters()` của chủ khai báo:

~~~java
import java.lang.reflect.Method;
import java.lang.reflect.TypeVariable;

class Utility<T> {
    public <U> U identity(U value) {
        return value;
    }

    static void inspect() throws NoSuchMethodException {
        TypeVariable<?>[] classVariables =
                Utility.class.getTypeParameters(); // T

        Method method = Utility.class.getDeclaredMethod(
                "identity", Object.class);
        TypeVariable<?>[] methodVariables =
                method.getTypeParameters(); // U

        System.out.println(classVariables[0].getName());
        System.out.println(methodVariables[0].getName());
    }
}
~~~

`Class.getTypeParameters()` trả về những tham số kiểu được khai báo **ngay trên class/interface đó**. Nó không trả về các đối số kiểu của một lần dùng class ở nơi khác. Tương tự, `Method.getTypeParameters()` lấy các tham số kiểu do phương thức tự khai báo; nếu phương thức chỉ sử dụng `T` từ class mà không khai báo một biến kiểu mới thì kết quả có thể là mảng rỗng.

## 5. Ví dụ chạy được: đọc danh sách giới hạn và nguồn khai báo

Đoạn mã sau là một ví dụ **độc lập trong file `TypeVariableBoundsDemo.java`**, sử dụng Java 11 trở lên. Các type-variable API cốt lõi có từ generics Java 5; `getAnnotatedBounds()` và type-use annotation vẫn hữu ích trong Java hiện đại.

~~~java
import java.io.Serializable;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Method;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface TrackedBound {}

class NumericStore<T extends @TrackedBound Number
        & Comparable<T> & Serializable> {

    public T select(T left, T right) {
        return left.compareTo(right) >= 0 ? left : right;
    }

    public <U extends CharSequence & Comparable<U>> U prefer(U left, U right) {
        return left.compareTo(right) >= 0 ? left : right;
    }
}

public final class TypeVariableBoundsDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        TypeVariable<?> t = NumericStore.class.getTypeParameters()[0];

        System.out.println("Name: " + t.getName());
        System.out.println("Declaration: " + t.getGenericDeclaration());

        for (Type bound : t.getBounds()) {
            System.out.println("Bound: " + bound.getTypeName());
            if (bound instanceof ParameterizedType) {
                ParameterizedType parameterized = (ParameterizedType) bound;
                System.out.println("  Raw: "
                        + parameterized.getRawType().getTypeName());
                for (Type arg : parameterized.getActualTypeArguments()) {
                    System.out.println("  Argument: " + arg.getTypeName());
                }
            }
        }

        for (AnnotatedType bound : t.getAnnotatedBounds()) {
            System.out.println("Annotated bound: " + bound.getType().getTypeName()
                    + ", tracked="
                    + bound.isAnnotationPresent(TrackedBound.class));
        }

        // Erasure của T là Number: dùng Number.class để tìm phương thức.
        Method select = NumericStore.class.getMethod(
                "select", Number.class, Number.class);
        System.out.println("Runtime parameter: "
                + select.getParameterTypes()[0].getTypeName());
        System.out.println("Generic parameter: "
                + select.getGenericParameterTypes()[0].getTypeName());

        Method prefer = NumericStore.class.getMethod(
                "prefer", CharSequence.class, CharSequence.class);
        TypeVariable<?> u = prefer.getTypeParameters()[0];
        System.out.println("Method variable: " + u.getName());
        System.out.println("Method declaration: "
                + u.getGenericDeclaration());
        System.out.println("Method first bound: "
                + u.getBounds()[0].getTypeName());
    }
}
~~~

Những kết quả trọng tâm cần quan sát:

~~~text
Name: T
Bound: java.lang.Number
Bound: java.lang.Comparable<T>
  Raw: java.lang.Comparable
  Argument: T
Bound: java.io.Serializable
Runtime parameter: java.lang.Number
Generic parameter: T
Method variable: U
Method first bound: java.lang.CharSequence
~~~

Ngoài những dòng trên, chương trình còn in chủ khai báo và các annotated bounds. Bound đầu tiên `Number` được gắn `@TrackedBound` nên `isAnnotationPresent(TrackedBound.class)` của bound đó trả `true`; các bound còn lại trả `false`.

Để chạy ví dụ, chỉ cần một file nguồn chứa các kiểu package-private và một lớp `public` có cùng tên file; ví dụ không cần thư viện ngoài JDK. Không nên coi kết quả `getTypeName()` hoặc `toString()` là định dạng máy đọc ổn định cho schema: khi xử lý logic, hãy sử dụng chính cấu trúc `Type` và các API tương ứng.

## 6. Bound có tham số: `Comparable<T>` không phải `Class<?>`

Một lỗi thường gặp là viết:

~~~java
for (Type bound : variable.getBounds()) {
    Class<?> boundClass = (Class<?>) bound; // Có thể ClassCastException
}
~~~

Dòng này chỉ đúng khi **mọi** bound đều được biểu diễn bằng `Class`. Với `Comparable<T>`, phần tử tương ứng là `ParameterizedType`, nên phép ép `Class<?>` sẽ sai.

Cách kiểm tra theo loại:

~~~java
static void explainBound(Type bound) {
    if (bound instanceof Class<?>) {
        Class<?> raw = (Class<?>) bound;
        System.out.println("Class bound: " + raw.getName());
    } else if (bound instanceof ParameterizedType) {
        ParameterizedType parameterized = (ParameterizedType) bound;
        System.out.println("Parameterized bound: " + bound.getTypeName());
        System.out.println("Raw type: "
                + parameterized.getRawType().getTypeName());

        for (Type argument : parameterized.getActualTypeArguments()) {
            System.out.println("Argument type: " + argument.getTypeName());
        }
    } else {
        System.out.println("Other bound form: " + bound.getTypeName());
    }
}
~~~

Đoạn này là một method trợ giúp để đặt vào lớp phân tích Reflection; nó không cần ép kiểu không an toàn. Khi triển khai bộ phân tích đầy đủ, có thể gặp `TypeVariable` lồng nhau, `WildcardType` và `GenericArrayType` trong các đối số kiểu.

Đặc biệt, `Comparable<T>` chứa chính type variable `T` đang được phân tích. Một hàm in cấu trúc generic đệ quy không giới hạn sẽ dễ gặp vòng tham chiếu `T → Comparable<T> → T`. Có thể theo dõi những biến kiểu đã đi qua bằng một tập hợp, hoặc giới hạn độ sâu khi hiển thị cây kiểu.

## 7. Khai báo trên class khác khai báo trên method

Xét hai biến đều mang tên `T` nhưng có phạm vi hoàn toàn khác:

~~~java
class Container<T extends Number> {
    public T read(T input) {
        return input;
    }

    public <T extends CharSequence> T echo(T input) {
        return input;
    }
}
~~~

`T` trong `read` là tham số kiểu của **class `Container`**, còn `T` trong `echo` được **method `echo` khai báo riêng**, che khuất tên tham số kiểu của class bên trong phạm vi method. Chúng có bound khác nhau, dù tên giống nhau.

~~~java
TypeVariable<?> classT = Container.class.getTypeParameters()[0];
Method echo = Container.class.getMethod("echo", CharSequence.class);
TypeVariable<?> methodT = echo.getTypeParameters()[0];

System.out.println(classT.getName()); // T
System.out.println(methodT.getName()); // T

System.out.println(classT.getGenericDeclaration() == Container.class); // true
System.out.println(methodT.getGenericDeclaration().equals(echo));      // true
~~~

Ở mức khai báo, chủ sở hữu quan trọng hơn tên đơn giản. Nếu một công cụ phân tích tạo khóa chỉ từ chuỗi `"T"`, nó có thể gộp nhầm hai biến kiểu không liên quan.

Một generic constructor cũng có thể khai báo tham số kiểu trước tên constructor:

~~~java
class Converter {
    public <S extends CharSequence> Converter(S input) {
        System.out.println(input.length());
    }
}
~~~

Lúc đó `Converter.class.getConstructors()[0].getTypeParameters()` có thể cho biết tham số kiểu `S` của constructor. Trong thư viện thực tế, dùng `getConstructor(CharSequence.class)` để chọn đúng chữ ký, thay vì phụ thuộc thứ tự mảng `getConstructors()`.

## 8. Khi không ghi `extends`, `getBounds()` trả gì?

Một biến kiểu không có upper bound tường minh vẫn có giới hạn trên ngầm định là `Object`:

~~~java
class Unbounded<T> {}

TypeVariable<?> variable = Unbounded.class.getTypeParameters()[0];
Type[] bounds = variable.getBounds();

System.out.println(bounds.length);      // 1
System.out.println(bounds[0] == Object.class); // true
~~~

Vì vậy, đừng viết logic “`bounds.length == 0` nghĩa là không có giới hạn”, vì điều kiện này không phản ánh hành vi của `TypeVariable.getBounds()`.

Trong thực tế, `T extends Object` và `T` có cùng erasure là `Object`; nếu cần diễn giải một API theo nghĩa nghiệp vụ, sự hiện diện của bound mặc định không biểu thị một quy tắc xác thực cụ thể như “giá trị không được null”. **Generic bound không thay thế kiểm tra null.**

## 9. Phân biệt `TypeVariable` với `WildcardType`

Hai cú pháp có thể trông gần giống nhưng khác vai trò:

~~~java
class Items<T extends Number> {
    java.util.List<? extends Number> values;
}
~~~

- `T extends Number` **khai báo một type variable** có tên `T`. `Items.class.getTypeParameters()[0]` là `TypeVariable` và `getBounds()` chứa `Number`.
- `? extends Number` **là một wildcard type argument** ở vị trí sử dụng generic `List`. Đọc kiểu của trường `values` qua `getGenericType()`, sau đó lấy đối số từ `ParameterizedType` sẽ nhận `WildcardType`. Wildcard có API `getUpperBounds()` và `getLowerBounds()`.

Với `? super Integer`, đó là **lower bound của wildcard**, không phải một giới hạn dưới của `TypeVariable`. Trong Java, khai báo tên biến kiểu `T` sử dụng upper bounds, không có cú pháp `<T super Integer>`.

| Tính chất | `TypeVariable` | `WildcardType` |
| --- | --- | --- |
| Có tên khai báo? | Có, như `T` | Không, viết `?` |
| Nơi phổ biến | `class Box<T>`, `<T> T identity(T)` | `List<? extends Number>` |
| API giới hạn | `getBounds()` | `getUpperBounds()`, `getLowerBounds()` |
| Có `getGenericDeclaration()`? | Có | Không |
| Có thể thay thế cho nhau? | Không | Không |

Phân biệt hai loại này giúp công cụ Reflection không diễn giải nhầm một tham số kiểu của class với một wildcard trong chữ ký field/method.

## 10. Đọc annotation trên giới hạn kiểu

Từ Java 8, annotation có thể gắn vào vị trí sử dụng kiểu (*type-use annotation*). Với khai báo:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface VisibleBound {}

class Restricted<T extends @VisibleBound Number & Comparable<T>> {}
~~~

Ta có thể lấy metadata của **bản thân từng bound**:

~~~java
TypeVariable<?> t = Restricted.class.getTypeParameters()[0];
for (AnnotatedType annotatedBound : t.getAnnotatedBounds()) {
    System.out.println(annotatedBound.getType().getTypeName());
    System.out.println(annotatedBound.isAnnotationPresent(
            VisibleBound.class));
}
~~~

Bound `Number` được đánh dấu; bound `Comparable<T>` không được đánh dấu. Đặt annotation trên **khai báo tham số kiểu** như `class Box<@SomeAnnotation T>` là một vị trí khác: nó không đồng nghĩa annotation trên `T extends @VisibleBound Number`.

Reflection hỗ trợ đọc metadata, **không tự áp dụng kiểm tra giá trị hay tính non-null** chỉ vì có một type-use annotation. Một framework phân tích mã hoặc validator phải hiểu ý nghĩa cụ thể của annotation đó và tự triển khai logic phù hợp. Nếu annotation dùng `RetentionPolicy.SOURCE` hoặc `CLASS`, nó không được cung cấp qua Reflection runtime thông thường.

## 11. Giới hạn của type erasure: không suy luận `T = Integer` từ mọi object

Xem hai đối tượng:

~~~java
NumericStore<Integer> first = new NumericStore<>();
NumericStore<Double> second = new NumericStore<>();

System.out.println(first.getClass() == second.getClass()); // true
~~~

Cả hai cùng là một class runtime: `NumericStore`. Gọi `first.getClass().getTypeParameters()` vẫn lấy `T` khai báo trên `NumericStore` với các bounds. Nó **không** trả về `Integer.class` chỉ vì biến local `first` được khai báo với đối số kiểu `Integer`.

Một lớp con **công bố cụ thể đối số kiểu trong khai báo kế thừa** sẽ cung cấp metadata khác:

~~~java
class IntegerStore extends NumericStore<Integer> {}

Type parent = IntegerStore.class.getGenericSuperclass();
if (parent instanceof ParameterizedType) {
    ParameterizedType parameterized = (ParameterizedType) parent;
    System.out.println(
            parameterized.getActualTypeArguments()[0].getTypeName());
    // java.lang.Integer
}
~~~

`getGenericSuperclass()` của `IntegerStore` trả một `ParameterizedType` mô tả cách lớp con **khai báo** supertype. Đây là thông tin từ cấu trúc class, không phải phép “khôi phục” kiểu bị xóa của mọi đối tượng `NumericStore<T>`.

Nếu lớp con vẫn generic, chẳng hạn `class Child<U extends Number & Comparable<U> & Serializable> extends NumericStore<U>`, đối số kiểu của supertype có thể tiếp tục là một `TypeVariable` (`U`) chứ không phải một `Class` cụ thể. Muốn giải quyết một chuỗi kế thừa phức tạp, công cụ cần ánh xạ biến kiểu theo từng cấp; chỉ đọc một `getActualTypeArguments()` không đủ.

### Mảng generic và erased parameter types

Với phương thức có tham số `T[]`, `Method.getGenericParameterTypes()` có thể trả về `GenericArrayType`, trong khi `Method.getParameterTypes()` cho kiểu mảng sau erasure (ví dụ `Number[]` nếu bound đầu tiên là `Number`). Với method `T select(T, T)` trong ví dụ, `getParameterTypes()` trả `Number`, còn `getGenericParameterTypes()` trả biến kiểu `T`.

Đừng coi `getTypeParameters()` là cách tìm kiểu runtime của từng phần tử collection. Java không tự lưu `List<String>` thành một lớp runtime khác với `List<Integer>`. Khi một API cần giữ thông tin generic xuyên qua runtime, cần truyền một đối tượng `Type`/`TypeToken` được tạo theo giao ước thư viện, hoặc một khai báo class/interface có đủ generic signature để Reflection đọc.

## 12. Những lỗi thường gặp khi làm việc với danh sách bounds

| Sai lầm | Vì sao sai? | Cách làm phù hợp |
| --- | --- | --- |
| Ép `Type[]` sang `Class<?>[]` | Một bound có thể là `ParameterizedType` | Duyệt từng `Type` và kiểm tra dạng bằng `instanceof` |
| Đọc `getBounds()[0]` rồi bỏ hết phần còn lại | Mất các interface bổ sung và ràng buộc generic | Giữ đầy đủ danh sách, chỉ dùng bound đầu tiên khi thực sự cần erasure |
| Coi `getBounds().length == 0` là không ràng buộc | Không ghi `extends` vẫn có bound `Object` | Xử lý `Object` ngầm định |
| Coi hai type variable tên `T` là một | `T` có thể thuộc hai khai báo khác nhau | Kiểm tra `getGenericDeclaration()` |
| Coi `Comparable<T>` là `Comparable.class` ở mọi tầng | Thông tin đối số `T` nằm ở `ParameterizedType` | Đọc `getRawType()` cùng `getActualTypeArguments()` |
| Dùng đệ quy không kiểm soát để in `T extends Comparable<T>` | Có thể quay vòng vào chính `T` | Theo dõi phần tử đã thăm hoặc giới hạn độ sâu |
| Mong `new Box<String>()` cho biết `String` qua `getClass()` | Type erasure không lưu đối số kiểu của mỗi instance | Dùng metadata từ khai báo supertype, truyền `Type`, hoặc API phù hợp |
| Nhầm `? super Integer` là `TypeVariable` có lower bound | Đây là wildcard, API khác | Dùng `WildcardType.getLowerBounds()` |
| Cho rằng type-use annotation tự kiểm tra dữ liệu | Metadata không thực thi quy tắc | Sử dụng validator/công cụ có cơ chế đọc và áp dụng |
| Phụ thuộc vào `getTypeName()` như định dạng bền vững | Chuỗi biểu diễn không phải schema chuẩn | Dùng cấu trúc `Type` và hợp đồng serialization riêng |

Một số bytecode được biến đổi hoặc tạo bởi công cụ có thể có generic signature thiếu, không hợp lệ hoặc tham chiếu kiểu không tồn tại. Khi viết công cụ phân tích metadata cho plugin hoặc thư viện ngoài, cần xử lý có chủ đích các lỗi Reflection liên quan đến kiểu không tìm thấy hoặc signature sai (`TypeNotPresentException`, `MalformedParameterizedTypeException`, `GenericSignatureFormatError`). Đây không phải tình huống thông thường trong ứng dụng nghiệp vụ, nhưng có thể quan trọng với công cụ phân tích nhiều thư viện.

## 13. Ứng dụng thực tế và ranh giới thiết kế

Reflection generic thường có ích khi xây dựng:

- **Công cụ sinh tài liệu/schema:** Đọc generic signature để diễn đạt kiểu tham số hóa, ví dụ `Comparable<T>`.
- **Hệ thống plugin hoặc adapter:** Kiểm tra khai báo kiểu của lớp triển khai và báo lỗi cấu hình khi không đáp ứng giao ước.
- **Thư viện ánh xạ dữ liệu:** Giữ metadata kiểu khai báo để phân tích nested collection, parameterized type và phương thức generic.
- **Framework kiểm tra mã:** Đọc bound và type-use annotation để lập báo cáo hoặc quyết định cách xử lý, nếu framework có quy tắc tương ứng.

Khi thiết kế công cụ, nên:

1. Phân tích `Type` bằng nhánh cấu trúc, không ép kiểu mù quáng.
2. Phân biệt tham số kiểu **được khai báo** với đối số kiểu **được sử dụng** tại một vị trí trong class hierarchy.
3. Bảo toàn thứ tự bounds; chú ý bound đầu tiên khi giải thích erased signature.
4. Xác định vòng đời metadata, cache nếu phân tích nhiều lần và đo hiệu năng thực.
5. Xử lý signature không hợp lệ từ bytecode ngoài dự kiến, nhưng không che mất lỗi cấu hình.
6. Không dùng Reflection để vượt qua quyền truy cập thành viên private/module chỉ nhằm đọc ràng buộc generic; những API `getTypeParameters()`/`getBounds()` thông thường đủ cho mục tiêu bài này.

## 14. Bài tập thực hành

Xét các khai báo:

~~~java
import java.io.Serializable;
import java.util.List;

class TaskQueue<T extends Runnable & AutoCloseable> {
    public <R extends Number & Comparable<R>> R choose(R input) {
        return input;
    }

    public List<? super Integer> results() {
        return null;
    }
}
~~~

**Câu hỏi:**

1. `TaskQueue.class.getTypeParameters()[0].getBounds()` trả bao nhiêu phần tử? Kiểu đầu tiên và thứ hai là gì? Erasure của `T` là gì?
2. `choose` có một biến kiểu riêng tên gì? Giới hạn của nó gồm những gì? Chủ khai báo của nó là class hay method?
3. Nếu lấy kiểu generic của giá trị trả về từ `results()`, đối số kiểu `? super Integer` sẽ là `TypeVariable` hay `WildcardType`?
4. Nếu thay `class TaskQueue<T extends Runnable & AutoCloseable>` bằng `class TaskQueue<T>`, `getBounds()` của `T` có trở thành mảng rỗng không?
5. Một phương thức phản chiếu đọc `getBounds()[0]` rồi ép mọi bound thành `Class<?>` có luôn an toàn không? Vì sao?

### Đáp án định hướng

1. `T` có **hai** bounds: `Runnable` và `AutoCloseable`, đều là interface; erasure của `T` là `Runnable` vì nó đứng đầu.
2. `choose` khai báo `R` với `Number` và `Comparable<R>`; chủ khai báo là một đối tượng `Method`. `Number` là bound đầu, `Comparable<R>` là một `ParameterizedType`.
3. Kiểu trả về là `ParameterizedType` `List<? super Integer>`; đối số của nó là `WildcardType` với lower bound `Integer`.
4. Không. Mảng bounds của `T` sẽ chứa một phần tử `Object`.
5. Không. Với `Comparable<R>`, phần tử là `ParameterizedType`, ép trực tiếp thành `Class<?>` sẽ gây lỗi runtime. Phải phân loại `Type` trước khi đọc sâu.

## 15. Tổng kết áp dụng

`TypeVariable` mô tả **tham số kiểu khai báo** trong class, method hoặc constructor; `getBounds()` cho biết các **upper bounds** theo thứ tự, gồm cả bound `Object` ngầm định khi không viết `extends`. Nắm được `getGenericDeclaration()`, sự khác biệt giữa `Class` và `ParameterizedType`, ý nghĩa bound đầu tiên đối với erasure và giới hạn của generic metadata sẽ giúp đọc đúng Reflection trong Java hiện đại. Khi phân tích công cụ hoặc xây framework, hãy bám vào cấu trúc `Type`, tránh suy đoán kiểu thực tế của từng object từ `getTypeParameters()` và xử lý rõ các trường hợp generic lồng nhau.
