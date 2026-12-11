# Mở, chia sẻ và đóng file, socket, thread pool hoặc connection

Mỗi lần kiểm thử có thể mở file, tạo socket, mượn kết nối cơ sở dữ liệu hoặc khởi chạy thread pool. Đây là những tài nguyên có giới hạn và có trạng thái bên ngoài bộ nhớ của test. Nếu test mở mà không đóng, chia sẻ sai cách hoặc đóng khi thành phần khác vẫn đang sử dụng, suite có thể chậm dần, bị treo, xung đột dữ liệu hoặc cho kết quả không ổn định.

Fixture và resource management xác định ai sở hữu tài nguyên, tài nguyên sống trong bao lâu, được chia sẻ với ai và phải được giải phóng vào thời điểm nào. Một fixture tốt không chỉ chuẩn bị dữ liệu cho test; nó còn bảo đảm mọi tài nguyên đã mở được đóng đúng cách kể cả khi assertion thất bại, test timeout hoặc quá trình chuẩn bị chỉ hoàn thành một phần.

Trong vận hành kiểm thử, cần quản lý nhất quán file handle, socket, thread pool, database connection, browser session, temporary directory và các dịch vụ phụ trợ. Mỗi loại có cách đóng khác nhau, nhưng đều cần quyền sở hữu rõ, phạm vi vòng đời phù hợp, cleanup an toàn và bằng chứng khi có lỗi.

## 1. Vòng đời của một tài nguyên

Một tài nguyên thường trải qua các bước:

1. **Acquire:** mở hoặc lấy tài nguyên từ hệ điều hành, pool hay dịch vụ.
2. **Initialize:** thiết lập trạng thái ban đầu, timeout, quyền hoặc cấu hình.
3. **Use:** thực hiện thao tác kiểm thử.
4. **Quiesce:** ngừng nhận công việc mới và chờ thao tác đang chạy hoàn tất nếu cần.
5. **Release:** đóng, trả về pool, hủy hoặc giải phóng tài nguyên.
6. **Verify:** xác nhận tài nguyên đã được đóng hoặc trả về trạng thái mong muốn.

Không phải tài nguyên nào cũng dùng cùng một thao tác kết thúc. File handle thường được đóng; socket được đóng để kết thúc kết nối; connection mượn từ pool được trả lại pool; thread pool cần ngừng nhận task, chờ task hoàn tất và shutdown; server hoặc container có thể cần stop rồi remove.

Cần phân biệt:

- **Close:** giải phóng một handle hoặc đối tượng đang sở hữu tài nguyên.
- **Shutdown:** ngừng một dịch vụ hoặc bộ thực thi, thường có giai đoạn chờ.
- **Dispose:** giải phóng tài nguyên do một đối tượng quản lý, thường gặp trong .NET.
- **Return to pool:** trả tài nguyên đã mượn về bộ quản lý để tái sử dụng.
- **Rollback/reset:** đưa trạng thái dữ liệu về điểm ban đầu; không thay thế việc đóng connection hoặc file.

Đóng tài nguyên đúng thời điểm giúp tránh file bị khóa, socket chiếm cổng, connection pool cạn, thread còn chạy sau test và dữ liệu bị giữ ở trạng thái không mong muốn.

## 2. Xác định quyền sở hữu và phạm vi chia sẻ

Trước khi mở tài nguyên, cần trả lời ba câu hỏi:

- Thành phần nào tạo hoặc lấy tài nguyên?
- Thành phần nào chịu trách nhiệm đóng hoặc trả tài nguyên?
- Những test hoặc worker nào được phép sử dụng tài nguyên đó?

Nguyên tắc mặc định là **bên tạo hoặc bên nhận quyền sở hữu chịu trách nhiệm giải phóng**. Nếu một fixture tạo socket server, fixture đó phải đóng server. Nếu một test mượn connection từ pool, test phải trả connection về pool. Nếu ứng dụng sở hữu pool dùng chung, test không được đóng toàn bộ pool sau mỗi test.

| Phạm vi | Vòng đời phù hợp | Ví dụ |
|---|---|---|
| Test case | Mở và đóng trong một test | File tạm, socket client, connection riêng |
| Test class | Dùng chung trong các test của lớp | Server giả lập hoặc container dùng chung nếu được cô lập |
| Test module/package | Dùng chung trong một nhóm test | Dataset nền bất biến hoặc service fixture |
| Test session/suite | Dùng trong toàn bộ lần chạy | Thread pool hoặc database container dùng chung có quản lý |
| Process/application | Sống cùng tiến trình | Connection pool, HTTP client dùng chung, telemetry exporter |

Phạm vi càng rộng thì lợi ích tái sử dụng càng cao, nhưng rủi ro chia sẻ trạng thái và xung đột càng lớn. Chỉ mở rộng scope khi tài nguyên an toàn để chia sẻ, có owner rõ và có cơ chế kết thúc chắc chắn.

Không dùng biến global hoặc singleton để giữ tài nguyên tạm mà không có lifecycle manager. Nếu test runner chạy nhiều class song song, tài nguyên global có thể bị một test đóng trong khi test khác vẫn đang dùng.

## 3. Mở tài nguyên an toàn

Việc acquire nên diễn ra gần nơi sử dụng và có xử lý trường hợp khởi tạo thất bại. Tránh mở nhiều tài nguyên rồi mới bắt đầu một khối cleanup ở cuối, vì nếu bước khởi tạo thứ ba thất bại thì hai tài nguyên đầu có thể bị bỏ quên.

Một số nguyên tắc:

- Mở tài nguyên ngay trước khi cần sử dụng.
- Đặt timeout cho thao tác có thể chờ.
- Xác minh cấu hình và trạng thái ngay sau khi mở.
- Nếu khởi tạo nhiều tài nguyên, đăng ký cleanup ngay sau mỗi lần acquire thành công.
- Dùng API quản lý vòng đời có sẵn của ngôn ngữ hoặc framework.
- Không nuốt lỗi khi mở tài nguyên; báo rõ tài nguyên nào không sẵn sàng.
- Không lưu handle vào nơi có vòng đời dài hơn tài nguyên.

Trong Java, try-with-resources bảo đảm các đối tượng AutoCloseable được đóng khi thoát khỏi khối, kể cả khi có exception:

~~~java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String firstLine = reader.readLine();
    assertNotNull(firstLine);
}
~~~

Trong Python, context manager với with cung cấp cơ chế tương tự:

~~~python
from pathlib import Path

with Path("input.txt").open(encoding="utf-8") as stream:
    first_line = stream.readline()
    assert first_line
~~~

Không nên tự quản lý close() bằng nhiều nhánh if nếu ngôn ngữ đã có cơ chế scope-based cleanup. Các cơ chế này làm giảm khả năng quên đóng khi test fail sớm.

## 4. Quản lý file handle và thư mục tạm

File handle có thể giữ khóa trên file, buffer chưa ghi hoặc descriptor của hệ điều hành. Nếu không đóng, test khác có thể không đọc, ghi, đổi tên hoặc xóa được file; số lượng file descriptor cũng có thể cạn sau nhiều lần chạy.

Thực hành phù hợp:

- Dùng đường dẫn tạm dành riêng cho test hoặc worker.
- Chỉ mở ở mode cần thiết: read, write, append hoặc binary.
- Chọn encoding rõ ràng, thường là UTF-8 cho text.
- Dùng context manager hoặc try-with-resources.
- Flush khi cần bảo đảm dữ liệu được đẩy khỏi buffer trước một thao tác phụ thuộc; đóng file vẫn là bước bắt buộc.
- Không để nhiều test cùng ghi vào một file nếu không có cơ chế đồng bộ.
- Dọn thư mục tạm theo owner và phạm vi của test run.
- Tránh ghi đè file cấu hình hoặc fixture dùng chung.

Ví dụ ghi file tạm trong Java:

~~~java
Path file = Files.createTempFile("test-result-", ".txt");

try {
    try (var writer = Files.newBufferedWriter(
            file, StandardCharsets.UTF_8)) {
        writer.write("test evidence");
    }

    try (var reader = Files.newBufferedReader(
            file, StandardCharsets.UTF_8)) {
        assertEquals("test evidence", reader.readLine());
    }
} finally {
    Files.deleteIfExists(file);
}
~~~

File được đóng trước khi xóa, giúp tránh lỗi khóa file trên một số hệ điều hành. Nếu cần giữ file khi test fail để điều tra, hãy dùng policy rõ ràng: upload artifact, đánh dấu preserve và gán thời hạn; không để file tạm nằm lại vô thời hạn.

pytest cung cấp tmp_path để mỗi test có thư mục tạm riêng:

~~~python
def test_write_result(tmp_path):
    result_file = tmp_path / "result.txt"
    result_file.write_text("test evidence", encoding="utf-8")

    assert result_file.read_text(encoding="utf-8") == "test evidence"
~~~

Framework sẽ quản lý vòng đời thư mục tạm theo cấu hình của nó. Nếu test cần lưu bằng chứng sau khi kết thúc, phải copy hoặc upload sang kho artifact trước khi thư mục tạm bị thu hồi.

## 5. Mở, sử dụng và đóng socket

Socket đại diện cho một endpoint giao tiếp mạng. Socket client có thể giữ kết nối đến dịch vụ; socket server có thể chiếm cổng và chờ request. Nếu test không đóng socket, các test sau có thể gặp lỗi bind port, connection leak hoặc tiến trình còn chờ vô hạn.

Các nguyên tắc:

- Dùng địa chỉ loopback cho server giả lập chạy trên cùng máy khi phù hợp.
- Bind cổng 0 để hệ điều hành cấp cổng trống, sau đó đọc cổng thực tế từ socket.
- Đặt connect timeout và read timeout.
- Đóng socket trong mọi nhánh kết thúc.
- Đóng listener server sau khi ngừng nhận request.
- Không dùng cổng cố định trong suite chạy song song nếu không có điều phối.
- Không giả định socket đã đóng chỉ vì test client kết thúc; server, accepted socket và executor phục vụ server có thể còn sống.

Ví dụ Java mở socket client với timeout:

~~~java
try (var socket = new Socket()) {
    socket.connect(
        new InetSocketAddress("127.0.0.1", port),
        2_000
    );
    socket.setSoTimeout(2_000);

    var output = socket.getOutputStream();
    var input = socket.getInputStream();
    output.write("ping\n".getBytes(StandardCharsets.UTF_8));
    output.flush();

    byte[] response = input.readNBytes(4);
    assertEquals("pong", new String(response, StandardCharsets.UTF_8));
}
~~~

Ví dụ giả định server phản hồi đúng bốn byte pong. Trong thực tế, cần xác định framing của giao thức và đọc đủ dữ liệu theo hợp đồng; một lần read không bảo đảm trả về toàn bộ message.

### 5.1. Server giả lập cho integration test

Server test nên bind vào cổng động và có timeout để tránh treo suite:

~~~java
try (var server = new ServerSocket()) {
    server.bind(new InetSocketAddress(
        InetAddress.getLoopbackAddress(), 0
    ));
    server.setSoTimeout(2_000);

    int port = server.getLocalPort();

    try (var client = new Socket(
            InetAddress.getLoopbackAddress(), port);
         var accepted = server.accept()) {
        assertTrue(client.isConnected());
        assertTrue(accepted.isConnected());
    }
}
~~~

Ví dụ này minh họa việc cấp cổng động và đóng socket. Với test có trao đổi dữ liệu, cần thiết kế thứ tự accept/read/write để tránh deadlock. Nếu server chạy trong thread riêng, thread đó cũng phải được dừng và chờ kết thúc trước khi fixture hoàn tất.

## 6. Quản lý database connection và connection pool

Connection là tài nguyên có giới hạn. Nếu test mượn connection nhưng không trả, pool có thể cạn và các test sau bị timeout dù database vẫn hoạt động.

Cần phân biệt hai đối tượng:

- **Connection được mượn:** test hoặc repository lấy từ pool và phải đóng/return sau khi sử dụng.
- **Connection pool:** thành phần sở hữu các connection vật lý; thường sống ở scope application, suite hoặc container và được đóng bởi owner tạo pool.

Khi dùng JDBC, đóng connection lấy từ một pool chuẩn thường trả connection proxy về pool thay vì đóng kết nối vật lý. Không đóng pool sau mỗi test nếu pool được chia sẻ cho cả suite.

Ví dụ:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT status FROM orders WHERE id = ?")) {

    statement.setLong(1, orderId);

    try (ResultSet result = statement.executeQuery()) {
        assertTrue(result.next());
        assertEquals("READY", result.getString("status"));
    }
}
~~~

Connection, PreparedStatement và ResultSet đều được đóng theo thứ tự ngược với thứ tự mở. Với connection từ pool, việc đóng connection trả nó về pool theo hợp đồng của datasource.

### 6.1. Transaction và rollback

Test ghi dữ liệu cần xác định ai quản lý transaction. Có thể dùng transaction test framework, transaction riêng cho test hoặc dữ liệu cô lập theo Run ID. Rollback không thay thế close connection.

Nếu test gọi nhiều service hoặc ghi qua queue, transaction của một connection không thể tự động hoàn tác mọi tác động bên ngoài. Khi đó cần cleanup theo resource inventory, fixture riêng hoặc API reset được thiết kế cho test.

Không chia sẻ một connection đang ở giữa transaction cho nhiều test chạy song song. Connection thường mang trạng thái session như transaction, isolation level, schema, temporary table và session variable. Dùng connection riêng cho từng test hoặc từng worker, trừ khi driver và mô hình sử dụng có bảo đảm khác.

### 6.2. Kiểm soát pool

Pool cần giới hạn số connection, thời gian chờ mượn, idle timeout và lifetime theo đặc tính môi trường. Theo dõi các chỉ số:

- Active connections.
- Idle connections.
- Pending borrowers.
- Connection acquisition latency.
- Timeout và validation failure.
- Connection bị loại bỏ hoặc tái tạo.

Nếu suite chạy song song nhiều worker, tổng số connection có thể vượt quota database dù mỗi pool riêng lẻ có giới hạn hợp lý. Cần tính tổng tải của tất cả process và job.

## 7. Quản lý thread pool và task bất đồng bộ

Thread pool tái sử dụng thread để thực thi task, giảm chi phí tạo thread liên tục. Tuy nhiên, thread pool là tài nguyên sống lâu và có thể giữ JVM hoặc process không thoát nếu không shutdown.

Cần phân biệt:

- **Task:** công việc được gửi vào pool.
- **Executor/thread pool:** thành phần điều phối và quản lý thread.
- **Owner:** fixture hoặc service chịu trách nhiệm shutdown pool.
- **Caller:** test gửi task và nhận kết quả; không nhất thiết là owner của pool.

Khi kết thúc, cần:

1. Ngừng nhận task mới.
2. Chờ task đã gửi hoàn tất trong thời hạn.
3. Nếu quá hạn, gửi yêu cầu hủy hoặc ngắt task theo cơ chế hỗ trợ.
4. Chờ thêm trong khoảng thời gian giới hạn.
5. Ghi nhận task còn chạy hoặc không phản hồi.
6. Bảo toàn trạng thái interrupt của thread nếu bị ngắt trong lúc chờ.

Ví dụ Java:

~~~java
final class ManagedExecutor implements AutoCloseable {
    private final ExecutorService delegate = Executors.newFixedThreadPool(4);

    ExecutorService executor() {
        return delegate;
    }

    @Override
    public void close() throws InterruptedException {
        delegate.shutdown();
        try {
            if (!delegate.awaitTermination(5, TimeUnit.SECONDS)) {
                delegate.shutdownNow();
                if (!delegate.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Executor did not terminate"
                    );
                }
            }
        } catch (InterruptedException interrupted) {
            delegate.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }
}

class ExecutorFixtureTest {
    @Test
    void runsTask() throws Exception {
        try (var managed = new ManagedExecutor()) {
            Future<Integer> result = managed.executor().submit(() -> 2 + 3);
            assertEquals(5, result.get(2, TimeUnit.SECONDS));
        }
    }
}
~~~

shutdownNow() chỉ yêu cầu interrupt các task đang chạy và trả về các task chưa bắt đầu; nó không thể buộc một task bỏ qua interrupt phải dừng. Task nên kiểm tra interrupt hoặc dùng API có khả năng hủy. Nếu task mắc trong I/O, cần timeout ở socket hoặc client thay vì chỉ trông chờ interrupt.

Không tạo thread pool mới cho từng assertion hoặc từng request. Cũng không dùng chung pool toàn cục nếu không có owner chịu trách nhiệm shutdown khi suite kết thúc.

## 8. Chia sẻ tài nguyên giữa các test

Chia sẻ tài nguyên giúp giảm thời gian setup, nhưng cần xác định tài nguyên có thread-safe và có trạng thái biến đổi hay không.

| Tài nguyên | Có thể chia sẻ khi | Cần tránh |
|---|---|---|
| Cấu hình bất biến | Đọc-only, không chứa secret mutable | Sửa config trong lúc test khác đọc |
| HTTP client | Client thread-safe và không giữ session dùng chung ngoài ý muốn | Dùng chung cookie/session của nhiều user |
| Connection pool | Pool được thiết kế thread-safe và giới hạn tải | Chia sẻ cùng một connection đang hoạt động |
| File fixture chỉ đọc | Nội dung bất biến | Ghi vào file nguồn |
| File output | Mỗi test có file riêng hoặc có đồng bộ | Nhiều worker ghi cùng file |
| Socket server | Có thiết kế xử lý nhiều client và cleanup đồng bộ | Một test đóng listener khi test khác còn dùng |
| Thread pool | Owner có scope rõ và task được quản lý | Một test shutdown pool mà test khác còn gửi task |
| Database schema | Có namespace hoặc dữ liệu bất biến | Nhiều test cập nhật cùng bản ghi |

Nếu chia sẻ, hãy ưu tiên tài nguyên bất biến hoặc dịch vụ có hợp đồng thread-safe. Với trạng thái mutable, dùng cô lập theo test hoặc lock có phạm vi hẹp. Lock không nên che giấu thiết kế dữ liệu dùng chung không phù hợp, vì có thể làm suite chậm và phụ thuộc thứ tự.

Một test không nên tự đóng tài nguyên mà nó chỉ mượn. Ví dụ, nếu dataSource được fixture cấp ở scope session, test chỉ đóng Connection đã lấy; nó không gọi dataSource.close() trừ khi chính test là owner của datasource.

## 9. Scope của fixture trong test framework

Fixture cần có scope phù hợp với tuổi thọ của tài nguyên và mức cô lập mong muốn.

Trong pytest, scope thường gồm function, class, module, package và session. Fixture có scope rộng được tạo ít lần hơn nhưng có thể làm trạng thái rò giữa các test. Dùng yield để đặt teardown sau khi test sử dụng xong:

~~~python
import pytest

@pytest.fixture
def output_file(tmp_path):
    path = tmp_path / "result.txt"
    path.write_text("", encoding="utf-8")
    yield path
    # tmp_path do pytest quản lý; xử lý riêng nếu có tài nguyên ngoài thư mục.

def test_write_output(output_file):
    output_file.write_text("done", encoding="utf-8")
    assert output_file.read_text(encoding="utf-8") == "done"
~~~

Fixture có thể phụ thuộc vào fixture khác. pytest sẽ khởi tạo dependency trước và teardown theo thứ tự ngược. Nếu fixture cần mở nhiều tài nguyên và một bước setup thất bại giữa chừng, cần bảo đảm tài nguyên đã mở trước đó được đóng. Có thể dùng context manager hoặc contextlib.ExitStack.

Ví dụ fixture connection pool ở scope session và connection ở scope function:

~~~python
import pytest

@pytest.fixture(scope="session")
def db_pool():
    pool = create_pool()
    try:
        yield pool
    finally:
        pool.closeall()

@pytest.fixture
def db_connection(db_pool):
    connection = db_pool.getconn()
    try:
        yield connection
    finally:
        try:
            connection.rollback()
        except Exception:
            db_pool.discard(connection)  # API minh họa: loại connection không còn an toàn.
            raise
        else:
            db_pool.putconn(connection)
~~~

Tên create_pool, getconn, putconn, discard và closeall đại diện cho API của pool tương ứng; discard là thao tác trừu tượng để loại connection hỏng và cần được ánh xạ sang API thực tế. Nếu rollback thất bại, không trả connection có trạng thái không xác định về pool. Trong dự án thực tế, lỗi loại bỏ connection cũng cần được ghi nhận để không che lỗi test ban đầu; pool cần kiểm tra connection có thể tái sử dụng trước khi trả lại.

Trong JUnit 5, @BeforeEach và @AfterEach phù hợp với tài nguyên theo test; @BeforeAll và @AfterAll phù hợp với tài nguyên theo class. Nếu một tài nguyên chỉ cần trong một test, ưu tiên try-with-resources ngay trong method vì scope và quyền sở hữu được thể hiện rõ.

## 10. Thứ tự khởi tạo và teardown theo dependency

Tài nguyên thường phụ thuộc nhau. Ví dụ, test cần database, ứng dụng cần database, test runner cần ứng dụng và server socket cần executor để xử lý request.

Nếu A cần B để hoạt động, phải tạo B trước A và thường dọn A trước B. Có thể mô tả dependency bằng đồ thị có hướng:

~~~text
Database
   |
   v
Application
   |
   v
HTTP Client / Test
~~~

Một ví dụ khác:

~~~text
Executor
   |
   v
Socket Server
   |
   v
Client Connection
~~~

Trong teardown, đóng client trước, dừng socket server sau đó shutdown executor. Với database và ứng dụng, dừng ứng dụng trước khi đóng database. Nếu đóng dependency nền quá sớm, cleanup của thành phần phía trên có thể thất bại hoặc treo.

Nên khai báo thứ tự phụ thuộc trong fixture thay vì dựa vào thứ tự file hoặc thứ tự test. Khi có nhiều dependency, dùng fixture manager hoặc ExitStack để đăng ký cleanup theo thứ tự acquire.

## 11. Xử lý lỗi trong setup và teardown

Setup có thể thất bại giữa chừng. Ví dụ, test mở file thành công, tạo socket thành công nhưng không thể lấy connection. Nếu chỉ có một teardown ở cuối, cần chắc chắn hai tài nguyên đầu vẫn được giải phóng.

Các nguyên tắc:

- Đăng ký cleanup ngay sau khi acquire thành công.
- Teardown phải chạy cả khi assertion hoặc setup thất bại.
- Cleanup nhiều tài nguyên theo thứ tự ngược.
- Ghi nhận mọi lỗi cleanup, không bỏ qua âm thầm.
- Giữ lỗi chính của test và đính kèm lỗi cleanup thay vì để lỗi cleanup che mất nguyên nhân ban đầu.
- Nếu cleanup không an toàn, dừng thao tác đó và báo trạng thái partial để xử lý tiếp.

Trong Java, try-with-resources tự động đóng tài nguyên và giữ lỗi đóng dưới dạng suppressed exception khi trong thân khối đã có exception chính. Trong Python, context manager cũng bảo đảm __exit__ được gọi khi rời khối, nhưng implementation cần không vô tình nuốt exception.

Khi quản lý nhiều tài nguyên động trong Python, ExitStack giúp đăng ký cleanup theo thứ tự:

~~~python
from contextlib import ExitStack

def run_test_setup():
    with ExitStack() as stack:
        file_handle = stack.enter_context(open("input.txt", encoding="utf-8"))
        socket = stack.enter_context(create_socket_context())
        connection = stack.enter_context(create_connection_context())

        # Sử dụng tài nguyên ở đây.
        # Khi rời khối, chúng được đóng theo thứ tự ngược.
~~~

Các hàm create_socket_context và create_connection_context cần trả về context manager hợp lệ. Nếu API không hỗ trợ context manager, dùng stack.callback(resource.close) ngay sau khi tạo tài nguyên.

## 12. Timeout, cancellation và task còn chạy

Một thao tác chờ không có timeout có thể giữ fixture và tài nguyên vô thời hạn. Mỗi loại thao tác cần timeout phù hợp:

- File lock hoặc thao tác filesystem trên môi trường dùng chung.
- Socket connect và socket read.
- Mượn connection từ pool.
- Query database và transaction.
- Chờ Future hoặc task trong executor.
- Chờ server readiness hoặc process kết thúc.

Timeout cần phản ánh hành vi mong đợi của hệ thống, không chỉ được đặt quá thấp để suite chạy nhanh. Báo cáo nên phân biệt timeout của test, timeout của dependency và timeout của cleanup.

Khi test bị cancel:

1. Ngừng gửi công việc mới.
2. Hủy Future hoặc request nếu API hỗ trợ.
3. Đóng socket và connection theo owner.
4. Chờ thread hoặc process dừng trong giới hạn.
5. Thu thập log và trạng thái task còn chạy.
6. Đánh dấu tài nguyên chưa giải phóng nếu không thể xác minh.

Không giả định interrupt hoặc cancellation token sẽ tự dừng mọi task. Code chạy nền phải hợp tác bằng cách kiểm tra tín hiệu hủy và dùng timeout cho I/O.

## 13. Quản lý process, container và tài nguyên ngoài tiến trình

Một fixture có thể khởi chạy process con, container, browser driver hoặc service giả lập. Các tài nguyên này không tự biến mất chỉ vì test method kết thúc.

Cần ghi nhận process ID, container ID, port, log path và Run ID ngay khi tạo. Khi teardown:

- Ngừng nhận request mới.
- Gửi tín hiệu graceful shutdown.
- Chờ process kết thúc trong thời hạn.
- Thu thập log cuối cùng.
- Gửi force termination nếu chính sách cho phép và graceful shutdown quá hạn.
- Xác minh process/container không còn chạy.
- Xóa volume, network hoặc thư mục tạm thuộc fixture.
- Giữ artifact cần thiết trước khi xóa.

Không dùng lệnh kill theo tên process chung nếu có thể tác động đến process của test run khác. Chỉ dừng process có PID hoặc container ID đã được ghi nhận và xác minh owner.

Browser session cũng cần đóng đúng scope. Nếu mỗi test tạo một browser context, đóng context sau test; nếu driver được tạo riêng, gọi quit/close theo API để dừng cả browser process. Đóng một tab không nhất thiết kết thúc toàn bộ driver.

## 14. Phát hiện resource leak

Resource leak xảy ra khi tài nguyên được mở hoặc mượn nhưng không được giải phóng đúng cách. Dấu hiệu có thể xuất hiện sau nhiều test thay vì ngay tại test gây leak.

Các dấu hiệu thường gặp:

- Số file descriptor hoặc handle tăng dần.
- Connection pool cạn hoặc thời gian mượn connection tăng.
- Cổng TCP bị chiếm hoặc số socket ở trạng thái chờ tăng.
- Thread count tăng qua mỗi suite.
- JVM hoặc process không kết thúc sau khi test hoàn tất.
- Temporary file, directory hoặc container tồn tại sau Run ID.
- Database session hoặc transaction còn mở.
- Test chạy riêng thì pass nhưng chạy cả suite thì timeout.

Có thể theo dõi:

| Tài nguyên | Chỉ số hoặc bằng chứng |
|---|---|
| File | Open handle count, temp directory inventory |
| Socket | Active connection, listener port, TIME_WAIT hoặc established count |
| Thread pool | Active thread, queued task, completed task, termination state |
| Database | Active/idle connection, waiters, open transaction, idle-in-transaction |
| Process/container | PID, container ID, trạng thái và thời gian tồn tại |
| Browser | Session count, driver process và context còn mở |

Đặt baseline trước khi chạy suite và so sánh sau cleanup. Không chỉ dựa vào một snapshot; theo dõi xu hướng qua nhiều lần chạy giúp tìm leak tăng dần.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Mở tài nguyên ở setup nhưng teardown không chạy khi fail | Handle hoặc process bị bỏ lại | Dùng context manager, try-with-resources hoặc fixture yield |
| Một test đóng tài nguyên dùng chung | Test khác lỗi ngẫu nhiên | Xác định owner và tách borrowed resource khỏi owner |
| Dùng connection chung cho nhiều test | Transaction và session state xung đột | Mượn connection riêng từ pool |
| Không đặt timeout cho socket hoặc Future | Test treo và giữ worker | Dùng timeout theo thao tác |
| Shutdown executor trước khi task hoàn tất | Task bị gián đoạn hoặc bỏ dở | Ngừng nhận task, chờ hoàn tất rồi mới force shutdown |
| Dùng cổng cố định | Test song song tranh cổng | Bind port 0 và lấy cổng được cấp |
| Ghi chung một file output | Nội dung ghi đè hoặc xen kẽ | File riêng theo Run ID/test ID |
| Cleanup chỉ chạy khi PASS | Resource leak sau FAIL/CANCELLED | Chạy teardown trong mọi trạng thái |
| Nuốt exception trong cleanup | Không biết tài nguyên còn sót | Ghi cleanup failure và giữ lỗi chính |
| Chia sẻ mutable fixture ở scope session | Test phụ thuộc thứ tự | Dùng dữ liệu bất biến hoặc fixture theo test |
| Đóng pool sau mỗi test dù pool thuộc suite | Các test sau không thể lấy connection | Đóng connection mượn; owner đóng pool ở cuối scope |

## 16. Ví dụ: fixture socket server cho integration test

Giả sử một test cần server TCP cục bộ để xác minh client gửi request và nhận phản hồi. Fixture sở hữu listener; mỗi test tạo client riêng; accepted socket được đóng trong test; listener được đóng khi fixture kết thúc.

~~~java
final class LocalEchoServer implements AutoCloseable {
    private final ServerSocket server;

    LocalEchoServer() throws IOException {
        ServerSocket candidate = new ServerSocket();

        try {
            candidate.bind(new InetSocketAddress(
                InetAddress.getLoopbackAddress(), 0
            ));
            candidate.setSoTimeout(2_000);
            this.server = candidate;
        } catch (IOException failure) {
            try {
                candidate.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    int port() {
        return server.getLocalPort();
    }

    Socket accept() throws IOException {
        return server.accept();
    }

    @Override
    public void close() throws IOException {
        server.close();
    }
}
~~~

Test sử dụng fixture:

~~~java
@Test
void connectsToLocalServer() throws Exception {
    try (var fixture = new LocalEchoServer();
         var client = new Socket()) {

        client.connect(
            new InetSocketAddress(
                InetAddress.getLoopbackAddress(),
                fixture.port()
            ),
            2_000
        );

        try (var accepted = fixture.accept()) {
            assertTrue(client.isConnected());
            assertTrue(accepted.isConnected());
        }
    }
}
~~~

Ví dụ tập trung vào quyền sở hữu và việc đóng listener/client/accepted socket. Nếu server cần xử lý nhiều request hoặc chạy trong thread riêng, fixture phải quản lý thêm executor, task, timeout và shutdown theo đúng thứ tự dependency.

## 17. Checklist quản lý fixture và tài nguyên

~~~markdown
# Fixture and resource lifecycle checklist

## Quyền sở hữu và scope
- [ ] Mỗi tài nguyên có owner rõ ràng
- [ ] Scope của fixture phù hợp vòng đời sử dụng
- [ ] Tài nguyên dùng chung có hợp đồng thread-safe
- [ ] Test chỉ đóng tài nguyên mà nó sở hữu hoặc đã mượn

## Acquire và sử dụng
- [ ] Tài nguyên được mở ngay trước khi cần
- [ ] Timeout và cấu hình được đặt rõ ràng
- [ ] Cleanup được đăng ký ngay sau khi acquire
- [ ] File, socket, connection và executor có ID hoặc log truy vết phù hợp

## Teardown
- [ ] Teardown chạy khi PASS, FAIL, setup failure và CANCELLED
- [ ] Tài nguyên được đóng theo thứ tự dependency ngược
- [ ] Connection được trả về pool
- [ ] Thread pool ngừng nhận task và kết thúc trong thời hạn
- [ ] Process, socket và file tạm được xác minh đã giải phóng

## Chạy song song và chẩn đoán
- [ ] Không chia sẻ mutable state ngoài chủ đích
- [ ] Dữ liệu và file được cô lập theo test/run/worker
- [ ] Có timeout và cancellation cho thao tác chờ
- [ ] Resource leak được theo dõi qua metric hoặc inventory
- [ ] Cleanup failure được ghi nhận, không bị nuốt
~~~

Checklist cần được điều chỉnh theo ngôn ngữ, framework và loại tài nguyên. Với tài nguyên do framework quản lý, cần hiểu rõ framework đóng nó ở scope nào để tránh đóng hai lần hoặc đóng nhầm owner.

## 18. Duy trì chất lượng quản lý tài nguyên trong CI/CD

Resource lifecycle cần được kiểm tra định kỳ trong CI, đặc biệt khi suite chạy song song hoặc sử dụng nhiều dịch vụ tích hợp.

Nên theo dõi:

- Số tài nguyên được mở, đóng và còn tồn tại sau mỗi Run ID.
- Thời gian teardown và tỷ lệ cleanup thành công.
- Connection pool exhaustion và thời gian chờ mượn connection.
- Thread count trước và sau suite.
- Socket và process còn tồn tại sau khi pipeline kết thúc.
- Temporary file hoặc container orphan.
- Số test bị timeout trong teardown.
- Số lỗi do tài nguyên bị đóng sớm hoặc chia sẻ sai scope.

Khi thêm fixture mới, review cả setup và teardown. Khi đổi scope từ function sang session, đánh giá lại thread safety, mutable state và cách xử lý khi một test fail. Khi thêm worker song song, xác minh tài nguyên dùng chung có thể chịu tải và không bị đóng trước khi worker cuối hoàn tất.

Một suite chỉ nên được coi là đã cleanup tốt khi các tài nguyên thuộc scope đã được giải phóng hoặc được giữ lại theo policy có owner và expiry. Kết quả test và kết quả cleanup cần được báo cáo riêng để người vận hành biết lỗi thuộc hành vi sản phẩm hay vòng đời tài nguyên kiểm thử.

## 19. Nguyên tắc cần duy trì

Quản lý file, socket, thread pool và connection xoay quanh quyền sở hữu, scope và thứ tự vòng đời. Tài nguyên được tạo ở đâu cần có owner giải phóng ở đó; tài nguyên được mượn từ pool cần được trả lại; tài nguyên dùng chung chỉ được chia sẻ khi hợp đồng thread-safe và trạng thái được kiểm soát.

Fixture nên đăng ký cleanup ngay sau khi acquire, dùng cơ chế tự động của ngôn ngữ, đặt timeout cho thao tác chờ và xử lý được cả setup failure, assertion failure lẫn cancellation. Khi có nhiều dependency, khởi tạo theo thứ tự từ nền đến phần sử dụng và teardown theo thứ tự ngược. Cleanup cần ghi nhận lỗi thay vì bỏ qua âm thầm.

Chuỗi kiểm soát cần được duy trì từ **fixture setup → acquire resource → initialize → use → quiesce → close/return/shutdown → verify → report**. Khi chuỗi này rõ ràng và được áp dụng nhất quán, test suite sẽ ít rò rỉ tài nguyên, chạy song song ổn định hơn và dễ điều tra khi một test thất bại.

