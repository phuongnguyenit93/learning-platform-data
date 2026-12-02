# Quản lý SQL phức tạp mà vẫn kiểm tra được kế hoạch thực thi

SQL phức tạp không nhất thiết là SQL khó bảo trì. Một truy vấn nhiều điều kiện, CTE và phép tổng hợp vẫn có thể dễ kiểm tra nếu được tổ chức theo các bước dữ liệu rõ ràng, có hợp đồng đầu vào/đầu ra và có cách lấy đúng SQL cùng kiểu tham số mà ứng dụng thực sự sử dụng.

Trong MyBatis, thách thức là câu SQL nhìn thấy trong XML chưa chắc là câu SQL cuối: các thẻ động chọn nhánh khác nhau, `foreach` tạo số lượng placeholder khác nhau và plugin có thể tiếp tục biến đổi SQL. Muốn kiểm tra kế hoạch thực thi, phải nối được mã nguồn mapper với câu lệnh ở ranh giới JDBC/database.

Bài này trình bày cách tổ chức truy vấn phức tạp, chuẩn bị tình huống phân tích plan và đọc kết quả mà vẫn giữ đúng ngữ nghĩa dữ liệu. Các ví dụ `EXPLAIN`, CTE và phân trang trong bài dùng PostgreSQL; database khác có công cụ, cú pháp và cách diễn giải riêng.

## 1. Giữ ba hợp đồng riêng nhưng liên kết với nhau

| Hợp đồng | Nội dung |
|---|---|
| Hợp đồng nghiệp vụ | Trả những hàng nào, mỗi hàng đại diện điều gì, phạm vi tenant/quyền nào? |
| Hợp đồng MyBatis | Tham số có tên và kiểu gì, SQL động có nhánh nào, kết quả ánh xạ ra sao? |
| Hợp đồng thực thi | Database nhận SQL/kiểu bind nào, xử lý bao nhiêu dữ liệu và dùng tài nguyên gì? |

Ví dụ, báo cáo “tổng giá trị đơn đã thanh toán theo khách trong một khoảng thời gian” cần làm rõ:

- Khoảng thời gian áp dụng cho thời điểm tạo đơn hay thời điểm thanh toán?
- Tổng là giá trị nào được lưu trên đơn, có phản ánh hoàn tiền không?
- Một dòng báo cáo đại diện một khách hàng.
- Chỉ tính đơn của tenant được phép.
- Bộ lọc sản phẩm nghĩa là đơn có ít nhất một sản phẩm phù hợp hay chỉ cộng giá trị của các dòng sản phẩm phù hợp?

Nếu chưa trả lời được những câu đó, tối ưu plan có thể chỉ làm nhanh hơn một truy vấn đang sai nghĩa.

## 2. Đặt SQL ở nơi có thể đọc và chạy độc lập về mặt tư duy

Với truy vấn dài, XML mapper thường giúp nhìn trọn SELECT, JOIN, điều kiện, nhóm và thứ tự. Không cần chia truy vấn thành nhiều chuỗi Java được nối ở nhiều lớp chỉ để tránh một file XML dài.

Một đơn vị tổ chức có thể gồm:

```text
report/
  CustomerOrderReportCriteria
  CustomerOrderSummary
  CustomerOrderReportService
  CustomerOrderReportMapper
  CustomerOrderReportMapper.xml
```

Nên tìm được từ mapper method tới statement ID, từ statement ID tới result map và từ result map tới DTO đầu ra mà không phải lần theo một chuỗi helper quá dài.

Tên CTE và fragment nên mô tả tập dữ liệu hoặc giai đoạn xử lý, chẳng hạn `filtered_orders` và `customer_totals`. Tên `temp1`, `data2`, `commonSql` không giúp giải thích nghĩa hoặc vị trí phát sinh chi phí.

Không phải mỗi SELECT cần một file riêng. Ranh giới hợp lý là một nhóm use case hoặc báo cáo có hợp đồng và dữ liệu liên quan.

## 3. Ví dụ: báo cáo tổng theo khách hàng

Giả sử cần:

```text
Một dòng = một khách hàng.
Chỉ lấy đơn trạng thái PAID thuộc tenant hiện tại.
Lọc thời điểm tạo đơn theo khoảng [fromTime, toTime).
Nếu có productIds, chỉ lấy các đơn có ít nhất một item thuộc tập đó.
Cộng toàn bộ total_amount của những đơn đã chọn.
Trả các khách có tổng đạt minTotalAmount.
Sắp xếp tổng giảm dần, dùng customerId để phá hòa.
```

Ở đây `total_amount` là giá trị đơn theo mô hình dữ liệu ví dụ. Nó không tự tương đương doanh thu thực thu hay giá trị sau mọi điều chỉnh. Nếu nghiệp vụ cần một đại lượng khác, phải đổi nguồn và công thức tương ứng.

Một projection với Java 17 trở lên có thể là:

```java
public record CustomerOrderSummary(
    Long customerId,
    String customerName,
    Long paidOrderCount,
    java.math.BigDecimal totalOrderAmount,
    java.time.LocalDateTime lastOrderCreatedAt
) {
}
```

Ví dụ giả định kiểu thời gian SQL và quy ước ứng dụng phù hợp với `LocalDateTime`. Quy tắc múi giờ cần được xác định riêng, không suy từ tên kiểu Java.

## 4. Chia truy vấn theo các tập dữ liệu có nghĩa

Ví dụ XML sau chia thành hai bước: chọn đơn phù hợp, sau đó tổng hợp theo khách:

```xml
<sql id="customerOrderSummarySql">
  WITH filtered_orders AS (
    SELECT
      o.tenant_id,
      o.id,
      o.customer_id,
      o.total_amount,
      o.created_at
    FROM purchase_order o
    WHERE o.tenant_id = #{tenantId}
      AND o.status = 'PAID'
      AND o.created_at &gt;= #{fromTime}
      AND o.created_at &lt; #{toTime}
      <if test="productIds != null and productIds.size() > 0">
        AND EXISTS (
          SELECT 1
          FROM order_item i
          WHERE i.tenant_id = o.tenant_id
            AND i.order_id = o.id
            AND i.product_id IN
            <foreach collection="productIds"
                     item="productId"
                     open="(" separator="," close=")">
              #{productId}
            </foreach>
        )
      </if>
  ),
  customer_totals AS (
    SELECT
      tenant_id,
      customer_id,
      COUNT(*) AS paid_order_count,
      SUM(total_amount) AS total_order_amount,
      MAX(created_at) AS last_order_created_at
    FROM filtered_orders
    GROUP BY tenant_id, customer_id
  )
  SELECT
    c.id AS customer_id,
    c.display_name AS customer_name,
    t.paid_order_count,
    t.total_order_amount,
    t.last_order_created_at
  FROM customer_totals t
  JOIN customer c
    ON c.tenant_id = t.tenant_id
   AND c.id = t.customer_id
  WHERE t.total_order_amount &gt;= #{minTotalAmount}
  ORDER BY t.total_order_amount DESC, c.id ASC
  LIMIT #{limit}
</sql>

<select id="findCustomerOrderSummary"
        resultMap="customerOrderSummaryMap">
  <include refid="customerOrderSummarySql"/>
</select>
```

Một số quyết định đáng chú ý:

- `EXISTS` dùng để lọc đơn theo sự tồn tại của item, nên không nhân hàng đơn trước khi cộng tiền.
- Khoảng thời gian nửa mở dùng `>= fromTime` và `< toTime`; không cần áp hàm lấy ngày lên cột trong ví dụ này.
- Tenant có trong điều kiện lọc và các khóa join liên quan.
- Tổng hợp diễn ra trước khi join tên khách.
- `LIMIT` áp dụng cho kết quả khách hàng sau tổng hợp, không giới hạn số đơn đầu vào.

Cần giả định và kiểm chứng tính duy nhất của khách theo `(tenant_id, id)`. Nếu join cuối không còn một-một, kết quả vẫn có thể bị nhân dòng.

Trong ví dụ này, `productIds` null hoặc rỗng nghĩa là không lọc sản phẩm. Đó phải là quyết định API rõ ràng. Không áp dụng cùng quy tắc “rỗng thì bỏ điều kiện” cho một tập ID biểu diễn quyền truy cập nếu rỗng phải có nghĩa không được thấy dữ liệu nào.

## 5. Result map là một phần của hợp đồng truy vấn

Có thể khai báo constructor mapping tường minh:

```xml
<resultMap id="customerOrderSummaryMap"
           type="example.report.CustomerOrderSummary"
           autoMapping="false">
  <constructor>
    <idArg column="customer_id" javaType="java.lang.Long"/>
    <arg column="customer_name" javaType="java.lang.String"/>
    <arg column="paid_order_count" javaType="java.lang.Long"/>
    <arg column="total_order_amount" javaType="java.math.BigDecimal"/>
    <arg column="last_order_created_at"
         javaType="java.time.LocalDateTime"/>
  </constructor>
</resultMap>
```

SQL chạy nhanh nhưng mapping sai kiểu hoặc mất dữ liệu vẫn là một lỗi. Chẳng hạn count lớn cần kiểu đủ miền giá trị; tiền thập phân không nên bị chuyển sang kiểu dấu phẩy động ngoài chủ đích.

Đặt alias ổn định cho những biểu thức và cột trùng tên. Khi refactor SQL, kiểm tra lại cả số hàng, ý nghĩa giá trị và mapping, không chỉ xem truy vấn còn chạy được không.

## 6. Fragment giúp tái sử dụng nhưng không nên che cấu trúc

`<sql>` và `<include>` hữu ích để chia sẻ một đơn vị SQL có nghĩa, như danh sách cột ổn định hoặc một tập điều kiện dùng chung.

Tuy nhiên, quá nhiều fragment nhỏ có thể làm câu SQL chỉ nhìn thấy sau khi ghép:

```text
SELECT nằm ở fragment A
FROM nằm ở fragment B
alias tạo ở fragment C
điều kiện phụ thuộc alias đó nằm ở fragment D
```

Người đọc sẽ khó biết join nào làm tăng số hàng hoặc một điều kiện đang áp dụng trước hay sau tổng hợp.

Một fragment nên có hợp đồng ngắn gọn:

- Cần những alias nào tồn tại?
- Dùng những tham số nào?
- Nó chứa cả `WHERE`, hay chỉ một điều kiện bắt đầu bằng `AND`?
- Có tạo placeholder hoặc alias mới không?
- Có dùng được trong count hay chỉ trong query dữ liệu?

Fragment dùng chung không phải lý do để ghép các truy vấn khác nghĩa vào một statement có hàng chục cờ. Khi hình dạng hoặc ngữ nghĩa khác rõ, một query riêng thường dễ kiểm tra hơn.

## 7. CTE là công cụ diễn đạt, không phải cam kết tối ưu

CTE giúp đặt tên cho các tập dữ liệu trung gian. Nhưng không thể kết luận “tách thành CTE sẽ nhanh hơn” hoặc “mọi CTE đều tạo bảng tạm”.

Cách database inline, materialize hoặc tối ưu CTE phụ thuộc hệ quản trị, phiên bản, cấu trúc query và những tùy chọn liên quan. Phải đọc plan của môi trường đang dùng.

Tương tự, đổi subquery thành JOIN hoặc JOIN thành EXISTS không tự bảo đảm cải thiện. Trước hết cần giữ đúng nghĩa, sau đó đo các trường hợp dữ liệu đại diện.

Một truy vấn tổng hợp có `LIMIT 20` ở cuối vẫn có thể phải đọc và tổng hợp rất nhiều đơn để biết 20 khách lớn nhất. Đừng dùng kích thước kết quả nhỏ làm đại diện cho lượng công việc đầu vào.

## 8. Phân biệt ba dạng SQL cần quan sát

```text
SQL nguồn trong XML/annotation
  -> SQL sau khi chọn nhánh động và tạo placeholder
  -> SQL cuối cùng tại JDBC sau những biến đổi liên quan
```

Ví dụ, một `foreach` ba phần tử tạo ba placeholder. Một plugin phân trang có thể thêm `LIMIT`, hoặc plugin tenant có thể thêm điều kiện sau khi MyBatis tạo `BoundSql` ban đầu.

Khi ghi nhận một tình huống chậm, nên biết:

| Thông tin | Lý do |
|---|---|
| Statement ID | Nối số đo với mapper và use case |
| SQL cuối và nhánh động | Phân biệt các hình dạng truy vấn |
| Số lượng và kiểu tham số | Ảnh hưởng binding, chọn plan và lỗi chuyển kiểu |
| Giá trị đại diện hoặc đặc điểm phân bố | Tham số hiếm/phổ biến có thể cần plan khác |
| Vendor/driver/cấu hình liên quan | Cùng SQL có thể được xử lý khác |
| Số hàng trả và thời gian ở từng tầng | Tách database với truyền dữ liệu và mapping |

Không log toàn bộ dữ liệu nhạy cảm chỉ để tiện chẩn đoán. Có thể ghi statement ID, loại nhánh, kích thước danh sách, khoảng thời gian và mẫu tham số đã được kiểm soát trong môi trường phân tích.

## 9. Dùng BoundSql để kiểm tra SQL động đã được dựng

Trong một kiểm thử hoặc công cụ chẩn đoán nội bộ, có thể lấy SQL sau bước tạo `BoundSql`:

```java
Configuration configuration = sqlSessionFactory.getConfiguration();
MappedStatement statement = configuration.getMappedStatement(
    "example.report.CustomerOrderReportMapper.findCustomerOrderSummary"
);

// parameters phải khớp tên và kiểu mà mapper/XML mong đợi.
BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings = boundSql.getParameterMappings();

System.out.println(sql);
for (ParameterMapping mapping : mappings) {
    System.out.println(
        mapping.getProperty()
        + " | javaType=" + mapping.getJavaType().getName()
        + " | jdbcType=" + mapping.getJdbcType()
        + " | handler=" + mapping.getTypeHandler().getClass().getName()
    );
}
```

Đoạn này phục vụ quan sát SQL và metadata, không phải một triển khai tự bind mọi tham số.

Những điểm cần nhớ:

- `parameters` phải phù hợp cách đặt tên bằng `@Param`, đối tượng criteria hoặc cấu trúc mapper thực tế.
- `foreach` và `bind` có thể tạo additional parameters trong `BoundSql`; chúng không nhất thiết là field trực tiếp trên đối tượng tham số gốc.
- Một tham số null cần kiểu/TypeHandler phù hợp; chỉ nhìn giá trị không đủ tái hiện binding.
- `MappedStatement.getBoundSql(...)` không tự chứng minh đây là SQL cuối sau mọi plugin biến đổi.

Nếu ứng dụng có plugin thay SQL, cần quan sát ở giai đoạn sau những phép thay đổi đó, hoặc tại ranh giới JDBC phù hợp. Một hook nằm trước plugin biến đổi vẫn có thể ghi SQL chưa phải SQL thực thi.

## 10. Không tái tạo câu SQL bằng thay dấu hỏi tùy tiện

Log MyBatis thường tách SQL có `?` và thông tin tham số. Nối chúng thành một chuỗi literal có thể làm mất:

- Kiểu JDBC và TypeHandler thực tế.
- Cách biểu diễn `NULL`, thời gian, Unicode, JSON hoặc dữ liệu nhị phân.
- Thứ tự và giá trị additional parameters.
- Ngữ nghĩa của dấu `?` nằm trong literal hoặc toán tử SQL của vendor.

Một script thay lần lượt mọi dấu hỏi bằng chuỗi có dấu nháy không phải cơ chế tái hiện đáng tin cậy.

Để phân tích, ưu tiên giữ SQL có placeholder cùng cơ chế bind và kiểu tham số tương ứng, hoặc dùng công cụ database quan sát statement thực tế. Khi buộc phải tạo script literal cho một môi trường thử nghiệm, cần chuyển đổi theo kiểu một cách có kiểm soát và thừa nhận rằng plan của literal có thể khác prepared statement trong ứng dụng.

## 11. EXPLAIN ước lượng và EXPLAIN ANALYZE trả lời khác nhau

Với PostgreSQL, có thể bắt đầu bằng:

```sql
EXPLAIN (FORMAT TEXT)
SELECT ...;
```

Kết quả mô tả plan và các ước lượng của optimizer. Nó hữu ích để xem dự kiến scan, join, sort và số hàng, nhưng không chứng minh thời gian thực tế.

Để có thông tin thực thi:

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT ...;
```

`ANALYZE` thực sự chạy statement để thu số liệu. Nó có thể đọc nhiều dữ liệu, giữ khóa hoặc gọi hàm có side effect. Với câu lệnh ghi, nó có thể thực hiện tác động ghi; không dùng tiền tố này như một thao tác chỉ xem vô hại.

Ngay cả một giao dịch được rollback cũng không phải bảo đảm mọi tác động ra bên ngoài đều được đảo ngược, chẳng hạn side effect từ một cơ chế ngoài transaction database. Chọn môi trường và dữ liệu thử nghiệm phù hợp với câu lệnh đang phân tích.

Không thêm `EXPLAIN ANALYZE` vào đường request sản xuất như một phần xử lý thường xuyên. Đây là công cụ phân tích có chủ đích, cần tách khỏi luồng phục vụ người dùng.

## 12. Tạo mapper chẩn đoán trong môi trường kiểm thử

Với query không bị plugin biến đổi theo cách đặc biệt, có thể tái sử dụng fragment để tạo một đường chẩn đoán ở cấu hình kiểm thử:

```xml
<select id="explainCustomerOrderSummary"
        resultType="string"
        useCache="false">
  EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
  <include refid="customerOrderSummarySql"/>
</select>
```

Phương thức mapper tương ứng trả `List<String>` để đọc các dòng plan. Nó cần nhận cùng cấu trúc tham số như query dữ liệu.

Cách này có lợi là SQL động và TypeHandler vẫn đi qua cơ chế MyBatis. Tuy nhiên, có các giới hạn:

- Statement ID khác có thể làm bộ lọc plugin áp dụng khác.
- SQL bắt đầu bằng `EXPLAIN` có thể được plugin phân tích/biến đổi khác SQL gốc.
- Đường prepared statement cho câu EXPLAIN có thể không tái hiện mọi quyết định plan cache của statement ứng dụng.
- Local cache và các cơ chế đo khác cần được kiểm soát để mỗi lượt phân tích thật sự đi xuống database như mong muốn.

Vì vậy, đây là công cụ cho phạm vi đã xác định, không phải bằng chứng tự động rằng mọi ứng dụng có plugin đều đang được đo đúng. Nếu nghi ngờ plan thực tế của ứng dụng khác, dùng khả năng quan sát phía database hoặc instrumentation thích hợp ở JDBC để nối được SQL, bind và đường thực thi thật.

Không công khai mapper chẩn đoán thành API cho client tự gửi tham số hoặc SQL.

## 13. Đọc plan theo luồng số hàng

Bắt đầu bằng các câu hỏi:

1. Database đọc những bảng/index nào?
2. Điều kiện nào được dùng để định vị dữ liệu, điều kiện nào chỉ lọc sau khi đọc?
3. Số hàng ước lượng và thực tế lệch ở đâu?
4. Join có nhân số hàng ngoài dự kiến không?
5. Sort hoặc aggregate xử lý bao nhiêu hàng và có tràn ra dữ liệu tạm không?
6. Có node bị thực hiện lặp rất nhiều lần không?

Ví dụ một đoạn plan minh họa, đã rút gọn và không đại diện một phép đo cụ thể:

```text
Nested Loop
  -> Index Scan on purchase_order
       estimated rows: 100
       actual rows: 40000
  -> Index Scan on order_item
       actual rows: 3
       loops: 40000
```

Điểm đáng chú ý không chỉ là có `Index Scan`. Tập đầu ra của nhánh đơn lớn hơn ước lượng nhiều, khiến nhánh trong bị lặp nhiều lần. Cần kiểm tra phân bố dữ liệu, điều kiện lọc, thống kê và lựa chọn join.

Trong plan PostgreSQL, nhiều giá trị `actual rows` và thời gian được trình bày theo một lần lặp khi `loops` lớn hơn 1. Tích `rows × loops` có thể giúp ước lượng lượng công việc, nhưng cần chú ý làm tròn và thông tin worker khi có thực thi song song.

Không cộng thời gian của mọi node để ra tổng: thời gian node cha thường bao gồm công việc các node con. Đọc cấu trúc cây và chỉ số của từng giai đoạn thay vì cộng toàn bộ số trên màn hình.

## 14. Index scan không luôn tốt, sequential scan không luôn xấu

Sequential scan có thể phù hợp khi bảng nhỏ hoặc query cần phần lớn bảng. Một index scan có thể kém hiệu quả nếu phải truy cập rất nhiều hàng rải rác.

Một số dấu hiệu cần xem cùng nhau:

| Dấu hiệu | Câu hỏi tiếp theo |
|---|---|
| Rất nhiều hàng bị loại sau scan | Điều kiện có thể được dùng để định vị sớm hơn không? |
| Ước lượng lệch lớn với thực tế | Thống kê, phân bố hoặc tương quan cột có được phản ánh đủ không? |
| Nested loop lặp rất nhiều | Đầu vào có lớn hơn dự kiến, index nhánh trong có phù hợp không? |
| Sort/aggregate dùng dữ liệu tạm lớn | Tập đầu vào, khóa nhóm hoặc ngân sách tài nguyên có phù hợp không? |
| Nhiều lần đọc/buffer access | Query đang đọc bao nhiêu trang để tạo bao nhiêu kết quả? |
| LIMIT nhỏ nhưng công việc lớn | Có phải tổng hợp/sort phải xử lý tập lớn trước LIMIT không? |

Trong `BUFFERS`, shared hit nghĩa là trang có sẵn ở buffer liên quan, không có nghĩa truy cập đó miễn phí. Shared read cũng không tự chứng minh mọi byte đều được đọc từ thiết bị lưu trữ vật lý vì còn có các tầng cache của hệ điều hành.

Các chỉ số là bằng chứng để đặt câu hỏi tiếp theo, không phải quy tắc “nhìn một node là biết phải thêm index”.

## 15. Phân tích index theo mẫu lọc và join thực tế

Với ví dụ báo cáo, những hướng cần đánh giá có thể gồm:

```text
purchase_order:
  tenant_id, status, created_at

order_item:
  tenant_id, order_id, product_id

customer:
  khóa duy nhất phù hợp cho tenant_id, id
```

Đây chỉ là các nhóm cột cần xem xét, không phải bộ index tối ưu mặc định.

Nếu `productId` rất chọn lọc và database chọn bắt đầu từ items, một thứ tự index khác có thể phù hợp hơn. Nếu hầu hết đơn đều PAID, độ chọn lọc của status khác với một hệ thống chỉ có ít đơn PAID.

Cần tính cả chi phí index đối với thao tác ghi, dung lượng và cập nhật thống kê. Không thêm nhiều index chỉ để mọi tổ hợp filter đều có một index trông giống câu SQL.

Cách viết điều kiện cũng quan trọng. Ví dụ áp hàm hoặc ép kiểu lên cột có thể làm một index thông thường không được dùng theo cách mong đợi. Nhưng đổi cách viết phải giữ đúng nghĩa ngày giờ, null và kiểu dữ liệu, không chỉ nhằm làm plan xuất hiện tên index.

## 16. Tham số khác nhau có thể cần kế hoạch khác nhau

Một plan chạy tốt với tenant nhỏ chưa chứng minh tốt với tenant có hàng triệu đơn. Một khoảng ngày hẹp khác khoảng cả năm; một sản phẩm hiếm khác một sản phẩm có mặt ở hầu hết đơn.

Chuẩn bị bộ tình huống đại diện:

| Trục | Ví dụ tình huống |
|---|---|
| Tenant | Nhỏ, lớn, phân bố lệch |
| Khoảng thời gian | Hẹp, rộng, không có dữ liệu |
| Sản phẩm | Không lọc, một ID hiếm, ID phổ biến, danh sách dài trong giới hạn hỗ trợ |
| Ngưỡng tổng | Nhiều nhóm đạt, rất ít nhóm đạt, không nhóm nào đạt |
| Kích thước trang | Nhỏ và lớn trong hợp đồng API |
| Trạng thái cache | Lượt đầu và các lượt nóng theo phương pháp đo |

Không cần thử mọi tổ hợp nếu không có ý nghĩa, nhưng phải bao phủ những trường hợp có thể làm đổi độ chọn lọc hoặc lượng công việc đáng kể.

Với prepared statement, database và driver có thể dùng cơ chế chuẩn bị/plan cache khác sau một số lần thực thi. Trong PostgreSQL, lựa chọn plan cho statement đã chuẩn bị có thể liên quan tới plan theo giá trị cụ thể hoặc plan dùng chung, tùy hoàn cảnh và cấu hình.

Vì vậy, dán SQL đã thay literal vào một client khác chỉ là một phần bằng chứng. Khi độ trễ thay đổi sau nhiều lần gọi hoặc khác nhau theo connection, cần xem cả kiểu bind, đường prepare và hành vi plan thực tế của driver/database.

## 17. So sánh trước/sau refactor bằng cả kết quả và công việc

Một quy trình refactor SQL có thể đi theo thứ tự:

1. Ghi rõ nghĩa của query và dữ liệu kiểm thử có thể phân biệt lỗi.
2. Lưu các tình huống tham số đại diện cùng môi trường.
3. Đo query hiện tại và đọc plan.
4. Thay một nhóm yếu tố có chủ đích: cấu trúc query, index hoặc thiết kế truy cập dữ liệu.
5. Đối chiếu kết quả, số hàng và các giá trị tổng hợp.
6. Đo lại theo cùng phương pháp và giải thích thay đổi trong plan.

Không chỉ kiểm tra số dòng bằng nhau. Hai query cùng trả 20 khách nhưng có thể chọn khách khác, tính sai tổng hoặc đổi cách xử lý khách không có dữ liệu.

Các thay đổi dễ làm đổi nghĩa gồm:

- Chuyển điều kiện của bảng bên phải từ `ON` sang `WHERE` trong `LEFT JOIN`.
- Đặt `LIMIT` trước khi tổng hợp thay vì sau.
- Join items rồi cộng tiền parent mà không xử lý fan-out.
- Dùng `DISTINCT` để che hàng bị nhân nhưng làm mất các giá trị hợp lệ.
- Đổi khoảng thời gian nửa mở thành so sánh ngày có quy tắc biên khác.
- Di chuyển điều kiện qua các tầng tổng hợp mà không chứng minh tương đương.

Plan không cần giữ y hệt sau refactor; mục tiêu là cùng kết quả theo hợp đồng và chi phí phù hợp hơn hoặc mã dễ bảo trì hơn trong giới hạn đã chấp nhận.

## 18. Đo thời gian ở đúng ranh giới

Có thể phân biệt:

```text
Thời gian service
  -> đợi connection
  -> xử lý MyBatis/plugin và bind
  -> database xử lý
  -> truyền dữ liệu
  -> ánh xạ kết quả
  -> ghép/đổi DTO
```

Thời gian thực thi do `EXPLAIN ANALYZE` báo không bao gồm toàn bộ đường service, truyền mọi dữ liệu kết quả tới ứng dụng và mapping Java như query bình thường. Nếu database nhanh nhưng request chậm, cần điều tra những phần còn lại.

Ngược lại, cache MyBatis có thể làm một lời gọi rất nhanh mà không có SQL mới gửi xuống database. Để phân tích plan, phải biết lượt đang xem có thật sự thực thi JDBC hay không.

Với cursor, đo tới lúc đọc hết hoặc tới mốc tiêu thụ được hợp đồng quy định, không chỉ tới lúc mapper trả về cursor. Với kết quả lớn, chi phí chuyển đổi và bộ nhớ có thể vượt chi phí của việc dựng query.

## 19. Khi SQL vẫn quá nặng dù đã tổ chức rõ

Một query rõ ràng và có index phù hợp vẫn có thể phải tổng hợp lượng dữ liệu lớn. Khi đó cần xét lại yêu cầu hoặc cách cung cấp dữ liệu:

- Giới hạn hợp lý khoảng thời gian và những tổ hợp filter được hỗ trợ.
- Tách nhu cầu danh sách tức thời với báo cáo/xuất dữ liệu lớn.
- Dùng truy vấn theo lô hoặc xử lý nền khi hợp đồng cho phép.
- Cân nhắc dữ liệu tổng hợp sẵn hoặc mô hình đọc chuyên biệt nếu tần suất và độ trễ yêu cầu biện minh được chi phí duy trì.

Mỗi lựa chọn thêm vấn đề nhất quán, cập nhật và vận hành riêng. Không dùng cache hoặc bảng tổng hợp chỉ để che một query sai join hoặc thiếu điều kiện quyền.

Nếu kết quả được tổng hợp sẵn, API cần diễn đạt độ mới của dữ liệu phù hợp. Người sử dụng không nên được dẫn tới hiểu rằng một báo cáo theo lịch cập nhật luôn phản ánh giao dịch vừa commit.

## 20. Lưu bằng chứng đủ để tái hiện

Một bản ghi phân tích gọn nên có:

| Mục | Nội dung |
|---|---|
| Use case và statement ID | Câu hỏi nghiệp vụ và vị trí trong mapper |
| Phiên bản/cấu hình | Database, driver, MyBatis và extension ảnh hưởng SQL |
| SQL và binding | SQL cuối, kiểu tham số và dữ liệu đại diện đã được kiểm soát |
| Dữ liệu | Quy mô, phân bố và các giả định khóa/join |
| Plan | Ước lượng hay actual, tùy chọn thu thập và tình trạng cache |
| Chỉ số | Thời gian, số hàng, buffer, dữ liệu tạm và toàn luồng khi liên quan |
| Thay đổi | Query/index/cấu hình đã đổi và lý do |
| Đối chiếu | Kết quả đúng, trường hợp đã thử và giới hạn còn lại |

Không lưu thông tin đăng nhập hoặc dump toàn bộ tham số nhạy cảm vào tài liệu phân tích. Dữ liệu mô phỏng có phân bố phù hợp hoặc bộ dữ liệu đã được xử lý có thể giúp tái hiện mà không mang nguyên dữ liệu người dùng vào báo cáo.

## 21. Chẩn đoán các tình huống hay gặp

| Biểu hiện | Hướng kiểm tra |
|---|---|
| SQL trong XML nhanh khi chạy tay nhưng ứng dụng chậm | SQL cuối, kiểu bind, plugin, prepared plan, connection wait và mapping |
| Chỉ một tenant rất chậm | Phân bố dữ liệu, độ chọn lọc và sai lệch ước lượng |
| Count nhanh nhưng query dữ liệu chậm | Join, sort, cột lớn, lượng dữ liệu truyền và mapping |
| Query trả ít hàng nhưng đọc rất nhiều | Tổng hợp/sort trước LIMIT, filter muộn hoặc access path chưa phù hợp |
| Refactor CTE làm chậm | Plan thực tế, materialization/inline và khả năng đẩy điều kiện |
| Bật filter sản phẩm làm tổng sai | Join nhân hàng thay vì điều kiện EXISTS theo nghĩa cần dùng |
| EXPLAIN trong test khác đường ứng dụng | Statement ID, plugin, binding hoặc cơ chế prepare khác |
| Chỉ chậm sau nhiều lượt gọi | Plan cache, trạng thái connection, tài nguyên tích lũy hoặc thay đổi tải |

Bắt đầu từ một tình huống cụ thể có statement ID và bộ tham số tái hiện được. Khi đã nối được mapper, SQL cuối, plan và kết quả, việc đổi tổ chức mã hoặc tối ưu index mới có căn cứ rõ ràng.

## 22. Nguyên tắc áp dụng

Tổ chức SQL theo những tập dữ liệu có nghĩa và giữ fragment đủ lớn để nhìn được cấu trúc. Đặt tên projection, alias và tham số rõ để nối hợp đồng Java với kết quả SQL.

Khi kiểm tra hiệu năng, dùng đúng nhánh động, kiểu bind và những biến đổi cuối của ứng dụng. Đọc plan bằng luồng số hàng, số lần lặp và tài nguyên, đồng thời đối chiếu ngữ nghĩa trước/sau mọi refactor. SQL phức tạp trở nên kiểm soát được khi có thể giải thích nó trả gì, database làm gì và bằng chứng nào hỗ trợ quyết định thay đổi.