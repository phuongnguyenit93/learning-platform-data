# Truy cập từ Java bằng AWS SDK và lựa chọn ánh xạ có kiểu

## 1. Tại sao cùng một bảng DynamoDB có nhiều cách truy cập từ Java?

Một dịch vụ Java lưu tóm tắt đơn hàng vào Amazon DynamoDB. Bản ghi có khóa `PK = TENANT#T-01#ORDER#O-1024`, `SK = META`, trạng thái `PAID` và số phiên bản của nguồn. Khi gọi API, một nhóm lập trình viên muốn điều khiển từng biểu thức `ConditionExpression`, một nhóm muốn đọc ra `OrderItem` có getter/setter và một nhóm muốn dùng class bất biến.

**Cả ba nhu cầu đều có lời giải trong AWS SDK for Java 2.x**, nhưng không nên chọn cách ánh xạ chỉ vì ít dòng code. Cách chọn ảnh hưởng đến **hợp đồng kiểu dữ liệu, xử lý null, schema evolution, optimistic locking, truy vấn theo khóa, kiểm thử và khả năng phục hồi**.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta khảo sát Java truy cập các mô hình lưu trữ NoSQL: MongoDB dạng document, Redis dạng key–value, Cassandra dạng wide-column và Neo4j dạng graph, đồng thời đánh giá chỉ mục, consistency, giao dịch, mở rộng và xử lý lỗi. DynamoDB cũng là một hệ NoSQL theo khóa, nhưng **API AWS, mô hình partition/sort key và đặc tính quản lý của nó** khác với bốn kho trên. Bài này thuộc chương **DynamoDB** và tập trung vào **AWS SDK Java cùng lựa chọn ánh xạ có kiểu**.

**Mục tiêu học tập:**

- Phân biệt `DynamoDbClient`, `DynamoDbAsyncClient`, `DynamoDbEnhancedClient` và `DynamoDbEnhancedAsyncClient`.
- Hiểu DynamoDB `AttributeValue`, item, partition key, sort key và GSI trước khi viết mapper.
- Chọn đúng `@DynamoDbBean`, `@DynamoDbImmutable`, `TableSchema` tĩnh hoặc `EnhancedDocument` theo mức ổn định của schema.
- Viết Java đọc, ghi, query và pagination mà không vô tình quét toàn bảng hoặc xóa thuộc tính không mong muốn.
- Sử dụng conditional writes, optimistic locking, idempotency và transaction đúng phạm vi.
- Xử lý `ConditionalCheckFailedException`, throttling, timeout và unknown outcome; thiết kế giới hạn truy cập và kiểm thử.

## 2. Những khái niệm DynamoDB cần nắm trước khi chọn mapper

| Khái niệm | Ý nghĩa | Lưu ý khi viết Java |
|---|---|---|
| **Table** | Tập items; định nghĩa primary key, các index và capacity mode | Không tương đương SQL table có arbitrary WHERE |
| **Item** | Một bản ghi gồm các attributes | Mỗi item được định danh bằng full primary key |
| **Partition key** | Thành phần khóa dùng phân phối và truy vấn | Cần biết chính xác giá trị cho GetItem/Query |
| **Sort key** | Thành phần khóa tùy chọn, cho thứ tự/range bên trong cùng partition key | `begins_with`/range chỉ áp dụng trên sort key trong query phù hợp |
| **GSI** | Global secondary index, khóa phân vùng/sắp xếp khác base table | Bất đồng bộ; chỉ hỗ trợ eventual-consistent reads |
| **LSI** | Local secondary index với partition key như base table | Có ràng buộc tạo/lưu trữ riêng; có thể đọc strong |
| **AttributeValue** | Kiểu dữ liệu DynamoDB ở low-level SDK | Ví dụ `S`, `N`, `BOOL`, `M`, `L`, `NULL` |
| **RCU/WCU** | Đơn vị đo read/write capacity theo kích thước và consistency | Scan/filter sai có thể làm tăng chi phí |
| **Conditional write** | Ghi chỉ khi biểu thức điều kiện đúng | Cần dùng cho create-if-absent, CAS và bảo vệ invariant |

~~~mermaid
flowchart LR
    A["Java Service"] --> B{"Chọn SDK API"}
    B --> C["DynamoDbClient / AsyncClient"]
    B --> D["DynamoDbEnhancedClient / EnhancedAsyncClient"]
    C --> E["Map String → AttributeValue, expressions"]
    D --> F["DynamoDbTable<OrderItem> + TableSchema"]
    E --> G[("DynamoDB table / indexes")]
    F --> G
~~~

DynamoDB không tự hiểu các Java class, generic types hoặc annotation của ứng dụng. **Base table và index phải có schema/key thực tế trong AWS**, còn `TableSchema` là **mô tả ánh xạ ở phía Java**. Gọi `enhancedClient.table("Orders", TableSchema.fromBean(...))` **không tự tạo AWS table**.

## 3. Tổng quan bốn loại client của AWS SDK for Java 2.x

| Client | Đồng bộ? | Dữ liệu Java | Dùng khi |
|---|---|---|---|
| `DynamoDbClient` | Có | `Map<String,AttributeValue>` và các request/response cấp thấp | Cần kiểm soát chi tiết conditions, projection, metadata, dynamic attributes |
| `DynamoDbAsyncClient` | Không chặn chờ network theo API async | Cùng mô hình `AttributeValue` nhưng trả `CompletableFuture`/publisher | I/O nhiều request, cần throughput tốt với ít blocked threads |
| `DynamoDbEnhancedClient` | Có | POJO/schema/typed table, `EnhancedDocument` | Domain/read model có cấu trúc rõ, giảm boilerplate |
| `DynamoDbEnhancedAsyncClient` | Không chặn chờ network theo API async | Typed table; single-item future, query/scan publisher | Typed operations trong stack async |

**Không có quy tắc “Enhanced luôn tốt hơn low-level”.** Enhanced Client là một lớp mapping trên client SDK tiêu chuẩn, thuận tiện cho các CRUD/query theo kiểu đã định nghĩa; low-level rất hữu ích khi dữ liệu thay đổi linh hoạt hoặc cần các request/response không nằm gọn trong domain object. Một service hoàn toàn có thể dùng cả hai qua adapter có ranh giới rõ.

`DynamoDBMapper` của AWS SDK for Java **v1** là thư viện **di sản**, không phải `DynamoDbEnhancedClient` của v2. AWS đã kết thúc hỗ trợ SDK Java 1.x vào cuối năm 2025; dự án mới nên dùng SDK 2.x, còn migration cần kiểm tra annotation, versioning, null/update và retry semantics vì **không tương đương 1:1**.

## 4. Thêm dependency và quản lý phiên bản SDK

Ví dụ Gradle cho SDK 2.x:

~~~kotlin
dependencies {
    implementation(platform("software.amazon.awssdk:bom:<sdk-version>"))
    implementation("software.amazon.awssdk:dynamodb")
    implementation("software.amazon.awssdk:dynamodb-enhanced")
}
~~~

`<sdk-version>` là placeholder: chọn **một phiên bản 2.x được hỗ trợ** và khóa qua BOM/dependency management, không để nhiều module AWS SDK lệch phiên bản. Nếu dùng async client, chọn HTTP client dependency phù hợp với ứng dụng và cấu hình. Với Spring Boot, xác nhận BOM/auto-configuration không làm chồng chéo phiên bản.

### 4.1. Khởi tạo một lần, không tạo client mỗi request

~~~java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedClient;

public final class DynamoDbClients implements AutoCloseable {
    private final DynamoDbClient lowLevel;
    private final DynamoDbEnhancedClient enhanced;

    public DynamoDbClients(Region region) {
        this.lowLevel = DynamoDbClient.builder()
            .region(region)
            .build(); // Default credentials provider chain.
        this.enhanced = DynamoDbEnhancedClient.builder()
            .dynamoDbClient(lowLevel)
            .build();
    }

    public DynamoDbClient lowLevel() {
        return lowLevel;
    }

    public DynamoDbEnhancedClient enhanced() {
        return enhanced;
    }

    @Override
    public void close() {
        lowLevel.close();
    }
}
~~~

Ví dụ dùng cấu hình **Region từ caller**, còn credential được lấy từ default provider chain (profile/role/workload identity theo môi trường). Trong production, ưu tiên **IAM role/temporary credentials** và least privilege; không lưu access key trong source hoặc `application.yml` công khai. Một AWS service client thường được **tái sử dụng theo vòng đời application**, còn `DynamoDbTable<T>` là façade có schema và cũng có thể dùng chung.

**Region là một phần của identity hạ tầng:** tên table giống nhau ở hai Regions không mặc nhiên chỉ cùng dữ liệu. Với Global Tables, replication/consistency có lựa chọn mode riêng; không suy mọi thao tác chỉ vì “cùng tên table” là tuyến tới một bản duy nhất.

## 5. Ví dụ kiến trúc dữ liệu: Orders read model

Giả sử API thường thực hiện:

1. `GetItem` theo `tenantId + orderId`.
2. Liệt kê 20 đơn **mới nhất của một customer**, theo thời điểm tạo.
3. Ghi trạng thái chỉ khi command mới hơn hoặc optimistic version phù hợp.

Ta thiết kế **một item tóm tắt trên mỗi order**:

~~~text
Base table: OrdersRead
PK = TENANT#T-01#ORDER#O-1024
SK = META
status = PAID
customerId = C-71
sourceVersion = 8
recordVersion = 3              (bản revision riêng cho DynamoDB adapter)
createdAt = 2026-11-29T09:00:00Z
GSI1PK = TENANT#T-01#CUSTOMER#C-71
GSI1SK = CREATED#2026-11-29T09:00:00Z#ORDER#O-1024
~~~

Với GSI tên `gsi1` sử dụng `GSI1PK` (partition key) và `GSI1SK` (sort key), truy vấn “đơn mới nhất của customer” có đường đọc theo key, không cần scan cả table. Dữ liệu của GSI là **bản chiếu được cập nhật bất đồng bộ**; API đòi đọc mới ngay sau ghi có thể cần đọc base item hoặc contract eventual consistency.

### 5.1. Vì sao không dùng customerId làm base partition key cho mọi thứ?

Nếu API chủ đạo tra cứu theo orderId, base key nên hỗ trợ truy vấn đó. Thay base partition key bằng customerId có thể khiến `GetItem(tenant,orderId)` không còn khả thi nếu không biết customer, và một customer cực nóng có thể bị tập trung tải. **Thiết kế từ các query shapes**, rồi dùng index/denormalized items phù hợp; không chọn mapper trước khi biết key.

### 5.2. Không nhầm sort key với global sort

`SK` và GSI sort key giúp tổ chức kết quả **trong một partition key cụ thể**, không tự làm câu `ORDER BY createdAt DESC` toàn bảng hiệu quả. Muốn top-N toàn tenant, cần bảng/index/bucket được thiết kế riêng hoặc một tầng tổng hợp; không dùng `Scan` toàn bảng cho mỗi HTTP request.

## 6. Low-level SDK: ánh xạ AttributeValue tường minh

`DynamoDbClient` nhận các giá trị được biểu diễn bằng `AttributeValue`: String là `S`, số là **chuỗi thập phân trong `N`**, boolean là `BOOL`, map là `M`, list là `L`.

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;

final class RawOrderWriter {
    private final DynamoDbClient client;
    private final String tableName;

    RawOrderWriter(DynamoDbClient client, String tableName) {
        this.client = client;
        this.tableName = tableName;
    }

    void create(String tenant, String order, String status) {
        Map<String, AttributeValue> item = Map.of(
            "PK", AttributeValue.builder()
                .s("TENANT#" + tenant + "#ORDER#" + order).build(),
            "SK", AttributeValue.builder().s("META").build(),
            "status", AttributeValue.builder().s(status).build(),
            "sourceVersion", AttributeValue.builder().n("1").build()
        );

        client.putItem(PutItemRequest.builder()
            .tableName(tableName)
            .item(item)
            .conditionExpression("attribute_not_exists(PK)")
            .build());
    }
}
~~~

**Ý nghĩa:**

- `putItem` ghi **cả item**, nên nếu gọi trên item đã có mà không condition/version, nó có thể **thay item cũ** và bỏ những attributes chưa được gửi lại.
- `attribute_not_exists(PK)` ở `PutItem` chặn ghi đè item có full key đã tồn tại trong trường hợp tạo mới này. Đây là **server-side condition** được đánh giá nguyên tử với lệnh ghi, không phải `getItem` rồi tự kiểm tra bằng Java.
- `sourceVersion` lưu dưới dạng DynamoDB Number qua `.n("1")`, không phải String `.s("1")`.
- Sự kiện cùng order nhưng status mới cần **update theo điều kiện**, không gọi lại create vô điều kiện.

### 6.1. Low-level GetItem

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

final class RawOrderReader {
    private final DynamoDbClient client;

    RawOrderReader(DynamoDbClient client) {
        this.client = client;
    }

    GetItemResponse get(String tableName, String pk) {
        return client.getItem(GetItemRequest.builder()
            .tableName(tableName)
            .key(Map.of(
                "PK", AttributeValue.builder().s(pk).build(),
                "SK", AttributeValue.builder().s("META").build()
            ))
            .consistentRead(true)
            .build());
    }
}
~~~

Đối với **base table**, `consistentRead(true)` yêu cầu strongly consistent read ở phạm vi API hỗ trợ; đó là lựa chọn có chi phí và latency riêng, không phải default cần dùng mọi nơi. Kiểm tra `response.hasItem()`/`response.item()` theo contract trước khi đọc fields. Một phản hồi không có item từ đúng key/region/table khác với lỗi network/permission; đừng bắt mọi exception rồi trả “không tồn tại”.

### 6.2. Khi low-level là lựa chọn tốt

- Muốn `UpdateExpression` như `SET #s=:new, #v=:newVersion`, `ConditionExpression` phức tạp.
- Một request xử lý các field động, chưa có Java model ổn định.
- Muốn kiểm soát `ReturnValues`, consumed capacity, request id/metadata hoặc các tính năng service API chi tiết.
- Viết migration/diagnostic adapter có quyền giới hạn, không áp toàn bộ reflection-based bean mapping.

**Đánh đổi:** nhiều boilerplate và dễ map sai kiểu, null, decimal, set, binary. Với domain/read model ổn định, một typed mapper giúp giảm lỗi chuyển đổi lặp.

## 7. Enhanced Client: ánh xạ JavaBean với @DynamoDbBean

Để chuyển một item thành object có kiểu, AWS SDK 2.x cung cấp `DynamoDbEnhancedClient` và `TableSchema<T>`. Cách dùng phổ biến nhất là **mutable JavaBean**, class có no-args constructor, getters/setters được tìm theo quy ước JavaBean và annotation trên getters.

~~~java
import java.time.Instant;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbAttribute;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbBean;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSortKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSecondaryPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSecondarySortKey;
import software.amazon.awssdk.enhanced.dynamodb.extensions.annotations.DynamoDbVersionAttribute;

@DynamoDbBean
public class OrderItem {
    private String pk;
    private String sk;
    private String gsi1pk;
    private String gsi1sk;
    private String status;
    private Instant createdAt;
    private Long sourceVersion;
    private Long recordVersion;

    public OrderItem() {}

    @DynamoDbPartitionKey
    @DynamoDbAttribute("PK")
    public String getPk() { return pk; }
    public void setPk(String pk) { this.pk = pk; }

    @DynamoDbSortKey
    @DynamoDbAttribute("SK")
    public String getSk() { return sk; }
    public void setSk(String sk) { this.sk = sk; }

    @DynamoDbSecondaryPartitionKey(indexNames = "gsi1")
    @DynamoDbAttribute("GSI1PK")
    public String getGsi1pk() { return gsi1pk; }
    public void setGsi1pk(String value) { gsi1pk = value; }

    @DynamoDbSecondarySortKey(indexNames = "gsi1")
    @DynamoDbAttribute("GSI1SK")
    public String getGsi1sk() { return gsi1sk; }
    public void setGsi1sk(String value) { gsi1sk = value; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }

    public Long getSourceVersion() { return sourceVersion; }
    public void setSourceVersion(Long v) { sourceVersion = v; }

    @DynamoDbVersionAttribute
    public Long getRecordVersion() { return recordVersion; }
    public void setRecordVersion(Long v) { recordVersion = v; }
}
~~~

**Đặt class `public OrderItem` trong file Java tương ứng** khi đưa vào dự án. Một số điểm thiết kế:

1. `getPk`/`getSk` mang annotation primary key; tên attributes thực là `PK`/`SK` nhờ `@DynamoDbAttribute`.
2. `getGsi1pk`/`getGsi1sk` được đánh dấu cho GSI tên `gsi1`. AWS table **phải có GSI khớp tên và key**; annotation không tự tạo index.
3. `createdAt` được map bằng converter có sẵn cho `Instant`. Format lưu trữ phải được kiểm chứng và thống nhất; nếu ứng dụng tự xây `GSI1SK` theo ISO timestamp, quy tắc sort key do **ứng dụng** quyết định.
4. `sourceVersion` là phiên bản nghiệp vụ từ nguồn khác, không phải số phiên bản tự quản lý của SDK.
5. `recordVersion` dùng `@DynamoDbVersionAttribute` cho **VersionedRecordExtension** (optimistic locking) ở Enhanced Client. Nó không tự bảo vệ mọi low-level/raw writer.
6. Dùng **`Long` thay cho `long`** để biểu diễn thuộc tính có thể thiếu; Java primitive khiến việc phân biệt absent/null/default khó hơn.

### 7.1. Gắn table schema và tái sử dụng

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;

final class OrderTableFactory {
    static DynamoDbTable<OrderItem> table(
        DynamoDbEnhancedClient enhanced
    ) {
        return enhanced.table(
            "OrdersRead",
            TableSchema.fromBean(OrderItem.class)
        );
    }
}
~~~

`TableSchema.fromBean` diễn giải annotation theo quy ước JavaBean. **Reflection/mapping được chuẩn bị phía client**, vì vậy nên tạo table adapter một lần thay vì dựng schema cho mỗi HTTP request. Schema in-memory phải tương thích key types, attribute names và GSI của table đã triển khai.

### 7.2. Sơ đồ chuyển đổi

~~~mermaid
flowchart LR
    A["OrderItem JavaBean"] --> S["TableSchema.fromBean"]
    S --> M["PK/SK/GSI1PK/GSI1SK converters"]
    M --> D[("DynamoDB OrdersRead")]
    D --> M
    M --> B["OrderItem được hydrate"]
~~~

Mapping tự động giúp giảm boilerplate nhưng **không định nghĩa đúng business invariant thay bạn**. Nếu một attribute ban đầu là String rồi service khác ghi Number, SDK có thể báo lỗi chuyển đổi. Khi schema tiến hóa, version và migration phải được quản lý độc lập với annotation.

## 8. CRUD có kiểu bằng DynamoDbTable<OrderItem>

### 8.1. PutItem: ghi toàn item

~~~java
import java.time.Instant;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;

final class OrderWriteRepository {
    private final DynamoDbTable<OrderItem> table;

    OrderWriteRepository(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    void saveExample() {
        OrderItem item = new OrderItem();
        item.setPk("TENANT#T-01#ORDER#O-1024");
        item.setSk("META");
        item.setGsi1pk("TENANT#T-01#CUSTOMER#C-71");
        item.setGsi1sk(
            "CREATED#2026-11-29T09:00:00Z#ORDER#O-1024"
        );
        item.setCreatedAt(Instant.parse("2026-11-29T09:00:00Z"));
        item.setStatus("PAID");
        item.setSourceVersion(8L);

        table.putItem(item);
    }
}
~~~

Ví dụ này mang tính demo: với `@DynamoDbVersionAttribute`, Enhanced Client thêm logic version theo extension. **Không dùng `putItem` vô điều kiện như một create command tổng quát** khi ứng dụng có thể gọi lại từ dữ liệu stale; xây hợp đồng rõ giữa **create-if-absent**, **replace**, **update** và **idempotent replay**. Những writer dùng low-level không đi qua extension có thể phá version contract.

### 8.2. GetItem: đọc đúng full primary key

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.Key;

final class OrderReadRepository {
    private final DynamoDbTable<OrderItem> table;

    OrderReadRepository(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    OrderItem find(String tenantId, String orderId) {
        return table.getItem(Key.builder()
            .partitionValue("TENANT#" + tenantId + "#ORDER#" + orderId)
            .sortValue("META")
            .build());
    }
}
~~~

Khi không tìm được item, `getItem` có thể trả `null`. Không trả **404** nếu mới đọc từ một projection có eventual consistency mà nguồn dữ liệu còn phải được kiểm tra theo hợp đồng. Trong API multi-tenant, kiểm tra authorization riêng; **ghép đúng tenant vào key không phải một kiểm tra quyền đầy đủ**.

### 8.3. UpdateItem: khác với replace toàn item

~~~java
OrderItem current = table.getItem(Key.builder()
    .partitionValue("TENANT#T-01#ORDER#O-1024")
    .sortValue("META")
    .build());

if (current == null) {
    throw new IllegalStateException("Order item not found");
}
current.setStatus("SHIPPED");
table.updateItem(current);
~~~

Mẫu `read → change → update` có thể phù hợp nếu dùng `@DynamoDbVersionAttribute` và mọi writer đều tuân theo optimistic locking. Nhưng có **race condition** nếu ứng dụng bỏ version guard hoặc dùng raw update chỉ theo key. Cũng cần biết semantics của **null attributes** trên `updateItem`, được giải thích ở phần sau.

## 9. Query theo khóa và sort key: không phải Scan

### 9.1. Query base table trên một partition key

Giả sử base table chứa nhiều items có cùng PK nhưng SK khác nhau. Một query có khóa sẽ đọc những items thuộc partition key đó:

~~~java
import java.util.ArrayList;
import java.util.List;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;
import software.amazon.awssdk.enhanced.dynamodb.model.Page;

final class OrderPartitionReader {
    private final DynamoDbTable<OrderItem> table;

    OrderPartitionReader(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    List<OrderItem> firstPage(String pk) {
        var pages = table.query(r -> r
            .queryConditional(QueryConditional.keyEqualTo(k ->
                k.partitionValue(pk)))
            .limit(20));

        for (Page<OrderItem> page : pages) {
            return List.copyOf(page.items());
        }
        return List.of();
    }
}
~~~

**`limit(20)` ở DynamoDB Query là số items được đánh giá trong một request/page, không nhất thiết là 20 items sau FilterExpression hoặc giới hạn tổng của toàn bộ pages**. Mẫu ở trên **cố ý chỉ lấy trang đầu**; nếu API cần trang kế, phải trả cursor/`LastEvaluatedKey` phù hợp. Đừng đổi thành `pages.items().stream().toList()` nếu không muốn tải **toàn bộ kết quả**.

### 9.2. Sort key range và begins_with

Nếu table được thiết kế theo `PK=TENANT#...#ORDER#...` và SK đại diện timeline như `EVENT#2026-11-29T...`, có thể query các items theo prefix:

~~~java
var condition = QueryConditional.sortBeginsWith(k -> k
    .partitionValue("TENANT#T-01#ORDER#O-1024")
    .sortValue("EVENT#"));

var pages = table.query(r -> r
    .queryConditional(condition)
    .scanIndexForward(false)
    .limit(20));
~~~

Ví dụ này thuộc **query shape có nhiều items với cùng PK**, không phải bảng `OrdersRead` chỉ có `SK=META`. Nếu thực tế table chỉ lưu item META, `EVENT#...` sẽ không có dữ liệu. **Mapper không tự sinh các sort-key records**; table design phải tương ứng với những truy vấn cần phục vụ.

### 9.3. Query hay Scan?

| Query | Scan |
|---|---|
| Cần partition key (trừ các khả năng index/biểu thức đặc thù) | Đọc/duyệt qua nhiều items trên bảng/index |
| Có thể dùng sort-key equality/range | FilterExpression không làm Scan thành lookup theo key |
| Thường hiệu quả cho request nghiệp vụ nếu key thiết kế đúng | Phù hợp hơn cho backfill, diagnostics, export có ngân sách |
| Có pages/`LastEvaluatedKey` | Cũng có pages/`LastEvaluatedKey` |
| Truy vấn một customer qua GSI phù hợp | Quét mọi đơn rồi lọc customer là anti-pattern nóng |

**FilterExpression được áp dụng sau khi DynamoDB đã đọc/evaluate items**, không giảm RCU tương ứng với một key lookup tốt. Nếu query thường xuyên lọc theo field ngoài khóa, cân nhắc thêm GSI hoặc mô hình hóa item khác.

## 10. GSI với Enhanced Client: mapper và physical index phải khớp

Với `OrderItem` đã khai báo annotations `@DynamoDbSecondaryPartitionKey(indexNames="gsi1")` và `@DynamoDbSecondarySortKey`, đọc đơn theo customer:

~~~java
import java.util.List;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;
import software.amazon.awssdk.enhanced.dynamodb.model.Page;

final class OrdersByCustomer {
    private final DynamoDbTable<OrderItem> orders;

    OrdersByCustomer(DynamoDbTable<OrderItem> orders) {
        this.orders = orders;
    }

    List<OrderItem> newestFirstPage(
        String tenantId, String customerId
    ) {
        String gsiPk = "TENANT#" + tenantId
            + "#CUSTOMER#" + customerId;

        var index = orders.index("gsi1");
        for (Page<OrderItem> page : index.query(r -> r
            .queryConditional(QueryConditional.keyEqualTo(k ->
                k.partitionValue(gsiPk)))
            .scanIndexForward(false)
            .limit(20))) {
            return List.copyOf(page.items());
        }
        return List.of();
    }
}
~~~

**Điều kiện vận hành:**

- AWS table phải có physical GSI tên `gsi1`, partition key `GSI1PK` và sort key `GSI1SK` đúng kiểu String.
- GSI chỉ chứa attributes được **project** vào index; nếu Java bean mong đọc các thuộc tính chưa được project, chúng có thể thiếu trong kết quả hoặc cần đọc lại base item. Projection type `ALL`/`INCLUDE`/`KEYS_ONLY` phải là quyết định có chủ đích.
- **GSI đọc eventual consistency**, không có tùy chọn strong read tương đương base table. Không gọi `consistentRead(true)` trên GSI để ép mới nhất; DynamoDB sẽ từ chối.
- `scanIndexForward(false)` đảo thứ tự trong **một GSI partition**; không tạo global order across customers.
- `limit(20)` là items evaluated cho **một page**, không đảm bảo đúng 20 kết quả sau filtering.

### 10.1. Sparse GSI là một lựa chọn thiết kế

Nếu một item không có `GSI1PK` hoặc `GSI1SK` cần thiết, nó có thể không xuất hiện trong index tương ứng. Điều này có ích cho sparse index (chỉ index các items cần query) nhưng cũng gây **mất bản ghi** nếu mapper/producer vô tình bỏ khóa GSI. Đưa việc kiểm tra các attributes bắt buộc của index vào validation và integration tests.

## 11. Ánh xạ class bất biến: @DynamoDbImmutable

Mutable bean đơn giản cho SDK nhưng domain code có thể muốn **object bất biến** để tránh bị sửa giữa các luồng. AWS Enhanced Client hỗ trợ `@DynamoDbImmutable(builder=...)` và `TableSchema.fromImmutableClass(...)`.

~~~java
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbImmutable;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSortKey;

@DynamoDbImmutable(builder = OrderSnapshot.Builder.class)
public final class OrderSnapshot {
    private final String pk;
    private final String sk;
    private final String status;

    private OrderSnapshot(Builder b) {
        this.pk = b.pk;
        this.sk = b.sk;
        this.status = b.status;
    }

    public static Builder builder() { return new Builder(); }

    @DynamoDbPartitionKey
    public String pk() { return pk; }

    @DynamoDbSortKey
    public String sk() { return sk; }

    public String status() { return status; }

    public static final class Builder {
        private String pk;
        private String sk;
        private String status;

        private Builder() {}

        public Builder pk(String v) { pk = v; return this; }
        public Builder sk(String v) { sk = v; return this; }
        public Builder status(String v) { status = v; return this; }
        public OrderSnapshot build() { return new OrderSnapshot(this); }
    }
}
~~~

~~~java
var immutableTable = enhanced.table(
    "OrderSnapshots",
    TableSchema.fromImmutableClass(OrderSnapshot.class)
);

OrderSnapshot snapshot = OrderSnapshot.builder()
    .pk("TENANT#T-01#ORDER#O-1024")
    .sk("META")
    .status("PAID")
    .build();

immutableTable.putItem(snapshot);
~~~

**Đây là một lớp `OrderSnapshot` và table demo riêng**; nó không dùng schema `OrderItem` đã có GSI/recordVersion. Trong một dự án thực cần chọn **một schema mapping nhất quán theo table/query**, không đổi class rồi âm thầm bỏ GSI/version attributes.

### 11.1. Các điều kiện của @DynamoDbImmutable

- Class có getters cho các thuộc tính cần map; builder có methods tương ứng **đúng tên và kiểu**.
- Builder có `build()` trả về immutable class và cách tạo builder được SDK tìm thấy (`public static builder()` hoặc public no-arg constructor của builder).
- Một method public không phải getter của DynamoDB và không thuộc `Object` nên được đánh dấu `@DynamoDbIgnore` khi cần; nếu không, schema scanner có thể diễn giải sai.
- Dùng `TableSchema.fromImmutableClass`, không dùng `fromBean` cho class không có setters.
- Với Lombok, annotation phải được đặt **trên getters được sinh ra**, không chỉ trên field theo thói quen JPA.

**Java `record` không tự động được hỗ trợ y hệt `@DynamoDbImmutable` nếu không có builder/map schema tương thích**. Nếu thích record cho domain, có thể tạo persistence bean/immutable DTO riêng và ánh xạ rõ giữa hai tầng, hoặc dùng `TableSchema` tĩnh/extension phù hợp.

## 12. StaticTableSchema: khai báo rõ không cần annotation/reflection

Khi dự án yêu cầu mapping thật tường minh, có thể định nghĩa schema bằng builder:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;
import software.amazon.awssdk.enhanced.dynamodb.mapper.StaticAttributeTags;
import software.amazon.awssdk.enhanced.dynamodb.mapper.StaticTableSchema;

final class StaticOrderSchemas {
    static final StaticTableSchema<OrderItem> SIMPLE =
        TableSchema.builder(OrderItem.class)
            .newItemSupplier(OrderItem::new)
            .addAttribute(String.class, a -> a
                .name("PK")
                .getter(OrderItem::getPk)
                .setter(OrderItem::setPk)
                .tags(StaticAttributeTags.primaryPartitionKey()))
            .addAttribute(String.class, a -> a
                .name("SK")
                .getter(OrderItem::getSk)
                .setter(OrderItem::setSk)
                .tags(StaticAttributeTags.primarySortKey()))
            .addAttribute(String.class, a -> a
                .name("status")
                .getter(OrderItem::getStatus)
                .setter(OrderItem::setStatus))
            .build();
}
~~~

**Schema `SIMPLE` ở đây cố ý chỉ có PK/SK/status để dạy builder API**; **không dùng nó thay `fromBean(OrderItem.class)` cho OrdersRead production** vì nó không map GSI, sourceVersion và recordVersion. Nếu dùng static schema thật, phải khai báo **đầy đủ** attributes cần lưu và index tags; version extension cần attribute tag phù hợp.

**Khi nào nên dùng static schema?** Khi muốn tránh suy đoán reflection/JavaBean conventions, muốn mapping giữa domain class và DynamoDB attributes rõ ràng, hoặc khi legacy class không thể sửa annotations. Đánh đổi là code dài và phải giữ schema builder đồng bộ với domain/schema migration.

## 13. AttributeConverter: khi Java type không có mapping phù hợp

DynamoDB lưu một tập attribute types giới hạn, còn Java có `UUID`, `Instant`, `BigDecimal`, `Money`, `EmailAddress`, `Enum`, `List<T>`... SDK có nhiều converters mặc định nhưng **không mọi domain value object đều được hiểu theo format bạn muốn**.

### 13.1. Dùng converter mặc định trước

| Kiểu dữ liệu Java | Cách xử lý thông dụng | Cảnh báo |
|---|---|---|
| `String` | DynamoDB `S` | Sort key string sắp theo byte/lexicographic, không tự theo số |
| `Long`/`Integer` | DynamoDB `N` | DynamoDB number không lưu như Java binary integer |
| `BigDecimal` | DynamoDB `N` theo converter phù hợp | Kiểm tra precision, scale, range |
| `Boolean` | DynamoDB `BOOL` | Phân biệt missing, false và DynamoDB NULL |
| `Instant` | Converter tương thích SDK | Format cần thống nhất, không tự suy sort theo thời gian |
| `List<T>`/`Map<K,V>` | DynamoDB `L`/`M` nếu converter hỗ trợ | Nested data lớn dễ vượt giới hạn item |
| `byte[]`/binary | DynamoDB `B` | Không nhúng blob lớn không giới hạn |
| `Enum`/value object | Converter mặc định hoặc custom | Tên enum/schema evolution cần versioning |

Dùng **wrapper types** cho properties tùy chọn. Với ``long`` primitive, một field thiếu có thể trở thành 0 khi hydrate theo logic model của Java, gây nhầm với giá trị thật.

### 13.2. Custom converter cho một domain type

Ví dụ domain có `OrderState`, muốn lưu như String chuẩn:

~~~java
enum OrderState { PENDING, PAID, CANCELLED }
~~~

~~~java
import software.amazon.awssdk.enhanced.dynamodb.AttributeConverter;
import software.amazon.awssdk.enhanced.dynamodb.AttributeValueType;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.enhanced.dynamodb.EnhancedType;

public final class OrderStateConverter
    implements AttributeConverter<OrderState> {

    @Override
    public AttributeValue transformFrom(OrderState value) {
        return AttributeValue.builder().s(value.name()).build();
    }

    @Override
    public OrderState transformTo(AttributeValue input) {
        return OrderState.valueOf(input.s());
    }

    @Override
    public EnhancedType<OrderState> type() {
        return EnhancedType.of(OrderState.class);
    }

    @Override
    public AttributeValueType attributeValueType() {
        return AttributeValueType.S;
    }
}
~~~

Gắn vào getter của model có property `OrderState state`:

~~~java
@DynamoDbConvertedBy(OrderStateConverter.class)
public OrderState getState() { return state; }
~~~

**Đoạn annotation là fragment**, cần import `software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbConvertedBy` và một JavaBean đầy đủ. Trong production, hãy định nghĩa behavior khi DynamoDB chứa trạng thái không biết (ví dụ enum mới từ phiên bản service khác), sai kiểu `N` thay vì `S`, null hoặc field missing; nếu không, `valueOf` sẽ ném exception và làm cả read path thất bại.

### 13.3. Đừng lưu secrets hoặc tùy ý deserialize object

AttributeConverter không tự mã hóa dữ liệu nhạy cảm, không xác thực JSON và không giải quyết authorization. Nếu dữ liệu cần encryption, IAM/KMS/crypto-at-rest/in-transit và chính sách tokenization phải thiết kế ở tầng phù hợp. Custom converter chỉ kiểm soát **biểu diễn kiểu**, không phải toàn bộ security.

## 14. Null, absent và partial update: nơi dễ làm mất dữ liệu

Một JavaBean có property `null` không mặc nhiên có nghĩa “giữ nguyên field trong DynamoDB”. AWS Enhanced Client có **semantics khác nhau** giữa `putItem`, `updateItem` và các chế độ `IgnoreNullsMode`.

Giả sử item đang có `status=PAID`, `sourceVersion=8`, `createdAt` và `customerNote`. Một developer tạo object mới chỉ có `PK`, `SK`, `status=SHIPPED` rồi gọi `table.updateItem(patch)`. Với hành vi **DEFAULT**, những mapped attributes trong object có `null` có thể tạo thao tác **REMOVE**, làm mất `customerNote` hoặc `createdAt` nếu chúng thuộc schema mapping. **Không thử partial update bằng object rỗng mà chưa xác nhận null behavior.**

### 14.1. Các chế độ update

| Chế độ | Null-valued top-level fields | Nested bean/map | Dùng khi |
|---|---|---|---|
| `IgnoreNullsMode.DEFAULT` | Null có thể thành REMOVE | Null nested cũng có thể remove | Cập nhật theo desired state đầy đủ |
| `IgnoreNullsMode.SCALAR_ONLY` | Bỏ qua null; update scalar non-null | Partial nested scalar khi map cha đã tồn tại | Patch một vài fields |
| `IgnoreNullsMode.MAPS_ONLY` | Bỏ qua null top-level | Có thể tạo/thay toàn bộ bean/map được cung cấp | Tạo/thay nested map |

Với nested path chưa tồn tại, `SCALAR_ONLY` có thể trả validation error do thiếu map cha; chọn mode theo **hợp đồng dữ liệu**. `IgnoreNullsMode` không tự thay thế conditional write, kiểm tra quyền hoặc source-version guard.

### 14.2. Ví dụ partial update có giới hạn

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.model.IgnoreNullsMode;

final class OrderStatusPatcher {
    private final DynamoDbTable<OrderItem> table;

    OrderStatusPatcher(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    OrderItem patchStatus(
        String pk, String nextStatus, long expectedRecordVersion
    ) {
        OrderItem patch = new OrderItem();
        patch.setPk(pk);
        patch.setSk("META");
        patch.setStatus(nextStatus);
        patch.setRecordVersion(expectedRecordVersion);

        return table.updateItem(r -> r
            .item(patch)
            .ignoreNullsMode(IgnoreNullsMode.SCALAR_ONLY));
    }
}
~~~

Ví dụ giả định `recordVersion` đã được đọc/xác nhận theo extension của SDK và item **đang tồn tại**. Nó minh họa partial update tránh xóa null scalar và optimistic version, **chưa kiểm tra business transition**, `sourceVersion` hay tenant authorization. Nếu update phải mang version nguồn, dùng một condition so sánh trong lệnh ghi nguyên tử.

### 14.3. Missing khác DynamoDB NULL

Ở low-level, DynamoDB `NULL` là một **attribute value type**; attribute **không tồn tại** là trường hợp khác. `attribute_exists(field)` kiểm tra hiện diện, không hỏi “giá trị Java có khác null”. Mapper đọc missing và explicit NULL đều có thể tạo `null` trong Java, khiến một phần semantics bị mất.

Nếu hợp đồng yêu cầu phân biệt **absent/null/empty string/empty collection**, dùng DTO/presence flag hoặc low-level `AttributeValue`/Enhanced Document API. Với optional numeric, dùng `Long` thay vì `long` để tránh nhầm missing với zero.

## 15. Conditional writes: kiểm tra và ghi trên server

Một lost-update race:

~~~text
Client A: GetItem -> sourceVersion=7
Client B: GetItem -> sourceVersion=7
Client A: UpdateItem status=PAID, sourceVersion=8
Client B: UpdateItem status=CANCELLED, sourceVersion=8
~~~

Nếu B ghi chỉ dựa trên key, trạng thái A có thể bị **ghi đè**. Cần điều kiện **được DynamoDB đánh giá cùng lệnh ghi**, không phải chỉ chạy `if (old.version == expected)` trong Java trước đó.

### 15.1. Low-level UpdateItem với sourceVersion guard

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemResponse;

final class GuardedOrderProjectionWriter {
    private final DynamoDbClient client;
    private final String table;

    GuardedOrderProjectionWriter(
        DynamoDbClient client, String table
    ) {
        this.client = client;
        this.table = table;
    }

    UpdateItemResponse applyIfNewer(
        String pk, String status, long incomingSourceVersion
    ) {
        return client.updateItem(UpdateItemRequest.builder()
            .tableName(table)
            .key(Map.of(
                "PK", AttributeValue.builder().s(pk).build(),
                "SK", AttributeValue.builder().s("META").build()
            ))
            .updateExpression(
                "SET #state = :state, #srcVer = :incoming"
            )
            .conditionExpression(
                "attribute_exists(PK) AND " +
                "(attribute_not_exists(#srcVer) OR " +
                "#srcVer < :incoming)"
            )
            .expressionAttributeNames(Map.of(
                "#state", "status",
                "#srcVer", "sourceVersion"
            ))
            .expressionAttributeValues(Map.of(
                ":state", AttributeValue.builder().s(status).build(),
                ":incoming", AttributeValue.builder()
                    .n(Long.toString(incomingSourceVersion)).build()
            ))
            .returnValues(ReturnValue.ALL_NEW)
            .build());
    }
}
~~~

**Ngữ nghĩa:** `attribute_exists(PK)` yêu cầu item đã có. Event mới chỉ được áp dụng nếu `sourceVersion` chưa tồn tại hoặc nhỏ hơn `incoming`; `status` và version được ghi **trong cùng một item update**. Khi v7 đến **sau v8**, condition từ chối; đó có thể là **STALE_EVENT**, không nhất thiết là lỗi hạ tầng. Hai writers cùng gửi v8 vào item đang v7 cũng không thể cùng áp dụng.

Nếu sourceVersion thiếu vì legacy data, cần migration/validation và chiến lược phân biệt record mới với record lỗi. Trường hợp caller nhận timeout, **không thể kết luận lệnh đã bị từ chối** nếu chưa có phản hồi.

### 15.2. ConditionalCheckFailedException có nghĩa gì?

~~~java
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;

try {
    writer.applyIfNewer(pk, "PAID", 8L);
} catch (ConditionalCheckFailedException conflict) {
    // Đọc lại/đối soát: event đã áp dụng?
    // Đã có version mới hơn? Item bị xóa?
}
~~~

`ConditionalCheckFailedException` là phản hồi **condition không thỏa**, không phải “thất bại mạng”. Với conditional create, nó có thể nghĩa item đã có; với source-version guard, có thể nghĩa version hiện tại mới hơn, bằng hoặc item thiếu. **Không retry y hệt vô hạn**, và không gộp tất cả tình huống vào 404.

## 16. @DynamoDbVersionAttribute: optimistic locking có kiểu

`@DynamoDbVersionAttribute` dùng **VersionedRecordExtension** của Enhanced Client theo dõi revision của item và tạo điều kiện ghi theo version:

~~~java
// Fragment trong @DynamoDbBean, annotation import từ
// software.amazon.awssdk.enhanced.dynamodb.extensions.annotations.
private Long recordVersion;

@DynamoDbVersionAttribute
public Long getRecordVersion() { return recordVersion; }
public void setRecordVersion(Long version) { recordVersion = version; }
~~~

Hai request cùng đọc `recordVersion`; khi request A ghi và version tăng, request B mang snapshot cũ bị từ chối bởi version check. Giá trị khởi tạo/tăng có thể cấu hình `startAt`/`incrementBy`; **xác nhận chính xác trên SDK version đang dùng** trước khi hardcode kỳ vọng “version đầu luôn 0” hoặc “luôn 1”.

### 16.1. Hai loại version không thay thế nhau

- `recordVersion`: CAS của **DynamoDB item**, khi dùng đường ghi có extension.
- `sourceVersion`: thứ tự/độ mới của **event nghiệp vụ** từ nguồn có thẩm quyền.

Một consumer đọc item v8 với `recordVersion` mới nhất vẫn có thể ghi **status của event v7** nếu chỉ kiểm tra recordVersion và bỏ qua sourceVersion. Vì thế **optimistic locking của SDK không thay được sourceVersion guard**.

### 16.2. Delete không tự an toàn vì có annotation

Ở SDK Java v2 Enhanced Client, version annotation **không tự thêm condition khi `deleteItem`**. Nếu chỉ cho xóa khi revision khớp, dùng `DeleteItemEnhancedRequest` có `conditionExpression`:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.Expression;
import software.amazon.awssdk.enhanced.dynamodb.Key;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

final class GuardedOrderDelete {
    private final DynamoDbTable<OrderItem> table;

    GuardedOrderDelete(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    void deleteIfVersion(String pk, long expected) {
        Expression guard = Expression.builder()
            .expression("recordVersion = :expected")
            .putExpressionValue(":expected", AttributeValue.builder()
                .n(Long.toString(expected)).build())
            .build();

        table.deleteItem(r -> r
            .key(Key.builder()
                .partitionValue(pk).sortValue("META").build())
            .conditionExpression(guard));
    }
}
~~~

Nếu item thiếu hoặc version khác, condition không thỏa; caller phải phân biệt theo domain. Xóa còn cần authorization, audit/retention. Một call `deleteItem(key)` đơn thuần **không** tự bảo vệ revision dù bean có annotation.

### 16.3. Custom extensions có thể vô hiệu hóa version handling

Khi cấu hình extensions tường minh cho Enhanced Client, các extensions mặc định có thể **không còn tự được nạp**. Nếu muốn dùng `VersionedRecordExtension` cùng custom extension, phải đưa nó vào danh sách theo tài liệu SDK. Mỗi lần đổi client configuration, hãy kiểm tra optimistic conflict bằng integration test.

## 17. DynamoDB transactions và ranh giới nhiều kho

Khi một use case cần cập nhật nhiều **items DynamoDB** theo kiểu all-or-nothing, dùng `TransactWriteItems` hoặc Enhanced `transactWriteItems` thay vì gửi nhiều `putItem` không liên quan rồi gọi đó là transaction.

~~~mermaid
flowchart LR
    C["Java Command"] --> T["TransactWriteItems (DynamoDB)"]
    T --> O[("Order item")]
    T --> E[("Outbox / command receipt item")]
    E --> P["Event relay"]
    P --> R[("Redis cache")]
    P --> M[("MongoDB projection")]
    P --> A[("Cassandra timeline")]
    P --> N[("Neo4j graph")]
~~~

**DynamoDB transactions chỉ atomic trong phạm vi DynamoDB**. Theo giới hạn API hiện hành, một transaction ghi có thể gồm tối đa **100 actions trên các items khác nhau** với tổng kích thước tối đa **4 MiB**, trong **cùng AWS account và Region**. Không đặt hai actions khác nhau trong cùng transaction nhằm cập nhật **cùng một item**; không có atomic commit xuyên Redis/MongoDB/Cassandra/Neo4j.

### 17.1. Ví dụ ghi hai items khác key trong một transaction

~~~java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.Put;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItem;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItemsRequest;

final class OrderTransactionExample {
    private final DynamoDbClient client;

    OrderTransactionExample(DynamoDbClient client) {
        this.client = client;
    }

    void createOrderAndOutbox(String tableName, String commandId) {
        String orderPk = "TENANT#T-01#ORDER#O-1024";

        Map<String, AttributeValue> order = Map.of(
            "PK", AttributeValue.builder().s(orderPk).build(),
            "SK", AttributeValue.builder().s("META").build(),
            "status", AttributeValue.builder().s("PENDING").build()
        );

        Map<String, AttributeValue> outbox = Map.of(
            "PK", AttributeValue.builder()
                .s("OUTBOX#" + commandId).build(),
            "SK", AttributeValue.builder().s("EVENT").build(),
            "eventType", AttributeValue.builder()
                .s("OrderCreated").build()
        );

        var orderPut = TransactWriteItem.builder()
            .put(Put.builder().tableName(tableName)
                .item(order)
                .conditionExpression("attribute_not_exists(PK)")
                .build())
            .build();

        var outboxPut = TransactWriteItem.builder()
            .put(Put.builder().tableName(tableName)
                .item(outbox)
                .conditionExpression("attribute_not_exists(PK)")
                .build())
            .build();

        client.transactWriteItems(
            TransactWriteItemsRequest.builder()
                .transactItems(List.of(orderPut, outboxPut))
                .clientRequestToken(commandId)
                .build()
        );
    }
}
~~~

`commandId` phải thỏa giới hạn định dạng/độ dài của **`ClientRequestToken`** (ví dụ UUID string) và **không đổi** khi retry cùng payload. DynamoDB TransactWriteItems hỗ trợ idempotency cho token trong **cửa sổ giới hạn** (theo tài liệu hiện hành: 10 phút), không phải deduplication vĩnh viễn. `OUTBOX#commandId` có unique key và condition giúp đối soát khi window kết thúc, nhưng cần một relay/reconciliation protocol để phát event bền và đúng thứ tự.

Đoạn code chưa cung cấp event lifecycle, authorization, sourceVersion hoặc tất cả key của production model; nó chứng minh **hai items khác key cùng commit trong DynamoDB**. Nếu owner đơn hàng là **MongoDB**, outbox phải nằm trong **transaction nguồn MongoDB**, không chuyển sang DynamoDB chỉ vì SDK có TransactWriteItems.

### 17.2. BatchWriteItem không phải transaction

`BatchWriteItem` gom nhiều puts/deletes và có thể trả `UnprocessedItems` cần retry. Nó **không** cung cấp atomic all-or-nothing như TransactWriteItems và không phải primitive CAS có điều kiện cho mọi item. Ghi bulk nhiều items không thay thế workflow/transaction có invariant nghiệp vụ.

## 18. Async Enhanced Client: Future cho item, Publisher cho pages

Nếu một API Java có nhiều I/O đồng thời và không muốn chiếm blocking threads, dùng `DynamoDbAsyncClient` cùng `DynamoDbEnhancedAsyncClient`.

~~~java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbAsyncClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedAsyncClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbAsyncTable;
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;

final class AsyncOrderTables implements AutoCloseable {
    private final DynamoDbAsyncClient lowLevel;
    private final DynamoDbAsyncTable<OrderItem> orders;

    AsyncOrderTables(Region region) {
        lowLevel = DynamoDbAsyncClient.builder()
            .region(region).build();

        var enhanced = DynamoDbEnhancedAsyncClient.builder()
            .dynamoDbClient(lowLevel).build();

        orders = enhanced.table(
            "OrdersRead",
            TableSchema.fromBean(OrderItem.class)
        );
    }

    DynamoDbAsyncTable<OrderItem> orders() {
        return orders;
    }

    @Override
    public void close() { lowLevel.close(); }
}
~~~

### 18.1. GetItem async trả CompletableFuture

~~~java
import java.util.concurrent.CompletableFuture;
import software.amazon.awssdk.enhanced.dynamodb.Key;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbAsyncTable;

final class AsyncOrderReader {
    private final DynamoDbAsyncTable<OrderItem> orders;

    AsyncOrderReader(DynamoDbAsyncTable<OrderItem> orders) {
        this.orders = orders;
    }

    CompletableFuture<OrderItem> get(
        String tenantId, String orderId
    ) {
        return orders.getItem(Key.builder()
            .partitionValue(
                "TENANT#" + tenantId + "#ORDER#" + orderId
            )
            .sortValue("META")
            .build());
    }
}
~~~

Lỗi được đưa vào **future completed exceptionally**. Không gọi `join()` ngay trong event loop rồi coi lời gọi vẫn non-blocking; dùng `thenApply`, `thenCompose` hoặc cầu nối reactive có backpressure. Với request/response cần mức đọc strong, kiểm tra request builder dành cho `getItem` chứ không tự suy async mặc định strong.

### 18.2. Query async trả PagePublisher

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbAsyncTable;
import software.amazon.awssdk.enhanced.dynamodb.model.PagePublisher;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;

final class AsyncOrderPages {
    private final DynamoDbAsyncTable<OrderItem> orders;

    AsyncOrderPages(DynamoDbAsyncTable<OrderItem> orders) {
        this.orders = orders;
    }

    PagePublisher<OrderItem> byPartition(String pk) {
        return orders.query(r -> r
            .queryConditional(QueryConditional.keyEqualTo(k ->
                k.partitionValue(pk)))
            .limit(20));
    }
}
~~~

`PagePublisher<T>` là **publisher của các pages**, không phải `CompletableFuture<List<T>>`. Subscriber có thể nhận từng page theo demand, nhưng việc đọc pages không tạo snapshot bất biến của table và **không có giới hạn tổng row** chỉ từ việc set request `limit`. Phải đặt limit/page budget, deadline, memory và concurrency ở adapter.

### 18.3. Async không tự giảm chi phí DynamoDB

Một client async có thể phát hàng nghìn requests dù có ít threads. Đặt giới hạn in-flight, quota theo tenant/use case, SDK retry budget, HTTP/client timeouts, metrics. Query/Scan đọc tới 1 MiB một page trên hàng trăm partitions vẫn tốn capacity dù không block Java thread.

## 19. Phân trang: LastEvaluatedKey là cursor, không phải offset

Mỗi DynamoDB `Query`/`Scan` xử lý tối đa **1 MiB dữ liệu** trong một page service response trước filtering, và có thể kết thúc sớm vì `Limit`. Khi còn dữ liệu, response có `LastEvaluatedKey` để request tiếp dùng `ExclusiveStartKey`.

~~~mermaid
sequenceDiagram
    participant API as Java Reader
    participant DDB as DynamoDB
    API->>DDB: Query PK=C-71, Limit=20
    DDB-->>API: Page 1, LastEvaluatedKey=K1
    API->>DDB: Query same predicate, ExclusiveStartKey=K1
    DDB-->>API: Page 2, LastEvaluatedKey=K2
    API->>DDB: Query same predicate, ExclusiveStartKey=K2
    DDB-->>API: Page 3, no next key
~~~

### 19.1. Vì sao Limit 20 không bảo đảm 20 kết quả?

Nếu `FilterExpression` chỉ giữ 2/20 items, response có thể có **2 items** và vẫn chứa `LastEvaluatedKey`. Ngay cả **0 items** cũng không chứng minh đã hết dữ liệu nếu còn next key. Ngược lại, nếu API không có filter và item nhỏ, limit thường tương ứng số item tối đa đánh giá, nhưng một page vẫn có thể kết thúc sớm vì kích thước response.

### 19.2. Dùng cursor với Enhanced Client

~~~java
import java.util.Map;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.model.Page;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

record OrderPage(
    java.util.List<OrderItem> items,
    Map<String, AttributeValue> nextKey
) {}

final class OrderPageReader {
    private final DynamoDbTable<OrderItem> table;

    OrderPageReader(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    OrderPage readOnePage(
        String partitionKey,
        Map<String, AttributeValue> startKey,
        int maxEvaluated
    ) {
        if (maxEvaluated < 1 || maxEvaluated > 100) {
            throw new IllegalArgumentException("Bad page size");
        }

        var pages = table.query(r -> {
            r.queryConditional(QueryConditional.keyEqualTo(k ->
                k.partitionValue(partitionKey)));
            r.limit(maxEvaluated);
            if (startKey != null && !startKey.isEmpty()) {
                r.exclusiveStartKey(startKey);
            }
        });

        for (Page<OrderItem> page : pages) {
            return new OrderPage(
                java.util.List.copyOf(page.items()),
                page.lastEvaluatedKey()
            );
        }
        return new OrderPage(java.util.List.of(), Map.of());
    }
}
~~~

**Đoạn code chỉ lấy một page** bằng cách return ngay từ iterator, không vô tình auto-fetch mọi trang. Với HTTP API, không gửi thẳng Map AttributeValue/raw cursor cho người dùng chưa tin cậy; dùng **signed/opaque continuation token** ràng buộc table/index/query/tenant/permission và có hạn dùng. Request trang kế phải giữ **cùng query shape**; đừng dùng `LastEvaluatedKey` của GSI A để đọc base table hoặc tenant B.

### 19.3. Pagination không phải snapshot cố định

Giữa các pages, items có thể được thêm/sửa/xóa; một cursor không tự khóa tập kết quả. Nếu nghiệp vụ cần snapshot báo cáo chính xác theo thời điểm, phải thiết kế watermark/snapshot key hoặc export pipeline riêng, không suy page 1 và 2 thuộc cùng một transaction read.

## 20. Strong reads, GSI, Global Tables và cách hiểu freshness

| Phạm vi | Consistency có thể chọn | Cảnh báo |
|---|---|---|
| Base table `GetItem`/`Query`/`Scan` | Eventual mặc định; tùy chọn strong | Strong có chi phí, không phải transaction xuyên item |
| LSI | Có thể eventual hoặc strong | Index/local capacity có giới hạn riêng |
| GSI | **Eventual only** | Không cố đặt `consistentRead(true)` trên GSI |
| DynamoDB Streams | Eventual | Không phải API read-after-write giao dịch của client |
| Global Tables MREC | Replication giữa Regions **eventual**, conflict theo last-writer-wins | Optimistic locking local không tự là global CAS |
| Global Tables MRSC khi triển khai hỗ trợ | Có cơ chế strong consistency liên vùng với giới hạn/topology riêng | Không suy mọi global table đều dùng MRSC |

**Quan trọng:** tài liệu DynamoDB mới phân biệt **MREC** và **MRSC** cho Global Tables. Không dùng câu khẳng định đơn giản “mọi global table luôn eventual” hoặc “mọi region đều đọc strong” mà không kiểm tra mode/Region/config triển khai.

### 20.1. GSI query trả empty có phải customer chưa có đơn?

Không nhất thiết: item vừa được ghi vào base table có thể chưa được phản ánh trong GSI. API đọc một customer “ngay sau order create” cần policy: đọc base item nếu biết orderId, trả pending khi index chưa bắt kịp, hoặc chấp nhận eventual consistency. `@DynamoDbBean` không thể thay đổi bản chất replication/index freshness.

## 21. TTL, item size và dữ liệu lồng nhau

DynamoDB có TTL dựa trên **một number attribute chứa Unix epoch seconds**, được cấu hình ở phía table. Việc item “đã hết hạn” **không có nghĩa bị xóa ngay tức thì**; quá trình xóa TTL là bất đồng bộ. API cần kiểm tra thời hạn ngay trong Java/domain nếu bắt buộc ngăn đọc/cung cấp dữ liệu đã hết hiệu lực.

~~~java
import java.time.Instant;

long expireAt = Instant.now().plusSeconds(3600).getEpochSecond();
// Truyền expireAt vào mapped attribute TTL kiểu Long.
~~~

Không lưu epoch **milliseconds** vào TTL seconds field. Nếu muốn dọn cache summary theo TTL, cần hiểu cache role, ứng xử với item còn tồn tại sau hạn và eventual deletion của GSI/Streams.

DynamoDB có giới hạn **400 KiB mỗi item**, nên không nhúng toàn bộ binary/document/timeline không giới hạn vào một item. Một POJO có `List<LineItem>` tăng theo thời gian vẫn có thể vượt giới hạn này dù mapper encode được. Với payload lớn, cân nhắc S3 reference hoặc chia entities/read models theo access pattern, có bảo mật và consistency phù hợp.

## 22. Xử lý lỗi AWS SDK: phân biệt condition, throttle và unknown outcome

AWS SDK 2.x có nhóm **service exceptions** và **client-side exceptions**. Khi mapper, network hoặc database báo lỗi, tuyệt đối không bắt tất cả `RuntimeException` rồi trả `null` như thể item không tồn tại.

| Tình huống | Tín hiệu thường gặp | Cách hiểu |
|---|---|---|
| `GetItem` đúng key, không có item | `null` (Enhanced) hoặc response thiếu item (low-level) | Có thể thực sự không có tại read path/consistency được chọn |
| Conditional write không thỏa | `ConditionalCheckFailedException` | Conflict/stale/missing phụ thuộc condition; không tự retry y hệt |
| Request bị throttled | `ProvisionedThroughputExceededException`/`ThrottlingException` hay service error tương ứng | Capacity/quota/hot partition; bounded backoff |
| Table/index không tồn tại hoặc sai Region | `ResourceNotFoundException` | Configuration/rollout error, không phải “order 404” |
| Validation sai key/expression/type/item size | `ValidationException` hoặc DynamoDB service exception | Lỗi lập trình/schema/dữ liệu |
| Transaction bị hủy | `TransactionCanceledException`, cancellation reasons khi có | Phân loại conflict/capacity/validation |
| DNS, TLS, connect timeout, client shutdown | `SdkClientException` và nguyên nhân liên quan | Lỗi client/network; write có thể unknown outcome |
| Future hoàn thành lỗi | `CompletionException` / `ExecutionException` wrapper | Xem `getCause()` trước khi map |
| Item đọc được nhưng converter báo lỗi | Mapping/codec exception | Schema evolution/invalid stored data, không phải cache miss |

### 22.1. Một lớp phân loại tối thiểu

~~~java
import software.amazon.awssdk.core.exception.SdkClientException;
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;
import software.amazon.awssdk.services.dynamodb.model.DynamoDbException;

final class DynamoErrors {
    enum Kind {
        CONDITION_NOT_MET,
        RETRYABLE_SERVICE_FAILURE,
        UNKNOWN_OUTCOME_OR_CLIENT_FAILURE
    }

    static Kind classify(RuntimeException failure) {
        if (failure instanceof ConditionalCheckFailedException) {
            return Kind.CONDITION_NOT_MET;
        }
        if (failure instanceof DynamoDbException serviceFailure) {
            if (serviceFailure.isThrottlingException() ||
                serviceFailure.statusCode() >= 500) {
                return Kind.RETRYABLE_SERVICE_FAILURE;
            }
        }
        if (failure instanceof SdkClientException) {
            return Kind.UNKNOWN_OUTCOME_OR_CLIENT_FAILURE;
        }
        throw failure; // Lỗi mapping/validation khác, không mask.
    }
}
~~~

Mẫu chỉ để minh họa **nhóm lỗi**, chưa thay cho error taxonomy hoàn chỉnh. Trong code thật, riêng `SdkClientException` có thể phát sinh **trước khi gửi** hoặc **sau khi request đã gửi**: không phải mọi client failure đều là unknown commit, nhưng **không có bằng chứng chưa gửi** thì đối với write có thể phải xử lý như unknown outcome. Với async, unwrap `CompletionException` trước khi gọi classifier và giữ request/trace metadata có kiểm soát.

### 22.2. Đừng biến ConditionFailed thành một mã duy nhất

Giả sử event mới `v8` đã cập nhật item, nhưng response của call đầu bị mất. Retry v8 có thể nhận `ConditionalCheckFailedException` vì item **đã là v8**. Đó không nhất thiết là thất bại nghiệp vụ. Adapter cần tra cứu **sourceVersion + eventId/commandId + payload contract** để xác nhận lệnh của chính mình đã thực hiện, hoặc có writer khác thắng.

## 23. Retry, idempotency và timeout sau write

~~~mermaid
sequenceDiagram
    participant A as Java caller
    participant D as DynamoDB
    A->>D: UpdateItem nếu sourceVersion < 8
    D->>D: Commit status=PAID, sourceVersion=8
    D--xA: ACK lost / timeout
    Note over A: UNKNOWN_OUTCOME
    A->>D: Retry cùng v8
    D-->>A: ConditionalCheckFailed
    Note over A: Phải tra cứu/đối soát, không kết luận writer khác thắng
~~~

Một số lệnh có **idempotent effect** khi gửi lặp (ví dụ đặt cùng key cùng value, với caveats về TTL/version/concurrency); các lệnh khác như cộng counter, tạo event ID mới, thanh toán hoặc ghi side effect khác **không idempotent**.

### 23.1. Ma trận retry

| Operation | Có thể retry mù không? | Nguyên nhân |
|---|---|---|
| `GetItem` / query theo key | Có thể retry bounded với lỗi tạm thời | Không có side effect ghi, nhưng tốn deadline/capacity |
| `PutItem` create-if-absent với key ổn định | Có thể đối soát/retry có điều kiện | Lần đầu có thể đã tạo và lần sau trả condition failure |
| `UpdateItem` cùng expected sourceVersion | Không retry vô hạn | Lần trước có thể áp dụng thành công và giờ condition false |
| `ADD counter` | Không khi cần đếm đúng | Lặp có thể tăng hai lần |
| `TransactWriteItems` cùng `ClientRequestToken`/payload | SDK hỗ trợ idempotency trong cửa sổ xác định | Sau window cần receipt/bảo vệ domain khác |
| Batch write unprocessed items | Retry **chỉ UnprocessedItems** với backoff | Không coi toàn batch là all-or-nothing |
| DynamoDB Streams projection consumer | Cần eventId/record key và dedup | Event có thể giao lại hoặc tới trễ |

### 23.2. Quy tắc một command nghiệp vụ

1. Tạo **commandId/eventId** trước lần gọi đầu, giữ nguyên khi retry.
2. Chọn business identity và item key **không đổi** khi gửi lại.
3. Dùng server-side conditions/receipt/transaction bảo vệ side effect.
4. Khi không biết outcome, tra cứu nguồn/receipt trước khi tự quyết định tạo lại.
5. Retry có **deadline, max attempts, exponential backoff + jitter** và không đánh sập downstream khi bị throttle.
6. Bất kỳ policy 5xx/connection timeout nào cũng phải phân biệt **đọc** với **ghi**.

SDK có retry strategy/standard/adaptive modes và có thể tự thử lại một số lỗi. Ứng dụng cần biết **driver đã retry bao nhiêu lần** trước khi thêm một vòng retry ở tầng service; nhiều lớp retry chồng nhau tạo retry storm và tăng WCU/RCU.

## 24. Chọn API ánh xạ theo loại dữ liệu và change workflow

| Tình huống | Ánh xạ đề xuất | Không nên mặc định |
|---|---|---|
| Read model Order có schema khá ổn định | `@DynamoDbBean` + `DynamoDbTable<OrderItem>` | `Map<String,Object>` và tự cast ở mọi endpoint |
| Domain cần immutable snapshot | `@DynamoDbImmutable` hoặc domain record + persistence mapper | Để mutable bean dùng chung qua threads |
| Legacy model không thể thêm annotations | `StaticTableSchema` | Sửa domain cho phù hợp reflection bằng mọi giá |
| Field linh hoạt hoặc JSON documents | `EnhancedDocument`/`DocumentTableSchema` hoặc low-level | JavaBean với hàng chục field không rõ type |
| Điều kiện ghi/update phức tạp | Low-level `DynamoDbClient.updateItem` hoặc enhanced request có condition | Read-then-write thiếu server-side CAS |
| Event ingestion async | `DynamoDbEnhancedAsyncClient` và bounded concurrency | `join()` trong WebFlux event loop |
| Tích hợp service đa ngôn ngữ | Tên attributes/converter/version/schema công khai | Java serialization riêng không có hợp đồng |
| Cần truy vấn theo customer và thời gian | GSI hoặc denormalized key pattern phù hợp | Scan toàn table rồi filter |
| Nhiều attributes tùy chọn/nested | Schema có presence strategy và `IgnoreNullsMode` cụ thể | `updateItem(new SparseBean)` mặc định |
| Viết nhiều items atomic trong DynamoDB | `TransactWriteItems`/enhanced transaction | `BatchWriteItem` như một transaction |

### 24.1. EnhancedDocument cho schema linh hoạt

`EnhancedDocument` cùng `DocumentTableSchema` cho phép thao tác items có attributes **không phải một JavaBean cố định** trong Enhanced API. Nó hữu ích khi mỗi item chứa payload với tập fields thay đổi hoặc khi cần đọc/ghi JSON-like document. Tuy nhiên:

- Phải định nghĩa **primary/index key schema** tường minh.
- Vẫn có giới hạn item 400 KiB, partition hot spots và chi phí index.
- Không tự xác thực business schema, PII, enum hay payload hợp lệ.
- Query constraints giống DynamoDB thông thường, không trở thành MongoDB aggregation engine.

Nếu domain thực tế ổn định, typed bean/immutable mapping giúp phát hiện lỗi sớm hơn trong Java và có đường migration rõ.

### 24.2. Đừng để DynamoDB schema rò vào domain model

Một `OrderCommandPort` ở application có thể trả:

~~~java
record OrderSummary(
    String orderId,
    String status,
    long sourceVersion
) {}

interface OrderReadPort {
    java.util.Optional<OrderSummary> getSummary(
        String tenantId, String orderId
    );
}
~~~

Infrastructure adapter dùng `DynamoDbTable<OrderItem>`, map `PK`/`SK`/GSI projection sang `OrderSummary`; domain/application không cần biết `AttributeValue`, `QueryConditional` hay `ConditionalCheckFailedException`. Một port riêng cho write có thể biểu diễn `APPLIED`, `CONFLICT`, `STALE_EVENT`, `UNKNOWN_OUTCOME` với error mapping rõ.

## 25. IAM, Regions, local testing và secrets

### 25.1. IAM least privilege cho đúng tables/indexes

Chỉ cấp những actions thực sự cần, ví dụ `dynamodb:GetItem`/`Query` cho reader, `PutItem`/`UpdateItem` cho writer, và các permissions cần thiết cho GSI hoặc transaction. **Không cấp `dynamodb:*` trên mọi table** chỉ để demo chạy được. Dùng IAM policy conditions/leading keys và thiết kế multi-tenant isolation khi phù hợp, bên cạnh authorization ở Java.

Credentials trong production nên đến từ **IAM roles/temporary credentials** (ECS/EKS/EC2/Lambda theo môi trường) chứ không hardcode. SDK dùng HTTPS/TLS tới AWS; không tắt chứng chỉ. Đừng log request body đầy đủ nếu chứa customer data, access keys, token hoặc PII.

### 25.2. DynamoDB Local cho integration tests

Khi dùng **DynamoDB Local** hoặc một test endpoint tương thích, có thể chỉ định endpoint:

~~~java
import java.net.URI;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

// Chỉ trong integration test/sandbox local:
try (DynamoDbClient local = DynamoDbClient.builder()
    .endpointOverride(URI.create("http://localhost:8000"))
    .region(Region.US_EAST_1)
    .credentialsProvider(StaticCredentialsProvider.create(
        AwsBasicCredentials.create("dummy", "dummy")))
    .build()) {
    // Tạo bảng test và kiểm tra CRUD/mapping tại đây.
}
~~~

**Không đưa dummy credentials, HTTP local endpoint hoặc `endpointOverride` test vào production configuration**. DynamoDB Local hỗ trợ nhiều luồng kiểm thử functional nhanh, nhưng **không thay thế hoàn toàn kiểm thử AWS thật** cho IAM, throttling thực, billing/capacity, Global Tables, GSI propagation timings, Streams và infrastructure permissions.

### 25.3. Deployment phải tạo physical table/index trước

`TableSchema.fromBean` chỉ biết cấu trúc **mapping Java**, không đảm bảo table đã có. Dùng IaC (CloudFormation/CDK/Terraform theo quy trình) tạo base keys, GSI, TTL, capacity mode, encryption, alarms và backup/restore. Một pipeline deploy đổi annotation GSI mà chưa tạo/index ACTIVE có thể làm query thất bại hoặc đọc thiếu.

## 26. Capacity, hot partition và chi phí của typed mapping

Ánh xạ có kiểu **không thay đổi các quy luật throughput/partitioning** của DynamoDB. Một API dùng `DynamoDbEnhancedClient` với JavaBean tốt vẫn có thể gây chi phí lớn nếu Query thiếu sort-key bound, filter nhiều, Scan hoặc truy cập một partition key quá nóng.

### 26.1. Các nguồn chi phí

- **Đọc:** RCU theo kích thước đọc, consistency và các điều kiện của service; filter sau đọc không tự làm rẻ như key lookup.
- **Ghi:** WCU theo item size, loại transaction và các index/streams cần cập nhật.
- **GSI:** lưu bản chiếu thêm dữ liệu, có write amplification và capacity/độ trễ riêng.
- **TTL/Streams:** vòng đời và xử lý downstream không miễn phí về vận hành.
- **Async concurrency:** giảm blocked threads nhưng có thể **tăng số requests** và gây throttling nếu không admission control.
- **Large payload:** ảnh hưởng latency, item limit và network bytes.

### 26.2. Một query budget gợi ý

~~~text
Endpoint: GET /customers/{customerId}/orders?limit=20
Access path: GSI gsi1 on GSI1PK / GSI1SK
Tenant predicate: in GSI1PK
Sort: GSI1SK descending (scanIndexForward=false)
Page size: bounded, with cursor
Consistency: eventual (GSI only)
Maximum evaluated items/pages per request: explicit
Timeout + retries: bounded by HTTP deadline
No Scan in hot path
Metrics: consumed capacity, p95/p99, throttling, next-key rate
~~~

Đây là **số liệu cần cấu hình và đo**, không phải benchmark đã chạy. Nếu customer có hàng trăm nghìn đơn, `Query` theo GSI1PK vẫn cần pagination và item size budget; không tải toàn bộ bằng `stream().flatMap(...).toList()` trong mỗi request.

### 26.3. Hot key và GSI hot spots

Một customer rất nóng, một tenant có workload lệch hoặc một GSI partition key duy nhất cho tất cả events của ngày có thể gây **hot partition**. Cân nhắc key bucketing/sharding có kiểm soát nếu workload đòi hỏi và chấp nhận fan-out khi đọc. Đo p95/p99 theo query shape, throttled requests, consumed capacity, GSI lag và shard distribution thay vì chỉ tăng HTTP thread count.

## 27. Kiểm thử mapping và lỗi thật, không chỉ mock Java

Mock `DynamoDbTable<OrderItem>` có thể chứng minh Java gọi `getItem`, nhưng **không kiểm chứng** converter, annotation key, condition expression hoặc GSI thật. Cần integration tests trên DynamoDB Local/test endpoint cho functional flows, và test AWS sandbox có kiểm soát cho hành vi cloud-specific.

### 27.1. Ví dụ JUnit với optimistic locking

~~~java
import java.util.UUID;
import org.junit.jupiter.api.Test;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.Key;
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;

import static org.junit.jupiter.api.Assertions.*;

class DynamoOrderOptimisticLockingIT {
    private DynamoDbTable<OrderItem> table; // Inject từ fixture.

    @Test
    void staleBeanCannotOverwriteNewerUpdate() {
        String pk = "TEST#ORDER#" + UUID.randomUUID();
        Key key = Key.builder()
            .partitionValue(pk).sortValue("META").build();

        try {
            OrderItem created = new OrderItem();
            created.setPk(pk);
            created.setSk("META");
            created.setStatus("PENDING");
            created.setSourceVersion(1L);
            table.putItem(created);

            OrderItem a = table.getItem(key);
            OrderItem b = table.getItem(key);
            assertNotNull(a);
            assertNotNull(b);

            a.setStatus("PAID");
            table.updateItem(a);

            b.setStatus("CANCELLED");
            assertThrows(
                ConditionalCheckFailedException.class,
                () -> table.updateItem(b)
            );

            assertEquals("PAID", table.getItem(key).getStatus());
        } finally {
            table.deleteItem(key);
        }
    }
}
~~~

**Đây là test skeleton chưa chạy**: phải tạo table có composite PK, mapper và VersionedRecordExtension đúng phiên bản; chọn test item/Region độc lập, teardown và fixture. Test cho thấy **một snapshot stale bị từ chối**, không chứng minh service tự chống được event v7 đến sau v8. Test version nguồn và race của conditional UpdateItem phải có ca riêng.

Lưu ý `table.deleteItem(key)` trong `finally` chỉ là cleanup fixture, **không phải cách xóa theo revision được khuyến nghị trong production**.

### 27.2. Test thuộc tính null và nested update

Để tránh sự cố xóa dữ liệu:

1. Insert item đầy đủ gồm `status`, `createdAt` và `customerNote`.
2. Tạo sparse bean chỉ có `PK`, `SK`, `status`.
3. Thử `updateItem` mặc định trong sandbox và xác minh các thuộc tính null được xử lý theo semantics thực tế.
4. Tạo lại dữ liệu, thử `ignoreNullsMode(SCALAR_ONLY)` và kiểm tra những thuộc tính không gửi vẫn còn.
5. Với nested map chưa tồn tại, thử `SCALAR_ONLY` để thấy failure, sau đó tạo map bằng `MAPS_ONLY` khi phù hợp.
6. Thử attribute có `NULL` explicit và missing; ghi nhận mapper có giữ được khác biệt không.

**Không thực hiện test mang tính phá hủy trên production.** Mọi thay đổi `IgnoreNullsMode` đều có thể tác động lớn đến dữ liệu hiện có.

### 27.3. Ma trận kiểm thử tối thiểu

| Bài test | Điều cần chứng minh |
|---|---|
| `TableSchema.fromBean` với OrderItem | PK/SK là đúng `PK`/`SK`, không phải `pk`/`sk` |
| GSI annotations | Đúng `GSI1PK`/`GSI1SK` và tên index `gsi1` |
| Immutable mapping | Builder hydrate lại dữ liệu đúng kiểu |
| Static schema | Phân biệt schema demo thiếu fields với schema đầy đủ |
| `Instant`/`BigDecimal` converters | Round-trip và format không đổi theo JVM timezone |
| Custom enum converter | Enum mới/giá trị không biết được phân loại rõ |
| Low-level `N` vs `S` | Không lẫn Number và String |
| `GetItem` item missing | Không bị coi thành lỗi network |
| Create-if-absent lần hai | Nhận `ConditionalCheckFailedException` |
| 2 snapshots cùng recordVersion | Snapshot stale không ghi đè |
| Raw update bỏ qua recordVersion | Chứng minh nguy cơ phá cơ chế mapper version |
| Event v8 rồi v7 | Conditional sourceVersion guard ngăn ghi lùi |
| Delete không condition | Chứng minh không được bảo vệ bởi version annotation |
| Delete có condition | Từ chối stale revision |
| Sparse bean DEFAULT vs SCALAR_ONLY | Không vô tình mất thông tin |
| Nested map mới với SCALAR_ONLY | Phân loại lỗi document path |
| Query base key vs Scan | Query đúng partition; Scan có chi phí khác |
| GSI query ngay sau base write | Không mặc định strong read / có thể lag |
| Pagination có filter trả 0 item + next key | Không coi đó là kết thúc |
| Async `getItem` và `query` | Future khác PagePublisher |
| Transaction hai items | All-or-nothing, condition conflict có rollback |
| Transaction cùng ClientRequestToken | Retry trong cửa sổ idempotency không nhân hiệu ứng |
| Timeout sau write có thể commit | Cơ chế reconciliation đúng |
| DynamoDB Local vs AWS sandbox | Biết giới hạn test local và AWS-specific behavior |

### 27.4. Test tải và chi phí cần dữ liệu đại diện

Không test chỉ 10 items rồi kết luận hot partition hoặc GSI luôn nhanh. Chuẩn bị mix truy vấn, item size, tenant distribution và pagination đại diện; quan sát:

- `SuccessfulRequestLatency`, end-to-end HTTP p95/p99.
- `ConsumedReadCapacityUnits` / `ConsumedWriteCapacityUnits` hay số đo tương đương.
- `ThrottledRequests`, system errors, SDK retry attempts.
- GSI read latency và độ trễ/thiếu kết quả khi vừa ghi base table.
- Số pages/item bytes được xử lý theo request.
- Connection pool wait, JVM heap, in-flight async operations.

Tên chỉ số cụ thể tùy CloudWatch/SDK metrics và cấu hình exporter. Không đưa raw orderId/customerId/PII làm metric labels; log có correlation ID và redaction.

## 28. Bài tập thực hành: chọn mapper cho Order Service

**Bối cảnh:** dịch vụ Java quản lý đơn trong MongoDB, Redis là cache ngắn hạn, Cassandra lưu timeline và Neo4j lưu quan hệ. Một nhóm tính năng mới dùng DynamoDB để lưu read model tìm đơn theo khách; nó nhận sự kiện qua outbox và cần chịu **at-least-once delivery**. Một số API cần đọc theo orderId; số khác liệt kê 20 đơn mới nhất của customer.

### Bài A — Chọn SDK và dependency

1. Nêu khác nhau giữa `DynamoDbClient`, `DynamoDbAsyncClient` và hai Enhanced clients.
2. Viết Gradle dependencies sử dụng AWS SDK BOM; giải thích vì sao không nên trộn SDK v1 `DynamoDBMapper` với v2 một cách vô thức.
3. Thiết kế client singleton có Region và default credentials provider chain; không hardcode access key.
4. Khi nào một tính năng raw migration thích hợp dùng `AttributeValue` hơn một JavaBean cố định?

### Bài B — Mapping OrderItem

Cho:

~~~json
{
  "PK": "TENANT#T-01#ORDER#O-42",
  "SK": "META",
  "status": "PAID",
  "sourceVersion": 8,
  "GSI1PK": "TENANT#T-01#CUSTOMER#C-71",
  "GSI1SK": "CREATED#2026-11-29T09:00:00Z#ORDER#O-42"
}
~~~

**Yêu cầu:**

- Viết `@DynamoDbBean` với đúng primary key/GSI annotations.
- Viết `TableSchema.fromBean` và `DynamoDbTable<OrderItem>`.
- Tạo `@DynamoDbImmutable` có builder cho một snapshot đơn giản; nêu vì sao không thể dùng `fromBean` y hệt.
- Chỉ ra cách `sourceVersion` và `recordVersion` có ý nghĩa khác nhau.

### Bài C — Query và GSI

1. Viết `GetItem` theo `PK+SK`.
2. Viết `Query` trên `gsi1` cho customer C-71, `scanIndexForward(false)`, `limit(20)`.
3. Khi GSI trả 0 hàng ngay sau khi có order mới ở base table, có được trả 404 chắc chắn không?
4. Vì sao `FilterExpression customerId=?` trên `Scan` không thay thế GSI?
5. Thiết kế continuation token khi trả nhiều pages; token phải gắn với quyền/tenant/query như thế nào?

### Bài D — Null và kiểu dữ liệu

Một item đang có `customerNote`; PATCH chỉ gửi status. Khi mapping một bean mới không set `customerNote`, `updateItem` sẽ làm gì theo chế độ mặc định? Hãy lựa chọn `IgnoreNullsMode.SCALAR_ONLY` hoặc `MAPS_ONLY` và giải thích trường hợp nested map chưa tồn tại.

Với enum `OrderState`, viết `AttributeConverter` lưu DynamoDB `S`. Nếu server chứa giá trị `RETURNED` nhưng Java enum chưa biết, adapter phải làm gì để không tự diễn giải nó thành PENDING?

### Bài E — Concurrency và replay

Hai consumers nhận event `OrderPaid v8` cùng lúc. Một consumer gửi lệnh, DynamoDB commit nhưng ACK mất. Consumer còn lại thử ghi v8; sau đó event v7 đến trễ.

**Yêu cầu:**

1. Viết `UpdateItem` có `attribute_exists(PK)` và `sourceVersion < :incoming`.
2. Phân biệt `ConditionalCheckFailedException` với request timeout.
3. Nêu cách dùng eventId/receipt để phân biệt “đã apply chính event này” với “event cũ bị superseded”.
4. Giải thích tại sao chỉ dùng `@DynamoDbVersionAttribute` không ngăn event v7 đến sau v8 khi writer đã tải phiên bản mới.

### Bài F — Transaction, async và monitoring

- Viết `TransactWriteItems` tạo hai items khác khóa: order và outbox receipt.
- Giải thích ClientRequestToken và giới hạn idempotency time window.
- So sánh `BatchWriteItem` với transaction.
- Viết async `getItem` trả `CompletableFuture<OrderItem>` và async query trả `PagePublisher<OrderItem>`.
- Đề xuất concurrency budget, p99/RCU/WCU/GSI lag metrics và cách xử lý throttling không gây retry storm.

### Bài G — Chọn mapper theo chính sách domain

Chọn một trong **mutable bean**, **immutable class**, **static schema**, **EnhancedDocument** hoặc **low-level** cho:

- Profile có nhiều field tùy chọn và schema thường xuyên đổi.
- Ledger event cần ID và payload typed, bất biến.
- Read model đơn có PK/SK/GSI và nhiều API Java đọc.
- Một công cụ migrate attribute types `String→Number`.
- Một endpoint UPDATE cần condition expression, partial fields và sourceVersion guard.

Giải thích ưu/nhược **theo operation**, không chọn một công cụ duy nhất cho mọi trường hợp.

### Hướng giải tham khảo

- **A:** SDK v2 + BOM, client dùng chung, role/credentials chain; Enhanced cho schema rõ, low-level cho dynamic/control.
- **B:** `PK/SK` là attributes thật, mapping getter phải khớp; GSI annotations không tự tạo index; version nguồn khác version internal.
- **C:** Query key/GSI thay Scan; `LastEvaluatedKey` để phân trang; GSI eventual-only, không trả 404 từ stale result khi cần freshness mạnh.
- **D:** Update mặc định có thể remove null mapped fields; `SCALAR_ONLY` bỏ qua scalar null; nested map mới có caveat. Unknown enum phải fail/đi theo migration policy, không tự quy về PENDING.
- **E:** Server-side conditional write và event receipt; condition fail sau timeout có thể do chính lần đầu đã thành công; không lùi sourceVersion.
- **F:** DynamoDB transaction atomic trong cùng account/Region; `BatchWriteItem` không atomic toàn bộ; async có publisher và cần concurrency limit.
- **G:** Mỗi loại ánh xạ có phạm vi đúng, được chọn dựa trên schema stability, kiểm soát update, hiệu năng và khả năng test.

## 29. Checklist trước khi đưa adapter DynamoDB lên production

1. **Ownership:** DynamoDB là nguồn có thẩm quyền hay projection từ MongoDB/service khác?
2. **SDK:** dùng AWS SDK for Java 2.x, BOM thống nhất, không nhầm `DynamoDBMapper` v1?
3. **Client lifecycle:** `DynamoDbClient`/`DynamoDbAsyncClient` được tạo dùng chung và close đúng lúc?
4. **Region/credentials:** dùng region đúng, default provider chain/IAM roles, không hardcode secret?
5. **Access patterns:** đã có danh sách GetItem/Query/Scan/GSI và tần suất thực tế?
6. **Keys:** base PK/SK và GSI attributes có format ổn định, tenant scope và chống hot partition?
7. **Infrastructure:** AWS table, index, TTL, capacity mode được tạo/triển khai trước mapper?
8. **Mapping:** biết tại sao chọn bean, immutable, static schema, document hoặc low-level?
9. **Bean conventions:** annotations nằm trên getter và có no-arg constructor/setters?
10. **Immutable conventions:** builder/getter matching và `TableSchema.fromImmutableClass` đúng?
11. **Static schema:** có khai báo đầy đủ attributes, GSI tags và version tags, không vô tình bỏ field?
12. **Converter:** `Instant`, `BigDecimal`, enum/domain values có round-trip đúng, xử lý unknown value?
13. **Null semantics:** partial updates có `IgnoreNullsMode`/presence strategy được test?
14. **Put semantics:** create/replace/upsert được phân biệt rõ, không ghi đè item từ snapshot stale?
15. **Conditional write:** server-side CAS/source-version guard có được dùng cho invariant?
16. **Version:** `recordVersion` không bị nhầm với `sourceVersion`; raw writers cùng tuân thủ contract?
17. **Delete:** có condition khi caller cần expectedVersion; không dựa vào annotation tự bảo vệ delete?
18. **Transactions:** dùng TransactWriteItems cho atomic multi-item trong DynamoDB, không gọi batch là transaction?
19. **Idempotency:** commandId/eventId ổn định qua retry, receipt sau cửa sổ token?
20. **Consistency:** hiểu base strong option, GSI eventual, Global Tables MREC/MRSC mode thật?
21. **Pagination:** `LastEvaluatedKey`, Limit/items-evaluated, signed cursor, max pages/bytes?
22. **Async:** biết Future khác PagePublisher, không `join` trong event loop, có bounded concurrency?
23. **Capacity:** đo RCU/WCU, item size, GSI projection/write amplification và hot keys?
24. **TTL:** lưu epoch seconds, biết deletion async, logic có check expiredAt khi cần?
25. **Errors:** phân biệt NOT_FOUND, condition-failed, validation, throttle, network timeout và UNKNOWN_OUTCOME?
26. **Retries:** bounded backoff/jitter/deadline, không retry side effect không idempotent?
27. **IAM/security:** least privilege, PII/log redaction, encryption/TLS và tenant authorization?
28. **Tests:** đã kiểm thử DynamoDB Local và AWS sandbox cho behaviors khác nhau?
29. **Observability:** p95/p99, SDK retries, throttling, consumed capacity, GSI lag và error taxonomy?
30. **Deployment:** có schema/index rollout, migration, backfill, reconciliation và rollback plan?

## 30. Ghi nhớ

**AWS SDK for Java 2.x cung cấp hai tầng truy cập DynamoDB:** low-level `DynamoDbClient`/`DynamoDbAsyncClient` làm việc với `AttributeValue` và DynamoDB expressions; **Enhanced Client** ánh xạ kiểu Java qua `TableSchema` và `DynamoDbTable<T>`, có bản đồng bộ lẫn bất đồng bộ. **Không có một mapper phù hợp mọi tình huống**: chọn theo schema stability, control cần thiết và hợp đồng dữ liệu.

Với dữ liệu có cấu trúc, dùng **`@DynamoDbBean`**, **`@DynamoDbImmutable`** hoặc **`StaticTableSchema`** nhất quán với PK/SK/GSI thật. Với dynamic document, chọn `EnhancedDocument` hoặc low-level. Luôn kiểm soát **null/update semantics**, converter, optimistic version, và điều kiện **kiểm tra cùng lệnh ghi trên server** để tránh lost update hoặc event đến sai thứ tự.

**Mapping có kiểu không sửa được data model hoặc consistency sai.** DynamoDB Query chỉ hiệu quả khi truy cập đúng key/index; GSI có thể trễ, pagination không tự là snapshot, transaction có phạm vi DynamoDB và timeout sau ghi không chứng minh lệnh chưa được áp dụng. Trong hệ nhiều kho, đặt business invariant ở đúng nguồn, truyền eventId/sourceVersion qua outbox và thiết kế projection idempotent có đối soát.

### Tài liệu tham khảo chính thức

- [AWS SDK for Java 2.x — Working with DynamoDB / choose client](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/examples-dynamodb.html)
- [AWS SDK for Java 2.x — DynamoDB Enhanced Client](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/dynamodb-enhanced-client.html)
- [AWS SDK for Java 2.x — Enhanced Client get started](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-getting-started.html)
- [AWS SDK for Java 2.x — Enhanced Client basics, null updates](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use.html)
- [AWS SDK for Java 2.x — Immutable class mapping](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use-immut.html)
- [AWS SDK for Java 2.x — Attribute conversion](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-adv-features-conversion.html)
- [AWS SDK for Java 2.x — Advanced nested bean/map updates](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-adv-features-nested.html)
- [AWS SDK for Java 2.x — VersionedRecordExtension and extensions](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-extensions.html)
- [AWS SDK for Java 2.x — Async Enhanced Client](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-async.html)
- [AWS SDK for Java 2.x — Query/scan pagination](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use-multirecord.html)
- [AWS SDK for Java 2.x — Transaction operations](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use-multiop-trans.html)
- [Amazon DynamoDB — Read consistency and Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html)
- [Amazon DynamoDB — Transactions: how it works](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
- [AWS SDK for Java 2.x — Mapping API changes from v1](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-mapping.html)
