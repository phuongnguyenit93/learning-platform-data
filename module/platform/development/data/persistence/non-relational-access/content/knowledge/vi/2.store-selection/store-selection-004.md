# Yêu cầu về tính nhất quán, độ bền và phạm vi giao dịch

> **Học phần:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — truy cập dữ liệu NoSQL từ ứng dụng Java. Trong chương **Lựa chọn kho dữ liệu**, bài này xây dựng cách xác định yêu cầu về tính nhất quán, độ bền và giao dịch trước khi chọn giữa document store (MongoDB), key-value store (Redis), wide-column store (Cassandra) và graph database (Neo4j).

Một hệ thống có thể đọc/ghi rất nhanh nhưng vẫn chọn sai kho dữ liệu nếu không biết **khi nào dữ liệu mới phải xuất hiện**, **một ghi nhận đã được xác nhận có thể mất trong sự cố nào** và **những thay đổi nào phải thành công hoặc thất bại cùng nhau**. Ba câu hỏi đó quyết định nhiều hơn tên gọi “NoSQL”.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển yêu cầu nghiệp vụ thành hợp đồng rõ ràng về mức độ mới của dữ liệu, độ bền sau ghi và phạm vi giao dịch.
2. Phân biệt *consistency của các bản sao*, *consistency của bất biến nghiệp vụ*, *atomicity* và *isolation*; tránh suy luận rằng một tùy chọn “quorum” tự động giải quyết mọi vấn đề.
3. Giải thích ý nghĩa của xác nhận ghi (acknowledgement), bản sao, nhật ký bền vững, sao lưu và các chỉ số RPO/RTO.
4. So sánh các cơ chế liên quan trong MongoDB, Redis, Cassandra và Neo4j; biết nơi cần dùng giao dịch nhiều bản ghi hoặc thiết kế lại ranh giới dữ liệu.
5. Thiết kế thao tác Java an toàn trước cạnh tranh đồng thời, timeout, retry và trạng thái “không biết ghi đã thành công hay chưa”.

## 2. Bắt đầu bằng một hợp đồng dữ liệu

Cùng một ứng dụng thương mại điện tử có nhiều loại dữ liệu với yêu cầu khác nhau:

| Nghiệp vụ | Bất biến và khả năng nhìn thấy dữ liệu | Độ bền sau xác nhận | Ranh giới cập nhật |
| --- | --- | --- | --- |
| Giữ hàng của một SKU | Không cho số lượng tồn giảm dưới 0; hai yêu cầu đồng thời không được cùng lấy đơn vị hàng cuối | Sau khi báo giữ thành công, mất một tiến trình ứng dụng không làm mất lệnh giữ | Đọc điều kiện và trừ tồn phải là **một thao tác nguyên tử** |
| Tạo đơn hàng kèm trừ tồn | Không được có đơn đã xác nhận mà tồn chưa được xử lý theo thiết kế nghiệp vụ | Bằng chứng đơn hàng phải tồn tại sau sự cố đã định nghĩa | Nhiều bản ghi cần **một giao dịch** hoặc một quy trình phân tán có bù trừ |
| Bộ đếm lượt xem | Có thể hiển thị số liệu trễ vài giây; có thể tổng hợp lại | Có thể chấp nhận mất một phần số đếm gần nhất nếu có nguồn tái tạo | Một khóa/đếm, không cần giao dịch đa bản ghi |
| Quan hệ bạn bè trên đồ thị | Khi xác nhận kết nối, nút và cạnh cần thỏa ràng buộc nghiệp vụ | Quan hệ đã xác nhận cần sống sót qua sự cố máy chủ dự kiến | Nhiều nút/cạnh trong cùng cơ sở dữ liệu đồ thị |
| Sự kiện đo lường | Người đọc chấp nhận dữ liệu đến chậm; không được nhân đôi sự kiện khi gửi lại | Phải biết mất tối đa bao nhiêu sự kiện trong lỗi nút/vùng | Ghi theo khóa phân vùng, bảo đảm xử lý lặp bằng mã sự kiện |

Viết hợp đồng dưới dạng kiểm chứng được thay vì ghi “cần consistency cao”:

- **Visibility:** Sau khi API trả `201 Created`, phiên của người tạo phải đọc lại được đơn hàng; màn hình thống kê được phép chậm tối đa 5 giây.
- **Invariant:** `available >= 0` tại mọi thời điểm được hệ thống xác nhận. Bất biến phải được bảo vệ bởi cơ chế đồng thời thực sự, không chỉ bằng `if` trong Java.
- **Durability:** Sau khi phản hồi thành công, hệ thống phải chịu được lỗi một nút dữ liệu theo cấu hình triển khai; yêu cầu riêng nếu muốn chịu mất cả vùng.
- **Atomic scope:** Thay đổi của đơn và bản ghi tồn phải cùng được commit, hoặc hệ thống phải thể hiện rõ trạng thái trung gian để bù trừ.
- **Failure contract:** Nếu client timeout sau khi gửi lệnh, có thể truy vấn bằng `requestId` để xác định kết quả mà không thực hiện hiệu ứng hai lần.
- **SLO:** Đặt giới hạn độ trễ p95/p99, tải, tỷ lệ lỗi, mức sẵn sàng và điều kiện mạng có thể gặp.

Hai thông số thường đi cùng yêu cầu độ bền:

- **RPO (Recovery Point Objective):** Lượng dữ liệu tối đa có thể mất khi khôi phục, thường diễn tả bằng thời gian hoặc số sự kiện. RPO = 0 là yêu cầu rất mạnh, phải gắn với một loại sự cố cụ thể.
- **RTO (Recovery Time Objective):** Khoảng thời gian tối đa để dịch vụ khôi phục hoạt động, khác với lượng dữ liệu bị mất.

## 3. “Tính nhất quán” có nhiều nghĩa

### 3.1. Tính nhất quán của bản sao: một lần ghi được nhìn thấy lúc nào?

Khi dữ liệu được sao chép tới nhiều nút, một lần đọc có thể đi tới nút chưa nhận cập nhật. Những mô hình cần phân biệt:

| Mô hình / bảo đảm | Ý nghĩa thực tế | Ví dụ cần cân nhắc |
| --- | --- | --- |
| **Linearizability** | Mỗi thao tác trên đối tượng có vẻ xảy ra tại một thời điểm duy nhất giữa lúc bắt đầu và kết thúc; đọc bắt đầu sau ghi thành công phải thấy kết quả của ghi đó | Khóa điều phối, quyết định sở hữu tài nguyên |
| **Strong consistency** | Tên gọi chung, cần hỏi chính xác là linearizable, serializable, hay đọc bản sao mới nhất theo một chính sách cụ thể | Không dùng từ “strong” làm điều kiện kiểm thử |
| **Read-your-writes** | Một phiên đọc thấy chính các ghi đã thành công của phiên ấy | Người mua vừa tạo đơn phải thấy đơn |
| **Monotonic reads** | Cùng một phiên không nhìn thấy dữ liệu lùi về phiên bản cũ hơn sau khi đã thấy phiên bản mới | Đổi giữa các read replica |
| **Causal consistency** | Những thao tác có quan hệ nhân quả được quan sát theo đúng thứ tự; không nhất thiết mọi thao tác độc lập đều có một thứ tự toàn cục | Ghi bình luận sau khi tạo bài viết |
| **Eventual consistency** | Nếu ngừng ghi và mạng hồi phục, các bản sao cuối cùng hội tụ; trong thời gian chuyển tiếp có thể đọc giá trị cũ | Bảng đếm, gợi ý, dữ liệu cache |

**Linearizability** nói về thứ tự theo thời gian thực của thao tác; **serializability** nói về tính tương đương với một lịch thực hiện tuần tự của *các giao dịch*. Một hệ thống có thể cung cấp isolation ở mức snapshot cho giao dịch mà không đạt serializable trong mọi tình huống.

### 3.2. Tính nhất quán của bất biến nghiệp vụ

Đây là chữ **C** trong ACID: mọi giao dịch được commit phải giữ dữ liệu thỏa các ràng buộc được định nghĩa. Ví dụ, khi chuyển tiền, tổng tiền ở hai tài khoản không tự tăng hoặc giảm; khi đặt hàng, tồn kho không âm.

Việc đọc từ quorum hoặc chọn nút primary **không tự động** bảo vệ ràng buộc nhiều bản ghi. Nếu ứng dụng đọc `stock = 1`, kiểm tra trong Java rồi gửi một lệnh trừ sau đó, hai luồng có thể cùng vượt qua bước kiểm tra. Cần cập nhật có điều kiện ngay trong storage, transaction thích hợp hoặc mô hình dữ liệu khác.

### 3.3. Replica quorum không phải là giao dịch

Với replication factor `RF`, một số hệ dùng mức đọc `R` và mức ghi `W`. Điều kiện `R + W > RF` tạo sự giao nhau về mặt tập nút *trong những giả định cụ thể*. Nhưng nó không mặc nhiên cung cấp linearizability, thứ tự cập nhật xuyên khóa, isolation, hay tự động xử lý đồng hồ và ghi đồng thời. Cassandra còn dùng cơ chế hòa giải phiên bản và có đường xử lý riêng cho lightweight transaction.

Tương tự, CAP đề cập lựa chọn giữa **consistency và khả năng phục vụ một số yêu cầu khi xảy ra network partition**. Không thể gắn nhãn cố định “CP” hay “AP” cho mọi API của một sản phẩm: kết quả phụ thuộc topology, mức nhất quán được chọn, cách định tuyến và thao tác cụ thể. Trong điều kiện mạng bình thường, đánh đổi độ trễ với consistency vẫn tồn tại.

## 4. Độ bền: thành công ở tầng nào?

Hãy tách các mốc sau:

1. Lệnh đã tới tiến trình máy chủ.
2. Máy chủ đã áp dụng thay đổi vào cấu trúc dữ liệu trong bộ nhớ.
3. Thay đổi đã được ghi vào log/bộ nhớ bền vững theo chính sách fsync.
4. Một số bản sao đã nhận và xác nhận ghi.
5. Ứng dụng nhận phản hồi thành công.
6. Dữ liệu đã có bản sao dự phòng, bản sao lưu và quy trình khôi phục có kiểm chứng.

Các mốc không đồng nghĩa. “Đã tới hai replica” có thể chưa đồng nghĩa “hai replica đã fsync”. “Đã fsync ở một máy” không đảm bảo chịu được mất cả máy nếu không có bản sao. “Có ba bản sao” cũng không thay thế backup khi xóa nhầm hoặc dữ liệu bị mã hóa hỏng.

| Cơ chế | Bảo vệ chủ yếu | Giới hạn cần làm rõ |
| --- | --- | --- |
| Journal / write-ahead log / commit log | Khôi phục thay đổi sau khi tiến trình hoặc nút khởi động lại | Phụ thuộc chính sách flush/fsync và trạng thái ổ đĩa |
| Xác nhận ghi từ nhiều bản sao | Giảm rủi ro mất dữ liệu khi một nút hỏng | Bản sao có thể cùng lỗi do nguồn điện, rack hoặc vùng |
| AOF / snapshot | Khôi phục trạng thái của hệ lưu trong bộ nhớ | Mức mất dữ liệu phụ thuộc chế độ đồng bộ và thời điểm snapshot |
| Backup được thử restore | Khôi phục sau xóa nhầm, hỏng dữ liệu, mất cụm | Tần suất backup tạo ra RPO riêng; restore cần thời gian |
| Idempotency và audit log | Kiểm soát phát lại yêu cầu, giải quyết ghi không rõ kết quả | Không thay thế ghi bền vững của dữ liệu gốc |

**Ví dụ:** Redis bật AOF với `appendfsync everysec` thường đánh đổi một khoảng mất cập nhật gần thời điểm sự cố để đạt throughput; đó không phải lời cam kết cứng “chỉ mất đúng 1 giây”. MongoDB `writeConcern: "majority"` đòi ghi được xác nhận bởi đa số thành viên có quyền bỏ phiếu theo cấu hình, nhưng mức chịu lỗi còn phụ thuộc phân bố replica và chính sách journaling. Cassandra cần xét cả consistency level, replication factor lẫn cách đồng bộ commit log. Neo4j có giao dịch ACID trong một database, song mức chịu mất nút/vùng vẫn phụ thuộc cách triển khai cluster.

Khi định nghĩa “không được mất dữ liệu”, luôn nêu rõ tình huống: **crash một process, mất một node, mất một availability zone, mất một region, mất kết nối mạng, hoặc thao tác xóa nhầm**. Các tình huống này dẫn tới thiết kế khác nhau.

## 5. Phạm vi giao dịch và mức cô lập

Bốn thuộc tính ACID cần hiểu đúng:

- **Atomicity:** Các thay đổi trong ranh giới giao dịch được commit cùng nhau hoặc không được commit.
- **Consistency:** Những ràng buộc dữ liệu được giữ nếu transaction và ứng dụng khai báo/thi hành chúng đúng.
- **Isolation:** Các giao dịch đồng thời ảnh hưởng nhau đến mức nào; snapshot isolation không loại bỏ mọi trường hợp write skew.
- **Durability:** Transaction đã được xác nhận sẽ sống sót theo chính sách lưu trữ và failure model.

Trước khi chọn store, hãy vẽ ranh giới dữ liệu cần nguyên tử. Đây có thể là một document, một key, một partition, nhiều document trong cùng MongoDB deployment, hoặc một tập nút/cạnh trong một Neo4j database. **Giao dịch giữa MongoDB + Redis + Cassandra + Neo4j không tự nhiên trở thành một transaction duy nhất.** Nếu phải phối hợp nhiều hệ, dùng outbox, saga và thao tác bù trừ có theo dõi trạng thái.

### 5.1. So sánh theo cơ chế thực tế

| Hệ lưu trữ | Khả năng kiểm soát đọc/ghi | Độ bền cần cấu hình | Ranh giới nguyên tử/giao dịch | Điểm dễ hiểu sai |
| --- | --- | --- | --- | --- |
| **MongoDB** — document | `readConcern`, `readPreference`, `writeConcern`; có `"linearizable"` cho những đọc một document phù hợp điều kiện | `w: "majority"`, journal theo chính sách triển khai, topology replica set/sharded cluster | Thao tác trên **một document** nguyên tử; hỗ trợ transaction **nhiều document/collection** trong deployment hỗ trợ | `readConcern: "majority"` không tự nó đồng nghĩa mọi đọc đều linearizable; transaction snapshot không tự giải quyết mọi write skew |
| **Redis** — key-value/in-memory | Lệnh đơn trên instance được xử lý tuần tự; đọc từ replica có thể trễ vì replication thường bất đồng bộ | RDB, AOF và `appendfsync`; có thể dùng `WAIT` để chờ replica xác nhận đã nhận ghi | Lệnh đơn nguyên tử; `MULTI/EXEC` và Lua tạo nhóm thao tác nguyên tử về thực thi trên server; `WATCH` hỗ trợ optimistic concurrency | `MULTI/EXEC` không tự rollback các lệnh đã chạy khi lệnh sau báo lỗi; `WAIT` không biến Redis thành hệ commit đồng thuận hoặc tự bảo đảm fsync |
| **Cassandra** — wide-column | `ONE`, `LOCAL_QUORUM`, `QUORUM`, `ALL` tùy topology; `SERIAL`/`LOCAL_SERIAL` cho LWT | Replication factor, commit log và chính sách flush; cần tính riêng mỗi datacenter | Cập nhật ở granularity row/partition; `IF ...` dùng lightweight transaction để so sánh và ghi có điều kiện trong phạm vi hỗ trợ | Logged batch không cung cấp isolation và rollback kiểu SQL cho nhiều partition; quorum thường không thay thế LWT |
| **Neo4j** — graph | Giao dịch đọc/ghi với driver routing; bookmarks giúp giữ thứ tự nhân quả giữa phiên | Log, lưu trữ bền vững, cluster và backup theo cấu hình | ACID transaction cho nhiều nút/cạnh trong **một database** | Không suy ra transaction nguyên tử xuyên nhiều database hoặc dịch vụ bên ngoài; bookmark không phải transaction phân tán |

Bảng chỉ trình bày **cơ chế có thể cấu hình**, chưa phải cam kết của một deployment cụ thể. Khi vận hành phải xác định phiên bản, loại cluster, tài nguyên lưu trữ, số replica, vị trí datacenter và tham số driver.

### 5.2. Thiết kế theo ranh giới dữ liệu

- **MongoDB:** Nếu mọi dữ liệu cần đồng bộ nằm gọn trong một document với kích thước và mẫu truy vấn hợp lý, thao tác đơn document thường đơn giản hơn transaction nhiều document. Khi một bất biến thực sự trải trên nhiều document, dùng transaction và đánh giá chi phí lock, retry, độ trễ.
- **Redis:** Đưa phép kiểm tra và cập nhật liên quan vào **một lệnh, script hoặc transaction với `WATCH`**. Với Redis Cluster, các khóa của thao tác nhiều khóa cần thỏa quy tắc cùng hash slot. Dùng Redis làm cache/lock/đếm cần phân tích cả mất ghi sau failover.
- **Cassandra:** Thiết kế schema theo truy vấn và partition key. LWT hỗ trợ compare-and-set có điều kiện, nhưng tốn chi phí đồng thuận; không lấy logged batch xuyên nhiều partition làm cơ chế giữ bất biến kế toán.
- **Neo4j:** Dùng transaction để cập nhật nhiều quan hệ/nút có liên quan trong cùng database; bổ sung constraint và quy tắc xử lý concurrent update để bảo vệ tính hợp lệ.

## 6. Ví dụ triển khai từ ứng dụng Java

Các đoạn code dưới đây minh họa phần quan trọng của hợp đồng dữ liệu; giả định driver đã được cấu hình và các biến `client`, `session`, collection, khóa nghiệp vụ đã tồn tại. Cần kiểm tra API theo phiên bản driver đang dùng khi đưa vào dự án.

### 6.1. MongoDB: giữ bất biến tồn kho và tạo đơn cùng transaction

Nếu chỉ cần trừ tồn một document, thao tác `updateOne` có điều kiện `available >= qty` là đủ để tránh hai request cùng lấy phần hàng cuối. Khi phải **tạo đơn và trừ tồn nguyên tử**, dùng transaction nhiều document:

```java
TransactionOptions options = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .build();

try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        UpdateResult stock = inventory.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", sku),
                Filters.gte("available", quantity)
            ),
            Updates.inc("available", -quantity)
        );

        if (stock.getModifiedCount() != 1) {
            throw new IllegalStateException("Khong du ton kho");
        }

        orders.insertOne(
            session,
            new Document("_id", orderId)
                .append("sku", sku)
                .append("quantity", quantity)
                .append("status", "CONFIRMED")
        );
        return null;
    }, options);
}
```

Bất biến được thực thi **bên trong MongoDB**, không dựa vào một lần đọc rồi tính toán ở Java. Mã đơn hàng `orderId` cần duy nhất (có unique index) và request cần có cơ chế idempotency. Callback của `withTransaction` có thể được gọi lại khi driver retry lỗi tạm thời; không gửi email, tính phí dịch vụ ngoài hoặc phát thông báo trực tiếp bên trong callback. Khi cần phát sự kiện “đơn đã tạo”, ghi outbox cùng transaction và phát sau commit.

### 6.2. Redis: kiểm tra và trừ tồn trong một script nguyên tử

Không thực hiện hai lệnh tách biệt kiểu `GET stock`, kiểm tra trong Java, rồi `DECRBY`; giữa hai lệnh, request khác có thể thay đổi số lượng. Một Lua script chạy nguyên tử trên Redis server đối với các lệnh nó thực hiện:

```java
String reserveScript = """
    local current = tonumber(redis.call('GET', KEYS[1]) or '0')
    local requested = tonumber(ARGV[1])
    if current < requested then
        return 0
    end
    redis.call('DECRBY', KEYS[1], requested)
    return 1
    """;

Long reserved = redisCommands.eval(
    reserveScript,
    ScriptOutputType.INTEGER,
    new String[] {"stock:" + sku},
    String.valueOf(quantity)
);

if (reserved != 1L) {
    throw new IllegalStateException("Khong du ton kho");
}
```

Phép kiểm tra và trừ tồn sẽ không bị xen ngang bởi lệnh khác trên instance đang thực thi. Nhưng **atomicity trong bộ nhớ không đồng nghĩa durability sau failover**. Nếu kết quả này là cơ sở xác nhận đơn hàng có giá trị pháp lý/tài chính, cần thiết kế nguồn lưu bền vững và cách hòa giải khi Redis đổi primary. Script cũng không cung cấp rollback tổng quát nếu bản thân script ghi một phần rồi phát sinh lỗi; nên viết ngắn, xác thực tham số và kiểm soát lỗi trước cập nhật.

### 6.3. Cassandra: compare-and-set bằng lightweight transaction

Một trường hợp phù hợp là cập nhật có điều kiện trên **cùng partition key**. Giá trị kỳ vọng được đọc trước; lệnh CAS chỉ thành công nếu trạng thái vẫn khớp.

```java
PreparedStatement prepared = cassandraSession.prepare(
    "UPDATE stock_by_sku " +
    "SET available = ? " +
    "WHERE sku = ? " +
    "IF available = ?"
);

BoundStatement statement = prepared.bind(newAvailable, sku, expectedAvailable)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row result = cassandraSession.execute(statement).one();
boolean applied = result != null && result.getBoolean("[applied]");

if (!applied) {
    // Đọc lại trạng thái và quyết định thử lại theo quy tắc nghiệp vụ.
}
```

LWT có chi phí cao hơn ghi thông thường do thực hiện giao thức đồng thuận. `LOCAL_QUORUM` và `LOCAL_SERIAL` chỉ thích hợp khi giả định topology, datacenter và yêu cầu consistency tương ứng được thỏa mãn. Nếu cần điều kiện xuyên nhiều partition, thiết kế lại aggregate hoặc áp dụng workflow thay vì coi nhiều LWT riêng lẻ là một transaction.

### 6.4. Neo4j: thay đổi quan hệ trong một transaction

Khi nghiệp vụ dựa vào quan hệ, transaction của Neo4j cho phép gộp nhiều thay đổi trên graph vào một đơn vị commit:

```java
try (org.neo4j.driver.Session session =
         neo4jDriver.session(SessionConfig.forDatabase("neo4j"))) {

    String followedId = session.executeWrite(tx -> {
        var result = tx.run(
            "MATCH (a:User {id: $source}), (b:User {id: $target}) " +
            "MERGE (a)-[:FOLLOWS]->(b) " +
            "SET a.updatedAt = datetime() " +
            "RETURN b.id AS id",
            Map.of("source", sourceId, "target", targetId)
        );
        return result.single().get("id").asString();
    });
}
```

`executeWrite` có cơ chế retry đối với một số lỗi tạm thời; callback phải tránh side effect bên ngoài graph. Đặt uniqueness constraint phù hợp trên `:User(id)`, kiểm soát tình huống hai đỉnh không tồn tại và dùng bookmark/session thích hợp nếu phiên đọc kế tiếp cần thấy thay đổi vừa ghi trên cluster.

## 7. Bảng ra quyết định theo yêu cầu

| Trường hợp | Hợp đồng tối thiểu | Hướng thiết kế đáng khảo sát | Khi nào cần cân nhắc lại |
| --- | --- | --- | --- |
| Hồ sơ người dùng là một document | Update nguyên tử một hồ sơ, đọc lại phiên bản vừa ghi | MongoDB document + conditional update; read/write concern theo SLO | Nhiều hồ sơ phải cùng thỏa một bất biến |
| Cache phiên đăng nhập có TTL | Một khóa cập nhật nguyên tử, chấp nhận mất cache và tái tạo | Redis `SET ... NX EX` hoặc thao tác khóa tương ứng | Cache thực chất là nơi duy nhất lưu quyền truy cập không thể khôi phục |
| Bộ đếm / bảng xếp hạng | Update nhanh, chịu được phục hồi bằng nguồn sự kiện | Redis với AOF/replica phù hợp, hoặc pipeline tổng hợp | Không được mất một đơn vị đếm nào trong mọi kiểu lỗi |
| Sự kiện lớn, ghi phân tán | Scale theo partition; RPO, cấp đọc/ghi và chống gửi trùng rõ ràng | Cassandra với partition key, replication factor và consistency level được kiểm chứng | Có transaction nhiều partition và isolation mạnh |
| Mối quan hệ cần cập nhật nhiều cạnh | Giữ constraint graph và commit cùng nhau | Neo4j transaction trong một database | Cần commit đồng thời với thanh toán hay một store khác |
| Đơn hàng và tồn kho | Không có đơn xác nhận nếu cập nhật tồn liên quan chưa hoàn thành | MongoDB transaction nếu dữ liệu cùng deployment; hoặc workflow trạng thái + outbox/saga | Giao dịch trải nhiều loại store, nhiều dịch vụ, yêu cầu throughput quá cao cho transaction |

**Không chọn chỉ từ bảng này.** Chạy thử với phân bố khóa, mẫu truy vấn, số replica, sự cố và độ trễ thực tế; cùng một công nghệ có thể phù hợp hoặc không tùy contract của từng nghiệp vụ.

## 8. Timeout, retry và kết quả ghi chưa xác định

Đây là trường hợp thường xuyên gây trùng đơn hoặc trừ tiền hai lần:

```mermaid
sequenceDiagram
    participant J as Ứng dụng Java
    participant D as Kho dữ liệu
    J->>D: Ghi với requestId = R123
    D->>D: Ghi/commit thành công
    D--xJ: Phản hồi bị mất trên mạng
    Note over J: Timeout không chứng minh ghi thất bại
    J->>D: Truy vấn hoặc retry với R123
    D->>D: Kiểm tra idempotency, đối chiếu kết quả
    D-->>J: Trả trạng thái đã có
```

Nguyên tắc xử lý:

1. **Gán mã idempotency bền vững** theo thao tác nghiệp vụ (`orderId`, `paymentRequestId`, `eventId`); đặt unique constraint hoặc cơ chế compare-and-set phù hợp. Redis TTL key chỉ chống lặp trong khoảng TTL và theo khả năng sống sót của Redis.
2. **Tách “thất bại chắc chắn” khỏi “chưa biết kết quả”.** Timeout có thể xảy ra sau commit. Trước khi retry một tác vụ không lặp an toàn, đọc lại trạng thái bằng mã nghiệp vụ.
3. **Retry có giới hạn**, dùng backoff + jitter; chỉ retry lỗi tạm thời theo tài liệu driver. Lỗi validation, vi phạm unique, không đủ hàng không tự khắc phục bằng retry vô hạn.
4. **Đừng phát tác động ngoài transaction trong callback được tự động retry.** Dùng outbox hoặc hàng đợi với consumer idempotent nếu cần email, thanh toán, sự kiện tích hợp.
5. **Phân biệt read/write consistency với failover semantics.** Sau chuyển primary, kiểm tra lại dữ liệu có đúng phiên bản, token hoặc thứ tự mong muốn hay không.
6. **Quan sát được quyết định của storage:** Ghi log requestId, attempt, consistency level, read/write concern, trạng thái commit, error code, latency, số lần retry. Tránh log bí mật và dữ liệu cá nhân thô.

## 9. Kiểm chứng bằng thí nghiệm và tiêu chí chấp nhận

Lý thuyết consistency chỉ hữu ích khi được kiểm tra trong deployment dự kiến. Với mỗi ràng buộc, nêu đầu vào, sự cố và kết quả được phép:

| Thử nghiệm | Cách tiến hành | Tiêu chí quan sát |
| --- | --- | --- |
| Cạnh tranh giữ hàng | 100 request đồng thời giữ 1 sản phẩm còn 1 đơn vị | Có đúng 1 lần thành công; tồn không âm |
| Read-your-writes | Ghi thành công, ngay lập tức đọc qua đường định tuyến production | Đọc được phiên bản vừa ghi nếu hợp đồng yêu cầu |
| Timeout sau commit | Chặn/mất response sau khi server commit; gửi lại cùng `requestId` | Không sinh hai đơn/hai lần trừ tiền; có đường truy vấn kết quả |
| Mất một node | Sau ACK, dừng một node dữ liệu và chuyển phục vụ sang node khác | Không mất dữ liệu vượt RPO đã cam kết; RTO đạt mục tiêu |
| Lỗi đồng thời đa vùng | Cắt kết nối giữa các datacenter theo kịch bản vận hành | Các operation cần từ chối hoặc chấp nhận được hành xử đúng theo policy |
| Khôi phục backup | Restore vào môi trường riêng rồi kiểm tra tính toàn vẹn | RPO/RTO và liên kết nghiệp vụ được kiểm chứng thực tế |
| Độ trễ của mức consistency | Benchmark `ONE` so với `LOCAL_QUORUM`, đơn document so với transaction, v.v. | Đo p95/p99, timeout, throughput và số lần retry dưới tải phù hợp |

Với môi trường thử nghiệm Cassandra, số replica và datacenter phải khớp ý nghĩa của consistency level; với MongoDB cần triển khai replica set/sharded cluster phù hợp mới kiểm thử chính xác transaction và write concern; với Redis cần thử đúng chế độ AOF/replica/failover; với Neo4j kiểm tra session routing, bookmark và cluster thực tế.

## 10. Bài tập thiết kế

**Bối cảnh:** Dịch vụ Java quản lý kho, tạo đơn hàng, hiển thị số lượt xem và đề xuất người dùng kết bạn. Hệ thống dự kiến dùng MongoDB, Redis, Cassandra và Neo4j.

Hãy lập bảng cho từng loại dữ liệu với các trường:

```text
operation
business_invariant
max_acceptable_staleness
atomic_scope
failure_model
rpo / rto
write_ack_policy
retry_and_idempotency_rule
test_that_proves_the_contract
```

Đánh giá ba thay đổi yêu cầu:

1. **Lượt xem chỉ dùng để hiển thị:** Nếu mất số đếm trong lần reboot gần nhất thì có thể tổng hợp lại. Bạn có cần transaction nhiều khóa không? Chính sách AOF/snapshot, backup, retry phải đáp ứng điều gì?
2. **Giữ món hàng cuối cùng:** Hai người đặt cùng một SKU đồng thời. Chứng minh thao tác kiểm tra và giảm tồn không có race condition. Nếu cần ghi đơn hàng ở collection khác, ranh giới giao dịch thay đổi ra sao?
3. **Luồng gợi ý bạn bè:** Kết nối `FOLLOWS` đã commit nhưng replica đọc còn chậm. Ứng dụng cần bảo đảm “tôi vừa theo dõi thì tôi nhìn thấy ngay”; dùng session, bookmark và đường định tuyến đọc thế nào? Điều gì xảy ra khi người dùng chuyển thiết bị?

**Gợi ý tự kiểm tra:** Một phương án có thể chọn Redis để tăng tốc đếm có nguồn tái tạo; MongoDB conditional update/transaction cho đơn và tồn khi đặt chung database; Neo4j transaction và causal bookmark cho quan hệ; Cassandra cho luồng sự kiện khối lượng lớn nếu schema theo partition và consistency contract được chấp nhận. Mỗi lựa chọn đều phải chứng minh bằng failure test, không chỉ bằng tên công nghệ.

## 11. Những lỗi thiết kế cần nhận diện

- Đọc giá trị, kiểm tra bằng Java, rồi cập nhật riêng và cho rằng đã bảo vệ được invariant đồng thời.
- Coi `w: "majority"`, `LOCAL_QUORUM` hoặc `WAIT` là tên gọi thay thế nhau của “ACID”.
- Cho rằng mọi giao dịch có snapshot isolation đều serializable.
- Dùng transaction/batch nhiều khóa hoặc nhiều partition như một transaction phân tán có rollback khi công nghệ không cấp bảo đảm đó.
- Xem ACK từ driver là cam kết tồn tại qua mọi sự cố, không định nghĩa failure model, disk flush, replication và RPO.
- Retry mọi timeout bằng cách gọi lại phép `INCR`, trừ tồn, tạo đơn hoặc thanh toán mà không có idempotency.
- Chỉ kiểm tra lúc mọi node khỏe mạnh; bỏ qua read replica trễ, failover, mạng phân vùng, phục hồi backup và thay đổi cấu hình.
- Đưa mọi dữ liệu vào store có độ trễ thấp nhất mà không tách nguồn sự thật, cache, dữ liệu suy diễn và dữ liệu cần giao dịch.

**Tiêu chí hoàn thành:** Với mỗi thao tác quan trọng, người thiết kế phải chỉ ra được (1) bất biến phải giữ, (2) ai nhìn thấy ghi và khi nào, (3) mức độ sống sót sau sự cố, (4) ranh giới commit, (5) cách xử lý kết quả ghi không rõ, và (6) phép thử chứng minh những cam kết đó. Khi sáu điều này đã rõ, việc chọn driver và kho lưu trữ NoSQL mới có cơ sở kỹ thuật.

