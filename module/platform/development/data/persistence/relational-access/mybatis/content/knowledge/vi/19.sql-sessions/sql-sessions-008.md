# Giới hạn chia sẻ SqlSession độc lập giữa các luồng

Một `SqlSession` được mở trực tiếp từ `SqlSessionFactory` là đối tượng có trạng thái và không an toàn để nhiều luồng dùng chung. Với tác vụ chạy song song, nguyên tắc thực hành là mỗi tác vụ sở hữu session của mình, thực hiện đơn vị công việc rồi đóng session trong chính phạm vi đó.

Có thể chia sẻ một `SqlSessionFactory` đã cấu hình xong để tạo các session. Mapper lấy từ một raw session vẫn gắn với session đó, nên chuyển mapper cho luồng khác không loại bỏ vấn đề chia sẻ session.

## 1. Các đối tượng có phạm vi khác nhau

| Đối tượng | Phạm vi dùng thông thường | Chia sẻ giữa các tác vụ đồng thời |
| --- | --- | --- |
| `SqlSessionFactory` đã khởi tạo | Vòng đời ứng dụng | Có thể tái sử dụng để mở session |
| Raw `SqlSession` từ `openSession` | Một đơn vị công việc | Không dùng chung |
| Mapper từ `rawSession.getMapper(...)` | Cùng phạm vi với raw session | Không dùng để chia sẻ raw session gián tiếp |
| JDBC `Connection` bên dưới raw session | Theo giao dịch/session | Không cho các tác vụ độc lập tự thao tác chung |
| `SqlSessionTemplate` trong MyBatis–Spring | Thành phần tích hợp quản lý session theo ngữ cảnh | Có hợp đồng dùng chung khác với raw session |

“Factory dùng chung” nghĩa là nhiều tác vụ có thể gọi factory để lấy session riêng, không phải factory trả một session duy nhất rồi mọi tác vụ dùng lại.

Nên hoàn thành việc xây cấu hình, đăng ký mapper và tạo factory trước khi chia sẻ nó cho các luồng làm việc. Không kết hợp các truy vấn đồng thời với việc tự sửa cấu hình MyBatis tùy tiện trong lúc ứng dụng đang hoạt động.

## 2. Vì sao raw SqlSession có trạng thái?

Một session phối hợp nhiều thành phần liên quan với nhau:

```text
SqlSession
    -> Executor và các statement đang sử dụng
    -> Local cache
    -> Trạng thái giao dịch / thay đổi chưa commit
    -> JDBC Connection
    -> Tài nguyên đọc dữ liệu, nếu có
```

Hai tác vụ không chỉ tranh nhau một method Java. Chúng còn có thể đụng cùng một kết nối và cùng ranh giới giao dịch.

Ví dụ:

```text
Tác vụ A: update sản phẩm A
Tác vụ B: update sản phẩm B
Tác vụ A: commit
Tác vụ B: phát sinh lỗi và rollback
```

Nếu cả hai dùng cùng một session, commit của A có thể đã xác nhận cả phần ghi của B trên cùng giao dịch. Rollback ở B sau đó không thể được hiểu là chỉ hủy phần việc riêng của B.

Ngay cả khi chỉ đọc, session vẫn có local cache, executor và tài nguyên JDBC. Không nên suy luận rằng “không gọi update” làm raw session trở nên an toàn cho nhiều luồng.

## 3. Mẫu sai: giữ session ở trường của service dùng chung

```java
public final class ProductService {
    private final org.apache.ibatis.session.SqlSession session;

    public ProductService(org.apache.ibatis.session.SqlSessionFactory factory) {
        this.session = factory.openSession();
    }

    public long count(long categoryId) {
        return session.getMapper(ProductMapper.class)
                .countByCategoryId(categoryId);
    }
}
```

Nếu `ProductService` là một đối tượng dùng chung cho nhiều request, các request có thể chạy trên cùng session. Ngoài vấn đề đồng thời, session còn sống quá lâu, giữ cache và tài nguyên không đúng phạm vi.

Trường cần giữ ở đây thường là factory, còn session được mở trong phương thức hoặc đơn vị công việc cụ thể:

```java
public final class ProductService {
    private final org.apache.ibatis.session.SqlSessionFactory factory;

    public ProductService(org.apache.ibatis.session.SqlSessionFactory factory) {
        this.factory = factory;
    }

    public long count(long categoryId) {
        try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
            return session.getMapper(ProductMapper.class)
                    .countByCategoryId(categoryId);
        }
    }
}
```

Ví dụ đọc đơn lẻ này đóng session sau mỗi lời gọi. Với một nghiệp vụ gồm nhiều mapper call cần cùng giao dịch, mở một session cho toàn bộ đơn vị công việc trong cùng luồng, thay vì mở session mới cho từng câu lệnh một cách máy móc.

## 4. Mapper proxy không tách khỏi session đã tạo nó

Mẫu sau vẫn chia sẻ raw session dù chỉ truyền mapper:

```java
ProductMapper mapper = sharedSession.getMapper(ProductMapper.class);
executor.submit(() -> mapper.countByCategoryId(10L));
executor.submit(() -> mapper.countByCategoryId(20L));
```

Mapper proxy chuyển lời gọi tới session mà nó được tạo từ đó. Không thể coi mapper là một API thuần không trạng thái rồi bỏ qua đối tượng session bên dưới.

Cách đúng cho tác vụ độc lập là lấy mapper bên trong phạm vi session của tác vụ:

```java
executor.submit(() -> {
    try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        return mapper.countByCategoryId(10L);
    }
});
```

Không lưu mapper này để sử dụng sau khi session đóng. Điều tương tự áp dụng với cursor hoặc các đối tượng còn phụ thuộc vào việc tải dữ liệu khi session đang mở.

## 5. Ví dụ đầy đủ: mỗi tác vụ đọc bằng một session riêng

Mapper:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("SELECT COUNT(*) FROM product WHERE category_id = #{categoryId}")
    long countByCategoryId(@Param("categoryId") long categoryId);
}
```

Bộ đọc đồng thời:

```java
package example.service;

import example.persistence.ProductMapper;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ConcurrentProductReader {
    private final SqlSessionFactory factory;
    private final ExecutorService executor;

    public ConcurrentProductReader(
            SqlSessionFactory factory,
            ExecutorService executor) {
        this.factory = Objects.requireNonNull(factory);
        this.executor = Objects.requireNonNull(executor);
    }

    public List<Long> countByCategories(List<Long> categoryIds)
            throws InterruptedException, ExecutionException {
        List<Future<Long>> futures = new ArrayList<>();

        for (Long categoryId : categoryIds) {
            long requiredCategoryId = Objects.requireNonNull(
                    categoryId, "categoryId is required");

            futures.add(executor.submit(() -> {
                try (SqlSession session = factory.openSession()) {
                    ProductMapper mapper = session.getMapper(ProductMapper.class);
                    return mapper.countByCategoryId(requiredCategoryId);
                }
            }));
        }

        List<Long> counts = new ArrayList<>();
        for (Future<Long> future : futures) {
            counts.add(future.get());
        }
        return counts;
    }
}
```

Trong ví dụ:

- Factory và executor được inject để ứng dụng quản lý vòng đời.
- Mỗi lambda tự mở session và tự đóng bằng `try-with-resources`.
- Mapper không được đưa ra ngoài lambda.
- Các future được đọc theo thứ tự đầu vào nên danh sách số đếm tương ứng với thứ tự các nhóm, dù thứ tự hoàn tất có thể khác.

Lớp này không tự đóng executor vì không sở hữu vòng đời của executor được truyền vào. Ứng dụng cần cấu hình số luồng, hàng đợi, timeout và cách kết thúc phù hợp.

Nếu một future thất bại, các tác vụ đã gửi khác có thể vẫn đang chạy; việc một lần `get()` ném lỗi không tự hủy chúng. Khi thiết kế hủy tác vụ, cũng không nên giả định `cancel(true)` luôn lập tức hủy được câu SQL mà driver đang thực thi. Các tác vụ vẫn phải có phạm vi đóng tài nguyên riêng như ví dụ.

## 6. Tác vụ ghi cần giao dịch riêng nếu chúng độc lập

Mỗi worker có thể dùng mẫu sau cho một đơn vị công việc ghi độc lập:

```java
executor.submit(() -> {
    try (org.apache.ibatis.session.SqlSession session = factory.openSession(false)) {
        try {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            // Gọi các câu lệnh ghi của cùng đơn vị công việc tại đây.

            session.commit();
            return null;
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
});
```

Đoạn này minh họa phạm vi transaction; mapper cần có các method ghi thực tế của ứng dụng.

Nếu A commit còn B rollback, đó là hai kết quả riêng. Mẫu này chỉ đúng khi nghiệp vụ cho phép các tác vụ hoàn tất độc lập.

Nó không cung cấp yêu cầu “tất cả tác vụ cùng commit hoặc cùng rollback”. Gọi `Future.get()` để đợi mọi tác vụ xong chỉ đồng bộ việc chờ, không hợp nhất các transaction cơ sở dữ liệu đã tồn tại trên những connection khác nhau.

Nếu nhiều cập nhật phải nguyên tử trong một cơ sở dữ liệu, một hướng đơn giản là thực hiện chúng trong một giao dịch, một session và một luồng. Có thể song song hóa phần tính toán không truy cập dữ liệu trước đó, rồi thực hiện phần ghi trong ranh giới giao dịch rõ ràng. Một thiết kế batch cũng có thể phù hợp hơn việc chia nhiều giao dịch song song.

## 7. synchronized không tạo ra các giao dịch độc lập

Bọc từng method bằng khóa:

```java
synchronized (sharedSession) {
    mapper.updateSomething();
}
```

có thể tuần tự hóa một đoạn gọi, nhưng không tự chia local cache, connection hoặc transaction thành phạm vi riêng cho từng request. Nếu commit/rollback và các câu lệnh khác không nằm trong cùng một hợp đồng khóa đầy đủ, các thao tác vẫn có thể xen kẽ không đúng ý định.

Ngay cả khi khóa toàn bộ đơn vị công việc, việc giữ một session sống qua nhiều request làm quản lý cache, lỗi và đóng tài nguyên khó hơn. Nó cũng loại bỏ phần lớn mục đích thực hiện đồng thời.

Không dùng khóa như một cách biến raw session dùng chung thành kiến trúc session theo tác vụ. Thay vào đó, mở session riêng ở đúng phạm vi.

## 8. ThreadLocal không tự giải quyết vòng đời session

`ThreadLocal<SqlSession>` chỉ lưu một tham chiếu theo luồng. Nó không tự mở, commit, rollback hay đóng session đúng lúc.

Trong thread pool, một worker thread được tái sử dụng cho nhiều request hoặc job. Nếu quên xóa `ThreadLocal`, request sau có thể gặp session đã đóng, transaction cũ hoặc tài nguyên bị giữ quá lâu.

Cũng không dùng `InheritableThreadLocal` để truyền session sang luồng con. Việc kế thừa cùng một tham chiếu vẫn là chia sẻ cùng raw session; nó không tạo một giao dịch mới cho luồng con.

Nếu một framework đã quản lý session theo ngữ cảnh, nên dùng đúng cơ chế đó. Không dựng thêm một lớp ThreadLocal thủ công chỉ để chuyển session qua ranh giới async.

## 9. Ranh giới với SqlSessionTemplate trong Spring

`SqlSessionTemplate` của MyBatis–Spring được thiết kế để phối hợp lời gọi với session thích hợp theo ngữ cảnh giao dịch và có thể được dùng như thành phần dùng chung. Mapper bean do tích hợp Spring tạo không có cùng hợp đồng vòng đời với mapper lấy từ một raw session mà ứng dụng tự mở.

Vì vậy, hai nhận định sau đều cần đúng phạm vi:

| Đối tượng đang xét | Cách dùng |
| --- | --- |
| Mapper từ `rawSession.getMapper(...)` | Gắn với raw session, không chia sẻ nó cho các tác vụ đồng thời |
| Mapper được MyBatis–Spring quản lý đúng cấu hình | Có thể inject vào service dùng chung; thành phần tích hợp quản lý session của từng ngữ cảnh |

Không vì mapper Spring dùng được trong singleton service mà suy ra raw mapper proxy nào cũng an toàn để chia sẻ. Cũng không tự gọi `close()` hoặc commit thủ công trên session do thành phần tích hợp quản lý.

## 10. Transaction của luồng gọi không tự đi sang async

Một service có `@Transactional` ở luồng gọi không mặc nhiên truyền cùng giao dịch tới các tác vụ executor:

```text
Luồng request có transaction T1
    -> submit worker A
    -> submit worker B
```

A và B không tự tham gia T1 chỉ vì được submit trong thân phương thức đó. Cơ chế transaction thông thường của Spring gắn với ngữ cảnh luồng hiện tại; async tạo ranh giới cần được thiết kế rõ.

Nếu mỗi worker cần một transaction riêng, worker nên gọi một phương thức dịch vụ được proxy transaction quản lý phù hợp, hoặc dùng một cơ chế transaction tường minh trong worker. Các lời gọi phải thực sự đi qua cấu hình/proxy có hiệu lực của ứng dụng.

Nếu worker dùng mapper Spring nhưng không có transaction nghiệp vụ bao quanh, nhiều mapper call có thể không được gom thành một giao dịch như người viết mong muốn. Inject mapper không thay việc xác định ranh giới transaction.

Một rollback ở luồng request không tự hủy các transaction riêng mà worker đã commit.

## 11. Session riêng không đồng nghĩa snapshot dữ liệu chung

Hai session độc lập có local cache và giao dịch riêng. Chúng có thể đọc các trạng thái dữ liệu khác nhau nếu bắt đầu ở thời điểm khác nhau hoặc quan sát các commit khác nhau.

Ngay cả khi tất cả session dùng cùng tên isolation level, điều đó không mặc nhiên tạo một snapshot chung cho toàn bộ báo cáo song song. Nếu báo cáo yêu cầu nhất quán trên nhiều truy vấn, cần thiết kế dựa trên bảo đảm thực tế của cơ sở dữ liệu và ranh giới giao dịch, thay vì chỉ đặt cùng một tham số isolation cho mọi worker.

Cache cấp hai nếu được cấu hình là một cơ chế khác. Nó không phải lý do để chia sẻ raw session, và không tự biến các giao dịch độc lập thành một đơn vị nhất quán.

## 12. Kiểm soát số tác vụ và số kết nối

Mỗi session đang thực thi thường cần một connection trong khoảng thời gian làm việc. Tăng số luồng vượt xa khả năng connection pool có thể làm nhiều tác vụ chờ, tăng timeout hoặc đẩy tải lên cơ sở dữ liệu.

Các yếu tố cần phối hợp:

| Yếu tố | Ý nghĩa |
| --- | --- |
| Số worker đồng thời | Giới hạn số công việc truy cập dữ liệu song song |
| Kích thước connection pool | Giới hạn kết nối ứng dụng có thể sử dụng |
| Thời gian giữ transaction | Ảnh hưởng thời gian giữ connection và khóa |
| Hàng đợi tác vụ | Ảnh hưởng bộ nhớ, độ trễ và khả năng từ chối tải |
| Cách phân lô | Có thể giảm overhead mở/đóng tài nguyên cho công việc nhỏ |

Không có yêu cầu một session cho mỗi phần tử dữ liệu nếu một tác vụ xử lý một lô hợp lý. Điều cần giữ là một tác vụ sở hữu phạm vi session và transaction của nó; không để nhiều tác vụ độc lập cùng thao tác trên session đó.

Giữ session mở trong lúc chờ một API mạng chậm hoặc một tác vụ không liên quan còn làm tăng thời gian giữ tài nguyên. Nên giới hạn phạm vi giao dịch theo phần việc cần nhất quán.

## 13. Các biểu hiện lỗi và cách kiểm tra

| Biểu hiện | Điều cần kiểm tra |
| --- | --- |
| Session/connection đã đóng khi worker chạy | Luồng gọi đóng session trước khi tác vụ thực thi |
| Commit của tác vụ này ảnh hưởng tác vụ khác | Các tác vụ đang dùng chung session/connection/giao dịch |
| Hành vi không ổn định dưới tải | Raw session hoặc mapper gắn raw session bị chia sẻ |
| Worker dùng lại trạng thái cũ | Session sống quá lâu hoặc ThreadLocal không được dọn |
| Transaction async không rollback như kỳ vọng | Giao dịch của luồng gọi không bao quanh worker |
| Chờ connection kéo dài | Số tác vụ, thời gian giữ session hoặc pool chưa phù hợp |

Không phải mọi timeout connection đều do chia sẻ session; có thể đơn giản là quá nhiều session độc lập đang giữ connection. Cần quan sát đồng thời định danh tác vụ, thời gian mở/đóng session và trạng thái pool.

Việc chạy thử một lần không gặp lỗi không chứng minh raw session an toàn để chia sẻ. Race có thể chỉ xuất hiện ở một thứ tự chạy khác, còn lỗi giao dịch có thể âm thầm làm dữ liệu sai mà không ném ngoại lệ.

## 14. Kiểm thử phạm vi session theo tác vụ

Một kiểm thử tích hợp phù hợp nên xác nhận:

1. Các tác vụ đồng thời mở session riêng và chỉ dùng mapper trong phạm vi đó.
2. Session được đóng cả khi truy vấn thành công lẫn khi worker ném lỗi.
3. Một worker rollback không làm rollback dữ liệu của worker khác đã commit theo hợp đồng độc lập.
4. Luồng gọi không đóng tài nguyên mà worker vẫn cần.
5. Số kết nối được trả về pool sau khi tác vụ hoàn tất hoặc lỗi.
6. Với Spring, worker thực sự có hoặc không có transaction đúng với thiết kế.

Nếu kiểm thử nhất quán dữ liệu, bổ sung các điểm đồng bộ giữa worker để kiểm soát thứ tự đọc/ghi. Đừng dùng chung một session trong bài test vì tiện truyền biến; điều đó thay đổi chính mô hình giao dịch cần kiểm tra.

## 15. Giữ quyền sở hữu tài nguyên rõ ràng

Chia sẻ factory, mở raw session tại đơn vị công việc và đóng nó tại cùng phạm vi. Lấy mapper từ session đó rồi dùng trong tác vụ sở hữu session. Khi dùng Spring, để `SqlSessionTemplate` và transaction manager thực hiện hợp đồng quản lý của chúng.

Ranh giới luồng còn là ranh giới cần xem lại về transaction, cache và tài nguyên. Khi các tác vụ thật sự độc lập, session riêng làm quyền sở hữu rõ ràng; khi nghiệp vụ cần tính nguyên tử chung, hãy thiết kế một ranh giới giao dịch phù hợp thay vì chuyển cùng một raw session qua nhiều luồng.