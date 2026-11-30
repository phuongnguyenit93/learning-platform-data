# Khám phá máy chủ, chọn nút và thay đổi topology

## 1. Vì sao cấu hình một địa chỉ kết nối chưa đủ?

Khi một ứng dụng Java mới chạy ở máy phát triển, chuỗi kết nối như `localhost:27017` hoặc `localhost:6379` thường khiến ta nghĩ rằng driver chỉ cần biết một địa chỉ rồi gửi mọi thao tác tới địa chỉ đó. Trong hệ thống thật, một kho dữ liệu có thể gồm nhiều nút, nhiều vai trò, nhiều vùng sẵn sàng (availability zone) hoặc nhiều trung tâm dữ liệu (data center). Một nút có thể ngừng hoạt động, được thăng lên vai trò ghi, chuyển thành replica, hoặc thay đổi phần dữ liệu mà nó sở hữu.

Đối với module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph) qua các driver có cách hiểu topology khác nhau. Nếu bỏ qua khâu khám phá máy chủ (*discovery*) và chọn nút (*server/node selection*), ta có thể gặp các lỗi rất khó giải thích:

- Thao tác đọc vẫn thành công nhưng trả dữ liệu chậm cập nhật hơn cam kết.
- Thao tác ghi báo “không có nút phù hợp” dù một vài máy chủ vẫn còn chạy.
- Kết nối hoạt động lúc khởi động, nhưng hỏng sau khi primary chuyển vai trò hoặc partition được tái phân bố.
- Một proxy hay driver nhận được địa chỉ nội bộ của nút mà máy ứng dụng không thể truy cập.
- Cơ chế retry vô tình gửi lại thao tác đã được commit, tạo hiệu ứng nghiệp vụ trùng.

**Khám phá** trả lời “hiện có những nút nào và chúng đóng vai trò gì?”. **Chọn nút** trả lời “với yêu cầu cụ thể này, nút nào phù hợp để thực hiện?”. **Theo dõi topology** trả lời “khi cụm thay đổi, ứng dụng cập nhật cách định tuyến ra sao?”.

Bài này đi từ mô hình khái niệm đến quy tắc triển khai, vận hành và kiểm thử trong Java. Những ví dụ kết nối là cấu hình minh họa; cú pháp, các tùy chọn và hành vi chính xác phải được đối chiếu với phiên bản driver và sản phẩm đang sử dụng.

## 2. Tách bốn bước: bootstrap, discovery, selection và execution

Một kết nối tới cụm phân tán thường không phải hành động một lần. Luồng tổng quát có thể biểu diễn như sau:

```mermaid
flowchart LR
    A[Java application] --> B[Seed / URI / service endpoint]
    B --> C[Handshake & authenticate]
    C --> D[Topology metadata]
    D --> E[Node selection]
    E --> F[Connect / reuse pool]
    F --> G[Execute operation]
    G --> H[Result / error]
    H --> I[Monitoring and refresh]
    I --> D
```

Các bước có ý nghĩa riêng:

1. **Bootstrap:** ứng dụng biết một hoặc vài điểm vào ban đầu, ví dụ seed hosts, DNS SRV record, router hoặc Sentinel endpoint.
2. **Discovery:** driver trao đổi với hệ thống để biết các thành viên khác, vai trò, tình trạng sẵn sàng, partition/token/routing table và chính sách kết nối có liên quan.
3. **Selection:** từ trạng thái đã biết, driver tìm nút thỏa yêu cầu của thao tác: đọc hay ghi, primary hay replica, trung tâm dữ liệu địa phương, chủ sở hữu partition hoặc máy chủ có vai trò writer.
4. **Execution:** driver lấy kết nối trong pool hoặc tạo kết nối, gửi thao tác, nhận kết quả và quan sát lỗi; cơ chế theo dõi tiếp tục cập nhật topology.

**Seed không đồng nghĩa với đích thực hiện mọi truy vấn.** Seed có thể chỉ giúp bước đầu liên lạc với cụm. Ngược lại, trong kiến trúc có proxy cố định, ứng dụng có thể luôn nói chuyện với proxy, còn proxy thực hiện chọn nút phía sau. Cần biết **lớp nào chịu trách nhiệm định tuyến** để cấu hình và chẩn đoán đúng.

### 2.1. Các thuật ngữ dễ bị nhầm

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| Seed / contact point | Địa chỉ ban đầu dùng để vào cụm; không nhất thiết là tất cả thành viên |
| Cluster metadata | Thông tin driver biết về nút, vai trò, topology hoặc phân bố dữ liệu |
| Primary / leader / writer | Nút hoặc vai trò đang nhận một loại thao tác ghi; ý nghĩa phụ thuộc công nghệ |
| Replica | Bản sao dữ liệu; không mặc nhiên có cùng độ mới hoặc cùng quyền xử lý ghi |
| Coordinator | Nút nhận yêu cầu và phối hợp xử lý; ở Cassandra, coordinator không nhất thiết là nút giữ toàn bộ dữ liệu |
| Router | Thành phần hoặc vai trò hướng yêu cầu tới server thích hợp |
| Connection pool | Tập kết nối tái sử dụng; không phải danh sách mọi nút đang hoạt động |
| Failover | Quá trình chuyển trách nhiệm khi thành viên không còn phục vụ được |
| Reshard / rebalance | Chuyển phân bố dữ liệu hoặc quyền sở hữu các phần dữ liệu giữa các nút |

Một topology có thể trông “khỏe” ở mức kết nối TCP nhưng không thỏa điều kiện của thao tác. Ví dụ: có replica sẵn sàng đọc nhưng không có writer phù hợp để nhận ghi.

## 3. Cách bốn loại kho nhìn topology

| Hệ thống | Điểm vào thường gặp | Driver/hạ tầng học được gì? | Quy tắc chọn nút đáng chú ý |
| --- | --- | --- | --- |
| **MongoDB** | URI chứa một số host, `mongodb+srv://`, endpoint của deployment | Thành viên replica set, trạng thái primary/secondary, khả năng của server; với sharded deployment thường dùng `mongos` | Ghi theo primary hoặc router thích hợp; đọc theo `readPreference` và điều kiện lựa chọn server |
| **Redis standalone / Sentinel** | Địa chỉ Redis trực tiếp hoặc danh sách Sentinel kèm tên master | Sentinel giúp tìm master hiện tại và replica theo khả năng client | Ghi tới master đang được xác định; sau failover phải khám phá lại địa chỉ |
| **Redis Cluster** | Một hoặc vài cluster entry points | Bản đồ `16.384` hash slots đến các node; thông tin chuyển slot | Định tuyến khóa theo slot; xử lý phản hồi `MOVED` / `ASK` khi thay đổi |
| **Cassandra** | Contact points và local data center | Cluster nodes, token ownership, topology của DC/rack và metadata liên quan | Load balancing ưu tiên DC địa phương; token-aware routing có thể chọn coordinator trong tập replica phù hợp |
| **Neo4j cluster** | `neo4j://` / `neo4j+s://` tới địa chỉ hỗ trợ routing | Routing table chứa router, reader, writer và thời gian hiệu lực | Chọn reader cho giao dịch đọc, writer cho giao dịch ghi theo driver routing |

Đây là bảng định hướng kiến trúc, không phải lời khẳng định mọi deployment đều có đủ các vai trò trên. Ví dụ, Redis standalone không có slot map; MongoDB sharded cluster không được định tuyến giống một replica set đơn giản; Neo4j `bolt://` nhắm kết nối trực tiếp khác với URI routing `neo4j://`.

## 4. Bootstrap và phát hiện topology ở mức mạng

Trước khi thảo luận driver, hãy xem các lớp hạ tầng cần đúng.

### 4.1. DNS và danh sách seed

Hai cách khởi tạo phổ biến:

- **Danh sách host tĩnh:** `node-a.example:9042`, `node-b.example:9042`. Ứng dụng có nhiều đường vào cụm lúc khởi động, nhưng vẫn cần driver biết cách khám phá thành viên thực tế.
- **Tên dịch vụ/DNS:** hostname được dịch thành địa chỉ IP; một số driver hỗ trợ dạng SRV để lấy thông tin seed và tùy chọn liên quan theo quy ước của sản phẩm.

Thay đổi DNS không bảo đảm một kết nối TCP đang mở lập tức chuyển tới địa chỉ mới. Hành vi phụ thuộc DNS cache của hệ điều hành/JVM, driver, TTL, chu kỳ refresh và cách mở lại kết nối. Khi dùng DNS trong failover, cần **thử nghiệm chuyển đổi thực tế**, không chỉ kiểm tra bản ghi đã cập nhật.

Với `mongodb+srv://`, MongoDB driver có khả năng xử lý DNS SRV/TXT theo quy ước MongoDB URI. **Không** suy rằng Cassandra, Redis và Neo4j sẽ tự hiểu cùng một định dạng SRV hay cùng cơ chế tải lại DNS.

### 4.2. Địa chỉ được công bố phải truy cập được

Một lỗi phổ biến:

1. Java truy cập thành công seed qua IP public hoặc load balancer.
2. Seed trả metadata về các nút có địa chỉ riêng, ví dụ `10.0.1.24`.
3. Driver định tuyến tiếp tới những địa chỉ riêng đó.
4. Ứng dụng chạy ngoài mạng nội bộ nên không thể mở TCP tới nút được chọn.

Vấn đề có thể nằm ở **địa chỉ node công bố (advertised address)**, NAT, mạng container/Kubernetes, quy tắc routing hoặc firewall. Cần kiểm tra từ **đúng nơi đặt JVM**, không chỉ ping seed từ máy quản trị.

Trong nhiều thiết kế phân tán, đặt một load balancer TCP trước mọi nút và trông chờ nó thay thế node discovery là không đủ. Nếu driver cần biết node cụ thể để định tuyến theo token/slot hoặc vai trò, một cân bằng tải thiếu hiểu biết về giao thức có thể làm việc chọn nút sai hoặc che giấu sự thay đổi topology.

### 4.3. TLS và danh tính server

TLS bảo vệ kênh truyền nhưng còn phải **xác minh đúng tên máy chủ/chứng chỉ**. Khi driver theo metadata tới một host khác, host đó phải có tên/chứng chỉ và đường kết nối phù hợp. Không tắt hostname verification chỉ để xử lý lỗi điều hướng qua cụm.

Cũng cần phân biệt:

- **Discovery thành công:** đã thấy địa chỉ/vai trò nút.
- **TLS thành công:** đã xác thực kênh tới đúng endpoint.
- **Authentication/authorization thành công:** ứng dụng có quyền thực hiện thao tác cụ thể.
- **Operation thành công:** thao tác có kết quả hợp lệ theo hợp đồng.

Một trong bốn bước thành công không suy ra các bước còn lại.

## 5. MongoDB: khám phá replica set và chọn server

### 5.1. Replica set và SDAM

MongoDB driver sử dụng cơ chế giám sát và lựa chọn server thường được gọi là **Server Discovery and Monitoring (SDAM)**. Driver có thể nhận danh sách seed từ URI, liên lạc với server và học thành viên/vai trò replica set qua handshake và các thông điệp kiểm tra trạng thái. Thông tin này thay đổi theo thời gian: primary có thể bước xuống vai trò, secondary được bầu làm primary hoặc một thành viên mất kết nối.

Ví dụ URI minh họa:

```text
mongodb://mongo-a.internal:27017,mongo-b.internal:27017,mongo-c.internal:27017/
  ?replicaSet=rs0&readPreference=primary&retryWrites=true
```

Khi dùng thật, URI phải là một chuỗi liên tục. Nếu triển khai có TLS, thêm các tùy chọn TLS phù hợp và chứng chỉ tin cậy. Ví dụ trên chỉ thể hiện danh sách seed, tên replica set và ý định chọn primary khi đọc.

Điều cần hiểu:

- **Ghi:** thông thường được gửi đến primary phù hợp trong replica set; một secondary còn sống không trở thành đích ghi chỉ vì primary không phản hồi.
- **Đọc:** `readPreference` quyết định loại server có thể được chọn; `primary` là lựa chọn phù hợp khi nghiệp vụ cần đọc từ primary, còn các chế độ secondary có thể đưa đến dữ liệu chậm cập nhật.
- **Lựa chọn trong nhóm đủ điều kiện:** driver còn xét thông tin sức khỏe, độ trễ quan sát và các giới hạn lựa chọn.
- **Không có server phù hợp:** lệnh có thể chờ trong giới hạn server-selection timeout rồi thất bại; đó không nhất thiết là timeout thực thi truy vấn.
- **Sharded cluster:** ứng dụng thường giao tiếp với `mongos` hoặc endpoint được cung cấp; `mongos` chịu trách nhiệm định tuyến dữ liệu theo kiến trúc sharding.

### 5.2. Cấu hình server selection trong Java

Ví dụ dùng synchronous MongoDB Java driver:

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

public final class MongoConnectionExample {
    public static void main(String[] args) {
        String uri =
            "mongodb://mongo-a:27017,mongo-b:27017/?"
            + "replicaSet=rs0&readPreference=primary&retryWrites=true";

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .applyToClusterSettings(cluster ->
                cluster.serverSelectionTimeout(5, TimeUnit.SECONDS))
            .build();

        // Trong ứng dụng thực, tạo một client dùng chung và đóng lúc shutdown.
        try (MongoClient client = MongoClients.create(settings)) {
            Document result = client.getDatabase("admin")
                .runCommand(new Document("ping", 1));
            System.out.println(result.toJson());
        }
    }
}
```

Đoạn mã minh họa **giới hạn thời gian chọn server**. Không nên đồng nhất nó với socket timeout, connect timeout, timeout toàn bộ API hay deadline từ người dùng. Trong thực tế cần đặt ngân sách thời gian xuyên suốt yêu cầu và theo dõi mỗi giai đoạn riêng.

`retryWrites=true` chỉ liên quan tới các thao tác đủ điều kiện và mức hỗ trợ của deployment/driver. Nó **không đảm bảo** rằng một quy trình nghiệp vụ gồm nhiều thao tác hoặc gọi dịch vụ ngoài sẽ không tạo hiệu ứng trùng. Các thao tác ghi có tác dụng phụ cần idempotency key và cách đối soát theo yêu cầu nghiệp vụ.

### 5.3. Tình huống chuyển primary

Giả sử `mongo-a` là primary. Khi nó mất liên lạc:

1. Driver có thể tạm thời không thấy primary hợp lệ và không chọn được server cho ghi.
2. Replica set có thể thực hiện bầu chọn; một nút khác nhận vai trò primary.
3. Driver nhận biết topology mới và định tuyến các thao tác tiếp theo theo vai trò cập nhật.
4. Một số yêu cầu đang thực hiện có thể lỗi, timeout hoặc có kết quả không rõ đã commit hay chưa.

Không nên gán khoảng thời gian chuyển vai trò cố định cho mọi hệ thống. Nó phụ thuộc cấu hình cụm, thời gian phát hiện lỗi, election, mạng và điều kiện tải. Ứng dụng phải xử lý gián đoạn ngắn và xác định rõ cách retry/đối soát.

## 6. Redis: phân biệt standalone, Sentinel và Cluster

Redis cần tách ba mô hình vì cơ chế định tuyến khác nhau đáng kể.

### 6.1. Redis standalone

Ứng dụng dùng một địa chỉ đến một Redis server. Driver không tự tạo khả năng chuyển vai trò cluster. Nếu đặt proxy hoặc dịch vụ bên ngoài phía trước Redis, **proxy/dịch vụ đó** có thể chịu trách nhiệm chọn server, nhưng phải hiểu chính sách khi nó chuyển endpoint và kết nối đang mở bị ngắt.

### 6.2. Redis Sentinel: tìm master đang hoạt động

Sentinel giám sát các Redis instance và hỗ trợ cơ chế failover cho deployment phù hợp. Client hỗ trợ Sentinel được cấu hình **danh sách Sentinel và tên master logic**, thay vì coi một địa chỉ master ban đầu là vĩnh viễn.

Luồng tổng quát:

```mermaid
flowchart LR
    J[Java Redis client] --> S1[Sentinel A]
    J --> S2[Sentinel B]
    S1 --> M[Current master]
    S2 --> M
    M --> R[Replica]
    F[Failover event] --> S1
    F --> S2
    S1 --> N[New master address]
    S2 --> N
    J --> N
```

Sau failover, địa chỉ master có thể đổi. Client phải phát hiện địa chỉ hiện hành và thiết lập lại các kết nối phù hợp. Những lệnh gửi qua kết nối cũ có thể thất bại; **không tự coi tất cả lệnh đó là chưa thực thi**.

Số Sentinel, quorum, tính độc lập vùng lỗi và cách client xử lý chuyển master cần được cấu hình và thử nghiệm theo yêu cầu sẵn sàng. Sentinel không phải Redis Cluster: nó không cung cấp bản đồ 16.384 hash slots để phân tán khóa cho nhiều master như Redis Cluster.

### 6.3. Redis Cluster: định tuyến theo hash slot

Redis Cluster tổ chức không gian khóa thành **16.384 hash slots**. Client hỗ trợ cluster tính slot của khóa và tìm node phụ trách slot đó. Khi partition được chuyển, server có thể trả thông điệp định hướng lại:

- **`MOVED`:** slot hiện thuộc node khác; client cần định tuyến lại và có thể cập nhật slot map.
- **`ASK`:** chuyển tiếp tạm thời trong quá trình di chuyển slot; client thực hiện luồng `ASKING` phù hợp theo giao thức, không nhất thiết coi đây là quyền sở hữu lâu dài.

Ví dụ khái niệm:

```text
SET cart:123 ...
  -> client tính slot của "cart:123"
  -> route tới node A (bản đồ slot hiện tại)
  -> server trả MOVED <slot> node-B:6379
  -> client cập nhật thông tin và thử lại theo chính sách
```

Không viết một adapter tùy tiện dùng Redis driver standalone cho Redis Cluster rồi mong driver tự xử lý `MOVED`. Chọn **client và chế độ cluster** hỗ trợ topology refresh/redirect phù hợp.

Các lệnh nhiều khóa có giới hạn về slot; Redis Cluster thông thường yêu cầu các khóa liên quan trong cùng hash slot đối với những thao tác nhiều khóa có ràng buộc này. Một kỹ thuật thường dùng là **hash tag**, ví dụ `cart:{customer-123}:items` và `cart:{customer-123}:meta`, để nhóm khóa cùng slot. Tuy nhiên, gom quá nhiều dữ liệu vào một slot có thể gây hotspot; cần cân nhắc theo workload.

### 6.4. Read from replicas và yêu cầu độ mới

Đọc từ replica có thể giảm tải master nhưng có thể chịu replication lag. Phân phối đọc từ replica phụ thuộc khả năng client, cấu hình và loại deployment; không phải mọi thao tác đọc tự động được đưa đến replica. Các thao tác cần đọc ngay giá trị vừa ghi, hoặc liên quan tới quyết định thanh toán/tồn kho, cần chính sách rõ ràng trước khi cho phép đọc dữ liệu có thể cũ.

## 7. Cassandra: contact points, topology và token-aware routing

### 7.1. Contact point không phải toàn bộ nơi truy vấn

Ứng dụng Java thường tạo một `CqlSession` lâu dài với một hoặc vài **contact points** và tên **local data center**. Sau khi kết nối, driver học về các node khác và metadata của cluster. Nó có thể tạo kết nối tới nhiều node, chọn coordinator theo chính sách load balancing và ưu tiên các replica phù hợp với partition key khi có đủ thông tin định tuyến.

Ví dụ dùng driver CQL Java:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public final class CassandraConnectionExample {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
            .addContactPoint(new InetSocketAddress("cass-a.internal", 9042))
            .addContactPoint(new InetSocketAddress("cass-b.internal", 9042))
            .withLocalDatacenter("dc1")
            .build()) {
            System.out.println(session.getMetadata().getNodes().size());
        }
    }
}
```

Trong môi trường thật, cần bổ sung authentication/TLS và cấu hình timeout, pool, retry phù hợp. API minh họa thuộc dòng Java driver có package `com.datastax.oss.driver.api`; cần đối chiếu phiên bản driver thực tế.

Khi dùng Cassandra, không coi `contact point A` là nơi thực thi vĩnh viễn. Một query có partition key đủ thông tin cho token-aware routing có thể ưu tiên node là replica của partition tương ứng. Node được driver chọn là **coordinator**; nó có thể cần liên lạc các replica khác để đáp ứng consistency level.

### 7.2. Local DC, token awareness và mức nhất quán

Cần phân biệt:

- **Local DC:** cho driver biết nhóm node ưu tiên vì địa lý/độ trễ/chính sách phân vùng lỗi. Cấu hình sai local DC có thể gây từ chối kết nối hoặc truy vấn đi xa ngoài ý định.
- **Token-aware routing:** tối ưu đường đi dựa trên token của partition key; không sửa được truy vấn thiếu khóa phân vùng và không tự cung cấp chỉ mục cho bộ lọc tùy ý.
- **Consistency level:** ví dụ `LOCAL_ONE`, `LOCAL_QUORUM` đặt yêu cầu về số replica xác nhận trong phạm vi DC, ảnh hưởng khả dụng và tính nhất quán quan sát được.
- **Replication factor:** số bản sao dữ liệu được thiết kế cho keyspace theo topology đã cấu hình; không đồng nghĩa số nút driver sẽ mở kết nối.

Ví dụ: tăng replication factor hoặc sử dụng `LOCAL_QUORUM` không làm một truy vấn quét toàn bộ dữ liệu trở thành truy vấn đúng mô hình. Mặt khác, một query đọc nhanh ở `LOCAL_ONE` không tự chứng minh yêu cầu nghiệp vụ “ngay sau ghi phải đọc thấy dữ liệu mới” nếu mức bảo đảm đọc/ghi không được thiết kế tương ứng.

### 7.3. Thêm/bớt node và tái cân bằng

Khi node tham gia hoặc rời cluster, token ownership và luồng dữ liệu có thể thay đổi. Driver cập nhật metadata và lựa chọn coordinator theo topology mới; quá trình chuyển dữ liệu có thể làm tăng độ trễ, tiêu thụ mạng/đĩa và tác động tới request đang chạy.

Phải giám sát cả **trạng thái cluster** lẫn **chất lượng phục vụ của ứng dụng**. Một nút vừa được thêm vào không có nghĩa hiệu năng sẽ cải thiện ngay hoặc các partition đã được phân phối cân bằng.

## 8. Neo4j: địa chỉ routing và vai trò reader/writer

Neo4j hỗ trợ kết nối trực tiếp hoặc định tuyến qua driver, tùy URI và kiểu deployment.

- `bolt://`: kết nối trực tiếp tới địa chỉ được chỉ định theo cấu hình tương ứng; không dùng cùng cơ chế routing phía driver như `neo4j://`.
- `neo4j://`: sử dụng khả năng routing, phù hợp khi driver cần tìm reader/writer của cluster.
- `neo4j+s://`: biến thể sử dụng routing với TLS và xác minh chứng chỉ theo quy ước URI; khi dùng môi trường có chứng chỉ phù hợp, ưu tiên cấu hình bảo vệ kết nối đúng chuẩn.

Client khởi đầu với endpoint hỗ trợ routing, lấy **routing table** chứa các địa chỉ router, reader và writer. Driver cập nhật thông tin khi table hết hiệu lực hoặc khi nhận tín hiệu topology đã đổi. Trên một cluster, writer/reader có thể khác nhau; không nên hardcode một IP làm writer cho mọi lần chạy.

### 8.1. Phân biệt read và write transaction

Ví dụ với Neo4j Java Driver theo API `executeRead`/`executeWrite`:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jRoutingExample {
    public static void main(String[] args) {
        String uri = "neo4j+s://graph.example.com:7687";

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic("app-user", "from-secret-store"))) {
            driver.verifyConnectivity();

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {
                long total = session.executeRead(tx ->
                    tx.run("MATCH (n:Warehouse) RETURN count(n) AS total")
                        .single().get("total").asLong());

                System.out.println(total);
            }
        }
    }
}
```

Đây là ví dụ **đọc** qua managed transaction. Tên endpoint, tài khoản và mật khẩu là giá trị giả định; trong thực tế đọc bí mật từ secret manager hoặc môi trường có kiểm soát, không đặt trong mã nguồn. `Driver` thường được chia sẻ suốt vòng đời ứng dụng; `Session` có thời gian sống ngắn theo thao tác, không dùng chung tùy tiện giữa nhiều luồng.

Với ghi, dùng managed write transaction theo API tương ứng và kiểm tra khả năng retry. Hàm transaction có thể được driver chạy lại khi có lỗi có thể retry; **không đặt trong callback những tác dụng phụ ngoài database** như gửi email hoặc trừ tiền qua API ngoài nếu chưa có cơ chế lặp an toàn.

### 8.2. Vai trò routing và độ mới dữ liệu

Tính đúng đắn của phép duyệt quan hệ phụ thuộc vào trạng thái đồ thị được đọc. Nếu nghiệp vụ cần đọc ngay quan hệ vừa ghi, cần dùng cơ chế nhất quán/phiên phù hợp với driver và deployment; một giao dịch đọc được đưa tới reader khác có thể có yêu cầu về đồng bộ hoặc bookmark.

Neo4j driver hỗ trợ quản lý ngữ cảnh giao dịch và bookmark theo API cụ thể, nhưng cách chia sẻ bookmark giữa các phiên cần được thiết kế có chủ đích. Không giả định “đọc trong cluster” luôn nhận được tất cả thay đổi mới nhất chỉ từ việc URI bật routing.

## 9. Thay đổi topology trong lúc ứng dụng đang chạy

Từ góc nhìn ứng dụng, topology là thông tin động. Ba kịch bản cần được thiết kế riêng:

| Kịch bản | Dấu hiệu | Phản ứng kỳ vọng |
| --- | --- | --- |
| Một nút đang xử lý ngắt kết nối | Connection reset, timeout, node marked down | Đánh dấu lỗi, khám phá lại, chọn nút phù hợp; áp dụng retry có giới hạn |
| Vai trò writer thay đổi | Server cũ không còn nhận ghi; không tìm thấy primary/writer trong ngắn hạn | Cập nhật topology; chỉ tiếp tục ghi khi tìm được writer hợp lệ |
| Phân bố dữ liệu thay đổi | Redis Cluster `MOVED` / `ASK`, Cassandra thay token ownership | Làm mới bản đồ định tuyến; chuyển tới đích mới đúng giao thức |

Không nên triển khai logic kiểu “nếu node A chết thì cố định đổi qua node B” tại tầng nghiệp vụ. Một sơ đồ tưởng đúng lúc triển khai có thể lỗi ngay sau lần failover thứ hai hoặc khi scale-out.

### 9.1. Phân biệt trạng thái kết nối với kết quả thao tác

Một lệnh đã được gửi tới server rồi client timeout có thể nằm trong một trong các trạng thái:

1. Chưa được server xử lý.
2. Đã được xử lý nhưng kết quả không quay về client.
3. Đã được xử lý một phần theo ranh giới giao dịch hoặc pipeline tương ứng.
4. Đã được xử lý và commit theo mức xác nhận của thao tác.

Vì thế, **timeout không đủ để kết luận “ghi thất bại”**. Với thao tác có tác dụng phụ, cần idempotency key, điều kiện cập nhật hoặc cách truy vấn trạng thái để xác định kết quả trước khi thử lại.

Một retry thông thường cần cả ba giới hạn: **số lần thử**, **ngân sách thời gian còn lại**, **loại lỗi đủ điều kiện**. Kết hợp backoff có jitter để giảm dồn tải lên cluster vừa phục hồi. Retry không đúng có thể biến một sự cố ngắn thành tình trạng quá tải kéo dài.

## 10. Chọn nút phải khớp với ràng buộc nghiệp vụ

Ví dụ một API Java có hai thao tác trên đơn hàng:

- `getOrderStatus(orderId)` dùng trong trang thanh toán, phải thấy trạng thái đã xác nhận.
- `listPopularProducts()` phục vụ gợi ý, chấp nhận dữ liệu cũ trong một khoảng đã công bố.

Hai thao tác có **ngân sách độ mới** khác nhau. Dù chúng cùng dùng MongoDB hay Neo4j, không nên chọn reader/replica bằng một cấu hình toàn cục thiếu phân biệt nếu như vậy làm hỏng yêu cầu của một trong hai thao tác.

Tương tự, với Cassandra, thao tác ghi sự kiện ở DC địa phương có thể chọn consistency level dựa trên cam kết; với Redis, đọc bản sao cache có thể chấp nhận mất dữ liệu khi hết hạn nhưng thao tác giữ tồn kho không thể dùng dữ liệu cache làm nguồn quyết định cuối cùng.

Một mẫu quyết định cần viết cho mỗi đường đọc/ghi:

```text
Operation: getOrderStatus(orderId)
Freshness: thấy kết quả đã xác nhận theo hợp đồng
Availability: nếu không có nơi đọc đáp ứng, trả lỗi có kiểm soát
Node selection: chỉ những nút đáp ứng chính sách đọc
Deadline: thời hạn toàn bộ API và các timeout bên dưới
Retry: chỉ trên lỗi đã phân loại, không vượt deadline
Evidence: thử trong lúc failover và ngay sau ghi
```

**Tính nhất quán là yêu cầu của hành vi**, không phải thuộc tính được suy ra từ việc một nút có kết nối TCP.

## 11. Connection pool, timeout và giới hạn tài nguyên

Trong hệ thống nhiều nút, các connection pool có thể được quản lý riêng theo server, tùy driver. Khi topology thay đổi, driver có thể mở kết nối đến nút mới và loại bỏ kết nối không còn phù hợp. Điều này có chi phí: bắt tay TCP/TLS, xác thực, lựa chọn node, tạo pool và khả năng tăng số kết nối đột biến.

### 11.1. Các loại timeout không đồng nghĩa

| Loại | Điều được giới hạn | Ví dụ lỗi |
| --- | --- | --- |
| DNS/resolve | Thời gian tìm địa chỉ từ tên | Không phân giải được seed |
| Connect timeout | Thời gian mở kết nối mạng | Node đã biết nhưng cổng không phản hồi |
| TLS/auth timeout | Thời gian hoàn thành bảo vệ và xác thực, khi được cấu hình/giám sát | Chứng chỉ sai hoặc dịch vụ auth chậm |
| Server-selection timeout | Thời gian tìm node đáp ứng vai trò/chính sách | Chưa có primary/writer phù hợp |
| Pool acquisition timeout | Thời gian chờ lấy kết nối khả dụng | Pool đầy hoặc quá nhiều yêu cầu đồng thời |
| Request/read timeout | Thời gian thực hiện/đọc kết quả theo cơ chế driver | Query xử lý lâu hoặc mạng chậm |
| End-to-end deadline | Tổng thời gian API được phép sử dụng | Các retry cộng lại vượt ngân sách người dùng |

Tên tùy chọn và mức hỗ trợ cụ thể phụ thuộc driver. Không giả định tăng một giá trị `socketTimeout` giải quyết mọi “timeout” trong ứng dụng.

### 11.2. Tái sử dụng client có vòng đời dài

Trong Java, phần lớn driver khuyến nghị sử dụng client/driver/session dạng **long-lived**, thường là singleton theo phạm vi ứng dụng hoặc service. Tạo một client mới cho từng HTTP request có thể gây:

- Mở kết nối, TLS handshake và authentication lặp lại.
- Tăng số thread/monitoring task và áp lực tới server.
- Khám phá topology lặp lại từ đầu.
- Pool chưa đủ thời gian làm ấm, tăng độ trễ khi tải cao.

Giữ client dùng chung và đóng khi ứng dụng shutdown. Nếu một số loại session/query object không thread-safe, chỉ chia sẻ **driver/client** theo khuyến nghị của thư viện, không chia sẻ mọi đối tượng liên quan.

### 11.3. Giới hạn song song và tránh retry storm

Giả sử API có 500 request đồng thời và mỗi request tự động retry ba lần. Trong tình huống toàn cụm chuyển vai trò, số attempt có thể tăng đáng kể đúng lúc hệ thống đang thiếu tài nguyên.

Nên kiểm soát concurrency, pool size, timeout, retry budget và hàng đợi chờ. Có thể dùng circuit breaker/bulkhead ở tầng ứng dụng nếu phù hợp, nhưng vẫn phải xác định thao tác nào có thể retry an toàn. Không sửa lỗi “nút không đáp ứng” bằng cách tăng vô hạn pool hoặc deadline.

## 12. Phân biệt driver discovery với service discovery bên ngoài

Hệ thống Java có thể sử dụng Kubernetes Service, DNS, service mesh hoặc load balancer. Các cơ chế này giải quyết những phần khác nhau:

- **Kubernetes/DNS** có thể cung cấp điểm vào hoặc danh sách pod/endpoint.
- **Service mesh/proxy** có thể xử lý route, bảo mật mạng hoặc cân bằng tải ở mức kết nối.
- **Database driver** có thể cần metadata đặc thù của database để chọn đúng primary, hash slot, replica/token hoặc reader/writer.

Hãy xác định loại endpoint mà nhà cung cấp database yêu cầu: seed, router, endpoint chuyên dụng, danh sách member hay proxy hỗ trợ giao thức. Một hostname ổn định là thuận tiện, nhưng **không phải bằng chứng nó thay thế được database-aware routing**.

Nếu chạy trên Kubernetes, kiểm tra `advertised address`, headless service (khi cần), certificate SAN, phân giải tên giữa namespace và khả năng kết nối từ pod ứng dụng tới mọi node mà driver có thể chọn.

## 13. Quan sát được quá trình khám phá và định tuyến

Nếu chỉ đo `database.query.duration`, khi API chậm sẽ khó phân biệt do truy vấn hay do tìm server/đổi vai trò. Thiết kế telemetry nên cho biết:

| Quan sát | Câu hỏi chẩn đoán |
| --- | --- |
| Số node driver đang biết, trạng thái và vai trò | Driver có thấy topology mới không? |
| Server/node selection latency và failure | Chậm vì không chọn được node hay vì query thực thi? |
| Connection attempts, pool in-use/pending | Có tăng tạo kết nối hoặc cạn pool? |
| Redirect/routing refresh (nếu có) | Redis Cluster đang đổi slot hay routing table bị cũ? |
| Timeout theo giai đoạn | Hỏng ở resolve, connect, selection, pool hay execution? |
| Retry count và nguyên nhân | Ứng dụng đang che lỗi bằng retry quá mức? |
| Read/write latency theo use case | Đường quan trọng nào bị ảnh hưởng khi topology thay đổi? |
| Dữ liệu sai/cũ theo hợp đồng | Có đọc từ nơi chưa đáp ứng freshness requirement? |

Các driver có mức hỗ trợ listener, event, metric và tracing khác nhau. Khi đưa vào hệ thống giám sát, tránh gắn toàn bộ `userId`, `orderId` hoặc hostname động với cardinality không giới hạn vào nhãn metric. Log cũng không nên lộ URI có mật khẩu, token hay chi tiết xác thực.

Một dashboard hữu ích nối **thời điểm đổi topology** với **tỷ lệ lỗi API**, **độ trễ lựa chọn node**, **mức retry** và **độ trễ query**. Nhờ đó có thể phân biệt nguyên nhân và hiệu ứng.

## 14. Kế hoạch thực hành: làm cụm thay đổi khi tải vẫn chạy

Một bài thử chỉ chạy khi mọi nút khỏe không đủ chứng minh client có khả năng chịu topology change. Hãy đưa vào kịch bản thử nghiệm có kiểm soát.

### 14.1. Môi trường và dữ liệu

- Dùng phiên bản driver và cấu hình gần với môi trường vận hành dự kiến.
- Tạo dữ liệu đủ lớn và có khóa nóng/partition không đều.
- Chạy workload gồm đọc theo khóa, đọc có độ mới bắt buộc, ghi có idempotency key và một truy vấn theo mẫu riêng của kho.
- Theo dõi cả kết quả API lẫn telemetry của driver.
- Tách thời gian **trước sự cố**, **trong thay đổi**, **sau phục hồi**.

### 14.2. Ma trận kiểm thử

| Bài thử | Thao tác gây thay đổi | Điều cần ghi nhận |
| --- | --- | --- |
| MongoDB M1 | Chuyển vai trò primary có kiểm soát trong môi trường test | Khoảng trống chọn primary, lỗi ghi, retry, độ mới các read |
| Redis R1 | Sentinel failover từ master cũ sang master mới | Client tìm master mới, kết nối cũ bị loại, không nhân đôi thao tác nghiệp vụ |
| Redis R2 | Reshard một phần hash slots trong Redis Cluster | `MOVED` / `ASK`, cập nhật slot map, ảnh hưởng độ trễ và số redirect |
| Cassandra C1 | Dừng một contact point sau khi client đã khởi tạo | Driver vẫn biết cluster qua các node còn lại; query đủ điều kiện tiếp tục |
| Cassandra C2 | Thêm node và cân bằng dữ liệu trong môi trường test | Thay đổi metadata/token, coordinator được chọn, độ trễ khi streaming |
| Neo4j N1 | Writer đổi vai trò trong cluster thử nghiệm | Routing refresh, managed transaction retry theo chính sách, không lặp hiệu ứng ngoài DB |
| Chung T1 | Chặn truy cập tới địa chỉ node được công bố | Lỗi cụ thể và cách phát hiện sai advertised address |
| Chung T2 | Giới hạn connection pool và tăng tải | Phân biệt thời gian chờ pool với selection và query latency |

Chỉ dùng môi trường kiểm thử hoặc sự cố được tổ chức/phê duyệt phù hợp; không chủ động ngắt node sản xuất để thực hành.

### 14.3. Tiêu chí đạt/trượt

Nên công bố trước các ngưỡng, ví dụ **chỉ để minh họa**:

- Với thao tác đọc cho phép phục vụ trong lỗi, `p95` dưới 150 ms ở tải mục tiêu **ngoài cửa sổ failover**.
- Trong failover, API phản hồi hoặc từ chối có kiểm soát trước deadline 3 giây; không treo vô hạn.
- Thao tác ghi có cùng `requestId` không tạo hai hiệu ứng nghiệp vụ sau retry.
- Sau chuyển vai trò, driver phục hồi lựa chọn nút đủ điều kiện và tỷ lệ thành công trở lại ngưỡng mục tiêu.
- Phép đọc yêu cầu độ mới không trả dữ liệu quá cũ theo hợp đồng; nếu không đáp ứng thì trả lỗi thích hợp.
- Không rò rỉ kết nối hoặc tiếp tục retry vô hạn sau khi cụm ổn định trở lại.

Thời gian và phân vị trên là giả định học tập; hệ thống thật phải đặt tiêu chí theo nghiệp vụ, tải và RTO/RPO. Nếu yêu cầu “không có gián đoạn ghi” nhưng cụm cần bầu chọn primary, phải xem xét lại cam kết hoặc kiến trúc chứ không che lỗi bằng timeout lớn.

## 15. Các lỗi thiết kế và hướng khắc phục

| Hiện tượng | Nguyên nhân cần kiểm tra trước | Cách xử lý có cơ sở |
| --- | --- | --- |
| Kết nối seed được nhưng query lại timeout | Node metadata chứa hostname/IP không thể truy cập | Kiểm tra advertised address, mạng từ JVM, TLS hostname |
| Chỉ ghi lỗi sau failover, đọc vẫn chạy | Chưa có primary/writer hoặc driver chưa refresh topology | Kiểm tra trạng thái election, selection log, deadline và retry |
| Cassandra đọc chậm sau chuyển vùng | Local DC sai, routing coordinator đi xa hoặc data đang streaming | Kiểm tra local DC, token metadata, replica, consistency level |
| Redis Cluster bị nhiều redirect | Slot map cũ hoặc slot đang chuyển | Kiểm tra cluster-aware client, topology refresh, resharding |
| Redis Sentinel client vẫn ghi master cũ | Client không theo dõi Sentinel hoặc giữ kết nối cũ | Dùng cấu hình Sentinel đúng, thử failover và reconnect |
| Neo4j ghi fail dù reader sẵn sàng | Không còn writer hoặc dùng URI direct không thích hợp | Kiểm tra routing URI, routing table và role của server |
| Retry làm nhân đôi sự kiện | Ghi đã commit trước khi timeout; thao tác không idempotent | Dùng request ID, ràng buộc duy nhất và đối soát |
| Tăng timeout nhưng latency càng lớn | Hàng đợi/pool/selection đang kẹt trong sự cố | Tách metric theo giai đoạn, dùng deadline tổng và giới hạn tải |

Không xử lý mọi trường hợp bằng cách “restart ứng dụng”. Restart có thể làm mất dữ liệu về nguyên nhân, tăng reconnect storm và che lỗi cấu hình. Nếu driver không phục hồi topology tự động như cam kết, cần kiểm tra chế độ client, phiên bản, cấu hình endpoint và thông tin giám sát.

## 16. Bài tập thiết kế

Một dịch vụ Java quản lý đơn vận chuyển chạy trên ba availability zones. Đội vận hành sử dụng:

- MongoDB replica set cho thông tin đơn vận chuyển.
- Redis Cluster cho cache trạng thái và một số khóa TTL.
- Cassandra cho sự kiện quét hàng, triển khai theo hai data center.
- Neo4j cluster cho mạng lưới kho và đường vận chuyển.

Ứng dụng có hai endpoint:

- `POST /shipments/{id}/events` ghi một sự kiện có `eventId` và cập nhật trạng thái theo quy tắc nghiệp vụ.
- `GET /shipments/{id}` hiển thị trạng thái; sau khi khách được xác nhận cập nhật, trang phải đáp ứng độ mới đã cam kết.

**Yêu cầu thực hiện:**

1. Với từng kho, mô tả điểm vào khi khởi tạo, metadata cần khám phá và quy tắc chọn nút khi đọc/ghi.
2. Mô tả một kịch bản chuyển vai trò hoặc tái phân bố dữ liệu, chỉ ra điều driver có thể tự xử lý và điều ứng dụng phải xử lý.
3. Thiết kế deadline, retry budget và cách đối soát sự kiện theo `eventId` khi client timeout sau ghi.
4. Lập ma trận ít nhất năm phép thử có thao tác gây thay đổi topology, chỉ số đo và điều kiện PASS/FAIL.
5. Chỉ ra dữ liệu nào là nguồn có thẩm quyền và trường hợp nào cache hoặc projection được phép cũ.

**Gợi ý kiểm tra lời giải:** Nếu chỉ có “cấu hình ba IP để dự phòng”, lời giải chưa đủ. Cần phân biệt seed và node được chọn, quy tắc role/partition, đường kết nối tới địa chỉ được công bố, thay đổi topology, tính đúng đắn sau retry và độ mới dữ liệu.

## 17. Checklist đưa client vào môi trường vận hành

Trước khi triển khai một client NoSQL Java, hãy xác nhận:

1. URI/contact points phù hợp đúng **kiểu deployment** (standalone, replica set, Sentinel, Cluster hoặc routing).
2. Các địa chỉ node mà driver sẽ khám phá đều có thể kết nối từ môi trường đặt JVM; DNS, firewall, NAT và TLS nhất quán.
3. Chính sách chọn nút tương ứng với **read/write semantics**: primary/secondary, master/replica, slot owner, local DC/replica, reader/writer.
4. Connection client được chia sẻ theo vòng đời thích hợp; pool, timeout và giới hạn đồng thời được cấu hình theo tải dự kiến.
5. Có giới hạn retry và deadline tổng, phân loại rõ **unknown write outcome**, thao tác có idempotency hoặc cơ chế đối soát.
6. Có metrics cho discovery, selection, pool, redirect, failover, query latency và tỷ lệ lỗi theo use case.
7. Đã thử ít nhất một kịch bản thay đổi vai trò và một kịch bản lỗi mạng trong môi trường đại diện.
8. Đã kiểm tra độ mới dữ liệu, tính đúng đắn của ghi, backup/restore và yêu cầu phục hồi phù hợp với nghiệp vụ.

**Điểm cốt lõi:** địa chỉ trong cấu hình chỉ mở đường đến một hệ thống có topology biến đổi. Một ứng dụng Java vận hành ổn định phải biết driver khám phá những gì, chọn nút theo quy tắc nào và phải làm gì khi những quy tắc đó tạm thời không còn nút đáp ứng. Quyết định này phải được kiểm chứng bằng các tình huống thay đổi topology, không chỉ bằng một lệnh `ping` lúc khởi động.
