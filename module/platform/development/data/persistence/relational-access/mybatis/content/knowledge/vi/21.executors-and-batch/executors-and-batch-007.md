# Đọc BatchResult và số hàng được cập nhật

Khi dùng `ExecutorType.BATCH`, giá trị `int` trả ngay từ một phương thức ghi của Mapper không phải số hàng đã cập nhật thật. Các lệnh có thể mới được đưa vào batch. Để đọc kết quả thực thi, cần quan sát `BatchResult` sau khi flush hoặc thông tin batch trong exception nếu thực thi thất bại.

Điều quan trọng là phân biệt ba con số: **số nhóm batch**, **số lệnh trong các nhóm** và **số hàng database bị tác động**. Chúng có thể khác nhau, và driver còn có thể báo một lệnh thành công nhưng không cung cấp số hàng chính xác.

## 1. Kết quả nằm ở bước nào?

```text
mapper.update(command)
    -> Xếp lệnh và tham số vào batch
    -> Chưa dùng được int trả ngay như update count thật

session.flushStatements()
    -> Thực thi các nhóm batch còn chờ
    -> Trả List<BatchResult> nếu bước flush hoàn tất thành công

session.commit()
    -> Chấp nhận transaction theo cơ chế quản lý phù hợp
```

Commit có thể thực thi phần batch còn chờ, nhưng `commit()` không trả danh sách `BatchResult` để ứng dụng kiểm tra. Nếu nghiệp vụ cần đọc counts trước khi chấp nhận transaction, hãy flush tường minh, kiểm tra, rồi commit.

Một query cũng có thể làm batch được thực thi sớm khi cần truy cập database. Nếu cần giữ bằng chứng số dòng cho từng đợt, phải thiết kế các điểm flush có kiểm soát, không chỉ gọi flush ở cuối rồi mặc định nó chứa toàn bộ lịch sử đã thực thi.

Cơ chế này được thể hiện trong [BatchExecutor của MyBatis](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/BatchExecutor.html).

## 2. BatchResult chứa những gì?

Các API thường cần dùng:

| API | Ý nghĩa |
|---|---|
| `getMappedStatement()` | Statement thuộc nhóm, có thể đọc ID để xác định loại thao tác |
| `getSql()` | SQL của nhóm |
| `getParameterObjects()` | Các đối tượng tham số đã đưa vào nhóm theo thứ tự |
| `getUpdateCounts()` | Mảng update count JDBC sau khi nhóm đã thực thi và nhận kết quả |

`getParameterObject()` dạng số ít là API cũ đã deprecated; nó không biểu diễn toàn bộ tập tham số của một nhóm. Dùng dạng số nhiều khi cần đối chiếu.

MyBatis nhóm các lời gọi liên tiếp theo mapped statement và SQL phù hợp. Một flush có thể trả nhiều `BatchResult`, chẳng hạn do dùng nhiều phương thức Mapper hoặc SQL động tạo các hình dạng khác nhau. Xem [cấu trúc BatchResult](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/BatchResult.html).

`results.size()` là số nhóm, không phải tổng số hàng. Một nhóm có thể chứa nhiều lệnh, và một lệnh có thể tác động nhiều hàng.

## 3. Ý nghĩa các giá trị trong updateCounts

JDBC dùng các giá trị đặc biệt bên cạnh số đếm thông thường:

| Giá trị | Ý nghĩa |
|---|---|
| `count >= 0` | Lệnh đã xử lý thành công và báo số hàng bị tác động |
| `0` | Lệnh không tác động hàng nào theo semantics database/driver |
| `Statement.SUCCESS_NO_INFO` | Thành công nhưng không có số hàng chính xác |
| `Statement.EXECUTE_FAILED` | Lệnh được báo là thất bại trong thông tin kết quả batch phù hợp |

Không cộng mọi phần tử bằng `Arrays.stream(counts).sum()`. Hai hằng đặc biệt là số âm và không phải “số hàng âm”. Cũng không tự đổi `SUCCESS_NO_INFO` thành `1` nếu hợp đồng cần biết số hàng thật.

Hợp đồng và thứ tự update counts được mô tả trong [API JDBC Statement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html#executeBatch()).

Ví dụ minh họa:

| Mảng counts | Kết luận đúng |
|---|---|
| `[1, 1, 1]` | Ba lệnh báo tổng cộng ba hàng |
| `[5, 0]` | Hai lệnh báo tổng cộng năm hàng; một lệnh không tác động hàng |
| `[1, SUCCESS_NO_INFO, 0]` | Một hàng được xác định chắc từ counts, một lệnh có count chưa biết, một lệnh báo 0 |
| `[1, EXECUTE_FAILED]` trong exception phù hợp | Có lệnh được báo thành công và có lệnh thất bại; chưa kết luận dữ liệu đã commit |

Count bằng 0 không phải tự động là SQL error. Nó có thể là kết quả hợp lệ của một UPDATE theo điều kiện, hoặc là xung đột version mà nghiệp vụ phải xử lý.

## 4. Lập báo cáo phải giữ phần chính xác và phần chưa biết riêng

Nếu cần thống kê chung, một báo cáo nên có các thành phần khác nhau:

```text
Số nhóm batch
Số lệnh có count chính xác
Tổng hàng từ các count chính xác
Số lệnh SUCCESS_NO_INFO
Số lệnh được báo thất bại
```

Ví dụ với `[1, SUCCESS_NO_INFO, 0]`:

```text
Lệnh có count chính xác: 2
Tổng hàng xác định từ counts: 1
Lệnh thành công chưa biết số hàng: 1
```

Không báo “đã cập nhật đúng 2 hàng” bằng cách coi unknown là một hàng. Không báo “toàn bộ job thành công” chỉ vì một nhóm đã flush mà transaction còn chưa được chấp nhận.

Khi cộng số hàng qua nhiều nhóm, dùng kiểu đủ rộng như `long` cho tổng. Tuy vậy, `BatchResult` của MyBatis vẫn cung cấp `int[]`; dùng một biến tổng `long` không tự làm từng count hỗ trợ các giá trị vượt khả năng API/driver đó.

## 5. Đối chiếu count với đối tượng tham số

Trong một flush thành công theo hợp đồng JDBC thông thường, thứ tự counts tương ứng thứ tự các lệnh đã đưa vào batch của nhóm. `getParameterObjects()` giúp liên hệ kết quả với yêu cầu nguồn.

Ví dụ:

```java
for (BatchResult result : results) {
    String statementId = result.getMappedStatement().getId();
    int[] counts = result.getUpdateCounts();
    List<Object> parameters = result.getParameterObjects();

    if (counts == null || counts.length != parameters.size()) {
        throw new IllegalStateException("Không đủ dữ liệu để đối chiếu từng lệnh");
    }
    for (int i = 0; i < counts.length; i++) {
        Object parameter = parameters.get(i);
        int count = counts[i];
        // Xử lý theo hợp đồng nghiệp vụ của statementId.
    }
}
```

Kiểm tra độ dài ở đây thuộc nhánh nhận kết quả thành công và yêu cầu đối chiếu đầy đủ. Khi có `BatchUpdateException`, mảng counts có thể bị rút ngắn theo cách driver xử lý lỗi; không áp cùng giả định cho nhánh exception.

Đối tượng tham số không luôn là DTO trực tiếp. Với phương thức có một POJO không đặt tên bằng `@Param`, phần tử có thể là POJO đó. Với `@Param("command")` hoặc nhiều đối số, phần tử có thể là Map tham số của MyBatis. Không cast tất cả thành một lớp DTO mà không xem chữ ký Mapper.

Nếu một lệnh Mapper là INSERT nhiều hàng, một phần tử batch có thể tác động cả trăm hàng. Count tương ứng là cho lệnh đó, không phải một count cho mỗi phần tử của danh sách bên trong.

## 6. Ví dụ cần chính xác một hàng cho mỗi optimistic update

Giả sử bảng `inventory` có khóa `(tenant_id, sku)`, cùng `available` và `version` không null. Mỗi yêu cầu cập nhật dựa trên phiên bản đã đọc:

```java
package com.example.stock;

public record InventoryChange(
        long tenantId,
        String sku,
        long expectedVersion,
        int newAvailable) {
    public InventoryChange {
        if (tenantId <= 0 || sku == null || sku.isBlank()
                || expectedVersion < 0 || newAvailable < 0) {
            throw new IllegalArgumentException("Thay đổi tồn kho không hợp lệ");
        }
    }
}
```

Mapper dùng một đối tượng tham số trực tiếp:

```java
package com.example.stock;

import org.apache.ibatis.annotations.Update;

public interface InventoryMapper {
    @Update({
        "UPDATE inventory",
        "SET available = #{newAvailable}, version = version + 1",
        "WHERE tenant_id = #{tenantId} AND sku = #{sku}",
        "  AND version = #{expectedVersion}"
    })
    int updateAvailable(InventoryChange change);
}
```

Với hợp đồng này:

- `1`: đúng một dòng có phiên bản phù hợp được sửa.
- `0`: không có dòng thỏa điều kiện; có thể bản ghi không tồn tại hoặc version đã thay đổi.
- Lớn hơn `1`: trái giả định khóa và phạm vi cập nhật.
- `SUCCESS_NO_INFO`: không đủ bằng chứng để xác nhận điều kiện “đúng một dòng”.

Nếu driver không cung cấp count đủ chính xác, không nên khẳng định optimistic check đã thành công chỉ vì statement không ném SQL exception. Có thể cần dùng executor thực thi ngay hoặc cơ chế xác nhận khác phù hợp database.

## 7. Kiểm tra kết quả trước commit

Một helper nghiêm ngặt cho đúng loại thao tác ở phần trên:

```java
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;

private static void requireOneRowPerCommand(
        List<BatchResult> results, int expectedCommands) {
    long observedCommands = 0;

    for (BatchResult result : results) {
        int[] counts = result.getUpdateCounts();
        List<Object> parameters = result.getParameterObjects();
        if (counts == null || counts.length != parameters.size()) {
            throw new IllegalStateException("Kết quả batch không đủ để kiểm tra từng yêu cầu");
        }

        for (int i = 0; i < counts.length; i++) {
            observedCommands++;
            int count = counts[i];
            if (count == Statement.SUCCESS_NO_INFO) {
                throw new IllegalStateException("Driver không cung cấp count chính xác");
            }
            if (count == Statement.EXECUTE_FAILED) {
                throw new IllegalStateException("Một lệnh batch được báo thất bại");
            }
            if (count != 1) {
                throw new IllegalStateException(
                        "Yêu cầu không cập nhật đúng một hàng: " + count);
            }
        }
    }

    if (observedCommands != expectedCommands) {
        throw new IllegalStateException("Số lệnh đã kiểm tra không khớp số lệnh được giao");
    }
}
```

Đây không phải helper dùng cho mọi UPDATE theo khoảng hoặc mọi upsert. Nó thực thi yêu cầu nghiệp vụ “mỗi command phải sửa đúng một hàng”. Unknown count bị từ chối vì thiếu bằng chứng, không bị diễn giải thành một SQL failure đã được driver xác nhận.

Cách gọi trong MyBatis thuần:

```java
try (SqlSession session = sqlSessionFactory.openSession(ExecutorType.BATCH, false)) {
    try {
        InventoryMapper mapper = session.getMapper(InventoryMapper.class);
        for (InventoryChange change : changes) {
            mapper.updateAvailable(change);
        }

        List<BatchResult> results = session.flushStatements();
        requireOneRowPerCommand(results, changes.size());
        session.commit();
    } catch (RuntimeException | Error failure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

Ví dụ giả định `changes` đã được chuẩn bị, factory/Mapper dùng transaction JDBC phù hợp và không có các điểm flush ngầm làm mất phạm vi kết quả cần kiểm tra. Khi count 0 hoặc không đủ thông tin, một số lệnh khác có thể đã thực thi; rollback giữ hợp đồng toàn bộ tập không được chấp nhận một phần.

Với tập lớn, có thể flush từng đợt và kiểm tra từng đợt, tích lũy số lệnh đã xác nhận. Nếu vẫn chỉ commit cuối cùng thì toàn bộ các đợt vẫn thuộc cùng transaction; flush không làm chúng bền vững độc lập.

## 8. Khi flush ném lỗi, không có một List kết quả hoàn chỉnh để dùng tiếp

Nếu JDBC ném `BatchUpdateException`, MyBatis có thể bọc thông tin trong `BatchExecutorException`, rồi lớp tích hợp tiếp tục chuyển/bọc exception. Cần tìm nguyên nhân theo chuỗi cause thực tế.

Các thông tin của `BatchExecutorException` gồm:

| API | Dùng để |
|---|---|
| `getFailingStatementId()` | Biết statement thuộc nhóm thất bại |
| `getFailingSqlStatement()` | Biết SQL của nhóm đó |
| `getSuccessfulBatchResults()` | Xem các nhóm trước đã thực thi thành công trong lần flush này |
| `getBatchUpdateException()` | Xem SQLSTATE, mã driver và partial update counts của lỗi JDBC |

Xem [BatchExecutorException](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/BatchExecutorException.html).

Một helper tìm cause:

```java
private static <T extends Throwable> T findCause(Throwable failure, Class<T> type) {
    for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
        if (type.isInstance(cause)) {
            return type.cast(cause);
        }
    }
    return null;
}
```

Ví dụ đọc thông tin để chẩn đoán:

```java
BatchExecutorException batchFailure = findCause(failure, BatchExecutorException.class);
if (batchFailure != null) {
    String statementId = batchFailure.getFailingStatementId();
    int[] partialCounts = batchFailure.getBatchUpdateException().getUpdateCounts();
    List<BatchResult> priorGroups = batchFailure.getSuccessfulBatchResults();
    // Ghi nhận thông tin phù hợp, rồi xử lý transaction theo chính sách lỗi.
}
```

Không mặc định nhóm thất bại đã có mảng `updateCounts` đầy đủ như một `BatchResult` trả thành công. Trong nhánh lỗi, nguồn partial counts quan trọng là `BatchUpdateException` mà driver cung cấp.

## 9. Partial counts không có nghĩa mọi lệnh còn lại đều chưa chạy

JDBC cho phép driver dừng sau lỗi hoặc tiếp tục xử lý các lệnh còn lại theo hành vi được công bố của nó.

```text
Driver dừng:
  Mảng partial counts có thể chỉ chứa các lệnh trước lỗi.

Driver tiếp tục:
  Mảng có thể chứa phần tử cho toàn bộ nhóm, gồm EXECUTE_FAILED.
```

Thứ tự counts vẫn cần được hiểu theo các lệnh đã add vào batch. Không có đủ dữ liệu để tự gán trạng thái cho những lệnh bị thiếu trong một mảng rút ngắn nếu chưa biết hành vi driver.

Hợp đồng này được mô tả trong [API BatchUpdateException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/BatchUpdateException.html).

Thông tin nhóm “successful” chỉ nói đã thực thi được trước lỗi. Nó không chứng minh nhóm đó đã commit. Nếu toàn bộ công việc thuộc một transaction không auto-commit, chủ sở hữu có thể cần rollback cả các nhóm trước đó.

Đừng retry riêng các phần tử đếm thiếu hoặc bị báo lỗi mà bỏ qua trạng thái transaction. Nếu lần trước đã commit theo chunk hoặc kết quả commit chưa rõ, cần thêm hợp đồng idempotency và đối soát để không ghi lặp.

## 10. Không đồng nhất count với số bản ghi đầu vào

Có nhiều nguyên nhân làm chúng khác nhau:

| Tình huống | Vì sao khác |
|---|---|
| UPDATE theo một điều kiện khoảng | Một lệnh có thể tác động nhiều hàng |
| UPDATE có version | Một lệnh có thể tác động 0 hàng |
| INSERT nhiều hàng trong một lệnh | Một count đại diện nhiều hàng đầu vào |
| Upsert/IGNORE | Database/driver có semantics affected rows riêng |
| Gán lại cùng giá trị | Cách đếm matched/changed rows cần được kiểm chứng |
| Driver rewrite | Có thể cung cấp count chi tiết hoặc SUCCESS_NO_INFO tùy trường hợp |
| Trigger/quy trình phụ trợ | Không nên suy tổng mọi hiệu ứng từ một count của statement gốc |

Một số lượng đầu vào `100` chỉ nói ứng dụng muốn xử lý 100 phần tử. Để báo “100 hàng được cập nhật đúng”, cần hợp đồng SQL, count và kết quả transaction tương ứng.

Không tính tổng counts như một cơ chế xác nhận mọi invariant nghiệp vụ. Ví dụ hai command cùng sửa một khóa có thể tạo tổng count phù hợp nhưng kết quả cuối không đúng ý định nếu thứ tự hoặc version sai.

## 11. Đối tượng tham số được giữ lại cũng cần vòng đời rõ

`BatchResult` giữ tham chiếu các đối tượng tham số. Nếu tái sử dụng một bean mutable rồi sửa nó cho nhiều lần gọi, phần dữ liệu JDBC đã bind có thể được driver chụp theo cách của nó, nhưng danh sách đối tượng dùng để đối chiếu hoặc gán generated keys có thể cùng trỏ về một instance bị thay đổi.

Không khẳng định mọi SQL sẽ tự thành giá trị của lần sửa cuối; đó không phải hành vi có thể suy ra chung. Vấn đề chắc chắn cần tránh là mất sự tương ứng rõ giữa yêu cầu, đối tượng Java và kết quả.

Dùng một đối tượng riêng, ổn định cho mỗi command như record trong ví dụ giúp đối chiếu dễ hơn. Nếu cần generated keys được gán lại, chọn mô hình phù hợp và vẫn tránh dùng chung một instance cho nhiều hàng.

Sau khi kiểm tra kết quả, không cần giữ toàn bộ `BatchResult` cùng mọi tham số của hàng triệu dòng chỉ để báo cáo tổng. Có thể lưu số liệu hoặc định danh tối thiểu theo yêu cầu, rồi giải phóng tham chiếu không cần thiết. Flush không giúp giảm bộ nhớ ứng dụng nếu chính mã báo cáo tiếp tục giữ mọi kết quả.

## 12. Điểm flush và phạm vi kiểm tra phải khớp

Một lần `flushStatements()` trả các nhóm còn chờ của lần flush đó, không phải toàn bộ lịch sử session. Nếu đã flush ở giữa hoặc một query đã làm batch chạy, lần flush cuối có thể trả ít kết quả hoặc danh sách rỗng.

Vì vậy, cần thống nhất:

```text
Số lệnh được xếp trong đợt
    -> Flush đợt đó
    -> Kiểm tra/ghi nhận kết quả đợt đó
    -> Chuyển sang đợt tiếp theo
    -> Commit khi toàn bộ hợp đồng công việc được chấp nhận
```

Không để một query đọc xen giữa các lệnh ghi rồi bỏ qua khả năng nó làm thay đổi thời điểm thực thi. Nếu cần kiểm tra counts có chủ đích, flush và xử lý kết quả trước bước đọc theo thiết kế phù hợp.

Trong MyBatis-Spring, việc gọi flush có thể thực hiện qua API phù hợp như phương thức Mapper `@Flush`, nhưng commit/rollback vẫn thuộc transaction manager. Không tự mở raw session chỉ để kiểm tra batch của một template khác.

## 13. Kiểm chứng với database và driver đích

Những ca cần quan sát:

| Ca kiểm chứng | Điều cần xác nhận |
|---|---|
| Batch tất cả update khớp version | Mọi command có count đủ chính xác theo driver |
| Một command version cũ | Count 0 được phân loại thành thất bại nghiệp vụ phù hợp |
| Driver báo SUCCESS_NO_INFO | Báo cáo không bịa số hàng; chính sách exact update xử lý rõ |
| SQL động hoặc nhiều Mapper | Có nhiều nhóm BatchResult, tổng số lệnh được đối chiếu đúng |
| Một lệnh lỗi ở giữa | Partial counts và nhóm trước lỗi được đọc đúng |
| Flush nhiều đợt | Không nhầm kết quả cuối với lịch sử toàn bộ |
| Query xen giữa | Thời điểm flush thực tế được quan sát |
| Rollback sau flush | Không có thay đổi đã commit ngoài ý muốn |
| Generated keys | Thứ tự/đối tượng nhận khóa phù hợp và không dùng lại bean mutable |

Kiểm thử parser counts bằng các mảng minh họa có thể bảo vệ logic phân loại. Tuy nhiên, semantics thực tế về update counts, rewrite và batch failure cần kiểm thử tích hợp với driver/database đích.

Sau khi transaction kết thúc, kiểm tra dữ liệu bằng session/kết nối độc lập để xác nhận kết quả đã commit hoặc rollback. “Count thành công” và “dữ liệu đã được chấp nhận bền vững” là hai mốc khác nhau.

Đọc BatchResult đúng nghĩa là giữ sự tương ứng giữa nhóm statement, từng command, mức độ chính xác của count và kết quả transaction. Khi không biết số hàng, hãy biểu diễn là chưa biết; khi cần mỗi command đúng một hàng, hãy kiểm tra điều kiện đó trước commit thay vì suy ra từ số lượng đầu vào.