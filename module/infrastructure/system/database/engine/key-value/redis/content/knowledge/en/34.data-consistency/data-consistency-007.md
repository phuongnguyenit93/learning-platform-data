# Đảm bảo đọc sau ghi và giới hạn đọc replica trong Redis

## 1. Đặt bài toán: ghi thành công nhưng đọc lại dữ liệu cũ

Giả sử ứng dụng Java có Redis primary và hai replica. Người dùng cập nhật giỏ hàng từ 2 lên 3 món. Redis primary xác nhận thao tác ghi, nhưng lượt đọc kế tiếp được Java client gửi đến replica chưa nhận xong bản cập nhật. Ứng dụng trả giỏ hàng vẫn có 2 món. Cả hai lệnh Redis đều có thể đã thực thi thành công tại endpoint tương ứng; lỗi nằm ở **giả định về tính nhất quán giữa các bản sao**.

Một yêu cầu quen thuộc là **read-your-writes (RYW, đọc thấy các ghi của chính mình)**: sau khi người dùng hoặc một phiên làm việc ghi một giá trị thành công, các lượt đọc sau trong phạm vi phiên đó phải quan sát được trạng thái ít nhất mới bằng thao tác vừa ghi. Đây là một trong các bảo đảm nhất quán theo phiên; nó không tự suy ra từ việc hệ thống có replica hoặc từ độ trễ trung bình rất thấp.

Bài thuộc chủ đề **Nhất quán dữ liệu** của module Redis. Nội dung áp dụng cho Redis String, Hash, Set, Sorted Set, Streams; TTL, replication, Cluster, Sentinel, ứng dụng Java và cách chẩn đoán độ trễ. Trọng tâm là phân biệt một lời hứa đúng trong một điều kiện cụ thể với một lời hứa vượt quá khả năng của hệ thống.

Mục tiêu học tập:

1. Mô tả chính xác RYW, phạm vi của phiên và các điều kiện khiến đọc replica trả giá trị cũ.
2. Chọn đường đọc primary, đọc replica có kiểm tra phiên bản hoặc giới hạn độ cũ theo yêu cầu nghiệp vụ.
3. Giải thích **WAIT** giúp gì, không giúp gì và vì sao nó không thay thế kiểm tra dữ liệu hoặc cam kết bền vững.
4. Thiết kế Java client routing, consistency token, retry, timeout và fallback qua Redis Sentinel/Cluster.
5. Đặt tiêu chí đo replica lag, kiểm thử lỗi và diễn tập failover để xác nhận hợp đồng đọc sau ghi.

## 2. Những cam kết nhất quán cần phân biệt

### 2.1. Read-your-writes không giống mọi lượt đọc đều thấy dữ liệu mới nhất

Các khái niệm cần giữ riêng:

| Khái niệm | Ý nghĩa | Câu hỏi kiểm thử |
|---|---|---|
| **Read-your-writes** | Một phiên không đọc thấy trạng thái cũ hơn ghi thành công trước đó của chính phiên ấy | Sau khi tôi sửa tên, chính tôi đọc lại có thấy tên mới không? |
| **Monotonic reads** | Một phiên không quan sát phiên bản dữ liệu lùi về quá khứ sau khi đã thấy phiên bản mới hơn | Tôi đã thấy version 10, lượt sau có được trả version 9 không? |
| **Read-after-write trên phạm vi toàn hệ thống** | Lượt đọc bắt đầu sau một ghi đã hoàn tất được kỳ vọng thấy ghi đó, bất kể client nào, theo hợp đồng đã định | Client B có thấy cập nhật của client A sau khi A nhận ACK không? |
| **Eventual consistency** | Nếu dừng cập nhật và đồng bộ hoạt động, các bản sao dần hội tụ | Replica có cuối cùng nhận được trạng thái mới không? |
| **Bounded staleness** | Dữ liệu được phép cũ trong một giới hạn đo lường và kiểm chứng | Có thể chấp nhận thông tin cũ không quá 2 giây không? |
| **Durability** | Ghi đã xác nhận tồn tại sau các loại sự cố được xác định | Primary mất điện ngay sau ACK thì ghi còn không? |
| **Atomicity** | Một nhóm thay đổi được quan sát như một đơn vị trong phạm vi được bảo đảm | Đọc giỏ hàng có thấy nửa phiên bản cũ và nửa mới không? |

**RYW là thuộc tính của cả giao thức ứng dụng, bao gồm nơi gửi đọc, nơi gửi ghi và thông tin phiên.** Việc đọc lại từ primary là một cách thường dùng để đạt RYW trong vận hành bình thường, nhưng muốn tuyên bố bảo đảm tuyệt đối vẫn phải chỉ rõ giới hạn lỗi mạng, chuyển primary, mất ghi khi failover và thay đổi đồng thời.

### 2.2. Phạm vi của phiên là gì?

Một phiên có thể là:

- Một kết nối TCP tới Redis, nơi các command được gửi tuần tự.
- Một request HTTP theo sau request cập nhật của cùng người dùng.
- Một chuỗi request từ ứng dụng di động, có thể đi qua nhiều Java service instance.
- Một chuỗi hoạt động trên nhiều thiết bị cùng một tài khoản.

Không thể mặc định “cùng session người dùng” đồng nghĩa “cùng kết nối Redis”. Load balancer có thể đưa các request vào hai instance Java khác nhau, mỗi instance có connection pool và read preference riêng. Nếu RYW phải được giữ xuyên request/instance, ứng dụng cần **quy tắc routing hoặc mang theo dấu mốc phiên bản**.

### 2.3. Điều gì được coi là ghi thành công?

Trước khi kiểm thử RYW, phải xác định mốc **ACK**. Ví dụ:

- SET trả OK từ primary: primary đã xử lý lệnh theo giao thức Redis. Điều đó chưa đủ để khẳng định replica đã nhận hoặc dữ liệu đã an toàn trước mọi failover.
- DB transaction COMMIT rồi phát invalidation Redis: DB có thể là nguồn chuẩn, nhưng cache trên Redis primary vẫn có thể còn cũ đến khi cập nhật.
- XADD vào Stream: event đã được primary chấp nhận, nhưng consumer chưa nhất thiết xử lý và XACK.
- Java nhận timeout sau SET: không thể tự kết luận ghi đã thất bại, vì Redis có thể đã thực thi trước khi phản hồi bị mất.

Khi nguồn chuẩn nằm ngoài Redis, “đọc Redis primary sau khi ghi DB” không tự bảo đảm thấy bản cập nhật DB. Cần phân biệt **độ trễ replication bên trong Redis** và **độ trễ đồng bộ từ nguồn dữ liệu khác vào Redis**.

## 3. Redis replication tạo ra cửa sổ đọc cũ như thế nào?

Trong Redis replication thông thường, primary gửi dòng thay đổi đến replica. Quá trình này **bất đồng bộ**: primary có thể trả lời thành công cho client trước khi replica nhận và áp dụng tất cả thay đổi.

~~~mermaid
sequenceDiagram
    participant U as Java client
    participant P as Redis primary
    participant R as Redis replica
    U->>P: SET cart:42 {"items":3}
    P-->>U: OK
    Note over P,R: Replica chưa nhận kịp lệnh ghi
    U->>R: GET cart:42
    R-->>U: {"items":2}
    P-->>R: Đồng bộ thay đổi
    U->>R: GET cart:42
    R-->>U: {"items":3}
~~~

Đây là một tình huống bình thường của replica đọc bất đồng bộ. Chỉ vì đa số lần lag vài mili giây không có nghĩa lag có giới hạn trên được bảo đảm trong mọi điều kiện. Khi CPU quá tải, mạng lỗi, quá trình resync, failover hoặc backlog lớn, độ trễ có thể dài hơn nhiều.

### 3.1. Replica có thể lệch vì những lý do nào?

| Nguyên nhân | Biểu hiện | Hướng kiểm tra |
|---|---|---|
| Replication lag | Replica chưa thấy ghi gần nhất | INFO replication trên primary và replica, đo phiên bản đọc được |
| Kết nối replication gián đoạn | Replica vẫn trả bản dữ liệu trước khi mất liên lạc trong cấu hình cho phép | master_link_status, tuổi lần giao tiếp, chính sách phục vụ dữ liệu stale |
| Full resynchronization | Replica cần nạp lại dữ liệu; khả năng phục vụ đọc phụ thuộc trạng thái và cấu hình | master_sync_in_progress, log/sự kiện resync, thông số môi trường |
| Replication / CPU / mạng quá tải | Độ trễ từ primary tới replica tăng | Băng thông, event loop latency, số lệnh, chênh lệch offset trong cùng lineage |
| Client định tuyến sai | Java client đọc replica không mong muốn hoặc primary cũ | Topology discovery, read preference, endpoint, connection pool |
| TTL / eviction | Key biến mất dù cập nhật đã được nhận | PTTL, expired_keys, evicted_keys, chính sách memory |
| Cache invalidation trễ | Redis primary cũng chứa dữ liệu cũ so với DB gốc | Outbox/CDC lag, version DB và key cache |

**Lag là một chỉ số vận hành, không phải một bằng chứng độc lập về tính nhất quán theo phiên.** Giá trị replication offset chỉ có nghĩa khi so các node trong cùng nhánh replication và phù hợp thời điểm thu thập; offset không phải phiên bản nghiệp vụ xuyên failover hoặc xuyên nhiều shard.

### 3.2. Nếu đọc từ các replica khác nhau

Một client có thể đọc phiên bản 20 từ replica A rồi đọc phiên bản 18 từ replica B chậm hơn. Khi đó **monotonic reads** cũng bị phá vỡ, dù không có ghi mới từ phía client.

Đây là lý do thuật toán chọn replica “chọn một node ngẫu nhiên cho mỗi request” chỉ thích hợp nếu hệ thống chấp nhận trả kết quả cũ và kết quả có thể lùi phiên bản. Nếu muốn giữ monotonic reads/RYW, client phải kiểm phiên bản tối thiểu cần thấy hoặc quay về một đường đọc có thẩm quyền.

## 4. Xác định nhu cầu nhất quán theo nghiệp vụ

Không phải mọi dữ liệu Redis cần đọc từ primary; đọc replica có ích khi muốn tăng khả năng phục vụ các truy vấn đọc.

| Dữ liệu / tác vụ | Nhu cầu sau ghi | Đường đọc gợi ý |
|---|---|---|
| Session vừa đăng nhập hoặc vừa thu hồi | Tránh đọc trạng thái cũ gây đăng nhập sai hoặc bỏ qua thu hồi | Đọc từ nguồn trạng thái có thẩm quyền với cơ chế bảo đảm phù hợp |
| Giỏ hàng vừa được người dùng sửa | Người dùng cần thấy thay đổi của mình ngay | Primary hoặc replica có kiểm phiên bản và fallback |
| Giá hiển thị trên trang danh mục | Có thể chấp nhận độ cũ ngắn theo SLO | Replica hoặc cache theo TTL/invalidation |
| Giá xác nhận lúc thanh toán | Phải phù hợp nguồn giao dịch có thẩm quyền | Truy vấn nguồn chuẩn hoặc giao thức kiểm chứng đúng tại bước commit |
| Thống kê lượt xem | Có thể chấp nhận lag | Replica và bảng tổng hợp có quy tắc độ cũ |
| Bảng xếp hạng realtime | Tùy mức chấp nhận hiển thị chậm | Primary nếu cần thấy điểm mới ngay, replica nếu được phép stale |
| Bộ đếm hạn mức chống abuse | Quyết định cấp quyền cần đồng bộ theo nơi có thẩm quyền | Thao tác ở primary/nguồn quản lý quota, cân nhắc failover và idempotency |
| Redis Stream consumer group | XREADGROUP/XACK là thao tác trạng thái/ghi | Thực hiện trên primary theo topology và vai trò command |

Cách diễn đạt tốt trong tài liệu yêu cầu là: “Sau khi API cập nhật giỏ hàng trả 200 với version 37, cùng user trong 10 phút tiếp theo không được nhận bản giỏ có version nhỏ hơn 37; nếu replica chậm thì đọc nguồn chuẩn”. Lời hứa này có thể kiểm thử. Câu “Redis replica đồng bộ nhanh nên không có vấn đề” không đủ.

## 5. Phương án A: đọc primary cho thao tác cần RYW

### 5.1. Cách hoạt động

Cách đơn giản và ít thành phần nhất là mọi ghi gửi primary, rồi các lượt đọc cần RYW cũng gửi **primary đang sở hữu key/shard**.

~~~mermaid
flowchart LR
    C[Java client] -->|Ghi| P[(Redis primary)]
    C -->|Đọc cần RYW| P
    C -->|Đọc được phép stale| R[(Redis replica)]
    P -->|Replication bất đồng bộ| R
~~~

Ví dụ dùng Redis CLI với một endpoint primary:

~~~text
127.0.0.1:6379> HSET cart:42 items 3 version 18
(integer) 2
127.0.0.1:6379> HGETALL cart:42
1) "items"
2) "3"
3) "version"
4) "18"
~~~

Giả sử không có writer khác cập nhật key giữa hai lệnh, primary không đổi và không có sự cố mất dữ liệu, lượt đọc sau khi HSET hoàn tất sẽ thấy ảnh hưởng của HSET. Đối với nhiều trường trong một Hash, HSET với nhiều cặp field/value là một lệnh nguyên tử trên Redis server.

Nhưng “đọc primary” chưa giải quyết mọi vấn đề:

- Nếu sau HSET có writer khác cập nhật phiên bản 19, lượt đọc có thể trả version 19; RYW thường chấp nhận **mới hơn**.
- Nếu key hết TTL, bị eviction hoặc được lệnh khác xóa, key có thể không còn tồn tại; cần tách các hành vi này khỏi replication lag.
- Nếu primary failover và ghi đã xác nhận chưa tới replica được promote, một lần đọc từ primary mới có thể không thấy ghi cũ.
- Nếu dữ liệu Redis chỉ là cache của DB, Redis primary có thể chưa cập nhật sau DB COMMIT.

Vì thế, đây là phương án thực dụng cho **RYW trong điều kiện bình thường**, còn cam kết qua các loại sự cố cần được thiết kế riêng.

### 5.2. Đọc primary trong khoảng sau ghi

Một cách tối ưu chi phí là chỉ đọc primary cho người dùng vừa ghi, còn request đọc thông thường vẫn có thể sử dụng replica.

Ví dụ hệ thống quy định sau cập nhật:

1. API ghi vào primary, nhận ACK và trả response.
2. Client lưu trạng thái “vừa ghi” gắn với phiên/đối tượng.
3. Các lượt đọc kế tiếp của phiên trong một khoảng chuyển sang primary.
4. Sau khoảng đó, client trở về chế độ đọc replica.

Cách này có thể giảm tỷ lệ đọc primary, nhưng **khoảng 2 giây hay 10 giây không tạo bảo đảm RYW tuyệt đối**: replica có thể lag lâu hơn. Chỉ dùng nếu yêu cầu thực tế là “ưu tiên đọc mới trong khoảng thời gian thường gặp”, hoặc có cơ chế kiểm phiên bản sau khi hết khoảng để không trả lại bản cũ.

Giải pháp mạnh hơn là lưu **version tối thiểu phải thấy**, thay vì chỉ lưu thời gian gần nhất ghi.

### 5.3. Ranh giới của request và connection pool

Trong Java, một request có thể lấy kết nối ghi từ pool A rồi lấy kết nối đọc từ pool B. Nếu pool B cấu hình đọc replica, request kế tiếp vẫn có thể trả dữ liệu cũ dù cùng user.

Cần quản lý read preference ở tầng API hay data access và đặt rõ:

- **writeClient:** chỉ gửi ghi tới primary.
- **consistentReadClient:** đọc từ primary trong phạm vi yêu cầu.
- **staleAllowedReadClient:** đọc từ replica khi policy cho phép.
- **routing context / minVersion:** thông tin phiên dùng để chọn cách đọc, phải chuyển qua service boundary nếu request đi qua nhiều microservice.

Đừng gắn việc cần RYW vào thread-local của một tiến trình Java nếu request khác có thể đến tiến trình khác và không mang theo trạng thái cần thiết.

## 6. Phương án B: dùng phiên bản dữ liệu để kiểm replica

Đọc primary cho mọi lần truy vấn có thể tạo tải cao hoặc giảm lợi ích scale-out đọc. Khi cần tận dụng replica mà vẫn giữ read-your-writes, mô hình hữu ích là **consistency token chứa phiên bản tối thiểu cần quan sát**.

### 6.1. Phiên bản nào đáng tin?

Ví dụ một sản phẩm có các lần cập nhật:

~~~text
Product 42:
    version 17 -> price 120000
    version 18 -> price 125000
    version 19 -> price 130000
~~~

Ứng dụng gán **version 18** trong response cập nhật. Lượt đọc sau mang token “minVersion = 18”. Replica chỉ được trả dữ liệu khi phiên bản nó đọc được **>= 18** theo đúng thứ tự nghiệp vụ đã định; nếu chỉ có 17 thì phải fallback tới nguồn tin cậy hơn.

Version phải có nguồn sinh đáng tin:

- Nếu DB quan hệ là nguồn chuẩn: tạo version trong DB transaction hoặc optimistic locking.
- Nếu Redis là nguồn chuẩn: thay đổi dữ liệu và version cần được thực thi nguyên tử theo key; đánh giá lại khi failover làm mất ghi.
- Nếu ghi dưới dạng log: version/sequence phải theo thứ tự từng aggregate trong log có thẩm quyền.

Không chọn timestamp do thiết bị người dùng cấp làm version vì đồng hồ lệch và sự kiện có thể đến sai thứ tự. Không so version của hai aggregate khác nhau như thể chúng nằm trên một đồng hồ logic chung.

### 6.2. Cấu trúc dữ liệu

Có thể lưu chung dữ liệu và version trong Hash:

~~~redis
HSET cart:42 items 3 version 18
HGETALL cart:42
~~~

Hoặc String chứa JSON có cả dữ liệu và version:

~~~redis
SET cart:42 "{\"items\":3,\"version\":18}" EX 900
GET cart:42
~~~

Đọc phiên bản và payload bằng **một snapshot logic phù hợp** giúp tránh trạng thái nửa cũ nửa mới. Một lần HGETALL cho Hash trả toàn bộ field được đọc trong một command Redis. Nếu dùng hai lệnh HGET version rồi HGET payload ở hai thời điểm khác nhau và writer xen vào, có thể kiểm version mới nhưng nhận giá trị cũ hoặc ngược lại. Việc ghi nhiều field trong một HSET giúp chúng cập nhật cùng thời điểm; nếu nghiệp vụ ghi nhiều key, cần cách bảo đảm rộng hơn.

### 6.3. Quy trình kiểm phiên bản

~~~mermaid
flowchart TD
    A[Read với minVersion của phiên] --> B[Đọc entry trên replica]
    B --> C{Entry tồn tại và version >= minVersion?}
    C -->|Có| D[Trả dữ liệu replica]
    C -->|Không| E[Fallback nguồn đọc đáng tin]
    E --> F{Thỏa minVersion?}
    F -->|Có| G[Trả dữ liệu + cập nhật token]
    F -->|Không| H[Không xác nhận RYW, trả lỗi kiểm soát hoặc đợi theo deadline]
~~~

Cần phân biệt **key không tồn tại hợp lệ** với **replica chưa nhận key mới**. Nếu write vừa tạo một cart mới, replica có thể trả nil vì chưa đồng bộ; không được coi nil là bằng chứng cart bị xóa. Với thao tác delete, cần một **tombstone/version xóa** hoặc logic xác nhận xóa tại nguồn có thẩm quyền để tránh một replica còn giá trị cũ tiếp tục trả “có dữ liệu”.

### 6.4. Java pseudocode: trả kết quả có phiên bản tối thiểu

~~~java
// Giả mã adapter, không phụ thuộc một phiên bản Lettuce/Jedis cụ thể.
record VersionedCart(long cartId, long version, int items) {}

VersionedCart readWithMinVersion(long cartId, long minVersion) {
    VersionedCart fromReplica = replicaReader.getCart(cartId);

    if (fromReplica != null && fromReplica.version() >= minVersion) {
        return fromReplica;
    }

    metrics.increment("redis_replica_ryw_fallback");
    VersionedCart fromPrimary = primaryReader.getCart(cartId);

    if (fromPrimary != null && fromPrimary.version() >= minVersion) {
        return fromPrimary;
    }

    // Có thể do failover mất ghi, key hết hạn, lỗi đồng bộ
    // hoặc minVersion không thuộc lineage / nguồn đang đọc.
    throw new ConsistencyUnavailableException(
        "No readable copy satisfies requested version"
    );
}
~~~

Trong hệ thống thật, nên có timeout/deadline, circuit breaker, cách định danh object/tenant, metadata của xóa, kiểm lỗi serializing và log phục vụ điều tra. Không nên thử mãi vô hạn nếu replica không thể bắt kịp.

Nếu vừa tạo cart thành công với version 18 nhưng primary mới sau failover chỉ có version 17, fallback primary **không thể tự tạo lại ghi bị mất**. API phải xử lý như một sự cố cam kết dữ liệu, không được âm thầm trả 17 và tuyên bố RYW đạt.

### 6.5. Token phiên qua nhiều Java instance

Một response cập nhật có thể trả:

~~~json
{
  "cartId": 42,
  "items": 3,
  "version": 18
}
~~~

Request GET tiếp theo truyền một token phiên tối thiểu cần thấy, ví dụ bằng header nội bộ do ứng dụng kiểm soát:

~~~text
GET /carts/42
X-Min-Cart-Version: 18
~~~

Đây là **giao ước API minh họa**, không phải một header chuẩn của Redis. Không tin mù quáng version do client tự sửa: cần xác thực quyền truy cập object, giới hạn token, xử lý input không hợp lệ và xác định cách token được cập nhật. Nếu client gửi version lớn hơn bất kỳ bản đã được ghi, hệ thống nên trả lỗi có ý nghĩa sau deadline thay vì vòng lặp vô tận.

Khi cùng một user đọc trên nhiều thiết bị, bảo đảm “các ghi của chính mình” có thể mở rộng sang tài khoản; ứng dụng phải định nghĩa cách chia sẻ minVersion hoặc chấp nhận phạm vi phiên hẹp hơn.

### 6.6. Version và monotonic reads

Sau một lần đọc trả version 21, client có thể cập nhật **observedVersion = max(observedVersion, 21)**. Khi chuyển sang replica khác, vẫn yêu cầu ít nhất 21. Nhờ vậy một phiên không vô tình nhìn thấy phiên bản nhỏ hơn do chuyển replica.

Tuy nhiên, chỉ **so version số** đủ nếu version có thứ tự đơn điệu và không bị tái sử dụng sau restore, xóa/tạo lại hoặc thay nguồn. Nếu một key được reset version về 1 khi tạo lại, cần thêm **generation/epoch** để phân biệt hai đời object, ví dụ cặp (generationId, version). Khi phục hồi từ backup cũ hoặc failover mất ghi, phải xử lý quan hệ giữa token cũ và generation mới.

## 7. Phương án C: giới hạn đọc replica bằng chính sách stale

Một số dữ liệu chỉ cần eventual consistency với độ cũ trong phạm vi chấp nhận. Khi đó có thể gửi lượt đọc sang replica và không cần fallback mỗi lần.

### 7.1. Phân nhóm truy vấn

| Cấp chính sách | Mục tiêu | Lộ trình đọc |
|---|---|---|
| **Critical read** | Phải đọc từ nguồn chuẩn/đạt minVersion trước khi quyết định nghiệp vụ | Primary hoặc DB/giao thức giao dịch có thẩm quyền |
| **Session-consistent read** | Thấy ít nhất bản đã ghi hoặc đã đọc trong phiên | Replica nếu đạt minVersion, fallback nếu chưa đạt |
| **Bounded-stale read** | Cho phép dữ liệu cũ đến một giới hạn đã thỏa thuận | Replica được giám sát; từ chối/fallback nếu chưa đủ bằng chứng |
| **Best-effort read** | Tối ưu tải/latency, chấp nhận giá trị cũ | Replica theo topology client và SLO sẵn có |

Một lỗi thiết kế là dùng chính sách best-effort cho cả luồng checkout hoặc kiểm tra token, chỉ vì client có read preference **replicaPreferred**. Chính sách đọc nên được gắn với **tác vụ**, không gắn đồng loạt với cả ứng dụng.

### 7.2. Đặt SLA stale dựa trên gì?

Cần định nghĩa cách xác định “cũ tối đa 2 giây”:

- Nếu mỗi entry có **updatedAt** do nguồn có thẩm quyền cấp, có thể xét khoảng thời gian và phiên bản trong giới hạn đo đạc.
- Nếu có event log/CDC, có thể so mốc đã xử lý trên replica/read model với mốc cập nhật cần quan sát.
- Nếu chỉ quan sát replication offset, phải thừa nhận offset là byte position trong replication stream chứ không trực tiếp đo “bao nhiêu giây dữ liệu đang cũ”. Chênh lệch offset bằng 0 tại một thời điểm cũng không tự chứng minh vừa có thay đổi nghiệp vụ mới hay không.
- Timestamp ở hai máy lệch sẽ làm tính toán độ cũ sai. Nên đồng bộ đồng hồ và có vùng sai số hoặc dùng version/sequence thay cho so thời gian khi cần quyết định chặt.

Có thể dùng lag metric để phát hiện replica rủi ro và gỡ replica khỏi pool, nhưng nếu cần một **cam kết cứng với từng request**, phải kết hợp cơ chế xác nhận dữ liệu/version thực tế.

### 7.3. Khi replica không đáp ứng

Có ba chính sách:

1. **Fallback primary:** tăng độ trễ và tải primary, nhưng giúp trả dữ liệu mới hơn nếu primary vẫn có bản ghi.
2. **Chờ replica bắt kịp:** chỉ chờ trong deadline xác định, kiểm tra token và không làm nghẽn luồng vô hạn.
3. **Trả lỗi hoặc kết quả có ghi chú stale:** chỉ phù hợp khi hợp đồng API cho phép, đặc biệt với dashboard/analytics.

Không nên “fallback sang replica khác bất kỳ” mà không kiểm version: replica khác có thể còn trễ hơn replica đầu tiên. Với RYW, điều kiện nhận kết quả là phiên bản tối thiểu, không phải tên node.

## 8. Lệnh WAIT: cải thiện khả năng replica nhận ghi, nhưng có giới hạn

### 8.1. WAIT thực hiện điều gì?

Redis có lệnh:

~~~text
WAIT numreplicas timeout
~~~

Lệnh này chờ đến khi một số lượng replica xác nhận đã nhận các thao tác ghi trước đó từ **cùng kết nối client**, hoặc thời gian chờ hết. Kết quả trả về là **số replica đã xác nhận**, có thể nhỏ hơn số yêu cầu. Ví dụ một session tương tác trên primary:

~~~text
127.0.0.1:6379> SET cart:42 "{\"items\":3,\"version\":18}"
OK
127.0.0.1:6379> WAIT 1 1000
(integer) 1
~~~

Nếu kết quả là 1, một replica đã xác nhận đủ offset liên quan theo cách Redis thực hiện WAIT. Nếu kết quả 0 khi yêu cầu 1, timeout đã hết hoặc không có replica đủ điều kiện; thao tác **SET không bị rollback** bởi WAIT trả 0.

**Điểm dễ sai:** WAIT xem các ghi được gửi **trước đó trên chính connection đã gọi WAIT**. Nếu Java dùng pool và SET chạy connection A còn WAIT chạy connection B, kết quả WAIT không chứng minh B đang đợi đúng ghi của A. Cần bảo đảm cùng kết nối ngữ nghĩa hoặc dùng một API/giao thức cụ thể đã xác minh.

### 8.2. WAIT không cung cấp bảo đảm nào?

- Không biến replication Redis từ bất đồng bộ thành một hệ thống strong consistency tổng thể.
- Không đảm bảo bản đã nhận được fsync bền vững ra disk ở mỗi replica.
- Không bảo đảm node replica mà **lượt đọc tiếp theo** chọn chính là replica đã xác nhận.
- Không chắc dữ liệu sống sót mọi failover: chính sách promote replica, tình huống mạng phân vùng và cấu hình persistence vẫn quyết định kết quả.
- Không thay thế transaction nghiệp vụ giữa Redis và DB khác.
- Không cung cấp bảo đảm xuyên nhiều shard độc lập trong Redis Cluster chỉ vì một WAIT trên một node.

WAIT làm giảm cửa sổ mất/lag ở một số tình huống, và có thể là một phần của chiến lược độ tin cậy, nhưng **không nên dùng làm lý do bỏ minVersion hoặc bỏ fallback** khi yêu cầu RYW mạnh.

### 8.3. Đọc giá trị trả về và xử lý timeout

Ví dụ giả mã:

~~~java
// Cùng một connection logic gửi cả write và WAIT.
String result = connection.set(key, payload);
long acknowledged = connection.waitForReplicas(1, 1000);

if (!"OK".equals(result)) {
    throw new WriteException("Primary did not acknowledge SET");
}
if (acknowledged < 1) {
    metrics.increment("redis_replication_wait_shortfall");
    // Quyết định nghiệp vụ: đọc primary, báo chế độ suy giảm
    // hoặc từ chối thao tác cần mức replica acknowledgment này.
    // SET có thể đã thành công: không retry mù quáng lệnh có side effect.
}
~~~

Đoạn mã là **pseudocode**; tên API chờ replica khác nhau theo client và phiên bản thư viện. Khi WAIT xảy ra trong ngữ cảnh không thể block (như transaction/script theo những ràng buộc Redis), nó không có cùng hành vi chờ như lệnh top-level; cần kiểm chứng theo phiên bản và cách sử dụng thực tế. Nếu dùng MULTI/EXEC, gọi WAIT **sau khi EXEC hoàn tất**, cùng connection, thay vì giả định WAIT bên trong transaction sẽ block như thông thường.

Nếu hệ thống yêu cầu xác nhận **ghi bền trên AOF**, cần xem tính năng hỗ trợ xác nhận persistence ở phiên bản Redis đang chạy, chính sách fsync và hành vi failover; không được nhầm acknowledgement replication của WAIT với durability.

### 8.4. So sánh WAIT với kiểm version

| Câu hỏi | WAIT | Version + fallback |
|---|---|---|
| Một số replica đã nhận các ghi trên connection này? | Hữu ích, theo kết quả ACK | Không trực tiếp trả số replica |
| Lượt đọc từ replica được chọn có thấy một version cụ thể? | Không trực tiếp bảo đảm | Kiểm được trên kết quả của chính replica đó |
| Nếu đọc sang replica khác chậm hơn? | Không loại trừ | Phát hiện version thấp và fallback |
| Nếu primary failover mất ghi đã ACK? | Vẫn là rủi ro tùy hệ thống | Có thể phát hiện version thấp; không tự khôi phục ghi |
| Nếu ứng dụng vừa ghi DB còn cache Redis cập nhật trễ? | Không giải quyết độ trễ DB → cache | Có thể dùng version DB để phát hiện cache thiếu/cũ |
| Chi phí | Thêm round trip và chờ replication | Thêm metadata/kiểm tra/fallback và tải nguồn có thẩm quyền |

Hai cơ chế có thể phối hợp nhưng không thay thế cho nhau. **WAIT giúp tăng cơ hội bản sao đã nhận một lệnh; kiểm version xác nhận kết quả cụ thể của lượt đọc đạt yêu cầu phiên.**

## 9. Redis Sentinel, Redis Cluster và Java read routing

### 9.1. Sentinel: primary có thể thay đổi

Trong mô hình Sentinel, Java client thường tra cứu primary hiện tại và có thể kết nối với replica tùy read preference. Khi failover:

1. Primary cũ có thể bị cô lập.
2. Một replica được promote thành primary mới.
3. Client cập nhật topology, đóng hoặc bỏ các kết nối cũ và kết nối lại.
4. Ghi trước failover chưa kịp đến replica mới có thể không còn trên primary mới.

Muốn cam kết RYW qua failover, cần kiểm kết quả so với consistency token (hoặc log bền có thẩm quyền), không chỉ hỏi “địa chỉ primary hiện tại là gì?”. Nếu token yêu cầu version 42 nhưng primary mới chỉ có 41, hệ thống đang có dấu hiệu **mất ghi đã xác nhận hoặc chuyển quyền chưa hoàn tất**; phải xử lý như sự cố dữ liệu.

### 9.2. Cluster: nhất quán gắn với hash slot

Redis Cluster phân bố key lên các hash slot; mỗi slot có primary sở hữu và có thể có replica. Ví dụ:

~~~text
cart:{user42}:items
cart:{user42}:version
~~~

Hai key cùng hash tag **{user42}** thuộc một slot, giúp các thao tác đa key được phép trong phạm vi một shard theo quy định Redis Cluster. Nếu dữ liệu được giữ gọn trong một Hash key, cũng thuận tiện cho atomic read/update.

Khi client chọn replica, nó phải chọn replica đúng shard sở hữu slot, có khả năng nhận thay đổi mới, và đáp ứng policy phiên bản. Redis Cluster có khả năng chuyển hướng MOVED/ASK khi topology thay đổi; Java client cần hỗ trợ refresh, retry có kiểm soát và phát hiện những kết nối vẫn trỏ đến primary cũ.

**Không có một version/offset replication toàn cục duy nhất cho mọi shard chỉ từ việc dùng Redis Cluster.** Nếu cập nhật nghiệp vụ trải qua nhiều key ở các slot khác nhau, yêu cầu atomic read-after-write phải thiết kế ở tầng nghiệp vụ hoặc chọn mô hình lưu dữ liệu/giao dịch thích hợp.

### 9.3. READONLY trên replica không phải bảo đảm freshness

Trong Redis Cluster, chế độ client READONLY cho phép một connection gửi một số thao tác đọc tới replica phù hợp. Lệnh READONLY **không có nghĩa replica đã đồng bộ đến lệnh ghi mới nhất**. Ứng dụng vẫn phải chấp nhận stale hoặc kiểm minVersion. READWRITE chuyển connection về chế độ thông thường theo quy định; nó cũng không tự đổi replica thành primary.

Phân biệt:

- **Connection read-only**: hạn chế/cho phép loại thao tác trên một connection.
- **Replica read preference**: chính sách client chọn endpoint.
- **Read-your-writes**: bảo đảm kết quả đọc phù hợp trạng thái đã ghi trong phiên.

Đây là ba khái niệm khác nhau.

### 9.4. Thiết kế adapter Java rõ mục đích

Một interface ứng dụng có thể được thiết kế như sau:

~~~java
enum ReadConsistency {
    PRIMARY_REQUIRED,
    MIN_VERSION,
    STALE_ALLOWED
}

record ReadPolicy(ReadConsistency consistency, long minVersion) {}

interface CartStore {
    VersionedCart writeToPrimary(
        long cartId, UpdateCart update, String idempotencyKey
    );
    VersionedCart read(long cartId, ReadPolicy policy);
}
~~~

Các adapter dùng Lettuce, Jedis hoặc Spring Data Redis phải thực hiện đúng policy. Chẳng hạn:

- Với **PRIMARY_REQUIRED**, không tự fallback sang replica chỉ vì primary timeout nếu việc đó làm sai hợp đồng.
- Với **MIN_VERSION**, đọc replica trước, kiểm version và fallback về nguồn chuẩn khi cần.
- Với **STALE_ALLOWED**, có thể dùng replica nhưng vẫn theo dõi các lỗi kết nối hoặc replica chậm bất thường.

Tên enum/interface là gợi ý thiết kế, **không phải API Redis chuẩn**. Ưu tiên code dễ kiểm tra bằng test tích hợp hơn là một cấu hình readFrom chung được áp dụng ngầm cho mọi repository trong ứng dụng.

## 10. Khi Redis chỉ là cache của DB: primary Redis vẫn có thể stale

Đây là một nguồn nhầm lẫn quan trọng. Xét hệ thống có **DB giao dịch là nguồn chuẩn**, Redis primary và replica chỉ giữ cache:

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant D as DB chuẩn
    participant Q as Outbox/CDC
    participant P as Redis primary
    participant R as Redis replica
    A->>D: UPDATE price=125000, version=18
    D-->>A: COMMIT
    A-->>A: API báo thành công
    A->>P: GET cache product 42
    P-->>A: price=120000, version=17
    D-->>Q: Event đã commit
    Q->>P: Invalidate hoặc update version 18
    P-->>R: Replicate thay đổi
~~~

Ở thời điểm sau DB COMMIT nhưng trước invalidation, cả **Redis primary lẫn replica** có thể còn giá trị cũ. Cố đọc từ primary Redis không đủ. Cần chọn một trong các hướng:

1. Sau cập nhật DB, đọc lại trực tiếp DB nguồn chuẩn cho các yêu cầu cần RYW.
2. Giữ **DB version** trong response và cache entry; nếu cache version thấp hơn minVersion thì bypass cache, truy vấn DB và sửa cache theo quy tắc tránh race.
3. Dùng một giao thức cập nhật cache đồng bộ đủ mạnh với ràng buộc lỗi được mô tả; vẫn phải xử lý DB commit xong Redis lỗi.
4. Với dữ liệu chỉ chấp nhận eventual consistency, cho phép cache stale theo SLA và hiển thị/định tuyến phù hợp.

Đừng coi phiên bản replication của Redis là phiên bản nghiệp vụ DB. Khi outbox chưa chạy, Redis có thể hoàn toàn “bắt kịp” replication giữa primary và replica mà cả hai vẫn chưa có thay đổi của DB.

### 10.1. Stale fill race

Một request A miss cache, đọc DB version 17. Request B commit DB version 18 và xóa key Redis. A sau đó SET version 17 vào cache. Nếu thiết kế chỉ dùng DEL sau commit, cache quay lại dữ liệu cũ.

Để tránh, có thể gắn version vào payload và chống việc giá trị có version thấp hơn ghi đè bản mới; hoặc dùng invalidation epoch/tombstone có kiểm soát, cùng quy tắc kiểm phiên bản nguyên tử. Lưu ý rằng **DEL làm mất version cũ trong key**, nên một loader cũ có thể coi key rỗng là hợp lệ để ghi vào. Hệ thống cần cân nhắc lưu mốc invalidation riêng hoặc chọn giải pháp giao thức thích hợp với mức nhất quán yêu cầu.

### 10.2. Nếu DB đọc qua replica cũng có độ trễ

Ngay cả khi bypass Redis, nếu DB client lại đọc một DB read replica chậm, RYW vẫn có thể bị phá vỡ. Quy tắc **đọc nguồn chuẩn đạt phiên bản tối thiểu** phải theo suốt tất cả các lớp: Redis cache, DB replica, các read model và API downstream.

Vì thế, hợp đồng RYW nên được gắn vào API và version nghiệp vụ, thay vì chỉ gắn vào một loại connection Redis.

## 11. TTL, xóa key và dữ liệu không có mặt

### 11.1. TTL có thể làm mất dấu version

Giả sử client đã ghi cart version 18, nhưng key có TTL 60 giây. Sau 60 giây key biến mất hợp lệ. Đọc GET nil không nhất thiết là replica chậm; có thể key thật sự đã hết hạn theo chính sách.

Nếu RYW được hứa hẹn **trong 10 phút**, không thể dùng key chỉ sống 60 giây mà không có đường đọc/khôi phục từ nguồn khác hoặc định nghĩa “sau key hết hạn thì trạng thái không còn tồn tại” rõ ràng.

Thời gian còn lại có thể kiểm bằng:

~~~redis
PTTL cart:42
~~~

Kết quả **-2** nghĩa là key không tồn tại, **-1** nghĩa là key tồn tại nhưng không có TTL, và số không âm là thời gian còn lại tính theo mili giây. Số TTL khác nhau trên primary/replica không đủ để kết luận replication đã mất ghi vì thời điểm đo khác nhau và key có thể hết hạn.

### 11.2. Delete và tombstone

Một thao tác DELETE thành công mà replica còn key cũ tạo hiện tượng **đọc lại thấy vật đã xóa**. Nếu chỉ lưu minVersion cho các object hiện hữu, replica trả bản cũ có thể vượt qua logic nếu không có mốc xóa.

Mô hình phù hợp cho yêu cầu nghiêm ngặt có thể sử dụng **tombstone**:

~~~json
{
  "cartId": 42,
  "version": 19,
  "deleted": true
}
~~~

Lượt đọc yêu cầu minVersion 19 chỉ chấp nhận trạng thái “đã xóa” với version đủ mới. Khi tombstone hết hạn/evicted, vẫn cần cách phân biệt mất thông tin với xóa hợp lệ nếu bảo đảm RYW còn hiệu lực. Vì vậy tombstone cần retention có chủ đích hoặc một nguồn chuẩn khác để kiểm tra.

### 11.3. Eviction không phải replication lag

Nếu maxmemory policy cho phép eviction, key có thể bị đẩy ra khỏi Redis primary rồi replica cũng phản ánh trạng thái đã bị xóa. Một key mất không chứng minh “replica chưa đồng bộ”; cần điều tra evicted_keys, chính sách TTL và vị trí nguồn chuẩn.

Với Redis là nguồn trạng thái chính, eviction có thể gây mất dữ liệu nghiệp vụ. Với Redis là cache, eviction thường được chấp nhận nhưng đường read-through cần phục hồi từ DB gốc và bảo đảm version phiên.

## 12. Đọc Hash, Sorted Set, List và Streams có những khác biệt gì?

### 12.1. Hash và bản ghi nhiều field

Một Hash chứa nhiều field của giỏ hàng:

~~~redis
HSET cart:42 owner 42 items 3 version 18
HGETALL cart:42
~~~

Nếu application dùng nhiều lệnh HSET riêng cho từng trường mà không bảo đảm tính nhất quán, reader có thể thấy một snapshot nghiệp vụ pha trộn; ngay cả trên primary. Khi cần cập nhật nhiều trường thuộc cùng một bản ghi, nên gộp trong một HSET, script hoặc transaction phù hợp. RYW cho một trường không tự biến nhiều lệnh thành transaction nghiệp vụ.

### 12.2. Set và Sorted Set

Đối với Set, **SADD** rồi đọc **SISMEMBER** trên replica chậm có thể trả 0 trong khi primary đã thêm member. Đối với Sorted Set, **ZADD/ZINCRBY** cập nhật score nhưng **ZSCORE/ZRANK/ZREVRANGE** từ replica có thể trả score hoặc thứ hạng cũ.

Nếu ứng dụng cần người dùng thấy điểm mới của chính mình, có thể đọc primary trong phiên sau ghi hoặc dùng version/epoch cho một snapshot xếp hạng. Với thứ hạng toàn cục từ nhiều writer, một token version của riêng một member chưa đủ chứng minh toàn bộ bảng xếp hạng mới nhất: cần xác định đơn vị nhất quán là member, tập top-N hay một lần tính bảng xếp hạng hoàn chỉnh.

### 12.3. Streams và consumer group

XADD tạo entry trên primary. Nếu đọc Stream từ replica chậm, bạn có thể chưa thấy entry ID mới. Đặc biệt, các lệnh consumer group như **XREADGROUP, XACK, XCLAIM, XAUTOCLAIM** có tác động đến trạng thái consumer và phải được định tuyến phù hợp primary/khả năng command, không coi chúng như đường đọc bản sao tùy ý.

Một Stream có entry và consumer group/PEL là các cấu phần trạng thái khác nhau. **XLEN bằng nhau không chứng minh last-delivered ID, PEL hay side effect đã tương đương.** Nếu yêu cầu “đã enqueue sự kiện thì worker phải thấy”, cần bảo đảm nhận sự kiện theo RPO và xử lý retry/consumer group, không chỉ dựa vào read preference.

### 12.4. Giao dịch và đa key

Nếu một request cập nhật đồng thời **cart:42** và **cart-total:42** ở hai key khác slot, không có transaction đơn nhất mặc định giữa hai shard Redis Cluster. Việc đọc primary ở hai shard cũng không tự tạo snapshot nhất quán toàn cục. Cần cân nhắc lưu dữ liệu cùng slot, dùng một key với nhiều field hoặc triển khai giao thức nghiệp vụ có version/commit marker.

Nói cách khác, **RYW không thay thế atomicity**: một lần đọc có thể thấy chính các ghi của mình nhưng vẫn quan sát trạng thái giữa chừng của một workflow gồm nhiều command.

## 13. Chẩn đoán replication lag và read routing

### 13.1. Kiểm tra vai trò và topology

Các lệnh read-only sau giúp quan sát, cần xác thực/TLS phù hợp môi trường:

~~~bash
redis-cli -h redis-primary.internal -p 6379 ROLE
redis-cli -h redis-primary.internal -p 6379 INFO replication

redis-cli -h redis-replica.internal -p 6379 ROLE
redis-cli -h redis-replica.internal -p 6379 INFO replication

redis-cli -h redis-primary.internal -p 6379 INFO stats
redis-cli -h redis-replica.internal -p 6379 INFO stats
~~~

Với Redis Cluster, chạy thêm ở các node/shard liên quan:

~~~bash
redis-cli -h redis-cluster-node.internal -p 6379 CLUSTER INFO
redis-cli -h redis-cluster-node.internal -p 6379 CLUSTER SLOTS
~~~

**ROLE** và **INFO replication** cho biết thông tin vai trò và tiến trình replication; các field có thể dùng tên master/slave vì lý do tương thích qua các phiên bản Redis. Đọc đúng phiên bản triển khai; không suy diễn rằng một field có ý nghĩa thay thế cho kiểm tra dữ liệu của request thực.

### 13.2. Các tín hiệu chính

| Tín hiệu | Diễn giải | Giới hạn |
|---|---|---|
| role trên từng node | Primary hay replica tại thời điểm truy vấn | Có thể đổi ngay sau khi thu thập do failover |
| master_link_status | Replica có đang kết nối với nguồn replication hay không | Connected không chứng minh đã nhận mọi ghi mới nhất |
| master_sync_in_progress | Replica đang trong quá trình sync | Không phải thước đo trực tiếp độ cũ của một key |
| Replication offsets | Mức tiến triển trong một replication lineage | Không so xuyên lineage/shard tùy ý; không biểu thị version nghiệp vụ |
| master_last_io_seconds_ago | Thời gian kể từ tương tác replication gần nhất trên replica theo thông tin server | Không đồng nghĩa tuổi của dữ liệu đang trả |
| expired_keys / evicted_keys | Key bị loại vì TTL/eviction | Số tăng không chỉ ra key nào gây vấn đề |
| Lỗi client/timeout | Có thể làm chuyển route hoặc retry bất định | Không chứng minh một ghi thất bại hay thành công |

Để đo RYW, cần thêm **kiểm tra ứng dụng**: ghi một đối tượng thử có version tăng, đọc ngay từ đường đọc thực của ứng dụng, xác nhận version và thống kê việc phải fallback.

### 13.3. Đối soát theo key thay vì chỉ dựa vào DBSIZE

Hai Redis có thể có cùng số lượng key nhưng giá trị khác nhau. Kiểm tra số key, dung lượng hoặc INFO không chứng minh RYW. Với dữ liệu nhiều type:

- String: so bytes hoặc value/version chuẩn.
- Hash: so đầy đủ các field liên quan và version.
- Set: so tập member.
- Sorted Set: so score và membership.
- Stream: so entry ID, payload và group state theo mục tiêu nghiệp vụ.

Khi nguồn vẫn nhận ghi liên tục, SCAN không tạo ảnh chụp nhất quán. Cần xác định mốc phiên bản/điểm cắt nếu muốn kết luận toàn bộ dữ liệu đã hội tụ.

## 14. Các kịch bản lỗi làm thay đổi quyết định routing

### 14.1. Primary ACK rồi failover mất ghi

Giả sử:

1. Client SET version 51, primary trả OK.
2. Replica đang ở version 50.
3. Primary bị cô lập trước khi replica bắt kịp.
4. Replica version 50 được promote.
5. Client đọc primary mới và thấy version 50.

Đây là sự cố về **khả năng tồn tại của ghi đã xác nhận**, không chỉ là đọc replica cũ. Chuyển read preference sang primary mới không khôi phục version 51. Muốn cam kết RPO = 0, cần lựa chọn giao thức ghi, durability và failover phù hợp, có chứng cứ đáp ứng yêu cầu; replication Redis bất đồng bộ mặc định không đủ để cam kết.

Ứng dụng có minVersion 51 có thể **phát hiện bất thường** và từ chối trả dữ liệu cũ, nhưng bản thân token không phục hồi ghi. Cần log bền, reconciliation hoặc khôi phục theo runbook.

### 14.2. Retry khi kết quả ghi không chắc chắn

Client gửi **INCR quota:user:42**, server đã tăng counter nhưng response mất do network timeout. Retry INCR có thể tăng hai lần. RYW chỉ cho biết đọc sau ghi nên thấy cập nhật; nó không ngăn ghi trùng.

Giải pháp là idempotency hoặc cơ chế điều phối theo request ID có bảo đảm ở nơi nguồn chuẩn. Nếu thao tác cần trả số mới, việc phát hiện một lần đã thực thi phải được xử lý tại server/DB/log phù hợp. Không tự retry mọi lệnh có side effect chỉ vì client library có cơ chế retry mặc định.

### 14.3. Replica bắt kịp nhưng client chọn sai shard

Với Cluster, key cart:{user42} thuộc slot cụ thể. Nếu client topology cache cũ hoặc không xử lý MOVED/ASK, request có thể lỗi hoặc đi tuyến không mong đợi. Bảo đảm RYW cần quản lý topology, route tới đúng primary/replica của slot và version check, không chỉ cấu hình một hostname Redis cố định.

### 14.4. Primary quá tải khi nhiều request fallback

Giả sử 80% request đang đọc replica, một replica bị lag và mọi request đồng thời fallback primary. CPU/connection của primary tăng mạnh, làm cả đường ghi chậm theo. Đây là **hiệu ứng dây chuyền** của chính sách nhất quán.

Cần giới hạn tốc độ fallback, cache ngắn hạn trong phiên, single-flight, circuit breaker, timeout và phương án trả lỗi có kiểm soát. Không được âm thầm chuyển critical read sang replica thiếu version khi primary quá tải, vì sẽ phá hợp đồng.

### 14.5. Đọc sau ghi qua nhiều service

API A ghi cart và trả version 72. API B tính phí vận chuyển dựa trên cart nhưng đọc một replica version 70. Nếu B không nhận được **minVersion 72**, yêu cầu nhất quán bị mất tại ranh giới service.

Có thể truyền token trong request context, sự kiện hoặc metadata có kiểm soát; B phải bảo đảm dữ liệu đầu vào đạt version yêu cầu trước khi thực hiện quyết định nghiệp vụ. Dữ liệu đọc được từ một service đã cache cũ cũng phải chịu cùng quy tắc.

## 15. Thiết kế SLO, quan sát và cảnh báo

Một hợp đồng “RYW cho giỏ hàng” cần đo cả tính đúng và chi phí vận hành.

| Metric | Mục đích | Ví dụ cách đo |
|---|---|---|
| **ryw_read_total** | Tổng lượt đọc có minVersion | Counter theo loại aggregate/API |
| **ryw_replica_pass_total** | Lượt đọc replica đạt version | version >= minVersion tại endpoint được chọn |
| **ryw_replica_fallback_total** | Lượt phải đọc nguồn khác | Counter theo shard/replica/cause |
| **ryw_violation_total** | Lượt được trả ra với version thấp hơn cam kết | Phải bằng 0 trong phạm vi hợp đồng |
| **ryw_unavailable_total** | Lượt không tìm được bản đạt minVersion trong deadline | Phân biệt với “trả stale” |
| **replica_stale_age** | Quan sát độ cũ theo chính sách | Dựa trên version/event timestamp có kiểm chứng |
| **primary_read_qps / p99** | Đo tác động của fallback | So với baseline và tải ghi |
| **WAIT shortfall/latency** | Kiểm hiệu quả chờ replica | Số ACK thiếu, thời gian chờ, số replica |
| **failover / link status** | Phát hiện chuyển quyền và lỗi replication | Kết hợp role, offsets, log và sự kiện |
| **cache_source_lag** | Độ trễ DB/outbox/CDC tới Redis | Đo riêng với replication lag của Redis |

Một ngưỡng minh họa:

- Giỏ hàng: không trả version thấp hơn **minVersion** đã xác nhận; nếu không đáp ứng trong 300 ms, API trả lỗi có kiểm soát theo hợp đồng.
- Trang gợi ý sản phẩm: cho phép đọc replica stale trong khoảng được đo và giám sát; nếu quá ngưỡng, route nguồn phù hợp hoặc trả dữ liệu đã cache theo chính sách công bố.
- Redis replica: nếu chênh lệch offset tăng và kết quả probe đọc version không đạt, tạm loại khỏi pool đọc cần độ mới.
- Nếu tỷ lệ fallback tăng từ 2% lên 60%, cảnh báo nguy cơ quá tải primary và điều tra replication ngay.

Con số trên chỉ để minh họa cách đặt chính sách; cần điều chỉnh bằng SLO, tải thực, mạng và hành vi client. Đừng chỉ nhìn latency: **một request nhanh trả dữ liệu sai vẫn là lỗi**.

## 16. Bài thực hành Java: hai đường đọc và consistency token

### 16.1. Yêu cầu

Thiết kế API giỏ hàng với hai endpoint:

~~~text
PUT /carts/42/items
GET /carts/42
~~~

Đặt quy tắc:

- Redis là nguồn trạng thái của cart trong giai đoạn này; mọi thao tác cập nhật cart phải qua một coordinator.
- Mỗi lần ghi thành công tạo **version mới** theo thứ tự của cart.
- PUT trả cartId, version và giá trị mới.
- GET mang minVersion từ PUT gần nhất của phiên; nếu replica chưa đạt, đọc primary.
- Nếu không nơi nào có bản đạt yêu cầu, trả lỗi phù hợp và ghi nhận sự cố, không trả lén bản cũ.

### 16.2. API Java minh họa

~~~java
record CartSnapshot(long id, long version, int items) {}
record UpdateResult(CartSnapshot snapshot) {}

UpdateResult updateCart(long cartId, int newItems, String requestId) {
    // Adapter này phải cung cấp:
    // 1) kiểm requestId để ghi không lặp,
    // 2) cập nhật items và version nguyên tử tại primary,
    // 3) trả version đã ghi thành công.
    CartSnapshot committed = cartWriter.setItemsIdempotently(
        cartId, newItems, requestId
    );
    return new UpdateResult(committed);
}

CartSnapshot getCart(long cartId, long minVersion) {
    CartSnapshot snapshot = replicaReader.read(cartId);
    if (snapshot != null && snapshot.version() >= minVersion) {
        return snapshot;
    }

    snapshot = primaryReader.read(cartId);
    if (snapshot != null && snapshot.version() >= minVersion) {
        return snapshot;
    }

    throw new ConsistencyUnavailableException(
        "Cart has no readable version >= " + minVersion
    );
}
~~~

Đây là pseudocode tập trung vào bảo đảm; hàm **setItemsIdempotently** phải được hiện thực bằng transaction/script hoặc một giao thức khác được kiểm chứng, không phải hai lệnh GET version rồi SET version riêng biệt. Nếu Redis Cluster, mỗi cart cần lưu/định tuyến nhất quán theo slot. Nếu thay đổi có nhiều key liên quan, phải xác định cách đảm bảo atomicity phù hợp.

### 16.3. Phép thử định lượng

Tạo hai Redis node primary/replica trong môi trường thử nghiệm được phép tác động, rồi:

1. Ghi cart version 1 lên primary và đọc từ replica trước/sau khi nó nhận thay đổi.
2. Tạo nhiều bản cập nhật version tăng nhanh, kiểm tra rằng mọi GET mang minVersion không trả ra version thấp hơn.
3. Tạo trễ mạng hoặc tạm dừng đường đồng bộ trong môi trường test; quan sát tỷ lệ fallback và p99.
4. Thay đổi read preference giữa replica A và replica B có tốc độ khác nhau; kiểm monotonic reads.
5. Ngắt primary sau một ghi ACK nhưng trước replication hoàn tất để xác nhận khả năng xảy ra mất ghi/failover và chính sách API.
6. Làm rỗng cache hoặc cho TTL hết hạn; đảm bảo không coi key nil là “replica đã đồng bộ” khi còn minVersion bắt buộc.
7. Tạo timeout khi INCR/XADD hoặc cập nhật cart để kiểm idempotency và phân loại kết quả không chắc chắn.

Điều kiện đạt: không có lượt **API trả dữ liệu dưới minVersion** khi hợp đồng RYW được bật. Có thể có các lượt không đáp ứng được deadline, nhưng chúng phải được ghi nhận như sự cố nhất quán/khả dụng thay vì im lặng trả dữ liệu cũ.

## 17. Runbook kiểm tra khi người dùng báo “vừa sửa nhưng chưa thấy”

Một quy trình điều tra có thể theo thứ tự sau:

1. Xác nhận **write response**: endpoint, request ID, version được ACK, Redis shard/primary hoặc DB transaction.
2. Thu thập **read response**: phiên người dùng, minVersion mong đợi, version thực trả, endpoint đọc và thời điểm.
3. Kiểm Java read preference và connection pool: lượt đọc đã đi primary, replica nào, hay cache tầng khác?
4. Kiểm ROLE/INFO replication và sự kiện failover của shard; xác định primary/replica tại thời điểm lỗi.
5. Nếu đọc Redis cache của DB, kiểm outbox/CDC, thời điểm invalidation, stale fill race và DB nguồn chuẩn.
6. Kiểm TTL, eviction, key xóa, schema version và serialization; key vắng mặt không mặc nhiên nghĩa là replica lag.
7. Kiểm token phiên bản có được truyền qua các service/instance không; có reset version sau recreate/restore không?
8. Nếu primary mới có version thấp hơn ACK, kích hoạt quy trình điều tra mất ghi hoặc hòa giải dữ liệu theo RPO.
9. Sửa read policy/fallback, kiểm thử fault injection và đo lại violation, fallback, latency, tải primary.

Biên bản sự cố nên lưu **version đã xác nhận, version được trả, topology theo thời điểm, nguyên nhân và phạm vi ảnh hưởng**. Chỉ ghi “replica bị chậm” không đủ nếu nguyên nhân thực là cache invalidation từ DB chậm hoặc ứng dụng đọc nhầm nguồn.

## 18. Những lỗi thường gặp

1. **“Redis replica đồng bộ theo mili giây nên đọc ngay chắc chắn đúng.”** Replication bất đồng bộ không tạo giới hạn lag cứng trong mọi sự cố.
2. **“Chỉ cần chọn primary là bảo đảm RYW vĩnh viễn.”** Failover có thể mất ghi chưa được nhân bản; TTL/eviction và nhiều writer cũng ảnh hưởng.
3. **“WAIT 1 1000 thành công thì mọi replica đều có dữ liệu mới.”** WAIT chỉ xác nhận số replica đủ điều kiện theo ngữ nghĩa của nó, không phải tất cả node.
4. **“WAIT đã chờ thì ghi chắc chắn bền trên ổ cứng.”** Acknowledgement replication khác với fsync/durability.
5. **“Gọi SET ở connection A rồi WAIT trên pool connection B vẫn kiểm được ghi A.”** WAIT liên quan tới các ghi trước trên cùng connection.
6. **“Đọc từ Redis primary luôn mới hơn DB.”** Redis primary có thể là cache chưa nhận sự kiện cập nhật từ DB.
7. **“Đọc replica ngẫu nhiên vẫn có monotonic reads.”** Replica B có thể chậm hơn replica A mà client đọc trước đó.
8. **“GET nil nghĩa là key đã bị xóa ở nguồn chuẩn.”** Key có thể chưa replicate, hết TTL, bị eviction hoặc chưa được nạp cache.
9. **“Version mới hơn theo timestamp luôn đúng.”** Thứ tự nghiệp vụ cần nguồn sinh version có thẩm quyền; clock có thể lệch.
10. **“Token minVersion bảo đảm không mất ghi.”** Token giúp phát hiện bản cũ; không tự phục hồi ghi đã mất sau failover.
11. **“RYW giải quyết transaction đa key.”** Phải thiết kế atomicity và snapshot phù hợp riêng.
12. **“Client timeout nghĩa là lệnh ghi chưa thực thi.”** Có thể ACK bị mất sau khi server xử lý; retry cần idempotency.
13. **“Hệ thống không có stale read vì dashboard replication lag bằng 0.”** Offset đo tại thời điểm lấy mẫu không chứng minh mọi response đã đạt minVersion.
14. **“Chỉ cần sticky routing 2 giây.”** Sau 2 giây replica vẫn có thể trễ; cần kiểm version nếu yêu cầu cứng.
15. **“Tất cả API đọc đều nên đi replica để scale.”** Các quyết định nghiệp vụ quan trọng có thể cần primary hoặc nguồn giao dịch có thẩm quyền.

## 19. Bài tập tự kiểm tra

1. Giải thích vì sao Redis primary có thể trả SET OK nhưng GET từ replica ngay lập tức vẫn trả giá trị cũ. Sơ đồ thời gian cần những mốc nào?
2. Phân biệt read-your-writes với monotonic reads. Nếu lần đọc đầu là version 12 và lần sau version 10 trên replica khác, yêu cầu nào bị vi phạm?
3. Trong hệ thống DB là nguồn chuẩn và Redis chỉ cache, tại sao chuyển GET sang Redis primary có thể vẫn không đủ để đạt RYW sau DB COMMIT?
4. Lệnh WAIT trả 1 khi yêu cầu 2 replica trong timeout 1 giây; có nên coi SET trước đó đã rollback không? Lý do?
5. Vì sao WAIT phải được dùng đúng cùng connection chứa ghi liên quan nếu muốn hiểu kết quả cho ghi đó?
6. Nếu client yêu cầu minVersion 24 nhưng đọc replica được 23 và primary mới được 22 sau failover, API nên làm gì và vì sao?
7. Nếu key bị xóa có chủ đích, làm thế nào bảo đảm replica cũ không “hồi sinh” key khi client đọc sau DELETE?
8. Nếu một giao dịch nghiệp vụ cập nhật ba key trên hai slot Redis Cluster, việc đọc cả hai primary đã đủ để tạo snapshot transaction chưa?
9. Cùng một user dùng hai thiết bị: cần mở rộng token/phiên thế nào nếu yêu cầu RYW phải có hiệu lực cho cả hai?
10. Đặt ít nhất bốn metrics để biết chính sách đọc replica đang tăng tải primary hoặc làm giảm tính đúng đắn.

### Tình huống phân tích

Dịch vụ Java xử lý đơn hàng có Redis Cluster ba primary, mỗi primary có một replica. API PUT nhận phiên bản giỏ hàng 80 và trả thành công. GET ngay sau đó có luồng sau:

~~~text
T0: PUT cart 42 -> primary slot S -> version 80, ACK OK
T1: GET cart 42 -> replica R1     -> version 79
T2: GET cart 42 -> primary S      -> version 80
T3: GET cart 42 -> replica R2     -> version 78
T4: Failover xảy ra
T5: GET cart 42 -> primary mới    -> version 79
~~~

Hãy trả lời:

- Tại T1 và T3, kiến trúc vi phạm RYW hoặc monotonic reads khi nào?
- Tại T2, cần điều kiện gì để kết luận GET đã thỏa minVersion 80?
- Tại T5, vấn đề là lag thông thường hay có thể là mất ghi khi failover? Cần bằng chứng gì?
- Nếu GET quan trọng phải trả version >= 80, ứng dụng nên phản hồi thế nào khi cả primary mới và replica đều không đạt?
- Đề xuất cách lưu consistency token, tuyến fallback, cách giới hạn tải primary và phép thử kiểm chứng cho chính sách mới.

## 20. Checklist đưa vào production

- [ ] Đã phân loại API nào phải RYW, API nào chỉ cần eventual consistency hoặc bounded staleness.
- [ ] Đã xác định nguồn chuẩn và chính xác mốc write acknowledgement.
- [ ] Đã định nghĩa phạm vi phiên: connection, HTTP session, user hay nhiều thiết bị.
- [ ] Với RYW bình thường, đường đọc đi đúng primary hoặc kiểm minVersion trước khi trả replica.
- [ ] MinVersion được tạo bởi nguồn version có thẩm quyền, có cơ chế generation/epoch nếu có reset.
- [ ] Payload và version được đọc/cập nhật nhất quán; thao tác đa key có giới hạn atomicity rõ.
- [ ] Java client routing không tự làm critical read đi replica thiếu freshness.
- [ ] Nếu dùng WAIT, đã kiểm đúng connection, kiểm kết quả và hiểu giới hạn durability/failover.
- [ ] Có policy cho replica chậm, primary timeout, primary quá tải và fallback vượt deadline.
- [ ] Sentinel/Cluster failover, chuyển slot, reconnect, MOVED/ASK và topology refresh được thử.
- [ ] TTL, eviction, tombstone, delete và missing key đã có ý nghĩa nhất quán được định nghĩa.
- [ ] Nếu Redis là cache của DB, đã tính cả độ trễ DB → Redis và stale fill race.
- [ ] Lệnh ghi retry có idempotency hoặc cách phát hiện kết quả không chắc chắn.
- [ ] Dashboard có RYW violations, minVersion fallback, primary load, replica lag và replication health.
- [ ] Đã chạy fault injection với replica lag, ngắt mạng, mất primary, restart, restore và concurrent writers.
- [ ] Có runbook xử lý khi primary mới không đạt phiên bản đã ACK.

**Điểm cần ghi nhớ:** Replication Redis tối ưu khả năng mở rộng và phục hồi, nhưng replica mặc định có thể trả trạng thái cũ. Muốn bảo đảm đọc sau ghi, phải xác định rõ nguồn chuẩn, mốc ACK và phạm vi phiên; chọn đọc primary hoặc buộc mọi kết quả replica đạt phiên bản tối thiểu cần thấy. WAIT có thể hỗ trợ giảm độ trễ nhận ghi ở replica, nhưng không thay thế kiểm tra version, tính bền dữ liệu và quy trình xử lý failover.
