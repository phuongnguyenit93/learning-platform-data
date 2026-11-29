# Quản lý kết nối, vòng đời máy khách và tài nguyên

Trong ứng dụng Java, một lệnh Redis thường chỉ dài vài dòng, nhưng tài nguyên phía sau nó sống lâu hơn nhiều: socket TCP, phiên TLS, trạng thái xác thực, thread I/O, bộ đệm, bộ định thời và connection pool. Nếu tạo lại các tài nguyên đó cho mỗi request, chia sẻ sai đối tượng hoặc đóng sai thời điểm, ứng dụng có thể cạn kết nối và tăng độ trễ dù Redis còn nhiều năng lực.

Thiết kế vòng đời cần trả lời ba câu hỏi: đối tượng nào được dùng chung, đối tượng nào được mượn riêng cho một thao tác, và thành phần nào chịu trách nhiệm đóng chúng. Các câu trả lời phụ thuộc mô hình client. Bài học đối chiếu cách dùng Lettuce, Jedis và tài nguyên do Spring quản lý, rồi nối chúng với timeout, giới hạn tải, reconnect và shutdown.

## 1. Phân biệt client, connection và command facade

Không nên gọi mọi đối tượng trong thư viện là “kết nối”. Chúng có vai trò khác nhau:

| Thành phần | Vai trò | Vòng đời thường gặp |
|---|---|---|
| Client cấp cao | Cấu hình, tạo kết nối, quản lý tài nguyên và topology | Sống cùng ứng dụng hoặc một cấu hình Redis |
| Kết nối vật lý | Kênh tới một Redis endpoint, có trạng thái riêng | Sống lâu hoặc được pool quản lý |
| Kết nối logic/cụm | Trừu tượng có thể điều hướng tới nhiều node | Sống cùng thành phần dùng nó |
| Command facade | API đồng bộ, bất đồng bộ hoặc reactive trên một kết nối | Phụ thuộc đối tượng kết nối bên dưới |
| Connection pool | Quản lý tập kết nối có thể mượn và trả | Sống cùng ứng dụng |
| Lease từ pool | Quyền sử dụng một tài nguyên đang mượn | Chỉ bao trùm thao tác cần thiết |
| Tài nguyên I/O dùng chung | Event loop, executor, timer, bộ phân giải tên | Do chủ sở hữu đã định quản lý |

Một facade bất đồng bộ không đồng nghĩa một socket mới. Một client Cluster cũng không nhất thiết chỉ có một socket: có thể có các kết nối tới nhiều node và kênh phục vụ topology hoặc các chức năng khác.

Mục tiêu không phải luôn dùng đúng một connection hay luôn dùng pool. Mục tiêu là dùng mô hình chia sẻ mà client hỗ trợ, giữ trạng thái theo kết nối trong phạm vi riêng và đặt giới hạn tài nguyên phù hợp.

## 2. Hai mô hình phổ biến: chia sẻ và mượn riêng

### 2.1. Lettuce và kết nối được multiplex

Lettuce hỗ trợ kết nối có trạng thái với khả năng dùng từ nhiều thread cho các thao tác được phép chia sẻ. Nhiều lệnh thông thường có thể được điều phối qua cùng một kết nối, thay vì mỗi thread giữ một socket riêng.

Với các lệnh độc lập như `GET`, `SET`, `HGET` hoặc `ZADD`, một kết nối dùng chung có thể là lựa chọn phù hợp. Điều này không có nghĩa mọi chuỗi thao tác trên kết nối đó đều an toàn khi trộn giữa các request.

Các trường hợp cần tách riêng gồm:

- Lệnh blocking như `BLPOP` hoặc `XREADGROUP BLOCK`.
- Workflow dùng trạng thái `WATCH`, `MULTI`, `EXEC` hoặc `DISCARD`.
- Thao tác thay đổi database của kết nối bằng `SELECT`.
- Chế độ batch điều khiển flush thủ công.
- Subscription có vòng đời riêng và lưu lượng riêng.

Một lệnh blocking có thể giữ đường xử lý của kết nối, làm các lệnh không liên quan phải chờ. Trạng thái transaction cũng thuộc kết nối, không thuộc riêng một thread Java gọi API.

### 2.2. Jedis và tài nguyên mượn từ pool

Đối tượng `Jedis` trực tiếp thường đại diện cho một kết nối và không nên được nhiều thread dùng chung đồng thời. Mẫu phổ biến là giữ `JedisPool` lâu dài, mượn một `Jedis` cho thao tác, rồi trả lại bằng `close()` trong try-with-resources.

Các lớp cấp cao như `JedisPooled` hoặc `JedisCluster` có mô hình quản lý kết nối riêng và có thể được chia sẻ theo hợp đồng của chúng. Không suy luận rằng vì đối tượng quản lý pool dùng chung được nên mọi `Jedis` được lấy ra từ pool cũng dùng chung được.

| Mô hình | Đối tượng dùng chung | Đối tượng dùng riêng |
|---|---|---|
| Lettuce thông thường | Client và kết nối phù hợp cho lệnh độc lập | Kết nối cho trạng thái hoặc blocking đặc biệt |
| JedisPool | Pool | `Jedis` đang mượn |
| JedisPooled | Đối tượng quản lý pooled client | Tài nguyên nội bộ theo hợp đồng API |
| Spring Data Redis | Các bean được cấu hình cho chia sẻ | Connection/callback theo cơ chế framework |

Cần đọc hợp đồng của phiên bản thư viện đang dùng trước khi áp dụng một giả định cho mọi lớp có tên Redis. Các ví dụ dưới đây tập trung vào vòng đời, không thay thế cấu hình bảo mật và timeout của môi trường triển khai.

## 3. Tạo tài nguyên ở biên vòng đời ứng dụng

Một thiết kế thông thường có các bước:

```text
Khởi động
    -> đọc cấu hình và bí mật
    -> tạo client hoặc pool
    -> tạo kết nối cần giữ lâu
    -> xác minh mức sẵn sàng cần thiết
    -> nhận request

Phục vụ
    -> dùng chung tài nguyên cấp ứng dụng
    -> mượn tài nguyên ngắn hạn khi cần
    -> giới hạn số tác vụ đang bay

Dừng
    -> ngừng nhận việc mới
    -> hoàn tất hoặc chuyển giao việc đang chạy
    -> đóng connection/pool
    -> đóng client và tài nguyên I/O do mình sở hữu
```

Không tạo client hoặc pool bên trong mỗi controller request. Việc này kéo theo thiết lập TCP, TLS, xác thực và có thể tạo thêm thread cùng bộ đệm. Nếu chỉ đóng một phần tài nguyên, ứng dụng còn có thể rò rỉ socket hoặc giữ JVM không thoát.

Không dùng một biến static tùy tiện như cách duy nhất để giải quyết vòng đời. Dependency injection hoặc một thành phần hạ tầng có chủ sở hữu rõ ràng giúp kiểm soát cấu hình, test và thứ tự shutdown tốt hơn.

### 3.1. Ví dụ Lettuce với phạm vi sở hữu rõ ràng

Đoạn mã dùng các API cơ bản của Lettuce để minh họa ai đóng connection và ai đóng client:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;

public final class LettuceLifecycleExample {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
                .redis("127.0.0.1", 6379)
                .withTimeout(Duration.ofSeconds(2))
                .build();

        RedisClient client = RedisClient.create(uri);
        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                connection.sync().setex("demo:lifecycle", 60, "ready");
                String value = connection.sync().get("demo:lifecycle");
                System.out.println(value);
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Chương trình nhỏ đóng tài nguyên khi hoàn tất. Trong server, phạm vi `try` tương ứng với toàn bộ thời gian phục vụ, không phải từng HTTP request. Nếu `connect()` thất bại, khối `finally` ngoài vẫn đóng client đã tạo.

`connection.sync()` là một facade trên kết nối, không phải tài nguyên kết nối mới cần đóng sau mỗi lệnh. Đóng connection dùng chung ngay sau một lần `GET` sẽ làm các request khác mất đường truy cập.

### 3.2. Ví dụ JedisPool và lease ngắn hạn

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class ProductCache {
    private final JedisPool pool;

    public ProductCache(JedisPool pool) {
        this.pool = pool;
    }

    public String find(String productId) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.get("product:" + productId);
        }
    }
}
```

`ProductCache` nhận pool từ bên ngoài, nên không tự đóng pool trong `find()`. Chủ sở hữu pool đóng nó khi ứng dụng dừng.

Với tài nguyên lấy từ `JedisPool`, `jedis.close()` thông thường trả tài nguyên về pool theo cơ chế của thư viện. Nó không có cùng ý nghĩa vòng đời với việc đóng một `Jedis` tạo trực tiếp, không thuộc pool.

Try-with-resources bảo đảm đường trả tài nguyên cả khi `GET` ném lỗi. Không giữ tham chiếu `Jedis` rồi dùng tiếp sau khi đã ra khỏi phạm vi mượn; lúc đó pool có thể đã giao tài nguyên cho tác vụ khác.

## 4. Chia sẻ an toàn khác với cô lập trạng thái

Một kết nối dùng chung có thể an toàn khi gửi từng lệnh độc lập nhưng không bảo đảm một chuỗi lệnh của request A không bị xen bởi request B.

Ví dụ trạng thái transaction:

```text
Request A: MULTI
Request B: SET unrelated:key value
Request A: SET account:1 value
Request A: EXEC
```

Nếu các lệnh đi vào cùng connection không có cơ chế cô lập workflow, lệnh của B có thể bị đưa vào transaction ngoài ý muốn. Việc Redis thực thi lệnh tuần tự không giải quyết quyền sở hữu chuỗi lệnh ở phía Java.

Với `WATCH` và transaction, giữ riêng một connection hoặc lease trong toàn bộ workflow: đặt watch, đọc điều kiện, tạo transaction, thực thi hoặc hủy. Không trả connection về pool ở giữa.

Cũng không thay `SELECT` theo tenant trên một connection dùng chung. Database là trạng thái của connection; request khác có thể dùng nhầm database. Redis Cluster chỉ hỗ trợ database 0, nên một thiết kế dựa vào nhiều database còn không chuyển nguyên trạng sang Cluster được.

Chế độ flush thủ công trong Lettuce cũng cần phạm vi riêng. Tắt auto-flush trên connection đang được nhiều tác vụ chia sẻ có thể khiến lệnh của request khác nằm lại trong bộ đệm. Với API đồng bộ, chờ kết quả trước khi flush còn có thể tạo tình huống tự chờ chính mình.

Nếu một connection đã vào trạng thái không rõ sau lỗi workflow, không trả nó như tài nguyên sạch chỉ vì ứng dụng đã bắt ngoại lệ. Dùng cơ chế hủy, reset hoặc loại tài nguyên của client theo hợp đồng của phiên bản đang dùng.

## 5. Dành tài nguyên riêng cho công việc có vòng đời dài

### 5.1. Blocking và Streams

Một vòng đọc:

```redis
XREADGROUP GROUP invoice-v1 invoice-worker-1 BLOCK 2000 COUNT 20 STREAMS orders:stream >
```

có thể chờ dữ liệu tới hai giây. Cần kết nối và timeout phù hợp, cùng đường dừng vòng đọc khi shutdown. Không để các `GET` phục vụ HTTP phải xếp sau một lệnh đọc blocking không liên quan trên cùng đường kết nối.

`BLOCK 0` chờ không giới hạn ở phía Redis. Khi chọn cách này, phải có cơ chế hủy hoặc đóng connection được sở hữu riêng; không trông chờ một cờ Java tự đánh thức lệnh đang bị chặn.

Việc đóng connection không thay thế xử lý nghiệp vụ. Với consumer group, thông điệp đã giao nhưng chưa `XACK` vẫn cần được phục hồi qua pending và claim khi tiến trình chết.

### 5.2. Pub/Sub

Subscription có vòng đời và lưu lượng riêng. Dùng đối tượng hoặc connection chuyên cho Pub/Sub giúp quản lý subscribe, reconnect, callback và shutdown rõ ràng. Khả năng trộn lệnh trên một connection phụ thuộc giao thức và client; không nên lấy nó làm lý do để ghép mọi tác vụ vào một tài nguyên chung.

Callback nhận thông điệp không nên thực hiện công việc blocking dài trên thread I/O. Chuyển việc nặng sang executor có giới hạn và có chính sách khi hàng đợi đầy.

## 6. Pool là một giới hạn tải, không chỉ là bộ đệm socket

Các tham số cần xác định gồm:

| Tham số khái niệm | Vai trò |
|---|---|
| Số tài nguyên tối đa | Giới hạn kết nối của pool và số lease đồng thời |
| Số idle tối đa | Giới hạn kết nối để không dùng sau khi trả |
| Số idle tối thiểu | Mục tiêu giữ sẵn tùy cơ chế khởi tạo và bảo trì |
| Thời gian chờ mượn | Giới hạn thời gian request đợi khi pool cạn |
| Kiểm tra tài nguyên | Phát hiện connection không còn hợp lệ |
| Bảo trì idle | Loại hoặc kiểm tra tài nguyên lâu không dùng |

Tên và kiểu API cấu hình phụ thuộc thư viện, phiên bản và framework. Không sao chép một tên thuộc tính từ pool khác rồi giả định nó có cùng ý nghĩa.

`minIdle` không nhất thiết làm mọi connection được tạo ngay tại startup. Việc tạo sẵn còn phụ thuộc cấu hình và cơ chế bảo trì. Tương tự, pool rỗng không nhất thiết đồng nghĩa Redis hết khả năng phục vụ; có thể ứng dụng giữ lease quá lâu.

### 6.1. Ước lượng số kết nối

Một ước lượng theo định luật Little là:

```text
số lease đang dùng trung bình
    ≈ số lượt mượn mỗi giây × thời gian giữ lease trung bình
```

Ví dụ 4.000 lượt mượn/giây, mỗi lượt giữ 4 ms, cho mức trung bình khoảng 16 lease đồng thời. Đây là điểm bắt đầu để đo tải, không phải kết luận rằng pool 16 luôn đủ. Cần tính biến động, độ trễ đuôi, timeout và dư địa cho lỗi.

Nếu một lease chứa nhiều lệnh, thời gian giữ phải bao gồm cả workflow. Nếu ứng dụng mượn connection rồi chờ một API ngoài 500 ms, thời gian đó cũng chiếm pool dù Redis chỉ làm việc 1 ms.

Nên giới hạn phạm vi mượn vào phần thực sự cần Redis. Không giữ connection qua bước gọi cơ sở dữ liệu hoặc xử lý CPU nếu không có lý do cần giữ trạng thái cùng connection.

### 6.2. Pool quá lớn cũng có chi phí

Tăng pool có thể chuyển hàng đợi từ Java sang Redis, làm tăng số kết nối, bộ đệm, áp lực mạng và chi phí reconnect. Nó không tự tăng năng lực thực thi của một shard vượt giới hạn của shard đó.

Đối với Lettuce, không mặc định cần một connection cho mỗi thread để đạt throughput. Có thể bắt đầu từ kết nối chia sẻ phù hợp, đo độ trễ và chỉ thêm pool hoặc connection khi có nhu cầu cô lập hay nút thắt đã xác định.

## 7. Đặt timeout thành một ngân sách nhất quán

Một request có thể trải qua nhiều thời gian chờ:

```text
chờ executor
    + chờ mượn pool
    + DNS/TCP/TLS/xác thực khi cần tạo kết nối
    + chờ gửi lệnh và nhận phản hồi
    + retry hoặc reconnect
    + xử lý kết quả
```

Nếu deadline HTTP là 800 ms nhưng chỉ riêng thời gian chờ pool đã là 2 giây, cấu hình không phù hợp với deadline. Cần đặt giới hạn cho từng phần và kiểm soát tổng thời gian thực tế, kể cả các lần thử lại.

Các timeout khác nhau giải quyết các điểm khác nhau:

- Connection timeout giới hạn giai đoạn thiết lập kết nối theo API tương ứng.
- Pool wait timeout giới hạn lúc chờ quyền mượn tài nguyên.
- Command hoặc socket read timeout giới hạn một phần đường thực thi và chờ phản hồi theo client.
- Timeout nghiệp vụ giới hạn toàn bộ thao tác ứng dụng.

Đừng giả định một timeout bao trùm mọi giai đoạn. Với lệnh blocking, timeout phía client phải tính đến thời gian BLOCK và dư địa phù hợp; cấu hình ngắn hơn có thể làm vòng đọc timeout liên tục dù Redis đang hoạt động đúng.

Timeout không chứng minh lệnh chưa được thực thi. Nếu `INCR` hoặc một lần thanh toán qua workflow bị mất phản hồi, retry mù quáng có thể tạo tác dụng phụ lặp. Reconnect và retry cần dựa trên tính idempotent cùng khả năng xác định kết quả, không chỉ dựa vào loại ngoại lệ.

## 8. Bất đồng bộ vẫn cần giới hạn số tác vụ

Lettuce có API bất đồng bộ giúp tránh giữ một thread ứng dụng cho mọi thời gian chờ I/O. Tuy nhiên, nếu tạo future vô hạn, ứng dụng vẫn tiêu tốn bộ nhớ cho lệnh, payload, callback và kết quả chờ.

Cần giới hạn số lệnh đang bay, kích thước batch và hàng đợi công việc. Khi downstream chậm, hệ thống phải giảm tốc độ nhận, từ chối có kiểm soát hoặc dùng một đường lưu bền phù hợp với nghiệp vụ.

Callback có thể được chạy trên thread hoàn tất I/O. Không gọi cơ sở dữ liệu đồng bộ, chờ khóa dài hoặc gọi `.join()` trên một chuỗi phụ thuộc chưa hoàn tất từ thread đó.

Ví dụ ý tưởng chuyển công việc nặng sang executor do ứng dụng quản lý:

```java
var result = connection.async()
        .get("product:815")
        .thenApplyAsync(this::decodeAndEnrich, businessExecutor);
```

Executor phải có giới hạn và chính sách xử lý khi từ chối tác vụ. Việc gọi `thenApplyAsync` không tự khiến downstream có năng lực vô hạn.

Virtual thread có thể giảm chi phí giữ thread khi dùng API blocking trong một số mô hình Java, nhưng không tạo thêm socket, bộ nhớ Redis hay năng lực downstream. Pool và số tác vụ đang bay vẫn cần giới hạn.

## 9. Reconnect và kiểm tra sức khỏe

Một client có cơ chế reconnect không đồng nghĩa ứng dụng không cần xử lý sự cố. Khi mạng ngắt hoặc Redis failover, có thể xuất hiện:

- Connection chưa thiết lập lại.
- Lệnh đang chờ chưa có kết quả rõ ràng.
- Lệnh bị từ chối hoặc bị giữ chờ theo cấu hình.
- Một phần topology thay đổi trong Cluster.
- Trạng thái subscription hoặc workflow cần được khôi phục.

Tùy chọn reconnect, xếp hàng khi mất kết nối và retry khác nhau theo client và phiên bản. Cần xác định hành vi được dùng và đưa nó vào deadline, giới hạn bộ nhớ và chính sách idempotency.

Không tự tạo client mới trong mỗi catch chỉ để “kết nối lại”. Nhiều request lỗi cùng lúc có thể tạo bão kết nối, để lại client cũ chưa đóng và làm sự cố nặng thêm. Nếu cần thay một client cấp ứng dụng, phải có điều phối và đóng tài nguyên cũ sau khi chuyển giao đúng cách.

Kiểm tra `isOpen()` hoặc `PING` không bảo đảm lệnh ngay sau đó sẽ thành công; kết nối có thể lỗi giữa hai thời điểm. Health check hữu ích cho quan sát và readiness, còn từng thao tác vẫn phải xử lý lỗi.

`testOnBorrow` có thể phát hiện một số connection hỏng trước khi dùng, nhưng cũng thêm chi phí và không loại bỏ lỗi giữa chừng. Chọn kiểm tra lúc mượn, lúc idle hoặc khi dùng theo đặc điểm mạng và SLO; không mặc định gửi một `PING` trước mọi `GET`.

Socket keepalive và chính sách idle của proxy, load balancer hoặc firewall cũng cần tương thích. Một connection nằm idle lâu có thể đã bị hạ tầng trung gian đóng dù ứng dụng chưa phát hiện.

## 10. Tài nguyên trong Redis Cluster và nhiều instance

Một giới hạn pool có thể áp dụng cho từng pool hoặc từng node, tùy client. Số kết nối toàn hệ thống cần tính cả:

```text
số instance ứng dụng
    × số client hoặc pool mỗi instance
    × số endpoint/node được kết nối
    × mức kết nối theo mô hình của client
```

Đây là khung kiểm kê, không phải công thức chính xác cho mọi client. Cần cộng thêm subscription, vòng đọc blocking, Sentinel hoặc topology, replica được đọc và công cụ vận hành.

Ví dụ mỗi pod tạo nhiều pool cho cùng một Redis chỉ vì các lớp service tự khởi tạo riêng sẽ làm tổng socket tăng theo số lớp, không chỉ theo số pod. Tái sử dụng client hoặc pool theo cấu hình giúp kiểm soát điều này.

Khi triển khai cuốn chiếu, số pod cũ và mới có thể cùng tồn tại. Giới hạn kết nối phía Redis và tài nguyên máy chủ phải đủ cho giai đoạn chồng lấn, không chỉ cho số pod sau khi rollout hoàn tất.

Client Cluster cần hiểu topology, redirect và chuyển slot. Một client standalone kết nối vào một node không tự có đầy đủ hành vi của client Cluster chỉ vì endpoint đó thuộc Cluster.

## 11. Bảo mật và cấu hình là một phần của vòng đời

Thông tin host, port, username, mật khẩu, TLS và timeout nên được cung cấp từ cấu hình có quản lý. Không ghi credential vào mã nguồn hoặc log nguyên URI chứa bí mật.

Khi dùng TLS, xác minh chứng chỉ và hostname theo cấu hình triển khai. Thiết lập kết nối tốn thêm chi phí là lý do giữ tài nguyên hợp lý, không phải lý do tắt xác minh.

Xoay vòng credential hoặc thay endpoint có thể cần reconnect hoặc thay client theo khả năng thư viện. Cần quy trình cập nhật có điều phối, tránh một instance tiếp tục giữ tài nguyên cũ mãi hoặc mỗi request tự tạo tài nguyên khác nhau.

Connection name hữu ích để nhận diện ứng dụng và instance trong chẩn đoán. Nó thuộc kết nối vật lý, nên đặt theo chủ sở hữu connection; không thay tên theo từng request trên một connection được nhiều request chia sẻ.

## 12. Khi Spring sở hữu tài nguyên

Với Spring Data Redis, `RedisConnectionFactory`, client và template thường được quản lý như bean. Sau khi cấu hình phù hợp, template có thể được dùng chung theo hợp đồng của framework.

Không đóng connection factory hoặc client do Spring quản lý ở cuối một service method. Điều đó có thể làm mọi bean khác mất Redis. Nếu dùng các callback hoặc API cấp thấp, phải tuân theo cách framework cấp và giải phóng connection, thay vì trộn thủ công hai mô hình sở hữu.

Phân biệt hai tình huống:

| Tình huống | Ai chịu trách nhiệm vòng đời |
|---|---|
| Inject bean do container tạo và quản lý | Container theo cấu hình bean |
| Service tự tạo thêm client hoặc pool | Thành phần tạo phải đăng ký và thực hiện cleanup |
| Tài nguyên I/O được chủ động chia sẻ cho nhiều client | Chủ sở hữu chung đóng sau khi các client đã dừng |
| Connection được mượn trong callback theo framework | Cơ chế callback/framework, trừ khi hợp đồng yêu cầu khác |

Nếu tự khai báo bean có phương thức đóng, cấu hình destroy method và thứ tự phụ thuộc phù hợp. Tránh một tài nguyên vừa bị Spring đóng vừa bị một service không sở hữu nó đóng sớm trong lúc ứng dụng còn phục vụ.

## 13. Shutdown theo đúng thứ tự

Đóng tài nguyên là bước cuối của việc ngừng phục vụ, không phải bước đầu tiên.

Một trình tự phù hợp:

1. Chuyển readiness và ngừng nhận công việc mới.
2. Dừng các vòng đọc hoặc lịch tạo tác vụ mới.
3. Chờ công việc đang chạy hoàn tất trong thời gian giới hạn.
4. Hoàn tất các xác nhận hoặc chuyển giao đã đủ điều kiện.
5. Đóng các connection chuyên dụng và trả tài nguyên đang mượn.
6. Đóng pool, connection dùng chung và client thuộc quyền sở hữu.
7. Đóng tài nguyên I/O được ứng dụng tạo và chia sẻ sau cùng.

Nếu hết thời gian chờ, xác định đường phục hồi của công việc còn lại. Với Streams, không `XACK` những thông điệp chưa hoàn tất chỉ để tiến trình thoát sạch; để cơ chế pending và idempotency phục hồi theo thiết kế.

Nếu tự tạo `ClientResources` rồi đưa cho nhiều Lettuce client, cần quản lý vòng đời tài nguyên chung rõ ràng. Đóng một client không nên làm mất tài nguyên mà các client khác còn dùng; khi mọi client đã dừng, chủ sở hữu chung mới giải phóng tài nguyên đó theo API tương ứng.

Lỗi khi đóng không nên che mất hoàn toàn lỗi khởi tạo hoặc lỗi xử lý trước đó. Với cleanup nhiều tài nguyên, dùng cấu trúc đảm bảo các bước còn lại vẫn được thử và giữ được thông tin ngoại lệ cần điều tra.

## 14. Quan sát để phát hiện quản lý tài nguyên sai

Các chỉ số nên theo dõi:

- Số kết nối thực tế phía Redis theo ứng dụng và tổng hệ thống.
- Pool active, idle, số người chờ, thời gian mượn và số lần hết hạn chờ.
- Thời gian giữ lease, không chỉ thời gian lệnh Redis.
- Số lệnh đang bay, kích thước hàng đợi client và executor.
- Số reconnect, connect failure, command timeout và lỗi xác thực.
- Số thread, event loop và mức dùng bộ nhớ trực tiếp khi có liên quan.
- Độ trễ lệnh phía client và thời gian thực thi quan sát phía Redis.

Một số mẫu chẩn đoán:

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| Pool active luôn chạm trần, Redis còn nhẹ | Lease giữ quá lâu, rò rỉ trả tài nguyên hoặc pool quá nhỏ |
| Số kết nối tăng sau mỗi request | Tạo client/pool sai phạm vi hoặc không đóng |
| Thread I/O tăng theo thời gian | Tạo nhiều client hay tài nguyên event loop bị rò rỉ |
| GET chậm khi bắt đầu đọc blocking | Chia sẻ connection không phù hợp |
| Nhiều timeout sau khi tăng concurrency | Thiếu giới hạn lệnh đang bay hoặc downstream/Redis đã quá tải |
| JVM không thoát sau khi công việc kết thúc | Client, pool, executor hoặc tài nguyên chung chưa được đóng |
| Lỗi bùng lên trong rollout | Tổng kết nối chồng lấn hoặc shutdown đóng tài nguyên quá sớm |

Số liệu Redis không thay thế số liệu client. Slow log không phản ánh toàn bộ thời gian chờ pool, executor, mạng hoặc callback Java. Cần nối các tầng để biết tài nguyên nào đang giữ request.

## 15. Các tình huống cần kiểm chứng

Có thể kiểm tra vòng đời bằng các tình huống cụ thể:

1. Khởi tạo connection thất bại: client đã tạo vẫn được cleanup.
2. Lệnh trong một lease ném lỗi: tài nguyên được trả hoặc loại đúng theo pool.
3. Pool cạn: request hết thời gian chờ trong ngân sách, không chờ vô hạn.
4. Nhiều thread gọi lệnh độc lập: không chia sẻ một đối tượng không hỗ trợ concurrent use.
5. Transaction chạy cùng lưu lượng thường: connection được cô lập, không trộn lệnh ngoài ý muốn.
6. Redis ngắt rồi nối lại: số client và thread không tăng mãi sau các lần lỗi.
7. Vòng đọc blocking đang chờ khi shutdown: ứng dụng dừng được trong thời gian đã định.
8. Tác vụ đang commit khi shutdown: không đóng đường xác nhận trước khi hoàn tất xử lý hợp lệ.
9. Rollout có pod cũ và mới cùng chạy: tổng kết nối vẫn trong năng lực đã dự tính.
10. Container đóng bean: không còn một thành phần khác tiếp tục dùng tài nguyên đã bị đóng.

Một thiết kế vòng đời tốt ghi rõ quyền sở hữu, phạm vi chia sẻ, phạm vi mượn và thứ tự đóng. Khi kết hợp với timeout có ngân sách, giới hạn tác vụ và quan sát đầy đủ, Redis client trở thành tài nguyên ổn định của ứng dụng Java thay vì một nguồn rò rỉ và độ trễ khó giải thích.