# Vai trò của MyBatis-Spring trong ứng dụng

MyBatis-Spring là lớp tích hợp giúp MyBatis làm việc theo cách quản lý tài nguyên, dependency injection và giao dịch của Spring. Nó cho phép mã nghiệp vụ gọi Mapper được inject như một bean, trong khi hạ tầng chọn `SqlSession`, dùng kết nối phù hợp và giải phóng tài nguyên theo vòng đời giao dịch.

MyBatis vẫn chịu trách nhiệm thực thi SQL do lập trình viên viết, ánh xạ tham số và chuyển kết quả về đối tượng Java. MyBatis-Spring kết nối cơ chế đó với Spring để ứng dụng không phải tự điều phối phiên và kết nối trong mỗi phương thức nghiệp vụ.

## 1. Vấn đề khi dùng MyBatis trực tiếp trong một ứng dụng Spring

Với MyBatis thuần, mã gọi thường tự mở phiên và quản lý giao dịch:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);

    mapper.debit(fromId, amount);
    mapper.credit(toId, amount);

    session.commit();
}
```

Mã đầy đủ còn phải xử lý lỗi và rollback phù hợp. Cách này có thể hợp lý trong một chương trình Java nhỏ tự điều phối một đơn vị công việc, nhưng gây khó khăn nếu mỗi repository trong ứng dụng Spring tự mở một phiên riêng.

Ví dụ service gọi hai repository, mỗi repository tự mở phiên và commit. Nếu repository đầu thành công nhưng repository sau thất bại, một `@Transactional` ở service không tự bảo đảm rằng hai giao dịch do các repository tự tạo đã trở thành một giao dịch chung.

Vấn đề cần giải quyết là làm cho các thao tác dữ liệu của cùng một đơn vị nghiệp vụ tham gia đúng giao dịch do Spring quản lý, đồng thời tránh lặp lại mã mở/đóng phiên và xử lý tài nguyên.

## 2. MyBatis-Spring cung cấp những gì?

| Nhu cầu | Thành phần tích hợp | Kết quả đối với mã ứng dụng |
|---|---|---|
| Tạo factory từ cấu hình Spring | `SqlSessionFactoryBean` | Factory dùng nguồn dữ liệu, Mapper và cấu hình được khai báo trong Spring |
| Sử dụng phiên an toàn trong nhiều lời gọi | `SqlSessionTemplate` | Chọn phiên theo ngữ cảnh giao dịch và quản lý vòng đời phiên |
| Đưa Mapper interface vào container | `MapperFactoryBean`, `@MapperScan` | Inject Mapper trực tiếp vào service |
| Tham gia giao dịch Spring | Cơ chế tích hợp transaction của MyBatis-Spring | Các lời gọi phù hợp có thể cùng dùng kết nối và phiên gắn với giao dịch |
| Thống nhất cách xử lý lỗi dữ liệu | Cơ chế dịch exception | Nhiều lỗi truy cập dữ liệu được biểu diễn bằng hệ `DataAccessException` của Spring |

Đây là các phần của cùng một đường thực thi:

```text
Service của Spring
    |
    +-- Mapper proxy được inject
            |
            +-- SqlSessionTemplate
                    |
                    +-- SqlSession phù hợp với giao dịch hiện tại
                            |
                            +-- Executor / JDBC
                                    |
                                    +-- kết nối từ DataSource
```

Nếu có giao dịch Spring hoạt động và tài nguyên được cấu hình đúng, phiên cùng kết nối có thể được gắn với giao dịch đó. Nếu không có giao dịch bao ngoài, template vẫn thực hiện quản lý tài nguyên cho lời gọi nhưng không tạo ra một giao dịch nghiệp vụ chung cho nhiều lời gọi độc lập.

## 3. Ranh giới trách nhiệm giữa ba lớp

### 3.1. MyBatis

MyBatis thực hiện những công việc gắn với truy vấn và ánh xạ:

- Tìm mapped statement theo Mapper và phương thức được gọi.
- Xây dựng SQL động, bind tham số và sử dụng `TypeHandler`.
- Thực thi statement và ánh xạ kết quả qua `resultType` hoặc `resultMap`.
- Quản lý các cơ chế Executor, batch và cache theo cấu hình MyBatis.

### 3.2. Spring

Spring cung cấp container bean, dependency injection và hạ tầng giao dịch. Trong luồng giao dịch khai báo thông thường, proxy giao dịch bao quanh phương thức service và quyết định commit hoặc rollback theo kết quả thực thi cùng các quy tắc cấu hình.

### 3.3. MyBatis-Spring

MyBatis-Spring đưa hai cơ chế trên vào cùng vòng đời. Nó không tự sinh SQL nghiệp vụ thay cho Mapper và cũng không tự xác định thao tác nào cần nằm trong một giao dịch. Người viết ứng dụng vẫn phải chọn ranh giới service và transaction manager phù hợp.

Ví dụ, có MyBatis-Spring trong classpath không khiến mọi phương thức Java tự trở thành `@Transactional`. Tương tự, thêm `@Transactional` không sửa được việc Mapper và transaction manager đang dùng hai nguồn dữ liệu khác nhau.

## 4. Các bean chính và cách liên kết

Một cấu hình điển hình có quan hệ sau:

```text
DataSource
    +-- SqlSessionFactoryBean --> SqlSessionFactory
    |                                |
    |                                +-- SqlSessionTemplate
    |                                        |
    |                                        +-- Mapper proxy
    |
    +-- transaction manager
```

### 4.1. SqlSessionFactoryBean

Đây là một `FactoryBean` của Spring dùng để tạo `SqlSessionFactory`. Nó nhận `DataSource`, các tài nguyên Mapper XML và những thiết lập MyBatis cần thiết.

`SqlSessionFactoryBean` là thành phần tạo factory; factory được tạo ra mới là đối tượng dùng để mở các phiên MyBatis. Hai tên gần giống nhau nhưng không có cùng vai trò.

### 4.2. SqlSessionTemplate

`SqlSessionTemplate` triển khai API `SqlSession` và là thành phần có thể dùng chung trong ứng dụng Spring. Nó điều phối phiên thực tế cho từng lời gọi theo ngữ cảnh giao dịch.

Không nên hiểu rằng một template singleton chứa đúng một `SqlSession` trực tiếp được chia sẻ cho mọi luồng. `SqlSession` dùng trực tiếp không an toàn để chia sẻ tùy tiện giữa các luồng; template giải quyết việc chọn và quản lý phiên phù hợp ở phía sau.

Mã ứng dụng thường không cần inject template nếu chỉ thao tác qua Mapper. Mapper proxy đã sử dụng cơ chế này để thực hiện lời gọi.

### 4.3. MapperFactoryBean và Mapper scan

Một interface Mapper không có lớp triển khai viết tay nhưng vẫn có thể được đăng ký thành bean nhờ `MapperFactoryBean`. `@MapperScan` giúp đăng ký cả nhóm interface trong package.

Kết quả là service có thể dùng constructor injection:

```java
public AccountService(AccountMapper accountMapper) {
    this.accountMapper = accountMapper;
}
```

Việc inject thành công chưa chứng minh statement SQL đã được nạp đúng. Namespace, statement ID và vị trí Mapper XML vẫn phải khớp cấu hình MyBatis.

## 5. Ví dụ cấu hình Java với Spring

Giả sử ứng dụng đã có một bean `DataSource` và các thư viện MyBatis, MyBatis-Spring, Spring JDBC cùng hạ tầng Spring tương thích với nhau. Cấu hình dưới đây minh họa cách liên kết các thành phần, không chứa thông tin kết nối riêng của môi trường.

```java
package example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
        basePackages = "example.persistence",
        sqlSessionTemplateRef = "sqlSessionTemplate"
)
public class PersistenceConfig {

    @Bean
    public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);
        factoryBean.setMapperLocations(
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mapper/**/*.xml")
        );
        return factoryBean.getObject();
    }

    @Bean
    public SqlSessionTemplate sqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory);
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Điểm cốt lõi của ví dụ là factory và transaction manager nhận cùng `DataSource`. Trong ứng dụng có nhiều nguồn dữ liệu, cần chọn bean tường minh bằng tên hoặc qualifier thay vì để cấu hình mơ hồ.

`SqlSessionFactoryBean` có cơ chế tích hợp transaction phù hợp với Spring theo mặc định. Không tự thay bằng một chiến lược giao dịch độc lập rồi kỳ vọng `@Transactional` vẫn điều phối giống cấu hình tích hợp.

Ví dụ trên dùng khai báo bean tường minh để thấy rõ quan hệ. Với Spring Boot starter, nhiều bean tương ứng có thể được tự cấu hình; hai cách này không phải yêu cầu cộng dồn tất cả khai báo vào cùng một ứng dụng.

## 6. Ví dụ Mapper và service có giao dịch

### 6.1. Mapper chỉ mô tả thao tác dữ liệu

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    int debit(@Param("id") long id,
              @Param("amount") BigDecimal amount);

    int credit(@Param("id") long id,
               @Param("amount") BigDecimal amount);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
        PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.AccountMapper">

    <update id="debit">
        UPDATE account
        SET balance = balance - #{amount}
        WHERE id = #{id}
          AND balance &gt;= #{amount}
    </update>

    <update id="credit">
        UPDATE account
        SET balance = balance + #{amount}
        WHERE id = #{id}
    </update>

</mapper>
```

Điều kiện kiểm tra số dư được viết ngay trong SQL ghi. MyBatis-Spring không thêm điều kiện này thay cho lập trình viên; nó giúp các thao tác ghi tham gia đúng giao dịch đã khai báo.

### 6.2. Service xác định đơn vị nghiệp vụ

```java
package example.service;

import java.math.BigDecimal;

import example.persistence.AccountMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountService {
    private final AccountMapper accountMapper;

    public AccountService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Số tiền phải lớn hơn 0");
        }
        if (fromId == toId) {
            throw new IllegalArgumentException("Hai tài khoản phải khác nhau");
        }

        if (accountMapper.debit(fromId, amount) != 1) {
            throw new IllegalStateException(
                    "Không thể trừ tiền từ tài khoản nguồn");
        }

        if (accountMapper.credit(toId, amount) != 1) {
            throw new IllegalStateException(
                    "Không thể cộng tiền vào tài khoản đích");
        }
    }
}
```

Giả sử phương thức được gọi qua proxy Spring và cả hai statement dùng cùng tài nguyên giao dịch:

```text
Bắt đầu giao dịch Spring
    |
    +-- debit --> dùng phiên/kết nối gắn với giao dịch
    |
    +-- credit --> tham gia cùng giao dịch
    |
    +-- cả hai thành công --> commit
    |
    +-- có lỗi khiến giao dịch rollback --> hủy thay đổi chưa commit
```

Nếu trừ tiền thành công nhưng cộng tiền không cập nhật được dòng nào, service ném `IllegalStateException`. Đây là runtime exception, nên với quy tắc mặc định giao dịch Spring sẽ rollback.

Đây là ví dụ minh họa ranh giới giao dịch, chưa phải toàn bộ thiết kế của một hệ thống chuyển tiền. Hợp đồng số tiền, cơ chế đồng thời và các ràng buộc cơ sở dữ liệu vẫn do ứng dụng thiết kế theo yêu cầu.

## 7. Không có @Transactional thì điều gì xảy ra?

Mapper vẫn có thể thực thi qua `SqlSessionTemplate` khi không có giao dịch Spring bao ngoài. Template vẫn quản lý phiên và tài nguyên cho lời gọi đó; các thao tác ngoài giao dịch Spring được hoàn tất theo cơ chế của template.

Tuy nhiên, hai lời gọi độc lập không tự trở thành một giao dịch nghiệp vụ chung:

```java
public void transferWithoutTransaction(...) {
    accountMapper.debit(...);
    accountMapper.credit(...);
}
```

Nếu lần ghi đầu đã được hoàn tất và lần ghi sau thất bại, không thể chỉ dựa vào MyBatis-Spring để đảo ngược lần ghi đầu. Ranh giới giao dịch cần được đặt ở service bao quanh cả hai thao tác.

Vì vậy, “có tích hợp Spring” và “đơn vị nghiệp vụ đang chạy trong một giao dịch” là hai điều cần kiểm tra riêng.

## 8. Dịch exception giúp service bớt phụ thuộc JDBC

MyBatis-Spring có cơ chế dịch nhiều lỗi truy cập dữ liệu sang hệ `DataAccessException` của Spring. Ví dụ lỗi vi phạm ràng buộc hoặc lỗi truy cập SQL có thể được trình bày theo loại exception quen thuộc trong hệ sinh thái Spring.

Điều này giúp các repository dùng công nghệ truy cập dữ liệu khác nhau có cách biểu diễn lỗi nhất quán hơn. Mức độ phân loại cụ thể còn phụ thuộc lỗi gốc, driver và thông tin mà cơ chế dịch exception nhận được.

Không nên bắt mọi exception rồi chỉ ghi log và trả thành công:

```java
try {
    accountMapper.credit(toId, amount);
} catch (RuntimeException ex) {
    // Nếu nuốt lỗi rồi tiếp tục, proxy giao dịch có thể không thấy thất bại.
}
```

Khi lỗi cần làm toàn bộ đơn vị nghiệp vụ thất bại, hãy truyền lỗi ra ngoài hoặc đánh dấu rollback theo chính sách phù hợp. Dịch exception không thay thế quyết định nghiệp vụ về việc lỗi nào cần rollback.

## 9. Những điều tích hợp không tự giải quyết

### 9.1. Self-invocation và proxy giao dịch

Trong cơ chế proxy Spring thông thường, một phương thức trong cùng đối tượng gọi trực tiếp một phương thức khác có `@Transactional` không đi qua proxy bên ngoài theo cách một lời gọi từ bean khác thực hiện.

Nếu kỳ vọng giao dịch được tạo ở phương thức bị gọi nội bộ, cần xem lại ranh giới bean và cách gọi. Không kết luận giao dịch đã hoạt động chỉ vì annotation có mặt trong mã nguồn.

### 9.2. Checked exception và quy tắc rollback

Quy tắc rollback mặc định của Spring không coi mọi checked exception giống runtime exception. Khi nghiệp vụ dùng checked exception để báo thất bại cần rollback, cấu hình quy tắc phù hợp, chẳng hạn `rollbackFor` cho loại lỗi cụ thể.

### 9.3. Nhiều DataSource

Nếu Mapper dùng factory của nguồn dữ liệu A nhưng `@Transactional` chọn transaction manager của B, các thao tác không mặc nhiên cùng nằm trong giao dịch mong muốn. Cần liên kết Mapper scan, template/factory và transaction manager đúng với nhau.

### 9.4. Chuyển sang luồng khác

Ngữ cảnh giao dịch gắn với luồng không tự đi theo một tác vụ được tự tạo bằng executor hoặc một cơ chế bất đồng bộ khác. Không truyền một `SqlSession` trực tiếp sang luồng khác để cố giữ giao dịch.

### 9.5. SQL, ánh xạ và hiệu năng

MyBatis-Spring không tự sửa N+1, thêm index, viết `JOIN`, thay đổi `resultMap` hay chọn batch size tốt nhất. Nó tạo nền tảng quản lý phiên và giao dịch; SQL cùng chiến lược truy cập dữ liệu vẫn cần được thiết kế và đo đạc.

## 10. Quan hệ với cache và batch

Phiên thực tế được gắn với giao dịch có thể làm nhiều lời gọi Mapper trong cùng service chia sẻ local cache. Vì vậy, cùng statement và tham số có thể không chạy SQL lần hai trong cùng giao dịch khi dùng phạm vi cache mặc định.

Nếu kiểm thử cache cấp hai, cần tạo các phiên hoặc giao dịch độc lập để không nhầm cache cấp một với cache dùng chung. Không cố giữ một phiên lâu dài trong singleton để tận dụng cache.

Với batch, việc Mapper được inject không có nghĩa mọi lệnh ghi tự chuyển sang `ExecutorType.BATCH`. Loại Executor và thời điểm flush phải được cấu hình, điều phối phù hợp; không đổi tùy tiện loại Executor giữa các lời gọi đang tham gia cùng một phiên giao dịch.

Những cơ chế này vẫn là của MyBatis, nhưng cách chúng hoạt động trong ứng dụng phụ thuộc vòng đời phiên mà MyBatis-Spring quản lý.

## 11. MyBatis-Spring và Spring Boot starter

MyBatis-Spring là thư viện tích hợp nền tảng. MyBatis Spring Boot starter giúp tự cấu hình nhiều thành phần dựa trên bean, thuộc tính và thư viện hiện diện trong một ứng dụng Boot.

| Thành phần | Vai trò |
|---|---|
| MyBatis | SQL, tham số, ánh xạ kết quả, Executor và cache |
| MyBatis-Spring | Bean Mapper, phiên gắn với Spring và phối hợp giao dịch |
| MyBatis Spring Boot starter | Đóng gói phụ thuộc và tự cấu hình thuận tiện cho ứng dụng Boot |

Có thể dùng MyBatis-Spring trong ứng dụng Spring không dùng Boot. Khi dùng Boot starter, vẫn cần hiểu các bean bên dưới để chẩn đoán lỗi thiếu Mapper, XML không được nạp hoặc chọn sai nguồn dữ liệu.

Chọn phiên bản thư viện phù hợp với phiên bản Spring và Java của dự án. Không xem mọi thế hệ starter, Spring và MyBatis-Spring là có thể ghép tùy ý với nhau.

## 12. Kiểm chứng tích hợp bằng hành vi

Một kiểm thử tích hợp có ý nghĩa nên xác nhận cả bean lẫn kết quả giao dịch:

- Mapper được inject và gọi được statement SQL thực tế.
- Factory và transaction manager cùng dùng nguồn dữ liệu mong muốn.
- Hai lệnh ghi thành công thì dữ liệu cuối cùng đúng.
- Lệnh ghi đầu thành công nhưng bước sau ném runtime exception thì thay đổi đầu bị rollback.
- Lời gọi đi qua proxy giao dịch thực sự, không chỉ gọi trực tiếp đối tượng service tự tạo bằng `new`.

Khi kiểm tra rollback, nên đọc lại bằng giao dịch hoặc kết nối phù hợp sau khi đơn vị nghiệp vụ đã kết thúc. Một kiểm thử tự bao mọi thao tác trong giao dịch của test có thể làm ranh giới giao dịch khác môi trường chạy thật.

Khi lỗi xảy ra, hãy kiểm tra lần lượt ba mối liên kết: service có giao dịch không, Mapper dùng factory/template nào và transaction manager quản lý `DataSource` nào. Cách truy vết này thường giải thích vấn đề nhanh hơn việc chỉ nhìn vào một annotation hoặc một dòng SQL.

## 13. Nguyên tắc sử dụng trong mã ứng dụng

Service nên mô tả đơn vị công việc và ranh giới giao dịch; Mapper nên mô tả thao tác SQL cùng ánh xạ dữ liệu. Để MyBatis-Spring chọn, đồng bộ và giải phóng phiên theo cơ chế tích hợp.

Khi sự phân công này được giữ rõ ràng, mã nghiệp vụ có thể tập trung vào trình tự xử lý và điều kiện thành công, còn các thao tác Mapper tham gia đúng tài nguyên giao dịch của Spring. Từ nền tảng đó, ứng dụng tiếp tục kiểm soát SQL, kết quả ánh xạ, cache và batch theo nhu cầu cụ thể.
