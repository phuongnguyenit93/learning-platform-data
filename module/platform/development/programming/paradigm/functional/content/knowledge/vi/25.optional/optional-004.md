# orElse, orElseGet và khác biệt về thời điểm đánh giá

Giả sử một ứng dụng Java có tên hiển thị của người dùng trong bộ nhớ. Nếu tên không tồn tại, ứng dụng phải lấy tên mặc định từ cấu hình. Hai biểu thức sau nhìn rất giống nhau:

~~~java
String name = cachedName.orElse(loadDefaultName());

String name = cachedName.orElseGet(
    () -> loadDefaultName()
);
~~~

Cả hai đều trả **giá trị có sẵn** khi `cachedName` có phần tử, và trả **giá trị dự phòng** khi `cachedName` rỗng. Nhưng chúng khác nhau ở một điểm quan trọng: **`orElse` nhận trực tiếp một giá trị nên Java đánh giá biểu thức đối số trước khi gọi phương thức; `orElseGet` nhận một `Supplier` nên chỉ gọi `supplier.get()` khi `Optional` rỗng.**

Nếu `loadDefaultName()` chỉ trả một hằng số, kết quả thường trùng nhau. Nếu phương thức ấy đọc cấu hình, truy vấn dữ liệu, ghi log, lấy thời gian, tạo đối tượng tốn kém hoặc ném ngoại lệ, **thời điểm đánh giá** có thể làm thay đổi đáng kể hành vi, chi phí và khả năng kiểm thử.

Đây là bài học của chương **Optional**, thuộc module **FUNCTIONAL_PROGRAMMING**. Chủ đề nối trực tiếp với **lazy evaluation**, **hàm bậc cao**, **hàm thuần**, **xử lý giá trị thiếu** và **ranh giới tác dụng phụ** trong thiết kế phần mềm Java. Bài không chỉ dừng ở quy tắc “`orElseGet` nhanh hơn”: ta sẽ phân biệt **lúc đánh giá đối số**, **lúc gọi Supplier**, **lúc đọc trạng thái bên ngoài**, cách xử lý lỗi và những đánh đổi khi tạo một API rõ nghĩa.

Ví dụ sử dụng Java 17; các phương thức `orElse` và `orElseGet` có từ Java 8. `Optional.or` và `ifPresentOrElse` xuất hiện từ Java 9; `orElseThrow()` không đối số được thêm ở Java 10. Mỗi khối mã minh họa một mục tiêu; khi ghép các khối vào cùng tệp, hãy đặt lớp và import trong phạm vi hợp lệ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả `Optional<T>` là cách biểu diễn **có hoặc không có một giá trị** mà không dùng `null` như tín hiệu ngầm ở nhiều nơi.
- Phân biệt chính xác **đánh giá đối số** của `orElse` với **gọi Supplier theo điều kiện** của `orElseGet`.
- Dự đoán **giá trị trả về, số lần gọi fallback, log và ngoại lệ** ở hai nhánh có giá trị/rỗng.
- Phân biệt **tạo Supplier** với **thực thi `get()`**, kể cả method reference gắn với receiver.
- Chọn `orElse` cho giá trị dự phòng đơn giản và `orElseGet` cho phép tính dự phòng cần hoãn.
- Giải thích vì sao `Optional` không tự bảo đảm tính thuần, tính bất biến của dữ liệu bên trong hoặc an toàn đồng thời.
- Liên hệ với `or`, `orElseThrow`, `map`, `flatMap`, `filter`, các biến thể `OptionalInt`/`OptionalLong`/`OptionalDouble`.
- Thiết kế các kiểm thử về **tính tương đương giá trị** và **hành vi quan sát được** mà không đánh đồng hai điều này.

## 2. Optional biểu diễn giá trị có thể vắng mặt

Trong Java, `Optional<T>` là một **container có tối đa một giá trị khác `null`**. Nó có hai trường hợp logic:

\[
\operatorname{Optional<T>}
\simeq
\operatorname{Present}(T)
\;\mid\;
\operatorname{Empty}
\]

~~~java
import java.util.Optional;

class OptionalBasics {
    static void demo() {
        Optional<String> present = Optional.of("An");
        Optional<String> missing = Optional.empty();
        Optional<String> fromNullable = Optional.ofNullable(null);

        System.out.println(present.isPresent());      // true
        System.out.println(missing.isEmpty());         // true
        System.out.println(fromNullable.isEmpty());    // true
    }
}
~~~

`Optional.of(value)` yêu cầu `value` khác `null`; truyền `null` sẽ ném `NullPointerException`. `Optional.ofNullable(value)` trả rỗng khi `value == null`. `Optional.empty()` biểu diễn trường hợp thiếu rõ ràng.

Tư duy này giảm những lời gọi kiểu:

~~~java
String nickname = lookupNickname(userId);

if (nickname != null) {
    return nickname;
}
return "Ẩn danh";
~~~

thành một hợp đồng có kiểu:

~~~java
Optional<String> nickname = lookupNickname(userId);
return nickname.orElse("Ẩn danh");
~~~

Ở đây `lookupNickname` là tên hàm minh họa trả `Optional<String>`; ví dụ tập trung vào **ngữ nghĩa xử lý giá trị thiếu**. `Optional` không xóa bỏ nhu cầu xác thực dữ liệu, không thay thế kiểu lỗi chi tiết và không tự khiến mã truy vấn dữ liệu trở thành hàm thuần.

### Có giá trị và không có giá trị không phải thành công và lỗi

`Optional.empty()` nói **không có kết quả**. Nó không tự cho biết nguyên nhân là “không tìm thấy”, “không được phép”, “timeout” hay “dữ liệu bị hỏng”. Nếu hệ thống cần phân biệt các trường hợp đó, một kiểu `Result<T,E>` hoặc một hierarchy có tên thường phù hợp hơn `Optional<T>`.

## 3. Chữ ký phương thức bộc lộ khác biệt

Hai phương thức có chữ ký khái niệm như sau:

~~~java
public T orElse(T other);

public T orElseGet(
    java.util.function.Supplier<? extends T> supplier
);
~~~

Sự khác nhau nằm ở **loại đối số**:

| Phương thức | Thứ người gọi cung cấp | Tình huống dùng |
| --- | --- | --- |
| `orElse(T other)` | **Giá trị dự phòng đã có** | Hằng số, biến đã tính sẵn, object dự phòng rẻ và sẵn có |
| `orElseGet(Supplier<? extends T>)` | **Hàm tạo giá trị dự phòng** | Lấy cấu hình, gọi dịch vụ, tính toán tốn kém hoặc cần hoãn |

Ta có thể nhìn chúng như hai hàm:

\[
\operatorname{orElse} :
\operatorname{Optional<T>}\times T\rightarrow T
\]

\[
\operatorname{orElseGet} :
\operatorname{Optional<T>}\times(()\rightarrow T)\rightarrow T
\]

`Supplier<T>` là một **functional interface** trong `java.util.function`, có phương thức `T get()` và không nhận tham số.

~~~java
import java.util.function.Supplier;

Supplier<String> defaultName = () -> "Ẩn danh";
System.out.println(defaultName.get()); // Ẩn danh
~~~

Tạo biến `defaultName` chỉ tạo/nhận một đối tượng triển khai `Supplier`; biểu thức `"Ẩn danh"` trong thân lambda được đánh giá khi `get()` được gọi. Với literal, khác biệt không đáng kể, nhưng với tính toán có hiệu ứng, thời điểm gọi `get()` rất quan trọng.

## 4. Quy tắc ngôn ngữ Java: đối số được đánh giá trước lời gọi

Xét biểu thức:

~~~java
Optional.of("stored").orElse(expensiveFallback());
~~~

Java đánh giá các phần của lời gọi theo quy tắc ngôn ngữ:

1. Đánh giá biểu thức receiver để có `Optional.of("stored")`.
2. Đánh giá **biểu thức đối số** `expensiveFallback()`.
3. Gọi phương thức `orElse(...)` với **giá trị đối số đã tính**.
4. `orElse` chọn giá trị bên trong Optional nếu có; nếu không, trả đối số dự phòng.

Vì vậy, **`expensiveFallback()` vẫn được gọi** dù Optional đã chứa `"stored"`. `orElse` không thể làm một biểu thức đối số “chưa từng được đánh giá” trở lại chưa đánh giá.

Với:

~~~java
Optional.of("stored")
    .orElseGet(() -> expensiveFallback());
~~~

Java đánh giá receiver và **biểu thức tạo Supplier** `() -> expensiveFallback()`. Tuy nhiên, **thân lambda không chạy tại bước tạo Supplier**. `Optional.orElseGet` nhận Supplier, thấy có giá trị `"stored"` nên trả ngay giá trị đó **mà không gọi `get()`**.

Sơ đồ so sánh:

~~~text
orElse(expensiveFallback())

Tạo/đọc Optional
       │
       ▼
Chạy expensiveFallback()  ← LUÔN được đánh giá như đối số
       │
       ▼
Gọi orElse(giá trị dự phòng)
       │
       ├── Optional có giá trị ──► trả giá trị có sẵn
       └── Optional rỗng ───────► trả dự phòng đã tính

orElseGet(() -> expensiveFallback())

Tạo/đọc Optional
       │
       ▼
Tạo Supplier
       │
       ▼
Gọi orElseGet(supplier)
       │
       ├── Optional có giá trị ──► trả giá trị có sẵn
       └── Optional rỗng ───────► gọi supplier.get()
                                         │
                                         ▼
                                  chạy expensiveFallback()
~~~

**Lưu ý thuật ngữ:** gọi `orElse` là “eager” nói về **đối số fallback của lời gọi**; gọi `orElseGet` là “lazy” nói về **việc gọi Supplier tạo giá trị fallback**. Nó không có nghĩa **mọi thứ** trong biểu thức `orElseGet` đều được hoãn.

## 5. Quan sát trực tiếp bằng một chương trình Java độc lập

Để thấy chính xác thứ tự, ta tạo fallback có ghi dấu vết:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

public class OptionalTimingDemo {
    static String fallback(List<String> trace) {
        trace.add("fallback called");
        return "DEFAULT";
    }

    public static void main(String[] args) {
        List<String> eagerTrace = new ArrayList<>();

        String eagerResult = Optional.of("CACHED")
            .orElse(fallback(eagerTrace));

        System.out.println(eagerResult); // CACHED
        System.out.println(eagerTrace);  // [fallback called]

        List<String> lazyTrace = new ArrayList<>();

        String lazyResult = Optional.of("CACHED")
            .orElseGet(() -> fallback(lazyTrace));

        System.out.println(lazyResult); // CACHED
        System.out.println(lazyTrace);  // []
    }
}
~~~

**Hai kết quả đều bằng `"CACHED"`**, nhưng dấu vết khác nhau. Với `orElse`, fallback đã chạy dù kết quả bị bỏ đi. Với `orElseGet`, fallback không chạy vì Optional có giá trị.

Đây là một phản ví dụ cho nhận định “hai cách viết luôn tương đương”. Chúng có thể **tương đương về giá trị trả về** nhưng **khác hành vi quan sát được**.

### Trường hợp Optional rỗng

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

class EmptyBehavior {
    static void demo() {
        AtomicInteger eagerCalls = new AtomicInteger();
        AtomicInteger lazyCalls = new AtomicInteger();

        String eager = Optional.<String>empty().orElse(
            nextFallback(eagerCalls)
        );

        String lazy = Optional.<String>empty().orElseGet(
            () -> nextFallback(lazyCalls)
        );

        System.out.println(eager);            // DEFAULT
        System.out.println(lazy);             // DEFAULT
        System.out.println(eagerCalls.get()); // 1
        System.out.println(lazyCalls.get());  // 1
    }

    static String nextFallback(AtomicInteger calls) {
        calls.incrementAndGet();
        return "DEFAULT";
    }
}
~~~

Khi Optional rỗng, **cả hai đều cần fallback**, nên với một lời gọi trong ví dụ, fallback chạy một lần. Khác biệt thực sự xuất hiện ở nhánh **Optional có giá trị**, hoặc ở những tình huống việc tạo Supplier cũng gây hiệu ứng.

### Bảng hành vi nền tảng

| Trường hợp | `orElse(fallback())` | `orElseGet(() -> fallback())` |
| --- | --- | --- |
| Optional có giá trị | Trả giá trị có sẵn; **fallback vẫn chạy** | Trả giá trị có sẵn; **không chạy fallback** |
| Optional rỗng | Chạy fallback rồi trả kết quả của nó | Gọi `Supplier.get()` rồi trả kết quả |
| Fallback tốn CPU/I/O | Trả chi phí ngay cả khi không cần | Trả chi phí chỉ ở nhánh thiếu giá trị |
| Fallback ghi log/thay trạng thái | Hiệu ứng xảy ra dù đã có giá trị | Hiệu ứng không xảy ra khi đã có giá trị |
| Fallback ném exception | Có thể ném ngay cả khi Optional có giá trị | Chỉ có thể ném từ fallback nếu Optional rỗng |

## 6. orElse không “chạy fallback sau khi kiểm tra”

Một hiểu lầm phổ biến là tưởng Java triển khai `orElse` theo kiểu:

~~~java
// Mã giả SAI về thời điểm đánh giá đối số bên ngoài:
if (optional.isPresent()) {
    return optional.get();
}
return expensiveFallback();
~~~

Đó là ý nghĩa mong muốn **chỉ tính fallback khi thiếu giá trị**, nhưng biểu thức gọi `optional.orElse(expensiveFallback())` **không** được ngôn ngữ Java thực thi theo sơ đồ ấy.

Một mô tả tương đương về thứ tự đánh giá là:

~~~java
Optional<String> optional = Optional.of("READY");

String alreadyEvaluated = expensiveFallback();
String result = optional.orElse(alreadyEvaluated);
~~~

**Trước** khi vào thân `orElse`, biến `alreadyEvaluated` đã có giá trị. Vì vậy, trong thân `orElse`, quyết định “bỏ qua tham số other” không thể hoàn tác việc tính giá trị dự phòng.

Ngược lại, `orElseGet` diễn đạt đúng hợp đồng “nếu không có thì hãy thực hiện một hành động tạo giá trị”:

~~~java
String result = optional.orElseGet(
    () -> expensiveFallback()
);
~~~

Về mặt tư duy, ta đã chuyển **một giá trị** thành **một phép tính bậc không** (`Supplier<T>`), để nơi sử dụng quyết định **có thực thi hay không**.

## 7. Khi fallback tốn kém: hiệu quả là hệ quả của đúng thời điểm

Ví dụ lấy một ảnh đại diện mặc định từ một kho dữ liệu:

~~~java
import java.util.Optional;

interface AvatarRepository {
    byte[] loadDefaultAvatar();
}

record Profile(String userId, byte[] avatar) {}

class AvatarService {
    private final AvatarRepository repository;

    AvatarService(AvatarRepository repository) {
        this.repository = repository;
    }

    byte[] resolveAvatar(Optional<byte[]> cachedAvatar) {
        return cachedAvatar.orElseGet(
            repository::loadDefaultAvatar
        );
    }
}
~~~

Khi `cachedAvatar` có giá trị, kho dữ liệu không cần được truy vấn. Với:

~~~java
return cachedAvatar.orElse(repository.loadDefaultAvatar());
~~~

phương thức kho dữ liệu sẽ chạy **trước khi** `orElse` quyết định lấy avatar đã cache. Nếu hàm truy cập tệp hoặc mạng, đây có thể là I/O hoàn toàn không cần thiết.

Tuy nhiên, tránh rút ra kết luận “`orElseGet` luôn nhanh hơn `orElse`”:

- Nếu fallback là `"UNKNOWN"` hoặc một biến đã tính sẵn, `orElse` thường rõ nghĩa và không có công việc đáng hoãn.
- Lambda/Supplier cũng có chi phí biểu diễn và gọi, dù JVM có thể tối ưu.
- Nếu Optional rỗng, cả hai cách vẫn phải thực hiện cùng phép tính fallback.
- Hiệu năng còn phụ thuộc JIT, allocation, cache, I/O và cách tổ chức toàn pipeline.

**Chọn theo ngữ nghĩa trước**, rồi đo ở những đường xử lý thực sự tốn thời gian.

## 8. orElseGet hoãn lời gọi get, không nhất thiết hoãn việc tạo Supplier

Đây là điểm tinh tế nhất khi học lazy evaluation trong Java. Xét:

~~~java
import java.util.Optional;
import java.util.function.Supplier;

class SupplierCreation {
    static Supplier<String> buildSupplier() {
        System.out.println("building supplier");
        return () -> {
            System.out.println("supplier get");
            return "DEFAULT";
        };
    }

    static void demo() {
        String name = Optional.of("READY")
            .orElseGet(buildSupplier());

        System.out.println(name); // READY
    }
}
~~~

Kết quả in:

~~~text
building supplier
READY
~~~

**`buildSupplier()` được gọi ngay** để tạo đối số `Supplier` cho `orElseGet`. Nhưng vì Optional có giá trị, `supplier.get()` không được gọi; dòng `"supplier get"` không xuất hiện.

Nếu mục đích là hoãn cả việc tạo Supplier, hãy bọc **phương thức tạo Supplier** vào một lambda bên ngoài:

~~~java
String name = Optional.of("READY")
    .orElseGet(() -> buildSupplier().get());

// Chỉ in READY; buildSupplier() chưa chạy.
~~~

So sánh ba cách:

| Biểu thức | Phần được đánh giá ngay | Phần chỉ chạy khi Optional rỗng |
| --- | --- | --- |
| `orElse(fallback())` | `fallback()` | Không có |
| `orElseGet(buildSupplier())` | `buildSupplier()` | `Supplier.get()` |
| `orElseGet(() -> buildSupplier().get())` | Tạo lambda | `buildSupplier()` và `get()` |

**Quy tắc tổng quát:** Java luôn đánh giá biểu thức đối số trước lời gọi; `orElseGet` chỉ quy định **khi nào gọi `get()` của đối tượng Supplier đã nhận**.

## 9. Method reference có receiver: một bẫy đánh giá sớm

Method reference có thể giúp code ngắn hơn:

~~~java
String value = optional.orElseGet(service::loadDefault);
~~~

Nếu `service` đã là một đối tượng sẵn có, biểu thức gọn và đúng mục đích. Nhưng khi **receiver là một biểu thức gọi phương thức**, sự khác nhau xuất hiện:

~~~java
import java.util.Optional;

class BoundReferenceTiming {
    static final class Source {
        String fallback() {
            System.out.println("fallback()");
            return "DEFAULT";
        }
    }

    static Source makeSource() {
        System.out.println("makeSource()");
        return new Source();
    }

    static void demo() {
        String first = Optional.of("READY")
            .orElseGet(makeSource()::fallback);

        System.out.println(first);

        String second = Optional.of("READY")
            .orElseGet(() -> makeSource().fallback());

        System.out.println(second);
    }
}
~~~

Dấu vết:

~~~text
makeSource()
READY
READY
~~~

Trong `makeSource()::fallback`, **biểu thức receiver `makeSource()` được đánh giá khi tạo method reference**. Chỉ lời gọi `fallback()` trên receiver đã được tạo là bị hoãn.

Trong `() -> makeSource().fallback()`, cả `makeSource()` và `fallback()` nằm trong thân lambda nên **chỉ chạy nếu `get()` được gọi**.

Đây là quy tắc của **method reference gắn với receiver** trong Java, không phải ngoại lệ riêng của Optional. Nếu biểu thức tạo receiver có tác dụng phụ, việc thay lambda bằng method reference có thể làm đổi **thời điểm** thực thi.

### Không phải mọi method reference đều có vấn đề này

~~~java
import java.util.UUID;

String id = Optional.<String>empty()
    .orElseGet(() -> UUID.randomUUID().toString());
~~~

Với một phương thức static hoặc một receiver đã có sẵn, method reference phù hợp có thể dễ đọc và an toàn. Cần xác định **điều gì được đánh giá để tạo đối số** và **điều gì nằm trong phương thức `get()`**, chứ không áp quy tắc “cứ method reference là eager”.

## 10. Capture và thời điểm đọc trạng thái: hai kiểu dự phòng có thể khác nhau

Một lambda có thể giữ tham chiếu đến đối tượng có trạng thái mutable. Khi Supplier chạy sau đó, nó có thể **đọc trạng thái mới nhất tại thời điểm gọi `get()`**:

~~~java
import java.util.Optional;
import java.util.function.Supplier;

class Settings {
    private String fallback = "FIRST";

    void setFallback(String value) {
        this.fallback = value;
    }

    String fallback() {
        return fallback;
    }
}

class CaptureTiming {
    static void demo() {
        Settings settings = new Settings();

        Supplier<String> deferred = settings::fallback;

        String snapshot = settings.fallback();
        Supplier<String> fixed = () -> snapshot;

        settings.setFallback("SECOND");

        System.out.println(
            Optional.<String>empty().orElseGet(deferred)
        ); // SECOND

        System.out.println(
            Optional.<String>empty().orElseGet(fixed)
        ); // FIRST
    }
}
~~~

`deferred` đọc trường của `settings` **khi gọi `get()`**, sau khi thiết lập đã đổi. `fixed` trả biến cục bộ `snapshot` được chụp ở một thời điểm trước đó.

Điều này liên kết với quy tắc **effectively final**:

- Tham chiếu cục bộ `settings` không bị gán lại; lambda/method reference có thể giữ nó.
- **Đối tượng được tham chiếu** vẫn mutable.
- Biến cục bộ `snapshot` effectively final, giữ một giá trị chuỗi đã lấy.

Lazy evaluation **không tự tạo snapshot** và cũng không bảo đảm mọi giá trị được đọc nhất quán theo một transaction. Nếu nghiệp vụ cần “cấu hình tại thời điểm yêu cầu bắt đầu”, hãy truyền một snapshot hoặc phiên bản cấu hình tường minh. Nếu cần “cấu hình tại lúc sử dụng”, trì hoãn đọc có thể là chính sách đúng.

## 11. Fallback ném exception: sự khác nhau không chỉ là hiệu năng

Một fallback đôi khi có thể thất bại:

~~~java
import java.util.Optional;

class FallbackExceptions {
    static String failToLoad() {
        throw new IllegalStateException("fallback unavailable");
    }

    static void demo() {
        // Ném ngay khi đánh giá đối số, dù Optional có giá trị:
        // String eager = Optional.of("READY")
        //     .orElse(failToLoad());

        String lazy = Optional.of("READY")
            .orElseGet(FallbackExceptions::failToLoad);

        System.out.println(lazy); // READY
    }
}
~~~

Ở biểu thức `orElse(failToLoad())`, lỗi xảy ra **trước khi vào `orElse`**. Với `orElseGet(FallbackExceptions::failToLoad)`, vì Optional có giá trị nên method reference **không được gọi**, và không có lỗi fallback.

Khi Optional rỗng, lỗi vẫn xuất hiện:

~~~java
import java.util.Optional;

try {
    Optional.<String>empty()
        .orElseGet(FallbackExceptions::failToLoad);
} catch (IllegalStateException ex) {
    System.out.println(ex.getMessage()); // fallback unavailable
}
~~~

`orElseGet` **không tự bắt exception**, không biến exception thành `Optional.empty()` và không tự retry. Nó chỉ **chọn thời điểm cần yêu cầu một giá trị dự phòng**.

### Không phải lỗi nào cũng nên giấu bằng một mặc định

Nếu không tìm thấy biệt danh thì hiển thị `"Ẩn danh"` có thể đúng. Nhưng nếu bước thanh toán thiếu tài khoản đích thì tự dùng một tài khoản mặc định có thể là **lỗi nghiêm trọng**. Trong trường hợp bắt buộc có giá trị, dùng `orElseThrow` hoặc một kiểu kết quả lỗi phù hợp sẽ rõ hơn.

## 12. Các trường hợp null: Optional không tự làm mọi fallback hợp lệ

Một `Optional<T>` không chứa `null` làm giá trị hiện hữu, nhưng **giá trị dự phòng** của `orElse` hoặc `orElseGet` có thể là `null`:

~~~java
import java.util.Optional;

class NullableFallback {
    static void demo() {
        String a = Optional.<String>empty().orElse(null);

        String b = Optional.<String>empty()
            .orElseGet(() -> null);

        System.out.println(a == null); // true
        System.out.println(b == null); // true
    }
}
~~~

Đây là hành vi hợp lệ theo chữ ký của các phương thức, **không có nghĩa đó là thiết kế tốt**. Nếu hệ thống đang dùng Optional để tránh truyền null lan rộng, kết thúc pipeline bằng `orElse(null)` có thể làm mất lợi ích của hợp đồng.

### Truyền Supplier null không phải ý tưởng hay

~~~java
import java.util.Optional;

// Không nên cố dùng null như một Supplier:
// String value = Optional.<String>empty().orElseGet(null);
// Optional rỗng sẽ cố gọi get() và ném NullPointerException.
~~~

Một số đường thực thi với Optional có giá trị có thể không đụng tới đối số Supplier null, nhưng **không được dựa vào việc đó** để coi null Supplier là hợp lệ. Hãy cung cấp Supplier thực hoặc chọn phương thức phù hợp.

### Phân biệt null trong input với null trong fallback

~~~java
Optional<String> input = Optional.ofNullable(
    readNullableName()
);

String resolved = input.orElse("UNKNOWN");
~~~

`Optional.ofNullable` biến null **đầu vào** thành trường hợp rỗng. `orElse("UNKNOWN")` trả mặc định không null. Hai bước có mục đích khác nhau: **mô hình hóa giá trị thiếu** và **chọn chính sách dự phòng**.

## 13. Khi nào dùng orElse thay cho orElseGet?

`orElse` vẫn rất hữu ích khi fallback là **một giá trị đơn giản đã sẵn có**:

~~~java
import java.util.Optional;

String role = Optional.<String>empty()
    .orElse("GUEST");

int maxItems = Optional.<Integer>empty()
    .orElse(20);

String defaultLabel = "Chưa đặt tên";
String label = Optional.of("Bài học")
    .orElse(defaultLabel);
~~~

Không cần bọc mọi literal vào lambda:

~~~java
// Hợp lệ nhưng dài hơn mà không tạo lợi ích đáng kể:
String role = Optional.<String>empty()
    .orElseGet(() -> "GUEST");
~~~

Với một fallback **đã được tính trước** bởi một bước bắt buộc phải chạy, `orElse(fallbackValue)` cũng rõ:

~~~java
String fallbackValue = configuration.defaultLabel();

String selected = requestedLabel.orElse(fallbackValue);
~~~

Điều kiện là người viết **chủ động chấp nhận** việc `configuration.defaultLabel()` chạy trước khi chọn Optional. Nếu chỉ muốn truy vấn cấu hình khi thiếu nhãn, hãy viết:

~~~java
String selected = requestedLabel.orElseGet(
    configuration::defaultLabel
);
~~~

**Nguyên tắc chọn:** dự phòng **đã là dữ liệu** → `orElse`; dự phòng **là phép tính chỉ cần khi thiếu dữ liệu** → `orElseGet`.

### Bảng quyết định ngắn

| Nhu cầu | Lựa chọn thường hợp lý | Vì sao |
| --- | --- | --- |
| Nếu thiếu thì dùng literal `"N/A"` | `orElse("N/A")` | Giá trị có sẵn, rõ ràng |
| Nếu thiếu thì dùng biến đã tính | `orElse(fallbackValue)` | Không cần Supplier |
| Nếu thiếu thì tải bản ghi | `orElseGet(() -> repository.load())` | Chỉ I/O khi thật sự cần |
| Nếu thiếu thì tạo UUID | `orElseGet(() -> UUID.randomUUID().toString())` | Không tạo mã mới vô ích |
| Nếu thiếu thì tính giá rất tốn CPU | `orElseGet(this::computePrice)` | Tránh tính toán thừa |
| Nếu thiếu là lỗi hợp đồng | `orElseThrow(...)` | Không âm thầm chọn mặc định |
| Nếu cần một Optional từ nguồn thứ hai | `or(...)` | Giữ ngữ cảnh Optional để hợp thành |

## 14. map, filter và flatMap: Optional không phải pipeline trì hoãn toàn bộ

`Optional` có các phép biến đổi theo phong cách hàm:

- `map(Function<T,R>)` biến đổi một giá trị nếu có, rồi bọc kết quả vào Optional.
- `filter(Predicate<T>)` chỉ giữ giá trị hiện hữu khi điều kiện đúng.
- `flatMap(Function<T,Optional<R>>)` biến đổi một giá trị thành một Optional khác mà không tạo hai lớp Optional lồng nhau.

~~~java
import java.util.Optional;

record User(String id, String nickname) {}

class OptionalTransformations {
    static String normalizeNickname(User user) {
        return Optional.ofNullable(user)
            .map(User::nickname)
            .map(String::trim)
            .filter(name -> !name.isBlank())
            .orElse("Ẩn danh");
    }
}
~~~

Nếu `user` là `null`, kết quả là `"Ẩn danh"`. Nếu `nickname` là `null`, `map(User::nickname)` trả `Optional.empty()`. Nếu nickname rỗng hoặc chỉ chứa khoảng trắng, `filter` loại giá trị và chọn fallback.

### map gọi mapper ngay khi Optional có giá trị

Đừng hiểu chuỗi `Optional.map(...).orElseGet(...)` như một **Stream pipeline** hoàn toàn lazy. `Optional.map` là một lời gọi phương thức bình thường: nó **gọi mapper ngay tại lúc `map` được thực thi**, nếu Optional chứa giá trị.

~~~java
import java.util.Optional;

class MapTiming {
    static String uppercaseWithLog(String value) {
        System.out.println("map invoked");
        return value.toUpperCase();
    }

    static void demo() {
        Optional<String> transformed =
            Optional.of("java")
                .map(MapTiming::uppercaseWithLog);

        System.out.println("after map");

        String selected = transformed.orElseGet(() -> {
            System.out.println("fallback invoked");
            return "UNKNOWN";
        });

        System.out.println(selected);
    }
}
~~~

Dấu vết:

~~~text
map invoked
after map
JAVA
~~~

`orElseGet` chỉ hoãn **fallback**. Nó **không hoãn `uppercaseWithLog` đã chạy trước đó trong `map`**. Nếu Optional rỗng, mapper không chạy, nhưng cách hiểu đúng vẫn là **thực thi có điều kiện ngay tại lời gọi `map`**, không phải “để dành cho terminal operation”.

### flatMap giúp không lồng Optional

~~~java
import java.util.Optional;

record Address(String city) {}
record Customer(String id, Optional<Address> address) {}

class CustomerCity {
    static Optional<String> cityOf(Customer customer) {
        return Optional.ofNullable(customer)
            .flatMap(Customer::address)
            .map(Address::city);
    }
}
~~~

`Customer::address` trả `Optional<Address>`. Nếu dùng `map`, ta có thể tạo `Optional<Optional<Address>>`; `flatMap` giữ chỉ một lớp Optional.

Khi kết thúc pipeline bằng `orElseGet`, fallback chỉ chạy khi **kết quả cuối rỗng**, dù sự rỗng đến từ input ban đầu, mapper trả `null` hoặc filter loại giá trị.

### Một ranh giới giữa phép tính thuần và I/O

Nếu mapper là phép chuẩn hóa chuỗi thuần, cách viết trên dễ suy luận. Nếu mapper ghi database hoặc sửa trạng thái bên ngoài, việc dùng Optional không làm hành vi đó trở thành thuần. Với dữ liệu cần lưu, nên tách rõ **phép biến đổi** và **bước điều phối I/O**.

## 15. Optional.or: nguồn dự phòng cũng trả Optional

Đôi khi nguồn dự phòng **cũng có thể không tìm thấy giá trị**. Ví dụ:

- Cache có thể không có cấu hình.
- Kho dữ liệu chính cũng có thể không có.
- Nguồn cấu hình hệ thống có thể cung cấp một giá trị cuối cùng.

Nếu fallback trả `Optional<T>`, `orElseGet` không trực tiếp tương ứng với nhu cầu vì nó phải trả **`T`**, không phải `Optional<T>`. Java 9 cung cấp:

~~~java
public Optional<T> or(
    java.util.function.Supplier<
        ? extends Optional<? extends T>
    > supplier
);
~~~

`Optional.or` có ngữ nghĩa lazy đối với **lời gọi Supplier**:

~~~java
import java.util.Optional;

class MultipleSources {
    static Optional<String> readCache(String key) {
        return Optional.empty();
    }

    static Optional<String> readDatabase(String key) {
        System.out.println("database queried");
        return Optional.of("stored");
    }

    static Optional<String> readBackup(String key) {
        System.out.println("backup queried");
        return Optional.empty();
    }

    static String resolve(String key) {
        return readCache(key)
            .or(() -> readDatabase(key))
            .or(() -> readBackup(key))
            .orElse("UNKNOWN");
    }

    static void demo() {
        System.out.println(resolve("u-1")); // stored
        // Chỉ log "database queried".
    }
}
~~~

Sau khi `readDatabase` trả Optional có giá trị, `readBackup` **không được gọi**. Chuỗi này diễn đạt **mức ưu tiên nguồn**:

\[
\operatorname{cache}\quad
\text{hoặc}\quad
\operatorname{database}\quad
\text{hoặc}\quad
\operatorname{backup}\quad
\text{hoặc}\quad
\text{mặc định}
\]

### or khác orElseGet ở giá trị trả về

| Cách viết | Kiểu kết quả | Khi nào dùng? |
| --- | --- | --- |
| `optional.orElse(value)` | `T` | Đã có fallback kiểu `T` |
| `optional.orElseGet(() -> value)` | `T` | Muốn trì hoãn tạo `T` |
| `optional.or(() -> anotherOptional)` | `Optional<T>` | Muốn tiếp tục chuỗi tìm kiếm có thể thất bại |

`or` cho phép **chưa quyết định một giá trị mặc định** ở mỗi bước. Ta có thể giữ trạng thái thiếu giá trị để bước sau tiếp tục tìm kiếm hoặc để caller quyết định cuối cùng.

### Supplier của or phải trả Optional, không trả null

~~~java
import java.util.Optional;

// Nếu Optional rỗng, đoạn này sẽ lỗi vì supplier trả null:
// Optional.<String>empty().or(() -> null);

Optional<String> correct = Optional.<String>empty()
    .or(Optional::empty);
~~~

`or` yêu cầu kết quả Supplier là một **Optional không null**. Khác với `orElseGet(() -> null)`, nó không chấp nhận một Optional tham chiếu null làm kết quả hợp lệ. Thiết kế nguồn dự phòng nên trả `Optional.empty()` thay vì null nếu không tìm thấy.

## 16. orElseThrow: trường hợp thiếu không được phép tiếp tục

Không phải chỗ nào cũng nên dùng một giá trị dự phòng. Có những thao tác cần **bắt buộc có giá trị**:

~~~java
import java.util.Optional;

class RequiredValue {
    static String requireToken(Optional<String> token) {
        return token.orElseThrow(
            () -> new IllegalStateException(
                "missing authorization token"
            )
        );
    }
}
~~~

`orElseThrow(exceptionSupplier)` chỉ tạo exception từ Supplier khi Optional rỗng. Nếu có token, không tạo exception dự phòng. Đây là cùng mẫu **hoãn công việc theo nhánh** như `orElseGet`, nhưng công việc là tạo ngoại lệ.

~~~java
import java.util.Optional;

class ExceptionTiming {
    static IllegalStateException newError() {
        System.out.println("exception constructed");
        return new IllegalStateException("missing");
    }

    static void demo() {
        String ok = Optional.of("token")
            .orElseThrow(ExceptionTiming::newError);

        System.out.println(ok); // token
        // Không in "exception constructed".
    }
}
~~~

### Không có đối số trong Java 10+

~~~java
import java.util.Optional;

String value = Optional.of("READY").orElseThrow();

// Optional.<String>empty().orElseThrow()
// ném NoSuchElementException.
~~~

Phương thức không đối số giúp khẳng định “phải có giá trị”, nhưng một exception có ngữ cảnh miền rõ ràng thường dễ chẩn đoán hơn `NoSuchElementException` chung chung.

### Lỗi dự kiến là dữ liệu hay ngoại lệ?

`Optional.empty()` phù hợp với “không tìm thấy có thể chấp nhận”. `orElseThrow` phù hợp khi **caller không thể tiếp tục** thiếu dữ liệu và hợp đồng chọn exception. Với các lỗi nghiệp vụ dự kiến cần được hiển thị hoặc tổng hợp, có thể dùng kiểu `Result<T,E>` để biểu diễn nguyên nhân rõ hơn thay vì dùng exception như luồng điều khiển chính.

Không nên dùng `orElseThrow` rồi bắt tất cả lỗi và đổi thành một giá trị mặc định vô nghĩa ở mọi tầng; việc đó có thể làm mất phân biệt giữa **thiếu dữ liệu** và **lỗi hạ tầng**.

## 17. ifPresentOrElse: hai nhánh hành động, không phải tạo giá trị

Java 9 có:

~~~java
void ifPresentOrElse(
    java.util.function.Consumer<? super T> action,
    Runnable emptyAction
);
~~~

Nó có hai callback cho **hành động**:

~~~java
import java.util.Optional;

class NotifyResult {
    static void report(Optional<String> result) {
        result.ifPresentOrElse(
            value -> System.out.println("Found: " + value),
            () -> System.out.println("Not found")
        );
    }
}
~~~

Chỉ một trong hai hành động được thực hiện theo trạng thái Optional. Nhưng `ifPresentOrElse` trả `void`, **không trả giá trị dự phòng để tiếp tục tính toán**.

| API | Khi có giá trị | Khi rỗng | Kiểu kết quả |
| --- | --- | --- | --- |
| `orElse` | Trả giá trị đang có | Trả fallback đã đánh giá | `T` |
| `orElseGet` | Trả giá trị đang có | Gọi Supplier lấy fallback | `T` |
| `orElseThrow` | Trả giá trị đang có | Tạo/ném exception | `T` hoặc exception |
| `ifPresentOrElse` | Chạy Consumer | Chạy Runnable | `void` |

`ifPresentOrElse` phù hợp nơi cần **thực thi hai hành động khác nhau**. Nếu mục tiêu là biến một giá trị thành giá trị khác, một chuỗi `map` và `orElseGet` thường giữ mô hình hàm thuần dễ kiểm thử hơn.

## 18. OptionalInt, OptionalLong và OptionalDouble cũng có fallback lazy

Khi kết quả là một primitive, Java có các biến thể không cần dùng wrapper generic:

~~~java
import java.util.OptionalInt;
import java.util.OptionalLong;
import java.util.OptionalDouble;

class PrimitiveOptionals {
    static void demo() {
        int limit = OptionalInt.of(10).orElse(20);

        long now = OptionalLong.empty().orElseGet(
            () -> System.nanoTime()
        );

        double ratio = OptionalDouble.empty().orElseGet(
            () -> Math.sqrt(9.0)
        );

        System.out.println(limit); // 10
        System.out.println(ratio); // 3.0
        // "now" tùy thời điểm thực thi.
    }
}
~~~

`OptionalInt.orElse(int)` nhận một giá trị `int` đã được đánh giá. `OptionalInt.orElseGet(IntSupplier)` nhận một callback với chữ ký `int getAsInt()`, được gọi khi OptionalInt rỗng. Tương tự có `LongSupplier` và `DoubleSupplier`.

~~~java
import java.util.OptionalInt;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

int present = OptionalInt.of(7).orElseGet(() -> {
    calls.incrementAndGet();
    return 99;
});

System.out.println(present);   // 7
System.out.println(calls.get()); // 0
~~~

**Khác biệt eager/lazy vẫn tồn tại**, chỉ là đầu vào/đầu ra của fallback là primitive. Những biến thể này không có đầy đủ mọi phương thức của `Optional<T>`; chẳng hạn `OptionalInt` trong Java 17 không có `map(IntUnaryOperator)` chuẩn.

### Không dùng OptionalInt để biểu diễn mọi lỗi

`OptionalInt.empty()` chỉ nói “không có số nguyên”. Nếu quá trình đọc số bị lỗi định dạng, timeout hoặc vi phạm miền giá trị, một kiểu kết quả lỗi rõ ràng có thể tốt hơn.

## 19. Hàm bậc cao: truyền chiến lược dự phòng thành một Supplier

Khi thiết kế một lớp có nhiều cách tạo mặc định, ta có thể **đưa phép tính dự phòng thành tham số** để tách chính sách ra khỏi logic chọn:

~~~java
import java.util.Objects;
import java.util.Optional;
import java.util.function.Supplier;

final class Fallbacks {
    private Fallbacks() {}

    static <T> T resolve(
        Optional<T> value,
        Supplier<? extends T> fallback
    ) {
        Objects.requireNonNull(value, "value");
        Objects.requireNonNull(fallback, "fallback");
        return value.orElseGet(fallback);
    }
}
~~~

Ví dụ sử dụng:

~~~java
import java.util.Optional;

String resolved = Fallbacks.resolve(
    Optional.empty(),
    () -> "GENERATED"
);

System.out.println(resolved); // GENERATED
~~~

Ở đây `fallback` là **một giá trị hàm**. Phương thức `resolve` không biết callback tính từ cấu hình, thời gian hay một hằng số; nó chỉ giữ hợp đồng “**gọi callback khi thiếu giá trị**”.

### Không chuyển nhầm thành API eager

Nếu viết:

~~~java
static <T> T resolveEager(Optional<T> value, T fallbackValue) {
    return value.orElse(fallbackValue);
}
~~~

người gọi:

~~~java
String result = resolveEager(
    Optional.of("CACHED"),
    loadDefault()
);
~~~

vẫn phải **chạy `loadDefault()` để tạo đối số** trước khi vào `resolveEager`. Việc đặt tên helper `resolveEager` không làm ngữ nghĩa đánh giá thay đổi.

Một API dự phòng lười nên nhận **`Supplier<? extends T>`**, và nếu muốn bắt lỗi cụ thể ở biên, có thể định nghĩa loại callback riêng hoặc kiểu kết quả thay vì giấu lỗi.

## 20. Không có memoization: Supplier có thể chạy nhiều lần

`orElseGet` chỉ quyết định **có gọi Supplier trong lời gọi hiện tại hay không**. Nó không ghi nhớ giá trị được Supplier trả về để dùng cho những lần sau.

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

class RepeatCalls {
    static void demo() {
        AtomicInteger count = new AtomicInteger();

        Supplier<String> fallback = () ->
            "created-" + count.incrementAndGet();

        Optional<String> missing = Optional.empty();

        System.out.println(missing.orElseGet(fallback)); // created-1
        System.out.println(missing.orElseGet(fallback)); // created-2
        System.out.println(count.get());                // 2
    }
}
~~~

**Một Optional rỗng không trở thành Optional có giá trị** chỉ vì đã gọi `orElseGet`. Optional vẫn rỗng, và những lần gọi tiếp theo có thể tính fallback mới.

Nếu yêu cầu “tính nhiều nhất một lần rồi dùng lại”, đó là bài toán **memoization hoặc cache có vòng đời rõ ràng**:

- Giá trị được cache theo khóa gì?
- Cache tồn tại trong một lời gọi, một request, một phiên làm việc hay toàn hệ thống?
- Có phải invalidation khi dữ liệu nguồn thay đổi không?
- Nếu nhiều luồng cùng yêu cầu thì cho phép tạo trùng hay phải đồng bộ?
- Nếu fallback thất bại, có cache lỗi không và khi nào thử lại?

Không nên tự xem `Supplier` như một `Lazy<T>` có bộ nhớ kết quả. Java `Supplier` chỉ là **hợp đồng gọi một hàm không tham số**, không tự bao gồm memoization.

### Snapshot là một giải pháp khi thật sự muốn chụp giá trị

~~~java
String computedOnce = loadDefault();
Supplier<String> fixed = () -> computedOnce;
~~~

`fixed.get()` sẽ trả giá trị đã chụp, nhưng **`loadDefault()` đã chạy ngay** khi tạo `computedOnce`. Lựa chọn này có thể đúng nếu phải đọc một snapshot sớm và giữ tính nhất quán, nhưng nó **không** phải cách tránh công việc ở nhánh Optional đã có giá trị.

## 21. Đồng thời và retry: lazy không có nghĩa chỉ chạy một lần trong hệ thống

Giả sử hai request đồng thời đều thấy cache trống:

~~~text
Request A                        Request B
   │                                │
Cache miss                        Cache miss
   │                                │
orElseGet(fetchFromStore)        orElseGet(fetchFromStore)
   │                                │
fetchFromStore()                 fetchFromStore()
   │                                │
   └────────── hai lần đọc kho dữ liệu ──────────┘
~~~

`orElseGet` **không cung cấp khóa, transaction, cache, exactly-once hay idempotency**. Nó chỉ trì hoãn gọi fallback tới thời điểm cần dự phòng **trong từng lời gọi**.

Một ví dụ đơn giản, chưa cần thread:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

for (int attempt = 0; attempt < 3; attempt++) {
    Optional.<String>empty().orElseGet(() -> {
        calls.incrementAndGet();
        return "value";
    });
}

System.out.println(calls.get()); // 3
~~~

Nếu fallback **gửi thông báo, tạo đơn hàng hoặc thực hiện một thanh toán**, nhiều request/retry có thể lặp hành động đó. Muốn đảm bảo đúng số lần thực hiện, cần **mã idempotency, transaction hoặc cơ chế điều phối** phù hợp.

### Khi fallback chỉ là tính toán thuần

Nếu Supplier thuần và không đọc dữ liệu mutable, gọi hai lần có thể chỉ gây **chi phí tính toán lặp**, không gây hiệu ứng nghiệp vụ trùng. Đây là một lý do nên tách:

~~~text
Đọc/ghi hệ thống ngoài  →  nhận dữ liệu/snapshot
                              │
                              ▼
                      hàm biến đổi thuần
                              │
                              ▼
                    giá trị kết quả mới
                              │
                              ▼
                    bước lưu/điều phối I/O
~~~

Việc dùng `Optional` trong lõi tính toán thuần vẫn có ích, nhưng nó không thay thế những ràng buộc của hệ lưu trữ.

## 22. Trường hợp cache và database: thiết kế rõ chính sách fallback

Xét một API tìm người dùng:

~~~java
import java.util.Optional;

record UserView(String id, String displayName) {}

interface UserCache {
    Optional<UserView> find(String id);
}

interface UserRepository {
    Optional<UserView> find(String id);
}

final class UserLookupService {
    private final UserCache cache;
    private final UserRepository repository;

    UserLookupService(
        UserCache cache,
        UserRepository repository
    ) {
        this.cache = cache;
        this.repository = repository;
    }

    Optional<UserView> find(String id) {
        return cache.find(id)
            .or(() -> repository.find(id));
    }
}
~~~

Hợp đồng của `find` là **tìm trong cache trước**, nếu không thấy thì **tìm trong repository**, và vẫn có thể trả Optional rỗng. Repository không được gọi khi cache có giá trị, vì `or` hoãn Supplier.

Nếu caller muốn một người dùng mặc định:

~~~java
UserView selected = service.find("u-1")
    .orElseGet(() -> new UserView(
        "anonymous",
        "Khách"
    ));
~~~

Nếu caller muốn trả lỗi khi không có người dùng:

~~~java
UserView required = service.find("u-1")
    .orElseThrow(() ->
        new IllegalArgumentException("user not found")
    );
~~~

**Không nên trộn ba chính sách** “đọc cache”, “đọc repository” và “chọn mặc định hoặc lỗi” vào một callback khổng lồ nếu chúng cần kiểm thử, đo lường hoặc quản lý lỗi khác nhau. Mỗi bước có một hợp đồng rõ sẽ giúp mã dễ hiểu hơn.

### Cache miss không đồng nghĩa database call an toàn

Trong thực tế, `repository.find(id)` có thể gặp lỗi mạng hoặc timeout. Điều đó khác với trả `Optional.empty()`. Nếu hệ thống phải phân biệt **không tìm thấy** với **không truy cập được kho dữ liệu**, phương thức repository nên công bố loại lỗi phù hợp, ví dụ exception có kiểu hoặc một `Result<Optional<UserView>, StorageError>`.

Hơn nữa, bản ví dụ chưa **ghi dữ liệu mới vào cache**. Nếu nghiệp vụ muốn cache-aside thật sự, phải thêm bước cập nhật cache và quyết định thời điểm, TTL, đồng thời, retry. Bổ sung những hiệu ứng đó một cách có chủ đích; đừng suy rằng `orElseGet` hoặc `or` tự nhớ kết quả.

## 23. Kiểm thử tự động: xác nhận giá trị và số lần gọi

Một kiểm thử chỉ so sánh `String` trả về có thể bỏ sót lỗi thời điểm đánh giá. Hãy kiểm tra **cả kết quả lẫn số lần fallback được gọi**.

Đây là chương trình độc lập có thể biên dịch và chạy bằng Java 17:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class OptionalFallbackChecks {
    private OptionalFallbackChecks() {}

    private static void assertEquals(
        Object expected,
        Object actual
    ) {
        if (!java.util.Objects.equals(expected, actual)) {
            throw new AssertionError(
                "expected=" + expected + ", actual=" + actual
            );
        }
    }

    static String compute(AtomicInteger calls) {
        calls.incrementAndGet();
        return "DEFAULT";
    }

    static void testPresentWithOrElse() {
        AtomicInteger calls = new AtomicInteger();

        String result = Optional.of("READY")
            .orElse(compute(calls));

        assertEquals("READY", result);
        assertEquals(1, calls.get());
    }

    static void testPresentWithOrElseGet() {
        AtomicInteger calls = new AtomicInteger();

        String result = Optional.of("READY")
            .orElseGet(() -> compute(calls));

        assertEquals("READY", result);
        assertEquals(0, calls.get());
    }

    static void testEmptyWithOrElse() {
        AtomicInteger calls = new AtomicInteger();

        String result = Optional.<String>empty()
            .orElse(compute(calls));

        assertEquals("DEFAULT", result);
        assertEquals(1, calls.get());
    }

    static void testEmptyWithOrElseGet() {
        AtomicInteger calls = new AtomicInteger();
        Supplier<String> fallback = () -> compute(calls);

        String result = Optional.<String>empty()
            .orElseGet(fallback);

        assertEquals("DEFAULT", result);
        assertEquals(1, calls.get());
    }

    static void testNoMemoization() {
        AtomicInteger calls = new AtomicInteger();
        Optional<String> empty = Optional.empty();

        empty.orElseGet(() -> compute(calls));
        empty.orElseGet(() -> compute(calls));

        assertEquals(2, calls.get());
    }

    static void testThrowingSupplier() {
        String present = Optional.of("READY")
            .orElseGet(() -> {
                throw new AssertionError(
                    "fallback must not run"
                );
            });

        assertEquals("READY", present);

        boolean failed = false;
        try {
            Optional.<String>empty().orElseGet(() -> {
                throw new IllegalStateException("missing");
            });
        } catch (IllegalStateException expected) {
            failed = true;
        }
        assertEquals(true, failed);
    }

    public static void main(String[] args) {
        testPresentWithOrElse();
        testPresentWithOrElseGet();
        testEmptyWithOrElse();
        testEmptyWithOrElseGet();
        testNoMemoization();
        testThrowingSupplier();

        System.out.println("All checks passed");
    }
}
~~~

Kết quả mong đợi:

~~~text
All checks passed
~~~

Ta cố ý dùng `AtomicInteger` làm bộ đếm để **quan sát lời gọi** trong kiểm thử. Nó không có nghĩa callback trong lõi nghiệp vụ nên thay đổi một counter chung. Trong bài thực tế, ta có thể dùng *test double* hoặc một repository giả ghi nhận số lần truy vấn.

### Tại sao kiểm thử kiểu này quan trọng?

Hai đoạn mã:

~~~java
String x = Optional.of("READY").orElse(expensive());
String y = Optional.of("READY").orElseGet(() -> expensive());
~~~

có thể cho cùng `"READY"`. Nếu kiểm thử chỉ xác nhận chuỗi kết quả, nó sẽ không nhận ra việc code thứ nhất **gọi `expensive()` không cần thiết**. Với fallback gửi yêu cầu mạng hoặc ghi log, đó là khác biệt nghiệp vụ rõ rệt.

### Không cần dựa vào thứ tự log của nhiều thread

Để kiểm tra ngữ nghĩa fallback, một kiểm thử **tuần tự, xác định** đã đủ chỉ ra sự khác biệt. Các kiểm thử đồng thời nên kiểm tra bất biến/correctness phù hợp, không nên ép thứ tự chính xác của các callback không có hợp đồng thứ tự.

## 24. Kiểm thử Supplier được tạo ở thời điểm nào

Một kiểm thử nâng cao nên tách ba việc:

1. **Tạo Supplier**.
2. **Gọi `get()` của Supplier**.
3. **Tính kết quả fallback**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.function.Supplier;

class SupplierCreationChecks {
    static Supplier<String> factory(List<String> trace) {
        trace.add("factory");
        return () -> {
            trace.add("get");
            return "DEFAULT";
        };
    }

    static void demo() {
        List<String> trace1 = new ArrayList<>();

        String first = Optional.of("READY")
            .orElseGet(factory(trace1));

        System.out.println(first);  // READY
        System.out.println(trace1); // [factory]

        List<String> trace2 = new ArrayList<>();

        String second = Optional.of("READY")
            .orElseGet(() -> factory(trace2).get());

        System.out.println(second); // READY
        System.out.println(trace2); // []

        List<String> trace3 = new ArrayList<>();

        String third = Optional.<String>empty()
            .orElseGet(() -> factory(trace3).get());

        System.out.println(third);  // DEFAULT
        System.out.println(trace3); // [factory, get]
    }
}
~~~

Ba dấu vết thể hiện chính xác:

- `orElseGet(factory(trace1))` **chạy factory trước**, chỉ hoãn `get()`.
- `orElseGet(() -> factory(trace2).get())` **hoãn cả factory lẫn `get()`**.
- Khi Optional rỗng, thân lambda được gọi và tạo Supplier trước khi gọi `get()`.

Điều này cũng giúp phát hiện lỗi do refactor từ `() -> makeService().getValue()` thành `makeService()::getValue`: **receiver của method reference được tính sớm hơn**, dù kết quả fallback vẫn chỉ được yêu cầu khi thiếu giá trị.

## 25. Những luật giá trị và giới hạn của việc tái cấu trúc

Trong một mô hình **không có tác dụng phụ**, các giá trị fallback thường có các quan hệ đơn giản.

Với `x != null` và một giá trị dự phòng `d` đã được tính:

\[
\operatorname{Optional.of}(x).\operatorname{orElse}(d) = x
\]

\[
\operatorname{Optional.of}(x).\operatorname{orElseGet}(()\rightarrow d) = x
\]

Và với Optional rỗng:

\[
\operatorname{Optional.empty}().\operatorname{orElse}(d) = d
\]

\[
\operatorname{Optional.empty}().\operatorname{orElseGet}(()\rightarrow d) = d
\]

Nhưng các phương trình này chỉ so sánh **giá trị cuối cùng**. Chúng không nói rằng hai chương trình có cùng **dấu vết hiệu ứng, thời điểm I/O, số lần cấp phát hay exception**.

### Tương đương theo giá trị không phải tương đương quan sát

~~~java
import java.util.Optional;

static String fallbackWithLog() {
    System.out.println("fallback log");
    return "DEFAULT";
}

String a = Optional.of("PRESENT")
    .orElse(fallbackWithLog());

String b = Optional.of("PRESENT")
    .orElseGet(() -> fallbackWithLog());
~~~

`a` và `b` đều bằng `"PRESENT"`, nhưng chương trình thứ nhất có một dòng log, chương trình thứ hai không có. Nếu fallback ném exception thì ngay cả **khả năng hoàn thành** của biểu thức cũng có thể khác.

Khi hai hàm đều thuần và không có ngoại lệ, gọi fallback sớm có thể chỉ khác **chi phí thực hiện**. Nhưng nếu kết quả tính từ đồng hồ, ngẫu nhiên hoặc trạng thái mutable, ngay cả khi callback không ghi dữ liệu ra ngoài, thời điểm đọc cũng có thể ảnh hưởng giá trị trả về ở nhánh thiếu.

### Không được tự do hoán đổi các bước xử lý

Ví dụ:

~~~java
import java.util.Optional;

String a = Optional.of("  ")
    .map(String::trim)
    .filter(text -> !text.isEmpty())
    .orElseGet(() -> "UNKNOWN");

String b = Optional.of("  ")
    .orElseGet(() -> "UNKNOWN")
    .trim();

System.out.println(a); // UNKNOWN
System.out.println(b); // chuỗi rỗng
~~~

Ở `a`, việc trim và filter **có thể biến Optional có giá trị thành Optional rỗng**; fallback vì thế được chọn. Ở `b`, Optional ban đầu có giá trị, nên fallback không được chọn và chỉ trim kết quả sau đó.

**Quy tắc:** `map/filter` trước điểm fallback có thể làm thay đổi **điều kiện cần chạy Supplier**. Đừng dịch chuyển `orElseGet` qua các phép biến đổi chỉ để code “ngắn hơn” khi chưa chứng minh cùng ngữ nghĩa.

## 26. Đo hiệu năng có trách nhiệm

Lựa chọn `orElseGet` thường hợp lý về nghĩa khi fallback tốn kém, nhưng một tuyên bố hiệu năng cụ thể cần có phép đo.

Các câu hỏi trước khi benchmark:

- Optional **thường có giá trị** hay **thường rỗng** trong dữ liệu thật?
- Fallback chỉ tạo chuỗi ngắn hay thực hiện I/O, tính toán nặng?
- Supplier có phải tạo một object mới không, hay JVM tối ưu/cached?
- Fallback có thể được JIT loại bỏ vì kết quả không được dùng ở nhánh có giá trị không?
- Đang đo chi phí fallback, chi phí lambda, hay chi phí của toàn bộ dịch vụ?
- Khi tải đồng thời, phần tốn thời gian nhất nằm ở Java hay kho dữ liệu?

### Vì sao microbenchmark tự viết có thể gây hiểu nhầm?

~~~java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    Optional.of("READY").orElse(buildString());
}

long elapsed = System.nanoTime() - start;
~~~

Đây **không phải benchmark đáng tin cậy**: JIT có thể tối ưu khi kết quả không được quan sát; vòng lặp có thể chưa được warmup; thời gian bị nhiễu bởi GC và tải hệ thống. Thậm chí biểu thức fallback thuần có thể được tối ưu mạnh hơn mô hình nguồn cho thấy, dù **ngữ nghĩa đánh giá đối số ở mức Java vẫn là eager**.

Với phép đo vi mô có ý nghĩa, hãy dùng JMH hoặc công cụ phù hợp, có **warmup, fork, dữ liệu đại diện, kết quả được tiêu thụ đúng cách và báo cáo biến động**.

### Một ma trận thí nghiệm hữu ích

| Tình huống | So sánh | Điều cần quan sát |
| --- | --- | --- |
| Optional có giá trị, fallback thuần/rẻ | `orElse` và `orElseGet` | Chi phí cơ sở, JIT |
| Optional có giá trị, fallback tốn CPU | Hai cách | Công việc bị bỏ nhưng vẫn được đánh giá ở mức ngôn ngữ; tối ưu JIT |
| Optional rỗng, fallback tốn CPU | Hai cách | Cả hai đều tạo fallback, overhead khác |
| Optional có giá trị, fallback I/O | Hai cách | Số lần I/O và latency end-to-end |
| Optional rỗng, fallback I/O | Hai cách | Latency và chính sách lỗi |
| Nhiều request cùng cache miss | Thiết kế fallback và cache | Truy cập trùng, contention, idempotency |

**Không dùng I/O thật với tài nguyên bên ngoài trong một microbenchmark đơn giản nếu không kiểm soát được side effect**. Có thể dùng test double để đo **số lần gọi**, còn thử nghiệm end-to-end để đo hiệu ứng mạng và hạ tầng trong môi trường an toàn.

## 27. Những hiểu lầm thường gặp

| Nhận định hoặc cách viết | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “`orElse` chỉ tính fallback khi Optional rỗng.” | Sai về thứ tự đánh giá đối số | Biểu thức fallback được đánh giá trước lời gọi |
| “`orElseGet` hoãn tất cả mọi thứ.” | Supplier có thể được tạo bằng biểu thức có hiệu ứng | Nó hoãn **`Supplier.get()`**, không hoãn việc đánh giá biểu thức đối số |
| “Method reference luôn tương đương lambda.” | Receiver expression có thể được đánh giá sớm | `makeSource()::get` khác `() -> makeSource().get()` về thời điểm |
| “`orElseGet` luôn nhanh hơn.” | Fallback hằng số rẻ; JIT có thể tối ưu | Chọn theo ngữ nghĩa; đo khi hiệu năng quan trọng |
| “Dùng Supplier thì mã thuần.” | Supplier có thể đọc/ghi trạng thái, I/O hoặc ném lỗi | Tính thuần do **hành vi**, không do kiểu callback |
| “Một Optional rỗng sẽ cache fallback.” | Không có memoization | Mỗi `orElseGet` trên Optional rỗng có thể gọi Supplier lại |
| “`orElseGet` luôn trả giá trị không null.” | Supplier có thể trả null | Xác thực hợp đồng fallback |
| “`Optional.empty()` là mọi loại lỗi.” | Không có thông tin nguyên nhân | Dùng Result/Either hoặc exception thích hợp |
| “`orElseThrow` tạo exception ngay.” | Với Supplier, exception chỉ được tạo khi thiếu | Đường có giá trị không gọi exception supplier |
| “`Optional.map` được hoãn tới orElseGet.” | `map` chạy mapper ngay khi Optional có giá trị | Chỉ fallback của `orElseGet` là lazy |
| “orElseGet bảo vệ khỏi cập nhật trùng khi retry.” | Không cung cấp transaction/cache | Thiết kế idempotency và điều phối riêng |
| “Dùng `orElse(null)` là luôn vô hại.” | Có thể làm null rò vào API về sau | Giữ Optional hoặc chọn mặc định có nghĩa |
| “Có thể dùng `orElseGet` để trả Optional dự phòng.” | Chữ ký trả `T` | Dùng `Optional.or` khi fallback cũng trả Optional |
| “`ifPresentOrElse` là một orElse trả kết quả.” | Nó trả `void` | Dùng cho hai hành động, không phải phép lấy giá trị |

Một lỗi thường xuất phát từ việc đọc **giá trị cuối cùng** mà không xét **thứ tự thực thi**. Khi gặp khác biệt khó hiểu, hãy ghi ra ba thứ: **Optional có hay không**, **biểu thức đối số làm gì** và **thân Supplier được gọi ở nhánh nào**.

## 28. Bài tập thực hành

Hãy dự đoán kết quả **trước khi chạy**. Khi đề yêu cầu xét log hoặc số lần gọi, đừng chỉ ghi giá trị trả về. Các ví dụ dùng Java 17 và tên hàm minh họa; nếu xây chương trình kiểm thử, hãy định nghĩa hàm hoặc test double phù hợp.

### Bài 1 — Hai kết quả bằng nhau, dấu vết khác nhau

Cho:

~~~java
static String build() {
    System.out.println("building");
    return "DEFAULT";
}

String a = Optional.of("READY").orElse(build());
String b = Optional.of("READY").orElseGet(() -> build());
~~~

Dự đoán hai giá trị và số dòng `"building"`. Giải thích điều gì xảy ra nếu thay `Optional.of("READY")` bằng `Optional.<String>empty()`.

### Bài 2 — Đối số được đánh giá khi nào?

Viết lại lời gọi `orElse(expensive())` thành các dòng có biến trung gian để làm rõ thứ tự đánh giá. Sau đó viết phiên bản `orElseGet(() -> expensive())`. Mô tả chính xác thời điểm `expensive()` được gọi trong hai nhánh present/empty.

### Bài 3 — Tạo Supplier khác gọi Supplier

Cho `buildSupplier()` in `"factory"` và Supplier do nó trả về in `"get"`. So sánh:

~~~java
Optional.of("READY").orElseGet(buildSupplier());
Optional.of("READY").orElseGet(() -> buildSupplier().get());
Optional.<String>empty().orElseGet(buildSupplier());
~~~

Hãy viết **thứ tự từng dòng in ra**. Nêu trường hợp Supplier được tạo nhưng không được gọi.

### Bài 4 — Method reference có receiver

Cho `newSource()` ghi log và trả một đối tượng `Source` có phương thức `load()`. Dự đoán:

~~~java
optional.orElseGet(newSource()::load);
optional.orElseGet(() -> newSource().load());
~~~

trong trường hợp Optional present và empty. Chỉ ra thời điểm gọi `newSource()` và `load()` ở từng cách.

### Bài 5 — Bắt và trả giá trị từ cấu hình

Thiết kế một `Settings` có trường `defaultName` mutable. Tạo hai Supplier:

1. Supplier đọc `settings.defaultName()` khi gọi `get()`.
2. Supplier trả một biến cục bộ `snapshot` đã lấy trước khi cấu hình thay đổi.

Đổi cấu hình rồi gọi hai Supplier. Giải thích cách nào diễn đạt “đọc cấu hình mới nhất” và cách nào diễn đạt “dùng cấu hình cố định cho request”.

### Bài 6 — Fallback tạo lỗi

Viết `loadDefault()` ném `IllegalStateException`. Kiểm thử `orElse(loadDefault())` và `orElseGet(() -> loadDefault())` trên Optional có giá trị. Giải thích vì sao cùng một giá trị hiện hữu nhưng một cách có thể thất bại.

### Bài 7 — Chọn API đúng với chính sách thiếu giá trị

Với bốn yêu cầu, hãy chọn `orElse`, `orElseGet`, `orElseThrow` hoặc `or`:

- Khi thiếu biệt danh thì hiển thị `"Ẩn danh"`.
- Khi thiếu cấu hình thì gọi repository để lấy giá trị.
- Khi thiếu khóa xác thực bắt buộc thì báo lỗi.
- Khi cache không có bản ghi, thử repository cũng trả Optional.

Giải thích **kiểu trả về** và **thời điểm chạy fallback**.

### Bài 8 — map/filter và ranh giới fallback

Cho `Optional.of("  ")`. Viết pipeline `map(String::trim).filter(...).orElseGet(...)` và so sánh với `orElseGet(...).trim()`. Dự đoán kết quả, từ đó chỉ ra lý do **dịch chuyển `orElseGet`** có thể thay đổi điều kiện chọn mặc định.

### Bài 9 — Primitive Optional

Tạo `OptionalInt.of(42)` và `OptionalInt.empty()`. Sử dụng `orElse(0)` và `orElseGet(IntSupplier)` với một bộ đếm. Kiểm tra fallback chỉ được gọi khi thiếu số. Giải thích ưu điểm của `OptionalInt` so với `Optional<Integer>` ở một API xử lý primitive.

### Bài 10 — Không có memoization

Tạo Supplier tăng một bộ đếm và trả `"generated-" + counter`. Gọi `orElseGet` ba lần trên **cùng một Optional rỗng**. Dự đoán ba kết quả, sau đó đề xuất một cơ chế cache/memoization có phạm vi phù hợp nếu nghiệp vụ cần chỉ tính một lần.

### Bài 11 — Truy vấn dự phòng và kiểm thử

Thiết kế một service với hai nguồn: cache và repository. Khi cache có giá trị, kiểm thử repository **không bị gọi**. Khi cache rỗng, kiểm thử repository được gọi đúng một lần trong **một lời gọi service**. Xử lý trường hợp repository cũng không tìm thấy bằng Optional rỗng, và phân biệt nó với lỗi kết nối.

### Bài 12 — Retry và tác dụng phụ

Giả sử fallback gửi thông báo khi Optional rỗng. Hai request cùng kiểm tra một cache và đều nhìn thấy rỗng. Mô tả vì sao `orElseGet` **không ngăn gửi hai thông báo**. Đề xuất ranh giới I/O, khóa/transaction hoặc idempotency key phù hợp. Nếu chỉ thay fallback bằng một hàm thuần tạo payload, phần nào của vấn đề được giải quyết và phần nào vẫn cần tầng điều phối?

## 29. Checklist khi xử lý giá trị thiếu bằng Optional

Trước khi chọn `orElse` hay `orElseGet`, hãy tự hỏi:

1. **Optional có thể chứa gì?** Giá trị hợp lệ hay còn có trạng thái lỗi chưa được mô hình hóa?
2. **Fallback là giá trị hay phép tính?** Nếu chỉ là literal hoặc biến có sẵn, `orElse` thường đủ.
3. **Fallback có tốn CPU, I/O hoặc tạo object không?** Nếu chỉ cần khi thiếu, ưu tiên Supplier.
4. **Fallback có tác dụng phụ không?** Ghi log, gửi thông báo, tạo UUID, đọc đồng hồ hoặc cập nhật dữ liệu sẽ làm khác dấu vết thực thi.
5. **Biểu thức tạo Supplier có tốn kém không?** `orElseGet(factory())` vẫn gọi `factory()` trước khi quyết định nhánh.
6. **Method reference có receiver được tính động không?** `makeSource()::get` đánh giá `makeSource()` lúc tạo reference.
7. **Lambda đọc dữ liệu lúc nào?** Có cần snapshot hay cấu hình mới nhất? Dữ liệu mutable có được đồng bộ đúng không?
8. **Fallback có thể ném exception hoặc trả null không?** Định nghĩa chính sách rõ ràng thay vì mặc định rằng Optional đã giải quyết mọi lỗi.
9. **Fallback cũng trả Optional không?** Nếu có, dùng `or` hoặc `flatMap` theo mục đích, không cố ép thành `T`.
10. **Giá trị có bắt buộc tồn tại không?** Dùng `orElseThrow` hoặc kiểu lỗi khi không được phép có mặc định.
11. **Supplier có bị gọi nhiều lần hoặc đồng thời không?** `orElseGet` không memoize và không đồng bộ.
12. **Đã kiểm thử nhánh present và empty chưa?** Kiểm tra kết quả, số lần gọi, ngoại lệ và trạng thái bên ngoài.
13. **Có đang nhầm Optional với Stream không?** `map` của Optional thực thi ngay theo điều kiện present; không đợi terminal operation.
14. **Hiệu năng có thực sự quan trọng không?** Đo cả tỷ lệ cache hit/miss và chi phí end-to-end trước khi tối ưu vi mô.

## Ghi nhớ

**`orElse(value)` nhận một giá trị đã được tính, nên biểu thức fallback đặt trong đối số được Java đánh giá trước lời gọi, kể cả khi Optional đã có giá trị.** **`orElseGet(supplier)` nhận một hàm bậc không và chỉ gọi `Supplier.get()` khi Optional rỗng.** Vì vậy, hai cách viết có thể cho **cùng kết quả trả về nhưng khác hiệu năng, log, I/O, ngoại lệ và thời điểm quan sát trạng thái**.

Phải phân biệt **tạo Supplier** với **thực thi Supplier**: `orElseGet(makeSupplier())` vẫn gọi `makeSupplier()` ngay, còn `orElseGet(() -> makeSupplier().get())` mới hoãn cả việc tạo. Method reference có receiver như `makeSource()::load` cũng đánh giá receiver khi tạo reference; lambda `() -> makeSource().load()` thì hoãn bước đó.

Trong **Functional Programming**, `Optional` giúp biểu diễn rõ việc thiếu giá trị, còn `Supplier` giúp chuyển **một phép tính** thành **giá trị có thể thực thi theo điều kiện**. Tuy nhiên, cả hai không tự bảo đảm tính thuần, memoization, transaction hay an toàn đồng thời. Hãy chọn `orElse` cho **dự phòng đã sẵn có**, `orElseGet` cho **phép tính chỉ cần khi thiếu**, `or` khi nguồn dự phòng cũng trả Optional và `orElseThrow` khi thiếu giá trị là lỗi; đồng thời giữ rõ ranh giới tác dụng phụ để mã Java dễ suy luận, kiểm thử và bảo trì.
