# Quan hệ với virtual thread và kế thừa ngữ cảnh có cấu trúc

ScopedValue là cách truyền dữ liệu ngữ cảnh tới các method được gọi sâu trong cùng luồng thực thi mà không phải thêm tham số qua mọi tầng gọi. Từ **JDK 25**, Scoped Values đã là API ổn định theo JEP 506; mã sử dụng ScopedValue không cần bật preview. Khi kết hợp với virtual threads và structured concurrency, API này giúp truyền ngữ cảnh request, người dùng hoặc tenant tới các tác vụ con có vòng đời rõ ràng.

Cần phân biệt hai trạng thái phiên bản: **ScopedValue ổn định từ JDK 25**, còn **StructuredTaskScope vẫn là preview trong JDK 26** (JEP 525, lần preview thứ sáu). Vì vậy, ví dụ ScopedValue trong một thread dùng API ổn định; ví dụ kế thừa binding qua task scope sử dụng StructuredTaskScope và cần bật preview trên JDK 26.

## 1. ScopedValue lưu ngữ cảnh theo phạm vi thực thi

Một ScopedValue<T> là một khóa dùng để truy cập giá trị đã được bind cho thread hiện tại. Binding có hiệu lực trong một khoảng thực thi xác định, gọi là *dynamic scope*.

~~~java
import java.lang.ScopedValue;

final class RequestContextHolder {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId)
                .run(() -> processRequest());
    }

    private static void processRequest() {
        validate();
        loadData();
    }

    private static void validate() {
        System.out.println("Validate request " + REQUEST_ID.get());
    }

    private static void loadData() {
        System.out.println("Load data for " + REQUEST_ID.get());
    }
}
~~~

Khi gọi handle("req-42"), các method processRequest(), validate() và loadData() có thể đọc cùng giá trị req-42 thông qua REQUEST_ID.get(). Các method trung gian không cần khai báo hoặc chuyển tiếp tham số requestId.

Binding chỉ tồn tại trong thời gian callback của run thực thi. Khi callback kết thúc bình thường hoặc ném exception, binding tự động trở về trạng thái trước đó. Không cần gọi remove() như với ThreadLocal.

### Những method quan trọng

| API | Công dụng |
|---|---|
| ScopedValue.newInstance() | Tạo một khóa ScopedValue mới, ban đầu chưa được bind |
| ScopedValue.where(key, value) | Tạo một Carrier chứa binding |
| Carrier.run(Runnable) | Chạy callback không trả kết quả trong phạm vi binding |
| Carrier.call(CallableOp) | Chạy callback có trả kết quả trong phạm vi binding |
| get() | Đọc giá trị đang bind cho thread hiện tại |
| isBound() | Kiểm tra khóa có đang được bind hay không |
| orElse(defaultValue) | Đọc giá trị hoặc trả về giá trị mặc định |
| orElseThrow(supplier) | Đọc giá trị hoặc ném exception nếu chưa bind |

Nếu gọi get() khi khóa chưa được bind trong thread hiện tại, API ném NoSuchElementException. Dùng isBound(), orElse(...) hoặc orElseThrow(...) khi binding có thể không tồn tại.

### Dùng call khi cần kết quả

~~~java
private static final ScopedValue<String> TENANT =
        ScopedValue.newInstance();

static String loadTenantName(String tenantId) {
    return ScopedValue.where(TENANT, tenantId)
            .call(() -> tenantService.findName(TENANT.get()));
}
~~~

call(...) trả lại kết quả từ callback. Exception của callback được truyền ra ngoài; sau khi callback hoàn tất, binding được khôi phục giống như với run(...).

## 2. Binding là theo thread, không theo carrier thread

Virtual thread là một đối tượng Thread do Java runtime lập lịch. Nó có thể được gắn lên một platform thread làm carrier để thực thi, rồi tạm tháo khỏi carrier khi chờ I/O hoặc một thao tác blocking. Sau đó runtime có thể tiếp tục virtual thread trên carrier khác.

ScopedValue gắn với **thread Java đang thực thi**. Khi code chạy trong virtual thread, binding thuộc về virtual thread đó và đi theo trạng thái thực thi của nó. Binding không thuộc về platform thread đang làm carrier. Vì vậy, việc virtual thread đổi carrier không làm thay đổi giá trị ScopedValue mà nó đang đọc.

~~~mermaid
flowchart TD
    A["Request context được bind"] --> B["Virtual thread V1"]
    B --> C["Thực thi trên carrier P1"]
    C --> D["Chờ I/O, virtual thread unmount"]
    D --> E["Thực thi tiếp trên carrier P2"]
    E --> F["ScopedValue vẫn giữ binding của V1"]
~~~

Điểm này giúp context hoạt động phù hợp với mô hình thread-per-task: mỗi request có thể chạy trên một virtual thread riêng, và các method trong cùng virtual thread đọc được binding của request đó.

Virtual threads được thiết kế để xử lý số lượng lớn tác vụ thường xuyên chờ I/O; chúng không làm một phép tính CPU chạy nhanh hơn. ScopedValue hỗ trợ truyền context trong mô hình này, còn khả năng mở rộng vẫn phụ thuộc vào I/O, CPU, kết nối và tài nguyên mà ứng dụng sử dụng.

## 3. Tạo virtual thread trực tiếp không tự kế thừa ScopedValue

Binding ScopedValue là per-thread. Việc một thread đang bind một giá trị rồi tạo một thread khác bằng Thread.ofVirtual().start(...) không tự động làm thread mới nhận binding đó.

Nếu tác vụ con được tạo trực tiếp, hãy truyền dữ liệu cần thiết một cách tường minh hoặc bind lại trên chính virtual thread con:

~~~java
import java.lang.ScopedValue;

final class VirtualThreadRequest {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void start(String requestId) throws InterruptedException {
        Thread worker = Thread.ofVirtual().start(() ->
                ScopedValue.where(REQUEST_ID, requestId)
                        .run(() -> process())
        );

        worker.join();
    }

    private static void process() {
        System.out.println("Processing " + REQUEST_ID.get());
    }
}
~~~

Ở ví dụ này, virtual thread mới tự thiết lập binding bằng where(...).run(...). Nó không nhận binding từ thread gọi start.

Cách bind tường minh phù hợp khi tạo một tác vụ con độc lập. Khi một công việc chia thành nhiều tác vụ con có quan hệ cha-con và cần chờ các tác vụ con hoàn tất trong cùng phạm vi, StructuredTaskScope cung cấp cơ chế kế thừa context có cấu trúc.

## 4. Kế thừa binding qua StructuredTaskScope

Khi một thread mở StructuredTaskScope trong lúc ScopedValue đang được bind, task scope **chụp lại các binding tại thời điểm mở scope**. Những thread được tạo bởi scope.fork(...) kế thừa các binding đã chụp.

Trong JDK 26, StructuredTaskScope mặc định tạo virtual threads cho các subtask. Nhờ đó, các virtual thread con có thể đọc cùng request context mà không phải truyền thủ công qua từng lời gọi.

~~~java
import java.lang.ScopedValue;
import java.util.concurrent.StructuredTaskScope;

record RequestContext(String userId, String tenantId) {}
record Dashboard(String profileSummary, String orderSummary) {}

final class DashboardService {

    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();

    static Dashboard load(RequestContext context)
            throws InterruptedException {

        return ScopedValue.where(REQUEST, context).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var profile = scope.fork(() ->
                        loadProfileSummary(REQUEST.get().userId()));

                var orders = scope.fork(() ->
                        loadOrderSummary(REQUEST.get().tenantId()));

                scope.join();

                return new Dashboard(profile.get(), orders.get());
            }
        });
    }

    private static String loadProfileSummary(String userId) {
        // Truy vấn phần tóm tắt hồ sơ người dùng
        return profileRepository.findSummary(userId);
    }

    private static String loadOrderSummary(String tenantId) {
        // Truy vấn tổng hợp đơn hàng
        return orderRepository.summary(tenantId);
    }
}
~~~

Trong ví dụ:

1. REQUEST được bind với một RequestContext trong callback của call(...).
2. StructuredTaskScope.open() được gọi khi binding đang có hiệu lực.
3. Task scope chụp binding hiện tại.
4. scope.fork(...) tạo các subtask trên virtual threads; các thread này kế thừa binding đã chụp.
5. loadProfileSummary(...) và loadOrderSummary(...) có thể gọi REQUEST.get() ở bất kỳ tầng method nào trong subtask.
6. scope.join() đợi các subtask hoàn tất theo chính sách của scope; try-with-resources đóng scope trước khi callback kết thúc.
7. Khi call(...) kết thúc, binding REQUEST được khôi phục.

Các lời gọi loadProfileSummary và loadOrderSummary trong ví dụ đại diện cho thao tác truy vấn của ứng dụng. Hai subtask trả về cùng kiểu String để phù hợp với kiểu kết quả chung của StructuredTaskScope. Các repository là thành phần minh họa, cần được nối với tầng truy cập dữ liệu thực tế của ứng dụng.

### Thứ tự mở scope và bind rất quan trọng

Task scope chụp binding lúc được mở. Vì vậy, hãy bind context **trước khi** gọi StructuredTaskScope.open().

~~~java
ScopedValue.where(REQUEST, context).call(() -> {
    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> useContext(REQUEST.get()));
        scope.join();
    }
    return null;
});
~~~

Nếu mở scope trước rồi mới bind ScopedValue trong một callback lồng bên trong, binding mới không thuộc snapshot của scope đã mở. Subtask của scope đó không nhận binding mới.

Khi gọi fork, StructuredTaskScope cũng kiểm tra các binding đang có hiệu lực có khớp với binding đã chụp lúc mở scope hay không. Kiểm tra này giúp tránh việc một subtask kế thừa binding có thể bị khôi phục trước khi subtask hoàn tất.

### Vòng đời cha-con giữ binding còn hiệu lực

Structured concurrency yêu cầu các subtask được quản lý trong phạm vi task cha. Khi đóng scope, thread sở hữu scope đợi các thread chạy subtask kết thúc. Nhờ đó, callback của ScopedValue.call(...) không kết thúc và khôi phục binding trong lúc các subtask vẫn đang sử dụng binding đã kế thừa.

Một subtask có thể mở một StructuredTaskScope khác. Các binding mà thread của subtask đang có hiệu lực tại thời điểm mở scope con sẽ tiếp tục được chụp và truyền xuống các subtask cấp dưới. Cơ chế này tạo thành cây thực thi có cấu trúc.

## 5. Trạng thái phiên bản: ScopedValue ổn định, StructuredTaskScope vẫn preview

Hai API thường được dùng cùng nhau nhưng có trạng thái phát hành khác nhau:

| Thành phần | Trạng thái trong JDK 26 | Cách sử dụng |
|---|---|---|
| ScopedValue | Ổn định từ JDK 25 (JEP 506) | Dùng trực tiếp, không cần --enable-preview |
| ScopedValue.Carrier | Ổn định từ JDK 25 | Dùng trực tiếp với where, run, call |
| Virtual threads | Ổn định từ JDK 21 (JEP 444) | Dùng trực tiếp với Thread.ofVirtual() hoặc virtual-thread executor |
| StructuredTaskScope | Preview lần thứ sáu trong JDK 26 (JEP 525) | Cần bật preview khi biên dịch và chạy |

StructuredTaskScope đã trải qua nhiều vòng preview và API có thể tiếp tục thay đổi. Khi thử nghiệm trên JDK 26, bật preview cho source và runtime:

~~~shell
javac --release 26 --enable-preview -d out src/DashboardService.java
java --enable-preview -cp out app.Main
~~~

Cờ preview áp dụng cho phần sử dụng StructuredTaskScope. Các đoạn code chỉ dùng ScopedValue và virtual threads không cần cờ này.

Nếu dự án yêu cầu chỉ dùng API ổn định, có thể tiếp tục dùng ScopedValue trong cùng thread hoặc bind lại giá trị trên virtual thread được tạo trực tiếp. Khi cần kế thừa tự động theo cây tác vụ, hãy chờ StructuredTaskScope trở thành API ổn định hoặc chấp nhận rõ ràng việc dùng preview trong phạm vi thử nghiệm.

## 6. ScopedValue và ThreadLocal trong ứng dụng dùng virtual threads

Cả hai API đều cho phép method ở xa truy cập context mà không cần thêm tham số. Tuy nhiên, chúng có mô hình cập nhật và vòng đời khác nhau.

| Tiêu chí | ScopedValue | ThreadLocal |
|---|---|---|
| Cách truyền | Bind giá trị trong dynamic scope | Gán giá trị cho thread |
| Khả năng thay đổi | Binding chỉ đọc trong phạm vi đã thiết lập; có thể rebinding trong scope lồng | Code có quyền truy cập có thể gọi set để thay đổi |
| Vòng đời | Tự khôi phục khi callback kết thúc | Có thể tồn tại tới khi thread kết thúc hoặc gọi remove |
| Kế thừa có cấu trúc | StructuredTaskScope chụp binding và truyền cho subtask | ThreadLocal thường không kế thừa; InheritableThreadLocal kế thừa khi tạo thread |
| Mục đích phù hợp | Truyền context bất biến theo luồng gọi | Dữ liệu mutable gắn với một thread hoặc tích hợp cần ThreadLocal |

Với virtual threads, mỗi tác vụ thường có thread riêng và có thể có số lượng rất lớn. Vì thế, giữ dữ liệu context lâu hơn vòng đời tác vụ bằng ThreadLocal có thể làm tăng nguy cơ giữ tham chiếu ngoài ý muốn. ScopedValue giúp giới hạn thời gian tồn tại của binding theo callback và hỗ trợ kế thừa trong task scope có cấu trúc.

Điều này không có nghĩa ThreadLocal đã lỗi thời hoặc cần thay thế toàn bộ. ThreadLocal vẫn có trường hợp sử dụng riêng, đặc biệt khi thư viện hoặc framework yêu cầu dữ liệu mutable gắn với thread. Khi mục tiêu chỉ là truyền context một chiều như request ID, tenant hoặc thông tin xác thực đã xác định, ScopedValue thường là lựa chọn dễ kiểm soát hơn.

## 7. Dữ liệu được bind nên bất biến hoặc đồng bộ

ScopedValue làm cho **binding** có phạm vi rõ ràng, nhưng không tự biến object được bind thành immutable. Ví dụ, nếu bind một ArrayList, code có quyền truy cập tới list vẫn có thể thay đổi nội dung của nó.

Khi cùng một binding được chia sẻ cho nhiều subtask, hãy dùng object bất biến hoặc bảo đảm mọi truy cập mutable được đồng bộ đúng cách.

~~~java
final class RequestContextHolder {
    record RequestContext(
            String requestId,
            String userId,
            String tenantId
    ) {}

    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();
}
~~~

Record là lựa chọn phù hợp cho context gồm nhiều trường chỉ đọc. Các thành phần bên trong record cũng nên là kiểu bất biến; một record chứa collection mutable vẫn có thể bị thay đổi qua collection đó.

Nếu phải truyền nhiều giá trị ngữ cảnh, gom chúng vào một record rồi bind một ScopedValue. Tài liệu API cũng lưu ý ScopedValue được thiết kế cho số lượng binding tương đối nhỏ; dùng một khóa cho từng trường không cần thiết có thể làm giảm hiệu quả cache tra cứu.

### ScopedValue như một capability

Một đối tượng ScopedValue cũng đóng vai trò như một khóa để truy cập dữ liệu. Code phải có quyền truy cập tới chính đối tượng khóa mới có thể gọi get() để đọc giá trị. Vì thế, thường khai báo khóa là private static final trong lớp hoặc nest cần sử dụng.

Không nên công khai khóa rộng hơn nhu cầu nếu các thành phần không liên quan không cần đọc context. Phạm vi truy cập của khóa là một phần của thiết kế bảo mật.

## 8. Rebinding trong phạm vi lồng nhau

Một ScopedValue đã được bind có thể được bind lại cho một dynamic scope lồng bên trong. Khi scope lồng kết thúc, giá trị cũ tự động được khôi phục.

~~~java
final class RebindingExample {
    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    static void handleRequest() {
        ScopedValue.where(USER, "alice").run(() -> {
            System.out.println(USER.get()); // alice

            ScopedValue.where(USER, "service-account").run(() -> {
                System.out.println(USER.get()); // service-account
            });

            System.out.println(USER.get()); // alice
        });
    }
}
~~~

Rebinding hữu ích khi một phần công việc cần chạy dưới một context khác trong phạm vi giới hạn, ví dụ một bước gọi dịch vụ nội bộ cần danh tính kỹ thuật. Khi callback lồng kết thúc, context của request bên ngoài được khôi phục.

Không nên dùng rebinding để che giấu thay đổi trạng thái nghiệp vụ kéo dài. Nếu giá trị mới cần tồn tại sau callback hoặc cần được ghi nhận vào domain object, hãy cập nhật dữ liệu nghiệp vụ bằng API rõ ràng.

## 9. Những lỗi thiết kế thường gặp

- **Cho rằng mọi virtual thread đều tự kế thừa binding:** binding không tự lan qua mọi cách tạo thread. Kế thừa được hỗ trợ trong trường hợp có cấu trúc với StructuredTaskScope; thread được tạo trực tiếp cần bind lại hoặc nhận dữ liệu tường minh.
- **Mở StructuredTaskScope trước khi bind:** scope chụp binding tại thời điểm mở. Mở scope sau khi bind context để các subtask nhận đúng snapshot.
- **Kết thúc scope trước khi subtask hoàn tất:** phải dùng join và đóng scope đúng cấu trúc. Không để callback kết thúc trong khi subtask còn truy cập context.
- **Bind object mutable rồi chia sẻ cho nhiều subtask:** binding không bảo vệ nội dung object. Dùng dữ liệu bất biến hoặc đồng bộ.
- **Tạo quá nhiều ScopedValue riêng lẻ:** gom dữ liệu liên quan vào record và bind một khóa khi phù hợp.
- **Dùng ScopedValue thay mọi ThreadLocal:** chỉ chọn ScopedValue khi cần truyền context theo phạm vi thực thi; các trường hợp mutable gắn với thread vẫn có thể cần ThreadLocal.
- **Dùng StructuredTaskScope như API ổn định trên JDK 26:** đây vẫn là preview. Bật preview có chủ đích và dự trù việc API thay đổi.

## 10. Checklist khi triển khai

- [ ] Dùng JDK 25 trở lên cho ScopedValue ổn định.
- [ ] Khai báo khóa ScopedValue ở phạm vi truy cập tối thiểu, thường là private static final.
- [ ] Bind bằng ScopedValue.where(...).run(...) hoặc call(...).
- [ ] Dùng get, isBound, orElse hoặc orElseThrow theo hợp đồng của context.
- [ ] Chọn object context bất biến hoặc đồng bộ nếu chia sẻ qua nhiều thread.
- [ ] Không giả định Thread.ofVirtual().start(...) tự kế thừa binding.
- [ ] Nếu dùng StructuredTaskScope, mở scope sau khi bind và gọi join trong phạm vi đó.
- [ ] Trên JDK 26, bật preview chỉ cho StructuredTaskScope và theo dõi các thay đổi JEP 525.
- [ ] Kiểm thử cả trường hợp callback kết thúc bình thường, ném exception và nested rebinding.
- [ ] Kiểm thử nhiều request đồng thời để bảo đảm context của các thread không bị lẫn.

## Tài liệu tham khảo

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506)
- [ScopedValue — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html)
- [ScopedValue.Carrier — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.Carrier.html)
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525)
- [StructuredTaskScope — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Thread — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html)
- [Virtual Threads — Java SE 26 Core Libraries Guide](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html)
- [Thread-Local Variables — Java SE 26 Core Libraries Guide](https://docs.oracle.com/en/java/javase/26/core/thread-local-variables.html)

