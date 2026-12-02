# Quan hệ với ScopedValue và virtual thread

`ScopedValue`, virtual thread và structured concurrency giải quyết ba phần liên quan của một tác vụ đồng thời. `ScopedValue` truyền context theo dynamic scope mà không phải thêm tham số vào mọi phương thức; virtual thread cung cấp thread nhẹ cho các tác vụ thường chờ I/O; `StructuredTaskScope` nhóm các tác vụ con thành một đơn vị có vòng đời, kết quả và quy tắc hủy rõ ràng.

Khi dùng cùng nhau, thread cha bind context bằng `ScopedValue`, mở `StructuredTaskScope` trong chính phạm vi binding đó, rồi fork các tác vụ con. Mỗi tác vụ con thường chạy trên một virtual thread và kế thừa các binding đã được scope ghi nhận. Nhờ vậy, code trong tác vụ con có thể đọc cùng request context mà không cần truyền context qua từng lời gọi hàm.

## 1. Trạng thái API trong Java hiện đại

Ba tính năng có lịch sử và trạng thái khác nhau:

| Tính năng | JEP | Phiên bản ổn định / trạng thái hiện tại |
| --- | --- | --- |
| Virtual Threads | JEP 444 | Ổn định từ JDK 21 |
| Scoped Values | JEP 506 | Ổn định từ JDK 25 |
| Structured Concurrency | JEP 533, JEP 543 | JDK 27: preview lần thứ bảy; JDK 28: đã được hoàn thiện qua JEP 543 và có trong JDK 28 Early Access |

Structured Concurrency đã trải qua hai vòng incubator trong JDK 19–20 và bảy vòng preview trong JDK 21–27. JDK 27 là bản GA gần nhất tại thời điểm biên soạn và vẫn yêu cầu bật preview cho `StructuredTaskScope`. JEP 543 đã được tích hợp vào JDK 28 để biến API thành API chính thức, không còn preview; tuy nhiên JDK 28 vẫn là bản Early Access, chưa phải bản GA.

| Phiên bản | JEP | Trạng thái Structured Concurrency |
| --- | --- | --- |
| JDK 19 | JEP 428 | Incubator lần đầu |
| JDK 20 | JEP 437 | Incubator lần hai |
| JDK 21 | JEP 453 | Preview lần đầu |
| JDK 22 | JEP 462 | Preview lần hai |
| JDK 23 | JEP 480 | Preview lần ba |
| JDK 24 | JEP 499 | Preview lần thứ tư |
| JDK 25 | JEP 505 | Preview lần thứ năm |
| JDK 26 | JEP 525 | Preview lần thứ sáu |
| JDK 27 | JEP 533 | Preview lần thứ bảy |
| JDK 28 | JEP 543 | Hoàn thiện API; hiện có trong Early Access |

Với JDK 27, cần bật `--enable-preview` ở cả compiler và runtime khi dùng `StructuredTaskScope`. Với JDK 28 Early Access có JEP 543, có thể biên dịch và chạy API đã hoàn thiện mà không bật preview. `ScopedValue` và virtual thread vốn đã ổn định, nên bản thân hai API này không cần cờ preview.

## 2. Vai trò của từng thành phần

| Thành phần | Trách nhiệm | API thường dùng |
| --- | --- | --- |
| `ScopedValue<T>` | Truyền request context, user identity, tenant hoặc correlation ID theo dynamic scope | `newInstance()`, `where()`, `get()` |
| Virtual thread | Chạy một tác vụ độc lập với chi phí tài nguyên thấp hơn platform thread | `Thread.ofVirtual()`, `Executors.newVirtualThreadPerTaskExecutor()` |
| `StructuredTaskScope` | Quản lý nhóm tác vụ con, chờ kết quả, truyền cancellation và giới hạn vòng đời | `open()`, `fork()`, `join()`, `close()` |

`StructuredTaskScope` mặc định tạo một virtual thread cho mỗi lần `fork`. Có thể cấu hình một `ThreadFactory` khác nếu cần đặt tên thread hoặc điều chỉnh cách tạo thread. Scope không làm code chạy nhanh hơn về mặt CPU; nó cung cấp cấu trúc quản lý tác vụ và mặc định sử dụng virtual thread để tăng khả năng phục vụ nhiều tác vụ thường xuyên chờ I/O.

## 3. Cách ScopedValue được truyền vào tác vụ con

Việc kế thừa binding diễn ra theo thứ tự cụ thể:

1. Thread cha bind một hoặc nhiều key bằng `ScopedValue.where(key, value)`.
2. Trong lúc binding còn hiệu lực, thread cha mở `StructuredTaskScope`.
3. Khi scope được mở, nó chụp các binding ScopedValue đang có trên thread cha.
4. Mỗi lần `fork(...)`, scope tạo một thread cho tác vụ con. Mặc định thread đó là virtual thread và kế thừa các binding đã được chụp.
5. Code chạy trong tác vụ con có thể gọi `KEY.get()` để đọc giá trị được kế thừa.
6. `join()` đợi kết quả theo chính sách của scope; `close()` bảo đảm các thread con đã kết thúc trước khi luồng điều khiển rời khỏi scope.

```mermaid
flowchart TD
    A[Thread cha] --> B[ScopedValue.where REQUEST = context]
    B --> C[StructuredTaskScope.open]
    C --> D[Chụp binding hiện tại]
    D --> E[fork task A]
    D --> F[fork task B]
    E --> G[Virtual thread A kế thừa context]
    F --> H[Virtual thread B kế thừa context]
    G --> I[REQUEST.get]
    H --> J[REQUEST.get]
    I --> K[join và xử lý kết quả]
    J --> K
    K --> L[close: đợi các tác vụ kết thúc]
```

Điểm quan trọng là scope chụp binding **khi mở scope**. Các binding đang có tại thời điểm `fork` phải khớp với binding đã chụp. Nếu mở scope trước rồi thay đổi binding trước khi fork, `fork` có thể ném `StructureViolationException`. Vì vậy, hãy mở scope bên trong `run(...)` hoặc `call(...)` đang bind context.

## 4. Ví dụ: chia một request thành hai tác vụ con

Một trang tổng quan cần tải hồ sơ người dùng và quyền truy cập. Cả hai thao tác cần cùng `RequestContext`, nhưng ta không muốn thêm tham số context vào mọi phương thức trong call chain.

```java
import java.util.Set;
import java.util.concurrent.StructuredTaskScope;

public final class DashboardService {

    record RequestContext(String requestId, String tenantId) { }
    record UserProfile(String displayName) { }
    record Permissions(Set<String> roles) { }
    record Dashboard(UserProfile profile, Permissions permissions) { }

    private static final ScopedValue<RequestContext> REQUEST =
        ScopedValue.newInstance();

    static Dashboard loadDashboard(RequestContext context) throws Exception {
        return ScopedValue.where(REQUEST, context).call(() -> {
            // Scope được mở khi REQUEST đã bind.
            try (var scope = StructuredTaskScope.open()) {
                var profileTask = scope.fork(DashboardService::loadProfile);
                var permissionsTask = scope.fork(DashboardService::loadPermissions);

                // Chờ cả hai tác vụ thành công hoặc nhận lỗi theo chính sách mặc định.
                scope.join();

                return new Dashboard(profileTask.get(), permissionsTask.get());
            }
        });
    }

    private static UserProfile loadProfile() {
        RequestContext context = REQUEST.get();
        return new UserProfile("User from tenant " + context.tenantId());
    }

    private static Permissions loadPermissions() {
        RequestContext context = REQUEST.get();
        return new Permissions(Set.of("read:" + context.tenantId()));
    }
}
```

Trong ví dụ:

- `REQUEST` là một key ổn định, được khai báo `private static final`.
- `ScopedValue.where(REQUEST, context).call(...)` bind context trong thời gian lambda chạy.
- `StructuredTaskScope.open()` được gọi bên trong binding, vì vậy scope chụp đúng context của request.
- Hai lần `fork(...)` mặc định tạo hai virtual thread. Mỗi thread kế thừa binding `REQUEST`.
- `loadProfile()` và `loadPermissions()` gọi `REQUEST.get()` trực tiếp, không cần nhận context làm tham số.
- `join()` chờ kết quả; sau đó `get()` lấy kết quả của các subtask đã hoàn tất thành công.
- Khi thoát khối `try`, `close()` đợi mọi subtask kết thúc. Sau khi `call(...)` hoàn tất, binding `REQUEST` được khôi phục hoặc trở về trạng thái chưa bind.

Ví dụ dùng chính API `StructuredTaskScope.open()` và `Joiner` của các bản JDK hiện đại. Các ví dụ từ preview cũ dùng constructor công khai hoặc các lớp `ShutdownOnFailure`/`ShutdownOnSuccess` không phải mẫu API cần dùng cho JDK 27/28.

## 5. Vì sao phải mở scope sau khi bind context?

Scope ghi nhận binding tại thời điểm được tạo để bảo đảm thread cha không kết thúc dynamic scope trong khi thread con vẫn cần đọc giá trị đó. JDK kiểm tra binding hiện hành khi fork để tránh trường hợp subtask nhận một binding sắp bị khôi phục.

Mẫu đúng:

```java
// Giả sử REQUEST và context đã được khai báo trong lớp gọi.
ScopedValue.where(REQUEST, context).run(() -> {
    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> use(REQUEST.get()));
        scope.join();
    }
});
```

Mẫu sai về cấu trúc:

```java
// Giả sử REQUEST, context và use(...) đã được khai báo trong lớp gọi.
try (var scope = StructuredTaskScope.open()) {
    ScopedValue.where(REQUEST, context).run(() ->
        scope.fork(() -> use(REQUEST.get()))
    );
    scope.join();
}
```

Ở mẫu thứ hai, scope được mở khi `REQUEST` chưa bind. Đến lúc `fork`, binding hiện tại khác với binding mà scope đã chụp; việc fork có thể ném `StructureViolationException`. Ngoài ra, lambda `run(...)` kết thúc trước khi `join()` chạy, nên binding cũng đã hết hiệu lực. Hãy đặt toàn bộ vòng đời của scope bên trong dynamic scope của ScopedValue.

## 6. Phạm vi kế thừa và rebinding trong tác vụ con

Binding được kế thừa theo cây tác vụ có cấu trúc, không chỉ một cấp. Nếu một subtask mở một `StructuredTaskScope` khác, scope lồng nhau sẽ chụp các binding hiện hành của subtask đó, bao gồm binding được kế thừa từ thread cha.

Một subtask cũng có thể bind lại key cho một đoạn xử lý riêng:

```java
// Trong DashboardService ở ví dụ trước; REQUEST đã được khai báo.
private static void processTenant(RequestContext parentContext) {
    var childContext = new RequestContext(
        parentContext.requestId(), "tenant-preview"
    );

    ScopedValue.where(REQUEST, childContext).run(() -> {
        // REQUEST.get() trả về childContext trong đoạn này.
        processTenantData(REQUEST.get());
    });

    // Sau run(...), binding được kế thừa từ thread cha được khôi phục.
}
```

Rebinding chỉ thay đổi giá trị trong dynamic scope của thread thực hiện. Các thread con được fork từ một scope khác sẽ kế thừa binding được chụp khi scope đó mở. Không thay đổi binding ở thread cha sau khi mở scope rồi kỳ vọng các subtask đã fork sẽ tự nhận giá trị mới.

## 7. Không nhầm kế thừa ScopedValue với việc tạo virtual thread tùy ý

Virtual thread là một loại `Thread`, không tự tạo ra quan hệ cha-con có cấu trúc giữa các tác vụ. `Thread.ofVirtual().start(...)` và `Executors.newVirtualThreadPerTaskExecutor()` giúp chạy tác vụ trên virtual thread, nhưng không cung cấp các bảo đảm `fork`/`join`/`close` của `StructuredTaskScope`.

Đặc biệt, không nên giả định một virtual thread được tạo tùy ý hoặc một tác vụ gửi vào executor sẽ tự kế thừa binding `ScopedValue` của thread gửi tác vụ. API `Thread` có quy tắc riêng cho `InheritableThreadLocal`; đó không phải cơ chế kế thừa ScopedValue. Cơ chế kế thừa ScopedValue được bảo đảm trong trường hợp `StructuredTaskScope` chụp binding khi mở scope và truyền binding đó cho các subtask được fork.

Nếu dùng executor hoặc tạo thread độc lập, hãy truyền context như một tham số tường minh, hoặc bind lại giá trị trong chính tác vụ con:

```java
// Trong lớp có key REQUEST và phương thức processRequest().
RequestContext captured = REQUEST.get();

Thread.ofVirtual().start(() ->
    ScopedValue.where(REQUEST, captured).run(() -> processRequest())
);
```

Ví dụ này chủ động lấy context ở thread cha rồi bind lại trong virtual thread mới. Tuy nhiên, nó vẫn không tự cung cấp chính sách chờ, gom lỗi và hủy nhóm tác vụ. Nếu các tác vụ có quan hệ cha-con và phải kết thúc cùng nhau, `StructuredTaskScope` thể hiện quan hệ đó rõ ràng hơn.

## 8. Cancellation, lỗi và vòng đời virtual thread

Với `StructuredTaskScope.open()` mặc định:

- `join()` đợi các subtask hoàn tất.
- Nếu mọi subtask thành công, `join()` trả về bình thường.
- Nếu một subtask thất bại, scope hủy các subtask còn lại và `join()` ném `ExecutionException` với lỗi của một subtask làm cause.
- Khi khối `try` kết thúc, `close()` đợi các thread con đã kết thúc trước khi thread cha tiếp tục.
- Nếu thread cha bị interrupt khi đang `join()`, `join()` ném `InterruptedException`.

Cancellation thường gửi interrupt đến thread đang chạy subtask. Vì vậy, code subtask phải phản hồi interrupt và kết thúc sớm. Một tác vụ mắc kẹt trong lời gọi không thể interrupt có thể khiến `close()` chờ rất lâu, thậm chí vô thời hạn.

Có thể dùng `Joiner` để chọn chính sách khác, ví dụ lấy kết quả đầu tiên thành công hoặc thu thập tất cả kết quả thành công. Có thể cấu hình timeout cho scope bằng `withTimeout(...)`; timeout sẽ hủy các subtask chưa hoàn tất và được thể hiện qua `CancelledByTimeoutException` trong kết quả lỗi của `join()`.

## 9. Dữ liệu ScopedValue phải an toàn khi chia sẻ

ScopedValue giới hạn thời gian và phạm vi binding của một tham chiếu. Nó không sao chép object và cũng không làm object trở thành immutable. Khi nhiều virtual thread đọc cùng một giá trị được kế thừa, hãy dùng object immutable như `record`, hoặc đồng bộ tất cả truy cập nếu object cần mutable.

Ví dụ `RequestContext` trong bài là record với các thành phần `String`, phù hợp để chia sẻ chỉ đọc. Tránh bind một đối tượng context mutable rồi để nhiều subtask cùng sửa các trường của nó mà không có đồng bộ.

Key cũng là capability để đọc giá trị. Hãy giới hạn quyền truy cập key bằng `private static final` và cung cấp phương thức đọc có chủ đích nếu các package khác cần context. Không công khai key rộng hơn mức cần thiết.

## 10. Virtual thread phù hợp với loại công việc nào?

Virtual thread hữu ích nhất cho ứng dụng có nhiều tác vụ đồng thời nhưng phần lớn thời gian chờ I/O, ví dụ gọi HTTP service, truy vấn cơ sở dữ liệu hoặc đọc/ghi socket. Khi virtual thread bị treo tại một thao tác I/O hỗ trợ, runtime có thể tạm dừng nó và dùng carrier thread cho virtual thread khác.

Virtual thread không làm một đoạn tính toán CPU-bound chạy nhanh hơn. Nếu mỗi subtask chủ yếu tính toán dài, số tác vụ chạy đồng thời vẫn cần được giới hạn theo năng lực CPU. Đừng tạo hàng triệu tác vụ CPU-bound chỉ vì virtual thread nhẹ.

Structured concurrency giúp tổ chức vòng đời và chính sách lỗi; virtual thread giúp mở rộng số tác vụ chờ I/O; ScopedValue giúp truyền context trong cây tác vụ. Ba tính năng bổ trợ nhau nhưng không thay thế vai trò của nhau.

## 11. Cấu hình theo JDK mục tiêu

### JDK 27 — Structured Concurrency vẫn là preview

JDK 27 phát hành JEP 533, preview lần thứ bảy. Cần bật preview ở cả hai bước:

```bash
javac --enable-preview --release 27 -d out DashboardService.java
java --enable-preview -cp out DashboardService
```

### JDK 28 Early Access — API đã được hoàn thiện

JEP 543 hoàn thiện Structured Concurrency trong JDK 28 mà không thay đổi API so với preview thứ bảy của JDK 27. Trên bản JDK 28 Early Access có tích hợp JEP 543, bỏ `--enable-preview`:

```bash
javac --release 28 -d out DashboardService.java
java -cp out DashboardService
```

JDK 28 vẫn là Early Access tại thời điểm biên soạn, vì vậy hãy kiểm tra build và lịch phát hành trước khi chọn nó làm runtime production. Nếu triển khai trên JDK 27 GA, `StructuredTaskScope` vẫn chịu trạng thái preview của JDK 27.

## 12. Những lỗi thiết kế thường gặp

- **Mở scope trước khi bind ScopedValue:** scope chụp binding quá sớm; `fork` có thể phát hiện binding khác và ném `StructureViolationException`.
- **Cho rằng mọi virtual thread đều tự nhận context:** chỉ dựa vào cơ chế kế thừa của `StructuredTaskScope`; với thread/executor độc lập, truyền hoặc bind context rõ ràng.
- **Thoát khỏi binding trước khi scope đóng:** các subtask có thể còn chạy khi binding cha đã kết thúc. Đặt scope hoàn toàn bên trong `run(...)` hoặc `call(...)`.
- **Bind object mutable rồi sửa đồng thời:** ScopedValue chỉ chia sẻ tham chiếu; dùng object immutable hoặc đồng bộ truy cập.
- **Bỏ qua interrupt:** subtask không phản hồi interrupt có thể giữ scope mở lâu khi cancellation hoặc close.
- **Dùng virtual thread cho tính toán CPU-bound không giới hạn:** virtual thread tăng khả năng phục vụ tác vụ chờ I/O, không tăng số lõi CPU.
- **Dùng API StructuredTaskScope từ preview quá cũ:** dùng `StructuredTaskScope.open(...)`, `fork`, `join`, `Joiner` của JDK 27/28; các constructor và lớp `ShutdownOnFailure`/`ShutdownOnSuccess` thuộc dạng API cũ.
- **Dùng `--enable-preview` trên JDK 28 cho StructuredTaskScope:** JEP 543 đã hoàn thiện API trong JDK 28; preview flag không còn cần cho API này trên JDK 28.

## 13. Quy trình thiết kế một nhóm tác vụ có context

1. Xác định context cần chia sẻ và tạo một key `private static final ScopedValue<Context>`.
2. Dùng record hoặc object immutable để biểu diễn context.
3. Bind context ở ranh giới request bằng `ScopedValue.where(key, value)`.
4. Mở `StructuredTaskScope` bên trong binding để scope chụp đúng context.
5. Fork từng thao tác độc lập; mặc định mỗi subtask chạy trên một virtual thread và có thể đọc context qua key.
6. Chọn chính sách `Joiner` phù hợp với yêu cầu: cần tất cả kết quả, kết quả đầu tiên thành công hay chính sách riêng.
7. Gọi `join()` và xử lý kết quả/lỗi; bảo đảm subtask phản hồi interrupt.
8. Để `close()` hoàn tất trước khi binding kết thúc.
9. Chọn JDK mục tiêu và cấu hình preview chính xác: JDK 27 cần preview cho StructuredTaskScope; JDK 28 có JEP 543 hoàn thiện không cần preview.

Khi phối hợp đúng, ScopedValue truyền context xuyên qua các lời gọi và các subtask, virtual thread thực thi những tác vụ chờ I/O với khả năng mở rộng cao, còn StructuredTaskScope bảo đảm nhóm tác vụ có vòng đời, cancellation và kết quả được quản lý cùng nhau.

## Tài liệu tham khảo

- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — binding theo dynamic scope và API ScopedValue ổn định từ JDK 25.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — preview thứ bảy, virtual thread mặc định, inheritance của ScopedValue, `fork`, `join`, `close` và `Joiner`.
- [StructuredTaskScope — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — API đã hoàn thiện, cách kế thừa ScopedValue và hợp đồng hiện hành.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — hoàn thiện Structured Concurrency trong JDK 28.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — preview cuối cùng trong JDK 27.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — Scoped Values trở thành API ổn định trong JDK 25.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444) — Virtual Threads ổn định trong JDK 21.
- [Virtual Threads — Java SE 27 Guide](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — đặc điểm, cách tạo và trường hợp sử dụng virtual thread.
- [Thread — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/lang/Thread.html) — tạo virtual thread và các cơ chế kế thừa khi tạo thread.
- [JDK 28 Release Schedule](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — trạng thái phát hành JDK 28.
