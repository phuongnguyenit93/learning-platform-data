# Phân biệt thực hiện nhiều lệnh với một giao dịch có bảo đảm

Một ứng dụng Java cần chuyển 100.000 đồng từ ví A sang ví B. Lập trình viên lần lượt gọi hai lệnh: **trừ tiền A** rồi **cộng tiền B**. Cả hai lệnh đều hợp lệ, nhưng nếu ứng dụng bị ngắt giữa chừng thì A đã bị trừ còn B chưa nhận tiền. Nếu hai request chuyển tiền chạy đồng thời, chúng cũng có thể cùng đọc số dư cũ và làm hỏng bất biến **số dư không được âm**. Việc viết hai câu lệnh cạnh nhau trong một method **không tự biến chúng thành một giao dịch**.

Bài thuộc chương **Giao dịch và đồng thời** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Phạm vi là cách ứng dụng Java truy cập NoSQL theo mô hình document, key-value, wide-column và graph thông qua MongoDB, Redis, Apache Cassandra và Neo4j. Mỗi engine có những cơ chế ghi nguyên tử, kiểm soát đồng thời và bảo đảm bền vững riêng; mục tiêu của bài là phân biệt **gửi nhiều lệnh** với **thực hiện nhiều thay đổi dưới một hợp đồng giao dịch đã được xác định**.

Sau bài học, bạn có thể:

- Giải thích vì sao chuỗi lệnh, batch, pipeline hoặc một method Java không đồng nghĩa với transaction.
- Phân tích các bảo đảm **atomicity**, **isolation**, **consistency** và **durability** trong phạm vi một datastore.
- Phân biệt cập nhật đơn đối tượng, compare-and-set/conditional write và giao dịch nhiều thao tác.
- Áp dụng MongoDB multi-document transactions, Redis MULTI/EXEC/WATCH, Cassandra BATCH/LWT và Neo4j transactions theo đúng giới hạn.
- Nhận diện lost update, write skew, cạnh tranh tạo trùng, timeout khi commit và tác dụng phụ bị thực hiện hai lần.
- Chọn phương án phù hợp khi thao tác trải qua nhiều hệ NoSQL hoặc message broker.

## 1. Ví dụ nền tảng: hai lệnh đúng vẫn có thể tạo trạng thái sai

Giả sử có hai bản ghi:

~~~text
wallet:A = 500000
wallet:B = 100000
Yêu cầu: chuyển 100000 từ A sang B
Bất biến: A + B = 600000, A >= 0, B >= 0
~~~

Luồng chương trình không có transaction:

~~~java
void transfer(String from, String to, long amount) {
    walletStore.decrease(from, amount);  // Lệnh 1
    walletStore.increase(to, amount);    // Lệnh 2
}
~~~

Hãy xem các điểm có thể xảy ra lỗi:

| Thời điểm | Trạng thái có thể xuất hiện | Vấn đề |
| --- | --- | --- |
| Trước lệnh 1 | A=500000, B=100000 | Chưa chuyển |
| Sau lệnh 1, trước lệnh 2 | A=400000, B=100000 | Tổng chỉ còn 500000, bất biến bị phá vỡ |
| Ứng dụng crash ngay sau lệnh 1 | A=400000, B=100000 có thể tồn tại lâu | Không có cơ chế tự hoàn tác do hai lệnh thuộc hai đơn vị riêng |
| Hai lệnh đều xong | A=400000, B=200000 | Có thể đúng, nếu không có cập nhật cạnh tranh khác |
| Lệnh 2 xong nhưng phản hồi mất | Java không biết kết quả cuối | Retry có thể cộng B lần nữa |

**Không có transaction**, các thay đổi trung gian có thể trở nên quan sát được và thao tác sau có thể thất bại dù thao tác trước đã được ghi nhận. **Có transaction hỗ trợ đúng phạm vi**, hoặc toàn bộ thay đổi của giao dịch được commit theo hợp đồng, hoặc các thay đổi chưa commit không được công bố như kết quả cuối cùng theo quy tắc rollback/isolation của engine.

~~~mermaid
sequenceDiagram
    participant J as Java Service
    participant DB as Database
    J->>DB: Lệnh 1: trừ ví A
    DB-->>J: Thành công
    Note over J,DB: Bất biến tạm thời sai và có thể bị quan sát
    J-xDB: Crash trước lệnh 2
    Note over J,DB: Không có transaction bao hai lệnh: không tự rollback lệnh 1
~~~

Trong bài học này, ví dụ ví tiền dùng để dễ nhìn thấy lỗi. Hệ thống tài chính thật đòi hỏi thêm sổ cái, chống trùng giao dịch, kiểm toán, đối soát, bảo mật và quy trình bù trừ; không nên triển khai chuyển tiền chỉ bằng hai phép cộng/trừ đơn giản.

## 2. Năm khái niệm thường bị trộn lẫn

| Khái niệm | Giải quyết vấn đề | Có tự bảo đảm all-or-nothing không? |
| --- | --- | --- |
| **Gửi nhiều lệnh tuần tự** | Tổ chức logic theo thứ tự trong Java | Không |
| **Pipeline** | Giảm round-trip bằng cách gửi nhiều lệnh liên tiếp mà không chờ từng phản hồi | Không; chủ yếu tối ưu mạng |
| **Batch / bulk** | Nhóm nhiều mutation hoặc request; semantics theo API và engine | Không thể kết luận nếu chưa đọc hợp đồng cụ thể |
| **Thao tác đơn nguyên tử** | Một operation được xử lý không bị chia nhỏ ngoài phạm vi atomicity của engine | Có, nhưng chỉ trong **phạm vi** của operation đó |
| **Giao dịch nhiều thao tác** | Nhóm những thao tác thành đơn vị commit, rollback và isolation theo mức hỗ trợ | Có thể, nếu engine hỗ trợ và giao dịch bao đúng toàn bộ thao tác |

Một phương thức Java chạy trong cùng thread hoặc dùng cùng client vẫn có thể gọi nhiều lệnh độc lập. Ngược lại, một câu lệnh update có điều kiện có thể đủ để đáp ứng yêu cầu nghiệp vụ mà không cần multi-statement transaction.

### ACID cần được hiểu theo phạm vi

- **Atomicity (nguyên tử):** các thay đổi trong phạm vi giao dịch có thể commit như một đơn vị, thay vì công bố kết quả dở dang.
- **Consistency (nhất quán theo bất biến):** giao dịch đúng cách phải đưa dữ liệu từ trạng thái hợp lệ sang trạng thái hợp lệ. Engine hỗ trợ constraint và isolation; ứng dụng vẫn phải viết điều kiện và quy tắc nghiệp vụ đúng.
- **Isolation (cô lập):** mức độ các giao dịch đồng thời quan sát hoặc ảnh hưởng lẫn nhau được quy định. Các mức isolation và ngoại lệ khác nhau theo engine.
- **Durability (bền vững):** commit thành công được bảo vệ trước những loại lỗi nào, theo write concern, replication, journal/commit log/persistence và topology.

**ACID không phải một công tắc bật/tắt giống nhau cho mọi NoSQL.** Cần hỏi rõ **transaction gồm bao nhiêu document/key/partition/node, được đọc từ đâu, khi nào commit được xác nhận và điều gì xảy ra khi mất kết nối**.

## 3. Atomicity không đồng nghĩa isolation, durability hay idempotency

Một thao tác nguyên tử có thể bảo đảm không có ai thấy trạng thái của chính thao tác đó bị chia đôi, nhưng chưa chắc bảo vệ các thao tác cạnh tranh hoặc tồn tại sau mọi sự cố.

| Tình huống | Thuộc tính cần quan tâm |
| --- | --- |
| Trừ ví A thành công, cộng ví B thất bại | Atomicity của **cả hai thay đổi** |
| Hai worker cùng đọc số dư 500 rồi ghi lại 400, khiến một lần trừ bị mất | Isolation / optimistic concurrency / atomic update |
| Server báo commit xong rồi mất điện | Durability theo journaling/replication và loại sự cố |
| Timeout ngay sau commit, client chạy lại yêu cầu chuyển tiền | Idempotency và xác minh outcome |
| Đọc từ replica sau khi ghi primary vẫn thấy giá trị cũ | Read consistency / visibility |

Idempotency là tính chất **lặp lại cùng yêu cầu không làm thay đổi kết quả nghiệp vụ ngoài ý muốn**. Nó không tự xuất hiện nhờ transaction: hai transaction thành công đều có thể tạo hai đơn hàng nếu mỗi lần retry dùng ID mới.

## 4. Cạnh tranh ghi: lost update và kiểm tra điều kiện

Xét hai request cùng giảm tồn kho từ 5 xuống 4:

~~~text
Worker 1: đọc stock=5
Worker 2: đọc stock=5
Worker 1: ghi stock=4
Worker 2: ghi stock=4
Kết quả: stock=4 dù đã bán 2 sản phẩm; đúng ra stock=3
~~~

Vấn đề là cách triển khai **read-modify-write** không có bảo vệ đồng thời. Thường có ba hướng xử lý:

1. **Atomic update có điều kiện:** một lệnh ghi cùng kiểm tra điều kiện, ví dụ trừ tồn kho chỉ khi **stock >= quantity**.
2. **Optimistic locking:** lưu **version**; update chỉ thành công nếu version không đổi, nếu xung đột thì xử lý lại từ trạng thái mới.
3. **Transaction với isolation/locking phù hợp:** đưa nhiều thao tác có liên quan vào cùng đơn vị commit; vẫn cần kiểm tra bất biến và khả năng có conflict/retry.

Ví dụ MongoDB cập nhật nguyên tử một document mà không cần transaction nhiều document:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.inc;

// products là MongoCollection<Document> dùng chung.
long quantity = 2;
UpdateResult result = products.updateOne(
    and(eq("_id", "sku-42"), gte("stock", quantity)),
    inc("stock", -quantity)
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Chưa có xác nhận ghi");
}
if (result.getMatchedCount() == 0) {
    // Sản phẩm không tồn tại hoặc không đủ hàng.
    throw new IllegalStateException("Không thể trừ tồn kho");
}
~~~

Giả sử **stock** lưu bằng kiểu số nguyên đủ rộng và dữ liệu có giá trị hợp lệ. Điều kiện **gte** và **inc** nằm trong **cùng một lệnh**; update một document trong MongoDB có tính nguyên tử. Nếu toàn bộ nghiệp vụ chỉ cần bảo vệ tồn kho của một document, đây thường là giải pháp đơn giản và phù hợp hơn transaction nhiều document. Nếu nghiệp vụ còn phải tạo đơn hàng ở collection khác như một đơn vị, cần thiết kế transaction hoặc workflow tương ứng.

## 5. MongoDB: từ cập nhật một document tới transaction nhiều document

MongoDB cung cấp atomicity cho thao tác ghi trên **một document**. Với nhiều document hoặc collection cần cùng commit, MongoDB hỗ trợ transaction trong các môi trường triển khai phù hợp như replica set và sharded cluster, theo các giới hạn phiên bản, cấu hình và tải.

### 5.1. Hai lệnh độc lập qua cùng client không phải một transaction

~~~java
accounts.updateOne(
    eq("_id", "wallet-A"), inc("balance", -100_000L));
accounts.updateOne(
    eq("_id", "wallet-B"), inc("balance", 100_000L));
~~~

Hai lệnh chạy theo thứ tự nhưng không được bao bởi một **ClientSession transaction**. Nếu lệnh 2 thất bại, lệnh 1 không tự rollback. Nếu cần kiểm tra số dư và bảo đảm hai mutation cùng thành công, phải triển khai điều kiện và ranh giới giao dịch rõ ràng.

### 5.2. Ví dụ Java Driver: hai cập nhật trong cùng transaction

Ví dụ giả định collection **accounts** có document **_id** là String và **balance** là số nguyên đơn vị tiền nhỏ nhất, không phải double. **MongoClient** được tạo một lần ở cấp ứng dụng; trong đoạn dưới, **accounts** lấy từ client đó.

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.TransactionOptions;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.inc;

void transfer(
        MongoClient client,
        MongoCollection<Document> accounts,
        String from,
        String to,
        long amount) {

    if (amount <= 0 || from.equals(to)) {
        throw new IllegalArgumentException("Yêu cầu chuyển không hợp lệ");
    }

    TransactionOptions options = TransactionOptions.builder()
        .readPreference(ReadPreference.primary())
        .readConcern(ReadConcern.SNAPSHOT)
        .writeConcern(WriteConcern.MAJORITY)
        .build();

    try (ClientSession session = client.startSession()) {
        session.withTransaction(() -> {
            UpdateResult debit = accounts.updateOne(
                session,
                and(eq("_id", from), gte("balance", amount)),
                inc("balance", -amount)
            );
            if (debit.getMatchedCount() != 1) {
                throw new IllegalStateException(
                    "Ví nguồn không tồn tại hoặc không đủ tiền");
            }

            UpdateResult credit = accounts.updateOne(
                session,
                eq("_id", to),
                inc("balance", amount)
            );
            if (credit.getMatchedCount() != 1) {
                throw new IllegalStateException(
                    "Ví đích không tồn tại");
            }
            return null;
        }, options);
    }
}
~~~

**Những điều quan trọng trong ví dụ:**

- Cả hai lệnh **updateOne** nhận cùng **ClientSession**, và lambda nằm trong **withTransaction(...)**.
- Nếu ví nguồn không đủ tiền hoặc ví đích không tồn tại, code ném exception để transaction không commit các thay đổi như một giao dịch thành công.
- Nếu commit thành công, MongoDB công bố thay đổi theo semantics transaction thay vì hai lần ghi độc lập. Mức bền vững còn phụ thuộc **write concern**, journaling và topology.
- **withTransaction** có thể retry callback/commit khi gặp một số lỗi transient theo cơ chế driver. Không gửi email, gọi cổng thanh toán hoặc publish message như tác dụng phụ không idempotent trực tiếp trong callback.
- Mã giả định số dư không vượt giới hạn số nguyên và các bất biến khác đã được xác định; sản phẩm thật cần **operationId/idempotency**, audit và kiểm tra chính xác hơn.
- Session thuộc một đơn vị công việc, không được chia sẻ tùy tiện giữa nhiều thread; client mới là tài nguyên dài hạn.

Một transaction không thể kéo dài vô hạn: thời hạn transaction, dữ liệu phải giữ trong snapshot, write conflict và giới hạn môi trường có thể làm nó abort. Giữ transaction **ngắn, ít tương tác bên ngoài và chỉ bao những gì cần commit cùng nhau**.

### 5.3. Cạnh tranh và transaction retry

Nếu hai transaction đồng thời cập nhật cùng document, một transaction có thể gặp **write conflict** và bị abort/retry tùy lỗi. Transaction không có nghĩa cả hai request sẽ luôn thành công ngay lần đầu.

Khi commit trả timeout hoặc không nhận được phản hồi, **không thể mặc định transaction chưa được commit**. MongoDB driver có cơ chế xử lý những lỗi như **UnknownTransactionCommitResult**; ứng dụng phải tôn trọng quy tắc retry của driver và thiết kế thao tác nghiệp vụ có khả năng kiểm tra/deduplicate.

Đừng tự mở transaction mới và thực hiện lại chuyển tiền bằng **operationId mới** chỉ vì HTTP client timeout. Đó có thể là lần chuyển thứ hai, không phải hoàn tất lần chuyển đầu.

## 6. Redis: MULTI/EXEC là nhóm lệnh nguyên tử về lịch thực thi, không phải rollback kiểu SQL

Redis hỗ trợ **MULTI** để xếp các lệnh vào hàng đợi và **EXEC** để thực thi chúng. Trong quá trình thực thi EXEC, các lệnh của giao dịch không bị lệnh từ client khác chen vào giữa theo semantics Redis. Tuy nhiên, **Redis MULTI/EXEC không cung cấp rollback cho các lệnh đã chạy nếu một lệnh gặp lỗi runtime**. Đây là khác biệt cốt lõi so với suy nghĩ “chỉ cần bọc nhiều lệnh thì lỗi sẽ hoàn tác tất cả”.

### 6.1. MULTI/EXEC khác pipeline

| Cách | Ý nghĩa | Rủi ro cần nhớ |
| --- | --- | --- |
| **Hai lệnh GET/SET riêng** | Mỗi lệnh chạy độc lập | Client khác có thể thay đổi key giữa hai lệnh |
| **Pipeline** | Gom lệnh để giảm round-trip | Không tự tạo transaction, không bảo đảm không interleave theo hợp đồng pipeline |
| **MULTI ... EXEC** | Queue lệnh rồi chạy như một nhóm không bị chen lệnh khác vào lúc EXEC | Không rollback các lệnh đã thành công nếu lệnh khác lỗi khi thực thi |
| **WATCH + MULTI/EXEC** | Optimistic concurrency: hủy việc thực thi khi key được theo dõi thay đổi trước EXEC | Phải theo dõi đúng key, trên cùng connection, và xử lý conflict/retry |
| **Lua script / Redis Functions** | Logic nhiều bước chạy nguyên tử trong ngữ cảnh thực thi server theo semantics của Redis | Script error không phải rollback giao dịch SQL; cần giới hạn độ phức tạp và kiểm tra persistence |

Ví dụ một chuỗi Redis:

~~~text
MULTI
DECRBY wallet:A 100000
INCRBY wallet:B 100000
EXEC
~~~

Nếu **wallet:A** chứa một giá trị không phải số nguyên và lệnh DECRBY gặp lỗi trong khi **wallet:B** hợp lệ, thao tác với B có thể vẫn thực hiện. Redis sẽ trả kết quả/lỗi tương ứng từng lệnh trong EXEC; **không tự hoàn tác** lệnh thành công. Vì vậy ví dụ này **chưa đủ** để triển khai chuyển tiền với bảo đảm all-or-nothing/không âm.

### 6.2. WATCH để tránh ghi đè do đọc trạng thái cũ

Một ví dụ Java với Jedis (pool đã được khởi tạo bởi ứng dụng) minh họa **optimistic check** trên một key trước khi thay đổi:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Transaction;
import java.util.List;

boolean withdraw(
        JedisPool pool, String walletKey, long amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("Số tiền phải dương");
    }

    try (Jedis jedis = pool.getResource()) {
        jedis.watch(walletKey);

        String current = jedis.get(walletKey);
        if (current == null) {
            jedis.unwatch();
            return false;
        }
        long balance = Long.parseLong(current);
        if (balance < amount) {
            jedis.unwatch();
            return false;
        }

        Transaction tx = jedis.multi();
        tx.decrBy(walletKey, amount);
        List<Object> replies = tx.exec();

        // Một số API/phiên bản biểu diễn WATCH conflict bằng
        // null/empty hoặc exception; kiểm tra hợp đồng thư viện.
        return replies != null && !replies.isEmpty();
    }
}
~~~

Điều kiện **balance >= amount** ở trên được kiểm tra trước khi MULTI. **WATCH** làm EXEC không áp dụng nhóm lệnh nếu **walletKey** đã bị thay đổi bởi client khác trong khoảng thời gian theo dõi. Kết quả conflict không phải lỗi hệ thống cố định: có thể trả cho caller thử lại với giới hạn hoặc báo xung đột.

Đây là ví dụ trên **một key số nguyên**, không phải giao dịch chuyển giữa hai ví. Giá trị sai kiểu, tràn số, server restart, replication và kết quả ghi khi timeout cần xử lý riêng. Nếu chỉ cần cập nhật đơn key với điều kiện, một **Lua script/Redis Function** hoặc cách biểu diễn thích hợp có thể giúp kiểm tra và thay đổi nguyên tử mà không phải round-trip GET/WATCH nhiều lần.

**Cùng connection:** WATCH, GET, MULTI, EXEC phải diễn ra trên đúng kết nối theo semantics Redis. Không để adapter mượn một connection cho WATCH rồi vô tình phát EXEC trên connection khác. Với Redis Cluster, thao tác nhiều key có thể bị giới hạn bởi **hash slot**; không mặc định MULTI trên hai key bất kỳ khác slot sẽ hoạt động.

### 6.3. Redis persistence khác transaction execution

Việc EXEC trả thành công không tự chứng minh dữ liệu đã được ghi bền vững trên các replica hoặc fsync vào đĩa. Redis có cấu hình **RDB**, **AOF**, **replication** và các lệnh liên quan đến chờ xác nhận như **WAIT/WAITAOF** trên phiên bản hỗ trợ. Các cơ chế đó giải quyết **mức bền vững**, không thay thế việc kiểm tra business invariant và không biến lỗi runtime trong MULTI thành rollback.

## 7. Cassandra: BATCH không phải transaction nhiều hàng với isolation kiểu SQL

Cassandra được thiết kế dựa trên partitioning và replication. Trong CQL, **BATCH** gom nhiều mutation; **logged batch** hỗ trợ bảo đảm atomicity của các mutation theo semantics Cassandra qua phục hồi eventual khi có lỗi. Tuy nhiên BATCH **không cung cấp isolation đầy đủ cho nhiều partition như một SQL transaction**, cũng không tự kiểm tra điều kiện số dư hoặc ngăn mọi update cạnh tranh.

### 7.1. Không dùng BATCH làm phím tắt cho chuyển tiền

Ví dụ cú pháp:

~~~sql
BEGIN LOGGED BATCH
  UPDATE wallet.account_by_id
  SET balance = 400000
  WHERE wallet_id = 11111111-1111-4111-8111-111111111111;

  UPDATE wallet.account_by_id
  SET balance = 200000
  WHERE wallet_id = 22222222-2222-4222-8222-222222222222;
APPLY BATCH;
~~~

Câu lệnh này **không đọc số dư hiện tại và không xác thực** rằng số tiền chuyển có sẵn. Hai giá trị balance còn được tính từ trạng thái giả định; nếu một request khác đồng thời thay đổi ví A hoặc B thì có thể xảy ra lost update. Việc gói chúng vào **logged batch** không tạo cơ chế compare-and-set tự động hoặc isolation mạnh cho cả hai partition.

Ngoài ra, logged batch trải rộng nhiều partition có thể gây chi phí coordinator/batchlog và không phải công cụ tăng throughput mặc định. Chọn batch dựa trên semantics và giới hạn thực sự; ưu tiên thiết kế theo partition/access pattern, cân nhắc mô hình dữ liệu khác khi yêu cầu giao dịch không phù hợp.

### 7.2. LWT cho cập nhật có điều kiện trong phạm vi hỗ trợ

Cassandra hỗ trợ **Lightweight Transactions (LWT)**/conditional statements với **IF**, dùng cơ chế đồng thuận để kiểm tra điều kiện khi cập nhật.

Giả sử bảng:

~~~sql
CREATE TABLE wallet.account_by_id (
    wallet_id uuid PRIMARY KEY,
    balance bigint
);
~~~

Một cập nhật compare-and-set Java:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.util.UUID;

// session là CqlSession dùng chung.
UUID walletId = UUID.fromString(
    "11111111-1111-4111-8111-111111111111");
long expectedBalance = 500000L;
long nextBalance = 400000L;

PreparedStatement cas = session.prepare(
    "UPDATE wallet.account_by_id SET balance = ? "
        + "WHERE wallet_id = ? IF balance = ?"
);

ResultSet result = session.execute(
    cas.bind(nextBalance, walletId, expectedBalance)
);

if (result.wasApplied()) {
    System.out.println("Điều kiện đã áp dụng");
} else {
    System.out.println("Bản ghi đã đổi hoặc điều kiện không khớp");
}
~~~

**wasApplied()** cho biết lệnh có điều kiện được áp dụng hay không; đây không phải một transaction nguyên tử bao hai ví ở hai partition khác nhau. Ví dụ cũng giả định **expectedBalance** được lấy từ đường đọc có semantics phù hợp; logic phải đọc lại và quyết định nếu xung đột. LWT có chi phí cao hơn ghi thông thường và cần xem consistency/serial consistency theo phiên bản/triển khai.

Nếu cần chuyển tiền giữa hai tài khoản ở hai partition, có thể cân nhắc mô hình sổ cái/ledger và trạng thái chuyển tiền **PENDING → COMMITTED/FAILED**, áp dụng workflow có idempotency/đối soát. Không nên hứa “hai CQL UPDATE trong một BATCH là transaction ACID giống RDBMS”.

## 8. Neo4j: transaction cho các thao tác trong cùng graph database

Neo4j Java Driver có session và API transaction. Một lệnh Cypher riêng được thực thi trong transaction riêng theo chế độ auto-commit; gửi hai lệnh auto-commit liên tiếp **không có nghĩa chúng được rollback cùng nhau** nếu lệnh thứ hai thất bại. Muốn commit như một đơn vị, sử dụng managed hoặc explicit transaction thích hợp.

### 8.1. Ví dụ hai thao tác trong cùng managed transaction

Giả sử graph có constraint duy nhất trên **Person.id**:

~~~cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.id IS UNIQUE;
~~~

Java:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

void createConnection(Driver driver, String fromId, String toId) {
    try (Session session = driver.session()) {
        session.executeWrite(tx -> {
            tx.run(
                "MERGE (a:Person {id: $from})",
                Values.parameters("from", fromId)
            ).consume();

            tx.run(
                "MERGE (b:Person {id: $to}) "
                    + "WITH b MATCH (a:Person {id: $from}) "
                    + "MERGE (a)-[:KNOWS]->(b)",
                Values.parameters(
                    "from", fromId,
                    "to", toId
                )
            ).consume();
            return null;
        });
    }
}
~~~

Hai lệnh **tx.run(...)** chạy trong cùng transaction do **executeWrite(...)** quản lý. Nếu transaction commit thành công, cả hai thay đổi được commit theo semantics Neo4j; nếu transaction abort trước commit, các thay đổi chưa commit được rollback. Dùng **MERGE** và constraint phù hợp có thể giảm việc tạo trùng node/relationship, nhưng phải kiểm tra ràng buộc uniqueness, chiều cạnh, concurrency và tính đúng đắn của Cypher.

**Lưu ý quan trọng:** callback của managed transaction có thể được driver retry với một số lỗi transient. Không gọi API thu tiền, gửi email hoặc publish message không idempotent ngay trong callback. Giao dịch này thuộc **một graph database** theo giới hạn Neo4j; nó không bao cả MongoDB hay Redis.

### 8.2. Đảm bảo transaction không tự giải quyết mọi xung đột

Transaction cung cấp ranh giới commit và cơ chế isolation của Neo4j, nhưng ứng dụng vẫn phải chọn khóa nghiệp vụ, index/constraint, cách khóa/cập nhật và xử lý concurrent writer. Ví dụ hai request muốn tạo hai node có cùng ID nên có constraint duy nhất; chỉ kiểm tra bằng MATCH trước CREATE không đủ an toàn khi chạy đồng thời.

Nếu câu Cypher có traversal lớn hoặc transaction giữ lock lâu, throughput và độ trễ có thể giảm. Hãy giới hạn đơn vị công việc, dùng điểm bắt đầu được index và đo **EXPLAIN/PROFILE** cùng thời gian giữ transaction.

## 9. Bảng so sánh: bảo đảm thực sự nằm ở đâu?

| Hệ / cơ chế | Đơn vị nguyên tử hoặc điều kiện | Isolation và concurrency | Những gì **không** tự được bảo đảm |
| --- | --- | --- | --- |
| **MongoDB updateOne** | Ghi nguyên tử một document | Điều kiện filter áp cùng update; có thể dùng version/CAS | Hai document/collection khác nhau cùng commit |
| **MongoDB transaction** | Nhiều document/operation qua cùng ClientSession | Transaction isolation theo cơ chế MongoDB, xử lý write conflict | Giao dịch qua Redis/Neo4j/Cassandra, exactly-once HTTP retry |
| **Redis lệnh đơn** | Từng lệnh theo semantics Redis | Thực thi lệnh nguyên tử trên server theo phạm vi tương ứng | Nhiều lệnh GET → SET tự động là transaction |
| **Redis MULTI/EXEC** | Nhóm lệnh không bị chen khi EXEC | WATCH giúp optimistic check trước EXEC | Rollback lệnh đã thành công nếu lệnh sau lỗi runtime; durability mặc định |
| **Redis Lua/Function** | Logic chạy nguyên tử theo model thực thi Redis | Có thể kiểm tra và sửa nhiều key thích hợp trong script | Rollback kiểu SQL, transaction xuyên kho, khả năng không mất dữ liệu mọi trường hợp |
| **Cassandra UPDATE thường** | Mutation theo khóa, upsert semantics | Consistency level quyết định điều kiện đọc/ghi; cập nhật cạnh tranh cần xử lý | MatchedCount, CAS hoặc isolation nhiều hàng như SQL |
| **Cassandra logged BATCH** | Nhóm mutation có atomicity theo semantics batch Cassandra | Không phải isolation đầy đủ giữa nhiều partition | Transaction nhiều partition bảo toàn mọi business invariant |
| **Cassandra LWT/IF** | Ghi có điều kiện theo phạm vi được hỗ trợ | Compare-and-set qua đồng thuận; có chi phí và serial consistency | Transaction SQL tổng quát qua nhiều partition |
| **Neo4j transaction** | Nhiều Cypher operation trong cùng transaction | Neo4j transaction/locking/constraint; có thể gặp conflict | Giao dịch xuyên engine, không lặp callback có tác dụng phụ |

Không nên xem bảng này như đặc tả thay thế tài liệu phiên bản cụ thể. Khi triển khai, xác minh API driver/engine và tính năng của gói managed đang dùng. **Tính nguyên tử, tính cô lập và tính bền vững phải được đánh giá riêng** cùng với quy mô và loại lỗi thực tế.

## 10. Spring @Transactional có đủ để biến mọi lệnh thành một giao dịch?

Trong Spring, annotation **@Transactional** khai báo ranh giới giao dịch cho một **transaction manager** được cấu hình. Hiệu lực phụ thuộc datastore, client/session và cách lời gọi đi qua Spring proxy hoặc cơ chế transaction tương ứng.

Ví dụ sai lầm thường gặp:

~~~java
@org.springframework.transaction.annotation.Transactional
public void checkout(Order order) {
    mongoOrderRepository.save(order);
    redisTemplate.opsForValue().set(
        "order:" + order.id(), "CREATED");
}
~~~

**Không thể kết luận** hai thao tác trên được commit/rollback nguyên tử chỉ vì method có @Transactional. Một MongoDB transaction manager, nếu cấu hình, quản lý transaction MongoDB; thao tác Redis không tự tham gia cùng commit nguyên tử. Trong hệ Spring hỗ trợ nhiều transaction manager, cần chỉ rõ manager và hiểu giới hạn của từng resource.

Tương tự, Spring Data Cassandra repository, RedisTemplate và Neo4j repository **không mặc nhiên chia sẻ một transaction toàn cục**. Sự khác biệt nằm ở engine, cách wiring và cơ chế tham gia transaction, không chỉ cú pháp annotation.

Với một engine có transaction được hỗ trợ, @Transactional có thể giúp truyền transaction context qua repository/template, nhưng phải kiểm tra **transaction manager**, propagation, exception/rollback rule, việc gọi method trong cùng bean, reactive context nếu dùng reactive và các thư viện truy cập dữ liệu tham gia đúng resource.

## 11. Khi có hai database: không tồn tại một rollback chung mặc định

Giả sử service Java lưu đơn hàng trong MongoDB, sau đó xóa cache Redis:

~~~text
Bước 1: MongoDB commit đơn hàng mới     -> thành công
Bước 2: Redis DEL cache key             -> timeout
~~~

Không có transaction đa engine mặc định để rollback MongoDB khi Redis không phản hồi. Nếu cache là dữ liệu có thể tái tạo, một chiến lược hợp lý là **MongoDB làm nguồn dữ liệu chính**, sau commit lên lịch invalidation/retry; đường đọc phải chịu được cache chưa cập nhật hoặc đọc lại source khi cần.

Nếu bước thứ hai không phải cache mà là một thao tác nghiệp vụ không thể tái tạo, cần thiết kế **workflow nhiều trạng thái**, **outbox** hoặc **saga** với bước bù trừ và idempotency. Bù trừ không có nghĩa có thể hoàn tác tuyệt đối tác dụng đã lộ ra bên ngoài (ví dụ email đã gửi hoặc giao dịch ở bên thứ ba).

### 11.1. Transactional outbox: gắn thay đổi và sự kiện trong một nguồn dữ liệu

Một thiết kế thường dùng:

1. Trong **transaction MongoDB**, ghi đơn hàng và một bản ghi **outbox event** trong cùng database.
2. Sau commit, worker đọc outbox chưa gửi và publish lên message broker.
3. Khi broker xác nhận, đánh dấu event đã gửi hoặc tiến trình sẽ thử lại.
4. Consumer xử lý event theo **eventId/idempotencyKey** để chống tác dụng hai lần.

~~~mermaid
flowchart LR
    API["Java API"] --> TX["Transaction trong một database"]
    TX --> ORD["Order document"]
    TX --> OUT["Outbox event"]
    OUT --> W["Publisher worker"]
    W --> MQ["Message broker"]
    MQ --> C["Consumer idempotent"]
    C --> TARGET["Kho dữ liệu / projection khác"]
~~~

Outbox giải quyết khoảng trống **ghi dữ liệu thành công nhưng publish event bị bỏ lỡ** bằng cách lưu sự kiện cùng transaction nguồn. Tuy nhiên publisher có thể gửi lại event nếu đã publish nhưng chưa kịp đánh dấu; vì vậy consumer **phải idempotent**. Đây không phải distributed ACID transaction xuyên broker và database đích.

### 11.2. Saga và trạng thái bù trừ

Với quy trình trải qua nhiều service, có thể mô hình hóa trạng thái:

~~~text
REQUESTED -> RESERVED -> CONFIRMED
               |
               +-> FAILED -> COMPENSATING -> COMPENSATED
~~~

Mỗi bước có một commit cục bộ, lưu **operationId** và kết quả; khi bước sau thất bại, bước bù trừ cố gắng khôi phục một bất biến nghiệp vụ được chấp nhận. Quy trình này không giống rollback không thể quan sát: trạng thái trung gian có thể đã được nhìn thấy, và các thao tác bù trừ cũng có thể thất bại cần retry/đối soát.

## 12. Timeout tại thời điểm commit: kết quả chưa rõ

Một tình huống điển hình:

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant D as Driver
    participant S as Database
    A->>D: Yêu cầu commit
    D->>S: COMMIT
    S->>S: Commit thành công
    S--xD: Mất phản hồi
    D-->>A: Timeout / unknown outcome
    Note over A,S: Không thể suy rằng chưa commit chỉ vì client không thấy ACK
~~~

Nếu service mở **một giao dịch mới với ID mới** để làm lại toàn bộ thao tác, nó có thể thực hiện nghiệp vụ lần thứ hai. Phương án tốt hơn:

- Sử dụng **operationId** ổn định cho một yêu cầu và áp dụng uniqueness/deduplication phù hợp tại nguồn dữ liệu chính.
- Theo quy tắc retry chính thức của driver khi commit có kết quả chưa rõ; không tự trộn retry ở nhiều tầng mà không kiểm soát số lần.
- Có khả năng **tra cứu trạng thái nghiệp vụ theo operationId** sau timeout để quyết định trả kết quả hoặc tiếp tục.
- Thiết kế **deadline, backoff, số lần retry tối đa**, phân loại lỗi transient so với lỗi cấu hình, xung đột nghiệp vụ.
- Ghi log/tracing và metric để biết số lần commit không rõ outcome, số lần conflict, transaction abort, thời gian giữ lock và lượng request retry.

**Atomicity không đồng nghĩa exactly-once.** Một transaction bảo đảm tính nguyên tử trong engine không tự bảo đảm client HTTP chỉ gửi một lần, message chỉ giao một lần, hay callback không được retry.

## 13. Chọn công cụ tối thiểu đáp ứng bất biến

| Nhu cầu | Cách bắt đầu thường phù hợp | Vì sao |
| --- | --- | --- |
| Trừ tồn kho một document MongoDB nếu đủ hàng | **updateOne với điều kiện stock >= amount** | Một lệnh nguyên tử, ít overhead hơn transaction nhiều document |
| Ghi đơn hàng và record outbox cùng MongoDB | **Transaction nhiều document** | Hai document phải cùng commit hoặc abort |
| Gán key Redis chỉ khi chưa tồn tại | **SET với NX** | Một lệnh có điều kiện; không cần GET rồi SET |
| Cập nhật Redis key nếu giá trị chưa đổi | **WATCH + MULTI/EXEC** hoặc logic nguyên tử thích hợp | Phát hiện xung đột của optimistic concurrency |
| Nhiều command Redis có lỗi runtime có thể xảy ra | **Thiết kế lại logic**, kiểm tra kiểu và cân nhắc Lua/Function | MULTI/EXEC không rollback lệnh đã thành công |
| Cassandra cập nhật một hàng khi version đúng | **LWT IF version = ?** | CAS trong phạm vi phù hợp, chấp nhận overhead |
| Cassandra ghi nhiều partition với kỳ vọng ACID | **Xem lại mô hình dữ liệu hoặc workflow** | BATCH không cung cấp isolation SQL tổng quát |
| Neo4j tạo node và quan hệ cùng commit | **Managed transaction** | Nhiều câu Cypher thuộc một transaction graph |
| MongoDB + Redis hoặc broker | **Outbox, idempotency, reconciliation** | Không có một commit/rollback đa engine mặc định |

Đừng mặc định transaction càng lớn càng an toàn. Transaction dài dễ giữ tài nguyên/lock lâu, tăng conflict, giảm throughput và làm failover phức tạp. Hãy xác định **bất biến cần bảo vệ**, gom tối thiểu dữ liệu phải commit cùng nhau, rồi dùng cơ chế nhỏ nhất đáp ứng đúng bảo đảm.

## 14. Kiểm thử giao dịch: cần tạo lỗi ở đúng thời điểm

| Trường hợp | Mục tiêu kiểm chứng |
| --- | --- |
| Lỗi trước lệnh đầu | Không có thay đổi ngoài ý muốn |
| Lỗi sau lệnh 1 nhưng trước lệnh 2 trong code không transaction | Chứng minh có thể tồn tại trạng thái dở dang |
| Lỗi trong transaction trước commit | Các thay đổi chưa commit không trở thành một kết quả giao dịch thành công |
| Hai request cùng trừ tồn kho | Không oversell hoặc lost update khi có điều kiện/version |
| Hai worker cùng tạo bản ghi có business ID giống nhau | Constraint/conditional write ngăn duplicate |
| MongoDB write conflict / transaction retry | Callback không phát ra tác dụng phụ không idempotent; có deadline/retry limit |
| Redis MULTI có một lệnh lỗi runtime | Xác nhận lệnh khác có thể đã được thực hiện; không giả định rollback |
| Redis WATCH conflict | EXEC không áp dụng nhóm lệnh theo dõi; code xử lý conflict |
| Cassandra LWT điều kiện không thỏa | **wasApplied=false** được xử lý đúng, không coi là timeout |
| Cassandra BATCH nhiều partition | Không giả định có isolation của transaction đa hàng |
| Neo4j lỗi một câu trong transaction | Khi transaction abort, không xuất hiện trạng thái dở dang như các auto-commit độc lập |
| Mất phản hồi sau commit | Đối soát theo operationId, không thực thi lại nghiệp vụ lần hai |
| MongoDB commit thành công, publish event thất bại | Outbox worker có thể gửi lại, consumer idempotent |
| Failover hoặc node crash | Bảo đảm persistence/replication được đo theo RPO/RTO đã xác định |

Unit test với mock repository có thể xác minh luồng gọi, nhưng **không chứng minh** atomicity, lock, write concern hay transaction isolation thật. Cần integration test với engine phù hợp, chủ động tạo lỗi và chạy nhiều tác vụ đồng thời để kiểm tra bất biến.

### Một bài test đồng thời đơn giản

Giả sử 100 request cùng giảm một sản phẩm có **stock = 10** xuống 1 đơn vị mỗi request:

1. Khởi tạo tồn kho 10.
2. Cho 100 worker gọi atomic conditional update cùng lúc.
3. Chỉ tối đa 10 thao tác được xác nhận thành công; số tồn kho cuối không được âm.
4. Với các thao tác nhận timeout, không đếm ngay là thất bại chắc chắn; đối soát theo operationId hoặc kết quả ghi.
5. Lặp lại dưới failover và tải cao; đo số conflict, retry và latency p95/p99.

Test này giúp chứng minh điều kiện ghi một document được triển khai phù hợp. Nó **không thay thế** test chuyển tiền nhiều bản ghi hay workflow đa hệ.

## 15. Những nhầm lẫn cần tránh

**“Hai câu lệnh nằm trong cùng method Java nên có chung transaction.”** Sai. Transaction phải được mở/commit theo engine và các lệnh phải tham gia đúng transaction context.

**“Pipeline làm các lệnh nguyên tử.”** Sai. Pipeline chủ yếu tối ưu trao đổi mạng, không tạo rollback/isolation.

**“Redis MULTI/EXEC lỗi một lệnh thì các lệnh còn lại sẽ hoàn tác.”** Sai. Lỗi runtime không rollback các lệnh thành công khác trong EXEC.

**“Cassandra BATCH giống giao dịch ACID nhiều hàng của RDBMS.”** Sai. BATCH có semantics atomicity riêng nhưng không cung cấp isolation đa partition tương đương một transaction SQL tổng quát.

**“MongoDB có transaction nên không cần unique constraint hoặc kiểm tra số dư.”** Sai. Transaction không thay thế bất biến nghiệp vụ; vẫn cần điều kiện cập nhật, schema/index và handling conflict.

**“Có @Transactional nghĩa là MongoDB và Redis cùng rollback.”** Sai. Cần hiểu transaction manager và resource; không có cơ chế commit chung mặc định.

**“Đã commit thành công một lần thì request retry chắc chắn không gây trùng.”** Sai. Phải có operationId/deduplication và kiểm tra kết quả chưa rõ.

**“Giao dịch bao càng nhiều service càng tốt.”** Không. Một transaction thường chỉ bao phạm vi một engine hoặc resource được hỗ trợ; giữ transaction dài qua HTTP hoặc message broker có thể làm giảm hiệu năng và không tạo distributed ACID.

## 16. Bài tập áp dụng

**Tình huống 1 — MongoDB.** Service gọi updateOne để trừ tiền A, sau đó gọi updateOne để cộng tiền B qua cùng MongoClient. Lệnh thứ hai timeout. Có thể nói hai lệnh tự rollback không? Nếu dùng withTransaction, có những thay đổi nào về cách truyền session và xử lý retry?

**Tình huống 2 — Tồn kho.** Hai worker cùng đọc stock=1, rồi cùng ghi stock=0. Cả hai đều báo bán thành công. Đề xuất một thao tác MongoDB đơn lẻ để bảo vệ invariant stock không âm.

**Tình huống 3 — Redis.** Một transaction MULTI/EXEC gồm DECRBY wallet:A và INCRBY wallet:B. wallet:A là chuỗi không thể chuyển sang số nguyên, wallet:B hợp lệ. Điều gì có thể xảy ra và vì sao không gọi đây là rollback all-or-nothing?

**Tình huống 4 — WATCH.** Worker 1 WATCH key, đọc phiên bản cũ và chuẩn bị update. Worker 2 thay đổi key trước EXEC. Worker 1 cần xử lý kết quả như thế nào?

**Tình huống 5 — Cassandra.** Nhóm bọc hai UPDATE thuộc hai partition khác nhau trong BEGIN LOGGED BATCH và tuyên bố hai tài khoản sẽ không bao giờ bị quan sát ở trạng thái trung gian. Phần khẳng định nào không được BATCH bảo đảm?

**Tình huống 6 — LWT.** CQL UPDATE ... IF version=7 trả **wasApplied=false**. Đây có phải lỗi mất kết nối không? Có được tăng version lên 8 và ghi tiếp không cần đọc lại không?

**Tình huống 7 — Neo4j.** Một Java service chạy hai session.run độc lập: tạo Person rồi tạo relationship. Lệnh thứ hai lỗi. Làm thế nào để ràng buộc hai thao tác trong một transaction? Vì sao cần unique constraint cho Person.id?

**Tình huống 8 — Spring.** Phương thức @Transactional gọi MongoRepository.save và StringRedisTemplate.opsForValue().set. Redis lỗi sau MongoDB commit. Có thể mong MongoDB tự rollback không?

**Tình huống 9 — Outbox.** Worker publish một sự kiện thành công nhưng crash trước khi đánh dấu outbox là SENT. Sau khi khởi động lại worker gửi lại. Consumer cần bảo đảm gì?

**Tình huống 10 — Commit timeout.** Một giao dịch tạo order đã commit ở server nhưng Java nhận timeout. Client gửi lại yêu cầu với ID mới. Những lỗi nghiệp vụ nào có thể xảy ra?

### Gợi ý trả lời

1. Hai lệnh độc lập không tự rollback. Với MongoDB transaction phải dùng một ClientSession cho mọi thao tác thuộc giao dịch, commit/abort theo API, xử lý write conflict và trường hợp commit outcome chưa rõ; không gắn tác dụng phụ ngoài DB vào callback có thể retry.
2. Dùng **updateOne** với filter vừa khớp sản phẩm vừa yêu cầu **stock >= 1**, và phép **inc("stock", -1)**; chỉ báo thành công nếu ghi được xác nhận và matchedCount phù hợp.
3. DECRBY có thể lỗi vì sai kiểu, còn INCRBY vẫn có thể thành công trong EXEC; Redis không rollback lệnh đã thực thi vì một lệnh khác lỗi runtime.
4. WATCH conflict khiến EXEC không áp dụng các lệnh đã queue theo semantics; worker cần đọc lại trạng thái rồi retry có giới hạn hoặc trả conflict, không coi như đã cập nhật.
5. BATCH không cung cấp isolation nhiều partition kiểu SQL, không tự kiểm soát số dư hoặc lost update; logged batch không phải một transfer transaction tổng quát.
6. Đó là điều kiện không khớp, thường do trạng thái/version đã thay đổi. Cần đọc lại và quyết định nghiệp vụ trước khi retry theo dữ liệu mới.
7. Dùng cùng Neo4j session với executeWrite/explicit transaction, các lệnh đều chạy trên transaction đó. Constraint ngăn tạo nhiều node cùng business ID dưới concurrency.
8. Không. @Transactional không mặc định tạo atomic commit xuyên MongoDB và Redis. Cần nguồn dữ liệu chính, invalidation/retry hoặc workflow phù hợp.
9. Consumer phải deduplicate/idempotent theo eventId hoặc operationId, vì outbox publisher có thể phát ít nhất một lần và gửi lặp.
10. Có thể tạo hai order hoặc hai tác dụng phụ. Cần idempotencyKey cố định, uniqueness và tra cứu outcome trước khi thực hiện lại.

## Ghi nhớ

**Nhiều lệnh cùng chạy không đồng nghĩa một giao dịch có bảo đảm.** Hãy xác định trước bất biến cần giữ, phạm vi tài nguyên phải commit cùng nhau và loại xung đột cần ngăn. MongoDB hỗ trợ multi-document transaction với session; Redis phân biệt pipeline, MULTI/EXEC, WATCH và durability; Cassandra phân biệt BATCH với LWT; Neo4j có transaction cho nhiều thao tác graph. Khi hành vi trải qua nhiều kho dữ liệu, cần outbox/saga, idempotency và đối soát thay vì giả định có rollback chung. Transaction chỉ thực sự đáng tin khi được đặt đúng ranh giới, hiểu đúng isolation/durability và được kiểm thử dưới cạnh tranh, lỗi mạng và timeout commit.
