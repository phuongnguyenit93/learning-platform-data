# Kết nối Sentinel, Cluster và tự phát hiện thay đổi topology

## 1. Địa chỉ khởi đầu không nhất thiết là nơi phục vụ cuối cùng

Một ứng dụng Java kết nối được Redis lúc khởi động nhưng lỗi sau khi chuyển primary. Ứng dụng khác đọc được một số khóa nhưng nhận `MOVED` với những khóa khác. Trong cả hai trường hợp, cấu hình một `host:port` còn thiếu thông tin về mô hình triển khai.

**Topology** là cách các node, vai trò và phân vùng dữ liệu được tổ chức. **Discovery** tìm địa chỉ và vai trò hiện tại từ các nguồn khởi đầu. **Topology refresh** cập nhật hiểu biết của client khi có thay đổi. **Reconnect** chỉ là lập lại đường kết nối; nó không tự bảo đảm client tìm đúng vai trò hoặc đúng shard.

Ba mô hình cần phân biệt:

| Mô hình | Client phải biết gì? | Chuyện gì có thể thay đổi? |
| --- | --- | --- |
| Standalone | Endpoint phục vụ dữ liệu | Endpoint hoặc kết nối theo cơ chế bên ngoài |
| Primary–replica có Sentinel | Danh sách Sentinel và tên dịch vụ được giám sát | Node nào đang là primary |
| Redis Open Source Cluster | Một số seed node, bản đồ hash slot | Chủ sở hữu slot, node và vai trò primary/replica |

Sentinel cung cấp phát hiện primary và điều phối failover cho một nhóm replication; nó không chia dữ liệu thành các hash slot. Redis Cluster phân mảnh dữ liệu và có cơ chế phát hiện/failover của chính cụm; không cần ghép Sentinel để tạo bản đồ slot.

Bài này tập trung vào client Java biết topology. Những dịch vụ có proxy hoặc endpoint do nhà cung cấp quản lý có thể yêu cầu mô hình client khác; phải theo giao thức endpoint thực sự cung cấp.

## 2. Sentinel: tên dịch vụ ổn định, địa chỉ primary thay đổi

Giả sử dịch vụ Redis có tên logic `orders-main`:

```text
Ứng dụng Java
    ├── hỏi Sentinel A/B/C: primary của orders-main ở đâu?
    └── kết nối trực tiếp tới Redis primary được trả về
                              └── replication tới replica
```

Sentinel không đứng giữa để chuyển tiếp từng `GET` hay `SET`. Ứng dụng cần truy cập được cả Sentinel lẫn endpoint Redis được khám phá.

Quy trình discovery cơ bản gồm thử các Sentinel đã biết, hỏi `SENTINEL get-master-addr-by-name`, nhận địa chỉ rồi kiểm tra/kết nối node dữ liệu phù hợp. Một client Sentinel-aware cần lặp lại discovery khi phải phục hồi kết nối hoặc vai trò. Cơ chế này được mô tả tại [Sentinel client specification](https://redis.io/docs/latest/develop/reference/sentinel-clients/).

`orders-main` là tên cấu hình được Sentinel giám sát, không phải tên máy chủ tùy ý. Gõ nhầm tên có thể khiến Sentinel hoạt động bình thường nhưng không trả về primary cho ứng dụng.

### 2.1. Nhiều Sentinel tăng khả năng tìm được nguồn discovery

Cấu hình nhiều địa chỉ giúp client tiếp tục thử khi một Sentinel không truy cập được. Nó khác với yêu cầu quorum và bầu chọn của Sentinel ở phía điều khiển failover.

Ví dụ thường dùng ba Sentinel nằm ở các vùng lỗi phù hợp. Quorum xác định khi nào đủ Sentinel đồng ý primary bị down; quyền thực hiện failover còn liên quan tới đa số Sentinel để bầu chọn. Không suy rằng “client còn truy cập được một Sentinel” đồng nghĩa nhóm Sentinel chắc chắn đủ điều kiện chuyển primary. Xem [High availability with Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).

### 2.2. Sau failover, kết nối cũ cần được thay thế

Một thay đổi có thể diễn ra như sau:

```text
Redis A là primary
    ↓ A không khả dụng theo cơ chế phát hiện
Sentinel điều phối chuyển Redis B lên primary
    ↓
Client nhận lỗi/thông báo hoặc cần kết nối lại
    ↓
Client hỏi lại topology và nối tới B
```

Chi tiết nhận sự kiện, kiểm tra vai trò và thay pool/kết nối phụ thuộc client, loại connection provider và phiên bản. Không tự viết một lần hỏi Sentinel lúc startup rồi giữ IP đó suốt vòng đời ứng dụng; như vậy phần discovery đã bị biến thành cấu hình tĩnh.

Một command đang chạy ở thời điểm chuyển vai trò vẫn có thể lỗi hoặc có kết quả chưa biết. Tự tìm primary mới không biến failover thành một khoảng thời gian hoàn toàn không có lỗi ứng dụng.

## 3. Ví dụ Lettuce kết nối qua Sentinel

Ví dụ Java dưới đây dùng API Lettuce và các hostname minh họa của môi trường thử nghiệm. Cần dependency `io.lettuce:lettuce-core` tương thích JDK/framework.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;

import java.time.Duration;

RedisURI sentinelUri = RedisURI.Builder
    .sentinel("sentinel-a.internal", 26379, "orders-main")
    .withSentinel("sentinel-b.internal", 26379)
    .withSentinel("sentinel-c.internal", 26379)
    .withTimeout(Duration.ofSeconds(2))
    .build();

RedisClient client = RedisClient.create(sentinelUri);
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    connection.sync().set(
        "demo:sentinel:health",
        "ready",
        SetArgs.Builder.ex(30)
    );
    System.out.println(connection.sync().get("demo:sentinel:health"));
} finally {
    client.shutdown();
}
```

Đặt các câu lệnh trong một phương thức thích hợp. Trong dịch vụ chạy lâu, tạo client theo vòng đời ứng dụng và tái sử dụng kết nối; không mở/đóng client cho từng request.

URI ở đây mang thông tin Sentinel nên client có thể tìm primary. Việc kết nối trực tiếp tới một Sentinel để chạy các lệnh quản trị Sentinel là một loại kết nối khác với kết nối dữ liệu được khám phá từ Sentinel.

Nếu cần đọc từ replica và nhận topology primary/replica theo provider của Lettuce, có API `MasterReplica` với cấu hình `ReadFrom`. Không tự cho rằng connection đơn giản ở trên đã phân phối đọc sang replica. Lettuce trình bày các mô hình riêng tại [High-Availability and Sharding](https://redis.github.io/lettuce/ha-sharding/).

Các ví dụ địa chỉ không chứa cấu hình bảo mật đầy đủ. Khi triển khai, cấu hình riêng thông tin xác thực của Sentinel và node dữ liệu, TLS và kiểm tra chứng chỉ theo phiên bản client. Một bộ credentials đúng với Sentinel không tự được coi là đúng cho primary/replica.

## 4. Ví dụ Jedis với Sentinel client hiện đại

Jedis từ 7.2 có `RedisSentinelClient`; các dự án cũ có thể còn dùng `JedisSentinelPool`. Cần dùng API đúng với dependency đã chọn.

```java
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisSentinelClient;
import redis.clients.jedis.params.SetParams;

import java.util.Set;

Set<HostAndPort> sentinels = Set.of(
    new HostAndPort("sentinel-a.internal", 26379),
    new HostAndPort("sentinel-b.internal", 26379),
    new HostAndPort("sentinel-c.internal", 26379)
);

try (RedisSentinelClient client = RedisSentinelClient.builder()
        .masterName("orders-main")
        .sentinels(sentinels)
        .build()) {
    client.set("demo:sentinel:jedis", "ready", SetParams.setParams().ex(30));
    System.out.println(client.get("demo:sentinel:jedis"));
}
```

Client này quản lý cơ chế tìm primary và tài nguyên kết nối theo thiết kế của nó. Không lấy địa chỉ primary một lần rồi thay bằng một pooled client standalone cố định nếu vẫn muốn tự thích ứng với failover.

Trong API hiện hành, `clientConfig()` cấu hình node dữ liệu và `sentinelClientConfig()` cấu hình Sentinel. Tài liệu cũng nêu `RedisSentinelClient` gửi lệnh tới primary, không cung cấp đọc replica trong lớp này. Xem [Jedis: kết nối Sentinel](https://redis.io/docs/latest/develop/clients/jedis/connect/).

Chính sách pool, timeout kết nối, socket và chờ mượn phải được cấu hình theo deadline ứng dụng. Đoạn demo chỉ thể hiện discovery; không nên dùng thời gian chờ mặc định mà chưa đối chiếu yêu cầu vận hành.

## 5. Cluster: client giữ bản đồ slot để định tuyến

Redis Open Source Cluster phân phối khóa theo 16.384 hash slot. Mỗi slot thuộc một primary tại một thời điểm theo topology hiện tại; replica có thể được chuyển lên khi cơ chế failover của cụm cho phép.

```text
Ứng dụng có slot map
    ├── slot 0..5460      → primary A
    ├── slot 5461..10922  → primary B
    └── slot 10923..16383 → primary C
```

Các khoảng trên chỉ minh họa, không phải cách phân chia bắt buộc. Client tính slot từ byte của key rồi chọn node theo bản đồ.

Seed node là nơi bắt đầu lấy topology. Nó không nhất thiết là chủ sở hữu của mọi key và không phải một proxy để chuyển tất cả lệnh. Client cần truy cập được các node dữ liệu mà topology/redirect công bố, không chỉ một seed.

`MOVED` và `ASK` là hai cơ chế giúp client xử lý khi hiểu biết hiện tại chưa khớp vị trí dữ liệu. Các quy tắc định tuyến và hash tag được nêu trong [đặc tả Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

### 5.1. `MOVED`: vị trí slot đã thay đổi

Một phản hồi có dạng:

```text
MOVED <slot> <host>:<port>
```

Client Cluster-aware có thể gửi lại tới node được chỉ định và cập nhật hiểu biết về slot/topology. Ứng dụng thường không cần tự bắt chuỗi lỗi rồi viết lại giao thức định tuyến.

Nếu dùng client standalone trỏ vào một node của Cluster, một số key có thể trùng slot của node đó nên hoạt động, còn key khác nhận `MOVED`. Việc một lần `GET` thành công không chứng minh client đã được cấu hình đúng mô hình.

### 5.2. `ASK`: chuyển hướng tạm thời khi dịch chuyển dữ liệu

Trong resharding, một lệnh có thể được yêu cầu gửi tạm tới node khác. Client cần dùng `ASKING` theo giao thức trên kết nối tới đích trước lệnh được chuyển, thay vì coi toàn bộ slot đã đổi chủ vĩnh viễn chỉ từ một phản hồi `ASK`.

Không nhầm hai phản hồi trên với timeout mạng. Với một redirect hợp lệ, server đang chỉ dẫn định tuyến; với timeout sau khi gửi lệnh ghi, ứng dụng có thể không biết lệnh đã được thực hiện hay chưa.

## 6. Ví dụ Lettuce Cluster và refresh tường minh

```java
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

import java.time.Duration;
import java.util.List;

List<RedisURI> seeds = List.of(
    RedisURI.Builder.redis("redis-a.internal", 6379)
        .withTimeout(Duration.ofSeconds(2)).build(),
    RedisURI.Builder.redis("redis-b.internal", 6379)
        .withTimeout(Duration.ofSeconds(2)).build(),
    RedisURI.Builder.redis("redis-c.internal", 6379)
        .withTimeout(Duration.ofSeconds(2)).build()
);

ClusterTopologyRefreshOptions refresh = ClusterTopologyRefreshOptions.builder()
    .enablePeriodicRefresh(Duration.ofSeconds(30))
    .enableAllAdaptiveRefreshTriggers()
    .adaptiveRefreshTriggersTimeout(Duration.ofSeconds(5))
    .build();

RedisClusterClient client = RedisClusterClient.create(seeds);
client.setOptions(ClusterClientOptions.builder()
    .topologyRefreshOptions(refresh)
    .build());

try (StatefulRedisClusterConnection<String, String> connection = client.connect()) {
    connection.sync().set(
        "demo:cluster:{42}:health",
        "ready",
        SetArgs.Builder.ex(30)
    );
    System.out.println(connection.sync().get("demo:cluster:{42}:health"));
} finally {
    client.shutdown();
}
```

Đây là ví dụ cú pháp cấu hình, không phải khuyến nghị các giá trị 2, 5 hoặc 30 giây cho mọi hệ thống. Cần điều chỉnh theo RTT, quy mô cụm, số instance, SLO và cách nhà cung cấp vận hành endpoint.

`RedisClusterClient` giữ topology cho các connection thuộc client đó. Không tạo một client mới mỗi request chỉ để buộc tải lại topology; cách đó làm tăng discovery, socket và tài nguyên nền.

Lettuce tự xử lý `MOVED`/`ASK`; refresh giúp giảm việc tiếp tục dùng bản đồ cũ. Hướng dẫn chính thức có tại [Lettuce production usage](https://redis.io/docs/latest/develop/clients/lettuce/produsage/).

### 6.1. Hai nguồn kích hoạt refresh

| Kiểu | Khi nào chạy? | Giá trị |
| --- | --- | --- |
| Periodic | Sau khoảng thời gian cấu hình | Có thể cập nhật ngay cả khi chưa có nhiều lệnh chạm vùng thay đổi |
| Adaptive | Khi có sự kiện như redirect, reconnect kéo dài, node/slot chưa biết | Phản ứng theo dấu hiệu topology cũ |

Adaptive trigger có giới hạn tần suất để nhiều lỗi không gây bão refresh. Periodic refresh cũng tạo tải; chu kỳ rất ngắn nhân với nhiều JVM và nhiều node có thể làm control plane bận hơn.

Đừng áp dụng một kết luận về default cho mọi phiên bản Lettuce. Ví dụ, mã nguồn hiện hành ghi nhận các thay đổi default adaptive trigger và timeout từ Lettuce 7.0. Vì vậy, đọc đúng version dependency và cấu hình tường minh khi đó là yêu cầu vận hành. Xem [ClusterTopologyRefreshOptions](https://github.com/redis/lettuce/blob/main/src/main/java/io/lettuce/core/cluster/ClusterTopologyRefreshOptions.java).

### 6.2. Nguồn refresh và kết nối cũ

Refresh có thể dùng seed hoặc các node được khám phá, tùy cấu hình. Dynamic refresh source không sửa được địa chỉ được công bố sai hoặc mạng không cho truy cập node mới.

Kết nối tới node đã rời cụm cần được đóng theo cơ chế phù hợp, nếu không client có thể giữ tài nguyên hoặc reconnect tới node không còn phục vụ. Các tùy chọn nguồn refresh, trigger và stale connection được giải thích tại [Lettuce client options](https://github.com/redis/lettuce/blob/main/docs/advanced-usage/client-options.md).

Cần cân bằng khả năng tìm nguồn topology khi một seed chết với chi phí hỏi nhiều node. Không vô hiệu hóa kiểm tra node hoặc thay đổi quy tắc định tuyến chỉ để làm một lỗi mạng biến mất mà chưa hiểu endpoint triển khai.

## 7. Ví dụ Jedis Cluster

Với API Jedis mới từ 7.2 trở lên:

```java
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisClusterClient;
import redis.clients.jedis.params.SetParams;

import java.util.Set;

Set<HostAndPort> seeds = Set.of(
    new HostAndPort("redis-a.internal", 6379),
    new HostAndPort("redis-b.internal", 6379),
    new HostAndPort("redis-c.internal", 6379)
);

try (RedisClusterClient client = RedisClusterClient.create(seeds)) {
    client.set("demo:cluster:{42}:jedis", "ready", SetParams.setParams().ex(30));
    System.out.println(client.get("demo:cluster:{42}:jedis"));
}
```

Jedis cũ thường dùng `JedisCluster`; không trộn hai thế hệ API trong một cấu hình. Cluster client quản lý định tuyến và tài nguyên theo node. Chi tiết giới hạn redirect, timeout, refresh nền và pool cần đọc theo phiên bản, không sao chép tên tùy chọn của Lettuce sang Jedis.

Một danh sách seed có nhiều node giúp tránh phụ thuộc duy nhất vào một node ở lúc bootstrap. Tuy nhiên, mọi seed cùng nằm sau một lỗi mạng hoặc cùng công bố địa chỉ không truy cập được vẫn làm discovery thất bại.

Không giữ một kết nối thô tới node A rồi tự cho rằng nó luôn là đường ghi đúng cho mọi key sau khi reshard/failover. Các đường gọi native, pipeline, script và giao dịch cũng phải được đánh giá trong bối cảnh Cluster.

## 8. Hash tag và ràng buộc dữ liệu vẫn tồn tại sau discovery

Cluster client có thể định tuyến lệnh, nhưng không biến một thao tác nhiều slot thành giao dịch nguyên tử xuyên cụm.

Ví dụ:

```text
order:{o:731}:header
order:{o:731}:items
order:{o:731}:state
```

Các khóa cùng tag có thể phục vụ thao tác nhiều khóa trong phạm vi slot theo giao thức. Ngược lại, `order:731:header` và `inventory:sku-9` không được bảo đảm cùng slot chỉ vì cùng một ứng dụng sử dụng.

Cần kiểm tra:

- Script/Lua hoặc transaction dùng các key có cùng slot không?
- Phiên bản client thực hiện một số lệnh nhiều key bằng một lệnh hay tách thành nhiều thao tác?
- Lệnh trả lỗi chéo slot hay có thể đã thực hiện một phần ở những API hỗ trợ phân tán?
- Có đang dùng database khác 0 từ cấu hình standalone cũ không?

Redis Open Source Cluster chỉ hỗ trợ database 0 theo mô hình thông dụng của nó; không chuyển nguyên một thiết kế dựa vào nhiều logical database sang Cluster mà không xem lại namespace.

Một logical Cluster connection có thể sử dụng nhiều kết nối vật lý. Khi tính giới hạn socket/pool, phải xét số node, kiểu đọc replica, số client trong JVM và tổng số instance ứng dụng.

## 9. Địa chỉ được công bố phải dùng được từ mạng của ứng dụng

Lỗi phổ biến nhất sau discovery là “nối seed được nhưng không nối node được”. Seed hoặc Sentinel trả về địa chỉ mà Java process không thể truy cập:

```text
Java → public seed: thành công
          ↓ topology trả 10.x.y.z:6379
Java → địa chỉ nội bộ đó: timeout
```

Nguyên nhân có thể là NAT, container, port mapping, DNS, firewall, TLS hoặc cấu hình announce. Sửa điểm mạng/công bố địa chỉ hoặc cơ chế ánh xạ được môi trường hỗ trợ; tăng timeout không biến địa chỉ sai thành địa chỉ đúng.

Cần kiểm tra từ đúng nơi ứng dụng chạy:

| Lớp | Câu hỏi |
| --- | --- |
| DNS | Hostname được khám phá có phân giải được không? |
| Kết nối | Node mới và port dữ liệu có truy cập được không? |
| TLS | Chứng chỉ có phù hợp hostname endpoint không? |
| Xác thực | Credentials/ACL có tồn tại trên mọi node cần truy cập không? |
| Discovery | Lệnh cần lấy topology có được phép không? |
| Định tuyến | Client có đúng loại Sentinel/Cluster theo endpoint không? |

Phân biệt port client dùng với cluster bus dành cho liên lạc giữa node. Mở được cổng seed cho ứng dụng chưa chứng minh các kênh node–node của cụm đang khỏe, và ứng dụng không cần giả làm thành viên cluster bus.

Với endpoint proxy/managed service, client có thể được yêu cầu dùng một điểm vào che topology, hoặc dùng Cluster protocol thật. Không suy mô hình từ chữ “cluster” trong tên sản phẩm; kiểm tra tài liệu endpoint cụ thể và chính sách hỗ trợ của nhà cung cấp.

## 10. Authentication và ACL có hai mặt: dữ liệu và discovery

Một tài khoản chạy được `GET`/`SET` chưa chắc được phép gọi các lệnh discovery mà client sử dụng. Khi hạ quyền ACL, cần kiểm thử cả khởi động, refresh và failover, không chỉ một lệnh đọc thông thường.

Với Sentinel, thường phải xem xét riêng:

1. Ứng dụng xác thực với Sentinel để hỏi topology.
2. Ứng dụng xác thực với node dữ liệu hiện tại và node có thể được promote.
3. Sentinel tự xác thực với các Redis node để giám sát/điều phối theo cấu hình vận hành.

Đó là các luồng cấu hình khác nhau. Đổi mật khẩu của một nơi mà bỏ sót nơi khác có thể chỉ lộ lỗi khi failover xảy ra.

Không ghi secret, URI có mật khẩu hoặc nội dung thông điệp nhạy cảm vào log discovery. Có thể ghi endpoint, role, slot và mã lỗi sau khi che thông tin cần thiết. Cần có quyền chẩn đoán phù hợp để xác nhận topology mà không mở rộng quyền ghi dữ liệu tùy tiện.

## 11. Reconnect và refresh không đồng nghĩa retry nghiệp vụ an toàn

Giả sử ứng dụng gửi `INCR payment-attempts:{42}`:

```text
Client gửi INCR
Redis thực hiện tăng
Kết nối mất trước khi response về
Client tìm được primary mới
Ứng dụng gửi lại INCR
```

Discovery đã hoàn thành công việc của nó, nhưng ứng dụng vẫn phải giải quyết kết quả chưa biết. Lần gửi lại có thể tạo một tác dụng phụ nữa. Tương tự, một `XADD` hoặc một giao dịch có thể cần định danh nghiệp vụ và cơ chế chống lặp.

Lettuce mô tả các quy tắc gửi/replay và các giới hạn khi mất kết nối trong [Command execution reliability](https://github.com/redis/lettuce/blob/main/docs/advanced-usage/command-execution-reliability.md). Với Jedis và framework, cũng phải kiểm tra số lần gửi lại ở từng lớp.

Phân loại thao tác trước khi đặt retry:

| Loại tình huống | Cách diễn giải |
| --- | --- |
| Redirect `MOVED`/`ASK` hợp lệ | Vấn đề định tuyến theo giao thức Cluster |
| Không nối được node trước khi gửi | Chưa lập được đường thực hiện tại node đó |
| Mất response sau khi đã gửi | Có thể đã thực hiện, cần chính sách kết quả chưa biết |
| Timeout khi chờ pool/queue | Thiếu tài nguyên phía client hoặc quá ngân sách chờ |
| Lỗi dữ liệu/ACL/cross-slot | Không tự sửa chỉ bằng retry vô hạn |

Retry cần có giới hạn, backoff và deadline. Một sự cố topology diện rộng có thể khiến hàng nghìn JVM cùng reconnect/refresh/retry; hàng chờ không giới hạn sẽ làm sự cố Redis lan sang heap và thread của ứng dụng.

## 12. Phục hồi kết nối không bảo đảm không mất ghi

Sentinel và Cluster đều dựa trên mô hình replication có những cửa sổ dữ liệu chưa đồng bộ. Một ghi đã được primary phản hồi có thể chưa có trên replica được promote trong một số tình huống.

Tự phát hiện primary mới giải quyết câu hỏi “kết nối tới đâu tiếp”, không tự giải quyết câu hỏi “mọi ghi vừa được xác nhận còn tồn tại không”. Cần đánh giá persistence, replication, cơ chế xác nhận và khôi phục theo yêu cầu dữ liệu. Xem [Redis replication](https://redis.io/docs/latest/manual/replication/).

Tương tự, đọc replica có thể cung cấp dữ liệu cũ hơn. Sau một lần ghi, đọc qua đường replica không tự có read-your-writes. Thay đổi topology có thể làm lựa chọn replica và độ trễ replication khác đi; đây là một phần của hợp đồng nhất quán ứng dụng.

Khi Redis giữ cache có thể tái tạo, chính sách phục hồi có thể ưu tiên sẵn sàng và rebuild. Khi Redis giữ công việc hoặc trạng thái cần độ tin cậy cao, phải có đường đối soát mạnh hơn. Không dùng cùng một lời hứa dữ liệu cho hai loại workload chỉ vì cùng client.

## 13. Ngân sách thời gian phục hồi

Thời gian ứng dụng nhận lại được kết quả tốt phụ thuộc nhiều thành phần:

```text
phát hiện lỗi ở server/client
    + bầu chọn/promote khi cần
    + cập nhật hoặc hỏi lại topology
    + DNS/TCP/TLS/AUTH
    + mượn/tạo kết nối và giải quyết công việc đang chờ
```

Các phần có thể chồng lấn, nên đây là cách phân tích đường phục hồi chứ không phải công thức tổng cứng cho mọi sự cố.

Một chu kỳ periodic refresh 30 giây không có nghĩa failover luôn mất 30 giây. Adaptive event có thể làm client cập nhật sớm hơn; ngược lại, quorum, timeout, mạng hoặc node không đủ điều kiện có thể khiến lâu hơn nhiều.

Nên định nghĩa các ngân sách riêng:

- Timeout kết nối/discovery tới một endpoint.
- Timeout command và thời gian chờ pool/queue.
- Ngân sách tổng của request và số lần gửi lại.
- SLO phục hồi của dịch vụ trong các kịch bản đã kiểm thử.

Lệnh blocking cần timeout phù hợp với khoảng `BLOCK` hoặc thời gian chờ dự kiến. Không để một socket chờ vô hạn làm đường shutdown hoặc đường phục hồi treo không kiểm soát.

## 14. Chẩn đoán bằng bằng chứng từ cả server và JVM

Một số lệnh đọc trong môi trường được phép chẩn đoán:

```redis
SENTINEL get-master-addr-by-name orders-main
SENTINEL master orders-main
ROLE
INFO replication
CLUSTER INFO
CLUSTER SHARDS
CLUSTER KEYSLOT order:{o:731}:header
```

Các lệnh Sentinel gửi tới endpoint Sentinel; `ROLE`, `INFO replication` và các lệnh Cluster gửi tới Redis node phù hợp. `CLUSTER SHARDS` cần Redis 7.0 trở lên; với phiên bản khác dùng công cụ discovery tương thích. Một endpoint proxy có thể giới hạn tập lệnh chẩn đoán.

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Không tìm thấy primary theo tên | Sai master name, Sentinel chưa giám sát hoặc chưa truy cập đúng Sentinel |
| Nối Sentinel được, nối Redis không được | Endpoint được trả về, routing, TLS và credentials dữ liệu |
| Lỗi `READONLY` khi ghi sau thay đổi | Đang tới replica, role/map/pool chưa khớp; kiểm tra lại discovery |
| `MOVED` lộ ra tới ứng dụng liên tục | Dùng sai client hoặc redirect/topology không được xử lý đúng |
| `ASK` tăng khi reshard | Kiểm tra hoạt động chuyển slot, tần suất và thời gian kéo dài |
| Refresh lặp nhưng không ổn định | Địa chỉ announce, node mới không truy cập được hoặc view chưa hội tụ |
| `NOPERM` chỉ xuất hiện lúc failover | Quyền discovery, role và credentials trên node mới |
| Pool tăng/chờ dài sau failover | Kết nối cũ, giới hạn pool, thời gian tạo kết nối và retry đồng loạt |

Ở JVM, quan sát thời gian discovery/refresh, kết nối theo node, reconnect, command timeout, pool wait, in-flight và tỷ lệ thành công theo endpoint. Đối chiếu với thời điểm server đổi role/slot; một dòng log “reconnected” chưa đủ chứng minh ứng dụng đã phục hồi nghiệp vụ.

## 15. Thực hành thay đổi topology có kiểm soát

Thực hiện trong môi trường thử nghiệm với dữ liệu có thể tái tạo và các kịch bản đã chuẩn bị. Không cần tạo một vòng lặp ghi phá tải để kiểm tra discovery; một luồng kiểm tra có định danh và tốc độ giới hạn đủ giúp quan sát đường chuyển.

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Một Sentinel seed không truy cập được trước startup | Client còn tìm được nguồn discovery khác |
| Sentinel promote replica thành primary | Client nối đúng primary mới mà không sửa IP trong ứng dụng |
| Node cũ quay lại với vai trò replica | Không tiếp tục gửi ghi vào đường cũ |
| Một Cluster seed không hoạt động | Bootstrap còn thành công qua seed khác |
| Chuyển slot giữa hai primary | `MOVED`/`ASK` được xử lý và map hội tụ |
| Promote replica của một shard | Lệnh cho slot tương ứng phục hồi theo ngân sách |
| Node mới công bố địa chỉ không truy cập được | Có lỗi và số đo rõ, không chỉ retry vô hạn |
| ACL không cho lệnh discovery | Khởi động/refresh thất bại có nguyên nhân cụ thể |
| Mất response lệnh ghi | Cơ chế kết quả chưa biết/idempotency không làm tác dụng phụ trùng |
| Shutdown trong lúc reconnect | Tài nguyên được dừng theo quyền sở hữu, không giữ JVM ngoài ý muốn |

Ghi lại mốc sự cố, mốc topology đổi, lần client nhận lỗi đầu, lần discovery/refresh thành công và lần nghiệp vụ thành công đầu tiên. Cũng kiểm tra dữ liệu sau sự cố: “đã nối lại” và “không mất công việc” là hai kết quả khác nhau.

## 16. Câu hỏi tự kiểm tra

1. Vì sao kết nối tới Sentinel không giống kết nối tới Redis primary?
2. Danh sách nhiều Sentinel của client khác quorum failover ở đâu?
3. Seed node của Cluster có vai trò gì, và vì sao ứng dụng phải truy cập được node được khám phá?
4. `MOVED` và `ASK` khác nhau thế nào khi cập nhật slot map?
5. Vì sao không nên tạo lại `RedisClusterClient` cho từng request để cập nhật topology?
6. Chu kỳ periodic refresh 30 giây có phải SLA phục hồi 30 giây không?
7. Tại sao phát hiện primary mới không làm việc retry `INCR` sau timeout trở nên đúng một lần?
8. Khi node mới chỉ lỗi `NOPERM`, cần kiểm tra những luồng credentials/ACL nào?

Một client biết topology cần cấu hình đúng mô hình, đủ nguồn khởi đầu, truy cập được endpoint được công bố và cập nhật vai trò/slot theo phiên bản thư viện. Khi kết hợp với deadline, giới hạn retry, quan sát và kiểm thử failover, khả năng tự discovery mới trở thành khả năng phục hồi có thể đánh giá được của ứng dụng.