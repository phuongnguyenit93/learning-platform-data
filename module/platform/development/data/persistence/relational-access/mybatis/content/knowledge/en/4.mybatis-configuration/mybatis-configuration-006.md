# Transaction manager JDBC, MANAGED và ranh giới quản lý

## 1. Cấu hình giao dịch là quyết định về quyền sở hữu

Một luồng nghiệp vụ có thể cần nhiều câu SQL cùng thành công hoặc cùng bị hủy. Để bảo đảm điều đó, ứng dụng phải xác định ai bắt đầu giao dịch, ai quyết định commit/rollback và ai kết thúc việc sử dụng kết nối.

Trong chương **Cấu hình** của module **MYBATIS**, phần tử `<transactionManager>` chọn cách MyBatis làm việc với giao dịch. Hai alias tích hợp quan trọng là `JDBC` và `MANAGED`.

MyBatis cho phép ứng dụng Java chủ động viết SQL, ánh xạ tham số và kết quả một cách nhất quán. Cấu hình giao dịch đặt những câu SQL đó vào đúng ranh giới nghiệp vụ; SQL và resultMap đúng vẫn có thể tạo dữ liệu dở dang nếu quyền quản lý giao dịch bị chia sai.

Sự khác nhau cốt lõi là:

- **JDBC:** MyBatis sử dụng cơ chế giao dịch của JDBC và có thể gọi commit/rollback trên kết nối theo vòng đời phiên.
- **MANAGED:** MyBatis nhường việc hoàn tất giao dịch cơ sở dữ liệu cho một bên quản lý bên ngoài. Bản triển khai giao dịch MANAGED của MyBatis không tự gọi JDBC commit/rollback.

Chọn `MANAGED` không tự tạo ra bên quản lý bên ngoài. Nếu không có cơ chế thực sự bắt đầu và kết thúc giao dịch, tên cấu hình này không bảo đảm tính nguyên tử.

## 2. Phân biệt ba tầng thường bị gọi chung là transaction manager

| Tầng | Thành phần điển hình | Trách nhiệm |
| --- | --- | --- |
| MyBatis | `TransactionFactory`, `Transaction` | Tạo và sử dụng phần trừu tượng giao dịch của MyBatis |
| JDBC | `Connection` | Thực hiện các thao tác như auto-commit, commit, rollback, isolation |
| Framework hoặc container | Spring transaction manager, JTA/container transaction service | Xác lập và điều phối ranh giới giao dịch bên ngoài |

Trong XML MyBatis:

```xml
<transactionManager type="JDBC"/>
```

`type="JDBC"` là alias cho `JdbcTransactionFactory`, không phải một bean Spring có tên JDBC. Tương tự, `MANAGED` là alias cho `ManagedTransactionFactory`, không phải cách viết ngắn để tự bật JTA hoặc `@Transactional`.

Các lớp tương ứng gồm:

| Alias | Factory | Đối tượng giao dịch tạo ra |
| --- | --- | --- |
| `JDBC` | `org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory` | `JdbcTransaction` |
| `MANAGED` | `org.apache.ibatis.transaction.managed.ManagedTransactionFactory` | `ManagedTransaction` |

Bản thân phần tử `<transactionManager>` chọn cơ chế làm việc với giao dịch; ranh giới nghiệp vụ vẫn phải được biểu diễn bằng mã ứng dụng hoặc cấu hình của framework/container.

## 3. So sánh JDBC và MANAGED theo hành vi

| Khía cạnh | JDBC | MANAGED |
| --- | --- | --- |
| Ai quyết định hoàn tất giao dịch trong mô hình dự kiến? | Ứng dụng thông qua phiên MyBatis | Bên quản lý giao dịch bên ngoài |
| MyBatis có gọi JDBC commit/rollback qua đối tượng giao dịch không? | Có, khi điều kiện thực thi tương ứng được đáp ứng | Không, các thao tác này của `ManagedTransaction` không thực hiện JDBC commit/rollback |
| Yêu cầu auto-commit khi mở phiên | Được cơ chế JDBC của MyBatis áp dụng khi lấy kết nối thích hợp | Không được `ManagedTransaction` dùng để tự đặt chế độ auto-commit |
| Cách kết thúc kết nối mặc định | Kết nối được đóng/trả theo cơ chế JDBC và data source | `ManagedTransaction` mặc định vẫn đóng kết nối khi kết thúc |
| Tùy chọn đáng chú ý | `skipSetAutoCommitOnClose` trong phiên bản hỗ trợ | `closeConnection` |
| Ngữ cảnh thường gặp | MyBatis thuần với giao dịch cục bộ | Môi trường có container hoặc bên ngoài thực sự quản lý giao dịch |
| Tự tạo giao dịch phân tán? | Không | Không |

Bảng mô tả trách nhiệm của bản triển khai giao dịch, không có nghĩa toàn bộ lời gọi `SqlSession.commit()` hoặc `SqlSession.rollback()` đều không làm gì khi chọn MANAGED. Các lời gọi ở cấp phiên còn liên quan executor, batch và cache; phần này sẽ được phân tích riêng.

## 4. JDBC: giao dịch được điều khiển qua phiên MyBatis

### 4.1. Cấu hình cơ bản

Ví dụ cấu hình MyBatis thuần dùng H2 trong bộ nhớ:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="UNPOOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:transaction_demo;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/ReservationMapper.xml"/>
  </mappers>
</configuration>
```

Các phụ thuộc cần có là MyBatis và JDBC driver H2 do dự án chọn phiên bản. Thông tin đăng nhập rỗng và nguồn dữ liệu không dùng pool trong ví dụ chỉ phục vụ việc học cục bộ.

Trong cấu hình này, `Environment` kết hợp data source với transaction factory JDBC. Khi phiên cần truy cập dữ liệu, cơ chế giao dịch lấy kết nối và áp dụng các lựa chọn phù hợp, gồm chế độ auto-commit và mức isolation nếu được yêu cầu.

### 4.2. Tắt auto-commit để gom nhiều câu lệnh

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        // Các lời gọi Mapper của cùng đơn vị công việc.
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

`false` yêu cầu không dùng auto-commit trong cách mở phiên JDBC này. Các thay đổi được chấp nhận khi công việc hoàn tất và gọi commit theo luồng thích hợp.

`factory.openSession()` mặc định cũng mở phiên với auto-commit tắt trong cách dùng factory MyBatis thông thường. Viết `false` tường minh có thể giúp người đọc nhìn rõ ý định của ví dụ.

Ngược lại, mở `openSession(true)` khiến việc gom nhiều câu ghi thành một giao dịch nguyên tử không còn được bảo đảm theo mô hình trên. Một câu lệnh đã được auto-commit không thể bị thu hồi bằng rollback của công việc sau đó.

### 4.3. Commit không xảy ra chỉ vì phiên đóng

`close()` kết thúc việc sử dụng phiên và dọn tài nguyên theo cơ chế đã chọn. Không dùng `close()` thay cho quyết định commit của một công việc ghi dữ liệu.

Trong cách dùng JDBC chuẩn, MyBatis xử lý việc hủy thay đổi chưa được chấp nhận theo trạng thái phiên khi đóng, nhưng mã nghiệp vụ vẫn nên thể hiện rõ nhánh commit và nhánh rollback. Tránh phụ thuộc vào một đường dọn dẹp ngầm để diễn đạt nghiệp vụ.

Đồng thời, không thực hiện thay đổi tùy ý trực tiếp trên `Connection` rồi cho rằng mọi thao tác đó đều được MyBatis theo dõi giống các lời gọi Mapper. Khi chia quyền quản lý giữa nhiều tầng, việc nhận biết thay đổi và kết thúc giao dịch dễ bị sai.

## 5. Ví dụ JDBC: giảm tồn kho và tạo phiếu giữ hàng

### 5.1. Bất biến cần giữ

Một yêu cầu giữ hàng phải thực hiện hai việc:

1. Giảm tồn khả dụng của sản phẩm nếu còn đủ.
2. Ghi phiếu giữ hàng.

Nếu ghi phiếu thất bại, tồn kho không được giảm vĩnh viễn. Hai câu SQL phải cùng nằm trong một giao dịch.

Schema minh họa, được tạo trước trong cơ sở dữ liệu kiểm tra:

```sql
CREATE TABLE inventory (
    sku VARCHAR(50) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservation (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL REFERENCES inventory(sku),
    units INTEGER NOT NULL CHECK (units > 0)
);

INSERT INTO inventory (sku, available)
VALUES ('KEYBOARD', 10);
```

### 5.2. Mapper

```java
package com.example.persistence;

import org.apache.ibatis.annotations.Param;

public interface ReservationMapper {
    int decreaseStock(
        @Param("sku") String sku,
        @Param("units") int units
    );

    int insertReservation(
        @Param("reservationId") long reservationId,
        @Param("sku") String sku,
        @Param("units") int units
    );

    Integer findAvailable(@Param("sku") String sku);
}
```

Tài nguyên `mapper/ReservationMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.ReservationMapper">
  <update id="decreaseStock">
    UPDATE inventory
    SET available = available - #{units}
    WHERE sku = #{sku}
      AND available &gt;= #{units}
  </update>

  <insert id="insertReservation">
    INSERT INTO reservation (id, sku, units)
    VALUES (#{reservationId}, #{sku}, #{units})
  </insert>

  <select id="findAvailable" resultType="java.lang.Integer">
    SELECT available
    FROM inventory
    WHERE sku = #{sku}
  </select>
</mapper>
```

Điều kiện số lượng được kiểm tra ngay trong câu cập nhật. Ứng dụng phải kiểm tra số dòng bị thay đổi để biết thao tác có giữ được hàng hay không.

### 5.3. Service sở hữu ranh giới giao dịch

```java
package com.example.service;

import java.util.Objects;
import com.example.persistence.ReservationMapper;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ReservationService {
    private final SqlSessionFactory factory;

    public ReservationService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void reserve(long reservationId, String sku, int units) {
        Objects.requireNonNull(sku, "sku");
        if (sku.trim().isEmpty() || units <= 0) {
            throw new IllegalArgumentException("SKU và số lượng không hợp lệ");
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                ReservationMapper mapper =
                    session.getMapper(ReservationMapper.class);

                if (mapper.decreaseStock(sku, units) != 1) {
                    throw new IllegalStateException("Không đủ hàng hoặc SKU không tồn tại");
                }

                if (mapper.insertReservation(reservationId, sku, units) != 1) {
                    throw new IllegalStateException("Không tạo được phiếu giữ hàng");
                }

                session.commit();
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

Ví dụ chọn `ExecutorType.SIMPLE` để số dòng trả về từ từng lần ghi có thể được kiểm tra trực tiếp. Nếu chuyển sang batch, cần đánh giá kết quả sau khi thực thi batch thay vì giữ nguyên giả định về số dòng trả về tức thời.

Nếu lần đầu giữ hai sản phẩm thành công, tồn khả dụng giảm từ `10` xuống `8`. Nếu một lần gọi khác dùng trùng ID phiếu đã tồn tại, câu insert có thể thất bại sau khi câu giảm tồn đã chạy. Rollback phải đưa tồn khả dụng về mức trước lần gọi thất bại.

Các lỗi kết nối ngay lúc commit có thể khiến phía ứng dụng chưa xác định được kết quả cuối cùng ở cơ sở dữ liệu. Với nghiệp vụ có retry, cần quy tắc xử lý định danh phiếu và tính lặp an toàn; không tự gọi lại toàn bộ công việc mà bỏ qua khả năng lần trước đã commit.

## 6. MANAGED: nhường việc hoàn tất giao dịch cho bên ngoài

### 6.1. Cấu hình thể hiện ý định tích hợp

Ví dụ một environment dùng data source được container cung cấp qua JNDI:

```xml
<environments default="container">
  <environment id="container">
    <transactionManager type="MANAGED">
      <property name="closeConnection" value="false"/>
    </transactionManager>

    <dataSource type="JNDI">
      <property name="data_source" value="java:comp/env/jdbc/AppDS"/>
    </dataSource>
  </environment>
</environments>
```

Đây là phần trích để đặt vào cấu hình hoàn chỉnh, không phải một file XML độc lập. Tên JNDI và chính sách kết nối phải phù hợp container thực tế.

Cấu hình này chỉ phù hợp khi một bên bên ngoài thực sự:

- Xác lập giao dịch bao quanh đơn vị công việc.
- Cung cấp kết nối hoặc proxy kết nối tham gia giao dịch đó.
- Quyết định commit/rollback khi đơn vị công việc kết thúc.
- Quản lý kết thúc tài nguyên theo chính sách đã được thiết kế.

Chỉ đổi `type="JDBC"` thành `type="MANAGED"` trên một data source thông thường không tạo các khả năng trên.

### 6.2. Điều gì không được thực hiện bởi ManagedTransaction?

Trong bản triển khai MANAGED tích hợp của MyBatis, các thao tác commit/rollback của đối tượng giao dịch không gọi JDBC commit/rollback.

Nó cũng không dùng đối số auto-commit của thao tác mở phiên để tự thiết lập lại chế độ auto-commit trên kết nối như cơ chế JDBC. Vì vậy:

```java
factory.openSession(false);
```

không phải bằng chứng đủ để kết luận rằng một cấu hình MANAGED đã có giao dịch nhiều câu lệnh với auto-commit tắt.

Nếu data source trả về một kết nối auto-commit thông thường và không có bên quản lý giao dịch bên ngoài, câu giảm tồn kho có thể đã được chấp nhận trước khi câu tạo phiếu thất bại. Gọi rollback qua cơ chế MANAGED sẽ không thu hồi được thay đổi đó.

### 6.3. Ranh giới nằm ở bên quản lý bên ngoài

Luồng dự kiến là:

```mermaid
sequenceDiagram
    participant O as Bên quản lý giao dịch
    participant A as Đơn vị công việc
    participant M as MyBatis với MANAGED
    participant D as DataSource hoặc kết nối quản lý
    O->>A: Bắt đầu phạm vi giao dịch
    A->>M: Thực thi các Mapper
    M->>D: Lấy kết nối tham gia phạm vi hiện tại
    M->>D: Thực thi SQL
    A-->>O: Kết thúc thành công hoặc lỗi
    O->>D: Hoàn tất hoặc hủy giao dịch theo cơ chế tích hợp
```

Thứ tự dọn các handle phiên và kết nối cụ thể còn phụ thuộc lớp tích hợp. Điều quan trọng là chỉ có một cơ chế rõ ràng sở hữu quyết định hoàn tất giao dịch dữ liệu.

Bài học không giả lập lời gọi `begin/commit` của một container bằng các phương thức không có thật trong MyBatis. API xác lập giao dịch bên ngoài phải đến từ môi trường tích hợp đang dùng.

## 7. closeConnection quyết định điều gì?

`closeConnection` của `ManagedTransactionFactory` điều khiển việc `ManagedTransaction.close()` có đóng kết nối hay không.

| Giá trị | Hành vi dự kiến của ManagedTransaction khi close | Điều cần xác nhận |
| --- | --- | --- |
| `true` | Gọi close trên kết nối được giữ | Container/data source cho phép ứng dụng đóng handle theo cách đó |
| `false` | Không tự gọi close trên kết nối đó | Bên ngoài thực sự sở hữu việc kết thúc và giải phóng tài nguyên |

Giá trị mặc định là `true`. Tên MANAGED không đồng nghĩa MyBatis mặc định giữ nguyên mọi handle kết nối cho container đóng sau.

Không đặt `false` chỉ để tránh một lỗi đóng kết nối mà chưa hiểu bên nào sẽ dọn tài nguyên. Nếu không có chủ sở hữu thay thế, kết nối có thể bị giữ và pool dần hết tài nguyên.

Ngược lại, nhiều môi trường quản lý trả về proxy kết nối và yêu cầu ứng dụng đóng handle sau khi dùng; lời gọi close ở đó không nhất thiết đóng ngay kết nối vật lý hoặc phá giao dịch toàn cục. Vì vậy, chọn giá trị dựa trên hợp đồng của data source/container, không dựa vào tên tùy chọn một cách máy móc.

`closeConnection` không bật/tắt commit, không quyết định isolation và không thay thế cấu hình timeout.

## 8. Vì sao SqlSession.commit với MANAGED không thể gọi là hoàn toàn vô tác dụng?

Cần phân biệt hai lớp gọi:

1. `SqlSession.commit()` đi qua executor và các thành phần của MyBatis.
2. Đối tượng `Transaction` thực hiện phần hoàn tất giao dịch ở tầng kết nối.

Với MANAGED, phần commit của `ManagedTransaction` không gọi JDBC commit. Nhưng lời gọi commit ở cấp phiên vẫn có thể flush các cập nhật batch và tác động tới trạng thái cache của MyBatis.

Tương tự, rollback ở cấp phiên có thể làm sạch trạng thái hoặc hủy các lệnh chưa gửi trong batch, dù phần rollback vật lý ở `ManagedTransaction` không gọi JDBC rollback.

Hệ quả thực hành:

- Không dùng `session.commit()` để thay quyết định commit của container.
- Không dùng `session.rollback()` làm bằng chứng rằng mọi câu SQL đã gửi xuống cơ sở dữ liệu đều bị hủy trong cấu hình MANAGED.
- Không tự chèn commit/rollback ở tầng helper trong một luồng do bên ngoài quản lý.
- Để lớp tích hợp điều phối việc flush, cache và vòng đời phiên phù hợp với giao dịch bên ngoài.

Nếu có cache cấp hai, càng cần một cơ chế tích hợp đúng để vòng đời cache không bị hiểu nhầm là thời điểm giao dịch cơ sở dữ liệu đã hoàn tất. Không tự bật thêm cache để che hoặc xử lý lỗi ranh giới giao dịch.

## 9. Đóng kết nối, auto-commit và pool là các khái niệm khác nhau

### 9.1. close thường là trả handle về pool

Khi dùng data source có pool, gọi `Connection.close()` thường trả kết nối logic về pool. Nó không nhất thiết đóng ngay socket hoặc kết nối vật lý tới máy chủ.

Vì thế, việc MyBatis đóng kết nối có thể là bước giải phóng tài nguyên cần thiết. Không bỏ close chỉ để “tận dụng lại kết nối”; pool đã chịu trách nhiệm tái sử dụng tài nguyên theo hợp đồng của nó.

### 9.2. JDBC có thể khôi phục auto-commit khi đóng

Trong luồng `JdbcTransaction`, MyBatis thông thường có bước đưa kết nối về auto-commit khi kết thúc nếu cần, trước khi đóng/trả kết nối. Đây là hành vi dọn trạng thái kết nối, không phải cách thay thế quyết định commit của nghiệp vụ.

Ở phiên bản MyBatis có hỗ trợ, tùy chọn sau cho phép bỏ bước đặt lại đó:

```xml
<transactionManager type="JDBC">
  <property name="skipSetAutoCommitOnClose" value="true"/>
</transactionManager>
```

Chỉ dùng khi đã hiểu hành vi của driver và pool. Không bật theo thói quen để “nhanh hơn” nếu chưa xác định phần nào chịu trách nhiệm khôi phục trạng thái kết nối trước khi tái sử dụng.

### 9.3. Truyền Connection có sẵn không tự thay chính sách sở hữu

`SqlSessionFactory` có cách mở phiên từ một `Connection` do caller cung cấp. Điều đó không tự chứng minh rằng MyBatis sẽ bỏ qua commit, rollback và close đối với kết nối ấy.

Hành vi vẫn phụ thuộc transaction factory và cơ chế tích hợp được dùng. Không lấy kết nối của một giao dịch bên ngoài rồi mở phiên JDBC trên đó chỉ vì muốn “dùng chung”, nếu chưa xác định rõ quyền kết thúc tài nguyên.

## 10. MyBatis–Spring dùng cơ chế tích hợp riêng

Một nhầm lẫn phổ biến là thấy `@Transactional` rồi đổi XML sang `MANAGED`. MyBatis–Spring có `SpringManagedTransactionFactory`, khác với `ManagedTransactionFactory` tích hợp trong MyBatis core.

Trong cấu hình Spring thông thường, `SqlSessionFactoryBean` dựng factory bằng data source và transaction factory của lớp tích hợp. Cấu hình environment hiệu lực được xác định tại đây; không nên suy ra rằng `<transactionManager>` trong XML là nơi quyết định cuối cùng như khi dùng `SqlSessionFactoryBuilder` thuần.

Các thành phần có vai trò riêng:

| Thành phần | Vai trò trong tích hợp Spring thông thường |
| --- | --- |
| `SqlSessionFactoryBean` | Dựng factory với các thành phần Spring cung cấp |
| `SpringManagedTransactionFactory` | Kết nối vòng đời giao dịch MyBatis với cơ chế Spring |
| `SqlSessionTemplate` | Điều phối việc sử dụng phiên theo tích hợp Spring |
| Spring transaction manager | Quản lý giao dịch tương ứng với data source/cơ chế được cấu hình |
| `@Transactional` | Khai báo ranh giới và thuộc tính giao dịch ở tầng ứng dụng |

Với một data source JDBC cục bộ, dự án có thể dùng transaction manager JDBC của Spring như `DataSourceTransactionManager`. Với giao dịch toàn cục do JTA điều phối, cơ chế tích hợp và transaction manager lại phải phù hợp JTA. `MANAGED` của MyBatis core không tự thay thế các lựa chọn đó.

Service sử dụng Mapper do Spring quản lý có thể có dạng:

```java
@Service
public class SpringReservationService {
    private final ReservationMapper mapper;

    public SpringReservationService(ReservationMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public void reserve(long reservationId, String sku, int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("Số lượng phải dương");
        }
        if (mapper.decreaseStock(sku, units) != 1) {
            throw new IllegalStateException("Không đủ hàng");
        }
        if (mapper.insertReservation(reservationId, sku, units) != 1) {
            throw new IllegalStateException("Không tạo được phiếu");
        }
    }
}
```

Đây là phần thân minh họa khi Mapper, data source, transaction manager và executor thích hợp đã được cấu hình. Không gọi `session.commit`, `rollback` hoặc `close` trên `SqlSessionTemplate` trong service này.

Lời gọi phải đi qua cơ chế giao dịch Spring đã thiết lập. Cần xét trường hợp tự gọi nội bộ, các phương thức không được proxy áp dụng và quy tắc rollback cho từng loại ngoại lệ. Annotation xuất hiện trong mã nguồn chưa đủ chứng minh giao dịch đang hoạt động.

## 11. Những cấu hình tạo cảm giác có giao dịch nhưng thực tế sai

| Tình huống | Vì sao sai hoặc chưa đủ? | Hướng xác định lại ranh giới |
| --- | --- | --- |
| Chọn MANAGED với data source thông thường, không có manager bên ngoài | MyBatis không tự commit/rollback JDBC thay cho manager bị thiếu | Dùng JDBC thuần hoặc thiết lập tích hợp bên ngoài hoàn chỉnh |
| Dùng JDBC nhưng mở auto-commit cho nghiệp vụ hai bước | Câu đầu có thể đã được chấp nhận trước khi câu sau lỗi | Tắt auto-commit và dùng một giao dịch chung |
| Mỗi repository tự mở và commit phiên riêng | Các thao tác không thuộc cùng một giao dịch | Điều phối phiên tại service hoặc dùng transaction framework |
| Một helper commit trên phiên caller truyền vào | Chấp nhận sớm cả thay đổi của công việc bao ngoài | Chủ sở hữu đơn vị công việc quyết định commit |
| Đặt `closeConnection=false` nhưng không ai đóng kết nối | Thiếu chủ sở hữu giải phóng tài nguyên | Kiểm tra hợp đồng vòng đời và nơi đóng thực tế |
| Tự mở factory/phiên thứ hai trong service Spring | Có thể tách khỏi phiên và giao dịch mà Mapper Spring đang dùng | Dùng cấu hình tích hợp và factory dự kiến |
| Thấy `@Transactional` rồi cho rằng mọi cơ sở dữ liệu cùng rollback | Nhiều nguồn dữ liệu cần cơ chế điều phối phù hợp | Xác định manager, nguồn dữ liệu và tài nguyên tham gia |
| Gọi rollback sau lỗi mạng lúc commit rồi kết luận chắc chắn chưa lưu | Kết quả commit có thể chưa xác định từ góc nhìn client | Đối chiếu trạng thái nghiệp vụ và thiết kế retry phù hợp |

Cơ sở dữ liệu cũng phải hỗ trợ giao dịch cho loại bảng và thao tác đang dùng. Không áp dụng kết luận rollback cho mọi DDL hoặc mọi engine lưu trữ mà chưa kiểm tra quy tắc của hệ quản trị.

## 12. Kiểm chứng giao dịch bằng dữ liệu sau khi kết thúc công việc

Không chỉ kiểm tra rằng phương thức `commit()` hoặc `rollback()` được gọi. Điều cần chứng minh là trạng thái dữ liệu quan sát được sau giao dịch.

Với ví dụ giữ hàng, có thể tổ chức các tình huống:

1. **Thành công:** giảm tồn và tạo phiếu đều được nhìn thấy sau khi công việc hoàn tất.
2. **Không đủ hàng:** không có phiếu mới và tồn không thay đổi.
3. **Insert lỗi sau cập nhật:** dùng ID phiếu đã tồn tại để tạo lỗi ràng buộc, rồi xác nhận tồn không bị giảm bởi lần gọi lỗi.
4. **Hai yêu cầu cạnh tranh:** dùng các phiên/kết nối riêng để kiểm tra không bán vượt số lượng theo cơ chế cập nhật có điều kiện.
5. **Đường lỗi:** sau nhiều lần thất bại, pool vẫn trả được kết nối cho các công việc mới.

Đọc xác minh từ một phiên mới hoặc phạm vi giao dịch độc lập thích hợp. Không dùng một object đang có trong local cache làm bằng chứng thay đổi đã được commit xuống cơ sở dữ liệu.

Với MANAGED, kiểm tra phải đi qua manager/container thật: bắt đầu phạm vi bên ngoài, thực hiện Mapper, gây lỗi, để manager kết thúc giao dịch rồi đọc lại dữ liệu ở phạm vi mới. Chỉ dựng một factory MANAGED trong kiểm thử thuần mà không có manager không kiểm tra được cam kết tích hợp.

Có thể quan sát loại transaction factory hiệu lực:

```java
String transactionFactoryType = factory.getConfiguration()
    .getEnvironment()
    .getTransactionFactory()
    .getClass()
    .getName();

System.out.println(transactionFactoryType);
```

Thông tin này giúp phát hiện đang chạy nhầm cấu hình. Nó không chứng minh một giao dịch bên ngoài đã bắt đầu hoặc kết nối đã được enlist vào giao dịch toàn cục.

## 13. Quy trình chọn cơ chế cho một dự án

### Bước 1: Xác định ai sở hữu đơn vị công việc

Nếu ứng dụng Java thuần tự mở phiên và muốn tự quyết định commit/rollback cho một cơ sở dữ liệu JDBC, `JDBC` thường là lựa chọn trực tiếp.

Nếu container quản lý giao dịch, xác định API/cơ chế của container và hợp đồng data source trước khi chọn MANAGED hoặc lớp tích hợp tương ứng.

Nếu dùng Spring, đi theo cơ chế MyBatis–Spring đã được dự án thiết lập và xác nhận transaction manager hiệu lực.

### Bước 2: Xác định ai sở hữu kết nối

Ghi rõ nơi lấy kết nối, ý nghĩa close trên handle và bên chịu trách nhiệm giải phóng cuối cùng. Chỉ chọn `closeConnection=false` khi quyền sở hữu thực tế yêu cầu như vậy.

### Bước 3: Xác định phạm vi nguyên tử

Các Mapper liên quan phải cùng tham gia phạm vi giao dịch dự kiến. Nhiều câu lệnh nằm trong cùng một phương thức Java chưa đủ nếu mỗi câu lại được chạy qua một phiên tự mở riêng.

### Bước 4: Kiểm tra đường thất bại

Tạo một lỗi sau thao tác ghi đầu tiên và xác minh dữ liệu sau khi kết thúc. Bằng chứng này có giá trị hơn việc chỉ thấy log khởi tạo factory thành công.

### Bước 5: Tách các hệ thống ngoài giao dịch JDBC

Email, lời gọi HTTP và thông báo ra ngoài không tự bị JDBC rollback. Nếu cần đồng bộ dữ liệu với sự kiện, thiết kế thêm cơ chế phù hợp như outbox, thay vì cho rằng chọn MANAGED sẽ tự giải quyết mọi tác dụng phụ.

## 14. Bài tập củng cố

### Bài tập 1: Đánh giá MANAGED không có container

Một chương trình console chọn MANAGED, dùng kết nối JDBC auto-commit và không có manager bên ngoài. Sau câu UPDATE thành công, câu INSERT lỗi. Gọi `session.rollback()` có bảo đảm hủy UPDATE không?

**Gợi ý:** không. ManagedTransaction không gọi JDBC rollback; hơn nữa UPDATE đã có thể auto-commit trước đó.

### Bài tập 2: Phân biệt closeConnection với commit

Đặt `closeConnection=false` có khiến MANAGED bắt đầu giữ nhiều câu SQL trong một giao dịch không?

**Gợi ý:** không. Tùy chọn chỉ ảnh hưởng lời gọi close của ManagedTransaction; ranh giới giao dịch và chế độ kết nối vẫn cần được bên có trách nhiệm quản lý.

### Bài tập 3: Tìm bằng chứng rollback

Trong ví dụ giữ hàng, hãy mô tả một tình huống mà câu giảm tồn đã chạy nhưng câu tạo phiếu lỗi, cùng cách kiểm tra dữ liệu sau đó.

**Gợi ý:** chuẩn bị một ID phiếu đã tồn tại, gọi lại với ID đó, để giao dịch kết thúc theo nhánh lỗi, rồi dùng phiên mới đọc tồn và số phiếu. Tồn phải bằng giá trị trước lần gọi lỗi.

### Bài tập 4: Phân biệt hai lớp MANAGED

`ManagedTransactionFactory` của MyBatis core có phải là `SpringManagedTransactionFactory` không? Có nên đổi XML sang MANAGED để sửa mọi lỗi `@Transactional` không?

**Gợi ý:** đây là các lớp khác nhau. Phải kiểm tra cấu hình MyBatis–Spring, factory, data source, transaction manager và đường gọi qua proxy trước.

### Bài tập 5: Hiểu commit ở cấp phiên

Với MANAGED và executor batch, `SqlSession.commit()` không gọi JDBC commit. Có thể kết luận lời gọi này không ảnh hưởng gì không?

**Gợi ý:** không. Cấp phiên/executor còn có công việc như flush batch và quản lý cache. Cần để lớp tích hợp điều phối đúng vòng đời thay vì gọi thủ công theo suy đoán.

## 15. Những điểm cần ghi nhớ

`JDBC` và `MANAGED` thể hiện hai cách phân chia trách nhiệm. JDBC phù hợp khi MyBatis thuần điều khiển giao dịch cục bộ qua phiên; MANAGED nhường việc hoàn tất giao dịch cơ sở dữ liệu cho một bên quản lý thực sự tồn tại bên ngoài.

Quản lý commit/rollback và quản lý close là hai quyết định liên quan nhưng khác nhau. Luôn xác định chủ sở hữu giao dịch, chủ sở hữu kết nối và phạm vi của các Mapper cùng tham gia công việc.

Trong ứng dụng có Spring hoặc container, dùng đúng lớp tích hợp và kiểm tra cấu hình hiệu lực. Kết luận cuối cùng phải dựa trên dữ liệu sau đường thành công và đường lỗi, không chỉ dựa vào tên transaction manager trong XML.