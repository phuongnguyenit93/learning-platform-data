# Thực hiện batch có khóa sinh, lỗi giữa lô và rollback

Bài thực hành này tạo một tác vụ insert bằng `ExecutorType.BATCH`, lấy id do database sinh, chủ động gây lỗi ở giữa một nhóm thực thi và kiểm tra rollback bằng một session độc lập. Mục tiêu không chỉ là bắt được exception mà còn chứng minh dữ liệu nào đã commit, id nào chỉ còn trong bộ nhớ và thời điểm lỗi thực sự xuất hiện.

Bài thuộc chương **Thực hành tổng hợp** của module **MYBATIS**. Ví dụ dùng MyBatis thuần, Java và PostgreSQL với JDBC driver hỗ trợ generated key cho cấu hình batch đang thử. Nếu dùng Spring Boot, phải chuyển việc quản lý giao dịch sang MyBatis-Spring một cách nhất quán; không trộn session tự mở trong bài với giao dịch Spring đang quản lý sẵn.

## 1. Hợp đồng cần chứng minh

Thực hiện ba kịch bản:

1. Sáu hàng hợp lệ, flush theo nhóm ba, commit thành công.
2. Nhóm đầu hợp lệ; nhóm sau có một business key trùng ở giữa; rollback toàn bộ giao dịch.
3. Các nhóm đã flush thành công nhưng ứng dụng ném lỗi trước commit; rollback vẫn hủy dữ liệu.

Các kết luận cần được kiểm tra:

- Giá trị trả về của mapper insert trong batch không phải update count cuối cùng để cộng lại.
- Generated key được kiểm tra sau flush theo khả năng driver, không mặc định có ngay sau enqueue.
- Flush không phải commit.
- Rollback dữ liệu không tự đặt các field id Java trở lại null.
- Sequence/identity không cần trả lại một dãy số liên tục sau rollback.
- Việc quan sát dữ liệu cuối phải dùng một phạm vi đọc độc lập phù hợp.

Bài sử dụng một giao dịch cho cả sáu hàng. Thay thành commit từng nhóm là một kịch bản khác, có thể thành công một phần và cần đánh giá riêng.

## 2. Schema cho môi trường thử

```sql
CREATE TABLE import_record (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    business_key varchar(100) NOT NULL,
    amount       numeric(12, 2) NOT NULL,
    CONSTRAINT uq_import_record_business_key UNIQUE (business_key),
    CONSTRAINT ck_import_record_amount CHECK (amount > 0)
);
```

Dùng database/schema thử và dữ liệu tổng hợp. Mỗi lượt tạo một tiền tố business key riêng, chẳng hạn `runA-A`, `runA-B`, để các lượt không vô tình xung đột với nhau.

Không dựa vào id bắt đầu từ 1 hoặc liên tiếp. Test phải tìm dữ liệu theo business key/run prefix đã biết và đối chiếu id thực sự nhận được.

## 3. Đối tượng tham số

```java
package com.example.batch;

import java.math.BigDecimal;

public class ImportRow {
    private Long id;
    private String businessKey;
    private BigDecimal amount;

    public ImportRow() {
    }

    public ImportRow(String businessKey, BigDecimal amount) {
        this.businessKey = businessKey;
        this.amount = amount;
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getBusinessKey() { return businessKey; }
    public void setBusinessKey(String businessKey) {
        this.businessKey = businessKey;
    }

    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }
}
```

Id ban đầu null. Các object vẫn được caller giữ sau khi tác vụ thất bại để quan sát sự khác nhau giữa trạng thái Java và trạng thái database. Đây là mục đích kiểm thử, không phải khuyến nghị giữ lâu payload của mọi job.

## 4. Mapper và XML

Interface:

```java
package com.example.batch;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ImportMapper {
    int insert(@Param("item") ImportRow item);

    List<ImportRow> findByBusinessKeys(@Param("keys") List<String> keys);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.batch.ImportMapper">

  <resultMap id="importRowResult"
             type="com.example.batch.ImportRow"
             autoMapping="false">
    <id property="id" column="id"/>
    <result property="businessKey" column="business_key"/>
    <result property="amount" column="amount"/>
  </resultMap>

  <insert id="insert"
          useGeneratedKeys="true"
          keyProperty="item.id"
          keyColumn="id">
    INSERT INTO import_record (business_key, amount)
    VALUES (
      #{item.businessKey,jdbcType=VARCHAR},
      #{item.amount,jdbcType=NUMERIC}
    )
  </insert>

  <select id="findByBusinessKeys"
          resultMap="importRowResult"
          useCache="false">
    SELECT id, business_key, amount
    FROM import_record
    WHERE business_key IN
    <foreach collection="keys" item="key"
             open="(" separator="," close=")">
      #{key,jdbcType=VARCHAR}
    </foreach>
    ORDER BY business_key
  </select>

</mapper>
```

`keyProperty="item.id"` khớp `@Param("item")`. `keyColumn="id"` chỉ rõ cột generated key cần lấy theo khả năng driver.

Method đọc chỉ được gọi với danh sách key không rỗng. Test cần loại trùng danh sách key khi so số hàng; dữ liệu lỗi có hai item cùng business key nhưng database không thể có hai hàng cùng khóa unique đó.

Không dùng method đọc trong vòng enqueue để kiểm tra tiến độ, vì một query cần thực thi qua database trong executor batch có thể khiến phần ghi đang chờ được flush và làm thay đổi thí nghiệm.

## 5. Hàm chạy một giao dịch batch

```java
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

public List<Integer> insertInOneTransaction(
        List<ImportRow> rows,
        int flushSize,
        boolean failBeforeCommit) {
    if (flushSize <= 0) {
        throw new IllegalArgumentException("flushSize must be positive");
    }

    List<Integer> groupSizes = new ArrayList<>();
    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.BATCH, false)) {
        try {
            ImportMapper mapper = session.getMapper(ImportMapper.class);
            int pending = 0;

            for (ImportRow row : rows) {
                // Không cộng giá trị trả về để suy ra số hàng đã ghi.
                mapper.insert(row);
                pending++;
                if (pending == flushSize) {
                    inspectFlush(session.flushStatements(), groupSizes);
                    pending = 0;
                }
            }

            if (pending > 0) {
                inspectFlush(session.flushStatements(), groupSizes);
            }

            if (failBeforeCommit) {
                throw new IllegalStateException("Synthetic pre-commit failure");
            }

            session.commit();
            return List.copyOf(groupSizes);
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

private static void inspectFlush(
        List<BatchResult> results,
        List<Integer> groupSizes) {
    for (BatchResult result : results) {
        groupSizes.add(result.getParameterObjects().size());
        for (int count : result.getUpdateCounts()) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new IllegalStateException(
                    "Failed batch element in "
                        + result.getMappedStatement().getId()
                );
            }
        }
    }
}
```

`sqlSessionFactory` là dependency đã được cung cấp. Ví dụ dùng `List.copyOf`, cần phiên bản Java tương ứng.

Hàm hỗ trợ quan sát kích thước nhóm khi flush trả về bình thường. Nếu driver ném lỗi trong flush, không giả định có đầy đủ `BatchResult` cho nhóm lỗi hoặc mọi phần tử.

`SUCCESS_NO_INFO` là một kết quả hợp lệ về thành công không có số hàng cụ thể. Hàm không cộng các count đó thành một tổng chính xác. Trong bài, số hàng và mapping id được kiểm tra bằng dữ liệu sau commit.

Đoạn catch giữ lỗi rollback dưới dạng suppressed để không làm mất lỗi gốc. Nó không biến mọi sự cố commit/mất mạng thành rollback đã được xác nhận. Các kịch bản chính của bài dùng lỗi dữ liệu hoặc lỗi ứng dụng với kết nối còn hoạt động; tình huống mất phản hồi commit được thảo luận riêng.

Đóng session sau commit cũng là một giai đoạn riêng: nếu tài nguyên báo lỗi khi đóng sau khi commit đã được xác nhận, lỗi đóng không tự làm giao dịch quay lại trạng thái chưa commit.

## 6. Kịch bản A: thành công và đối chiếu generated key

Dữ liệu:

```java
List<ImportRow> rows = List.of(
    new ImportRow("runA-A", new BigDecimal("10.00")),
    new ImportRow("runA-B", new BigDecimal("20.00")),
    new ImportRow("runA-C", new BigDecimal("30.00")),
    new ImportRow("runA-D", new BigDecimal("40.00")),
    new ImportRow("runA-E", new BigDecimal("50.00")),
    new ImportRow("runA-F", new BigDecimal("60.00"))
);

List<Integer> groups = insertInOneTransaction(rows, 3, false);
```

Sau khi hàm trả về bình thường:

1. Sáu row có id khác null theo generated key của driver đang thử.
2. Id được đối chiếu với đúng business key trong database, không chỉ kiểm tra tổng số id.
3. Session đọc mới thấy đúng sáu hàng và amount mong muốn.
4. Không yêu cầu id liên tiếp.

Đọc xác minh bằng session độc lập:

```java
List<String> keys = rows.stream()
    .map(ImportRow::getBusinessKey)
    .distinct()
    .toList();

List<ImportRow> stored;
try (SqlSession verification = sqlSessionFactory.openSession()) {
    stored = verification.getMapper(ImportMapper.class)
        .findByBusinessKeys(keys);
}
```

Dùng map theo business key để đối chiếu `row.id` với `stored.id`, vì query đọc có thứ tự business key chứ không phải một cam kết theo thứ tự list đầu vào.

Nếu key không được gán đúng hoặc thiếu, kiểm tra khả năng driver, cấu hình generated key và tổ hợp batch thực tế. Không tiếp tục đánh giá lỗi/rollback dựa trên giả định generated key đã hoạt động.

## 7. Kịch bản B: lỗi ở giữa nhóm thứ hai

Chuẩn bị sáu item:

```text
Nhóm 1: runB-A, runB-B, runB-C
Nhóm 2: runB-D, runB-B, runB-E
```

Item thứ hai của nhóm 2 trùng business key với nhóm 1 đã flush trong cùng giao dịch.

```java
List<ImportRow> rows = List.of(
    new ImportRow("runB-A", new BigDecimal("10.00")),
    new ImportRow("runB-B", new BigDecimal("20.00")),
    new ImportRow("runB-C", new BigDecimal("30.00")),
    new ImportRow("runB-D", new BigDecimal("40.00")),
    new ImportRow("runB-B", new BigDecimal("50.00")),
    new ImportRow("runB-E", new BigDecimal("60.00"))
);

// Trong test: kỳ vọng lời gọi ném ngoại lệ.
insertInOneTransaction(rows, 3, false);
```

Kiểm tra sau khi bắt lỗi ở test:

- Có lỗi trong đường flush/JDBC liên quan unique constraint.
- Ba item đầu có thể đã được gán generated key từ lần flush đầu thành công; trong cấu hình đã xác nhận ở kịch bản A, hãy kiểm tra điều này.
- Không đặt yêu cầu cứng về key của các item nhóm 2, vì driver và đường lỗi có thể không trả/ánh xạ key như lần thành công.
- Session độc lập đọc theo các key `runB-*` không thấy hàng nào của giao dịch sau rollback thành công.
- Các id còn trong ba object đầu không chứng minh dữ liệu vẫn tồn tại.

Driver có thể báo dừng hoặc thông tin thất bại khác nhau trong batch. Không mặc định `runB-D` đã có tác dụng commit chỉ vì nó đứng trước item trùng trong nhóm.

Với PostgreSQL, sau lỗi statement trong giao dịch, nhiều thao tác tiếp theo có thể bị từ chối cho đến khi rollback. Không dùng một SELECT trong chính giao dịch lỗi để suy ra trạng thái dữ liệu cuối.

## 8. Kịch bản C: flush thành công rồi lỗi trước commit

Dùng sáu key hợp lệ mới, chẳng hạn `runC-A` đến `runC-F`:

```java
insertInOneTransaction(rowsForRunC, 3, true);
```

Kỳ vọng:

1. Các lần flush hoàn tất, generated key đã có theo cấu hình thành công.
2. `Synthetic pre-commit failure` được ném.
3. Catch gọi rollback.
4. Session xác minh mới không thấy các hàng `runC-*`.
5. Các object Java vẫn có thể giữ id đã được gán.

Kịch bản này tách rõ hai sự kiện: database đã thực thi INSERT trong giao dịch và database đã commit giao dịch. Nó giúp phát hiện code gọi `commit()` bên trong mỗi nhóm hoặc cấu hình autocommit ngoài ý muốn.

Nếu một nhóm vẫn tồn tại sau bài thử rollback, kiểm tra ranh giới giao dịch, session/factory đang dùng và dữ liệu có phải được tạo từ lượt khác không. Không chỉ xóa hàng rồi bỏ qua nguyên nhân.

## 9. Quan sát chuỗi lỗi và update counts

Khi lỗi batch, thu thông tin:

```text
run/chunk/attempt định danh
phase: enqueue, flush, commit hay close
mapped statement
số item đã đưa vào nhóm và các lần flush trước
loại ngoại lệ
SQLState, vendor code và constraint khi có
trạng thái rollback được biết đến
```

Đọc `BatchExecutorException`, cause `BatchUpdateException` và `SQLException.getNextException()` nếu có. Một thông báo ngoài cùng như “Error flushing statements” chưa đủ để biết lỗi unique, kiểu dữ liệu hay kết nối.

Nhớ rằng update counts thuộc một nhóm statement theo thứ tự tham số của nhóm. Khi có nhiều SQL động hoặc mapper xen kẽ, chỉ số trong mảng không tự là chỉ số của toàn list nghiệp vụ.

Không suy tổng số hàng commit từ:

- Giá trị trả ngay của `mapper.insert()`.
- Số phần tử đã enqueue.
- Số nhóm flush thành công trước lỗi.
- Số id đã được gán trong Java.

Bằng chứng commit cần đến từ kết quả giao dịch và kiểm chứng phù hợp, không chỉ các trạng thái trung gian.

## 10. Vì sao id không nên được tái sử dụng mù quáng sau lỗi?

Generated key được gán vào object là thay đổi bộ nhớ Java. Rollback JDBC không quản lý heap để phục hồi các field đó.

Sau một lần thất bại, ứng dụng nên loại bỏ hoặc tái tạo command/object theo hợp đồng retry, đồng thời xác định kết quả database. Trong bài, object được giữ để quan sát; không coi id còn lại là một bản ghi hợp lệ để tạo dữ liệu con.

Sequence/identity có thể tiêu thụ giá trị dù giao dịch rollback. Khoảng trống trong dãy id không phải bằng chứng mất dữ liệu và không cần được “lấp lại” để bài kiểm thử PASS.

Đừng chuyển sang tự cấp lại id cũ chỉ để có dãy số đẹp. Định danh nghiệp vụ và yêu cầu thứ tự liên tục, nếu có, cần thiết kế riêng với cơ chế phù hợp.

## 11. Biến thể Spring Boot: giữ một chủ sở hữu giao dịch

Nếu triển khai bài qua MyBatis-Spring:

- Gắn mapper vào factory/template dùng BATCH phù hợp.
- Đặt toàn bộ tác vụ trong phạm vi giao dịch Spring cần thiết.
- Dùng cơ chế flush qua API được quản lý phù hợp project.
- Không gọi `commit()`/`rollback()` thủ công trên `SqlSessionTemplate`.
- Không đổi executor type giữa chừng trong session giao dịch đang được quản lý.

Nếu exception bị bắt rồi nuốt bên trong method giao dịch, transaction manager có thể không nhận đúng tín hiệu rollback theo thiết kế. Cần cho lỗi lan ra hoặc đánh dấu rollback theo quy tắc framework mà ứng dụng lựa chọn.

Một test luôn có giao dịch bao ngoài và rollback cuối test có thể che việc service đã/không commit như production. Kịch bản xác minh nên đọc ngoài phạm vi ghi và phản ánh đúng ranh giới thực tế.

## 12. Phân biệt lỗi trong bài với kết quả commit chưa xác định

Các kịch bản B/C kiểm tra rollback khi kết nối còn hoạt động. Mất kết nối trong lúc commit là một lớp tình huống khác:

```text
client gửi commit
server có thể đã commit
client mất kết nối trước khi nhận kết quả
```

Gọi rollback sau đó không tự chứng minh giao dịch chưa commit. Cần phân loại kết quả chưa xác định và dùng khóa nghiệp vụ/idempotency hoặc receipt cùng giao dịch để đối soát trước khi chạy lại.

Vì `business_key` có unique constraint, retry nguyên dữ liệu có thể gặp trùng nếu lần trước đã commit. Tuy nhiên, gặp lỗi unique không đủ để coi mọi item đã được xử lý đúng; phải so nội dung theo hợp đồng.

Không mở rộng kết luận “rollback test đã PASS” thành cam kết mọi lỗi mạng đều có thể xử lý bằng retry toàn lô.

## 13. Ma trận kết quả cần ghi

| Kịch bản | Flush trước lỗi | Commit xác nhận | Dữ liệu từ session mới | Id Java |
| --- | --- | --- | --- | --- |
| A: hợp lệ | Thành công | Có | Đủ sáu hàng | Khớp hàng tương ứng |
| B: unique ở nhóm 2 | Nhóm 1 thành công; nhóm 2 lỗi | Không | Không có hàng sau rollback thành công | Có thể còn key nhóm 1 |
| C: lỗi ứng dụng sau flush | Các nhóm thành công | Không | Không có hàng sau rollback thành công | Có thể còn đầy đủ key |

Ghi thêm phiên bản driver, tùy chọn batch/generated key và cấu hình database thực tế. Một cấu hình driver khác có thể cho thông tin lỗi/update count khác dù tính nguyên tử giao dịch vẫn được giữ.

Không điền PASS khi chỉ nhìn thấy exception mong đợi. Mỗi dòng cần bằng chứng từ cả lỗi, object Java và dữ liệu kiểm chứng.

## 14. Điều kiện hoàn thành

1. XML dùng `@Param`, generated key và result map nhất quán.
2. Batch chạy với autocommit tắt và một ranh giới giao dịch cho cả lô.
3. Kịch bản thành công đối chiếu từng key với đúng business key.
4. Lỗi giữa nhóm được quan sát tại flush mà không dự đoán sai số hàng commit.
5. Rollback được kiểm tra bằng session độc lập trên dữ liệu thử.
6. Test chứng minh key trong Java và dữ liệu database có vòng đời khác nhau.
7. Luồng xử lý giữ cause và phân biệt commit chưa xác định với rollback đã kiểm chứng.

Batch có khóa sinh hoạt động đúng khi ứng dụng hiểu rõ thời điểm enqueue, flush và commit. Bài thực hành hoàn tất khi những thời điểm đó được chứng minh bằng dữ liệu, thay vì được suy ra từ một giá trị trả về của mapper hoặc một id khác null.