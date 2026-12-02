# Kiểm chứng cache khi hai phiên lần lượt đọc và cập nhật

Một phiên đã đọc người dùng trước khi phiên khác cập nhật có thể tiếp tục nhận giá trị cũ. Nhưng nguyên nhân có thể là local cache, cache cấp hai hoặc snapshot transaction. Chỉ nhìn vào giá trị trả về không đủ để biết tầng nào đã quyết định kết quả.

Bài thực hành này dùng hai `SqlSession` A và B, một bản ghi có version và một bộ đếm lời gọi đọc JDBC. Ta sẽ kiểm chứng riêng local cache, cache cấp hai, commit, rollback và cập nhật trực tiếp không đi qua mapper.

Bài thuộc chương **Thực hành tổng hợp** của **MYBATIS**. Ví dụ dùng MyBatis thuần, JUnit 5 và H2 trong bộ nhớ để lịch thực thi dễ quan sát. Các kết luận về database hoặc driver sản phẩm cần được kiểm tra lại trong môi trường tương ứng.

## 1. Những điều cần chứng minh

Bốn thí nghiệm:

| Thí nghiệm | Câu hỏi |
|---|---|
| L1 | A có tái sử dụng kết quả sau khi B cập nhật và commit không? |
| L2 | A công bố cache, B đọc từ cache rồi cập nhật: A có thấy thay đổi sau commit không? |
| Rollback | B cập nhật rồi rollback có làm dữ liệu hoặc cache công bố sai không? |
| Writer ngoài mapper | Ghi qua JDBC trực tiếp có tự làm cache namespace bị invalidation không? |

Mỗi thí nghiệm tạo database và factory mới để trạng thái cache của thí nghiệm trước không làm sai kết luận.

Hai nguyên tắc quan trọng:

1. Cùng một kết quả không chứng minh cache hit, vì database có thể vừa trả lại cùng dữ liệu.
2. Không có log SQL chưa chắc là cache hit, vì có thể cấu hình logger chưa đúng.

Vì vậy, bài dùng cả assertion dữ liệu lẫn bộ đếm số lần đọc thực sự đi tới `StatementHandler.query`.

## 2. Cố định phạm vi transaction để tránh nhầm nguyên nhân

Các session trong bài được mở với `READ_COMMITTED`:

```java
factory.openSession(TransactionIsolationLevel.READ_COMMITTED);
```

Mục tiêu là để một câu đọc JDBC mới có thể nhìn thấy cập nhật đã commit của session khác trong môi trường thử nghiệm này. Nếu dùng một mức cô lập giữ snapshot lâu hơn, đọc lại sau khi clear local cache vẫn có thể thấy phiên bản cũ do database, không phải do MyBatis còn giữ cache.

Bài dùng các session không auto-commit và tự gọi commit hoặc rollback. Đây là một phòng thí nghiệm MyBatis thuần, không đặt các lệnh commit thủ công này vào một `SqlSessionTemplate` do Spring quản lý.

## 3. Tạo đối tượng có thể dùng với cache đọc ghi

Cache cấp hai trong bài dùng `readOnly=false`, nên đối tượng kết quả cần phù hợp Java serialization.

```java
package example.cache;

import java.io.Serializable;

public class UserSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String displayName;
    private Long version;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }
}
```

`version` giúp phân biệt dữ liệu trước và sau cập nhật mà không phụ thuộc độ chính xác đồng hồ. Nó tăng trong cùng câu update với dữ liệu cần thay đổi.

Không sửa đối tượng trả về để tạo tình huống cập nhật. Ta muốn kiểm tra ghi database qua mapper hoặc JDBC, không phải kiểm tra việc sửa một tham chiếu Java trong local cache.

## 4. Tạo một mapper có hai đường đọc

```java
package example.cache;

import org.apache.ibatis.annotations.Param;

public interface CacheProbeMapper {
    UserSnapshot findLocal(@Param("userId") long userId);

    UserSnapshot findShared(@Param("userId") long userId);

    int rename(
            @Param("userId") long userId,
            @Param("name") String name);
}
```

XML tài nguyên kiểm thử tại `example/cache/CacheProbeMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.cache.CacheProbeMapper">

    <cache eviction="LRU" size="32" readOnly="false"/>

    <resultMap id="snapshotMap" type="example.cache.UserSnapshot">
        <id property="id" column="id"/>
        <result property="displayName" column="display_name"/>
        <result property="version" column="row_version"/>
    </resultMap>

    <select id="findLocal"
            resultMap="snapshotMap"
            useCache="false">
        SELECT id, display_name, row_version
        FROM cache_user
        WHERE id = #{userId,jdbcType=BIGINT}
    </select>

    <select id="findShared"
            resultMap="snapshotMap"
            useCache="true">
        SELECT id, display_name, row_version
        FROM cache_user
        WHERE id = #{userId,jdbcType=BIGINT}
    </select>

    <update id="rename" flushCache="true">
        UPDATE cache_user
        SET display_name = #{name,jdbcType=VARCHAR},
            row_version = row_version + 1
        WHERE id = #{userId,jdbcType=BIGINT}
    </update>

</mapper>
```

Hai statement đọc có SQL tương đương nhưng khác ID và chính sách L2:

- `findLocal` không dùng L2, nhưng vẫn có thể dùng local cache.
- `findShared` được phép dùng L2 của namespace.

Cache key có statement ID, nên không dùng kết quả từ `findLocal` để kết luận rằng `findShared` đã cache hit. Trong mỗi phép kiểm tra cache hit, ta lặp lại đúng cùng statement và tham số.

Không khai báo `flushInterval` để các thí nghiệm không bị một lần hết khoảng dọn cache xen vào kết quả mong đợi.

## 5. Đếm lần đọc đi tới JDBC

```java
package example.cache;

import java.sql.Statement;
import java.util.concurrent.atomic.AtomicInteger;

import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;

@Intercepts({
    @Signature(
        type = StatementHandler.class,
        method = "query",
        args = {Statement.class, ResultHandler.class}
    )
})
public final class SelectCounter implements Interceptor {

    private final AtomicInteger count = new AtomicInteger();

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        count.incrementAndGet();
        return invocation.proceed();
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    public int value() {
        return count.get();
    }
}
```

Bộ đếm tăng khi đường đọc của statement handler thực sự được gọi. Trong các test không có lỗi dưới đây, nó cho biết có bao nhiêu lần truy vấn đã đi tới tầng đó.

Nó không đếm các câu SQL setup chạy trực tiếp qua JDBC, không đo latency và không bao phủ mọi API như cursor. Phạm vi này đủ cho các mapper select thông thường của bài.

`AtomicInteger` giúp bộ đếm có hành vi rõ nếu sau này thêm thí nghiệm nhiều luồng. Các thí nghiệm hiện tại vẫn thực hiện theo thứ tự tường minh để cô lập cơ chế cache.

## 6. Chuẩn bị factory và database riêng cho từng test

Các dependency kiểm thử cần có MyBatis, JUnit Jupiter và H2 với phiên bản phù hợp dự án. Không cần Spring cho lớp kiểm thử này.

Khung test dưới đây tạo một database H2 mới, giữ một connection để database trong bộ nhớ tồn tại suốt test, rồi đóng nó sau khi các session đã được đóng.

```java
package example.cache;

import java.io.Reader;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;

import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.LocalCacheScope;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.session.TransactionIsolationLevel;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

class TwoSessionCacheTest {

    private UnpooledDataSource dataSource;
    private Connection keeper;
    private SqlSessionFactory factory;
    private SelectCounter counter;

    @BeforeEach
    void setUp() throws Exception {
        dataSource = new UnpooledDataSource(
                "org.h2.Driver",
                "jdbc:h2:mem:cache_" + UUID.randomUUID(),
                "sa",
                "");

        keeper = dataSource.getConnection();
        keeper.setAutoCommit(true);
        try (Statement statement = keeper.createStatement()) {
            statement.executeUpdate(
                    "CREATE TABLE cache_user ("
                    + "id BIGINT PRIMARY KEY, "
                    + "display_name VARCHAR(100) NOT NULL, "
                    + "row_version BIGINT NOT NULL)");
            statement.executeUpdate(
                    "INSERT INTO cache_user VALUES (1, 'before', 1)");
        }

        Environment environment = new Environment(
                "cache-lab",
                new JdbcTransactionFactory(),
                dataSource);
        Configuration configuration = new Configuration(environment);
        configuration.setCacheEnabled(true);
        configuration.setLocalCacheScope(LocalCacheScope.SESSION);

        counter = new SelectCounter();
        configuration.addInterceptor(counter);

        String resource = "example/cache/CacheProbeMapper.xml";
        try (Reader reader = Resources.getResourceAsReader(resource)) {
            new XMLMapperBuilder(
                    reader,
                    configuration,
                    resource,
                    configuration.getSqlFragments())
                    .parse();
        }

        factory = new SqlSessionFactoryBuilder().build(configuration);
    }

    @AfterEach
    void tearDown() throws SQLException {
        if (keeper != null) {
            keeper.close();
        }
    }

    private SqlSession openSession() {
        return factory.openSession(
                TransactionIsolationLevel.READ_COMMITTED);
    }

    private String readNameWithJdbc() throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "SELECT display_name FROM cache_user WHERE id = ?")) {
            statement.setLong(1, 1L);
            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    throw new IllegalStateException("Fixture is missing");
                }
                return resultSet.getString(1);
            }
        }
    }

    // Thêm các phương thức @Test ở những phần tiếp theo vào lớp này.
}
```

Parser XML liên kết namespace với interface mapper tương ứng. Tên đầy đủ trong `namespace` phải khớp `example.cache.CacheProbeMapper` và class đó phải có trên classpath kiểm thử.

Các session trong mỗi test dùng try-with-resources. Connection `keeper` không tham gia transaction của A hoặc B; nó chỉ giữ database trong bộ nhớ tồn tại để các session có thể mở các connection riêng.

## 7. Thí nghiệm 1: local cache còn giá trị cũ sau commit của B

Thêm phương thức sau vào lớp test:

```java
@Test
void localCacheIsScopedToSession() {
    try (SqlSession a = openSession();
         SqlSession b = openSession()) {
        CacheProbeMapper reader = a.getMapper(CacheProbeMapper.class);
        CacheProbeMapper writer = b.getMapper(CacheProbeMapper.class);

        UserSnapshot first = reader.findLocal(1L);
        assertEquals("before", first.getDisplayName());
        assertEquals(Long.valueOf(1L), first.getVersion());
        assertEquals(1, counter.value());

        assertEquals(1, writer.rename(1L, "after"));
        b.commit();

        UserSnapshot second = reader.findLocal(1L);
        assertSame(first, second);
        assertEquals("before", second.getDisplayName());
        assertEquals(Long.valueOf(1L), second.getVersion());
        assertEquals(1, counter.value());

        a.clearCache();
        UserSnapshot refreshed = reader.findLocal(1L);
        assertEquals("after", refreshed.getDisplayName());
        assertEquals(Long.valueOf(2L), refreshed.getVersion());
        assertEquals(2, counter.value());
    }
}
```

Lịch thực thi:

| Bước | Hành động | Kết quả | Số query được đếm |
|---:|---|---|---:|
| 1 | A đọc `findLocal` | `before`, version 1 | 1 |
| 2 | B rename và commit | Database thành `after`, version 2 | 1 |
| 3 | A đọc lại cùng statement | Local cache trả `before` | 1 |
| 4 | A clear local cache rồi đọc | Đọc JDBC thấy `after` | 2 |

`useCache=false` ở `findLocal` không tắt local cache. Assertion cùng tham chiếu cho thấy local cache ở phạm vi SESSION có thể tái sử dụng chính đối tượng đã đọc.

B commit không tự truy cập và xóa local cache đang nằm trong session A. Đây là một lý do không nên dùng raw `SqlSession` sống rất lâu như cache dùng chung của ứng dụng.

### Biến thể để tự kiểm tra

Tạo factory mới với `LocalCacheScope.STATEMENT`, chạy lại lịch tương tự và điều chỉnh kỳ vọng: câu đọc thứ hai của A sẽ không tái sử dụng local cache từ statement trước. Trong môi trường `READ_COMMITTED` của bài, nó có thể đọc giá trị B đã commit.

Không thay setting của một factory đang được nhiều lời gọi sử dụng chỉ để kiểm tra giả thuyết; tách cấu hình thí nghiệm rõ ràng.

## 8. Thí nghiệm 2: L2 được công bố và invalidation qua mapper

```java
@Test
void committedWriteInvalidatesSharedCache() {
    try (SqlSession a = openSession();
         SqlSession b = openSession()) {
        CacheProbeMapper mapperA = a.getMapper(CacheProbeMapper.class);
        CacheProbeMapper mapperB = b.getMapper(CacheProbeMapper.class);

        UserSnapshot first = mapperA.findShared(1L);
        assertEquals("before", first.getDisplayName());
        assertEquals(1, counter.value());
        a.commit();

        UserSnapshot cached = mapperB.findShared(1L);
        assertEquals("before", cached.getDisplayName());
        assertEquals(1, counter.value());

        assertEquals(1, mapperB.rename(1L, "after"));
        b.commit();

        UserSnapshot fresh = mapperA.findShared(1L);
        assertEquals("after", fresh.getDisplayName());
        assertEquals(Long.valueOf(2L), fresh.getVersion());
        assertEquals(2, counter.value());
        a.commit();
    }
}
```

Lịch quan sát:

```mermaid
sequenceDiagram
    participant A as Session A
    participant C as Cache namespace
    participant B as Session B
    participant D as Database
    A->>D: findShared, chưa có cache
    D-->>A: before, version 1
    A->>C: Công bố kết quả qua commit của session
    B->>C: findShared
    C-->>B: before, không query JDBC mới
    B->>D: rename thành after
    B->>D: Commit
    B->>C: Hoàn tất invalidation cache liên quan
    A->>D: findShared sau local cache đã được clear bởi commit trước
    D-->>A: after, version 2
```

Hai chi tiết làm phép thử này có ý nghĩa:

1. A hoàn tất commit sau lần đọc đầu để kết quả được công bố cho L2 theo cơ chế transactional cache.
2. Commit đó cũng kết thúc phạm vi local cache trước lần đọc cuối của A, nên local cache cũ không che việc L2 đã bị invalidation.

`rename` nằm trong cùng namespace có cache và `flushCache=true`. B commit hoàn tất cập nhật database và cơ chế cache liên quan theo vòng đời MyBatis.

Việc gọi `a.commit()` trong session chỉ đọc ở bài nhằm điều khiển vòng đời cache tường minh. Không diễn giải rằng cache chỉ có thể được công bố khi một lệnh COMMIT vật lý đã ghi dữ liệu; đóng session theo đường không rollback cũng có vai trò trong cơ chế quản lý cache.

### Biến thể bỏ commit sau lần đọc đầu

Bỏ `a.commit()` đầu tiên trong một bản test riêng và quan sát bộ đếm ở lần đọc của B. Kết quả của A còn đang chờ công bố, nên không nên kỳ vọng B chắc chắn dùng entry đó như một cache hit đã hoàn tất.

Chỉ kiểm tra B cũng thấy `before` sẽ không phát hiện khác biệt; bộ đếm query mới cho biết B lấy dữ liệu từ đâu.

## 9. Thí nghiệm 3: rollback không công bố cập nhật

```java
@Test
void rolledBackWriteDoesNotPublishNewValue() throws SQLException {
    try (SqlSession a = openSession();
         SqlSession b = openSession()) {
        CacheProbeMapper mapperA = a.getMapper(CacheProbeMapper.class);
        CacheProbeMapper mapperB = b.getMapper(CacheProbeMapper.class);

        assertEquals("before", mapperA.findShared(1L).getDisplayName());
        a.commit();
        assertEquals(1, counter.value());

        assertEquals(1, mapperB.rename(1L, "not-committed"));
        b.rollback();

        assertEquals("before", readNameWithJdbc());
        UserSnapshot observed = mapperA.findShared(1L);
        assertEquals("before", observed.getDisplayName());
        assertEquals(Long.valueOf(1L), observed.getVersion());
        assertEquals(1, counter.value());
    }
}
```

Có hai bằng chứng độc lập:

- Đọc JDBC ngoài cache cho thấy database vẫn có `before`.
- A có thể tiếp tục dùng cache chứa phiên bản hợp lệ trước transaction bị rollback, không cần một query MyBatis mới trong lịch thử nghiệm này.

Nếu chỉ assertion A trả `before`, test có thể bỏ sót việc database đã bị ghi sai nhưng cache đang che mất sai lệch. Đọc đối chiếu giúp tránh kết luận đó.

Rollback cũng là lý do không phát một sự kiện “dữ liệu đã đổi” chỉ vì mapper update đã được gọi. Hệ thống bên ngoài cần gắn sự kiện với trạng thái transaction đã hoàn tất theo thiết kế.

## 10. Thí nghiệm 4: ghi trực tiếp không tự invalidation L2

Trong thí nghiệm này, B cố ý ghi qua JDBC của session thay vì `mapper.rename`:

```java
@Test
void directJdbcWriteDoesNotInvalidateNamespaceCache()
        throws SQLException {
    try (SqlSession a = openSession();
         SqlSession b = openSession()) {
        CacheProbeMapper mapperA = a.getMapper(CacheProbeMapper.class);

        assertEquals("before", mapperA.findShared(1L).getDisplayName());
        a.commit();
        assertEquals(1, counter.value());

        try (PreparedStatement statement = b.getConnection()
                .prepareStatement(
                    "UPDATE cache_user "
                    + "SET display_name = ?, row_version = row_version + 1 "
                    + "WHERE id = ?")) {
            statement.setString(1, "external");
            statement.setLong(2, 1L);
            assertEquals(1, statement.executeUpdate());
        }
        b.commit(true);

        assertEquals("external", readNameWithJdbc());

        UserSnapshot stale = mapperA.findShared(1L);
        assertEquals("before", stale.getDisplayName());
        assertEquals(Long.valueOf(1L), stale.getVersion());
        assertEquals(1, counter.value());

        a.clearCache();
        assertEquals("before", mapperA.findShared(1L).getDisplayName());
        assertEquals(1, counter.value());

        UserSnapshot direct = mapperA.findLocal(1L);
        assertEquals("external", direct.getDisplayName());
        assertEquals(Long.valueOf(2L), direct.getVersion());
        assertEquals(2, counter.value());
    }
}
```

### Vì sao dùng commit(true)?

Trong ví dụ MyBatis thuần này, update được gọi trực tiếp trên JDBC connection nên session không ghi nhận một mapper insert/update/delete theo cách thông thường. `commit(true)` yêu cầu commit connection tường minh ngay cả khi MyBatis không đánh dấu đã có thao tác ghi qua mapper.

Đây là chi tiết của phép thử có chủ đích, không phải mẫu để gọi commit thủ công trong session do Spring quản lý.

### Những điều được chứng minh

1. Database đã có giá trị `external` và version 2.
2. `findShared` vẫn trả entry L2 cũ vì không có mapper write yêu cầu invalidation namespace.
3. `a.clearCache()` không xóa entry L2 đó.
4. `findLocal` bỏ qua L2, và với đường JDBC mới ở `READ_COMMITTED`, đọc được dữ liệu hiện tại.

Thí nghiệm mô phỏng một lớp vấn đề cũng có thể xuất hiện khi writer là job, script, JDBC trực tiếp hoặc ứng dụng khác. MyBatis không tự phát hiện mọi thay đổi trong bảng để vô hiệu hóa các cache phụ thuộc.

## 11. Đọc bảng kết quả thay vì chỉ ghi “cache hoạt động”

| Tình huống | Dữ liệu quan sát | Query MyBatis tăng không? | Kết luận trong thí nghiệm |
|---|---|---|---|
| A lặp `findLocal` trước clear | Cũ | Không | Local cache được tái sử dụng |
| A clear L1 rồi `findLocal` | Mới đã commit | Có | JDBC mới đọc được cập nhật |
| B `findShared` sau A công bố cache | Cùng giá trị | Không | Có chia sẻ qua L2 giữa session |
| A đọc sau mapper write của B commit | Mới | Có | Entry liên quan đã bị invalidation |
| B write rồi rollback | Giá trị cũ vẫn hợp lệ | Không tăng ở lần A đọc L2 | Không công bố cập nhật rollback |
| B JDBC trực tiếp commit | Database mới, L2 cũ | Không tăng ở `findShared` | Writer nằm ngoài cơ chế invalidation mapper |

Các con số tuyệt đối trong test dựa trên fixture riêng và chỉ một bản ghi. Nếu thêm statement hoặc truy vấn chẩn đoán đi qua MyBatis, phải cập nhật cách đọc bộ đếm, không bỏ assertion chỉ để test xanh.

## 12. Điều gì thay đổi nếu namespace khác hoặc nhiều instance?

Bài đặt read và write trong cùng namespace để kiểm chứng cơ chế cơ bản. Nếu tách writer sang một mapper khác:

- Không mặc định cache của reader bị clear chỉ vì hai mapper dùng chung bảng.
- Có thể dùng `cache-ref` khi các namespace cần dùng chung phạm vi cache trong cùng cấu hình.
- Phải liệt kê đầy đủ các dependency của truy vấn, gồm cả bảng join.

Với cache bộ nhớ mặc định, các instance ứng dụng có bộ nhớ riêng. Hai `SqlSession` của cùng một factory không đại diện cho hai JVM. Muốn kiểm chứng invalidation xuyên instance, cần một thí nghiệm triển khai hoặc provider phù hợp với phạm vi đó.

Không mở rộng kết luận “hai session đã thấy đúng” thành “toàn cụm đã thấy đúng”.

## 13. Giới hạn của lịch thực thi tuần tự

Các test chủ động xếp thứ tự để chứng minh cơ chế. Chúng chưa chứng minh độ mới tuyệt đối dưới mọi lịch đồng thời.

Một tình huống cần kiểm thử riêng:

```text
Reader đọc giá trị cũ nhưng chưa hoàn tất công bố cache.
Writer cập nhật, commit và invalidation.
Reader cũ hoàn tất sau đó và có thể đưa lại kết quả đã đọc trước vào cache.
```

Ngoài ra, mức cô lập, replica, provider cache và thời điểm kết thúc session có thể làm thay đổi kết quả quan sát.

Nếu yêu cầu sản phẩm là đọc mới ngay sau ghi, cần xác định rõ phạm vi bảo đảm và thiết kế thích hợp. Các test trong bài là bằng chứng về những lịch thực thi cụ thể, không phải một chứng minh về tính nhất quán mạnh của toàn hệ thống.

Để kiểm thử lịch đồng thời, dùng điểm đồng bộ của test để điều khiển khi nào reader đã đọc, writer đã commit và session được hoàn tất. Không chỉ thêm `sleep` rồi hy vọng các luồng đi đúng thứ tự.

## 14. Chuyển bài thực hành sang Spring Boot

Khi dùng `SqlSessionTemplate`, Spring thường gắn session với transaction hiện tại. Hai biến mapper trong cùng một transaction không tự tạo thành hai session độc lập như A và B trong bài.

Để tái hiện đúng:

- Tạo các phạm vi transaction độc lập và kiểm tra session/datasource thực tế.
- Không dùng cùng một transaction test để giả lập hai transaction đồng thời.
- Không gọi commit hoặc close thủ công trên template do Spring quản lý.
- Kiểm tra level isolation và cache của đúng factory.

Có thể giữ bài kiểm thử MyBatis thuần để hiểu cơ chế, rồi viết thêm kiểm thử tích hợp xác nhận cách ứng dụng Spring quản lý vòng đời tương ứng.

## 15. Tiêu chí hoàn thành bài thực hành

Cần giải thích được từ assertion và bộ đếm:

1. Vì sao `useCache=false` vẫn có thể trả kết quả local cache.
2. Vì sao B commit không tự xóa local cache của A.
3. Vì sao phải kiểm soát vòng đời session khi thử L2.
4. Vì sao `clearCache()` không sửa được một entry L2 cũ.
5. Vì sao mapper write và JDBC write trực tiếp có tác động invalidation khác nhau.
6. Vì sao rollback, mức cô lập và nguồn đọc là một phần của kết luận.

Kết quả của bài không chỉ là một test chạy qua, mà là một lịch đọc/ghi có thể giải thích được: mỗi giá trị đến từ tầng nào, transaction nào đã hoàn tất và khi nào một truy vấn thực sự xuống JDBC. Cách kiểm chứng đó giúp phân biệt cache cũ với dữ liệu chưa commit hoặc snapshot database trong ứng dụng MyBatis thực tế.