# Nhân bản dữ liệu, độ trễ đồng bộ và khả năng đọc dữ liệu cũ

Khi ứng dụng Java gửi lệnh ghi tới một cơ sở dữ liệu phân tán và nhận phản hồi thành công, điều đó **không mặc nhiên có nghĩa mọi bản sao đều đã cập nhật**. Một lần đọc ngay sau đó có thể đến một nút khác, nơi chưa nhận hoặc chưa áp dụng bản ghi mới, và trả về trạng thái cũ. Hiện tượng này được gọi là **đọc dữ liệu cũ (stale read)**. Nó có thể xảy ra trong hệ thống dùng bản sao bất đồng bộ, cơ chế đọc từ replica, read model cập nhật theo sự kiện, hoặc cấu hình mức nhất quán không phù hợp với nghiệp vụ.

Bài học thuộc chương **Nhất quán phân tán** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trong phạm vi ứng dụng Java truy cập NoSQL, ta sẽ giải thích cách nhân bản hoạt động, độ trễ đồng bộ phát sinh từ đâu, vì sao một số lần đọc thấy dữ liệu cũ và cách chọn chính sách đọc/ghi phù hợp. Ví dụ được đối chiếu trên bốn mô hình: **MongoDB** (document), **Redis** (key–value), **Cassandra** (wide-column) và **Neo4j** (graph), cùng các vấn đề chỉ mục, giao dịch, mở rộng và xử lý lỗi có liên quan.

## 1. Phân biệt phân vùng dữ liệu và nhân bản dữ liệu

**Phân vùng (partitioning/sharding)** chia tập dữ liệu thành các phần để phân phối lưu trữ và xử lý. **Nhân bản (replication)** giữ nhiều bản của một phần dữ liệu ở những nơi khác nhau để tăng khả năng chịu lỗi, phục vụ đọc hoặc đáp ứng chính sách sẵn sàng. Hai kỹ thuật có thể xuất hiện đồng thời nhưng giải quyết hai bài toán khác nhau.

```mermaid
flowchart LR
    App[Ứng dụng Java] --> Route[Bộ định tuyến / driver]
    Route --> P1[Partition A]
    Route --> P2[Partition B]
    P1 --> A1[Replica A1]
    P1 --> A2[Replica A2]
    P1 --> A3[Replica A3]
    P2 --> B1[Replica B1]
    P2 --> B2[Replica B2]
    P2 --> B3[Replica B3]
```

Sơ đồ thể hiện một partition có thể có ba replica; cách phân phối vật lý và đường đi cụ thể phụ thuộc công nghệ. Chẳng hạn, một collection MongoDB được sharding có thể có nhiều shard, mỗi shard là một replica set; Cassandra định tuyến partition qua token và đặt các bản sao trên nhiều node; Redis Cluster phân phối hash slot và có thể nhân bản theo primary/replica; Neo4j dùng các thành viên cluster và cơ chế đồng bộ giao dịch, không áp dụng nguyên mẫu shard key của Cassandra cho mọi trường hợp.

Nhân bản cần thiết cho khả năng chịu lỗi nhưng kéo theo câu hỏi **khi nào một bản sao mới đủ mới để trả lời truy vấn?** Việc hệ thống còn nhiều replica sẵn sàng không tự bảo đảm mọi bản đều đang ở cùng một phiên bản tại đúng một thời điểm.

## 2. Một lần ghi được xác nhận và một lần đọc thấy giá trị mới là hai mốc khác nhau

Giả sử tiến độ bài học của người dùng `u42` đang là `IN_PROGRESS`, phiên bản `7`. Java cập nhật thành `COMPLETED`, phiên bản `8`. Một hệ thống nhân bản bất đồng bộ có thể diễn ra như sau:

```mermaid
sequenceDiagram
    participant J as Java API
    participant P as Nút nhận ghi
    participant R as Replica đọc
    J->>P: Ghi state=COMPLETED, version=8
    P-->>J: Xác nhận theo chính sách ghi
    Note over P,R: Bản sao đang trễ, vẫn có version=7
    J->>R: Đọc tiến độ ngay sau ghi
    R-->>J: IN_PROGRESS, version=7
    P-->>R: Truyền cập nhật version=8
    R->>R: Áp dụng bản ghi mới
    J->>R: Đọc lần sau
    R-->>J: COMPLETED, version=8
```

Đường nét và thứ tự ở đây là một **tình huống minh họa**, không phải mô tả chính xác cơ chế truyền bản sao của mọi sản phẩm. Quan trọng là:

- **Ghi đã được xác nhận** theo một chính sách nào đó. Phải biết chính sách đó yêu cầu bao nhiêu nút/bản sao phản hồi hoặc đạt mốc bền vững nào.
- **Replica lag** là khoảng cách giữa trạng thái ở nguồn cập nhật và trạng thái đã áp dụng tại một bản sao; có thể biểu diễn bằng thời gian hoặc vị trí log/offset.
- **Đọc được dữ liệu cũ** khi một truy vấn lấy bản ghi ở replica chưa bắt kịp hoặc một read model chưa đồng bộ xong.
- **Phục hồi kết nối** không đồng nghĩa replica đã bắt kịp. Một nút có thể trả lời `PING` nhưng vẫn chậm áp dụng dữ liệu.

Nếu API sau khi trả “Hoàn thành bài học” lại hiển thị `IN_PROGRESS`, người dùng có thể thử lại và phát sinh sự kiện trùng. Nếu nghiệp vụ liên quan số dư hoặc phân quyền, hậu quả có thể nghiêm trọng hơn. Vì vậy cần thiết kế **mức độ mới tối thiểu** cho từng luồng, thay vì chỉ kiểm tra datastore “đang lên”.

## 3. Độ trễ đồng bộ phát sinh từ đâu?

Nhiều nguồn trễ có thể cộng dồn:

| Nguồn trễ | Điều xảy ra | Ví dụ quan sát |
| --- | --- | --- |
| Mạng giữa các node | Gói tin chậm, mất rồi truyền lại, hoặc mạng phân vùng | Replica ở vùng địa lý xa nhận bản ghi muộn |
| Hàng đợi/log nhân bản | Nút nhận ghi nhanh hơn tốc độ replica theo kịp | Offset của replica bị tụt xa |
| I/O, CPU, bộ nhớ | Replica thiếu tài nguyên để áp dụng log hoặc ghi xuống đĩa | Lag tăng dưới tải cao |
| Tạm ngưng hoặc failover | Node dừng, khởi động lại, đổi vai trò rồi bắt kịp lịch sử | Sau sự cố có giai đoạn catch-up |
| Conflict/reconciliation | Các bản sao có trạng thái khác nhau cần quy tắc hòa giải | Cassandra áp dụng quy tắc giá trị/timestamp phù hợp |
| Read model bất đồng bộ | Sự kiện đã ghi vào nguồn chuẩn nhưng consumer chưa xử lý | Redis cache, graph projection hoặc báo cáo chậm cập nhật |

Không phải mọi “độ trễ” trong đo đạc đều là **replication lag** của database. Nếu MongoDB đã đồng bộ đủ nhưng worker cập nhật Redis bị kẹt, lỗi nằm ở **độ trễ đồng bộ ứng dụng**, không phải ở replica set của MongoDB. Cần phân biệt hai loại để đặt metric và cách khắc phục chính xác.

### 3.1. Độ mới, độ bền và tính sẵn sàng không phải một đại lượng

Ba mục tiêu cần được đánh giá riêng:

- **Freshness (độ mới):** bản đọc phản ánh cập nhật nào, muộn bao lâu so với nguồn?
- **Durability (độ bền):** bản ghi đã được bảo vệ đến đâu trước lỗi tiến trình, lỗi node và failover?
- **Availability (tính sẵn sàng):** hệ thống có thể tiếp tục nhận và xử lý lệnh đọc/ghi theo yêu cầu không?

Một câu lệnh trả về nhanh không chứng minh dữ liệu đã được nhân bản bền vững; bản đọc mới nhất cũng chưa chắc được bảo vệ khỏi mọi loại mất dữ liệu. Ngược lại, yêu cầu xác nhận từ nhiều replica có thể tăng độ bền hoặc khả năng quan sát dữ liệu theo mức được hỗ trợ, nhưng thường làm tăng độ trễ và khả năng từ chối thao tác khi cluster thiếu nút.

## 4. Các bảo đảm đọc mà ứng dụng có thể cần

“Nhất quán mạnh” và “nhất quán cuối cùng” là hai mô tả quá rộng nếu không làm rõ điều kiện. Nên xuất phát từ hành vi sản phẩm.

| Bảo đảm / kỳ vọng | Ý nghĩa thực tế | Tình huống cần cân nhắc |
| --- | --- | --- |
| **Read-your-writes** | Một luồng/phiên đọc sau ghi của chính nó không quay về giá trị trước ghi | Sau khi hoàn thành bài, UI thấy `COMPLETED` |
| **Monotonic reads** | Một luồng/phiên đã thấy phiên bản mới không bị trả về phiên bản cũ hơn ở lần đọc sau | Người dùng làm mới trang không thấy trạng thái lùi |
| **Causal consistency** | Các thao tác có quan hệ nhân quả được quan sát theo trật tự phù hợp | Đọc bài đăng sau khi đã thấy thông báo bài được tạo |
| **Eventual consistency** | Khi không có cập nhật mới và hệ thống có đủ điều kiện phục hồi, các bản sao cuối cùng có thể hội tụ | Bảng xếp hạng, số lượt xem, dữ liệu gợi ý |
| **Linearizable read/write** | Thao tác có vẻ diễn ra tại một thời điểm duy nhất giữa lúc bắt đầu và kết thúc; đọc theo thứ tự thực phải thấy ghi đã hoàn tất trước đó | Một số quyết định kiểm tra trạng thái cần rất chặt |
| **Bounded staleness** | Dữ liệu được phép cũ tối đa một giới hạn được định nghĩa | Dashboard chấp nhận trễ tối đa 5 giây |

**Lưu ý:** Bảng nói về **yêu cầu thiết kế**, không khẳng định tất cả hệ quản trị đều có sẵn các mức này hay có thể cấu hình bằng một cờ chung. “Chấp nhận dữ liệu cũ tối đa 5 giây” chỉ thành một bảo đảm nếu ứng dụng có cách đo/thực thi giới hạn, ví dụ dựa trên watermark/version và từ chối dữ liệu quá cũ. TTL cache 5 giây tự nó không bảo đảm mọi replica chỉ trễ tối đa 5 giây.

### 4.1. Ba câu hỏi trước mỗi lần đọc

1. **Đọc từ đâu?** Primary, secondary, một số replica, cache hay read model đã được cập nhật bằng sự kiện?
2. **Đọc đến mốc nào?** Theo phiên của người dùng, một version/offset/bookmark, hay chỉ yêu cầu bất kỳ bản sẵn sàng?
3. **Khi bản đọc quá cũ thì làm gì?** Chờ có giới hạn, đọc lại nguồn chuẩn, trả trạng thái đang đồng bộ hoặc báo lỗi?

Đối với hệ thống học tập, trang gợi ý bạn học có thể chấp nhận trễ, nhưng sau khi lưu kết quả thi hoặc cấp quyền truy cập, thao tác đọc xác nhận thường cần quan sát chính thay đổi vừa ghi.

## 5. MongoDB: replica set, read preference và read/write concern

MongoDB thường dùng **replica set** với primary nhận ghi và các secondary nhân bản theo cơ chế oplog. Các secondary có thể ở phía sau primary trong một khoảng thời gian. Việc truy vấn được gửi tới đâu và bảo đảm nào được yêu cầu phải được xác định riêng.

### 5.1. `readPreference` quyết định nơi đọc, không đồng nghĩa mức nhất quán

| Cấu hình / lựa chọn | Hành vi cần hiểu |
| --- | --- |
| `primary` (mặc định cho nhiều đường đọc thông thường) | Ưu tiên đọc primary; thường giúp tránh stale read do một secondary trễ, nhưng không tự tạo bảo đảm linearizable cho mọi tình huống |
| `secondary` | Chỉ đọc từ secondary; có thể trả dữ liệu chưa theo kịp primary |
| `secondaryPreferred` | Ưu tiên secondary, có thể chuyển tới primary tùy tính sẵn sàng; kết quả có thể khác nhau giữa các lần đọc |
| `nearest` | Chọn thành viên theo điều kiện độ trễ của driver; “gần” không đồng nghĩa “dữ liệu mới nhất” |

Một secondary hoàn toàn có thể trả phản hồi rất nhanh nhưng chứa giá trị cũ. Lựa chọn node theo độ trễ mạng vì vậy phải đi cùng yêu cầu freshness của API.

### 5.2. `writeConcern` và `readConcern` giải quyết câu hỏi khác nhau

- **Write concern** mô tả mức xác nhận ghi mà client yêu cầu. Với `w: "majority"`, ghi được xác nhận theo đa số thành viên có quyền biểu quyết liên quan, theo quy tắc của replica set và cấu hình. Điều đó giảm nguy cơ một ghi được báo thành công rồi rollback khi chuyển primary so với mức xác nhận yếu hơn, nhưng không nên diễn giải thành bảo đảm phục hồi sau mọi loại hỏng hóc.
- **Read concern `local`** có thể trả dữ liệu đã được áp dụng cục bộ tại node đọc, kể cả dữ liệu chưa đạt mức majority.
- **Read concern `majority`** nhằm trả dữ liệu đã được đa số xác nhận theo bảo đảm của MongoDB; **không đảm bảo lúc nào cũng là cập nhật mới nhất** nếu đọc secondary hoặc nếu vừa có thao tác sau mốc snapshot được chọn.
- **Read concern `linearizable`** có trường hợp dùng cho đọc trên primary khi cần quan sát dữ liệu theo thứ tự thực, với các điều kiện và giới hạn hỗ trợ của MongoDB; cần dùng timeout vì lúc mất đa số node thao tác có thể chờ lâu.

**Sai lầm phổ biến:** “Đặt `readConcern: majority` là UI chắc chắn thấy ngay ghi của tôi trên mọi secondary.” Chính sách majority không tự đảm bảo read-your-writes xuyên phiên nếu thiếu liên kết nhân quả thích hợp.

### 5.3. Dùng causal session cho chuỗi ghi rồi đọc

Trong MongoDB, **causally consistent session** có thể hỗ trợ read-your-writes khi ứng dụng thực hiện tuần tự các thao tác trong cùng phiên với các điều kiện đọc/ghi phù hợp. Một cách tổ chức bằng **MongoDB Java Sync Driver**:

```java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

// mongoClient là client dài hạn đã cấu hình kết nối replica set.
MongoCollection<Document> progress = mongoClient
    .getDatabase("learning")
    .getCollection("progress")
    .withWriteConcern(WriteConcern.MAJORITY)
    .withReadConcern(ReadConcern.MAJORITY)
    .withReadPreference(ReadPreference.secondaryPreferred());

ClientSessionOptions options = ClientSessionOptions.builder()
    .causallyConsistent(true)
    .build();

try (ClientSession session = mongoClient.startSession(options)) {
    progress.updateOne(
        session,
        Filters.eq("_id", "u42:lesson17"),
        Updates.set("state", "COMPLETED")
    );

    // Sau write được xác nhận theo majority, một read với cùng session
    // và majority read concern có thể đợi replica bắt kịp mốc nhân quả.
    Document visible = progress
        .find(session, Filters.eq("_id", "u42:lesson17"))
        .first();
}
```

**Giới hạn của ví dụ:** Cần bảo đảm thao tác ghi thực sự thành công và đáp ứng write concern đã chọn; kiểm soát timeout nếu secondary chưa bắt kịp; không chia sẻ một `ClientSession` để thực hiện đồng thời ở nhiều thread. Driver/session cung cấp cơ chế nhân quả cho các thao tác theo thứ tự, không có nghĩa tất cả secondary trong cluster lập tức chứa cùng dữ liệu. Nếu thao tác cập nhật có thể bị gửi lại sau timeout, vẫn cần idempotency hoặc điều kiện phiên bản cho đúng nghiệp vụ.

Với hai request HTTP độc lập có thể tới hai instance khác nhau, phải chủ động truyền hoặc gắn một **mốc phiên bản/phiên đọc** vào hợp đồng, hoặc đọc từ đường đảm bảo được yêu cầu; không thể giả định request thứ hai tự động dùng lại `ClientSession` của request trước.

### 5.4. Khi failover xảy ra

Một ghi được xác nhận với mức yếu có nguy cơ chưa được nhân bản đủ trước khi primary cũ gặp sự cố. Khi primary mới được bầu, một số thay đổi ở nhánh cũ có thể bị rollback theo cơ chế của MongoDB. Đây là vấn đề **độ bền và thứ tự ghi**, khác với stale read tạm thời ở secondary.

Sau failover, đừng chỉ kiểm tra kết nối đã lên. Cần xem:

- Lệnh ghi đã nhận đúng mức xác nhận chưa?
- Một request timeout có thể đã ghi thành công không?
- Chuỗi đọc sau ghi có giữ mốc nhân quả hoặc đọc từ nguồn phù hợp không?
- Nếu dùng change stream, consumer đã tiếp tục từ resume token hợp lệ và bắt kịp chưa?

Giao dịch nhiều tài liệu cũng chịu ảnh hưởng của write/read concern và topology; không dùng giao dịch như cách sửa tự động cho mọi vấn đề replication lag.

## 6. Redis: primary, replica và giới hạn của đồng bộ bất đồng bộ

Redis thường phục vụ thao tác qua key, nhưng **replication từ primary sang replica thông thường là bất đồng bộ**. Một client nhận `OK` từ primary sau `SET` không đồng nghĩa mọi replica đều đã áp dụng giá trị mới.

Ví dụ hai endpoint khác nhau trong một triển khai có primary và replica:

```text
T0: primary  GET progress:u42:l17 -> "IN_PROGRESS"
T1: client   SET progress:u42:l17 "COMPLETED" -> OK
T2: replica  GET progress:u42:l17 -> "IN_PROGRESS"  (chưa bắt kịp)
T3: replica  GET progress:u42:l17 -> "COMPLETED"    (đã đồng bộ)
```

Đây là tình huống **nếu cấu hình client cho phép đọc từ replica**. Nhiều cách dùng Redis mặc định đọc primary, nên không nên nói mọi lệnh `GET` Redis đều có thể bị replica lag. Tuy vậy, cache của ứng dụng hoặc read model khác vẫn có thể cũ vì TTL, cơ chế cập nhật hoặc consumer trễ.

### 6.1. `WAIT` cho biết có bao nhiêu replica xác nhận, không biến Redis thành giao dịch đồng bộ tuyệt đối

Một client có thể gửi:

```redis
SET progress:u42:l17 "COMPLETED"
WAIT 1 1000
```

`WAIT 1 1000` yêu cầu chờ tối đa khoảng 1.000 ms để ít nhất một replica xác nhận đã nhận các lệnh ghi trước đó **trên cùng kết nối client**; kết quả là số replica đã xác nhận trong thời gian chờ. Cần kiểm tra số trả về, vì timeout không nhất thiết làm lệnh `WAIT` ném lỗi.

Những điều `WAIT` **không bảo đảm**:

- Không mặc nhiên đảm bảo ghi đã được fsync bền vững trên đĩa ở tất cả node.
- Không biến replication thành mô hình nhất quán mạnh hay loại bỏ mọi cửa sổ mất ghi khi failover.
- Không đảm bảo một ứng dụng đọc nhầm replica khác sẽ luôn thấy ngay giá trị mới.
- Không thay thế idempotency và kiểm soát thứ tự khi nhiều client ghi cùng key.

Các tùy chọn persistence và mức bảo đảm đồng bộ đĩa phụ thuộc cách triển khai/phiên bản. Nếu dùng Redis làm nguồn dữ liệu chuẩn cho nghiệp vụ có độ bền cao, phải thiết kế và kiểm thử kỹ cơ chế phục hồi; một lệnh `WAIT` đơn lẻ không đủ.

### 6.2. Redis Cluster, cache và read model

Trong Redis Cluster, key được ánh xạ vào hash slot; primary của slot chịu trách nhiệm ghi, replica hỗ trợ failover và một số đường đọc khi client hỗ trợ/cấu hình. Driver như Lettuce có cơ chế topology refresh và có thể lựa chọn nguồn đọc theo cấu hình. Khi đọc replica, cần cân nhắc khả năng dữ liệu trễ và thay đổi vai trò sau failover.

Khi Redis chỉ là **cache** của dữ liệu chuẩn ở MongoDB hoặc Cassandra, có ít nhất hai độ trễ khác nhau: (1) đồng bộ giữa các node Redis, nếu đọc replica; (2) độ trễ giữa **nguồn chuẩn và cache**. Có thể giảm chênh lệch bằng invalidation sau ghi, cập nhật có version, TTL và consumer xử lý sự kiện, nhưng những cơ chế này cũng có tình huống lỗi cần xử lý.

```text
MongoDB (nguồn chuẩn): version 12
       |
       | sự kiện version=12 chưa được worker xử lý
       v
Redis cache:           version 11
       |
       v
GET dashboard trả trạng thái cũ dù Redis PING thành công
```

Không nên lấy Redis cache làm căn cứ cho quyết định tài chính, phân quyền hoặc xác nhận hoàn thành nếu hợp đồng nghiệp vụ yêu cầu trạng thái mới và chưa có cơ chế bảo đảm độ mới tương ứng.

## 7. Cassandra: replica, mức nhất quán đọc/ghi và phiên bản giá trị

Cassandra phân phối mỗi partition lên nhiều replica theo **replication factor (RF)**. Không có một primary ghi bắt buộc cho mọi thao tác thông thường; coordinator gửi yêu cầu tới các replica phù hợp. Client chọn **consistency level (CL)** cho từng thao tác, qua đó xác định số replica cần phản hồi theo topology.

### 7.1. Ví dụ RF = 3, yêu cầu đọc và ghi khác nhau

Giả sử RF = 3 trong một datacenter. Một ghi có thể được gửi đến các replica `R1`, `R2` và `R3`:

```text
R1: version mới đã áp dụng
R2: version mới đã áp dụng
R3: vẫn ở version cũ (nhận cập nhật chậm)

Ghi LOCAL_QUORUM: coordinator cần phản hồi thành công từ đa số replica
trong datacenter liên quan, tức 2/3 nếu RF hiệu lực ở DC đó là 3.

Đọc LOCAL_ONE: đọc từ một replica đủ điều kiện;
nếu đọc đúng R3 trước khi hội tụ, có thể thấy dữ liệu cũ.

Đọc LOCAL_QUORUM: cần phản hồi từ 2/3 replica;
có cơ sở để đối chiếu và hòa giải phiên bản theo cơ chế Cassandra.
```

Bảng trực quan:

| Cặp CL minh họa (một DC, RF=3) | Số replica cần phản hồi theo CL | Ý nghĩa cần nhớ |
| --- | --- | --- |
| Ghi `LOCAL_ONE`, đọc `LOCAL_ONE` | 1 ghi / 1 đọc | Có thể liên hệ các replica khác nhau và thấy dữ liệu cũ |
| Ghi `LOCAL_QUORUM`, đọc `LOCAL_ONE` | 2 ghi / 1 đọc | Đọc một replica chậm vẫn có thể thấy dữ liệu cũ |
| Ghi `LOCAL_QUORUM`, đọc `LOCAL_QUORUM` | 2 ghi / 2 đọc | Các tập replica có giao nhau trong điều kiện phù hợp; cải thiện khả năng quan sát dữ liệu đã ghi |
| Ghi `ALL`, đọc `LOCAL_ONE` | Tất cả replica cần thiết / 1 đọc | Đòi hỏi nhiều replica đáp ứng khi ghi, giảm khả năng sẵn sàng nếu thiếu node |

Quy tắc trực giác `R + W > RF` giúp hiểu **quorum overlap** trong một nhóm replica. Tuy nhiên, **không được dùng nó để tuyên bố mọi truy vấn Cassandra tuyến tính hóa (linearizable)**: còn có cập nhật đồng thời, timestamp reconciliation, topology/datacenter, lỗi chưa hoàn tất, xóa/tombstone và cơ chế sửa sai. Với điều kiện cần đồng thuận hoặc tạo duy nhất, Cassandra có **lightweight transaction (LWT)** với `IF NOT EXISTS` / `IF column = ...` và serial consistency; đó là một cơ chế riêng, không phải hệ quả tự động của việc chọn `QUORUM` cho ghi thường.

### 7.2. Đọc với Java Driver 4.x

Giả sử bảng `progress_by_user` có partition key `(tenant_id, user_id)` và clustering key `lesson_id`:

```sql
CREATE TABLE progress_by_user (
    tenant_id text,
    user_id text,
    lesson_id text,
    state text,
    version bigint,
    PRIMARY KEY ((tenant_id, user_id), lesson_id)
);
```

Một lệnh đọc theo khóa đầy đủ cùng mức nhất quán yêu cầu:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement query = cqlSession.prepare("""
    SELECT state, version
    FROM progress_by_user
    WHERE tenant_id = ?
      AND user_id = ?
      AND lesson_id = ?
    """);

BoundStatement statement = query.bind("t1", "u42", "lesson17")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

Row row = cqlSession.execute(statement).one();
// null nếu không có hàng; không được tự coi timeout là "không có hàng".
```

`LOCAL_QUORUM` có ý nghĩa theo cấu hình replication ở datacenter địa phương và tính sẵn sàng của các replica. Chọn CL cho đọc phải phối hợp với mức ghi, độ trễ chấp nhận được và yêu cầu nghiệp vụ; tránh tự động chuyển sang `LOCAL_ONE` khi `LOCAL_QUORUM` thất bại nếu điều đó làm hỏng yêu cầu độ mới.

### 7.3. Hội tụ, sửa sai và tombstone

Cassandra có cơ chế hỗ trợ duy trì/hội tụ bản sao như **hinted handoff, read repair và anti-entropy repair**, nhưng chúng không phải một đồng hồ đảm bảo tất cả replica hội tụ trong một số giây cố định. Hệ thống còn cần vận hành repair đúng với topology và đặc điểm workload.

Việc xóa dữ liệu tạo **tombstone**; một replica vắng mặt quá lâu hoặc bảo trì không phù hợp có thể tạo ra các vấn đề khi một số replica chưa quan sát thao tác xóa. Đối với dữ liệu quan trọng, phải xem thiết kế TTL, thời gian giữ tombstone, backup/repair và điều kiện khôi phục, thay vì chỉ đặt CL rồi kết luận xong.

## 8. Neo4j: bản sao giao dịch, routing và causal bookmarks

Neo4j dùng node/relationship và giao dịch. Trong triển khai cluster, các thành viên có thể phải **áp dụng các giao dịch đã commit** để theo kịp trạng thái; các đường đọc được định tuyến tới thành viên chưa bắt kịp có thể cần chờ hoặc cho kết quả theo bảo đảm được cấu hình. Độ mới của dữ liệu graph là yếu tố riêng với chi phí tìm node bằng index hay duyệt quan hệ.

Ví dụ người học `u42` vừa tạo relationship `(:User)-[:COMPLETED]->(:Lesson)`. Một truy vấn gợi ý hoặc thống kê ở thành viên khác có thể chịu ảnh hưởng bởi thứ tự đồng bộ. Khi cần đọc tiếp thay đổi đã được xác nhận, **bookmark** giúp client truyền mốc quan hệ nhân quả giữa các giao dịch/phiên theo khả năng của Neo4j Driver.

### 8.1. Dùng cùng session cho chuỗi ghi rồi đọc

Ví dụ với Neo4j Java Driver, giả sử `neo4jDriver` đã được tạo và cấu hình routing tới cluster thích hợp:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

try (Session session = neo4jDriver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWrite(tx -> {
        tx.run("""
            MATCH (u:User {id: $userId}), (l:Lesson {id: $lessonId})
            MERGE (u)-[:COMPLETED]->(l)
            """, Map.of("userId", "u42", "lessonId", "lesson17")
        ).consume();
        return null;
    });

    boolean completed = session.executeRead(tx -> tx.run("""
        MATCH (u:User {id: $userId})-[:COMPLETED]->(l:Lesson {id: $lessonId})
        RETURN count(l) > 0 AS completed
        """, Map.of("userId", "u42", "lessonId", "lesson17")
    ).single().get("completed").asBoolean());
}
```

Managed transaction của driver có cơ chế retry theo loại lỗi; callback không nên gửi email, gọi HTTP bên ngoài hoặc phát thông điệp không idempotent. Khi chuyển qua **session khác hoặc service khác**, cần dùng bookmark/causal chaining theo API driver và kiến trúc tương ứng nếu cần bảo đảm đọc tiếp thay đổi. Cùng session không biến mọi replica trở nên đồng bộ tức thời; cơ chế nhân quả có thể cần chờ thành viên đọc áp dụng đến mốc yêu cầu và có thể timeout khi cluster chưa bắt kịp.

Đối với API gợi ý không cần trạng thái tức thời, có thể chấp nhận read model graph chậm. Nhưng không nên dùng một graph projection trễ làm nguồn quyết định cấp/thu hồi quyền nếu hợp đồng yêu cầu hiệu lực ngay.

## 9. Chọn đường đọc theo mục tiêu nghiệp vụ

Khuyến nghị quan trọng là **phân loại API theo yêu cầu dữ liệu** thay vì áp một mức nhất quán duy nhất lên toàn bộ hệ thống.

| Use case | Độ mới cần thiết | Thiết kế nên xem xét |
| --- | --- | --- |
| Xác nhận vừa hoàn thành bài hoặc vừa đổi mật khẩu | Cần thấy thay đổi của chính thao tác vừa được xác nhận | Read-your-writes qua nguồn chuẩn, causal session/bookmark hoặc đường đọc đảm bảo phù hợp |
| Kiểm tra còn quyền truy cập hay không | Cần chính sách chặt, tránh tin dữ liệu cấp quyền cũ | Đọc authoritative store theo mức nhất quán cần thiết; không phụ thuộc cache trễ |
| Thống kê số lượt xem, bảng xếp hạng xã hội | Có thể chấp nhận trễ có đo lường | Replica/read model/cache với version hoặc thời gian cập nhật |
| Trang gợi ý quan hệ xã hội | Thường có thể trễ ngắn nếu đã được chấp nhận trong sản phẩm | Neo4j/read model, giới hạn độ trễ mong muốn và theo dõi lag |
| Nhật ký hoạt động theo người dùng | Phụ thuộc API có phải hiển thị ngay sự kiện vừa phát sinh | Cassandra theo partition và CL phù hợp, hoặc trạng thái xác nhận từ nguồn chuẩn |
| Xử lý thanh toán hoặc khấu trừ số dư | Không được quyết định từ số liệu quá cũ | Cơ chế bảo đảm tính đúng đắn nghiệp vụ: conditional write/transaction và dữ liệu chuẩn |

Cùng một bản ghi có thể phục vụ hai đường đọc: **đường xác nhận có bảo đảm cao** và **đường hiển thị nhanh**. Tuy nhiên, nếu hai đường có độ mới khác nhau, API phải thể hiện rõ ở hợp đồng và UI. Không nên âm thầm thay đổi nguồn đọc từ primary sang replica chỉ vì một nút gặp sự cố mà không xét tác động đến tính đúng đắn.

### 9.1. Thiết kế cổng Java có ngữ nghĩa rõ ràng

Một interface kiểu `UserProgress findById(String id)` không cho biết độ mới của dữ liệu. Có thể tách những hợp đồng thực sự khác nhau:

```java
record ProgressView(String userId, String lessonId, String state,
                    long version) {}

interface ProgressReader {
    // Dùng cho xác nhận trực tiếp sau ghi; adapter phải đáp ứng mức độ mới.
    ProgressView readConfirmed(String userId, String lessonId);

    // Dùng cho dashboard, có thể trả bản đã đồng bộ chậm hơn.
    ProgressView readForDashboard(String userId, String lessonId);
}
```

Đây là ví dụ kiến trúc, **không** tự chứng minh một adapter trả dữ liệu mới. Mỗi implementation phải định nghĩa nguồn đọc, concern/CL/bookmark, timeout, cách xử lý khi không đạt freshness và kiểm thử tương ứng. Đặc biệt, không biến một timeout thành “không có dữ liệu”.

## 10. Khi kết hợp MongoDB, Redis, Cassandra và Neo4j: độ trễ đồng bộ ở tầng ứng dụng

Một ứng dụng có thể ghi **tiến độ chuẩn** trong MongoDB, cache số bài đã học trong Redis, lưu event feed trong Cassandra và cập nhật quan hệ/chỉ số trong Neo4j. Bốn nơi không mặc nhiên tham gia **một giao dịch phân tán duy nhất**. Vì vậy phải lựa chọn nguồn chuẩn, thứ tự cập nhật và cơ chế phục hồi.

```mermaid
flowchart LR
    API[Java API] --> M[(MongoDB: tiến độ chuẩn)]
    M --> O[Outbox / nguồn sự kiện bền vững]
    O --> W[Consumer có checkpoint]
    W --> R[(Redis: cache)]
    W --> C[(Cassandra: activity feed)]
    W --> N[(Neo4j: read model)]
    R --> UI[Dashboard / suggestion]
    C --> UI
    N --> UI
```

Điều kiện cần của sơ đồ là **ghi dữ liệu nghiệp vụ và sự kiện phải có ranh giới bền vững rõ ràng**. Có thể dùng transactional outbox trong cùng giao dịch MongoDB được hỗ trợ hoặc một cách lưu sự kiện bảo đảm gắn với thay đổi; không thể chỉ gọi “ghi MongoDB xong thì gửi message” và mặc định message luôn được phát nếu Java chết giữa chừng.

Worker đọc sự kiện và cập nhật các read model theo cơ chế có retry. Khi nhận trùng sự kiện sau timeout, nó phải xử lý **idempotent**, ví dụ lưu `eventId` đã áp dụng hoặc so sánh version để bỏ bản cũ. Với hai sự kiện cùng đối tượng đến sai thứ tự:

```text
Nguồn chuẩn MongoDB: version 12 (COMPLETED)
Sự kiện nhận ở Redis: version 12
Sự kiện trễ đến sau: version 11 (IN_PROGRESS)

Nếu ghi đè mù: Redis quay lại IN_PROGRESS.
Nếu cập nhật có điều kiện incomingVersion > storedVersion:
  sự kiện version 11 bị bỏ qua, cache giữ version 12.
```

So sánh version và ghi giá trị phải nằm trong **một ranh giới nguyên tử** phù hợp với datastore, nếu nhiều worker có thể cập nhật cùng key. Trên Redis, một script Lua hoặc cơ chế compare-and-set thích hợp có thể kiểm tra rồi cập nhật atomically trên một instance/slot phù hợp. Nếu version thể hiện thứ tự theo từng thực thể, cần bảo đảm nguồn tạo version duy nhất và monotonic trong phạm vi đó.

### 10.1. Độ mới có thể đo từ event version hoặc watermark

Không thể quản lý thứ không đo được. Một số chỉ số hữu ích:

| Tín hiệu | Đọc được điều gì? | Giới hạn |
| --- | --- | --- |
| `replicationLagSeconds` hoặc vị trí log/offset | Replica đang chậm bao lâu so với nguồn, khi hệ có metric phù hợp | Lag đo được không tự tương đương freshness của từng API |
| `sourceVersion - projectionVersion` | Read model đang thiếu bao nhiêu lần cập nhật của một thực thể | Version phải là thứ tự có ý nghĩa trong phạm vi so sánh |
| Tuổi sự kiện chưa xử lý lớn nhất | Backlog outbox/consumer đang trễ đến đâu | Cần theo dõi thêm số sự kiện và tốc độ xử lý |
| `lastUpdatedAt` / watermark | Mốc thời gian mà read model đã áp dụng | Đồng hồ giữa các node có thể lệch; timestamp phải được định nghĩa rõ |
| Tỷ lệ stale read theo mẫu kiểm chứng | Bao nhiêu request trả bản cũ hơn nguồn chuẩn | Kiểm tra liên tục có chi phí, cần lấy mẫu hợp lý |
| Độ trễ `p50/p95/p99` theo source và consistency | Giá của việc đợi dữ liệu mới hơn | Không thể tối ưu độ mới mà bỏ qua timeout và tải |

Nếu sản phẩm quy định “dashboard được trễ tối đa 5 giây”, cần xác định **5 giây tính từ thời điểm nào**, đo bằng đồng hồ hoặc version nào, và **hành vi khi vượt ngưỡng**: ẩn bản tóm tắt, chờ, đọc từ nguồn chuẩn hay trả lỗi có thể khôi phục. Một TTL bằng 5 giây **không bảo đảm** consumer sẽ cập nhật xong trong đúng 5 giây.

## 11. Lỗi, retry và failover: ba tình huống dễ bị nhầm

### 11.1. Đọc cũ nhưng không có lỗi kết nối

Java nhận HTTP/driver response thành công và một bản dữ liệu hợp lệ, chỉ khác version mong đợi. Đây là **stale read**, cần dùng mốc nhân quả, nguồn đọc phù hợp hoặc chính sách từ chối bản cũ. Tăng số lần retry đọc không có backoff hoặc không thay đổi đường đọc có thể chỉ tạo tải mà vẫn nhận cùng bản cũ.

### 11.2. Timeout sau ghi: kết quả có thể chưa xác định

Một request cập nhật có điều kiện đã tới server nhưng phản hồi bị mất. Gửi lại lệnh tăng `attemptCount` hoặc cập nhật nhiều nơi có thể tạo tác dụng phụ trùng. Phải phân biệt:

- **Ghi bị từ chối xác định:** nhận phản hồi điều kiện không thỏa, ví dụ version sai.
- **Ghi được xác nhận:** server trả thành công theo write concern/CL đã yêu cầu.
- **Kết quả ghi chưa xác định:** timeout hoặc mất kết nối không cho biết chắc đã áp dụng hay chưa.

Với nghiệp vụ quan trọng, dùng `operationId` ổn định, conditional write/version và tra cứu kết quả theo nguồn có bảo đảm phù hợp. Không lấy một bản đọc có khả năng stale làm căn cứ duy nhất để kết luận “ghi chưa thành công” rồi tạo thao tác mới.

### 11.3. Failover nhưng replica hoặc read model chưa bắt kịp

Khi node đổi vai trò, Redis/MongoDB/Neo4j có cơ chế riêng về routing và khả năng áp dụng các thay đổi; Cassandra điều phối qua replica theo topology/CL. Kết nối phục hồi không đảm bảo mọi bản đọc tức thời hội tụ. Một chính sách vận hành cần kiểm tra cả **đường ghi, đường đọc theo mức nhất quán, replication lag, checkpoint của consumer và khả năng đối soát**.

Không giảm mức bảo đảm một cách tự động khi sự cố kéo dài nếu nghiệp vụ không cho phép. Chẳng hạn, nếu một API kiểm tra quyền yêu cầu bản mới thì trả `503` trong lúc không thể đáp ứng có thể đúng hơn việc đọc một cache quá cũ rồi cho phép truy cập.

## 12. Kiểm thử stale read và độ trễ đồng bộ

Kiểm thử chỉ bằng một node và một kết nối gần như không bộc lộ lỗi replica lag. Cần có các bài kiểm thử tích hợp với topology và mức nhất quán tương ứng:

| Tình huống kiểm thử | Điều cần quan sát |
| --- | --- |
| Ghi rồi đọc từ primary và secondary MongoDB | Mức độ mới thay đổi thế nào theo read preference, read/write concern và causal session |
| Làm chậm secondary MongoDB hoặc tạm ngắt replication | Read-your-writes có được giữ khi session đợi mốc nhân quả? Timeout xảy ra ra sao? |
| Ghi Redis primary rồi đọc replica được cấu hình | Có cửa sổ stale read không? `WAIT` trả số replica xác nhận bao nhiêu? |
| Redis cache nhận event version 12 trước version 11 | Read model có giữ version mới nhất, tránh bị ghi lùi không? |
| Cassandra RF=3, một replica chậm | Đọc `LOCAL_ONE` và `LOCAL_QUORUM` có kết quả/độ trễ gì; điều gì xảy ra khi không đủ replica? |
| Neo4j ghi một giao dịch rồi đọc qua session/cluster khác | Có cần bookmark/causal chaining để giữ thứ tự quan sát không? |
| Worker cập nhật graph/cache chết sau ghi nhưng trước ACK | Xử lý lại có idempotent không; backlog và độ trễ có trở về ngưỡng mong muốn không? |
| Client timeout sau conditional write | Đối soát qua operation ID có phân biệt được thành công trước đó và conflict thật không? |

Không tạo một test chỉ xác nhận mã đã gọi `LOCAL_QUORUM` hoặc `ReadConcern.MAJORITY`; phải kiểm tra **hành vi nhìn thấy từ API** và các trường hợp lỗi. Unit test của Java có thể xác nhận chính sách fallback/retry, nhưng chỉ integration test với môi trường có bản sao và lỗi mạng mới cho thấy đầy đủ đặc điểm nhân bản.

Đối với sản xuất, hãy quan sát thời gian phục hồi, khoảng trễ `p95/p99`, số lần vượt freshness budget và các yêu cầu bị trả lỗi do chưa có bản đọc đủ mới. Tăng tần suất probe hoặc dùng `PROFILE/explain` không có liên quan trực tiếp tới stale read; truy vấn nhanh bằng index vẫn có thể trả dữ liệu cũ.

## 13. Bài tập vận dụng: người học hoàn thành bài và đọc ngay tiến độ

Một nền tảng học tập Java có tình huống:

1. `POST /users/u42/lessons/l17/complete` cập nhật MongoDB nguồn chuẩn từ `IN_PROGRESS` version `7` thành `COMPLETED` version `8` và trả thành công.
2. Redis cache `progress:u42:l17` vẫn đang ở version `7` vì worker cập nhật chậm.
3. Một API đọc dashboard dùng Redis, trong khi API xác nhận hoàn thành cần đọc dữ liệu mới nhất theo bảo đảm đã công bố.
4. Sau vài giây, Redis nhận event version `8`; tiếp theo một message cũ version `7` bị phát lại.
5. Một số người dùng khác đọc activity feed từ Cassandra và gợi ý từ Neo4j, hai read model này có thể cập nhật trễ.

Hãy giải thích:

1. Điểm nào trong luồng minh họa **độ trễ đồng bộ ứng dụng**, điểm nào có thể là **replication lag nội bộ** của một database?
2. API xác nhận vừa ghi cần dùng nguồn/mức nhất quán nào để thực hiện read-your-writes? Tại sao chỉ dựa vào TTL Redis không đủ?
3. Khi Redis nhận event version `7` sau version `8`, làm sao ngăn dashboard quay về trạng thái cũ?
4. Với MongoDB, khác nhau giữa `readPreference: secondaryPreferred`, `readConcern: majority` và causally consistent session là gì?
5. Với Cassandra RF=3, đọc `LOCAL_ONE` sau ghi `LOCAL_QUORUM` có thể gặp stale read không? Khi nào `LOCAL_QUORUM` có ích, và vì sao không tự động gọi nó linearizable?
6. Nếu Neo4j read model trễ, có được dùng kết quả này để kiểm tra quyền truy cập vừa bị thu hồi không?
7. Khi một request ghi timeout, vì sao một bản đọc cũ không chứng minh ghi đã thất bại?

**Gợi ý đối chiếu:** MongoDB là nguồn chuẩn của tiến độ; Redis trễ vì consumer là độ trễ read model, ngay cả khi Redis node tự đồng bộ đầy đủ. API xác nhận dùng đường đọc đáp ứng read-your-writes như cùng phiên nhân quả với điều kiện đọc/ghi phù hợp hoặc đọc authoritative source theo hợp đồng; Redis cache nên có version và nguyên tắc chỉ áp dụng sự kiện mới hơn. Với Cassandra, `LOCAL_ONE` vẫn có thể chọn replica trễ; quorum giúp các tập phản hồi giao nhau theo điều kiện nhất định, nhưng không thay thế LWT cho những điều kiện cần đồng thuận. Graph gợi ý có thể trễ nếu nghiệp vụ cho phép; kiểm tra quyền cần nguồn đủ mới. Khi ghi timeout, tra cứu operation ID/phiên bản theo một đường đọc có bảo đảm thay vì suy từ cache cũ.

## 14. Ghi nhớ khi thiết kế truy cập NoSQL phân tán

**Nhân bản tăng khả năng chịu lỗi nhưng không xóa bỏ sự khác biệt về thời điểm mỗi bản sao thấy dữ liệu mới.** Một ghi đã được xác nhận và một đọc đủ mới là hai điều kiện riêng: phải biết nơi ghi, nơi đọc, mức xác nhận, mức nhất quán và mốc nhân quả hoặc phiên bản cần quan sát.

Trong ứng dụng Java, hãy gắn **freshness requirement** với từng use case: khi cần đọc ngay ghi của chính mình thì dùng đường đọc và mốc nhân quả phù hợp; khi cho phép dữ liệu trễ thì đo lag và có chính sách khi vượt ngưỡng. Với MongoDB, xét replica set, read preference, write/read concern và causal session; với Redis, hiểu replication bất đồng bộ, giới hạn của `WAIT` và độ mới của cache; với Cassandra, phối hợp RF và consistency level, hiểu quorum và reconciliation; với Neo4j, dùng routing/bookmark cho chuỗi thao tác có quan hệ nhân quả. Khi có nhiều datastore, phải xác định nguồn chuẩn, cập nhật read model có version, khử trùng sự kiện và có quy trình phục hồi sau gián đoạn.
