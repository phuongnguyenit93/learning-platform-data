# Quyền sở hữu commit và rollback của phiên

Một phương thức có thể cầm tham chiếu `SqlSession` nhưng không có nghĩa nó được phép kết thúc giao dịch. Quyền quyết định commit hoặc rollback phải thuộc thành phần biết đầy đủ phạm vi công việc và phù hợp với cơ chế transaction đang quản lý tài nguyên.

Trong MyBatis thuần dùng transaction JDBC, thành phần mở session cho một nghiệp vụ thường là nơi quyết định kết quả giao dịch. Trong MyBatis-Spring, quyền đó thuộc transaction manager theo ranh giới khai báo hoặc lập trình của Spring. Với transaction `MANAGED`, MyBatis giao việc kết thúc transaction cho hệ thống quản lý bên ngoài.

Bài học tập trung vào **ai được quyết định**, để các thao tác SQL riêng lẻ có thể kết hợp thành một nghiệp vụ mà không vô tình commit sớm, rollback công việc của bên gọi hoặc đóng tài nguyên chưa đến hạn.

## 1. Phân biệt quyền dùng tài nguyên và quyền kết thúc giao dịch

Có ba trách nhiệm liên quan nhưng không đồng nhất:

| Trách nhiệm | Câu hỏi cần trả lời |
|---|---|
| Thực thi SQL | Thành phần nào gọi Mapper và xử lý kết quả statement? |
| Kết thúc giao dịch | Thành phần nào quyết định toàn bộ công việc được chấp nhận hay phải hủy? |
| Đóng tài nguyên | Thành phần nào mở/cấp session và chịu trách nhiệm đóng/trả tài nguyên? |

Một repository có thể chỉ thực thi SQL và trả số dòng. Service điều phối hai repository mới có đủ ngữ cảnh để chấp nhận cả hai thay đổi. Khi framework quản lý, service nêu ranh giới nghiệp vụ, còn transaction manager thực hiện commit/rollback.

Quy tắc hữu ích: một giao dịch vật lý cần một cơ chế quản lý kết quả rõ ràng. Các thành phần tham gia không tự ý kết thúc giao dịch chung chỉ vì thao tác riêng của chúng đã thành công.

## 2. Xác định chủ sở hữu theo mô hình tích hợp

| Mô hình | Ai quyết định commit/rollback? | Cách dùng session |
|---|---|---|
| MyBatis thuần, transaction JDBC, không auto-commit | Thành phần mở session cho đơn vị công việc | Chủ động commit/rollback và bảo đảm close |
| MyBatis thuần với auto-commit | JDBC/database chấp nhận từng statement theo chế độ đó | Không thể rollback lại các phần đã auto-commit |
| MyBatis transaction `MANAGED` | Container/hệ thống quản lý transaction bên ngoài | Tuân thủ vòng đời và cấu hình tài nguyên bên ngoài |
| MyBatis-Spring trong giao dịch Spring | Transaction manager Spring | Mapper/template tham gia giao dịch, không commit thủ công |
| MyBatis-Spring ngoài giao dịch Spring | Cơ chế tích hợp tự hoàn tất từng lời gọi dữ liệu | Không mặc định nhiều lời gọi là một giao dịch chung |

Kiểu Java `SqlSession` không đủ để nhận biết quyền sở hữu: một raw session và một `SqlSessionTemplate` đều có thể xuất hiện qua interface đó nhưng có hành vi quản lý khác nhau.

MyBatis cung cấp các transaction factory khác nhau; xem [cấu hình transactionManager](https://mybatis.org/mybatis-3/configuration.html#environments).

## 3. MyBatis thuần: service mở phiên sở hữu quyết định cuối cùng

Giả sử đổi email người dùng và ghi audit phải cùng thành công. Hai statement được cung cấp bởi các Mapper đã đăng ký:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface UserMapper {
    @Update({
        "UPDATE app_user",
        "SET email = #{email,jdbcType=VARCHAR}, version = version + 1",
        "WHERE tenant_id = #{tenantId} AND id = #{userId}"
    })
    int changeEmail(@Param("tenantId") long tenantId,
                    @Param("userId") long userId,
                    @Param("email") String email);
}
```

```java
package com.example.users;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface AuditMapper {
    @Insert({
        "INSERT INTO user_audit (tenant_id, user_id, event_type)",
        "VALUES (#{tenantId}, #{userId}, 'EMAIL_CHANGED')"
    })
    int recordEmailChange(@Param("tenantId") long tenantId,
                          @Param("userId") long userId);
}
```

Ví dụ giả định bảng có các cột tương ứng, cặp tenant/id xác định một user, `version` không null và các bảng hỗ trợ transaction. Quy tắc định dạng email, quyền thao tác và các ràng buộc nghiệp vụ cần được kiểm tra theo ứng dụng.

Thành phần sở hữu session:

```java
package com.example.users;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class UserChangeService {
    private final SqlSessionFactory sqlSessionFactory;

    public UserChangeService(SqlSessionFactory sqlSessionFactory) {
        this.sqlSessionFactory = sqlSessionFactory;
    }

    public void changeEmail(long tenantId, long userId, String email) {
        if (tenantId <= 0 || userId <= 0
                || email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("Yêu cầu không hợp lệ");
        }

        try (SqlSession session =
                     sqlSessionFactory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                UserMapper users = session.getMapper(UserMapper.class);
                AuditMapper audit = session.getMapper(AuditMapper.class);

                changeWithinUnitOfWork(users, audit, tenantId, userId, email);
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

    private void changeWithinUnitOfWork(UserMapper users, AuditMapper audit,
                                       long tenantId, long userId, String email) {
        if (users.changeEmail(tenantId, userId, email) != 1) {
            throw new IllegalStateException("Không cập nhật được đúng một người dùng");
        }
        if (audit.recordEmailChange(tenantId, userId) != 1) {
            throw new IllegalStateException("Không ghi được audit");
        }
    }
}
```

`changeWithinUnitOfWork` thực thi hai thao tác và báo kết quả bằng việc hoàn tất hoặc ném lỗi. Nó không tự commit. Phương thức bên ngoài biết toàn bộ đơn vị công việc, nên nắm quyết định cuối cùng và vòng đời session.

Dùng executor `SIMPLE` trong ví dụ để số dòng trả ngay từ Mapper có ý nghĩa theo cách thực thi thông thường. Nếu đổi sang batch, phải thiết kế bước kiểm tra kết quả tại lúc flush phù hợp.

## 4. Helper nhận session không tự có quyền đóng hoặc kết thúc nó

Một helper có thể nhận session do bên gọi cung cấp:

```java
public int updateEmail(SqlSession session,
                       long tenantId, long userId, String email) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    return mapper.changeEmail(tenantId, userId, email);
}
```

Hợp đồng phù hợp của helper này là:

```text
Nhận tài nguyên đang được bên gọi quản lý.
Thực hiện thao tác được giao.
Trả kết quả hoặc truyền lỗi.
Không commit, rollback hoặc close session của bên gọi.
```

Mẫu sai:

```java
public int updateEmail(SqlSession session,
                       long tenantId, long userId, String email) {
    int rows = session.getMapper(UserMapper.class)
            .changeEmail(tenantId, userId, email);
    session.commit(); // Kết thúc cả phần công việc trước đó của bên gọi.
    return rows;
}
```

Nếu service đã thực hiện một thay đổi khác trong cùng session trước khi gọi helper, commit ở đây có thể chấp nhận cả thay đổi ấy. Helper không chỉ commit “statement của nó”.

Rollback cũng có phạm vi tương tự: nó có thể hủy mọi thay đổi chưa commit trong giao dịch chung, không chỉ phần do helper tạo. Nếu một thành phần phát hiện nghiệp vụ không được tiếp tục, cách phối hợp rõ là báo lỗi hoặc tín hiệu thất bại để chủ sở hữu quyết định theo hợp đồng.

Có thể thiết kế một API được giao quyền quản lý transaction, nhưng quyền đó phải tường minh. Đừng suy ra quyền chỉ từ việc một tham số có kiểu `SqlSession`.

## 5. Độc lập ở mã nguồn không đồng nghĩa độc lập ở transaction

Có hai lỗi kiến trúc ngược nhau:

### Thành phần con commit giao dịch chung

```text
Service: thay đổi A
  -> Repository: thay đổi B rồi commit
Service: thay đổi C thất bại
  -> rollback không hủy được A/B đã commit
```

### Thành phần con tự mở giao dịch riêng ngoài ý định

```text
Service muốn A và B nguyên tử
  -> Repository A mở session A, ghi và commit
  -> Repository B mở session B, thất bại
```

Trong tình huống thứ hai, không có một giao dịch chung chỉ vì hai repository được gọi từ cùng method. Hai session có thể dùng hai connection và hai kết quả transaction độc lập.

Nếu nghiệp vụ cần nguyên tử, service phải điều phối trong cùng cơ chế transaction. Nếu nghiệp vụ cố ý có phần độc lập, chẳng hạn một nhật ký được thiết kế để tồn tại dù công việc chính thất bại, đó là một quyết định riêng cần được công bố và kiểm chứng, không phải một commit ngầm trong DAO.

## 6. Transaction JDBC và MANAGED có quyền sở hữu khác nhau

Với cấu hình MyBatis thuần:

```xml
<transactionManager type="JDBC"/>
```

MyBatis dùng các thao tác transaction của JDBC connection theo chế độ phù hợp. Trong triển khai `JdbcTransaction`, commit/rollback dựa trên connection và trạng thái auto-commit; xem [mã nguồn JdbcTransaction](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/transaction/jdbc/JdbcTransaction.html).

Với:

```xml
<transactionManager type="MANAGED"/>
```

MyBatis không tự commit hoặc rollback connection; hệ thống quản lý bên ngoài sở hữu vòng đời transaction. Không gọi `session.commit()` rồi kết luận container transaction đã được chấp nhận.

Quyền đóng connection còn là một lựa chọn khác. `MANAGED` mặc định có thể đóng connection; cấu hình `closeConnection=false` được dùng khi hợp đồng container yêu cầu không làm vậy. Xem [ManagedTransaction](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/transaction/managed/ManagedTransaction.html).

Điều này cho thấy “không sở hữu commit” không tự suy ra mọi chi tiết close. Phải xem transaction factory và hợp đồng tích hợp thực tế.

Nếu ứng dụng truyền một `Connection` có sẵn vào `openSession(connection)`, cũng không nên mặc định session sẽ không commit hoặc không đóng connection ấy. Hành vi còn phụ thuộc transaction factory đang bọc connection. Cần xác định rõ ai cấp, ai hoàn tất transaction và ai được close tài nguyên trước khi trộn JDBC trực tiếp với MyBatis.

## 7. Spring sở hữu kết quả giao dịch qua transaction manager

Trong MyBatis-Spring, Mapper bean thường đi qua `SqlSessionTemplate`. Service công bố ranh giới nghiệp vụ; transaction manager hoàn tất transaction theo cấu hình.

```java
package com.example.users;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringUserChangeService {
    private final UserMapper users;
    private final AuditMapper audit;

    public SpringUserChangeService(UserMapper users, AuditMapper audit) {
        this.users = users;
        this.audit = audit;
    }

    @Transactional
    public void changeEmail(long tenantId, long userId, String email) {
        if (tenantId <= 0 || userId <= 0
                || email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("Yêu cầu không hợp lệ");
        }
        if (users.changeEmail(tenantId, userId, email) != 1) {
            throw new IllegalStateException("Không cập nhật được người dùng");
        }
        if (audit.recordEmailChange(tenantId, userId) != 1) {
            throw new IllegalStateException("Không ghi được audit");
        }
    }
}
```

Ví dụ giả định lời gọi đi qua proxy giao dịch Spring, Mapper được cấu hình đúng datasource/factory và hợp đồng executor phù hợp việc kiểm tra số dòng.

Không có `session.commit()` trong service. Spring quyết định khi transaction thực sự kết thúc. Nếu phương thức tham gia một giao dịch do bên gọi mở, lúc nó trả về chưa nhất thiết là lúc database commit.

MyBatis-Spring cấm gọi thủ công `commit`, `rollback`, `close` trên session do Spring quản lý; các thao tác đó ném `UnsupportedOperationException`. Ngoài transaction Spring, các lời gọi dữ liệu qua tích hợp được tự động commit theo cơ chế của nó, nên nhiều lời gọi liên tiếp không tự thành một nghiệp vụ nguyên tử. Xem [tài liệu transaction MyBatis-Spring](https://mybatis.org/spring/transactions.html).

Không lấy connection của tài nguyên được quản lý rồi gọi `connection.commit()` để đi vòng qua quy tắc đó. Nó phá vỡ sự phối hợp giữa transaction manager, session, cache và các thành phần cùng tham gia.

## 8. Nếu cần quản lý lập trình trong Spring, dùng công cụ của Spring

Có những ca sử dụng cần chọn ranh giới transaction bằng mã thay vì annotation. Trong mô hình Spring, dùng `TransactionTemplate` hoặc API transaction manager tương ứng, thay vì chuyển về raw session để tự commit.

Ví dụ khái niệm với các Mapper đã inject:

```java
transactionTemplate.execute(status -> {
    if (users.changeEmail(tenantId, userId, email) != 1) {
        throw new IllegalStateException("Không cập nhật được người dùng");
    }
    audit.recordEmailChange(tenantId, userId);
    return null;
});
```

`transactionTemplate` được cấu hình với transaction manager đúng của các Mapper. Callback thực hiện công việc; template cùng manager chịu trách nhiệm hoàn tất transaction theo propagation và quy tắc đã chọn.

Annotation và template là hai cách công bố ranh giới trong cùng mô hình quản lý. Không cần gọi thêm `SqlSession.commit()` ở cuối callback.

Nếu một thành phần tham gia transaction phát hiện thất bại nhưng phải bắt exception, cần truyền tín hiệu rollback theo cơ chế manager, chẳng hạn rollback-only khi phù hợp. Đừng che lỗi bằng cách trả về bình thường rồi hy vọng bên ngoài tự biết phần công việc phải bị hủy.

## 9. Quy tắc lỗi là một phần hợp đồng sở hữu

Chủ sở hữu cần biết thế nào là thành công. Một statement trả `0` dòng không nhất thiết ném exception, nhưng có thể khiến nghiệp vụ thất bại. Service phải kiểm tra điều kiện đó thay vì chỉ commit khi “không có SQLException”.

Ngược lại, bắt mọi lỗi rồi trả giá trị mặc định có thể làm chủ sở hữu tưởng công việc đã thành công. Với Spring, quy tắc rollback còn phụ thuộc kiểu exception và cấu hình. Checked exception không mặc nhiên có cùng hành vi với runtime exception trong cấu hình mặc định thông thường.

Khi nhiều method cùng tham gia một transaction Spring, một phần bên trong có thể đã đánh dấu rollback-only. Việc bắt lỗi và tiếp tục không tự xóa trạng thái đó; phần ngoài có thể không commit được như mong đợi. Hãy thiết kế tín hiệu thất bại và ranh giới transaction để kết quả cuối cùng dễ dự đoán.

Nếu rollback hoặc close cũng phát sinh lỗi, giữ được nguyên nhân ban đầu giúp chẩn đoán đúng. Tuy nhiên, một lần rollback thất bại không chứng minh transaction trước đó đã được commit hay hủy; trạng thái phải được đối soát theo môi trường và loại lỗi thực tế.

## 10. Commit(true), flush và close không chuyển quyền sở hữu

Những API trông như có thể “ép” kết quả thực ra phục vụ vai trò khác:

| Thao tác | Vai trò | Không làm được |
|---|---|---|
| `commit(true)` | Yêu cầu xử lý transaction khi cơ chế theo dõi thay đổi cần force | Vượt qua manager bên ngoài hoặc thu hồi auto-commit |
| `rollback(true)` | Force xử lý rollback trong mô hình hỗ trợ | Hủy transaction đã commit |
| `flushStatements()` | Thực thi/flush batch và nhận kết quả | Tự trở thành quyết định chấp nhận transaction chung |
| `close()` | Kết thúc quyền dùng session/tài nguyên | Thay cho một commit thành công có chủ đích |
| `clearCache()` | Xóa cache cục bộ theo API | Commit hoặc rollback dữ liệu |

Nếu dùng JDBC trực tiếp qua connection, MyBatis có thể không nhận diện thay đổi giống như các lời gọi Mapper. Điều đó có thể liên quan biến thể force, nhưng không có nghĩa helper bất kỳ được phép force commit tài nguyên của bên gọi.

Với batch, thành phần được phép flush để kiểm tra kết quả cũng chưa chắc là chủ sở hữu commit. Một bước có thể cần biết các lệnh đã thực thi thành công nhưng toàn bộ nghiệp vụ vẫn phải chờ các bước khác trước khi được chấp nhận.

## 11. Quyền sở hữu cũng phải rõ khi chia thread hoặc datasource

Raw `SqlSession` không phải đối tượng để nhiều thread chia sẻ. Truyền Mapper/session sang task khác không làm task đó tự tham gia an toàn vào giao dịch của thread gọi.

Trong Spring, transaction gắn với thread thông thường không tự lan sang một tác vụ bất đồng bộ. Task cần ranh giới riêng hoặc một kiến trúc điều phối được thiết kế cho yêu cầu đó. Không dùng việc task có thể gọi cùng Mapper bean làm bằng chứng nó thuộc cùng transaction.

Tương tự, hai `SqlSessionFactory` cho hai datasource không tự chia sẻ một giao dịch nguyên tử. Cần biết transaction manager nào quản lý nguồn dữ liệu nào và liệu có cơ chế phối hợp thích hợp hay không.

Nếu cố ý chia một import thành các chunk độc lập, chủ sở hữu của từng chunk cần rõ và kết quả báo cáo phải thể hiện phần nào đã commit. Rollback chunk sau không hoàn tác chunk trước đã hoàn tất.

## 12. Ghi quyền sở hữu vào hợp đồng API và review thay đổi

Một API nhận session hoặc connection nên nêu rõ:

```text
Tài nguyên do ai cấp?
Phương thức chỉ thực thi SQL hay mở một đơn vị công việc?
Nó có commit/rollback/close không?
Thất bại được báo bằng exception hay kết quả nào?
Có tham gia transaction bên ngoài không?
```

Có thể diễn đạt bằng cấu trúc mã thay vì một tài liệu dài: helper chỉ nhận Mapper để thực hiện thao tác; service mở raw session trong một khối rõ ràng; hoặc service Spring dùng Mapper inject cùng ranh giới transaction khai báo.

Các dấu hiệu cần xem lại khi review:

- Một DAO thêm `commit` sau statement dù được gọi từ nhiều nghiệp vụ.
- Một helper bọc session nhận từ caller trong `try-with-resources` rồi đóng nó.
- Một service `@Transactional` lại mở raw session và commit riêng.
- Repository tự mở transaction mà tên/hợp đồng không thể hiện điều đó.
- Một lời gọi được chuyển sang thread khác nhưng vẫn giữ proxy từ raw session.

Không phải mọi `openSession` trong repository đều sai: một phương thức độc lập có thể được thiết kế để sở hữu cả công việc của nó. Vấn đề là hợp đồng đó phải khớp cách các tầng phía trên kết hợp phương thức.

## 13. Kiểm chứng quyền sở hữu qua hành vi dữ liệu

Các ca kiểm chứng hữu ích:

| Tình huống | Hành vi mong đợi |
|---|---|
| Hai statement cùng thành công | Chỉ được nhìn thấy như đã commit sau ranh giới do chủ sở hữu quyết định |
| Statement thứ hai lỗi | Không còn phần thứ nhất đã commit ngoài ý muốn |
| Helper được gọi trong transaction có thay đổi trước đó | Helper không commit/rollback phần công việc của caller |
| Helper nhận session còn được caller dùng tiếp | Không đóng session nhận vào |
| Service Spring tham gia transaction ngoài | Không tự chấp nhận dữ liệu sớm khi method con trả về |
| Một lời gọi ngoài transaction Spring | Hiểu đúng cơ chế tự commit, không suy ra nguyên tử nhiều bước |
| MANAGED transaction | Container/manager ngoài quyết định kết quả cuối cùng |
| Batch đã flush rồi nghiệp vụ thất bại | Flush không bị hiểu thành commit |
| Hai datasource hoặc task khác thread | Không mặc định có giao dịch chung |

Nên kiểm tra dữ liệu bằng session/kết nối độc lập sau khi transaction đã hoàn tất. Đọc lại trong cùng session có thể thấy dữ liệu chưa commit hoặc dữ liệu từ cache, nên không đủ chứng minh quyền sở hữu đã được thực thi đúng.

Mock Mapper không tái hiện commit sớm trong repository hay việc resource bị đóng sai nơi. Cần kiểm thử tích hợp với transaction factory, transaction manager và datasource thực tế của ứng dụng.

Quyền commit/rollback nên thuộc ranh giới quản lý công việc đã được xác định, không thuộc mọi nơi có thể gọi SQL. Khi thành phần tham gia chỉ thực hiện phần được giao và báo kết quả rõ ràng, MyBatis mới có thể phối hợp nhiều Mapper trong một giao dịch nhất quán mà không phát sinh các quyết định kết thúc phiên ngoài ý định.