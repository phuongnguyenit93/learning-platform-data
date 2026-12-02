# Thao tác chưa được xử lý trong batch và chiến lược retry

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — khảo sát cách ứng dụng Java truy cập các kho NoSQL dạng document, key-value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá driver, đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** DynamoDB. Bài học tập trung vào **các thao tác bị trả lại vì chưa được xử lý trong một batch**, cách đọc `UnprocessedItems` từ `BatchWriteItem` và `UnprocessedKeys` từ `BatchGetItem`, cũng như chiến lược **retry đúng tập con, có exponential backoff + jitter, giới hạn tài nguyên và đối soát kết quả chưa rõ** trong AWS SDK for Java v2.

Một dịch vụ Java muốn import 25 bản ghi sản phẩm bằng `BatchWriteItem`. DynamoDB tiếp nhận request và trả về HTTP thành công, nhưng bên trong response có **5 write requests chưa được xử lý**. Nếu Java chỉ kiểm tra “không có exception” rồi báo đã nhập đủ 25 bản ghi, hệ thống thiếu dữ liệu. Nếu Java retry **toàn bộ 25 requests** thay vì chỉ 5 requests còn lại, 20 thao tác đã hoàn thành sẽ bị gửi lại không cần thiết; một số `PutRequest` có thể ghi đè cập nhật mới của dịch vụ khác.

Một tình huống khác: `BatchGetItem` yêu cầu 20 khóa, trả 17 item và 2 **unprocessed keys**; khóa thứ 20 không có record tương ứng. Nếu Java nhầm unprocessed với “không tồn tại”, API sẽ kết luận thiếu dữ liệu dù chưa đọc xong.

**Nguyên tắc cốt lõi:** Một batch DynamoDB thường là **tập các thao tác độc lập**, không phải transaction all-or-nothing. Phải phân biệt **đã xử lý**, **chưa xử lý**, **không tìm thấy**, **lỗi có kết quả không xác định** và **đã hết ngân sách retry**. Khi retry chỉ gửi lại phần chưa xử lý *được server xác nhận rõ*; khi response bị mất, cần thêm chính sách idempotency hoặc đối soát.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `BatchWriteItem` (nhiều Put/Delete) và `BatchGetItem` (nhiều Get theo primary key); hiểu đây không phải API query/filter hay giao dịch nhiều item.
2. Nhận diện phản hồi thành công nhưng còn `UnprocessedItems`/`UnprocessedKeys`.
3. Phân biệt unprocessed request với item không tồn tại và với exception/timeout có outcome chưa rõ.
4. Chia request theo giới hạn số item/byte, phân phối partition keys và tránh gửi batch quá lớn vào một hot partition.
5. Viết Java SDK v2 để retry **chỉ tập con được trả lại**, có giới hạn số attempt, elapsed time, backoff, full jitter và cancellation.
6. Hiểu trách nhiệm của SDK retry policy với throttling exception khác trách nhiệm của ứng dụng xử lý unprocessed subset.
7. Đánh giá tính idempotent của `PutRequest`/`DeleteRequest` khi retry, nhất là khi dữ liệu có concurrent writers hoặc side effect ở hệ khác.
8. Dùng `ConsistentRead` phù hợp cho `BatchGetItem`, khôi phục thứ tự kết quả và phân biệt thiếu record sau khi các key đã thực sự được xử lý.
9. Thiết kế partial result/queue/dead-letter/reconciliation và metrics để không âm thầm mất bản ghi.
10. Viết integration/fault tests cho partial success, throughput throttling, retry exhaustion, timeout, payload lớn và API contract.

## 2. Vì sao DynamoDB có thể không xử lý hết một batch?

DynamoDB là dịch vụ NoSQL được phân phối theo các partition. Trong một batch, các item có thể nằm ở các partition và bảng khác nhau. Việc gộp request tiết kiệm số lời gọi API, nhưng **không gộp mọi thao tác vào một giao dịch chung**.

Các nguyên nhân điển hình khiến một phần request không được xử lý ngay:

- **Throttling:** năng lực đọc/ghi hiện có của bảng, index hoặc partition không đáp ứng tại thời điểm đó, kể cả trong chế độ on-demand.
- **Hot partition:** nhiều keys cùng tập trung vào một partition key/đường truy cập nóng, dù tổng năng lực bảng có vẻ còn.
- **Giới hạn kích thước response:** `BatchGetItem` có thể dừng một phần khi đạt ngưỡng trả dữ liệu của một lần gọi hoặc giới hạn theo partition.
- **Lỗi xử lý tạm thời:** một vài request con chưa thể phục vụ và được trả lại để thử sau.
- **Lưu lượng tăng đột ngột:** queue/worker chạy đồng thời nhiều batch và tự làm áp lực cao hơn.

**Không suy từ việc có unprocessed keys rằng tất cả các item còn lại đều bị lỗi dữ liệu.** Thông thường đây là tín hiệu điều tiết tải/đọc-ghi chưa hoàn tất. Việc trả `UnprocessedItems`/`UnprocessedKeys` cho phép client quyết định thời điểm gửi lại mà không cần gửi lại những request đã được xác nhận xử lý.

### 2.1. Mô hình tư duy

```mermaid
flowchart TD
    A["Java gửi batch N thao tác"] --> B["DynamoDB xử lý theo keys/partitions"]
    B --> C["Phần đã xử lý"]
    B --> D["UnprocessedItems / UnprocessedKeys"]
    C --> E["Đọc kết quả hoặc ghi nhận tiến độ"]
    D --> F{"Còn ngân sách retry?"}
    F -->|Có| G["Backoff + full jitter"]
    G --> H["Gửi chỉ phần unprocessed"]
    H --> B
    F -->|Không| I["PARTIAL/FAILED + lưu pending"]
    B --> J["Exception / mất response"]
    J --> K["Outcome có thể UNKNOWN;\nkhông suy pending subset"]
```

Luồng retry này chỉ dùng phản hồi partial có thông tin rõ ràng. Nhánh **exception/mất response** phải được xử lý khác, vì lúc đó client có thể không biết thao tác nào đã được áp dụng.

## 3. Phân biệt ba loại lời gọi

| API | Đầu vào | Kết quả cần theo dõi | Hạn chế chính |
| --- | --- | --- | --- |
| `BatchWriteItem` | `PutRequest`/`DeleteRequest` theo bảng | `UnprocessedItems` | Không có update từng thuộc tính hay condition expression; không atomic cả batch |
| `BatchGetItem` | `KeysAndAttributes` theo bảng | `Responses`, `UnprocessedKeys` | Chỉ đọc bằng primary key, không phải Query theo secondary index |
| `TransactWriteItems` | Giao dịch với Put/Update/Delete/ConditionCheck theo ràng buộc API | Thành công hoặc lỗi transaction theo hợp đồng | Mục tiêu atomicity/conditions, chi phí và giới hạn khác batch write |

**Phản ví dụ:** Ứng dụng cần “chỉ ghi trạng thái PAID nếu order đang PENDING” không thể dùng `BatchWriteItem` kèm `ConditionExpression`, vì API đó không hỗ trợ điều kiện từng thao tác. Dùng `UpdateItem`/`PutItem` với condition thích hợp, hoặc `TransactWriteItems` nếu bất biến bao trùm nhiều item được DynamoDB transaction hỗ trợ.

### 3.1. Giới hạn quan trọng của BatchWriteItem

Trong các giới hạn DynamoDB được tài liệu hóa cho API này:

- Mỗi request có tối đa **25** thao tác Put/Delete, tính gộp qua tất cả các bảng.
- Tổng kích thước request tối đa khoảng **16 MB**; kích thước JSON/AttributeValue khi truyền có thể lớn hơn dữ liệu lưu trữ thực tế.
- Một item riêng lẻ không vượt quá giới hạn DynamoDB item thường dùng là **400 KB**.
- Không được gửi nhiều thao tác trên **cùng một item** trong một batch, ví dụ Put và Delete cùng key, hoặc hai Put cùng key.
- `PutRequest` ghi item đầy đủ và có thể thay thế item đã tồn tại; `DeleteRequest` xóa theo primary key.
- Không hỗ trợ `UpdateItem`, condition expression hoặc kết quả old-item như API ghi đơn lẻ.
- Các Put/Delete riêng lẻ có atomicity theo item; **toàn bộ batch không atomic**.
- WCU, chi phí index và quota vẫn tính theo hoạt động thực tế; gom batch không miễn phí capacity.

Nếu batch vi phạm cấu trúc request hoặc validation rules, DynamoDB có thể **từ chối cả lời gọi** bằng validation error; đây **không** phải “partial success” cần retry phần còn lại.

### 3.2. Giới hạn quan trọng của BatchGetItem

- Mỗi request chứa tối đa **100 primary keys** trên các bảng.
- Tổng dữ liệu response cho một lời gọi có giới hạn khoảng **16 MB**; còn có giới hạn trả khoảng **1 MB trên một partition** trong những trường hợp được dịch vụ mô tả.
- Các item lớn hoặc một tập keys tập trung có thể làm một phần keys bị trả về `UnprocessedKeys`.
- Không yêu cầu cùng một primary key hai lần trong một request; không dùng `BatchGetItem` để query trên GSI.
- Có thể bật `ConsistentRead=true` theo cấu hình từng bảng/request; mặc định các lần đọc thường eventual consistent. Tính nhất quán mạnh trên base table vẫn có phạm vi/điều kiện của DynamoDB, không tạo snapshot xuyên hàng trăm item.
- `Responses` **không cam kết giữ thứ tự theo danh sách keys đầu vào**.
- Key được xử lý nhưng record không tồn tại **không xuất hiện** trong danh sách items trả về.

Các giới hạn trên là tiền đề để **chunk** input trước khi gửi; với dữ liệu lớn sát ngưỡng 16 MB, chỉ chia theo số lượng chưa chắc đủ. Đo bytes và cân nhắc giảm batch size.

## 4. BatchWriteItem: hiểu UnprocessedItems trước khi viết retry

Ví dụ một batch chứa 5 PutRequests:

```text
Input:
  Put product-101
  Put product-102
  Put product-103
  Put product-104
  Put product-105

DynamoDB response:
  UnprocessedItems = [
    Put product-103,
    Put product-105
  ]

Kết luận:
  product-101, 102, 104: requests đã được xử lý theo response
  product-103, 105: CHƯA được xử lý trong lần gọi này
  Tổng batch: chưa hoàn thành
```

Không có một Boolean `applied` riêng cho mỗi PutRequest. Phần **đã xử lý** được suy ra từ tập yêu cầu gốc trừ tập unprocessed trong response hoàn chỉnh. Không đồng nhất “đã xử lý” với “quy trình nghiệp vụ toàn hệ đã hoàn tất”.

### 4.1. Ví dụ request AWS JSON rút gọn

```json
{
  "RequestItems": {
    "ProductCatalog": [
      {
        "PutRequest": {
          "Item": {
            "pk": {"S": "PRODUCT#101"},
            "sk": {"S": "PROFILE"},
            "name": {"S": "Keyboard"}
          }
        }
      },
      {
        "PutRequest": {
          "Item": {
            "pk": {"S": "PRODUCT#102"},
            "sk": {"S": "PROFILE"},
            "name": {"S": "Mouse"}
          }
        }
      }
    ]
  }
}
```

Nếu response trả về:

```json
{
  "UnprocessedItems": {
    "ProductCatalog": [
      {
        "PutRequest": {
          "Item": {
            "pk": {"S": "PRODUCT#102"},
            "sk": {"S": "PROFILE"},
            "name": {"S": "Mouse"}
          }
        }
      }
    ]
  }
}
```

thì retry **chính phần `UnprocessedItems`**, không tạo một request mới chứa lại cả PRODUCT#101. Trong AWS SDK v2, `BatchWriteItemResponse.unprocessedItems()` có dạng map theo tên bảng, giá trị là danh sách `WriteRequest`.

### 4.2. Vì sao HTTP thành công chưa đủ?

```text
HTTP 200
BatchWriteItemResponse {
  unprocessedItems: {"ProductCatalog": [2 requests]}
}
```

Đây là **partial completion**, không phải “ghi xong”. Nếu controller chỉ làm:

```java
dynamoDb.batchWriteItem(request);
return "IMPORT_COMPLETED"; // Sai khi chưa kiểm tra unprocessedItems
```

thì request từ client có thể được báo thành công trong khi dữ liệu chưa đủ.

### 4.3. Put/Delete độc lập và ghi đè sau retry

`PutRequest` cho cùng primary key có thể thay thế item hiện tại. Nếu producer A ghi phiên bản cũ, mất response, rồi retry **sau khi** producer B đã cập nhật phiên bản mới, bản ghi cũ của A có thể ghi đè B. Do BatchWriteItem **không hỗ trợ condition/version guard**, chỉ được retry mù khi **hợp đồng dữ liệu cho phép replay**. Với update có concurrency/version, chuyển sang conditional `PutItem`/`UpdateItem` hoặc thiết kế khóa dữ liệu theo version/bất biến thích hợp.

`DeleteRequest` lặp lại thường không làm phát sinh lỗi “item đã bị xóa”, nhưng nếu một writer khác **tái tạo item cùng key** giữa hai attempts, Delete retry có thể xóa item mới. “Idempotent nếu trạng thái không bị thay đổi bởi người khác” là một giả định quan trọng, không phải bảo đảm exactly-once.

## 5. BatchGetItem: Responses, UnprocessedKeys và NotFound

Giả sử Java cần các keys A, B, C, D:

```text
Input:
  Get A, B, C, D

Response:
  Responses: [Item A, Item B]
  UnprocessedKeys: [Key D]

Kết luận:
  A, B: tìm được ở lần gọi này
  D: CHƯA đọc -> phải retry hoặc báo PARTIAL
  C: được xử lý nhưng không có item trong response
     -> không tìm thấy theo hợp đồng lần đọc đó
```

Bản ghi “không tìm thấy” không nhất thiết nghĩa là “chưa từng tồn tại”: có thể bị delete, TTL đã xử lý, đọc eventual chưa thấy cập nhật mới hoặc đang ở miền consistency khác. Nhưng **không được** trộn “D chưa đọc” với “C đã đọc nhưng không thấy”.

### 5.1. Phản hồi ví dụ rút gọn

```json
{
  "Responses": {
    "ProductCatalog": [
      {
        "pk": {"S": "PRODUCT#A"},
        "sk": {"S": "PROFILE"},
        "name": {"S": "A"}
      }
    ]
  },
  "UnprocessedKeys": {
    "ProductCatalog": {
      "Keys": [
        {
          "pk": {"S": "PRODUCT#D"},
          "sk": {"S": "PROFILE"}
        }
      ],
      "ConsistentRead": true
    }
  }
}
```

Phản hồi có thể không có item cho key B/C vì chúng chưa tồn tại, dù `UnprocessedKeys` chỉ liệt kê D. Vì response không bảo đảm thứ tự, ứng dụng phải **đặt map theo composite primary key** thay vì ghép item thứ i với key thứ i trong input.

### 5.2. UnprocessedKeys có dạng cấu hình đọc, không chỉ danh sách key thô

`BatchGetItemResponse.unprocessedKeys()` là map từ tên bảng tới `KeysAndAttributes`, có thể mang theo metadata như keys, projection và consistent-read settings theo phản hồi. Khi retry, nên dùng **chính cấu hình từ server trả về** thay vì chỉ lấy keys rồi vô tình làm mất `ConsistentRead`/`ProjectionExpression`/`ExpressionAttributeNames`.

### 5.3. Một kết quả đúng cần đủ ba tập

Một batch get có thể có:

```text
REQUESTED = {A, B, C, D}
FOUND     = {A, B}
PENDING   = {D}
MISSING   = {C}
```

Sau retry D thành công nhưng không tìm thấy:

```text
FOUND = {A, B}
PENDING = {}
MISSING = {C, D}
```

Chỉ khi `PENDING` rỗng mới có cơ sở phát biểu “đã đọc xong tất cả keys được yêu cầu” trong phạm vi các lần đọc. Dữ liệu có thể thay đổi giữa các lần gọi, nên đó **không phải snapshot nhất quán** của cả tập A–D.

## 6. Bảng quyết định: response partial khác exception ra sao?

| Tình huống | Thông tin đã có | Quyết định an toàn |
| --- | --- | --- |
| `BatchWriteItem` trả `UnprocessedItems=[]` | Mọi write requests trong lời gọi đã được xử lý theo response | Hoàn thành batch, còn phải xét workflow bên ngoài |
| `BatchWriteItem` trả N requests còn lại | Biết chính xác tập write chưa được xử lý trong lời gọi | Retry **chỉ N requests** với backoff |
| `BatchGetItem` trả `UnprocessedKeys=[]` | Mọi keys trong lời gọi đã được xử lý | Phân biệt items trả về với missing |
| `BatchGetItem` có K unprocessed | Biết K keys chưa được đọc | Retry K keys, chưa đánh dấu chúng missing |
| Server trả validation error rõ ràng | Request không hợp lệ theo quy tắc API | Sửa dữ liệu/shape, không retry mù |
| Throttle exception không có partial response | Không có danh sách subset được xác nhận | Dùng SDK retry policy + backoff theo semantics lỗi; đối soát nếu là write và không chắc outcome |
| Client timeout/mất response sau khi gửi | Server có thể đã xử lý một phần/toàn bộ | **UNKNOWN**; dựa vào idempotency/reconciliation trước khi gửi lại writes |
| Hết ngân sách attempts | Còn pending có thể được trả rõ ràng | Trả `PARTIAL`, lưu pending durably hoặc chuyển recovery workflow |
| Đọc item còn thiếu sau mọi keys đã xử lý | Key được đọc nhưng không có record | Trả `NOT_FOUND` theo read consistency policy |

Đừng tạo một biến `success=true` chỉ vì không ném exception. **Successful API call, successful item processing và successful business workflow là ba tầng trạng thái khác nhau.**

## 7. Thuật toán retry: chỉ phần unprocessed, có backoff và jitter

Với một **partial response xác định**:

```text
pending := original request subset (<= giới hạn API)
attempt := 0
deadline := tổng thời gian được phép

while pending không rỗng:
    nếu cancel/deadline/attempt budget hết:
        trả PARTIAL, kèm pending có thể khôi phục
    attempt += 1
    response := gửi pending tới DynamoDB
    ghi nhận items processed trong response
    pending := response.UnprocessedItems hoặc response.UnprocessedKeys
    nếu pending rỗng:
        trả COMPLETED
    nếu còn ngân sách:
        chờ exponential backoff + full jitter
```

**Hai điều không được làm:**

- **Busy loop:** gọi lại ngay lập tức khi `UnprocessedItems` còn 5 item, lặp hàng nghìn lần mỗi giây và làm throttling nặng hơn.
- **Retry full input:** khi server đã cho biết 20 item thành công và 5 item chưa xử lý, gửi lại cả 25 vừa tốn capacity vừa có thể ghi đè dữ liệu.

### 7.1. Exponential backoff

Một dạng thời gian trần sau lần retry k:

\[
\operatorname{cap}_k =
\min(\operatorname{maxDelay}, \operatorname{baseDelay} \times 2^{k-1})
\]

Ví dụ với `baseDelay=100 ms` và `maxDelay=2.000 ms`:

| Số lần thất bại liên tiếp | Delay cap minh họa |
| --- | --- |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |
| 6 trở lên | 2.000 ms |

Không phải mọi request đều ngủ đúng cap. **Full jitter** lấy một giá trị ngẫu nhiên trong khoảng từ 0 đến cap:

\[
\operatorname{sleep}_k \sim U(0,\operatorname{cap}_k)
\]

Điều này giảm khả năng hàng trăm workers cùng dậy đúng một lúc và tạo thác retry (*thundering herd*). Các con số chỉ để minh họa; production phải đo throttling, p95/p99, ngân sách API và khả năng tiêu thụ thực tế.

### 7.2. Backoff không thay thế rate limiting

Nếu 100 workers đồng thời gửi nhiều batch mỗi giây, mỗi worker tự retry có jitter nhưng **tổng tải** vẫn vượt năng lực. Cần đồng thời:

- Giới hạn **số batch in-flight** và tổng read/write throughput theo bảng.
- Điều tiết theo partition/hot key khi có thể.
- Giảm batch concurrency khi tỷ lệ unprocessed tăng.
- Có queue/buffer giúp làm phẳng burst.
- Ưu tiên request tương tác người dùng hơn job backfill nếu cùng chia sẻ capacity.
- Đo thực tế thay vì cứ tăng maxAttempts để “chắc sẽ thành công”.

### 7.3. Budget là kết hợp attempts và elapsed time

`maxAttempts=6` không nói gì về tổng thời gian nếu network timeout từng lần 20 giây. Dùng:

```text
maxAttempts           = 6
overallDeadline       = 8 giây     (ví dụ)
sdkApiCallTimeout     = nhỏ hơn deadline còn lại
baseBackoff           = 100 ms
maxBackoff            = 2.000 ms
maxConcurrentBatches  = 4
```

Tất cả là **số ví dụ**, không áp mặc định cho mọi workload. Khi deadline hết, trả pending cho bước xử lý bền vững; **không âm thầm bỏ các operations còn lại**.

## 8. AWS SDK for Java v2: tạo một batch ghi đúng cấu trúc

Ví dụ dùng `software.amazon.awssdk.services.dynamodb.DynamoDbClient` và các model `BatchWriteItemRequest`, `WriteRequest`, `PutRequest`.

### 8.1. Chuẩn bị PutRequest

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutRequest;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

static AttributeValue s(String value) {
    return AttributeValue.builder().s(value).build();
}

static WriteRequest putProduct(
        String pk, String sk, String name) {
    var item = Map.of(
        "pk", s(pk),
        "sk", s(sk),
        "name", s(name)
    );

    return WriteRequest.builder()
        .putRequest(PutRequest.builder().item(item).build())
        .build();
}

List<WriteRequest> operations = List.of(
    putProduct("PRODUCT#101", "PROFILE", "Keyboard"),
    putProduct("PRODUCT#102", "PROFILE", "Mouse")
);
```

`pk` và `sk` là tên thuộc tính của **composite primary key** được giả định trong bảng mẫu. Nếu bảng chỉ có partition key, điều chỉnh item/key tương ứng.

**Trước khi gửi:** xác minh `operations.size() <= 25`, tất cả items không vượt giới hạn, cùng item không xuất hiện hai lần, kiểu PK/SK đúng schema và các write đã được cấp quyền. Với import lớn, chunk đầu vào thành batch tối đa 25 thao tác và cân nhắc kích thước payload; không dùng `subList(0,25)` rồi bỏ phần còn lại.

### 8.2. Gửi request và đọc unprocessed

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

// dynamoDb: DynamoDbClient được inject/khởi tạo bởi ứng dụng.
String tableName = "ProductCatalog";

var request = BatchWriteItemRequest.builder()
    .requestItems(Map.of(tableName, operations))
    .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
    .build();

// Giả định dynamoDb và operations đã được khởi tạo hợp lệ.
var response = dynamoDb.batchWriteItem(request);

var unprocessed = response.unprocessedItems();
if (!unprocessed.isEmpty()) {
    // Chưa hoàn thành: chuyển toàn bộ map còn lại
    // vào vòng retry có backoff và deadline.
}
```

Code trên **chỉ minh họa request/response shape**, không phải ví dụ chạy độc lập: các biến `dynamoDb` và `operations` được cung cấp từ đoạn thiết lập trước/tầng ứng dụng. Khi triển khai hãy inject `DynamoDbClient` đúng vòng đời và dùng hàm retry hoàn chỉnh ở phần tiếp theo, không gọi response rồi bỏ pending.

## 9. Java hoàn chỉnh: retry phần UnprocessedItems của BatchWriteItem

Ví dụ sau nhận **một batch đã chunk** (tối đa 25 operations trên tổng các bảng) và trả về số lần gọi cùng phần pending nếu hết ngân sách. Nó không che giấu partial completion thành success.

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

import software.amazon.awssdk.core.exception.SdkException;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

record WriteBatchResult(
    int attempts,
    int processedCount,
    Map<String, List<WriteRequest>> stillPending
) {
    boolean completed() {
        return stillPending.isEmpty();
    }
}

final class DynamoBatchWriter {
    private static final int MAX_ATTEMPTS = 6;

    static WriteBatchResult writeChunk(
        DynamoDbClient client,
        Map<String, List<WriteRequest>> requestItems
    ) throws InterruptedException {
        int total = count(requestItems);
        if (total < 1 || total > 25) {
            throw new IllegalArgumentException(
                "BatchWriteItem requires 1..25 writes"
            );
        }

        Map<String, List<WriteRequest>> pending =
            Map.copyOf(requestItems);
        int processed = 0;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            var request = BatchWriteItemRequest.builder()
                .requestItems(pending)
                .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
                .build();

            BatchWriteItemResponse response;
            try {
                response = client.batchWriteItem(request);
            } catch (SdkException error) {
                // Không có partial response hợp lệ -> không biết
                // chắc thao tác nào đã commit khi lỗi xảy ra
                // sau lúc gửi. Phân loại validation/throttle/
                // network trước khi quyết định cách phục hồi.
                throw new IllegalStateException(
                    "Batch call failed; classify and reconcile outcome",
                    error
                );
            }

            var next = response.unprocessedItems();
            int previouslyPending = count(pending);
            int nowPending = count(next);

            processed += previouslyPending - nowPending;

            if (next.isEmpty()) {
                return new WriteBatchResult(
                    attempt, processed, Map.of()
                );
            }

            if (attempt == MAX_ATTEMPTS) {
                return new WriteBatchResult(
                    attempt, processed, Map.copyOf(next)
                );
            }

            Thread.sleep(fullJitterMillis(attempt));
            pending = next;
        }

        throw new IllegalStateException("Unreachable");
    }

    private static int count(
        Map<String, List<WriteRequest>> items
    ) {
        return items.values().stream()
            .mapToInt(List::size).sum();
    }

    static long fullJitterMillis(int failureNumber) {
        int exponent = Math.min(failureNumber - 1, 6);
        long cap = Math.min(2_000L, 100L << exponent);
        return ThreadLocalRandom.current()
            .nextLong(cap + 1);
    }
}
```

**Đọc kỹ giới hạn của ví dụ:**

- Chỉ nhận một chunk `<=25`; caller phải tách input lớn và giới hạn concurrency.
- Nếu response hợp lệ, `pending` được thay bằng **chính `response.unprocessedItems()`**; các writes đã xử lý không được gửi lại trong vòng retry này.
- Khi hết attempt, trả `stillPending` để ứng dụng **lưu bền vững** hoặc bàn giao cho recovery worker; caller **phải** kiểm tra `completed()`.
- Khi exception không có partial response, ví dụ chủ động ném `IllegalStateException` để caller **phân loại**: validation error rõ ràng khác network timeout sau khi gửi. **Không** tự gửi lại original batch trong nhánh đó khi chưa xác định retry safety.
- Trong production còn cần **overall deadline**, cancellation, API call timeouts, tổng số in-flight, tracing, phân loại SDK exceptions và log/metrics không lộ PII.
- `processedCount` đếm request được server xác nhận xử lý từ response; **không** phải số item nghiệp vụ mới tạo (Put có thể overwrite, Delete có thể nhắm key không tồn tại).
- Ví dụ là sync API; khi dùng async/reactive, dùng scheduler/backpressure thay vì `Thread.sleep` trên event-loop thread.

### 9.1. Vì sao không tự retry mọi exception?

Một lỗi `ProvisionedThroughputExceededException`/`ThrottlingException` do server không thể phục vụ có thể được **SDK retry policy** xử lý an toàn theo loại lỗi. Nhưng khi **network timeout sau khi gửi**, Java không thể biết item nào đã được xử lý; với các writes không idempotent theo hợp đồng business, retry vô điều kiện có thể phá dữ liệu. Phương án production phải **phân loại lỗi** và xem write semantics; không coi catch mọi `DynamoDbException` là “server chắc chắn chưa ghi”.

### 9.2. ReturnConsumedCapacity để làm gì?

`returnConsumedCapacity(TOTAL)` yêu cầu response cung cấp thông tin capacity đã tiêu thụ theo mức chỉ định. Có thể dùng dữ liệu đó kết hợp CloudWatch để đo áp lực đọc/ghi. **Không** suy ra “đã xử lý đúng X writes” chỉ từ tổng WCU; Delete, Put, index, kích thước item và khả năng ghi đè có chi phí khác nhau. Dùng `UnprocessedItems` để xác định phần chưa xử lý.

## 10. Java SDK v2: BatchGetItem và UnprocessedKeys

`BatchGetItem` nhận `Map<String, KeysAndAttributes>` theo bảng. Ví dụ đọc 3 khóa sản phẩm:

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;

static Map<String, AttributeValue> key(
        String pk, String sk) {
    return Map.of(
        "pk", AttributeValue.builder().s(pk).build(),
        "sk", AttributeValue.builder().s(sk).build()
    );
}

var keys = List.of(
    key("PRODUCT#101", "PROFILE"),
    key("PRODUCT#102", "PROFILE"),
    key("PRODUCT#103", "PROFILE")
);

var readSpec = KeysAndAttributes.builder()
    .keys(keys)
    .consistentRead(true)
    .projectionExpression("pk, sk, #displayName")
    .expressionAttributeNames(
        Map.of("#displayName", "name")
    )
    .build();

var request = BatchGetItemRequest.builder()
    .requestItems(Map.of("ProductCatalog", readSpec))
    .build();

// response.responses(): các items đã đọc và tìm thấy.
// response.unprocessedKeys(): các keys CHƯA được xử lý.
```

Ở đây `projectionExpression` cố ý bao gồm **cả PK/SK** để Java có thể ánh xạ item trả về tới key gốc. Nếu chỉ trả `name` mà không có key, rất khó phân biệt chính xác bản ghi nào được trả vì **BatchGetItem không giữ thứ tự đầu vào**.

### 10.1. Retry UnprocessedKeys có thể giữ cấu hình đọc

```java
var response = dynamoDb.batchGetItem(request);

var itemsByTable = response.responses();
var nextReadSpec = response.unprocessedKeys();

if (!nextReadSpec.isEmpty()) {
    var nextRequest = BatchGetItemRequest.builder()
        .requestItems(nextReadSpec)
        .build();

    // Thực hiện nextRequest sau backoff,
    // KHÔNG quên gộp các items đã trả về ở lần trước.
}
```

Với response hợp lệ, `UnprocessedKeys` là dữ liệu để retry; không cần tự đoán keys nào chưa được đọc dựa vào items không xuất hiện, vì một key **đã xử lý nhưng không có item** cũng không nằm trong `Responses`.

### 10.2. ConsistentRead không tạo transaction multi-item

Dùng `consistentRead(true)` có thể yêu cầu đọc mạnh trên bảng phù hợp, nhưng không biến toàn bộ nhiều Get thành snapshot nguyên tử tại cùng một thời điểm. Một writer có thể thay đổi Product#101 giữa lần Get đầu và retry của Product#103. Nếu ứng dụng cần invariant “tất cả kết quả thuộc cùng một phiên bản”, phải có **versioning/snapshot model/transaction-read** phù hợp với phạm vi yêu cầu.

## 11. Java hoàn chỉnh: gom Responses và retry UnprocessedKeys

Ví dụ cho **một chunk tối đa 100 distinct primary keys**, trả kết quả đã tìm được và danh sách keys còn pending. Đừng suy missing từ một response partial.

```java
import java.util.HashMap;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.core.exception.SdkException;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;

record ReadBatchResult(
    Map<String, List<Map<String, AttributeValue>>> foundByTable,
    Map<String, KeysAndAttributes> stillPending,
    int attempts
) {
    boolean completed() {
        return stillPending.isEmpty();
    }
}

static ReadBatchResult readChunk(
    DynamoDbClient client,
    Map<String, KeysAndAttributes> readSpecs
) throws InterruptedException {

    int totalKeys = readSpecs.values().stream()
        .mapToInt(spec -> spec.keys().size()).sum();

    if (totalKeys < 1 || totalKeys > 100) {
        throw new IllegalArgumentException(
            "BatchGetItem requires 1..100 keys"
        );
    }

    Map<String, KeysAndAttributes> pending =
        Map.copyOf(readSpecs);

    Map<String, List<Map<String, AttributeValue>>> found =
        new LinkedHashMap<>();

    for (int attempt = 1; attempt <= 6; attempt++) {
        var request = BatchGetItemRequest.builder()
            .requestItems(pending).build();

        BatchGetItemResponse response;
        try {
            response = client.batchGetItem(request);
        } catch (SdkException error) {
            throw new IllegalStateException(
                "Read call failed; classify before retry",
                error
            );
        }

        response.responses().forEach((table, items) ->
            found.computeIfAbsent(
                table, ignored -> new ArrayList<>()
            ).addAll(items)
        );

        Map<String, KeysAndAttributes> next =
            response.unprocessedKeys();

        if (next.isEmpty()) {
            return new ReadBatchResult(
                snapshot(found), Map.of(), attempt
            );
        }

        if (attempt == 6) {
            return new ReadBatchResult(
                snapshot(found), Map.copyOf(next), attempt
            );
        }

        Thread.sleep(
            DynamoBatchWriter.fullJitterMillis(attempt)
        );
        pending = next;
    }

    throw new IllegalStateException("Unreachable");
}

static Map<String, List<Map<String, AttributeValue>>> snapshot(
    Map<String, List<Map<String, AttributeValue>>> input
) {
    Map<String, List<Map<String, AttributeValue>>> copy =
        new LinkedHashMap<>();
    input.forEach((table, items) ->
        copy.put(table, List.copyOf(items))
    );
    return Map.copyOf(copy);
}
```

Mã dùng `fullJitterMillis` của ví dụ trước và giữ các item trả về **theo từng bảng** qua `foundByTable`. Các methods/records được đặt trong lớp Java phù hợp, với imports cần thiết; đây không phải chương trình có `main` độc lập. Production còn phải giữ danh sách keys gốc theo bảng, tổng deadline, xử lý lỗi theo loại, quyền đọc và SDK retry policy.

### 11.1. Lập bảng trạng thái sau khi retry xong

Sau khi `completed()==true`:

1. Tạo `Map<CompositeKey, Item>` từ các item được trả về, mỗi key ghép đủ partition+sort key.
2. Duyệt **danh sách primary keys gốc** theo thứ tự mong muốn.
3. Nếu map có item thì `FOUND`; nếu không có thì `NOT_FOUND` theo read policy.
4. Nếu `completed()==false`, mọi key trong `stillPending` là `PENDING`, **không được** báo NOT_FOUND.
5. Nếu các lần đọc diễn ra trong thời gian dài, nêu rõ kết quả không phải snapshot multi-item.

### 11.2. Ví dụ ánh xạ khóa ổn định

```java
record ProductKey(String pk, String sk) {}

static ProductKey productKey(
        Map<String, AttributeValue> item) {
    var pk = item.get("pk");
    var sk = item.get("sk");
    if (pk == null || sk == null) {
        throw new IllegalStateException(
            "Projection did not return complete PK/SK"
        );
    }
    return new ProductKey(pk.s(), sk.s());
}

// Các item không có thứ tự đảm bảo: index lại trước khi
// tạo response cho danh sách key theo thứ tự caller muốn.
Map<ProductKey, Map<String, AttributeValue>> byKey =
    new HashMap<>();
for (var item : result.foundByTable()
        .getOrDefault("ProductCatalog", List.of())) {
    byKey.put(productKey(item), item);
}
```

`result` là `ReadBatchResult` ở ví dụ trước. Với primary key kiểu Number/Binary, phải ánh xạ phù hợp thay vì mặc định `.s()`. Một bảng có partition key đơn không cần `sk`; code phải theo schema thật.

## 12. Bẫy retry: AWS SDK retry và retry unprocessed là hai tầng

AWS SDK for Java v2 có **retry strategy** cho các lỗi phù hợp của API call, như một số throttling/transient errors. Nhưng **response HTTP thành công có `UnprocessedItems`** không phải ngoại lệ cần SDK tự sửa cho toàn bộ batch.

```text
Tầng 1 — SDK:
  Gửi một API call.
  Có thể retry call khi nhận loại exception được retry.
  Chính sách standard/adaptive, token budget, backoff,
  timeout phụ thuộc client config.

Tầng 2 — Ứng dụng:
  Nhận BatchWriteItemResponse / BatchGetItemResponse.
  Đọc UnprocessedItems / UnprocessedKeys.
  Retry chính subset còn lại với backoff + budget.
  Theo dõi partial completion và business outcome.
```

Nếu tầng 1 cho phép quá nhiều attempts, rồi tầng 2 cũng thử 20 lần, tổng số lời gọi mạng có thể lớn hơn mong đợi. Cần đặt **ngân sách retry tổng**, không chỉ `maxAttempts` của một vòng.

### 12.1. Standard và adaptive retry không phải bảo đảm exactly-once

Các chế độ retry SDK có thể hỗ trợ backoff, jitter, retry quotas hoặc rate adaptation tùy phiên bản/cấu hình. Chúng **không biết business operation ID** của hệ thống và không thể tự phát hiện “PutRequest cũ sẽ ghi đè phiên bản mới”. Chỉ bật adaptive retry khi hiểu cách client được dùng/chia sẻ giữa các resources và đặc điểm throttling.

### 12.2. Một timeout có thể xảy ra sau khi DynamoDB đã ghi

```mermaid
sequenceDiagram
    participant A as Java SDK
    participant D as DynamoDB
    participant W as Writer khác
    A->>D: BatchWriteItem Put product-101 v7
    D->>D: Put thành công
    D--xA: Response mất trên mạng
    W->>D: Update product-101 v8
    A->>D: Retry Put product-101 v7
    D-->>A: 200, UnprocessedItems rỗng
    Note over A,D: Batch đã "thành công" nhưng v7 ghi đè v8
```

Khi nhận `UnprocessedItems` từ response hợp lệ, DynamoDB đã xác định chúng **chưa được xử lý trong lần đó**. Khi **không có response**, Java không có sự phân biệt rõ ràng này.

Vì vậy, retry sau timeout chỉ an toàn khi **write semantics cho phép replay** hoặc có đối soát/condition phù hợp. Không sử dụng việc response bị mất như bằng chứng rằng mọi PutRequest chắc chắn chưa chạy.

## 13. Idempotency: put cùng giá trị chưa đủ trong hệ đồng thời

Một thao tác được gọi là idempotent khi lặp lại cùng ý định không tạo thêm business effect không mong muốn. Với DynamoDB:

| Thao tác | Điều có thể trông idempotent | Nguy cơ thực tế |
| --- | --- | --- |
| `PutRequest` cùng item, không có writer khác | Trạng thái cuối giống nhau nếu gửi lại y hệt | Ghi đè cập nhật mới; stream/changefeed hoặc side effect ở consumers có thể phát sinh lại |
| `DeleteRequest` cùng key, không có writer khác | Key cuối vẫn không tồn tại | Xóa item được tạo lại giữa các attempts |
| `BatchGetItem` theo key | Chỉ đọc, retry không ghi | Giá trị có thể đổi giữa hai attempts; không có snapshot |
| `UpdateItem ADD/SET` có condition | Có thể bảo vệ version/state bằng điều kiện | Không dùng được như WriteRequest bên trong BatchWriteItem |
| Ghi unique event/item version | Có thể replay an toàn theo immutable key | Cần kiểm tra uniqueness/domain và retention |

### 13.1. Khi dữ liệu có optimistic version

Giả sử Product có `version`. Thao tác:

```text
Writer A muốn thay v7 bằng v8 nếu version vẫn là 7.
Writer B có thể đã tạo v9.
```

Không dùng BatchWriteItem Put để thực hiện CAS vì API không có `ConditionExpression`. Dùng `UpdateItem` hoặc `PutItem` có `ConditionExpression = version = :expected` với AWS SDK, xử lý `ConditionalCheckFailedException` như conflict nghiệp vụ, không retry vô hạn.

Ví dụ rút gọn CQL-like pseudocode:

```text
UpdateItem:
  Key = PRODUCT#101
  UpdateExpression = SET #name=:newName, #version=:v8
  ConditionExpression = #version=:v7
  => nếu version đã thành 9, không ghi đè.
```

DynamoDB không dùng CQL; đây chỉ là **mô tả biểu thức API** để so sánh với BatchWriteItem.

### 13.2. Operation ID phải giữ ổn định

Nếu một import job có `jobId=job-42` và mỗi item có `logicalId=PRODUCT#101`, lưu trạng thái:

```text
jobId
logicalId
payloadVersion / sourceVersion
attemptCount
lastKnownOutcome
lastErrorCategory
nextRetryAt
```

Cho phép worker đối soát item theo business ID và version. **Không** dùng mỗi HTTP retry làm một operation ID mới nếu business muốn “thực hiện cùng import đúng một lần”.

### 13.3. Ghi DynamoDB và phát message không cùng transaction

```text
BatchWriteItem thành công 23/25
Java publish "ImportDone" vào Redis Stream
Hai items còn pending chưa được xử lý
```

Đây là lỗi nghiệp vụ. Chỉ publish completed khi toàn bộ items đã được xác nhận/đối soát theo chính sách; hoặc publish partial result rõ ràng cùng danh sách pending và để recovery xử lý. Nếu MongoDB là source of truth, cân nhắc outbox và consumer idempotent thay vì coi batch write là bước commit cuối cho toàn hệ thống.

## 14. Throughput, partition key và vì sao retry mãi không hiệu quả

Một batch 25 PutRequests rải đều trên nhiều partition keys có thể xử lý tốt hơn 25 writes cùng tập trung vào một partition key nóng. DynamoDB có phân chia vật lý/logic theo key và chính sách capacity, nhưng **một hot key/access pattern** vẫn có thể tạo bottleneck.

### 14.1. Provisioned và on-demand đều có giới hạn

- **Provisioned mode:** năng lực RCU/WCU được cấu hình; Auto Scaling có độ trễ, không miễn nhiễm burst.
- **On-demand mode:** tự điều chỉnh throughput trong nhiều tình huống, nhưng có giới hạn theo bảng/partition và đặc điểm tăng tải đột biến.
- **Global secondary indexes:** mỗi write có thể gây thêm công việc/index update; throttling ở index có thể ảnh hưởng write path.
- **Throttling:** không chỉ do “đạt giới hạn bảng”; còn có thể do hot partition, quota hoặc index.

Không chuyển mọi vấn đề thành “tăng maxAttempts từ 6 lên 60”. Nếu workload không giảm tốc độ, retry lặp lại có thể làm nghẽn nặng hơn.

### 14.2. Batch size không bằng throughput

Bảng so sánh cần đo:

| Chiến lược | Lợi ích | Rủi ro |
| --- | --- | --- |
| 1 write/request | Quan sát outcome theo từng item dễ hơn | Nhiều HTTP calls |
| 25 writes/batch | Ít lời gọi, throughput cao khi phân phối tốt | Response partial, cần retry; write overwrite nếu không có condition |
| Batch size 10 | Ít công việc mỗi lần, dễ điều tiết | Nhiều requests hơn |
| Rất nhiều batches đồng thời | Có thể tận dụng capacity rảnh | Throttling, retries, p99 tăng; khó kiểm soát hot partitions |
| Batch + limiter theo key | Giảm tập trung ghi nóng | Phức tạp hơn về điều phối và fairness |

Không có một batch size tốt nhất cho mọi bảng. Chọn theo số lượng, kích thước item, key distribution, indexes, deadline và metrics.

### 14.3. Đọc Capacity và CloudWatch metrics

Các tín hiệu hữu ích:

```text
ConsumedReadCapacityUnits
ConsumedWriteCapacityUnits
ThrottledRequests / ReadThrottleEvents / WriteThrottleEvents
SuccessfulRequestLatency
SystemErrors / UserErrors
ReturnedItemCount (đối với loại API phù hợp)
```

Tên/chỉ số cụ thể phụ thuộc API và metrics của AWS; phải đối chiếu tài liệu/region và cấu hình hiện hành. Ngoài CloudWatch, ứng dụng Java cần **metrics riêng** của batch/unprocessed vì dashboard server không tự biết import job nào còn thiếu item.

## 15. Retry có trách nhiệm: giới hạn công việc theo job và shard

Một import gồm 1 triệu items có thể chia thành nhiều batches. Nếu mỗi batch tự retry không giới hạn:

```text
1.000.000 items / 25 ~= 40.000 batch calls ban đầu
+ requests còn unprocessed được retry
+ SDK-internal retries
+ cả các worker khác cùng đọc/ghi
```

Tải thực lớn hơn 40.000 calls. Cần điều phối:

1. **Chia input thành chunks** theo số lượng/bytes, kiểm tra duplicate key trong một chunk.
2. **Phân phối key hợp lý** và tránh nhiều workers cùng tranh một hot partition/key.
3. **Giới hạn global concurrency**/rate per table và queue length.
4. **Giữ trạng thái riêng từng chunk**: total, confirmed processed, pending, unknown, attempts, deadline.
5. **Retry phần unprocessed** theo backoff + jitter.
6. **Khi vượt budget**, chuyển remaining requests vào queue/recovery store **có durability**, không mất khi JVM chết.
7. **Đối soát cuối job** qua key/version/source of truth, không chỉ cộng số HTTP 200.
8. **Cập nhật tiến độ** chỉ khi có kết quả xác định; phân biệt partial/unknown trong API.
9. **Lưu event ID/operation ID** để worker restart không tạo một workflow mới.
10. **Đặt cảnh báo** khi pending age, retry rate hoặc job deadline vượt giới hạn.

### 15.1. Trạng thái job tối thiểu

```text
PENDING     : Chưa gửi hoặc đang đợi retry.
IN_PROGRESS : Có worker đang thực hiện.
PARTIAL     : Đã xác nhận một phần, còn unprocessed.
UNKNOWN     : Không biết outcome một request đã gửi.
COMPLETED   : Tất cả keys/operations đạt yêu cầu và được đối soát.
FAILED      : Lỗi terminal hoặc hết ngân sách, cần người/scheduler xử lý.
```

**Quan trọng:** `PARTIAL` và `UNKNOWN` không thể thay nhau. Trong PARTIAL có response chỉ ra tập con chưa xử lý; trong UNKNOWN không có thông tin đủ để kết luận phần nào chắc chắn thành công.

### 15.2. Dead-letter và quarantine

Request bị validation error, schema sai hoặc business conflict không nên retry vô hạn như throttling. Đưa vào quarantine/DLQ cùng nguyên nhân, ID ổn định, owner và hướng xử lý. Nhưng đừng xóa bản gốc/pending trước khi đã lưu thành công DLQ; nếu thao tác lưu DLQ và ACK queue gốc ở hai hệ khác nhau, cũng có cửa sổ mất/nhân đôi — cần idempotency của recovery workflow.

## 16. Khi nào cần bỏ batch để dùng API khác?

Một số yêu cầu có **bản chất không phù hợp** BatchWriteItem/BatchGetItem:

| Yêu cầu | Thay thế phù hợp |
| --- | --- |
| Chỉ ghi nếu item chưa tồn tại | `PutItem` với `attribute_not_exists(...)` |
| Chỉ tăng version khi đúng expected version | `UpdateItem`/`PutItem` có `ConditionExpression` |
| Thay đổi nhiều items theo transaction | `TransactWriteItems` trong phạm vi giới hạn và điều kiện hỗ trợ |
| Đọc nhiều item như một transaction read | `TransactGetItems` khi cần và phù hợp phạm vi |
| Tìm tất cả orders theo status/range | `Query` trên PK/SK hoặc index đã thiết kế; không BatchGet theo filter |
| Quét toàn bảng | `Scan` có pagination/segment và giới hạn tải, khi thật sự cần |
| Backfill item lớn/khối lượng cực lớn | Quy trình export/import/ETL có checkpoint và capacity planning |
| Đọc từ GSI | `Query`/`Scan` trên index, không BatchGet bằng GSI key |
| Exactly-once business effect qua hai services | Operation ledger/outbox/reconciliation, không chỉ thay API |

DynamoDB transactions có giới hạn thao tác/bytes và semantics riêng; không mặc định mọi job nhập triệu items có thể thay bằng **một** transaction khổng lồ.

## 17. Ví dụ tình huống tổng hợp: nhập 200 sản phẩm

Giả sử một import job cần ghi 200 sản phẩm, mỗi product có một unique PK và payload đã validate.

### 17.1. Chia thành chunks

```text
200 items / 25 = 8 batches
Batch 1..8: 25 requests mỗi batch
```

Với batch 3:

```text
Attempt 1: gửi 25
Response: 20 processed, 5 UnprocessedItems

Attempt 2: chờ 0..100 ms, gửi đúng 5
Response: 3 processed, 2 UnprocessedItems

Attempt 3: chờ 0..200 ms, gửi đúng 2
Response: 2 processed, 0 UnprocessedItems

Kết quả batch 3: completed, 25 processed
Số operations gửi qua mạng = 25 + 5 + 2 = 32
Không gửi lại 20 operations đã hoàn thành ở attempt 1
```

Nếu Attempt 3 hết overall deadline trước khi gửi, batch 3 là `PARTIAL` với 2 requests pending, **không** phải completed.

### 17.2. Một phép đếm chưa đủ cho đối soát

Bất kể callback Java đã thấy `processedCount=25`, nếu một writer khác đồng thời xóa/thay Product#101, trạng thái cuối có thể khác payload import. Tùy policy, job có thể cần so sánh `sourceVersion`/hash hoặc gửi write có condition; khi đó BatchWriteItem không còn phù hợp cho cập nhật có ràng buộc version.

### 17.3. Nếu khách hàng gọi lại endpoint import

Nếu client gửi lại **toàn bộ job** sau timeout, các batches trước có thể đã hoàn thành. Hệ phải:

- Nhận diện cùng `jobId`, không coi mỗi request là import mới.
- Đọc tiến độ đã lưu và danh sách pending/unknown.
- Không tự retry những writes có thể overwrite dữ liệu mới hơn.
- Trả trạng thái job hiện tại hoặc tiếp tục reconciliation theo policy.
- Chỉ báo COMPLETED khi outcome đạt yêu cầu nghiệp vụ.

## 18. Kiểm thử: chứng minh xử lý partial và retry

Không đủ để unit test “mock trả unprocessed rỗng thì hàm thoát”. Cần test nhiều cấp:

| Kịch bản | Cách kiểm thử | Kết quả kỳ vọng |
| --- | --- | --- |
| BatchWrite hoàn tất | Mock/service trả `UnprocessedItems={}` | COMPLETED, không retry |
| BatchWrite partial | 25 writes, 5 unprocessed | Attempt tiếp chỉ chứa đúng 5 writes |
| Partial nhiều vòng | 25 → 5 → 2 → 0 | Không gửi lại 20/3 processed |
| Hết attempt | 25 → 5 lặp đến max | Trả PARTIAL + đủ 5 requests pending |
| BatchGet partial | Keys A–D, D unprocessed | Retry D, không gắn D=NOT_FOUND |
| BatchGet missing | C đã đọc nhưng không có item | C=NOT_FOUND khi kết quả đủ |
| BatchGet order | Response B,A thay vì A,B | Mapper ghép theo PK/SK |
| BatchGet quá 100 keys | 101 keys | Client chia chunks, không gửi request sai |
| BatchWrite quá 25 | 26 WriteRequests | Client chia chunks, không gửi sai |
| Duplicate key trong batch | Hai Put cùng key | Validate trước, không retry validation error |
| Payload vượt giới hạn | Item >400 KB / request >16 MB | Fail validation, không retry vô hạn |
| Provisioned throttle | Hạn chế capacity trên môi trường test được phép | Backoff/jitter, không busy-loop |
| Hot partition | Nhiều writes cùng PK pattern | Thấy unprocessed/latency; rate limiter giảm tải |
| Retry exhaustion | Giới hạn attempts=3 | Không báo COMPLETED |
| Client cancelled | Thread interrupt/worker shutdown | Không mất pending; dừng có kiểm soát |
| Timeout trước response | Chặn response sau khi service đã xử lý | UNKNOWN, không coi toàn bộ request chưa ghi |
| Put ghi đè đồng thời | Writer B cập nhật sau A | Thấy rủi ro retry A; chuyển conditional write nếu cần |
| Delete key tái tạo | Delete A, writer tái tạo, retry Delete | Đánh giá idempotency không an toàn |
| ConsistentRead | Get với consistentRead true | Retry giữ read spec, không đổi sang default vô tình |
| Read result giữa các attempts | Product thay đổi khi retry | Không tuyên bố snapshot multi-item |
| SDK + application retries | SDK tự retry throttling, app retry subset | Tổng attempts/deadline nằm trong budget |
| Recovery sau JVM crash | Lưu pending durably rồi restart worker | Không mất jobs, xử lý idempotent |
| Multi-store workflow | DynamoDB ghi một phần, Redis publish | Không gửi event “completed” sai |

### 18.1. Unit test bắt buộc: retry đúng subset

```text
Given:
  input writes = [A, B, C, D, E]
  attempt1 response unprocessed = [B, E]
  attempt2 response unprocessed = [E]
  attempt3 response unprocessed = []

When:
  writeChunk() chạy

Then:
  request1 = [A, B, C, D, E]
  request2 = [B, E]
  request3 = [E]
  attempts = 3
  completed = true
  A/C/D không được gửi lại ở attempt 2
  B không được gửi lại ở attempt 3
```

Với write không có condition, test này bảo vệ **thuật toán** và giảm retry thừa, nhưng không chứng minh business idempotency trong mọi concurrency scenario.

### 18.2. Unit test bắt buộc: key chưa đọc khác với key không tồn tại

```text
Given:
  Request keys = [A, B, C]
  Attempt1:
     Responses = [Item A]
     UnprocessedKeys = [Key C]
  Attempt2:
     Responses = []
     UnprocessedKeys = []

Then:
  A = FOUND
  B = NOT_FOUND
  C = NOT_FOUND sau khi Attempt2 đã xử lý C
  C không được báo missing ở giữa Attempt1/Attempt2
```

### 18.3. Fault injection và kiểm tra side effects

Trên staging được phép, sử dụng network proxy để chặn response sau khi `BatchWriteItem` đã được DynamoDB xử lý; tạo concurrent update mới trước khi worker retry. Kỳ vọng hệ phát hiện **UNKNOWN** và không cho phép bản ghi cũ overwrite bản ghi mới khi business yêu cầu CAS. Không thực hiện thử nghiệm phá dữ liệu trên bảng production.

## 19. Giám sát và cảnh báo

| Metric ứng dụng | Ý nghĩa | Điều kiện cảnh báo |
| --- | --- | --- |
| `dynamodb_batch_calls_total` | Số API calls được thực hiện | Bùng nổ so với ingress |
| `dynamodb_batch_items_requested` | Số operations/keys đề nghị | Không khớp số nguồn sau chunking |
| `dynamodb_batch_items_processed` | Số operations xác nhận processed từ response | Thấp hơn nhu cầu kéo dài |
| `dynamodb_batch_unprocessed_count` | Số requests còn lại sau mỗi call | Tăng liên tục/hot partition |
| `dynamodb_batch_get_missing_count` | Số keys đã được đọc nhưng không có item | Drift với nguồn sự thật |
| `dynamodb_batch_retry_attempts` | Số retries ở tầng app | Retry storm, vượt budget |
| `dynamodb_sdk_retry_attempts` | Số retries của SDK nếu quan sát được | Chồng nhiều tầng retry |
| `dynamodb_batch_unknown_outcomes` | Timeout/connection error chưa thể xác minh | Cần reconciliation |
| `dynamodb_batch_pending_age` | Thời gian item chờ retry | Vượt SLO của job |
| `dynamodb_batch_deadletter_total` | Lỗi terminal/quarantine | Xu hướng tăng bất thường |
| `dynamodb_batch_latency_p95_p99` | Độ trễ API/processing | Vượt mục tiêu hoặc tăng do throttling |
| `dynamodb_read_write_capacity` | Capacity đã dùng và throttling | Gần giới hạn/partition nóng |
| `dynamodb_inflight_batches` | Số batch gọi đồng thời | Vượt mức quản lý |
| `import_job_completion_ratio` | Batches/items completed theo policy | Job kẹt ở PARTIAL/UNKNOWN |

Các tên ở bảng là **metric logic đề xuất trong ứng dụng**, không phải khẳng định mọi tên đã tồn tại trong CloudWatch. Tránh dùng raw primary key, tenant ID hoặc user ID làm metric labels cardinality cao; log cần bảo vệ PII và AWS credentials.

### 19.1. Một record log hữu ích

```text
jobId=job-42
table=ProductCatalog
batchId=batch-003
attempt=2
requested=5
processed=3
unprocessed=2
elapsedMs=...
throttlingCategory=...
outcome=PARTIAL
nextRetryAt=...
```

Không log toàn bộ item payload, access keys hoặc dữ liệu khách hàng. Ghi ID truy vết phù hợp policy, và tách exception details ra log truy cập hạn chế khi có thông tin nhạy cảm.

## 20. Sai lầm thường gặp

1. **Chỉ kiểm tra HTTP 200 rồi báo success.** Phải đọc `UnprocessedItems`/`UnprocessedKeys`.
2. **Retry toàn bộ batch sau partial response.** Gửi lại các writes đã xử lý không cần thiết và có thể gây overwrite.
3. **Busy loop không backoff.** Làm throttling nặng hơn.
4. **Dùng delay cố định không jitter khi nhiều workers.** Tạo retry đồng pha.
5. **Chỉ có maxAttempts, không có deadline.** Tổng thời gian có thể vượt SLA.
6. **Chỉ có backoff, không có global concurrency control.** Nguồn tải chưa được giải quyết.
7. **Nhầm `UnprocessedKeys` với missing records.** Báo NOT_FOUND khi chưa đọc.
8. **Dựa vào thứ tự BatchGet response.** Có thể map sai key và dữ liệu.
9. **Bỏ cấu hình `ConsistentRead`/`ProjectionExpression` khi retry.** Thay đổi read semantics.
10. **Dùng BatchGet để query GSI.** API chỉ lấy theo primary key được chỉ định.
11. **Cho rằng BatchWriteItem hỗ trợ condition/update.** Nó chỉ chứa Put/Delete theo API.
12. **Nghĩ batch write atomic all-or-nothing.** Partial success là hành vi hợp lệ.
13. **Coi Put cùng payload tuyệt đối idempotent.** Concurrent writer có thể bị ghi đè; downstream side effects có thể lặp.
14. **Coi Delete lặp luôn an toàn.** Key có thể được tạo lại.
15. **Retry mọi timeout như chắc chắn chưa ghi.** Outcome có thể UNKNOWN.
16. **Bỏ qua SDK internal retry.** Ngân sách gọi mạng có thể tăng theo cấp số nhân.
17. **Cho phép duplicate key trong một batch.** Request có thể bị validation error.
18. **Không tính kích thước request/response.** Vượt byte limit hoặc gây partial read.
19. **Không quan sát hot partition/GSI throttling.** Tăng attempts không khắc phục.
20. **Bỏ pending khi JVM crash.** Partial results cần trạng thái durable/recovery.
21. **Publish “ImportDone” trước khi đủ items.** Multi-store workflow không atomic.
22. **Không test partial/missing/unknown riêng biệt.** Happy path không chứng minh tính đúng đắn.

## 21. Bài tập thực hành

**Bối cảnh:** Java service import ProductCatalog vào DynamoDB, giữ đơn hàng trong MongoDB, dùng Redis cache và phát event cho Cassandra/Neo4j projections. Một import có 1.000 sản phẩm; một số ghi có thể bị throttling và một số product bị thay đổi đồng thời bởi dịch vụ khác.

### Bài tập A — Phân loại phản hồi

Cho các phản hồi:

```text
BatchWriteItem:
  input = [A, B, C, D, E]
  unprocessed = [B, E]

BatchGetItem:
  input = [A, B, C, D]
  responses = [Item C, Item A]
  unprocessed = [Key D]
```

Hãy nêu chính xác tập **processed, unprocessed, found, missing**. Cho biết lời gọi tiếp theo gửi những key nào và vì sao không thể ghép response theo index.

### Bài tập B — Cài đặt Java SDK v2

Viết `writeChunk` và `readChunk` cho nhiều bảng:

- Validate giới hạn 25 writes/100 gets và tổng byte payload dự kiến.
- Chia input lớn, phát hiện duplicate primary keys trong batch.
- Retry đúng subset từ response.
- Dùng exponential backoff + full jitter, tổng deadline và bounded concurrency.
- Lưu pending bền vững khi hết attempt.
- Với get, trả `Map<table, Map<CompositeKey, Result>>` thay vì mất tên bảng.
- Phân loại `NOT_FOUND` khác `PENDING` và `UNKNOWN`.
- Không dùng Thread.sleep trên event-loop thread trong async implementation.

### Bài tập C — Idempotency và conflict

Writer A gửi Put bản ghi `PRODUCT#101 version=7`, nhận timeout; writer B cập nhật `version=8`. Giải thích:

1. Retry BatchWrite Put version=7 có rủi ro gì?
2. Vì sao `UnprocessedItems` có response thì khác timeout không response?
3. Nên chuyển sang `PutItem`/`UpdateItem` có condition nào?
4. Operation ID/sourceVersion cần lưu và đối soát ra sao?
5. Khi nào Delete retry cũng không an toàn?

### Bài tập D — Kiểm soát throughput

Có 40 workers, mỗi worker gửi batch 25 writes vào một bảng on-demand. Tỷ lệ UnprocessedItems tăng từ 1% lên 30%. Thiết kế một policy:

```text
maxConcurrentBatches
perTableRateLimit
baseDelayMs
maxDelayMs
maxAttempts
overallDeadline
pendingQueueCapacity
alertThreshold
```

Giải thích vì sao chỉ tăng attempts không cải thiện throughput nếu đang hot partition. Đề xuất metrics để quyết định giảm concurrency hoặc điều chỉnh partition-key design.

### Bài tập E — Tích hợp nhiều kho

Một import ghi thành công 980/1.000 items vào DynamoDB và 20 items còn pending. Java sắp phát event `CatalogImportCompleted` vào Redis Streams.

- Vì sao chưa được phát completed?
- Nếu MongoDB là source of truth, outbox và reconciliation nên nằm ở đâu?
- Nếu worker crash sau ghi 980 items, cần lưu những trạng thái nào?
- Nếu phát event rồi timeout, consumer dùng event ID và version ra sao để không nhân effect?
- Quyết định khi nào chuyển từ PARTIAL sang COMPLETED dựa trên bằng chứng nào?

**Tiêu chí chấm:** Người học không chỉ biết gọi `BatchWriteItem`/`BatchGetItem`, mà phải xử lý đúng **partial response, retry subset, deadline/backoff, NOT_FOUND vs PENDING, idempotency và ranh giới giao dịch liên hệ các store**.

## 22. Checklist trước khi triển khai batch DynamoDB

- [ ] Đã xác định request là `BatchWriteItem` hay `BatchGetItem`, không nhầm với Query/Scan/transaction.
- [ ] Chia requests theo giới hạn số operations/keys và kích thước bytes; validate duplicate primary keys.
- [ ] `BatchWriteItem` chỉ Put/Delete, không giả định hỗ trợ Update/ConditionExpression.
- [ ] `BatchGetItem` đọc theo primary key, không truy vấn GSI.
- [ ] Sau mỗi response, luôn kiểm tra `UnprocessedItems`/`UnprocessedKeys`.
- [ ] Không báo COMPLETED khi còn pending dù HTTP 200.
- [ ] Chỉ retry subset được response xác nhận chưa xử lý; không gửi lại cả input.
- [ ] Với Get, lưu các items trả về qua các attempts và ghép theo PK/SK, không theo thứ tự.
- [ ] Phân biệt NOT_FOUND, PENDING, PARTIAL, UNKNOWN và lỗi terminal.
- [ ] Khi retry Get, giữ `ConsistentRead`/`ProjectionExpression`/các tùy chọn.
- [ ] Có exponential backoff + jitter, attempts budget, elapsed deadline và cancellation.
- [ ] Có global concurrency/rate limiting, tránh hot partition và retry storm.
- [ ] Biết SDK retry strategy có thể đã retry một API call trước khi trả response/exception.
- [ ] Không coi timeout write là bằng chứng không thao tác nào đã được xử lý.
- [ ] Đã quyết định semantics replay/overwriting của Put và Delete dưới concurrent writes.
- [ ] Khi cần CAS/unique condition, chuyển sang PutItem/UpdateItem/TransactWriteItems phù hợp.
- [ ] Lưu `jobId`/`operationId` và pending bền vững để recovery sau crash.
- [ ] Có idempotent downstream consumer/outbox hoặc reconciliation khi tác động nhiều store.
- [ ] Theo dõi partial ratio, unprocessed age, SDK/app retries, consumed capacity, throttling và p95/p99.
- [ ] Không log payload PII, primary keys nhạy cảm hay AWS credentials ở metrics/log không phù hợp.
- [ ] Đã test partial responses nhiều vòng, timeouts, hot keys, lỗi validation, key missing và concurrency.
- [ ] Đã kiểm tra giới hạn/SDK behavior theo region, chế độ bảng và phiên bản thư viện thực tế.

**Tiêu chí hoàn thành:** Khi DynamoDB trả về một batch chưa xử lý hết, Java phải **(1)** giữ nguyên bằng chứng của phần đã xử lý, **(2)** retry đúng `UnprocessedItems` hoặc `UnprocessedKeys` với backoff/jitter và deadline, **(3)** phân biệt key chưa đọc với item không tồn tại, **(4)** không làm hỏng dữ liệu khi Put/Delete được gửi lại sau timeout hoặc concurrent update, và **(5)** lưu trạng thái PARTIAL/UNKNOWN để phục hồi thay vì báo thành công giả. Một batch được gọi thành công chỉ là bước đầu; **tính đúng đắn là kết quả của việc theo dõi từng thao tác, ngân sách retry và ranh giới nghiệp vụ rõ ràng**.

