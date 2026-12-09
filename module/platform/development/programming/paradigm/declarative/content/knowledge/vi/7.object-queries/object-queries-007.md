# Projection, phân trang và hợp đồng của kết quả trả về

Truy vấn hướng đối tượng thường làm việc với entity, thuộc tính và quan hệ trong mô hình domain. Khi ứng dụng cần đọc dữ liệu, câu hỏi không chỉ là “lấy những đối tượng nào?” mà còn là “trả về những trường nào?”, “chia kết quả thành các trang ra sao?” và “người gọi được phép dựa vào những bảo đảm nào?”.

**Projection** xác định hình dạng dữ liệu được chọn. **Phân trang** giới hạn và tổ chức tập kết quả thành những phần có thể tiêu thụ. **Hợp đồng kết quả** quy định nội dung, thứ tự, metadata, giá trị thiếu và tính ổn định mà tầng gọi có thể mong đợi. Ba quyết định này cần được thiết kế cùng nhau vì chúng ảnh hưởng đến hiệu năng, ngữ nghĩa và khả năng tiến hóa của API.

Trong Java Persistence API (JPA), JPQL và Criteria API mô tả truy vấn trên entity model: tên entity, thuộc tính và quan hệ đối tượng. Spring Data JPA bổ sung các kiểu trả về như entity, interface projection, DTO, Page và Slice. Bài này dùng các công nghệ đó làm ví dụ để giải thích cách xây dựng kết quả có hình dạng rõ ràng và phân trang đúng ngữ nghĩa.

## 1. Truy vấn đối tượng và hình dạng kết quả

Trong SQL, truy vấn thường nêu bảng và cột vật lý. Trong JPQL, truy vấn thường nêu entity và thuộc tính của mô hình đối tượng. Ví dụ, Order là entity, customer là quan hệ và createdAt là thuộc tính Java; chúng không nhất thiết trùng tên bảng hoặc cột trong cơ sở dữ liệu.

~~~jpql
SELECT o
FROM Order o
WHERE o.status = :status
ORDER BY o.createdAt DESC
~~~

Truy vấn trên trả về các đối tượng Order thỏa điều kiện. Người viết mô tả tập entity mong muốn; provider chuyển truy vấn thành SQL và chọn cách thực thi phù hợp với mapping, dialect và DBMS.

Tuy nhiên, một màn hình danh sách có thể chỉ cần mã đơn, tên khách hàng, tổng tiền và thời điểm tạo. Tải toàn bộ entity Order cùng các quan hệ của nó có thể đọc nhiều cột hơn cần thiết, kích hoạt lazy loading hoặc đưa các đối tượng được quản lý vào persistence context dù ứng dụng chỉ định dạng dữ liệu để hiển thị.

Projection giải quyết việc chọn hình dạng kết quả ngay trong truy vấn. Thay vì trả entity đầy đủ, truy vấn có thể trả một tập trường hoặc một DTO chuyên dùng cho mục đích đọc.

## 2. Projection là gì?

Projection là phép chọn một phần dữ liệu từ kết quả truy vấn để tạo ra hình dạng đầu ra cụ thể. Nó trả lời câu hỏi: **người gọi cần nhìn thấy những dữ liệu nào cho tác vụ này?**

Giả sử entity Order có nhiều thuộc tính: địa chỉ giao hàng, ghi chú nội bộ, thông tin thanh toán, danh sách mặt hàng và các mốc trạng thái. Một bảng danh sách đơn hàng chỉ cần:

- Mã đơn hàng.
- Tên khách hàng.
- Tổng tiền.
- Thời điểm tạo.
- Trạng thái đơn hàng.

Projection cho phép truy vấn lấy đúng những trường đó. Kết quả gọn hơn, dễ kiểm soát hơn và ít gắn tầng trình bày với cấu trúc lưu trữ.

### 2.1. Trả entity

~~~java
List<Order> findByStatus(OrderStatus status);
~~~

Trả entity phù hợp khi tầng nghiệp vụ cần thao tác với đối tượng được quản lý, cập nhật thuộc tính và lưu thay đổi trong transaction. Entity có thể tham gia dirty checking, quan hệ lazy/eager và vòng đời persistence context.

Nhưng entity thường không phải hợp đồng trả về tốt cho API hoặc màn hình đọc. Nó có thể chứa trường nội bộ, quan hệ vòng, thuộc tính lazy hoặc cấu trúc thay đổi theo thiết kế domain. Việc tuần tự hóa entity trực tiếp còn có thể kích hoạt truy vấn bổ sung và gây lỗi khi persistence context đã đóng.

### 2.2. Interface projection

Spring Data JPA hỗ trợ interface projection dựa trên các getter:

~~~java
public interface OrderSummaryView {
    Long getId();
    String getCustomerName();
    BigDecimal getTotal();
    Instant getCreatedAt();
}
~~~

Một truy vấn có thể chọn các giá trị với alias tương ứng:

~~~java
@Query("""
    SELECT
        o.id AS id,
        c.name AS customerName,
        o.total AS total,
        o.createdAt AS createdAt
    FROM Order o
    JOIN o.customer c
    WHERE o.status = :status
    """)
List<OrderSummaryView> findSummaries(OrderStatus status);
~~~

Các alias cần khớp với tên thuộc tính mà projection mong đợi. Projection dạng interface giúp khai báo hợp đồng đọc ngắn gọn, đặc biệt khi dùng Spring Data repository.

Projection lồng nhau có thể tiện khi cần một phần dữ liệu từ quan hệ, nhưng không nên giả định rằng nó luôn chỉ tải đúng một vài cột. Tùy cấu trúc projection và cách triển khai, đường dẫn quan hệ có thể làm phát sinh join hoặc tải thêm cấu trúc liên quan. Hãy xem SQL được sinh ra và đo số truy vấn thực tế.

### 2.3. DTO projection bằng constructor expression

Một DTO là kiểu dữ liệu được thiết kế để truyền kết quả. Với JPQL, constructor expression có thể tạo DTO trực tiếp:

~~~java
public record OrderSummary(
    Long id,
    String customerName,
    BigDecimal total,
    Instant createdAt
) {}
~~~

~~~java
@Query("""
    SELECT new com.example.read.OrderSummary(
        o.id,
        c.name,
        o.total,
        o.createdAt
    )
    FROM Order o
    JOIN o.customer c
    WHERE o.status = :status
    """)
List<OrderSummary> findSummaries(OrderStatus status);
~~~

JPQL cần tên lớp đầy đủ trong constructor expression. Kiểu DTO phải có constructor phù hợp với thứ tự và kiểu của các biểu thức được chọn. Record Java có thể dùng khi phiên bản Java và cấu hình dự án hỗ trợ.

DTO projection tách hình dạng dữ liệu trả về khỏi entity. Nó phù hợp với danh sách, báo cáo, API đọc và truy vấn tổng hợp. DTO được tạo để mang dữ liệu; nó không tự trở thành entity được quản lý trong persistence context.

### 2.4. Chọn projection theo mục đích

| Hình thức | Khi phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Entity | Cần nghiệp vụ trên đối tượng, cập nhật và dirty checking | Có thể tải nhiều dữ liệu, quan hệ lazy và trạng thái persistence |
| Interface projection | Cần một tập getter nhỏ, đơn giản | Alias, projection lồng nhau và SQL sinh ra cần được kiểm tra |
| DTO/class/record projection | Cần hợp đồng đọc rõ ràng, ổn định | Constructor và kiểu dữ liệu phải khớp truy vấn |
| Scalar projection | Cần một hoặc vài giá trị như count, sum hoặc mã định danh | Người gọi phải hiểu chính xác ý nghĩa từng giá trị |
| Tuple/map projection | Cần kết quả linh hoạt hoặc truy vấn động | Ít an toàn kiểu hơn DTO và dễ phụ thuộc tên alias |

Không có một loại projection phù hợp cho mọi truy vấn. Hãy chọn dựa trên nhu cầu của người gọi, vòng đời dữ liệu và chi phí thực thi.

## 3. Projection là hợp đồng của kết quả

Một projection không chỉ là tối ưu số cột. Nó xác định dữ liệu mà tầng gọi được phép phụ thuộc vào.

Ví dụ, OrderSummary có thể cam kết:

- id là định danh đơn hàng.
- customerName là tên khách hàng tại thời điểm truy vấn.
- total là tổng tiền theo quy tắc tính tiền của hệ thống.
- createdAt là thời điểm tạo theo quy ước múi giờ của ứng dụng.

Nếu tầng gọi chỉ cần tên hiển thị, không nên buộc nó hiểu toàn bộ entity Customer. Nếu sau này entity thêm trường nội bộ, hợp đồng OrderSummary vẫn có thể giữ nguyên.

### 3.1. Không trả entity chỉ để lấy một vài trường

Khi trả entity cho danh sách đọc, ứng dụng có thể gặp:

- Nhiều cột được tải dù không dùng.
- Quan hệ lazy được truy cập trong vòng lặp, tạo N+1 queries.
- Tuần tự hóa vô tình đi theo quan hệ sâu hoặc vòng.
- Thay đổi entity làm ảnh hưởng API.
- Persistence context giữ nhiều đối tượng hơn cần thiết.

Projection DTO giúp thể hiện rõ dữ liệu cần trả và giảm sự phụ thuộc vào graph entity. Tuy nhiên, projection không tự đảm bảo truy vấn nhanh: join, điều kiện lọc, index và số hàng vẫn quyết định chi phí. Cần đo SQL thực tế.

### 3.2. Giá trị NULL và dữ liệu không có quan hệ

Nếu truy vấn dùng LEFT JOIN để giữ Order ngay cả khi không có Customer, trường customerName trong DTO có thể là NULL:

~~~jpql
SELECT new com.example.read.OrderSummary(
    o.id, c.name, o.total, o.createdAt
)
FROM Order o
LEFT JOIN o.customer c
WHERE o.status = :status
~~~

DTO và API phải xác định trường đó có thể thiếu hay không. Nếu nghiệp vụ yêu cầu tên luôn có, có thể dùng INNER JOIN hoặc ràng buộc dữ liệu phù hợp. Nếu khách hàng có thể bị xóa mềm hoặc chưa được gắn, hãy biểu diễn trạng thái thiếu rõ ràng.

COALESCE có thể cung cấp giá trị mặc định:

~~~jpql
SELECT COALESCE(c.name, 'Khách hàng chưa xác định')
FROM Order o
LEFT JOIN o.customer c
~~~

Chỉ dùng mặc định khi nó có đúng ý nghĩa nghiệp vụ. Thay NULL bằng chuỗi rỗng có thể làm mất sự khác biệt giữa “không có dữ liệu” và “có dữ liệu nhưng nội dung rỗng”.

### 3.3. Projection có aggregate

Projection cũng có thể trả kết quả tổng hợp thay vì từng entity:

~~~java
public record CustomerSpend(
    Long customerId,
    BigDecimal totalSpent,
    Long orderCount
) {}
~~~

~~~jpql
SELECT new com.example.read.CustomerSpend(
    c.id,
    SUM(o.total),
    COUNT(o)
)
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
GROUP BY c.id
HAVING SUM(o.total) >= :minimum
~~~

Ở đây, mỗi kết quả đại diện cho một khách hàng và các giá trị tổng hợp. Hợp đồng cần xác định rõ phạm vi đơn hàng được tính, cách xử lý khách hàng không có đơn và kiểu dữ liệu trả về của aggregate. Nếu muốn giữ cả khách không có đơn, cần cân nhắc LEFT JOIN và cách xử lý SUM/COUNT trên nhóm rỗng.

### 3.4. Projection không thay thế quy tắc phân quyền

Một DTO không có trường nhạy cảm giúp giảm nguy cơ lộ dữ liệu qua serialization, nhưng nó không tự bảo vệ quyền truy cập. Điều kiện tenant, quyền sở hữu và chính sách truy cập vẫn phải được áp dụng trong truy vấn hoặc lớp bảo mật phù hợp.

Ví dụ, truy vấn theo mã đơn hàng nên giới hạn theo tenant hoặc phạm vi quyền của người gọi. Không nên lấy DTO rộng rồi dựa vào tầng giao diện để ẩn trường hoặc hàng không được phép xem. Điều kiện phân quyền phải nằm ở ranh giới đáng tin cậy.

## 4. Phân trang là gì và vì sao cần hợp đồng rõ ràng?

Phân trang chia một tập kết quả lớn thành các phần nhỏ. Nó giúp giới hạn lượng dữ liệu tải về, giảm bộ nhớ và hỗ trợ giao diện hoặc API tiêu thụ theo từng bước.

Một hợp đồng phân trang cần xác định:

- Kích thước trang tối đa và mặc định.
- Cách đánh số trang hoặc cách tạo cursor.
- Thứ tự kết quả.
- Metadata có trả tổng số bản ghi hay không.
- Hành vi khi trang rỗng hoặc chỉ số trang vượt phạm vi.
- Cách dữ liệu mới được thêm hoặc xóa ảnh hưởng đến trang kế tiếp.

Không có thứ tự ổn định thì “trang 2” không có ý nghĩa đáng tin cậy. Một truy vấn không có ORDER BY có thể trả các hàng theo thứ tự khác nhau giữa những lần chạy, kể cả khi dữ liệu không đổi.

## 5. Offset pagination

Offset pagination bỏ qua một số lượng hàng rồi lấy một số lượng tiếp theo. Trong Spring Data, có thể dùng Pageable:

~~~java
Pageable pageable = PageRequest.of(
    pageNumber,
    pageSize,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<OrderSummary> result =
    repository.findSummaries(status, pageable);
~~~

Về ý nghĩa, truy vấn tương đương với việc sắp xếp rồi bỏ qua các hàng thuộc những trang trước và lấy pageSize hàng tiếp theo. Provider sẽ chuyển yêu cầu này thành cơ chế phân trang của DBMS, thường là LIMIT/OFFSET hoặc cú pháp tương ứng.

### 5.1. Luôn có thứ tự xác định

Chỉ sắp xếp theo createdAt có thể chưa đủ vì nhiều đơn hàng có thể cùng thời điểm. Thêm id làm tiêu chí phụ giúp thứ tự toàn phần ổn định:

~~~jpql
ORDER BY o.createdAt DESC, o.id DESC
~~~

Nếu hai hàng có cùng mọi khóa sắp xếp, DBMS có quyền trả chúng theo thứ tự bất kỳ. Một khóa duy nhất làm tie-breaker giúp xác định vị trí từng hàng.

Thứ tự phải được áp dụng nhất quán ở mọi trang. Không nên lấy trang đầu theo createdAt rồi trang sau theo id, hoặc thay đổi thứ tự ngầm giữa các lần gọi.

### 5.2. Ưu điểm và giới hạn của offset

Offset phù hợp khi:

- Người dùng cần nhảy đến trang số bất kỳ.
- Tập dữ liệu vừa phải.
- Truy vấn có chỉ mục hỗ trợ sắp xếp và lọc.
- Hệ thống chấp nhận sự dịch chuyển vị trí khi dữ liệu thay đổi.

Offset lớn có thể tốn chi phí vì DBMS vẫn phải xác định và bỏ qua nhiều hàng trước vị trí cần lấy. Nếu người dùng đi từ trang này sang trang kế tiếp trong một bảng rất lớn, chi phí này có thể tăng theo độ sâu của trang.

Ngoài ra, offset không tạo snapshot tự động. Giả sử trang đầu trả các hàng từ A đến J. Trước khi lấy trang thứ hai, một hàng mới được thêm lên đầu danh sách. Với cùng offset, một hàng đã thấy có thể xuất hiện lại ở trang sau; hoặc một hàng bị bỏ qua khi có bản ghi bị xóa phía trước vị trí hiện tại.

### 5.3. Page, Slice và List trong Spring Data

Spring Data JPA cung cấp một số kiểu kết quả phổ biến:

| Kiểu trả về | Nội dung | Chi phí/ý nghĩa |
|---|---|---|
| Page<T> | Nội dung trang cùng tổng số phần tử và tổng số trang | Thường cần thêm count query để tính tổng |
| Slice<T> | Nội dung trang và thông tin còn trang tiếp theo hay không | Có thể lấy thêm một hàng để xác định hasNext, không cần tổng toàn bộ |
| List<T> với Pageable | Nội dung bị giới hạn theo yêu cầu phân trang | Không có metadata Page/Slice đầy đủ |
| List<T> không phân trang | Toàn bộ kết quả | Có nguy cơ tải lượng dữ liệu lớn |

Dùng Page khi giao diện thực sự cần tổng số kết quả hoặc tổng số trang. Dùng Slice khi chỉ cần biết còn dữ liệu để tải tiếp. Nếu tổng số bản ghi rất tốn kém hoặc không cần thiết, không nên yêu cầu count chỉ để hiển thị một nút “Tải thêm”.

### 5.4. Count query phải đếm đúng đơn vị kết quả

Khi dùng Page, Spring Data có thể suy ra count query hoặc dùng truy vấn count được khai báo riêng. Với truy vấn join một-nhiều, count có thể đếm hàng join thay vì số entity hoặc DTO logic mà người dùng thấy.

Ví dụ, nếu một đơn hàng có nhiều dòng hàng, truy vấn nối Order với OrderItem có thể tạo nhiều hàng trung gian cho một Order. Khi đó, count cần đếm đơn hàng duy nhất:

~~~jpql
SELECT COUNT(DISTINCT o.id)
FROM Order o
JOIN o.items i
WHERE i.product.id = :productId
~~~

Với truy vấn DTO tổng hợp có GROUP BY hoặc HAVING, count query có thể cần đếm số nhóm sau khi áp dụng cùng điều kiện. Không nên giả định rằng count của bảng gốc luôn bằng số phần tử của projection.

Khi truy vấn phức tạp, khai báo countQuery tường minh giúp kiểm soát ý nghĩa và tránh việc framework suy luận sai hoặc tạo SQL không phù hợp. Nội dung count phải dùng cùng phạm vi lọc và phân quyền như truy vấn lấy nội dung.

## 6. Keyset pagination (seek pagination)

Keyset pagination dùng giá trị của hàng cuối cùng ở trang hiện tại làm mốc để tìm trang tiếp theo. Thay vì bỏ qua một số lượng hàng lớn, truy vấn yêu cầu các hàng đứng sau cursor theo thứ tự đã định.

Giả sử sắp xếp đơn hàng mới nhất trước theo cặp (createdAt, id). Sau khi trả một trang, cursor lưu createdAt và id của hàng cuối cùng. Trang kế tiếp có điều kiện:

~~~jpql
SELECT new com.example.read.OrderSummary(
    o.id, c.name, o.total, o.createdAt
)
FROM Order o
JOIN o.customer c
WHERE o.status = :status
  AND (
      o.createdAt < :cursorCreatedAt
      OR (
          o.createdAt = :cursorCreatedAt
          AND o.id < :cursorId
      )
  )
ORDER BY o.createdAt DESC, o.id DESC
~~~

Ứng dụng lấy tối đa pageSize + 1 hàng. Nếu có hàng dư, có trang kế tiếp; trả pageSize hàng và tạo cursor từ hàng cuối cùng được trả. Đây là cách triển khai phổ biến, nhưng câu lệnh cụ thể cần điều chỉnh theo hướng sắp xếp và khả năng của DBMS.

### 6.1. Cursor phải chứa đủ khóa sắp xếp

Nếu thứ tự là createdAt DESC, id DESC, cursor phải chứa cả hai giá trị. Chỉ lưu createdAt là chưa đủ khi nhiều hàng có cùng timestamp. Nếu có thêm tiêu chí sắp xếp, cursor phải mang các giá trị cần thiết để xác định vị trí duy nhất.

Các trường dùng cho cursor nên ổn định trong suốt quá trình duyệt. Nếu một trường sắp xếp bị cập nhật sau khi trang trước được đọc, hàng có thể di chuyển qua ranh giới cursor. Với dữ liệu cần thứ tự lịch sử, nên dùng khóa thời gian bất biến hoặc xác định rõ hành vi khi dữ liệu thay đổi.

### 6.2. Ưu điểm và giới hạn

Keyset pagination thường phù hợp với:

- Dòng sự kiện, lịch sử giao dịch và danh sách lớn.
- Tải tiếp theo thứ tự thời gian hoặc khóa tăng dần.
- Trường hợp cần hiệu năng ổn định hơn ở các trang sâu.
- API dạng “tiếp theo” thay vì nhảy đến trang số bất kỳ.

Nó không thuận tiện cho việc nhảy trực tiếp đến trang 50 vì không có offset xác định vị trí. Người dùng cũng không nhận tổng số trang tự nhiên nếu hệ thống không chạy một phép đếm riêng.

### 6.3. Chỉ mục nên phù hợp với predicate và thứ tự

Nếu truy vấn lọc theo status và sắp xếp theo createdAt, id, một chỉ mục kết hợp có thể hữu ích:

~~~sql
CREATE INDEX idx_orders_status_created_id
ON orders (status, created_at DESC, id DESC);
~~~

Đây là ví dụ SQL vật lý; cú pháp và khả năng tận dụng hướng sắp xếp tùy DBMS. Cần xem execution plan và đo trên dữ liệu thực tế. Chỉ mục quá rộng cũng làm tăng chi phí ghi và dung lượng lưu trữ.

## 7. Tránh lỗi phân trang khi join quan hệ nhiều

Một vấn đề quan trọng trong ORM là phân trang entity khi truy vấn fetch một collection.

Giả sử mỗi Order có nhiều OrderItem. Truy vấn:

~~~jpql
SELECT DISTINCT o
FROM Order o
LEFT JOIN FETCH o.items
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
~~~

có thể tạo nhiều hàng SQL cho cùng một Order vì mỗi dòng mặt hàng tạo một hàng kết quả join. Nếu áp dụng giới hạn trang trên những hàng SQL đó, giới hạn có thể cắt giữa các dòng con của một đơn hàng.

JPA không xác định hành vi phân trang khi kết hợp giới hạn kết quả với collection fetch join theo cách có thể dựa vào portable semantics. Tùy provider, nó có thể tải nhiều hàng rồi phân trang trong bộ nhớ, phát cảnh báo hoặc có hành vi riêng. Cần kiểm tra tài liệu provider và SQL thực tế; không nên giả định DISTINCT giải quyết được vấn đề.

### 7.1. Cách tiếp cận hai bước

Một mẫu phổ biến là phân trang ID của entity trước, sau đó tải dữ liệu liên quan cho những ID đó:

Bước một, lấy trang ID:

~~~jpql
SELECT o.id
FROM Order o
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
~~~

Bước hai, tải các entity hoặc projection cần thiết:

~~~jpql
SELECT DISTINCT o
FROM Order o
LEFT JOIN FETCH o.items
WHERE o.id IN :ids
~~~

Kết quả bước hai có thể không giữ thứ tự của danh sách ID. Nếu hợp đồng cần thứ tự ban đầu, hãy sắp xếp lại theo danh sách ID đã lấy hoặc truy vấn lại theo tiêu chí sắp xếp. Hai bước nên chạy trong một transaction với mức nhất quán phù hợp nếu dữ liệu có thể thay đổi giữa chúng.

Với danh sách đọc, một DTO projection có thể tốt hơn việc fetch cả collection. Có thể truy vấn riêng phần tổng hợp hoặc số lượng mặt hàng, tránh tải toàn bộ graph entity.

### 7.2. Batch fetching và EntityGraph

Batch fetching có thể giảm số lượng truy vấn khi cần tải quan hệ theo nhóm. EntityGraph cho phép chỉ định quan hệ cần fetch cho một truy vấn. Đây là công cụ điều khiển tải dữ liệu, không phải hợp đồng projection.

Khi kết hợp EntityGraph hoặc batch fetch với phân trang, vẫn cần kiểm tra xem collection có bị join thành nhiều hàng hay không và provider xử lý giới hạn ra sao. Không có annotation nào tự động bảo đảm mọi dạng phân trang đều hiệu quả.

## 8. Hợp đồng phân trang cho API

Một API phân trang cần định nghĩa rõ hình dạng phản hồi. Với Page, một cấu trúc có thể là:

~~~json
{
  "items": [
    {
      "id": 981,
      "customerName": "Nguyen An",
      "total": 1250000,
      "createdAt": "2026-10-12T08:30:00Z"
    }
  ],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 145,
    "totalPages": 8,
    "hasNext": true
  },
  "sort": [
    "createdAt,DESC",
    "id,DESC"
  ]
}
~~~

Hợp đồng nên làm rõ:

- Page number bắt đầu từ 0 hay 1.
- Size mặc định và size tối đa.
- Tổng phần tử là chính xác tại snapshot nào hay chỉ là kết quả count tại thời điểm truy vấn.
- Trang vượt phạm vi trả danh sách rỗng hay lỗi.
- Sort mặc định và thứ tự tie-breaker.
- Các trường nullable và cách biểu diễn thời gian.
- Điều kiện lọc nào được giữ nhất quán giữa các trang.

Không nên để người dùng API phải suy đoán page number bắt đầu từ đâu hoặc một trang rỗng có nghĩa là hết dữ liệu hay tham số không hợp lệ.

### 8.1. Cursor API có hợp đồng khác

Với keyset pagination, phản hồi có thể gồm:

~~~json
{
  "items": [
    {
      "id": 981,
      "customerName": "Nguyen An",
      "total": 1250000,
      "createdAt": "2026-10-12T08:30:00Z"
    }
  ],
  "nextCursor": "eyJjcmVhdGVkQXQiOi..."
}
~~~

Cursor nên được xem là token opaque: client gửi lại nguyên vẹn, không tự diễn giải hoặc sửa các giá trị bên trong. Server cần kiểm tra cursor có hợp lệ với loại truy vấn, bộ lọc và thứ tự đang yêu cầu hay không. Nếu cursor chứa dữ liệu nhạy cảm hoặc có thể bị sửa để thay đổi truy vấn, cần ký hoặc mã hóa theo yêu cầu bảo mật.

Cursor không thay thế kiểm tra quyền truy cập. Dù cursor được ký, server vẫn phải áp dụng tenant scope và authorization cho mỗi request. Token chỉ giúp tiếp tục vị trí đọc; nó không cấp quyền xem dữ liệu.

### 8.2. Bộ lọc và sắp xếp là một phần của hợp đồng

Nếu người dùng có thể lọc theo trạng thái, thời gian hoặc khách hàng, mọi trang phải sử dụng cùng bộ lọc. Nếu filter thay đổi giữa trang đầu và trang kế tiếp, kết quả không còn là một lần duyệt tập dữ liệu nhất quán.

Không nên nối trực tiếp tên cột tùy ý từ request vào câu truy vấn. Giá trị lọc nên được bind bằng tham số; tên trường sort nên được ánh xạ qua allowlist các thuộc tính được hỗ trợ. Điều này vừa kiểm soát bề mặt truy vấn vừa giúp API có hành vi xác định.

### 8.3. Count và nội dung có thể quan sát ở các thời điểm khác nhau

Page thường cần một truy vấn lấy nội dung và một count query. Nếu dữ liệu thay đổi giữa hai truy vấn, totalElements có thể không khớp chính xác với tập hàng vừa trả. Mức nhất quán phụ thuộc transaction isolation và DBMS.

Hợp đồng cần xác định mức chính xác cần thiết. Với báo cáo yêu cầu snapshot nhất quán, có thể cần transaction ở mức cô lập phù hợp hoặc một snapshot dữ liệu. Với feed cập nhật liên tục, tổng số chỉ mang tính tham khảo có thể phù hợp hơn.

## 9. Hợp đồng kết quả và khả năng tiến hóa

Projection giúp tách hợp đồng đọc khỏi entity model, nhưng hợp đồng vẫn cần được quản lý như một API.

### 9.1. Tên và ý nghĩa trường phải ổn định

Một trường total cần định nghĩa là tổng trước thuế, sau thuế, đã trừ hoàn tiền hay chỉ tổng các dòng hàng. Một trường createdAt cần xác định múi giờ và định dạng. Tên trường giống nhau nhưng ý nghĩa thay đổi có thể phá vỡ client dù kiểu dữ liệu không đổi.

DTO nên phản ánh ngôn ngữ của use case hoặc API, không nhất thiết sao chép tên thuộc tính nội bộ của entity. Có thể đổi mapping bên trong mà giữ nguyên DTO khi ý nghĩa bên ngoài vẫn như cũ.

### 9.2. Thêm, bỏ và thay đổi trường

Thêm một trường nullable thường dễ tương thích hơn việc đổi kiểu hoặc đổi ý nghĩa trường hiện có. Bỏ trường, đổi tên, thay đổi nullability hoặc thay đổi thứ tự sắp xếp có thể ảnh hưởng client.

Nếu API cần tiến hóa độc lập, có thể version endpoint hoặc response schema. Không nên dùng entity serialization làm cách chia sẻ hợp đồng vì mọi thay đổi domain có thể vô tình trở thành thay đổi API.

### 9.3. Hợp đồng phải nói rõ dữ liệu trùng

Một phép join một-nhiều có thể trả nhiều dòng cho cùng entity cha. Một DTO projection có thể có nhiều bản ghi cùng id nếu truy vấn chọn theo từng dòng con. Người viết cần xác định đơn vị của một phần tử trong kết quả: một đơn hàng, một dòng đơn hàng hay một nhóm tổng hợp.

DISTINCT có thể loại các hàng trùng theo tập cột được chọn, nhưng không tự xác định đúng grain nghiệp vụ. Nếu mỗi phần tử phải là một Order, hãy thiết kế query và count theo cấp Order; nếu mỗi phần tử là OrderItem, hãy để hợp đồng nói rõ điều đó.

## 10. Kiểm thử projection và phân trang

Kiểm thử cần xác nhận cả nội dung lẫn cách chia trang, không chỉ kiểm tra câu truy vấn chạy thành công.

### 10.1. Kiểm tra projection

- Chỉ các trường được cam kết xuất hiện trong DTO.
- Alias của interface projection khớp getter.
- Constructor expression khớp kiểu và thứ tự tham số.
- Giá trị NULL được biểu diễn đúng.
- LEFT JOIN và INNER JOIN giữ hoặc loại hàng đúng theo nghiệp vụ.
- Aggregate, GROUP BY và HAVING tạo đúng một phần tử cho mỗi grain.
- Không phát sinh N+1 queries ngoài dự kiến.
- Dữ liệu nhạy cảm không xuất hiện trong projection.

### 10.2. Kiểm tra offset pagination

Với dữ liệu có nhiều hàng cùng timestamp, kiểm tra tie-breaker tạo thứ tự ổn định. Xác minh:

- Trang đầu có đúng kích thước yêu cầu.
- Trang cuối có số phần tử phù hợp.
- Trang vượt phạm vi có hành vi đã định nghĩa.
- Các trang không trùng hoặc bỏ sót khi dữ liệu không thay đổi.
- Count query đếm đúng đơn vị kết quả.
- Filter, sort và tenant scope áp dụng giống nhau ở content query và count query.

Cũng nên thử thêm/xóa dữ liệu giữa hai lần lấy trang để hiểu và tài liệu hóa hành vi khi tập dữ liệu thay đổi.

### 10.3. Kiểm tra keyset pagination

- Cursor chứa đủ mọi trường sắp xếp.
- Các hàng có giá trị sắp xếp bằng nhau vẫn được duyệt đúng nhờ khóa phụ.
- Hàng cuối trang trước không xuất hiện lại ở trang kế tiếp.
- Không có hàng bị bỏ qua trong một tập dữ liệu ổn định.
- Cursor sai định dạng, hết hạn hoặc không khớp bộ lọc bị xử lý rõ.
- Quyền truy cập và điều kiện tenant vẫn được áp dụng ở mỗi lần tiếp tục.

### 10.4. Kiểm tra hiệu năng bằng SQL thực tế

Bật log SQL hoặc dùng công cụ quan sát của JPA provider để xác nhận:

- Projection có thực sự chọn ít cột hơn entity query không.
- Có N+1 queries khi đọc thuộc tính quan hệ không.
- Page có phát count query không và count có tốn kém không.
- Join collection có làm nhân bản hàng hoặc phân trang trong bộ nhớ không.
- Chỉ mục có hỗ trợ filter và order không.
- Offset sâu có tăng chi phí đáng kể không.

Sau đó dùng execution plan của DBMS và dữ liệu đại diện để đánh giá. Không suy ra hiệu năng chỉ từ số dòng JPQL hoặc số trường trong DTO.

## 11. Quy trình thiết kế một truy vấn đối tượng có phân trang

1. **Xác định đơn vị kết quả.** Một phần tử là entity, DTO cho một entity, một dòng chi tiết hay một nhóm tổng hợp?
2. **Chọn projection.** Chỉ lấy những trường mà use case cần; xác định trường nullable và ý nghĩa của từng giá trị.
3. **Xác định quan hệ cần nối.** Chọn INNER/LEFT JOIN theo yêu cầu giữ hàng và tránh tải graph không cần thiết.
4. **Xác định thứ tự toàn phần.** Chọn trường sắp xếp và thêm khóa duy nhất làm tie-breaker.
5. **Chọn cơ chế phân trang.** Dùng Page khi cần tổng, Slice khi chỉ cần hasNext, offset cho nhảy trang và keyset cho duyệt tuần tự tập lớn.
6. **Thiết kế count hoặc cursor.** Bảo đảm count đếm đúng grain; cursor chứa đủ khóa sắp xếp và gắn với bộ lọc phù hợp.
7. **Định nghĩa response contract.** Làm rõ metadata, nullability, thời gian, sort, trang rỗng và giới hạn page size.
8. **Kiểm thử tính đúng và hiệu năng.** Xác nhận kết quả, count, thứ tự, dữ liệu thay đổi, SQL sinh ra và chi phí thực tế.

| Quyết định | Câu hỏi cần trả lời | Hệ quả nếu bỏ qua |
|---|---|---|
| Projection | Người gọi thực sự cần trường nào? | Tải thừa, lộ dữ liệu hoặc phụ thuộc entity |
| Grain | Một phần tử đại diện cho đơn vị nào? | Trùng hàng, count sai, tổng hợp sai |
| Join | Có cần giữ đối tượng không có quan hệ con? | Mất hàng hoặc tạo hàng nhân bản |
| Sort | Thứ tự có xác định duy nhất không? | Trang bị trùng hoặc bỏ sót |
| Pagination | Có cần tổng số trang hay chỉ tải tiếp? | Count query tốn kém hoặc metadata thiếu |
| Fetch strategy | Có join collection trong truy vấn phân trang không? | Hàng bị nhân bản hoặc phân trang trong bộ nhớ |
| Contract | Client được dựa vào trường và metadata nào? | Thay đổi nội bộ phá vỡ API |
| Consistency | Dữ liệu thay đổi giữa các trang được xử lý ra sao? | Người dùng thấy kết quả không nhất quán |

## 12. Nguyên tắc ghi nhớ

Projection xác định hình dạng dữ liệu được trả về; phân trang xác định cách chia tập kết quả; hợp đồng xác định điều gì người gọi có thể tin cậy. Hãy chọn DTO hoặc interface projection cho các use case đọc có hình dạng rõ ràng, dùng entity khi cần vòng đời và hành vi domain, và không để serialization tự quyết định graph dữ liệu công khai.

Offset phù hợp với trang đánh số khi tập dữ liệu vừa phải và có thứ tự ổn định. Keyset phù hợp với việc duyệt tuần tự tập lớn bằng cursor có đủ khóa sắp xếp. Page, Slice và List thể hiện những mức metadata khác nhau; count query phải đếm đúng đơn vị kết quả. Khi join collection, cần đặc biệt cẩn trọng với phân trang và kiểm tra hành vi của provider.

**Một truy vấn đối tượng tốt trả đúng hình dạng mà người gọi cần, chia kết quả theo thứ tự có thể giải thích và công bố một hợp đồng đủ rõ để client sử dụng lâu dài.**
