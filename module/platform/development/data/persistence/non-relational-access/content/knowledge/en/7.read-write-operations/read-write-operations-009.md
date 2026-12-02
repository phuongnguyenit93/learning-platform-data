# Thông tin phản hồi: đã khớp, đã sửa, đã ghi nhận hay đã bền vững

Ứng dụng Java gọi một thao tác cập nhật NoSQL và nhận phản hồi thành công. **Thành công đó có nghĩa chính xác là gì?** Có thể server đã tìm thấy tài liệu nhưng giá trị không đổi, đã ghi nhận lệnh nhưng chưa đạt mức nhân bản mong muốn, đã thực thi trên một node mà các lần đọc khác chưa nhìn thấy, hoặc đã hoàn tất giao dịch theo bảo đảm mà hệ quản trị cung cấp. Đánh đồng tất cả với “dữ liệu đã được lưu an toàn” dẫn đến lỗi nghiệp vụ, retry tạo bản ghi trùng và đánh giá sai khả năng phục hồi.

Bài thuộc chương **Thao tác đọc ghi** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Chúng ta khảo sát cách ứng dụng Java đọc kết quả ghi với MongoDB (document), Redis (key-value), Apache Cassandra (wide-column) và Neo4j (graph), đồng thời liên hệ tới chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi.

Sau bài học, bạn có thể:

- Phân biệt **đã khớp đối tượng đích**, **đã thay đổi dữ liệu**, **đã được ghi nhận (acknowledged)** và **đã đạt mức bền vững (durability)**.
- Đọc đúng giá trị phản hồi của MongoDB Java Driver, Redis client, Cassandra Java Driver và Neo4j Java Driver.
- Xác định điều gì **không thể suy ra** từ một câu trả lời thành công, timeout hoặc một con số đếm.
- Chọn mức ghi nhận, nhân bản, consistency và transaction theo yêu cầu nghiệp vụ.
- Thiết kế retry, idempotency, đối soát và kiểm thử cho tình huống kết quả ghi chưa rõ.

## 1. Bốn câu hỏi khác nhau về cùng một thao tác ghi

Giả sử nghiệp vụ muốn chuyển đơn hàng **order-42** sang trạng thái **PAID**. Trước khi trả HTTP 200, service cần hiểu bốn câu hỏi độc lập:

| Câu hỏi | Ý nghĩa | Ví dụ kết quả | Điều không thể kết luận |
| --- | --- | --- | --- |
| **Đã khớp (matched)?** | Điều kiện tìm đối tượng đích có chọn được dữ liệu hay không? | Tìm thấy 1 document có **_id = order-42** | Chưa chứng minh dữ liệu đổi hoặc đã được ghi an toàn |
| **Đã sửa (modified/changed)?** | Thao tác có làm thay đổi dữ liệu được báo cáo hay không? | Trạng thái từ **PENDING** thành **PAID** | Chưa tự chứng minh bản sao, ổ đĩa và các lần đọc sau đều thấy giá trị |
| **Đã ghi nhận (acknowledged)?** | Server hoặc đủ số node theo chính sách đã phản hồi điều kiện thành công nào? | Primary nhận ghi; hoặc số replica cần thiết xác nhận | Không phải mọi mức ack đều tương đương durability hoặc linearizability |
| **Đã bền vững (durable)?** | Ghi đã đạt mục tiêu tồn tại qua loại sự cố nào theo cấu hình? | Journal/commit log, AOF, đủ bản sao theo chính sách | Không có bảo đảm tuyệt đối trước mọi mất mát, sai thao tác hoặc mất cả vùng |

Hai khái niệm đầu nói về **đối tượng được chọn và hiệu ứng thay đổi**; hai khái niệm sau nói về **phạm vi ghi nhận và khả năng tồn tại của dữ liệu**. Chúng không phải bốn bước tuyến tính mà server nào cũng tuần tự báo đủ bốn trạng thái. Có engine trả số bản ghi khớp, có engine chỉ trả **OK**, và có engine không thể xác định “đã sửa bao nhiêu” từ kết quả lệnh thông thường.

~~~mermaid
flowchart TB
    A["Ứng dụng Java gửi write"] --> B["Engine kiểm tra điều kiện / khóa"]
    B --> C["Thao tác dữ liệu hoặc không có đối tượng phù hợp"]
    C --> D["Server phản hồi theo chính sách ghi nhận"]
    D --> E["Driver chuyển phản hồi thành kết quả / exception"]
    C -.-> F["Journal, commit log, AOF hoặc bản sao tùy engine"]
    F -.-> G["Bảo đảm tồn tại trước loại sự cố xác định"]
    E --> H["Service quyết định phản hồi nghiệp vụ"]
    G -.-> H
~~~

Sơ đồ cho thấy phản hồi từ driver và bảo đảm bền vững phụ thuộc vào **chính sách riêng của hệ quản trị**. Một phản hồi nhanh có thể là mục tiêu hợp lý của cache, trong khi một thanh toán hoặc sự kiện kế toán thường đòi hỏi xác nhận mạnh hơn và khả năng đối soát.

## 2. Các kết quả dễ gây hiểu lầm

Một lệnh cập nhật có điều kiện có thể rơi vào nhiều trường hợp:

| Tình huống | Khớp? | Có thay đổi? | Có phản hồi thành công? | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- | --- |
| Bản ghi tồn tại, giá trị cũ khác mới | Có | Có | Có, nếu lệnh được ghi nhận theo chính sách | Có thể báo cập nhật thành công theo điều kiện đã chọn |
| Bản ghi tồn tại, giá trị đã bằng giá trị mới | Có | Có thể không | Có | Có thể là thao tác **idempotent** hợp lệ; không đồng nghĩa “không tìm thấy” |
| Không có bản ghi phù hợp, không bật upsert | Không | Không | Có | Yêu cầu được xử lý nhưng không cập nhật dữ liệu nào |
| Không có bản ghi, bật upsert | Không có bản ghi cũ | Có thể thêm bản ghi mới | Có | Cần phân biệt **insert** do upsert với **update** |
| Không nhận được phản hồi do timeout | Không biết | Không biết | Ứng dụng không xác nhận được | Không thể mặc nhiên kết luận server chưa ghi |
| Engine trả thành công theo mức ack yếu | Tùy thao tác | Tùy thao tác | Có | Vẫn phải xem chính sách persistence, replication và failover |

**Đã xử lý lệnh không giống đã đạt mục tiêu nghiệp vụ.** Ví dụ, service muốn trừ tồn kho từ 3 xuống 2; phản hồi “có một bản ghi được cập nhật” chưa chứng minh số tồn kho vẫn không âm nếu điều kiện cập nhật thiếu kiểm tra **available >= 1** và có request cạnh tranh.

## 3. MongoDB: matchedCount, modifiedCount, upsertedId và acknowledged

MongoDB Java Driver cung cấp **UpdateResult** cho **updateOne/updateMany** và **DeleteResult** cho **deleteOne/deleteMany**. Với ghi được ghi nhận, UpdateResult cho biết:

| API | Ý nghĩa |
| --- | --- |
| **wasAcknowledged()** | Ghi có sử dụng cơ chế write acknowledgment hay không; không phải bằng chứng đã đến mọi replica |
| **getMatchedCount()** | Số document phù hợp với filter của lệnh update |
| **getModifiedCount()** | Số document được server báo là đã bị sửa đổi |
| **getUpsertedId()** | Định danh document được chèn mới bởi upsert, nếu có |
| **DeleteResult.getDeletedCount()** | Số document đã được xóa theo phản hồi của lệnh |

Với **WriteConcern.UNACKNOWLEDGED**, các bộ đếm và thông tin kết quả có thể không khả dụng; không nên gọi **getMatchedCount()** hoặc **getModifiedCount()** để suy luận như với một phản hồi có xác nhận.

### 3.1. Ví dụ Java Driver: cập nhật đơn hàng theo ID

Giả sử collection **orders** có document với **_id** là BSON String và field **status**:

~~~json
{ "_id": "order-42", "status": "PENDING" }
~~~

Mã Java sử dụng MongoDB Java Driver đồng bộ:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

// orders là MongoCollection<Document> được tạo từ MongoClient
// sống theo vòng đời ứng dụng.
UpdateResult result = orders.updateOne(
    eq("_id", "order-42"),
    set("status", "PAID")
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException(
        "Không có xác nhận từ write concern");
}

if (result.getMatchedCount() == 0) {
    System.out.println("Không tìm thấy order-42");
} else if (result.getModifiedCount() == 0) {
    System.out.println("Đã khớp nhưng không báo thay đổi");
} else {
    System.out.println("Đã cập nhật theo phản hồi server");
}
~~~

Nếu **status** đã là **PAID**, server có thể trả **matchedCount = 1** và **modifiedCount = 0**. Việc ghi lại cùng giá trị có thể là thành công hợp lệ của thao tác “đặt trạng thái thành PAID”. Tuy nhiên, nếu mục tiêu là **chỉ chuyển từ PENDING sang PAID**, hãy đưa điều kiện trạng thái cũ vào filter để kiểm soát cạnh tranh:

~~~java
import static com.mongodb.client.model.Filters.and;

UpdateResult transition = orders.updateOne(
    and(eq("_id", "order-42"), eq("status", "PENDING")),
    set("status", "PAID")
);

if (transition.wasAcknowledged()
        && transition.getMatchedCount() == 1) {
    System.out.println("Điều kiện chuyển trạng thái đã khớp");
}
~~~

**matchedCount = 0** trong trường hợp thứ hai có thể có hai nguyên nhân: đơn hàng không tồn tại, hoặc đã tồn tại nhưng trạng thái không còn **PENDING**. Nếu cần phân biệt **404 Not Found** và **409 Conflict**, ứng dụng có thể thực hiện đọc bổ sung; cần cân nhắc dữ liệu có thể tiếp tục đổi giữa các thao tác và thiết kế concurrency/transaction cho yêu cầu nghiêm ngặt.

### 3.2. Upsert: matched = 0 không đồng nghĩa không ghi gì

~~~java
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.result.UpdateResult;

UpdateResult result = orders.updateOne(
    eq("_id", "order-100"),
    set("status", "PENDING"),
    new UpdateOptions().upsert(true)
);

if (result.wasAcknowledged()) {
    if (result.getUpsertedId() != null) {
        System.out.println("Đã chèn mới bằng upsert");
    } else {
        System.out.println(
            "Document có sẵn: khớp=" + result.getMatchedCount()
                + ", sửa=" + result.getModifiedCount()
        );
    }
}
~~~

Khi upsert thực sự chèn mới, **getMatchedCount()** thường bằng 0 và **getUpsertedId()** chứa ID được tạo/chèn. Để phân biệt insert với update, không chỉ dựa vào modifiedCount. Với **replaceOne** và một số thao tác bulk, cần đọc kiểu result tương ứng; không giả định mọi API đều trả cùng số đếm.

### 3.3. Write concern: “đã được ghi nhận” ở mức nào?

MongoDB có các thiết lập **write concern**, ví dụ:

| Write concern | Diễn giải cơ bản | Lưu ý |
| --- | --- | --- |
| **w: 0** | Không yêu cầu server xác nhận thao tác ghi theo cách thông thường | Ứng dụng không có bộ đếm tin cậy; lỗi ghi có thể không được báo theo cùng cách |
| **w: 1** | Chờ ghi được xác nhận bởi primary theo cơ chế write concern | Không tự chứng minh replica khác đã nhận; sau failover có khả năng mất ghi chưa được đa số xác nhận |
| **w: majority** | Chờ ghi được xác nhận theo đa số các thành viên có quyền bỏ phiếu mang dữ liệu theo cơ chế MongoDB | Tăng bảo đảm trước các kiểu failover được hỗ trợ; vẫn phải xét cấu hình journaling, topology và loại sự cố |
| **j: true** | Yêu cầu xác nhận journal theo semantics cấu hình và write concern | Journal không thay thế backup, nhân bản hay phục hồi trước mọi loại sự cố |

Ví dụ đặt write concern cho collection cần bảo đảm cao hơn:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> importantOrders =
    orders.withWriteConcern(
        WriteConcern.MAJORITY.withJournal(true)
    );
~~~

Đây là lựa chọn minh họa cho replica set/cluster hỗ trợ mức ghi yêu cầu; một hệ triển khai không đáp ứng được số node hoặc journal phù hợp có thể trả lỗi hoặc timeout. Kiểm tra **writeConcernError**, ngoại lệ driver, phiên bản và cấu hình thực tế. **Write concern điều khiển khi nào server báo ghi đạt điều kiện**, không thay thế **read concern**, transaction boundary hoặc khả năng khôi phục từ backup.

**Lưu ý:** MongoDB có ngữ nghĩa durability chi tiết phụ thuộc version, topology và tham số journaling. Không nên diễn giải **w: majority** đơn giản thành “đã ghi vĩnh viễn vào mọi ổ đĩa”. Để xác nhận đúng cam kết, cần đối chiếu cấu hình journal/majority và thử failover phù hợp với RPO.

## 4. Redis: OK, số key bị tác động, replication và persistence

Redis có nhiều lệnh và mỗi lệnh trả về một loại kết quả riêng. Không tồn tại một **matchedCount/modifiedCount** chung cho mọi thao tác Redis.

| Lệnh hoặc kết quả | Thông tin phản hồi | Cạm bẫy |
| --- | --- | --- |
| **SET key value** | Phản hồi thành công, thường là **OK** với chế độ mặc định | Không cho biết giá trị mới có khác giá trị cũ không |
| **SET ... NX** | Chỉ đặt khi key chưa tồn tại; phản hồi phân biệt thành công/không thực hiện theo tùy chọn | Không thực hiện do key đã có khác với lỗi kết nối |
| **DEL key** | Số key thực sự bị xóa | Giá trị 0 có thể do key không tồn tại hoặc đã hết TTL |
| **EXISTS key** | Key hiện tồn tại hay không tại thời điểm kiểm tra | Kiểm tra rồi ghi là hai thao tác; có race nếu không dùng lệnh nguyên tử |
| **HSET key field value** | Số field **mới được thêm** | Giá trị 0 không chứng minh field không thay đổi; có thể là cập nhật field có sẵn |
| **INCR key** | Giá trị mới của bộ đếm sau thao tác | Retry khi mất phản hồi có thể tăng hai lần |

### 4.1. Java Lettuce: phản hồi thành công khác thay đổi nội dung

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

RedisClient client = RedisClient.create("redis://localhost:6379");
try (StatefulRedisConnection<String, String> conn =
         client.connect()) {
    RedisCommands<String, String> commands = conn.sync();

    String setReply = commands.set("order:42:status", "PAID");
    System.out.println(setReply); // Thường là OK.

    Long deleted = commands.del("order:42:status");
    System.out.println(deleted); // 1 nếu xóa được key, 0 nếu không.
} finally {
    client.shutdown();
}
~~~

Đây là chương trình ngắn; trong service chạy lâu nên tái sử dụng RedisClient và quản lý connection theo scope phù hợp. **SET trả OK** nói Redis đã chấp nhận và thực hiện lệnh theo cơ chế phản hồi hiện hành, không chỉ ra liệu giá trị cũ có khác và không tự bảo đảm đã fsync hay bản sao đã ghi bền vững.

Nếu nghiệp vụ yêu cầu **chỉ tạo khi chưa tồn tại**, sử dụng thao tác nguyên tử với **NX**:

~~~java
Boolean inserted =
    commands.setnx("order:42:processing", "request-123");

if (Boolean.TRUE.equals(inserted)) {
    System.out.println("Đã tạo key mới");
} else {
    System.out.println("Key đã tồn tại");
}
~~~

Đoạn này giả định **commands** còn ở trong phạm vi kết nối đang mở. Trong ứng dụng thực tế, cần thiết kế thời gian sống (TTL) nếu đây là khóa tạm và kiểm soát việc xóa/cập nhật khi nhiều worker cạnh tranh. **SETNX** không tự tạo cơ chế exactly-once cho cả quy trình liên quan nhiều hệ thống.

### 4.2. Ghi vào bộ nhớ, replica và đĩa là các tầng khác nhau

Redis thường xử lý lệnh trên bộ nhớ, còn độ bền vững phụ thuộc cấu hình **RDB snapshot**, **AOF**, replication và cơ chế failover. Những thiết lập này trả lời các câu hỏi khác nhau:

- **RDB** ghi snapshot theo lịch/sự kiện cấu hình; có thể mất các thay đổi sau snapshot gần nhất khi máy chủ gặp sự cố.
- **AOF** ghi các thao tác theo chính sách append và fsync; độ rủi ro mất ghi phụ thuộc thiết lập như appendfsync và tình trạng hạ tầng.
- **Replication** cho phép replica nhận trạng thái từ primary; replication thông thường không biến mọi thao tác thành một giao dịch ghi đồng bộ bền vững trên mọi node.
- **WAIT** có thể đợi một số replica xác nhận đã nhận các lệnh ghi trước đó trên connection theo semantics của lệnh; kết quả là **số replica xác nhận**, không phải bằng chứng mọi replica đã fsync hoặc chắc chắn không mất ghi sau failover.
- **WAITAOF**, trên các phiên bản Redis hỗ trợ, có thể đợi các điều kiện AOF/fsync ở local và replica theo tham số; phải kiểm tra phiên bản, cấu hình AOF và giá trị trả về. Nó vẫn không thay thế backup hoặc bảo đảm vượt mọi sự cố.

Ví dụ về ý nghĩa của các phản hồi:

| Phản hồi | Có thể kết luận | Không thể tự kết luận |
| --- | --- | --- |
| **SET → OK** | Lệnh đã được thực thi và phản hồi thành công trên server đã kết nối | Replica đã nhận đủ, AOF đã fsync, ghi không thể mất |
| **WAIT 1 ... → 1** | Có 1 replica đáp ứng điều kiện chờ replication của lệnh | Ghi đã bền vững trên đĩa replica hoặc failover luôn giữ được ghi |
| **DEL → 0** | Lệnh không xóa được key nào tại thời điểm thực thi | Đã xảy ra lỗi ghi, hay key chưa bao giờ tồn tại |
| **INCR → 7** | Server báo giá trị bộ đếm sau lệnh | Chạy lại INCR sau timeout sẽ vẫn là 7 |

Đối với cache có thể tái tạo, một mức ghi nhận thấp có thể phù hợp. Với session, quota hoặc trạng thái nghiệp vụ quan trọng, hãy xác định rõ mức mất dữ liệu được chấp nhận và liệu Redis có phải **nguồn dữ liệu chính** hay chỉ là projection/cache.

## 5. Cassandra: ghi bình thường không trả matchedCount

Cassandra tổ chức dữ liệu theo partition key và clustering columns. Với **INSERT** hoặc **UPDATE** thông thường, một câu lệnh CQL được thực thi thành công **không trả số hàng đã khớp/đã thay đổi** giống MongoDB. Nhiều thao tác có semantics **upsert**: UPDATE theo khóa chính có thể tạo dữ liệu ở khóa chưa tồn tại.

### 5.1. Ghi theo khóa với consistency level

Ví dụ giả sử bảng:

~~~sql
CREATE TABLE shop.order_state (
    order_id uuid PRIMARY KEY,
    status text
);
~~~

Ứng dụng Java dùng Apache Cassandra Java Driver:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;

// session là CqlSession dùng chung, có kết nối tới cluster.
UUID orderId = UUID.fromString(
    "6f9f2d4e-94d3-47bd-94a4-55853e534d35");

SimpleStatement statement = SimpleStatement.builder(
        "UPDATE shop.order_state SET status = ? "
            + "WHERE order_id = ?")
    .addPositionalValues("PAID", orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.QUORUM)
    .build();

session.execute(statement);
// Không có matchedCount hoặc modifiedCount kiểu MongoDB.
~~~

Nếu lệnh thành công theo **QUORUM**, điều đó nói thao tác đã đạt điều kiện phản hồi ở số replica cần thiết theo consistency level được chọn. Nó **không chứng minh** hàng đã tồn tại trước khi UPDATE, nội dung trước đó khác **PAID**, hoặc một truy vấn ở mọi vùng sẽ thấy cùng kết quả tức thì.

Kết quả ghi Cassandra còn phụ thuộc replication factor, topology, tình trạng node và cấu hình durability của table/commit log. Cassandra thường ghi dữ liệu vào memtable và commit log theo cơ chế cấu hình; việc được xác nhận ở **ONE**, **QUORUM**, **LOCAL_QUORUM** hay **ALL** không được diễn giải độc lập khỏi mức replication và cơ chế flush/commit log. Khi đánh giá khả năng mất dữ liệu phải xét cả chính sách commit log sync và khả năng phục hồi.

### 5.2. Nếu cần biết điều kiện đã khớp: conditional write/LWT

Cassandra có **Lightweight Transactions (LWT)** cho các ghi có điều kiện, ví dụ chỉ đổi từ **PENDING** sang **PAID**:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

PreparedStatement conditional = session.prepare(
    "UPDATE shop.order_state SET status = ? "
        + "WHERE order_id = ? IF status = ?"
);

ResultSet result = session.execute(
    conditional.bind("PAID", orderId, "PENDING")
);

if (result.wasApplied()) {
    System.out.println("Điều kiện được áp dụng");
} else {
    System.out.println("Điều kiện không được áp dụng");
}
~~~

**wasApplied()** trả về ý nghĩa của thao tác có điều kiện; không phải “số hàng đã sửa” hay “đã bền vững trên mọi node”. Nếu điều kiện không được áp dụng, cần quyết định đó là xung đột phiên bản, trạng thái đã chuyển từ trước hay khóa chưa có. Có thể đọc giá trị hiện tại từ kết quả LWT/đọc bổ sung theo API và nhu cầu.

LWT có chi phí đồng thuận cao hơn ghi thông thường và cần cấu hình serial consistency khi phù hợp; không dùng nó cho tất cả câu ghi chỉ để có một cờ boolean. Nếu yêu cầu là **chèn lần đầu**, có thể dùng **INSERT ... IF NOT EXISTS**; phải xác định khóa chính và xử lý retry dựa trên cùng một ID ổn định.

### 5.3. Đọc sau ghi và mức nhất quán

Cassandra cho phép chọn consistency level của mỗi thao tác. Với replication factor **RF**, một cấu hình quorum đọc và quorum ghi có thể tạo giao nhau của các replica khi tổng ngưỡng phù hợp (**R + W > RF**) trong mô hình áp dụng. Tuy nhiên, điều kiện lý thuyết đó không thay thế kiểm tra topology, tính năng, concurrent updates, repair và semantics của từng mức consistency. Đừng suy rằng ghi QUORUM rồi đọc ONE từ bất kỳ node nào luôn thấy dữ liệu mới nhất.

## 6. Neo4j: query summary nói về thao tác, commit nói về giao dịch

Neo4j Java Driver trả về **ResultSummary** và **SummaryCounters** cho lệnh Cypher. Các bộ đếm có thể bao gồm số node/relationship được tạo hoặc xóa, property được set, label được thêm và chỉ báo có cập nhật.

| Thông tin | Diễn giải | Không nên suy ra |
| --- | --- | --- |
| **nodesCreated()** | Số node được tạo bởi câu truy vấn | Tổng số node khớp điều kiện MATCH |
| **relationshipsCreated()** | Số relationship được tạo | Tổng số quan hệ được truy vấn hoặc thay đổi khác |
| **propertiesSet()** | Số thao tác đặt property được bộ đếm báo cáo | Mọi giá trị property chắc chắn khác giá trị trước đó |
| **containsUpdates()** | Câu truy vấn có thực hiện các loại cập nhật được theo dõi | Dữ liệu đã bền vững ở mọi replica hoặc ứng dụng khác đã đọc được |
| **Giao dịch commit thành công** | Transaction đã được Neo4j xác nhận commit theo semantics và cấu hình triển khai | Không cần quan tâm tới backup, replication, đọc từ bản sao hay sự cố diện rộng |

### 6.1. Java Driver: nhận counters sau giao dịch

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import org.neo4j.driver.summary.SummaryCounters;

// neo4jDriver được tạo và quản lý ở cấp ứng dụng.
try (Session session = neo4jDriver.session()) {
    SummaryCounters counters = session.executeWrite(tx ->
        tx.run(
            "MERGE (o:Order {id: $id}) "
                + "SET o.status = $status",
            Values.parameters(
                "id", "order-42",
                "status", "PAID"
            )
        ).consume().counters()
    );

    System.out.println(
        "nodesCreated = " + counters.nodesCreated());
    System.out.println(
        "propertiesSet = " + counters.propertiesSet());
}
~~~

Trong **executeWrite**, callback chạy trong managed transaction; driver chỉ trả kết quả từ **executeWrite** sau khi transaction được thực thi/commit thành công theo API. Nếu commit thất bại, có thể nhận exception hoặc cơ chế retry của driver; counters được tạo bên trong callback **chưa phải kết luận cuối cùng** trước khi commit.

**MERGE** có thể tìm thấy node đã tồn tại hoặc tạo node mới; **nodesCreated = 0** không đồng nghĩa không có node phù hợp. **propertiesSet** phản ánh tác vụ đặt property do truy vấn thực hiện, không phải phép so sánh domain bảo đảm giá trị thay đổi. Nếu nghiệp vụ phải phân biệt “đã tồn tại” với “được tạo mới”, thiết kế câu Cypher trả về thông tin phù hợp và bảo đảm constraint duy nhất cho **Order.id**.

### 6.2. Đếm các node khớp phải được truy vấn rõ

~~~cypher
MATCH (o:Order {id: $id})
SET o.status = $status
RETURN count(o) AS matched;
~~~

Truy vấn trả một giá trị **matched** về số node được MATCH trong phạm vi query. Với ràng buộc duy nhất trên **Order.id**, con số kỳ vọng là 0 hoặc 1. Đây là thông tin nghiệp vụ được yêu cầu bằng **RETURN**, khác với **SummaryCounters.propertiesSet()**.

Neo4j hỗ trợ transaction graph, nhưng ứng dụng vẫn phải xem vùng dữ liệu, cấu hình cluster, routing và chính sách đọc khi đánh giá visibility sau commit. Nếu callback transaction có tác dụng phụ bên ngoài database như gửi email hoặc xuất message, cơ chế retry có thể thực thi callback nhiều lần; đặt tác dụng phụ đó sau commit hoặc dùng outbox/idempotency theo thiết kế.

## 7. Đặt bốn hệ cạnh nhau: hỏi đúng những gì API thực sự trả

| Hệ | Kết quả ghi thông thường | Có báo matched/modified? | Cơ chế liên quan độ bền vững | Điểm cần kiểm soát trong Java |
| --- | --- | --- | --- | --- |
| **MongoDB** | UpdateResult/DeleteResult, exception, write concern | Có bộ đếm matched/modified cho update được acknowledge | Write concern, majority, journal, replication/backup | Kiểm tra wasAcknowledged, counts, upsertedId và lỗi write concern; chọn read/write concern |
| **Redis** | OK, số key/field, giá trị trả theo từng lệnh | Không có chuẩn chung; mỗi lệnh có semantics riêng | RDB/AOF, replication, WAIT/WAITAOF theo hỗ trợ | Phân biệt OK và thay đổi, đặt NX/XX khi cần, xử lý retry của lệnh không idempotent |
| **Cassandra** | Lệnh thành công theo consistency level hoặc exception | Ghi thường không; LWT có wasApplied | Replication, consistency, commit log/flush, repair/backup | Chọn CL, hiểu upsert và LWT, không diễn giải execute thành modifiedCount |
| **Neo4j** | Transaction success, ResultSummary/SummaryCounters | Counters cho thao tác, MATCH cần RETURN nếu muốn đếm | Transaction log, commit/cluster/backup theo cấu hình | Kết thúc transaction và consume result, phân biệt counters với số node matched và trạng thái commit |

Một **phản hồi của driver** là dữ liệu để service quyết định, chứ chưa phải một hợp đồng nghiệp vụ hoàn chỉnh. Chẳng hạn:

- HTTP **201 Created** nên gắn với điều kiện tạo mới thực sự được xác nhận; **upsert** trên bản ghi cũ không tự động là “created”.
- HTTP **200 OK/204 No Content** có thể dùng cho thao tác đặt trạng thái idempotent nếu hợp đồng API chấp nhận “giá trị đã như mong muốn”.
- HTTP **202 Accepted** thường nói yêu cầu đã được nhận để xử lý tiếp, không nói công việc bất đồng bộ đã hoàn thành hoặc bền vững. Nếu dùng queue, phải xem queue có ghi nhận bền vững chưa.
- HTTP **409 Conflict** có thể phù hợp khi compare-and-set hoặc conditional write không thỏa điều kiện; phải xác định nguyên nhân và dữ liệu cạnh tranh.
- HTTP **5xx/timeout** nói request không hoàn tất thành công theo đường quan sát của client; thao tác phía database có thể đã diễn ra.

## 8. Acknowledgment, durability và visibility là ba góc nhìn khác nhau

Giả sử một request Java đã nhận ACK từ database. Một service khác lập tức đọc theo ID nhưng nhận giá trị cũ. Điều đó có thể xảy ra nếu đọc từ replica chưa cập nhật, cache còn dữ liệu cũ, hoặc mức consistency đọc/ghi không bảo đảm read-after-write trong trường hợp đó.

| Thuộc tính | Câu hỏi nên hỏi |
| --- | --- |
| **Acknowledgment** | Có bao nhiêu node/điều kiện đã xác nhận lệnh? |
| **Durability** | Dữ liệu sẽ còn sau những loại crash, mất node hoặc mất vùng nào? Đã journal/fsync hay backup theo yêu cầu? |
| **Visibility** | Những lần đọc nào, ở vùng/node nào và sau bao lâu thấy kết quả? |
| **Atomicity** | Nếu nhiều thay đổi thuộc một đơn vị nghiệp vụ, có thể xảy ra trạng thái dở dang không? |
| **Idempotency** | Gửi lại cùng một yêu cầu có tạo thêm tác dụng phụ không? |

**Đọc lại ngay sau ghi** không phải phép thử durability đầy đủ. Nếu đọc trả giá trị mới, điều đó chứng minh một đường đọc nhìn thấy giá trị tại thời điểm kiểm tra; không chứng minh dữ liệu sống sót khi server mất điện hoặc cả cluster bị xóa. Ngược lại, một phản hồi ghi bền vững theo chính sách không tự bảo đảm đường đọc qua cache luôn mới nhất.

### Transaction và nhiều nguồn dữ liệu

Transaction của một engine có phạm vi cụ thể. Việc dùng MongoDB, Redis, Cassandra và Neo4j trong cùng một service Java **không tự tạo giao dịch nguyên tử xuyên bốn hệ**.

Ví dụ service ghi đơn hàng ở MongoDB rồi cập nhật cache Redis. MongoDB trả ACK, Redis bị timeout. Nếu MongoDB là nguồn dữ liệu chính và Redis chỉ là cache, chính sách có thể cho phép hoàn tất nghiệp vụ rồi lên lịch xóa/tái tạo cache. Với dữ liệu thanh toán, cần quy trình idempotency và đối soát chặt hơn. Không dùng **@Transactional** của Spring như lời hứa có một commit chung giữa các engine nếu không có một cơ chế transaction phân tán thích hợp.

## 9. Timeout khi ghi: kết quả có thể đã xảy ra nhưng client không biết

Đường đi đơn giản:

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant D as DB Driver
    participant S as DB Server
    A->>D: Ghi order-42
    D->>S: Gửi lệnh
    S->>S: Thực hiện ghi
    S--xD: Phản hồi bị mất / timeout
    D-->>A: Exception / kết quả chưa rõ
    Note over A,S: Server có thể đã ghi dù Java chưa nhận ACK
~~~

Nếu thao tác là **INCR**, thêm sự kiện mới với ID mới mỗi lần hoặc phát thông báo, retry mù quáng có thể tạo tác dụng hai lần. Với thao tác **đặt trạng thái theo ID cố định**, retry thường dễ thiết kế an toàn hơn nhưng vẫn phải xem điều kiện cạnh tranh và semantics của engine.

### 9.1. Phân loại thao tác theo khả năng retry

| Loại ghi | Ví dụ | Hướng xử lý khi timeout |
| --- | --- | --- |
| **Idempotent theo khóa và giá trị** | Đặt **status = PAID** cho cùng orderId, với điều kiện phù hợp | Retry giới hạn hoặc đọc/đối soát, tránh ghi đè trạng thái mới hơn |
| **Create-if-absent** | Redis **SET NX**, Cassandra **IF NOT EXISTS**, MongoDB insert với unique ID | Gửi lại cùng ID/operation key, coi xung đột phù hợp là dấu hiệu cần kiểm tra kết quả cũ |
| **Không idempotent** | Redis **INCR**, thêm event với ID tạo mới mỗi lần, trừ tiền không có khóa nghiệp vụ | Không retry mù; dùng operationId, deduplication, transaction/outbox nếu cần |
| **Transaction nhiều thao tác** | Cập nhật nhiều document/relationship | Theo đúng quy tắc retry và trạng thái commit của driver/engine; kiểm tra tác dụng ngoài DB |

Các driver có thể tự retry một phần thao tác theo loại lỗi và cấu hình. Không chồng thêm retry ở Spring/application mà không hiểu retry của driver; hai tầng retry có thể nhân số lần thực thi và kéo dài latency. Đặt **deadline tổng thể**, backoff, giới hạn số lần và quan sát được attempt count.

### 9.2. Lưu operationId và kết quả nghiệp vụ

Với endpoint tạo thanh toán, một thiết kế có thể yêu cầu client gửi **idempotencyKey** ổn định. Server lưu kết quả của thao tác theo key đó bằng cơ chế atomicity/uniqueness phù hợp với nguồn dữ liệu chính. Khi request lặp lại, server trả cùng kết quả hoặc báo rằng thao tác đang xử lý.

Một idempotency key **không tự giải quyết** ghi đồng thời nếu hai request cùng thấy “chưa có khóa” rồi đều thực thi. Cần ràng buộc duy nhất hoặc lệnh có điều kiện ở engine, cùng logic xử lý lỗi và khả năng khôi phục khi request đầu bị mất phản hồi.

## 10. Mô hình trạng thái phản hồi của ứng dụng

Thay vì trả về một cờ **boolean success** không có ngữ nghĩa, service có thể dùng kết quả có tên rõ:

~~~java
public enum WriteOutcome {
    CREATED,
    UPDATED,
    ALREADY_IN_TARGET_STATE,
    NOT_FOUND,
    PRECONDITION_FAILED,
    UNKNOWN_AFTER_TIMEOUT
}
~~~

Enum minh họa **ý nghĩa nghiệp vụ**, không ánh xạ trực tiếp một-một với số đếm của tất cả hệ NoSQL. Adapter hoặc application service phải kết hợp kết quả từ engine, điều kiện ban đầu, transaction và các bước đọc/đối soát để đưa ra outcome đáng tin cậy.

Ví dụ, MongoDB **matched = 1, modified = 0** có thể là **ALREADY_IN_TARGET_STATE** khi lệnh chỉ đặt một field về giá trị yêu cầu; nhưng nếu lệnh có nhiều phép update, giá trị bằng nhau, hoặc điều kiện tương tranh phức tạp, không thể luôn gán như vậy mà không kiểm chứng trạng thái.

Với Cassandra UPDATE thường, một ACK thành công không đủ để phân biệt **UPDATED** và **CREATED** vì upsert semantics. Nếu API cần phân biệt hai tình huống, thiết kế schema và conditional write phù hợp. Với Neo4j, một **MERGE** có thể tạo node hoặc dùng node cũ; muốn báo **CREATED** phải xác định điều đó từ dữ liệu truy vấn và constraint trong transaction.

## 11. Cách chọn mức ghi nhận theo mức độ quan trọng

| Loại dữ liệu | Mục tiêu điển hình | Cần xem xét khi thiết kế |
| --- | --- | --- |
| **Cache tái tạo được** | Độ trễ thấp, chịu được mất một số key | Redis SET/TTL, eviction, warm-up, hành vi cache miss |
| **Session hoặc token thu hồi** | Không dùng lại sau thu hồi, bảo đảm truy cập phù hợp | TTL/expiration, consistency của đường đọc, replication, cách kiểm tra quyền khi cache lỗi |
| **Dữ liệu nghiệp vụ chính** | Không mất thay đổi đã xác nhận vượt mức RPO chấp nhận | Write concern/consistency, transaction, backup và diễn tập failover |
| **Sự kiện cần xử lý đúng một lần về mặt nghiệp vụ** | Không bỏ/lặp tác dụng dù delivery có thể lặp | ID bất biến, idempotency, deduplication, outbox, replay/đối soát |
| **Dữ liệu tài chính hoặc yêu cầu kiểm toán** | Khả năng chứng minh trạng thái và khôi phục cao | Ghi nhận mạnh theo khả năng engine, immutable audit/event, đối soát, RPO/RTO, thử sự cố |

Không chọn mức bảo đảm chỉ theo tên “NoSQL” hoặc chỉ theo API driver. Với MongoDB cần xem **write concern**; Redis xem **persistence và replication**; Cassandra xem **consistency level cùng replication/commit log**; Neo4j xem **transaction commit, topology và replication**. Hãy chốt những loại lỗi cần chịu được, đo latency/throughput và xác minh bằng bài kiểm tra khôi phục.

## 12. Kiểm thử phản hồi và lỗi ghi

Một bộ kiểm thử cần gồm cả logic Java lẫn engine thực:

| Trường hợp | Điều cần chứng minh |
| --- | --- |
| Ghi giá trị mới vào bản ghi tồn tại | Phản hồi được phân loại chính xác; dữ liệu sau ghi đúng |
| Ghi lại đúng giá trị cũ | Không hiểu modified=0 là lỗi hay không tìm thấy |
| Filter không khớp | Không báo thành công nghiệp vụ khi không có tác động mong muốn |
| Upsert | Phân biệt insert mới với update cũ |
| Cassandra conditional write thất bại | **wasApplied=false** được xử lý là điều kiện không thỏa, không phải timeout |
| Redis SET NX khi key đã tồn tại | Không báo “created” nếu lệnh không đặt key |
| Neo4j MERGE node đã tồn tại | Không dùng nodesCreated=0 để kết luận không có đối tượng |
| Timeout sau khi server đã thực hiện ghi | Retry không sinh thêm tác dụng nghiệp vụ; có cơ chế đối soát |
| Failover và mất replica | Dữ liệu tồn tại/đọc thấy ở mức yêu cầu; RPO/RTO được đo |
| Nhiều ghi cạnh tranh | Không có lost update hoặc vi phạm bất biến nghiệp vụ |

### Thử nghiệm tình huống MongoDB

Với collection **orders** và **_id** cố định:

1. Chèn document trạng thái **PENDING**.
2. **updateOne** sang **PAID**; kỳ vọng matched = 1, modified = 1 ở dữ liệu đơn giản.
3. Chạy cùng update lần nữa; kỳ vọng matched = 1, modified = 0 nếu giá trị đã trùng.
4. Đổi ID sang không tồn tại và tắt upsert; kỳ vọng matched = 0.
5. Bật upsert cho ID mới; kiểm tra **upsertedId** và document được tạo.
6. Thử lỗi mạng giữa ghi/phản hồi trong môi trường kiểm thử; không khẳng định câu lệnh không thực thi chỉ vì driver timeout.

Những kiểm tra này xác minh ý nghĩa của result, chưa phải thử nghiệm durability. Muốn đánh giá durability cần mô phỏng loại sự cố nằm trong phạm vi cho phép, kiểm tra tình trạng replica, journal/commit log/AOF và phục hồi.

## 13. Bài tập tình huống

**Câu 1 — MongoDB.** Một lần cập nhật trả **matchedCount = 1**, **modifiedCount = 0**, **wasAcknowledged = true**. API trả lỗi 404 “không tìm thấy”. Nhận định này sai ở đâu?

**Câu 2 — Upsert.** Lệnh MongoDB updateOne có **upsert = true**, trả **matchedCount = 0**, **upsertedId** không null. Có phải “không ghi gì” không?

**Câu 3 — Redis.** Java gọi SET key sang giá trị **PAID** và nhận **OK**. Có thể nói chắc dữ liệu đã fsync trên hai replica và sẽ sống sót sau sự cố cả vùng không?

**Câu 4 — HSET.** Redis HSET một field đã tồn tại, giá trị mới khác cũ, nhưng số đếm field thêm mới bằng **0**. Có phải server không sửa field?

**Câu 5 — Cassandra.** CQL UPDATE thường trả thành công ở CL QUORUM. Ứng dụng muốn biết liệu có row tồn tại trước đó hay không. Có đọc được từ matchedCount không? Khi nào cân nhắc LWT?

**Câu 6 — Neo4j.** MERGE node trả **nodesCreated = 0** và transaction commit thành công. Có thể kết luận node không tồn tại không?

**Câu 7 — Timeout.** Client gọi Redis INCR, server đã tăng nhưng phản hồi bị mất. Retry INCR một lần có thể gây điều gì?

**Câu 8 — Read-after-write.** MongoDB ghi đã được majority acknowledge nhưng một API khác đọc từ cache Redis cũ. Lỗi nằm ở durability của MongoDB hay ở cơ chế visibility/cache?

**Câu 9 — HTTP.** Một endpoint nhận yêu cầu rồi đẩy vào queue để xử lý sau, ngay lập tức trả **202**. Có thể khẳng định đơn hàng đã được ghi vào MongoDB không?

**Câu 10 — SLO.** Một nhóm cam kết “không mất bất kỳ ghi nào đã trả 200” nhưng chỉ kiểm tra HTTP response. Cần bổ sung các thử nghiệm và cấu hình nào?

### Gợi ý trả lời

1. **matched = 1** đã chứng minh có document phù hợp ở lần update đó. Modified = 0 thường có thể xảy ra khi đặt lại giá trị cũ; 404 không phản ánh đúng kết quả. Cần quyết định semantics API theo nghiệp vụ.
2. Không. **upsertedId** cho thấy một document được chèn mới; matchedCount đếm document cũ phù hợp filter, không phải số lần insert.
3. Không. OK không tự bảo đảm replication/fsync. Phải xác minh cơ chế AOF/RDB, WAIT/WAITAOF nếu dùng, gói triển khai và thử sự cố.
4. Không. HSET trả số field mới thêm, nên cập nhật field đã tồn tại vẫn có thể trả 0.
5. Không có matchedCount chuẩn cho UPDATE CQL thường; có thể dùng LWT **IF EXISTS** hoặc điều kiện trạng thái khi thực sự cần kiểm tra atomically và chấp nhận chi phí.
6. Không. Node có thể đã tồn tại và MERGE sử dụng node đó; **nodesCreated** chỉ đếm node mới được tạo.
7. Bộ đếm có thể tăng hai lần. Cần operationId/idempotency hoặc cơ chế ghi nhận và đối soát phù hợp.
8. Đó là vấn đề đường đọc, invalidation và visibility của cache; không thể chỉ từ đó kết luận MongoDB thiếu durability.
9. Không. 202 thường chỉ nói yêu cầu đã được chấp nhận để xử lý bất đồng bộ; phải xem queue và trạng thái worker/database.
10. Định nghĩa loại sự cố được bảo vệ, cấu hình write concern/consistency và persistence phù hợp, kiểm tra failover, khôi phục backup, timeout sau commit, retry/idempotency và đối soát kết quả.

## Ghi nhớ

**Đã khớp**, **đã sửa**, **đã ghi nhận** và **đã bền vững** trả lời các câu hỏi khác nhau. MongoDB cho phép quan sát matchedCount/modifiedCount và write concern; Redis có phản hồi theo từng lệnh cùng cơ chế AOF/RDB/replication; Cassandra thông thường xác nhận theo consistency level và dùng LWT khi cần điều kiện; Neo4j có counters cho thao tác và transaction commit. Khi Java nhận timeout hoặc một phản hồi thành công, hãy diễn giải đúng semantics của engine, phạm vi transaction, visibility của đường đọc và loại sự cố cần chịu được trước khi báo kết quả nghiệp vụ.
