# Phân biệt cấu hình dùng chung với trạng thái theo phiên

## 1. Hai nhóm dữ liệu cùng xuất hiện khi MyBatis chạy

Một ứng dụng Java dùng MyBatis cần giữ hai nhóm thông tin rất khác nhau:

- **Thông tin mô tả cách truy cập dữ liệu:** có những Mapper nào, SQL nào được đăng ký, ánh xạ cột ra sao, dùng TypeHandler nào, tạo executor theo thiết lập nào.
- **Thông tin của công việc đang thực hiện:** tham số hiện tại, phiên đang mở, giao dịch, local cache, các lệnh batch đang chờ và kết quả đang được đọc.

Nhóm thứ nhất thường được xây dựng khi ứng dụng khởi động rồi dùng chung. Nhóm thứ hai phát sinh trong lúc xử lý từng đơn vị công việc và phải kết thúc theo vòng đời tương ứng.

Trong chương **Kiến trúc** của module **MYBATIS**, sự phân biệt này giúp trả lời một câu hỏi thực tế: thành phần nào có thể đặt trong service dùng chung, còn thành phần nào phải tạo hoặc lấy riêng cho một lần truy cập dữ liệu?

MyBatis cho phép ứng dụng chủ động viết SQL và ánh xạ tham số, kết quả về đối tượng Java nhất quán. Muốn cơ chế đó hoạt động đúng khi nhiều request chạy đồng thời, cần giữ cấu hình ở đúng phạm vi và tránh đưa trạng thái riêng vào các thành phần dùng chung.

## 2. Bản đồ vòng đời trong một ứng dụng

```mermaid
flowchart TD
    A[Khởi tạo ứng dụng] --> B[Configuration của factory A]
    B --> C[SqlSessionFactory A]
    C --> D[SqlSession cho công việc 1]
    C --> E[SqlSession cho công việc 2]
    D --> F[Executor, local cache, giao dịch 1]
    E --> G[Executor, local cache, giao dịch 2]
    D --> H[Tham số và kết quả lời gọi 1]
    E --> I[Tham số và kết quả lời gọi 2]
    B -. siêu dữ liệu dùng chung .-> D
    B -. siêu dữ liệu dùng chung .-> E
```

Trong cách dùng MyBatis thuần thông thường:

1. Ứng dụng dựng `Configuration` và `SqlSessionFactory`.
2. Nhiều đơn vị công việc cùng dùng factory đó để mở các phiên riêng.
3. Các phiên tra cứu siêu dữ liệu trong cùng cấu hình.
4. Mỗi phiên giữ trạng thái thực thi của nó và được đóng khi công việc kết thúc.

“Dùng chung” ở đây thường có nghĩa **dùng chung trong phạm vi một factory**. Một ứng dụng có thể có nhiều factory cho các cơ sở dữ liệu hoặc nhóm Mapper khác nhau. Không nên gọi mọi cấu hình là một biến toàn cục duy nhất của toàn bộ tiến trình.

## 3. Bảng phân loại các thành phần quan trọng

| Thành phần hoặc dữ liệu | Phạm vi điển hình | Điều cần chú ý |
| --- | --- | --- |
| `Configuration` | Dùng chung cùng factory | Hoàn tất cấu hình trước khi phục vụ đồng thời |
| `SqlSessionFactory` | Dùng chung, tồn tại lâu dài | Tạo phiên; không giữ giao dịch nghiệp vụ hiện tại |
| `MappedStatement` | Siêu dữ liệu dùng chung trong cấu hình | Mô tả câu lệnh, không phải nơi giữ tham số request |
| `ResultMap` | Siêu dữ liệu dùng chung trong cấu hình | Mô tả ánh xạ, không phải đối tượng kết quả vừa đọc |
| `TypeHandlerRegistry` | Dùng chung trong cấu hình | Handler được đăng ký có thể được nhiều phiên sử dụng |
| Interceptor đã đăng ký | Thường được tái sử dụng giữa nhiều phiên | Không giữ trạng thái request trong trường mutable dùng chung |
| `SqlSession` thuần | Một đơn vị công việc | Không chia sẻ đồng thời giữa các luồng |
| Mapper lấy từ `session.getMapper` | Gắn với phiên tạo ra nó | Không dùng sau khi phiên đã đóng |
| Executor của phiên | Gắn với phiên trong cách dùng thông thường | Giữ trạng thái local cache và batch liên quan |
| Local cache | Thuộc executor/phiên | Phạm vi chịu ảnh hưởng của `localCacheScope` |
| Giao dịch đang hoạt động | Theo đơn vị công việc và cơ chế tích hợp | Không lưu vào cấu hình như một giao dịch chung |
| Tham số lời gọi | Một lần gọi hoặc công việc hiện tại | Tránh sửa cùng một object tham số từ nhiều luồng |
| `BoundSql` | Ngữ cảnh chuẩn bị/thực thi cụ thể | SQL động và thông tin gán tham số có thể khác giữa các lần gọi |
| Cursor và tài nguyên đọc kết quả | Trong vòng đời xử lý kết quả | Cần phiên và tài nguyên JDBC thích hợp còn sống |
| Cache cấp hai đã cấu hình | Dùng chung theo namespace/cache liên quan | Dữ liệu cache có thể vượt qua phạm vi một phiên |

Bảng này cũng cho thấy không thể chia mọi đối tượng thành đúng hai hộp “cấu hình” và “phiên”. Có trạng thái theo lời gọi, theo giao dịch, theo luồng hoặc trong cache dùng chung. Khi phân tích lỗi, phải xác định vòng đời thực sự của từng đối tượng.

## 4. Cấu hình dùng chung mô tả điều gì?

### 4.1. Những quy tắc được thiết lập từ đầu

`Configuration` quản lý những thiết lập như:

- Cách ánh xạ tự động tên cột và tên thuộc tính.
- Timeout statement mặc định.
- Loại executor mặc định.
- Phạm vi local cache.
- Các Mapper và statement đã nạp.
- Alias, TypeHandler và các thành phần mở rộng.
- Environment, data source và cách tạo giao dịch trong mô hình MyBatis thuần.

Ví dụ cấu hình bằng Java, với `dataSource` đã được ứng dụng quản lý:

```java
Environment environment = new Environment(
    "application",
    new JdbcTransactionFactory(),
    dataSource
);

Configuration configuration = new Configuration(environment);
configuration.setMapUnderscoreToCamelCase(true);
configuration.setDefaultStatementTimeout(5);
configuration.setDefaultExecutorType(ExecutorType.SIMPLE);
configuration.addMapper(ProjectMapper.class);

SqlSessionFactory factory =
    new SqlSessionFactoryBuilder().build(configuration);
```

Các kiểu MyBatis trong ví dụ thuộc `org.apache.ibatis.mapping.Environment`, `org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory` và `org.apache.ibatis.session.*`.

Đây là công việc bootstrap. Sau khi factory được công bố cho nhiều luồng sử dụng, ứng dụng thông thường giữ cấu hình ổn định.

### 4.2. Dùng chung không đồng nghĩa bất biến về mặt API

`Configuration` có setter và các phương thức đăng ký. Điều đó cho phép xây dựng hoặc tùy chỉnh cấu hình, nhưng không biến mọi thao tác sửa cấu hình lúc chạy thành an toàn.

Một số thay đổi chỉ ảnh hưởng thành phần được tạo về sau; thành phần đã tồn tại có thể giữ lựa chọn trước đó. Chẳng hạn, đổi `defaultExecutorType` không biến một executor đã tạo thành loại khác.

Các registry, statement và ánh xạ còn liên hệ với nhau. Thay đổi chúng khi phiên khác đang tra cứu có thể tạo ra trạng thái không đồng bộ về vòng đời. Vì vậy, quy ước thực hành là xây xong cấu hình trước, sau đó dùng nó như một cấu hình ổn định.

`factory.getConfiguration()` trả về đối tượng cấu hình mà factory sử dụng. Không coi đây là bản sao riêng để mỗi request tự chỉnh theo nhu cầu của nó.

### 4.3. Siêu dữ liệu dùng chung khác dữ liệu đang chạy

Với statement:

```xml
<select id="findName" resultType="java.lang.String">
  SELECT name
  FROM project
  WHERE tenant_id = #{tenantId}
    AND id = #{projectId}
</select>
```

MyBatis nạp mô tả câu lệnh vào cấu hình. Khi hai lời gọi lần lượt truyền `(tenantId=10, projectId=7)` và `(tenantId=20, projectId=7)`, chúng sử dụng cùng định nghĩa statement nhưng có ngữ cảnh tham số khác nhau.

Không cần tạo một `Configuration` mới cho từng bộ tham số. Cũng không được sửa một trường `currentTenantId` trong cấu hình dùng chung để statement “biết” request hiện tại.

## 5. Trạng thái theo phiên bao gồm những gì?

Một `SqlSession` thuần là đối tượng làm việc, không phải bản mô tả ứng dụng. Trong luồng MyBatis thông thường, phiên liên hệ với:

- Executor phục vụ các thao tác của phiên.
- Giao dịch và kết nối được lấy theo cơ chế quản lý tài nguyên.
- Local cache của executor.
- Các statement hoặc công việc batch được giữ lại tùy loại executor.
- Cursor đang mở và trạng thái thực thi cần được kết thúc.

Một phiên có thể chạy nhiều Mapper khác nhau. Các Mapper được lấy từ cùng phiên có thể cùng tham gia đơn vị công việc đó; chúng không tự tạo giao dịch riêng chỉ vì có interface khác nhau.

Ví dụ:

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        ProjectMapper projectMapper = session.getMapper(ProjectMapper.class);
        AuditMapper auditMapper = session.getMapper(AuditMapper.class);

        projectMapper.rename(10L, 7L, "Tên mới");
        auditMapper.recordProjectRename(10L, 7L);

        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

`AuditMapper` trong ví dụ biểu diễn Mapper ghi lịch sử đã được đăng ký. Tầng sở hữu công việc quyết định commit/rollback cho cả hai thao tác.

Không nên đưa `session` vào trường của service singleton để nhiều request cùng sử dụng. Dù cấu hình bên dưới được dùng chung, phiên phía trên vẫn chứa trạng thái cần tách biệt.

## 6. Ba cặp khái niệm rất dễ nhầm

### 6.1. MappedStatement và BoundSql

`MappedStatement` mô tả statement đã đăng ký: định danh, loại lệnh, nguồn SQL, ánh xạ kết quả và các thuộc tính thực thi.

`BoundSql` biểu diễn SQL sau khi nguồn SQL được xử lý cho ngữ cảnh tương ứng, cùng thông tin parameter mapping và các tham số bổ sung cần thiết. Với SQL động, hai bộ tham số có thể tạo hai chuỗi SQL hoặc số lượng placeholder khác nhau.

```xml
<select id="searchNames" resultType="java.lang.String">
  SELECT name
  FROM project
  WHERE tenant_id = #{tenantId}
  <if test="prefix != null">
    AND name LIKE #{prefix}
  </if>
</select>
```

Statement vẫn là một định nghĩa dùng chung. Lời gọi không có `prefix` và lời gọi có `prefix` cần được xử lý với ngữ cảnh riêng. Không lưu một `BoundSql` đang được sửa để tái sử dụng tùy ý giữa các request.

### 6.2. ResultMap và đối tượng kết quả

`ResultMap` mô tả cách tạo đối tượng và gán dữ liệu. Một đối tượng `Project` trả về là dữ liệu của lần đọc thực tế.

Hai đối tượng này có vòng đời khác nhau. Thay đổi thuộc tính của `Project` không sửa `ResultMap`; ngược lại, sửa khai báo ánh xạ không tự cập nhật mọi object đã được trả về trước đó.

Cũng không nên khẳng định mỗi lần gọi Mapper luôn trả về một instance Java mới: local cache có thể tái sử dụng kết quả trong phiên, và cache cấp hai có thể đưa dữ liệu qua nhiều phiên theo cấu hình cache.

### 6.3. Thiết lập cache và nội dung cache

`localCacheScope=SESSION` là một thiết lập dùng chung trong cấu hình. Các entry local cache lại thuộc từng executor/phiên.

Tương tự, cấu hình cache cấp hai mô tả cách cache hoạt động; nội dung cache là trạng thái dữ liệu có thể thay đổi khi ứng dụng chạy.

Vì vậy, “đối tượng được giữ trong Configuration” không có nghĩa mọi thứ liên quan đến đối tượng đó đều là dữ liệu chỉ đọc. Cache dùng chung là ví dụ cần được xét riêng về đồng thời, cập nhật và tính mới của dữ liệu.

## 7. Ví dụ thực tế: tách tenant bằng tham số lời gọi

### 7.1. Bài toán

Ứng dụng có nhiều tenant. Mỗi lần truy cập phải chỉ rõ tenant để không lẫn dữ liệu của các khách hàng.

Schema minh họa:

```sql
CREATE TABLE project (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    name VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

INSERT INTO project (tenant_id, id, name)
VALUES (10, 7, 'Dự án của tenant 10'),
       (20, 7, 'Dự án của tenant 20');
```

Khóa chính gồm hai cột, nên `projectId=7` không đủ để xác định một dự án nếu chưa biết tenant.

### 7.2. Mapper nhận dữ liệu riêng qua tham số

Để ví dụ đăng ký bằng Java ở phần trước có nguồn SQL rõ ràng, Mapper dưới đây dùng annotation:

```java
package com.example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ProjectMapper {
    @Select("SELECT name FROM project "
        + "WHERE tenant_id = #{tenantId} AND id = #{projectId}")
    String findName(
        @Param("tenantId") long tenantId,
        @Param("projectId") long projectId
    );

    @Update("UPDATE project SET name = #{name} "
        + "WHERE tenant_id = #{tenantId} AND id = #{projectId}")
    int rename(
        @Param("tenantId") long tenantId,
        @Param("projectId") long projectId,
        @Param("name") String name
    );
}
```

Đây là cách triển khai bằng annotation cho định nghĩa SQL đã minh họa bằng XML trước đó. Khi xây dựng ứng dụng, chọn nguồn đăng ký phù hợp; không đăng ký trùng cùng một statement bằng cả hai cách.

Các giá trị dùng `#{...}` để được gán dưới dạng tham số JDBC. Tham số tenant vẫn phải đến từ ngữ cảnh đã được xác thực và kiểm tra quyền ở tầng ứng dụng; việc có điều kiện SQL không tự chứng minh người gọi được phép truy cập tenant đó.

### 7.3. Service dùng chung factory nhưng mở phiên riêng

```java
package com.example.service;

import java.util.Objects;
import com.example.persistence.ProjectMapper;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProjectReader {
    private final SqlSessionFactory factory;

    public ProjectReader(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public String findName(long tenantId, long projectId) {
        try (SqlSession session = factory.openSession()) {
            ProjectMapper mapper = session.getMapper(ProjectMapper.class);
            return mapper.findName(tenantId, projectId);
        }
    }
}
```

`ProjectReader` chỉ giữ factory đã dựng, nên không lưu tenant hiện tại hoặc phiên hiện tại vào trường dùng chung. Mỗi lời gọi có biến cục bộ và phiên riêng.

Với dữ liệu mẫu:

```java
String first = reader.findName(10L, 7L);
String second = reader.findName(20L, 7L);
```

Kết quả lần lượt là `Dự án của tenant 10` và `Dự án của tenant 20`. Hai lời gọi dùng chung định nghĩa Mapper nhưng truyền tenant qua ngữ cảnh tham số tương ứng.

### 7.4. Vì sao sửa Configuration theo request là sai hướng?

Giả sử mã xử lý mỗi request thực hiện:

```java
// Không dùng cách này để biểu diễn tenant hiện tại.
factory.getConfiguration().getVariables()
    .setProperty("tenantId", Long.toString(tenantId));
```

Mẫu này có nhiều vấn đề:

- `getVariables()` có thể chưa có giá trị nếu không được khởi tạo theo cách tương ứng.
- Các biến cấu hình không phải kho lưu ngữ cảnh request.
- Việc thay property sau bootstrap không có nghĩa mọi SQL đã nạp sẽ được dựng lại theo tenant mới.
- Nhiều luồng cùng sửa một thuộc tính có thể khiến các thành phần đọc giá trị của request khác.

Ngay cả khi một cấu trúc chứa property có đồng bộ ở mức từng phương thức, chuỗi thao tác “đặt tenant, rồi thực thi SQL” vẫn không tự trở thành một đơn vị nguyên tử cho từng request.

Trong bài toán đơn giản trên, truyền tenant tường minh là cách thể hiện phạm vi dễ kiểm tra. Nếu dùng plugin tự bổ sung tenant trong một thiết kế khác, plugin vẫn phải lấy ngữ cảnh an toàn tại mỗi lần thực thi và không giữ tenant hiện tại trong trường mutable dùng chung.

## 8. Plugin và TypeHandler: dùng chung instance nhưng xử lý dữ liệu riêng

### 8.1. Một interceptor có thể phục vụ nhiều phiên

Plugin được đăng ký trong cấu hình có thể được nhiều luồng gọi. Một interceptor có trường như sau là dấu hiệu cần xem xét:

```java
// Mẫu trạng thái không phù hợp cho interceptor dùng chung.
private long currentTenantId;
private Object currentParameter;
```

Một lịch thực thi có thể xảy ra:

| Thời điểm | Luồng A | Luồng B |
| --- | --- | --- |
| 1 | Ghi `currentTenantId=10` | |
| 2 | | Ghi `currentTenantId=20` |
| 3 | Đọc trường để chuẩn bị SQL và nhận `20` | |

Chỉ một biến request trong thành phần dùng chung cũng đủ làm sai dữ liệu, dù mỗi luồng mở `SqlSession` riêng.

Cách thiết kế phù hợp thường gồm:

- Giữ tùy chọn plugin ổn định trong trường cấu hình.
- Dùng biến cục bộ cho dữ liệu của invocation.
- Lấy tham số từ invocation hoặc một cơ chế ngữ cảnh đã quản lý vòng đời rõ ràng.
- Nếu thật sự cần số liệu dùng chung như bộ đếm, dùng cấu trúc đồng thời thích hợp và không coi bộ đếm là dữ liệu riêng của request.

### 8.2. TypeHandler không phải kho giữ giá trị đang chuyển đổi

Một TypeHandler tùy chỉnh có thể được tái sử dụng để gán tham số và đọc kết quả cho nhiều phiên. Handler nên xử lý giá trị được truyền vào bằng biến cục bộ, không giữ `lastValue`, `lastStatement` hoặc `lastResultSet` trong trường instance để dùng cho lời gọi sau.

Một ví dụ khác là giữ một formatter có trạng thái nội bộ không an toàn cho đồng thời. Việc handler được MyBatis đăng ký thành công không làm formatter đó trở nên an toàn. Khi chọn thành phần hỗ trợ, cần xét hợp đồng đồng thời và vòng đời của chính thành phần ấy.

Tùy chọn chuyển đổi ổn định có thể là trạng thái của handler. Giá trị dữ liệu hiện tại phải đi qua tham số phương thức xử lý.

## 9. Cache là nơi cần phân biệt thêm một tầng

### 9.1. Local cache theo phiên

Hai phiên cùng mở từ một factory không vì thế dùng chung một local cache:

```java
try (SqlSession first = factory.openSession();
     SqlSession second = factory.openSession()) {
    boolean sameConfiguration =
        first.getConfiguration() == second.getConfiguration();

    System.out.println(sameConfiguration);
}
```

Trong cách dùng factory MyBatis mặc định, biểu thức trên thường cho `true`. Điều đó chỉ thể hiện cấu hình dùng chung; không chứng minh executor, giao dịch hoặc local cache của hai phiên là cùng một đối tượng.

Trong một phiên, gọi lại cùng statement với các thông tin tạo khóa cache phù hợp có thể nhận lại kết quả từ local cache. Mở phiên quá lâu làm phạm vi tái sử dụng dữ liệu lớn hơn dự kiến và kéo dài thời gian giữ các trạng thái khác.

### 9.2. Cache cấp hai có thể vượt qua ranh giới phiên

Khi Mapper có cache cấp hai được cấu hình, kết quả có thể được chia sẻ theo cơ chế cache và namespace liên quan. Việc công bố hoặc xóa dữ liệu cache còn gắn với vòng đời giao dịch của MyBatis.

Vì vậy, cần tránh cả hai kết luận cực đoan:

- “Mọi dữ liệu kết quả đều chỉ thuộc một phiên.”
- “Cùng factory nghĩa là mọi phiên nhìn cùng một bản dữ liệu mới nhất.”

Cấu hình cache, cách sao chép hoặc dùng lại object và điều kiện của statement đều ảnh hưởng hành vi. Khi nhận một object mutable từ cache, không suy ra có thể sửa nó mà không ảnh hưởng nơi khác nếu chưa hiểu chế độ cache.

### 9.3. clearCache không thay đổi isolation

`session.clearCache()` xóa local cache của phiên. Nó không xóa mọi cache trong hệ thống, không kết thúc giao dịch và không thay đổi snapshot mà cơ sở dữ liệu đang áp dụng.

Nếu một giao dịch dùng mức cô lập có snapshot ổn định, truy vấn lại sau khi xóa cache vẫn có thể thấy dữ liệu theo snapshot đó. Chẩn đoán dữ liệu cũ phải xét riêng local cache, cache cấp hai và cơ chế cô lập giao dịch.

## 10. Giao dịch, batch và kết nối là trạng thái làm việc

### 10.1. Giao dịch không nằm trong cấu hình như một công việc chung

Cấu hình có thể giữ `TransactionFactory` và `DataSource`, nhưng giao dịch đang hoạt động thuộc phạm vi công việc và cách tích hợp. Hai phiên cùng dùng data source không có nghĩa mọi thao tác của chúng được commit hoặc rollback cùng nhau.

Một data source có pool cũng không phải một kết nối duy nhất. Kết nối vật lý có thể được trả về pool rồi tái sử dụng cho phiên khác. Vì vậy, cần xác định phạm vi logic của phiên/giao dịch, thay vì lấy sự tái sử dụng kết nối vật lý làm bằng chứng hai công việc chung trạng thái.

### 10.2. Batch đang chờ thuộc executor thực thi

`defaultExecutorType=BATCH` là lựa chọn cấu hình. Các lệnh cập nhật đã được gom chờ thực thi là trạng thái của executor đang phục vụ công việc.

Không chia sẻ một phiên batch giữa các tác vụ nhập độc lập. Nếu làm vậy, một tác vụ có thể flush, commit hoặc rollback các lệnh mà tác vụ khác vừa thêm vào.

`flushStatements()` đẩy các lệnh đang chờ xuống JDBC; nó không đồng nghĩa commit. Khi chia một tệp nhập thành nhiều phiên hoặc nhiều lần commit, phải xác định rõ mức nguyên tử và cách phục hồi của từng phần.

### 10.3. Cursor không phải tài nguyên dùng chung như Mapper definition

Định nghĩa truy vấn dùng chung được, nhưng cursor đang đọc kết quả gắn với tài nguyên thực thi. Không giữ cursor trong singleton để request khác đọc tiếp và không trả cursor ra ngoài phạm vi đã đóng phiên.

Tương tự, một `ResultSet` hoặc `PreparedStatement` đang hoạt động không nên được lưu trong `Configuration`, plugin hoặc handler để request sau tái sử dụng thủ công.

## 11. Khi có Spring: phân biệt proxy dùng chung và phiên thực tế

Trong MyBatis–Spring, service thường inject Mapper do framework tạo. Mapper này sử dụng cơ chế `SqlSessionTemplate`, thay vì gắn cố định với một phiên thuần do service tự mở một lần từ lúc khởi tạo.

`SqlSessionTemplate` được thiết kế để sử dụng chung an toàn và điều phối truy cập phiên theo tích hợp Spring. Nó khác với `DefaultSqlSession` chứa trạng thái mà ứng dụng tự mở.

| Thành phần | Có thể inject dùng chung theo cách thông thường? | Lý do |
| --- | --- | --- |
| `SqlSessionFactory` | Có | Factory tạo phiên theo cấu hình |
| `SqlSessionTemplate` | Có | Lớp tích hợp điều phối truy cập phiên |
| Mapper do MyBatis–Spring quản lý | Có | Dùng cơ chế phiên của lớp tích hợp |
| `SqlSession` thuần tự mở và giữ trong field | Không nên | Chứa trạng thái làm việc và không an toàn cho truy cập đồng thời |
| Mapper lấy một lần từ phiên thuần tự mở | Không nên | Vẫn gắn với phiên thuần đó |

Trong phạm vi giao dịch Spring thích hợp, các lời gọi Mapper có thể sử dụng phiên gắn với giao dịch tương ứng. Muốn điều này hoạt động đúng cần cấu hình factory, data source và transaction manager phù hợp.

Không tự gọi commit, rollback hoặc close trên `SqlSessionTemplate`. Khi framework sở hữu vòng đời phiên/giao dịch, ứng dụng thể hiện ranh giới nghiệp vụ qua cơ chế transaction của framework.

Một công việc chuyển sang luồng khác không tự kế thừa toàn bộ giao dịch đang chạy chỉ vì vẫn dùng cùng Mapper được inject. Cần xác định phạm vi giao dịch của công việc bất đồng bộ theo cách tích hợp thực tế.

## 12. ThreadLocal không tự giải quyết vòng đời

Đặt phiên hoặc tenant vào `ThreadLocal` có thể khiến dữ liệu gắn với một luồng, nhưng không tự làm nó gắn đúng với một request, một giao dịch hoặc một tác vụ bất đồng bộ.

Trong ứng dụng có thread pool, một luồng có thể lần lượt phục vụ nhiều request. Nếu ngữ cảnh không được dọn dẹp, request sau có thể nhận dữ liệu của request trước. Khi công việc chuyển luồng, ngữ cảnh cũng có thể không tồn tại ở nơi thực thi mới.

Nếu thiết kế có dùng ngữ cảnh theo luồng, phải xác định rõ:

1. Ai tạo và gán ngữ cảnh.
2. Ai sử dụng và trong khoảng thời gian nào.
3. Ai dọn dẹp trong `finally`, kể cả đường lỗi.
4. Công việc lồng nhau hoặc bất đồng bộ được xử lý thế nào.

Trong MyBatis thuần, truyền tham số tường minh và quản lý phiên trong một phạm vi rõ ràng thường dễ kiểm tra hơn tự tạo một cơ chế ngầm. Trong môi trường Spring, ưu tiên cơ chế vòng đời đã được tích hợp thay vì tự giữ một phiên thuần trong ThreadLocal riêng mà không phối hợp với transaction manager.

## 13. Quy trình chẩn đoán khi nghi có lẫn trạng thái

### Bước 1: Xác định đối tượng đang giữ giá trị

Tìm nơi đang lưu tenant, user ID, tham số, kết quả tạm hoặc phiên hiện tại. Phân biệt biến cục bộ, field instance, field static và ngữ cảnh theo luồng.

### Bước 2: Xác định ai dùng chung đối tượng đó

Một interceptor đăng ký một lần có thể nhận invocation từ nhiều phiên. Một service singleton có thể phục vụ nhiều request. Một object tham số cũng có thể bị dùng chung do mã ứng dụng, dù MyBatis không yêu cầu điều đó.

### Bước 3: Xác định vòng đời mong muốn của giá trị

Tenant hiện tại thuộc lời gọi; timeout mặc định thuộc cấu hình; các lệnh batch thuộc executor; một bộ đếm tổng số truy vấn thuộc số liệu dùng chung. Mỗi loại cần cách lưu khác nhau.

### Bước 4: Kiểm tra cache và giao dịch riêng biệt

Nếu giá trị cũ xuất hiện, xác định có SQL thật được gửi không, truy vấn đi qua cache nào và mức isolation hiện tại là gì. Không coi mọi dữ liệu cũ là do một registry cấu hình bị sai.

### Bước 5: Kiểm tra kết thúc tài nguyên

Xác nhận phiên tự mở luôn được đóng, các cursor được xử lý trong phạm vi hợp lệ và ngoại lệ không làm bỏ qua rollback hoặc dọn ngữ cảnh.

Khi ghi log, dùng định danh công việc, statement ID hoặc thông tin vòng đời cần thiết. Không dump toàn bộ cấu hình kết nối, token hoặc dữ liệu đầu vào nhạy cảm chỉ để phân biệt hai phiên.

## 14. Những kiểm tra có giá trị cho thiết kế phạm vi

Các tình huống dưới đây là định hướng kiểm thử tích hợp, không chỉ kiểm tra có gọi một setter hay không:

| Tình huống | Điều cần quan sát |
| --- | --- |
| Hai request đồng thời của hai tenant có cùng project ID | Mỗi request chỉ nhận dữ liệu tenant tương ứng |
| Hai phiên từ cùng factory | Có thể chung cấu hình nhưng không trộn giao dịch và local cache |
| Một phiên cập nhật rồi rollback | Phiên mới đọc dữ liệu không thấy thay đổi chưa được commit |
| Plugin chạy đồng thời | Dữ liệu invocation không bị ghi đè bởi invocation khác |
| TypeHandler xử lý nhiều giá trị song song | Kết quả chuyển đổi không phụ thuộc giá trị được xử lý trước đó |
| Cursor được duyệt trong và ngoài phạm vi tài nguyên | Thiết kế giữ tài nguyên đúng lúc cần đọc |
| Request lỗi giữa chừng | Không rò phiên, kết nối hoặc ngữ cảnh tenant cho công việc sau |

Nếu dùng kiểm thử song song để tìm lỗi lẫn tenant, cần bảo đảm hai tác vụ thực sự có thời điểm thực thi chồng lấn. Chỉ gọi tuần tự hai Mapper method không kiểm tra được một cuộc đua giữa các luồng.

Một kiểm tra identity của `Configuration` cũng không đủ chứng minh tính an toàn đồng thời. Nó chỉ xác nhận việc dùng chung cấu hình; còn plugin, handler và mã ứng dụng có tuân thủ phạm vi hay không phải được xem xét riêng.

## 15. Bài tập củng cố

### Bài tập 1: Phân loại trạng thái

Phân loại các mục: timeout mặc định, số tiền đang chuyển, TypeHandler đã đăng ký, các lệnh batch đang chờ, Mapper definition và cursor đang duyệt.

**Gợi ý:** timeout, đăng ký TypeHandler và Mapper definition thuộc cấu hình dùng chung. Số tiền thuộc lời gọi/nghiệp vụ; batch đang chờ thuộc executor; cursor thuộc quá trình đọc kết quả với tài nguyên đang sống.

### Bài tập 2: Tìm lỗi trong service singleton

Một service có hai trường `SqlSession session` và `long tenantId`. Mỗi request gán tenant mới rồi gọi Mapper từ session đó. Hãy chỉ ra hai nhóm lỗi độc lập.

**Gợi ý:** phiên thuần bị chia sẻ giữa nhiều công việc; tenant hiện tại cũng bị ghi đè giữa các request. Chỉ sửa một trong hai trường chưa giải quyết hết vấn đề.

### Bài tập 3: Giải thích kết quả cache

Hai lần gọi trong cùng phiên trả về cùng một object Java. Có thể kết luận `ResultMap` đang lưu object của request không?

**Gợi ý:** không. `ResultMap` là siêu dữ liệu ánh xạ; local cache có thể giữ và trả lại kết quả. Phải phân biệt định nghĩa ánh xạ với nơi lưu kết quả thực tế.

### Bài tập 4: Đánh giá một thay đổi runtime

Một request cần timeout dài hơn nên gọi `factory.getConfiguration().setDefaultStatementTimeout(60)` rồi định đặt lại thành `5` sau khi xong. Thiết kế này có giữ timeout riêng cho request không?

**Gợi ý:** không. Request đang sửa cấu hình dùng chung, có thể ảnh hưởng thành phần tạo hoặc đọc cấu hình trong lúc đó. Nên biểu diễn khác biệt ở phạm vi được MyBatis hoặc lớp tích hợp hỗ trợ rõ ràng, chẳng hạn cấu hình timeout cho statement phù hợp, thay vì dùng cặp setter để giả lập ngữ cảnh riêng.

## 16. Các nguyên tắc cần giữ

Hoàn tất cấu hình và các registry trước khi phục vụ công việc đồng thời. Dùng chung factory trong phạm vi đã thiết kế, đồng thời giữ phiên thuần ngắn hạn và gắn với đơn vị công việc.

Truyền tham số theo lời gọi; giữ plugin và TypeHandler không mang dữ liệu tạm của request trong field dùng chung. Xác định rõ ai sở hữu commit, rollback, cursor và việc đóng tài nguyên.

Khi gặp dữ liệu lẫn hoặc dữ liệu cũ, kiểm tra riêng siêu dữ liệu cấu hình, trạng thái phiên, trạng thái lời gọi, cache dùng chung và isolation của cơ sở dữ liệu. Nhìn đúng vòng đời của từng đối tượng là nền tảng để triển khai Mapper, SQL động, cache, batch và tích hợp Spring Boot nhất quán.