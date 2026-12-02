# Phân trang trên hàng JOIN và phân trang theo thực thể cha

Trong MYBATIS, ứng dụng chủ động viết SQL và ánh xạ kết quả về đối tượng Java. Khi một truy vấn nối thực thể cha với nhiều bản ghi con, một cha có thể xuất hiện trên nhiều hàng SQL. Vì vậy, giới hạn 20 hàng của ResultSet không có nghĩa là lấy được 20 đối tượng cha, và một collection con có thể bị cắt dở dù `resultMap` được khai báo đúng.

Bài học thuộc chương **Quan hệ dữ liệu**, tập trung vào việc chọn đúng đơn vị phân trang, thiết kế SQL và giữ hợp đồng kết quả nhất quán. Nội dung kết nối Mapper, SqlSession, resultMap, giao dịch, kiểm thử và tối ưu truy vấn; khi tích hợp Spring Boot hoặc một cơ chế phân trang bổ sung, vẫn cần xác định giới hạn đang được áp dụng ở tầng nào của SQL.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt trang hàng JOIN với trang thực thể cha.
- Giải thích nguyên nhân thiếu cha, lặp cha giữa các trang và collection con không đầy đủ.
- Chọn tập cha trước, rồi lấy dữ liệu quan hệ cho đúng tập đó.
- Viết truy vấn dùng CTE hoặc hai bước lấy id và lấy đồ thị.
- Đếm tổng số cha theo đúng điều kiện lọc.
- Giữ thứ tự ổn định, đánh giá nhất quán giữa nhiều truy vấn và dùng phân trang theo khóa khi phù hợp.

## 2. Trước tiên phải xác định “một phần tử của trang”

Có nhiều hợp đồng phân trang hợp lệ:

| Màn hình | Một phần tử của trang | Đơn vị cần giới hạn |
| --- | --- | --- |
| Danh sách đơn hàng | Một đơn hàng | Thực thể cha |
| Danh sách dòng hàng | Một dòng hàng | Dòng chi tiết |
| Bảng kết quả phẳng đơn–dòng | Một cặp đơn hàng và dòng | Hàng của phép chiếu |
| Danh sách đơn kèm toàn bộ chi tiết | Một đơn hàng có đồ thị con đầy đủ | Cha trước, quan hệ sau |

Sai sót xảy ra khi SQL giới hạn một đơn vị nhưng API công bố một đơn vị khác.

Ví dụ trong bài dùng hợp đồng:

```text
Một trang gồm tối đa pageSize đơn hàng.
Mỗi đơn hàng chứa đầy đủ các dòng chi tiết của nó.
Đơn hàng chưa có dòng vẫn được xuất hiện.
Thứ tự cha: created_at giảm dần, sau đó id giảm dần.
Thứ tự dòng trong một cha: id tăng dần.
```

Nếu nghiệp vụ chỉ cần một phần con, chẳng hạn ba dòng mới nhất mỗi đơn, đó là hợp đồng khác cần được công bố rõ. Không để việc cắt hàng JOIN vô tình trở thành quy tắc giới hạn con.

## 3. Vì sao LIMIT trên JOIN làm sai trang cha?

Giả sử dữ liệu đã được sắp xếp theo thứ tự mong muốn của đơn hàng:

```text
Đơn 103: dòng 501, 502, 503
Đơn 102: dòng 601, 602
Đơn 101: chưa có dòng
Đơn 100: dòng 701
```

`LEFT JOIN` trả các hàng:

| Vị trí | order_id | line_id |
| --- | --- | --- |
| 1 | 103 | 501 |
| 2 | 103 | 502 |
| 3 | 103 | 503 |
| 4 | 102 | 601 |
| 5 | 102 | 602 |
| 6 | 101 | NULL |
| 7 | 100 | 701 |

Nếu áp dụng:

```sql
LIMIT 2 OFFSET 0
```

ở cuối truy vấn JOIN, cơ sở dữ liệu chỉ trả hai hàng đầu. ResultMap có thể ghép thành:

```text
Một đơn hàng 103
    lines: [501, 502]
```

Có hai vấn đề cùng lúc:

1. Trang cần hai đơn hàng nhưng chỉ có một cha.
2. Đơn 103 cần ba dòng nhưng thiếu dòng 503.

Trang tiếp theo với `LIMIT 2 OFFSET 2` chứa hàng của đơn 103 và 102. Một cha có thể xuất hiện ở nhiều trang, mỗi trang chỉ có một phần collection.

### 3.1. resultMap không thể bổ sung những hàng SQL chưa trả

Khai báo đúng `<id>` giúp nhận diện các lần xuất hiện của cùng đối tượng trong những hàng đã nhận. Nó không tự thực hiện truy vấn bổ sung để lấy dòng 503 đã bị `LIMIT` bỏ qua.

Các tùy chọn ghép kết quả và `resultOrdered` cũng không đổi đơn vị giới hạn của SQL.

### 3.2. DISTINCT không tự giải quyết

Nếu chọn cả cột cha và con, các hàng `(103, 501)` và `(103, 502)` khác nhau. `DISTINCT` trên toàn bộ phép chiếu vẫn giữ cả hai.

Nếu chỉ chọn các cột cha với `DISTINCT`, có thể lấy được trang cha, nhưng chưa có dữ liệu cho collection. Khi đó cần một bước lấy quan hệ hoặc một cấu trúc SQL thích hợp; đó chính là việc tách đơn vị cha khỏi các hàng con.

## 4. Schema và dữ liệu thực hành

Các ví dụ phân trang dùng cú pháp PostgreSQL với `LIMIT`, `OFFSET` và CTE. Khi chuyển sang hệ quản trị khác, điều chỉnh cú pháp phân trang theo dialect tương ứng.

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);
```

```sql
INSERT INTO purchase_order (id, order_number, status, created_at)
VALUES (103, 'ORD-103', 'PAID', TIMESTAMP '2026-01-04 09:00:00');

INSERT INTO purchase_order (id, order_number, status, created_at)
VALUES (102, 'ORD-102', 'PAID', TIMESTAMP '2026-01-03 09:00:00');

INSERT INTO purchase_order (id, order_number, status, created_at)
VALUES (101, 'ORD-101', 'DRAFT', TIMESTAMP '2026-01-02 09:00:00');

INSERT INTO purchase_order (id, order_number, status, created_at)
VALUES (100, 'ORD-100', 'PAID', TIMESTAMP '2026-01-01 09:00:00');

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (501, 103, 'KB-001', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (502, 103, 'MS-001', 2);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (503, 103, 'CB-001', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (601, 102, 'KB-001', 3);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (602, 102, 'MS-001', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (701, 100, 'MS-001', 1);
```

Với trang cha có kích thước 2, không lọc:

```text
Trang thứ nhất: đơn 103 có 3 dòng, đơn 102 có 2 dòng.
Trang thứ hai: đơn 101 có 0 dòng, đơn 100 có 1 dòng.
Tổng số cha: 4.
```

## 5. Đồ thị Java cần nhận

Dòng chi tiết:

```java
package com.example.order;

public class OrderLineView {
    private Long id;
    private String sku;
    private Integer quantity;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer quantity) { this.quantity = quantity; }
}
```

Đơn hàng:

```java
package com.example.order;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long id;
    private String orderNumber;
    private String status;
    private LocalDateTime createdAt;
    private List<OrderLineView> lines = new ArrayList<>();

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getOrderNumber() { return orderNumber; }
    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }

    public List<OrderLineView> getLines() { return lines; }
    public void setLines(List<OrderLineView> lines) { this.lines = lines; }
}
```

Kiểu thời gian cần được ánh xạ phù hợp với MyBatis/JDBC và kiểu cột của môi trường. Schema ví dụ dùng thời gian không kèm múi giờ; một hệ thống lưu thời điểm toàn cầu cần quyết định kiểu và quy ước thời gian riêng.

## 6. Cách một: chọn trang cha trong CTE, rồi JOIN con

Ý tưởng:

```text
Tập cha phù hợp
    → sắp xếp cha
    → giới hạn số cha
    → JOIN đầy đủ con của những cha đã chọn
    → resultMap dựng đồ thị
```

### 6.1. Mapper interface

```java
package com.example.order;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderView> findPageWithLines(
        @Param("status") String status,
        @Param("sku") String sku,
        @Param("limit") int limit,
        @Param("offset") long offset
    );

    long countMatchingOrders(
        @Param("status") String status,
        @Param("sku") String sku
    );
}
```

`status = null` nghĩa là không lọc trạng thái; `sku = null` nghĩa là không lọc theo sản phẩm trong hợp đồng ví dụ. Với SKU có giá trị, cần chọn đơn hàng có ít nhất một dòng mang SKU đó nhưng vẫn trả **toàn bộ dòng** của mỗi đơn phù hợp.

### 6.2. Mapper XML đầy đủ

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderWithLinesMap"
               type="com.example.order.OrderView"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="status" column="order_status" />
        <result property="createdAt" column="order_created_at" />

        <collection property="lines"
                    ofType="com.example.order.OrderLineView"
                    notNullColumn="line_id"
                    autoMapping="false">
            <id property="id" column="line_id" />
            <result property="sku" column="line_sku" />
            <result property="quantity" column="line_quantity" />
        </collection>
    </resultMap>

    <sql id="matchingOrderConditions">
        <where>
            <if test="status != null">
                o.status = #{status}
            </if>
            <if test="sku != null">
                AND EXISTS (
                    SELECT 1
                    FROM order_line filter_line
                    WHERE filter_line.order_id = o.id
                      AND filter_line.sku = #{sku}
                )
            </if>
        </where>
    </sql>

    <select id="findPageWithLines" resultMap="orderWithLinesMap">
        WITH parent_page AS (
            SELECT
                o.id,
                o.order_number,
                o.status,
                o.created_at
            FROM purchase_order o
            <include refid="matchingOrderConditions" />
            ORDER BY o.created_at DESC, o.id DESC
            LIMIT #{limit}
            OFFSET #{offset}
        )
        SELECT
            page.id AS order_id,
            page.order_number AS order_number,
            page.status AS order_status,
            page.created_at AS order_created_at,
            ol.id AS line_id,
            ol.sku AS line_sku,
            ol.quantity AS line_quantity
        FROM parent_page page
        LEFT JOIN order_line ol
            ON ol.order_id = page.id
        ORDER BY
            page.created_at DESC,
            page.id DESC,
            ol.id ASC
    </select>

    <select id="countMatchingOrders" resultType="java.lang.Long">
        SELECT COUNT(*)
        FROM purchase_order o
        <include refid="matchingOrderConditions" />
    </select>

</mapper>
```

### 6.3. Giới hạn được đặt trước khi số hàng tăng

CTE chỉ đọc cha nên mỗi hàng của `parent_page` tương ứng một đơn hàng. `LIMIT 2` giới hạn hai cha, sau đó join ngoài cùng có thể trả năm hàng cho hai đơn đó.

Đó là kết quả đúng: page size giới hạn số đơn, không giới hạn tổng số dòng chi tiết cần đọc.

Không thêm một `LIMIT #{limit}` nữa ở cuối phép join ngoài cùng, vì sẽ cắt lại đồ thị đã được chọn đúng cha.

### 6.4. ORDER BY ngoài cùng vẫn cần thiết

Thứ tự trong CTE quyết định cha nào thuộc trang. Nó không tự trở thành cam kết thứ tự của toàn bộ kết quả ngoài.

`ORDER BY` ở truy vấn ngoài giữ đúng thứ tự cha và đặt các dòng con liên tiếp theo id. Nếu chọn `resultOrdered="true"`, cần bảo đảm cam kết nhóm cha luôn được SQL đáp ứng; thuộc tính đó không tự sắp xếp dữ liệu.

### 6.5. EXISTS tách lọc cha khỏi lấy con

Điều kiện SKU được dùng trong CTE để chọn cha. Join ngoài cùng không lọc `ol.sku`, nên đơn 103 phù hợp `KB-001` vẫn có cả `KB-001`, `MS-001`, `CB-001` trong collection.

Nếu chuyển điều kiện SKU xuống `WHERE ol.sku = #{sku}` ngoài cùng, hợp đồng đổi thành chỉ trả các dòng khớp SKU. Một truy vấn có thể phân trang cha đúng nhưng vẫn làm collection không đầy đủ theo nhu cầu ban đầu.

## 7. Đếm tổng số thực thể cha

Với hợp đồng của bài, `totalElements` cần là số đơn hàng phù hợp điều kiện, không phải số hàng join hoặc số dòng hàng.

Các phép đếm khác nhau:

| Biểu thức/truy vấn | Đang đếm gì? |
| --- | --- |
| `COUNT(*)` trên bảng cha đã lọc bằng EXISTS | Số cha phù hợp |
| `COUNT(*)` trên LEFT JOIN cha–con | Số hàng kết quả, kể cả hàng cha không có con |
| `COUNT(ol.id)` trên join | Số lần cột id con không null xuất hiện |
| `COUNT(DISTINCT o.id)` trên join phù hợp | Số id cha khác nhau trong tập join |

`COUNT(DISTINCT o.id)` có thể dùng khi schema và câu truy vấn phù hợp, nhưng không tự giải quyết mọi vấn đề: khóa cha ghép cần cách đếm đầy đủ bộ khóa, điều kiện join vẫn phải có đúng ý nghĩa và chi phí cần được đánh giá.

Truy vấn đếm từ tập cha với `EXISTS` thường biểu đạt rõ hợp đồng “cha có ít nhất một con phù hợp”. Không nhân số hàng rồi dùng phép đếm để che một thiết kế lọc chưa rõ.

Điều kiện quyền truy cập, tenant, trạng thái và xóa mềm nếu có phải được áp dụng nhất quán cho cả tập cha và câu đếm. Fragment dùng chung trong ví dụ chỉ chia sẻ điều kiện khi mọi nơi dùng alias bảng `o` tương thích.

## 8. Cách hai: lấy id cha rồi lấy đồ thị theo tập id

Một lựa chọn khác là hai truy vấn:

```text
Truy vấn 1: lấy danh sách id cha theo trang, có thứ tự
Truy vấn 2: lấy đầy đủ đồ thị cho tập id đó
Bước ghép: trả cha theo đúng thứ tự của truy vấn 1
```

Cách này hữu ích khi muốn quản lý riêng bước chọn trang hoặc lấy nhiều nhánh dữ liệu theo tập cha. Nó không phải N+1 nếu một truy vấn lấy đồ thị xử lý cả tập id thay vì một lần cho mỗi cha.

### 8.1. Phương thức Mapper bổ sung

```java
List<Long> findPageIds(
    @Param("status") String status,
    @Param("sku") String sku,
    @Param("limit") int limit,
    @Param("offset") long offset
);

List<OrderView> findWithLinesByIds(@Param("ids") List<Long> ids);
```

Đây là các phương thức bổ sung vào interface đã khai báo, cần các import tương ứng của ví dụ trước.

### 8.2. Statement bổ sung

```xml
<select id="findPageIds" resultType="java.lang.Long">
    SELECT o.id
    FROM purchase_order o
    <include refid="matchingOrderConditions" />
    ORDER BY o.created_at DESC, o.id DESC
    LIMIT #{limit}
    OFFSET #{offset}
</select>

<select id="findWithLinesByIds" resultMap="orderWithLinesMap">
    SELECT
        o.id AS order_id,
        o.order_number AS order_number,
        o.status AS order_status,
        o.created_at AS order_created_at,
        ol.id AS line_id,
        ol.sku AS line_sku,
        ol.quantity AS line_quantity
    FROM purchase_order o
    LEFT JOIN order_line ol
        ON ol.order_id = o.id
    WHERE o.id IN
    <foreach collection="ids"
             item="id"
             open="("
             separator=","
             close=")">
        #{id}
    </foreach>
    ORDER BY o.id, ol.id
</select>
```

Các statement này dùng lại resultMap và fragment trong cùng Mapper. Không gọi statement có `IN` khi danh sách id rỗng; xử lý trang rỗng ở phía gọi.

Nếu mô hình có tenant hoặc quy tắc truy cập, truy vấn lấy đồ thị phải được thiết kế trong cùng phạm vi phù hợp. Một danh sách id không thay thế việc duy trì ranh giới dữ liệu của ứng dụng.

### 8.3. Khôi phục thứ tự trang theo danh sách id

`IN (103, 102)` biểu diễn điều kiện thành viên, không yêu cầu cơ sở dữ liệu trả đúng thứ tự `103, 102`. Trong ví dụ, truy vấn đồ thị sắp theo id tăng để gom nhóm, nên phía gọi cần trả lại thứ tự của danh sách trang.

```java
List<Long> ids = mapper.findPageIds(status, sku, limit, offset);

if (ids.isEmpty()) {
    return java.util.List.of();
}

List<OrderView> loaded = mapper.findWithLinesByIds(ids);

java.util.Map<Long, OrderView> byId = loaded.stream()
    .collect(java.util.stream.Collectors.toMap(
        OrderView::getId,
        java.util.function.Function.identity()
    ));

List<OrderView> ordered = new java.util.ArrayList<>();

for (Long id : ids) {
    OrderView order = byId.get(id);
    if (order == null) {
        throw new IllegalStateException(
            "Đơn hàng trong tập trang không còn khi nạp đồ thị: " + id
        );
    }
    ordered.add(order);
}

return ordered;
```

Đoạn mã là phần thân minh họa của một phương thức dịch vụ, giả định `mapper`, bộ lọc và thông số trang đã được chuẩn bị. Việc báo lỗi khi mất cha thể hiện hợp đồng của ví dụ; ứng dụng có thể chọn retry hoặc chính sách khác nếu chấp nhận dữ liệu thay đổi giữa hai truy vấn.

Không âm thầm bỏ mọi id thiếu rồi coi trang ngắn là kết quả bình thường nếu API đang hứa một tập cha nhất quán. Cần xác định nguyên nhân và chính sách khi dữ liệu thay đổi.

## 9. Nhiều truy vấn và yêu cầu nhất quán

### 9.1. Cùng giao dịch chưa chắc cùng ảnh chụp dữ liệu

Giữa câu đếm, lấy id và lấy đồ thị, một giao dịch khác có thể thêm, xóa hoặc sửa dữ liệu. Dùng cùng SqlSession hoặc cùng giao dịch là một phần thiết kế, nhưng mức cô lập của cơ sở dữ liệu mới quyết định các statement nhìn thấy dữ liệu như thế nào.

Không khẳng định rằng tắt auto-commit hoặc dùng một giao dịch đọc bất kỳ sẽ tự bảo đảm cả ba truy vấn thấy cùng một ảnh chụp.

Trong Spring Boot, `@Transactional(readOnly = true)` thể hiện ý định giao dịch đọc; riêng thuộc tính `readOnly` không đồng nghĩa đã chọn mức cô lập tạo ảnh chụp ổn định cho mọi cơ sở dữ liệu.

### 9.2. Chọn hợp đồng nhất quán cần thiết

Có thể có các nhu cầu khác nhau:

- Danh sách vận hành chấp nhận tổng số hơi thay đổi khi có ghi đồng thời.
- Báo cáo cần tập dữ liệu nhất quán giữa đếm và chi tiết.
- API lấy tiếp trang ưu tiên tiến về phía trước mà không yêu cầu tổng số tuyệt đối.

Chọn ranh giới giao dịch và mức cô lập phù hợp, rồi kiểm thử theo môi trường triển khai. Một statement CTE giảm khoảng hở giữa chọn cha và lấy con vì cả hai nằm trong cùng statement; câu đếm riêng vẫn cần được xét trong hợp đồng nhất quán của toàn bộ phản hồi.

Đừng thêm khóa ghi cho mọi truy vấn danh sách chỉ để có cảm giác nhất quán. Yêu cầu thực tế và cơ chế cơ sở dữ liệu cần dẫn dắt lựa chọn.

## 10. Thứ tự ổn định và tham số trang

### 10.1. Có tiêu chí phá hòa

Nếu chỉ sắp theo `created_at`, nhiều đơn cùng thời gian có thể đổi thứ tự tương đối giữa các lần chạy. Thêm khóa duy nhất làm tiêu chí phá hòa:

```sql
ORDER BY created_at DESC, id DESC
```

Cả bước chọn cha và hợp đồng trả về phải dùng cùng logic thứ tự. Nếu id chỉ duy nhất trong tenant, cần thiết kế đầy đủ khóa và phạm vi lọc tương ứng.

### 10.2. Kiểm tra đầu vào

Một quy ước dùng số trang bắt đầu từ 0:

```java
if (pageIndex < 0 || pageSize <= 0 || pageSize > maximumPageSize) {
    throw new IllegalArgumentException("Thông số trang không hợp lệ");
}

long offset = Math.multiplyExact((long) pageIndex, pageSize);
```

`maximumPageSize` là giới hạn ứng dụng đã xác định. Dùng kiểu và phép nhân thích hợp để tránh tràn số khi tính offset.

Trong XML, dùng `#{limit}` và `#{offset}` để liên kết giá trị theo khả năng cú pháp của dialect, không chèn nguyên chuỗi bằng `${...}`. Một lựa chọn sắp xếp động cũng cần được ánh xạ sang các biểu thức đã kiểm soát, không nhận nguyên tên cột từ yêu cầu.

### 10.3. Offset lớn vẫn có chi phí

Chọn cha trước giải quyết tính đúng của đơn vị phân trang, nhưng offset lớn vẫn có thể cần bỏ qua nhiều bản ghi. Index theo điều kiện và thứ tự, kế hoạch thực thi và kích thước dữ liệu cần được đánh giá riêng.

Không có một index tối ưu cho mọi bộ lọc. Với truy vấn mẫu, có thể nghiên cứu các index phục vụ thứ tự cha và `EXISTS` trên dòng hàng, rồi xác nhận bằng kế hoạch thực thi của cơ sở dữ liệu.

## 11. Phân trang theo khóa tiếp nối trên tập cha

Khi cần lấy trang tiếp theo theo thứ tự giảm dần, có thể dùng cặp khóa của cha cuối trang thay cho offset.

Với khóa thời gian không null trong schema mẫu, điều kiện tiếp nối có dạng:

```sql
WHERE
    o.created_at < :lastCreatedAt
    OR (
        o.created_at = :lastCreatedAt
        AND o.id < :lastId
    )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :limit
```

Dấu `:...` trong đoạn này biểu diễn tham số khái niệm. Khi đưa vào XML MyBatis, dùng `#{...}` và escape dấu nhỏ hơn:

```xml
AND (
    o.created_at &lt; #{lastCreatedAt}
    OR (
        o.created_at = #{lastCreatedAt}
        AND o.id &lt; #{lastId}
    )
)
```

Điều kiện cursor phải nằm trong bước chọn cha, cùng bộ lọc của truy vấn. Sau đó mới lấy đầy đủ con cho những cha được chọn.

Các điểm cần giữ:

- Cursor chứa đúng các thành phần sắp xếp, lấy từ cha cuối trang.
- Hướng so sánh khớp với `ORDER BY`.
- Bộ lọc giữa các trang không đổi theo một cách làm cursor mất ý nghĩa.
- Nếu cột sắp xếp có thể `NULL`, cần quy tắc riêng cho thứ tự và điều kiện tiếp nối.
- Nếu giá trị sắp xếp bị cập nhật giữa các trang, hành vi vẫn cần được định nghĩa.

Phân trang theo khóa thường phù hợp cho luồng lấy tiếp trang, nhưng không mặc nhiên hỗ trợ nhảy thẳng tới trang số lớn hoặc tạo một ảnh chụp bất biến trước mọi thay đổi dữ liệu.

## 12. RowBounds hoặc thư viện phân trang không tự chọn đúng tầng

`RowBounds` là cơ chế giới hạn kết quả của MyBatis; riêng nó không phải cam kết rằng SQL đã được viết lại thành một câu phân trang vật lý đúng theo thực thể cha. Kết quả lồng nhau còn có những giới hạn và cấu hình liên quan đến cách dùng RowBounds cần được hiểu trong môi trường đang chạy.

Một plugin phân trang có thể sửa SQL bằng cách thêm giới hạn. Nếu giới hạn được thêm vào ngoài cùng của một join một–nhiều, vấn đề cắt đồ thị vẫn có thể xuất hiện.

Khi dùng bất kỳ cơ chế bổ sung nào, hãy quan sát SQL và kiểm tra:

1. Giới hạn đặt ở truy vấn cha hay ở tập hàng join?
2. Câu đếm đang đếm cha hay hàng?
3. Có thêm giới hạn lần nữa vào truy vấn đã phân trang trong CTE không?
4. Thứ tự trả về và collection con có còn đúng hợp đồng không?

Không chỉ nhìn `List.size()` bằng page size trong một ca có mỗi cha một con rồi kết luận cơ chế đã phù hợp. Ca nhiều con và cha không có con mới làm rõ đơn vị phân trang.

## 13. Page size giới hạn cha, không giới hạn kích thước đồ thị

Hai cha có thể có hàng nghìn dòng con. Một trang chỉ có hai phần tử ngoài vẫn có thể tạo payload lớn và truy vấn tốn kém.

Chọn đúng đơn vị không thay thế việc thiết kế dữ liệu cần trả. Có thể cân nhắc:

- Trang danh sách chỉ trả DTO tóm tắt, không tải toàn bộ collection.
- Tải chi tiết một cha qua một thao tác riêng.
- Phân trang con bằng hợp đồng riêng khi collection có kích thước lớn.
- Lấy nhiều collection theo tập khóa cha thay vì join mọi nhánh vào một ResultSet.

Không âm thầm cắt con rồi vẫn gọi kết quả là “đầy đủ chi tiết”. Khi có giới hạn con, cần công bố số lượng, điều kiện hoặc cách lấy tiếp để phía dùng hiểu dữ liệu đang có.

## 14. Kiểm chứng ranh giới trang và tính đầy đủ của con

Các đoạn dưới đây là hướng dẫn kiểm thử trong ứng dụng, giả định schema, fixture và các hàm assert của framework kiểm thử đã được chuẩn bị.

### 14.1. Trang đầu có hai cha và đầy đủ năm dòng

```java
List<OrderView> firstPage = mapper.findPageWithLines(null, null, 2, 0L);

assertEquals(2, firstPage.size());
assertEquals(Long.valueOf(103L), firstPage.get(0).getId());
assertEquals(Long.valueOf(102L), firstPage.get(1).getId());
assertEquals(3, firstPage.get(0).getLines().size());
assertEquals(2, firstPage.get(1).getLines().size());
assertEquals(Long.valueOf(503L), firstPage.get(0).getLines().get(2).getId());
assertEquals(4L, mapper.countMatchingOrders(null, null));
```

Kiểm tra dòng cuối của cha đầu tiên giúp phát hiện việc collection bị cắt dù cha đó vẫn được trả về.

### 14.2. Trang sau giữ cha không có con

```java
List<OrderView> secondPage = mapper.findPageWithLines(null, null, 2, 2L);

assertEquals(2, secondPage.size());
assertEquals(Long.valueOf(101L), secondPage.get(0).getId());
assertTrue(secondPage.get(0).getLines().isEmpty());
assertEquals(Long.valueOf(100L), secondPage.get(1).getId());
assertEquals(1, secondPage.get(1).getLines().size());
```

Với fixture không đổi, tập id của hai trang không được giao nhau và hợp lại phải chứa đủ bốn cha.

### 14.3. Lọc theo con nhưng lấy đủ collection

```java
List<OrderView> orders = mapper.findPageWithLines(null, "KB-001", 2, 0L);

assertEquals(2, orders.size());
assertEquals(2L, mapper.countMatchingOrders(null, "KB-001"));
assertEquals(3, orders.get(0).getLines().size());
assertEquals(2, orders.get(1).getLines().size());
assertEquals("MS-001", orders.get(0).getLines().get(1).getSku());
```

Dòng `MS-001` vẫn hiện diện trong đơn được chọn nhờ có `KB-001`. Đây là phần hợp đồng dễ bị thay đổi ngoài ý muốn khi dời điều kiện xuống nhánh join dùng để tải con.

### 14.4. Những ca bổ sung có giá trị

| Ca | Điều cần xác nhận |
| --- | --- |
| Không có cha phù hợp | Items rỗng, total bằng 0 |
| Offset vượt cuối | Items rỗng nhưng total có thể vẫn lớn hơn 0 |
| Nhiều cha có cùng created_at | Tiêu chí id giữ thứ tự rõ ràng |
| Một cha có số con lớn hơn page size | Collection vẫn đầy đủ theo hợp đồng |
| Hai bước lấy id và đồ thị | Thứ tự khớp danh sách id, không gọi IN rỗng |
| Có thay đổi dữ liệu giữa các truy vấn | Chính sách nhất quán/retry đúng thiết kế |
| Cursor | Cha cuối trang và điều kiện tiếp nối khớp nhau |

Mock Mapper không xác nhận vị trí thật của `LIMIT`, tính đúng của `COUNT` hoặc việc MyBatis ghép ResultSet. Những hợp đồng này cần đi qua SQL và driver thực tế trong kiểm thử tích hợp.

## 15. Quy trình chẩn đoán một trang bị sai

Khi thấy trang ít cha, cha lặp hoặc collection thiếu phần tử:

1. Ghi rõ một phần tử trang là cha, con hay hàng phẳng.
2. Quan sát SQL thực tế, gồm cả SQL do cơ chế phân trang sửa đổi.
3. Xác định giới hạn được áp dụng trước hay sau join làm tăng số hàng.
4. Kiểm tra SQL có trả đủ hàng của mỗi cha đã chọn không.
5. Kiểm tra định danh, alias và `notNullColumn` của resultMap.
6. Đối chiếu điều kiện của câu đếm, chọn cha và lấy quan hệ.
7. Kiểm tra thứ tự, tiêu chí phá hòa và khôi phục thứ tự ở cách hai bước.
8. Xét dữ liệu thay đổi giữa các statement nếu kết quả không lặp lại ổn định.

Nếu SQL chỉ trả một phần con, sửa tầng truy vấn. Nếu SQL đã đủ hàng nhưng đồ thị vẫn thiếu hoặc lặp, kiểm tra tầng nhận diện và ánh xạ. Tách hai tầng giúp tránh thêm xử lý loại trùng ở Java để che một trang cha chưa đúng.

## 16. Bài tập thực hành

### Bài tập 1: quan sát trang hàng

Dùng dữ liệu mẫu, chạy truy vấn JOIN rồi giới hạn hai hàng ở ngoài cùng. Viết ra kết quả của hai trang đầu và so sánh số cha, số con với hợp đồng trang hai đơn hàng.

### Bài tập 2: chọn cha trước

Viết một truy vấn lấy trang hai phòng ban và toàn bộ nhân viên của chúng. Bao gồm một phòng ban có năm nhân viên và một phòng ban chưa có nhân viên. Chỉ ra vị trí phải đặt giới hạn.

### Bài tập 3: lọc theo con

Yêu cầu lấy các đơn có SKU `KB-001` nhưng trả đủ mọi dòng. So sánh điều kiện `WHERE` trên nhánh dòng đang tải với `EXISTS` dùng để chọn cha. Viết một ca có thêm SKU khác để phát hiện collection bị lọc mất.

### Bài tập 4: đếm và thứ tự

Với cách hai bước, danh sách id là `[103, 102]` nhưng truy vấn đồ thị trả theo id tăng. Hãy khôi phục thứ tự, xử lý danh sách id rỗng và xác định cách đếm tổng cha phù hợp.

### Bài tập 5: cursor và dữ liệu đồng thời

Thiết kế cursor cho thứ tự `created_at DESC, id DESC`. Giải thích điều gì thay đổi nếu có đơn hàng mới hoặc một đơn cũ được sửa `created_at` giữa hai lần lấy trang. Chọn hợp đồng nhất quán phù hợp cho một màn hình vận hành.

## 17. Ghi nhớ

Trang hàng JOIN và trang thực thể cha là hai hợp đồng khác nhau. Khi cần một trang cha kèm collection đầy đủ, hãy chọn và giới hạn tập cha trước, sau đó lấy những hàng quan hệ thuộc tập đó.

Giữ đúng câu đếm, thứ tự ổn định và ý nghĩa của bộ lọc con. ResultMap giúp ghép các hàng đã nhận thành đồ thị; tính đầy đủ của trang vẫn bắt đầu từ thiết kế SQL và yêu cầu nhất quán của toàn bộ thao tác đọc.