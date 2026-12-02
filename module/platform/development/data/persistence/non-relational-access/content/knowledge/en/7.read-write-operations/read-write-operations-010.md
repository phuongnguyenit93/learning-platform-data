# Giữ đúng hành vi khi thao tác được gọi lặp lại

## 1. Vấn đề: cùng một ý định nghiệp vụ có thể được thực thi nhiều lần

Một request Java gọi MongoDB để giữ hàng có thể **đã ghi thành công**, nhưng phản hồi từ database hoặc HTTP response đến client bị mất. Client không biết kết quả nên gửi lại request. Hàng đợi sự kiện cũng thường phát lại message sau khi consumer gặp lỗi. Ngoài ra, driver, reverse proxy hoặc ứng dụng có thể retry tự động.

Nếu nghiệp vụ là “đặt trạng thái đơn thành `CANCELLED`”, gọi lại có thể không tạo thêm thay đổi. Nhưng với “trừ tồn kho 3 sản phẩm”, “tăng lượt xem một lần”, “tạo giao dịch thanh toán” hoặc “gửi một thông báo”, thực thi lại có thể tạo tác dụng phụ thứ hai.

Trong chương **Thao tác đọc ghi** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java tương tác với NoSQL theo bốn mô hình document, key-value, wide-column và graph, tiêu biểu là MongoDB, Redis, Cassandra và Neo4j. Khi chọn driver, thiết kế đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi, câu hỏi phải trả lời là:

> **Làm sao bảo đảm cùng một yêu cầu nghiệp vụ, dù được gọi lặp do retry, timeout hoặc phát lại message, vẫn chỉ tạo ra kết quả và tác dụng phụ theo đúng hợp đồng?**

Sau bài học, bạn cần:

- Phân biệt **thao tác lặp an toàn**, **idempotency theo ý định nghiệp vụ**, **duplicate delivery** và lời hứa “exactly once”.
- Nhận diện khi một lời gọi bị timeout nhưng trạng thái commit **chưa xác định**.
- Thiết kế idempotency key, phạm vi khóa, dấu vân tay payload, kết quả được lưu và khoảng thời gian giữ khóa.
- Sử dụng thao tác có điều kiện, unique constraint, transaction, Redis script, Cassandra LWT và Neo4j transaction đúng phạm vi.
- Tổ chức consumer, outbox, retry/backoff, kiểm thử lỗi giữa các bước và giám sát các lượt gọi trùng.

## 2. Idempotency là gì? Cần phân biệt hiệu ứng và phản hồi

**Idempotent** nghĩa là áp dụng cùng một thao tác nhiều lần không làm trạng thái quan sát được thay đổi thêm sau lần áp dụng hợp lệ đầu tiên. Với phép biến đổi trạng thái `f`, ta thường mô tả:

\[
f(f(S)) = f(S)
\]

Đây là mô hình về **hiệu ứng trên trạng thái**. Trong một API thực tế, ta còn phải xác định **hành vi phản hồi**: lần gọi lại trả nguyên kết quả lần đầu, trả “đã tồn tại”, hay trả xung đột? Một thao tác có hiệu ứng idempotent không tự đồng nghĩa response luôn giống nhau.

| Thao tác | Gọi lặp có giữ nguyên hiệu ứng? | Điều kiện / lưu ý |
|---|---|---|
| `SET status = "ACTIVE"` | Thường **có** | Nếu chỉ gán cùng giá trị; trigger, audit, timestamp hoặc sự kiện phát ra sau mỗi lần ghi vẫn có thể lặp |
| `DELETE key` | Thường **có** với trạng thái dữ liệu | Xóa lần hai không còn gì để xóa; HTTP có thể trả `204` rồi `404` tùy hợp đồng |
| `GET document` | Thường **có** nếu không gây tác dụng phụ | Kết quả giữa hai lần có thể khác do dữ liệu được người khác sửa; cursor/counter view không tự idempotent |
| `INCR count`, `$inc` | **Không** | Mỗi lần cộng thêm một lần |
| `SET balance = balance - amount` | **Không** nếu lặp lại phép trừ | Cần nhận diện cùng ý định giao dịch và chỉ áp dụng một lần |
| `INSERT` với ID ngẫu nhiên mỗi lần | **Không** | Mỗi retry có thể tạo bản ghi mới |
| `UPSERT by business ID` | **Phụ thuộc** | Set cùng dữ liệu có thể idempotent; upsert tăng số đếm hoặc ghi timestamp mới thì không |
| `MERGE` một quan hệ trong Neo4j | **Phụ thuộc** | Có thể giữ một quan hệ logic nếu schema đúng; `ON MATCH SET count = count + 1` vẫn tạo hiệu ứng lặp |
| `INSERT ... IF NOT EXISTS` trong Cassandra | **Có trong phạm vi primary key đó** | Không ngăn cùng sự kiện có primary key khác; không bao phủ thao tác khác |

**Không nên nhầm ba khái niệm:**

1. **Idempotent operation:** thực thi lại phép biến đổi không làm thay đổi thêm trạng thái mục tiêu.
2. **Idempotent request:** cùng một *ý định nghiệp vụ* có khóa nhận diện ổn định; lần gọi lại nhận kết quả tương thích mà không thực hiện thêm hiệu ứng.
3. **Exactly-once processing:** thường là bảo đảm trong một phạm vi xử lý xác định, không phải “có mạng và nhiều hệ thống là mọi tác dụng phụ chỉ xảy ra đúng một lần”. Hàng đợi và consumer thường dùng **at-least-once delivery + xử lý idempotent** để đạt hiệu quả nghiệp vụ mong muốn.

Ví dụ: hai lần bấm “Mua 1 sản phẩm” **có thể là hai giao dịch hợp lệ khác nhau**. Không được tự deduplicate chỉ vì cùng người dùng, cùng SKU và cùng số lượng. Ngược lại, cùng một request thanh toán được gửi lại do mất phản hồi phải được nhận diện là cùng một ý định.

## 3. Vì sao retry gây sai dù request đầu tiên “bị lỗi”?

### 3.1. Cửa sổ commit không rõ kết quả

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Java API
    participant DB as Nguồn dữ liệu gốc
    U->>S: POST /reservations (key=K)
    S->>DB: Giữ 3 sản phẩm
    DB->>DB: COMMIT thành công
    DB--xS: Phản hồi bị mất / timeout
    S--xU: Client không nhận được kết quả
    Note over U,S: Client không thể suy ra request chưa được commit
    U->>S: Retry POST /reservations (key=K)
    S->>DB: Tra cứu trạng thái của K
    DB-->>S: Đã thành công, reservation R-17
    S-->>U: Trả lại kết quả R-17
~~~

Khi gọi driver trả timeout, **không thể kết luận** database đã rollback. Request có thể chưa tới server, đang xử lý, đã commit hoặc phản hồi bị mất. Đối với thao tác không idempotent, retry mù quáng có thể làm tăng/giảm số lượng lần thứ hai.

Trong chương trình kết hợp nhiều kho, còn có cửa sổ “MongoDB đã ghi nhưng Redis chưa xóa cache”, “MongoDB đã commit nhưng consumer Cassandra/Neo4j chưa nhận event”. **Idempotency phải được thiết kế theo điểm commit và phạm vi có thẩm quyền**, không chỉ đặt một cờ Boolean trong bộ nhớ Java.

### 3.2. Các nguồn tạo request trùng

| Nguồn lặp | Ví dụ | Cách suy nghĩ |
|---|---|---|
| Người dùng gửi lại | Bấm nút lần nữa sau màn hình chờ | UI có thể khóa nút, nhưng server vẫn phải chống duplicate |
| HTTP client/gateway retry | `POST` bị timeout hoặc gặp `503` | Không retry nếu chưa rõ semantics của yêu cầu |
| Driver retry | Driver tự thử lại khi lỗi mạng/transient | Phải hiểu phạm vi được driver hỗ trợ, idempotency và deadline |
| Message broker | Consumer đã xử lý nhưng crash trước khi ack | Message có thể được giao lại; dedup ở consumer |
| Scheduler | Job chạy lại sau crash hoặc chạy chồng | Đặt định danh job execution/đơn vị công việc phù hợp |
| Transaction callback retry | Hàm giao dịch được driver chạy lại | Không đặt tác dụng phụ bên ngoài database trong callback không idempotent |

Ví dụ nếu người dùng khởi tạo đơn hàng lần đầu với `requestId=K1`, khi retry phải **giữ nguyên K1**. Việc tạo UUID mới ở mỗi lần thử khiến server nhìn thấy các ý định mới và cơ chế idempotency key không còn tác dụng.

## 4. Thiết kế hợp đồng idempotency trước khi viết repository

Một API minh họa:

~~~http
POST /reservations
Idempotency-Key: 18fc8194-6ae1-4b47-a109-c0eced83ab09
Content-Type: application/json

{
  "sku": "SKU-A123",
  "quantity": 3
}
~~~

Giả định tenant được xác thực từ token hoặc session phía server. Khi nhận request, tạo một định danh nghiệp vụ cho lượt thực thi:

~~~text
scope          = (tenantId, operationName, idempotencyKey)
fingerprint    = hash(canonicalMeaningfulPayload)
state          = PROCESSING | SUCCEEDED | REJECTED
result         = reservationId, response status và nội dung cần trả lại
createdAt      = thời điểm bắt đầu
expiresAt      = thời điểm được phép hết hạn theo hợp đồng
~~~

**Phạm vi khóa** cần đủ hẹp để những người dùng khác nhau không va chạm, nhưng đủ rộng để tất cả bản retry của cùng yêu cầu đều gặp lại bản ghi cũ. Không để client tự chọn `tenantId` nếu tenant là quyền được xác thực. Trước khi dùng key làm Redis key hoặc database ID, phải giới hạn độ dài và ký tự hợp lệ.

### 4.1. Vì sao cần fingerprint của nội dung?

Hai yêu cầu cùng `Idempotency-Key` nhưng nội dung khác nhau không thể được xem là retry:

~~~text
K1 + { sku: "SKU-A123", quantity: 3 } -> đơn giữ hàng 3 sản phẩm
K1 + { sku: "SKU-A123", quantity: 5 } -> phải trả lỗi xung đột
K2 + { sku: "SKU-A123", quantity: 3 } -> ý định mới, có thể tạo đơn thứ hai
~~~

Hash phải dựa trên **ý nghĩa dữ liệu được chuẩn hóa**, gồm các trường làm thay đổi hiệu ứng: SKU, quantity, đơn vị tiền tệ, số tiền, tài khoản nguồn/đích, schema/operation version khi thích hợp. Không hash raw JSON một cách tùy tiện vì thứ tự field hoặc khoảng trắng có thể khác dù ý nghĩa giống nhau; nhưng cũng không được bỏ trường quan trọng khiến hai nghiệp vụ khác nhau bị coi như nhau.

Hash chỉ là dấu nhận dạng tiện lợi, không thay thế authorization. Tránh ghi raw payload có dữ liệu nhạy cảm vào log hoặc idempotency key. Nếu dữ liệu cực kỳ nhạy cảm, xác định cụ thể cách băm, mã hóa và lưu retention.

### 4.2. Trạng thái xử lý và phản hồi với request trùng

| Trạng thái của khóa | Request nhận lại | Hành vi phù hợp |
|---|---|---|
| Chưa tồn tại | Key + payload hợp lệ | Cố gắng giành quyền xử lý và thực thi nghiệp vụ |
| `PROCESSING`, cùng fingerprint | Yêu cầu trước còn chạy | Chờ có giới hạn, trả `409/202` hoặc một phản hồi “đang xử lý” theo hợp đồng; **không thực thi song song lần nữa** |
| `SUCCEEDED`, cùng fingerprint | Yêu cầu đã thành công | Trả kết quả đã lưu hoặc tài nguyên đã tạo, không áp dụng hiệu ứng mới |
| `REJECTED` đã chốt, cùng fingerprint | Lỗi nghiệp vụ xác định | Nếu hợp đồng lưu kết quả từ chối, trả lại kết quả đó |
| Key có fingerprint khác | Tái sử dụng key với ý định khác | Trả xung đột; không thực thi |
| Key hết retention | Không còn bản ghi nhận diện | Chỉ được xem như yêu cầu mới nếu hợp đồng nói rõ; với tiền, đơn hàng hoặc job quan trọng có thể cần giữ lịch sử lâu hơn |

Không nhất thiết mọi hệ phải lưu trạng thái `PROCESSING`. Có thiết kế dùng transaction chèn khóa idempotency và thao tác nghiệp vụ **cùng commit**, nên trước commit khóa chưa hiển thị ra ngoài. Request tranh chấp được điều phối bằng unique constraint và retry kết quả sau commit. Với quy trình kéo dài qua nhiều hệ, có thể cần trạng thái đang xử lý kèm lease, heartbeat, recovery và fencing token, nhưng **cờ PROCESSING không được trở thành khóa vĩnh viễn** khi worker chết.

### 4.3. Chọn thời hạn lưu giữ

TTL/retention của idempotency key phải bao phủ khoảng thời gian hệ thống thực sự có thể **retry hoặc redeliver**:

- HTTP client có thể retry trong vài phút, nhưng message broker hoặc batch recovery có thể phát lại sau nhiều ngày.
- Với nghiệp vụ tài chính, lịch sử định danh/ledger có thể phải tồn tại theo chính sách lưu giữ lâu hơn nhiều so với cache.
- Hết TTL quá sớm khiến cùng request ID bị xử lý như mới.
- Giữ mãi mọi key không có chính sách dọn dẹp có thể làm dữ liệu tăng vô hạn; cần retention và phân vùng phù hợp.

**Không có “TTL 24 giờ” đúng cho mọi nghiệp vụ.** Định nghĩa retention theo nguy cơ nghiệp vụ, retry window, thời gian giữ message, SLA phục hồi và quy định lưu trữ.

## 5. Phân biệt thao tác an toàn lặp, ghi có điều kiện và deduplication

Một cách đơn giản để làm thao tác idempotent là chuyển từ **tăng/giảm** sang **đặt trạng thái đích**, nếu semantics cho phép:

~~~text
Không idempotent:
    incrementLikes(postId)
    decreaseStock(sku, 3)
    appendNotification(userId, payload)

Có thể idempotent:
    setOrderStatus(orderId, "CANCELLED")  // nếu không tạo hiệu ứng phụ lặp
    replaceDocumentById(documentId, samePayload)
    deleteCacheKey(cacheKey)
~~~

Tuy nhiên, `setOrderStatus(..., "CANCELLED")` vẫn không an toàn nếu **mỗi lần gọi** tự động cộng `cancelCount`, phát email hoặc thay `cancelledAt = now()`. Tính idempotent phải bao trùm **mọi tác dụng phụ mà hợp đồng quan sát được**, không chỉ field chính của document.

**Compare-and-set / optimistic concurrency** kiểm soát cập nhật trên dữ liệu hiện tại, nhưng không mặc nhiên đồng nghĩa request deduplication:

~~~text
UPDATE order WHERE status=PENDING AND version=7
  SET status=PAID, version=8
~~~

Lần thứ hai không match nên không ghi lại, nhưng client mất response có thể nhận “conflict” dù lần đầu đã thành công. Nếu muốn retry trả đúng kết quả đã tạo, cần **request ID + lưu kết quả** hoặc một cách suy ra kết quả rõ ràng từ nghiệp vụ.

## 6. MongoDB: bản ghi idempotency và hiệu ứng cùng transaction

### 6.1. Mô hình dữ liệu

Giả sử MongoDB là nguồn gốc của tồn kho và reservation:

~~~javascript
// inventory
{ _id: "TENANT-A:SKU-A123", available: 8 }

// reservations
{
  _id: "RES-...-ổn-định",
  tenantId: "TENANT-A",
  sku: "SKU-A123",
  quantity: 3,
  status: "RESERVED"
}

// idempotency_records
{
  tenantId: "TENANT-A",
  operation: "reserve-stock:v1",
  requestId: "18fc8194-6ae1-4b47-a109-c0eced83ab09",
  fingerprint: "sha256:...",
  responseStatus: 201,
  reservationId: "RES-...-ổn-định",
  state: "SUCCEEDED"
}
~~~

Các index cần có trước khi xử lý tải:

~~~javascript
db.idempotency_records.createIndex(
  { tenantId: 1, operation: 1, requestId: 1 },
  { unique: true }
);

db.reservations.createIndex(
  { tenantId: 1, requestId: 1 },
  { unique: true }
);
~~~

Nếu record idempotency và hành động giữ hàng thuộc **hai document**, cả hai phải nằm trong **cùng một giao dịch MongoDB** khi yêu cầu nguyên tử. Tạo ledger ở MongoDB rồi trừ hàng ở Redis như hai lệnh tách rời **không** cho bảo đảm chung.

### 6.2. Một luồng xử lý an toàn theo ý tưởng

~~~text
Nhận reserve(tenantId, requestId, sku, quantity):
  1. Validate tenant/quyền, requestId, SKU, quantity.
  2. Tạo fingerprint từ command đã chuẩn hóa.
  3. Tìm record theo (tenantId, "reserve-stock:v1", requestId).
     - Nếu tồn tại cùng fingerprint, trả kết quả đã commit.
     - Nếu tồn tại khác fingerprint, trả xung đột.
  4. Bắt đầu MongoDB transaction:
     a. INSERT record idempotency với unique key (cạnh tranh được DB phân xử).
     b. UPDATE inventory WHERE available >= quantity
          SET available = available - quantity.
     c. Nếu không match: rollback (hoặc lưu kết quả REJECTED có chủ đích).
     d. INSERT reservation và lưu responseStatus/reservationId ở ledger.
     e. COMMIT.
  5. Sau commit, trả kết quả.

Nếu timeout hoặc duplicate unique key:
  - Tra cứu ledger ở nguồn có thẩm quyền, so fingerprint.
  - Nếu transaction trước chưa rõ kết quả, chờ/retry có hạn và deadline.
  - Không tự tạo requestId hoặc reservationId mới cho cùng ý định.
~~~

Việc **đọc ledger trước** là tối ưu để trả kết quả nhanh; **unique index + transaction mới là hàng rào chống race**. Hai request có thể đồng thời đọc “chưa tồn tại” ở bước 3. Chỉ một transaction được commit hợp lệ với key ấy. Khi gặp lỗi duplicate, transaction conflict hoặc commit không rõ kết quả, code cần tra cứu lại với chính sách retry phù hợp thay vì biến mọi lỗi thành “khách đặt thất bại”.

### 6.3. Java minh họa ranh giới transaction

Đoạn sau trình bày phần **ghi một lần**; hàm gọi bên ngoài chịu trách nhiệm pre-read, xử lý duplicate key/unknown commit và trả lại ledger theo hợp đồng ở mục trước. Ví dụ giả định database/collection đã tạo, unique index đã có và cấu hình MongoDB hỗ trợ multi-document transaction.

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.UUID;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.inc;

public final class StockReservationWriter {
    private final MongoClient client;
    private final MongoCollection<Document> inventory;
    private final MongoCollection<Document> reservations;
    private final MongoCollection<Document> idempotencyRecords;

    public StockReservationWriter(MongoClient client) {
        this.client = client;
        var db = client.getDatabase("commerce");
        this.inventory = db.getCollection("inventory");
        this.reservations = db.getCollection("reservations");
        this.idempotencyRecords = db.getCollection("idempotency_records");
    }

    public String createOnce(
            String tenantId,
            String requestId,
            String sku,
            int quantity,
            String fingerprint
    ) {
        // Đầu vào đã được validate ở service; các collection có unique index.
        // Giữ ổn định ID nếu callback được chạy lại.
        String reservationId = UUID.randomUUID().toString();
        try (ClientSession session = client.startSession()) {
            return session.withTransaction(() -> {
                idempotencyRecords.insertOne(session, new Document()
                        .append("tenantId", tenantId)
                        .append("operation", "reserve-stock:v1")
                        .append("requestId", requestId)
                        .append("fingerprint", fingerprint)
                        .append("state", "PROCESSING"));

                var result = inventory.updateOne(
                        session,
                        and(eq("_id", tenantId + ":" + sku),
                            gte("available", quantity)),
                        inc("available", -quantity)
                );
                if (result.getModifiedCount() != 1) {
                    throw new InsufficientStockException();
                }

                reservations.insertOne(session, new Document()
                        .append("_id", reservationId)
                        .append("tenantId", tenantId)
                        .append("requestId", requestId)
                        .append("sku", sku)
                        .append("quantity", quantity)
                        .append("status", "RESERVED"));

                idempotencyRecords.updateOne(
                        session,
                        and(eq("tenantId", tenantId),
                            eq("operation", "reserve-stock:v1"),
                            eq("requestId", requestId)),
                        new Document("$set", new Document()
                                .append("state", "SUCCEEDED")
                                .append("reservationId", reservationId)
                                .append("responseStatus", 201))
                );
                return reservationId;
            });
        }
    }

    static final class InsufficientStockException extends RuntimeException {}
}
~~~

Lưu ý quan trọng về ví dụ:

- `PROCESSING` được chèn **bên trong transaction** và chỉ có bản ghi cuối `SUCCEEDED` nếu transaction commit. Nó không phải một lease PROCESSING hiển thị từ ngoài khi request đang chạy.
- Nếu thiếu hàng, exception làm transaction rollback: reservation và ledger không được ghi. Đây là lựa chọn **không lưu kết quả từ chối**; nếu muốn retry trả lại chính xác kết quả từ chối ban đầu, cần thiết kế khác để ghi nhận kết quả đó.
- `withTransaction` có thể retry callback trong một số điều kiện transient. Không thực hiện gửi email, gọi cổng thanh toán hoặc bất kỳ tác dụng phụ bên ngoài database trong callback.
- `UUID` được tạo **trước** callback để callback chạy lại không đổi ID. Đối với retry của cả HTTP request, caller vẫn phải dùng ledger kết quả đã commit.
- `createOnce` tự nó **chưa phải toàn bộ idempotent API**; tầng service phải xử lý unique conflict, lookup kết quả và unknown commit với cùng requestId. Không xem mọi exception là bằng chứng chưa commit.
- Transaction là công cụ hỗ trợ nguyên tử trong phạm vi MongoDB; nó không khiến cập nhật Redis/Cassandra/Neo4j được commit cùng lúc.

Nếu mỗi lần retry tạo một ledger khác vì request ID đổi, mọi giao dịch có thể vẫn hợp lệ ở database nhưng nghiệp vụ bị thực hiện nhiều lần.

## 7. Redis: script nguyên tử và giới hạn của SET NX

### 7.1. Một cờ duplicate đơn lẻ chưa đủ

Mẫu thường gặp:

~~~text
SET idem:K PROCESSING NX EX 3600
if success:
    UPDATE MongoDB inventory
    SET idem:K DONE
~~~

Có cửa sổ lỗi giữa các lệnh: nếu `SET NX` thành công rồi worker chết trước khi ghi MongoDB, lần retry thấy `PROCESSING` mãi đến TTL; nếu MongoDB đã commit nhưng ghi `DONE` thất bại, retry có thể áp dụng hiệu ứng lần nữa sau TTL. Redis và MongoDB **không cùng một transaction**, vì vậy cờ Redis đơn lẻ không đủ để bảo vệ nghiệp vụ có nguồn gốc ở MongoDB.

Redis `SET key value NX EX ...` thích hợp như lớp **chặn tranh chấp tạm thời**, nhưng cần phối hợp với ledger/unique constraint tại nguồn có thẩm quyền, xử lý lease hết hạn và kiểm tra kết quả trước khi retry. Không biến “chưa thấy key Redis” thành bằng chứng một giao dịch quan trọng chưa từng được xử lý.

### 7.2. Một hiệu ứng hoàn toàn trong Redis có thể làm nguyên tử với script

Nếu Redis chính là nơi có thẩm quyền của một bộ đếm có đặc tính mất mát/failover đã được chấp nhận, ta có thể thực hiện **kiểm tra duplicate + trừ số lượng + lưu kết quả** trong cùng Lua script:

~~~lua
-- KEYS[1] = inventory:{SKU-A123}:available
-- KEYS[2] = inventory:{SKU-A123}:idem:<requestId>
-- ARGV[1] = fingerprint của payload
-- ARGV[2] = quantity đã kiểm tra
-- ARGV[3] = thời gian giữ kết quả (giây)
local fingerprint = ARGV[1]
local quantity = tonumber(ARGV[2])
local ttl = tonumber(ARGV[3])

if not quantity or quantity < 1 or quantity % 1 ~= 0
    or not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply("invalid arguments")
end

local existingFp = redis.call("HGET", KEYS[2], "fingerprint")
if existingFp then
    if existingFp ~= fingerprint then
        return {-2, -1}  -- cùng requestId, payload khác
    end
    return {1, tonumber(redis.call("HGET", KEYS[2], "remaining"))}
end

local available = tonumber(redis.call("GET", KEYS[1]) or "0")
if not available or available < quantity then
    return {0, available or -1}  -- chưa trừ; không lưu kết quả từ chối
end

local remaining = redis.call("DECRBY", KEYS[1], quantity)
redis.call("HSET", KEYS[2],
    "fingerprint", fingerprint,
    "remaining", remaining)
redis.call("EXPIRE", KEYS[2], ttl)
return {1, remaining}
~~~

**Hợp đồng của kết quả script:** `{1, remaining}` = thành công hoặc replay cùng request; `{0, available}` = không đủ số lượng tại lúc thử, chưa lưu kết quả; `{-2, -1}` = key bị dùng lại với payload khác. Nếu cần giữ cố định kết quả “không đủ hàng”, phải ghi cả trạng thái từ chối vào ledger trong cùng script.

Những giới hạn quan trọng:

- Script Redis chạy nguyên tử đối với các lệnh xen kẽ **trên cùng server**; không phải transaction phân tán qua các database.
- Với Redis Cluster, hai key phải thuộc **cùng hash slot**. Hash tag `{SKU-A123}` trong hai tên key giúp định tuyến cùng slot, nhưng nhiều thao tác của một SKU quá nóng vẫn tập trung tại slot đó.
- Nếu Redis bị failover hoặc cấu hình persistence không đáp ứng yêu cầu độ bền, hiệu ứng và lịch sử duplicate có thể không được bảo toàn như một ledger giao dịch bền vững. Xác định RPO, replication và semantics thực tế.
- TTL của kết quả phải dài hơn cửa sổ retry/redelivery; sau TTL, key cũ có thể được xem là mới.
- Tránh thực thi script tốn CPU trong thời gian dài vì các lệnh khác có thể phải chờ. Đo latency và giữ script ngắn.

Nếu ứng dụng dùng Jedis hoặc Lettuce, nên truyền `KEYS` và `ARGV` theo API script (có tham số), giới hạn số lượng/kích thước đầu vào từ service. Không ghép dữ liệu người dùng trực tiếp thành mã Lua.

## 8. Cassandra: idempotence trong phạm vi primary key và LWT

Cassandra có mô hình wide-column, upsert và cơ chế last-write-wins dựa trên timestamp. Vì thế cần tách **“cùng khóa dữ liệu”** với **“cùng ý định nghiệp vụ”**.

### 8.1. Bảng sự kiện với event ID ổn định

Ví dụ một sự kiện thiết bị được ghi theo `eventId`:

~~~sql
CREATE TABLE device_events_by_id (
    tenant_id uuid,
    event_id uuid,
    device_id uuid,
    observed_at timestamp,
    payload text,
    PRIMARY KEY ((tenant_id, event_id))
);
~~~

Nếu producer luôn dùng lại **chính `(tenantId, eventId)`** cho cùng sự kiện, ghi upsert cùng dữ liệu có thể đưa hàng về cùng trạng thái. Nhưng nếu consumer tự tạo `eventId` mới mỗi lần retry hoặc một trường phụ chứa `processedAt=now()`, trạng thái có thể thay đổi qua các lần gọi. Upsert vô điều kiện cũng có thể ghi đè giá trị mới bằng payload cũ khi có sự kiện đến trễ, tùy timestamp ghi.

### 8.2. Ghi có điều kiện với `IF NOT EXISTS`

~~~sql
INSERT INTO device_events_by_id (
    tenant_id, event_id, device_id, observed_at, payload
) VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

Đây là **lightweight transaction (LWT)**: Cassandra thực hiện so sánh/ghi có điều kiện và trả thông tin `[applied]`. Nếu `[applied] = false`, client phải đọc/đối chiếu nội dung hiện có: cùng ID nhưng payload khác là xung đột, không được âm thầm công nhận là cùng event.

Giới hạn:

- `IF NOT EXISTS` chỉ chống trùng trong **phạm vi primary key của hàng**. Nếu cùng event ID xuất hiện dưới `tenantId` khác hoặc ở bảng partition theo ngày với bucket khác, đó có thể là hàng khác.
- LWT có chi phí điều phối đáng kể hơn ghi thường; chỉ dùng khi invariant và workload cần.
- LWT trên một hàng **không tạo giao dịch chung** giữa việc ghi bảng sự kiện và việc tăng một bộ đếm/tạo projection ở partition khác.
- Nếu lệnh trả timeout/unknown result, không suy ra `[applied]=false`. Tra cứu theo key và đối chiếu payload trước khi thực thi lại một hiệu ứng khác.

### 8.3. Chặn ghi cũ đè ghi mới

Đối với một projection cần phiên bản, có thể dùng compare-and-set phù hợp, ví dụ:

~~~sql
UPDATE device_state
SET status = ?, version = ?
WHERE tenant_id = ? AND device_id = ?
IF version = ?;
~~~

Service phải xác định version mới hợp lệ và cách xử lý kết quả không được áp dụng. Bảng `device_state` cần được thiết kế theo key phục vụ truy vấn và điều kiện. Với Cassandra, **upsert cùng primary key không tự ngăn sự kiện cũ ghi đè**. Cần hiểu write timestamps, phiên bản, cơ chế xử lý out-of-order và cấu hình consistency.

Nếu consumer xử lý sự kiện để tạo nhiều projection, không nên mặc định “Cassandra có LWT nên mọi side effect đều exactly once”. Tách trách nhiệm: định danh sự kiện nguồn ổn định, cập nhật từng projection idempotent, checkpoint/retry và đối soát khi lỗi.

## 9. Neo4j: MERGE, uniqueness và transaction callback

Trong graph, một yêu cầu như “theo dõi người dùng U-2” có thể tạo quan hệ. Ta muốn retry không nhân bản cạnh, đồng thời không tăng bộ đếm hai lần.

### 9.1. MERGE có ích nhưng chưa phải toàn bộ hợp đồng

~~~cypher
MATCH (from:User {tenantId: $tenantId, userId: $fromId})
MATCH (to:User {tenantId: $tenantId, userId: $toId})
WHERE from.userId <> to.userId
MERGE (from)-[:FOLLOWS]->(to)
~~~

Truy vấn thể hiện “nếu có quan hệ phù hợp thì dùng lại; nếu chưa thì tạo”. Tuy nhiên:

- Các node đầu mút phải có định danh và constraint rõ ràng, không lấy tenant từ body không tin cậy.
- Với những request chạy đồng thời, **MERGE đơn lẻ không phải lời bảo đảm tuyệt đối cho mọi quan hệ không trùng** nếu thiếu ràng buộc/chiến lược concurrency phù hợp.
- Thêm `SET from.followCount = from.followCount + 1` sau `MERGE` sẽ cộng ở **mỗi lần gọi**, kể cả khi cạnh đã có.
- Quan hệ logic và counter dẫn xuất cần được cập nhật theo quy tắc riêng, hoặc tái tính từ graph khi khả thi.

Nếu ý định nghiệp vụ cần ID riêng, có thể tạo node request/operation với unique constraint:

~~~cypher
CREATE CONSTRAINT follow_request_unique IF NOT EXISTS
FOR (r:FollowRequest)
REQUIRE (r.tenantId, r.requestId) IS UNIQUE;
~~~

Trong một Neo4j transaction, kiểm tra request record và fingerprint; nếu là key mới, tạo record và effect tương ứng; nếu trùng, trả kết quả cũ; nếu payload khác, báo xung đột. Unique constraint là lớp chống race giữa các transaction, nhưng vẫn phải thiết kế cách phân loại lỗi và đọc lại kết quả sau commit không rõ.

### 9.2. Callback transaction có thể được retry

Neo4j Java Driver có managed transaction API `session.executeWrite(tx -> ...)`. Driver có thể **chạy lại callback** trong một số lỗi transient thuộc diện retry. Vì vậy:

~~~java
// Ý tưởng: callback chỉ chứa thao tác Neo4j có thể retry an toàn.
try (var session = driver.session()) {
    String followId = session.executeWrite(tx -> {
        // Truy vấn Cypher có parameter, kiểm tra requestId/constraint.
        // Trả ID đã commit hoặc ID ổn định.
        return createOrReadFollowWithinTransaction(tx, command);
    });
    // Việc gửi email/HTTP ở ngoài callback và có cơ chế dedup/outbox riêng.
    return followId;
}
~~~

Đây là mã **minh họa ý tưởng**, hàm `createOrReadFollowWithinTransaction` cần được ứng dụng triển khai. Không thực hiện gửi email, gọi thanh toán, phát thông điệp ngoài database hoặc random ID mới không kiểm soát ngay trong callback: khi callback chạy lại, tác dụng phụ có thể xảy ra nhiều lần dù transaction cũ bị rollback.

Với neo4j graph lớn, nếu việc tạo quan hệ làm thay đổi nhiều node/counter, transaction phải bảo vệ invariant tương ứng; không lấy “một session an toàn dùng theo từng request” làm bằng chứng nghiệp vụ đã idempotent.

## 10. Java service: xác định request ID, payload và kết quả ở một nơi

Một thiết kế rõ ràng tách ba trách nhiệm:

1. **Boundary:** validate key và payload; lấy tenant/subject từ authentication context.
2. **Service:** xác định operation scope + fingerprint; đọc/ghi ledger, phân loại duplicate/xung đột, xử lý retry và kết quả không rõ commit.
3. **Repository:** thực hiện thao tác nguyên tử/transaction trong phạm vi database có thẩm quyền, ánh xạ lỗi driver thành trạng thái nghiệp vụ.

Java 17 record minh họa command bất biến:

~~~java
import java.util.Objects;
import java.util.UUID;

public record ReserveCommand(
        String tenantId,
        UUID requestId,
        String sku,
        int quantity
) {
    public ReserveCommand {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(sku);
        if (tenantId.isBlank() || sku.isBlank()
                || quantity < 1 || quantity > 20) {
            throw new IllegalArgumentException("invalid reservation");
        }
    }
}
~~~

Chuỗi request điển hình:

~~~text
POST /reservations, Idempotency-Key=K
          |
          v
validate input, authorization, scope K
          |
          v
canonicalize command -> fingerprint F
          |
          v
find committed idempotency record
          |
     +----+-----------------------+
     |                            |
record K exists                  K not found
     |                            |
     +-- F differs -> CONFLICT     +-- attempt atomic transaction
     |                                     |
     +-- F same -> return stored           +-- commit -> store outcome
                   outcome                 +-- duplicate/race -> reread K
                                           +-- unknown commit -> reconcile K
~~~

**Nên tránh một method “retry vô hạn cho tới khi database chấp nhận”.** Service cần tổng deadline, giới hạn số lần thử, backoff có jitter và đường đi rõ ràng cho trường hợp in-flight/unknown result. Nếu không thể xác nhận trạng thái kịp thời, API có thể trả một trạng thái chưa xác định/đang xử lý với ID để client tra cứu sau, thay vì khẳng định thất bại và khuyến khích tạo requestId mới.

### 10.1. Request ID khác entity ID

`requestId` nhận diện **ý định thực hiện**; `reservationId` là **tài nguyên được tạo**. Một request có thể tạo một entity, nhiều entity hoặc không tạo entity nào. Hai ID có thể được suy ra từ nhau nếu hợp đồng định danh cho phép, nhưng không nên ngầm đồng nhất chúng.

Nếu tạo entity ID ngẫu nhiên:

- Tạo ID một lần trước callback có thể retry trong cùng một transaction.
- Lưu entity ID vào ledger đã commit để các lần HTTP retry nhận **cùng kết quả**.
- Đặt unique constraint cho business key và request scope; đừng chỉ hy vọng xác suất UUID trùng cực thấp sẽ tự xử lý duplicate.

### 10.2. Lưu response hay chỉ lưu entity ID?

Hai cách phổ biến:

| Cách lưu | Lợi ích | Đánh đổi |
|---|---|---|
| Lưu status + response body đã xác nhận | Retry trả kết quả giống lần đầu, dễ hiểu với client | Dung lượng lớn; phải kiểm soát thông tin nhạy cảm, phiên bản schema, retention |
| Lưu outcome + entity ID và dựng response khi đọc lại | Ít dữ liệu hơn, dễ thích ứng dữ liệu hiện tại | Response có thể khác nếu entity thay đổi; phải quy định rõ hợp đồng “kết quả đã tạo” hay “trạng thái hiện tại” |

Nếu API hứa **phát lại đúng status/body**, cần lưu đủ dữ liệu để thực hiện lời hứa. Nếu chỉ hứa “cùng một reservation ID”, hãy ghi rõ response lần retry có thể phản ánh trạng thái mới hơn của reservation.

## 11. Outbox và consumer: tránh phát sự kiện và áp dụng projection hai lần

Ghi một đơn hàng ở MongoDB và phát message sang Cassandra/Neo4j là ví dụ phổ biến:

~~~mermaid
flowchart LR
    A["Java API: ghi đơn"]
    B["MongoDB: orders + outbox\ncùng transaction"]
    C["Outbox relay"]
    D["Broker / event delivery"]
    E["Consumer Cassandra"]
    F["Consumer Neo4j"]
    A --> B --> C --> D
    D -->|"có thể giao lại"| E
    D -->|"có thể giao lại"| F
~~~

**Transactional outbox** giúp bảo đảm thay đổi ở nguồn gốc và bản ghi sự kiện cần phát cùng được commit trong một database transaction. Nhưng relay có thể crash sau khi publish và trước khi đánh dấu “đã phát”; cùng event có thể được publish lại. Consumer cần tự giữ idempotency theo **`eventId`** và/hoặc sử dụng thao tác cập nhật projection có điều kiện theo **`aggregateVersion`**.

Ví dụ consumer tăng tổng doanh thu:

~~~text
Nhận OrderPaid(eventId=E-8, orderId=O-108, version=4, amount=50000)

Sai:
  totalRevenue += 50000   // message phát lại -> cộng hai lần

Đúng theo thiết kế có nguồn:
  Nếu E-8 đã áp dụng cho projection này -> bỏ qua/return success.
  Nếu chưa áp dụng:
    Ghi dấu đã xử lý E-8 và cập nhật projection nguyên tử
    trong cùng phạm vi transaction/atomic unit có hỗ trợ.
  Nếu chưa thể làm nguyên tử:
    Dùng mô hình projection idempotent theo orderId/version hoặc
    cơ chế đối soát và phục hồi được định nghĩa rõ.
~~~

Nếu lưu `processed_events` ở một database, còn tăng doanh thu ở database khác, vẫn có cửa sổ lỗi giữa hai lệnh. Việc checkpoint message cũng phải theo thứ tự phù hợp: **không ack “đã xong” trước khi hiệu ứng bắt buộc được xác nhận theo hợp đồng**. Ngược lại, ack sau xử lý không bảo đảm message sẽ không lặp; consumer phải chịu được replay.

### 11.1. Độ mới và thứ tự cũng là một phần của tính đúng đắn

Idempotency ngăn một event được áp dụng hai lần; nó **không tự giải quyết đảo thứ tự**:

~~~text
E1: OrderStatusChanged(version=7, status=PAID)
E2: OrderStatusChanged(version=8, status=CANCELLED)

Consumer xử lý E2 trước rồi nhận E1:
  Nếu upsert vô điều kiện, projection quay về PAID (sai).
~~~

Projection cần kiểm tra version/sequence, áp dụng khi thứ tự hợp lệ hoặc có cách xây dựng lại khi thiếu sự kiện. Với một phép tăng tổng độc lập, còn phải bảo đảm phép tăng và dấu event đã xử lý không tách rời gây duplicate. Hãy phân biệt **deduplication**, **ordering** và **convergence**.

## 12. Retry policy: khi nào thử lại, khi nào cần đối chiếu?

| Trường hợp | Có thể retry? | Điều kiện |
|---|---|---|
| Đọc theo key, không tác dụng phụ | Thường có thể | Deadline, consistency, tải backend và giới hạn số lần |
| Gán cùng giá trị với điều kiện phù hợp | Thường có thể | Không phát thêm side effect; bảo đảm về version/timestamp |
| `INCR`/`$inc` hoặc tạo entity mới | Chỉ khi có thiết kế idempotency | Dùng request/event ID, ledger, atomicity và replay outcome |
| Timeout sau lệnh ghi | **Không retry mù quáng** | Kết quả commit chưa rõ; tra cứu/reconcile trước |
| Unique constraint conflict | Không retry vô hạn | Đọc record hiện có, so fingerprint; trả kết quả cũ hoặc conflict |
| Transaction transient abort | Có thể theo hướng dẫn driver | Callback không có tác dụng phụ bên ngoài, toàn bộ công việc được retry an toàn |
| Xung đột business version | Không tự ép ghi | Trả conflict hoặc tính toán lệnh mới theo nghiệp vụ |
| Broker redelivery | Phải chịu được lặp | Consumer idempotent; lưu tiến độ và đối chiếu |
| Database overload/pool exhausted | Retry có giới hạn, có khi nên fail fast | Backoff/jitter, circuit breaker, queue và concurrency limit |

**Hai lớp retry có thể nhân số lần thực thi.** Ví dụ HTTP client retry 3 lần, service retry 3 lần và driver cũng retry: việc đếm nỗ lực không đơn giản là “tối đa 3” nữa. Cần phối hợp retry policy theo một deadline chung và theo dõi số lượt thử ở từng lớp.

Không gửi log “thanh toán thất bại” cho client chỉ vì driver trả network timeout nếu nghiệp vụ vẫn đang kiểm tra trạng thái commit. Phân biệt **từ chối nghiệp vụ đã xác nhận**, **lỗi tạm thời** và **kết quả chưa biết** trong API/monitoring.

## 13. Kiểm thử thao tác lặp và các cửa sổ lỗi

### 13.1. Ma trận kiểm thử tối thiểu

| Kịch bản | Hành vi mong muốn |
|---|---|
| Gửi 2 lần cùng `requestId`, payload giống nhau | Một hiệu ứng nghiệp vụ; trả lại outcome đã lưu |
| Gửi cùng `requestId` nhưng đổi quantity/số tiền | Trả conflict, không thực thi ý định mới |
| Hai request cùng key đến đồng thời | Unique constraint/transaction chọn một; request còn lại đọc kết quả hoặc nhận trạng thái đang xử lý rõ ràng |
| Hai request **khác key**, cùng SKU/số lượng | Xử lý như hai ý định độc lập; không dedup nhầm |
| Crash **trước** commit | Có thể retry và áp dụng một lần, không tồn tại một hiệu ứng nửa vời trong phạm vi transaction |
| Crash **sau** commit, trước HTTP response | Retry tìm thấy kết quả cũ, không ghi lại |
| Driver trả “unknown commit” | Tra cứu trạng thái đã commit với deadline; không mặc định thất bại |
| Redis lock/dedup key hết TTL | Không áp dụng lại hiệu ứng nguồn gốc khi ledger có thẩm quyền còn ghi nhận |
| Broker redelivery sau consumer đã ghi | Projection không tăng đúp hay tạo quan hệ trùng |
| Hai event đến ngược version | Projection không bị lùi trạng thái |
| Đổi phiên bản schema/payload | Fingerprint và cách dựng response vẫn tuân theo hợp đồng version |
| Rebuild projection từ lịch sử | Kết quả cuối trùng với dữ liệu nguồn, không nhân bản hiệu ứng |

### 13.2. Kiểm thử có ý nghĩa tại đúng điểm lỗi

Để phát hiện lỗi thật, hãy chủ động mô phỏng sự cố **giữa các bước**:

1. Sau khi MongoDB commit nhưng trước khi HTTP server gửi response.
2. Sau khi outbox relay publish nhưng trước khi nó lưu checkpoint.
3. Sau khi consumer cập nhật projection nhưng trước khi ack message.
4. Khi hai request cùng key chạy song song và đều đọc “ledger chưa tồn tại”.
5. Khi Redis cache/dedup state biến mất do TTL, restart hoặc failover.

Đừng chỉ mock repository rồi gọi cùng một method hai lần trong cùng luồng: mock thường không tái hiện được transaction conflict, replica lag, race và lỗi commit không rõ kết quả. Nên có integration test với các phiên bản database/driver thực tế và kiểm chứng bất biến cuối cùng.

Ví dụ kiểm thử lặp với tồn kho ban đầu `8` và request giữ `3`:

~~~text
Lần 1: POST key=K, quantity=3 -> reservation R-17, còn 5
Lần 2: POST key=K, quantity=3 -> R-17, vẫn còn 5
Lần 3: POST key=K, quantity=4 -> CONFLICT, vẫn còn 5
Lần 4: POST key=K2, quantity=3 -> reservation R-18, còn 2
~~~

Đó là hành vi mong muốn **nếu** nguồn dữ liệu, ledger và transaction đã được thiết kế như trên. Chỉ thấy status HTTP `201` không chứng minh hệ thống đúng; cần kiểm tra số reservation, inventory thực, key/fingerprint và bản ghi sự kiện đã phát.

### 13.3. Chỉ số vận hành

- Số request có idempotency key mới, số duplicate cùng payload, số key xung đột payload.
- Tỷ lệ request đang xử lý quá lâu, tuổi của `PROCESSING`/lease và số lần recovery.
- Số lần timeout/unknown commit, thời gian reconcile và số thao tác chưa xác định kết quả.
- Số lần MongoDB unique conflict/transaction retry, Redis script replay, Cassandra LWT `[applied]=false`, Neo4j transaction retry.
- Số message broker redelivery, độ trễ outbox, độ lệch projection, số lần event bị bỏ qua vì đã xử lý hoặc vì version cũ.
- Phân bố TTL/retention, dung lượng ledger và tỷ lệ yêu cầu đến sau khi key đã hết hạn.

Đặt correlation ID và request/event ID trong trace/log ở mức thích hợp, nhưng không ghi dữ liệu nhạy cảm hoặc key không tin cậy nguyên văn khi có nguy cơ tiết lộ. Có thể cần hash ID trước khi đưa vào hệ thống quan sát.

## 14. Bài tập phân tích

**Tình huống A — MongoDB.** Dịch vụ ghi `$inc: { available: -1 }` rồi trả timeout. Client retry cùng request ID, nhưng server thực hiện `$inc` thêm một lần. Vì sao kết quả sai và cần thêm gì?

**Đáp án:** `$inc` không idempotent. Cần giữ ổn định request ID, lưu dấu và kết quả của ý định đó trong cùng transaction/atomic unit với việc giảm tồn kho, rồi tra cứu khi duplicate hoặc commit chưa rõ. Cập nhật có điều kiện giúp không âm, nhưng tự nó chưa bảo đảm một request không trừ hai lần khi vẫn còn đủ tồn.

**Tình huống B — Redis.** Sử dụng `SET idem:K 1 NX EX 60` rồi gọi dịch vụ thanh toán ngoài Redis. Nếu thanh toán thành công nhưng tiến trình chết trước khi lưu kết quả, liệu key Redis giải quyết triệt để không?

**Đáp án:** Không. Hết TTL có thể kích hoạt thanh toán lần nữa; Redis và cổng thanh toán không có giao dịch chung. Cần idempotency key được chính cổng thanh toán hỗ trợ nếu có, cùng ledger và quy trình đối chiếu trạng thái thanh toán có thẩm quyền.

**Tình huống C — Cassandra.** Bảng `events_by_day` có primary key `((device_id, day), event_time, event_id)`. Producer gửi lại cùng event ID nhưng writer tính `day` theo thời gian nhận mới, đổi từ ngày hôm qua sang hôm nay. Upsert có chống trùng không?

**Đáp án:** Không, vì primary key đã khác. Bucket phải theo cùng quy tắc ổn định; nếu event ID cần duy nhất trên nhiều partition phải có cơ chế dedup/định danh riêng.

**Tình huống D — Neo4j.** Cypher dùng `MERGE` để tạo quan hệ `FOLLOWS` rồi mỗi lần chạy đều tăng `followCount`. Retry có idempotent không?

**Đáp án:** Không. Có thể quan hệ logic không thay đổi nhưng bộ đếm vẫn tăng. Tách đếm từ dữ liệu graph, chỉ tăng khi thực sự tạo mới trong transaction có bảo vệ concurrency, hoặc dùng cơ chế ledger/đối soát phù hợp.

**Tình huống E — Hai lần mua hợp lệ.** Người dùng mua cùng SKU với số lượng 1 lúc 9:00 và 9:05. Nếu server dedup theo hash `(user, SKU, quantity)` trong một ngày, chuyện gì xảy ra?

**Đáp án:** Đơn hàng thứ hai bị gộp nhầm. Idempotency key phải đại diện cho **một ý định nghiệp vụ**, không chỉ các tham số trùng nhau. Mỗi lần mua mới dùng key mới; mọi retry của một lần mua giữ nguyên key cũ.

**Tình huống F — Consumer.** Consumer cập nhật một projection rồi crash trước khi ack. Broker phát lại sự kiện, consumer thấy `eventId` đã xử lý ở một cache Redis nhưng cache vừa hết TTL. Có thể tăng doanh thu lần hai không?

**Đáp án:** Có. Dấu đã xử lý cần đủ độ bền và cùng ranh giới nguyên tử với tác dụng phụ, hoặc projection phải idempotent theo khóa/phiên bản từ nguồn và có quy trình khôi phục/đối soát. Cache ngắn hạn không thay thế ledger bền vững.

## 15. Checklist thiết kế và ghi nhớ

Khi review một thao tác ghi trong Java, hãy trả lời:

1. **Điều gì được coi là cùng một ý định?** Key ở đâu, ai sinh, được giữ ổn định qua retry, scope theo tenant/operation thế nào?
2. **Payload khác nhưng key giống nhau xử lý ra sao?** Fingerprint bao gồm đủ trường nghiệp vụ chưa?
3. **Hiệu ứng có tự idempotent không?** Có `INCR`, `$inc`, phát email, sinh ID mới hoặc cập nhật timestamp mỗi lần không?
4. **Ranh giới commit ở đâu?** Ledger và hiệu ứng có cùng transaction/atomic unit không? Nếu không, kế hoạch đối soát là gì?
5. **Nếu timeout ngay sau commit thì sao?** Có cách tra cứu kết quả đã xác nhận mà không áp dụng lại hiệu ứng không?
6. **Khi trùng đồng thời?** Unique constraint, conditional write hoặc script có ngăn hai người cùng “giành quyền” thành công không?
7. **Retry trong bao lâu?** TTL/retention có bao phủ thời gian phát lại và khôi phục không?
8. **Khi event đến trễ/đảo thứ tự?** Consumer bảo vệ version và tránh cộng tác dụng phụ hai lần ra sao?
9. **Có thể kiểm chứng?** Integration test có gây lỗi giữa commit và phản hồi, giữa xử lý và ack, cũng như nhiều request cùng key không?

**Điểm cốt lõi:** Gọi lặp là hành vi bình thường của hệ phân tán. Thao tác “đọc rồi ghi”, bộ đếm, tạo tài nguyên, transaction callback và event consumer đều phải có hợp đồng rõ về **nhận diện ý định**, **phạm vi nguyên tử**, **trả kết quả đã ghi**, **retry có giới hạn** và **phục hồi sau lỗi**. Chỉ khi đó ứng dụng Java làm việc với MongoDB, Redis, Cassandra và Neo4j mới giữ đúng hành vi khi thao tác được gọi lại.
