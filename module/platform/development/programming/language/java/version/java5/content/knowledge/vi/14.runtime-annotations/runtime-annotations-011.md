# Chi phí tra cứu và quản lý bộ nhớ đệm annotation lúc chạy

## 1. Vì sao cần quan tâm tới chi phí tra cứu annotation?

Trong nhiều ứng dụng Java, annotation là cách khai báo siêu dữ liệu cho một lớp, phương thức hoặc trường. Chẳng hạn, một thư viện có thể tìm các phương thức mang `@Handler` để xây dựng bảng định tuyến, hoặc tìm `@Retry` để đọc cấu hình thử lại.

Cơ chế annotation có từ Java 5 và vẫn được sử dụng rộng rãi trong Java hiện đại. Khi kiểu annotation được khai báo `@Retention(RetentionPolicy.RUNTIME)`, chương trình có thể đọc siêu dữ liệu của kiểu đó bằng Java Reflection API, ví dụ:

```java
MyPolicy policy = MyService.class.getAnnotation(MyPolicy.class);
```

Một lần tra cứu đơn lẻ thường không phải vấn đề lớn. Nhưng việc đọc annotation lặp đi lặp lại trong đường xử lý nhiều yêu cầu có thể làm phát sinh công việc không cần thiết, nhất là khi ứng dụng còn phải tìm phương thức, duyệt tập annotation, đọc các phần tử và dựng cấu hình tương ứng.

**Mục tiêu bài học** của chương **Annotation lúc chạy** trong module `JAVA_VERSION_JAVA5` là hiểu chính xác chi phí nào cần chú ý, trường hợp nào đáng cache, cách quản lý cache an toàn và các giới hạn của cơ chế cache. Các ví dụ sử dụng API chuẩn vẫn có ích trong Java ngày nay, tránh phụ thuộc kỹ thuật hoặc thư viện đã lỗi thời.

**Nguyên tắc quan trọng:** không mặc định `getAnnotation()` luôn chậm. JVM và thư viện lõi Java có thể thực hiện tối ưu hóa hoặc tái sử dụng siêu dữ liệu nội bộ. Cache ở cấp ứng dụng chỉ có giá trị khi loại bỏ được công việc thực tế và không gây thêm vấn đề về bộ nhớ, tính đúng đắn hoặc đồng thời.

## 2. Tra cứu annotation ở runtime diễn ra như thế nào?

Ví dụ định nghĩa annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServicePolicy {
    String owner();
    int timeoutSeconds() default 30;
}
```

Sử dụng trên một lớp:

```java
@ServicePolicy(owner = "orders-team", timeoutSeconds = 15)
final class OrderService {
}
```

Đọc metadata:

```java
ServicePolicy policy = OrderService.class.getAnnotation(ServicePolicy.class);

if (policy == null) {
    throw new IllegalStateException("Thiếu @ServicePolicy");
}

String owner = policy.owner();
int timeout = policy.timeoutSeconds();
```

Bản thân `policy` là một đối tượng có giao diện của kiểu annotation; chương trình đọc các phần tử bằng cách gọi `owner()` và `timeoutSeconds()`. Annotation không tự tạo timeout, kiểm soát quyền hoặc hành vi xử lý: đó là trách nhiệm của mã đọc và sử dụng metadata.

### 2.1. Các mức công việc cần phân biệt

| Công việc | Ví dụ | Điều có thể phát sinh |
| --- | --- | --- |
| Xác định phần tử cần tra cứu | `SomeClass.class`, `Class.getDeclaredMethod(...)` | Tìm kiếm hoặc tạo đối tượng phản chiếu phù hợp |
| Tra cứu annotation | `type.getAnnotation(ServicePolicy.class)` | Kiểm tra metadata, sử dụng cấu trúc nội bộ của JDK |
| Truy cập phần tử annotation | `policy.owner()` | Trả giá trị, xử lý proxy hoặc mảng annotation tùy phần tử |
| Diễn giải metadata thành cấu hình ứng dụng | `new HandlerConfig(owner, timeout)` | Cấp phát đối tượng, kiểm tra quy tắc, hợp nhất cấu hình |
| Thực hiện hành vi đã cấu hình | Chạy handler, retry, ghi log | Chi phí riêng của nghiệp vụ, thường lớn hơn phần tra cứu |

Phải phân biệt **chi phí API reflection** với **chi phí công việc ứng dụng tự làm sau khi đọc reflection**. Ví dụ quét tất cả phương thức của một lớp rồi phân tích nhiều annotation có thể đắt hơn việc tra cứu một annotation đã biết trên một `Class<?>`.

Không có cam kết chung trong Java Language Specification rằng `getAnnotation()` có độ phức tạp thời gian cố định hay một thời lượng cố định. Chi phí thực tế phụ thuộc phiên bản JDK, trạng thái nạp lớp, kiểu phần tử, số annotation, dữ liệu cần trích xuất và cách mã sử dụng API.

### 2.2. Những API thường gặp

`java.lang.reflect.AnnotatedElement` là giao diện chung cho nhiều phần tử có thể đọc annotation, bao gồm `Class`, `Method`, `Field`, `Constructor` và `Package`.

| API | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `getAnnotation(A.class)` | Lấy annotation theo kiểu hoặc `null` | Với lớp, có thể xét `@Inherited` theo hợp đồng API |
| `getDeclaredAnnotation(A.class)` | Lấy annotation **khai báo trực tiếp** hoặc `null` | Phù hợp khi không muốn xét kế thừa trên lớp |
| `isAnnotationPresent(A.class)` | Kiểm tra sự hiện diện | Không bảo đảm rẻ hơn `getAnnotation()` |
| `getAnnotations()` | Lấy mảng annotation hiện diện | Không nên gọi nếu chỉ cần một kiểu đã biết |
| `getDeclaredAnnotations()` | Lấy mảng annotation khai báo trực tiếp | Người gọi vẫn phải lọc kiểu nếu cần |
| `getAnnotationsByType(A.class)` | Lấy các annotation theo kiểu, gồm quy tắc repeatable | Có thể trả mảng; dùng khi cần đầy đủ annotation lặp |

**Chọn API theo ngữ nghĩa trước khi tối ưu.** `getDeclaredAnnotation` không tương đương hoàn toàn với `getAnnotation` trên lớp có liên quan tới `@Inherited`. Với phương thức, annotation đặt trên phương thức cha không tự được truyền cho phương thức ghi đè chỉ vì khai báo kiểu annotation có `@Inherited`.

Nếu chỉ cần hỏi một lớp có `@ServicePolicy` hay không, `isAnnotationPresent(ServicePolicy.class)` thể hiện ý định rõ ràng. Không suy đoán rằng việc gọi phương thức này chắc chắn nhanh hơn lấy annotation: vẫn cần đo đạc trên môi trường thực tế.

## 3. Vì sao tra cứu lặp lại có thể lãng phí?

Một thiết kế dễ gặp là kiểm tra metadata trên mỗi yêu cầu:

```java
static int timeoutFor(Class<?> serviceType) {
    ServicePolicy policy = serviceType.getAnnotation(ServicePolicy.class);
    return policy != null ? policy.timeoutSeconds() : 30;
}
```

Giả sử endpoint cố định được gọi nhiều lần mỗi giây. Chữ ký và annotation của lớp không thay đổi giữa các yêu cầu thông thường, nhưng mã trên vẫn đi qua API reflection để tìm cùng thông tin.

Có ba cách tiếp cận phổ biến:

1. **Đọc một lần khi khởi tạo:** nếu đã biết tập lớp cần xử lý, tạo cấu hình và bảng định tuyến khi ứng dụng khởi động, sau đó sử dụng đối tượng cấu hình đã xây dựng.
2. **Tra cứu theo nhu cầu rồi cache:** khi tập lớp hoặc phương thức được khám phá dần, dùng một cache có vòng đời và khóa phù hợp.
3. **Tra cứu trực tiếp:** với mã quản trị hiếm chạy, số phần tử nhỏ hoặc API không nằm trên đường nóng, cách đơn giản nhất có thể là không cần cache.

Đặt cache không đồng nghĩa tất cả đường xử lý sẽ nhanh hơn. Bản thân cache có chi phí tra khóa, giữ bộ nhớ, đồng bộ và làm mới dữ liệu. Một phép tra cứu đã rẻ có thể không bù được chi phí này.

### 3.1. Dữ liệu nào nên cache?

Thường nên cache **kết quả diễn giải nghiệp vụ** thay vì cache riêng đối tượng annotation:

```text
Class/Method
   |
   v
Tra cứu annotation + xác thực giá trị
   |
   v
Tạo cấu hình bất biến (Policy, HandlerMetadata, ...)
   |
   v
Cache cấu hình đã xử lý
   |
   v
Yêu cầu tiếp theo dùng cấu hình trực tiếp
```

Ví dụ, nếu chương trình luôn cần `owner` và `timeoutSeconds`, giữ một cấu hình gồm hai trường này sẽ tránh lặp lại cả bước tra cứu lẫn bước diễn giải dữ liệu.

Một số annotation có phần tử mảng, chẳng hạn `String[] roles()`. API annotation trả về mảng theo hợp đồng bảo vệ tính bất biến. Khi đưa các giá trị đó vào một cấu hình cache dùng chung, nên sao chép hoặc chuyển thành cấu trúc bất biến để mã gọi không vô tình sửa dữ liệu đang chia sẻ.

## 4. Thiết kế cache: khóa, giá trị và vòng đời

Trước khi chọn `Map` hay `ClassValue`, xác định rõ **khóa** và **giá trị** mà ứng dụng cần giữ.

| Câu hỏi | Ví dụ lựa chọn | Vì sao quan trọng |
| --- | --- | --- |
| Metadata gắn ở đâu? | `Class<?>`, `Method`, `Field` | Mỗi loại phần tử có cách nhận diện và ngữ nghĩa khác nhau |
| Cần đọc annotation nào? | `ServicePolicy.class`, `Retry.class` | Nếu có nhiều kiểu annotation, cache phải phân biệt chúng |
| API tra cứu nào được dùng? | Declared, inherited, repeatable | Kết quả có thể khác nhau theo quy tắc truy vấn |
| Giá trị cache là gì? | DTO bất biến, `Optional<T>`, sentinel | Tránh phải xử lý lại hoặc nhầm dữ liệu vắng mặt |
| Cache tồn tại bao lâu? | Trong request, trong một thành phần, toàn ứng dụng | Tác động đến bộ nhớ và tính đúng đắn |
| Có nạp lớp động không? | Plugin, container, nhiều classloader | Cache giữ `Class`/`Method` quá lâu có thể cản giải phóng lớp |

Một cache `Class<?> → Metadata` phù hợp nếu chỉ đọc **một kiểu annotation xác định** cho mỗi lớp. Nếu muốn cache mọi kiểu annotation và nhiều chế độ truy vấn, không thể dùng duy nhất `Class<?>` làm khóa mà bỏ qua loại annotation hoặc chế độ tìm kiếm.

Có thể biểu diễn rõ:

```text
CacheKey = (phần tử phản chiếu, kiểu annotation, quy tắc tra cứu)
CacheValue = metadata đã chuẩn hóa hoặc trạng thái "không có"
```

Khi cache được thiết kế riêng cho một annotation duy nhất và một kiểu phần tử duy nhất, một số thành phần của khóa đã cố định trong lớp quản lý cache nên có thể lược khỏi khóa thực tế.

## 5. Cache theo lớp với ClassValue: lựa chọn hữu ích trong Java hiện đại

`java.lang.ClassValue<T>` được bổ sung từ **Java 7**. Nó cho phép gắn một giá trị tính toán với một đối tượng `Class<?>` mà không cần ứng dụng tự quản lý một `HashMap<Class<?>, T>` sống mãi. Đây là lựa chọn đáng cân nhắc khi metadata cần cache **theo lớp**, đặc biệt nếu chương trình có nhiều classloader.

Ví dụ sau dùng `ClassValue` để cache cấu hình đọc từ `@ServicePolicy`. Dữ liệu được chuyển sang một đối tượng bất biến trước khi lưu.

### 5.1. Ví dụ chạy được: RuntimeAnnotationCacheDemo.java

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.concurrent.atomic.AtomicInteger;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServicePolicy {
    String owner();
    int timeoutSeconds() default 30;
}

public class RuntimeAnnotationCacheDemo {
    @ServicePolicy(owner = "orders-team", timeoutSeconds = 15)
    static final class OrdersService {
    }

    static final class PlainService {
    }

    // Đối tượng bất biến, không giữ tham chiếu tới annotation proxy.
    static final class PolicyInfo {
        final boolean present;
        final String owner;
        final int timeoutSeconds;

        PolicyInfo(boolean present, String owner, int timeoutSeconds) {
            this.present = present;
            this.owner = owner;
            this.timeoutSeconds = timeoutSeconds;
        }
    }

    // Chỉ dùng để quan sát số lần tính trong ví dụ đơn luồng.
    static final AtomicInteger calculations = new AtomicInteger();

    static final ClassValue<PolicyInfo> POLICIES =
            new ClassValue<PolicyInfo>() {
        @Override
        protected PolicyInfo computeValue(Class<?> type) {
            calculations.incrementAndGet();

            ServicePolicy annotation =
                    type.getAnnotation(ServicePolicy.class);

            if (annotation == null) {
                // Cache cả trường hợp annotation không xuất hiện.
                return new PolicyInfo(false, "", 30);
            }

            if (annotation.timeoutSeconds() <= 0) {
                throw new IllegalArgumentException(
                    "timeoutSeconds phải > 0 trên " + type.getName()
                );
            }

            return new PolicyInfo(
                true,
                annotation.owner(),
                annotation.timeoutSeconds()
            );
        }
    };

    public static void main(String[] args) {
        PolicyInfo first = POLICIES.get(OrdersService.class);
        PolicyInfo second = POLICIES.get(OrdersService.class);
        PolicyInfo missing = POLICIES.get(PlainService.class);

        System.out.println("sameInfo=" + (first == second));
        System.out.println("owner=" + first.owner);
        System.out.println("timeout=" + first.timeoutSeconds);
        System.out.println("plainHasPolicy=" + missing.present);
        System.out.println("computations=" + calculations.get());
    }
}
```

Biên dịch và chạy với JDK 7 trở lên:

```bash
javac RuntimeAnnotationCacheDemo.java
java RuntimeAnnotationCacheDemo
```

Kết quả dự kiến khi chạy đơn luồng:

```text
sameInfo=true
owner=orders-team
timeout=15
plainHasPolicy=false
computations=2
```

Phân tích:

1. `POLICIES.get(OrdersService.class)` tra cứu giá trị được liên kết với đúng lớp `OrdersService`.
2. Lần đầu chưa có dữ liệu, `computeValue` đọc annotation, kiểm tra `timeoutSeconds` và tạo một `PolicyInfo`.
3. Lần gọi tiếp theo cho cùng `Class<?>` trả lại giá trị đã liên kết. Trong ví dụ đơn luồng, `first == second` là `true`.
4. `PlainService` không có `@ServicePolicy` nhưng vẫn được cache bằng một đối tượng `PolicyInfo` có `present == false`. Đây là **negative caching**, tránh tra cứu lại sự vắng mặt.
5. Sau hai lớp khác nhau, bộ đếm `calculations` bằng `2` trong lần chạy đơn luồng như ví dụ.

**Lưu ý đồng thời:** `ClassValue.computeValue` **có thể được gọi nhiều lần cho cùng một lớp khi có các luồng chạy đua**, dù các lệnh `get` cuối cùng dùng giá trị được liên kết. Vì vậy, đừng đưa side effect không lặp lại an toàn (như gửi email, ghi giao dịch, tăng số thứ tự nghiệp vụ) vào `computeValue`. Bộ đếm trong ví dụ chỉ dùng để quan sát lần tính ở tình huống đơn luồng, không thể dùng để khẳng định “chính xác một lần” dưới mọi tải.

### 5.2. Vì sao ClassValue giúp quản lý vòng đời?

Nếu dùng một static `ConcurrentHashMap<Class<?>, PolicyInfo>` tồn tại đến hết đời JVM, mỗi khóa `Class<?>` được giữ bằng tham chiếu mạnh. Trong môi trường plugin hoặc ứng dụng có thay classloader, các khóa cũ có thể giữ lớp và classloader ở lại bộ nhớ lâu hơn mong muốn.

`ClassValue` cung cấp cơ chế liên kết giá trị với lớp và quản lý vòng đời theo các đối tượng `Class`, giúp tránh việc ứng dụng phải tự giữ một bảng toàn cục khóa `Class<?>`. Nó cũng cung cấp phương thức `remove(Class<?>)` khi cần loại bỏ một liên kết đã lưu.

Dù vậy, `ClassValue` không phải giải pháp cho mọi loại cache:

- Nó phù hợp với **khóa là `Class<?>`**, không phải mọi `Method`/`Field` riêng lẻ.
- Một giá trị cache được công bố ở nơi khác vẫn có thể kéo dài vòng đời của các đối tượng mà nó tham chiếu tới.
- Nếu một thành phần tiếp tục giữ trực tiếp tham chiếu tới lớp hoặc classloader, `ClassValue` không thể xóa tham chiếu đó hộ ứng dụng.
- Thay đổi chính sách trong dữ liệu bên ngoài không tự làm thay đổi annotation hay kết quả đã cache; cần chiến lược cấu hình và vô hiệu hóa phù hợp.

## 6. Cache theo phương thức với ConcurrentHashMap

Nếu metadata gắn trên từng phương thức, `ClassValue<Metadata>` đơn giản như ví dụ trước không còn đủ chi tiết. Một giải pháp trực tiếp là `ConcurrentHashMap<Method, Metadata>` trong **phạm vi vòng đời được quản lý**, chẳng hạn một registry của ứng dụng.

### 6.1. Caching kết quả hiện diện và vắng mặt

Giả sử có annotation sau:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RetryBudget {
    int attempts();
}
```

Một cách cache metadata:

```java
import java.lang.reflect.Method;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class RetryMetadataCache {
    private final ConcurrentMap<Method, Optional<Integer>> attemptsByMethod =
            new ConcurrentHashMap<>();

    Optional<Integer> attemptsFor(Method method) {
        return attemptsByMethod.computeIfAbsent(method, m -> {
            RetryBudget annotation =
                    m.getDeclaredAnnotation(RetryBudget.class);
            return annotation == null
                    ? Optional.empty()
                    : Optional.of(annotation.attempts());
        });
    }

    void clear() {
        attemptsByMethod.clear();
    }
}
```

Giải thích:

- `Method` làm khóa vì annotation được đặt trên từng **khai báo phương thức**.
- `getDeclaredAnnotation` chỉ xem annotation khai báo trực tiếp trên phương thức đó; điều này tránh hiểu nhầm về kế thừa annotation ở phương thức ghi đè.
- `Optional<Integer>` biểu diễn cả hai trường hợp: có `@RetryBudget` và không có. `ConcurrentHashMap` không nhận giá trị `null`, vì vậy không thể dùng `null` làm kết quả cache vắng mặt.
- `computeIfAbsent` giúp thiết lập giá trị khi chưa có khóa, hỗ trợ truy cập đồng thời theo hợp đồng của `ConcurrentHashMap`.
- `clear()` cho phép giải phóng bảng khi registry kết thúc vòng đời hoặc khi người quản lý hệ thống quyết định xây lại metadata.

**Giới hạn quan trọng:** nếu `RetryMetadataCache` là một trường static tồn tại suốt JVM và tiếp nhận `Method` từ các plugin liên tục được nạp rồi gỡ, các khóa `Method` có thể giữ tham chiếu đến lớp khai báo và classloader. Khi đó cần quản lý vòng đời cache hoặc chuyển sang cache theo lớp với cấu trúc con phù hợp, thay vì cứ để bảng tăng vô hạn.

### 6.2. Vì sao nên dùng computeIfAbsent cẩn thận?

Hàm cung cấp cho `computeIfAbsent` nên tính metadata **nhanh, xác định được và không có tác dụng phụ bất ngờ**. Tránh gọi lại chính cache theo cách đệ quy, tránh các hoạt động chậm hoặc I/O không cần thiết, và không giả định rằng mọi ngoại lệ đều được cache.

Nếu hàm tính ném ngoại lệ, ánh xạ thường không được thiết lập; lần gọi sau có thể tính lại và lại ném ngoại lệ. Nên kiểm tra và báo lỗi cấu hình ở bước khởi tạo nếu có thể.

Trường hợp giá trị cache dựa trên nhiều điều kiện (ví dụ annotation trên lớp và phương thức, thứ tự ưu tiên của cấu hình), hãy gộp việc diễn giải ấy vào một hàm duy nhất và cache **kết quả cuối cùng**, không tùy tiện cache những kết quả trung gian có ngữ nghĩa khác nhau.

## 7. Chọn đúng ngữ nghĩa tra cứu để tránh cache sai dữ liệu

Một cache chạy nhanh nhưng trả metadata sai sẽ làm lỗi xảy ra trên mọi yêu cầu tiếp theo.

### 7.1. Annotation kế thừa trên lớp

Annotation có thể được khai báo `@Inherited`. Khi đó, với truy vấn được Java cho phép, `Class.getAnnotation(A.class)` trên lớp con có thể trả annotation kế thừa từ lớp cha; `getDeclaredAnnotation(A.class)` chỉ tìm trên chính lớp con.

```java
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@interface Region {
    String value();
}

@Region("ap-southeast")
class ParentService {
}

class ChildService extends ParentService {
}

// ChildService.class.getAnnotation(Region.class) != null
// ChildService.class.getDeclaredAnnotation(Region.class) == null
```

Nếu cache cho cả hai cách tra cứu, phải phân biệt **chế độ declared** và **chế độ inherited**. `@Inherited` chỉ có ngữ nghĩa kế thừa trên lớp; không tự làm annotation trên phương thức, interface hoặc package được kế thừa theo cùng cách.

### 7.2. Repeatable annotation và nhiều kết quả

Từ Java 8, `@Repeatable` cho phép cùng một kiểu annotation xuất hiện nhiều lần trên một khai báo. API `getAnnotationsByType(...)` được thiết kế để trả về các annotation theo quy tắc repeatable, khác với việc chỉ lấy một annotation bằng `getAnnotation(...)`.

Nếu nghiệp vụ cần **toàn bộ** các quyền, route hoặc nhãn, cache chỉ một annotation sẽ làm mất dữ liệu. Hãy sử dụng API đúng và lưu **danh sách bất biến** của tất cả giá trị đã chuẩn hóa.

### 7.3. Metadata có thể đến từ nhiều cấp

Một framework có thể xây chính sách theo độ ưu tiên:

```text
Annotation trên method
        |
        v
Nếu vắng, xem annotation trên class
        |
        v
Nếu vắng, sử dụng cấu hình mặc định
```

Đây là **quy tắc riêng của ứng dụng**, không phải hành vi mặc định của tất cả Reflection API. Nếu đã tính chính sách hiệu lực theo nhiều cấp, cache kết quả cuối theo đúng phương thức và lớp liên quan. Không lấy một kết quả “có annotation trực tiếp không?” rồi dùng như thể đó là “chính sách hiệu lực là gì?”.

## 8. Bộ nhớ, classloader và vô hiệu hóa cache

### 8.1. Các rủi ro giữ bộ nhớ quá lâu

Một cache mạnh toàn cục như:

```java
static final ConcurrentMap<Class<?>, Object> cache =
        new ConcurrentHashMap<>();
```

không có giới hạn số khóa và không tự hết hạn. Trong ứng dụng có nạp lớp động, nó có thể giữ lại nhiều đối tượng `Class`, từ đó cản quá trình thu gom classloader. Khóa `Method` hoặc `Field` cũng có thể giữ các lớp liên quan.

Bộ nhớ mà cache sử dụng không chỉ là các entry: giá trị có thể chứa mảng, danh sách, đối tượng metadata, tham chiếu tới kiểu Java hoặc callback của plugin. Ngay cả cache có khóa yếu cũng cần xem xét **giá trị có tham chiếu ngược về khóa hay không**, vì tham chiếu mạnh từ giá trị có thể làm vô hiệu mục tiêu giải phóng bộ nhớ.

### 8.2. Chiến lược phù hợp với vòng đời

| Bối cảnh | Cách tiếp cận thường phù hợp |
| --- | --- |
| Một tập lớp cố định, ứng dụng chạy lâu dài | Khởi tạo registry metadata một lần và dùng lại |
| Tra cứu metadata theo `Class<?>`, có classloader động | Cân nhắc `ClassValue` |
| Tra cứu theo `Method` trong một thành phần ngắn hạn | `ConcurrentHashMap<Method, Metadata>` thuộc vòng đời thành phần |
| Plugin được tải/gỡ nhiều lần | Giữ cache trong plugin/registry và đóng, xóa khi gỡ; rà soát tham chiếu sống lâu |
| Dữ liệu đọc từ cấu hình thay đổi lúc chạy | Phân biệt cache metadata annotation tĩnh với cache cấu hình động; làm mới rõ ràng |

### 8.3. Khi nào phải làm mới cache?

Thông thường annotation của một lớp đã nạp là metadata cố định theo mã được biên dịch. Tuy nhiên, ứng dụng có thể **nạp lại lớp bằng classloader mới**, thay module/plugin hoặc thay đổi dữ liệu dùng để diễn giải annotation.

Ví dụ, `@ServicePolicy(timeoutSeconds = 15)` không tự thay đổi chỉ vì cơ sở dữ liệu cấu hình mới đặt timeout là `20`. Nếu một policy cuối cùng được xây từ cả annotation và cấu hình runtime, cache policy đó cần cơ chế vô hiệu hóa/phiên bản hóa khi nguồn cấu hình thay đổi.

Có hai lớp dữ liệu khác nhau:

- **Metadata từ bytecode:** thường ổn định trong vòng đời của một `Class<?>` đã nạp.
- **Chính sách hiệu lực từ nhiều nguồn:** có thể thay đổi mà không nạp lại class.

Vì vậy, đừng đánh đồng cache annotation với cache toàn bộ cấu hình ứng dụng.

## 9. Đo hiệu năng đúng cách trước khi tối ưu

**Không gán một con số cố định** như “reflection chậm gấp N lần” cho mọi hệ thống. Mỗi tình huống có tập phần tử, thư viện, JVM và tần suất khác nhau.

Để đánh giá có nên cache, nên làm theo trình tự:

1. **Xác định đường nóng:** lấy một yêu cầu thực tế, xem mã có gọi `getAnnotation`, `getAnnotations`, quét `getDeclaredMethods` hay dựng metadata nhiều lần không.
2. **Phân tích bằng profiler:** tách thời gian tìm phương thức, đọc annotation, chuyển metadata thành cấu hình và xử lý nghiệp vụ.
3. **Tạo baseline:** đo một phiên bản hiện tại chưa thêm cache.
4. **So sánh với thiết kế cache:** đọc một lần lúc khởi tạo, `ClassValue` hoặc cache theo `Method`.
5. **Đo cả bộ nhớ:** số entry, lượng dữ liệu được giữ, khả năng giải phóng lớp/classloader và chi phí khởi động.
6. **Kiểm tra tình huống thực tế:** đa luồng, nhiều classloader, tốc độ thay đổi plugin và trường hợp không có annotation.

Nếu cần microbenchmark một thao tác cụ thể, có thể sử dụng **JMH** (Java Microbenchmark Harness) cùng workload được thiết kế cẩn thận. Một vòng `for` đo bằng `System.nanoTime()` dễ bị ảnh hưởng bởi JIT, tối ưu hóa loại bỏ kết quả, warm-up, hoạt động GC và trạng thái cache nội bộ. Kết quả một phép đo thô không đủ cơ sở kết luận.

Đặc biệt, nếu JDK đã cache một phần metadata reflection, thêm cache bên ngoài có thể chủ yếu tiết kiệm **bước chuyển metadata thành cấu hình** chứ không tiết kiệm toàn bộ chi phí giả định của quá trình đọc bytecode.

## 10. Tối ưu cho tính đúng đắn: các lỗi thường gặp

### 10.1. Quên runtime retention

```java
@interface NoRuntimeTag {
}

// Khi không có @Retention(RUNTIME), mặc định retention là CLASS:
// SomeType.class.getAnnotation(NoRuntimeTag.class) trả null.
```

Một cache không thể tự khắc phục việc annotation không hiện diện ở runtime. Nếu cần reflection, khai báo đúng `@Retention(RetentionPolicy.RUNTIME)` và đưa metadata vào sản phẩm build.

### 10.2. Dùng null trực tiếp làm giá trị ConcurrentHashMap

```java
// Không hợp lệ với ConcurrentHashMap: map không chấp nhận null value.
// cache.put(method, null);
```

Dùng `Optional.empty()`, một đối tượng sentinel hoặc một kiểu kết quả có cờ `present` rõ ràng để cache “không có annotation”.

### 10.3. Dùng sai khóa cache

```java
// Ví dụ rủi ro:
// Map<String, PolicyInfo> byName = ...;
// byName.put(serviceClass.getName(), info);
```

Hai classloader có thể nạp các lớp **trùng tên nhưng khác kiểu thực tế**. Cache toàn cục chỉ dùng `Class.getName()` có thể làm metadata của classloader này xuất hiện cho classloader khác.

Ưu tiên khóa `Class<?>` hoặc `Method` khi metadata gắn với đúng đối tượng phản chiếu đó, và kết hợp chiến lược vòng đời phù hợp.

### 10.4. Cache dữ liệu mutable rồi trả ra trực tiếp

```java
@interface Permissions {
    String[] value();
}
```

Nếu diễn giải `Permissions.value()` thành một `ArrayList<String>` rồi cache danh sách đó, trả thẳng cùng danh sách mutable cho mọi caller có thể khiến một caller sửa dữ liệu của caller khác.

Hãy tạo một cấu hình bất biến hoặc trả bản sao phòng vệ khi cần. Ví dụ, dùng `List.copyOf(...)` (Java 10+) khi dữ liệu không có `null`, hoặc các lựa chọn bất biến tương đương với mức Java dự án hỗ trợ.

### 10.5. Quên quản lý vòng đời khi dùng plugin

Một `static Map<Method, ...>` sống đến hết JVM và tích lũy metadata từ nhiều lần tải plugin có thể làm classloader cũ không được giải phóng. Cần thiết kế sự kiện kết thúc plugin/registry rõ ràng, hoặc sử dụng cơ chế cache có vòng đời gắn với lớp.

### 10.6. Tính lại vì quên cache kết quả thiếu annotation

Nếu phương thức không mang annotation, gọi `getAnnotation(...)` và nhận `null` liên tục vẫn là công việc. Khi tỷ lệ vắng mặt cao, hãy cache **kết quả vắng mặt** bằng sentinel hoặc `Optional.empty()`, đồng thời bảo đảm cache vẫn có vòng đời phù hợp.

### 10.7. Đọc cùng annotation nhưng sai quy tắc kế thừa

`getAnnotation`, `getDeclaredAnnotation` và `getAnnotationsByType` có quy tắc khác nhau, nhất là với lớp sử dụng `@Inherited` và repeatable annotation. Cần định nghĩa rõ cache lưu **kết quả của thao tác nào** và không dùng một giá trị đơn lẻ thay thế tùy tiện cho các chế độ tra cứu khác nhau.

## 11. Bài tập tự kiểm tra

Xét annotation và hai lớp:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Endpoint {
    String value();
}

@Endpoint("/orders")
class OrderEndpoint {
}

class HealthEndpoint {
}
```

Giả sử có cache:

```java
static final ClassValue<String> ROUTE = new ClassValue<String>() {
    @Override
    protected String computeValue(Class<?> type) {
        Endpoint route = type.getAnnotation(Endpoint.class);
        return route == null ? "<none>" : route.value();
    }
};
```

**Câu hỏi:**

1. `ROUTE.get(OrderEndpoint.class)` và `ROUTE.get(HealthEndpoint.class)` trả về gì?
2. Vì sao nên lưu chuỗi `"<none>"` hoặc một cấu trúc đánh dấu vắng mặt khi annotation không tồn tại?
3. Trong trường hợp hai luồng gọi đồng thời `ROUTE.get(OrderEndpoint.class)` khi cache chưa được thiết lập, có thể khẳng định `computeValue` chạy đúng một lần không?
4. Nếu một static `ConcurrentHashMap<Class<?>, String>` liên tục nhận lớp từ các plugin đã gỡ, rủi ro gì có thể xảy ra?
5. Nếu muốn đọc `@Endpoint` trên từng phương thức thay vì trên lớp, có thể dùng `ClassValue<String>` trên kiểu lớp như ví dụ để phân biệt mọi phương thức không?
6. Khi cấu hình URL runtime được thay đổi trong cơ sở dữ liệu, việc cache chuỗi đọc từ `@Endpoint` có tự phản ánh cấu hình mới không?

**Gợi ý đáp án:**

1. Kết quả lần lượt là `"/orders"` và `"<none>"`.
2. Ghi nhận trường hợp vắng mặt giúp tránh tra cứu reflection lặp lại khi lớp không có annotation.
3. **Không.** `ClassValue.computeValue` có thể chạy hơn một lần dưới cạnh tranh; không đặt side effect đòi hỏi exactly-once vào hàm này.
4. Cache với khóa tham chiếu mạnh có thể giữ `Class`/classloader ở lại bộ nhớ, dẫn đến tăng mức sử dụng bộ nhớ và cản thu gom lớp.
5. **Không đủ.** Cần khóa hoặc cấu trúc có thể phân biệt từng `Method`, có thể thiết kế cache theo lớp chứa map phương thức hoặc một cache `Method` có vòng đời quản lý rõ ràng.
6. **Không.** Annotation là metadata được biên dịch vào lớp; dữ liệu cấu hình runtime cần cơ chế hợp nhất và làm mới riêng.

## 12. Tài liệu tham khảo

- [Java SE API — AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): hợp đồng các phương thức tra cứu annotation, declared, inherited và repeatable.
- [Java SE API — ClassValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassValue.html): gắn giá trị theo `Class<?>`, tính toán khi thiếu và quản lý vòng đời.
- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): map đồng thời và `computeIfAbsent`.
- [Java SE API — RetentionPolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html): các chính sách lưu giữ metadata.
- [OpenJDK — JMH](https://openjdk.org/projects/code-tools/jmh/): công cụ microbenchmark dành cho môi trường JVM.

**Ghi nhớ:** runtime annotation là metadata được đọc bằng reflection; chi phí đáng tối ưu thường là **tra cứu và diễn giải lặp lại trên đường nóng**. Khi cần cache, ưu tiên cấu hình đã chuẩn hóa, chọn khóa đúng ngữ nghĩa, lưu cả kết quả vắng mặt và quản lý vòng đời theo lớp hoặc thành phần. `ClassValue` là công cụ phù hợp cho cache theo `Class<?>`; cache theo `Method` đòi hỏi quản lý đồng thời và rủi ro giữ classloader. Chỉ thêm tối ưu hóa khi có nhu cầu và bằng chứng đo đạc phù hợp.
