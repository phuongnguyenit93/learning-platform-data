# Xây dựng ResourceScope với rollback khi cấp phát thất bại

Một ứng dụng thường phải tạo nhiều tài nguyên trước khi có thể phục vụ công việc: kết nối database, statement, cache, socket, thread pool, listener và các bộ đệm. Nếu bước thứ tư thất bại sau khi ba tài nguyên đầu đã được tạo, ứng dụng phải đóng những tài nguyên đó theo đúng thứ tự và giữ lại lỗi khởi tạo ban đầu.

`ResourceScope` là một đối tượng quản lý vòng đời của một nhóm tài nguyên. Mỗi lần cấp phát thành công, scope nhận quyền sở hữu tài nguyên và đăng ký hành động đóng. Khi một lần cấp phát thất bại, scope thực hiện rollback các tài nguyên đã nhận theo thứ tự ngược với thứ tự cấp phát. Khi công việc kết thúc bình thường, cùng scope đó thực hiện cleanup như một khối `try-with-resources`.

Bài thực hành xây dựng một `ResourceScope` bằng Java, kiểm tra thứ tự cleanup, xử lý lỗi đóng tài nguyên và áp dụng scope vào startup của ứng dụng.

## 1. Mục tiêu và hợp đồng của ResourceScope

Một ResourceScope cần bảo đảm các hành vi sau:

1. Nhận quyền sở hữu một tài nguyên sau khi factory tạo thành công.
2. Ghi nhận tài nguyên ngay sau khi cấp phát để không bỏ sót cleanup.
3. Đóng tài nguyên theo thứ tự LIFO: tài nguyên được tạo sau được đóng trước.
4. Khi một lần cấp phát thất bại, rollback toàn bộ tài nguyên đã đăng ký.
5. Giữ lỗi cấp phát làm lỗi chính; lỗi cleanup được đính kèm để phục vụ điều tra.
6. Tiếp tục thử đóng các tài nguyên còn lại nếu một thao tác đóng thông thường thất bại.
7. Không đóng lặp lại khi gọi close nhiều lần.
8. Từ chối cấp phát mới sau khi scope đã đóng hoặc rollback.

Hợp đồng sở hữu phải rõ ràng: sau khi `acquire()` trả về thành công, ResourceScope chịu trách nhiệm đóng tài nguyên. Code gọi có thể sử dụng tài nguyên nhưng không tự đóng nó trước khi scope kết thúc. Nếu một tài nguyên được đóng thủ công rồi scope lại đóng lần nữa, kết quả phụ thuộc vào khả năng idempotent của lớp tài nguyên; vì vậy hãy để một nơi quản lý vòng đời chịu trách nhiệm đóng.

ResourceScope trong bài này được thiết kế cho một luồng điều phối sở hữu scope. Không chia sẻ cùng một instance cho nhiều thread cấp phát hoặc đóng đồng thời. Nếu công việc bất đồng bộ cần tài nguyên, hãy xác định rõ thời điểm hoàn tất và đóng scope sau khi các tác vụ đó đã dừng.

## 2. Vì sao cần rollback theo scope

Giả sử startup có chuỗi cấp phát:

1. Tạo connection pool.
2. Tạo cache phụ thuộc vào database.
3. Tạo message consumer dùng cache và database.
4. Mở HTTP listener để nhận request.

Nếu bước thứ tư không bind được cổng, ba tài nguyên trước đó phải được thu hồi. Thứ tự đóng nên là:

1. Đóng message consumer để nó ngừng nhận công việc.
2. Đóng cache để giải phóng các tài nguyên và tham chiếu của cache.
3. Đóng connection pool sau khi các thành phần phụ thuộc đã dừng.

Đây chính là thứ tự LIFO. Nếu đóng pool trước consumer, consumer có thể vẫn đang dùng connection và cleanup sẽ lỗi hoặc treo.

Sơ đồ vòng đời:

~~~mermaid
flowchart TD
    A[NEW] --> B[Acquire resource 1]
    B --> C[Acquire resource 2]
    C --> D[Acquire resource 3]
    D --> E{Acquire tiếp theo thành công?}
    E -->|Có| F[Tiếp tục khởi tạo]
    F --> G[READY hoặc hoàn tất công việc]
    E -->|Không| H[Giữ lỗi cấp phát làm lỗi chính]
    H --> I[Đóng resource 3]
    I --> J[Đóng resource 2]
    J --> K[Đóng resource 1]
    K --> L[Đánh dấu scope đã đóng]
~~~

Một scope biến danh sách cleanup rời rạc thành một hợp đồng vòng đời có thể kiểm tra. Mỗi tài nguyên được đăng ký một lần tại nơi nó được tạo, thay vì phải nhớ đóng ở nhiều nhánh `if/else` hoặc `catch/finally`.

## 3. Cấu trúc dữ liệu và API

Ta cần một cấu trúc có thể thêm tài nguyên ở đầu và lấy ra từ đầu. `Deque` phù hợp vì `push()` thêm vào đầu và `pop()` lấy phần tử mới nhất.

API chính:

| Thành phần | Trách nhiệm |
|---|---|
| `ResourceFactory<T>` | Tạo một tài nguyên; có thể ném exception |
| `acquire(factory)` | Tạo tài nguyên và đăng ký quyền sở hữu |
| `ensureOpen()` | Ngăn sử dụng scope đã đóng |
| `rollback(primaryFailure)` | Đóng tài nguyên đã đăng ký và giữ lỗi cấp phát |
| `close()` | Cleanup toàn bộ tài nguyên theo LIFO |

Factory nhận trách nhiệm tạo ra một tài nguyên hoàn chỉnh. Nếu factory chỉ tạo được một phần rồi thất bại trước khi trả về, factory phải tự thu hồi phần cấp phát dở dang đó. ResourceScope chỉ quản lý được những tài nguyên đã được trả về thành công và ghi nhận vào scope.

## 4. Cài đặt ResourceScope

Tạo file `ResourceScope.java`:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;

public final class ResourceScope implements AutoCloseable {

    @FunctionalInterface
    public interface ResourceFactory<T extends AutoCloseable> {
        T create() throws Exception;
    }

    private final Deque<AutoCloseable> resources = new ArrayDeque<>();
    private boolean closed;

    public <T extends AutoCloseable> T acquire(
            ResourceFactory<T> factory) throws Exception {

        Objects.requireNonNull(factory, "factory");
        ensureOpen();

        final T resource;
        try {
            resource = Objects.requireNonNull(
                    factory.create(),
                    "factory returned null");
        } catch (Exception | Error allocationFailure) {
            rollback(allocationFailure);
            throw allocationFailure;
        }

        try {
            resources.push(resource);
            return resource;
        } catch (RuntimeException | Error registrationFailure) {
            closeOne(resource, registrationFailure);
            rollback(registrationFailure);
            throw registrationFailure;
        }
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("ResourceScope is closed");
        }
    }

    private void rollback(Throwable primaryFailure) {
        try {
            close();
        } catch (Throwable cleanupFailure) {
            if (cleanupFailure != primaryFailure) {
                primaryFailure.addSuppressed(cleanupFailure);
            }
        }
    }

    private void closeOne(
            AutoCloseable resource,
            Throwable primaryFailure) {

        try {
            resource.close();
        } catch (Throwable cleanupFailure) {
            if (cleanupFailure != primaryFailure) {
                primaryFailure.addSuppressed(cleanupFailure);
            }
        }
    }

    @Override
    public void close() throws Exception {
        if (closed) {
            return;
        }

        // Đánh dấu trước khi gọi cleanup để ngăn cấp phát mới trong lúc đóng.
        closed = true;

        Throwable firstFailure = null;
        while (!resources.isEmpty()) {
            AutoCloseable resource = resources.pop();

            try {
                resource.close();
            } catch (Throwable closeFailure) {
                if (firstFailure == null) {
                    firstFailure = closeFailure;
                } else if (firstFailure != closeFailure) {
                    firstFailure.addSuppressed(closeFailure);
                }
            }
        }

        if (firstFailure != null) {
            if (firstFailure instanceof Exception) {
                throw (Exception) firstFailure;
            }
            if (firstFailure instanceof Error) {
                throw (Error) firstFailure;
            }
            throw new AssertionError("Unexpected throwable type", firstFailure);
        }
    }
}
~~~

Các quyết định quan trọng trong đoạn code:

- `ArrayDeque` lưu tài nguyên theo thứ tự đăng ký. `push()` và `pop()` bảo đảm cleanup theo LIFO.
- `acquire()` gọi factory trước, sau đó mới đăng ký tài nguyên. Không đưa một tài nguyên chưa tạo xong vào scope.
- Nếu factory ném exception hoặc error, `rollback()` gọi `close()` để thu hồi mọi tài nguyên đã đăng ký.
- Nếu việc ghi tài nguyên mới vào stack thất bại, scope thử đóng ngay tài nguyên vừa tạo rồi rollback các tài nguyên cũ.
- `close()` đánh dấu scope đã đóng trước khi gọi các hàm close. Điều này ngăn factory hoặc callback tái sử dụng scope trong quá trình cleanup.
- `close()` tiếp tục đóng các tài nguyên còn lại khi một `close()` khác ném throwable. Lỗi đầu tiên được giữ lại; các lỗi tiếp theo được thêm bằng `addSuppressed()`.
- `rollback()` giữ nguyên lỗi cấp phát làm lỗi chính. Lỗi cleanup không che mất nguyên nhân khiến startup thất bại.

Việc bắt `Throwable` ở đường cleanup chỉ nhằm hoàn tất các lần thử đóng còn lại rồi ném lại lỗi đầu tiên. Nó không biến lỗi nghiêm trọng thành thành công và không bỏ qua lỗi đó.

`close()` là idempotent ở cấp scope: lần gọi đầu lấy toàn bộ tài nguyên khỏi stack và thử đóng chúng; lần gọi sau không thực hiện cleanup lần nữa. Một tài nguyên có lỗi khi đóng cũng không được tự động thử lại. Nếu tài nguyên cần quy trình phục hồi riêng, hãy triển khai quy trình đó ở lớp quản lý tài nguyên tương ứng.

## 5. Dùng scope trong một khối công việc

Với công việc có thời hạn rõ ràng, `try-with-resources` là cách sử dụng tự nhiên:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class UserRepository {
    private final DataSource dataSource;

    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int countActiveUsers() throws Exception {
        try (ResourceScope scope = new ResourceScope()) {
            Connection connection = scope.acquire(
                    dataSource::getConnection);

            PreparedStatement statement = scope.acquire(
                    () -> connection.prepareStatement(
                            "select count(*) from users where active = ?"));

            statement.setBoolean(1, true);

            ResultSet resultSet = scope.acquire(
                    statement::executeQuery);

            if (!resultSet.next()) {
                throw new IllegalStateException("count query returned no row");
            }

            return resultSet.getInt(1);
        }
    }
}
~~~

Các tài nguyên được tạo theo thứ tự connection, statement, result set. Khi rời khỏi khối, scope đóng result set, statement rồi connection.

Nếu `executeQuery()` thất bại, `acquire()` kích hoạt rollback. Statement và connection đã đăng ký được đóng ngay. Khi khối `try-with-resources` kết thúc, Java gọi `scope.close()` thêm lần nữa; lần gọi này an toàn vì scope đã đóng.

Trong code thực tế, có thể dùng try-with-resources trực tiếp cho một số tài nguyên đơn lẻ. ResourceScope hữu ích khi một thao tác cần nhiều tài nguyên có quan hệ phụ thuộc và muốn tập trung thứ tự cleanup ở một nơi.

## 6. Rollback khi factory cấp phát thất bại

Tạo một ví dụ giả lập để quan sát thứ tự đóng. Tài nguyên ghi tên của nó vào danh sách khi được đóng:

~~~java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public final class ResourceScopeDemo {

    private static AutoCloseable named(
            String name,
            List<String> closedOrder) {

        return () -> closedOrder.add(name);
    }

    public static void main(String[] args) {
        List<String> closedOrder = new ArrayList<>();

        try (ResourceScope scope = new ResourceScope()) {
            scope.acquire(() -> named("database-pool", closedOrder));
            scope.acquire(() -> named("cache", closedOrder));

            scope.acquire(() -> {
                throw new IOException("listener bind failed");
            });
        } catch (Exception failure) {
            System.out.println("Startup failed: " + failure.getMessage());
        }

        System.out.println(closedOrder);
        // [cache, database-pool]
    }
}
~~~

Factory của listener ném `IOException`. Scope lập tức rollback các tài nguyên đã được đăng ký trước đó. Kết quả cho thấy cache được đóng trước database pool, đúng thứ tự phụ thuộc.

Điểm cần chú ý là factory lỗi chưa trả về một tài nguyên. Do đó ResourceScope không thể tự đóng phần cấp phát nội bộ mà factory đã thực hiện trước khi ném lỗi. Factory phải tự bảo vệ phần đó.

Ví dụ tạo socket và thực hiện handshake:

~~~java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;

static Socket createConnectedSocket(
        String host,
        int port,
        int timeoutMillis) throws IOException {

    Socket socket = new Socket();

    try {
        socket.connect(
                new InetSocketAddress(host, port),
                timeoutMillis);
        return socket;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            socket.close();
        } catch (IOException cleanupFailure) {
            if (cleanupFailure != failure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}
~~~

Nếu connect thất bại, factory tự đóng socket trước khi ném lỗi. Khi factory trả socket thành công, ResourceScope mới nhận quyền sở hữu và chịu trách nhiệm đóng nó về sau.

## 7. Giữ lỗi cấp phát và lỗi cleanup

Trong startup thất bại, lỗi cấp phát thường là nguyên nhân cần điều tra. Cleanup có thể phát sinh thêm lỗi, nhưng không nên thay thế lỗi ban đầu.

Ví dụ:

- Tạo connection pool thành công.
- Tạo cache thành công.
- Tạo listener thất bại do cổng đã được sử dụng.
- Đóng cache cũng thất bại.
- Đóng connection pool thành công.

Kết quả mong muốn:

- Exception chính: lỗi bind listener.
- Suppressed exception: lỗi đóng cache.
- Connection pool vẫn được thử đóng dù cache cleanup thất bại.

ResourceScope thực hiện việc này bằng `addSuppressed()`. Nếu nhiều tài nguyên cùng lỗi khi đóng, lỗi đóng đầu tiên được ném ra từ `close()` và các lỗi đóng sau được đính kèm vào nó. Khi rollback do lỗi cấp phát, exception tổng hợp đó lại được đính kèm vào lỗi cấp phát ban đầu.

Ví dụ kiểm tra:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ResourceScopeTest {

    @Test
    void keepsAllocationFailureAndSuppressesCleanupFailure() {
        List<String> closed = new ArrayList<>();

        IOException failure = assertThrows(
                IOException.class,
                () -> {
                    ResourceScope scope = new ResourceScope();
                    scope.acquire(() -> () -> {
                        closed.add("database");
                        throw new IOException("database close failed");
                    });
                    scope.acquire(() -> {
                        throw new IOException("cache allocation failed");
                    });
                });

        assertEquals("cache allocation failed", failure.getMessage());
        assertEquals(List.of("database"), closed);
        assertEquals(1, failure.getSuppressed().length);
        assertEquals(
                "database close failed",
                failure.getSuppressed()[0].getMessage());
    }
}
~~~

Test này xác nhận lỗi cấp phát vẫn là lỗi chính, tài nguyên trước đó được thử đóng và lỗi cleanup được giữ lại. Trong dự án, nên bổ sung assertion cho loại exception, thứ tự đóng và số lần gọi close.

## 8. Quản lý tài nguyên sống lâu trong startup ứng dụng

Một scope dùng trong `try-with-resources` sẽ đóng khi rời khỏi khối. Với tài nguyên cần tồn tại suốt thời gian ứng dụng phục vụ, startup phải chuyển quyền sở hữu scope cho đối tượng quản lý vòng đời của ứng dụng.

Ví dụ sau minh họa mẫu chuyển quyền sở hữu:

~~~java
public final class ApplicationRuntime implements AutoCloseable {
    private final ResourceScope resources;

    public ApplicationRuntime(ResourceScope resources) {
        this.resources = resources;
    }

    @Override
    public void close() throws Exception {
        resources.close();
    }
}

public final class ApplicationBootstrap {

    public ApplicationRuntime start() throws Exception {
        ResourceScope scope = new ResourceScope();

        try {
            DataSourceHandle database = scope.acquire(
                    this::createDatabase);

            CacheHandle cache = scope.acquire(
                    () -> createCache(database));

            ConsumerHandle consumer = scope.acquire(
                    () -> createConsumer(database, cache));

            HttpListener listener = scope.acquire(
                    () -> createListener(consumer));

            listener.start();

            // ApplicationRuntime nhận quyền đóng scope khi shutdown.
            return new ApplicationRuntime(scope);

        } catch (Exception | Error startupFailure) {
            try {
                scope.close();
            } catch (Throwable cleanupFailure) {
                if (cleanupFailure != startupFailure) {
                    startupFailure.addSuppressed(cleanupFailure);
                }
            }
            throw startupFailure;
        }
    }

    private DataSourceHandle createDatabase() throws Exception {
        throw new UnsupportedOperationException("implementation omitted");
    }

    private CacheHandle createCache(DataSourceHandle database) throws Exception {
        throw new UnsupportedOperationException("implementation omitted");
    }

    private ConsumerHandle createConsumer(
            DataSourceHandle database,
            CacheHandle cache) throws Exception {
        throw new UnsupportedOperationException("implementation omitted");
    }

    private HttpListener createListener(ConsumerHandle consumer) throws Exception {
        throw new UnsupportedOperationException("implementation omitted");
    }
}
~~~

Các lớp `DataSourceHandle`, `CacheHandle`, `ConsumerHandle` và `HttpListener` là kiểu tài nguyên của ứng dụng và cần triển khai `AutoCloseable`.

Khi startup thành công, `ApplicationRuntime` giữ scope. Khi ứng dụng graceful shutdown, runtime gọi `close()` và các tài nguyên được đóng theo thứ tự listener, consumer, cache, database. Nếu bất kỳ bước startup nào thất bại, catch block đóng scope và ném lại lỗi gốc.

Không trả về scope rồi tiếp tục dùng nó ở nhiều nơi mà không xác định owner. Việc chuyển quyền sở hữu phải có một điểm rõ ràng: bootstrap sở hữu trong khi khởi tạo; runtime sở hữu sau khi startup thành công.

## 9. ResourceScope lồng nhau

Một thành phần lớn có thể có scope riêng. Scope cha đăng ký scope con như một tài nguyên:

~~~java
try (ResourceScope applicationScope = new ResourceScope()) {
    ResourceScope messagingScope =
            applicationScope.acquire(ResourceScope::new);

    messagingScope.acquire(this::createConsumerConnection);
    messagingScope.acquire(this::createSubscription);

    ResourceScope httpScope =
            applicationScope.acquire(ResourceScope::new);

    httpScope.acquire(this::createHttpListener);
}
~~~

Khi scope cha đóng, `httpScope` được đóng trước `messagingScope` vì HTTP scope được tạo sau. Mỗi scope con lại đóng tài nguyên nội bộ theo LIFO.

Cách tổ chức này giúp module tự quản lý tài nguyên của nó và giảm việc bootstrap phải biết từng chi tiết cleanup. Tuy nhiên, quan hệ phụ thuộc giữa các module vẫn phải được thể hiện qua thứ tự đăng ký. Nếu HTTP listener cần messaging consumer để dừng đúng cách, hãy xác định thứ tự tạo scope tương ứng.

## 10. Kiểm thử các bất biến của scope

Không chỉ kiểm tra rằng `close()` được gọi. Cần kiểm tra các bất biến quan trọng của vòng đời.

| Tình huống | Kết quả cần xác minh |
|---|---|
| Hai tài nguyên được cấp phát thành công | Đóng theo thứ tự ngược |
| Factory thứ hai ném exception | Tài nguyên thứ nhất được rollback |
| Factory thứ ba lỗi | Tài nguyên thứ hai rồi thứ nhất được đóng |
| Một close ném exception | Các tài nguyên còn lại vẫn được thử đóng |
| Nhiều close cùng lỗi | Lỗi đầu tiên được giữ; lỗi sau là suppressed |
| Factory trả về null | Scope rollback tài nguyên trước đó và báo lỗi |
| Gọi close hai lần | Mỗi tài nguyên chỉ được thử đóng một lần |
| Acquire sau khi scope đóng | Ném IllegalStateException, factory không được gọi |
| Đăng ký thất bại sau khi tạo tài nguyên | Tài nguyên vừa tạo được thử đóng |
| Factory cấp phát một phần rồi lỗi | Factory tự thu hồi phần chưa bàn giao |
| Scope con được đăng ký vào scope cha | Scope con đóng theo vị trí trong thứ tự LIFO |
| Startup thành công | Runtime giữ scope cho tới graceful shutdown |

Ví dụ test thứ tự LIFO:

~~~java
@Test
void closesResourcesInReverseOrder() throws Exception {
    List<String> closed = new ArrayList<>();

    try (ResourceScope scope = new ResourceScope()) {
        scope.acquire(() -> () -> closed.add("first"));
        scope.acquire(() -> () -> closed.add("second"));
        scope.acquire(() -> () -> closed.add("third"));
    }

    assertEquals(
            List.of("third", "second", "first"),
            closed);
}
~~~

Ví dụ test idempotent:

~~~java
@Test
void closeIsIdempotent() throws Exception {
    AtomicInteger closeCount = new AtomicInteger();

    ResourceScope scope = new ResourceScope();
    scope.acquire(() -> closeCount::incrementAndGet);

    scope.close();
    scope.close();

    assertEquals(1, closeCount.get());
}
~~~

Ví dụ test không cho acquire sau close:

~~~java
@Test
void rejectsAcquireAfterClose() throws Exception {
    AtomicBoolean factoryCalled = new AtomicBoolean();
    ResourceScope scope = new ResourceScope();

    scope.close();

    assertThrows(
            IllegalStateException.class,
            () -> scope.acquire(() -> {
                factoryCalled.set(true);
                return () -> { };
            }));

    assertFalse(factoryCalled.get());
}
~~~

Các test này dùng JUnit 5. Hãy đặt chúng trong test source set của module và thay các tài nguyên giả bằng adapter phù hợp nếu cần xác minh timeout hoặc hành vi của thư viện thật.

## 11. Giới hạn và quyết định thiết kế

ResourceScope là công cụ quản lý vòng đời trong tiến trình. Nó không thay thế transaction hoặc cơ chế bù trừ cho tác động bên ngoài.

Ví dụ, nếu startup đã gửi một message ra broker rồi bước tiếp theo thất bại, đóng producer không thu hồi message đã được broker chấp nhận. Nếu đã commit dữ liệu vào database, đóng connection cũng không rollback transaction đã commit. Những trường hợp đó cần transaction, idempotency key hoặc hành động compensation ở cấp nghiệp vụ.

Một số giới hạn cần ghi rõ:

- **Thread confinement:** scope mẫu không thread-safe. Chỉ thread sở hữu được cấp phát và đóng scope.
- **Factory tự cleanup phần dở dang:** scope chỉ nhận resource sau khi factory trả về thành công.
- **Cleanup có thể lỗi:** scope cố gắng đóng mọi resource và báo lỗi tổng hợp; nó không bảo đảm mọi tài nguyên bên ngoài đã được thu hồi.
- **Close không có timeout chung:** từng resource phải có timeout hoặc cơ chế đóng phù hợp nếu close có thể block.
- **Không tái sử dụng scope:** sau rollback hoặc close, tạo scope mới cho lần startup tiếp theo.
- **Không đóng thủ công resource đã giao scope:** nếu cần chuyển quyền sở hữu, hãy bổ sung API transfer/release có hợp đồng rõ ràng thay vì âm thầm bỏ resource khỏi stack.

Nếu một resource cần timeout khi đóng, adapter của resource phải triển khai chính sách đó. Ví dụ, executor cần ngừng nhận task mới, chờ task đang chạy trong một thời hạn, sau đó yêu cầu hủy task còn lại và ghi nhận nếu vẫn chưa kết thúc.

## 12. Quan sát và điều tra rollback

Trong môi trường vận hành, cần biết startup thất bại ở bước nào và cleanup đã thử những gì.

Có thể ghi log có cấu trúc cho các sự kiện:

| Sự kiện | Trường nên ghi |
|---|---|
| Resource acquired | startup attempt ID, resource type, phase, elapsed time |
| Allocation failed | phase, exception type, elapsed time, retry count |
| Rollback started | attempt ID, số resource đã đăng ký |
| Resource close failed | resource type, exception type, close duration |
| Rollback completed | tổng thời gian, số cleanup thành công/thất bại |
| Startup ready | tổng startup duration, các phase duration |

Không đưa password, token, connection string có thông tin xác thực hoặc dữ liệu cá nhân vào log. Dùng tên loại tài nguyên và phase có tập giá trị hữu hạn cho metric. Không dùng attempt ID hoặc exception message làm nhãn metric có cardinality cao.

Một số metric có thể theo dõi:

- `startup_resource_acquisitions_total`: số lần cấp phát thành công theo loại tài nguyên.
- `startup_allocation_failures_total`: số lần cấp phát thất bại theo phase.
- `startup_rollbacks_total`: số lần rollback.
- `startup_rollback_duration_seconds`: thời gian rollback.
- `startup_cleanup_failures_total`: số lần cleanup thất bại theo resource type.

Khi rollback kéo dài, xác định resource nào đang block trong close, dependency nào còn hoạt động và liệu timeout đóng có được cấu hình hay chưa. Khi cleanup thất bại lặp lại, cần kiểm tra adapter resource và điều kiện đóng của thư viện tương ứng.

## 13. Quy trình áp dụng vào một module

Khi thêm ResourceScope vào module quản lý tài nguyên:

1. Liệt kê mọi tài nguyên được tạo trong startup hoặc một thao tác nhiều bước.
2. Vẽ quan hệ phụ thuộc để xác định thứ tự cấp phát và cleanup.
3. Xác định factory nào có thể cấp phát dở dang và bổ sung cleanup nội bộ.
4. Cài đặt `ResourceScope` với `acquire()`, LIFO, idempotent close và xử lý suppressed exception.
5. Chọn một owner duy nhất cho scope trong từng giai đoạn vòng đời.
6. Dùng try-with-resources cho scope ngắn hạn; chuyển ownership cho runtime đối với scope sống lâu.
7. Kiểm thử lỗi ở từng vị trí cấp phát và xác nhận thứ tự rollback.
8. Kiểm thử trường hợp một hoặc nhiều thao tác close thất bại.
9. Ghi nhận thời lượng startup, rollback và loại tài nguyên cleanup lỗi.
10. Đảm bảo scope không bị tái sử dụng sau khi đã đóng.

Khi một bước cấp phát thất bại, ResourceScope phải làm cho trạng thái tài nguyên còn lại có thể dự đoán được: các tài nguyên đã bàn giao được thử đóng theo thứ tự ngược, lỗi cấp phát vẫn được giữ làm nguyên nhân chính và mọi lỗi cleanup đều có thể truy vết. Đó là cơ sở để startup thất bại an toàn và graceful shutdown dùng lại cùng một hợp đồng vòng đời.

