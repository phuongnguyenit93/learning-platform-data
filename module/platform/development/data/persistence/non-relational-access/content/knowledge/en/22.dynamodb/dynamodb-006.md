# Ghi có điều kiện và biểu thức cập nhật

## 1. Vấn đề: đọc rồi ghi không phải là một điều kiện nguyên tử

Trong hệ thống Java sử dụng Amazon DynamoDB, các bài toán như “chỉ tạo đơn nếu chưa tồn tại”, “chỉ đổi trạng thái khi còn ở PENDING”, “chỉ trừ kho nếu đủ số lượng”, hoặc “không ghi đè phiên bản mới hơn” xuất hiện thường xuyên. Một cách viết dễ sai là **đọc dữ liệu, kiểm tra trong Java, sau đó ghi vô điều kiện**:

```text
Tồn kho hiện tại = 1

Request A: GetItem -> quantity=1
Request B: GetItem -> quantity=1

Request A: PutItem/UpdateItem -> quantity=0
Request B: PutItem/UpdateItem -> quantity=0

Hai yêu cầu đều thông báo đặt hàng thành công,
nhưng chỉ có một đơn vị tồn kho.
```

Dù `GetItem` dùng strongly consistent read, vẫn có khoảng thời gian giữa phép đọc và phép ghi để một request khác thay đổi item. Thêm `synchronized` trong một JVM không giải quyết khi ứng dụng chạy nhiều instance, nhiều thread, Lambda hoặc region.

DynamoDB cung cấp **conditional writes**: điều kiện được đánh giá và mutation được áp dụng **nguyên tử trên item bị ghi** trong phạm vi bảo đảm của thao tác. Kết hợp với **update expressions**, Java có thể diễn đạt:

```text
Nếu item còn version=7 và quantity >= 1:
    quantity = quantity - 1
    version  = version + 1
Nếu không:
    không áp dụng mutation
```

Đây là chủ đề **“Ghi có điều kiện và biểu thức cập nhật”** của chương **DynamoDB**, thuộc module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát Java truy cập các mô hình NoSQL document, key–value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá nhất quán, giao dịch, chỉ mục, mở rộng và xử lý lỗi. DynamoDB bổ sung góc nhìn **NoSQL managed key–value/document**, nơi truy cập bằng primary key và điều kiện được diễn đạt qua expression thay vì transaction SQL mặc định.

Sau bài học, bạn có thể:

1. Phân biệt `ConditionExpression` và `UpdateExpression` ở cấp API.
2. Tạo mới có điều kiện bằng `PutItem` + `attribute_not_exists`.
3. Sử dụng `SET`, `REMOVE`, `ADD` và `DELETE` trong biểu thức cập nhật.
4. Đặt placeholder `#name`, `:value`, hàm `if_not_exists` và `list_append` đúng ngữ nghĩa.
5. Thiết kế CAS/version, trừ tồn kho và state transitions chống lost update.
6. Sử dụng AWS SDK for Java 2.x, xử lý `ConditionalCheckFailedException` và timeout có kết quả chưa rõ.
7. Chọn `TransactWriteItems` khi bất biến liên quan nhiều item.
8. Kiểm thử race, idempotency, capacity, IAM, TTL và các tình huống lỗi thực tế.

## 2. Một item DynamoDB và ranh giới atomicity

Giả sử bảng `Inventory` có partition key `sku` (String), các attributes:

```json
{
  "sku": "SKU-101",
  "quantity": 12,
  "version": 7,
  "status": "ACTIVE",
  "updatedAt": "2026-11-29T08:00:00Z",
  "tags": ["sale", "warehouse-a"]
}
```

DynamoDB quản lý item theo primary key. Bảng có thể có partition key đơn hoặc composite key gồm **partition key + sort key**. Các thao tác `PutItem`, `UpdateItem` và `DeleteItem` nhắm vào **một item được chỉ định bằng đầy đủ primary key**.

Một conditional write bảo đảm kiểm tra điều kiện và thay đổi item đó là một thao tác nguyên tử: nếu điều kiện không thỏa, mutation không được áp dụng cho item.

Nhưng nó **không** tự đồng thời cập nhật một item đơn hàng ở bảng khác. Điều kiện chỉ đọc những thuộc tính của item được nhắm tới (và ngữ nghĩa bổ sung được hỗ trợ trong API/transaction), không thể dùng trực tiếp `ConditionExpression` của `UpdateItem` để kiểm tra tùy ý toàn bộ tập item.

### 2.1. Ba lớp logic khác nhau

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Key** | Item nào bị nhắm tới? | `sku = SKU-101` |
| **ConditionExpression** | Có được thực hiện ghi? | `quantity >= :requested` |
| **UpdateExpression** | Nếu được ghi, sửa điều gì? | `SET quantity = quantity - :requested` |

Cả ba phải được thiết kế cùng nhau. Nếu key sai thì điều kiện đúng trên **item sai** cũng là một bug, đặc biệt khi nhiều tenant chung bảng.

### 2.2. Không nhầm Query filter với điều kiện ghi

- `KeyConditionExpression` của `Query` lọc theo partition/sort key trong hoạt động đọc.
- `FilterExpression` của `Query/Scan` lọc kết quả sau bước đọc tương ứng, **không phải điều kiện ghi nguyên tử**.
- `ConditionExpression` của `PutItem/UpdateItem/DeleteItem` được đánh giá cùng write để chấp nhận hoặc từ chối mutation.
- `UpdateExpression` mô tả field mutation của `UpdateItem`.

Không lấy `Query` trả một item phù hợp rồi coi `UpdateItem` tiếp theo đã được bảo vệ bởi filter đó.

## 3. Conditional writes: ba cách ghi và điều kiện áp dụng

| API | Không có condition | Khi có condition |
| --- | --- | --- |
| `PutItem` | Ghi cả item; cùng key có thể thay item cũ | Chỉ thay/tạo nếu điều kiện đúng |
| `UpdateItem` | Cập nhật thuộc tính; có thể **upsert** item chưa tồn tại | Chỉ cập nhật nếu condition đúng |
| `DeleteItem` | Xóa item theo key; thiếu item không nhất thiết là lỗi | Chỉ xóa khi condition đúng |
| `ConditionCheck` trong transaction | Không phải API mutation độc lập | Kiểm tra một item trong `TransactWriteItems` |

Một lỗi thường gặp là tưởng `PutItem` tương đương SQL `INSERT` create-only. Thực tế **PutItem không điều kiện có thể thay thế toàn bộ item cùng key**, và các thuộc tính cũ không được gửi lại có thể biến mất. Tương tự, `UpdateItem` không điều kiện có thể khởi tạo item mới với các attributes được set.

### 3.1. Tạo mới khi chưa có key

```text
PutItem:
  Key = SKU-101
  ConditionExpression = attribute_not_exists(#pk)
```

Khi đã có item cùng key, điều kiện thất bại và DynamoDB không thực hiện PutItem.

Với composite primary key, `PutItem` vẫn nhắm một item theo cả partition và sort key. Điều kiện `attribute_not_exists(pk)` được đánh giá trên item cụ thể đó; cần truyền **đầy đủ key** và nắm chính sách uniqueness thực tế.

### 3.2. Cập nhật khi item đã tồn tại

```text
UpdateItem:
  Key = SKU-101
  ConditionExpression = attribute_exists(#pk)
  UpdateExpression = SET #name = :name
```

Condition bảo vệ use case “update-existing”, ngăn tạo partial item khi key chưa tồn tại.

### 3.3. Xóa khi trạng thái phù hợp

```text
DeleteItem:
  Key = ORDER#701
  ConditionExpression =
    attribute_exists(#pk) AND #status = :cancelled
```

Lúc này xóa chỉ thành công khi item tồn tại và có trạng thái mong đợi. Nếu hai request cạnh tranh đổi trạng thái, condition được đánh giá khi write áp dụng, không dựa trên một `GetItem` lỗi thời.

## 4. `ConditionExpression` dùng được những gì?

DynamoDB hỗ trợ các phép kiểm tra thuộc tính và điều kiện logic qua expression syntax.

Các nhóm thường dùng:

| Biểu thức | Ý nghĩa |
| --- | --- |
| `attribute_exists(#a)` | Attribute có tồn tại trên item không? |
| `attribute_not_exists(#a)` | Attribute không tồn tại |
| `#a = :v`, `#a <> :v` | Bằng/khác |
| `#a < :v`, `#a <= :v`, `#a > :v`, `#a >= :v` | So sánh theo loại được hỗ trợ |
| `#a BETWEEN :low AND :high` | Nằm trong khoảng |
| `#a IN (:v1, :v2)` | Thuộc tập giá trị liệt kê |
| `begins_with(#a, :prefix)` | Chuỗi/binary bắt đầu bằng prefix |
| `contains(#a, :member)` | Kiểm tra thành phần phù hợp theo type |
| `attribute_type(#a, :type)` | Kiểm tra kiểu DynamoDB |
| `size(#a)` | Kích thước theo type được hỗ trợ |
| `AND`, `OR`, `NOT`, `(...)` | Ghép điều kiện logic |

Ví dụ:

```text
attribute_exists(#pk)
AND #status = :pending
AND #version = :expected
AND #quantity >= :requested
```

### 4.1. Condition không phải ngôn ngữ truy vấn tùy ý

`ConditionExpression` của một write chỉ kiểm tra item bị nhắm tới. Không thể viết một condition trong `UpdateItem` rằng “không tồn tại bất kỳ order nào ở mọi partition có cùng email” bằng một câu scan ngầm.

Muốn uniqueness qua item khác, hãy thiết kế một item guard/index chuyên dụng với conditional put, hoặc sử dụng transaction khi cần cập nhật nhiều item nguyên tử.

### 4.2. Phải hiểu missing attribute

`#quantity >= :requested` không đúng nếu quantity chưa tồn tại hoặc type không phù hợp. Nếu cần chỉ thao tác trên item đã tạo hoàn chỉnh, thêm:

```text
attribute_exists(#pk)
AND attribute_exists(#quantity)
AND #quantity >= :requested
```

Điều kiện về type/schema nên được kiểm tra/kiểm soát riêng, không lấy một phép so sánh làm hệ thống validation toàn diện.

### 4.3. `attribute_exists` khác `attribute_type(..., NULL)`

Trong DynamoDB, một attribute có thể mang type `NULL`. Khi đó:

- Attribute **có tồn tại** về mặt item document.
- Giá trị mang kiểu DynamoDB `NULL`.
- `attribute_not_exists(attribute)` không có nghĩa “giá trị bằng NULL”.

Đừng bê ngữ nghĩa CQL Cassandra `null` (thường mang ý nghĩa xóa cell/tombstone) sang DynamoDB. Nếu muốn bỏ hẳn attribute, dùng `REMOVE` trong update.

## 5. Expression attribute names và values: tránh nhầm cú pháp

DynamoDB expression có placeholders:

- `#alias` trỏ đến **tên attribute** trong `ExpressionAttributeNames`.
- `:placeholder` trỏ đến **giá trị AttributeValue** trong `ExpressionAttributeValues`.

Ví dụ:

```text
Expression:
  #status = :pending AND #v = :version

ExpressionAttributeNames:
  "#status" -> "status"
  "#v"      -> "version"

ExpressionAttributeValues:
  ":pending" -> {"S":"PENDING"}
  ":version" -> {"N":"7"}
```

### 5.1. Tại sao nên dùng `#name`?

- Một số tên trùng **reserved words** trong expression grammar.
- Tên chứa ký tự đặc biệt, dấu chấm hoặc gạch nối cần escape.
- Đường dẫn nested attribute có cú pháp riêng; alias giúp tránh nhập nhằng.
- Có thể giữ một quy ước thống nhất cho code generation/query review.

Ví dụ trường `status` có thể bị xem là từ khóa trong một số ngữ cảnh; dùng `#status` cho chắc chắn và giúp refactor.

### 5.2. Giá trị không được nối thẳng từ input

Không nên tạo expression bằng:

```java
String condition =
    "sku = '" + request.sku() + "' AND status = 'PENDING'";
```

DynamoDB expression không giống SQL string literal, nhưng nối input vào expression vẫn gây lỗi cú pháp, ambiguity và mất khả năng kiểm soát. Sử dụng key map và `ExpressionAttributeValues` đã typed.

### 5.3. Tên attribute động phải whitelist

Placeholder tên là cách truyền tên vào expression, **không tự bảo đảm field được phép sửa**. Nếu HTTP body chứa `"field":"version"`, không nên để khách hàng tự update version chỉ vì có thể alias thành `#field`.

Xây **allowlist các field mutable**, kiểm tra quyền/tenant và validation trước khi tạo update expression.

## 6. AWS SDK for Java 2.x: tạo DynamoDbClient

Ví dụ dùng SDK v2 package `software.amazon.awssdk.services.dynamodb`:

```java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public final class DynamoClients {
    public static DynamoDbClient create() {
        return DynamoDbClient.builder()
            .region(Region.AP_SOUTHEAST_1)
            .build();
    }
}
```

Đoạn code dùng region làm ví dụ; production cấu hình region theo môi trường. SDK dùng **default credentials provider chain** khi không cung cấp credentials cụ thể; nên ưu tiên IAM role/workload identity hoặc credential source bảo mật, không hardcode access key.

Quản lý `DynamoDbClient` theo lifecycle application, dùng chung các request khi phù hợp, đóng khi shutdown:

```java
try (DynamoDbClient client = DynamoClients.create()) {
    // Thực thi những ví dụ PutItem/UpdateItem.
}
```

Nếu ứng dụng dùng Spring Boot, thường đăng ký client làm bean, không khởi tạo lại trong mỗi HTTP request.

### 6.1. Tạo AttributeValue

```java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

AttributeValue sku = AttributeValue.builder()
    .s("SKU-101")
    .build();

AttributeValue quantity = AttributeValue.builder()
    .n("12")
    .build();

AttributeValue active = AttributeValue.builder()
    .bool(true)
    .build();
```

DynamoDB biểu diễn Number trong SDK bằng **chuỗi thập phân**, không phải Java `double` tự động. Với tiền/decimal cần precision, dùng `BigDecimal` và quy định currency/scale hoặc lưu integer minor unit.

## 7. Tạo item có điều kiện bằng `PutItem`

Khi thực sự muốn create-only, dùng `ConditionExpression`.

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;

public final class InventoryCreate {
    private static AttributeValue s(String x) {
        return AttributeValue.builder().s(x).build();
    }

    private static AttributeValue n(long x) {
        return AttributeValue.builder()
            .n(Long.toString(x))
            .build();
    }

    public static boolean createIfMissing(
        DynamoDbClient db,
        String sku,
        long initialQuantity
    ) {
        if (sku == null || sku.isBlank() || initialQuantity < 0) {
            throw new IllegalArgumentException("Invalid inventory input");
        }

        PutItemRequest request = PutItemRequest.builder()
            .tableName("Inventory")
            .item(Map.of(
                "sku", s(sku),
                "quantity", n(initialQuantity),
                "version", n(1),
                "status", s("ACTIVE")
            ))
            .conditionExpression(
                "attribute_not_exists(#pk)"
            )
            .expressionAttributeNames(
                Map.of("#pk", "sku")
            )
            .build();

        try {
            db.putItem(request);
            return true;
        } catch (ConditionalCheckFailedException e) {
            return false; // Item tại key này đã có.
        }
    }
}
```

### 7.1. Tại sao không `GetItem` rồi `PutItem`?

```java
// Anti-pattern:
if (!exists(sku)) {
    db.putItem(unconditionalCreate);
}
```

Hai request có thể cùng đọc chưa tồn tại và cùng put. Nếu cùng primary key, request sau có thể thay thế nội dung request trước mà không trả duplicate-key error.

`attribute_not_exists(#pk)` được kiểm tra tại write path với mutation, loại bỏ race này cho một key.

### 7.2. Trả false có nghĩa gì?

Ví dụ bắt **đúng** `ConditionalCheckFailedException` rồi trả false là hợp lý cho create-only. Nhưng nếu `db.putItem` gặp network timeout/5xx không có kết quả quyết định, **không trả false như thể key chắc chắn đã tồn tại**. Phải phân loại kết quả chưa rõ và đối soát.

### 7.3. Đã tạo item không chứng minh cùng business intent

Nếu retry create-only sau khi attempt đầu commit nhưng response mất, retry nhận condition failed. Nó có thể do chính attempt đầu hoặc một client khác cùng key. Nếu phải bảo đảm một ý định xử lý đúng một lần, lưu `operationId`/payload fingerprint phù hợp, không suy từ item tồn tại rằng cùng intent đã thành công.

## 8. `UpdateExpression`: bốn nhóm hành động

`UpdateItem` dùng `UpdateExpression` để sửa một phần attributes của item:

| Clause | Hành vi | Ví dụ |
| --- | --- | --- |
| **SET** | Gán/tính giá trị thuộc tính | `SET #price = :price` |
| **REMOVE** | Loại attribute hoặc phần tử list phù hợp | `REMOVE #legacy` |
| **ADD** | Cộng số hoặc thêm phần tử vào set | `ADD #views :one` |
| **DELETE** | Loại các phần tử khỏi một **set** | `DELETE #tags :removeTags` |

Một expression có thể chứa nhiều loại clause, mỗi action type chỉ xuất hiện tối đa một lần trong expression; trong một clause có thể có nhiều action phân cách bằng dấu phẩy. Không thao tác chồng chéo các document paths gây conflict.

Ví dụ:

```text
SET #status = :active, #updatedAt = :now
REMOVE #legacyFlag
ADD #views :one
DELETE #tags :oldTags
```

Đây là bốn loại mutation khác nhau. **DELETE trong UpdateExpression không xóa item**; nó xóa phần tử khỏi một set. Muốn xóa item dùng `DeleteItem`; muốn xóa attribute dùng `REMOVE`.

### 8.1. UpdateItem có thể upsert

```text
Key = sku=SKU-404
UpdateExpression = SET #name = :name
Không có ConditionExpression
```

Nếu item chưa tồn tại, DynamoDB có thể tạo một item mới với key và attribute được set. Điều này gây **partial item** nếu domain yêu cầu quantity/version nhưng request chỉ cập nhật name.

Khi use case yêu cầu chỉ sửa record tồn tại, thêm `attribute_exists(#pk)`.

### 8.2. UpdateItem không phải entity save toàn phần

Khác `PutItem` thay thế item, `UpdateItem` chỉ tác động paths liệt kê trong expression. Đây là cơ chế phù hợp cho PATCH ở ứng dụng Java để tránh ghi đè các thuộc tính không liên quan.

Tuy vậy, partial update **không tự chống mất cập nhật trên cùng một field**, nên cần điều kiện version/expected state khi có concurrency.

## 9. `SET`: gán, tính số và khởi tạo có điều kiện

Các ví dụ hợp lệ thường gặp:

```text
SET #name = :name

SET #quantity = #quantity - :qty

SET #viewCount = if_not_exists(#viewCount, :zero) + :one

SET #profile.#city = :city

SET #tags = list_append(if_not_exists(#tags, :emptyList), :newTags)
```

### 9.1. `if_not_exists` chỉ là function tính giá trị trong update

`if_not_exists(path, value)` dùng giá trị hiện có nếu attribute path tồn tại, ngược lại dùng fallback. Nó **không phải ConditionExpression** và không từ chối write.

```text
SET #count = if_not_exists(#count, :zero) + :one
```

Nếu count chưa có, coi count ban đầu là 0 rồi tăng lên 1. Nếu count đã có, tăng từ giá trị hiện tại.

Cần kiểm tra type: nếu `count` đang là String, arithmetic không trở thành hợp lệ chỉ vì có fallback.

### 9.2. Phép số trên cùng item là nguyên tử

```text
SET #quantity = #quantity - :qty
```

Đây là **một mutation trên server** thay vì Java `GetItem` rồi ghi lượng mới. Với điều kiện `#quantity >= :qty`, nó có thể tránh âm stock do hai requests cạnh tranh.

### 9.3. `list_append` khác thêm vào set

`list_append(list1, list2)` nối **List** theo thứ tự. Nếu phần tử trùng, list có thể chứa trùng. Một DynamoDB String Set không cho các phần tử trùng theo semantics set, và thêm vào set dùng `ADD` với giá trị set.

Nếu một danh sách cứ tăng vô hạn, nên cân nhắc item size limit và query model khác; append list không phải message queue bền vững có thể stream vô hạn.

### 9.4. Nested map update

```text
SET #profile.#city = :city
```

Các path phải có cấu trúc map cha phù hợp; không mặc định DynamoDB sẽ tự tạo mọi cấp map trung gian chưa tồn tại. Với parent map chưa có, cần tạo map cha trước hoặc thiết kế update expression phù hợp, tránh lỗi validation.

## 10. `ADD`: bộ đếm và DynamoDB Set

`ADD` hỗ trợ cộng giá trị Number hoặc thêm phần tử vào set theo ngữ nghĩa được hỗ trợ. Ví dụ:

```text
ADD #viewCount :one
```

Với count chưa tồn tại, phép ADD Number coi giá trị ban đầu là 0. Nếu item chưa có, lệnh có thể **tạo item** trừ khi có condition ngăn upsert.

Thêm một tag vào string set:

```text
ADD #labels :newLabels
```

Với `:newLabels` là DynamoDB String Set:

```java
AttributeValue labels = AttributeValue.builder()
    .ss("hot", "featured")
    .build();
```

Không dùng `ADD` để thêm phần tử một cách trực tiếp vào DynamoDB List; List có update/index/list_append khác.

### 10.1. Hạn chế của ADD

`ADD` áp dụng cho kiểu Number và set theo các ràng buộc DynamoDB, và chỉ hỗ trợ **top-level attribute**. Không dùng `ADD #profile.#visits :one` cho nested map path; muốn thao tác số nested path có thể dùng `SET` và arithmetic với path hợp lệ.

Không dùng `ADD` với item vượt giới hạn kích thước hoặc set rỗng; DynamoDB không cho lưu empty set.

### 10.2. Atomic counter không giải quyết retry sau timeout

`ADD #views :one` tránh lost update do hai client cùng tăng, nhưng nếu command được áp dụng rồi ACK mất và Java gửi lại, số đếm có thể tăng **hai lần cho cùng một intent**.

Atomicity của command và idempotency của **business operation** là hai vấn đề riêng.

## 11. `REMOVE`, `DELETE` và kiểu `NULL`

### 11.1. Xóa thuộc tính bằng REMOVE

```text
REMOVE #legacyFlag
```

Sau mutation, attribute đó không còn trong item. Điều kiện `attribute_not_exists(#legacyFlag)` có thể được dùng để kiểm tra trạng thái vắng mặt trong một write khác.

### 11.2. Loại phần tử của set bằng DELETE

```text
DELETE #labels :oldLabels
```

`:oldLabels` phải có kiểu set tương thích (ví dụ String Set). Nó không phải `DeleteItem`, và không dùng để xóa một attribute String, Map hay List.

### 11.3. Loại phần tử List theo chỉ số có thể làm dịch index

```text
REMOVE #items[2]
```

Khi xóa phần tử List tại index, các phần tử còn lại có thể dịch vị trí. Nếu client A/B dùng index đã đọc từ trước để xóa phần tử, có nguy cơ xóa **sai logical entry** sau khi list được sửa đồng thời. Để quản lý tập thực thể có ID, một item cho mỗi entry hoặc map keyed-by-ID thường dễ an toàn hơn list index tùy ý.

### 11.4. NULL khác attribute absent

DynamoDB hỗ trợ AttributeValue mang kiểu `NULL`:

```java
AttributeValue explicitNull = AttributeValue.builder()
    .nul(true)
    .build();
```

Trong DynamoDB, lưu `NULL` **không đồng nghĩa** xóa attribute. Phải phân biệt:

| Ý định | Biểu diễn |
| --- | --- |
| Field không được gửi trong PATCH | Không phát update cho field |
| Field được xóa | `REMOVE #field` |
| Field tồn tại với kiểu NULL | `SET #field = :typedNull` |
| Item bị xóa | `DeleteItem` |

Sự khác nhau này quan trọng khi chuyển đổi từ MongoDB (BSON Null, `$unset`), Cassandra (null mutation thường tạo tombstone) và Redis (key expiry/delete).

## 12. Kết hợp condition và update để trừ tồn kho an toàn

Đây là use case trung tâm:

> Trừ `requested` đơn vị SKU-101 chỉ khi item tồn tại, trạng thái ACTIVE, tồn kho đủ và version đúng; tăng version cùng lúc để bảo vệ concurrent updates.

CQL-style pseudo expression:

```text
Key:
  sku = SKU-101

ConditionExpression:
  attribute_exists(#pk)
  AND #status = :active
  AND #quantity >= :qty
  AND #version = :expected

UpdateExpression:
  SET #quantity = #quantity - :qty,
      #version = #version + :one,
      #updatedAt = :now
```

Kiểm tra điều kiện và thay đổi các attributes ở **cùng một item** là nguyên tử. Hai requests cùng expectedVersion=7 không thể đồng thời cùng áp dụng thành công nếu chúng cạnh tranh trên chính item và một write đã tăng version.

Tuy nhiên:

- Nếu initial quantity=10 và hai request đều đặt `expectedVersion=7`, chỉ một có thể thành công. Đây là optimistic concurrency chứ không phải giới hạn tự nhiên về số người mua.
- Nếu hệ cho phép trừ nhiều request song song mà không cần version read trước, có thể chỉ cần condition `quantity >= :qty` và decrement atomic, cộng với idempotency theo order ID.
- Điều kiện không kiểm tra một **Order item khác** trừ khi dùng transaction. Stock update và tạo order riêng có thể lệch nếu thiếu workflow.

### 12.1. SDK v2: UpdateItem request đầy đủ

```java
import java.time.Instant;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemResponse;

public final class StockUpdates {
    static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    static AttributeValue n(long value) {
        return AttributeValue.builder()
            .n(Long.toString(value)).build();
    }

    public static UpdateItemResponse reserve(
        DynamoDbClient db,
        String sku,
        long quantity,
        long expectedVersion
    ) {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || expectedVersion < 0) {
            throw new IllegalArgumentException("Invalid request");
        }

        UpdateItemRequest request = UpdateItemRequest.builder()
            .tableName("Inventory")
            .key(Map.of("sku", s(sku)))
            .conditionExpression(
                "attribute_exists(#pk) " +
                "AND #status = :active " +
                "AND #quantity >= :qty " +
                "AND #version = :expected"
            )
            .updateExpression(
                "SET #quantity = #quantity - :qty, " +
                "#version = #version + :one, " +
                "#updatedAt = :now"
            )
            .expressionAttributeNames(Map.of(
                "#pk", "sku",
                "#status", "status",
                "#quantity", "quantity",
                "#version", "version",
                "#updatedAt", "updatedAt"
            ))
            .expressionAttributeValues(Map.of(
                ":active", s("ACTIVE"),
                ":qty", n(quantity),
                ":expected", n(expectedVersion),
                ":one", n(1),
                ":now", s(Instant.now().toString())
            ))
            .returnValues(ReturnValue.ALL_NEW)
            .build();

        return db.updateItem(request);
    }
}
```

Ở đây timestamp do client gửi chỉ làm metadata `updatedAt`; không dùng timestamp hệ thống của Java để thay optimistic version/condition. Nếu nhiều clients cần deadline/sequence nghiệp vụ, phải quy định thời gian và version có thẩm quyền.

### 12.2. Lấy giá trị đã ghi từ response

```java
UpdateItemResponse response = StockUpdates.reserve(
    db, "SKU-101", 2, 7
);

long quantityAfter = Long.parseLong(
    response.attributes().get("quantity").n()
);

long versionAfter = Long.parseLong(
    response.attributes().get("version").n()
);
```

`ReturnValue.ALL_NEW` yêu cầu trả toàn item sau update. Khi cần giảm dữ liệu trả về, dùng `UPDATED_NEW` để lấy những attributes đã sửa, hoặc `NONE` nếu không cần readback; không mặc định response luôn có attributes khi chưa cấu hình returnValues.

Đừng đọc lại bằng một `GetItem` eventually consistent rồi coi kết quả đó là bằng chứng mạnh hơn response mutation.

## 13. Hiểu đúng `ConditionalCheckFailedException`

Khi condition không thỏa, DynamoDB không áp dụng mutation và thường báo lỗi điều kiện:

```java
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;

try {
    db.updateItem(request);
} catch (ConditionalCheckFailedException failed) {
    // Điều kiện của mutation không thỏa.
    // Không phải lỗi mất kết nối hay timeout.
}
```

Về mặt nghiệp vụ, một expression:

```text
attribute_exists(#pk)
AND #status = :active
AND #quantity >= :qty
AND #version = :expected
```

có thể thất bại vì **nhiều nguyên nhân**:

- Item chưa tồn tại.
- Status không phải ACTIVE.
- Quantity không đủ.
- Version đã được request khác thay đổi.
- Schema của item không phù hợp với giả định.
- Attribute bị xóa hoặc có type ngoài miền mong đợi.

`ConditionalCheckFailedException` chỉ chứng minh **toàn điều kiện không thỏa**, không tự cho biết mệnh đề nào thất bại.

### 13.1. Không đoán nguyên nhân dựa trên thứ tự AND

```text
attribute_exists(#pk) AND #quantity >= :qty
```

DynamoDB không hứa sẽ đánh giá theo cách tạo ra một “mã lỗi mệnh đề đầu tiên” cho Java. Đừng map thất bại thành `NOT_FOUND` chỉ vì `attribute_exists` đứng đầu, hoặc `OUT_OF_STOCK` vì phép quantity đứng trước.

Cần chọn:

1. Trả **409 Conflict** chung nếu domain cho phép.
2. Đọc bổ sung để trả thông tin UX, nhưng ghi rõ kết quả đọc có thể thay đổi ngay sau đó.
3. Tách các business outcomes bằng cách tổ chức data model/protocol cho phù hợp.
4. Dùng thông tin item cũ khi API hỗ trợ và đáp ứng chính sách bảo mật.

### 13.2. Đọc lại sau condition failed có race

Một flow:

```text
T1: UpdateItem thất bại vì version mismatch
T2: Writer khác xóa item
T3: Java GetItem thấy không tồn tại
```

Lúc T1 điều kiện có thể thất bại do version, nhưng lúc T3 lại thấy item thiếu. GetItem bổ sung giúp quan sát **trạng thái hiện tại theo read consistency**, không chứng minh chính xác nguyên nhân ở thời điểm condition fail.

### 13.3. Condition failure khác timeout sau gửi

Nếu nhận `ConditionalCheckFailedException` từ thao tác đúng item, có bằng chứng condition không thỏa và mutation đó không được áp dụng. Nhưng nếu gặp network timeout ở client, không chắc server chưa thực hiện. Hai loại lỗi phải được map thành trạng thái khác nhau.

## 14. Trả lại item cũ khi condition thất bại

DynamoDB hỗ trợ tham số `ReturnValuesOnConditionCheckFailure` cho các API phù hợp, giúp yêu cầu trả item cũ khi điều kiện không thỏa:

```java
import software.amazon.awssdk.services.dynamodb.model
    .ReturnValuesOnConditionCheckFailure;

UpdateItemRequest request = UpdateItemRequest.builder()
    .tableName("Inventory")
    .key(Map.of(
        "sku", AttributeValue.builder().s("SKU-101").build()
    ))
    .updateExpression("SET #name = :newName")
    .conditionExpression("#version = :expected")
    .expressionAttributeNames(Map.of(
        "#name", "name",
        "#version", "version"
    ))
    .expressionAttributeValues(Map.of(
        ":newName", AttributeValue.builder().s("Áo navy").build(),
        ":expected", AttributeValue.builder().n("7").build()
    ))
    .returnValuesOnConditionCheckFailure(
        ReturnValuesOnConditionCheckFailure.ALL_OLD
    )
    .build();
```

Khi điều kiện thất bại, response exception có thể chứa item ở thời điểm kiểm tra theo capability/API cụ thể. Điều này giảm nhu cầu gọi thêm một GetItem chỉ để biết dữ liệu cũ trong tình huống conflict.

### 14.1. Không phải lúc nào cũng được trả item

- Phải thực sự bật option đúng request.
- Dữ liệu trả về phụ thuộc tình trạng item và hỗ trợ API/SDK.
- Quyền/IAM và chính sách kiểm soát quyền đọc dữ liệu phải phù hợp.
- Một item chứa PII, credential metadata hoặc thuộc tính nhạy cảm không nên được trả toàn bộ ra HTTP response.
- Không dùng dữ liệu trong exception làm bằng chứng một command trước đó **cùng operation ID** đã commit.

### 14.2. `ALL_OLD` của failure khác `ALL_NEW` của success

| Tham số | Thời điểm dùng | Mục đích |
| --- | --- | --- |
| `ReturnValues.ALL_NEW` | Update thành công | Lấy trạng thái item sau mutation |
| `ReturnValues.UPDATED_NEW` | Update thành công | Lấy các attributes đã được thay đổi |
| `ReturnValues.ALL_OLD` | Các API phù hợp, khi thành công | Trả item trước mutation tùy thao tác |
| `ReturnValuesOnConditionCheckFailure.ALL_OLD` | Điều kiện thất bại | Lấy item cũ khi API hỗ trợ |

Không gán `ReturnValues.ALL_NEW` vào tình huống failed condition rồi mong có dữ liệu “sau write”, vì write không được áp dụng.

## 15. Version CAS: ngăn lost update trên một item

Một trạng thái đơn hàng:

```json
{
  "PK": "ORDER#701",
  "SK": "META",
  "status": "PENDING",
  "version": 7,
  "totalMinor": 199500,
  "currency": "VND"
}
```

Hai request đều đọc version=7. Request A muốn `PAID`, request B muốn `CANCELLED`. Nếu chỉ:

```text
SET #status = :status
```

thì write đến sau có thể ghi đè status của write trước.

Một CAS:

```text
ConditionExpression:
  attribute_exists(#pk)
  AND #version = :expected
  AND #status = :pending

UpdateExpression:
  SET #status = :paid,
      #version = #version + :one
```

Chỉ một request có thể thắng version 7. Request còn lại phải nhận conflict hoặc đọc lại và quyết định nghiệp vụ mới.

### 15.1. Đừng để client tự chọn version mới tùy tiện

Version nên do application source controlled, tăng có điều kiện:

```text
expectedVersion = 7
newVersion = 8
```

Không cho HTTP request trực tiếp `SET version=999999`; nếu user có thể nhảy version, optimistic locking sẽ mất ý nghĩa.

Có thể dùng biểu thức:

```text
SET #version = #version + :one
```

sau condition `#version = :expected`, thay vì client ghi thẳng số next. Cần định nghĩa giới hạn miền Number và cách migration khi item cũ chưa có version.

### 15.2. ABA khi xóa rồi tạo lại cùng key

```text
ORDER#701 status=PENDING, version=7
-> status=PAID, version=8
-> DELETE ORDER#701
-> CREATE ORDER#701 status=PENDING, version=7
```

Một stale client với expectedVersion=7 có thể bị nhầm hai vòng đời là một nếu không có generation/creation identity hoặc quy tắc cấm tái sử dụng key.

Nếu business ID được tái tạo, thêm `generationId` bất biến cho vòng đời và điều kiện kiểm tra cả generation+version, hoặc dùng tombstone/ledger bảo vệ quyết định tái tạo.

### 15.3. Version CAS và idempotency giải quyết hai câu hỏi

- Version: “Có ai sửa item kể từ khi tôi đọc không?”
- Operation ID: “Ý định **cụ thể này** đã được áp dụng chưa?”

Sau timeout, retry CAS version 7 có thể trả condition failed vì **chính attempt đầu** đã nâng version lên 8. Không trả conflict chắc chắn khi chưa xác định được operation nào đã thắng.

## 16. Chuyển trạng thái có điều kiện (state machine)

Một đơn hàng có thể có transition hợp lệ:

```mermaid
flowchart LR
    P["PENDING"] -->|Confirm| C["CONFIRMED"]
    P -->|Cancel| X["CANCELLED"]
    C -->|Ship| S["SHIPPED"]
    S -->|Deliver| D["DELIVERED"]
```

Không nên cho client sửa status tùy ý:

```text
SET #status = :delivered
```

Nếu đây là lệnh `deliver`, condition cần diễn đạt **precondition hợp lệ**:

```text
ConditionExpression:
  attribute_exists(#pk)
  AND #status = :shipped
  AND #version = :expected

UpdateExpression:
  SET #status = :delivered,
      #version = #version + :one,
      #deliveredAt = :now
```

Nếu người dùng đã cancel, transition không được áp dụng. Nếu một worker khác đã deliver, lệnh retry cần xác định có phải cùng operation ID hay không.

### 16.1. Vì sao condition nên gắn với domain?

Một business command khác nhau cần precondition khác nhau. `attribute_exists` chỉ ngăn tự tạo item, **không ngăn trạng thái SHIPPED quay lại PENDING**.

- Confirm: PENDING → CONFIRMED.
- Cancel: PENDING → CANCELLED, hoặc policy khác nếu đã CONFIRMED.
- Ship: CONFIRMED → SHIPPED.
- Deliver: SHIPPED → DELIVERED.

Đặt precondition tại **write request** để tránh race giữa các command.

### 16.2. Thay đổi nhiều field của cùng item là nguyên tử

Một `UpdateItem` có thể:

```text
SET #status = :shipped,
    #shippedAt = :now,
    #version = #version + :one
REMOVE #temporaryHold
```

Nếu condition đúng, các mutation này thuộc cùng item write. Không cần ba requests riêng tạo trạng thái trung gian (status đã SHIPPED nhưng shippedAt chưa ghi).

Đây là ưu thế quan trọng của update expression khi aggregate được lưu **trong một item**.

## 17. Thiết kế idempotency cho write có thể retry

Có hai điều thường bị lẫn:

- **Atomicity:** một lần ghi kiểm tra và thay đổi item không bị các write cạnh tranh xen giữa.
- **Idempotency:** gửi lại cùng ý định không tạo thêm effect, kể cả sau timeout hoặc failover.

Ví dụ:

```text
Request op-701: reserve 2 units
DynamoDB UpdateItem thành công
HTTP/TCP response bị mất
Gateway retry cùng request
```

Nếu câu update chỉ có:

```text
SET #quantity = #quantity - :two
Condition: #quantity >= :two
```

thì retry có thể trừ tiếp 2 đơn vị nếu quantity vẫn đủ.

### 17.1. Một marker `lastOperationId` có giới hạn

Bạn có thể đặt cùng item:

```text
Condition:
  attribute_not_exists(#lastOp)
  OR #lastOp <> :operationId

Update:
  SET #quantity = #quantity - :two,
      #lastOp = :operationId
```

Cách này chỉ kiểm tra **operation gần nhất**, không đủ nếu nhiều operation khác xen vào:

```text
op-701 applied
op-702 applied, ghi đè lastOp
op-701 retry
-> lastOp giờ là op-702, phép kiểm tra có thể cho op-701 chạy lại
```

Chỉ dùng marker cuối nếu domain thật sự bảo đảm không có intent xen kẽ trong cửa sổ retry, và đã chứng minh điều đó. Phần lớn API cần cơ chế mạnh hơn.

### 17.2. Ledger theo operation ID

Một pattern:

```text
Inventory:
  sku          = SKU-101
  quantity     = 10
  version      = 8

OperationLog:
  operationId  = op-701
  requestHash  = sha256(canonical request)
  outcome      = APPLIED
  sku          = SKU-101
  quantity     = 2
  stockVersion = 8
  createdAt    = ...
```

Khi retry:

1. Dùng **cùng operationId**.
2. Nếu ledger đã có, kiểm tra request hash, trả kết quả trước đó thay vì apply lại.
3. Nếu chưa có, thực hiện reserve+ghi ledger **nguyên tử** bằng transaction phù hợp.
4. Khi timeout, tra ledger theo mức nhất quán phù hợp và có phương án `UNKNOWN` nếu vẫn chưa xác minh.
5. Quy định retention của ledger lớn hơn cửa sổ retry/reconciliation.

Điểm then chốt: Nếu reserve được thực hiện **trước**, rồi ghi ledger sau bằng hai writes rời rạc, hệ có thể mất ACK ở giữa và không có bằng chứng. Cần transaction hoặc data model một item được chứng minh.

### 17.3. Không dùng request hash để thay operation ID

Hai ý định hợp lệ có thể có payload giống hệt (đặt mua hai lần 1 chiếc SKU-101). Chỉ dùng hash payload làm key idempotency sẽ gộp sai hai yêu cầu. Operation ID cần đại diện cho **một intent duy nhất**, còn payload hash dùng để phát hiện cùng ID nhưng nội dung khác.

## 18. `TransactWriteItems`: khi điều kiện và cập nhật nằm trên nhiều item

DynamoDB hỗ trợ các transactional write actions trong `TransactWriteItems`, gồm `Put`, `Update`, `Delete`, `ConditionCheck`. Một transaction có thể kết hợp nhiều item/bảng trong **cùng account và Region** theo giới hạn API.

Ví dụ cần đồng thời:

- Trừ tồn kho item `Inventory/SKU-101` nếu đủ.
- Tạo item `OperationLog/op-701` nếu chưa có.

```mermaid
flowchart TD
    REQ["Reserve op-701"] --> TX["TransactWriteItems"]
    TX --> C1["Update Inventory, condition quantity>=2"]
    TX --> C2["Put OperationLog, condition missing"]
    C1 --> DEC{"Mọi condition hợp lệ?"}
    C2 --> DEC
    DEC -->|Có| ALL["Commit cả hai changes"]
    DEC -->|Không| NONE["Transaction bị hủy, không commit từng phần"]
```

### 18.1. Ví dụ AWS SDK Java 2.x

```java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.Put;
import software.amazon.awssdk.services.dynamodb.model.Update;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItem;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItemsRequest;

static AttributeValue s(String value) {
    return AttributeValue.builder().s(value).build();
}

static AttributeValue n(long value) {
    return AttributeValue.builder().n(Long.toString(value)).build();
}

public static void reserveWithLedger(
    DynamoDbClient db,
    String operationId,
    String sku,
    long qty,
    String requestHash,
    String nowIsoUtc
) {
    if (qty <= 0) {
        throw new IllegalArgumentException("qty must be positive");
    }

    Update stock = Update.builder()
        .tableName("Inventory")
        .key(Map.of("sku", s(sku)))
        .conditionExpression(
            "attribute_exists(#pk) " +
            "AND #quantity >= :qty"
        )
        .updateExpression(
            "SET #quantity = #quantity - :qty, " +
            "#version = if_not_exists(#version, :zero) + :one"
        )
        .expressionAttributeNames(Map.of(
            "#pk", "sku",
            "#quantity", "quantity",
            "#version", "version"
        ))
        .expressionAttributeValues(Map.of(
            ":qty", n(qty),
            ":zero", n(0),
            ":one", n(1)
        ))
        .build();

    Put ledger = Put.builder()
        .tableName("OperationLog")
        .item(Map.of(
            "operationId", s(operationId),
            "sku", s(sku),
            "requestHash", s(requestHash),
            "quantity", n(qty),
            "outcome", s("APPLIED"),
            "createdAt", s(nowIsoUtc)
        ))
        .conditionExpression(
            "attribute_not_exists(#op)"
        )
        .expressionAttributeNames(Map.of(
            "#op", "operationId"
        ))
        .build();

    TransactWriteItemsRequest transaction =
        TransactWriteItemsRequest.builder()
            .transactItems(
                TransactWriteItem.builder()
                    .update(stock).build(),
                TransactWriteItem.builder()
                    .put(ledger).build()
            )
            .clientRequestToken(operationId)
            .build();

    db.transactWriteItems(transaction);
}
```

**Giả định:** hai bảng `Inventory` (key `sku`) và `OperationLog` (key `operationId`) đã được tạo, và operationId đáp ứng các ràng buộc của `ClientRequestToken`. `nowIsoUtc` cùng `requestHash` phải **ổn định qua retry** của một ý định; không sinh timestamp mới trong mỗi retry rồi gửi lại token cũ với payload khác.

Code minh họa thiết kế, không bao gồm exception mapping, validation toàn diện, quota/region config, retry/reconciliation và schema migration.

### 18.2. Nếu transaction đã thành công mà ACK mất?

Trong cửa sổ idempotency của `ClientRequestToken`, một lời gọi lại **cùng token và tham số giống hệt** có cơ chế deduplicate của TransactWriteItems. Nếu payload khác nhưng token trùng trong cửa sổ, API có thể báo `IdempotentParameterMismatch`.

Bên ngoài cửa sổ được hỗ trợ, token không tạo bảo đảm vĩnh viễn. Item `OperationLog` vẫn là bằng chứng cần đối soát, có retention hợp lý và guard `attribute_not_exists`.

### 18.3. Hai actions không được nhắm cùng một item trong một transaction

`TransactWriteItems` có giới hạn: không đặt hai actions độc lập (ví dụ `ConditionCheck` và `Update`) cho **cùng một item** trong cùng transaction. Nếu muốn condition và update trên item inventory, đặt `ConditionExpression` trực tiếp trong `Update` đó như ví dụ.

Các actions ở **những item khác nhau** có thể thuộc cùng transaction theo giới hạn.

### 18.4. Không nghĩ transaction là toàn thế giới

`TransactWriteItems` không bao Redis, MongoDB, Cassandra, Neo4j hoặc HTTP email provider. Nó cũng không biến việc replication của global tables giữa các Regions thành một giao dịch ACID xuyên toàn cầu. Phải đánh giá failure model ngoài phạm vi một Region/account.

## 19. Transaction limits, contention và cancellation

DynamoDB transactions có các giới hạn theo API, bao gồm số actions/item, tổng request/data size và giới hạn cross-account/cross-Region. Với các API hiện hành, `TransactWriteItems` hỗ trợ tối đa **100 actions** trong một transaction và tổng kích thước items không vượt **4 MB**; từng item DynamoDB cũng chịu giới hạn kích thước riêng (thường 400 KB). Luôn kiểm tra tài liệu phiên bản dịch vụ khi thiết kế sát quota.

### 19.1. Transaction không thay đổi mô hình partition tốt

Một transaction 100 actions đụng vào cùng hot SKU có thể bị contention, throttling hoặc transaction conflict. Việc phân chia actions vào nhiều bảng không tự tăng throughput nếu tất cả requests cùng tranh chấp **một item**.

### 19.2. `TransactionCanceledException` không phải tất cả đều là conflict phiên bản

Transaction có thể bị hủy do:

- Condition của một action thất bại.
- Transaction conflict với các thao tác khác.
- Capacity/throttling.
- Validation/type/schema/size constraints.
- Các lỗi dịch vụ hay tình trạng không đáp ứng điều kiện triển khai khác.

SDK có thể cung cấp **cancellation reasons** theo API/Region/language. Không đọc exception message tự do rồi luôn map thành “out of stock”; cần phân loại có bằng chứng, nhất là khi còn thao tác ledger.

### 19.3. Điều kiện thất bại không tạo partial commit

Transaction bảo đảm các thay đổi **được áp dụng cùng nhau hoặc không** theo contract. Tuy nhiên client timeout sau gửi vẫn có thể không rõ transaction đã commit hay chưa. Atomicity server-side và knowledge của client là hai vấn đề khác nhau.

### 19.4. Đừng dùng một transaction cho hàng nghìn event độc lập

Khi business không yêu cầu atomicity giữa các events, gom tất cả vào transaction sẽ tăng contention, chi phí và rủi ro fail cả nhóm. Dùng các writes được partition hợp lý và checkpoint/idempotency ở application thường phù hợp hơn.

## 20. `ConditionCheck` trong transaction dùng khi nào?

Nếu muốn kiểm tra một item **khác** với item bị ghi:

```text
Order#701 phải status=PENDING
Inventory#SKU-101 cần trừ số lượng 2
OperationLog#op-701 chưa tồn tại
```

Một transaction có thể có:

1. `ConditionCheck` trên Order#701.
2. `Update` trên Inventory#SKU-101, condition stock đủ.
3. `Put` OperationLog#op-701, condition chưa tồn tại.

Nhưng nếu cũng cần **đổi status của Order#701** trong transaction, không đặt `ConditionCheck` và `Update` riêng cho cùng item. Gộp order condition vào chính action `Update` của Order.

### 20.1. Condition trên một item không thay thế index uniqueness

Ví dụ email phải unique trên mọi User: không thể chỉ update User#U-701 với condition `attribute_not_exists(email)` và suy rằng chưa có user khác cùng email. Condition chỉ nhìn item được nhắm tới.

Thiết kế guard item:

```text
PK=EMAIL#normalized@example.com
ownerUserId=U-701
```

và conditional put guard trong transaction với tạo User item, nếu uniqueness toàn vùng/bảng là yêu cầu. Cần lifecycle cập nhật email, xóa user, normalization và retry/restore; không chỉ thêm guard lúc create.

### 20.2. Một transaction không tạo constraint query toàn bảng

DynamoDB transaction API không cho scan mọi user trong một transaction rồi atomic check rằng email duy nhất. Model uniqueness bằng **key cụ thể** hay một nguồn dữ liệu có constraint phù hợp.

## 21. Lựa chọn read consistency và cách phản hồi sau write

Một conditional write an toàn không phụ thuộc việc Java đã đọc phiên bản mới nhất, vì condition được kiểm tra tại thời điểm write.

Nhưng sau khi ghi, ứng dụng thường cần đọc lại:

```java
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;

var result = db.getItem(
    GetItemRequest.builder()
        .tableName("Inventory")
        .key(Map.of(
            "sku", AttributeValue.builder()
                .s("SKU-101").build()
        ))
        .consistentRead(true)
        .build()
);
```

`consistentRead(true)` hỗ trợ strongly consistent read với table và Local Secondary Index trong phạm vi dịch vụ hỗ trợ; **không hỗ trợ trên Global Secondary Index (GSI)**. GSI query có eventual consistency.

### 21.1. Strong read không thay condition

Ngay cả khi:

```text
GetItem consistentRead=true -> quantity=10
Java check quantity>=2
UpdateItem quantity=8 (unconditional)
```

vẫn có race vì một client khác có thể ghi giữa Get và Update. Dùng `ConditionExpression` trong chính UpdateItem.

### 21.2. `ReturnValues` sau update giảm round trip

Nếu cần trả trạng thái item sau update, `ReturnValue.ALL_NEW` lấy item trong phản hồi write; tránh một GetItem bổ sung không cần thiết. Khi dùng API returned values, DynamoDB cung cấp ngữ nghĩa dữ liệu phản hồi phù hợp với write đó; không có chuyện GSI eventual read trả trạng thái khác ngay sau rồi được dùng để phủ nhận write ACK.

### 21.3. Không làm business invariant phụ thuộc GSI cập nhật ngay

Giả sử bảng Order có GSI theo email. Sau PutItem tạo Order, truy vấn GSI theo email có thể chưa thấy order do async index propagation. Không dùng truy vấn GSI rỗng như precondition “email chưa có order” rồi ghi, vì race/index lag.

Khi cần conditional uniqueness, thiết kế guard item/key có điều kiện hoặc transaction, không thay bằng `Query` GSI trước Put.

## 22. `BatchWriteItem` không hỗ trợ conditional updates

DynamoDB `BatchWriteItem` cung cấp batch put/delete cơ bản cho nhiều items, nhưng **không** hỗ trợ `ConditionExpression` hoặc `UpdateExpression` theo cách `UpdateItem` làm. Batch Put có thể overwrite item cùng key; không dùng nó cho create-only conditional.

Bảng so sánh:

| API | Conditional write? | UpdateExpression? | Atomic nhiều items? |
| --- | --- | --- | --- |
| `PutItem` | Có | Không | Không, một item |
| `UpdateItem` | Có | Có | Không, một item |
| `DeleteItem` | Có | Không | Không, một item |
| `BatchWriteItem` | Không | Không | Không, có thể có unprocessed items |
| `TransactWriteItems` | Có theo từng action | Có cho Update | Có trong phạm vi transaction |

### 22.1. UnprocessedItems không phải thành công toàn batch

`BatchWriteItem` có thể trả `UnprocessedItems` khi không xử lý toàn bộ batch. Phải retry **những items chưa xử lý** với exponential backoff/jitter, theo budget; không gửi lại cả batch mù vì Put/Delete có thể đã được áp dụng cho phần khác.

### 22.2. Tại sao không dùng BatchWriteItem để update stock?

Use case trừ kho nếu đủ cần một phép kiểm tra nguyên tử và update số; BatchWriteItem không cung cấp cả hai. Dùng `UpdateItem` condition hoặc transaction với ledger.

### 22.3. Giới hạn batch khác transaction

BatchWriteItem có giới hạn số requests mỗi batch theo API (thường tối đa 25 Put/Delete requests) và payload size; transaction có tập action/guarantee/quota khác. Không thay các API chỉ để “nhiều item trong một HTTP request” mà bỏ mất điều kiện nghiệp vụ.

## 23. Timeout sau gửi: trạng thái UNKNOWN

Một flow:

```mermaid
sequenceDiagram
    participant J as Java client
    participant D as DynamoDB
    J->>D: UpdateItem reserve op-701
    D->>D: Điều kiện đúng; trừ tồn kho
    D--xJ: Response bị mất
    Note over J,D: Client nhận timeout
    J->>D: Retry mutation không có idempotency
    D->>D: Có thể trừ thêm lần nữa
```

Không thể suy từ `SdkClientException` hoặc service timeout rằng request **chưa** được xử lý. Cần phân biệt các outcome:

| Outcome | Bằng chứng | Hành động |
| --- | --- | --- |
| **APPLIED** | Ghi được ACK theo API | Trả kết quả, lưu operation ID khi cần |
| **NOT_APPLIED** | Condition failure có response | Không áp dụng mutation này |
| **REJECTED** | Validation/permission sai rõ | Sửa request/quyền, không retry mù |
| **UNKNOWN** | Request có thể đã gửi nhưng chưa có kết quả quyết định | Tra ledger/reconcile, không phát intent mới |
| **UNAVAILABLE** | Không thể đạt mức phục vụ yêu cầu | Fail-safe, bounded retry khi an toàn |

### 23.1. Java SDK có retry, application cũng có thể retry

AWS SDK v2 có retry strategy theo cấu hình, được dùng cho các nhóm lỗi retryable. Nếu service thêm Spring Retry, Resilience4j, API Gateway/Lambda retry và queue redelivery, một business intent có thể trải qua nhiều attempts.

Mỗi layer phải biết:

- Có **operationId cố định** không?
- Command có idempotent theo business không?
- Tổng deadline và retry budget bao nhiêu?
- Có backoff và jitter không?
- Có thể xác minh outcome từ một ledger nào?
- Nếu thất bại do condition, có nên retry không? Thông thường **không retry ngay như lỗi mạng**.

### 23.2. Write bình thường không có client token idempotency

`ClientRequestToken` là tính năng của transactional APIs phù hợp, **không phải tham số phổ quát cho mọi `UpdateItem`/`PutItem`**. Không tự tin rằng vì SDK có retry, một lệnh `ADD count :one` sẽ chỉ tăng đúng một lần trên mọi failure mode.

### 23.3. Retry CAS sau lost ACK có thể trả condition failed

Nếu lần đầu tăng version 7→8 nhưng ACK mất, lần hai với expectedVersion=7 trả ConditionalCheckFailed. Đây là một conflict ở attempt thứ hai, **không chứng minh attempt đầu đã thất bại**.

Nếu API cần biết “reservation op-701 đã thực hiện chưa”, giải pháp là operation ledger/generation hoặc một idempotency protocol đúng, không chỉ đọc `version=8` rồi đoán.

## 24. Data access layer: trả kết quả rõ cho domain

Một adapter Java có thể định nghĩa:

```java
public enum WriteOutcome {
    APPLIED,
    ALREADY_APPLIED,
    CONDITION_FAILED,
    VALIDATION_FAILED,
    UNKNOWN,
    UNAVAILABLE
}

public record ConditionalWriteResult(
    String operationId,
    WriteOutcome outcome,
    Long resultingVersion
) {}
```

Tách domain reason:

- `CONDITION_FAILED` của cơ sở dữ liệu có thể trở thành `OUT_OF_STOCK`, `STALE_VERSION`, `NOT_FOUND` hoặc `INVALID_TRANSITION` **chỉ khi có đủ bằng chứng**.
- `UNKNOWN` không tự map thành out-of-stock.
- `UNAVAILABLE` không tự map thành item không tồn tại.
- `ALREADY_APPLIED` cần đối chiếu operation ID và payload, không suy từ item đã có chung ID.

Một HTTP API có thể:

- Trả 201 cho conditional create thành công.
- Trả 409/412 cho conflict theo contract.
- Trả 400/422 cho validation rõ.
- Trả 503 khi storage tạm không phục vụ.
- Cung cấp endpoint tra operation status/idempotency result khi commit outcome chưa rõ.

Mapping là quyết định API domain; không có một HTTP status chuẩn duy nhất cho mọi conditional failure.

## 25. DynamoDB Enhanced Client: tiện mapping nhưng phải hiểu null và version

AWS SDK for Java 2.x còn có **DynamoDB Enhanced Client** ở package `software.amazon.awssdk.enhanced.dynamodb`. Nó hỗ trợ entity mapping, table schema, get/put/update theo Java Bean hoặc immutable mapping.

Ví dụ bean có version:

```java
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations
    .DynamoDbBean;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations
    .DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.extensions.annotations
    .DynamoDbVersionAttribute;

@DynamoDbBean
public class InventoryItem {
    private String sku;
    private Long quantity;
    private Long version;

    @DynamoDbPartitionKey
    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public Long getQuantity() {
        return quantity;
    }

    public void setQuantity(Long quantity) {
        this.quantity = quantity;
    }

    @DynamoDbVersionAttribute
    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }
}
```

`@DynamoDbVersionAttribute` phối hợp với **VersionedRecordExtension** của Enhanced Client để hỗ trợ optimistic locking qua những operations tương ứng. Cần bảo đảm extension được cấu hình và driver/client version thực tế hỗ trợ API dự kiến.

### 25.1. Không tạo bean thiếu field rồi update mà không kiểm tra null policy

Giả sử payload chỉ sửa `quantity`, mapper tạo bean:

```text
sku      = SKU-101
quantity = 10
version  = 7
status   = null (không đọc hoặc không gửi)
```

Một Enhanced Client `updateItem` có thể có chính sách xử lý null dẫn tới xóa attributes không mong muốn nếu code không chọn mode phù hợp. API có lựa chọn **ignore nulls** (ví dụ `IgnoreNullsMode` ở các phiên bản hiện đại), nhưng khác nhau giữa scalar và map updates.

Không suy rằng "null trong bean" luôn có nghĩa **giữ nguyên** field. Khi PATCH từ HTTP có yêu cầu absent/null/value khác nhau:

- Xác định field presence.
- Chọn request/update strategy rõ ràng.
- Test item sau update trên DynamoDB thật.
- Nếu cần `REMOVE` hoặc conditional arithmetic tường minh, low-level `UpdateItem` với expression có thể dễ kiểm soát hơn.

### 25.2. Optimistic locking qua annotation có giới hạn

Không kết luận mọi operation đều automatically CAS chỉ vì class có `version`:

- Annotation phải được Enhanced Client mapping/extension đang dùng nhận diện.
- Nếu app tự tạo custom extensions, cần kiểm tra có giữ default VersionedRecordExtension không.
- Điều kiện business khác như `quantity >= :requested` hoặc `status=PENDING` vẫn phải bổ sung.
- Global tables multi-region eventual conflict handling có giới hạn riêng; versioning trong một Region không tự bảo vệ mọi conflict xuyên Region.
- Thao tác low-level `DynamoDbClient.updateItem` không tự đọc annotation ở Java bean.

**Kiểm tra CQL/HTTP request thực tế** tương đương bài CassandraTemplate: abstraction giúp code gọn, không thay ngữ nghĩa storage.

### 25.3. Enhanced Client không loại bỏ nhu cầu ReturnValues và error mapping

Nếu call `table.updateItem(...)` thành công, cần hiểu object/response mà Enhanced Client trả về và các attributes được load. Với condition failure, SDK vẫn có lỗi điều kiện; với timeout, không tự biến thành null hoặc Optional.empty.

## 26. DynamoDB TTL: expiration không phải write precondition

DynamoDB có Time to Live (TTL) dựa trên một attribute dạng **Number chứa Unix epoch time tính bằng giây** (theo cách dịch vụ yêu cầu). TTL giúp dịch vụ loại item hết hạn bất đồng bộ.

Ví dụ item:

```json
{
  "PK": "IDEMPOTENCY#op-701",
  "status": "APPLIED",
  "expireAtEpochSeconds": 1796000000
}
```

Nếu bảng bật TTL và chọn `expireAtEpochSeconds` làm TTL attribute, item có thể được DynamoDB xóa sau khi hết hạn. Nhưng:

- Expiration không hứa **xóa đúng thời điểm giây đó**.
- Item hết hạn có thể còn xuất hiện trong `GetItem`/`Query` trong một khoảng thời gian trước khi DynamoDB dọn.
- Một conditional write vẫn có thể nhìn thấy item hết TTL **chưa bị xóa vật lý**.
- TTL không tự kiểm soát việc một operation ID cũ tái xuất hiện khi marker đã bị dọn.
- TTL không thay backup/data-retention/compliance policy.

### 26.1. Nếu cần chặn xử lý sau deadline, kiểm tra trong nghiệp vụ

Giả sử token hết hiệu lực lúc 12:00. Không chỉ phụ thuộc vào background TTL deletion để quyết định request còn hợp lệ lúc 12:01. Reader/app phải kiểm tra `expiresAt` theo clock/domain contract; và write quan trọng cần guard tương ứng trong condition.

Ví dụ một write token:

```text
ConditionExpression:
  attribute_exists(#pk)
  AND #expiresAt > :nowEpochSeconds
```

`:nowEpochSeconds` do ứng dụng cung cấp và phải xét clock skew cùng source-of-time. Điều kiện được đánh giá lúc write; nếu cần semantics mạnh hơn “deadline theo client clock”, phải thiết kế authoritative time policy phù hợp.

### 26.2. TTL của idempotency ledger là quyết định correctness

Nếu giữ ledger `op-701` 24 giờ nhưng gateway có thể retry sau 48 giờ, request cũ có thể trừ stock lần nữa khi record đã bị xóa. Hệ cần chính sách xử lý **idempotency key quá hạn** hoặc retention lớn hơn mọi retry/recovery window được phép.

### 26.3. TTL không giống Redis EXPIRE và Cassandra TTL

| Hệ | Cơ chế khái quát | Cẩn trọng |
| --- | --- | --- |
| DynamoDB | Background deletion theo epoch seconds attribute | Xóa không tức thời; vẫn có thể đọc item đã hết hạn |
| Redis | Key expiration theo TTL với active/lazy expiration | TTL có thể bị thay bởi SET, keyspace policy ảnh hưởng |
| Cassandra | TTL trên value/cell, tombstone và compaction | Hết hiệu lực khác xóa SSTable |
| MongoDB TTL index | Background TTL monitor/index policy | Xóa có độ trễ, không phải precondition |

Không chuyển một “TTL 60 giây” từ hệ này sang hệ khác rồi suy kết quả xóa/đọc đều giống nhau.

## 27. Global tables và điều kiện ghi xuyên Region

DynamoDB Global Tables giúp nhân bản dữ liệu nhiều AWS Regions, nhưng consistency và conflict semantics phụ thuộc **loại triển khai/cấu hình global tables**.

Trong các cấu hình **multi-Region eventual consistency (MREC)**:

- Replication giữa Regions là bất đồng bộ.
- Các cập nhật cùng item ở hai Regions có thể xung đột và được giải quyết theo policy dịch vụ như last-writer-wins.
- Một conditional update thành công ở Region A không tự bảo đảm một conditional update đồng thời ở Region B nhìn thấy cùng version ngay lập tức.
- Do đó, CAS theo version trên một Region **không tự là global CAS/unique commit** cho mọi Region.

Các chế độ global tables mới có khả năng consistency khác cần được đánh giá **theo tài liệu dịch vụ, topology và hạn chế phiên bản**. Không suy rằng mọi global table đều eventual hoặc mọi cấu hình đều serializable toàn cầu.

### 27.1. Ví dụ oversell đa Region

```text
Region A: quantity=1, version=7
Region B: quantity=1, version=7 (chưa sync)

Request A ở Region A: reserve 1, condition thành công
Request B ở Region B: reserve 1, condition thành công

Replication giải quyết xung đột sau đó,
nhưng đã có hai order nhận ACK.
```

Nếu hàng tồn kho **không được bán vượt** giữa các Regions, thiết kế multi-region phải có một **authoritative writer/coordination model** hoặc khả năng consistency toàn vùng phù hợp được kiểm chứng; không chỉ thêm global tables và tin conditional write bảo vệ xuyên vùng trong mọi mode.

### 27.2. Tách DR khỏi active-active correctness

Global tables có thể cải thiện DR/độ trễ và availability, nhưng active-active writes vào cùng business invariant là bài toán **concurrency phân tán**, cần giải quyết ở architecture, không chỉ ở Java expression.

### 27.3. Transaction scope và global replication

`TransactWriteItems` được thực hiện theo phạm vi API Region/account. Không giả định update nhiều items sẽ được replicate và trở nên visible atomically như một transaction nhiều item ở mọi Region ngay lập tức trong chế độ eventual global replication.

## 28. WCU, RCU, throttling và hot partitions

Conditional expressions tăng tính đúng đắn nhưng không miễn phí.

Những yếu tố ảnh hưởng chi phí/throughput:

- Kích thước item **trước/sau update** và đơn vị capacity được tính theo quy tắc DynamoDB.
- Provisioned/on-demand capacity mode và burst/throttling.
- Transactional writes có cost/coordination khác ordinary writes.
- Conditional failures vẫn có thể tiêu thụ tài nguyên đọc/đánh giá điều kiện; không mặc định miễn phí.
- GSI updates phát sinh write/capacity/index propagation tùy schema.
- Hot partition/item contention có thể tạo bottleneck dù bảng có tổng capacity lớn.
- Retry/conditional failure storm làm tăng request volume và latency.

### 28.1. Không dùng `UpdateItem` liên tục trên một hot item mà không đo

Ví dụ một item `CAMPAIGN#BLACKFRIDAY` có 50.000 clients tăng lượt xem mỗi giây bằng `ADD views :one`. Mỗi update là atomic cho item, nhưng có thể gây hot key/partition và throttling.

Nếu business chấp nhận eventual aggregation, shard counter theo nhiều keys và tổng hợp ở read model phù hợp. Nếu cần strong per-request uniqueness, shard counter làm bài toán khó hơn vì phải phối hợp operation IDs/deduplication.

### 28.2. Phân biệt `ThrottlingException` với conflict nghiệp vụ

Throttling là vấn đề capacity/tải, thường có thể retry với backoff khi **mutation idempotent hoặc có recovery protocol**. ConditionalCheckFailed là điều kiện dữ liệu không thỏa, không nên retry vô hạn chỉ vì có thể tăng capacity.

Các lỗi validation, permission, oversized item và schema không đúng thường không giải quyết bằng retry.

### 28.3. Không sao chép toàn item khi chỉ sửa một thuộc tính

`PutItem` ghi đè item cùng key và có thể làm mất fields mới mà một service khác vừa thêm. Dùng `UpdateItem` cho partial update và condition để tránh lost update.

Nhưng item size vẫn có tác động lên WCU trong DynamoDB; partial expression **không nghĩa network/storage charge luôn tỷ lệ với số bytes field được sửa**, cần đo chi phí thực trên model.

### 28.4. Giới hạn item size

Một item DynamoDB thường tối đa **400 KB**. Không dùng `list_append` để tích lũy vô hạn order events trong một item; khi vượt limit sẽ fail. Nếu dữ liệu có hàng triệu events, thiết kế item-per-event theo partition/sort key và query access pattern, hoặc lưu blob ra S3 với pointer/metadata phù hợp.

## 29. Bảo mật: điều kiện đúng vẫn có thể ghi vào tenant sai

Một request có:

```text
Key: sku = SKU-101
Condition: quantity >= 2
Update: quantity -= 2
```

có thể hoàn toàn đúng về concurrency nhưng **sai về quyền** nếu SKU-101 thuộc tenant khác hoặc user không có quyền reserve. Application phải tạo key từ context xác thực, không chỉ dựa vào body.

### 29.1. Thiết kế tenant-aware key

Nếu bảng multi-tenant, một key có thể là:

```text
PK = TENANT#t-101
SK = SKU#SKU-101
```

hoặc một compound key dạng `TENANT#t-101#SKU#SKU-101` tùy access patterns. Chọn model theo Query patterns, partition distribution và IAM policy; không tạo một hot partition cho toàn tenant rất lớn mà không dự trù.

### 29.2. IAM không tự hiểu điều kiện nghiệp vụ

IAM có thể giới hạn action/table/index/attributes/leading keys theo chính sách và điều kiện phù hợp. Tuy nhiên permission `dynamodb:UpdateItem` không tự hạn chế “chỉ cho trừ tối đa 1 stock” hay “chỉ ghi order của user đang đăng nhập”.

Cần:

- Kiểm tra identity/tenant/role ở application.
- Giới hạn permissions của service account theo nguyên tắc least privilege.
- Chặn mutation của field nhạy cảm như `version`, `ownerId` và `tenantId` từ PATCH tùy ý.
- Dùng SDK credential provider phù hợp (IAM role), không log secrets.
- Bật TLS mặc định của AWS SDK và kiểm soát endpoint override để tránh kết nối sai môi trường.
- Bảo vệ audit/operation ledger, khả năng xóa ledger, và đường backup/restore.

### 29.3. `ReturnValuesOnConditionCheckFailure.ALL_OLD` là đường đọc dữ liệu

Một endpoint có quyền thử conditional write và yêu cầu trả item cũ có thể nhận attributes mà business chưa cho phép trả. Không đưa nguyên `ConditionalCheckFailedException` với item/attributes nhạy cảm vào HTTP response. Kiểm tra IAM policies và DTO redaction.

### 29.4. Không coi input validation của SDK là business authorization

SDK giúp serialize đúng AttributeValue, không biết khách có quyền cập nhật `status=PAID` hay không. State machine, status transitions, owner binding và request fingerprint thuộc domain/application.

## 30. Logging và quan sát conditional writes

Đo các nhóm tín hiệu:

| Nhóm | Tín hiệu | Tại sao quan trọng |
| --- | --- | --- |
| Conditional failures | Tỷ lệ `ConditionalCheckFailedException` theo operation | Conflict race, validation hoặc state transition sai |
| Transaction cancellations | Lý do cancel nếu được cung cấp | Phân biệt contention/capacity/condition |
| Latency | P50/P95/P99 `PutItem`/`UpdateItem`/transaction | SLA và hot partition |
| Capacity | ConsumedCapacity/WCU/RCU, throttles | Chi phí, overload |
| Idempotency | Duplicate operation IDs, ledger hits | Retry behavior |
| Unknown outcomes | Timeout sau gửi, số requests chờ reconciliation | Không trả success/failed giả |
| Business integrity | Stock âm, duplicate reserve, version gaps | Phát hiện invariant violation |
| Index freshness | GSI propagation lag theo workload | Không dùng GSI stale cho precondition |
| Security | AccessDenied, cross-tenant attempts, suspicious updates | Ngăn ghi sai quyền |
| Global tables | Replication lag/conflicts theo Region | Multi-region correctness/DR |

### 30.1. Đòi ConsumedCapacity khi cần đo

Các API có lựa chọn `ReturnConsumedCapacity` như `TOTAL` hoặc `INDEXES` để trả thông tin tiêu thụ capacity trên request phù hợp.

```java
import software.amazon.awssdk.services.dynamodb.model
    .ReturnConsumedCapacity;

UpdateItemRequest request = UpdateItemRequest.builder()
    .tableName("Inventory")
    .key(Map.of("sku", AttributeValue.builder()
        .s("SKU-101").build()))
    .updateExpression("SET #name = :name")
    .expressionAttributeNames(Map.of("#name", "name"))
    .expressionAttributeValues(Map.of(
        ":name", AttributeValue.builder()
            .s("Áo navy").build()
    ))
    .returnConsumedCapacity(
        ReturnConsumedCapacity.TOTAL
    )
    .build();
```

Đây là request mẫu nhằm quan sát capacity, **không phải ví dụ update-existing an toàn**: không có condition nên có thể upsert. Với nghiệp vụ thật phải thêm điều kiện thích hợp.

### 30.2. Metrics không chứa operationId ở label

Operation IDs, SKU IDs và customer IDs có cardinality lớn và có thể chứa dữ liệu nhạy cảm. Dùng tổng hợp theo operation type, tenant tier, error category, table, Region. Chi tiết operationId đưa vào structured logs/traces được bảo vệ, không làm metric labels vô hạn.

### 30.3. Alert theo hậu quả nghiệp vụ

Một `ConditionalCheckFailedException` có thể **bình thường** với concurrent create-only hoặc stock hết. Nhưng spike trong `VERSION_CONFLICT` khi deploy code mới có thể báo bug.

Ngược lại, chỉ số API success cao không chứng minh correctness nếu adapter không có idempotency và số stock thực bị trừ hai lần cho một operation.

## 31. Chiến lược kiểm thử: race, semantics, timeout và transaction

Unit tests giúp kiểm tra builder/validation, nhưng không thay integration test trên DynamoDB đúng semantics.

| Test | Kết quả cần chứng minh |
| --- | --- |
| Put item chưa có với `attribute_not_exists` | Thành công |
| Put cùng key lần hai | Conditional failure, item cũ không bị thay |
| Update không condition vào key thiếu | Có thể tạo partial item |
| Update với `attribute_exists` vào key thiếu | Conditional failure, không tạo item |
| `SET` một field | Những field khác giữ nguyên |
| `REMOVE` attribute | Attribute biến mất |
| `SET field = NULL` | Field tồn tại với kiểu DynamoDB NULL |
| `ADD` Number | Cộng nguyên tử qua concurrent writes |
| `ADD` String Set | Không thêm duplicate members |
| `DELETE` Set | Chỉ loại members của set |
| `list_append` | List nối theo thứ tự và không vượt item limit |
| Nested update thiếu map cha | Xử lý lỗi theo contract |
| Stock đủ và version đúng | Trừ stock, tăng version trong một write |
| Stock không đủ | Condition fail, stock giữ nguyên |
| Version stale | Condition fail, không lost update |
| Hai writers cùng expectedVersion | Chỉ một CAS thành công |
| N requests reserve stock=10 | Tối đa 10 requests trừ 1 thành công |
| Conditional response false | Phân loại conflict có bằng chứng |
| Timeout sau commit | Trả UNKNOWN/tra ledger, không double effect |
| Transaction stock+operation ledger | Hai items commit cùng hoặc không |
| Retry TransactWriteItems cùng token/payload | Không double apply trong cửa sổ hỗ trợ |
| Retry token trùng nhưng payload khác | Mismatch theo contract |
| Retry sau thời hạn token | Ledger guard vẫn chống duplicate |
| Global tables active-active | Không giả định local CAS đảm bảo global invariant |
| TTL item hết hạn | Ứng dụng tự kiểm deadline, không chờ xóa tức thì |
| Query GSI sau write | Không giả định consistentRead trên GSI |
| IAM / cross-tenant | Không sửa được item của tenant khác |
| Throttling/5xx | Bounded retry, không nhân đôi business effect |
| SDK Enhanced update partial DTO | Null/ignoreNulls policy đúng |

### 31.1. Đồng thời trừ 1 từ stock=10

Test thiết kế:

```text
Initial item:
  sku = SKU-TEST
  quantity = 10

20 threads cùng gọi:
  UpdateExpression:
    SET #quantity = #quantity - :one
  ConditionExpression:
    attribute_exists(#pk) AND #quantity >= :one

Expected:
  exactly 10 APPLIED
  exactly 10 CONDITIONAL_FAILURE
  final quantity = 0
  no negative stock
```

Trong test này **không gắn cùng expectedVersion cho cả 20 threads**, vì mục đích là kiểm tra atomic decrement có condition lượng đủ, và 10 request phải được chấp nhận. Với CAS version test riêng, hai threads cùng expectedVersion sẽ có **một** winner.

Dùng concurrency barrier và integration DynamoDB. DynamoDB Local hữu ích kiểm tra expression cơ bản nhưng không mô phỏng đầy đủ production IAM, throttling, global tables, managed service và lỗi network thực tế.

### 31.2. Test timeout sau commit

Một fault-injection test quan trọng:

```text
1. Request op-701 được gửi
2. DynamoDB commit stock+ledger (transaction)
3. Response bị drop, client thấy timeout
4. Client retry cùng operationId/payload
5. Hệ không trừ stock lần thứ hai
6. Kết quả được lấy lại từ ledger
```

Không chỉ mock throw exception **trước khi gọi storage**, vì test đó chưa mô phỏng trạng thái commit rồi mất ACK. Dùng lớp proxy/test harness kiểm soát điểm drop response, trên môi trường thử nghiệm được phép.

### 31.3. Test conflict khác lỗi kết nối

```text
ConditionalCheckFailedException
  -> condition không thỏa

SdkClientException/network uncertainty
  -> có thể đã gửi hoặc chưa gửi

TransactionCanceledException
  -> phân loại cancellation reason, không suy đều là stock thiếu
```

Adapter phải trả outcome khác nhau, đặc biệt không map hết thành 404 hoặc 409.

### 31.4. Test bằng AWS thật có giới hạn chi phí

DynamoDB Local có thể hỗ trợ functional tests nhanh; đối với quota/throughput/IAM/global tables/failover cần sandbox tài khoản AWS được kiểm soát và dọn dữ liệu test. Không dùng production traffic hoặc tạo hàng triệu writes chỉ để benchmark khi không có ngân sách/test plan.

## 32. Các lỗi thiết kế thường gặp

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `GetItem` rồi `PutItem` create-only | Race, Put có thể overwrite | `attribute_not_exists` trong Put |
| `GetItem` rồi trừ và `PutItem` | Lost update, ghi đè field | `UpdateItem` atomic + condition |
| Update thiếu key không kiểm tra | Có thể upsert partial item | `attribute_exists(pk)` |
| Mọi conditional failure = out-of-stock | Có thể stale version/missing/status | Condition protocol và phân loại đủ bằng chứng |
| `ADD views 1` retry sau timeout | Double count | Operation ID/ledger |
| CAS version sau timeout bị fail | Không biết attempt trước commit chưa | Reconcile bằng operation ID |
| `lastOperationId` duy nhất | Request cũ retry sau operation khác | Ledger theo nhiều operation IDs |
| Dùng BatchWrite cho create-only | Không có condition | PutItem có condition / transaction |
| `DELETE` set tưởng xóa item | Sai action type | `REMOVE` hoặc `DeleteItem` |
| Gán NULL tưởng xóa attribute | NULL vẫn là value type | `REMOVE` |
| PATCH DTO thiếu field thành null | Xóa/ghi đè field ngoài ý định | Field presence + whitelist |
| Dùng GSI read để kiểm uniqueness | Eventual index, race | Guard item + transaction |
| Global table eventual + local CAS | Có thể hai Region cùng chấp nhận | Writer coordination/consistency phù hợp |
| TTL thay điều kiện deadline | TTL delete không tức thì | Kiểm expiresAt ở business/write |
| Mọi 5xx đều retry không idempotency | Double effects | Retry owner + ledger |
| Không log condition failure | Không thấy contention/business conflict | Metrics theo operation/outcome |
| Đặt field tùy ý từ HTTP | Có thể sửa owner/version | Field allowlist + IAM/authorization |

## 33. Bài tập thực hành

### Bài tập A: tạo SKU chỉ khi chưa tồn tại

Cho bảng `Inventory` khóa `sku`. Viết `PutItem` để tạo SKU-101 với quantity=10, version=1, status=ACTIVE. Hai requests đồng thời cùng tạo.

**Yêu cầu:** chỉ một request tạo item. Request còn lại nhận điều kiện không thỏa mà không làm mất quantity/version của request thắng.

**Gợi ý:** `ConditionExpression = attribute_not_exists(#pk)`; bắt `ConditionalCheckFailedException` riêng khỏi timeout.

### Bài tập B: cập nhật tên không tạo item mới

API PATCH `/inventory/SKU-404` đổi `name`, nhưng SKU-404 chưa tồn tại.

**Yêu cầu:** trả lỗi không tồn tại theo policy, tuyệt đối không tạo item chỉ có name.

**Gợi ý:** `UpdateItem` với `attribute_exists(#pk)`, không dùng unconditional update; nhớ condition failure có thể mang nhiều lý do nếu thêm điều kiện khác.

### Bài tập C: trừ tồn kho không âm

SKU-101 có quantity=3. Năm requests cùng muốn trừ 1.

**Yêu cầu:** chỉ ba requests thành công; stock cuối là 0; không request nào báo thành công nếu không có hàng.

**Gợi ý:** `SET quantity = quantity - :one` và `ConditionExpression quantity >= :one`, thao tác atomic cùng item. Khi trả lỗi/timeout phải phân loại rõ.

### Bài tập D: phân biệt patch field thiếu/null

Item có `profile.city = "HCM"`. API:

```json
{}
```

```json
{"city": null}
```

```json
{"city": "Hanoi"}
```

**Yêu cầu:** trường hợp 1 giữ city; trường hợp 2 xóa attribute; trường hợp 3 set giá trị.

**Gợi ý:** không phát update cho absent, `REMOVE #profile.#city` cho clear, `SET #profile.#city = :city` cho value. Chắc chắn map cha tồn tại hoặc xử lý sự thiếu map.

### Bài tập E: version stale và ABA

Một item version=7. A cập nhật sang version 8; B vẫn giữ expectedVersion=7. Sau đó item bị xóa rồi tạo lại version=7.

**Yêu cầu:** thiết kế để B không nhầm hai vòng đời.

**Gợi ý:** condition version, generation ID hoặc không tái dùng key, và ledger/tombstone tùy domain.

### Bài tập F: timeout sau khi stock đã bị trừ

Request op-701 reserve 2 units; server commit nhưng response mất. Client retry.

**Yêu cầu:** không double reserve.

**Gợi ý:** transaction cập nhật stock và put OperationLog theo operationId, token ổn định, đọc ledger đối soát. Nêu cách xử lý token hết cửa sổ hoặc cùng ID nhưng requestHash khác.

### Bài tập G: dùng TTL cho idempotency key

OperationLog item TTL=24 giờ nhưng queue có thể redeliver message sau 72 giờ.

**Câu hỏi:** rủi ro?

**Gợi ý:** key đã được dọn thì request cũ được chấp nhận như mới, có thể trừ hàng lần nữa. Chọn retention và cơ chế từ chối/reconcile phù hợp retry window.

### Bài tập H: Global tables và hai lần reserve xuyên Region

Region A và B đều đang có quantity=1. Hai clients cùng trừ 1 với condition quantity>=1.

**Câu hỏi:** local condition có bảo đảm toàn cầu chỉ một thành công trong MREC?

**Gợi ý:** không; eventual replication/conflict resolution có thể cho cả hai Regions ACK. Cần mô hình writer ownership hoặc consistency mode phù hợp, không chỉ local CAS.

### Bài tập I: người dùng được phép đổi title nhưng không được đổi owner

API nhận `fieldName` từ request rồi đưa trực tiếp vào `ExpressionAttributeNames`.

**Yêu cầu:** ngăn user sửa `ownerId`, `version`, `tenantId` bằng cách đổi fieldName.

**Gợi ý:** allowlist fields theo command/role, xác thực tenant key, IAM least privilege; attribute alias không tự cấp hoặc chặn quyền.

### Bài tập J: transaction trả lỗi cancellation

Transaction cập nhật Inventory và OperationLog báo TransactionCanceledException.

**Yêu cầu:** phân loại ít nhất ba nguyên nhân khả dĩ; không trả out-of-stock cho mọi lỗi.

**Gợi ý:** condition stock không đủ, ledger đã tồn tại, transaction conflict, throttling, validation. Dùng cancellation reason có sẵn và điều tra request/ledger có kiểm soát; timeout thì UNKNOWN.

## 34. Checklist trước khi triển khai

1. Đã biết primary key đầy đủ của item cần sửa chưa?
2. **PutItem** có phải create-only không? Nếu có, đã dùng `attribute_not_exists`?
3. **UpdateItem** có được phép upsert không? Nếu không, đã dùng `attribute_exists`?
4. Mọi business precondition có nằm trong **ConditionExpression** cùng write không?
5. Có nhầm `FilterExpression` của Query/Scan với điều kiện ghi không?
6. `UpdateExpression` chỉ sửa các attributes thật sự được yêu cầu không?
7. Đã phân biệt `SET`, `REMOVE`, `ADD`, `DELETE` đúng type?
8. Có sử dụng expression attribute names cho reserved words/nested paths?
9. Attribute values có đúng DynamoDB type (S, N, BOOL, NULL, SS, L, M)?
10. Numbers/price có tránh double không chính xác và quy định unit?
11. Nested map path đã tồn tại hoặc được tạo đúng không?
12. Có tránh list append không giới hạn và list index mutation thiếu concurrency guard?
13. Có bảo vệ quantity không âm bằng condition **trong chính UpdateItem**?
14. Nếu cần chống lost update, có condition version/status/generation?
15. Có phân biệt conditional failure với timeout/UNKNOWN không?
16. Có lưu operation ID/payload hash ổn định cho request có thể retry?
17. Operation ledger có được cập nhật **nguyên tử** với mutation quan trọng?
18. Transaction có giới hạn actions/size, không dùng hai actions cùng item?
19. `ClientRequestToken` có dùng đúng transactional API, payload giống nhau qua retry?
20. Có xử lý trường hợp token/ledger retention hết hạn không?
21. Có dùng `ReturnValues.ALL_NEW` hay `UPDATED_NEW` khi cần kết quả sau write?
22. Có bảo vệ dữ liệu nhạy cảm trong `ReturnValuesOnConditionCheckFailure`?
23. Có dùng table read consistency khi cần và không yêu cầu strongly consistent GSI?
24. Có biết GSI không thể làm constraint uniqueness tức thời?
25. TTL có được coi là background cleanup, không phải deadline guard?
26. Global tables có xem xét correctness xuyên Region theo consistency mode không?
27. Có đo conditional failures, throttling, consumed capacity và hot partitions?
28. Có giới hạn retry, deadline, backoff và một owner retry rõ?
29. Có kiểm tra IAM, tenant isolation và allowlist các fields được cập nhật?
30. Có integration/concurrency tests chứng minh condition, update, transaction và lost ACK?
31. Có biết DynamoDB transaction không bao MongoDB, Redis, Cassandra hay Neo4j?
32. Có runbook đối soát mutation UNKNOWN và phát hiện duplicate side effects?

## 35. Ghi nhớ

- **`ConditionExpression` trả lời “được ghi không?”**, còn **`UpdateExpression` trả lời “nếu được, sửa gì?”**.
- **`PutItem` và `UpdateItem` không điều kiện có thể overwrite/upsert**; dùng `attribute_not_exists` hoặc `attribute_exists` để đưa semantics create-only/update-existing vào write.
- **`SET` gán/tính toán; `REMOVE` xóa attribute; `ADD` cộng Number/thêm set; `DELETE` loại phần tử khỏi set**. `DELETE` không có nghĩa xóa item.
- **Atomic update của một item tránh read-modify-write race**, nhưng muốn chống ghi đè phải thêm version/CAS và muốn retry an toàn phải thêm operation ID.
- **`ConditionalCheckFailedException` chứng minh toàn điều kiện không thỏa**, không tự chỉ ra lý do cụ thể nếu có nhiều mệnh đề.
- **Timeout sau gửi có thể là UNKNOWN**; không retry phép trừ/counter mù hoặc coi lỗi mạng là chưa commit.
- **`TransactWriteItems`** giúp cập nhật nhiều items trong phạm vi được hỗ trợ, ví dụ stock + operation ledger; `ClientRequestToken` có cửa sổ idempotency giới hạn.
- **DynamoDB Enhanced Client** có hỗ trợ mapping/versioning nhưng phải hiểu null handling và extension để không ghi đè field.
- **GSI có eventual consistency**, không dùng làm atomic uniqueness guard. TTL xóa bất đồng bộ, không dùng làm security/business deadline duy nhất.
- **Global tables có các consistency modes khác nhau**; không suy local conditional write mặc nhiên bảo vệ invariant giữa mọi Regions.
- **Chi phí, IAM và vận hành quan trọng ngang code correctness**: đo WCU/RCU, throttling, hot item, phân quyền tenant và fault-injection tests.

## 36. Nguồn tham khảo cần đối chiếu khi triển khai

Các API, quota và hỗ trợ Region có thể thay đổi theo thời gian; để dùng mã vào production, đối chiếu tài liệu chính thức tương ứng **AWS SDK for Java 2.x** và cấu hình DynamoDB hiện tại:

- [Amazon DynamoDB — Using expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.html)
- [Amazon DynamoDB — Condition expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html)
- [Amazon DynamoDB — Update expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.UpdateExpressions.html)
- [Amazon DynamoDB — Expression attribute names](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ExpressionAttributeNames.html)
- [Amazon DynamoDB — Expression attribute values](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ExpressionAttributeValues.html)
- [Amazon DynamoDB — Optimistic locking with version number](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBMapper.OptimisticLocking.html)
- [Amazon DynamoDB — Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
- [Amazon DynamoDB — TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html)
- [Amazon DynamoDB — Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html)
- [AWS SDK for Java 2.x — DynamoDB Enhanced Client](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use.html)

Bài này là tài liệu Knowledge về ngữ nghĩa conditional writes/update expressions và thiết kế Java. Việc kiểm tra phiên bản SDK, thử nghiệm concurrency, IAM, fault injection, transaction capacity và kiểm định học thuật chuyên sâu được thực hiện ở các giai đoạn kiểm thử/Content QA tiếp theo của quy trình.
