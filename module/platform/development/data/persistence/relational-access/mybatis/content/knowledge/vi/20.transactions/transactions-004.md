# Phân biệt flushStatements với commit giao dịch

`flushStatements()` và `commit()` giải quyết hai việc khác nhau. Với batch executor, flush gửi các statement đang chờ tới JDBC để thực thi và nhận kết quả. Commit hoàn thành giao dịch theo transaction manager đang sử dụng.

Một statement đã thực thi trong cơ sở dữ liệu chưa nhất thiết đã được commit. Nếu nó nằm trong một JDBC transaction không auto-commit, ứng dụng vẫn có thể rollback sau khi flush. Ngược lại, commit trên session batch thường phải thực thi các statement còn chờ trước khi hoàn thành giao dịch.

Bài học chủ yếu xét MyBatis thuần với `JdbcTransactionFactory` và `autoCommit = false`. Khi dùng Spring hoặc coordinator khác, bên có quyền commit thay đổi, nhưng sự khác biệt giữa thực thi batch và hoàn thành transaction vẫn còn.

## 1. Ba trạng thái cần phân biệt

```mermaid
flowchart LR
    A[Mapper call xếp statement vào batch] --> B[flushStatements]
    B --> C[Statement đã thực thi trong transaction]
    C --> D[commit]
    D --> E[Thay đổi đã commit]
    C --> F[rollback]
    F --> G[Thay đổi chưa commit bị hủy]
```

| Trạng thái | Điều đã xảy ra | Điều chưa thể kết luận |
| --- | --- | --- |
| Đã xếp batch | MyBatis/JDBC đang giữ thao tác chờ | DB đã thực thi hoặc ràng buộc đã được kiểm tra đầy đủ |
| Đã flush | Batch đang chờ đã được yêu cầu thực thi và có kết quả hoặc lỗi | Giao dịch đã commit |
| Đã commit thành công theo giao thức đang dùng | Đơn vị transaction đã được hoàn thành | Các cache hoặc hệ thống ngoài DB tự động đồng bộ mọi trạng thái |

Nếu có lỗi kết nối tại thời điểm commit, caller còn có thể gặp tình huống chưa xác định được kết quả phía server. Vì vậy, không biến một exception commit thành bằng chứng chắc chắn rằng mọi thay đổi chưa được lưu.

## 2. Executor type quyết định có batch đang chờ hay không

| Executor | Cách thực thi DML thông thường | Vai trò của flushStatements |
| --- | --- | --- |
| SIMPLE | Statement được thực thi khi gọi thao tác | Thường không có hàng chờ batch để trả kết quả |
| REUSE | Tái sử dụng JDBC statement phù hợp nhưng vẫn thực thi thao tác theo cơ chế tương ứng | Không phải chế độ gom batch chỉ vì có reuse |
| BATCH | Có thể gom statement để thực thi theo batch | Chủ động thực thi batch đang chờ và trả BatchResult |

Mở phiên batch trong MyBatis JDBC thuần:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    // Xếp statement, flush và commit theo thiết kế.
}
```

`ExecutorType` và `SqlSession` thuộc `org.apache.ibatis.session`.

Chọn BATCH không tự bật auto-commit. Tắt auto-commit cũng không tự tạo batch. Đây là hai lựa chọn độc lập: một lựa chọn về cách gửi thao tác, một lựa chọn về ranh giới giao dịch.

## 3. Hợp đồng của flushStatements

Chữ ký:

```java
List<BatchResult> flushStatements();
```

`BatchResult` thuộc `org.apache.ibatis.executor`.

Với batch đang chờ, lời gọi này có thể:

- Thực thi các nhóm statement đã được tích lũy.
- Nhận update counts từ driver.
- Gán generated keys cho các object tham số khi cấu hình và driver hỗ trợ.
- Phát hiện lỗi như vi phạm unique constraint hoặc lỗi JDBC khác.
- Giải phóng phần tài nguyên batch đã được xử lý theo cơ chế executor.

Nó không phải một lệnh commit. Các thay đổi vừa thực thi vẫn chịu giao dịch hiện tại nếu connection đang không auto-commit.

Nếu không có batch chờ, danh sách kết quả có thể rỗng. Điều đó không chứng minh transaction không có thay đổi: các statement có thể đã được thực thi trước đó bằng SIMPLE, hoặc đã được flush ở một thời điểm khác.

## 4. Giá trị trả ngay từ mapper không phải kết quả batch cuối cùng

Ví dụ:

```java
int result = mapper.insert(account);
```

Với SIMPLE, `result` thường là số hàng tác động. Với BATCH, nó có thể là một giá trị nội bộ thể hiện thao tác được xếp batch, chưa phải số hàng mà DB đã xử lý thành công.

Không dùng logic sau cho batch:

```java
if (mapper.insert(account) != 1) {
    throw new IllegalStateException("Insert failed");
}
```

Kết quả cần được xem sau khi batch được thực thi:

```java
List<BatchResult> results = session.flushStatements();
for (BatchResult result : results) {
    int[] updateCounts = result.getUpdateCounts();
    // Diễn giải theo hợp đồng JDBC và nghiệp vụ.
}
```

Một `BatchResult` có thể đại diện một nhóm thực thi với nhiều object tham số, không nhất thiết tương ứng đúng một hàng hoặc một mapper call đơn lẻ.

## 5. Đọc update counts theo quy tắc JDBC

Các phần tử trong update counts không phải luôn là số không âm:

| Giá trị | Ý nghĩa cần xử lý |
| --- | --- |
| Số không âm | Số hàng driver báo cho thao tác tương ứng |
| `Statement.SUCCESS_NO_INFO` | Thao tác thành công nhưng driver không cung cấp số đếm cụ thể |
| `Statement.EXECUTE_FAILED` | Mã thể hiện thao tác thất bại trong cơ chế batch tương ứng |

`Statement` thuộc `java.sql`. Khi batch thất bại, driver còn có thể ném exception và cung cấp kết quả từng phần; không mặc định luôn nhận một mảng đầy đủ có một phần tử cho mọi thao tác đã xếp.

Một chính sách kiểm tra minh họa cho INSERT một hàng, trong đó ứng dụng chấp nhận thành công không có số đếm:

```java
private static void verifyInsertResults(List<BatchResult> results) {
    for (BatchResult result : results) {
        for (int count : result.getUpdateCounts()) {
            if (count != 1 && count != Statement.SUCCESS_NO_INFO) {
                throw new IllegalStateException(
                        "Unexpected batch insert result: " + count);
            }
        }
    }
}
```

Đây là chính sách của ví dụ, không phải một bộ kiểm tra chung cho mọi DML. UPDATE nhiều hàng hoặc INSERT có quy tắc bỏ qua xung đột có hợp đồng khác. Nếu nghiệp vụ bắt buộc biết số hàng chính xác, không thể coi `SUCCESS_NO_INFO` là bằng chứng số hàng bằng 1.

Khi driver đã ném exception tại execute batch, đường catch phải xử lý thất bại và giao dịch; không chỉ duyệt những kết quả đã nhận rồi coi phần trước là đã commit.

## 6. Ví dụ flush từng lô, commit một lần

Giả sử bảng `app_account` có khóa `id` do DB sinh và cột `email` duy nhất. Mapper:

```java
public interface AccountBatchMapper {
    @Insert("INSERT INTO app_account (email) VALUES (#{email})")
    @Options(useGeneratedKeys = true, keyProperty = "id", keyColumn = "id")
    int insert(NewAccount account);
}
```

Command:

```java
public class NewAccount {
    private Long id;
    private final String email;

    public NewAccount(String email) {
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }
}
```

Các annotation thuộc `org.apache.ibatis.annotations`. Mapper được đăng ký trong factory có cấu hình JDBC transaction.

Đơn vị import:

```java
public void importAccounts(List<NewAccount> accounts) {
    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.BATCH, false)) {
        try {
            AccountBatchMapper mapper = session.getMapper(AccountBatchMapper.class);
            int pending = 0;

            for (NewAccount account : accounts) {
                mapper.insert(account);
                pending++;
                if (pending == 500) {
                    verifyInsertResults(session.flushStatements());
                    pending = 0;
                }
            }

            if (pending > 0) {
                verifyInsertResults(session.flushStatements());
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

Các import còn lại là `java.util.List`, `java.sql.Statement`, `org.apache.ibatis.executor.BatchResult`, `org.apache.ibatis.session.SqlSession` và `ExecutorType`.

Ví dụ có nhiều lần flush nhưng chỉ một điểm commit. Nếu lô cuối lỗi trước commit và rollback được thực hiện trong transaction hợp lệ, những lô đã flush trước đó vẫn thuộc phần thay đổi chưa commit cần được hủy.

Mốc 500 chỉ là ví dụ, không phải kích thước tối ưu cho mọi driver. Cần chọn theo loại statement, lượng tham số, bộ nhớ và hành vi DB thực tế.

## 7. Flush giúp giới hạn hàng chờ, không giải phóng toàn bộ transaction

Flush theo lô có thể giảm số object tham số và statement đang được executor giữ để chờ thực thi. Tuy nhiên:

- Transaction vẫn đang mở cho tới commit hoặc rollback.
- Khóa ghi và tài nguyên DB có thể tiếp tục được giữ.
- Dữ liệu undo, log và các chi phí transaction có thể tiếp tục tăng.
- Một list đầu vào đã nạp toàn bộ vẫn chiếm bộ nhớ dù batch nội bộ đã được flush.

Vì vậy, “flush mỗi 500” không đồng nghĩa “bộ nhớ và khóa luôn chỉ tương đương 500 hàng”. Cần quan sát cả phía ứng dụng và phía cơ sở dữ liệu.

Nếu phải giữ atomicity cho toàn bộ công việc, chấp nhận một transaction dài có thể là một đánh đổi cần đánh giá. Nếu chia commit để rút ngắn transaction, hợp đồng nghiệp vụ cũng thay đổi.

## 8. Commit từng lô là một ranh giới khác

So sánh:

```text
Phương án A
  xếp lô 1 -> flush
  xếp lô 2 -> flush
  xếp lô 3 -> flush
  commit tất cả

Phương án B
  xếp lô 1 -> flush -> commit
  xếp lô 2 -> flush -> commit
  xếp lô 3 -> lỗi
```

Trong phương án A, các lô trước vẫn chưa commit tại thời điểm lô 3 đang chạy. Trong phương án B, rollback lô 3 không thể hoàn tác các lô 1 và 2 đã commit.

Commit theo lô có thể phù hợp với import lớn khi ứng dụng có checkpoint, phát hiện dữ liệu đã xử lý và cơ chế tiếp tục. Nó không phù hợp nếu hợp đồng yêu cầu toàn bộ file phải được áp dụng hoặc bị hủy cùng nhau mà không có thiết kế bổ sung.

Đừng thay `flushStatements()` bằng `commit()` chỉ để giảm bộ nhớ rồi mặc định tính atomicity không đổi.

## 9. Commit có thể tự flush phần batch còn chờ

Trong MyBatis JDBC thông thường, đường commit của executor xử lý các statement còn chờ trước khi hoàn thành giao dịch khi cần. Vì vậy, batch có thể được thực thi ngay tại:

```java
session.commit();
```

Điều đó giải thích vì sao một vòng lặp mapper call không báo lỗi, nhưng commit lại ném exception ràng buộc.

Gọi flush chủ động trước commit có lợi khi cần:

- Phát hiện lỗi sớm ở ranh giới lô.
- Đọc `BatchResult` và kiểm tra update counts.
- Nhận generated keys trước các bước tiếp theo theo hợp đồng được driver hỗ trợ.
- Giới hạn lượng thao tác còn xếp hàng.

Nếu chỉ để commit tự flush, caller không nhận danh sách BatchResult trực tiếp từ giá trị trả về của `commit()`. Chọn cách nào phải dựa vào điều cần quan sát, không chỉ số dòng code.

## 10. Một số truy vấn có thể khiến batch được flush

Batch executor cần bảo đảm các thao tác đang chờ được xử lý trước một truy vấn JDBC thích hợp để duy trì thứ tự công việc. Vì vậy, một SELECT thực sự được batch executor gửi tới DB có thể làm flush batch trước khi đọc.

```java
mapper.insert(account);
mapper.findById(someId);
```

Không dùng SELECT như một cách thay thế mơ hồ cho `flushStatements()`. Kết quả cache hoặc đường thực thi khác có thể ảnh hưởng việc truy vấn có thật sự đi qua JDBC hay không, và caller không nhận được BatchResult một cách rõ ràng từ ý định flush.

Cũng không kết luận rằng `clearCache()` flush batch chỉ vì sau đó có một SELECT làm các câu ghi xuất hiện trong log. Clear local cache và thực thi batch là hai thao tác riêng.

## 11. Thứ tự, nhóm statement và generated keys

Batch executor có thể nhóm những thao tác liên tiếp có cùng mapped statement và SQL phù hợp. Nó không tự sắp xếp lại toàn bộ công việc thành một nhóm duy nhất theo loại bảng.

SQL động tạo nhiều hình dạng UPDATE hoặc INSERT khác nhau có thể làm xuất hiện nhiều nhóm BatchResult. Một batch có nhiều nhóm không đồng nghĩa có nhiều commit.

Với generated keys:

- ID có thể chưa được gán ngay sau mapper call.
- Khóa thường chỉ có thể được lấy khi phần batch tương ứng đã thực thi và driver trả keys.
- ID được gán sau flush vẫn chưa chứng minh transaction đã commit.
- Nếu rollback, object Java có thể tiếp tục giữ ID đã nhận.

Không suy ra thứ tự hoặc số lượng generated keys cho mọi driver. Cần kiểm thử việc gán đúng từng object, đặc biệt khi dùng INSERT nhiều hàng hoặc các cơ chế đặc thù của DB.

## 12. Rollback xử lý cả phần đã flush và phần còn chờ theo hai cách

Trong transaction JDBC không auto-commit, hai loại công việc có thể cùng tồn tại:

```text
lô A: đã flush, đang là thay đổi chưa commit trong DB
lô B: vẫn còn xếp trong executor/JDBC batch
```

Khi rollback theo cơ chế đúng:

- Phần A được yêu cầu rollback ở DB.
- Phần B cần được loại bỏ, không phải thực thi thêm chỉ để rollback.

Đây là lý do rollback không đồng nghĩa gọi flush thông thường rồi mới xử lý kết quả. Executor có đường xử lý riêng cho việc kết thúc thất bại.

Nếu một nhóm batch đã thực thi thành công nhưng nhóm sau lỗi, thành công của nhóm trước mới là thành công thực thi, chưa phải thành công commit. Với local transaction hợp lệ, ứng dụng thường rollback cả đơn vị công việc thay vì cố suy ra một phần đã hoàn tất từ update counts.

Nếu connection đang auto-commit hoặc có thành phần đã commit trước, khả năng rollback tất cả không còn như giả định trên. Phải xác định trạng thái transaction trước khi diễn giải lỗi batch.

## 13. Gọi flush qua Mapper hoặc trong ứng dụng Spring

MyBatis có annotation `@Flush` để khai báo một phương thức mapper làm điểm flush:

```java
@Flush
List<BatchResult> flush();
```

`@Flush` thuộc `org.apache.ibatis.annotations`. Phương thức này không cần SQL riêng; nó chuyển tới thao tác flush của session. Tên `flush` không có nghĩa commit.

Trong MyBatis-Spring, có thể cấu hình template hoặc mapper với executor BATCH và sử dụng transaction do Spring quản lý. Khi cần flush chủ động, có thể dùng API được hỗ trợ tương ứng, nhưng không gọi `commit()` hoặc `rollback()` thủ công trên `SqlSessionTemplate`.

Nếu dùng batch template, phải giữ executor type nhất quán trong phạm vi session/transaction gắn với factory. Tạo thêm một template không tự cho phép đổi executor type tùy tiện giữa cùng transaction.

`@Transactional` bao quanh nhiều lần flush vẫn có thể là một giao dịch duy nhất nếu cấu hình và đường gọi đúng. Ngược lại, nhiều phương thức được thực thi trong các transaction độc lập không tự trở thành atomic chỉ vì cùng dùng một batch mapper.

## 14. Kiểm thử sự khác biệt bằng một lỗi sau lần flush đầu

Một ca kiểm thử có giá trị:

1. Chuẩn bị các email duy nhất cho lô 500 tài khoản đầu.
2. Flush lô đầu nhưng chưa commit.
3. Ở lô tiếp theo, tạo một INSERT vi phạm unique constraint.
4. Khi flush thất bại, rollback đơn vị công việc.
5. Dùng một transaction quan sát phù hợp để xác nhận 500 hàng đầu không được giữ lại.

Sau đó có thể kiểm tra riêng phương án commit từng lô và xác nhận 500 hàng đầu vẫn tồn tại khi lô sau lỗi. Hai kết quả khác nhau thể hiện ranh giới transaction đã thay đổi.

Các kiểm thử bổ sung:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Flush không có batch chờ | Kết quả phù hợp, không suy ra đã commit |
| Flush rồi rollback | Dữ liệu đã thực thi nhưng chưa commit bị hủy |
| Commit không flush tường minh | Batch còn chờ được xử lý và lỗi có thể xuất hiện ở commit |
| Generated keys sau flush | Khóa gán đúng object nhưng rollback vẫn không lưu hàng |
| Driver trả SUCCESS_NO_INFO | Chính sách nghiệp vụ không giả định số đếm bằng 1 |
| Nhiều hình dạng SQL | Có thể có nhiều BatchResult trong một transaction |
| SELECT xen giữa | Không làm mất nhận thức về thời điểm batch thực thi |
| Spring quản lý | Flush và ranh giới commit của service phối hợp đúng |

Khi quan sát từ connection khác, chọn isolation phù hợp với mục tiêu kiểm tra. Không dùng khả năng đọc bẩn làm bằng chứng rằng một lô đã commit chỉ vì nó nhìn thấy thay đổi chưa hoàn thành.

## 15. Những điểm cần nhớ

Flush là ranh giới thực thi batch; commit là ranh giới hoàn thành giao dịch. Có thể flush nhiều lần rồi commit một lần, và các thay đổi đã flush vẫn rollback được trong một transaction không auto-commit hợp lệ.

Đọc kết quả batch sau thời điểm thực thi, xử lý các mã JDBC đúng nghĩa và không xem generated key là bằng chứng commit. Khi thay đổi từ flush theo lô sang commit theo lô, hãy coi đó là thay đổi hợp đồng atomicity và kiểm thử toàn bộ đường thất bại tương ứng.