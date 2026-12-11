# Đồng bộ fixture dùng chung và nhận diện shared mutable state

Khi test chạy song song, nhiều test có thể cùng đọc hoặc thay đổi một fixture, object trong bộ nhớ, cấu hình toàn cục hoặc tài nguyên bên ngoài. Nếu một test cập nhật dữ liệu trong lúc test khác đang đọc, kết quả có thể phụ thuộc vào lịch chạy của thread, thứ tự test hoặc tốc độ của môi trường. Những lỗi này thường khó tái hiện vì chạy tuần tự thì pass nhưng bật parallel execution lại fail.

Shared fixture không tự động là vấn đề. Một fixture bất biến hoặc chỉ đọc có thể được nhiều test dùng chung an toàn. Rủi ro xuất hiện khi trạng thái có thể thay đổi được chia sẻ mà không có quy tắc đồng bộ, quyền sở hữu và vòng đời rõ ràng. Nhóm cần nhận diện shared mutable state trước, rồi chọn cách cô lập, đồng bộ hoặc thay thế bằng dữ liệu bất biến.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, đồng bộ fixture dùng chung giúp test suite chạy song song ổn định, tránh data race, giảm phụ thuộc thứ tự và giữ kết quả có thể tái lập. Bài học này phân biệt an toàn bộ nhớ với cô lập dữ liệu, hướng dẫn lựa chọn synchronization primitive và trình bày cách quản lý fixture từ khởi tạo tới teardown.

## 1. Shared fixture và shared mutable state là gì?

Fixture là dữ liệu hoặc tài nguyên được chuẩn bị để test sử dụng, ví dụ object cấu hình, client API, database, container, account, thư mục hoặc dữ liệu seed.

Shared fixture là fixture được nhiều test hoặc worker sử dụng chung. Nó có thể nằm trong bộ nhớ một JVM, được chia sẻ qua process, hoặc nằm trong hệ thống ngoài như database và message broker.

Mutable state là trạng thái có thể thay đổi sau khi được tạo. Ví dụ:

- Một List được nhiều test cùng thêm hoặc xóa phần tử.
- Một Map lưu kết quả tạm và được cập nhật trong lúc test khác đọc.
- Một singleton giữ tenant hiện tại hoặc token hiện tại.
- Một static counter được nhiều test tăng.
- Một database schema dùng chung và mỗi test ghi vào cùng bảng.
- Một thư mục chung mà test cùng tạo, đổi tên hoặc xóa file.
- Một cache hoặc message queue dùng chung có dữ liệu thay đổi liên tục.

Shared mutable state xuất hiện khi nhiều execution có thể quan sát hoặc thay đổi cùng một trạng thái có thể biến đổi. Vấn đề không chỉ là hai thread ghi cùng lúc. Một test ghi và một test đọc đồng thời cũng có thể tạo kết quả không nhất quán.

## 2. Phân loại fixture trước khi chọn cách đồng bộ

Không phải fixture nào cũng cần lock. Hãy phân loại theo khả năng thay đổi và phạm vi chia sẻ.

| Loại fixture | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Bất biến | DTO cấu hình đã hoàn tất, danh sách hằng số | Chia sẻ trực tiếp sau khi safe publication |
| Chỉ đọc sau setup | Dataset seed đã nạp và không cập nhật | Chia sẻ nếu không còn reference mutable bị lộ |
| Mutable riêng từng test | Request builder, test data object | Tạo mới theo test |
| Mutable dùng chung trong JVM | Cache, counter, registry | Dùng primitive đồng bộ hoặc thay bằng immutable snapshot |
| Tài nguyên ngoài process | Database, file, queue, account | Namespace riêng hoặc lock ở đúng hệ thống |
| Tài nguyên độc quyền | Port, tenant sandbox, thiết bị | Lease/lock có timeout hoặc cấp riêng cho worker |

Quy tắc ưu tiên là giảm chia sẻ mutable state. Tạo object riêng theo test thường đơn giản hơn việc duy trì một lock phức tạp. Chia sẻ fixture bất biến giúp tiết kiệm chi phí mà không tạo cạnh tranh ghi.

## 3. Nhận diện state bị chia sẻ

Một cuộc rà soát cần tìm cả nơi khai báo state lẫn nơi state được sử dụng.

Các dấu hiệu nên kiểm tra:

- Static field hoặc singleton có setter, collection hoặc cache.
- Field mutable được tạo ở cấp test class nhưng test method chạy song song.
- Fixture scope rộng như suite, session hoặc run nhưng trả về object mutable.
- Default header, current tenant hoặc current user được lưu trên client dùng chung.
- System properties, locale, timezone hoặc environment được thay đổi trong test.
- Một file, schema, queue, bucket hoặc account được nhiều worker cùng dùng.
- Setup và teardown cùng sửa registry hoặc danh sách resource toàn cục.
- Test dựa vào việc test khác chạy trước để tạo dữ liệu.

Tìm kiếm từ khóa như static, singleton, shared, cache, registry, currentUser, reset, clear, setProperty và các fixture scope rộng có thể giúp lập danh sách điểm cần xem xét. Tuy nhiên, tên biến không đủ chứng minh có race condition; cần theo dõi nơi đọc, nơi ghi và vòng đời object.

## 4. Phân biệt visibility, atomicity và isolation

Ba khái niệm này thường bị nhầm:

- **Visibility:** một thread có nhìn thấy thay đổi do thread khác thực hiện hay không.
- **Atomicity:** một thao tác có hoàn tất như một đơn vị không thể bị quan sát ở trạng thái giữa chừng hay không.
- **Isolation:** một test có bị ảnh hưởng bởi thay đổi của test khác hay không.

Ví dụ, một biến boolean có thể được ghi atomically ở mức phần cứng nhưng thread khác không nhất thiết nhìn thấy giá trị mới nếu không có cơ chế visibility phù hợp. Một ConcurrentHashMap bảo vệ thao tác trên map, nhưng không tự làm cho object mutable được lưu bên trong trở nên thread-safe. Một lock có thể tuần tự hóa truy cập trong JVM, nhưng không cô lập dữ liệu database giữa hai process.

Vì vậy, trước khi chọn primitive, hãy xác định lỗi đang nằm ở visibility, atomicity, invariant nhiều bước hay isolation của dữ liệu.

## 5. Data race và race condition

Data race xảy ra khi nhiều thread truy cập cùng vùng nhớ, có ít nhất một thao tác ghi, và không có quan hệ đồng bộ phù hợp. Race condition là vấn đề rộng hơn: kết quả phụ thuộc vào thứ tự hoặc thời điểm các thao tác.

Ví dụ bộ đếm không an toàn:

~~~java
final class UnsafeCounter {
    private int value;

    int next() {
        return ++value;
    }
}
~~~

Phép tăng gồm đọc, cộng và ghi. Hai thread có thể cùng đọc một giá trị rồi cùng ghi kết quả giống nhau, khiến một lần tăng bị mất.

Dùng AtomicInteger nếu chỉ cần thao tác tăng nguyên tử:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class SafeCounter {
    private final AtomicInteger value = new AtomicInteger();

    int next() {
        return value.incrementAndGet();
    }
}
~~~

AtomicInteger giải quyết atomicity cho counter. Nó không bảo đảm test nào nhận số nào khi nhiều thread gọi đồng thời; thứ tự phụ thuộc scheduling. Nếu test cần ID ổn định theo test case, hãy dùng ID theo logical key thay vì dựa vào thứ tự counter.

## 6. Safe publication: chia sẻ object sau khi khởi tạo hoàn chỉnh

Một object nên được công bố cho thread khác sau khi khởi tạo xong và không còn thay đổi cấu trúc ban đầu. Nếu object được đưa vào một registry toàn cục trước khi các field được thiết lập, thread khác có thể quan sát trạng thái chưa hoàn chỉnh.

Các cách thường dùng để safe publication trong Java gồm:

- Khởi tạo field final trong constructor và không để this thoát ra trước khi constructor hoàn tất.
- Lưu reference qua volatile field.
- Dùng synchronized hoặc lock cho cả thao tác publish và đọc.
- Đưa object vào concurrent collection.
- Khởi tạo bằng static initializer hoặc holder idiom.

Ví dụ holder idiom:

~~~java
final class SharedCatalog {
    private SharedCatalog() {
        // Load immutable catalog completely before publication.
    }

    private static class Holder {
        private static final SharedCatalog INSTANCE = new SharedCatalog();
    }

    static SharedCatalog instance() {
        return Holder.INSTANCE;
    }
}
~~~

Holder idiom khởi tạo instance an toàn khi được truy cập lần đầu. Nó không tự làm các collection bên trong thread-safe. Nếu SharedCatalog có phương thức cập nhật mutable data, phần đó vẫn cần thiết kế đồng bộ riêng.

## 7. Ưu tiên immutable fixture

Nếu fixture có thể được xây dựng một lần rồi chỉ đọc, hãy làm nó bất biến. Dùng field final, collection bất biến và không trả reference tới collection mutable nội bộ.

Ví dụ:

~~~java
import java.util.List;
import java.util.Map;

public final class TestCatalog {
    private final List<String> roles;
    private final Map<String, String> endpoints;

    public TestCatalog(
            List<String> roles,
            Map<String, String> endpoints) {
        this.roles = List.copyOf(roles);
        this.endpoints = Map.copyOf(endpoints);
    }

    public List<String> roles() {
        return roles;
    }

    public String endpoint(String name) {
        return endpoints.get(name);
    }
}
~~~

List.copyOf và Map.copyOf tạo collection không thể sửa qua reference được trả về. Đây là bản sao nông; nếu phần tử bên trong là object mutable, object đó vẫn có thể bị thay đổi. Với cấu trúc lồng nhau, cần copy hoặc chuyển từng phần tử thành immutable type.

Không dùng unmodifiable wrapper quanh collection mutable vẫn đang được một thread khác cập nhật rồi cho rằng dữ liệu đã bất biến. Bất biến cần áp dụng cho toàn bộ object graph có thể quan sát, hoặc phải có quy tắc đồng bộ rõ ràng.

## 8. Tạo fixture riêng theo test thay vì chia sẻ

Nếu test cần thay đổi dữ liệu, tạo fixture theo test hoặc worker giúp giảm cạnh tranh. Ví dụ, mỗi test nhận một request builder mới, một customer riêng và một namespace database riêng.

Một cách tổ chức:

~~~java
@Test
void createsOrder() {
    OrderFixture fixture = orderFixtureFactory.createForCurrentTest();

    Order order = orderService.create(fixture.customerId());

    assertEquals(fixture.expectedStatus(), order.status());
}
~~~

Factory có thể dùng cấu hình bất biến chung, nhưng trả về dữ liệu mutable mới cho từng test. Cleanup được đăng ký ngay khi resource được tạo để test thất bại giữa setup vẫn có thể giải phóng phần đã cấp phát.

Không nên chia sẻ cùng một mutable fixture chỉ vì setup tốn thời gian. Có thể chia sẻ phần seed chỉ đọc, sau đó tạo bản sao hoặc namespace riêng cho phần test sửa đổi.

## 9. Khi cần chia sẻ mutable state, đồng bộ toàn bộ invariant

Một lock chỉ có ích nếu mọi đường đọc/ghi liên quan đều tuân thủ cùng quy tắc. Khóa một setter nhưng để getter đọc trực tiếp field mutable vẫn có thể tạo race.

Ví dụ registry được bảo vệ bằng synchronized:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class SharedRegistry {
    private final Map<String, String> values = new HashMap<>();

    synchronized void put(String key, String value) {
        values.put(key, value);
    }

    synchronized Optional<String> get(String key) {
        return Optional.ofNullable(values.get(key));
    }

    synchronized Map<String, String> snapshot() {
        return Map.copyOf(values);
    }
}
~~~

Mọi thao tác truy cập map đều đi qua synchronized method. Snapshot trả về bản sao bất biến để caller không giữ reference tới map nội bộ.

Nếu invariant gồm nhiều thao tác, cần giữ lock xuyên suốt toàn bộ đoạn logic. Ví dụ kiểm tra key chưa tồn tại rồi thêm key phải là một thao tác nguyên tử ở cấp nghiệp vụ; khóa riêng contains và put không đủ nếu giữa hai thao tác có thread khác chèn cùng key.

## 10. Chọn synchronized, Lock hay atomic primitive

Mỗi primitive phù hợp với một kiểu trạng thái khác nhau:

| Cơ chế | Phù hợp khi | Giới hạn |
|---|---|---|
| synchronized | Vùng critical section nhỏ, cấu trúc đơn giản | Không cung cấp nhiều tùy chọn timeout hoặc fairness |
| ReentrantLock | Cần tryLock, timeout, fairness hoặc nhiều condition | Phải unlock trong finally |
| ReadWriteLock | Nhiều reader, ít writer và read section đủ dài | Chi phí lock có thể lớn hơn lợi ích |
| AtomicInteger/AtomicReference | Một giá trị hoặc phép cập nhật nguyên tử | Không bảo vệ invariant nhiều field |
| ConcurrentHashMap | Truy cập map đồng thời theo key | Value mutable vẫn cần bảo vệ riêng |
| Immutable snapshot | Reader cần dữ liệu nhất quán, writer thay cả phiên bản | Tạo snapshot có thể tốn bộ nhớ/copy |

Đừng dùng primitive phức tạp chỉ vì test chạy song song. Chọn cách dễ kiểm chứng nhất và đo chi phí nếu lock contention ảnh hưởng thời gian suite.

## 11. Dùng ReentrantLock với timeout và finally

Khi cần chờ lock có giới hạn, ReentrantLock cho phép tryLock với timeout. Luôn nhả lock trong finally, kể cả khi assertion hoặc thao tác bên trong ném exception.

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

final class ExclusiveFixture {
    private final ReentrantLock lock = new ReentrantLock();
    private String activeTenant;

    void useTenant(String tenant, Runnable action) throws InterruptedException {
        boolean acquired = lock.tryLock(5, TimeUnit.SECONDS);
        if (!acquired) {
            throw new IllegalStateException("Timed out waiting for fixture lock");
        }

        try {
            String previousTenant = activeTenant;
            activeTenant = tenant;
            try {
                // Keep this callback short and in-memory; do not perform network I/O here.
                action.run();
            } finally {
                activeTenant = previousTenant;
            }
        } finally {
            lock.unlock();
        }
    }
}
~~~

Ví dụ này minh họa critical section có trạng thái activeTenant và khôi phục giá trị trước đó kể cả khi action ném exception. Callback chỉ nên thực hiện thao tác ngắn trong bộ nhớ. Nếu cần gọi API hoặc chờ event, hãy chuẩn bị dữ liệu bên ngoài lock rồi khóa riêng bước cập nhật shared state.

Không giữ lock lâu trong lúc gọi API bên ngoài hoặc chờ event nếu có thể tránh. Network call kéo dài sẽ làm test khác chờ và có thể tạo deadlock dây chuyền. Tốt hơn là tạo resource riêng hoặc chỉ khóa phần cấp phát/ghi metadata cần thiết.

## 12. Concurrent collection không làm value bên trong thread-safe

ConcurrentHashMap hỗ trợ nhiều thread thao tác map an toàn. Tuy nhiên, nếu map lưu ArrayList, HashSet hoặc object mutable khác, việc thay đổi value vẫn có thể race.

Ví dụ map an toàn nhưng value không an toàn:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, List<String>> events = new ConcurrentHashMap<>();

events.computeIfAbsent(runId, key -> new ArrayList<>()).add(eventId);
~~~

Hai thread có thể cùng thêm vào ArrayList của cùng run. Dùng collection đồng thời phù hợp:

~~~java
import java.util.Queue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentHashMap<String, Queue<String>> events = new ConcurrentHashMap<>();

events.computeIfAbsent(
    runId,
    key -> new ConcurrentLinkedQueue<>()
).add(eventId);
~~~

Hoặc giữ dữ liệu bất biến và thay cả value qua compute. Chọn cấu trúc theo thao tác cần hỗ trợ; không thay tất cả collection bằng concurrent collection một cách máy móc.

Cũng cần xem xét compound operation. Việc đọc value, kiểm tra điều kiện, rồi cập nhật phải được thực hiện nguyên tử bằng compute/merge hoặc lock phù hợp nếu invariant phụ thuộc cả chuỗi thao tác.

## 13. Tránh trả reference mutable ra ngoài lock

Ngay cả khi method getter lấy lock, trả về object mutable nội bộ sẽ làm mất bảo vệ sau khi method kết thúc.

Ví dụ không an toàn:

~~~java
synchronized List<String> items() {
    return internalItems;
}
~~~

Caller nhận reference và có thể sửa list mà không giữ lock. Cách an toàn hơn là trả bản sao:

~~~java
synchronized List<String> itemsSnapshot() {
    return List.copyOf(internalItems);
}
~~~

Nếu caller cần cập nhật, cung cấp method nghiệp vụ như addItem hoặc removeItem để class kiểm soát invariant. Không cho caller tùy ý sửa state nội bộ.

## 14. Fixture dùng chung trong JUnit 5

Trong JUnit Jupiter, test methods có thể chạy song song khi parallel execution được bật. Một field hoặc resource được khởi tạo ở cấp class có thể được nhiều test method dùng chung tùy test instance lifecycle và cấu trúc fixture.

Có thể dùng ResourceLock để yêu cầu JUnit tuần tự hóa những test truy cập cùng một tài nguyên được đặt tên:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class SharedTenantTest {

    @Test
    @ResourceLock(
        value = "shared-test-tenant",
        mode = ResourceAccessMode.READ_WRITE
    )
    void changesSharedTenant() {
        // Read or update the shared tenant resource.
    }
}
~~~

Các test khác truy cập cùng resource phải khai báo cùng lock name và mode phù hợp. READ cho phép các test đọc đồng thời theo mô hình resource lock; READ_WRITE yêu cầu quyền độc quyền.

ResourceLock chỉ điều phối những test tham gia cùng cơ chế lock trong cùng JUnit execution context. Nó không khóa process khác, CI job khác hoặc một ứng dụng ngoài JUnit. Với database, file hoặc broker được nhiều process sử dụng, cần namespace hoặc cơ chế khóa ở hệ thống sở hữu tài nguyên.

Có thể dùng @Isolated cho một test class cần chạy tách khỏi các test khác trong cùng engine, nhưng đây là lựa chọn rộng hơn và có thể làm giảm parallelism. Chỉ áp dụng khi resource thực sự không thể cô lập hoặc khóa ở phạm vi hẹp.

## 15. Quản lý fixture scope và vòng đời

Fixture scope càng rộng thì càng nhiều test có thể cùng nhìn thấy trạng thái của nó. Hãy chọn scope theo tính chất dữ liệu:

- Function/test scope: dữ liệu mutable riêng cho một test.
- Class scope: tài nguyên có thể chia sẻ trong một class nếu các method không xung đột hoặc được đồng bộ.
- Worker scope: tài nguyên riêng cho một worker process.
- Session/run scope: cấu hình bất biến hoặc service đắt tiền dùng chung trong một lần chạy.
- Environment scope: tài nguyên dùng chung giữa nhiều run, cần owner và quy trình vận hành riêng.

Không tăng scope chỉ để giảm thời gian setup mà chưa đánh giá state mutation và teardown. Fixture run-scoped có thể tồn tại trong lúc test của worker khác đang sử dụng. Nếu teardown chạy khi vẫn còn consumer, resource có thể bị đóng giữa chừng.

Với resource dùng chung, xác định ai được phép đóng nó. Test consumer chỉ giải phóng reference hoặc subscription riêng; owner fixture mới dừng service dùng chung sau khi mọi consumer hoàn tất.

## 16. Khởi tạo fixture một lần mà không tạo race

Lazy initialization có thể tạo hai instance nếu nhiều test cùng kiểm tra fixture chưa tồn tại rồi cùng khởi tạo. Đây là kiểu check-then-act race.

Cách đơn giản trong Java là dùng holder idiom cho singleton bất biến, hoặc synchronized initialization. Nếu dùng Future/CompletableFuture để chia sẻ kết quả setup bất đồng bộ, mọi caller phải quan sát cùng completion và cùng lỗi nếu initialization thất bại.

Ví dụ synchronized initialization:

~~~java
final class FixtureProvider {
    private SharedCatalog catalog;

    synchronized SharedCatalog get() {
        if (catalog == null) {
            catalog = loadCatalog();
        }
        return catalog;
    }

    private SharedCatalog loadCatalog() {
        return new SharedCatalog();
    }
}
~~~

Method synchronized bảo vệ cả kiểm tra lẫn khởi tạo. Tuy nhiên, nếu loadCatalog thực hiện network call lâu, các caller khác phải chờ lock. Có thể khởi tạo trước khi chạy test hoặc dùng một initialization future với timeout rõ ràng.

Nếu setup thất bại, cần xác định có cho phép retry hay giữ failure để mọi test cùng nhận một lỗi setup. Không để một caller nhận object một phần còn caller khác tự khởi tạo instance thứ hai.

## 17. Đồng bộ dữ liệu database dùng chung

Lock trong JVM không bảo vệ database khỏi worker ở process khác. Với database test dùng chung, ưu tiên tách dữ liệu bằng tenant, schema, database hoặc namespace theo run/worker/test.

Nếu phải cập nhật cùng một record, cần chọn cơ chế phù hợp:

- Transaction với isolation level đáp ứng invariant.
- Optimistic locking bằng version column.
- Pessimistic row lock trong transaction ngắn.
- Unique key theo run namespace để ngăn collision.
- Advisory lock nếu database hỗ trợ và mọi client tuân thủ cùng convention.

Không giữ transaction hoặc row lock trong suốt một test dài nếu test còn gọi API hoặc chờ async event. Điều đó có thể giữ lock quá lâu và gây deadlock hoặc timeout ở worker khác.

Cleanup cũng phải theo namespace. Không reset toàn bộ schema hoặc truncate bảng dùng chung khi các test khác đang chạy.

## 18. Đồng bộ file, thư mục và port dùng chung

Tài nguyên hệ điều hành có thể được nhiều test process cùng truy cập:

- File output dùng chung bị ghi đè hoặc đọc giữa lúc ghi.
- Thư mục temp bị test khác xóa.
- Port cố định đã được worker khác bind.
- System property hoặc current working directory bị thay đổi.
- Process phụ trợ bị test khác dừng.

Ưu tiên thư mục riêng theo run/worker/test và port được cấp động. Khi cần ghi file chung, ghi vào file tạm riêng rồi atomic move sang vị trí cuối nếu filesystem hỗ trợ. Dùng file lock chỉ khi mọi process cùng tuân thủ và semantics filesystem đã được xác minh.

System properties, locale và timezone là trạng thái toàn JVM. Test thay đổi chúng cần restore trong finally và phối hợp bằng resource lock trong JUnit nếu các test cùng JVM có thể truy cập. Restore không đủ nếu một test khác đọc giá trị trong lúc nó đang bị thay đổi.

## 19. Shared API client và mutable request state

HTTP client hoặc connection pool có thể thread-safe, nhưng request builder, cookie store, default header hoặc authentication context có thể mutable.

Thiết kế an toàn:

- Chia sẻ client chỉ khi thư viện cam kết thread-safe.
- Tạo request builder mới cho mỗi request.
- Đặt correlation ID, tenant, locale và idempotency key ở cấp request.
- Không sửa default header hoặc base URI trên client chung trong khi test khác đang chạy.
- Không chia sẻ session cookie giữa các test có danh tính khác nhau.
- Tách token provider theo identity/role nếu state refresh có thể ảnh hưởng lẫn nhau.

Một client thread-safe không có nghĩa mọi object liên quan tới client đều thread-safe. Kiểm tra tài liệu thư viện và giữ mutable context ở phạm vi hẹp.

## 20. Lock giữa nhiều process hoặc worker

Java synchronized, ReentrantLock và JUnit ResourceLock chỉ phối hợp trong phạm vi process/JVM hoặc engine tương ứng. Nếu test chạy trên nhiều JVM, container hay CI job, các lock đó không ngăn process khác sửa tài nguyên.

Ưu tiên theo thứ tự:

1. Cấp tài nguyên riêng cho từng worker/run.
2. Dùng database/schema/queue namespace riêng.
3. Dùng lock ở hệ thống sở hữu tài nguyên nếu không thể tách.
4. Dùng lease có thời hạn, owner ID và timeout.
5. Dùng fencing token hoặc version nếu stale owner có thể tiếp tục ghi sau khi lease hết hạn.

Distributed lock cần được thiết kế cẩn thận. Một client có thể giữ lock trong bộ nhớ nhưng đã mất lease ở server; client khác đã nhận lease mới. Nếu client cũ tiếp tục ghi, dữ liệu vẫn bị race. Fencing token giúp resource server từ chối thao tác từ owner có token cũ, nếu hệ thống hỗ trợ.

Không dùng Redis lock hoặc file lock tự chế như giải pháp mặc định khi có thể tạo namespace riêng. Cơ chế khóa phân tán cần xử lý lease expiry, clock, network partition và release ownership chính xác.

## 21. Tránh deadlock và lock contention

Deadlock có thể xảy ra khi hai test giữ các lock theo thứ tự khác nhau. Ví dụ test A giữ lock database rồi chờ lock file, trong khi test B giữ lock file rồi chờ lock database.

Các quy tắc giảm nguy cơ:

- Định nghĩa thứ tự lock toàn cục và tuân thủ nhất quán.
- Giữ critical section ngắn.
- Không gọi network hoặc chờ event khi đang giữ lock.
- Dùng timeout khi chờ lock.
- Không gọi callback bên ngoài khi đang giữ lock nếu callback có thể lấy lock khác.
- Ghi tên lock, owner và thời gian chờ để điều tra.
- Nhả lock trong finally hoặc try-with-resources wrapper.

Lock contention cao có thể làm suite chạy chậm dù không có deadlock. Nếu nhiều test phải chờ cùng một lock, hãy xem xét chia resource hoặc chuyển sang dữ liệu riêng theo worker.

## 22. Teardown an toàn khi nhiều test cùng dùng fixture

Một fixture shared có thể được dùng bởi nhiều test đang chạy. Một test kết thúc sớm không được đóng tài nguyên khi test khác còn dùng.

Cần xác định:

- Owner duy nhất chịu trách nhiệm tạo và đóng resource.
- Consumer đăng ký sử dụng và giải phóng subscription/reference của mình.
- Điều kiện xác định không còn consumer.
- Timeout tối đa chờ consumer hoàn tất.
- Cách xử lý khi một consumer bị treo hoặc worker bị kill.
- TTL/janitor cho tài nguyên nằm ngoài process.

Reference counting có thể hữu ích trong một process nếu mọi acquire/release đều được quản lý đúng. Với nhiều process, cần registry hoặc lease bên ngoài. Không dựa vào số thread hiện tại để suy ra resource đã an toàn để xóa.

Nếu teardown thất bại, ghi resource ID và trạng thái còn lại. Không nuốt cleanup exception và không để cleanup của một test xóa fixture đang được test khác sử dụng.

## 23. Chẩn đoán shared mutable state

Khi test chỉ fail ở chế độ parallel, hãy điều tra theo thứ tự:

1. Xác định test fail, worker, thread và timestamp.
2. Xác định fixture hoặc resource mà test đó dùng.
3. Tìm các test khác có quyền đọc/ghi cùng state.
4. Ghi lại owner, namespace và thời điểm setup/teardown.
5. Kiểm tra static field, singleton, mutable collection và global configuration.
6. Kiểm tra các thao tác check-then-act và invariant nhiều bước.
7. Kiểm tra lock có được dùng trên tất cả đường đọc/ghi không.
8. Kiểm tra lock có cùng phạm vi process với các worker không.
9. Chạy lại với thứ tự khác hoặc giảm concurrency để thu hẹp race.
10. Chọn isolation hoặc synchronization rồi lặp lại kiểm chứng.

Một lần chạy tuần tự pass không chứng minh test an toàn khi song song. Ngược lại, việc giảm concurrency làm test pass chỉ là bằng chứng có tranh chấp thời điểm, chưa chứng minh nguyên nhân nằm ở một biến cụ thể.

## 24. Ghi log để thấy ai đang sửa state

Log cho shared resource cần có thông tin để nối thao tác với execution:

- Run ID, test ID, worker ID và thread name.
- Resource name hoặc resource ID.
- Operation: acquire, read, update, release, reset hoặc delete.
- Owner trước và sau thao tác nếu phù hợp.
- Thời điểm bắt đầu/kết thúc và thời gian chờ lock.
- Lock timeout, lease expiry hoặc version conflict.
- Fixture lifecycle: setup started, ready, teardown started, closed.

Không log token, dữ liệu cá nhân hoặc payload nhạy cảm. Với database, ghi namespace và record ID thay vì dump nội dung đầy đủ. Với lock, ghi owner token đã làm sạch hoặc alias không nhạy cảm.

## 25. Chiến lược kiểm thử cho fixture dùng chung

Một fixture shared cần có test riêng để kiểm tra các thuộc tính quan trọng:

- Nhiều reader đồng thời nhận snapshot nhất quán.
- Nhiều writer không làm mất update nếu hợp đồng yêu cầu.
- Thao tác compound bảo toàn invariant.
- Khởi tạo đồng thời chỉ tạo một resource.
- Setup failure không publish object chưa hoàn chỉnh.
- Teardown chỉ chạy khi không còn consumer.
- Cleanup timeout không làm treo suite vô hạn.
- Test song song không sửa state của nhau.
- Worker/process khác không bị ảnh hưởng bởi lock cục bộ.

Có thể chạy cùng một test suite ở chế độ tuần tự và song song, lặp lại với thứ tự ngẫu nhiên và số worker khác nhau. Thu thập seed, worker assignment và resource namespace để failure có thể replay.

Không viết test chỉ xác minh rằng một synchronized method được gọi. Hãy kiểm tra hành vi và invariant mà người dùng fixture cần dựa vào.

## 26. Những sai lầm thường gặp

**Chia sẻ mutable fixture vì setup tốn thời gian:** test sửa state của nhau. Chia sẻ phần bất biến và tạo dữ liệu mutable riêng.

**Dùng ConcurrentHashMap rồi coi mọi value là thread-safe:** object mutable bên trong vẫn có thể race. Bảo vệ value hoặc dùng immutable value.

**Khóa setter nhưng không khóa getter:** reader có thể thấy trạng thái giữa chừng hoặc thiếu visibility. Mọi đường truy cập phải tuân thủ cùng quy tắc.

**Dùng AtomicInteger để đảm bảo thứ tự test:** atomic chỉ bảo vệ phép tăng, không quyết định test nào lấy số nào. Dùng ID theo logical key khi cần xác định.

**Khởi tạo lazy bằng check-then-act:** nhiều thread tạo nhiều fixture. Đồng bộ cả kiểm tra và khởi tạo.

**Trả collection nội bộ ra ngoài lock:** caller sửa state mà không có bảo vệ. Trả immutable snapshot.

**Dùng JUnit ResourceLock để khóa CI process khác:** lock chỉ có phạm vi JUnit execution tương ứng. Dùng namespace hoặc lock ở hệ thống ngoài.

**Giữ lock trong lúc gọi API:** worker khác bị chặn lâu và có thể timeout. Rút ngắn critical section.

**Teardown shared resource trong từng test:** một test đóng resource khi test khác còn sử dụng. Để owner ở scope phù hợp quản lý.

**Reset database/cache toàn cục:** phá dữ liệu của worker khác. Tách namespace và cleanup theo owner.

**Dùng distributed lock không có lease/fencing:** owner cũ có thể tiếp tục ghi sau khi lock hết hạn. Dùng cơ chế có ownership và timeout rõ.

**Chỉ kiểm tra tuần tự:** race chỉ xuất hiện khi chạy song song. Kiểm tra cả parallel execution và thứ tự khác nhau.

## 27. Checklist đồng bộ fixture dùng chung

**Trước khi chạy**

- [ ] Liệt kê fixture và tài nguyên được nhiều test/worker sử dụng.
- [ ] Phân loại immutable, read-only, mutable per-test và shared mutable.
- [ ] Xác định owner, scope và vòng đời setup/teardown.
- [ ] Tạo namespace riêng cho dữ liệu mutable nếu có thể.
- [ ] Chọn primitive đồng bộ theo invariant cần bảo vệ.
- [ ] Xác định lock chỉ trong JVM hay cần phối hợp nhiều process.
- [ ] Đặt timeout cho lock, lease và teardown.
- [ ] Kiểm tra client, collection và fixture có thread-safety contract rõ.

**Trong khi chạy**

- [ ] Publish fixture sau khi khởi tạo hoàn chỉnh.
- [ ] Mọi đường đọc/ghi shared state tuân thủ cùng quy tắc.
- [ ] Không trả reference mutable nội bộ ra ngoài.
- [ ] Giữ critical section ngắn và không chờ network trong lock.
- [ ] Gắn run/test/worker ID vào log và resource namespace.
- [ ] Không thay đổi global property hoặc default header mà thiếu đồng bộ.
- [ ] Không reset tài nguyên dùng chung trong khi consumer còn hoạt động.

**Sau khi chạy**

- [ ] Chỉ owner đóng shared resource sau khi consumer hoàn tất.
- [ ] Xác minh không còn thread, subscription hoặc process sử dụng fixture.
- [ ] Ghi lock timeout, cleanup failure và resource còn sót.
- [ ] Kiểm tra test độc lập khi chạy song song và đổi thứ tự.
- [ ] Lưu seed, worker assignment và namespace để replay.
- [ ] Theo dõi lock contention và thời gian setup/teardown.

## 28. Nguyên tắc vận hành

Đồng bộ fixture dùng chung và nhận diện shared mutable state cần duy trì các nguyên tắc sau:

1. **Nhận diện trước khi đồng bộ:** tìm mọi nơi đọc, ghi và reset state.
2. **Ưu tiên immutable:** chia sẻ cấu hình và dataset chỉ đọc sau khi safe publication.
3. **Cô lập mutable data:** tạo fixture riêng theo test/worker khi có thể.
4. **Bảo vệ invariant:** khóa toàn bộ thao tác logic, không chỉ từng getter/setter.
5. **Chọn primitive đúng:** atomic cho một giá trị, concurrent collection cho cấu trúc phù hợp, lock cho invariant nhiều bước.
6. **Hiểu phạm vi lock:** khóa trong JVM không bảo vệ process hoặc CI job khác.
7. **Giữ vòng đời rõ:** owner tạo và đóng resource sau khi consumer hoàn tất.
8. **Giảm contention:** critical section ngắn, timeout hữu hạn và thứ tự lock nhất quán.
9. **Ghi bằng chứng:** log owner, worker, resource, operation và thời gian chờ.
10. **Kiểm tra trong chế độ song song:** thay đổi thứ tự và concurrency để phát hiện race có thể tái hiện.

Khi fixture được phân loại đúng, state mutable được cô lập hoặc đồng bộ theo invariant và teardown tuân thủ quyền sở hữu, test suite có thể tận dụng parallel execution mà không làm kết quả phụ thuộc vào lịch chạy. Những lỗi chỉ xuất hiện khi nhiều test cùng hoạt động cũng dễ điều tra hơn vì mỗi thao tác đều gắn với owner, resource và execution cụ thể.
