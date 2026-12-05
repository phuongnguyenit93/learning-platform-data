# Hợp đồng equals, hashCode và annotationType

## 1. Vì sao annotation lúc chạy cần một hợp đồng so sánh?

Annotation được giới thiệu từ Java 5. Khi khai báo `@Retention(RetentionPolicy.RUNTIME)`, metadata của annotation có thể được truy xuất trong lúc chương trình chạy bằng **reflection**. Đối tượng nhận được triển khai giao diện `java.lang.annotation.Annotation` và cung cấp các phương thức quan trọng:

- `equals(Object)`: kiểm tra **hai annotation có cùng kiểu và cùng giá trị của mọi phần tử** hay không.
- `hashCode()`: tính mã băm theo công thức chuẩn dựa trên tên và giá trị các phần tử.
- `annotationType()`: trả về **kiểu annotation được biểu diễn**, dưới dạng `Class<? extends Annotation>`.

Đây là những hợp đồng vẫn được Java hiện đại duy trì. Chúng đặc biệt thiết thực khi framework đọc annotation để ánh xạ endpoint, khai báo quyền truy cập, tạo metadata, hoặc sử dụng annotation làm khóa trong các cấu trúc như `HashMap`.

Bài thuộc chương **Annotation lúc chạy** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào các quy tắc đã có từ Java 5 và tiếp tục được sử dụng, với ví dụ không phụ thuộc vào cơ chế đã lỗi thời. Mục tiêu là phân biệt **bằng nhau về metadata** với **cùng đối tượng trong bộ nhớ** và biết khi nào sử dụng `annotationType()` thay vì `getClass()`.

## 2. Lấy đối tượng annotation qua reflection

Xét khai báo annotation:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface TaskMarker {
    String code();
    int retries() default 2;
}
~~~

Áp dụng cho một phương thức:

~~~java
class BatchJobs {
    @TaskMarker(code = "sync")
    public void synchronize() {
        // Nội dung xử lý tác vụ.
    }
}
~~~

Ta có thể đọc annotation lúc chạy:

~~~java
import java.lang.reflect.Method;

// Đặt đoạn sau trong một phương thức có khai báo throws NoSuchMethodException.
Method method = BatchJobs.class.getDeclaredMethod("synchronize");
TaskMarker marker = method.getAnnotation(TaskMarker.class);

if (marker != null) {
    System.out.println(marker.code());     // sync
    System.out.println(marker.retries());  // 2 (giá trị mặc định)
}
~~~

`Method.getAnnotation(TaskMarker.class)` trả về đối tượng đại diện cho annotation tương ứng trên phương thức, hoặc `null` nếu không tìm thấy. Vì vậy, **kiểm tra `null` trước khi đọc phần tử** là thao tác cần thiết.

Các lời gọi `marker.code()` và `marker.retries()` truy xuất dữ liệu được khai báo bằng annotation. `retries()` trả về `2` vì phần tử có `default 2`, dù nơi sử dụng không ghi giá trị đó.

### Điều kiện để đọc tại runtime

| Cấu hình retention | Có thể quan sát bằng reflection tiêu chuẩn lúc chạy? | Mục đích |
|---|---|---|
| `RetentionPolicy.SOURCE` | Không | Metadata chỉ cần trong mã nguồn hoặc công cụ xử lý nguồn |
| `RetentionPolicy.CLASS` | Không | Metadata trong class file, không được JVM giữ để reflection quan sát |
| `RetentionPolicy.RUNTIME` | Có | Metadata cần cho framework hoặc logic runtime |

Nếu không khai báo `@Retention`, chính sách mặc định là `CLASS`. Do đó, để dùng ví dụ reflection trong bài, phải đặt `@Retention(RetentionPolicy.RUNTIME)`.

**Lưu ý:** `@Retention(RUNTIME)` chỉ làm dữ liệu có thể đọc lúc chạy; nó **không tự kích hoạt** nghiệp vụ, chạy kiểm thử hay áp dụng chính sách bảo mật. Ứng dụng hoặc framework phải chủ động truy xuất và xử lý metadata.

## 3. `equals(Object)`: so sánh nội dung annotation

Theo hợp đồng `Annotation`, hai đối tượng annotation được coi là **bằng nhau** khi:

1. Chúng biểu diễn **cùng một kiểu annotation**.
2. **Mỗi phần tử** của kiểu annotation có giá trị tương ứng bằng nhau theo quy tắc dành cho kiểu giá trị đó.

Đích (lớp, phương thức hoặc trường) nơi annotation xuất hiện **không phải** một phần của điều kiện bằng nhau.

Ví dụ hai phương thức độc lập khai báo cùng metadata:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Operation {
    String name();
    int timeout() default 30;
}

class Operations {
    @Operation(name = "report")
    public void generate() {
    }

    @Operation(name = "report", timeout = 30)
    public void regenerate() {
    }
}
~~~

Đọc annotation trên hai phương thức:

~~~java
Operation first = Operations.class
    .getDeclaredMethod("generate")
    .getAnnotation(Operation.class);

Operation second = Operations.class
    .getDeclaredMethod("regenerate")
    .getAnnotation(Operation.class);

System.out.println(first.equals(second)); // true
~~~

Hai phương thức khác nhau nhưng `Operation` có cùng `name = "report"` và `timeout = 30`. Ở phương thức thứ nhất, `timeout` lấy giá trị mặc định; ở phương thức thứ hai, giá trị được ghi tường minh. **Hợp đồng `equals` so sánh giá trị hiệu lực của phần tử, không so sánh cách viết trong mã nguồn.**

### `equals` không phải `==`

~~~java
System.out.println(first.equals(second)); // true: metadata tương đương

// Không sử dụng first == second để quyết định metadata có bằng nhau.
// == hỏi có đúng cùng đối tượng runtime hay không.
~~~

Một JVM có thể tạo hoặc lưu trữ đối tượng đại diện annotation theo cách triển khai riêng. Java không yêu cầu các lần truy xuất annotation tương đương từ những nơi khác nhau phải trả về **cùng tham chiếu**. Vì vậy `==` không phải công cụ xác minh metadata bằng nhau.

`equals` có các tính chất thông thường của một quan hệ tương đương: phản xạ, đối xứng, bắc cầu, nhất quán với dữ liệu không đổi; và trả về `false` khi đối số là `null`. Có thể sử dụng:

~~~java
System.out.println(first.equals(null)); // false
~~~

Dùng `Objects.equals` (có từ Java 7) nếu cả hai tham chiếu có thể `null`; với cú pháp Java 5, một kiểm tra an toàn là:

~~~java
boolean equal = first == second ||
    (first != null && first.equals(second));
~~~

Ở đây dấu `==` đầu tiên chỉ xử lý nhanh trường hợp **cùng tham chiếu**, bao gồm cả khi cả hai cùng `null`; phần `equals` tiếp theo xử lý trường hợp hai đối tượng khác tham chiếu nhưng tương đương.

## 4. Quy tắc so sánh từng nhóm giá trị trong annotation

`equals` phải dùng **đúng quy tắc theo kiểu phần tử**, thay vì chỉ lấy tên annotation rồi so chuỗi.

| Kiểu phần tử | Cách xác định hai giá trị tương đương | Ví dụ |
|---|---|---|
| `boolean`, `byte`, `short`, `int`, `long`, `char` | So sánh giá trị nguyên thủy tương ứng | `retries = 3` bằng `retries = 3` |
| `float`, `double` | Theo ngữ nghĩa `Float.equals` / `Double.equals` | NaN bằng NaN, `+0.0` khác `-0.0` |
| `String` | `String.equals` | Hai chuỗi có cùng nội dung |
| `Class` | `Class.equals` | Cùng đối tượng `Class` đại diện cho kiểu |
| `enum` | `equals` của giá trị enum | Cùng hằng enum |
| Annotation lồng nhau | `equals` của annotation lồng nhau | Cùng kiểu và cùng tất cả phần tử |
| Mảng một chiều | `Arrays.equals` theo kiểu phần tử | So nội dung và **thứ tự**, không so tham chiếu mảng |

**Những trường hợp cần đặc biệt chú ý:**

- `String[]` hay `int[]` được so theo **từng phần tử cùng vị trí**. Hai mảng khác đối tượng nhưng cùng nội dung sẽ được coi là bằng nhau.
- Thứ tự trong mảng là một phần của giá trị: `{"READ", "WRITE"}` **khác** `{"WRITE", "READ"}`.
- `float` và `double` có quy tắc bằng nhau của **wrapper** tương ứng khi dùng làm phần tử annotation; không suy luận từ `==` trên primitive trong mọi trường hợp.
- Mọi phần tử annotation đều có giá trị hợp lệ theo kiểu; `null` không phải giá trị annotation hợp lệ.

### Ví dụ riêng về mảng

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface AllowedRoles {
    String[] value();
}

class RoleChecks {
    @AllowedRoles({"READ", "WRITE"})
    public void first() {
    }

    @AllowedRoles({"READ", "WRITE"})
    public void second() {
    }

    @AllowedRoles({"WRITE", "READ"})
    public void third() {
    }
}
~~~

Khi lấy ba annotation bằng reflection:

~~~java
AllowedRoles a = RoleChecks.class
    .getDeclaredMethod("first")
    .getAnnotation(AllowedRoles.class);

AllowedRoles b = RoleChecks.class
    .getDeclaredMethod("second")
    .getAnnotation(AllowedRoles.class);

AllowedRoles c = RoleChecks.class
    .getDeclaredMethod("third")
    .getAnnotation(AllowedRoles.class);

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // false
~~~

`a.equals(b)` trả về `true` dù chúng xuất hiện trên hai phương thức khác nhau và mảng giá trị bên trong không cần là cùng một đối tượng. `a.equals(c)` trả về `false` vì thứ tự chuỗi khác nhau.

**Ý nghĩa thiết kế:** nếu thứ tự vai trò **không quan trọng về nghiệp vụ**, annotation kiểu `String[]` vẫn coi thứ tự là có ý nghĩa trong hợp đồng `equals`. Code xử lý của bạn có thể chuyển sang `Set` để kiểm tra quyền, nhưng điều đó không thay đổi hợp đồng `Annotation.equals`.

### Trường hợp số thực đặc biệt

Với phần tử kiểu `double`, Java sử dụng quy tắc tương đương của `Double.equals`. Do đó:

- Hai giá trị NaN ở vị trí phần tử tương ứng được coi là bằng nhau.
- `+0.0d` và `-0.0d` được coi là **khác nhau**, mặc dù phép `+0.0d == -0.0d` trả về `true` khi so hai primitive.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Threshold {
    double value();
}

@Threshold(+0.0d)
class PositiveZero {
}

@Threshold(-0.0d)
class NegativeZero {
}
~~~

Nếu lấy annotation từ `PositiveZero.class` và `NegativeZero.class`, `equals` giữa chúng trả về `false`. Đây là một trường hợp phân biệt **nghĩa bằng nhau của phần tử annotation** với phép so sánh số học trực tiếp.

## 5. `hashCode()`: công thức chuẩn của Annotation

Hợp đồng `hashCode()` không chỉ yêu cầu “hai annotation bằng nhau phải cùng hash”. Java còn **quy định cụ thể cách tính hash code** của một annotation.

Đối với mỗi phần tử `m` có tên `name` và giá trị `value`, đóng góp hash là:

~~~text
(127 * name.hashCode()) ^ valueHashCode
~~~

Trong đó `^` là phép **XOR bit** trong Java. Hash code của toàn annotation là **tổng** đóng góp của **tất cả phần tử**, kể cả những phần tử có giá trị mặc định:

~~~text
annotationHashCode =
    Σ { (127 * memberName.hashCode()) ^ memberValueHashCode }
~~~

`memberValueHashCode` được chọn theo kiểu giá trị:

| Kiểu giá trị phần tử | Cách tính mã băm của giá trị |
|---|---|
| Primitive | `hashCode()` của wrapper tương ứng |
| `String`, `Class`, `enum`, annotation lồng nhau | `hashCode()` của đối tượng tương ứng |
| Mảng primitive hoặc mảng đối tượng hợp lệ | Overload tương ứng của `java.util.Arrays.hashCode(...)` |

Ví dụ một annotation có hai phần tử:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface CacheRule {
    String key();
    int seconds() default 60;
}

@CacheRule(key = "users")
class UserCache {
}
~~~

Công thức hash code tương ứng:

~~~java
CacheRule rule = UserCache.class.getAnnotation(CacheRule.class);

int expected =
    ((127 * "key".hashCode()) ^ rule.key().hashCode()) +
    ((127 * "seconds".hashCode()) ^
        Integer.valueOf(rule.seconds()).hashCode());

System.out.println(rule.hashCode() == expected); // true
~~~

`seconds` được **tính vào hash** dù nơi dùng annotation không ghi tường minh `seconds = 60`. Nếu quên phần tử mặc định, mã băm tự tính sẽ sai.

### `hashCode` với phần tử mảng

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Labels {
    String[] value();
}

@Labels({"stable", "verified"})
class ServiceTag {
}
~~~

Mã băm được tính theo công thức:

~~~java
Labels labels = ServiceTag.class.getAnnotation(Labels.class);

int expected = (127 * "value".hashCode()) ^
    java.util.Arrays.hashCode(labels.value());

System.out.println(labels.hashCode() == expected); // true
~~~

Không gọi trực tiếp `labels.value().hashCode()` để thay cho `Arrays.hashCode`: đó là hash theo đối tượng mảng, không theo nội dung. Với array primitive cũng cần dùng overload `Arrays.hashCode` phù hợp, ví dụ `Arrays.hashCode(int[])`.

### Vì sao tên phần tử cũng ảnh hưởng hash?

Hai annotation có thể cùng kiểu giá trị nhưng dùng các phần tử tên khác nhau. Công thức theo tên và giá trị tạo mã băm ổn định theo **cấu trúc metadata** đã định nghĩa.

Lưu ý rằng `hashCode` **không bảo đảm duy nhất**. Hai annotation không bằng nhau vẫn có thể tình cờ có cùng mã băm. Vì vậy không thay `equals` bằng phép `a.hashCode() == b.hashCode()` khi cần xác minh hai annotation tương đương.

## 6. Quan hệ bắt buộc giữa `equals` và `hashCode`

Quy tắc cơ bản của các đối tượng Java vẫn áp dụng:

> Nếu `a.equals(b)` là `true` thì `a.hashCode() == b.hashCode()` phải là `true`.

Điều ngược lại **không** được bảo đảm.

Bảng tình huống:

| Trường hợp | `equals` | `hashCode` |
|---|---|---|
| Cùng kiểu annotation, mọi giá trị phần tử bằng nhau | `true` | **Bắt buộc** bằng nhau |
| Cùng kiểu, một giá trị phần tử khác | `false` | Có thể bằng hoặc khác do va chạm hash |
| Khác kiểu annotation | `false` | Không dùng hash để kết luận |
| So với `null` | `false` | Không áp dụng việc gọi `null.hashCode()` |

Hợp đồng này cho phép annotation được dùng làm khóa của `HashMap` hoặc phần tử trong `HashSet` dựa trên **giá trị metadata**.

~~~java
import java.util.HashMap;
import java.util.Map;

// first, second là hai Operation đã đọc trong ví dụ trước.
Map<Operation, String> descriptors =
    new HashMap<Operation, String>();

descriptors.put(first, "Tác vụ tạo báo cáo");

System.out.println(descriptors.get(second));
// Tác vụ tạo báo cáo
~~~

Vì `first.equals(second)` là `true` và mã băm nhất quán, `HashMap` có thể tìm giá trị đã đặt bằng `first` khi truy vấn với `second`.

**Giới hạn thực tế:** dùng annotation làm khóa là hợp lệ, nhưng không phải cách biểu diễn duy nhất cho mọi ứng dụng. Nếu chỉ cần một vài trường cấu hình để tra cứu, một khóa giá trị bất biến được thiết kế riêng có thể rõ mục đích hơn.

## 7. `annotationType()` trả về điều gì?

`annotationType()` trả về kiểu annotation được biểu diễn, không phải lớp triển khai runtime của đối tượng annotation:

~~~java
import java.lang.annotation.Annotation;

Annotation generic = UserCache.class.getAnnotation(CacheRule.class);

Class<? extends Annotation> declaredType = generic.annotationType();

System.out.println(declaredType == CacheRule.class); // true
System.out.println(declaredType.getName());         // tên đầy đủ của CacheRule
~~~

Nếu bạn đã có tham chiếu `CacheRule`:

~~~java
CacheRule rule = UserCache.class.getAnnotation(CacheRule.class);

System.out.println(rule.annotationType() == CacheRule.class); // true
~~~

Từ góc nhìn của trình biên dịch:

- `CacheRule.class` đại diện cho **giao diện annotation** được khai báo bằng `@interface CacheRule`.
- `rule.annotationType()` trả về chính kiểu annotation đó.
- `rule.getClass()` trả về **lớp triển khai thực tế** của đối tượng phản ánh annotation, thường là một lớp proxy do runtime tạo.

Do đó:

~~~java
System.out.println(rule.getClass() == CacheRule.class); // false
~~~

Mã trên không nên được dùng thay cho `annotationType()` để nhận diện kiểu annotation. `CacheRule` là giao diện, còn đối tượng runtime là một triển khai của giao diện ấy.

Nếu mục tiêu là hỏi “đây có phải annotation `CacheRule` hay không?”, lựa chọn đúng là:

~~~java
boolean isCacheRule = rule.annotationType() == CacheRule.class;
~~~

Nếu mục tiêu là đọc trực tiếp annotation với kiểu xác định, thường thuận tiện hơn khi gọi `getAnnotation(CacheRule.class)` rồi kiểm tra kết quả khác `null`.

### Phân biệt `annotationType()` và `getClass()`

| Biểu thức | Trả về | Phù hợp khi |
|---|---|---|
| `rule.annotationType()` | Kiểu annotation khai báo (`CacheRule.class`) | Phân loại metadata |
| `rule.getClass()` | Lớp của đối tượng triển khai runtime | Chẩn đoán triển khai; hiếm khi cần trong logic nghiệp vụ |
| `CacheRule.class` | Đối tượng `Class` của giao diện annotation | Truy vấn reflection, kiểm tra kiểu |
| `CacheRule.class.isInstance(rule)` | `boolean` | Kiểm tra một đối tượng có triển khai kiểu annotation này không |

Cách biểu diễn bằng lớp proxy có thể thay đổi theo JVM. Việc so sánh `annotationType()` với kiểu khai báo là một phần của API chuẩn, đáng tin cậy hơn việc dựa trên tên hoặc lớp proxy của runtime.

## 8. Ví dụ hoàn chỉnh: so sánh và tính hash của annotation runtime

Ví dụ dưới đây có thể đặt nguyên vào tệp `AnnotationContractsDemo.java`. Nó chỉ sử dụng cú pháp và API xuất hiện từ Java 5. Mọi annotation được đọc bằng reflection thông qua `Method.getAnnotation`.

~~~java
import java.lang.annotation.Annotation;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

public class AnnotationContractsDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Command {
        String key();
        int retries() default 2;
        String[] roles() default {};
    }

    public static class Jobs {
        @Command(key = "index", roles = {"OPERATOR", "AUDITOR"})
        public void index() {
        }

        @Command(key = "index", retries = 2,
                 roles = {"OPERATOR", "AUDITOR"})
        public void indexBackup() {
        }

        @Command(key = "index", roles = {"AUDITOR", "OPERATOR"})
        public void reordered() {
        }

        @Command(key = "index", retries = 3,
                 roles = {"OPERATOR", "AUDITOR"})
        public void differentRetry() {
        }
    }

    private static Command getCommand(String methodName)
            throws NoSuchMethodException {

        Method method = Jobs.class.getDeclaredMethod(methodName);
        Command command = method.getAnnotation(Command.class);

        if (command == null) {
            throw new IllegalStateException(
                "Thiếu @Command trên " + methodName
            );
        }

        return command;
    }

    public static void main(String[] args) throws Exception {
        Command first = getCommand("index");
        Command second = getCommand("indexBackup");
        Command reordered = getCommand("reordered");
        Command differentRetry = getCommand("differentRetry");

        // 1. So sánh metadata theo giá trị hiệu lực.
        System.out.println(first.equals(second)); // true
        System.out.println(first.equals(reordered)); // false
        System.out.println(first.equals(differentRetry)); // false

        // 2. Mã băm phải tương thích với equals.
        System.out.println(
            first.hashCode() == second.hashCode()
        ); // true

        // 3. Tính lại theo công thức của Annotation.
        int expectedHash =
            ((127 * "key".hashCode()) ^ first.key().hashCode()) +
            ((127 * "retries".hashCode()) ^
                Integer.valueOf(first.retries()).hashCode()) +
            ((127 * "roles".hashCode()) ^
                Arrays.hashCode(first.roles()));

        System.out.println(first.hashCode() == expectedHash); // true

        // 4. Kiểu annotation khác với lớp thực thi runtime.
        Annotation asAnnotation = first;
        System.out.println(
            asAnnotation.annotationType() == Command.class
        ); // true

        System.out.println(Command.class.isInstance(first)); // true

        // 5. HashMap dùng equals và hashCode của annotation.
        Map<Command, String> cache = new HashMap<Command, String>();
        cache.put(first, "Xử lý chỉ mục");

        System.out.println(cache.get(second)); // Xử lý chỉ mục
    }
}
~~~

Kết quả dự kiến:

~~~text
true
false
false
true
true
true
true
Xử lý chỉ mục
~~~

Giải thích điểm quan trọng:

1. `first` và `second` cùng `key`, cùng tập phần tử `roles` **theo đúng thứ tự**, và cùng `retries = 2`. Một nơi dùng mặc định, nơi kia ghi tường minh, nên `equals` vẫn là `true`.
2. `reordered` có cùng hai tên vai trò nhưng **đảo vị trí**, nên `equals` là `false`.
3. `differentRetry` khác phần tử `retries`, nên `equals` là `false`.
4. `expectedHash` cộng đủ ba thành phần `key`, `retries`, `roles`. Riêng `roles` dùng `Arrays.hashCode`, không dùng `roles.hashCode()`.
5. `asAnnotation.annotationType() == Command.class` nhận diện đúng kiểu `@Command`, không phụ thuộc lớp proxy.
6. Truy vấn `HashMap` bằng `second` thành công vì metadata của nó tương đương metadata của `first`.

Ví dụ không in kết quả của `first == second` vì phép so sánh danh tính tham chiếu không phải hợp đồng dùng để xác định hai annotation trên các phương thức khác nhau có cùng nội dung.

## 9. Các trường hợp dễ nhầm

### 9.1. Hai annotation giống tên nhưng khác kiểu

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface PrimaryTag {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@interface SecondaryTag {
    String value();
}

@PrimaryTag("report")
class FirstService {
}

@SecondaryTag("report")
class SecondService {
}
~~~

Dù đều chứa chuỗi `"report"`, hai annotation thuộc **hai kiểu khác nhau**, nên `equals` trả về `false`.

~~~java
Annotation primary = FirstService.class.getAnnotation(PrimaryTag.class);
Annotation secondary = SecondService.class.getAnnotation(SecondaryTag.class);

System.out.println(primary.equals(secondary)); // false
~~~

Không nên so annotation bằng `toString()` hoặc so chỉ một phần tử `value()` rồi kết luận hai annotation tương đương. Kiểu của annotation cũng là thành phần bắt buộc của điều kiện bằng nhau.

### 9.2. Hai đối tượng annotation có giá trị mặc định

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface Region {
    String code() default "VN";
}

@Region
class LocalService {
}

@Region(code = "VN")
class ExplicitService {
}
~~~

~~~java
Region one = LocalService.class.getAnnotation(Region.class);
Region two = ExplicitService.class.getAnnotation(Region.class);

System.out.println(one.equals(two)); // true
System.out.println(one.hashCode() == two.hashCode()); // true
~~~

Vì cả hai có cùng giá trị hiệu lực `code = "VN"`, nguồn gốc “mặc định hay tường minh” không ảnh hưởng kết quả.

**Lưu ý tương thích:** giá trị mặc định nằm trong **khai báo kiểu annotation**. Thay đổi default trong một phiên bản thư viện có thể làm thay đổi dữ liệu hiệu lực và mã băm mà code đọc được tại runtime đối với các nơi sử dụng đã bỏ qua phần tử đó. Khi phát hành thư viện annotation công khai, thay đổi default cần được đánh giá như một thay đổi hành vi.

### 9.3. Khác thứ tự mảng không đồng nghĩa cùng annotation

~~~java
// Cùng các tên vai trò, khác thứ tự:
@AllowedRoles({"READ", "WRITE"})
class SampleA {
}

@AllowedRoles({"WRITE", "READ"})
class SampleB {
}
~~~

Các annotation trên thuộc cùng kiểu `AllowedRoles`, nhưng `equals` là `false`. Nếu nghiệp vụ chỉ quan tâm tập quyền bất kể thứ tự, hãy chuyển `roles` sang tập hợp trong lớp xử lý; **đừng sửa lại hợp đồng của `Annotation.equals`**.

### 9.4. So hash để thay so giá trị

~~~java
// Không đủ để kết luận hai annotation bằng nhau:
boolean maybeSame = first.hashCode() == second.hashCode();

// Cách đúng:
boolean same = first.equals(second);
~~~

Hash code có thể va chạm. Dùng `equals` cho quyết định tương đương metadata; dùng `hashCode` theo đúng mục đích của các bộ sưu tập băm.

### 9.5. Nhận diện annotation bằng `getClass()`

~~~java
// Sai mục đích:
boolean wrongCheck = first.getClass() == Command.class;

// Đúng:
boolean correctCheck = first.annotationType() == Command.class;
~~~

`getClass()` trả về lớp triển khai annotation lúc chạy, còn `annotationType()` trả về kiểu đã khai báo bằng `@interface`. Đối với framework xử lý annotation đa hình, chọn `annotationType()` để xác định chính xác loại metadata.

## 10. Trường hợp annotation lồng nhau và cách tính hash

Giá trị của một phần tử annotation có thể là **annotation khác**, nên hợp đồng được áp dụng đệ quy.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface Owner {
    String team();
    boolean required() default true;
}

@Retention(RetentionPolicy.RUNTIME)
@interface ManagedAction {
    Owner owner();
    int priority() default 1;
}

@ManagedAction(owner = @Owner(team = "platform"))
class ManagedA {
}

@ManagedAction(
    owner = @Owner(team = "platform", required = true),
    priority = 1
)
class ManagedB {
}
~~~

Khi đọc hai `ManagedAction`, chúng bằng nhau vì annotation `owner` lồng nhau có cùng hai phần tử `team = "platform"` và `required = true`, còn `priority` cùng bằng `1`.

Mã băm của `ManagedAction` cũng bao gồm mã băm của phần tử `owner`; mã băm này đến lượt nó được tính theo các phần tử của `Owner`.

Sơ đồ quan hệ:

~~~mermaid
flowchart TD
    A["ManagedAction.equals"] --> B["Cùng kiểu ManagedAction?"]
    B --> C["priority bằng nhau?"]
    C --> D["owner.equals"]
    D --> E["Cùng kiểu Owner?"]
    E --> F["team bằng nhau?"]
    F --> G["required bằng nhau?"]
    G --> H["Tất cả đúng => bằng nhau"]
~~~

Với hash code, mỗi annotation tự cộng các đóng góp của các phần tử; giá trị annotation lồng nhau được coi là một phần tử có `hashCode()` riêng.

Không cần tự viết thuật toán đệ quy này khi dùng annotation runtime được reflection trả về; lớp triển khai đã có trách nhiệm tuân thủ hợp đồng của `Annotation`.

## 11. Những điều `equals`, `hashCode` và `annotationType` không làm

Ba phương thức này là API mô tả **danh tính kiểu và giá trị annotation**, không phải hệ thống thực thi nghiệp vụ:

- `equals` không thực hiện kiểm tra quyền truy cập, không xác nhận cấu hình hợp lệ về nghiệp vụ và không so sánh đích nơi annotation được gắn.
- `hashCode` không mã hóa duy nhất metadata và **không** phải hàm băm mật mã; không dùng để kiểm tra tính toàn vẹn bảo mật hoặc chữ ký số.
- `annotationType` không tạo annotation mới, không tự quét classpath và không tự chạy logic được đánh dấu bằng annotation.
- Các API reflection không tự kích hoạt xử lý metadata. Muốn áp dụng chính sách, ứng dụng phải chủ động đọc annotation, kiểm tra ràng buộc và quyết định hành vi.

Trong ứng dụng thực tế, cách dùng phổ biến là:

1. Tìm `Class`, `Method` hoặc đối tượng reflection có liên quan.
2. Gọi `getAnnotation(LoaiAnnotation.class)` và kiểm tra `null`.
3. Đọc các phần tử, dùng `annotationType()` nếu cần phân loại annotation động.
4. So sánh bằng `equals` khi muốn biết hai metadata tương đương.
5. Chỉ dùng `hashCode` gián tiếp thông qua bộ sưu tập băm, hoặc trực tiếp khi cần áp dụng công thức chuẩn.

Không nên thiết kế logic ứng dụng dựa vào tên lớp proxy, thứ tự các phương thức được reflection trả về, hoặc việc các đối tượng annotation runtime có được cache cùng tham chiếu hay không.

## 12. Lưu ý khi kiểm tra và bảo trì mã Java hiện đại

Một số lựa chọn giúp code xử lý annotation dễ bảo trì:

**Dùng type-safe reflection khi biết kiểu annotation.** Ví dụ `method.getAnnotation(Command.class)` trả về `Command` nên có thể gọi trực tiếp `key()`, `roles()`. Khi cần xử lý nhiều annotation khác nhau, dùng `Annotation` và `annotationType()` để phân nhánh rõ ràng.

**Giữ metadata có cấu trúc nhỏ và ổn định.** Annotation phù hợp với khai báo tĩnh, chẳng hạn tên công việc, vai trò áp dụng, mức độ kiểm tra. Các giá trị phụ thuộc môi trường hoặc cần thay đổi lúc chạy nên được đọc từ cấu hình/service thay vì gắn cứng vào annotation.

**Không cố gắng override hợp đồng chuẩn.** `equals`, `hashCode` và `annotationType` là các phương thức bắt buộc trong hệ sinh thái `Annotation`. Khi khai báo `@interface`, lập trình viên định nghĩa phần tử, còn runtime cung cấp cách triển khai hợp đồng khi đọc qua reflection. Tránh tự tạo các lớp triển khai annotation để thay đổi ý nghĩa so sánh.

**Hiểu giới hạn của các kiểu phần tử.** Annotation cho phép primitive, `String`, `Class`, enum, annotation và mảng một chiều của những kiểu đó; không cho phép tùy ý `List`, `Map` hoặc các đối tượng có vòng đời runtime. Nhờ vậy, thuật toán so sánh và mã băm của annotation có những quy tắc rõ ràng.

## 13. Bài tập thực hành

### Bài tập 1: Cùng giá trị mặc định

Cho khai báo:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface JobConfig {
    String name();
    int retries() default 3;
}

@JobConfig(name = "sync")
class JobA {
}

@JobConfig(name = "sync", retries = 3)
class JobB {
}
~~~

Hỏi: nếu đọc hai annotation bằng `getAnnotation(JobConfig.class)`, kết quả `equals` và so sánh `hashCode` sẽ như thế nào?

**Đáp án:** `equals` trả về `true` vì `name` và `retries` có cùng giá trị hiệu lực. Hai hash code **bắt buộc** bằng nhau, vì cả hai annotation đều có cùng các thành phần và công thức hash. Việc một nơi ghi `retries` tường minh không làm thay đổi ý nghĩa của metadata.

### Bài tập 2: Phần tử mảng

Cho:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface Features {
    String[] value();
}

@Features({"search", "export"})
class FeatureA {
}

@Features({"export", "search"})
class FeatureB {
}
~~~

Hỏi: vì sao hai annotation có cùng hai chuỗi nhưng `equals` lại trả về `false`?

**Đáp án:** phần tử `value` là mảng. Hợp đồng annotation so sánh mảng theo nội dung và **thứ tự phần tử** bằng `Arrays.equals`. Mảng thứ nhất có `"search"` ở vị trí 0, còn mảng thứ hai có `"export"` ở vị trí 0.

### Bài tập 3: Nhận diện đúng kiểu annotation

Cho:

~~~java
Annotation info = JobA.class.getAnnotation(JobConfig.class);
~~~

Hãy viết cách kiểm tra `info` có biểu diễn kiểu `JobConfig` hay không, tránh gọi phương thức trên `null`.

**Đáp án:**

~~~java
boolean isJobConfig =
    info != null && info.annotationType() == JobConfig.class;
~~~

Không dùng `info.getClass() == JobConfig.class` vì đối tượng runtime triển khai giao diện annotation, trong khi `JobConfig.class` là kiểu annotation khai báo.

### Bài tập 4: Tính hash code thủ công

Với annotation:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface Priority {
    String name();
    int level() default 1;
}

@Priority(name = "normal")
class NormalJob {
}
~~~

Viết biểu thức Java tính đúng mã băm theo hợp đồng `Annotation`.

**Đáp án:**

~~~java
Priority p = NormalJob.class.getAnnotation(Priority.class);

int expected =
    ((127 * "name".hashCode()) ^ p.name().hashCode()) +
    ((127 * "level".hashCode()) ^
        Integer.valueOf(p.level()).hashCode());

System.out.println(expected == p.hashCode()); // true
~~~

Đừng bỏ qua `level` chỉ vì nó có giá trị mặc định.

### Bài tập 5: Phân biệt bằng nhau, cùng tham chiếu và mã băm

Cho hai annotation `a` và `b` đều thuộc kiểu `@Operation`. Kết quả `a.hashCode() == b.hashCode()` là `true`. Có thể kết luận `a.equals(b)` là `true` không? Còn nếu `a.equals(b)` là `true` thì có thể suy ra `a == b` là `true` không?

**Đáp án:** không thể kết luận trong cả hai trường hợp. Hash code có thể va chạm nên cùng hash chưa chắc cùng metadata; còn `equals` so sánh nội dung annotation, `==` so sánh cùng đối tượng runtime. Chỉ có suy luận **`a.equals(b) == true` kéo theo `a.hashCode() == b.hashCode()`** là bắt buộc.

### Bài tập 6: Thiết kế bộ nhớ đệm metadata

Bạn muốn lưu kết quả xử lý của một annotation `@Command` vào `Map<Command, String>`. Khi hai phương thức mang annotation bằng nhau theo `equals`, bạn muốn truy xuất cùng kết quả đã lưu. Nên chọn khóa là đối tượng annotation, tên lớp proxy, hay mã băm `int`?

**Gợi ý:** có thể dùng chính đối tượng `Command` làm khóa vì `Annotation.equals/hashCode` đã định nghĩa tương đương metadata. Không dùng tên lớp proxy (chi tiết triển khai runtime) hoặc chỉ số hash (có thể va chạm). Đánh giá thêm vòng đời cache và thay đổi của thư viện annotation nếu lưu cache lâu dài.

## 14. Ghi nhớ

**`equals`** của annotation kiểm tra **cùng kiểu annotation và cùng giá trị của tất cả phần tử**, bao gồm phần tử lấy từ `default` và nội dung mảng theo đúng thứ tự. **`hashCode`** là tổng các biểu thức `(127 * memberName.hashCode()) ^ memberValueHashCode`, dùng `Arrays.hashCode` cho mảng và luôn nhất quán với `equals`. **`annotationType()`** trả về kiểu được khai báo bằng `@interface`, không phải lớp triển khai proxy của đối tượng runtime.

Khi cần so sánh metadata trong Java hiện đại, hãy dùng `equals` thay cho `==`, để các collection băm dựa vào `hashCode` và dùng `annotationType()` khi phải xác định loại annotation qua reflection. Các quy tắc này là nền tảng để xử lý annotation lúc chạy một cách đúng đắn, dễ kiểm thử và không phụ thuộc chi tiết triển khai JVM.
