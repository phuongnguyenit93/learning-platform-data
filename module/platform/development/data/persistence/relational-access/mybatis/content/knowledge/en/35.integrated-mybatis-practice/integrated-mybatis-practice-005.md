# So sánh nested select với JOIN bằng số truy vấn và bộ nhớ

Nested select có thể tạo nhiều lượt truy cập database; JOIN có thể làm dữ liệu của đối tượng gốc lặp trên nhiều hàng. Hai cách đều có thể tạo cùng một đồ thị Java nhưng có chi phí mạng, ánh xạ và bộ nhớ khác nhau. Bài thực hành này thiết kế phép so sánh để quan sát các chi phí đó thay vì mặc định một cách luôn tốt hơn.

Bài thuộc chương **Thực hành tổng hợp** của module **MYBATIS**. Mục tiêu là xây dựng hai mapper lấy trang đơn hàng kèm dòng hàng, giữ kết quả tương đương, rồi đo số SQL thực thi, số hàng đọc, thời gian và bộ nhớ. Ví dụ dùng Java/MyBatis với PostgreSQL; cú pháp `LIMIT` và kế hoạch cần điều chỉnh cho database khác.

## 1. Câu hỏi thực nghiệm

Với cùng một trang gồm `P` đơn hàng, mỗi đơn có `K` dòng hàng, hãy trả lời:

- Nested select thực thi bao nhiêu SQL?
- JOIN trả về bao nhiêu hàng và lặp dữ liệu gì?
- Tổng thời gian để có đồ thị đối tượng đầy đủ là bao nhiêu?
- Lượng allocation, bộ nhớ đỉnh và đồ thị giữ lại có khác nhau không?
- Kết quả thay đổi thế nào khi quan hệ lớn, nhiều đơn không có dòng hoặc độ trễ kết nối tăng?

Phạm vi bài là một collection `lines`. Nếu JOIN thêm collection thứ hai, khả năng nhân hàng có thể thay đổi đáng kể và cần một thí nghiệm khác.

Không so một danh sách nested lazy chưa được tải với một JOIN đã tải đủ mọi dòng. Đó là hai khối lượng công việc khác nhau.

## 2. Schema và dữ liệu thử

Schema PostgreSQL minh họa:

```sql
CREATE TABLE purchase_order (
    tenant_id    bigint NOT NULL,
    id           bigint NOT NULL,
    order_number varchar(100) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE order_line (
    tenant_id    bigint NOT NULL,
    id           bigint NOT NULL,
    order_id     bigint NOT NULL,
    product_name varchar(200) NOT NULL,
    quantity     integer NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, id)
);

CREATE INDEX idx_order_line_parent
ON order_line (tenant_id, order_id, id);
```

Dùng dữ liệu tổng hợp với seed và generator/version đã ghi nhận. Không cần danh tính hay đơn hàng thật để tạo phân bố quan hệ.

Ma trận đầu vào:

| Biến | Một số trường hợp nên thử |
| --- | --- |
| Số đơn trong trang | 0, 10, 50, 200 |
| Dòng hàng mỗi đơn | 0, 1, 5, 50 |
| Độ lệch | Đa số đơn ít dòng, một số đơn rất nhiều |
| Độ rộng hàng gốc | Chuỗi ngắn và dài trong giới hạn schema |
| Đường kết nối | Môi trường mạng thực tế của bài thử |

Nếu muốn mô phỏng độ trễ mạng, dùng môi trường thử có kiểm soát. Không đưa tác động gây chậm vào một database đang phục vụ chỉ để tạo số liệu.

## 3. Đồ thị Java chung cho cả hai cách

Hai phương án phải trả cùng cấu trúc:

```text
OrderView
  tenantId: Long
  id: Long
  orderNumber: String
  lines: List<OrderLineView>

OrderLineView
  id: Long
  productName: String
  quantity: Integer
```

Tạo hai JavaBean trong package `com.example.compare`, có constructor không tham số và getter/setter phù hợp. `OrderView.lines` có thể được khởi tạo bằng `new ArrayList<>()`; kiểm tra mapping vẫn giữ collection rỗng cho đơn không có dòng.

Không thêm logic truy cập database, parse nặng hoặc lazy relation khác trong DTO. Nếu có, đó là yếu tố bổ sung phải được đưa vào thiết kế thí nghiệm.

Mapper interface:

```java
package com.example.compare;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ComparisonMapper {
    List<OrderView> findPageNested(
        @Param("tenantId") long tenantId,
        @Param("limit") int limit
    );

    List<OrderView> findPageJoined(
        @Param("tenantId") long tenantId,
        @Param("limit") int limit
    );

    List<OrderLineView> findLines(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );
}
```

Giới hạn `limit` ở lớp gọi theo phạm vi thí nghiệm. Mọi lần chạy đều dùng cùng tenant và cùng tập dữ liệu ổn định.

## 4. Phương án A: nested select eager

Đặt các khai báo sau trong mapper có namespace `com.example.compare.ComparisonMapper`:

```xml
<resultMap id="lineResult"
           type="com.example.compare.OrderLineView"
           autoMapping="false">
  <id property="id" column="line_id"/>
  <result property="productName" column="product_name"/>
  <result property="quantity" column="quantity"/>
</resultMap>

<resultMap id="nestedOrderResult"
           type="com.example.compare.OrderView"
           autoMapping="false">
  <id property="tenantId" column="tenant_id"/>
  <id property="id" column="order_id"/>
  <result property="orderNumber" column="order_number"/>
  <collection property="lines"
              ofType="com.example.compare.OrderLineView"
              column="{tenantId=tenant_id,orderId=order_id}"
              select="com.example.compare.ComparisonMapper.findLines"
              fetchType="eager"/>
</resultMap>

<select id="findPageNested"
        resultMap="nestedOrderResult"
        useCache="false">
  SELECT tenant_id, id AS order_id, order_number
  FROM purchase_order
  WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
  ORDER BY id
  LIMIT #{limit,jdbcType=INTEGER}
</select>

<select id="findLines"
        resultMap="lineResult"
        useCache="false">
  SELECT id AS line_id, product_name, quantity
  FROM order_line
  WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
    AND order_id = #{orderId,jdbcType=BIGINT}
  ORDER BY id
</select>
```

`column="{tenantId=tenant_id,orderId=order_id}"` tạo tham số ghép cho nested query. Các tên bên trái là property của đối tượng tham số; tên bên phải là cột trong kết quả truy vấn gốc.

`fetchType="eager"` buộc phép so sánh tải collection theo mapping này thay vì để phần công việc nằm ngoài timer. Nó không biến nested select thành JOIN.

Với `P` đơn có khóa khác nhau, session mới cho mỗi lượt và không có cache dùng lại kết quả giữa lượt, kỳ vọng thông thường là:

```text
1 SQL trang gốc + P SQL dòng hàng
```

Ngay cả đơn có 0 dòng vẫn có thể cần query để biết collection rỗng. Khi `P = 0`, chỉ có SQL trang gốc.

## 5. Phương án B: JOIN sau khi lấy trang gốc

```xml
<resultMap id="joinedOrderResult"
           type="com.example.compare.OrderView"
           autoMapping="false">
  <id property="tenantId" column="tenant_id"/>
  <id property="id" column="order_id"/>
  <result property="orderNumber" column="order_number"/>
  <collection property="lines"
              ofType="com.example.compare.OrderLineView"
              notNullColumn="line_id">
    <id property="id" column="line_id"/>
    <result property="productName" column="product_name"/>
    <result property="quantity" column="quantity"/>
  </collection>
</resultMap>

<select id="findPageJoined"
        resultMap="joinedOrderResult"
        useCache="false"
        resultOrdered="true">
  SELECT o.tenant_id,
         o.id AS order_id,
         o.order_number,
         l.id AS line_id,
         l.product_name,
         l.quantity
  FROM (
    SELECT tenant_id, id, order_number
    FROM purchase_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  ) o
  LEFT JOIN order_line l
    ON l.tenant_id = o.tenant_id
   AND l.order_id = o.id
  ORDER BY o.id, l.id
</select>
```

Trang gốc được chọn trong truy vấn con trước JOIN. Nếu đặt LIMIT trực tiếp lên các hàng JOIN, có thể chỉ lấy một phần collection hoặc ít đối tượng gốc hơn mong muốn.

Hai `<id>` ở đối tượng gốc mô tả danh tính theo tenant/id. `<id>` bên collection giúp nhận diện dòng hàng trong mapping. `notNullColumn="line_id"` tránh tạo đối tượng dòng hàng từ phần null của LEFT JOIN khi đơn không có dòng.

`resultOrdered="true"` là cam kết với MyBatis rằng các hàng của mỗi đối tượng gốc được nhóm liên tiếp. `ORDER BY o.id, l.id` trong phạm vi một tenant đáp ứng cách nhóm của bài. Không giữ cam kết này nếu sau đó đổi thứ tự khiến các hàng cùng đơn bị xen kẽ.

Kỳ vọng là một SQL cho cả trang. Nhưng số hàng SQL không phải số `OrderView` cuối cùng.

## 6. Dự đoán số hàng trước khi đo

Gọi `k_i` là số dòng của đơn thứ `i` trong trang.

Với nested select:

```text
Số hàng đọc tổng cộng ≈ P + tổng(k_i)
Số SQL thông thường = 1 + P
```

Với LEFT JOIN:

```text
Số hàng đọc = tổng(max(1, k_i))
Số SQL = 1
```

Các công thức mô tả các result set của hai phương án trong bài, chưa tính truy vấn kiểm tra hoặc tầng khác.

Ví dụ 50 đơn, mỗi đơn 5 dòng:

| Phương án | SQL | Hàng kết quả đọc |
| --- | ---: | ---: |
| Nested select | 51 | 50 + 250 = 300 |
| JOIN | 1 | 250 |

JOIN có ít hàng hơn trong ví dụ nhưng lặp `tenant_id`, `order_id`, `order_number` cho từng dòng. Số byte có thể khác đáng kể dù số hàng không lớn.

Nếu đơn có 0 dòng, LEFT JOIN vẫn tạo một hàng cho đơn đó. Nếu tất cả đơn chỉ có một dòng, mức lặp dữ liệu gốc thấp hơn trường hợp mỗi đơn có nhiều dòng.

Không dùng bảng dự đoán làm kết quả benchmark. Nó là giả thuyết cần đối chiếu bộ đếm và dữ liệu thực tế.

## 7. Kiểm tra kết quả tương đương trước khi đo tốc độ

Với từng cấu hình dữ liệu, khẳng định:

- Hai phương án trả cùng danh sách id đơn theo đúng thứ tự.
- Mỗi đơn có cùng tenant và order number.
- Collection có cùng id, product name và quantity theo thứ tự đã quy định.
- Đơn không có dòng vẫn xuất hiện với collection rỗng.
- Không có đơn hoặc dòng thuộc tenant khác.
- Trang cuối và trang rỗng hoạt động đúng.

Có thể so sánh một biểu diễn chuẩn hóa của đồ thị theo trường. Không dựa vào `equals()` mặc định của POJO vì đó thường là so tham chiếu.

Một checksum ổn định giúp kiểm tra nhanh dữ liệu ở nhiều lượt, nhưng các test tính đúng ban đầu vẫn cần kiểm tra cấu trúc và trường quan trọng để không che một lỗi mapping bằng checksum thiết kế thiếu.

Phương án nhanh vì thiếu collection hoặc cắt bớt hàng không phải một kết quả tối ưu hợp lệ.

## 8. Đặt ranh giới đo bao trùm dữ liệu đầy đủ

Một lượt đo phải kết thúc khi đồ thị cần dùng đã được tạo đầy đủ, với cùng phạm vi tài nguyên.

Pseudo-code Java:

```java
long started = System.nanoTime();
List<OrderView> orders;

try (SqlSession session = sqlSessionFactory.openSession(ExecutorType.SIMPLE)) {
    ComparisonMapper mapper = session.getMapper(ComparisonMapper.class);
    orders = joined
        ? mapper.findPageJoined(tenantId, pageSize)
        : mapper.findPageNested(tenantId, pageSize);
}

long elapsedNanos = System.nanoTime() - started;
verifyAndConsume(orders);
```

`verifyAndConsume` là code của bộ thử để xác nhận/tiêu thụ kết quả. Nó không được phát sinh truy vấn mới; hai mapping ở trên đã chọn tải đầy đủ. Nếu muốn tính cả chuyển DTO hoặc xử lý tiếp, đưa đúng công việc đó vào timer của cả hai phương án.

Ví dụ đo gồm mở/đóng session, nhưng thời điểm lấy connection còn phụ thuộc datasource/giao dịch. Có thể đo thêm thời gian query riêng, miễn là dùng cùng định nghĩa và báo ranh giới rõ.

Không lưu mọi danh sách `orders` của mọi lượt vào một collection kết quả benchmark. Điều đó tự giữ lại tất cả đồ thị và làm phép đo bộ nhớ lệch. Lưu số đo/checksum cần thiết rồi bỏ tham chiếu theo cùng cách giữa các lượt.

## 9. Đếm SQL tại điểm không bỏ sót nested query

Đếm method mapper ở service sẽ chỉ thấy một lời gọi gốc của mỗi phương án, vì nested select không cần đi qua method Java của service.

Cũng không giả định một interceptor chặn một overload `Executor.query` sẽ thấy mọi query nội bộ. Lời gọi nội bộ và các lớp proxy/cache có thể làm điểm chặn không phản ánh đầy đủ số SQL JDBC.

Để đếm thực thi thực tế, chọn cơ chế quan sát tại JDBC/datasource hoặc công cụ database phù hợp môi trường thử. Kiểm tra nó đếm sự kiện execute, không đếm mọi dòng log prepare/parameter/total như các query riêng.

Trong workload này cần phân biệt:

```text
mapper call count
MyBatis query invocation count
JDBC statement execution count
network exchange count
```

Chúng không luôn bằng nhau. Một câu SQL có thể cần nhiều đợt fetch, nên “JOIN một query” không tự có nghĩa đúng một trao đổi mạng.

## 10. Đo bộ nhớ: allocation, đỉnh và giữ lại

Ba đại lượng có ý nghĩa khác nhau:

| Đại lượng | Cho biết |
| --- | --- |
| Tổng allocation | Bao nhiêu dữ liệu/đối tượng được cấp phát trong quá trình |
| Bộ nhớ đỉnh | Mức sử dụng cao nhất ở giai đoạn đang quan sát |
| Đồ thị giữ lại sau hoàn tất | Dữ liệu còn sống vì kết quả vẫn được tham chiếu |

Nếu hai phương án tạo đúng cùng một đồ thị DTO, phần dữ liệu kết quả giữ lại có thể gần nhau. Không kết luận JOIN chắc chắn giữ nhiều đối tượng hơn chỉ vì hàng SQL bị lặp; MyBatis đang gom các hàng theo result map.

Nhưng các cấu trúc tạm, driver buffer, metadata ánh xạ và chi phí gom đối tượng có thể khác. Nested select cũng có statement/result set, tham số và dữ liệu trung gian riêng.

Dùng profiler hoặc công cụ JVM như JFR trong cấu hình phù hợp để quan sát allocation/GC và các loại đối tượng đáng kể. Một phép trừ `heapUsedAfter - heapUsedBefore` đơn lẻ dễ bị GC và đối tượng từ tác vụ khác làm nhiễu.

Không gọi `System.gc()` giữa các đoạn trong timer rồi xem đó là hành vi production. Nếu cần phép đo retained heap chuyên biệt, thiết kế một lượt riêng và mô tả rõ phương pháp.

RSS của tiến trình không đồng nghĩa heap Java. Nó còn có thể gồm native memory, thread stack, code và các vùng khác; không đổi tên RSS thành “bộ nhớ resultMap”.

## 11. Giữ cache và môi trường nhất quán

Trong mapper bài thực hành, `useCache="false"` tránh đọc cache cấp hai cho các statement đó. Mỗi lượt mở session mới giúp không dùng lại local cache từ lượt trước.

Điều này không tắt cache dữ liệu/kế hoạch ở database hoặc cache của driver/pool. Cần ghi rõ warm-up và trạng thái môi trường, không nói chung rằng “mọi cache đã tắt”.

Dùng cùng:

- Executor type, driver và datasource/pool.
- Schema, index và thống kê.
- Dữ liệu không thay đổi trong lúc so sánh tính đúng.
- Mức tải đồng thời và cấu hình mạng.
- Logging: không để một phương án TRACE từng hàng còn phương án kia không ghi.

Có thể chạy luân phiên A/B để giảm ảnh hưởng thứ tự, sau warm-up phù hợp. Không chỉ chạy A khi cache lạnh rồi B khi cache nóng và gán toàn bộ khác biệt cho chiến lược mapper.

Đối với dữ liệu đang thay đổi, một SQL JOIN và nhiều SQL nested còn có thể có góc nhìn dữ liệu khác nhau theo mức cô lập. Bộ thử hiệu năng ban đầu nên dùng dữ liệu ổn định; nếu use case cần đánh giá nhất quán, tạo kịch bản cạnh tranh riêng.

## 12. Mẫu bảng ghi kết quả

Không điền số đo giả vào kết luận. Dùng bảng sau cho kết quả thực nghiệm:

| Dataset | P | Phân bố dòng | Cách | JDBC SQL | Hàng đọc | p50/p95 | Allocation | Bộ nhớ đỉnh |
| --- | ---: | --- | --- | ---: | ---: | --- | --- | --- |
| Bộ A | 50 | 5/đơn | Nested | đo | đo | đo | đo | đo |
| Bộ A | 50 | 5/đơn | JOIN | đo | đo | đo | đo | đo |
| Bộ B | 50 | Lệch | Nested | đo | đo | đo | đo | đo |
| Bộ B | 50 | Lệch | JOIN | đo | đo | đo | đo | đo |

Ghi thêm số mẫu, thời lượng, throughput, tỷ lệ lỗi, tải đồng thời và môi trường. Nếu không đo được byte truyền hoặc hàng JDBC đáng tin cậy, để trống và nêu giới hạn thay vì suy từ `orders.size()`.

Không cộng p95 từng nested query để tính p95 toàn lượt. Cần tính phân phối trực tiếp trên các lượt hoàn tất tương ứng.

## 13. Cách giải thích các kiểu kết quả

### JOIN nhanh hơn rõ khi quan hệ nhỏ

Giả thuyết hợp lý là giảm round trip và overhead statement đem lại lợi ích lớn hơn chi phí gom hàng. Kiểm tra số SQL, lượng dữ liệu và thời gian database để xác nhận.

### JOIN giảm SQL nhưng bộ nhớ đỉnh hoặc CPU tăng

Kiểm tra driver buffer, lượng dữ liệu lặp, cấu trúc resultMap và chi phí nhận diện/gom đối tượng. Không kết luận từ số query đơn thuần.

### Nested select chậm hơn nhiều khi trang tăng

Đối chiếu số query với `P`; nếu tăng theo trang và từng query không nặng, round trip/overhead có thể đang đóng góp lớn. Lazy loading không giúp use case vẫn cần mọi collection.

### Hai cách gần nhau trên dữ liệu nhỏ

Overhead cố định, cache và độ nhiễu có thể chiếm ưu thế. Kết luận chỉ áp dụng cho vùng workload đã thử, không suy ra trang lớn hoặc mạng khác cũng như vậy.

### JOIN trả ít đối tượng hoặc thiếu dòng

Ưu tiên lỗi tính đúng: LIMIT sai vị trí, `<id>` thiếu, alias nhầm hoặc mapping LEFT JOIN sai. Chưa dùng số đo đó để chọn chiến lược.

## 14. Mở rộng: dùng kết quả để chọn thiết kế

Nếu nested select có N+1 rõ nhưng JOIN lặp dữ liệu nhiều, phương án tiếp theo có thể là:

```text
1 query lấy trang đơn
1 hoặc vài query lấy dòng hàng theo tập id của trang
ghép collection trong Java
```

Đây là chiến lược khác cần đo, không phải một biến thể được phép trộn vào số đo A/B đang chạy. Nó có thêm yêu cầu về collection rỗng, chia nhóm tham số và tính nhất quán giữa các query.

Nếu màn hình chỉ cần số dòng hoặc tổng tiền, có thể chọn projection/tổng hợp theo tập thay vì tải collection. Hợp đồng dữ liệu thay đổi cần được nêu rõ khi so sánh.

Không mở rộng một JOIN thành nhiều collection chỉ để giữ số SQL bằng một. Quan hệ nhiều-nhiều giữa các nhánh có thể nhân số hàng mạnh hơn bài một collection này.

## 15. Điều kiện hoàn thành

1. Hai phương án trả cùng đồ thị, thứ tự và phạm vi tenant.
2. Trang gốc được giới hạn đúng trước khi JOIN collection.
3. Số SQL thực tế được đo tại điểm quan sát không bỏ sót nested select.
4. Số hàng và dữ liệu lặp được phân biệt với số đối tượng Java.
5. Allocation, bộ nhớ đỉnh và retained graph được mô tả đúng phương pháp.
6. Warm-up, cache, logging và môi trường được giữ tương đương.
7. Kết luận chỉ áp dụng cho các phân bố và mức tải đã kiểm chứng.

Kết quả tốt của bài không nhất thiết là một phương án thắng trong mọi trường hợp. Đó là khả năng giải thích tại sao số query, lượng dữ liệu và bộ nhớ thay đổi, rồi chọn cách lấy dữ liệu phù hợp với use case MyBatis cụ thể.