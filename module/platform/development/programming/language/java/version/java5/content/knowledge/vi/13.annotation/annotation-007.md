# `@Retention` với `SOURCE`, `CLASS` và `RUNTIME`

Annotation là cách gắn **metadata có cấu trúc** lên lớp, phương thức, trường, tham số hoặc những vị trí khác trong mã Java. Từ Java 5, Java có cú pháp annotation và các meta-annotation như `@Retention`, `@Target`. Chúng vẫn là nền tảng của các công cụ phân tích mã, annotation processor, thư viện kiểm thử và nhiều framework Java hiện đại.

Một annotation có thể được sử dụng khi **biên dịch**, được **lưu trong tệp `.class`**, hoặc được **truy cập qua reflection ở thời điểm chạy**. Ba nhu cầu này không giống nhau. `@Retention` xác định annotation được giữ lại đến giai đoạn nào; lựa chọn sai có thể khiến công cụ cần metadata không nhìn thấy annotation, hoặc khiến chương trình giả định nhầm rằng reflection sẽ đọc được mọi annotation.

**Mục tiêu:** hiểu chính xác ba giá trị `RetentionPolicy.SOURCE`, `RetentionPolicy.CLASS` và `RetentionPolicy.RUNTIME`; viết và sử dụng annotation theo đúng mục đích; biết cách quan sát metadata trong class file và qua reflection; nhận diện các giới hạn thường gặp.

> Bài tập trung vào cơ chế annotation có từ Java 5 và vẫn áp dụng trong Java hiện đại. Các ví dụ sử dụng thư viện chuẩn; một số API hỗ trợ như `Class.getDeclaredAnnotation` (Java 8) được chỉ rõ trong phần giải thích kế thừa.

## 1. `@Retention` điều khiển điều gì?

`java.lang.annotation.Retention` là một **meta-annotation**: annotation dùng để khai báo đặc điểm của **một kiểu annotation khác**.

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface RuntimeLabel {
    String value();
}
```

Trong đó:

- `@interface RuntimeLabel` khai báo kiểu annotation `RuntimeLabel`.
- `@Retention(...)` quy định thời gian lưu giữ metadata của những lần sử dụng `@RuntimeLabel`.
- `RetentionPolicy` là enum trong gói `java.lang.annotation`, với ba giá trị `SOURCE`, `CLASS`, `RUNTIME`.

Không nhầm meta-annotation `@Retention` với một annotation nghiệp vụ đặt trên lớp đang xử lý:

```java
@RuntimeLabel("order-service")
class OrderService {
}
```

`@Retention` đặt trên phần **định nghĩa annotation**; `@RuntimeLabel` đặt trên phần **sử dụng annotation**. Không cần lặp lại `@Retention` tại mỗi nơi sử dụng.

### Bảng so sánh ba chính sách

| Chính sách | Có trong mã nguồn | Được lưu vào `.class` do compiler tạo? | Có thể đọc bằng core reflection ở runtime? | Nhu cầu tiêu biểu |
| --- | --- | --- | --- | --- |
| `SOURCE` | Có | Không | Không | Chỉ thị cho compiler, annotation processor hoặc công cụ phân tích source |
| `CLASS` | Có | Có, dưới dạng metadata không hiển thị cho reflection thông thường | Không | Công cụ phân tích/chỉnh sửa bytecode, metadata cần tồn tại trong class file |
| `RUNTIME` | Có | Có, dưới dạng metadata được đánh dấu hiển thị tại runtime | Có, nếu loại phần tử và API reflection hỗ trợ | Framework hoặc chương trình đọc metadata trong lúc chạy |

**Quy tắc chọn đơn giản:** đặt câu hỏi **“Ai cần đọc annotation và đọc ở giai đoạn nào?”**. Chọn `SOURCE` cho nhu cầu chỉ ở lúc biên dịch, `CLASS` cho công cụ cần class file, và `RUNTIME` khi chương trình phải dùng reflection lúc chạy.

Nếu **không viết `@Retention`**, mặc định là **`RetentionPolicy.CLASS`**. Đây là mặc định của ngôn ngữ Java, không phụ thuộc framework hoặc phiên bản JDK.

```java
// Tương đương về chính sách retention:
@interface FirstMarker {
}

@Retention(RetentionPolicy.CLASS)
@interface SecondMarker {
}
```

Hai annotation có tên và kiểu khác nhau, nhưng đều có chính sách retention là `CLASS`.

## 2. `RetentionPolicy.SOURCE`: chỉ cần tại thời điểm biên dịch

`SOURCE` nghĩa là annotation được compiler nhận diện trong quá trình xử lý nguồn nhưng **không được ghi vào class file đầu ra**.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
@interface ReviewRequired {
    String ticket();
}

@ReviewRequired(ticket = "OPS-123")
class PaymentService {
}
```

Một công cụ annotation processing được cấu hình cho quá trình biên dịch có thể đọc `ReviewRequired` và trường `ticket` khi xử lý `PaymentService` từ mã nguồn. Sau khi biên dịch, annotation này **không còn trong `PaymentService.class`**, nên việc quét class file hoặc gọi reflection ở runtime không tìm thấy nó.

Trong JDK, các ví dụ quen thuộc cho chính sách `SOURCE` gồm `@Override` và `@SuppressWarnings`:

```java
class Parent {
    void execute() {
    }
}

class Child extends Parent {
    @Override
    void execute() {
        // Compiler kiểm tra phương thức đang override/implement hợp lệ.
    }
}
```

`@Override` hữu ích để compiler kiểm tra lỗi khai báo, nhưng phần lớn ứng dụng không cần tìm `@Override` khi đang chạy. Tương tự, `@SuppressWarnings` được compiler dùng để điều chỉnh cảnh báo liên quan mã nguồn.

**Lưu ý:** `@Retention(SOURCE)` tự nó không tạo ra một annotation processor, không sinh mã và không thực thi quy tắc nghiệp vụ. Muốn có hành vi tùy chỉnh, phải có compiler/plugin/processor đọc annotation tương ứng và được cấu hình chạy trong quá trình build.

### Khi nào SOURCE phù hợp?

- Một quy tắc kiểm tra hoặc công cụ sinh mã chỉ cần annotation trong lúc compile.
- Metadata không cần tồn tại trong artifact triển khai.
- Không có framework runtime nào cần truy vấn annotation đó.

Nếu processor phải xử lý lại **thư viện đã biên dịch** chỉ từ các tệp `.class`, `SOURCE` không phù hợp vì metadata đã biến mất ở ranh giới biên dịch.

## 3. `RetentionPolicy.CLASS`: còn trong bytecode, không hiện qua reflection thường

`CLASS` yêu cầu compiler giữ annotation trong **class file**, nhưng không yêu cầu JVM cung cấp nó qua cơ chế reflection đọc annotation. Theo cách ghi class file tiêu chuẩn, đây là metadata kiểu **runtime-invisible annotation**.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
@interface BuildTag {
    String value();
}

@BuildTag("batch-processor")
class BatchProcessor {
}
```

Khi biên dịch, dữ liệu `BuildTag` được lưu trong `BatchProcessor.class`. Một công cụ đọc class file (ví dụ công cụ phân tích bytecode) có thể tra cứu metadata đó mà không cần chạy lớp `BatchProcessor`.

Tuy nhiên, nếu chương trình viết:

```java
System.out.println(
        BatchProcessor.class.isAnnotationPresent(BuildTag.class)
); // false
```

thì kết quả là `false`: core reflection không trả về annotation có retention `CLASS`. Việc class file có metadata **không đồng nghĩa** API `Class.getAnnotation(...)` có thể đọc nó.

### Khi nào CLASS phù hợp?

- Công cụ cần phân tích hoặc biến đổi class file sau khi code đã compile.
- Một bước xử lý build cần thông tin còn lại trong bytecode.
- Không muốn định nghĩa annotation như một hợp đồng phải phản chiếu qua reflection ở runtime.

`CLASS` cũng là chính sách mặc định nếu không có `@Retention`. Vì thế, một lỗi hay gặp là định nghĩa annotation cho framework runtime nhưng quên khai báo `RUNTIME`.

**Không nên xem `CLASS` là biện pháp giữ bí mật metadata.** Tệp `.class` trong JAR vẫn có thể được đọc bằng công cụ phân tích bytecode. Tuy vậy, ngay cả với `RUNTIME`, annotation cũng không phải nơi lưu mật khẩu, token hoặc dữ liệu nhạy cảm.

## 4. `RetentionPolicy.RUNTIME`: có thể đọc trong lúc ứng dụng chạy

`RUNTIME` yêu cầu compiler lưu annotation vào class file dưới dạng metadata **runtime-visible**. Với annotation gắn trên các phần tử phù hợp, Java cung cấp API reflection để đọc nó.

Ví dụ định nghĩa annotation cho phương thức xử lý nghiệp vụ:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface ActionName {
    String value();
}
```

Sử dụng trên một phương thức:

```java
class OrderActions {
    @ActionName("approve")
    public void approve() {
    }
}
```

Đọc annotation bằng reflection:

```java
import java.lang.reflect.Method;

class ActionReader {
    public static void main(String[] args) throws NoSuchMethodException {
        Method method = OrderActions.class.getMethod("approve");
        ActionName annotation = method.getAnnotation(ActionName.class);

        if (annotation != null) {
            System.out.println(annotation.value()); // approve
        }
    }
}
```

Ở ví dụ này, `@Target(ElementType.METHOD)` quy định annotation có thể đặt lên **phương thức**, còn `@Retention(RetentionPolicy.RUNTIME)` cho phép chương trình đọc metadata của phương thức bằng reflection.

Không nên nghĩ một annotation có `RUNTIME` tự động khiến mã thực thi trước/sau phương thức. `@ActionName` chỉ cung cấp metadata; muốn thay đổi luồng xử lý phải có chương trình hoặc framework **chủ động tìm và diễn giải** metadata đó.

### Khi nào RUNTIME phù hợp?

- Framework kiểm tra annotation để cấu hình route, dependency injection, validation hoặc test discovery.
- Thư viện cần đọc metadata của lớp, phương thức, trường hoặc tham số lúc chạy.
- Tính năng phụ thuộc `getAnnotation`, `getDeclaredAnnotations`, `isAnnotationPresent` hay API reflection phù hợp.

Thêm `RUNTIME` có thể làm metadata có mặt trong class file và được tải khi cần. Nó **không có nghĩa** mỗi lần gọi phương thức được annotate đều phải chạy reflection hoặc có một overhead cố định; chi phí thực tế phụ thuộc cách chương trình/framework truy cập và cache metadata.

## 5. Thử nghiệm hoàn chỉnh: ba annotation trên cùng một lớp

Có thể đặt các annotation với retention khác nhau lên **cùng một lớp** để so sánh trực tiếp. Ví dụ sau là một tệp `RetentionDemo.java` độc lập:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
@interface SourceOnly {
}

@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
@interface ClassOnly {
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface RuntimeVisible {
    String value();
}

@SourceOnly
@ClassOnly
@RuntimeVisible("orders")
class OrderService {
}

public class RetentionDemo {
    public static void main(String[] args) {
        Class<OrderService> type = OrderService.class;

        System.out.println(type.isAnnotationPresent(SourceOnly.class));
        System.out.println(type.isAnnotationPresent(ClassOnly.class));
        System.out.println(type.isAnnotationPresent(RuntimeVisible.class));

        RuntimeVisible metadata = type.getAnnotation(RuntimeVisible.class);
        System.out.println(metadata.value());
    }
}
```

**Kết quả mong đợi:**

```text
false
false
true
orders
```

Tại sao hai dòng đầu là `false`? Vì `Class.isAnnotationPresent(...)` dùng reflection lúc runtime. `SOURCE` không còn trong class file; `CLASS` có thể còn trong class file nhưng không được hiển thị qua API này. Chỉ `RuntimeVisible` có retention `RUNTIME`.

### Quan sát metadata bằng `javap`

Với JDK có sẵn `javac` và `javap`, có thể tự khảo sát:

```bash
javac -encoding UTF-8 RetentionDemo.java
javap -v OrderService
java RetentionDemo
```

Trong kết quả `javap -v`, tìm các nhóm thông tin sau:

| Annotation trên `OrderService` | Khi xem class file `OrderService.class` |
| --- | --- |
| `@SourceOnly` | Không có metadata annotation này |
| `@ClassOnly` | Có thể quan sát dưới `RuntimeInvisibleAnnotations` |
| `@RuntimeVisible` | Có thể quan sát dưới `RuntimeVisibleAnnotations` |

Các tên thuộc tính `RuntimeInvisibleAnnotations` và `RuntimeVisibleAnnotations` là thuật ngữ của định dạng class file. **“Runtime invisible” không có nghĩa “được mã hóa” hoặc “không ai đọc được”**; đó là metadata không được JVM cung cấp qua core reflection theo hợp đồng của `CLASS`.

Ví dụ biên dịch trên môi trường thực tế còn phụ thuộc công cụ, phiên bản JDK và cấu hình compiler, nhưng bản chất ba mức retention không thay đổi.

## 6. `@Retention` và `@Target` giải quyết hai câu hỏi khác nhau

Hai meta-annotation này thường đi cùng nhau nhưng không thay thế nhau:

- `@Target` trả lời: **annotation được phép đặt ở đâu?**
- `@Retention` trả lời: **annotation còn tồn tại đến giai đoạn nào?**

Ví dụ:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target({ElementType.FIELD, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@interface PublicLabel {
    String value();
}
```

`@PublicLabel` được dùng trên **trường** hoặc **phương thức** và được giữ lại ở runtime; không thể đặt trực tiếp lên lớp vì `ElementType.TYPE` không có trong `@Target`.

Ví dụ sử dụng:

```java
class CustomerRecord {
    @PublicLabel("customer_name")
    private String name;

    @PublicLabel("current-name")
    public String getName() {
        return name;
    }
}
```

Đọc annotation trên trường:

```java
import java.lang.reflect.Field;

class FieldReader {
    public static void main(String[] args) throws NoSuchFieldException {
        Field field = CustomerRecord.class.getDeclaredField("name");
        PublicLabel label = field.getAnnotation(PublicLabel.class);
        System.out.println(label.value()); // customer_name
    }
}
```

Không cần gọi `setAccessible(true)` chỉ để đọc metadata annotation của một `Field` đã lấy được bằng reflection. Tuy nhiên, việc **truy cập giá trị của trường private** là một hoạt động khác và phải tôn trọng các quy tắc truy cập.

**Đừng suy luận:** vì annotation có `RUNTIME` nên mọi API `Class.getAnnotation(...)` sẽ tìm thấy nó. Annotation đặt trên **field** phải đọc từ `Field`; đặt trên **method** phải đọc từ `Method`; đặt trên **parameter** phải dùng API phản ánh tham số tương ứng. Các annotation đặt lên vị trí **type use** có API reflection riêng như `AnnotatedType` trên JDK hiện đại.

Một trường hợp giới hạn khác là annotation khai báo trên **biến cục bộ**: việc có `RUNTIME` không tạo ra API core reflection thông thường để lấy annotation khai báo của biến cục bộ sau biên dịch. Vì vậy chọn retention dựa trên cả nơi sử dụng và phương thức đọc metadata.

## 7. `@Inherited` và reflection: hai khái niệm khác nhau

`@Retention(RUNTIME)` cho phép đọc annotation bằng reflection; nó **không tự động làm annotation được kế thừa** bởi lớp con.

Nếu muốn Java reflection xem một annotation trên **khai báo lớp cha** là hiện diện khi hỏi lớp con, có thể dùng `@Inherited`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Audited {
}

@Audited
class BaseService {
}

class ChildService extends BaseService {
}

class InheritanceDemo {
    public static void main(String[] args) {
        System.out.println(
            ChildService.class.isAnnotationPresent(Audited.class)
        ); // true

        System.out.println(
            ChildService.class.getDeclaredAnnotation(Audited.class)
        ); // null
    }
}
```

Vì `@Audited` được khai báo trực tiếp trên `BaseService`, `getDeclaredAnnotation` của `ChildService` không tìm thấy annotation đó. Nhưng `isAnnotationPresent` có thể báo `true` nhờ ngữ nghĩa `@Inherited` khi truy vấn qua `Class`.

`Class.getDeclaredAnnotation(Class)` được bổ sung trong Java 8. Khi làm việc với mã Java 5, có thể quan sát các annotation khai báo trực tiếp bằng `getDeclaredAnnotations()` và duyệt mảng kết quả.

Giới hạn quan trọng: `@Inherited` chỉ áp dụng cho cơ chế tìm annotation trên **lớp con trong chuỗi kế thừa class**. Nó **không** đồng nghĩa annotation trên interface hoặc phương thức bị override sẽ tự động được kế thừa theo cùng cách.

Điểm cần nhớ ở đây là `@Retention` trả lời **“có thể còn đọc được không?”**, còn `@Inherited` trả lời một phần của câu hỏi **“khi truy vấn một lớp con, reflection có tính annotation từ lớp cha không?”**.

## 8. Chọn retention cho công cụ và framework

| Bối cảnh | Chính sách thường phù hợp | Vì sao |
| --- | --- | --- |
| Chỉ thị cho compiler hoặc processor xử lý mã nguồn | `SOURCE` | Không cần mang metadata sang class file |
| Đánh dấu lớp cho bước phân tích/chỉnh sửa bytecode | `CLASS` | Dữ liệu nằm trong class file nhưng không cần reflection |
| Đánh dấu phương thức để framework quét bằng reflection | `RUNTIME` | Framework cần metadata khi ứng dụng đang chạy |
| Metadata cần được compiler và runtime đọc | `RUNTIME` | Vẫn có trong source/build và tồn tại ở runtime |
| Một marker chỉ dùng trong build, không có consumer đọc class file | Thường là `SOURCE` | Tránh giữ metadata không cần thiết |
| Không xác định consumer hoặc giai đoạn đọc | Cần làm rõ hợp đồng trước khi chọn | Không nên chọn `RUNTIME` theo thói quen |

Một số thư viện hoặc framework có cơ chế phân tích class file lúc khởi động, trong bước build, hoặc trong công đoạn tạo metadata. Chúng có thể có quy tắc riêng về annotation cần giữ ở `CLASS` hay `RUNTIME`. Vì vậy khi dùng annotation do framework cung cấp, phải tuân thủ hợp đồng của annotation/framework đó; không tự đổi retention của một annotation tùy chỉnh nếu consumer chưa được kiểm tra.

**Ví dụ tình huống:** một thư viện muốn tìm các phương thức có `@ActionName` lúc runtime bằng `Method.getAnnotation(...)`. Nếu ai đó sửa định nghĩa thành `@Retention(CLASS)`, source code dùng `@ActionName` có thể vẫn biên dịch, nhưng consumer runtime sẽ không tìm được metadata. Đây là lỗi thiết kế hợp đồng, không phải lỗi ở cú pháp sử dụng annotation.

### Thay đổi retention sau khi đã biên dịch

Retention được compiler sử dụng **khi biên dịch các chỗ dùng annotation**. Nếu đổi `@Retention(CLASS)` thành `@Retention(RUNTIME)` trong định nghĩa annotation, các class file đã được build trước đó **không tự được viết lại** để chuyển metadata từ runtime-invisible sang runtime-visible. Cần build lại các lớp đã được annotate trước khi kỳ vọng reflection nhìn thấy annotation.

Tương tự, muốn bỏ metadata `RUNTIME` khỏi artifact đã phát hành, phải build lại những class file liên quan. Thay đổi mã nguồn annotation không tác động ngược tới các JAR đã biên dịch.

## 9. Lỗi thường gặp

| Lỗi | Biểu hiện | Cách khắc phục |
| --- | --- | --- |
| Quên `@Retention` trên annotation dùng cho reflection | `getAnnotation(...)` trả về `null` | Khai báo `@Retention(RUNTIME)` trên kiểu annotation và build lại nơi sử dụng |
| Hiểu `CLASS` là không có trong bytecode | Công cụ `javap` vẫn thấy metadata | Phân biệt class file với reflection |
| Mong reflection đọc annotation `SOURCE` | Không tìm thấy lúc chạy | Chuyển nhu cầu sang compile time hoặc chọn retention phù hợp |
| Đọc annotation field bằng `SomeClass.class.getAnnotation(...)` | Không tìm được annotation trên field | Lấy `Field` rồi đọc annotation của field |
| Tưởng `RUNTIME` tự kích hoạt nghiệp vụ | Annotation tồn tại nhưng không có hành vi | Viết hoặc cấu hình consumer/processor cần thiết |
| Tưởng `@Inherited` bao phủ method và interface | Không thấy annotation như kỳ vọng | Thiết kế quy tắc tìm annotation riêng nếu cần |
| Đổi retention nhưng không build lại các lớp dùng annotation | Runtime vẫn quan sát hành vi cũ | Recompile/rebuild artifact chứa chỗ dùng |
| Ghi token, secret vào giá trị annotation | Dữ liệu có thể bị trích từ class file | Đặt bí mật trong cơ chế quản lý cấu hình phù hợp |

Một lưu ý riêng về **dữ liệu nhập từ bên ngoài**: metadata annotation mô tả khai báo của chương trình; nó không thay thế kiểm tra tính hợp lệ của dữ liệu người dùng. Ví dụ, một annotation `@Required` trong framework chỉ có tác dụng nếu consumer thực sự kiểm tra đối tượng theo quy tắc đã cấu hình.

## 10. Bài tập tự kiểm tra

**Bài 1 — Dự đoán khả năng đọc:**

```java
@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
@interface IndexHint {
}

@IndexHint
class CustomerIndex {
}
```

Hỏi: `CustomerIndex.class.isAnnotationPresent(IndexHint.class)` trả về gì? Metadata có thể xuất hiện khi xem `CustomerIndex.class` bằng công cụ đọc class file không?

**Đáp án:** kết quả là `false`; thông tin `IndexHint` vẫn được lưu dưới dạng annotation không hiển thị với reflection, nên công cụ đọc class file có thể tìm thấy.

**Bài 2 — Phát hiện default:**

```java
@interface ServiceFlag {
    String value();
}
```

Hỏi: không có `@Retention` thì mặc định là `SOURCE`, `CLASS` hay `RUNTIME`? Một framework chỉ dùng reflection có đọc được `@ServiceFlag` không?

**Đáp án:** mặc định là `CLASS`; core reflection không đọc được `@ServiceFlag` được dùng trên lớp/phương thức. Nếu muốn dùng như một marker runtime, cần khai báo retention `RUNTIME` và build lại các lớp liên quan.

**Bài 3 — Chọn chính sách:**

Một annotation `@GenerateMapper` được processor đọc khi compile để sinh lớp chuyển đổi dữ liệu; ứng dụng không dùng annotation đó lúc chạy. Chọn retention nào? Nếu một công cụ khác chỉ được cung cấp JAR đã biên dịch và phải tìm `@GenerateMapper`, lựa chọn có thay đổi không?

**Đáp án:** với processor chỉ làm việc lúc compile source, `SOURCE` là đủ. Nếu cần truy vấn metadata từ class file đã biên dịch, phải giữ ít nhất tới `CLASS`; nếu muốn core reflection đọc lúc runtime thì chọn `RUNTIME`.

**Bài 4 — Đọc đúng vị trí:**

```java
class Item {
    @PublicLabel("sku")
    private String code;
}
```

Hỏi: vì sao `Item.class.getAnnotation(PublicLabel.class)` không tìm thấy metadata? Viết cách đọc đúng.

**Đáp án:** annotation đặt lên **field**, không phải lớp. Với `PublicLabel` định nghĩa ở phần 6:

```java
java.lang.reflect.Field field = Item.class.getDeclaredField("code");
PublicLabel label = field.getAnnotation(PublicLabel.class);
System.out.println(label.value()); // sku
```

Đoạn đọc này cần được đặt trong phương thức xử lý hoặc khai báo `throws NoSuchFieldException` (hoặc bắt ngoại lệ) theo đúng quy tắc Java.

## Ghi nhớ

- `@Retention(SOURCE)`: chỉ dùng khi xử lý source/compile; không xuất hiện trong class file.
- `@Retention(CLASS)`: còn trong class file nhưng không hiển thị qua core reflection; đây cũng là **mặc định** nếu bỏ qua `@Retention`.
- `@Retention(RUNTIME)`: còn trong class file và có thể đọc qua reflection khi phần tử và API tương ứng hỗ trợ.
- `@Retention` điều khiển **thời gian lưu giữ**; `@Target` điều khiển **vị trí sử dụng**; `@Inherited` có quy tắc riêng khi truy vấn annotation của lớp con.
- Annotation tự nó là metadata; compiler, processor hoặc framework phải có logic đọc và áp dụng metadata thì mới tạo hành vi.
- Khi thay đổi retention, build lại các class file sử dụng annotation và kiểm tra đúng cơ chế mà consumer dùng để đọc.
