# Rà soát tác động khi sửa một đoạn SQL được nhiều statement sử dụng

Một thay đổi trong `<sql>` có thể chỉ thêm một dòng nhưng làm thay đổi nhiều statement. Các caller trực tiếp, fragment trung gian, truy vấn đếm, báo cáo và thao tác ghi đều có thể nhận nội dung mới khi mapper được xây dựng.

Vì vậy, sửa fragment dùng chung không chỉ là sửa một đoạn văn bản. Đó là thay đổi một hợp đồng mà nhiều câu SQL đang phụ thuộc.

Trong chương **Tái sử dụng SQL** của module **MYBATIS**, bài này trình bày cách xác định phạm vi ảnh hưởng và kiểm chứng hành vi trước khi chấp nhận thay đổi. Mục tiêu là giữ quyền chủ động viết SQL, ánh xạ tham số và kết quả nhất quán, đồng thời phát hiện những caller có nhu cầu khác nhau.

## 1. Một thay đổi nhỏ, nhiều kết quả khác nhau

Giả sử có fragment:

```xml
<mapper namespace="com.example.order.sql.OrderFragments">

    <sql id="baseOrderScope">
        o.tenant_id = #{tenantId}
        AND o.deleted = FALSE
    </sql>

</mapper>
```

Bốn statement đang sử dụng nó:

| Statement | Mục đích |
| --- | --- |
| `OrderReadMapper.searchOrders` | Hiển thị danh sách đơn hàng. |
| `OrderReadMapper.countOrders` | Đếm dữ liệu cho cùng màn hình. |
| `OrderAuditMapper.exportOrders` | Xuất dữ liệu, bao gồm đơn đã lưu trữ. |
| `OrderMaintenanceMapper.unarchiveById` | Bỏ lưu trữ một đơn hàng xác định. |

Một yêu cầu mới muốn màn hình danh sách chỉ hiển thị đơn chưa lưu trữ. Người viết thêm:

```xml
<sql id="baseOrderScope">
    o.tenant_id = #{tenantId}
    AND o.deleted = FALSE
    AND o.archived = FALSE
</sql>
```

Hai statement phục vụ màn hình có thể đúng với yêu cầu mới. Nhưng:

- Export không còn lấy đơn đã lưu trữ dù hợp đồng vẫn yêu cầu.
- Thao tác bỏ lưu trữ có thể không tìm được đơn cần sửa.
- Một predicate bổ sung như `AND o.archived = TRUE` ở caller sẽ trở thành mâu thuẫn với fragment mới.

SQL có thể vẫn hợp lệ. Lỗi nằm ở ngữ nghĩa của những caller dùng chung.

Đây là lý do phải lập danh sách statement bị ảnh hưởng trước khi quyết định sửa trực tiếp fragment.

## 2. Định danh fragment bằng tên đầy đủ

Trước khi tìm caller, xác định đúng fragment:

```text
com.example.order.sql.OrderFragments.baseOrderScope
```

Tên đầy đủ gồm namespace và id. Chỉ tìm chuỗi `baseOrderScope` rồi coi mọi kết quả là cùng một định nghĩa có thể gây nhầm nếu các namespace khác cũng có fragment trùng tên ngắn.

Cần ghi nhận:

- Namespace khai báo.
- ID fragment.
- Tài nguyên XML chứa nó.
- Configuration hoặc SqlSessionFactory sử dụng tài nguyên đó.
- Những biến thể theo cơ sở dữ liệu hoặc cấu hình nếu có.
- Nội dung hiện tại và thay đổi dự kiến.

Nếu ứng dụng có nhiều `SqlSessionFactory`, cùng một XML có thể được nạp vào nhiều cấu hình. Phạm vi ảnh hưởng cần xét ở những cấu hình thực sự dùng fragment, không chỉ ở một kết quả tìm kiếm file.

## 3. Tìm cả caller trực tiếp và phụ thuộc gián tiếp

### Caller trực tiếp

```xml
<select id="searchOrders" resultMap="orderSummaryResult">
    SELECT ...
    FROM orders o
    WHERE
        <include refid="com.example.order.sql.OrderFragments.baseOrderScope"/>
</select>
```

Statement trực tiếp include fragment đích.

### Caller qua fragment trung gian

```xml
<sql id="searchableOrderScope">
    <include refid="com.example.order.sql.OrderFragments.baseOrderScope"/>
    AND o.searchable = TRUE
</sql>
```

Một statement khác chỉ include `searchableOrderScope`, nhưng vẫn chịu tác động khi `baseOrderScope` thay đổi.

Quan hệ phụ thuộc:

```mermaid
flowchart LR
    S[searchOrders] --> B[baseOrderScope]
    C[countOrders] --> B
    E[exportOrders] --> B
    X[anotherSearch] --> M[searchableOrderScope]
    M --> B
```

Cần đi ngược từ fragment đích tới mọi nơi sử dụng nó, tiếp tục qua những fragment trung gian cho đến các statement thực thi.

Không dừng ở số lượng `<include>` trực tiếp.

### Tìm kiếm là điểm bắt đầu

Trong một dự án thực tế, có thể bắt đầu bằng những lệnh như:

```powershell
rg -n --glob '*.xml' 'baseOrderScope' src/main/resources
```

Sau đó mở rộng để xem các include và cách cấu hình refid:

```powershell
rg -n --glob '*.xml' 'refid=' src/main/resources
```

Đây là ví dụ về thao tác rà soát repository, không phải một bộ phân tích phụ thuộc hoàn chỉnh.

Một số refid có thể được tạo thông qua property cấu hình. Vì vậy, tìm đúng chuỗi literal chưa chắc bao phủ mọi tham chiếu. Cần xem các property có thể chọn tên fragment và những cấu hình thực tế được hỗ trợ.

Khi include lồng đi qua namespace, dùng tên đầy đủ giúp việc theo dõi phụ thuộc rõ ràng hơn.

## 4. Đi từ statement tới ca sử dụng

Danh sách statement mới chỉ cho biết nơi SQL được ghép. Để biết thay đổi có đúng hay không, cần xác định ai gọi statement và mong đợi điều gì.

Có thể lập bảng:

| Statement | Ca sử dụng | Đọc hay ghi | Hợp đồng cần giữ |
| --- | --- | --- | --- |
| `searchOrders` | Danh sách nghiệp vụ | Đọc | Bỏ đơn đã lưu trữ theo yêu cầu mới. |
| `countOrders` | Tổng số bản ghi | Đọc | Cùng tập logic với danh sách trước phân trang. |
| `exportOrders` | Xuất kiểm toán | Đọc | Vẫn có đơn đã lưu trữ. |
| `unarchiveById` | Bỏ lưu trữ | Ghi | Tìm được đơn có archived=true trong tenant hợp lệ. |

Nếu chưa biết một statement có cho phép bản ghi lưu trữ hay không, đó là một điểm cần làm rõ trước khi sửa chính sách của nó.

Không nên suy luận từ tên mapper chung chung như `findAll` hoặc `baseQuery`. Hợp đồng phải được xác nhận qua nơi gọi, dữ liệu đầu ra và quy tắc nghiệp vụ.

Cũng cần tìm các đường sử dụng ít thường xuyên như tác vụ nền, export, endpoint quản trị hoặc job bảo trì. Chúng có thể không xuất hiện khi chỉ chạy thử màn hình chính.

## 5. Xác định loại hợp đồng đang bị thay đổi

Một fragment có nhiều mặt hợp đồng:

| Loại thay đổi | Điều cần rà soát |
| --- | --- |
| Thêm, bỏ hoặc đổi cột | ResultMap, constructor mapping, nhãn cột và lượng dữ liệu đọc. |
| Đổi alias bảng | FROM, JOIN và mọi biểu thức sử dụng alias. |
| Thêm tham số | Tên @Param, DTO, nullability và tất cả caller. |
| Đổi predicate | Tập hàng, quyền truy cập, điều kiện tenant và xóa mềm. |
| Đổi AND/OR hoặc dấu ngoặc | Độ ưu tiên và phạm vi logic. |
| Thêm JOIN | Cardinality, bản ghi không có quan hệ và số hàng trùng. |
| Đổi ORDER BY | Thứ tự ổn định và phân trang. |
| Thêm SQL động | Những tổ hợp tham số và nhánh rỗng mới. |
| Đổi biểu thức số hoặc thời gian | Kiểu JDBC, precision, scale, múi giờ hoặc ranh giới thời gian. |
| Dùng lại trong UPDATE/DELETE | Phạm vi bị tác động và kỳ vọng số hàng. |

Không chỉ hỏi “statement còn chạy được không”. Một thay đổi có thể giữ cú pháp hợp lệ nhưng làm sai kết quả, làm mất dữ liệu trong response hoặc mở rộng phạm vi thao tác ghi.

## 6. So sánh SQL cuối trước và sau

Fragment không phải thứ cơ sở dữ liệu thực thi độc lập. Cần xem SQL của từng statement sau khi include và SQL động được xử lý.

Ví dụ trước:

```sql
SELECT o.id, o.order_number
FROM orders o
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
ORDER BY o.id
```

Sau khi sửa fragment trực tiếp:

```sql
SELECT o.id, o.order_number
FROM orders o
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
  AND o.archived = FALSE
ORDER BY o.id
```

Với statement bỏ lưu trữ, thay đổi có thể tạo:

```sql
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
  AND o.archived = FALSE
  AND o.id = ?
  AND o.archived = TRUE
```

Hai điều kiện archived mâu thuẫn. Việc thêm một dòng “lọc chặt hơn” không có nghĩa an toàn hơn cho mọi ca sử dụng.

### Kiểm tra cả placeholder và giá trị

Khi fragment thêm tham số:

```xml
AND o.created_at >= #{query.createdFrom}
```

cần xem:

- Caller có tham số tên `query` không?
- Đối tượng có thuộc tính `createdFrom` không?
- Có thể `null` không?
- Kiểu Java và JDBC có phù hợp không?
- Predicate là bắt buộc hay tùy chọn?
- Khi không có mốc thời gian, mapper phải từ chối hay bỏ điều kiện?

Một statement có đủ số placeholder chưa chắc bind đúng các giá trị tương ứng.

## 7. Rà soát projection và ánh xạ kết quả

Giả sử fragment cột đang có:

```xml
<sql id="summaryColumns">
    o.id AS order_id,
    o.order_number AS order_number,
    o.total AS total
</sql>
```

Một sửa đổi đổi `order_id` thành `id`. Những statement dùng resultMap:

```xml
<id property="id" column="order_id"/>
```

có thể không còn ánh xạ như dự kiến.

Cần kiểm tra:

- Nhãn cột mà JDBC trả về.
- ResultMap trực tiếp và resultMap kế thừa nếu có.
- Constructor mapping.
- Tự động ánh xạ theo tên.
- Các cột trùng tên sau JOIN.
- Các DTO hoặc kiểu kết quả khác nhau cùng dùng projection.

Thêm cột cũng có tác động. Một cột văn bản lớn hoặc dữ liệu nhị phân có thể làm tăng I/O, bộ nhớ và thời gian truyền cho mọi caller dù không caller nào lỗi ánh xạ.

Không nên dùng `SELECT *` như cách tránh quản lý hợp đồng cột. Nó khiến thay đổi schema có thể làm thay đổi kết quả truy vấn ngoài chủ định.

## 8. Rà soát JOIN, cardinality và phép đếm

Một fragment JOIN dùng chung có thể làm thay đổi số hàng mà caller nhận.

Ví dụ thêm:

```sql
LEFT JOIN order_items i ON i.order_id = o.id
```

Một đơn hàng có ba dòng hàng có thể tạo ba hàng JDBC. Điều đó ảnh hưởng:

- Danh sách đơn hàng nếu chưa gom đúng.
- `COUNT(*)`.
- SUM các cột thuộc đơn hàng.
- DISTINCT.
- LIMIT/OFFSET.
- ResultMap có collection.

Cũng cần xem predicate sau LEFT JOIN:

```sql
LEFT JOIN customers c ON c.id = o.customer_id
WHERE c.active = TRUE
```

Điều kiện ở WHERE có thể loại những đơn không có khách hàng phù hợp. Tác dụng không giống việc chỉ thay một nhóm cột.

Dùng chung một fragment không chứng minh truy vấn dữ liệu và truy vấn đếm có cùng đơn vị logic. Phải xác định đang đếm đơn hàng, dòng hàng hay nhóm kết quả.

Với phân trang, kiểm tra thứ tự có ổn định không và việc nhân hàng bởi JOIN có làm lệch trang hay không.

## 9. Dùng dữ liệu có khả năng phân biệt hành vi

Để kiểm chứng yêu cầu archived, một tập dữ liệu nhỏ có thể là:

| ID | Tenant | Deleted | Archived |
| --- | --- | --- | --- |
| 101 | 7 | false | false |
| 102 | 7 | false | true |
| 103 | 7 | true | false |
| 201 | 9 | false | false |

Kỳ vọng sau thay đổi có chọn lọc:

| Ca sử dụng trong tenant 7 | Kết quả cần giữ |
| --- | --- |
| Danh sách mới | Chỉ có 101. |
| Tổng số của danh sách | 1. |
| Export có dữ liệu lưu trữ | Có 101 và 102. |
| Bỏ lưu trữ ID 102 | Vẫn chọn được 102 nếu các quy tắc khác hợp lệ. |
| Mọi thao tác giới hạn tenant 7 | Không tác động hoặc trả về 201. |
| Đọc dữ liệu chưa xóa mềm | Không có 103. |

Nếu bộ dữ liệu chỉ có ID 101, thêm predicate archived có thể không làm kiểm thử nào thay đổi. Nó không đủ phân biệt hành vi cũ và mới.

Nguyên tắc là tạo dữ liệu ở hai phía của điều kiện vừa sửa, cùng dữ liệu ngoài phạm vi bắt buộc.

### Xác nhận cả phần được phép và phần không được phép

Với đọc dữ liệu, kiểm tra tập ID và các thuộc tính quan trọng.

Với cập nhật hoặc xóa, kiểm tra hàng mục tiêu cùng những hàng không được phép thay đổi. Chỉ kiểm tra số hàng bị tác động có thể bỏ sót việc chọn nhầm một hàng.

## 10. SQL động cần ma trận tham số phù hợp

Nếu fragment có `<if>`, `<choose>`, `<foreach>` hoặc `<bind>`, một statement có thể tạo nhiều hình dạng SQL.

Những trạng thái cần xem gồm:

| Nhóm | Trường hợp điển hình |
| --- | --- |
| Bộ lọc tùy chọn | Không có, có riêng từng bộ lọc, tổ hợp quan trọng. |
| Boolean | null, false, true. |
| Số | null, 0, giá trị biên phù hợp. |
| Chuỗi | null, rỗng, trắng, có nội dung. |
| Collection | null, rỗng, một phần tử, nhiều phần tử. |
| Nhánh choose | Từng nhánh và otherwise. |
| Thuộc tính lồng | Cha null, con null, đủ dữ liệu. |

Không nhất thiết tạo mọi tổ hợp toán học nếu số lượng quá lớn. Hãy chọn những trường hợp kiểm tra nhánh mới, tương tác giữa các điều kiện và ranh giới phạm vi.

Đặc biệt xem khi tất cả nhánh tùy chọn bị bỏ:

- WHERE có biến mất không?
- Predicate tenant còn không?
- UPDATE/DELETE có thể tác động tập lớn hơn không?
- IN có thiếu nội dung không?
- Các dấu phẩy hoặc toán tử nối có còn hợp lệ không?

Một sửa đổi chỉ chạy đúng khi đủ mọi tham số chưa đáp ứng hợp đồng SQL động.

## 11. Chọn sửa fragment cũ hay tạo fragment mới

Trong tình huống archived, không phải mọi caller đều cần chính sách mới.

Có thể giữ fragment nền và tạo fragment cụ thể hơn:

```xml
<sql id="baseOrderScope">
    o.tenant_id = #{tenantId}
    AND o.deleted = FALSE
</sql>

<sql id="currentOrderScope">
    <include refid="com.example.order.sql.OrderFragments.baseOrderScope"/>
    AND o.archived = FALSE
</sql>
```

Sau đó:

- `searchOrders` và `countOrders` chuyển sang `currentOrderScope`.
- `exportOrders` và `unarchiveById` tiếp tục dùng `baseOrderScope`.

Đây là thay đổi thể hiện rõ hai hợp đồng khác nhau.

Không nên chỉ thêm nhiều cờ như `includeArchived`, `ignoreDeleted`, `skipTenant` vào một fragment để mọi caller có thể vô hiệu hóa từng phần. Càng nhiều cờ, càng nhiều tổ hợp cần hiểu và kiểm chứng; những điều kiện bắt buộc cũng dễ trở thành tùy chọn.

Nếu chính sách mới thực sự áp dụng cho tất cả caller, sửa fragment cũ có thể là lựa chọn đúng. Quyết định phải dựa trên danh sách hợp đồng đã rà soát, không chỉ dựa trên việc số dòng sửa ít hơn.

## 12. Kiểm tra cấu hình và BoundSql

Cần bảo đảm các namespace cùng tài nguyên phụ thuộc được nạp trong cấu hình sử dụng thực tế.

Ví dụ quan sát SQL:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderReadMapper.searchOrders"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 7L);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings =
    boundSql.getParameterMappings();
```

Map phải chứa các tên thực sự được statement sử dụng. Nếu mapper dùng thêm `query`, phân trang hoặc các tham số khác, cần cung cấp đúng cấu trúc đó.

Để so sánh trước và sau, có thể dựng cấu hình riêng cho hai phiên bản trong môi trường kiểm chứng. Không sửa một Configuration đang phục vụ nhiều luồng rồi coi nó là phép so sánh ổn định.

Khi so sánh SQL, có thể bỏ qua khác biệt trình bày không có ý nghĩa, nhưng không chuẩn hóa tới mức thay đổi literal hoặc che mất token quan trọng.

`BoundSql` giúp thấy hình dạng SQL và ánh xạ placeholder. Nó chưa chứng minh SQL được cơ sở dữ liệu chấp nhận, bind đúng kiểu hoặc trả đúng dữ liệu. Những điều đó cần kiểm thử tích hợp.

## 13. Hiệu năng cũng thuộc phạm vi ảnh hưởng

Thêm điều kiện lọc có thể làm ít hàng được trả về hơn, nhưng không đảm bảo truy vấn nhanh hơn.

Cơ sở dữ liệu có thể chọn một kế hoạch khác do:

- Độ chọn lọc của predicate mới.
- Thứ tự và cấu trúc index.
- JOIN mới.
- Biểu thức trên cột làm thay đổi khả năng dùng index.
- Lượng dữ liệu hoặc phân bố trạng thái.
- Projection lớn hơn.
- ORDER BY hoặc DISTINCT.

Với các caller quan trọng, cần xem kế hoạch thực thi và đo trên dữ liệu đại diện cùng tham số thực tế. Một kiểm thử chỉ có vài hàng khó phản ánh chi phí của bảng lớn.

Truy vấn đếm, export và job nền có thể nhạy với hiệu năng khác màn hình phân trang. Không nên chỉ đo một endpoint rồi suy ra toàn bộ caller đều ổn.

Khi cần kiểm chứng SQL thực sự chạy, tránh để cache che khuất phép đo. Dùng phạm vi đo và trạng thái cache được kiểm soát. Include dùng chung không tự khiến các namespace chia sẻ một cache kết quả.

## 14. Chú ý riêng với caller ghi dữ liệu

Nếu fragment được dùng trong UPDATE hoặc DELETE, rà soát thêm:

- Điều kiện chọn hàng có còn bắt buộc không?
- Nhánh rỗng có làm phạm vi rộng hơn không?
- Một predicate mới có khiến thao tác hợp lệ tác động 0 hàng không?
- Số hàng kỳ vọng có thay đổi không?
- Kiểm soát version hoặc trạng thái trước cập nhật còn đúng không?
- Có giao dịch bao phủ thực thi và kiểm tra kết quả không?

Kiểm tra số hàng diễn ra sau SQL. Nếu cần rollback khi số hàng khác kỳ vọng, giao dịch phải đang hoạt động và lỗi phải dẫn tới rollback phù hợp.

Với executor batch, số hàng cuối cùng thường cần được xem khi flush, không áp dụng máy móc số trả về tức thời của từng lời gọi.

Một fragment vốn chỉ dùng cho tìm kiếm có bộ lọc tùy chọn không nên được đưa vào lệnh xóa mà không định nghĩa lại hợp đồng phạm vi.

## 15. Ghi lại kết quả rà soát để người khác đánh giá được

Một mô tả thay đổi hữu ích nên cho thấy:

1. Vấn đề cụ thể và hành vi cần thay đổi.
2. Fragment cùng những statement bị ảnh hưởng.
3. Caller nào đổi hành vi và caller nào giữ hợp đồng hiện tại.
4. Tham số, alias hoặc nhãn cột nào thay đổi.
5. Những kiểm chứng đã thực hiện cùng kết quả.
6. Giới hạn hoặc điểm cần theo dõi khi áp dụng.

Ví dụ ghi nhận ngắn:

```text
Màn hình đơn hàng loại bản ghi archived=true.
Tạo currentOrderScope và chuyển searchOrders/countOrders sang dùng nó.
Export và thao tác bỏ lưu trữ tiếp tục dùng baseOrderScope.

Đã kiểm chứng tập ID, tổng số, tenant khác và bản ghi xóa mềm.
Đã kiểm chứng unarchiveById vẫn chọn được đơn lưu trữ.
```

Không chỉ ghi “refactor SQL chung” nếu thay đổi thực tế làm tập kết quả khác đi.

Nếu có thêm cột hoặc thay schema, còn cần xem khả năng tương thích giữa phiên bản ứng dụng và schema trong quá trình triển khai. Việc sửa fragment không tự thực hiện migration hoặc làm các phiên bản đang chạy nhận cấu hình mới.

## 16. Trình tự rà soát có thể áp dụng

```text
Xác định fragment và thay đổi dự kiến
                  |
                  v
Tìm caller trực tiếp và gián tiếp
                  |
                  v
Lập hợp đồng của từng ca sử dụng
                  |
                  v
So sánh SQL, tham số và ánh xạ
                  |
                  v
Kiểm chứng dữ liệu, thao tác ghi, hiệu năng
                  |
                  v
Chọn sửa chung hoặc tách hợp đồng mới
                  |
                  v
Ghi rõ hành vi và bằng chứng kiểm chứng
```

Một fragment dùng chung có giá trị khi các caller thực sự chia sẻ cùng một quy tắc. Khi quy tắc thay đổi, cần đánh giá lại điều kiện đó thay vì mặc định mọi caller đều muốn nhận phiên bản mới.

Rà soát theo statement và ca sử dụng giúp biến một thay đổi tập trung trong XML thành một kết quả có thể dự đoán: câu SQL cuối hợp lệ, tham số cùng ánh xạ vẫn đúng và mỗi thao tác tiếp tục giữ phạm vi nghiệp vụ của nó.
