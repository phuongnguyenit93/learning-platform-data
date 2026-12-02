# Đọc thấy lần ghi của chính mình và tính đơn điệu khi đọc

## 1. Tại sao vừa ghi xong mà lần đọc tiếp theo lại thấy dữ liệu cũ?

Trong một ứng dụng Java dùng nhiều cơ sở dữ liệu NoSQL, thao tác ghi và đọc không nhất thiết đi đến cùng một bản sao dữ liệu. Một request cập nhật đơn hàng ở MongoDB primary; request tiếp theo lại lấy dữ liệu từ Redis cache chưa được làm mới, MongoDB secondary đang trễ hoặc một projection trong Cassandra/Neo4j chưa xử lý sự kiện. Người dùng vừa thấy “Thanh toán thành công” nhưng khi tải lại trang lại thấy “Đang chờ thanh toán”.

Hiện tượng này không nhất thiết có nghĩa lệnh ghi thất bại. Nó có thể xuất hiện dù cả hai request riêng lẻ đều nhận phản hồi hợp lệ theo mức nhất quán đã cấu hình. Vấn đề nằm ở **lời hứa về thứ tự quan sát dữ liệu qua nhiều thao tác**.

Trong chương **Nhất quán phân tán** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta khảo sát cách ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph, với MongoDB, Redis, Cassandra và Neo4j. Việc chọn driver, tổ chức đọc/ghi, chỉ mục, giao dịch, khả năng mở rộng và xử lý lỗi cần đi cùng hợp đồng nhất quán mà API cam kết với người dùng.

Bài này tập trung vào hai **bảo đảm theo phiên quan sát (session guarantees)**:

- **Read-your-writes (RYW) — đọc thấy lần ghi của chính mình:** sau khi một phiên ghi thành công, các lần đọc tiếp theo trong cùng phiên không được trả về trạng thái cũ hơn lần ghi đó, theo phạm vi dữ liệu và kết quả ghi đã xác nhận.
- **Monotonic reads — tính đơn điệu khi đọc:** sau khi một phiên đã quan sát phiên bản dữ liệu mới, các lần đọc tiếp theo trong phiên không được quay về phiên bản cũ hơn của dữ liệu ấy.

Sau bài, bạn có thể phân biệt hai bảo đảm này với eventual consistency và linearizability; chỉ ra nguyên nhân đọc lùi phiên bản; thiết kế phiên quan sát, version token, read barrier và đường fallback; đồng thời vận dụng các cơ chế phù hợp của MongoDB, Redis, Cassandra và Neo4j.

## 2. Hai bảo đảm giống nhau ở đâu, khác nhau ở đâu?

### 2.1. Read-your-writes: phiên đã ghi thì phải nhìn thấy ghi của mình

Giả sử người dùng A cập nhật trạng thái đơn hàng `O-108` thành `PAID`:

~~~text
t0: A đọc    O-108 {status=PENDING, version=7}
t1: A ghi    O-108 {status=PAID,    version=8}  -> đã xác nhận thành công
t2: A đọc    O-108 {status=PENDING, version=7}  -> VI PHẠM read-your-writes
t3: A đọc    O-108 {status=PAID,    version=8}  -> đáp ứng với lần ghi ở t1
~~~

RYW không yêu cầu người dùng **khác** nhìn thấy ngay `PAID` sau t1. Đây là bảo đảm về chuỗi thao tác có quan hệ nhân quả **trong một phiên** (hoặc một ngữ cảnh nhất quán được truyền giữa các request). Nó đặc biệt quan trọng cho luồng cập nhật hồ sơ, lưu giỏ hàng, đổi cấu hình, thanh toán và gửi bình luận.

Cần xác định “ghi thành công” là gì. Một HTTP `202 Accepted` chỉ xác nhận request đã được tiếp nhận để xử lý bất đồng bộ chưa nhất thiết cho phép hứa rằng dữ liệu đã được commit ở nguồn. Khi trả `200/201` với tuyên bố “đã lưu”, ứng dụng phải nêu rõ mức xác nhận ghi và đường đọc nào đáp ứng được lời hứa tương ứng.

### 2.2. Monotonic reads: đã nhìn thấy mới thì không quay về cũ

Giả sử người dùng B **không thực hiện lệnh ghi nào**, nhưng đọc dữ liệu do người khác cập nhật:

~~~text
t0: B đọc từ replica R1 -> O-108 {status=PAID,    version=8}
t1: B đọc từ replica R2 -> O-108 {status=PENDING, version=7}
                              VI PHẠM monotonic reads
t2: B đọc             -> O-108 {status=PAID,    version=8}
~~~

Monotonic reads áp dụng cả với các phiên **chỉ đọc**. Một client đã nhìn thấy `version=8` thì không nên quay lại `version=7` ở lần đọc sau của cùng thực thể. Bảo đảm này thường phục vụ feed, trang hồ sơ, lịch sử đơn hàng và trải nghiệm chuyển trang trong ứng dụng.

Tính đơn điệu nói về **thứ tự phiên bản/quan hệ nhân quả**, không phải mọi giá trị số phải tăng. Ví dụ số dư giảm hợp lệ từ 100 xuống 80 là một phiên bản **mới hơn**, dù giá trị số nhỏ hơn.

### 2.3. Bảng so sánh

| Tiêu chí | Read-your-writes (RYW) | Monotonic reads |
|---|---|---|
| Điều phải nhớ | Ghi đã xác nhận của **chính phiên** | Phiên bản **đã được phiên quan sát**, dù ai là người ghi |
| Điều không được xảy ra | Đọc bản cũ hơn lần ghi đã xác nhận của chính mình | Đọc bản cũ hơn lần đọc trước đó của chính mình |
| Có cần phiên tự ghi? | Có, để kiểm chứng trường hợp RYW | Không |
| Ví dụ vi phạm | Vừa đổi tên thành “Lan”, refresh thấy tên cũ | Đã thấy đơn `PAID`, chuyển trang lại thấy `PENDING` |
| Cách triển khai thường gặp | Causal session, đọc nguồn có thẩm quyền, ngưỡng phiên bản ghi tối thiểu | Phiên quan sát có watermark/version, causal session, đọc không lùi hoặc chờ/fallback |
| Phạm vi | Theo một session/ngữ cảnh và đối tượng liên quan | Theo một session/ngữ cảnh và đối tượng liên quan |

Hai bảo đảm có liên quan nhưng **khác nhau**. Một hệ thống có thể đảm bảo người dùng đọc được các lần ghi của mình mà vẫn cho phép phiên chỉ đọc thấy dữ liệu lùi lại; ngược lại, nó có thể giữ các lần đọc không lùi nhưng vẫn chưa đáp ứng việc ghi của chính phiên trở nên hiển thị ngay.

## 3. Đặt chúng trong các mô hình nhất quán phổ biến

### 3.1. Eventual consistency và session guarantees

Với **eventual consistency**, nếu ngừng cập nhật và các bản sao khỏe mạnh tiếp tục đồng bộ, chúng sẽ tiến đến cùng trạng thái theo mô hình xung đột của hệ thống. Trong khoảng thời gian hội tụ, một client có thể đọc dữ liệu cũ và có thể thấy lùi phiên bản nếu lần đọc chuyển sang bản sao trễ.

RYW và monotonic reads là **bảo đảm bổ sung theo ngữ cảnh quan sát**; chúng cho trải nghiệm nhất quán hơn mà không nhất thiết đòi mọi người dùng ở mọi nơi nhìn thấy tức thời cùng một trạng thái. Nhưng chúng không tự xuất hiện chỉ vì database có replication, cache có TTL hoặc ứng dụng ghi thành công.

### 3.2. So với linearizability và causal consistency

**Linearizability** (trên đối tượng/thao tác được bảo đảm) đặt các thao tác vào một thứ tự phù hợp với thứ tự thời gian thực: nếu một ghi đã hoàn tất trước khi một đọc bắt đầu, đọc phải phản ánh trạng thái phù hợp với thứ tự đó. Đây là bảo đảm mạnh hơn, có chi phí và ràng buộc khả dụng riêng khi có lỗi/phân vùng mạng.

**Causal consistency** tôn trọng thứ tự nhân quả giữa các thao tác (ví dụ ghi của A rồi đọc của A; hoặc đọc bản của B rồi ghi tiếp dựa trên giá trị đó). Khi cấu hình và vận hành đúng, một causal session có thể cung cấp RYW và monotonic reads cùng những bảo đảm nhân quả khác.

**Session consistency** không phải từ đồng nghĩa với “đọc một connection vật lý”. Một phiên người dùng có thể trải qua nhiều HTTP request, nhiều instance Java và nhiều kết nối tới database. Ứng dụng cần **truyền ngữ cảnh nhất quán** phù hợp, không dựa vào việc request tiếp theo tình cờ đi vào cùng thread hoặc cùng node.

| Mức/thuộc tính | Hứa điều gì? | Điều không thể tự suy ra |
|---|---|---|
| Eventual consistency | Các bản sao hội tụ theo điều kiện của mô hình khi cập nhật dừng | Không hứa RYW/monotonic reads trong mọi lần đọc |
| RYW | Phiên không đọc cũ hơn lần ghi đã xác nhận của mình | Không hứa mọi phiên khác nhìn thấy ngay |
| Monotonic reads | Phiên không đọc lùi so với những gì đã quan sát | Không mặc nhiên hứa lần ghi mới của phiên đã hiển thị |
| Causal consistency | Giữ các quan hệ thứ tự có nguyên nhân–hệ quả | Không nhất thiết sắp toàn bộ các thao tác độc lập vào một thứ tự toàn cục |
| Linearizability | Các thao tác trên đối tượng được đảm bảo có thể xem như xảy ra nguyên tử theo thứ tự thời gian thực | Không tự đồng nghĩa giao dịch ACID nhiều đối tượng hoặc nhiều database |

Độ mạnh của bảo đảm phụ thuộc **đường đọc, đường ghi, consistency setting, phiên, topology và sự cố thực tế**. Một database có tùy chọn mạnh không có nghĩa API của ứng dụng tự động dùng tùy chọn đó trên mọi đường truy cập.

## 4. Vì sao cùng một ứng dụng có thể đọc lùi?

~~~mermaid
flowchart LR
    UI["Ứng dụng Java / người dùng"]
    P["MongoDB nguồn gốc\norder version=8"]
    R["MongoDB replica trễ\norder version=7"]
    C["Redis cache chưa làm mới\norder version=7"]
    E["Cassandra projection\norder version=7"]
    G["Neo4j projection\nđang xử lý sự kiện"]
    UI -->|"Ghi và xác nhận"| P
    UI -->|"Lần đọc A"| P
    UI -.->|"Lần đọc B tùy tuyến"| R
    UI -.->|"Cache hit"| C
    UI -.->|"Truy vấn projection"| E
    UI -.->|"Truy vấn quan hệ"| G
    P -.->|"Replication bất đồng bộ"| R
    P -.->|"Invalidation/refresh"| C
    P -.->|"Event/CDC"| E
    P -.->|"Event/CDC"| G
~~~

Có bốn nhóm nguyên nhân phổ biến:

1. **Đổi bản sao đọc:** request đầu đọc từ bản sao đã bắt kịp, request sau chuyển sang bản sao chậm hơn do load balancing, read preference hoặc failover.
2. **Cache và projection trễ:** nguồn dữ liệu đã cập nhật, nhưng Redis hoặc bản tổng hợp/bảng truy vấn trong Cassandra hay Neo4j vẫn mang phiên bản cũ.
3. **Đứt ngữ cảnh giữa request:** phiên nhất quán của database không được duy trì hoặc thông tin đã quan sát không được truyền giữa các HTTP request, tab hay thiết bị.
4. **Không thống nhất định nghĩa phiên bản:** API không ghi lại `version`, tính phiên bản bằng timestamp ở các máy có clock lệch, hoặc hai dịch vụ tạo giá trị không so sánh được rồi dùng chúng để quyết định dữ liệu “mới hơn”.

**TTL của cache không phải bảo đảm RYW.** Trong 30 giây TTL, người dùng có thể vẫn thấy dữ liệu cũ sau khi chính họ ghi. Ngay cả xóa cache sau khi commit cũng có thể gặp race: request A đọc bản cũ rồi nạp lại cache sau khi request B đã ghi và xóa key.

## 5. Thiết kế ngữ cảnh phiên quan sát và rào chắn đọc

### 5.1. Giữ mốc phiên bản tối thiểu

Một cách phổ biến trong API là quản lý **minimum acceptable version** của từng thực thể: sau khi ghi đơn `O-108` tới phiên bản 8, phiên đọc của người dùng yêu cầu mọi đường đọc tiếp theo cho đơn đó có `version >= 8`.

~~~text
POST /orders/O-108/mark-paid
  -> 200 OK
  -> orderId = O-108, version = 8

GET /orders/O-108
  consistencyContext: minimumVersion(O-108)=8

  Redis/Cassandra trả version=7  -> không đủ mới
  MongoDB nguồn gốc trả version=8 -> trả cho người dùng
  MongoDB không thể đáp ứng       -> chờ có giới hạn hoặc trả lỗi rõ ràng
~~~

Để giữ monotonic reads, **ngay cả lượt đọc hợp lệ** cũng phải nâng mốc lên phiên bản mới nhất đã quan sát. Nếu lần đọc đầu thấy version 9 do người khác ghi, mốc phiên chuyển thành 9 dù người dùng chưa tự ghi gì.

~~~text
sessionWatermark[O-108] lúc đầu = 8
GET lần 1: thấy version 9 -> nâng watermark thành 9
GET lần 2: cache trả version 8 -> từ chối; đọc nguồn hoặc chờ
GET lần 3: thấy version 10 -> nâng watermark thành 10
~~~

Đây là **watermark theo đối tượng**, không phải một số toàn cục áp dụng được cho mọi loại dữ liệu. Không so sánh version của đơn `O-108` với version của hồ sơ `U-19` nếu hai nơi cấp version độc lập.

### 5.2. Rào chắn đọc có fallback

Một read barrier đơn giản:

~~~mermaid
flowchart TD
    A["GET order + minVersion"]
    B["Thử cache / projection"]
    C{"Có dữ liệu hợp lệ\nvà version >= minVersion?"}
    D["Trả dữ liệu; nâng observedVersion"]
    E["Đọc nguồn có thẩm quyền\nvới mức nhất quán phù hợp"]
    F{"Nguồn trả version\nđủ mới?"}
    G["Trả dữ liệu từ nguồn\nvà nâng observedVersion"]
    H["Chờ có deadline hoặc trả lỗi\ncó thể retry/đang đồng bộ"]
    A --> B --> C
    C -->|"Có"| D
    C -->|"Không"| E --> F
    F -->|"Có"| G
    F -->|"Không"| H
~~~

Lưu ý: để kiểm tra một projection có đủ mới **đối với truy vấn nhiều đối tượng**, một `version` trên từng bản ghi có thể chưa đủ. Ví dụ “50 đơn gần nhất của khách hàng” còn cần biết projection đã xử lý mọi thay đổi cho khoảng truy vấn đến đâu. Khi đó cần mốc xử lý sự kiện (checkpoint/offset) của projection theo **stream hoặc partition được bảo đảm**, hay chuyển truy vấn về nguồn có thể đáp ứng yêu cầu.

### 5.3. Pseudocode Java cho một bản ghi có phiên bản

~~~java
import java.util.Optional;

record OrderView(String id, String status, long version) {}

interface OrderReader {
    Optional<OrderView> read(String orderId);
}

public final class VersionAwareOrderService {
    private final OrderReader projection;
    private final OrderReader authoritative;

    public VersionAwareOrderService(
            OrderReader projection,
            OrderReader authoritative
    ) {
        this.projection = projection;
        this.authoritative = authoritative;
    }

    public OrderView read(String orderId, long minVersion) {
        if (minVersion < 0) {
            throw new IllegalArgumentException("invalid version");
        }
        Optional<OrderView> cached = projection.read(orderId);
        if (cached.isPresent() && cached.get().version() >= minVersion) {
            return cached.get();
        }

        OrderView source = authoritative.read(orderId)
                .orElseThrow(() -> new IllegalStateException(
                        "order not available at authoritative source"));
        if (source.version() < minVersion) {
            // Trạng thái không đáp ứng bảo đảm đã hứa. Không trả bản cũ.
            throw new IllegalStateException(
                    "consistency barrier not satisfied");
        }
        return source;
    }
}
~~~

**Phạm vi của ví dụ:** repository nguồn phải tự thực hiện đọc với mức nhất quán được thiết kế để đáp ứng barrier; chỉ kiểm tra số phiên bản không thể buộc bản sao đã trễ trả dữ liệu mới. Caller cần lưu/nâng watermark từ kết quả và biến lỗi tạm thời thành response theo hợp đồng API. Khi xóa thực thể, cần mô hình hóa version/tombstone để phân biệt “không tồn tại vì chưa bắt kịp” với “đã bị xóa ở phiên bản mới”.

## 6. MongoDB: causal sessions, majority và phạm vi request

### 6.1. Những cấu hình nào có liên quan?

Với MongoDB Java Driver, các thành phần cần phân biệt:

- **`MongoClient`:** handle chia sẻ toàn ứng dụng, quản lý kết nối và topology.
- **`ClientSession`:** ngữ cảnh logic cho các thao tác có quan hệ nhân quả; không chia sẻ cùng session để chạy lệnh đồng thời giữa nhiều luồng.
- **Read concern:** xác định loại dữ liệu đọc được, ví dụ `majority` là dữ liệu đã được xác nhận bởi đa số theo mô hình replica set.
- **Write concern:** xác định mức xác nhận ghi, ví dụ `majority`.
- **Read preference:** chọn nơi có thể phục vụ truy vấn, ví dụ primary hoặc secondary; đọc secondary có thể bị trễ nếu không có ràng buộc nhân quả thích hợp.

MongoDB hỗ trợ **causally consistent session**. Đối với các bảo đảm nhân quả được tài liệu driver/database mô tả, cần dùng session phù hợp với **`readConcern: majority`** và **`writeConcern: majority`**, đồng thời tuân thủ yêu cầu trình tự thao tác trong cùng session. Điều này hỗ trợ RYW và monotonic reads trong phạm vi bảo đảm causal consistency.

Không nên suy diễn rằng chỉ bật `readConcern: majority` trên từng request **không liên quan session** đã tự mang theo mọi quan sát từ request trước; hoặc rằng đọc `secondaryPreferred` tùy ý đều nhìn thấy ngay lần ghi vừa được xác nhận.

### 6.2. Ví dụ Java dùng một causally consistent session

~~~java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class MongoCausalExample {
    public static void updateThenRead(String uri, String orderId) {
        MongoClientSettings settings = MongoClientSettings.builder()
                .applyConnectionString(new ConnectionString(uri))
                .readConcern(ReadConcern.MAJORITY)
                .writeConcern(WriteConcern.MAJORITY)
                .readPreference(ReadPreference.primary())
                .build();

        try (MongoClient client = MongoClients.create(settings);
             ClientSession session = client.startSession(
                     ClientSessionOptions.builder()
                             .causallyConsistent(true)
                             .build())) {

            var orders = client.getDatabase("commerce")
                    .getCollection("orders");

            orders.updateOne(
                    session,
                    eq("_id", orderId),
                    combine(set("status", "PAID"), inc("version", 1)));

            Document observed = orders
                    .find(session, eq("_id", orderId))
                    .first();
            if (observed == null) {
                throw new IllegalStateException("order not found");
            }
            System.out.println("Observed version: "
                    + observed.get("version"));
        }
    }
}
~~~

Đây là ví dụ **phạm vi và cấu hình đọc/ghi**, không phải API thanh toán hoàn chỉnh. Cần xác thực quyền, kiểm tra `matchedCount`, điều kiện chuyển trạng thái, idempotency, exception và quản lý lifecycle của `MongoClient` ngoài method ở ứng dụng thật. Client nên được tạo một lần khi khởi động; ở đây bọc `try` chỉ để minh họa độc lập. Với thao tác ghi một document, cập nhật nguyên tử của document không tự bảo đảm rằng mọi phiên đọc từ cache đều thấy giá trị mới.

Nếu muốn một session cho **nhiều HTTP request**, không thể giữ một `ClientSession` làm field singleton rồi chia sẻ đồng thời cho mọi người dùng. Phải có chiến lược quản lý và truyền ngữ cảnh nhân quả giữa những request liên quan theo hợp đồng driver, hoặc dùng version/read barrier ở tầng ứng dụng. Việc lưu tên server đã ghi gần nhất không thay thế ngữ cảnh causal của MongoDB.

### 6.3. Những điều cần kiểm chứng

- Ghi thực sự đã được xác nhận với write concern mong muốn chưa? Lỗi timeout và commit chưa xác định không phải “ghi chắc chắn thất bại”.
- Mọi lần đọc cần RYW có đi qua session/ngữ cảnh hoặc nguồn có bảo đảm tương ứng không?
- Read preference có dẫn request sang secondary chưa bắt kịp không?
- Khi failover hoặc mạng bị phân chia, API sẽ **chờ, chuyển đường đọc hay trả lỗi**, thay vì trả bản cũ?
- Nếu dữ liệu đọc từ Redis hoặc projection, MongoDB causal session **không tự lan truyền** sang những kho ấy; ứng dụng phải bảo vệ đường đọc riêng.

## 7. Redis: đọc từ primary, replica lag và cache stale

### 7.1. Cùng primary vẫn khác với replica

Với cùng một Redis primary đang hoạt động, một kết nối thực hiện tuần tự `SET key value` rồi `GET key` sau khi lệnh ghi trả thành công thường thấy giá trị vừa đặt, nếu không có writer khác xen vào. Nhưng Redis replication thường bất đồng bộ:

~~~text
t0: SET order:O-108 PAID   -> primary nhận ghi
t1: GET ở primary          -> PAID
t2: GET ở replica trễ      -> PENDING
t3: replica bắt kịp        -> PAID
~~~

Do đó, nếu hệ thống dùng replica để scale read, không được hứa RYW/monotonic reads khi router chuyển request giữa primary và các replica tùy ý mà không có điều phối hoặc kiểm tra phiên bản.

Ví dụ đơn giản với JedisPooled:

~~~java
import redis.clients.jedis.JedisPooled;

public final class RedisReadAfterWrite {
    private final JedisPooled primaryRedis;

    public RedisReadAfterWrite(JedisPooled primaryRedis) {
        this.primaryRedis = primaryRedis;
    }

    public String setAndRead(String key, String value) {
        primaryRedis.set(key, value);
        return primaryRedis.get(key);
    }
}
~~~

Ví dụ giả định client được định tuyến đến **cùng primary** và không có writer khác thay key giữa hai lệnh; nó không bảo vệ rollback/failover hoặc yêu cầu đọc trên cache của một hệ khác. Lệnh `WAIT` có thể đợi số replica xác nhận đã nhận các ghi trước đó trong khoảng thời gian giới hạn, giúp giảm một số cửa sổ mất dữ liệu, nhưng **không biến Redis replication thành một giao thức đồng thuận/ghi bền vững tuyến tính trong mọi tình huống failover**.

### 7.2. Redis là cache của MongoDB: read-your-writes cần rào chắn ở ứng dụng

Giả sử `MongoDB orders` là nguồn có thẩm quyền; Redis giữ cache `order:O-108`. Sau khi cập nhật MongoDB, API xóa cache. Tuy nhiên:

1. Request A cache miss, đọc bản `version=7` từ MongoDB trước lúc cập nhật.
2. Request B commit `version=8` và xóa Redis key.
3. A ghi lại bản `version=7` vào Redis do thao tác nạp cache kết thúc muộn.
4. Người dùng B refresh, cache trả `version=7`.

**Xóa cache một lần và TTL ngắn chưa đủ** để đưa ra bảo đảm cứng. Các lựa chọn:

- **Bypass cache sau ghi:** tạm đọc trực tiếp nguồn gốc cho những tài nguyên người dùng vừa sửa, có thời điểm/phiên bản kết thúc rõ ràng.
- **Version-aware cache:** cache lưu cả dữ liệu và version, mỗi lần đọc so với `minVersion` của session; từ chối bản cũ.
- **Fencing hoặc conditional cache write:** ngăn một loader cũ ghi đè cache mới theo version, với thao tác kiểm tra/ghi nguyên tử phù hợp.
- **Chờ cache bắt kịp:** nếu API được phép chờ, poll có backoff và deadline; nếu quá hạn, fallback về nguồn hoặc báo chưa đồng bộ.

Khi cache có thể thiếu hoặc sai schema, lỗi cache nên được phân loại phù hợp. Không nên làm người dùng thấy dữ liệu cũ chỉ để giữ tỷ lệ cache hit cao.

## 8. Cassandra: consistency level giúp gì cho một phiên đọc?

### 8.1. Sự chồng lấn của tập bản sao

Cassandra cho phép chọn **consistency level (CL)** theo truy vấn, ví dụ `ONE`, `LOCAL_QUORUM`, `QUORUM`. Với một key có **replication factor N=3 trong cùng datacenter**, ghi thành công ở `LOCAL_QUORUM` đòi đủ `2` replica xác nhận; đọc ở `LOCAL_QUORUM` cũng yêu cầu đủ `2` replica phản hồi. Hai tập gồm hai replica trong ba replica phải có ít nhất một thành viên chung:

\[
W + R > N,\qquad 2 + 2 > 3
\]

Với dữ liệu và timestamp được xử lý đúng, không có ghi xung đột làm thay đổi thứ tự hợp lệ, sự chồng lấn này giúp lần đọc quorum sau một lần ghi quorum được xác nhận nhìn thấy giá trị đó (hoặc trạng thái mới hơn theo quy tắc hòa giải), trong phạm vi datacenter và key liên quan.

Nhưng công thức **không phải chứng minh toàn hệ thống linearizable trong mọi hoàn cảnh**. Cassandra có cơ chế hòa giải theo timestamp/last-write-wins, retry, failure và các thao tác đồng thời. Với cross-DC replication, consistency level khác nhau, ghi đồng thời, timestamp bất thường hoặc truy vấn qua nhiều partition, vẫn cần mô hình bảo đảm riêng.

### 8.2. Khi dùng CL yếu hoặc chuyển datacenter

~~~text
RF=3, các replica R1 R2 R3
t0: UPDATE (CL=ONE) -> R1 xác nhận
t1: SELECT (CL=ONE) -> đọc R2 chưa nhận ghi -> phiên bản cũ
t2: SELECT (CL=ONE) -> đọc R1 -> phiên bản mới
t3: SELECT (CL=ONE) -> đọc R3 đang trễ -> phiên bản cũ
~~~

Ví dụ này vi phạm cả RYW của phiên đã ghi và monotonic reads của phiên đọc `t2 → t3`. Tăng consistency level có thể tăng chi phí latency và giảm khả dụng khi không đủ replica; cần đánh giá SLA thay vì chọn mức cao nhất một cách máy móc.

### 8.3. Java Driver 4.x: consistency level đặt ở câu lệnh

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

import java.util.UUID;

public final class CassandraOrderReader {
    private final CqlSession session;

    public CassandraOrderReader(CqlSession session) {
        this.session = session;
    }

    public String readStatus(UUID tenantId, UUID orderId) {
        var stmt = SimpleStatement.builder(
                "SELECT status FROM orders_by_id " +
                "WHERE tenant_id = ? AND order_id = ?")
                .addPositionalValues(tenantId, orderId)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .build();

        Row row = session.execute(stmt).one();
        return row == null ? null : row.getString("status");
    }
}
~~~

Đoạn mã giả định bảng `orders_by_id` có primary key phù hợp, datacenter địa phương đã cấu hình và mức replication đáp ứng `LOCAL_QUORUM`. Đường **ghi liên quan cũng phải dùng mức consistency tương thích**; chỉ bật `LOCAL_QUORUM` ở một SELECT trong khi mọi writer còn dùng `ONE` không đủ để suy ra RYW theo công thức trên.

Đối với **conditional update/LWT**, Cassandra dùng cơ chế nhất quán tuần tự theo phạm vi được hỗ trợ (với `SERIAL`/`LOCAL_SERIAL` trong các thao tác phù hợp). Nó giúp bảo vệ điều kiện cạnh tranh của dữ liệu, nhưng không biến toàn bộ nhiều partition, Cassandra + Redis và các projection thành một giao dịch duy nhất. Nếu API cần monotonic reads qua những projection bất đồng bộ, vẫn cần version/checkpoint và đường đọc thích hợp.

## 9. Neo4j: bookmarks giữ quan hệ nhân quả giữa các session

Neo4j Java Driver sử dụng **bookmarks** để truyền ngữ cảnh nhân quả giữa những transaction/session, đặc biệt hữu ích khi cluster phục vụ đọc và ghi qua các thành viên khác nhau.

Tình huống:

1. Session ghi cập nhật `(:Order {id:"O-108"})` thành `PAID` và commit.
2. Session đọc mới được tạo để chạy query trên thành viên đọc.
3. Nếu session đọc được cấp **bookmark thích hợp** từ transaction trước, driver/cluster có thể chờ trạng thái đáp ứng quan hệ nhân quả trước khi thực hiện query; nếu không thể đáp ứng trong hạn, request cần xử lý lỗi.

### 9.1. Ví dụ Java Driver 5.x

~~~java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import java.util.Set;

import static org.neo4j.driver.Values.parameters;

public final class Neo4jCausalExample {
    private final Driver driver;

    public Neo4jCausalExample(Driver driver) {
        this.driver = driver;
    }

    public String writeThenRead(String orderId) {
        Set<Bookmark> bookmarks;

        try (Session writer = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            writer.executeWrite(tx -> {
                tx.run(
                    "MATCH (o:Order {id: $id}) " +
                    "SET o.status = 'PAID'",
                    parameters("id", orderId)
                ).consume();
                return null;
            });
            bookmarks = writer.lastBookmarks();
        }

        SessionConfig readConfig = SessionConfig.builder()
                .withDatabase("neo4j")
                .withDefaultAccessMode(AccessMode.READ)
                .withBookmarks(bookmarks)
                .build();

        try (Session reader = driver.session(readConfig)) {
            return reader.executeRead(tx -> tx.run(
                    "MATCH (o:Order {id: $id}) " +
                    "RETURN o.status AS status",
                    parameters("id", orderId)
            ).single().get("status").asString());
        }
    }
}
~~~

Đoạn mã tập trung vào bookmark, bỏ qua phần xác thực/quy tắc chuyển trạng thái để dễ quan sát. `Driver` được dùng chung trong ứng dụng; `Session` và transaction có phạm vi riêng. Managed transaction callback có thể được retry, nên tránh đưa tác dụng phụ bên ngoài Neo4j vào callback. Ví dụ cần xử lý node không tồn tại và timeout trong sản phẩm thực tế.

Nếu các session thuộc nhiều HTTP request hoặc nhiều instance Java, cần quản lý/lan truyền bookmark theo **đúng chuỗi nhân quả của người dùng hoặc tác vụ**. Neo4j Driver cũng cung cấp cách quản lý bookmark ở cấp ứng dụng; không lấy một bookmark của mọi tenant rồi ghép bừa nếu làm mất ranh giới sở hữu và gây phụ thuộc không cần thiết. Bookmarks chỉ tạo bảo đảm nhân quả trong phạm vi Neo4j mà chúng mô tả; chúng **không đồng bộ Cassandra hoặc Redis**.

### 9.2. Monotonic reads trên graph

Để một người dùng không đọc lùi giữa các session, cần giữ ngữ cảnh đã quan sát sau mỗi lần đọc/transaction tương ứng, hoặc sử dụng phiên bản/đường đọc ở tầng ứng dụng. Nếu chỉ truyền bookmark từ một lần **ghi** đã lâu, những lần đọc sau có thể quan sát dữ liệu mới hơn mà mốc cũ chưa đủ biểu diễn. Với một API đồ thị tổng hợp từ sự kiện MongoDB, bookmark của Neo4j cũng không cho biết projection đã xử lý đến `orderVersion=8` hay chưa: cần checkpoint/projection version tương ứng.

## 10. Khi nguồn gốc và projection nằm ở những kho khác nhau

Hãy xét hệ đơn hàng:

| Thành phần | Vai trò | Nội dung |
|---|---|---|
| MongoDB `orders` | Nguồn có thẩm quyền | `orderId, status, version`, transactional outbox |
| Redis `order:{id}` | Cache | Bản sao đơn hàng, TTL và version |
| Cassandra `orders_by_customer` | Projection | Danh sách đơn theo khách/thời gian |
| Neo4j `Customer-BOUGHT-Product` | Projection | Quan hệ mua hàng phát sinh từ sự kiện |

Sau khi MongoDB commit `OrderPaid(orderId=O-108, version=8)`, outbox relay và consumer có thể cần thời gian để cập nhật Cassandra và Neo4j. Không có một cấu hình consistency level đơn lẻ của Cassandra hoặc bookmark Neo4j nào có thể buộc cả hai đã nhận cùng sự kiện từ MongoDB.

### 10.1. Hai mức mốc thời gian khác nhau

Cần phân biệt:

- **Entity version:** phiên bản nghiệp vụ của một thực thể, ví dụ `orderVersion=8`.
- **Projection checkpoint/offset:** mốc sự kiện mà một consumer đã xử lý hoàn tất theo stream/partition thích hợp, ví dụ `processedOffset=12045`.

Một projection lưu `orderVersion=8` trên bản ghi `O-108` có thể đủ để kiểm tra lượt đọc **chi tiết đơn đó**. Nhưng với truy vấn “mọi đơn thanh toán trong tuần này”, chỉ kiểm tra từng đơn được trả về sẽ **không phát hiện các đơn bị thiếu vì event chưa tới**. Cần cơ chế chứng minh projection đã xử lý đến mốc sự kiện bao phủ truy vấn, hoặc dùng đường đọc từ nguồn có thể đáp ứng nghiệp vụ.

Checkpoint cũng không tự bảo đảm độ đúng nếu consumer đánh dấu đã xử lý trước khi cập nhật dữ liệu. Phải thiết kế xử lý idempotent, thứ tự commit và recovery rõ ràng.

### 10.2. Chiến lược chọn đường đọc

| Nhu cầu | Phương án | Đánh đổi |
|---|---|---|
| Người dùng vừa sửa hồ sơ và tải lại | Đọc gốc hoặc cache version-aware với `minVersion` từ lần ghi | Tăng tải gốc hoặc cần quản lý ngữ cảnh phiên |
| Xem đơn vừa thanh toán trong lịch sử theo khách | Chờ projection tới checkpoint cần thiết, hoặc trả chi tiết từ gốc | Có độ trễ/timeout; fallback truy vấn danh sách có thể tốn tài nguyên |
| Feed/analytics cho phép trễ | Đọc projection/cache và ghi rõ độ mới | Phản hồi nhanh, nhưng không nên hứa RYW tức thời |
| Đọc graph sau khi tạo quan hệ trực tiếp trong Neo4j | Truyền bookmark/causal context | Phụ thuộc thành viên cluster bắt kịp mốc nhân quả |
| Đọc Cassandra theo key sau ghi | Chọn read/write CL có quorum giao nhau và kiểm soát xung đột | Chi phí latency/khả dụng và ràng buộc datacenter |
| API phải giữ monotonic reads giữa nhiều instance | Lưu `lastSeenVersion`/token phiên và kiểm tra trước khi trả | Cần trạng thái hoặc token tin cậy, xử lý nhiều thiết bị/tab |

### 10.3. Không mặc định “read primary” giải quyết mọi điều

Đọc đúng MongoDB primary có thể giải quyết nhiều trường hợp đọc replica trễ, nhưng **không tự giải quyết**: Redis trả bản cũ; dữ liệu dẫn xuất chưa cập nhật; HTTP response ghi bị mất; giao dịch khác cập nhật sau đó; hoặc một API đang phục vụ từ tài khoản/tenant khác. Luôn xác định cụ thể **dữ liệu nào là nguồn có thẩm quyền cho lời hứa nào**.

## 11. Phiên là gì khi người dùng có nhiều tab và thiết bị?

“Session” trong lý thuyết nhất quán có thể được ứng dụng định nghĩa theo một trong nhiều phạm vi:

- **Một chuỗi thao tác Java trong cùng service call:** dễ truyền cùng đối tượng database session hoặc context.
- **Một HTTP session/người dùng trong một tab:** cần lưu mốc ở server hoặc token qua nhiều HTTP request.
- **Nhiều tab của cùng người dùng:** muốn chung watermark phải có cơ chế chia sẻ/nghiệm thu cập nhật giữa tab hoặc tại server.
- **Nhiều thiết bị:** muốn tất cả thiết bị của người dùng đọc đơn điệu cần trạng thái quan sát được đồng bộ theo tài khoản; chi phí và semantics khác với mỗi thiết bị giữ session riêng.

Không nên mặc nhiên coi một TCP connection, một Java thread hoặc một Redis session ID là “phiên nhất quán của người dùng”. HTTP load balancer có thể đưa hai request liên tiếp tới các instance khác nhau; driver có thể dùng nhiều kết nối vật lý cho một client.

### 11.1. Lưu và truyền ngữ cảnh an toàn

Một thiết kế minh họa:

~~~text
ConsistencyContext:
  principal: authenticated-user-U19
  scope: orders
  lastSeen:
    O-108: 8
    O-115: 3
  maxAge: policy-defined
~~~

Nếu client mang token, token phải được **xác thực tính toàn vẹn, giới hạn phạm vi và kích thước**, gắn đúng người dùng/tenant và có chính sách hết hạn. Không cho client tự khai một version tùy ý rồi dùng nó để vượt quyền truy cập. Nếu giữ state ở server, cần xác định retention, đồng bộ giữa node và cách gộp mốc khi có nhiều request song song.

Với cùng entity, hai response đồng thời có version 9 và 10, mốc phiên phải được gộp bằng **max theo trật tự version hợp lệ**, không để response version 9 đến muộn ghi đè `lastSeenVersion=10`. Nếu version là UUID ngẫu nhiên hoặc timestamp không đáng tin, phép `max` này không có nghĩa; cần một định danh có thứ tự do nguồn có thẩm quyền cấp.

### 11.2. Xóa dữ liệu và thay đổi quyền

Đơn hàng bị xóa ở version 11 có thể trả `404`; response này vẫn phải được phân biệt với `404` từ replica cũ chưa từng thấy đơn. Dùng tombstone/version hoặc trạng thái “deleted” có phạm vi theo chính sách lưu giữ. Đừng làm lộ dữ liệu cho người đã mất quyền chỉ vì cache chứa bản mới hơn: **authorization phải được đánh giá theo hợp đồng quyền hiện tại**, độc lập với logic version.

## 12. Khi không đáp ứng được mốc nhất quán thì trả gì?

Không có giải pháp nào luôn vừa đáp ứng read barrier, vừa có latency thấp, vừa vẫn trả dữ liệu khi mọi bản sao cần thiết đều không sẵn sàng. Khi mạng bị chia cắt hoặc projection chậm, phải chọn hành vi theo nghiệp vụ:

| Chính sách | Khi không đọc đủ mới | Trường hợp phù hợp |
|---|---|---|
| **Wait bounded** | Chờ bản sao/projection tới mốc với timeout tổng | API có ngân sách chờ vài trăm ms/giây được công bố |
| **Fallback to source** | Bỏ cache, đọc nguồn có thẩm quyền | Chi tiết đơn/hồ sơ vừa cập nhật và nguồn hỗ trợ truy vấn |
| **Return not ready** | Trả `202`/mã trạng thái nghiệp vụ “đang đồng bộ”, kèm ID tra cứu nếu phù hợp | Tác vụ được xử lý bất đồng bộ |
| **Fail closed** | Trả lỗi tạm thời (`503` hoặc mã ứng dụng) thay vì phục vụ bản cũ | Quyết định thanh toán, quyền, tồn kho hoặc trạng thái quan trọng |
| **Serve stale explicitly** | Trả bản cũ kèm nhãn thời điểm/phiên bản, chỉ khi người dùng và nghiệp vụ chấp nhận | Báo cáo, feed hoặc dashboard gần thời gian thực |

**Không được ngầm hứa read-your-writes rồi âm thầm dùng “serve stale” để tối ưu latency.** Nếu API cho phép stale, hãy mô tả rõ đó là loại endpoint nào, stale tối đa bao lâu nếu có thể đo và fallback ra sao.

Phải dùng **deadline chung** cho đường cache → projection → source. Ba bước mỗi bước timeout 3 giây có thể khiến request chậm tới 9 giây dù SLA cho phép 2 giây. Retry có backoff và giới hạn tổng số lần; khi source không khả dụng thì không quay vòng retry vô hạn.

## 13. Kiểm thử đúng RYW và monotonic reads

### 13.1. Ma trận test theo timeline

| Test | Trình tự thao tác | Kết quả kỳ vọng |
|---|---|---|
| RYW cơ bản | Ghi version 8 thành công → cùng phiên đọc lại | Không trả version dưới 8 |
| Monotonic read-only | Đọc version 8 → đổi route/replica → đọc tiếp | Không trả version dưới 8 |
| Cập nhật do người khác | Phiên A đọc version 9 của B → A đọc lần nữa | Không lùi dưới 9 |
| Cache miss cũ ghi đè | Loader A đọc version 7 → B commit version 8 + invalidation → A ghi cache | B không được thấy version 7 sau khi ghi của mình |
| Projection lag | MongoDB commit 8, Cassandra projection còn 7 | Read barrier chờ/fallback/trả lỗi theo hợp đồng, không trả 7 |
| Neo4j bookmark | Commit write → truyền bookmark vào read session khác | Read không đi trước mốc nhân quả; timeout được xử lý rõ |
| Cassandra đọc yếu | Write CL ONE, read CL ONE từ replica khác | Test có thể thấy dữ liệu cũ, xác minh đây không phải cấu hình đáp ứng RYW |
| Cassandra quorum | RF3 cùng DC, write/read LOCAL_QUORUM, không có conflict | Đọc sau ghi được xác nhận theo bảo đảm phù hợp |
| Hai request song song | Response version 10 tới trước version 9 | Watermark cuối không giảm xuống 9 |
| Xóa dữ liệu | Đọc version 10 → xóa version 11 → đọc từ replica cũ | Không phục hồi bản version 10 như dữ liệu hiện hành |
| Mất ngữ cảnh qua instance | Ghi tại instance A → GET tại instance B | B vẫn thực thi minVersion/bookmark tương ứng |
| Source unavailable | Projection dưới minVersion, source lỗi | API từ chối bản cũ theo policy được công bố |

### 13.2. Tại sao test đơn luồng không đủ?

Nếu chỉ chạy một request trên một database node, mọi lần đọc có thể đi qua cùng một kết nối và luôn mới, che giấu race. Cần mô phỏng **replica lag, route switching, cache stampede, failover, outbox backlog, checkpoint trễ và nhiều response đến đảo thứ tự**.

Trong integration test có thể ghi một revision tăng dần cho từng entity rồi ghi lại mọi response trong một phiên:

~~~text
session U19, order O-108:
  write ACK -> version=8
  read      -> version=8
  read      -> version=9
  read      -> version=9
  read      -> version=10
  read      -> version=8  <-- VI PHẠM monotonic reads
~~~

Tuy nhiên, “version tăng” phải theo **quy tắc của nguồn dữ liệu**; nếu hệ dùng timestamp last-write-wins có clock skew hoặc hai writer cấp cùng số version, việc kiểm tra số học không đủ để suy ra tính nhân quả. Trong các bài test cần xác minh cả quy tắc cấp revision.

### 13.3. Chỉ số và cảnh báo

Theo dõi ít nhất:

- **RYW violation rate:** số response thấp hơn version do chính phiên vừa ghi được xác nhận.
- **Monotonic regression rate:** số response có revision thấp hơn watermark phiên đã quan sát.
- **Replica lag / projection lag:** thời gian và độ chênh offset/version giữa nguồn và bản sao.
- **Read barrier fallback rate:** số lần từ cache/projection chuyển về nguồn do bản cũ.
- **Wait-time và timeout p95/p99:** chi phí giữ lời hứa về độ mới.
- **Cache stale hit rate:** số lần cache có giá trị nhưng không đáp ứng minVersion.
- **Unknown-write-outcome rate:** số lần client không thể xác nhận kết quả commit để cập nhật watermark an toàn.

Metric nên gắn loại đường đọc, datacenter, projection và phiên bản schema (trong phạm vi không lộ dữ liệu nhạy cảm). Tỷ lệ cache hit cao hoặc latency trung bình thấp **không chứng minh** đã đáp ứng hai bảo đảm này.

## 14. Bài tập tình huống có lời giải

### Tình huống A — Vừa lưu hồ sơ nhưng vẫn thấy tên cũ

Người dùng đổi tên hiển thị trong MongoDB, API trả `200`, nhưng trang hồ sơ lấy từ Redis vẫn hiển thị tên cũ trong 20 giây. Cần sửa như thế nào để đáp ứng RYW?

**Gợi ý:** Sau ghi, trả phiên bản mới và đưa vào ngữ cảnh phiên; endpoint hồ sơ phải so version của cache với `minVersion` và đọc nguồn hoặc chờ làm mới nếu cache chưa đủ mới. Xóa cache/TTL là tối ưu phụ trợ, chưa phải bảo đảm nếu vẫn có race ghi lại cache cũ.

### Tình huống B — Phiên chỉ đọc thấy đơn hàng quay về quá khứ

Người dùng B thấy `PAID/version=8` trên màn hình lịch sử, chuyển trang thì thấy `PENDING/version=7`. B chưa từng ghi đơn đó. Đây là vi phạm nào?

**Gợi ý:** **Monotonic reads**. Phiên chỉ đọc đã quan sát version 8 nên các lần đọc sau của cùng entity không được trả bản cũ hơn. Không thể kiểm tra trường hợp này chỉ bằng cách nhớ “lần ghi gần nhất của B”.

### Tình huống C — Cassandra với RF=3

Ở một datacenter, RF=3. Lệnh ghi dùng `LOCAL_QUORUM` và các lệnh đọc sau đó dùng `ONE`. Có thể kết luận đã đảm bảo RYW chưa?

**Gợi ý:** Không từ công thức chồng lấn: `W=2` và `R=1` có thể không giao nhau (`2+1=3`, không lớn hơn 3). Đọc có thể hỏi replica chưa có dữ liệu. Với `R=2`, điều kiện chồng lấn được đáp ứng trong phạm vi RF/DC giả định, nhưng vẫn cần xét ghi đồng thời, timestamp và cách chọn mức consistency của mọi thao tác.

### Tình huống D — Neo4j và MongoDB

MongoDB vừa commit `OrderPaid(version=8)`. API truy vấn Neo4j qua một session có bookmark mới nhất của Neo4j. Liệu bookmark đó bảo đảm đã có cạnh `BOUGHT` của đơn hàng chưa?

**Gợi ý:** Chưa. Bookmark Neo4j chỉ thể hiện tiến độ nhân quả của các transaction Neo4j liên quan, không cho biết consumer đã nhận và xử lý sự kiện MongoDB `version=8`. Cần checkpoint/định danh event và read barrier của projection hoặc đường đọc từ nguồn.

### Tình huống E — Hai tab và thứ tự response đảo chiều

Tab 1 đọc version 10, tab 2 đọc version 9; response của tab 2 đến sau và server lưu `lastSeenVersion=9`. Lỗi là gì?

**Gợi ý:** Server cập nhật watermark theo “response cuối đến” thay vì **max revision đã quan sát** trong phạm vi phiên chia sẻ. Cần merge trạng thái phiên đơn điệu; đồng thời xác định hai tab có thực sự chung một phiên bảo đảm hay không.

### Tình huống F — Dashboard chấp nhận trễ

Một dashboard phân tích chấp nhận dữ liệu trễ 60 giây. Có nhất thiết mọi truy vấn dùng read barrier đến phiên bản mới nhất không?

**Gợi ý:** Không. Hợp đồng có thể nêu “near real-time, dữ liệu có thể trễ”, có timestamp/checkpoint độ mới và đường đọc projection tối ưu. RYW/monotonic reads nên được áp dụng ở những endpoint có cam kết tương ứng; tránh áp chi phí nhất quán không cần thiết cho mọi phép phân tích.

## 15. Checklist triển khai và ghi nhớ

Trước khi tuyên bố một API có RYW hoặc monotonic reads, hãy trả lời:

1. **Phiên quan sát kéo dài tới đâu?** Một method, nhiều HTTP request, một tab hay nhiều thiết bị?
2. **Lần ghi thành công được xác nhận ở mức nào?** Có thể phân biệt commit đã rõ với timeout/unknown outcome không?
3. **Mốc nào có thứ tự hợp lệ?** MongoDB document version, Cassandra entity version, Neo4j bookmark hay projection checkpoint?
4. **Đường đọc nào cần giữ lời hứa?** MongoDB/Redis/Cassandra/Neo4j có thể trả dữ liệu cũ tại đâu?
5. **Nếu bản sao dưới mốc yêu cầu?** Chờ bao lâu, đọc nguồn nào, hay trả lỗi ra sao?
6. **Ngữ cảnh có đi qua load balancer và các request?** Có ngăn mốc bị ghi lùi bởi response đến muộn không?
7. **Projection trả danh sách có đủ bằng chứng đồng bộ chưa?** Chỉ có version trên những hàng được trả về có thể chưa đủ.
8. **Có kiểm thử chuyển replica, failover, cache race, consumer lag không?** Nếu chưa, bài test thường không chứng minh điều mong đợi.

**Kết luận:** RYW bảo vệ điều phiên đã **ghi**; monotonic reads bảo vệ điều phiên đã **quan sát**. Cả hai là lời hứa ở **đường đi dữ liệu và phạm vi phiên**, không phải thuộc tính tự động của một driver Java. MongoDB có causal session, Cassandra có consistency level theo truy vấn, Neo4j có bookmark và Redis có lựa chọn tuyến đọc/cache; khi kết hợp nhiều kho, ứng dụng phải bổ sung ngữ cảnh phiên, phiên bản, checkpoint và read barrier để không trả một trạng thái cũ hơn mức đã cam kết.
