# Phân tích kế hoạch thực thi và mức sử dụng chỉ mục

MyBatis cho phép viết SQL chủ động, nhưng cơ sở dữ liệu vẫn quyết định cách thực thi SQL đó. Cùng một mapper có thể chạy rất nhanh với một tenant nhỏ và chậm với tenant lớn; một chỉ mục đang tồn tại cũng chưa chắc được dùng hoặc đem lại lợi ích.

Bài học thuộc chương **Hiệu năng** của module **MYBATIS**. Mục tiêu là lấy đúng SQL cùng hình dạng tham số từ mapper, đọc kế hoạch thực thi và kiểm chứng một giả thuyết về chỉ mục. Ví dụ chi tiết sử dụng PostgreSQL; tên thao tác, cú pháp công cụ và số liệu tương ứng ở hệ quản trị khác có thể khác.

## 1. Kế hoạch thực thi trả lời điều gì?

SQL mô tả kết quả cần lấy. Kế hoạch thực thi mô tả các thao tác mà database chọn để tạo kết quả đó, chẳng hạn:

- Quét bảng hoặc quét chỉ mục.
- Tìm hàng phù hợp rồi đọc dữ liệu từ bảng.
- Kết hợp các bảng bằng nested loop, hash join hoặc merge join.
- Sắp xếp, nhóm, lọc và giới hạn kết quả.
- Dùng song song hoặc dữ liệu tạm khi phù hợp.

Kế hoạch giúp trả lời “database đang làm nhiều công việc ở đâu?”, không chỉ “có dùng index không?”. Một index scan đọc phần lớn bảng vẫn có thể chậm; một sequential scan trên bảng nhỏ hoặc trên phần lớn dữ liệu có thể là lựa chọn hợp lý.

Kế hoạch cũng không phản ánh đầy đủ thời gian Java tạo đối tượng, TypeHandler chuyển kiểu hoặc API serialize phản hồi. Khi thời gian database thấp nhưng API vẫn chậm, cần quay lại đo toàn bộ yêu cầu.

## 2. Bắt đầu từ đúng SQL mà MyBatis tạo

Một mapper SQL động có thể tạo nhiều hình dạng truy vấn. Không phân tích một mẫu SQL tĩnh có điều kiện khác với lần chạy chậm.

Cần thu thập:

| Thông tin | Vì sao cần? |
| --- | --- |
| Statement id | Nối kế hoạch với mapper cụ thể |
| SQL sau khi ghép nhánh động | Biết các JOIN, WHERE, ORDER BY thực sự xuất hiện |
| Kiểu và giá trị tham số đại diện | Độ chọn lọc và chuyển kiểu ảnh hưởng kế hoạch |
| Database/schema/session settings | Cùng SQL có thể nhìn dữ liệu và cấu hình khác nhau |
| Phân trang và kích thước kết quả | `LIMIT`, offset và số hàng thay đổi công việc |
| Trạng thái dữ liệu/thống kê | Planner dựa vào ước lượng từ dữ liệu |

`#{...}` trong MyBatis thường tạo placeholder JDBC. Không thay bằng `${...}` chỉ để dễ copy SQL sang công cụ quản trị. Hãy dùng cơ chế quan sát an toàn hoặc dựng một câu truy vấn tương đương trong môi trường kiểm tra với tham số đã được kiểm soát.

Nếu kiểm tra `BoundSql`, nhớ rằng nó cho SQL và parameter mapping, chưa tự thực thi và chưa chứng minh tham số được bind đúng kiểu. `foreach` có thể tạo thêm tham số nội bộ; TypeHandler cũng có thể quyết định cách giá trị Java được gửi qua JDBC.

## 3. Ví dụ mapper cần điều tra

Giả định bảng `purchase_order` có các cột:

```text
id          bigint, khóa chính
 tenant_id  bigint, không null
 status     text, không null
 created_at timestamptz, không null
 total      numeric
```

Khoảng trắng đầu dòng trong mô tả trên chỉ để trình bày; tên cột là `tenant_id`, `status`, `created_at`.

Mapper:

```java
List<OrderSummary> findLatest(
    @Param("tenantId") long tenantId,
    @Param("status") String status,
    @Param("limit") int limit
);
```

XML:

```xml
<select id="findLatest" resultMap="orderSummaryResult">
  SELECT id, created_at, total
  FROM purchase_order
  WHERE tenant_id = #{tenantId}
    AND status = #{status}
  ORDER BY created_at DESC, id DESC
  LIMIT #{limit}
</select>
```

Ví dụ giả định `orderSummaryResult` ánh xạ ba cột vào DTO phù hợp và `limit` đã được giới hạn theo hợp đồng API. Cú pháp `LIMIT` ở đây là của PostgreSQL và một số hệ khác, không phải SQL dùng chung cho mọi database.

Câu hỏi cần kiểm chứng: “Database có thể đi thẳng vào nhóm đơn của tenant và trạng thái cần tìm, đọc theo thứ tự mong muốn rồi dừng sớm không?”

## 4. EXPLAIN và EXPLAIN ANALYZE khác nhau

### 4.1. Kế hoạch ước lượng

```sql
EXPLAIN
SELECT id, created_at, total
FROM purchase_order
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Trong PostgreSQL, `EXPLAIN` thông thường cho kế hoạch mà không thực thi truy vấn để lấy số liệu runtime. Các con số là ước lượng của planner.

### 4.2. Kế hoạch có số liệu thực thi

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total
FROM purchase_order
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

`ANALYZE` ở đây làm truy vấn thực sự được chạy và thu số liệu. Không nhầm nó với một chế độ chỉ xem trước. Với dữ liệu lớn, ngay cả SELECT cũng có thể tạo tải đáng kể; chọn môi trường và phạm vi đo phù hợp.

Đặc biệt, dùng `EXPLAIN ANALYZE` với INSERT/UPDATE/DELETE sẽ thực thi thao tác ghi. Không áp dụng một ví dụ SELECT cho DML mà bỏ qua tác dụng phụ. Kể cả bao trong giao dịch rollback, một số tác động như cấp số sequence hoặc hiệu ứng ngoài giao dịch có thể không được đảo lại như dữ liệu bảng.

### 4.3. Kiểm tra hình thức prepared statement

Ví dụ PostgreSQL:

```sql
PREPARE order_page(bigint, text, integer) AS
SELECT id, created_at, total
FROM purchase_order
WHERE tenant_id = $1
  AND status = $2
ORDER BY created_at DESC, id DESC
LIMIT $3;

EXPLAIN (ANALYZE, BUFFERS)
EXECUTE order_page(42, 'PAID', 20);

DEALLOCATE order_page;
```

Cách này giúp kiểm tra một hình thức có tham số, nhưng không bảo đảm tái hiện hoàn toàn hành vi JDBC. Driver có thể có ngưỡng chuyển sang server-side prepare và database có thể lựa chọn kế hoạch riêng cho giá trị hoặc kế hoạch dùng chung theo cơ chế của nó. Khi nghi ngờ chênh lệch, cần kiểm tra đúng đường chạy của ứng dụng.

Không kết luận từ một lần chạy với literal rằng mọi giá trị bind sẽ có cùng kế hoạch.

## 5. Đọc các trường quan trọng trong một node

Một đoạn kế hoạch PostgreSQL rút gọn có thể có dạng:

```text
Index Scan using idx_order_lookup on purchase_order
  (cost=... rows=... width=...)
  (actual time=... rows=... loops=...)
  Index Cond: ...
  Filter: ...
  Rows Removed by Filter: ...
```

Các số và dòng cụ thể phụ thuộc kế hoạch thực tế.

| Trường | Cách hiểu |
| --- | --- |
| `cost` | Chi phí ước lượng theo đơn vị mô hình planner; không phải mili giây |
| `rows` ước lượng | Số hàng planner dự đoán node sẽ tạo |
| `width` | Độ rộng hàng ước lượng, không phải tổng bộ nhớ của toàn truy vấn |
| `actual time` | Thời gian runtime, thường gồm đến hàng đầu và hoàn tất node theo cách báo cáo của PostgreSQL |
| `actual rows` | Số hàng thực tế, thường được báo trung bình mỗi lần chạy khi có nhiều loop |
| `loops` | Số lần node được thực thi |
| `Index Cond` | Điều kiện dùng để định vị/giới hạn bằng chỉ mục |
| `Filter` | Điều kiện lọc được áp dụng ngoài phần điều kiện chỉ mục của node |
| `Rows Removed by Filter` | Hàng bị loại ở bước lọc tương ứng |

Khi `loops` lớn, xem số hàng và thời gian trong mối quan hệ với số lần lặp. Một inner scan trông nhỏ ở mỗi lần chạy có thể tạo nhiều công việc khi lặp hàng nghìn lần.

Không cộng thời gian mọi node theo chiều dọc. Thời gian node cha thường bao gồm công việc con; kế hoạch song song cũng cần cách diễn giải phù hợp. Hãy tìm nhánh làm nhiều việc, chênh lệch ước lượng và các thao tác gây chờ/đọc lớn.

## 6. Những dấu hiệu cần điều tra

### 6.1. Ước lượng số hàng lệch nhiều

Nếu planner dự đoán vài chục hàng nhưng thực tế có hàng trăm nghìn, nó có thể chọn kiểu JOIN hoặc đường truy cập không phù hợp.

Cần kiểm tra:

- Thống kê có phản ánh dữ liệu sau thay đổi lớn không?
- Dữ liệu có lệch mạnh giữa tenant, trạng thái hoặc thời gian không?
- Hai cột có tương quan mà thống kê cơ bản chưa mô tả đủ không?
- Biểu thức hoặc kiểu bind có làm planner khó ước lượng không?

Trong PostgreSQL, việc cập nhật thống kê, điều chỉnh mục tiêu thống kê hoặc tạo extended statistics có thể phù hợp tùy nguyên nhân. Không làm mọi thay đổi cùng lúc; cần đo lại để biết yếu tố nào cải thiện ước lượng và kế hoạch.

### 6.2. Đọc nhiều rồi bỏ gần hết

Một node đọc rất nhiều hàng nhưng chỉ trả về 20 hàng có thể đang dùng đường truy cập không phù hợp điều kiện lọc hoặc thứ tự sắp xếp.

Tuy nhiên, phải xem node nào có `LIMIT` và các điều kiện nằm ở đâu. Việc root trả ít hàng không tự chứng minh database đã làm ít việc.

### 6.3. Sort lớn hoặc dữ liệu tạm

`ORDER BY`, `GROUP BY`, DISTINCT và một số kiểu JOIN có thể cần sort/hash. Quan sát lượng dữ liệu, cách sort và thông tin đĩa/buffer tạm nếu có.

Một index phù hợp thứ tự có thể giúp tránh sort trong một số kế hoạch. Nhưng thêm index không luôn loại bỏ sort, nhất là sau JOIN, GROUP BY hoặc khi thứ tự yêu cầu không khớp điều kiện truy cập.

Đừng tăng bộ nhớ sort như giải pháp đầu tiên khi truy vấn đang đọc dữ liệu thừa. Cần xét cả số tác vụ đồng thời và tổng ngân sách bộ nhớ.

### 6.4. Nested loop lặp quá nhiều

Nested loop không phải thao tác xấu. Với tập ngoài nhỏ và lookup bên trong tốt, nó rất hiệu quả. Vấn đề xuất hiện khi tập ngoài lớn hơn dự đoán hoặc mỗi lookup bên trong tốn nhiều công việc.

Kiểm tra cardinality hai phía, điều kiện JOIN, chỉ mục của phía lookup và các bộ lọc có thể đưa xuống sớm. Không đổi kiểu JOIN bằng cấu hình ép buộc trước khi hiểu nguyên nhân planner chọn như vậy.

## 7. Thiết kế chỉ mục từ điều kiện và thứ tự

Với truy vấn ví dụ, một ứng viên để kiểm chứng là:

```sql
CREATE INDEX idx_order_lookup
ON purchase_order (tenant_id, status, created_at DESC, id DESC);
```

Đây là DDL minh họa cho quá trình đánh giá, không phải yêu cầu tạo ngay trên production. Khi triển khai thật cần xét kích thước bảng, cơ chế tạo index của database và ảnh hưởng tới tải đang chạy.

Lý do đưa ra ứng viên:

1. `tenant_id` và `status` có điều kiện bằng trong truy vấn.
2. Trong nhóm đó, thứ tự `created_at DESC, id DESC` khớp `ORDER BY`.
3. Với `LIMIT`, database có khả năng dừng sau khi lấy đủ các hàng đầu phù hợp.

Điều này là giả thuyết về đường truy cập, không phải cam kết planner chắc chắn sẽ dùng index. Cần xem kế hoạch và số liệu thực tế với dữ liệu đại diện.

### Thứ tự cột không có một quy tắc đơn giản cho mọi truy vấn

Quy tắc “cột có độ chọn lọc cao nhất luôn đứng đầu” là quá đơn giản. Cần xét các nhóm điều kiện bằng, điều kiện khoảng, khả năng dùng tiền tố, thứ tự sắp xếp và nhiều query pattern trong workload.

Nếu một nhánh SQL động bỏ `status`, index trên `(tenant_id, status, created_at, id)` không còn tự nhiên cung cấp thứ tự toàn bộ đơn của tenant theo `created_at, id`, vì dữ liệu vẫn được phân nhóm bởi `status`. Query variant đó cần được phân tích riêng.

Nhiều index đơn lẻ cũng không luôn tương đương một composite index phù hợp. Planner có thể kết hợp một số index bằng cơ chế bitmap, nhưng khả năng hỗ trợ thứ tự và dừng sớm khác với đường đọc theo composite index.

### Chỉ mục có chi phí

Mỗi index bổ sung làm tăng dung lượng, công việc INSERT/UPDATE/DELETE và chi phí bảo trì. Không giữ mọi ứng viên sau thử nghiệm chỉ vì một truy vấn từng nhanh hơn.

Cần đánh giá lợi ích đọc so với tần suất ghi, index hiện có, độ trùng lặp và toàn bộ workload quan trọng.

## 8. Điều kiện phải phù hợp để tận dụng đường truy cập

### 8.1. Hàm trên cột có thể đổi khả năng dùng chỉ mục

Ví dụ:

```sql
WHERE DATE(created_at) = ?
```

Điều kiện này không trực tiếp giống điều kiện khoảng trên chỉ mục thông thường của `created_at`. Một cách thường cần kiểm chứng là:

```sql
WHERE created_at >= ?
  AND created_at < ?
```

Hai mốc phải được tính đúng múi giờ và định nghĩa “ngày” của nghiệp vụ. Không đổi biểu thức bằng phép cộng cố định 24 giờ nếu ngày theo múi giờ có quy tắc khác trong môi trường cần hỗ trợ.

Một expression index cũng có thể phù hợp cho một số biểu thức, nhưng phải xét yêu cầu của database và cách truy vấn dùng chính biểu thức đó. Không kết luận mọi hàm trên cột đều làm mọi index vô dụng.

### 8.2. Kiểu bind và chuyển kiểu

Nếu cột là số nhưng tham số gửi dưới kiểu chuỗi, database có thể chuyển kiểu, báo lỗi hoặc chọn đường xử lý khác tùy hệ quản trị và biểu thức.

Đối chiếu:

```text
Kiểu Java -> TypeHandler -> kiểu JDBC -> kiểu cột / toán tử SQL
```

Trong MyBatis, khai báo kiểu hoặc TypeHandler đúng giúp hợp đồng rõ ràng, nhưng thêm `jdbcType` tùy tiện không bảo đảm kế hoạch tốt hơn. Nếu SQL ép kiểu trực tiếp lên cột, cần kiểm tra ảnh hưởng của chính phép ép kiểu đó.

### 8.3. Tìm kiếm chuỗi

Điều kiện kiểu `LIKE '%abc%'` không có cùng đặc tính truy cập với tìm tiền tố. Khả năng dùng index còn phụ thuộc loại chỉ mục, collation, toán tử và database. Không tạo một B-tree trên cột rồi giả định mọi dạng tìm kiếm chuỗi sẽ được tăng tốc.

Chọn kỹ thuật tìm kiếm theo yêu cầu thực tế: bằng chính xác, tiền tố, chứa chuỗi, không phân biệt hoa thường hay tìm kiếm văn bản. Sau đó xem kế hoạch của đúng biểu thức đang dùng.

## 9. Phân trang: LIMIT không có nghĩa là chỉ đọc ít hàng

Offset sâu có thể buộc database đi qua nhiều hàng trước khi trả trang cần lấy:

```sql
ORDER BY created_at DESC, id DESC
LIMIT ? OFFSET ?
```

Nếu use case cho phép đi tiếp tuần tự, keyset pagination là một phương án cần đo. Với PostgreSQL và các cột không null như ví dụ:

```xml
WHERE tenant_id = #{tenantId}
  AND status = #{status}
  AND (created_at, id) &lt; (#{cursorTime}, #{cursorId})
ORDER BY created_at DESC, id DESC
LIMIT #{limit}
```

Cặp `(created_at, id)` tạo thứ tự ổn định khi `id` phân biệt các hàng cùng thời điểm. Mapping tham số thời gian cần tương thích cột `timestamptz` và hợp đồng ứng dụng.

Đây là cú pháp so sánh hàng của PostgreSQL; một database khác có thể cần cách biểu diễn khác. Cũng cần quy định trang đầu, cursor hợp lệ, hướng duyệt và ảnh hưởng khi dữ liệu thay đổi.

Keyset không thay trực tiếp mọi yêu cầu “nhảy tới trang số bất kỳ”. Chọn theo trải nghiệm và tính nhất quán cần hỗ trợ, rồi kiểm tra index có giới hạn được khoảng đọc như dự kiến không.

## 10. Covering index và index-only scan

Nếu index chứa đủ dữ liệu cần thiết, một số database có thể giảm đọc bảng. Trong PostgreSQL, có thể đánh giá cột `INCLUDE` khi phù hợp:

```sql
CREATE INDEX idx_order_lookup_cover
ON purchase_order (tenant_id, status, created_at DESC, id DESC)
INCLUDE (total);
```

Không tạo đồng thời cả index thường và index covering trong ví dụ chỉ để giữ mọi lựa chọn. Đây là hai ứng viên cần so sánh với index sẵn có và workload ghi.

Trong PostgreSQL, khả năng index-only scan còn phụ thuộc thông tin visibility; kế hoạch có thể vẫn có heap fetch. Vì vậy, “mọi cột đã có trong index” không đồng nghĩa tuyệt đối không đọc bảng.

Cột include làm index rộng hơn. Với cột lớn hoặc thường xuyên cập nhật, chi phí có thể vượt lợi ích. Chỉ tối ưu phần này sau khi đã hiểu số hàng, độ rộng dữ liệu và đường truy cập chính.

## 11. Dữ liệu lệch và kế hoạch dùng tham số

Giả sử tenant A có vài chục đơn, tenant B có hàng triệu đơn. Một kế hoạch phù hợp A chưa chắc phù hợp B. Tương tự, trạng thái hiếm và trạng thái phổ biến có độ chọn lọc khác nhau.

Một ma trận kiểm tra nên gồm:

| Biến thể | Mục tiêu quan sát |
| --- | --- |
| Tenant nhỏ và lớn | Khác biệt cardinality |
| Trạng thái hiếm và phổ biến | Khác biệt độ chọn lọc |
| Khoảng thời gian hẹp và rộng | Số hàng cần đọc |
| Trang đầu và trang sâu | Chi phí phân trang |
| Có/không điều kiện tùy chọn | Hình dạng SQL và tiền tố index |
| Lần chạy đầu và sau warm-up | Ảnh hưởng cache và prepared execution |

PostgreSQL có cơ chế kế hoạch theo tham số và kế hoạch dùng chung cho prepared statement. Khi dữ liệu lệch, cần hiểu cách database và driver đang chọn kế hoạch thay vì chỉ sửa một SQL chạy với literal.

Không ép một loại kế hoạch trên toàn hệ thống chỉ vì một ví dụ bất lợi. Thay đổi cấu hình lập kế hoạch có thể làm các truy vấn khác tệ hơn; trước hết cần bằng chứng về đường chạy gây vấn đề.

## 12. Quy trình trước và sau một thay đổi

1. Chọn statement cùng bộ đầu vào đại diện từ use case chậm.
2. Thu SQL cuối, kiểu bind, kích thước kết quả và số lần gọi trong yêu cầu.
3. Lấy kế hoạch ước lượng; khi phù hợp, thu kế hoạch thực thi có số liệu.
4. Tìm chênh lệch cardinality, quét/lọc lớn, sort, loop và đọc dữ liệu đáng kể.
5. Đưa ra một giả thuyết: sửa predicate, sửa JOIN, thay phân trang, cập nhật thống kê hoặc thử index.
6. Thực hiện thay đổi trong môi trường đánh giá và lấy lại số liệu với cùng điều kiện.
7. Kiểm tra cả kết quả đúng, thứ tự, số hàng và chi phí ghi nếu có index mới.
8. Đo lại toàn yêu cầu, throughput và tác động dưới tải tương ứng.

Không chỉ so sánh một số `Execution Time` duy nhất. Cache dữ liệu, tải đồng thời và overhead của công cụ đo có thể ảnh hưởng kết quả. Giữ bối cảnh, chạy nhiều mẫu phù hợp và ghi rõ giới hạn của phép so sánh.

Cũng không cần đưa mọi tham số nhạy cảm vào báo cáo. Có thể mô tả nhóm dữ liệu, độ chọn lọc và trạng thái nhánh, đồng thời giữ bản chi tiết trong kênh được phép.

## 13. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách đánh giá đúng hơn |
| --- | --- |
| Có index thì query sẽ dùng | Planner chọn theo chi phí, thống kê và điều kiện thực tế |
| Seq Scan luôn xấu | Có thể phù hợp với bảng nhỏ hoặc phần lớn dữ liệu |
| Index Scan luôn nhanh | Có thể đọc rất nhiều entry và nhiều trang bảng |
| Cost là thời gian mili giây | Cost là đơn vị mô hình ước lượng |
| LIMIT 20 nghĩa là chỉ xử lý 20 hàng | Có thể lọc/sort/skip lượng dữ liệu lớn trước đó |
| Một kế hoạch tốt cho mọi tham số | Dữ liệu lệch và prepared execution có thể làm hành vi khác |
| Database nhanh nghĩa là API nhanh | Fetch, mapping, N+1, chờ pool và serialize vẫn cần đo |
| Tăng số index luôn tăng hiệu năng | Index có chi phí ghi, dung lượng và bảo trì |

Kế hoạch thực thi có giá trị khi gắn với đúng SQL của MyBatis, đúng tham số và đúng workload. Đọc số hàng, điều kiện truy cập, thứ tự và công việc thực tế sẽ giúp chọn thay đổi có cơ sở hơn việc chỉ tìm tên một chỉ mục trong kế hoạch.