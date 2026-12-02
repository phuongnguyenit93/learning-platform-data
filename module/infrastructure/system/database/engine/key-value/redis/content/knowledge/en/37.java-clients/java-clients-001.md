# Lựa chọn Lettuce hoặc Jedis theo mô hình ứng dụng

## 1. Bắt đầu từ cách ứng dụng chờ I/O

Lettuce và Jedis đều là thư viện Java dùng để giao tiếp với Redis. Cả hai có thể phục vụ những nhu cầu thông dụng như String, Hash, Set, Sorted Set, Streams, TTL, scripting và kết nối tới các mô hình triển khai Redis. Điểm quyết định thường không nằm ở việc thư viện nào có phương thức `get()`, mà ở cách ứng dụng quản lý luồng, kết nối, công việc đang chờ và lỗi.

Một định hướng ban đầu:

- Ứng dụng cần API bất đồng bộ hoặc reactive tích hợp trực tiếp: ưu tiên đánh giá Lettuce.
- Ứng dụng viết theo luồng đồng bộ, muốn cách gọi tuần tự và quản lý kết nối qua pool: Jedis là lựa chọn phù hợp để đánh giá.
- Ứng dụng đang dùng Lettuce đồng bộ ổn định: không cần đổi sang Jedis chỉ vì mã nghiệp vụ là đồng bộ.
- Ứng dụng đã có framework và bộ phiên bản quản lý sẵn: kiểm tra connector, phiên bản và tính năng framework thực sự hỗ trợ trước.

Tài liệu Redis mô tả Jedis là client đồng bộ và Lettuce có các API đồng bộ, bất đồng bộ, reactive. Đây là khác biệt về mô hình API, không phải một bảng xếp hạng tốc độ cho mọi tình huống. Tham khảo [hướng dẫn Jedis](https://redis.io/docs/latest/develop/clients/jedis/) và [hướng dẫn Lettuce](https://redis.io/docs/latest/develop/clients/lettuce/).

Sau bài này, người học có thể chọn client theo kiểu xử lý của ứng dụng, phân biệt client với kết nối, nhận ra thao tác cần kết nối riêng và xây dựng phép đo để kiểm chứng lựa chọn.

## 2. Phân biệt bốn đối tượng thường bị gọi chung là “kết nối Redis”

| Đối tượng | Ý nghĩa | Vòng đời thường gặp |
| --- | --- | --- |
| Client cấp cao | Quản lý cấu hình, tài nguyên và cách kết nối Redis | Sống cùng ứng dụng hoặc một thành phần lớn |
| Kết nối vật lý | Một đường TCP/TLS tới một Redis endpoint | Được tái sử dụng, có thể bị ngắt và tạo lại |
| Pool | Giữ một tập kết nối để các tác vụ mượn dùng | Sống cùng thành phần sử dụng pool |
| Command interface/context | API gửi lệnh hoặc giữ trạng thái pipeline/transaction | Có thể là facade dùng lâu hoặc context có phạm vi ngắn |

Một client thread-safe không có nghĩa mọi đối tượng lấy ra từ client đều được chia sẻ tùy ý. Một logical connection trong Cluster cũng không có nghĩa chỉ tồn tại một socket cho toàn bộ cụm.

Các câu hỏi cần hỏi chính xác là:

1. Đối tượng nào được nhiều luồng gọi đồng thời?
2. Lệnh nào làm caller phải chờ?
3. Lệnh nào làm **kết nối ở phía Redis** bị giữ lại?
4. Có trạng thái liên tiếp phải nằm trên cùng một kết nối không?
5. Khi không còn tài nguyên, yêu cầu mới chờ ở đâu và chờ tối đa bao lâu?

Nếu không phân biệt các lớp này, rất dễ mở pool quá lớn cho Lettuce hoặc chia sẻ một kết nối Jedis thô cho toàn bộ request.

## 3. Lettuce: I/O bất đồng bộ, nhiều facade lập trình

Lettuce xây dựng trên Netty và cung cấp các facade đồng bộ, bất đồng bộ và reactive. Với lệnh thông thường, nhiều luồng có thể chia sẻ `StatefulRedisConnection` và gửi nhiều lệnh đang chờ qua kết nối đó. Các kết quả được ghép với lệnh tương ứng; caller dùng facade đồng bộ vẫn phải chờ kết quả của lời gọi. Xem [mô hình Async API của Lettuce](https://redis.github.io/lettuce/user-guide/async-api/).

```text
Luồng request A ─┐
Luồng request B ─┼→ kết nối dùng chung → Redis
Luồng request C ─┘         ↓
                  kết quả về từng lời gọi/future
```

Việc dùng chung này phù hợp với các lệnh ngắn, độc lập, không giữ trạng thái đặc biệt của kết nối. Nó giúp tránh nhu cầu “mỗi luồng phải có một socket” trong những trường hợp đó.

Tuy nhiên, multiplexing không tạo thêm năng lực xử lý vô hạn. Nếu gửi future không giới hạn, ứng dụng có thể tích lũy quá nhiều lệnh và dữ liệu chờ. Một response lớn hoặc lệnh chậm cũng có thể gây độ trễ cho các lệnh khác đi chung đường xử lý.

### 3.1. Facade đồng bộ vẫn hợp lệ

Dùng Lettuce không buộc phải viết reactive. Với một ứng dụng MVC hoặc tác vụ quản trị, facade `sync()` có thể phù hợp và dễ đọc.

```java
String value = connection.sync().get("profile:{42}:display-name");
```

Lời gọi chờ trên luồng hiện tại. Nền tảng I/O của thư viện là bất đồng bộ không biến dòng mã này thành non-blocking đối với caller.

### 3.2. Khi cần async hoặc reactive

API bất đồng bộ trả handle kết quả để ứng dụng tiếp tục xử lý và ghép bước tiếp theo. API reactive hỗ trợ kết hợp với các luồng `Mono`/`Flux` và giao thức nhu cầu của Reactive Streams.

Điều đó hữu ích khi luồng xử lý HTTP hoặc pipeline ứng dụng đã vận hành theo mô hình không chặn. Nó giảm nhu cầu giữ một luồng chờ riêng cho mỗi lần I/O, nhưng cần người phát triển xử lý rõ timeout, lỗi, cancellation và giới hạn số tác vụ đồng thời.

## 4. Jedis: lời gọi đồng bộ với cơ chế pool phù hợp

Với Jedis, cách đọc thường là gọi một lệnh rồi nhận kết quả trước khi đi tiếp. Mô hình này phù hợp với mã xử lý theo trình tự, dịch vụ đồng bộ, worker và batch có mức song song được kiểm soát.

Cần đọc tài liệu theo đúng phiên bản. Từ Jedis 7.2, API mới có `redis.clients.jedis.RedisClient` tích hợp connection pool. Các ví dụ cũ dùng `JedisPool`, `JedisPooled` hoặc khởi tạo `UnifiedJedis` không nên được sao chép máy móc sang phiên bản mới; Jedis 8.0 đã loại bỏ một số API cũ. Các thay đổi được ghi trong [hướng dẫn API Jedis](https://redis.io/docs/latest/develop/clients/jedis/).

```text
Request A → mượn kết nối 1 → gọi Redis → trả kết nối
Request B → mượn kết nối 2 → gọi Redis → trả kết nối
Request C → chờ có giới hạn nếu pool hết chỗ
```

Phân biệt hai trường hợp:

| Đối tượng Jedis | Cách sử dụng |
| --- | --- |
| Pooled client như `RedisClient` ở API mới | Có thể làm thành phần dùng chung để phục vụ các lời gọi theo thiết kế của pool |
| Một đối tượng `Jedis` kết nối thô | Không chia sẻ đồng thời cho nhiều luồng; phải quản lý độc quyền kết nối |

Lớp `Jedis` thô dùng một kết nối không có pool; tài liệu mã nguồn hướng dẫn dùng pooled client cho truy cập đồng thời. Xem [mô tả lớp Jedis](https://github.com/redis/jedis/blob/master/src/main/java/redis/clients/jedis/Jedis.java).

Pool tạo ra một ranh giới tài nguyên dễ quan sát: số kết nối đang dùng, thời gian chờ mượn, số kết nối nhàn rỗi và lỗi khi hết chỗ. Nhưng pool quá lớn cũng có thể đẩy quá nhiều công việc xuống Redis, còn pool quá nhỏ tạo thêm thời gian chờ.

## 5. Bảng lựa chọn theo tình huống

| Mô hình ứng dụng | Điểm cần ưu tiên | Hướng đánh giá |
| --- | --- | --- |
| HTTP reactive chạy trên event loop | Không chặn luồng I/O, ghép publisher | Lettuce reactive |
| Dịch vụ MVC theo luồng request | Mã đồng bộ, timeout và tài nguyên dễ kiểm soát | Jedis pooled hoặc Lettuce sync |
| Ứng dụng dùng `CompletionStage` cho nhiều I/O | Ghép bước bất đồng bộ | Lettuce async |
| Batch ghi/đọc theo lô | Giới hạn batch, pipeline, dung lượng response | Cả hai; đo với cùng workload |
| Worker đọc `BLPOP` hoặc `XREAD ... BLOCK` | Một số kết nối bị giữ lâu | Cả hai; tách kết nối/pool cho luồng blocking |
| Nhiều giao dịch `WATCH`/`MULTI`/`EXEC` | Cùng kết nối, không bị lời gọi khác xen vào | Cả hai; dùng context/kết nối riêng |
| Hệ thống đã chuẩn hóa một client | Chi phí thay đổi, vận hành, hỗ trợ | Giữ lựa chọn nếu đáp ứng yêu cầu đã đo |
| Spring Data Redis reactive | Khả năng của connector framework | Lettuce theo hỗ trợ của Spring Data |

Đây là các điểm bắt đầu, không phải luật “MVC phải dùng Jedis” hay “nhiều request phải dùng Lettuce”. Cả hai có thể hoạt động tốt trong ứng dụng đồng bộ nếu mô hình tài nguyên đúng.

Ví dụ, 300 request đồng thời nhưng chỉ một phần nhỏ đang gọi Redis có nhu cầu khác với 300 request cùng chờ một response Redis lớn. Số luồng HTTP không đủ để quyết định số kết nối hoặc loại client.

## 6. Ví dụ thao tác String và TTL bằng hai client

Các ví dụ dưới đây dành cho Java 17 và Redis standalone. Chúng minh họa API, không phải cấu hình triển khai đầy đủ. Cần thêm đúng dependency và chọn phiên bản tương thích với JDK, framework và Redis đang dùng.

| Client | Dependency |
| --- | --- |
| Lettuce | `io.lettuce:lettuce-core` |
| Jedis | `redis.clients:jedis` |

Nếu framework quản lý dependency bằng BOM, dùng phiên bản tương thích trong bộ đó trừ khi có lý do nâng cấp đã được kiểm chứng. Không trộn một đoạn mã API mới với một dependency cũ chỉ vì tên thư viện giống nhau.

Cả hai thư viện đều có lớp tên `RedisClient` ở package khác nhau. Các ví dụ là hai chương trình riêng; không import cả hai bằng cùng tên đơn trong một file Java.

### 6.1. Lettuce đồng bộ

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class LettuceStringDemo {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> commands = connection.sync();
            commands.set("demo:client:lettuce", "ready", SetArgs.Builder.ex(30));
            String value = commands.get("demo:client:lettuce");
            System.out.println(value);
        } finally {
            client.shutdown();
        }
    }
}
```

Khóa sống 30 giây nếu không có lệnh khác thay đổi nó. Kết nối và client được đóng vì chương trình demo kết thúc. Trong dịch vụ chạy lâu, thường tạo client lúc khởi động và tái sử dụng các kết nối được phân công, thay vì tạo rồi đóng cho từng request.

### 6.2. Jedis với pooled client ở API mới

```java
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.params.SetParams;

public final class JedisStringDemo {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }

        try (RedisClient client = RedisClient.create(uri)) {
            client.set("demo:client:jedis", "ready", SetParams.setParams().ex(30));
            String value = client.get("demo:client:jedis");
            System.out.println(value);
        }
    }
}
```

Ví dụ Jedis dùng lớp `RedisClient` có từ 7.2 trở lên. Pool thuộc về client; đóng client lúc ứng dụng kết thúc khác với việc trả một kết nối mượn riêng về pool. Cách tạo client qua URL và quản lý pool được mô tả trong [tài liệu kết nối Jedis](https://redis.io/docs/latest/develop/clients/jedis/connect/).

URI có thể chứa thông tin xác thực; không in nguyên URI vào log. Với TLS, cấu hình endpoint, chứng chỉ và xác minh tên máy theo môi trường. Không tắt xác minh TLS chỉ để làm đoạn demo kết nối được.

## 7. Ghép lệnh bằng async hoặc reactive phải giữ đúng thứ tự

Với Lettuce async, nếu cần đọc sau khi ghi, hãy ghép theo kết quả của bước ghi:

```java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.concurrent.CompletionStage;

// connection là kết nối thuộc vòng đời ứng dụng và còn mở.
RedisAsyncCommands<String, String> commands = connection.async();
String key = "demo:async:status";

CompletionStage<String> flow = commands
    .set(key, "ready", SetArgs.Builder.ex(30))
    .thenCompose(reply -> commands.get(key));

flow.whenComplete((value, error) -> {
    if (error != null) {
        System.err.println("Redis operation failed");
    } else {
        System.out.println(value);
    }
});
```

Không đóng kết nối ngay sau khi tạo future nếu công việc chưa hoàn tất. Không gọi `join()` hoặc `get()` trên event loop rồi coi toàn bộ luồng là non-blocking. Callback nặng hoặc I/O chặn cần được chuyển sang executor có giới hạn phù hợp.

Với reactive, một phương thức có thể trả publisher cho tầng gọi tiếp tục kết hợp:

```java
import reactor.core.publisher.Mono;

Mono<String> readStatus(String key) {
    return connection.reactive()
        .get(key)
        .defaultIfEmpty("missing");
}
```

`missing` là giá trị minh họa cho cache miss, không phải cách biến lỗi mạng thành cache miss. Các command publisher thông thường của Lettuce chỉ thực hiện I/O khi được subscribe; tạo `Mono` rồi bỏ đi không làm lệnh chạy. Cách biểu diễn thiếu giá trị cũng khác: lời gọi String đồng bộ có thể trả `null`, còn reactive `GET` thiếu khóa hoàn tất rỗng. Xem [Reactive API của Lettuce](https://redis.github.io/lettuce/user-guide/reactive-api/).

Reactive không tự giới hạn mọi nguồn tải. Khi dùng `flatMap` hoặc phát sinh nhiều publisher, phải chọn mức đồng thời và kích thước buffer phù hợp. Một triệu publisher đang chờ không trở nên miễn phí chỉ vì không có một triệu thread.

## 8. Thread-safe không có nghĩa có thể trộn mọi thao tác

### 8.1. Transaction là trạng thái trên kết nối

`WATCH`, `MULTI`, `EXEC`, `DISCARD` có liên quan tới trạng thái của kết nối. Nếu nhiều luồng dùng chung một kết nối và một luồng vào transaction, các lệnh của luồng khác có thể rơi vào phạm vi không mong muốn.

```text
Luồng A: MULTI
Luồng B: SET cache:x value
Luồng A: EXEC
```

Một kết nối thread-safe vẫn có thể gửi đúng từng lệnh trong ví dụ trên, trong khi ý nghĩa nghiệp vụ của chuỗi lệnh đã sai. Với transaction, cần dùng kết nối/context riêng hoặc cơ chế tuần tự hóa phù hợp. Lettuce không tự đồng bộ toàn bộ block transaction với lệnh thường. Xem [Transactions/Multi](https://redis.github.io/lettuce/user-guide/transactions-multi/).

Với pooled client, cũng không giả định các lời gọi độc lập được mượn ngẫu nhiên từ pool sẽ tự dùng cùng một socket cho `WATCH` tới `EXEC`. Phải sử dụng API/context transaction mà phiên bản thư viện cung cấp và giữ đúng phạm vi sở hữu kết nối.

### 8.2. Lệnh blocking ở Redis cần đường riêng

`BLPOP` hoặc `XREAD BLOCK` giữ kết nối tại Redis trong lúc chờ. Nếu gửi chúng trên kết nối Lettuce dùng chung với `GET`/`SET` phục vụ HTTP, các lệnh đến sau trên kết nối đó có thể phải chờ.

Chuyển từ `sync()` sang `async()` không làm lệnh Redis đang blocking thôi giữ kết nối. Nó chỉ thay đổi cách caller chờ kết quả. Tách kết nối cho consumer blocking và đặt timeout phù hợp với chu kỳ chờ.

Với Jedis pooled, một worker chờ dài sẽ chiếm một kết nối trong pool. Nếu nhiều worker dùng hết pool HTTP, request HTTP không còn kết nối để mượn. Có thể tách pool theo vai trò hoặc dự trù ngân sách rõ ràng.

### 8.3. Pipeline và cấu hình kết nối cũng có phạm vi

Pipeline là nhóm lệnh để giảm chi phí đi lại, không phải một transaction nghiệp vụ. Jedis có context pipeline cần đóng và giải phóng tài nguyên sau khi đồng bộ kết quả; hướng dẫn có tại [Jedis pipelines and transactions](https://redis.io/docs/latest/develop/clients/jedis/transpipe/).

Với Lettuce, việc tắt auto-flush để gom lệnh tác động ở cấp kết nối. Không tùy ý đổi cờ đó trên kết nối đang được nhiều luồng sử dụng. `SELECT`, subscription và các trạng thái kết nối khác cũng cần được xem xét theo phạm vi của chúng.

## 9. Pool và multiplexing là hai cách phân phối tài nguyên

### 9.1. Pool không phải một hằng số chọn theo số CPU

Giả sử một dịch vụ thực hiện 5.000 thao tác Redis mỗi giây. Nếu mỗi thao tác chiếm độc quyền một kết nối trung bình 4 mili giây, mức sử dụng kết nối đồng thời trung bình xấp xỉ:

```text
5.000 × 0,004 = 20 kết nối
```

Con số này chỉ là điểm tham chiếu của mô hình đang giả định. Độ trễ đuôi, burst, transaction dài, thời gian giữ kết nối ngoài lệnh và thao tác blocking có thể làm nhu cầu khác đi. Không lấy 20 làm cấu hình cuối mà chưa đo.

Các giới hạn cần quan tâm gồm số kết nối tối đa, số nhàn rỗi, thời gian chờ mượn và chính sách khi hết pool. Chờ mượn vô hạn sẽ biến lỗi thiếu tài nguyên thành request treo. Ngược lại, mở rất nhiều kết nối có thể tăng áp lực Redis và làm p99 xấu hơn.

### 9.2. Một kết nối Lettuce không phải một quota công việc

Kết nối dùng chung có thể tiếp nhận nhiều lệnh đồng thời, nhưng cần giới hạn số lệnh đang chờ, byte buffer và request của ứng dụng. Khi Redis chậm hoặc mất kết nối, những hàng chờ này đặc biệt quan trọng.

Lettuce không cần pool cho nhiều trường hợp lệnh thường; pool có ích khi cần các kết nối riêng cho transaction hoặc thao tác blocking. Tài liệu chính thức trình bày sự khác biệt này tại [Connection Pooling](https://redis.github.io/lettuce/advanced-usage/connection-pooling/).

Tăng số kết nối có thể giúp tách một số loại công việc, nhưng không làm một lệnh tốn CPU trên Redis biến thành rẻ hơn. Tách kết nối cho bulk và request nhanh cũng không tạo sự cô lập hoàn toàn về CPU/RAM của cùng một Redis server.

### 9.3. Tính ngân sách trên toàn bộ số instance

Một pool tối đa 50 kết nối trên 100 instance đã tạo tiềm năng 5.000 kết nối, chưa tính worker, Pub/Sub, kết nối giám sát và các node của Cluster. Nên tính ngân sách theo cả hệ thống, không chỉ nhìn một JVM chạy thử.

Với Redis Cluster, client có thể quản lý nhiều kết nối hoặc pool theo node. Số seed endpoint không phải tổng số kết nối cuối cùng. Cần quan sát số kết nối thực và hành vi khi topology thay đổi.

## 10. Chọn client trong ứng dụng dùng Spring

Spring Data Redis có lớp trừu tượng kết nối và các template để ứng dụng không phải gọi trực tiếp từng API native. Tuy nhiên, sự trừu tượng này không làm mọi connector có cùng khả năng hay cùng mô hình vận hành.

Cần kiểm tra:

- Phiên bản Spring Data và các dependency mà framework quản lý.
- Có dùng API imperative hay reactive.
- Transaction, pipeline, replica reads, Cluster và Sentinel đi qua connector ra sao.
- Các bean nào được framework quản lý vòng đời, bean nào do ứng dụng tự tạo.

Spring Data Redis phân biệt rõ native Lettuce connection có thể thread-safe với wrapper `RedisConnection` của Spring vốn không được chia sẻ tùy ý giữa các luồng. `RedisTemplate` quản lý thao tác/kết nối theo thiết kế của nó; không suy thread safety của wrapper từ native driver. Hỗ trợ reactive và những khác biệt connector được liệt kê trong [tài liệu Spring Data Redis về drivers](https://docs.spring.io/spring-data/redis/reference/redis/drivers.html).

Đổi driver có thể không đòi hỏi đổi mọi lời gọi template, nhưng vẫn cần kiểm tra serialization, timeout, transaction, null/empty, thứ tự, metrics và phục hồi kết nối. Cùng tên phương thức ở tầng abstraction không bảo đảm mọi cấu hình vận hành đang được giữ nguyên.

## 11. Timeout, reconnect và retry là tiêu chí lựa chọn thật sự

Một request có thể tiêu tốn thời gian ở nhiều chỗ:

```text
chờ tài nguyên client/pool
    + kết nối hoặc bắt tay TLS
    + chờ lệnh/response
    + retry và điều phối của ứng dụng
```

Cần đặt ngân sách cho từng phần phù hợp với deadline của request. Timeout mở kết nối khác timeout lệnh và khác thời gian chờ mượn pool. Worker dùng `BLOCK 5000` cũng cần timeout I/O tương thích; một timeout quá ngắn có thể khiến vòng đọc lỗi liên tục.

Jedis cung cấp cấu hình kết nối/socket timeout và có hướng dẫn chuẩn bị cho môi trường sản xuất tại [Jedis production usage](https://redis.io/docs/latest/develop/clients/jedis/produsage/). Với từng client, cần đọc đúng phiên bản API cấu hình thay vì chuyển nguyên tên thuộc tính từ ví dụ của thư viện kia.

Lettuce có cơ chế reconnect và hàng chờ/replay tùy cấu hình. Một lệnh có thể đã được Redis thực hiện trước khi response bị mất; gửi lại lệnh đó có thể tạo tác dụng phụ lần nữa. Mặc định reconnect không phải cam kết “mỗi lệnh nghiệp vụ đúng một lần”. Các giới hạn được trình bày trong [Command execution reliability](https://github.com/redis/lettuce/blob/main/docs/advanced-usage/command-execution-reliability.md).

Ví dụ:

- Đọc `GET` lại thường không tạo thêm tác dụng phụ, nhưng có thể đọc một giá trị mới hơn.
- Gửi lại `INCR` có thể tăng hai lần nếu lần đầu đã chạy.
- Gửi lại `SET` có TTL tương đối có thể kéo dài thời gian sống so với lần ghi đầu.
- Retry một giao dịch có tác dụng phụ cần dựa vào định danh nghiệp vụ và cơ chế đối soát.

Cần kiểm tra cả retry ở client, framework và mã ứng dụng. Nhiều tầng cùng retry có thể nhân số lần gửi và vượt deadline. Một client có reconnect tiện lợi vẫn đòi hỏi thiết kế idempotency đúng.

## 12. Serialization và topology có thể quyết định trước cả mô hình I/O

### 12.1. Chọn codec/serializer như một hợp đồng dữ liệu

Redis lưu dữ liệu theo byte; việc hai thư viện đều có API String không chứng minh chúng đọc được mọi dữ liệu mà framework trước đó đã ghi. Cần thống nhất encoding khóa, định dạng value, schema và cách xử lý dữ liệu thiếu.

Khi chuyển client, hãy kiểm tra trên byte và dữ liệu mẫu thực tế: một khóa String UTF-8 khác một khóa đã qua serializer nhị phân. TTL và tên khóa cũng phải giữ đúng ý nghĩa. Đừng để một thay đổi client vô tình tạo một không gian khóa song song mà ứng dụng cũ không đọc được.

### 12.2. Cluster và Sentinel phải đúng loại client

Một client standalone không tự trở thành client Cluster chỉ vì URL trỏ tới một node của cụm. Cần dùng cấu hình/topology tương ứng, xử lý redirect và xác minh các endpoint mà ứng dụng thực sự truy cập được.

Cả hai thư viện có hỗ trợ các topology phổ biến, nhưng chi tiết API và hỗ trợ của framework thay đổi theo phiên bản. Trước khi chọn, xác định nhu cầu TLS, ACL, topology refresh, replica reads, DNS và cơ chế failover của dịch vụ triển khai.

Một script hoặc transaction nhiều khóa vẫn chịu ràng buộc slot của Redis Cluster. Đổi Lettuce sang Jedis hoặc ngược lại không loại bỏ ràng buộc đó. Đọc replica cũng không tự có cùng độ mới với primary; đây là quyết định nhất quán dữ liệu của ứng dụng.

## 13. Virtual threads không xóa giới hạn kết nối

Với Java có virtual threads, mã đồng bộ có thể phù hợp cho lượng lớn tác vụ đang chờ I/O mà không cần một platform thread cho mỗi tác vụ. Điều này làm mô hình đồng bộ của Jedis hoặc Lettuce sync đáng được đánh giá trong nhiều ứng dụng.

Tuy nhiên, virtual threads không tạo thêm socket miễn phí, không tăng năng lực Redis và không thay thế quota. Khi pool hết kết nối, nhiều virtual thread vẫn có thể chờ; khi gửi quá nhiều lệnh async, nhiều future vẫn có thể chờ. Cả hai trường hợp đều cần deadline và giới hạn công việc đang bay.

Không kết luận chỉ từ mô hình thread rằng một client chắc chắn nhanh hơn. Cần đo trên JDK, phiên bản thư viện, TLS, workload và cơ chế giới hạn tài nguyên thật sự sẽ triển khai.

## 14. Kiểm chứng bằng workload của ứng dụng

Một benchmark chỉ có `PING` hoặc `GET` của một khóa rất nhỏ không đại diện cho mọi ứng dụng. Một phép so sánh hữu ích nên giữ tương đồng về:

| Thành phần | Điều cần cố định hoặc báo cáo |
| --- | --- |
| Dữ liệu | Kích thước, encoding, phân bố key, tỷ lệ cache miss |
| Lệnh | Tỷ lệ GET/SET/Hash/Sorted Set/Streams và kích thước response |
| Triển khai | Standalone/Cluster, RTT, TLS, tài nguyên server |
| Ứng dụng | JDK, warm-up, serializer, GC, deadline |
| Tải | Tốc độ đến và mức đồng thời, burst, kích thước batch |
| Client | Phiên bản, pool/kết nối, giới hạn in-flight, retry, caching |
| Lỗi | Mất kết nối, failover, Redis chậm, pool hoặc queue đầy |

Đo thời gian từ khi ứng dụng bắt đầu cần Redis tới khi có kết quả usable, gồm cả chờ mượn và xếp hàng. Theo dõi p50, p95, p99, throughput hoàn tất, CPU, heap, GC, số kết nối và lỗi/timeout. Một cấu hình đạt throughput cao nhờ tích lũy hàng chờ rất lớn có thể không đáp ứng SLO.

Nếu công cụ phát tải luôn đợi response trước khi gửi tiếp, khi hệ thống chậm thì tốc độ đến tự giảm. Cần hiểu giới hạn đó khi đánh giá quá tải, hoặc dùng mô hình tốc độ đến được kiểm soát để thấy độ dài hàng chờ và mức từ chối thật sự.

Những tình huống đặc biệt nên có trong phép thử:

1. Lệnh ngắn thông thường với kết nối tái sử dụng.
2. Response lớn chạy cùng các request nhỏ.
3. Một consumer blocking hoạt động cùng HTTP.
4. Nhiều transaction đồng thời.
5. Redis không phản hồi trong một khoảng ngắn rồi phục hồi.
6. Shutdown khi vẫn còn future, publisher hoặc transaction đang chạy.

Mục tiêu là kiểm chứng rằng cách quản lý tài nguyên và lỗi phù hợp, không chỉ chọn cột có số ops/giây lớn nhất.

## 15. Ba quyết định mẫu có lý do

### 15.1. API MVC đọc cache và trả dữ liệu

Ứng dụng xử lý theo request đồng bộ, số lệnh ít và nhóm đã vận hành Jedis tốt. Có thể dùng pooled `RedisClient`, giới hạn thời gian chờ pool và lệnh, rồi đo p99. Nếu ứng dụng đang dùng Lettuce sync ổn định, mô hình đó cũng hợp lý; việc có API reactive không bắt buộc phải chuyển luồng xử lý sang reactive.

### 15.2. API reactive kết hợp nhiều nguồn I/O

Ứng dụng trả `Mono`/`Flux` và chạy handler trên event loop. Lettuce reactive cho phép ghép Redis trong luồng xử lý. Tránh gọi Jedis đồng bộ trực tiếp trong handler. Nếu phải bọc thư viện blocking, dùng scheduler có giới hạn và tính cả tài nguyên của lớp cầu nối; lớp bọc không biến socket blocking thành I/O non-blocking native.

### 15.3. Worker Streams với lệnh đọc chờ dài

Worker có các vòng `XREADGROUP ... BLOCK`. Cả hai client có thể đáp ứng, nhưng cần tách tài nguyên đọc blocking khỏi lệnh HTTP/ghi kết quả. Giới hạn số worker và thông điệp đang xử lý, đặt timeout phù hợp và kiểm thử recovery. Không chọn client chỉ vì nhìn thấy phương thức async rồi dùng cùng một kết nối cho mọi vai trò.

## 16. Vòng đời và quyết định cần ghi lại

Một vòng đời rõ ràng:

```text
Khởi động → tạo client và tài nguyên dùng chung
          → mở các kết nối/pool theo vai trò
Phục vụ   → tái sử dụng, giới hạn tải, quan sát lỗi
Dừng      → ngừng nhận việc mới
          → hoàn tất/hủy có kiểm soát công việc đang chờ
          → đóng kết nối/context
          → đóng client và tài nguyên do mình sở hữu
```

Nếu chia sẻ tài nguyên Netty hoặc executor giữa nhiều client, chỉ thành phần sở hữu mới đóng tài nguyên dùng chung. Không để một request hoặc một bean phụ đóng client mà các thành phần khác vẫn dùng.

Có thể ghi quyết định lựa chọn ngắn gọn theo mẫu:

```text
Mô hình xử lý: đồng bộ / async / reactive
JDK, framework và phiên bản client: ...
Topology Redis: ...
Thao tác blocking/transaction cần tài nguyên riêng: ...
Giới hạn kết nối hoặc in-flight: ...
Ngân sách timeout và chính sách retry: ...
Codec/serializer: ...
Kết quả đo và các kịch bản lỗi đã kiểm chứng: ...
Lý do chọn và điều kiện cần đánh giá lại: ...
```

## 17. Câu hỏi tự kiểm tra

1. Vì sao một ứng dụng đồng bộ vẫn có thể dùng Lettuce phù hợp?
2. Pooled `RedisClient` của Jedis khác một đối tượng `Jedis` thô ở đâu khi có nhiều luồng?
3. `StatefulRedisConnection` thread-safe có bảo đảm hai luồng được tự do trộn `MULTI` và lệnh thường không?
4. Gọi `BLPOP` qua API async có làm kết nối Redis không còn bị giữ trong lúc chờ không?
5. Vì sao một `Mono` được tạo rồi bỏ đi có thể chưa thực hiện lệnh Redis?
6. Nếu đổi client nhưng giữ nguyên phương thức `get()`, những hợp đồng dữ liệu nào vẫn phải kiểm tra?
7. Tại sao retry `INCR` sau timeout cần thận trọng hơn retry một phép đọc?
8. Vì sao virtual threads hoặc một kết nối multiplexing vẫn cần giới hạn công việc đồng thời?

Lựa chọn tốt là lựa chọn phù hợp với cách ứng dụng thực thi, giữ tài nguyên trong giới hạn và xử lý lỗi có ý nghĩa. Lettuce cung cấp nhiều mô hình API; Jedis cung cấp cách gọi đồng bộ với cơ chế pool ở client hiện đại. Cả hai cần phạm vi kết nối đúng, cấu hình phiên bản tương thích và bằng chứng từ workload thực tế.