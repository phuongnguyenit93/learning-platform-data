# Batch khác với giao dịch nhiều item

Một dịch vụ Java xử lý đơn hàng trong DynamoDB. Khi người dùng xác nhận đơn, chương trình muốn cập nhật `Order` từ `CREATED` sang `CONFIRMED` và thêm một `OutboxEvent` để worker gửi thông báo. Nhóm phát triển gom hai `PutRequest` vào `BatchWriteItem` vì cho rằng “batch” nghĩa là **hoặc cả hai ghi thành công, hoặc không ghi gì**. Khi một phần batch bị throttling, DynamoDB có thể áp dụng một ghi và trả ghi còn lại trong `UnprocessedItems`. Đơn đã đổi trạng thái nhưng sự kiện chưa được lưu: invariant nghiệp vụ bị phá vỡ.

**Batch và transaction giải quyết hai nhu cầu khác nhau.** Batch giúp giảm số request và tổ chức nhiều thao tác độc lập; transaction bảo đảm tính nguyên tử cho một tập item có quan hệ về nghiệp vụ, trong phạm vi DynamoDB hỗ trợ. Cả hai đều cần xử lý retry, throughput và timeout, nhưng cách diễn giải thành công/thất bại rất khác nhau.

Bài thuộc chương **DynamoDB** trong module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát việc Java truy cập những kiểu lưu trữ NoSQL như document, key–value, wide-column và graph, thực hành với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá mô hình dữ liệu, truy vấn/chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. DynamoDB là ví dụ bổ sung về cơ sở dữ liệu key–value/document được quản lý: cùng là NoSQL, nhưng **bảo đảm của BatchWriteItem và TransactWriteItems không thể suy ra từ tên API hay từ trải nghiệm dùng batch ở hệ khác**.

Sau bài học, người học có thể:

- Phân biệt `BatchWriteItem`, `BatchGetItem`, `TransactWriteItems`, `TransactGetItems` và cập nhật **một item có điều kiện**.
- Giải thích vì sao `UnprocessedItems`/`UnprocessedKeys` là kết quả một phần hợp lệ của batch và cách retry **chỉ phần chưa xử lý** với backoff.
- Nêu các giới hạn theo số item, dung lượng, bảng/region và hạn chế thao tác theo tài liệu AWS/SDK phiên bản sử dụng.
- Dùng AWS SDK for Java 2.x để batch import/read và commit `Order + OutboxEvent` trong một DynamoDB transaction.
- Hiểu conditional expressions, version, idempotency token, timeout với kết quả chưa biết, rollback transaction và giới hạn xuyên vùng/xuyên hệ.
- Thiết kế kiểm thử concurrency/throttling/failover, quan sát capacity và quyết định khi nào batch hiệu quả hơn transaction.

## 1. Bản đồ lựa chọn: batch để tối ưu throughput, transaction để giữ invariant

| API DynamoDB | Thao tác chính | Atomicity | Phản hồi quan trọng | Trường hợp phù hợp |
| --- | --- | --- | --- | --- |
| `GetItem` | Đọc **một** item theo primary key | Một item được đọc theo consistency mode hỗ trợ | Có item hay không, lỗi | Lookup theo khóa |
| `PutItem` / `UpdateItem` / `DeleteItem` | Ghi **một** item, có thể kèm điều kiện | Atomic ở mức một item | Thành công, conditional failure, lỗi | Chuyển trạng thái một item |
| `BatchGetItem` | Đọc nhiều item theo khóa, có thể ở nhiều bảng | **Không tạo một snapshot transaction chung** | `Responses`, `UnprocessedKeys` | Lấy nhiều item độc lập |
| `BatchWriteItem` | Nhiều `PutRequest` / `DeleteRequest` | **Mỗi thao tác đơn lẻ nguyên tử; không atomic cả batch** | `UnprocessedItems` và lỗi request | Seed/import/cache projection độc lập |
| `TransactGetItems` | Đọc một tập item bằng primary key | Đọc atomically một tập item trong phạm vi transaction hỗ trợ | Danh sách kết quả hoặc transaction lỗi | Đọc trạng thái nhiều item nhất quán |
| `TransactWriteItems` | Nhóm `Put`/`Update`/`Delete`/`ConditionCheck` | **All-or-nothing** trong phạm vi transaction DynamoDB | Commit thành công hoặc transaction bị hủy/lỗi | Chuyển trạng thái cùng outbox, kiểm soát invariant nhiều item |

**Không có một phương án tốt nhất cho mọi request.** Nếu chỉ cần tăng `Order.version` và đổi `Order.status` trên **cùng một item**, `UpdateItem` có điều kiện thường đủ. Nếu cần ghi `Order` và một event nằm ở item khác **cùng commit**, cân nhắc `TransactWriteItems`. Nếu có 20 sự kiện độc lập trong một lần import và chấp nhận xử lý từng phần, `BatchWriteItem` có thể hợp lý hơn.

### Bốn câu hỏi thiết kế trước khi chọn

1. **Các item có phụ thuộc nhau không?** Nếu một item đã thay đổi nhưng item kia chưa thay đổi, nghiệp vụ có chấp nhận được không?
2. **Có điều kiện ghi không?** Ví dụ chỉ ghi khi `status=CREATED` và `version=4`, hoặc chỉ tạo event khi chưa tồn tại.
3. **Nếu client timeout, tác dụng có lặp được không?** Có stable `operationId`, khóa duy nhất hoặc đường đối soát không?
4. **Các item ở đâu?** Có cùng account/Region DynamoDB được hỗ trợ hay đang nằm ở MongoDB, Redis, Cassandra, Neo4j hoặc một Region khác?

Batch không thể dùng làm transaction chỉ bằng cách “gửi cùng một request”. Transaction cũng không tự mở rộng sang các hệ bên ngoài DynamoDB.

## 2. BatchWriteItem: nhiều Put/Delete, kết quả có thể từng phần

`BatchWriteItem` gộp các thao tác `PutRequest` và `DeleteRequest` đối với nhiều item, có thể trên một hoặc nhiều bảng trong phạm vi API. Đây là công cụ hữu ích cho **bulk seed, import, tạo read model** và các item có thể áp dụng độc lập.

Theo giới hạn phổ biến của API: **tối đa 25 write requests mỗi lần gọi** và **tối đa 16 MB payload request**. Giới hạn kích thước item DynamoDB thường là **400 KB**; dữ liệu item trong JSON request có thể lớn hơn representation lưu trữ do encoding. Các giới hạn có thể được AWS điều chỉnh theo phiên bản/dịch vụ; hãy đối chiếu tài liệu/quotas đang áp dụng trước khi triển khai.

`BatchWriteItem` **không** hỗ trợ:

- `UpdateItem`: chỉ có Put hoặc Delete trong dạng batch write.
- `ConditionExpression`/kiểm tra phiên bản riêng cho từng Put/Delete của batch.
- Ghi hai lần vào **cùng một item** trong một batch (ví dụ Put và Delete cùng primary key).
- Rollback toàn bộ batch chỉ vì một số item bị throttling hoặc chưa được xử lý.
- Giao dịch xuyên các AWS Region, DynamoDB Global Tables regions hoặc kho lưu trữ khác.

### Một response thành công không phải “25 item đã ghi”

Ví dụ request có:

```text
BatchWriteItem:
  Put Orders[PK=T-1, SK=O-17]
  Put Orders[PK=T-1, SK=O-18]
  Put Orders[PK=T-1, SK=O-19]
  Put Orders[PK=T-1, SK=O-20]
```

Server có thể phản hồi HTTP thành công với:

```json
{
  "UnprocessedItems": {
    "Orders": [
      {
        "PutRequest": {
          "Item": {
            "PK": { "S": "T-1" },
            "SK": { "S": "O-19" }
          }
        }
      },
      {
        "PutRequest": {
          "Item": {
            "PK": { "S": "T-1" },
            "SK": { "S": "O-20" }
          }
        }
      }
    ]
  }
}
```

JSON trên là **minh họa rút gọn** về cấu trúc `UnprocessedItems`, không phải payload chuẩn cho đơn hàng đầy đủ. Kết luận đúng: các thao tác còn trong `UnprocessedItems` **chưa được xử lý ở lượt đó**, và ứng dụng cần retry chúng. Những thao tác đã được xử lý không bị rollback chỉ vì có phần còn lại.

Đừng chỉ kiểm tra HTTP status hoặc Java method không ném exception rồi đánh dấu import hoàn tất. Hãy kiểm tra `unprocessedItems()` cho đến khi hết hoặc quá giới hạn retry.

### PutRequest không phải patch

Một `PutRequest` thay thế item theo khóa nếu item đã tồn tại. Nếu job replay dùng item cũ, nó có thể ghi đè bản mới hơn do writer khác cập nhật. `BatchWriteItem` không có conditional expression để từ chối stale write. Nếu cần `version = expectedVersion` hoặc `attribute_not_exists(PK)`, dùng `PutItem`/`UpdateItem` riêng có điều kiện hoặc `TransactWriteItems`.

**Thiết kế retry an toàn phụ thuộc vào dữ liệu.** Gửi lại cùng một Put payload có vẻ idempotent khi không có writer cạnh tranh, nhưng không an toàn nếu một tác nhân khác đã nâng version của cùng item giữa hai lần thử.

## 3. Java SDK 2.x: batch write và retry UnprocessedItems

AWS SDK for Java 2.x cung cấp `DynamoDbClient` và các model bất biến như `BatchWriteItemRequest`, `PutRequest`, `WriteRequest`. Client nên được cấu hình theo Region, credential provider, timeout và retry policy tập trung; **không tạo client mới cho từng item**.

Một helper tạo string attribute:

```java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

public final class Attr {
    private Attr() {}

    public static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    public static AttributeValue n(long value) {
        return AttributeValue.builder()
            .n(Long.toString(value))
            .build();
    }
}
```

Ví dụ import hai bản ghi thử:

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.PutRequest;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

public final class BatchOrderImporter {
    private final DynamoDbClient dynamo;

    public BatchOrderImporter(DynamoDbClient dynamo) {
        this.dynamo = dynamo;
    }

    public void importTwoRows() throws InterruptedException {
        List<WriteRequest> writes = List.of(
            putOrder("T-1", "O-17", "CREATED"),
            putOrder("T-1", "O-18", "CREATED")
        );
        Map<String, List<WriteRequest>> pending =
            Map.of("Orders", writes);

        int attempt = 0;
        final int maxAttempts = 8;

        while (!pending.isEmpty() && attempt < maxAttempts) {
            attempt++;
            BatchWriteItemResponse response = dynamo.batchWriteItem(
                BatchWriteItemRequest.builder()
                    .requestItems(pending)
                    .build()
            );

            // Chỉ gửi lại phần server thông báo chưa xử lý.
            pending = response.unprocessedItems();

            if (!pending.isEmpty() && attempt < maxAttempts) {
                long capMs = Math.min(2000L, 100L << (attempt - 1));
                long jitterMs = ThreadLocalRandom.current()
                    .nextLong(capMs + 1);
                Thread.sleep(jitterMs);
            }
        }

        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                "Batch still has unprocessed writes: " +
                pending.values().stream().mapToInt(List::size).sum());
        }
    }

    private static WriteRequest putOrder(
            String tenant, String orderId, String status) {
        return WriteRequest.builder()
            .putRequest(PutRequest.builder()
                .item(Map.of(
                    "PK", Attr.s("TENANT#" + tenant),
                    "SK", Attr.s("ORDER#" + orderId),
                    "status", Attr.s(status)
                ))
                .build())
            .build();
    }
}
```

Ở đây, `Attr` là helper đã khai báo ở khối mã trước; các ví dụ được đặt cùng package/import phù hợp khi đưa vào dự án. `Orders` giả định có primary key ghép `PK` (partition key) và `SK` (sort key). Code mô tả happy path của những phản hồi có `UnprocessedItems`, không phải một hệ import production hoàn chỉnh.

**Phân biệt hai tình huống:**

- Nếu service trả response có `UnprocessedItems`, ta **biết rõ những request nào cần retry**.
- Nếu mất kết nối/timeout và **không nhận được response**, client không thể luôn biết phần nào của batch đã được áp dụng. Retry nguyên batch có thể ghi đè thay đổi mới; cần đối soát theo business key/version hoặc thiết kế writes idempotent.

Một triển khai production cần thêm deadline tổng, cancellation, giới hạn kích thước chunk/parallelism, kiểm soát SDK retry đã cấu hình, báo cáo những item không xử lý được và cách resume job. `InterruptedException` phải được giữ đúng semantics hủy việc; không nuốt interrupt rồi tiếp tục gửi batch.

### Vì sao retry nguyên 25 item là sai sau response có UnprocessedItems?

Nếu 23 write đã thành công và chỉ 2 item chưa xử lý, việc retry cả 25 tăng tải vô ích, có thể overwite 23 item đã được sửa bởi actor khác và khiến hot partition nặng hơn. Chỉ retry **phần chưa được xử lý**, cộng backoff có jitter; nếu retry budget hết, giữ danh sách pending vào job state và báo kết quả chưa hoàn tất.

## 4. BatchGetItem: gom đọc không tạo snapshot nhiều item

`BatchGetItem` có thể lấy **tối đa 100 item** theo primary keys trong một request và tối đa **16 MB dữ liệu trả về** theo giới hạn API phổ biến. Nó có thể đọc từ nhiều bảng trong cùng request, trả về theo thứ tự **không bảo đảm trùng thứ tự khóa yêu cầu** và có thể báo `UnprocessedKeys` khi vượt capacity/size hoặc gặp các giới hạn thực thi.

Đừng dùng `BatchGetItem` để cam kết rằng `Order`, `Inventory` và `Payment` được đọc ở **cùng một snapshot transaction**. Mỗi item có thể được trả theo consistency mode được cấu hình, nhưng nhóm kết quả không tự trở thành một transaction nhất quán toàn tập.

### Request và response minh họa

```json
{
  "RequestItems": {
    "Orders": {
      "Keys": [
        { "PK": { "S": "TENANT#T-1" }, "SK": { "S": "ORDER#O-17" } },
        { "PK": { "S": "TENANT#T-1" }, "SK": { "S": "ORDER#O-18" } }
      ],
      "ConsistentRead": true
    }
  }
}
```

`ConsistentRead=true` yêu cầu strong consistency cho các item đọc từ bảng theo khả năng được hỗ trợ, nhưng **không** có nghĩa có một snapshot nguyên tử chung giữa tất cả items, cũng không biến một GSI read thành strongly consistent. BatchGet đọc theo **primary key của bảng**, không phải API truy vấn tùy ý theo GSI/filter.

### Java SDK 2.x batch get

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;

public final class BatchOrderReader {
    private final DynamoDbClient dynamo;

    public BatchOrderReader(DynamoDbClient dynamo) {
        this.dynamo = dynamo;
    }

    public List<Map<String, AttributeValue>> readTwo()
            throws InterruptedException {
        List<Map<String, AttributeValue>> keys = List.of(
            key("T-1", "O-17"),
            key("T-1", "O-18")
        );

        Map<String, KeysAndAttributes> pending = Map.of(
            "Orders",
            KeysAndAttributes.builder()
                .keys(keys)
                .consistentRead(true)
                .build()
        );

        List<Map<String, AttributeValue>> found =
            new ArrayList<>();

        int attempt = 0;
        while (!pending.isEmpty() && attempt < 8) {
            attempt++;
            BatchGetItemResponse response = dynamo.batchGetItem(
                BatchGetItemRequest.builder()
                    .requestItems(pending)
                    .build());

            found.addAll(response.responses()
                .getOrDefault("Orders", List.of()));

            pending = response.unprocessedKeys();

            if (!pending.isEmpty() && attempt < 8) {
                Thread.sleep(Math.min(2000L, 50L * attempt * attempt));
            }
        }

        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                "Some batch-get keys remain unprocessed");
        }

        // Phải map kết quả theo PK/SK; thứ tự response không được đảm bảo.
        return List.copyOf(found);
    }

    private static Map<String, AttributeValue> key(
            String tenant, String orderId) {
        return Map.of(
            "PK", Attr.s("TENANT#" + tenant),
            "SK", Attr.s("ORDER#" + orderId)
        );
    }
}
```

Đây là ví dụ đọc hai khóa; code production cần giới hạn đồng thời, backoff có jitter, bảo vệ tổng kích thước và map theo primary key. Đặc biệt: **item không tồn tại có thể không được trả về** dù key được xử lý thành công. Không đánh đồng “vắng trong `Responses`” với “còn trong `UnprocessedKeys`”. Sau khi xử lý hết pending, mới phân loại key thực sự không tìm thấy.

### Nếu cần lấy 100 item nhưng chỉ có 95 response?

Có ít nhất ba nguyên nhân cần tách:

- **Có item không tồn tại**: key đã được xử lý nhưng không có row.
- **Có UnprocessedKeys**: một số key phải retry.
- **Kết nối lỗi trước response**: không đủ bằng chứng về tập kết quả; có thể phải thực hiện lại read với deadline phù hợp.

Ngoài ra, dữ liệu có thể thay đổi giữa các lượt BatchGet retry: **không** hứa một snapshot tại một thời điểm. Nếu nghiệp vụ cần đọc một nhóm item nguyên tử, xem `TransactGetItems`.

## 5. Giao dịch nhiều item: TransactWriteItems và TransactGetItems

DynamoDB cung cấp các transaction API chuyên dụng:

- `TransactWriteItems`: phối hợp `Put`, `Update`, `Delete` và `ConditionCheck`, **all-or-nothing** trong một transaction được DynamoDB hỗ trợ.
- `TransactGetItems`: đọc atomically một tập item theo key, phù hợp khi cần thấy trạng thái nhất quán giữa nhiều item.

Các giới hạn dịch vụ thường được công bố cho mỗi transaction là **tối đa 100 item riêng biệt** và **tổng kích thước dữ liệu của các item trong transaction không quá 4 MB**. Các thao tác thuộc phạm vi DynamoDB **cùng AWS account và Region** được hỗ trợ; không tạo ACID transaction xuyên các Region của global tables hoặc xuyên hệ ngoài DynamoDB. Luôn kiểm tra quota/semantics theo dịch vụ và SDK phiên bản đang triển khai.

### TransactWriteItems có những loại thao tác nào?

| Thao tác | Mục đích | Ví dụ |
| --- | --- | --- |
| `Put` | Tạo/thay một item, có thể có điều kiện | Thêm `OutboxEvent` chỉ khi chưa có key |
| `Update` | Sửa một item, có thể có điều kiện | Order CREATED → CONFIRMED với version đúng |
| `Delete` | Xóa một item, có thể có điều kiện | Xóa một reservation marker theo trạng thái |
| `ConditionCheck` | Kiểm tra một item mà không update nó | Bắt buộc một quyền/quota record thỏa điều kiện |

**Không được** nhắm nhiều hành động trong **cùng một transaction** tới cùng một item, chẳng hạn `ConditionCheck` và `Update` riêng cho cùng primary key. Khi cần “kiểm tra rồi sửa item đó”, đặt `ConditionExpression` **ngay trên hành động `Update`/`Put`/`Delete`**.

### Transaction bảo vệ invariant gì?

Giả sử yêu cầu nghiệp vụ:

> Nếu Order chuyển sang CONFIRMED thì phải tồn tại OutboxEvent mang operation ID tương ứng, và nếu thiếu điều kiện về trạng thái/version thì không được ghi một trong hai.

Khi `Order` và `OutboxEvent` nằm ở **hai item DynamoDB**, `TransactWriteItems` có thể đảm bảo các mutation cùng commit hoặc transaction bị hủy. BatchWriteItem không có bảo đảm này.

Với yêu cầu chỉ chạm **một item**, trước khi chọn transaction hãy cân nhắc `UpdateItem` với `ConditionExpression`. Tạo transaction nhiều item không sửa được lỗi domain model hoặc thiếu idempotency trong ứng dụng.

## 6. Chuyển trạng thái an toàn: Update có điều kiện + Put outbox

Ví dụ bảng `Orders` và `Outbox` đều có hai key `PK`/`SK`:

```text
Orders
  PK = TENANT#T-1
  SK = ORDER#O-17
  status = CREATED
  version = 4

Outbox
  PK = TENANT#T-1
  SK = EVENT#evt-9001
  type = ORDER_CONFIRMED
  orderId = O-17
  aggregateVersion = 5
```

Ghi hai item trong cùng DynamoDB transaction:

```text
TransactWriteItems
  1) UPDATE Orders[T-1, O-17]
     Condition: status=CREATED AND version=4 AND item exists
     Set: status=CONFIRMED, version=5

  2) PUT Outbox[T-1, evt-9001]
     Condition: event item does not already exist

COMMIT:
  cả Order và Event có hiệu lực

CANCEL:
  không có phần ghi nào trong transaction được commit
```

**Không hứa sự kiện đã tới message broker ngay khi transaction commit.** Outbox là một item DynamoDB bền theo chính sách DynamoDB; một publisher khác đọc rồi gửi nó. Nếu publisher chết sau gửi nhưng trước đánh dấu đã gửi, message có thể được phát lại. Consumer vẫn cần `eventId`/idempotency.

Cũng không nên đặt tên sự kiện `ORDER_PAID` nếu việc thanh toán ở gateway **chưa được xác nhận**. Transaction bảo đảm dữ liệu trong DynamoDB, không xác nhận side effect thu tiền ngoài DynamoDB.

## 7. Java SDK 2.x: TransactWriteItems với version và idempotency token

Ví dụ bên dưới viết một use case trọn vẹn với transaction update Order + insert Outbox. Khóa tenant được backend xác thực; `operationId` do request idempotency được cấp và có thể dùng lại khi client retry cùng **nội dung**.

```java
import java.util.Map;
import java.util.Objects;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.Put;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItem;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItemsRequest;
import software.amazon.awssdk.services.dynamodb.model.Update;

public final class ConfirmOrderTransaction {
    private final DynamoDbClient dynamo;

    public ConfirmOrderTransaction(DynamoDbClient dynamo) {
        this.dynamo = Objects.requireNonNull(dynamo);
    }

    public void confirm(
            String authorizedTenant,
            String orderId,
            long expectedVersion,
            String operationId) {

        requireText(authorizedTenant, "tenant");
        requireText(orderId, "orderId");
        requireText(operationId, "operationId");

        Update update = Update.builder()
            .tableName("Orders")
            .key(Map.of(
                "PK", Attr.s("TENANT#" + authorizedTenant),
                "SK", Attr.s("ORDER#" + orderId)
            ))
            .updateExpression(
                "SET #st = :confirmed, #ver = #ver + :one")
            .conditionExpression(
                "attribute_exists(PK) " +
                "AND #st = :created AND #ver = :expected")
            .expressionAttributeNames(Map.of(
                "#st", "status",
                "#ver", "version"
            ))
            .expressionAttributeValues(Map.of(
                ":confirmed", Attr.s("CONFIRMED"),
                ":created", Attr.s("CREATED"),
                ":expected", Attr.n(expectedVersion),
                ":one", Attr.n(1L)
            ))
            .build();

        Put outbox = Put.builder()
            .tableName("Outbox")
            .item(Map.of(
                "PK", Attr.s("TENANT#" + authorizedTenant),
                "SK", Attr.s("EVENT#" + operationId),
                "type", Attr.s("ORDER_CONFIRMED"),
                "orderId", Attr.s(orderId),
                "aggregateVersion", Attr.n(expectedVersion + 1)
            ))
            .conditionExpression("attribute_not_exists(PK)")
            .build();

        dynamo.transactWriteItems(
            TransactWriteItemsRequest.builder()
                .transactItems(
                    TransactWriteItem.builder().update(update).build(),
                    TransactWriteItem.builder().put(outbox).build()
                )
                .clientRequestToken(operationId)
                .build()
        );
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

`Attr.s(...)` và `Attr.n(...)` là helper ở phần 3. Ví dụ đã chọn hai **item khác nhau** trong hai bảng, cùng account/Region. Nó cần bảng/keys/index tồn tại, IAM permissions đúng và cấu hình DynamoDB client phù hợp.

### Những điểm bảo vệ đã có

- `ConditionExpression` trên Update yêu cầu Order hiện hữu, đúng `CREATED` và `expectedVersion`.
- `#ver = #ver + :one` tăng version **trong cùng Update**, không phải `GetItem` rồi `PutItem` dễ lost update.
- `Outbox` sử dụng khóa `(PK,SK)` gắn với `operationId`; conditional Put chặn tạo hai marker cùng key.
- `TransactWriteItems` yêu cầu cả hai mutation hoặc không mutation nào của **lượt transaction đó** được commit theo semantics server.
- `clientRequestToken` giúp yêu cầu transaction có danh tính để cơ chế idempotency của DynamoDB hoạt động **trong cửa sổ được hỗ trợ**.

### Những điểm chưa có, cần bổ sung trong production

- **Không** coi cùng operation ID với payload khác là hợp lệ. Lưu `payloadHash`/normalized request, user/tenant, business state và so sánh khi đọc lại.
- `clientRequestToken` có giới hạn kích thước và **cửa sổ idempotency của TransactWriteItems**; tài liệu AWS mô tả thường là **10 phút** sau khi request gốc hoàn tất. Cần xác minh chính xác theo phiên bản dịch vụ. Sau khoảng đó, token không thay thế một ledger bền.
- Nếu dùng `operationId` dài hoặc có ký tự không hợp lệ cho client token, hãy chuyển sang một token ngắn **ổn định** (ví dụ deterministic UUID) và giữ mapping đến operation ID gốc.
- Sau timeout, có thể transaction **đã commit** nhưng Java chưa nhận được phản hồi. Không suy luận rollback chỉ vì có exception.
- `expectedVersion + 1` phải tránh overflow khi dùng phiên bản dạng `long`; validate miền giá trị ở domain. Dữ liệu version sai kiểu hoặc absent phải được phân loại đúng.
- `conditionExpression("attribute_not_exists(PK)")` được đánh giá đối với **item cùng toàn bộ primary key** trong bảng Outbox; không có nghĩa tenant chỉ được tạo một event trong partition `PK`.
- Nếu DynamoDB là nguồn chuẩn cho Order, cần rõ policy đọc/tính nhất quán; nếu Order thực sự nằm ở MongoDB, đây **không** là transaction bao gồm MongoDB.

### Cancellation và conditional failure

Khi điều kiện `status/version` không đúng hoặc event key đã tồn tại, giao dịch có thể bị hủy với `TransactionCanceledException` và cancellation reasons. Không trả chung một mã nghiệp vụ cho mọi cancellation: có thể do **condition không đạt**, xung đột cạnh tranh, capacity/throttling hoặc lỗi khác. Phải phân loại nguyên nhân dựa trên dữ liệu trả về/exception được SDK hỗ trợ, readback theo quyền tenant khi cần và một policy retry phù hợp.

## 8. TransactGetItems: đọc nhiều item nhất quán, không phải BatchGet mạnh hơn về throughput

Khi muốn đồng thời kiểm tra Order, PaymentMarker và InventoryReservation ở nhiều item, ba lần `GetItem` hoặc một `BatchGetItem` có thể quan sát trạng thái ở các thời điểm khác nhau. `TransactGetItems` cung cấp một transaction đọc atomically các items trong giới hạn hỗ trợ.

Ví dụ Java SDK 2.x:

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.Get;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItem;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItemsRequest;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItemsResponse;

public final class OrderAndEventSnapshot {
    private final DynamoDbClient dynamo;

    public OrderAndEventSnapshot(DynamoDbClient dynamo) {
        this.dynamo = dynamo;
    }

    public TransactGetItemsResponse read(
            String tenant, String orderId, String eventId) {

        Get order = Get.builder()
            .tableName("Orders")
            .key(Map.of(
                "PK", Attr.s("TENANT#" + tenant),
                "SK", Attr.s("ORDER#" + orderId)
            ))
            .build();

        Get event = Get.builder()
            .tableName("Outbox")
            .key(Map.of(
                "PK", Attr.s("TENANT#" + tenant),
                "SK", Attr.s("EVENT#" + eventId)
            ))
            .build();

        return dynamo.transactGetItems(
            TransactGetItemsRequest.builder()
                .transactItems(
                    TransactGetItem.builder().get(order).build(),
                    TransactGetItem.builder().get(event).build()
                )
                .build()
        );
    }
}
```

Kết quả gồm các response theo thứ tự yêu cầu; mỗi vị trí có thể không chứa item nếu key không tồn tại. Caller phải kiểm tra item map thay vì giả định `responses().get(0)` luôn có `status`. Đoạn code trả raw response để minh họa API; production nên ánh xạ ngay sang DTO có kiểm tra kiểu, không giữ một `TransactGetItemsResponse` rất lớn trong cache.

**Phân biệt:**

- `BatchGetItem` phù hợp nhiều lookup độc lập và có `UnprocessedKeys` cần retry.
- `TransactGetItems` phù hợp tập item phải đọc atomically; nó không phải API query điều kiện, không đọc tùy ý qua GSI, không dùng làm thay thế mọi `Query`/`Scan`.
- Transaction read có giới hạn số item/tổng kích thước, có chi phí capacity/latency cao hơn đường đọc thông thường. Nếu chỉ cần một Order theo key, `GetItem` có strong consistency có thể là lựa chọn đơn giản hơn.

Nếu có nhiều writer cập nhật trạng thái trong lúc đọc, cần quyết định **invariant** nào thực sự yêu cầu snapshot multi-item. Không dùng transaction read chỉ vì muốn tất cả các màn hình dashboard luôn có dữ liệu “mới nhất”; projection ngoài DynamoDB vẫn có độ trễ riêng.

## 9. Một UpdateItem có điều kiện đôi khi là đủ

Đối với một Order item có `status` và `version`, nếu cả hai field nằm trong cùng item thì DynamoDB có thể bảo vệ chuyển trạng thái bằng **một UpdateItem có điều kiện**.

```text
UpdateItem Orders[PK=TENANT#T-1,SK=ORDER#O-17]
  UpdateExpression:
    SET #status = :confirmed,
        #version = #version + :one

  ConditionExpression:
    attribute_exists(PK)
    AND #status = :created
    AND #version = :expected
```

Nếu hai writer cùng gửi `expectedVersion=4`, chỉ writer có điều kiện còn đúng tại lúc thao tác được áp dụng mới thành công. Writer khác nhận conditional failure và phải đọc lại trước khi quyết định retry theo nghiệp vụ. Đây là một phép ghi nguyên tử **trên một item**, không cần tạo transaction hai item.

### Khi nào thật sự cần nhiều item?

- Một `Order` đổi trạng thái và một `OutboxEvent` mới phải xuất hiện cùng nhau.
- Một reservation cần cập nhật `Inventory` và ghi một `Reservation` ở item khác với invariant “không giữ quá số lượng”.
- Một ownership transfer cần sửa các item liên quan trong cùng ranh giới, theo điều kiện đã định nghĩa.
- Một use case cần kiểm tra trạng thái item A và cập nhật item B atomically; có thể dùng `ConditionCheck` cho A, `Update` cho B **nếu hai item khác nhau**.

Nếu một aggregate có thể được biểu diễn gọn trong **một item** mà không vượt kích thước/hot key và đáp ứng đường đọc, mô hình đó có thể giảm chi phí coordination. Nhưng không cố nhồi toàn bộ lịch sử vào item 400 KB chỉ để tránh transaction; partition/sort key và access patterns vẫn quan trọng.

## 10. Atomicity không đồng nghĩa “mọi lời gọi Java đều biết kết quả”

Một trong những tình huống nguy hiểm nhất là server đã commit nhưng client nhận timeout.

```text
T0  Java gửi TransactWriteItems(token=op-9001)
T1  DynamoDB kiểm tra condition và commit Order + Outbox
T2  Phản hồi commit không đến được Java
T3  Java thấy client timeout / connection error
T4  API phải quyết định retry hay trả trạng thái chưa rõ
```

**Client exception không phải một “negative commit receipt”.** Có thể có lỗi trước khi request tới service, trong lúc xử lý hoặc sau commit khi truyền response. Một exception chung không đủ chứng minh transaction chưa có tác dụng.

### Cửa sổ idempotency và idempotency bền

DynamoDB cung cấp `ClientRequestToken` cho `TransactWriteItems` để giúp lặp lại **cùng transaction với cùng tham số** trong thời gian được hỗ trợ. Với token giống nhau nhưng parameter khác, dịch vụ có thể trả `IdempotentParameterMismatch`. Nhưng ứng dụng vẫn cần **operation record bền**:

```text
OperationId: op-9001
Tenant: T-1
OrderId: O-17
ExpectedVersion: 4
PayloadHash: sha256(normalizedRequest)
BusinessOutcome: CONFIRMED
EventId: evt-9001
```

Một marker nằm ở `Outbox` có unique key theo `eventId` có thể đóng vai trò bằng chứng đã commit trong cùng transaction, nếu thiết kế đảm bảo marker đó không bị tạo bởi đường ghi khác. Sau timeout, đọc trạng thái cùng marker và so **tenant + operationId + payloadHash**:

- Marker tồn tại, payload khớp, Order version/status phù hợp → có thể xác nhận `ALREADY_APPLIED` hoặc trả kết quả trước đó.
- Marker tồn tại nhưng payload khác → `IDEMPOTENCY_CONFLICT`, không tự coi là thành công.
- Marker chưa xuất hiện theo đường đọc đã chọn → chưa đủ để kết luận ngay “transaction đã rollback” nếu đang có request in-flight/replication/routing; cần retry/đối soát theo deadline và protocol.
- Nếu trạng thái Order là `CONFIRMED` nhưng marker không trùng operation ID → một thao tác khác có thể đã chuyển trạng thái; không gán công lao cho request này.

Sử dụng read consistency phù hợp khi đối soát. Một GSI projection có thể chưa phản ánh thay đổi ngay; tra theo primary key bằng consistent read hoặc transaction read theo nhu cầu, không dựa vào một index eventual read để khẳng định không có marker.

### Batch timeout còn khó hơn

Với `BatchWriteItem` không có response vì mất kết nối, có thể **một phần item đã được ghi**. Vì batch không có một commit nguyên tử chung, application phải biết có thể cần đối soát **từng key** và payload/version, không được dùng một operation token tưởng tượng để xác nhận cả batch.

## 11. Retry, throttling, capacity và backoff: batch và transaction khác cách phục hồi

| Lỗi/tình huống | Batch API | Transaction API |
| --- | --- | --- |
| Capacity/throttling | Có thể trả `UnprocessedItems/Keys`; retry subset | Thường giao dịch không commit nếu bị hủy, nhưng cần phân loại lỗi/response |
| Một điều kiện nghiệp vụ không đạt | BatchWrite không hỗ trợ conditional per item | Transaction canceled; toàn nhóm không commit theo semantics service |
| Lỗi một item không hợp lệ lúc validate request | Có thể từ chối toàn request theo loại lỗi | Có thể hủy toàn transaction |
| Network timeout không có response | Không biết item nào đã xử lý | Không rõ commit đã xảy ra chưa; cần token/đối soát |
| Retry sau response rõ ràng | Chỉ phần Unprocessed | Không “retry riêng một nửa transaction”; retry toàn đơn vị khi an toàn |
| Multi-item atomicity | Không | Có trong phạm vi transaction |
| Chi phí capacity | Mỗi item thực hiện/đọc dùng capacity | Transaction thường có overhead/chi phí capacity cao hơn tương ứng |
| Hot partition | Vẫn có thể throttling dù batch nhỏ | Vẫn gây conflict/throttling; transaction không loại hot key |

### Exponential backoff với jitter

Một policy minh họa:

```text
attempt = 1..N
baseDelay = 100ms
capDelay = 3000ms

maxDelay = min(capDelay, baseDelay * 2^(attempt-1))
sleep random(0, maxDelay)
retry only when classification allows it
```

Cần giới hạn thời gian tổng `deadline` và không tạo retry storm khi cả nhiều service đồng loạt lỗi. Với `UnprocessedItems`, retry đúng subset. Với transaction, phân biệt **conditional business rejection** (không retry y nguyên), **transaction conflict/throttling** (có thể retry bounded) và **unknown commit outcome** (token + đối soát, không mù quáng tạo tác dụng mới).

SDK cũng có retry policy ở tầng HTTP/client. Nếu service, repository và API gateway cùng tự retry, số lần thử thực tế có thể **nhân lên**. Cần một chính sách thống nhất và metrics theo từng layer.

### Capacity có thể vẫn là vấn đề dù Request chỉ có 2 item

Một transaction update Order rất nóng và insert outbox ít tải có thể gặp conflict hoặc throttling vì item/partition nóng. Thay đổi `BatchWriteItem` thành `TransactWriteItems` để có atomicity **không giải quyết** bottleneck về partition distribution, WCU/RCU, GSI write amplification hay contention. Đo latency P95/P99, consumed capacity, throttling reasons, key distribution và retry.

## 12. Isolation, strongly consistent read và giới hạn của global tables

DynamoDB hỗ trợ read modes và transaction isolation trong phạm vi API. Một điều cần phân biệt:

- **Strongly consistent GetItem/BatchGetItem cho từng item** không phải một transaction snapshot giữa nhiều items.
- **TransactGetItems** phục vụ đọc nhiều item atomically trong phạm vi dịch vụ hỗ trợ.
- **TransactWriteItems** commit hoặc hủy một tập mutation, nhưng kết quả của một **chuỗi GetItem/Query riêng lẻ** không tự là snapshot transaction chung.
- **GSI** thường có mô hình đọc eventual consistency; cập nhật index và đường đọc qua GSI không thay thế việc đọc transaction theo primary key.
- Dữ liệu đồng bộ qua **DynamoDB Global Tables** sang Region khác không được tự coi là nằm trong chính transaction regional. Phải xác định chế độ replication/consistency của Global Tables đang dùng và hành vi giữa các Region theo tài liệu hiện hành.

### Tình huống đọc xen giữa hai request

Giả sử transaction thay đổi hai item:

```text
Order.status: CREATED -> CONFIRMED
OutboxEvent: absent -> present
```

Một client đọc Order bằng `GetItem` rồi đọc Outbox bằng `GetItem` **ở hai thời điểm khác nhau** có thể quan sát trạng thái không cùng thời điểm khi có các transaction khác xen vào. Nếu endpoint cần một cặp nhất quán, dùng `TransactGetItems` hoặc tổ chức dữ liệu/read protocol phù hợp.

Ngược lại, nếu outbox chỉ là chi tiết vận hành để worker xử lý, UI thường chỉ cần đọc Order theo key và không cần transaction read đa item trên mọi request.

### Không có ACID qua DynamoDB và Redis/MongoDB/Cassandra/Neo4j

`TransactWriteItems` có thể nhóm nhiều bảng DynamoDB **trong cùng phạm vi account/Region được hỗ trợ**. Nó **không** bao gồm:

- Ghi MongoDB order hoặc transaction MongoDB khác.
- Cập nhật Redis cache, rate limiter hay lease.
- Ghi Cassandra history projection.
- Tạo relationship trong Neo4j.
- Phát Kafka/SNS/SQS message hoặc gọi payment gateway trực tiếp.
- Transaction tương ứng ở Region khác.

Cần outbox/Streams, publisher, idempotent consumer, versioned events, compensation hoặc saga theo yêu cầu. Một transaction nguồn thành công chỉ chứng minh **nguồn** đã commit; các read model có thể bắt kịp sau.

## 13. DynamoDB Streams, outbox và idempotent consumers

Khi cần cập nhật graph Neo4j hay cache Redis sau khi một Order được ghi trong DynamoDB, có thể sử dụng **DynamoDB Streams** hoặc một outbox item như một nguồn sự kiện. Tuy nhiên, cần phân biệt:

- Streams ghi nhận thay đổi của các item theo cấu hình stream view; **không tự biến việc gửi message bên ngoài thành một phần của TransactWriteItems**.
- Nếu consumer lỗi rồi được gọi lại, cùng record/event có thể được xử lý nhiều lần tùy cơ chế delivery/replay.
- Nếu một workflow thay đổi nhiều item trong một transaction, consumer không nên suy diễn rằng việc nhận một stream record riêng lẻ đồng nghĩa tất cả projection bên ngoài đã hoàn tất.
- Outbox event có `eventId`/`aggregateVersion` giúp consumer đánh dấu tiến độ và xử lý trùng.
- TTL, retention và giới hạn replay của stream/outbox phải phù hợp thời gian outage; có chính sách rebuild khi vượt cửa sổ retention.

Ví dụ:

```text
DynamoDB TransactWriteItems
  Orders[O-17] -> CONFIRMED
  Outbox[evt-9001] -> ORDER_CONFIRMED
          |
          v
Publisher / DynamoDB Streams processor
          |
          +--> Redis: invalidate cached order
          +--> Cassandra: append history by eventId
          +--> Neo4j: MERGE nodes/relationships + dedup marker
          |
          v
Projection watermark / reconciliation
```

Phân biệt **business idempotency** và **transport retry**. Một event có thể phát lại nhiều lần; mỗi consumer phải có định danh ổn định, kiểm tra version/payload và tránh double-effect. Redis `INCR` là một command nguyên tử nhưng không idempotent cho event replay; Neo4j `MERGE` chỉ giúp định danh node, không tự chặn mọi side effect của cùng event; Cassandra batch cũng không tạo transaction với DynamoDB.

## 14. Những hiểu nhầm phổ biến cần nhận diện

| Nhận định | Vì sao sai | Cách nghĩ đúng |
| --- | --- | --- |
| “BatchWriteItem nhận HTTP 200 nên mọi item đã ghi.” | Response có thể chứa `UnprocessedItems`. | Đọc danh sách pending và retry subset. |
| “BatchWriteItem thực hiện 25 item nguyên tử cùng lúc.” | Atomicity nằm ở mỗi Put/Delete; không ở toàn batch. | Dùng transaction khi có invariant nhiều item. |
| “Batch có thể UPDATE với condition.” | BatchWriteItem chỉ hỗ trợ Put/Delete và không có conditional expression. | Dùng UpdateItem/TransactWriteItems. |
| “BatchGetItem có ConsistentRead=true là snapshot nhiều item.” | Consistency per-item khác multi-item transaction. | Dùng TransactGetItems khi cần đọc atomically. |
| “Retry nguyên batch luôn an toàn.” | Có thể overwrite item đã thay đổi sau lượt đầu. | Retry Unprocessed; đối soát/version khi outcome unknown. |
| “Transaction chỉ là batch đắt hơn.” | Transaction có all-or-nothing, condition checks và conflict semantics khác. | Chọn theo invariant, không theo số item. |
| “Client token ngăn trùng mãi mãi.” | Idempotency token có thời hạn và yêu cầu tham số giống nhau. | Có operation marker/ledger bền. |
| “Transaction failed nghĩa là không có điều gì xảy ra.” | Với response timeout, commit có thể đã thành công. | Giữ UNKNOWN, tra cứu marker/nguồn. |
| “Nếu một condition sai, DynamoDB vẫn ghi các item còn lại.” | Với transaction được thực thi đúng, nhóm bị hủy, không partial commit. | Phân loại cancellation, không báo partial success. |
| “Transaction DynamoDB sẽ cập nhật GSI và Region khác tức thời.” | Index/replication có consistency riêng. | Hiểu primary-key reads và global tables mode. |
| “Tạo Outbox rồi gọi gateway trong transaction là một ACID unit.” | Gateway không thuộc DynamoDB transaction. | Outbox, idempotent external call, reconciliation. |
| “Transaction giúp hot key hết throttling.” | Capacity/partition contention vẫn tồn tại. | Thiết kế khóa, phân tải và đo throughput. |

## 15. Checklist thiết kế theo mức rủi ro

Trước khi triển khai, trả lời rõ:

1. **Nguồn sự thật** là DynamoDB hay MongoDB? Redis/Cassandra/Neo4j chỉ là projection hay cũng có quyền ghi nghiệp vụ?
2. Đường ghi nào chứa **một item**, đường nào chứa **nhiều item phụ thuộc**?
3. Có business invariant kiểu “Order confirmed ⇔ event/outbox tồn tại” không?
4. Những hành động nào cần `ConditionExpression`, uniqueness, version hoặc idempotency key?
5. Khi batch có `UnprocessedItems/Keys`, ai lưu pending và chịu trách nhiệm retry?
6. Khi request timeout không có response, làm sao tra cứu outcome theo operation ID?
7. SDK retry và application retry được giới hạn thế nào? Có jitter, deadline và backpressure không?
8. Tất cả item transaction có nằm trong **đúng cùng account/Region và bảng được hỗ trợ** không?
9. Có đọc qua GSI hoặc global tables không? Độ trễ/độ mới được hứa ở API là gì?
10. Có yêu cầu đọc snapshot nhiều item không, hay chỉ cần một strong GetItem?
11. Một transaction cập nhật nhiều item có gặp hot partition, conflict hoặc quota quá lớn không?
12. Ngoài DynamoDB, event có thể được replay không? Consumer có ledger và replay recovery không?
13. Khi record bị xóa TTL/retention, có còn bằng chứng chống retry trùng trong thời hạn nghiệp vụ không?
14. Có integration test cạnh tranh và fault injection ở môi trường thử tương ứng không?

Đừng tạo transaction cho mọi API chỉ vì “an toàn hơn”, và đừng dùng batch cho một invariant quan trọng chỉ vì “nhanh hơn”. Kiến trúc tốt là chọn **ranh giới nguyên tử nhỏ nhất bảo vệ đúng quy tắc**, đo chi phí và thiết kế recovery cho các phần còn lại.

## 16. Kiểm thử concurrency, partial batch và unknown outcome

Unit test tạo đúng request object chỉ chứng minh cú pháp SDK. Cần integration test trên DynamoDB Local khi phù hợp và kiểm thử có kiểm soát trên môi trường DynamoDB/AWS test để chứng minh throttling, capacity, IAM và failure behavior thực tế.

| Kịch bản | Thiết lập | Oracle |
| --- | --- | --- |
| BatchWrite 2 item thành công | Gửi 2 PutRequest độc lập | `UnprocessedItems` rỗng; đọc thấy cả hai |
| BatchWrite xử lý một phần | Throttle/harness mô phỏng response có pending | Retry đúng pending subset, không gửi lại toàn bộ |
| BatchWrite mất response | Network drop sau request | Không tuyên bố cả batch thất bại; đối soát từng item |
| PutRequest overwrite | Hai writer ghi cùng key với dữ liệu cũ/mới | Nhận thấy batch không có conditional version |
| BatchGet thiếu item | Gửi 3 key, chỉ có 2 tồn tại | Không coi key vắng là pending khi unprocessed rỗng |
| BatchGet UnprocessedKeys | Server/harness báo key chưa xử lý | Retry key đó, không duplicate kết quả theo index |
| BatchGet thứ tự đảo | Server trả row không theo request order | Ghép theo PK/SK, không theo vị trí mảng |
| Single UpdateItem CAS | Hai writer dùng expectedVersion=4 | Không cả hai cùng thành công |
| TransactWrite success | Order CREATED + Outbox absent | Cả hai item xuất hiện đúng trạng thái/version |
| Transaction condition false | Order version sai | Không item nào trong transaction được commit |
| Transaction duplicate event | Cùng eventId, payload giống/khác | Replay tương đương hoặc idempotency conflict, không nhân event |
| Transaction conflict | Hai transaction sửa cùng Order đồng thời | Phân loại transient/condition và bảo vệ invariant |
| Transaction timeout sau commit | Drop response ở thời điểm thích hợp | UNKNOWN; tra operation marker, không retry mù |
| ClientRequestToken mismatch | Dùng token cũ với payload thay đổi trong cửa sổ | Từ chối mismatch, không coi request khác là replay |
| Token ngoài thời hạn | Thử retry trễ có kiểm soát | Marker/condition bền vẫn bảo vệ business effect |
| Transaction vượt quota | Hơn giới hạn item hoặc tổng kích thước | Request bị từ chối; không thay bằng batch để giả ACID |
| Global tables | Kiểm tra region và mode replication | Không hứa cross-region atomic transaction ngoài contract |
| Projection replay | Gửi lại event Outbox nhiều lần tới consumer | Redis/Cassandra/Neo4j không tạo side effect sai |
| Hot key/throttling | Tải cùng PK, nhiều concurrent writers | P95/P99, retries, capacity, conflict trong ngân sách |

### Test điều kiện sai với hai item

```text
Seed:
  Orders[T-1,O-17] = { status=CREATED, version=5 }
  Outbox[T-1,evt-9001] = absent

Request:
  TransactWriteItems:
    Update Order IF version=4
    Put Outbox evt-9001 IF absent

Expected:
  Transaction canceled (condition fails)
  Order vẫn version=5, status=CREATED
  Outbox vẫn absent
```

Đây là phép thử phân biệt **transaction all-or-nothing** với batch. Với batch, một Put có thể thành công trong khi Put còn lại pending; không có conditional version và rollback nhóm như trên.

### Test cạnh tranh có barrier

Hai request cùng `expectedVersion=4` và khác operation ID, cùng muốn confirm Order:

```text
T0  Seed Order version=4, status=CREATED
T1  Worker A chuẩn bị TransactWrite token=op-A
T1  Worker B chuẩn bị TransactWrite token=op-B
T2  Barrier cho A/B gửi gần đồng thời
T3  DynamoDB xử lý contention/conditions

Assert:
  chỉ một transition được công nhận thành công
  version cuối là 5
  đúng một outbox event thuộc transition được commit
  không có ghost outbox event từ transaction bị hủy
```

Nếu worker thua nhận transaction conflict và retry, phải đọc lại trạng thái/version; không tiếp tục dùng `expectedVersion=4` vô hạn. Cần phân biệt kết quả `TransactionCanceledException` có thông tin điều kiện với response không có vì timeout.

### Test thất bại có bằng chứng

- Ghi `operationId`, payload hash, tenant, request token, API loại gì, retry attempt và thời điểm.
- Lưu `UnprocessedItems/Keys` đã chuẩn hóa (không log payload chứa PII/secrets), tổng item gửi, số đã trả và số pending.
- Với transaction, log cancellation reason/error code, thông tin commit/unknown, target keys đã làm sạch.
- Đọc lại theo primary key và consistency policy để xác minh state nguồn.
- Chọn **PASS**, **FAIL** hoặc **INCONCLUSIVE** nếu thiếu bằng chứng về kết quả commit.
- Không tạo throttling/failover gây ảnh hưởng cluster production dùng chung; DynamoDB Local có giới hạn mô phỏng so với dịch vụ quản lý thực.

## 17. Bài tập: chọn Batch hay Transaction trong dịch vụ Java NoSQL

Một nền tảng thương mại dùng:

- DynamoDB lưu `Orders` và `Outbox` trong cùng AWS account/Region.
- MongoDB lưu catalog tài liệu, Redis cache trạng thái, Cassandra lưu lịch sử, Neo4j lưu quan hệ khách–đơn.
- `POST /orders/{orderId}/confirm` nhận `operationId` và `expectedVersion`.
- Một batch importer thêm 10.000 ProductReadModel item độc lập từ kho dữ liệu nguồn.
- Dashboard cần tải 50 đơn theo khóa và đôi khi cần so Order với PaymentMarker theo một mốc nhất quán.
- Event consumer có thể nhận trùng khi publisher timeout; Global Tables có thể được dùng cho một số read ở Region khác.

### Nhiệm vụ

1. Chọn API phù hợp cho import 10.000 item độc lập và cho Order + Outbox phải cùng commit. Giải thích sự khác nhau về partial success.
2. Thiết kế cách chunk `BatchWriteItem` tối đa theo quota và retry chỉ `UnprocessedItems` với exponential backoff/jitter/deadline.
3. Viết `BatchGetItem` để lấy 50 Order keys; phân biệt key không tồn tại với `UnprocessedKeys` và bảo đảm map theo primary key, không theo thứ tự response.
4. Viết `TransactWriteItems` với Update Order có `ConditionExpression` và Put Outbox có unique key/condition. Nêu giới hạn không nhắm cùng item hai lần trong một transaction.
5. Thiết kế `ClientRequestToken`, operation ID, payload hash và record đối soát để xử lý timeout sau commit và retry trễ hơn cửa sổ token.
6. Viết `TransactGetItems` đọc Order và PaymentMarker khi cần snapshot multi-item; giải thích vì sao `BatchGetItem ConsistentRead=true` không tương đương.
7. Thiết kế thử nghiệm hai request confirm cùng version, transaction bị hủy giữa chừng và response mất.
8. Giải thích vì sao transaction DynamoDB không commit cùng MongoDB/Redis/Cassandra/Neo4j hay một global-table Region khác; đề xuất outbox/Streams và consumers có dedup.
9. Đo capacity, p95/p99 latency, throttling, hot partitions, transaction conflicts và số lượng pending sau mỗi batch.
10. Lập runbook cho ba kết quả `APPLIED`, `REJECTED_PRECONDITION` và `UNKNOWN`; không gom tất cả vào HTTP 500 hoặc retry vô hạn.

### Gợi ý đối chiếu

- **Bulk import độc lập:** dùng `BatchWriteItem` theo chunk, theo dõi `UnprocessedItems`, retry subset có backoff và có checkpoint. Nếu dữ liệu có version/conditional overwrite, chuyển sang API có điều kiện thay vì batch Put vô điều kiện.
- **Order + Outbox:** `TransactWriteItems` với điều kiện status/version trên Update và event key riêng trên Put bảo vệ invariant all-or-nothing trong DynamoDB.
- **Nhiều lookup đơn độc lập:** `BatchGetItem`, nhớ response không theo thứ tự input và `UnprocessedKeys`. Nếu yêu cầu đọc một snapshot multi-item, dùng `TransactGetItems`.
- **Timeout:** retry cùng token trong cửa sổ idempotency khi hợp lệ, kết hợp readback marker/operation ID và payload hash cho bảo đảm dài hạn. Không coi exception là bằng chứng chưa ghi.
- **Multi-store:** sự kiện có version/ID được phát qua outbox/Streams; Redis, Cassandra, Neo4j đồng bộ riêng với replay, dedup và reconciliation. DynamoDB transaction không bao trùm hệ khác.
- **Đánh giá:** nhìn cả correct invariants, capacity cost, latency, hot keys, error rate và khả năng khôi phục sau partial/unknown outcome, không chỉ benchmark throughput bình thường.

**Điểm cần nhớ:** `BatchWriteItem` và `BatchGetItem` **gộp thao tác để giảm overhead**, không tạo ACID cho cả nhóm; `UnprocessedItems` và `UnprocessedKeys` là phần cần xử lý tiếp. `TransactWriteItems` và `TransactGetItems` được thiết kế cho **nguyên tử nhiều item** trong phạm vi DynamoDB hỗ trợ, với giới hạn, condition checks và chi phí phối hợp riêng. Chọn API theo invariant, đọc kỹ phản hồi, giữ định danh thao tác bền và thiết kế retry/đối soát — nhất là khi Java timeout hoặc luồng dữ liệu tiếp tục sang MongoDB, Redis, Cassandra, Neo4j.

