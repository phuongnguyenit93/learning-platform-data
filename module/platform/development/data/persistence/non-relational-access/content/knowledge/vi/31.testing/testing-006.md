# Kiểm thử phân trang, thứ tự và dữ liệu thay đổi giữa các trang

## 1. Vì sao phân trang phải được kiểm thử như một hợp đồng dữ liệu?

Khi hiển thị một danh sách có hàng triệu bản ghi, ứng dụng Java không thể trả tất cả dữ liệu cùng lúc. API thường lấy từng trang bằng `limit/offset`, cursor (keyset pagination) hoặc paging state do driver cung cấp. Các phép kiểm thử chỉ xác nhận “mỗi trang có 20 phần tử” là chưa đủ: một kết quả có thể **đúng kích thước nhưng sai thứ tự, trùng phần tử, bỏ sót phần tử hoặc lấy dữ liệu của người dùng khác**.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, các thao tác phân trang cần được kiểm chứng trên bốn kiểu lưu trữ NoSQL:

- **MongoDB** (document): filter, projection, sort, `skip/limit` hoặc điều kiện keyset.
- **Redis** (key-value/sorted set): khoảng chỉ số, điểm số (score), thứ tự thành viên và biến động của tập.
- **Cassandra** (wide-column): thứ tự clustering key trong một partition và paging state của driver.
- **Neo4j** (graph): `ORDER BY`, `SKIP/LIMIT` hoặc điều kiện keyset sau truy vấn đồ thị.

Điểm khó nhất là **dữ liệu có thể thay đổi giữa request trang 1 và trang 2**. Không phải cơ chế phân trang nào cũng cung cấp một ảnh chụp nhất quán (*snapshot*) cho cả phiên duyệt. Mục tiêu kiểm thử là xác nhận **hợp đồng API đã công bố**, phân biệt lỗi triển khai với giới hạn nhất quán của cơ sở dữ liệu.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Sai lầm thường gặp |
|---|---|---|
| Kích thước trang | Số bản ghi tối đa API trả trong một lần | Nhầm `pageSize` của driver với `limit` của API |
| Thứ tự toàn phần | Mọi bản ghi có vị trí xác định trong kết quả | Chỉ sort theo timestamp có thể trùng |
| Offset pagination | Bỏ qua `offset` bản ghi rồi lấy `limit` bản ghi | Nghĩ offset không thay đổi khi dữ liệu bị chèn/xóa |
| Keyset/cursor pagination | Duyệt tiếp sau khóa sắp xếp của bản ghi cuối | Dùng một trường không duy nhất làm cursor |
| Paging state | Token của engine/driver để đọc phần kết quả tiếp theo | Coi token là snapshot bất biến hoặc đem dùng cho truy vấn khác |
| Consistency | Mức bảo đảm dữ liệu nhìn thấy tại mỗi truy vấn | Đồng nhất một lần đọc nhất quán với cả chuỗi đọc |
| Snapshot pagination | Các trang đều lấy từ cùng một tập kết quả tại một thời điểm | Tự tuyên bố snapshot chỉ vì đã dùng cursor |
| Good test oracle | Quy tắc xác định kết quả mong đợi của kiểm thử | So sánh với dữ liệu đang bị ghi đồng thời không kiểm soát |

**Thứ tự toàn phần** là điều kiện tiên quyết cho phân trang có thể dự đoán. Ví dụ, nếu hai đơn hàng có cùng `createdAt`, sắp xếp chỉ theo `createdAt DESC` không xác định thứ tự giữa chúng. Cần thêm khóa phân biệt duy nhất, chẳng hạn `orderId DESC` hoặc `_id DESC`:

```text
ORDER BY createdAt DESC, orderId DESC
Khóa phân trang = (createdAt, orderId)
```

Mọi trang phải dùng **cùng filter, cùng thứ tự và cùng quy tắc so sánh khóa**. Với chuỗi và timestamp phải xét thêm collation, timezone, độ chính xác thời gian và cách so sánh của từng database.

## 3. Định nghĩa hợp đồng API trước khi viết test

Giả sử API:

```http
GET /orders?customerId=c42&limit=20
GET /orders?customerId=c42&limit=20&cursor=eyJ...
```

Response minh họa:

```json
{
  "items": [
    {
      "orderId": "o-102",
      "createdAt": "2026-11-28T10:30:00Z",
      "status": "PAID"
    }
  ],
  "hasNext": true,
  "nextCursor": "opaque-token"
}
```

Cần quy định rõ:

1. **Bộ lọc:** mọi `items` phải thuộc đúng `customerId`, tenant và điều kiện lọc phụ.
2. **Thứ tự:** `createdAt DESC`, nếu bằng nhau thì `orderId DESC`; khóa phụ phải duy nhất trong phạm vi dữ liệu.
3. **Kích thước:** `1 <= limit <= maxLimit`; trang không được vượt `limit`.
4. **Đi tiếp:** nếu `hasNext=true` thì `nextCursor` hợp lệ và có thể dùng; nếu `hasNext=false` thì không cần cursor tiếp theo.
5. **Tính toàn vẹn:** cùng một phép duyệt trên dữ liệu tĩnh không lặp hoặc bỏ sót bản ghi.
6. **Dữ liệu thay đổi:** xác định hợp đồng là **best-effort/live view**, **high-water mark** hay **snapshot nhất quán**; không mặc định cả ba như nhau.
7. **Bảo vệ cursor:** cursor do server tạo, ràng buộc với filter/sort/tenant, có hạn dùng và bị từ chối khi bị sửa hoặc dùng sai ngữ cảnh.
8. **Giới hạn thời gian:** truy vấn phải có timeout và giới hạn tài nguyên; xử lý trang sâu không được làm API treo vô hạn.

Một lựa chọn phổ biến cho feed cập nhật liên tục là **keyset trên khóa tạo bất biến**, với hợp đồng: trang sau trả các bản ghi có khóa nhỏ hơn khóa cuối của trang trước. Dữ liệu mới có khóa lớn hơn ranh giới sẽ không chen vào những trang đã duyệt; tuy nhiên không có bảo đảm snapshot đầy đủ nếu tồn tại thay đổi khóa, chèn dữ liệu cũ hoặc xóa.

## 4. Chuẩn bị fixture có chủ đích

Fixture gồm những tình huống thường khiến test đơn giản bỏ sót lỗi. Ví dụ danh sách ban đầu trong cùng tenant:

| ID | createdAt (UTC) | status | Ghi chú |
|---|---|---|---|
| `o-09` | 2026-11-28 12:00:00 | PAID | Mới nhất |
| `o-08` | 2026-11-28 11:00:00 | PAID | Cùng timestamp với hai bản ghi |
| `o-07` | 2026-11-28 11:00:00 | NEW | Kiểm tra khóa phụ |
| `o-06` | 2026-11-28 11:00:00 | NEW | Kiểm tra khóa phụ |
| `o-05` | 2026-11-28 10:00:00 | PAID | Trang giữa |
| `o-04` | 2026-11-28 09:00:00 | NEW | Trang giữa |
| `o-03` | 2026-11-28 08:00:00 | PAID | Trang cuối |
| `o-02` | 2026-11-28 07:00:00 | NEW | Trang cuối |
| `o-01` | 2026-11-28 06:00:00 | PAID | Cũ nhất |

Chọn `limit=3`, thứ tự đúng là:

```text
Trang 1: o-09, o-08, o-07
Trang 2: o-06, o-05, o-04
Trang 3: o-03, o-02, o-01
Trang 4: không có (nếu client vẫn yêu cầu)
```

Đồng thời thêm bản ghi của **tenant khác** có timestamp lớn hơn `o-09`; nó không được xuất hiện. Chuẩn bị một vài giá trị có dấu tiếng Việt, `null` và timestamp cùng mili-giây trong các test chuyên biệt nếu schema cho phép.

Để test lặp lại được:

- Sử dụng **thời gian cố định** thay cho `Instant.now()` khi seed dữ liệu, tránh thứ tự không ổn định.
- Mỗi test sở hữu tập key/collection/partition độc lập hoặc cleanup rõ ràng.
- Chỉ bắt đầu concurrent mutation tại một điểm đã kiểm soát, chẳng hạn ngay **sau khi trang 1 trả về**.
- Dùng cùng filter/sort với truy vấn thực; không tạo expected result bằng chính thuật toán phân trang đang cần kiểm thử.
- Nếu API dùng cursor có chữ ký và hạn dùng, có thể **cố định clock** hoặc test qua cấu hình TTL để kiểm tra token hết hạn mà không cần `sleep` dài.

## 5. Những bất biến nên kiểm tra ở mọi trang

Với tập dữ liệu tĩnh và thứ tự toàn phần, test nên bao gồm:

```text
0 <= items.size() <= pageSize
Mọi item thỏa filter + tenant
Mọi cặp item kề nhau có thứ tự đúng (không tăng ngoài ý muốn)
Không có ID lặp giữa tất cả các trang
Tập ID của toàn bộ các trang = tập ID mong đợi
Nếu hasNext = true: có nextCursor, và cursor tiếp tục đúng
Nếu hasNext = false: không còn bản ghi nào phía sau ranh giới
Số request tối đa có giới hạn; không được rơi vào vòng lặp cursor lặp
```

Ví dụ với so sánh từ mới đến cũ:

```java
// Các OrderDto được thu thập từ toàn bộ các trang trên fixture tĩnh.
for (int i = 1; i < items.size(); i++) {
    OrderDto previous = items.get(i - 1);
    OrderDto current = items.get(i);

    int byTime = previous.createdAt().compareTo(current.createdAt());
    boolean ordered = byTime > 0
        || (byTime == 0
            && previous.orderId().compareTo(current.orderId()) > 0);

    assertTrue(ordered, "Thứ tự phải giảm dần và không có khóa trùng");
}

assertEquals(
    items.size(),
    items.stream().map(OrderDto::orderId).distinct().count()
);
```

Đoạn trên giả định `OrderDto` đã khai báo với các getter kiểu record và `orderId` so sánh lexicographic đúng theo quy tắc database. Nếu DB áp dụng collation khác hoặc `orderId` là kiểu nhị phân, phép so sánh trong test phải dùng đúng comparator tương ứng.

Ngoài bất biến về dữ liệu, kiểm tra:

- Trường hợp **0**, **1**, **limit - 1**, **limit**, **limit + 1** và nhiều trang.
- `limit=0`, số âm, không phải số, vượt ngưỡng và không truyền `limit`.
- Thứ tự tăng và giảm nếu API hỗ trợ cả hai, bao gồm tie-breaker.
- Cursor rỗng/sai định dạng/bị chỉnh sửa/hết hạn và cursor của tenant/filter khác.
- Trường hợp response rút gọn (projection): vẫn có đủ khóa để tạo cursor nhưng không lộ field nội bộ ngoài API.
- Request song song dùng cùng cursor: nếu hợp đồng hỗ trợ retry đọc thì nên cho kết quả tương đương trong điều kiện dữ liệu tĩnh.
- Bản ghi có kích thước lớn và trang cuối nhỏ; không kéo về vô hạn record trước khi cắt tại Java.

## 6. Offset pagination: kiểm thử bản ghi bị dịch chuyển

Với offset:

```sql
-- Pseudocode: cú pháp thực phụ thuộc NoSQL
ORDER BY createdAt DESC, orderId DESC
SKIP 3 LIMIT 3
```

Giả sử trang 1 đã trả `[o-09, o-08, o-07]`. **Trước khi đọc trang 2**, tạo `o-10` mới hơn tất cả:

```text
Trước chèn: [09,08,07 | 06,05,04 | 03,02,01]
Sau chèn:  [10,09,08 | 07,06,05 | 04,03,02 | 01]
Trang 2 offset=3: [07,06,05]
                         ^^ o-07 đã có ở trang 1
```

Kết quả `o-07` xuất hiện hai lần, dù mỗi query riêng lẻ đều trả đúng tập tại thời điểm thực thi. Nếu xóa `o-09` trước trang 2:

```text
Sau xóa: [08,07,06 | 05,04,03 | 02,01]
Trang 2 offset=3: [05,04,03]
                       ^ o-06 bị bỏ qua
```

**Bài test phải nêu rõ kỳ vọng:** với offset và dữ liệu đang thay đổi, duplicate/missing có thể là giới hạn đã chấp nhận. Nếu sản phẩm yêu cầu không trùng/không thiếu trong điều kiện chèn/xóa, phải đổi chiến lược phân trang hoặc đảm bảo snapshot; test không thể làm offset có tính chất mà thiết kế không có.

Ngoài ra, dùng fixture 100.000 bản ghi và kiểm tra trang sâu; `skip`/offset lớn có thể đòi database duyệt, sắp xếp hoặc bỏ qua nhiều phần tử. Đo query plan, p95 latency và tài nguyên, không kết luận hiệu năng chỉ từ số bản ghi trả về.

## 7. Keyset pagination: kiểm thử ranh giới khóa

Với sắp xếp giảm dần theo `createdAt, orderId`, giả sử bản ghi cuối ở trang trước là:

```text
lastCreatedAt = 2026-11-28T11:00:00Z
lastOrderId    = "o-07"
```

Điều kiện đúng cho trang tiếp theo:

```sql
WHERE createdAt < :lastCreatedAt
   OR (createdAt = :lastCreatedAt AND orderId < :lastOrderId)
ORDER BY createdAt DESC, orderId DESC
LIMIT :limit
```

Đặc biệt kiểm tra lỗi thường gặp:

| Cách viết | Lỗi |
|---|---|
| Chỉ `createdAt < lastCreatedAt` | Bỏ qua `o-06` có cùng timestamp |
| Dùng `createdAt <= lastCreatedAt` mà không có khóa phụ | Lặp bản ghi ở ranh giới |
| Trộn dấu `>` với `DESC` | Đi sai hướng, trả bản ghi cũ/mới ngoài dự kiến |
| Dùng khóa phụ nhưng không `ORDER BY` cùng hai khóa | Ranh giới cursor không tương ứng với thứ tự kết quả |
| Dùng ID không duy nhất hoặc biến động | Trùng/mất bản ghi |
| Dùng timestamp làm tròn khi mã hóa cursor | Các bản ghi cùng mili/micro giây bị phân nhóm sai |

### 7.1. Chèn, xóa và sửa dữ liệu với keyset

Giả sử đã đọc trang 1 `[o-09, o-08, o-07]`:

| Thay đổi trước trang 2 | Hành vi có thể mong đợi với keyset giảm dần | Điều cần test |
|---|---|---|
| Chèn `o-10` mới hơn `o-09` | Không xuất hiện ở các trang tiếp theo của phép duyệt hiện tại | Không chen kết quả mới vào phía trước cursor |
| Chèn `o-05b` với khóa nhỏ hơn `o-07` | Có thể xuất hiện ở trang sau | Hợp đồng live view có cho phép bản ghi phát sinh “phía sau” không? |
| Xóa `o-07` (bản ghi cuối trang 1) | Vẫn có thể duyệt tiếp theo giá trị cursor đã lưu | Không yêu cầu lookup bản ghi cursor đang tồn tại |
| Xóa `o-06` | Trang tiếp theo tự lấp bằng bản ghi còn lại | Không có ô trống giả hoặc vòng lặp |
| Đổi trạng thái không ảnh hưởng sort/filter | Bản ghi có thể trả nội dung mới hơn | Tách tính đúng membership với tính nhất quán giá trị |
| Sửa `createdAt`/khóa sort | Bản ghi có thể di chuyển qua ranh giới và bị bỏ sót hoặc lặp | Cần policy bất biến khóa hoặc snapshot |
| Đổi field tham gia filter (ví dụ status) | Membership có thể đổi giữa hai trang | Công bố và kiểm thử cách hiểu live view |

**Keyset không tự tạo snapshot.** Nếu cần “xuất danh sách đúng y nguyên tại thời điểm bắt đầu”, phải có cơ chế khác: snapshot đọc có thời hạn được hỗ trợ, watermark được định nghĩa đúng theo nghiệp vụ, tập ID được cố định, hoặc một job export/materialized result. Watermark chỉ chặn một số dữ liệu mới; nó không cố định các thao tác xóa hay cập nhật khóa/filter.

### 7.2. Kiểm tra cursor độc lập với bản ghi mốc

Một triển khai lỗi có thể đưa ID của bản ghi cuối vào cursor rồi ở trang tiếp theo đi tìm bản ghi đó để biết timestamp. Nếu bản ghi mốc bị xóa, API trả lỗi hoặc quay lại trang 1. Test: lấy trang đầu, **xóa bản ghi cuối**, dùng lại cursor và xác nhận vẫn tiếp tục theo chính hai khóa đã được lưu trong cursor (nếu đó là hợp đồng API).

Token cursor nên là cấu trúc opaque được kiểm chứng, ví dụ chứa version, cặp khóa chính xác, chiều sort, filter hash, tenant và expiry; ký số bằng HMAC hoặc cơ chế tương đương để phát hiện sửa đổi. Không xem Base64 là biện pháp xác thực.

## 8. Ví dụ kiểm thử tích hợp MongoDB bằng Java và JUnit 5

Ví dụ này kiểm thử **thuật toán keyset thực sự với MongoDB**, không tự giả lập hành vi sort bằng danh sách Java. Giả định dự án đã có JUnit 5, MongoDB Java Sync Driver và Testcontainers MongoDB; Docker khả dụng khi chạy test. Container dùng version minh họa; trong dự án thật nên chọn version tương ứng môi trường triển khai.

### 8.1. Repository mẫu có `limit + 1` để xác định trang tiếp theo

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Projections.*;
import static com.mongodb.client.model.Sorts.*;

import com.mongodb.client.MongoCollection;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.ObjectId;

record OrderCursor(Date createdAt, ObjectId id) {}
record OrderPage(List<Document> items, OrderCursor next, boolean hasNext) {}

final class OrderPages {
    static OrderPage read(
            MongoCollection<Document> orders,
            String customerId,
            int limit,
            OrderCursor after) {

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        Bson filter = eq("customerId", customerId);
        if (after != null) {
            filter = and(filter, or(
                lt("createdAt", after.createdAt()),
                and(
                    eq("createdAt", after.createdAt()),
                    lt("_id", after.id())
                )
            ));
        }

        List<Document> rows = orders.find(filter)
            .projection(include("_id", "createdAt", "status"))
            .sort(orderBy(
                descending("createdAt"),
                descending("_id")
            ))
            .limit(limit + 1)
            .into(new ArrayList<>());

        boolean hasNext = rows.size() > limit;
        List<Document> items = new ArrayList<>(
            rows.subList(0, Math.min(limit, rows.size()))
        );

        OrderCursor next = null;
        if (hasNext) {
            Document last = items.get(items.size() - 1);
            next = new OrderCursor(
                last.getDate("createdAt"),
                last.getObjectId("_id")
            );
        }
        return new OrderPage(items, next, hasNext);
    }
}
```

Ví dụ giữ `ObjectId` và `Date` trong cấu trúc cursor **nội bộ để dễ kiểm thử**. API HTTP thật nên đóng gói cursor thành token được xác thực và ràng buộc filter/tenant. Hàm mẫu không thực hiện bảo vệ token, timeout hay kiểm tra authorization; các kiểm thử contract ở tầng API cần bổ sung những phần này.

### 8.2. Test dữ liệu tĩnh có timestamp trùng

```java
import static org.junit.jupiter.api.Assertions.*;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import org.bson.Document;
import org.bson.types.ObjectId;
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class MongoOrderPaginationIT {
    @Container
    static MongoDBContainer mongo =
        new MongoDBContainer(DockerImageName.parse("mongo:7.0"));

    private static ObjectId id(int value) {
        return new ObjectId(String.format("%024x", value));
    }

    @Test
    void visitsEveryDocumentOnceWhenTimestampsTie() {
        try (MongoClient client = MongoClients.create(
                mongo.getReplicaSetUrl())) {

            MongoCollection<Document> orders =
                client.getDatabase("pagination_it")
                    .getCollection("orders_static");
            orders.deleteMany(new Document());

            Date sameTime = new Date(1_700_000_000_000L);
            for (int i = 1; i <= 6; i++) {
                orders.insertOne(new Document("_id", id(i))
                    .append("customerId", "c42")
                    .append("createdAt", sameTime)
                    .append("status", "NEW"));
            }
            orders.insertOne(new Document("_id", id(99))
                .append("customerId", "other-tenant")
                .append("createdAt", sameTime));

            List<ObjectId> seen = new ArrayList<>();
            OrderCursor cursor = null;
            boolean hasNext;

            do {
                OrderPage page =
                    OrderPages.read(orders, "c42", 2, cursor);
                assertTrue(page.items().size() <= 2);

                for (Document row : page.items()) {
                    seen.add(row.getObjectId("_id"));
                }
                cursor = page.next();
                hasNext = page.hasNext();
            } while (hasNext);

            assertEquals(
                List.of(id(6), id(5), id(4), id(3), id(2), id(1)),
                seen
            );
            assertEquals(6, new HashSet<>(seen).size());
        }
    }
}
```

Đây là test **integration** vì truy vấn chạy trên MongoDB thật trong container. Trong pipeline CI có thể cần cấu hình truy cập Docker. Có thể bổ sung test tạo index `{customerId:1, createdAt:-1, _id:-1}` và phân tích `explain` để xác nhận hiệu năng, nhưng tính đúng trang không được quyết định chỉ bằng việc index có tồn tại.

### 8.3. Kiểm thử thay đổi giữa trang 1 và trang 2

Thêm vào cùng lớp kiểm thử (một collection riêng để tránh ảnh hưởng test khác):

```java
@Test
void newlyInsertedHeadDoesNotReappearAfterCursor() {
    try (MongoClient client = MongoClients.create(
            mongo.getReplicaSetUrl())) {

        MongoCollection<Document> orders =
            client.getDatabase("pagination_it")
                .getCollection("orders_mutating");
        orders.deleteMany(new Document());

        Date base = new Date(1_700_000_000_000L);
        for (int i = 1; i <= 4; i++) {
            orders.insertOne(new Document("_id", id(i))
                .append("customerId", "c42")
                .append("createdAt", base)
                .append("status", "NEW"));
        }

        OrderPage first = OrderPages.read(orders, "c42", 2, null);
        assertEquals(
            List.of(id(4), id(3)),
            first.items().stream()
                .map(d -> d.getObjectId("_id")).toList()
        );

        // Một đơn hàng mới nằm trước ranh giới của trang đã đọc.
        orders.insertOne(new Document("_id", id(5))
            .append("customerId", "c42")
            .append("createdAt", new Date(base.getTime() + 1000))
            .append("status", "NEW"));

        // Xóa ngay bản ghi mốc; cursor phải dùng giá trị đã giữ.
        orders.deleteOne(new Document("_id", id(3)));

        OrderPage second =
            OrderPages.read(orders, "c42", 2, first.next());
        assertEquals(
            List.of(id(2), id(1)),
            second.items().stream()
                .map(d -> d.getObjectId("_id")).toList()
        );
        assertFalse(second.hasNext());
    }
}
```

Đặt phương thức kiểm thử này **bên trong lớp** `MongoOrderPaginationIT` ở mục 8.2, trước dấu `}` kết thúc lớp; nó dùng lại `mongo` và hàm `id` đã định nghĩa. Phép thử xác nhận hai tính chất: ID mới ở đầu không chen vào trang sau, và xóa bản ghi làm mốc không khiến cursor mất hiệu lực. Nó **không** xác nhận snapshot cho mọi thay đổi dữ liệu.

## 9. Redis: kiểm thử sorted set có score trùng và phần tử biến động

Redis không có một lệnh phân trang chung cho mọi kiểu dữ liệu. Với danh sách có thứ tự, **sorted set** thường được sử dụng:

```redis
ZADD orders:feed 100 o-09 90 o-08 90 o-07 90 o-06 80 o-05
ZRANGE orders:feed 0 2 REV WITHSCORES
ZRANGE orders:feed 3 5 REV WITHSCORES
```

Từ Redis 6.2, `ZRANGE ... REV` có thể dùng để lấy thứ tự giảm dần. Với các member có cùng score, Redis sử dụng thứ tự từ điển của member để phân biệt, và chiều duyệt đảo ngược thứ tự tương ứng. **Test không được giả định kết quả tie bằng thứ tự chèn**.

Kịch bản cần thử:

1. Có nhiều member cùng score, trong đó một nhóm tie vượt qua ranh giới của hai trang.
2. Chèn member với score cao hơn giữa trang 1 và trang 2: offset/rank pagination có thể lặp.
3. `ZREM` member trước trang 2: offset có thể bỏ sót.
4. `ZADD` thay đổi score của member đã đọc hoặc chưa đọc: member có thể di chuyển qua ranh giới.
5. Member bị xóa khỏi sorted set nhưng giá trị chi tiết vẫn còn ở hash khác (hoặc ngược lại); API phải xử lý tham chiếu thiếu.
6. Nhiều client cập nhật cùng sorted set: kiểm thử order và membership theo hợp đồng live view.

Nếu dùng keyset theo score, **chỉ lưu score là không đủ** khi nhiều member cùng score. Cần có chiến lược xử lý cả thành viên đồng điểm, chẳng hạn cursor chứa cặp `(score, member)` và truy vấn đúng thứ tự kết hợp; hoặc thiết kế key có thứ tự duy nhất phù hợp. Redis không có phép lọc keyset theo cặp `(score, member)` tương đương SQL trên mọi phiên bản/cấu trúc, nên cần kiểm thử phương pháp triển khai cụ thể, tránh viết một lệnh `BYSCORE` rồi tự cho là đã xử lý tie. Không gộp score và ID vào một số floating-point nếu có nguy cơ mất độ chính xác.

**Không dùng `SCAN` như phân trang ổn định cho UI.** SCAN là cơ chế duyệt key với cursor, có thể trả số phần tử biến động hoặc trùng khi tập dữ liệu đang thay đổi; nó không cung cấp thứ tự sản phẩm. Dùng SCAN cho công cụ duyệt/batch có hợp đồng phù hợp và xử lý duplicate khi cần.

## 10. Cassandra: kiểm thử paging state, partition và consistency

Cassandra phục vụ truy vấn dựa vào partition key và clustering key. Ví dụ bảng:

```sql
CREATE TABLE orders_by_customer (
    customer_id text,
    created_at timestamp,
    order_id timeuuid,
    status text,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

Với `WHERE customer_id = ?`, các dòng trong một partition được tổ chức theo thứ tự clustering. **Không giả định Cassandra hỗ trợ ORDER BY tùy ý qua nhiều partition hoặc theo một field không thuộc clustering key.**

Phân trang với DataStax Java Driver 4 sử dụng paging state của truy vấn. Ví dụ code minh họa xử lý **một page của AsyncResultSet**, thay vì duyệt toàn bộ kết quả rồi cắt tại Java:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletionStage;

SimpleStatement stmt = SimpleStatement.builder(
        "SELECT order_id, created_at, status " +
        "FROM orders_by_customer WHERE customer_id = ?")
    .addPositionalValue(customerId)
    .setPageSize(20)
    .build();

CompletionStage<AsyncResultSet> stage = session.executeAsync(stmt);
stage.thenAccept(result -> {
    List<String> ids = new ArrayList<>();
    result.currentPage().forEach(row ->
        ids.add(row.getUuid("order_id").toString())
    );

    boolean more = result.hasMorePages();
    // Tạo response từ ids; paging state cần được quản lý bởi tầng API
    // nếu muốn duyệt trang qua nhiều HTTP request.
});
```

Ở API thật, nếu cần continuation token, lấy paging state được driver cung cấp và áp dụng lại cho **cùng statement, tham số, consistency và ngữ cảnh**; kiểm tra tính tương thích phiên bản và bảo vệ token. Ví dụ trên chỉ minh họa **đọc đúng một trang**, không giả vờ đã triển khai token truyền qua HTTP.

Test quan trọng cho Cassandra:

- Trang tiếp theo sau **rất nhiều bản ghi trong cùng partition**; kiểm tra phần tử cuối/đầu và không lặp trên dữ liệu tĩnh.
- Paging state với query/filter khác, partition khác, tenant khác; API phải chặn dùng sai ngữ cảnh.
- Thay đổi dữ liệu giữa các page: paging state **không phải snapshot nhất quán**, nên cần kiểm tra hành vi được chấp nhận.
- Một replica hỏng và các consistency level khác nhau; tách `UnavailableException`, timeout và lỗi client.
- Cấu hình page size không đồng nghĩa số record HTTP đã trả nếu tầng ứng dụng tự động fetch trang tiếp theo.
- Partition lớn, tombstone hoặc dữ liệu không đồng đều: test timeout và chi phí các trang sâu.
- Truy vấn có timestamp trùng: clustering key phụ `order_id` bảo đảm thứ tự xác định theo comparator được khai báo.

Các thao tác ghi/chèn đồng thời giữa các lần đọc có thể khiến kết quả trang không phản ánh một thời điểm duy nhất; nếu nghiệp vụ cần snapshot, cần giải pháp lưu tập kết quả hoặc cơ chế nhất quán riêng đã được thiết kế và kiểm chứng.

## 11. Neo4j: kiểm thử ORDER BY, keyset và fan-out của graph

Truy vấn có thứ tự xác định và filter tenant/customer:

```cypher
MATCH (o:Order {customerId: $customerId})
RETURN o.orderId AS orderId, o.createdAt AS createdAt, o.status AS status
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit
```

Trang tiếp theo dùng keyset:

```cypher
MATCH (o:Order {customerId: $customerId})
WHERE o.createdAt < $afterCreatedAt
   OR (o.createdAt = $afterCreatedAt AND o.orderId < $afterOrderId)
RETURN o.orderId AS orderId, o.createdAt AS createdAt, o.status AS status
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit
```

Dùng truy vấn đầu khi chưa có cursor. Nếu `orderId` là chuỗi, điều kiện so sánh phải trùng quy tắc thứ tự và kiểu dữ liệu thực tế. Nên kiểm tra plan bằng `EXPLAIN`/`PROFILE` khi dữ liệu lớn và tạo index phù hợp với truy vấn.

Khác với truy vấn document, một truy vấn đồ thị có thể tạo **nhiều hàng cho cùng một node** do nhiều quan hệ:

```cypher
MATCH (o:Order)-[:HAS_ITEM]->(i:Item)
RETURN o.orderId AS orderId
ORDER BY orderId DESC
LIMIT 20
```

Nếu một đơn hàng có 10 dòng hàng, `LIMIT 20` giới hạn **hàng sau MATCH**, không bảo đảm 20 đơn hàng duy nhất. Test phải bắt lỗi nhân bản do fan-out, và triển khai có thể cần chọn node đơn hàng trước, sau đó truy vấn chi tiết, hoặc dùng `DISTINCT`/aggregation đúng vị trí với sort.

Bộ test Neo4j nên có:

- Hai node cùng timestamp, một khóa orderId duy nhất; phân trang ranh giới tie.
- Một node có nhiều relationship; kiểm tra không nhân đôi đơn hàng trong danh sách.
- Thêm/xóa relationship giữa các trang; xác định membership có bị ảnh hưởng hay không.
- Sửa field sort của node; ghi nhận duplicate/missing có thể phát sinh khi dùng live keyset.
- Chuyển writer/reader trong cluster; xác nhận transaction retry và tính mới dữ liệu phù hợp yêu cầu.
- Truy vấn quá sâu/đồ thị fan-out lớn; đo query plan và timeout, không chỉ đếm items trả về.

## 12. Ma trận kiểm thử dữ liệu động

Một ma trận nhỏ, có thể áp dụng cho từng loại NoSQL và cơ chế phân trang:

| ID | Thao tác giữa trang 1 và 2 | Offset | Keyset | Paging state |
|---|---|---|---|---|
| D1 | Không thay đổi | Không trùng/không thiếu | Không trùng/không thiếu | Không trùng/không thiếu theo truy vấn và dữ liệu tĩnh |
| D2 | Chèn phía trước ranh giới | Có thể trùng | Thường không chen vào trang sau | Phụ thuộc engine; không mặc định snapshot |
| D3 | Xóa phía trước ranh giới | Có thể thiếu | Không cần bù offset | Phụ thuộc engine |
| D4 | Chèn phía sau ranh giới | Có thể xuất hiện | Có thể xuất hiện | Phụ thuộc engine |
| D5 | Sửa khóa sort cho một bản ghi | Có thể trùng/thiếu | Có thể trùng/thiếu | Phụ thuộc engine |
| D6 | Nhiều bản ghi có cùng khóa chính sort | Không ổn định nếu thiếu tie-break | Bỏ sót nếu cursor thiếu tie-break | Xác nhận clustering/order tương ứng |
| D7 | Bản ghi ranh giới bị xóa | Offset tiếp tục theo vị trí hiện tại | Có thể tiếp tục theo cặp khóa trong token | Kiểm chứng trạng thái thực tế của driver |
| D8 | Một replica/node failover giữa hai trang | Có thể lỗi hoặc đổi kết quả | Có thể lỗi hoặc đổi kết quả | Có thể lỗi hoặc cần token hợp lệ/khởi tạo lại |

Bảng mô tả các **rủi ro và xu hướng**, không phải bảo đảm chung cho mọi database. Trong mỗi test phải ghi rõ mức nhất quán, thời điểm mutation, loại khóa, định tuyến node và expectation đã thống nhất cho API.

### 12.1. Test đồng thời có thể tái lập

Không nên để hai thread chạy tự do rồi khẳng định thiếu/trùng là lỗi; điều đó tạo test không ổn định. Cần barrier rõ ràng:

```mermaid
sequenceDiagram
    participant T as Test controller
    participant R as Reader
    participant W as Writer
    participant D as NoSQL
    T->>R: Đọc trang 1
    R->>D: Query lần 1
    D-->>R: items + cursor
    R-->>T: Trang 1 hoàn tất
    T->>W: Áp dụng mutation đã định
    W->>D: Insert / update / delete
    D-->>W: Đã ghi theo consistency cấu hình
    W-->>T: Mutation được xác nhận
    T->>R: Đọc trang 2 bằng cursor
    R->>D: Query lần 2
    D-->>R: Trang 2
    R-->>T: Kết quả để đối chiếu hợp đồng
```

Ở đây, mỗi bước chỉ chuyển tiếp sau khi thao tác trước đã xác nhận thành công theo chính sách ghi yêu cầu. Nếu dùng replication bất đồng bộ hoặc consistency yếu, cần tách test “đã ACK ghi” khỏi test “đã nhìn thấy ghi ở đường đọc”, tránh kết luận sai từ propagation delay.

### 12.2. Sửa trường tham gia filter và khóa thứ tự

Không chỉ kiểm thử insert/delete. Ví dụ filter `status=PAID`: sau trang 1, đổi `o-06` từ `NEW` sang `PAID`. Nếu nó có khóa sort ở sau cursor, live view có thể đưa nó vào trang 2. Nếu đổi `o-08` từ `PAID` sang `CANCELLED`, nó đã được nhìn thấy ở trang 1 nhưng không còn thuộc tập mới. Không nên kết luận “snapshot sai” nếu API chưa từng cam kết snapshot.

Với khóa tạo `createdAt`, tốt nhất hạn chế thay đổi sau khi tạo và dùng khóa phụ bất biến. Nhưng ngay cả khi khóa sort bất biến, **delete, backfill và đổi field lọc** vẫn có thể làm tập kết quả thay đổi.

## 13. Test cursor như một ranh giới bảo mật và độ tin cậy

Cursor thường chứa thông tin đủ để tiếp tục truy vấn. Test API phải coi nó là input không tin cậy, kể cả khi endpoint chỉ phục vụ nội bộ.

| Case | Kết quả API mong muốn |
|---|---|
| Token hợp lệ, cùng tenant/filter/sort | Trả trang tiếp theo đúng hướng |
| Token bị đổi một ký tự hoặc sai chữ ký | Trả lỗi input hợp lệ theo hợp đồng, ví dụ HTTP 400 |
| Token của tenant A dùng cho tenant B | Từ chối, không rò rỉ dữ liệu tenant A |
| Token của filter `PAID` dùng cho `NEW` | Từ chối hoặc bắt đầu traversal mới theo contract, không âm thầm nối sai |
| Token đã hết hạn | Trả lỗi hết hạn hoặc yêu cầu bắt đầu lại, có mã lỗi rõ |
| Token của schema/version khác | Xử lý theo chính sách tương thích, không parse tùy tiện |
| `limit` tăng bất thường | Chặn mức max trên server |
| Token rất dài, định dạng lỗi, Unicode bất thường | Từ chối nhanh, không làm parser tốn nhiều CPU/heap |
| Dùng lại cursor hợp lệ trong tập dữ liệu tĩnh | Kết quả ổn định theo hợp đồng |
| Dùng cursor cũ sau migration/query đổi schema | Báo không tương thích hoặc hỗ trợ migration có kiểm thử |

Khi so sánh cursor ở test, không phụ thuộc vào **nội dung mã hóa nội bộ** nếu API công bố token opaque; thay vào đó kiểm tra hành vi trang tiếp theo và phản ứng với token không hợp lệ. Nên có test unit riêng cho việc ký/giải mã token có version và TTL.

Tránh trả raw database paging state chưa được bảo vệ khi nó liên quan tới thông tin nội bộ, tenant hoặc query; token nên được đóng gói theo hợp đồng API và giới hạn thời gian sử dụng.

## 14. Kiểm thử tính nhất quán qua nhiều trang

Có nhiều yêu cầu sản phẩm khác nhau, cần phân biệt trước khi đánh giá kết quả:

| Hợp đồng | Cách hiểu | Cách test |
|---|---|---|
| **Live/best effort** | Trang sau dựa trên dữ liệu hiện hành và ranh giới cursor | Chèn/xóa/sửa có kiểm soát, chỉ assert các bất biến được cam kết |
| **High-water mark** | Không lấy những bản ghi có khóa lớn hơn mốc ban đầu | Chèn dữ liệu mới sau khi bắt đầu; xác nhận không lọt vào kết quả nếu khóa vượt mốc |
| **Snapshot** | Tập bản ghi và giá trị được cố định theo thời điểm/cơ chế snapshot | Chụp expected ở điểm bắt đầu; chèn/xóa/sửa rồi xác nhận các trang phản ánh snapshot |
| **Export theo batch** | Quét đủ dữ liệu theo quy tắc export, có checkpoint/restart | Theo dõi ID, checkpoint, dedup, tính đầy đủ và khả năng resume |

**High-water mark không tự giải quyết deletion/update.** Nếu bản ghi được xóa sau thời điểm bắt đầu, việc giữ khóa trần không bảo đảm đọc lại được giá trị cũ. Tương tự, thao tác chèn backdated có thể tạo bản ghi nằm dưới mốc và lọt vào tập duyệt.

Nếu cần snapshot thực sự, kiểm thử thêm:

1. Thời điểm snapshot được xác định rõ và có giới hạn vòng đời.
2. Truy vấn trang 1–N dùng đúng snapshot/context đã tạo.
3. Ghi đồng thời không làm thay đổi membership và giá trị theo định nghĩa snapshot.
4. Snapshot hết hạn thì trả lỗi rõ; không âm thầm đổi sang dữ liệu live.
5. Có giới hạn tài nguyên khi giữ snapshot dài, nhất là export số lượng lớn.

Không suy rằng `readConcern=majority` của MongoDB, consistency level `QUORUM` của Cassandra hoặc một bookmark Neo4j tự động cung cấp snapshot xuyên nhiều HTTP request; chúng giải quyết những khía cạnh nhất quán khác nhau. Cơ chế snapshot cụ thể phải được xác minh theo phiên bản database, transaction model và vòng đời client.

## 15. Kiểm thử hiệu năng và truy vấn trang sâu

Một hệ thống có thể trả đúng dữ liệu nhưng quá chậm ở trang sâu, nhất là khi số record tăng hoặc có nhiều key cùng giá trị sort.

| Đo lường | Lý do cần |
|---|---|
| p50/p95/p99 latency theo số trang | Phát hiện độ trễ tăng khi duyệt sâu |
| Database rows/documents scanned | Kiểm tra filter/index, tránh quét dư |
| Bytes trên đường mạng và JVM allocation | Tránh fetch toàn bộ rồi cắt trong Java |
| Số query/round-trip mỗi HTTP request | Phát hiện N+1 hoặc fetching không kiểm soát |
| CPU/heap/GC của Java | Theo dõi page size quá lớn hoặc giữ nhiều trang |
| Timeouts và retries | Phát hiện request mất dữ liệu do retry hoặc failover |
| Cursor validation errors | Phát hiện token hết hạn/sai ngữ cảnh trong vận hành |

Ví dụ so sánh trên dữ liệu 100.000 đơn hàng:

- Offset 0/1.000/50.000 tại cùng `limit=50`.
- Keyset trang 1 và trang sâu bằng cursor hợp lệ tại cùng `limit=50`.
- Trang có nhiều bản ghi trùng timestamp.
- Trang có projection nhỏ và trang chứa trường blob/mảng lớn.
- Đọc khi một node NoSQL chậm hoặc failover, đối chiếu response và độ trễ.

Dùng cùng phân phối dữ liệu, tenant, index, concurrency và mức consistency để kết quả có thể so sánh. Đo plan thực tế: MongoDB `explain`, Neo4j `PROFILE`, Cassandra metrics/tracing có kiểm soát, Redis metrics độ trễ và lệnh theo cấu trúc key. Không hứa keyset luôn nhanh hơn trong mọi query: index và data model có thể quyết định phần lớn chi phí.

## 16. Cấu trúc bộ test đề xuất

Áp dụng các lớp kiểm thử có mục tiêu rõ:

| Lớp | Phạm vi | Ví dụ |
|---|---|---|
| Unit test | Encode/decode cursor, comparator, giới hạn input | Token đổi một byte phải bị từ chối |
| Contract/API test | HTTP status, schema, filter, page size, nextCursor | Tenant B không đọc dữ liệu tenant A |
| Integration test | Query thật trên MongoDB/Redis/Cassandra/Neo4j | Ties vượt ranh giới và trang cuối |
| Concurrency test | Mutation giữa các page ở điểm cố định | Chèn head, xóa anchor, sửa khóa sort |
| Property-based test | Dữ liệu ngẫu nhiên nhưng có seed cố định, nhiều ties | Trên dữ liệu tĩnh, toàn bộ ID xuất hiện đúng một lần |
| Failure/chaos test | Timeout, failover, replica/node không sẵn sàng | Không trả cursor sai hoặc lặp dữ liệu không kiểm soát |
| Performance test | Nhiều bản ghi, trang sâu, page size khác nhau | p95 và số record scanned trong ngân sách |

### 16.1. Property-based testing cho dữ liệu tĩnh

Sinh các tập dữ liệu với `N=0..1000`, timestamp ngẫu nhiên từ tập nhỏ (để cố tình tạo tie), ID duy nhất và tenant khác nhau. Với mỗi seed:

1. Dùng comparator độc lập để tính thứ tự mong đợi trên dữ liệu cố định.
2. Gọi repository/API lặp trang tới khi `hasNext=false`, có giới hạn số vòng lặp để chống cursor không tiến.
3. Nối kết quả, so sánh đầy đủ với expected list, đồng thời assert set ID không trùng.
4. Lặp với các page size: 1, 2, 3, 7, 20, 100 và các trường hợp ranh giới.
5. Khi lỗi, log seed, filter, sort, cursor và các ID liên quan để tái hiện.

Đây là dạng **metamorphic test** hữu ích: trên tập dữ liệu tĩnh, nối các trang với page size 1 hay 20 phải cho **cùng thứ tự toàn cục**, chỉ khác vị trí chia trang. Nếu kết quả khác, có thể cursor bỏ sót tie hoặc mỗi lần đọc dùng comparator khác nhau.

## 17. Bài thực hành: danh sách đơn hàng thay đổi liên tục

**Bối cảnh:** Một ứng dụng Java cung cấp `GET /orders` dùng MongoDB để liệt kê đơn hàng của khách theo `createdAt DESC, _id DESC`, mặc định 20 bản ghi/trang. Endpoint cho phép client dùng cursor, còn hệ thống ghi đơn hàng liên tục.

### Phần A — Thiết kế API và fixture

1. Viết contract cho `limit`, `hasNext`, `nextCursor`, thứ tự và xử lý token sai.
2. Seed 45 bản ghi cho tenant A, 5 bản ghi tenant B. Cố tình cho 15 bản ghi có cùng timestamp và đưa tie qua ranh giới trang.
3. Tạo index thử nghiệm phục vụ filter và sort: `{customerId:1, createdAt:-1, _id:-1}`.
4. Trả projection chỉ gồm `_id`, `createdAt`, `status` và trường thực sự cần dùng.
5. Viết test so sánh toàn bộ ID mong đợi khi `limit=1`, `7`, `20`, `100`.

### Phần B — Kiểm thử mutation

| Tình huống | Thao tác sau trang đầu | Kỳ vọng với live keyset |
|---|---|---|
| M1 | Chèn đơn mới hơn mọi đơn hiện có | Không xuất hiện ở các trang tiếp theo |
| M2 | Chèn đơn có khóa nằm phía sau cursor | Có thể xuất hiện ở trang sau |
| M3 | Xóa bản ghi mốc của trang đầu | Trang 2 tiếp tục theo khóa đã lưu |
| M4 | Xóa một bản ghi ở trang sau | Trả những bản ghi còn lại theo thứ tự |
| M5 | Sửa field `status` không thuộc filter/sort | Membership không đổi nhưng giá trị có thể mới |
| M6 | Sửa `createdAt` khiến bản ghi qua ranh giới | Quan sát và mô tả giới hạn; cân nhắc bất biến khóa |
| M7 | Sử dụng cursor tenant A ở tenant B | Từ chối, không có dữ liệu lộ chéo |

### Phần C — So sánh cơ chế

Đổi một bản API sang offset pagination, chạy các mutation M1 và M3, giải thích sự khác biệt. Sau đó chọn một cấu trúc tương tự ở Redis sorted set, Cassandra hoặc Neo4j và chứng minh các ca tie/mutation trên database thứ hai. So sánh khó khăn thực tế của hai mô hình lưu trữ, nhất là khả năng sắp xếp đúng và đảm bảo snapshot.

### Phần D — Tiêu chí nghiệm thu

- Không lặp hoặc bỏ sót ID khi dữ liệu **tĩnh**.
- Thứ tự toàn phần đúng, kể cả các bản ghi có cùng timestamp.
- Cursor hợp lệ, tiến được, từ chối sai tenant/filter/sort và token bị giả mạo.
- Hành vi khi dữ liệu thay đổi phù hợp hợp đồng đã công bố, có test chứng minh.
- Có log/metrics cho lỗi cursor, query timeout và chi phí trang sâu.
- Bài test có seed và thao tác mutation xác định, chạy lặp lại được trong CI.

## 18. Những lỗi cần tránh

| Lỗi | Biểu hiện | Cách khắc phục |
|---|---|---|
| Sort chỉ theo timestamp | Có bản ghi bị thiếu khi cùng timestamp | Thêm tie-breaker duy nhất và so sánh đủ hai khóa |
| Dùng `<=` ở cursor không có điều kiện tie | Lặp bản ghi mốc | Dùng ranh giới strict và khóa phụ đúng |
| Test chỉ trang đầu | Không phát hiện lỗi ở ranh giới | Kiểm tra mọi trang, trang cuối và trang rỗng |
| Offset trên dữ liệu ghi liên tục nhưng kỳ vọng snapshot | Trùng/mất ID giữa các trang | Dùng contract live rõ ràng hoặc cơ chế snapshot |
| Dùng Redis SCAN cho danh sách có thứ tự | Thứ tự không bảo đảm, có thể trùng | Dùng cấu trúc sắp xếp phù hợp |
| Cho rằng paging state Cassandra là snapshot | Kỳ vọng sai với concurrent writes | Test hành vi thực, định nghĩa consistency contract |
| Neo4j MATCH tạo nhiều hàng cho một node | Trả ít đối tượng duy nhất hơn limit | Xác định đơn vị phân trang, tránh fan-out |
| Đọc hết dữ liệu rồi cắt ở Java | Kết quả nhỏ nhưng IO và heap lớn | Limit/fetch ở database và driver |
| Token cursor không gắn với tenant/filter | Truy cập nhầm hoặc lộ dữ liệu | Ký và xác thực ngữ cảnh của token |
| Test dữ liệu động theo timing ngẫu nhiên | Flaky, không tái hiện được | Barrier, fixture, clock/seed cố định |
| Gọi `count(*)` trên mọi trang không cần thiết | Tốn tài nguyên và total có thể nhanh lỗi thời | Dùng `limit + 1` hoặc count có ngân sách riêng |

## 19. Checklist cuối bài

- [ ] Có thứ tự toàn phần và khóa phụ duy nhất.
- [ ] Truy vấn và cursor dùng cùng filter, direction, comparator.
- [ ] Test đủ ranh giới page size và trang cuối.
- [ ] Test timestamp trùng, null/encoding/collation theo schema.
- [ ] Test data tĩnh: không trùng, không thiếu và thứ tự ổn định.
- [ ] Test insert, delete, update sau trang 1 bằng điểm đồng bộ rõ ràng.
- [ ] Hợp đồng live view, watermark hay snapshot được nêu tường minh.
- [ ] Cursor được xác thực, ràng buộc tenant/filter và xử lý hết hạn.
- [ ] Đã kiểm chứng đặc thù MongoDB, Redis, Cassandra hoặc Neo4j đang dùng.
- [ ] Đo trang sâu, query plan, timeout, round-trip và memory.
- [ ] Có test integration trên database thật hoặc container phù hợp.
- [ ] Test có thể tái hiện và cung cấp thông tin đủ để tìm nguyên nhân khi thất bại.

## 20. Kết luận

Kiểm thử phân trang hiệu quả phải kiểm tra **thứ tự**, **ranh giới trang**, **tính toàn vẹn của cursor** và **hành vi khi dữ liệu thay đổi**. Trên dữ liệu tĩnh, có thể yêu cầu kết quả đầy đủ và không trùng. Trên dữ liệu liên tục biến động, phải chọn hợp đồng nhất quán cụ thể rồi viết test theo đúng điều mà database và thiết kế API thực sự bảo đảm.

Với Java truy cập MongoDB, Redis, Cassandra và Neo4j, cùng một khái niệm “trang tiếp theo” có thể dùng các cơ chế hoàn toàn khác nhau. Hiểu rõ giới hạn của mỗi cơ chế, thử nghiệm mutation có kiểm soát và xác minh kết quả qua nhiều trang giúp ngăn những lỗi âm thầm mà test trang đầu không thể phát hiện.
