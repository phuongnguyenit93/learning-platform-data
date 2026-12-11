# Dữ liệu thay đổi giữa các trang và xử lý bản ghi trùng

## 1. Bài toán: nhiều HTTP response không tự tạo thành một bộ dữ liệu nhất quán

Bài thuộc chương **Phân trang và tổng hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng tới thiết kế HTTP client tin cậy: xây URI, header, phương thức và phản hồi; xác thực; timeout và retry; quản lý kết nối; quan sát; và kiểm thử các tình huống mạng bất thường.

Một client thường phải gọi nhiều lần để lấy đủ đơn hàng, giao dịch, sự kiện hoặc bản ghi từ Partner API. Tuy nhiên, trong khi client đang chuyển từ trang 1 sang trang 2, dữ liệu của server **vẫn có thể được thêm, sửa, xóa hoặc đổi thứ tự**. Khi đó:

- Một bản ghi có thể xuất hiện ở hai trang.
- Một bản ghi có thể bị bỏ qua hoàn toàn.
- Bản ghi cùng ID có thể xuất hiện ở các phiên bản khác nhau.
- Tổng `totalElements`/`totalPages` có thể thay đổi giữa các response.
- Retry một trang có thể nhận nội dung khác dù request URI giống hệt.
- Kết quả tổng hợp, thống kê hoặc đồng bộ có thể sai dù từng HTTP request đều trả 200.

**Ý chính:** Phân trang là cách truyền dữ liệu thành nhiều phần, **không phải cam kết snapshot nhất quán**. Để xử lý chính xác, cần đọc rõ hợp đồng API, giữ thứ tự ổn định, chọn checkpoint phù hợp và khử trùng lặp theo định danh nghiệp vụ.

Sau bài này, bạn có thể:

1. Giải thích vì sao offset/limit bị dịch trang khi bản ghi được thêm hoặc xóa.
2. So sánh offset, keyset, opaque cursor, snapshot và high-water mark.
3. Thiết kế ordering có tie-breaker và quy tắc next cursor nhất quán.
4. Khử trùng lặp theo ID/scope, phân biệt duplicate và phiên bản mới của cùng entity.
5. Xác định khi nào có thể bảo đảm “mỗi bản ghi một lần” và khi nào chỉ có thể bảo đảm eventual convergence.
6. Xử lý retry, timeout, cursor expiry, giới hạn memory, checkpoint và cancellation.
7. Triển khai consumer với Spring RestClient hoặc WebClient và kiểm thử dữ liệu thay đổi giữa các trang.

**Phạm vi ví dụ:** Java 17+, Spring Framework 6.x / Spring Boot 3.x, HTTP JSON API. Ký hiệu `nextCursor`, `snapshotId`, `version`, `updatedAt` là hợp đồng minh họa; không phải mọi API thực tế đều trả các trường này. Hãy áp dụng đúng semantics của upstream và phiên bản thư viện dự án.

## 2. Offset pagination có thể lặp hoặc bỏ sót bản ghi

Giả sử Partner Orders API sắp xếp `created_at DESC` và chia mỗi trang 3 bản ghi:

```http
GET /orders?limit=3&offset=0 HTTP/1.1
Host: partner.example.com
Authorization: Bearer <access-token>
```

Tại thời điểm đầu:

| Vị trí | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| ID | 10 | 9 | 8 | 7 | 6 | 5 |

Client nhận trang 1: **[10, 9, 8]**.

### 2.1. Insert đầu danh sách tạo duplicate

Trước khi client gọi `offset=3`, có đơn hàng mới ID 11. Danh sách trở thành:

| Vị trí | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|
| ID | 11 | 10 | 9 | 8 | 7 | 6 | 5 |

Trang 2 với `offset=3` trả **[8, 7, 6]**. ID 8 đã có ở trang 1, nên client nhận duplicate. Nếu client cộng doanh thu mọi phần tử mà không khử trùng, kết quả bị tính hai lần.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Partner API
    participant D as Database
    C->>P: GET offset=0 limit=3
    P-->>C: [10, 9, 8]
    D->>D: Insert 11 ở đầu thứ tự
    C->>P: GET offset=3 limit=3
    P-->>C: [8, 7, 6]
    Note over C: 8 xuất hiện 2 lần
```

### 2.2. Delete trước ranh giới tạo bản ghi bị bỏ sót

Nếu thay vì insert, ID 10 bị xóa sau khi client nhận trang 1, danh sách thành:

| Vị trí | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| ID | 9 | 8 | 7 | 6 | 5 |

Trang 2 `offset=3` trả **[6, 5]**. ID 7 chưa từng xuất hiện ở trang 1 nhưng đã bị đẩy sang vị trí 2, nên bị bỏ sót.

**Deduplication chỉ sửa được duplicate, không khôi phục bản ghi đã bị bỏ qua.** Một `Set` ID giúp lọc 8 lặp, nhưng không thể tự suy ra cần đi tìm 7. Muốn đạt yêu cầu đầy đủ, client cần cơ chế ổn định tập dữ liệu hoặc đồng bộ thay đổi bổ sung.

### 2.3. Update thứ tự cũng gây dịch trang

Giả sử sắp xếp theo `updated_at DESC`. Khi ID 5 được cập nhật, nó nhảy từ cuối lên đầu. Với offset paging, một bản ghi có thể biến mất khỏi các trang còn lại hoặc xuất hiện lại trong các trang đã đọc. Việc dùng `updated_at` như sort key đòi hỏi chiến lược xử lý record di chuyển và version, không chỉ thêm `ORDER BY`.

### 2.4. Total count không phải snapshot

Một API có thể trả:

```json
{
  "items": [{"id": "10"}, {"id": "9"}, {"id": "8"}],
  "page": 0,
  "size": 3,
  "totalElements": 6,
  "totalPages": 2
}
```

Nếu dữ liệu thay đổi, `totalElements` ở trang sau có thể là 7 hoặc 5. Không coi `totalPages=2` từ response đầu là bảo đảm sẽ bao phủ chính xác 6 bản ghi ban đầu. Ngay cả khi giá trị count không đổi, tập ID bên trong vẫn có thể thay đổi do một insert và một delete.

## 3. Điều cần định nghĩa trước khi chọn kỹ thuật phân trang

Khái niệm “lấy hết dữ liệu” có nhiều nghĩa. Cần thống nhất mục tiêu nghiệp vụ.

| Mục tiêu | Cần gì? | Giới hạn cần chấp nhận |
|---|---|---|
| Hiển thị danh sách cho người dùng | Thứ tự hợp lý, không duplicate trong UI, tải nhanh | Có thể chấp nhận item mới xuất hiện ở lần làm mới |
| Export chính xác tại thời điểm T | Snapshot nhất quán hoặc export job tạo dữ liệu bất biến | Có thể tốn storage/processing, token snapshot hết hạn |
| Đồng bộ dữ liệu liên tục | Cursor/change feed, watermark, version, tombstone | Phải xử lý late events và replay |
| Quét toàn bộ catalog để làm cache | Keyset + high-water + upsert/dedup | Không bảo đảm snapshot nếu record được sửa/xóa trong lúc quét |
| Tính tổng tiền/báo cáo tài chính | Snapshot/report endpoint hoặc server-side aggregation | Client tự cộng trang “live” dễ sai |
| Xử lý sự kiện từ API page | Event ID + durable checkpoint + idempotent side effect | At-least-once delivery, cần chống xử lý trùng |

Phải trả lời được các câu hỏi:

- API trả **bản ghi hiện tại** hay **event lịch sử**?
- Cần tất cả bản ghi **tại một thời điểm** hay chỉ tiến dần tới trạng thái mới nhất?
- Item có unique ID ổn định toàn cục hay chỉ trong tenant/account?
- Có version/sequence/ETag hoặc change token không?
- Sort key có bất biến không? Bản ghi có thể bị xóa không?
- Cursor có gắn với filter, sort, user/tenant và thời gian sống không?
- Retry một cursor có replay cùng page hay chỉ là vị trí duyệt?
- Có endpoint full snapshot/change feed/delete tombstone không?

**Không thể hứa exactly-once hoặc snapshot consistency nếu upstream chỉ cung cấp offset pages trên một tập dữ liệu đang thay đổi.** Client phải lựa chọn consistency model thực tế và mô tả rõ trong hợp đồng.

## 4. So sánh các chiến lược phân trang

| Cơ chế | Request tiếp theo | Điểm mạnh | Rủi ro/điều kiện |
|---|---|---|---|
| Offset/limit | `offset += limit` | Dễ hiểu, có thể nhảy tới trang N | Insert/delete trước offset gây duplicate/skip; offset lớn có thể tốn DB |
| Page number | `page += 1` | Hợp UI trang số | Về bản chất thường tương tự offset, không tự nhất quán |
| Keyset/seek | Điều kiện sau khóa cuối `(createdAt, id)` | Ổn định hơn khi insert ở đầu, hiệu quả với index | Sort key phải có thứ tự tổng quát; update/delete/late inserts vẫn cần xử lý |
| Opaque cursor | Gửi `nextCursor` server trả về | Server có thể giữ vị trí, bộ lọc, snapshot | Không biết semantics nếu contract không ghi; token có thể hết hạn |
| Snapshot token | `snapshotId` + cursor | Các trang cùng nhìn một tập dữ liệu cố định nếu server thực thi thật | Snapshot có TTL/quota; cần server hỗ trợ |
| Change feed / CDC | `sinceSequence`/`nextChangeToken` | Phù hợp sync liên tục, xử lý update/delete | Có replay, retention, ordering và backfill riêng |
| Export job | `POST /exports`, nhận operation ID và file cố định | Dữ liệu lớn, kết quả cố định khi job hoàn tất | Workflow async, polling, download/cleanup, quyền truy cập |

**Đừng đồng nhất “có cursor” với “có snapshot”.** Cursor có thể chỉ mã hóa vị trí cuối cùng trong tập live; muốn snapshot cần server cam kết cùng phiên bản dữ liệu trên toàn bộ traversal.

## 5. Keyset pagination với thứ tự tổng quát

Giả sử server dùng một trường bất biến `created_at` và khóa ID duy nhất trong tenant. Sắp xếp:

```sql
SELECT id, created_at, status, amount_minor
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

Sau trang đầu, bản ghi cuối có cặp `(created_at, id) = (T8, 8)`. Trang tiếp theo phải chỉ lấy các bản ghi **nhỏ hơn cặp này** theo thứ tự:

```sql
SELECT id, created_at, status, amount_minor
FROM orders
WHERE tenant_id = :tenantId
  AND (
      created_at < :lastCreatedAt
      OR (created_at = :lastCreatedAt AND id < :lastId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

Với PostgreSQL hoặc DB hỗ trợ row-value comparison tương ứng, có thể viết `(created_at, id) < (:lastCreatedAt, :lastId)` nếu semantics so sánh kiểu dữ liệu đúng. Trên DB khác, dùng điều kiện logic tường minh.

### 5.1. Vì sao cần ID làm tie-breaker?

Nếu chỉ sort theo `created_at DESC`, nhiều đơn hàng tạo cùng mili giây có cùng timestamp. Database không bắt buộc trả các hàng có khóa sort bằng nhau theo một thứ tự ổn định. Một page có thể kết thúc giữa nhóm timestamp đó; trang sau dùng `created_at < lastTimestamp` sẽ bỏ qua các record cùng timestamp.

Dùng **(created_at, id)** bảo đảm thứ tự tổng quát nếu `id` là duy nhất và cả hai trường có ordering được định nghĩa rõ. Nếu ID là UUID dạng string, cần xác định thứ tự database dùng để so sánh với thứ tự mã hóa cursor; không mặc định lexicographic và binary comparison tương đương trong mọi cấu hình/collation.

### 5.2. Keyset giảm drift nhưng không loại bỏ mọi thay đổi

Khi một item mới có khóa sort **lớn hơn cursor đã đi qua**, keyset không nhảy offset và do đó không lặp item ở ranh giới chỉ vì insert phía trước. Nhưng:

- Nếu bản ghi mới được thêm với timestamp cũ hơn cursor (backdated), nó có thể lọt vào các trang chưa đọc.
- Nếu bản ghi đang ở trang chưa đọc bị xóa, nó không được trả.
- Nếu sort key `updated_at` đổi sau khi một bản ghi đã được đọc, nó có thể di chuyển và được nhìn thấy lại hoặc không bao giờ được nhìn thấy.
- Nếu bộ lọc `status=ACTIVE` thay đổi, bản ghi có thể ra/vào tập giữa traversal.
- Nếu consumer cần ảnh chụp tại thời điểm T, keyset live **không đủ**.

Muốn keyset đáng tin, chọn khóa **bất biến hoặc có quy tắc version rõ**, cộng watermark/snapshot hoặc change-feed theo yêu cầu nhất quán.

### 5.3. Upper watermark khóa phạm vi ban đầu, không khóa snapshot

Client có thể lấy `max(created_at, id)` khi bắt đầu làm **upper bound** rồi duyệt:

```sql
WHERE tenant_id = :tenantId
  AND (created_at, id) <= (:upperCreatedAt, :upperId)
  AND (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

Điều này loại các insert mới **có khóa lớn hơn upper bound**. Nhưng không ngăn record bị xóa, update làm đổi filter, hoặc insert muộn với timestamp cũ. Một upper watermark chỉ giới hạn vùng khóa; **không bảo đảm snapshot**.

## 6. Cursor do server cấp: không tự diễn giải token

Nhiều API trả response:

```json
{
  "items": [
    {
      "id": "ord-140",
      "version": 4,
      "updatedAt": "2026-12-10T10:11:12Z"
    },
    {
      "id": "ord-139",
      "version": 1,
      "updatedAt": "2026-12-10T10:10:45Z"
    }
  ],
  "nextCursor": "opaque-page-token-xyz",
  "snapshotId": "snapshot-20261210-1"
}
```

Client phải coi `nextCursor` là **opaque**:

1. Gửi lại nguyên giá trị qua query parameter hoặc header theo hợp đồng.
2. Không decode/base64 rồi sửa offset hoặc timestamps.
3. Không tự suy ra next cursor từ ID item cuối nếu server đã cấp token riêng.
4. Không tái sử dụng token với filter/sort/tenant khác.
5. Không ghi token chứa thông tin nhạy cảm vào URL log hoặc tracing public.
6. Xử lý token hết hạn/không hợp lệ bằng policy restart hoặc reconciliation, không bỏ qua trang lỗi.

### 6.1. Cấu trúc request và response minh họa

```http
GET /orders?limit=100&status=ACTIVE HTTP/1.1
Host: partner.example.com
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":"ord-140","version":4}],"nextCursor":"C-2","snapshotId":"S-1"}
```

```http
GET /orders?limit=100&status=ACTIVE&cursor=C-2&snapshotId=S-1 HTTP/1.1
Host: partner.example.com
Authorization: Bearer <access-token>
```

Phía server cần định nghĩa:

- `nextCursor == null` hoặc field vắng mặt có nghĩa traversal kết thúc hay không?
- Có thể trả `items=[]` nhưng vẫn có `nextCursor` không?
- Cursor có gắn với token/session/tenant hay không?
- Snapshot tồn tại bao lâu và bị invalid khi nào?
- Retry cùng cursor có trả cùng page hay chỉ một page tương đương?
- Kích thước tối đa mỗi page và độ ổn định của ordering?
- Có thể đổi `limit` giữa các page không?

**Đừng dừng chỉ vì `items` rỗng nếu contract nói nextCursor còn tồn tại.** Ngược lại, phải có guard chống cursor lặp vô hạn, page count vượt hạn và dữ liệu lỗi.

### 6.2. Cursor không phải authorization

Một opaque token không tự là credential. Backend phải authenticate/authorize từng request, kiểm tra tenant/scope/filter tương ứng. Nếu cursor chứa vị trí nội bộ, server cần ký/kiểm soát integrity hoặc lưu state server-side để caller không tự nâng quyền bằng cách sửa token. Client không được gửi cursor của tenant A trong request tenant B.

### 6.3. Cursor hết hạn là lỗi có ý nghĩa

Các API có thể dùng `400 Bad Request`, `404`, `409` hoặc `410 Gone` để báo cursor invalid/expired tùy hợp đồng. Phân biệt **lỗi vĩnh viễn của cursor** với HTTP 429/503 hoặc timeout tạm thời:

- Không retry một cursor expired vô hạn.
- Có snapshot API thì xin traversal mới.
- Có durable checkpoint/change feed thì resume theo cơ chế server hỗ trợ.
- Nếu đã ghi một phần kết quả, cần dedup/upsert/reconciliation trước khi làm lại.
- Nếu đang tạo export cần exact snapshot, **báo export thất bại và khởi động lại toàn bộ**, không âm thầm ghép dữ liệu từ hai snapshots khác nhau.

## 7. Khử trùng lặp: cần xác định bản ghi “giống nhau” nghĩa là gì

Một tập kết quả có thể có trùng lặp ở nhiều cấp độ:

| Loại trùng | Ví dụ | Key phù hợp |
|---|---|---|
| Cùng entity lặp giữa pages | Order `ord-42` xuất hiện ở page 1 và 2 | `(tenantId, orderId)` |
| Cùng entity nhưng version mới | `ord-42` version 3 rồi version 4 | Key entity + so sánh version |
| Cùng event bị replay | Event `evt-99` được gửi lại | `eventId` trong scope producer |
| Hai events khác nhau trên cùng entity | CREATED rồi UPDATED cho `ord-42` | Không được lọc theo order ID nếu cần giữ mọi event |
| Hai tenants cùng local ID | A/42 và B/42 | Phải kèm tenant/account scope |
| Cùng business intent qua retry | Payment request cùng idempotency key | Idempotency key theo tenant/operation, server phải enforce |

**Không dùng JSON equality hoặc hash body làm định danh chính.** Hai entity khác nhau có thể trùng nội dung; một entity có thể thay đổi body hoặc thứ tự field; timestamp có thể bị làm tròn. Dùng ID do API contract cam kết và phiên bản nếu cần.

### 7.1. Phân biệt distinct entity và latest-state merge

Với mục tiêu “danh sách unique orders”, có thể dùng một `Set<OrderKey>` để bỏ các ID đã thấy. Nhưng nếu record xuất hiện lại với version mới, bỏ nó ngay có thể giữ dữ liệu cũ.

Với mục tiêu “trạng thái hiện tại của mọi order”, nên dùng `Map<OrderKey, Order>` và chỉ thay giá trị khi version mới hơn.

Ví dụ:

```text
page 1: ord-42 version=3 amount=100
page 2: ord-42 version=4 amount=120

Dedup kiểu seen-ID: giữ version 3.
Upsert theo version: giữ version 4.
```

Ngay cả upsert theo version cũng chưa tạo snapshot nhất quán: các entity khác nhau có thể được đọc tại các thời điểm khác nhau. Nó chỉ tiến gần tới state mới nhất trong phạm vi dữ liệu đã quan sát.

### 7.2. Đơn vị dedup phải phù hợp với operation

Nếu consumer cần cộng tất cả event thanh toán, `eventId` là đơn vị chống lặp, **không phải paymentId**: một payment có thể có nhiều sự kiện hợp lệ như AUTHORIZED, CAPTURED, REFUNDED. Nếu consumer chỉ cần số payment hiện có, `paymentId` kết hợp tenant và trạng thái/version có thể phù hợp hơn.

Với webhook hoặc change feed, việc tạo side effect phải có **durable processed-event table** hoặc idempotency key ở hệ thống đích. Một Set trong RAM không bảo vệ khi process restart.

## 8. Java: khử trùng theo tenant và version có kiểm soát

Ví dụ này giữ phiên bản cao nhất quan sát được cho mỗi `(tenant, orderId)`. Version phải được upstream định nghĩa là **thứ tự tăng ổn định cho cùng entity**; không tự dùng timestamp không đáng tin làm version nếu upstream không cam kết.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public final class OrderAccumulator {

    public record OrderKey(String tenantId, String orderId) {}

    public record Order(
            String tenantId,
            String id,
            long version,
            String status,
            long amountMinor
    ) {}

    private final Map<OrderKey, Order> byKey = new LinkedHashMap<>();

    public void accept(String requestedTenant, Order incoming) {
        Objects.requireNonNull(incoming, "incoming");
        if (!requestedTenant.equals(incoming.tenantId())) {
            throw new SecurityException("Cross-tenant order in API response");
        }
        if (incoming.id() == null || incoming.id().isBlank()) {
            throw new IllegalArgumentException("Missing stable order ID");
        }

        OrderKey key = new OrderKey(incoming.tenantId(), incoming.id());

        byKey.merge(key, incoming, (previous, next) -> {
            if (next.version() > previous.version()) {
                return next;
            }
            if (next.version() < previous.version()) {
                return previous;
            }
            // Equal-version payload conflict must not be silently accepted.
            if (!previous.equals(next)) {
                throw new IllegalStateException(
                        "Conflicting order payload at same version");
            }
            return previous;
        });
    }

    public Map<OrderKey, Order> snapshot() {
        return Map.copyOf(byKey);
    }
}
```

Đoạn mã cố ý **không dùng JSON body làm key**, không bỏ version mới chỉ vì ID đã thấy và kiểm tra tenant của từng row. Nếu version có thể reset, dùng composite sequence/version do provider định nghĩa hoặc reconcile khi detect conflict. Nếu cần duy trì thứ tự hiển thị theo sort key, `LinkedHashMap` chỉ giữ insertion order của key đầu tiên, không tự sắp lại khi version mới xuất hiện; hãy sắp xếp kết quả sau khi merge theo yêu cầu UI.

### 8.1. Dung lượng bộ nhớ của dedup

Giữ tất cả ID trong `HashSet` hoặc tất cả objects trong `Map` có độ phức tạp bộ nhớ **O(số ID duy nhất)**. Với vài chục nghìn record, đây có thể là lựa chọn đơn giản; với hàng chục triệu record, memory không còn hợp lý.

Các phương án:

- **Database unique constraint** `(tenant_id, order_id)` và upsert theo version.
- Disk-backed key-value store hoặc embedded database cho batch export dài.
- Partition theo tenant/range và xử lý nhiều đợt, có checkpoint.
- Stream vào sink idempotent thay vì giữ cả tập dữ liệu trong heap.
- Bloom filter chỉ để giảm lookup đắt **khi false positive được xử lý bằng xác minh thực**, không dùng Bloom filter một mình để loại item cần bảo đảm không mất.

Một Bloom filter có false positive có thể đánh dấu bản ghi chưa từng thấy là “đã thấy”; nếu drop trực tiếp, bạn tạo **missing records**. Vì vậy không dùng nó làm nguồn sự thật duy nhất khi cần đầy đủ tuyệt đối.

### 8.2. Khử trùng tại sink tốt hơn ở bộ nhớ cho job phục hồi

Ví dụ PostgreSQL với version tăng:

```sql
CREATE TABLE synced_orders (
    tenant_id      TEXT NOT NULL,
    order_id       TEXT NOT NULL,
    version        BIGINT NOT NULL,
    status         TEXT NOT NULL,
    amount_minor   BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);

INSERT INTO synced_orders (
    tenant_id, order_id, version, status, amount_minor
) VALUES (
    :tenantId, :orderId, :version, :status, :amountMinor
)
ON CONFLICT (tenant_id, order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    status = EXCLUDED.status,
    amount_minor = EXCLUDED.amount_minor
WHERE synced_orders.version < EXCLUDED.version;
```

Nếu nhận lại cùng version và payload khác, SQL này không phát hiện conflict: cần logic validation/audit hoặc ràng buộc hash/version nếu contract yêu cầu. Với version giảm hoặc replay, không ghi đè trạng thái mới bằng cũ. Bảng minh họa; schema thực tế cần quyền tenant, chỉ mục, giao dịch và quy tắc delete.

**Quan trọng:** Upsert idempotent giải quyết duplicate **đã nhận**, không khôi phục item bị bỏ sót do offset drift. Cần phối hợp snapshot/keyset/change feed.


## 9. Spring RestClient: duyệt cursor tuần tự và upsert theo version

Với API cấp opaque cursor, client nên lấy **nextCursor từ response**. Không tự tính offset hoặc tự tạo cursor từ phần tử đã lọc trùng. Nếu đã bỏ duplicate khỏi danh sách business, vị trí phân trang vẫn phải tiến theo cursor gốc mà server trả.

Ví dụ client đồng bộ dưới đây có giới hạn số trang, chống cursor lặp, yêu cầu cùng `snapshotId` nếu có và gom phiên bản cao nhất của từng entity. Mục đích là minh họa thuật toán; với export rất lớn nên ghi incremental vào database thay vì giữ toàn bộ trong memory.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import org.springframework.web.client.RestClient;

public final class CursorOrderClient {

    public record OrderPage(
            List<OrderAccumulator.Order> items,
            String nextCursor,
            String snapshotId
    ) {}

    public interface TokenProvider {
        String accessTokenForTenant(String tenantId, String audience);
    }

    private final RestClient restClient;
    private final TokenProvider tokens;

    public CursorOrderClient(RestClient restClient, TokenProvider tokens) {
        this.restClient = restClient;
        this.tokens = tokens;
    }

    private OrderPage fetchPage(
            String tenantId, String cursor, String snapshotId) {

        return restClient.get()
                .uri(builder -> {
                    var uri = builder.path("/orders")
                            .queryParam("tenantId", tenantId)
                            .queryParam("limit", 100)
                            .queryParam("sort", "createdAt_desc_id_desc");

                    if (cursor != null) {
                        uri.queryParam("cursor", cursor);
                    }
                    if (snapshotId != null) {
                        uri.queryParam("snapshotId", snapshotId);
                    }
                    return uri.build();
                })
                .headers(headers -> headers.setBearerAuth(
                        tokens.accessTokenForTenant(
                                tenantId, "partner-orders")))
                .retrieve()
                .body(OrderPage.class);
    }

    public Map<OrderAccumulator.OrderKey, OrderAccumulator.Order> loadAll(
            String verifiedTenantId, int maxPages) {

        if (maxPages < 1) {
            throw new IllegalArgumentException("maxPages must be positive");
        }

        OrderAccumulator accumulator = new OrderAccumulator();
        Set<String> usedCursors = new HashSet<>();
        String cursor = null;
        String snapshotId = null;

        for (int pageNumber = 1; pageNumber <= maxPages; pageNumber++) {
            OrderPage page = Objects.requireNonNull(
                    fetchPage(verifiedTenantId, cursor, snapshotId),
                    "Null page response");

            if (page.items() == null) {
                throw new IllegalStateException("Missing items in page");
            }

            if (pageNumber == 1) {
                snapshotId = page.snapshotId();
            } else if (!Objects.equals(
                    snapshotId, page.snapshotId())) {
                throw new IllegalStateException(
                        "Snapshot changed during pagination");
            }

            for (OrderAccumulator.Order item : page.items()) {
                accumulator.accept(verifiedTenantId, item);
            }

            String next = page.nextCursor();
            if (next == null) {
                return accumulator.snapshot();
            }
            if (next.isBlank() || !usedCursors.add(next)) {
                throw new IllegalStateException(
                        "Empty or repeating pagination cursor");
            }

            cursor = next;
        }

        // Không trả dữ liệu thiếu mà giả là đã quét xong.
        throw new IllegalStateException(
                "Exceeded maximum pages without completion");
    }
}
```

**Các tiền đề quan trọng:**

- `verifiedTenantId` phải đến từ authentication/authorization của ingress, không được tin query/header thô do caller cung cấp.
- `RestClient` phải cấu hình base URL tin cậy, TLS, timeout, connection pool, giới hạn response bytes và logging không tiết lộ token.
- Phía server phải xác thực tenant, audience và quyền truy cập; tham số `tenantId` chỉ là filter, không phải chứng cứ authorization.
- API minh họa gửi cùng snapshot ID mỗi trang và trả lại ID ở mọi response. Nếu upstream không cấp snapshot, `snapshotId` sẽ luôn null; traversal này vẫn là **best-effort trên dữ liệu live**.
- `snapshotId` giống nhau không chứng minh server có snapshot thật: nhất quán phụ thuộc cam kết triển khai ở upstream.
- Giới hạn `maxPages` chống infinite traversal. Production cần thêm `maxRows`, max bytes và deadline tổng; với dữ liệu lớn cần durable sink.
- Nếu API có thể hợp lệ trả cùng token cho một trạng thái đang pending, phải theo semantics riêng và giới hạn số lần chờ; ví dụ trên từ chối cursor lặp.
- `Set` lưu các cursor để phát hiện chu kỳ, cũng tiêu tốn memory theo số trang. Với traversal rất dài, giới hạn TTL/pages và dùng checkpoint để tránh giữ một lịch sử vô hạn.
- Không đọc tất cả pages song song vì cursor trang sau phụ thuộc response trang trước. Một số snapshot API cho phép phân vùng song song theo partition, nhưng phải có partition contract riêng.

### 9.1. RestClient error handling theo loại lỗi

`retrieve()` thường ném exception cho HTTP 4xx/5xx theo status handlers của Spring; lỗi socket, DNS hoặc timeout thường thuộc nhánh transport. Chính sách nên phân loại:

| Trường hợp | Hành động |
|---|---|
| HTTP 200 và page hợp lệ | Validate rồi commit các row và next cursor |
| HTTP 401 Bearer invalid_token | Refresh/re-authorize theo OAuth flow và chỉ replay request an toàn một lần |
| HTTP 403 | Dừng, kiểm tra quyền; không đổi tenant để “tìm dữ liệu” |
| HTTP 429/503 | Backoff + jitter, tôn trọng Retry-After nếu phù hợp và còn deadline |
| Timeout/reset trước khi nhận đủ body | Bỏ page chưa hoàn chỉnh; retry **cùng cursor** theo retry budget |
| HTTP 400/410 cursor invalid/expired | Dừng traversal; khởi tạo snapshot mới/đối soát theo contract |
| Page trả JSON thiếu item ID hoặc cursor sai | Báo lỗi protocol, không checkpoint |
| Snapshot ID giữa pages khác nhau | Không ghép hai snapshot thành một export chính xác |

Với GET danh sách được thiết kế đúng, retry cùng cursor thường được phép về HTTP method, nhưng response có thể thay đổi trên live dataset. **Retry an toàn về side effect không đồng nghĩa replay cùng kết quả.**

### 9.2. Hạn chế của gộp bản ghi ở client

Cách `loadAll` trả một map là phù hợp khi kết quả nhỏ và cần kiểm tra ngay. Nếu 20 triệu orders được tải, giữ map và cursor set trong heap có thể gây OOM. Khi cần job lớn, chuyển từng page vào database, dùng unique constraint/version-aware upsert, rồi checkpoint. Phần tiếp theo mô tả cách tránh xử lý trùng sau crash.

## 10. WebClient: chuỗi cursor phụ thuộc nhau và backpressure

Với WebClient, nên fetch page tiếp theo **sau khi** page trước trả cursor. Không chạy `flatMap` vô hạn trên tất cả page numbers vì dữ liệu có thể dịch và cursor có quan hệ phụ thuộc.

Một skeleton Reactor cho traversal theo cursor:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<Void> synchronizeReactive(
        VerifiedScope scope,
        WebClient webClient,
        OrderSink orderSink) {

    Mono<OrderPage> first = fetchPage(webClient, scope, null, null);

    Flux<OrderPage> pages = first.expand(page -> {
        String next = page.nextCursor();
        if (next == null) {
            return Mono.empty();
        }
        return fetchPage(
                webClient, scope, next, page.snapshotId());
    });

    return pages
            .concatMapIterable(OrderPage::items)
            .concatMap(item ->
                    Mono.fromRunnable(() ->
                            orderSink.upsertIfNewer(scope, item))
                            .subscribeOn(Schedulers.boundedElastic()))
            .then();
}
```

`fetchPage`, `VerifiedScope`, `OrderPage` và `OrderSink` ở đây là abstractions của ứng dụng; không phải Spring APIs có sẵn. `fetchPage` phải thêm query parameters an toàn, Bearer token đúng scope/audience, timeout và decode giới hạn. `OrderSink.upsertIfNewer` phải idempotent và đảm bảo unique ID/version ở storage.

**Chú ý:**

- `expand` với mỗi page chỉ sinh tối đa một page tiếp theo sẽ tạo chuỗi phụ thuộc theo cursor; nó **không tự đảm bảo snapshot** hoặc cursor không lặp. Cần guard max pages, cursor seen/loop, snapshot consistency và deadline bên trong workflow.
- `concatMapIterable` truyền các item từ từng page; `concatMap` giữ thứ tự upsert và tạo backpressure tới nguồn theo cấu hình operator.
- Nếu sink là database blocking, đưa công việc sang bounded scheduler/worker và giới hạn concurrency; không block Netty event loop.
- Nếu sink có API reactive, dùng API đó thay vì `Mono.fromRunnable` với blocking call.
- `retryWhen` không được áp bừa lên toàn bộ chuỗi nếu nó khiến traversal từ đầu sau khi đã ghi một phần; an toàn hơn là retry **riêng từng page fetch** theo cùng cursor và idempotent sink.
- `take(n)` hoặc cancel trong giữa traversal không được hiểu là “đã lấy đủ dữ liệu”; cần trạng thái `CANCELLED/PARTIAL` và cleanup đúng.
- Pipeline trên chưa checkpoint cursor sau commit mỗi page; muốn resume bền vững, gom process page và checkpoint thành một transaction trước khi fetch tiếp.

### 10.1. Không đồng nhất backpressure với snapshot

Reactive backpressure giới hạn lượng dữ liệu **consumer yêu cầu tại một thời điểm**; nó không khiến database upstream đứng yên. Một pipeline duyệt chậm qua các trang live vẫn có thể bỏ sót record nếu sort/filter thay đổi. Chỉ một snapshot/change feed được định nghĩa đúng mới giải quyết consistency theo mục tiêu.

## 11. Checkpoint bền vững: chống mất hoặc xử lý lặp sau crash

Một job đồng bộ 10.000 trang không thể bắt đầu lại từ trang 1 mỗi khi process restart. Nhưng lưu cursor không đúng thứ tự có thể làm mất dữ liệu.

**Sai:**

```text
1. Fetch page N
2. Save nextCursor của page N
3. Ghi các rows vào database
4. Crash ở bước 3
=> Resume từ N+1, dữ liệu page N có thể mất
```

**An toàn hơn:**

```text
1. Fetch page N bằng currentCursor
2. Validate toàn bộ page và scope/snapshot/version
3. Trong MỘT database transaction:
   - Upsert hoặc ghi hiệu ứng idempotent cho từng row
   - Save nextCursor, snapshotId, query fingerprint, version
4. Commit transaction
5. Fetch page N+1
```

Nếu crash trước commit, cùng page được lấy lại; upsert idempotent tránh side effect trùng. Nếu commit thành công, checkpoint đã tiến cùng dữ liệu. Nếu sink là một hệ thống ngoài DB transaction, cần outbox/idempotency key hoặc cơ chế at-least-once với dedup downstream; **không tuyên bố atomic giữa hai hệ thống không chung transaction**.

### 11.1. Schema checkpoint minh họa

```sql
CREATE TABLE pagination_checkpoints (
    job_id          UUID PRIMARY KEY,
    tenant_id       TEXT NOT NULL,
    query_hash      TEXT NOT NULL,
    snapshot_id     TEXT,
    next_cursor     TEXT,
    pages_committed BIGINT NOT NULL DEFAULT 0,
    state           TEXT NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

`query_hash` nên đại diện ổn định cho filter, sort, page size, API resource, schema version và tenant; không nhất thiết là hash của URL đã encode vì thứ tự query params có thể khác nhau nhưng ngữ nghĩa giống. `next_cursor` có thể là opaque secret-like value, nên encrypt at rest, không log nguyên văn và giới hạn người có thể đọc.

Ví dụ pseudocode transaction:

```sql
BEGIN;

-- Một upsert có kiểm soát version cho mỗi row của page N.
INSERT INTO synced_orders (
    tenant_id, order_id, version, status, amount_minor
) VALUES (
    :tenantId, :orderId, :version, :status, :amountMinor
)
ON CONFLICT (tenant_id, order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    status = EXCLUDED.status,
    amount_minor = EXCLUDED.amount_minor
WHERE synced_orders.version < EXCLUDED.version;

UPDATE pagination_checkpoints
SET next_cursor = :nextCursor,
    snapshot_id = :snapshotId,
    pages_committed = pages_committed + 1,
    state = :state,
    updated_at = NOW()
WHERE job_id = :jobId
  AND tenant_id = :tenantId
  AND query_hash = :queryHash
  AND next_cursor IS NOT DISTINCT FROM :currentCursor;

-- Chỉ commit khi update checkpoint ảnh hưởng đúng 1 row;
-- nếu 0 row, một worker khác đã thay đổi hoặc lease không hợp lệ.

COMMIT;
```

Code thực tế phải chạy tất cả upserts trong một transaction, khóa/claim job hoặc dùng CAS/fencing token để tránh **hai workers cùng xử lý job và ghi checkpoint cạnh tranh**. Pseudocode chỉ minh họa. Khi `nextCursor == null`, đánh dấu trạng thái hoàn thành sau khi đã commit page cuối; không giữ job `RUNNING` mãi.

### 11.2. Resume và cursor expiry

Khi process restart:

1. Đọc checkpoint theo `jobId + tenant + query fingerprint`, kiểm tra quyền.
2. Kiểm tra state và snapshot/cursor TTL theo contract.
3. Tạo client với cùng resource, filter, sort và page size.
4. Fetch từ `nextCursor`; nếu page bị replay, sink idempotent.
5. Nếu cursor hết hạn, **không nhảy tới một offset suy đoán**. Khởi tạo traversal mới hoặc chuyển sang change-feed/reconciliation.
6. Với export đòi snapshot chính xác, restart export **từ đầu cùng một snapshot mới**, tạo output mới; không ghép nhiều snapshot.

Nếu chỉ có offset paging trên live data, checkpoint offset không thể chứng minh traversal không bỏ sót sau insert/delete. Nếu upstream có delta API, có thể chạy full scan rồi apply changes từ watermark để tiến tới trạng thái mới nhất, với quy tắc bao gồm mọi thay đổi ở ranh giới.

## 12. Xử lý update, delete và dữ liệu đến muộn

Duplicate là một vấn đề; **record biến mất hoặc thay đổi** thường khó hơn.

### 12.1. Update: chọn phiên bản nào là “đúng”?

Nếu client quan sát:

```text
ord-42 version 4 -> status PENDING
ord-42 version 5 -> status PAID
ord-42 version 4 -> status PENDING  (retry page cũ)
```

Một upsert có điều kiện `incoming.version > stored.version` giúp state cuối là PAID, không bị stale replay kéo về PENDING. Điều này chỉ đúng khi `version` tăng đơn điệu cho entity và provider không reset counter.

Nếu upstream **không cấp version**, có thể dùng `updatedAt` nhưng phải hiểu clock skew, precision, same-timestamp updates và thay đổi không làm tăng timestamp. Với các nghiệp vụ quan trọng, cần ETag/resource version, sequence hoặc reconciliation.

### 12.2. Delete: thiếu item không đồng nghĩa đã bị xóa

Nếu order đã được đồng bộ tuần trước nhưng **không xuất hiện** trong lần quét live hôm nay, có nhiều lý do:

- Order đã bị xóa.
- Order bị đổi filter và không còn nằm trong `status=ACTIVE`.
- Client bỏ sót do pagination drift.
- Job chưa quét đủ pages hoặc đã timeout.
- API lọc theo authorization mới khiến resource không được trả.
- Snapshot/cursor đã hết hạn và client vô tình ghép các lần quét.

Vì vậy, **không xóa hàng loạt các row “không nhìn thấy” chỉ sau một live scan không nhất quán**. Chỉ xóa nếu bạn có một full snapshot hoàn tất đáng tin, một delete/tombstone event có version hoặc một endpoint xác nhận resource đã bị xóa.

### 12.3. Change feed và tombstones

Một change feed có thể trả:

```json
{
  "changes": [
    {"eventId":"ev-100","entityId":"ord-42","version":5,"type":"UPDATED"},
    {"eventId":"ev-101","entityId":"ord-43","version":7,"type":"DELETED"}
  ],
  "nextChangeToken": "change-token-234"
}
```

Khử trùng theo `eventId` để tránh xử lý cùng event hai lần, đồng thời áp `entityId + version` để không bị stale update ghi đè. Với delete, lưu tombstone/version hoặc xóa có điều kiện khi phiên bản mới hơn bản đang có.

**Không dùng entityId để dedup các events khác nhau**: CREATE, UPDATE, DELETE đều có thể là những sự kiện hợp lệ trên cùng một entity.

### 12.4. Backfill + delta để không mất thay đổi

Một chiến lược phổ biến khi upstream hỗ trợ:

1. Lấy change token/watermark `W0` tại thời điểm bắt đầu backfill, theo semantics provider.
2. Quét full dataset (ưu tiên snapshot) và upsert có version.
3. Sau backfill, phát lại mọi changes từ `W0` đến hiện tại, gồm update và tombstone.
4. Dùng event ID và version-aware upsert để loại duplicates và không ghi stale data.
5. Checkpoint change token sau khi commit toàn bộ events của page/batch.

Điều kiện quan trọng: change feed phải giữ mọi events kể từ `W0` trong retention window; ordering/watermark phải không tạo lỗ cho late commits. Nếu provider chỉ lọc `updatedAt >= time` với độ chính xác giây và có late writes, dùng khoảng overlap + dedup, không chỉ dùng strict greater-than mà bỏ sót các event đồng timestamp. Mức độ đúng phụ thuộc contract provider.

## 13. Tổng hợp dữ liệu: đếm distinct trước khi tính kết quả

Một client có thể dùng pagination để tính tổng doanh thu:

```text
Page 1: order A amount=100, order B amount=200
Page 2: order B amount=200, order C amount=300
Naive sum = 800
Distinct sum = 600
```

Nếu order B có version mới với amount=220:

```text
Page 1: order B version=1 amount=200
Page 2: order B version=2 amount=220
```

Cộng mọi item không đúng; chỉ bỏ duplicate theo ID cũng không nhất thiết đúng. Với mục tiêu current-state total, cần merge theo version rồi tổng trên unique entities, hoặc tốt hơn dùng **server-side aggregation trên snapshot nhất quán**.

### 13.1. Đếm các đại lượng khác nhau

| Đại lượng | Ý nghĩa |
|---|---|
| `http_pages_fetched` | Số HTTP page responses đã nhận đầy đủ |
| `raw_rows_received` | Tổng items trước dedup, có thể chứa duplicates |
| `distinct_entity_ids` | Số ID riêng theo đúng tenant/scope |
| `versions_seen` | Số phiên bản entity khác nhau được quan sát |
| `duplicates_ignored` | Số replay cùng ID + version đã loại |
| `stale_versions_ignored` | Số update cũ hơn state đã lưu |
| `final_business_total` | Tổng trên các entities cuối cùng theo quy tắc nghiệp vụ |

`raw_rows_received - distinct_entity_ids` không luôn bằng số duplicate theo nghĩa event: một entity có thể xuất hiện nhiều versions hợp lệ. Cần định nghĩa metric theo loại dữ liệu.

### 13.2. Nếu cần tính đúng tại một thời điểm

Khi business yêu cầu “doanh thu tại 23:59:59 ngày D” hoặc export có giá trị đối soát, cân nhắc:

- Endpoint report/aggregation phía server chạy trên transaction snapshot.
- Export job tạo file bất biến cùng snapshot ID/checksum và metadata.
- Database snapshot/consistent read do upstream cung cấp cho toàn traversal.
- CDC/change feed với watermark và reconciliation.
- Tính toán riêng trên local synchronized store đã được xác nhận consistency.

**Không lấy các trang live trong 20 phút rồi ghi nhãn kết quả “snapshot tại 10:00”** nếu server không bảo đảm như vậy.

## 14. Timeout, retry, rate limit và bảo mật trong traversal

Một traversal dài là chuỗi nhiều HTTP calls. Nếu mỗi page có timeout 5 giây, 1000 pages có thể mất rất lâu; cần deadline cho toàn job và ngân sách từng attempt.

### 14.1. Phân bổ deadline

```text
Job deadline
  -> page fetch deadline
      -> connection acquire / connect / response timeout
      -> retry backoff
  -> decode + validate page
  -> upsert + checkpoint transaction
```

Đừng bắt đầu page tiếp theo nếu còn quá ít thời gian để fetch/commit có ích. Khi caller cancel:

- Dừng fetch pages mới.
- Hủy HTTP exchange và đóng response body đúng API.
- Nếu đang commit một page, bảo đảm transaction hoàn tất hoặc rollback rõ ràng.
- Không checkpoint nextCursor khi page chưa được ghi đầy đủ.
- Lưu trạng thái `CANCELLED/PARTIAL`, không báo `COMPLETED`.

### 14.2. Retry đúng đơn vị

Với GET page:

- Lỗi transport sau khi response body chỉ đến một nửa: bỏ page chưa hoàn chỉnh, retry **cùng cursor**.
- HTTP 429/503: backoff có jitter, cân nhắc `Retry-After` và deadline.
- HTTP 401 invalid_token: refresh theo OAuth flow, replay page GET một lần theo policy.
- Cursor invalid/expired: không retry cùng cursor vô hạn.
- Response đã decode nhưng commit DB lỗi: rollback và retry upsert idempotent trước khi tiến cursor.
- Nếu response live thay đổi giữa hai attempts, version-aware merge giảm hại nhưng không tự khôi phục snapshot.

Tránh mỗi tầng (application, SDK, proxy) tự retry nhiều lần, gây request amplification. Đo tổng attempts thực tế. Với các endpoints có side effect (ví dụ tạo export job bằng POST), cần idempotency key/operation ID riêng.

### 14.3. Bảo vệ tenant và cursor

- Dùng Bearer token đúng audience/scope; không gửi token resource A tới host B qua redirect.
- Cursor phải thuộc đúng tenant, filter và authorization; không dùng lại giữa users/tenants.
- Không xây URL bằng cách nối query string thủ công với cursor chưa encode; dùng `UriBuilder`/URI template.
- Giới hạn host/redirect và tránh SSRF khi API trả next URL tuyệt đối.
- Không log raw cursor, Authorization, cookies hoặc PII trong response.
- Kiểm tra schema/tenant ID của item ngay cả khi HTTP 200: server lỗi hoặc dữ liệu sai scope phải **fail closed**, không trộn vào local store.

### 14.4. Không để response body của một trang chiếm hết heap

Nếu page size = 10.000 và mỗi item chứa blob lớn, `body(Page.class)` có thể tạo object graph lớn. Chọn page size dựa trên SLO, memory và API quota. Giới hạn kích thước response, số items/page và tổng bytes. Với API stream NDJSON hoặc download file xuất dữ liệu, dùng streaming parser/BodyHandler, đóng body và checkpoint theo batch; không mặc định JSON array pagination tiết kiệm memory tuyệt đối.

## 15. Quan sát và vận hành

Nên theo dõi cả độ tiến triển và độ chính xác:

| Metric/trường | Mục đích |
|---|---|
| `page_requests_total` và `page_retries_total` | Số requests và retries, theo upstream/status category |
| `cursor_advance_total` | Trang đã commit và cursor thực sự tiến |
| `cursor_repeat_or_cycle_total` | Phát hiện API bug/infinite loop |
| `cursor_expired_total` | Hết retention/snapshot giữa traversal |
| `raw_items_total` | Tổng items nhận được |
| `duplicate_ids_total` | Entity trùng giữa pages |
| `stale_versions_total` | Version thấp hơn local state |
| `same_version_conflicts_total` | Payload conflict ở cùng version |
| `snapshot_mismatch_total` | Server trả snapshot ID không nhất quán |
| `items_persisted_total` | Số entities thực tế đã upsert |
| `checkpoint_age_seconds` | Thời gian từ lần commit cursor cuối |
| `traversal_duration_seconds` | Thời gian hoàn tất job |
| `reconciliation_lag_seconds` | Độ trễ áp thay đổi so với source |
| `http_pool_pending` / `active` | Tìm lỗi connection pool làm chậm page |

Log operation ID, tenant reference có kiểm soát, trang số, resource, retry reason, snapshot hash/opaque cursor fingerprint thay vì raw token, outcome và số items sau dedup. Metric tags nên có cardinality thấp; không đưa raw order ID, cursor, token hoặc tenant ID vô hạn vào labels.

### 15.1. Dấu hiệu bất thường cần cảnh báo

- Tỷ lệ duplicate tăng đột biến sau deployment API.
- Cursor liên tiếp không tiến hoặc page trả empty với next cursor lặp.
- Job chạy hết deadline dù upstream có ít bản ghi.
- Tổng business count chênh lệch với report authoritative phía server.
- Snapshot token hết hạn giữa chừng quá thường xuyên.
- Checkpoint đứng im nhưng HTTP page retries tăng.
- Tỷ lệ version conflicts hoặc cross-tenant responses khác 0.
- Dữ liệu local nhiều ngày không có delete tombstone dù upstream có delete.

Không đánh giá thành công chỉ bằng tỷ lệ HTTP 200. Một job có thể trả tất cả 200 mà vẫn **bỏ sót bản ghi hoặc tính tổng trùng**.

## 16. Kiểm thử khi server thay đổi dữ liệu giữa pages

### 16.1. Test offset drift: duplicate

Khởi tạo server-side data:

```text
[10, 9, 8, 7, 6, 5]  (DESC, size=3)
page 1 offset=0 -> [10, 9, 8]
INSERT 11
page 2 offset=3 -> [8, 7, 6]
```

Assert client phát hiện hoặc lọc duplicate 8. **Không tuyên bố toàn bộ scan đầy đủ** sau khi lọc duplicate: ID mới 11 có thể không được thấy trong traversal đang chạy.

### 16.2. Test offset drift: missing

```text
[10, 9, 8, 7, 6, 5]
page 1 -> [10, 9, 8]
DELETE 10
page 2 offset=3 -> [6, 5]
```

Assert ID 7 bị thiếu trong offset-based result, từ đó chứng minh dedup Set không giải quyết consistency. Nếu API có snapshot mode, lặp test với cùng snapshot ID và assert mọi record trong snapshot xuất hiện một lần.

### 16.3. Test keyset và tie-breaker

- Tạo 100 items có cùng `createdAt` và ID khác nhau.
- Duyệt page size = 7, dùng sort `createdAt DESC, id DESC`.
- Assert mọi ID trong dữ liệu snapshot xuất hiện, cursor giảm đơn điệu theo key.
- Insert item có key lớn hơn cursor trong lúc duyệt: không dịch các ranh giới đã qua.
- Insert backdated item hoặc đổi sort key: ghi nhận giới hạn của keyset live.
- Kiểm tra server áp đúng tenant/filter và không dùng `>=` khiến ranh giới lặp vô hạn.

### 16.4. Test duplicate và version conflict

```text
page 1: A version 1, B version 2
page 2: B version 2, C version 1
page 3: A version 3, B version 1
```

Kết quả upsert:

- A giữ version 3.
- B giữ version 2, version 1 bị coi stale.
- C giữ version 1.
- Mỗi key `(tenant, id)` có tối đa một row trong final state.

Nếu A version 3 xuất hiện lại với payload khác, test phải phát hiện conflict thay vì tùy tiện chọn bản ghi cuối.

### 16.5. Test retry và crash recovery

1. Server trả page 1 đầy đủ; client commit rows + nextCursor.
2. Page 2 bị ngắt sau nửa response body: không checkpoint page 2.
3. Retry cùng cursor page 2, server trả page đầy đủ.
4. Crash sau upsert nhưng trước commit: transaction rollback hoặc upsert idempotent.
5. Restart worker, đọc checkpoint rồi tiếp tục, không bỏ page.
6. Khi cursor hết hạn, job restart/reconciliation theo contract, không giả trang 3 đã hoàn tất.
7. Kiểm tra final distinct IDs và versions; **đếm side effects thật**, không chỉ số calls.

### 16.6. Ma trận kiểm thử toàn diện

| Kịch bản | Kỳ vọng |
|---|---|
| Insert ở đầu giữa trang 1 và 2 | Offset có thể duplicate; keyset không bị dịch chỉ vì insert phía trước |
| Delete trước offset | Offset có thể skip; dedup không khôi phục item mất |
| Sort key cập nhật | Có thể move giữa pages; snapshot/change feed cần thiết cho consistency |
| Items có sort timestamp bằng nhau | Tie-breaker ID chống thứ tự không xác định |
| Cùng entity xuất hiện nhiều versions | Upsert version-aware, không giữ stale state |
| Cùng event ID replay | Không chạy side effect hai lần |
| Cùng entity có nhiều event IDs | Không drop events hợp lệ chỉ vì entity ID giống |
| Tenant A và B cùng order ID | Dedup/cache key tách tenant |
| Snapshot ID giữa pages khác nhau | Fail, không ghép exports |
| Empty page nhưng next cursor còn | Theo contract: tiếp tục với guard |
| Cursor lặp nhiều lần | Dừng có lỗi, không infinite loop |
| Cursor hết hạn/invalid | Restart/reconcile, không retry vô hạn |
| GET page timeout giữa body | Bỏ page chưa đủ, retry cùng cursor |
| HTTP 429 + Retry-After | Giới hạn backoff và deadline |
| Crash trước commit checkpoint | Không nhảy qua page chưa commit |
| Crash sau commit | Resume cursor đã lưu; sink không duplicate |
| Delete tombstone đến muộn | So sánh version trước khi xóa |
| Page size/response size vượt giới hạn | Dừng an toàn, không OOM |
| Caller cancel | Không fetch page mới, không checkpoint chưa commit |
| User đổi quyền/tenant giữa traversal | Fail closed hoặc reauthorize theo contract |

## 17. Bài thực hành: đồng bộ Orders API đang ghi liên tục

**Bối cảnh:** Partner Orders API có 300.000 orders trong mỗi tenant. Mỗi giây có hàng trăm orders được tạo/sửa/xóa. Client chạy Java 17 và Spring RestClient/WebClient. API hiện hỗ trợ offset, phiên bản mới có opaque cursor với optional snapshot token và change feed có retention bảy ngày. Hệ thống local cần đồng bộ dữ liệu, không tính doanh thu trùng và có thể resume sau pod restart.

**Yêu cầu thực hiện:**

1. Mô phỏng lỗi offset drift bằng danh sách ID `[10,9,8,7,6,5]`, insert và delete giữa hai HTTP calls; giải thích vì sao Set không sửa missing records.
2. Chọn mục tiêu: UI live list, export snapshot chính xác hay local eventual sync. Ghi rõ guarantees và trade-offs.
3. Định nghĩa API contract: sort có ID tie-breaker, limit, nextCursor, snapshotId, cursor TTL, error status và filter/tenant binding.
4. Xây `CursorOrderClient` có maxPages, deadline, body-size limit và cursor guard; không tự sửa opaque token.
5. Dùng `(tenant_id, order_id)` làm business key, upsert theo version; phát hiện cùng version nhưng payload khác.
6. Ghi rows + next cursor + snapshot ID trong một database transaction; restart worker từ checkpoint bền vững.
7. Nếu cursor hết hạn, không ghép dữ liệu từ snapshot khác; khởi động traversal mới hoặc dùng change feed theo hợp đồng.
8. Xử lý deletes bằng tombstone/version hoặc full snapshot reconciliation; không xóa từ một offset scan chưa hoàn chỉnh.
9. Khi sync kết thúc, tính tổng tiền từ các unique latest-state orders hoặc endpoint aggregation trên snapshot, không cộng raw page rows.
10. Dùng rate limit, retry backoff/jitter, OAuth token đúng tenant, timeout và connection pool; không làm lẫn filters hoặc tokens giữa pages.
11. Viết integration tests với fake server sửa dữ liệu sau page 1, body truncated, retry, cursor expiry, insert backdated, equal timestamps và concurrent workers.
12. Theo dõi duplicate rate, snapshot mismatch, cursor age, checkpoint lag, stale versions và duration.

**Tiêu chí đạt:** Client không nhân đôi side effect khi replay; không tính trùng entity; không ghi đè version mới bằng version cũ; nhận biết rõ khi API live paging **không thể bảo đảm completeness**; chỉ báo job thành công khi traversal/commit đúng contract; restart không bỏ qua page chưa commit.

## 18. Các sai lầm phổ biến và tổng kết

- **“Có HTTP 200 cho mọi page nghĩa đã đồng bộ đầy đủ.”** Sai: dữ liệu có thể thay đổi giữa calls.
- **“Cộng offset cố định không bao giờ bỏ sót.”** Sai: insert/delete trước offset làm dịch trang.
- **“Dùng Set lọc duplicate là giải quyết xong.”** Sai: Set không tìm được item đã bị skip.
- **“Có cursor tức là snapshot.”** Sai: nhiều cursor chỉ mô tả vị trí trên dữ liệu live.
- **“ORDER BY created_at là ổn định.”** Sai nếu nhiều record cùng timestamp; cần tie-breaker ID.
- **“Keyset luôn snapshot nhất quán.”** Sai: deletes, mutable sort keys và late inserts vẫn tác động.
- **“Upper watermark ngăn mọi thay đổi.”** Sai: chỉ giới hạn key range, không chặn backdated writes/deletes.
- **“Cùng ID nhưng version cao hơn là duplicate vô ích.”** Sai: có thể là dữ liệu mới cần upsert.
- **“Cùng entity ID chỉ được xử lý một event.”** Sai: một entity có nhiều events hợp lệ.
- **“Hash JSON là ID ổn định.”** Sai: body thay đổi/serialization khác, entity khác có thể cùng payload.
- **“Bloom filter đủ bảo đảm không mất bản ghi.”** Sai: false positive có thể drop item chưa thấy.
- **“Lưu nextCursor rồi mới xử lý page.”** Sai: crash có thể bỏ hẳn một page.
- **“Retry toàn bộ reactive pipeline luôn an toàn.”** Sai: traversal có thể bắt đầu lại sau khi sink đã có side effects.
- **“Cursor expired thì tự tăng offset cho tiếp.”** Sai: nhảy semantics có thể bỏ sót/trùng dữ liệu.
- **“Không thấy record trong live scan nghĩa nó đã bị xóa.”** Sai: record có thể bị skip/đổi filter hoặc job chưa hoàn tất.
- **“Đếm mọi raw item là báo cáo doanh thu.”** Sai: duplicate, version và thời điểm đọc làm sai tổng.
- **“Cho nhiều threads fetch các cursor phụ thuộc nhau.”** Sai: next cursor chưa biết trước khi nhận response trước.
- **“Checkpoint và sink ở hai hệ thống luôn atomic.”** Sai: cần transaction chung hoặc idempotency/outbox/reconciliation.

**Ghi nhớ:** Phân trang qua HTTP trên một tập dữ liệu đang thay đổi là bài toán **consistency**, không chỉ là chia số lượng items. Offset dễ drift; keyset giảm drift do insert phía trước nhưng không tạo snapshot; cursor chỉ có guarantees mà server công bố. Hãy xác định entity/event identity, scope tenant và version, khử trùng và merge đúng semantics, dùng snapshot/change feed khi cần đầy đủ, checkpoint cùng durable writes, và kiểm thử chủ động insert/delete/reorder giữa các trang.

**Tự kiểm tra:**

1. Sau khi nhận trang 1 `[10,9,8]`, vì sao insert 11 có thể khiến trang 2 offset 3 trả lại 8? Vì sao delete 10 khiến ID 7 bị skip?
2. Vì sao keyset chỉ theo `created_at` có thể bỏ record cùng timestamp? Điều kiện truy vấn cho `(created_at,id) DESC` là gì?
3. Nếu API cấp `nextCursor` và `snapshotId`, điều gì cần xác nhận trong contract trước khi gọi đó là một snapshot thật?
4. Nếu thấy order version 2 rồi version 4, tại sao `Set<orderId>` có thể giữ sai dữ liệu?
5. Với change feed, khi nào dùng event ID và khi nào dùng entity ID + version?
6. Vì sao checkpoint nextCursor phải được commit cùng page data? Nếu crash giữa commit và retry, điều gì bảo vệ side effect?
7. Khi API trả HTTP 410 cho cursor hết hạn, tại sao không được đoán offset tương ứng?
8. Vì sao một entity không xuất hiện trong live scan chưa chứng minh nó đã bị xóa?
9. Nếu cần tổng doanh thu tại thời điểm T, vì sao cộng các pages live không đủ?
10. Một bài test cần assert những gì ngoài HTTP status để chứng minh traversal không xử lý trùng và không âm thầm bỏ sót?
