# Tách kết nối đọc replica và kiểm soát dữ liệu cũ

## Mục tiêu và tình huống

Trong chương **Java và máy khách**, bài này giải thích cách chuyển một phần lượt đọc Redis sang replica mà vẫn giữ rõ hợp đồng về dữ liệu cũ. Mục tiêu không chỉ là cấu hình “read replica”, mà còn xác định request nào được đọc cũ, request nào phải đi tới primary và ứng dụng làm gì khi không đạt mức mới cần thiết.

Tình huống điển hình:

```text
Người dùng đổi tên từ An thành Bình.
Primary nhận ghi và trả thành công.
Request tiếp theo được đọc từ replica chưa nhận ghi.
Giao diện lại hiển thị An.
```

Redis replication mặc định bất đồng bộ. Ghi được primary xác nhận không có nghĩa mọi replica đã sẵn sàng trả giá trị mới. Xem [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Sau bài học, bạn có thể:

- Phân loại yêu cầu đọc theo mức chịu cũ.
- Tách connection theo chính sách routing trong Java.
- Hiểu đúng các lựa chọn `ReadFrom` của Lettuce.
- Dùng phiên bản dữ liệu và đường fallback để thực hiện một hợp đồng đọc rõ ràng.
- Đánh giá replica miss, cache nhiều tầng, failover, WAIT và các chỉ số lag.

Ví dụ dùng Java 17 trở lên và Lettuce 7.9.0.RELEASE làm mốc API. Cần đối chiếu phiên bản client, topology và dịch vụ Redis thật khi áp dụng.

## 1. Replica giúp chia tải đọc, đồng thời tạo thêm trạng thái cần xét

### 1.1. Dòng thời gian replication

```text
T0 primary có version 10, replica có version 10
T1 ứng dụng ghi version 11 vào primary
T2 primary trả kết quả ghi thành công
T3 request GET tới replica -> có thể vẫn trả version 10
T4 replica nhận và áp dụng thay đổi -> có version 11
```

Độ trễ giữa các mốc thay đổi theo tải, network, quá trình đồng bộ và tình trạng node. Không có một thời gian ngủ cố định sau ghi luôn đủ cho mọi lần đọc.

```mermaid
flowchart LR
    W[Java ghi dữ liệu] --> P[Primary]
    P -->|replication bất đồng bộ| R1[Replica 1]
    P -->|replication bất đồng bộ| R2[Replica 2]
    C[Đọc cần dữ liệu mới] --> P
    E[Đọc chấp nhận dữ liệu cũ] --> R1
    E --> R2
```

### 1.2. Các yêu cầu nhất quán khác nhau

| Yêu cầu | Ý nghĩa |
|---|---|
| Đọc chấp nhận cũ | Có thể trả một trạng thái trước đó theo hợp đồng ứng dụng |
| Read-your-writes | Sau một ghi đã được chấp nhận, phiên đọc không được lùi trước ghi đó |
| Monotonic reads | Một người đọc đã thấy version 12 không được quay lại version 10 |
| Giới hạn độ cũ | Có yêu cầu định lượng về mức trễ hoặc phiên bản tối thiểu |
| Đọc để ra quyết định ghi | Trạng thái đọc phải được kiểm tra cùng điều kiện cập nhật phù hợp |

`ReadFrom.REPLICA_PREFERRED` là quy tắc chọn node, không phải cách tự thực hiện tất cả yêu cầu trong bảng. Đọc từ một replica khác nhau qua các lần có thể tạo cảm giác dữ liệu đi lùi.

### 1.3. Đọc primary có giới hạn nào?

Đọc primary hiện tại tránh độ trễ replication của replica trong hoạt động bình thường. Nhưng không nên suy thành “hệ thống không thể mất một ghi đã xác nhận”: failover, network partition và cấu hình lưu bền vẫn cần được xét riêng. Replication bất đồng bộ có thể để lại cửa sổ mất dữ liệu sau sự cố. Xem [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Cũng không được nhầm “mới nhất trong Redis” với “mới nhất ở database nguồn”. Nếu Redis là cache cập nhật trễ từ nguồn khác, primary Redis vẫn có thể chứa một bản cũ so với nguồn chuẩn.

## 2. Phân loại lượt đọc trước khi cấu hình client

| Lượt đọc | Chính sách thường cân nhắc | Lý do |
|---|---|---|
| Danh sách gợi ý hoặc bảng thống kê gần đúng | Replica nếu độ cũ được chấp nhận | Không trực tiếp quyết định một bất biến quan trọng |
| Xem lại dữ liệu vừa cập nhật | Primary hoặc đọc có minimumVersion | Tránh giao diện quay về trạng thái trước ghi |
| Kiểm tra quyền vừa bị thu hồi | Nguồn có thẩm quyền theo hợp đồng | Dữ liệu cũ có thể cho phép một hành động không còn hợp lệ |
| Kiểm tra khóa rồi quyết định chiếm khóa | Thao tác nguyên tử tại primary | Một GET replica không chứng minh khóa đang trống |
| Tăng counter, lấy job, ghi trạng thái | Đường ghi/điều phối phù hợp tại primary | Đây không phải đọc thuần túy để chia tải |
| Đối soát một thao tác ghi chưa rõ kết quả | Nơi giữ bằng chứng có thẩm quyền | Replica chưa có marker không chứng minh thao tác chưa chạy |
| Báo không tồn tại và tạo negative cache | Cần chính sách xác nhận riêng | Replica có thể chưa nhận lần tạo key |

Các dòng là hướng suy luận, không phải mặc định cho mọi tổ chức. Cần ghi rõ hậu quả của việc trả dữ liệu cũ, thời gian cho phép và khả năng sửa sai.

Một tên phương thức như `findById` chưa nói đủ semantics. Có thể cần API ứng dụng rõ hơn:

```text
findForDisplay(id)              // chấp nhận đọc cũ theo hợp đồng
findAfterWrite(id, minVersion)  // không trả thấp hơn phiên bản đã được biết
loadForDecision(id)             // dùng nguồn có thẩm quyền và điều kiện cập nhật
```

Tên và kiểu trả về giúp tầng gọi nhận ra sự đánh đổi thay vì mọi GET âm thầm đi replica.

## 3. ReadFrom của Lettuce: chọn node, không tự đo freshness nghiệp vụ

| Cấu hình | Ý nghĩa chính |
|---|---|
| `ReadFrom.UPSTREAM` | Chỉ đọc từ primary/upstream |
| `ReadFrom.UPSTREAM_PREFERRED` | Ưu tiên primary, có thể đọc replica khi primary không khả dụng |
| `ReadFrom.REPLICA` | Chỉ chọn replica cho đọc theo cơ chế client |
| `ReadFrom.REPLICA_PREFERRED` | Ưu tiên replica, fallback primary nếu không có replica khả dụng |
| `ReadFrom.ANY` | Có thể chọn primary hoặc replica |
| `ReadFrom.LOWEST_LATENCY` | Chọn theo số đo latency của cơ chế topology, không theo version dữ liệu |

Định nghĩa tham chiếu tại [Lettuce ReadFrom](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/ReadFrom.java).

### Những suy luận không được tự thêm vào tên cấu hình

- `REPLICA_PREFERRED` không có nghĩa “replica chỉ được dùng nếu trễ dưới 100 ms”.
- `UPSTREAM_PREFERRED` không đồng nghĩa chỉ đọc primary trong mọi tình huống.
- `LOWEST_LATENCY` không đồng nghĩa mới nhất; số đo độ trễ và mức dữ liệu đã áp dụng là hai đại lượng khác nhau.
- `REPLICA` không phải cơ chế phân quyền cấm gọi phương thức ghi trong ứng dụng.

Với Master/Replica API, các thao tác không phải đọc vẫn được dispatch theo đường primary tương ứng. Cần kiểm tra cách client phân loại command, đặc biệt với script hoặc command tùy biến. Xem [Lettuce High-Availability and Sharding](https://redis.github.io/lettuce/ha-sharding/).

Không cấu hình replica có thể ghi để làm đường tắt cho lỗi `READONLY`. Read-only replica bảo vệ khỏi ghi nhầm, nhưng không thay thế ACL và bảo mật network. Xem [Read-only replicas](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

## 4. Tách connection theo hợp đồng đọc

### 4.1. Vì sao không đổi policy theo từng request?

Cách dễ gây tranh chấp:

```java
sharedConnection.setReadFrom(ReadFrom.UPSTREAM);
String fresh = sharedConnection.sync().get(key);
sharedConnection.setReadFrom(ReadFrom.REPLICA_PREFERRED);
```

Một request khác có thể dùng connection ở giữa các bước. Việc connection có khả năng chia sẻ giữa nhiều thread không làm các lần thay đổi policy của nhiều request thành một phạm vi cô lập.

Nên tạo các connection logic riêng với chính sách được đặt lúc khởi tạo:

```text
primaryConnection  -> UPSTREAM, phục vụ ghi và đọc cần mới
replicaConnection  -> REPLICA_PREFERRED hoặc REPLICA, phục vụ đọc chịu cũ
```

Giữ policy ổn định trong quá trình dùng. Nếu cần thay đổi vận hành, thực hiện bằng cơ chế cấu hình có kiểm soát thay vì gắn với một request ngẫu nhiên.

### 4.2. Ví dụ Sentinel với hai connection

Dependency Maven:

```xml
<dependency>
    <groupId>io.lettuce</groupId>
    <artifactId>lettuce-core</artifactId>
    <version>7.9.0.RELEASE</version>
</dependency>
```

Ví dụ yêu cầu môi trường thử nghiệm đã có Sentinel và primary được giám sát với tên `mymaster`. Địa chỉ local và không xác thực chỉ phục vụ minh họa:

```java
import io.lettuce.core.ReadFrom;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.codec.StringCodec;
import io.lettuce.core.masterreplica.MasterReplica;
import io.lettuce.core.masterreplica.StatefulRedisMasterReplicaConnection;

import java.time.Duration;
import java.util.Map;

public final class ReplicaRoutingDemo {
    public static void main(String[] args) {
        RedisURI sentinel = RedisURI.Builder
            .sentinel("127.0.0.1", 26379, "mymaster")
            .withTimeout(Duration.ofSeconds(2))
            .build();

        RedisClient client = RedisClient.create();
        try (
            StatefulRedisMasterReplicaConnection<String, String> primary =
                MasterReplica.connect(client, StringCodec.UTF8, sentinel);
            StatefulRedisMasterReplicaConnection<String, String> replicas =
                MasterReplica.connect(client, StringCodec.UTF8, sentinel)
        ) {
            primary.setReadFrom(ReadFrom.UPSTREAM);
            replicas.setReadFrom(ReadFrom.REPLICA_PREFERRED);

            String key = "demo:{profile}:42";
            primary.sync().hset(key, Map.of(
                "version", "12",
                "payload", "name=Binh"
            ));

            Map<String, String> current = primary.sync().hgetall(key);
            Map<String, String> possiblyOlder = replicas.sync().hgetall(key);

            System.out.println("primary: " + current);
            System.out.println("replica policy: " + possiblyOlder);
        } finally {
            client.shutdown();
        }
    }
}
```

Hai kết quả có thể giống nhau khi replication đã bắt kịp. Bài học không yêu cầu phải thấy stale ở mọi lần chạy. Muốn quan sát khác biệt, cần môi trường mô phỏng trễ có kiểm soát.

Cách kết nối và khả năng theo dõi failover của MasterReplica được mô tả trong [Lettuce Connect](https://redis.io/docs/latest/develop/clients/lettuce/connect/) và [MasterReplica API](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/masterreplica/MasterReplica.java).

Trong hệ thống thật, cấu hình nhiều endpoint Sentinel, xác thực Redis/Sentinel, TLS và timeout theo môi trường. Sentinel và các node dữ liệu có thể có thông tin xác thực khác nhau; không mặc định một password luôn áp dụng cho cả hai.

### 4.3. Connection logic không luôn tương đương một socket

Một Master/Replica connection có thể quản lý nhiều connection tới các node. Hai connection logic để tách policy có thể tạo thêm socket và tài nguyên theo topology. Cần tính số instance Java, số node, giới hạn connection và thời gian khởi tạo.

Một nhóm connection đọc replica không tự bảo đảm phân bố đều trên mọi replica theo tỷ lệ mong muốn. Cần đo routing thực tế của client và workload.

## 5. Topology quyết định cách định tuyến và phục hồi

### 5.1. Standalone có replica khác Sentinel

Khi dùng MasterReplica với một endpoint standalone để khám phá topology, không nên suy rằng client đã có đầy đủ cơ chế phát hiện và theo dõi mọi thay đổi như Sentinel. Các chế độ topology có khả năng cập nhật khác nhau.

Sentinel-managed MasterReplica có cơ chế nhận thay đổi primary theo Sentinel. Thiết lập static hoặc khám phá standalone cần được đánh giá riêng khi node đổi vai trò. Xem [MasterReplica topology discovery](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/masterreplica/MasterReplica.java).

Nếu chỉ mở hai client vào hai IP cố định rồi đặt tên biến là primary/replica, sau failover tên biến có thể không còn phản ánh vai trò thật. Không dựa vào nhãn trong code để xác minh topology.

### 5.2. Redis Cluster dùng client và connection phù hợp

Với Cluster, dùng `RedisClusterClient` và connection cluster-aware. Chính sách đọc được đặt trên connection cluster tương ứng; cùng một nguyên tắc tách đường đọc có thể áp dụng:

```java
StatefulRedisClusterConnection<String, String> primaryReads =
    clusterClient.connect();
StatefulRedisClusterConnection<String, String> replicaReads =
    clusterClient.connect();

primaryReads.setReadFrom(ReadFrom.UPSTREAM);
replicaReads.setReadFrom(ReadFrom.REPLICA_PREFERRED);
```

Đoạn này là phần khởi tạo minh họa, cần được bao trong vòng đời tài nguyên đầy đủ. Phải đóng cả hai connection và client ở nơi sở hữu chúng.

Replica thuộc từng shard; đọc nhiều key còn phụ thuộc slot và cách client phân phối command. Không có một primary toàn cục duy nhất cho mọi key trong Cluster. `READONLY` cho phép connection tới Cluster replica đọc dữ liệu có thể cũ; client cluster-aware quản lý giao thức theo cách tương ứng. Xem [READONLY](https://redis.io/docs/latest/commands/readonly/) và [Lettuce HA/Sharding](https://redis.github.io/lettuce/ha-sharding/).

Địa chỉ node được topology công bố phải truy cập được từ JVM. Một endpoint bootstrap truy cập được không chứng minh mọi địa chỉ primary/replica sau khám phá đều hợp lệ qua NAT, DNS hoặc TLS.

## 6. Kiểm soát read-your-writes và dữ liệu đi lùi

### 6.1. Cách đơn giản: đường primary sau ghi

Sau khi ghi thành công, một phiên có thể đọc từ đường primary cho các thao tác liên quan. Cách này tránh đọc replica trễ trong hoạt động bình thường.

Tuy nhiên, “đọc primary trong 2 giây rồi quay lại replica” chỉ là một heuristic nếu không có bằng chứng replica đã bắt kịp. Một sự cố có thể làm lag vượt hai giây. Cần nêu đây là tối ưu xác suất chứ không phải bảo đảm cứng.

Có thể trả ngay trạng thái đã được chấp nhận trong response ghi để giao diện không phải lập tức đọc lại. Điều đó không thay thế kiểm tra cho các request sau hoặc cho thiết bị khác.

### 6.2. Mang minimumVersion theo ngữ cảnh

Nếu nguồn cấp version có thẩm quyền và không tái sử dụng version, sau ghi phiên bản 12, caller giữ một yêu cầu:

```text
đọc object profile-42 với version tối thiểu 12
```

Đường đọc thử replica. Nếu thấy version thấp hơn hoặc thiếu dữ liệu, fallback primary trong ngân sách. Nếu primary cũng không đáp ứng, báo không thể thực hiện hợp đồng, không im lặng trả version 10.

Minimum version thường có phạm vi theo đối tượng. Không so version của đơn hàng A với đơn hàng B. Nếu dữ liệu có thể reset/rebuild, cần thêm epoch hoặc namespace phiên bản để tránh so sánh hai lịch sử không tương thích.

### 6.3. Đọc payload và version cùng một trạng thái

Không nên đọc version từ primary rồi payload từ replica và ghép thành “payload version 12”. Hai lệnh trên hai node có thể nói về hai trạng thái khác nhau.

Ví dụ lưu một Hash nhỏ với `version` và `payload`, writer cập nhật các field liên quan cùng một HSET hoặc cơ chế nguyên tử phù hợp. Reader lấy một snapshot bằng một lệnh `HGETALL`. Chỉ dùng cách này với cấu trúc có kích thước đã được giới hạn; `HGETALL` có chi phí theo số field. Xem [HGETALL](https://redis.io/docs/latest/commands/hgetall/).

Cập nhật version cũng cần được kiểm soát. Hai writer không được tự đọc một version rồi cùng ghi phiên bản kế tiếp mà thiếu CAS, script, transaction hoặc cơ chế nguồn tương ứng.

## 7. Ví dụ đọc theo phiên bản tối thiểu

Đoạn Java dưới đây minh họa một service đã được cấp hai giao diện sync với policy cố định. Nó chỉ fallback khi replica thiếu hoặc thấp version; lỗi kết nối được truyền ra để tầng vận hành hoặc policy khác quyết định, thay vì bị che như cache miss.

```java
import io.lettuce.core.api.sync.RedisCommands;

import java.util.Map;

public final class VersionedProfileReader {
    private final RedisCommands<String, String> primary;
    private final RedisCommands<String, String> replicas;

    public record Snapshot(long version, String payload) {}

    public VersionedProfileReader(
            RedisCommands<String, String> primary,
            RedisCommands<String, String> replicas) {
        this.primary = primary;
        this.replicas = replicas;
    }

    public Snapshot readAtLeast(String key, long minimumVersion) {
        if (minimumVersion < 0) {
            throw new IllegalArgumentException("Negative minimum version");
        }

        Snapshot candidate = decode(replicas.hgetall(key));
        if (candidate != null && candidate.version() >= minimumVersion) {
            return candidate;
        }

        Snapshot current = decode(primary.hgetall(key));
        if (current == null || current.version() < minimumVersion) {
            throw new IllegalStateException("Required version unavailable");
        }
        return current;
    }

    private static Snapshot decode(Map<String, String> fields) {
        if (fields.isEmpty()) {
            return null;
        }
        String versionText = fields.get("version");
        String payload = fields.get("payload");
        if (versionText == null || payload == null) {
            throw new IllegalStateException("Invalid snapshot envelope");
        }
        long version = Long.parseLong(versionText);
        if (version < 0) {
            throw new IllegalStateException("Invalid snapshot version");
        }
        return new Snapshot(version, payload);
    }
}
```

Điều kiện để mẫu có ý nghĩa:

- Writer và reader dùng cùng hợp đồng version, payload và namespace.
- Version phản ánh trạng thái nghiệp vụ có thẩm quyền, không chỉ timestamp tùy ý.
- Những field cần nhất quán được cập nhật như cùng một trạng thái.
- Tầng gọi phân biệt “không đạt freshness” với một kết quả không tồn tại hợp lệ.
- Tổng deadline bao phủ cả lần thử replica lẫn fallback, không cho mỗi lần một ngân sách đầy đủ độc lập.

Ví dụ không bắt mọi exception và retry vô hạn. Nếu muốn fallback khi replica gặp một lỗi tạm thời, cần thêm phân loại lỗi, đo số lần và giới hạn tải primary. Không xem lỗi schema hoặc WRONGTYPE như tín hiệu dữ liệu cũ thông thường.

Mẫu bảo vệ ngưỡng version đã biết; nó không chứng minh không có version mới hơn đang tồn tại ở nguồn. Nếu caller chưa biết phiên bản tối thiểu, cần hợp đồng khác cho mức dữ liệu được phép trả.

## 8. Replica miss, TTL và cache nhiều tầng

### 8.1. Không thấy ở replica không đồng nghĩa không tồn tại

```text
Primary vừa tạo profile-43
Replica chưa nhận lần tạo
GET replica -> thiếu
Ứng dụng trả 404 và negative-cache 5 phút
```

Một khoảng lag ngắn có thể bị biến thành một lỗi hiển thị kéo dài. Với luồng cần độ chính xác, xác nhận miss ở primary hoặc nguồn chuẩn trước khi kết luận và lưu negative cache.

Ngược lại, nếu hợp đồng cho phép bỏ lỡ tạm thời, có thể chọn trả kết quả thiếu, nhưng phải ghi rõ đây là đánh đổi có chủ đích. Không để tầng truy cập dữ liệu tự quyết định thay nghiệp vụ.

### 8.2. TTL không phải thước đo độ mới

TTL nói về thời hạn tồn tại của key theo semantics Redis. Một giá trị còn TTL 60 giây không chứng minh nó chứa thay đổi mới nhất của primary hoặc database nguồn.

`updatedAt` trong payload cũng không tự đo replication lag. Một đối tượng không thay đổi trong nhiều ngày có timestamp cũ nhưng vẫn là dữ liệu hiện tại. Một heartbeat mới của replica cũng không chứng minh mọi request đang được route tới đúng node đã áp dụng version cần thiết.

### 8.3. L1 cache có thể khuếch đại dữ liệu cũ

Ứng dụng Java thường có cache cục bộ trong JVM. Nếu đọc một bản cũ từ replica rồi đặt vào L1 với TTL dài, độ cũ mà người dùng thấy có thể lớn hơn lag replication ban đầu.

Tình huống khác:

```text
JVM A bắt đầu đọc version 10 từ replica
Primary đã có version 11, thông báo invalidation được xử lý
Kết quả version 10 về muộn và lại được đưa vào L1
```

Cần cơ chế phù hợp như so version khi put cache, quản lý generation của invalidation hoặc đồng bộ lại từ nguồn chuẩn. Chỉ thêm Pub/Sub invalidation không tự khử mọi race hoặc mọi lần bỏ lỡ khi reconnect.

### 8.4. Đừng dùng dữ liệu cũ để ghi đè dữ liệu mới

Đọc object version 10 từ replica, sửa một field rồi ghi toàn bộ object vào primary có thể làm mất các thay đổi ở version 11. Cần CAS/version check hoặc thao tác cập nhật nghiệp vụ thích hợp tại nơi ghi.

Các quyết định như cấp quyền, chiếm khóa hoặc kiểm tra tồn kho không nên thực hiện theo quy trình `GET replica -> quyết định -> SET primary` nếu yêu cầu bất biến cần được bảo vệ nguyên tử.

## 9. WAIT giúp gì và không giúp gì?

Trên cùng một connection thực tới primary, có thể thực hiện một ghi rồi chờ replica xác nhận theo lệnh:

```text
SET demo:{freshness}:name Binh
WAIT 1 500
```

`WAIT 1 500` chờ theo semantics lệnh cho một replica xác nhận các ghi trước đó của connection, trong giới hạn 500 ms. Nó không hoàn tác SET nếu không đạt số xác nhận. Xem [WAIT](https://redis.io/docs/latest/commands/wait/).

Không suy ra từ kết quả đó rằng mọi GET replica sau này đều mới:

- Có thể có nhiều replica nhưng chỉ một replica đã xác nhận.
- Đường `ReadFrom` có thể chọn replica khác.
- Topology có thể đổi giữa ghi, WAIT và đọc.
- Một logical connection hoặc pool không tự chứng minh các bước dùng đúng connection vật lý theo yêu cầu lệnh.
- Failover và lưu bền vẫn có giới hạn riêng.

WAIT không biến replication Redis thành strong consistency cho mọi trường hợp. Nếu cần read-your-writes, đọc primary hoặc kiểm tra version vẫn phải được thiết kế đúng. Nếu cần một bảo đảm dữ liệu nghiêm ngặt hơn, phải đánh giá toàn bộ mô hình lưu trữ và lỗi cần hỗ trợ.

## 10. Đo lag và freshness mà không suy quá mức

### 10.1. Thông tin vận hành

Trên các endpoint dữ liệu phù hợp:

```text
INFO replication
ROLE
```

`INFO replication` hỗ trợ quan sát vai trò, link, tiến trình đồng bộ và replication offsets theo phiên bản. `ROLE` cho biết vai trò và thông tin replication tương ứng. Xem [INFO](https://redis.io/docs/latest/commands/info/) và [ROLE](https://redis.io/docs/latest/commands/role/).

Các chỉ số cần quan tâm gồm:

- Replica có kết nối với primary và đang sync hay không.
- Khoảng cách offset trong cùng lịch sử replication và shard.
- Thời điểm hoặc tuổi cập nhật theo cơ chế giám sát.
- Latency, lỗi và số request thực tế tới từng node.
- Số lần primary/replica đổi vai trò và thời gian client cập nhật topology.

Offset là vị trí trong luồng replication, không phải số mili giây. Không so offset giữa các lịch sử hoặc shard không tương thích rồi diễn giải thành độ cũ. Link đang up hoặc vừa có I/O không tự chứng minh dữ liệu của một key đã đạt minimumVersion.

### 10.2. Đo từ góc nhìn ứng dụng

Có thể tạo probe có version/timestamp trên namespace giám sát riêng và đo lúc các đường đọc nhìn thấy thay đổi. Cần tính sai số đồng hồ và không dùng probe như bằng chứng rằng mọi key luôn tươi trong cùng giới hạn.

Quan trọng hơn là đo kết quả thực tế:

| Chỉ số | Ý nghĩa |
|---|---|
| Số đọc thấp hơn minimumVersion | Replica chưa đạt mức cần biết |
| Tỷ lệ replica miss được primary xác nhận là tồn tại | False negative từ đường replica |
| Tỷ lệ fallback và latency fallback | Chi phí của hợp đồng freshness |
| Số không đạt freshness dù đã fallback | Sự cố, failover, thiếu dữ liệu hoặc sai hợp đồng version |
| Lượt đọc theo route thực tế | Có thật sự giảm tải primary không? |
| Tuổi dữ liệu người dùng quan sát | Tác động tổng hợp của replication và các tầng cache |

Không chỉ đo latency GET: một câu trả lời nhanh nhưng sai hợp đồng freshness vẫn là lỗi.

### 10.3. Kiểm soát fallback để không làm primary quá tải

Nếu mọi replica lag hoặc lỗi cùng lúc, toàn bộ traffic có thể dồn về primary. Cần dự phòng tải, giới hạn concurrency, circuit breaker hoặc chính sách giảm chất lượng dịch vụ cho những lượt đọc được phép.

Với request bắt buộc đạt minimumVersion, khi không có năng lực để bảo đảm, nên trả một kết quả lỗi có ý nghĩa theo hợp đồng thay vì âm thầm trả bản cũ. Với request chỉ để hiển thị thống kê gần đúng, có thể chọn một chính sách khác. Phân loại ở tầng nghiệp vụ giúp thực hiện sự khác biệt này.

## 11. Thử nghiệm trên môi trường riêng

### Thử nghiệm A: đọc ngay sau ghi

Ghi liên tiếp các version tăng dần và đọc bằng hai connection policy khác nhau. Ghi lại route, version đã ghi và version quan sát. Khi replication nhanh, hai đường có thể luôn giống trong một lần thử ngắn; đó chưa phải bằng chứng không có stale trong mọi điều kiện.

### Thử nghiệm B: replication trễ hoặc gián đoạn

Dùng công cụ mô phỏng network hoặc môi trường thử nghiệm có khả năng điều khiển link. Không thay đổi topology của hệ thống thật chỉ để tạo lag.

Kiểm tra: replica có còn trả dữ liệu theo cấu hình, ứng dụng có phát hiện thấp version, fallback có hoạt động và tổng deadline có được giữ không. Chính sách `replica-serve-stale-data` cần được hiểu theo trạng thái link/sync; nó không phải một SLA độ cũ theo từng key.

### Thử nghiệm C: miss giả và L1 cache

Tạo key mới trong lúc replica bị trễ. Kiểm tra ứng dụng không tạo negative cache dài hạn từ một miss chưa được xác nhận trong luồng cần chính xác. Thử phản hồi cũ về sau invalidation và quan sát cơ chế so version khi put L1.

### Thử nghiệm D: failover

Trong một cụm thử nghiệm được phép, chuyển primary và kiểm tra client cập nhật topology. Quan sát request đang bay, dữ liệu đã xác nhận trước sự cố và ngưỡng version mà reader yêu cầu.

Nếu primary mới không còn version đã biết, reader phải báo không đạt hợp đồng; việc “đọc primary” không được dùng để che sự thiếu hụt này.

### Thử nghiệm E: tải fallback

Mô phỏng mọi lượt đọc cần fallback và đo CPU/latency/queue của primary cùng JVM. Xác định chính sách khi primary không còn đủ năng lực, trước khi bật replica routing cho lượng traffic lớn.

## 12. Hồ sơ chính sách đọc cần hoàn thành

Với mỗi nhóm thao tác, ghi:

```text
Mục đích đọc:
Nguồn có thẩm quyền:
Mức dữ liệu cũ được phép:
ReadFrom và topology sử dụng:
Có yêu cầu read-your-writes hoặc monotonic reads không:
Cách tạo và truyền minimumVersion:
Cách xử lý replica miss, lỗi và version thấp:
Ngân sách fallback và giới hạn tải primary:
Chính sách L1/negative cache:
Chỉ số freshness, cảnh báo và thử lỗi đã thực hiện:
```

Tách connection tạo ra các đường routing rõ ràng. Tính đúng của lượt đọc đến từ hợp đồng dữ liệu, bằng chứng phiên bản, chính sách fallback và khả năng phục hồi khi topology thay đổi. Những phần đó cần được thiết kế cùng nhau trước khi coi replica là một tối ưu chỉ cần bật cấu hình.