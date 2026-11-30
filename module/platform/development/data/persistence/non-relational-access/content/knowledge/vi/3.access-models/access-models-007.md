# Thứ tự kết quả, bộ lọc và phân trang phải được định nghĩa rõ

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — tìm hiểu cách ứng dụng Java truy cập các mô hình lưu trữ NoSQL (document, key-value, wide-column, graph), chọn driver và thiết kế đọc/ghi với MongoDB, Redis, Cassandra, Neo4j. Trong chương **Mô hình truy cập**, bài này tập trung vào hợp đồng trả danh sách: **lọc theo điều kiện nào, sắp xếp theo thứ tự nào và lấy trang kế tiếp ra sao**.

Một API có thể trả đúng 20 bản ghi ở trang đầu nhưng trả trùng, bỏ sót hoặc đổi thứ tự ở trang sau. Nguyên nhân thường không nằm ở cú pháp `LIMIT`: đó là việc chưa định nghĩa bộ lọc, khóa sắp xếp duy nhất và quy tắc phân trang khi dữ liệu thay đổi. Với NoSQL, các lựa chọn này còn ảnh hưởng trực tiếp đến mô hình lưu trữ, chỉ mục, partition key, độ trễ và chi phí truy vấn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết hợp đồng API danh sách có **bộ lọc, thứ tự, cách xử lý giá trị thiếu/`null`, giới hạn trang và ngữ nghĩa trang kế tiếp** rõ ràng.
2. Giải thích vì sao cần **thứ tự toàn phần, ổn định**: `ORDER BY createdAt DESC` chưa đủ khi nhiều bản ghi có cùng thời gian; cần thêm khóa phân biệt duy nhất.
3. Phân biệt **offset/limit**, **keyset/seek cursor**, **paging state của driver** và **snapshot/as-of pagination**, gồm chi phí và giới hạn dưới cập nhật đồng thời.
4. Thiết kế truy vấn phù hợp cho MongoDB, Redis, Cassandra và Neo4j từ Java, tránh quét dữ liệu ngoài ý muốn.
5. Kiểm chứng các tình huống nhiều bản ghi trùng giá trị sắp xếp, dữ liệu bị chèn/xóa/sửa giữa các trang, token sai hoặc hết hạn và quyền truy cập đa tenant.

## 2. Bắt đầu từ hợp đồng API, không bắt đầu từ câu truy vấn

Giả sử ứng dụng Java cung cấp danh sách đơn hàng của một tenant:

```http
GET /v1/orders?status=PAID&createdFrom=2026-11-01T00:00:00Z&createdTo=2026-12-01T00:00:00Z&pageSize=20&pageToken=...
Authorization: Bearer <access-token>
```

Một đặc tả đủ rõ có thể là:

| Thuộc tính | Hợp đồng có thể kiểm thử |
| --- | --- |
| **Phạm vi dữ liệu** | Chỉ xem đơn thuộc tenant lấy từ quyền đăng nhập; không tin `tenantId` do client tự điền để phân quyền |
| **Bộ lọc** | `status` thuộc tập giá trị hợp lệ; `createdFrom` **bao gồm**, `createdTo` **không bao gồm**; các điều kiện kết hợp bằng AND |
| **Thứ tự** | `createdAt DESC, id DESC`; `createdAt` được lưu theo cùng chuẩn thời gian; `id` duy nhất và bất biến |
| **Kích thước trang** | Mặc định 20, tối đa 100; giá trị 0, âm hoặc quá lớn bị từ chối |
| **Điểm tiếp tục** | Trang sau lấy bản ghi đứng **sau phần tử cuối cùng đã trả**, theo đúng thứ tự và bộ lọc ban đầu |
| **Token** | Token không cho sửa tenant, filter hay sort; có phiên bản và hạn dùng; client nhận chuỗi opaque |
| **Thay đổi đồng thời** | Trang thông thường phản ánh dữ liệu hiện tại, **không hứa hẹn snapshot toàn tập**; nêu rõ trường hợp bản ghi đổi trạng thái hoặc khóa sort |
| **Kết quả** | Trả `items`, `nextPageToken` nếu còn, `hasMore`; `totalCount` chỉ xuất hiện khi thật sự có yêu cầu và cơ chế tính được mô tả |

Ví dụ response:

```json
{
  "items": [
    {
      "id": "ord-104",
      "status": "PAID",
      "createdAt": "2026-11-20T10:15:30.000Z"
    }
  ],
  "nextPageToken": "opaque-signed-token",
  "hasMore": true
}
```

Câu “sắp xếp mới nhất” không phải hợp đồng đủ rõ. Cần chỉ ra **mới nhất theo trường nào**, quy tắc khi trùng thời gian, trạng thái đã hủy/xóa mềm có xuất hiện không, múi giờ, độ chính xác của thời gian và tác động khi dữ liệu thay đổi.

## 3. Thứ tự kết quả: cần thứ tự toàn phần

### 3.1. Không có ORDER BY nghĩa là không có thứ tự được cam kết

Đừng dựa vào “thứ tự tự nhiên”, vị trí vật lý, thứ tự insert, khóa hash hoặc thứ tự trả về tình cờ khi thử trên dữ liệu ít. Khi thêm replica, thay index, chạy parallel scan hoặc đổi query plan, cùng một truy vấn có thể trả thứ tự khác.

Ví dụ bảng sau được sắp theo `createdAt DESC`:

| `id` | `createdAt` |
| --- | --- |
| `o-09` | 10:05:00.000 |
| `o-08` | 10:05:00.000 |
| `o-07` | 10:05:00.000 |
| `o-06` | 10:04:59.000 |
| `o-05` | 10:04:58.000 |

Nếu trang 1 chỉ lấy hai phần tử, ba đơn có cùng `createdAt` có thể bị hoán đổi giữa hai lần gọi. Chỉ định **`ORDER BY createdAt DESC, id DESC`** sẽ loại bỏ độ mơ hồ, miễn là `id` là duy nhất và phép so sánh được định nghĩa nhất quán.

Với sort giảm dần theo hai trường, bản ghi nằm **sau** cursor `(lastCreatedAt, lastId)` thỏa:

```text
createdAt < lastCreatedAt
OR (createdAt = lastCreatedAt AND id < lastId)
```

Với sort tăng dần thì đảo chiều dấu so sánh. Khi có chiều sort hỗn hợp (`score DESC, id ASC`), phải xây điều kiện từ quy tắc so sánh của **từng trường**; không thể đảo một dấu bất kỳ là đủ.

### 3.2. Những trường hợp phải quyết định trước

- **Giá trị thiếu hoặc `null`:** Có xuất hiện không? Nếu có, nằm đầu hay cuối, có khác trường không tồn tại hay không? Tránh để mỗi database tự quyết và trả kết quả không đồng nhất giữa dịch vụ.
- **Chuỗi và collation:** `An`, `an`, ký tự có dấu được so sánh theo byte, theo Unicode chuẩn hóa hay theo collation ngôn ngữ? Cấu hình ở cả chỉ mục và truy vấn cho nhất quán.
- **Thời gian:** Dùng một dạng thời gian chuẩn (thường UTC) và độ chính xác xác định; `2026-11-20T10:00:00Z` khác giờ địa phương chưa quy đổi.
- **Khóa duy nhất:** `id`/`_id` phải duy nhất trong phạm vi kết quả và có phép so sánh ổn định. UUID v4 dạng chuỗi vẫn có thể làm tie-breaker, dù không mã hóa trình tự thời gian.
- **Giá trị biến động:** `updatedAt`, `score`, `popularity` có thể thay giữa các trang; sort theo chúng cần cam kết rõ mức ổn định hoặc một phiên bản/ranking snapshot.

**Lưu ý:** Truy vấn có `ORDER BY` đúng vẫn có thể phân trang sai nếu thiếu tie-breaker hoặc dữ liệu bị thay đổi theo cách làm phần tử dịch chuyển qua ranh giới trang.

## 4. Bộ lọc: rõ điều kiện, phạm vi và semantics

Tập kết quả phải được xác định **trước khi sắp xếp và lấy trang**:

```mermaid
flowchart LR
    A[Kiểm tra quyền và tenant] --> B[Chuẩn hóa bộ lọc]
    B --> C[Áp dụng điều kiện lên dữ liệu]
    C --> D[Sắp xếp toàn phần]
    D --> E[Áp điều kiện cursor]
    E --> F[Lấy pageSize + 1]
    F --> G[Trả trang và token]
```

Nếu lọc ở Java **sau khi database đã trả 20 phần tử**, API có thể chỉ còn 4 phần tử dù trong database vẫn còn hàng trăm bản ghi phù hợp. Tệ hơn, các trang tiếp theo có thể bỏ sót phần tử vì cursor dựa trên tập dữ liệu chưa lọc.

| Quyết định | Ví dụ rõ ràng | Tránh nhầm lẫn |
| --- | --- | --- |
| Tổ hợp điều kiện | `status IN (PAID, SHIPPED) AND amount >= 100` | Nhầm AND với OR |
| Khoảng thời gian | `createdAt >= from AND createdAt < to` | Dùng `<= 23:59:59`, bỏ sót phần mili/vi giây cuối |
| Null/missing | `deletedAt` không tồn tại hoặc bằng null được coi là chưa xóa nếu hợp đồng cho phép | Một store phân biệt missing/null, store khác không |
| Chuỗi | Lọc `name` theo exact match, prefix hay substring? Có phân biệt hoa thường/dấu không? | Dùng “search” chung nhưng không định nghĩa toán tử |
| Enum | `status=PAID` hợp lệ; trạng thái không biết trả 400 | Trả danh sách trống cho lỗi nhập liệu |
| Mặc định | Không truyền `status` nghĩa là tất cả trạng thái người dùng được phép xem | Thực thi như status mặc định mà không ghi trong API |
| Quyền truy cập | Tenant từ token xác thực luôn là điều kiện bắt buộc | Tin `tenantId` gửi trong query hoặc trong cursor |
| Soft delete | Mặc định `deletedAt IS NULL` theo quy tắc đã định | Dữ liệu xóa mềm xuất hiện lại khi thay đường truy vấn |

Khi filter thay đổi, **token trang cũ không còn hợp lệ**. Cũng cần xác định filter nào có index hỗ trợ; API “lọc mọi thuộc tính” thường dẫn đến scan toàn bộ dataset, chi phí không giới hạn hoặc truy vấn không được hệ lưu trữ chấp nhận.

## 5. Các cách phân trang và đánh đổi

### 5.1. Offset/limit: đơn giản nhưng đắt dần và dễ dịch trang

```text
GET /orders?offset=0&limit=20
GET /orders?offset=20&limit=20
```

Offset có ích với dataset nhỏ, danh sách gần như tĩnh, hoặc UI cần nhảy tới trang 12. Nhưng nhiều hệ phải bỏ qua các bản ghi đầu tiên trước khi lấy trang sau, nên độ trễ thường tăng khi offset lớn. Nếu có bản ghi mới chèn vào phía đầu giữa hai request, bản ghi cuối trang 1 có thể lặp ở trang 2; nếu bản ghi đầu bị xóa, một phần tử có thể bị bỏ qua.

**Không dùng offset vô hạn** như hợp đồng mặc định cho feed hoặc kho dữ liệu lớn. Nếu có offset, đặt giới hạn và dự kiến rõ chi phí, khả năng thay đổi kết quả.

### 5.2. Keyset/seek cursor: đi tiếp từ khóa cuối trang

Thay vì hỏi “bỏ qua 1 triệu dòng”, client hỏi “lấy 20 phần tử đứng sau `(createdAt, id)` này”. Với chỉ mục phù hợp, truy vấn có thể bắt đầu tại vùng khóa cần đọc.

Giả sử sort `createdAt DESC, id DESC`, trang cuối cùng đã hiển thị `(10:05:00, o-08)`. Trang tiếp theo sẽ lấy các phần tử có cặp khóa nhỏ hơn cặp đó theo thứ tự giảm dần. Khi một đơn mới xuất hiện trước cursor, nó **không làm dịch vị trí** các phần tử ở phía sau cursor như offset.

Đặc tả triển khai:

1. Truy vấn với **cùng filter và cùng sort**, thêm điều kiện “sau cursor”.
2. Lấy tối đa `pageSize + 1` bản ghi.
3. Trả tối đa `pageSize`; phần tử dư là bằng chứng còn trang sau tại thời điểm truy vấn.
4. Nếu còn, tạo token từ **phần tử cuối cùng thực sự trả**, không lấy phần tử dư làm mốc.
5. Khi không còn, `nextPageToken = null`.

Cursor chỉ hoạt động tốt nếu khóa sort có thể so sánh, có tie-breaker duy nhất và có đường truy vấn/index hỗ trợ. **Keyset không tự tạo snapshot**: bản ghi bị đổi sort key hoặc filter giữa các request vẫn có thể bị lặp hoặc bỏ sót.

### 5.3. Paging state của driver: token nội bộ của database

Một số driver (đặc biệt Cassandra) cung cấp paging state để đọc tiếp cùng một truy vấn mà không tự xây điều kiện khóa. Paging state là dữ liệu **opaque** gắn với câu truy vấn, tham số, phiên bản/cấu hình và các giả định của driver; không được coi là khóa sắp xếp nghiệp vụ hoặc lưu vĩnh viễn.

- Không dùng lại paging state cho query khác, tenant khác, filter khác hoặc sort khác.
- Không tự giải mã/sửa token; nếu đưa ra client, phải ràng buộc quyền, phiên bản, hạn dùng và toàn vẹn.
- Paging state **không mặc nhiên là một ảnh chụp nhất quán** của mọi dữ liệu tại thời điểm trang 1.

### 5.4. Snapshot/as-of pagination: khi cần một tập kết quả nhất quán

Báo cáo đối soát, xuất dữ liệu kiểm toán hoặc tác vụ phân phối toàn bộ tập bản ghi có thể cần “trang 1 đến trang cuối nhìn cùng một phiên bản dữ liệu”. Khi ấy cần một cơ chế snapshot/transaction có giới hạn phù hợp, cơ chế phiên bản dữ liệu, tập ID đã chốt, hoặc một luồng sự kiện/điểm kiểm tra bất biến.

Đưa thời gian `asOf=...` vào token **không tự biến một truy vấn thành snapshot** nếu dữ liệu lịch sử không được lưu hoặc database không cung cấp đọc theo phiên bản đó. “Chỉ lấy `createdAt <= asOf`” ngăn một số bản ghi mới nhưng không giải quyết được cập nhật/xóa hoặc ghi trễ có thời gian cũ.

| Tiêu chí | Offset | Keyset cursor | Driver paging state | Snapshot / phiên bản dữ liệu |
| --- | --- | --- | --- | --- |
| Nhảy tới trang bất kỳ | Tự nhiên | Khó | Thường không | Phụ thuộc thiết kế |
| Trang sâu | Thường tốn chi phí bỏ qua | Hiệu quả nếu có index | Phụ thuộc store/partition | Phụ thuộc cơ chế đọc |
| Chống dịch trang do chèn trước mốc | Kém | Tốt hơn | Không được bảo đảm chung | Tốt nếu snapshot thực sự |
| Giữ ổn định khi sửa/xóa bản ghi | Không | Không hoàn toàn | Không mặc nhiên | Theo snapshot/version |
| Phù hợp | Tập nhỏ, quản trị | Feed, danh sách lớn | Truy vấn Cassandra theo partition | Export, kiểm toán, đối soát |

## 6. MongoDB: kết hợp filter, compound index và keyset trong Java

Document store cho phép kết hợp bộ lọc với thứ tự và giới hạn. Với truy vấn:

```javascript
db.orders.find({
  tenantId: "t-42",
  status: "PAID"
}).sort({ createdAt: -1, _id: -1 }).limit(21);
```

Thiết kế chỉ mục tương ứng khi hai điều kiện đầu luôn là equality:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

`_id` duy nhất làm tie-breaker; `createdAt` nên bất biến. Chỉ mục này không nhất thiết tối ưu cho mọi tổ hợp filter khác. Nếu API cho phép bỏ `status` hoặc sort theo `amount`, hãy cân nhắc index và kế hoạch truy vấn riêng qua `explain()`, không suy luận rằng một index phục vụ tất cả.

Ví dụ với **MongoDB Java Sync Driver** (các import được lược bớt; `collection` là `MongoCollection<Document>`):

```java
record Anchor(Date createdAt, ObjectId id) {}
record Page(List<Document> items, Anchor nextAnchor) {}

static Page loadPage(
    MongoCollection<Document> collection,
    String tenantId,
    String status,
    Anchor after,
    int pageSize
) {
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("pageSize phai trong [1, 100]");
    }

    List<Bson> conditions = new ArrayList<>();
    conditions.add(Filters.eq("tenantId", tenantId));
    conditions.add(Filters.eq("status", status));

    if (after != null) {
        conditions.add(Filters.or(
            Filters.lt("createdAt", after.createdAt()),
            Filters.and(
                Filters.eq("createdAt", after.createdAt()),
                Filters.lt("_id", after.id())
            )
        ));
    }

    List<Document> fetched = collection
        .find(Filters.and(conditions))
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")
        ))
        .limit(pageSize + 1)
        .into(new ArrayList<>());

    boolean hasMore = fetched.size() > pageSize;
    List<Document> items = List.copyOf(
        fetched.subList(0, Math.min(pageSize, fetched.size()))
    );

    Anchor next = null;
    if (hasMore) {
        Document last = items.get(items.size() - 1);
        next = new Anchor(last.getDate("createdAt"),
                          last.getObjectId("_id"));
    }

    return new Page(items, next);
}
```

Ví dụ này dùng `Date` và `ObjectId` theo kiểu dữ liệu đã lưu. Ở tầng HTTP, không gửi trực tiếp `Anchor` trần cho client: hãy mã hóa thành token có kiểm tra toàn vẹn, tenant, bộ lọc, sort và hạn dùng như phần 10.

**Điểm cần xét:** `skip(n)` vẫn có thể thích hợp khi `n` nhỏ, nhưng cần tránh offset sâu. `readPreference` đọc replica và `readConcern` ảnh hưởng độ mới nhìn thấy; index không bảo đảm các trang khác thời điểm nhìn cùng snapshot. Truy vấn nhiều trang trong một transaction snapshot có giới hạn vận hành và không nên giữ transaction mở dài chỉ để người dùng cuộn giao diện.

## 7. Redis: cần tự thiết kế cấu trúc có thứ tự

Redis **Hash** hoặc các lệnh truy cập key thông thường không cung cấp sẵn “lọc rồi sort mọi record” như một công cụ tìm kiếm tổng quát. Thường phải tạo cấu trúc phục vụ truy cập:

- **Sorted Set (ZSET):** phần tử có `score`, phù hợp bảng xếp hạng, thời điểm hay feed; `ZRANGE`/`ZREVRANGE` truy vấn một khoảng theo thứ tự. Khi nhiều phần tử cùng score, Redis dùng thứ tự từ điển của member để phân biệt.
- **Set/ZSET theo điều kiện:** Nếu thường lọc theo `tenant + status`, có thể duy trì index `orders:{t-42}:PAID`; khi status đổi phải chuyển membership đúng cách và xem xét tính nguyên tử, đặc biệt với Redis Cluster.
- **Redis Streams:** `XREAD` đi tiếp theo Stream ID, thích hợp lịch sử sự kiện theo thứ tự ID của stream; không thay thế lọc linh hoạt theo mọi thuộc tính.

Ví dụ chỉ mục thời gian tạo đơn:

```redis
ZADD orders:{t-42}:PAID 1795169730000 "ord-104"
ZADD orders:{t-42}:PAID 1795169730000 "ord-103"
ZADD orders:{t-42}:PAID 1795169729000 "ord-102"
ZRANGE orders:{t-42}:PAID +inf -inf BYSCORE REV LIMIT 0 21 WITHSCORES
```

`score` dùng thời gian dạng epoch mili giây, `member` là ID duy nhất. Với score bằng nhau, thứ tự member quyết định tie-breaker; phải định nghĩa rõ nếu muốn khớp quy tắc `createdAt DESC, id DESC`. Đọc trang đầu bằng `LIMIT` hoặc chỉ số rank là đơn giản, nhưng **đi tiếp chính xác theo cặp (score, member)** không thể chỉ lấy `score < lastScore` vì sẽ bỏ sót phần tử cùng score. Các lựa chọn là xử lý nhóm đồng score có quy tắc, thiết kế khóa xếp hạng ghép có thể seek, hoặc chọn cấu trúc lưu khác phục vụ yêu cầu cursor.

Khi chỉ sử dụng offset theo rank (`ZREVRANGE key start stop`), các thành viên thêm/xóa/đổi score sẽ làm vị trí rank thay đổi giữa trang. `SCAN`/`HSCAN`/`ZSCAN` chỉ là lệnh duyệt tăng dần để xử lý dữ liệu; **không cam kết trả kết quả theo thứ tự business** và có thể trả lặp khi dữ liệu biến động.

**Giao dịch và đồng bộ:** Duy trì dữ liệu gốc cùng ZSET index bằng Lua/MULTI theo ranh giới khóa được hỗ trợ; nếu nguồn sự thật ở MongoDB/Cassandra thì đồng bộ ZSET thường bất đồng bộ và phải nêu chậm trễ được chấp nhận. Dữ liệu ZSET còn liên quan cấu hình persistence và khả năng mất thay đổi gần nhất sau failover.

## 8. Cassandra: partition key và clustering order quyết định đường truy cập

Wide-column store như Cassandra yêu cầu thiết kế bảng theo truy vấn. Nếu API chủ yếu liệt kê đơn theo tenant, trạng thái và tháng, hãy tạo bảng phục vụ đúng query:

```sql
CREATE TABLE orders_by_tenant_status_month (
    tenant_id uuid,
    status text,
    yyyy_mm text,
    created_at timestamp,
    order_id uuid,
    amount decimal,
    PRIMARY KEY (
        (tenant_id, status, yyyy_mm),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

Truy vấn một partition xác định:

```sql
SELECT order_id, amount, created_at
FROM orders_by_tenant_status_month
WHERE tenant_id = ?
  AND status = ?
  AND yyyy_mm = ?;
```

Trong mỗi partition, clustering columns quyết định thứ tự được lưu và truy xuất. `created_at` có thể trùng; `order_id` phân biệt và hoàn thiện thứ tự. Bảng này không tự trả danh sách **nhiều tháng và mọi status** theo một thứ tự toàn cục. Để hỗ trợ những truy vấn ấy, cần bảng truy cập khác, một lớp hợp nhất kết quả nhiều partition với cursor riêng, hoặc thay đổi contract API.

Với **DataStax/Apache Cassandra Java Driver 4**, có thể đặt kích thước fetch và dùng paging state của driver:

```java
PreparedStatement prepared = session.prepare(
    "SELECT order_id, amount, created_at " +
    "FROM orders_by_tenant_status_month " +
    "WHERE tenant_id = ? AND status = ? AND yyyy_mm = ?"
);

BoundStatement statement = prepared.bind(
    tenantId, status, yearMonth
).setPageSize(20);

// Nếu lấy trang tiếp theo, cung cấp paging state hợp lệ
// cho cùng câu truy vấn và cùng tập tham số.
ResultSet rows = session.execute(statement);
// Truy xuất từng trang và paging state theo API của phiên bản driver
// được sử dụng; tránh tiêu thụ toàn bộ ResultSet ngoài ý muốn.
```

**Phân biệt:** `setPageSize(20)` điều khiển kích thước **mỗi lần fetch** từ Cassandra, không tự tạo response HTTP chỉ có đúng 20 record. Driver có thể tự tải trang kế tiếp khi code tiếp tục duyệt `ResultSet`. Muốn đưa paging state vào API, cần tách rõ vòng đọc một trang, kiểm tra state và bảo vệ token. Paging state gắn với nội dung statement, không phải ảnh chụp bất biến của cơ sở dữ liệu.

Tránh dùng `ALLOW FILTERING` như giải pháp tổng quát để lọc `amount`, `status` tùy ý trên bảng không được thiết kế cho truy vấn đó: nó có thể quét quá nhiều dữ liệu và tạo latency không dự đoán được. Nếu có nhiều đường truy cập, thiết kế thêm bảng theo query (denormalization), chỉ mục phù hợp với workload hoặc hệ thống tìm kiếm chuyên dụng.

## 9. Neo4j: lọc đồ thị trước khi order và limit

Graph database cho phép lọc trên quan hệ rồi trả thuộc tính nút. Nhưng nếu match hàng triệu đường đi trước khi sort, truy vấn có thể rất tốn bộ nhớ. Cần phân biệt rõ **lọc theo quan hệ** và **thứ tự của các bản ghi kết quả**.

Ví dụ danh sách bài viết đã công bố của một tác giả:

```cypher
MATCH (author:User {id: $authorId})-[:PUBLISHED]->(p:Post)
WHERE p.visibility = 'PUBLIC'
  AND (
    $afterPublishedAt IS NULL
    OR p.publishedAt < datetime($afterPublishedAt)
    OR (
      p.publishedAt = datetime($afterPublishedAt)
      AND p.id < $afterId
    )
  )
RETURN p.id AS id,
       p.publishedAt AS publishedAt,
       p.title AS title
ORDER BY p.publishedAt DESC, p.id DESC
LIMIT $fetchLimit
```

Ứng dụng Java gọi bằng Neo4j Java Driver, chẳng hạn:

```java
try (var session = neo4jDriver.session(
        SessionConfig.forDatabase("neo4j"))) {

    Map<String, Object> parameters = new HashMap<>();
    parameters.put("authorId", authorId);
    parameters.put("afterPublishedAt", afterIsoTime);
    parameters.put("afterId", afterId);
    parameters.put("fetchLimit", pageSize + 1);

    List<Map<String, Object>> page = session.executeRead(tx ->
        tx.run(cypher, parameters).list(record -> Map.of(
            "id", record.get("id").asString(),
            "title", record.get("title").asString(),
            "publishedAt", record.get("publishedAt").asZonedDateTime()
        ))
    );
}
```

**Lưu ý code:** Phần tham số dùng `HashMap` vì ở trang đầu `afterPublishedAt` và `afterId` có thể bằng `null` (`Map.of` không chấp nhận `null`). Các biến `cypher` và `afterIsoTime` là đầu vào đã được chuẩn hóa/kiểm tra. Cần đặt uniqueness constraint cho `User.id` và `Post.id` theo thiết kế; dùng `EXPLAIN`/`PROFILE` để xem truy vấn có tận dụng index và giới hạn cardinality hiệu quả không.

Nếu đường `MATCH` có thể trả cùng bài nhiều lần (nhiều quan hệ/đường đi), hãy định nghĩa có cần `DISTINCT` trước khi lấy trang hay không. Nếu không, một bài có thể chiếm nhiều “slot” trong trang. Đọc từ các thành viên cluster và dùng bookmarks có thể liên quan read-your-writes, nhưng bookmarks không tự biến chuỗi nhiều trang thành snapshot.

## 10. Thiết kế page token an toàn và có thể tiến hóa

Một page token thực tế nên là chuỗi opaque, được tạo bởi server. Phần dữ liệu logic có thể như sau (minh họa trước khi mã hóa và ký):

```json
{
  "v": 1,
  "tenant": "t-42",
  "filterHash": "sha256-of-normalized-filters",
  "sort": ["createdAt:desc", "id:desc"],
  "lastCreatedAt": "2026-11-20T10:15:30.000Z",
  "lastId": "ord-104",
  "pageSize": 20,
  "expiresAt": "2026-11-20T10:30:00Z"
}
```

Quy trình đề xuất:

1. **Chuẩn hóa filter** thành định dạng nhất quán (thời gian UTC, tập enum, chuỗi, ranh giới ngày), rồi tạo hash; bao gồm cả các filter ngầm định như soft-delete và quyền truy cập nếu chúng ảnh hưởng tập dữ liệu.
2. **Gắn tenant và quyền:** tenant phải được lấy từ danh tính đã xác thực trên request hiện tại. Kiểm tra token có phù hợp với tenant và filter/sort được yêu cầu hay không.
3. **Bảo vệ toàn vẹn:** mã hóa base64url và ký bằng HMAC hoặc dùng token đã được xác thực tương đương. Base64 đơn thuần **không bảo vệ khỏi sửa nội dung**. Nếu token chứa dữ liệu nhạy cảm, cần mã hóa hoặc chỉ lưu tham chiếu tới state phía server.
4. **Có phiên bản và hạn dùng:** từ chối token hết hạn, không hợp lệ hoặc thuộc cách sắp xếp cũ. Đưa thông báo rõ để client tải lại từ trang đầu.
5. **Khống chế tài nguyên:** giới hạn `pageSize`, độ dài token, số filter và độ phức tạp truy vấn. Không để client chọn tùy ý trường sort khi chưa xác định đường index.
6. **Không hứa “exactly once” chỉ nhờ cursor:** cần cơ chế chống lặp/đối soát riêng nếu quá trình quét dùng để xử lý tác vụ kinh doanh.

Cấu trúc response Java ở tầng API có thể đơn giản:

```java
record PageResponse<T>(
    List<T> items,
    String nextPageToken,
    boolean hasMore
) {}
```

Nếu trả thêm `totalCount`, nêu rõ đó là **chính xác tại thời điểm truy vấn**, **ước lượng**, hay **không có**. Trên dataset phân tán, truy vấn count có thể tốn hơn rất nhiều so với truy vấn lấy một trang; số tổng cũng có thể thay đổi giữa các request.

## 11. Trường hợp dữ liệu thay đổi đồng thời

Hãy xét danh sách đã trả trang 1 theo `createdAt DESC, id DESC`:

```text
Trang 1: [o-09, o-08]   cursor = (10:05:00, o-08)
Phần còn lại: [o-07, o-06, o-05]
```

| Sự kiện giữa hai request | Offset dễ gặp | Keyset thường hành xử ra sao | Hợp đồng cần nêu |
| --- | --- | --- | --- |
| Chèn `o-10` ở đầu | Lặp lại `o-08` ở trang 2 | `o-10` nằm trước cursor, không lọt vào trang 2 | Bản ghi mới chỉ thấy khi tải lại từ đầu |
| Xóa `o-09` | Có thể bỏ qua `o-07` | Tiếp tục từ `o-08` và thấy `o-07` nếu còn | Bản ghi xóa không cần xuất hiện |
| Đổi `createdAt` của `o-07` từ cũ thành mới hơn cursor | Có thể trùng/bỏ sót | `o-07` vượt lên trước cursor, có thể không được thấy | Sort key nên bất biến hoặc cần snapshot |
| Đổi `status` của `o-07` khỏi tập lọc | Trang có thể ít phần tử hơn | `o-07` không còn phù hợp | Filter được áp ở thời điểm mỗi truy vấn |
| Đổi score liên tục | Trang thường rung/lặp | Keyset vẫn có thể lặp hoặc sót do score đổi | Chốt ranking version/window hoặc định nghĩa danh sách live |

Một lời hứa như “client duyệt được **mọi bản ghi đúng một lần** qua 100 trang khi dữ liệu liên tục cập nhật” là yêu cầu mạnh. Phải có snapshot/cutoff thực sự, bảng phiên bản, ID immutable và cơ chế ghi nhận tiến độ; chỉ thêm `ORDER BY` hoặc cursor không đủ.

## 12. Kiểm chứng hợp đồng bằng test và số liệu

| Bài kiểm thử | Dữ liệu/tác động | Kết quả mong muốn |
| --- | --- | --- |
| Tie-breaker | 50 bản ghi cùng `createdAt`, `pageSize=7` | Không lặp/không sót ở dataset tĩnh; thứ tự ID nhất quán |
| Lọc trước phân trang | 100 bản ghi, chỉ 13 thỏa filter | Lấy đúng 13 qua các trang; không lọc sau `LIMIT` |
| Thời gian ranh giới | Bản ghi đúng `from`, đúng `to`, trước/sau 1 ms | Bao gồm `from`, loại `to` theo hợp đồng `[from,to)` |
| Chuẩn hóa chuỗi | Trộn chữ hoa/thường, dấu, Unicode | Khớp quy tắc collation đã mô tả |
| Thêm bản ghi trước cursor | Trang 1 xong thì thêm phần tử mới nhất | Không trùng do dịch offset; phần tử mới không xuất hiện bất ngờ ở trang 2 |
| Thay đổi sort/filter | Một đơn bị đổi `updatedAt` hoặc `status` giữa hai request | Hành vi đúng giới hạn đã công bố; nếu cần snapshot thì thử snapshot |
| Bảo vệ token | Sửa `tenant`, filter hash, timestamp hoặc signature | Bị từ chối; không trả dữ liệu tenant khác |
| Token hết hạn/đổi phiên bản | Gửi token cũ | Phản hồi lỗi rõ ràng để khởi động lại |
| Giới hạn trang | `pageSize=0`, `101`, token quá dài | Từ chối đúng hợp đồng; không cấp tài nguyên vô hạn |
| Hiệu năng trang sâu | Đọc trang đầu, giữa, sâu với dữ liệu lớn | Đo p95/p99, lượng dữ liệu đọc, scan/index usage, CPU |
| Thay nút/đọc replica | Failover hoặc đổi read replica giữa hai trang | Mức độ ổn định và độ mới tuân thủ cam kết, không giả định snapshot |
| Cassandra đa partition | Query sang tháng khác và bộ lọc status khác | Không dùng lại state sai query; merge có quy tắc nếu API hỗ trợ |

Đo qua **`explain`/execution plan** của MongoDB, **`EXPLAIN`/`PROFILE`** của Neo4j, thống kê lệnh và latency Redis, traces và paging metrics của Cassandra. Chỉ số quan trọng gồm số bản ghi phải quét cho mỗi bản ghi trả, độ trễ p95/p99, số trang token lỗi, tốc độ di chuyển index và mức tăng latency theo độ sâu trang.

## 13. Bài tập thực hành và câu hỏi phản biện

**Tình huống:** Ứng dụng Java cần cung cấp ba API:

- **A.** Danh sách 1 triệu đơn hàng theo `tenantId`, `status` và khoảng ngày; hiển thị mới nhất trước, hỗ trợ cuộn vô hạn.
- **B.** Bảng xếp hạng 1.000 người dùng theo điểm có thể thay đổi từng giây.
- **C.** Nhật ký sự kiện của một tài khoản, đọc tuần tự theo thời gian, dữ liệu được chia bucket theo tháng.

**Yêu cầu:** Với mỗi API, tự điền bảng đặc tả sau trước khi chọn cơ sở dữ liệu:

```text
scope_and_authorization:
filters_and_null_semantics:
sort_fields_and_tie_breaker:
page_size_limits:
cursor_or_paging_state:
concurrent_change_contract:
required_index_or_partition_key:
consistency_and_replica_assumptions:
failure_and_expiration_behavior:
test_cases:
```

Gợi ý hướng phân tích:

- **A:** MongoDB có thể kết hợp điều kiện và compound index; keyset theo `createdAt, _id` giúp tránh offset sâu. Nếu cần nhiều filter/sort linh hoạt, phải đo và giới hạn các tổ hợp hợp lệ.
- **B:** Redis ZSET thuận tiện cho ranking, nhưng score đổi liên tục và tie-breaker cần được đặc tả. Với bảng xếp hạng không muốn “rung”, cân nhắc chốt một bản ranking theo chu kỳ.
- **C:** Cassandra phù hợp khi partition theo tài khoản/bucket và clustering key phản ánh thứ tự thời gian; khi nối nhiều bucket cần định nghĩa thuật toán merge hoặc giới hạn một bucket mỗi yêu cầu. Paging state của driver cần xử lý như token nội bộ gắn với query.

**Các câu hỏi cần trả lời được:** Nếu hai phần tử có cùng khóa sort thì ai đứng trước? Nếu filter là `status=PAID` nhưng bản ghi đổi thành `REFUNDED` giữa hai trang thì client thấy gì? Nếu trang 2 đi tới replica trễ hơn, kết quả còn bảo đảm như mô tả không? Nếu token đã được ký nhưng mang tenant khác thì có hợp lệ không? Nếu muốn xuất đúng toàn bộ bản ghi tại một thời điểm, keyset bình thường đã đủ hay cần snapshot?

## 14. Checklist trước khi xuất API danh sách

- [ ] Phạm vi truy cập/tenant được áp dụng tại query, độc lập với dữ liệu cursor do client cung cấp.
- [ ] Filter được mô tả chính xác: toán tử, AND/OR, timezone, enum, giá trị thiếu, soft-delete.
- [ ] Sort là thứ tự toàn phần với tie-breaker duy nhất; quy tắc collation/null nhất quán.
- [ ] Có chiến lược phân trang phù hợp: offset có giới hạn, keyset có index, hoặc driver paging state được bảo vệ.
- [ ] Token ràng buộc query và quyền, có signature/expiry/version; giới hạn kích thước và tài nguyên.
- [ ] Ngữ nghĩa khi insert/update/delete giữa các trang được mô tả và kiểm chứng.
- [ ] Index/partition/rank structure hỗ trợ đúng query; không dựa vào scan bất ngờ.
- [ ] Đã test dữ liệu trùng khóa, thay đổi đồng thời, trang sâu, failover và hành vi khi token sai.

**Điểm cốt lõi:** Mô hình truy cập NoSQL bắt đầu từ *điều kiện chọn tập dữ liệu*, *quy tắc xếp thứ tự toàn phần* và *cam kết tiếp tục qua các trang*. Khi ba yếu tố đó được viết thành hợp đồng kiểm thử được, ứng dụng Java mới có cơ sở chọn đúng MongoDB, Redis, Cassandra hay Neo4j cùng cấu trúc index, driver và cơ chế đọc phù hợp.

