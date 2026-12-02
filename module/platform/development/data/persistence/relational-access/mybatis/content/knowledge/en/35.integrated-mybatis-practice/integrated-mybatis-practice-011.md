# Xử lý cập nhật đồng thời bằng phiên bản và số hàng bị ảnh hưởng

Hai người có thể cùng đọc một bản ghi rồi ghi lại hai giá trị khác nhau. Nếu mỗi câu UPDATE chỉ lọc theo id, người ghi sau có thể ghi đè thay đổi của người trước mà không biết mình đang dùng dữ liệu cũ.

Bài thực hành này dùng một cột `version` và số hàng bị ảnh hưởng để phát hiện tình huống đó trong MyBatis. Hai tác vụ sẽ đọc cùng một phiên bản trước khi được phép cập nhật; chương trình kiểm tra rằng chỉ một tác vụ thành công và tác vụ còn lại nhận xung đột rõ ràng.

Ví dụ dùng Java 17, MyBatis thuần và H2. Mỗi thao tác có session riêng, transaction ghi được commit/rollback tường minh và phép thử dùng latch để phối hợp hai tác vụ thay vì phụ thuộc vào một khoảng sleep ngẫu nhiên.

## 1. Hiểu lỗi mất cập nhật

Giả sử quản trị viên chỉnh số lượng tồn kho bằng một giá trị tuyệt đối:

```text
Ban đầu: available = 10, version = 0

A đọc: 10, version 0
B đọc: 10, version 0

A muốn đặt available = 7
B muốn đặt available = 12
```

Nếu dùng:

```sql
UPDATE inventory
SET available = ?
WHERE tenant_id = ?
  AND product_id = ?
```

cả hai có thể thành công. Kết quả cuối do thứ tự ghi quyết định; không ai biết dữ liệu mình đã đọc không còn là bản mới nhất.

Với kiểm tra phiên bản:

```sql
UPDATE inventory
SET available = ?,
    version = version + 1
WHERE tenant_id = ?
  AND product_id = ?
  AND version = ?
```

người ghi đầu tiên chuyển version từ 0 sang 1. Người còn lại vẫn yêu cầu version 0 nên không có hàng phù hợp.

Điều kiện version và việc tăng version nằm trong cùng một UPDATE. Không thay bằng một SELECT kiểm tra rồi một UPDATE không có điều kiện version, vì một transaction khác có thể chen vào giữa hai câu.

## 2. Đọc đúng số hàng bị ảnh hưởng

Trong cách thực thi thông thường của bài:

| Kết quả UPDATE | Cách xử lý |
| --- | --- |
| `1` | Điều kiện đã khớp và statement cập nhật một hàng; tiếp tục đơn vị công việc rồi commit |
| `0` | Không có hàng khớp đầy đủ điều kiện; từ chối cập nhật theo hợp đồng |
| Lớn hơn `1` | Bất thường với khóa duy nhất của bài; kiểm tra SQL/schema |
| Exception | Lỗi thực thi/giao dịch; phân loại riêng, không đổi mọi lỗi thành xung đột version |

`0` không tự chứng minh duy nhất một nguyên nhân là version cũ. Bản ghi có thể đã bị xóa, tenant không khớp hoặc điều kiện nghiệp vụ khác không đạt nếu SQL có thêm điều kiện.

`1` cũng chưa chứng minh giao dịch đã commit. Một bước ghi tiếp theo có thể thất bại và rollback cả thay đổi available lẫn version.

Bài dùng executor `SIMPLE`, không dùng JDBC batch. Với `ExecutorType.BATCH`, giá trị trả về ngay từ method cập nhật không phải luôn là số hàng thực tế để kiểm tra `== 1`; cần xử lý kết quả flush/batch theo cơ chế riêng.

## 3. Cấu trúc dự án và dependency

```text
mybatis-optimistic-update/
├── pom.xml
└── src/main/
    ├── java/com/example/inventory/
    │   ├── InventorySnapshot.java
    │   ├── InventoryMapper.java
    │   ├── OptimisticConflictException.java
    │   ├── InventoryRepository.java
    │   └── Main.java
    └── resources/
        ├── mybatis-config.xml
        ├── schema.sql
        └── mappers/InventoryMapper.xml
```

POM cho bộ ví dụ:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>mybatis-optimistic-update</artifactId>
  <version>1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.mybatis</groupId>
      <artifactId>mybatis</artifactId>
      <version>3.5.19</version>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.3.232</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Các version cố định ví dụ. Kiểm tra lại driver/database mục tiêu khi chuyển môi trường, đặc biệt với isolation, chờ khóa và lỗi cạnh tranh.

## 4. Schema và dữ liệu ban đầu

Tạo `schema.sql`:

```sql
CREATE TABLE inventory (
    tenant_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL CHECK (version >= 0),
    PRIMARY KEY (tenant_id, product_id)
);

INSERT INTO inventory (tenant_id, product_id, available, version)
VALUES
    (7, 100, 10, 0),
    (9, 100, 99, 0);
```

Khóa ghép và điều kiện tenant được giữ trong mọi truy vấn. Trong ứng dụng thật, tenant phải xuất phát từ ngữ cảnh được phép truy cập, không chỉ là một giá trị client tự gửi mà hệ thống tin ngay.

`version` là số không null. Mọi đường ghi làm thay đổi dữ liệu thuộc hợp đồng phiên bản phải cập nhật version tương ứng; một script hoặc tác vụ khác sửa available nhưng giữ nguyên version có thể làm mất khả năng phát hiện snapshot cũ.

## 5. Mô hình snapshot bất biến

Tạo `InventorySnapshot.java`:

```java
package com.example.inventory;

public record InventorySnapshot(
    Long tenantId,
    Long productId,
    Integer available,
    Long version
) {
    public InventorySnapshot {
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenant id");
        }
        if (productId == null || productId <= 0) {
            throw new IllegalArgumentException("Invalid product id");
        }
        if (available == null || available < 0) {
            throw new IllegalArgumentException("Invalid available quantity");
        }
        if (version == null || version < 0) {
            throw new IllegalArgumentException("Invalid version");
        }
    }
}
```

Snapshot giữ version mà người gọi đã đọc. Không tự thay version của snapshot bằng một lần đọc mới ngay trước khi ghi, vì thao tác đó có thể làm mất ý nghĩa kiểm tra xem dữ liệu đã thay đổi từ lúc người dùng đọc hay chưa.

## 6. Mapper và SQL cập nhật có điều kiện

Tạo `InventoryMapper.java`:

```java
package com.example.inventory;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    InventorySnapshot findById(
        @Param("tenantId") long tenantId,
        @Param("productId") long productId
    );

    int updateIfVersionMatches(
        @Param("tenantId") long tenantId,
        @Param("productId") long productId,
        @Param("expectedVersion") long expectedVersion,
        @Param("newAvailable") int newAvailable
    );
}
```

Tạo `mappers/InventoryMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.inventory.InventoryMapper">
  <resultMap id="snapshotMap"
             type="com.example.inventory.InventorySnapshot"
             autoMapping="false">
    <constructor>
      <idArg column="tenant_id" javaType="java.lang.Long"/>
      <idArg column="product_id" javaType="java.lang.Long"/>
      <arg column="available" javaType="java.lang.Integer"/>
      <arg column="version" javaType="java.lang.Long"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="snapshotMap">
    SELECT tenant_id, product_id, available, version
    FROM inventory
    WHERE tenant_id = #{tenantId}
      AND product_id = #{productId}
  </select>

  <update id="updateIfVersionMatches">
    UPDATE inventory
    SET available = #{newAvailable},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND product_id = #{productId}
      AND version = #{expectedVersion}
  </update>
</mapper>
```

Trong bài, mỗi lệnh cập nhật được chấp nhận tăng version, kể cả nếu newAvailable bằng giá trị hiện tại. Nhờ version thực sự thay đổi, statement không phụ thuộc vào cách diễn giải một phép gán không đổi giá trị để xác định lần ghi được chấp nhận.

Nếu nghiệp vụ muốn bỏ qua lệnh không làm đổi dữ liệu, cần thiết kế quy tắc riêng và kiểm tra lại ý nghĩa của kết quả affected rows.

Optimistic locking không có nghĩa database không lấy khóa. UPDATE vẫn dùng khóa theo cơ chế của hệ quản trị và có thể chờ một transaction khác; điều kiện version giúp phát hiện snapshot cũ khi câu lệnh được xử lý.

## 7. Xử lý xung đột ở ranh giới giao dịch

Tạo `OptimisticConflictException.java`:

```java
package com.example.inventory;

public final class OptimisticConflictException extends RuntimeException {
    public OptimisticConflictException(
            long tenantId,
            long productId,
            long expectedVersion) {
        super(
            "Inventory is missing or version changed: tenant=" + tenantId
            + ", product=" + productId
            + ", expectedVersion=" + expectedVersion
        );
    }
}
```

Tên exception thể hiện kết quả bị từ chối theo điều kiện snapshot; thông báo không khẳng định đã chứng minh duy nhất một nguyên nhân.

Tạo `InventoryRepository.java`:

```java
package com.example.inventory;

import java.util.Objects;
import java.util.Optional;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.TransactionIsolationLevel;

public final class InventoryRepository {
    private final SqlSessionFactory factory;

    public InventoryRepository(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public Optional<InventorySnapshot> find(long tenantId, long productId) {
        try (SqlSession session =
                factory.openSession(TransactionIsolationLevel.READ_COMMITTED)) {
            InventorySnapshot result = session
                .getMapper(InventoryMapper.class)
                .findById(tenantId, productId);
            return Optional.ofNullable(result);
        }
    }

    public InventorySnapshot change(
            InventorySnapshot expected,
            int newAvailable) {
        Objects.requireNonNull(expected, "expected snapshot is required");
        if (newAvailable < 0) {
            throw new IllegalArgumentException("Quantity must not be negative");
        }

        long nextVersion = Math.addExact(expected.version(), 1L);
        InventorySnapshot next = new InventorySnapshot(
            expected.tenantId(),
            expected.productId(),
            newAvailable,
            nextVersion
        );

        try (SqlSession session =
                factory.openSession(TransactionIsolationLevel.READ_COMMITTED)) {
            try {
                int affected = session.getMapper(InventoryMapper.class)
                    .updateIfVersionMatches(
                        expected.tenantId(),
                        expected.productId(),
                        expected.version(),
                        newAvailable
                    );

                if (affected == 0) {
                    throw new OptimisticConflictException(
                        expected.tenantId(),
                        expected.productId(),
                        expected.version()
                    );
                }
                if (affected != 1) {
                    throw new IllegalStateException(
                        "Expected exactly one updated inventory row"
                    );
                }

                session.commit();
                return next;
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
}
```

Các điểm quan trọng:

- Chia sẻ factory và repository, mỗi thao tác có session riêng.
- Snapshot là object độc lập sau khi session đọc đóng; không giữ transaction trong lúc người dùng quyết định sửa.
- Version mới chỉ được trả như kết quả thành công sau khi commit không báo lỗi.
- Bất kỳ lỗi runtime nào cũng đi qua nhánh rollback, không bị đổi thành thành công.
- Xung đột affected rows được tách khỏi lỗi JDBC, timeout hoặc lỗi commit.

`Math.addExact` tránh một phép tăng version Java bị tràn số âm mà không được phát hiện. Cột BIGINT cũng có giới hạn; thiết kế cần coi tràn version là lỗi, không quay version về 0.

## 8. Cấu hình MyBatis

Tạo `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="defaultExecutorType" value="SIMPLE"/>
  </settings>
  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:optimistic_inventory;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>
  <mappers>
    <mapper resource="mappers/InventoryMapper.xml"/>
  </mappers>
</configuration>
```

Repository mở session `READ_COMMITTED` cho thí nghiệm. Trên database hoặc isolation khác, cạnh tranh còn có thể xuất hiện dưới dạng serialization failure/deadlock theo cơ chế của hệ quản trị. Cần phân loại các lỗi đó riêng khi chuyển môi trường.

Bài không dùng cache cấp hai hoặc plugin tự thêm optimistic locking; điều kiện SQL và số hàng được nhìn thấy trực tiếp.

## 9. Phối hợp hai tác vụ đọc cùng phiên bản

Tạo `Main.java`:

```java
package com.example.inventory;

import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import javax.sql.DataSource;

import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.jdbc.ScriptRunner;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Main {
    private record Attempt(
        String name,
        long observedVersion,
        int proposedAvailable,
        boolean updated
    ) {
    }

    private Main() {
    }

    public static void main(String[] args) throws Exception {
        Resources.setCharset(StandardCharsets.UTF_8);
        SqlSessionFactory factory;
        try (Reader reader =
                Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(reader);
        }

        DataSource source = factory.getConfiguration()
            .getEnvironment()
            .getDataSource();
        try {
            initializeSchema(source);
            InventoryRepository repository = new InventoryRepository(factory);
            verifyConcurrentUpdates(repository);
            verifyMissingRow(repository);
            System.out.println("Optimistic update: OK");
        } finally {
            if (source instanceof PooledDataSource pooled) {
                pooled.forceCloseAll();
            }
        }
    }

    private static void initializeSchema(DataSource source) throws Exception {
        try (Connection connection = source.getConnection();
             Reader reader = Resources.getResourceAsReader("schema.sql")) {
            ScriptRunner runner = new ScriptRunner(connection);
            runner.setAutoCommit(true);
            runner.setStopOnError(true);
            runner.setLogWriter(null);
            runner.runScript(reader);
        }
    }

    private static void verifyConcurrentUpdates(
            InventoryRepository repository) throws Exception {
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<Attempt> taskA = workers.submit(() ->
                attempt(repository, "A", 7, bothRead, allowWrites)
            );
            Future<Attempt> taskB = workers.submit(() ->
                attempt(repository, "B", 12, bothRead, allowWrites)
            );

            check(
                bothRead.await(5, TimeUnit.SECONDS),
                "Workers did not finish their reads"
            );
            allowWrites.countDown();

            Attempt a = taskA.get(10, TimeUnit.SECONDS);
            Attempt b = taskB.get(10, TimeUnit.SECONDS);
            check(a.observedVersion() == 0L, "A did not read version zero");
            check(b.observedVersion() == 0L, "B did not read version zero");

            int successes = (a.updated() ? 1 : 0) + (b.updated() ? 1 : 0);
            check(successes == 1, "Expected one success and one conflict");

            Attempt winner = a.updated() ? a : b;
            InventorySnapshot current = repository.find(7L, 100L).orElseThrow();
            check(current.version().equals(1L), "Version must advance once");
            check(
                current.available().equals(winner.proposedAvailable()),
                "The final value does not match the accepted writer"
            );

            InventorySnapshot otherTenant =
                repository.find(9L, 100L).orElseThrow();
            check(otherTenant.available().equals(99), "Other tenant was changed");
            check(otherTenant.version().equals(0L), "Other tenant version changed");

            System.out.println("Accepted writer: " + winner.name());
        } finally {
            workers.shutdownNow();
            check(
                workers.awaitTermination(5, TimeUnit.SECONDS),
                "Workers did not stop"
            );
        }
    }

    private static Attempt attempt(
            InventoryRepository repository,
            String name,
            int proposedAvailable,
            CountDownLatch bothRead,
            CountDownLatch allowWrites) throws Exception {
        InventorySnapshot snapshot = repository.find(7L, 100L).orElseThrow();
        bothRead.countDown();
        check(
            allowWrites.await(5, TimeUnit.SECONDS),
            "Write gate did not open"
        );

        try {
            repository.change(snapshot, proposedAvailable);
            return new Attempt(name, snapshot.version(), proposedAvailable, true);
        } catch (OptimisticConflictException expected) {
            return new Attempt(name, snapshot.version(), proposedAvailable, false);
        }
    }

    private static void verifyMissingRow(InventoryRepository repository) {
        InventorySnapshot missing = new InventorySnapshot(7L, 9999L, 0, 0L);
        try {
            repository.change(missing, 5);
            throw new IllegalStateException("A missing row was reported updated");
        } catch (OptimisticConflictException expected) {
            check(repository.find(7L, 9999L).isEmpty(), "Missing row was created");
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

Chạy từ thư mục POM, ví dụ PowerShell:

```powershell
mvn compile org.codehaus.mojo:exec-maven-plugin:3.3.0:java "-Dexec.mainClass=com.example.inventory.Main"
```

Kết quả có dạng:

```text
Accepted writer: A
Optimistic update: OK
```

Writer thắng có thể là B. Phép kiểm tra không phụ thuộc A hay B chạy nhanh hơn; nó chỉ yêu cầu đúng một người được chấp nhận và dữ liệu cuối cùng khớp người đó.

### Latch bảo đảm điều gì?

Cả hai tác vụ đọc xong và đóng session đọc trước khi `allowWrites` mở. Vì chưa tác vụ nào được cập nhật, chúng có cùng version 0.

Sau đó chúng ghi bằng hai session/transaction độc lập. Database quyết định thứ tự thực thi; người cập nhật thành công đầu tiên làm version tăng nên người dùng snapshot cũ không ghi đè được.

Đây là cách mô phỏng hai lượt chỉnh sửa chồng lấn mà không giữ một transaction đọc lâu trong lúc chờ người dùng. Không chia sẻ một `SqlSession` giữa hai worker.

## 10. Những lỗi mà phép thử cần phát hiện

| Thay đổi sai | Kết quả kiểm tra dự kiến |
| --- | --- |
| Bỏ điều kiện version khỏi WHERE | Cả hai writer có thể thành công; kiểm tra successes thất bại |
| Giữ WHERE version nhưng không tăng version | Writer sau vẫn có thể khớp; kiểm tra số thành công/version thất bại |
| Bỏ tenant khỏi WHERE | Có thể cập nhật nhiều hàng hoặc đổi dữ liệu tenant khác |
| Bỏ commit trong repository | Dữ liệu cuối hoặc version không phản ánh lần thành công |
| Nuốt affected rows bằng cách luôn trả thành công | Không phân biệt người thua; kiểm tra successes thất bại |
| Đổi mọi exception thành conflict | Có thể che lỗi JDBC/schema; phép thử cần giữ lỗi bất ngờ ra ngoài |

Các `Future.get` và latch đều có timeout để một lỗi phối hợp không làm chương trình chờ vô hạn. Các timeout này phục vụ phép thử, không thay cho chính sách timeout database của ứng dụng thật.

## 11. Khi có xung đột, người gọi cần làm gì?

Với thao tác đặt một giá trị tuyệt đối từ màn hình chỉnh sửa:

1. Báo rằng dữ liệu đã thay đổi hoặc không còn thỏa điều kiện cập nhật.
2. Đọc trạng thái hiện tại theo quyền truy cập của người gọi.
3. Cho người dùng đối chiếu hoặc tính lại thao tác nghiệp vụ.
4. Gửi lại yêu cầu với version mới khi đã xác nhận ý định phù hợp.

Không chỉ đọc version mới rồi tự gửi lại cùng giá trị cũ để “cho update thành công”. Việc đó có thể biến một xung đột đã được phát hiện thành ghi đè mất thay đổi của người khác.

Một truy vấn đọc bổ sung sau affected rows 0 có thể giúp chẩn đoán bản ghi đã mất hay version khác, nhưng dữ liệu vẫn có thể thay đổi giữa hai câu. Không coi phép đọc bổ sung là bằng chứng nguyên tử cho mọi nguyên nhân.

Trong API, version có thể được trả cùng dữ liệu hoặc dùng trong một cơ chế điều kiện như ETag/If-Match theo thiết kế. Dù biểu diễn ở tầng giao tiếp thế nào, điều kiện cuối cùng vẫn phải được bảo vệ trong câu ghi database.

## 12. Phân biệt chỉnh tồn kho với nghiệp vụ trừ tồn

Bài mô phỏng quản trị viên đặt số lượng tuyệt đối dựa trên snapshot. Một nghiệp vụ đặt hàng muốn trừ `quantity` có thể phù hợp với câu lệnh nguyên tử khác:

```sql
UPDATE inventory
SET available = available - ?,
    version = version + 1
WHERE tenant_id = ?
  AND product_id = ?
  AND available >= ?
```

Câu này thể hiện điều kiện đủ tồn và phép trừ ngay tại database. Affected rows 0 lúc này còn có thể nghĩa là không đủ tồn, không chỉ version cũ.

Có thêm điều kiện expected version hay không phụ thuộc hợp đồng nghiệp vụ. Không áp một cách xử lý xung đột chung cho mọi loại UPDATE chỉ vì chúng cùng dùng bảng inventory.

Quan trọng là mọi đường ghi cùng tham gia quy tắc version đã chọn. Nếu một thao tác trừ tồn không làm tăng version trong khi thao tác đặt tồn dựa vào version, một snapshot cũ có thể không nhận ra thay đổi đó.

## 13. Giao dịch nhiều bước, retry và quan sát

Nếu sau UPDATE thành công còn ghi audit hoặc dữ liệu liên quan, đặt chúng trong cùng session/giao dịch nếu yêu cầu nguyên tử. Kiểm thử rằng một lỗi ở bước sau rollback cả available và version.

Khi tích hợp Spring, dùng transaction manager đúng datasource và kiểm tra affected rows trong method nghiệp vụ; không gọi commit thủ công qua `SqlSessionTemplate`.

Tách các loại thất bại:

- Xung đột điều kiện: affected rows bằng 0 theo hợp đồng.
- Deadlock/serialization failure: lỗi cạnh tranh do database, có thể cần chạy lại cả giao dịch theo chính sách phù hợp.
- Timeout/mất kết nối: cần biết trạng thái và khả năng xác nhận kết quả, không tự coi là chưa commit.
- Validation/constraint: lỗi dữ liệu hoặc quy tắc nghiệp vụ, không sửa bằng retry mù.

Retry cần có giới hạn, backoff và tính idempotent phù hợp. Với lệnh đặt giá trị từ snapshot, thường cần giải quyết lại ý định thay vì tự thử cho tới khi ghi đè được.

Theo dõi số lần thử, số cập nhật được chấp nhận, số affected rows 0, lỗi SQL và lock wait theo nhóm nghiệp vụ. Tỷ lệ xung đột cao có thể cho thấy dữ liệu nóng hoặc ranh giới thao tác chưa phù hợp; không tự chứng minh database hỏng.

## 14. Tiêu chí hoàn tất

Bài đạt yêu cầu khi:

- SQL kiểm tra và tăng version trong một UPDATE.
- Chỉ một writer dùng version ban đầu được chấp nhận trong phép thử.
- Giá trị cuối và version được đọc lại bằng session mới và khớp lần ghi đã commit.
- Bản ghi của tenant khác không thay đổi.
- Affected rows 0 và lỗi thực thi được xử lý riêng.
- Session/transaction của các worker độc lập và kết thúc đúng.
- Chính sách xử lý xung đột không âm thầm biến thành ghi đè dữ liệu mới.

Cột version cung cấp cơ chế so sánh và cập nhật có điều kiện; số hàng bị ảnh hưởng cho ứng dụng biết điều kiện đó đã được chấp nhận hay chưa. Tính đúng hoàn chỉnh còn nằm ở ranh giới commit, mọi đường ghi liên quan và cách người gọi xử lý một snapshot đã cũ.