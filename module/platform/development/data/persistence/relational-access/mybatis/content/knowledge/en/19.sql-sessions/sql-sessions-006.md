# Lấy Mapper gắn với vòng đời SqlSession

`SqlSession.getMapper` trả về một proxy triển khai Mapper interface. Proxy dùng `SqlSession` được cấp để thực thi các statement tương ứng với phương thức Java. Vì vậy, với MyBatis thuần, Mapper lấy từ một session chỉ nên được dùng trong phạm vi mà session đó còn mở và thuộc quyền sử dụng của tác vụ hiện tại.

Khi tích hợp MyBatis-Spring, Mapper bean thường làm việc qua `SqlSessionTemplate`, một lớp quản lý session theo giao dịch Spring. Mapper được inject có thể sống lâu hơn một session database cụ thể. Cần phân biệt hai cách sở hữu này để tránh dùng Mapper sau khi đóng session, chia sẻ session giữa thread hoặc vô tình chia một nghiệp vụ thành nhiều giao dịch độc lập.

## 1. Ba đối tượng có vòng đời khác nhau

| Đối tượng | Vai trò | Phạm vi thông thường |
|---|---|---|
| `SqlSessionFactory` | Tạo session từ cấu hình đã khởi tạo | Dùng lâu dài trong ứng dụng cho một cấu hình/datasource |
| `SqlSession` thuần | Thực thi statement, quản lý executor, cache cục bộ và giao dịch | Một phạm vi công việc ngắn, không chia sẻ tùy ý |
| Mapper lấy từ session thuần | Proxy chuyển phương thức sang thao tác qua session đã cấp | Không vượt quá vòng đời session sở hữu |

Luồng cơ bản:

```text
SqlSessionFactory
    -> openSession()
        -> SqlSession
            -> getMapper(UserMapper.class)
                -> Mapper proxy
                    -> statement chạy qua session đó
```

Lấy Mapper không đồng nghĩa lấy một đối tượng độc lập có thể tự mở lại connection khi cần. Trong [MapperProxy của MyBatis](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/binding/MapperProxy.html), proxy giữ tham chiếu tới `SqlSession` được dùng khi tạo nó.

Việc lấy proxy cũng không đồng nghĩa một truy vấn đã chạy ngay. Statement được thực thi khi phương thức Mapper liên quan được gọi; thời điểm cấp connection còn phụ thuộc cơ chế session, executor và transaction đang dùng.

## 2. Chuẩn bị Mapper có hợp đồng rõ ràng

Giả sử bảng `app_user` có các cột `tenant_id`, `id`, `email`. Cặp tenant/id xác định bản ghi cần đọc hoặc cập nhật.

Mô hình kết quả tối giản:

```java
package com.example.users;

public class User {
    private Long id;
    private String email;

    public User() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Mapper:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface UserMapper {
    @Select({
        "SELECT id, email FROM app_user",
        "WHERE tenant_id = #{tenantId} AND id = #{userId}"
    })
    User findById(@Param("tenantId") long tenantId,
                  @Param("userId") long userId);

    @Update({
        "UPDATE app_user SET email = #{email,jdbcType=VARCHAR}",
        "WHERE tenant_id = #{tenantId} AND id = #{userId}"
    })
    int changeEmail(@Param("tenantId") long tenantId,
                    @Param("userId") long userId,
                    @Param("email") String email);
}
```

Trước khi lấy Mapper, interface và các statement cần được đăng ký vào cấu hình. Với cấu hình Java thuần, việc đăng ký có thể là:

```java
configuration.addMapper(UserMapper.class);
```

Nếu dùng XML, namespace cùng statement ID phải khớp Mapper/phương thức và XML phải được nạp đúng. `getMapper` không tự tạo ra SQL còn thiếu từ tên phương thức như một cơ chế suy diễn truy vấn.

## 3. Cách dùng đúng với MyBatis thuần

```java
import org.apache.ibatis.session.SqlSession;

try (SqlSession session = sqlSessionFactory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    User user = mapper.findById(10L, 100L);
    // Xử lý kết quả trong phạm vi công việc hiện tại.
}
```

`try-with-resources` đóng session khi thoát khối, kể cả khi lời gọi Mapper phát sinh lỗi. Mapper không có một thao tác close riêng cần gọi; đối tượng sở hữu tài nguyên là session.

Một repository thuần có thể giữ factory và tạo session trong từng phương thức đọc:

```java
package com.example.users;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class UserReader {
    private final SqlSessionFactory sqlSessionFactory;

    public UserReader(SqlSessionFactory sqlSessionFactory) {
        this.sqlSessionFactory = sqlSessionFactory;
    }

    public User findById(long tenantId, long userId) {
        try (SqlSession session = sqlSessionFactory.openSession()) {
            UserMapper mapper = session.getMapper(UserMapper.class);
            return mapper.findById(tenantId, userId);
        }
    }
}
```

Ở đây lớp giữ cấu hình tạo session, không giữ một session hoặc raw Mapper dùng mãi cho mọi lời gọi. Đối tượng `User` đã nạp đầy đủ các thuộc tính scalar có thể được trả ra sau khi session đóng.

Cách lấy Mapper trong session cũng được trình bày trong [hướng dẫn bắt đầu của MyBatis](https://mybatis.org/mybatis-3/getting-started.html#acquiring-a-sqlsession-from-sqlsessionfactory).

## 4. Không trả raw Mapper ra ngoài khối session

Đây là một lỗi vòng đời:

```java
public UserMapper createMapper() {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        return session.getMapper(UserMapper.class);
    }
}
```

Khi phương thức trả về, session đã đóng. Proxy trả ra vẫn tham chiếu session cũ; lần gọi SQL sau đó không tự gắn sang một session mới và có thể báo lỗi executor/session đã đóng.

Một lỗi tương tự là tạo Mapper trong constructor rồi đóng session:

```java
// Không dùng mẫu này cho repository sống lâu dài.
try (SqlSession session = sqlSessionFactory.openSession()) {
    this.userMapper = session.getMapper(UserMapper.class);
}
```

Giữ session mở mãi để làm proxy đó tiếp tục hoạt động cũng không phải cách sửa phù hợp. Nó làm tài nguyên, giao dịch và cache cục bộ kéo dài ngoài phạm vi công việc dự kiến.

Cách sửa là:

- Giữ factory, rồi mở session và lấy Mapper tại phạm vi công việc thực tế.
- Hoặc dùng Mapper bean được MyBatis-Spring quản lý nếu ứng dụng đang tích hợp Spring.

Không chỉ nhìn kiểu `UserMapper` để quyết định vòng đời. Phải biết proxy được tạo từ một session thuần hay từ lớp quản lý session của framework.

## 5. Nhiều Mapper cùng session, cùng phạm vi giao dịch

Một session có thể cung cấp nhiều Mapper:

```java
UserMapper userMapper = session.getMapper(UserMapper.class);
AuditMapper auditMapper = session.getMapper(AuditMapper.class);
```

Chúng là các proxy khác nhau nhưng thực hiện công việc qua cùng session. Điều này hữu ích khi một nghiệp vụ cần cập nhật người dùng và ghi audit trong một giao dịch.

Ví dụ Mapper audit, giả định bảng `user_audit` có các cột tương ứng:

```java
package com.example.audit;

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

Đăng ký cả hai Mapper vào cấu hình. Với MyBatis thuần và transaction JDBC không auto-commit, service có thể dùng:

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        UserMapper users = session.getMapper(UserMapper.class);
        AuditMapper audit = session.getMapper(AuditMapper.class);

        int changed = users.changeEmail(10L, 100L, "new@example.test");
        if (changed != 1) {
            throw new IllegalStateException("Không cập nhật được đúng một người dùng");
        }
        audit.recordEmailChange(10L, 100L);

        session.commit();
    } catch (RuntimeException e) {
        session.rollback();
        throw e;
    }
}
```

Ví dụ tập trung vào vòng đời và giả định cập nhật tạo thay đổi theo cách driver báo số dòng của dự án. Quy tắc dữ liệu, quyền thao tác và cách xử lý trường hợp email không đổi cần được hoàn thiện theo nghiệp vụ.

`getMapper` không tạo một giao dịch riêng cho mỗi proxy. Commit/rollback thuộc session và mô hình transaction đang quản lý nó. Commit không tự đóng session; tuy vậy, nên giữ session trong phạm vi công việc rõ ràng thay vì dùng nó qua nhiều tác vụ không liên quan.

Nếu hai repository mỗi bên tự `openSession()` rồi commit riêng, chúng không tự trở thành một giao dịch nguyên tử chỉ vì được gọi liên tiếp trong cùng một phương thức Java. Khi cần một đơn vị công việc chung, phải chia sẻ đúng session/giao dịch tại tầng điều phối hoặc dùng cơ chế transaction của framework.

## 6. Không cache raw Mapper như một singleton

Một thiết kế dễ nhầm là:

```text
Ứng dụng khởi động
  -> Mở một SqlSession
  -> Lấy UserMapper
  -> Lưu UserMapper vào static field
  -> Mọi request dùng lại
```

Proxy giữ session ban đầu, nên mọi lời gọi SQL cùng đi qua một trạng thái thực thi. `DefaultSqlSession` không được thiết kế để nhiều thread dùng đồng thời. Hệ quả có thể liên quan đến giao dịch, executor, cache cục bộ và đóng tài nguyên không đúng chủ sở hữu.

Đừng dùng `synchronized` quanh một singleton raw Mapper chỉ để giữ thiết kế đó hoạt động. Cách sở hữu session vẫn kéo dài sai phạm vi và buộc mọi tác vụ phụ thuộc cùng một tài nguyên.

Những thứ có thể tồn tại lâu dài và những thứ cần ngắn hạn phải được tách rõ:

```text
Lâu dài: factory, cấu hình đã khởi tạo, service/repository phù hợp mô hình tích hợp.
Ngắn hạn: raw session và raw Mapper lấy từ session cho một phạm vi công việc.
```

Chi phí lấy Mapper proxy không phải lý do mặc định để giữ session mãi. MyBatis đã có các cơ chế quản lý metadata nội bộ; tối ưu bằng cách thay đổi vòng đời tài nguyên cần có bằng chứng và thiết kế đúng, không dựa trên giả định rằng proxy phải tự cache ở ứng dụng.

## 7. Vì sao Mapper bean trong Spring có thể được inject lâu dài?

Với MyBatis-Spring, luồng thông thường là:

```text
Service giữ Mapper bean
    -> Mapper làm việc qua SqlSessionTemplate
        -> Template chọn session phù hợp giao dịch Spring hiện tại
            -> Session thực thi SQL
```

`SqlSessionTemplate` là lớp có thể dùng chung giữa các DAO/Mapper; nó quản lý việc dùng, commit/rollback và đóng session theo cấu hình transaction. Vì vậy, giữ một Mapper được framework tạo trong field của service là cách dùng bình thường. Xem [tài liệu SqlSessionTemplate](https://mybatis.org/spring/sqlsession.html).

Ví dụ service trong Spring Boot đã tích hợp MyBatis-Spring và cấu hình quét Mapper phù hợp:

```java
package com.example.users;

import com.example.audit.AuditMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class UserService {
    private final UserMapper users;
    private final AuditMapper audit;

    public UserService(UserMapper users, AuditMapper audit) {
        this.users = users;
        this.audit = audit;
    }

    @Transactional
    public void changeEmail(long tenantId, long userId, String email) {
        int changed = users.changeEmail(tenantId, userId, email);
        if (changed != 1) {
            throw new IllegalStateException("Không cập nhật được người dùng");
        }
        audit.recordEmailChange(tenantId, userId);
    }
}
```

Ví dụ giả định lời gọi đi qua proxy giao dịch của Spring, hai Mapper tham gia đúng datasource/transaction manager và đầu vào đã được kiểm tra theo nghiệp vụ. Service không tự gọi `commit`, `rollback` hoặc `close` lên session do Spring quản lý.

Mapper bean được đăng ký qua cơ chế như `@MapperScan` hoặc `MapperFactoryBean`; không phải cứ viết `@Service` là MyBatis tự tạo mọi Mapper interface. Cách inject được mô tả trong [tài liệu MyBatis-Spring về Mapper](https://mybatis.org/spring/mappers.html).

Không tự tạo raw `DefaultSqlSession` bên trong một service rồi mặc định nó tham gia cùng giao dịch Spring với các Mapper đã inject. Hai đường quản lý tài nguyên phải được hiểu và cấu hình nhất quán.

## 8. Phân biệt các trường hợp nhìn giống nhau ở phía Java

| Nguồn của Mapper | Có thể giữ lâu dài trong service? | Ai quản lý session cụ thể? |
|---|---|---|
| `rawSession.getMapper(...)` | Không vượt phạm vi raw session | Mã gọi mở/đóng raw session |
| Mapper bean do MyBatis-Spring tạo theo cấu hình thông thường | Có | `SqlSessionTemplate` và cơ chế transaction Spring |
| `sqlSessionTemplate.getMapper(...)` | Theo vòng đời template/cấu hình | Template chọn và quản lý session thực thi |
| Một Mapper tự mock trong kiểm thử | Tùy kiểm thử | Không chứng minh điều gì về session thật |

Hai proxy có thể cùng triển khai `UserMapper` nhưng mang mô hình sở hữu khác nhau. Quy tắc “Mapper luôn không thread-safe” hoặc “Mapper luôn là singleton an toàn” đều thiếu ngữ cảnh.

Cũng cần phân biệt sự an toàn của proxy với đối tượng dữ liệu đầu vào. Một Mapper bean phù hợp để dùng chung không làm một DTO mutable được nhiều thread sửa đồng thời trở thành an toàn.

## 9. Không mang raw Mapper sang tác vụ bất đồng bộ

Ví dụ sai phạm vi:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    executor.submit(() -> mapper.findById(10L, 100L));
}
```

Task có thể chạy sau khi session đã đóng. Ngay cả khi nó chạy trước khi khối kết thúc, task vẫn có thể dùng session đồng thời với thread sở hữu nó.

Một mẫu đọc với MyBatis thuần là mở session trong chính task:

```java
executor.submit(() -> {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        UserMapper mapper = session.getMapper(UserMapper.class);
        return mapper.findById(10L, 100L);
    }
});
```

Với task ghi, cần thiết kế commit/rollback tại đúng task hoặc một cơ chế transaction phù hợp. Chỉ truyền các dữ liệu cần thiết sang task, không truyền raw session hoặc proxy bị gắn với session của thread gọi.

Trong Spring, giao dịch gắn với thread hiện tại thông thường không tự truyền sang một thread khác chỉ vì task gọi cùng Mapper bean. Tác vụ bất đồng bộ cần ranh giới transaction riêng khi cần. Proxy Mapper có thể dùng chung không đồng nghĩa các lời gọi ở nhiều thread là cùng một giao dịch.

## 10. Dữ liệu trả về và dữ liệu chưa tải có vòng đời khác nhau

Một `User` đã nạp đầy đủ `id`, `email` có thể được sử dụng sau khi session đọc đóng. Đối tượng đó là dữ liệu Java, không phải Mapper và không cần giữ session chỉ để đọc các field đã có.

Tuy nhiên, nếu mô hình có quan hệ lazy hoặc một `Cursor` đang đọc dở, kết quả có thể còn phụ thuộc việc truy cập database sau đó. Không mặc định rằng mọi đồ thị trả khỏi service đều đã sẵn sàng để serialize.

Cách kiểm soát rõ ràng là:

- Nạp những dữ liệu cần dùng trong phạm vi service/giao dịch phù hợp.
- Chuyển sang DTO phản hồi chứa các giá trị đã hoàn chỉnh.
- Với Cursor, giữ vòng đời session đủ cho quá trình tiêu thụ và đóng tài nguyên đúng nơi.

Đừng giữ raw Mapper bên trong DTO để “nạp thêm khi cần”. Điều đó làm hợp đồng dữ liệu mang theo tài nguyên và vòng đời thực thi khó nhìn thấy.

## 11. Lỗi cấu hình và lỗi vòng đời cần chẩn đoán khác nhau

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Mapper type chưa được biết tới | Interface chưa đăng ký trong Configuration đúng |
| `Invalid bound statement (not found)` | Method không có statement phù hợp hoặc XML chưa được nạp |
| Executor/session đã đóng | Proxy còn giữ raw session đã hết phạm vi |
| Dữ liệu không commit | Ranh giới transaction, auto-commit, đường quản lý session |
| Hai thao tác không rollback cùng nhau | Có mở hai session/giao dịch độc lập không |
| Hành vi bất ổn khi nhiều request | Có chia sẻ raw session hoặc dữ liệu mutable không |
| Mapper đi sai database | Liên kết Mapper với factory/template/datasource không đúng |
| Task bất đồng bộ báo lỗi thất thường | Có capture Mapper/session của task gọi không |

Với nhiều datasource, hãy kiểm tra factory hoặc template mà Mapper được gắn vào. Một interface đã đăng ký trong factory A không tự trở thành Mapper của factory B; cùng kiểu Java cũng không chứng minh truy vấn đang chạy trên đúng database.

Việc sửa package scan không giải quyết một Mapper được dùng sau khi session đóng. Ngược lại, mở session lâu hơn không giải quyết một statement chưa được đăng ký. Xác định lớp vấn đề trước khi đổi cấu hình.

## 12. Kiểm chứng vòng đời bằng các ca sử dụng thật

Những tình huống nên có trong kiểm thử tích hợp:

| Tình huống | Điều cần xác nhận |
|---|---|
| Mở session, lấy Mapper, đọc rồi đóng | Dữ liệu đúng và tài nguyên được giải phóng |
| Hai Mapper trong một raw session | Tham gia cùng phạm vi transaction đã thiết kế |
| Lỗi ở thao tác thứ hai của một nghiệp vụ ghi | Thao tác đầu được rollback theo hợp đồng |
| Một raw Mapper bị gọi sau close trong fixture kiểm thử | Phát hiện việc dùng sai vòng đời |
| Nhiều lời gọi qua Mapper Spring | Template dùng session phù hợp, không chia sẻ raw session sai cách |
| Task chạy ở thread khác | Task có tài nguyên và transaction riêng khi cần |
| Nhiều datasource | Mapper truy cập đúng nguồn dữ liệu |
| Kết quả có lazy/Cursor | Không dùng dữ liệu chưa tải sau khi mất phạm vi tài nguyên cần thiết |

Mock Mapper không kiểm tra các điểm này vì nó không giữ session hay tham gia executor thật. Kiểm thử nên quan sát rollback, truy vấn, vòng đời tài nguyên và ranh giới transaction phù hợp với cách ứng dụng tích hợp MyBatis.

Nguyên tắc thực hành là đặt Mapper vào đúng phạm vi của cơ chế quản lý session: raw Mapper dùng cùng raw session sở hữu nó, còn Mapper bean Spring đi qua template và transaction của framework. Khi quyền mở, dùng và đóng tài nguyên rõ ràng, các lời gọi Mapper giữ được hành vi giao dịch và truy cập dữ liệu nhất quán.