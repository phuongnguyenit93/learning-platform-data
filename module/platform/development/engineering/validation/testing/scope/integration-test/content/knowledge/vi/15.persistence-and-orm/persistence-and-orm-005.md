# Pagination, sorting và thứ tự kết quả xác định

## 1. Vì sao một danh sách trả đủ số lượng vẫn có thể sai?

Giả sử API `GET /orders?status=PAID&page=0&size=2` trả HTTP `200 OK` và đúng hai bản ghi. Bài test chỉ xác nhận `items.size()==2` sẽ xanh ngay cả khi kết quả không đúng thứ tự, một đơn hàng xuất hiện ở cả hai trang hoặc một đơn khác bị bỏ sót khi client chuyển trang.

Trong SQL, **nếu thiếu `ORDER BY` thì thứ tự các row không được bảo đảm**. Ngay cả `ORDER BY created_at DESC` cũng chưa tạo thứ tự toàn phần nếu nhiều đơn hàng có cùng `created_at`. PostgreSQL có thể lựa chọn execution plan và trình tự các row cùng khóa khác nhau giữa các lần chạy. Một query có thể tình cờ ổn định trên laptop nhưng không ổn định trên CI hoặc khi có nhiều dữ liệu.

Bài **“Pagination, sorting và thứ tự kết quả xác định”** thuộc chương **Persistence và ORM** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Trong bối cảnh module kiểm thử tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, chúng ta tập trung vào Spring Data JPA, PostgreSQL Testcontainers, JUnit, fixture và transaction để bảo vệ chất lượng kết quả phân trang trong CI.

### Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt filtering, sorting, pagination và tính nhất quán snapshot.
2. Thiết kế **thứ tự toàn phần** bằng cách thêm khóa duy nhất để phá tie.
3. So sánh offset pagination với keyset/cursor pagination khi dữ liệu thay đổi.
4. Dùng `Pageable`, `PageRequest`, `Sort`, `Page` và `Slice` đúng mục đích.
5. Viết JUnit + Spring TestContext + PostgreSQL Testcontainers để kiểm tra phân trang với timestamp trùng nhau.
6. Nhận diện vấn đề khi page qua collection fetch join, count query, NULL sort và collation.
7. Đặt ra hợp đồng HTTP, cursor, giới hạn quyền truy cập, chiến lược index và isolation phù hợp.

## 2. Những khái niệm phải tách bạch

| Khái niệm | Câu hỏi được giải quyết | Ví dụ | Sai lầm điển hình |
| --- | --- | --- | --- |
| **Filtering** | Bản ghi nào thuộc tập kết quả? | `WHERE status='PAID'` | Mỗi trang dùng filter khác nhau |
| **Sorting** | Trong tập đó, bản ghi nào đứng trước? | `ORDER BY created_at DESC,id DESC` | Sort chỉ bằng trường không duy nhất |
| **Pagination** | Trả cửa sổ nào của danh sách? | `LIMIT 20 OFFSET 40` | Bỏ qua quá nhiều bản ghi hoặc anchor sai |
| **Consistency** | Các trang quan sát dữ liệu tại thời điểm nào? | MVCC snapshot, watermark | Nghĩ `ORDER BY` khóa cố định toàn bộ tập |

Một truy vấn phân trang đúng cần filter, sort và window **trong database**, theo thứ tự logic. Nếu lấy 20 bản ghi tùy ý bằng `LIMIT 20`, sau đó mới sort trong Java, kết quả chỉ là “20 bản ghi đã chọn được sắp xếp”, **không phải 20 bản ghi đầu tiên của danh sách đã sắp xếp**.

### Tính xác định trong một snapshot

Với cùng dữ liệu, cùng collation và cùng chính sách null, một truy vấn cần có thứ tự toàn phần. Nếu sort chính không duy nhất, hãy thêm tie-breaker độc nhất như khóa chính `id`. Ví dụ:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Điều này làm kết quả xác định **với tập dữ liệu đang được quan sát**. Nó không biến dữ liệu thành bất biến qua các lần HTTP request: insert, delete hoặc update vẫn có thể thay đổi tập kết quả.

## 3. Vì sao ORDER BY một trường là chưa đủ?

Giả sử PostgreSQL có dữ liệu:

| id | status | created_at | total_minor |
| ---: | --- | --- | ---: |
| 11 | PAID | 2026-06-01 10:05:00Z | 10000 |
| 12 | PAID | 2026-06-01 10:05:00Z | 12000 |
| 13 | PAID | 2026-06-01 10:05:00Z | 13000 |
| 14 | PAID | 2026-06-01 10:03:00Z | 14000 |
| 15 | PAID | 2026-06-01 10:01:00Z | 15000 |
| 16 | DRAFT | 2026-06-01 10:06:00Z | 999 |

Query sau **chưa** xác định được thứ tự giữa ID 11, 12 và 13:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 2;
~~~

Nếu database trả `[11,12]` ở trang 0 và sau đó sắp nhóm timestamp hòa nhau thành `[13,11,12]` khi tính trang 1, có khả năng một row đã được đưa vào trang trước lại xuất hiện ở trang sau hoặc một row bị bỏ sót. Không có ràng buộc SQL nào yêu cầu các row cùng khóa `created_at` phải giữ nguyên thứ tự.

Khắc phục:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 2;
~~~

Với dữ liệu trên, toàn bộ thứ tự `PAID` là `[13,12,11,14,15]`. Khi `size=2`, các trang dự kiến là `[13,12]`, `[11,14]`, `[15]`.

### Tie-breaker không nhất thiết là một sequence

`id` là lựa chọn phổ biến vì unique và ổn định, nhưng bạn cũng có thể dùng một khóa unique khác. Điều quan trọng là **khóa cuối cùng trong sort phải phân biệt tất cả các row**. Không dựa vào row position, physical order, thứ tự INSERT hoặc sequence vừa tăng để suy ra thời điểm commit.

Nếu client chọn `totalMinor ASC`, server vẫn cần thêm `id` khi nhiều đơn có cùng giá. Nếu cùng một đơn có thể thay `totalMinor` sau khi xử lý, sort sẽ di chuyển; tie-breaker chỉ làm thứ tự **trong từng snapshot** rõ ràng, không ngăn sự dịch chuyển do update.

## 4. Offset pagination: cách vận hành và trade-off

Offset pagination sử dụng hai biến:

~~~sql
SELECT id, created_at, total_minor
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

Với page index bắt đầu từ 0:

\[
\text{offset} = \text{page}\times\text{size}
\]

| Request | SQL window | Kết quả với dữ liệu phần 3 |
| --- | --- | --- |
| `page=0&size=2` | `LIMIT 2 OFFSET 0` | `[13,12]` |
| `page=1&size=2` | `LIMIT 2 OFFSET 2` | `[11,14]` |
| `page=2&size=2` | `LIMIT 2 OFFSET 4` | `[15]` |
| `page=3&size=2` | `LIMIT 2 OFFSET 6` | `[]` |

Ưu điểm: dễ hỗ trợ số trang, trang 1/20, và tính `totalElements` cho bảng quản trị. Nhược điểm:

- Một `OFFSET` lớn thường buộc database phải đi qua nhiều hàng ở đầu, dù chỉ trả `LIMIT 20`.
- Nếu query count phức tạp, chi phí lấy tổng số có thể đáng kể.
- Khi có insert hoặc delete giữa các lần đọc, vị trí các hàng thay đổi.
- Không có tie-breaker thì phân trang còn sai **ngay cả khi dữ liệu không đổi**.

API cần giới hạn `size`, `page` và phép tính offset để không overflow hoặc tạo truy vấn quá lớn. Đừng cho client gửi `size=10000000` chỉ vì có `Pageable`.

## 5. Hai nguyên nhân khác nhau khiến bản ghi lặp hoặc bị bỏ sót

### 5.1. Cùng tập dữ liệu, thiếu thứ tự xác định

Ba đơn có cùng timestamp nằm qua ranh giới trang. Database không cam kết thứ tự nhóm tie nên có thể trả hai cửa sổ không nhất quán qua các statement.

**Giải pháp:** thêm khóa unique trong `ORDER BY` và tạo fixture cố ý có nhiều timestamp bằng nhau. Không sửa bằng cách thêm `Thread.sleep` hay tăng isolation level mà vẫn giữ query thiếu tie-breaker.

### 5.2. Dữ liệu dịch chuyển sau khi trang đầu được đọc

Kể cả có total ordering, offset có thể bị dịch chuyển:

~~~text
Trước khi đọc trang 0:
  [100, 90, 80, 70]
Trang 0, size=2:
  [100, 90]

Một transaction khác chèn và commit bản ghi 110.
Danh sách mới:
  [110, 100, 90, 80, 70]

Trang 1, OFFSET 2 LIMIT 2:
  [90, 80]  <-- 90 đã xuất hiện ở trang 0
~~~

Nếu một hàng trước offset bị xóa, trang sau có thể **bỏ sót** một hàng. Đây là hậu quả bình thường của hai câu SELECT ở hai thời điểm khác nhau; thêm tie-breaker chỉ giải quyết nguyên nhân 5.1.

**Quy tắc chọn:**

- Bảng quản trị dữ liệu ít thay đổi: offset + thứ tự toàn phần thường đủ.
- Infinite scroll/newest-first feed: keyset giảm dịch chuyển do bản ghi mới chèn ở đầu.
- Export kiểm toán cần duyệt tất cả đúng một lần: phải xác định snapshot/checkpoint hoặc tập ID cố định; offset lẫn keyset đơn thuần đều chưa đủ.

## 6. Keyset pagination: đi tiếp sau khóa cuối cùng

Keyset/cursor pagination không hỏi “bỏ qua 40.000 row”, mà hỏi “row nào đứng **sau anchor** cuối cùng đã trả?”.

Trang đầu:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 2;
~~~

Ví dụ trang đầu là `[13,12]`, cả hai có `created_at=2026-06-01T10:05:00Z`. Cursor cần chứa **cả thời điểm và ID 12**.

Trang sau trong PostgreSQL, với cả hai khóa `DESC` và `NOT NULL`:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :size;
~~~

Điều kiện tương đương ở dạng mở rộng:

~~~sql
WHERE status = 'PAID'
  AND (
    created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND id < :last_id
    )
  )
~~~

Nếu chỉ giữ `last_created_at` và thiếu `last_id`, một cursor nằm giữa ba row có timestamp bằng nhau sẽ bỏ qua các hàng chưa hiển thị cùng timestamp.

### Lấy size + 1 để biết có trang kế tiếp

~~~text
Client xin size=2.
Query giới hạn 3 row.
Nếu nhận 3 row: hasNext=true, chỉ trả 2 row đầu.
Nếu nhận 0..2 row: hasNext=false.
Cursor được tạo từ row cuối ĐÃ TRẢ, không phải row thứ ba.
~~~

Cách này tránh count toàn tập khi chỉ cần `hasNext`. Nếu muốn `totalElements` hoặc jump-to-page, vẫn cần một chính sách/chi phí bổ sung.

### Khi nào keyset tốt hơn?

Với cùng index có thể hỗ trợ seek, keyset thường hiệu quả hơn offset rất sâu và không bị “đẩy lùi” khi một row mới được thêm **ở trước** cursor. Nhưng nếu row đang tồn tại đổi khóa sort, hoặc row mới được thêm **ở sau** cursor, kết quả vẫn có thể khác. Keyset không có nghĩa là snapshot tự động.

## 7. Sort nhiều chiều, NULL và collation

Predicate keyset phải khớp **chính xác** chiều của các khóa.

Với `price ASC, id DESC`:

~~~sql
SELECT id, price
FROM products
WHERE category = :category
  AND (
    price > :last_price
    OR (price = :last_price AND id < :last_id)
  )
ORDER BY price ASC, id DESC
LIMIT :size;
~~~

Không thể dùng mù quáng `(price,id) > (:price,:id)` nếu hai cột có chiều khác nhau. Với `DESC,DESC`, ví dụ phần 6 dùng `<`; với `ASC,ASC` thường là `>`; chiều hỗn hợp cần điều kiện lexicographic phù hợp.

### NULL có thứ tự riêng

Trong PostgreSQL, sort với null chịu quy tắc `NULLS FIRST/LAST`; nếu contract yêu cầu null luôn cuối, hãy viết rõ:

~~~sql
ORDER BY shipped_at DESC NULLS LAST, id DESC;
~~~

Phép so sánh `shipped_at < :cursor_time` không bao phủ null như một giá trị thông thường. Keyset theo trường nullable đòi thêm nhánh xử lý vị trí null hoặc dùng khóa chuẩn hóa đã kiểm chứng. Ví dụ chính dùng `created_at NOT NULL` để tập trung vào logic seek.

### Collation và thời gian

- Text sort phụ thuộc collation; cùng chuỗi Unicode có thể khác vị trí giữa môi trường hoặc version database.
- Với dữ liệu đa ngôn ngữ, quyết định collation và cách chuẩn hóa chuỗi theo hợp đồng sản phẩm.
- Dùng `TIMESTAMPTZ` và Java `Instant` cho mốc thời gian tuyệt đối. Đừng dùng string giờ địa phương làm cursor.
- Java `Instant` có thể biểu diễn nanos, PostgreSQL timestamp có độ chính xác hữu hạn. Cursor nên lấy timestamp **sau khi đã persist/read-back**, không dùng giá trị trước khi database làm tròn.
- Không dùng thứ tự ID như bằng chứng chắc chắn về thứ tự transaction commit.

## 8. Hợp đồng HTTP cho offset và cursor

Một API offset minh họa:

~~~http
GET /orders?status=PAID&page=0&size=2&sort=createdAt,desc HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "items": [
    {"id": 13, "createdAt": "2026-06-01T10:05:00Z"},
    {"id": 12, "createdAt": "2026-06-01T10:05:00Z"}
  ],
  "page": 0,
  "size": 2,
  "totalElements": 5,
  "hasNext": true,
  "effectiveSort": ["createdAt:desc", "id:desc"]
}
~~~

`effectiveSort` giúp client hiểu server đã append `id DESC` dù request chỉ yêu cầu `createdAt DESC`. Đây là **response contract giả định**, không phải JSON Spring Data tự sinh đúng định dạng này trong mọi ứng dụng.

API keyset:

~~~http
GET /orders?status=PAID&size=2 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "items": [
    {"id": 13, "createdAt": "2026-06-01T10:05:00Z"},
    {"id": 12, "createdAt": "2026-06-01T10:05:00Z"}
  ],
  "hasNext": true,
  "nextCursor": "opaque-signed-token"
}
~~~

Định dạng logic của cursor có thể gồm:

~~~json
{
  "v": 1,
  "filter": {"status": "PAID"},
  "sort": "createdAt:desc,id:desc",
  "lastCreatedAt": "2026-06-01T10:05:00Z",
  "lastId": 12
}
~~~

Token public nên là opaque và được kiểm tra toàn vẹn, ví dụ bằng HMAC theo thiết kế hệ thống. **Base64 chỉ mã hóa chứ không chống sửa đổi**. Server phải kiểm tra filter, sort, tenant/quyền hiện hành, thời hạn sử dụng nếu có và kiểu dữ liệu cursor. Không đưa secret/PII vào URL token vì token có thể xuất hiện trong log, history hoặc telemetry.

Nếu cursor PAID được gửi cùng filter DRAFT, nên từ chối hoặc buộc khởi tạo phiên duyệt mới; không áp dụng anchor cũ ngầm sang tập khác. Cursor không tự cấp quyền truy cập một order.

## 9. Spring Data JPA: Page, Slice và Sort

Spring Data biểu diễn yêu cầu phân trang bằng `Pageable`, thường tạo qua `PageRequest`:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort stable = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

Pageable pageable = PageRequest.of(0, 20, stable);
Page<OrderEntity> page =
    repository.findByStatus("PAID", pageable);
~~~

| Return type | Metadata | Khi sử dụng |
| --- | --- | --- |
| `List<T>` | Chỉ dữ liệu, không có total | Custom seek/window hoặc truy vấn giới hạn |
| `Slice<T>` | Dữ liệu, thông tin trang và hasNext | Scroll không cần tổng số |
| `Page<T>` | Dữ liệu, totalElements/totalPages | UI có jump-to-page/hiển thị total |
| Custom cursor window | Dữ liệu, nextCursor, hasNext | Seek qua khóa sort ổn định |

**Đổi `Page` thành `Slice` không tự biến OFFSET thành keyset.** Nếu vẫn dùng `PageRequest.of(n,size)` theo offset, query vẫn có thể đi qua `OFFSET`. Muốn keyset phải có seek predicate hoặc API keyset scrolling được hỗ trợ/kiểm chứng theo phiên bản Spring Data thực tế.

### Giới hạn sort do người dùng đưa vào

Một endpoint cho phép sort theo `createdAt`, `totalMinor` hoặc `reference` nên kiểm tra whitelist và append tie-breaker:

~~~java
static Sort stableSort(String field, String direction) {
    String property = switch (field) {
        case "createdAt" -> "createdAt";
        case "totalMinor" -> "totalMinor";
        case "reference" -> "reference";
        default -> throw new IllegalArgumentException(
            "Unsupported sort field"
        );
    };

    Sort.Direction dir = switch (direction.toLowerCase(
            java.util.Locale.ROOT)) {
        case "asc" -> Sort.Direction.ASC;
        case "desc" -> Sort.Direction.DESC;
        default -> throw new IllegalArgumentException(
            "Unsupported direction"
        );
    };

    return Sort.by(
        new Sort.Order(dir, property),
        Sort.Order.desc("id")
    );
}
~~~

Đây là ví dụ với **một** sort field do client chọn. Nếu có nhiều sort fields, cần giới hạn độ dài, tránh trùng lặp và xác định quy tắc nếu client đã chọn `id`. Không nối trực tiếp tên cột không tin cậy vào SQL; không cho sort theo thuộc tính nội bộ hoặc quan hệ join đắt đỏ mà không có policy.

## 10. PostgreSQL schema, index và chi phí truy vấn

Schema minh họa:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    reference VARCHAR(80) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0)
);
~~~

Index gợi ý cho `WHERE status=? ORDER BY created_at DESC,id DESC`:

~~~sql
CREATE INDEX idx_orders_status_created_id
ON orders (status, created_at DESC, id DESC);
~~~

Khi filter theo `status` và sort theo hai cột còn lại, index composite này có thể giúp PostgreSQL lấy hàng có thứ tự phù hợp. Tuy nhiên:

- Không có bảo đảm planner luôn dùng index; với bảng nhỏ, sequential scan có thể rẻ hơn.
- Một index mới tốn storage và chi phí insert/update.
- Với offset sâu, dù có index, database vẫn có thể phải bước qua nhiều index entries.
- Keyset hiệu quả khi seek predicate và index phù hợp; cần kiểm tra execution plan và dữ liệu thực.

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

`EXPLAIN ANALYZE` thực thi truy vấn, nên dùng môi trường và workload phù hợp. So sánh cùng bộ fixture lớn giữa offset sâu và seek; đo buffer, latency và query plan thay vì khẳng định “keyset luôn nhanh hơn” trong mọi trường hợp.

**Lưu ý:** index, tie-breaker và SQL ở phần này định nghĩa hiệu năng/thứ tự cho **read API**. Một outbox publisher quét `WHERE published=false` với offset có rủi ro khác: tập filter thu nhỏ sau mỗi batch, cần cơ chế claim/seek/lease và idempotency riêng.

## 11. Entity và repository Spring Data JPA

Mục tiêu ví dụ là kiểm tra query trên **PostgreSQL thật** thay vì mock repository. Các khai báo sau thuộc những file Java riêng trong ứng dụng có Spring Data JPA; khi áp dụng phải đặt package/import và migration đúng với project thực.

### 11.1. Entity có khóa sắp xếp bất biến

~~~java
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String reference;

    @Column(nullable = false, length = 20)
    private String status;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Column(name = "total_minor", nullable = false)
    private long totalMinor;

    protected OrderEntity() {}

    public OrderEntity(
            String reference, String status,
            Instant createdAt, long totalMinor) {
        this.reference = reference;
        this.status = status;
        this.createdAt = createdAt;
        this.totalMinor = totalMinor;
    }

    public Long getId() { return id; }
    public String getReference() { return reference; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public long getTotalMinor() { return totalMinor; }
}
~~~

`createdAt` được đặt bởi nghiệp vụ/fixture, không nhất thiết phải là thời điểm transaction commit. `updatable=false` ngăn Hibernate ghi cập nhật qua property này trong các update thông thường, nhưng không có nghĩa database cấm mọi lệnh SQL khác cập nhật nó. Khi cần khóa sort thực sự bất biến, bảo vệ invariant ở cả service, schema và quy trình vận hành.

### 11.2. Repository cho offset và keyset

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends JpaRepository<OrderEntity, Long> {

    Page<OrderEntity> findByStatus(
        String status,
        Pageable pageable
    );

    @Query("""
        SELECT o FROM OrderEntity o
        WHERE o.status = :status
        ORDER BY o.createdAt DESC, o.id DESC
        """)
    List<OrderEntity> firstWindow(
        @Param("status") String status,
        Pageable limit
    );

    @Query("""
        SELECT o FROM OrderEntity o
        WHERE o.status = :status
          AND (
              o.createdAt < :createdAt
              OR (
                  o.createdAt = :createdAt
                  AND o.id < :id
              )
          )
        ORDER BY o.createdAt DESC, o.id DESC
        """)
    List<OrderEntity> afterCursor(
        @Param("status") String status,
        @Param("createdAt") Instant createdAt,
        @Param("id") Long id,
        Pageable limit
    );
}
~~~

Hai method keyset có `ORDER BY` cố định; `Pageable` trong chúng được dùng với `PageRequest.of(0, size+1)` để giới hạn số hàng. **Không** gửi `PageRequest.of(5, size+1)` vào keyset query: nó sẽ thêm offset và làm sai ý nghĩa của cursor.

Ở ví dụ, hai khóa sort đều descending và non-null. Nếu API cho client đổi sort thành `totalMinor ASC, id DESC`, phải có query seek tương ứng. Không dùng lại predicate `createdAt < cursorCreatedAt` cho một sort khác.

## 12. JUnit + PostgreSQL Testcontainers: xác minh thứ tự qua tie

Đoạn test sử dụng JUnit Jupiter, Spring Data JPA, AssertJ, PostgreSQL driver và Testcontainers. Nó cần Docker runtime sẵn sàng.

Trong ví dụ độc lập này, Hibernate tạo schema test bằng `ddl-auto=create-drop`. Khi đưa vào dự án production, nên chạy Flyway/Liquibase migrations thật nếu mục tiêu là chứng minh schema deploy tương thích. `@DataJpaTest` thông thường tạo transaction cho mỗi method và rollback sau test, phù hợp kiểm tra repository.

### 12.1. Mã kiểm thử đầy đủ ở lớp repository

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@DataJpaTest(properties = "spring.jpa.hibernate.ddl-auto=create-drop")
class OrderPaginationRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository orders;

    private static final Instant LATEST =
        Instant.parse("2026-06-01T10:05:00Z");
    private static final Instant MIDDLE =
        Instant.parse("2026-06-01T10:03:00Z");
    private static final Instant EARLIEST =
        Instant.parse("2026-06-01T10:01:00Z");

    @BeforeEach
    void seed() {
        orders.saveAll(List.of(
            new OrderEntity("paid-a", "PAID", LATEST, 10000),
            new OrderEntity("paid-b", "PAID", LATEST, 12000),
            new OrderEntity("paid-c", "PAID", LATEST, 13000),
            new OrderEntity("paid-d", "PAID", MIDDLE, 14000),
            new OrderEntity("paid-e", "PAID", EARLIEST, 15000),
            new OrderEntity("draft-a", "DRAFT", LATEST, 999)
        ));
        orders.flush();
    }

    private static Sort stableSort() {
        return Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id")
        );
    }

    @Test
    void offsetPagesRespectTotalOrderAcrossEqualTimestamps() {
        Page<OrderEntity> page0 = orders.findByStatus(
            "PAID", PageRequest.of(0, 2, stableSort())
        );
        Page<OrderEntity> page1 = orders.findByStatus(
            "PAID", PageRequest.of(1, 2, stableSort())
        );
        Page<OrderEntity> page2 = orders.findByStatus(
            "PAID", PageRequest.of(2, 2, stableSort())
        );

        List<Long> actualIds = Stream.of(page0, page1, page2)
            .flatMap(page -> page.getContent().stream())
            .map(OrderEntity::getId)
            .toList();

        List<Long> expectedIds = orders.findAll().stream()
            .filter(o -> o.getStatus().equals("PAID"))
            .sorted(
                Comparator.<OrderEntity, Instant>comparing(
                    OrderEntity::getCreatedAt
                )
                .reversed()
                .thenComparing(
                    OrderEntity::getId,
                    Comparator.reverseOrder()
                )
            )
            .map(OrderEntity::getId)
            .toList();

        assertThat(page0.getNumberOfElements()).isEqualTo(2);
        assertThat(page1.getNumberOfElements()).isEqualTo(2);
        assertThat(page2.getNumberOfElements()).isEqualTo(1);
        assertThat(page0.getTotalElements()).isEqualTo(5L);
        assertThat(actualIds).containsExactlyElementsOf(expectedIds);
        assertThat(actualIds).doesNotHaveDuplicates();
    }

    @Test
    void keysetContinuesAfterLastReturnedRow() {
        int size = 2;

        List<OrderEntity> firstFetched = orders.firstWindow(
            "PAID", PageRequest.of(0, size + 1)
        );
        assertThat(firstFetched).hasSize(3);

        List<OrderEntity> firstPage = firstFetched.subList(0, size);
        OrderEntity lastReturned = firstPage.get(size - 1);

        List<OrderEntity> secondFetched = orders.afterCursor(
            "PAID",
            lastReturned.getCreatedAt(),
            lastReturned.getId(),
            PageRequest.of(0, size + 1)
        );

        List<OrderEntity> secondPage = secondFetched.subList(
            0, Math.min(size, secondFetched.size())
        );

        List<Long> firstFour = Stream.concat(
            firstPage.stream(),
            secondPage.stream()
        )
        .map(OrderEntity::getId)
        .toList();

        List<Long> expectedFour = orders.findByStatus(
            "PAID",
            PageRequest.of(0, 4, stableSort())
        ).getContent().stream()
        .map(OrderEntity::getId)
        .toList();

        assertThat(firstFour)
            .containsExactlyElementsOf(expectedFour)
            .doesNotHaveDuplicates();
        assertThat(secondFetched.size() > size).isTrue();
    }

    @Test
    void filterMustApplyBeforeSortingAndPaging() {
        Page<OrderEntity> page = orders.findByStatus(
            "DRAFT",
            PageRequest.of(0, 2, stableSort())
        );

        assertThat(page.getTotalElements()).isEqualTo(1L);
        assertThat(page.getContent())
            .extracting(OrderEntity::getReference)
            .containsExactly("draft-a");
    }

    @Test
    void pageAfterLastOneIsEmpty() {
        var page = orders.findByStatus(
            "PAID",
            PageRequest.of(3, 2, stableSort())
        );

        assertThat(page.getContent()).isEmpty();
        assertThat(page.hasNext()).isFalse();
    }
}
~~~

### 12.2. Vì sao fixture chủ đích phải có tie?

- Có **ba** hàng PAID cùng thời điểm mới nhất, nhiều hơn `size=2`; nhóm tie đi qua ranh giới trang.
- Có hai mốc cũ hơn để phân biệt thứ tự timestamp chính với ID phụ.
- Có một row DRAFT cùng timestamp, kiểm tra filter trước paging.
- ID được database cấp tự động; test không giả định chúng bắt đầu từ 1 hoặc sequence rollback.
- Expected IDs được dựng từ các record đã persist và comparator Java tường minh, không dựa vào kết quả trang đang assert.
- Test cho thấy thứ tự theo `createdAt DESC, id DESC` ổn định trong một transaction/tập dữ liệu không đổi.

Trong test production có thể làm oracle độc lập hơn bằng cách gắn reference cho fixture và so exact reference order sau khi lấy IDs. Đừng xây expected bằng cách sort **chính list output** rồi assert nó bằng output chưa sort: dễ tạo assertion vòng tròn.

### 12.3. Giới hạn của đoạn mã

Mẫu JUnit trên xác minh **repository query trên PostgreSQL thật**, chưa đi qua HTTP server, chưa tạo giao dịch commit giữa hai request và chưa chạy race insert/delete. Nó không kiểm tra Kafka, HTTP adapter hay tính nhất quán của cursor token. Những mục tiêu ấy cần bài test ở ranh giới phù hợp.

Dù có `@DirtiesContext(AFTER_CLASS)` để tránh reuse Spring context trỏ tới container class-scoped đã dừng, đây là lựa chọn lifecycle có chi phí. Với container chung theo JVM, cấu hình có thể khác. Testcontainers cung cấp endpoint động; không hard-code `localhost:5432`.

## 13. Không viết test trông chờ database ngẫu nhiên

Một cách test sai:

~~~java
List<Long> first = queryWithoutOrderBy();
List<Long> second = queryWithoutOrderBy();

assertThat(first).isNotEqualTo(second); // Không có cơ sở.
~~~

Database **được phép** trả cùng một thứ tự tình cờ nhiều lần. Test này thất bại hoặc xanh theo may rủi, không bảo vệ điều gì chắc chắn.

Cách kiểm thử tốt hơn:

1. Thiết kế repository bắt buộc sort ổn định và/hoặc khai báo `ORDER BY` trong query.
2. Tạo nhiều hàng có cùng khóa sort chính.
3. Assert exact ordered IDs qua **nhiều trang**, không chỉ `size`.
4. Kiểm tra query/SQL được tạo khi cần xác nhận tie-breaker nằm trong truy vấn PostgreSQL.
5. Kiểm thử input sort/size invalid được xử lý ở API boundary.
6. Nếu API dùng keyset, kiểm tra trường hợp cursor neo **giữa nhóm timestamp bằng nhau**.

Cũng không viết test so thứ tự ID theo thứ tự fixture được thêm vào source code rồi hy vọng Hibernate flush và ID sequence luôn có cùng quy tắc. Lấy ID sau persist và dựa trên khóa sort thực sự.

### Bảng ca biên

| Tình huống | Fixture/đầu vào | Điều cần assert |
| --- | --- | --- |
| Không có hàng matching | `status='CANCELLED'` | Items rỗng, hasNext false |
| Ít hơn size | Một hàng, size 20 | Một hàng, không có next |
| Đúng size | Hai hàng, size 2 | Kiểm tra hasNext theo sự tồn tại của hàng thứ ba |
| Size + 1 | Ba hàng, size 2 | hasNext true, cursor hàng thứ hai |
| Nhiều tie | Ba hàng cùng timestamp | Phân biệt bằng ID trên các trang |
| Sort nullable | Vài hàng có `shipped_at=NULL` | Vị trí null rõ, seek predicate không bỏ sót |
| Query filter | PAID và DRAFT cùng timestamp | Không có hàng sai status |
| Sort không hợp lệ | `sort=internalField` | HTTP 400, không truy vấn tùy ý |
| Page/size không hợp lệ | `page=-1`, `size=1000000` | HTTP 400 hoặc policy giới hạn minh bạch |
| Cursor bị chỉnh | Tampered/expired token | HTTP 400, không rò stack trace |
| Cursor khác filter | PAID cursor gửi với DRAFT | Từ chối hoặc yêu cầu bắt đầu lại |
| Cursor ở hàng cuối | Không có hàng sau anchor | hasNext false và nextCursor null |

## 14. Kiểm thử từ HTTP xuống database: khác @DataJpaTest thế nào?

Ở lớp repository test, Spring TestContext có thể chạy mọi lệnh trong transaction của phương thức JUnit rồi tự rollback. Với `@SpringBootTest(webEnvironment=RANDOM_PORT)`, lời gọi HTTP được xử lý qua server thread và transaction **khác**; rollback JUnit method không dọn được những ghi đã commit trong server.

Vì vậy, bài test HTTP cần:

1. Seed fixture đã commit, có request key/reference riêng.
2. Gửi GET trang 0, trang 1 bằng `TestRestTemplate` hoặc `WebTestClient` phù hợp.
3. Assert status và JSON body chứa **đúng thứ tự ID/reference**.
4. Nếu GET có tác dụng phụ được thiết kế (ví dụ audit), assert phạm vi có chủ đích; đọc danh sách thông thường không nên tự publish event.
5. Cleanup fixture theo owner hoặc dùng database/schema mới.
6. Đảm bảo Spring context cache và PostgreSQL container lifecycle tương thích.

Khung kiến trúc minh họa:

~~~java
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderPaginationApiIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void returnsPaidOrdersInDeterministicOrder() {
        // Arrange: insert 5 PAID orders with equal timestamps
        // and one DRAFT row; fixture is committed.
        //
        // Act:
        // GET /orders?status=PAID&page=0&size=2
        // GET /orders?status=PAID&page=1&size=2
        //
        // Assert: HTTP 200; exact ID order, no duplicate,
        // DRAFT omitted, response sort reflects id tiebreaker.
        //
        // Cleanup: remove by ownership ID or drop isolated DB.
    }
}
~~~

Đây là **khung**, chưa phải test chạy độc lập: cần import, API controller, DTO, migration, fixture SQL và assertion thực. Trong project WebFlux, chọn client tương thích và mô hình repository/R2DBC phù hợp; đừng áp JPA blocking lên event-loop WebFlux chỉ vì mô-đun có ví dụ JPA.

Với một HTTP API thật, test không nên chỉ assert mảng có `size=2`; phải assert thứ tự các reference/ID cụ thể qua nhiều trang, lỗi input và metadata `hasNext` theo contract.

## 15. Count query, Page và nhất quán của totalElements

`Page<T>` có thể cần count query phụ để tính `totalElements`/`totalPages`. Với query đơn giản:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE status = 'PAID';
~~~

Một số tình huống count tốn kém hoặc không đúng:

- Query join bảng con: một order có ba items tạo ba SQL rows, khiến `COUNT(*)` trên join đếm ba lần.
- Filter phức tạp hoặc data volume rất lớn: count có thể đắt.
- Spring Data/JPA có thể tối ưu một số count theo dữ liệu trang; không nên giả định luôn chạy **đúng một** SQL count.
- Với PostgreSQL isolation `READ COMMITTED`, page content query và count query là các statement khác nhau; một transaction khác có thể thay dữ liệu giữa chúng, khiến metadata chỉ phản ánh thời điểm tương đối.

### Khi nào chọn Page, khi nào chọn Slice?

| Mục tiêu | Ưu tiên | Đổi lại |
| --- | --- | --- |
| UI cần hiển thị “1/120 trang” | `Page` với count đúng | Chi phí count và total có thể đổi |
| Infinite scroll chỉ cần “xem tiếp” | `Slice` hoặc keyset window | Không biết tổng chính xác |
| Bảng admin nhỏ, filter đơn giản | Offset `Page` | Dịch chuyển nếu data đang thay đổi |
| Xuất dữ liệu hàng triệu row | Keyset + snapshot/checkpoint | Không có jump-to-page đơn giản |
| Outbox background polling | Claim/lease, keyset hoặc work-queue pattern | Không dùng Page offset đang thay đổi làm job cursor |

**Một transaction `@Transactional(readOnly=true)` không tự cố định snapshot qua nhiều HTTP request.** Ở mức isolation tùy database, snapshot có thể khác nhau ngay giữa các statements trong cùng transaction. Nếu yêu cầu báo cáo nhất quán, phải thiết kế snapshot/query transaction hoặc materialization phù hợp với SLA.

## 16. ORM fetch join collection: một cạm bẫy đặc biệt

Một `OrderEntity` có danh sách `OrderItemEntity`. Người viết test muốn tránh N+1 nên thêm:

~~~java
@Query("""
    SELECT o FROM OrderEntity o
    LEFT JOIN FETCH o.items
    WHERE o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """)
Page<OrderEntity> findWithItems(
    @Param("status") String status,
    Pageable pageable
);
~~~

Nếu `items` là collection, SQL join có thể nhân một order thành nhiều dòng; JPA/Hibernate có thể phải phân trang trong bộ nhớ, log warning hoặc gây hiệu năng tệ. Dùng `Page` trên collection fetch join **không mặc nhiên** cho 20 distinct orders bằng một query gọn nhẹ.

### Giải pháp thực tế: page parent IDs trước

~~~sql
-- Bước 1: chọn 20 order IDs chính xác.
SELECT id
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Bước 2: nạp children cho đúng IDs ấy.
SELECT o.id, o.created_at, i.id AS item_id, i.sku
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.id IN (:selected_ids);
~~~

`:selected_ids` biểu diễn parameter binding collection, không nối trực tiếp chuỗi input không tin cậy vào SQL. Query bước 2 không tự bảo đảm **thứ tự parent giống bước 1**, vì `IN (...)` không giữ thứ tự danh sách. Hãy khôi phục thứ tự theo danh sách ID đã chọn trước khi map DTO.

JUnit cần kiểm tra:

- Trang trả đúng số **distinct parent orders**.
- Mỗi parent có số items đúng, không nhân row thành duplicate trong JSON.
- Thứ tự parent vẫn theo `createdAt DESC,id DESC`.
- Không phát sinh N+1 nghiêm trọng: quan sát SQL statements hoặc performance khi mục tiêu là hiệu năng.
- Khi hai query nhìn hai snapshot khác nhau, hiểu ảnh hưởng của các update concurrent nếu consistency quan trọng.

## 17. Concurrent writes và nhu cầu snapshot

### 17.1. Test offset dịch chuyển một cách xác định

Thay vì dùng race ngẫu nhiên, chủ động sắp kịch bản:

1. Seed và commit bốn row có sort key `[100,90,80,70]`.
2. HTTP client lấy trang 0 offset `0`, nhận `[100,90]`.
3. Một transaction khác insert/commit `110`.
4. HTTP client lấy trang 1 offset `2`, có thể nhận `[90,80]`.
5. Ghi nhận đây là giới hạn của offset khi dữ liệu đổi, không coi lỗi database.

### 17.2. Test keyset sau insert ở đầu

1. Cùng tập ban đầu, lấy `[100,90]`.
2. Cursor có last key `90`.
3. Commit `110` ở phía trước.
4. Query tiếp bằng điều kiện keyset `sortKey < 90`.
5. Kỳ vọng `[80,70]`, không lặp `90`.

Đây là lợi ích cụ thể của keyset. Tuy nhiên, nếu `80` bị update thành `120`, nó có thể bị bỏ qua trong lần đọc sau vì đã nhảy qua cursor. Với insert có sort key nằm **sau** cursor, item mới vẫn có thể xuất hiện. Do đó đừng gọi keyset là “snapshot chính xác” nếu chưa có cơ chế cố định tập.

### 17.3. Giữ snapshot như thế nào?

| Nhu cầu | Cách thiết kế |
| --- | --- |
| UI live list, chấp nhận thay đổi | Sort toàn phần + offset/keyset |
| Scroll ít bị ảnh hưởng bởi insert mới ở đầu | Keyset với khóa gần như bất biến |
| Export bảo đảm tập tại một thời điểm | Materialized ID set, snapshot/export job, watermark/version đáng tin |
| Transaction PostgreSQL đọc nhiều query trong một phiên ngắn | Isolation thích hợp (ví dụ REPEATABLE READ khi cần) |
| Quét event đúng một lần về mặt nghiệp vụ | Checkpoint, claim, idempotency, không chỉ cursor |
| Paging qua nhiều phút/giao diện người dùng | Không giữ DB transaction mở lâu; dùng snapshot token/job |

Một watermark `createdAt <= t0` không đủ nếu hệ thống cho phép **backdated inserts** với thời gian trước `t0` hoặc update các row cũ. Snapshot nghiêm ngặt cần một tiêu chí membership ổn định thật sự. Giữ một PostgreSQL transaction mở qua nhiều phút HTTP requests có thể giữ MVCC snapshot lâu, gây chi phí tài nguyên và ảnh hưởng maintenance; nên cân nhắc materialization hoặc job export.

## 18. Cursor phải kiểm tra quyền và tính toàn vẹn

Một token keyset có thể mã hóa:

~~~json
{
  "v": 1,
  "status": "PAID",
  "sort": "createdAt:desc,id:desc",
  "lastCreatedAt": "2026-06-01T10:05:00Z",
  "lastId": 12,
  "issuedAt": "2026-06-01T10:07:00Z"
}
~~~

Trên môi trường thật, cần quyết định cách ký/MAC, giới hạn TTL, tenant, sort và filter. Base64 không có tính toàn vẹn. Nếu client đổi `status` hoặc `lastId` rồi giữ token không hợp lệ, server phải từ chối theo policy và vẫn kiểm tra authorization mỗi lần request.

Không đưa access token, database password, thông tin cá nhân hoặc toàn bộ row vào cursor. URL query thường được log bởi reverse proxy/browser. Đối với sort theo `reference` hoặc field nhạy cảm, cân nhắc tác động lộ thông tin.

Nếu API hỗ trợ nhiều kiểu sort, token phải gắn với sort gốc và được giải mã theo đúng thứ tự lexicographic. **Không** áp dụng một cursor `createdAt DESC,id DESC` vào query `totalMinor ASC,id DESC`.

## 19. Từ pagination đến outbox và Kafka: ranh giới cần nhớ

Một background publisher dùng PostgreSQL outbox thường quét hàng chờ `published=false`. Cách làm sau dễ bị lỗi:

~~~sql
SELECT *
FROM outbox_events
WHERE published = false
ORDER BY created_at DESC
LIMIT 100 OFFSET 100;
~~~

Nếu batch đầu được đánh dấu `published=true`, tập `WHERE published=false` thu nhỏ. Tăng offset sẽ bỏ qua một số hàng. **Thêm `id` vào ORDER BY không giải quyết được** vì filter biến động trong lúc consumer xử lý.

Một thiết kế phù hợp hơn có thể sử dụng:

- Claim/lease một batch công việc trong transaction, khi cần kết hợp `FOR UPDATE SKIP LOCKED` cho nhiều worker.
- Seek theo khóa ổn định nếu phù hợp với lifecycle event.
- Outbox event ID + idempotency của consumer, retry và xử lý lỗi.
- Không coi database pagination là bằng chứng exactly-once message delivery.

`SKIP LOCKED` cho phép worker bỏ qua hàng đang bị khóa nhưng không bảo đảm thứ tự FIFO tuyệt đối; nên kiểm thử semantics thực của job. Nếu bài test cần kiểm tra producer/outbox/Kafka, dùng PostgreSQL và Kafka Testcontainers theo đúng phạm vi; test pagination của order listing không tự chứng minh broker nhận đúng event.

## 20. Các sai lầm phổ biến

| Sai lầm | Tác động | Sửa |
| --- | --- | --- |
| `LIMIT/OFFSET` thiếu `ORDER BY` | Thứ tự bất định | Sort ngay tại SQL |
| `ORDER BY created_at` nhưng nhiều tie | Row lặp/bỏ sót qua boundary | Unique tie-breaker `id` |
| Sort collection Java sau khi SQL LIMIT | Trả sai cửa sổ | SQL sort trước phân trang |
| Chỉ assert số lượng trang | Không phát hiện đảo thứ tự/trùng | Assert ordered IDs ở nhiều trang |
| Test dựa vào insertion order | False green | Fixture cố ý nhiều tie |
| Tin `@Transactional` sẽ sửa sort thiếu | Không thay đổi định nghĩa ordering | Thêm ORDER BY unique |
| Đổi Page thành Slice rồi gọi là cursor | Vẫn offset | Query seek thật |
| Cursor chỉ có timestamp | Bỏ sót tie rows | Lưu đầy đủ sort keys |
| Dùng hàng `size+1` làm cursor | Bỏ qua item chưa trả | Cursor từ item cuối đã trả |
| Sort mixed direction nhưng dùng tuple `<` mù quáng | Seek sai | Predicate đúng chiều |
| Sort nullable không xét null | Missing rows | Quy định NULL order và query branches |
| Nhận sort property tùy ý | Query chậm/lộ property | Whitelist và validate |
| Collection fetch join + Page | Nhân parent/in-memory paging | Page IDs trước rồi fetch |
| Count trên join nhiều children | Tổng sai | Count distinct parent hoặc query riêng |
| Offset lớn trong infinite scroll | Hiệu năng giảm | Keyset + index |
| Dùng keyset trên updated_at biến động | Lặp/bỏ sót sau update | Khóa bất biến hoặc snapshot |
| Spring test H2 thay PostgreSQL mà không biết | Khác dialect/null/collation | Testcontainers và replace NONE |
| JUnit method rollback khi HTTP server đã commit | Dữ liệu còn sót | Cleanup theo owner hoặc DB riêng |
| Xóa toàn bảng khi test parallel | Xóa fixture của test khác | Key riêng hoặc resource isolation |
| Dùng offset cho outbox sau khi đổi trạng thái | Bỏ sót event | Claim/lease/seek/idempotency |

## 21. Bài tập thiết kế: phân trang dữ liệu thanh toán

Một hệ thống có bảng:

~~~sql
CREATE TABLE payments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payment_key VARCHAR(100) NOT NULL UNIQUE,
    customer_id VARCHAR(64) NOT NULL,
    state VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    amount_minor BIGINT NOT NULL
);
~~~

API hiện tại:

~~~text
GET /payments?customerId=C-1&state=CAPTURED&page=0&size=20
ORDER BY created_at DESC
~~~

Một background job mỗi phút chuyển hàng từ `PENDING` sang `CAPTURED`, và nhiều payment có cùng created timestamp. Sản phẩm muốn thêm infinite scroll và export báo cáo.

**Yêu cầu:**

1. Tại sao sort hiện tại chưa xác định và có thể làm kết quả trang sai?
2. Bổ sung tie-breaker và giới hạn page/size cho offset API.
3. Viết query keyset `created_at DESC,id DESC` với filter customer/state.
4. Thiết kế cursor gắn với filter, tenant và sort; bảo vệ token khỏi bị sửa.
5. Phân tích việc background job đổi `state` khiến membership của tập CAPTURED đổi ra sao.
6. Chọn Page, Slice hoặc keyset cho trang admin, infinite scroll và export.
7. Đề xuất index PostgreSQL rồi nêu cách đo hiệu quả.
8. Thiết kế fixture/test cho tie, page cuối, empty result và insert ở đầu.
9. Chọn HTTP status/error khi size quá lớn, page âm, cursor expired.
10. Đề xuất snapshot/ID set khi export không được phép lặp hay bỏ sót payment.

### Gợi ý trả lời

| Phần | Cách giải |
| --- | --- |
| Sort | `ORDER BY created_at DESC,id DESC` |
| Offset | `page>=0`, `size` trong giới hạn có công bố |
| Keyset | `(created_at,id)<(:lastCreatedAt,:lastId)` với keys non-null |
| Cursor | Last keys, filter/sort, tenant scope, version, integrity check |
| State change | Thay membership nên có thể xuất hiện/mất item giữa trang |
| UI | Admin: Page nếu cần total; scroll: keyset; export: snapshot job |
| Index | `(customer_id,state,created_at DESC,id DESC)` theo workload |
| Test | PostgreSQL Testcontainers với tie + commit giữa requests |
| Error | 400 cho input sai, không lộ parser/database details |
| Export | Membership cố định hoặc snapshot/version đã được chứng minh |

**Câu hỏi tự đánh giá:** một JUnit test xanh vì trả đủ 20 payments đã đủ xác minh phân trang đúng chưa? **Chưa.** Nó chưa bảo vệ thứ tự, tie, ranh giới trang, filter hoặc thay đổi dữ liệu giữa những request.

## 22. Checklist review trước khi chạy CI

- [ ] Filtering, ordering và pagination được thực hiện ở database query.
- [ ] Mọi query phân trang có `ORDER BY` tường minh.
- [ ] Sort thêm khóa unique khi sort chính có thể trùng.
- [ ] Hướng ASC/DESC, quy tắc NULL và collation được xác định nếu có liên quan.
- [ ] Fixture gồm nhiều hàng có cùng khóa sort ở ranh giới trang.
- [ ] Assert thứ tự ID/reference qua nhiều trang, không chỉ length.
- [ ] Có test page đầu, giữa, cuối, tập rỗng, size và filter.
- [ ] Với tập dữ liệu không đổi, không row nào lặp hoặc bị bỏ sót.
- [ ] Page/size/sort được validate và giới hạn ở HTTP boundary.
- [ ] Keyset cursor chứa đầy đủ sort keys và dùng seek predicate đúng chiều.
- [ ] Cursor được lấy từ hàng cuối **đã trả**, không phải hàng lookahead.
- [ ] Token cursor bảo vệ toàn vẹn và không thay thế authorization.
- [ ] Kết quả dưới concurrent writes có semantics được công bố.
- [ ] Nếu cần snapshot, có cơ chế membership/checkpoint thực, không chỉ watermark ngây thơ.
- [ ] Count query đếm parent đúng khi có join.
- [ ] ORM collection fetch không gây in-memory pagination hoặc N+1 không kiểm soát.
- [ ] Index được đánh giá bằng plan trên dữ liệu PostgreSQL đại diện.
- [ ] JUnit repository test dùng dialect thật khi đó là mục tiêu.
- [ ] Test HTTP có fixture đã commit và cleanup theo owner.
- [ ] Spring TestContext cache/container lifecycle tương thích.
- [ ] Suite chạy song song không cùng xóa fixture hoặc reset resource dùng chung.
- [ ] Background outbox/Kafka không dùng offset trên filter đang bị thu nhỏ như một work queue.

**Kết luận:** phân trang đáng tin cậy bắt đầu từ **thứ tự xác định trong SQL**, với khóa duy nhất phá mọi trường hợp hòa. `Pageable`/`Page` hỗ trợ biểu diễn cửa sổ nhưng không tự sửa query thiếu thứ tự hoặc tập dữ liệu thay đổi. Keyset giảm rủi ro dịch chuyển và thường hiệu quả khi duyệt sâu, song không tự mang lại snapshot hay exactly-once. Hãy kiểm tra ranh giới ấy bằng JUnit, PostgreSQL Testcontainers, fixture có tie và những kịch bản concurrency có kiểm soát để bộ integration test ổn định trong CI.
