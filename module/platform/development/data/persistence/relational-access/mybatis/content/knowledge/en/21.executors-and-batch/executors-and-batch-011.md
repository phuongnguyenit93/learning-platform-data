# Xử lý lỗi một phần và phạm vi rollback của batch

Khi batch thất bại, một phần statement có thể đã được cơ sở dữ liệu thực thi, một phần thuộc nhóm đang lỗi và một phần chưa được gửi đi. Điều đó không tự có nghĩa dữ liệu đã được commit một phần.

Phạm vi rollback được quyết định bởi transaction, không bởi số `BatchResult`, số lần flush hay số phần tử thành công trong update counts. Nếu các lần thực thi vẫn nằm trong một transaction không auto-commit, ứng dụng có thể rollback những thay đổi đã thực thi nhưng chưa commit của transaction đó.

Bài học tập trung vào cách đọc thông tin lỗi, bảo toàn ranh giới rollback và chọn chiến lược phục hồi. Các ví dụ chính sử dụng MyBatis thuần, `ExecutorType.BATCH`, `JdbcTransactionFactory` và `autoCommit = false`.

## 1. Phân biệt ba khái niệm “một phần”

| Khái niệm | Điều thực sự xảy ra | Có chứng minh dữ liệu đã commit một phần không? |
| --- | --- | --- |
| Thực thi một phần | Một số statement đã chạy trước khi gặp lỗi | Không |
| Kết quả báo về một phần | Driver hoặc exception chỉ cung cấp thông tin cho một số thao tác | Không |
| Commit một phần của toàn công việc | Một số transaction đã được commit, phần khác chưa hoàn tất | Có, nếu những ranh giới commit đó đã thực sự hoàn thành |

Ví dụ trong cùng transaction:

```text
lô A -> flush thành công
lô B -> flush lỗi
rollback transaction
```

Lô A đã thực thi nhưng chưa commit. Rollback transaction vẫn phải bao phủ nó theo cơ chế giao dịch hợp lệ.

Ngược lại:

```text
lô A -> flush -> commit
lô B -> flush lỗi -> rollback
```

Rollback của lô B không hủy commit của lô A. Đây là hai transaction, dù cùng một tác vụ import điều phối chúng.

## 2. Lỗi có thể xảy ra ở nhiều thời điểm

Một mapper call batch có thể mới xếp thao tác. Các lỗi như trùng email, khóa ngoại không hợp lệ hoặc ràng buộc dữ liệu có thể chỉ xuất hiện khi thực thi.

| Thời điểm | Ví dụ lỗi |
| --- | --- |
| Tạo hoặc bind tham số | Đường dẫn property sai, kiểu giá trị không phù hợp |
| `flushStatements()` | Unique constraint, lỗi driver hoặc lỗi SQL khi batch chạy |
| Một truy vấn liên quan được gửi tới JDBC | Executor phải xử lý batch trước khi đọc |
| `commit()` | Batch còn chờ được thực thi hoặc DB từ chối hoàn thành transaction |
| Giao tiếp tại commit | Kết nối lỗi khiến caller chưa xác định được kết quả cuối cùng |

Không chỉ bọc một mapper call trong `try/catch` rồi coi phần còn lại không còn rủi ro. Cả ranh giới flush và hoàn thành transaction phải nằm trong chiến lược xử lý thất bại.

## 3. Một lần flush có thể chứa nhiều nhóm

Batch executor có thể tạo các nhóm theo mapped statement và SQL phù hợp trong chuỗi thao tác. Ví dụ khái niệm:

```text
nhóm 1: INSERT tài khoản
nhóm 2: INSERT hồ sơ
nhóm 3: INSERT dữ liệu phụ
```

Giả sử nhóm 1 thực thi thành công, nhóm 2 lỗi và MyBatis chưa thực thi nhóm 3 trong lần flush này:

```mermaid
flowchart LR
    A[Nhóm 1 đã thực thi] --> B[Nhóm 2 lỗi]
    B --> C[Nhóm 3 chưa thực thi]
    B --> D[Rollback transaction]
    A --> D
    D --> E[Hủy thay đổi chưa commit của transaction]
```

Ở nhóm đang lỗi, driver còn có thể có kết quả từng phần theo cơ chế batch của nó. Vì vậy, thông tin về các nhóm hoàn tất và thông tin về từng thao tác trong nhóm lỗi là hai cấp khác nhau.

Không mặc định một `BatchResult` tương ứng một hàng input. SQL động hoặc việc xen kẽ các mapper method có thể làm thay đổi cách chia nhóm.

## 4. Đọc update counts mà không suy diễn quá mức

Các mã JDBC cần phân biệt:

| Giá trị | Ý nghĩa |
| --- | --- |
| Số không âm | Số hàng driver báo cho thao tác tương ứng |
| `Statement.SUCCESS_NO_INFO` | Thực thi thành công nhưng không có số hàng cụ thể |
| `Statement.EXECUTE_FAILED` | Mã thất bại trong cơ chế báo kết quả batch tương ứng |

`Statement` thuộc `java.sql`.

Khi có `BatchUpdateException`, driver có thể báo kết quả cho phần đã xử lý hoặc báo các trạng thái theo khả năng tiếp tục thực thi của nó. Không coi những vị trí thiếu trong mảng là các thao tác chắc chắn đã thành công.

Cũng không cộng các mã âm như số hàng tác động. Nếu cần biết chính xác mỗi thao tác có tác động một hàng, `SUCCESS_NO_INFO` không cung cấp đủ bằng chứng đó.

Các cơ chế tối ưu hoặc viết lại batch của driver có thể ảnh hưởng độ chi tiết của kết quả. Phải kiểm tra hợp đồng thực tế trước khi dùng update counts để trả báo cáo theo từng dòng.

## 5. Thông tin từ BatchExecutorException

MyBatis có thể báo `BatchExecutorException` trong chuỗi nguyên nhân của exception ngoài. Lớp này thuộc:

```java
org.apache.ibatis.executor.BatchExecutorException
```

Những thông tin hữu ích gồm:

```java
batchFailure.getSuccessfulBatchResults();
batchFailure.getFailingStatementId();
batchFailure.getFailingSqlStatement();
batchFailure.getBatchUpdateException();
```

| Thông tin | Dùng để làm gì | Không được kết luận |
| --- | --- | --- |
| Các BatchResult thành công trước nhóm lỗi | Biết các nhóm nào đã thực thi xong trước đó | Chúng đã commit |
| Failing statement ID | Xác định mapped statement liên quan | Chắc chắn biết ngay một dòng input duy nhất bị lỗi |
| SQL của nhóm lỗi | Đối chiếu hình dạng statement | Tự suy ra mọi giá trị đã được bind |
| BatchUpdateException | Xem counts, SQLState, mã lỗi driver | Tự biết toàn bộ trạng thái nghiệp vụ sau commit |

Thông tin này phục vụ chẩn đoán và quyết định xử lý. Nó không phải API rollback riêng một nhóm batch.

### Tìm nguyên nhân không phụ thuộc số lớp bọc cố định

Ví dụ helper:

```java
private static <T extends Throwable> T findCause(
        Throwable failure, Class<T> expectedType) {
    for (Throwable current = failure;
         current != null;
         current = current.getCause()) {
        if (expectedType.isInstance(current)) {
            return expectedType.cast(current);
        }
    }
    return null;
}
```

Trong một nhánh xử lý lỗi:

```java
BatchExecutorException batchFailure =
        findCause(failure, BatchExecutorException.class);

if (batchFailure != null) {
    String statementId = batchFailure.getFailingStatementId();
    int completedGroups = batchFailure.getSuccessfulBatchResults().size();
    BatchUpdateException jdbcFailure = batchFailure.getBatchUpdateException();
    int[] partialCounts = jdbcFailure.getUpdateCounts();
    String sqlState = jdbcFailure.getSQLState();
    int vendorCode = jdbcFailure.getErrorCode();
    // Đưa metadata cần thiết vào cơ chế chẩn đoán của ứng dụng.
}
```

`BatchUpdateException` thuộc `java.sql`. Không phải mọi lỗi trong đường batch đều có cùng lớp nguyên nhân này, nên vẫn cần xử lý trường hợp không tìm thấy.

## 6. Ví dụ toàn bộ import thuộc một transaction

Giả sử bảng có cột email duy nhất và sử dụng cơ chế transaction phù hợp:

```sql
CREATE TABLE app_account (
    id    BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);
```

DDL dùng cú pháp identity như PostgreSQL; cần điều chỉnh theo hệ quản trị mục tiêu.

Command giữ thêm số dòng nguồn để chẩn đoán:

```java
public final class ImportAccount {
    private final int sourceRowNumber;
    private final String email;

    public ImportAccount(int sourceRowNumber, String email) {
        this.sourceRowNumber = sourceRowNumber;
        this.email = email;
    }

    public int getSourceRowNumber() {
        return sourceRowNumber;
    }

    public String getEmail() {
        return email;
    }
}
```

Mapper:

```java
public interface AccountImportMapper {
    @Insert("INSERT INTO app_account (email) VALUES (#{email})")
    void insert(ImportAccount row);
}
```

`@Insert` thuộc `org.apache.ibatis.annotations`. Command chỉ có một phần dữ liệu được ghi; số dòng nguồn không cần là cột DB để vẫn hữu ích trong manifest chẩn đoán.

Phạm vi điều phối:

```java
public void importAll(List<ImportAccount> rows) {
    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.BATCH, false)) {
        try {
            AccountImportMapper mapper = session.getMapper(AccountImportMapper.class);
            int pending = 0;

            for (ImportAccount row : rows) {
                mapper.insert(row);
                if (++pending == 500) {
                    List<BatchResult> executed = session.flushStatements();
                    // Kiểm tra hoặc lưu metadata thực thi theo hợp đồng cần thiết.
                    pending = 0;
                }
            }
            if (pending > 0) {
                session.flushStatements();
            }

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
}
```

Các import liên quan:

```java
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
```

Ví dụ nhấn mạnh phạm vi rollback. Nếu nghiệp vụ cần xác minh row count cụ thể, phải kiểm tra kết quả của mọi lần flush theo chính sách driver tương ứng; không chỉ đọc chúng cho có rồi bỏ qua yêu cầu đó.

Mốc 500 là kích thước minh họa. Có nhiều lần flush nhưng chỉ một commit, nên lỗi ở lô sau trước commit vẫn phải rollback các thay đổi đã flush của lô trước.

## 7. Phạm vi rollback không phải “lô vừa flush”

Trong ví dụ trên:

```text
dòng 1..500: flush thành công
 dòng 501..750: đang xử lý, một INSERT vi phạm unique
rollback transaction
```

Kết quả mong muốn là không có bản ghi mới nào của cả lần import được giữ lại, dù 500 dòng đầu đã được DB thực thi.

`session.rollback()` không nhận một `BatchResult` hoặc một số thứ tự lô để chỉ hủy lô đó. Nó làm việc với transaction hiện tại theo cơ chế quản lý đã cấu hình.

Phần còn đang chờ cũng cần được loại bỏ theo đường rollback của executor, không được thực thi thêm chỉ để rồi hủy. Sau lỗi, một lần flush trả danh sách rỗng không chứng minh DB đã rollback hoặc commit; hàng chờ có thể đã được executor dọn trong xử lý lỗi.

Kết thúc đơn vị công việc rõ ràng rồi giải phóng session. Không tiếp tục dùng cùng phạm vi lỗi như thể mọi trạng thái còn nguyên vẹn.

## 8. Điều kiện làm rollback không còn bao phủ toàn bộ tác vụ

| Tình huống | Giới hạn |
| --- | --- |
| Auto-commit đang bật | Statement hoặc nhóm đã hoàn tất có thể không còn thuộc transaction cần rollback |
| Đã commit một lô trước đó | Rollback hiện tại không hủy lô đã commit |
| Repository con tự mở session và commit | Không cùng ranh giới với caller |
| Bảng hoặc tài nguyên không hỗ trợ transaction cần thiết | Không thể dựa vào rollback local để hủy mọi hiệu ứng |
| Ghi trên DataSource khác | Không tự thuộc cùng local transaction |
| Tác động ngoài DB | Thông báo, file hoặc API ngoài không tự rollback theo JDBC |

Phải xác nhận các điều kiện này trước khi diễn giải “batch rollback toàn bộ”. BATCH không tự cung cấp atomicity; transaction hợp lệ mới tạo ranh giới đó.

## 9. Chọn chiến lược toàn bộ hoặc theo lô trước khi viết recovery

### Toàn bộ tác vụ phải atomic

Một transaction bao quanh tất cả phần bắt buộc. Có thể flush nhiều lần để giới hạn hàng chờ, nhưng chỉ commit sau khi toàn bộ công việc đáp ứng hợp đồng.

Khi một bước lỗi, rollback cả đơn vị công việc và báo thất bại. Thông tin counts giúp chẩn đoán; nó không được dùng để công bố một phần dữ liệu đã lưu nếu transaction sẽ bị hủy.

### Mỗi lô có thể hoàn tất độc lập

Mỗi lô có transaction riêng và checkpoint bền vững:

```text
lô A -> commit
lô B -> commit
lô C -> lỗi, rollback C
```

A và B được giữ lại. Ứng dụng phải biết cách tiếp tục từ C, tránh xử lý lặp phần đã commit và phản hồi đúng rằng toàn tác vụ mới hoàn tất một phần.

Nếu checkpoint nằm trong cùng DB, nên thiết kế nó được cập nhật cùng transaction với hiệu ứng của lô. Checkpoint được lưu ở một tài nguyên khác tạo thêm khoảng hở cần điều phối.

## 10. Không retry dựa mù vào partial counts

Một cách xử lý nguy hiểm là lấy các vị trí có vẻ thành công rồi chỉ retry phần còn lại, trong khi chưa xác định transaction đã rollback hay commit.

| Trạng thái đã xác định | Hướng xử lý có thể cân nhắc |
| --- | --- |
| Chưa commit, rollback toàn bộ thành công | Retry một đơn vị công việc mới theo chính sách lỗi phù hợp |
| Một số lô đã commit có checkpoint tin cậy | Tiếp tục từ ranh giới đã ghi nhận |
| Commit có kết quả chưa xác định | Đối chiếu dữ liệu bằng khóa yêu cầu hoặc cơ chế idempotency |
| Lỗi dữ liệu vĩnh viễn | Sửa hoặc loại theo hợp đồng, không retry vô hạn |
| Lỗi đồng thời hoặc tài nguyên tạm thời | Có thể retry có giới hạn trong transaction mới nếu hợp đồng cho phép |

Không dùng object đã được gán ID như bằng chứng hàng đã commit. Rollback DB không tự xóa ID hoặc khôi phục trạng thái object Java.

Việc retry cần có đầu vào ổn định, khóa nghiệp vụ thích hợp và ranh giới transaction mới. Một transaction đã lỗi không phải nền tảng tốt để tiếp tục gửi thêm statement rồi hy vọng nó tự phục hồi.

## 11. Nếu cần tìm dòng dữ liệu lỗi

Batch có thể không xác định một dòng input duy nhất, đặc biệt khi driver viết lại câu lệnh hoặc chỉ có kết quả chưa đầy đủ.

Một số chiến lược có thể dùng sau khi chọn rõ hợp đồng:

- Kiểm tra trước các lỗi hình thức và ràng buộc có thể xác minh mà không tranh chấp dữ liệu hiện tại.
- Giữ manifest input gồm import ID, chunk ID, số dòng nguồn và khóa nghiệp vụ.
- Đưa dữ liệu vào vùng staging rồi xác thực hoặc áp dụng theo giai đoạn phù hợp.
- Sau rollback, thử một nhóm nhỏ hơn trong transaction mới để cô lập lỗi dữ liệu khi hợp đồng cho phép.

Kiểm tra trước không thay thế ràng buộc DB vì dữ liệu có thể thay đổi đồng thời. Cô lập bằng chia nhỏ cũng không miễn phí: nó có thể đổi thứ tự, ranh giới commit và tương tác giữa các dòng.

Nếu chia đôi một nhóm lỗi rồi commit các nửa hợp lệ, hệ thống đang chuyển sang hợp đồng chấp nhận thành công từng phần. Phải diễn đạt rõ điều đó, không mô tả nó như retry giữ nguyên atomicity toàn bộ file.

Chỉ áp dụng cách cô lập lỗi cho loại lỗi đã phân loại phù hợp. Một lỗi kết nối tạm thời không chứng minh dữ liệu ở một dòng cụ thể là sai.

## 12. Savepoint không phải rollback tự động một nhóm BatchResult

JDBC có savepoint trong các môi trường hỗ trợ, nhưng hàng chờ batch và transaction savepoint không tự là cùng một cấu trúc.

Nếu đặt savepoint khi vẫn còn statement đang chờ, sau đó flush và rollback một phần, phải hiểu chính xác phần nào đã được thực thi trước hoặc sau savepoint. Local cache, parameter objects và trạng thái executor cũng cần được phối hợp.

`SqlSession.rollback()` thông thường rollback transaction hiện tại theo hợp đồng, không tự chọn savepoint theo lô flush gần nhất. Không thêm các lời gọi savepoint raw JDBC như một cách sửa nhanh mà chưa kiểm thử toàn bộ vòng đời.

Nếu nghiệp vụ chỉ cho phép toàn bộ đơn vị công việc cùng thành công, savepoint không phải lý do để giữ phần đầu sau lỗi. Nếu cần partial success, thiết kế ranh giới và thông tin phục hồi rõ ràng thường dễ đánh giá hơn một chuỗi trạng thái ẩn trong session.

## 13. Xử lý lỗi với MyBatis-Spring

Trong Spring, batch mapper hoặc template tham gia transaction do transaction manager quản lý. Khi flush lỗi, cần truyền thất bại hoặc đánh dấu rollback theo cơ chế được hỗ trợ.

Không tự gọi commit hoặc rollback trên `SqlSessionTemplate`. Những API quản lý thủ công đó không có cùng hợp đồng với raw session.

Một phương thức `@Transactional` bắt lỗi rồi trả một trạng thái “thành công một phần” có thể tạo ra các kết quả không như dự tính:

- Transaction vẫn có thể rollback-only và bị từ chối tại ranh giới ngoài.
- Nếu lỗi đã bị bỏ qua mà transaction không bị đánh dấu theo cách mong đợi, code có thể cố hoàn thành một đơn vị công việc không còn hợp lệ.
- Caller có thể nhận báo cáo không khớp với dữ liệu thật được commit.

Đặt chính sách rollback và trạng thái phản hồi tại đúng ranh giới. Nếu dùng checked exception, cấu hình quy tắc rollback tương ứng thay vì mặc định mọi loại lỗi đều được xử lý như RuntimeException.

Các transaction độc lập hoặc propagation khác nhau cũng làm phạm vi rollback thay đổi. Một bước đã commit trong transaction khác không bị hủy chỉ vì outer service thất bại.

## 14. Chẩn đoán cần giữ đủ bối cảnh mà không đánh đồng với kết quả commit

Một bản ghi chẩn đoán hữu ích có thể gồm:

| Trường | Mục đích |
| --- | --- |
| Import ID và chunk ID | Xác định đơn vị công việc |
| Dải số dòng nguồn | Liên hệ với input gốc |
| Mapped statement ID | Xác định thao tác MyBatis |
| SQLState và mã driver | Phân loại nguyên nhân theo môi trường |
| Số nhóm hoàn tất trước nhóm lỗi | Hiểu tiến độ thực thi trước thất bại |
| Update counts nhận được | Lưu bằng chứng thực thi với các trạng thái đặc biệt |
| Commit đã được yêu cầu chưa | Phân biệt lỗi trước commit với tình huống cần đối chiếu |
| Kết quả rollback hoặc trạng thái chưa xác định | Hướng dẫn recovery tiếp theo |

Không log “500 dòng đã lưu” chỉ vì 500 dòng đã flush. Có thể ghi “500 thao tác đã thực thi, transaction chưa commit” nếu đó là trạng thái thực tế.

Giữ nguyên exception gốc và thêm thông tin rollback thất bại mà không che nguyên nhân. Nếu transaction không thể được xác định chắc chắn sau lỗi kết nối, dùng trạng thái chưa xác định thay vì tự gán thành công hoặc thất bại tuyệt đối.

## 15. Kiểm thử lỗi ở sau một lần flush thành công

Một ca kiểm thử quan trọng:

1. Chuẩn bị 500 email hợp lệ, không trùng.
2. Flush nhóm đầu trong một transaction chưa commit.
3. Ở nhóm tiếp theo, gửi một email đã tồn tại để gây unique violation.
4. Rollback transaction sau lỗi.
5. Quan sát từ transaction phù hợp để xác nhận không có hàng mới của nhóm đầu được giữ lại.

Sau đó thử riêng hợp đồng commit từng lô và xác nhận nhóm đã commit vẫn tồn tại khi lô sau lỗi. Hai kết quả này chứng minh phạm vi rollback khác nhau.

Các trường hợp bổ sung:

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Lỗi ngay nhóm đầu | Không công bố thành công từ giá trị mapper trả ngay |
| Nhóm trước thành công, nhóm sau lỗi | Counts thành công không bị coi là commit |
| Driver có SUCCESS_NO_INFO | Chính sách xử lý không tự biến nó thành số 1 |
| Có nhiều mapped statement trong flush | Tương quan nhóm và input không bị lẫn |
| Lỗi rollback | Exception gốc vẫn được giữ, tài nguyên được kết thúc phù hợp |
| Commit lỗi kết nối | Recovery dùng đối chiếu/idempotency khi kết quả chưa xác định |
| Retry | Không tạo bản ghi hoặc hiệu ứng lặp ngoài hợp đồng |
| Spring | Đường gọi qua proxy và transaction manager thật có rollback đúng |

Không chỉ mock mapper ném exception nếu mục tiêu là chứng minh JDBC rollback. Cần kiểm thử trên cơ sở dữ liệu và driver phù hợp, đồng thời chú ý transaction mà test framework tự tạo có thể che ranh giới ứng dụng.

## 16. Những điểm cần nhớ

Batch thất bại một phần là thông tin về quá trình thực thi hoặc khả năng quan sát kết quả. Nó không tự đồng nghĩa dữ liệu đã commit một phần. Rollback bao phủ transaction hiện tại, gồm cả những lô đã flush nhưng chưa commit trong phạm vi hợp lệ.

Chọn atomicity toàn bộ hoặc theo lô trước khi viết recovery. Giữ manifest input, đọc exception và update counts đúng nghĩa, rollback rõ ràng và chỉ retry sau khi đã xác định trạng thái transaction cùng hợp đồng idempotency cần thiết.