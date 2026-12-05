# Mối liên hệ giữa enum, annotation và thông tin kiểu lúc chạy

> **Chương:** Java 5 trong Java hiện đại  
> **Trọng tâm:** Cách `enum`, annotation và reflection phối hợp để mô tả dữ liệu, gắn quy tắc lên khai báo và đọc những thông tin đó khi ứng dụng đang chạy. Đây là các nền tảng được đưa vào từ Java 5 và vẫn xuất hiện rộng rãi trong Java hiện đại.

## 1. Ba khái niệm liên quan với nhau như thế nào?

Java 5 bổ sung cả **kiểu liệt kê (`enum`)** và **annotation**. Cùng với API reflection của Java, chúng cho phép chương trình làm việc với hai loại thông tin khác nhau:

- **Kiểu và giá trị:** `enum` khai báo một kiểu riêng có tập hằng hữu hạn. Mỗi hằng là một đối tượng của kiểu liệt kê, có thể kiểm tra và xử lý an toàn về kiểu.
- **Siêu dữ liệu của khai báo:** annotation gắn thông tin lên lớp, phương thức, trường, tham số hoặc các vị trí khai báo được hỗ trợ. Annotation có thể mang giá trị `enum` để tránh dùng các chuỗi dễ gõ sai.
- **Thông tin đọc lúc chạy:** reflection cung cấp `Class`, `Field`, `Method` và các API liên quan để khám phá kiểu, hằng `enum` và annotation được lưu giữ tới thời điểm chạy.

Có thể hình dung luồng sử dụng:

```text
enum Stage { NEW, RUNNING, DONE }
           │
           ├── Xác định tập giá trị Stage hợp lệ
           │
           └── Làm giá trị phần tử annotation:
                 @AllowedStages({Stage.NEW, Stage.RUNNING})
                                  │
                            Gắn lên phương thức
                                  │
                  Reflection đọc Method + annotation
                                  │
                     Mã ứng dụng kiểm tra quy tắc
```

**Phân biệt cốt lõi:** `enum` tạo ra một kiểu và các đối tượng có thật lúc chạy; annotation mô tả *khai báo*; reflection là cơ chế quan sát thông tin được JVM/phần tử khai báo cung cấp. Bản thân annotation không tự chạy logic kiểm tra hay cấp quyền.

## 2. Enum là một kiểu thực sự tại runtime

Ví dụ:

```java
enum Stage {
    NEW,
    RUNNING,
    DONE
}

Stage stage = Stage.RUNNING;

System.out.println(stage == Stage.RUNNING);         // true
System.out.println(stage.name());                   // RUNNING
System.out.println(stage.getDeclaringClass());      // class Stage
System.out.println(Stage.class.isEnum());           // true
```

Mỗi hằng `enum` là một thể hiện duy nhất trong kiểu của nó. So sánh hai hằng cùng kiểu bằng `==` là phù hợp. `Stage.class` là đối tượng `Class<Stage>` đại diện cho kiểu; `Class.isEnum()` cho biết lớp đó có phải kiểu liệt kê hay không.

Các API liên quan vẫn hữu ích:

| API | Ý nghĩa | Khi nên dùng |
|---|---|---|
| `Stage.values()` | Trả về mảng các hằng theo thứ tự khai báo | Duyệt các trạng thái; tạo lựa chọn trong giao diện |
| `Stage.valueOf("RUNNING")` | Tìm hằng theo tên chính xác; ném `IllegalArgumentException` nếu không tồn tại | Chuyển chuỗi đã kiểm soát thành giá trị có kiểu |
| `stage.name()` | Tên hằng như khai báo trong mã nguồn | Định danh kỹ thuật; cần cân nhắc tính tương thích nếu lưu bền vững |
| `stage.getDeclaringClass()` | Lớp `enum` đã khai báo hằng | Xác định kiểu gốc, kể cả khi hằng có phần thân lớp riêng |
| `Stage.class.getEnumConstants()` | Trả về mảng các hằng qua reflection | Công cụ/framework xử lý `Class<?>` động |
| `Field.isEnumConstant()` | Cho biết một `Field` biểu diễn hằng `enum` | Phân biệt hằng liệt kê với trường thông thường |

`getEnumConstants()` trả về `null` với một `Class` không đại diện cho kiểu `enum`. Khi cần thao tác với một kiểu động, hãy kiểm tra `isEnum()` trước.

**Lưu ý khi lưu trữ:** `name()` là tên định danh trong mã. Nếu tên hằng được dùng trong JSON, cấu hình, cơ sở dữ liệu hay giao tiếp giữa dịch vụ, việc đổi tên có thể làm hỏng dữ liệu hoặc tương thích. Khi định danh phải ổn định lâu dài, cân nhắc mã riêng và quy tắc chuyển đổi rõ ràng.

## 3. Annotation mô tả khai báo; retention quyết định khả năng đọc lúc chạy

Một annotation được định nghĩa bằng `@interface`. Hai meta-annotation đặc biệt quan trọng là:

- `@Target`: chỉ ra loại phần tử có thể gắn annotation, chẳng hạn `ElementType.TYPE` cho lớp/`enum` hoặc `ElementType.FIELD` cho trường và **hằng `enum`**.
- `@Retention`: quyết định annotation được lưu đến giai đoạn nào.

| Retention | Phạm vi lưu giữ | Đọc bằng reflection lúc chạy? |
|---|---|---|
| `RetentionPolicy.SOURCE` | Chỉ ở mã nguồn, thường phục vụ kiểm tra của trình biên dịch | Không |
| `RetentionPolicy.CLASS` | Được ghi vào tệp `.class`, không yêu cầu JVM cung cấp qua reflection | Không |
| `RetentionPolicy.RUNTIME` | Được giữ lại để JVM cung cấp qua reflection | Có |

Nếu bỏ `@Retention`, mặc định là `CLASS`. Vì vậy một annotation có thể xuất hiện trong mã nguồn nhưng `getAnnotation(...)` vẫn trả về `null` khi chạy.

Ví dụ annotation chứa một giá trị `enum`:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface AllowedStages {
    Stage[] value();
}

// Ví dụ sử dụng trên một phương thức:
// @AllowedStages({Stage.NEW, Stage.RUNNING})
```

Trong khai báo annotation, kiểu phần tử có thể là kiểu nguyên thủy, `String`, `Class`, `enum`, kiểu annotation hoặc mảng một chiều của các kiểu đó. Không thể khai báo phần tử annotation kiểu `List<Stage>` hoặc truyền `null`. Để hỗ trợ tập nhiều trạng thái, dùng `Stage[]`.

Annotation có thể gắn lên **lớp `enum`** hoặc lên **từng hằng `enum`**, nhưng đó là hai vị trí khác nhau:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Domain {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@interface Label {
    String value();
}

@Domain("workflow")
enum Stage {
    @Label("Mới tạo") NEW,
    @Label("Đang chạy") RUNNING,
    @Label("Hoàn thành") DONE
}
```

Ở đây `@Domain` thuộc khai báo kiểu `Stage`; `@Label` thuộc trường biểu diễn từng hằng `NEW`, `RUNNING`, `DONE`. Muốn đọc `@Label`, phải tìm đúng `Field` tương ứng, không tìm annotation trên đối tượng `Stage.NEW`.

## 4. Ví dụ hoàn chỉnh: enum làm dữ liệu, annotation làm quy tắc, reflection làm bộ đọc

Ví dụ sau dùng cú pháp và API có từ Java 5, đồng thời có thể chạy trên JDK hiện đại. Tạo tệp `EnumAnnotationReflectionDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.EnumSet;

public final class EnumAnnotationReflectionDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.FIELD)
    public @interface Label {
        String value();
    }

    public enum Stage {
        @Label("Mới tạo") NEW,
        @Label("Đang chạy") RUNNING,
        @Label("Hoàn thành") DONE
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface AllowedStages {
        Stage[] value();
    }

    public static final class Workflow {
        @AllowedStages({Stage.NEW, Stage.RUNNING})
        public void execute() {
            System.out.println("Thực hiện công việc");
        }
    }

    public static void main(String[] args) throws Exception {
        Class<Stage> type = Stage.class;
        System.out.println("isEnum: " + type.isEnum());

        // Enum constant là một Field; annotation @Label nằm trên Field.
        for (Stage stage : type.getEnumConstants()) {
            Field constantField = type.getField(stage.name());
            Label label = constantField.getAnnotation(Label.class);
            String display = label == null ? stage.name() : label.value();
            System.out.println(stage.name() + " -> " + display);
        }

        // Annotation @AllowedStages nằm trên phương thức execute().
        Method method = Workflow.class.getMethod("execute");
        AllowedStages rule = method.getAnnotation(AllowedStages.class);

        EnumSet<Stage> allowed = EnumSet.noneOf(Stage.class);
        if (rule != null) {
            for (Stage value : rule.value()) {
                allowed.add(value);
            }
        }

        System.out.println(
                "RUNNING được phép: " + allowed.contains(Stage.RUNNING));
        System.out.println(
                "DONE được phép: " + allowed.contains(Stage.DONE));
    }
}
```

Kết quả:

```text
isEnum: true
NEW -> Mới tạo
RUNNING -> Đang chạy
DONE -> Hoàn thành
RUNNING được phép: true
DONE được phép: false
```

Giải thích từng bước:

1. `Stage.class` cung cấp `Class<Stage>`; `isEnum()` và `getEnumConstants()` giúp khám phá các hằng tại runtime.
2. Mỗi hằng được khai báo thành trường `public static final` của kiểu `enum`. `getField(stage.name())` tìm trường đó; `getAnnotation(Label.class)` đọc siêu dữ liệu gắn trên trường.
3. `Workflow.class.getMethod("execute")` lấy thông tin khai báo phương thức, sau đó `getAnnotation(AllowedStages.class)` đọc danh sách trạng thái.
4. Mảng `Stage[]` trong annotation được chuyển vào `EnumSet<Stage>` để kiểm tra `contains` theo kiểu an toàn. `EnumSet` được tối ưu cho tập hợp các giá trị của một kiểu `enum`.
5. Ví dụ chỉ **đọc và đánh giá** quy tắc. Nếu cần thực sự chặn một thao tác, mã ứng dụng hoặc framework phải kiểm tra kết quả **trước khi** gọi thao tác đó; chỉ gắn `@AllowedStages` không tự động ngăn lời gọi.

Không cần tạo đối tượng `Workflow` để đọc annotation của khai báo phương thức. Tương tự, việc đọc annotation của hằng `enum` là thao tác trên metadata của trường, không phải gọi phương thức trên hằng.

## 5. Những loại thông tin kiểu runtime có thể và không thể cung cấp

Một số đối tượng reflection và công dụng tương ứng:

| Đối tượng/API | Thông tin quan sát được |
|---|---|
| `Class<?>` | Kiểu runtime, tên, `isEnum()`, các hằng `enum`, annotation gắn trên kiểu |
| `Field` | Tên trường, kiểu trường, hằng `enum`, annotation của trường |
| `Method` | Tên phương thức, kiểu trả về, tham số, annotation của phương thức |
| `AnnotatedElement` | Giao diện chung của các phần tử hỗ trợ `getAnnotation(...)`, `getAnnotations()`, `isAnnotationPresent(...)` |
| `Type` / `ParameterizedType` | Thông tin kiểu tổng quát được lưu trên *khai báo* khi có sẵn |

Đặc biệt cần phân biệt **kiểu runtime của đối tượng** và **kiểu generic trên khai báo**. Generics cũng là nền tảng Java 5, nhưng phần lớn thông tin tham số kiểu bị xóa khi chương trình chạy (*type erasure*):

```java
List<String> names = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

// Cả hai đối tượng đều là ArrayList tại runtime.
System.out.println(names.getClass() == numbers.getClass()); // true
```

Nhờ metadata của khai báo, reflection đôi khi vẫn đọc được tham số generic được ghi trong định nghĩa trường/phương thức:

```java
class Data {
    List<String> names;
}

Field field = Data.class.getDeclaredField("names");
System.out.println(field.getGenericType());
// java.util.List<java.lang.String>
```

Điều này **không** có nghĩa runtime phân biệt được kiểu `List<String>` với `List<Integer>` bằng cách gọi `getClass()` trên từng danh sách. Thông tin `List<String>` ở ví dụ thứ hai gắn với *khai báo trường `names`*; nó không chứng minh kiểu phần tử thực tế của một đối tượng `List` bất kỳ.

Với `enum`, thông tin tập hằng không bị xóa theo cách đó: `Stage.class.getEnumConstants()` vẫn lấy được các giá trị `Stage` tại runtime. Còn annotation chỉ có thể đọc bằng reflection khi retention và vị trí gắn đáp ứng yêu cầu.

## 6. Các nhầm lẫn quan trọng cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Annotation trên hằng enum nằm trên đối tượng enum.” | Hằng `enum` là một trường; annotation khai báo trên hằng được đọc qua `Field`. |
| “Annotation nào cũng đọc được qua reflection.” | Chỉ annotation có `RetentionPolicy.RUNTIME` mới được API reflection thông thường cung cấp lúc chạy. |
| “`@Target(ElementType.TYPE)` cũng áp dụng cho từng hằng.” | `TYPE` áp dụng cho khai báo kiểu `enum`; từng hằng cần `FIELD`. |
| “Gắn annotation là quy tắc tự động có hiệu lực.” | Phải có mã hoặc framework xử lý annotation để áp dụng quy tắc. |
| “Reflection luôn biết `T` thực tế của mọi đối tượng generic.” | Phần lớn thông tin tham số kiểu của *đối tượng* không tồn tại do type erasure; metadata generic của *khai báo* là chuyện khác. |
| “`getClass()` và `getDeclaringClass()` của hằng enum luôn như nhau.” | Hằng có phần thân lớp riêng có thể có lớp runtime riêng; `getDeclaringClass()` trả về kiểu `enum` gốc. |

Có thêm một điểm tinh tế về kế thừa annotation: `@Inherited` chỉ tác động đến việc tìm annotation trên *lớp* theo chuỗi lớp cha trong những API phù hợp. Nó không tự làm annotation trên trường/phương thức được kế thừa, cũng không áp dụng cho việc kế thừa từ interface. Với annotation trên hằng `enum`, hãy đọc đúng trường được khai báo.

Khi xử lý annotation có thể không tồn tại, luôn xét trường hợp `getAnnotation(...) == null`. Với dữ liệu được nhận từ bên ngoài, `Enum.valueOf(...)` cần xử lý tên không hợp lệ thay vì giả định chuỗi nào cũng chuyển được thành hằng.

## 7. Lựa chọn thiết kế trong Java hiện đại

**Dùng `enum` trực tiếp** khi tập giá trị hữu hạn, có ý nghĩa nghiệp vụ và cần được compiler kiểm tra: trạng thái đơn hàng, loại công việc, mức ưu tiên. Nếu mỗi trạng thái có thuộc tính cố định, thường có thể đặt thuộc tính vào constructor của chính `enum`:

```java
enum Priority {
    LOW("Thấp"),
    HIGH("Cao");

    private final String label;

    Priority(String label) {
        this.label = label;
    }

    public String getLabel() {
        return label;
    }
}
```

Với một nhãn hiển thị đơn giản, cách này thường dễ đọc và dễ bảo trì hơn việc viết reflection để truy xuất `@Label`. Khi cần ánh xạ trạng thái sang dữ liệu biến đổi, `EnumMap<Priority, V>` là một lựa chọn tự nhiên; với tập con trạng thái, dùng `EnumSet<Priority>`.

**Dùng annotation có giá trị `enum`** khi muốn khai báo metadata cho thành phần khác, ví dụ trạng thái mà một thao tác hỗ trợ, nhóm xử lý, cấu hình hoặc chính sách của framework. Những giá trị được ràng buộc bằng kiểu `enum` giúp phát hiện lỗi ngay khi biên dịch và hỗ trợ công cụ tái cấu trúc.

**Dùng reflection** khi viết công cụ/framework hoặc cần khám phá khai báo một cách động. Nếu metadata được tra cứu lặp lại nhiều lần, có thể đọc và kiểm tra một lần khi khởi tạo rồi lưu kết quả trong cấu trúc có kiểu, thay vì lặp việc tra cứu reflection trên đường xử lý thường xuyên. Khi annotation dùng cho phân quyền hay xác thực, cơ chế thực thi vẫn phải kiểm tra theo ngữ cảnh runtime thích hợp.

Các nền tảng Java 5 này tiếp tục hữu ích trên các JDK hiện đại. Một số khả năng annotation bổ sung xuất hiện ở các phiên bản sau, chẳng hạn type-use annotation (`ElementType.TYPE_USE`) từ Java 8; không nên nhầm đó là phần đã có trong Java 5.

## 8. Tự thực hành

Hãy mở rộng ví dụ ở mục 4 bằng cách thêm hằng `CANCELLED` cho `Stage`, gắn nhãn tiếng Việt bằng `@Label`, nhưng không thêm nó vào `@AllowedStages` của `Workflow.execute()`. Sau đó xác minh:

- `Stage.class.getEnumConstants()` có thêm hằng mới và reflection đọc đúng nhãn của nó.
- `EnumSet` tạo từ annotation không chứa `CANCELLED`.
- Khi thử gọi `getAnnotation(Label.class)` trực tiếp trên `Stage.class`, kết quả không phải nhãn của hằng: cần dùng `Field` tương ứng.
- Nếu đổi `@Retention(RetentionPolicy.RUNTIME)` của `Label` thành `CLASS`, đoạn đọc nhãn phải xử lý kết quả `null`.

Qua bài này, mối quan hệ thực tế là: **`enum` giúp biểu diễn tập giá trị có kiểu; annotation dùng những giá trị đó để mô tả khai báo; reflection đọc khai báo và metadata còn tồn tại ở runtime để mã ứng dụng diễn giải.**

### Tài liệu API nên tra cứu

- [`java.lang.Enum`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html) và [`java.lang.Class`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html).
- [`java.lang.annotation.Retention`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html), [`RetentionPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html) và [`Target`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html).
- [`java.lang.reflect.AnnotatedElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html), [`Field`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html) và [`Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html).
- [`java.util.EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html) và [`EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html).
