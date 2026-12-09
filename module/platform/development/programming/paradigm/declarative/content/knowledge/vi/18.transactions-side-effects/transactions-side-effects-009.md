# Thời hạn chờ, hủy thực thi và giới hạn thu hồi tác dụng phụ

Một thao tác trong hệ thống thường phải chờ tài nguyên hoặc dịch vụ khác: lấy kết nối database, gọi API thanh toán, đọc message từ queue hay chờ một tác vụ nền hoàn thành. Nếu thời gian chờ không có giới hạn, một yêu cầu bị treo có thể giữ thread, connection và bộ nhớ trong thời gian dài. Khi người gọi hết kiên nhẫn và hủy yêu cầu, công việc phía sau cũng chưa chắc dừng lại.

Ba khái niệm cần được phân biệt:

- **Timeout (thời hạn chờ):** giới hạn thời gian một thao tác được phép chờ hoặc hoàn thành theo hợp đồng.
- **Cancellation (hủy thực thi):** yêu cầu một công việc đang chạy dừng lại.
- **Rollback/compensation (thu hồi thay đổi):** xử lý các thay đổi đã xảy ra để khôi phục hoặc đưa hệ thống về trạng thái nghiệp vụ chấp nhận được.

Timeout không tự động dừng mọi công việc. Cancellation không bảo đảm tác vụ đã dừng ngay. Rollback chỉ có hiệu lực trong phạm vi mà cơ chế giao dịch kiểm soát được; một email đã gửi hoặc một khoản thanh toán đã được cổng bên ngoài chấp nhận không thể biến mất chỉ vì transaction database bị rollback.

Trong lập trình khai báo, ta mô tả giới hạn thời gian, điều kiện hủy và hợp đồng nhất quán mong muốn. Runtime, executor, HTTP client, database hoặc transaction manager thực hiện các cơ chế tương ứng. Người thiết kế vẫn phải xác định ranh giới và cách xử lý khi một bước đã tạo tác dụng phụ.

## 1. Timeout, deadline và cancellation

Ba khái niệm có liên quan nhưng giải quyết các vấn đề khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Timeout | Thời gian tối đa cho một thao tác hoặc lần chờ | Chờ kết nối database tối đa 2 giây |
| Deadline | Thời điểm cuối cùng mà toàn bộ yêu cầu còn giá trị | Request phải hoàn tất trước thời điểm T |
| Cancellation | Yêu cầu công việc đang thực thi dừng lại | Người dùng rời trang và hủy tác vụ xuất báo cáo |
| Rollback | Hoàn tác thay đổi trong một transaction | Database bỏ các cập nhật chưa commit |
| Compensation | Thực hiện hành động nghiệp vụ bù trừ | Tạo giao dịch hoàn tiền sau khi đã thu tiền |

Timeout thường áp dụng cho một thao tác riêng lẻ. Deadline giới hạn tổng thời gian của cả luồng xử lý, bao gồm nhiều lời gọi nối tiếp. Cancellation là tín hiệu yêu cầu dừng; thành công hay không phụ thuộc công việc có hỗ trợ hủy hay không.

### 1.1. Timeout của một bước và deadline của toàn request

Giả sử một request cần:

1. Đọc hồ sơ người dùng.
2. Lấy danh sách sản phẩm.
3. Gọi dịch vụ định giá.
4. Ghi kết quả.

Nếu mỗi bước có timeout 3 giây, tổng thời gian có thể vượt 3 giây rất nhiều. Một deadline 5 giây cho toàn request có nghĩa các bước sau phải dùng phần thời gian còn lại, thay vì mỗi bước tự bắt đầu một khoảng 3 giây mới.

~~~text
Deadline tổng: 5 giây

Đọc hồ sơ       0.4 giây
Lấy sản phẩm    1.1 giây
Định giá        2.0 giây
Ghi kết quả     0.8 giây
-----------------------
Tổng            4.3 giây
Thời gian còn   0.7 giây
~~~

Nếu bước định giá đã dùng gần hết ngân sách, bước ghi kết quả phải nhận timeout còn lại hoặc không được bắt đầu. Điều này giúp hệ thống tránh tiếp tục làm việc khi kết quả không còn hữu ích cho người gọi.

## 2. Vì sao cần giới hạn thời gian?

Timeout là một phần của quản lý tài nguyên và độ ổn định hệ thống:

- Tránh thread chờ vô hạn khi dịch vụ phụ thuộc bị treo.
- Tránh giữ connection pool quá lâu.
- Giới hạn số công việc đang chờ trong queue.
- Giúp request có thời gian phản hồi dự đoán được hơn.
- Ngăn lỗi ở một dịch vụ lan rộng sang dịch vụ gọi nó.
- Tạo điều kiện để retry có kiểm soát hoặc trả lỗi phù hợp.

Không đặt timeout không có nghĩa thao tác sẽ hoàn tất. Nó có thể chờ mãi, giữ tài nguyên và làm các request khác thiếu tài nguyên.

### 2.1. Timeout không phải thời gian thực thi chính xác

Timeout 2 giây thường là ngưỡng mà API bắt đầu báo hết thời gian chờ. Nó không phải cam kết mọi thread sẽ dừng chính xác ở mili giây thứ 2. Scheduler, độ trễ mạng, thời gian xử lý exception và khả năng phản hồi cancellation đều ảnh hưởng thời điểm thực tế.

Vì vậy, timeout nên được xem là một giới hạn vận hành, không phải đồng hồ bảo đảm thời gian thực.

## 3. Đặt timeout ở đúng ranh giới

Một request có thể đi qua nhiều lớp. Mỗi lớp cần biết nó đang giới hạn loại chờ nào.

| Ranh giới | Ví dụ giới hạn |
|---|---|
| Nhận request | Thời gian xử lý tối đa ở gateway hoặc server |
| Lấy connection | Thời gian chờ connection pool |
| Chờ lock | Thời gian tối đa để lấy khóa |
| Đọc/ghi mạng | Connect timeout, read/request timeout |
| Truy vấn database | Query timeout hoặc statement timeout |
| Queue | Thời gian chờ message hoặc thời gian xử lý |
| Tác vụ nền | Deadline và chính sách cancellation |

Đặt timeout ở một lớp không tự động giới hạn tất cả lớp bên dưới. Ví dụ, HTTP server ngừng chờ response không có nghĩa query database hoặc tác vụ nền đã dừng.

### 3.1. Kết hợp timeout với giới hạn tài nguyên

Timeout nên đi cùng giới hạn số lượng công việc:

- Connection pool có giới hạn số connection và thời gian chờ lấy connection.
- Thread pool có giới hạn số thread và queue.
- Queue có giới hạn dung lượng hoặc thời gian lưu message.
- API có giới hạn request đồng thời và kích thước payload.

Nếu chỉ đặt timeout nhưng cho phép số lượng công việc chờ tăng không giới hạn, hệ thống vẫn có thể cạn bộ nhớ hoặc tạo quá nhiều tác vụ đang chờ hủy.

## 4. Cancellation thường là cơ chế hợp tác

Trong nhiều runtime, yêu cầu hủy không cưỡng bức kết thúc mọi lệnh đang chạy. Công việc cần kiểm tra tín hiệu hủy hoặc gọi API có khả năng phản hồi cancellation.

Một vòng lặp có thể dừng tại điểm an toàn:

~~~java
import java.util.concurrent.CancellationException;

for (Item item : items) {
    if (Thread.currentThread().isInterrupted()) {
        throw new CancellationException("Task cancelled");
    }

    process(item);
}
~~~

Thread được đánh dấu interrupted, và vòng lặp kiểm tra cờ đó trước khi tiếp tục xử lý phần tử kế tiếp.

Cancellation hợp tác giúp công việc:

- Dừng ở ranh giới an toàn.
- Đóng tài nguyên đang sở hữu.
- Hoàn thành hoặc hủy trạng thái tạm.
- Không để lại cấu trúc dữ liệu dở dang.
- Trả kết quả hoặc trạng thái hủy rõ ràng.

Nếu một đoạn mã bỏ qua tín hiệu hủy và tiếp tục chạy, người gọi có thể đã nhận thông báo timeout trong khi tác vụ thực tế vẫn tiêu thụ tài nguyên.

## 5. Interruption trong Java

Java dùng interrupt flag để báo cho thread biết có yêu cầu ngắt. Đây là tín hiệu hợp tác, không phải lệnh giết thread.

Một số phương thức chờ như Thread.sleep, Object.wait và BlockingQueue.take có thể ném InterruptedException khi thread bị interrupt. Khi exception này được ném, cờ interrupt thường đã được xóa.

### 5.1. Truyền InterruptedException lên caller

Nếu chữ ký phương thức cho phép, cách rõ ràng là truyền exception lên:

~~~java
void processBatch() throws InterruptedException {
    for (Item item : items) {
        Thread.sleep(100);
        process(item);
    }
}
~~~

Caller có thể quyết định dừng, cleanup hoặc chuyển trạng thái công việc. Việc giữ nguyên InterruptedException giúp không làm mất tín hiệu hủy.

### 5.2. Khôi phục interrupt flag khi không thể truyền exception

Nếu phải bắt InterruptedException mà không thể khai báo throws, hãy khôi phục cờ interrupt sau khi xử lý cleanup:

~~~java
void refreshCache() {
    try {
        Thread.sleep(500);
        loadCache();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return;
    }
}
~~~

Không nên bắt exception rồi bỏ qua. Khi cờ interrupt bị xóa và không được khôi phục, tầng gọi phía trên có thể không biết công việc đã nhận yêu cầu hủy.

### 5.3. Cleanup khi bị interrupt

Tài nguyên phải được đóng ngay cả khi công việc bị hủy:

~~~java
import java.io.IOException;
import java.io.InputStream;

void consume() throws InterruptedException, IOException {
    try (InputStream input = openInput()) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Task cancelled");
            }

            int value = input.read();
            if (value == -1) {
                break;
            }

            process(value);
        }
    }
}
~~~

try-with-resources đóng InputStream khi vòng lặp kết thúc bình thường hoặc khi exception thoát khỏi khối. Với tài nguyên khác, cần dùng cơ chế cleanup tương ứng.

Việc kiểm tra interrupt ở đầu vòng lặp chỉ phát hiện hủy giữa hai lần đọc. Một InputStream thông thường không nhất thiết làm cho read() đang block thức dậy khi thread bị interrupt; với I/O có thể chờ lâu, cần timeout ở API phù hợp, dùng kênh có khả năng interrupt hoặc đóng tài nguyên từ cơ chế hủy được thiết kế riêng.

## 6. Timeout khi chờ Future

ExecutorService cho phép gửi một tác vụ nền và nhận Future. Caller có thể chờ kết quả với thời hạn:

~~~java
import java.util.concurrent.*;

void run() throws InterruptedException, ExecutionException {
    ExecutorService executor = Executors.newSingleThreadExecutor();

    try {
        Future<Result> future = executor.submit(this::calculate);

        try {
            Result result = future.get(2, TimeUnit.SECONDS);
            use(result);
        } catch (TimeoutException ex) {
            future.cancel(true);
            reportTimeout();
        }
    } finally {
        executor.shutdown();
    }
}
~~~

Future.get với timeout giới hạn thời gian caller chờ kết quả. Khi hết thời gian, get ném TimeoutException. Lệnh cancel(true) yêu cầu hủy tác vụ và cho phép executor interrupt thread đang chạy nếu có thể.

Ví dụ giả định đoạn mã nằm trong một lớp có calculate(), use() và reportTimeout(); các import java.util.concurrent cần thiết đã được nêu ở đầu snippet. Trong ứng dụng server, executor thường được quản lý lâu dài ở cấp ứng dụng thay vì tạo cho mỗi request.

### 6.1. cancel(true) không bảo đảm tác vụ đã dừng

Nếu tác vụ đang ở trong đoạn mã không kiểm tra interrupt hoặc gọi thư viện không phản hồi interrupt, nó có thể tiếp tục chạy. cancel(true) là yêu cầu hủy; code của tác vụ và các API mà nó sử dụng phải hợp tác.

Sau cancel, Future có thể được đánh dấu cancelled trong khi công việc bên dưới chưa dừng hoàn toàn. Không nên dựa vào trạng thái Future như bằng chứng rằng mọi tác dụng phụ đã chấm dứt.

### 6.2. Quản lý ExecutorService

ExecutorService là tài nguyên cần được quản lý. shutdown ngừng nhận tác vụ mới và cho phép tác vụ đã nhận hoàn tất. shutdownNow yêu cầu dừng các tác vụ đang chạy bằng interrupt và trả về các tác vụ chưa bắt đầu, nhưng cũng không bảo đảm mọi tác vụ đang chạy dừng ngay.

Trong ứng dụng server, executor thường có vòng đời dài và được quản lý ở cấp ứng dụng; không nên tạo rồi shutdown executor cho từng request. Cần cấu hình số thread, queue, tên thread và chính sách từ chối tác vụ phù hợp.

## 7. CompletableFuture và timeout

CompletableFuture cung cấp một số phương thức để giới hạn thời gian hoàn thành của một future.

### 7.1. orTimeout

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Result> future = startAsyncCalculation();

future.orTimeout(2, TimeUnit.SECONDS)
    .thenAccept(this::use)
    .exceptionally(error -> {
        handleFailure(error);
        return null;
    });
~~~

orTimeout làm cho CompletableFuture hoàn tất exceptionally với TimeoutException nếu chưa hoàn tất trong thời gian đã định. Nó thay đổi trạng thái hoàn thành của future.

Điều đó không đồng nghĩa tác vụ nền ban đầu chắc chắn đã dừng. Nếu tác vụ vẫn chạy trong executor hoặc đang gọi dịch vụ ngoài, nó có thể tiếp tục tạo tác dụng phụ.

### 7.2. completeOnTimeout

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Result> future = startAsyncCalculation();

future.completeOnTimeout(fallbackResult, 2, TimeUnit.SECONDS)
    .thenAccept(this::use);
~~~

completeOnTimeout hoàn tất future bằng một giá trị thay thế nếu timeout xảy ra. Cách này hữu ích khi có fallback hợp lệ, nhưng không tự động dừng phép tính gốc.

Fallback phải biểu thị một kết quả nghiệp vụ có thể chấp nhận. Không nên dùng giá trị mặc định giả tạo để che giấu lỗi nếu caller cần biết dữ liệu thực chưa được tạo.

orTimeout và completeOnTimeout có từ Java 9. Với Java 8, cần tự điều phối timeout bằng executor hoặc thư viện tương ứng.

### 7.3. cancel trên CompletableFuture

CompletableFuture hỗ trợ cancel và sẽ hoàn tất future theo trạng thái cancellation. Tuy nhiên, CompletableFuture không trực tiếp sở hữu hoặc kiểm soát mọi công việc nền tạo ra kết quả của nó. Việc cancel một future không bảo đảm thread hoặc I/O operation bên dưới bị dừng.

Nếu cần hủy thật sự, hãy giữ tham chiếu tới cơ chế thực thi bên dưới như Future của executor, handle của HTTP request hoặc cancellation token riêng, rồi phối hợp hủy theo API tương ứng.

## 8. Timeout và cancellation trong HTTP client

Java HttpClient từ Java 11 hỗ trợ timeout cho request:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

void fetch() throws IOException {
    HttpClient client = HttpClient.newHttpClient();

    HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://service.example.test/orders"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

    try {
        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
        handle(response);
    } catch (HttpTimeoutException ex) {
        handleTimeout();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        handleCancellation();
    }
}
~~~

Request timeout giới hạn thời gian chờ phản hồi theo hợp đồng của HttpClient. Nếu thread bị interrupt trong khi send đang chờ, phương thức có thể ném InterruptedException. Ví dụ đặt trong một phương thức khai báo throws IOException; phần triển khai các helper handle được lược bỏ.

### 8.1. Gọi bất đồng bộ

~~~java
CompletableFuture<HttpResponse<String>> requestFuture =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    );

requestFuture.whenComplete((response, error) -> {
    if (error != null) {
        handleFailure(error);
    } else {
        handle(response);
    }
});
~~~

Caller có thể giữ requestFuture để theo dõi hoặc yêu cầu hủy. Cancellation của HTTP request là best effort; hiệu quả phụ thuộc thời điểm request và khả năng của client. Ngay cả khi client ngừng chờ, server có thể đã nhận và đang xử lý request.

### 8.2. Client timeout không phải server rollback

Giả sử client gửi lệnh tạo đơn hàng, server đã ghi đơn và commit database, nhưng response bị trễ. Client hết timeout và hủy request. Server không tự động xóa đơn hàng đã commit.

Nếu client retry ngay, có thể tạo đơn thứ hai. Vì vậy, thao tác có tác dụng phụ cần idempotency key hoặc cơ chế truy vấn trạng thái trước khi retry.

## 9. Timeout với database

JDBC cho phép đặt query timeout cho Statement:

~~~java
try (PreparedStatement statement =
         connection.prepareStatement(
             "select * from orders where customer_id = ?")) {
    statement.setLong(1, customerId);
    statement.setQueryTimeout(3);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            readOrder(rows);
        }
    }
}
~~~

setQueryTimeout đặt thời hạn theo giây cho việc thực thi câu lệnh theo JDBC contract. Driver và database có thể khác nhau về cách hủy truy vấn và thời điểm trả lỗi. Cần xác minh hành vi trên driver và database thực tế.

### 9.1. Query timeout và transaction timeout

Query timeout giới hạn một statement. Transaction timeout giới hạn thời gian cho phạm vi giao dịch theo cơ chế transaction manager hoặc framework. Hai giới hạn này không đồng nghĩa.

Một transaction có thể chứa nhiều câu lệnh; từng câu lệnh có thể có timeout riêng. Ngược lại, transaction hết hạn không bảo đảm một thao tác I/O bên ngoài đang chạy bị hủy ngay.

### 9.2. Hết timeout không tự động chứng minh dữ liệu đã rollback

Nếu database hủy statement, trạng thái transaction phụ thuộc database, driver và vị trí lỗi. Transaction có thể còn hoạt động, bị đánh dấu rollback-only hoặc đã rollback tùy trường hợp.

Ứng dụng cần xử lý exception, đóng tài nguyên và để transaction manager hoặc code giao dịch kết thúc đúng cách. Không nên bắt lỗi timeout rồi tiếp tục commit một transaction có trạng thái không còn rõ ràng.

## 10. Transaction và giới hạn rollback

Transaction database thường cung cấp các thuộc tính ACID trong phạm vi tài nguyên được transaction manager quản lý:

- Atomicity: thay đổi trong transaction được commit cùng nhau hoặc rollback theo cơ chế database.
- Consistency: các ràng buộc dữ liệu được duy trì khi transaction thành công.
- Isolation: các transaction đồng thời được cô lập theo mức isolation đã chọn.
- Durability: thay đổi đã commit được lưu bền theo bảo đảm của hệ thống lưu trữ.

Ví dụ:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

UPDATE accounts
SET balance = balance + 100
WHERE id = 20;

COMMIT;
~~~

Nếu một thao tác thất bại trước commit và transaction được rollback, database có thể hủy cả hai thay đổi chưa commit. Nhưng điều đó chỉ áp dụng cho các thay đổi thuộc transaction đó.

### 10.1. Rollback không đảo ngược mọi tác dụng phụ

Giả sử trong cùng luồng xử lý:

1. Ghi đơn hàng vào database.
2. Gọi API thanh toán bên ngoài.
3. Gửi email xác nhận.
4. Một bước sau đó thất bại.

Rollback database có thể hủy thay đổi đơn hàng chưa commit. Nó không thể tự động:

- Thu hồi email đã gửi.
- Xóa request đã được payment provider chấp nhận.
- Hoàn tác một message đã được consumer khác xử lý.
- Thu hồi một file đã được tải xuống bởi người dùng.
- Hoàn tác thay đổi trên một hệ thống khác không tham gia cùng transaction.

Đây là ranh giới quan trọng giữa transaction cục bộ và tác dụng phụ phân tán.

### 10.2. Spring @Transactional không tạo transaction toàn hệ thống

Trong ứng dụng Spring, @Transactional thường yêu cầu transaction manager quản lý phạm vi giao dịch của một hoặc nhiều tài nguyên được tích hợp. Với transaction database cục bộ, rollback chỉ điều khiển các thay đổi thuộc transaction đó.

Mặc định phổ biến của Spring là rollback khi có RuntimeException hoặc Error thoát khỏi phương thức transactional; checked exception không tự động kích hoạt rollback theo quy tắc mặc định. Có thể cấu hình rollbackFor hoặc chính sách rollback khác khi nghiệp vụ yêu cầu.

Không nên suy luận rằng đặt @Transactional quanh một phương thức sẽ tự động rollback HTTP request, email, file hoặc mọi lời gọi dịch vụ bên ngoài. Muốn giao dịch phân tán cần một cơ chế phối hợp riêng, và không phải hệ thống nào cũng hỗ trợ hoặc nên sử dụng cơ chế đó.

## 11. Compensation: hành động bù trừ

Khi tác dụng phụ đã xảy ra ngoài transaction cục bộ, hệ thống có thể cần một hành động nghiệp vụ bù trừ (compensation).

Ví dụ quy trình đặt hàng:

1. Giữ hàng trong kho.
2. Thu tiền qua payment provider.
3. Xác nhận đơn hàng.
4. Gửi thông báo.

Nếu bước xác nhận đơn hàng thất bại sau khi đã thu tiền, hệ thống có thể gửi yêu cầu hoàn tiền và giải phóng hàng đã giữ.

Compensation không phải rollback vật lý. Nó là một hành động mới nhằm đưa trạng thái nghiệp vụ về trạng thái chấp nhận được.

### 11.1. Compensation không phải lúc nào cũng là phép đảo ngược hoàn hảo

- Email đã gửi không thể thu hồi; có thể gửi email đính chính.
- Tiền đã thu có thể phải hoàn tiền, nhưng phí hoặc thời gian xử lý có thể khác.
- Hàng đã giao không thể tự động quay về kho; cần quy trình trả hàng.
- Message đã được consumer xử lý có thể cần message bù trừ.

Vì vậy, compensation cần được thiết kế như một bước nghiệp vụ độc lập, có trạng thái, retry và giám sát riêng.

## 12. Saga cho quy trình nhiều dịch vụ

Saga chia một quy trình dài thành nhiều transaction cục bộ. Mỗi bước thành công có thể có một hành động bù trừ tương ứng nếu bước sau thất bại.

~~~text
T1: Giữ hàng ---------> C1: Giải phóng hàng
       |
       v
T2: Thu tiền ----------> C2: Hoàn tiền
       |
       v
T3: Tạo vận đơn -------> C3: Hủy vận đơn
       |
       v
T4: Hoàn tất đơn hàng
~~~

Nếu T3 thất bại sau khi T1 và T2 thành công, điều phối Saga có thể chạy C2 rồi C1 theo chính sách đã định. C3 không cần chạy nếu vận đơn chưa được tạo.

Saga thường có hai cách tổ chức:

- Orchestration: một bộ điều phối quyết định bước tiếp theo và compensation.
- Choreography: các dịch vụ phát event và phản ứng theo sự kiện.

Saga không cung cấp isolation và atomicity giống một transaction database duy nhất. Trong thời gian quy trình chạy, các dịch vụ có thể quan sát trạng thái trung gian. Hệ thống cần thiết kế trạng thái pending, retry, timeout, compensation và xử lý sự kiện trùng.

## 13. Idempotency khi timeout và retry

Một request có thể đã được server xử lý dù client không nhận được response. Nếu client gửi lại, server cần phân biệt retry của thao tác cũ với một thao tác mới.

Idempotency là tính chất mà việc thực hiện lặp lại cùng một yêu cầu theo cùng khóa không tạo thêm tác dụng phụ ngoài kết quả của lần xử lý hợp lệ đầu tiên.

Ví dụ API tạo thanh toán nhận một idempotency key:

~~~http
POST /payments
Idempotency-Key: order-8472-payment
Content-Type: application/json
~~~

Server lưu key cùng trạng thái và kết quả xử lý. Khi nhận lại key đã tồn tại, server trả kết quả trước đó hoặc trạng thái đang xử lý theo hợp đồng API, thay vì tạo một khoản thu mới.

### 13.1. Idempotency cần được bảo vệ bằng lưu trữ nguyên tử

Một cách triển khai đơn giản chỉ kiểm tra key rồi mới ghi kết quả có thể gặp race condition:

1. Request A kiểm tra key chưa tồn tại.
2. Request B cũng kiểm tra key chưa tồn tại.
3. Cả hai cùng thực hiện thanh toán.

Do đó, việc nhận quyền xử lý key cần được bảo vệ bằng unique constraint, transaction hoặc thao tác atomic phù hợp. Bản ghi idempotency thường cần lưu:

- Key và phạm vi sử dụng, chẳng hạn tenant hoặc operation.
- Hash của payload để phát hiện dùng lại key với nội dung khác.
- Trạng thái processing, succeeded hoặc failed.
- Mã tham chiếu đến tác dụng phụ bên ngoài.
- Kết quả có thể trả lại cho retry.

Không nên dùng cùng một idempotency key cho hai thao tác nghiệp vụ khác nhau.

### 13.2. Retry phải có giới hạn

Retry có thể giúp vượt qua lỗi mạng tạm thời, nhưng retry vô hạn làm tăng tải và có thể khuếch đại sự cố.

Một chính sách retry cần xác định:

- Lỗi nào có thể retry.
- Số lần thử tối đa.
- Backoff tăng dần và jitter.
- Tổng deadline còn lại.
- Idempotency hoặc cơ chế deduplicate.
- Khi nào chuyển sang trạng thái thất bại hoặc cần can thiệp.

Không nên retry mọi lỗi. Lỗi validation, quyền truy cập hoặc request sai thường không tự hết khi gửi lại.

## 14. Deadline propagation giữa các dịch vụ

Khi service A gọi B, rồi B gọi C, mỗi service nên nhận biết thời gian còn lại của request gốc.

~~~text
Client
  |
  | deadline còn 5 giây
  v
Service A
  |
  | còn 3.8 giây
  v
Service B
  |
  | còn 2.1 giây
  v
Service C
~~~

Nếu mỗi service đặt timeout 5 giây mới, tổng thời gian có thể vượt xa giới hạn của client. Thay vào đó, hãy truyền deadline hoặc ngân sách thời gian còn lại.

### 14.1. Dùng đồng hồ đơn điệu cho thời gian trôi qua

Trong một process Java, System.nanoTime phù hợp để đo thời gian trôi qua vì nó không phụ thuộc đồng hồ hệ thống bị chỉnh giờ.

~~~java
long start = System.nanoTime();
long budgetNanos = Duration.ofSeconds(5).toNanos();

long elapsed = System.nanoTime() - start;
long remainingNanos = budgetNanos - elapsed;

if (remainingNanos <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}
~~~

Không nên dùng System.currentTimeMillis để đo khoảng thời gian nếu đồng hồ hệ thống có thể được đồng bộ hoặc chỉnh lại trong lúc xử lý.

### 14.2. Truyền deadline qua mạng

System.nanoTime chỉ có ý nghĩa trong một process và không thể gửi trực tiếp sang service khác. Qua mạng, có thể truyền deadline tuyệt đối hoặc thời gian còn lại.

Nếu truyền thời điểm tuyệt đối, cần tính đến sai lệch đồng hồ giữa các máy. Nếu truyền thời gian còn lại, mỗi hop cần trừ thời gian đã tiêu tốn trước khi gọi tiếp và không được tự đặt lại ngân sách ban đầu.

Trong cả hai cách, mỗi service nên dành một phần ngân sách cho cleanup, ghi log và trả response; không dùng toàn bộ thời gian cho lời gọi phụ thuộc cuối cùng.

## 15. Cleanup và trạng thái khi hủy

Cancellation có thể xảy ra ở nhiều thời điểm:

- Trước khi công việc bắt đầu.
- Trong lúc chờ tài nguyên.
- Trong lúc tính toán.
- Khi đang gửi request ra ngoài.
- Sau khi tác dụng phụ đã được chấp nhận.
- Sau khi commit nhưng trước khi caller nhận response.

Mỗi thời điểm cần một chính sách khác nhau. Ví dụ:

| Thời điểm hủy | Xử lý có thể phù hợp |
|---|---|
| Chưa bắt đầu | Bỏ khỏi queue nếu có thể |
| Đang chờ lock | Ngừng chờ và giải phóng waiter |
| Đang tính toán | Kiểm tra interrupt hoặc cancellation token |
| Đang gọi HTTP | Yêu cầu client hủy; xác minh trạng thái phía server khi cần |
| Đã commit database | Không thể rollback transaction đã commit; dùng thao tác bù trừ nếu nghiệp vụ yêu cầu |
| Đã gửi message | Consumer cần xử lý idempotent hoặc nhận message bù trừ |

Cleanup nên được đặt ở finally hoặc cơ chế tự động đóng tài nguyên. Không nên phụ thuộc vào việc caller chắc chắn nhận được response cuối cùng.

## 16. Outbox pattern cho tác dụng phụ phát sinh từ transaction

Một vấn đề thường gặp là cập nhật database rồi gửi message. Nếu commit database thành công nhưng gửi message thất bại, trạng thái nghiệp vụ và hệ thống nhận message không đồng bộ.

Outbox pattern giải quyết bằng cách ghi thay đổi nghiệp vụ và một bản ghi outbox trong cùng transaction database:

~~~text
Transaction database
  |
  +--> Update order
  |
  +--> Insert outbox event
  |
  +--> COMMIT
          |
          v
   Outbox publisher
          |
          v
       Message broker
          |
          v
       Consumer
~~~

Publisher đọc outbox và gửi message. Nếu gửi thất bại, nó có thể retry. Nếu gửi thành công nhưng publisher chết trước khi đánh dấu đã gửi, message có thể được gửi lại; consumer cần idempotent hoặc deduplicate.

Outbox không làm message broker tham gia transaction database. Nó bảo đảm thay đổi nghiệp vụ và ý định phát event được ghi cùng nhau, sau đó giao message theo cơ chế retry có thể quan sát.

## 17. Thiết kế API cho timeout và cancellation

API nên phân biệt các trạng thái:

- Đã nhận yêu cầu.
- Đang xử lý.
- Đã hoàn tất.
- Hết deadline.
- Đã yêu cầu hủy.
- Đã hủy thành công.
- Không thể hủy vì tác dụng phụ đã xảy ra hoặc công việc đã hoàn tất.
- Trạng thái chưa xác định và cần truy vấn lại.

Đối với tác vụ dài, thay vì giữ một HTTP request mở cho đến khi hoàn tất, có thể:

1. Nhận yêu cầu và trả operation ID.
2. Xử lý trong background.
3. Cho client truy vấn trạng thái.
4. Cung cấp endpoint yêu cầu cancellation.
5. Trả trạng thái cuối cùng và kết quả hoặc lỗi.

Cancellation endpoint nên trả lời rõ nó chỉ ghi nhận yêu cầu hủy hay đã xác nhận công việc dừng. Nếu công việc đã commit, trạng thái có thể là completed dù client vừa gửi yêu cầu hủy.

## 18. Kiểm thử timeout, cancellation và compensation

Kiểm thử không chỉ xác minh exception timeout được ném ra. Cần xác minh tác vụ, tài nguyên và tác dụng phụ ở trạng thái nào sau đó.

### 18.1. Kiểm thử timeout

- Dùng fake hoặc stub chậm để xác minh caller hết thời gian đúng theo hợp đồng.
- Xác minh timeout của một bước không vượt deadline toàn request.
- Kiểm tra thời gian chờ connection pool, lock, HTTP và query.
- Tránh kiểm thử dựa vào sleep dài và thời gian hệ thống không ổn định nếu có thể dùng clock hoặc scheduler giả.

### 18.2. Kiểm thử cancellation

- Xác minh tác vụ nhận interrupt hoặc cancellation signal.
- Xác minh vòng lặp dừng tại điểm an toàn.
- Xác minh tài nguyên được đóng.
- Xác minh executor không tiếp tục tích lũy tác vụ bị bỏ quên.
- Kiểm tra trường hợp thư viện bên dưới không phản hồi interrupt.

### 18.3. Kiểm thử ranh giới transaction

- Khi lỗi xảy ra trước commit, xác minh thay đổi database được rollback.
- Khi commit thành công nhưng response bị mất, xác minh retry không tạo bản ghi hoặc khoản thu trùng.
- Khi HTTP hoặc email đã được gửi, xác minh rollback database không bị nhầm là đã thu hồi tác dụng phụ đó.

### 18.4. Kiểm thử Saga và compensation

- Mô phỏng lỗi ở từng bước của Saga.
- Xác minh đúng các compensation được gọi và đúng thứ tự.
- Kiểm tra compensation có thể retry và có idempotent không.
- Kiểm tra compensation thất bại và cách chuyển sang trạng thái cần can thiệp.
- Kiểm tra message trùng hoặc đến sai thứ tự.

### 18.5. Kiểm thử deadline propagation

Tạo chuỗi service giả lập có độ trễ. Xác minh mỗi hop nhận ngân sách còn lại, không reset timeout gốc và dừng khi deadline hết.

## 19. Những lỗi thiết kế thường gặp

**Đặt timeout ở client và cho rằng server đã dừng.** Server có thể tiếp tục chạy và commit sau khi client bỏ cuộc.

**Dùng timeout của Future như cancellation.** Future có thể hoàn tất exceptionally trong khi tác vụ gốc vẫn chạy.

**Bắt InterruptedException rồi bỏ qua.** Tín hiệu hủy bị mất và công việc tiếp tục.

**Retry thao tác không idempotent.** Một request timeout có thể đã tạo tác dụng phụ; retry có thể tạo thêm giao dịch.

**Rollback database để kỳ vọng email hoặc HTTP request biến mất.** Tác dụng phụ bên ngoài transaction không được rollback cục bộ.

**Dùng timeout riêng cho từng hop mà không có deadline tổng.** Tổng thời gian có thể vượt xa SLA của request gốc.

**Không cleanup khi bị hủy.** Connection, file handle, lock hoặc permit có thể bị giữ lại.

**Compensation được xem là rollback hoàn hảo.** Hành động bù trừ có thể thất bại, đến trễ hoặc chỉ khôi phục trạng thái tương đương về nghiệp vụ.

**Retry không giới hạn.** Hệ thống có thể khuếch đại sự cố và làm cạn tài nguyên.

**Không lưu trạng thái của tác vụ dài.** Sau timeout hoặc mất kết nối, client không biết thao tác đã hoàn tất, đang chạy hay đã bị hủy.

## 20. Quy trình thiết kế timeout và side effects

Một quy trình thực tế:

1. Liệt kê các bước chờ tài nguyên, I/O và dịch vụ bên ngoài.
2. Đặt timeout riêng cho từng ranh giới có thể bị treo.
3. Định nghĩa deadline tổng và cách truyền thời gian còn lại.
4. Xác định API hoặc đoạn mã có thể phản hồi cancellation.
5. Chọn điểm an toàn để kiểm tra interrupt và cleanup.
6. Xác định transaction nào bảo vệ các thay đổi database.
7. Liệt kê tác dụng phụ bên ngoài transaction.
8. Dùng idempotency cho thao tác có thể được retry.
9. Thiết kế compensation hoặc Saga khi cần thu hồi về mặt nghiệp vụ.
10. Dùng outbox khi cần phát event gắn với commit database.
11. Ghi nhận trạng thái và kết quả để caller có thể truy vấn lại.
12. Kiểm thử timeout, cancellation, rollback, retry và compensation riêng biệt.

## 21. Nhìn theo lập trình khai báo

Một hợp đồng xử lý có thể mô tả:

- Request phải hoàn tất trong một deadline.
- Mỗi lời gọi phụ thuộc có timeout tối đa.
- Tác vụ phải phản hồi cancellation tại các điểm an toàn.
- Tài nguyên phải được giải phóng khi kết thúc hoặc hủy.
- Các thay đổi database phải nằm trong transaction phù hợp.
- Tác dụng phụ bên ngoài phải có idempotency hoặc compensation.
- Trạng thái cuối phải có thể quan sát và truy vấn.

Runtime và framework thực thi các cơ chế tương ứng: executor quản lý tác vụ, interrupt truyền tín hiệu hủy, HTTP client giới hạn thời gian chờ, database quản lý transaction, còn application workflow điều phối retry hoặc compensation.

Khai báo timeout không làm tác dụng phụ tự biến mất. Thiết kế cần chỉ rõ điều gì được bảo vệ bởi transaction, điều gì chỉ có thể yêu cầu hủy và điều gì phải được bù trừ bằng một hành động nghiệp vụ mới.

## 22. Kết luận

Timeout giới hạn thời gian chờ; deadline giới hạn tổng thời gian của luồng xử lý; cancellation yêu cầu công việc dừng; rollback hoàn tác thay đổi trong phạm vi transaction; compensation tạo hành động mới để khôi phục trạng thái nghiệp vụ sau tác dụng phụ đã xảy ra.

Trong Java, interrupt và Future cancellation thường là cơ chế hợp tác. Timeout của CompletableFuture không tự bảo đảm tác vụ nền đã dừng. HTTP client có thể ngừng chờ trong khi server vẫn xử lý request. Transaction database không thể tự thu hồi email, message hoặc thanh toán đã được hệ thống bên ngoài chấp nhận. Để hệ thống đáng tin cậy, cần truyền deadline, cleanup đúng cách, dùng idempotency cho retry, thiết kế compensation hoặc Saga khi cần, và kiểm thử riêng từng ranh giới tác dụng phụ.
