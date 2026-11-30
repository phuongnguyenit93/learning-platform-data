# Giới hạn hỗ trợ đọc nhất quán theo loại tài nguyên

## 1. Vì sao `ConsistentRead=true` không phải công tắc dùng được ở mọi nơi?

Một ứng dụng Java vừa ghi đơn hàng `O-101` vào Amazon DynamoDB và ngay sau đó cần hiển thị trạng thái mới nhất. Người phát triển biết đến tùy chọn `ConsistentRead=true` nên định bật nó ở mọi truy vấn. Cách làm đó không đúng: **DynamoDB chỉ hỗ trợ strongly consistent reads trên những loại tài nguyên và thao tác nhất định**. Một truy vấn qua global secondary index (GSI) không thể biến thành strong read bằng cách bật flag; DynamoDB Streams cũng chỉ cung cấp eventual consistency.

Bài **“Giới hạn hỗ trợ đọc nhất quán theo loại tài nguyên”** thuộc chương **DynamoDB**, trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách Java truy cập các kho NoSQL kiểu document, key-value, wide-column và graph, bao gồm MongoDB, Redis, Cassandra, Neo4j, cùng những quyết định về consistency, transactions, indexes, scaling và lỗi. DynamoDB là ví dụ bổ sung đặc biệt hữu ích vì tính nhất quán phụ thuộc rất rõ vào **table, local secondary index (LSI), global secondary index (GSI), Streams và chế độ global tables**.

**Mục tiêu của bài:**

1. Phân biệt **eventually consistent read**, **strongly consistent read**, **transactional read**, **replication giữa các Region** và **snapshot**.
2. Xác định khi nào `ConsistentRead=true` hợp lệ ở table/LSI, và vì sao bị từ chối ở GSI.
3. Hiểu DynamoDB Streams, DAX cache và global tables không mặc nhiên có cùng bảo đảm đọc.
4. Viết AWS SDK for Java 2.x cho `GetItem`, `Query`, `Scan`, `BatchGetItem` và `TransactGetItems` đúng contract.
5. Thiết kế đọc ngay sau ghi, đối soát GSI trễ, và giao tiếp đa Region mà không kết luận sai.
6. Phân biệt **strong read trên từng item/page** với **snapshot nhất quán của nhiều items hoặc nhiều pages**.
7. Đo read capacity, latency, throttling và thử nghiệm những trường hợp cập nhật đồng thời.

Một nguyên tắc quan trọng: **yêu cầu nghiệp vụ về độ mới phải được diễn đạt trước khi chọn API và loại tài nguyên**. Không phải cứ chọn strong read cho tất cả là tốt hơn; một số kiểu truy vấn không hỗ trợ, và kiểu có hỗ trợ cũng có trade-off về latency, capacity hoặc phạm vi bảo đảm.

## 2. Các thuật ngữ nhất quán cần dùng chính xác

| Thuật ngữ | Câu hỏi mà nó trả lời | Không đồng nghĩa với |
| --- | --- | --- |
| Eventually consistent read | Sau khi ghi thành công, một lần đọc có thể tạm thấy phiên bản cũ nhưng dữ liệu sẽ hội tụ | Dữ liệu luôn cũ hoặc luôn sai |
| Strongly consistent read | Đọc trên tài nguyên hỗ trợ phản ánh những ghi đã hoàn tất trước khi đọc theo phạm vi bảo đảm | Snapshot xuyên nhiều request, nhiều Region MREC hoặc GSI |
| Read-your-writes | Caller có nhìn thấy ghi của mình ở đường đọc kế tiếp? | Bảo đảm có sẵn trên mọi index/cache |
| Read-committed isolation | Không đọc trạng thái của một transactional write cuối cùng bị rollback | Snapshot cô lập khỏi mọi ghi đến sau |
| Serializable transaction read | Một tập thao tác thuộc transaction có quan hệ tuần tự hóa theo contract | Mọi lệnh Query/Scan nhiều trang được snapshot |
| Replication lag | Bản sao/index/Region cập nhật chậm hơn nguồn bao lâu | Lỗi syntax hay không tìm thấy item vĩnh viễn |
| Snapshot consistency | Nhiều phần tử được quan sát như ở cùng một trạng thái logic | Bật `ConsistentRead` trên `Scan` |
| Durability | Ghi đã được bảo vệ thế nào trước sự cố? | Tùy chọn strong read |

Ví dụ timeline:

```text
t0: PutItem(order O-101, status=PAID) thành công trên base table.
t1: GetItem base table, ConsistentRead=true => phiên bản PAID.
t2: Query GSI theo status=PAID => có thể chưa thấy O-101.
t3: Sau khi GSI cập nhật, Query theo status=PAID => thấy O-101.
```

Hai request `t1` và `t2` không mâu thuẫn: chúng đọc **hai cấu trúc có consistency contract khác nhau**. Khi đọc base table qua primary key, DynamoDB có đường đọc mạnh; GSI là một cấu trúc chỉ mục riêng được duy trì bất đồng bộ.

### 2.1. Strong consistency là bảo đảm đọc, không phải isolation tùy ý

Một `GetItem` strong read thành công có thể trả trạng thái mới nhất tại thời điểm đọc hợp lệ. Nhưng ngay sau khi response được tạo, một writer khác có thể cập nhật item; giá trị đọc không bị khóa cho toàn bộ thời gian xử lý của ứng dụng.

Nếu luồng nghiệp vụ cần “chỉ xác nhận đơn nếu status vẫn là PENDING”, một strong read rồi `PutItem` không điều kiện **vẫn có race**. Cần `ConditionExpression`, optimistic versioning hoặc `TransactWriteItems` theo bất biến.

### 2.2. Nhất quán khác khả năng tìm đúng item

Một item mới được ghi base table có thể chưa xuất hiện trong GSI; strong `GetItem` chỉ giúp khi ứng dụng đã **biết primary key**. Nếu UI cần “tìm toàn bộ đơn có status PAID” ngay lập tức, đọc mạnh từng item mà GSI đã trả **không thể tìm những item mà GSI chưa liệt kê**. Đây là giới hạn về **tính đầy đủ của tập kết quả**, không chỉ độ mới của thuộc tính một item.

## 3. Ma trận hỗ trợ theo tài nguyên DynamoDB

Bảng dưới tóm tắt những lựa chọn phổ biến; phần global tables có chế độ MREC/MRSC được phân tích riêng vì khác biệt lớn.

| Tài nguyên hoặc đường đọc | Eventually consistent | Strongly consistent | Ghi chú |
| --- | --- | --- | --- |
| **Base table** qua `GetItem` | Có, mặc định | Có, `ConsistentRead=true` | Theo key của table |
| **Base table** qua `Query` | Có, mặc định | Có | Kết quả nhiều items không là snapshot nhiều request |
| **Base table** qua `Scan` | Có, mặc định | Có | Strong scan **không có snapshot isolation** |
| **Local secondary index (LSI)** qua `Query`/`Scan` | Có | Có | Cùng partition key với table; được định nghĩa lúc tạo table |
| **Global secondary index (GSI)** qua `Query`/`Scan` | Có | **Không** | Bật `ConsistentRead=true` sẽ bị từ chối |
| **DynamoDB Streams** | Có | **Không** | Phản ánh thay đổi không đồng bộ; không dùng như strong read |
| **`BatchGetItem`** trên table keys | Có theo từng table request | Có qua `KeysAndAttributes.ConsistentRead` | Không là snapshot nguyên tử của cả batch |
| **`TransactGetItems`** trên table keys | Không có flag `ConsistentRead` | Atomic/serializable theo transaction contract | Không truy vấn trực tiếp index; có giới hạn và ngoại lệ trên MRSC |
| **DAX item/query cache** | Có thể trả dữ liệu cache eventual | Không có strong consistency từ cache | Strong read được chuyển tới DynamoDB, không cache response |
| **MREC global table replica** | Có; giữa Region là eventual | Có trên base table ở Region đọc, **không bảo đảm mới nhất từ ghi Region khác** | Replication cross-Region bất đồng bộ |
| **MRSC global table replica** | Có | Có trên base table qua các Region được cấu hình MRSC | Replication đồng bộ; MRSC không hỗ trợ LSI/TTL/transactions |
| **GSI của global table** | Có | **Không** | MRSC không nâng GSI thành strong read |

**Quy tắc vận hành:** phải xác định **đường đọc thật** đi qua table, index, stream, cache hay replica nào. Một DTO tên `OrderView` không cho biết nó đến từ bảng mạnh, GSI eventual hay DAX cache.

### 3.1. Quyết định nhanh

```mermaid
flowchart TD
    R[Use case cần dữ liệu mới nhất?] -->|Không, chấp nhận trễ| E[Eventual read nếu phù hợp]
    R -->|Có| K{Đã biết primary key?}
    K -->|Có| T[Strong GetItem trên base table]
    K -->|Không| Q{Có query trên table/LSI?}
    Q -->|Có| S[Strong Query theo key pattern]
    Q -->|Chỉ GSI| G[Không có strong GSI Query]
    G --> D[Thay read model/keys hoặc chấp nhận lag, đối soát]
    T --> M{Có đọc xuyên Region?}
    S --> M
    M -->|MREC| L[Không hứa mới nhất từ Region khác]
    M -->|MRSC được cấu hình| H[Strong read xuyên Region trên table, xét giới hạn MRSC]
```

Nhánh quyết định trên là **gợi ý kiến trúc**. Với giao dịch nhiều items, cần xem `TransactGetItems` hoặc thiết kế điều kiện ghi, không ghép những strong reads riêng lẻ rồi tự gọi đó là transaction.

## 4. Schema ví dụ: bảng đơn hàng, LSI và GSI

Ứng dụng Java quản lý đơn đặt hàng đa tenant. Đường đọc:

- Tra cứu **một đơn** theo `(tenantId, orderId)` ngay sau thao tác thanh toán.
- Liệt kê các đơn của tenant theo `createdAt`.
- Liệt kê các đơn có `status=PAID` bằng một chỉ mục khác.
- Đọc sự kiện thay đổi để cập nhật projection sang MongoDB/Neo4j hoặc cache Redis.

Mô hình logic:

```text
Table: Orders
  PK: tenantId (S)
  SK: orderId  (S)
  Attributes: createdAtEpoch (N), status (S),
              statusPk (S), version (N), totalAmount (N)

LSI: CreatedAtByTenant
  PK: tenantId (S)    [giống base table]
  SK: createdAtEpoch (N)
  Projection: theo nhu cầu

GSI: StatusByTenant
  PK: statusPk (S)    [ví dụ "TENANT#SHOP-A#STATUS#PAID"]
  SK: createdAtEpoch (N)
  Projection: chỉ các field cần hiển thị
```

LSI và GSI đều tạo đường đọc khác primary key của table nhưng **khác contract consistency**. LSI được gắn với partition key table và có thể đọc mạnh; GSI có partition key riêng, phục vụ read pattern rộng hơn nhưng **chỉ eventual**.

### 4.1. LSI phải được thiết kế khi tạo bảng

Một LSI:
- Có partition key giống base table.
- Có sort key thay thế.
- Thường cần xác định tại thời điểm **tạo table**; không thể thêm tùy ý như một GSI vào bảng đã vận hành.
- Có hạn chế về kích thước item collection theo partition key và các quy tắc projection.
- Có thể yêu cầu đọc thêm từ base table cho attributes không được project khi `Query` trên LSI, ảnh hưởng chi phí/latency.

Vì vậy không nên nói “khi cần strong query theo status thì chỉ việc thêm LSI” nếu bảng đã tồn tại hoặc read pattern không phù hợp cùng partition key.

### 4.2. GSI có phạm vi khóa khác và propagation lag

Một GSI:
- Có thể sử dụng partition/sort key khác base table.
- Được duy trì sau các thay đổi ở base table, **có độ trễ propagation**.
- Chỉ chứa những thuộc tính được project theo cấu hình.
- Không cho gọi `Query` với `ConsistentRead=true`.
- Có thể là **sparse index**: item thiếu thuộc tính khóa GSI sẽ không xuất hiện trong index.

Nếu đơn vừa chuyển PENDING → PAID, `StatusByTenant` có thể trong một thời gian ngắn chưa phản ánh việc rời tập PENDING hoặc vào tập PAID. Không dùng GSI như một nguồn read-your-writes khi bất biến nghiệp vụ cần sự xuất hiện tức thì.

### 4.3. Mô hình khóa không tự bảo vệ tenant

`statusPk` có thể mã hóa tenant và status để query chọn lọc, nhưng ứng dụng vẫn phải:
- Lấy tenant từ principal đã xác thực.
- Không tin tenantId trong request body/cursor.
- Xác minh IAM/key access policy và các lớp phân quyền khác.
- Tránh trả dữ liệu tenant B khi query chứa key do người dùng sửa.
- Cân nhắc hotspot khi một tenant/status có lượng lớn writes.

Chọn một GSI chỉ vì tính thuận tiện không được phép làm hỏng quyền truy cập hoặc throughput partition.

## 5. `GetItem` trên base table: nơi phù hợp cho read-after-write

AWS SDK for Java 2.x sử dụng các request/response immutable qua builder. Ví dụ:

```java
import java.util.Map;
import java.util.Optional;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

final class StrongOrderLookup {
    private final DynamoDbClient dynamo;
    private final String tableName;

    StrongOrderLookup(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    Optional<Map<String, AttributeValue>> getAfterWrite(
        String authenticatedTenantId,
        String orderId
    ) {
        GetItemRequest request = GetItemRequest.builder()
            .tableName(tableName)
            .key(Map.of(
                "tenantId", AttributeValue.fromS(authenticatedTenantId),
                "orderId", AttributeValue.fromS(orderId)
            ))
            .consistentRead(true)
            .build();

        GetItemResponse response = dynamo.getItem(request);

        if (!response.hasItem() || response.item().isEmpty()) {
            return Optional.empty();
        }
        return Optional.of(response.item());
    }
}
```

`consistentRead(true)` yêu cầu strong read **trên table**, với key của table. Từng request thành công có thể dùng để đọc cập nhật đã commit theo contract, nhưng không làm một cache hoặc index bên ngoài tự mới theo.

`Optional.empty()` chỉ đúng khi **đọc thành công** và không có item. Nếu service bị throttling, lỗi IAM, timeout hoặc AWS endpoint lỗi, SDK ném exception: **không chuyển tất cả thành empty**.

### 5.1. Dùng phiên bản item để bảo vệ bất biến ghi

Nếu muốn xác nhận trạng thái từ PENDING sang PAID chỉ khi version còn 7, thực hiện **conditional update** hoặc transaction, không dùng `GetItem` rồi ghi đè vô điều kiện:

```text
Thread A: strong read order version=7, status=PENDING
Thread B: update status=CANCELLED, version=8
Thread A: blind PutItem(status=PAID)       <-- có thể ghi đè trạng thái mới
```

Đường ghi nên kiểm tra `version = 7 AND status = PENDING` ở server. Strong read không thay optimistic concurrency control.

### 5.2. Không dùng “thấy nil sau ghi” để suy transaction rollback

Khi code đọc qua **DAX**, **GSI**, **MREC Region khác** hoặc một read model cập nhật bất đồng bộ, việc chưa nhìn thấy đơn không chứng minh lệnh ghi trước đó đã thất bại. Khi write request bị timeout, outcome có thể chưa xác định; cần operation ID/đối soát tại base table hoặc transaction receipt phù hợp, không tự thực hiện lại side effect thanh toán.

## 6. `Query` trên table: có thể yêu cầu strong consistency

DynamoDB `Query` không phải SQL `SELECT ... WHERE` tùy ý. Nó thường yêu cầu **điều kiện partition key**, có thể thêm sort-key predicate và filter sau khi đọc. Query base table có thể đặt `ConsistentRead=true`.

```java
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

final class TableQueryExample {
    static QueryResponse queryTenant(
        DynamoDbClient client,
        String tableName,
        String authenticatedTenantId
    ) {
        QueryRequest request = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression("tenantId = :tenant")
            .expressionAttributeValues(Map.of(
                ":tenant",
                AttributeValue.fromS(authenticatedTenantId)
            ))
            .consistentRead(true)
            .limit(30)
            .build();

        return client.query(request);
    }
}
```

Đây là một **Query trên base table**, nên strong mode hợp lệ. Nó đọc các item theo primary key layout của table; không tự hỗ trợ sort theo `createdAt` nếu sort key table là `orderId`.

### 6.1. Strong `Query` vẫn có giới hạn trang

Một `Query` chỉ trả tối đa lượng dữ liệu theo giới hạn response DynamoDB (thường 1 MB) hoặc `Limit` theo các quy tắc của API. Nếu response có `LastEvaluatedKey`, cần gửi nó dưới `ExclusiveStartKey` ở request kế tiếp.

**Điểm cần nhớ:** `ConsistentRead=true` áp dụng cho từng request/đợt đọc được thực thi, không khóa toàn bộ tập kết quả xuyên nhiều lần gọi. Writer có thể sửa item giữa trang 1 và trang 2; kết quả toàn bộ pages **không tự là snapshot**.

### 6.2. `FilterExpression` không giúp DynamoDB tiết kiệm toàn bộ chi phí đọc

Nếu query dùng `FilterExpression` để chỉ lấy PAID trong một tenant, DynamoDB vẫn đọc các item ứng viên theo key condition trước khi lọc. `Limit` áp dụng lên số item được đánh giá theo semantics, nên response có thể trả ít hàng hoặc **0 hàng nhưng vẫn có `LastEvaluatedKey`**.

Nếu sản phẩm cần đọc theo status thường xuyên, xem lại khóa/index; nhưng nếu dùng GSI để giải quyết filter thì phải chấp nhận rằng GSI chỉ eventual.

## 7. LSI: strong `Query` khi cùng partition key

Với LSI `CreatedAtByTenant` được tạo cùng table, một query có thể lấy những đơn theo timestamp:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

final class LsiStrongQuery {
    static QueryResponse recentOrders(
        DynamoDbClient client,
        String tableName,
        String tenantId,
        long fromEpoch,
        long toEpoch
    ) {
        QueryRequest request = QueryRequest.builder()
            .tableName(tableName)
            .indexName("CreatedAtByTenant")
            .keyConditionExpression(
                "tenantId = :tenant AND " +
                "createdAtEpoch BETWEEN :from AND :to"
            )
            .expressionAttributeValues(Map.of(
                ":tenant", AttributeValue.fromS(tenantId),
                ":from", AttributeValue.fromN(Long.toString(fromEpoch)),
                ":to", AttributeValue.fromN(Long.toString(toEpoch))
            ))
            .consistentRead(true)
            .scanIndexForward(false)
            .limit(30)
            .build();

        return client.query(request);
    }
}
```

Khác GSI, **LSI hỗ trợ `ConsistentRead=true`**. Nhưng vì LSI chung partition key với table, nó không giải quyết mọi truy vấn toàn hệ thống. Khi projection thiếu field, DynamoDB có thể fetch từ base table cho LSI; đo `ConsumedCapacity` và latency.

### 7.1. Không phải table nào cũng tạo được LSI lúc này

Nếu `Orders` đã tồn tại và chưa có `CreatedAtByTenant`, không thể mặc định thêm LSI mà không migrate/recreate table theo chiến lược được phê duyệt. Cần đánh giá tạo table/read model mới, thay khóa, hoặc dùng GSI với contract eventual.

Nếu triển khai là **MRSC global table**, LSI hiện **không được hỗ trợ** trong mode này; không copy thiết kế LSI của single-Region sang MRSC mà bỏ qua giới hạn mode.

## 8. GSI: bật strong read là lỗi, không phải một cách tăng chất lượng

Một truy vấn hợp lệ trên GSI `StatusByTenant`:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

final class GsiEventualQuery {
    static QueryResponse paidOrders(
        DynamoDbClient client,
        String tableName,
        String authenticatedTenantId
    ) {
        String pk =
            "TENANT#" + authenticatedTenantId + "#STATUS#PAID";

        QueryRequest request = QueryRequest.builder()
            .tableName(tableName)
            .indexName("StatusByTenant")
            .keyConditionExpression("statusPk = :pk")
            .expressionAttributeValues(Map.of(
                ":pk", AttributeValue.fromS(pk)
            ))
            // False is intentional. GSI supports eventual reads only.
            .consistentRead(false)
            .limit(30)
            .build();

        return client.query(request);
    }
}
```

Nếu chuyển dòng cuối thành `.consistentRead(true)` cho GSI, DynamoDB từ chối request (ví dụ `ValidationException` vì GSI không hỗ trợ strongly consistent reads). Không được catch exception rồi âm thầm chạy eventual nhưng vẫn gắn nhãn endpoint “read latest”.

### 8.1. Tình huống GSI trễ sau khi đổi trạng thái

```text
t0: Orders[SHOP-A, O-101].status = PENDING
    GSI StatusByTenant chứa O-101 dưới STATUS#PENDING

t1: UpdateItem thành công:
    status = PAID, statusPk = TENANT#SHOP-A#STATUS#PAID

t2: Strong GetItem từ table => PAID
    Query GSI STATUS#PAID => có thể chưa có O-101
    Query GSI STATUS#PENDING => có thể còn O-101

t3: GSI propagation hoàn tất
    Query GSI STATUS#PAID => thấy O-101
```

Nếu người dùng vừa thao tác “Thanh toán thành công” và màn hình liệt kê PAID qua GSI chưa thấy đơn, đó **có thể là propagation lag**, không phải ghi thất bại. Tùy yêu cầu UX, có thể trả kết quả ghi/primary key từ response thanh toán và đọc lại **base table mạnh** cho đơn vừa thay đổi.

### 8.2. Read base table từng item không sửa được sự thiếu item ở GSI

Một cách thường được đề xuất:

1. Query GSI để lấy primary keys.
2. `BatchGetItem` hoặc `GetItem` mạnh từng key trên table.
3. Trả dữ liệu mới nhất của những items tìm được.

Cách này có thể cập nhật field cho **các keys mà GSI đã liệt kê**, và kiểm tra lại predicate để bỏ những item đã rời tập. Nhưng nó **không tìm được item mới chưa xuất hiện trong GSI**. Do vậy không bảo đảm completeness của một danh sách status PAID.

Muốn một tập “tất cả đơn PAID ngay lập tức” phải đổi **read model/partition key** hoặc thiết kế transactionally maintained lookup items có cùng nguồn bảo đảm, thay vì chỉ bật `ConsistentRead` sau GSI.

### 8.3. Cân nhắc thiết kế bảng thay vì ép GSI thành strong

Các lựa chọn tùy nghiệp vụ:

- **Đã biết key:** đọc base table mạnh.
- **Query trên cùng partition:** thiết kế table sort key hoặc LSI lúc tạo bảng, nếu phù hợp.
- **Mẫu đọc theo status phải mạnh:** duy trì **lookup items** trong cùng table bằng `TransactWriteItems` và thiết kế key/query phù hợp, kiểm tra chi phí/transaction constraints.
- **Chấp nhận eventual:** dùng GSI, trả trạng thái sync/pending hoặc hiển thị item vừa thao tác dựa trên kết quả strong read từ base.
- **Dashboard/báo cáo:** dùng projection được cập nhật bất đồng bộ với watermark và hợp đồng độ trễ.

Một transaction ghi đồng thời đơn và lookup item có thể bảo vệ tính nguyên tử của **những item trong transaction**; nhưng nếu client sau đó query GSI của lookup item thì vẫn gặp eventual GSI. Phải query đúng base-table key pattern hỗ trợ strongly consistent read nếu đó là mục tiêu.

## 9. DynamoDB Streams: thứ tự sự kiện không phải mạnh cho đọc trạng thái hiện tại

DynamoDB Streams ghi nhận thay đổi của items, phục vụ event consumers, cache invalidation và read model synchronization. Nhưng đọc từ Stream là **eventual**, không có `ConsistentRead=true` để buộc event vừa ghi xuất hiện tức thì.

Luồng ví dụ:

```mermaid
sequenceDiagram
    participant API as Java API
    participant T as DynamoDB Orders
    participant S as DynamoDB Streams
    participant C as Consumer
    participant N as Neo4j projection
    API->>T: UpdateItem(O-101, status PAID)
    T-->>API: Write succeeded
    Note over S: Stream record may arrive later
    S-->>C: Event for O-101
    C->>N: Update graph/read model
    N-->>C: Stored
```

`UpdateItem` đã thành công không có nghĩa consumer đã nhận event hoặc graph projection đã cập nhật. Nếu một API khác đọc Neo4j ngay sau ghi DynamoDB, có thể thấy trạng thái cũ; vấn đề là **độ trễ pipeline**, không giải quyết được bằng `ConsistentRead` trên DynamoDB base table của consumer mà không thay workflow.

### 9.1. Dùng stream consumer đúng contract

- Ghi nhận event ID/sequence và xử lý idempotent khi retry hoặc delivery lặp.
- Theo dõi iterator age/lag và lỗi consumer.
- Xác định retention của Streams và khả năng replay/khôi phục.
- Không lấy sự xuất hiện của event để suy rằng mọi GSI, cache và global Region đã hội tụ.
- Tránh yêu cầu sự kiện đến đồng bộ như một phần của HTTP response nếu pipeline không có bảo đảm đó.
- Nếu cần read-your-writes, đọc base table đúng Region/mode thay vì chờ Stream như bước đọc đồng bộ.

**Phân biệt:** Streams là **đường phân phối thay đổi**, không phải một `Query` trả bản ghi mới nhất với strong consistency. Trên một số global table modes, cơ chế sử dụng Streams để replicate còn khác nhau; không nên tự đặt chung mọi loại event stream vào một transaction snapshot xuyên Region.


## 10. Global tables: MREC và MRSC có bảo đảm khác nhau

Không thể nói chung “global tables luôn eventual giữa các Region” hoặc “bật strong read tại Region nào cũng thấy phiên bản mới nhất”. DynamoDB global tables có hai chế độ cần phân biệt:

- **MREC (multi-Region eventual consistency):** replication giữa Regions **bất đồng bộ**, đây là chế độ mặc định nếu không chọn mode khác.
- **MRSC (multi-Region strong consistency):** đồng bộ theo quorum giữa các Regions tham gia; strong reads trên **replica table** trong các Regions được cấu hình MRSC có thể trả phiên bản mới nhất theo contract của mode.

Mode global table được chọn khi tạo và có những hạn chế khi thay đổi; không giả định có thể bật MRSC trên một bảng MREC đang chứa dữ liệu mà không có migration.

### 10.1. Strong local ở MREC không chứng minh mới nhất xuyên Region

```text
Region A: Orders global replica
Region B: Orders global replica

t0: Region A: UpdateItem(O-101, status=PAID) => success
t1: Replication A -> B chưa hoàn tất
t2: Region B: GetItem(O-101, ConsistentRead=true)
    => có thể vẫn trả status=PENDING
t3: Replication đã tới B
t4: Region B: GetItem strong => PAID
```

Trong MREC, strong table read ở B có bảo đảm **của dữ liệu đang hiện diện tại B**, nhưng không bảo đảm mọi cập nhật vừa commit ở A đã tới B. MREC dùng **last writer wins** theo timestamp nội bộ khi nhiều Regions sửa cùng item gần như đồng thời. Một multi-item transaction được commit ở A còn có thể **tạm hiển thị từng phần** ở B trong quá trình replication; transaction atomicity trong Region không có nghĩa atomic xuyên MREC Regions.

Nếu ứng dụng phải đọc kết quả vừa ghi và đang dùng MREC, cần **định tuyến lại đúng Region ghi** hoặc đổi kiến trúc/mode theo yêu cầu; không chỉ bật `ConsistentRead=true` trong Region khác.

### 10.2. MRSC cung cấp strong table reads xuyên Region nhưng có giới hạn lớn

MRSC global tables được tạo với cấu trúc đúng điều kiện **ba Regions** (ví dụ ba replicas, hoặc hai replicas cùng một witness theo hỗ trợ). Ghi được đồng bộ đủ điều kiện trước khi trả ACK; strong reads trên replica tables ở các Regions MRSC cho phép nhìn thấy phiên bản mới nhất theo contract của mode.

| Thuộc tính | MREC | MRSC |
| --- | --- | --- |
| Cập nhật giữa các Regions | Bất đồng bộ | Đồng bộ qua quorum của mode |
| Strong table read ở replica khác thấy ngay ghi đã commit | **Không bảo đảm** | **Có** khi request strong thành công theo mode |
| Concurrent updates cùng item | Last-writer-wins | Có thể báo write conflict |
| LSI | Có thể hỗ trợ | **Không hỗ trợ** |
| GSI | Eventual only | Eventual only |
| TTL deletion | Có hỗ trợ | **Không hỗ trợ** |
| DynamoDB transaction APIs | Có trong một Region | **Không hỗ trợ** |
| Witness đọc/ghi | Không áp dụng | Witness không là data replica để nhận `GetItem` |
| Độ trễ | Thường giảm latency ghi | Strong reads/writes có thể chịu thêm cross-Region latency |

Các hạn chế về số Regions, Region availability và tính năng cần đối chiếu tài liệu AWS **ở thời điểm triển khai**. Một bảng MREC đang có dữ liệu không thể tự nâng thành MRSC mà không xem chiến lược tạo/migration.

### 10.3. MRSC không nâng GSI lên strongly consistent

```text
MRSC Orders:
  GetItem strongly consistent trên base table tại Region B:
    có bảo đảm cross-Region strong theo MRSC.

  Query GSI StatusByTenant tại Region B:
    vẫn chỉ eventually consistent.
```

Đây là hai tầng khác nhau: **base-table replication** và **GSI propagation**. Nếu nghiệp vụ cần xem một tập PAID đầy đủ ngay sau ghi, MRSC không tự sửa GSI membership lag.

### 10.4. Không lấy MRSC làm thay thế `TransactGetItems`

MRSC không hỗ trợ DynamoDB transaction operations. Một workflow dùng `TransactGetItems` để đọc nhiều items nguyên tử trên bảng một Region có thể **không còn chạy được** nếu chuyển bảng sang MRSC. Cần thay đổi data modeling, giữ bất biến trong một item hoặc chọn kho/workflow khác phù hợp. Không được gọi một chuỗi strong `GetItem` là transaction nhiều item.

### 10.5. Quyết định MREC/MRSC theo rủi ro cụ thể

- MREC phù hợp khi ứng dụng chấp nhận lag xuyên Region và ưu tiên latency/khả năng triển khai linh hoạt.
- MRSC khi cần cross-Region strong consistency trên **base table**, có đủ điều kiện hạ tầng và chấp nhận quorum/latency.
- Nếu use case cần LSI, TTL deletion hay transactions, phải **kiểm tra trước khi chọn MRSC**.
- Nếu cần strong search theo status nhưng chỉ có GSI, cả hai mode đều không giải quyết trực tiếp.

## 11. DAX: cache eventual không trở thành strong chỉ vì có flag

**DynamoDB Accelerator (DAX)** lưu cache của các đường đọc DynamoDB, gồm **item cache** và **query cache**.

- Eventual `GetItem`/`BatchGetItem` có thể đọc từ item cache.
- Eventual `Query`/`Scan` có thể đọc từ query cache.
- Strongly consistent requests được DAX **chuyển tới DynamoDB**, không được phục vụ từ cache và **không cache kết quả strong**.
- `TransactGetItems` được pass-through tương tự.
- Query cache không tự bị invalidated khi một item được ghi/cập nhật, nên dữ liệu có thể cũ cho đến TTL/eviction.

### 11.1. Ví dụ query cache còn kết quả cũ sau ghi

```text
t0: DAX Query(status=PAID) => cache một danh sách.
t1: DynamoDB Orders nhận một đơn PAID mới.
t2: DAX Query(status=PAID) => có thể trả danh sách cũ từ query cache.
t3: TTL cache hết hoặc entry bị evict.
t4: DAX Query => đọc lại nguồn và cập nhật cache.
```

Nếu query qua GSI, độ trễ còn có thể gồm **GSI propagation lag** cộng với cache TTL. DAX cũng có thể cache một kết quả “không tìm thấy” (**negative caching**) theo policy; vì vậy cache miss/hit không đủ để suy ra thao tác ghi trước đó đã thất bại.

### 11.2. Strong read qua DAX vẫn là DynamoDB read

DAX không có khả năng tự tạo strong read từ cache. Khi ứng dụng yêu cầu strong `GetItem`, DAX pass-through đến DynamoDB. Lần gọi eventual sau đó **vẫn có thể** đọc cache cũ theo semantics DAX.

Nếu endpoint hiếm khi đọc mạnh, cân nhắc route **trực tiếp tới DynamoDB** thay vì qua DAX để tránh thêm network hop và chi phí DAX. Với GSI, DAX không thể vượt giới hạn server không cho strong `Query`. Với MREC, DAX không thể bảo đảm cross-Region read-your-writes.

## 12. `BatchGetItem`: có strong theo table nhưng không là atomic snapshot

`BatchGetItem` đọc nhiều items bằng **primary keys** ở một hoặc nhiều tables. `ConsistentRead` nằm trong `KeysAndAttributes` **cho từng table**, không phải cờ nhất quán của toàn transaction.

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;

final class BatchStrongRead {
    static BatchGetItemResponse readTwo(
        DynamoDbClient dynamo,
        String tableName,
        String tenantId
    ) {
        List<Map<String, AttributeValue>> keys = List.of(
            Map.of(
                "tenantId", AttributeValue.fromS(tenantId),
                "orderId", AttributeValue.fromS("O-101")
            ),
            Map.of(
                "tenantId", AttributeValue.fromS(tenantId),
                "orderId", AttributeValue.fromS("O-102")
            )
        );

        KeysAndAttributes requested = KeysAndAttributes.builder()
            .keys(keys)
            .consistentRead(true)
            .build();

        return dynamo.batchGetItem(
            BatchGetItemRequest.builder()
                .requestItems(Map.of(tableName, requested))
                .build()
        );
    }
}
```

Lệnh có giới hạn số keys/kích thước response; server có thể trả **`UnprocessedKeys`** do response size, throttling hay capacity. Code production phải retry **chỉ keys chưa xử lý**, có backoff, jitter, deadline và budget; không tự xem batch trả thiếu là “item không tồn tại”.

### 12.1. Strong từng item không phải transaction toàn batch

Giả sử một transaction ghi đồng thời items A và B. Một `BatchGetItem` có thể đọc A trước khi commit và B sau commit; do đó có thể thấy hai trạng thái thuộc hai thời điểm dù từng Get dùng consistency hợp lệ. Theo isolation model, `BatchGetItem` như một đơn vị **không** có serializable isolation với transaction.

Nếu cần đọc nhiều items như một tập nguyên tử, dùng `TransactGetItems` trên deployment được hỗ trợ. Chỉ bật strong cho từng Get không giải quyết atomicity.

### 12.2. Order và missing/unprocessed khác nhau

`BatchGetItem` không bảo đảm trả items đúng thứ tự keys trong request. Item vắng mặt có thể không xuất hiện trong kết quả. Ứng dụng phải:
- Map items trở lại bằng primary key.
- Phân biệt **not found** với **UnprocessedKeys chưa được đọc**.
- Không trả “complete” khi vẫn còn unprocessed keys.
- Xác thực tenant trước khi dựng keys; không cho người dùng request key ngoài quyền.

## 13. `TransactGetItems`: atomic reads cho nhiều items

DynamoDB hỗ trợ `TransactGetItems` gộp nhiều Get actions trên tables trong **cùng AWS account và Region** ở những deployment có transaction API. API này có contract atomic/serializable đối với những transactional operations liên quan và giới hạn số actions, tổng bytes và capacity.

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.Get;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItem;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItemsRequest;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItemsResponse;

final class TransactionalOrderReader {
    static TransactGetItemsResponse readAtomically(
        DynamoDbClient dynamo,
        String tableName,
        String tenantId
    ) {
        TransactGetItem first = TransactGetItem.builder()
            .get(Get.builder()
                .tableName(tableName)
                .key(Map.of(
                    "tenantId", AttributeValue.fromS(tenantId),
                    "orderId", AttributeValue.fromS("O-101")
                ))
                .build())
            .build();

        TransactGetItem second = TransactGetItem.builder()
            .get(Get.builder()
                .tableName(tableName)
                .key(Map.of(
                    "tenantId", AttributeValue.fromS(tenantId),
                    "orderId", AttributeValue.fromS("O-102")
                ))
                .build())
            .build();

        return dynamo.transactGetItems(
            TransactGetItemsRequest.builder()
                .transactItems(List.of(first, second))
                .build()
        );
    }
}
```

Không có `IndexName` trong `Get` action để truy vấn một GSI. `TransactGetItems` đọc các **table items bằng primary key**, không phải “strong GSI scan”. Trên **MRSC global tables**, DynamoDB transaction operations hiện không được hỗ trợ.

### 13.1. Mức isolation phụ thuộc cách ghép thao tác

| Đối chiếu với một transaction | Isolation theo contract DynamoDB |
| --- | --- |
| Transactional operation so với `GetItem` riêng lẻ | Serializable |
| `TransactGetItems` so với `TransactWriteItems` | Serializable |
| `Query` / `Scan` so với transaction | Read-committed, không là snapshot nguyên tử toàn query |
| `BatchGetItem` như một batch so với transaction | Read-committed toàn batch |
| `BatchWriteItem` như một batch so với transaction | Không phải unit giao dịch nguyên tử |

Nếu có conflict với write transaction, `TransactGetItems` có thể gặp `TransactionCanceledException`. Không trả `items=[]` khi transaction bị cancel; cần phân loại conflict, insufficient capacity và lỗi validation riêng.

### 13.2. Có giới hạn và chi phí bổ sung

Trong mô hình AWS hiện hành, `TransactGetItems` hỗ trợ **tối đa 100 Get actions**, cùng giới hạn **4 MB tổng dữ liệu** trong một transaction. Transactional reads thường dùng nhiều read capacity hơn nontransactional reads (ví dụ 2 RCUs cho item tối đa 4 KB theo mô hình chuẩn). Không dùng transaction để export hàng triệu records; chọn partition/read model hoặc workflow snapshot phù hợp.

Nếu một bất biến nghiệp vụ trải trên quá nhiều items/Regions, cần xem lại cách nhóm dữ liệu thay vì cố tăng kích thước transaction vô hạn.


## 14. `Scan` strong không cung cấp snapshot toàn bộ bảng

`Scan` có thể đọc từng phần hoặc toàn bộ table/index. Với **base table** (và LSI khi truy vấn cho phép) có thể dùng `ConsistentRead=true`, nhưng DynamoDB **không cung cấp snapshot isolation cho `Scan`** chỉ vì bật strong consistency.

Ví dụ:

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.ScanRequest;
import software.amazon.awssdk.services.dynamodb.model.ScanResponse;

final class StrongScanExample {
    static ScanResponse scanOnePage(
        DynamoDbClient dynamo,
        String tableName
    ) {
        return dynamo.scan(ScanRequest.builder()
            .tableName(tableName)
            .consistentRead(true)
            .limit(100)
            .build());
    }
}
```

Nếu scan hàng triệu items trong vài phút, writer có thể cập nhật một phần items **sau** khi scan đọc qua chúng và **trước** khi scan tới các items khác. Kết quả gộp toàn bộ pages không nhất thiết thuộc cùng một mốc logic.

### 14.1. Không dùng strong Scan để thay một index thiếu

Một API cần “tất cả đơn PAID hiện tại” có thể scan table rồi filter `status=PAID`, nhưng việc đọc hàng triệu item gây chi phí cao, throttling và latency. `FilterExpression` hoạt động **sau khi các items được đọc theo đường quét**; nó không chuyển một full Scan thành Query theo status có hiệu năng như index.

Chọn đúng partition key/LSI/read model là quyết định chính. Nếu bắt buộc export snapshot, xem xét cơ chế snapshot/backup/export phù hợp thay vì coi strong Scan nhiều pages là một ảnh chụp nguyên tử.

### 14.2. Khi nào Scan có thể hợp lý?

- Migration hoặc admin batch được cấp ngân sách, giới hạn concurrency.
- Đối soát theo lịch với capacity và retry budget rõ ràng.
- Tập nhỏ, hiếm khi chạy, có test tải.
- Công việc có checkpoint/idempotency và hiểu rằng dữ liệu có thể đổi.

Không trả “0 rows” sau timeout như bằng chứng bảng rỗng.

## 15. Phân trang: `LastEvaluatedKey` không phải snapshot ID

`Query` và `Scan` được chia pages với giới hạn lượng dữ liệu được DynamoDB trả trong một request (thông thường tới **1 MB**). Nếu còn điểm tiếp tục, response có `LastEvaluatedKey`; request tiếp theo dùng nó làm `ExclusiveStartKey`.

```java
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

final class OrderPageReader {
    static QueryResponse readNext(
        DynamoDbClient dynamo,
        String tableName,
        String tenantId,
        Map<String, AttributeValue> previousKey
    ) {
        QueryRequest.Builder query = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression("tenantId = :tenant")
            .expressionAttributeValues(Map.of(
                ":tenant", AttributeValue.fromS(tenantId)
            ))
            .consistentRead(true)
            .limit(50);

        if (previousKey != null && !previousKey.isEmpty()) {
            query.exclusiveStartKey(previousKey);
        }

        return dynamo.query(query.build());
    }
}
```

Sau một lượt đọc:

```java
QueryResponse page = OrderPageReader.readNext(
    dynamo, tableName, tenantId, previousKey
);

for (Map<String, AttributeValue> item : page.items()) {
    process(item);
}

Map<String, AttributeValue> nextKey =
    page.hasLastEvaluatedKey()
        ? page.lastEvaluatedKey()
        : Map.of();
```

`process` là xử lý minh họa, không có side effect idempotency mặc định. Trong API thật, token phải bảo vệ và ràng buộc vào **tenant, query/filter, table/index, sort order, consistency, cursor version và thời hạn**; nếu chứa thông tin nhạy cảm, mã hóa ngoài việc ký chống sửa.

### 15.1. Một page không trả item vẫn có thể còn dữ liệu

Với `FilterExpression`, DynamoDB có thể đọc tới page boundary rồi trả **0 matching items** nhưng vẫn có `LastEvaluatedKey`. Vì thế:

```text
items.isEmpty()     KHÔNG chứng minh đã hết.
items.size() < 50   KHÔNG chứng minh đã hết.
LastEvaluatedKey không rỗng
                    chỉ là có điểm để tiếp tục,
                    không hứa có item match ở các page sau.
```

Chỉ khi `LastEvaluatedKey` **không còn** mới kết luận đã duyệt hết theo query hiện hành. Một client có thể cần đi qua nhiều pages rỗng; service phải đặt deadline/max-pages để tránh loop vô hạn do error/reused token.

### 15.2. Strong cho từng page không là strong snapshot của toàn bộ pages

```text
t0: Page 1 từ table, ConsistentRead=true
t1: Writer sửa một số items
t2: Page 2 từ table, ConsistentRead=true
```

Hai pages có thể phản ánh hai thời điểm khác nhau. `LastEvaluatedKey` là một continuation key, không phải “data version của toàn bảng”. Không dùng nó làm bằng chứng một báo cáo tài chính được đọc tại một timestamp duy nhất.

### 15.3. Paginator tự động có thể gây tải bất ngờ

AWS SDK for Java 2.x cung cấp paginator cho `Query`/`Scan`. Nếu code iterate **mọi pages** để collect vào list nhưng UI chỉ cần 20 items, ứng dụng sẽ tạo nhiều đọc và heap usage không cần thiết. Paginator không tự giới hạn tổng dữ liệu theo nhu cầu nghiệp vụ, không cấp strong consistency cho GSI, và không tạo snapshot.

Phải kiểm soát pages/rows/bytes, timeout, retry budget, RCU và backpressure.

## 16. Chi phí: strong read thường tiêu tốn nhiều read capacity hơn eventual

DynamoDB tính read capacity dựa trên kích thước các items được đọc và loại consistency. Với một item tối đa **4 KB**, trong mô hình tiêu thụ RCU phổ biến:

| Read type | RCU tương đương |
| --- | ---: |
| Eventually consistent | 0,5 RCU |
| Strongly consistent | 1 RCU |
| Transactional | 2 RCU |

Con số trên là **minh họa theo mỗi item tối đa 4 KB**; billing thực tế còn có quy tắc làm tròn kích thước, cấp capacity theo table/index và chế độ tính phí. Không so sánh raw `GetItem` và `Query` chỉ bằng số item cuối cùng sau filter.

### 16.1. Projection ít field không tự giảm RCU trên table

`ProjectionExpression` có thể giảm số attributes trả qua mạng, nhưng RCU được tính theo **dữ liệu DynamoDB đọc**, không đơn thuần theo bytes JSON trả về. GSI có entries riêng và projection vào index có thể giảm kích thước entries/chi phí của index; trên LSI, attributes không được project có thể khiến Query đọc bổ sung từ base table.

Ví dụ một item 20 KB chỉ trả `status` không có nghĩa chi phí strong read giảm xuống bằng một item 1 KB. Muốn tối ưu, hãy xem data model, item size, GSI projection và `ConsumedCapacity` thực tế.

### 16.2. Strong read không nhất thiết là lựa chọn đúng cho toàn bộ traffic

Strong đọc hợp lý khi:
- Hiển thị chi tiết ngay sau xác nhận thanh toán.
- Đọc trạng thái làm đầu vào một quyết định nhạy cảm, với conditional write bảo vệ race.
- Đọc receipt/version theo primary key.

Eventual đọc hợp lý khi:
- Danh sách GSI, feed, recommendation, dashboard cho phép trễ có hợp đồng.
- Cache nội dung tái tạo được.
- Projection bất đồng bộ có watermark và cơ chế refresh.

Không giảm RCU bằng cách trả eventual âm thầm ở endpoint có cam kết strong, cũng không tăng chi phí cho những workload không cần mới ngay.

### 16.3. Các chỉ số vận hành

Cần quan sát theo table/index/Region và loại đường đọc:

| Tín hiệu | Câu hỏi |
| --- | --- |
| `ConsumedReadCapacityUnits` | Strong reads tăng tải/chi phí bao nhiêu? |
| `SuccessfulRequestLatency` | Latency ở AWS theo operation ra sao? |
| `ReadThrottleEvents` và throttles | Capacity hoặc hotspot có gây từ chối read? |
| Java API `p50/p95/p99` | Khách hàng thấy độ trễ cuối cùng ra sao? |
| Retry/backoff rate | Có retry storm khi GSI/table bị nóng không? |
| GSI canary lag | Một write mới mất bao lâu để hiện trên index? |
| `ReplicationLatency` với MREC | Bản sao khác Region trễ bao lâu? |
| `TransactionConflict` | Có nhiều read/write transactions đụng nhau không? |
| `LastEvaluatedKey`/page count | Endpoint có đọc nhiều pages hoặc bị filter underfill không? |
| Missing vs errors | Có nhầm item vắng mặt với timeout/ACL/throughput không? |

Không gắn raw primary keys, token, tenant IDs hoặc operation IDs vào metric labels vì cardinality và rủi ro lộ dữ liệu. Khi cần phân tích một đơn cụ thể, dùng log bảo mật/correlation ID có retention.

## 17. AWS SDK Enhanced Client: abstraction không vượt được server restriction

AWS SDK for Java 2.x có **DynamoDB Enhanced Client** giúp ánh xạ POJO với table schema. Nó vẫn gửi requests tới DynamoDB theo consistency contract của tài nguyên được đọc.

```java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.Key;

final class EnhancedOrderLookup {
    static <T> T strongGet(
        DynamoDbTable<T> table,
        String tenantId,
        String orderId
    ) {
        return table.getItem(request -> request
            .key(Key.builder()
                .partitionValue(tenantId)
                .sortValue(orderId)
                .build())
            .consistentRead(true)
        );
    }
}
```

Ví dụ giả định `DynamoDbTable<T>` có schema được định nghĩa đúng và SDK release phù hợp. Nếu dùng `DynamoDbIndex<T>` để `Query` trên GSI, API Java có thể nhận một option consistency, **nhưng GSI không hỗ trợ strongly consistent reads**: abstraction không làm thay đổi giới hạn DynamoDB.

### 17.1. Cùng DTO nhưng không cùng guarantee

Một `OrderView` có thể đến từ:
- Strong `GetItem` base table.
- Eventual `Query` trên GSI.
- Eventual DAX query cache.
- Strong read ở một Region MREC chưa nhận write từ Region khác.
- Strong read ở MRSC replica theo contract cross-Region của mode.
- Một read model MongoDB/Neo4j được đồng bộ từ Streams.

Tên Java class giống nhau **không** chứng minh tất cả trả dữ liệu có cùng độ mới. Adapter nên diễn đạt provenance và guarantee trong hợp đồng, có tests ở từng đường đọc.

### 17.2. Cấu hình Region và IAM là một phần của contract

`DynamoDbClient` được cấu hình Region/endpoint; nếu thay Region sang một replica MREC khác, read guarantee nghiệp vụ có thể thay đổi dù dòng `.consistentRead(true)` vẫn giữ nguyên. IAM cần giới hạn table/index, key scope và cách gọi theo principal. Không coi `ConsistentRead` là cơ chế phân quyền.

Với API đa tenant, `tenantId` lấy từ security context; không dùng key/cursor khách hàng tự sửa để đọc dữ liệu ngoài tenant.

## 18. Bảng lựa chọn theo workflow nghiệp vụ

| Bài toán | Đường đọc đề xuất | Giới hạn cần công bố |
| --- | --- | --- |
| Đọc lại một order vừa ghi | Strong `GetItem` base table bằng primary key | Cùng Region trong MREC, hoặc MRSC strong theo mode |
| Liệt kê order PAID theo status | GSI eventual | Có thể chưa thấy item mới; không bảo đảm complete ngay |
| Đọc hai records đồng thời như một trạng thái transaction | `TransactGetItems` nếu deployment hỗ trợ | Không GSI, không MRSC, có limits/chi phí |
| Liệt kê theo createdAt của một tenant | Table key pattern hoặc LSI strong | LSI phải có từ lúc tạo table; MRSC không LSI |
| Search nhiều trường tùy ý | GSI/read model chuyên biệt | Eventual index; không hứa instant membership |
| Cache product card | DAX/Redis eventual | TTL và invalidation riêng; có thể stale |
| Đồng bộ projection | DynamoDB Streams | Consumer lag, retries, watermark và idempotency |
| Xuất dữ liệu nhiều pages | Query/Scan có checkpoint | Strong per page không là snapshot |
| Đọc xuyên Region sau một write | MRSC strong table read hoặc route về Region ghi của MREC | Phải biết mode, RPO/RTO và region routing |
| Idempotency receipt thanh toán | Base table key + conditional writes/transaction theo khả năng | Không lấy GSI membership làm quyết định chưa ghi |

### 18.1. UI có thể hỗ trợ read-your-writes mà danh sách vẫn eventual

Một pattern thực tế:

1. `UpdateItem` hoặc `TransactWriteItems` trả thành công cùng `orderId`/`version`.
2. Trang chi tiết dùng strong `GetItem` base table để xác minh.
3. Trang danh sách GSI eventual vẫn hiển thị kết quả có thể trễ; item vừa thao tác được đánh dấu **pending index visibility** nếu phù hợp UX.
4. Khi GSI đã hội tụ, UI hợp nhất theo primary key/version và không lặp item.
5. Các thao tác thay đổi tiền/tồn kho xác minh lại dữ liệu tại **base table/conditional write**, không tin hoàn toàn membership GSI.

Nếu sản phẩm buộc danh sách status hiện đầy đủ ngay lập tức, phải đổi read model hoặc hợp đồng API; không giải quyết bằng tăng retry vô hạn trên GSI.

### 18.2. Một strong Get không sửa mọi tầng stale

Strong `GetItem` **không tự bảo vệ**:
- Atomicity của nhiều items.
- Membership và ordering của GSI.
- Dữ liệu trong DAX cache.
- Projection MongoDB/Neo4j chưa bắt kịp Streams.
- Replication MREC sang Region khác.
- Race ghi xảy ra sau read response.

Bảo đảm phải được thiết kế ở **đường ghi, data model và kiến trúc hệ thống** trước khi chọn chế độ đọc.


## 19. Xử lý lỗi: dữ liệu chưa hội tụ khác với request thất bại

Một request tới DynamoDB có thể:

1. **Thành công và có item**.
2. **Thành công nhưng không có item**.
3. **Thành công nhưng tập kết quả GSI chưa hội tụ**, nên thiếu item vừa ghi.
4. **Thất bại do request không hợp lệ**, như `ConsistentRead=true` trên GSI.
5. **Bị throttling/capacity**, IAM hoặc network failure.
6. **Trả timeout sau khi một write đã được server thực thi**, gây **unknown write outcome**.

Không được gộp tất cả vào `Optional.empty()` hoặc mặc định “ghi thất bại” chỉ vì `Query` không thấy item.

### 19.1. Ma trận phân loại

| Tín hiệu | Điều có thể kết luận | Hướng xử lý |
| --- | --- | --- |
| Strong `GetItem` trên table trả empty thành công | Item không hiện diện theo key ở thời điểm đọc hợp lệ | Not-found theo quyền; xác minh đúng key/Region |
| Eventual `Query GSI` không thấy item vừa ghi | Có thể GSI chưa kịp cập nhật | Không tự suy write failure; đọc base theo key nếu biết |
| `ValidationException` khi strong GSI | Contract request không hợp lệ | Sửa đường đọc/thiết kế; không retry y nguyên |
| `AccessDeniedException` hoặc IAM failure | Tài khoản/role không có quyền | Sửa IAM theo least privilege; không fallback admin |
| Throttling/provisioned throughput exception | Capacity/hot partition có vấn đề | SDK retry với backoff có giới hạn; xem provisioned/on-demand và hot keys |
| `TransactionCanceledException` | Transaction không hoàn tất theo điều kiện | Phân loại conflict/capacity/validation; không trả empty giả |
| `ResourceNotFoundException` | Table/index/region target chưa tồn tại/hợp lệ | Kiểm tra deployment/region, không chuyển thành item not found |
| Network timeout khi đọc | Không có response đáng tin | Retry trong deadline; không khẳng định không có item |
| Network timeout khi ghi | Có thể chưa hoặc đã commit | Operation ID/idempotency, đối soát tại nguồn |
| `LastEvaluatedKey` còn sau page rỗng | Query chưa kết thúc theo pagination contract | Tiếp tục có giới hạn hoặc trả cursor |

### 19.2. Ví dụ adapter không nuốt lỗi hạ tầng

```java
import java.util.Optional;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ProvisionedThroughputExceededException;
import software.amazon.awssdk.services.dynamodb.model.ResourceNotFoundException;
import software.amazon.awssdk.services.dynamodb.model.DynamoDbException;

final class OrderStatusService {
    private final DynamoDbClient dynamo;
    private final String tableName;

    OrderStatusService(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    Optional<String> latestStatus(
        String tenantId,
        String orderId
    ) {
        GetItemRequest request = GetItemRequest.builder()
            .tableName(tableName)
            .key(java.util.Map.of(
                "tenantId", AttributeValue.fromS(tenantId),
                "orderId", AttributeValue.fromS(orderId)
            ))
            .consistentRead(true)
            .projectionExpression("#s")
            .expressionAttributeNames(
                java.util.Map.of("#s", "status"))
            .build();

        try {
            GetItemResponse response = dynamo.getItem(request);

            if (response.item().isEmpty()) {
                return Optional.empty(); // Read succeeded, item absent.
            }

            AttributeValue value = response.item().get("status");
            if (value == null || value.s() == null) {
                throw new IllegalStateException(
                    "Order status missing or wrong schema");
            }
            return Optional.of(value.s());

        } catch (ProvisionedThroughputExceededException ex) {
            // Let service boundary classify throttling.
            throw ex;
        } catch (ResourceNotFoundException ex) {
            // Deployment/table configuration problem, not item absence.
            throw ex;
        } catch (DynamoDbException ex) {
            // Never turn transport/server failure into not-found.
            throw ex;
        }
    }
}
```

Đoạn `catch` ở ví dụ minh họa **không làm biến mất exception**; trong production có thể mapping exception sang lỗi ứng dụng có nguyên nhân cụ thể, đồng thời để SDK quản lý retry/budget theo cấu hình. Việc catch rồi throw nguyên trạng không bắt buộc, nhưng biểu thị ranh giới semantics.

Cần bảo đảm `tenantId` ở đây là từ principal được xác thực, không tin dữ liệu bất kỳ do người dùng gửi.

### 19.3. Timeout khi ghi là outcome chưa xác định

```text
t0: Client gửi UpdateItem status=PAID.
t1: DynamoDB commit update.
t2: Response bị mất do network.
t3: Client timeout.
t4: Caller retry thao tác thanh toán với operationId mới.
```

Nếu thao tác ghi là increment hoặc side effect thanh toán, việc retry có thể làm lặp tác dụng. Dùng idempotency key/receipt, conditional writes hoặc `TransactWriteItems` với client request token theo giới hạn API. **GSI không thấy item ở t3 không chứng minh lần ghi t1 chưa diễn ra.**

## 20. Bảo mật, quy mô và hợp đồng dữ liệu

### 20.1. IAM không thay cho consistency, consistency không thay IAM

DynamoDB IAM phân quyền table/index/actions và có thể sử dụng những điều kiện để giới hạn key/attributes theo thiết kế. Tuy nhiên:
- IAM cho phép `Query` trên một GSI không làm GSI đọc mạnh.
- Strong `GetItem` không cho phép người dùng tự động đọc bất kỳ tenant.
- Cursor chứa `LastEvaluatedKey` không phải vé truy cập vô hạn sang tenant khác.
- Một role có quyền đọc bảng rộng không nên được đưa tới public API nếu có thể hạn chế theo scope.

Đối với đa tenant, dùng `tenantId` ở partition key hoặc key schema đã thiết kế, xác minh identity, kiểm tra query parameters và hạn chế logs chứa PII.

### 20.2. Retry để chờ GSI hội tụ không có hạn cứng

Một số ứng dụng polling `Query GSI` cho đến khi thấy item. Nếu đã chọn cách này:
- Phải có **deadline**, exponential backoff, jitter và concurrency cap.
- Khi hết deadline, phản hồi phải là **PENDING_INDEX_PROPAGATION** hoặc trạng thái nghiệp vụ tương đương, không giả vờ “write đã rollback”.
- Không hứa một thời gian hội tụ cố định nếu không có SLA/đo kiểm riêng.
- Ưu tiên **strong GetItem** nếu đã có primary key và mục tiêu chỉ là xác minh một item.
- Tránh polling GSI để giữ một request HTTP mở dài hoặc tạo retry storm.

Nếu cần search result hoàn toàn cập nhật ngay, polling không phải cách thay cho thiết kế read model phù hợp.

### 20.3. Phân vùng nóng và capacity

Một thiết kế `statusPk = TENANT#SHOP-A#STATUS#PAID` có thể tạo hot key cho tenant rất lớn. Một index eventual không đồng nghĩa luôn có throughput rẻ. Có thể cân nhắc sharding/bucketing theo time hoặc khóa phân đoạn, nhưng nó làm query phải merge nhiều partitions và **không cải thiện GSI strong support**.

Đừng dùng một global GSI partition key chỉ là `status` nếu hệ thống lớn và các giá trị status quá ít, trừ khi đã đánh giá hot partition và SLA. Đường đọc chính cần bám access patterns, không bám cú pháp Query cho tiện.

### 20.4. Read model bên ngoài DynamoDB có lag riêng

Một ứng dụng có thể chuyển dữ liệu DynamoDB Streams tới Redis, MongoDB, Cassandra hoặc Neo4j. Mỗi tầng có consistency riêng:
- Redis cache có TTL, eviction và invalidation races.
- MongoDB read preference/concern quyết định dữ liệu nhìn thấy ở replica.
- Cassandra có consistency level theo read/write và mô hình partition.
- Neo4j projection chỉ được cập nhật sau khi consumer áp event.
- Global tables MREC có cross-Region replication lag.

Đọc mạnh từ DynamoDB **không có tác dụng tự động trên toàn bộ những kho bên ngoài**. Nếu cần biết projection có bắt kịp source version N, phải theo dõi **watermark/sequence**, không chỉ so sánh số lượng bản ghi.

## 21. Thiết kế một hợp đồng đọc có thể kiểm thử

Thay vì một method chung `findOrders(...)` không nói rõ consistency, thiết kế ports diễn đạt các cấp bảo đảm.

```java
import java.util.List;
import java.util.Optional;

record OrderKey(String tenantId, String orderId) {}
record OrderView(
    String orderId, String status, long version
) {}

interface OrderReadPort {
    // Base table, known key, strong if deployment supports.
    Optional<OrderView> stronglyReadOne(OrderKey key);

    // GSI, permitted to lag; not suitable for instant membership.
    List<OrderView> listByStatusEventually(
        String authenticatedTenantId,
        String status,
        int limit
    );
}
```

Trong triển khai thật, `listByStatusEventually` nên có response gồm `nextCursor` và thông tin staleness phù hợp thay vì đơn thuần `List` nếu kết quả có nhiều pages.

### 21.1. Mỗi đường đọc cần capability matrix

| Đường đọc | Target | Operation | Guarantee | Khi không đáp ứng |
| --- | --- | --- | --- | --- |
| Chi tiết order | Base table | `GetItem` strong | Latest committed theo phạm vi table/Region mode | Lỗi thật, không fallback GSI |
| Danh sách PAID | GSI | `Query` eventual | Có thể chưa phản ánh write mới | Cho refresh/pending index visibility |
| Liệt kê theo createdAt | LSI (nếu tồn tại) | `Query` strong | Strong theo table partition | Đổi schema/read model nếu MRSC/thiếu LSI |
| Đọc hai receipt/order items | Base table | `TransactGetItems` nếu hỗ trợ | Transactional atomicity | Không hỗ trợ trên MRSC, thiết kế khác |
| Global status | MRSC base table | Strong read | Cross-Region strong theo mode | Kiểm tra quorum/availability, không downgrade ngầm |
| Cache danh mục | DAX/Redis | Eventual | Staleness có hạn theo cache policy | Fallback nguồn với deadline |
| Graph projection | Neo4j từ Streams | Eventual | Tới consumer watermark | Không dùng để quyết định invariant chưa đồng bộ |

### 21.2. Gắn version vào read model

Một item `Orders` nên có `version` tăng có điều kiện khi cập nhật. Khi GSI hoặc projection trả view chứa version thấp hơn `minVersion` do client đã biết sau write, ứng dụng có thể:
- Đọc lại **base table** mạnh bằng primary key.
- Hiển thị `PENDING_SYNC`.
- Từ chối một hành động cần phiên bản mới nếu không thể xác minh.

Không cho projection tự tăng version theo thứ tự arrival nếu event có thể đến trễ/lặp; phải dùng version của nguồn và xử lý idempotency.

### 21.3. Không ghi ra một hợp đồng mạnh mà adapter không thể thực thi

Một port tên `findLatestPaidOrders` chỉ dùng `Query GSI` là **sai lời hứa**. Đổi tên/contract thành “eventual search”, hoặc thiết kế bảng read model strong có thể query trực tiếp. Lỗi ở tên API cũng có thể trở thành lỗi nghiệp vụ: caller tưởng kết quả đã đầy đủ nên ra quyết định sai.

## 22. Ma trận kiểm thử: strong, eventual, transaction và Region

Nên dùng một môi trường tích hợp AWS được cấp phép hoặc hệ thống giả lập tương thích cho những test có hỗ trợ. **Một emulator chỉ mô phỏng API không chứng minh replication lag, MRSC quorum, DAX behavior hay capacity của dịch vụ AWS thật.** Phân loại rõ local contract tests và cloud integration tests.

| ID | Test case | Điều cần xác minh |
| --- | --- | --- |
| D01 | `GetItem` table eventual sau write | Có thể thấy dữ liệu mới; không được gán strong guarantee mặc định |
| D02 | `GetItem` table với `ConsistentRead=true` | Thấy write đã commit theo Region/table contract |
| D03 | `Query` trên table với strong flag | Request hợp lệ, phân trang đúng |
| D04 | `Query` trên LSI với strong flag | Hợp lệ khi LSI tồn tại và mode hỗ trợ |
| D05 | `Query` GSI với `ConsistentRead=false` | Request hợp lệ, eventual result |
| D06 | `Query` GSI với `ConsistentRead=true` | Validation error; không fallback ngầm |
| D07 | Viết item rồi query GSI ngay | Thiết kế không giả định GSI đã hội tụ |
| D08 | Re-read strong những items GSI trả | Field đã mới nhưng không tự chứng minh tập đầy đủ |
| D09 | GSI key đổi PENDING → PAID | Có thể lag ở cả tập cũ/mới, không coi missing là write fail |
| D10 | `Scan` table strong giữa concurrent writes | Không coi các pages là snapshot |
| D11 | `Scan` GSI với strong flag | Request bị từ chối theo support matrix |
| D12 | `BatchGetItem` với `ConsistentRead=true` | Strong per key; không atomic multi-item snapshot |
| D13 | `BatchGetItem` có `UnprocessedKeys` | Retry đúng phần chưa xử lý với backoff |
| D14 | `BatchGetItem` trả items khác thứ tự request | Mapping về primary key chính xác |
| D15 | `TransactGetItems` đọc items liên quan | Serializable theo transaction contract |
| D16 | `TransactGetItems` conflict với writer | Exception được phân loại, không báo not-found |
| D17 | Transactional read trên MRSC | Không sử dụng API không được mode hỗ trợ |
| D18 | LSI trong cấu hình MRSC | Thiết kế bị từ chối trước deployment |
| D19 | TTL deletion trong MRSC | Không kỳ vọng DynamoDB TTL feature hoạt động |
| D20 | MREC ghi Region A, strong read Region B ngay | Không khẳng định mới nhất trước replication |
| D21 | MRSC strong base table read từ replica khác | Kiểm chứng theo mode, Region và deployment hỗ trợ |
| D22 | MRSC GSI Query sau cross-Region write | Vẫn eventual, không mạnh theo base-table MRSC |
| D23 | Một transaction MREC được đọc ở Region khác | Không giả định atomic replication cross-Region |
| D24 | DAX eventual `GetItem` sau direct DynamoDB update | Có thể trả cache cũ |
| D25 | DAX strong `GetItem` | Pass-through DynamoDB, không cache response strong |
| D26 | DAX query cache sau một write | Query cache có thể giữ result cũ |
| D27 | DynamoDB Streams consumer lag | Consumer chỉ xử lý sau propagation; không hứa synchronous |
| D28 | Query page trả 0 items, `LastEvaluatedKey` còn | API không kết thúc sớm |
| D29 | Đọc nhiều Query pages có concurrent writes | Không nhận nhầm strong per page là snapshot |
| D30 | Client sửa cursor/tenant trong `ExclusiveStartKey` token | HMAC/binding từ chối |
| D31 | Throttling tại table hoặc GSI | Retry có budget, không bỏ sang eventual của endpoint strong |
| D32 | IAM từ chối table/index target | Phân biệt với item không tồn tại |
| D33 | Read timeout | Không chuyển thành empty list |
| D34 | Write timeout rồi GSI chưa hiện item | Không tự kết luận write thất bại hay retry side effect |
| D35 | `ProjectionExpression` ít fields | Không giả định RCU giảm theo JSON bytes trả |
| D36 | Cùng DTO từ table/GSI/cache | Adapter phân biệt nguồn và guarantee rõ |
| D37 | Tenant A gửi key của tenant B | Không đọc được chéo tenant |
| D38 | Global failover/Region routing thay đổi | Không vô tình đổi read consistency contract |

### 22.1. Một kịch bản kiểm thử read-after-write

Tạo một item với primary key duy nhất và lưu `version` rõ:

```text
1. PutItem(tenant=SHOP-A, order=TEST-101, version=1, status=PENDING)
2. GetItem(table, consistentRead=true) => version=1
3. UpdateItem cùng key => version=2, status=PAID
4. GetItem(table, consistentRead=true) => version=2, status=PAID
5. Query GSI StatusByTenant => không dùng timing để buộc luôn thấy version=2
6. Khi GSI đã hội tụ, kiểm tra membership và thông tin projected
```

Test (1)–(4) xác minh strong behavior ở base table. Test (5)–(6) xác minh **code chịu được GSI lag**, không bắt service eventual phải trả bản mới ngay để test xanh. Khi muốn đo propagation delay, chạy canary nhiều lần với deadline/metric riêng; tránh flaky assertion “GSI phải trễ đúng N milliseconds”.

### 22.2. Kiểm thử `Scan` không snapshot bằng concurrent writer

Một test đủ mạnh cần:
- Dataset lớn hơn một page.
- Writer được điều phối sửa items giữa hai lượt đọc.
- `Scan` với `ConsistentRead=true` và `LastEvaluatedKey`.
- Assertions rằng application **không** quảng bá kết quả như snapshot duy nhất.
- Nếu sản phẩm đòi snapshot, dùng cơ chế riêng thay vì buộc test `Scan` phải thể hiện snapshot không được AWS hứa.

### 22.3. Test local khác cloud behavior

DynamoDB Local có thể hữu ích để kiểm tra request builder, key schema, conditional writes và lỗi một số API, nhưng không thể mặc định mô phỏng **MRSC, MREC propagation, GSI lag thực, DAX, throttling production và latency liên Region**. Kiểm thử hệ thống phân tán phải dùng môi trường phù hợp với tính năng được khẳng định; không tuyên bố đã xác minh multi-Region correctness chỉ vì mock hoặc DynamoDB Local trả kết quả đúng.

## 23. Bài thực hành: ứng dụng Java bán hàng đa Region

Hệ thống đặt hàng có:
- `Orders` base table theo `(tenantId, orderId)`.
- LSI `CreatedAtByTenant` nếu dùng single-Region/MREC schema phù hợp.
- GSI `StatusByTenant` cho danh sách PAID.
- DynamoDB Streams cập nhật Redis cache và Neo4j graph projection.
- Một nhóm khách hàng ở Region A, nhóm khác ở Region B.
- DAX cho màn hình danh mục ít nhạy cảm độ mới.
- API xác nhận thanh toán cần tránh double charge và read-your-writes.

**Nhiệm vụ:**

1. Vẽ diagram thể hiện base table, LSI, GSI, Streams, DAX và các replicas trong hai/multi Regions.
2. Điền ma trận hỗ trợ `ConsistentRead` cho `GetItem`, `Query` base, `Query` LSI, `Query` GSI, `Scan`, Streams, DAX và global tables.
3. Viết AWS SDK for Java 2.x `GetItem` strong theo primary key, xử lý not-found khác exception.
4. Viết `Query` LSI strong theo timestamp và `Query` GSI eventual theo status.
5. Gửi `ConsistentRead=true` tới GSI trong môi trường test; giải thích lỗi không được retry y nguyên.
6. Sau `UpdateItem status=PAID` thành công, chỉ rõ tại sao GSI có thể chưa thấy item và vì sao re-read strong những GSI keys chưa đủ.
7. Thiết kế một UI hiển thị item vừa thao tác, nhưng danh sách GSI có thể còn lag.
8. Viết `BatchGetItem` strong cho nhiều keys; xử lý `UnprocessedKeys` và thứ tự response.
9. Viết `TransactGetItems` để đọc atomic hai items; giải thích giới hạn transaction trong MRSC.
10. Tạo bảng so sánh MREC vs MRSC, bao gồm LSI, GSI, TTL, transaction và cross-Region reads.
11. Tại MREC, minh họa ghi A/strong đọc B có thể stale; mô tả giải pháp routing hoặc yêu cầu chuyển mode.
12. Tại MRSC, giải thích vì sao GSI vẫn eventual và vì sao witness không phục vụ `GetItem`.
13. Với DAX, chứng minh query cache có thể cũ sau ghi trực tiếp vào DynamoDB và strong request không đến từ cache.
14. Dùng `Query` phân trang với `LastEvaluatedKey`, kiểm tra page rỗng còn cursor.
15. Đề xuất cách đo RCU/latency, throttling, replication lag, GSI propagation, transaction conflicts.
16. Viết ít nhất 12 integration tests cho lỗi validation, lag, multi-item snapshot, multi-Region modes, cursor và timeout.
17. Đề xuất cách dùng `version`/watermark để biết Redis/Neo4j projection đã bắt kịp source hay chưa.
18. Nếu request thanh toán timeout sau khi ghi, giải thích tại sao GSI chưa hiện item không được dùng làm bằng chứng retry thanh toán.

**Tiêu chí đạt:** hệ thống không áp dụng `ConsistentRead=true` như một flag toàn cục. Mỗi API phải có **tài nguyên đọc**, **Region/mode**, **consistency contract**, **chi phí**, **cách xử lý lỗi** và **kiểm thử** tương ứng. Không nhầm tính mới của một item với tính đầy đủ của tập kết quả.

## 24. Checklist trước khi phát hành đường đọc DynamoDB

1. **Xác định loại tài nguyên:** base table, LSI, GSI, Streams, DAX hay replica nào?
2. **Xác định yêu cầu:** eventual, strong per-item, transaction snapshot hay xuyên Region?
3. **Không dùng strong GSI:** `ConsistentRead=true` trên GSI không được hỗ trợ.
4. **Không dùng strong Streams:** Streams là đường thay đổi eventual, không phải strong read.
5. **Đọc table/LSI có chủ đích:** bật flag chỉ ở operations hỗ trợ.
6. **LSI phải tồn tại hợp lệ:** thiết kế khi tạo table; không dùng trên MRSC.
7. **Global table mode rõ ràng:** MREC vs MRSC, không đoán theo tên “global”.
8. **MREC local strong không đủ xuyên Region:** ghi Region A, đọc Region B có thể trễ.
9. **MRSC có giới hạn khác:** không hỗ trợ LSI, TTL và DynamoDB transaction APIs; GSI vẫn eventual.
10. **DAX đúng kỳ vọng:** eventual cache có TTL; strong/transaction pass-through không cache.
11. **Không nhầm multi-item consistency:** `BatchGetItem` strong per item khác `TransactGetItems`.
12. **Không nhầm Scan strong với snapshot:** các pages có thể phản ánh nhiều thời điểm.
13. **Query/Scan pagination đúng:** `LastEvaluatedKey` khác row count hoặc số trang.
14. **Không kết luận GSI hoàn chỉnh sau ghi:** đọc lại base table chỉ xác minh những keys đã biết.
15. **Điều kiện ghi bảo vệ race:** strong read không thay version check/`ConditionExpression`.
16. **Capacity được đo:** RCUs, p95/p99, throttling, index lag và retry rates.
17. **Phân biệt not-found và lỗi:** timeout, permission, validation và unprocessed keys là các trạng thái khác.
18. **Retry an toàn:** write timeout có unknown outcome, idempotency/receipt bắt buộc khi có side effect.
19. **Tenant/IAM đúng:** không dùng cursor/key tự sửa để vượt phạm vi.
20. **Cache/projection có watermark:** không mặc định Redis/Neo4j đã hội tụ sau DynamoDB write.
21. **Test theo deployment:** DynamoDB Local không chứng minh MRSC/MREC/DAX production behavior.
22. **Ghi nhận read contract ở adapter:** caller biết khi nào strong khả dụng, khi nào chỉ eventual.
23. **Có chiến lược đổi schema:** nếu cần strong query không được GSI đáp ứng, thiết kế lại table/lookup items.
24. **Có kịch bản failure:** Region failover, GSI lag, transaction conflict, throttle và hết deadline.

### 24.1. Tài liệu tham khảo chính thức

Nên đối chiếu các nguồn AWS theo phiên bản SDK, Region và chế độ table đang dùng:

- [DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html): bảng, LSI, GSI, Streams, strong và eventual reads.
- [Global tables: How they work](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/V2globaltables_HowItWorks.html): MREC, MRSC, giới hạn tính năng và cross-Region semantics.
- [DynamoDB transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html): `TransactGetItems`, isolation, conflicts và capacity.
- [DAX consistency models](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.consistency.html): item/query caches, pass-through strong reads và stale cache.
- [Query pagination](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html): `LastEvaluatedKey`, `ExclusiveStartKey`, pages rỗng.
- [Scanning tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Scan.html): `Scan`, pagination và chi phí.
- [Secondary indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/SecondaryIndexes.html): LSI vs GSI, key schema và propagation.
- [AWS SDK for Java 2.x DynamoDB examples](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/examples-dynamodb.html): request builders, Enhanced Client và error handling.

Tài liệu AWS được cập nhật theo thời gian; không lấy một bài blog về **global tables chỉ có MREC** để kết luận MRSC không tồn tại, cũng không lấy một tài liệu của Redis/Cassandra về consistency để suy ra DynamoDB. Phải kiểm tra service mode và capabilities thật sự đang chạy.

**Kết luận:** trong DynamoDB, `ConsistentRead` **không phải tùy chọn độc lập với tài nguyên**. Base table và LSI có thể hỗ trợ strong reads; GSI và Streams chỉ eventual; DAX là cache eventual và chuyển strong requests về DynamoDB; global tables phải phân biệt MREC với MRSC. Strong read của một item, `TransactGetItems` của nhiều items và snapshot nhiều pages là **ba hợp đồng khác nhau**. Một ứng dụng Java đúng sẽ chọn đường đọc theo bất biến nghiệp vụ, biết rõ target/index/Region, giới hạn capacity, xử lý propagation lag và lỗi trung thực, rồi kiểm thử tại loại deployment có những bảo đảm ấy.
