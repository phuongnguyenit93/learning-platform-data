# Mô phỏng mất kết nối, timeout và phản hồi bị thất lạc

## Mục tiêu và phạm vi

Trong chương **Kiểm thử**, bài này trình bày cách tạo lỗi có kiểm soát giữa Java client và Redis, quan sát trạng thái thực ở server và kiểm chứng hành vi phục hồi của ứng dụng.

Ba tình huống sau khác nhau:

```text
Không kết nối được -> chưa gửi được lệnh trên connection đó
Gửi lệnh nhưng không nhận kịp -> kết quả có thể chưa xác định
Redis đã thực hiện nhưng phản hồi mất -> retry có thể lặp tác động
```

Nếu test chỉ assert “có exception”, cả ba có thể trông giống nhau. Một test có giá trị phải xác minh lỗi được chèn ở đâu, caller biết điều gì và tác động nghiệp vụ cuối cùng có đúng không.

Sau bài học, bạn có thể:

- Thiết kế ma trận mất kết nối, trễ và mất phản hồi theo từng pha.
- Dùng TCP proxy để tách hướng request và response.
- Tạo đường quan sát độc lập nhằm chứng minh một ghi đã được thực hiện.
- Kiểm tra timeout, reconnect, replay, retry và giới hạn tài nguyên như các cơ chế khác nhau.
- Dọn trạng thái lỗi và kiểm chứng phục hồi mà không để suite sau bị nhiễm.

Ví dụ Java dùng Java 17 trở lên và Lettuce. Đoạn Testcontainers/Toxiproxy được minh họa theo API Testcontainers 1.21.3; thế hệ thư viện khác có thể đổi artifact hoặc API. Đây là mô phỏng trên môi trường Redis thử nghiệm riêng, không phải hướng dẫn gây lỗi trên Redis dùng chung.

## 1. Một lệnh có nhiều điểm có thể mất thông tin

```mermaid
sequenceDiagram
    participant A as Ứng dụng Java
    participant P as Proxy thử nghiệm
    participant R as Redis
    A->>P: INCR key
    P->>R: Chuyển request
    R->>R: Thực hiện tăng counter
    R-->>P: Trả kết quả mới
    P--xA: Chặn hoặc làm trễ phản hồi
    A->>A: Command timeout, kết quả UNKNOWN
```

Redis có thể đã hoàn tất trong khi client chưa nhận được bằng chứng. Cần phân biệt:

| Kết quả caller quan sát | Điều có thể kết luận |
|---|---|
| Phản hồi thành công hợp lệ | Lệnh được xác nhận theo semantics tương ứng |
| Lỗi từ chối trước dispatch được chứng minh | Lần đó chưa được gửi theo đường được xét |
| Connection reset sau khi gửi | Không tự biết server đã thực hiện chưa |
| Command timeout | Không tự biết một ghi đã có tác động chưa |
| Request HTTP tới ứng dụng hết hạn | Không tự hủy lệnh Redis đang chạy |
| Client cancel/đóng connection | Không rollback thay đổi server đã thực hiện |

Một trạng thái **UNKNOWN** cần được giữ là chưa biết, thay vì chuyển thành “chắc chắn thất bại” hoặc “coi như thành công”.

## 2. Chọn phép thử theo câu hỏi

| Phép thử | Lỗi chèn | Điều nên kiểm chứng |
|---|---|---|
| Không mở được connection | Endpoint không sẵn sàng/refused | Thời gian thất bại, fallback và giới hạn retry |
| Blackhole trước request | Chặn client→server trên đường đã biết | Caller timeout; có hay chưa có tác động phải có bằng chứng riêng |
| Response chậm | Tăng latency server→client | Command deadline, late response và tính đúng sau timeout |
| Mất phản hồi sau thực thi | Cho request đi, chặn phản hồi | UNKNOWN và hành vi retry/idempotency |
| Ngắt connection đang dùng | Reset hoặc tắt proxy | Reconnect, request đang bay và queue |
| Redis dừng/restart | Dừng container test | Kết nối, dữ liệu theo persistence và phục hồi |
| Primary đổi vai trò | Topology thử nghiệm có failover | Routing, dữ liệu và thời gian phục hồi |
| Lỗi kéo dài | Chặn nhiều giây với tải giới hạn | Backpressure, heap, in-flight và retry storm |

Không dùng một thao tác “stop Redis” để đại diện mọi lỗi. Nó đồng thời tác động connection, tiến trình, lưu bền và khả năng khám phá topology, nên khó suy ra riêng tác dụng của mất response.

### Mock exception phục vụ lớp nào?

Mock ném một timeout có thể kiểm tra nhánh điều khiển của service: trả lỗi nào, có gọi fallback hoặc ghi metric không. Nó không chứng minh request thực đã tới Redis, driver có replay hay connection hoạt động lại sau lỗi.

Cần unit test cho policy và integration test dùng client thật/proxy cho semantics I/O. Hai lớp bổ sung cho nhau.

## 3. Topology thử nghiệm với đường quan sát độc lập

```text
Ứng dụng cần kiểm thử -> TCP proxy -> Redis test
                                 ^
Observer của test ----------------|

Control API của proxy: bật/tắt toxic, không đi qua đường bị gây lỗi
```

- **Đường ứng dụng** phải đi qua proxy thật; seed bằng đường trực tiếp không chứng minh request ứng dụng cũng đi đúng proxy.
- **Observer** kết nối trực tiếp cùng primary Redis để kiểm tra trạng thái, không chịu toxic đang tác động đường ứng dụng.
- **Control plane** điều khiển proxy độc lập để còn gỡ lỗi khi data plane bị chặn.

Observer là công cụ xác minh của test. Nó không có nghĩa ứng dụng production được “đi đường riêng” để bỏ qua policy lỗi. Với hệ thống thật, đường đối soát phải là một phần kiến trúc được thiết kế.

### Dùng dữ liệu sở hữu riêng

Tạo key dạng:

```text
t:redis-learning:<test-token>:counter
```

Chỉ test này được ghi key đó. Nếu một counter dùng chung có nhiều writer, giá trị `1` không đủ nhận diện request nào đã chạy.

Trước khi chèn lỗi, kiểm tra đường observer và đường proxy đều hoạt động. Nếu baseline đã lỗi, không báo test fault injection thành công chỉ vì thao tác tiếp theo cũng ném exception.

## 4. Toxiproxy mô phỏng điều gì?

Toxiproxy là TCP proxy có control API để thêm/bỏ điều kiện lỗi. Có thể gây trễ, giới hạn băng thông, ngắt connection hoặc chặn dòng byte theo hướng. Testcontainers có module giúp chạy proxy trong môi trường thử nghiệm. Xem [Testcontainers Toxiproxy](https://java.testcontainers.org/modules/toxiproxy/).

### 4.1. Hai hướng cần gọi đúng

| Hướng Toxiproxy | Luồng byte |
|---|---|
| `UPSTREAM` | Client → server |
| `DOWNSTREAM` | Server → client |

Để kiểm tra “server đã ghi nhưng caller không nhận kết quả”, chặn DOWNSTREAM trong khi UPSTREAM vẫn đi được. Chặn cả hai hướng trước khi gửi không tạo ra cùng điều kiện.

Toxic latency làm trễ byte, còn timeout/reset có semantics riêng. Không mô tả một response trễ như đã bị mất vĩnh viễn nếu sau đó nó vẫn có thể tới. Tham chiếu hướng và loại toxic tại [Toxiproxy](https://github.com/Shopify/toxiproxy).

### 4.2. Đây là proxy byte, không phải Redis transaction coordinator

Một lần TCP write hoặc chunk proxy không luôn là một Redis command. Pipeline, buffering và framing có thể tạo nhiều command trong cùng luồng byte.

Không chọn “cắt sau N byte” rồi mặc định đã cắt chính xác sau command thứ ba nếu không có thiết kế protocol và bằng chứng tương ứng. Với TLS passthrough, proxy vẫn có thể gây trễ/ngắt TCP nhưng không tự hiểu nội dung command đã mã hóa.

### 4.3. Deterministic trước, ngẫu nhiên sau

Bắt đầu bằng latency cố định, hướng rõ và một request riêng. Sau khi có test tái hiện được, mới thêm jitter hoặc xác suất lỗi để khám phá phạm vi lớn hơn.

Randomized fault test cần lưu seed/tham số khi có thể và dữ liệu chẩn đoán. Một test đỏ không tái hiện được rất khó phân biệt lỗi sản phẩm với môi trường hoặc lỗi bộ thử.

## 5. Dựng proxy trong Testcontainers

### 5.1. Mốc dependency và hạ tầng

Với mốc Testcontainers 1.21.3, các module thường dùng gồm core, `junit-jupiter` và `toxiproxy`, cùng Lettuce/JUnit theo bộ phiên bản tương thích. Không trộn tên artifact từ thế hệ 2.x vào một BOM 1.x mà không đối chiếu.

Các image cần được pin theo bộ kiểm thử của dự án. Ví dụ dưới dùng `redis:7.4.2` và `ghcr.io/shopify/toxiproxy:2.5.0` làm mốc minh họa, không phải khuyến nghị phiên bản vận hành mới nhất.

### 5.2. Đoạn tạo tài nguyên

```java
Network network = Network.newNetwork();

GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.2"))
    .withNetwork(network)
    .withNetworkAliases("redis-under-test")
    .withExposedPorts(6379);

ToxiproxyContainer toxiproxy = new ToxiproxyContainer(
        DockerImageName.parse("ghcr.io/shopify/toxiproxy:2.5.0"))
    .withNetwork(network);

redis.start();
toxiproxy.start();

ToxiproxyClient control = new ToxiproxyClient(
    toxiproxy.getHost(), toxiproxy.getControlPort());

Proxy redisProxy = control.createProxy(
    "redis-test",
    "0.0.0.0:8666",
    "redis-under-test:6379"
);

String applicationHost = toxiproxy.getHost();
int applicationPort = toxiproxy.getMappedPort(8666);
String observerHost = redis.getHost();
int observerPort = redis.getMappedPort(6379);
```

Các kiểu thuộc `org.testcontainers.containers`, `org.testcontainers.utility.DockerImageName`, cùng `eu.rekawek.toxiproxy.Proxy` và `ToxiproxyClient` ở mốc API này. Đoạn trên là phần setup của fixture, chưa bao gồm toàn bộ class JUnit; phải đặt trong lifecycle có cleanup nếu bất kỳ bước khởi tạo nào thất bại.

Proxy nghe port 8666 trong container; ứng dụng Java chạy ở host dùng mapped port. Upstream `redis-under-test:6379` được phân giải bên trong Docker network, không phải hostname JVM host phải dùng.

Cách API tạo proxy và mapped port được minh họa trong [Testcontainers Toxiproxy source/test 1.21.3](https://raw.githubusercontent.com/testcontainers/testcontainers-java/1.21.3/modules/toxiproxy/src/test/java/org/testcontainers/containers/ToxiproxyTest.java).

### 5.3. Đóng theo ownership

Sau test: dừng nguồn request, đóng các connection/client được tạo, xóa proxy/toxic thuộc fixture nếu cần, dừng container và đóng network do fixture sở hữu. Nếu fixture dùng chung container, không dừng nó trong teardown của một method đang chạy cùng method khác.

Chỉ tạo network/container riêng cho phép thử này. Không áp control API của ví dụ vào một proxy phục vụ các test khác mà không có ownership rõ.

## 6. Kịch bản chính: đã tăng counter nhưng response không tới

### 6.1. Mục tiêu và điều kiện

Mục tiêu là quan sát đồng thời:

```text
caller: timeout
Redis: counter đã chuyển từ 0 sang 1
ứng dụng: chưa retry nghiệp vụ
driver: không replay do reconnect trong phép thử cô lập này
```

Để tách hiện tượng mất phản hồi khỏi replay, có thể tạm tắt auto-reconnect trên client riêng của phép thử. Đây là thiết lập thí nghiệm, không phải kết luận ứng dụng thật nên luôn tắt reconnect.

Tạo connection và hoàn tất PING trước khi bật toxic. Nếu bật chặn response ngay từ đầu, client có thể timeout ở handshake/HELLO/AUTH và chưa gửi INCR; test lúc đó đang kiểm tra một pha khác.

### 6.2. Hàm kiểm chứng dùng connection đã sẵn sàng

Đoạn sau là hàm trong fixture đã cung cấp:

- `application`: connection Lettuce đi qua proxy, có command timeout 300 ms, không có retry nghiệp vụ và đã tắt auto-reconnect cho test này.
- `observer`: connection sync trực tiếp tới cùng Redis, không qua proxy.
- `redisProxy`: proxy vừa tạo và chưa có toxic khác.
- `key`: key duy nhất do test sở hữu.

```java
import eu.rekawek.toxiproxy.Proxy;
import eu.rekawek.toxiproxy.model.ToxicDirection;
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

static void verifyAppliedWriteWithoutReply(
        Proxy redisProxy,
        StatefulRedisConnection<String, String> application,
        RedisCommands<String, String> observer,
        String key) throws Exception {
    observer.set(key, "0", SetArgs.Builder.ex(300));
    assertEquals("PONG", application.sync().ping());
    assertEquals("0", observer.get(key));

    var blockedReplies = redisProxy.toxics().timeout(
        "block-write-reply", ToxicDirection.DOWNSTREAM, 0);

    try {
        assertThrows(RedisCommandTimeoutException.class,
            () -> application.sync().incr(key));

        await("INCR reached Redis despite lost reply")
            .pollInterval(Duration.ofMillis(25))
            .atMost(Duration.ofSeconds(3))
            .until(() -> "1".equals(observer.get(key)));

        assertEquals("1", observer.get(key));
    } finally {
        try {
            // Connection thử nghiệm này không được tái sử dụng sau lỗi.
            application.close();
        } finally {
            try {
                blockedReplies.remove();
            } finally {
                observer.unlink(key);
            }
        }
    }
}
```

Toxic timeout với giá trị 0 dùng để ngăn dữ liệu theo hướng đã chọn trong thời gian còn hiệu lực. Không dựa vào giả định mọi byte cũ sẽ được trả lại sau khi gỡ; fixture đóng connection thử nghiệm trước khi khôi phục toxic. Chi tiết loại toxic cần đối chiếu phiên bản proxy/client đang dùng.

Awaitility ở đây chỉ quan sát điều kiện trên đường trực tiếp. Nó không nuốt lỗi network thành thành công. Nếu observer không thấy `1`, test chưa chứng minh được kịch bản “ghi đã được áp dụng”; phải báo thất bại/không tạo đúng điều kiện theo kết quả kiểm thử.

### 6.3. Cấu hình client cho phép thử cô lập

Ví dụ phần cấu hình trước khi mở connection:

```java
RedisURI uri = RedisURI.Builder.redis(applicationHost, applicationPort)
    .withTimeout(Duration.ofMillis(300))
    .build();

RedisClient applicationClient = RedisClient.create(uri);
applicationClient.setOptions(ClientOptions.builder()
    .autoReconnect(false)
    .requestQueueSize(16)
    .timeoutOptions(TimeoutOptions.enabled(Duration.ofMillis(300)))
    .build());

StatefulRedisConnection<String, String> application =
    applicationClient.connect();
```

Cần import các kiểu `io.lettuce.core` tương ứng và đóng `applicationClient` trong teardown ngoài hàm kiểm chứng. Observer có client/lifecycle riêng. Khoảng 300 ms chỉ minh họa, cần chọn đủ để baseline của môi trường thử ổn định và vẫn nhỏ hơn lỗi được chèn.

Client options được connection kế thừa ở thời điểm tạo, không tự thay đổi mọi connection đã có. Xem [Lettuce Client Options](https://redis.github.io/lettuce/advanced-usage/client-options/).

### 6.4. Phép thử này chưa kiểm tra toàn bộ ứng dụng

Đây là bằng chứng nền: một timeout có thể đi cùng một ghi đã xảy ra. Nó chưa chứng minh policy UNKNOWN của service, response HTTP, idempotency, persistence hoặc failover đã đúng.

Sau phép thử nền, cần cho request đi qua chính service đang kiểm tra, giữ proxy và đường observer, rồi assert trạng thái nghiệp vụ và response theo hợp đồng.

## 7. Biến thể response trễ và late response

Có thể thêm latency cố định theo hướng DOWNSTREAM:

```java
var latency = redisProxy.toxics().latency(
    "slow-reply", ToxicDirection.DOWNSTREAM, 1_500);
```

Nếu command timeout 300 ms, caller có thể hết hạn trước khi phản hồi tới. Đây là tình huống response bị trễ, không tự đồng nghĩa byte đã bị loại vĩnh viễn.

Cần kiểm tra:

- Timeout được truyền tới tầng gọi theo đúng loại lỗi.
- Late response không bị ứng dụng ghi nhận thành một lần thành công thứ hai.
- Callback và tài nguyên của request đã hết hạn được quản lý đúng.
- Các request tiếp theo trên connection dùng chung có hành vi phù hợp của driver.

Trong test hẹp, có thể đóng connection sau lỗi để không trộn late response với lần thử mới. Trong test production-like, giữ nguyên cấu hình chia sẻ connection để kiểm tra đúng hành vi thật; không tự đóng connection chung sau mọi timeout như một cách che lỗi.

## 8. Mất kết nối đang hoạt động và phục hồi

### 8.1. Ngắt đường đi khác dừng Redis

Tắt proxy hoặc reset TCP làm đường ứng dụng đứt trong khi Redis và observer vẫn có thể khỏe. Thao tác đó hữu ích để kiểm tra reconnect mà không đồng thời thay đổi dữ liệu server.

Một phép thử có các pha:

```text
baseline khỏe
    -> gửi một số request có định danh
    -> ngắt proxy
    -> quan sát lỗi/queue theo policy
    -> khôi phục proxy
    -> quan sát kết nối và thao tác mới
    -> đối soát trạng thái request trước đó
```

Không assert chỉ rằng “sau phục hồi GET chạy lại được”. Cần xem các command đang bay hoặc được queue trong lúc lỗi đã xảy ra bao nhiêu lần.

### 8.2. Reconnect, replay và retry là ba cơ chế

| Cơ chế | Trách nhiệm |
|---|---|
| Reconnect | Thiết lập lại đường kết nối |
| Driver replay | Gửi lại command chưa hoàn tất theo policy client |
| Retry nghiệp vụ | Tạo một lần thử mới cho ý định của service/request |

Lettuce có các semantics và giới hạn của command execution khi mất kết nối; command có thể được thực hiện hơn một lần theo chế độ tương ứng. Trạng thái command client chủ yếu ở vòng đời logical connection/JVM, không phải outbox bền. Xem [Lettuce Command Execution Reliability](https://redis.github.io/lettuce/advanced-usage/command-execution-reliability/).

Một test tắt auto-reconnect để cô lập mất response không thay thế test riêng với cấu hình replay thật của ứng dụng. Cũng không suy rằng tắt retry trong service đã loại mọi khả năng gửi lại ở driver/framework.

### 8.3. Request mới khi disconnected

Cần kiểm chứng lựa chọn của ứng dụng: từ chối nhanh, chờ trong queue có giới hạn hay một cơ chế khác. Nếu queue đầy, lỗi từ chối không được tự biến thành vòng retry ngay lập tức không giới hạn.

Giữ lỗi đủ lâu để quan sát giới hạn tài nguyên, rồi kiểm tra tải dồn lúc phục hồi. Không chỉ tạo lỗi 20 ms rồi kết luận hệ thống chịu được một gián đoạn nhiều phút.

## 9. Kiểm tra UNKNOWN và idempotency của service

### 9.1. Một counter không có request ID chưa phải nghiệp vụ an toàn

INCR là lệnh tăng theo mỗi lần thực thi. Nếu mất phản hồi rồi gọi INCR lại, giá trị có thể tăng lần nữa. Điều đó đúng theo semantics Redis, không phải lỗi của server. Xem [INCR](https://redis.io/docs/latest/commands/incr/).

Đối với một ý định phải có một tác động, ứng dụng cần định danh ổn định và nơi giữ bằng chứng kết quả. Mẫu hợp đồng:

```text
apply(requestId, payload)
    -> đã hoàn tất trước đó: trả cùng kết quả theo hợp đồng
    -> chưa hoàn tất: áp dụng theo cơ chế nguyên tử phù hợp
    -> cùng ID nhưng payload khác: từ chối/xử lý xung đột
```

Nếu tác động hoàn toàn ở Redis, có thể cần script/Function gắn marker và thay đổi trong phạm vi phù hợp, với đường lỗi được thiết kế. Nếu tác động nằm ở database hoặc dịch vụ khác, cần inbox/transaction/idempotency của đúng nơi đó. Marker ghi tách rời không tự tạo sự nguyên tử giữa các hệ thống.

### 9.2. Kịch bản thử đầu cuối

1. Gửi ý định có `requestId=r-42` qua đường lỗi.
2. Chặn phản hồi nhưng xác minh tác động đầu tiên đã commit bằng observer/source có thẩm quyền.
3. Xác minh service không báo “chắc chắn chưa thực hiện” nếu không có bằng chứng.
4. Gỡ lỗi, thử lại cùng `requestId=r-42`.
5. Kiểm tra số tác động đã chấp nhận vẫn là một và kết quả trả về phù hợp.
6. Thử cùng ID nhưng payload khác, kiểm tra không bị coi là duplicate hợp lệ.

Chỉ assert số lần gọi một mock repository không đủ cho test này. Phải kiểm chứng trạng thái và bằng chứng khử trùng cùng tồn tại theo hợp đồng.

### 9.3. Không tra UNKNOWN từ một replica chậm rồi kết luận chưa chạy

Nếu observer/application query đi replica, một marker chưa xuất hiện có thể chỉ là replication lag. Với phép thử mất phản hồi, bắt đầu bằng cùng primary qua đường độc lập.

Nếu kiến trúc thật đối soát qua replica, phải có hợp đồng freshness hoặc fallback để không tạo tác động mới từ một kết quả thiếu chưa đủ tin cậy.

## 10. Đừng tạo lỗi sai tầng rồi kết luận đúng tầng

### 10.1. CLIENT KILL

Redis có CLIENT KILL để ngắt connection phù hợp bộ lọc. Nếu dùng trong môi trường thử nghiệm, chỉ chọn đúng connection ID mà fixture sở hữu từ một đường control riêng.

Không dùng bộ lọc rộng để giết mọi client rồi vô tình làm observer, health check hoặc test khác mất kết nối. Ngắt một connection cũng không chứng minh command cụ thể đã hoặc chưa được thực hiện trước lúc bị ngắt. Xem [CLIENT KILL](https://redis.io/docs/latest/commands/client-kill/).

### 10.2. CLIENT PAUSE

CLIENT PAUSE ảnh hưởng xử lý command theo chế độ/thời gian của server. Nó có thể hữu ích cho một test chuyên biệt trên Redis riêng, nhưng không giống việc chỉ làm mất response của một client.

Nếu dùng PAUSE trên server dùng chung, control và observer cũng có thể bị ảnh hưởng theo semantics chế độ. Không coi đây là lựa chọn thay thế không có tác dụng phụ cho proxy từng đường. Xem [CLIENT PAUSE](https://redis.io/docs/latest/commands/client-pause/).

### 10.3. Dừng container

Stop/restart container kiểm tra sự sống của tiến trình và dữ liệu theo cấu hình lưu bền. Nếu container mới có dataset rỗng, cần phân biệt mất dữ liệu do không bật persistence với mất command do network.

Một GET trả null sau restart không tự chứng minh lần ghi trước chưa từng chạy. Nó có thể đã chạy rồi dữ liệu không còn sau sự cố.

### 10.4. TCP packet loss không giống mất một RESP reply có chọn lọc

TCP có retransmission và stream ordering. Một mô phỏng cấp byte/socket không luôn đại diện chính xác một gói mạng mất trên mọi hạ tầng. Ghi đúng fault model đang thử; không dùng từ “packet loss” cho mọi latency/reset hoặc drop stream.

## 11. Timeout và giới hạn tài nguyên phải được đo cùng nhau

Các thời hạn có thể gồm connect, command, chờ future, request và thời gian toàn phép thử. Cần phân biệt nơi nào hết hạn và giữ log theo pha.

Một phép thử nên công bố:

```text
fault activation confirmed
command dispatched
observer saw effect
caller received timeout/error
fault removed
client recovery observed
business reconciliation completed
```

Dùng đồng hồ đơn điệu để đo khoảng thời gian trong test. Không assert “timeout đúng 300 ms” tuyệt đối: có scheduling, queue và transport. Chọn một cửa sổ có ý nghĩa để phát hiện đợi vô hạn hoặc retry vượt budget, đồng thời lưu thời gian thực khi fail.

Trong thời gian lỗi, theo dõi:

- Số logical request và số lần thử thực tế.
- Số command/future in-flight và queue depth.
- Reconnect, rejected request và callback chưa kết thúc.
- Heap, thread/executor và thời gian chờ pool.
- Số UNKNOWN và thời gian hoàn tất đối soát.
- Throughput/latency sau phục hồi, không chỉ trước lỗi.

Một caller timeout nhanh nhưng để vô hạn task chạy nền không phải phục hồi tốt. Một circuit breaker ngừng gọi cũng không tự giải quyết request ghi đã có kết quả chưa rõ.

## 12. Cluster, Sentinel và đường proxy bị đi vòng

Một client cluster-aware có thể dùng endpoint bootstrap rồi khám phá địa chỉ node thật. Nếu chỉ proxy bootstrap nhưng topology trả địa chỉ trực tiếp, nhiều command có thể đi vòng khỏi proxy.

Với Sentinel, control endpoint và data endpoint là những đường khác nhau. Chặn Sentinel không giống chặn primary; chặn primary cũ không tự chặn primary mới sau failover.

Vì vậy cần sơ đồ thực tế:

```text
JVM -> endpoint bootstrap/control
JVM -> primary từng shard
JVM -> replica nếu có ReadFrom
JVM -> primary mới sau topology refresh
```

Mỗi đường liên quan đến fault model phải được route hoặc quan sát đúng. Cần xác minh địa chỉ client thật sự sử dụng, không chỉ string URI ban đầu trong test.

Bắt đầu lost-response test trên standalone để giảm biến số. Test topology có mục tiêu riêng cần proxy/node mapping và observer theo shard/role phù hợp.

## 13. Cleanup và tránh nhiễm sang test sau

### 13.1. Thứ tự kết thúc

Một trình tự tham khảo:

1. Ngừng phát request mới và tắt retry/scheduler thuộc test.
2. Xác định các future/task đang bay, chờ hoặc hủy theo policy.
3. Đóng connection thử nghiệm không muốn tái sử dụng, đặc biệt khi response bị giữ/mất.
4. Gỡ toxic hoặc xóa proxy thuộc fixture qua control plane.
5. Đối soát trạng thái cuối và dọn đúng key bằng đường sạch có ownership.
6. Đóng observer, client, container/network do fixture sở hữu.

Nếu test cần kiểm tra reconnect trên cùng connection thì giữ nó theo đúng mục tiêu, nhưng phải có teardown cuối cùng không để background replay ghi lại key sau cleanup.

### 13.2. Cleanup lỗi cũng cần được báo

Dùng `finally` hoặc lifecycle để gỡ toxic ngay cả khi assertion thất bại. Nếu remove toxic, đóng connection hoặc xóa key cũng lỗi, không che exception gốc của phép thử.

Không gọi reset toàn proxy server khi nó đang phục vụ các test khác. Tên proxy/toxic và container nên có scope riêng hoặc được điều phối theo lifecycle class. Chạy song song không an toàn nếu nhiều test cùng bật/tắt một proxy mà không cô lập.

### 13.3. Phải có kiểm tra baseline cho test sau

Một test kế tiếp không nên được coi là phép kiểm tra phục hồi của test trước. Mỗi fault test phải tự chứng minh baseline, fault active và recovery hoặc cleanup của nó. Lỗi còn sót phải được báo ở đúng test gây ra.

## 14. Ma trận kết quả và bài thực hành

| Tình huống | Assertion caller | Assertion dữ liệu | Assertion phục hồi |
|---|---|---|---|
| Kết nối ban đầu bị từ chối | Lỗi trong budget | Không suy tác động nếu chưa gửi | Lần kết nối mới hoạt động sau khi endpoint sẵn |
| Response trễ của GET | Timeout/lỗi theo policy | Không thay đổi dữ liệu | Request mới không bị giữ vô hạn |
| Response mất sau INCR | UNKNOWN hoặc exception đúng tầng | Counter đã tăng theo observer | Không retry mù tạo thêm tác động |
| Replay được bật | Lỗi/hoàn tất theo hợp đồng | Đếm tác động thực tế | Idempotency hoặc policy trùng được giữ |
| Idempotent write cùng request ID | Kết quả có thể tra lại | Một tác động đã chấp nhận | Retry trả kết quả phù hợp |
| Lỗi kéo dài dưới tải giới hạn | Từ chối/chờ có giới hạn | Không ghi ngoài scope | Queue/heap và tải dồn được kiểm soát |

Bài thực hành trên môi trường riêng:

1. Dựng Redis và proxy, xác minh ứng dụng đi qua proxy còn observer đi trực tiếp.
2. Tạo test latency DOWNSTREAM cố định cho GET; đo lỗi ở caller trong một cửa sổ hợp lý.
3. Thực hiện kịch bản INCR bị mất response và chứng minh trạng thái `caller timeout / server counter=1`.
4. Bật lại cấu hình reconnect/replay thật của ứng dụng trong test riêng; đối soát số lần tác động.
5. Thêm service có request ID/idempotency và thử lại cùng ý định sau lỗi.
6. Ngắt connection kéo dài với lượng request bị giới hạn, quan sát queue và recovery.
7. Cố ý để một assertion fail để kiểm tra fixture vẫn gỡ toxic và đóng tài nguyên.
8. Nếu hệ thống dùng Cluster/Sentinel, vẽ đường đi sau khám phá topology trước khi mở rộng fault test.

Hồ sơ phép thử cần ghi rõ fault model, điểm kích hoạt, timeout, policy replay/retry, route quan sát, bất biến dữ liệu và cleanup. Giá trị của fault injection nằm ở bằng chứng rằng ứng dụng vẫn giữ hợp đồng khi thông tin bị mất, chứ không chỉ ở khả năng làm một lời gọi Java ném exception.