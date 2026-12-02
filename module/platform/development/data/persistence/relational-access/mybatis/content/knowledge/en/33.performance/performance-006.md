# Kiểm soát N+1, số lượt mạng và kích thước kết quả

Một trang dữ liệu nhỏ có thể gây hàng chục truy vấn nếu mỗi đối tượng tự tải thêm quan hệ. Ngược lại, ghép mọi quan hệ vào một câu SQL có thể làm số hàng và dữ liệu lặp tăng mạnh. Tối ưu truy cập dữ liệu với MyBatis cần kiểm soát đồng thời số lần truy vấn, công việc mạng và kích thước kết quả.

Bài học thuộc chương **Hiệu năng** của module **MYBATIS**. Mục tiêu là nhận diện N+1 từ SQL thực tế, chọn giữa JOIN và truy vấn gom, giữ phân trang đúng, và kiểm chứng rằng bản sửa giảm tổng chi phí của yêu cầu thay vì chỉ giảm một bộ đếm.

## 1. N+1 là hình dạng truy cập dữ liệu

Ví dụ một API lấy 50 đơn hàng:

```text
1 truy vấn lấy danh sách đơn hàng
50 truy vấn lấy khách hàng của từng đơn
```

Nếu mỗi đơn còn tải danh sách dòng hàng riêng, tổng có thể thành:

```text
1 truy vấn đơn hàng
50 truy vấn khách hàng
50 truy vấn dòng hàng
```

Số `N` là số phần tử hoặc số quan hệ cần tải theo một đường xử lý, không nhất thiết luôn đúng bằng kích thước trang. Nếu nhiều đơn cùng khách hàng và cache cục bộ tái sử dụng được truy vấn, số lần JDBC thực tế có thể nhỏ hơn số lần truy cập getter.

Điều quan trọng là nhận ra mẫu: số thao tác truy cập dữ liệu tăng theo số đối tượng theo cách có thể gom lại, thay vì chỉ đếm đúng công thức `1 + N` trong mọi trường hợp.

N+1 có thể đến từ:

- Nested select trong `association` hoặc `collection`.
- Code service gọi mapper trong vòng lặp.
- Lazy loading khi mapper object được chuyển thành DTO.
- Serializer hoặc code logging truy cập quan hệ.
- Một TypeHandler hoặc tiện ích tùy chỉnh thực hiện thêm truy cập dữ liệu ngoài mong đợi.

Nó là vấn đề của đường thực thi toàn yêu cầu, không chỉ của một file XML.

## 2. Ba đại lượng cần tách biệt

| Đại lượng | Ý nghĩa | Ví dụ điều làm nó tăng |
| --- | --- | --- |
| Số lần thực thi SQL | Số statement thực sự được gửi thực thi | Gọi mapper trong vòng lặp |
| Lượt trao đổi mạng | Trao đổi giữa client/driver và server | Prepare, execute, fetch nhiều đợt, commit |
| Kích thước kết quả | Hàng, cột và dữ liệu được truyền/đọc | JOIN collection, SELECT nhiều cột lớn |

Một câu SQL không luôn tương ứng đúng một lượt mạng. Driver có thể cần prepare hoặc fetch nhiều đợt. Batch có thể giảm một số trao đổi nhưng không biến mọi thao tác thành một gói tin duy nhất.

Tương tự, giảm từ 51 SQL xuống một SQL chưa chắc giảm tổng dữ liệu. Một JOIN rộng có thể trả hàng nghìn hàng lặp để MyBatis gom thành 50 đối tượng.

Có thể dùng mô hình định tính:

```text
Chi phí truy cập dữ liệu
  chịu ảnh hưởng bởi độ trễ trao đổi,
  công việc database,
  lượng dữ liệu truyền,
  fetch và ánh xạ trong Java.
```

Các thành phần có thể xen kẽ; không cộng các timer lồng nhau như thể chúng độc lập. Mô hình giúp chọn phép đo, không phải công thức tính chính xác từ số query.

## 3. Nhận diện N+1 bằng bằng chứng

Với một request có mã tương quan, thu thập:

- Statement id và số lần xuất hiện.
- Số lần JDBC thực thi nếu cơ chế quan sát cho phép.
- Thời điểm truy vấn so với lúc service trả về và serialize.
- Kích thước trang đầu vào, số đối tượng gốc và số quan hệ con.
- Số hàng và dữ liệu trả về nếu có thể đo phù hợp.

Ví dụ minh họa:

```text
OrderMapper.findPage             1 lần
CustomerMapper.findById         50 lần
OrderLineMapper.findByOrderId   50 lần
```

Khi tăng trang từ 10 lên 50 và các statement con tăng tương ứng, đây là bằng chứng mạnh về hình dạng N+1.

Tuy nhiên, số lời gọi mapper không nhất thiết bằng số SQL thực thi vì cache. Cần đặt tên metric đúng với điểm quan sát. Nếu chỉ đo `List.size()`, bạn cũng chưa biết có bao nhiêu hàng JOIN đã được JDBC đọc.

Không chỉ nhìn từng truy vấn trong log rồi thấy “mỗi truy vấn có vài mili giây”. Nhiều thao tác nhỏ vẫn tích lũy độ trễ mạng, chi phí bind, statement, fetch và ánh xạ.

## 4. Nested select trong MyBatis làm N+1 xuất hiện như thế nào?

Ví dụ:

```xml
<resultMap id="orderWithCustomer" type="com.example.order.Order">
  <id property="id" column="id"/>
  <result property="customerId" column="customer_id"/>
  <association property="customer"
               column="customer_id"
               select="com.example.customer.CustomerMapper.findById"
               fetchType="lazy"/>
</resultMap>
```

MyBatis có thể trì hoãn nested select cho đến khi quan hệ được sử dụng. Nếu API cần khách hàng cho mọi đơn, truy vấn cuối cùng vẫn có thể chạy cho từng khách hàng cần tải.

Chuyển eager sang lazy có thể giảm truy vấn khi quan hệ thực sự không được dùng. Nếu serializer đọc toàn bộ quan hệ, lazy chủ yếu thay đổi thời điểm chạy SQL và có thể làm truy vấn xuất hiện ngoài vùng mà bạn đang đo.

Ngược lại, chuyển mọi quan hệ sang eager không tự gom các nested select thành một SQL. `fetchType` chọn thời điểm tải theo cơ chế mapping, không phải bộ tối ưu tự động đổi nested select thành JOIN.

Muốn giảm N+1 phải thay đổi chiến lược lấy dữ liệu hoặc phạm vi dữ liệu được yêu cầu.

## 5. JOIN phù hợp khi nào?

Một quan hệ nhiều-một được bảo đảm bởi khóa phù hợp thường dễ JOIN mà không làm số hàng gốc tăng:

```sql
SELECT o.id AS order_id,
       o.created_at,
       c.id AS customer_id,
       c.display_name AS customer_name
FROM purchase_order o
LEFT JOIN customer c
  ON c.id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC, o.id DESC
LIMIT ?
```

Ví dụ PostgreSQL, giả định một đơn khớp tối đa một khách hàng theo điều kiện JOIN và schema bảo đảm tính duy nhất tương ứng. Điều kiện tenant cần nhất quán với mô hình phân quyền dữ liệu của ứng dụng.

JOIN có thể hợp lý khi:

- Use case luôn cần dữ liệu quan hệ.
- Cardinality không làm số hàng tăng đáng kể.
- Chỉ lấy các cột cần dùng.
- Điều kiện JOIN có chỉ mục và kế hoạch phù hợp.

Nếu một điều kiện JOIN thiếu làm một đơn khớp nhiều khách hàng, truy vấn sẽ nhân hàng và có thể phá cả phân trang. Không xem cardinality là điều mặc định chỉ từ tên quan hệ trong Java.

## 6. JOIN nhiều collection có thể nhân số hàng

Giả sử mỗi đơn có 4 dòng hàng và 3 sự kiện. JOIN đồng thời cả hai collection có thể tạo:

```text
4 dòng hàng × 3 sự kiện = 12 hàng cho một đơn
```

Với 50 đơn có phân bố giống ví dụ:

```text
JOIN hai collection: 50 × 4 × 3 = 600 hàng
```

Nếu tách thành các truy vấn theo tập:

```text
50 hàng đơn + 200 hàng dòng hàng + 150 hàng sự kiện = 400 hàng
```

Đây là minh họa về số hàng, không phải cam kết phương án tách luôn nhanh hơn. Ba truy vấn có thêm overhead và yêu cầu xem xét nhất quán giao dịch. Nhưng chúng có thể tránh lặp các cột đơn, dòng hàng và sự kiện qua tích Descartes của hai collection.

MyBatis có thể dùng `resultMap` để gom các hàng lặp thành đồ thị đối tượng. Việc gom không làm dữ liệu đã truyền qua mạng biến mất và không miễn phí về CPU/bộ nhớ.

Với JOIN mapping, khai báo `<id>` phù hợp ở đối tượng gốc và đối tượng con để MyBatis nhận diện danh tính. Alias cột phải rõ để `id` của bảng này không bị nhầm với bảng khác. Với LEFT JOIN, xử lý sự vắng mặt của đối tượng con theo mapping thích hợp; không tạo đối tượng con rỗng chỉ vì tên cột trùng hoặc mapping sai.

## 7. Phân trang gốc trước khi tải collection

Một bẫy phổ biến:

```sql
SELECT o.id, l.id, l.product_name
FROM purchase_order o
LEFT JOIN order_line l ON l.order_id = o.id
ORDER BY o.id
LIMIT 20
```

`LIMIT 20` áp dụng lên hàng SQL, không phải “20 đối tượng đơn hàng hoàn chỉnh”. Kết quả có thể chỉ chứa một số đơn và collection của đơn cuối bị cắt.

Các hướng thiết kế cần đánh giá:

1. Lấy trang đơn hàng trước, rồi lấy collection theo tập id của trang.
2. Dùng truy vấn con/CTE lấy tập đơn đã phân trang rồi JOIN quan hệ, với SQL phù hợp database.
3. Chỉ trả projection cần cho danh sách, tải chi tiết ở use case riêng.

`RowBounds` trong MyBatis mặc định không đồng nghĩa database tự có `LIMIT/OFFSET`. Không dựa vào tên tham số để kết luận dữ liệu đã được phân trang ở server; kiểm tra SQL và plugin thực tế của dự án.

Một trang gốc cần thứ tự ổn định, chẳng hạn `created_at DESC, id DESC` với khóa phân biệt hàng khi thời gian bằng nhau. Truy vấn gom quan hệ sau đó không được tự làm thay đổi thứ tự trang gốc.

## 8. Truy vấn gom: biến nhiều lookup thành truy vấn theo tập

Một chiến lược thường phù hợp cho trang đơn hàng:

```text
1. Lấy trang đơn.
2. Lấy các khách hàng khác nhau mà trang tham chiếu.
3. Lấy dòng hàng của các đơn trong trang.
4. Ghép thành DTO trong Java.
```

Mapper minh họa:

```java
List<OrderRow> findPage(
    @Param("tenantId") long tenantId,
    @Param("limit") int limit
);

List<CustomerRow> findCustomersByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);

List<OrderLineRow> findLinesByOrderIds(
    @Param("tenantId") long tenantId,
    @Param("orderIds") List<Long> orderIds
);
```

SQL lấy khách hàng:

```xml
<select id="findCustomersByIds" resultMap="customerRowResult">
  SELECT id, display_name
  FROM customer
  WHERE tenant_id = #{tenantId}
    AND id IN
    <foreach collection="ids" item="id"
             open="(" separator="," close=")">
      #{id}
    </foreach>
</select>
```

SQL lấy dòng hàng:

```xml
<select id="findLinesByOrderIds" resultMap="orderLineRowResult">
  SELECT id, order_id, product_name, quantity
  FROM order_line
  WHERE tenant_id = #{tenantId}
    AND order_id IN
    <foreach collection="orderIds" item="orderId"
             open="(" separator="," close=")">
      #{orderId}
    </foreach>
  ORDER BY order_id, id
</select>
```

Các result map được giả định ánh xạ vào row DTO không có lazy relation. Hai method theo tập chỉ được gọi khi collection không rỗng. Nếu mapper được dùng ở nhiều nơi, cần bảo vệ hợp đồng rỗng trong service hoặc XML theo ý nghĩa đã chọn; không để sinh `IN` thiếu danh sách.

Dùng `#{...}` cho phần tử. Không nối chuỗi id bằng `${...}` để tạo danh sách, vì vừa làm mất hợp đồng bind vừa mở rủi ro chèn SQL.

## 9. Ghép dữ liệu trong Java mà không quay lại gọi mapper từng phần tử

Ví dụ Java 17, giả định trang đã được giới hạn để các danh sách không vượt giới hạn tham số của database/driver:

```java
@Transactional(readOnly = true)
public List<OrderPageDto> findOrderPage(long tenantId, int limit) {
    validatePageLimit(limit);
    List<OrderRow> orders = orderMapper.findPage(tenantId, limit);
    if (orders.isEmpty()) {
        return List.of();
    }

    List<Long> orderIds = orders.stream()
        .map(OrderRow::getId)
        .toList();

    List<Long> customerIds = orders.stream()
        .map(OrderRow::getCustomerId)
        .filter(Objects::nonNull)
        .distinct()
        .toList();

    Map<Long, CustomerRow> customers = customerIds.isEmpty()
        ? Map.of()
        : customerMapper.findCustomersByIds(tenantId, customerIds)
            .stream()
            .collect(Collectors.toMap(CustomerRow::getId, c -> c));

    Map<Long, List<OrderLineRow>> linesByOrder =
        orderLineMapper.findLinesByOrderIds(tenantId, orderIds)
            .stream()
            .collect(Collectors.groupingBy(OrderLineRow::getOrderId));

    List<OrderPageDto> result = new ArrayList<>(orders.size());
    for (OrderRow order : orders) {
        List<OrderLineRow> lines = linesByOrder.getOrDefault(
            order.getId(), List.of()
        );
        result.add(new OrderPageDto(
            order,
            customers.get(order.getCustomerId()),
            List.copyOf(lines)
        ));
    }
    return result;
}
```

DTO minh họa:

```java
public record OrderPageDto(
    OrderRow order,
    CustomerRow customer,
    List<OrderLineRow> lines
) {
}
```

Ví dụ dùng các kiểu collection trong `java.util`, `Collectors` trong `java.util.stream` và transaction annotation của Spring. Các mapper, DTO hàng và method `validatePageLimit` là thành phần ứng dụng cần cung cấp.

Các điểm cần chú ý:

- `customerIds` được loại trùng trước khi query.
- Kết quả được tạo theo thứ tự `orders`, không theo thứ tự ngẫu nhiên của map hay `IN`.
- Không có mapper call bên trong vòng lặp ghép DTO.
- Khách hàng vắng mặt được biểu diễn null trong ví dụ; ứng dụng phải quy định trường hợp đó được phép hay là lỗi dữ liệu.
- Danh tính được ghép theo id trong một tenant đã cố định. Nếu một lần gom nhiều tenant, khóa ghép phải phản ánh đầy đủ danh tính và ranh giới phân quyền.
- Row DTO không giữ proxy lazy, để serialize không phát sinh truy vấn ngoài dự kiến.

## 10. Chia nhóm IN khi cần

Gom toàn bộ id vào một query không có nghĩa là danh sách luôn có thể lớn tùy ý. Database và driver có giới hạn số bind parameter, độ dài câu SQL hoặc chi phí lập kế hoạch/thực thi.

Gọi:

- `P`: số đơn trong trang.
- `U`: số khách hàng khác nhau cần lấy.
- `Bc`: kích thước nhóm id khách hàng.
- `Bl`: kích thước nhóm id đơn khi tải dòng hàng.

Số query của chiến lược trên, chưa tính count hoặc truy vấn phụ khác, có thể là:

```text
1 + ceil(U / Bc) + ceil(P / Bl)
```

Khi `U = 0`, phần truy vấn khách hàng bằng 0 theo hợp đồng không gọi query rỗng.

Chọn kích thước nhóm bằng giới hạn thực tế và đo đạc, không sao chép một con số chung cho mọi hệ quản trị. Mỗi nhóm vẫn cần điều kiện tenant và cùng hợp đồng lọc.

Các phương án khác như bảng tạm, array parameter hoặc cơ chế truyền tập của database có thể phù hợp với tập lớn. Chúng có chi phí và yêu cầu TypeHandler/cấu hình riêng, nên cần phân tích như một thiết kế khác thay vì chỉ tăng kích thước foreach.

## 11. Tính nhất quán khi tách query

Một JOIN và nhiều query liên tiếp không luôn có cùng góc nhìn dữ liệu nếu dữ liệu thay đổi giữa các lần đọc. Giao dịch có thể giúp tổ chức phạm vi truy cập, nhưng snapshot cụ thể còn phụ thuộc mức cô lập và database.

Ví dụ:

1. Query đầu lấy trang đơn.
2. Giao dịch khác thêm hoặc xóa dòng hàng.
3. Query thứ hai đọc collection.

Kết quả có thể hợp lệ với hợp đồng “đọc gần thời điểm hiện tại”, nhưng có thể không đáp ứng yêu cầu snapshot nhất quán. Không mặc định `@Transactional(readOnly = true)` luôn tạo cùng snapshot cho mọi SELECT ở mọi database.

Cần chọn mức nhất quán phù hợp, giữ thời gian giao dịch hợp lý và kiểm thử tình huống cập nhật đồng thời nếu use case phụ thuộc điều đó.

Ngoài ra, các query gom phải lặp lại đầy đủ điều kiện dữ liệu: tenant, trạng thái xóa mềm hoặc phạm vi quyền phù hợp. Giảm N+1 không được làm rộng phạm vi dữ liệu.

## 12. Cache có thể hỗ trợ nhưng không thay chiến lược lấy dữ liệu

Cache cục bộ trong session có thể giảm lookup lặp cùng statement và tham số. Cache cấp hai hoặc cache ứng dụng có thể giảm tải cho dữ liệu dùng chung trong điều kiện phù hợp.

Tuy nhiên:

- Dữ liệu có nhiều id khác nhau vẫn tạo nhiều lookup khi cache chưa có.
- Mức hiệu quả thay đổi giữa cache lạnh và ấm.
- Invalidation và độ mới dữ liệu phải được thiết kế.
- Bộ nhớ và kích thước đồ thị đối tượng vẫn có chi phí.
- Cache không sửa một truy vấn JOIN trả dữ liệu thừa.

Đừng đánh giá bản sửa N+1 chỉ bằng một lần chạy đã nóng cache. Cần biết hành vi ở cả các trạng thái quan trọng của workload.

Một cache hit cũng không đồng nghĩa mọi chi phí bằng không: truy cập cache, sao chép hoặc deserialize dữ liệu và xử lý đồ thị có thể vẫn cần thời gian.

## 13. Giảm dữ liệu đọc và dữ liệu trả về

Sau khi số query đã hợp lý, kiểm tra lượng dữ liệu:

- Thay `SELECT *` bằng các cột use case cần.
- Tách cột văn bản/nhị phân lớn khỏi màn hình danh sách nếu không dùng.
- Trả số lượng hoặc dữ liệu tổng hợp khi UI không cần toàn bộ collection.
- Giới hạn kích thước trang và collection theo hợp đồng API.
- Dùng truy vấn chi tiết riêng cho quan hệ lớn khi trải nghiệm cho phép.
- Tránh tải một đồ thị lớn rồi bỏ phần lớn khi tạo DTO.

Ví dụ, trang đơn chỉ hiển thị số dòng hàng có thể dùng kết quả tổng hợp phù hợp thay vì tải tất cả dòng hàng. Nhưng cần xem kế hoạch và cách tổng hợp theo tập; gọi một query COUNT cho từng đơn lại tạo hình dạng N+1 mới.

Với xuất dữ liệu lớn, cursor có thể giảm mức materialize trong Java, nhưng không tự giảm số hàng phải đọc, băng thông hoặc số query nested. Fetch size cũng là một cấu hình driver cần kiểm chứng, không phải giới hạn số kết quả của nghiệp vụ.

## 14. Kiểm chứng bằng cùng workload

So sánh trước và sau trên cùng đầu vào, dữ liệu và tải đại diện:

| Nhóm số đo | Điều cần xem |
| --- | --- |
| Query | Số lần thực thi, statement lặp, truy vấn muộn |
| Mạng/dữ liệu | Số hàng, độ rộng hàng, fetch và kích thước phản hồi |
| Database | Kế hoạch, CPU/I/O, lock/wait và số hàng trung gian |
| Java | Thời gian đọc/ánh xạ, allocations, GC và tạo DTO |
| Yêu cầu | p50/p95, throughput, tỷ lệ lỗi |
| Tính đúng | Đủ quan hệ, thứ tự trang, phạm vi tenant và snapshot theo hợp đồng |

Bao phủ trang rỗng, một phần tử, trang đầy, nhiều đơn cùng khách hàng, đơn không có dòng hàng và collection lớn. Với JOIN nhiều collection, dùng dữ liệu có nhiều phần tử ở cả hai phía để phát hiện nhân hàng.

Test chỉ kiểm tra số query có thể bỏ sót dữ liệu thiếu hoặc collection bị cắt. Test chỉ kiểm tra dữ liệu với một đơn có thể bỏ sót N+1. Cần kết hợp dữ liệu đúng và hình dạng truy cập đúng.

Cũng không cần đặt một số query cứng cho mọi use case nếu count, phân quyền hoặc chia nhóm có biến thể hợp lệ. Hãy khẳng định ngân sách và quy luật tăng phù hợp với thiết kế.

## 15. Cách chọn chiến lược thực tế

| Hình dạng nhu cầu | Điểm khởi đầu để đánh giá |
| --- | --- |
| Danh sách cần quan hệ nhiều-một nhỏ | JOIN/projection với cardinality rõ |
| Trang gốc có một/nhiều collection | Phân trang gốc rồi query gom collection |
| Quan hệ hiếm khi được dùng | Lazy có kiểm soát hoặc endpoint chi tiết |
| Chỉ cần vài giá trị tổng hợp | Query tổng hợp theo tập |
| Danh sách id lớn | Chia nhóm hoặc cơ chế truyền tập của database |
| Xuất tập dữ liệu lớn | Luồng đọc có phạm vi tài nguyên và projection phù hợp |

Mục tiêu không phải giảm mọi API về đúng một query. Mục tiêu là dùng số lượt truy cập hợp lý để đọc đúng lượng dữ liệu cần thiết, rồi ánh xạ thành kết quả đúng với chi phí ổn định khi số phần tử tăng.