# Bookmark và duy trì quan hệ nhân quả giữa các phiên khi cần

## 1. Vấn đề: ghi ở phiên A, đọc ở phiên B nhưng chưa thấy dữ liệu

Giả sử Order Service xử lý một yêu cầu Java: thêm khách hàng `C-71` và quan hệ mua `BOOK-01` vào Neo4j. Sau khi ghi thành công, giao diện gọi endpoint khác để đọc lịch sử quan hệ của khách. Endpoint đọc có thể tạo **Neo4j Session mới** và được định tuyến tới một thành viên cluster chưa quan sát kịp kết quả ghi.

~~~text
T0  Session A, WRITE: MERGE Customer + PURCHASED, COMMIT thành công
T1  Cluster leader đã ghi, một read replica vẫn đang theo sau
T2  Session B, READ: MATCH Customer -> PURCHASED
T3  Nếu không có liên kết nhân quả: B có thể đọc phiên bản chưa theo kịp
T4  Nếu B nhận bookmark từ A: B đợi trạng thái đủ mới trước khi thực hiện
~~~

**Bookmark** của Neo4j là một **token biểu diễn trạng thái giao dịch đã đạt được của database**. Khi truyền bookmark từ một công việc đã hoàn tất sang công việc phụ thuộc, driver/server sử dụng nó để bảo đảm transaction sau **không thực hiện trước khi trạng thái mà bookmark đại diện đã được thiết lập**. Đây là cơ chế **causal chaining/causal consistency** giữa các transactions hoặc sessions, không phải việc chuyển dữ liệu node/relationship trong token.

Bài học thuộc chương **Java và Neo4j** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách Java truy cập các mô hình lưu trữ NoSQL gồm MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), đánh giá driver, truy vấn, nhất quán, transaction, mở rộng và xử lý lỗi. Ở đây chúng ta tập trung vào **bookmark Neo4j trong Java Driver**, đặc biệt là chuyển phụ thuộc nhân quả giữa các phiên và các luồng request, rồi đặt nó vào kiến trúc nhiều kho một cách chính xác.

Sau bài học, bạn có thể:

1. Giải thích **causal consistency** và tình huống cần **read-your-writes** trên Neo4j cluster.
2. Phân biệt **bookmark**, **transaction**, **cluster routing**, **entity version** và **idempotency key**.
3. Dùng `Session.lastBookmarks()` và `SessionConfig.withBookmarks(...)` để nối session A → B.
4. Dùng `BookmarkManager` khi nhiều sessions trong cùng một causal scope cần chia sẻ bookmarks.
5. Hiểu cách `driver.executableQuery()` quản lý bookmarks và cách kết hợp với sessions.
6. Thiết kế truyền bookmark giữa service/HTTP request có giới hạn về bảo mật, lifetime và database scope.
7. Chẩn đoán timeout khi đợi bookmark, xử lý failover/unknown outcome và kiểm thử trong cluster.

## 2. Vì sao transaction thành công vẫn cần quan tâm đến phiên đọc khác?

Neo4j hỗ trợ **ACID transactions** cho một database. Trong một transaction được commit thành công, thay đổi node và relationship được ghi theo ngữ nghĩa transaction. Tuy nhiên, cluster có thể bao gồm leader/primary và các thành viên phục vụ read theo routing/configuration; việc dữ liệu đã được commit ở một phía **không tự đồng nghĩa mọi read endpoint trên mọi thành viên ngay lập tức quan sát cùng một trạng thái**.

~~~mermaid
sequenceDiagram
    participant A as Session A / Java writer
    participant P as Neo4j primary
    participant R as Read replica
    participant B as Session B / Java reader
    A->>P: MERGE OrderView / transaction commit
    P-->>A: Success + bookmark b17
    Note over P,R: Replication / apply chưa đồng bộ tức thời
    B->>R: READ không kèm phụ thuộc b17
    R-->>B: Có thể chưa thấy OrderView
    B->>R: READ có bookmark b17
    Note over R: Chờ áp dụng tối thiểu trạng thái b17
    R-->>B: Đọc được hiệu ứng đã commit theo b17
~~~

Sơ đồ thể hiện **khả năng phát sinh đọc cũ và cách bookmark đưa thêm ràng buộc**; không hứa request bookmark sẽ luôn thành công tức thì. Nếu replica chưa theo kịp hoặc cluster không thể đáp ứng trước deadline, request có thể **chờ và sau đó thất bại/timeout** thay vì trả dữ liệu cũ như thể đã đạt điều kiện.

### 2.1. Từ vựng cần chính xác

| Thuật ngữ | Ý nghĩa ở đây | Không phải |
|---|---|---|
| **Transaction** | Đơn vị commit/rollback cho các thao tác Neo4j | Giao dịch ACID xuyên Redis/MongoDB/Cassandra |
| **Bookmark** | Token thể hiện một mốc trạng thái đã đạt được của **Neo4j database** | Snapshot JSON, phiên bản node, mật khẩu hay distributed lock |
| **Causal consistency** | Công việc phụ thuộc có thể quan sát các thay đổi được xếp trước nó trong quan hệ nhân quả | Một snapshot bất biến cho mọi readers |
| **Read-your-writes** | Đọc sau có thể thấy những gì chính luồng công việc đã ghi trước đó | Bảo đảm mọi người đọc khác đều thấy ngay |
| **Eventual consistency** | Các replica/projections có thể theo kịp sau một khoảng trễ | Cam kết phản hồi mọi query tức thời |
| **Unique constraint** | Chống hai identity có cùng khóa nếu ràng buộc được thiết kế đúng | Bookmark |
| **Optimistic version** | Ngăn ghi đè trạng thái cũ theo revision của aggregate | Bookmark của Neo4j |

### 2.2. Bookmark là “đã đạt ít nhất mốc này”

Khi session sau được cấu hình với bookmark từ một transaction trước, nó không có nghĩa sẽ đọc **đúng y nguyên dữ liệu tại transaction đó**. Nó có thể thấy cả những transaction **mới hơn** đã commit. Bookmark là ràng buộc **mức tiến triển tối thiểu**, không phải point-in-time snapshot để tái hiện lịch sử.

Nếu luồng nghiệp vụ cần so sánh chính xác revision `8` của đơn hàng, hãy lưu `sourceVersion` hoặc thông tin domain và kiểm tra nó. Chỉ bookmark không cho biết một node `OrderView` đang ở version 8, 9 hay đã bị xóa bởi transaction mới hơn.

## 3. Khi nào cần bookmark và khi nào không?

### 3.1. Các trường hợp có phụ thuộc thực sự

| Workflow | Có nên nối nhân quả? | Vì sao |
|---|---|---|
| `POST /customers` ghi Neo4j, rồi `GET /customers/{id}` trong session khác | **Có, nếu API hứa read-your-writes** | GET cần thấy bản đã tạo |
| Hai worker độc lập tạo Customer A, B rồi worker C tạo quan hệ giữa A và B | **Có, truyền cả hai bookmark** | C cần nhìn thấy hai endpoint |
| API cập nhật graph sau đó truy vấn traversal trong session mới | **Có, nếu traversal phụ thuộc cập nhật** | Tránh read replica lùi |
| Một loạt read liên tiếp cùng session | **Thường tự được nối** | Driver quản lý bookmarks trong session |
| Truy vấn dashboard độc lập chấp nhận eventual consistency | **Không nhất thiết** | Chờ bookmark làm tăng latency không đem lại lợi ích rõ |
| Nhiều tenant chạy các công việc độc lập | **Không nên ép chung một causal chain toàn cục** | Tăng chờ và coupling không cần thiết |
| MongoDB vừa commit, Neo4j projector chưa chạy | **Bookmark Neo4j không giúp** | Phụ thuộc xảy ra **xuyên kho**, cần outbox/version/lag |

### 3.2. Lợi ích và đánh đổi

Bookmark giúp **đưa sự phụ thuộc của công việc vào database protocol** thay vì giả định “đã trả 200 thì node đọc ở đâu cũng xuất hiện tức thì”. Đổi lại, nó có thể:

- Tăng **độ trễ chờ** replication/application của transaction trước.
- Làm request phụ thuộc thất bại khi bookmark chưa thể được đáp ứng trước timeout.
- Buộc các thao tác không liên quan **chờ nhau** nếu ứng dụng dùng chung manager quá rộng.
- Tạo metadata cần truyền/giữ trong phạm vi các process/HTTP requests.

Vì vậy **chỉ áp bookmark khi có causal dependency**. Tránh bật một cơ chế đồng bộ trên mọi truy vấn chỉ để che việc chưa hiểu consistency contract.

## 4. Ba phạm vi hoạt động cần phân biệt

~~~mermaid
flowchart TD
    A["1. Trong một Session"] --> A1["Driver tự nối các transactions theo thứ tự"]
    B["2. Nhiều Sessions cùng Java service"] --> B1["lastBookmarks → withBookmarks hoặc BookmarkManager"]
    C["3. Nhiều Java services / HTTP requests"] --> C1["Truyền causal context rõ ràng và có kiểm soát"]
    D["4. Nhiều databases: MongoDB → Neo4j"] --> D1["Outbox, version và projection progress; không dùng Neo4j bookmark thay thế"]
~~~

**`Driver`** của Neo4j là đối tượng thường được chia sẻ và có connection pool. **`Session`** là một đơn vị làm việc nhẹ, không thread-safe cho các giao dịch concurrent tùy ý; tạo/đóng session theo use case. **`BookmarkManager`** giữ tập bookmark cho những sessions/queries thuộc **cùng phạm vi nhân quả** khi cần.

Không coi một Java session là HTTP user session. Session của Neo4j là abstraction driver; nó không thay thế authentication, authorization, cookie hoặc business workflow state.

## 5. Trong cùng một Session: tự duy trì quan hệ nhân quả

Khi chạy các transactions tuần tự trong một `Session`, Neo4j Driver tự quản lý bookmarks giữa những transactions đó. Một ví dụ Java Driver 6.x:

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class SameSessionExample {
    private final Driver driver;

    SameSessionExample(Driver driver) {
        this.driver = driver;
    }

    boolean createThenRead(String tenantId, String customerId) {
        var config = SessionConfig.builder()
            .withDatabase("neo4j")
            .build();

        try (var session = driver.session(config)) {
            session.executeWriteWithoutResult(tx -> {
                tx.run("""
                    MERGE (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    """, Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId
                )).consume();
            });

            return session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    RETURN count(c) AS n
                    """, Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId
                )).single().get("n").asLong() >= 1
            );
        }
    }
}
~~~

**Vì session được dùng tuần tự**, lần đọc có phụ thuộc vào lần ghi trước đó. Cần unique constraint trên `Customer(tenantId,customerId)` nếu domain yêu cầu đúng một Customer. Bookmark **không ngăn tạo trùng** và không tự bảo vệ quyền tenant.

### 5.1. Giới hạn của cách “giữ cùng session”

- Không dùng một `Session` chung cho các requests chạy đồng thời hoặc nhiều threads.
- Không giữ Neo4j transaction mở để đợi user bấm nút trên UI.
- Khi workflow qua hai HTTP requests, request sau có thể chạy trên **instance Java khác**; không thể dựa vào session object của request trước.
- Trong một transaction duy nhất, các câu Cypher được thực hiện cùng snapshot/transaction semantics; **bookmark có ý nghĩa chủ yếu giữa transactions**, không dùng để tạo atomicity bên trong một transaction.

## 6. Hai Session: lastBookmarks và withBookmarks

Ví dụ sát yêu cầu nhất: transaction ghi ở **Session A**, sau đó một **Session B** cần đọc node vừa được tạo.

~~~java
import java.util.Map;
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class CrossSessionExample {
    private final Driver driver;
    private final String database;

    CrossSessionExample(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    boolean writeThenRead(
        String tenantId, String customerId
    ) {
        Set<Bookmark> bookmarks;

        try (var writer = driver.session(
            SessionConfig.builder().withDatabase(database).build()
        )) {
            writer.executeWriteWithoutResult(tx ->
                tx.run("""
                    MERGE (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).consume()
            );

            // Chỉ lấy sau khi managed write đã trả thành công.
            bookmarks = writer.lastBookmarks();
        }

        try (var reader = driver.session(
            SessionConfig.builder()
                .withDatabase(database)
                .withBookmarks(bookmarks)
                .build()
        )) {
            return reader.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    RETURN count(c) AS n
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).single().get("n").asLong() == 1
            );
        }
    }
}
~~~

**Điểm cần nhớ:**

1. `lastBookmarks()` trả **`Set<Bookmark>`**, không phải một số version hoặc string đơn lẻ.
2. Lấy bookmarks sau khi transaction đã **được xác nhận hoàn tất** (và kết quả đã được consume khi cần).
3. Session B dùng `SessionConfig.builder().withBookmarks(bookmarks)` để đảm bảo mốc tối thiểu của phiên A.
4. Hai sessions cần truy cập **cùng Neo4j database**. Bookmark của database A không phải token chờ replication của database B.
5. Việc B đọc được bản ghi **không đồng nghĩa chỉ có đúng một node** khi schema chưa có uniqueness constraint. Điều kiện `==1` ở ví dụ là một kiểm tra domain, không phải bảo đảm do bookmark tạo ra.

### 6.1. Vì sao không lấy bookmark trước khi commit?

~~~java
// PHẢN VÍ DỤ: bookmark lấy khi chưa có transaction
// ghi được xác nhận ở session này có thể chưa đại diện
// cho thay đổi mà ứng dụng định nối nhân quả.
var oldBookmarks = writer.lastBookmarks();
writer.executeWriteWithoutResult(tx -> performWrite(tx));
// Nếu dùng oldBookmarks cho session B, có thể thiếu mốc mới.
~~~

`performWrite` là method minh họa. **Bookmark phải phản ánh transaction đã thực sự commit**; không tự dựng token bằng cách cộng số hoặc dùng `System.currentTimeMillis()`.

## 7. Nhiều Session phụ thuộc: hợp nhất các bookmarks

Giả sử hai tác vụ độc lập ghi ở A và B. Tác vụ C tạo relationship `(a)-[:KNOWS]->(b)`, vì vậy C phải nhìn thấy **cả hai thao tác ghi** đã hoàn tất.

~~~mermaid
flowchart LR
    A["Session A: commit Person A"] --> BA["Bookmark bA"]
    B["Session B: commit Person B"] --> BB["Bookmark bB"]
    BA --> C["Session C: withBookmarks({bA,bB})"]
    BB --> C
    C --> D["MATCH A, MATCH B, MERGE KNOWS"]
~~~

Một ví dụ sử dụng `Set<Bookmark>`:

~~~java
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class JoinedCausalDependencies {
    private final Driver driver;

    JoinedCausalDependencies(Driver driver) {
        this.driver = driver;
    }

    void ensureBothThenConnect(String idA, String idB) {
        Set<Bookmark> dependencies = new HashSet<>();

        try (var a = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            a.executeWriteWithoutResult(tx ->
                tx.run("MERGE (:DemoPerson {id: $id})",
                    Map.of("id", idA)).consume()
            );
            dependencies.addAll(a.lastBookmarks());
        }

        try (var b = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            b.executeWriteWithoutResult(tx ->
                tx.run("MERGE (:DemoPerson {id: $id})",
                    Map.of("id", idB)).consume()
            );
            dependencies.addAll(b.lastBookmarks());
        }

        try (var c = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .withBookmarks(dependencies)
                .build()
        )) {
            c.executeWriteWithoutResult(tx ->
                tx.run("""
                    MATCH (a:DemoPerson {id: $idA})
                    MATCH (b:DemoPerson {id: $idB})
                    MERGE (a)-[:KNOWS]->(b)
                    """, Map.of(
                    "idA", idA,
                    "idB", idB
                )).consume()
            );
        }
    }
}
~~~

Ví dụ tuần tự A rồi B để code dễ đọc; trong hệ thống thực A và B **có thể chạy song song**, sau đó một orchestrator đợi **cả hai commit thành công**, thu bookmark của từng session và hợp nhất chúng trước khi C bắt đầu.

**Không nối C chỉ vì hai tasks “đã được gửi”**. Sự phụ thuộc có ý nghĩa khi A/B đã có kết quả transaction rõ ràng. Nếu A timeout sau khi có thể commit, thiếu bookmark được xác nhận; phải đối soát theo business key/event ID hoặc lặp công việc idempotent có kiểm soát trước khi tạo quan hệ phụ thuộc.

### 7.1. Set bookmark không phải danh sách transaction log

Sử dụng set tránh giữ nhiều bản sao giống nhau; không nên diễn giải số phần tử trong set là “bao nhiêu giao dịch đã commit”. Bookmark được driver/server quản lý và đại diện mốc nhất quán; nó **không phải ID của từng domain event**, không để ứng dụng so sánh bằng phép toán thứ tự từ chuỗi token.

## 8. BookmarkManager: quản lý tự động giữa các sessions có liên quan

Khi nhiều service methods tạo các `Session` độc lập nhưng cùng thuộc một **causal workflow**, truyền thủ công `lastBookmarks()` qua mọi method có thể bất tiện. Neo4j Java Driver hỗ trợ **`BookmarkManager`** để duy trì/đưa bookmark vào những sessions/queries được gắn với manager đó.

### 8.1. Tạo BookmarkManager dùng chung trong một causal scope

~~~java
import java.util.Map;
import org.neo4j.driver.BookmarkManager;
import org.neo4j.driver.BookmarkManagerConfig;
import org.neo4j.driver.BookmarkManagers;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class CustomerCausalWorkflow {
    private final Driver driver;
    private final String database;
    private final BookmarkManager bookmarks;

    CustomerCausalWorkflow(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
        this.bookmarks = BookmarkManagers.defaultManager(
            BookmarkManagerConfig.builder().build()
        );
    }

    void ensureCustomer(String tenantId, String customerId) {
        try (var session = openSession()) {
            session.executeWriteWithoutResult(tx ->
                tx.run("""
                    MERGE (c:Customer {
                        tenantId: $tenantId,
                        customerId: $customerId
                    })
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).consume()
            );
        }
    }

    boolean containsCustomer(String tenantId, String customerId) {
        try (var session = openSession()) {
            return session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                        tenantId: $tenantId,
                        customerId: $customerId
                    })
                    RETURN count(c) AS n
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).single().get("n").asLong() > 0
            );
        }
    }

    private org.neo4j.driver.Session openSession() {
        return driver.session(
            SessionConfig.builder()
                .withDatabase(database)
                .withBookmarkManager(bookmarks)
                .build()
        );
    }
}
~~~

Code sử dụng **Java Driver 6.x** và một manager được tạo khi khởi tạo workflow. Sau khi `ensureCustomer` commit, lời gọi `containsCustomer` thông qua session khác **nhưng cùng manager** được nối nhân quả. Nếu chạy hai methods cùng lúc mà chưa có commit A, không thể kỳ vọng B tự biết nó phải chờ một transaction **chưa kết thúc**; application phải biểu đạt quan hệ **A hoàn tất → B bắt đầu**.

**Cảnh báo về phạm vi:** ví dụ giữ manager như field của object workflow. Nếu object này là singleton dùng chung cho hàng nghìn tenants và các thao tác không liên quan, bạn đã vô tình tạo một phạm vi causal chain rất rộng. Cân nhắc manager theo **request workflow/nhóm tác vụ phụ thuộc** hoặc cơ chế propagate explicit bookmarks. Không dùng một manager toàn cầu không giới hạn chỉ vì dễ inject.

### 8.2. Khi nào chọn manual bookmark hoặc BookmarkManager?

| Cách | Ưu điểm | Đánh đổi |
|---|---|---|
| Một session tuần tự | Ít thao tác, tự quản lý mốc | Không mang session object qua HTTP/process |
| `lastBookmarks()` + `withBookmarks(...)` | Phụ thuộc tường minh, rõ source/destination | Caller phải mang bookmark đúng chỗ |
| `BookmarkManager` trong một workflow | Tự chia sẻ bookmarks qua sessions gắn với manager | Scope quá rộng gây causal coupling |
| `executableQuery()` default manager | Đơn giản cho query tuần tự dùng API mức cao | Có thể tạo dependency không cần thiết giữa các query của cùng driver |
| Truyền bookmark qua service boundary | Có thể bảo đảm read-your-writes trong workflow phân tán của **cùng Neo4j DB** | Phải quản lý token và kết quả lỗi/cross-instance |

Không dùng cách nào nếu không có causal requirement rõ ràng. Mỗi lựa chọn có thể thay đổi độ trễ và tải cho cluster.

### 8.3. Viết BookmarkManager tùy biến có khó không?

Giao diện `BookmarkManager` có các phương thức `getBookmarks()` và `updateBookmarks(previous,new)`. Nếu cần tích hợp với một nơi lưu causal state, hãy cân nhắc dùng cấu hình builder mà driver hỗ trợ hoặc một lớp quản lý bên ngoài trước khi tự implement.

- Hàm manager **không được chặn lâu** vì nó nằm trên đường thực thi của driver.
- Implementation **không gọi lại Neo4j driver** trong các method manager để tránh vòng lặp/deadlock.
- Cần thread-safety và quy tắc loại bỏ bookmark cũ khi đã có mốc mới.
- Cần giới hạn phạm vi theo **database và workflow**, tránh gộp tùy tiện các token không liên quan.
- Một manager trong bộ nhớ của process A **không tự chia sẻ state với process B**.

## 9. driver.executableQuery(): có bookmark management mặc định

Neo4j Java Driver cung cấp `driver.executableQuery()` cho những câu Cypher đơn lẻ theo API mức cao. Theo tài liệu driver hiện hành, API này **mặc định quản lý bookmark** cho các lần gọi và thực thi query trong managed transaction có retry policy.

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.QueryConfig;

final class ExecutableQueryExample {
    private final Driver driver;

    ExecutableQueryExample(Driver driver) {
        this.driver = driver;
    }

    void writeThenRead(String tenantId, String customerId) {
        var queryConfig = QueryConfig.builder()
            .withDatabase("neo4j")
            .build();

        driver.executableQuery("""
            MERGE (c:Customer {
                tenantId: $tenantId,
                customerId: $customerId
            })
            """)
            .withParameters(Map.of(
                "tenantId", tenantId,
                "customerId", customerId
            ))
            .withConfig(queryConfig)
            .execute();

        var result = driver.executableQuery("""
            MATCH (c:Customer {
                tenantId: $tenantId,
                customerId: $customerId
            })
            RETURN count(c) AS n
            """)
            .withParameters(Map.of(
                "tenantId", tenantId,
                "customerId", customerId
            ))
            .withConfig(queryConfig)
            .execute();

        System.out.println(result.records().get(0)
            .get("n").asLong());
    }
}
~~~

Ví dụ dùng **cùng Driver** và **cùng database**, hai lời gọi được thực hiện **tuần tự**. `executableQuery()` sử dụng default bookmark manager để nối nhân quả. `result.records()` trả danh sách records trong `EagerResult`; vì query `count` luôn trả một dòng trên các điều kiện thông thường, ví dụ lấy dòng đầu. Với API thực, cần xử lý lỗi Cypher, auth và dữ liệu đầu vào.

### 9.1. Kết hợp executableQuery với Session

Nếu một use case dùng `executableQuery()` ghi trước, sau đó một session mới đọc, có thể chia sẻ **manager mặc định của ExecutableQuery**:

~~~java
import org.neo4j.driver.SessionConfig;

driver.executableQuery("""
    MERGE (:Marker {key: $key})
    """)
    .withParameters(Map.of("key", "demo-A"))
    .execute();

try (var session = driver.session(
    SessionConfig.builder()
        .withDatabase("neo4j")
        .withBookmarkManager(
            driver.executableQueryBookmarkManager()
        )
        .build()
)) {
    long n = session.executeRead(tx ->
        tx.run("""
            MATCH (m:Marker {key: $key})
            RETURN count(m) AS n
            """, Map.of("key", "demo-A"))
            .single().get("n").asLong()
    );
    System.out.println(n);
}
~~~

Mẫu này được Neo4j khuyến nghị khi muốn **cùng causal chain** giữa hai API. Nếu gọi executable query ở **Driver instance khác**, manager mặc định của driver A **không tự đồng bộ** sang driver B; cần explicit propagation hoặc cơ chế sharing phù hợp.

### 9.2. Tắt bookmark manager khi không có phụ thuộc

Với một query thật sự độc lập, có thể cấu hình:

~~~java
import org.neo4j.driver.QueryConfig;

driver.executableQuery("RETURN 1 AS value")
    .withConfig(QueryConfig.builder()
        .withDatabase("neo4j")
        .withBookmarkManager(null)
        .build())
    .execute();
~~~

Điều này tắt cơ chế manager trên query được cấu hình, **không tắt bảo đảm transaction của Neo4j**. Không sử dụng tùy chọn này cho request **đã hứa read-your-writes** mà thiếu cơ chế causal context khác.

## 10. Routing READ/WRITE trong cluster và vai trò của bookmark

Neo4j Java Driver có routing dựa trên scheme/configuration, session access mode và loại managed transaction. Trong cluster, `executeRead` thường yêu cầu đường đọc phù hợp với read access; `executeWrite` yêu cầu đường ghi. Bookmarks giúp truy vấn đọc được thực thi **sau trạng thái đã commit mà nó phụ thuộc**, bất kể server nào được chọn thực hiện theo routing policy.

~~~mermaid
flowchart LR
    W["Session A: executeWrite"] --> P[("Primary / leader")]
    P --> BM["Bookmark b17"]
    BM --> R["Session B: executeRead + b17"]
    R --> X[("Readable cluster member")]
    X --> A["Đợi đã đạt tối thiểu b17 rồi trả kết quả"]
~~~

### 10.1. Cấu hình read access có làm transaction “nhất quán hơn”?

Không. **Read routing** lựa chọn thành viên phù hợp để phục vụ workload, không tự định nghĩa dependency của query. `executeRead` và `executeWrite` có ý định read/write giúp driver chọn routing, còn **bookmark** truyền quan hệ nhân quả đã biết. Nếu một query chỉ đọc trên primary trong một môi trường cụ thể, bạn có thể ít gặp replication lag, nhưng **không nên dùng giả định routing như protocol đảm bảo xuyên requests**.

### 10.2. Bookmark không bảo đảm query đọc nhanh

Nếu cluster chậm apply transaction b17, read session có thể **chờ lâu hơn**. Tình huống này đặc biệt dễ gặp khi:

- Follower/replica vừa phục hồi, đang bắt kịp replication.
- Network giữa các thành viên chậm/partitioned.
- Một causal chain phải đợi nhiều transaction liên quan.
- Application bắt mọi query phụ thuộc vào một manager quá rộng.

Đo cả **request end-to-end latency** và độ trễ bắt đầu/hoàn tất transaction, không chỉ thời gian Cypher server xử lý sau khi đã đạt điều kiện. Mọi cuộc chờ phải được bảo vệ bằng deadline/timeout và policy phục hồi rõ.

## 11. Chuyển bookmark qua nhiều HTTP requests / service instances

Tình huống: gateway nhận `POST /graph/customer` do worker A xử lý; sau đó client gọi `GET /graph/customer`, nhưng request có thể vào worker B. Session ở worker B **không chia sẻ object bookmark manager trong bộ nhớ** với A.

### 11.1. Hợp đồng causal token tại boundary

Một thiết kế có thể trả **opaque causal handle** từ POST rồi nhận lại trong GET:

~~~http
POST /graph/customers
Content-Type: application/json

{"tenantId":"T-01","customerId":"C-71"}

201 Created
Graph-Causal-Token: <opaque-token-issued-by-service>
~~~

~~~http
GET /graph/customers/C-71
Graph-Causal-Token: <same-opaque-token>

200 OK
Content-Type: application/json

{"customerId":"C-71","exists":true}
~~~

**Đây là hợp đồng API do ứng dụng tự thiết kế**, không phải header chuẩn do Neo4j Java Driver tự sinh. Cách thực hiện nên ưu tiên **opaque handle** do server giữ trong một kho ngắn hạn an toàn, hoặc token có integrity/authentication phù hợp, thay vì phơi raw bookmark tùy tiện cho mọi client.

### 11.2. Chuyển Set<Bookmark> sang dạng lưu/truyền nội bộ

Với **Neo4j Java Driver 6.x**, `Bookmark.value()` và `Bookmark.from(String)` cho phép giữ/khôi phục **một bookmark** dưới dạng opaque string:

~~~java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.neo4j.driver.Bookmark;

final class BookmarkWireCodec {
    private BookmarkWireCodec() {}

    static List<String> encode(Set<Bookmark> bookmarks) {
        return bookmarks.stream()
            .map(Bookmark::value)
            .sorted()
            .toList();
    }

    static Set<Bookmark> decode(List<String> wireValues) {
        if (wireValues == null || wireValues.size() > 16) {
            throw new IllegalArgumentException(
                "Invalid bookmark list size"
            );
        }
        return wireValues.stream()
            .map(Bookmark::from)
            .collect(Collectors.toUnmodifiableSet());
    }
}
~~~

**Giới hạn `16` chỉ là ví dụ kiểm soát kích thước input của ứng dụng**, không phải giới hạn token do Neo4j công bố. Mã minh họa **không có xác thực chữ ký, database binding hoặc authorization**, nên chỉ thích hợp làm helper nội bộ **sau khi boundary đã kiểm tra input được tin cậy**; không đưa raw list thẳng từ một public HTTP header vào `decode` rồi gọi driver.

### 11.3. Quy tắc bảo mật và vận hành

1. **Định danh database:** causal context phải được gắn với database/cluster phù hợp; không lấy bookmark từ `graph-a` đem vào `graph-b`.
2. **Tenant và quyền:** user biết token không có nghĩa user được đọc bất kỳ node nào. Authorization phải áp dụng độc lập trước query.
3. **Integrity:** public token/handle phải được ký hoặc lưu phía server để chống tráo causal context; áp dụng expiry/size limit và chống replay-abuse theo threat model.
4. **Không suy nội dung:** bookmark value là **opaque**; không parse thành transaction ID hoặc so lexical lớn/nhỏ.
5. **Lifetime:** không dùng bookmark như artifact bất biến vĩnh viễn qua mọi migration, database restore, topology/schema/driver change.
6. **Observability:** log correlation ID và trạng thái “causal token present/absent”, không log đầy đủ raw token theo mặc định.
7. **Deadline:** token có thể khiến request chờ; tránh cho client gửi số lượng lớn token để tạo sức ép tài nguyên.

### 11.4. Vì sao không dùng session cookie cho Neo4j Session?

HTTP session của người dùng có thể sống nhiều giờ, trong khi `org.neo4j.driver.Session` nên có vòng đời ngắn, được đóng sau use case. Không cất session/transaction object trong cookie, Redis hoặc static map chờ request tiếp theo. Nếu cần nối nhân quả, lưu **bookmark token có phạm vi rõ** hoặc một server-side handle, rồi tạo **session mới** trong request sau.

## 12. Bookmark có thay thế business version, eventId hoặc idempotency không?

Không. Chúng giải quyết **ba câu hỏi khác nhau**:

| Cơ chế | Câu hỏi chính | Ví dụ |
|---|---|---|
| Neo4j bookmark | Transaction sau có bắt đầu khi **mốc DB trước** đã hiện diện chưa? | GET graph sau POST graph |
| Business `sourceVersion` | Event/snapshot nào **mới hơn** cho cùng aggregate? | Event Order v8 không bị v7 ghi lùi |
| `eventId` / idempotency receipt | Command/event này đã được xử lý trước đó chưa? | Consumer nhận lại `OrderPaid` |
| Unique constraint | Có thể tồn tại hai entity trùng business key không? | `Customer(tenantId,customerId)` |
| Managed Neo4j transaction | Một nhóm thao tác Neo4j có commit/rollback cùng nhau không? | Tạo node và relationship |
| Outbox | Event từ nguồn có được phát sau commit và có thể replay không? | MongoDB commit → Neo4j projector |

**Bookmark không chứa trạng thái nghiệp vụ đủ để kiểm tra “Order v8 đã được projector áp dụng”**. Một transaction Neo4j hoàn tất có thể chỉ tạo một metric hoặc một node không liên quan. Để phục vụ `minVersion=8`, query phải kiểm tra **sourceVersion trên đúng aggregate** hoặc bảng/điểm tiến triển projection có thẩm quyền.

### 12.1. Bookmark chỉ nối được Neo4j transactions liên quan

Nếu MongoDB vừa lưu `OrderPaid v8` nhưng relay outbox chưa gửi sự kiện sang Neo4j, một bookmark từ giao dịch Neo4j v7 **không buộc projector tự chạy**. Nó cũng không biết transaction MongoDB v8.

~~~mermaid
flowchart TD
    M[("MongoDB Order v8")] --> O["Outbox event v8"]
    O --> C["Projector đợi xử lý"]
    C --> N[("Neo4j OrderView v8")]
    N --> B["Neo4j bookmark của commit v8"]
    B --> R["Neo4j READ phiên mới có thể thấy commit v8"]
    M -. "Không thể thay bằng bookmark Neo4j v7" .-> R
~~~

Muốn client nhìn thấy nguồn v8 khi graph chưa theo kịp, API có thể **fallback đọc MongoDB**, trả `202 Projection Pending` theo hợp đồng, hoặc chờ `OrderView.sourceVersion >= 8` có deadline rồi trả kết quả. Bookmark chỉ hữu ích **sau khi một Neo4j transaction cụ thể đã hoàn tất**.

## 13. Một adapter Java rõ ràng: trả cả kết quả nghiệp vụ và bookmarks

Để tránh thao tác với `Session` bên ngoài infrastructure layer, có thể trả **receipt** gồm business identity và bookmarks trong một kiểu nội bộ. Application quyết định có chuyển receipt này sang request tiếp theo không.

~~~java
import java.util.Map;
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

record GraphWriteReceipt(
    String customerId,
    Set<Bookmark> bookmarks
) {}

final class GraphCommandAdapter {
    private final Driver driver;
    private final String database;

    GraphCommandAdapter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    GraphWriteReceipt ensureCustomer(
        String tenantId, String customerId
    ) {
        if (tenantId == null || tenantId.isBlank() ||
            customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                "Tenant and customer ID are required"
            );
        }

        try (var session = driver.session(
            SessionConfig.forDatabase(database)
        )) {
            String id = session.executeWrite(tx ->
                tx.run("""
                    MERGE (c:Customer {
                        tenantId: $tenantId,
                        customerId: $customerId
                    })
                    RETURN c.customerId AS id
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).single().get("id").asString()
            );

            // Chỉ lấy bookmarks sau transaction đã được xác nhận.
            return new GraphWriteReceipt(
                id, Set.copyOf(session.lastBookmarks())
            );
        }
    }
}
~~~

Phần read dùng đúng receipt:

~~~java
import java.util.Map;
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class GraphQueryAdapter {
    private final Driver driver;
    private final String database;

    GraphQueryAdapter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    boolean customerExistsAfter(
        String tenantId, String customerId,
        Set<Bookmark> requiredBookmarks
    ) {
        var config = SessionConfig.builder()
            .withDatabase(database)
            .withBookmarks(requiredBookmarks)
            .build();

        try (var session = driver.session(config)) {
            return session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                        tenantId: $tenantId,
                        customerId: $customerId
                    })
                    RETURN count(c) AS n
                    """, Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )).single().get("n").asLong() > 0
            );
        }
    }
}
~~~

**Sử dụng trong một workflow:**

~~~java
GraphWriteReceipt receipt =
    commands.ensureCustomer("T-01", "C-71");

boolean visible = queries.customerExistsAfter(
    "T-01", receipt.customerId(), receipt.bookmarks()
);
~~~

`commands` và `queries` là các đối tượng adapter được inject/khởi tạo đúng lifecycle. Mẫu này **không cố chuyển một Session object** từ command sang query. Nó chuyển **một giá trị mô tả causal dependency**. Toàn bộ ví dụ giả định cùng database và một unique constraint trên `Customer(tenantId,customerId)` khi business cần tính duy nhất.

### 13.1. Phân tách các kiểu kết quả

Ứng dụng nên biểu đạt ít nhất:

| Kết quả | Ý nghĩa |
|---|---|
| `APPLIED + receipt` | Transaction ghi đã được xác nhận và bookmark có thể dùng cho bước phụ thuộc |
| `NOT_FOUND` khi đọc | Query tại Neo4j không thấy node theo predicate |
| `CAUSAL_WAIT_TIMEOUT` | Không đạt trạng thái được yêu cầu trong deadline hoặc thao tác đọc thất bại khi đang đợi |
| `UNKNOWN_WRITE_OUTCOME` | Write timeout/network error, chưa xác định commit thành công hay không |
| `UNAUTHORIZED` | Caller không được truy cập resource/tenant |
| `INVALID_BOOKMARK_CONTEXT` | Causal token sai database/phạm vi/định dạng/tuổi hoặc không được xác thực |
| `INTEGRATION_ERROR` | Codec/Cypher/schema/driver lỗi khác |

Không biến mọi exception đọc thành “không tồn tại”, và không trả bookmark cũ như thể transaction ghi mới đã thành công.

## 14. Một bookmark không phải bằng chứng commit nếu response ghi bị mất

Một lỗi hạ tầng quan trọng là **unknown commit outcome**:

~~~mermaid
sequenceDiagram
    participant APP as Java application
    participant DB as Neo4j primary
    APP->>DB: executeWrite MERGE eventId=evt-42
    DB->>DB: Commit thành công
    DB--xAPP: Mất ACK / connection timeout
    Note over APP: Không có receipt/bookmark mới được xác nhận
    APP->>DB: Đối soát theo eventId
    DB-->>APP: Đã có hoặc chưa có record
    Note over APP: Quyết định theo nguồn và business contract
~~~

Nếu callback `executeWrite` hoặc thao tác ngoài trả exception, **không tự suy transaction chắc chắn rollback**. Có thể lệnh đã commit nhưng response bị mất. Ngược lại, cũng không thể tự dựng bookmark cho mốc chưa có bằng chứng.

### 14.1. Cách thiết kế phục hồi

1. Dùng **business key/eventId** ổn định trong lệnh ghi, có constraint tương ứng.
2. Khi timeout sau write, lưu tình trạng **UNKNOWN_OUTCOME** và tiến hành tra cứu/đối soát.
3. Nếu thấy record khớp **cùng eventId và payload contract**, có thể coi hiệu ứng đã áp dụng và tiếp tục bằng **một bước đọc mới có kết quả xác nhận**.
4. Nếu không thấy, vẫn phải xem consistency/read routing và thực trạng timeout; không kết luận quá sớm khi cluster chưa đủ sẵn sàng.
5. Chỉ retry một command đã chứng minh **idempotent** và có giới hạn/deadline.
6. Sau khi có transaction mới được xác nhận, dùng bookmark của transaction/phiên tương ứng để nối bước kế tiếp, không tái sử dụng bookmark cũ nhằm che gap.

### 14.2. Vì sao MERGE không tự đủ cho idempotency?

~~~cypher
MERGE (c:Customer {customerId: $customerId})
ON CREATE SET c.views = 0
ON MATCH SET c.views = c.views + 1
~~~

Retry sau mất phản hồi có thể làm `views` tăng lần nữa. `MERGE` chỉ đảm bảo một pattern, **không biến side effect “cộng 1” thành exactly-once**. Để đảm bảo mỗi view event được đếm một lần, cần event ID/receipt/aggregation phù hợp trong transaction Neo4j hoặc tại nguồn có thẩm quyền.

## 15. Bookmark và managed transaction retry

`Session.executeRead` và `Session.executeWrite` của Java Driver sử dụng **managed transactions**; callback có thể được gọi lại khi driver xác định lỗi transient có thể retry.

~~~java
try (var session = driver.session(
    SessionConfig.forDatabase("neo4j")
)) {
    session.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (e:AppliedEvent {eventId: $eventId})
            ON CREATE SET e.eventType = 'OrderPaid'
            """, Map.of("eventId", eventId))
            .consume();
    });
    var bookmarkAfterCommit = session.lastBookmarks();
    // Sử dụng bookmarkAfterCommit cho bước phụ thuộc.
}
~~~

Vì callback có thể được retry:

- Không gửi email, gọi payment provider, push Redis hay ghi Cassandra **bên trong callback** rồi mong chúng rollback khi transaction Neo4j retry.
- Không tự tạo eventId/UUID mới trong callback trên mỗi attempt nếu mục đích là xử lý **một event duy nhất**.
- Đừng lưu một bookmark vào biến dùng chung từ **bên trong callback trước khi commit**; lấy bookmark sau khi `executeWrite` đã trả thành công.
- Sử dụng parameterized Cypher, unique constraints, transaction boundaries và idempotent semantics.

### 15.1. Bookmark không phải transaction ID để resume

Khi một transaction thất bại và driver retry, bookmark của một transaction đã hoàn tất trước đó có thể giúp **giữ thứ tự nhân quả**, nhưng nó **không cho phép resume transaction dang dở** ở bước thứ ba. Toàn bộ managed transaction callback có thể chạy lại. Không tự dùng bookmark để quyết định skip bước nghiệp vụ mà không có receipt hoặc trạng thái domain.

### 15.2. Retry của causal read có thể kéo dài thời gian chờ

Một `executeRead` sử dụng bookmark chưa theo kịp có thể phải đợi trạng thái cần thiết, và policy retry có thể khiến tổng thời gian dài hơn một lần query nhanh bình thường. Cần:

- Deadline ở API.
- Timeout driver/transaction phù hợp.
- Error mapping khi không thể đạt causal dependency.
- Không retry vô hạn để “chờ replica”.
- Telemetry phân biệt thời gian đợi mốc nhân quả và thời gian Cypher query, nếu hệ quan sát cho phép.

## 16. Khi hai luồng làm việc độc lập chạy song song

Một hiểu lầm thường gặp là: “Nếu session A và session B thuộc cùng service, driver sẽ luôn xếp thứ tự transaction đúng cho tôi.”

**Không đúng khi hai session độc lập không chia sẻ bookmark/manager hoặc khi application chưa xác định quan hệ phụ thuộc.** Driver không thể tự biết bước C có phải chờ một transaction A đang chạy trong thread khác hay không.

### 16.1. Phụ thuộc nối tiếp

~~~text
Task A: commit node Customer -> lấy bookmark bA
Task B: nhận bA -> MATCH Customer rồi MERGE relationship
~~~

Ứng dụng phải đảm bảo **Task B bắt đầu sau khi A được xác nhận**, không chỉ cùng tồn tại trong một thread pool.

### 16.2. Phụ thuộc nhiều nhánh

~~~text
      A: commit Customer, bA
     /
Start
     \\
      B: commit Product, bB
             \
       Join A + B -> Task C nhận {bA,bB} -> MERGE relationship
~~~

Ở đây C phải đợi **hai** tiền nhiệm thành công. Nếu A đã commit còn B thất bại, không thể lấy bookmark bA thay cho bB rồi tự coi hai endpoint đã tồn tại. Cần xử lý failure/retry/compensation đúng contract.

### 16.3. Một manager cho mọi tenant có thể tạo “global barrier” giả

Giả sử tenant T-01 có job backfill graph 5 triệu nodes, tenant T-02 chỉ cần đọc một customer độc lập. Nếu cả hai nằm trong **cùng BookmarkManager**, request T-02 có thể bị ép phụ thuộc mốc của T-01. Điều này không tăng tính đúng theo nghiệp vụ T-02 nhưng có thể làm tăng latency và head-of-line blocking. Chia manager theo **causal dependency scope** và phân vùng tài nguyên đúng chỗ.

### 16.4. Bookmark không phải lock concurrency

Nếu A và B đều cập nhật cùng một node với những quy tắc business xung đột, việc A/B biết bookmark **không thay thế unique constraints, khóa, atomic property update hoặc version guard**. Bookmark chỉ định quan hệ thứ tự/độ mới của transaction có phụ thuộc; nó không tự ngăn hai writer được phép chạy đồng thời khi không có guard.

## 17. Performance: dùng khi cần để không tăng latency ngoài ý muốn

### 17.1. Đường đi latency khi có bookmark

~~~text
Tổng thời gian của GET có bookmark
  = admission/pool wait
  + route/connect
  + causal catch-up wait (nếu replica chưa đạt mốc)
  + Cypher execution + result fetch
  + decode/serialize response
~~~

Một truy vấn có `MATCH ... LIMIT 10` và index tốt vẫn có thể chậm nếu phải chờ causal state ở read replica. Không vội tạo thêm index chỉ vì thời gian end-to-end tăng sau khi bật bookmark.

### 17.2. Đánh đổi “cùng session” và “qua nhiều sessions”

Khi logic có thể thực hiện gọn trong **một transaction** hoặc **một session tuần tự**, cách đó thường đơn giản, ít phải truyền bookmark thủ công. Chỉ sử dụng cross-session bookmark khi thực sự có chia tách công việc: hai endpoints, nhiều worker hoặc kết hợp API mức cao và thấp.

### 17.3. Benchmark cần phân biệt tình huống

| Kịch bản | Cần đo |
|---|---|
| Local instance không có replication lag | Baseline latency, chức năng đúng |
| Cluster đồng bộ tốt | Chi phí thêm của bookmark trong điều kiện bình thường |
| Read replica cố ý chậm | Causal wait, timeout rate và p99 |
| Nhiều bookmarks kết hợp | Thời gian chờ phụ thuộc lớn nhất và kích thước causal context |
| Shared manager quá rộng | Head-of-line blocking giữa workflows không liên quan |
| 100 users cùng request read-your-writes | Pool utilization, throughput, error rate |
| Driver failover/leader switch | Managed retry, bookmark reachability, unknown outcome |

Không coi một thử nghiệm trên Neo4j **single-node** là đủ để chứng minh logic cross-session bookmark hoạt động trong môi trường routing/replication của cluster. Single-node giúp kiểm tra API và flow, nhưng không mô phỏng replica lag.

## 18. Phân loại lỗi khi dùng bookmark

| Hiện tượng | Nhận định đúng | Hành động |
|---|---|---|
| Session B trả dữ liệu cũ vì **không truyền bookmark** | Thiếu causal dependency trong application | Mang bookmark/manager hoặc thay read contract |
| Bookmark không đúng database | Causal context không hợp lệ | Từ chối/đối soát; không retry mù |
| Cluster chưa đạt mốc trước deadline | Causal wait failure/timeout | Báo lỗi/pending với SLO rõ, không trả stale như thể mới |
| Ghi A thất bại hoặc outcome không rõ | Không có bookmark A được xác nhận | Đối soát eventId/business key |
| Driver authentication/authorization error | Không phải replication lag | Khắc phục quyền/cấu hình, không thay bookmark |
| Session đóng trước khi consume/commit kết quả cần thiết | Có nguy cơ chưa hoàn tất công việc theo ý định | Consume result, đợi commit và lấy bookmark sau success |
| Unique constraint conflict | Writer cạnh tranh hoặc payload không hợp lệ | Phân loại business conflict, không giải bằng bookmark |
| Neo4j projector chưa nhận MongoDB event | Cross-store projection lag | Kiểm tra outbox, consumer, `sourceVersion` |
| HTTP token tampered/too large | Input không tin cậy | Reject trước khi đưa vào driver |

**Không viết:**

~~~java
try {
    return queryWithBookmarks();
} catch (RuntimeException any) {
    return java.util.List.of(); // Sai: timeout bị biến thành empty graph.
}
~~~

`queryWithBookmarks` chỉ là pseudo method minh họa lỗi thiết kế. Khi không đạt mốc cần thiết, **không được hạ mức nhất quán một cách im lặng** bằng cách chạy lại query không bookmark rồi trả 200 cho API vốn đã hứa read-your-writes.

## 19. Kiểm thử causal consistency trong Java

### 19.1. Kiểm thử hành vi API với hai sessions

~~~java
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class Neo4jBookmarkIntegrationTest {
    private Driver driver; // Inject từ fixture Neo4j test.

    @Test
    void readInAnotherSessionAfterCommittedWrite() {
        String id = "bookmark-test-" + UUID.randomUUID();
        Set<Bookmark> afterWrite;

        try (var writeSession = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            writeSession.executeWriteWithoutResult(tx ->
                tx.run("""
                    MERGE (n:BookmarkTest {id: $id})
                    """, Map.of("id", id)).consume()
            );
            afterWrite = writeSession.lastBookmarks();
        }

        assertFalse(afterWrite.isEmpty());

        try (var readSession = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .withBookmarks(afterWrite)
                .build()
        )) {
            long count = readSession.executeRead(tx ->
                tx.run("""
                    MATCH (n:BookmarkTest {id: $id})
                    RETURN count(n) AS n
                    """, Map.of("id", id))
                    .single().get("n").asLong()
            );
            assertEquals(1L, count);
        }
    }
}
~~~

**Đây là test skeleton**, chưa tạo/inject `Driver` và **không được chạy ở bước soạn nội dung**. Cần test instance/database cô lập, schema/fixture phù hợp và cleanup những nodes do test tạo. Tình huống một node và một cluster có replica vừa phục hồi **khác nhau**; test này kiểm tra **API propagation**, chưa chứng minh tránh stale reads dưới replication lag.

### 19.2. Kiểm thử đồng thời A/B rồi C

Để chứng minh C có thể đợi **hai tiền nhiệm**:

1. Tạo hai sessions độc lập A, B trong hai task; dùng barrier để cùng bắt đầu.
2. A tạo `DemoPerson idA`, B tạo `DemoPerson idB` với constraints phù hợp.
3. Sau khi cả hai transactions **hoàn tất thành công**, thu `Set<Bookmark>` từ mỗi session.
4. Hợp nhất set bookmarks rồi mở session C bằng `withBookmarks(set)`.
5. C `MATCH` cả hai endpoints và `MERGE` relationship.
6. Đọc lại count nodes/relationships; nếu một endpoint thiếu, test phải thất bại rõ, không chấp nhận “MATCH trả 0 dòng nên query thành công nhưng không tạo cạnh”.

**Quan trọng:** callback Cypher chỉ ghi `MERGE` mà không `RETURN` có thể không tạo relationship nếu hai `MATCH` đầu không tìm thấy endpoints. Để biết workflow thực sự thành công, test/read query nên **trả count hoặc relationship ID** và assert có đúng dữ liệu. Bookmark chỉ bảo đảm mốc có thể quan sát được, không đảm bảo business key truyền vào đúng hoặc node thực sự được tạo trong transaction trước.

### 19.3. Ma trận tích hợp và chaos test

| Kịch bản | Kỳ vọng |
|---|---|
| Hai writes/read trong cùng session | Thao tác sau thấy trạng thái mà nó phụ thuộc |
| Write A → read B qua `lastBookmarks/withBookmarks` | B đọc thấy hiệu ứng commit A |
| Hai writes A/B → C với union bookmarks | C nhìn thấy cả hai tiền nhiệm |
| Query đọc không có bookmark | Có thể đọc cũ trong cluster; không dùng làm contract read-your-writes |
| `executableQuery` tuần tự | Manager mặc định nối transactions |
| Mix `executableQuery` → Session cùng manager | Nối được causal chain |
| Manager gắn vào sessions không liên quan | Đo head-of-line blocking/tác động latency |
| Khác Java processes | Manager RAM không tự share; explicit propagation cần thiết |
| Bookmark sai database hoặc token bị sửa | API từ chối/fail rõ, không fallback im lặng |
| Read replica lag | Request có bookmark chờ/timeout theo deadline, không chấp nhận stale |
| Read replica failover | Driver/routing xử lý đúng theo policy và lỗi được phân loại |
| Write timeout sau commit | UNKNOWN_OUTCOME; đối soát theo event ID |
| Managed transaction retry | Không tạo side effect ngoài Neo4j lặp |
| MongoDB vừa commit nhưng Neo4j projector trễ | Bookmark Neo4j cũ không hứa thấy source v8 |
| Graph read có `sourceVersion` mới hơn yêu cầu | API không nhầm bookmark thành exact snapshot |
| Quyền tenant bị thay đổi | Authorization vẫn áp dụng dù bookmark hợp lệ |
| Test ở single-node | Kiểm tra API, không ngoại suy về replica lag |

### 19.4. Dữ liệu test không nên dùng production

Tránh tạo node test trong graph production rồi dùng `MATCH (n) DETACH DELETE n` để dọn, vì nó có thể xóa dữ liệu thật. Dùng database/container test, label/key namespace riêng, TTL/cleanup do fixture quản lý và quyền tối thiểu. Test failover/partition mạng phải chạy trên cluster môi trường thử nghiệm có kiểm soát.

## 20. Metrics và runbook khi causal read chậm

### 20.1. Metric và trace nên đo

| Metric đề xuất | Cách diễn giải |
|---|---|
| `neo4j_causal_read_latency_p95/p99` | Latency của read có yêu cầu mốc nhân quả |
| `neo4j_read_latency_without_bookmark` | Baseline các query độc lập |
| `neo4j_causal_wait_timeout_total` | Số request không đạt causal dependency đúng deadline |
| `neo4j_read_routing_failures_total` | Lỗi chọn/read endpoint hoặc kết nối |
| `neo4j_transaction_retry_total` | Tần suất retry của managed transactions |
| `neo4j_connection_pool_wait` | Thời gian chờ connection/slot ở driver |
| `neo4j_bookmark_context_reject_total` | Token sai phạm vi, không hợp lệ hoặc quá lớn |
| `neo4j_projection_lag_seconds` | Neo4j projector còn trễ nguồn bao lâu |
| `neo4j_min_version_unmet_total` | Graph chưa đạt `sourceVersion` được yêu cầu |
| `http_get_after_post_failed_total` | API không đáp ứng contract read-your-writes |

Các tên trên là **metric do ứng dụng đề xuất**, không phải khẳng định tất cả có sẵn trong Neo4j Driver. Để đo chính xác thời gian đợi bookmark, cần trace timings có kiểm soát và chỉ tách “causal wait” khi có instrumentation tương ứng.

**Không dùng raw bookmark value, customerId, eventId hoặc email làm metric labels** vì cardinality, thông tin nhạy cảm và tính không ổn định. Dùng `operation`, `databaseRole`, `causalRequired` và `result` làm nhãn có số lượng giới hạn.

### 20.2. Runbook ngắn cho “POST thành công, GET không thấy”

~~~mermaid
flowchart TD
    A["POST đã xác nhận commit?"] --> B{"Có bookmark/receipt tương ứng?"}
    B -- "Không" --> C["Phân biệt thiếu propagation hay write unknown outcome"]
    B -- "Có" --> D{"GET có dùng đúng database + bookmark?"}
    D -- "Không" --> E["Sửa causal context/routing/HTTP handoff"]
    D -- "Có" --> F{"GET chờ rồi timeout?"}
    F -- "Có" --> G["Kiểm tra replication lag/cluster health/deadline"]
    F -- "Không" --> H{"Graph query tìm đúng tenant/key?"}
    H -- "Không" --> I["Sửa query/authorization/schema"]
    H -- "Có" --> J["Nếu Neo4j là projection: kiểm tra outbox/sourceVersion"]
    C --> K["Reconcile idempotent theo eventId"]
~~~

**Thực hiện theo thứ tự:**

1. Xác nhận POST thật sự đã commit **Neo4j transaction** hay chỉ commit MongoDB nguồn.
2. Nếu Neo4j write thành công, xác nhận đã lấy `lastBookmarks()` **sau** commit và query mới dùng đúng bookmark.
3. Kiểm tra database name, routing URI, cluster health, thời gian chờ và managed retry.
4. Xác nhận `MATCH` predicate, tenantId, ID types, unique constraints và quyền dữ liệu.
5. Nếu graph là read model, so `sourceVersion` với source và consumer lag; bookmark không sửa projection chưa được tạo.
6. Đánh giá queue/pool/thread contention nếu p99 cao; không tăng timeout vô hạn.
7. Chỉ bỏ yêu cầu bookmark khi **hợp đồng API cho phép eventual consistency**, không thay đổi ngầm.

### 20.3. Không giải bằng sleep cố định

~~~java
// PHẢN VÍ DỤ.
writeGraph();
Thread.sleep(500);       // Không có bảo đảm replica đã theo kịp.
return readGraph();
~~~

Ngủ cố định chỉ làm tăng latency trung bình và vẫn có thể đọc cũ khi replication chậm hơn 500 ms. Nếu read phải phụ thuộc commit Neo4j, dùng bookmark; nếu phụ thuộc MongoDB → Neo4j projection, dùng **độ tiến triển projection/sourceVersion** hoặc thông báo pending.

## 21. Bài tập thực hành

**Bối cảnh:** một Java Commerce Platform dùng MongoDB cho đơn hàng có thẩm quyền, Redis cho cache, Cassandra cho timeline và Neo4j cho graph `Customer–PURCHASED→Product`. Neo4j chạy cluster có routing; mỗi HTTP request có thể tới một Java instance khác. Event từ MongoDB được phát qua outbox, projector có thể trễ và broker có thể gửi lại event.

### Bài A — Read-your-writes cùng Session

Viết một `Session` dùng `executeWrite` tạo `Customer(T-01,C-71)` rồi `executeRead` kiểm tra node. Giải thích tại sao không cần tự lấy `lastBookmarks` cho từng transaction trong cùng session, và vì sao session không nên chia sẻ cho hai concurrent HTTP requests.

### Bài B — Hai Session khác nhau

Ghi Customer ở session A, đóng A; tạo session B để đọc. Hãy sử dụng:

~~~java
Set<Bookmark> bookmarks = sessionA.lastBookmarks();
// ...
SessionConfig.builder().withDatabase("neo4j")
    .withBookmarks(bookmarks).build();
~~~

Giải thích **thời điểm** lấy bookmark và điều xảy ra nếu ghi thất bại trước commit.

### Bài C — Hai nhánh độc lập

Worker A ghi Customer; worker B ghi Product. Worker C phải tạo `(Customer)-[:FOLLOWS]->(Product)`.

**Yêu cầu:** vẽ DAG phụ thuộc, thu bookmarks từ A/B, hợp nhất chúng và chỉ cho C chạy sau hai commit được xác nhận. Nếu B chưa commit, union có mỗi bookmark A có đủ không?

### Bài D — BookmarkManager và phạm vi manager

Tạo một `BookmarkManager` dùng `BookmarkManagers.defaultManager(BookmarkManagerConfig.builder().build())`. Gắn vào hai sessions thuộc cùng workflow. Sau đó giả sử mọi tenant dùng chung manager đó để phục vụ GET độc lập.

**Yêu cầu:** phân tích về causal chain quá rộng, latency, memory/scope và đề xuất cách chia manager theo yêu cầu.

### Bài E — executableQuery và Session

Dùng `driver.executableQuery()` ghi node Marker, rồi tạo session mới đọc Marker. Hãy gắn:

~~~java
.withBookmarkManager(driver.executableQueryBookmarkManager())
~~~

Giải thích sự khác nhau với session mới **không manager** và vì sao driver instance mới không tự kế thừa bookmark manager RAM của instance cũ.

### Bài F — HTTP qua hai Java instances

POST /graph/customer chạy ở Java instance A; GET /graph/customer chạy ở instance B. Hãy đề xuất một **opaque causal handle** gắn database + tenant + deadline, được tạo sau Neo4j commit. B làm gì với handle?

**Yêu cầu:** không truyền session object; không coi bookmark là auth token; không cho client sửa bookmark để mở quyền đọc; phân loại token sai context.

### Bài G — Graph lag khác cross-session lag

MongoDB Order v8 đã commit, nhưng Neo4j OrderView chỉ ở v7. Một API có bookmark Neo4j sinh ra từ một transaction trước đó.

**Yêu cầu:** bookmark cũ có đảm bảo nhìn thấy Order v8 không? Thiết kế `minVersion=8` dựa trên graph projection progress/outbox, phân biệt với causal read sau khi Neo4j projector v8 **đã commit**.

### Bài H — Timeout sau ghi

Neo4j đã commit `AppliedEvent(eventId=evt-42)` nhưng response mất. Caller không nhận bookmark mới, retry cùng eventId.

**Yêu cầu:** phân biệt unknown outcome với missing node; thiết kế idempotency/reconciliation. Có được tự tạo “b42” bằng cách tăng giá trị bookmark cũ không?

### Bài I — Load test và consistency contract

So sánh 1.000 requests GET có/không bookmark trên Neo4j cluster khi một replica cố tình bị chậm. Chọn metric cần đo và chính sách nếu bookmark wait vượt deadline.

**Yêu cầu:** giải thích tại sao một test single-node không chứng minh yêu cầu read-your-writes giữa hai sessions trên các thành viên cluster.

## 22. Hướng giải và các bẫy cần tránh

| Bài | Kết quả đúng cần nêu |
|---|---|
| A | Cùng session tự truyền bookmarks theo thứ tự transactions; đóng session sau use case |
| B | Lấy bookmark sau commit đã xác nhận; session B dùng `withBookmarks` với cùng database |
| C | C cần **tập hợp đủ bookmarks từ các tiền nhiệm** và application phải join sau commit |
| D | Manager chung chỉ hợp lý cho cùng causal scope; manager toàn cầu gây chờ không cần thiết |
| E | `executableQuery` có manager mặc định; session có thể chia sẻ qua `executableQueryBookmarkManager` |
| F | Dùng causal handle được bảo vệ và ràng buộc database/tenant; auth riêng |
| G | Bookmark Neo4j không biết MongoDB v8; cần sourceVersion/projection progress |
| H | Không tự dựng bookmark; tra event ID, xác minh payload, retry idempotent có giới hạn |
| I | Đo p99/timeout, causal wait, pool và replication lag; không silently drop bookmark |

**Các bẫy chung:**

- Coi token bookmark là version số có thể cộng/trừ.
- Lấy bookmark **trước khi write commit**.
- Tự tạo session mới nhưng không truyền bookmark khi API đòi read-your-writes.
- Dùng bookmark của một Neo4j database khác.
- Dùng chung manager cho hàng nghìn workflows không phụ thuộc.
- Nghĩ bookmark tự chống duplicate nodes/events hoặc khóa hai writer đồng thời.
- Dùng Neo4j bookmark thay cho MongoDB outbox/Cassandra projection progress.
- Khi timeout, retry `CREATE` hoặc increment không idempotent mà không đối soát.
- Gọi `Thread.sleep` cố định rồi coi là bảo đảm nhất quán.

## 23. Quy trình ra quyết định khi thiết kế causal consistency

~~~mermaid
flowchart TD
    A["Request cần đọc graph"] --> B{"Có phụ thuộc một Neo4j write trước đó?"}
    B -- "Không" --> C["Dùng read policy thông thường"]
    B -- "Có" --> D{"Neo4j write đã commit xác nhận?"}
    D -- "Không / unknown" --> E["Đối soát idempotent eventId/business key"]
    D -- "Có" --> F{"Cùng một Session tuần tự?"}
    F -- "Có" --> G["Driver tự nối nhân quả"]
    F -- "Không" --> H{"Các sessions chia sẻ BookmarkManager?"}
    H -- "Có" --> I["Dùng manager thuộc đúng causal scope"]
    H -- "Không" --> J["Lấy lastBookmarks và truyền withBookmarks"]
    G --> K["executeRead với deadline"]
    I --> K
    J --> K
    K --> L{"Thành công và đúng business predicate?"}
    L -- "Có" --> M["Trả kết quả"]
    L -- "Không" --> N["Phân loại lag / timeout / wrong key / source projection"]
    E --> N
~~~

### 23.1. Mẫu thiết kế trước khi viết code

Với mỗi API, hãy viết một **consistency contract** ngắn:

~~~text
API: GET /graph/customers/{id}/purchases
Source: Neo4j purchase graph projection
Database: neo4j (explicit)
Read requirement:
  - DEFAULT: eventual consistency permitted, no supplied causal token
  - AFTER_GRAPH_WRITE: must observe acknowledged Neo4j bookmark
  - AFTER_ORDER_WRITE: requires Order sourceVersion >= minVersion,
    otherwise pending/fallback; bookmark alone insufficient
Routing: executeRead (cluster read routing)
Timeout: endpoint deadline includes causal waiting
Failure handling:
  - invalid/unauthorized token -> reject
  - causal wait exceeded -> explicit failure/pending
  - projection not yet caught up -> minVersion policy
Observability: latency, timeouts, lag, retry, token scope
~~~

Con số timeout cụ thể cần được chọn theo **SLO**, không suy từ ví dụ. Contract phải phân biệt “sau write trực tiếp vào Neo4j” với “sau write ở nguồn khác nhưng graph chưa được cập nhật”.

### 23.2. Khi nào không cần chờ bookmark?

Một dashboard xem tổng quan graph mỗi 60 giây có thể chấp nhận **eventual consistency**; truyền bookmark cuối của mọi tenant vào từng query sẽ tạo chi phí không cần thiết. Ngược lại, một workflow vừa thêm quan hệ rồi kiểm tra ngay để quyết định bước tiếp theo nên dùng causal chaining rõ ràng **hoặc gộp vào transaction Neo4j** nếu thích hợp.

**Câu hỏi quan trọng không phải “có bookmark cho tất cả API không?”, mà là “công việc này phụ thuộc transaction Neo4j nào đã được xác nhận?”**

## 24. Checklist trước production

1. **Business requirement:** API nào thực sự đòi read-your-writes, API nào cho phép eventual consistency?
2. **Causal predecessor:** đã xác định chính xác transaction Neo4j cần nhìn thấy chưa?
3. **Database scope:** writer/reader đều dùng database tường minh và đúng cluster?
4. **Transaction completion:** chỉ lấy bookmark **sau commit thành công**, kết quả query đã consume khi cần?
5. **Single-session case:** không tạo thêm quản lý bookmark thủ công nếu các transactions đã tuần tự trong một session?
6. **Cross-session:** `lastBookmarks()` được truyền đủ và `withBookmarks(...)` chỉ dùng cho sessions cần phụ thuộc?
7. **Multi-predecessor:** đã hợp nhất tất cả bookmarks cần thiết và đợi các tiền nhiệm commit thành công?
8. **BookmarkManager:** phạm vi gắn manager có phù hợp một causal workflow, không global coupling vô cớ?
9. **executableQuery:** có hiểu manager mặc định và cách chia sẻ với session?
10. **Read/write routing:** `executeRead/executeWrite` dùng đúng ý định, không xem routing như bảo đảm read-your-writes?
11. **Concurrency:** không chia sẻ `Session` giữa threads hoặc giữ transaction qua các HTTP requests?
12. **Cross-instance:** có handoff causal context giữa Java service instances khi request có thể đi sang instance khác?
13. **HTTP security:** token/handle có identity, database, tenant, integrity, TTL, size limit và quyền truy cập riêng?
14. **Opaque format:** không so sánh/cộng trừ bookmark string hoặc đoán transaction number?
15. **Version compatibility:** sử dụng API đúng Neo4j Java Driver 5.x/6.x; bản 6.x dùng `lastBookmarks()` và `Bookmark.from/value` cho từng token?
16. **No global snapshot assumption:** bookmark chỉ yêu cầu mốc tối thiểu, không ép query thấy đúng một revision cố định?
17. **Domain version:** có `sourceVersion`/eventId riêng khi xử lý event đến trễ/duplicate?
18. **Cross-store:** không dùng bookmark Neo4j để giả định MongoDB/Redis/Cassandra đã đồng bộ?
19. **Unknown outcome:** write timeout có quy trình reconciliation; không tạo token/receipt thành công giả?
20. **Managed retries:** callback `executeWrite` idempotent, không gọi external side effect không thể rollback?
21. **Deadline:** read phải chờ causal state có timeout/budget; không sleep hoặc retry vô hạn?
22. **Error mapping:** phân biệt stale read, missing node, invalid token, auth error, projection lag và causal wait timeout?
23. **Constraints:** business identity được bảo vệ bởi unique constraints, không dùng bookmark để tránh duplicate?
24. **Observability:** có latency theo causal read, manager scope, routing/pool, lag, failover và error rate?
25. **Integration tests:** đã kiểm thử hai sessions, union bookmarks, executableQuery, manager, timeout và cross-process handoff?
26. **Cluster tests:** có phép thử replica lag/failover thay vì chỉ test single-node?
27. **Security/logging:** raw bookmark, credential, tenant ID, PII không bị phơi trong logs/metrics?
28. **Rollback:** khi causal chain làm p99 xấu đi, có phương án điều chỉnh scope/contract mà không âm thầm phá cam kết nhất quán?

## 25. Ghi nhớ

**Bookmark của Neo4j là một mốc giao dịch**, giúp các thao tác **có phụ thuộc nhân quả** bắt đầu khi database đã đạt ít nhất trạng thái của transaction trước. Trong cùng một `Session`, Java Driver quản lý bookmarks tự động; giữa những sessions có phụ thuộc, dùng **`lastBookmarks()` và `withBookmarks(...)`** hoặc **`BookmarkManager`** trong phạm vi phù hợp.

**`driver.executableQuery()` có bookmark manager mặc định**, và có thể chia sẻ nó với `Session` khi cần kết hợp hai API. Nhưng bookmarks không phải transaction lock, không phải revision của một entity, không phải idempotency key, không phải thông tin phân quyền, và **không thay thế việc đồng bộ dữ liệu giữa MongoDB, Redis, Cassandra và Neo4j**.

Khi thiết kế một API Java, hãy hỏi **“tôi cần nhìn thấy commit Neo4j nào?”** rồi truyền causal context tương ứng, kiểm soát timeout và xác minh dữ liệu bằng business predicate. Nếu nguồn là MongoDB mà graph chưa theo kịp, phải giải quyết bằng **outbox, projection progress, sourceVersion và reconciliation**, không chỉ bằng một Neo4j bookmark cũ.

Đây là cách duy trì **đúng thứ tự nhân quả khi thật sự cần**, đồng thời tránh buộc những request không liên quan phải chờ nhau và làm suy giảm khả năng mở rộng của hệ thống.

### Tài liệu chính thức để đối chiếu với phiên bản triển khai

- [Neo4j Java Driver Manual — Coordinate parallel transactions (Bookmarks)](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver Manual — Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual — Run queries with executableQuery](https://neo4j.com/docs/java-manual/current/query-simple/)
- [Neo4j Java Driver Manual — Upgrade from older versions](https://neo4j.com/docs/java-manual/current/upgrade/)
- [Neo4j Java Driver API — Bookmark](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Bookmark.html)
- [Neo4j Java Driver API — Session.lastBookmarks](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Session.html)
- [Neo4j Java Driver API — SessionConfig.Builder.withBookmarks/withBookmarkManager](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/SessionConfig.Builder.html)
- [Neo4j Java Driver API — BookmarkManagers](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/BookmarkManagers.html)
- [Neo4j Java Driver API — QueryConfig.Builder](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/QueryConfig.Builder.html)
