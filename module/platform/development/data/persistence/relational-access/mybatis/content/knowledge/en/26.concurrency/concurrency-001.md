# Phạm vi an toàn luồng của factory, phiên và Mapper

Trong MyBatis, `SqlSessionFactory` thường được tạo một lần cho một cấu hình và dùng chung, còn `SqlSession` dùng trực tiếp phải có phạm vi của một đơn vị công việc và không được chia sẻ tùy tiện giữa các luồng. Mapper lấy từ một phiên trực tiếp cũng đi theo giới hạn của phiên đó.

Khi tích hợp Spring, Mapper được container cung cấp thường đi qua `SqlSessionTemplate`, một thành phần được thiết kế để dùng chung và điều phối phiên phù hợp theo ngữ cảnh giao dịch. Vì vậy, hai biến cùng mang kiểu `ProductMapper` có thể có phạm vi an toàn luồng khác nhau tùy cách chúng được tạo.

## 1. Bảng phạm vi cần nhớ

| Thành phần | Có thể dùng chung giữa các luồng? | Phạm vi phù hợp |
|---|---|---|
| `SqlSessionFactory` chuẩn, đã cấu hình xong | Có, cho việc tạo phiên và sử dụng theo hợp đồng | Vòng đời hạ tầng ứng dụng hoặc cấu hình nguồn dữ liệu |
| `SqlSession` trực tiếp, thường là `DefaultSqlSession` | Không | Một đơn vị công việc được điều phối rõ ràng |
| Mapper từ `session.getMapper(...)` của phiên trực tiếp | Không độc lập với phiên | Cùng phạm vi với phiên đã tạo nó |
| `SqlSessionTemplate` của MyBatis-Spring | Có, theo thiết kế sử dụng của nó | Bean dùng chung trong ứng dụng Spring |
| Mapper proxy được Spring đăng ký qua hạ tầng MyBatis-Spring | Có thể inject dùng chung theo cơ chế tích hợp | Bean Mapper, dùng phiên do template điều phối |
| Entity, DTO hoặc danh sách trả về | Không tự có bảo đảm | Theo hợp đồng mutability và cách chia sẻ của ứng dụng |

Điểm cuối rất quan trọng: hạ tầng Mapper an toàn để gọi không có nghĩa mọi đối tượng dữ liệu nhận từ nó đều an toàn khi nhiều luồng cùng sửa.

## 2. Vì sao SqlSessionFactory thường được dùng chung?

Factory giữ cấu hình MyBatis và cung cấp cách tạo các phiên độc lập. Việc mỗi luồng gọi `openSession()` không có nghĩa các luồng sẽ cùng nhận một phiên trực tiếp duy nhất.

```text
SqlSessionFactory dùng chung
    +-- luồng A mở SqlSession A --> Executor A / local cache A
    +-- luồng B mở SqlSession B --> Executor B / local cache B
    +-- luồng C mở SqlSession C --> Executor C / local cache C
```

Một factory thường gắn với một cấu hình cùng nguồn dữ liệu hoặc môi trường tương ứng. Tạo lại factory cho từng request vừa tốn chi phí vừa làm phức tạp cấu hình, registry và cache.

Tuy nhiên, “dùng chung factory” không có nghĩa tự do sửa cấu hình bên trong khi các truy vấn đang chạy. Hãy hoàn tất đăng ký Mapper, alias, handler và plugin trong giai đoạn khởi tạo, rồi sử dụng cấu hình ổn định.

Một plugin, `TypeHandler` hoặc thành phần tùy chỉnh lưu trạng thái mutable không an toàn cũng có thể gây lỗi dù factory được sử dụng đúng phạm vi. Thành phần mở rộng dùng chung nên không giữ dữ liệu riêng của từng lời gọi trong field.

## 3. SqlSession là trạng thái làm việc, không phải tiện ích không trạng thái

Một phiên trực tiếp liên quan đến nhiều trạng thái:

- Executor đang sử dụng và các statement có thể được giữ lại.
- Kết nối và trạng thái giao dịch.
- Local cache cùng kết quả đã được đọc.
- Batch đang chờ flush nếu dùng Executor BATCH.
- Cursor và tài nguyên đọc đang mở.

Hai luồng cùng dùng một phiên có thể tác động lên cùng những trạng thái đó. Một luồng cập nhật làm sạch cache, luồng khác đọc; một luồng commit hoặc đóng phiên trong khi luồng khác còn đang sử dụng.

Ngay cả khi thử nghiệm nhỏ không báo lỗi, cách chia sẻ này vẫn không đáp ứng hợp đồng sử dụng của phiên. Không nên chờ đến khi xuất hiện exception mới coi đó là vấn đề.

```java
// Không đặt một SqlSession trực tiếp làm tài nguyên dùng chung toàn ứng dụng.
private static SqlSession sharedSession;
```

Tương tự, inject một phiên trực tiếp vào một singleton tự viết không làm nó trở nên an toàn. Cần xem đối tượng thật phía sau là template quản lý phiên hay một `DefaultSqlSession` được giữ lâu dài.

## 4. Mapper lấy từ phiên trực tiếp vẫn gắn với phiên đó

Ví dụ:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    ProductRow product = mapper.findById(10L);
}
```

`mapper` là proxy thực thi thao tác thông qua phiên đã tạo nó. Mapper không tự mở một phiên mới độc lập cho mỗi lần gọi chỉ vì nó là một interface.

Vì thế, không giữ Mapper này vào một biến singleton để dùng cho các request về sau, không chuyển nó cho nhiều tác vụ đồng thời và không tiếp tục gọi sau khi phiên đã đóng.

```text
Mapper trực tiếp
    --> cùng SqlSession đã cấp Mapper
            --> cùng giao dịch / Executor / local cache
```

Đặt proxy vào `ConcurrentHashMap` hoặc một collection an toàn luồng cũng không sửa được phạm vi của phiên phía sau. Collection có thể bảo vệ thao tác lưu/lấy phần tử, nhưng không thay đổi hợp đồng sử dụng đối tượng đã lưu.

## 5. Ví dụ chia sẻ Mapper không phù hợp

Đoạn sau dùng cùng Mapper của một phiên cho hai tác vụ:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper sharedMapper = session.getMapper(ProductMapper.class);

    Future<ProductRow> first = pool.submit(
            () -> sharedMapper.findById(10L));
    Future<ProductRow> second = pool.submit(
            () -> sharedMapper.findById(20L));

    first.get();
    second.get();
}
```

Dù mã đã đợi hai tác vụ trước khi đóng phiên, chúng vẫn có thể truy cập phiên đồng thời. Việc chờ kết thúc chỉ tránh một vấn đề vòng đời; nó không làm phiên an toàn luồng.

Nếu bỏ cả bước đợi, còn có thêm nguy cơ đóng phiên trong khi tác vụ chưa chạy xong.

Bao một vài lời gọi trong `synchronized` cũng dễ để lại việc chia sẻ giao dịch và vòng đời khó quản lý. Thiết kế thông thường nên cấp phiên theo đơn vị công việc, thay vì dùng một phiên chung rồi tự xây lớp điều phối phức tạp quanh nó.

## 6. Dùng MyBatis trực tiếp: mỗi tác vụ quản lý phiên riêng

Giả sử Mapper trả model phẳng:

```java
public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

```xml
<select id="findById" resultType="example.ProductRow">
    SELECT id, name
    FROM product
    WHERE id = #{id}
</select>
```

Namespace của XML phải khớp tên đầy đủ của interface; `ProductRow` có các thuộc tính và accessor phù hợp. Một hàm đọc có phạm vi tài nguyên rõ:

```java
public static ProductRow loadProduct(SqlSessionFactory factory, long id) {
    try (SqlSession session = factory.openSession()) {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        return mapper.findById(id);
    }
}
```

Mỗi tác vụ gọi hàm này có phiên riêng:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
try {
    List<Future<ProductRow>> futures = new ArrayList<>();

    for (Long id : productIds) {
        futures.add(pool.submit(() -> loadProduct(sqlSessionFactory, id)));
    }

    for (Future<ProductRow> future : futures) {
        ProductRow row = future.get();
        process(row);
    }
} finally {
    pool.shutdown();
}
```

Các kiểu executor/future thuộc `java.util.concurrent`. Ví dụ tập trung vào phạm vi phiên của các tác vụ đọc; mã ứng dụng đầy đủ còn cần chính sách xử lý lỗi, ngắt và giới hạn khối lượng công việc được xếp hàng.

Kết quả trả về nên sử dụng được sau khi phiên đóng. Nếu model có lazy loading hoặc một tài nguyên cần phiên còn mở, không mặc định trả nó qua ranh giới này là phù hợp.

Với tác vụ ghi dùng MyBatis trực tiếp, mỗi đơn vị công việc cũng phải quản lý commit/rollback của phiên riêng. Những giao dịch riêng này không tự hợp thành một giao dịch chung cho cả nhóm tác vụ.

## 7. MyBatis-Spring dùng SqlSessionTemplate như thế nào?

Trong ứng dụng Spring, Mapper được đăng ký bằng `@MapperScan` hoặc cơ chế tương ứng thường thực thi qua `SqlSessionTemplate`.

Template có thể là một bean singleton dùng chung. Khi có giao dịch Spring phù hợp, nó lấy phiên được gắn với giao dịch và tài nguyên tương ứng; khi không có giao dịch bao ngoài, nó vẫn quản lý phiên cho lời gọi theo cơ chế của template.

```text
Mapper Spring dùng chung
    --> SqlSessionTemplate dùng chung
            +-- luồng A / giao dịch A --> phiên A
            +-- luồng B / giao dịch B --> phiên B
```

Không phải tất cả luồng cùng dùng một phiên trực tiếp chỉ vì cùng inject một bean Mapper. Đây là khác biệt chủ yếu so với giữ Mapper được tạo từ `session.getMapper(...)`.

Service có thể dùng constructor injection thông thường:

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public ProductRow find(long id) {
        return productMapper.findById(id);
    }
}
```

Ví dụ giả định Mapper được Spring đăng ký đúng, factory và transaction manager dùng nguồn dữ liệu phù hợp. Service không tự giữ các dữ liệu của một request vào field mutable dùng chung.

Không gọi `commit`, `rollback` hoặc `close` thủ công lên `SqlSessionTemplate`. Nó được dùng chung nhưng vòng đời phiên thực tế vẫn do hạ tầng tích hợp quản lý.

## 8. Giao dịch Spring không tự đi theo tác vụ sang luồng khác

Trong mô hình giao dịch JDBC đồng bộ thông thường, tài nguyên giao dịch được gắn với luồng thực thi. Một phương thức `@Transactional` tạo tác vụ trên executor không tự truyền giao dịch hiện tại sang các luồng đó.

```java
@Transactional
public void runWork() {
    mapper.updateSomething();
    pool.submit(() -> mapper.updateSomethingElse());
}
```

Việc cùng dùng một Mapper Spring không bảo đảm hai lệnh ghi trên cùng tham gia một giao dịch. Tác vụ có thể chạy vào thời điểm khác, trên phiên khác và có ranh giới hoàn tất khác.

Nếu muốn mỗi tác vụ có giao dịch riêng, để tác vụ gọi một phương thức của bean Spring khác có `@Transactional` qua proxy:

```java
pool.submit(() -> workerService.processOne(workId));
```

```java
@Transactional(transactionManager = "appTransactionManager")
public void processOne(long workId) {
    // Các Mapper của đơn vị công việc này tham gia giao dịch của tác vụ.
}
```

Điều này tạo phạm vi theo từng tác vụ khi cấu hình và cách gọi phù hợp. Nó không tạo bảo đảm “mọi tác vụ cùng rollback” nếu một tác vụ khác thất bại.

Không truyền một `SqlSession`, `Connection` hoặc Mapper gắn phiên trực tiếp sang các luồng để cố giữ cùng giao dịch. Cần thiết kế lại đơn vị công việc hoặc chiến lược phối hợp dữ liệu.

## 9. An toàn luồng của Mapper không thay thế xử lý đồng thời ở cơ sở dữ liệu

Hai luồng có hai phiên riêng vẫn có thể đọc và cập nhật cùng một bản ghi. MyBatis không tự ngăn mọi lỗi lost update hoặc tự kiểm tra phiên bản entity.

Ví dụ thao tác giảm tồn kho cần một điều kiện SQL phù hợp:

```sql
UPDATE stock
SET available = available - :quantity
WHERE id = :id
  AND available >= :quantity;
```

Trong Mapper, bind tham số bằng `#{...}` và kiểm tra số hàng tác động theo cơ chế thực thi đang dùng. Tùy nghiệp vụ, còn có thể cần optimistic locking, khóa bi quan hoặc ràng buộc cơ sở dữ liệu.

Đây là hai câu hỏi độc lập:

- Các luồng có đang sử dụng đúng phạm vi đối tượng Java/MyBatis không?
- Các giao dịch đồng thời có bảo vệ đúng bất biến dữ liệu không?

Giải quyết câu đầu chưa tự giải quyết câu sau. Ngược lại, một câu SQL khóa tốt cũng không khiến việc chia sẻ một `DefaultSqlSession` giữa các luồng trở thành cách dùng hợp lệ.

## 10. Kết quả trả về và trạng thái tự viết vẫn cần hợp đồng riêng

Với local cache, cùng một phiên có thể trả cùng tham chiếu đối tượng cho truy vấn lặp. Nếu ứng dụng đưa tham chiếu đó sang luồng khác rồi cùng sửa, nguy cơ nằm ở đối tượng dữ liệu được chia sẻ.

Một `List` thông thường cũng không tự an toàn khi một luồng duyệt còn luồng khác thêm/xóa. Hạ tầng MyBatis không tự sao chép toàn bộ kết quả để biến mọi luồng xử lý thành độc lập.

Các lựa chọn thiết kế gồm giữ dữ liệu trong phạm vi tác vụ, dùng model bất biến phù hợp hoặc tạo bản sao theo nhu cầu. Sao chép vỏ danh sách không tự sao chép các phần tử mutable bên trong.

Trong cache cấp hai chỉ đọc, nhiều người đọc còn có thể nhận cùng tham chiếu theo cấu hình. Cần giữ đúng hợp đồng không sửa dữ liệu dùng chung; không dựa vào việc mỗi luồng có một phiên để kết luận mọi đối tượng đều độc lập.

## 11. Cursor và tài nguyên đọc không nên bị chuyển tùy tiện giữa luồng

Một cursor đang duyệt gắn với phiên, statement, ResultSet và kết nối. Không trả cursor từ một tác vụ đã đóng phiên rồi mong luồng khác tiếp tục đọc an toàn.

Nếu cần xử lý song song dữ liệu đọc được, có thể đọc một lô model phẳng trong phạm vi hợp lệ, đóng tài nguyên đọc rồi phân phối các giá trị đã tải. Hàng đợi và số tác vụ phải có giới hạn để không biến xử lý song song thành tích lũy toàn bộ dữ liệu trong bộ nhớ.

Với một transaction của Spring, không giả định việc chuyển sang luồng khác vẫn giữ đúng ngữ cảnh nguồn dữ liệu định tuyến hoặc các thông tin thread-local khác. Những ngữ cảnh đó cần cơ chế truyền và dọn dẹp riêng nếu kiến trúc sử dụng chúng.

## 12. Giới hạn song song theo nguồn tài nguyên thật

Có thể mở phiên riêng cho mỗi tác vụ không có nghĩa nên mở số lượng tác vụ không giới hạn. Các phiên cùng lấy kết nối từ pool và tạo tải lên cùng cơ sở dữ liệu.

Nếu số tác vụ lớn hơn nhiều so với khả năng phục vụ của pool hoặc cơ sở dữ liệu, kết quả có thể là chờ kết nối lâu hơn, tăng timeout và tăng xung đột khóa.

Cần chọn mức song song dựa trên loại công việc, kích thước pool, thời gian giữ kết nối và tải cơ sở dữ liệu. Đừng tạo factory riêng hoặc pool riêng cho mỗi tác vụ chỉ để tránh giới hạn hiện tại.

Với batch hoặc tác vụ có giao dịch dài, chú ý lượng dữ liệu và statement đang giữ trong từng phiên. Nhiều phiên độc lập vẫn có thể cùng tạo áp lực bộ nhớ nếu mỗi phiên giữ quá nhiều trạng thái.

## 13. Cách kiểm chứng thiết kế

| Tình huống | Điều cần xác nhận |
|---|---|
| Nhiều tác vụ dùng MyBatis trực tiếp | Mỗi tác vụ có phạm vi mở/đóng phiên riêng |
| Nhiều request inject cùng Mapper Spring | Mapper đi qua template và phiên được điều phối đúng ngữ cảnh |
| Một tác vụ thất bại | Tài nguyên của nó được đóng và giao dịch xử lý đúng chính sách |
| Có tác vụ chạy trên executor | Ranh giới giao dịch được tạo ở nơi mong muốn, không suy đoán truyền từ luồng gọi |
| Hai tác vụ cùng ghi một bản ghi | Bất biến dữ liệu được bảo vệ bởi SQL/giao dịch thích hợp |
| Kết quả được chia sẻ cho nhiều luồng | Mutability và quyền sửa được kiểm soát |
| Tải vượt số kết nối khả dụng | Hàng đợi, thời gian chờ và mức song song vẫn nằm trong thiết kế |

Không viết một test chia sẻ phiên chạy được vài lần rồi kết luận phiên an toàn luồng. Thiết kế cần tuân theo hợp đồng của API; kiểm thử tải và tích hợp giúp xác nhận cách điều phối cùng hậu quả nghiệp vụ, không thay đổi hợp đồng đó.

## 14. Quy tắc áp dụng

Dùng chung factory đã cấu hình ổn định, cấp phiên trực tiếp theo đơn vị công việc và giữ Mapper lấy từ phiên trong cùng phạm vi. Trong Spring, inject Mapper do MyBatis-Spring quản lý và để template chọn phiên theo giao dịch.

Khi chuyển sang xử lý song song, xác định riêng phạm vi phiên, phạm vi giao dịch và quyền sửa dữ liệu trả về. Ba phạm vi này cần phối hợp rõ ràng để ứng dụng vừa sử dụng MyBatis đúng cách vừa giữ được tính đúng đắn của dữ liệu đồng thời.
