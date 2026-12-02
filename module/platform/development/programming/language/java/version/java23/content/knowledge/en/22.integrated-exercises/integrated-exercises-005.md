# Truyền ngữ cảnh bằng ScopedValue trên JDK 25 trở lên

Trong ứng dụng xử lý request, nhiều tầng gọi cần biết thông tin của request hiện tại như request ID, tenant, người dùng hoặc correlation ID. Truyền các giá trị này qua mọi tham số có thể làm chữ ký của nhiều method phình to, dù phần lớn method trung gian không trực tiếp sử dụng chúng. Một số ứng dụng dùng ThreadLocal để truyền ngầm ngữ cảnh theo thread, nhưng cách đó yêu cầu tự quản lý thời điểm đặt, khôi phục và xóa giá trị.

ScopedValue cung cấp cách truyền dữ liệu một chiều qua dynamic call scope. Caller bind một giá trị trong thời gian thực thi một Runnable hoặc CallableOp; các method được gọi trực tiếp hoặc gián tiếp có thể đọc giá trị đó. Khi operation kết thúc bình thường hoặc ném exception, binding tự động trở về trạng thái trước đó.

**Phiên bản tối thiểu:** ScopedValue là API final từ **Java 25** theo JEP 506. Ví dụ trong bài chạy trên JDK 25 trở lên, bao gồm JDK 27. Không cần --enable-preview hoặc --add-modules. Trên JDK 27 API specification, ScopedValue và ScopedValue.Carrier đều ghi Since: 25.

## 1. Mục tiêu bài thực hành

Xây dựng một chương trình mô phỏng xử lý request với các yêu cầu:

1. Tạo một ScopedValue chứa RequestContext bất biến.
2. Bind request context ở điểm vào request.
3. Đọc context từ controller, service và repository mà không truyền context qua tham số.
4. Bind lại cùng ScopedValue trong một scope lồng nhau và xác nhận giá trị ngoài được khôi phục.
5. Ném exception trong scope lồng nhau và xác nhận binding vẫn được khôi phục.
6. Ném exception ở scope ngoài và xác nhận binding được tháo khi operation kết thúc.
7. So sánh với ThreadLocal, trong đó code phải tự khôi phục giá trị trước đó hoặc gọi remove() trong finally.

Sau bài tập, bạn cần giải thích được khi nào ScopedValue phù hợp hơn ThreadLocal và khi nào ThreadLocal vẫn là lựa chọn đúng.

## 2. Chuẩn bị JDK và project

Kiểm tra compiler và runtime:

    java -version
    javac -version

Cần JDK 25 trở lên. Nếu máy có JDK 27, có thể dùng JDK 27 để biên dịch nhưng đặt release target là 25 để xác nhận chương trình chỉ phụ thuộc API đã có từ Java 25:

    javac --release 25 -d out src/ScopedValueRequestDemo.java
    java -cp out ScopedValueRequestDemo

Nếu dùng JDK 25, hai lệnh trên cũng chạy được. Không thêm --enable-preview vì ScopedValue đã final. Không cần --add-modules vì java.lang.ScopedValue thuộc module java.base.

Tạo cấu trúc thư mục:

    scoped-value-exercise/
    ├── src/
    │   └── ScopedValueRequestDemo.java
    └── out/

## 3. Tạo key và kiểu ngữ cảnh bất biến

ScopedValue là một key có kiểu. Khai báo key thường ở field static final để những method được phép truy cập cùng dùng một key. Ví dụ dùng record để chứa request ID và user ID:

    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();

    private record RequestContext(String requestId, String userId) {
        RequestContext {
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(userId);
        }
    }

Record là lựa chọn phù hợp vì các component của record là final và record này không cung cấp thao tác thay đổi component sau khi tạo. ScopedValue không tự làm object được bind trở nên immutable: nếu bind một object mutable, code vẫn có thể sửa trạng thái bên trong object đó. Khi ngữ cảnh được chia sẻ qua nhiều method hoặc thread, ưu tiên giá trị bất biến hoặc đồng bộ mọi truy cập mutable một cách rõ ràng.

Giữ key ở phạm vi private nếu chỉ một class hoặc một nhóm class được phép đọc ngữ cảnh. Tài liệu API xem ScopedValue như một capability/key: code chỉ đọc được giá trị nếu có quyền truy cập tới chính đối tượng ScopedValue và binding đang tồn tại.

## 4. Bind ngữ cảnh tại điểm vào request

ScopedValue.where(key, value) tạo một Carrier chứa ánh xạ key-value. Gọi run() khi operation không cần trả kết quả; gọi call() khi operation cần trả kết quả.

    RequestContext context = new RequestContext("req-100", "alice");

    ScopedValue.where(REQUEST, context).run(() -> {
        handleRequest();
    });

Trong thời gian lambda chạy, REQUEST.get() trả về context đã bind. Khi lambda kết thúc, binding trở về trạng thái trước khi gọi run(). Nếu trước đó key chưa được bind, nó trở lại trạng thái unbound.

Carrier cũng có thể gom nhiều binding:

    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    ScopedValue.where(REQUEST, context)
            .where(TENANT, "tenant-a")
            .run(() -> handleRequest());

Carrier là immutable và thread-safe; mỗi lần gọi where() trả về Carrier mới, không sửa Carrier trước đó. Trong bài thực hành, chỉ cần một RequestContext record để gom các trường liên quan vào một binding.

## 5. Truy cập ngữ cảnh qua nhiều tầng gọi

Method trung gian không cần khai báo thêm tham số RequestContext. Chúng đọc context từ key khi thực sự cần:

    private static String controller() {
        RequestContext context = REQUEST.get();
        System.out.println("controller sees request="
                + context.requestId() + ", user=" + context.userId());
        return service();
    }

    private static String service() {
        return repository();
    }

    private static String repository() {
        return "ok:" + REQUEST.get().userId();
    }

Method service() không cần biết REQUEST được bind ở đâu. Nó có thể gọi repository(), và repository() đọc cùng binding trong dynamic scope hiện tại. Cách này hữu ích khi nhiều tầng gọi cần cùng một context nhưng không muốn thêm tham số xuyên suốt toàn bộ call chain.

get() ném NoSuchElementException nếu key chưa được bind trong thread hiện tại. Nếu giá trị có thể không tồn tại hợp lệ, kiểm tra isBound() hoặc dùng orElse(defaultValue) trước khi đọc. Không gọi get() ở một đường chạy mà binding chưa được bảo đảm.

## 6. Chương trình hoàn chỉnh

Tạo file src/ScopedValueRequestDemo.java với nội dung sau:

    import java.lang.ScopedValue;
    import java.util.Objects;

    public class ScopedValueRequestDemo {

        private static final ScopedValue<RequestContext> REQUEST =
                ScopedValue.newInstance();

        private static final ThreadLocal<RequestContext> LEGACY_REQUEST =
                new ThreadLocal<>();

        private record RequestContext(String requestId, String userId) {
            RequestContext {
                Objects.requireNonNull(requestId);
                Objects.requireNonNull(userId);
            }
        }

        public static void main(String[] args) throws Throwable {
            System.out.println("bound before = " + REQUEST.isBound());

            RequestContext request =
                    new RequestContext("req-100", "alice");

            String response = ScopedValue.where(REQUEST, request)
                    .call(ScopedValueRequestDemo::controller);

            System.out.println("response = " + response);
            System.out.println("bound after = " + REQUEST.isBound());

            nestedBindingDemo();
            exceptionExitDemo();
            threadLocalComparison();

            System.out.println("ALL CHECKS PASSED");
        }

        private static String controller() {
            RequestContext context = REQUEST.get();
            System.out.println("controller sees request="
                    + context.requestId() + ", user=" + context.userId());
            return service();
        }

        private static String service() {
            return repository();
        }

        private static String repository() {
            return "ok:" + REQUEST.get().userId();
        }

        private static void nestedBindingDemo() {
            RequestContext outer =
                    new RequestContext("req-outer", "alice");

            ScopedValue.where(REQUEST, outer).run(() -> {
                String outerId = REQUEST.get().requestId();
                System.out.println("outer before = " + outerId);

                try {
                    RequestContext inner =
                            new RequestContext("req-inner", "service-user");

                    ScopedValue.where(REQUEST, inner).run(() -> {
                        System.out.println("inner = "
                                + REQUEST.get().requestId());
                        throw new IllegalStateException(
                                "simulated inner failure");
                    });

                    throw new AssertionError(
                            "Expected the nested operation to fail");
                } catch (IllegalStateException expected) {
                    System.out.println("caught nested = "
                            + expected.getMessage());
                }

                String restoredId = REQUEST.get().requestId();
                System.out.println("outer after = " + restoredId);
                check(outerId.equals(restoredId),
                        "Nested binding did not restore outer value");
            });

            check(!REQUEST.isBound(),
                    "Outer binding was not removed after run()");
            System.out.println("bound after nested = " + REQUEST.isBound());
        }

        private static void exceptionExitDemo() {
            try {
                ScopedValue.where(
                        REQUEST,
                        new RequestContext("req-failure", "bob"))
                        .run(() -> {
                            System.out.println("failure scope = "
                                    + REQUEST.get().requestId());
                            throw new IllegalStateException(
                                    "simulated request failure");
                        });

                throw new AssertionError(
                        "Expected the request operation to fail");
            } catch (IllegalStateException expected) {
                System.out.println("caught outer = " + expected.getMessage());
            }

            check(!REQUEST.isBound(),
                    "Binding remained after exceptional exit");
            System.out.println("bound after exception = " + REQUEST.isBound());
        }

        private static void threadLocalComparison() {
            RequestContext outer =
                    new RequestContext("req-legacy", "alice");
            RequestContext inner =
                    new RequestContext("req-inner-legacy", "service-user");

            withThreadLocal(outer, () -> {
                System.out.println("ThreadLocal outer = "
                        + LEGACY_REQUEST.get().requestId());

                withThreadLocal(inner, () ->
                        System.out.println("ThreadLocal inner = "
                                + LEGACY_REQUEST.get().requestId()));

                System.out.println("ThreadLocal outer after nested = "
                        + LEGACY_REQUEST.get().requestId());
            });

            check(LEGACY_REQUEST.get() == null,
                    "ThreadLocal value was not removed");
            System.out.println("ThreadLocal cleared = "
                    + (LEGACY_REQUEST.get() == null));
        }

        private static void withThreadLocal(
                RequestContext context, Runnable operation) {
            RequestContext previous = LEGACY_REQUEST.get();
            LEGACY_REQUEST.set(context);
            try {
                operation.run();
            } finally {
                if (previous == null) {
                    LEGACY_REQUEST.remove();
                } else {
                    LEGACY_REQUEST.set(previous);
                }
            }
        }

        private static void check(boolean condition, String message) {
            if (!condition) {
                throw new AssertionError(message);
            }
        }
    }

Chương trình dùng call() để lấy response từ controller. Phần nestedBindingDemo() bind lại cùng key bằng request ID khác; sau khi operation bên trong ném exception, binding bên ngoài phải được khôi phục. Phần exceptionExitDemo() kiểm tra trường hợp scope ngoài cùng kết thúc bằng exception. Phần threadLocalComparison() thể hiện việc phải tự lưu giá trị cũ và khôi phục hoặc remove() trong finally.

## 7. Biên dịch và chạy

Từ thư mục scoped-value-exercise, chạy:

    javac --release 25 -d out src/ScopedValueRequestDemo.java
    java -cp out ScopedValueRequestDemo

Nếu dùng JDK 25 làm compiler, lệnh javac --release 25 vẫn hợp lệ. Nếu dùng JDK 27, lệnh này giúp compiler chỉ cho phép API thuộc Java 25 và thấp hơn. Runtime cần là JDK 25 trở lên.

Không thêm các cờ sau:

- Không dùng --enable-preview vì ScopedValue đã final trong Java 25.
- Không dùng --add-modules vì ScopedValue thuộc java.base.
- Không cần dependency bên ngoài hoặc module-info.java cho ví dụ classpath này.

## 8. Kết quả mong đợi

Chạy chương trình sẽ in kết quả tương tự:

    bound before = false
    controller sees request=req-100, user=alice
    response = ok:alice
    bound after = false
    outer before = req-outer
    inner = req-inner
    caught nested = simulated inner failure
    outer after = req-outer
    bound after nested = false
    failure scope = req-failure
    caught outer = simulated request failure
    bound after exception = false
    ThreadLocal outer = req-legacy
    ThreadLocal inner = req-inner-legacy
    ThreadLocal outer after nested = req-legacy
    ThreadLocal cleared = true
    ALL CHECKS PASSED

Các dòng bound before/after chứng minh binding chỉ tồn tại trong phạm vi operation. Hai dòng outer before và outer after chứng minh rebinding trong scope lồng nhau không làm mất giá trị của scope cha. Dòng bound after exception chứng minh binding được tháo ngay cả khi operation ném exception.

## 9. Hiểu rõ nested binding và exception exit

ScopedValue.where(REQUEST, inner).run(...) tạo dynamic scope mới. Trong scope này, REQUEST.get() trả về inner. Khi run() kết thúc, giá trị trước đó được khôi phục:

    outer binding
        └── inner binding
            └── operation kết thúc
        outer binding được khôi phục
    outer operation kết thúc
    key trở về unbound

Việc khôi phục xảy ra cả khi operation kết thúc bình thường hoặc ném exception. Caller vẫn nhận exception theo quy tắc Java; ScopedValue không nuốt exception và không tự biến lỗi thành kết quả thành công. Cơ chế khôi phục binding được quản lý bởi API nên caller không phải viết finally chỉ để xóa ScopedValue.

run() phù hợp khi không cần kết quả. call() phù hợp khi cần trả về giá trị và có thể truyền exception từ operation ra caller. Carrier có thể gom nhiều binding bằng chuỗi where(), sau đó gọi run() hoặc call() một lần.

## 10. ScopedValue và ThreadLocal khác nhau thế nào?

| Tiêu chí | ScopedValue | ThreadLocal |
| --- | --- | --- |
| Mục tiêu phù hợp | Truyền dữ liệu một chiều trong dynamic scope | Lưu trạng thái gắn với thread |
| Thay đổi binding | Caller bind; callee không thể ghi đè binding hiện tại trực tiếp, nhưng có thể tạo scope lồng nhau | Code có quyền truy cập có thể gọi set() bất kỳ lúc nào |
| Lifetime | Bị giới hạn bởi run()/call(); tự khôi phục khi kết thúc | Có thể tồn tại cho tới khi thread kết thúc hoặc code gọi remove() |
| Nested context | Binding mới tự động che binding cũ rồi khôi phục | Phải tự lưu giá trị cũ, set giá trị mới và khôi phục trong finally |
| Cleanup | API tự khôi phục binding | Ứng dụng tự quản lý set/remove |
| Giá trị | Nên dùng object immutable hoặc đồng bộ nếu có chia sẻ | Có thể giữ mutable per-thread state |
| Phạm vi thread | Binding thuộc thread hiện tại; chia sẻ sang thread khác chỉ trong cơ chế structured inheritance được API hỗ trợ | Mỗi thread có giá trị riêng; InheritableThreadLocal có quy tắc kế thừa riêng |

Tài liệu API khuyến nghị ScopedValue cho trường hợp truyền dữ liệu một chiều mà không muốn thêm method parameter. ThreadLocal cho phép code ở tầng sâu thay giá trị và có lifetime không bị giới hạn theo call scope; nếu dùng trong thread pool mà quên remove(), request sau có thể nhìn thấy dữ liệu của request trước.

### Khi nên dùng ScopedValue

- Truyền request ID, user context, tenant ID hoặc tracing metadata xuyên qua nhiều tầng gọi.
- Giá trị được thiết lập tại điểm vào và chỉ cần đọc trong quá trình xử lý.
- Muốn binding tự khôi phục khi gọi lồng nhau hoặc khi exception thoát khỏi scope.
- Muốn biểu đạt rõ ràng rằng context có lifetime hữu hạn, gắn với một operation.

### Khi ThreadLocal vẫn phù hợp

- API hoặc thư viện hiện hữu yêu cầu ThreadLocal và chưa có cơ chế tích hợp khác.
- Trạng thái thực sự thuộc về từng thread và cần được cập nhật nhiều lần trong suốt thời gian thread hoạt động.
- Một thuật toán cần mutable scratch state riêng cho từng thread, có lifecycle và cleanup được quản lý rõ ràng.
- Ứng dụng cần tương thích với JDK trước Java 25 nên chưa thể dùng ScopedValue final.

Nếu dùng ThreadLocal trên thread pool, luôn xác định điểm cleanup và đặt remove() trong finally khi giá trị không cần tồn tại sau task. Với virtual threads, tránh dùng ThreadLocal để cache object đắt tiền nhằm tái sử dụng giữa các task: mỗi task thường có virtual thread riêng nên cách cache đó có thể tạo rất nhiều object. Đối với context một chiều, ScopedValue là lựa chọn nên xem xét.

## 11. Ranh giới thread và Structured Concurrency

ScopedValue binding là per-thread. Không giả định một thread bất kỳ được tạo bằng new Thread(), hoặc một task gửi vào executor bất kỳ, sẽ tự động nhận binding của thread gọi. JDK 27 API mô tả việc kế thừa binding trong cấu trúc có giới hạn, cụ thể là các thread được tạo bởi StructuredTaskScope.

StructuredTaskScope vẫn là preview trên JDK 27. Vì bài này yêu cầu API final từ Java 25 trở lên, chương trình mẫu chỉ dùng call stack đồng bộ và không dựa vào StructuredTaskScope. Nếu ứng dụng cần truyền context qua tác vụ song song, hãy chọn cơ chế truyền context được API concurrency hỗ trợ và xác nhận trạng thái preview/final của chính API đó trên JDK mục tiêu. Không tự sao chép context sang thread tùy ý rồi xem đó là kế thừa tự động.

Giá trị được chia sẻ giữa nhiều thread nên immutable; nếu mutable, mọi truy cập phải được đồng bộ phù hợp. ScopedValue bảo vệ lifetime của binding, không tự bảo vệ object được bind khỏi data race.

## 12. Bài tập mở rộng

1. Thêm một ScopedValue thứ hai cho tenant ID. Bind cả REQUEST và TENANT bằng một Carrier chain, sau đó đọc cả hai trong repository.
2. Dùng call() trả về một record Response thay cho String. Xác nhận context vẫn được khôi phục sau khi call() trả kết quả.
3. Tạo một scope lồng nhau chỉ thay user ID nhưng giữ request ID. Dùng RequestContext mới và kiểm tra giá trị ngoài được khôi phục sau nested scope.
4. Thử gọi REQUEST.get() sau khi mọi scope đã kết thúc; quan sát NoSuchElementException. Sau đó thay bằng isBound() hoặc orElse() để xử lý trạng thái unbound.
5. Cho controller ném exception và xác nhận caller bắt được exception gốc, còn REQUEST.isBound() trở về false.
6. Viết lại ví dụ bằng ThreadLocal, bỏ phần lưu/khôi phục giá trị cũ trong finally, rồi quan sát nested binding không khôi phục đúng. Khôi phục cleanup và chạy lại để so sánh.
7. Nếu dự án còn hỗ trợ Java 21 hoặc 23, xác định cách giữ một implementation tương thích baseline cũ và một implementation ScopedValue cho Java 25+; không để type ScopedValue xuất hiện trong public API nếu runtime thấp hơn không có class đó.

## 13. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi get() khi key chưa bind | NoSuchElementException | Dùng isBound(), orElse() hoặc bảo đảm điểm vào đã bind |
| Nghĩ ScopedValue tự làm object bất biến | Object mutable vẫn có thể bị sửa | Bind record/immutable object hoặc đồng bộ truy cập |
| Coi binding là global cho mọi thread | Thread khác không tự động nhìn thấy binding | Chỉ dựa vào cơ chế inheritance được API hỗ trợ |
| Quên cleanup ThreadLocal | Dữ liệu request cũ có thể rò sang task sau trên thread pool | remove() trong finally hoặc khôi phục giá trị cũ nếu nested |
| Dùng ScopedValue cho trạng thái cần cập nhật liên tục | Không phù hợp với mô hình truyền một chiều | Dùng tham số, object state có đồng bộ hoặc ThreadLocal khi thực sự per-thread |
| Bật --enable-preview trên JDK 25+ cho ScopedValue | Cấu hình thừa và che khuất preview khác | Dùng API final; chỉ bật preview cho tính năng preview thực sự |
| Giả định StructuredTaskScope đã final | Code vẫn phụ thuộc preview API trên JDK 27 | Kiểm tra preview list; tách phần concurrency khỏi bài ScopedValue final |

## 14. Tiêu chí hoàn thành

- [ ] Chương trình biên dịch bằng JDK 25+ với --release 25.
- [ ] Không cần --enable-preview hoặc --add-modules.
- [ ] Controller/service/repository đọc cùng request context mà không truyền context qua tham số.
- [ ] Scope lồng nhau đọc giá trị mới bên trong và khôi phục giá trị ngoài sau khi kết thúc.
- [ ] Exception trong nested scope không làm mất binding của scope cha.
- [ ] Exception trong outer scope làm key trở về unbound.
- [ ] ThreadLocal comparison có finally và khôi phục/remove đúng cách.
- [ ] Giải thích được ThreadLocal vẫn phù hợp cho mutable per-thread state và tích hợp API cũ.
- [ ] Không giả định binding tự động truyền sang thread hoặc executor bất kỳ.

## Tài liệu tham khảo

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506): Scoped Values trở thành API final trong Java 25.
- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): binding theo thread, nested rebinding, exception exit, get/isBound/orElse và so sánh với ThreadLocal.
- [ScopedValue.Carrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html): Carrier immutable, where(), run() và call().
- [Scoped Values — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/scoped-values.html): hướng dẫn truyền dữ liệu qua dynamic call scope.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): trạng thái preview và quy tắc kế thừa scoped-value binding trong structured task scope.
- [ThreadLocal — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ThreadLocal.html): ngữ nghĩa giá trị gắn với thread, set(), get() và remove().
