# Ràng buộc giá trị trong phạm vi bằng where, run và call

**ScopedValue** cho phép một đoạn chương trình cung cấp dữ liệu cho các phương thức được gọi bên trong nó mà không phải truyền dữ liệu qua từng tham số trung gian. Giá trị chỉ được ràng buộc trong một phạm vi thực thi xác định; khi phạm vi kết thúc, binding được khôi phục về trạng thái trước đó.

Scoped Values từng là preview trong Java 21–24 và được chuẩn hóa từ Java 25 theo JEP 506. Vì vậy, dự án Java hiện đại nên dùng API ổn định trong package **java.lang** với **ScopedValue.where(...).run(...)** hoặc **ScopedValue.where(...).call(...)**. Không cần bật preview trên Java 25 trở lên.

## 1. ScopedValue giải quyết vấn đề gì?

Trong một lời gọi thông thường, dữ liệu được truyền qua tham số:

    handleRequest(requestId, tenant, user, locale);
        -> service(requestId, tenant, user, locale);
            -> repository(requestId, tenant, user, locale);
                -> audit(requestId, tenant, user, locale);

Nếu nhiều tầng chỉ chuyển tiếp thông tin dùng chung như request ID, tenant ID hoặc security context, chữ ký của nhiều phương thức sẽ phình to dù các phương thức trung gian không thực sự xử lý dữ liệu đó.

Một số ứng dụng dùng **ThreadLocal** để giữ request context. Cách này tránh truyền tham số nhưng có vòng đời gắn với thread. Khi thread được tái sử dụng trong thread pool, giá trị có thể tồn tại sau khi request kết thúc nếu mã không gọi remove đúng cách. Mã ở bất kỳ tầng nào có tham chiếu đến ThreadLocal cũng có thể thay đổi giá trị.

ScopedValue phù hợp với dữ liệu được thiết lập ở đầu một tác vụ rồi đọc ở các phương thức được gọi sâu bên trong. Nó tạo ra một binding chỉ đọc theo phạm vi động:

    Caller
      |
      | ScopedValue.where(KEY, value).run(...)
      v
    Method A
      |
      v
    Method B
      |
      v
    Method C -- KEY.get()
      |
      v
    run() kết thúc -> binding được khôi phục

Các phương thức A và B không cần khai báo tham số chỉ để chuyển tiếp context. Phương thức C có thể đọc giá trị nếu nó có quyền truy cập đến đối tượng ScopedValue dùng làm key.

## 2. Tạo key bằng ScopedValue.newInstance()

ScopedValue là một key có kiểu. Tạo key một lần và tái sử dụng nó cho các phạm vi binding:

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static final ScopedValue<String> TENANT_ID =
            ScopedValue.newInstance();

**newInstance()** tạo một ScopedValue ban đầu chưa được bind cho bất kỳ thread nào. Bản thân key không chứa request ID hay tenant ID; giá trị được gắn vào key khi tạo một phạm vi bằng where(...).

ScopedValue là lớp generic:

    ScopedValue<T>

| Thành phần | Ý nghĩa |
|---|---|
| T | Kiểu của giá trị được bind |
| ScopedValue<T> | Key dùng để truy cập binding |
| Carrier | Tập hợp các cặp key/value chuẩn bị cho một lần thực thi |
| where(key, value) | Tạo Carrier chứa binding |
| run(operation) | Chạy operation không trả kết quả trong phạm vi binding |
| call(operation) | Chạy operation có trả kết quả trong phạm vi binding |

ScopedValue nằm trong **java.lang**, nên không cần import riêng. Key thường được khai báo **private static final** trong lớp sở hữu context. Đối tượng key hoạt động như một capability: mã nào có quyền truy cập key mới có thể đọc binding tương ứng.

Không nên tạo một key mới cho mỗi request. Hãy tạo key ở cấp lớp rồi bind các giá trị khác nhau cho từng lần xử lý.

Các ví dụ là những đoạn mã độc lập để minh họa từng cách dùng. Khi ghép các ví dụ về record và collection vào một lớp hoàn chỉnh, bổ sung import tương ứng, chẳng hạn **java.util.List**, **java.util.ArrayList** và **java.util.Locale**.

## 3. Ràng buộc giá trị bằng where(...).run(...)

**where(key, value)** tạo một Carrier với một mapping. Gọi **run(...)** trên Carrier để chạy một Runnable khi mapping đó được bind trong thread hiện tại.

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void handleRequest(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId)
                .run(() -> processRequest());
    }

    static void processRequest() {
        System.out.println("Processing " + REQUEST_ID.get());
        loadData();
    }

    static void loadData() {
        System.out.println("Loading data for " + REQUEST_ID.get());
    }

Khi gọi **handleRequest("req-2026-001")**, hai phương thức processRequest() và loadData() đều đọc được giá trị đó. Chúng không nhận request ID qua tham số vì key REQUEST_ID đã được bind trong phạm vi gọi.

Khi Runnable kết thúc, binding tự động trở về trạng thái trước đó. Nếu trước khi gọi run key chưa được bind thì nó trở về trạng thái unbound. Nếu có binding bên ngoài, binding bên ngoài được khôi phục.

### run phù hợp khi không cần kết quả trả về

Run nhận một Runnable nên dùng khi mục tiêu là thực thi một khối công việc:

    ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
        authorize();
        executeBusinessLogic();
        writeAuditLog();
    });

Giá trị có thể được đọc ở bất kỳ phương thức nào trong chuỗi gọi đồng bộ, miễn là phương thức đó có quyền truy cập key.

## 4. Dùng call(...) khi cần trả về kết quả

Nếu operation cần trả về một giá trị, dùng **Carrier.call(...)**. Phương thức này nhận một ScopedValue.CallableOp và trả lại kết quả của operation:

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static long calculateForRequest(String requestId) throws Exception {
        return ScopedValue.where(REQUEST_ID, requestId)
                .call(() -> calculateTotal());
    }

    static long calculateTotal() throws Exception {
        System.out.println("Request: " + REQUEST_ID.get());
        return queryDatabase();
    }

    static long queryDatabase() throws Exception {
        return 125_000L;
    }

**call(...)** hữu ích khi một phương thức cần thực hiện công việc trong phạm vi binding rồi trả về kết quả cho caller. Exception do operation ném ra được truyền ngược qua call; binding vẫn được khôi phục khi operation kết thúc bằng exception.

| Phương thức | Đầu vào | Kết quả |
|---|---|---|
| Carrier.run(Runnable) | Operation không trả kết quả | void |
| Carrier.call(CallableOp) | Operation trả kết quả, có thể ném exception | Giá trị trả về của operation |

Lưu ý: **run** và **call** là phương thức của **ScopedValue.Carrier**, không phải phương thức instance của ScopedValue. Lời gọi thường bắt đầu bằng factory **ScopedValue.where(...)**, factory này trả về Carrier.

## 5. Bind nhiều giá trị trong cùng một phạm vi

Một request thường có nhiều thông tin context. Có thể nối nhiều lời gọi **where(...)** để tạo Carrier có nhiều mapping:

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<String> TENANT_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<String> USER_ID =
            ScopedValue.newInstance();

    static void handle(String requestId, String tenantId, String userId) {
        ScopedValue.where(REQUEST_ID, requestId)
                .where(TENANT_ID, tenantId)
                .where(USER_ID, userId)
                .run(() -> service());
    }

    static void service() {
        System.out.println("request=" + REQUEST_ID.get());
        System.out.println("tenant=" + TENANT_ID.get());
        System.out.println("user=" + USER_ID.get());
    }

Mỗi lời gọi **where(...)** trả về một Carrier mới. Carrier ban đầu không bị thay đổi; nó là immutable và thread-safe. Vì vậy, có thể lưu Carrier rồi tái sử dụng để chạy nhiều operation với cùng mapping:

    var bindings = ScopedValue.where(REQUEST_ID, "req-42")
            .where(TENANT_ID, "tenant-a");

    bindings.run(() -> firstOperation());
    bindings.run(() -> secondOperation());

Mỗi lần run tạo phạm vi binding cho thread đang thực thi. Carrier có thể được chia sẻ an toàn; giá trị binding vẫn được thiết lập riêng trong từng lần chạy.

### Gom context vào một record

Scoped Values được thiết kế cho số lượng key tương đối nhỏ. Nếu ứng dụng cần truyền nhiều trường liên quan, có thể gom chúng vào một record rồi bind một key:

    record RequestContext(
            String requestId,
            String tenantId,
            String userId,
            Locale locale
    ) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    static void handle(RequestContext context) {
        ScopedValue.where(CONTEXT, context).run(() -> service());
    }

    static void service() {
        RequestContext context = CONTEXT.get();
        audit(context.requestId(), context.userId());
    }

Việc gom nhóm giúp giảm số key cần bind và thể hiện rõ các trường thuộc cùng một context. Record giúp cấu trúc dữ liệu bất biến ở mức tham chiếu field, nhưng mọi object được đặt bên trong vẫn phải có đặc tính an toàn phù hợp nếu được chia sẻ giữa các thread.

## 6. Phạm vi động và nested binding

ScopedValue sử dụng **dynamic scope**: binding có hiệu lực trong quá trình thực thi operation và các lời gọi trực tiếp hoặc gián tiếp từ operation đó.

Một phạm vi lồng nhau có thể bind lại cùng key. Binding bên trong che khuất binding bên ngoài trong thời gian operation bên trong chạy. Khi operation bên trong kết thúc, giá trị bên ngoài được khôi phục.

    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    static void demonstrateRebinding() {
        ScopedValue.where(USER, "alice").run(() -> {
            System.out.println(USER.get()); // alice

            ScopedValue.where(USER, "support-agent").run(() -> {
                System.out.println(USER.get()); // support-agent
            });

            System.out.println(USER.get()); // alice
        });
    }

Thứ tự quan sát:

| Thời điểm | USER.get() |
|---|---|
| Trong phạm vi ngoài | alice |
| Trong phạm vi trong | support-agent |
| Sau khi phạm vi trong kết thúc | alice |
| Sau khi phạm vi ngoài kết thúc | Unbound |

Rebinding không thay đổi binding bên ngoài. Đây là cơ chế hữu ích khi một phạm vi con cần dùng identity, tenant hoặc correlation context khác trong một phần xử lý hẹp.

## 7. Binding được khôi phục khi có exception

Binding không cần được gỡ bằng một lệnh remove thủ công. Khi operation kết thúc bình thường hoặc ném exception, API tự khôi phục trạng thái binding trước đó.

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void runWithFailure() {
        try {
            ScopedValue.where(REQUEST_ID, "req-fail").run(() -> {
                System.out.println(REQUEST_ID.get());
                throw new IllegalStateException("Processing failed");
            });
        } catch (IllegalStateException ex) {
            System.out.println(ex.getMessage());
        }

        System.out.println(REQUEST_ID.isBound()); // false
    }

Điều này giúp tránh lỗi quên dọn context khi một request bị lỗi giữa chừng. Với nested binding, exception thoát khỏi phạm vi trong cũng khôi phục binding ngoài nếu exception được xử lý bên trong phạm vi ngoài.

## 8. Đọc giá trị: get, isBound, orElse và orElseThrow

ScopedValue cung cấp các phương thức đọc binding:

| Phương thức | Hành vi |
|---|---|
| get() | Trả giá trị nếu key đang bound trong thread hiện tại; ném NoSuchElementException nếu unbound |
| isBound() | Cho biết key có binding trong thread hiện tại hay không |
| orElse(other) | Trả giá trị nếu bound, nếu không thì trả other |
| orElseThrow(supplier) | Trả giá trị nếu bound, nếu không thì ném exception do supplier tạo |

Ví dụ:

    static String currentRequestId() {
        return REQUEST_ID.orElse("no-request");
    }

    static String requireRequestId() {
        return REQUEST_ID.orElseThrow(
                () -> new IllegalStateException("Request context is missing"));
    }

Nếu binding là bắt buộc, **get()** hoặc **orElseThrow(...)** giúp phát hiện lỗi sớm. Nếu context là tùy chọn, **orElse(...)** có thể cung cấp giá trị mặc định.

### Phân biệt unbound với binding có giá trị null

API cho phép bind null. Vì vậy, **get() trả null** không có nghĩa là key chưa được bind. Dùng **isBound()** để phân biệt:

    ScopedValue<String> OPTIONAL_NAME = ScopedValue.newInstance();

    ScopedValue.where(OPTIONAL_NAME, null).run(() -> {
        System.out.println(OPTIONAL_NAME.isBound()); // true
        System.out.println(OPTIONAL_NAME.get());     // null
    });

    System.out.println(OPTIONAL_NAME.isBound());     // false

Khi key được bind với null, **orElse("guest")** vẫn trả null vì binding đang tồn tại. Giá trị mặc định chỉ được dùng khi key unbound.

## 9. ScopedValue và ThreadLocal

ScopedValue và ThreadLocal đều có thể truyền context mà không phải thêm tham số vào mọi phương thức trung gian. Tuy nhiên, mô hình sử dụng khác nhau:

| Tiêu chí | ScopedValue | ThreadLocal |
|---|---|---|
| Mục tiêu chính | Truyền dữ liệu một chiều trong phạm vi thực thi | Lưu trạng thái gắn với thread |
| Thiết lập giá trị | Binding qua where(...).run/call(...) | set(...) |
| Thay đổi từ code đọc | Không có set trên ScopedValue | Có thể gọi set nếu có tham chiếu ThreadLocal |
| Kết thúc phạm vi | Binding tự khôi phục khi run/call kết thúc | Phải remove hoặc ghi đè nếu cần dọn |
| Phạm vi lồng nhau | Rebinding tự khôi phục binding trước | Phải tự quản lý giá trị cũ và khôi phục |
| Truyền sang tác vụ con | Có hỗ trợ trong StructuredTaskScope | InheritableThreadLocal có cơ chế riêng, chi phí và vòng đời khác |
| Trường hợp phù hợp | Request ID, principal, tenant, tracing context chỉ đọc | Cache hoặc trạng thái mutable thực sự gắn với thread |

ScopedValue phù hợp khi caller thiết lập giá trị, các callee chỉ đọc và binding cần tự kết thúc cùng operation. ThreadLocal vẫn có thể phù hợp cho trạng thái mutable gắn với thread, chẳng hạn một số cache nội bộ hoặc tài nguyên đặc thù.

Không nên chuyển mọi ThreadLocal sang ScopedValue một cách máy móc. Nếu dữ liệu cần được thay đổi từ nhiều tầng gọi, hoặc cần sống lâu hơn một phạm vi operation, hãy đánh giá lại mô hình dữ liệu trước khi chuyển đổi.

## 10. Binding và việc tạo thread

Một binding ScopedValue thuộc về **thread hiện tại**. Nó được nhìn thấy bởi các phương thức chạy trên cùng thread trong thời gian binding còn hiệu lực.

ScopedValue không tự động truyền binding sang mọi thread mới:

- Tạo một Thread mới không tự động kế thừa binding.
- Tạo virtual thread trực tiếp bằng Thread API cũng không tự động kế thừa binding.
- Gửi tác vụ vào Executor hoặc thread pool không tự động truyền binding của caller sang worker thread.

Điểm này khác với kỳ vọng có thể có từ InheritableThreadLocal. Khi di chuyển mã, hãy kiểm tra mọi nơi ứng dụng tạo thread, submit task hoặc chuyển công việc qua executor. Nếu cần dữ liệu ở thread khác, truyền rõ ràng qua tham số hoặc dùng cơ chế concurrency có hỗ trợ propagation phù hợp.

### StructuredTaskScope và giới hạn preview

ScopedValue hỗ trợ kế thừa binding sang các subtask được fork trong **StructuredTaskScope**. Binding được chụp khi scope được mở; các subtask trong scope có thể đọc binding đó. Subtask phải kết thúc trong vòng đời của scope để binding của parent không bị khôi phục quá sớm.

Tuy nhiên, tại JDK 27, **StructuredTaskScope vẫn là preview API**. ScopedValue đã ổn định từ Java 25, nhưng điều đó không làm StructuredTaskScope trở thành API ổn định. Nếu dự án không chấp nhận preview, không đưa StructuredTaskScope vào mã sản phẩm chỉ để truyền context. Hãy dùng API concurrency ổn định phù hợp hoặc truyền dữ liệu tường minh.

Khi dự án chủ động dùng preview StructuredTaskScope, cần kiểm tra JEP và tài liệu đúng JDK mục tiêu vì API này còn có thể thay đổi. Không sao chép nguyên ví dụ preview từ Java 23 hoặc Java 24 sang một JDK khác mà không kiểm tra lại.

## 11. Giá trị được bind có thật sự bất biến không?

ScopedValue làm cho **binding** không thể bị thay đổi từ callee. API không cung cấp phương thức set để thay giá trị đang bind. Tuy nhiên, điều đó không tự động làm object được bind trở thành immutable.

Ví dụ, nếu bind một ArrayList, phương thức đọc vẫn có thể thêm hoặc xóa phần tử nếu nó nhận được tham chiếu:

    ScopedValue<List<String>> ITEMS = ScopedValue.newInstance();

    List<String> values = new ArrayList<>();
    ScopedValue.where(ITEMS, values).run(() -> {
        ITEMS.get().add("changed");
    });

Binding vẫn giữ cùng tham chiếu List, nhưng nội dung List đã thay đổi. Vì vậy, khi dữ liệu được chia sẻ qua nhiều thread, hãy dùng object immutable hoặc đồng bộ hóa mọi truy cập mutable phù hợp.

Với request context, nên dùng record chứa các trường immutable như String, enum, ID hoặc immutable value object. Không nên đưa mutable request state vào ScopedValue với kỳ vọng API sẽ tự bảo vệ object bên trong.

## 12. Lưu ý hiệu năng và cách sử dụng

ScopedValue được thiết kế để dùng với số lượng key tương đối nhỏ. Runtime tối ưu việc tra cứu binding và khôi phục phạm vi, nhưng không nên xem nó như một cache tùy ý hoặc tạo hàng nghìn key khác nhau theo từng request.

Nếu có nhiều giá trị context liên quan, gom chúng vào một record rồi bind một key. Đừng tạo key mới cho mỗi lần xử lý. Cũng không nên tự đặt các system property nội bộ để tinh chỉnh cache nếu chưa có số liệu đo và tài liệu của đúng JDK mục tiêu.

ScopedValue đặc biệt phù hợp với:

- Request ID và correlation ID trong logging/tracing.
- Security principal hoặc identity chỉ đọc trong một request.
- Tenant ID, locale hoặc thông tin môi trường xử lý.
- Context cấu hình bất biến được chia sẻ trong một cây lời gọi.

Nó không phù hợp khi:

- Giá trị cần được cập nhật liên tục từ các phương thức được gọi.
- Dữ liệu cần sống lâu hơn operation đang bind.
- Cần truyền tự động sang arbitrary thread hoặc executor.
- Dữ liệu có thể mutable và được nhiều thread truy cập mà không có đồng bộ.

## 13. Lịch sử phiên bản và khả năng tương thích

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| Java 20 | JEP 429 | Incubator trong module jdk.incubator.concurrent |
| Java 21 | JEP 446 | Preview lần đầu |
| Java 22 | JEP 464 | Preview lần hai |
| Java 23 | JEP 481 | Preview lần ba |
| Java 24 | JEP 487 | Preview lần bốn |
| Java 25 | JEP 506 | API chính thức, không còn preview |
| Java 26–27 | JEP 506 | Tiếp tục là API ổn định trong java.lang |

Các ví dụ trong bài dùng API cuối cùng từ Java 25 trở lên. Mã mới không nên dùng package incubator **jdk.incubator.concurrent**, các phương thức preview cũ như runWhere/callWhere hoặc cấu hình **--enable-preview** chỉ để sử dụng ScopedValue.

Với ứng dụng cần chạy trên Java 23 hoặc 24, ScopedValue vẫn là preview trong các phiên bản đó. Cần cân nhắc nâng JDK hoặc dùng ThreadLocal/parameter passing theo yêu cầu tương thích, thay vì đưa preview API vào thư viện dùng lâu dài.

## 14. Quy trình áp dụng trong ứng dụng

1. Xác định context thực sự cần truyền qua nhiều tầng gọi, chẳng hạn request ID hoặc tenant ID.
2. Tạo một ScopedValue key ở cấp lớp, thường là private static final.
3. Tại ranh giới bắt đầu tác vụ, dùng **ScopedValue.where(key, value).run(...)** hoặc **call(...)**.
4. Trong các phương thức cần context, đọc bằng **get()** hoặc phương thức kiểm tra unbound phù hợp.
5. Dùng nested binding khi một phạm vi con cần giá trị khác, rồi để API tự khôi phục binding ngoài.
6. Kiểm tra đường đi qua thread/executor. Không giả định binding tự truyền sang thread mới.
7. Nếu chia sẻ object qua nhiều thread, dùng dữ liệu immutable hoặc đồng bộ hóa đúng cách.
8. Chỉ chuyển đổi ThreadLocal khi dữ liệu là context một chiều, có vòng đời gắn với operation.

## 15. Tài liệu tham khảo

1. [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — tính năng được chuẩn hóa trong Java 25.
2. [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — trạng thái preview ở Java 24.
3. [JEP 481: Scoped Values (Third Preview)](https://openjdk.org/jeps/481) — trạng thái preview ở Java 23.
4. [JEP 464: Scoped Values (Second Preview)](https://openjdk.org/jeps/464) — trạng thái preview ở Java 22.
5. [JEP 446: Scoped Values (Preview)](https://openjdk.org/jeps/446) — preview đầu tiên ở Java 21.
6. [JEP 429: Scoped Values (Incubator)](https://openjdk.org/jeps/429) — giai đoạn incubator ban đầu ở Java 20.
7. [Oracle Java SE 27 — ScopedValue API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — binding, get, rebinding, per-thread semantics và StructuredTaskScope integration.
8. [Oracle Java SE 27 — ScopedValue.Carrier API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — where, run, call và mapping bất biến.
9. [Oracle Java SE 27 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — trạng thái preview và kế thừa scoped-value bindings sang subtasks.
10. [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — Scoped Values trở thành tính năng ổn định trong JDK 25.
