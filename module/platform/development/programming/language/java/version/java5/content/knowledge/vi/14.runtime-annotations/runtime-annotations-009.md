# Xây dựng bảng đăng ký hành vi dựa trên annotation

## 1. Bài toán: khai báo hành vi và tự xây dựng bảng tra cứu

Trong một ứng dụng Java có nhiều thao tác, chương trình thường phải chọn đúng đoạn xử lý khi nhận tên hành động như `order.create`, `order.cancel` hoặc `invoice.issue`. Nếu viết một chuỗi `if/else` hoặc `switch` tập trung, mỗi lần bổ sung hành động lại phải sửa bộ điều phối. Một hướng khác là **đánh dấu phương thức xử lý bằng annotation**, đọc metadata đó lúc khởi tạo và lập một bảng ánh xạ:

```text
@Action("order.create") trên phương thức create(...)
                   |
         Quét metadata lúc khởi tạo
                   |
       Map<String, Handler>
         "order.create" -> hàm xử lý create
         "order.cancel" -> hàm xử lý cancel
                   |
         dispatch("order.create", payload)
                   |
             Gọi handler phù hợp
```

Đây là một ứng dụng thiết thực của **runtime annotation** và **reflection** trong Java. Cơ chế annotation có từ Java 5; các API như `@Retention`, `@Target`, `Method.getAnnotation` và `Method.invoke` vẫn được sử dụng trong Java hiện đại. Các framework lớn cũng có thể xây dựng cơ chế tương tự, tuy nhiên ví dụ trong bài sẽ triển khai một registry nhỏ bằng thư viện chuẩn để thấy rõ từng bước.

**Kết quả học tập:**

- Xác định annotation nào có thể được tìm thấy tại thời gian chạy.
- Tách hai công việc: **đăng ký hành vi một lần** và **điều phối yêu cầu nhiều lần**.
- Dùng reflection tìm phương thức mang annotation, kiểm tra chữ ký và đưa vào `Map<String, Handler>`.
- Xử lý tên hành động trùng, phương thức sai hợp đồng và hành động không tồn tại.
- Hiểu giới hạn của việc quét lớp, bảo mật, khả năng mở rộng và thực thi đồng thời.

## 2. Các thành phần của một bảng đăng ký

Một registry dựa trên annotation thường gồm bốn phần:

| Thành phần | Vai trò |
| --- | --- |
| **Annotation** | Khai báo tên hành động gắn với một phương thức, ví dụ `@Action("order.create")` |
| **Provider** | Lớp chứa các phương thức xử lý đã được đánh dấu |
| **Registrar** | Duyệt các lớp được cung cấp, đọc annotation, xác minh hợp đồng và tạo bảng tra cứu |
| **Dispatcher** | Nhận tên hành động, tìm handler tương ứng và chuyển dữ liệu đầu vào đến handler |

Để nội dung tập trung, bài sử dụng một hợp đồng đơn giản: **mỗi handler nhận một `String` và trả về một `String`**. Ứng dụng thực tế có thể dùng DTO, interface nghiệp vụ, kết quả bất biến và chính sách xử lý lỗi riêng. Quan trọng là registrar phải biết **chữ ký hợp lệ** trước khi đăng ký một phương thức.

### 2.1. Annotation chỉ là metadata

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Action {
    String value();
}
```

- `@Retention(RetentionPolicy.RUNTIME)` yêu cầu giữ annotation cho Java reflection lúc chạy; mặc định của một kiểu annotation tự định nghĩa là `CLASS` nên không đáp ứng trường hợp này.
- `@Target(ElementType.METHOD)` giới hạn vị trí dùng annotation ở khai báo phương thức.
- `value()` lưu khóa ánh xạ, chẳng hạn `"order.create"`. Giá trị trong mã nguồn annotation phải là giá trị hợp lệ ở thời điểm biên dịch.

Gắn `@Action` **không tự đăng ký phương thức**. Phải có mã đăng ký chủ động lấy metadata, kiểm tra phương thức và đưa nó vào bảng.

### 2.2. Hai giai đoạn quan trọng

```mermaid
flowchart LR
    A[Khởi tạo ứng dụng] --> B[Danh sách lớp provider]
    B --> C[Reflection đọc annotation]
    C --> D[Kiểm tra chữ ký và tên]
    D --> E[Map tên hành động tới handler]
    F[Nhận yêu cầu] --> G[Tra tên trong Map]
    E --> G
    G --> H[Gọi handler]
```

**Khởi tạo:** thường chỉ quét một lần và công bố registry sau khi đã xác minh toàn bộ ánh xạ. **Thực thi:** tra cứu tên hành động trong `Map`; không cần quét lại các lớp cho mỗi yêu cầu.

## 3. Ví dụ Java hoàn chỉnh: registrar và dispatcher

Tạo tệp `AnnotationRegistryDemo.java` dưới đây. Ví dụ dùng các lớp lồng bên trong để dễ chạy từ một tệp, yêu cầu **Java 11+** vì dùng `String.isBlank()` và `Map.copyOf()`. Ý tưởng annotation/reflection vẫn là các nền tảng ra đời từ Java 5.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class AnnotationRegistryDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Action {
        String value();
    }

    @FunctionalInterface
    private interface Handler {
        String handle(String input);
    }

    public static final class OrderHandlers {
        @Action("order.create")
        public static String create(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("orderId is required");
            }
            return "Created order " + orderId;
        }

        @Action("order.cancel")
        public static String cancel(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("orderId is required");
            }
            return "Cancelled order " + orderId;
        }
    }

    public static final class InvoiceHandlers {
        @Action("invoice.issue")
        public static String issue(String invoiceId) {
            if (invoiceId == null || invoiceId.isBlank()) {
                throw new IllegalArgumentException("invoiceId is required");
            }
            return "Issued invoice " + invoiceId;
        }
    }

    public static final class ActionRegistry {
        private final Map<String, Handler> handlers;

        public ActionRegistry(Class<?>... providerClasses) {
            Objects.requireNonNull(providerClasses, "providerClasses");
            Map<String, Handler> discovered = new HashMap<>();

            for (Class<?> providerClass : providerClasses) {
                Objects.requireNonNull(providerClass, "providerClass");

                for (Method method : providerClass.getDeclaredMethods()) {
                    Action metadata = method.getAnnotation(Action.class);
                    if (metadata == null) {
                        continue;
                    }

                    // Hợp đồng: public static String handle(String input).
                    int modifiers = method.getModifiers();
                    boolean correctSignature =
                            Modifier.isPublic(modifiers)
                            && Modifier.isStatic(modifiers)
                            && method.getReturnType() == String.class
                            && method.getParameterCount() == 1
                            && method.getParameterTypes()[0] == String.class;

                    if (!correctSignature) {
                        throw new IllegalArgumentException(
                                "Invalid @Action signature: " + method);
                    }

                    String actionName = metadata.value();
                    if (actionName.isBlank()
                            || !actionName.equals(actionName.strip())) {
                        throw new IllegalArgumentException(
                                "Invalid action name: " + actionName);
                    }

                    Handler handler = input -> invoke(method, input);
                    Handler previous =
                            discovered.putIfAbsent(actionName, handler);
                    if (previous != null) {
                        throw new IllegalStateException(
                                "Duplicate action: " + actionName);
                    }
                }
            }

            // Hoàn tất việc kiểm tra rồi mới công bố bảng đăng ký.
            this.handlers = Map.copyOf(discovered);
        }

        private static String invoke(Method method, String input) {
            try {
                return (String) method.invoke(null, input);
            } catch (IllegalAccessException e) {
                throw new IllegalStateException(
                        "Cannot access handler: " + method, e);
            } catch (InvocationTargetException e) {
                Throwable cause = e.getCause();
                if (cause instanceof RuntimeException) {
                    throw (RuntimeException) cause;
                }
                if (cause instanceof Error) {
                    throw (Error) cause;
                }
                throw new IllegalStateException(
                        "Handler failed: " + method, cause);
            }
        }

        public String dispatch(String actionName, String input) {
            Objects.requireNonNull(actionName, "actionName");
            Handler handler = handlers.get(actionName);
            if (handler == null) {
                throw new IllegalArgumentException(
                        "Unknown action: " + actionName);
            }
            return handler.handle(input);
        }

        public Set<String> supportedActions() {
            return handlers.keySet();
        }
    }

    public static void main(String[] args) {
        ActionRegistry registry = new ActionRegistry(
                OrderHandlers.class, InvoiceHandlers.class);

        System.out.println(
                registry.dispatch("order.create", "ORD-101"));
        System.out.println(
                registry.dispatch("invoice.issue", "INV-20"));
        System.out.println(
                registry.dispatch("order.cancel", "ORD-101"));

        // registry.dispatch("order.refund", "ORD-101");
        // Ném IllegalArgumentException vì action chưa được đăng ký.
    }
}
```

Kết quả mong đợi:

```text
Created order ORD-101
Issued invoice INV-20
Cancelled order ORD-101
```

Ví dụ giữ handler ở dạng **phương thức `public static`** để registry không phải tự khởi tạo đối tượng hay quản lý dependency. Đây là một quy ước đơn giản của bài học, **không phải giới hạn của runtime annotation**. Ứng dụng dùng dependency injection có thể đăng ký các đối tượng handler đã được tạo và quản lý ở bên ngoài.

## 4. Giải thích quá trình đăng ký

### 4.1. Chỉ quét những lớp đã cung cấp

```java
new ActionRegistry(OrderHandlers.class, InvoiceHandlers.class);
```

Registrar dùng `getDeclaredMethods()` để xem các phương thức **khai báo trực tiếp** trong từng lớp và gọi `getAnnotation(Action.class)` để chọn phương thức có metadata phù hợp. `getDeclaredMethods()` bao gồm cả phương thức không public, nhưng ví dụ chủ động **từ chối** phương thức được đánh dấu sai hợp đồng.

Thư viện phản chiếu của JDK **không tự quét mọi lớp trong classpath/module path** chỉ vì có annotation. Muốn tự khám phá lớp, ứng dụng cần thêm cơ chế bootstrap, đăng ký cấu hình, bộ quét có kiểm soát hoặc một framework có hỗ trợ.

Trong ví dụ, danh sách lớp được ghi rõ nhằm bảo đảm có thể dự đoán những hành vi được phép đăng ký.

### 4.2. Vì sao phải kiểm tra chữ ký?

Registrar đã quy ước một action hợp lệ phải có chữ ký:

```java
public static String anyName(String input)
```

Các khai báo sau phải bị từ chối:

```java
// Các phương thức sau minh họa lỗi, không thuộc ví dụ chạy ở trên.
//
// @Action("order.cancel")
// private static String hidden(String id) { return id; }
//
// @Action("order.cancel")
// public String instanceHandler(String id) { return id; }
//
// @Action("order.cancel")
// public static void noResult(String id) { }
//
// @Action("order.cancel")
// public static String wrongType(int id) { return "" + id; }
```

Nếu không kiểm tra trước, một lời gọi `Method.invoke` có thể thất bại muộn bằng `IllegalAccessException`, `IllegalArgumentException` hoặc lỗi khi ép kiểu trả về. **Fail fast** ngay lúc khởi tạo giúp phát hiện cấu hình sai trước khi ứng dụng nhận yêu cầu.

### 4.3. Xử lý khóa hành động trùng

Hai phương thức có cùng `@Action("order.create")` gây mơ hồ: nên gọi hàm nào?

```java
Handler previous = discovered.putIfAbsent(actionName, handler);
if (previous != null) {
    throw new IllegalStateException("Duplicate action: " + actionName);
}
```

Mẫu này chọn chính sách **không cho phép trùng tên**. Vì tất cả giá trị handler đều khác `null`, `putIfAbsent` đủ để phát hiện va chạm. Nếu cho phép ghi đè handler, cần quy định rõ thứ tự ưu tiên thay vì phụ thuộc thứ tự trả về của reflection.

**Không dựa vào thứ tự `getDeclaredMethods()`**: API không bảo đảm các phương thức được trả theo thứ tự khai báo trong mã nguồn.

### 4.4. Chỉ công bố registry khi hoàn tất

```java
this.handlers = Map.copyOf(discovered);
```

`Map.copyOf` (Java 10+) tạo bản sao map **không cho chỉnh sửa**. Registry chỉ gán trường `final` khi quá trình kiểm tra đã hoàn thành; nếu gặp lỗi về chữ ký hoặc khóa trùng, constructor thất bại và không trả về registry hợp lệ.

`Map.copyOf` không bảo đảm thứ tự duyệt. Các lời gọi tra cứu theo khóa vẫn chính xác. Nếu API cần liệt kê các tên theo thứ tự cố định, có thể tạo một danh sách đã sắp xếp khi trình bày, không dựa vào thứ tự của map.

## 5. Điều phối hành động và xử lý lỗi

Dispatcher nhận tên hành động và tìm handler đã đăng ký:

```java
public String dispatch(String actionName, String input) {
    Objects.requireNonNull(actionName, "actionName");
    Handler handler = handlers.get(actionName);
    if (handler == null) {
        throw new IllegalArgumentException(
                "Unknown action: " + actionName);
    }
    return handler.handle(input);
}
```

Registry chỉ gọi **handler nằm trong bảng đã đăng ký**. Nó không sử dụng tên hành động để gọi `Class.forName(...)` hay tùy ý chọn một phương thức bằng chuỗi do người dùng nhập. Đây là một ranh giới quan trọng khi nhận sự kiện, thông điệp hoặc HTTP request từ bên ngoài.

### 5.1. `InvocationTargetException` đến từ đâu?

`Method.invoke(...)` thực hiện lời gọi phản chiếu. Khi **chính phương thức được gọi ném exception**, reflection bọc lỗi đó trong `InvocationTargetException`. Trong ví dụ, registrar lấy nguyên nhân bằng `getCause()`, truyền tiếp `RuntimeException` hoặc `Error`, và bọc exception kiểm tra (*checked exception*) nếu có.

Điều này giúp người gọi nhìn thấy lỗi nghiệp vụ thật sự. Ví dụ, nếu truyền `""` đến `order.create`, handler tự ném `IllegalArgumentException` vì ID rỗng. Đây là lỗi từ **handler**, khác với lỗi **không tìm thấy tên hành động** của registry.

### 5.2. Phân loại lỗi để ứng dụng xử lý

| Lỗi | Phát hiện ở giai đoạn nào? | Hướng xử lý |
| --- | --- | --- |
| Annotation không tồn tại trên phương thức | Đăng ký | Bỏ qua phương thức đó |
| Phương thức có annotation nhưng sai chữ ký | Đăng ký | Từ chối cấu hình, báo lỗi rõ tên phương thức |
| Trùng tên action | Đăng ký | Từ chối registry; sửa khóa hoặc chính sách |
| Tên action không tồn tại | Dispatch | Trả lỗi có kiểm soát cho nơi gửi yêu cầu |
| Handler từ chối dữ liệu đầu vào | Thực thi | Áp dụng quy tắc kiểm tra và ánh xạ lỗi của ứng dụng |
| Reflection không thể truy cập phương thức | Thực thi hoặc xác minh cấu hình | Kiểm tra khả năng truy cập và quy tắc module; không mở quyền phản chiếu tùy tiện |

Ví dụ bài học dùng exception để làm rõ nguyên nhân. Một dịch vụ thực tế thường chuyển lỗi thành kiểu kết quả riêng, thông điệp lỗi có cấu trúc hoặc trạng thái giao thức tương ứng.

## 6. Vì sao `RUNTIME` là điều kiện cần nhưng chưa đủ?

Xét:

```java
@Retention(RetentionPolicy.CLASS)
@Target(ElementType.METHOD)
@interface BuildOnlyAction {
    String value();
}
```

Với `CLASS`, metadata có thể tồn tại trong class file nhưng **không được cung cấp cho API reflection lúc chạy**. `SOURCE` còn không được giữ trong class file. Để `method.getAnnotation(Action.class)` đọc được annotation lúc chạy, cần `RetentionPolicy.RUNTIME`.

Tuy nhiên, có `RUNTIME` vẫn chưa đủ để hành động xuất hiện trong registry. Còn cần:

1. Lớp chứa phương thức được đưa vào danh sách provider.
2. Registrar thực sự xét đến phương thức, thay vì bỏ qua do cách quét.
3. Chữ ký và khóa action hợp lệ.
4. Registry khởi tạo thành công và được ứng dụng sử dụng khi dispatch.

Một lỗi phổ biến là **tưởng rằng viết annotation đồng nghĩa với tự động đăng ký**. Java không có cơ chế đó nếu không có mã hoặc framework xử lý metadata.

### `getDeclaredMethods()`, `getMethods()` và kế thừa

| Cách lấy | Ý nghĩa |
| --- | --- |
| `getDeclaredMethods()` | Các phương thức khai báo trực tiếp trong lớp, bao gồm nhiều mức truy cập |
| `getMethods()` | Các phương thức `public` của lớp, bao gồm phương thức public được kế thừa |
| `method.getAnnotation(Action.class)` | Annotation gắn với chính phần tử `Method` được xét, nếu được giữ ở runtime |

`@Inherited` **không làm annotation trên phương thức tự được kế thừa** khi ghi đè. Nó chỉ có ngữ nghĩa kế thừa nhất định đối với annotation trên **khai báo lớp**. Nếu một framework muốn hợp nhất annotation từ phương thức lớp cha hoặc interface, framework phải định nghĩa và cài đặt quy tắc tra cứu riêng.

Trong ví dụ, chọn `getDeclaredMethods()` và hai lớp provider rõ ràng để tránh vô tình kéo vào các phương thức kế thừa.

## 7. Mở rộng thiết kế trong ứng dụng thực tế

### 7.1. Handler là đối tượng thay vì phương thức static

Một registry có thể dùng interface thay cho reflection ở **mỗi lần gọi**:

```java
@FunctionalInterface
interface CommandHandler {
    String handle(String input);
}

Map<String, CommandHandler> actions = Map.of(
        "order.create", id -> "Created order " + id,
        "order.cancel", id -> "Cancelled order " + id);

String result = actions.get("order.create").handle("ORD-200");
```

Với cách này, bảng tra cứu vẫn dùng Map nhưng không cần annotation/reflection. Đây là lựa chọn phù hợp nếu ứng dụng chỉ có vài action cố định. Khi cần annotation, có thể dùng reflection **để khám phá ở thời điểm khởi tạo**, rồi ánh xạ tới các đối tượng handler đã được dependency injection tạo ra, hoặc đến các `MethodHandle` phù hợp.

Không mặc định rằng reflection đủ nhanh hay quá chậm; chỉ tối ưu khi đo được chi phí ở đường xử lý quan trọng.

### 7.2. Phương thức instance và quản lý dependency

Ví dụ chính dùng phương thức static để đơn giản hóa chữ ký. Nếu action cần repository, transaction hoặc service khác, cách phù hợp hơn thường là:

- Cho container ứng dụng tạo và quản lý đối tượng handler.
- Registrar nhận **instance đã tạo**, đọc các phương thức trên instance và kiểm tra hợp đồng.
- Lưu cặp instance + phương thức (hoặc một hàm adapter) để gọi đúng đối tượng.

Không nên tự tạo instance bằng reflection mà không có chính sách rõ ràng cho constructor, vòng đời, cấu hình và quyền truy cập.

### 7.3. Phát hiện provider

Việc quét lớp có thể được tổ chức theo nhiều cách:

| Cách cung cấp provider | Khi phù hợp |
| --- | --- |
| Danh sách `Class<?>` được khai báo rõ | Ứng dụng nhỏ, cần kiểm soát chính xác |
| Cấu hình bootstrap từ bên ngoài | Cần chọn module/handler theo môi trường |
| Dependency injection container | Ứng dụng có nhiều dịch vụ và quản lý dependency |
| `ServiceLoader` với interface provider | Hệ thống mở rộng theo hợp đồng dịch vụ |
| Bộ quét classpath/module chuyên dụng | Framework hỗ trợ khám phá annotation với quy tắc riêng |

`ServiceLoader` không tự tìm phương thức mang `@Action`. Nó tìm các **service provider** đã được khai báo theo cơ chế riêng; muốn kết hợp với annotation cần có code đăng ký bổ sung.

## 8. Hiệu năng, đồng thời và an toàn khi triển khai

### 8.1. Quét một lần, dùng nhiều lần

Quét phương thức, đọc annotation và xác minh metadata có chi phí nhất định. Bài này thực hiện tại constructor của registry; sau đó mỗi yêu cầu chỉ tra khóa trong `Map` và gọi handler. Với `HashMap`, tra cứu khóa thường có chi phí trung bình hằng số, nhưng hiệu năng thực tế còn phụ thuộc số action, callback và tác vụ bên trong.

Không cần gọi `getDeclaredMethods()` ở mỗi lần `dispatch`. Nếu cấu hình thay đổi, nên xây dựng **registry mới** rồi công bố có kiểm soát, thay vì sửa bảng đang được nhiều yêu cầu sử dụng.

### 8.2. Bảng không thay đổi sau khi tạo

`Map.copyOf(discovered)` ngăn người dùng sửa cấu trúc bảng qua map đã tạo. Trường `final` kết hợp với việc không để lộ đối tượng trong lúc constructor đang chạy giúp xây dựng một registry ổn định để **đọc đồng thời sau khi được công bố an toàn**.

Nhưng bảng bất biến **không đảm bảo handler thread-safe**. Nếu handler dùng trạng thái mutable dùng chung, database, cache hoặc kết nối mạng, chính handler vẫn phải tuân theo yêu cầu đồng thời và vòng đời phù hợp.

### 8.3. Không xem annotation là cơ chế phân quyền

Một chuỗi từ bên ngoài không nên cho phép gọi tùy ý phương thức Java. Registry theo danh sách provider là một **allowlist về khả năng điều phối**, nhưng **không thay thế kiểm tra xác thực và phân quyền**. Trước khi thực hiện action nhạy cảm cần kiểm tra người gọi có được phép thao tác với tài nguyên cụ thể hay không.

Không tự suy ra “có `@Action` nghĩa là an toàn cho mọi người dùng”; annotation có thể chỉ mô tả cách ánh xạ, không mô tả chính sách bảo mật.

### 8.4. Giữ phạm vi reflection có kiểm soát

Trong ứng dụng có Java Platform Module System (JPMS), truy cập reflection có thể bị giới hạn bởi khả năng nhìn thấy kiểu/phương thức và cấu hình `exports`/`opens` của module. Không nên dùng `setAccessible(true)` tràn lan để vượt qua giới hạn. Ví dụ dùng phương thức `public static` trong các lớp public được khai báo rõ, và bắt `IllegalAccessException` khi gọi để báo lỗi cụ thể.

### 8.5. Chọn khóa action ổn định

Không dùng tên phương thức phản chiếu như một giao thức công khai mặc định. Tên Java có thể thay đổi khi refactor, trong khi khóa `"order.create"` có thể được giữ ổn định cho sự kiện hoặc API. Hãy tài liệu hóa khóa, điều kiện đầu vào và điều kiện trả kết quả như một phần hợp đồng ứng dụng.

Nếu các khóa đi qua HTTP/message broker và được lưu dài hạn, cần tính đến quản lý phiên bản, tương thích dữ liệu và quy tắc xử lý action chưa biết.

## 9. Sai lầm thường gặp

| Sai lầm | Biểu hiện | Cách khắc phục |
| --- | --- | --- |
| Quên `@Retention(RUNTIME)` | `getAnnotation` trả `null` dù mã nguồn có annotation | Chọn retention cho runtime |
| Nghĩ Java tự tìm mọi provider | Action không xuất hiện trong registry | Đăng ký lớp hoặc tích hợp công cụ khám phá được hỗ trợ |
| Không kiểm tra chữ ký handler | Lỗi reflection chỉ xuất hiện khi gọi action | Xác minh chữ ký ngay lúc đăng ký |
| Dùng `put` ghi đè khóa trùng im lặng | Handler được gọi không như mong muốn | Phát hiện khóa trùng và fail fast |
| Phụ thuộc thứ tự `getDeclaredMethods()` | Kết quả thay đổi giữa môi trường | Dùng khóa xác định duy nhất; sắp xếp nếu cần hiển thị |
| Gọi reflection mỗi lần để tìm handler | Lặp chi phí quét và dễ thiếu kiểm soát | Dựng bảng đăng ký ở giai đoạn bootstrap |
| Dùng tên lớp/phương thức nhận từ người dùng làm đích reflection | Mở rộng quá mức khả năng gọi mã | Chỉ dispatch qua bảng đã kiểm soát |
| Coi map bất biến đồng nghĩa mọi action thread-safe | Race condition trong logic handler | Thiết kế handler theo quy tắc đồng thời riêng |
| Mong `@Inherited` tự lan xuống phương thức override | Không tìm thấy annotation | Quy định rõ logic tìm metadata ở phương thức cha nếu cần |

## 10. Bài tập và câu hỏi tự kiểm tra

### Bài 1: Vì sao action không được tìm thấy?

Giả sử đã viết:

```java
@Target(ElementType.METHOD)
@interface Command {
    String value();
}

class Commands {
    @Command("ping")
    public static String ping(String input) {
        return "pong";
    }
}
```

Khi gọi `Commands.class.getDeclaredMethod("ping", String.class).getAnnotation(Command.class)` lúc chạy, kết quả là gì?

**Đáp án:** `null`. Không khai báo `@Retention` thì retention mặc định là `CLASS`, không hiển thị cho Java reflection. Thêm `@Retention(RetentionPolicy.RUNTIME)` vào kiểu `Command` để đọc được metadata tại runtime.

### Bài 2: Hai phương thức có cùng khóa

Hai lớp provider khác nhau cùng có `@Action("order.create")`. Với chính sách trong `ActionRegistry` ở ví dụ, điều gì xảy ra?

**Đáp án:** Lúc dựng registry, `putIfAbsent` phát hiện khóa trùng và constructor ném `IllegalStateException`. Không có quy tắc ưu tiên dựa trên thứ tự quét; cần đổi khóa hoặc thiết kế một chính sách ghi đè được mô tả rõ.

### Bài 3: Sai hợp đồng phương thức

```java
@Action("order.summary")
public static int summary(String orderId) {
    return 10;
}
```

**Câu hỏi:** Vì sao phương thức này bị từ chối trong ví dụ?

**Đáp án:** Registrar đòi hỏi trả về `String`, nhưng phương thức trả về `int`. Với bài học, cách sửa là trả về `String` đúng nghĩa, hoặc thay đổi hợp đồng của registry và toàn bộ cách gọi nếu nghiệp vụ thực sự cần kiểu khác.

### Bài 4: Thiết kế cơ chế mở rộng

Ứng dụng muốn cho phép các plugin cung cấp hành vi mới, có dependency riêng và nạp theo cấu hình. Có nên thêm một chuỗi `Class.forName` từ yêu cầu của người dùng vào dispatcher không?

**Đáp án:** Không. Thiết kế một cơ chế tải provider đã được cấu hình/kiểm soát, chẳng hạn `ServiceLoader` kết hợp interface và quy tắc đăng ký, hoặc container. Sau khi xác minh, đưa các handler hợp lệ vào registry; dispatcher chỉ tra những khóa đã đăng ký và vẫn áp dụng phân quyền nghiệp vụ.

### Bài 5: Nâng cấp ví dụ

Hãy thêm một handler `@Action("order.status")` nhận ID đơn hàng và trả về chuỗi trạng thái. Xác nhận rằng:

1. Hợp đồng của phương thức là `public static String ...(String ...)`.
2. Lớp chứa phương thức nằm trong danh sách provider của constructor.
3. Không có provider nào khác dùng cùng khóa.
4. Registry tìm được action và dispatcher gọi thành công.
5. Action không tồn tại bị trả lỗi rõ ràng.

**Gợi ý:**

```java
@Action("order.status")
public static String status(String orderId) {
    if (orderId == null || orderId.isBlank()) {
        throw new IllegalArgumentException("orderId is required");
    }
    return "Status of " + orderId + ": NEW";
}
```

Hàm trên chỉ minh họa việc đăng ký. Ứng dụng thật cần đọc trạng thái từ nguồn dữ liệu đáng tin cậy và kiểm tra quyền truy cập vào đơn hàng.

## 11. Tài liệu tham khảo

- [Java SE 25 API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html), [RetentionPolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html) và [Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html): điều kiện sử dụng annotation trong runtime registry.
- [Java SE 25 API — AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): cách truy cập metadata annotation bằng reflection.
- [Java SE 25 API — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `getDeclaredMethods()`, `getMethods()` và giới hạn tra cứu phương thức.
- [Java SE 25 API — Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `invoke` và xử lý lỗi khi gọi phản chiếu.
- [Java SE 25 API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): các thao tác tra cứu và bản sao map không chỉnh sửa.
- [Java Language Specification — `9.7 Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): quy tắc ngôn ngữ cho annotation.

**Ghi nhớ:** Annotation cung cấp metadata; registrar chủ động đọc metadata, xác minh hợp đồng và tạo bảng ánh xạ; dispatcher chỉ gọi các handler đã được đăng ký. Thiết kế này rõ ràng khi giữ việc khám phá ở giai đoạn khởi tạo, kiểm tra lỗi sớm, dùng khóa ổn định và áp dụng quy tắc bảo mật/đồng thời trong mã xử lý thực tế.
