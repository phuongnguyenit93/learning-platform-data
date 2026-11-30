# Phân trang với khóa tiếp tục và xử lý phản hồi từng phần

Một endpoint Java gọi DynamoDB `Query` để lấy 30 hoạt động gần nhất của người học. Lần đầu nhận 12 item, một `LastEvaluatedKey` và mã HTTP thành công. Có phải DynamoDB chỉ có 12 item? **Không.** Query có thể đã chạm ngưỡng dung lượng/trần đánh giá của một lần gọi; hoặc `FilterExpression` loại phần lớn dữ liệu sau khi đọc. Một endpoint khác gọi `BatchWriteItem` để ghi 25 sự kiện, nhận HTTP thành công nhưng `UnprocessedItems` vẫn có 4 thao tác. Có phải cả 25 sự kiện đã được lưu? **Cũng không.**

Cả hai tình huống đều cần xử lý tiếp, nhưng **khác bản chất**:

- **`LastEvaluatedKey` → `ExclusiveStartKey`:** tiếp tục **duyệt** kết quả của `Query`/`Scan` ở vị trí dừng. Không phải danh sách tác vụ ghi thất bại.
- **`UnprocessedKeys` / `UnprocessedItems`:** những đơn vị đọc/ghi trong một **batch** mà DynamoDB **chưa xử lý**, cần thử lại đúng phần còn lại theo deadline và retry policy. Không phải cursor của một truy vấn.

Bài nằm trong chương **DynamoDB** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, trong bối cảnh ứng dụng Java truy cập các mô hình NoSQL gồm MongoDB (document), Redis (key–value), Cassandra (wide-column), Neo4j (graph) và đánh giá driver, đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và lỗi. DynamoDB là một dịch vụ key–value/document được quản lý, có các API và quota riêng. Trọng tâm bài là **AWS SDK for Java 2.x**, cách xây API phân trang có cursor an toàn, xử lý batch partial success, throttling, retry, tính đúng đắn khi dữ liệu thay đổi và quan sát vận hành.

> **Hợp đồng phải rõ:** “Một lời gọi DynamoDB thành công” **không nhất thiết** nghĩa “đã đọc hết tập kết quả” hay “mọi thành phần của batch đã xử lý”. Luôn kiểm tra **continuation key**, **unprocessed collections**, độ mới dữ liệu và khả năng lặp của thao tác.

## 1. Tình huống mẫu và mô hình khóa

Giả sử nền tảng học tập lưu một bảng `LearningActivity` với khóa:

- `PK` — partition key, ví dụ `USER#u42`.
- `SK` — sort key, ví dụ `ACT#2026-11-29T07:30:00Z#evt-900`.
- Các thuộc tính: `tenantId`, `eventType`, `lessonId`, `state`, `payload`.

Một truy vấn thường gặp: “Hiển thị hoạt động của user `u42` mới nhất trước, lọc `eventType=LESSON_COMPLETED`”. Khi dữ liệu phân theo khóa `PK=USER#u42`, `Query` có thể định vị item của user đó rồi duyệt theo `SK`.

| Khóa | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `PK` | Phân vùng logic truy cập theo user, thực tế nên bao gồm tenant khi cần | `TENANT#t1#USER#u42` |
| `SK` | Thứ tự truy cập và định danh item trong partition | `ACT#2026-11-29T07:30:00Z#evt-900` |
| `eventType` | Thuộc tính phục vụ hiển thị/lọc | `LESSON_COMPLETED` |
| `lessonId` | Mã bài học | `l03` |
| `state` | Trạng thái nghiệp vụ | `COMPLETED` |

Để hạn chế truy cập xuyên tenant, ví dụ thực hành sẽ dùng khóa `PK=TENANT#t1#USER#u42` thay vì chỉ `USER#u42`. `tenantId` phải xuất phát từ **ngữ cảnh xác thực**, không tin giá trị bất kỳ do caller yêu cầu. Một API list hoạt động có thể trả item được ủy quyền, nhưng **cursor cũng phải được ràng buộc với người dùng, tenant và truy vấn gốc**.

### 1.1. Kiểu dữ liệu của cursor không phải số trang

DynamoDB nhận vị trí tiếp tục dưới dạng **map từ tên thuộc tính khóa sang `AttributeValue`**. Ví dụ minh họa:

```json
{
  "PK": {"S": "TENANT#t1#USER#u42"},
  "SK": {"S": "ACT#2026-11-29T07:30:00Z#evt-900"}
}
```

Đây là hình thức DynamoDB JSON để dễ đọc; Java SDK v2 biểu diễn bằng `Map<String, AttributeValue>`. **Không** thay bằng offset `30` hoặc chỉ string của `SK` nếu bảng/index cần thêm thuộc tính khóa để tiếp tục chính xác. Cần giữ đầy đủ kiểu `S`/`N`/`B` và các thành phần khóa mà response thực trả.

## 2. Ba loại API và ba hợp đồng “chưa xong”

| API | Đơn vị công việc | Phản hồi cho biết chưa hoàn tất | Gọi tiếp bằng |
| --- | --- | --- | --- |
| `Query` | Duyệt item theo partition key/sort key của table/index | `LastEvaluatedKey` không rỗng | `ExclusiveStartKey` trên **cùng query shape** |
| `Scan` | Duyệt bảng hoặc index theo phạm vi scan | `LastEvaluatedKey` không rỗng | `ExclusiveStartKey` với cùng scan config/segment |
| `BatchGetItem` | Đọc một tập key đã biết | `UnprocessedKeys` có key | `BatchGetItem` mới chỉ với **những key chưa xử lý** |
| `BatchWriteItem` | Put/Delete từng item trong batch | `UnprocessedItems` có request | `BatchWriteItem` mới chỉ với **những thao tác chưa xử lý** |

Cả `Query` và `Scan` có thể trả item cùng khóa tiếp tục; `BatchGetItem` thì **không có cursor trên tập kết quả** mà trả danh sách key chưa xử lý. Một batch có 100 yêu cầu đọc và một Query có 100 item kết quả là hai cơ chế khác nhau.

### 2.1. “Đã trả HTTP 200” chỉ là điều kiện cần

Đối với `Query`, response thành công có thể là **page giữa**. Đối với `BatchGetItem` và `BatchWriteItem`, API có thể trả kết quả **thành công một phần** thay vì exception khi một số đơn vị quá tải hoặc không được xử lý. Các lỗi validation, thiếu quyền, payload không hợp lệ hoặc request bị throttling toàn bộ có thể vẫn ném exception.

Không thiết kế adapter:

```java
// Sai về ngữ nghĩa nếu tưởng một call là "toàn bộ công việc".
dynamoDbClient.query(request).items();
// Hoặc:
dynamoDbClient.batchWriteItem(batchRequest); // bỏ qua unprocessedItems()
```

Một adapter đúng phải trả **items và next cursor** hoặc **số thành công/chưa xử lý**, và đưa ra retry/error policy tương ứng.

## 3. `Query` phân trang theo `LastEvaluatedKey`

`Query` trả tối đa lượng item của một **service page khoảng 1 MB** (hoặc dừng sớm bởi `Limit`). Để đọc tiếp, lấy `LastEvaluatedKey` của page hiện tại rồi gửi nó như `ExclusiveStartKey` trong request tiếp theo, giữ nguyên các tham số xác định truy vấn.

```mermaid
sequenceDiagram
    participant J as Java API
    participant D as DynamoDB
    J->>D: Query(PK=user42, Limit=25)
    D-->>J: Items page 1 + LastEvaluatedKey=K1
    J->>D: Query(PK=user42, ExclusiveStartKey=K1)
    D-->>J: Items page 2 + LastEvaluatedKey=K2
    J->>D: Query(PK=user42, ExclusiveStartKey=K2)
    D-->>J: Items page 3 + no LastEvaluatedKey
    Note over J,D: Hết tập dữ liệu được duyệt theo query này
```

**Quy tắc chuẩn:**

1. Gọi `Query` với `KeyConditionExpression` hợp lệ.
2. Đọc `response.items()` của **page hiện tại**.
3. Nếu `response.lastEvaluatedKey()` là map **không rỗng**, có thể gọi `Query` tiếp, đặt `exclusiveStartKey(lastEvaluatedKey)`.
4. Lặp cho tới khi `LastEvaluatedKey` **vắng hoặc rỗng**, hoặc cho tới khi **ngân sách API** đã hết.
5. Khi không còn `LastEvaluatedKey`, tập duyệt theo query hiện tại đã kết thúc **tại thời điểm thực hiện các request**.

**Điểm dễ bỏ sót:** `LastEvaluatedKey` không rỗng **không chắc** sau nó sẽ còn item **khớp filter**. Có thể chỉ còn những item bị lọc hoặc page kế tiếp không trả item. Điều kiện chắc chắn đã tới cuối là **không còn continuation key**. Không thể đoán bằng `items.size()`, `Count` hoặc mã trạng thái.

### 3.1. `ExclusiveStartKey` bỏ qua item ở ranh giới trang

`LastEvaluatedKey` thể hiện vị trí **item cuối được đánh giá** ở page trước, không nhất thiết item cuối *được trả cho client* nếu có filter. `ExclusiveStartKey` bắt đầu sau vị trí đó theo semantics API, tránh gửi lại chính item biên khi dataset ổn định.

Không tự cộng chuỗi thời gian/UUID để “bước sang trang mới”: thứ tự khóa có thể gồm nhiều thành phần và các kiểu attribute khác nhau. Dùng nguyên map khóa tiếp tục mà DynamoDB trả về.

### 3.2. Không dùng offset pagination như SQL

DynamoDB `Query` không có phép `OFFSET 10000` để nhảy tới trang thứ 500 một cách tổng quát. Cursor theo vị trí khóa cho phép đi tiếp theo đường truy cập đã chọn. Nếu UI yêu cầu “tới trang 500”, cần:

- Thiết kế lưu cursor cho các mốc trang nếu nghiệp vụ thực sự cần.
- Hoặc chuyển UX sang **Next/Load more**.
- Hoặc dùng read model/search/analytics phù hợp nếu cần truy vấn tùy ý có nhiều sort/filter.

Đọc 10.000 item rồi bỏ 9.980 item đầu để giả lập offset vẫn tiêu tốn đọc/capacity và latency.

## 4. Page 1 MB, `Limit` và `FilterExpression`: ba con số khác nhau

Một `Query` hay `Scan` giới hạn khối lượng dữ liệu DynamoDB đánh giá mỗi lần theo mốc **1 MB**, hoặc ít hơn theo `Limit`. Quan trọng: `FilterExpression` áp dụng **sau khi đọc/đánh giá** tập item của page.

Ví dụ:

```text
Query PK = TENANT#t1#USER#u42
Limit = 20
FilterExpression eventType = LESSON_COMPLETED

Server đánh giá 20 item theo khóa:
    18 item LESSON_VIEWED
     2 item LESSON_COMPLETED

Response:
    ScannedCount = 20
    Count = 2
    Items = 2 item
    LastEvaluatedKey = có thể có
```

| Thành phần | Ý nghĩa | Điều không nên suy ra |
| --- | --- | --- |
| `Limit=20` | Tối đa 20 item được **đánh giá** cho lần Query trước filter/giới hạn dung lượng | Không hứa 20 item sau filter |
| Mốc 1 MB | Trần page phía service theo dữ liệu xử lý | Không hứa một response đã hết kết quả |
| `ScannedCount=20` | Số item được xem/đánh giá trước filter trong **page này** | Không phải tổng hàng cả bảng |
| `Count=2` | Số item đáp ứng filter trong **page này** | Không phải số item còn ở các page sau |
| `Items.size()=2` | Số item thực sự trả về | Không nói `LastEvaluatedKey` có hay không |
| `LastEvaluatedKey` | Điểm tiếp tục duyệt theo khóa | Không phải một item đã thất bại để retry |

Mặc dù có `ScannedCount`, một `Query` với `KeyConditionExpression` theo partition key **không đồng nghĩa Scan toàn bảng**. Tên metric phản ánh số item được đánh giá trước lọc; phạm vi chính là đường `Query` theo khóa/index.

### 4.1. Có thể nhận trang rỗng nhưng chưa kết thúc

```json
{
  "Items": [],
  "Count": 0,
  "ScannedCount": 25,
  "LastEvaluatedKey": {
    "PK": {"S": "TENANT#t1#USER#u42"},
    "SK": {"S": "ACT#2026-11-28T11:00:00Z#evt-850"}
  }
}
```

Trang này không có item **qua filter**, nhưng 25 item đã được đánh giá; tiếp tục từ `LastEvaluatedKey` để tìm những item tiếp theo. **Không** dùng `if (items.isEmpty()) break;` vì sẽ mất dữ liệu phía sau.

### 4.2. `FilterExpression` không phải lối tắt giảm chi phí đọc

Nếu muốn hiển thị activity `LESSON_COMPLETED` thường xuyên, một filter trên `eventType` có thể phải đọc hàng loạt item `LESSON_VIEWED` rồi loại. `FilterExpression` không làm giảm RCU đọc dữ liệu đã được đánh giá như một key condition chọn lọc.

Thiết kế truy cập khác có thể dùng:

- `SK` được định dạng theo event type và thời gian khi phù hợp **query quan trọng**.
- **GSI** có partition/sort key phục vụ access pattern, chấp nhận semantics nhất quán của GSI.
- Bảng/read model riêng theo người học + loại event + khoảng thời gian.
- Job phân tích ngoài request path cho câu hỏi ad hoc.

Không tạo GSI tùy tiện: nó có chi phí ghi, dung lượng và có thể tạo hot partition, cần đo theo workload.

### 4.3. `ProjectionExpression` giảm payload, không tự giảm RCU đọc item

Ví dụ chỉ trả `PK`, `SK`, `eventType`:

```text
ProjectionExpression = "PK, SK, eventType"
```

Projection giúp giảm **bytes trả về**/chi phí map DTO, nhưng **không** làm một `Query` trên bảng dùng ít RCU hơn chỉ vì trả ít attribute, do read capacity dựa trên kích thước item được đọc (và consistency). Trên index, projected attributes/index item size có ảnh hưởng riêng, phải xem layout index. Đừng trộn “tiết kiệm network” với “giảm read capacity” của bảng.

## 5. `KeyConditionExpression` và thứ tự sort key quyết định phân trang ổn định hơn

Với bảng có `PK`, `SK`, ta nên dùng query có điểm neo rõ ràng:

```text
PK = TENANT#t1#USER#u42
SK begins_with ACT#
Order: ScanIndexForward=false  // đảo chiều sort key
Limit: 25
```

DynamoDB `Query` trả item theo thứ tự **sort key**. `ScanIndexForward=false` cho phép lấy theo thứ tự giảm dần trong phạm vi điều kiện; nó không phải sort theo attribute `updatedAt` bất kỳ. Nếu cần “mới nhất trước”, `SK` phải mã hóa một thứ tự tương thích, ví dụ thời gian chuẩn hóa ISO-8601 + ID phân biệt khi trùng timestamp.

**Cảnh báo:** ngay cả một query đã sắp theo khóa cũng không có snapshot bất biến xuyên nhiều lời gọi. Item có thể được thêm/xóa hoặc sửa khóa (thực tế là xóa/tạo lại item theo khóa mới) giữa hai page.

### 5.1. Table, LSI và GSI khác nhau về consistency

- `Query` trên **base table** có thể yêu cầu `ConsistentRead=true` nếu nghiệp vụ cần read mạnh hơn trong phạm vi API hỗ trợ.
- `Query` trên **local secondary index (LSI)** hỗ trợ lựa chọn strongly consistent read theo quy tắc DynamoDB.
- `Query` trên **global secondary index (GSI)** **chỉ eventual consistency**; đặt `ConsistentRead=true` cho GSI không phải cách sửa lag index, có thể bị từ chối.

Một query GSI có continuation key có thể cần **thuộc tính khóa của index và base table**, vì vậy đừng tự rút gọn cursor thành hai string cột của bảng theo suy đoán. **Giữ nguyên map `LastEvaluatedKey`** và khóa nó với tên index/query shape.

### 5.2. `ConsistentRead=true` không tạo snapshot toàn hành trình

Strongly consistent read có ý nghĩa ở từng lần đọc được DynamoDB hỗ trợ; nó **không** cung cấp một snapshot nhất quán tại thời điểm đầu tiên xuyên nhiều trang `Query` hay `Scan`. Một item vừa thêm có thể xuất hiện hoặc không xuất hiện tùy vị trí và thời điểm; item vừa xóa có thể làm tập kết quả thay đổi. Nếu nghiệp vụ đòi báo cáo cố định “đúng dữ liệu lúc 12:00”, cần thiết kế snapshot/export/versioned dataset riêng, không chỉ tăng `ConsistentRead`.

## 6. Java SDK 2.x: đọc đúng một trang Query

Đoạn mã dùng `software.amazon.awssdk.services.dynamodb.DynamoDbClient`. Client được quản lý lâu dài ở tầng infrastructure (region, credentials, HTTP timeout, retry mode theo môi trường), không tạo client mới cho mỗi HTTP request.

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

import java.util.List;
import java.util.Map;

record ActivityPage(
    List<Map<String, AttributeValue>> items,
    Map<String, AttributeValue> continuationKey,
    int count,
    int scannedCount
) {}

final class ActivityStore {
    private final DynamoDbClient db;
    private final String tableName;

    ActivityStore(DynamoDbClient db, String tableName) {
        this.db = db;
        this.tableName = tableName;
    }

    ActivityPage readOnePage(
            String tenantId,
            String userId,
            Map<String, AttributeValue> startKey,
            int requestedLimit) {

        int limit = Math.max(1, Math.min(requestedLimit, 100));
        String pk = "TENANT#" + tenantId + "#USER#" + userId;

        QueryRequest.Builder request = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression("PK = :pk")
            .expressionAttributeValues(Map.of(
                ":pk", AttributeValue.builder().s(pk).build()
            ))
            .scanIndexForward(false)
            .limit(limit)
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

        if (startKey != null && !startKey.isEmpty()) {
            request.exclusiveStartKey(startKey);
        }

        QueryResponse response = db.query(request.build());
        Map<String, AttributeValue> next =
            response.lastEvaluatedKey() == null
                ? Map.of()
                : response.lastEvaluatedKey();

        return new ActivityPage(
            List.copyOf(response.items()),
            next,
            response.count(),
            response.scannedCount()
        );
    }
}
```

**Tính chất:**

- Method gọi **một** `Query`, nên trả **một service page** và continuation key, không âm thầm tải hết dữ liệu.
- `limit` đặt số item **được đánh giá** (tối đa 100 ở adapter minh họa), không bảo đảm 100 kết quả sau filter hoặc dưới 1 MB.
- `startKey` là map `AttributeValue` **chỉ được nhận từ nguồn đã xác thực và cùng query shape**; code này ở tầng datastore, không được chuyển map thô từ HTTP vào.
- `scanIndexForward(false)` có ý nghĩa vì bảng ví dụ có `SK`. Với query khác, phải khớp định nghĩa index.
- `returnConsumedCapacity(TOTAL)` giúp quan sát RCU tiêu thụ, không tự giảm chi phí.
- Nếu map `next` rỗng, hết kết quả theo hành trình truy vấn; nếu khác rỗng, client có thể yêu cầu trang tiếp.
- Java cần DTO conversion và kiểm tra tenant/authorization riêng. Không trả `Map<String,AttributeValue>` trực tiếp trong HTTP response công khai.

### 6.1. Vì sao không có `offset` trong method?

Continuation key đóng vai trò vị trí tiếp theo trong thứ tự truy cập; một map khóa giúp DynamoDB tiếp tục mà không phải tính offset. Trong frontend, tên nên là `nextCursor` hoặc `nextToken`, không gọi `pageNumber` nếu không có cơ chế cố định nội dung các page.

## 7. SDK paginator: tiện cho xử lý toàn tập, dễ gây đọc quá mức nếu dùng sai

AWS SDK for Java 2.x hỗ trợ paginator cho các API như `queryPaginator`:

```java
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

QueryRequest request = QueryRequest.builder()
    .tableName("LearningActivity")
    .keyConditionExpression("PK = :pk")
    .expressionAttributeValues(Map.of(
        ":pk",
        AttributeValue.builder()
            .s("TENANT#t1#USER#u42").build()
    ))
    .limit(50)
    .build();

for (QueryResponse servicePage : db.queryPaginator(request)) {
    // Mỗi lần lặp có thể gọi thêm DynamoDB khi cần.
    processServicePage(servicePage);
}
```

`db` và `processServicePage` là các dependency/handler của ví dụ. Paginator tự lấy `LastEvaluatedKey` và dùng cho request tiếp; hữu ích cho batch job hoặc export có giới hạn rõ.

**Bẫy thường gặp:**

- `limit(50)` trên request là **giới hạn item đánh giá mỗi service page**, không phải “toàn bộ job chỉ đọc 50 item”.
- Một vòng `for` đi hết paginator sẽ **tiếp tục gọi DynamoDB tới cuối**, có thể đọc hàng triệu item nếu partition lớn.
- Với `FilterExpression`, nhiều service page có thể trả ít hoặc 0 item; paginator vẫn tiếp tục dựa trên continuation key.
- `forEach`, `stream`, `items()` và paginator async có semantics tiêu thụ/backpressure riêng; đừng materialize toàn bộ kết quả chỉ để lấy vài item.
- Nếu người dùng cần **một trang UI với next cursor**, gọi một `Query` có kiểm soát thường dễ kiểm soát **số lượt đọc** và chi phí hơn là duyệt paginator không giới hạn.

### 7.1. Async paginator không tự miễn giới hạn tải

`DynamoDbAsyncClient.queryPaginator(request)` cung cấp các publisher để xử lý page/item theo cơ chế bất đồng bộ. Consumer cần **giới hạn subscription, deadline, số page/row và xử lý hủy**. Không coi `async` nghĩa là ít RCU hoặc không thể tạo backlog. Một publisher bị tiêu thụ đến cuối vẫn có thể phát sinh hàng loạt API requests.

## 8. Cursor cho HTTP: opaque, có ràng buộc và có hạn dùng

Không nên để frontend gửi raw `LastEvaluatedKey` và tùy ý thay đổi `tenantId`, `indexName`, `FilterExpression` hoặc sort order. Cursor là **trạng thái tiếp tục của một truy vấn cụ thể**, không phải giấy phép truy cập thêm dữ liệu.

Một next-token có thể lưu, ví dụ:

```json
{
  "version": 1,
  "tenantId": "t1",
  "userId": "u42",
  "table": "LearningActivity",
  "index": null,
  "queryFingerprint": "hash-of-approved-query-and-sort",
  "lastEvaluatedKey": {
    "PK": {"S": "TENANT#t1#USER#u42"},
    "SK": {"S": "ACT#2026-11-29T07:30:00Z#evt-900"}
  },
  "issuedAt": 1795940000,
  "expiresAt": 1795940300
}
```

**Đây là payload giải thích cấu trúc**, không phải token thực để dùng trong production; timestamp ví dụ chỉ có tính minh họa. Phải bảo vệ token trước thay đổi tùy tiện bằng **HMAC có kiểm tra chữ ký** hoặc **mã hóa/xác thực AEAD**, hoặc lưu state phía server và cấp ID token ngẫu nhiên khó đoán. Base64 đơn thuần **không phải bảo mật**.

Một hợp đồng cursor nên có:

1. `version` để có thể thay đổi format.
2. Identity/scope: tenant, principal/user, loại endpoint, quyền và policy cần thiết.
3. Query fingerprint: partition key, index, sort order, filter, projection và các điều kiện chi phối đường truy cập.
4. `LastEvaluatedKey` **đầy đủ kiểu AttributeValue** và không bị Java chuyển nhầm giữa string/number/binary.
5. `issuedAt`, `expiresAt`, giới hạn TTL, và chiến lược rotation secret/key.
6. Mức page size đã phê duyệt; nếu API cho thay đổi limit, phải định nghĩa có hợp lệ giữa các page không.
7. Giới hạn kích thước token để chống input abuse và cơ chế báo `INVALID_CURSOR` thay vì log token nhạy cảm.

### 8.1. Các bước kiểm tra token trước mỗi lời gọi

```text
HTTP GET /activities?limit=25&cursor=opaque-token
  -> Xác thực principal + tenant từ session/token đăng nhập
  -> Giải mã/verify MAC của cursor, check version/TTL
  -> So khớp tenant, principal, endpoint, query fingerprint
  -> So khớp giới hạn page-size và chính sách quyền hiện tại
  -> Lấy full LastEvaluatedKey đã bảo vệ
  -> Query với ExclusiveStartKey trên đúng table/index
  -> Trả DTO + token mới (nếu còn continuation key)
```

**Không tin cursor như dữ liệu thẩm quyền:** ngay cả token hợp lệ vẫn cần **authorization hiện tại**; quyền của một user có thể đã bị thu hồi sau khi token được phát hành. Nếu token chứa PK/ID nhạy cảm, HMAC chỉ chống sửa, **không giữ bí mật nội dung** nếu payload được base64-encoded; dùng AEAD hoặc server-side cursor state khi cần ẩn giá trị.

### 8.2. Không sử dụng cursor của query A cho query B

Một `LastEvaluatedKey` từ `GSI1`, `Scan` hay query có `PK=t1/u42` không thể tùy tiện dùng cho query `PK=t1/u55`. Sai query shape có thể gây lỗi validation, trả dữ liệu không mong muốn hoặc sai boundary. Client phải xem token là **opaque string**, và server phải từ chối token không khớp request hiện tại.

## 9. Điền đủ trang UI khi có FilterExpression mà không tạo vòng lặp vô hạn

Giả sử UI muốn tối đa **20 activity đã hoàn thành**. Một `Query` với `Limit=20` và `FilterExpression eventType=COMPLETED` có thể chỉ trả 3 item. Có thể tiếp tục đọc vài service page để cố **lấp đầy** trang UI, nhưng phải có **ngân sách**.

```mermaid
flowchart TD
  A["Nhận limit UI=20 và cursor đã xác thực"] --> B["items=[]; calls=0"]
  B --> C{"Đã đủ 20, hết cursor, hay hết budget?"}
  C -->|Đủ/hết| Z["Trả items + cursor còn lại"]
  C -->|Còn phép gọi| D["Query Limit <= số item còn thiếu"]
  D --> E["Append items; cập nhật LastEvaluatedKey"]
  E --> F["Đếm Count/ScannedCount/capacity"]
  F --> C
```

Những ràng buộc:

- `Query Limit` giới hạn số item **đánh giá trước filter**, nên `Limit ≤ số item UI còn thiếu` đảm bảo một service response không thể chứa nhiều hơn số slot còn trống (với query mẫu). Điều này tránh **cắt bỏ bớt item trong một service page** rồi làm mất vị trí tiếp tục.
- Có thể xuất hiện nhiều page rỗng nhưng còn `LastEvaluatedKey`; không dừng chỉ vì response `Items` rỗng.
- Bắt buộc có `maxServiceCalls`, `maxCapacity`, `deadline` và max response bytes. Nếu hết budget trước khi đủ 20, trả **trang ngắn + cursor** hoặc trạng thái partial có hợp đồng rõ.
- Nếu thực sự muốn tiếp tục query sau khi page đã đủ, **không** gọi thêm rồi bỏ reply vì như vậy sẽ làm mất item đã vượt ranh giới.
- Tránh filter tốn kém cho API nóng bằng cách mô hình lại access pattern theo key/GSI khi cần.

### 9.1. Ví dụ Java đọc nhiều service page với ngân sách

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record FilledPage(
    List<Map<String, AttributeValue>> items,
    Map<String, AttributeValue> nextKey,
    int serviceCalls,
    int evaluatedItems
) {}

static FilledPage readCompletedWithinBudget(
        DynamoDbClient db,
        String tableName,
        String pk,
        Map<String, AttributeValue> fromKey,
        int desiredItems,
        int maxServiceCalls) {

    if (desiredItems < 1 || desiredItems > 50 ||
        maxServiceCalls < 1 || maxServiceCalls > 10) {
        throw new IllegalArgumentException("Invalid page budget");
    }

    List<Map<String, AttributeValue>> collected =
        new ArrayList<>();
    Map<String, AttributeValue> cursor =
        fromKey == null ? Map.of() : fromKey;

    boolean finished = false;
    int calls = 0;
    int evaluated = 0;

    while (calls < maxServiceCalls &&
           collected.size() < desiredItems && !finished) {

        int remaining = desiredItems - collected.size();
        QueryRequest.Builder builder = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression("PK = :pk")
            .filterExpression("#etype = :type")
            .expressionAttributeNames(Map.of(
                "#etype", "eventType"))
            .expressionAttributeValues(Map.of(
                ":pk", AttributeValue.builder().s(pk).build(),
                ":type", AttributeValue.builder()
                    .s("LESSON_COMPLETED").build()
            ))
            .scanIndexForward(false)
            .limit(remaining);

        if (!cursor.isEmpty()) {
            builder.exclusiveStartKey(cursor);
        }

        QueryResponse response = db.query(builder.build());
        calls++;
        evaluated += response.scannedCount();
        collected.addAll(response.items());

        cursor = response.lastEvaluatedKey() == null
            ? Map.of()
            : response.lastEvaluatedKey();
        finished = cursor.isEmpty();
    }

    return new FilledPage(
        List.copyOf(collected),
        cursor,
        calls,
        evaluated
    );
}
```

Đây là **thuật toán minh họa**, chưa có deadline thời gian, HMAC cursor, đo consumed capacity, exception handling, auth hay fallback. Điểm chính là **dừng hữu hạn** và **không bỏ item**: mỗi lượt có `Limit ≤ remaining` nên không phải lấy 30 item rồi chỉ trả 20, mất 10 item cuối khi dùng continuation key đã nhảy qua chúng.

Một API thực tế phải kiểm soát deadline từ HTTP ingress và số RCU tiêu thụ. Nếu `maxServiceCalls` đạt trước khi đủ 20 item, **không đổi kết quả thành lỗi Not Found**; trả một trang hợp lệ nhưng ngắn cùng next token, hoặc response policy cụ thể.
## 10. Dữ liệu thay đổi giữa các trang: cursor không phải snapshot

`LastEvaluatedKey` là **vị trí duyệt**, không phải ID của một phiên snapshot. Trong lúc Java đọc page 1, có thể có request khác thêm activity mới, cập nhật thuộc tính hoặc xóa item. Page 2 sau đó đọc trên trạng thái đã thay đổi.

Ví dụ với `ScanIndexForward=false` (mới nhất trước):

```text
T0: page 1 trả SK=ACT#100, ACT#099, ACT#098; cursor=ACT#098.
T1: một event mới được ghi với SK=ACT#101.
T2: page 2 bắt đầu sau ACT#098 theo chiều giảm.
T3: event ACT#101 không nằm trong page 2; người dùng
    không thấy item mới trừ khi tải lại từ đầu.
```

Đây có thể là hành vi mong muốn cho feed “load more”: item mới hiển thị khi refresh đầu danh sách. Nhưng nếu nghiệp vụ cần **snapshot báo cáo cố định**, đó là yêu cầu khác.

### 10.1. Những rủi ro cần ghi trong hợp đồng

- Item mới có khóa xếp **trước cursor** có thể không xuất hiện ở các page kế tiếp.
- Item bị xóa giữa hai lần query có thể vắng ở page sau.
- Một field lọc `eventType` thay đổi có thể khiến item đi vào/ra tập kết quả.
- Một item bị “đổi sort key” thực chất tạo/xóa item dưới khóa khác, có thể gây khó định nghĩa trùng/bỏ sót.
- GSI cập nhật theo eventual consistency; page có thể thấy trạng thái index chưa đồng bộ với bảng.
- Một client dùng lại cùng cursor nhiều lần có thể nhận kết quả khác nếu dữ liệu đã thay đổi.

**Không hứa** “mọi item tồn tại tại T0 sẽ được trả chính xác một lần” chỉ vì có `LastEvaluatedKey`. Nếu nghiệp vụ cần phạm vi thời gian cố định, có thể thêm **high-water mark** trong sort key/query, nhưng ngay cả mốc thời gian cũng không tự tạo snapshot đồng bộ nếu có các mutation backfill/late arrival hoặc GSI lag. Phải xác định ràng buộc ghi và sử dụng phiên dữ liệu snapshot/export phù hợp.

### 10.2. Dedupe khi tổng hợp nhiều page

Trong UI, có thể gộp theo **khóa item ổn định** (`PK`/`SK` hoặc event ID duy nhất) để tránh hiển thị trùng do retry/làm mới/các thay đổi dữ liệu. Nhưng dedupe ở client chỉ sửa trải nghiệm hiển thị; nó **không** chứng minh không bỏ sót item hoặc dữ liệu đã mới nhất.

Nếu cần số liệu tài chính/điểm thưởng chuẩn, không đếm số item vừa fetch qua nhiều page đang thay đổi làm số chính xác tuyệt đối. Sử dụng nguồn dữ liệu có consistency/reporting contract rõ hơn.

## 11. `Scan` cũng phân trang nhưng có rủi ro truy cập rộng

`Scan` đọc item từ một bảng hoặc index theo cơ chế scan, hữu ích cho job backfill, kiểm tra dữ liệu hoặc export có kiểm soát. Khác với `Query` có `KeyConditionExpression` định vị partition, `Scan` có thể đọc **rất nhiều partition**, tiêu thụ capacity lớn.

```java
import software.amazon.awssdk.services.dynamodb.model.ScanRequest;
import software.amazon.awssdk.services.dynamodb.model.ScanResponse;

ScanRequest.Builder builder = ScanRequest.builder()
    .tableName("LearningActivity")
    .limit(100);

if (scanCursor != null && !scanCursor.isEmpty()) {
    builder.exclusiveStartKey(scanCursor);
}

ScanResponse response = db.scan(builder.build());
var items = response.items();
var nextKey = response.lastEvaluatedKey();
```

`db` và `scanCursor` là các biến được cấp bởi adapter trong ví dụ. Với `Scan`:

- Một service request cũng có giới hạn **1 MB trước filter** và có thể trả `LastEvaluatedKey`.
- Phải giữ các tham số scan tương ứng khi dùng `ExclusiveStartKey`.
- `FilterExpression` không biến full scan thành lookup theo key và không giảm lượng đọc đã đánh giá.
- `ScannedCount` và `Count` là **số của page hiện tại**.
- `ConsistentRead=true` (khi áp dụng cho table/index hỗ trợ) **không tạo snapshot cô lập cho toàn scan**.
- Trên dữ liệu lớn, tránh chạy một vòng `Scan` không giới hạn ngay trong request của người dùng. Nên có job, checkpoint, hạn mức đọc và kiến trúc phù hợp.

### 11.1. Parallel Scan có nhiều cursor độc lập

DynamoDB có khả năng **parallel scan** bằng `Segment` và `TotalSegments`. Đây không phải một query có nhiều worker dùng chung cursor. Mỗi segment là một đường scan riêng:

```text
TotalSegments=4
  segment 0: startKey0 -> lastEvaluatedKey0
  segment 1: startKey1 -> lastEvaluatedKey1
  segment 2: startKey2 -> lastEvaluatedKey2
  segment 3: startKey3 -> lastEvaluatedKey3
```

Khi resume một segment, phải giữ **cùng Segment và TotalSegments**, sử dụng `ExclusiveStartKey` của chính segment đó. Cần checkpoint riêng, tránh nhiều worker ghi đè state và tránh tăng đồng thời quá mức gây throttling/hot partitions. Parallel scan cải thiện một số bài toán throughput nhưng tiêu thụ capacity và có thể ảnh hưởng workload online.

### 11.2. `Scan` không đảm bảo thứ tự nghiệp vụ toàn bảng

`Scan` không phải “`Query` của toàn bộ bảng được sắp theo `SK`”. Nếu user cần “20 activity mới nhất của tất cả user”, scan rồi sort toàn Java là access pattern khác, có thể quá đắt. Nên có GSI/read model theo tenant + ngày/bucket với sort key rõ ràng, hoặc hệ phân tích/search theo mục tiêu.

## 12. `BatchGetItem`: phản hồi một phần bằng `UnprocessedKeys`

Khi đã biết 30 khóa item cần lấy từ DynamoDB, `BatchGetItem` giúp yêu cầu đọc nhiều key trong một call; nó **không** chạy một truy vấn có `KeyConditionExpression` hay cung cấp sort order giữa các response.

Theo giới hạn API DynamoDB thông dụng:

| Giới hạn/thuộc tính | `BatchGetItem` |
| --- | --- |
| Số item/key mỗi request | Tối đa **100** item |
| Tổng kích thước dữ liệu trả về | Tối đa **16 MB** |
| Giới hạn có thể gây partial result | Khối lượng >16 MB, quota/throughput, >1 MB cho một partition, lỗi nội bộ |
| Kết quả thành công | `Responses`: map table → danh sách items |
| Kết quả chưa xử lý | `UnprocessedKeys`: map table → `KeysAndAttributes` cần gửi lại |
| Thứ tự output | **Không đảm bảo** giống thứ tự input |
| Key không tồn tại | Không có item tương ứng trong `Responses` |
| Read consistency | Có thể chọn `ConsistentRead` cho từng table theo API |
| Atomicity toàn batch | **Không** có một snapshot/transaction chung cho 100 key |

Ví dụ: Java yêu cầu 100 key; DynamoDB trả 73 item, `UnprocessedKeys` có 20 key; **7 key còn lại có thể không tồn tại** (giả sử không có duplicate và read responses được hiểu đúng). Không được chỉ nhìn `Responses.size()=73` rồi tự coi 27 key đều thiếu dữ liệu.

### 12.1. Hai loại thiếu cần phân biệt

1. **Unprocessed:** DynamoDB **chưa thực hiện** lượt đọc cho một số key; phải thử lại các key đó nếu còn ngân sách.
2. **Not found:** Sau khi tất cả key đã được xử lý, key không có item ở response tương ứng; tùy consistency và dữ liệu đồng thời, có thể xem là không thấy item tại lượt đọc đó.

Dedupe input keys và giữ mapping key → item ở Java. Đặc biệt, nếu `ProjectionExpression` bỏ `PK` hoặc `SK`, client có thể không nhận ra item thuộc request key nào. **Luôn yêu cầu đủ các thuộc tính khóa** khi cần ghép result về input.

### 12.2. `BatchGetItem` không phải paginator của `Query`

`UnprocessedKeys` không xác định “trang kế tiếp theo sort key”; nó xác định **những key từ chính tập đầu vào** chưa xử lý. Gửi lại `UnprocessedKeys` không làm hệ thống tự duyệt qua những activity chưa từng có trong input. Khi mục tiêu là “liệt kê activity theo user và thời gian”, dùng `Query`; khi mục tiêu là “lấy chính 80 item với ID đã biết”, dùng `BatchGetItem`.

## 13. Java SDK 2.x: retry đúng `UnprocessedKeys`, có backoff

Đoạn code dưới trình bày vòng lặp **bounded retry** cho BatchGet. Nó giả định tập input hợp lệ, tối đa 100 keys, có một bảng và không duplicate, và được gọi trong một worker/request đã có authorization.

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

record BatchGetOutcome(
    List<Map<String, AttributeValue>> found,
    Map<String, KeysAndAttributes> stillUnprocessed,
    int attempts
) {}

static BatchGetOutcome batchGetBounded(
        DynamoDbClient db,
        Map<String, KeysAndAttributes> input,
        int maxAttempts,
        long deadlineNanos) throws InterruptedException {

    if (maxAttempts < 1 || maxAttempts > 5) {
        throw new IllegalArgumentException("Invalid attempts");
    }

    Map<String, KeysAndAttributes> pending = input;
    List<Map<String, AttributeValue>> found = new ArrayList<>();
    int attempts = 0;

    while (!pending.isEmpty() &&
           attempts < maxAttempts &&
           System.nanoTime() < deadlineNanos) {

        BatchGetItemResponse response = db.batchGetItem(
            BatchGetItemRequest.builder()
                .requestItems(pending)
                .returnConsumedCapacity(
                    ReturnConsumedCapacity.TOTAL)
                .build()
        );

        attempts++;
        response.responses().values().forEach(found::addAll);

        // CHỈ gửi lại các key DynamoDB chưa xử lý.
        pending = response.unprocessedKeys();

        if (!pending.isEmpty() &&
            attempts < maxAttempts) {
            long maxSleepMs = Math.min(
                400L,
                25L << (attempts - 1));
            long sleepMs =
                ThreadLocalRandom.current()
                    .nextLong(maxSleepMs + 1);
            long remainingMs = Duration.ofNanos(
                Math.max(0L, deadlineNanos - System.nanoTime())
            ).toMillis();

            if (remainingMs < 1) break;
            Thread.sleep(Math.min(sleepMs, remainingMs));
        }
    }

    return new BatchGetOutcome(
        List.copyOf(found),
        pending,
        attempts
    );
}
```

**Đọc code theo đúng ngữ nghĩa:**

- `pending` là **`UnprocessedKeys`**, không phải “toàn bộ keys chưa tìm thấy”.
- `response.responses()` chỉ chứa item thực sự trả về; cần map vào requested key bằng đầy đủ PK/SK, không dựa vào thứ tự của list.
- Nếu `pending` vẫn không rỗng sau `maxAttempts`/deadline, **trả trạng thái chưa hoàn thành**, không xóa pending và tuyên bố tất cả key đã được đọc.
- `Thread.sleep` ở ví dụ áp dụng cho sync adapter và phải chạy ở nơi cho phép chặn thread. Trong reactive/async service nên dùng non-blocking scheduler và backpressure tương ứng.
- Đây là vòng retry riêng cho **response partial success**. Nếu `db.batchGetItem(...)` **ném exception** hoặc timeout, xử lý qua policy exception/unknown outcome phù hợp; không nên mặc định retry vô hạn hay nuốt lỗi.
- Phải theo dõi số RCU, số attempts, bảng/key nóng, và đảm bảo overall deadline đã gồm cả SDK retry bên trong và sleep của ứng dụng.

### 13.1. Không đếm thiếu bằng độ dài `Responses` trước khi kiểm tra pending

Một batch request có 100 key, response trả 65 item và 30 `UnprocessedKeys`:

```text
Requested  = 100
Returned   = 65
Unprocessed= 30
Potentially not found = 5
```

Đó là cách **phân loại trực giác** khi input là 100 key phân biệt, không phải tính toán tổng quát cho nhiều table/duplicate/projection. Muốn kết luận key nào not found, phải xác định **tập key đã xử lý nhưng không có item**, sau khi đã khử trùng input và tập hợp response theo khóa.

### 13.2. Chọn consistent read có chủ đích

`KeysAndAttributes` có thể cấu hình `consistentRead(true)` cho từng table khi cần. Điều đó tăng một số bảo đảm đọc nhưng **không tạo atomic snapshot** cho BatchGet giữa nhiều item. Nếu 100 item đang đồng thời được ghi, chúng có thể phản ánh các mốc thời gian khác nhau. Khi cần một trạng thái đa-item với transaction semantics, phải xem khả năng và giới hạn của `TransactGetItems`/mô hình dữ liệu, không gắn một cờ vào BatchGet rồi suy mọi thứ được chụp cùng một lúc.

## 14. `BatchWriteItem`: thành công từng Put/Delete, không phải all-or-nothing

`BatchWriteItem` nhận một nhóm `PutRequest`/`DeleteRequest`. Nó hữu ích cho nhập dữ liệu hoặc ghi read model theo lô, **không phải transaction** cho toàn bộ nhóm.

| Quy tắc | Ý nghĩa |
| --- | --- |
| Số thao tác trong một call | Tối đa **25** Put/Delete |
| Kích thước toàn request | Tối đa **16 MB** theo biểu diễn request |
| Giới hạn từng item | Tối đa **400 KB** ở dạng item lưu trữ; JSON wire representation có thể lớn hơn |
| Update | **Không hỗ trợ UpdateItem**; Put cùng khóa có thể thay toàn item |
| Điều kiện | Không hỗ trợ điều kiện riêng `ConditionExpression` cho từng Put/Delete trong batch |
| Atomicity | **Từng Put/Delete riêng lẻ** có ngữ nghĩa nguyên tử; toàn batch **không** |
| Phần chưa xử lý | `UnprocessedItems` chứa các `WriteRequest` chưa hoàn tất |
| Retry | Gửi lại **chỉ `UnprocessedItems`** sau exponential backoff + jitter |
| Trùng thao tác cùng item | Các trường hợp lặp Put/Delete cho cùng khóa trong một batch bị từ chối |
| Mọi thao tác bị throttling | Có thể trả exception thay vì `UnprocessedItems` |

```mermaid
sequenceDiagram
    participant W as Java worker
    participant D as DynamoDB
    W->>D: BatchWriteItem(25 Put/Delete)
    D-->>W: HTTP OK, UnprocessedItems=4
    Note over W: 21 đã được xử lý; 4 vẫn còn
    W->>D: Retry 4 unprocessed sau backoff
    D-->>W: HTTP OK, UnprocessedItems=0
    Note over W: Các thao tác đã được xử lý theo phản hồi quan sát
```

Không nên suy từ việc response đã trả thành công rằng **25 thao tác chắc chắn đều được ghi**. Không được chỉ chờ HTTP status rồi xóa 25 event khỏi queue. Phải đọc map `UnprocessedItems`, chỉ ACK event có kết quả đủ rõ và có khả năng replay phần chưa xử lý.

### 14.1. Đặc tính Put/Delete của BatchWrite

- `PutRequest` với item có khóa đã tồn tại có thể **thay toàn bộ item**, làm mất property không nằm trong payload. Đây khác `UpdateItem` chỉ sửa một số attribute.
- `DeleteRequest` xóa theo khóa, dù item có thể không tồn tại; nó không kiểm tra version trước khi xóa.
- Nếu hai writer cập nhật cùng item trong lúc job batch replay, một Put cũ có thể ghi đè phiên bản mới hơn.
- Vì không có điều kiện per-operation, **không** dùng BatchWrite để bảo vệ invariant CAS/unique version.
- Một thao tác được xử lý thành công có thể đã tồn tại/trạng thái thay đổi sau đó do writer khác; cần định nghĩa idempotency theo nghiệp vụ và mốc quan sát.

Nếu yêu cầu là “chỉ ghi progress version 8 nếu version hiện tại nhỏ hơn 8”, dùng `UpdateItem` có `ConditionExpression` phù hợp (hoặc transaction khi cần), **không** thay bằng BatchWrite cho nhanh.

## 15. Java SDK 2.x: retry `UnprocessedItems` có hạn mức và trạng thái còn lại

Ví dụ sau giả định input đã được tách thành các batch tối đa 25 write requests hợp lệ, không chứa thao tác trùng khóa hoặc lỗi schema.

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

record BatchWriteOutcome(
    Map<String, List<WriteRequest>> stillUnprocessed,
    int attempts
) {}

static BatchWriteOutcome writeWithBackoff(
        DynamoDbClient db,
        Map<String, List<WriteRequest>> input,
        int maxAttempts,
        long deadlineNanos) throws InterruptedException {

    if (maxAttempts < 1 || maxAttempts > 5) {
        throw new IllegalArgumentException("Invalid attempts");
    }

    Map<String, List<WriteRequest>> pending = input;
    int attempts = 0;

    while (!pending.isEmpty() &&
           attempts < maxAttempts &&
           System.nanoTime() < deadlineNanos) {

        BatchWriteItemResponse response = db.batchWriteItem(
            BatchWriteItemRequest.builder()
                .requestItems(pending)
                .returnConsumedCapacity(
                    ReturnConsumedCapacity.TOTAL)
                .build()
        );
        attempts++;

        // Không bao giờ retry toàn bộ "input" sau một response
        // thành công một phần.
        pending = response.unprocessedItems();

        if (!pending.isEmpty() &&
            attempts < maxAttempts) {
            long maxSleepMs = Math.min(
                500L,
                30L << (attempts - 1));
            long waitMs =
                ThreadLocalRandom.current()
                    .nextLong(maxSleepMs + 1);
            long leftMs = Math.max(
                0L,
                (deadlineNanos - System.nanoTime())
                    / 1_000_000L
            );

            if (leftMs < 1) break;
            Thread.sleep(Math.min(waitMs, leftMs));
        }
    }

    return new BatchWriteOutcome(pending, attempts);
}
```

**Ghi nhớ:** Đoạn mã chỉ quản lý partial response được trả **hợp lệ**. Khi `db.batchWriteItem` ném `ThrottlingException`/`ProvisionedThroughputExceededException` hoặc client mất ACK, không được mặc định `pending` phản ánh tất cả thao tác chưa thực thi. Khi exception xảy ra trước khi có response xác định, **kết quả có thể chưa rõ** tùy loại lỗi và lịch sử request. Adapter cần phân loại exception, xem SDK internal retry policy và quyết định đối soát/idempotency trước khi gửi lại cả batch.

### 15.1. Phân biệt loại “chưa hoàn thành” ở tầng worker

Một worker tốt nên ghi trạng thái riêng:

| Trạng thái | Có bằng chứng nào? | Hành động |
| --- | --- | --- |
| `PROCESSED_ACKNOWLEDGED` | Response hợp lệ và thao tác không nằm trong `UnprocessedItems` | Đánh dấu đã xử lý theo hợp đồng batch, giữ audit/event ID |
| `UNPROCESSED_RETRYABLE` | DynamoDB liệt kê thao tác trong `UnprocessedItems` | Retry chính thao tác đó với backoff và budget |
| `UNKNOWN_OUTCOME` | Timeout/reset/response không nhận đủ | Không suy chưa ghi; tra cứu theo khóa/version hoặc replay idempotent |
| `PERMANENT_REJECTED` | Lỗi schema/validation/permission | Không retry mù; sửa input hoặc cấu hình |
| `BUDGET_EXHAUSTED` | Hết attempts/deadline nhưng còn pending | Chuyển DLQ/retry queue hoặc trả partial status rõ ràng |

**Không gọi** `UNPROCESSED_RETRYABLE` là `NOT_FOUND`: lệnh ghi chưa được xử lý khác với một key không tồn tại. **Không gọi** `UNKNOWN_OUTCOME` là `FAILED_SURELY`: client thiếu bằng chứng về trạng thái cuối.

## 16. Retries sau timeout: idempotency là vấn đề khác partial response

Một worker đã gửi BatchWrite, sau đó mất kết nối trước khi nhận response. Lúc này **không có `UnprocessedItems` đáng tin cậy từ lần đó**. Nếu gửi lại toàn bộ input, mỗi Put/Delete có thể chạy thêm lần nữa.

| Kiểu thao tác | Nếu gửi lại nguyên payload | Rủi ro |
| --- | --- | --- |
| `GetItem`/`BatchGetItem` | Đọc lại dữ liệu | Thường không có side effect, nhưng kết quả có thể khác khi data thay đổi |
| `PutItem` cùng PK/SK | Thay lại item | Có thể đè update mới, làm mất attribute hoặc đổi TTL/version |
| `DeleteItem` cùng PK/SK | Xóa lại | Có thể xóa item được tạo lại sau lần xóa trước |
| `UpdateItem ADD counter :delta` | Áp dụng cộng thêm | **Không idempotent** |
| `UpdateItem SET state=:sameState` | Giá trị có vẻ giống | Phải xét version, concurrent writers, timestamps/TTL/side effects |
| `ConditionExpression attribute_not_exists(PK)` | Lần hai có thể thất bại điều kiện | Cần đối soát có phải **chính request trước** đã tạo item |
| `TransactWriteItems` với client request token | Có cơ chế idempotency theo API trong cửa sổ hỗ trợ | Kiểm tra giới hạn/version/token/payload theo tài liệu; không áp cho BatchWrite |

DynamoDB có conditional write cho thao tác một item và transactions cho các invariant nhất định. **BatchWriteItem không cho phép `ConditionExpression` trên từng request**. Nếu nghiệp vụ cần chống trùng/giữ thứ tự version nghiêm ngặt, có thể chọn đường ghi chậm hơn nhưng đúng: conditional `PutItem`/`UpdateItem`, kiểm tra operation ID, hoặc transaction với điều kiện phù hợp.

### 16.1. Ví dụ conditional update theo version

Giả sử một item tiến độ có `version` nguyên và worker nhận event version 8. Có thể dùng condition để chỉ ghi khi bản hiện tại cũ hơn:

```java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;

UpdateItemRequest request = UpdateItemRequest.builder()
    .tableName("LearningProgress")
    .key(Map.of(
        "PK", AttributeValue.builder()
            .s("TENANT#t1#USER#u42").build(),
        "SK", AttributeValue.builder()
            .s("LESSON#l03").build()
    ))
    .updateExpression(
        "SET #st = :state, #ver = :incoming")
    .conditionExpression(
        "attribute_not_exists(#ver) OR #ver < :incoming")
    .expressionAttributeNames(Map.of(
        "#st", "state",
        "#ver", "version"
    ))
    .expressionAttributeValues(Map.of(
        ":state", AttributeValue.builder()
            .s("COMPLETED").build(),
        ":incoming", AttributeValue.builder()
            .n("8").build()
    ))
    .build();

db.updateItem(request);
```

**Semantics cần rõ:** Điều kiện cho phép tạo/update nếu chưa có version hoặc version hiện tại nhỏ hơn version incoming; các event version bằng hoặc thấp hơn sẽ bị từ chối, giúp tránh ghi lùi. Nhưng:

- `ConditionalCheckFailedException` có thể nghĩa event cũ hoặc **lần đầu đã áp dụng rồi retry**; phải đối soát theo `eventId`/payload nếu cần biết chính request nào.
- Nếu item có cùng version nhưng payload khác, cần policy conflict/audit; đừng im lặng coi mọi equality là thành công cùng operation.
- Dùng cùng key và version từ event gốc; không sinh version mới ở mỗi retry.
- Lệnh chỉ minh họa, còn cần auth, deadline, retry/exception taxonomy, source of truth và schema đúng.
- Đây là **UpdateItem có điều kiện**, không thể đưa nguyên vào `BatchWriteItem`.

### 16.2. Ranh giới nguồn chuẩn

Nếu Redis chỉ cache bảng xếp hạng, MongoDB lưu hồ sơ, Cassandra lưu activity feed và Neo4j lưu gợi ý, thì một `BatchWriteItem` DynamoDB thành công **không xác nhận** các kho khác đã commit. Dùng outbox/event log bền vững, operation ID, idempotent consumer và reconciliation để đồng bộ, không dựa vào việc các lời gọi client nằm trong cùng một HTTP request.

## 17. Retry với backoff, throttling và ngân sách request

DynamoDB có thể throttling ở table/index/partition hoặc do giới hạn tài khoản/chế độ capacity; SDK v2 có **retry strategy nội bộ** theo cấu hình. Nếu ứng dụng có thêm vòng retry partial batch, cần tính **cả hai tầng** vào tổng deadline và số attempts.

### 17.1. Exponential backoff với full jitter

Một cách minh họa:

```text
attempt=1, max delay=min(cap, base * 2^0)
attempt=2, max delay=min(cap, base * 2^1)
attempt=3, max delay=min(cap, base * 2^2)

sleep = random(0, max delay)
```

Jitter tránh nhiều worker cùng thức dậy sau một khoảng cố định và tạo **retry storm**. Nhưng backoff không bảo đảm request sẽ thành công. Nếu partition bị hot hoặc workload tạo nhiều ghi hơn capacity, phải giảm producer rate, phân bố khóa, giới hạn concurrency hoặc thay capacity mode.

### 17.2. Phân loại lỗi theo ngữ nghĩa

| Tín hiệu | Diễn giải | Hành động |
| --- | --- | --- |
| `Query` response có `LastEvaluatedKey` | Còn vị trí để tiếp tục duyệt | Tạo cursor và đọc tiếp theo nhu cầu/budget |
| `Query` response `Items=[]`, LEK không rỗng | Page này không trả match, **chưa hết** | Tiếp tục nếu còn ngân sách |
| `BatchGetItem` response `UnprocessedKeys` | Key chưa được xử lý | Retry đúng key với backoff |
| `BatchWriteItem` response `UnprocessedItems` | Put/Delete chưa được xử lý | Retry đúng operation với backoff |
| `ProvisionedThroughputExceededException`/`ThrottlingException` | Throttling | SDK/app retry policy có giới hạn; giảm tải |
| `ValidationException` | Request/schema sai, vượt quota định dạng | Sửa request, không retry y nguyên vô hạn |
| `AccessDenied`/auth error | Thiếu quyền hoặc credential | Khắc phục IAM/config; không trả secret về client |
| Mạng timeout/reset, response mất | Kết quả có thể chưa rõ | Đối soát và chỉ retry khi idempotent |
| `ConditionalCheckFailedException` | Condition không thỏa trong một lời gọi hợp lệ | Business conflict hoặc duplicate event; đối soát ID |
| Hết deadline nhưng còn pending | Chưa hoàn tất workload | Trả status partial/queue retry, không báo thành công toàn bộ |

Dùng AWS SDK exception types và thông tin retryable/throttling tương ứng; không parse chuỗi lỗi theo một message cụ thể. Không giảm mức bảo vệ từ conditional write sang BatchWrite chỉ vì batch throughput đang thấp khi nghiệp vụ không cho phép.

### 17.3. Đặt ngân sách deadline toàn hệ thống

Ví dụ API có deadline 1.200 ms:

```text
Validation, auth, encode cursor:   100 ms
Connection/queue allowance:         50 ms
DynamoDB và retry budget:          850 ms
DTO mapping + response:            100 ms
Safety margin:                     100 ms

Tổng:                             1200 ms
```

Một `Query` với nhiều service pages hoặc một `BatchWriteItem` retry nhiều lần phải nằm trong phần ngân sách datastore. Không đặt per-call timeout 1 giây rồi chạy 5 calls + backoff và coi vẫn đáp ứng SLO 1,2 giây.

Với background import, deadline có thể dài hơn, nhưng phải có checkpoint/quota, max in-flight, retry queue và cơ chế dừng có kiểm soát. Một request không trả đủ kết quả trước deadline không tự chứng minh có lỗi dữ liệu; phân biệt **đã đạt business limit** với **đã đến cuối tập truy vấn**.
## 18. Capacity, chi phí và điểm nóng khi phân trang hàng loạt

Phân trang chia công việc thành nhiều call; nó không làm biến mất tổng chi phí đọc. Một `Query` trả 10 item sau filter nhưng đánh giá 1.000 item vẫn có thể tốn RCU tương ứng dữ liệu đọc. Một job `Scan` toàn bảng có thể làm tiêu thụ nhiều read capacity và ảnh hưởng latency của API online.

### 18.1. Read capacity phụ thuộc kích thước và consistency

Đọc DynamoDB tính theo kích thước item và loại nhất quán. Cần phân biệt:

- **Số item được đánh giá** (`ScannedCount`).
- **Số item qua filter** (`Count`).
- **Dung lượng/capacity đã dùng** (`ConsumedCapacity` và hệ thống metrics).
- **Bytes trả về** và chi phí mạng/serialization.
- **Số page/call** và độ trễ p95/p99.

Các chỉ số này không cùng đơn vị, không thay cho nhau.

Ví dụ:

| Trường hợp | Trả về | Đọc/đánh giá | Tác động |
| --- | --- | --- | --- |
| Query theo `PK`, không filter, 20 item nhỏ | 20 item | 20 item | Đường đọc tương đối hẹp |
| Query `PK` + filter chọn 1/100 item | 20 item | Có thể tới hàng nghìn item qua nhiều page | RCU/latency cao |
| Scan toàn bảng rồi filter theo tenant | 20 item | Có thể rất nhiều item của tenant khác | Tốn capacity và có nguy cơ mở rộng phạm vi đọc không phù hợp |
| BatchGet 100 key đã biết | Tối đa 100 item | Tập key xác định; có thể partial/unprocessed | Tốt khi đã biết PK/SK, không thay cho Query |
| BatchWrite 25 Put/Delete | 0 item data trả về | Tối đa 25 mutation; có thể partial | Tính WCU cho từng item, không atomic toàn batch |

`ReturnConsumedCapacity=TOTAL` hoặc `INDEXES` cho phép quan sát chi phí theo API khi được hỗ trợ. Chỉ số này hữu ích để kiểm tra một query sau filter có tốn nhiều read units hơn kỳ vọng, hoặc một worker batch có đang đụng partition nóng không.

### 18.2. “Có nhiều page” không đồng nghĩa thiết kế luôn sai

Một report/export hợp lệ có thể cần duyệt hàng triệu item. Vấn đề là chạy traversal không giới hạn trong HTTP request cần đáp ứng 200 ms, hoặc để job nền dùng hết capacity. Với job hợp lệ:

1. Chọn **Query** theo partition/bucket khi có access pattern phù hợp.
2. Với Scan toàn bảng, áp **rate limiter**, checkpoint và nếu cần parallel scan theo segment đã hoạch định.
3. Giới hạn **concurrency, số page in-flight, bytes và RCU/WCU** theo ngân sách.
4. Có stop/resume theo cursor **đã lưu bền vững** với quyền và phiên bản schema tương thích.
5. Xem CloudWatch metrics, throttling reasons, consumed capacity và tốc độ drain pending.
6. Không khóa tài nguyên dịch vụ online bằng export chạy nền không có bulkhead.

Một quota read/write lớn ở cấp table không đồng nghĩa mọi partition key nóng đều có thể đạt throughput đó. Key design quyết định khả năng phân phối tải; tăng retry/concurrency khi một partition đang bị throttling có thể làm tệ thêm.

## 19. Observability: biết đang duyệt, đang thử lại hay bị kẹt

Một dashboard hữu ích phải phân biệt **khả năng tiến lên trong cursor** với **khả năng xử lý hết pending batch**:

| Metric/log (nhãn có kiểm soát) | Ý nghĩa |
| --- | --- |
| `queryServiceCallsPerApiRequest` | Một lượt UI đã gọi bao nhiêu service pages? |
| `lastEvaluatedKeyPresentRate` | Tần suất kết quả còn continuation |
| `emptyPageWithCursorRate` | Filter có đang loại phần lớn item của page? |
| `scannedCount / max(Count,1)` | Tín hiệu hiệu quả lọc trong Query/Scan |
| `consumedCapacityUnits` | Chi phí thực của đọc/ghi theo operation/table/index |
| `queryLatency p50/p95/p99` | Tail latency của `Query` và số lần gọi |
| `batchGetUnprocessedKeys` | Key chưa xử lý, còn backlog |
| `batchWriteUnprocessedItems` | Put/Delete chưa xử lý, còn backlog |
| `retryAttempts`, `backoffMs` | Retry amplification, thời gian phải chờ |
| `throttlingErrors` theo table/index/reason | Xác định quá tải/quota/partition |
| `deadlineExhausted` | Bao nhiêu request/job dừng khi chưa hoàn tất? |
| `unknownWriteOutcomes` | Bao nhiêu mutation cần đối soát? |
| `cursorInvalid/Expired/ScopeMismatch` | Client gửi token cũ/sai hoặc có dấu hiệu abuse |
| `readModelLagVersion` | Dữ liệu DynamoDB projection trễ so với nguồn chuẩn |
| `pendingQueueAge` | Thời gian công việc batch chưa xử lý được giữ trong queue |

Đừng đưa raw `PK`, `SK`, `userId`, `tenantId` hoặc cursor vào metric labels có cardinality cao hay log plaintext. Với một số trường hợp cần hỗ trợ điều tra, có thể log **request ID, tên thao tác, fingerprint query, attempt và số pending** (không log secret hoặc raw token), tuân theo chính sách dữ liệu.

### 19.1. Phân biệt metric kinh doanh với metric kỹ thuật

Một response `Count=4` là 4 item của **service page** hiện tại sau filter; nó không phải “4 bài học đã hoàn thành trong toàn bộ đời user”. Muốn thống kê tổng chính xác theo nghiệp vụ, có thể cần query hết những partition phù hợp, aggregate/projection được cập nhật đúng, hoặc hệ phân tích. `ScannedCount` không phải số user duy nhất.

## 20. Kiểm thử phân trang và phản hồi từng phần

Unit test có thể kiểm tra vòng lặp cursor/pending bằng fake client hoặc stub response, nhưng vẫn cần integration test trên DynamoDB/SDK phù hợp, dữ liệu lớn và chính sách throttling. Một test “với 3 items và Limit 25” không chứng minh đúng khi một page có 1 MB hoặc một batch có partial success.

| Kịch bản | Setup | Điều phải xác nhận |
| --- | --- | --- |
| Query có 3 page | Stub `LEK K1, K2, rỗng` | Gửi đúng `ExclusiveStartKey` và dừng sau K2 |
| Query có page rỗng | `Items=[]` nhưng `LEK` không rỗng | Không dừng sớm |
| Page đúng `Limit` | `Items.size()==limit`, LEK rỗng | Kết thúc đúng, không ép gọi thêm |
| `LastEvaluatedKey` không rỗng nhưng page sau rỗng cuối | Trang đầu chứa LEK | Không hứa chắc có match tiếp theo |
| Filter chọn lọc thấp | 100 item đánh giá nhưng 2 match | Đo `Count`/`ScannedCount` và ngân sách service calls |
| Page vượt 1 MB nếu cố đọc nhiều item | Test với item lớn | DynamoDB tự cắt page và trả LEK đúng |
| Cursor query khác tenant | Token của t1 dùng cho t2 | Từ chối trước khi gọi DynamoDB |
| Cursor bị sửa 1 byte | HMAC/AEAD không hợp lệ | Từ chối, không dùng key đã sửa |
| Cursor hết hạn hoặc query fingerprint khác | Token cũ hoặc đổi index/filter | Trả lỗi cursor rõ ràng, không chạy query |
| Dữ liệu thêm giữa page 1 và 2 | Ghi activity mới có SK phía trước cursor | Đúng hợp đồng load-more, không hứa snapshot |
| GSI eventual consistency | Event vừa ghi vào bảng, index còn trễ | Không hứa read-your-writes trên GSI |
| Scan có nhiều segment | Segment 0/1 có LEK riêng | Không dùng chéo continuation key |
| BatchGet partial | 10 key, 7 item returned, 2 unprocessed | Retry đúng 2 key, key còn lại có thể not found |
| BatchGet order khác input | Responses đảo thứ tự | Ghép qua PK/SK, không qua vị trí array |
| BatchWrite partial | 25 operations, 4 unprocessed | Chỉ gửi lại 4, không chạy lại 21 đã acknowledged |
| BatchWrite invalid duplicate | Hai Put cùng PK/SK trong một batch | Phân loại validation, không retry vô hạn |
| BatchWrite throttling toàn bộ | DynamoDB trả exception | Retry theo policy có budget, không giả có `UnprocessedItems` |
| Timeout sau `PutItem` | Response bị mất sau server xử lý | UNKNOWN_OUTCOME, không overwrite mù bản mới |
| Conditional update version | Event v8 trước v7 | Không ghi lùi, phân biệt duplicate từ conflict |
| Max retry budget | Pending không giảm sau N attempts | Trả partial/queue remainder và cảnh báo |
| Retry storm | Nhiều worker gặp throttling cùng lúc | Backoff+jitter và concurrency cap hoạt động |
| Projected attributes thiếu PK/SK | BatchGet projection không đủ khóa | Test mapping thất bại, sửa projection |
| Cross-store source/projection | Event version 8, DynamoDB projection version 7 | Freshness/checkpoint và replay đúng |

### 20.1. Test tính đúng của vòng lặp phân trang

Một fake DynamoDB service có thể trả ba response liên tiếp:

```text
Page 1:
  Items=[a,b]
  LEK=K1

Page 2:
  Items=[]
  ScannedCount=10
  LEK=K2

Page 3:
  Items=[c]
  LEK={}
```

Kết quả đúng: `[a,b,c]` khi caller cần toàn bộ và còn ngân sách; `ExclusiveStartKey` tương ứng là `K1`, `K2`. Nếu code dừng ở page 2 vì `Items.isEmpty()`, nó mất `c`. Nếu code lặp lại page 1 vì quên gắn `ExclusiveStartKey`, nó có thể lặp vô hạn hoặc tạo duplicates.

### 20.2. Test phản hồi từng phần của batch

```text
BatchWrite request: [A,B,C,D,E]
Response 1:
  UnprocessedItems = [B,E]

Request retry:
  [B,E] (không bao gồm A,C,D)

Response 2:
  UnprocessedItems = [E]

Request retry:
  [E]

Response 3:
  UnprocessedItems = []
=> Hoàn tất theo phản hồi quan sát
```

Test phải kiểm tra **danh sách request gửi lại thực tế**, không chỉ số attempts. Nếu sau lần 3 còn `E`, adapter phải trả `stillUnprocessed=[E]` và không làm mất nó. Worker có thể giữ `E` trong retry queue bền vững và hoàn tất công việc sau, nhưng cần tránh lời hứa “đã ghi thành công mọi event” trước khi có bằng chứng.

## 21. Bài tập tình huống: dashboard tiến độ và nhập sự kiện

Nền tảng học tập có hai API:

**Luồng A — Dashboard:** Java đọc hoạt động của `u42` trong table `LearningActivity` theo `PK=TENANT#t1#USER#u42`, `SK` dạng timestamp + event ID, sort giảm dần. UI muốn **20 sự kiện loại `LESSON_COMPLETED`**, có nút Load more. Dữ liệu chứa nhiều `LESSON_VIEWED` nên filter giữ lại khoảng 1 trên 10.

**Luồng B — Import:** Một consumer lấy 80 event từ nguồn chuẩn và dùng `BatchWriteItem` để ghi read model DynamoDB. Sau một batch 25 items, response trả `UnprocessedItems` gồm 4 PutRequests. Đôi khi consumer timeout sau khi service đã xử lý một số PutRequests. Event có `eventId` và `version`.

### 21.1. Yêu cầu về thiết kế

1. Phân biệt `Query` và `BatchGetItem`: API dashboard phải chọn cái nào, vì sao?
2. Tại sao `Limit=20` với filter không hứa trả 20 item?
3. Giải thích `Count=2`, `ScannedCount=20` và `LastEvaluatedKey` không rỗng cùng tồn tại.
4. Một page `Items=[]` nhưng `LEK K2` không rỗng — Java nên làm gì?
5. Viết method SDK v2 nhận `Map<String,AttributeValue>` và trả `items+nextKey` cho **một** Query.
6. Vì sao một loop paginator đi hết có thể làm API Load more tốn hàng nghìn RCU?
7. Thiết kế HTTP `nextCursor` chống sửa token, ràng buộc tenant, user, query/filter/sort/index và TTL.
8. Nếu UI đổi filter từ `LESSON_COMPLETED` sang `LESSON_VIEWED` nhưng dùng cursor cũ, server xử lý sao?
9. Nếu activity mới được thêm trước cursor khi user đang ở page 2, có bảo đảm user sẽ thấy nó không?
10. Nếu nguồn đọc là GSI, có được yêu cầu strongly consistent read không?
11. Khi `Scan` có 4 segment, tại sao mỗi segment cần checkpoint và continuation key riêng?
12. Với 80 event, cần ít nhất bao nhiêu lời gọi BatchWrite ban đầu nếu tuân giới hạn 25 operations/request?
13. Sau khi `BatchWriteItem` trả 4 unprocessed, có được gửi lại cả 25 không? Vì sao?
14. Nếu response BatchWrite mất hoàn toàn, có thể dùng `UnprocessedItems` nào để xác định phần chưa ghi?
15. Vì sao retry Put cùng khóa có thể ghi đè event có version mới hơn?
16. Phân biệt event bị unprocessed, event chưa được tìm thấy khi BatchGet và event có unknown outcome.
17. Với replay version 8 rồi 7, đề xuất `UpdateItem ConditionExpression` để không ghi lùi.
18. Thiết kế retry với max attempts, full jitter, overall deadline và DLQ/retry queue.
19. Theo dõi các metric nào để biết filter đang quét nhiều dữ liệu, batch không drain hoặc cursor bị abuse?
20. Thiết kế 5 integration tests bao gồm page rỗng có LEK, batch partial, timeout, GSI lag và tenant isolation.

### 21.2. Gợi ý lời giải

- **Dashboard:** dùng `Query` theo `PK` và `SK`, giữ `LastEvaluatedKey` làm cursor. `Limit` đặt ngưỡng đánh giá trước filter; có thể cần vài service pages nhưng phải có `maxServiceCalls`, capacity và deadline.
- **HTTP cursor:** opaque signed/encrypted, gắn tenant từ auth context, query fingerprint và TTL; không nhận map LEK thô do client tự tạo.
- **Import:** 80 PutRequests cần ít nhất **4 batch ban đầu** (25+25+25+5), miễn payload hợp lệ và trong các quota. Với batch trả 4 unprocessed chỉ retry **4** sau backoff.
- **Unknown outcome:** mất response không có nghĩa mọi Put chưa ghi. Nếu cần version đúng, dùng conditional `UpdateItem` hoặc transaction/mô hình event hợp lệ thay vì batch put overwrite vô điều kiện.
- **GSI:** eventual consistency nên không hứa read-your-writes nếu projector/index còn lag. Dùng nguồn chuẩn khi nghiệp vụ yêu cầu độ mới nghiêm ngặt.
- **Kiểm thử:** fake response cho `LEK` và `UnprocessedItems`; test trên service thật cho quota, sort key, schema/index và trường hợp dữ liệu thay đổi đồng thời.

## 22. Checklist phát hành cho Java–DynamoDB

1. **Mẫu truy cập:** query theo PK/SK/index hay scan toàn bảng? Có đang dùng BatchGet sai mục tiêu?
2. **Điểm neo:** tenant và partition key được xác định từ auth context, không tin caller tự chọn?
3. **Page semantics:** đã hiểu 1 MB/page, `Limit` trước filter và `Count`/`ScannedCount` từng lần gọi?
4. **Continuation:** có dùng full `LastEvaluatedKey` làm `ExclusiveStartKey` và giữ đúng query shape?
5. **Điều kiện dừng:** chỉ dừng “hết dữ liệu” khi LEK rỗng; page rỗng có LEK vẫn được xử lý?
6. **UI limit:** có ngân sách service calls/bytes/RCU và không cắt response làm bỏ item đã duyệt?
7. **Paginators:** có biết `limit` trong request không giới hạn tổng item auto paginator tải về?
8. **Cursor:** opaque, có HMAC/AEAD hoặc server-state, TTL, version, scope và query fingerprint?
9. **Dữ liệu thay đổi:** có định nghĩa snapshot/freshness và xử lý duplicates/missing khi cập nhật song song?
10. **Index:** GSI chỉ eventual consistency; có kiểm tra query trên đúng table/index và key map?
11. **Scan:** có tránh full scan ở request online, giới hạn parallel scan, checkpoint per segment?
12. **BatchGet:** ≤100 keys/call, đọc `UnprocessedKeys` và map Responses theo PK/SK, không theo thứ tự?
13. **BatchWrite:** ≤25 operations/call, ≤16 MB, không dùng để UpdateItem/conditional writes?
14. **Partial success:** có retry **chỉ phần chưa xử lý** từ response hợp lệ?
15. **Unknown outcome:** nếu mất reply sau write, có idempotency/operation ID/version để đối soát?
16. **Retry:** có exponential backoff + jitter, attempts cap, deadline và tránh SDK/app double retry?
17. **Overload:** có bulkhead, rate limiter, bounded queue và quan sát hot partition/throttling?
18. **Consistency:** có phân biệt strong read ở base table/LSI với eventual read ở GSI?
19. **Capacity:** có theo dõi `ConsumedCapacity` và RCU/WCU, không chỉ item trả về?
20. **Bảo mật:** không log raw cursor, token chứa key hoặc dữ liệu người học nhạy cảm?
21. **Kiểm thử:** có test page rỗng, LEK không bảo đảm còn match, batch partial, throttling, concurrency và timeout?
22. **Kiến trúc:** DynamoDB có phải source of truth hay read model từ MongoDB/Redis/Cassandra/Neo4j? Có replay/đối soát?

## 23. Kết luận

**Phân trang với khóa tiếp tục và xử lý phản hồi từng phần là hai kỹ năng bắt buộc khi tích hợp DynamoDB từ Java, nhưng không phải cùng một cơ chế.** Với `Query`/`Scan`, `LastEvaluatedKey` biểu diễn **vị trí duyệt**, phải chuyển vào `ExclusiveStartKey` và giữ đúng query shape cho trang sau. Một trang rỗng không hứa hết dữ liệu, `Limit` là số item được đánh giá trước filter, còn `LastEvaluatedKey` không rỗng không chắc còn item khớp ở phía sau.

Với `BatchGetItem`/`BatchWriteItem`, phản hồi thành công có thể chứa **`UnprocessedKeys`/`UnprocessedItems`**. Chỉ retry phần chưa xử lý với exponential backoff, giới hạn attempts/deadline và quan sát RCU/WCU. Nếu **mất hẳn response** sau thao tác ghi, phải phân biệt `UNKNOWN_OUTCOME` với partial response được xác nhận; không suy server đã rollback. Những ghi cần đúng phiên bản hoặc chống trùng phải dùng conditional write, operation ID, transaction hay nguồn sự kiện phù hợp — không đặt niềm tin vào BatchWrite overwrite vô điều kiện.

Một adapter Java–DynamoDB đáng tin cậy phải **trả đủ trạng thái tiếp tục cho caller, không làm mất phần việc chưa xử lý, không retry tạo tác dụng lặp và không tiêu hết capacity vì vòng đọc không giới hạn**. Khi kết hợp MongoDB, Redis, Cassandra và Neo4j trong module, mọi dữ liệu projection còn phải có source of truth, freshness contract và cơ chế replay/đối soát độc lập với API pagination.

### Tài liệu tham khảo chính thức

- Amazon DynamoDB Developer Guide — Paginating table query results: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html
- Amazon DynamoDB API Reference — Query, LastEvaluatedKey, Count/ScannedCount: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_Query.html
- Amazon DynamoDB Developer Guide — Scan: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Scan.html
- Amazon DynamoDB API Reference — BatchGetItem, UnprocessedKeys, giới hạn 100/16 MB: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html
- Amazon DynamoDB API Reference — BatchWriteItem, UnprocessedItems, giới hạn 25/16 MB và retry: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html
- AWS SDK for Java 2.x — Using paginated results: https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/pagination.html
- DynamoDB Developer Guide — Programming DynamoDB with Java SDK 2.x: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ProgrammingWithJava.html
- Amazon DynamoDB Developer Guide — Working with items and attributes: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html
- DynamoDB Developer Guide — Best practices for querying and scanning: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-query-scan.html




