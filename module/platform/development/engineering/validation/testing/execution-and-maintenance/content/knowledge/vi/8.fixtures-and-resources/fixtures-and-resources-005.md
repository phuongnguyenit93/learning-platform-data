# Quản lý tài nguyên bằng try-with-resources và cơ chế vòng đời test

Một test có thể tạo hoặc sử dụng nhiều tài nguyên bên ngoài bộ nhớ của tiến trình: file, thư mục tạm, kết nối database, statement, result set, socket, HTTP response, browser session, container, process hoặc khóa đồng bộ. Những tài nguyên này thường cần được đóng, giải phóng hoặc xóa sau khi sử dụng. Nếu cleanup bị bỏ sót khi test thất bại, chạy timeout hoặc khởi tạo dở dang, các lần chạy sau có thể bị ảnh hưởng bởi file còn sót, kết nối cạn kiệt, cổng bị chiếm hoặc dữ liệu dùng chung chưa được hoàn nguyên.

Quản lý tài nguyên tốt cần xác định rõ **ai sở hữu tài nguyên, tài nguyên tồn tại trong phạm vi nào, ai chịu trách nhiệm giải phóng và điều gì xảy ra nếu bước khởi tạo hoặc cleanup thất bại**. Trong Java, `try-with-resources` hỗ trợ đóng tự động các đối tượng triển khai `AutoCloseable`. Ở cấp test, fixture và lifecycle hook của framework giúp chuẩn bị, chia sẻ và dọn dẹp tài nguyên theo từng test, class hoặc suite. Hai cơ chế này phối hợp với nhau để test có thể chạy lặp lại, độc lập và an toàn hơn.

## 1. Phân biệt fixture, resource và test lifecycle

Ba khái niệm liên quan nhưng không hoàn toàn giống nhau:

- **Fixture** là trạng thái hoặc dữ liệu chuẩn bị để test chạy, ví dụ tài khoản, đơn hàng, cấu hình, thư mục dữ liệu hoặc server thử nghiệm.
- **Resource** là đối tượng hoặc tài nguyên có vòng đời cần được quản lý, ví dụ `Connection`, `InputStream`, `WebDriver`, container, process hoặc file handle.
- **Test lifecycle** là chuỗi giai đoạn do test framework điều phối, thường gồm chuẩn bị, thực thi, xác minh và dọn dẹp.

Một fixture có thể sở hữu nhiều resource. Ví dụ fixture `OrderTestContext` tạo database connection, test customer và một HTTP client. Khi fixture kết thúc, nó cần đóng client, trả connection và xóa dữ liệu test theo đúng quyền sở hữu.

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Fixture | Test cần trạng thái ban đầu nào? | Một đơn hàng `PENDING` với một sản phẩm |
| Resource | Tài nguyên nào phải đóng hoặc giải phóng? | JDBC connection, file stream, browser |
| Lifecycle | Khi nào setup và teardown được gọi? | Trước và sau mỗi test hoặc một lần cho cả class |
| Owner | Thành phần nào chịu trách nhiệm kết thúc vòng đời? | Test method, fixture object hoặc framework extension |

Không phải mọi fixture đều cần `close()`. Một object dữ liệu thuần trong bộ nhớ có thể không cần cleanup đặc biệt. Ngược lại, một resource như connection cần được đóng ngay cả khi assertion thất bại.

## 2. Vì sao cleanup phải được bảo đảm trong mọi đường thoát?

Test không phải lúc nào cũng kết thúc bình thường. Nó có thể ném exception, assertion thất bại, timeout, bị hủy hoặc gặp lỗi trong chính bước chuẩn bị. Nếu cleanup chỉ được đặt ở cuối test, các đường thoát sớm sẽ bỏ qua nó.

Ví dụ cách viết dễ gây rò rỉ:

```java
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(sql);
ResultSet result = statement.executeQuery();

assertTrue(result.next());

result.close();
statement.close();
connection.close();
```

Nếu `executeQuery()` hoặc `assertTrue()` ném exception, những lệnh `close()` phía dưới có thể không được chạy. Connection có thể bị giữ lại trong pool và làm các test sau hết connection.

Cleanup cần được đặt trong cơ chế đảm bảo chạy khi luồng điều khiển rời khỏi phạm vi sở hữu tài nguyên, kể cả khi thân test có lỗi. Với Java, `try-with-resources` là lựa chọn ưu tiên cho resource triển khai `AutoCloseable`. Với tài nguyên được quản lý ở phạm vi test/class/suite, dùng lifecycle hook hoặc extension của framework và bảo đảm teardown xử lý cả trường hợp setup chỉ hoàn thành một phần.

## 3. Cơ chế try-with-resources trong Java

`try-with-resources` cho phép khai báo một hoặc nhiều resource trong phần đầu của câu lệnh `try`. Khi rời khỏi khối `try`, Java tự gọi `close()` trên các resource đã được khởi tạo thành công.

Ví dụ với JDBC:

```java
@Test
void findsAnExistingOrder() throws SQLException {
    String sql = "select id, status from orders where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, knownOrderId);

        try (ResultSet result = statement.executeQuery()) {
            assertTrue(result.next());
            assertEquals("PENDING", result.getString("status"));
        }
    }
}
```

Ở ví dụ này, `ResultSet` được đóng khi khối trong kết thúc; sau đó `PreparedStatement` và `Connection` được đóng khi khối ngoài kết thúc. Việc đóng vẫn diễn ra nếu assertion hoặc thao tác JDBC ném exception.

### Điều kiện sử dụng

Resource khai báo trong `try-with-resources` phải triển khai `AutoCloseable` hoặc một kiểu con như `Closeable`. Phương thức `close()` được gọi tự động khi khối kết thúc. Với đối tượng được tạo từ trước, các phiên bản Java hiện đại cho phép dùng biến resource effectively final trong phần khai báo resource:

```java
Connection connection = dataSource.getConnection();

try (connection) {
    runQuery(connection);
}
```

Nếu dự án dùng phiên bản Java cũ hơn, có thể khai báo resource trực tiếp trong phần đầu `try` hoặc gán cho biến final phù hợp.

### Thứ tự đóng resource

Nếu khai báo nhiều resource trong cùng một `try-with-resources`, Java đóng chúng theo thứ tự ngược với thứ tự khởi tạo. Resource được tạo sau cùng sẽ được đóng trước. Điều này phù hợp với quan hệ phụ thuộc: `ResultSet` phụ thuộc `Statement`, còn `Statement` phụ thuộc `Connection`.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet result = statement.executeQuery()) {
    // Đọc kết quả
}
// Đóng theo thứ tự: result, statement, connection
```

Khi resource thứ hai hoặc thứ ba khởi tạo thất bại, các resource đã khởi tạo thành công trước đó vẫn được đóng. Vì vậy, khai báo theo thứ tự sở hữu và phụ thuộc giúp vòng đời dễ hiểu hơn.

## 4. Xử lý exception trong thân test và khi đóng resource

Một tình huống quan trọng là cả thao tác trong `try` và `close()` đều ném exception. Với `try-with-resources`, exception phát sinh trong thân `try` được giữ làm exception chính; exception phát sinh khi đóng resource được gắn vào dưới dạng *suppressed exception*. Điều này giúp giữ lại nguyên nhân ban đầu mà vẫn không làm mất lỗi cleanup.

Ví dụ cách kiểm tra suppressed exception:

```java
try (AutoCloseable resource = () -> {
    throw new IllegalStateException("close failed");
}) {
    throw new RuntimeException("test operation failed");
} catch (RuntimeException error) {
    assertEquals("test operation failed", error.getMessage());
    assertEquals(1, error.getSuppressed().length);
    assertEquals("close failed", error.getSuppressed()[0].getMessage());
}
```

Khi điều tra test failure, không chỉ xem exception chính. Cần kiểm tra suppressed exception vì nó có thể chỉ ra connection không đóng được, file handle còn mở hoặc container không được dừng.

Nếu thân test không ném exception nhưng `close()` thất bại, lỗi đóng resource có thể trở thành exception được ném ra. Điều này thường đúng vì cleanup thất bại cũng là vấn đề cần phát hiện, thay vì âm thầm bỏ qua.

Không nên bắt mọi exception từ `close()` rồi bỏ qua. Nếu cleanup là best-effort, hãy ghi nhận lỗi với resource ID, run ID và hậu quả; nếu cleanup bắt buộc để bảo đảm cô lập, test hoặc job cần được đánh dấu thất bại phù hợp.

## 5. Quản lý nhiều resource có quan hệ phụ thuộc

Khi một test dùng nhiều resource, cần xác định thứ tự tạo và đóng. Thông thường, resource phụ thuộc được tạo sau và đóng trước.

Ví dụ một test có container database, connection và statement:

```text
Start database container
    Create database connection
        Create statement
            Execute test operation
        Close statement
    Close connection
Stop database container
```

Nếu container dừng trước khi connection được đóng, thao tác cleanup connection có thể thất bại hoặc để lại trạng thái khó kiểm tra. Vì vậy, resource cha phải còn sống trong suốt thời gian resource con sử dụng nó.

Một số nguyên tắc:

- Đóng resource con trước resource cha.
- Không đóng resource mà test không sở hữu nếu quyền sở hữu thuộc framework hoặc fixture dùng chung.
- Tránh đóng hai lần nếu `close()` không được thiết kế idempotent.
- Nếu resource được chia sẻ, dùng một owner duy nhất hoặc cơ chế reference counting/lease được định nghĩa rõ.
- Ghi lại thứ tự cleanup đối với tài nguyên có phụ thuộc phức tạp.

## 6. Phân biệt resource cục bộ với fixture theo lifecycle

`try-with-resources` phù hợp khi resource có phạm vi rõ trong một method hoặc một block. Một số tài nguyên cần sống lâu hơn một test method, ví dụ server dùng chung cho cả class, container cho một suite hoặc fixture được framework khởi tạo trước khi chạy test.

Khi đó, dùng lifecycle hook của framework để mở và đóng tài nguyên ở đúng phạm vi. Ví dụ với JUnit 5:

| Hook | Phạm vi thường dùng | Ví dụ |
| --- | --- | --- |
| `@BeforeEach` | Trước mỗi test method | Tạo dữ liệu test và client riêng |
| `@AfterEach` | Sau mỗi test method | Đóng client, xóa dữ liệu và reset trạng thái |
| `@BeforeAll` | Một lần trước các test trong class | Khởi động server hoặc container dùng chung |
| `@AfterAll` | Một lần sau các test trong class | Dừng server hoặc container dùng chung |

Các hook static/non-static và hành vi khi setup thất bại phụ thuộc cấu hình test instance và framework. Cần tuân thủ quy tắc của phiên bản JUnit đang dùng. Dù framework có teardown hook, resource vẫn nên được giữ trong field hoặc fixture object có trạng thái rõ để teardown biết chính xác phần nào đã được tạo.

Ví dụ minh họa:

```java
class OrderApiTest {
    private Path tempDirectory;
    private OrderApiClient client;

    @BeforeEach
    void setUp() throws IOException {
        tempDirectory = Files.createTempDirectory("order-test-");
        client = new OrderApiClient(testServerUrl, tempDirectory);
    }

    @AfterEach
    void tearDown() throws Exception {
        try {
            if (client != null) {
                client.close();
            }
        } finally {
            if (tempDirectory != null) {
                deleteRecursively(tempDirectory);
            }
        }
    }
}
```

Ví dụ này minh họa cách cleanup tiếp tục xóa thư mục ngay cả khi đóng client thất bại. Trong code dùng chung, nên có helper quản lý nhiều bước cleanup và giữ lại mọi exception thay vì để exception sau che mất exception trước.

## 7. Đóng gói resource trong fixture triển khai AutoCloseable

Khi một fixture sở hữu nhiều resource, có thể đóng gói chúng vào một class triển khai `AutoCloseable`. Điều này giúp test method dùng fixture bằng `try-with-resources`, còn fixture tự quản lý thứ tự cleanup bên trong.

```java
final class OrderTestFixture implements AutoCloseable {
    private final Path tempDirectory;
    private final OrderApiClient client;

    OrderTestFixture(String serverUrl) throws IOException {
        this.tempDirectory = Files.createTempDirectory("order-fixture-");
        this.client = new OrderApiClient(serverUrl, tempDirectory);
    }

    OrderApiClient client() {
        return client;
    }

    @Override
    public void close() throws Exception {
        try {
            client.close();
        } finally {
            deleteRecursively(tempDirectory);
        }
    }
}
```

Test sử dụng fixture:

```java
@Test
void createsAnOrder() throws Exception {
    try (OrderTestFixture fixture = new OrderTestFixture(testServerUrl)) {
        OrderApiClient client = fixture.client();
        OrderResponse response = client.createOrder(validOrderRequest());

        assertEquals("PENDING", response.status());
    }
}
```

Khi khối `try` kết thúc, fixture đóng client và xóa thư mục. Nếu assertion thất bại, cleanup vẫn được gọi.

Trong triển khai thực tế, cần xử lý trường hợp constructor tạo được thư mục nhưng tạo client thất bại. Nếu constructor ném exception trước khi trả về fixture, caller không có object để gọi `close()`. Có thể khởi tạo resource qua factory dùng `try/finally`, dùng builder có bước `open()` và rollback phần đã tạo khi thất bại, hoặc dùng helper quản lý tài nguyên theo từng bước. Không nên để constructor tạo nhiều resource bên ngoài mà không có cách thu hồi khi khởi tạo dở dang.

## 8. Phạm vi lifecycle: method, class, suite và session

Chọn phạm vi quá rộng có thể làm test phụ thuộc trạng thái của nhau. Chọn phạm vi quá hẹp có thể làm suite chậm do khởi động lại resource tốn kém. Cần cân bằng hiệu năng và cô lập.

| Phạm vi | Vòng đời | Lợi ích | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| Mỗi test method | Tạo và dọn cho từng test | Cô lập cao, dễ tái lập | Setup/cleanup có thể tốn thời gian |
| Mỗi test class | Chia sẻ resource giữa các test trong class | Giảm thời gian khởi động | Test có thể phụ thuộc thứ tự hoặc làm thay đổi trạng thái chung |
| Mỗi suite/job | Dùng chung trong một nhóm test hoặc pipeline job | Phù hợp server/container tốn kém | Phải quản lý song song và cleanup khi job bị hủy |
| Mỗi session/worker | Tồn tại trong suốt phiên runner | Giảm chi phí provisioning | Dễ tích tụ dữ liệu, rò rỉ resource và configuration drift |

Nên dùng phạm vi nhỏ nhất đáp ứng mục tiêu. Nếu chia sẻ resource ở class hoặc suite, giữ trạng thái nền bất biến hoặc reset rõ ràng trước mỗi test. Một database container dùng chung có thể hợp lý, nhưng mỗi test vẫn nên có transaction, schema, tenant hoặc dữ liệu riêng.

## 9. Quản lý resource khi setup thất bại một phần

Setup có thể tạo thành công một số resource rồi thất bại ở bước sau. Ví dụ thư mục tạm được tạo, container đã khởi động nhưng migration không chạy được. Nếu chỉ gọi teardown khi toàn bộ setup thành công, resource đã tạo có thể bị bỏ lại.

Một quy trình an toàn cần:

1. Ghi nhận resource ngay sau khi tạo thành công.
2. Nếu bước tiếp theo thất bại, thu hồi những resource đã tạo theo thứ tự ngược.
3. Giữ exception setup làm nguyên nhân chính và ghi nhận lỗi cleanup đi kèm.
4. Không giả định field hoặc handle đã được khởi tạo nếu bước tạo chưa hoàn tất.
5. Làm cho cleanup có thể chạy an toàn khi một phần resource chưa tồn tại.

Với resource được khai báo trong `try-with-resources`, Java tự đóng các resource đã khởi tạo thành công nếu việc khởi tạo resource tiếp theo thất bại. Với fixture tự quản lý nhiều resource, có thể dùng stack hoặc danh sách cleanup action được đăng ký sau mỗi lần tạo thành công.

Ví dụ khái quát:

```java
static void closeAll(Deque<AutoCloseable> resources) throws Exception {
    Exception first = null;
    while (!resources.isEmpty()) {
        try {
            resources.pop().close();
        } catch (Exception error) {
            if (first == null) {
                first = error;
            } else {
                first.addSuppressed(error);
            }
        }
    }
    if (first != null) {
        throw first;
    }
}
```

Trong đoạn sử dụng bên dưới, helper `closeAll` được đặt ở cấp class:

```java
Deque<AutoCloseable> cleanup = new ArrayDeque<>();

try (AutoCloseable cleanupScope = () -> closeAll(cleanup)) {
    DatabaseContainer database = startDatabase();
    cleanup.push(database);

    MessageBroker broker = startBroker();
    cleanup.push(broker);

    runIntegrationTests(database, broker);
}
```

Đây là minh họa cho thứ tự cleanup và cách gom lỗi. `closeAll` tiếp tục đóng các resource còn lại nếu một thao tác đóng thất bại, rồi ném lỗi đầu tiên và gắn các lỗi tiếp theo dưới dạng suppressed exception. Vì `cleanupScope` được quản lý bằng `try-with-resources`, nếu thân `try` cũng thất bại thì lỗi cleanup được giữ cùng exception chính thay vì che mất nguyên nhân ban đầu. Trong code thực tế, đặt helper ở một lớp tiện ích và chọn kiểu exception phù hợp với quy ước của dự án.

## 10. Quản lý file, thư mục tạm và dữ liệu ngoài tiến trình

File handle và stream thường triển khai `AutoCloseable`, nên dùng `try-with-resources`:

```java
try (BufferedReader reader = Files.newBufferedReader(inputFile);
     BufferedWriter writer = Files.newBufferedWriter(outputFile)) {
    String line;
    while ((line = reader.readLine()) != null) {
        writer.write(transform(line));
        writer.newLine();
    }
}
```

Đóng stream giúp giải phóng file handle và hoàn tất thao tác ghi theo hợp đồng của API. Tuy nhiên, đóng stream không tự xóa file hoặc thư mục. Với thư mục tạm, cần một cleanup action riêng, chẳng hạn xóa đệ quy trong `@AfterEach` hoặc fixture `close()`.

Khi xóa dữ liệu test:

- Chỉ xóa đường dẫn do test tạo và đã xác minh nằm trong thư mục tạm được cấp.
- Không xóa thư mục dùng chung hoặc workspace của test khác.
- Xử lý file còn mở trên hệ điều hành có khóa file nghiêm ngặt.
- Ghi lại đường dẫn và lỗi cleanup để có thể điều tra.
- Dùng tên thư mục có namespace theo run/test để tránh va chạm.

## 11. Quản lý browser, process, container và dịch vụ thử nghiệm

Một số resource không chỉ có phương thức `close()` mà còn cần lệnh dừng hoặc xóa riêng. Ví dụ browser driver cần `quit()`, process cần `destroy()` hoặc chờ kết thúc, container cần stop/remove và server thử nghiệm cần shutdown.

Nên bọc các thao tác này trong adapter hoặc fixture triển khai `AutoCloseable` để test method không phải nhớ nhiều bước cleanup.

| Resource | Kết thúc vòng đời thường gặp | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| WebDriver | `quit()` để kết thúc session và process driver | Session không còn hoạt động, log driver |
| HTTP client/response | Đóng response body và client theo quyền sở hữu | Connection pool được giải phóng |
| Process | Gửi tín hiệu dừng, chờ có giới hạn, xử lý kill nếu cần | Exit code và trạng thái process |
| Container | Stop và remove theo lifecycle owner | Container không còn chạy, log đã lưu |
| Embedded server | Shutdown và chờ thread kết thúc | Port được giải phóng, server thread dừng |
| Lock/semaphore | Unlock/release trong `finally` hoặc resource wrapper | Không còn lock bị giữ sau test |

Với process hoặc container, cleanup cần có timeout để tránh teardown treo vô hạn. Nếu không dừng được, lưu ID và log để người vận hành có thể tìm resource còn sót. Không nên chỉ xóa metadata của resource trong khi process hoặc container vẫn chạy.

## 12. An toàn khi chạy test song song

Resource chia sẻ có thể gây race condition và làm test flaky. Cần phân biệt resource chỉ đọc, resource có thể chia sẻ an toàn và resource có trạng thái thay đổi.

- File output nên có đường dẫn riêng cho từng test hoặc worker.
- Database dùng chung cần transaction, schema, tenant hoặc dữ liệu namespace riêng.
- Browser session nên riêng cho từng test nếu test thay đổi trạng thái đăng nhập hoặc cookie.
- Server dùng chung cần có quy tắc reset và không cho test thay đổi cấu hình toàn cục tùy ý.
- Lock và semaphore phải được giải phóng trong mọi đường thoát.
- Container hoặc port động nên được cấp phát riêng, tránh hard-code cổng dễ xung đột.

Nếu một resource thực sự phải dùng chung, hãy khai báo owner, quy tắc đồng bộ và phạm vi reset. Không dùng một biến static chứa mutable fixture cho nhiều test chạy song song nếu không có cơ chế cô lập.

## 13. Xử lý lỗi cleanup và ngăn rò rỉ resource

Cleanup có thể thất bại vì quyền truy cập, network timeout, process không phản hồi, file còn bị khóa hoặc dịch vụ đã mất kết nối. Lỗi này cần được ghi nhận như một phần của kết quả test.

Một chiến lược vận hành nên:

1. Cố gắng giải phóng tất cả resource, kể cả khi một bước cleanup thất bại.
2. Giữ exception của test làm lỗi chính nếu test đã thất bại.
3. Đính kèm hoặc ghi riêng lỗi cleanup, bao gồm resource ID và run ID.
4. Đánh dấu job/test có cleanup thất bại theo chính sách, nhất là khi resource còn sót ảnh hưởng lần chạy sau.
5. Có bước quét resource quá hạn theo namespace hoặc owner của pipeline.
6. Đặt timeout cho stop/close và có quy trình xử lý resource bị treo.

Không nên tự động xóa mọi resource không nhận diện được theo tuổi hoặc tên chung. Cleanup tự động cần dựa vào nhãn ownership, run ID và chính sách retention để tránh ảnh hưởng môi trường dùng chung.

Các dấu hiệu rò rỉ có thể theo dõi gồm số connection đang mở, file handle, thread còn sống, browser process, container không được thu hồi, port bị chiếm và dung lượng thư mục tạm tăng qua nhiều lần chạy.

## 14. Ví dụ xuyên suốt: test API tạo đơn hàng

Giả sử một test cần tạo thư mục tạm để lưu payload, khởi động một HTTP client và gọi Order service. Test cần xác minh response, sau đó đóng client và xóa thư mục kể cả khi assertion thất bại.

Một cách tổ chức là tạo fixture `OrderTestFixture` triển khai `AutoCloseable`. Constructor hoặc factory tạo thư mục và client; nếu bước tạo client thất bại, factory phải xóa thư mục đã tạo. Trong test method, fixture được đặt trong `try-with-resources`. Khi test kết thúc, fixture đóng client rồi xóa thư mục.

Nếu nhiều test trong class dùng chung embedded Order service, service có thể được quản lý bằng `@BeforeAll`/`@AfterAll` hoặc extension của framework. Dữ liệu đơn hàng vẫn nên được tạo riêng theo test ID. Như vậy, chi phí khởi động server được chia sẻ nhưng trạng thái nghiệp vụ không bị dùng chung ngoài ý muốn.

Nếu test thất bại và client cũng không đóng được, exception assertion/operation vẫn là lỗi chính, còn lỗi đóng client được ghi nhận như suppressed exception hoặc cleanup failure. Báo cáo cần chứa run ID, test ID, server endpoint, resource ID và log liên quan để điều tra.

## 15. Các sai lệch thường gặp

| Sai lệch | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Đóng resource ở cuối test method | Exception hoặc assertion fail khiến cleanup bị bỏ qua | Dùng `try-with-resources`, `finally` hoặc lifecycle hook |
| Dùng `@AfterAll` cho resource cần cô lập từng test | Trạng thái rò rỉ giữa các test | Chọn scope phù hợp và reset fixture trước mỗi test |
| Chia sẻ mutable resource giữa worker | Race condition và flaky test | Dùng resource riêng hoặc đồng bộ có chủ đích |
| Constructor tạo nhiều resource rồi thất bại | Resource tạo trước bị rò rỉ | Dùng factory/rollback cho khởi tạo từng bước |
| Bỏ qua exception từ `close()` | Không phát hiện rò rỉ hoặc cleanup không hoàn tất | Ghi nhận lỗi cleanup và suppressed exception |
| Dừng container trước khi đóng connection | Cleanup con thất bại hoặc trạng thái khó điều tra | Đóng theo thứ tự ngược quan hệ phụ thuộc |
| Xóa thư mục dùng chung theo pattern rộng | Mất dữ liệu của test khác | Dùng namespace và kiểm tra quyền sở hữu đường dẫn |
| Cleanup không có timeout | Teardown treo và chiếm runner | Đặt timeout, log resource ID và có quy trình thu hồi |

## 16. Checklist thiết kế fixture và quản lý resource

Trước khi đưa fixture vào test suite, hãy xác nhận:

- [ ] Mỗi resource có owner và phạm vi lifecycle rõ ràng.
- [ ] Resource triển khai `AutoCloseable` được dùng với `try-with-resources` khi phù hợp.
- [ ] Resource phụ thuộc được đóng theo thứ tự ngược với lúc tạo.
- [ ] Setup thất bại một phần vẫn thu hồi được những resource đã tạo.
- [ ] Cleanup tiếp tục xử lý các resource còn lại khi một bước đóng thất bại.
- [ ] Exception chính và suppressed/cleanup exception được lưu lại.
- [ ] Lifecycle hook phù hợp với phạm vi method, class, suite hoặc worker.
- [ ] Fixture dùng chung không chứa trạng thái mutable ngoài kiểm soát.
- [ ] Dữ liệu, file, browser, process và container được cô lập khi chạy song song.
- [ ] Stop/close có timeout và resource còn sót có thể được truy vết.
- [ ] Báo cáo ghi run ID, test ID và resource ID khi cleanup thất bại.

`try-with-resources` bảo đảm các resource cục bộ được đóng theo quy tắc của Java; fixture và lifecycle hook quản lý những tài nguyên có phạm vi rộng hơn. Khi quyền sở hữu, thứ tự khởi tạo, cleanup và cách xử lý lỗi được thiết kế rõ, test ít để lại trạng thái thừa, chạy ổn định hơn trong CI/CD và dễ điều tra khi môi trường gặp sự cố.
