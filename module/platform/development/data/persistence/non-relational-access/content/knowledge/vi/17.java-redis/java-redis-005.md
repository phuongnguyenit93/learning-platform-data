# Pipeline để giảm lượt truyền mạng và giới hạn về tính nguyên tử

Giả sử một API Java cần lấy tiến độ của 100 bài học từ Redis. Nếu code gửi `GET` cho khóa thứ nhất, **chờ phản hồi**, rồi mới gửi `GET` cho khóa thứ hai, thời gian chờ mạng có thể bị lặp tới 100 lần. **Redis pipelining** cho phép client gửi nhiều lệnh liên tiếp mà không cần đợi kết quả của từng lệnh trước khi gửi lệnh tiếp theo. Server vẫn xử lý các lệnh và trả về **mỗi lệnh một phản hồi**, còn client thu thập kết quả sau đó. Nhờ chồng lấp thời gian truyền nhận, pipeline thường cải thiện throughput và độ trễ của *cả lô*.

Nhưng một pipeline chứa `INCR score:u42` rồi `EXPIRE score:u42 3600` **không phải transaction**. Một client khác có thể có lệnh được xử lý xen giữa các lệnh của pipeline; một lệnh trong lô có thể thành công trong khi lệnh sau gặp lỗi; và mất kết nối có thể khiến Java không biết chắc server đã thực thi bao nhiêu lệnh.

Bài thuộc chương **Java và Redis** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, trong phạm vi ứng dụng Java truy cập các mô hình NoSQL: MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph). Ta sẽ phân biệt **pipelining để giảm thời gian chờ mạng**, **lệnh Redis đơn nguyên tử**, **`MULTI/EXEC` để nhóm thực thi** và **Lua/Redis Functions cho logic nguyên tử phía server**. Ví dụ chính dùng **Lettuce** và **Spring Data Redis**, kèm thiết kế batch, giới hạn bộ nhớ, Redis Cluster, xử lý lỗi và bài tập.

## 1. Pipelining là gì trong giao thức client–server?

Redis nhận lệnh theo giao thức request–response. Theo cách gọi **tuần tự**, client chỉ gửi lệnh tiếp theo khi đã có phản hồi của lệnh trước. Với pipelining, client gửi nhiều lệnh mà không chờ phản hồi từng lệnh; Redis tiếp nhận, xử lý và trả các phản hồi tương ứng.

```mermaid
sequenceDiagram
    participant J as Java client
    participant R as Redis server
    Note over J,R: Gọi tuần tự
    J->>R: GET progress:u42:l01
    R-->>J: COMPLETED
    J->>R: GET progress:u42:l02
    R-->>J: IN_PROGRESS
    J->>R: GET progress:u42:l03
    R-->>J: COMPLETED
    Note over J,R: Pipeline
    J->>R: GET progress:u42:l01
    J->>R: GET progress:u42:l02
    J->>R: GET progress:u42:l03
    R-->>J: COMPLETED
    R-->>J: IN_PROGRESS
    R-->>J: COMPLETED
```

Trong pipeline, ba phản hồi vẫn tồn tại và ứng dụng phải **gắn chúng với ba command đã gửi**. Pipeline không biến ba lần `GET` thành một kết quả duy nhất và không tự đảm bảo chúng đều quan sát cùng một snapshot của dữ liệu.

### 1.1. Giảm lượt chờ RTT, không nhất thiết giảm byte truyền

Giả sử đường truyền Java ↔ Redis có round-trip time (RTT) trung bình `8 ms`; 100 lệnh rất nhỏ và Redis xử lý mỗi lệnh nhanh:

- **Gửi tuần tự rồi đợi:** chỉ riêng phần mạng có thể gần `100 × 8 ms = 800 ms`, cộng thời gian thực thi và serialization.
- **Pipeline 100 lệnh:** client có thể gửi cả lô trước khi bắt đầu đợi, nên không phải chịu 100 lượt chờ RTT **nối tiếp**; tổng thời gian vẫn gồm RTT, truyền toàn bộ dữ liệu, xử lý 100 command, queue và response.
- **Không có cam kết “pipeline 100 lệnh chỉ mất 8 ms”**. Server vẫn phải thực thi chúng; lô lớn gây chi phí buffer, network và scheduler.

Pipelining tối ưu **mẫu trao đổi request–response**, không đảm bảo đóng đúng một TCP packet, giảm kích thước dữ liệu hay làm thuật toán Redis nhanh hơn. Cần đo cả latency của lô, latency từng request và throughput thực.

### 1.2. Vì sao pipeline không phải tính năng riêng của Redis Cluster?

Redis standalone cũng hỗ trợ pipeline. Chỉ cần một kết nối client và các thao tác không chờ phản hồi từng lệnh trước khi gửi lệnh tiếp theo. Redis Cluster làm việc định tuyến phức tạp hơn vì khóa thuộc các hash slot/primary khác nhau, nhưng không tạo ra ý nghĩa pipelining hoàn toàn khác ở tầng nguyên tắc.

## 2. Pipelining, batching, MGET và transaction khác nhau thế nào?

| Cơ chế | Mục tiêu chính | Bản chất ở phía Redis | Bảo đảm nguyên tử cho cả nhóm? |
| --- | --- | --- | --- |
| Gọi tuần tự `GET`, `GET` | Đơn giản, dùng ngay kết quả từng lệnh | Nhiều command tách nhau và nhiều lượt chờ | Không |
| **Pipelining** `GET`, `GET` | Chồng lấp các lượt truyền nhận, giảm chờ RTT | Nhiều command độc lập, nhiều reply | **Không** |
| `MGET key1 key2` | Lấy nhiều giá trị bằng **một** command | Một command nhiều key được hỗ trợ | Một command được xử lý như một thao tác đơn trên server/slot liên quan |
| `MSET key1 val1 key2 val2` | Gán nhiều key trong **một** command | Một command, với giới hạn key/slot | Có ngữ nghĩa nguyên tử của `MSET` trong phạm vi hỗ trợ |
| `MULTI ... EXEC` | Nhóm command để thực thi liên tục, có thể dùng với `WATCH` | Các command được queue rồi xử lý lúc `EXEC` | **Có tính nguyên tử khi thực thi nhóm theo ngữ nghĩa Redis**, nhưng **không có rollback toàn bộ** khi runtime error |
| Lua script / Redis Function | Thực hiện logic điều kiện phía server | Một lần gọi script/function | Thực thi nguyên tử đối với lệnh khác trong phạm vi Redis tương ứng; lỗi sau side effect không tự rollback |

**Batch** là từ mô tả “một nhóm việc” trong ứng dụng, không tự xác định một bảo đảm database. Batch bằng pipeline khác hẳn batch bằng một command `MGET`; pipeline của lệnh `SET` và `EXPIRE` cũng khác lệnh đơn `SET key value EX 600`.

### 2.1. Ưu tiên lệnh đơn khi thật sự diễn đạt đúng ý định

Nếu cần lấy 20 khóa ở **cùng Redis instance**, `MGET` có thể đơn giản và hiệu quả hơn 20 `GET` pipelined:

```redis
MGET progress:u42:l01 progress:u42:l02 progress:u42:l03
```

Nhưng `MGET` trả một mảng có thể chứa giá trị nil cho key không tồn tại; phải giữ mapping giữa key và vị trí. Trong **Redis Cluster**, các multi-key command nói chung cần key thuộc **cùng hash slot**, tùy lệnh và khả năng routing của client. Nhiều `GET` pipelined có thể được cluster client định tuyến đến nhiều primary, nhưng **không bảo đảm thực thi nguyên tử liên slot**.

Nếu cần thiết lập giá trị và TTL cùng lúc, thay:

```redis
SET cache:profile:u42 "payload"
EXPIRE cache:profile:u42 600
```

bằng lệnh đơn:

```redis
SET cache:profile:u42 "payload" EX 600
```

Lệnh `SET ... EX` giữ giá trị và thời hạn hiệu lực trong **cùng một thao tác**; hai lệnh tách riêng trong pipeline có thể làm key được ghi mà không được đặt TTL nếu lệnh thứ hai lỗi.

## 3. Bản chất thực thi: Redis vẫn xử lý từng lệnh

Pipeline có thể gửi ba command:

```redis
INCR counter:views
GET counter:views
EXPIRE counter:views 3600
```

Nhưng Redis không tự biến ba lệnh này thành transaction. Hãy xem kịch bản hai kết nối cùng thao tác:

```text
Kết nối A (pipeline):    INCR counter:views
Kết nối B:                                GET counter:views
Kết nối A (pipeline):    EXPIRE counter:views 3600

Thứ tự server có thể quan sát:
A: INCR -> B: GET -> A: EXPIRE
```

Khi cùng một kết nối gửi các lệnh theo thứ tự, Redis xử lý chúng theo trật tự của luồng lệnh trên kết nối đó; **lệnh từ kết nối khác vẫn có thể xen vào** giữa các command. Để có tính nguyên tử cho logic nhiều bước, cần chọn một lệnh đơn, `MULTI/EXEC` hoặc Lua/Function có các điều kiện phù hợp.

**Quan trọng:** Redis thường thực thi lệnh theo mô hình đơn luồng đối với phần xử lý command chính, nhưng điều đó **không biến nhiều command độc lập thành một lệnh nguyên tử**. Không suy từ “Redis single-threaded” rằng pipeline có isolation như một transaction.

### 3.1. Có được dùng kết quả lệnh trước để xây lệnh sau trong cùng pipeline?

Nếu logic cần **đọc → quyết định → ghi**, pipeline thuần túy không giải quyết được toàn bộ công việc trong một vòng:

```text
GET balance:u42          -> cần xem số dư trước
if balance >= 40
   SET balance:u42 ...    -> phụ thuộc phản hồi GET
```

Bạn không thể vừa không chờ `GET` vừa tính toán ở Java từ giá trị chưa có. Nếu tách thành hai round trip, một client khác có thể sửa số dư giữa các bước. Đối với điều kiện phải đúng khi ghi, dùng một lệnh có điều kiện phù hợp, `WATCH/MULTI/EXEC` hoặc Lua/Function ở server; không dựa vào pipelining để sửa race condition.

## 4. Quyết định khi nào pipelining đáng dùng

Pipeline thường hữu ích khi:

- Java đọc hàng chục/hàng trăm cache key độc lập và đã biết danh sách khóa.
- Cần ghi nhiều key cache **không phụ thuộc kết quả trước đó**.
- Cần gửi một nhóm lệnh Redis mà chờ từng reply nối tiếp gây RTT đáng kể.
- Cần giảm overhead request–response khi lệnh Redis rất nhanh nhưng mạng có độ trễ.

Pipeline ít hữu ích hoặc dễ gây hại khi:

- Chỉ có một vài lệnh và RTT rất thấp; độ phức tạp có thể không đáng.
- Một command chuyên dụng như `MGET`, `MSET`, `HMGET` hoặc `SET EX` diễn đạt bài toán tốt hơn.
- Logic nhiều bước phải **nguyên tử**, cần conditional update/CAS hoặc snapshot nhất quán.
- Batch quá lớn, server/client không có đủ buffer, hoặc người dùng chờ request latency rất thấp.
- Command thuộc các phụ thuộc khác nhau như MongoDB + Redis + Cassandra + Neo4j: **không có pipeline Redis xuyên database**.
- Ghi thuộc nhiều key/slot Redis Cluster và nghiệp vụ đang cần một transaction xuyên key; pipeline không tạo ra điều đó.

## 5. Java Lettuce: gửi nhiều lệnh async rồi mới chờ

**Lettuce** hỗ trợ API đồng bộ (`RedisCommands`), bất đồng bộ (`RedisAsyncCommands`) và reactive. Với sync API, pattern `get()` rồi chờ từng kết quả thường là các vòng request–response nối tiếp. Với async API, bạn có thể **phát nhiều lệnh trước khi đợi các `RedisFuture`**; điều này tạo hiệu quả pipelining tự nhiên trên kết nối.

Ví dụ một request đọc tiến độ ba bài học ở Redis **standalone primary**:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class ProgressCacheReader {
    public static Map<String, String> readBatch(
            RedisClient client,
            List<String> keys) throws Exception {

        // client được quản lý dài hạn bởi ứng dụng;
        // connection trong ví dụ dùng một tác vụ rồi đóng.
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisAsyncCommands<String, String> async =
                connection.async();

            Map<String, RedisFuture<String>> pending =
                new LinkedHashMap<>();

            // Không chờ response trong vòng gửi lệnh.
            for (String key : keys) {
                pending.put(key, async.get(key));
            }

            // Chỉ sau khi tất cả command đã được gửi mới đọc kết quả.
            Map<String, String> values = new LinkedHashMap<>();
            for (var entry : pending.entrySet()) {
                String value =
                    entry.getValue().get(500, TimeUnit.MILLISECONDS);
                values.put(entry.getKey(), value);
            }

            return values;
        }
    }
}
```

Đoạn mã minh họa **trình tự gửi–nhận**, không phải adapter production hoàn chỉnh:

- Các `RedisFuture` cho phép gửi lệnh tiếp theo **trước khi đợi** kết quả của lệnh trước.
- `LinkedHashMap` giữ thứ tự các khóa; Redis trả nil cho key không tồn tại, Lettuce thường biểu diễn là `null` tương ứng. Không được gán cache miss thành lỗi Redis.
- Các lời gọi `get(500, ...)` trong vòng chờ **không tạo ra deadline tổng 500 ms**: một số lượt có thể đợi riêng tối đa 500 ms. Production cần overall deadline tính từ đầu batch và hủy/thả resource theo chính sách.
- Ví dụ dùng map nên nếu danh sách khóa có giá trị trùng, sẽ chỉ giữ **một entry** cho mỗi key. Nếu nghiệp vụ cần giữ mọi vị trí/những khóa lặp, hãy dùng `List` vị trí thay vì map hoặc khử trùng trước.
- Kết nối được tạo và đóng theo tác vụ chỉ để ví dụ dễ đọc. Hệ thống thật nên dùng `RedisClient` và connection/pool có vòng đời phù hợp, không mở TCP/TLS handshake mới cho mỗi batch.
- Với batch rất lớn, cần giới hạn số lệnh in-flight và giải phóng references đến futures sau khi xử lý; không gom hàng triệu futures vào RAM.

### 5.1. Sai lầm: dùng async API nhưng đợi ngay trong vòng lặp

```java
// Không đạt mục tiêu pipelining:
for (String key : keys) {
    String value = async.get(key).get(500, TimeUnit.MILLISECONDS);
    consume(key, value);
}
```

Vì lệnh `GET` tiếp theo chỉ được gửi **sau khi** lệnh trước đã trả, đây vẫn là pattern tuần tự dù kiểu API mang chữ `async`. Để pipeline, hãy gửi trước rồi chờ kết quả sau, hoặc xử lý completion theo cách bảo toàn thứ tự/mapping.

### 5.2. Trình tự nhận kết quả và lỗi

Futures giúp gắn kết quả với từng command đã gửi. Tuy nhiên:

- Nếu `future1` thất bại, **không suy** rằng `future2` và `future3` cũng chưa được thực thi.
- Nếu một future timeout ở client, Redis vẫn có thể đã chạy lệnh và trả reply muộn.
- Nếu một lỗi kết nối xảy ra giữa batch, một phần command có thể đã tới server, một phần còn ở client queue.
- Không giữ connection bị lỗi trong một trạng thái queue không xác định rồi phát lại các thao tác tăng/đẩy queue nếu không có chính sách idempotency.

Với cache GET, có thể trả fallback hoặc đọc nguồn chuẩn theo hạn mức riêng. Với `INCR`, `LPUSH` hoặc `XADD`, cùng chiến lược retry có thể tạo dữ liệu trùng.

## 6. Lettuce: điều khiển flush thủ công khi thực sự cần

Lettuce có khả năng tự flush command theo cấu hình connection. Trong một số workload, bạn có thể **tạm ngừng auto flush** rồi gửi một nhóm command và flush cùng lúc. Mục tiêu là giảm overhead gửi/flush; nó **không tạo transaction**.

Ví dụ đọc các key trong **một connection riêng, không chia sẻ với luồng khác**:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public static List<String> readWithManualFlush(
        RedisClient client, List<String> keys) throws Exception {

    try (StatefulRedisConnection<String, String> connection =
             client.connect()) {

        // Connection riêng biệt: đổi autoFlush là trạng thái connection-wide.
        connection.setAutoFlushCommands(false);
        try {
            RedisAsyncCommands<String, String> async =
                connection.async();

            List<RedisFuture<String>> results = new ArrayList<>();
            for (String key : keys) {
                results.add(async.get(key));
            }

            // Phải flush trước khi chờ futures!
            connection.flushCommands();

            List<String> values = new ArrayList<>();
            for (RedisFuture<String> future : results) {
                values.add(future.get(500, TimeUnit.MILLISECONDS));
            }
            return values;
        } finally {
            connection.setAutoFlushCommands(true);
        }
    }
}
```

**Các cảnh báo cần nhớ:**

1. `setAutoFlushCommands(false)` tác động **toàn connection**. **Không thực hiện** trên một connection dùng chung cho các luồng/request đồng thời, vì command của người khác có thể bị giữ trong buffer hoặc bị flush ngoài mong đợi.
2. Phải gọi `flushCommands()` sau khi gửi command; nếu quên flush rồi chờ future, request có thể timeout vì command chưa được đưa ra socket.
3. Code minh họa có timeout riêng từng future; cần bổ sung deadline tổng, giới hạn batch, xử lý cancellation, metric và lifecycle connection cho production.
4. Với command bị lỗi hoặc mất kết nối trước khi flush, không được mặc định mọi command “chắc chắn chưa đến server”. Có thể flush một phần hoặc nhận phản hồi không đầy đủ; hãy coi ghi không idempotent là có **kết quả chưa rõ**.
5. Trong Redis Cluster, manual flush trên cluster connection có những giới hạn/hành vi tùy API Lettuce và cách routing; **không copy nguyên cơ chế này sang cluster** nếu chưa kiểm tra phiên bản driver và topology.
6. Với workload nhỏ và auto-flush mặc định, Lettuce async đã có hiệu quả pipeline; manual flush không phải tối ưu bắt buộc và đôi khi làm tăng latency vì giữ command lâu hơn.

## 7. Spring Data Redis: `executePipelined` và serialization

Khi ứng dụng dùng Spring Data Redis, `RedisTemplate` / `StringRedisTemplate` cung cấp `executePipelined` để thực thi nhiều Redis command theo pipeline trên connection được template quản lý.

Ví dụ dùng `StringRedisTemplate` đọc ba giá trị cache:

```java
import org.springframework.data.redis.connection.RedisConnection;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class DashboardCacheReader {
    private final StringRedisTemplate redisTemplate;

    public DashboardCacheReader(StringRedisTemplate redisTemplate) {
        this.redisTemplate = redisTemplate;
    }

    public List<Object> readProgress() {
        return redisTemplate.executePipelined(
            (RedisCallback<Object>) (RedisConnection connection) -> {
                byte[] one = "progress:u42:l01".getBytes(StandardCharsets.UTF_8);
                byte[] two = "progress:u42:l02".getBytes(StandardCharsets.UTF_8);
                byte[] three = "progress:u42:l03".getBytes(StandardCharsets.UTF_8);

                connection.stringCommands().get(one);
                connection.stringCommands().get(two);
                connection.stringCommands().get(three);

                // Callback pipelined phải trả null theo hợp đồng API.
                return null;
            }
        );
    }
}
```

Ở đây, `executePipelined` trả danh sách kết quả theo thứ tự lệnh đã phát theo **cách template xử lý pipeline**. Với `StringRedisTemplate` có serializers chuỗi mặc định, các phản hồi GET có thể được chuyển về `String` (hoặc `null` cho key vắng). Vì vậy:

- Phải biết **serializer** đang dùng cho key và value. Nếu service trước đó lưu JSON/binary bằng serializer khác, đọc qua `StringRedisTemplate` có thể trả dữ liệu khó hiểu hoặc không khớp key.
- **Không ép mọi phần tử về String khi pipeline chứa các loại lệnh khác nhau**. Ví dụ `SET` có thể trả Boolean/trạng thái; `INCR` trả số; `GET` trả chuỗi.
- Đừng gán `results.get(0)` cho một khóa khác vì thứ tự danh sách dựa trên **thứ tự command được gửi**, không dựa trên key sort.
- Bắt exception và giới hạn batch ở ngoài. Một lô chứa nhiều lệnh khác loại không có nghĩa tất cả phải thành công hoặc thất bại cùng nhau.
- Đối với Spring Data phiên bản khác nhau, API RedisConnection và cách materialize reply có thay đổi; xác nhận với phiên bản chạy thật, không trộn ví dụ `Lettuce RedisFuture` vào callback của `RedisTemplate`.

### 7.1. Vì sao method return của callback là `null`?

Với `executePipelined(RedisCallback<?>)`, kết quả trả từ **callback** không phải nơi lấy các reply đang pipeline. Template thu các reply từ connection sau khi flush/đóng pipeline và trả qua `List<Object>`; vì vậy callback phải trả `null` theo hợp đồng. Nếu code gọi `connection.get` rồi cố dùng giá trị ngay bên trong callback, nó có thể không có kết quả thực và không đạt mục đích pipeline.

### 7.2. Một lệnh nhiều key hay executePipelined?

Nếu cần đọc 100 key trong **cùng một Redis node**, dùng `multiGet`/`MGET` (nếu API, serializer, cluster slot và requirement phù hợp) có thể đơn giản hơn. `executePipelined` hữu ích khi các command độc lập **không thể biểu đạt bằng một lệnh nhiều key**, hoặc có những nhóm lệnh khác nhau nhưng không cần nguyên tử. Chọn theo workload và tính đúng đắn chứ không dựa trên tên API.

## 8. Đo khác biệt: throughput, latency, memory và network

Không nên ghi vào tài liệu “pipeline nhanh hơn 10 lần” mà không có benchmark cho điều kiện cụ thể.

| Chỉ số | Chờ từng lệnh | Pipeline vừa phải | Pipeline quá lớn |
| --- | --- | --- | --- |
| Số lượt chờ RTT nối tiếp | Nhiều | Ít hơn | Ít hơn nhưng không vô hạn |
| Số lệnh Redis phải thực thi | Không đổi | Không đổi | Không đổi |
| Tổng byte request/response | Gần như không đổi theo semantics | Gần như không đổi | Gần như không đổi |
| Bộ nhớ cho command/reply/future | Thường thấp | Tăng theo kích thước lô | Có thể rất lớn |
| Độ trễ của lệnh đầu tiên | Có phản hồi sớm | Có thể phải đợi ứng dụng xử lý batch | Có thể tăng do buffering hoặc head-of-line |
| Tác động khi đứt kết nối | Một vài command đang bay | Nhiều outcome cần phân loại | Khó đối soát, rủi ro replay/căng tài nguyên lớn |
| Khả năng gây fairness issue | Tùy tải | Tùy batch | Lô lớn có thể gây bất lợi cho request khác |

**Độ trễ của batch** là lúc toàn bộ kết quả đã có; **latency của từng command** là thời gian từ khi gửi command đến khi reply của nó tới. Một pipeline có thể tăng throughput trong khi kéo dài tail latency của một nhóm request nếu batch quá lớn hoặc kết nối bị chia sẻ không kiểm soát.

### 8.1. Ước lượng RTT bằng ví dụ

Giả sử có 200 `GET`, RTT giữa ứng dụng và Redis khoảng 4 ms và thời gian xử lý một GET rất nhỏ so với RTT.

```text
Gọi đồng bộ từng lệnh:
  network waiting ~ 200 * 4 ms = 800 ms
  + xử lý Redis, serialization, queue

Pipelining:
  network waiting không còn bị nối tiếp 200 lần
  + thời gian thực thi toàn bộ 200 GET
  + thời gian chuyển bytes request/reply, xử lý client, queue
```

Đây là **mô hình trực giác**, không phải kết quả benchmark. Nếu Redis cùng host với Java, RTT rất thấp và lệnh xử lý nặng, lợi ích pipeline có thể ít hơn dự kiến. Nếu mạng xuyên vùng địa lý, RTT lớn hơn, lợi ích của pipeline cho nhóm lệnh độc lập có thể đáng kể hơn — đổi lại cần xử lý timeout/failover kỹ hơn.

## 9. Giới hạn batch và backpressure: không đẩy vô hạn command

Một sai lầm phổ biến là quét hàng triệu khóa rồi gửi toàn bộ `GET` async trước khi chờ. Client có thể tạo hàng triệu `RedisFuture`; command buffer, output queue và server response buffer tăng mạnh. Cấu hình `maxmemory` của Redis không đồng nghĩa các bộ đệm network/response không có rủi ro tăng memory.

**Điểm bắt đầu thực nghiệm:** thử batch khoảng **50–500 command** cho workload nhỏ, đo `p95/p99` và memory, rồi điều chỉnh. Đây không phải giới hạn của Redis và **không phải con số chuẩn** cho mọi hệ. Các command có kích thước lớn (JSON hàng trăm KB, `HGETALL` hash khổng lồ, `LRANGE` dài) cần batch nhỏ hơn nhiều.

```mermaid
flowchart TD
    A["Danh sách các key cần xử lý"] --> B["Chia batch hữu hạn"]
    B --> C{"Còn ngân sách in-flight và deadline?"}
    C -->|Không| D["Chờ có giới hạn / từ chối sớm"]
    C -->|Có| E["Gửi command async của batch"]
    E --> F["Flush nếu sử dụng manual flush"]
    F --> G["Thu từng response và kết quả lỗi"]
    G --> H["Giải phóng futures/buffer, ghi metric"]
    H --> I{"Còn batch?"}
    I -->|Có| B
    I -->|Không| J["Trả kết quả hoặc trạng thái hoàn tất"]
```

Các điều kiện quan trọng:

1. **Max in-flight commands** trên một connection/instance; không chỉ giới hạn số TCP connection.
2. **Batch size theo bytes và số command**, vì một `GET` trả 10 byte khác `HGETALL` trả 1 MB.
3. **Queue hữu hạn:** nếu producer nhanh hơn Redis, đừng giữ việc trong RAM vô hạn.
4. **Deadline toàn request**, bao gồm chờ permit, dispatch, flush, retry và đọc reply.
5. **Cancel/close có chủ đích:** hủy future phía Java không đảm bảo Redis đã dừng xử lý command.
6. **Resource lifecycle:** client dùng lâu dài, connection có quản lý, tránh thao tác `setAutoFlushCommands(false)` trên connection chia sẻ.
7. **Tách workload:** cache GET thiết yếu không nên tranh mọi slot với batch backfill hoặc report.

### 9.1. Không coi connection pool là concurrency limiter đủ dùng

Lettuce có thể multiplex nhiều command trên cùng connection. Vì thế pool 10 connection vẫn có thể có rất nhiều request in-flight. Một semaphore/bulkhead ở tầng adapter hoặc bounded queue có thể giúp bảo vệ Redis và Java heap; giới hạn driver riêng có ý nghĩa khác, không thay nhau.

## 10. Pipeline không nguyên tử: ví dụ ghi bộ đếm và TTL

Tình huống cần “tăng số lần xem, nhưng chỉ giữ bộ đếm 1 giờ”:

```redis
INCR views:u42:l17
EXPIRE views:u42:l17 3600
```

Nếu thực hiện hai lệnh trong pipeline, có thể xảy ra:

| Thời điểm | Hành vi | Hệ quả |
| --- | --- | --- |
| `T1` | `INCR` thành công | Bộ đếm tăng |
| `T2` | Lệnh của client khác chạy xen giữa | Có thể đọc/tác động trước khi TTL được đặt |
| `T3` | Connection mất trước khi `EXPIRE` đến server | Bộ đếm tăng nhưng **không** có TTL dự kiến |
| `T4` | Java retry nguyên pipeline | `INCR` có thể tăng **lần hai** |

Lựa chọn thay thế tùy nghiệp vụ:

- Nếu chỉ cần đặt key mới kèm TTL, dùng **`SET key value EX 3600`** là một command.
- Nếu cần tăng đếm và đặt TTL atomically với logic điều kiện, dùng **Lua script/Redis Function** được kiểm tra.
- Nếu chỉ cần nhóm một số command không phụ thuộc nhau và chấp nhận khoảng trạng thái trung gian, pipeline là đủ.
- Nếu cần đồng thời bảo vệ cập nhật trên MongoDB/Cassandra/Neo4j, Lua Redis vẫn không tạo transaction xuyên các kho.

### 10.1. Pipeline có thể có lỗi command riêng lẻ

Ví dụ một lô:

```redis
SET counter:u42 "oops"
INCR counter:u42
GET counter:u42
```

`SET` có thể thành công. `INCR` trên chuỗi không phải số trả lỗi kiểu dữ liệu; `GET` vẫn có thể trả `"oops"`. Pipeline không roll back lệnh `SET` do `INCR` thất bại. Client cần kiểm tra **reply/error của từng lệnh** và quyết định điều chỉnh nghiệp vụ theo tác động đã xảy ra, không chỉ bắt một exception tổng rồi coi cả lô thất bại.

## 11. `MULTI/EXEC`: nhóm thực thi không phải pipelining

Redis transaction thường dùng:

```redis
MULTI
INCR counter:u42
EXPIRE counter:u42 3600
EXEC
```

Sau `MULTI`, Redis queue các lệnh; `EXEC` mới thực thi chúng theo thứ tự, không cho lệnh client khác chen vào **giữa các lệnh thuộc nhóm được chạy**. Nhưng:

- Redis transaction không có rollback tổng quát nếu một command đã thực thi rồi command sau gặp **runtime error**.
- Lỗi đưa vào queue hoặc lỗi cú pháp có quy tắc riêng khiến `EXEC` có thể bị từ chối; cần phân biệt với lỗi khi thực thi.
- Một transaction không cho bạn đọc `GET` rồi quyết định câu `SET` bằng Java *trong lúc đã queue* mà vẫn giữ tính nguyên tử.
- Trong Redis Cluster, các key của transaction nhiều key phải ở **cùng hash slot** khi được hỗ trợ.
- `MULTI/EXEC` không đảm bảo những thay đổi đã được replication/fsync đủ trước failover. Atomic execution và durability là hai trục độc lập.

**Có thể pipeline việc gửi `MULTI`, các lệnh được queue, rồi `EXEC`**, nhưng tính nguyên tử nếu có đến từ **cơ chế transaction `EXEC`**, không đến từ thao tác pipelining. Nên dùng API transaction của client đúng phiên bản thay vì tự quản lý response `QUEUED` và `EXEC` bằng một pipeline khó kiểm tra.

### 11.1. `WATCH`: optimistic concurrency để bảo vệ đọc–sửa–ghi

Giả sử cần trừ 40 điểm nếu số điểm hiện tại đủ:

```redis
WATCH points:u42
GET points:u42
# Java kiểm tra kết quả GET trước khi tiếp tục
MULTI
SET points:u42 60
EXEC
```

Nếu một client khác chỉnh sửa key đang watch giữa `WATCH` và `EXEC`, `EXEC` có thể bị hủy vì xung đột theo ngữ nghĩa Redis. Cần retry có giới hạn hoặc trả conflict.

**Vẫn có round trip để lấy giá trị `GET`**, vì quyết định ở Java phụ thuộc response. Pipeline không xóa bỏ nhu cầu này. Nếu chỉ cần một phép toán có điều kiện gọn, Lua/Function có thể giảm cả RTT lẫn race condition.

## 12. Lua script: logic nhiều bước trong một lần gọi nguyên tử

Ví dụ chỉ tăng điểm khi phiên bản hiện tại khớp, đồng thời đổi trạng thái và version trên **một hash**:

```lua
-- KEYS[1] = "progress:{u42}:l17"
-- ARGV[1] = expectedVersion
-- ARGV[2] = newState
local expected = tonumber(ARGV[1])
if not expected then
    return redis.error_reply('invalid version')
end

local current = redis.call('HGET', KEYS[1], 'version')
if not current or tonumber(current) ~= expected then
    return 0 -- conflict hoặc key chưa tồn tại
end

redis.call('HSET', KEYS[1],
           'version', tostring(expected + 1),
           'state', ARGV[2])
return 1
```

Script thực hiện **đọc điều kiện và cập nhật** trong cùng một lần chạy phía Redis, không cho command client khác chen vào giữa các bước của script trong phạm vi Redis tương ứng. So với `GET` rồi `HSET` từ Java, nó có hai lợi ích:

1. Giảm RTT vì chỉ gửi một lệnh `EVAL`/`EVALSHA`/Redis Function được hỗ trợ.
2. Bảo vệ điều kiện phiên bản ngay lúc sửa dữ liệu, tránh race giữa lệnh đọc và ghi.

Nhưng phải hiểu giới hạn:

- Script **không** là transaction phân tán giữa các node Redis Cluster hoặc với MongoDB/Neo4j/Cassandra.
- Trong Redis Cluster, mọi key mà script truy cập phải được khai báo/định tuyến theo quy tắc key và **cùng slot** khi cần nhiều key.
- Script quá dài/chạy nặng có thể chặn các thao tác Redis khác trong thời gian thực thi; không biến loop hàng triệu phần tử thành một Lua script duy nhất.
- Redis scripting không cung cấp rollback tổng quát nếu script đã thực hiện side effect rồi gặp runtime error ở đoạn sau.
- Script chạy thành công trên primary không chứng minh dữ liệu đã đủ replication/AOF fsync cho mọi sự cố.
- `expectedVersion` phải có nguồn đúng kiểu và request retry phải phân biệt “chính tôi đã cập nhật thành công trước timeout” với “một client khác đã cập nhật”. Operation ID giúp đối soát ở tầng nghiệp vụ.

### 12.1. Đối chiếu nhanh các mục tiêu

| Bạn cần | Cách thường phù hợp |
| --- | --- |
| Đọc 100 key độc lập | `MGET` nếu cùng slot/instance và đúng hợp đồng, hoặc pipeline GET |
| Ghi 100 key cache không phụ thuộc | Pipeline SET với batch hữu hạn, quản lý lỗi từng command |
| Ghi một value cùng TTL | `SET ... EX` |
| Gán nhiều key atomically trong cùng slot | Xét `MSET` hoặc transaction/script theo điều kiện hỗ trợ |
| Kiểm tra version rồi cập nhật một hash | Lua/Function hoặc thiết kế CAS phù hợp |
| Nhóm một số command nhưng không rollback runtime error | `MULTI/EXEC`, hiểu giới hạn của Redis transaction |
| Duy trì dữ liệu bền vững sau failover | Thiết kế persistence/replication và nguồn chuẩn; pipeline/transaction không thay thế |
| Cập nhật Redis và MongoDB cùng lúc | Không có transaction Redis pipeline xuyên datastore; dùng nguồn chuẩn + outbox/saga/idempotency |

## 13. Redis Cluster: tuyến đường tới nhiều node không có thứ tự toàn cục

Redis Cluster ánh xạ key vào **hash slot**, các primary khác nhau có thể sở hữu slot khác nhau. Một client Cluster như Lettuce có thể định tuyến các command độc lập đến node tương ứng. Nếu pipeline chứa:

```redis
SET progress:u42:l17 COMPLETED
SET progress:u55:l08 IN_PROGRESS
GET progress:u42:l17
GET progress:u55:l08
```

các command có thể đi đến **hai primary khác nhau**. Do vậy:

- Không có một thứ tự thực thi **toàn cluster** giữa command ở hai primary khác nhau.
- Không có transaction nguyên tử giữa hai hash slot chỉ vì lệnh nằm cùng pipeline.
- Thứ tự lệnh đến cùng một node/connection theo luồng gửi phải được hiểu cùng với routing, retry và topology change của driver.
- Trong failover hoặc thay đổi phân bố slot, client có thể nhận `MOVED`/`ASK`, cần refresh topology/redirect theo client API; nếu kết nối mất sau dispatch, vẫn có thể có unknown outcome.
- Batch nhiều key rất phân tán có thể làm tăng số node và tổng reply; không suy từ “một pipeline Java” thành “một round trip mạng duy nhất tới cluster”.

### 13.1. Hash tag và multi-key command

Redis Cluster dùng cú pháp hash tag để các key có phần tag giống nhau thường được hash về cùng slot:

```redis
SET progress:{u42}:l17 COMPLETED
SET progress:{u42}:l18 IN_PROGRESS
MGET progress:{u42}:l17 progress:{u42}:l18
```

Hai key chia sẻ tag `{u42}`, nên có thể dùng `MGET` hoặc một script nhiều key theo điều kiện hỗ trợ. **Đừng đặt mọi user vào cùng một hash tag** như `{all-users}` để dễ transaction: nó có thể tạo một slot/nút cực nóng và phá mục tiêu phân phối tải.

Trường hợp dữ liệu nằm ở hai slot khác nhau mà cần bất biến liên khóa, phải thiết kế lại phạm vi dữ liệu hoặc chuyển bảo đảm đó sang nguồn chuẩn có transaction phù hợp. Một pipeline không thể làm hai primary cluster commit atomically.

## 14. Ghi theo pipeline: xử lý partial success và mất phản hồi

Giả sử Java gửi 3 command trong một batch:

```redis
SET cache:progress:u42:l17 COMPLETED
INCR metric:completions
XADD activity:events * userId u42 lessonId l17 type completed
```

Mất kết nối sau khi Redis đã nhận một số command là tình huống khó:

```mermaid
sequenceDiagram
    participant J as Java service
    participant R as Redis primary
    J->>R: SET cache...
    J->>R: INCR metric...
    J->>R: XADD activity...
    R-->>J: OK cho SET
    Note over J,R: Kết nối mất trước khi client biết đủ kết quả
    Note over R: Một hoặc nhiều lệnh còn lại có thể đã chạy
    Note over J: Batch outcome không phải all-or-nothing
```

Java cần phân loại:

| Tín hiệu | Điều có thể kết luận | Điều không được kết luận |
| --- | --- | --- |
| Future của một `SET` hoàn thành `OK` | Command đó được xử lý thành công theo phản hồi quan sát | Các command khác trong batch đều thành công |
| Future của `INCR` trả số | Lệnh tăng đã được thực hiện và trả số | Lệnh có fsync hoặc idempotent qua HTTP retry |
| Command trả lỗi kiểu dữ liệu | Command đó thất bại theo ngữ nghĩa lỗi | Server rollback các command trước đó |
| Timeout của future | Client không có kết quả đúng deadline | Server chắc chắn chưa thực thi command |
| Lỗi connection khi flush | Kết quả của batch có thể chưa rõ một phần | Tất cả command đều bị hủy |
| Đọc lại cache thấy giá trị mới | Giá trị đang có ở nguồn đọc | Điều kiện nhân quả, side effect và durability đã đủ chưa |

### 14.1. Cấp operation ID ổn định cho ghi không idempotent

Nếu mỗi event hoàn thành bài học phải tạo **đúng một hoạt động**, hãy dùng một `eventId` ổn định của nguồn chuẩn. Cập nhật cache và metric/read model theo version/event ID có thể được deduplicate. Không để Java mất kết nối rồi tạo thêm `XADD ... *` mới và tăng metric hai lần từ một nghiệp vụ.

Một cách kiến trúc cho hệ học tập:

```text
MongoDB (nguồn chuẩn):
  progress.version = 8, state = COMPLETED
  outbox eventId = e900, version = 8

Worker:
  apply Redis cache nếu event version mới hơn
  record eventId đã xử lý ở nơi phù hợp
  update các read model khác theo chính sách
```

Pipeline có thể làm worker nhanh hơn khi áp dụng **các thao tác cache độc lập**, nhưng **không đảm bảo mỗi event chỉ được thực hiện đúng một lần**. Nếu dedup marker và phép tăng metric phải nguyên tử trong Redis, cân nhắc script/Lua hoặc một thiết kế dữ liệu chứa cả hai trong cùng slot; nếu nghiệp vụ cần transaction ở nguồn chuẩn, thực thi ở nguồn chuẩn trước.

## 15. Pipelining và consistency: thứ tự command khác snapshot/read-your-writes

Trên cùng Redis primary và connection ổn định, một chuỗi command `SET key v2` sau đó `GET key` trong luồng gửi có thể quan sát thứ tự xử lý theo lệnh. Nhưng các bảo đảm này có phạm vi:

- Nếu client đọc từ **replica** chưa bắt kịp, `GET` có thể trả bản `v1` dù primary đã ACK `SET`.
- Nếu Redis failover sang replica chưa nhận ghi, giá trị `v2` có thể biến mất khỏi primary mới.
- Nếu hai command được gửi qua các connection/primary khác nhau, không có một thứ tự toàn cục mặc định.
- Nếu Redis cache là bản sao của MongoDB nguồn chuẩn, cache có thể cũ do **consumer lag** ngay cả khi Redis replication không trễ.
- `WAIT` có thể chờ replica ACK những write trước đó trên **cùng connection** theo ngữ nghĩa Redis; nó không biến pipeline thành transaction và không đảm bảo mọi replica fsync.

Một API xác nhận vừa hoàn thành bài học **không nên** dựa vào một batch pipeline cập nhật cache mà không có xác nhận authoritative state. Với bản đọc cần read-your-writes, thiết kế đường đọc theo nguồn chuẩn/phiên nhân quả hoặc cơ chế thích hợp của datastore; với dashboard có thể chấp nhận trễ, đưa ra freshness budget và đo lag.

### 15.1. Không nhầm pipeline với command transaction được bọc bằng cùng một HTTP request

Một HTTP request Java có thể gọi 10 Redis command trong một pipeline, nhưng **HTTP request boundary không phải DB transaction boundary**. Nếu thao tác thứ 7 lỗi, controller phải trả gì? Cần có hợp đồng kết quả từng command hoặc một cơ chế nghiệp vụ khác; không tự trả `200 OK` chỉ vì 9 trong 10 command thành công.

## 16. Retry, reconnect, timeout và cancellation của driver

Lettuce và Spring Data Redis có thể thực hiện reconnect, buffering và retry tùy cấu hình. Các lựa chọn về `autoReconnect`, request queue/disconnected behavior, command timeout và topology refresh có ảnh hưởng lớn khi pipeline chạy trong lúc Redis lỗi.

Cần quản lý **ba lớp thời gian**:

1. **Acquire/queue wait:** chờ admission, semaphore, connection hoặc bộ nhớ dispatch có sẵn.
2. **Command timeout:** giới hạn chờ phản hồi lệnh theo client và Redis.
3. **Overall deadline:** thời gian toàn API, gồm tất cả command, retry, xử lý kết quả và fallback.

Một batch có 100 futures, mỗi future chờ tối đa 500 ms trong vòng `for`, **không có nghĩa tổng deadline chỉ 500 ms**. Muốn tổng 700 ms, phải tính deadline chung và mỗi lần chờ dùng **thời gian còn lại**, hoặc dùng cơ chế composition của `CompletionStage` với timeout tổng phù hợp.

### 16.1. Hủy future không chắc hủy command ở server

`future.cancel(true)` hoặc HTTP client ngắt kết nối có thể ngừng việc chờ ở Java, nhưng command có thể đã gửi và Redis vẫn thực thi. Điều này đặc biệt quan trọng với `INCR`, `LPUSH`, `XADD`, script và transaction. Từng thao tác phải có semantics retry rõ ràng, thay vì chỉ nói “timeout thì gọi lại”.

### 16.2. Khi Redis lỗi, có nên tăng batch để làm nhanh hơn?

Không. Nếu nguồn đang chậm hoặc socket bị nghẽn, tăng số command in-flight có thể khiến client queue/server reply buffer/phần tải càng lớn. Dùng circuit breaker hoặc bulkhead cho đường không thiết yếu, retry budget có giới hạn, batch size thích ứng dựa trên metric, và fallback chỉ khi nguồn thay thế đủ năng lực.

## 17. Thiết kế API Java dùng pipeline có thể bảo trì

Không nên để controller hiểu chi tiết `RedisFuture`, pipeline connection và loại reply cho từng command. Có thể xác định port ở tầng domain:

```java
import java.time.Instant;
import java.util.Map;
import java.util.Set;

record ProgressCacheValue(
    String state,
    long version,
    Instant updatedAt
) {}

interface ProgressCache {
    // Đọc theo key; có thể trả thiếu/expired.
    Map<String, ProgressCacheValue> readMany(Set<String> keys);

    // Best-effort projection: không cam kết transaction toàn batch.
    CacheBatchResult writeMany(Map<String, ProgressCacheValue> values);
}

record CacheBatchResult(
    int acknowledged,
    int failed,
    int unknown,
    Set<String> keysNeedingReconciliation
) {}
```

`CacheBatchResult` ở đây chỉ là **ví dụ hợp đồng**, không phải kiểu trả về của Lettuce. Với thực tế, cần phân biệt:

- **Đọc**: nil khác lỗi timeout; trạng thái cache có thể cũ.
- **Ghi**: confirmed/failed/unknown được theo dõi **theo từng key/command**; không quy “cả lô thành công” nếu có lỗi một phần.
- **Fallback**: nguồn chuẩn có bulkhead riêng; cache miss hàng loạt không được gây stampede.
- **Version**: chỉ áp dụng bản mới hơn để một batch cũ không ghi đè dữ liệu đã tiến lên version mới.
- **Observability**: log correlation ID/event ID có giới hạn, không ghi value nhạy cảm.
- **Tính bền vững**: cache mất sạch phải có cách rebuild; nếu Redis là nguồn chuẩn, phải định nghĩa RPO/replication/persistence độc lập pipeline.

### 17.1. Bulkhead riêng cho pipeline batch và thao tác quan trọng

Một job làm nóng cache có thể gửi 500 `SET` mỗi batch liên tục. Nếu nó dùng chung toàn bộ in-flight budget với request kiểm tra session, request thiết yếu có thể bị tăng latency dù mỗi lệnh Redis nhanh. Có thể tách budget:

| Luồng | Quy tắc |
| --- | --- |
| Session/permission check | Deadline ngắn, limiter ưu tiên, không dùng cache quá cũ để cấp quyền nếu chính sách không cho |
| Dashboard read-many | Batch hữu hạn, cache miss fallback có giới hạn |
| Warm-up/rebuild cache | Throughput cap, chạy nền có checkpoint, giảm tốc khi nguồn nóng |
| Metrics/event projection | Dedup theo event ID, không retry tăng bộ đếm mù |
| Quản trị/maintenance | Lịch riêng, không dùng pipeline vô hạn trên production |

## 18. Kiểm thử hiệu năng và tính đúng đắn

Một test đo thời gian `GET` trong môi trường local thường cho kết quả khác hẳn mạng giữa service và Redis trên production. Cần test cả **lợi ích RTT** và **giới hạn tính nguyên tử**.

| Kịch bản | Cách thực hiện | Điều cần chứng minh |
| --- | --- | --- |
| 100 GET tuần tự so với pipeline | Giữ cùng dữ liệu, số key, serializer, connection và thời gian mạng | Pipeline có giảm tổng latency theo workload thật không? |
| 100 GET so với MGET cùng slot | Đọc các key tương đương | Chọn cơ chế đơn giản/nhanh và đúng cluster policy |
| Pipeline 10.000 key | Thử batch 50/100/500 và đo heap/reply buffers | Không chọn batch lớn chỉ vì throughput tức thời |
| Manual flush nhưng quên gọi flush | Test có deadline ngắn | Lệnh không được flush dẫn đến timeout; cần lifecycle đúng |
| Hai client cùng truy cập | Cho B gửi GET giữa hai lệnh A trong pipeline | Pipeline không có isolation toàn nhóm |
| Lệnh thứ hai lỗi kiểu dữ liệu | `SET counter "oops"` rồi `INCR` | Lệnh đầu không tự rollback |
| Connection mất giữa batch ghi | Fault injection ở TCP/Redis | Có partial/unknown outcome; adapter báo đúng và đối soát |
| Retry `INCR` sau timeout | Tạo mất ACK có kiểm soát | Bộ đếm có thể tăng hai lần nếu không deduplicate |
| Redis Cluster nhiều slot | Pipelined GET trên nhiều primary | Không có ordering/atomicity toàn cluster |
| Redis failover khi có pipeline | Dừng primary trong lab | ACK và durability/replica lag được phân biệt |
| Redis cache và MongoDB nguồn chuẩn | Worker xử lý event version 8 rồi version 7 | Projection không ghi lùi trạng thái |
| Lệnh GET trả nil | Truy vấn key không tồn tại/hết TTL | Không coi cache miss là driver exception |
| Spring Data serializer lệch | Dùng key/value codec khác nơi ghi | Không đọc nhầm field/key và báo cache miss giả |

### 18.1. Đo những chỉ số nào?

- `batchSizeCommands`, `batchRequestBytes`, `batchResponseBytes`.
- `batchLatency p50/p95/p99`, `commandLatency p95/p99` theo loại lệnh.
- `inFlightCommands`, số future đang chờ, queue depth/age và số batch bị từ chối.
- `timeouts`, connection resets, reconnect count, client command queue.
- `partialFailures` và `unknownOutcomes` trên nhóm ghi.
- `redisCpu`, used memory, reply buffer/connection metrics được hỗ trợ, latency spikes.
- Tỷ lệ cache hit/miss, mức stale version so với nguồn chuẩn, số lần fallback.
- `MOVED/ASK` hoặc topology events khi Redis Cluster tái phân bố/đổi primary.

Đừng đưa `userId` hay `key` làm label metric có cardinality rất cao. Dùng sampling/log correlation có kiểm soát, loại bí mật và dữ liệu nhạy cảm khỏi log.

### 18.2. Benchmark phải giữ đúng đơn vị và workload

Nếu tuần tự chỉ đọc 10 key còn pipeline đọc 100 key thì không thể so sánh thời gian trực tiếp. Tương tự, pipeline `SET` value nhỏ không thể so với `HGETALL` hash lớn. Nên đo **commands/giây**, **latency mỗi lô**, **latency API** và **CPU/memory server** trong cùng điều kiện; warm-up JVM/client, giữ kết nối và xét độ trễ thật giữa Java ↔ Redis.

## 19. Bài tập thực hành: tải và cập nhật tiến độ học tập

Nền tảng Java có hai đường nghiệp vụ:

1. `GET /users/u42/dashboard` cần đọc 100 key Redis `progress:{u42}:l01`…`progress:{u42}:l100` để hiển thị trạng thái. Mỗi value là JSON chứa `state` và `version`.
2. Worker nhận event `LESSON_COMPLETED(eventId=e900, userId=u42, lessonId=l17, version=8)` từ outbox MongoDB. Worker cần cập nhật cache, tăng bộ đếm hoàn thành và thêm sự kiện vào read model.

Giả sử RTT Java–Redis là 6 ms. Một số key vắng do TTL. Redis có thể bị failover giữa batch. Những event trùng `eventId` có thể đến lại. Redis Cluster được bật, các key của một user dùng hash tag `{u42}`.

**Yêu cầu:**

1. Vẽ sequence tuần tự 100 `GET` so với pipelined 100 `GET`; tính phần chờ RTT xấp xỉ của gọi tuần tự.
2. Đánh giá có nên dùng một `MGET` trên 100 key cùng hash slot thay vì 100 `GET` pipelined không. Trường hợp key thuộc nhiều slot thay đổi kết luận gì?
3. Viết Java Lettuce dùng `RedisAsyncCommands` tạo các `RedisFuture` trước khi chờ, giới hạn batch theo số command và overall deadline.
4. Viết Spring Data Redis `executePipelined` để đọc 3 key, bảo đảm callback trả `null` và dùng serializer phù hợp.
5. Nếu worker gửi pipeline `SET cache` → `INCR completedCount` → `XADD stream` và kết nối mất, có thể coi cả batch chưa áp dụng không?
6. Đề xuất phương án nguyên tử trong phạm vi Redis cho “nếu eventId chưa xử lý thì cập nhật cache và tăng đếm”, nêu điều kiện keys cùng slot, giữ marker đủ thời gian và idempotency.
7. Nếu Redis primary đã trả `OK` nhưng failover mất cache, worker dựng lại từ nguồn nào? Vì sao pipeline không tự tạo durability?
8. Nếu worker nhận event version 7 sau version 8, làm sao tránh cache trở lại trạng thái cũ?
9. Một batch 5.000 future làm Java heap và p99 tăng mạnh; cần thay đổi batch size, concurrency hoặc queue thế nào?
10. Thiết kế test chứng minh pipeline **không** có atomicity, nhưng `SET EX` và script CAS phù hợp có phạm vi nguyên tử mạnh hơn.
11. Khi `GET` trả nil, làm sao phân biệt cache miss hợp lệ với timeout/mất kết nối?
12. Theo dõi metric nào để kết luận pipeline giúp throughput mà không phá SLO của API thiết yếu?

**Gợi ý đối chiếu:**

- 100 lệnh tuần tự với RTT 6 ms có phần chờ mạng xấp xỉ `600 ms`, chưa gồm xử lý server. Pipeline giảm các lần chờ nối tiếp; không cam kết cả batch chỉ mất 6 ms.
- Cùng hash slot, `MGET` có thể phù hợp và đơn giản hơn; nhiều slot cần cách định tuyến phù hợp, không dùng lệnh nhiều key xuyên slot rồi giả định MongoDB-style join/transaction.
- Lettuce async gửi tất cả command **trước khi await**, dùng kết quả có mapping key rõ ràng. Spring `executePipelined` nhận danh sách kết quả sau callback, không dùng giá trị return trong callback.
- Với ghi cần bất biến, dùng script/Function hoặc command nguyên tử theo phạm vi một slot; lưu `eventId`/`version` và tra cứu lại khi outcome chưa rõ. Pipeline chỉ là tối ưu chờ mạng.
- Redis là projection có thể tái dựng từ MongoDB/outbox nguồn chuẩn. Không dùng cache làm bằng chứng duy nhất rằng một bài học đã hoàn tất nếu freshness/durability nghiệp vụ cần mạnh hơn.
- Giới hạn batch, đo `p95/p99`, số command in-flight, unknown outcomes, retry, failover và lợi ích RTT trong môi trường thật.

## 20. Checklist triển khai pipelining an toàn

1. **Mục tiêu:** Có đang giảm RTT cho nhiều lệnh độc lập, hay đang cố giải quyết race condition bằng công cụ không phù hợp?
2. **Giải pháp ngắn hơn:** `MGET`, `MSET`, `HMGET` hoặc `SET EX` có thể thay nhiều lệnh không?
3. **Phụ thuộc:** Command sau có cần kết quả của command trước để quyết định không? Nếu có, pipeline thuần túy chưa đủ.
4. **Nguyên tử:** Nghiệp vụ cần một command, `MULTI/EXEC`, `WATCH` hay Lua/Function? Đã hiểu không có rollback tổng quát cho lỗi runtime?
5. **Thứ tự:** Kết quả được map đúng command/key chưa? Có biết phạm vi cùng connection/node và giới hạn trong Redis Cluster?
6. **Connection:** Lettuce client/connection được tái sử dụng đúng; manual flush có chạy trên connection dành riêng không?
7. **Flush:** Có gọi `flushCommands()` nếu tắt auto flush; không chờ future trước khi flush?
8. **Spring serializer:** `StringRedisTemplate`/`RedisTemplate` dùng đúng key/value codec và callback `executePipelined` trả `null` chưa?
9. **Batch/backpressure:** Giới hạn command, byte, futures, queue, in-flight và deadline toàn batch đã rõ chưa?
10. **Partial failure:** Có diễn giải được reply/error từng command, phân biệt confirmed/failed/unknown, không coi pipeline như all-or-nothing?
11. **Retry:** `INCR`, `XADD`, `LPUSH` có operation ID/idempotency hoặc đối soát phù hợp không?
12. **Cluster:** Hash slot, `MOVED/ASK`, multi-key commands và thứ tự liên node được xử lý đúng không?
13. **Consistency:** Có thể stale khi đọc replica/read model? Có hiểu pipeline không tự thêm replication/fsync?
14. **Tải hệ thống:** Bulkhead và fallback không để batch nền lấy hết tài nguyên của request quan trọng?
15. **Kiểm thử:** Có benchmark với RTT thật và test mất kết nối giữa batch, lệnh lỗi, failover, cluster split slots chưa?

## 21. Kết luận

**Pipelining làm ít đi các lượt đợi mạng nối tiếp, nhưng không biến nhiều Redis command thành một transaction.** Để hiệu quả, Java cần gửi các command độc lập trước rồi mới chờ kết quả, sử dụng batch hữu hạn, map đúng reply, đặt deadline và kiểm soát queue/futures. Lettuce async API và Spring Data Redis `executePipelined` hỗ trợ cách làm này, trong khi manual flush đòi hỏi kỷ luật quản lý connection nghiêm ngặt.

Để **đúng dữ liệu**, hãy chọn lệnh đơn (như `SET EX` hoặc `MGET` khi thích hợp), `MULTI/EXEC`, `WATCH` hoặc Lua/Redis Functions theo phạm vi bất biến. Tách atomicity khỏi durability, retry và tính nhất quán của replica. Khi Redis chỉ là cache cho MongoDB/Cassandra/Neo4j hoặc sự kiện nguồn chuẩn, cần version/operation ID và cơ chế tái dựng sau lỗi. Một hệ thống Java–Redis đáng tin cậy không chỉ “nhanh hơn” khi pipelining: nó còn biết **bao nhiêu lệnh đã thực thi, lệnh nào chưa rõ kết quả và khi nào phải từ chối thay vì làm sai nghiệp vụ**.

### Nguồn tham khảo để triển khai

- Redis Documentation — *Redis pipelining*: https://redis.io/docs/latest/develop/using-commands/pipelining/
- Redis Documentation — *Transactions*: https://redis.io/docs/latest/develop/using-commands/transactions/
- Redis Documentation — *Scripting with Lua*: https://redis.io/docs/latest/develop/programmability/eval-intro/
- Lettuce Reference Guide — https://redis.github.io/lettuce/
- Spring Data Redis Reference — https://docs.spring.io/spring-data/redis/reference/redis/pipelining.html
