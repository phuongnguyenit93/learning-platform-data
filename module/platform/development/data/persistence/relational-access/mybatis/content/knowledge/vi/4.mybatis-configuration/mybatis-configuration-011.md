# Cấu hình timeout, fetchSize và loại executor

## 1. Ba cấu hình giải quyết ba vấn đề khác nhau

Trong module **MYBATIS**, ứng dụng Java chủ động viết SQL và dùng MyBatis để bind tham số, ánh xạ kết quả cùng quản lý đường thực thi qua Mapper và SqlSession. Khi truy vấn đúng về mặt chức năng nhưng chậm, dùng nhiều bộ nhớ hoặc ghi dữ liệu kém hiệu quả, ba nhóm cấu hình thường được xem xét là timeout, fetch size và executor.

Bài học thuộc chương **Cấu hình**, tập trung vào việc chọn đúng cấu hình cho đúng vấn đề:

| Cấu hình | Câu hỏi chính | Không tự giải quyết |
| --- | --- | --- |
| Timeout câu lệnh | Driver được yêu cầu giới hạn thời gian thực thi statement thế nào? | Toàn bộ thời gian xử lý request |
| Fetch size | Driver nên lấy dữ liệu kết quả theo nhịp/kích thước như thế nào? | Giới hạn tổng số dòng truy vấn |
| Executor | MyBatis chuẩn bị, tái sử dụng hoặc gom statement theo chiến lược nào? | Thiết kế SQL, chỉ mục và ranh giới nghiệp vụ |

Sau bài học, bạn cần cấu hình được giá trị mặc định, ghi đè ở statement khi phù hợp, chọn executor theo đơn vị công việc và kiểm chứng bằng kết quả dữ liệu cùng số đo. Các ví dụ số trong bài là giá trị cho bài thực hành, không phải cấu hình production áp dụng chung.

## 2. Vị trí của các cấu hình trong luồng thực thi

```mermaid
flowchart TD
    A[Mapper được gọi] --> B[SqlSession với loại Executor]
    B --> C[SQL và cấu hình của mapped statement]
    C --> D[Chuẩn bị hoặc tái sử dụng JDBC statement]
    D --> E[Áp dụng timeout và fetch size theo cơ chế thực thi]
    E --> F[Bind tham số]
    F --> G[Thực thi hoặc thêm batch]
    G --> H[Đọc dữ liệu và ánh xạ kết quả]
```

Các thiết lập toàn cục được dùng làm mặc định. Một mapped statement có thể khai báo timeout và fetch size riêng. Loại executor thường được chọn cho phiên, thay vì gắn riêng cho từng `<select>`.

Ở môi trường tích hợp Spring, phiên còn được phối hợp với ngữ cảnh giao dịch. Không sửa cấu hình factory dùng chung trong từng request để thay đổi executor hoặc timeout cho một lần gọi.

## 3. Timeout câu lệnh: phạm vi và đơn vị

### 3.1. Cấu hình mặc định

Trong MyBatis XML:

```xml
<settings>
    <setting name="defaultStatementTimeout" value="10"/>
</settings>
```

`defaultStatementTimeout` được tính bằng **giây** và được dùng khi mapped statement không khai báo timeout riêng. MyBatis đưa yêu cầu xuống JDBC statement; khả năng áp dụng, thời điểm hủy và cách báo lỗi còn phụ thuộc driver cùng cơ sở dữ liệu.

Nếu không cấu hình mặc định và statement cũng không có giá trị riêng, không nên suy ra MyBatis đã đặt một giới hạn thời gian hữu ích cho mọi truy vấn. Khi đó cần xem mặc định và các giới hạn ở tầng JDBC/cơ sở dữ liệu.

Không hiểu `10` là 10 mili giây. Cũng không dùng timeout bằng `0` như một cách “dừng ngay”: trong ngữ nghĩa JDBC query timeout, `0` biểu diễn không giới hạn thời gian theo thuộc tính đó.

### 3.2. Ghi đè ở mapped statement

```xml
<select id="findPageIdsAfter"
        resultType="long"
        timeout="3">
    SELECT id
    FROM event_log
    WHERE id &gt; #{afterId}
    ORDER BY id
    LIMIT #{limit}
</select>
```

Statement này có timeout được khai báo là 3 giây thay cho mặc định 10 giây. SQL dùng cú pháp PostgreSQL cho phần `LIMIT`; với hệ quản trị khác cần chọn cú pháp tương ứng.

Không cộng 3 với 10 thành 13 giây. Đây là giá trị riêng thay mặc định ở cấu hình statement. Nếu ngữ cảnh giao dịch có thời gian còn lại và cơ chế tích hợp truyền giới hạn đó xuống, timeout hiệu dụng còn có thể bị ràng buộc bởi thời gian giao dịch.

### 3.3. Timeout câu SQL không phải deadline request

Một request có thể trải qua:

```text
chờ luồng xử lý
  → chờ lấy kết nối
  → thực thi SQL thứ nhất
  → xử lý Java
  → thực thi SQL thứ hai
  → gọi dịch vụ bên ngoài
  → trả kết quả
```

Đặt timeout cho từng statement không tự giới hạn tổng chuỗi trên. Một request thực hiện nhiều statement vẫn có thể chạy lâu hơn timeout của một statement.

| Giới hạn | Phần việc cần phân biệt |
| --- | --- |
| Chờ kết nối | Thời gian chờ nguồn kết nối cấp một connection |
| Connect timeout | Thời gian thiết lập kết nối vật lý |
| Statement timeout | Giới hạn thực thi statement theo JDBC/driver |
| Lock timeout | Thời gian chờ khóa theo cơ chế cơ sở dữ liệu |
| Transaction timeout | Giới hạn của giao dịch theo cơ chế quản lý |
| Request deadline | Thời gian toàn bộ yêu cầu được phép sử dụng |

Các giới hạn này cần phối hợp. Không đổi timeout câu lệnh để xử lý một lỗi thực chất là chờ connection pool.

### 3.4. Hành vi sau khi timeout

Khi driver báo timeout, không mặc định mọi thay đổi trước đó trong giao dịch đã được rollback. Ứng dụng hoặc framework vẫn phải kết thúc giao dịch đúng cơ chế.

Với tác vụ ghi, cần phân biệt lỗi trước khi gửi lệnh, lỗi khi đang thực thi và lỗi khi chờ xác nhận. Không tự động retry mọi lỗi timeout nếu thao tác có thể tạo dữ liệu trùng hoặc nếu kết quả commit chưa rõ.

## 4. Fetch size: cách nhận dữ liệu, không phải số dòng tối đa

### 4.1. Cấu hình mặc định và riêng statement

Mặc định toàn cục:

```xml
<settings>
    <setting name="defaultFetchSize" value="100"/>
</settings>
```

Một statement có thể ghi đè:

```xml
<select id="scanIdsAfter"
        resultType="long"
        fetchSize="200"
        resultSetType="FORWARD_ONLY">
    SELECT id
    FROM event_log
    WHERE id &gt; #{afterId}
    ORDER BY id
</select>
```

Fetch size là yêu cầu/gợi ý cho JDBC driver về cách lấy các dòng kết quả. Giá trị có tác dụng cụ thể ra sao phụ thuộc driver và điều kiện chạy. Không coi nó là một cơ chế độc lập bảo đảm streaming hoặc bộ nhớ cố định.

### 4.2. Ví dụ phân biệt fetch size với LIMIT

Giả sử điều kiện WHERE khớp 20.000 dòng:

| SQL/cấu hình | Tổng số dòng có thể trả về |
| --- | --- |
| Không LIMIT, `fetchSize=100` | Vẫn có thể là 20.000 dòng |
| `LIMIT 100`, không đặt fetch size | Tối đa 100 dòng theo SQL |
| `LIMIT 100`, `fetchSize=20` | Vẫn tối đa 100 dòng; fetch size ảnh hưởng cách driver nhận dữ liệu |

Nếu mục tiêu là chỉ lấy một trang, viết phân trang trong SQL. `RowBounds` không nên được giả định tự viết lại mọi SQL thành phân trang vật lý; cần hiểu cơ chế thực thi thực tế hoặc plugin mà dự án đang dùng.

### 4.3. Fetch size và bộ nhớ ứng dụng

Ngay cả khi driver nhận dữ liệu từng phần, phương thức Mapper trả `List<T>` thường cần tạo danh sách kết quả trước khi trả về. Nếu kết quả có hàng triệu đối tượng, bộ nhớ cho danh sách và đồ thị đối tượng vẫn có thể lớn.

Để xử lý dần, cần xét toàn bộ đường dữ liệu:

```text
cơ sở dữ liệu
  → driver nhận dữ liệu thế nào
  → MyBatis ánh xạ thế nào
  → caller có giữ toàn bộ kết quả hay không
```

Cursor hoặc cơ chế callback phù hợp có thể giúp tránh gom toàn bộ kết quả ở caller. Nếu caller lại đưa mọi đối tượng vào một collection lớn, lợi ích xử lý dần bị giảm hoặc mất.

### 4.4. Điều kiện driver cần được kiểm tra

Với PostgreSQL JDBC, đọc theo cơ chế cursor của driver thường cần fetch size dương, kết nối không ở auto-commit và ResultSet theo hướng phù hợp như forward-only. Chỉ khai báo `fetchSize` mà bỏ qua trạng thái kết nối chưa đủ để suy ra dữ liệu được nhận dần.

Không sao chép một giá trị đặc biệt của driver khác sang PostgreSQL. Khi thay driver hoặc phiên bản, kiểm chứng lại bằng tập dữ liệu và quan sát bộ nhớ, mạng, thời gian xử lý.

## 5. Ví dụ Mapper để kiểm tra timeout và fetch size

Ví dụ giả định bảng PostgreSQL:

```sql
CREATE TABLE event_log (
    id BIGINT PRIMARY KEY,
    payload VARCHAR(500)
);
```

Chuẩn bị dữ liệu thử đã commit. Bảng này chỉ minh họa cấu hình, không phải thiết kế nhật ký sự kiện hoàn chỉnh.

### 5.1. Mapper interface

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface EventLogMapper {
    List<Long> findPageIdsAfter(
            @Param("afterId") long afterId,
            @Param("limit") int limit);

    Cursor<Long> scanIdsAfter(@Param("afterId") long afterId);

    int updatePayload(@Param("id") long id,
                      @Param("payload") String payload);
}
```

### 5.2. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.EventLogMapper">
    <select id="findPageIdsAfter"
            resultType="long"
            timeout="3"
            fetchSize="50">
        SELECT id
        FROM event_log
        WHERE id &gt; #{afterId}
        ORDER BY id
        LIMIT #{limit}
    </select>

    <select id="scanIdsAfter"
            resultType="long"
            timeout="5"
            fetchSize="100"
            resultSetType="FORWARD_ONLY"
            useCache="false">
        SELECT id
        FROM event_log
        WHERE id &gt; #{afterId}
        ORDER BY id
    </select>

    <update id="updatePayload" timeout="5">
        UPDATE event_log
        SET payload = #{payload,jdbcType=VARCHAR}
        WHERE id = #{id}
    </update>
</mapper>
```

Giới hạn trang phải được kiểm tra ở tầng nhận yêu cầu hoặc service: số dương, có mức tối đa phù hợp và không nhận một kích thước tùy ý làm cạn tài nguyên. `ORDER BY id` giúp thứ tự xác định; phân trang theo khóa còn cần quy định cách xử lý dữ liệu được thêm hoặc sửa trong lúc duyệt.

`useCache="false"` liên quan đến cache cấp hai của statement; nó không có nghĩa mọi cơ chế cache ở mọi tầng đều bị tắt. Khi đo SQL thực thi, kiểm soát cả local cache và phạm vi phiên.

## 6. Đặt các giá trị mặc định trong cấu hình hoàn chỉnh

Một cấu hình Java thuần cho bài thực hành:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="defaultStatementTimeout" value="10"/>
        <setting name="defaultFetchSize" value="100"/>
        <setting name="defaultExecutorType" value="SIMPLE"/>
    </settings>

    <environments default="learning">
        <environment id="learning">
            <transactionManager type="JDBC"/>
            <dataSource type="UNPOOLED">
                <property name="driver" value="org.postgresql.Driver"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="mapper/EventLogMapper.xml"/>
    </mappers>
</configuration>
```

Đưa cấu hình và Mapper XML lên classpath, cấp `db.url`, `db.username`, `db.password` từ môi trường khởi tạo và có driver PostgreSQL ở runtime. `UNPOOLED` chỉ giúp bài lab không cần vòng đời pool riêng; nó không phải khuyến nghị chung cho dịch vụ tải lớn.

Các giá trị mặc định của cấu hình này không làm mất tác dụng những giá trị riêng đã khai báo trên từng statement. Không cần khai báo lại toàn bộ cấu hình để mở một phiên batch; loại executor còn có thể được chọn trực tiếp khi mở phiên.

## 7. Đọc Cursor trong đúng phạm vi tài nguyên

Ví dụ phương thức sử dụng Cursor:

```java
public static long countIds(SqlSessionFactory factory, long afterId)
        throws java.io.IOException {
    try (SqlSession session = factory.openSession(false);
         org.apache.ibatis.cursor.Cursor<Long> cursor =
                 session.getMapper(EventLogMapper.class)
                        .scanIdsAfter(afterId)) {
        long count = 0;
        for (Long id : cursor) {
            // Thực hiện xử lý có giới hạn cho từng giá trị.
            count++;
        }
        return count;
    }
}
```

Các kiểu `SqlSessionFactory` và `SqlSession` thuộc `org.apache.ibatis.session`. Ví dụ chỉ đếm giá trị, không giữ toàn bộ kết quả trong bộ nhớ. Cursor được đóng trước phiên theo thứ tự ngược của khai báo tài nguyên.

Không trả Cursor ra ngoài một hàm đã đóng SqlSession rồi mới bắt đầu duyệt. Việc tạo Cursor chưa đồng nghĩa toàn bộ dữ liệu đã được đọc và ánh xạ.

Đọc chậm từng dòng trong một giao dịch dài có thể giữ kết nối, snapshot hoặc tài nguyên cơ sở dữ liệu trong thời gian đáng kể. Đối với dữ liệu lớn, cần cân nhắc đọc theo từng trang khóa, thời gian xử lý mỗi phần và mức nhất quán cần có.

Timeout JDBC cũng không tự tạo một deadline bao trùm mọi phần xử lý Java giữa các lần đọc. Muốn giới hạn toàn bộ tác vụ quét, cần quản lý thời hạn tác vụ và đóng tài nguyên đúng cách.

## 8. Ba loại executor: SIMPLE, REUSE và BATCH

### 8.1. SIMPLE

`SIMPLE` là loại executor mặc định của MyBatis khi không cấu hình khác. Nó thực thi thao tác theo đường thông thường, không áp dụng cơ chế giữ lại statement để tái sử dụng như `REUSE` và không gom các lệnh ghi như `BATCH`.

Đây là lựa chọn dễ quan sát cho CRUD và nghiệp vụ tương tác. Một lần gọi cập nhật đi theo đường thực thi đồng bộ thông thường và có thể trả số dòng tác động theo hành vi JDBC tương ứng.

SIMPLE không có nghĩa tắt local cache hoặc cache cấp hai. Executor type và cấu hình cache là hai khía cạnh khác nhau.

### 8.2. REUSE

`REUSE` tái sử dụng statement phù hợp trong phạm vi executor/phiên. Nó có thể hữu ích khi cùng dạng SQL được gọi lặp nhiều lần trong một đơn vị công việc.

Những điều cần phân biệt:

- Tái sử dụng statement không phải tái sử dụng kết quả truy vấn.
- Giá trị tham số vẫn cần được bind cho lần gọi hiện tại.
- Cơ chế này không tạo một kho PreparedStatement dùng chung tùy ý cho mọi phiên và kết nối.
- Nó không thay thế statement cache hoặc plan cache của driver/cơ sở dữ liệu.

Nếu SQL động tạo ra nhiều chuỗi SQL khác nhau, khả năng dùng lại có thể giảm. Cần đo số lần chuẩn bị statement và tổng thời gian, không kết luận chỉ từ tên executor.

### 8.3. BATCH

`BATCH` tích lũy các thao tác ghi phù hợp để thực thi theo batch. Nó thường được xem xét cho nhập hoặc cập nhật nhiều bản ghi.

Các lần gọi liên tiếp có cùng mapped statement và cùng dạng SQL có thể được nhóm phù hợp. Nếu thay đổi statement hoặc SQL động làm thay đổi hình dạng SQL, các nhóm batch có thể bị tách ra.

BATCH không đồng nghĩa tự sinh một câu INSERT nhiều dòng và không có nghĩa mỗi lần gọi Mapper đã hoàn thành thực thi tại cơ sở dữ liệu.

### So sánh nhanh

| Loại | Trọng tâm | Điều cần quan sát |
| --- | --- | --- |
| SIMPLE | Thực thi thông thường | Độ trễ từng thao tác và SQL thực tế |
| REUSE | Giảm việc chuẩn bị lại statement phù hợp trong phiên | Số lần prepare và mức lặp SQL |
| BATCH | Gom thao tác ghi và thực thi khi flush | Kích thước lô, thời điểm lỗi, kết quả batch và giao dịch |

Không chọn BATCH toàn cục chỉ vì ứng dụng có một tác vụ nhập dữ liệu. Chức năng tương tác có thể cần hành vi thực thi và báo lỗi khác với tác vụ nhập hàng nghìn bản ghi.

## 9. Chọn executor khi mở phiên

Java thuần có thể chọn trực tiếp:

```java
try (SqlSession session =
         factory.openSession(ExecutorType.REUSE, false)) {
    EventLogMapper mapper = session.getMapper(EventLogMapper.class);
    // Gọi các thao tác của cùng đơn vị công việc.
}
```

`ExecutorType` thuộc `org.apache.ibatis.session`. Tham số `false` liên quan đến auto-commit, không phải bật/tắt executor.

Loại executor được chọn cho phiên. Không lấy một Mapper từ phiên SIMPLE rồi kỳ vọng một annotation ở phương thức sẽ tự biến riêng lần gọi đó thành BATCH.

Phiên thông thường không an toàn để chia sẻ giữa các luồng. Tạo nhiều tác vụ đồng thời cần phạm vi phiên riêng và giới hạn tài nguyên phù hợp.

## 10. Batch: phân biệt gọi Mapper, flush và commit

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant M as Mapper / BatchExecutor
    participant D as JDBC / Cơ sở dữ liệu
    A->>M: updatePayload cho các bản ghi
    M->>M: Bind và thêm vào batch
    A->>M: flushStatements()
    M->>D: Thực thi các nhóm batch
    D-->>A: Kết quả thực thi batch
    A->>M: commit()
    M->>D: Hoàn tất giao dịch
```

Ba mốc có ý nghĩa khác nhau:

1. **Gọi Mapper:** có thể chỉ tích lũy thao tác trong batch.
2. **Flush:** đưa các thao tác đã tích lũy xuống JDBC để thực thi và nhận kết quả.
3. **Commit:** hoàn tất giao dịch, làm các thay đổi được xác nhận theo cơ chế cơ sở dữ liệu.

Flush không tự đồng nghĩa commit. Nếu mọi thao tác vẫn nằm trong cùng một giao dịch chưa commit, rollback vẫn cần xử lý các thay đổi đã được thực thi theo hợp đồng giao dịch.

Khi một truy vấn cần đi xuống cơ sở dữ liệu qua BatchExecutor, các thao tác ghi đang chờ có thể được flush trước truy vấn. Vì vậy, một SELECT xen giữa luồng nhập có thể làm thay đổi ranh giới thực thi mà bạn đang quan sát. Không áp dụng kết luận này máy móc cho một lời gọi được đáp ứng từ cache mà không tới đường thực thi đó.

### Không kiểm tra kết quả Mapper như cập nhật đơn lẻ

Trong chế độ BATCH, giá trị `int` trả ngay từ phương thức update của Mapper không phải số dòng cập nhật cuối cùng như đường thực thi thông thường. Không dùng nó làm bằng chứng từng bản ghi đã được ghi thành công.

Kết quả cần được xét sau flush thông qua `BatchResult` và hành vi driver. JDBC có thể báo số dòng cụ thể hoặc các giá trị đặc biệt như `Statement.SUCCESS_NO_INFO`; lỗi cũng có thể được báo bằng ngoại lệ cùng thông tin thực thi từng phần.

Nếu nghiệp vụ yêu cầu chính xác mỗi lệnh phải cập nhật một dòng, cần thiết kế cách kiểm chứng phù hợp. Không coi “không có ngoại lệ” hoặc “SUCCESS_NO_INFO” là bằng chứng đã đối chiếu chính xác số dòng cho mọi lệnh.

## 11. Ví dụ cập nhật nhiều bản ghi bằng batch

Phương thức sau nhận các cặp id/payload, flush theo số lượng có giới hạn và commit một lần cho toàn bộ công việc:

```java
public static void updatePayloads(
        SqlSessionFactory factory,
        java.util.Map<Long, String> updates,
        int batchSize) {
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize phải dương");
    }
    if (updates == null) {
        throw new IllegalArgumentException("updates không được null");
    }
    if (updates.isEmpty()) {
        return;
    }
    for (Long id : updates.keySet()) {
        if (id == null || id <= 0) {
            throw new IllegalArgumentException("Mã bản ghi không hợp lệ");
        }
    }

    try (SqlSession session =
             factory.openSession(ExecutorType.BATCH, false)) {
        try {
            EventLogMapper mapper =
                    session.getMapper(EventLogMapper.class);
            int pending = 0;
            for (java.util.Map.Entry<Long, String> entry
                    : updates.entrySet()) {
                mapper.updatePayload(entry.getKey(), entry.getValue());
                pending++;
                if (pending == batchSize) {
                    session.flushStatements();
                    pending = 0;
                }
            }
            if (pending > 0) {
                session.flushStatements();
            }
            session.commit();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

Ví dụ minh họa vòng đời batch và giao dịch; nó không kiểm chứng mỗi id tồn tại hoặc mỗi lệnh cập nhật đúng một dòng. Một ứng dụng có hợp đồng đó cần bổ sung xử lý `BatchResult`, kiểm tra dữ liệu hoặc một chiến lược phù hợp khác.

Input đang nằm sẵn trong `Map`; flush theo lô không làm bộ nhớ của chính tập input biến mất. Với dữ liệu nhập rất lớn, cần thiết kế cả cách đọc input theo phần thay vì nạp tất cả trước khi gọi.

Nếu lỗi xuất hiện ở flush sau, catch sẽ yêu cầu rollback giao dịch. Những lô đã flush trước đó chưa đồng nghĩa đã commit. Kiểm thử nên dùng phiên mới để xác minh dữ liệu sau khi giao dịch kết thúc.

### Flush từng lô và commit từng lô khác nhau

| Cách tổ chức | Tính chất |
| --- | --- |
| Nhiều lần flush, một commit cuối | Một ranh giới giao dịch, có thể giữ khóa và giao dịch lâu |
| Mỗi lô một giao dịch và commit riêng | Giảm phạm vi từng giao dịch, nhưng các lô trước có thể đã được lưu khi lô sau lỗi |

Không thay cách commit mà bỏ qua hợp đồng nghiệp vụ. Khi commit theo lô, cần quy định dữ liệu thành công một phần, checkpoint và cơ chế chạy lại không tạo trùng.

Timeout của statement hoặc batch không tự bảo đảm toàn bộ job nhập kết thúc trong cùng khoảng thời gian đó. Đo và quản lý riêng thời gian toàn job, flush và commit.

## 12. Khi tích hợp Spring Boot

Trong MyBatis-Spring, `SqlSessionTemplate` và ngữ cảnh giao dịch quản lý việc lấy phiên. Service thường dùng Mapper được inject và ranh giới giao dịch Spring thay vì tự mở/đóng phiên như Java thuần.

Các nguyên tắc áp dụng:

- Cấu hình timeout và fetch size trên MyBatis Configuration hoặc statement theo cơ chế dự án.
- Chọn executor của template/tích hợp phù hợp với nhóm công việc.
- Không đổi executor giữa chừng trong một giao dịch đã gắn phiên với loại executor khác.
- Nếu tách tác vụ batch sang template hoặc phạm vi giao dịch riêng, phải xem lại tính nguyên tử của nghiệp vụ.
- Không tự commit/rollback một phiên do Spring quản lý để mô phỏng ví dụ Java thuần.

Một giao dịch Spring có timeout có thể cung cấp giới hạn còn lại cho đường thực thi JDBC phù hợp. Cần kiểm thử bằng chính cấu hình transaction manager, DataSource và driver của dự án; chỉ nhìn annotation chưa chứng minh mọi tầng đều dùng cùng timeout.

Khi có cấu hình tích hợp tự động, xác minh giá trị cuối cùng trên factory/template đang được Mapper sử dụng. Tránh khai báo nhiều nguồn cấu hình rồi không rõ nguồn nào có hiệu lực.

## 13. Ma trận kiểm chứng cấu hình

| Cần kiểm tra | Cách thử trong môi trường học | Điều cần ghi nhận |
| --- | --- | --- |
| Timeout riêng statement | Tạo câu truy vấn chậm có kiểm soát | Thời điểm lỗi, loại lỗi, trạng thái giao dịch |
| Timeout toàn cục | Dùng statement không ghi đè timeout | Giá trị hiệu dụng và hành vi driver |
| Fetch size | Đọc tập dữ liệu lớn với nhiều giá trị thử | Thời gian, bộ nhớ, số dòng và điều kiện driver |
| List so với Cursor | Cùng dữ liệu, hai cách tiêu thụ | Bộ nhớ và thời gian giữ kết nối |
| REUSE | Gọi lặp cùng SQL trong một phiên | Số lần prepare và tổng thời gian |
| BATCH | Cùng dữ liệu, nhiều kích thước lô | Thời gian thêm batch, flush, commit và kết quả dữ liệu |
| Rollback batch | Cố ý làm một lệnh trong lô sau thất bại | Trạng thái cuối cùng bằng một phiên mới |

Thử lỗi timeout hoặc câu SQL chậm trên môi trường thử riêng. Không cố tình giữ khóa hoặc làm chậm truy vấn đang phục vụ người dùng thật.

Khi so sánh, giữ ổn định dữ liệu, chỉ mục, số luồng và driver. Kiểm soát cache, chạy đủ số lần đại diện và tránh thay đồng thời timeout, fetch size, executor lẫn SQL rồi không biết yếu tố nào tạo khác biệt.

## 14. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Cho rằng timeout tính bằng mili giây | Giới hạn thực tế khác kỳ vọng | Xác minh đơn vị từng thuộc tính |
| Dùng timeout câu lệnh thay timeout chờ pool | Request vẫn chờ lâu trước SQL | Đo và cấu hình đúng tầng |
| Tăng timeout để che SQL kém | Tăng thời gian giữ tài nguyên | Xem kế hoạch thực thi, chỉ mục và dữ liệu |
| Coi fetch size là page size | Đọc nhiều dòng hơn dự kiến | Giới hạn dòng trong SQL khi cần phân trang |
| Trả List rất lớn nhưng chỉ chỉnh fetch size | Bộ nhớ đối tượng vẫn tăng | Đổi cách tiêu thụ và giới hạn khối lượng |
| Bật BATCH cho mọi chức năng | Thời điểm lỗi và kết quả update đổi | Chọn executor theo công việc |
| Đọc int trả từ update BATCH như số dòng thật | Kết luận thành công sai | Xét kết quả flush và hợp đồng driver |
| Coi flush là commit | Hiểu sai rollback và dữ liệu đã lưu | Tách rõ thực thi batch với kết thúc giao dịch |
| Đổi executor trên cấu hình chung theo request | Hành vi đồng thời khó kiểm soát | Chọn đúng phiên/template và phạm vi |

## 15. Bài thực hành và câu hỏi tự kiểm tra

Chuẩn bị một tập `event_log` đủ lớn trong môi trường thử và thực hiện lần lượt:

1. Dùng SIMPLE đọc một trang, kiểm tra đúng giới hạn và thứ tự.
2. Dùng Cursor quét cùng điều kiện, đếm kết quả mà không gom thành List.
3. Thử các fetch size khác nhau trong điều kiện driver đã xác định; ghi cả bộ nhớ lẫn thời gian.
4. So sánh SIMPLE với REUSE cho SQL lặp lại trong cùng phạm vi phiên.
5. Dùng BATCH cập nhật dữ liệu thử, flush theo lô và commit một lần.
6. Cố ý gây lỗi ở lô sau; xác minh rollback bằng phiên mới.
7. Thử timeout riêng của statement và nêu rõ điều gì đã xảy ra với giao dịch.

Trước khi hoàn tất, cần trả lời được:

- Timeout nào đang đo thời gian chờ kết nối, timeout nào áp dụng cho statement?
- Vì sao `fetchSize=100` không có nghĩa truy vấn chỉ trả 100 dòng?
- Vì sao Cursor vẫn có thể giữ tài nguyên trong thời gian dài?
- REUSE tái sử dụng statement ở phạm vi nào và khác cache kết quả ra sao?
- Vì sao lời gọi Mapper batch chưa chứng minh dữ liệu đã được thực thi hoặc commit?
- Nếu commit mỗi lô, chạy lại phần thất bại có tạo trùng hoặc ghi lặp không?
- Số đo nào chứng minh thay đổi executor hoặc fetch size thực sự cải thiện công việc?

Timeout giới hạn một phần thời gian, fetch size tác động cách nhận dữ liệu và executor thay đổi cách tổ chức thực thi. Kết hợp đúng cả ba với SQL, ánh xạ, giao dịch và khả năng quan sát mới giúp ứng dụng MyBatis hoạt động ổn định khi khối lượng công việc tăng.