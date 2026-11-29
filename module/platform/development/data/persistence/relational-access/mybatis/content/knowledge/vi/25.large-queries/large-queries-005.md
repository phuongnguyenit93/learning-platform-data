# Chọn thứ tự ổn định khi kết quả có giá trị trùng

Một truy vấn có `ORDER BY` vẫn có thể chưa xác định đầy đủ thứ tự của các hàng. Nếu nhiều hàng bằng nhau trên tất cả biểu thức sắp xếp, cơ sở dữ liệu không có nghĩa vụ trả chúng theo một thứ tự phụ mà ứng dụng tự suy đoán.

Trong MyBatis, điều này ảnh hưởng trực tiếp đến phân trang, cursor, xuất dữ liệu và thứ tự các phần tử được ánh xạ vào danh sách. Cách xử lý cơ bản là giữ các tiêu chí nghiệp vụ rồi bổ sung khóa phân xử để mỗi hàng kết quả có vị trí xác định trong một tập dữ liệu cố định.

## 1. ORDER BY một cột không duy nhất chưa đủ

Giả sử dữ liệu đơn hàng:

| id | created_at | total_amount |
|---:|---|---:|
| 104 | 2026-01-10 09:00:00 | 300 |
| 105 | 2026-01-10 09:00:00 | 200 |
| 106 | 2026-01-10 09:00:00 | 500 |
| 107 | 2026-01-10 09:01:00 | 100 |

Truy vấn:

```sql
SELECT id, created_at, total_amount
FROM purchase_order
ORDER BY created_at DESC;
```

Đơn 107 đứng trước ba đơn có thời gian 09:00. Nhưng thứ tự giữa 104, 105 và 106 chưa được câu SQL xác định.

Cả hai kết quả sau đều phù hợp với điều kiện sắp xếp:

```text
107, 106, 105, 104
107, 104, 106, 105
```

Không nên dựa vào việc trong vài lần chạy, cơ sở dữ liệu tình cờ trả chúng theo `id`. Kế hoạch thực thi, cách dùng index hoặc quá trình xử lý có thể thay đổi mà không vi phạm hợp đồng SQL.

## 2. Bổ sung khóa phân xử duy nhất

Nếu `id` là khóa duy nhất của các hàng kết quả, có thể viết:

```sql
SELECT id, created_at, total_amount
FROM purchase_order
ORDER BY created_at DESC, id DESC;
```

Thứ tự lúc này là:

```text
107, 106, 105, 104
```

Quy tắc được đọc từ trái sang phải:

1. So sánh `created_at`, thời gian lớn hơn đứng trước.
2. Nếu `created_at` bằng nhau, so sánh `id`, ID lớn hơn đứng trước.

Không bắt buộc tiêu chí phụ phải cùng chiều với tiêu chí chính. `created_at DESC, id ASC` cũng có thể xác định thứ tự nếu đó là quy tắc mong muốn. Điều quan trọng là ứng dụng chọn và áp dụng một quy tắc nhất quán.

### 2.1. Giữ ý nghĩa nghiệp vụ trước, phân xử sau

Nếu yêu cầu là “ưu tiên tổng tiền cao nhất”, thêm `id` không có nghĩa đổi thành sắp xếp chủ yếu theo ID:

```sql
ORDER BY total_amount DESC, id ASC
```

`total_amount` vẫn quyết định trước; `id` chỉ phân xử các đơn có cùng tổng tiền. Viết ngược thành `ORDER BY id ASC, total_amount DESC` sẽ tạo một ý nghĩa khác.

## 3. Khóa duy nhất phải xét trên tập kết quả

Một cột là khóa chính của bảng chưa chắc duy nhất trong kết quả truy vấn sau JOIN hoặc biến đổi.

| Dạng kết quả | Ví dụ khóa phân xử phù hợp cần xem xét |
|---|---|
| Một hàng cho mỗi đơn hàng | `order.id` |
| Khóa chính gồm nhiều cột | Toàn bộ tổ hợp khóa cần thiết |
| Một hàng cho mỗi dòng hàng sau JOIN | `order.id` cùng `item.id` nếu tổ hợp đó xác định hàng |
| Kết quả tổng hợp | Các khóa nhóm phân biệt từng hàng tổng hợp |
| Hợp nhất nhiều nguồn có ID trùng | Thêm định danh nguồn cùng khóa trong nguồn |

Ví dụ JOIN một-nhiều:

```sql
SELECT o.id AS order_id, i.id AS item_id, o.created_at
FROM purchase_order o
JOIN order_item i ON i.order_id = o.id
ORDER BY o.created_at DESC, o.id DESC, i.id ASC;
```

`o.id` có thể lặp lại vì một đơn có nhiều item. Thêm `i.id` xác định thứ tự trong nhóm item theo giả định khóa của dữ liệu này.

Với kết quả tổng hợp:

```sql
SELECT category_id, status, COUNT(*) AS order_count
FROM purchase_order
GROUP BY category_id, status
ORDER BY order_count DESC, category_id ASC, status ASC;
```

Tiêu chí phụ dựa trên khóa nhóm. Không tùy tiện thêm một `id` của hàng gốc vốn không phải dữ liệu hợp lệ của kết quả tổng hợp.

Tương tự, thêm ID vào một truy vấn `DISTINCT` có thể làm thay đổi ý nghĩa loại trùng. Cần xác định đơn vị kết quả trước rồi mới chọn khóa phân xử.

## 4. Vì sao phân trang dễ lộ lỗi hơn?

Giả sử kích thước trang là 2 và nhiều hàng có cùng `created_at`. Hai truy vấn độc lập:

```sql
ORDER BY created_at DESC
LIMIT 2 OFFSET 0;
```

```sql
ORDER BY created_at DESC
LIMIT 2 OFFSET 2;
```

Nếu thứ tự bên trong nhóm bằng nhau không được xác định, một hàng có thể xuất hiện ở cả hai trang hoặc một hàng không xuất hiện trong hai trang mà người gọi vừa đọc. Không cần có thêm dữ liệu mới thì điều này mới có thể xảy ra; bản thân hợp đồng thứ tự đã chưa đầy đủ.

Thêm cùng khóa phân xử ở mọi trang:

```sql
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

Các ký hiệu `:limit` và `:offset` ở đây chỉ minh họa tham số. Trong XML MyBatis, dùng `#{limit}` và `#{offset}`.

Thứ tự của trang đầu và các trang sau phải là cùng một quy tắc. Không để một nhánh SQL động vô tình bỏ `id` hoặc đổi chiều chỉ ở một nhóm request.

## 5. Viết Mapper với hợp đồng thứ tự rõ ràng

```java
public interface OrderMapper {
    List<OrderRow> findPage(@Param("limit") int limit,
                            @Param("offset") long offset);
}
```

```xml
<select id="findPage" resultType="example.order.OrderRow">
    SELECT id,
           order_code AS orderCode,
           created_at AS createdAt,
           total_amount AS totalAmount
    FROM purchase_order
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit} OFFSET #{offset}
</select>
```

Ví dụ giả định dialect hỗ trợ `LIMIT/OFFSET`, model có các thuộc tính phù hợp và statement nằm trong namespace đúng của interface. Các alias cột giúp thể hiện rõ thuộc tính kết quả trong ví dụ.

Danh sách MyBatis nhận được phản ánh thứ tự hàng của truy vấn theo cách ánh xạ được sử dụng. MyBatis không tự thêm `ORDER BY id` cho statement và không tự biết quy tắc phân xử của nghiệp vụ.

Nếu hợp đồng service cam kết thứ tự, nên coi câu `ORDER BY` là một phần của API dữ liệu cần được bảo vệ khi sửa SQL.

## 6. Khi cho phép người dùng chọn kiểu sắp xếp

Không ghép trực tiếp một chuỗi do người gọi cung cấp vào `ORDER BY` bằng `${sort}`. Tên cột và hướng sắp xếp cần được ánh xạ qua danh sách lựa chọn được kiểm soát.

Ví dụ SQL động với các nhánh cố định:

```xml
<select id="findPage" resultType="example.order.OrderRow">
    SELECT id,
           order_code AS orderCode,
           created_at AS createdAt,
           total_amount AS totalAmount
    FROM purchase_order
    ORDER BY
    <choose>
        <when test="sort == 'oldest'">
            created_at ASC, id ASC
        </when>
        <when test="sort == 'highestAmount'">
            total_amount DESC, id DESC
        </when>
        <otherwise>
            created_at DESC, id DESC
        </otherwise>
    </choose>
    LIMIT #{limit} OFFSET #{offset}
</select>
```

Mapper tương ứng cần có tham số `@Param("sort") String sort` cùng limit và offset. Ứng dụng cũng nên kiểm tra lựa chọn hợp lệ ở đầu vào.

Mọi nhánh đều có khóa phân xử. Việc chỉ thêm `id` vào nhánh mặc định nhưng quên ở nhánh “tổng tiền cao nhất” vẫn để lại hành vi phân trang chưa xác định trong nhánh đó.

Không dùng `ORDER BY #{columnName}` để kỳ vọng bind một tên cột động. Placeholder giá trị không có cùng vai trò với cú pháp định danh SQL; dùng các nhánh hoặc ánh xạ được kiểm soát.

## 7. Null là một phần của quy tắc thứ tự

Các cơ sở dữ liệu có thể xử lý vị trí null khác nhau trong thứ tự tăng hoặc giảm. Nếu nghiệp vụ yêu cầu “ngày chưa xác định luôn nằm cuối”, nên thể hiện rõ.

Một cách viết dùng `CASE`:

```sql
ORDER BY CASE WHEN published_at IS NULL THEN 1 ELSE 0 END ASC,
         published_at DESC,
         id DESC
```

Quy tắc gồm ba tầng:

1. Các hàng có `published_at` khác null đứng trước.
2. Trong nhóm có thời gian, thời gian mới hơn đứng trước.
3. Nếu vẫn bằng nhau, dùng ID để phân xử; nhóm null cũng được phân xử bằng ID.

Một số dialect hỗ trợ `NULLS FIRST` hoặc `NULLS LAST`, nhưng không nên giả định cú pháp đó có trên mọi hệ quản trị. Chọn cú pháp tương ứng và kiểm tra execution plan nếu biểu thức bổ sung ảnh hưởng cách dùng index.

Khi xây cursor, cũng cần mang theo ý nghĩa null của khóa sắp xếp. So sánh thông thường với null không tự tạo ra cùng điều kiện “sau hàng cuối trang” như với giá trị khác null.

## 8. Chuỗi ký tự và collation cũng có thể tạo nhóm bằng nhau

Sắp xếp theo tên thường chịu quy tắc collation của cơ sở dữ liệu. Hai chuỗi khác nhau trong Java có thể được xem là bằng nhau ở mức so sánh dùng trong SQL, chẳng hạn khi collation không phân biệt hoa/thường hoặc một số dấu.

```sql
ORDER BY customer_name ASC, id ASC
```

ID vẫn giúp phân xử các hàng mà tên được so sánh bằng nhau. Nếu nghiệp vụ yêu cầu một quy tắc ngôn ngữ hoặc phân biệt ký tự cụ thể, cần chọn collation phù hợp, không chỉ thêm ID rồi coi yêu cầu ngôn ngữ đã được giải quyết.

Đừng sắp xếp lại dữ liệu bằng một comparator Java khác quy tắc SQL sau khi đã phân trang. Comparator có thể nhìn thấy một thứ tự khác trong phạm vi trang, nhưng không có những hàng ở ngoài trang để dựng lại đúng toàn bộ thứ tự mong muốn.

Tương tự, nếu sắp theo một biểu thức như `LOWER(name)` hoặc một giá trị tính toán, khóa cursor và các giả định hiệu năng phải dựa trên biểu thức thực sự được dùng, không chỉ dựa trên cột gốc.

## 9. Cursor phải dùng đủ các thành phần của thứ tự

Với thứ tự:

```sql
ORDER BY created_at DESC, id DESC
```

chỉ giữ `lastCreatedAt` là chưa đủ khi nhiều hàng có cùng thời gian. Điều kiện trang tiếp theo có thể là:

```sql
WHERE created_at < :lastCreatedAt
   OR (created_at = :lastCreatedAt AND id < :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
```

Ví dụ giả định thời gian không null và khóa duy nhất theo ID. Trang tiếp theo gồm những hàng có thời gian nhỏ hơn, hoặc cùng thời gian nhưng ID nhỏ hơn hàng cuối đã đọc.

Nếu dùng `<=` cho nhánh ID cuối, hàng cuối trang trước có thể bị đọc lại. Nếu bỏ nhánh bằng thời gian và chỉ dùng `created_at < ...`, những hàng còn lại cùng thời gian có thể bị bỏ qua.

Trong XML MyBatis, bind các giá trị bằng `#{...}` và escape toán tử `<` phù hợp, chẳng hạn `&lt;`. Khi có điều kiện lọc khác, đặt nhóm OR trong dấu ngoặc để không làm thay đổi logic lọc.

Với thứ tự trộn nhiều chiều tăng/giảm, điều kiện “đứng sau” phải tuân theo từng chiều. Không sao chép nguyên công thức của một thứ tự toàn giảm sang một thứ tự khác.

## 10. JOIN, resultMap và resultOrdered

Khi MyBatis ánh xạ nhiều hàng JOIN thành một đối tượng có collection, cần phân biệt:

- Thứ tự hàng SQL.
- Khóa nhận diện đối tượng trong `resultMap`.
- Thứ tự đối tượng gốc và các phần tử collection được dựng ra.

Khai báo `<id>` trong `resultMap` giúp MyBatis nhận diện đối tượng để hợp nhất các hàng phù hợp. Nó không tự thêm một quy tắc sắp xếp vào SQL.

Thuộc tính `resultOrdered="true"` cũng không yêu cầu cơ sở dữ liệu tự sắp xếp. Nó là thông tin cho MyBatis rằng dữ liệu đã được tổ chức theo cách phù hợp để xử lý các nhóm kết quả lồng nhau.

Ví dụ truy vấn cần giữ các hàng của cùng một đơn liền nhau và item theo ID:

```sql
ORDER BY o.created_at DESC, o.id DESC, i.id ASC
```

Nếu bật `resultOrdered` mà dữ liệu không có tính liên tục theo đối tượng gốc như đã cam kết, việc xử lý kết quả có thể không đúng mong muốn. Cần thiết kế SQL và `resultMap` cùng nhau.

Ngoài ra, phân trang trực tiếp hàng JOIN vẫn là phân trang hàng SQL, không tự thành phân trang số lượng đối tượng gốc. Thứ tự ổn định và đơn vị phân trang là hai yêu cầu khác nhau cần kiểm tra.

## 11. Thứ tự ổn định không đóng băng dữ liệu

Thêm khóa phân xử giúp xác định thứ tự trong một tập dữ liệu cố định. Nó không ngăn dữ liệu đổi giữa hai request.

| Vấn đề | Khóa phân xử duy nhất có giải quyết không? |
|---|---|
| Nhiều hàng có cùng timestamp và chưa xác định vị trí tương đối | Có, khi khóa bổ sung đủ phân biệt hàng |
| Một hàng mới được chèn trước ranh giới OFFSET | Không tự giải quyết |
| Một hàng đổi giá trị sắp xếp giữa hai lần đọc | Không tự giải quyết |
| Hai truy vấn đọc hai snapshot khác nhau | Không tự giải quyết |
| SQL trả nhiều hàng cho một đối tượng sau JOIN | Cần xác định lại khóa và đơn vị kết quả |

Với giao diện danh sách cập nhật liên tục, một mức thay đổi giữa các lần chuyển trang có thể được chấp nhận. Với xuất dữ liệu cần một phạm vi ổn định, cần chiến lược snapshot, giới hạn phạm vi hoặc điều kiện lựa chọn phù hợp.

Không xem việc thêm `id` vào `ORDER BY` như một thay thế cho thiết kế đồng thời và mức cô lập giao dịch.

## 12. Index và hiệu năng của tiêu chí phụ

Một thứ tự đầy đủ có thể cần index phù hợp với điều kiện lọc và các cột sắp xếp. Ví dụ truy vấn lọc một trạng thái rồi sắp theo `created_at DESC, id DESC` cần được đánh giá cùng những index hỗ trợ workload đó.

Không nên bỏ khóa phân xử chỉ vì kế hoạch hiện tại có thêm bước sort. Nếu hợp đồng cần thứ tự xác định, hãy tìm cách hỗ trợ nó bằng index, cấu trúc truy vấn hoặc chiến lược phân trang phù hợp.

Cũng không giả định mọi index bắt đầu bằng các cột `ORDER BY` đều tối ưu. Các điều kiện lọc, chiều sắp xếp, biểu thức, kích thước trang và thống kê dữ liệu đều có thể ảnh hưởng kế hoạch.

Đo trên cả dữ liệu có nhiều giá trị trùng và những trang ở vị trí khác nhau. Một tập dữ liệu mà mọi timestamp đều khác nhau có thể che mất yêu cầu thực tế về tie-breaker.

## 13. Thiết kế dữ liệu kiểm thử có chủ đích

Tạo dữ liệu mà nhóm bằng nhau vượt qua ranh giới trang. Ví dụ có 7 hàng cùng `created_at` nhưng kích thước trang chỉ là 3.

Kiểm tra những điều sau:

1. Toàn bộ kết quả có đúng thứ tự chính và phụ đã cam kết.
2. Ghép các trang trên dữ liệu cố định không thiếu hoặc lặp khóa kết quả.
3. Mỗi lựa chọn sắp xếp của SQL động đều có khóa phân xử đủ dùng.
4. Trường hợp null và chuỗi theo collation có hành vi đúng với yêu cầu.
5. Cursor đi qua hết một nhóm cùng thời gian mà không bỏ các hàng còn lại.
6. JOIN và `resultMap` giữ đúng nhóm đối tượng cùng thứ tự collection cần thiết.

Việc chạy cùng câu SQL nhiều lần rồi thấy cùng thứ tự chưa đủ chứng minh nó có hợp đồng xác định. Cần đọc chính các biểu thức `ORDER BY` và xác nhận chúng đủ phân biệt các hàng kết quả.

Trong kiểm thử MyBatis, cache có thể trả lại danh sách đã đọc và làm các lần gọi trông ổn định hơn thực tế. Muốn kiểm chứng đường thực thi SQL, dùng các phiên/ràng buộc cache phù hợp và quan sát truy vấn thật.

## 14. Quy tắc áp dụng

Xác định đơn vị kết quả, giữ tiêu chí sắp xếp nghiệp vụ ở phía trước rồi bổ sung khóa phân xử đủ duy nhất ở phía sau. Áp dụng cùng quy tắc trong mọi trang, mọi nhánh SQL động và mọi điều kiện cursor liên quan.

Sau đó kiểm tra null, collation, JOIN và thay đổi dữ liệu giữa các lần đọc theo yêu cầu cụ thể. MyBatis ánh xạ kết quả của SQL; thứ tự ổn định cần được thiết kế trong chính hợp đồng truy vấn.
