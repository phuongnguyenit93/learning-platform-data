# Tối ưu batch theo tải thực tế và giới hạn driver

Batch giúp giảm overhead khi ứng dụng ghi nhiều bản ghi, nhưng một giá trị như “1.000 dòng mỗi batch” không phải cấu hình tối ưu chung cho mọi hệ thống. Một nghìn dòng chỉ gồm vài số nguyên khác rất xa một nghìn dòng có JSON lớn, dữ liệu nhị phân và khóa sinh tự động.

Trong MyBatis, hiệu quả batch phụ thuộc đồng thời vào hình dạng SQL, cách `BatchExecutor` nhóm lệnh, JDBC driver, kích thước dữ liệu, thời điểm flush và ranh giới transaction. Chỉ tăng kích thước batch có thể làm bộ nhớ hoặc thời gian giữ khóa tăng trong khi throughput gần như không cải thiện.

Bài học thuộc chương **Hiệu năng** của **MYBATIS**, hướng dẫn xây dựng một đường ghi batch có thể đo được, phân biệt các giới hạn kỹ thuật và chọn kích thước theo workload thực tế.

## 1. Trước hết, xác định đang gọi cái gì là batch

Có ít nhất bốn kích thước khác nhau:

| Khái niệm | Ý nghĩa |
|---|---|
| Số dòng đầu vào của một công việc | Tổng lượng dữ liệu cần nhập hoặc cập nhật |
| Số lời gọi mapper giữa hai lần flush | Lượng công việc ứng dụng xếp vào executor trước khi yêu cầu thực thi |
| Số command trong một JDBC batch | Nhóm lệnh mà một `Statement` hoặc `PreparedStatement` chuyển cho driver |
| Số dòng trong một transaction | Phạm vi dữ liệu cùng commit hoặc rollback |

Các con số này không nhất thiết bằng nhau. Ví dụ:

```text
Một công việc:                 100.000 dòng
Flush sau:                        500 lời gọi mapper
Commit sau:                     5.000 dòng
Số JDBC batch mỗi lần flush:      phụ thuộc các nhóm SQL thực tế
```

Đây là ví dụ phân biệt khái niệm, không phải một bộ giá trị khuyến nghị.

### Batch JDBC và INSERT nhiều VALUES không giống nhau

Hai hình thức thường bị gọi chung là batch:

```sql
INSERT INTO customer_import (external_id, display_name)
VALUES (?, ?);
```

Câu trên có thể được tái sử dụng qua JDBC `addBatch()` nhiều lần.

```sql
INSERT INTO customer_import (external_id, display_name)
VALUES (?, ?), (?, ?), (?, ?);
```

Câu thứ hai là một SQL nhiều dòng, có nhiều placeholder ngay trong một statement. Một JDBC driver còn có thể tối ưu hoặc viết lại batch theo cơ chế riêng.

Vì vậy, cần biết ứng dụng và driver thực sự đang thực hiện hình thức nào trước khi áp dụng một giới hạn tham số hoặc so sánh hiệu năng.

## 2. BatchExecutor nhóm các lệnh như thế nào?

Với `ExecutorType.BATCH`, MyBatis giữ các JDBC statement và gọi `addBatch` cho các lần ghi phù hợp. Khi flush, nó thực hiện các nhóm batch đã tích lũy.

Một đặc điểm quan trọng: khả năng tái sử dụng nhóm hiện tại phụ thuộc vào **cùng mapped statement và cùng chuỗi SQL**, với các lời gọi liên tiếp phù hợp. Không nên coi mọi lệnh xuất hiện ở bất kỳ vị trí nào trong session đều tự được gom về một nhóm toàn cục.

Ví dụ khái niệm:

```text
insertCustomer, SQL A
insertCustomer, SQL A
insertCustomer, SQL A
```

Các lời gọi trên thuận lợi cho cùng một nhóm.

```text
insertCustomer, SQL A
updateCustomer, SQL B
insertCustomer, SQL A
```

Lời gọi A cuối không có nghĩa sẽ tự quay lại dùng nhóm A đầu. Việc xen kẽ có thể tạo thêm statement và nhóm batch.

### SQL động có thể làm phân mảnh batch

Ví dụ một insert chọn cột theo giá trị:

```xml
<insert id="insertCustomer">
    INSERT INTO customer_import
    <trim prefix="(" suffix=")" suffixOverrides=",">
        external_id,
        <if test="displayName != null">display_name,</if>
    </trim>
    <trim prefix="VALUES (" suffix=")" suffixOverrides=",">
        #{externalId,jdbcType=VARCHAR},
        <if test="displayName != null">
            #{displayName,jdbcType=VARCHAR},
        </if>
    </trim>
</insert>
```

Dòng có `displayName` và dòng không có `displayName` tạo hai chuỗi SQL khác nhau. Nếu chúng xen kẽ, số nhóm có thể tăng nhiều so với kỳ vọng từ số lời gọi mapper.

Giữ một hình dạng SQL ổn định có thể cải thiện việc gom batch, nhưng chỉ làm khi đúng ngữ nghĩa dữ liệu. Bỏ cột để database dùng default và truyền SQL `NULL` vào cột không phải luôn tương đương.

Cũng không tự sắp xếp lại mọi lệnh chỉ để gom nhóm nếu thứ tự liên quan khóa ngoại, logic cập nhật, trigger hoặc yêu cầu nghiệp vụ.

## 3. Flush không phải commit

```mermaid
flowchart LR
    A[Gọi mapper nhiều lần] --> B[Tích lũy command trong batch]
    B --> C[flushStatements]
    C --> D[Driver thực thi executeBatch]
    D --> E[Transaction vẫn đang mở]
    E --> F[Commit hoặc rollback]
```

Với transaction không auto-commit:

- `flushStatements()` yêu cầu thực thi các batch đang chờ.
- Những thay đổi đã thực thi vẫn thuộc transaction hiện tại.
- `commit()` xác nhận transaction và cũng làm các lệnh còn chờ được xử lý theo cơ chế executor.
- `rollback()` có thể hoàn tác các thay đổi đã flush nhưng chưa commit, theo khả năng transaction của database.

Không dùng việc “flush thành công” như bằng chứng rằng dữ liệu đã được commit bền vững.

### Flush còn có thể xảy ra ngoài điểm ứng dụng gọi tường minh

Khi một truy vấn thực sự đi vào nhánh đọc của `BatchExecutor`, executor cần xử lý batch đang chờ trước khi thực hiện việc đọc tương ứng. Do đó, xen kẽ truy vấn với ghi có thể làm batch bị flush sớm.

Không suy ra rằng mọi lời gọi select chắc chắn tạo một lần flush, vì cache và đường gọi thực tế còn có thể ảnh hưởng. Điều cần ghi nhớ là truy vấn trong vòng lặp ghi có khả năng phá vỡ kế hoạch tích lũy mà ứng dụng tưởng đang có.

Ví dụ cần đo và xem lại:

```text
insert dòng 1
select kiểm tra dòng 1
insert dòng 2
select kiểm tra dòng 2
...
```

Nếu có thể chuẩn bị dữ liệu kiểm tra theo một lượt hoặc một truy vấn theo tập hợp mà vẫn giữ đúng quy tắc, đường batch có thể ổn định hơn.

## 4. Một đường ghi batch cơ bản bằng SqlSession

Ví dụ dành cho mã tự quản lý session và transaction, không nằm bên trong cơ chế transaction do Spring quản lý.

Mapper nhận một POJO có các getter `getExternalId()` và `getDisplayName()`:

```java
package example.persistence;

public interface CustomerWriteMapper {
    void insert(CustomerRow row);
}
```

XML giữ hình dạng SQL cố định:

```xml
<mapper namespace="example.persistence.CustomerWriteMapper">
    <insert id="insert">
        INSERT INTO customer_import (external_id, display_name)
        VALUES (
            #{externalId,jdbcType=VARCHAR},
            #{displayName,jdbcType=VARCHAR}
        )
    </insert>
</mapper>
```

Một hàm nhập dữ liệu với flush định kỳ và một transaction cho toàn bộ lời gọi:

```java
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class CustomerImporter {

    private final SqlSessionFactory sessionFactory;

    public CustomerImporter(SqlSessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public long importRows(
            Iterable<CustomerRow> rows,
            int flushEvery) {
        if (flushEvery <= 0) {
            throw new IllegalArgumentException("flushEvery must be positive");
        }

        try (SqlSession session = sessionFactory.openSession(
                ExecutorType.BATCH, false)) {
            CustomerWriteMapper mapper =
                    session.getMapper(CustomerWriteMapper.class);

            long submitted = 0L;
            int pending = 0;

            try {
                for (CustomerRow row : rows) {
                    mapper.insert(row);
                    submitted++;
                    pending++;

                    if (pending == flushEvery) {
                        session.flushStatements();
                        pending = 0;
                    }
                }

                if (pending > 0) {
                    session.flushStatements();
                }

                session.commit();
                return submitted;
            } catch (RuntimeException failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

`submitted` là số dòng đầu vào đã được đưa qua mapper trong lời gọi thành công, không phải phép cộng update count do JDBC xác nhận. Phương thức trả về sau khi `commit()` hoàn tất bình thường; nếu flush hoặc commit thất bại, nó ném lỗi.

`Iterable` cho phép bên gọi cung cấp một nguồn dữ liệu tuần tự. Nếu bên gọi đã giữ toàn bộ file trong một `List`, flush định kỳ không làm danh sách đầu vào đó tự được giải phóng.

### Ví dụ này giới hạn gì và chưa giới hạn gì?

Flush định kỳ giới hạn lượng command và các đối tượng liên quan mà executor hoặc driver cần tích lũy giữa hai lần thực thi. Tuy nhiên, toàn bộ lời gọi vẫn dùng một transaction, nên phạm vi transaction chưa được chia nhỏ.

Một công việc hàng triệu dòng có thể cần transaction theo từng phần. Khi đó phải thiết kế rõ phần nào được phép hoàn tất trước, cách ghi checkpoint và cách tiếp tục sau lỗi. Không thay `flush` bằng `commit` trong vòng lặp rồi vẫn tuyên bố toàn bộ công việc có tính nguyên tử.

## 5. Trong Spring Boot, gắn BATCH vào đúng đường gọi

Khi dùng MyBatis Spring, transaction và session thường do Spring quản lý. Không tự gọi commit hoặc đóng một `SqlSessionTemplate` để mô phỏng ví dụ tự quản lý session ở trên.

Có thể tạo một template dành cho mapper ghi batch:

```java
package example.config;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan(
    basePackages = "example.persistence.batch",
    sqlSessionTemplateRef = "batchSqlSessionTemplate"
)
public class BatchMyBatisConfiguration {

    @Bean
    public SqlSessionTemplate batchSqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(
                sqlSessionFactory,
                ExecutorType.BATCH);
    }
}
```

Ví dụ giả định các mapper batch nằm trong package đã nêu và không bị một cấu hình quét khác đăng ký chồng chéo. Với nhiều datasource, phải chọn đúng factory và transaction manager cho datasource cần ghi.

Ở service, dùng một ranh giới `@Transactional` thực sự có hiệu lực và gọi `flushStatements()` trên template batch khi cần. Spring sẽ quản lý commit hoặc rollback của transaction.

Những điểm cần kiểm tra:

- Phương thức transactional có được gọi qua cơ chế proxy của Spring không?
- Mapper có thực sự gắn với template `ExecutorType.BATCH` không?
- Có đang dùng một session với executor type khác trong cùng transaction không?
- Transaction manager có quản lý đúng datasource không?

MyBatis Spring không cho tùy ý đổi executor type của session đã gắn với transaction hiện tại. Nếu một luồng công việc cần cả đường ghi batch và đường executor khác, phải thiết kế phạm vi transaction phù hợp, không mở thêm session thủ công chỉ để bỏ qua lỗi.

Nếu mapper batch được gọi ngoài transaction Spring phù hợp, các lời gọi có thể bị quản lý và hoàn tất riêng theo vòng đời session của template, làm mất khả năng gom batch như dự định. Cần kiểm chứng đường gọi thực tế thay vì chỉ thấy có bean BATCH trong cấu hình.

## 6. Các giới hạn cần tính theo driver và database

### 6.1 Số placeholder của một statement

Với một SQL nhiều dòng, có thể ước lượng:

```text
Tổng placeholder = số dòng × số tham số mỗi dòng + số tham số cố định
```

Nếu giới hạn giả định của một hệ là 1.000 tham số, mỗi dòng dùng 6 và có 2 tham số cố định:

```text
Số dòng tối đa theo giới hạn này = floor((1.000 - 2) / 6) = 166
```

Con số 1.000 ở đây chỉ để minh họa phép tính, không phải giới hạn chung của JDBC.

Với JDBC batch sử dụng cùng một SQL chỉ có 6 placeholder cho mỗi command, không tự áp dụng công thức “tổng dòng × 6” như thể tất cả nằm trong một statement duy nhất. Driver có thể xử lý từng command hoặc viết lại theo cách riêng; cần hiểu cách thực thi của driver và phiên bản đang sử dụng.

### 6.2 Kích thước gói và dung lượng dữ liệu

Giới hạn không chỉ nằm ở số dòng hoặc số tham số. Một ước lượng ban đầu:

```text
Dung lượng batch ≈ tổng kích thước các giá trị đã mã hóa
                + metadata tham số
                + overhead giao thức
```

Kích thước Java `String.length()` không đồng nghĩa số byte driver gửi đi. Unicode, kiểu cột và encoding có thể làm số byte khác số ký tự. Dữ liệu nhị phân, JSON hoặc văn bản dài làm batch chạm giới hạn trước khi số dòng lớn.

Đo cả kích thước trung bình lẫn các dòng lớn ở phần đuôi phân bố. Batch được chọn theo dữ liệu nhỏ trung bình có thể thất bại khi gặp một nhóm bản ghi rất rộng.

### 6.3 Bộ nhớ phía ứng dụng và driver

Giữa hai lần flush, executor giữ thông tin statement và các đối tượng tham số liên quan. Driver có thể giữ dữ liệu bind hoặc bộ đệm riêng.

Nếu ứng dụng giữ lại mọi `BatchResult`, mọi đối tượng đầu vào hoặc toàn bộ log chi tiết, flush không giải quyết được các tham chiếu đó. Cần quan sát allocation và heap thực tế dưới tải.

### 6.4 Thời gian và tài nguyên transaction

Batch lớn hoặc transaction lớn có thể làm tăng:

- Thời gian giữ khóa.
- Lượng log giao dịch và chi phí rollback.
- Thời gian chiếm connection từ pool.
- Độ trễ của một lần flush hoặc commit.
- Mức ảnh hưởng của một lỗi nằm cuối nhóm.

Các loại timeout có phạm vi khác nhau: chờ connection, socket, statement và transaction không phải một tham số duy nhất. Cách driver áp dụng timeout cho `executeBatch` cần được kiểm tra trong môi trường thực tế.

## 7. Generated keys có thể thay đổi hiệu năng và vòng đời dữ liệu

Với `useGeneratedKeys`, MyBatis có thể phân phối các khóa JDBC trả về cho những đối tượng tham số trong batch sau khi batch được thực thi.

Ví dụ mapping cho một bảng có ID sinh tự động theo schema phù hợp:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id">
    INSERT INTO customer_import (external_id, display_name)
    VALUES (
        #{externalId,jdbcType=VARCHAR},
        #{displayName,jdbcType=VARCHAR}
    )
</insert>
```

Ví dụ này giả định mapper nhận trực tiếp một POJO có thuộc tính `id`; nếu POJO được bọc bằng `@Param`, đường dẫn `keyProperty` cần phù hợp với cấu trúc tham số thực tế.

Không dùng `row.getId()` ngay sau mỗi lời gọi mapper với giả định khóa đã được database tạo và gán xong. Trong đường batch dùng JDBC generated keys, việc thực thi và gán khóa thường diễn ra khi flush. Các chiến lược cấp khóa trước insert, như một số cách dùng `selectKey`, là trường hợp khác.

Cần kiểm thử trên driver đích:

- Có trả đủ khóa cho các command trong batch không?
- Các khóa có được gán đúng cho đối tượng đầu vào không?
- Cơ chế tối ưu batch của driver có còn được áp dụng khi yêu cầu generated keys không?
- Có cần khóa ngay để ghi bảng con, khiến đường gọi phải flush sớm không?

Nếu nghiệp vụ cho phép ID được cấp trước, đó có thể là một phương án kiến trúc cần đo riêng. Không thay chiến lược khóa chỉ vì một benchmark insert nhỏ nhanh hơn mà bỏ qua các yêu cầu dữ liệu khác.

## 8. Đọc đúng kết quả batch

Một phương thức mapper trả `int` trong chế độ batch không nhất thiết trả số dòng đã cập nhật ngay lúc gọi. `BatchExecutor` có thể trả một giá trị đánh dấu trong khi command còn đang chờ thực thi.

Vì vậy, không làm:

```java
int affected = 0;
for (CustomerRow row : rows) {
    affected += mapper.insertAndReturnCount(row);
}
```

rồi coi `affected` là tổng số dòng đã ghi.

Sau flush, `List<BatchResult>` cung cấp kết quả theo các nhóm đã thực thi. Mỗi `BatchResult` có các update count do JDBC trả về.

| Giá trị update count | Ý nghĩa JDBC |
|---|---|
| Số không âm | Số dòng tác động mà driver báo cho command đó |
| `Statement.SUCCESS_NO_INFO` | Command thành công nhưng không có số dòng chính xác |
| `Statement.EXECUTE_FAILED` | Command được báo thất bại trong trường hợp driver cung cấp kết quả tương ứng |

Không cộng các giá trị âm như số dòng. Cũng không coi `SUCCESS_NO_INFO` là thất bại chỉ vì không nhận được số 1.

Với update, upsert hoặc trigger, khái niệm “số dòng tác động” còn phụ thuộc câu lệnh và cách database/driver báo kết quả. Chọn tiêu chí kiểm chứng theo nghiệp vụ, không mặc định mọi command thành công đều tương ứng đúng một dòng mới.

Nếu flush ném exception, các chi tiết cập nhật có thể nằm trong `BatchUpdateException`, chuỗi exception JDBC và exception batch mà MyBatis bọc lại. Driver có thể dừng ở lệnh lỗi hoặc tiếp tục một phần; không giả định một hình dạng update count duy nhất cho mọi driver.

## 9. Chọn kích thước batch bằng phép đo có kiểm soát

### Bước 1: Xác định workload đại diện

Mẫu dữ liệu cần phản ánh:

- Loại lệnh: insert, update, upsert hoặc hỗn hợp.
- Độ rộng cột và phân bố kích thước giá trị.
- Tỷ lệ null và số hình dạng SQL động.
- Index, khóa ngoại, trigger và generated keys thực tế.
- Mức đồng thời và độ trễ mạng có liên quan.

Một bảng trống không có index trong database chạy cùng máy không đại diện đầy đủ cho bảng sản phẩm có nhiều ràng buộc và nhiều luồng ghi.

### Bước 2: Giữ cố định các yếu tố khác

Khi khảo sát số lời gọi giữa hai lần flush, giữ ranh giới commit, số writer và tập dữ liệu tương đương. Nếu cùng lúc thay flush size, commit size và driver option, không biết yếu tố nào tạo ra chênh lệch.

### Bước 3: Thử một dải nhỏ rồi thu hẹp

Một dải thử ban đầu có thể gồm 50, 100, 250, 500 và 1.000 command, nếu các kích thước đó nằm trong giới hạn đã biết của workload. Đây là các điểm khảo sát, không phải khuyến nghị chọn mặc định 1.000.

Với dữ liệu rất rộng, bắt đầu ở mức nhỏ hơn hoặc bổ sung giới hạn theo byte ước lượng. Với nhiều hình dạng SQL, ghi lại số nhóm JDBC thực sự tạo ra cho mỗi lần flush.

### Bước 4: Đo cả thông lượng và độ trễ

| Chỉ số | Ý nghĩa |
|---|---|
| Dòng hoàn tất và commit thành công mỗi giây | Thông lượng công việc có ý nghĩa với ứng dụng |
| Thời gian flush, gồm phân bố và các lần chậm | Khả năng tạo các đợt thực thi dài |
| Thời gian commit | Chi phí hoàn tất transaction |
| Tổng thời gian công việc | Bao gồm cả parse đầu vào và chuẩn bị dữ liệu |
| Heap, allocation và GC | Chi phí tích lũy tham số và bộ đệm |
| Connection và thời gian chờ pool | Ảnh hưởng lên các request khác |
| Lock wait, log và tài nguyên database | Tác động ở phía server |
| Lỗi, timeout và số lần retry | Độ ổn định của cấu hình dưới tải |

Nếu đo “dòng được đưa vào mapper mỗi giây” nhưng không tính flush và commit, kết quả có thể chỉ phản ánh tốc độ xếp hàng trong bộ nhớ.

### Bước 5: Chọn vùng hiệu quả ổn định

Khi tăng batch từ một mức lên mức kế tiếp chỉ cải thiện throughput rất ít nhưng làm tăng mạnh heap hoặc độ trễ flush, kích thước lớn hơn chưa chắc phù hợp.

Ưu tiên một vùng cấu hình đạt throughput cần thiết với dư địa tài nguyên và độ trễ chấp nhận được. Sau đó chạy lại với dữ liệu lớn, mức đồng thời và các dòng rộng để kiểm tra kết luận có giữ được không.

## 10. Thiết kế transaction và khả năng tiếp tục sau lỗi

Có hai cách tổ chức phổ biến:

| Cách tổ chức | Hệ quả |
|---|---|
| Nhiều lần flush, một commit cuối | Có thể rollback toàn bộ công việc trong một transaction; transaction có thể lớn |
| Flush và commit theo từng phần | Giảm phạm vi transaction; các phần trước có thể đã hoàn tất khi phần sau lỗi |

Chọn theo hợp đồng nghiệp vụ. Không tối ưu bằng cách chia commit nếu người dùng cần toàn bộ công việc cùng thành công hoặc cùng thất bại, trừ khi đã có thiết kế nghiệp vụ thay thế phù hợp.

Với commit theo phần, cần xác định:

- Khóa nhận diện công việc và từng dòng dữ liệu.
- Checkpoint nào phản ánh phần đã commit.
- Cách chạy lại mà không tạo bản ghi trùng hoặc áp dụng update lặp ngoài ý muốn.
- Cách kiểm tra trạng thái khi kết nối đứt gần thời điểm commit.

Nếu server đã commit nhưng client không nhận được phản hồi, exception kết nối không tự chứng minh dữ liệu chưa được ghi. Một lệnh rollback sau đó cũng không phải bằng chứng chắc chắn rằng commit trước chưa xảy ra. Khả năng đối chiếu trạng thái và tính idempotent giúp xử lý tình huống này.

Không retry toàn bộ batch mù quáng dựa trên giả định “có exception nghĩa là chưa dòng nào thành công”. Trạng thái bền vững phụ thuộc transaction và thời điểm lỗi, không chỉ phụ thuộc API batch.

## 11. Kiểm thử những giới hạn có thể làm sai dữ liệu

Một bộ kiểm thử phù hợp nên xác nhận các hành vi sau trên driver và database đích:

1. Số dòng nhỏ hơn, bằng và lớn hơn ngưỡng flush đều được xử lý đủ, kể cả phần dư cuối.
2. Có nhiều hình dạng SQL vẫn tạo kết quả đúng và số nhóm được hiểu rõ.
3. Lỗi ràng buộc ở đầu, giữa hoặc cuối nhóm được phát hiện tại thời điểm phù hợp.
4. Sau một lần flush thành công rồi một lần ghi lỗi, transaction chưa commit được rollback theo thiết kế.
5. Nếu commit theo phần, phần đã commit giữ nguyên và cơ chế tiếp tục không ghi trùng.
6. Null, Unicode và dữ liệu rộng không gây lỗi kiểu hoặc vượt giới hạn bất ngờ.
7. Generated keys được gán đúng và không bị sử dụng trước thời điểm sẵn sàng.
8. Update count không bị cộng nhầm với các hằng số âm của JDBC.

Đọc lại dữ liệu từ một ngữ cảnh phù hợp sau commit để kiểm chứng kết quả bền vững. Chỉ kiểm tra không có exception trong vòng lặp mapper là chưa đủ, vì công việc có thể còn chờ flush.

Database nhúng giúp kiểm thử logic cơ bản, nhưng không thay thế kiểm thử giới hạn packet, cách trả generated keys, cách tiếp tục sau lỗi hoặc cơ chế tối ưu riêng của driver sản phẩm.

## 12. Những điều chỉnh thường không đem lại kết quả mong muốn

| Điều chỉnh | Vì sao có thể không hiệu quả | Việc cần kiểm tra |
|---|---|---|
| Tăng batch size liên tục | Chạm vùng bão hòa, tăng heap và độ trễ | Đường cong throughput và thời gian flush |
| Đổi sang BATCH nhưng vẫn select mỗi dòng | Có thể flush sớm và thêm round trip | Đường gọi thực tế trong vòng lặp |
| Dùng SQL động rất nhiều biến thể | Các lệnh khó vào cùng nhóm | Chuỗi SQL và mapped statement liên tiếp |
| Cộng giá trị trả về của mapper | Chưa có update count thật | Kết quả sau flush và hợp đồng JDBC |
| Giữ toàn bộ BatchResult để ghi log cuối | Kéo dài vòng đời tham số và kết quả | Các tham chiếu mà ứng dụng giữ lại |
| Chỉ benchmark trên dữ liệu nhỏ | Không bộc lộ giới hạn byte và chuyển đổi | Dữ liệu rộng, null và phân bố thực tế |
| Bật tùy chọn tối ưu driver rồi bỏ kiểm thử | Cách thực thi hoặc trả khóa có thể thay đổi | Cùng workload, cùng yêu cầu dữ liệu và driver version |
| Chia commit chỉ để tăng điểm benchmark | Thay đổi tính nguyên tử của công việc | Hợp đồng nghiệp vụ và cơ chế tiếp tục |

Một cấu hình batch tốt phải trả lời được ba câu hỏi: **mỗi lần flush đang chứa những nhóm SQL nào, transaction bao phủ bao nhiêu dữ liệu và giới hạn nào xuất hiện trước dưới workload thật?** Khi ba phần này được đo rõ, việc chọn kích thước trở thành một quyết định dựa trên thông lượng, độ trễ và tính đúng đắn thay vì một con số truyền miệng.