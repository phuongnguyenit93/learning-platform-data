# Nâng cấp từng nút và kiểm tra hành vi máy khách

## Mục tiêu và phạm vi

Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, Redis được sử dụng như hệ thống dữ liệu khóa–giá trị với các cấu trúc String, Hash, Set, Sorted Set, Streams, TTL và cơ chế lưu bền RDB/AOF. Một bản nâng cấp Redis thành công phải giữ được khả năng phục vụ của hệ thống và chứng minh rằng **ứng dụng vẫn đọc, ghi, kết nối lại và xử lý lỗi đúng** khi topology thay đổi.

Sau bài này, người học có thể:

1. Phân biệt kế hoạch nâng cấp cho Redis Cluster, Redis có Sentinel và Redis standalone.
2. Tổ chức nâng cấp **từng nút**, ưu tiên replica, chỉ chuyển primary khi đã có replica sẵn sàng.
3. Đo thay đổi về phiên bản, replication, hash slot, dữ liệu, TTL và chất lượng dịch vụ.
4. Kiểm tra client Redis trong Java trước, trong và sau chuyển vai trò; nhận diện trường hợp lệnh có thể chạy hai lần.
5. Xác định điều kiện dừng, phương án phục hồi và bằng chứng để kết thúc đợt nâng cấp.

> **Phạm vi:** Các ví dụ dưới đây chủ yếu áp dụng cho **Redis Open Source tự quản trị**. Redis Cloud/Redis Software, dịch vụ Redis do nhà cung cấp quản lý và Redis chạy trong Kubernetes có quy trình nâng cấp riêng; phải tuân theo tài liệu của nền tảng đó. Tên máy, cổng và ngưỡng số liệu chỉ mang tính minh họa.

## 1. Vì sao phải nâng cấp tuần tự?

Nâng cấp Redis thường cần thay binary, khởi động lại tiến trình và đôi khi chuyển vai trò primary/replica. Khi một tiến trình dừng, kết nối TCP hiện tại mất hiệu lực; các yêu cầu đang chờ có thể bị timeout. Nếu dừng primary khi replica chưa đồng bộ, ứng dụng có nguy cơ gián đoạn ghi và mất những thay đổi chưa được nhân bản.

**Nâng cấp từng nút (rolling upgrade)** là nâng cấp và xác minh một nút trước khi chuyển sang nút tiếp theo. Cách làm này giảm phạm vi lỗi, tạo cơ hội dừng sớm khi phát hiện bất thường và tận dụng replica để duy trì dịch vụ. Nó **không tự bảo đảm zero downtime hay zero data loss**: kết quả phụ thuộc topology, tính tương thích giữa phiên bản, replication, client và loại thao tác.

Ví dụ Redis Cluster có ba shard, mỗi shard một primary và một replica:

```mermaid
flowchart LR
    APP["Ứng dụng Java<br/>Redis Cluster client"]
    APP --> A["P-A<br/>slots 0–5460"]
    APP --> B["P-B<br/>slots 5461–10922"]
    APP --> C["P-C<br/>slots 10923–16383"]
    A -->|replication| AR["R-A"]
    B -->|replication| BR["R-B"]
    C -->|replication| CR["R-C"]
```

Nếu R-A đã chạy phiên bản mới và bắt kịp P-A, có thể thực hiện chuyển vai trò có kiểm soát từ P-A sang R-A. Khi R-A trở thành primary, P-A trở thành replica và được nâng cấp sau. Lặp lại cho từng shard.

Ba kiểu triển khai cần phân biệt:

| Triển khai | Đường đi khi bảo trì | Điểm cần kiểm tra ở client |
| --- | --- | --- |
| **Redis Cluster** | Nâng cấp replica → `CLUSTER FAILOVER` trên replica để đổi primary → nâng cấp nút vừa hạ vai trò | Client hiểu hash slot, xử lý `MOVED`/`ASK`, refresh topology, reconnect tới primary mới |
| **Primary–replica với Sentinel** | Nâng cấp replica → chuyển primary theo runbook Sentinel/`FAILOVER` tương thích → nâng cấp primary cũ | Client dùng Sentinel để khám phá primary mới; kiểm tra quorum Sentinel và reconnect |
| **Một nút standalone** | Sao lưu → lên lịch dừng dịch vụ → thay phiên bản → khởi động và kiểm tra | Client có thể gián đoạn toàn bộ trong lúc restart; không có failover tự động |

Không sử dụng `CLUSTER FAILOVER` trên hệ thống chỉ có Sentinel. Ngược lại, không xem Sentinel như bộ định tuyến cho Redis Cluster.

## 2. Điều kiện bắt đầu trước khi chạm vào nút đầu tiên

### 2.1. Xác nhận đường nâng cấp và khả năng khôi phục

Trước khi mở cửa sổ bảo trì, phải trả lời rõ:

- **Nguồn và đích:** phiên bản Redis đang chạy ở mỗi nút; phiên bản mục tiêu; tài liệu về đường nâng cấp được hỗ trợ, thay đổi cấu hình, giao thức, command, ACL, TLS và module. Đường nâng cấp giữa các major version phải được kiểm tra riêng, kể cả khả năng các phiên bản cũ và mới cùng tồn tại tạm thời khi replication.
- **Ứng dụng:** phiên bản Lettuce/Jedis/Spring Data Redis; cách khám phá Redis Cluster/Sentinel; timeout, retry, topology refresh; có client đọc replica, Pub/Sub, Streams, Lua script hay Redis Functions hay không.
- **Năng lực chịu lỗi:** từng primary có replica đủ khỏe không, Sentinel có quorum không, các failure domain có độc lập không, CPU/RAM/disk/đường truyền có đủ dự phòng khi replica đồng bộ lại không.
- **Dữ liệu:** cấu hình persistence đang dùng, file RDB/AOF nằm ở đâu, đã tạo backup phù hợp và **thử phục hồi thành công ở môi trường cô lập** chưa; có kế hoạch xử lý khi nâng cấp xong không thể quay lại binary cũ hay không.
- **Khả năng dừng:** ai có quyền đưa ra quyết định dừng, metric nào là ngưỡng dừng, log và dashboard sẽ được lưu ở đâu.

Ví dụ, tài liệu Redis về nâng cấp lên Redis 8 nêu các đường đi hỗ trợ cụ thể từ Redis Open Source 7.x và Redis Stack 7.2/7.4. Không suy rộng quy tắc đó sang mọi cặp phiên bản. Ngoài ra, các tính năng như Redis Search có thể bị ảnh hưởng trong lúc cluster còn hỗn hợp phiên bản; cần kiểm chứng ở staging với dữ liệu và truy vấn thực tế.

### 2.2. Thu thập trạng thái gốc

Ví dụ lệnh trên shell có `redis-cli`. Thay tên host bằng địa chỉ thật của **đúng** nút và thêm `--tls`, `--user` hoặc cấu hình xác thực phù hợp. Không để mật khẩu trong lịch sử shell; có thể dùng `REDISCLI_AUTH` qua cơ chế quản lý secret của môi trường.

```bash
# Trên một nút bất kỳ của Redis Cluster
redis-cli -h redis-a.example -p 6379 INFO server
redis-cli -h redis-a.example -p 6379 INFO replication
redis-cli -h redis-a.example -p 6379 INFO persistence
redis-cli -h redis-a.example -p 6379 CLUSTER INFO
redis-cli -h redis-a.example -p 6379 CLUSTER NODES
redis-cli --cluster check redis-a.example:6379

# Trên từng nút: ghi nhận version và vị trí dữ liệu
redis-cli -h redis-a.example -p 6379 INFO server
redis-cli -h redis-a.example -p 6379 CONFIG GET dir dbfilename appendonly appenddirname
```

Tối thiểu phải ghi nhận các tín hiệu:

| Nhóm | Cần quan sát | Ý nghĩa |
| --- | --- | --- |
| Phiên bản | `redis_version`, binary và cấu hình lúc khởi động | Đối chiếu nút nào đã/ chưa nâng cấp |
| Cluster | `cluster_state:ok`, `cluster_slots_assigned:16384`, `cluster_slots_ok:16384`, số slot `fail`/`pfail` = 0, `CLUSTER NODES` | Mọi slot có primary phục vụ, không có node lỗi bất thường |
| Replication | `role`, `master_link_status:up` trên replica, `master_sync_in_progress:0`, replication offset và độ trễ | Replica sẵn sàng trước khi chuyển vai trò |
| Persistence | `rdb_last_bgsave_status`, `aof_last_write_status` (nếu dùng), dung lượng ổ đĩa | Không mang lỗi lưu bền vào bước kế tiếp |
| Dịch vụ | throughput, tỉ lệ lỗi, timeout, reconnect, p95/p99 latency, queue depth | Đo tác động lên ứng dụng thay vì chỉ nhìn Redis trả lời `PING` |
| Tài nguyên | RAM, fork/copy-on-write, CPU, disk I/O, network, rejected connections | Phát hiện tác động của snapshot và replica full sync |

Với Redis Cluster, kiểm tra kết quả `CLUSTER NODES` trên nhiều primary; một góc nhìn cục bộ có thể chưa cập nhật. Với Sentinel, lưu thêm `SENTINEL CKQUORUM` và địa chỉ primary do Sentinel công bố:

```bash
redis-cli -h sentinel-a.example -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -h sentinel-a.example -p 26379 SENTINEL get-master-addr-by-name mymaster
```

### 2.3. Sao lưu và diễn tập

Ở môi trường thật, tránh coi `SAVE` là tác vụ nền: `SAVE` chặn Redis trong thời gian tạo snapshot. Có thể dùng `BGSAVE` theo chính sách persistence, đợi `rdb_bgsave_in_progress:0` và `rdb_last_bgsave_status:ok` trước khi lưu bản sao RDB an toàn. Nếu sử dụng AOF, xác định chính xác cấu trúc AOF nhiều phần và thư mục cấu hình của phiên bản hiện tại; chụp snapshot filesystem nhất quán hoặc sử dụng quy trình backup được kiểm chứng.

```bash
redis-cli -h redis-a.example -p 6379 BGSAVE
redis-cli -h redis-a.example -p 6379 INFO persistence
```

Một bản sao file đơn lẻ từ một shard **không đại diện cho snapshot giao dịch nhất quán của toàn bộ Redis Cluster**. Nếu ứng dụng có cập nhật liên shard, quy trình backup/restore phải tính cả nhất quán nghiệp vụ. Đồng thời lưu riêng binary, file cấu hình, ACL, chứng chỉ và thông tin topology cần thiết. Không giả định file RDB/AOF do phiên bản mới ghi ra luôn đọc được bởi binary cũ.

## 3. Quy trình rolling upgrade cho Redis Cluster

Đặt cửa sổ nâng cấp, bật dashboard và một bộ kiểm tra client chạy liên tục. Chỉ thực hiện **một thay đổi topology hoặc một lần restart ở một thời điểm**, đợi đủ điều kiện “được đi tiếp” rồi mới chuyển bước. Nếu shard chỉ có một replica, khi replica đó dừng để nâng cấp, shard tạm thời không còn dự phòng cho lỗi primary; cân nhắc bổ sung replica hoặc dùng cửa sổ rủi ro được phê duyệt.

### Bước 1: Nâng cấp replica của shard đầu tiên

1. Chọn replica R-A, kiểm tra chính xác nó thuộc primary P-A nào, replication link đang khỏe và cluster không có thay đổi topology khác.
2. Dừng dịch vụ R-A theo cách triển khai (systemd/container/orchestrator). Cài binary hoặc image **đúng** phiên bản mục tiêu, giữ cấu hình phù hợp, data dir, quyền file và volume cần thiết.
3. Khởi động R-A; đợi nó kết nối lại, hoàn thành đồng bộ, không còn chạy initial/full sync.
4. Kiểm tra `redis_version` của R-A và xác nhận nó **vẫn là replica**. Đối chiếu log, `INFO replication` và `CLUSTER NODES`.
5. Chạy smoke test từ ứng dụng; nếu đạt, làm tương tự với các replica còn lại theo từng nút.

Các thao tác dừng/cài/khởi động phụ thuộc hạ tầng nên không thay bằng một lệnh shell dùng chung cho mọi hệ thống. Lệnh kiểm tra minh họa:

```bash
redis-cli -h redis-ra.example -p 6379 INFO server
redis-cli -h redis-ra.example -p 6379 INFO replication
redis-cli -h redis-ra.example -p 6379 CLUSTER NODES
redis-cli -h redis-a.example  -p 6379 CLUSTER REPLICAS <PRIMARY_A_NODE_ID>
```

Sau khi restart, trạng thái `master_link_status:up` là điều kiện cần nhưng chưa đủ; cần chắc chắn replica đã bắt kịp dữ liệu hoặc độ trễ nằm trong ngưỡng được chấp nhận. Nếu replica còn đang tải full snapshot hoặc báo lỗi I/O, **chưa chuyển primary**.

### Bước 2: Chuyển primary có kiểm soát

Khi replica R-A (đã nâng cấp) sẵn sàng, gửi lệnh **trên chính R-A**:

```bash
redis-cli -h redis-ra.example -p 6379 CLUSTER FAILOVER
```

Với `CLUSTER FAILOVER` thông thường, Redis phối hợp primary và replica, đợi replica xử lý đến replication offset cần thiết trước khi chuyển vai trò. Trong thời điểm chuyển, một số yêu cầu ghi có thể chờ, timeout hoặc bị ngắt kết nối. Phản hồi `OK` chỉ xác nhận **đã nhận yêu cầu thực hiện failover**, không chứng minh việc đổi vai trò đã hoàn tất.

Đợi kiểm chứng:

```bash
# Replica cũ R-A phải trở thành primary
redis-cli -h redis-ra.example -p 6379 INFO replication

# Primary cũ P-A phải trở thành replica
redis-cli -h redis-a.example -p 6379 INFO replication

redis-cli -h redis-ra.example -p 6379 CLUSTER INFO
redis-cli -h redis-ra.example -p 6379 CLUSTER NODES
redis-cli --cluster check redis-ra.example:6379
```

Chỉ coi bước này thành công khi role, slot ownership và tình trạng cluster đã ổn định, đồng thời client đã tìm đúng primary mới. **Không dùng `CLUSTER FAILOVER FORCE` hoặc `TAKEOVER` như đường nâng cấp thông thường**: các tùy chọn này bỏ qua một phần phối hợp an toàn và phục vụ trường hợp sự cố đặc biệt. Nếu failover timeout, dừng kế hoạch để tìm nguyên nhân, không lặp lệnh mù quáng.

### Bước 3: Nâng cấp primary cũ sau khi đã hạ vai trò

Lúc này P-A đã là replica. Nâng cấp và restart P-A như ở Bước 1; đợi nó đồng bộ lại với primary R-A và phiên bản hai nút cùng đạt mục tiêu. Thông thường không cần chuyển vai trò trở lại chỉ để giữ tên host cũ làm primary; nếu cần quay lại topology cũ, phải lập thêm một lần failover có kiểm chứng riêng.

### Bước 4: Lặp lại theo shard và xác minh cuối cùng

Thực hiện tương tự cho B, C. Sau **mỗi** restart/failover:

- Tất cả primary còn hoạt động, mọi slot có chủ và cluster báo `ok`.
- Không có replication sync kéo dài, mất kết nối dai dẳng hay log lỗi mới.
- Số nút đã nâng cấp tăng đúng kế hoạch; role của từng nút phù hợp topology hiện tại.
- Client đã tiếp tục ghi/đọc, latency và error rate trở về ngưỡng đã định.

Khi kết thúc, kiểm tra **tất cả** các nút chạy phiên bản mục tiêu, cả replica và primary; `redis-cli --cluster check` đạt; backup và thử khôi phục sau nâng cấp có lịch thực hiện rõ ràng.

## 4. Trường hợp Redis với Sentinel và standalone

Với **Sentinel**, quản lý replica trước như Redis Cluster nhưng kiểm tra thêm quorum. Ứng dụng phải hỏi Sentinel để biết primary hiện tại; kết nối cứng vào địa chỉ primary cũ sẽ hỏng sau khi đổi vai trò. Chuyển primary chủ động cần tuân theo runbook cho đúng phiên bản và quan hệ với Sentinel; Redis 6.2+ có lệnh `FAILOVER` để điều phối primary sang replica, còn Sentinel có cơ chế chọn primary khi xảy ra sự cố. Sau chuyển vai trò phải xác minh cả `INFO replication` và kết quả `SENTINEL get-master-addr-by-name` từ nhiều Sentinel, rồi mới restart nút đã hạ vai trò.

Với **standalone**, không có replica phục vụ thay và không có cluster để chuyển vai trò. Chuẩn bị backup, thử restore, lên lịch ngừng ghi hoặc chế độ bảo trì của ứng dụng; sau khi khởi động mới được phép nhận tải trở lại. Không gọi trường hợp này là zero-downtime rolling upgrade.

## 5. Kiểm tra client: tập trung vào kết quả nghiệp vụ

Một cụm Redis có thể trở về `cluster_state:ok` trong khi ứng dụng vẫn lỗi do cache topology cũ, retry sai hoặc connection pool không hồi phục. Vì vậy phải chạy **canary liên tục trước, trong và sau từng bước**, dùng đường mạng, TLS, ACL và cấu hình client giống ứng dụng thật.

### 5.1. Ma trận kiểm thử

| Tình huống | Hành vi mong đợi | Bằng chứng cần lưu |
| --- | --- | --- |
| Đọc/ghi String, Hash, Set, Sorted Set | Ghi thành công và đọc lại đúng dữ liệu trước/sau khi chuyển primary | Tỉ lệ thành công, sai khác giá trị, latency |
| `SET key value EX seconds`, `TTL`/`PTTL` | TTL vẫn có ý nghĩa, không bị mất nhầm hoặc biến thành khóa vĩnh viễn | TTL trước/sau, kiểm tra khóa đã hết hạn khi đến thời điểm |
| Cluster failover | Cluster-aware client refresh topology, theo `MOVED` sang primary mới, phục hồi kết nối | Số lần reconnect, `MOVED`, thời gian hồi phục, timeout |
| Thay đổi slot / resharding riêng nếu có | Client xử lý `ASK` theo đúng cơ chế migration | Số redirect và lỗi cuối cùng tại client |
| Ghi `INCR`, `LPUSH`, `XADD` khi TCP mất kết nối | Có chiến lược tránh thực thi trùng hoặc xử lý trùng ở nghiệp vụ | Request ID, số tác dụng thực tế sau retry |
| `MULTI/EXEC`, pipeline | Client xử lý trường hợp không biết server đã thực hiện đến đâu; không tự coi kết quả là rollback | Log giao dịch, kiểm chứng dữ liệu cuối |
| Streams + consumer group | Consumer reconnect; xử lý pending entries và ack theo thiết kế | `XPENDING`, tỉ lệ xử lý trùng/thiếu, consumer lag |
| Pub/Sub | Client subscribe lại; chấp nhận rằng message phát trong lúc mất kết nối có thể không nhận được | Subscription/reconnect event; lượng message mất trong test |
| Lua script / function | Nếu script cache trên node mới không có, client xử lý `NOSCRIPT` bằng load/retry đúng cách; kiểm tra function deployment | Error `NOSCRIPT`, thông tin script/function |
| Đọc từ replica | Chấp nhận đặc tính nhất quán cuối cùng; không kết luận lỗi chỉ vì có stale read trong ngưỡng cho phép | Replica lag, sai khác thời điểm đọc |

**Lưu ý về retry:** Khi client timeout hoặc socket đóng sau khi gửi lệnh, nó có thể **không biết** Redis đã áp dụng lệnh hay chưa. Gửi lại `INCR`/`XADD`/`LPUSH` có thể tạo thêm tác dụng. Nhiều client, gồm Lettuce với cấu hình mặc định, có cơ chế tự kết nối lại và phát lại lệnh đang chờ; ứng dụng phải phân biệt thao tác idempotent và không idempotent. Tốt nhất dùng mã yêu cầu duy nhất và cơ chế khử trùng lặp ở tầng nghiệp vụ hoặc script/transaction nguyên tử đã thiết kế kỹ.

`SET` lại cùng giá trị thường phù hợp smoke test, nhưng ghi đè một key dùng chung vẫn có thể làm mất cập nhật của tác nhân khác. Hãy dùng namespace riêng, ví dụ `upgrade:{smoke}:...`; cú pháp `{smoke}` là hash tag giúp các key liên quan được định tuyến tới cùng slot khi cần kiểm tra lệnh nhiều key.

### 5.2. Kiểm tra thủ công bằng redis-cli

`redis-cli -c` theo redirect của Redis Cluster. Chạy các thao tác này **trong lúc** từng nút restart/failover, không chỉ sau khi hoàn thành:

```bash
redis-cli -c -h redis-a.example -p 6379 \
  SET 'upgrade:{smoke}:string' 'ok' EX 120

redis-cli -c -h redis-b.example -p 6379 \
  GET 'upgrade:{smoke}:string'

redis-cli -c -h redis-c.example -p 6379 \
  TTL 'upgrade:{smoke}:string'

redis-cli -c -h redis-a.example -p 6379 \
  HSET 'upgrade:{smoke}:hash' field value
redis-cli -c -h redis-b.example -p 6379 \
  HGET 'upgrade:{smoke}:hash' field
```

Chọn các entry point khác nhau để xác nhận client biết tìm nơi sở hữu slot. `TTL` phải nằm trong khoảng hợp lý nếu key chưa hết hạn; giá trị `-1` báo key tồn tại nhưng không có expiry, `-2` báo key không tồn tại. Nếu canary dùng key có TTL 120 giây rồi để quá 120 giây, `-2` là hành vi bình thường chứ không phải mất dữ liệu.

Thử thêm kết nối giữ lâu, nhiều kết nối đồng thời và một thao tác đang chờ trong lúc failover. Xác nhận thời gian hồi phục, tỉ lệ timeout và khả năng đọc/ghi trở lại; `PING` thành công chưa đủ để kết luận.

### 5.3. Ví dụ Java với Lettuce Cluster

Đoạn mã minh họa client **có khả năng hiểu Redis Cluster** (Java 17+, Lettuce tương thích với dự án). Ứng dụng cần đưa các seed host, TLS, ACL và timeout qua cấu hình thực tế. Khai báo nhiều seed giúp tránh phụ thuộc vào một entry point; periodic topology refresh hỗ trợ nhận biết thay đổi sau failover.

```java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

import java.time.Duration;
import java.util.List;
import java.util.UUID;

public class RedisUpgradeSmokeTest {
    public static void main(String[] args) throws InterruptedException {
        List<RedisURI> seeds = List.of(
            RedisURI.create("redis://redis-a.example:6379"),
            RedisURI.create("redis://redis-b.example:6379"),
            RedisURI.create("redis://redis-c.example:6379")
        );

        RedisClusterClient client = RedisClusterClient.create(seeds);
        ClusterTopologyRefreshOptions refresh =
            ClusterTopologyRefreshOptions.builder()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .enableAllAdaptiveRefreshTriggers()
                .build();

        client.setOptions(
            ClusterClientOptions.builder()
                .autoReconnect(true)
                .topologyRefreshOptions(refresh)
                .build()
        );
        client.setDefaultTimeout(Duration.ofSeconds(3));

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis = connection.sync();

            for (int i = 0; i < 300; i++) {
                String key = "upgrade:{smoke}:probe";
                String expected = UUID.randomUUID().toString();
                long start = System.nanoTime();

                try {
                    redis.setex(key, 120, expected);
                    String actual = redis.get(key);
                    Long ttl = redis.ttl(key);
                    if (!expected.equals(actual) || ttl == null || ttl <= 0) {
                        throw new IllegalStateException(
                            "Sai dữ liệu hoặc TTL: actual=" + actual + ", ttl=" + ttl
                        );
                    }
                    long millis = (System.nanoTime() - start) / 1_000_000L;
                    System.out.printf("OK latency_ms=%d ttl=%d%n", millis, ttl);
                } catch (Exception error) {
                    System.err.println("ERROR " + error.getClass().getSimpleName()
                        + ": " + error.getMessage());
                    // Ghi metric và correlation ID trong ứng dụng thật.
                    // Không retry tùy tiện các lệnh có tác dụng không idempotent.
                }

                Thread.sleep(1000);
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Đây là một **canary đơn giản**, không phải bộ kiểm thử tải hay bằng chứng bảo toàn mọi lần ghi. Vòng lặp dùng cùng một key dành riêng cho canary, giữ client sống qua nhiều lần đổi role, ghi ra độ trễ/lỗi và không giấu exception. Mã mẫu cố ý không chứa mật khẩu. Với Lettuce 7, một số adaptive trigger đã được bật sẵn; vẫn cần đối chiếu API và cấu hình thực tế của phiên bản dự án đang dùng.

Ở hệ thống production, mở rộng thành hai luồng kiểm thử độc lập: một luồng ghi `requestId`/payload và một luồng đọc đối chiếu kết quả trên Redis, đồng thời ghi metric theo từng thao tác. Dùng workload phản ánh tỉ lệ GET/SET, Hash, Set, Sorted Set, Streams và TTL thực tế, gồm cả p99 và yêu cầu đang chờ lúc chuyển primary.

## 6. Kế hoạch quan sát và điểm dừng

Định nghĩa ngưỡng theo SLO trước khi nâng cấp. Các số dưới đây chỉ là **ví dụ kiểm tra**, phải thay bằng baseline của hệ thống:

| Thời điểm | Điều kiện đi tiếp | Điều kiện dừng và điều tra |
| --- | --- | --- |
| Trước thay đổi | Cluster `ok`, slot đầy đủ, replica bắt kịp, backup/restore đã thử, canary đạt baseline | Bất kỳ shard thiếu replica an toàn hoặc backup chưa xác minh |
| Sau restart replica | Version mới đúng, replica sync xong, client tiếp tục hoạt động bình thường | Full sync kéo dài, lỗi persistence, CPU/disk quá tải, timeout tăng liên tục |
| Sau `CLUSTER FAILOVER` | Vai trò đổi đúng, slot không mất, ứng dụng hồi phục trong giới hạn SLO | Role bất định, cluster fail, liên tục `MOVED`/timeout, số lỗi vượt ngưỡng |
| Sau mỗi shard | Lỗi giảm về baseline, p95/p99 ổn định, không có ghi trùng bất thường | Sai dữ liệu, TTL bất thường, Streams backlog không hồi phục |
| Kết thúc | Tất cả nút đạt version mục tiêu; kiểm tra dữ liệu, metric, log và client PASS | Nút còn phiên bản cũ chưa rõ nguyên nhân hoặc chưa có bằng chứng hồi phục |

Ví dụ nhóm vận hành có thể đặt ngưỡng dừng nếu canary báo lỗi kéo dài quá 30 giây, nếu `cluster_state` chuyển `fail` hoặc nếu p99 vượt quá 2 lần baseline trong nhiều cửa sổ quan sát liên tiếp. Những ngưỡng này **không phải bảo đảm chung** của Redis; thời gian chuyển vai trò và yêu cầu khả dụng phải đo ở môi trường thật.

Nên lưu một bảng theo dòng thời gian như sau:

| Thời điểm | Nút / hành động | Version, role trước → sau | Cluster / replica | p99, timeout, retry | Quyết định |
| --- | --- | --- | --- | --- | --- |
| T0 | Chụp baseline | P-A v1, R-A v1 | ok / sync | p99=4 ms, 0 timeout | Bắt đầu |
| T1 | Restart R-A | R-A v1 → v2 (replica) | ok / sync | p99=5 ms | Đi tiếp |
| T2 | Failover R-A | R-A replica → primary | ok / sync | timeout ngắn, hồi phục | Đi tiếp |
| T3 | Restart P-A | P-A v1 → v2 (replica) | ok / sync | p99=4 ms | Hoàn tất shard A |

Giá trị trong bảng là minh họa; bản ghi thật cần có timestamp, snapshot output `INFO`/`CLUSTER NODES`, log Redis và client để truy nguyên nếu xảy ra sự cố.

## 7. Sự cố thường gặp và phương án khôi phục

**1. Replica không đồng bộ lại sau restart.** Kiểm tra `INFO replication`, log replication handshake, credential/ACL, mạng giữa primary–replica, disk và cấu hình mới. Không failover vào replica đang `master_sync_in_progress:1` hoặc có lag chưa đánh giá.

**2. `CLUSTER FAILOVER` trả `OK` nhưng role không đổi.** `OK` không phải kết quả cuối; kiểm tra log của replica về timeout hoặc lỗi bầu chọn, xác minh replica được các primary biết đến và cluster có đủ primary để thông qua failover. Không thử `FORCE`/`TAKEOVER` để vượt qua bước xác minh.

**3. Cluster khỏe nhưng Java client vẫn lỗi.** Kiểm tra driver là cluster-aware hay standalone, seed addresses, DNS/TLS, kết nối tới địa chỉ các node Redis quảng bá trong topology, periodic/adaptive refresh, timeouts, queue size và cách phân loại lỗi. Client phải có đường mạng tới các node dữ liệu của cluster; chỉ kết nối được seed đầu tiên chưa đủ.

**4. Viết trùng sau reconnect.** Đối chiếu request ID và trạng thái dữ liệu, xem lại chính sách replay của driver và retry của ứng dụng. Một lỗi timeout không chứng minh lệnh chưa chạy. Có thể chuyển thao tác không idempotent sang giao thức khử trùng lặp hoặc xử lý kết quả theo nghiệp vụ.

**5. TTL, Stream hoặc Pub/Sub bất thường.** Kiểm tra expiry bằng `PTTL`, Stream pending list bằng `XPENDING` và quy trình ack/redelivery; client Pub/Sub phải subscribe lại và chấp nhận mất message trong lúc rớt kết nối. Không dùng Pub/Sub làm kênh sự kiện cần lưu bền và phát lại.

**6. Phiên bản mới gây lỗi nghiêm trọng.** Dừng trước khi nâng cấp nút tiếp theo, giữ cluster hiện tại ổn định, thu thập bằng chứng và theo kế hoạch phục hồi đã duyệt. Nếu cần chạy lại binary cũ, **đầu tiên** phải xác thực tương thích format RDB/AOF và module; không hạ phiên bản trực tiếp chỉ vì file binary cũ còn tồn tại. Trong nhiều trường hợp, phục hồi từ backup đã thử hoặc quay traffic về cụm cũ sẽ an toàn hơn.

Rollback không nhất thiết là thao tác đối xứng với upgrade. Đặc biệt, khi đã phát sinh dữ liệu mới trên phiên bản mới, restore backup cũ có thể làm mất các thay đổi sau thời điểm backup. Phải lượng hóa RPO/RTO và có phương án đối soát dữ liệu nghiệp vụ.

## 8. Bài thực hành: nâng cấp một shard trong cụm sáu nút

**Bối cảnh:** Redis Cluster P-A/R-A, P-B/R-B, P-C/R-C; ứng dụng Java chạy Lettuce; cache dùng String/Hash có TTL, có một Redis Stream với consumer group. Giả định tất cả nút chạy phiên bản nguồn tương thích với phiên bản mục tiêu và đã thử restore.

Yêu cầu thực hiện trong môi trường thử nghiệm:

1. Ghi baseline `INFO`, `CLUSTER NODES`, `redis-cli --cluster check` và đồ thị lỗi/latency của Java client.
2. Chạy canary `SET EX`/`GET`/`TTL` liên tục; mở một consumer Stream, đo số bản ghi pending và lag.
3. Nâng cấp **chỉ R-A**, đợi đồng bộ, chứng minh P-A vẫn là primary và R-A chạy bản mới.
4. Gửi `CLUSTER FAILOVER` trên R-A; ghi lại thời điểm bắt đầu, thời gian đổi role, mọi timeout và kết quả canary.
5. Nâng cấp P-A sau khi nó trở thành replica; kiểm tra lại dữ liệu và trạng thái đồng bộ.
6. Cố tình cho canary giữ kết nối cũ suốt quá trình; phân tích `MOVED`, reconnect, lỗi tạm thời và khả năng phát lại lệnh. Không tạo lỗi trên production.
7. So sánh p95/p99, tỉ lệ lỗi và Stream pending trước/sau; giải thích liệu đợt nâng cấp đủ điều kiện tiếp tục sang shard B hay phải dừng.

**Tiêu chí đạt:** cả hai nút shard A chạy bản mục tiêu; đúng role mong đợi; cluster đầy đủ 16.384 slot và `ok`; replica khỏe; canary hồi phục trong ngưỡng định trước; không thấy dữ liệu/TTL sai; consumer Stream xử lý pending đúng chính sách; có log cho từng lần đổi vai trò.

**Câu hỏi tự kiểm tra:**

- Vì sao phải nâng cấp và đợi replica đồng bộ trước khi chuyển primary?
- Vì sao `CLUSTER FAILOVER` trả `OK` chưa đủ để khẳng định thao tác hoàn tất?
- Nếu client timeout ngay sau `INCR`, có được retry vô điều kiện không? Vì sao?
- Vì sao kiểm tra `PING` và `cluster_state:ok` chưa đủ để duyệt một đợt nâng cấp?
- Việc chuyển vai trò và restart ảnh hưởng khác nhau thế nào tới String có TTL, Streams consumer group và Pub/Sub?

## Tài liệu tham khảo

- [Redis — Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/): nguyên lý cluster, manual failover và cách nâng cấp theo từng nút.
- [Redis — CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/): phối hợp failover, ý nghĩa của `OK`, lưu ý với `FORCE` và `TAKEOVER`.
- [Redis — Upgrade a Redis cluster to Redis 8](https://redis.io/docs/latest/operate/oss_and_stack/install/upgrade/cluster/): điều kiện nâng cấp và xác minh sau nâng cấp cho một đường đi phiên bản cụ thể.
- [Redis — High availability with Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): quorum, nhận diện primary và hành vi khi failover.
- [Redis — FAILOVER](https://redis.io/docs/latest/commands/failover/): lệnh failover có phối hợp cho triển khai không phải Redis Cluster, tùy phiên bản.
- [Redis — Lettuce production usage](https://redis.io/docs/latest/develop/clients/lettuce/produsage/): reconnect và cách phát lại lệnh khi mạng gián đoạn.
