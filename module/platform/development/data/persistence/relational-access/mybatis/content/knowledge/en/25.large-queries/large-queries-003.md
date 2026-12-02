# Phân trang theo khóa cho dữ liệu tăng trưởng lớn

Khi bảng có hàng triệu hàng, phân trang bằng `OFFSET` lớn có thể trở nên tốn kém vì cơ sở dữ liệu phải đi qua nhiều hàng trước khi trả phần dữ liệu mong muốn. Phân trang theo khóa, thường gọi là keyset hoặc seek pagination, dùng giá trị của hàng cuối trang trước làm ranh giới cho trang tiếp theo.

Trong MyBatis, cách này được triển khai bằng SQL có điều kiện khóa rõ ràng, tham số được bind bằng `#{...}` và một thứ tự sắp xếp ổn định. Lợi ích chỉ xuất hiện đầy đủ khi khóa, bộ lọc và chỉ mục được thiết kế tương ứng; đổi `OFFSET` thành một điều kiện bất kỳ chưa đủ.

## 1. Vì sao OFFSET sâu có thể chậm?

Ví dụ:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = #{tenantId}
  AND status = #{status}
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 500000;
```

Dù chỉ trả 50 hàng, kế hoạch thực thi có thể phải đi qua hoặc xử lý rất nhiều hàng để bỏ 500.000 vị trí đầu tiên. Chi phí cụ thể phụ thuộc chỉ mục, điều kiện lọc và cách cơ sở dữ liệu thực thi, nhưng tăng độ sâu thường làm tăng công việc.

Với keyset, truy vấn tiếp theo diễn đạt:

> Lấy 50 hàng đứng sau cặp khóa của hàng cuối tôi đã nhận.

```sql
WHERE created_at < #{lastCreatedAt}
   OR (created_at = #{lastCreatedAt} AND id < #{lastId})
```

Nếu có chỉ mục và kế hoạch phù hợp, cơ sở dữ liệu có thể tìm tới vùng khóa đó thay vì đếm bỏ tất cả vị trí trước nó.

Keyset thích hợp cho luồng “trang tiếp theo”, cuộn vô hạn hoặc đọc dữ liệu tuần tự theo lô. Nó không tự cung cấp khả năng nhảy trực tiếp tới trang số 10.000.

## 2. Điều kiện bắt buộc: thứ tự phải xác định

Chỉ sắp xếp theo thời gian có thể không đủ:

```sql
ORDER BY created_at DESC
```

Nhiều đơn hàng có thể có cùng `created_at`. Nếu cursor chỉ giữ thời gian cuối trang, điều kiện `< lastCreatedAt` sẽ bỏ qua những hàng còn lại có cùng thời gian đó.

Cần thêm khóa phân biệt, ví dụ ID duy nhất:

```sql
ORDER BY created_at DESC, id DESC
```

Dữ liệu minh họa:

| created_at | id | Vị trí |
|---|---:|---:|
| 10:00:00 | 105 | 1 |
| 10:00:00 | 104 | 2 |
| 10:00:00 | 103 | 3 |
| 09:59:00 | 99 | 4 |

Nếu trang đầu lấy hai hàng, cursor phải chứa cả thời gian `10:00:00` và ID `104`. Trang sau bắt đầu bằng ID 103, không được bỏ toàn bộ nhóm thời gian `10:00:00`.

Một khóa sắp xếp tốt cần có:

- Thứ tự tổng thể xác định, với khóa phụ duy nhất khi cần.
- Kiểu dữ liệu được truyền qua cursor mà không mất độ chính xác.
- Cách xử lý `NULL` rõ ràng.
- Độ ổn định phù hợp với hành vi phân trang mong muốn.

## 3. So sánh khóa theo đúng chiều ORDER BY

Với:

```sql
ORDER BY created_at DESC, id DESC
```

“Đứng sau” nghĩa là:

```sql
created_at < lastCreatedAt
OR (created_at = lastCreatedAt AND id < lastId)
```

Với thứ tự tăng dần ở cả hai cột, dấu đổi thành `>`.

Nếu hai cột có chiều khác nhau, phải phân tích từng cột. Ví dụ:

```sql
ORDER BY created_at DESC, id ASC
```

đòi hỏi:

```sql
created_at < lastCreatedAt
OR (created_at = lastCreatedAt AND id > lastId)
```

Không áp một phép so sánh tuple duy nhất với dấu `<` cho mọi thứ tự hỗn hợp mà chưa kiểm tra ngữ nghĩa.

Các ví dụ chính dưới đây sử dụng PostgreSQL, `LIMIT` và thứ tự giảm dần ở cả thời gian lẫn ID. Với hệ quản trị khác, cú pháp giới hạn hàng và hành vi kế hoạch cần được điều chỉnh tương ứng.

## 4. Schema và chỉ mục minh họa

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(16, 2) NOT NULL
);

CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
```

Trong truy vấn mẫu, `tenant_id` và `status` là điều kiện bằng; phần tiếp theo của chỉ mục tương ứng thứ tự seek.

Chỉ mục không được chọn chỉ từ tên cột xuất hiện trong SQL. Nếu truy vấn thực tế có thêm bộ lọc, status không cố định hoặc nhiều kiểu sắp xếp, cần đánh giá lại độ chọn lọc và kế hoạch thực thi.

Một chỉ mục phù hợp cho truy vấn có `status = ...` chưa chắc cũng tối ưu cho truy vấn bỏ hoàn toàn bộ lọc status. Không mặc định một chỉ mục ghép giải quyết tốt mọi biến thể SQL động.

## 5. Mô hình khóa và hàng kết quả trong Java

### 5.1. Khóa của trang

```java
package example.orders;

import java.time.OffsetDateTime;
import java.util.Objects;

public final class OrderAnchor {
    private final OffsetDateTime createdAt;
    private final long id;

    public OrderAnchor(OffsetDateTime createdAt, long id) {
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
        this.id = id;
    }

    public OffsetDateTime getCreatedAt() {
        return createdAt;
    }

    public long getId() {
        return id;
    }
}
```

Một đối tượng anchor tồn tại là có đủ cặp khóa. Trang đầu dùng `null` cho cả anchor, thay vì nhận riêng hai tham số có thể thiếu một nửa.

### 5.2. Hàng kết quả

```java
package example.orders;

import java.math.BigDecimal;
import java.time.OffsetDateTime;

public class OrderRow {
    private long id;
    private OffsetDateTime createdAt;
    private BigDecimal totalAmount;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public OffsetDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(OffsetDateTime createdAt) {
        this.createdAt = createdAt;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

Ví dụ dùng `OffsetDateTime` cho cột PostgreSQL có múi giờ với driver và MyBatis hỗ trợ ánh xạ tương ứng. Khi thiết kế cursor, giữ đúng giá trị thời gian nhận từ cơ sở dữ liệu, không tự làm tròn xuống giây hoặc đổi qua một chuỗi hiển thị mất độ chính xác.

## 6. Mapper và SQL động cho trang đầu/trang sau

Mapper interface:

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderRow> seekPage(@Param("tenantId") long tenantId,
                            @Param("status") String status,
                            @Param("anchor") OrderAnchor anchor,
                            @Param("fetchLimit") int fetchLimit);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.OrderMapper">
    <resultMap id="orderRowResult" type="example.orders.OrderRow">
        <id property="id" column="id"/>
        <result property="createdAt" column="created_at"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <select id="seekPage"
            resultMap="orderRowResult"
            useCache="false">
        SELECT id, created_at, total_amount
        FROM orders
        WHERE tenant_id = #{tenantId}
          AND status = #{status}

        <if test="anchor != null">
            AND (
                created_at &lt; #{anchor.createdAt}
                OR (
                    created_at = #{anchor.createdAt}
                    AND id &lt; #{anchor.id}
                )
            )
        </if>

        ORDER BY created_at DESC, id DESC
        LIMIT #{fetchLimit}
    </select>
</mapper>
```

Các chi tiết quan trọng:

- Nhóm điều kiện seek được đặt trong ngoặc để `OR` không làm mất ràng buộc tenant/status.
- Dấu `<` được viết thành `&lt;` trong nội dung XML.
- Dùng `#{...}` cho giá trị, không ghép thời gian/ID hoặc giới hạn bằng `${...}`.
- Trang đầu không có anchor nên không thêm ranh giới seek.
- `useCache=false` bỏ cache cấp hai cho truy vấn này; nó không tắt cache cục bộ.

Một lỗi nguy hiểm là viết:

```sql
WHERE tenant_id = ?
  AND status = ?
  AND created_at < ?
  OR (created_at = ? AND id < ?)
```

Nhánh `OR` cuối không còn được ràng buộc bởi tenant/status theo ý định vì độ ưu tiên toán tử. Điều kiện seek phải được nhóm đúng như XML hoàn chỉnh.

### 6.1. So sánh tuple trong PostgreSQL

Với hai cột không null và cùng chiều giảm dần như bài, có thể cân nhắc dạng:

```sql
AND (created_at, id) < (#{anchor.createdAt}, #{anchor.id})
```

Dạng này biểu đạt so sánh từ điển và có thể thuận tiện cho kế hoạch dùng chỉ mục trong PostgreSQL. Trong XML vẫn phải escape `<`.

Không giả định hai dạng luôn tạo kế hoạch giống nhau ở mọi hệ quản trị hoặc mọi bộ lọc. Hãy dùng `EXPLAIN` và dữ liệu đại diện để chọn cách phù hợp.

## 7. Lấy thêm một hàng để biết còn trang hay không

Không nhất thiết chạy `COUNT(*)` ở mỗi trang để xác định có trang tiếp theo. Có thể lấy `pageSize + 1` hàng:

```java
public record OrderPage(
        List<OrderRow> items,
        boolean hasMore,
        OrderAnchor nextAnchor) {
}
```

Record yêu cầu phiên bản Java có hỗ trợ. Nếu dự án dùng Java cũ hơn, thay bằng class DTO tương ứng.

Một service đọc minh họa:

```java
@Service
public class OrderQueryService {
    private final OrderMapper orderMapper;

    public OrderQueryService(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(readOnly = true)
    public OrderPage loadPage(
            long tenantId, String status, OrderAnchor anchor, int pageSize) {
        if (pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException("pageSize phải nằm trong 1..200");
        }

        List<OrderRow> fetched = orderMapper.seekPage(
                tenantId, status, anchor, pageSize + 1);

        boolean hasMore = fetched.size() > pageSize;
        int returnedSize = Math.min(fetched.size(), pageSize);
        List<OrderRow> items = new ArrayList<>(
                fetched.subList(0, returnedSize));

        OrderAnchor nextAnchor = null;
        if (hasMore) {
            OrderRow lastReturned = items.get(items.size() - 1);
            nextAnchor = new OrderAnchor(
                    lastReturned.getCreatedAt(),
                    lastReturned.getId());
        }

        return new OrderPage(items, hasMore, nextAnchor);
    }
}
```

Các import Java gồm `List`, `ArrayList`; annotation service/giao dịch thuộc Spring. Các lớp `OrderMapper`, `OrderRow`, `OrderAnchor` và `OrderPage` nằm ở package phù hợp với dự án.

Giới hạn 200 là lựa chọn minh họa để kiểm soát lượng dữ liệu mỗi lần đọc. Giá trị thực tế cần phù hợp kích thước hàng và tải của ứng dụng.

Anchor tiếp theo phải lấy từ hàng cuối thực sự trả cho client, không lấy từ hàng dư thứ `pageSize + 1`. Nếu lấy hàng dư làm anchor rồi không trả nó, trang tiếp theo sẽ bỏ qua hàng đó.

Danh sách được sao chép để không giữ một `subList` làm lớp nhìn lên toàn bộ danh sách nguồn. Việc này không tự làm các bean `OrderRow` bất biến; tránh sửa khóa sau khi đã dùng nó để tạo cursor.

## 8. Cursor công khai cần gắn với bộ lọc

Ở API, thường không trả riêng thời gian và ID như các tham số tự do mà đóng gói thành một cursor. Nội dung logic có thể gồm:

```json
{
  "version": 1,
  "tenantId": 42,
  "status": "PAID",
  "sort": "createdAtDescIdDesc",
  "createdAt": "2026-01-10T08:15:30.123456Z",
  "id": 120045
}
```

Đây là mô tả dữ liệu cursor, không phải quy định bắt buộc về định dạng truyền tải.

Cần kiểm tra:

- Cursor đúng phiên bản và có đủ trường cần dùng.
- Bộ lọc và thứ tự khớp với truy vấn hiện tại.
- Tenant/quyền truy cập vẫn được xác định từ ngữ cảnh đã xác thực, không chỉ tin giá trị trong cursor.
- Thời gian và ID được giải mã đúng kiểu, không mất chính xác.
- Độ dài và cấu trúc đầu vào nằm trong giới hạn hợp lý.

Base64 chỉ là mã hóa biểu diễn, không tự bảo vệ tính toàn vẹn. Nếu cursor cần chống sửa, dùng cơ chế ký hoặc bảo vệ tương ứng với thiết kế API.

Không dùng cursor từ bộ lọc `PAID` để tiếp tục một truy vấn `CANCELLED` mà không xử lý. Cặp khóa vẫn có thể hợp lệ về kiểu nhưng điểm bắt đầu không còn đúng ý nghĩa người dùng mong muốn.

## 9. ID hoặc thời gian không được mất độ chính xác

Nếu ID cơ sở dữ liệu là `BIGINT`, một số client dùng kiểu số không biểu diễn chính xác mọi số nguyên 64 bit. Cursor dạng chuỗi hoặc một hợp đồng serialization phù hợp giúp tránh làm tròn ID ở phía client.

Tương tự, nếu cơ sở dữ liệu lưu phần lẻ đến microsecond nhưng cursor chỉ giữ millisecond hoặc giây, điều kiện so sánh có thể bỏ sót hoặc lặp hàng ở ranh giới.

Hãy tạo cursor từ giá trị của hàng kết quả đã được driver đọc, giữ độ chính xác cần thiết và không dùng một timestamp hiện tại do service tự tạo để thay cho khóa của hàng cuối.

## 10. Dữ liệu thay đổi trong lúc phân trang

Keyset giảm vấn đề dịch vị trí do `OFFSET`, nhưng không mặc định tạo một snapshot bất biến qua nhiều request.

### 10.1. Có hàng mới

Với thứ tự mới nhất trước, hàng mới nằm phía trước anchor thường không xuất hiện trong các trang đang tiếp tục phía sau. Người dùng có thể tải lại từ đầu để thấy nó.

Nếu hệ thống chèn một hàng có thời gian cũ nằm phía sau anchor, hàng đó có thể xuất hiện trong một trang sau. Điều này có thể phù hợp với feed trực tiếp, nhưng không đồng nghĩa tập kết quả đã được cố định từ trang đầu.

### 10.2. Có hàng bị xóa

Hàng đã bị xóa không còn được trả về. Khác với việc đếm bỏ vị trí, cursor vẫn dựa trên giá trị khóa nên không cần hàng anchor tiếp tục tồn tại trong bảng để so sánh.

### 10.3. Khóa sắp xếp hoặc bộ lọc thay đổi

Nếu một đơn hàng đổi `created_at`, nó có thể chuyển từ phía trước sang phía sau anchor hoặc ngược lại, gây lặp hoặc bỏ qua trong cả quá trình duyệt.

Ngay cả khi khóa không đổi, trạng thái chuyển sang/ra khỏi bộ lọc cũng làm tập kết quả thay đổi. Vì vậy, nên ưu tiên khóa sắp xếp ổn định và mô tả rõ mức nhất quán của API.

### 10.4. Khi cần xuất dữ liệu cố định

Một tác vụ xuất báo cáo có thể cần tập dữ liệu ổn định hơn một feed. Các lựa chọn gồm snapshot của cơ sở dữ liệu, cố định danh sách ID hoặc một cơ chế chụp dữ liệu theo yêu cầu nghiệp vụ.

Giữ một giao dịch snapshot rất lâu có chi phí về tài nguyên và ảnh hưởng vận hành, nên không tự kéo dài transaction cho toàn bộ quá trình xuất mà chưa đánh giá.

Một cận trên như `id <= highWatermark` có thể loại các ID mới hơn trong một mô hình ID phù hợp, nhưng không tự đóng băng cập nhật/xóa. Nó cũng cần xét trường hợp ID được cấp trước rồi giao dịch commit sau; ID tăng không mặc định là thứ tự commit.

## 11. Phân trang theo một khóa ID

Nếu yêu cầu chỉ cần duyệt tăng dần theo ID duy nhất, không cần thời gian:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = #{tenantId}
  AND id > #{lastId}
ORDER BY id ASC
LIMIT #{fetchLimit}
```

Trang đầu có thể dùng một nhánh SQL không có điều kiện `id > ...`, hoặc một cận khởi đầu phù hợp với miền ID. Không tự dùng `0` nếu hệ thống có thể có ID bằng 0 hoặc âm.

Không cần ID liên tục. Các khoảng trống do xóa hoặc cấp số vẫn đúng vì keyset so sánh giá trị, không cộng `pageSize` vào ID để đoán trang tiếp theo.

Đổi từ thứ tự thời gian sang thứ tự ID chỉ hợp lý khi nó đáp ứng nhu cầu nghiệp vụ. Không mặc định ID lớn hơn luôn tương đương thời gian tạo mới hơn trong mọi hệ thống.

## 12. Trang trước và chiều đảo

Với trang hiện tại được trả theo `created_at DESC, id DESC`, muốn lấy các hàng gần nhất đứng trước nó có thể dùng anchor là hàng đầu trang hiện tại:

```sql
WHERE (created_at, id) > (#{firstCreatedAt}, #{firstId})
ORDER BY created_at ASC, id ASC
LIMIT #{fetchLimit}
```

Sau khi lấy nhóm gần nhất theo chiều tăng, bỏ hàng dư nếu dùng kỹ thuật `pageSize + 1`, rồi đảo danh sách các hàng trả về để giữ giao diện theo chiều giảm.

Không chỉ đổi dấu `>` rồi vẫn giữ `ORDER BY DESC` một cách máy móc. Cách đó có thể lấy nhóm mới nhất toàn bộ phần trước, không phải trang liền kề cần tìm.

Cursor cho chiều trước/sau cần biểu đạt rõ hướng và khóa ranh giới phù hợp. Nếu sản phẩm chỉ cần đi tiếp, không nhất thiết thêm điều hướng hai chiều làm API phức tạp hơn.

## 13. NULL và nhiều kiểu sắp xếp

Ví dụ chính dùng `created_at NOT NULL` để đơn giản hóa so sánh. Nếu khóa cho phép null, so sánh thông thường với null không cho kết quả true/false như giá trị bình thường, và `NULLS FIRST/LAST` còn ảnh hưởng vị trí.

Cần thiết kế riêng các nhóm null hoặc biểu thức sắp xếp/so sánh nhất quán, cùng chỉ mục hỗ trợ nếu cần. Không thêm `COALESCE` với một mốc tùy ý vào điều kiện rồi giữ nguyên mọi thứ khác mà chưa kiểm tra thứ tự và kế hoạch.

Nếu API cho phép chọn sort, mỗi sort cần bộ khóa cursor và điều kiện seek tương ứng. Tên cột/chiều sort không bind bằng `#{...}` như giá trị thông thường; nên ánh xạ từ một tập lựa chọn đã kiểm soát sang các nhánh SQL rõ ràng, không đưa trực tiếp chuỗi sort từ client vào `${...}`.

## 14. Giới hạn bộ nhớ khi đọc nhiều trang

Keyset giới hạn lượng dữ liệu của một câu SQL nhưng không tự giới hạn tổng bộ nhớ của tác vụ Java.

Một job vẫn có thể hết bộ nhớ nếu:

- Cộng dồn mọi trang vào một danh sách lớn.
- Giữ một session lâu với nhiều kết quả trong cache cục bộ.
- Giữ tất cả DTO chờ ghi hoặc xuất ở cuối.
- Không giới hạn công việc đang chờ trong pipeline xử lý.

Nên xử lý và giải phóng từng lô theo nhu cầu, với vòng đời session/giao dịch phù hợp. Nếu cần đọc độc lập theo từng trang, có thể đánh giá cấu hình cache cục bộ và giao dịch riêng cho trang; đổi cách đó cũng làm thay đổi mức nhất quán xuyên suốt quá trình, nên phải chọn có chủ đích.

Không dùng `RowBounds` như bằng chứng SQL đã seek trên cơ sở dữ liệu. Cần kiểm tra SQL thực sự chứa điều kiện khóa và giới hạn theo hệ quản trị đang dùng.

## 15. Kiểm tra kế hoạch và hiệu năng

Với PostgreSQL, dùng kế hoạch thực thi trên dữ liệu đại diện để đánh giá:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND (created_at, id) < (
      TIMESTAMPTZ '2026-01-10 08:15:30.123456+00',
      120045
  )
ORDER BY created_at DESC, id DESC
LIMIT 51;
```

`ANALYZE` thực thi truy vấn để thu số liệu. Ví dụ là truy vấn đọc; khi áp dụng công cụ kế hoạch cho statement khác, cần hiểu tác dụng của chính statement đó.

So sánh các vị trí nông và sâu, đồng thời quan sát:

- Số hàng phải đọc/loại trước khi trả đủ trang.
- Cách sử dụng chỉ mục và việc có sort bổ sung không.
- I/O, buffer và thời gian thực thi.
- Bộ lọc bổ sung có làm đọc nhiều hàng không phù hợp không.

Keyset không có cam kết thời gian hằng số dưới mọi truy vấn. Nếu bộ lọc không được hỗ trợ tốt, dữ liệu phân bố lệch hoặc join phức tạp, cơ sở dữ liệu vẫn có thể làm nhiều việc trước khi tìm đủ hàng.

## 16. Kiểm thử correctness ở ranh giới trang

Với tập dữ liệu không thay đổi, duyệt hết bằng cursor và xác minh mỗi ID phù hợp xuất hiện đúng một lần, đúng thứ tự. Đây là kiểm tra quan trọng hơn việc chỉ xem trang đầu có đủ số hàng.

| Tình huống | Điều cần xác minh |
|---|---|
| Nhiều hàng cùng thời gian | Không bỏ hàng còn lại ở nhóm thời gian của ranh giới |
| Trang đầu không có anchor | SQL không thêm điều kiện seek |
| Kết quả rỗng | Không tạo next cursor sai |
| Đúng pageSize hàng | Không báo còn trang chỉ vì trang hiện tại đầy |
| Có pageSize + 1 hàng | Trả đúng số hàng và cursor từ hàng cuối đã trả |
| ID có khoảng trống | Không phụ thuộc ID liên tục |
| ID rất lớn/thời gian có phần lẻ | Cursor không làm mất độ chính xác |
| Đổi tenant/status/sort | Cursor không được dùng chéo ngoài hợp đồng |
| Xóa hàng anchor | Trang sau vẫn hoạt động theo giá trị khóa |
| Chèn/cập nhật đồng thời | Hành vi khớp mức nhất quán được công bố |
| Sort có hướng hỗn hợp hoặc null | So sánh seek khớp chính xác ORDER BY |

Với kiểm thử đồng thời, không yêu cầu “không bao giờ thiếu/lặp trong mọi thay đổi” nếu API không cung cấp snapshot. Hãy xác định trước hành vi mong muốn khi khóa hoặc bộ lọc thay đổi, rồi kiểm tra theo hợp đồng đó.

## 17. Tiêu chí lựa chọn

Chọn keyset khi người dùng hoặc job đi qua dữ liệu theo thứ tự, bảng tăng trưởng lớn và có thể thiết kế một khóa ổn định được chỉ mục hỗ trợ. Giữ offset hoặc một cơ chế khác khi nhu cầu chính là nhảy tới vị trí số trang tùy ý và chi phí vẫn chấp nhận được.

Trong MyBatis, SQL seek, result mapping và tham số cursor cần được giữ nhất quán. Khi khóa ghép, chỉ mục, ranh giới trang và yêu cầu nhất quán đều được thiết kế rõ, keyset giúp truy vấn sâu tránh việc đếm bỏ nhiều vị trí và cho phép xử lý dữ liệu lớn theo các lô dễ kiểm soát hơn.