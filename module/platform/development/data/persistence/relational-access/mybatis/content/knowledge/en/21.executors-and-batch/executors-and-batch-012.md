# Phân biệt gửi lô thành công với giao dịch đã commit

Một lần `flushStatements()` thành công cho biết các lệnh đang chờ đã được đưa tới JDBC và được driver thực thi theo kết quả trả về. Trong một transaction không auto commit, điều đó chưa có nghĩa dữ liệu đã được xác nhận. Các thay đổi vẫn có thể bị rollback hoặc gặp lỗi ở bước commit.

Vì vậy, ứng dụng cần phân biệt ít nhất ba mốc: đã thêm lệnh vào batch, đã thực thi batch và đã xác nhận transaction. Việc báo tiến độ, phát sự kiện hoặc thử lại sau lỗi phải dựa vào đúng mốc.

## 1. Các mốc của một lô ghi

```text
Mapper call
    -> Bind tham số và addBatch
    -> flushStatements / executeBatch
    -> Kiểm tra kết quả thực thi
    -> commit
    -> Caller nhận xác nhận thành công
```

| Mốc | Có thể kết luận điều gì? | Chưa thể kết luận điều gì? |
| --- | --- | --- |
| Thêm vào batch | Executor đã nhận lệnh theo luồng hiện tại | SQL chắc chắn đã thực thi |
| Flush thành công | Các lệnh của lần flush đã được thực thi theo thông tin driver | Transaction đã commit |
| Kiểm tra `BatchResult` | Có thêm bằng chứng số dòng/trạng thái thực thi | Mọi điều kiện còn lại ở commit đều chắc chắn thành công |
| Commit trả bình thường | Client đã nhận kết quả thành công của bước xác nhận transaction | Mọi cache/replica/caller khác đã ngay lập tức quan sát cùng dữ liệu |
| Lỗi ở ranh giới commit | Có sự cố cần phân loại | Giao dịch chắc chắn chưa từng commit |

Trong bài, “flush thành công” được dùng theo nghĩa lời gọi thực thi batch đã hoàn tất thành công, không chỉ là ứng dụng đã gửi được một số byte trên mạng.

## 2. Ví dụ: đã flush nhưng vẫn rollback được

Giả sử giá sản phẩm ban đầu là 100000:

```text
Mở session BATCH, auto-commit false
    -> Thêm update giá thành 120000
    -> Flush thành công
    -> Cùng transaction đọc lại thấy 120000
    -> Nghiệp vụ tiếp theo thất bại
    -> Rollback

Một transaction mới đọc lại:
    -> Giá đã lưu vẫn là 100000
```

Không có mâu thuẫn: giao dịch có thể đọc các thay đổi chưa commit của chính nó, nhưng rollback vẫn hủy phần việc đó theo khả năng transaction của cơ sở dữ liệu.

Nếu nhìn log “đã flush 1000 lệnh” rồi thông báo “đã lưu thành công 1000 cập nhật”, ứng dụng đang gộp hai mốc khác nhau. Một lỗi ở cuối transaction có thể làm toàn bộ phần vừa báo thành công bị hủy.

Ví dụ giả định bảng và engine hỗ trợ giao dịch, các lệnh thuộc cùng connection/transaction và chưa có commit xen giữa.

## 3. Auto-commit thay đổi cách diễn giải

| Chế độ | Sau flush thành công |
| --- | --- |
| Auto-commit false | Các thay đổi đã thực thi vẫn chờ quyết định transaction |
| Auto-commit true | Statement có thể được xác nhận theo ranh giới tự động của JDBC/driver; không có lời hứa cả batch là một transaction nguyên tử |
| Giao dịch do framework quản lý | Cần chờ ranh giới transaction manager hoàn tất theo cấu hình |

Không suy luận rằng auto-commit true là cách đơn giản để làm cả lô nguyên tử. Nếu một phần đã được xác nhận còn phần khác lỗi, rollback về sau không hủy được phần đã commit.

Với MyBatis trực tiếp và một đơn vị công việc cần nguyên tử, thường cần chọn auto-commit false rồi commit có chủ đích. Với Spring, dùng transaction manager và mapper được tích hợp đúng, không tự mở session auto commit riêng cho một phần thao tác.

## 4. Mapper và mô hình minh họa

Ví dụ dùng Java 17:

```java
package example.model;

import java.math.BigDecimal;
import java.util.Objects;

public record PriceChange(long productId, BigDecimal price) {
    public PriceChange {
        Objects.requireNonNull(price, "price is required");
        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
    }
}
```

Mapper:

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface ProductBatchMapper {

    @Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
    void updatePrice(@Param("id") long id, @Param("price") BigDecimal price);
}
```

`void` ở method ghi thể hiện rằng caller không nhận số dòng cuối cùng ngay tại lần thêm lệnh vào batch. Nếu dùng `int`, không được coi sentinel của BatchExecutor là số dòng đã cập nhật.

## 5. Tách điểm flush và điểm commit trong mã

```java
package example.service;

import example.model.PriceChange;
import example.persistence.ProductBatchMapper;
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class BatchPriceService {
    private final SqlSessionFactory factory;

    public BatchPriceService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void executeAndCommit(List<PriceChange> changes) {
        try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
            try {
                ProductBatchMapper mapper =
                        session.getMapper(ProductBatchMapper.class);

                for (PriceChange change : changes) {
                    mapper.updatePrice(change.productId(), change.price());
                }

                List<BatchResult> executed = session.flushStatements();
                verifyExecution(executed);
                // Tới đây: đã thực thi, chưa phải xác nhận commit.

                session.commit();
                // Chỉ tới đây mới nhận được commit trả bình thường.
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

    private static void verifyExecution(List<BatchResult> results) {
        for (BatchResult result : results) {
            for (int count : result.getUpdateCounts()) {
                if (count < 0 && count != Statement.SUCCESS_NO_INFO) {
                    throw new IllegalStateException("A batch command failed");
                }
            }
        }
    }
}
```

Ví dụ giả định mapper đã đăng ký, dùng transaction JDBC phù hợp và danh sách có kích thước được ứng dụng kiểm soát. Với dữ liệu lớn, có thể flush nhiều lần theo lô rồi vẫn commit một lần ở cuối.

`verifyExecution` chỉ kiểm tra trạng thái thực thi và chấp nhận thành công không có số dòng cụ thể. Nó không yêu cầu mọi update tác động đúng một dòng; nếu đó là điều kiện nghiệp vụ, phải bổ sung chính sách xác minh và xử lý giới hạn thông tin của driver.

Helper bảo toàn lỗi rollback bằng `addSuppressed`. Việc thử rollback sau lỗi không phải bằng chứng rằng một commit đã xảy ra trước đó có thể bị hoàn tác; lỗi tại ranh giới commit còn cần được phân loại riêng.

## 6. BatchResult chứng minh việc thực thi, không chứng minh commit

`BatchResult` chứa thông tin của các nhóm statement đã được flush, bao gồm SQL, tham số và update counts khi driver cung cấp.

| Kết quả JDBC | Cách diễn giải |
| --- | --- |
| Số không âm | Số dòng mà driver báo theo quy tắc của nó |
| `Statement.SUCCESS_NO_INFO` | Lệnh thành công nhưng không có số dòng chính xác |
| `Statement.EXECUTE_FAILED` | Trạng thái thất bại trong thông tin batch phù hợp |

Không cộng mọi giá trị trong update counts như số dòng bình thường. Không dùng độ dài mảng như bằng chứng tất cả bản ghi nghiệp vụ đều tồn tại đúng theo yêu cầu.

Ngay cả khi mỗi update count là `1`, transaction vẫn có thể chưa commit. Một ràng buộc trì hoãn, xung đột hoặc lỗi tại giai đoạn xác nhận có thể làm kết quả transaction khác với điều ứng dụng suy ra chỉ từ execute batch.

Khi driver không cho số dòng chính xác, cần quyết định có chấp nhận mức bằng chứng đó không. Một yêu cầu “mọi mã đầu vào phải khớp một dòng” không tự được đáp ứng chỉ vì driver báo execute thành công.

## 7. Commit có thể tự flush phần còn chờ

Nếu không gọi flush tường minh, `session.commit()` cần xử lý batch đang chờ trước khi xác nhận transaction.

```text
commit()
    -> Thực thi batch còn chờ
    -> Kết thúc transaction
```

Vì vậy, lỗi phát sinh tại dòng `commit()` có thể là lỗi statement trong batch, chưa phải lỗi của chính việc gửi COMMIT xuống cơ sở dữ liệu.

Tách một điểm flush tường minh có ích khi cần kiểm tra kết quả và quan sát giai đoạn thất bại. Tuy vậy, nó không làm commit tương lai trở thành chắc chắn thành công.

Một query thực sự đi xuống BatchExecutor cũng có thể flush trước khi đọc. Kết quả flush ngầm đó không được SELECT trả lại dưới dạng `BatchResult`; nếu cần kiểm tra counts, nên có điểm flush tường minh phù hợp. Query được đáp ứng từ cache cần được xem xét riêng, không phải một cam kết rằng batch đã chạy.

## 8. Nhiều lần flush vẫn có thể cùng rollback

```text
Lô 1 -> Flush thành công
Lô 2 -> Flush thành công
Lô 3 -> Lỗi
Rollback transaction
```

Nếu chưa commit giữa các lô và các thay đổi cùng nằm trong một transaction hỗ trợ rollback, lô 1 và lô 2 cũng bị hủy cùng phần chưa commit.

So sánh với:

```text
Lô 1 -> Flush -> Commit
Lô 2 -> Flush -> Commit
Lô 3 -> Lỗi -> Rollback
```

Ở luồng thứ hai, rollback lô 3 không hủy hai lô đã commit. Chia commit là một thay đổi hợp đồng hoàn tất từng phần, không chỉ là một kỹ thuật tiết kiệm bộ nhớ batch.

Flush giúp giảm trạng thái đang chờ ở executor, nhưng các khóa hoặc tài nguyên transaction tại database có thể còn được giữ tới commit/rollback. Không dùng số lần flush để suy ra thời gian giữ transaction đã ngắn.

## 9. Dữ liệu đọc lại trước commit không phải bằng chứng lưu bền vững

Sau flush, một SELECT trên cùng transaction có thể thấy giá mới. Một object đã được đọc lại hoặc một generated key đã được gán cũng có thể tồn tại trong bộ nhớ ứng dụng trước commit.

Những điều đó cho biết một bước trong pipeline đã hoàn tất:

```text
Generated key đã có
    -> Cơ chế thực thi/khóa đã cung cấp giá trị.

Cùng transaction đọc được dòng mới
    -> Transaction quan sát được thay đổi của mình.
```

Chúng không thay xác nhận commit. Nếu sau đó rollback, object trong Java có thể vẫn giữ khóa hoặc giá trị mô tả trạng thái đã bị hủy ở database.

Khi kiểm tra dữ liệu đã commit, dùng phạm vi đọc phù hợp từ một session/transaction khác. Đồng thời kiểm soát cache, snapshot và nguồn dữ liệu đọc; một replica cũ hoặc một transaction giữ snapshot cũ có thể chưa thấy commit mới dù transaction ghi đã thành công.

## 10. Báo tiến độ bằng đúng tên mốc

Với một tác vụ import, nên tách các chỉ số:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Đã nhận/chuẩn bị lệnh | Input đã được chấp nhận và chuẩn bị cho xử lý |
| Đã thêm vào batch | Executor đang giữ các thao tác |
| Đã flush/thực thi | Lần thực thi batch đã hoàn tất theo thông tin driver |
| Số dòng biết chính xác | Tổng số dòng từ các count hợp lệ, không trộn với trạng thái không có số cụ thể |
| Đơn vị đã xác nhận commit | Transaction đã được xác nhận thành công theo bằng chứng có được |
| Đơn vị chưa rõ kết quả | Có lỗi ranh giới cần đối chiếu |

Không đổi nhãn “đã flush” thành “đã lưu xong” nếu commit còn ở phía sau. Người dùng hoặc hệ thống giám sát có thể ra quyết định dựa vào nhãn đó.

Nếu cập nhật trạng thái job `COMPLETED` trong cùng transaction với dữ liệu, trạng thái chỉ được commit cùng toàn bộ đơn vị công việc. Nếu ghi tiến độ vào một transaction riêng để quan sát theo thời gian thực, cần giữ tên trạng thái phản ánh đúng rằng dữ liệu nghiệp vụ có thể còn chưa commit.

Một log ở trong bộ nhớ hoặc callback nội bộ không phải marker bền vững để phục hồi sau crash.

## 11. Spring hoàn tất transaction sau thân method

Trong một service `@Transactional`, thân method có thể đã flush và dựng kết quả trả về, nhưng proxy transaction còn phải commit sau đó.

```text
Service body:
    Thêm batch
    Flush
    Kiểm tra kết quả
    Return

Transaction interceptor:
    Commit
    Trả kết quả cho caller hoặc ném lỗi
```

Nếu ghi log “nghiệp vụ đã commit” bên trong thân method ngay sau flush, log đang đi trước quyết định của transaction manager.

Các hành động cần sau commit phải gắn với đúng cơ chế hoàn tất transaction của ứng dụng. Nếu hành động cần bảo đảm được thực hiện dù process gặp sự cố, có thể cần lưu ý định như outbox cùng transaction, thay vì chỉ một callback không bền vững.

Không tự gọi commit/rollback trên session do MyBatis–Spring quản lý để “chốt sớm” một batch. Điều đó phá hợp đồng quản lý transaction hoặc không được thành phần tích hợp cho phép.

## 12. Lỗi lúc commit có thể làm kết quả chưa rõ

Nếu mất kết nối đúng lúc commit, hai khả năng đều có thể phù hợp với lỗi phía client:

- Server chưa commit và transaction không được xác nhận.
- Server đã commit nhưng phản hồi thành công không tới client.

Ngoài truyền thông, lỗi ở một phần xử lý sau quyết định commit của DB cũng cần được phân loại đúng. Một ngoại lệ trên đường hoàn tất không tự đảo ngược dữ liệu đã commit.

Do đó, sau lỗi chưa rõ, không tự gọi toàn bộ batch một lần nữa với định danh mới. Cần đối chiếu trên nguồn dữ liệu có thẩm quyền bằng request/job id ổn định và có cơ chế idempotency phù hợp.

Nếu có một marker kết quả được ghi cùng transaction và chỉ công bố khi toàn bộ công việc hoàn tất, nó có thể hỗ trợ đối chiếu. Không tìm thấy marker ngay trong một lần đọc chưa chắc là đủ bằng chứng rollback nếu transaction cũ còn đang kết thúc hoặc đường đọc dùng replica/cache cũ.

## 13. Rollback không phải thao tác xác nhận gửi lô

Khi lỗi xảy ra:

```text
Phần đã flush nhưng chưa commit
    -> Có thể cần rollback tại DB.

Phần còn chờ trong executor
    -> Bỏ, không cần thực thi thêm.
```

Không flush phần chờ trong catch chỉ vì muốn “gửi hết trước khi đóng”. Nếu nghiệp vụ đã thất bại, thao tác đó có thể chạy thêm SQL không còn được yêu cầu.

Đóng session cũng không là cách yêu cầu commit. Raw session cần ranh giới kết thúc rõ ràng và đóng tài nguyên kể cả trên đường lỗi. Session/connection hỏng sau lỗi truyền thông không nên được tái sử dụng như thể vẫn là một môi trường giao dịch bình thường.

## 14. Kiểm thử từng mốc riêng

Một bộ kiểm thử tích hợp nên có:

| Kịch bản | Bằng chứng cần xác nhận |
| --- | --- |
| Thêm lệnh nhưng chưa flush | Không coi kết quả mapper là số dòng cuối cùng |
| Flush thành công rồi rollback | Dữ liệu chưa commit bị hủy |
| Flush rồi đọc trong cùng transaction | Đọc được thay đổi của mình nhưng vẫn rollback được |
| Nhiều lô flush, lô cuối lỗi | Toàn bộ phần chưa commit rollback theo hợp đồng |
| Flush và commit thành công | Session/transaction khác đọc được trạng thái đã xác nhận với nguồn/caching phù hợp |
| Lỗi trong flush được kích hoạt từ commit | Phân biệt lỗi thực thi statement với lỗi xác nhận transaction |
| Mô phỏng DB đã commit nhưng client nhận lỗi | Retry/đối chiếu không lặp tác động nghiệp vụ |
| Spring service có transaction | Tiến độ và thông báo bám đúng thời điểm proxy hoàn tất |

Kiểm thử chỉ mock `flushStatements()` trả một list thành công chưa chứng minh commit hoặc rollback hoạt động. Kiểm thử chỉ xác nhận mapper được gọi đúng số lần cũng chưa chứng minh driver đã thực thi batch.

Các test dữ liệu nên quan sát từ phạm vi độc lập khi cần xác minh trạng thái đã lưu. Nếu test dùng một transaction ngoài bao quanh toàn bộ, phải hiểu nó có thể thay đổi phạm vi commit của code đang kiểm tra.

## 15. Cách đọc trạng thái của một tác vụ batch

Hãy hỏi lần lượt: lệnh đã vào batch chưa, batch đã thực thi chưa, kết quả đã được kiểm tra chưa, transaction đã được xác nhận chưa và caller đã nhận được xác nhận hay còn cần đối chiếu?

Các câu trả lời có thể khác nhau ở một thời điểm. Giữ chúng tách biệt giúp ứng dụng báo tiến độ đúng, rollback đúng phần chưa commit và phục hồi sau lỗi mà không coi việc gửi lô thành công là bằng chứng toàn bộ nghiệp vụ đã được lưu.