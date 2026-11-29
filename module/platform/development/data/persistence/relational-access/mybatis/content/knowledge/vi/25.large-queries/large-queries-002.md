# Phân trang bằng LIMIT, OFFSET hoặc cú pháp tương ứng

Phân trang ở mức SQL giúp mỗi lần đọc chỉ trả về một phần kết quả thay vì ánh xạ toàn bộ tập dữ liệu vào bộ nhớ Java. Với MyBatis, lập trình viên viết rõ cú pháp phân trang của cơ sở dữ liệu, còn Mapper bind tham số và ánh xạ những hàng được trả về.

Một câu phân trang đúng cần nhiều hơn `LIMIT`: điều kiện lọc phải rõ, thứ tự phải xác định được, kích thước trang phải được kiểm soát và chi phí của các trang có `OFFSET` lớn cần được đo đạc.

## 1. LIMIT và OFFSET biểu diễn điều gì?

Ví dụ theo cú pháp PostgreSQL hoặc MySQL:

```sql
SELECT id, order_code, created_at, total_amount
FROM purchase_order
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
```

Ý nghĩa của truy vấn:

- Lọc và sắp xếp tập kết quả theo quy tắc đã viết.
- Bỏ qua 40 hàng đầu trong thứ tự đó.
- Trả tối đa 20 hàng tiếp theo.

Nếu ứng dụng đánh số trang bắt đầu từ 1, đây là trang 3 với kích thước 20:

```text
offset = (pageNumber - 1) × pageSize

Trang 1: OFFSET 0,  lấy tối đa 20 hàng
Trang 2: OFFSET 20, lấy tối đa 20 hàng
Trang 3: OFFSET 40, lấy tối đa 20 hàng
```

`OFFSET` là số hàng bỏ qua, không phải số trang. Truyền `OFFSET 3` khi người dùng chọn trang 3 sẽ cho một cửa sổ dữ liệu khác hoàn toàn.

## 2. ORDER BY là một phần của hợp đồng phân trang

Không có `ORDER BY`, cơ sở dữ liệu không bảo đảm thứ tự kết quả theo cách mà ứng dụng có thể dùng để định nghĩa trang 1, trang 2 ổn định.

Ngay cả khi có thứ tự, cột không duy nhất vẫn có thể để lại sự mơ hồ:

```sql
ORDER BY created_at DESC
```

Nhiều đơn hàng có thể có cùng `created_at`. Nếu một nhóm bằng nhau nằm ở ranh giới trang, thứ tự giữa chúng không được xác định chỉ bởi câu trên.

Thêm khóa duy nhất để phân xử:

```sql
ORDER BY created_at DESC, id DESC
```

Giả sử `id` là khóa duy nhất, thứ tự này xác định được vị trí của từng hàng trong một tập dữ liệu cố định. Nó không ngăn tập dữ liệu thay đổi do giao dịch khác chèn, xóa hoặc cập nhật trong thời gian người dùng chuyển trang.

Nếu cột sắp xếp có thể `NULL`, cần xác định quy tắc null theo hệ quản trị đang dùng. Không mặc định các cơ sở dữ liệu đều đặt null ở cùng một phía của thứ tự.

## 3. Cú pháp tương ứng giữa các cơ sở dữ liệu

| Hệ quản trị hoặc nhóm cú pháp | Ví dụ lấy 20 hàng sau 40 hàng đầu |
|---|---|
| PostgreSQL, MySQL | `LIMIT 20 OFFSET 40` |
| MySQL dạng hai đối số | `LIMIT 40, 20` |
| SQL Server hỗ trợ OFFSET/FETCH | `ORDER BY ... OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY` |
| Oracle có mệnh đề giới hạn hàng tương ứng | `ORDER BY ... OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY` |

Ở dạng hai đối số của MySQL, thứ tự là `offset, rowCount`; đây là điểm dễ nhầm với cách người đọc nghĩ “limit trước”.

Không giả định một cú pháp chạy trên mọi phiên bản của một hệ quản trị. Những môi trường cũ có thể cần kỹ thuật khác, chẳng hạn đánh số hàng bằng hàm cửa sổ hoặc truy vấn lồng phù hợp.

Ví dụ dạng `ROW_NUMBER()` khi hệ quản trị hỗ trợ:

```sql
SELECT id, order_code, created_at, total_amount
FROM (
    SELECT id,
           order_code,
           created_at,
           total_amount,
           ROW_NUMBER() OVER (ORDER BY created_at DESC, id DESC) AS row_no
    FROM purchase_order
) ranked
WHERE row_no > 40
  AND row_no <= 60
ORDER BY row_no;
```

Cách viết này vẫn cần thứ tự ổn định và vẫn có thể tốn chi phí trên tập dữ liệu lớn. Chuyển cú pháp không tự loại bỏ chi phí tìm và bỏ qua những hàng trước trang cần lấy.

## 4. Mapper MyBatis với LIMIT và OFFSET

Giả sử ứng dụng dùng cơ sở dữ liệu hỗ trợ `LIMIT ... OFFSET ...`, có thể viết Mapper:

```java
package example.order.mapper;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderRow> findPage(@Param("status") String status,
                            @Param("limit") int limit,
                            @Param("offset") long offset);

    long countMatching(@Param("status") String status);
}
```

`OrderRow` là JavaBean chứa các thuộc tính tương ứng, chẳng hạn `Long id`, `String orderCode`, kiểu thời gian phù hợp cho `createdAt` và `BigDecimal totalAmount`.

```xml
<mapper namespace="example.order.mapper.OrderMapper">

    <resultMap id="orderRowMap" type="example.order.mapper.OrderRow">
        <id property="id" column="id"/>
        <result property="orderCode" column="order_code"/>
        <result property="createdAt" column="created_at"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <sql id="matchingOrders">
        FROM purchase_order
        <where>
            <if test="status != null and status != ''">
                status = #{status}
            </if>
        </where>
    </sql>

    <select id="findPage" resultMap="orderRowMap">
        SELECT id, order_code, created_at, total_amount
        <include refid="matchingOrders"/>
        ORDER BY created_at DESC, id DESC
        LIMIT #{limit} OFFSET #{offset}
    </select>

    <select id="countMatching" resultType="long">
        SELECT COUNT(*)
        <include refid="matchingOrders"/>
    </select>

</mapper>
```

Đây là phần nội dung Mapper minh họa; tài nguyên XML thực tế cần định dạng khai báo MyBatis đầy đủ theo dự án. Namespace và vị trí model phải khớp lớp Java thực tế.

Các giá trị `limit`, `offset` và `status` đều được bind bằng `#{...}`. Không cần ghép số trang vào SQL bằng `${...}`. Với cú pháp khác, chỉ thay phần phân trang tương ứng, ví dụ:

```xml
ORDER BY created_at DESC, id DESC
OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY
```

SQL Server và Oracle vẫn cần được kiểm chứng theo phiên bản, driver và kiểu dữ liệu thực tế của dự án.

## 5. Kiểm tra tham số trước khi gọi Mapper

Không để người gọi chọn một kích thước trang tùy ý đủ lớn để biến truy vấn phân trang thành truy vấn lấy toàn bộ dữ liệu.

```java
public static long calculateOffset(int pageNumber, int pageSize) {
    if (pageNumber < 1) {
        throw new IllegalArgumentException("Số trang phải bắt đầu từ 1");
    }
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Kích thước trang phải từ 1 đến 100");
    }

    return Math.multiplyExact((long) pageNumber - 1L, (long) pageSize);
}
```

Giới hạn 100 chỉ là chính sách minh họa, cần chọn theo tải và kích thước mỗi hàng của ứng dụng. Phép tính sử dụng `long` để không làm tràn số nguyên 32 bit khi nhân số trang với kích thước trang.

Ví dụ gọi:

```java
long offset = calculateOffset(pageNumber, pageSize);
List<OrderRow> rows = orderMapper.findPage(status, pageSize, offset);
long total = orderMapper.countMatching(status);
```

Nếu hệ thống không hỗ trợ đi quá sâu, có thể giới hạn offset hoặc phạm vi trang theo chính sách API. Giới hạn kích thước trang không ngăn được chi phí của `OFFSET` cực lớn.

Khi trang nằm sau phần dữ liệu cuối cùng, kết quả rỗng là một trạng thái bình thường. Không nhầm nó với lỗi statement hoặc lỗi kết nối.

## 6. COUNT phải đếm cùng tập dữ liệu

`COUNT(*)` phục vụ tổng số phần tử hoặc tổng số trang, không phải điều kiện bắt buộc để lấy một trang.

Nếu cần tổng trang với `total >= 0` và `pageSize > 0`, có thể tính tránh phép cộng lớn không cần thiết:

```java
long totalPages = total / pageSize + (total % pageSize == 0 ? 0 : 1);
```

Khi không có kết quả, công thức cho 0 trang theo quy ước này. API có thể chọn cách trình bày khác nhưng cần nhất quán với giao diện.

Điều quan trọng hơn công thức là truy vấn count và truy vấn trang phải dùng cùng tiêu chí nghiệp vụ. Nếu trang lọc trạng thái, phạm vi quyền truy cập hoặc điều kiện tìm kiếm nhưng count bỏ sót một điều kiện, giao diện sẽ báo tổng sai.

Fragment `matchingOrders` ở ví dụ giúp giảm việc sao chép điều kiện lọc. Với truy vấn phức tạp hơn, vẫn cần kiểm tra lại ý nghĩa của count; không phải cứ thay danh sách cột bằng `COUNT(*)` là đếm đúng số đối tượng nghiệp vụ.

### 6.1. COUNT có thể là phần tốn kém riêng

Một trang 20 hàng có thể được đọc nhanh nhờ index, trong khi đếm toàn bộ tập phù hợp vẫn đắt. Nếu giao diện chỉ cần biết có trang tiếp theo hay không, có thể lấy thêm một hàng:

```java
List<OrderRow> fetched = orderMapper.findPage(status, pageSize + 1, offset);
boolean hasNext = fetched.size() > pageSize;

List<OrderRow> pageRows = hasNext
        ? new ArrayList<>(fetched.subList(0, pageSize))
        : fetched;
```

Cách này cần điều chỉnh giới hạn nội bộ cho phép đọc thêm một hàng và không trả hàng dư cho người dùng. Nó không cung cấp tổng số trang chính xác, nhưng tránh một truy vấn count khi tổng không cần thiết.

## 7. Phân trang JOIN một-nhiều cần xác định đơn vị trang

Giả sử một đơn hàng có nhiều dòng hàng. Nếu trực tiếp phân trang kết quả JOIN:

```sql
SELECT o.id, o.order_code, i.id AS item_id
FROM purchase_order o
JOIN order_item i ON i.order_id = o.id
ORDER BY o.created_at DESC, o.id DESC, i.id
LIMIT 20 OFFSET 0;
```

Giới hạn 20 áp dụng cho hàng SQL sau JOIN, không phải 20 đơn hàng. Một đơn hàng có thể chiếm nhiều hàng, thậm chí bị cắt giữa hai trang. `resultMap` hợp nhất các hàng thành collection không tự biến giới hạn SQL đó thành phân trang theo đối tượng gốc.

Nếu nghiệp vụ muốn trang gồm 20 đơn hàng, có thể:

1. Phân trang tập ID đơn hàng theo điều kiện và thứ tự mong muốn.
2. Tải chi tiết cho tập ID đó bằng truy vấn thích hợp.
3. Dựng kết quả theo thứ tự của trang ID đã chọn.

Cần nhớ `WHERE id IN (...)` không tự giữ thứ tự của danh sách ID đầu vào. Nếu tách hai truy vấn, phải phục hồi thứ tự bằng SQL phù hợp hoặc mã Java có chủ đích.

Truy vấn count cũng phải đếm đơn hàng, không phải số dòng hàng JOIN, nếu tổng được trình bày là tổng đơn hàng.

## 8. RowBounds không mặc nhiên thay thế phân trang SQL

MyBatis có `RowBounds`, nhưng việc truyền offset và limit qua API này không tự bảo đảm SQL được viết lại thành cú pháp phân trang vật lý của cơ sở dữ liệu.

```java
List<OrderRow> rows = session.selectList(
        "example.order.mapper.OrderMapper.findAll",
        parameter,
        new RowBounds(40, 20));
```

Trong cơ chế mặc định, MyBatis xử lý giới hạn theo đường đọc kết quả; không nên suy luận rằng cơ sở dữ liệu chỉ trả đúng 20 hàng qua JDBC hoặc chỉ xử lý phần dữ liệu của trang.

Nếu dự án có plugin phân trang, plugin có thể thay đổi hành vi bằng cách viết lại SQL. Cần xem cấu hình và SQL thực tế, tránh áp dụng thêm `LIMIT/OFFSET` thủ công rồi đồng thời để plugin phân trang lần nữa.

Tương tự, `fetchSize` là gợi ý về cách JDBC lấy dữ liệu theo đợt, không phải kích thước trang nghiệp vụ. Nó không thay thế mệnh đề giới hạn hàng trong SQL.

## 9. Chi phí của OFFSET sâu

Trang đầu thường có thể được lấy với lượng công việc nhỏ hơn trang rất sâu. Với truy vấn:

```sql
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 500000;
```

cơ sở dữ liệu có thể phải tìm hoặc duyệt qua một lượng lớn hàng trước khi trả 20 hàng cuối cùng cần thiết. Số hàng trả về ít không chứng minh lượng dữ liệu xử lý bên trong ít.

Index phù hợp với điều kiện lọc và thứ tự có thể giúp giảm công việc sắp xếp hoặc quét, nhưng không làm mọi offset lớn trở nên rẻ.

Với truy vấn luôn lọc một trạng thái cụ thể, một index theo các cột `status`, `created_at`, `id` có thể là ứng viên cần đánh giá. Truy vấn không lọc trạng thái có thể cần kế hoạch khác. Chọn index dựa trên workload và execution plan, không chỉ chép thứ tự cột từ một ví dụ.

Khi đánh giá, hãy đo cả trang đầu, trang trung bình và trang sâu bằng dữ liệu gần với quy mô thật. Xem số hàng đọc, bước sắp xếp, thời gian thực thi và chi phí count nếu có.

## 10. Dữ liệu thay đổi giữa các lần chuyển trang

Giả sử trang 1 được đọc theo thứ tự mới nhất trước. Trước khi người dùng đọc trang 2, có một đơn mới được thêm lên đầu:

```text
Lần đọc 1: trang 1 lấy các vị trí 1..20
Sau đó: thêm một hàng mới ở đầu danh sách
Lần đọc 2: OFFSET 20 lấy vị trí 21..40 của danh sách đã thay đổi
```

Một hàng từng ở cuối trang 1 có thể xuất hiện lại ở trang 2. Nếu có xóa hoặc thay đổi cột sắp xếp, một số hàng cũng có thể bị bỏ qua khi di chuyển bằng offset.

`ORDER BY` với khóa duy nhất giải quyết sự mơ hồ trong một tập dữ liệu cố định; nó không đóng băng tập dữ liệu giữa hai request.

Truy vấn count và truy vấn trang cũng có thể thấy hai trạng thái khác nhau nếu dữ liệu thay đổi ở giữa. Ngay cả khi đặt chúng trong một giao dịch, khả năng cùng nhìn một snapshot còn phụ thuộc mức cô lập và hành vi cơ sở dữ liệu.

Nếu nghiệp vụ cần một ảnh chụp ổn định để xuất báo cáo, phải thiết kế cách cố định phạm vi hoặc snapshot phù hợp. Không giữ một giao dịch mở qua nhiều thao tác người dùng trên giao diện chỉ để làm phân trang ổn định.

## 11. Khi nên cân nhắc phân trang theo khóa

Nếu luồng chủ yếu là “xem tiếp” trên dữ liệu lớn, phân trang theo khóa có thể tránh chi phí bỏ qua một offset lớn. Với thứ tự `created_at DESC, id DESC`, trang tiếp theo có thể bắt đầu sau khóa của hàng cuối trang trước:

```sql
SELECT id, order_code, created_at, total_amount
FROM purchase_order
WHERE created_at < :lastCreatedAt
   OR (created_at = :lastCreatedAt AND id < :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
```

Đây là SQL khái niệm; trong Mapper dùng tham số `#{...}` tương ứng. Ví dụ giả định `created_at` không null, và các điều kiện lọc nghiệp vụ khác được kết hợp với dấu ngoặc đúng.

Cách này đổi hợp đồng điều hướng: người gọi giữ khóa/cursor thay vì tùy ý nhảy đến trang số rất lớn. Nó cũng cần xử lý rõ các thay đổi của cột sắp xếp và yêu cầu nhất quán dữ liệu.

`LIMIT/OFFSET` vẫn hữu ích cho danh sách vừa phải và giao diện cần số trang. Khi offset sâu trở thành vấn đề thực tế, lựa chọn mô hình phân trang khác thường có ý nghĩa hơn việc chỉ tăng timeout.

## 12. Kiểm chứng một truy vấn phân trang

Một tập dữ liệu kiểm thử nên có nhiều hàng trùng `created_at`, đủ dữ liệu qua vài trang và các trường hợp không có kết quả.

| Kịch bản | Điều cần xác nhận |
|---|---|
| Trang đầu | Offset bằng 0, đúng thứ tự và không vượt kích thước trang |
| Hai trang liên tiếp trên dữ liệu cố định | Không lặp hoặc thiếu hàng do thứ tự không xác định |
| Trang cuối chưa đủ số hàng | Trả phần còn lại đúng, không cần bổ sung dữ liệu giả |
| Trang sau trang cuối | Trả danh sách rỗng theo hợp đồng |
| Số trang hoặc kích thước không hợp lệ | Bị chặn trước khi thực thi Mapper |
| Có bộ lọc | Count và dữ liệu trang áp dụng cùng tiêu chí |
| JOIN một-nhiều | Đơn vị phân trang là hàng SQL hay đối tượng nghiệp vụ đúng như thiết kế |
| Trang sâu | Execution plan và thời gian đáp ứng chấp nhận được |

Quan sát SQL được gửi thật để xác nhận cú pháp phân trang và tham số. Nếu dùng nhiều hệ quản trị, kiểm tra từng dialect được hỗ trợ; mock Mapper không xác nhận được giới hạn hàng ở cơ sở dữ liệu.

Trong MyBatis, mỗi bộ tham số offset/limit khác nhau thường tạo truy vấn cache khác nhau. Không dựa vào cache để che một truy vấn trang sâu chưa được tối ưu, đặc biệt khi bộ lọc và số trang tạo rất nhiều tổ hợp.

## 13. Nguyên tắc triển khai

Viết phân trang ngay trong SQL theo đúng dialect, bind giá trị qua `#{...}`, kiểm soát đầu vào và dùng thứ tự có khóa phân xử duy nhất. Nếu cần tổng số phần tử, bảo đảm count cùng đơn vị dữ liệu và cùng điều kiện lọc.

Sau đó đo chi phí trên dữ liệu thực tế, nhất là offset sâu và truy vấn JOIN. Khi mô hình điều hướng hoặc yêu cầu nhất quán vượt khả năng phù hợp của offset, hãy thay đổi chiến lược phân trang theo nhu cầu của luồng dữ liệu.
