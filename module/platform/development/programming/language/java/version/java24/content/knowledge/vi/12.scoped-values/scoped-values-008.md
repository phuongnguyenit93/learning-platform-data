# Thiết kế request context bất biến và kiểm soát quyền truy cập khóa

> **Chương:** Scoped Values  
> **Module học:** `JAVA_VERSION_JAVA24` — khảo sát các khả năng Java 24 hữu ích khi xây dựng hệ thống trên JDK mới, phân biệt API chuẩn với preview, lựa chọn cách ứng dụng và kiểm thử tương thích.  
> **Cập nhật:** 29/11/2026. **Scoped Values là Fourth Preview ở JDK 24** ([JEP 487](https://openjdk.org/jeps/487)) và **đã trở thành API chuẩn từ JDK 25** ([JEP 506](https://openjdk.org/jeps/506)). JDK 27 tiếp tục cung cấp `java.lang.ScopedValue` như API chuẩn. Bài này ưu tiên thiết kế và cú pháp còn áp dụng trên JDK 25–27; thông tin JDK 24 được giữ để giải thích quá trình nâng cấp, không khuyến nghị tiếp tục phát triển hệ thống mới phụ thuộc preview cũ.

## 1. Bài toán: truyền thông tin một request mà không rải tham số khắp ứng dụng

Trong một dịch vụ HTTP hoặc RPC, nhiều lớp có thể cần một phần thông tin giống nhau: **request ID**, mã định danh principal đã xác thực, tenant đã được kiểm chứng, hạn xử lý (deadline), quyền đã xác nhận hoặc lựa chọn locale. Ví dụ:

```text
HTTP filter / RPC interceptor
       │ xác thực, tạo RequestContext
       ▼
Controller ──► Service ──► Repository
       │          │           │
       └─ cần requestId để log, trace
                  └─ cần principal/permission để kiểm tra truy cập
```

Nếu truyền một đối tượng context qua mọi tham số, các method trung gian phải biết và chuyển tiếp thông tin mà chúng không sử dụng. Nếu sử dụng một `static` global mutable hoặc `ThreadLocal` không dọn dẹp, có nguy cơ giữ nhầm context giữa các request, đặc biệt khi dùng executor và thread pools.

`ScopedValue<T>` là một **khóa truy cập một giá trị được ràng buộc tạm thời trong phạm vi thực thi động** (*dynamic scope*). Khi code trong phạm vi có quyền truy cập đối tượng khóa, nó có thể đọc giá trị bằng `get()`; khi thoát phạm vi, binding được tự động khôi phục hoặc gỡ bỏ, kể cả khi có exception.

Thiết kế tốt cần thỏa đồng thời bốn điều kiện:

1. **Dữ liệu request context bất biến hoặc an toàn khi chia sẻ**, không chứa tham chiếu tới cấu trúc mutable mà code khác có thể chỉnh sửa.
2. **Khóa được đóng gói**: giữ `ScopedValue` ở field `private static final` và chỉ cung cấp những accessor thật sự cần thiết.
3. **Binding chỉ do tầng đáng tin cậy thiết lập**, sau khi xác thực và kiểm tra các claims từ request; không cho input bên ngoài tự chọn principal hoặc permissions.
4. **Vòng đời gắn với request**: scope bắt đầu đúng ranh giới request và kết thúc trước khi request trả về; async tasks có phương án truyền context rõ ràng.

**Scoped Values không thay thế authentication/authorization, không mã hóa thông tin và không phải sandbox bảo mật.** Nó giúp code truyền dữ liệu một chiều và giảm nguy cơ callee sửa binding của caller; quyết định cho phép thao tác vẫn thuộc tầng bảo mật nghiệp vụ.

## 2. Trạng thái API qua các bản JDK

| JDK | JEP / trạng thái | Ví dụ cú pháp | Cách build phù hợp |
|---|---|---|---|
| **24** | [JEP 487](https://openjdk.org/jeps/487) — **Fourth Preview** | `ScopedValue.where(KEY, value).run(...)/call(...)` | Dùng đúng JDK 24 cùng `--enable-preview --release 24`; JVM khi chạy cũng cần `--enable-preview`. |
| **25** | [JEP 506](https://openjdk.org/jeps/506) — **chuẩn hóa** | Cú pháp `ScopedValue.where(...).run/call` đã chuẩn. | Biên dịch với `javac --release 25`, không cần preview chỉ vì Scoped Values. |
| **26–27** | API `java.lang.ScopedValue` tiếp tục được hỗ trợ | `newInstance`, `where`, `get`, `isBound`, `orElse`, `orElseThrow`, `Carrier.run/call` | Dùng mức `--release` thực tế; API này không cần cờ preview. |

Ở các vòng preview cũ hơn Java 24 từng có những factory tiện dụng với tên khác. **Không dùng ví dụ preview lỗi thời** như `ScopedValue.runWhere(...)` hoặc `ScopedValue.callWhere(...)` để viết mã mới: trong Java 24+ hướng dùng ổn định là `ScopedValue.where(key, value).run(...)` và `.call(...)`.

Phải phân biệt **Scoped Values đã chuẩn** với **Structured Concurrency còn preview trong JDK 27** (JEP 533). Bạn có thể dùng Scoped Values trên JDK 25+ mà không cần Structured Concurrency; chỉ các ví dụ dùng `StructuredTaskScope` bên dưới mới cần bật preview theo đúng bản JDK.

## 3. Mô hình khóa, giá trị và dynamic scope

### 3.1. Khóa tạo một lần, giá trị thay đổi theo request

```java
// Khai báo trong class chịu trách nhiệm quản lý request context
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

void handle(String validatedRequestId) {
    ScopedValue.where(REQUEST_ID, validatedRequestId)
               .run(() -> process());
}

void process() {
    System.out.println(REQUEST_ID.get());
}
```

Ba đối tượng không được nhầm lẫn:

| Thành phần | Mục đích | Vòng đời |
|---|---|---|
| **`ScopedValue<T>` key** | Căn cước khóa dùng để tìm binding đang hoạt động. | Thường tồn tại cùng class/module qua field `private static final`. |
| **Giá trị `T`** | Snapshot dữ liệu của một request, ví dụ `RequestContext`. | Tạo mới theo request; không dùng đối tượng chứa dữ liệu được mutate giữa các request. |
| **Binding trong `Carrier.run/call`** | Gắn một key vào value cho **thread hiện tại** trong dynamic scope. | Chỉ có hiệu lực lúc chạy thao tác được bao; khi kết thúc thì được gỡ hoặc khôi phục binding trước đó. |

Không cần tạo `ScopedValue.newInstance()` cho **mỗi request**. Cách khuyến nghị là một số ít key tĩnh được quản lý trong class đáng tin cậy; mỗi request có **value riêng** rồi gọi `where(...)`. Javadoc JDK 27 cũng khuyến khích giữ số key ở mức nhỏ; gom metadata liên quan vào một record có thể hợp lý hơn tạo hàng chục key và liên tục truy cập chúng.

### 3.2. `run`, `call` và quyền đọc khi không có binding

```java
private static final ScopedValue<String> TRACE =
        ScopedValue.newInstance();

static String makeResponse() {
    return "request=" + TRACE.get();
}

static void example() {
    ScopedValue.where(TRACE, "req-101").run(() -> {
        System.out.println(makeResponse());
    });

    String response = ScopedValue.where(TRACE, "req-102")
            .call(() -> makeResponse());
    System.out.println(response);
}
```

`run(Runnable)` dùng cho thao tác không trả kết quả; `call(ScopedValue.CallableOp)` trả kết quả và có thể truyền tiếp exception từ thao tác đó. `ScopedValue.Carrier` là ánh xạ **bất biến** của các key sang value; việc gọi `where(...)` tạo Carrier mới chứ không chỉnh sửa mapping cũ.

Khi key chưa được bind trong thread hiện tại:

- `KEY.isBound()` trả `false`.
- `KEY.get()` ném `NoSuchElementException`.
- `KEY.orElse(defaultValue)` trả giá trị mặc định nếu key chưa bind.
- `KEY.orElseThrow(() -> new IllegalStateException(...))` cho phép báo một lỗi rõ nghĩa hơn ở ranh giới ứng dụng.

Javadoc cho phép `ScopedValue.where(KEY, null)`: khi đó key **vẫn là bound** nhưng `get()` trả `null`. Với **request context**, nên **từ chối null trong code ứng dụng** và dùng trạng thái *unbound* để biểu diễn “chưa nằm trong request”; điều này tránh nhập nhằng giữa “binding tồn tại nhưng null” và “không có binding”.

### 3.3. Tự khôi phục khi kết thúc, kể cả có exception

```java
ScopedValue.where(TRACE, "req-error").run(() -> {
    if (!TRACE.isBound()) {
        throw new AssertionError("Phải có binding");
    }
    // Code nghiệp vụ có thể ném exception ở đây.
});

// Sau run(), TRACE trở về trạng thái trước đó.
System.out.println(TRACE.isBound()); // false nếu ban đầu chưa bound
```

Nếu lambda ném exception, binding vẫn được tháo khi stack unwind; caller có thể xử lý lỗi bên ngoài `run`/`call`. Không viết code làm rơi tham chiếu `ScopedValue.Carrier` tới một hệ thống async rồi mong dynamic scope tự kéo dài vô hạn.

## 4. Thiết kế `RequestContext` thực sự bất biến

### 4.1. Record không đồng nghĩa bất biến sâu

Java `record` tạo field `final` cho các component nhưng **không tự đóng băng đối tượng được tham chiếu**. Đây là ví dụ sai:

```java
// Sai về hợp đồng immutability nếu roles có thể bị sửa.
record UnsafeContext(String requestId, java.util.Set<String> roles) {}

var mutableRoles = new java.util.HashSet<String>();
mutableRoles.add("orders:read");
var ctx = new UnsafeContext("req-1", mutableRoles);
mutableRoles.add("orders:write"); // Giá trị nhìn thấy qua ctx cũng đổi.
```

Mẫu tốt hơn: copy collections trước khi giữ chúng trong context, xác thực các trường và tránh giữ object có state thay đổi:

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

record RequestContext(
        String requestId,
        String principalId,
        Set<String> permissions,
        Instant deadline) {

    RequestContext {
        requestId = Objects.requireNonNull(requestId, "requestId");
        principalId = Objects.requireNonNull(principalId, "principalId");
        permissions = Set.copyOf(
                Objects.requireNonNull(permissions, "permissions"));
        deadline = Objects.requireNonNull(deadline, "deadline");

        if (requestId.isBlank() || principalId.isBlank()) {
            throw new IllegalArgumentException("ID không được rỗng");
        }
    }
}
```

Trong thiết kế này `String`, `Instant` bất biến; `Set.copyOf` tạo tập không sửa được chứa các `String` bất biến. Nếu component là `byte[]`, `List<MutableUser>`, `Map<String, MutableSession>` hoặc `AtomicReference`, chỉ gọi `List.copyOf`/`Map.copyOf` vẫn **không bảo đảm bất biến sâu** của từng phần tử; phải tạo snapshot đúng ngữ nghĩa hoặc đổi thiết kế.

**Không đặt credential, access token, session nội bộ có thể bị thay đổi, DB transaction hay stream đang mở** vào context được chia sẻ rộng. Nếu có thông tin nhạy cảm như principal/tenant, chỉ code được phép đọc mới nên có accessor; logger chỉ nên dùng request ID đã được chuẩn hóa, không in `RequestContext.toString()` vì record mặc định in ra toàn bộ component.

### 4.2. Nên gom gì vào context, và điều gì nên truyền tường minh?

| Dữ liệu | Có phù hợp với context một chiều? | Ghi chú |
|---|---|---|
| Correlation/request ID | **Có** | Dùng định danh do tầng tin cậy kiểm tra/generate, không đưa raw header chưa xác thực vào log. |
| Locale hoặc deadline bất biến | **Có** | Không thay thế timeout của I/O; deadline nên được kiểm tra lại nơi thực hiện thao tác. |
| Principal ID, tenant ID đã xác thực | **Có điều kiện** | Chỉ lưu snapshot cần thiết và hạn chế accessor; không để client tự quyết định danh tính. |
| Danh sách permission đã kiểm chứng | **Có điều kiện** | Snapshot bất biến, phải có cơ chế cập nhật/revocation theo chính sách; không thay thế kiểm tra quyền ở service/resource. |
| Connection/transaction/response mutable | **Không nên** | Quản lý vòng đời qua parameter, context riêng của framework hoặc `try-with-resources`. |
| Token, mật khẩu, private key | **Không nên** | Rủi ro đọc/ghi log và khả năng truyền qua nhiều tầng; dùng cơ chế lưu/ủy quyền bí mật thích hợp. |
| State mutable dùng để trả kết quả từ callee lên caller | **Không phù hợp** | ScopedValue hướng tới truyền **một chiều**; dùng return value, parameter, collector hoặc đồng bộ hợp lệ. |

## 5. Ví dụ đầy đủ: đóng gói khóa và cung cấp accessor tối thiểu

Ví dụ dưới đây đặt đối tượng khóa ở **field `private static final`**, không trả key cho code bên ngoài. Để minh họa phân quyền, thông tin permissions được đưa từ **ranh giới giả lập đã xác thực**; trong web app thật, hàm xác thực phải lấy claims từ phiên đăng nhập/token đã được xác minh chứ **không** tin trực tiếp input của người gọi.

File `ScopedRequestContextDemo.java` — chạy với **Java 25+ không bật preview**:

```java
import java.util.Objects;
import java.util.Set;

public final class ScopedRequestContextDemo {
    // Capability key: tuyệt đối không expose bằng public getter.
    private static final ScopedValue<RequestContext> ACTIVE =
            ScopedValue.newInstance();

    private record RequestContext(
            String requestId,
            String principalId,
            Set<String> permissions) {
        RequestContext {
            requestId = Objects.requireNonNull(requestId);
            principalId = Objects.requireNonNull(principalId);
            permissions = Set.copyOf(Objects.requireNonNull(permissions));
            if (requestId.isBlank() || principalId.isBlank()) {
                throw new IllegalArgumentException("ID không hợp lệ");
            }
        }
    }

    // Chỉ code ở đúng ranh giới tin cậy mới gọi phương thức này.
    private static String handleVerifiedRequest(
            String requestId,
            String verifiedPrincipalId,
            Set<String> verifiedPermissions) {
        var snapshot = new RequestContext(
                requestId, verifiedPrincipalId, verifiedPermissions);

        return ScopedValue.where(ACTIVE, snapshot)
                .call(ScopedRequestContextDemo::readOrder);
    }

    private static RequestContext currentInternal() {
        return ACTIVE.orElseThrow(
                () -> new IllegalStateException("Thiếu request context"));
    }

    // Chỉ tiết lộ metadata cần thiết cho tracing.
    public static String currentRequestId() {
        return currentInternal().requestId();
    }

    // Chính sách quyền được kiểm tra ở tầng đáng tin cậy.
    private static void requirePermission(String permission) {
        if (!currentInternal().permissions().contains(permission)) {
            throw new SecurityException("Không có quyền " + permission);
        }
    }

    private static String readOrder() {
        requirePermission("orders:read");
        return "OK (" + currentRequestId() + ")";
    }

    public static void main(String[] args) {
        System.out.println(handleVerifiedRequest(
                "req-101", "user-1", Set.of("orders:read")));
        System.out.println(handleVerifiedRequest(
                "req-102", "user-2", Set.of("orders:read")));

        // Không còn binding nào sau khi từng request kết thúc.
        System.out.println("Bound after requests? " + ACTIVE.isBound());

        try {
            handleVerifiedRequest("req-403", "user-3", Set.of("profile:read"));
        } catch (SecurityException denied) {
            System.out.println("Denied");
        }
        System.out.println("Bound after error? " + ACTIVE.isBound());
    }
}
```

Kết quả kỳ vọng:

```text
OK (req-101)
OK (req-102)
Bound after requests? false
Denied
Bound after error? false
```

Điều đáng chú ý:

1. `ACTIVE` tồn tại trong toàn bộ vòng đời class, nhưng mỗi lời gọi `handleVerifiedRequest` tạo **RequestContext mới** và chỉ bind trong `call(...)`.
2. `currentRequestId()` là API hẹp dành cho log/tracing; nó **không trả `ScopedValue<RequestContext>`** hoặc toàn bộ thông tin principal/permissions.
3. `currentInternal()` và `requirePermission(...)` là private, chỉ code đáng tin cậy quyết định quyền; caller không tự lấy hoặc tự sửa binding của key từ bên ngoài class.
4. Context không bị bỏ lại khi request kết thúc, kể cả khi `SecurityException` được ném.
5. Đây là demo của cách **kiểm soát quyền truy cập đến context**. Hệ thống thực tế phải kiểm tra token/session/tenant/resource, trạng thái thu hồi quyền và audit tại đúng security boundary; việc `permissions.contains(...)` chỉ là chính sách minh họa.

## 6. Khóa là một capability: kiểm soát ai được đọc và bind

### 6.1. Giữ key kín, không cho callee tùy ý rebind

Oracle Javadoc gọi đối tượng `ScopedValue` là một **capability/key**: code chỉ có thể đọc binding của key khi nó có **tham chiếu đến đúng đối tượng key** và binding hiện hoạt trong thread đang chạy.

Nên làm:

```java
private static final ScopedValue<RequestContext> ACTIVE =
        ScopedValue.newInstance();

// Một accessor có phạm vi hẹp và logic kiểm soát rõ.
public static String requestIdForLogging() {
    return ACTIVE.get().requestId();
}
```

Không nên làm:

```java
// KHÔNG NÊN: code bất kỳ có thể giữ key và tự mở nested scope.
public static final ScopedValue<RequestContext> ACTIVE =
        ScopedValue.newInstance();

// KHÔNG NÊN: lộ luôn capability.
public static ScopedValue<RequestContext> rawKey() {
    return ACTIVE;
}
```

Nếu có key, code gọi được `KEY.get()` **và** có thể thực hiện `ScopedValue.where(KEY, fakeContext).run(...)` để **tạm rebind** ở dynamic scope bên trong. ScopedValue không có method `set()` trên binding đang hiện hành, nhưng **rebind là tính năng hợp lệ**. Vì vậy không được hiểu “ScopedValue là read-only” thành “bất kỳ ai có key cũng không thể thay giá trị được nhìn thấy”.

### 6.2. Tầng quyền truy cập của Java và tầng bảo mật ứng dụng khác nhau

| Cơ chế | Bảo vệ điều gì? | Không bảo vệ điều gì? |
|---|---|---|
| `private static final ScopedValue<...>` | Code Java thông thường bên ngoài class/nest không truy cập trực tiếp đối tượng key; reference không đổi. | Không thay thế quyền của người dùng; không biến JVM thành sandbox chống code đã có đặc quyền instrumentation/deep reflection. |
| JPMS `exports` và giới hạn `opens` | Giới hạn API/package và deep reflection theo module graph. | Không tự xác thực request HTTP; nếu package/module bị mở rộng quá mức, lớp bảo vệ suy yếu. |
| Accessor `requestId()` hẹp | Chỉ trả dữ liệu đã được cho phép, không tiết lộ toàn bộ context. | Không bảo đảm request ID an toàn để log nếu ban đầu không được validate. |
| Trusted binding boundary | Ngăn code bên ngoài tự chọn principal/permissions một cách tùy ý. | Không tự xác minh danh tính nếu logic auth ở đầu vào bị sai. |
| Immutable context snapshot | Chống code nhận context sửa field/collection làm ảnh hưởng request đang xử lý. | Không bảo vệ khỏi rò rỉ thông tin qua logging, reflection hoặc API trả về quá nhiều dữ liệu. |

**Thiết kế production:** giữ key trong package/module được quản lý; public API chỉ cho phép bắt đầu request từ thành phần xác thực và trả metadata tối thiểu. Nếu dùng plugin không tin cậy chạy cùng JVM với quyền cao, `private` không phải tường bảo vệ tuyệt đối; dùng phân tách tiến trình/service, sandbox thực sự và chính sách quyền thích hợp.

### 6.3. Không nhầm context với quyền truy cập tài nguyên

Ngay cả khi `currentInternal().permissions().contains("orders:read")`, request có thể **không** được đọc đơn hàng của tenant khác. Tầng service/resource vẫn cần kiểm tra ACL, ownership, tenant isolation, policy phiên bản hiện hành và quyền đã bị thu hồi. Context chỉ mang **snapshot của kết quả xác thực/nhận diện request** ở một thời điểm; chính sách cho phép cuối cùng không nên bị định nghĩa duy nhất bằng việc key có bound hay không.

## 7. Nested scope và rebinding: điều gì xảy ra với request context?

ScopedValue có **dynamic scoping**. Một binding mới cùng key trong scope lồng nhau **che binding bên ngoài**, và sau khi kết thúc nested scope, binding trước được phục hồi:

```java
private static final ScopedValue<String> TRACE = ScopedValue.newInstance();

static void demonstrateNestedScopes() {
    ScopedValue.where(TRACE, "outer").run(() -> {
        System.out.println(TRACE.get()); // outer

        ScopedValue.where(TRACE, "inner").run(() -> {
            System.out.println(TRACE.get()); // inner
        });

        System.out.println(TRACE.get()); // outer
    });
    System.out.println(TRACE.isBound()); // false
}
```

Với trace metadata, nested rebinding có thể phục vụ một sub-operation cần correlation ID riêng. Nhưng với **security identity hoặc permissions**, việc rebind sang một principal có quyền rộng hơn là hành vi nhạy cảm; chỉ code ở trusted boundary mới được thực hiện và phải có lý do nghiệp vụ rõ ràng. Không cho service nhận key rồi tự cấp permissions trong scope con.

### 7.1. Sơ đồ phục hồi binding

```mermaid
flowchart TD
    A["Chưa có binding của TRACE"] --> B["where(TRACE, outer).run(...)"]
    B --> C["TRACE.get() → outer"]
    C --> D["where(TRACE, inner).run(...)"]
    D --> E["TRACE.get() → inner"]
    E --> F["Thoát inner → khôi phục outer"]
    F --> G["Thoát outer → unbound"]
```

Đây là **ngữ nghĩa của scope**, không phải việc gán biến global liên tục. Nếu nested operation ném exception, Java vẫn phục hồi binding trước khi exception truyền ra ngoài.

### 7.2. Nhiều key hay một record?

```java
ScopedValue.where(TRACE_ID, "r-42")
           .where(LOCALE, java.util.Locale.forLanguageTag("vi-VN"))
           .run(() -> process());
```

Đây là cách bind nhiều key qua một Carrier; áp dụng khi các dữ liệu có **chủ sở hữu và quyền đọc khác nhau**. Nếu mọi lớp đều cần một snapshot liên quan, một `ScopedValue<RequestContext>` có thể dễ quản lý hơn. Nhưng **không gom dữ liệu nhạy cảm vào một record rồi cho mọi caller quyền đọc toàn bộ record**; chọn cách nhóm dựa vào access boundary, không chỉ số dòng code.

## 8. Truyền context qua threads: không phải thread nào cũng tự kế thừa

Binding là **per-thread**. Trong cùng thread, lời gọi phương thức sâu bên dưới không cần truyền context làm parameter. Tuy nhiên, khi chuyển sang thread khác:

- `Thread.startVirtualThread(...)` hoặc `new Thread(...)` được gọi trong scope **không có nghĩa** binding ScopedValue tự động truyền sang thread mới theo cách được bảo đảm cho mọi thread.
- `CompletableFuture.supplyAsync(...)`, executor thread pool hoặc callback của framework **không tự động** mang theo ScopedValue của thread gọi. Không dựa vào behavior ngẫu nhiên của một framework.
- **Structured Concurrency** với `StructuredTaskScope` có cơ chế kế thừa có cấu trúc: scope **được mở bên trong binding**, chụp bindings tại thời điểm mở, các subtasks tạo bởi `fork` nhận những bindings này. Chúng hoàn tất trong vòng đời scope; `close()` bảo đảm thread con đã kết thúc trước khi binding ngoài bị tháo.
- Đối tượng value được chia sẻ giữa threads; nếu value mutable, phải có đồng bộ tương ứng. **Ưu tiên record bất biến** để tránh race.

### 8.1. Ví dụ kế thừa với `StructuredTaskScope` của JDK 27

**Lưu ý:** Chỉ `ScopedValue` là chuẩn. `StructuredTaskScope` **vẫn preview ở JDK 27**, nên ví dụ này phải dùng `--enable-preview`. File `ScopedInheritance27.java`:

```java
import java.util.concurrent.StructuredTaskScope;

public final class ScopedInheritance27 {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static String subtask(String source) {
        return REQUEST_ID.get() + ":" + source;
    }

    public static void main(String[] args) throws Exception {
        String combined = ScopedValue.where(REQUEST_ID, "req-42")
                .call(() -> {
                    // Mở scope BÊN TRONG binding của request.
                    try (var scope = StructuredTaskScope.<String>open()) {
                        var a = scope.fork(() -> subtask("A"));
                        var b = scope.fork(() -> subtask("B"));
                        scope.join();
                        return a.get() + " | " + b.get();
                    }
                });
        System.out.println(combined);
        System.out.println(REQUEST_ID.isBound()); // false
    }
}
```

Kết quả kỳ vọng:

```text
req-42:A | req-42:B
false
```

Chạy bằng **JDK 27 thật sự**:

```bash
javac --enable-preview --release 27 ScopedInheritance27.java
java --enable-preview ScopedInheritance27
```

Nếu bạn tạo `StructuredTaskScope` **trước** khi mở binding và sau đó `fork` trong một binding khác với binding đã chụp, cơ chế kiểm tra cấu trúc có thể báo `StructureViolationException`. Luôn mở scope bên trong binding được thừa kế, rồi `fork`, `join` và `close` trước khi kết thúc request. Không dùng ví dụ của các vòng preview `StructuredTaskScope.ShutdownOnSuccess` JDK 24 làm mẫu JDK 27 vì API đó đã đổi.

### 8.2. Chuyển qua executor/async callback: ưu tiên truyền rõ ràng

Nếu phải gửi một tác vụ sang executor ngoài structured scope, hãy truyền **một snapshot không nhạy cảm** hoặc dữ liệu chính xác task cần bằng **method parameter**, hoặc chủ động bind lại trong một entrypoint đáng tin cậy:

```java
// Ví dụ thiết kế: task chỉ cần requestId phục vụ tracing.
String stableRequestId = currentRequestId();
executor.submit(() -> processWithRequestId(stableRequestId));
```

Đoạn trên giả định `executor` và `processWithRequestId` đã được định nghĩa trong ứng dụng. Không chuyển nguyên security context tới một tác vụ nền tồn tại lâu hơn HTTP request, trừ khi có yêu cầu rõ về lifetime, ủy quyền danh tính và cơ chế thu hồi. Không đưa `ScopedValue.Carrier` vào queue để tái dùng cho các request sau — binding có giới hạn scope được thiết kế cho cấu trúc lời gọi được kiểm soát.

## 9. So sánh `ScopedValue`, `ThreadLocal` và tham số tường minh

| Tiêu chí | `ScopedValue<T>` (JDK 25+) | `ThreadLocal<T>` | Method parameter |
|---|---|---|---|
| Giá trị được truy cập thế nào? | Qua key và binding trong dynamic scope. | Qua thread-local map của thread; code giữ key có thể `get/set/remove`. | Có mặt trong chữ ký method, được chuyển từ caller. |
| Ai sửa binding? | Không có setter trên current binding; code giữ key có thể **rebind trong nested scope**. | Bất kỳ code giữ `ThreadLocal` key có thể `set`/`remove`. | Caller truyền đối tượng khác; code nhận có thể sửa nếu object mutable. |
| Vòng đời | Giới hạn bởi `where(...).run/call`, tự khôi phục khi thoát. | Có thể kéo dài theo thread đến khi `remove` hoặc thread kết thúc. | Theo tham số, stack/heap reference của chương trình. |
| Nguy cơ rò qua thread pool | Không có binding lưu mãi sau scope; vẫn phải quản lý chuyển thread chính xác. | Cao nếu quên `remove()` trong thread được tái sử dụng. | Không phải context ẩn, nhưng object có thể bị giữ ngoài ý muốn. |
| Truyền qua structured subtasks | Có cơ chế kế thừa với `StructuredTaskScope` (preview độc lập). | `ThreadLocal` thường không tự kế thừa; `InheritableThreadLocal` có ngữ nghĩa khác và nhiều chi phí. | Phải truyền thủ công qua lambda/constructor. |
| Dễ audit quyền đọc | Đóng gói key và accessor có thể giới hạn nơi truy cập. | Cũng cần đóng gói key, nhưng có setter ảnh hưởng state đang giữ. | Dễ nhìn trong signature; phù hợp với security-critical APIs. |
| Trường hợp phù hợp | Truyền context bất biến một chiều qua call chain do ứng dụng kiểm soát. | Những state thật sự phải gắn với thread và có lifecycle được quản lý. | Dữ liệu là dependency nghiệp vụ chính hoặc boundary quan trọng. |

**Quy tắc chọn:** Nếu một method xử lý giao dịch cần `tenantId` để quyết định được đọc bản ghi nào, truyền `tenantId` tường minh và kiểm tra quyền tại boundary có thể dễ kiểm toán hơn việc lạm dụng một context ẩn. Dùng ScopedValue cho **cross-cutting metadata** (correlation, tracing, cấu hình ngữ cảnh đã xác thực) nơi ít method trung gian phải hiểu dữ liệu đó.

## 10. Kiểm thử request isolation, rebinding và lỗi bảo mật

Một bài test Scoped Values tốt không chỉ kiểm tra giá trị đọc được; còn phải đảm bảo **không có dư âm từ request trước**.

| Test case | Điều cần xác minh |
|---|---|
| Request A và B chạy nối tiếp trong cùng thread | A đọc A, B đọc B; khi từng request kết thúc, key unbound nếu trước đó unbound. |
| A và B chạy đồng thời trên hai virtual threads | Mỗi thread chỉ thấy binding của mình; không có global mutable state chung. |
| Nested scope rebind key tracing | Inner đọc inner; thoát inner phục hồi outer; sau outer key unbound. |
| Exception xảy ra giữa request | Binding được tháo/restored ở finally của cơ chế scope, không cần `ThreadLocal.remove()`. |
| Đọc ngoài request | `get()` ném `NoSuchElementException` hoặc accessor ném `IllegalStateException` có ý nghĩa. |
| Không có quyền nghiệp vụ | Bị tầng tin cậy từ chối; không có code phụ thuộc vào việc key tồn tại để cấp quyền. |
| Mutable collection đưa vào record | Snapshot không bị thay đổi khi collection đầu vào bị sửa về sau. |
| `where(KEY, null)` | API có thể tạo binding null; chính sách context của ứng dụng phải từ chối/kiểm tra rõ. |
| Key bị vô tình trả từ API | Kiểm tra source/API công khai, tránh method trả `ScopedValue<?>` hoặc toàn bộ credential-bearing context. |
| Manual executor/`CompletableFuture` | Không tự giả định có kế thừa; kiểm thử explicit propagation và tuổi thọ tác vụ. |
| StructuredTaskScope trong binding (JDK 27 preview) | Children đọc cùng snapshot; parent đợi chúng kết thúc trước khi scope bị tháo. |
| Hai tenant cùng sử dụng ứng dụng | Cross-tenant data check ở resource layer, không chỉ ở ScopedValue accessor. |

### 10.1. Một test concurrency đơn giản không cần preview

Có thể chạy hai virtual threads độc lập, **mỗi thread tự mở binding của mình**; đây là cách kiểm tra isolation mà không phụ thuộc Structured Concurrency:

```java
import java.util.concurrent.CountDownLatch;

public class IndependentBindings {
    private static final ScopedValue<String> REQ = ScopedValue.newInstance();

    static Thread start(String requestId, CountDownLatch ready,
                        CountDownLatch release) {
        return Thread.startVirtualThread(() ->
            ScopedValue.where(REQ, requestId).run(() -> {
                ready.countDown();
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
                System.out.println(REQ.get());
            })
        );
    }

    public static void main(String[] args) throws InterruptedException {
        var ready = new CountDownLatch(2);
        var release = new CountDownLatch(1);
        Thread a = start("request-A", ready, release);
        Thread b = start("request-B", ready, release);
        ready.await();
        release.countDown();
        a.join();
        b.join();
        System.out.println(REQ.isBound()); // false ở main thread
    }
}
```

Hai dòng output request-A/request-B có thể đổi thứ tự vì scheduler khác nhau, nhưng mỗi thread luôn đọc **binding do chính nó thiết lập**. Ví dụ này **không minh họa kế thừa tự động** từ parent sang child: mỗi virtual thread có `ScopedValue.where(...)` riêng.

### 10.2. Những lỗi thiết kế cần được phát hiện khi review

| Mẫu sai | Vì sao nguy hiểm? | Thay bằng |
|---|---|---|
| `public static final ScopedValue<AuthCtx> KEY` | Code ngoài class có thể đọc và rebind context trong nested scope. | `private static final`; API đọc hẹp, trusted binder. |
| `record Context(Set<Role> roles)` với set mutable | Record chỉ giữ reference; roles có thể đổi giữa request. | `Set.copyOf` với phần tử bất biến, defensive snapshot. |
| Public method `bind(String user, Set<String> roles)` nhận input trực tiếp | Caller có thể tự nhận là admin. | Binding chỉ được gọi sau authentication/claims verification. |
| `return CONTEXT.get()` ở API logging công khai | Làm lộ principal, roles hoặc metadata không cần thiết. | Trả request ID đã kiểm tra, ẩn chi tiết nhạy cảm. |
| Dựa vào `isBound()` để cho phép thao tác nhạy cảm | Bất kỳ request bound nào cũng được coi là hợp lệ. | Authorization ở resource/service layer. |
| Gửi `RequestContext` có session mutable vào queue nền | Context sống lâu hơn request; dữ liệu/stale permission có thể bị dùng sai. | Chỉ truyền giá trị tối thiểu, ủy quyền rõ và xử lý deadline. |
| Tin rằng `Thread.startVirtualThread` kế thừa mọi key | Không có ngữ nghĩa inheritance tổng quát như StructuredTaskScope. | Tạo binding trong child, hoặc StructuredTaskScope đúng phiên bản. |
| Gọi `ScopedValue.get()` khi chưa bind | `NoSuchElementException` ở tầng sâu khó chẩn đoán. | Xác lập entrypoint và accessor `orElseThrow` có ý nghĩa. |
| Giữ `Carrier` để “gắn context cả đời ứng dụng” | Phá vỡ kỳ vọng phạm vi request, dễ reuse sai bản sắc/permission. | Tạo binding tại request boundary bằng `where(...).run/call`. |

## 11. Hướng triển khai cho HTTP filter và RPC interceptor

Một thiết kế phổ biến:

```mermaid
flowchart TD
  A["Nhận HTTP/RPC request"] --> B["Authenticate token/session"]
  B --> C{"Claims hợp lệ?"}
  C -->|"Không"| D["401/403, không bind security context"]
  C -->|"Có"| E["Tạo RequestContext bất biến"]
  E --> F["ScopedValue.where(KEY, ctx).call(...)"]
  F --> G["Controller / Service / Repository"]
  G --> H["Chỉ đọc qua accessor cần thiết"]
  H --> I["Service kiểm tra quyền tại resource boundary"]
  I --> J["Đóng I/O, hoàn tất child tasks"]
  J --> K["Thoát scope, binding tự restore"]
```

Thực hiện theo trình tự:

1. **Xác thực đầu vào**: verify chữ ký token/session, expiry, tenant, audience và tính hợp lệ claims theo hệ thống đang sử dụng.
2. **Tạo snapshot**: sinh/chuẩn hóa request ID, xác định principal/permissions từ nguồn được tin cậy, copy dữ liệu mutable, đặt deadline.
3. **Mở scope đúng ranh giới**: sau xác thực, bọc toàn bộ synchronous request call chain trong `where(KEY, context).call(...)`.
4. **Thu hẹp quyền đọc**: cung cấp `requestIdForLogging()` cho telemetry; quyền nghiệp vụ qua authorization service, không export raw key.
5. **Xử lý concurrency rõ ràng**: nếu dùng StructuredTaskScope, mở scope trong binding và đợi children xong; nếu dùng executor khác, truyền snapshot tối thiểu tường minh.
6. **Đóng tài nguyên và scope**: hoàn tất response, DB connection, streams và child tasks trong phạm vi; exception vẫn phải được chuyển tới HTTP/RPC exception mapper phù hợp.
7. **Theo dõi**: metrics cho unbound access, từ chối quyền, lỗi propagated context, request timeout và tenant isolation. Không log toàn bộ object context.

Không nên gom một transaction vào request context chỉ để các repository truy cập ẩn; transaction còn có chính sách rollback/commit và vòng đời khác, thường nên do transaction manager quyết định. ScopedValue xử lý **truyền metadata** chứ không tự quản lý I/O, cancellation hoặc transaction.

## 12. Nâng cấp Java 24 và cách biên dịch

### 12.1. Mã Scoped Values đã chuẩn trên JDK 25+

Với ví dụ `ScopedRequestContextDemo.java`:

```bash
java --version
javac --version
javac --release 25 ScopedRequestContextDemo.java
java ScopedRequestContextDemo
```

Có thể thay `--release 25` bằng `--release 27` khi sản phẩm chỉ hỗ trợ Java 27 và compiler tương ứng có sẵn. **Không cần `--enable-preview` chỉ vì dùng `ScopedValue`**.

### 12.2. Đối chiếu mã Java 24 Fourth Preview

Nếu phải duy trì và kiểm chứng mã trên **đúng JDK 24**:

```bash
# Chỉ dùng với java và javac thực sự thuộc JDK 24:
javac --enable-preview --release 24 -Xlint:preview ScopedRequestContextDemo.java
java --enable-preview ScopedRequestContextDemo
```

Ở JDK 24, `ScopedValue` là preview; các class preview có ràng buộc phiên bản. **Không dùng `javac --enable-preview --release 24` của JDK 27 để bật lại preview JDK 24**. Khi nâng lên JDK 25+, build lại với target phù hợp và **bỏ preview flag nếu không còn tính năng preview khác**.

### 12.3. Nếu đồng thời dùng Structured Concurrency

Trên JDK 27, ScopedValues đã chuẩn nhưng `StructuredTaskScope` vẫn preview, nên riêng `ScopedInheritance27.java`:

```bash
javac --enable-preview --release 27 ScopedInheritance27.java
java --enable-preview ScopedInheritance27
```

Không sao chép source StructuredTaskScope JDK 24 (như `ShutdownOnSuccess`) sang JDK 27; API preview của nó đã thay đổi qua nhiều vòng. Việc truyền scoped value trong structured child tasks vẫn là ý tưởng hiện hành, nhưng phải kiểm tra signature của **release thật**.

### 12.4. Ma trận ra quyết định

| Điều kiện dự án | Lựa chọn |
|---|---|
| Chạy Java 25+ và cần request metadata bất biến xuyên qua nhiều method | Sử dụng `ScopedValue<RequestContext>` đóng gói kín key và bind ở request boundary. |
| Phải hỗ trợ Java 17/21 | Dùng parameter rõ ràng hoặc framework context/ThreadLocal được dọn đúng vòng đời; không phụ thuộc trực tiếp `ScopedValue` trong đường chạy Java cũ. |
| Chỉ cần 1–2 method dùng dữ liệu | Method parameter thường rõ ràng hơn và dễ kiểm thử. |
| Dùng virtual threads nhiều | ScopedValues có thể phù hợp hơn ThreadLocal cho dữ liệu truyền một chiều; vẫn phải benchmark ứng dụng và xét phần async không structured. |
| Sử dụng StructuredTaskScope trên JDK 27 | Cần preview flag cho **StructuredTaskScope**, bảo đảm child tasks kết thúc trong binding, và giữ context bất biến. |
| Chứa permission nhạy cảm hoặc dữ liệu đa tenant | Binding chỉ sau auth, không lộ key hay full context, kiểm soát ACL/resource riêng, xử lý expiry/revocation. |

## 13. Bài tập và câu hỏi tự kiểm tra

**Bài 1 — Phạm vi:** Khai báo `private static final ScopedValue<String> REQUEST_ID`, bind `req-1` trong `run` rồi đọc bằng `get()`. Sau đó gọi `get()` ngoài scope. Giải thích vì sao nhận `NoSuchElementException`, và vì sao `isBound()` trả `false`.

**Bài 2 — Defensive copy:** Dùng một `HashSet<String>` làm roles khi tạo record; sau khi bind, sửa set gốc. So sánh record không dùng `Set.copyOf` với record có defensive copy, và giải thích vì sao bản đầu có thể gây lỗi phân quyền.

**Bài 3 — Capability:** Vì sao `public static ScopedValue<AuthCtx> key()` làm vô hiệu ý tưởng giới hạn quyền truy cập? Hãy viết một API `currentRequestId()` không lộ principal/permission và chỉ cho phép tầng xác thực bind context.

**Bài 4 — Nested scope:** Bind `TRACE=outer`, sau đó trong nested scope bind `TRACE=inner`, rồi ném exception. Hãy mô tả giá trị được đọc trong nested scope, ở ngoài nested scope nhưng trong outer, và sau khi outer kết thúc.

**Bài 5 — Concurrency:** Trong JDK 27, dùng `StructuredTaskScope.open()` **bên trong** binding và fork hai subtask đọc request ID. Giải thích vì sao mọi task cùng nhìn thấy snapshot, nhưng Structured Concurrency vẫn cần preview dù ScopedValues đã chuẩn.

**Bài 6 — Audit bảo mật:** Một API public cho client truyền `principalId` và `Set.of("admin")` rồi tự bind. Hãy chỉ ra vấn đề, đề xuất cách lấy identity từ authentication filter, kiểm tra scope/authorization ở resource layer và ngăn log lộ thông tin nhạy cảm.

**Bài 7 — Chọn phiên bản:** Viết lệnh biên dịch Java 24 với preview và Java 25 không preview cho cùng ví dụ scoped value. Giải thích cách loại bỏ cấu hình preview lỗi thời khi nâng dự án nhưng vẫn giữ flag cho tính năng preview khác nếu còn.

## 14. Kết luận áp dụng trên JDK hiện nay

Scoped Values giải quyết nhu cầu **truyền dữ liệu một chiều, có phạm vi rõ và khó bị giữ sót giữa các request**. Cách dùng bền vững trên JDK 25–27 là giữ một hoặc một số ít `private static final ScopedValue<T>` làm khóa, **gắn snapshot bất biến** bằng `ScopedValue.where(...).run/call(...)` tại trusted request boundary, và chỉ mở các accessor thực sự cần.

Quyền truy cập đến **khóa** là vấn đề **đóng gói Java và capability**; quyền truy cập tới **dữ liệu nghiệp vụ** là vấn đề **authentication, authorization và phân tách tenant**. Cần quản lý cả hai; key private không thay thế một hệ thống phân quyền đúng, và record chứa collection không tự bảo đảm bất biến sâu.

Khi chuyển qua thread khác, không giả định binding tự lan truyền qua executor/`CompletableFuture`. Có thể dùng cơ chế kế thừa với StructuredTaskScope theo JDK đích, nhưng API Structured Concurrency vẫn preview ở JDK 27. Với mã cũ Java 24, ScopedValues là Fourth Preview; khi triển khai JDK 25+ nó đã chuẩn và **không cần bật preview riêng**. Luôn kiểm thử request isolation, lỗi, concurrency, auth và lifecycle trên runtime thực sự.

## 15. Nguồn chính thức

1. [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — trạng thái tại JDK 24 và mục tiêu truyền dữ liệu bất biến.
2. [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506) — chuẩn hóa trong JDK 25.
3. [Oracle Java SE 24 — `ScopedValue` (Preview)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) — ngữ nghĩa của vòng Fourth Preview.
4. [Oracle Java SE 25 — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — API chuẩn, capability key và rebinding.
5. [Oracle Java SE 27 — `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — binding theo thread, inherited structured tasks, immutability và `orElseThrow`.
6. [Oracle Java SE 27 — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — mapping bất biến, `run/call/where` và phục hồi scope.
7. [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) và [Oracle JDK 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — inheritance trong subtasks, quy tắc scope/owner.
8. [Oracle Java SE 25 — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — xác nhận Scoped Values là API chuẩn.
9. [Oracle JDK 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release` và `--enable-preview` khi dùng tính năng độc lập còn preview.
10. [Oracle JDK 27 — Java Platform Module System](https://docs.oracle.com/en/java/javase/27/core/java-platform-module-system.html) — ranh giới module, export/open và kiểm soát khả năng truy cập package.

> **Giới hạn thực hành:** Các ví dụ Java cần được biên dịch bằng đúng phiên bản JDK đã nêu; code minh họa rời trong bài không phải tất cả đều là một file độc lập. Bài STEP 4 chỉ hoàn tất về mặt nội dung và lưu tệp; Content QA chuyên môn, kiểm thử hệ thống xác thực thật và benchmark thuộc các bước kiểm tra riêng.
