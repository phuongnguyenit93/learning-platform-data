# Fixture gây lỗi cùng cleanup bảo đảm được gọi khi test thất bại

Kiểm thử độ tin cậy thường phải chủ động tạo lỗi: làm dependency chậm, ngắt kết nối, dừng consumer, giới hạn tài nguyên hoặc làm một request thất bại tại một điểm đã xác định. Fixture phục vụ các bài test này có thể tạo container, network, file tạm, database, queue, proxy gây lỗi và dữ liệu thử. Nếu test kết thúc bằng assertion failure hoặc exception mà cleanup không chạy, tài nguyên có thể còn sót, làm nhiễu lần chạy sau và khiến kết quả khó tái lập.

Trong Java, **try-with-resources**, **AutoCloseable**, lifecycle callback của JUnit và fixture được quản lý bởi extension cung cấp cách gắn vòng đời tài nguyên với vòng đời test. Muốn cleanup đáng tin cậy, cần đăng ký tài nguyên ngay sau khi tạo, đóng theo thứ tự ngược, xử lý setup thất bại giữa chừng và giữ lại cả lỗi test lẫn lỗi cleanup. Fixture cũng cần có khả năng chạy cleanup nhiều lần mà không gây hại.

Bài học này hướng dẫn thiết kế fixture gây lỗi cho reliability test và bảo đảm cleanup được thực hiện khi test thất bại theo luồng thực thi Java bình thường. Nội dung tập trung vào quản lý tài nguyên, JUnit 5, fault injection có kiểm soát, cleanup khi setup lỗi, bằng chứng teardown và giới hạn khi JVM hoặc máy bị dừng đột ngột.

## 1. Fixture và fault injection trong reliability test

Fixture là tập hợp dữ liệu, dependency và tài nguyên được chuẩn bị để test chạy trong một trạng thái xác định. Với kiểm thử độ tin cậy, fixture có thể gồm:

- Database hoặc schema riêng cho test.
- Message broker, queue và consumer.
- HTTP stub hoặc proxy có thể trì hoãn, trả lỗi hay ngắt kết nối.
- Container hoặc process dependency.
- File, thư mục tạm, socket và network riêng.
- Dữ liệu khởi tạo, transaction ID và event ID.
- Bộ điều khiển fault để bật/tắt lỗi theo kịch bản.
- Metrics, logs và trace collector để thu thập bằng chứng.

Fault injection là thao tác làm một thành phần biểu hiện lỗi có chủ đích. Ví dụ: làm chậm request kế tiếp, trì hoãn response, từ chối kết nối, pause consumer hoặc giới hạn CPU. Fixture nên cung cấp API rõ ràng để test tạo lỗi, xác nhận lỗi đang hoạt động và gỡ lỗi sau kịch bản.

Một fixture tốt có bốn đặc tính:

1. **Cô lập:** chỉ ảnh hưởng tài nguyên của test hoặc experiment hiện tại.
2. **Tái lập:** phiên bản, cấu hình và dữ liệu có thể xác định lại.
3. **Có vòng đời:** tài nguyên được đóng dù assertion hoặc thao tác test ném exception.
4. **Có bằng chứng:** test biết fault nào đã được bật, khi nào được gỡ và cleanup đã hoàn tất chưa.

## 2. Những đường kết thúc của một test

Cleanup phải được thiết kế theo mọi đường kết thúc có thể xảy ra, không chỉ đường test pass.

| Tình huống | Ví dụ | Yêu cầu cleanup |
|---|---|---|
| Test thành công | Mọi assertion đều pass | Đóng fixture và xóa tài nguyên |
| Assertion thất bại | assertEquals hoặc assertTrue ném AssertionError | Vẫn đóng fixture |
| Test ném exception | Dependency client ném exception ngoài dự kiến | Vẫn đóng fixture |
| Test kỳ vọng exception | assertThrows bắt exception | Đóng fixture sau khi assertion hoàn tất |
| Setup thất bại giữa chừng | Database đã chạy nhưng broker không khởi động | Thu hồi các tài nguyên đã tạo |
| Cleanup của một tài nguyên thất bại | Container dừng được nhưng xóa volume lỗi | Tiếp tục đóng tài nguyên còn lại và báo lỗi |
| Test bị timeout | JUnit hoặc extension kết thúc test | Cleanup theo lifecycle và giới hạn nền tảng |
| JVM/process bị kill | OOM kill, force terminate hoặc máy tắt | Java cleanup không thể được bảo đảm; cần TTL/lease và janitor bên ngoài |

Try-with-resources và JUnit lifecycle xử lý các exception, assertion failure và luồng kết thúc mà JVM còn thực thi được. Không có finally, shutdown hook hay callback Java nào có thể bảo đảm chạy khi process bị kill tức thời, JVM crash hoặc máy mất điện. Tài nguyên bên ngoài cần thêm cơ chế hết hạn và thu hồi độc lập.

## 3. Ưu tiên try-with-resources cho fixture trong phạm vi test

Try-with-resources tự gọi close khi thoát khỏi block, kể cả khi block kết thúc bằng exception hoặc AssertionError. Đây là lựa chọn rõ ràng nhất khi fixture chỉ cần tồn tại trong một test hoặc một đoạn kiểm thử.

~~~java
@Test
void recoversAfterDependencyTimeout() throws Exception {
    try (ReliabilityFixture fixture = ReliabilityFixture.start()) {
        fixture.payment().failNextCalls(1);

        assertThrows(
            DependencyUnavailableException.class,
            () -> fixture.checkout().submit("order-104")
        );

        fixture.payment().allowRequests();
        assertTrue(fixture.checkout().isAvailable());
    }
}
~~~

Nếu assertion cuối thất bại, Java vẫn gọi fixture.close(). Nếu close cũng ném exception, exception cleanup được gắn vào exception ban đầu dưới dạng suppressed exception thay vì âm thầm thay thế lỗi test.

Không đặt fixture trong một biến dùng chung toàn JVM nếu mỗi test cần trạng thái riêng. Phạm vi try giúp người đọc nhìn thấy chính xác tài nguyên sống trong khoảng nào.

## 4. Thiết kế fixture bằng AutoCloseable

Fixture nên triển khai AutoCloseable và sở hữu các tài nguyên mà nó tạo ra. Test chỉ cần gọi một phương thức start và đóng một đối tượng.

Ví dụ minh họa:

~~~java
public final class ReliabilityFixture implements AutoCloseable {
    private final ResourceScope resources;
    private final FaultProxy payment;
    private final TestDatabase database;
    private final TestBroker broker;
    private boolean closed;

    private ReliabilityFixture(
            ResourceScope resources,
            FaultProxy payment,
            TestDatabase database,
            TestBroker broker) {
        this.resources = resources;
        this.payment = payment;
        this.database = database;
        this.broker = broker;
    }

    public static ReliabilityFixture start() throws Exception {
        ResourceScope scope = new ResourceScope();
        try {
            TestDatabase database =
                scope.add(TestDatabase.start());
            TestBroker broker =
                scope.add(TestBroker.start());
            FaultProxy payment =
                scope.add(FaultProxy.start());

            database.applySchema();
            broker.createTestQueue();

            return new ReliabilityFixture(
                scope, payment, database, broker
            );
        } catch (Exception | Error setupFailure) {
            try {
                scope.close();
            } catch (Exception | Error cleanupFailure) {
                setupFailure.addSuppressed(cleanupFailure);
            }
            throw setupFailure;
        }
    }

    public FaultProxy payment() {
        return payment;
    }

    public CheckoutClient checkout() {
        return new CheckoutClient(database, broker, payment);
    }

    @Override
    public void close() throws Exception {
        if (closed) {
            return;
        }
        closed = true;
        resources.close();
    }
}
~~~

TestDatabase, TestBroker, FaultProxy và CheckoutClient là adapter của dự án hoặc thư viện test đang dùng; chúng không phải class có sẵn trong JDK. Điểm quan trọng là fixture đăng ký mỗi tài nguyên với ResourceScope ngay sau khi tạo và tự thu hồi nếu một bước khởi tạo tiếp theo thất bại.

Thứ tự đăng ký cũng là thứ tự sở hữu. Khi đóng theo LIFO, proxy và broker được đóng trước database trong ví dụ này. Hãy chọn thứ tự theo dependency thực tế: dừng producer/consumer trước broker, dừng client trước database, gỡ fault trước khi hủy network.

## 5. Đăng ký tài nguyên ngay sau khi tạo

Một lỗi thường gặp là tạo nhiều tài nguyên trước rồi mới đưa chúng vào danh sách cleanup:

~~~java
TestDatabase database = TestDatabase.start();
TestBroker broker = TestBroker.start();
FaultProxy proxy = FaultProxy.start();

resources.add(database);
resources.add(broker);
resources.add(proxy);
~~~

Nếu TestBroker.start() ném exception, database đã chạy nhưng chưa được đăng ký. Fixture không biết phải đóng database.

Đăng ký ngay sau khi tạo:

~~~java
TestDatabase database = resources.add(TestDatabase.start());
TestBroker broker = resources.add(TestBroker.start());
FaultProxy proxy = resources.add(FaultProxy.start());
~~~

Nếu một factory có thể tạo tài nguyên một phần rồi ném exception trước khi trả handle, chính factory đó phải tự thu hồi phần đã tạo. Resource scope chỉ quản lý được những handle đã được trả về và đăng ký thành công.

## 6. Quản lý nhiều tài nguyên và đóng theo thứ tự ngược

Fixture phức tạp có thể sở hữu nhiều đối tượng AutoCloseable. Một resource scope nhỏ giúp tránh lặp try/finally và bảo đảm một lỗi đóng không ngăn các tài nguyên khác được đóng.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

public final class ResourceScope implements AutoCloseable {
    private final Deque<AutoCloseable> resources = new ArrayDeque<>();
    private boolean closed;

    public synchronized <T extends AutoCloseable> T add(T resource) {
        if (closed) {
            throw new IllegalStateException("Resource scope is closed");
        }
        resources.push(resource);
        return resource;
    }

    @Override
    public synchronized void close() throws Exception {
        if (closed) {
            return;
        }
        closed = true;

        Throwable firstFailure = null;
        while (!resources.isEmpty()) {
            try {
                resources.pop().close();
            } catch (Exception | Error failure) {
                if (firstFailure == null) {
                    firstFailure = failure;
                } else {
                    firstFailure.addSuppressed(failure);
                }
            }
        }

        if (firstFailure instanceof Error) {
            throw (Error) firstFailure;
        }
        if (firstFailure instanceof Exception) {
            throw (Exception) firstFailure;
        }
    }
}
~~~

Các đặc điểm quan trọng:

- push và pop tạo thứ tự đóng ngược với thứ tự đăng ký.
- close tiếp tục đóng các tài nguyên còn lại nếu một tài nguyên ném exception.
- Lỗi cleanup đầu tiên được giữ lại; lỗi tiếp theo được gắn bằng addSuppressed.
- Cờ closed làm cho việc gọi close lần thứ hai không đóng lặp các handle đã quản lý.
- Không cho phép thêm tài nguyên sau khi scope đã đóng.

Trong ứng dụng thực tế, cần cân nhắc thread safety và việc close có thể chạy đồng thời hay không. Ví dụ trên đồng bộ hóa thao tác trên scope để minh họa một fixture dùng chung trong một test; không nên chia sẻ cùng scope giữa các test chạy song song.

## 7. Xử lý setup thất bại giữa chừng

Cleanup sau test failure chỉ là một nửa bài toán. Setup có thể thất bại trước khi fixture được trả về cho test, chẳng hạn container database khởi động thành công nhưng proxy lỗi khi bind port.

~~~java
static ReliabilityFixture start() throws Exception {
    ResourceScope scope = new ResourceScope();
    try {
        TestDatabase db = scope.add(TestDatabase.start());
        FaultProxy proxy = scope.add(FaultProxy.start());
        TestBroker broker = scope.add(TestBroker.start());

        db.waitUntilReady();
        broker.waitUntilReady();
        proxy.configureRoutes();

        return new ReliabilityFixture(scope, proxy, db, broker);
    } catch (Exception | Error setupFailure) {
        try {
            scope.close();
        } catch (Exception | Error cleanupFailure) {
            setupFailure.addSuppressed(cleanupFailure);
        }
        throw setupFailure;
    }
}
~~~

Bắt Exception hoặc Error ở đây có mục đích thu hồi tài nguyên đã tạo ngay cả khi một lỗi nghiêm trọng xảy ra trong setup. Sau cleanup, lỗi setup ban đầu vẫn được ném lại. Không nên bắt Throwable rồi bỏ qua hoặc biến mọi lỗi thành kết quả pass.

Mỗi bước tạo tài nguyên cũng cần tự bảo đảm tính exception-safe. Ví dụ, nếu TestDatabase.start() đã tạo container nhưng thất bại khi chờ readiness, phương thức đó phải dừng container trước khi ném lỗi vì caller chưa nhận được đối tượng để đăng ký vào scope.

## 8. Giữ lỗi test và lỗi cleanup

Một test có thể thất bại vì kết quả không đúng, đồng thời cleanup cũng thất bại vì container không dừng được. Nếu cleanup che mất lỗi test, người điều tra có thể chỉ thấy lỗi teardown và bỏ lỡ nguyên nhân chính.

~~~java
@Test
void failsWhenReplicaDoesNotCatchUp() throws Exception {
    try (ReliabilityFixture fixture = ReliabilityFixture.start()) {
        fixture.replication().pause();
        fixture.write("record-17", "value");

        assertTrue(
            fixture.replica().contains("record-17"),
            "Replica should catch up before the deadline"
        );
    }
}
~~~

Nếu assertion ném AssertionError và close ném exception, assertion vẫn là lỗi chính; lỗi đóng xuất hiện trong getSuppressed. Khi điều tra test report, cần xem suppressed exceptions thay vì chỉ đọc message đầu tiên.

Không nên viết:

~~~java
try {
    runAssertions();
} finally {
    try {
        fixture.close();
    } catch (Exception ignored) {
        // ignored
    }
}
~~~

Cách này che giấu cleanup failure. Tài nguyên có thể còn chạy mà pipeline không phát hiện teardown lỗi. Hãy để lỗi cleanup được báo cáo, đồng thời giữ lỗi test ban đầu.

## 9. Dùng JUnit 5 lifecycle cho fixture theo test

Với fixture cần truy cập ở nhiều helper method trong test class, có thể dùng field và BeforeEach/AfterEach:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class FailoverReliabilityTest {
    private ReliabilityFixture fixture;

    @BeforeEach
    void setUp() throws Exception {
        fixture = ReliabilityFixture.start();
    }

    @AfterEach
    void tearDown() throws Exception {
        if (fixture != null) {
            fixture.close();
            fixture = null;
        }
    }

    @Test
    void recoversAfterBrokerRestart() {
        fixture.broker().restart();
        fixture.producer().publish("event-21");

        assertTrue(fixture.consumer().eventuallyProcessed("event-21"));
    }
}
~~~

JUnit Jupiter gọi AfterEach sau test method, kể cả khi test method kết thúc bằng assertion failure hoặc exception. Tuy nhiên, AfterEach không thay thế việc tự cleanup trong ReliabilityFixture.start(): nếu setup tạo được một phần tài nguyên rồi ném lỗi trước khi gán field, fixture phải tự thu hồi phần đã tạo.

### 9.1. Không để cleanup phụ thuộc vào assertion

Không gọi cleanup ở cuối test sau các assertion:

~~~java
@Test
void unsafePattern() throws Exception {
    fixture = ReliabilityFixture.start();
    assertTrue(fixture.service().isHealthy());
    fixture.close(); // Không chạy nếu assertion ở trên thất bại
}
~~~

Đặt cleanup trong AfterEach hoặc dùng try-with-resources. Với test chạy song song, tránh field static mutable chứa fixture dùng chung vì một test có thể đóng tài nguyên của test khác.

### 9.2. Nhiều fixture trong cùng test

Nếu test class có nhiều tài nguyên độc lập, có thể gom chúng vào một ResourceScope và đóng một lần. Tránh nhiều phương thức AfterEach phụ thuộc vào thứ tự không rõ ràng để dừng các dependency có quan hệ với nhau.

## 10. @TempDir và tài nguyên tạm của JUnit

JUnit 5 cung cấp TempDir để tạo thư mục tạm theo phạm vi test hoặc test class. Thư mục được quản lý bởi JUnit và được dọn theo cấu hình cleanup của phiên bản đang dùng.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

class RecoveryArtifactTest {
    @Test
    void writesRecoveryEvidence(@TempDir Path workDir) throws Exception {
        Path snapshot = workDir.resolve("snapshot.json");
        Files.writeString(snapshot, "{\\"version\\": 12}");

        assertTrue(Files.exists(snapshot));
    }
}
~~~

Không cần tự xóa từng file nếu toàn bộ thư mục do TempDir quản lý. Tuy nhiên, hãy đóng file handle, stream, server hoặc process đang giữ file trước khi JUnit xóa thư mục. Trên một số hệ điều hành, file đang mở có thể khiến cleanup thất bại.

Nếu test cần giữ artifact để điều tra sau khi thất bại, hãy copy artifact có chọn lọc vào nơi lưu test report trước khi thư mục tạm được dọn. Không thay đổi cleanup mode thành giữ vô thời hạn mà không có TTL hoặc quy trình thu hồi.

## 11. Fixture được quản lý bằng JUnit extension

Khi nhiều test dùng chung một loại fixture, JUnit extension có thể quản lý vòng đời thay cho việc lặp setup/teardown. Extension nên đăng ký resource với ExtensionContext.Store ngay sau khi tạo và dùng Store.CloseableResource để JUnit đóng khi store tương ứng được giải phóng.

Ví dụ khung:

~~~java
import org.junit.jupiter.api.extension.BeforeEachCallback;
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.ExtensionContext.Namespace;

public final class ReliabilityFixtureExtension
        implements BeforeEachCallback {

    private static final Namespace NAMESPACE =
        Namespace.create(ReliabilityFixtureExtension.class);

    @Override
    public void beforeEach(ExtensionContext context) throws Exception {
        ResourceScope scope = new ResourceScope();
        ManagedScope managed = new ManagedScope(scope);
        context.getStore(NAMESPACE).put("resources", managed);

        try {
            TestDatabase db = scope.add(TestDatabase.start());
            FaultProxy proxy = scope.add(FaultProxy.start());
            db.waitUntilReady();
            proxy.configureRoutes();
            context.getStore(NAMESPACE).put(
                "fixture",
                new ReliabilityFixtureView(db, proxy)
            );
        } catch (Exception | Error setupFailure) {
            try {
                scope.close();
            } catch (Exception | Error cleanupFailure) {
                setupFailure.addSuppressed(cleanupFailure);
            }
            throw setupFailure;
        }
    }

    static final class ManagedScope
            implements ExtensionContext.Store.CloseableResource {
        private final ResourceScope scope;

        ManagedScope(ResourceScope scope) {
            this.scope = scope;
        }

        @Override
        public void close() throws Throwable {
            scope.close();
        }
    }
}
~~~

ReliabilityFixtureView ở đây là lớp truy cập fixture do dự án định nghĩa. Test có thể lấy view từ store thông qua extension helper hoặc parameter resolver. Extension thực tế cần kiểm soát namespace và key để không xung đột, đồng thời chọn store scope đúng với vòng đời mong muốn (method hay class).

Đăng ký ManagedScope trước khi khởi tạo các dependency để JUnit có thể quản lý resource đã được thêm vào scope. start() của từng dependency vẫn phải tự dọn phần tạo dở nếu nó ném lỗi trước khi trả handle. Extension không thể thu hồi một tài nguyên mà factory chưa đăng ký hoặc không cung cấp cách nhận diện.

## 12. Dùng Testcontainers và thư viện có lifecycle riêng

Testcontainers thường được quản lý bằng JUnit Jupiter extension hoặc API Startable/AutoCloseable. Khi dùng Testcontainers và Container annotations, extension có thể khởi động và dừng container theo phạm vi field hoặc test class.

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class BrokerReliabilityTest {
    @Container
    static final GenericContainer<?> broker =
        new GenericContainer<>(DockerImageName.parse("redis:7"))
            .withExposedPorts(6379);

    @Test
    void dependencyIsReachable() {
        assertTrue(broker.isRunning());
    }
}
~~~

Đây là ví dụ container minh họa; Redis không thay thế một message broker nếu bài test cần semantics của broker cụ thể. Chọn image và thư viện phù hợp với dependency đang kiểm tra.

Một số điểm cần chú ý:

- Static container thường sống qua nhiều test trong class; instance container có vòng đời ngắn hơn.
- Tài nguyên do extension quản lý không nên bị test tự dừng nếu các test khác còn dùng.
- Container có thể dừng nhưng volume, network hoặc cloud resource riêng vẫn còn.
- Nếu test cần fault injection, hãy gỡ rule hoặc reset trạng thái fault trước khi container được tái sử dụng.
- Phiên bản image nên được pin để giảm biến động giữa các lần chạy.

Đọc tài liệu của đúng phiên bản thư viện đang dùng để xác nhận thứ tự callback và phạm vi cleanup. Không giả định một annotation sẽ dọn mọi tài nguyên bên ngoài mà test đã tự tạo.

## 13. Thiết kế fixture gây lỗi có thể bật và gỡ

Fixture gây lỗi nên cung cấp thao tác rõ ràng thay vì yêu cầu test tự chỉnh cấu hình toàn cục hoặc chạy lệnh thủ công.

~~~java
try (ReliabilityFixture fixture = ReliabilityFixture.start()) {
    fixture.faults().delayNext("payment", 2);
    fixture.faults().rejectConnections("cache", true);

    assertThrows(
        DependencyUnavailableException.class,
        () -> fixture.checkout().submit("order-209")
    );

    fixture.faults().clear("payment");
    fixture.faults().clear("cache");

    assertTrue(fixture.checkout().isAvailable());
}
~~~

Tên method là ví dụ của adapter test. Thiết kế nên bảo đảm:

- Fault chỉ áp dụng trong network hoặc namespace của experiment.
- Mỗi fault có ID, phạm vi, thời điểm bắt đầu và trạng thái.
- Fault có thao tác clear hoặc tự được gỡ khi fixture đóng.
- Gỡ fault có thể gọi nhiều lần mà không gây lỗi.
- Test có thể xác nhận fault thực sự đang hoạt động trước khi gửi request.
- Không để rule của lần chạy trước ảnh hưởng lần chạy sau.

### 13.1. Fault plan có scope

Một FaultPlan có thể giữ danh sách fault đã bật và tự gỡ chúng khi đóng:

~~~java
public final class FaultPlan implements AutoCloseable {
    private final FaultController controller;
    private final List<String> activeFaultIds = new ArrayList<>();
    private boolean closed;

    public FaultPlan(FaultController controller) {
        this.controller = controller;
    }

    public String delayNext(String dependency, Duration delay) {
        ensureOpen();
        String id = controller.addDelay(dependency, delay);
        activeFaultIds.add(id);
        return id;
    }

    public void clear(String faultId) {
        if (activeFaultIds.remove(faultId)) {
            controller.remove(faultId);
        }
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Fault plan is closed");
        }
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }
        closed = true;
        for (int i = activeFaultIds.size() - 1; i >= 0; i--) {
            controller.remove(activeFaultIds.get(i));
        }
        activeFaultIds.clear();
    }
}
~~~

Ví dụ cần bổ sung import java.time.Duration và java.util tương ứng. Trong triển khai thực tế, FaultPlan.close() nên tiếp tục gỡ các fault còn lại nếu một lần remove thất bại, gom lỗi cleanup và báo lại sau cùng, tương tự ResourceScope.

### 13.2. Dùng barrier thay cho sleep

Để tạo lỗi tại một điểm xử lý xác định, dùng latch, barrier hoặc hook test:

~~~java
CountDownLatch requestReachedDependency = new CountDownLatch(1);
CountDownLatch allowDependencyToContinue = new CountDownLatch(1);

stub.onRequest(() -> {
    requestReachedDependency.countDown();
    allowDependencyToContinue.await();
});

Future<?> request = executor.submit(
    () -> client.submit("order-310")
);

assertTrue(requestReachedDependency.await(5, TimeUnit.SECONDS));
fixture.failover().switchToStandby();
allowDependencyToContinue.countDown();
~~~

Các timeout trong ví dụ là giới hạn của test, không phải thời gian chờ cố định để đoán trạng thái. Trong finally hoặc scope quản lý, cần luôn mở latch để không giữ thread vô hạn nếu assertion trước đó thất bại. Executor cũng phải được quản lý như một tài nguyên và shutdown trong cleanup.

## 14. Cleanup phải idempotent và có thứ tự

Cleanup idempotent nghĩa là gọi một lần hay nhiều lần đều đưa tài nguyên về trạng thái kết thúc hợp lệ mà không tạo side effect nguy hiểm. Ví dụ:

- Dừng container nếu nó còn chạy.
- Gỡ fault rule nếu rule còn tồn tại.
- Đóng connection nếu connection chưa đóng.
- Xóa thư mục tạm nếu thư mục còn tồn tại.
- Xóa queue/schema thuộc đúng experiment ID.
- Thu hồi cloud resource nếu tài nguyên vẫn tồn tại.

Không xóa tài nguyên chỉ dựa vào tên chung như test-db. Dùng experiment ID hoặc namespace riêng để tránh xóa tài nguyên của test khác.

Thứ tự cleanup thường là:

1. Ngừng tạo request và message mới.
2. Gỡ fault injection để tránh lỗi còn sót.
3. Drain hoặc hủy worker/executor đang chạy.
4. Đóng client, connection và consumer.
5. Dừng dependency/container.
6. Xóa volume, network, file và dữ liệu tạm thuộc test.
7. Xuất log, metrics, trace và kết quả đối soát trước khi xóa artifact cần giữ.

Thứ tự thật phải theo dependency graph. Không xóa database hoặc volume trước khi worker đã dừng và bằng chứng cần thiết đã được xuất.

## 15. Cleanup trong AfterEach cần xử lý lỗi đúng cách

Nếu dùng nhiều tài nguyên trong field, không nên viết nhiều lệnh đóng mà lệnh đầu tiên thất bại sẽ bỏ qua phần còn lại. Có thể gom chúng vào ResourceScope, hoặc viết cleanup có cơ chế thu thập exception.

~~~java
@AfterEach
void tearDown() throws Exception {
    if (fixture == null) {
        return;
    }

    ReliabilityFixture toClose = fixture;
    fixture = null;
    toClose.close();
}
~~~

Fixture chịu trách nhiệm đóng mọi tài nguyên và gom lỗi. Đặt field về null trước khi đóng giúp lần teardown tiếp theo không vô tình gọi lại cùng tham chiếu nếu cleanup ném exception.

Nếu dùng AfterAll cho container hoặc môi trường dùng chung, chỉ đóng sau khi tất cả test sử dụng nó đã kết thúc. Không dùng static fixture cho test chạy song song nếu không có cơ chế cô lập và đồng bộ phù hợp.

## 16. Kiểm tra cleanup bằng chính một test

Cleanup cần được kiểm thử, không chỉ được tin là đúng vì đã có finally hoặc AfterEach.

~~~java
@Test
void closesFixtureWhenAssertionFails() {
    TrackingResource resource = new TrackingResource();

    AssertionError failure = assertThrows(
        AssertionError.class,
        () -> {
            try (TrackingResource ignored = resource) {
                assertEquals("expected", "actual");
            }
        }
    );

    assertTrue(resource.isClosed());
    assertEquals("expected", failure.getMessage());
}
~~~

TrackingResource là test double triển khai AutoCloseable và ghi nhận trạng thái closed. Có thể bổ sung test cho:

- Setup thất bại sau khi resource đầu tiên được tạo.
- Một close ném exception nhưng resource tiếp theo vẫn được đóng.
- close được gọi hai lần.
- Fault đã bật được gỡ khi assertion thất bại.
- Executor không còn thread hoạt động sau test.
- Container, network và volume của experiment không còn tồn tại.

### 16.1. Không chỉ kiểm tra cờ closed

Một boolean trong object chỉ chứng minh method close đã được gọi. Nó không chứng minh container đã dừng, socket đã đóng hoặc cloud resource đã bị xóa. Với tài nguyên bên ngoài, cần kiểm tra trạng thái qua API của container runtime, broker, cloud provider hoặc một inventory có experiment ID.

### 16.2. Kiểm tra không rò rỉ giữa các test

Chạy cùng test nhiều lần và chạy song song trong điều kiện được hỗ trợ. Xác minh không có port conflict, queue cũ, dữ liệu của experiment trước hoặc fault rule còn sót. So sánh số lượng resource trước và sau suite nếu môi trường có thể cung cấp inventory.

## 17. Cleanup khi test timeout hoặc bị hủy

JUnit timeout có thể kết thúc test method bằng exception hoặc chạy test trong thread khác tùy API được dùng. Cleanup vẫn cần được gắn với lifecycle, nhưng test phải quản lý các thread do chính nó tạo.

Nguyên tắc:

- Không tạo executor hoặc thread mà không giữ handle để dừng.
- Dùng timeout cho latch, future và network call.
- Khi test thất bại, mở barrier trong cleanup để không giữ worker.
- Gọi shutdown hoặc shutdownNow theo chính sách rồi chờ kết thúc trong thời hạn.
- Nếu thread không dừng, ghi nhận lỗi cleanup và không âm thầm bỏ qua.
- Không dùng daemon thread như cách thay thế cho cleanup.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    Future<Result> result = executor.submit(this::runScenario);
    assertEquals(Result.OK, result.get(5, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(3, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Test executor did not terminate");
    }
}
~~~

Trong test thực tế, nên đưa executor vào ResourceScope để lỗi assertion và các tài nguyên khác cùng được quản lý. Nếu awaitTermination thất bại, vẫn cần tiếp tục đóng các resource còn lại và báo lỗi.

## 18. Giới hạn của cleanup trong Java và cơ chế thu hồi bên ngoài

Java chỉ có thể chạy cleanup khi process còn cơ hội thực thi. Các tình huống sau có thể bỏ qua finally, AutoCloseable.close(), JUnit callback và shutdown hook:

- Process bị kill cưỡng bức.
- JVM crash hoặc lỗi native nghiêm trọng.
- Máy hoặc container host mất điện.
- CI worker bị hủy ngay lập tức.
- Network bị cắt khiến cleanup từ xa không thể hoàn tất.

Vì vậy, fixture tạo tài nguyên bên ngoài cần thêm cơ chế thu hồi:

- Gắn experiment ID, owner và TTL vào resource.
- Lease có thời hạn cho tài nguyên được cấp quyền sử dụng.
- Scheduled janitor chỉ xóa resource đã hết hạn và đúng namespace thử nghiệm.
- Cloud budget/quota và giới hạn số lượng resource.
- Container label để tìm tài nguyên mồ côi.
- Cleanup job độc lập với process chạy test.
- Báo cáo resource không thu hồi được để người vận hành xử lý.

Shutdown hook có thể hỗ trợ cleanup best-effort khi JVM nhận tín hiệu dừng có thể xử lý, nhưng không phải bảo đảm tuyệt đối. Không dựa vào shutdown hook làm cơ chế duy nhất để xóa database, volume hoặc cloud resource.

## 19. Kịch bản reliability test mẫu

Giả sử test cần xác minh checkout phục hồi sau khi payment dependency bị timeout và fault rule luôn được gỡ, kể cả khi assertion thất bại.

### 19.1. Chuẩn bị fixture

- Khởi động database và broker riêng cho experiment.
- Khởi động payment stub/proxy có thể trì hoãn hoặc từ chối request.
- Tạo schema và seed data có ID riêng.
- Tạo executor và client có deadline hữu hạn.
- Đăng ký mọi resource với ResourceScope.

### 19.2. Chạy fault

1. Xác nhận baseline checkout thành công.
2. Bật fault delay cho payment.
3. Chờ barrier xác nhận request đã đến dependency.
4. Gửi request checkout với idempotency key riêng.
5. Xác minh timeout hoặc trạng thái pending theo hợp đồng.
6. Gỡ fault và gửi lại cùng key.
7. Xác minh kết quả nhất quán, không tạo giao dịch trùng.

### 19.3. Cleanup và bằng chứng

1. Dừng phát request mới.
2. Mở barrier để giải phóng thread đang chờ.
3. Gỡ mọi fault rule còn hoạt động.
4. Đóng client và executor.
5. Thu thập log, trace, transaction ID và kết quả đối soát.
6. Dừng broker/database/proxy.
7. Xóa resource thử thuộc experiment ID.
8. Xác minh inventory không còn resource tạm.

### 19.4. Tiêu chí đạt

- Fault được xác nhận đang hoạt động trước khi kiểm tra hành vi lỗi.
- Request lỗi hoặc pending theo đúng hợp đồng.
- Retry cùng idempotency key không tạo side effect trùng.
- Cleanup được gọi khi assertion pass và khi assertion fail.
- Một lỗi cleanup không ngăn đóng các resource còn lại.
- Setup lỗi giữa chừng thu hồi mọi resource đã đăng ký.
- Không còn fault rule, thread, container, network hoặc dữ liệu tạm ngoài chính sách retention.
- Báo cáo lưu được lỗi test chính và suppressed cleanup exception nếu có.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cleanup đặt ở cuối test | Assertion fail làm bỏ qua cleanup | Dùng try-with-resources hoặc AfterEach |
| Đăng ký tài nguyên sau khi tạo hết | Setup fail giữa chừng để sót resource | Đăng ký ngay sau mỗi lần tạo |
| Factory tạo dở rồi ném lỗi mà không tự dọn | Caller không có handle để cleanup | Factory phải exception-safe |
| Một close lỗi làm dừng toàn bộ teardown | Resource phía sau còn chạy | Đóng tất cả và gom suppressed exception |
| Bắt rồi bỏ qua cleanup exception | CI không phát hiện resource leak | Báo cleanup failure trong test result |
| Dùng fixture static cho test song song | Test đóng tài nguyên của nhau | Cô lập fixture theo method/experiment |
| Fault rule không được gỡ | Lần test sau bị nhiễu | Quản lý fault bằng AutoCloseable scope |
| Dùng sleep để canh fault | Test flaky và khó tái lập | Dùng latch, barrier hoặc test hook |
| Chỉ kiểm tra close đã gọi | Resource bên ngoài có thể vẫn tồn tại | Kiểm tra trạng thái thực qua runtime/API |
| Tin shutdown hook luôn chạy | Resource mồ côi khi process bị kill | TTL, lease và janitor độc lập |

## 21. Checklist trước khi kết luận

- [ ] Mỗi fixture có owner và phạm vi tài nguyên rõ ràng.
- [ ] Fixture triển khai AutoCloseable hoặc dùng lifecycle manager phù hợp.
- [ ] Test dùng try-with-resources hoặc JUnit teardown để cleanup khi assertion thất bại.
- [ ] Tài nguyên được đăng ký ngay sau khi tạo.
- [ ] Factory tự thu hồi tài nguyên tạo dở nếu setup thất bại.
- [ ] Cleanup đóng theo thứ tự ngược với thứ tự tạo.
- [ ] Một cleanup failure không ngăn đóng các resource còn lại.
- [ ] Lỗi cleanup được báo cáo và không che lỗi test ban đầu.
- [ ] Cleanup có thể chạy lặp và chỉ tác động resource thuộc experiment.
- [ ] Fault injection có ID, phạm vi, xác nhận hoạt động và thao tác gỡ.
- [ ] Thread, executor, socket và connection đều có deadline/close.
- [ ] TempDir, JUnit extension hoặc Testcontainers được dùng đúng lifecycle.
- [ ] Đã thử assertion failure, exception và setup failure giữa chừng.
- [ ] Đã xác minh trạng thái thực của container, queue, volume và cloud resource.
- [ ] Có TTL/lease/janitor cho trường hợp JVM hoặc máy dừng đột ngột.
- [ ] Log, metrics, trace và dữ liệu đối soát được lưu trước khi xóa artifact.

Fixture gây lỗi giúp reliability test tái hiện sự cố có kiểm soát; cleanup đáng tin cậy giữ cho mỗi lần chạy độc lập và không để tài nguyên thử tích tụ. Try-with-resources cùng AutoCloseable phù hợp với phạm vi test, JUnit lifecycle hỗ trợ fixture dùng chung trong test class, còn extension có thể quản lý tài nguyên theo scope. Để xử lý setup thất bại và cleanup nhiều bước, cần đăng ký tài nguyên ngay khi tạo, đóng theo thứ tự ngược và giữ lại mọi lỗi teardown. Với process bị kill hoặc máy mất điện, cần TTL, lease và janitor bên ngoài vì Java không thể bảo đảm callback cleanup sẽ chạy trong mọi tình huống.
