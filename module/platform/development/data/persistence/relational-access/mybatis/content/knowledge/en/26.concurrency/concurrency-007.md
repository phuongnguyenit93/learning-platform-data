# Khóa bi quan bằng cú pháp hệ quản trị hỗ trợ

Khóa bi quan giữ quyền truy cập cần thiết trên dữ liệu trong lúc một giao dịch đọc, kiểm tra và cập nhật nó. Với MyBatis, khóa thường được biểu đạt bằng SQL của hệ quản trị, chẳng hạn `SELECT ... FOR UPDATE`, chứ không phải bằng một chế độ khóa tự động áp lên mọi mapper.

Để khóa có ý nghĩa, câu SQL phải thực sự được gửi đến cơ sở dữ liệu và giao dịch phải tồn tại đến hết phần công việc cần bảo vệ. Một SELECT bị trả từ cache hoặc một transaction kết thúc ngay sau bước đọc đều không cung cấp vùng bảo vệ mà service có thể đang kỳ vọng.

## 1. Khóa bảo vệ một khoảng thời gian, không chỉ một câu SELECT

Ví dụ hai giao dịch cùng muốn giữ tồn kho:

```text
A đọc tồn kho = 5
B đọc tồn kho = 5
A tính giá trị mới = 2
B tính giá trị mới = 1
A ghi 2
B ghi 1
```

Nếu cả hai ghi giá trị tuyệt đối đã tính từ cùng một trạng thái cũ, một thay đổi có thể bị mất.

Với khóa bi quan phù hợp:

```text
A bắt đầu transaction
A SELECT ... FOR UPDATE -> khóa hàng tồn kho
B muốn khóa/cập nhật cùng hàng -> chờ hoặc nhận kết quả theo chính sách
A kiểm tra và cập nhật
A commit/rollback -> giải phóng khóa
B tiếp tục theo trạng thái và isolation của giao dịch B
```

Khóa do cơ sở dữ liệu quản lý nên có thể điều phối nhiều luồng, nhiều tiến trình và nhiều instance cùng truy cập tài nguyên đó. Phạm vi và khả năng tương thích giữa các loại khóa vẫn phụ thuộc hệ quản trị.

## 2. MyBatis thực thi SQL, không tự dịch một LockMode chung

Mapper có thể khai báo SQL khóa bằng XML hoặc annotation. MyBatis không mặc định chuyển một cú pháp khóa chung thành mọi dialect.

| Hệ quản trị hoặc cơ chế | Mẫu cần xem xét |
|---|---|
| PostgreSQL | `SELECT ... FOR UPDATE` và các biến thể được hỗ trợ |
| MySQL với engine giao dịch phù hợp | `SELECT ... FOR UPDATE`, với hành vi phụ thuộc engine/isolation/index |
| Oracle | `SELECT ... FOR UPDATE`, có các lựa chọn chờ theo cú pháp hỗ trợ |
| SQL Server | Các lock hint như `UPDLOCK`, kết hợp chính sách isolation/hint thích hợp |

Các mẫu trên không có nghĩa chúng hoàn toàn tương đương về row lock, range lock hoặc hành vi khi chưa có hàng. Cần kiểm tra cú pháp của phiên bản DB và driver đang dùng, rồi viết statement theo đúng yêu cầu.

Nếu hỗ trợ nhiều DB, có thể tách statement theo `databaseId` hoặc tổ chức mapper/dialect có chủ đích. Không thêm `FOR UPDATE` vào mọi SQL rồi coi đó là tính năng đa cơ sở dữ liệu của MyBatis.

## 3. Ví dụ PostgreSQL: khóa một hàng tồn kho

Schema minh họa:

```sql
CREATE TABLE stock (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL,
    CONSTRAINT ck_stock_non_negative CHECK (available_quantity >= 0)
);
```

DTO:

```java
public class StockRow {
    private Long productId;
    private Integer availableQuantity;

    public Long getProductId() { return productId; }
    public void setProductId(Long productId) {
        this.productId = productId;
    }
    public Integer getAvailableQuantity() { return availableQuantity; }
    public void setAvailableQuantity(Integer availableQuantity) {
        this.availableQuantity = availableQuantity;
    }
}
```

Mapper:

```java
public interface StockMapper {
    StockRow lockByProductId(
        @org.apache.ibatis.annotations.Param("productId") long productId
    );

    int decrease(
        @org.apache.ibatis.annotations.Param("productId") long productId,
        @org.apache.ibatis.annotations.Param("quantity") int quantity
    );
}
```

XML:

```xml
<mapper namespace="com.example.stock.StockMapper">
    <resultMap id="stockMap" type="com.example.stock.StockRow">
        <id property="productId" column="product_id"/>
        <result property="availableQuantity" column="available_quantity"/>
    </resultMap>

    <select id="lockByProductId"
            resultMap="stockMap"
            useCache="false"
            flushCache="true">
        SELECT product_id, available_quantity
        FROM stock
        WHERE product_id = #{productId}
        FOR UPDATE
    </select>

    <update id="decrease">
        UPDATE stock
        SET available_quantity = available_quantity - #{quantity}
        WHERE product_id = #{productId}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

Package và vị trí resource cần khớp cấu hình dự án. Điều kiện không âm trong UPDATE và constraint là lớp kiểm tra bổ sung, không phải lý do để bỏ qua việc thiết kế concurrency ở các đường ghi khác.

## 4. Service phải giữ giao dịch qua cả đọc và ghi

```java
@org.springframework.stereotype.Service
public class StockReservationService {
    private final StockMapper mapper;

    public StockReservationService(StockMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional
    public void reserve(long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity phải lớn hơn 0");
        }

        StockRow stock = mapper.lockByProductId(productId);
        if (stock == null) {
            throw new IllegalStateException("Không có hàng tồn kho");
        }
        if (stock.getAvailableQuantity() < quantity) {
            throw new IllegalStateException("Không đủ tồn kho");
        }

        int changed = mapper.decrease(productId, quantity);
        if (changed != 1) {
            throw new IllegalStateException("Cập nhật tồn kho không thành công");
        }
    }
}
```

Ví dụ dùng executor thực thi DML thông thường, chẳng hạn SIMPLE, để số dòng ảnh hưởng có ý nghĩa ngay tại lời gọi. Với BATCH, không được áp dụng nguyên cách kiểm tra giá trị `int` trước khi batch thực thi.

Lời gọi service phải đi qua bean proxy Spring, và transaction manager phải quản lý đúng datasource của mapper. Nếu có nhiều manager, chỉ rõ tên manager thích hợp.

Không đặt phương thức này dưới transaction read-only. Một locking read như `FOR UPDATE` có yêu cầu khác truy vấn chỉ đọc thông thường, và một số DB sẽ từ chối nó trong transaction read-only.

## 5. Vì sao lock SELECT cần tránh cache?

Khóa chỉ được cơ sở dữ liệu thiết lập khi câu SQL khóa được thực thi. Nếu MyBatis trả một đối tượng đã cache mà không gửi SELECT, application code không thể suy ra rằng mình đã lấy khóa.

Hai cấu hình trong ví dụ có vai trò riêng:

| Thuộc tính | Vai trò ở lời gọi SELECT cấp ngoài thông thường |
|---|---|
| `useCache="false"` | Không dùng cache cấp hai cho statement khóa |
| `flushCache="true"` | Xóa local cache trước truy vấn, đồng thời yêu cầu invalidation cache liên quan theo cơ chế MyBatis |

Chỉ `useCache=false` chưa đủ vì nó không tắt local cache của session. Cấu hình flush cần được cân nhắc với phạm vi cache namespace, nhưng câu khóa không nên phụ thuộc một cache hit thay thế truy cập DB.

Nếu dùng annotation:

```java
@org.apache.ibatis.annotations.Select("""
    SELECT product_id, available_quantity
    FROM stock
    WHERE product_id = #{productId}
    FOR UPDATE
    """)
@org.apache.ibatis.annotations.Options(
    useCache = false,
    flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.TRUE
)
StockRow lockByProductId(long productId);
```

Cần bổ sung result mapping phù hợp cho tên cột/thuộc tính, hoặc cấu hình auto-mapping đã được kiểm chứng. Text block yêu cầu mức Java hỗ trợ.

## 6. Khóa mất hiệu lực nếu transaction kết thúc quá sớm

Mẫu không bảo vệ toàn bộ phần công việc:

```java
public void reserveWithoutTransaction(long productId, int quantity) {
    StockRow stock = mapper.lockByProductId(productId);
    // Lời gọi mapper có thể đã kết thúc session/transaction riêng.
    check(stock, quantity);
    mapper.decrease(productId, quantity);
}
```

Ngoài transaction Spring chung, session của SELECT qua template thường được hoàn tất sau lời gọi. Khóa không được giữ để bảo vệ bước kiểm tra và UPDATE tiếp theo như người viết kỳ vọng.

Tương tự, không trả đối tượng đã khóa từ một service transaction rồi cập nhật ở bên gọi sau khi transaction đó đã kết thúc.

Trong một transaction Spring, application code không gọi `commit()`, `rollback()` hay `close()` trên `SqlSessionTemplate`. Các thao tác đó do transaction manager và MyBatis-Spring quản lý. Việc tự can thiệp connection có thể làm vùng khóa kết thúc ngoài ý muốn.

## 7. Khóa một hàng không bảo vệ mọi quy tắc liên quan

Một lock tồn kho bảo vệ hàng mà DB đã khóa theo kiểu khóa tương ứng. Nó không tự bảo vệ:

- Một bản ghi chưa tồn tại.
- Tổng hợp trên nhiều hàng chưa được khóa theo giao thức.
- Một quota tính trên bảng khác.
- Một tác nhân khác ghi đè giá trị đã tính từ trước mà không có kiểm soát phù hợp.
- Tác dụng phụ HTTP, file hoặc email.

DML cạnh tranh trên cùng hàng sẽ tương tác với khóa DB, nhưng nếu một bên đã tính giá trị tuyệt đối từ dữ liệu cũ rồi ghi sau khi khóa được nhả, vẫn cần xem xét lost update. Mọi đường thay đổi dữ liệu phải dùng một giao thức đúng: locking read, optimistic version, cập nhật có điều kiện hoặc cơ chế phù hợp.

Nếu bất biến là “mỗi tenant chỉ có một SKU”, unique constraint vẫn là lớp bảo vệ cần thiết. SELECT FOR UPDATE không mặc định tạo khóa cho một hàng chưa có; range/gap/predicate locking phụ thuộc DB, index và isolation.

## 8. NOWAIT và chính sách chờ

Nếu DB hỗ trợ, có thể yêu cầu không chờ khi khóa không sẵn sàng:

```sql
SELECT product_id, available_quantity
FROM stock
WHERE product_id = #{productId}
FOR UPDATE NOWAIT;
```

Đây là cú pháp minh họa PostgreSQL. Khi không lấy được khóa, thao tác có thể thất bại thay vì chờ đến khi giao dịch khác kết thúc.

Application code cần quyết định cách biểu đạt:

- Yêu cầu đang xung đột và có thể thử lại.
- Tác vụ được đưa vào hàng đợi.
- Từ chối thao tác theo chính sách nghiệp vụ.

Không coi mọi lỗi truy cập dữ liệu là “đang bận”. Cần nhận diện nguyên nhân phù hợp theo cơ chế dịch exception và thông tin driver/DB.

Một lỗi khóa có thể làm transaction không còn dùng được theo cơ chế DB hoặc bị đánh dấu rollback-only. Bắt exception rồi SELECT/UPDATE tiếp trong cùng transaction không phải cách xử lý dùng chung an toàn.

## 9. SKIP LOCKED thay đổi tập kết quả

Với tác vụ lấy việc từ một hàng đợi database, một số DB hỗ trợ bỏ qua các hàng đang bị khóa. Ví dụ PostgreSQL:

```sql
SELECT id, payload
FROM work_item
WHERE state = 'PENDING'
ORDER BY created_at ASC, id ASC
LIMIT #{batchSize}
FOR UPDATE SKIP LOCKED;
```

Những hàng đang bị worker khác khóa có thể không xuất hiện. Vì vậy, kết quả rỗng không nhất thiết có nghĩa không còn việc; có thể việc đang được xử lý hoặc đang bị khóa.

Cần ghi nhận trạng thái nhận việc trong cùng transaction rồi commit nhanh trước phần xử lý dài, với chính sách phục hồi phù hợp nếu worker lỗi. Chỉ SELECT rồi nhả khóa mà không đổi trạng thái có thể khiến worker khác lấy lại cùng việc sau đó.

`SKIP LOCKED` không phù hợp mặc định với một thao tác nghiệp vụ yêu cầu lấy đúng một sản phẩm cụ thể: bỏ qua hàng bận rồi báo “không tồn tại” là sai hợp đồng.

Nó cũng không tự bảo đảm công bằng hoặc không có việc bị trì hoãn lâu. Cần kiểm chứng hành vi hàng đợi theo yêu cầu hệ thống.

## 10. Khóa theo cú pháp SQL Server cần hiểu lock hint

Một mẫu có thể được xem xét trên SQL Server:

```sql
SELECT product_id, available_quantity
FROM stock WITH (UPDLOCK, ROWLOCK)
WHERE product_id = #{productId};
```

`UPDLOCK` và `ROWLOCK` là các hint có ý nghĩa riêng của SQL Server, không phải phép thay thế ký tự đơn giản cho mọi trường hợp `FOR UPDATE`.

Không coi `ROWLOCK` là bảo đảm tuyệt đối rằng mọi tài nguyên liên quan chỉ bị khóa ở mức một hàng trong mọi kế hoạch hoặc mọi trạng thái hệ thống. Index, lock escalation, isolation và các hint khác có thể ảnh hưởng hành vi thực tế.

Nếu cần bảo vệ khoảng khóa hoặc trường hợp chưa có bản ghi, phải thiết kế theo semantics DB tương ứng. Đừng thêm hint mạnh hơn chỉ để hết một test race mà không đánh giá phạm vi khóa và throughput.

## 11. Giảm deadlock bằng thứ tự khóa nhất quán

Một deadlock điển hình:

```text
A khóa sản phẩm 10, sau đó muốn khóa 20
B khóa sản phẩm 20, sau đó muốn khóa 10
```

Khi một ca sử dụng cần nhiều hàng, có thể quy định tất cả đường xử lý lấy khóa theo cùng thứ tự khóa chính:

```java
List<Long> ids = requestedIds.stream().distinct().sorted().toList();
for (Long id : ids) {
    mapper.lockByProductId(id);
}
```

Sau khi có đủ dữ liệu cần bảo vệ, thực hiện kiểm tra và cập nhật trong cùng transaction. Ví dụ yêu cầu Java hỗ trợ `Stream.toList()`.

Thứ tự nhất quán giảm một nguồn deadlock, nhưng không bảo đảm không còn deadlock vì hệ thống có thể khóa thêm bảng, index hoặc tài nguyên khác.

Không mặc định `ORDER BY` trong một câu SELECT nhiều hàng luôn quyết định toàn bộ thứ tự lấy mọi khóa ở mọi kế hoạch DB. Với quy tắc khóa quan trọng, cần kiểm chứng cách truy vấn và các đường truy cập thực tế.

## 12. Giữ vùng khóa ngắn và truy vấn có phạm vi rõ ràng

Một phương thức đang giữ lock không nên chờ người dùng, gọi một dịch vụ ngoài chậm hoặc chạy một vòng tính toán dài không cần dữ liệu được bảo vệ.

Cần làm rõ trước khi lấy khóa:

- Đầu vào có hợp lệ không?
- Những công việc chuẩn bị nào không cần transaction?
- Cần khóa chính xác những hàng nào?
- Index có giúp xác định chúng hiệu quả không?
- Tác dụng phụ nào nên thực hiện sau khi commit hoặc theo quy trình riêng?

Một bộ lọc rộng hoặc thiếu index có thể làm truy vấn chậm và tương tác với phạm vi khóa lớn hơn dự kiến theo DB. Khóa bi quan không sửa một câu SQL tìm hàng kém hiệu quả.

Không mở `REQUIRES_NEW` để cập nhật chính tài nguyên mà transaction ngoài đang giữ khóa rồi chờ nó hoàn tất. Giao dịch trong có thể chờ giao dịch ngoài, trong khi bên ngoài đang chờ lời gọi bên trong trả về.

## 13. Timeout khóa khác timeout query và chờ connection

| Giới hạn | Đối tượng chính |
|---|---|
| Chờ connection từ pool | Chưa có connection để bắt đầu truy cập |
| Lock wait timeout | Đang chờ khóa DB |
| Statement timeout | Thời gian SQL theo cơ chế DB/JDBC |
| Transaction timeout | Thời gian transaction theo cơ chế manager và tài nguyên |

Đặt `timeout` trên `<select>` là yêu cầu timeout statement theo JDBC, không phải lời hứa rằng nó có cùng semantics với lock timeout riêng của mọi DB.

Nên chọn chính sách chờ phù hợp với loại yêu cầu và kiểm thử đường thất bại. Khi timeout hoặc deadlock xảy ra, thường phải kết thúc transaction lỗi trước khi thử lại toàn bộ đơn vị công việc thích hợp.

Không retry vô hạn, và không phát lại tác dụng phụ ngoài JDBC mà chưa có cơ chế chống trùng.

## 14. Khóa bi quan hay cập nhật có điều kiện?

Với thao tác chỉ trừ một lượng tồn kho, một câu UPDATE có điều kiện có thể đủ:

```sql
UPDATE stock
SET available_quantity = available_quantity - #{quantity}
WHERE product_id = #{productId}
  AND available_quantity >= #{quantity};
```

Số dòng ảnh hưởng cho biết điều kiện có được đáp ứng tại thời điểm cập nhật hay không, theo hợp đồng DB và executor thực thi thông thường.

Khóa bi quan có thể phù hợp khi cần đọc dữ liệu rồi áp dụng nhiều quyết định hoặc phối hợp nhiều thay đổi mà khó biểu đạt bằng một câu UPDATE. Nó cũng có chi phí chờ, deadlock và thời gian giữ tài nguyên.

Không chọn lock chỉ vì muốn “an toàn hơn” mà chưa xác định bất biến. Câu lệnh cập nhật nguyên tử, optimistic locking, unique constraint và pessimistic locking giải quyết những dạng cạnh tranh khác nhau.

## 15. Kiểm thử với hai transaction độc lập

Một kiểm thử tích hợp nên điều phối rõ:

```text
A bắt đầu, lấy khóa hàng X
B bắt đầu, thử lấy/cập nhật X
Xác nhận B chờ hoặc thất bại theo NOWAIT/timeout đã chọn
A commit hoặc rollback
B tiếp tục theo chính sách
Đọc trạng thái cuối bằng transaction mới
```

Dùng latch/barrier hoặc cơ chế đồng bộ trong test, có timeout hữu hạn. Không chia sẻ một `SqlSession` thủ công giữa hai luồng. Các lời gọi qua mapper bean/template cần có transaction riêng thực sự trên từng luồng.

Các ca cần kiểm tra thêm:

| Ca | Điều cần xác minh |
|---|---|
| Hai lần gọi lock trong cùng session | SQL vẫn đến DB theo cấu hình cache đã chọn |
| Không có hàng cần khóa | Không nhầm thành bảo vệ được khóa nghiệp vụ chưa tồn tại |
| Transaction rollback | Thay đổi không được lưu và khóa được giải phóng |
| NOWAIT/timeout | Lỗi được phân loại và không tiếp tục sai trong transaction lỗi |
| Nhiều hàng khóa ngược thứ tự | Có đường xử lý deadlock/retry được kiểm soát |
| SKIP LOCKED | Không nhầm hàng bận với hàng không tồn tại |
| Nhiều dialect | Mỗi cú pháp có hành vi được kiểm chứng trên DB mục tiêu |

Mock mapper không thể chứng minh khóa DB. Cơ sở dữ liệu nhúng cũng có thể không tái hiện đúng semantics của hệ quản trị sản xuất.

Khóa bi quan trong MyBatis là sự kết hợp của SQL đúng dialect, transaction còn sống và một giao thức cập nhật rõ ràng. Hãy giữ câu khóa đi xuống DB, giới hạn phạm vi/thời gian giữ khóa và thiết kế cách chờ hoặc thất bại trước khi đưa nó vào luồng nghiệp vụ.