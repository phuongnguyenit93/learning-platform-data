# Executor và cơ chế điều phối truy vấn hoặc cập nhật

## Mục tiêu bài học

Khi một phương thức Mapper được gọi, MyBatis cần quyết định có dùng kết quả trong cache hay không, có tái sử dụng statement hay không, khi nào gửi các lệnh batch xuống JDBC và khi nào hoàn tất giao dịch. Thành phần điều phối những công việc này là **Executor**.

Trong chương **Kiến trúc** của module **MYBATIS**, hiểu Executor giúp bạn chủ động viết SQL và giải thích cách tham số, kết quả, tài nguyên và giao dịch phối hợp với nhau. Kiến thức này là nền tảng để sử dụng Mapper, `SqlSession`, `resultMap`, SQL động, `TypeHandler`, cache, batch và tích hợp Spring Boot có kiểm soát.

Sau bài học, bạn có thể:

- Theo dõi lời gọi Mapper từ `SqlSession` đến JDBC và ngược lại.
- Phân biệt Executor với các handler xử lý statement, tham số và kết quả.
- Lựa chọn giữa `SIMPLE`, `REUSE` và `BATCH` dựa trên hành vi thực thi.
- Giải thích tác động của truy vấn, cập nhật, flush, commit và rollback.
- Nhận diện lỗi thường gặp khi kiểm thử hoặc tối ưu luồng truy cập dữ liệu.

## 1. Executor nằm ở đâu trong kiến trúc MyBatis?

Executor là abstraction nội bộ được `SqlSession` sử dụng để điều phối truy vấn và cập nhật. Trong cách dùng thông thường, ứng dụng gọi Mapper hoặc `SqlSession`; ứng dụng không cần tự tạo Executor.

```mermaid
flowchart TD
    A[Service của ứng dụng] --> B[Mapper proxy]
    B --> C[SqlSession]
    C --> D[Executor]
    D --> E[StatementHandler]
    E --> F[ParameterHandler]
    E --> G[JDBC Statement]
    G --> H[Cơ sở dữ liệu]
    H --> G
    G --> I[ResultSetHandler]
    I --> D
    D --> C
    C --> A
```

Sơ đồ thể hiện quan hệ trách nhiệm chính, không phải mọi lời gọi phương thức nội bộ. Khi có cache hoặc batch, lời gọi Mapper có thể chưa tạo ra lượt thực thi SQL tại DB ngay lúc đó.

| Thành phần | Trách nhiệm chính |
| --- | --- |
| Mapper proxy | Chuyển lời gọi phương thức Java thành thao tác mapped statement |
| `SqlSession` | Cung cấp API truy vấn, cập nhật, flush và quản lý vòng đời sử dụng |
| `MappedStatement` | Mô tả câu lệnh: ID, loại lệnh, cách tạo SQL, ánh xạ và tùy chọn |
| `Executor` | Điều phối cache, chiến lược statement, batch và thao tác giao dịch |
| `StatementHandler` | Chuẩn bị và thực thi JDBC statement theo loại câu lệnh |
| `ParameterHandler` | Bind giá trị tham số vào statement |
| `ResultSetHandler` | Đọc và ánh xạ kết quả JDBC sang kết quả Java |
| `TypeHandler` | Chuyển đổi giữa giá trị Java và kiểu JDBC khi bind hoặc đọc |

Executor không tự viết lại SQL để sửa JOIN sai, không tự quyết định quy tắc nghiệp vụ và không thay thế bộ tối ưu truy vấn của DB. Chọn chiến lược Executor là thay đổi cách MyBatis tổ chức việc thực thi SQL đã khai báo.

## 2. Những đối tượng mà Executor phối hợp

### 2.1. MappedStatement: định danh và chính sách câu lệnh

Với Mapper XML, namespace kết hợp ID của câu lệnh tạo thành định danh mapped statement:

```text
example.inventory.StockMapper.findById
example.inventory.StockMapper.decreaseStock
```

`MappedStatement` chứa thông tin cần để thực thi: loại thao tác, nguồn tạo SQL, ánh xạ kết quả, lựa chọn statement và chính sách như `useCache` hoặc `flushCache`.

Mapped statement không đồng nghĩa với một `PreparedStatement` tồn tại suốt đời ứng dụng. Metadata có thể dùng lại qua nhiều session, còn tài nguyên JDBC có vòng đời khác.

### 2.2. BoundSql: SQL cụ thể của một lần gọi

Sau khi xử lý SQL động theo đầu vào, MyBatis có `BoundSql` mô tả SQL cụ thể, parameter mappings và thông tin bổ sung cần cho việc bind.

```sql
SELECT id, stock FROM product WHERE id = ?
```

Đầu vào khác nhau có thể tạo hình dạng SQL khác nhau:

```sql
SELECT id, stock FROM product WHERE stock >= ?

SELECT id, stock FROM product WHERE stock >= ? AND id > ?
```

Sự khác nhau này ảnh hưởng khóa cache, khả năng tái sử dụng statement và cách gom batch. Chỉ nhìn tên phương thức Mapper chưa đủ để khẳng định hai lần gọi có cùng hành vi thực thi.

### 2.3. Transaction: tài nguyên giao dịch phía dưới

Executor phối hợp abstraction `Transaction` để lấy connection, commit, rollback và đóng tài nguyên theo cơ chế được cấu hình.

Cần phân biệt:

- **Executor:** chiến lược điều phối thực thi của MyBatis.
- **Connection:** kết nối JDBC mang trạng thái giao dịch ở tầng driver/DB.
- **Transaction manager:** thành phần quản lý ranh giới giao dịch, có thể thuộc cơ chế MyBatis trực tiếp hoặc thuộc Spring khi tích hợp.

Executor không tạo giao dịch phân tán chỉ vì nhiều Mapper cùng được gọi. Những câu lệnh cần nguyên tử phải thực sự tham gia cùng tài nguyên và ranh giới giao dịch phù hợp.

## 3. Luồng truy vấn: khi nào Executor chạm tới DB?

Xét lời gọi:

```java
ProductStock product = mapper.findById(101L);
```

Với truy vấn danh sách/đối tượng thông thường, luồng xử lý có thể hình dung như sau:

1. Mapper và `SqlSession` xác định mapped statement, đầu vào và kiểu kết quả.
2. MyBatis tạo SQL cụ thể cùng thông tin bind tham số.
3. Executor kiểm tra những điều kiện cache liên quan.
4. Nếu chưa có kết quả phù hợp, Executor giao việc thực thi cho `StatementHandler`.
5. `ParameterHandler` bind dữ liệu; JDBC thực thi SQL.
6. `ResultSetHandler` đọc kết quả và thực hiện ánh xạ.
7. Kết quả được trả về; việc lưu cache được áp dụng theo chính sách tương ứng.

```mermaid
flowchart TD
    A[Truy vấn qua SqlSession] --> B{Cache cấp hai có áp dụng và có kết quả?}
    B -- Có --> R[Trả kết quả]
    B -- Không --> C{Cache cục bộ có kết quả?}
    C -- Có --> R
    C -- Không --> D[Chọn hoặc chuẩn bị statement]
    D --> E[Bind tham số]
    E --> F[Thực thi JDBC]
    F --> G[Ánh xạ kết quả]
    G --> H[Xử lý cache theo chính sách]
    H --> R
```

Sơ đồ áp dụng cho đường truy vấn thông thường, không bao quát mọi nhánh như cursor, stored procedure, result handler tùy chỉnh hoặc truy vấn lồng nhau. Những nhánh đó có điều kiện cache và vòng đời tài nguyên riêng.

### 3.1. Khóa cache chứa nhiều thông tin hơn tên phương thức

Khóa cache của truy vấn thông thường kết hợp những dữ liệu như:

- ID mapped statement.
- Offset và giới hạn của `RowBounds`.
- SQL cụ thể sau khi xử lý SQL động.
- Giá trị đầu vào có liên quan đến việc bind.
- ID môi trường khi có cấu hình môi trường tương ứng.

Do đó, `findById(101L)` và `findById(102L)` không dùng chung kết quả chỉ vì gọi cùng phương thức. Ngược lại, hai đầu vào tạo cùng SQL và cùng các giá trị có ý nghĩa với truy vấn có thể tạo cùng khóa cache dù là hai đối tượng Java khác nhau.

### 3.2. Cache hit thay đổi cách đọc log

Nếu gọi cùng truy vấn hai lần trong một session và kết quả lần đầu còn trong cache cục bộ, lần hai có thể không tạo lượt truy cập JDBC mới:

```text
Mapper được gọi 2 lần
SQL tại DB chỉ thực thi 1 lần
```

Số lần gọi Mapper không luôn bằng số lần thực thi SQL. Khi đo hiệu năng hoặc kiểm thử số truy vấn, cần xác định bạn đang đo ở tầng nào.

### 3.3. Ánh xạ có thể kéo theo truy vấn khác

Ánh xạ liên kết bằng nested select có thể kích hoạt thêm truy vấn khi tạo hoặc truy cập đối tượng liên quan, tùy cấu hình tải dữ liệu. Executor tham gia điều phối nhưng không tự gộp chúng thành JOIN.

Vì vậy, chọn `REUSE` hoặc `BATCH` không tự giải quyết N+1. Cần xem thiết kế SQL và ánh xạ để giảm số lần truy vấn khi cần.

## 4. BaseExecutor và CachingExecutor

### 4.1. Phần dùng chung trong BaseExecutor

`BaseExecutor` là lớp nền cho `SimpleExecutor`, `ReuseExecutor` và `BatchExecutor`. Nó tập trung những hành vi chung:

- Quản lý cache cục bộ và trạng thái phục vụ truy vấn.
- Điều phối một số tình huống tải liên kết và truy vấn lồng nhau.
- Quản lý tham chiếu giao dịch và trạng thái đóng.
- Cung cấp khung xử lý query, update, flush, commit và rollback.
- Giao phần thực thi cụ thể cho từng chiến lược.

Cách phân chia này cho phép những quy tắc chung được dùng lại, trong khi chiến lược sử dụng statement có thể thay đổi.

### 4.2. CachingExecutor là lớp bọc cho cache cấp hai

Khi cơ chế cache tương ứng được bật, `CachingExecutor` có thể bọc Executor thực thi bên trong:

```text
SqlSession
    → CachingExecutor
        → SimpleExecutor / ReuseExecutor / BatchExecutor
            → JDBC
```

`CachingExecutor` phối hợp cache cấp hai với vòng đời giao dịch. Executor bên trong vẫn chịu trách nhiệm chiến lược statement và cache cục bộ.

Chỉ có lớp bọc này không có nghĩa mọi truy vấn đều được cache cấp hai. Namespace cần cấu hình cache phù hợp, statement phải cho phép dùng cache và đường gọi phải thỏa điều kiện áp dụng.

### 4.3. Hai cấp cache không có cùng phạm vi

| Thuộc tính | Cache cục bộ, thường gọi cấp một | Cache cấp hai |
| --- | --- | --- |
| Nơi gắn về mặt kiến trúc | Executor/session | Cache theo namespace hoặc quan hệ tham chiếu cache |
| Chia sẻ giữa session | Không chia sẻ như cache cấp hai | Có thể, sau các bước hoàn tất phù hợp |
| Vai trò | Tránh truy vấn lặp và hỗ trợ xử lý kết quả trong cùng ngữ cảnh | Tái sử dụng kết quả giữa các session |
| Chính sách liên quan | `localCacheScope`, clear, update, commit, rollback | `cacheEnabled`, cấu hình cache, `useCache`, `flushCache` |

Với `localCacheScope=SESSION`, cache cục bộ có thể sống qua nhiều truy vấn cho đến khi được xóa theo quy tắc. Với `STATEMENT`, dữ liệu cache cục bộ được dọn khi lời gọi truy vấn ở mức ngoài cùng hoàn tất; MyBatis vẫn có thể cần trạng thái tạm trong quá trình xử lý một cây truy vấn.

Đặt `useCache="false"` trên select chủ yếu liên quan việc sử dụng cache cấp hai của câu lệnh. Không dùng thuộc tính này như cách duy nhất để vô hiệu hóa cache cục bộ.

## 5. Ba chiến lược Executor

### 5.1. SIMPLE: tạo statement cho từng lượt thực thi

`SimpleExecutor` chuẩn bị statement cho mỗi lượt thực thi cần tới JDBC. Sau thao tác thông thường, statement được đóng theo luồng xử lý; kết quả dạng cursor có vòng đời riêng cần được đóng đúng cách.

```text
update A → prepare → bind → execute → close
update B → prepare → bind → execute → close
```

`SIMPLE` là lựa chọn mặc định phổ biến, dễ hiểu khi lần theo log và phù hợp nhiều luồng CRUD.

`SIMPLE` không đồng nghĩa mỗi lệnh tự commit. Thời điểm commit phụ thuộc giao dịch và auto-commit, không phụ thuộc riêng tên Executor.

### 5.2. REUSE: tái sử dụng statement trong phạm vi Executor

`ReuseExecutor` giữ các statement có thể tái sử dụng dựa trên SQL cụ thể trong ngữ cảnh Executor đó:

```text
SQL A → prepare statement A → bind bộ tham số 1 → execute
SQL A → dùng lại statement A → bind bộ tham số 2 → execute
SQL B → prepare statement B → bind tham số → execute
```

Các thao tác vẫn thực thi theo từng lần gọi. `REUSE` không gom nhiều cập nhật thành JDBC batch.

Khả năng dùng lại có các giới hạn:

- Phạm vi gắn với Executor/session; không phải kho statement dùng chung toàn ứng dụng.
- SQL động tạo chuỗi SQL khác nhau sẽ ảnh hưởng khả năng dùng lại.
- Flush hoặc kết thúc giao dịch/vòng đời có thể đóng các statement đang giữ.
- Tái sử dụng statement không bảo đảm DB bỏ qua mọi bước phân tích hoặc lập kế hoạch; còn phụ thuộc driver, DB và cấu hình.

Nếu kết quả nằm trong cache, truy vấn có thể không cần dùng lại statement nào. Cache kết quả và tái sử dụng tài nguyên thực thi là hai cơ chế khác nhau.

### 5.3. BATCH: tích lũy cập nhật để thực thi theo lô

`BatchExecutor` bind tham số rồi dùng cơ chế batch JDBC cho những thao tác cập nhật phù hợp. Lời gọi Mapper có thể mới thêm lệnh vào batch, chưa thực hiện `executeBatch()`:

```text
update với bộ tham số 1 → addBatch
update với bộ tham số 2 → addBatch
update với bộ tham số 3 → addBatch
flush → executeBatch → nhận kết quả JDBC
```

`BATCH` không biến nhiều select thành truy vấn tổng hợp và không tự viết SQL dạng `INSERT ... VALUES (...), (...)`. Nó sử dụng batch JDBC; driver có thể có cơ chế tối ưu riêng.

Việc gom nhóm dựa trên SQL cụ thể và mapped statement đang được tích lũy. Những lời gọi liên tiếp cùng statement, cùng hình dạng SQL thường có điều kiện gom thuận lợi hơn:

```text
A → A → A       thường gom thành một nhóm tương ứng
A → B → A       có thể tạo ba nhóm theo thứ tự tích lũy
```

Không hiểu đây là cơ chế gom mọi SQL giống nhau trên toàn session bất kể vị trí. Sắp xếp lại đầu vào có thể tăng cơ hội gom nhóm, nhưng chỉ được làm khi thứ tự không mang ý nghĩa nghiệp vụ.

### 5.4. Bảng so sánh

| Tiêu chí | SIMPLE | REUSE | BATCH |
| --- | --- | --- | --- |
| Statement | Chuẩn bị cho từng lượt thực thi | Có thể dùng lại theo SQL trong Executor | Giữ statement và nhóm batch phù hợp |
| Cập nhật tại JDBC | Theo từng lần gọi | Theo từng lần gọi | Có thể chờ đến flush |
| Số dòng từ lời gọi update | Thông thường có kết quả ngay | Thông thường có kết quả ngay | Chưa phải số dòng thực tế từng lệnh |
| Trọng tâm | Luồng thực thi đơn giản | Giảm tạo lại statement phù hợp | Tổ chức nhiều thao tác ghi theo lô |
| Điểm cần chú ý | Ranh giới giao dịch vẫn phải đúng | Không phải cache kết quả | Lỗi và số dòng có thể xuất hiện lúc flush |

Không có lựa chọn luôn nhanh nhất. Hình dạng SQL, số thao tác, độ trễ mạng, driver, chỉ mục, contention và chi phí commit đều ảnh hưởng kết quả.

## 6. Luồng cập nhật và việc vô hiệu hóa cache

Xét thao tác trừ tồn kho:

```sql
UPDATE product
SET stock = stock - ?
WHERE id = ? AND stock >= ?
```

Luồng thường gồm:

1. `SqlSession` xác định mapped statement cập nhật.
2. Executor xử lý vô hiệu hóa cache theo phạm vi tương ứng.
3. Chiến lược cụ thể thực thi ngay hoặc thêm thao tác vào batch.
4. Tầng gọi nhận kết quả tức thời hoặc chờ kết quả batch.
5. Giao dịch được commit hoặc rollback tại ranh giới đã thiết kế.

Ở lớp nền, gọi update làm xóa cache cục bộ. Với cache cấp hai, việc làm mất hiệu lực gắn với chính sách statement/cache; các mapped statement insert, update và delete thường có `flushCache` mặc định phù hợp cho thao tác ghi.

Cần lưu ý:

- Cache cục bộ có thể bị xóa trước khi biết số dòng bị cập nhật. Update tác động `0` dòng không có nghĩa cache cục bộ chắc chắn được giữ lại.
- Cache cấp hai không theo dõi mọi bảng trong toàn DB. Namespace khác truy vấn cùng dữ liệu cần thiết kế cache phối hợp thích hợp.
- Ứng dụng khác hoặc câu JDBC ngoài cơ chế cache MyBatis có thể sửa dữ liệu mà cache không tự biết.

Cache không thay thế tính nhất quán của giao dịch hay chiến lược vô hiệu hóa dữ liệu ở cấp ứng dụng.

## 7. Flush, commit và rollback

### 7.1. Flush batch gửi lệnh chờ tới JDBC

Với `BATCH`, `flushStatements()` thực thi các nhóm cập nhật đang chờ và trả về danh sách `BatchResult`:

```java
List<BatchResult> results = session.flushStatements();
```

Sau flush, DB có thể đã thực thi lệnh, giữ khóa hoặc phát hiện vi phạm ràng buộc. Nếu giao dịch chưa commit và DB hỗ trợ rollback các thay đổi đó, chúng vẫn thuộc phần việc có thể rollback.

**Flush không đồng nghĩa commit.** Flush sau mỗi nhóm dữ liệu có thể giới hạn lượng lệnh chờ, nhưng không làm các nhóm tự trở thành giao dịch độc lập.

### 7.2. Query có thể làm batch thực thi sớm

Khi select thực sự đi vào đường truy vấn DB của `BatchExecutor`, batch đang chờ sẽ được flush trước khi truy vấn thực thi. Xen kẽ ghi và đọc có thể phá vỡ dự định tích lũy một batch lớn:

```text
xếp update A
xếp update B
select cần truy cập DB
    → flush A và B
    → thực thi select
```

Cần giữ điều kiện “thực sự đi vào đường truy vấn DB”: trả kết quả từ cache hoặc một đường xử lý khác không nên bị suy luận máy móc là đã chạy `executeBatch()`.

Đọc lại trong cùng giao dịch có thể thấy thay đổi của chính giao dịch sau khi lệnh đã thực thi. Điều này không chứng minh dữ liệu đã commit để giao dịch khác quan sát.

### 7.3. Commit phối hợp flush và giao dịch

Khi dùng MyBatis trực tiếp với giao dịch JDBC do session quản lý, commit bao gồm xử lý thao tác chờ cần thực thi rồi hoàn tất giao dịch theo cơ chế cấu hình.

Nếu flush thất bại, không thể coi commit thành công. Ứng dụng phải xử lý lỗi và rollback đúng ranh giới giao dịch.

Cache cấp hai có cơ chế đệm thay đổi theo vòng đời giao dịch. Kết quả thu thập để cache không nhất thiết lập tức xuất hiện cho session khác. Ngoài commit tường minh, cách đóng session và kết thúc session chỉ đọc cũng có thể tham gia hoàn tất trạng thái cache theo cơ chế sử dụng. Không dùng cache làm bằng chứng rằng giao dịch ghi đã commit tại DB.

### 7.4. Rollback hủy phần việc chưa commit

Cần phân biệt:

- Lệnh vẫn trong batch chưa thực thi: hủy phần việc chờ theo luồng rollback.
- Lệnh đã flush xuống DB nhưng chưa commit: rollback giao dịch để hủy thay đổi nếu chúng thuộc phạm vi có thể rollback.

Một batch thất bại có thể đã thực thi thành công vài lệnh trước khi driver báo lỗi. Vì vậy, “batch ném ngoại lệ” không đồng nghĩa “không lệnh nào chạy”. Tính nguyên tử cần giao dịch, khả năng DB và rollback đúng cách.

Với auto-commit, bạn không có cùng bảo đảm rollback cho chuỗi cập nhật như khi chúng nằm trong một giao dịch tường minh. Không dùng auto-commit cho ví dụ cần tất cả hoặc không gì cả.

## 8. Ví dụ: cập nhật tồn kho cần biết số dòng ngay

### 8.1. Mô hình và Mapper

Ví dụ dùng bảng tối giản; ID được cấp từ bên ngoài:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    stock INTEGER NOT NULL
);

INSERT INTO product (id, stock) VALUES (101, 10);
```

Đối tượng kết quả:

```java
package example.inventory;

public class ProductStock {
    private Long id;
    private Integer stock;

    public ProductStock() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Integer getStock() {
        return stock;
    }

    public void setStock(Integer stock) {
        this.stock = stock;
    }
}
```

Interface Mapper:

```java
package example.inventory;

import org.apache.ibatis.annotations.Param;

public interface StockMapper {
    ProductStock findById(@Param("id") long id);

    int decreaseStock(
        @Param("id") long id,
        @Param("quantity") int quantity
    );
}
```

Mapper XML tương ứng:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.inventory.StockMapper">
    <resultMap id="stockResult" type="example.inventory.ProductStock">
        <id property="id" column="id" />
        <result property="stock" column="stock" />
    </resultMap>

    <select id="findById" resultMap="stockResult">
        SELECT id, stock
        FROM product
        WHERE id = #{id}
    </select>

    <update id="decreaseStock">
        UPDATE product
        SET stock = stock - #{quantity}
        WHERE id = #{id}
          AND stock &gt;= #{quantity}
    </update>
</mapper>
```

Giả định Mapper đã đăng ký và `SqlSessionFactory` đã kết nối DB. Không khai báo cache cấp hai trong XML này để dễ quan sát cache cục bộ và cập nhật.

### 8.2. Dùng SIMPLE và giao dịch tường minh

Phương thức sau đặt trong service dùng MyBatis trực tiếp. Các kiểu session được import từ `org.apache.ibatis.session`, còn `StockMapper` thuộc package ở trên:

```java
public void reserve(
        SqlSessionFactory factory,
        long productId,
        int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
    }

    try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);
            int affected = mapper.decreaseStock(productId, quantity);

            if (affected != 1) {
                throw new IllegalStateException(
                    "Sản phẩm không tồn tại hoặc không đủ tồn kho"
                );
            }

            // Các thao tác ghi liên quan phải dùng cùng giao dịch này.
            session.commit();
        } catch (RuntimeException ex) {
            session.rollback();
            throw ex;
        }
    }
}
```

`false` ở `openSession` lựa chọn không auto-commit trong ví dụ. Kiểm tra số lượng dương là cần thiết: số âm có thể khiến phép trừ trong SQL làm tăng tồn kho trái ý định.

Với `SIMPLE`, lời gọi update có kết quả để kiểm tra ngay. Điều kiện `stock >= quantity` được kiểm tra trong lệnh cập nhật tại DB, giảm rủi ro của việc đọc tồn kho rồi tính giá trị mới ở Java trước khi ghi.

Đây là mẫu giải thích luồng cơ bản. Trong mã hạ tầng hoàn chỉnh, nếu rollback cũng lỗi, cần giữ được nguyên nhân ban đầu cùng thông tin lỗi rollback để chẩn đoán.

## 9. Cùng Mapper nhưng dùng BATCH: hợp đồng kết quả thay đổi

Không lấy mã phần trước rồi chỉ thay `SIMPLE` bằng `BATCH` và tiếp tục kiểm tra `affected != 1` ngay sau mỗi lời gọi.

Với `BATCH`, giá trị `int` trả về tức thời từ update là giá trị phục vụ cơ chế batch của MyBatis, chưa phải số dòng thực tế. Số dòng phải lấy từ kết quả sau flush.

Ví dụ dưới đây giữ một đơn vị cho từng sản phẩm. Nó yêu cầu driver trả số dòng chính xác; nếu driver báo không xác định, ví dụ chủ động thất bại để không khẳng định sai rằng đủ hàng:

```java
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

// Phương thức đặt trong service dùng MyBatis trực tiếp.
public void reserveOneEach(
        SqlSessionFactory factory,
        List<Long> productIds) {
    if (productIds == null || productIds.isEmpty()) {
        throw new IllegalArgumentException("Danh sách phải có dữ liệu");
    }
    for (Long id : productIds) {
        if (id == null) {
            throw new IllegalArgumentException("ID không được null");
        }
    }

    try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);

            for (Long id : productIds) {
                mapper.decreaseStock(id, 1);
                // Chưa kết luận số dòng tác động ở đây.
            }

            List<BatchResult> results = session.flushStatements();
            for (BatchResult result : results) {
                for (int count : result.getUpdateCounts()) {
                    if (count == Statement.SUCCESS_NO_INFO) {
                        throw new IllegalStateException(
                            "Driver không cung cấp số dòng chính xác"
                        );
                    }
                    if (count != 1) {
                        throw new IllegalStateException(
                            "Có sản phẩm không cập nhật đúng một dòng"
                        );
                    }
                }
            }

            session.commit();
        } catch (RuntimeException ex) {
            session.rollback();
            throw ex;
        }
    }
}
```

Các phương thức minh họa được đặt trong lớp Java thích hợp, với `StockMapper` cùng package hoặc được import. Bài không bao gồm cấu hình tạo factory hay mã khởi động ứng dụng.

Cần đọc đúng kết quả batch:

- `BatchResult` đại diện một nhóm thực thi, không nhất thiết một lời gọi Mapper.
- Update counts cho biết kết quả các lệnh trong nhóm theo thông tin driver trả về.
- `Statement.SUCCESS_NO_INFO` nghĩa thực thi thành công nhưng không cung cấp số dòng; không tương đương `1`.
- `Statement.EXECUTE_FAILED`, nếu xuất hiện trong thông tin batch liên quan, không phải số dòng cập nhật thành công. Nhiều lỗi được báo bằng ngoại lệ lúc flush.
- Nếu ID lặp, ví dụ trừ một đơn vị cho mỗi lần xuất hiện. Muốn mỗi sản phẩm chỉ xuất hiện một lần phải kiểm tra hoặc chuẩn hóa đầu vào theo nghiệp vụ.

Với bài toán cần quyết định ngay sau mỗi cập nhật có điều kiện, `SIMPLE` thường dễ kiểm soát hơn. `BATCH` phù hợp khi chấp nhận kiểm tra theo lô và đã kiểm thử driver trên DB đích.

Với dữ liệu lớn, có thể flush định kỳ để giảm lượng tham số và statement chờ giữ trong bộ nhớ. Nhưng giao dịch rất dài vẫn có thể giữ khóa và tài nguyên DB lâu dù chia nhiều lần flush. Nếu chia cả commit, phải chấp nhận các nhóm đã commit không bị hủy bởi lỗi nhóm sau.

## 10. Executor trong ứng dụng tích hợp Spring

Khi dùng MyBatis với Spring, Mapper thường hoạt động thông qua `SqlSessionTemplate` và tài nguyên giao dịch được Spring quản lý.

Các nguyên tắc quan trọng:

1. Đặt ranh giới giao dịch ở tầng nghiệp vụ phù hợp qua cơ chế giao dịch của Spring.
2. Để Spring quản lý commit, rollback và giải phóng tài nguyên trong ngữ cảnh đó.
3. Không tự mở session ở giữa một luồng rồi mặc nhiên coi session mới thuộc cùng giao dịch với Mapper do Spring quản lý.
4. Không tùy tiện đổi loại Executor trong cùng giao dịch đã có session gắn với loại khác; cấu hình và phạm vi sử dụng phải nhất quán.

Ví dụ ý tưởng cho service có Mapper được inject:

```java
@Transactional
public void reserve(long productId, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
    }
    int affected = stockMapper.decreaseStock(productId, quantity);
    if (affected != 1) {
        throw new IllegalStateException("Không đủ hàng hoặc không có sản phẩm");
    }
}
```

`@Transactional` ở đây thuộc cơ chế giao dịch của Spring. Ví dụ giả định lời gọi thực sự đi qua cơ chế giao dịch đã cấu hình và Mapper dùng chiến lược cho phép nhận số dòng ngay. Nếu dùng `BATCH`, vẫn phải xử lý kết quả sau flush.

Tự gọi phương thức trong cùng đối tượng hoặc cấu hình transaction manager không đúng có thể khiến giao dịch khác dự định. Chỉ đánh giá đúng hành vi Executor khi biết tài nguyên thực sự tham gia giao dịch nào.

## 11. Quan sát và kiểm thử hành vi Executor

### 11.1. Phân biệt các tầng số liệu

| Số liệu | Câu hỏi được trả lời |
| --- | --- |
| Số lần gọi Mapper | Nghiệp vụ yêu cầu thao tác bao nhiêu lần? |
| Số lần tạo statement | Có tái sử dụng tài nguyên JDBC không? |
| Số lần thực thi JDBC | Bao nhiêu truy vấn, cập nhật hoặc batch thực sự được gửi? |
| Thời gian DB xử lý | DB tốn bao lâu để thực thi SQL? |
| Thời gian toàn giao dịch | Bao gồm chờ connection, khóa, mạng, ánh xạ và commit là bao lâu? |

Tổng thời gian một lần chạy không đủ để kết luận `REUSE` hoặc `BATCH` tốt hơn. Cache nóng, dữ liệu, contention và cách driver xử lý batch đều có thể làm kết quả lệch.

### 11.2. Các tình huống kiểm thử có ý nghĩa

**Truy vấn lặp:** gọi `findById` hai lần cùng ID trong một session; quan sát SQL khi cache cục bộ còn hiệu lực. Sau đó clear cache hoặc dùng session khác để so sánh.

**Cập nhật giữa hai lần đọc:** truy vấn tồn kho, cập nhật, rồi truy vấn lại trong cùng session. Kiểm tra việc xóa cache cục bộ và dữ liệu sau thay đổi.

**Batch lỗi:** chuẩn bị nhiều lệnh ghi, tạo lỗi ràng buộc, flush rồi rollback. Kiểm tra dữ liệu qua giao dịch độc lập sau rollback, thay vì chỉ nhìn đối tượng đang giữ trong bộ nhớ.

**Batch xen select:** xếp cập nhật rồi thực hiện select cần tới DB. Quan sát lúc batch được flush và phân biệt với thời điểm commit.

**So sánh SIMPLE và REUSE:** dùng nhiều giá trị tham số với cùng hình dạng SQL, đồng thời kiểm soát cache kết quả để cache hit không che mất khác biệt về statement.

Kiểm thử SQL, số dòng, rollback và batch nên chạy trên DB/driver phù hợp môi trường đích. Mock Mapper không kiểm tra được `executeBatch()` thực sự diễn ra thế nào.

### 11.3. Cẩn thận khi đếm lời gọi bằng plugin

MyBatis cho phép plugin chặn các điểm mở rộng, trong đó có một số phương thức Executor. Nhưng lời gọi nội bộ giữa phương thức trên cùng đối tượng có thể không đi qua proxy plugin theo cách bạn dự đoán.

Log plugin ở một phương thức không tự chứng minh mọi nhánh nội bộ hoặc mọi lượt JDBC đều được quan sát. Muốn đếm thực thi SQL, cần chọn đúng tầng, có thể kết hợp log JDBC hoặc số liệu DB.

## 12. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| Mỗi lời gọi Mapper đều thực thi SQL ngay | Cache có thể trả kết quả; BATCH có thể trì hoãn cập nhật |
| REUSE dùng lại kết quả truy vấn | REUSE tập trung tái sử dụng statement |
| BATCH gom select thành một truy vấn | BATCH chủ yếu tổ chức cập nhật qua batch JDBC |
| Giá trị int từ update luôn là số dòng | Với BATCH, cần kết quả sau flush |
| Flush nghĩa dữ liệu đã commit | Flush thực thi việc chờ; commit hoàn tất giao dịch |
| Batch lỗi thì chưa ghi dòng nào | Một phần có thể đã thực thi; cần rollback đúng giao dịch |
| useCache=false tắt mọi cấp cache | Không thay thế chính sách cache cục bộ |
| Update tự làm mọi namespace nhất quán | Phạm vi cache và các nguồn ghi khác vẫn cần được thiết kế |
| Đổi Executor sửa được SQL chậm hoặc N+1 | Cần xử lý SQL, kế hoạch thực thi và cách tải liên kết |
| Session dùng chung tùy ý giữa thread | SqlSession thông thường không được chia sẻ theo cách đó |

## 13. Bài tập tự kiểm tra

### Bài 1 — Theo dõi truy vấn

Với `SIMPLE`, cache cục bộ theo session và không có cache cấp hai:

```text
findById(101)
findById(101)
decreaseStock(101, 1)
findById(101)
commit
```

Giải thích lần nào có thể dùng cache, vì sao update ảnh hưởng lần đọc sau và vì sao commit vẫn riêng với thực thi SQL.

**Hướng trả lời:** lần đọc thứ hai có thể dùng cache cục bộ. Update xóa cache cục bộ, nên lần đọc tiếp theo cần lấy dữ liệu phù hợp sau cập nhật. Các thay đổi vẫn cần commit; đọc được thay đổi của chính giao dịch chưa chứng minh giao dịch khác đã thấy chúng.

### Bài 2 — Chọn chiến lược theo hợp đồng

Một chức năng cần trừ tồn kho rồi quyết định ngay có ghi đơn hàng hay không. Chức năng khác nhập nhiều dòng và chỉ cần xác nhận cả lô trước commit. Chọn chiến lược xuất phát và nêu thông tin cần đo trước khi tối ưu.

**Hướng trả lời:** chức năng đầu có thể bắt đầu với `SIMPLE` để kiểm tra số dòng ngay. Chức năng nhập có thể đánh giá `BATCH`, kiểm tra driver, kích thước lô, thời điểm flush, lỗi từng phần và ranh giới giao dịch. Không chọn chỉ theo số lượng dòng.

### Bài 3 — Phát hiện nhầm lẫn giao dịch

Chương trình flush sau mỗi 500 lệnh, lỗi ở lệnh 1.200 và muốn giữ 1.000 lệnh đầu. Có thể kết luận đã lưu bền 1.000 lệnh đầu chỉ từ hai lần flush không?

**Hướng trả lời:** không. Nếu tất cả thuộc một giao dịch chưa commit, flush không tạo các mốc lưu bền độc lập. Muốn giữ nhóm trước sau lỗi nhóm sau phải thiết kế commit theo nhóm và chấp nhận tính nguyên tử tương ứng.

## 14. Điểm cần ghi nhớ

Executor điều phối cache, statement, batch và phối hợp giao dịch trong MyBatis. Nó giao công việc chi tiết cho các handler; SQL và quy tắc nghiệp vụ vẫn do ứng dụng quyết định.

Khi phân tích một thao tác, hãy xác định **loại Executor, SQL cụ thể, trạng thái cache và ranh giới giao dịch thực tế**. Với `BATCH`, thêm câu hỏi: **việc chờ đã được flush chưa, và số dòng thực tế được xác nhận ở đâu?** Những câu hỏi này nối hành vi trong Java với điều xảy ra tại JDBC và DB.
