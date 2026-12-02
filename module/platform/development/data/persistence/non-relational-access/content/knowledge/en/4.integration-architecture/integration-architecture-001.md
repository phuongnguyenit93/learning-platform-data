# Vai trò của driver gốc, SDK, Spring Data và lớp truy cập tự viết

Khi xây dựng ứng dụng Java truy cập NoSQL, cùng một thao tác **lưu khách hàng**, **đọc session**, **ghi sự kiện** hoặc **tìm quan hệ** có thể được triển khai bằng driver trực tiếp, SDK của nhà cung cấp, Spring Data hoặc một lớp truy cập dữ liệu do nhóm tự viết. Các thành phần này không hoàn toàn thay thế nhau: mỗi thành phần giải quyết một phạm vi khác nhau và thường được **xếp chồng** trong cùng đường đi của một yêu cầu.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, việc hiểu ranh giới đó giúp tích hợp MongoDB, Redis, Apache Cassandra và Neo4j mà vẫn kiểm soát truy vấn, chỉ mục, tính nhất quán, giao dịch, khả năng mở rộng và lỗi. Bài học thuộc chương **Kiến trúc tích hợp**, tập trung vào cách phân chia trách nhiệm trong mã Java và cách chọn mức trừu tượng phù hợp với từng nhu cầu.

Sau bài này, bạn có thể:

- Phân biệt driver gốc, SDK, thư viện Spring Data và lớp truy cập tự viết theo **vai trò thực tế**.
- Đặt API giao tiếp với database ở đúng ranh giới của ứng dụng Java.
- Triển khai cùng một hợp đồng nghiệp vụ qua MongoDB Java Driver hoặc Spring Data MongoDB.
- Chọn mức truy cập phù hợp với Redis, Cassandra và Neo4j mà không che giấu những đặc tính quan trọng của từng hệ.
- Xử lý vòng đời kết nối, cấu hình, retry, transaction, quan sát và kiểm thử ở đúng lớp.

## 1. Nhìn từ ứng dụng Java: các lớp có thể cùng tồn tại

~~~mermaid
flowchart TB
    U["HTTP API / Job / Message Consumer"] --> S["Application service / Use case"]
    S --> P["Cổng truy cập dữ liệu (port) do nhóm định nghĩa"]
    P --> A["Adapter truy cập dữ liệu tự viết"]
    A -->|Cách 1| T["Spring Data Repository / Template / Client"]
    A -->|Cách 2| D["Driver hoặc client gốc"]
    T --> D
    D <-->|Giao thức DB, xác thực, kết quả| E["MongoDB / Redis / Cassandra / Neo4j"]
    M["SDK quản trị / API của nhà cung cấp (nếu cần)"] -.->|"Control plane: tạo cụm, cấu hình dịch vụ..."| I["Hạ tầng / dịch vụ managed"]
    I -.-> E
~~~

Sơ đồ biểu diễn một kiến trúc thường gặp, **không phải bộ khung bắt buộc**. Ứng dụng đơn giản có thể gọi thẳng driver hoặc repository từ service. Nếu dùng Spring Data, nó thường sử dụng driver/client ở bên dưới. Lớp truy cập tự viết có thể gọi trực tiếp driver hoặc bao một repository; không cần phải triển khai lại giao thức.

Điểm dễ nhầm nhất là **SDK**: thuật ngữ này rộng hơn **driver**, và đôi khi chính tài liệu của nhà cung cấp cũng gọi gói client truy vấn là một SDK. Vì vậy phải kiểm tra **SDK đó dùng để truy vấn dữ liệu (data plane), quản trị dịch vụ (control plane), hay cả hai**, thay vì dựa vào tên gọi.

## 2. Driver gốc: kết nối, thực thi lệnh và nhận kết quả

Driver là thư viện Java giúp ứng dụng giao tiếp bằng giao thức phù hợp với hệ quản trị. Nhiệm vụ điển hình gồm:

1. Thiết lập kết nối, xác thực, TLS, timeout, pool và nhận biết topology hoặc routing tùy hệ quản trị.
2. Mã hóa yêu cầu, truyền tham số, gửi lệnh và giải mã kết quả; hỗ trợ kiểu dữ liệu riêng như BSON hoặc CQL row.
3. Thực hiện thao tác đọc/ghi, session, transaction hoặc consistency option mà engine và driver hỗ trợ.
4. Trả về lỗi từ hệ quản trị hoặc tầng kết nối; đôi khi tự động retry **một số** loại thao tác theo cấu hình và điều kiện an toàn.

| Hệ quản trị / mô hình chính | Driver hoặc client gốc phổ biến trong Java | API thường gặp |
| --- | --- | --- |
| **MongoDB / document** | MongoDB Java Driver | **MongoClient**, **MongoCollection**, **find**, **insertOne**, **updateOne** |
| **Redis / key-value** | Lettuce, Jedis | **RedisClient**, **StatefulRedisConnection** của Lettuce; **Jedis** của Jedis |
| **Apache Cassandra / wide-column** | Apache Cassandra Java Driver | **CqlSession**, **PreparedStatement**, **ResultSet** |
| **Neo4j / graph** | Neo4j Java Driver | **Driver**, **Session**, **executeRead**, **executeWrite** |

Ví dụ MongoDB Java Driver truy vấn theo khóa định danh:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

try (MongoClient client =
         MongoClients.create("mongodb://localhost:27017")) {
    MongoCollection<Document> customers = client
        .getDatabase("shop")
        .getCollection("customers");

    Document found = customers.find(eq("_id", "cus-42")).first();
    System.out.println(found == null
        ? "Không có khách hàng"
        : found.getString("name"));
}
~~~

Ví dụ tự chứa này mở và đóng client một lần để minh họa. Trong server Java chạy lâu, nên **tái sử dụng client do ứng dụng quản lý** thay vì khởi tạo client mới cho mỗi request. Driver thực hiện lệnh theo API; nó **không tự chọn giúp** collection, index, mô hình phân vùng hoặc hợp đồng nghiệp vụ đúng.

Sử dụng driver trực tiếp thường hợp lý khi cần lệnh đặc thù, điều khiển truy vấn rất sát, tích hợp với framework tối giản hoặc cần hiểu chính xác lỗi và lựa chọn consistency của database. Đổi lại, mã ứng dụng có thể phải tự đảm nhận ánh xạ đối tượng, lặp lại điều kiện truy vấn, phân loại lỗi và quản lý vòng đời client.

## 3. SDK: bộ công cụ có phạm vi tùy nhà cung cấp

**Software Development Kit (SDK)** là tên bao quát cho một hoặc nhiều gói hỗ trợ phát triển, có thể gồm client truy vấn dữ liệu, API quản trị, cấu hình xác thực, tiện ích phân trang, chuyển đổi kiểu, retry, metrics và tài liệu. Không tồn tại một quy tắc chung rằng “SDK luôn ở trên driver”.

### 3.1. Hai mục đích cần tách bạch

| Mục đích | SDK/client có thể cung cấp | Câu hỏi khi tích hợp |
| --- | --- | --- |
| **Data plane**: đọc/ghi dữ liệu nghiệp vụ | Client chuyên dụng, các lệnh theo giao thức DB hoặc API dịch vụ, bộ chuyển đổi kiểu, retry | Nó sử dụng giao thức nào? Tương thích lệnh/transaction/consistency đến mức nào? |
| **Control plane**: quản trị tài nguyên | Tạo/xóa cụm, quản lý cấp dịch vụ, tài khoản, network, backup, monitoring theo API nhà cung cấp | Có cần gọi trong runtime của service hay nên để công cụ triển khai/IaC đảm nhiệm? |

Ví dụ, service Java dùng **Neo4j Java Driver** để thực thi Cypher qua Bolt. Một API/SDK quản trị của dịch vụ Neo4j được quản lý, nếu được dùng, có thể phục vụ việc cấp phát tài nguyên; nó không phải lựa chọn thay thế tự động cho driver chạy Cypher. Tương tự, ứng dụng Redis dùng Lettuce/Jedis để gửi lệnh Redis, trong khi API quản trị một dịch vụ Redis managed có thể phục vụ các thao tác cấp phát hoặc quản lý cluster.

Không nên đưa quyền **tạo/xóa database cluster** vào cùng credential của API nghiệp vụ chỉ vì một SDK gộp các khả năng đó. Tách quyền theo nhu cầu và giữ thao tác quản trị trong quy trình vận hành hoặc deployment được kiểm soát.

### 3.2. Cách xác định một SDK đang làm gì

Khi đọc tài liệu một package, cần trả lời năm câu hỏi:

- API này thực thi **CRUD/query** trên dữ liệu nghiệp vụ hay điều khiển hạ tầng dịch vụ?
- Giao tiếp với server bằng native protocol, HTTP/REST hoặc một protocol riêng?
- Package có tự quản connection pool, retry và serialization hay ủy quyền cho driver khác?
- Có giới hạn theo phiên bản server, tính năng, cách xác thực hoặc service tier?
- Nếu thay nhà cung cấp managed, phần mã nào phải sửa: cấu hình, client truy vấn, adapter hay cả mô hình dữ liệu?

Kết luận thực hành: **driver có thể là một phần của SDK; SDK không nhất thiết là một lớp nằm giữa driver và Spring Data**. Tên gọi không quan trọng bằng chức năng và các bảo đảm thực tế.

## 4. Spring Data: ánh xạ dữ liệu và tích hợp với Spring

Spring Data là tập hợp các module có API mức cao để thao tác dữ liệu. Nó thường được sử dụng trong ứng dụng Spring Boot vì hỗ trợ:

- **Object mapping:** ánh xạ entity/record Java sang document, Redis hash, Cassandra row hoặc node/relationship theo module và cấu hình.
- **Repository:** định nghĩa thao tác lưu, tìm, xóa và một số phương thức truy vấn qua interface.
- **Template/Client API:** diễn đạt truy vấn cụ thể bằng API thuận tiện, tránh phải viết mọi thao tác ở mức driver.
- **Tích hợp framework:** injection, cấu hình, exception translation, paging và một phần hỗ trợ transaction tùy datastore.
- **Reactive API** trong các module có hỗ trợ, khi ứng dụng thực sự sử dụng reactive stack phù hợp.

| Hệ quản trị | Spring Data module | API tiêu biểu | Cần nhớ |
| --- | --- | --- | --- |
| MongoDB | Spring Data MongoDB | **MongoRepository**, **MongoTemplate**, **ReactiveMongoTemplate** | Mô hình document và aggregation vẫn theo semantics MongoDB |
| Redis | Spring Data Redis | **RedisTemplate**, **StringRedisTemplate**, Redis repositories khi phù hợp | Redis là tập lệnh/cấu trúc dữ liệu theo key; repository không áp dụng đồng nhất cho mọi trường hợp |
| Cassandra | Spring Data Cassandra | **CassandraRepository**, **CassandraTemplate** | Query cần tuân thủ partition key, clustering và giới hạn CQL |
| Neo4j | Spring Data Neo4j | **Neo4jRepository**, **Neo4jClient** | Mapping quan hệ graph, truy vấn Cypher và transaction theo Neo4j |

**Cùng interface repository không có nghĩa là có một mô hình persistence thống nhất.** Ví dụ, query theo thuộc tính không thuộc partition key trong Cassandra có chi phí và ràng buộc khác query theo một field được lập index ở MongoDB. Một method repository không thể tự tạo index, mở rộng tính năng giao dịch hoặc đổi cách phân vùng dữ liệu của engine.

### Repository hay Template?

**Repository** phù hợp với truy vấn tương đối ổn định, thao tác CRUD và mã domain cần interface rõ. **Template/Client API** thường thuận tiện hơn cho query động, aggregation, batch hoặc thao tác đặc thù. Có thể kết hợp hai cách trong một module, miễn là kiểm soát transaction, mapping và nhất quán truy vấn.

Chẳng hạn, dùng **MongoRepository** cho truy vấn khách hàng theo id và **MongoTemplate** cho aggregation tính doanh thu theo ngày là một lựa chọn hợp lý. Không cần ép mọi truy vấn chuyên sâu thành tên method repository rất dài.

## 5. Lớp truy cập tự viết: đặt ranh giới theo nghiệp vụ

Lớp truy cập tự viết (data-access layer, adapter, repository implementation) là **mã do nhóm sở hữu**, đặt giữa application service và SDK/driver/Spring Data. Nó phục vụ ba mục tiêu:

1. **Diễn đạt hợp đồng nghiệp vụ:** save profile, find active session, append event, find related accounts, thay vì lộ toàn bộ API database lên các service.
2. **Cô lập chi tiết hạ tầng:** collection/keyspace/label, query, ánh xạ kiểu, timeout và exception nằm tập trung ở adapter.
3. **Giới hạn phạm vi thay đổi:** thay cách truy cập MongoDB hoặc triển khai Redis mới chủ yếu sửa adapter, trong khi các service vẫn gọi cùng hợp đồng nếu semantics nghiệp vụ được giữ.

Lớp này **không cần có ở mọi ứng dụng**. Tạo interface cho từng lệnh GET/SET hoặc CRUD nhỏ mà không có logic và không có nhu cầu cô lập có thể làm tăng số class nhưng không tạo ích lợi. Ngược lại, khi service chứa nhiều câu truy vấn, ánh xạ document và nhánh xử lý lỗi rải rác, việc đưa chúng vào adapter có thể giúp kiểm thử và bảo trì.

~~~mermaid
flowchart LR
    UC["CustomerService"] --> PORT["CustomerProfileStore"]
    PORT --> ADAPTER["MongoCustomerProfileAdapter"]
    ADAPTER --> DRV["MongoDB Java Driver"]
    DRV --> DB[("MongoDB")]
    PORT -.-> OTHER["SpringDataCustomerProfileAdapter"]
    OTHER -.-> SPRING["MongoRepository"]
    SPRING -.-> DRV
~~~

Interface **CustomerProfileStore** là hợp đồng của ứng dụng. Các adapter là những cách thực thi có thể chọn theo cấu hình/kiến trúc; trong một thời điểm service chỉ cần một implementation phù hợp. Sơ đồ không có nghĩa là mọi request đồng thời chạy qua hai adapter.

## 6. Ví dụ Java: một hợp đồng, hai cách hiện thực với MongoDB

Giả sử nghiệp vụ cần lưu và đọc hồ sơ khách hàng theo id. Ta muốn service gọi cùng một interface, dù mã database sử dụng driver trực tiếp hay Spring Data.

### 6.1. Kiểu dữ liệu nghiệp vụ và hợp đồng

~~~java
// CustomerProfile.java
public record CustomerProfile(String id, String name) {}

// CustomerProfileStore.java
import java.util.Optional;

public interface CustomerProfileStore {
    void save(CustomerProfile customer);
    Optional<CustomerProfile> findById(String id);
}
~~~

**CustomerProfile** không có annotation MongoDB hoặc Spring Data. Nó đại diện cho dữ liệu mà service cần; adapter sẽ chuyển đổi theo cơ sở dữ liệu. Nếu sau này nhu cầu có quy tắc về kiểm tra id, dữ liệu được bảo vệ hoặc quyền truy cập, hãy đặt quy tắc ở domain/application service thích hợp và kiểm tra tại boundary.

### 6.2. Adapter dùng MongoDB Java Driver trực tiếp

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.ReplaceOptions;
import org.bson.Document;

import java.util.Optional;
import static com.mongodb.client.model.Filters.eq;

public final class MongoCustomerProfileAdapter
        implements CustomerProfileStore {

    private final MongoCollection<Document> customers;

    public MongoCustomerProfileAdapter(
            MongoCollection<Document> customers) {
        this.customers = customers;
    }

    @Override
    public void save(CustomerProfile customer) {
        Document doc = new Document("_id", customer.id())
            .append("name", customer.name());

        customers.replaceOne(
            eq("_id", customer.id()),
            doc,
            new ReplaceOptions().upsert(true)
        );
    }

    @Override
    public Optional<CustomerProfile> findById(String id) {
        Document doc = customers.find(eq("_id", id)).first();
        if (doc == null) {
            return Optional.empty();
        }
        return Optional.of(new CustomerProfile(
            doc.getString("_id"), doc.getString("name")
        ));
    }
}
~~~

Adapter quyết định document lưu ở collection **customers**, dùng **_id** làm khóa, ánh xạ field **name**, thực hiện **upsert** khi lưu và chuyển kết quả sang domain record. Driver xử lý kết nối, lệnh MongoDB và BSON. Engine thực thi tìm kiếm/ghi dữ liệu và duy trì index trên **_id**.

Hợp đồng **save** ở ví dụ này dùng ngữ nghĩa *thay thế document cùng id*. Nếu cần cập nhật một vài field và giữ field khác, phải thiết kế câu **update** phù hợp; không mặc nhiên coi mọi cách lưu của các backend là tương đương.

### 6.3. Adapter dùng Spring Data MongoDB

Ở môi trường Spring đã cấu hình MongoDB, định nghĩa kiểu lưu trữ riêng và repository:

~~~java
// CustomerDocument.java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public record CustomerDocument(
    @Id String id,
    String name
) {}
~~~

~~~java
// CustomerMongoRepository.java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerMongoRepository
        extends MongoRepository<CustomerDocument, String> {}
~~~

~~~java
// SpringDataCustomerProfileAdapter.java
import java.util.Optional;

public final class SpringDataCustomerProfileAdapter
        implements CustomerProfileStore {

    private final CustomerMongoRepository repository;

    public SpringDataCustomerProfileAdapter(
            CustomerMongoRepository repository) {
        this.repository = repository;
    }

    @Override
    public void save(CustomerProfile customer) {
        repository.save(
            new CustomerDocument(customer.id(), customer.name())
        );
    }

    @Override
    public Optional<CustomerProfile> findById(String id) {
        return repository.findById(id)
            .map(doc -> new CustomerProfile(doc.id(), doc.name()));
    }
}
~~~

Spring Data xử lý ánh xạ kiểu **CustomerDocument** sang document, triển khai repository và gọi driver ở bên dưới. Service nghiệp vụ vẫn chỉ biết **CustomerProfileStore**:

~~~java
public final class CustomerService {
    private final CustomerProfileStore store;

    public CustomerService(CustomerProfileStore store) {
        this.store = store;
    }

    public CustomerProfile rename(String id, String newName) {
        CustomerProfile current = store.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Customer không tồn tại"));

        CustomerProfile renamed =
            new CustomerProfile(current.id(), newName);
        store.save(renamed);
        return renamed;
    }
}
~~~

Ví dụ này thể hiện **cách chia trách nhiệm**, chưa phải triển khai an toàn cho cập nhật đồng thời. Hai request có thể cùng đọc một hồ sơ rồi ghi đè nhau. Nếu nghiệp vụ cần chống lost update, thiết kế optimistic locking/version hoặc thao tác cập nhật nguyên tử thích hợp; không suy rằng việc dùng repository tự động giải quyết cạnh tranh ghi. Trong ứng dụng Spring, cần cấu hình injection để chỉ có một adapter thích hợp được chọn cho hợp đồng.

### 6.4. So sánh hai adapter

| Tiêu chí | Driver adapter | Spring Data adapter |
| --- | --- | --- |
| Kiểm soát thao tác MongoDB | Lộ rõ filter, lệnh và tùy chọn MongoDB | Trừu tượng cao hơn; dùng template hoặc custom query khi cần |
| Ánh xạ BSON ↔ Java | Tự ánh xạ hoặc cấu hình codec | Spring Data mapping và converter |
| Lượng mã truy vấn đơn giản | Thường nhiều hơn | Thường ngắn hơn qua repository |
| Đặc tính MongoDB | Dùng trực tiếp API driver | Vẫn phụ thuộc khả năng engine và phiên bản module/driver |
| Phụ thuộc framework | Không bắt buộc Spring | Phụ thuộc Spring Data và cách cấu hình Spring |
| Hợp đồng mà service nhìn thấy | **CustomerProfileStore** | **CustomerProfileStore** |

Sự tương thích ở cấp hợp đồng Java cần được chứng minh bằng **test hành vi**, bao gồm ghi trùng id, dữ liệu thiếu field, bản ghi không tìm thấy, concurrency, exception và ràng buộc nghiệp vụ. Không nên chỉ dựa vào việc cả hai adapter biên dịch thành công.

## 7. Đặt lớp truy cập phù hợp cho từng mô hình NoSQL

Không có một adapter “NoSqlRepository” tổng quát đủ tốt cho mọi trường hợp. Cần giữ lại những ý nghĩa của mô hình dữ liệu.

### 7.1. Redis: các lệnh theo key và TTL

Với session, hợp đồng nghiệp vụ có thể là:

~~~java
import java.time.Duration;
import java.util.Optional;

public interface SessionStore {
    void put(String token, String userId, Duration ttl);
    Optional<String> findActiveUser(String token);
    void revoke(String token);
}
~~~

Adapter dùng **Lettuce/Jedis** có thể gọi **SET** kèm TTL, **GET** và **DEL** trực tiếp. Adapter dùng **StringRedisTemplate** của Spring Data Redis có thể gọi:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSessionStore implements SessionStore {
    private final StringRedisTemplate redis;

    public RedisSessionStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public void put(String token, String userId, Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL phải dương");
        }
        redis.opsForValue().set("session:" + token, userId, ttl);
    }

    @Override
    public java.util.Optional<String> findActiveUser(String token) {
        return java.util.Optional.ofNullable(
            redis.opsForValue().get("session:" + token)
        );
    }

    @Override
    public void revoke(String token) {
        redis.delete("session:" + token);
    }
}
~~~

Redis thực thi hết hạn key theo chính sách TTL. Chuyển sang thư viện truy cập khác không thay đổi yêu cầu rằng session phải hết hạn đúng quy tắc nghiệp vụ. Nếu đổi hẳn backend sang MongoDB, TTL index có thể dọn document bất đồng bộ; adapter mới cần kiểm tra thời điểm hết hạn khi đọc để giữ ngữ nghĩa “không dùng được sau khi hết hạn”.

### 7.2. Cassandra: hợp đồng nên phản ánh access pattern và partition

Thay vì định nghĩa API tùy ý “lọc mọi field”, nên xác định rõ đường truy cập như **findByDeviceAndTimeRange(deviceId, from, to)**, sau đó thiết kế bảng có partition key và clustering columns hỗ trợ truy vấn ấy.

Driver gốc có thể sử dụng **CqlSession** và **PreparedStatement**:

~~~java
// Giả sử bảng events_by_device có PRIMARY KEY
// ((device_id), occurred_at, event_id).
PreparedStatement query = session.prepare(
    "SELECT event_id, payload FROM events_by_device "
        + "WHERE device_id = ? "
        + "AND occurred_at >= ? AND occurred_at < ?"
);

ResultSet rows = session.execute(
    query.bind(deviceId, fromInstant, toInstant)
);
~~~

Trong ví dụ, **session** là Apache Cassandra Java Driver **CqlSession** đã được tạo dùng chung, **fromInstant/toInstant** là thời điểm phù hợp với kiểu cột timestamp và **query** nên được chuẩn bị, tái sử dụng theo vòng đời ứng dụng. Đặt **PreparedStatement** trong adapter giúp tập trung lệnh CQL; Spring Data Cassandra có thể giúp ánh xạ row và repository, nhưng **không loại bỏ giới hạn của partition key** hoặc vấn đề hot partition.

### 7.3. Neo4j: truy vấn quan hệ nên có tên nghiệp vụ rõ

Hợp đồng như **findDirectContacts(personId)** hoặc **findDependencies(serviceId, maxDepth)** thể hiện rõ loại traversal cần thực hiện. Driver gốc gửi Cypher, Spring Data Neo4j hỗ trợ mapping và repository, còn adapter giữ ranh giới nghiệp vụ:

~~~java
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class Neo4jContactQuery {
    private final Driver driver;

    public Neo4jContactQuery(Driver driver) {
        this.driver = driver;
    }

    public List<String> findDirectContacts(String personId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (p:Person)-[:KNOWS]->(c:Person) "
                        + "WHERE p.id = $id RETURN c.id AS id",
                    Values.parameters("id", personId)
                ).list(row -> row.get("id").asString())
            );
        }
    }
}
~~~

**Neo4j engine** giải nghĩa Cypher, lập kế hoạch và duyệt graph; **Neo4j Java Driver** vận chuyển lệnh và nhận kết quả; **Neo4jContactQuery** định nghĩa câu hỏi nghiệp vụ. Nên cân nhắc index hoặc ràng buộc cho điểm bắt đầu duyệt **Person.id**, độ sâu traversal và cardinality để tránh truy vấn quá lớn.

## 8. Các quyết định xuyên lớp: kết nối, nhất quán, giao dịch và lỗi

Một kiến trúc tích hợp tốt không đẩy toàn bộ trách nhiệm xuống driver hoặc framework.

| Vấn đề | Engine cung cấp gì? | Driver/SDK/Spring Data xử lý gì? | Lớp truy cập tự viết và service phải quyết định gì? |
| --- | --- | --- | --- |
| **Kết nối** | Endpoint, xác thực và topology | Pool, TLS, routing, timeout, encode/decode | Tạo client đúng vòng đời, không làm rò secret, giới hạn phụ thuộc mạng |
| **Chỉ mục / partition** | Cơ chế index hoặc partition và cách tối ưu truy vấn | API tạo index, gửi query/lệnh phù hợp | Chọn access pattern, key/field và đo query plan/tải |
| **Consistency** | Bảo đảm theo engine và cấu hình | Expose read/write concern, consistency level và session option nếu có | Chọn mức phù hợp với nghiệp vụ, kiểm tra kết quả khi failover |
| **Transaction** | Atomicity và phạm vi transaction thực sự hỗ trợ | Bắt đầu, commit/rollback, propagation tùy thư viện | Chọn ranh giới giao dịch, không giả định ACID đa hệ |
| **Retry / timeout** | Phản hồi lỗi và trạng thái ghi thực tế | Exception, timeout, tự retry một phần thao tác | Xác định idempotency, ngân sách retry và hành vi khi trạng thái kết quả chưa rõ |
| **Quan sát** | Server metrics, slow query và replication health | Connection metrics, tracing hook, exception | Log/tracing theo operation nghiệp vụ, SLO, alert và tương quan request |

### 8.1. Vòng đời client và thread model

- Duy trì **MongoClient**, **CqlSession**, **RedisClient/connection** hoặc **Neo4j Driver** theo vòng đời phù hợp; tránh tạo kết nối mới cho mọi request. Khả năng chia sẻ **connection/session** phụ thuộc từng API, không mặc định mọi kiểu session đều thread-safe.
- Đóng client/driver khi ứng dụng dừng; đóng hoặc trả lại session/connection tại scope thích hợp. Không để connection bị giữ trong luồng vô hạn.
- Chọn API **synchronous**, **asynchronous** hoặc **reactive** theo kiến trúc xử lý tải; không gắn lời hứa “reactive tự động nhanh hơn” khi chưa đo CPU, thread, pool, backpressure và độ trễ.
- Cấu hình timeout để tránh request chờ vô hạn; pool quá nhỏ có thể gây nghẽn, pool quá lớn có thể gây quá tải database.

### 8.2. Retry phải hiểu ngữ nghĩa ghi

Xét thao tác “tạo đơn hàng”. Driver gặp timeout sau khi gửi lệnh; server có thể **đã ghi thành công** nhưng phản hồi không về tới Java. Nếu adapter thử lại bằng lệnh tạo mới với id khác, hệ thống có thể tạo hai đơn.

Trước khi retry, hãy phân loại thao tác:

| Loại thao tác | Mức an toàn khi retry |
| --- | --- |
| Đọc thuần, không tác dụng phụ | Thường có thể retry có giới hạn, cân nhắc consistency và tải |
| Ghi idempotent theo khóa cố định | Có thể retry theo chính sách đã kiểm thử nếu bảo đảm uniqueness/semantics |
| Tăng bộ đếm, chuyển tiền, thêm event không có deduplication | Có nguy cơ lặp tác dụng; cần operation id, unique constraint, deduplication hoặc cơ chế đảm bảo nghiệp vụ |
| Transaction đa thao tác | Phải theo quy tắc retry của engine/driver và xem xét kết quả commit chưa rõ |

**Spring Data không tự biến thao tác không idempotent thành an toàn khi retry**. Lớp truy cập tự viết có thể nhận **operationId** và chuyển thành điều kiện ghi phù hợp; engine và thiết kế dữ liệu phải hỗ trợ phát hiện trùng lặp.

### 8.3. Ranh giới transaction không mở rộng tùy ý qua nhiều database

Trong MongoDB, giao dịch nhiều document có thể được hỗ trợ trong điều kiện triển khai phù hợp. Neo4j cung cấp transaction cho graph. Cassandra có các mức nhất quán và conditional write/LWT với semantics riêng; Redis có tính nguyên tử ở mức thao tác và MULTI/EXEC, không tương đương mọi hành vi transaction SQL.

Một annotation **@Transactional** của Spring chỉ có tác dụng theo **transaction manager và resource được cấu hình**. Nó không mặc định tạo giao dịch nguyên tử trên MongoDB, Redis, Cassandra và Neo4j cùng lúc.

Ví dụ service vừa lưu đơn hàng ở MongoDB vừa ghi key cache ở Redis: nếu MongoDB thành công nhưng Redis lỗi, không có một commit chung mặc định để rollback cả hai. Nên xác định **nguồn dữ liệu chính**, xem cache như dữ liệu có thể tái tạo khi phù hợp, thiết kế invalidation/retry hoặc đồng bộ bất đồng bộ với cơ chế đối soát. Với nghiệp vụ đa hệ cần bảo đảm chặt hơn, cân nhắc outbox/event workflow hoặc mô hình bù trừ có thiết kế riêng.

### 8.4. Chuyển đổi exception mà không che khuất nguyên nhân

Thư viện mức cao có thể chuyển exception driver sang hệ exception thống nhất của framework. Adapter lại có thể cung cấp lỗi nghiệp vụ như **CustomerNotFound**, **OptimisticConflict** hoặc **StoreTemporarilyUnavailable**. Việc chuyển đổi cần bảo toàn ý nghĩa:

- Không tìm thấy dữ liệu là kết quả hợp lệ của nhiều thao tác đọc, thường biểu diễn bằng **Optional.empty()**, không phải lỗi hệ thống.
- Trùng khóa/vi phạm ràng buộc có thể được chuyển thành lỗi xung đột nghiệp vụ nếu phù hợp.
- Timeout hoặc mất kết nối có thể là lỗi tạm thời, nhưng riêng với ghi cần giữ thông tin “kết quả chưa chắc chắn”.
- Lỗi query/schema/programming phải được phát hiện, sửa nguyên nhân; không nên retry vô hạn.
- Không lộ password, token hoặc dữ liệu nhạy cảm qua exception và log.

Đặt mapping lỗi nhất quán tại adapter giúp service không phải biết tên exception cụ thể của MongoDB/Redis/Cassandra/Neo4j, trong khi log/tracing kỹ thuật vẫn giữ được thông tin cần điều tra.

## 9. Chọn mức trừu tượng: căn cứ yêu cầu, không theo thói quen

| Bối cảnh | Cách bắt đầu phù hợp | Vì sao |
| --- | --- | --- |
| Tool Java nhỏ, ít query, không dùng Spring | **Driver/client trực tiếp** | Dễ hiểu thao tác thực tế, ít phụ thuộc framework |
| Ứng dụng Spring chủ yếu CRUD document/entity | **Spring Data Repository** | Giảm mã ánh xạ và thao tác thông thường |
| Cần aggregation/Cypher/CQL/Redis command đặc thù | **Template hoặc driver** bên trong adapter | Kiểm soát truy vấn và tùy chọn engine |
| Nhiều service dùng chung logic truy cập, nguy cơ mã persistence rải rác | **Port + adapter tự viết** | Tập trung hợp đồng nghiệp vụ, lỗi, mapping và kiểm thử |
| Cần quản trị cluster/tier của nhà cung cấp | **SDK/API quản trị**, ưu tiên ở lớp deployment/operations | Tách quyền cấp phát hạ tầng khỏi quyền đọc/ghi nghiệp vụ |
| Định chuyển giữa hai engine NoSQL khác mô hình | **Đánh giá lại data model và truy vấn trước**, sau đó thiết kế adapter | Mỗi engine có semantics, transaction và khả năng mở rộng riêng |

Thực tế có thể kết hợp: **port nghiệp vụ → adapter tự viết → Spring Data Template → driver → engine**. Một số adapter khác có thể gọi thẳng driver. Mục tiêu không phải đạt nhiều lớp nhất, mà giữ các quyết định **ở nơi có đủ ngữ cảnh**.

### Một phép thử để quyết định có cần port riêng

Hãy hỏi: nếu thay phương thức kết nối, schema hay backend, bao nhiêu service phải sửa? Nếu chỉ một service nhỏ chứa một truy vấn và không có yêu cầu cô lập, thêm interface có thể chưa cần thiết. Nếu cùng một quyết định truy cập đang nằm rải rác ở nhiều service, hoặc domain cần một hợp đồng ổn định như **findActiveSession**, **appendDeviceEvent**, **listDirectContacts**, port/adapter thường mang lại lợi ích thực tế.

## 10. Cấu hình, bảo mật và quan sát trong ứng dụng Java

### 10.1. Cấu hình nên nằm bên ngoài mã

Driver cần thông tin endpoint, credential, chứng chỉ, tùy chọn timeout, local datacenter hoặc routing tùy hệ. Nên lấy từ configuration/secret manager và cấp vào client khi khởi tạo:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

String uri = System.getenv("MONGODB_URI");
if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("Thiếu MONGODB_URI");
}

MongoClient mongoClient = MongoClients.create(uri);
// Đăng ký mongoClient như một dependency dùng chung;
// đóng khi ứng dụng kết thúc.
~~~

Mẫu khởi tạo minh họa này chưa bao gồm đóng client vì vòng đời được giao cho container hoặc bootstrap của ứng dụng; khi dùng try-with-resources trong chương trình ngắn, client được đóng ở cuối scope. Tránh in URI chứa password ra log. Cấu hình timeout, TLS, identity, truststore và mức consistency phải được kiểm tra theo hệ quản trị, phiên bản và môi trường triển khai.

### 10.2. Ghi nhận đúng tín hiệu vận hành

Cho mỗi thao tác truy cập, nên đo **thời gian truy vấn**, số lỗi theo loại, số retry, độ trễ chờ pool, request đang chờ và thành công/thất bại theo use case. Nơi phù hợp, thêm correlation id cho log/tracing để nối từ HTTP request hoặc message sang truy vấn database, nhưng phải tránh ghi dữ liệu cá nhân và secret.

Metric chỉ từ Java là chưa đủ: kết hợp với chỉ số engine như slow query, trạng thái replication, sử dụng bộ nhớ Redis, compaction/partition pressure Cassandra và kế hoạch traversal/index Neo4j. Một truy vấn nhanh ở dữ liệu nhỏ vẫn có thể gây lỗi khi partition hoặc graph lớn lên.

## 11. Kiểm thử mỗi ranh giới đúng mục tiêu

| Phạm vi | Điều cần chứng minh | Cách kiểm tra phù hợp |
| --- | --- | --- |
| **Service/use case** | Quy tắc nghiệp vụ, nhánh không tìm thấy, quyền gọi và phản ứng với lỗi | Unit test với fake/mock **CustomerProfileStore** |
| **Adapter + thư viện** | Mapping, filter, transaction, TTL, exception và câu truy vấn được dùng | Integration test với engine hoặc dịch vụ thử nghiệm có semantics tương ứng |
| **Engine + schema** | Index, partition, consistency, query plan, độ trễ, concurrency | Test với tập dữ liệu đại diện và kịch bản cạnh tranh |
| **Vận hành** | Failover, timeout, mất mạng, reconnect, backup/restore | Diễn tập lỗi trong môi trường kiểm thử |
| **Thay triển khai** | Hai adapter thực hiện cùng hợp đồng nghiệp vụ quan trọng | Bộ contract test chạy lại cho từng implementation phù hợp |

Một unit test với mock repository chỉ chứng minh service gọi đúng API đã giả lập; nó không phát hiện một câu CQL sai partition key hoặc Redis key thiếu TTL. Ngược lại, integration test gọi thật database không thay thế việc xác minh logic nghiệp vụ ở service.

### Gợi ý các trường hợp cần đưa vào contract test

1. Lưu hồ sơ có id mới, đọc lại đúng dữ liệu.
2. Lưu lại cùng id theo quy tắc cập nhật đã định nghĩa; không tạo bản ghi ngoài ý muốn.
3. Đọc id không tồn tại trả về kết quả rõ ràng.
4. Một field vắng mặt hoặc null được ánh xạ theo quy ước thống nhất.
5. Cạnh tranh cập nhật được xử lý theo quy tắc version/atomic update nếu nghiệp vụ yêu cầu.
6. Timeout ở thời điểm ghi không dẫn đến retry gây trùng dữ liệu.
7. Sau failover, connection được khôi phục và retry tuân thủ giới hạn thời gian.

Không phải mọi contract có thể dùng chung cho mọi backend: với Redis session, cần kiểm tra TTL và thu hồi; với Cassandra, phân bố partition và thứ tự sự kiện; với Neo4j, hướng relationship và kết quả traversal. Các test này nên tập trung vào **ngữ nghĩa mà service dựa vào**, không chỉ mô phỏng cách adapter được lập trình.

## 12. Tình huống thiết kế: hệ thống theo dõi hoạt động người dùng

Giả sử một hệ thống Java phục vụ ba nhu cầu:

- **Profile:** tra cứu hồ sơ khách hàng và tìm theo thuộc tính được index, lưu MongoDB.
- **Session:** truy cập bằng token, hết hạn theo TTL và thu hồi nhanh, lưu Redis.
- **Sự kiện:** đọc lịch sử hoạt động theo người dùng và thời gian ở quy mô lớn, cân nhắc Cassandra nếu access pattern phù hợp.
- **Quan hệ:** truy vấn người dùng có liên hệ với tài khoản nào theo các cạnh, cân nhắc Neo4j.

Trong application service, thay vì trộn BSON, Redis key, CQL và Cypher vào một method, có thể sử dụng các hợp đồng riêng:

~~~java
public interface CustomerProfileStore {
    java.util.Optional<CustomerProfile> findById(String customerId);
    void save(CustomerProfile profile);
}

public interface SessionStore {
    java.util.Optional<String> findActiveUser(String token);
    void revoke(String token);
}

public interface ActivityHistory {
    void append(String userId, String eventId, java.time.Instant at);
}

public interface RelationshipQueries {
    java.util.List<String> findDirectContacts(String userId);
}
~~~

Các interface là ví dụ mô tả yêu cầu, không phải quy định phải dùng bốn database. Quyết định dùng nhiều kho dữ liệu chỉ hợp lý khi lợi ích từ access pattern lớn hơn chi phí vận hành, đồng bộ dữ liệu, bảo mật, quan sát và xử lý lỗi.

Một workflow “đăng ký người dùng” không tự động có transaction xuyên cả bốn hệ. Nên xác định dữ liệu chính ở đâu, các projection/cache nào có thể tái tạo, đường đồng bộ sự kiện và hành vi khi một phụ thuộc tạm thời không hoạt động.

## 13. Những nhầm lẫn cần tránh

**“Driver, SDK, Spring Data và repository tự viết là bốn phương án loại trừ nhau.”** Sai. Chúng có thể nằm cùng một đường truy cập; SDK có phạm vi khác nhau tùy nhà cung cấp.

**“Spring Data Repository dùng được thì không cần hiểu lệnh database.”** Sai. Partition, index, TTL, consistency, transaction và query plan của engine vẫn quyết định hiệu năng và đúng đắn.

**“Tự viết repository nghĩa là tự viết driver.”** Sai. Adapter tự viết thường dùng driver hoặc Spring Data, không cần tự triển khai protocol hay connection pool.

**“Dùng interface là tự do thay database.”** Chưa đủ. Interface giúp cô lập API Java; chuyển MongoDB sang Cassandra hoặc Redis sang MongoDB có thể đòi hỏi thiết kế lại mô hình dữ liệu, truy vấn và semantics.

**“Thêm @Transactional bảo đảm nguyên tử giữa nhiều hệ NoSQL.”** Sai. Bảo đảm phụ thuộc transaction manager, tài nguyên và engine cụ thể; không có commit chung mặc định.

**“Bật retry trong SDK sẽ giải quyết mọi timeout.”** Sai. Với write không idempotent, retry khi kết quả chưa chắc chắn có thể nhân đôi tác dụng nghiệp vụ.

## 14. Câu hỏi thực hành

**Câu 1.** Một ứng dụng Spring Boot dùng **MongoRepository** để lưu customer. Xác định vai trò của repository, driver và MongoDB engine; nên đặt quy tắc “customer bị khóa thì không được đổi tên” ở đâu?

**Câu 2.** Một nền tảng cloud cung cấp SDK tạo cụm Redis và hỗ trợ quản lý backup. Ứng dụng Java đã dùng Lettuce để thao tác session. SDK đó có nhất thiết thay thế Lettuce trong đường đọc/ghi session không?

**Câu 3.** Một service dùng **CassandraRepository** nhưng query theo field không nằm trong partition key, trả kết quả chậm. Đổi sang **CqlSession** trực tiếp có bảo đảm sửa được lỗi không?

**Câu 4.** Hai request đồng thời đọc customer cũ, mỗi request sửa một thuộc tính rồi **replaceOne** toàn bộ document. Vấn đề gì xảy ra và nên sửa ở lớp nào?

**Câu 5.** Service lưu một đơn hàng vào MongoDB, sau đó cập nhật key cache ở Redis. Redis lỗi sau khi MongoDB đã ghi thành công. **@Transactional** trên service có bảo đảm cả hai cùng rollback không?

**Câu 6.** Một nhóm muốn thay Neo4j Java Driver bằng Spring Data Neo4j để giảm mã mapping. Điều gì vẫn phải kiểm tra trong phần Cypher, relationship và transaction?

### Gợi ý trả lời

1. **MongoRepository** là API Spring Data; driver gửi thao tác tới MongoDB; engine thực thi và lưu dữ liệu. Quy tắc khóa customer là quy tắc nghiệp vụ, nên ở domain/application service và được cưỡng chế bằng thiết kế cập nhật phù hợp nếu cần bảo đảm khi cạnh tranh ghi.
2. Không. SDK quản trị và client dữ liệu phục vụ mục đích khác nhau; Lettuce có thể tiếp tục giao tiếp với Redis. Cần xem phạm vi API và quyền của từng thành phần.
3. Không. Phải kiểm tra lại data model, partition/clustering key và access pattern. Driver hay repository chỉ là cách Java gửi lệnh.
4. Có thể xảy ra **lost update**. Thiết kế atomic update hoặc optimistic locking/version theo semantics engine; adapter cần dùng lệnh phù hợp, service quy định chính sách xung đột.
5. Không có giao dịch nguyên tử mặc định xuyên MongoDB và Redis. Cần xác định dữ liệu chính, retry/invalidation an toàn, cơ chế đồng bộ và xử lý trạng thái lệch.
6. Vẫn cần kiểm tra query semantics, hướng relationship, cardinality, index, transaction boundary, tính đồng thời và xử lý lỗi; thay framework không thay cơ chế graph của Neo4j.

## Kết luận

**Driver gốc** phụ trách giao tiếp với engine; **SDK** là bộ công cụ có phạm vi cần xác nhận; **Spring Data** nâng mức thao tác với dữ liệu trong hệ sinh thái Spring; **lớp truy cập tự viết** định nghĩa ranh giới theo nghiệp vụ và cô lập chi tiết hạ tầng. Khi tích hợp NoSQL trong Java, hãy chọn mức trừu tượng vừa đủ, đặt câu truy vấn và mapping đúng nơi, duy trì client đúng vòng đời, và kiểm chứng consistency, transaction, retry cùng lỗi trên chính hệ quản trị được sử dụng.
