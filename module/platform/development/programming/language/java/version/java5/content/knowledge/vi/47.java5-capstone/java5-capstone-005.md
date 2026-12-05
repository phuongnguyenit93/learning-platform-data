# Kiểm tra cấu hình bằng annotation lúc chạy

## 1. Mục tiêu bài thực hành

Ứng dụng Java thường đọc cấu hình từ file properties, biến môi trường, tham số khởi chạy hoặc hệ thống quản lý cấu hình. Giá trị parse thành công chưa chắc hợp lệ: host có thể để trống, port nằm ngoài phạm vi, số worker bằng 0 hoặc thuộc tính bắt buộc bị thiếu.

Bài thực hành xây dựng bộ kiểm tra cấu hình lúc chạy bằng **annotation và reflection**. Ta gắn quy tắc lên getter của lớp cấu hình, sau đó dùng reflection đọc annotation, gọi getter và thu thập lỗi trước khi ứng dụng khởi động.

Kết quả mong muốn:

- Khai báo quy tắc ngay cạnh thuộc tính cấu hình.
- Chỉ xử lý annotation được giữ ở runtime.
- Kiểm tra chữ ký getter trước khi gọi reflection.
- Báo tất cả lỗi trong một lượt thay vì dừng ở lỗi đầu tiên.
- Không truy cập tùy tiện field private.
- Dùng cú pháp Java 5 và ghi rõ các giới hạn trên JDK hiện đại.

Bài thuộc chương **Thực hành tổng hợp** của module `JAVA_VERSION_JAVA5`. Generics, annotation và reflection là các nền tảng từ Java 5 vẫn còn được dùng trong thư viện, framework và ứng dụng Java hiện nay.

## 2. Kiến thức cần dùng

### 2.1. Annotation là metadata

Annotation mô tả thông tin bổ sung cho class, method, field, parameter hoặc các phần tử được Java cho phép. Annotation không tự chạy logic kiểm tra. Ứng dụng hoặc framework phải đọc metadata và thực hiện hành vi tương ứng.

Ví dụ một annotation đơn giản:

```java
public @interface Required {
}
```

Khai báo trên tạo ra một kiểu annotation. Khi gắn `@Required` lên method, compiler lưu metadata theo chính sách retention của annotation.

### 2.2. Retention quyết định annotation còn ở đâu

`RetentionPolicy` có ba giá trị:

| Retention | Vòng đời metadata | Đọc được bằng reflection runtime? |
| --- | --- | --- |
| `SOURCE` | Chỉ có trong source trong quá trình biên dịch | Không |
| `CLASS` | Được ghi trong class file | Không qua reflection thông thường |
| `RUNTIME` | Được giữ để JVM cung cấp cho reflection | Có |

Nếu mục tiêu là kiểm tra cấu hình lúc ứng dụng chạy, annotation phải khai báo `@Retention(RetentionPolicy.RUNTIME)`. Nếu bỏ `@Retention`, retention mặc định là `CLASS`, vì vậy bộ kiểm tra reflection không nhìn thấy annotation như mong đợi.

### 2.3. Target giới hạn vị trí được gắn annotation

`@Target` xác định annotation được phép đặt ở đâu. Trong bài này, quy tắc được đặt trên getter:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Required {
}
```

Dùng `ElementType.METHOD` giúp compiler từ chối việc gắn `@Required` nhầm lên class hoặc field. Với annotation khác, có thể chọn `FIELD`, `TYPE`, `PARAMETER` hoặc nhiều target nếu nghiệp vụ cần.

### 2.4. Reflection đọc annotation

Một đối tượng `Method` có thể truy vấn annotation bằng `getAnnotation`:

```java
Method method = target.getClass().getMethod("getHost");
Required required = method.getAnnotation(Required.class);

if (required != null) {
    System.out.println("Getter has @Required");
}
```

Reflection cho phép ứng dụng đọc metadata và gọi method khi chạy. Tuy nhiên, nó không thay thế kiểm tra kiểu ở compile time; bộ kiểm tra vẫn phải xác minh method có chữ ký phù hợp.

## 3. Thiết kế quy tắc cấu hình

Ta triển khai hai annotation để minh họa hai loại ràng buộc phổ biến.

### 3.1. @Required

`@Required` áp dụng cho getter trả về `String` và yêu cầu giá trị khác null, khác chuỗi rỗng sau khi trim.

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Required {
}
```

Annotation không cần thuộc tính vì quy tắc chỉ có một ý nghĩa cố định.

### 3.2. @IntRange

`@IntRange` mô tả khoảng hợp lệ cho giá trị nguyên:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface IntRange {
    long min();
    long max();
}
```

Sử dụng:

```java
@IntRange(min = 1, max = 65535)
public int getPort() {
    return port;
}
```

Giá trị annotation phải là biểu thức hằng hợp lệ theo quy tắc Java. Hai thuộc tính dùng kiểu `long` để biểu diễn khoảng rộng hơn `int`.

### 3.3. Vì sao gắn annotation trên getter?

Lớp cấu hình có thể giữ field ở chế độ private và cung cấp getter public. Bộ kiểm tra chỉ cần gọi getter mà không phải mở quyền truy cập field.

Cách này giúp giữ encapsulation, đặt quy tắc cạnh API đọc giá trị và tránh phụ thuộc vào `setAccessible(true)`. Annotation trên field cũng hợp lệ nếu khai báo target là `ElementType.FIELD`, nhưng khi đó việc đọc field private có thể cần reflective access sâu. Bài này chọn getter public để giảm phụ thuộc vào quyền truy cập nội bộ.

## 4. Mô hình lớp cấu hình

Giả sử ứng dụng có ba giá trị:

- `host`: tên máy chủ bắt buộc.
- `port`: cổng TCP từ 1 đến 65535.
- `workerCount`: số worker từ 1 đến 128.

Lớp cấu hình:

```java
public final class AppConfig {

    private final String host;
    private final int port;
    private final int workerCount;

    public AppConfig(
            String host,
            int port,
            int workerCount) {

        this.host = host;
        this.port = port;
        this.workerCount = workerCount;
    }

    @Required
    public String getHost() {
        return host;
    }

    @IntRange(min = 1, max = 65535)
    public int getPort() {
        return port;
    }

    @IntRange(min = 1, max = 128)
    public int getWorkerCount() {
        return workerCount;
    }
}
```

Constructor không tự kiểm tra dữ liệu để minh họa rằng validation là bước riêng. Trong ứng dụng thực tế, có thể tạo object từ cấu hình đã parse rồi gọi validator trước khi khởi tạo server hoặc thread pool.

Không đưa secret như password, token hoặc private key vào lỗi validation. Bộ kiểm tra chỉ cần báo tên thuộc tính và quy tắc vi phạm.

## 5. Xây dựng RuntimeConfigValidator

Bộ kiểm tra thực hiện các bước:

1. Nhận object cấu hình.
2. Lấy public method qua `Class.getMethods()`.
3. Tìm `@Required` và `@IntRange` trên từng method.
4. Kiểm tra method không có tham số và không phải static.
5. Kiểm tra kiểu trả về tương ứng với annotation.
6. Gọi getter bằng `Method.invoke`.
7. Đánh giá giá trị và thêm lỗi vào danh sách.
8. Trả về toàn bộ lỗi để caller quyết định có khởi động ứng dụng hay không.

### 5.1. Kiểm tra metadata trước khi invoke

Không phải method nào cũng là getter hợp lệ. Annotation có thể bị gắn nhầm lên method có tham số hoặc method trả về kiểu không tương thích.

Bộ kiểm tra quy định:

- Getter phải là public instance method.
- Getter không nhận tham số.
- `@Required` chỉ áp dụng cho getter trả về `String`.
- `@IntRange` chỉ áp dụng cho getter trả về `int`, `Integer`, `long` hoặc `Long`.
- `min` không được lớn hơn `max`.

Nếu metadata không hợp lệ, ghi lỗi khai báo annotation và bỏ qua việc invoke method đó. Như vậy có thể phân biệt lỗi định nghĩa quy tắc với lỗi giá trị cấu hình.

### 5.2. Cài đặt validator hoàn chỉnh

Ví dụ dưới đây đặt các kiểu trong một file để dễ chạy thử. Trong dự án thật, có thể tách annotation và validator thành các file riêng.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.List;

public final class RuntimeConfigValidationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Required {
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface IntRange {
        long min();
        long max();
    }

    public static final class AppConfig {

        private final String host;
        private final int port;
        private final int workerCount;

        public AppConfig(
                String host,
                int port,
                int workerCount) {

            this.host = host;
            this.port = port;
            this.workerCount = workerCount;
        }

        @Required
        public String getHost() {
            return host;
        }

        @IntRange(min = 1, max = 65535)
        public int getPort() {
            return port;
        }

        @IntRange(min = 1, max = 128)
        public int getWorkerCount() {
            return workerCount;
        }
    }

    public static final class RuntimeConfigValidator {

        public static List<String> validate(Object target) {
            if (target == null) {
                throw new IllegalArgumentException(
                        "Configuration object must not be null"
                );
            }

            List<String> errors = new ArrayList<String>();
            Method[] methods = target.getClass().getMethods();

            for (int i = 0; i < methods.length; i++) {
                Method method = methods[i];

                Required required =
                        method.getAnnotation(Required.class);

                IntRange range =
                        method.getAnnotation(IntRange.class);

                if (required == null && range == null) {
                    continue;
                }

                if (method.getParameterTypes().length != 0
                        || Modifier.isStatic(method.getModifiers())) {
                    errors.add(
                            method.getName()
                            + " must be a public instance getter "
                            + "without parameters"
                    );
                    continue;
                }

                if (required != null
                        && method.getReturnType() != String.class) {
                    errors.add(
                            method.getName()
                            + " uses @Required but does not return String"
                    );
                    continue;
                }

                if (range != null
                        && !isIntegralType(method.getReturnType())) {
                    errors.add(
                            method.getName()
                            + " uses @IntRange but has a non-integral type"
                    );
                    continue;
                }

                if (range != null && range.min() > range.max()) {
                    errors.add(
                            method.getName()
                            + " has invalid @IntRange metadata"
                    );
                    continue;
                }

                try {
                    Object value = method.invoke(
                            target,
                            new Object[0]
                    );

                    if (required != null) {
                        validateRequired(method, value, errors);
                    }

                    if (range != null) {
                        validateRange(method, value, range, errors);
                    }

                } catch (IllegalAccessException e) {
                    errors.add(
                            method.getName()
                            + " cannot be accessed by the validator"
                    );

                } catch (InvocationTargetException e) {
                    Throwable cause = e.getTargetException();

                    errors.add(
                            method.getName()
                            + " failed while reading configuration: "
                            + cause.getClass().getName()
                    );

                } catch (SecurityException e) {
                    errors.add(
                            method.getName()
                            + " is blocked by the runtime access policy"
                    );
                }
            }

            return errors;
        }

        private static boolean isIntegralType(Class<?> type) {
            return type == Integer.TYPE
                    || type == Integer.class
                    || type == Long.TYPE
                    || type == Long.class;
        }

        private static void validateRequired(
                Method method,
                Object value,
                List<String> errors) {

            if (value == null
                    || ((String) value).trim().length() == 0) {
                errors.add(
                        method.getName()
                        + " is required and must not be blank"
                );
            }
        }

        private static void validateRange(
                Method method,
                Object value,
                IntRange range,
                List<String> errors) {

            if (value == null) {
                errors.add(
                        method.getName()
                        + " must not be null"
                );
                return;
            }

            long number = ((Number) value).longValue();

            if (number < range.min() || number > range.max()) {
                errors.add(
                        method.getName()
                        + " must be between "
                        + range.min()
                        + " and "
                        + range.max()
                );
            }
        }
    }

    public static void main(String[] args) {
        AppConfig config = new AppConfig(
                " ",
                70000,
                0
        );

        List<String> errors =
                RuntimeConfigValidator.validate(config);

        if (errors.isEmpty()) {
            System.out.println("Configuration is valid");
        } else {
            System.out.println("Configuration is invalid:");

            for (int i = 0; i < errors.size(); i++) {
                System.out.println("- " + errors.get(i));
            }
        }
    }
}
```

Kết quả dự kiến:

```text
Configuration is invalid:
- getHost is required and must not be blank
- getPort must be between 1 and 65535
- getWorkerCount must be between 1 and 128
```

Ví dụ dùng `getMethods()` nên chỉ quét public method, bao gồm method public được kế thừa. Không cần mở quyền truy cập field private. Nếu getter ném exception, `Method.invoke` bọc nguyên nhân trong `InvocationTargetException`; validator ghi loại exception mà không in giá trị cấu hình nhạy cảm.

Với cấu hình hợp lệ, chẳng hạn host là `api.internal`, port là `443` và worker count là `16`, validator trả về danh sách lỗi rỗng. Quy tắc `@Required` trong ví dụ chỉ kiểm tra null và chuỗi trắng; nó không xác minh DNS, khả năng kết nối tới host hoặc quyền sử dụng port. Các kiểm tra môi trường đó thuộc bước health check hoặc validation nghiệp vụ riêng.

## 6. Cách chạy validation trong vòng đời ứng dụng

Validation nên chạy sau khi parse cấu hình và trước khi tạo tài nguyên phụ thuộc vào cấu hình.

Luồng khởi động:

```mermaid
flowchart TD
    A["Đọc nguồn cấu hình"] --> B["Parse thành AppConfig"]
    B --> C["RuntimeConfigValidator.validate"]
    C --> D{"Có lỗi?"}
    D -->|"Có"| E["Ghi lỗi đã làm sạch và dừng startup"]
    D -->|"Không"| F["Khởi tạo server / executor / client"]
    F --> G["Ứng dụng sẵn sàng"]
```

Ví dụ caller fail-fast:

```java
AppConfig config = loadConfiguration();

List<String> errors =
        RuntimeConfigValidationDemo.RuntimeConfigValidator
                .validate(config);

if (!errors.isEmpty()) {
    StringBuffer message =
            new StringBuffer("Invalid application configuration:");

    for (int i = 0; i < errors.size(); i++) {
        message.append("\n - ");
        message.append(errors.get(i));
    }

    throw new IllegalArgumentException(message.toString());
}

// Chỉ tạo tài nguyên sau khi cấu hình hợp lệ.
startServer(config);
```

Không chờ tới lúc request đầu tiên mới phát hiện port sai hoặc host trống. Fail-fast ở startup giúp lỗi cấu hình được phát hiện sớm và không để process ở trạng thái nửa khởi tạo.

Nếu cấu hình có thể reload khi ứng dụng đang chạy, tạo snapshot cấu hình mới, validate toàn bộ snapshot rồi mới thay thế cấu hình hiện tại. Không cập nhật từng field rời rạc khiến thread khác nhìn thấy trạng thái pha trộn.

## 7. Annotation không tự bảo đảm dữ liệu hợp lệ

Annotation chỉ mô tả quy tắc. Nếu không có code đọc annotation và gọi validator, giá trị sai vẫn có thể được sử dụng.

Các điểm cần nhớ:

- Annotation không tự gọi khi object được tạo.
- Constructor không tự chạy validator chỉ vì getter có annotation.
- Không phải mọi framework đều hiểu annotation tự định nghĩa.
- Phải gọi validator ở đúng ranh giới nhận cấu hình.
- Không để code tạo resource bỏ qua bước validation.

Trong hệ thống lớn, có thể tích hợp validator vào factory hoặc configuration bootstrap để mọi đường tạo cấu hình đều đi qua cùng một điểm kiểm tra.

## 8. @Inherited và giới hạn kế thừa annotation

`@Inherited` chỉ ảnh hưởng tới annotation đặt trên class và được truy vấn qua cơ chế annotation của class. Nó không làm annotation trên method hoặc field tự động được kế thừa khi subclass override method.

Ví dụ:

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface ValidatedConfig {
}
```

Nếu đặt `@Inherited` trên annotation có `@Target(ElementType.METHOD)` thì nó không làm annotation method trở thành annotation được kế thừa. Khi subclass override getter, annotation cần được đặt lại trên method override nếu validator dựa vào method đó.

Thiết kế validator nên xác định rõ chính sách:

- Chỉ đọc annotation trên public method thực tế mà `getMethods()` trả về.
- Hoặc chủ động duyệt từng lớp trong hierarchy bằng `getDeclaredMethods()` và quy định cách xử lý method override.
- Không trộn hai chính sách mà không có quy tắc ưu tiên.

Với bài thực hành này, validator dùng public method và không tự suy diễn annotation từ method bị override.

## 9. Mở rộng quy tắc theo nhu cầu

Khi hệ thống có thêm yêu cầu, có thể mở rộng bằng annotation riêng. Không nên tạo một annotation tổng quát với quá nhiều thuộc tính tùy chọn nếu mỗi quy tắc có ý nghĩa khác nhau.

| Annotation | Quy tắc ví dụ | Kiểu dữ liệu |
| --- | --- | --- |
| `@Pattern` | Giá trị khớp regular expression | String |
| `@AllowedValues` | Giá trị thuộc tập được phép | String hoặc enum |
| `@Positive` | Số lớn hơn 0 | Kiểu số |
| `@MaxLength` | Độ dài không vượt giới hạn | String, collection |
| `@NotNull` | Giá trị không null | Reference type |

Mỗi annotation cần xác định retention, target, kiểu method được phép và cách báo lỗi. Nếu một quy tắc cần so sánh nhiều thuộc tính, validator có thể nhận thêm context thay vì cố nhồi toàn bộ logic vào một annotation đơn lẻ.

### 9.1. Kiểm tra chuỗi bằng Pattern

Ví dụ annotation cho định dạng tên môi trường:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Matches {
    String value();
}
```

Validator có thể dùng `java.util.regex.Pattern` để biên dịch biểu thức và kiểm tra chuỗi. Trong hệ thống thực tế, biên dịch pattern một lần khi tạo metadata validator, không biên dịch lại cho từng object.

Không cho phép cấu hình không tin cậy cung cấp regex phức tạp mà không có giới hạn; một biểu thức có backtracking nặng có thể tiêu tốn CPU.

### 9.2. Kiểm tra tập giá trị

Với thuộc tính như môi trường triển khai, enum thường phù hợp hơn chuỗi tùy ý:

```java
public enum Environment {
    DEVELOPMENT,
    STAGING,
    PRODUCTION
}
```

Getter trả enum có thể được validator kiểm tra null hoặc tập giá trị cho phép. Enum và annotation đều là tính năng Java 5, hữu ích để biểu diễn cấu hình có miền giá trị hữu hạn.

## 10. Hiệu năng và cache metadata

Reflection có chi phí, nhưng validation cấu hình thường chạy ở startup hoặc lúc reload chứ không phải trên từng request. Với phần lớn ứng dụng, quét một lần khi khởi tạo là đủ.

Nếu cần tối ưu:

1. Quét method và đọc annotation một lần cho mỗi loại config.
2. Tạo descriptor bất biến chứa Method và quy tắc.
3. Tái sử dụng descriptor khi validate nhiều snapshot cùng kiểu.
4. Không gọi validator lặp lại trong hot path của request.
5. Đo bằng workload thực tế trước khi thêm cache phức tạp.

Khi ứng dụng hỗ trợ plugin hoặc class loader có vòng đời ngắn, cache static giữ mạnh đối tượng `Class` hoặc `Method` có thể giữ luôn class loader và ngăn unload. Cache phải có lifecycle rõ ràng và được xóa khi plugin dừng. Không xây dựng cache toàn cục không giới hạn chỉ để tiết kiệm một lần quét method.

## 11. An toàn khi dùng reflection trên JDK hiện đại

Ví dụ dùng public getter và `getMethods()` để tránh truy cập sâu vào field private. Trên JDK 9+, module system có thể giới hạn reflective access giữa các module.

Các nguyên tắc:

- Chỉ quét class cấu hình mà ứng dụng tin cậy.
- Chỉ gọi method đã được allowlist hoặc có annotation hợp lệ.
- Không dùng `setAccessible(true)` như cách vượt mọi ranh giới module.
- Với named module, bảo đảm package chứa API được export phù hợp nếu validator nằm ở module khác.
- Không invoke method tùy ý trên object do người dùng không tin cậy cung cấp.
- Không đưa password, token hoặc dữ liệu nhạy cảm vào error message.
- Không coi validation cấu hình là cơ chế phân quyền.

Annotation không phải ranh giới bảo mật. Một attacker có thể bỏ qua validator nếu ứng dụng cho phép đường khởi tạo khác hoặc sửa dữ liệu sau khi validate. Cấu hình nhạy cảm vẫn cần kiểm soát nguồn, quyền truy cập và vòng đời.

## 12. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Quên `@Retention(RUNTIME)` | Reflection không thấy annotation | Khai báo retention runtime |
| Dùng `RetentionPolicy.CLASS` cho runtime validator | Metadata không có qua reflection thông thường | Chọn RUNTIME |
| Gắn annotation lên sai element | Compiler từ chối hoặc validator không tìm thấy | Khai báo và dùng `@Target` nhất quán |
| Nghĩ annotation tự chạy | Không có validation thực tế | Viết code đọc annotation và gọi validator |
| Không kiểm tra chữ ký getter | ClassCastException hoặc lỗi invoke | Kiểm tra parameter và return type trước |
| Dùng `getDeclaredMethods()` nhưng quên superclass | Bỏ sót getter kế thừa | Chọn rõ getMethods hoặc duyệt hierarchy |
| Nghĩ `@Inherited` áp dụng cho method | Mất quy tắc khi override | Đặt annotation trên override hoặc tự định nghĩa chính sách |
| Dùng `setAccessible(true)` tùy tiện | Vướng module encapsulation và tăng quyền không cần thiết | Dùng public API |
| Chỉ báo lỗi đầu tiên | Người vận hành phải sửa nhiều vòng | Thu thập tất cả lỗi độc lập |
| Ghi giá trị secret vào lỗi | Lộ credential trong log | Chỉ ghi tên thuộc tính và quy tắc |
| Validate sau khi tạo thread pool/server | Tài nguyên đã được tạo với cấu hình sai | Validate trước khi khởi tạo |
| Cache Method/Class toàn cục không giới hạn | Có thể giữ plugin class loader | Quản lý cache theo lifecycle |
| Dùng regex không giới hạn | Có thể gây tiêu tốn CPU | Giới hạn pattern và đo thời gian xử lý |
| Coi validation là authorization | Cấp quyền sai | Dùng policy bảo mật riêng |

## 13. Checklist hoàn thành bài thực hành

- Annotation có `@Retention(RetentionPolicy.RUNTIME)` chưa?
- `@Target` có giới hạn đúng vị trí getter chưa?
- Quy tắc có mô tả rõ kiểu dữ liệu và điều kiện hợp lệ không?
- Validator có kiểm tra chữ ký method trước khi invoke không?
- Getter có public và không tham số không?
- Có xử lý null, chuỗi rỗng và wrapper null không?
- Có thu thập nhiều lỗi trong một lượt không?
- Có phân biệt lỗi metadata annotation với lỗi giá trị cấu hình không?
- Có xử lý `InvocationTargetException` mà không lộ secret không?
- Validation chạy trước khi tạo resource không?
- Có chính sách rõ ràng với method override và annotation kế thừa không?
- Cache reflection có vòng đời phù hợp với class loader không?
- Có tránh `setAccessible(true)` khi không cần không?
- Cấu hình reload có validate snapshot trước khi áp dụng không?

## 14. Bài tập tự kiểm tra

1. Vì sao runtime validator cần RetentionPolicy.RUNTIME?
2. Nếu bỏ @Retention, retention mặc định là gì?
3. @Target(ElementType.METHOD) có tác dụng gì?
4. Annotation có tự thực hiện kiểm tra dữ liệu không?
5. Method.getAnnotation() trả về gì khi method không có annotation?
6. Vì sao bài này đặt annotation trên getter public?
7. Class.getMethods() khác getDeclaredMethods() thế nào?
8. Vì sao cần kiểm tra return type trước khi gọi Method.invoke()?
9. InvocationTargetException biểu thị điều gì?
10. Vì sao validator nên trả về nhiều lỗi thay vì dừng ở lỗi đầu tiên?
11. @Inherited có tự áp dụng cho annotation trên method không?
12. Vì sao không nên dùng setAccessible(true) tùy tiện?
13. Validation cấu hình nên chạy ở giai đoạn nào?
14. Vì sao không nên log giá trị password trong lỗi validation?
15. Cache Method toàn cục có thể ảnh hưởng class unloading thế nào?
16. Khi reload cấu hình, vì sao nên validate snapshot trước khi thay thế?
17. Annotation runtime khác compile-time annotation processing ở điểm nào?
18. Vì sao validation không thay thế authorization?

**Gợi ý đáp án:**

1. Để JVM giữ metadata cho reflection.
2. CLASS.
3. Giới hạn annotation chỉ được gắn lên method.
4. Không; ứng dụng/framework phải đọc annotation và thực hiện logic.
5. null.
6. Để đọc giá trị qua API công khai mà không mở field private.
7. getMethods() trả public method kể cả inherited; getDeclaredMethods() trả method khai báo trực tiếp trong class.
8. Để tránh gọi sai kiểu hoặc method không đáp ứng hợp đồng validator.
9. Getter được gọi bằng reflection đã ném exception.
10. Để người vận hành sửa nhiều lỗi trong một lần.
11. Không; @Inherited chỉ ảnh hưởng annotation trên class.
12. Vì có thể vi phạm module access và mở quyền không cần thiết.
13. Sau parse và trước khi tạo tài nguyên phụ thuộc.
14. Vì log có thể được nhiều người hoặc hệ thống khác truy cập.
15. Tham chiếu Method có thể giữ Class và class loader.
16. Để tránh ứng dụng nhìn thấy cấu hình mới chỉ được áp dụng một phần hoặc không hợp lệ.
17. Runtime reflection đọc metadata khi chạy; compile-time processing xử lý annotation trong quá trình build.
18. Validation kiểm tra tính hợp lệ dữ liệu; authorization quyết định chủ thể được phép làm gì.

## 15. Tài liệu tham khảo

- [Java SE API — Annotation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Annotation.html): mô hình annotation trong Java.
- [Java SE API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html): chính sách retention.
- [Java SE API — Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html): vị trí được phép gắn annotation.
- [Java SE API — Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): đọc annotation, chữ ký method và invoke.
- [Java SE API — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): truy vấn method và reflection.
- [Java Language Specification — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html): khai báo annotation interface và quy tắc annotation.
- [Java Platform Module System](https://openjdk.org/projects/jigsaw/spec/): module readability, exports, opens và reflective access trên JDK 9+.

**Ghi nhớ:** Annotation runtime chỉ cung cấp metadata; validator phải đọc metadata, kiểm tra chữ ký getter, lấy giá trị và áp dụng quy tắc. Chạy validation trước khi ứng dụng tạo tài nguyên, thu thập lỗi rõ ràng, giữ dữ liệu nhạy cảm khỏi log và quản lý reflection cache theo vòng đời class loader.
