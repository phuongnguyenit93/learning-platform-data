# Phân biệt thao tác thất bại với thao tác chưa biết đã hoàn tất hay chưa

## 1. Khi timeout xảy ra, một câu trả lời “thất bại” có thể là sai

Một ứng dụng Java nhận yêu cầu `POST /shipments/S-101/deliver` để xác nhận giao một kiện hàng. Nó gửi lệnh cập nhật tới cơ sở dữ liệu, chờ phản hồi rồi gặp `SocketTimeoutException`. Controller trả `500` và ghi log “giao hàng thất bại”. Nhân viên thử lại, hệ thống tạo thêm một bản ghi thưởng hoặc phát hai sự kiện hoàn tất.

Điều gì đã xảy ra? Có thể database **đã thực hiện và commit** thao tác nhưng gói phản hồi từ server về Java bị mất. Từ phía client, một timeout chỉ cho biết **chưa nhận được kết quả xác nhận trong thời hạn**, chứ không chứng minh server chưa làm gì.

Đó là chủ đề trung tâm của bài **“Phân biệt thao tác thất bại với thao tác chưa biết đã hoàn tất hay chưa”** trong chương **Xử lý lỗi**, thuộc module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Khi ứng dụng Java đọc/ghi với **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column) và **Neo4j** (graph), cách driver trả exception, mức xác nhận ghi, giao dịch, replication và khả năng retry là khác nhau. Nhưng nguyên tắc nghiệp vụ giống nhau:

> **Không đồng nhất việc không nhận được phản hồi với việc thao tác không được thực hiện.**

Bài học hướng tới khả năng:

- Phân biệt **thành công đã xác nhận**, **thất bại có căn cứ** và **kết quả chưa xác định**.
- Đặt ranh giới chính xác giữa lỗi validation, xung đột nghiệp vụ, sự cố giao tiếp, timeout khi ghi và lỗi khi commit.
- Thiết kế `operationId`/`idempotencyKey`, biên nhận, cơ chế tra cứu/đối soát và retry an toàn.
- Chuyển ngữ nghĩa lỗi MongoDB, Redis, Cassandra, Neo4j thành hợp đồng Java dễ sử dụng mà không đánh mất thông tin quan trọng.
- Kiểm thử các thời điểm lỗi trước/sau commit, replication lag và failover bằng kết quả nghiệp vụ, không chỉ số lần HTTP trả 200.

## 2. Ba kết quả phải được diễn đạt riêng

Với một thao tác **có tác dụng phụ** như đặt hàng, trừ tồn, tăng điểm, đổi trạng thái hoặc phát một thông báo, nên phân biệt ít nhất ba kết quả:

| Kết quả | Ý nghĩa | Bằng chứng phù hợp | Hành động ứng dụng |
| --- | --- | --- | --- |
| **Đã xác nhận hoàn tất** (*confirmed applied*) | Thao tác đã hoàn tất theo ranh giới commit và mức bảo đảm đã công bố | Biên nhận từ nguồn có thẩm quyền, record kết quả đã commit | Trả kết quả thành công, giữ version/operationId |
| **Đã xác nhận không thực hiện** (*definite not applied/rejected*) | Có căn cứ rằng hiệu ứng được hỏi không được áp dụng | Validation từ chối trước khi gửi; điều kiện ghi bị từ chối dứt khoát trong phạm vi đã nêu | Thông báo lỗi tương ứng hoặc cho người dùng sửa đầu vào |
| **Chưa rõ đã hoàn tất chưa** (*indeterminate/unknown outcome*) | Request có thể đã được server xử lý nhưng client thiếu bằng chứng cuối cùng | Mất kết nối sau khi gửi, timeout lúc commit hoặc response bị thất lạc | Tra cứu theo mã thao tác, chờ/đối soát hoặc retry **cùng ý định** an toàn |

Phân loại này theo **hiệu ứng nghiệp vụ quan sát được**, không chỉ theo HTTP status, kiểu exception hay sự tồn tại của bản ghi trong một cache.

Ví dụ một lệnh `UPDATE` có điều kiện trả `matchedCount=0`. Điều đó xác nhận **lệnh vừa xét không match điều kiện** theo kết quả server. Nhưng nếu đây là lần thử lại của một yêu cầu trước đã commit và tăng phiên bản, `matchedCount=0` không đủ để kết luận **ý định nghiệp vụ ban đầu chưa từng thành công**. Cần kiểm tra `operationId` hoặc biên nhận trước đó.

Tương tự, lỗi `duplicate key` có thể là một **conflict thực sự** hoặc dấu hiệu cùng yêu cầu đã được ghi thành công ở lần gọi trước. Không chuyển mọi duplicate key thành “ghi thất bại” mà không kiểm tra ý nghĩa của khóa.

### 2.1. Thất bại vận chuyển khác thất bại nghiệp vụ

Một request có hai câu hỏi độc lập:

1. **Việc giao tiếp có thành công không?** Client có nhận được phản hồi trong hạn hay không?
2. **Hiệu ứng có được commit không?** Nguồn có thẩm quyền đã ghi thay đổi hay chưa?

Các kết hợp thường gặp:

| Phản hồi mạng | Hiệu ứng ở nguồn | Kết luận của client nếu không có bằng chứng bổ sung |
| --- | --- | --- |
| Nhận xác nhận commit hợp lệ | Đã commit theo chính sách | Thành công đã xác nhận |
| Nhận thông báo từ chối xác định | Không áp dụng hiệu ứng đang xét | Thất bại có căn cứ |
| Timeout/mất kết nối | Chưa được thực hiện | **Chưa xác định** từ phía client |
| Timeout/mất kết nối | Đã thực hiện và commit | **Chưa xác định** từ phía client |
| Nhận phản hồi “đã nhận xử lý” | Công việc vẫn đang chạy | **Chưa hoàn tất**, không được gọi đã commit |

Bảng trên làm rõ tại sao một giá trị `false` hoặc `Optional.empty()` không thể diễn đạt đầy đủ kết quả của một lệnh ghi.

## 3. Timeline: phản hồi bị mất sau khi server commit

```mermaid
sequenceDiagram
    participant C as Java client
    participant S as Database server
    participant L as Durable operation log
    C->>S: Deliver shipment (operationId=OP-101)
    S->>L: Commit effect + operation receipt
    L-->>S: Committed
    S--xC: Success response lost by network
    Note over C: Deadline exceeded; outcome UNKNOWN
    C->>S: Look up OP-101 through authoritative path
    S-->>C: APPLIED (receipt/version)
    Note over C: Return prior result; do not apply twice
```

Một lần timeout có thể xuất hiện ở nhiều điểm khác nhau:

- **Trước khi gửi:** validation hoặc client không thể xây request. Nếu có bằng chứng chắc chắn chưa có request nào được gửi hoặc thực hiện, đây có thể là một thất bại xác định.
- **Trong lúc gửi:** socket đứt hoặc có lỗi ghi stream; client không chắc server nhận đủ bytes hay chưa.
- **Trong khi server thực thi:** client hết deadline, server vẫn có thể tiếp tục tới commit.
- **Trong lúc commit:** một replica, journal hoặc coordinator phản hồi chậm; trạng thái ghi tại các thành viên có thể khác nhau.
- **Sau commit, trước khi client nhận ACK:** thao tác đã hoàn thành nhưng xác nhận bị thất lạc.
- **Sau khi đã ACK ở một mức bảo đảm nhất định:** failover có thể ảnh hưởng độ bền nếu cấu hình không bảo vệ được ghi theo failure model; đây là vấn đề độ bền/khôi phục **khác** với việc ACK bị thất lạc.

Không thể chỉ dựa trên thời điểm client đo timeout để biết lỗi nằm ở bước nào. Các log server, trace và biên nhận có thể giúp đối soát, nhưng với quyết định nghiệp vụ nên có **cơ chế tra cứu được thiết kế từ trước**.

## 4. Bảng phân loại lỗi tại ranh giới repository

Tầng truy cập dữ liệu cần phân loại exception của driver theo ý nghĩa được cam kết, thay vì lan toàn bộ exception thô ra controller hoặc gộp tất cả vào `RuntimeException`.

| Nhóm tình huống | Có thể xác định hiệu ứng không? | Cách biểu diễn đề xuất |
| --- | --- | --- |
| Dữ liệu bị từ chối trước khi gửi | Chưa áp dụng, với điều kiện thực sự chưa có lần gửi nào | `INVALID_INPUT` |
| Không có quyền hoặc quy tắc nghiệp vụ từ chối dứt khoát | Không áp dụng hiệu ứng được hỏi theo phạm vi xác minh | `REJECTED` / `FORBIDDEN` |
| Condition/CAS/LWT trả kết quả không thỏa | Lệnh kiểm tra không áp dụng cập nhật mới | `CONFLICT`; nhưng phải đối chiếu với requestId nếu đang retry |
| Database trả kết quả commit hợp lệ | Đã áp dụng theo mức ACK đã công bố | `APPLIED` kèm receipt/version |
| Timeout sau khi gửi lệnh | Không xác định | `UNKNOWN_OUTCOME` |
| Mất kết nối trong commit hoặc response | Không xác định | `UNKNOWN_OUTCOME` |
| Failover ở coordinator/writer | Phụ thuộc thời điểm lệnh | Nếu không có bằng chứng, `UNKNOWN_OUTCOME` |
| Lỗi batch/pipeline với kết quả từng lệnh | Có thể **một phần** đã áp dụng | Kết quả cho từng mục hoặc trạng thái `PARTIAL/UNKNOWN` |
| Lỗi khi đọc trạng thái đối soát | **Không thể xác minh**, không chứng minh không có dữ liệu | `RECONCILIATION_UNAVAILABLE` |
| Response `202 Accepted` cho công việc async | Yêu cầu được nhận, chưa hoàn tất | `PENDING` kèm operationId |

Lưu ý: `UNAVAILABLE` trước khi gửi và `UNAVAILABLE` sau khi gửi có thể có ý nghĩa khác nhau về hiệu ứng. Không chọn kết luận chỉ bằng **tên mã lỗi** nếu driver hoặc hệ thống mạng chưa cung cấp bằng chứng chắc chắn thao tác không đến server.

### 4.1. Phân loại theo ý định, không theo mỗi lần gọi driver

Giả sử `operationId=OP-101` đã commit ở lần gọi đầu, nhưng client không nhận ACK. Lần hai gọi lại một `UPDATE ... IF version=7` khi phiên bản đã là 8, server trả `condition not met`.

- **Lệnh thử lại lần hai:** không cập nhật.
- **Ý định nghiệp vụ OP-101:** có thể **đã thành công**.
- **Quyết định đúng:** kiểm tra receipt hoặc trạng thái của OP-101; không trả “giao hàng thất bại” chỉ vì lệnh hai không match.

Phân biệt này quan trọng hơn việc chọn `409` hay `500` cho HTTP.

## 5. Hợp đồng Java biểu diễn ba nhánh kết quả

Một kiểu trả về có cấu trúc giúp application service **không bỏ quên trạng thái chưa rõ**.

```java
import java.time.Instant;

record OperationId(String value) {}
record ShipmentId(String value) {}
record DeliveryCommand(
    OperationId operationId,
    ShipmentId shipmentId,
    long expectedVersion
) {}

record CommitReceipt(
    OperationId operationId,
    ShipmentId shipmentId,
    long committedVersion,
    Instant committedAt
) {}

enum RejectReason {
    INVALID_INPUT, FORBIDDEN, CONFLICT, NOT_FOUND
}

sealed interface DeliveryOutcome
    permits Applied, Rejected, Indeterminate {}

record Applied(CommitReceipt receipt)
    implements DeliveryOutcome {}

record Rejected(
    OperationId operationId,
    RejectReason reason,
    String publicMessage
) implements DeliveryOutcome {}

record Indeterminate(
    OperationId operationId,
    String statusLocation
) implements DeliveryOutcome {}

interface DeliveryCommandStore {
    // Chỉ trả Applied khi có biên nhận ở nguồn có thẩm quyền.
    // Phải có cơ chế chống lặp với cùng operationId.
    DeliveryOutcome deliver(DeliveryCommand command);

    // Tra cứu tại nguồn đủ nhất quán; không dùng cache trễ
    // để kết luận operationId chưa từng được commit.
    DeliveryOutcome inspect(OperationId operationId);
}
```

**Điểm quan trọng về `inspect`:** trạng thái không được tìm thấy ở một bản sao chậm cập nhật **không** cho phép tự tạo `Rejected(NOT_FOUND)` cho ý định gốc. Nếu chưa có cách chứng minh request không được xử lý, `inspect` nên trả `Indeterminate` hoặc một kết quả tra cứu “chưa có bằng chứng” được diễn đạt riêng. Trong hệ thực, có thể dùng model trạng thái phong phú hơn: `ACCEPTED`, `RUNNING`, `APPLIED`, `REJECTED`, `INDETERMINATE`.

Một application service minh họa:

```java
final class DeliveryService {
    private final DeliveryCommandStore store;

    DeliveryService(DeliveryCommandStore store) {
        this.store = store;
    }

    DeliveryOutcome confirm(DeliveryCommand command) {
        // Tầng ứng dụng phải kiểm tra quyền và input trước khi gửi.
        DeliveryOutcome result = store.deliver(command);

        if (result instanceof Indeterminate) {
            // Không tự trả thành công, cũng không kết luận thất bại.
            // Caller có thể kiểm tra lại bằng operationId.
            return store.inspect(command.operationId());
        }
        return result;
    }
}
```

Mẫu này chỉ minh họa **hợp đồng ba kết quả**, chưa có cơ chế idempotency bên trong adapter, timeout, deadline và circuit breaker. Không nên để `inspect` chờ vô hạn trong HTTP request; nếu chưa xác minh được, vẫn trả một trạng thái pending/unknown có đường đối soát sau đó.

### 5.1. Không biến mọi exception thành một nhánh kết quả tùy tiện

Cách làm sai:

```java
try {
    repository.save(shipment);
    return true;
} catch (Exception ex) {
    return false; // Có thể thao tác đã commit trước khi ACK thất lạc.
}
```

Cũng không nên bắt mọi lỗi và luôn gọi là `UNKNOWN`: lỗi validation ở phía ứng dụng, dữ liệu không có quyền hoặc thiếu tham số bắt buộc là những nhánh có thể được xác định trước khi gửi.

Tầng adapter nên nắm rõ **điểm đã gửi yêu cầu**, mã lỗi cụ thể, trạng thái transaction và hợp đồng của driver. Những gì chưa thể biết phải giữ ở nhánh `Indeterminate`; những gì đã được chứng minh là bị từ chối phải giữ riêng để caller không retry vô hạn.

## 6. Idempotency key: dùng lại cùng ý định, không tạo ý định mới

Khi người dùng bấm “Xác nhận giao hàng”, cần có một định danh ổn định cho **ý định** đó. Trong API HTTP, một ví dụ là:

```text
POST /shipments/S-101/deliver
Idempotency-Key: deliv-9d8c7b...
Content-Type: application/json

{"expectedVersion": 7, "proofId": "P-101"}
```

Nếu response bị mất, client **gửi lại cùng key và cùng payload**, không sinh key mới cho mỗi attempt. Server dùng key để nhận biết thao tác trước đó và trả lại kết quả đã được commit hoặc tiếp tục đối soát.

Một idempotency key hiệu quả cần:

- **Phạm vi rõ ràng:** ví dụ theo tenant, người dùng hoặc loại command; tránh xung đột giữa hai bên.
- **Không thể thay đổi payload ngầm:** cùng key nhưng body khác phải bị từ chối hoặc được xử lý theo hợp đồng lỗi rõ ràng.
- **Ràng buộc unique/atomic:** hai request đồng thời với cùng key không tạo hai hiệu ứng.
- **Biên nhận đủ thông tin:** ghi `operationId`, `requestHash`, trạng thái, phiên bản kết quả và thời điểm commit.
- **Chính sách lưu giữ:** receipt phải tồn tại ít nhất trong cửa sổ client có thể retry/đối soát; với tác dụng nghiệp vụ lâu dài có thể cần giữ lâu hơn.
- **Nguồn có thẩm quyền:** receipt và hiệu ứng phải có đường phục hồi phù hợp; key chỉ nằm trong cache có thể bị evict là chưa đủ.
- **Hỗ trợ đối soát:** khi timeout, caller phải hỏi được trạng thái của chính operationId mà không cần đoán.

### 6.1. Điểm nguyên tử quan trọng nhất

Nếu lưu `operationId đã xử lý` và thay đổi nghiệp vụ trong **hai lệnh độc lập**, vẫn có cửa sổ lỗi:

```text
1. Ghi marker "OP-101 done"
2. Process crash
3. Chưa cập nhật trạng thái shipment
```

Khi client retry, marker nói đã xong trong khi hiệu ứng chính chưa xảy ra. Đảo thứ tự cũng có thể lỗi:

```text
1. Cập nhật trạng thái shipment
2. Process crash
3. Chưa kịp lưu marker OP-101
```

Lần retry có thể lặp hiệu ứng. Vì thế, với một commit cần đúng một lần về mặt nghiệp vụ, **ghi hiệu ứng và biên nhận/idempotency marker trong cùng ranh giới nguyên tử**, hoặc dùng một protocol/workflow có trạng thái và đối soát rõ ràng nếu không thể thực hiện nguyên tử.

Đây là yêu cầu về **thiết kế dữ liệu và giao dịch**, không phải chỉ thêm một UUID vào HTTP header.

### 6.2. Khi nào một upsert tự nhiên đã đủ lặp an toàn?

Có những thao tác **idempotent theo dữ liệu**. Ví dụ: ghi lại cùng một giá trị cho cùng khóa, không cập nhật `updatedAt` theo thời điểm request và không phát side effect bổ sung, thường dễ lặp an toàn hơn `INCR` hay “cộng thêm một lượt giao”.

Nhưng cần kiểm tra chi tiết:

- `SET status=DELIVERED` có thể idempotent về giá trị cuối, nhưng **mỗi attempt phát thêm email** không idempotent.
- `INSERT` cùng partition và primary key trong Cassandra có thể hội tụ về cùng một hàng, nhưng timestamp, TTL và event phát ra có thể thay đổi.
- `MERGE` trong Neo4j có thể tránh tạo lại một node theo khóa có uniqueness constraint, nhưng phần `ON MATCH` hoặc tác dụng bên ngoài có thể vẫn được thực thi nhiều lần.
- `upsert` ở MongoDB có thể tạo một document duy nhất theo unique key, nhưng hai cập nhật phụ thuộc dữ liệu khác cần transaction hoặc điều kiện thích hợp.
- `SET NX` trong Redis giúp một key chỉ được tạo khi chưa tồn tại, nhưng chưa khiến một lần chuyển khoản ngoài Redis trở nên nguyên tử.

**Idempotent theo một field** không đồng nghĩa **exactly-once của toàn bộ workflow**.

## 7. HTTP và API: “chưa rõ” không được hiển thị như “thất bại”

Một hợp đồng API có thể tách:

| API outcome | HTTP minh họa | Ý nghĩa cho client |
| --- | --- | --- |
| Đã commit và có receipt | `200 OK` hoặc `201 Created` theo loại thao tác | Không cần gửi lại ý định |
| Đã nhận xử lý bất đồng bộ | `202 Accepted` | Có `operationId` để kiểm tra; **chưa** tuyên bố hoàn tất |
| Input sai chắc chắn, chưa thực thi | `400 Bad Request` hoặc `422` theo hợp đồng | Sửa input, không tự retry |
| Xung đột xác định | `409 Conflict` | Có thể yêu cầu đọc lại dữ liệu; kiểm tra duplicate operation |
| Tài nguyên không tồn tại theo nguồn có thẩm quyền | `404 Not Found` theo phạm vi | Không đồng nghĩa một thao tác ghi trước đó chưa commit |
| Không sẵn sàng/timeout ở gateway | `503` hoặc `504` theo tầng gây lỗi | **Không** ngầm suy rằng thao tác có side effect chưa xảy ra |
| Không xác minh được kết quả đã gửi | `202` với trạng thái `UNKNOWN/PENDING`, hoặc lỗi có operationId | Phải có cách tra cứu/đối soát; không tạo ý định mới |

`202 Accepted` thường dành cho yêu cầu được hệ thống nhận và theo dõi xử lý bất đồng bộ. Nếu request **chưa được hệ thống nhận** và server không có biên nhận/trạng thái lưu bền, không được tự nói “accepted” chỉ để che một timeout. Một thiết kế khác có thể trả `503/504` kèm `operationId` và chỉ dẫn kiểm tra; điều quan trọng là **ngữ nghĩa và khả năng đối soát**, không phải cố ép một status code duy nhất.

Ví dụ phản hồi của một API thực sự quản lý operation status:

```json
{
  "operationId": "OP-101",
  "state": "PENDING_VERIFICATION",
  "statusUrl": "/operations/OP-101",
  "retryAfterSeconds": 2
}
```

Endpoint `GET /operations/OP-101` phải được xác thực và chỉ trả trạng thái thuộc tenant/user có quyền. Nó nên tra cứu từ nguồn và đường đọc có mức nhất quán phù hợp, không dựa vào một projection có thể chậm để kết luận `FAILED`. Sau khi đã biết commit, phản hồi có thể bao gồm `committedVersion`, `resultId` và kết quả nghiệp vụ đã lưu.

## 8. MongoDB: write concern timeout, retryable writes và unknown commit

MongoDB driver cung cấp nhiều tín hiệu khác nhau:

- Kết quả `insertOne`/`updateOne` thành công dưới **write concern được áp dụng** cho biết điều kiện xác nhận đã được thỏa mãn ở mức đó.
- `MongoWriteException` với lỗi server cụ thể có thể cho biết lệnh bị từ chối (ví dụ validation/unique constraint), nhưng phải xét **ngữ nghĩa của key** và khả năng request cũ đã thành công.
- **Write concern error/timeout** có thể xảy ra khi thao tác đã được primary áp dụng nhưng mức xác nhận replica/journal yêu cầu chưa được thỏa trong thời gian chờ. **Không suy rằng thao tác chưa diễn ra**.
- Lỗi socket, mất kết nối hoặc timeout sau khi gửi có thể khiến kết quả chưa rõ.
- Trong transaction, một **commit bị timeout/mất phản hồi** có thể để lại tình trạng chưa biết giao dịch đã commit hay chưa. Driver/spec có các error labels liên quan đến retry/unknown commit result tùy tình huống; phải dùng cơ chế driver đề xuất và giới hạn retry phù hợp.
- Trong batch/bulk write, có thể có kết quả từng mục, thao tác đã áp dụng một phần và lỗi cho mục khác. Đừng chỉ nhìn một exception để coi toàn bộ batch rollback.

### 8.1. Ví dụ Java: cập nhật có điều kiện không phải biên nhận idempotency hoàn chỉnh

```java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

final class MongoShipmentStatusAdapter {
    private final MongoCollection<Document> shipments;

    MongoShipmentStatusAdapter(MongoClient client) {
        this.shipments = client.getDatabase("shipping")
            .getCollection("shipments")
            .withWriteConcern(WriteConcern.MAJORITY);
    }

    boolean tryAdvance(String shipmentId, long expectedVersion) {
        UpdateResult result = shipments.updateOne(
            and(eq("_id", shipmentId), eq("version", expectedVersion)),
            combine(
                set("status", "delivered"),
                inc("version", 1)
            )
        );
        return result.getMatchedCount() == 1;
    }
}
```

Trong ví dụ này:

1. **Thành công và match** cho biết điều kiện cập nhật theo phiên bản đã được thỏa; vẫn phải hiểu mức write concern và dữ liệu đã lưu.
2. **Match bằng 0** xác nhận lệnh này không đổi document nào. Nhưng nếu đây là lần retry sau khi request trước đã tăng version, kết quả `0` **không chứng minh ý định gốc bị thất bại**.
3. **Mất kết nối/timeout:** không thể trả `false` để biểu diễn “chưa ghi”.
4. Cập nhật `status` còn phải kiểm tra quy tắc chuyển trạng thái nghiệp vụ, quyền và kiểu dữ liệu.

Để có khả năng retry nguyên vẹn, có thể đưa `operationId` vào mô hình chứng cứ và lưu receipt với hiệu ứng trong **cùng giao dịch** (khi dùng nhiều document được hỗ trợ), hoặc thiết kế một aggregate trong cùng document với điều kiện cập nhật phù hợp. Một field `lastOperationId` duy nhất cũng không phải chiến lược đầy đủ nếu nhiều operation tiếp theo có thể ghi đè nó trong lúc request cũ được retry; cần chính sách lưu giữ các operation và tra cứu lâu dài.

### 8.2. Driver retry không thay thế idempotency ở domain

`retryWrites=true` của MongoDB hỗ trợ một số thao tác đủ điều kiện trong điều kiện driver/deployment tương ứng. Nó không tự tạo `operationId` cho cả quy trình `đặt đơn → trừ tồn → gửi email` và không đảm bảo side effect ngoài database được thực hiện đúng một lần.

Với transaction, error label như `UnknownTransactionCommitResult` có thể chỉ ra cần xử lý kết quả commit chưa chắc chắn. Nếu driver hỗ trợ retry commit theo hợp đồng, cần áp dụng trong deadline thích hợp; sau đó vẫn có thể phải đối soát tại nguồn có thẩm quyền. Không tự bắt một lỗi commit rồi khởi động lại cả **body của workflow không idempotent** mà không có biên nhận.

### 8.3. Đừng kết luận không ghi vì secondary chưa thấy dữ liệu

Một lần đọc `secondaryPreferred` ngay sau timeout trả rỗng có thể chỉ do replica lag. Để xác nhận kết quả, cần tra cứu theo `operationId` bằng read policy đủ điều kiện, hiểu read concern/session và mức write concern của lần ghi. Thậm chí đọc không thấy ngay tại một nguồn nhất định cũng phải được diễn giải trong phạm vi evidence: có thể request vẫn đang chạy, đang trong transaction hoặc chưa tới mốc commit.

## 9. Redis: OK bị mất, thao tác không idempotent và failover

Redis làm rõ vấn đề vì các lệnh như `INCRBY`, `LPUSH` hoặc `XADD` tạo hiệu ứng khác nhau khi lặp lại.

```text
INCRBY shipment:delivered-count 1
  -> Server thực hiện tăng counter
  -> Mất ACK
  -> Java retry INCRBY 1
  -> Counter tăng thêm lần thứ hai
```

Không thể sửa bằng cách “retry nhanh hơn” hay chỉ dùng `MULTI/EXEC`. Transaction Redis cung cấp những bảo đảm nguyên tử theo mô hình Redis, nhưng không có rollback kiểu SQL cho mọi lỗi lúc thực thi; khi client mất phản hồi `EXEC`, nó có thể không biết transaction đã chạy hay chưa. Pipeline cũng có thể có kết quả từng lệnh không đầy đủ khi kết nối bị ngắt.

### 9.1. Lua script: idempotent trong một lần thực thi Redis

Một mẫu **minh họa** là ghi kết quả theo mã yêu cầu cùng với thay đổi counter trong một Lua script:

```lua
-- KEYS[1] = counter, KEYS[2] = operation receipt
-- ARGV[1] = increment amount, already validated positive
local old = redis.call('GET', KEYS[2])
if old then
    return old
end

local total = redis.call('INCRBY', KEYS[1], tonumber(ARGV[1]))
redis.call('SET', KEYS[2], tostring(total))
return tostring(total)
```

Trong cùng một Redis instance, lệnh Lua được thực thi nguyên tử theo mô hình xử lý của Redis. Nếu client retry **cùng mã thao tác**, script sẽ tìm receipt thay vì tăng counter lần nữa, **miễn là receipt còn tồn tại trong cùng trạng thái dữ liệu có thẩm quyền**.

Điều kiện thực tế:

- Trong **Redis Cluster**, các key liên quan phải thỏa ràng buộc cùng hash slot, ví dụ `counter:{tenant-101}` và `receipt:{tenant-101}:OP-101` khi cần script truy cập cả hai.
- Kịch bản này giả định toàn bộ hiệu ứng nằm trong Redis và `ARGV[1]` đã được xác thực; nếu còn gọi API thanh toán bên ngoài thì không nguyên tử xuyên hệ thống.
- Lua script không bị các lệnh khác xen vào trong lúc thực thi, nhưng **không tự rollback** những lệnh trước nếu một lệnh sau đó phát sinh lỗi. Cần kiểm tra kiểu dữ liệu và khả năng lỗi trước khi thay đổi state; ví dụ chỉ minh họa luồng thành công.
- Script rút gọn chưa lưu hash của payload. Bản triển khai thật phải phát hiện **cùng operationId nhưng payload khác** và trả conflict, thay vì trả receipt của một yêu cầu không tương đương.
- Receipt phải được giữ đủ lâu; nếu bị `DEL`, TTL hết hạn hoặc eviction nhưng counter vẫn còn, retry có thể tăng thêm lần nữa.
- Lua atomicity **không tự đảm bảo** cả counter và receipt sống sót sau crash/failover nếu persistence/replication không đáp ứng yêu cầu.
- Nếu ACK của script bị mất, phải tra cứu receipt ở nguồn đủ nhất quán trước khi quyết định; một cache miss sau failover không chứng minh lệnh chưa từng chạy.

### 9.2. Sentinel/Cluster chuyển vai trò làm tăng tính bất định

Khi master cũ nhận lệnh rồi mất liên lạc trước khi dữ liệu được replicate sang master mới, một kết quả đã nhìn thấy trước đó có thể không tồn tại sau failover tùy cấu hình Redis. Đó là bài toán **độ bền của ACK** ngoài vấn đề **client có biết ACK hay không**. Cần kiểm tra AOF/RDB, replica ACK, failover và chính sách recovery theo loại dữ liệu.

Không coi `WAIT` hoặc `WAITAOF` (khi sản phẩm/phiên bản hỗ trợ) là cách biến mọi thao tác Redis thành giao dịch exactly-once ở mức nghiệp vụ. Những lệnh đó liên quan tới xác nhận replication/persistence theo ngữ nghĩa riêng; chúng không gắn một request HTTP với side effect của dịch vụ khác.

### 9.3. Redis cache khác nguồn sự thật

Nếu Redis chỉ cache trạng thái đơn hàng, việc không tìm thấy key sau timeout **không có giá trị** để kết luận một lệnh ghi ở MongoDB đã thất bại. Đối soát phải về **nguồn có thẩm quyền**. Ngược lại, nếu Redis là nguồn chính của một thao tác, cần định nghĩa độ bền, TTL, retention và nơi lưu receipt phù hợp; đừng tự coi Redis chỉ là cache trong khi nó là nơi duy nhất biết kết quả.

## 10. Cassandra: số replica ACK khác trạng thái của ý định nghiệp vụ

Cassandra có mô hình coordinator và replication; Java driver gửi statement với **consistency level** như `LOCAL_ONE` hoặc `LOCAL_QUORUM`. Một thao tác ghi timeout có thể đã được một số replica áp dụng nhưng chưa nhận đủ xác nhận theo CL, hoặc đã đáp ứng nhưng response thất lạc.

Một số tình huống cần phân biệt:

| Tình huống | Có thể suy ra điều gì? | Điều không được suy |
| --- | --- | --- |
| `Unavailable` khi coordinator xác định không đủ replica đáp ứng trước khi gửi theo đường hợp lệ | Thao tác này có thể được biết là không thực thi theo thông tin cụ thể từ driver/server | Rằng mọi operation trước đó với cùng ID chưa từng commit |
| `WriteTimeout` | Số phản hồi cần thiết không đến trong thời hạn theo CL | Rằng không replica nào đã nhận/applied mutation |
| `WriteFailure` | Lỗi được báo trong quá trình write | Rằng toàn bộ replica giữ trạng thái cũ |
| Statement trả success tại `LOCAL_QUORUM` | Đủ replica xác nhận theo CL | Mọi replica đã fsync theo mọi cấu hình hoặc mọi DC đã đồng bộ |
| LWT trả `[applied] = false` | Điều kiện CAS của lần thử này không thỏa | Ý định trước chưa từng thành công nếu đây là retry sau ACK thất lạc |
| Batch nhiều thao tác | Kết quả phụ thuộc loại batch, partition và khả năng transaction cụ thể | Giao dịch ACID bất kỳ qua mọi partition và dịch vụ |

Các nhãn lỗi và mức chắc chắn phải được diễn giải theo **phiên bản driver, loại statement, gửi/không gửi và contract cụ thể**, không áp dụng một quy tắc chung rằng exception nào cũng là `UNKNOWN`.

### 10.1. Ví dụ CQL cập nhật có điều kiện

Giả sử `shipment_state` được thiết kế theo `shipment_id` và `version` lưu trong cùng hàng:

```sql
UPDATE shipment_state
SET status_code = ?, version = ?
WHERE shipment_id = ?
IF version = ?;
```

LWT `IF version = ?` giúp server quyết định điều kiện cập nhật theo cơ chế phù hợp. Ứng dụng phải kiểm tra kết quả `[applied]`. Tuy nhiên, nếu lần đầu commit thành công và response mất, retry với expected version cũ có thể nhận `[applied] = false`. Muốn biết operation ban đầu đã thành công, vẫn cần **biên nhận theo operationId** hoặc một cơ chế đối soát đáng tin.

Trong Java, code minh họa:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

final class CassandraConditionalWriter {
    private final CqlSession session;
    private final PreparedStatement update;

    CassandraConditionalWriter(CqlSession session) {
        this.session = session;
        this.update = session.prepare(
            "UPDATE shipment_state "
          + "SET status_code = ?, version = ? "
          + "WHERE shipment_id = ? IF version = ?"
        );
    }

    boolean tryAdvance(String id, long previousVersion) {
        var row = session.execute(update.bind(
            "delivered",
            previousVersion + 1,
            id,
            previousVersion
        )).one();

        if (row == null) {
            throw new IllegalStateException("missing LWT result");
        }
        return row.getBoolean("[applied]");
    }
}
```

Đây là ví dụ về **một lệnh LWT**, không phải hệ thống idempotency hoàn chỉnh. Nếu gọi `execute` bị timeout, **không** nhận `false` từ phương thức này: exception cần được adapter phân loại. Nếu muốn liên kết receipt với cập nhật tại cùng nguồn, hãy kiểm tra mô hình dữ liệu và phạm vi atomicity thực tế; không suy rằng ghi receipt ở một partition khác cùng batch luôn có tính nguyên tử mong muốn.

### 10.2. Tránh counter và TTL trở thành lỗi retry

Cassandra có dữ liệu theo kiểu upsert, nhưng **không phải mọi thao tác đều idempotent**. Với counter, một lần cộng lặp có thể tăng giá trị lần nữa. Với các mutation dùng TTL hoặc write timestamp mới ở mỗi attempt, tác dụng có thể thay đổi dù primary key và giá trị nhìn có vẻ giống nhau.

Khi dùng event ID làm clustering key, lệnh insert lại cùng key có thể giảm việc tạo nhiều hàng, nhưng vẫn phải hiểu quy tắc timestamp/TTL và side effect của các consumer downstream. Một event được phát hai lần bởi ứng dụng vẫn có thể kích hoạt hai email nếu consumer không xử lý lặp an toàn.

## 11. Neo4j: commit chưa rõ và callback giao dịch có thể chạy lại

Neo4j Java Driver hỗ trợ **managed transactions** như `Session.executeWrite(...)`, có thể retry transaction function khi gặp một số lỗi retryable theo khả năng driver. Khi server đã commit nhưng ACK bị mất, ứng dụng vẫn phải xem xét **unknown commit outcome** theo ngữ nghĩa của kết nối và transaction.

Ví dụ Java:

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jDeliveryWriter {
    private final Driver driver;

    Neo4jDeliveryWriter(Driver driver) {
        this.driver = driver;
    }

    void markDelivered(String shipmentId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            session.executeWrite(tx -> {
                tx.run(
                    "MATCH (s:Shipment {id: $id}) "
                  + "SET s.status = 'delivered'",
                    Map.of("id", shipmentId)
                ).consume();
                return null;
            });
        }
    }
}
```

Đây là một thao tác **gán trạng thái** có thể lặp về mặt giá trị của property; code chưa xử lý version, unique constraints, tác dụng ngoài graph hay receipt. Quan trọng hơn, **không làm việc này bên trong callback**:

```java
session.executeWrite(tx -> {
    tx.run("...").consume();
    externalPaymentGateway.charge(); // Sai: callback có thể được chạy lại.
    return null;
});
```

Nếu callback chạy lại sau lỗi tạm thời, side effect ngoài Neo4j có thể phát sinh hai lần. Hãy ghi sự kiện/outbox hoặc operation status trong **cùng transaction Neo4j** nếu nó là nguồn có thẩm quyền, rồi phát tác dụng ngoài qua workflow có idempotency riêng.

Với ý định như “tạo một relationship chỉ một lần”, có thể dùng mô hình định danh nghiệp vụ cùng ràng buộc tính duy nhất và kiểm tra transaction. `MERGE` hữu ích nhưng không thay thế mọi unique constraint hoặc mọi điều kiện ghi khi có cạnh tranh.

### 11.1. Bookmark không phải biên nhận commit của dịch vụ khác

Bookmark/causal context của Neo4j giúp tổ chức quan sát giao dịch theo khả năng cluster và driver. Nhưng một bookmark Neo4j không chứng minh event từ MongoDB đã được relay sang Neo4j và không làm một lần gọi HTTP ngoài database trở thành nguyên tử cùng transaction.

Với projection cập nhật từ nguồn khác, “không thấy relationship mới” có thể là do lag; không dùng kết quả rỗng làm bằng chứng thao tác ở nguồn đã thất bại.


## 12. Nhiều kho: một bước thành công chưa đủ cho cả workflow

Một quy trình Java có thể làm các việc:

```text
1. MongoDB: ghi trạng thái shipment = delivered
2. Cassandra: thêm sự kiện giao hàng
3. Redis: làm mới cache
4. Neo4j: cập nhật graph tuyến đường
5. Payment service: giải ngân cho đối tác
```

Nếu bước 1 đã commit nhưng bước 2 timeout, ta không thể tuyên bố mọi bước đã thành công. Nếu bước 2 đã ghi nhưng ACK mất, tạo một event ID mới cho lần retry có thể làm trùng sự kiện. Nếu payment thành công rồi ứng dụng crash trước khi lưu kết quả, một lần gọi payment khác có thể chuyển tiền hai lần.

Cần đặt mốc của workflow:

| Mốc | Ý nghĩa | Bằng chứng |
| --- | --- | --- |
| `ACCEPTED` | Hệ thống nhận yêu cầu để xử lý | Durable command/operation record |
| `SOURCE_COMMITTED` | Thay đổi tại nguồn có thẩm quyền đã commit | Receipt và committed version |
| `EVENT_PUBLISHED` | Event được broker/transport nhận theo mức cam kết | Outbox/broker acknowledgment |
| `PROJECTION_APPLIED` | Bản sao Cassandra/Neo4j/Redis đã xử lý | Consumer checkpoint và eventId |
| `EXTERNAL_EFFECT_CONFIRMED` | Bên ngoài đã xác nhận tác dụng | Biên nhận hoặc status lookup theo key |
| `COMPLETED` | Những điều kiện nghiệp vụ bắt buộc đã hoàn tất | Workflow state và chứng cứ từng bước |

Một màn hình có thể công bố “đã giao hàng” tại mốc `SOURCE_COMMITTED`, dù projection chưa bắt kịp; một workflow tính thưởng có thể cần cả `EXTERNAL_EFFECT_CONFIRMED`. Phải viết rõ điều kiện thay vì để HTTP 200 được hiểu theo nhiều cách.

### 12.1. Outbox và consumer idempotent

Nếu nguồn có thẩm quyền hỗ trợ transaction, lưu thay đổi nghiệp vụ và bản ghi outbox **trong cùng ranh giới nguyên tử**:

```mermaid
flowchart TB
    API[Java business command] --> TX[Atomic state and outbox write]
    TX --> DB[(Authoritative store)]
    DB --> RELAY[Outbox relay]
    RELAY --> BUS[Durable event transport]
    BUS --> C[(Cassandra history)]
    BUS --> N[(Neo4j projection)]
    BUS --> R[(Redis cache invalidation)]
    C --> CHECK[Checkpoint and reconciliation]
    N --> CHECK
    R --> CHECK
```

Outbox giảm nguy cơ nguồn đã commit nhưng ứng dụng crash trước khi công bố event. Tuy nhiên, relay có thể gửi lại bản tin khi đã publish nhưng chưa đánh dấu được trong outbox. Vì vậy consumer phải xử lý lặp an toàn theo `eventId`, chỉ áp dụng version mới hơn khi cần và lưu checkpoint phù hợp.

Outbox **không** làm một lời gọi thanh toán ngoài MongoDB hoặc Neo4j trở thành một phần của transaction. Tác dụng bên ngoài cần idempotency của hệ thống đích và quy trình đối soát theo operation ID.

### 12.2. Saga và bù trừ cũng có kết quả chưa xác định

Khi không có transaction xuyên các dịch vụ, có thể dùng saga để quản lý các bước và hành động bù. Ví dụ đã giữ tồn kho nhưng thu tiền bị từ chối thì cần hủy giữ tồn.

Hủy giữ tồn là **một thao tác mới**, có thể timeout hoặc kết quả không rõ. Không được coi “đã gửi yêu cầu hủy” là “đã bù trừ xong”; phải có receipt và cách đối soát. Lưu cả lịch sử thao tác gốc và thao tác bù để kiểm toán.

## 13. Retry đúng: giữ nguyên ý định và giới hạn tải

Một retry chỉ hợp lý khi:

1. Lỗi thuộc nhóm có thể thử lại theo driver và hợp đồng.
2. Thao tác là read-only hoặc có cách thực hiện lặp an toàn theo `operationId`.
3. Còn **deadline tổng** và số lần thử cho phép.
4. Có backoff, jitter và giới hạn đồng thời để tránh retry storm.
5. Mọi fallback vẫn đảm bảo quyền truy cập, mức nhất quán và tính đúng nghiệp vụ.

Thuật toán ứng dụng minh họa:

```text
Given command, stable operationId, deadline, retryBudget:

1. Validate and authorize.
2. Execute using the SAME operationId.
3. If APPLIED with authoritative receipt: return success.
4. If definite REJECTED: return business rejection.
5. If UNKNOWN: inspect SAME operationId.
6. If inspection yields APPLIED: return previous receipt.
7. If inspection proves REJECTED: return rejection.
8. If still UNKNOWN and safe/time remains: retry same command
   using bounded backoff with jitter.
9. On deadline: return UNKNOWN/PENDING with status URL;
   retain the operation for durable reconciliation if supported.
```

Không phải mọi lệnh chưa rõ đều có thể retry. Nếu `INCRBY` làm tăng điểm nhưng không có idempotency marker hoặc rollback, thử lại có nguy cơ nhân đôi hiệu ứng. Khi không thể chứng minh retry an toàn, **ưu tiên đối soát và báo chưa xác định**.

### 13.1. Cấu hình retry không tự làm thao tác an toàn

```java
import java.time.Duration;

record RetryPolicy(
    int maxAttempts,
    Duration initialBackoff,
    Duration deadline
) {
    RetryPolicy {
        if (maxAttempts < 1) throw new IllegalArgumentException("attempts");
        if (initialBackoff.isNegative() || deadline.isNegative()) {
            throw new IllegalArgumentException("duration");
        }
    }
}

final class OutcomeDecisions {
    static boolean terminal(DeliveryOutcome result) {
        return result instanceof Applied
            || result instanceof Rejected;
    }

    static boolean reconcile(DeliveryOutcome result) {
        return result instanceof Indeterminate;
    }
}
```

Đây là mô hình cấu hình, không phải engine retry hoàn chỉnh. Một triển khai thật cần đồng hồ monotonic cho deadline, jitter, cancellation, tôn trọng interruption, giới hạn hàng đợi và phân loại exception từ driver. Không dùng `Thread.sleep` vô hạn trong HTTP worker thread chỉ vì chưa thể xác minh commit.

### 13.2. Read retry khác write retry

Đọc thông thường không làm thay đổi dữ liệu và có thể dễ retry hơn, nhưng vẫn cần kiểm tra chi phí quét, replica lag và yêu cầu snapshot. Nếu truy vấn đọc từ cache trả rỗng, không suy ra lệnh ghi trước chưa commit. Một HTTP GET trong ứng dụng cũng có thể kích hoạt cache fill hoặc tác dụng ngoài; cần tách các side effect ấy khỏi callback tự động retry.

## 14. Đối soát: chọn đúng bằng chứng và đúng nơi đọc

Sau timeout, ứng dụng có thể `GET /shipments/S-101`. Nhưng câu trả lời chỉ có `status=delivered` chưa chứng minh rằng **OP-101** đã thực hiện thao tác: một request khác có thể tạo cùng trạng thái. Ngược lại, một cache hoặc replica chưa thấy bản ghi chưa chứng minh OP-101 thất bại.

Biên nhận nên gắn trực tiếp với ý định:

```text
operationId = OP-101
requestHash = hash(canonical original command)
aggregateId = S-101
state = APPLIED
committedVersion = 8
resultId = delivery-receipt-101
```

Biên nhận cần được commit trong phạm vi có thẩm quyền và sống qua lỗi mà API hứa bảo vệ. Với workflow bất đồng bộ, có thể thêm trạng thái `RUNNING`, `PENDING_RETRY`, `NEEDS_RECONCILIATION` và `COMPENSATING`.

### 14.1. Không thấy operation chưa chứng minh nó chưa từng chạy

Khi `inspect(operationId)` trả rỗng, có thể do:

- Yêu cầu chưa đến server.
- Yêu cầu vẫn đang xử lý hoặc chưa commit.
- Reader dùng replica đang chậm cập nhật.
- Receipt đã bị TTL, eviction hoặc retention xóa.
- Scope/tenant sai hoặc request hash không khớp.
- Nguồn vừa restore về một mốc trước lúc thực thi.

Nếu chưa loại trừ được những khả năng này, kết quả đúng là **chưa đủ bằng chứng**, không tự tạo `Rejected(NOT_FOUND)`.

### 14.2. Quy tắc khi idempotency key lặp

| Trường hợp | Phản ứng |
| --- | --- |
| Cùng key, cùng payload, đã APPLIED | Trả lại biên nhận đã ghi |
| Cùng key, cùng payload, đang RUNNING | Trả trạng thái đang xử lý, không tạo effect thứ hai |
| Cùng key, payload khác | Conflict có thông báo rõ, không thực hiện payload mới |
| Hai request đồng thời cùng key | Một tác dụng được quyết định trong ranh giới nguyên tử |
| Key cũ sau khi receipt hết hạn | Tuân theo chính sách giữ key; tránh tạo hiệu ứng trùng |
| Sau failover | Tra cứu trên nguồn có thẩm quyền với durability và consistency phù hợp |

Một `ConcurrentHashMap` ở JVM không bảo vệ được qua restart và nhiều replica ứng dụng. Nếu hệ thống cho phép client retry sau nhiều giờ hoặc ngày, retention của operation record phải tương ứng với cửa sổ đó và ảnh hưởng nghiệp vụ.

## 15. Kết quả chưa rõ khác với dữ liệu chưa bền

Có hai tình huống độc lập:

- **ACK thất lạc:** server có thể commit, nhưng Java không biết.
- **ACK đã nhận nhưng dữ liệu không sống sót qua sự cố:** mức write concern/replication/persistence được chọn có thể không bảo vệ trước failure model đã xảy ra.

Ví dụ Redis trả `SET OK` nhưng tiến trình crash trước một lần fsync AOF theo cấu hình. MongoDB có thể ACK `w:1` trước khi ghi được bảo vệ ở majority. Cassandra consistency level xác định số replica trả lời, còn commit-log sync thuộc cấu hình lưu trữ. Neo4j commit database không đồng nghĩa payment bên ngoài đã commit.

Idempotency key **không thay thế durability**. Nếu cả marker và effect mất sau failover, request trước có thể được thực hiện lại khi client đã nhận một ACK. Cần xác định RPO/RTO, journaling, replication, backup và cách đối soát với hệ thống ngoài.

**Chỉ hứa kết quả ở mức bằng chứng thực tế hỗ trợ**, chứ không chuyển cấu hình “đã nhận lệnh” thành lời cam kết “đã lưu bền qua mọi thảm họa”.


## 16. Quan sát và xử lý những operation chưa rõ kết quả

Nếu hệ thống trả `UNKNOWN` nhưng không có cách tìm lại hoặc không ai chịu trách nhiệm đối soát, việc phân loại chính xác về mặt lý thuyết vẫn chưa đủ cho vận hành. Cần có metric và quy trình điều tra.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `write_applied_total` | Số operation được xác nhận hoàn tất theo loại nghiệp vụ |
| `write_rejected_total` | Số operation bị từ chối dứt khoát, phân loại lý do |
| `write_unknown_total` | Số lần client chưa nhận được kết luận |
| `pending_reconciliation` | Số operation cần xác minh sau khi HTTP request kết thúc |
| `reconciliation_latency_p95/p99` | Thời gian từ UNKNOWN đến kết quả đã xác minh |
| `duplicate_request_total` | Số lần gặp lại cùng idempotency key |
| `payload_key_conflict_total` | Số lần cùng key nhưng payload khác |
| `retry_attempts_total` | Tải retry và nguyên nhân lỗi |
| `commit_timeout_total` | Timeout ở giai đoạn commit hoặc write concern |
| `projection_lag` | Độ trễ bản sao, không được gộp với thất bại ghi |
| `external_effect_unknown_total` | Tác dụng ngoài kho chưa biết đã xảy ra chưa |

Tránh đưa toàn bộ `operationId`, `customerId`, số tiền hoặc dữ liệu cá nhân vào label metric có cardinality cao. Có thể lưu các giá trị cần đối soát trong hệ thống log/tracing có quyền truy cập và retention phù hợp; dashboard tổng hợp dùng các nhãn có số giá trị hữu hạn như `command_type`, `error_class`, `adapter`.

### 16.1. Runbook khi một thao tác bị treo lâu

1. Xác minh `operationId`, tenant, loại command và hash đầu vào.
2. Tra cứu persisted operation receipt/ledger ở nguồn có thẩm quyền.
3. Kiểm tra timestamp/trace của lần gửi, lỗi driver và sự kiện failover.
4. Nếu có receipt APPLIED: trả lại kết quả cũ, không thực thi effect lần hai.
5. Nếu có chứng cứ REJECTED: kết thúc theo lý do nghiệp vụ.
6. Nếu vẫn UNKNOWN: giữ trạng thái, đặt deadline đối soát, theo dõi tại hàng đợi bền hoặc chuyển vận hành khi quá hạn.
7. Kiểm tra outbox và consumer để phân biệt state nguồn đã commit với projection chưa theo kịp.
8. Nếu có tác dụng ngoài như thanh toán, tra cứu qua idempotency key phía đối tác trước khi quyết định bù trừ hoặc retry.
9. Sau giải quyết, ghi nhận root cause và cập nhật test tình huống lỗi tương ứng.

Không tự biến mọi operation còn UNKNOWN vào cuối ngày thành FAILED; điều đó có thể xóa dấu vết của các khoản tiền, reservation hoặc sự kiện đã xảy ra.

## 17. Fault injection: cố ý làm mất ACK sau khi commit

Một test “database trả lỗi” không mô phỏng trường hợp nguy hiểm nhất: **database đã commit nhưng client không nhận được ACK**. Cần kiểm thử cả ranh giới trước, trong và sau commit.

### 17.1. Ma trận kiểm thử

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| E1 | Validation từ chối trước khi gửi | REJECTED, không có effect |
| E2 | Cập nhật version sai, điều kiện từ chối dứt khoát | Không áp dụng lệnh hiện tại; xác minh operation cũ nếu retry |
| E3 | Kết nối lỗi trước khi xác nhận request có tới server | Không đoán đã commit; phân loại theo chứng cứ |
| E4 | Server commit, ACK bị proxy bỏ | UNKNOWN rồi đối soát ra APPLIED, không lặp effect |
| E5 | Timeout khi chờ replica hoặc commit | Không coi toàn bộ ghi thất bại |
| E6 | Retry cùng key và cùng payload | Chỉ một hiệu ứng, cùng receipt |
| E7 | Retry cùng key nhưng payload khác | Conflict, không xử lý payload mới |
| E8 | Hai request đồng thời dùng cùng operationId | Chỉ một request sở hữu quyền thực thi effect |
| E9 | MongoDB write concern timeout/primary failover | Phân biệt commit uncertainty với condition rejection |
| E10 | Redis `INCRBY` thành công nhưng ACK mất | Retry có marker không tăng lần hai trong phạm vi durability đã cam kết |
| E11 | Redis master chuyển vai trò, receipt replica chậm | Không coi receipt miss là bằng chứng không áp dụng |
| E12 | Cassandra `WriteTimeout` tại `LOCAL_QUORUM` | Không suy không replica nào đã thực hiện |
| E13 | Cassandra LWT commit, retry trả `[applied]=false` | Không kết luận ý định gốc thất bại chỉ dựa vào kết quả lần hai |
| E14 | Neo4j managed transaction callback bị chạy lại | Không có email hoặc payment lặp |
| E15 | Outbox publish xong nhưng relay crash trước checkpoint | Consumer không áp dụng event hai lần |
| E16 | Projection chưa theo kịp trạng thái nguồn | Không trả FAILED từ một lần đọc ở replica/cache |
| E17 | UNKNOWN kéo dài quá HTTP deadline | Client có đường tra cứu và durable reconciliation |
| E18 | Receipt TTL hết sớm hơn cửa sổ retry | Test phát hiện nguy cơ duplicate |
| E19 | Khôi phục nguồn từ backup cũ | Có quy tắc reconciliation với effect ở dịch vụ ngoài |
| E20 | Bù trừ một effect đã commit | Operation bù riêng có receipt và trạng thái rõ |

Chỉ thực hiện fault injection trên môi trường được phép, dùng dữ liệu giả, proxy hoặc các điểm injection có kiểm soát. Không chủ động làm gián đoạn database production để thực hành.

### 17.2. Lập sổ đối soát độc lập

Ví dụ các lệnh thử nghiệm:

```text
operationId  expectedEffect   clientObserved
OP-101       deliver S-101    APPLIED
OP-102       deliver S-102    TIMEOUT
OP-103       deliver S-103    TIMEOUT
OP-104       deliver S-104    REJECTED
```

Sau khi khôi phục, so sánh:

- Có bao nhiêu operation thực sự đã commit ở nguồn có thẩm quyền?
- Bao nhiêu TIMEOUT tương ứng với APPLIED?
- Có operation nào gây **hai hiệu ứng nghiệp vụ** không?
- Có command nào bị đánh dấu FAILED vì đọc replica cũ không?
- Có thao tác không được đối soát chỉ vì HTTP request đã đóng không?
- Những event/projection nào đang chờ xử lý và mất bao lâu để hội tụ?
- Hệ thống có giữ bất biến tồn kho, thanh toán và quyền truy cập không?

Test chỉ đếm số HTTP 200 là không đủ. Quan sát **trạng thái cuối ở nguồn**, biên nhận từng operation và sự phù hợp giữa các hệ thống.

### 17.3. Ngăn retry storm khi failover

Giả sử 500 request đồng thời đều timeout, rồi mỗi request tự động retry ba lần ở nhiều tầng. Cluster đang phục hồi có thể phải xử lý hàng nghìn attempt và truy vấn đối soát.

Kiểm tra deadline đầu cuối, giới hạn retry, backoff/jitter, hàng đợi, bulkhead/circuit breaker nếu phù hợp. Nếu hết deadline, nên trả trạng thái trung thực và giao việc đối soát cho workflow bền, không giữ HTTP connection mở vô hạn.

## 18. Những anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| `catch (Exception) { return false; }` | Timeout sau commit bị gọi là thất bại | Trả APPLIED/REJECTED/INDETERMINATE riêng |
| Retry tạo requestId mới | Một ý định có thể gây nhiều hiệu ứng | Giữ idempotency key và payload ổn định |
| Chỉ lưu key ở bộ nhớ JVM | Restart hoặc nhiều instance làm mất trạng thái | Persist key tại nguồn đủ bền |
| Marker và effect là hai lệnh rời | Crash giữa chừng tạo bất nhất | Transaction/atomic scope hoặc workflow đối soát |
| GET từ Redis cache để xác minh ghi MongoDB | Cache lag khiến false failure | Đọc receipt ở nguồn có thẩm quyền |
| Duplicate key luôn trả 409 | Retry hợp lệ bị coi là lỗi | Kiểm tra request hash và receipt |
| LWT `[applied]=false` nghĩa là chưa từng commit | Retry sau commit có thể trả false | Tra cứu operation trước |
| Retry Redis `INCR` tự do | Counter tăng nhiều lần | Script/idempotency và persistence thích hợp |
| Gọi payment trong Neo4j callback | Callback có thể chạy lại | Outbox và payment idempotency |
| Gửi email trước commit nguồn | Email tới dù dữ liệu chưa có | Ghi nguồn rồi phát event bền |
| `202` mà không lưu operation | Client không thể đối soát | Durable status record và status endpoint |
| Receipt TTL quá ngắn | Retry muộn thực thi lại effect | Retention theo hợp đồng nghiệp vụ |
| Coi batch là all-or-nothing mặc định | Bỏ qua các thao tác đã áp dụng | Đối soát từng mục/sub-operation |
| Retry vô hạn vì “lỗi tạm thời” | Retry storm, nghẽn database | Deadline, retry budget, backoff và giới hạn tải |

## 19. Bài thực hành: hai lần timeout khi xác nhận giao hàng

Một dịch vụ Java dùng MongoDB làm nguồn có thẩm quyền lưu shipment; Cassandra giữ lịch sử sự kiện, Redis cache màn hình, Neo4j giữ graph tuyến vận chuyển. Sau khi xác nhận giao thành công, dịch vụ gọi hệ thống tính thưởng ngoài ứng dụng.

Diễn biến:

1. Nhân viên gửi `operationId=OP-501`, `shipmentId=S-501`, `expectedVersion=12`.
2. MongoDB commit trạng thái giao hàng `version=13`, nhưng ACK tới Java bị mất.
3. Người dùng bấm “Xác nhận” lần nữa với cùng operationId.
4. Redis vẫn giữ bản `version=12`.
5. Consumer Neo4j chưa áp dụng event; Cassandra có thể đã nhận event.
6. Dịch vụ thưởng có thể đã nhận yêu cầu từ attempt đầu nhưng phản hồi cũng bị mất.

**Nhiệm vụ:**

1. Xác định kết quả của lần đầu **theo góc nhìn Java** và phân biệt với thực tế nguồn MongoDB đã commit.
2. Thiết kế operation record gồm `operationId`, request hash, shipment ID, committed version, trạng thái workflow và thời điểm cập nhật.
3. Viết Java interface cho `submitDelivery` và `inspectOperation` có nhánh kết quả rõ.
4. Giải thích cách đảm bảo hai attempt cùng OP-501 không phát hai event hoặc tính thưởng hai lần.
5. Chỉ ra nguồn đọc đúng để đối soát; vì sao Redis version 12 không chứng minh lần ghi thất bại?
6. Thiết kế outbox/consumer idempotent cho Cassandra và Neo4j.
7. Đề xuất phản hồi HTTP nếu chưa có kết luận cuối và cơ chế tra cứu operation.
8. Lập ít nhất tám test case gồm mất ACK, retry đồng thời, key khác payload, failover, projection lag và lỗi cổng thưởng.
9. Nếu bên thanh toán đã xử lý nhưng ACK mất, làm sao kiểm tra kết quả bằng cùng idempotency key thay vì gửi một lệnh mới?

**Tiêu chí đánh giá:** lời giải phải phân biệt bằng chứng đã commit, bằng chứng bị từ chối và kết quả chưa rõ; định nghĩa ranh giới nguyên tử; mô tả retry/đối soát cụ thể chứ không dựa vào suy đoán từ timeout.

## 20. Checklist cho ứng dụng Java truy cập NoSQL

Trước khi triển khai command có side effect, xác nhận:

1. Có ba kết quả riêng: **APPLIED**, **REJECTED có căn cứ**, **UNKNOWN_OUTCOME**.
2. Lỗi validation trước gửi, xung đột, lỗi giao tiếp, write timeout và lỗi commit được phân loại theo bằng chứng.
3. Cùng ý định luôn dùng cùng operationId và payload; key khác payload bị từ chối.
4. Receipt/marker cùng effect được bảo vệ bằng transaction, atomic scope hoặc workflow có đối soát.
5. Có đường tra cứu operationId ở nguồn đủ nhất quán; không suy từ replica/cache miss.
6. Đã hiểu MongoDB write concern và commit, Redis command/persistence, Cassandra CL/LWT, Neo4j managed transactions.
7. Retry có deadline, số lần, backoff/jitter và cơ chế ngăn dồn tải.
8. Side effect ngoài database không nằm trong callback có thể retry nếu không có idempotency.
9. Outbox, consumer và projection có checkpoint, version và cách chống lặp.
10. HTTP phản ánh trung thực trạng thái; `202` chỉ khi operation được nhận/theo dõi, `504` không có nghĩa chắc chắn không commit.
11. Có log, metric và runbook cho UNKNOWN kéo dài.
12. Có bài test **server commit rồi ACK thất lạc** và bài test cùng key gọi đồng thời.
13. Có chính sách retention/durability cho operation receipt dài hơn cửa sổ retry.
14. Đã xác nhận các bất biến nghiệp vụ sau crash, failover, replica lag và restore.

**Kết luận:** một lần gọi database bị lỗi và một thao tác nghiệp vụ không được thực hiện là **hai điều khác nhau**. Khi không có bằng chứng chắc chắn, trạng thái đúng là **chưa biết đã hoàn tất hay chưa**, không phải “thất bại”. Thiết kế bền vững giữ nguyên định danh ý định, bảo vệ hiệu ứng và biên nhận, đối soát từ nguồn có thẩm quyền và không lặp tác dụng nghiệp vụ chỉ vì một phản hồi đã bị mất.
