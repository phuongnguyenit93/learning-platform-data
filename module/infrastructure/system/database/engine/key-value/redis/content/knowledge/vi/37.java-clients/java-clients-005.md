# Kết nối dùng chung, connection pool và lệnh chặn

Một ứng dụng Java có thể vừa đọc cache bằng `GET`, vừa cập nhật Hash, vừa chờ công việc bằng `BLPOP` hoặc `XREADGROUP BLOCK`. Các thao tác cùng dùng Redis nhưng không có cùng đặc điểm sử dụng kết nối. Nếu chúng bị ghép vào một đường kết nối không phù hợp, một lệnh chờ dữ liệu có thể làm request cache bị chậm dù bản thân `GET` rất nhanh.

Lựa chọn kết nối dùng chung hay pool cần dựa trên hợp đồng thread safety của client, trạng thái theo connection, thời gian giữ tài nguyên và yêu cầu cô lập giữa các workload. Bài học tập trung vào những quyết định này trong Java với Lettuce và Jedis, cùng cách giới hạn tải, chọn timeout và xử lý shutdown cho các lệnh chặn.

## 1. Bốn ý nghĩa khác nhau của việc bị chặn

Cần phân biệt các hiện tượng trước khi chọn giải pháp:

| Hiện tượng | Thành phần phải chờ | Ví dụ |
|---|---|---|
| Gọi API Java đồng bộ | Thread gọi API chờ phản hồi | `sync.get(key)` |
| Lệnh Redis chờ dữ liệu | Một client connection bị đặt vào trạng thái chờ | `BLPOP jobs 2`, `XREADGROUP BLOCK 2000` |
| Lệnh Redis thực thi quá lâu | Redis node/shard bận thực thi | Một script hoặc thao tác dữ liệu quá nặng |
| Callback làm nghẽn I/O | Thread hoàn tất I/O phía Java bị giữ | Gọi API HTTP đồng bộ trong callback |

`GET` là lệnh không chờ dữ liệu xuất hiện, nhưng gọi `GET` qua API đồng bộ vẫn làm thread Java đợi kết quả mạng. Ngược lại, `BLPOP` có thể chờ công việc mà không làm toàn bộ Redis server ngừng phục vụ mọi connection khác.

Một lệnh blocking chờ trên connection A không đồng nghĩa mọi lệnh trên connection B cũng phải chờ cùng sự kiện. Tuy nhiên, nếu Redis đang bận thực thi một lệnh CPU rất nặng, việc mở connection khác không tự tạo thêm năng lực xử lý cho cùng node.

Giải pháp phải khớp nguyên nhân: tách connection cho lệnh blocking, giảm công việc trên thread I/O, giới hạn tải hoặc tối ưu lệnh nặng là những việc khác nhau.

## 2. Kết nối dùng chung có thể được dùng thế nào?

Lettuce hỗ trợ kết nối có thể được nhiều thread dùng cho các lệnh thông thường theo hợp đồng của client. Nó điều phối lệnh và phản hồi trên kết nối, giúp nhiều tác vụ không cần giữ một socket riêng cho từng thread.

Một mẫu dùng chung phù hợp là nhiều request độc lập cùng gửi:

```text
GET product:815
HGET user:42 locale
SET session:abc ...
ZADD ranking ...
```

Ứng dụng cần giới hạn số lệnh đang bay và bảo đảm codec, callback, dữ liệu truyền vào phù hợp với concurrent use. Khả năng dùng chung không có nghĩa không giới hạn bộ nhớ hay không cần deadline.

Đối với đối tượng `Jedis` trực tiếp, không nên cho nhiều thread đồng thời dùng một instance. Mẫu phổ biến là chia sẻ `JedisPool`, rồi mỗi tác vụ mượn một `Jedis` trong phạm vi ngắn. Những lớp quản lý cấp cao như `JedisPooled` hoặc `JedisCluster` có hợp đồng chia sẻ riêng; cần phân biệt chúng với một connection đang mượn.

| Đối tượng | Cách chia sẻ thông thường |
|---|---|
| Lettuce client | Dùng chung theo cấu hình và vòng đời ứng dụng |
| Lettuce connection cho lệnh độc lập | Có thể dùng chung theo hợp đồng API |
| JedisPool | Dùng chung làm bộ quản lý tài nguyên |
| Jedis đang mượn từ pool | Một chủ sở hữu trong thời gian mượn |
| Kết nối blocking chuyên dụng | Thuộc vòng đọc hoặc thành phần được chỉ định |

Thread safety chỉ nói rằng các lời gọi được thư viện xử lý an toàn ở mức đối tượng. Nó không biến một chuỗi nhiều lệnh nghiệp vụ thành transaction.

## 3. Vì sao lệnh blocking cần được tách

Giả sử một connection dùng cho cả cache và hàng đợi:

```text
t = 0 ms:    gửi BLPOP jobs:email 2
 t = 5 ms:   gửi GET product:815 trên cùng connection
 t = 2000 ms: BLPOP hết thời gian chờ vì không có job
sau đó:      GET mới có cơ hội hoàn tất qua đường đó
```

Thời điểm cụ thể phụ thuộc client và cách gửi lệnh, nhưng vấn đề là các lệnh không liên quan cùng bị buộc vào một connection đang chờ. Tăng số thread Java không làm connection đó trở thành nhiều connection độc lập.

Có thể dành:

```text
connection hoặc pool phục vụ request nhanh
connection hoặc pool phục vụ vòng đọc blocking
connection riêng khi cần transaction hoặc trạng thái đặc biệt
```

Tách connection giúp cô lập việc chờ và luồng phản hồi. Nó không tạo cách ly tài nguyên Redis hoàn toàn: các workload vẫn có thể tranh CPU, bộ nhớ và mạng trên cùng server.

### 3.1. Không phải mọi consumer đều cần hai connection

Nếu một worker chạy tuần tự:

```text
đọc blocking
nhận dữ liệu, lệnh đọc kết thúc
xử lý và xác nhận
bắt đầu lần đọc tiếp theo
```

thì connection dành riêng cho worker có thể được dùng cho lệnh xác nhận giữa hai lần đọc, theo hợp đồng của client.

Nếu reader nhận xong rồi lập tức bắt đầu một lệnh blocking mới, trong khi các tác vụ xử lý song song cần gửi `XACK`, dùng chung đường đang bị chặn có thể làm xác nhận phải chờ. Khi đó nên có đường connection khác cho xác nhận và các lệnh ngắn.

Số connection blocking cần tính theo số vòng đọc đồng thời, không nhất thiết theo số tác vụ nghiệp vụ. Một reader có thể cấp dữ liệu cho một executor 16 worker mà không cần 16 lệnh đọc blocking cùng lúc.

## 4. Đơn vị thời gian của các lệnh chặn

Hai lệnh có cú pháp khác nhau:

```redis
BLPOP jobs:email 2
XREADGROUP GROUP invoice-v1 invoice-worker-1 BLOCK 2000 COUNT 20 STREAMS orders:stream >
```

Trong ví dụ, `BLPOP` dùng timeout tính bằng giây, còn `BLOCK` của `XREADGROUP` dùng mili giây. Cả hai đều minh họa thời gian chờ khoảng hai giây khi chưa có dữ liệu phù hợp.

Giá trị `0` tương ứng chờ không giới hạn ở phía lệnh blocking. Nếu dùng, cần cơ chế hủy hoặc đóng connection được sở hữu riêng khi dừng ứng dụng.

Timeout phía Redis và timeout phía client không phải một thứ. Một cấu hình minh họa có thể là chờ dữ liệu hai giây và deadline lệnh phía client dài hơn khoảng đó để có dư địa cho mạng và xử lý. Giá trị đúng còn phụ thuộc client, topology và SLO.

Khi client timeout, không suy luận rằng Redis chưa xử lý lệnh. Với lệnh lấy công việc, mất phản hồi có thể dẫn tới trạng thái cần phục hồi.

### 4.1. BLPOP và Streams có cam kết khác nhau

`BLPOP` loại phần tử khỏi List khi lấy được nó. Nếu consumer chết sau đó, Redis không tự có một sổ xác nhận theo group để giao lại phần tử đó.

Nếu cần chuyển nguyên tử từ List nguồn sang một List đang xử lý, có thể xem xét `BLMOVE` ở phiên bản Redis hỗ trợ. Tuy nhiên, ứng dụng vẫn phải thiết kế theo dõi, hoàn tất và phục hồi danh sách đang xử lý.

Với `XREADGROUP` không dùng `NOACK`, Redis lưu mục pending để có thể claim lại. Một vòng đọc mới bằng `>` không tự thu hồi pending của consumer đã chết; cần cơ chế phục hồi riêng.

Vì vậy, tách connection giải quyết vấn đề chờ và tài nguyên. Nó không tự làm mô hình hàng đợi có tính bền vững hoặc chống lặp.

## 5. Connection pool hoạt động như một giới hạn đồng thời

Với pool, tác vụ phải mượn tài nguyên trước khi gửi lệnh. Khi mọi connection đã được giữ, tác vụ mới chờ hoặc bị từ chối theo cấu hình.

```mermaid
flowchart LR
    R[Request Java] --> A[Giới hạn nhận việc]
    A --> P[Pool lệnh nhanh]
    P --> C1[Connection ngắn hạn]
    C1 --> D[Redis]
    W[Vòng đọc công việc] --> B[Pool hoặc connection blocking riêng]
    B --> C2[Connection chờ dữ liệu]
    C2 --> D
```

Các tham số quan trọng là số tài nguyên tối đa, số idle, thời gian chờ mượn, kiểm tra tài nguyên và cơ chế bảo trì. Tên API cấu hình thay đổi theo thư viện; cần ánh xạ đúng khái niệm thay vì coi mọi thuộc tính có chữ `timeout` là tương đương.

Pool vừa giúp tái sử dụng socket vừa đặt trần số lease đồng thời. Tuy nhiên, nếu hàng nghìn request được phép chờ pool không giới hạn, ứng dụng vẫn có thể cạn thread hoặc bộ nhớ. Cần giới hạn cả người chờ và tổng deadline.

### 5.1. Khi lệnh blocking chiếm hết pool

Giả sử pool có tối đa 8 connection. Có 8 reader gọi `BLPOP ... 0` và giữ cả 8 lease. Các request `GET` dùng chung pool không còn tài nguyên để mượn.

Trong tình huống này, Redis có thể còn rất ít tải CPU. Tăng tốc độ Redis không giải quyết việc mọi connection trong pool đã được một workload khác giữ vô hạn.

Hai pool tách biệt với ngân sách rõ ràng giúp bảo vệ lệnh nhanh:

```text
interactivePool: dành cho request ngắn
blockingPool: dành cho số reader đã giới hạn
```

Đặt `minIdle` cho một pool dùng chung không tạo ra phần connection được dành riêng cho request nhanh. Nếu mọi tài nguyên đều thuộc cùng pool, workload blocking vẫn có thể mượn chúng tới giới hạn cho phép.

## 6. Mẫu Jedis: chia sẻ pool, giữ lease đúng phạm vi

Một service cache có thể dùng:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class ProductCache {
    private final JedisPool interactivePool;

    public ProductCache(JedisPool interactivePool) {
        this.interactivePool = interactivePool;
    }

    public String get(String productId) {
        try (Jedis jedis = interactivePool.getResource()) {
            return jedis.get("product:" + productId);
        }
    }
}
```

Pool được tạo ở vòng đời ứng dụng. `close()` trên tài nguyên mượn trả quyền sử dụng về pool theo cơ chế của thư viện. Service không đóng toàn bộ pool sau mỗi request.

Một worker blocking nhận pool khác:

```java
import java.util.List;
import java.util.Optional;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class EmailJobReader {
    private final JedisPool blockingPool;

    public EmailJobReader(JedisPool blockingPool) {
        this.blockingPool = blockingPool;
    }

    public Optional<String> takeOnce() {
        try (Jedis jedis = blockingPool.getResource()) {
            List<String> item = jedis.blpop(2, "jobs:email");
            if (item == null || item.isEmpty()) {
                return Optional.empty();
            }
            return Optional.of(item.get(1));
        }
    }
}
```

Đây là ví dụ về phạm vi tài nguyên, không phải một hàng đợi email hoàn chỉnh có xác nhận. `BLPOP` đã loại công việc khỏi List; một ứng dụng cần bảo đảm phục hồi phải bổ sung thiết kế tương ứng.

Sau mỗi lần chờ hữu hạn, vòng worker có thể kiểm tra tín hiệu dừng trước khi gọi tiếp. Số worker đọc phải phù hợp với trần của blocking pool và giới hạn toàn hệ thống.

### 6.1. Không trả lease trước khi tác vụ bất đồng bộ dùng xong

Cách viết sau sai về vòng đời:

```java
try (Jedis jedis = pool.getResource()) {
    return CompletableFuture.supplyAsync(() -> jedis.get(key), executor);
}
```

Khối `try` kết thúc ngay sau khi tạo future, trong khi lambda có thể chưa chạy. Connection đã được trả về pool và có thể đang thuộc tác vụ khác.

Nếu chủ động bọc API đồng bộ bằng executor, đặt phạm vi mượn bên trong tác vụ:

```java
return CompletableFuture.supplyAsync(() -> {
    try (Jedis jedis = pool.getResource()) {
        return jedis.get(key);
    }
}, executor);
```

Executor vẫn cần giới hạn hàng đợi và xử lý từ chối tác vụ. Cách này không biến Jedis thành client multiplex; nó chỉ chuyển thread phải chờ sang executor được chọn.

## 7. Mẫu Lettuce: chia sẻ lệnh thường, tách đường blocking

Với Lettuce, có thể dùng cùng một `RedisClient` cấp ứng dụng để tạo các connection có vai trò khác nhau:

```java
RedisClient client = RedisClient.create(redisUri);
try {
    try (StatefulRedisConnection<String, String> interactive = client.connect();
         StatefulRedisConnection<String, String> blocking = client.connect()) {

        // interactive: được đưa cho service gửi các lệnh độc lập.
        // blocking: được giao riêng cho vòng đọc chờ công việc.
        // Hai connection được giữ suốt thời gian phục vụ tương ứng.
    }
} finally {
    client.shutdown();
}
```

Đoạn mã là khung vòng đời; các lớp cần import từ Lettuce và phần chạy service được lược bỏ. Không đặt khung này bên trong mỗi request.

Việc gọi `interactive.sync()` hay `interactive.async()` không tự tạo connection độc lập. Hai facade vẫn thuộc connection tương ứng. Nếu cần cô lập một workflow, phải cô lập tài nguyên kết nối chứ không chỉ lấy thêm facade.

Có thể cần nhiều connection hơn khi số vòng đọc tăng, nhưng cần đo và quản lý chúng. Không dùng pool cho mọi lệnh Lettuce chỉ vì ứng dụng có nhiều thread: multiplex phù hợp có thể xử lý nhiều lệnh độc lập trên một số connection nhỏ hơn.

## 8. Trạng thái theo connection cần quyền sở hữu riêng

Một số thao tác làm thay đổi cách connection xử lý các lệnh tiếp theo:

| Trạng thái | Rủi ro khi trộn request |
|---|---|
| `WATCH` | Điều kiện theo dõi của workflow này ảnh hưởng workflow khác |
| `MULTI` | Lệnh không liên quan có thể bị đưa vào transaction |
| `SELECT` | Request có thể truy cập nhầm database |
| Chế độ flush thủ công | Lệnh của request khác có thể chưa được gửi |
| Subscription | Vòng đời và callback khó điều phối nếu ghép tùy tiện |

Một workflow `WATCH`/`MULTI`/`EXEC` cần giữ cùng connection trong toàn bộ bước kiểm tra và thực thi. Không mượn connection cho `WATCH`, trả lại, rồi mượn connection khác cho `EXEC`.

Khi workflow bị lỗi, cần hủy hoặc làm sạch trạng thái theo hợp đồng client trước khi tái sử dụng. Nếu không thể biết connection còn sạch hay không, dùng cơ chế loại tài nguyên của pool thay vì trả nó như connection bình thường.

Ngay cả khi mỗi request có connection riêng, chuỗi `GET` rồi `SET` vẫn có thể bị lost update do request khác xen vào trên server. Connection riêng giải quyết quyền sở hữu trạng thái, không thay thế `INCR`, transaction có điều kiện hoặc Lua khi nghiệp vụ cần tính nguyên tử.

## 9. Giới hạn số lệnh trên connection multiplex

Pool đặt trần lease, còn connection multiplex có thể nhận nhiều lệnh mà không mượn riêng cho từng tác vụ. Vì thế, ứng dụng cần một giới hạn khác cho số lệnh đang bay.

Một cơ chế có thể dùng semaphore hoặc một bộ giới hạn concurrency:

```text
trước khi gửi lệnh:
    xin một permit trong deadline hoặc từ chối có kiểm soát
khi lệnh thực sự kết thúc theo cơ chế client:
    trả permit
```

Phải phân biệt future trả cho caller với trạng thái lệnh bên trong client. Caller timeout hoặc cancel không chắc đã ngăn lệnh chạy trên Redis. Nếu trả permit ngay khi caller thôi chờ nhưng lệnh vẫn tích lũy trong client, giới hạn đó không còn phản ánh chính xác tải đang bay.

Cần quy định cách quản lý các lệnh chưa rõ kết quả, giới hạn hàng đợi nội bộ của client và tổng deadline. Không dựa vào một danh sách future tăng vô hạn trong lúc mất kết nối.

Với callback, giữ phần chạy trên thread I/O ngắn. Nếu callback phải gọi cơ sở dữ liệu đồng bộ hoặc xử lý CPU nặng, chuyển sang executor có giới hạn. Chặn thread hoàn tất I/O có thể làm nhiều lệnh không liên quan cùng bị chậm dù Redis đã trả lời.

## 10. Ước lượng pool theo thời gian giữ tài nguyên

Với pool cho lệnh ngắn, có thể bắt đầu từ:

```text
lease đồng thời trung bình
    ≈ lượt mượn mỗi giây × thời gian giữ lease trung bình
```

Ví dụ 6.000 lượt mượn/giây, mỗi lượt giữ 2 ms, cho mức trung bình khoảng 12 lease. Cần đo thêm độ trễ đuôi, biến động và lỗi trước khi chọn kích thước thực tế.

Nếu thời gian giữ tăng lên 20 ms do downstream hoặc logic Java nằm trong phạm vi mượn, cùng đầu vào đó có thể cần trung bình 120 lease. Thay vì lập tức tăng pool lên mức lớn, hãy tìm vì sao tài nguyên bị giữ lâu.

Các yếu tố cần tính:

- Một lease chứa bao nhiêu lệnh và bao nhiêu bước chờ ngoài Redis.
- Có pipeline hoặc transaction kéo dài hay không.
- Có connection dành riêng cho blocking hoặc subscription không.
- Số instance ứng dụng, kể cả giai đoạn rollout chồng lấn.
- Pool áp dụng toàn cục hay theo từng node trong client Cluster.
- Trần kết nối và bộ nhớ phía Redis.

Tăng pool có thể đẩy hàng đợi sang Redis và làm độ trễ đuôi xấu hơn. Nó chỉ có ích khi điểm nghẽn thật sự là mức đồng thời phía client còn quá thấp và server còn năng lực.

## 11. Chờ pool và timeout phải nằm trong deadline

Một request có thể chậm trước khi Redis nhận được lệnh:

```text
chờ executor
    -> chờ pool
    -> tạo kết nối nếu cần
    -> gửi lệnh
    -> chờ phản hồi
    -> xử lý kết quả
```

Ví dụ một request có deadline 300 ms không nên được phép chờ pool 1 giây rồi mới có command timeout riêng. Ngân sách cần xét tổng thời gian, không chỉ giá trị timeout của từng lớp.

Đối với lệnh blocking, thời gian chờ dữ liệu là một phần chức năng của worker. Nó thường không nên dùng cùng một deadline ngắn như request cache. Tách pool giúp tách cả chính sách chờ và timeout theo workload.

Khi cạn pool, cần lỗi có thể quan sát được và phản ứng rõ ràng: từ chối, fallback cache theo hợp đồng hoặc điều chỉnh tốc độ nhận việc. Chờ vô hạn dễ làm sự cố nhỏ lan thành cạn thread ứng dụng.

Không tự retry liên tục sau lỗi mượn pool. Những lần retry tức thời có thể tạo thêm cạnh tranh mà không tạo thêm connection sẵn sàng.

## 12. Lệnh lớn cũng có thể làm request nhỏ chậm

Ngay cả khi không có lệnh blocking, một connection dùng chung có thể bị ảnh hưởng bởi payload hoặc batch lớn. Phản hồi lớn cần thời gian truyền và giải mã; những phản hồi nhỏ cùng đường có thể phải chờ phía trước.

Có thể tách luồng đọc bulk, export hoặc pipeline lớn khỏi luồng cache nhạy cảm với độ trễ. Giới hạn kích thước batch và payload cũng quan trọng như số connection.

Tuy nhiên, tách connection chỉ giảm một số dạng tranh chấp và chờ trên đường truyền. Nếu một script dài giữ Redis node bận hoặc dữ liệu quá lớn làm cạn băng thông server, các connection khác vẫn bị ảnh hưởng. Khi yêu cầu cách ly tài nguyên nghiêm ngặt, cần xem cả bố trí instance hoặc shard và hình dạng workload.

## 13. Blocking trong Redis Cluster

Client Cluster có thể duy trì nhiều connection tới các node. Một lời gọi API cấp cao không tương ứng đơn giản với đúng một socket trong mọi thời điểm.

Các lệnh nhiều khóa trên Cluster phải thỏa điều kiện cùng hash slot khi lệnh yêu cầu. Ví dụ chờ nhiều List bằng một `BLPOP` hoặc đọc nhiều Stream trong một lệnh không thể tùy ý gom các khóa ở nhiều slot.

Hash tag có thể giúp các khóa liên quan cùng slot, nhưng cũng gom tải vào slot đó. Nếu mục tiêu là phân tán tải theo phân vùng, thường cần các vòng đọc riêng theo phân vùng thay vì đưa mọi khóa về một tag để dùng một lệnh blocking.

Khi failover hoặc chuyển slot, client cần điều hướng và kết nối lại đúng cách. Không thay consumer identity, group hoặc tên khóa một cách tùy tiện chỉ để tránh một lỗi kết nối, vì điều đó có thể làm mất đường theo dõi pending hoặc tạo thêm luồng xử lý ngoài ý muốn.

## 14. Dừng vòng đọc và đóng tài nguyên

Một kế hoạch shutdown nên là:

1. Ngừng nhận request mới và ngừng tạo tác vụ đọc mới.
2. Báo các vòng đọc thoát sau timeout hữu hạn hoặc dùng cơ chế hủy được client hỗ trợ.
3. Chờ các tác vụ đã nhận hoàn tất trong giới hạn.
4. Xác nhận các công việc đã đủ điều kiện, giữ đường phục hồi cho phần còn lại.
5. Đóng connection chuyên dụng, pool và client theo quyền sở hữu.

`Thread.interrupt()` không phải cam kết rằng mọi lời gọi socket blocking hoặc mọi client sẽ lập tức dừng. Cần dựa trên hợp đồng hủy của client, timeout hữu hạn hoặc đóng connection chuyên dụng.

Không đóng connection dùng chung để hủy một tác vụ riêng nếu các request khác vẫn còn sử dụng nó. Khi dùng pool, cũng không để một thread đóng hoặc trả connection trong khi thread khác vẫn đang đọc trên tài nguyên đó.

Với connection bị đóng để hủy một lần chờ, cần để pool hoặc client xử lý trạng thái hỏng theo cơ chế của chúng. Không tự đưa lại một tài nguyên đang ở trạng thái giao thức không rõ vào tập sẵn sàng.

## 15. Những số liệu giúp chọn đúng kiến trúc

Cần đo các lớp riêng:

| Số liệu | Câu hỏi |
|---|---|
| Thời gian chờ pool | Request có bị giữ trước khi gửi lệnh không? |
| Thời gian giữ lease | Tài nguyên có bị giữ qua công việc ngoài Redis không? |
| Pool active, idle và số người chờ | Pool cạn vì tải thực hay vì lệnh blocking chiếm hết? |
| Số lệnh đang bay và hàng đợi client | Multiplex có đang che một hàng đợi tăng vô hạn không? |
| Số vòng đọc blocking | Có đúng số connection dành cho chúng không? |
| Độ trễ lệnh theo loại workload | Cache có bị ảnh hưởng bởi bulk hoặc worker không? |
| Reconnect và command timeout | Cấu hình chờ có tương thích và mạng có ổn định không? |
| Kết nối toàn hệ thống | Mỗi pod hoặc pool có đang tạo quá nhiều socket không? |

Slow log phía Redis không bao gồm toàn bộ thời gian chờ pool và executor ở Java. Một request mất 800 ms trong khi Redis thực thi `GET` rất nhanh là dấu hiệu cần xem phần trước và sau lệnh, không chỉ tối ưu server.

Tránh dùng mỗi event ID làm label metric. Dùng log hoặc trace cho định danh từng công việc, còn metric dùng các nhãn có giới hạn như loại pool, workload, nhóm consumer và phân vùng.

## 16. Ma trận lựa chọn ban đầu

| Workload | Thiết kế khởi đầu có thể phù hợp | Điều cần xác minh |
|---|---|---|
| Nhiều lệnh GET/SET độc lập với Lettuce | Connection dùng chung, in-flight có giới hạn | Độ trễ đuôi, callback và tải payload |
| API đồng bộ với Jedis | Pool dùng chung, lease ngắn | Pool wait, lease duration và giới hạn đồng thời |
| Một vòng đọc BLPOP | Connection hoặc pool dành riêng | Timeout, shutdown và cam kết mất/giao lại công việc |
| Nhiều reader Streams | Ngân sách connection blocking theo reader | Slot, pending, claim và đường xác nhận |
| WATCH/MULTI/EXEC | Connection hoặc lease cô lập suốt workflow | Cleanup trạng thái khi lỗi |
| Subscription | Tài nguyên chuyên cho subscription | Callback, reconnect và vòng đời |
| Bulk hoặc pipeline lớn | Đường riêng khi cần bảo vệ độ trễ request nhỏ | Batch, payload và tải server chung |

Đây là điểm bắt đầu để đo, không phải cấu hình cố định cho mọi ứng dụng. Quyết định cuối cùng cần dựa trên hợp đồng client và hành vi thực tế dưới tải.

## 17. Các tình huống kiểm chứng

Có thể dùng những tình huống sau để phát hiện lỗi thiết kế:

- Chạy đủ reader blocking để chạm trần pool, rồi đo request cache: chúng có được bảo vệ theo kiến trúc đã chọn không?
- Làm Redis không có job trong nhiều phút: timeout và shutdown của worker có hoạt động mà không quay vòng nóng không?
- Cho một request ném lỗi sau khi mượn Jedis: tài nguyên có được trả hoặc loại đúng cách không?
- Bọc thao tác bằng future: lease có còn thuộc tác vụ tới lúc thao tác kết thúc không?
- Tạo nhiều lệnh async khi Redis chậm: bộ nhớ và số lệnh đang bay có bị giới hạn không?
- Chạy transaction cùng lưu lượng thường: có lệnh không liên quan bị trộn vào trạng thái connection không?
- Tăng payload hoặc kích thước pipeline: độ trễ của lệnh nhỏ có tăng trên cùng đường không?
- Ngắt mạng khi đang lấy công việc: hệ thống có xử lý kết quả chưa rõ và phục hồi công việc phù hợp không?
- Dừng ứng dụng trong lúc blocking: tài nguyên có được đóng mà không ảnh hưởng sai phạm vi không?

Kết nối dùng chung phù hợp cho những thao tác mà client cho phép multiplex; pool phù hợp khi cần quyền sử dụng riêng và giới hạn lease; connection chuyên dụng phù hợp với trạng thái hoặc thời gian chờ dài. Khi kết hợp ba cách này theo workload, ứng dụng Java có thể bảo vệ độ trễ request, kiểm soát tài nguyên và giữ đường phục hồi rõ ràng cho công việc chạy nền.