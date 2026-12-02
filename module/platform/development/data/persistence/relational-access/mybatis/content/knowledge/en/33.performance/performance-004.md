# Giảm cột và hàng được tải thay vì tối ưu chỉ phần Java

Một endpoint chỉ hiển thị 50 đơn hàng nhưng mapper tải 10.000 đơn, mỗi đơn kèm JSON, địa chỉ và ghi chú dài. Sau đó Java mới lọc, sắp xếp và lấy 50 phần tử. Trong tình huống này, thay vòng lặp bằng stream hoặc chỉnh cách tạo DTO chỉ tác động đến phần cuối của một công việc vốn đã quá lớn.

Database đã tạo tập kết quả, driver đã tiếp nhận dữ liệu và MyBatis có thể đã ánh xạ hàng nghìn đối tượng trước khi Java loại phần lớn chúng. Hướng tối ưu có tác động lớn hơn là làm cho câu SQL chỉ trả những **cột** và **hàng** mà trường hợp sử dụng thực sự cần.

Bài học thuộc chương **Hiệu năng** của **MYBATIS**, tập trung vào projection, lọc và phân trang tại SQL, truy vấn tổng hợp, giới hạn của `RowBounds`, `fetchSize` và cursor. Các ví dụ minh họa cách giữ mapper và kết quả Java nhất quán với mục tiêu giảm dữ liệu tải từ database.

## 1. Dữ liệu thừa tạo chi phí ở nhiều tầng

```mermaid
flowchart LR
    A[Database đọc và xử lý dữ liệu] --> B[Tạo các cột của tập kết quả]
    B --> C[Truyền qua JDBC]
    C --> D[Driver đọc và chuyển đổi]
    D --> E[MyBatis ánh xạ đối tượng]
    E --> F[Java lọc và tạo response]
```

Một cột hoặc một dòng bị loại ở cuối pipeline có thể đã gây chi phí ở nhiều bước phía trước:

- Database đọc dữ liệu và thực hiện join hoặc sort.
- Server và driver truyền, nhận các giá trị.
- Driver chuyển dữ liệu sang kiểu mà JDBC cung cấp.
- `TypeHandler` đọc giá trị và MyBatis tạo đối tượng.
- JVM cấp phát bộ nhớ, giữ tham chiếu và thu gom rác.
- Tầng ứng dụng lọc hoặc sao chép dữ liệu sang DTO.

Các bước có thể chồng lấp tùy driver và cách thực thi, nên không nên coi đây là một công thức thời gian cộng đơn giản. Tuy nhiên, giảm lượng dữ liệu cần đi qua pipeline thường có lợi cho nhiều tầng cùng lúc.

### Ước lượng để thấy quy mô

Giả sử tập kết quả ban đầu có 10.000 dòng, trung bình 8 KB dữ liệu mỗi dòng. Phần giá trị dữ liệu vào khoảng:

```text
10.000 × 8 KB = 80.000 KB, xấp xỉ 80 MB
```

Nếu màn hình chỉ cần 50 dòng tóm tắt, trung bình 240 byte mỗi dòng:

```text
50 × 240 byte = 12.000 byte, xấp xỉ 12 KB
```

Đây là ước lượng minh họa, chưa tính overhead giao thức, encoding, buffering hoặc biểu diễn đối tượng Java. Nó không dự đoán chính xác latency, nhưng cho thấy vì sao tối ưu vài phép gán DTO khó bù được việc tải hàng chục MB không cần thiết.

## 2. Bắt đầu từ hợp đồng dữ liệu của trường hợp sử dụng

Trước khi sửa SQL, xác định câu trả lời mà endpoint cần cung cấp.

Ví dụ màn hình danh sách đơn hàng cần:

| Nhu cầu | Dữ liệu cần tải |
|---|---|
| Hiển thị mã đơn | `id` hoặc mã hiển thị phù hợp |
| Hiển thị thời điểm tạo | `created_at` |
| Hiển thị trạng thái | `status` |
| Hiển thị số tiền | `total_amount`, `currency` |
| Tối đa 50 dòng trên một trang | Tập hàng đã lọc và phân trang |

Màn hình này không tự động cần toàn bộ địa chỉ giao hàng, ghi chú nội bộ, dữ liệu tích hợp, lịch sử thay đổi hoặc mọi dòng hàng của đơn.

Một truy vấn chi tiết và một truy vấn danh sách có thể dùng hai DTO khác nhau. Không bắt buộc mọi mapper đều phải trả một đối tượng domain chứa tất cả thuộc tính.

Projection còn giúp hợp đồng API rõ ràng: kiểu kết quả thể hiện những trường mà truy vấn thực sự cung cấp, thay vì một entity lớn có nhiều thuộc tính null do không được chọn.

## 3. Giảm cột bằng projection tường minh

### 3.1 Tránh SELECT * khi không cần toàn bộ hàng

Truy vấn ban đầu:

```xml
<select id="findAllByTenant" resultType="example.domain.Order">
    SELECT *
    FROM sales_order
    WHERE tenant_id = #{tenantId}
</select>
```

Ngay cả khi Java chỉ gọi `getId()` và `getTotalAmount()`, tập kết quả SQL vẫn yêu cầu mọi cột. Nếu bảng có cột văn bản lớn, JSON hoặc dữ liệu nhị phân, các cột đó có thể tạo chi phí đáng kể.

Truy vấn cho danh sách nên nêu các cột cần thiết:

```xml
SELECT id,
       created_at,
       status,
       total_amount,
       currency
FROM sales_order
WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
```

Database có thể tận dụng projection để giảm dữ liệu trả về và trong một số kế hoạch còn giảm công việc đọc hoặc truy cập bảng. Mức giảm I/O thực tế phụ thuộc cách lưu trữ, index và execution plan; bỏ cột không đồng nghĩa mọi engine đều đọc ít page theo cùng một tỷ lệ.

### 3.2 resultMap không thay thế projection SQL

Nếu câu SQL vẫn là `SELECT *`, việc chỉ khai báo vài thuộc tính trong `resultMap` không khiến database ngừng trả các cột khác. Mapping và projection là hai hợp đồng khác nhau:

```text
SELECT quyết định database trả những cột nào.
resultMap quyết định MyBatis ánh xạ các cột vào Java như thế nào.
```

Một `resultMap` cho kiểu tóm tắt:

```xml
<resultMap id="orderSummaryMap"
           type="example.api.OrderSummary"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="createdAt" column="created_at"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="currency" column="currency"/>
</resultMap>
```

Ví dụ giả định `OrderSummary` có các thuộc tính tương ứng với kiểu và cơ chế khởi tạo phù hợp, chẳng hạn `Long`, kiểu thời gian thích hợp, `String`, `BigDecimal`, `String`.

`autoMapping="false"` làm mapping ở ví dụ hoàn toàn tường minh. Nó không phải công tắc giảm số cột được truyền qua JDBC; danh sách cột trong SQL mới thực hiện việc đó.

### 3.3 Đặt tên rõ khi có join

Khi chọn cột từ nhiều bảng, dùng alias để tránh các nhãn cột trùng nhau:

```sql
SELECT o.id AS order_id,
       o.created_at AS order_created_at,
       c.display_name AS customer_name
FROM sales_order o
JOIN customer c ON c.id = o.customer_id
WHERE o.tenant_id = ?;
```

Mapping tường minh theo alias giúp vừa giảm cột vừa giữ tính đúng đắn, thay vì thay `SELECT *` bằng một danh sách vẫn có hai cột cùng tên `id` và khó dự đoán kết quả ánh xạ.

## 4. Giảm hàng bằng cách lọc tại database

Mã Java sau chỉ giảm số phần tử trả về sau khi mapper đã tải dữ liệu:

```java
List<Order> allOrders = mapper.findAllByTenant(tenantId);

List<OrderSummary> summaries = allOrders.stream()
        .filter(order -> "PAID".equals(order.getStatus()))
        .sorted(Comparator.comparing(Order::getCreatedAt)
                .thenComparing(Order::getId)
                .reversed())
        .limit(50)
        .map(OrderSummary::from)
        .collect(Collectors.toList());
```

`stream()` ở đây xử lý một collection Java đã có. Nó không đẩy `filter`, `sorted` hoặc `limit` ngược vào SQL.

Mapper cho trường hợp sử dụng cụ thể:

```java
List<OrderSummary> findRecentByStatus(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("pageSize") int pageSize);
```

SQL minh họa dành cho PostgreSQL hoặc MySQL:

```xml
<select id="findRecentByStatus" resultMap="orderSummaryMap">
    SELECT id,
           created_at,
           status,
           total_amount,
           currency
    FROM sales_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND status = #{status,jdbcType=VARCHAR}
    ORDER BY created_at DESC, id DESC
    LIMIT #{pageSize,jdbcType=INTEGER}
</select>
```

Ở tầng ứng dụng, kiểm tra `status` theo hợp đồng và giới hạn `pageSize`, ví dụ từ 1 đến 100. Điều kiện tenant cần đến từ ngữ cảnh được ứng dụng xác định đúng, không bị bỏ đi chỉ vì đang tối ưu số dòng.

Cú pháp giới hạn dòng khác nhau giữa database. Cần dùng dialect của hệ quản trị thực tế, không coi `LIMIT` là cú pháp chung cho mọi JDBC driver.

## 5. Phân trang cần thứ tự ổn định

`LIMIT 50` không có `ORDER BY` không định nghĩa rõ 50 dòng nào được chọn. `ORDER BY created_at DESC` cũng chưa phân biệt được hai đơn có cùng thời điểm tạo.

Một thứ tự thường dùng:

```sql
ORDER BY created_at DESC, id DESC
```

Ví dụ giả định `created_at` và `id` không null, `id` là khóa duy nhất. Khóa phụ `id` giúp xác định thứ tự khi thời điểm tạo trùng nhau.

Cần thống nhất thứ tự giữa SQL, cursor và kiểm thử. Nếu SQL sắp theo hai cột nhưng cursor chỉ lưu một cột, các trang có thể lặp hoặc bỏ sót dữ liệu tại ranh giới thời gian trùng nhau.

### 5.1 OFFSET giảm kết quả trả về nhưng có thể vẫn tốn xử lý

Ví dụ:

```sql
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 100000;
```

Database chỉ trả 50 dòng cho ứng dụng, nhưng có thể phải tìm và đi qua một tập lớn trước đó. Do đó cần phân biệt:

- Số dòng trả qua JDBC.
- Số dòng hoặc page database phải đọc và xử lý.

Giảm dữ liệu trả về là một bước quan trọng, nhưng chưa chứng minh execution plan đã rẻ.

### 5.2 Keyset pagination cho đường đọc tuần tự

Nếu giao diện đi tiếp theo thứ tự, có thể dùng khóa của dòng cuối trang trước làm cursor:

```java
List<OrderSummary> findPage(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("cursorCreatedAt") LocalDateTime cursorCreatedAt,
        @Param("cursorId") Long cursorId,
        @Param("fetchLimit") int fetchLimit);
```

Ví dụ giả định schema và handler sử dụng `LocalDateTime` phù hợp với cột `created_at`. Nếu hệ thống có chính sách thời gian khác, chọn kiểu Java và kiểu SQL theo chính sách đó.

```xml
<select id="findPage" resultMap="orderSummaryMap">
    SELECT id,
           created_at,
           status,
           total_amount,
           currency
    FROM sales_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND status = #{status,jdbcType=VARCHAR}
    <if test="cursorCreatedAt != null and cursorId != null">
        AND (
            created_at &lt; #{cursorCreatedAt,jdbcType=TIMESTAMP}
            OR (
                created_at = #{cursorCreatedAt,jdbcType=TIMESTAMP}
                AND id &lt; #{cursorId,jdbcType=BIGINT}
            )
        )
    </if>
    ORDER BY created_at DESC, id DESC
    LIMIT #{fetchLimit,jdbcType=INTEGER}
</select>
```

Tầng ứng dụng phải kiểm tra cặp cursor: hoặc cả hai giá trị cùng có mặt, hoặc cả hai đều vắng ở trang đầu. Không để cursor thiếu một nửa vô tình biến thành truy vấn trang đầu.

Keyset phù hợp với việc đi tiếp từ một vị trí. Nó không tự cung cấp khả năng nhảy tới trang số bất kỳ và không tạo một snapshot bất biến khi dữ liệu đang bị sửa. Nếu yêu cầu nhất quán giữa nhiều trang nghiêm ngặt hơn, cần xác định thêm chính sách dữ liệu và giao dịch.

### 5.3 Chỉ cần hasNext thì có thể tải thêm một dòng

Để trả 50 dòng và biết còn trang tiếp hay không, có thể yêu cầu tối đa 51 dòng, trả 50 dòng đầu và dùng dòng dư để xác định `hasNext`.

Trong cách này, `fetchLimit = pageSize + 1` do tầng ứng dụng tính sau khi kiểm tra `pageSize`. Không cho client truyền một giá trị không giới hạn trực tiếp xuống mapper.

Nếu giao diện không cần tổng số chính xác, không nhất thiết chạy thêm `COUNT(*)` cho mọi trang. Truy vấn đếm trên tập dữ liệu lớn cũng có chi phí riêng.

## 6. Index hỗ trợ việc giảm hàng, không thay thế điều kiện đúng

Với truy vấn luôn lọc theo `tenant_id`, `status` rồi sắp theo thời điểm và ID, một index cần xem xét trong PostgreSQL là:

```sql
CREATE INDEX ix_order_tenant_status_created_id
    ON sales_order (tenant_id, status, created_at DESC, id DESC);
```

Đây là ứng viên theo hình dạng truy vấn, không phải bảo đảm planner sẽ luôn sử dụng. Hiệu quả còn phụ thuộc độ chọn lọc, phân bố dữ liệu, thống kê và số dòng cần lấy.

Nếu một truy vấn khác không lọc `status`, cùng index có thể không hỗ trợ thứ tự theo cách tương đương. Thiết kế index theo workload thực tế, không sao chép một index cho mọi biến thể bộ lọc.

Việc chỉ chọn vài cột cũng có thể mở ra khả năng dùng một kế hoạch đọc từ index thuận lợi hơn. Tuy nhiên, thêm mọi cột vào index để cố đạt một kế hoạch nhất định có thể làm index lớn và tăng chi phí ghi. Cần đo cả tác động lên dung lượng và các thao tác cập nhật.

## 7. Dùng tổng hợp tại SQL nếu chỉ cần tổng hợp

Một endpoint thống kê không cần tải toàn bộ đơn để Java đếm và cộng tiền:

```java
List<Order> orders = mapper.findAllByTenant(tenantId);
// Sau đó group, count và sum trong bộ nhớ.
```

Có thể yêu cầu database trả dữ liệu tổng hợp:

```xml
<select id="summarizeByStatusAndCurrency"
        resultType="example.api.OrderStatusTotal">
    SELECT status,
           currency,
           COUNT(*) AS orderCount,
           SUM(total_amount) AS totalAmount
    FROM sales_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND created_at &gt;= #{fromTime,jdbcType=TIMESTAMP}
    GROUP BY status, currency
</select>
```

`currency` được đưa vào nhóm để không cộng các số tiền thuộc nhiều loại tiền thành một giá trị không có ý nghĩa. Kiểu Java của tổng tiền nên phù hợp với hợp đồng số của schema, thường là `BigDecimal` cho dữ liệu thập phân chính xác.

Truy vấn này có thể vẫn phải quét hoặc xử lý nhiều hàng ở database, nhưng lượng dữ liệu truyền và ánh xạ có thể giảm từ hàng chục nghìn đơn xuống một số nhóm. Tối ưu tiếp phần xử lý database phải dựa trên execution plan.

Nếu chỉ cần biết có ít nhất một đơn phù hợp, dùng một truy vấn tồn tại theo dialect. Ví dụ PostgreSQL:

```sql
SELECT EXISTS (
    SELECT 1
    FROM sales_order
    WHERE tenant_id = ?
      AND status = 'PAID'
) AS has_order;
```

Không cần tải danh sách đơn đầy đủ chỉ để gọi `isEmpty()`. Cũng không bắt buộc đếm chính xác mọi dòng nếu câu hỏi chỉ là có hay không.

## 8. Join có thể làm số dòng tăng mạnh

Một trang có 50 đơn, mỗi đơn có 10 dòng hàng, có thể tạo 500 dòng SQL khi join. Nếu join thêm một quan hệ độc lập khác, số dòng còn có thể tăng theo các tổ hợp kết hợp.

Dù `resultMap` gom các dòng đó thành 50 đối tượng gốc, JDBC vẫn phải tiếp nhận tập dòng dùng để ánh xạ. Kích thước collection Java cấp ngoài không phản ánh đầy đủ lượng dữ liệu SQL đã trả.

### 8.1 Đừng tải collection chỉ vì entity có thuộc tính đó

Màn hình danh sách có thể chỉ cần số dòng hàng, không cần từng dòng hàng. Khi đó cân nhắc một giá trị tổng hợp phù hợp hoặc một truy vấn tóm tắt, thay vì tải cả collection rồi gọi `size()`.

Nếu thật sự cần chi tiết của các đơn trong trang, các lựa chọn có thể gồm:

- Một truy vấn lấy trang đơn, rồi một truy vấn lấy các dòng hàng cho tập ID của trang.
- Một truy vấn join nhưng giới hạn tập đơn gốc trước, sau đó mới join collection.
- Một endpoint chi tiết riêng khi người dùng mở một đơn.

Chọn theo yêu cầu và dữ liệu thực tế. Tránh biến việc bỏ join thành một truy vấn riêng cho từng đơn, vì khi đó có thể tạo vấn đề N+1.

### 8.2 LIMIT trên kết quả join có thể cắt collection

Nếu đặt giới hạn trực tiếp lên 50 dòng join, kết quả không có nghĩa là 50 đơn. Một đơn có nhiều dòng hàng có thể chiếm nhiều dòng, thậm chí collection cuối bị cắt giữa chừng.

Ví dụ ý tưởng giới hạn tập gốc trước trong PostgreSQL:

```sql
WITH order_page AS (
    SELECT id, created_at, total_amount, currency
    FROM sales_order
    WHERE tenant_id = ?
      AND status = ?
    ORDER BY created_at DESC, id DESC
    LIMIT ?
)
SELECT p.id AS order_id,
       p.created_at,
       p.total_amount,
       p.currency,
       i.id AS item_id,
       i.product_name
FROM order_page p
LEFT JOIN order_item i ON i.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, i.id;
```

Cách này giới hạn số đơn gốc, nhưng số dòng sau join vẫn phụ thuộc số item. Nếu một đơn có collection rất lớn, cần xem lại việc endpoint danh sách có thực sự cần toàn bộ collection đó hay không.

## 9. RowBounds, fetchSize và Cursor giải quyết các vấn đề khác nhau

| Cơ chế | Tác dụng chính | Không tự bảo đảm |
|---|---|---|
| Projection và điều kiện SQL | Giới hạn dữ liệu mà truy vấn yêu cầu trả | Kế hoạch luôn đọc ít page hoặc dùng index |
| `LIMIT`, `FETCH` hoặc cú pháp tương ứng | Giới hạn tập kết quả tại SQL theo dialect | Chi phí bỏ qua offset sâu luôn nhỏ |
| `RowBounds` mặc định | Điều khiển bỏ qua và lấy kết quả ở cơ chế xử lý của MyBatis | SQL tự được viết lại thành phân trang vật lý |
| `fetchSize` | Gợi ý cách driver lấy các nhóm dòng | Tổng số dòng được trả bị giới hạn |
| `Cursor<T>` | Cho phép tiêu thụ kết quả theo cách không tạo ngay một `List<T>` đầy đủ | Database chỉ xử lý vài dòng hoặc tổng dữ liệu truyền tự giảm |

### 9.1 RowBounds không mặc định là LIMIT

Nếu không có plugin hoặc cơ chế viết lại SQL tương ứng, không nên coi:

```java
new RowBounds(offset, limit)
```

là bằng chứng rằng database đã nhận một câu SQL có giới hạn vật lý. Database vẫn có thể thực hiện một truy vấn lớn; driver còn có hành vi buffering riêng.

Muốn xác nhận phân trang vật lý, xem SQL thực tế được gửi xuống JDBC và execution plan. Một plugin phân trang có thể hỗ trợ việc này, nhưng phải kiểm tra cấu hình và tác động của plugin đang dùng.

### 9.2 fetchSize không phải số hàng tối đa

Đặt `fetchSize=100` không có nghĩa chỉ lấy 100 hàng. Nó liên quan cách driver vận chuyển hoặc đệm các nhóm kết quả, với yêu cầu và mức hỗ trợ phụ thuộc driver.

Thay `fetchSize` có thể hữu ích cho một tác vụ đọc lớn, nhưng không thay thế một điều kiện `WHERE` hoặc một giới hạn kết quả đang thiếu.

### 9.3 Cursor phù hợp khi mọi dòng thực sự đều cần được xử lý

Một tác vụ xuất dữ liệu có thể cần tất cả các hàng. Khi đó cursor hoặc cơ chế xử lý tuần tự có thể giảm lượng đối tượng giữ đồng thời trong heap, nếu vòng đời session, connection và transaction được quản lý đúng.

Dù vậy, vẫn nên chọn các cột cần xuất và áp dụng phạm vi dữ liệu đúng. Streaming 10 GB dữ liệu thừa vẫn là tải 10 GB dữ liệu thừa.

Nếu mã tiêu thụ cursor rồi đưa mọi phần tử vào một danh sách lớn, lợi ích về bộ nhớ cũng có thể mất đi.

## 10. Đo trước và sau ở đúng tầng

Để đánh giá việc giảm dữ liệu, cần nhiều hơn một con số thời gian ở service.

| Chỉ số | Câu hỏi được trả lời |
|---|---|
| Số statement và số round trip | Có tạo thêm N+1 hoặc nhiều truy vấn đếm không? |
| Số hàng SQL trả về | Database đang trả bao nhiêu dữ liệu theo chiều dọc? |
| Tập cột và độ lớn giá trị | Có mang theo cột rộng không cần thiết không? |
| Execution plan và số hàng xử lý | Database có phải scan, sort hoặc bỏ qua quá nhiều không? |
| Latency của mapper và endpoint | Tác động tới đường gọi thực tế là gì? |
| Allocation, heap và GC khi tải phù hợp | Số đối tượng giảm có làm giảm áp lực JVM không? |
| Kích thước response | Endpoint có trả đúng hợp đồng mong muốn không? |

Không dùng `resultList.size()` như phép đo duy nhất của số dòng SQL, nhất là khi `resultMap` có collection và nhiều dòng được gom thành một đối tượng gốc.

### 10.1 Xem execution plan

Trong PostgreSQL, có thể dùng một truy vấn đọc đại diện với:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, status, total_amount, currency
FROM sales_order
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

`ANALYZE` thực thi truy vấn để lấy số liệu thực tế. Chọn dữ liệu và môi trường kiểm tra phù hợp, rồi xem cả các node bên dưới `Limit`, không chỉ thấy đầu ra cuối cùng có 50 dòng.

Cần chú ý scan, sort, số dòng bị lọc, số vòng lặp và lượng buffer được truy cập. `width` trong kế hoạch là một ước lượng của planner, không phải phép đo chính xác số byte đi qua mạng.

### 10.2 So sánh với điều kiện tương đương

Giữ tương đương tenant, bộ lọc, thứ tự và lượng dữ liệu khi so sánh. Phân biệt các lần chạy có cache nóng, cache lạnh và mức tải khác nhau.

Nếu một phương án trả 50 dòng còn phương án khác trả 20 dòng do sai điều kiện, latency tốt hơn không chứng minh đây là tối ưu hợp lệ.

Không chỉ so thời gian trung bình của một lần gọi. Với workload phù hợp, quan sát phân bố latency và ảnh hưởng khi có nhiều request đồng thời, vì dữ liệu thừa có thể làm tăng áp lực pool, network và heap khi tải cao.

## 11. Kiểm thử tính đúng đắn khi thu hẹp dữ liệu

Một truy vấn nhẹ hơn vẫn phải đáp ứng hợp đồng ban đầu. Những kiểm tra có ý nghĩa gồm:

1. Chỉ có dữ liệu của đúng tenant và đúng trạng thái.
2. Các cột cần hiển thị đều được ánh xạ đúng, kể cả số tiền và loại tiền.
3. Số dòng trả về không vượt giới hạn được thiết kế.
4. Các dòng có cùng `created_at` vẫn có thứ tự xác định nhờ `id`.
5. Với dữ liệu tĩnh, đi qua các trang bằng cursor không lặp và không bỏ sót các dòng thuộc phạm vi.
6. Không tải collection hoặc kích hoạt truy vấn phụ ngoài nhu cầu của danh sách.
7. Nếu có join collection, các đối tượng gốc và con không bị cắt sai do giới hạn dòng.

Fixture nên có nhiều dữ liệu hơn một trang, có thời điểm trùng nhau và có dữ liệu ngoài phạm vi bộ lọc. Một fixture chỉ gồm ba đơn trong khi page size là 50 khó phát hiện lỗi phân trang.

Để xác nhận giảm khối lượng, kiểm tra SQL thực tế, số statement và tập cột cùng với kiểm thử kết quả. Một test chỉ xác nhận response có 50 phần tử vẫn có thể vượt qua dù mapper đã tải 10.000 phần tử rồi Java mới cắt.

## 12. Quy trình cải thiện một mapper đang tải quá nhiều

### Bước 1: Mô tả dữ liệu tối thiểu

Viết rõ các cột, phạm vi tenant, điều kiện lọc, thứ tự, số dòng và thông tin tổng hợp cần cho trường hợp sử dụng.

### Bước 2: Đo hình dạng truy vấn hiện tại

Xác định `SELECT *`, cột lớn, số hàng, join nhân dòng, truy vấn phụ và công việc lọc hoặc phân trang đang làm trong Java.

### Bước 3: Tạo projection và API mapper phù hợp

Dùng DTO tóm tắt, danh sách cột tường minh và mapping rõ ràng. Giữ truy vấn chi tiết riêng khi nhu cầu dữ liệu khác nhau.

### Bước 4: Chuyển giới hạn tập kết quả xuống SQL

Áp dụng bộ lọc, thứ tự xác định và phân trang theo dialect. Dùng tổng hợp hoặc kiểm tra tồn tại khi đó là câu hỏi thật sự của API.

### Bước 5: Kiểm tra execution plan và truy vấn liên quan

Đảm bảo không đổi một truy vấn rộng thành nhiều truy vấn nhỏ theo từng dòng. Xem index và chi phí xử lý trước giới hạn, đặc biệt với offset sâu và join.

### Bước 6: Xác minh kết quả và đo lại

So sánh dữ liệu, thứ tự, số lượng, latency và tài nguyên trong điều kiện tương đương. Chỉ sau khi dữ liệu tải đã phù hợp mới tiếp tục tối ưu những điểm Java còn được số liệu cho thấy là đáng kể.

## 13. Các ngộ nhận cần tránh

| Ngộ nhận | Thực tế cần kiểm tra |
|---|---|
| Chuyển sang Java stream là truy vấn sẽ đọc ít dòng | Stream trên danh sách đã tải không thay đổi SQL |
| DTO ít trường tự làm `SELECT *` nhẹ đi | Danh sách cột SQL mới quyết định dữ liệu được yêu cầu trả |
| Trang chỉ có 50 phần tử nên database chỉ xử lý 50 dòng | Scan, sort, offset hoặc join có thể xử lý nhiều hơn |
| Có resultMap collection thì số dòng join không còn quan trọng | Các dòng vẫn phải được đọc để tạo cấu trúc kết quả |
| `fetchSize=50` nghĩa là tổng cộng lấy 50 dòng | Fetch size không phải giới hạn tổng kết quả |
| Cursor luôn nhanh hơn danh sách | Cursor chủ yếu thay cách tiêu thụ và giữ dữ liệu; workload quyết định hiệu quả |
| Thêm cache sẽ giải quyết truy vấn tải quá nhiều | Cache miss và chi phí lưu dữ liệu thừa vẫn cần được xem xét |
| Thêm index là đủ | Projection, số dòng, join và hợp đồng API vẫn phải phù hợp |

Điểm bắt đầu hữu ích nhất là hỏi: **để trả lời yêu cầu này, database thực sự cần gửi những cột nào và bao nhiêu hàng?** Khi SQL trả đúng lượng dữ liệu, driver, MyBatis và Java cùng có ít công việc hơn, còn việc tối ưu phần Java sau đó sẽ dựa trên một workload hợp lý.