# Đọc chuỗi nguyên nhân của lỗi MyBatis và JDBC

Một lỗi truy cập dữ liệu thường đi qua nhiều lớp trước khi xuất hiện trong log: JDBC driver, MyBatis, lớp tích hợp Spring và cuối cùng là service hoặc controller. Dòng đầu tiên thường cho biết thao tác nào thất bại; nguyên nhân có thể nằm sâu hơn trong chuỗi ngoại lệ hoặc trong danh sách ngoại lệ bổ sung của JDBC.

Trong chương **Chẩn đoán lỗi** của module **MYBATIS**, bài học này xây dựng cách đọc chuỗi nguyên nhân để xác định lỗi xảy ra trước khi gửi SQL, trong khi cơ sở dữ liệu thực thi hay khi ánh xạ kết quả về đối tượng Java. Cách đọc đó áp dụng cho mapper XML, annotation, SQL động, TypeHandler, giao dịch và batch, đồng thời hữu ích khi tích hợp Spring Boot.

## 1. Vì sao một lỗi có nhiều lớp ngoại lệ?

Ví dụ minh họa một truy vấn bị cơ sở dữ liệu từ chối:

```text
Lớp ứng dụng hoặc Spring:
  ngoại lệ biểu diễn thao tác truy cập dữ liệu thất bại
    Caused by: ngoại lệ MyBatis hoặc JDBC liên quan
      Caused by: SQLException từ JDBC driver
```

Đây là sơ đồ khái niệm, không phải cấu trúc bắt buộc cho mọi phiên bản. Khi dùng MyBatis trực tiếp, thường gặp `org.apache.ibatis.exceptions.PersistenceException`. Khi dùng MyBatis-Spring, một số lỗi được dịch sang hệ phân cấp `org.springframework.dao.DataAccessException`, chẳng hạn lỗi vi phạm toàn vẹn dữ liệu hoặc lỗi SQL. Sau khi dịch, chuỗi nhìn thấy có thể khác với khi gọi `SqlSession` trực tiếp.

Mỗi lớp cung cấp một loại thông tin:

| Lớp | Thông tin thường có ích |
| --- | --- |
| Ứng dụng | Use case, mã tương quan, giao dịch nghiệp vụ đang thực hiện |
| Spring | Nhóm lỗi truy cập dữ liệu mà ứng dụng có thể xử lý thống nhất |
| MyBatis | Statement, tài nguyên mapper, giai đoạn xử lý và ngữ cảnh SQL |
| JDBC driver | `SQLState`, mã lỗi nhà cung cấp, thông báo cơ sở dữ liệu |
| Cơ sở dữ liệu | Đối tượng, ràng buộc hoặc thao tác cụ thể bị từ chối |

Không lớp nào tự nó trả lời mọi câu hỏi. Chỉ đọc thông báo ngoài cùng dễ bỏ lỡ chi tiết; chỉ đọc nguyên nhân sâu nhất cũng có thể mất tên mapper và ngữ cảnh nghiệp vụ.

## 2. Phân biệt các quan hệ giữa ngoại lệ

### 2.1. Cause: nguyên nhân được bọc

Java biểu diễn nguyên nhân bằng `Throwable.getCause()`. Stack trace thường hiển thị quan hệ này bằng `Caused by:`.

```java
Throwable cause = failure.getCause();
```

Một wrapper có thể bổ sung ngữ cảnh nhưng giữ lại ngoại lệ gốc:

```java
throw new IllegalStateException("Không thể tải đơn hàng", failure);
```

Nếu chỉ tạo ngoại lệ mới từ chuỗi thông báo, quan hệ này bị mất:

```java
// Làm mất đối tượng nguyên nhân và stack trace liên quan.
throw new IllegalStateException(failure.getMessage());
```

Khi thiết kế lớp ứng dụng, giữ nguyên `cause` giúp người vận hành đọc được chuỗi thật.

### 2.2. Next exception: chuỗi bổ sung của JDBC

`SQLException` có thêm `getNextException()`. Đây là quan hệ riêng, không đồng nhất với `getCause()`.

```java
SQLException next = sqlException.getNextException();
```

Một số driver đặt lỗi chi tiết của cơ sở dữ liệu ở ngoại lệ kế tiếp, đặc biệt trong batch. Chỉ đi theo `getCause()` đến cuối có thể chưa đọc hết thông tin.

Cũng không được giả định ngoại lệ kế tiếp luôn quan trọng hơn ngoại lệ đầu. Đọc chúng trong bối cảnh thao tác, `SQLState`, mã lỗi và thông báo tương ứng.

### 2.3. Suppressed: ngoại lệ phát sinh trong lúc xử lý lỗi khác

`Throwable.getSuppressed()` thường xuất hiện khi có lỗi lúc đóng tài nguyên trong `try-with-resources`:

```text
SQLException: thực thi truy vấn thất bại
  Suppressed: SQLException: đóng statement thất bại
```

Trong ví dụ này, lỗi thực thi vẫn là lỗi chính. Lỗi đóng tài nguyên là thông tin bổ sung. Không chọn ngoại lệ cuối cùng xuất hiện trong log làm “nguyên nhân gốc” chỉ dựa vào vị trí.

### 2.4. Một đồ thị nhỏ thay vì chỉ một danh sách

Khi kết hợp cause, next exception và suppressed exception, các quan hệ tạo thành một đồ thị. Công cụ thu thập lỗi nên giới hạn số nút và tránh duyệt lặp một đối tượng ngoại lệ. Điều này quan trọng hơn việc đếm xem có bao nhiêu dòng `Caused by`.

## 3. Đọc một stack trace theo hai chiều

Một quy trình hiệu quả gồm hai lượt đọc.

**Lượt từ ngoài vào trong:** lấy ngữ cảnh. Xác định chức năng nào thất bại, mapper nào được gọi, statement nào, lỗi ở môi trường nào và có nằm trong batch hoặc giao dịch hay không.

**Lượt từ trong ra ngoài:** xác định cơ chế thất bại. Tìm ngoại lệ có thông tin cụ thể nhất, sau đó quay lên để gắn nó với thao tác đã gây ra lỗi.

Không bắt buộc ngoại lệ sâu nhất phải là nguyên nhân cần sửa. Ví dụ, một `SocketTimeoutException` giải thích cơ chế hết thời gian chờ nhưng không tự kết luận vì sao truy vấn chậm: có thể do khóa, tải hệ thống, kế hoạch truy vấn hoặc mạng. Cần thêm bằng chứng vận hành.

Khi log có:

```text
... 42 common frames omitted
```

các frame đó được rút gọn vì trùng với phần đã in ở ngoại lệ bên ngoài. Nó không có nghĩa là Java đã mất 42 nguyên nhân.

Với stack trace bất đồng bộ hoặc qua executor, có thể gặp thêm wrapper như `CompletionException` hoặc `ExecutionException`. Tiếp tục đọc cause và giữ lại thông tin tác vụ; không coi wrapper này là bằng chứng lỗi nằm ở MyBatis.

## 4. Lấy đúng ngữ cảnh mà MyBatis cung cấp

Một thông báo MyBatis có thể chứa các phần tương tự:

```text
### Error querying database. Cause: java.sql.SQLException: ...
### The error may exist in .../OrderMapper.xml
### The error may involve com.example.order.OrderMapper.findById
### The error occurred while executing a query
### SQL: SELECT id, total FROM purchase_order WHERE id = ?
```

Cách đọc:

- `Error querying database` cho biết thao tác chung thất bại.
- Đường dẫn mapper giúp tìm tài nguyên có liên quan.
- Tên statement giúp nối lỗi với method hoặc lời gọi `SqlSession`.
- Giai đoạn xử lý giúp khoanh vùng lỗi.
- SQL cho biết hình dạng truy vấn thực tế sau khi SQL động được tạo.

Các cụm `may exist` và `may involve` thể hiện ngữ cảnh hỗ trợ chẩn đoán. Không nên xem chúng như bằng chứng rằng chính dòng XML đó sai cú pháp. Ví dụ, mapper có thể đúng nhưng schema triển khai thiếu cột.

Dấu `?` trong SQL là placeholder JDBC. Nó không tự chứng minh tham số có giá trị gì, cũng không chứng minh driver đã gửi SQL thành công. Muốn biết tham số, cần đối chiếu mapping tham số và thông tin được ghi nhận có kiểm soát.

Đặc biệt, SQL động có thể tạo câu SQL khác nhau theo đầu vào. Khi điều tra, giữ lại cấu trúc SQL được tạo và các điều kiện có liên quan, thay vì chỉ đọc mẫu XML tĩnh.

## 5. Xác định lỗi xảy ra ở giai đoạn nào

### 5.1. Trước khi gửi SQL: binding và tạo SQL

Ví dụ:

```text
BindingException: Parameter 'userId' not found.
Available parameters are [id, param1]
```

Mapper:

```java
User findById(@Param("id") long id);
```

XML sai:

```xml
<select id="findById" resultType="com.example.user.User">
  SELECT id, name FROM app_user WHERE id = #{userId}
</select>
```

Điểm cần sửa là tên tham số: dùng `#{id}` hoặc đổi tên `@Param` và cập nhật nhất quán. Đây không phải lý do để đổi JDBC driver hay retry truy vấn. Với lỗi binding như trên, thao tác có thể chưa đến bước gửi truy vấn tới cơ sở dữ liệu.

Lỗi biểu thức SQL động, property không tồn tại hoặc không tìm thấy mapped statement cũng cần được phân loại ở lớp MyBatis trước khi kết luận có sự cố database.

### 5.2. Khi gán tham số cho PreparedStatement

Một chuỗi lỗi có thể chứa `TypeException`, thông tin property, `jdbcType` và một `SQLException` từ thao tác gán tham số.

Ví dụ về câu hỏi cần trả lời:

- Thuộc tính Java có đúng kiểu dữ liệu không?
- Giá trị có thể là `null` không?
- Driver có yêu cầu JDBC type cụ thể khi gán `null` không?
- TypeHandler nào đang xử lý giá trị đó?
- Mapping có trỏ nhầm property hay không?

Nếu chứng cứ cho thấy cách gán `null` không tương thích với cột và driver, một mapping rõ ràng có thể phù hợp:

```xml
#{email,jdbcType=VARCHAR}
```

Không thêm `jdbcType=VARCHAR` cho mọi tham số như một cách sửa chung. Kiểu JDBC phải phù hợp với cột và cách driver xử lý dữ liệu.

### 5.3. Khi cơ sở dữ liệu thực thi

Nếu có `SQLException` phản ánh lỗi cú pháp, ràng buộc, quyền truy cập hoặc cạnh tranh giao dịch, hãy đọc đồng thời:

```java
sqlException.getSQLState();
sqlException.getErrorCode();
sqlException.getMessage();
```

Ba trường này có vai trò khác nhau. `SQLState` giúp phân loại, mã lỗi phụ thuộc nhà cung cấp giúp tra chính xác, thông báo thường chỉ ra bảng, cột, constraint hoặc thao tác cụ thể.

### 5.4. Khi đọc và ánh xạ ResultSet

Truy vấn có thể đã chạy thành công nhưng lỗi xuất hiện lúc MyBatis chuyển dữ liệu thành đối tượng Java:

```text
ResultMapException: Error attempting to get column ...
  Caused by: SQLException hoặc lỗi chuyển đổi kiểu ...
```

Cần kiểm tra:

- Tên cột và alias có khớp result map không?
- Giá trị thực tế có chuyển được sang kiểu Java đích không?
- TypeHandler có xử lý đúng `null` và định dạng dữ liệu không?
- Constructor, setter hoặc mapping lồng nhau có đúng hợp đồng không?

Một thông báo chuyển đổi số không đủ để khẳng định câu SQL sai cú pháp. Có thể cột chuỗi chứa dữ liệu không chuyển được sang số hoặc result map đang gán nhầm cột.

## 6. Dùng SQLState và mã lỗi một cách đúng mức

`SQLState` thường là chuỗi năm ký tự; hai ký tự đầu biểu thị lớp lỗi theo hệ quy ước mà driver hỗ trợ. Một số nhóm thường gặp:

| Lớp SQLState | Ý nghĩa khái quát | Điều cần điều tra |
| --- | --- | --- |
| `08` | Lỗi liên quan kết nối | Mạng, máy chủ, kết nối bị đóng, cấu hình kết nối |
| `22` | Ngoại lệ dữ liệu | Chuyển đổi, độ dài, miền giá trị hoặc dữ liệu không phù hợp |
| `23` | Vi phạm ràng buộc toàn vẹn | Unique, khóa ngoại, NOT NULL hoặc constraint khác |
| `28` | Xác thực/ủy quyền kết nối không hợp lệ | Tài khoản và cấu hình xác thực |
| `40` | Giao dịch bị rollback | Cạnh tranh, serialization hoặc lỗi giao dịch cần xem chi tiết |
| `42` | Cú pháp hoặc quy tắc truy cập | SQL, tên đối tượng, quyền hoặc khác biệt dialect |

Bảng này là điểm bắt đầu, không phải bộ quy tắc xử lý tự động hoàn chỉnh. Driver có thể không cung cấp `SQLState`, có thể dùng quy ước riêng hoặc chỉ trả thông tin hữu ích ở mã lỗi của nhà cung cấp.

Ví dụ, lớp `23` không tự nói đó là trùng khóa unique hay thiếu bản ghi cha của khóa ngoại. Muốn sửa đúng phải đọc mã đầy đủ, thông báo và constraint liên quan.

Tương tự, lớp `40` không đồng nghĩa “retry mọi statement”. Việc chạy lại phải xét ranh giới giao dịch, tính idempotent, số lần thử và kết quả của lần thử trước. Với lỗi kết nối trong lúc commit, ứng dụng có thể chưa biết giao dịch đã được server commit hay chưa; chạy lại mù quáng có thể tạo tác dụng phụ lặp.

Không hard-code xử lý dựa vào một đoạn thông báo tiếng Anh nếu có mã lỗi ổn định hơn. Thông báo có thể thay đổi theo driver, phiên bản hoặc ngôn ngữ máy chủ.

## 7. Ví dụ phân tích một lỗi vi phạm ràng buộc

Giả sử thao tác `createUser` thất bại và log cho thấy:

```text
DataIntegrityViolationException: ...
  Cause: SQLException ...
  SQLState: thuộc lớp 23
  Thông báo: vi phạm một ràng buộc unique trên email
```

Đây là dữ liệu minh họa; tên ngoại lệ và thông báo thực tế phụ thuộc stack công nghệ.

Trình tự phân tích:

1. Từ ngữ cảnh ngoài, xác định mapper `UserMapper.insert` và mã tương quan của yêu cầu.
2. Từ JDBC, xác nhận đây là vi phạm ràng buộc, không phải timeout.
3. Đọc tên constraint để biết cột hoặc nhóm cột thực sự bị bảo vệ.
4. Đối chiếu đầu vào đã được che dữ liệu nhạy cảm và trạng thái database.
5. Xác định xung đột hợp lệ của nghiệp vụ hay lỗi phát sinh dữ liệu từ ứng dụng.

Một câu SQL hợp lệ vẫn có thể thất bại vì dữ liệu vi phạm unique. Đổi `resultMap`, tăng timeout hoặc thử lại cùng dữ liệu sẽ không giải quyết bản chất xung đột đó.

Nếu ứng dụng cần trả thông báo “email đã tồn tại”, lớp xử lý lỗi nên chỉ chuyển đổi trường hợp đã xác định đúng constraint. Không chuyển mọi `DataIntegrityViolationException` thành cùng một thông báo, vì lỗi khóa ngoại và `NOT NULL` cần cách xử lý khác.

## 8. Batch: đọc thêm chuỗi JDBC và kết quả từng lệnh

Với batch, lỗi có thể không xuất hiện ngay tại mỗi lần gọi mapper. MyBatis có thể gửi batch khi `flushStatements()` hoặc tại thời điểm flush trước một thao tác khác, bao gồm commit theo luồng thực thi liên quan.

Do đó, frame tại `commit()` không tự chứng minh câu lệnh commit là phần SQL sai. Nó có thể là điểm hệ thống buộc các câu lệnh đang chờ được thực thi.

Các ngoại lệ cần chú ý:

- `org.apache.ibatis.executor.BatchExecutorException` có thông tin về nhóm statement đang thất bại và ngoại lệ batch liên quan.
- `java.sql.BatchUpdateException` có `getUpdateCounts()` cùng các ngoại lệ JDBC kế tiếp.

Các giá trị đặc biệt trong mảng update count gồm:

```java
Statement.SUCCESS_NO_INFO
Statement.EXECUTE_FAILED
```

Không coi mọi giá trị âm là cùng một ý nghĩa. Không mặc định mảng kết quả có một phần tử cho mọi phần tử đầu vào: hành vi tiếp tục hay dừng khi lỗi và độ dài kết quả phụ thuộc driver.

Trong MyBatis, statement có thể được gom thành nhiều nhóm batch. Khi xác định bản ghi lỗi, cần đối chiếu nhóm statement, thứ tự tham số của nhóm đó và kết quả driver trả về. Không lấy chỉ số trong một mảng rồi áp thẳng lên toàn bộ danh sách nghiệp vụ nếu chưa xác nhận cách gom nhóm.

Sau lỗi batch, trạng thái giao dịch phải được xử lý theo transaction manager và hợp đồng của ứng dụng. “Một số câu lệnh đã thực thi” không đồng nghĩa “một số câu lệnh đã commit”.

## 9. Tiện ích duyệt cấu trúc ngoại lệ mà không in dữ liệu đầu vào

Ví dụ Java 17 dưới đây thu thập tên lớp ngoại lệ, quan hệ giữa các nút và mã JDBC. Nó cố ý không in `getMessage()` vì thông báo có thể chứa SQL hoặc giá trị nhạy cảm.

```java
import java.sql.SQLException;
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.IdentityHashMap;
import java.util.Objects;
import java.util.Set;

public final class FailureSummary {
    private static final int MAX_NODES = 64;

    private FailureSummary() {
    }

    private record Entry(Throwable error, String path) {
    }

    public static String summarize(Throwable failure) {
        Objects.requireNonNull(failure, "failure");

        Set<Throwable> seen = Collections.newSetFromMap(
            new IdentityHashMap<Throwable, Boolean>()
        );
        Deque<Entry> pending = new ArrayDeque<>();
        pending.addLast(new Entry(failure, "root"));
        StringBuilder output = new StringBuilder();

        while (!pending.isEmpty() && seen.size() < MAX_NODES) {
            Entry entry = pending.removeFirst();
            Throwable current = entry.error();
            if (!seen.add(current)) {
                continue;
            }

            output.append(entry.path())
                .append(": ")
                .append(current.getClass().getName());

            if (current instanceof SQLException sql) {
                output.append(" [SQLState=")
                    .append(sql.getSQLState())
                    .append(", vendorCode=")
                    .append(sql.getErrorCode())
                    .append(']');

                SQLException next = sql.getNextException();
                if (next != null) {
                    pending.addLast(new Entry(
                        next, entry.path() + ".next"
                    ));
                }
            }
            output.append('\n');

            Throwable cause = current.getCause();
            if (cause != null) {
                pending.addLast(new Entry(
                    cause, entry.path() + ".cause"
                ));
            }

            Throwable[] suppressed = current.getSuppressed();
            for (int i = 0; i < suppressed.length; i++) {
                pending.addLast(new Entry(
                    suppressed[i], entry.path() + ".suppressed[" + i + "]"
                ));
            }
        }

        if (!pending.isEmpty()) {
            output.append("[đã dừng duyệt tại giới hạn nút]\n");
        }
        return output.toString();
    }
}
```

Ví dụ sử dụng tại ranh giới xử lý lỗi:

```java
catch (RuntimeException failure) {
    log.error("Database operation failed; traceId={}; graph={}",
        traceId, FailureSummary.summarize(failure));
    throw failure;
}
```

Đây là thông tin tóm tắt, không thay thế stack trace trong kênh chẩn đoán được bảo vệ. Khi cần thông báo chi tiết hoặc stack trace đầy đủ, phải áp dụng chính sách che dữ liệu và phân quyền log của hệ thống.

Bộ duyệt dùng nhận diện đối tượng, không dùng nội dung thông báo để phát hiện lặp. Nó cũng không chọn một nút làm nguyên nhân gốc bằng thuật toán máy móc; người điều tra vẫn cần gắn mã lỗi với ngữ cảnh mapper và giao dịch.

## 10. Ghi log đủ để điều tra mà không làm mất nguyên nhân

Một bản ghi hữu ích thường có:

- Mã tương quan hoặc trace id.
- Tên thao tác nghiệp vụ và statement nếu đã xác định đáng tin cậy.
- Môi trường, datasource hoặc vai trò database cần thiết để phân biệt luồng chạy.
- Lớp ngoại lệ, `SQLState`, mã lỗi nhà cung cấp.
- Hình dạng SQL và thông tin tham số đã che dữ liệu, khi chính sách cho phép.
- Ngữ cảnh batch/giao dịch, timeout được cấu hình và thời gian quan sát được.

Không cần ghi mọi tham số để chẩn đoán mọi lỗi. Với lỗi kiểu dữ liệu, thông tin “tham số `amount`, Java type `BigDecimal`, JDBC type dự kiến `DECIMAL`, null hay không” có thể hữu ích hơn việc in toàn bộ bản ghi khách hàng.

Tránh các cách làm sau:

```java
// Chỉ còn một chuỗi ngắn, không có stack trace hoặc đối tượng nguyên nhân.
log.error(failure.getMessage());
```

```java
// Làm mất quan hệ cause khi chuyển đổi ngoại lệ.
throw new RuntimeException("Database failed: " + failure.getMessage());
```

Khi thực sự cần bọc lỗi ở ranh giới ứng dụng:

```java
throw new OrderPersistenceException("Không thể lưu đơn hàng", failure);
```

Ví dụ giả định `OrderPersistenceException` có constructor nhận `String` và `Throwable`. Thông báo cho người dùng cuối nên được dịch từ nhóm lỗi đã xác định; chi tiết nội bộ được giữ trong kênh chẩn đoán phù hợp.

Không ghi lặp cùng một stack trace ở mọi tầng rồi tiếp tục ném lên mà không bổ sung thông tin. Một điểm ghi lỗi rõ ràng cùng trace id thường giúp theo dõi tốt hơn nhiều bản ghi trùng nhau.

## 11. Những kết luận vội cần tránh

| Kết luận vội | Vì sao chưa đủ căn cứ | Cách kiểm tra tiếp |
| --- | --- | --- |
| “Có PersistenceException nên MyBatis bị lỗi” | Đây có thể là wrapper của lỗi driver hoặc dữ liệu | Đọc cause và thông tin JDBC |
| “Dòng cuối log là nguyên nhân chính” | Dòng cuối có thể thuộc suppressed exception | Đọc quan hệ và thứ tự stack trace |
| “Timeout nghĩa là SQL viết sai” | Có thể do khóa, mạng, tải hoặc pool | Đối chiếu thời gian, hoạt động DB và cấu hình |
| “SQLState lớp 23 là trùng khóa” | Lớp này bao gồm nhiều ràng buộc | Đọc mã đầy đủ và constraint |
| “Lỗi lúc commit nên insert đã chạy ổn” | Batch có thể được flush ở đó | Kiểm tra batch exception và update counts |
| “Không có SQLException nên không cần xem mapper” | Binding, SQL động và ánh xạ Java có thể lỗi ở MyBatis | Xác định giai đoạn xử lý |
| “Retry sẽ chữa được lỗi database” | Nhiều lỗi không tạm thời, có nguy cơ lặp tác dụng phụ | Phân loại lỗi và xét cả giao dịch |

## 12. Checklist khi nhận một lỗi mới

1. Giữ bản ghi đầy đủ của một lần thất bại cùng mã tương quan.
2. Xác định môi trường, datasource, thao tác nghiệp vụ và mapper liên quan.
3. Đọc ngoại lệ ngoài cùng để hiểu ngữ cảnh.
4. Đi theo cause, đồng thời kiểm tra next exception của JDBC và suppressed exception.
5. Xác định giai đoạn: binding, gán tham số, thực thi, đọc kết quả hay flush batch.
6. Nếu có JDBC, lấy `SQLState`, vendor code và thông báo đã được xử lý phù hợp.
7. Đặt giả thuyết sửa lỗi dựa trên bằng chứng cụ thể.
8. Tái hiện bằng dữ liệu đại diện trong môi trường kiểm thử thích hợp.
9. Sau khi sửa, chạy lại đúng thao tác và xác nhận cả dữ liệu lẫn hành vi giao dịch.

Đọc chuỗi nguyên nhân tốt là giữ được cả hai phần: ngữ cảnh MyBatis cho biết ứng dụng đang làm gì, còn thông tin JDBC và các quan hệ ngoại lệ giải thích cơ chế thất bại. Khi ghép chúng lại, việc sửa SQL, mapping, TypeHandler hay cấu hình giao dịch mới có cơ sở rõ ràng.