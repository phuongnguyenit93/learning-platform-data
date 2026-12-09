# Phân biệt Stream trong bộ nhớ với truy vấn được chuyển xuống cơ sở dữ liệu

Java Stream và truy vấn cơ sở dữ liệu đều có thể được viết thành một chuỗi phép lọc, biến đổi, sắp xếp và tổng hợp. Nhìn bề ngoài, hai cách viết có thể khá giống nhau, nhưng nơi thực hiện các phép toán rất khác nhau.

Khi gọi stream() trên một Collection đã có trong Java, pipeline chạy trong JVM và xử lý các đối tượng của collection đó. Khi viết JPQL, Criteria, Querydsl hoặc một truy vấn qua jOOQ, thư viện tạo mô tả truy vấn để dịch thành SQL; DBMS thực hiện phần lớn phép lọc, kết hợp, nhóm và tổng hợp trên dữ liệu đang lưu trong cơ sở dữ liệu.

Đây là khác biệt quan trọng khi thiết kế ứng dụng: **Java Stream là API xử lý dữ liệu trong Java; query pushdown là việc chuyển phép toán xuống DBMS để DBMS xử lý gần nơi dữ liệu được lưu.** Một Stream có thể đọc dữ liệu từ cơ sở dữ liệu theo từng phần, nhưng điều đó không tự động có nghĩa các phép filter hoặc map trong lambda được dịch thành SQL.

## 1. Hai nơi thực thi khác nhau

### Stream trên Collection: xử lý trong JVM

Giả sử repository trả về một danh sách đơn hàng:

~~~java
List<Order> allOrders = orderRepository.findAll();

List<Order> paidOrders = allOrders.stream()
    .filter(order -> order.getStatus() == OrderStatus.PAID)
    .filter(order -> !order.getCreatedAt().isBefore(cutoff))
    .collect(Collectors.toList());
~~~

Trong ví dụ này, lời gọi findAll() đã truy vấn cơ sở dữ liệu và trả danh sách về ứng dụng. Khi gọi stream(), nguồn của pipeline là danh sách trong bộ nhớ. Các phép filter chạy trong JVM trên từng đối tượng Order; DBMS không nhận được điều kiện status hoặc cutoff từ hai lambda này.

Nếu bảng có vài triệu đơn hàng, ứng dụng có thể phải đọc và khởi tạo rất nhiều entity chỉ để giữ lại một phần nhỏ. Chi phí bao gồm truyền dữ liệu qua mạng, tạo đối tượng Java, sử dụng heap, garbage collection và thời gian lọc trong JVM.

### Query pushdown: để DBMS xử lý điều kiện

Nếu điều kiện có thể biểu diễn trong truy vấn, hãy gửi nó xuống cơ sở dữ liệu. Với Spring Data JPA, có thể dùng phương thức truy vấn suy ra từ tên:

~~~java
List<Order> findByStatusAndCreatedAtGreaterThanEqual(
    OrderStatus status,
    Instant cutoff
);
~~~

Spring Data JPA tạo truy vấn tương ứng; điều kiện trạng thái và thời gian được thực hiện ở DBMS. Ứng dụng chỉ nhận những hàng thỏa điều kiện. Tên phương thức ở đây minh họa quy ước truy vấn suy ra của Spring Data JPA.

Với tổng hợp, ta có thể mô tả cả phép nhóm và tính tổng bằng JPQL:

~~~java
@Query("""
    select new com.example.dto.CustomerTotal(
        o.customer.id, sum(o.amount)
    )
    from Order o
    where o.status = :status
      and o.createdAt >= :cutoff
    group by o.customer.id
    having sum(o.amount) >= :minimum
    """)
List<CustomerTotal> summarize(
    @Param("status") OrderStatus status,
    @Param("cutoff") Instant cutoff,
    @Param("minimum") BigDecimal minimum
);
~~~

Đây là JPQL trong Spring Data JPA, không phải SQL viết trực tiếp: nó dùng tên entity và thuộc tính Java. JPA provider dịch truy vấn sang SQL phù hợp với DBMS đang dùng. Câu truy vấn chỉ trả về các giá trị tổng hợp cần thiết, thay vì tải mọi đơn hàng về rồi nhóm trong Java. Lớp CustomerTotal cần có constructor phù hợp với các đối số trong biểu thức new.

## 2. Vì sao tên gọi Stream dễ gây nhầm lẫn?

Có hai ý nghĩa thường bị gộp làm một:

- **Stream processing trong Java:** xử lý các phần tử qua một pipeline trong JVM.
- **Streaming rows từ database:** đọc kết quả truy vấn theo từng phần hoặc qua cursor để giảm lượng dữ liệu phải giữ cùng lúc trong ứng dụng.

Một truy vấn có thể được DBMS lọc trước, sau đó driver chuyển kết quả về theo từng lô để Java xử lý tiếp. Khi đó, hai điều xảy ra đồng thời: điều kiện truy vấn chạy ở DBMS; phần xử lý lambda chạy ở JVM.

Ví dụ một repository có thể khai báo:

~~~java
@Query("select o from Order o where o.status = :status")
Stream<Order> streamByStatus(@Param("status") OrderStatus status);
~~~

Điều kiện status được mô tả trong JPQL và được JPA provider chuyển thành truy vấn cho DBMS. Stream<Order> là cách ứng dụng tiêu thụ kết quả. Nếu ứng dụng tiếp tục gọi filter trên Stream này, predicate Java thường chạy ở phía JVM, sau khi từng phần tử được đọc từ nguồn kết quả.

Không nên suy luận rằng cứ nhận về Stream<T> là DBMS sẽ thực thi mọi phép toán của Stream. Cũng không nên mặc định mọi provider đều dùng cursor hoặc đọc từng hàng thật sự. Chẳng hạn, API Query.getResultStream() của Jakarta Persistence cho phép provider cung cấp cách thực hiện riêng; triển khai mặc định của API có thể dựa trên getResultList().stream(). Hãy kiểm tra tài liệu provider, driver và phiên bản đang sử dụng.

## 3. So sánh ranh giới thực thi

| Cách viết | Nơi thực hiện phép lọc/biến đổi | Dữ liệu chuyển về ứng dụng |
|---|---|---|
| findAll().stream().filter(...) | Filter chạy trong JVM sau khi findAll trả kết quả. | Có thể là toàn bộ entity của bảng. |
| findByStatus(...).stream() | Điều kiện status chạy trong DBMS; xử lý Stream tiếp theo chạy trong JVM. | Những hàng phù hợp, có thể được đọc theo lô nếu provider hỗ trợ. |
| JPQL/Criteria với WHERE, GROUP BY, SUM | DBMS thực hiện điều kiện và tổng hợp theo SQL được sinh ra. | Có thể chỉ là các cột hoặc DTO tổng hợp. |
| Querydsl/jOOQ query với điều kiện và phép nhóm | Query provider dịch biểu thức truy vấn sang SQL; DBMS thực hiện. | Tập kết quả đã được DBMS lọc hoặc tổng hợp. |
| Stream trên một danh sách DTO đã tải | Toàn bộ pipeline chạy trong JVM. | Danh sách DTO đã có trong heap. |

Điểm phân biệt không nằm ở việc cú pháp có filter(), map() hoặc groupBy() hay không. Cần xác định API đang tạo một pipeline Java hay một biểu thức truy vấn mà provider có thể dịch sang SQL.

## 4. Java Stream không tự động được dịch thành SQL

Java lambda là một đối tượng hàm chạy trong JVM. Một thư viện truy vấn không thể mặc nhiên chuyển mọi lambda thành SQL tương đương, vì thân hàm có thể chứa:

- Gọi phương thức tùy ý trên entity hoặc service.
- Đọc biến cục bộ, trạng thái ứng dụng, đồng hồ hoặc cấu hình.
- Gọi API bên ngoài, ghi log hoặc thay đổi trạng thái.
- Dùng thư viện Java không có phép toán tương đương trong SQL.
- Ném exception hoặc dựa vào thứ tự đánh giá của Java.

Các query DSL thường xây dựng biểu thức có cấu trúc (expression tree hoặc query model), nhờ đó provider biết đây là cột nào, toán tử nào, phép so sánh nào và cách kết hợp các bảng. Java Stream thường nhận Predicate<T> hoặc Function<T, R> để thực thi trực tiếp; nó không cung cấp một biểu diễn truy vấn quan hệ tổng quát cho DBMS.

Ví dụ với Java Stream:

~~~java
orders.stream()
    .filter(order -> customPricingService.isEligible(order))
    .map(order -> calculateDiscount(order, currentUser))
    .collect(Collectors.toList());
~~~

Các hàm trên có thể phụ thuộc vào service và currentUser. Không thể giả định JPA provider sẽ chuyển chúng thành WHERE hoặc SELECT trong SQL.

Nếu điều kiện có thể biểu diễn bằng trường và toán tử của dữ liệu, hãy đưa nó vào query:

~~~java
@Query("""
    select o
    from Order o
    where o.status = :status
      and o.totalAmount >= :minimum
    """)
List<Order> findEligibleOrders(
    @Param("status") OrderStatus status,
    @Param("minimum") BigDecimal minimum
);
~~~

Sau đó chỉ dùng Java cho phần nghiệp vụ thực sự cần xử lý trong ứng dụng.

## 5. Query pushdown hoạt động qua provider như thế nào?

Trong một ứng dụng Java dùng ORM hoặc query DSL, quá trình thường có các bước:

~~~text
Mã truy vấn trong Java
(JPQL / Criteria / Querydsl / jOOQ)
              |
              v
     Query provider / ORM
   phân tích biểu thức, ánh xạ entity
              |
              v
       SQL được sinh ra
              |
              v
       DBMS query optimizer
   chọn scan, join, filter, aggregate
              |
              v
       DBMS query executor
              |
              v
   JDBC driver chuyển kết quả
              |
              v
      Java nhận entity / DTO
~~~

Provider không chuyển tùy ý mã Java thành SQL. Nó chỉ dịch các cấu trúc truy vấn và hàm được hỗ trợ theo ngôn ngữ truy vấn, dialect và phiên bản cụ thể. Một biểu thức không dịch được có thể gây lỗi khi tạo truy vấn, hoặc được xử lý ở phía ứng dụng trong một số framework và phiên bản. Không nên dựa vào client evaluation ngầm vì nó có thể tải nhiều dữ liệu hơn dự kiến.

Ví dụ, JPQL:

~~~sql
select o
from Order o
where o.status = :status
  and o.createdAt >= :cutoff
~~~

được provider ánh xạ thành SQL theo tên bảng, tên cột, kiểu dữ liệu và dialect. Câu SQL thực tế có thể khác nhau giữa PostgreSQL, MySQL, SQL Server hoặc các DBMS khác.

Với jOOQ, người viết làm việc với DSL có cấu trúc gần SQL hơn và jOOQ tạo SQL cho dialect đã cấu hình. Với JPA Criteria hoặc Querydsl JPA, biểu thức được provider dịch theo mô hình JPA. Dù công cụ khác nhau, nguyên tắc vẫn là: biểu thức truy vấn phải được giữ ở dạng mà provider hiểu được để có thể đẩy xuống DBMS.

## 6. Những phép toán nên đẩy xuống cơ sở dữ liệu

DBMS được thiết kế để làm việc với dữ liệu quan hệ, chỉ mục, thống kê và bộ nhớ của hệ quản trị. Những phép toán sau thường có lợi khi thực hiện gần dữ liệu:

- **Filter:** chỉ lấy hàng thỏa điều kiện, giảm lượng dữ liệu truyền về JVM.
- **Projection:** chỉ chọn các cột cần dùng, thay vì tải toàn bộ entity.
- **Join:** kết hợp bảng ở DBMS, nơi optimizer có thể chọn thuật toán và thứ tự join.
- **Group và aggregate:** tính COUNT, SUM, AVG, MIN, MAX tại DBMS để trả về ít hàng hơn.
- **Sort và pagination:** sắp xếp, giới hạn và phân trang tại nguồn dữ liệu theo thứ tự được yêu cầu.
- **Existence check:** dùng EXISTS hoặc phép tương đương thay vì tải toàn bộ danh sách chỉ để kiểm tra có phần tử hay không.

Ví dụ, nếu chỉ cần biết có đơn hàng quá hạn hay không, không cần tải tất cả đơn:

~~~sql
SELECT EXISTS (
    SELECT 1
    FROM orders
    WHERE status = 'OPEN'
      AND due_at < CURRENT_TIMESTAMP
);
~~~

Hoặc dùng phương thức repository trả về boolean/exists nếu framework hỗ trợ và sinh truy vấn phù hợp.

### Projection giúp tránh tải entity không cần thiết

Nếu báo cáo chỉ cần mã khách hàng và tổng tiền, trả về DTO hoặc scalar projection thường gọn hơn việc tải đầy đủ entity cùng các quan hệ. Nó giảm dữ liệu qua mạng, số đối tượng được tạo và nguy cơ kích hoạt lazy loading không cần thiết.

Tuy nhiên, projection phải giữ đúng kiểu dữ liệu và ngữ nghĩa tổng hợp. Ví dụ SUM trên cột decimal có thể trả về kiểu khác với kiểu trường Java khai báo; hãy kiểm tra quy tắc của JPQL, JDBC và provider.

## 7. Khi nào nên xử lý trong Java Stream?

Không phải mọi phép biến đổi đều phải đẩy xuống DBMS. Xử lý trong JVM hợp lý khi:

- Tập dữ liệu đã nhỏ và đã được tải vì một mục đích khác.
- Logic sử dụng service, thư viện hoặc thuật toán Java không thể biểu diễn trong SQL.
- Cần kết hợp kết quả từ nhiều nguồn không nằm trong cùng DBMS.
- Dữ liệu cần xử lý là một snapshot đã được xác định và có thể tái sử dụng.
- Phần xử lý là hậu xử lý nghiệp vụ sau khi DBMS đã lọc và projection hợp lý.
- Chi phí chuyển đổi hoặc viết truy vấn phức tạp lớn hơn lợi ích đo được.

Ví dụ, sau khi DBMS trả về danh sách DTO đã lọc, Java có thể định dạng nhãn, áp dụng một quy tắc hiển thị hoặc kết hợp với dữ liệu từ API khác.

Một thiết kế lai thường hợp lý:

1. Dùng query để lọc, join, nhóm hoặc tổng hợp dữ liệu lớn ở DBMS.
2. Chỉ lấy các cột hoặc DTO cần thiết.
3. Dùng Java Stream cho quy tắc hậu xử lý không thể dịch hoặc không đáng dịch.
4. Đo cả thời gian DBMS, truyền dữ liệu, ánh xạ đối tượng và xử lý JVM.

## 8. Những sai khác ngữ nghĩa cần chú ý

Chuyển một phép filter hoặc aggregate từ Java sang SQL không phải lúc nào cũng giữ nguyên kết quả. Java và SQL có các quy tắc khác nhau; phải xác minh trước khi pushdown.

### NULL và giá trị thiếu

Trong Java, biểu thức boolean có thể gặp null nếu dùng Boolean thay vì boolean và gây NullPointerException khi unboxing. Trong SQL, NULL tham gia logic ba giá trị: TRUE, FALSE và UNKNOWN. WHERE chỉ giữ hàng có điều kiện TRUE.

Ví dụ, điều kiện SQL:

~~~sql
WHERE status <> 'CANCELLED'
~~~

sẽ không chọn hàng có status là NULL, vì biểu thức cho UNKNOWN. Một predicate Java có thể được viết theo cách khác và xử lý null khác. Cần định nghĩa rõ mong muốn có bao gồm dữ liệu thiếu hay không.

### So sánh chuỗi và collation

Java String.equals thường so sánh theo nội dung chuỗi và phân biệt chữ hoa/thường. SQL phụ thuộc collation của cột hoặc biểu thức; một collation có thể không phân biệt hoa/thường hoặc dấu. Vì vậy, chuyển filter từ Java sang SQL có thể làm tập kết quả khác.

### Thời gian và múi giờ

Java có các kiểu Instant, LocalDate, LocalDateTime, OffsetDateTime với ý nghĩa khác nhau. DBMS cũng có kiểu timestamp và quy tắc chuyển múi giờ riêng. Khi đẩy điều kiện thời gian xuống DBMS, cần thống nhất kiểu lưu, múi giờ và cách chuyển đổi.

### Số học và độ chính xác

BigDecimal, double trong Java và DECIMAL/NUMERIC, FLOAT trong DBMS có quy tắc độ chính xác, làm tròn và kiểu kết quả riêng. SUM hoặc phép chia trong SQL có thể cho kiểu hoặc kết quả khác với phép tính Java nếu không kiểm soát kiểu.

### Trùng lặp và thứ tự

SQL thường giữ hàng trùng lặp theo bag semantics trừ khi có DISTINCT; Java Stream cũng giữ các phần tử nguồn, nhưng collector hoặc Set có thể loại trùng theo equals/hashCode. Thứ tự của SQL không được bảo đảm nếu không có ORDER BY; Java Stream có thể có encounter order tùy nguồn. Khi chuyển sort hoặc distinct, cần kiểm tra hợp đồng về thứ tự và cách xác định trùng lặp.

### Hàm thời gian và dữ liệu thay đổi

CURRENT_TIMESTAMP trong SQL và Instant.now() trong Java có thể được đánh giá ở các thời điểm khác nhau. Một truy vấn có thể chạy trong transaction snapshot, trong khi các bước Java sau đó đọc trạng thái mới hơn. Nếu chuyển logic qua ranh giới DB/JVM, cần xác định thời điểm quan sát dữ liệu và yêu cầu nhất quán.

## 9. Pagination, lazy loading và N+1

### Pagination phải áp dụng đúng nơi

Nếu mục tiêu là lấy 20 đơn hàng phù hợp nhất, hãy yêu cầu DBMS lọc, sắp xếp và giới hạn hàng trước khi truyền dữ liệu về. Nếu tải toàn bộ danh sách rồi gọi Stream.filter(...).limit(20), ứng dụng có thể xử lý rất nhiều dữ liệu không cần thiết.

Ngược lại, nếu gọi findAll(Pageable) để lấy một trang rồi mới lọc bằng Java, kết quả có thể không giống với việc lọc toàn bộ tập dữ liệu trước rồi mới phân trang. Thứ tự filter, sort và limit là một phần của ý nghĩa truy vấn.

Để phân trang ổn định, nên dùng ORDER BY với khóa phụ duy nhất khi các hàng có thể trùng giá trị sắp xếp. Nếu không, các trang có thể lặp hoặc bỏ sót hàng khi dữ liệu thay đổi hoặc khi DBMS chọn kế hoạch khác.

### Lazy loading có thể tạo truy vấn ngoài dự kiến

Khi ứng dụng tải danh sách entity rồi dùng Stream để truy cập quan hệ lazy, mỗi lần truy cập có thể kích hoạt một truy vấn bổ sung. Đây là nguyên nhân phổ biến của vấn đề N+1: một truy vấn lấy danh sách chính, sau đó nhiều truy vấn nhỏ được phát sinh cho từng entity.

Có thể xử lý bằng projection, fetch join, EntityGraph hoặc batch fetching tùy trường hợp. Nhưng fetch join collection cùng pagination có thể có hành vi và giới hạn riêng theo provider; hãy kiểm tra SQL thực tế và cảnh báo của ORM.

### Stream kết quả từ repository cần quản lý tài nguyên

Một phương thức repository trả Stream<T> có thể giữ cursor, ResultSet, statement và connection mở trong khi ứng dụng tiêu thụ kết quả. Cần đóng Stream và giữ transaction/session sống trong phạm vi đọc.

~~~java
@Transactional(readOnly = true)
public void processPaidOrders() {
    try (Stream<Order> orders =
             orderRepository.streamByStatus(OrderStatus.PAID)) {
        orders.forEach(this::processOrder);
    }
}
~~~

Đây là ví dụ theo Spring Data JPA; khai báo repository cần trả Stream<Order> và truy vấn phù hợp. try-with-resources đóng Stream; transaction giữ ngữ cảnh truy cập dữ liệu trong khi đọc. Hãy kiểm tra tài liệu của provider và JDBC driver về fetch size, buffering và giới hạn cursor.

## 10. Parallel Stream không đồng nghĩa với truy vấn song song trong DBMS

Gọi parallelStream() trên Collection khiến Java xử lý pipeline song song trong JVM theo cơ chế ForkJoinPool hoặc executor liên quan. Nó không tự động chuyển công việc xuống DBMS và cũng không làm SQL chạy song song.

DBMS có cơ chế lập kế hoạch và thực thi song song riêng. Một truy vấn có thể được DBMS chia công việc giữa các worker; điều này được quyết định bởi optimizer, cấu hình và khả năng của hệ quản trị.

Không nên dùng parallelStream() để bọc các thao tác repository/JDBC cho từng phần tử một cách tùy tiện. Cách này có thể tạo nhiều truy vấn đồng thời, làm cạn connection pool, tăng tranh chấp khóa hoặc quá tải DBMS. Nếu cần song song, hãy xác định rõ tầng nào sở hữu concurrency, giới hạn số tác vụ và đo trên tải thực tế.

## 11. Cách kiểm tra query có thực sự được pushdown

Không nên kết luận chỉ từ tên phương thức repository hoặc hình thức API. Hãy xem SQL được sinh ra và dữ liệu thực tế được chuyển về.

1. **Bật SQL logging ở môi trường phù hợp.** Xem provider phát ra câu SQL nào, điều kiện WHERE, JOIN, GROUP BY và LIMIT có xuất hiện không.
2. **Kiểm tra tham số bind.** Xác minh giá trị status, cutoff, tenant hoặc user scope được truyền đúng; tránh ghi dữ liệu nhạy cảm vào log sản xuất.
3. **Dùng EXPLAIN trên SQL thực tế.** Kiểm tra DBMS có dùng scan, index, join và aggregate phù hợp hay không.
4. **Đếm số hàng trả về.** So sánh số hàng DBMS trả với số hàng cuối cùng sau Stream để phát hiện lọc đang diễn ra ở JVM.
5. **Đo dữ liệu truyền và heap.** Theo dõi số byte qua mạng, số entity được hydrate, heap allocation và garbage collection.
6. **Kiểm tra số lượng truy vấn.** Dùng metrics hoặc datasource instrumentation để phát hiện N+1 và truy vấn lặp.
7. **So sánh kết quả.** Với dữ liệu biên, xác minh cách xử lý NULL, trùng lặp, thứ tự, thời gian và độ chính xác số học.

Ví dụ, nếu log cho thấy SQL chỉ là SELECT * FROM orders rồi ứng dụng mới lọc status, điều kiện chưa được pushdown. Nếu SQL đã có WHERE status = ?, nhưng ứng dụng tiếp tục filter thêm theo một predicate Java, chỉ điều kiện đầu tiên đang chạy ở DBMS.

## 12. Quy trình lựa chọn giữa Stream và query pushdown

Khi xây dựng một luồng xử lý dữ liệu, hãy tự hỏi:

1. Dữ liệu hiện đang ở đâu: đã có trong Collection hay vẫn nằm trong DBMS?
2. Có bao nhiêu hàng và bao nhiêu cột cần đọc?
3. Điều kiện, phép join, nhóm và tổng hợp có biểu diễn được trong query DSL/JPQL/SQL không?
4. Predicate hoặc mapper có phụ thuộc service, trạng thái ứng dụng hay tác dụng phụ không?
5. Nếu chuyển logic xuống SQL, NULL, collation, thời gian, số học và trùng lặp có giữ đúng ý nghĩa không?
6. Có cần pagination, streaming cursor hoặc snapshot giao dịch không?
7. SQL thực tế, kế hoạch EXPLAIN, số hàng trả về và mức dùng heap cho thấy tầng nào đang là nút thắt?

Một quy tắc thực hành hữu ích là để DBMS giảm dữ liệu càng sớm càng tốt bằng các phép toán quan hệ phù hợp, sau đó dùng Java cho phần xử lý cần ngôn ngữ và thư viện của ứng dụng. Quy tắc này vẫn phải được kiểm chứng theo ngữ nghĩa và số liệu của hệ thống cụ thể.

## Ghi nhớ

stream() trên Collection xử lý các phần tử trong JVM; query pushdown yêu cầu query provider dịch biểu thức truy vấn thành SQL để DBMS thực hiện. Một Stream đọc từ repository có thể chỉ là cách tiêu thụ kết quả theo từng phần, trong khi các lambda vẫn chạy ở Java. Hãy kiểm tra SQL được sinh ra, số hàng truyền về, kế hoạch EXPLAIN và ngữ nghĩa của NULL, thứ tự, kiểu dữ liệu trước khi quyết định chuyển phép toán sang DBMS hay giữ lại trong Java Stream.
