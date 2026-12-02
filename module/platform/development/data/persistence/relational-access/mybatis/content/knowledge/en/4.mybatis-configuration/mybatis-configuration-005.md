# DataSource UNPOOLED, POOLED, JNDI và nguồn kết nối bên ngoài

## 1. DataSource nằm ở đâu trong MyBatis?

Trong module **MYBATIS**, ứng dụng Java chủ động viết SQL và dùng Mapper, SqlSession, resultMap, SQL động hoặc TypeHandler để thực thi và ánh xạ dữ liệu. Trước khi một câu SQL tới cơ sở dữ liệu, MyBatis cần lấy được một kết nối JDBC. `DataSource` là đầu mối cung cấp kết nối đó.

Bài học thuộc chương **Cấu hình**, tập trung vào bốn cách cung cấp nguồn kết nối:

- `UNPOOLED`: tạo kết nối mà không dùng pool của MyBatis.
- `POOLED`: dùng pool kết nối tích hợp trong MyBatis.
- `JNDI`: tra cứu DataSource đã được môi trường đăng ký.
- DataSource bên ngoài được truyền vào MyBatis, chẳng hạn một pool do ứng dụng hoặc Spring quản lý.

Lựa chọn này ảnh hưởng đến độ trễ tạo kết nối, giới hạn tài nguyên, hành vi khi tải tăng, việc giải phóng kết nối và trách nhiệm khi dừng ứng dụng. Nó cũng cần phối hợp đúng với giao dịch, batch, kiểm thử và vận hành.

Sau bài học, bạn cần xác định được **ai tạo DataSource, ai mượn kết nối, ai quản lý giao dịch và ai đóng tài nguyên** trong từng phương án.

## 2. Phân biệt DataSource, Connection, SqlSession và giao dịch

```mermaid
flowchart TD
    A[Ứng dụng gọi Mapper] --> B[SqlSession và Executor]
    B --> C[Cơ chế quản lý giao dịch]
    C --> D[DataSource]
    D --> E[Connection JDBC]
    E --> F[Cơ sở dữ liệu]
```

| Thành phần | Trách nhiệm chính |
| --- | --- |
| DataSource | Cấp phát kết nối theo cách triển khai của nó |
| Connection | Thực hiện thao tác JDBC trên một kết nối được cấp |
| SqlSession | Phối hợp thực thi các thao tác MyBatis trong phạm vi công việc |
| Transaction manager/cơ chế giao dịch | Phối hợp commit, rollback và vòng đời giao dịch |
| Connection pool | Giữ, cho mượn, nhận lại và quản lý tập kết nối để tái sử dụng |

Một DataSource có thể có pool hoặc không có pool. JNDI là cơ chế tìm đối tượng theo tên, không phải tên của một thuật toán pool. Một factory MyBatis có thể dùng DataSource do nó được cấu hình tạo ra hoặc DataSource đã tồn tại từ bên ngoài.

Gọi `openSession()` cũng không nên được hiểu là chắc chắn lập tức tạo một kết nối vật lý mới. Tùy đường thực thi và cơ chế tích hợp, kết nối có thể chỉ được lấy khi công việc thực sự cần truy cập cơ sở dữ liệu.

## 3. Cấu hình DataSource trong môi trường MyBatis

Trong cấu hình MyBatis core, DataSource nằm trong một Environment, cùng với transaction manager:

```xml
<environments default="learning">
    <environment id="learning">
        <transactionManager type="JDBC"/>
        <dataSource type="UNPOOLED">
            <property name="driver" value="${db.driver}"/>
            <property name="url" value="${db.url}"/>
            <property name="username" value="${db.username}"/>
            <property name="password" value="${db.password}"/>
        </dataSource>
    </environment>
</environments>
```

Đoạn trên là một phần của tài liệu `<configuration>` hợp lệ. Các giá trị `${db...}` phải được cấp qua cơ chế properties phù hợp khi khởi tạo. Không đặt mật khẩu thật vào kho mã chỉ để hoàn thành cấu hình.

Hai dòng có vai trò độc lập:

```text
transactionManager → cách phối hợp giao dịch
DataSource         → cách cung cấp kết nối
```

Dùng pool không tự quyết định ranh giới commit/rollback. Dùng DataSource do container cung cấp cũng không tự chứng minh một giao dịch phân tán đã được cấu hình đúng.

Đối với các ví dụ truy vấn kiểm tra trong bài, giả định cơ sở dữ liệu là PostgreSQL. Với hệ quản trị khác, chọn driver, URL và câu lệnh kiểm tra tương ứng.

## 4. UNPOOLED — kết nối không được giữ trong pool của MyBatis

### 4.1. Cơ chế hoạt động

Với `UNPOOLED`, MyBatis dùng DataSource không có cơ chế giữ tập kết nối để cho nhiều công việc mượn lại. Khi cần cấp một kết nối mới theo cách dùng thông thường, DataSource tạo kết nối thông qua JDBC driver; đóng kết nối không trả nó vào một pool của MyBatis.

```text
Công việc A → lấy kết nối → dùng → đóng
Công việc B → lấy kết nối → dùng → đóng
```

Trong cùng một phiên/giao dịch đã lấy kết nối, nhiều câu SQL vẫn có thể dùng kết nối đó. `UNPOOLED` không có nghĩa mỗi câu SQL trong cùng giao dịch bắt buộc mở một kết nối vật lý riêng.

### 4.2. Cấu hình mẫu

```xml
<dataSource type="UNPOOLED">
    <property name="driver" value="org.postgresql.Driver"/>
    <property name="url" value="${db.url}"/>
    <property name="username" value="${db.username}"/>
    <property name="password" value="${db.password}"/>
</dataSource>
```

JDBC driver phải có trên runtime classpath. Thay `type` không tự tải driver hoặc tạo cơ sở dữ liệu.

### 4.3. Phạm vi sử dụng dễ hiểu

UNPOOLED thuận tiện cho chương trình học ngắn, công cụ dòng lệnh chạy ít thao tác hoặc bài thử muốn tránh thêm vòng đời pool. Cần đánh giá chi phí thiết lập kết nối trước khi dùng với tải lớn.

Mỗi lần tạo kết nối có thể bao gồm thiết lập mạng, xác thực và khởi tạo trạng thái phiên cơ sở dữ liệu. Với nhiều công việc ngắn lặp lại, chi phí này có thể chiếm phần đáng kể của thời gian xử lý.

UNPOOLED cũng không có hàng chờ giới hạn kết nối giống một pool. Ứng dụng mở nhiều kết nối đồng thời vẫn có thể chạm giới hạn của cơ sở dữ liệu. Nếu không có pool, khả năng điều tiết tải phải được xem xét ở các tầng liên quan.

## 5. POOLED — pool tích hợp của MyBatis

### 5.1. Cơ chế mượn và trả

Với `POOLED`, DataSource duy trì các kết nối để tái sử dụng. Công việc mượn một kết nối logic, thực thi SQL rồi trả lại theo cơ chế pool.

```mermaid
flowchart LR
    A[Công việc A] --> P[Pool]
    B[Công việc B] --> P
    C[Công việc C] --> P
    P --> D[Kết nối vật lý 1]
    P --> E[Kết nối vật lý 2]
    P --> F[Kết nối vật lý khác trong giới hạn]
```

Khi caller đóng kết nối đang mượn, pool có thể nhận lại kết nối vật lý thay vì đóng ngay nó. Kết nối vật lý vẫn có thể bị loại bỏ khi không còn hợp lệ, khi pool thay đổi trạng thái hoặc khi pool bị đóng.

Có pool không loại bỏ yêu cầu đóng SqlSession. Phiên chưa được giải phóng đúng cách có thể giữ kết nối ở trạng thái đang mượn, làm công việc khác phải chờ.

### 5.2. Cấu hình mẫu cho bài lab

```xml
<dataSource type="POOLED">
    <property name="driver" value="org.postgresql.Driver"/>
    <property name="url" value="${db.url}"/>
    <property name="username" value="${db.username}"/>
    <property name="password" value="${db.password}"/>

    <property name="poolMaximumActiveConnections" value="5"/>
    <property name="poolMaximumIdleConnections" value="2"/>
    <property name="poolMaximumCheckoutTime" value="20000"/>
    <property name="poolTimeToWait" value="20000"/>
    <property name="poolPingEnabled" value="false"/>
</dataSource>
```

Các số trên chỉ tạo một cấu hình minh họa để thí nghiệm, không phải giá trị khuyến nghị cho production. Cần chọn theo tải, số instance, thời gian giữ kết nối và giới hạn cơ sở dữ liệu.

### 5.3. Ý nghĩa các thuộc tính

| Thuộc tính | Ý nghĩa sử dụng |
| --- | --- |
| `poolMaximumActiveConnections` | Giới hạn kết nối đang được pool cho mượn |
| `poolMaximumIdleConnections` | Giới hạn kết nối nhàn rỗi được giữ để tái sử dụng |
| `poolMaximumCheckoutTime` | Ngưỡng thời gian checkout liên quan đến cơ chế xử lý kết nối bị giữ quá lâu của pool |
| `poolTimeToWait` | Khoảng chờ của pool trong đường chờ cấp kết nối, tính bằng mili giây |
| `poolPingEnabled` | Bật kiểm tra kết nối bằng ping theo cơ chế pool |
| `poolPingQuery` | SQL dùng cho ping khi cơ chế này hoạt động |
| `poolPingConnectionsNotUsedFor` | Ngưỡng không sử dụng liên quan đến điều kiện ping, tính bằng mili giây |

Không đồng nhất `poolTimeToWait` với một cam kết rằng toàn bộ lời gọi ứng dụng chắc chắn thất bại sau đúng khoảng thời gian đó. Cũng không xem `poolMaximumCheckoutTime` như timeout câu SQL hoặc thời hạn giao dịch nghiệp vụ. Cần đọc và kiểm chứng hành vi cụ thể của pool đang dùng khi thiết kế giới hạn thời gian.

### 5.4. Ping kết nối

Đối với PostgreSQL, một đoạn cấu hình minh họa khi bật ping:

```xml
<property name="poolPingEnabled" value="true"/>
<property name="poolPingQuery" value="SELECT 1"/>
<property name="poolPingConnectionsNotUsedFor" value="60000"/>
```

Câu ping phải hợp lệ với hệ quản trị và quyền của tài khoản. Kiểm tra kết nối có chi phí; không mặc định ping càng thường xuyên càng tốt.

Ping cũng không chứng minh truy vấn nghiệp vụ sẽ hoàn tất. Sau một lần kiểm tra hợp lệ, kết nối hoặc cơ sở dữ liệu vẫn có thể gặp sự cố ở thời điểm thực thi tiếp theo.

### 5.5. Khi kết nối bị giữ quá lâu

Một giao dịch dài có thể giữ kết nối trong suốt quá trình thực hiện công việc. Nếu service gọi thêm API mạng chậm hoặc chờ thao tác người dùng trong phạm vi đó, pool có thể bị chiếm dụng dù SQL riêng lẻ chạy nhanh.

Cần rút gọn phạm vi giao dịch theo yêu cầu nhất quán, kiểm tra các nhánh ngoại lệ và bảo đảm đóng tài nguyên. Tăng số kết nối chỉ giúp khi thiếu năng lực cấp kết nối là vấn đề thực, không sửa được mọi rò rỉ hoặc truy vấn chậm.

## 6. JNDI — lấy DataSource đã được môi trường đăng ký

### 6.1. JNDI giải quyết việc tìm nguồn kết nối

Trong một số môi trường container hoặc application server, DataSource được tạo và đăng ký dưới một tên JNDI. MyBatis tra cứu tên đó thay vì tự dựng DataSource từ driver, URL và mật khẩu trong cấu hình của mình.

```text
Container tạo và quản lý DataSource
    → đăng ký tên JNDI
        → MyBatis lookup
            → sử dụng DataSource đã có
```

DataSource được tra cứu có thể là một pool do container quản lý. `type="JNDI"` không tự tạo pool mới và không nói lên kích thước pool đó.

### 6.2. Ví dụ cấu hình

```xml
<environments default="container">
    <environment id="container">
        <transactionManager type="JDBC"/>
        <dataSource type="JNDI">
            <property name="data_source"
                      value="java:comp/env/jdbc/LearningDB"/>
        </dataSource>
    </environment>
</environments>
```

Tên `java:comp/env/jdbc/LearningDB` là ví dụ; môi trường triển khai phải thực sự đăng ký tài nguyên tương ứng. Thuộc tính của MyBatis JNDI DataSourceFactory dùng tên `data_source`, không phải tùy ý đổi thành `name` hoặc `url`.

Tùy naming context, cấu hình có thể cần `initial_context` hoặc các thuộc tính môi trường JNDI. Các giá trị phải theo hợp đồng của container, không sao chép tên từ máy khác rồi giả định chúng tồn tại.

### 6.3. Vì sao ví dụ dùng JDBC transaction manager?

Việc container cấp DataSource không tự đồng nghĩa mọi thao tác đang tham gia JTA hoặc giao dịch phân tán. Ví dụ trên mô tả trường hợp ứng dụng vẫn quản lý giao dịch JDBC cục bộ trên nguồn kết nối được tra cứu.

Nếu môi trường thực sự quản lý giao dịch bên ngoài, cần cấu hình cơ chế giao dịch tương ứng. Với MyBatis core, `MANAGED` là một lựa chọn dành cho tình huống giao dịch được bên ngoài quản lý; các quyết định về commit/rollback không còn giống ví dụ JDBC trực tiếp.

Một thiết lập có thể xuất hiện khi hợp đồng container yêu cầu không để MyBatis đóng kết nối:

```xml
<transactionManager type="MANAGED">
    <property name="closeConnection" value="false"/>
</transactionManager>
```

Chỉ dùng thiết lập đó khi hiểu bên nào sẽ giải phóng kết nối. Không dùng `closeConnection=false` như một cách chung để “tối ưu” vì nó có thể làm mất trách nhiệm giải phóng tài nguyên trong mô hình khác.

### 6.4. Vì sao lookup lỗi khi chạy Java main?

Một chương trình Java thuần thường không có naming context và DataSource JNDI giống application server. Lỗi lookup lúc đó không chứng minh PostgreSQL ngừng hoạt động; có thể đơn giản là tài nguyên chưa được đăng ký trong môi trường hiện tại.

Khi chuyển từ container sang chương trình thử, cần cung cấp naming environment phù hợp hoặc chọn cách cấp DataSource khác cho bài thử.

## 7. DataSource bên ngoài — tái sử dụng nguồn kết nối đã có

### 7.1. Khi nào dùng cách này?

Ứng dụng có thể đã có một DataSource được tạo bởi mã bootstrap, DI container hoặc framework. Thay vì tạo thêm pool trong MyBatis, truyền chính đối tượng đó vào cấu hình.

Lợi ích quan trọng là một nguồn cấu hình và một bên quản lý vòng đời rõ ràng. Pool có thể được quan sát, cấu hình và đóng theo cơ chế chung của ứng dụng.

Các pool bên ngoài có tên thuộc tính và hợp đồng khác nhau. Không đưa `poolMaximumActiveConnections` của MyBatis vào một pool khác rồi kỳ vọng nó có cùng tác dụng.

### 7.2. Ví dụ Java chỉ phụ thuộc interface DataSource

Đoạn dưới giả định caller đã tạo một DataSource PostgreSQL phù hợp. Nó không tự tạo hoặc đóng pool của caller:

```java
package example.mybatis;

import javax.sql.DataSource;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class ExternalDataSourceMyBatis {
    public interface ProbeMapper {
        @Select("SELECT 1")
        int selectOne();
    }

    private ExternalDataSourceMyBatis() {
    }

    public static SqlSessionFactory create(DataSource dataSource) {
        if (dataSource == null) {
            throw new IllegalArgumentException("DataSource không được null");
        }
        Environment environment = new Environment(
                "external", new JdbcTransactionFactory(), dataSource);
        Configuration configuration = new Configuration(environment);
        configuration.addMapper(ProbeMapper.class);
        return new SqlSessionFactoryBuilder().build(configuration);
    }
}
```

Sử dụng factory trong Java thuần:

```java
SqlSessionFactory factory = ExternalDataSourceMyBatis.create(dataSource);
try (SqlSession session = factory.openSession()) {
    int value = session.getMapper(
            ExternalDataSourceMyBatis.ProbeMapper.class).selectOne();
    if (value != 1) {
        throw new IllegalStateException("Kết quả kiểm tra không đúng");
    }
}
```

Các kiểu `SqlSessionFactory` và `SqlSession` ở phần sử dụng thuộc package `org.apache.ibatis.session`. Ví dụ dùng `JdbcTransactionFactory` cho Java thuần; không dùng nguyên cấu hình này để tự thay cơ chế giao dịch đã được Spring quản lý.

Nếu caller đưa cùng một DataSource vào hai factory, hai factory không tự tạo thêm hai pool riêng. Chúng dùng nguồn kết nối được truyền vào; tổng tài nguyên thực tế phụ thuộc DataSource đó và các nguồn khác tồn tại trong ứng dụng.

### 7.3. Không bọc một pool bằng một pool khác

Một thiết kế khó quản lý là tạo một DataSource có pool rồi lại thêm một lớp pool khác phía trên. Hai lớp có thể có hàng chờ, kiểm tra kết nối và vòng đời khác nhau, làm quan sát tài nguyên và xử lý lỗi phức tạp hơn.

MyBatis cần một DataSource phù hợp, không cần mọi tầng đều giữ thêm một pool. Khi đã có pool do môi trường quản lý, ưu tiên xác định cách tái sử dụng đúng đối tượng đó.

## 8. DataSource trong Spring Boot và MyBatis-Spring

Trong ứng dụng Spring, DataSource thường được quản lý dưới dạng bean. MyBatis-Spring sử dụng DataSource đó để phối hợp phiên với ngữ cảnh giao dịch Spring.

`SqlSessionFactoryBean` là thành phần tích hợp tạo factory. Ví dụ cấu hình thủ công có thể truyền DataSource như sau:

```java
@Bean
public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
        throws Exception {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    return factoryBean.getObject();
}
```

Các kiểu thuộc `org.springframework.context.annotation.Bean`, `javax.sql.DataSource`, `org.apache.ibatis.session.SqlSessionFactory` và `org.mybatis.spring.SqlSessionFactoryBean`.

Đây chỉ minh họa cách truyền nguồn kết nối, chưa phải toàn bộ cấu hình ứng dụng: Mapper XML, Mapper scanning và các thành phần khác vẫn cần cấu hình theo dự án. Nếu cơ chế tự cấu hình đã tạo đúng factory, không thêm bean thủ công chỉ để lặp lại cùng công việc.

### Những điểm cần giữ đúng

- DataSource mà MyBatis dùng phải phối hợp với transaction manager tương ứng.
- Để MyBatis-Spring thực hiện cơ chế quản lý giao dịch tích hợp; không tự chèn commit/rollback của phiên vào service như Java thuần.
- Không mong phần `<environments>` trong XML core thay thế cho DataSource đã được cấu hình qua cơ chế tích hợp.
- Với nhiều DataSource, liên kết từng nhóm Mapper, factory và transaction manager phải tường minh.
- Khi dùng DataSource JNDI do Spring tra cứu, MyBatis vẫn có thể chỉ nhận một bean DataSource bên ngoài; không nhất thiết phải lookup lại trong XML MyBatis.

Trong trường hợp dùng giao dịch JDBC của Spring, cấu hình transaction manager và factory cần dùng nguồn kết nối tương ứng để các thao tác thực sự tham gia cùng giao dịch. Hai đối tượng được tạo với cùng URL chưa đủ để khẳng định chúng chia sẻ ngữ cảnh giao dịch.

## 9. Auto-commit và isolation không phải tính năng của riêng pool

DataSource hoặc driver có thể cung cấp trạng thái mặc định của kết nối. Khi MyBatis hoặc framework mở một giao dịch, chúng có thể thiết lập auto-commit và isolation theo cách sử dụng.

Ví dụ Java thuần:

```java
try (SqlSession session = sessionFactory.openSession(false)) {
    // Thực hiện các thao tác ghi của cùng đơn vị công việc.
    // Commit khi tất cả thành công, rollback theo luồng lỗi.
}
```

`false` yêu cầu chế độ không auto-commit cho phiên theo đường sử dụng đó. Chỉ có đoạn mở phiên như trên chưa làm thao tác ghi tự thành công; caller vẫn phải thực hiện xử lý giao dịch đầy đủ.

Các câu hỏi cần trả lời:

1. Ai quyết định auto-commit trong luồng hiện tại?
2. Ai gọi commit/rollback hoặc điều phối giao dịch bên ngoài?
3. Khi kết nối được trả lại pool, trạng thái nào được khôi phục theo hợp đồng của pool/framework?
4. Nếu mã nghiệp vụ thay đổi schema, read-only hoặc isolation, sự thay đổi đó được quản lý và khôi phục ra sao?

Không tự ý giữ trạng thái của một request trên kết nối được dùng lại cho request khác. Khả năng reset trạng thái cụ thể phải được xem xét theo pool và cơ chế tích hợp đang dùng.

## 10. Quyền sở hữu và đóng tài nguyên

| Mô hình | Ai tạo nguồn kết nối? | Công việc thường phải giải phóng gì? | Ai xử lý khi dừng? |
| --- | --- | --- | --- |
| UNPOOLED trong MyBatis core | Cấu hình MyBatis | Phiên/kết nối theo cơ chế JDBC đang dùng | Thành phần ứng dụng sở hữu tài nguyên liên quan |
| POOLED trong MyBatis core | Cấu hình MyBatis | Trả kết nối bằng cách kết thúc đúng phạm vi phiên | Thành phần sở hữu pool |
| JNDI container | Container hoặc môi trường naming | Theo cơ chế giao dịch và cấp phát đã cấu hình | Container/chủ sở hữu nguồn kết nối |
| Pool ngoài do Java bootstrap tạo | Mã bootstrap | Phiên công việc; không đóng toàn bộ pool sau mỗi lần gọi | Mã quản lý vòng đời pool |
| DataSource bean trong Spring | Cấu hình Spring hoặc nguồn được tích hợp | Cơ chế phiên/giao dịch Spring | Cơ chế vòng đời bean hoặc chủ sở hữu bên ngoài |

`DataSource` là interface cấp kết nối, không bảo đảm mọi implementation đều cung cấp cùng phương thức đóng pool. Không gọi một phương thức `close()` tùy ý trên mọi DataSource bằng cách ép kiểu ngẫu nhiên.

Với pool tích hợp `org.apache.ibatis.datasource.pooled.PooledDataSource`, có phương thức `forceCloseAll()` để đóng các kết nối pool quản lý. Đây là thao tác vòng đời của bên sở hữu pool, không gọi sau mỗi truy vấn vì có thể ảnh hưởng công việc đang dùng pool.

`SqlSessionFactory` không phải tài nguyên có thể đóng giống SqlSession qua một hợp đồng `close()` thông thường. Ứng dụng cần quản lý đúng tài nguyên nền do mình tạo, đặc biệt khi khởi tạo lại trong kiểm thử hoặc khi dừng tiến trình.

Không đóng DataSource JNDI dùng chung nếu container mới là bên sở hữu nó. Cũng không để hai thành phần cùng nghĩ bên kia sẽ đóng một pool do ứng dụng tự tạo.

## 11. Kiểm tra nguồn kết nối theo từng mức

### Mức 1: cấu hình và dependency

Xác minh:

- Driver có trên runtime classpath nếu môi trường cần ứng dụng cung cấp driver.
- URL, tài khoản và nguồn mật khẩu đến từ đúng môi trường.
- Environment được chọn đúng.
- Với JNDI, tên lookup tồn tại và trả về đối tượng DataSource thích hợp.
- Với nguồn bên ngoài, factory nhận đúng bean/đối tượng dự kiến.

### Mức 2: mượn, dùng và trả một kết nối

Một kiểm tra JDBC tối thiểu với PostgreSQL:

```java
try (java.sql.Connection connection = dataSource.getConnection();
     java.sql.PreparedStatement statement =
             connection.prepareStatement("SELECT 1");
     java.sql.ResultSet result = statement.executeQuery()) {
    if (!result.next() || result.getInt(1) != 1) {
        throw new IllegalStateException("Kiểm tra JDBC không đạt");
    }
}
```

Bước này xác minh đường DataSource → JDBC → cơ sở dữ liệu cho lần chạy đó. Nó không kiểm tra Mapper XML hay resultMap của MyBatis.

### Mức 3: truy vấn qua MyBatis

Dùng Mapper tối thiểu như `ProbeMapper` ở phần trước, mở và đóng phiên đúng cách. Kiểm tra kết quả cụ thể thay vì chỉ xác nhận không ném ngoại lệ.

### Mức 4: lỗi và giao dịch

Trong môi trường thử, thực hiện một nghiệp vụ ghi có nhiều bước, cố ý làm một bước thất bại rồi xác minh rollback bằng phiên mới. Điều này kiểm tra sự phối hợp giữa nguồn kết nối và cơ chế giao dịch.

### Mức 5: tải đồng thời và phục hồi

Đo khi có nhiều công việc cùng mượn kết nối. Thử trường hợp kết nối nhàn rỗi bị môi trường mạng hoặc cơ sở dữ liệu đóng, rồi xem công việc tiếp theo được xử lý thế nào.

Một lần `SELECT 1` thành công khi khởi động chưa chứng minh pool sẽ hoạt động đúng sau thời gian nhàn rỗi dài hoặc trong giờ cao điểm.

## 12. Đọc các loại timeout cho đúng

| Giới hạn thời gian | Điều chủ yếu cần kiểm soát |
| --- | --- |
| Chờ lấy kết nối | Công việc chờ nguồn kết nối có sẵn |
| Thiết lập kết nối | Quá trình tạo kết nối vật lý mới |
| Thực thi statement | Thời gian câu lệnh JDBC được phép chạy theo cơ chế hỗ trợ |
| Chờ khóa | Thời gian chờ tài nguyên khóa trong cơ sở dữ liệu |
| Giao dịch | Phạm vi thời gian của đơn vị giao dịch |
| Request | Thời gian toàn bộ yêu cầu ở tầng ứng dụng |

Tên thuộc tính, đơn vị và mức độ bảo đảm phụ thuộc thành phần cung cấp. Không sao chép một giá trị mili giây của pool sang một thuộc tính tính bằng giây mà không chuyển đổi.

Một request có thể hết thời gian trong khi cơ sở dữ liệu vẫn còn thực thi nếu cơ chế hủy và timeout giữa các tầng không phối hợp. Cần quan sát cả trạng thái ứng dụng lẫn cơ sở dữ liệu, không chỉ thông báo gửi về client.

## 13. Chọn kích thước và quan sát pool

Khi chọn giới hạn kết nối, xét tối thiểu:

- Giới hạn kết nối tổng của cơ sở dữ liệu.
- Số instance ứng dụng và số pool trên mỗi instance.
- Kết nối dành cho công cụ vận hành, migration và ứng dụng khác.
- Thời gian trung bình và thời gian đuôi mà mỗi công việc giữ kết nối.
- Tải đồng thời, giới hạn luồng xử lý và hành vi chờ khi hết kết nối.

Ví dụ, ba instance, mỗi instance có một pool giới hạn 10 kết nối, có thể yêu cầu tổng cộng tới 30 kết nối cho nhóm pool đó. Còn phải cộng các nguồn kết nối khác. Nếu nhiều factory dùng chung một pool thì không nhân giới hạn thêm chỉ vì có nhiều factory.

Theo dõi các tín hiệu nếu pool cung cấp:

| Tín hiệu | Cách diễn giải ban đầu |
| --- | --- |
| Kết nối active thường xuyên chạm giới hạn | Nhu cầu cao, giữ kết nối lâu hoặc rò rỉ cần điều tra |
| Số công việc chờ tăng | Nguồn kết nối không đáp ứng kịp hoặc truy vấn/giao dịch kéo dài |
| Thời gian mượn kết nối tăng | Điểm nghẽn có thể nằm trước khi SQL được thực thi |
| Tạo/hủy kết nối nhiều | Cần xem timeout môi trường, kiểm tra hợp lệ và cấu hình vòng đời |
| Kết nối idle lớn trong thời gian dài | Có thể cấp dư, nhưng phải xét chu kỳ tải thực tế |

Cache có thể giảm một số lần thực thi SQL, nhưng không sửa một đường ghi bị giữ giao dịch quá lâu. Batch có thể giảm một phần chi phí gửi lệnh, đồng thời có thể giữ kết nối và khóa lâu hơn nếu ranh giới lô không phù hợp. Cần đo theo toàn bộ đơn vị công việc.

## 14. Bảng so sánh để ra quyết định

| Phương án | Nguồn tạo DataSource | Tái sử dụng kết nối | Trường hợp minh họa | Điều cần xác minh |
| --- | --- | --- | --- | --- |
| UNPOOLED | MyBatis core | Không có pool MyBatis | Chương trình học một truy vấn | Chi phí mở kết nối và giới hạn đồng thời |
| POOLED | MyBatis core | Pool tích hợp | Học cơ chế mượn/trả và cấu hình pool | Giới hạn, kiểm tra hợp lệ, vòng đời pool |
| JNDI | Môi trường đăng ký tài nguyên | Theo DataSource được lookup | Ứng dụng chạy trong container có tài nguyên dùng chung | Tên JNDI, quyền sở hữu, giao dịch |
| Bên ngoài | Bootstrap/framework/container | Theo implementation được cấp | Ứng dụng đã có DataSource được quản lý | Không tạo trùng pool, đúng transaction manager |

Không có lựa chọn đúng chỉ dựa trên số lượng dòng cấu hình. Lựa chọn cần khớp mô hình triển khai và khả năng vận hành của dự án.

## 15. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Câu hỏi kiểm tra trước |
| --- | --- |
| Không tìm thấy driver | Runtime classpath và classloader có driver phù hợp không? |
| JNDI lookup thất bại | Tên tài nguyên có tồn tại trong naming context hiện tại không? |
| Chương trình chậm trước khi thấy SQL | Đang chờ kết nối hay chờ tạo kết nối mới? |
| Cạn pool sau nhiều lần gọi | Phiên có được đóng ở mọi nhánh lỗi không? |
| SQL nhanh nhưng active vẫn cao | Giao dịch có giữ kết nối trong lúc làm việc ngoài cơ sở dữ liệu không? |
| Cấu hình pool dường như không tác dụng | Thuộc tính có thuộc đúng implementation và đúng DataSource đang được dùng không? |
| Rollback không bao phủ nhiều Mapper | Chúng có cùng ngữ cảnh giao dịch và nguồn kết nối tương ứng không? |
| Dừng ứng dụng vẫn còn tài nguyên nền | Bên tạo pool đã cấu hình hủy tài nguyên chưa? |
| Mỗi lần gọi tạo thêm nhiều kết nối | Factory/DataSource có bị tạo lại theo request không? |

Không xử lý mọi lỗi bằng cách tăng pool hoặc bật auto-commit. Tăng pool có thể chuyển áp lực xuống cơ sở dữ liệu; bật auto-commit có thể phá vỡ tính nguyên tử của nghiệp vụ nhiều bước.

## 16. Bài thực hành

### Bài 1: so sánh UNPOOLED và POOLED

Chạy cùng một chuỗi công việc ngắn với hai cấu hình trong môi trường thử. Mỗi công việc mở và đóng phiên riêng, còn factory được tạo một lần cho mỗi cấu hình thử.

Quan sát thời gian lấy kết nối, thời gian truy vấn và dấu hiệu tái sử dụng ở nguồn kết nối. Không suy luận kết nối vật lý chỉ từ danh tính đối tượng proxy Java, vì một pool có thể tạo wrapper cho mỗi lần mượn.

### Bài 2: giữ kết nối có chủ đích

Trong bài lab với giới hạn nhỏ, cho một số tác vụ giữ kết nối trong khoảng thời gian được kiểm soát, rồi cho tác vụ khác xin kết nối. Quan sát hàng chờ hoặc hành vi pool.

Sau thử nghiệm, bảo đảm mọi tài nguyên được giải phóng. Không thực hiện thử nghiệm này trên pool đang phục vụ người dùng thật.

### Bài 3: dùng DataSource bên ngoài

Tạo một DataSource theo cơ chế của dự án và truyền vào cấu hình Java của MyBatis. Xác minh factory tham chiếu đúng nguồn đó và việc kết thúc một phiên không đóng toàn bộ nguồn dùng chung.

Ghi rõ thành phần nào chịu trách nhiệm đóng pool khi chương trình dừng.

### Bài 4: mô tả mô hình JNDI

Nếu có container cung cấp JNDI, xác minh tên lookup và thử truy vấn. Nếu chưa có môi trường đó, mô tả cấu hình cần được container cung cấp, không tạo một tên JNDI trong XML rồi coi như tài nguyên đã tồn tại.

Với cả hai trường hợp, nêu riêng nguồn kết nối và cơ chế giao dịch.

## 17. Câu hỏi tự kiểm tra

1. Vì sao UNPOOLED không có nghĩa mỗi SQL trong cùng giao dịch dùng một kết nối riêng?
2. Khi gọi `close()` trên kết nối mượn từ pool, điều gì khác với đóng một kết nối không qua pool?
3. Vì sao `poolTimeToWait` không nên được xem là timeout toàn bộ request?
4. JNDI lookup và tạo pool khác nhau thế nào?
5. Khi nào DataSource từ JNDI vẫn có thể đi với giao dịch JDBC cục bộ?
6. Vì sao cùng URL chưa đủ để khẳng định hai Mapper tham gia cùng giao dịch Spring?
7. Ai được phép đóng pool do container sở hữu?
8. Nhiều factory dùng một DataSource có tự tạo nhiều pool không?
9. Vì sao một lần ping thành công chưa bảo đảm truy vấn nghiệp vụ tiếp theo thành công?
10. Khi cạn pool, cần kiểm tra những gì trước khi tăng giới hạn kết nối?

Nền tảng cấu hình đúng là biết rõ nguồn kết nối thực tế, phạm vi mượn/trả và quyền sở hữu tài nguyên. Từ đó, các quyết định về giao dịch, batch, cache và hiệu năng MyBatis mới có thể được kiểm thử và vận hành một cách nhất quán.