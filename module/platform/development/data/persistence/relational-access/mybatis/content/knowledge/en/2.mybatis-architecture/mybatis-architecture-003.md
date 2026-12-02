# SqlSessionFactory và phạm vi sử dụng

## 1. Vị trí của SqlSessionFactory trong kiến trúc MyBatis

Trong module **MYBATIS**, ứng dụng Java chủ động viết SQL và dùng MyBatis để ánh xạ tham số cùng kết quả một cách nhất quán. Để Mapper, `resultMap`, SQL động, TypeHandler, giao dịch, cache hay batch hoạt động theo cùng cấu hình, ứng dụng cần một điểm khởi tạo ổn định. `SqlSessionFactory` đảm nhiệm vai trò đó: tạo các `SqlSession` dựa trên cấu hình MyBatis đã được xây dựng.

Bài học thuộc chương **Kiến trúc**, tập trung vào câu hỏi: tạo factory khi nào, giữ nó ở đâu, có được chia sẻ hay không, và dùng nó khác gì so với dùng một phiên làm việc.

Một cách hình dung ban đầu:

> Factory là nơi tạo phiên theo một bộ cấu hình; phiên là nơi ứng dụng thực hiện công việc truy cập dữ liệu trong một phạm vi cụ thể.

Factory không phải một kết nối JDBC đang mở, không phải một giao dịch và không phải nơi chứa dữ liệu riêng của từng yêu cầu.

Sau bài học, bạn cần làm được ba việc:

- Chọn đúng vòng đời cho `SqlSessionFactoryBuilder`, `SqlSessionFactory`, `SqlSession` và Mapper.
- Tạo và sử dụng factory trong Java thuần mà không rò rỉ phiên hoặc chia sẻ phiên giữa các luồng.
- Nhận diện phần quản lý vòng đời đã được MyBatis-Spring tiếp quản khi tích hợp Spring Boot.

## 2. Chuỗi khởi tạo và thực thi

```mermaid
flowchart TD
    A[Cấu hình MyBatis và thuộc tính kết nối] --> B[SqlSessionFactoryBuilder]
    B --> C[SqlSessionFactory dùng lâu dài]
    C --> D[SqlSession cho một đơn vị công việc]
    D --> E[Mapper lấy từ phiên]
    E --> F[Mapped statement và tham số]
    F --> G[JDBC và cơ sở dữ liệu]
    G --> H[Ánh xạ kết quả về Java]
    H --> E
```

Chuỗi này có hai giai đoạn cần phân biệt.

**Giai đoạn khởi tạo:** ứng dụng đọc cấu hình, xử lý Mapper và tạo cấu trúc cần thiết để thực thi. Factory được dựng trong giai đoạn này và được giữ lại để sử dụng lâu dài.

**Giai đoạn xử lý công việc:** ứng dụng mở phiên, lấy Mapper, gọi phương thức, quyết định commit hoặc rollback nếu đang quản lý giao dịch trực tiếp, rồi đóng phiên.

Không cần dựng lại factory để thực hiện một truy vấn khác. Cùng một factory có thể tạo nhiều phiên độc lập phục vụ nhiều công việc hoặc nhiều luồng.

## 3. Phân biệt phạm vi của bốn đối tượng

| Đối tượng | Vai trò | Phạm vi thường phù hợp | Quy tắc sử dụng |
| --- | --- | --- | --- |
| `SqlSessionFactoryBuilder` | Dựng factory từ cấu hình | Một lần khởi tạo | Dùng xong không cần giữ lại |
| `SqlSessionFactory` | Tạo các phiên theo cấu hình | Vòng đời ứng dụng hoặc cấu hình tương ứng | Chia sẻ factory đã khởi tạo, giữ cấu hình ổn định |
| `SqlSession` trực tiếp | Thực thi công việc, phối hợp executor và giao dịch | Một đơn vị công việc ngắn | Không chia sẻ giữa các luồng; luôn đóng |
| Mapper lấy từ `SqlSession` trực tiếp | Proxy gọi statement qua phiên | Không vượt quá vòng đời phiên | Không giữ lại sau khi phiên đóng |

### SqlSessionFactoryBuilder không phải thành phần nghiệp vụ

Builder phục vụ việc dựng factory. Giữ builder trong từng service hoặc gọi builder trước mỗi truy vấn làm lẫn lộn khởi tạo với xử lý nghiệp vụ.

### Factory thường sống lâu, phiên thường sống ngắn

Ứng dụng có thể giữ một factory cho toàn bộ thời gian chạy nếu chỉ có một cấu hình truy cập dữ liệu. Mỗi lần cần thực hiện một đơn vị công việc, ứng dụng lấy một phiên mới từ factory.

Một đơn vị công việc có thể gồm một truy vấn đọc hoặc nhiều thao tác ghi trong cùng giao dịch. Không có quy tắc bắt buộc một phiên luôn tương ứng với đúng một câu SQL.

### Mapper cần được phân biệt theo cách lấy

Mapper lấy qua `session.getMapper(...)` gắn với chính phiên đó. Mapper được inject thông qua MyBatis-Spring thường đi qua cơ chế quản lý phiên của Spring; không áp dụng máy móc quy tắc giữ Mapper trực tiếp cho trường hợp tích hợp này.

## 4. Factory lưu giữ những gì?

Ở góc nhìn sử dụng, factory liên kết với một đối tượng `Configuration` chứa các thông tin như:

- Mapped statement tương ứng với các thao tác SQL.
- Result map và thông tin ánh xạ kiểu.
- Type alias, TypeHandler và plugin đã đăng ký.
- Các thiết lập về executor, ánh xạ và cache.
- Môi trường đang dùng, bao gồm DataSource và cơ chế quản lý giao dịch tương ứng.

Một factory được dựng cho một môi trường đang được chọn. Việc XML có nhiều `<environment>` không khiến mỗi lời gọi `openSession()` tự chọn một cơ sở dữ liệu bất kỳ.

Factory không chứa email của người dùng đang đăng nhập, bộ lọc tìm kiếm hiện tại hoặc số tiền của đơn đang tạo. Những giá trị đó thuộc tham số của lần gọi Mapper hoặc ngữ cảnh nghiệp vụ, không thuộc cấu hình dùng chung.

### Cấu hình nên ổn định sau khi khởi tạo

Việc factory có thể được chia sẻ không có nghĩa mọi đối tượng đi qua cấu hình đều tự động an toàn khi bị sửa đồng thời. Không nên thêm Mapper, đổi Environment hoặc thay TypeHandler trong lúc các luồng đang thực thi truy vấn thông thường.

Các plugin, TypeHandler và thành phần tùy chỉnh có thể được nhiều phiên cùng sử dụng. Chúng cần được thiết kế phù hợp, tránh giữ trạng thái thay đổi theo từng yêu cầu trong field dùng chung.

Phương thức `getConfiguration()` hữu ích để tìm hiểu hoặc tích hợp, nhưng không nên biến nó thành một bảng thiết lập mà từng request tự ý chỉnh sửa.

## 5. Tại sao không tạo factory cho từng truy vấn?

Dựng factory có thể bao gồm đọc tài nguyên, phân tích XML, đăng ký statement, ánh xạ và các thành phần mở rộng. Đây là công việc khởi tạo có thể dùng lại.

Nếu dựng factory mỗi lần truy vấn:

1. Chi phí khởi tạo bị lặp lại.
2. Các bộ cấu hình và thành phần cache có thể bị tạo lại không cần thiết.
3. Khi mỗi lần dựng còn tạo một DataSource có pool riêng, số pool và tài nguyên kết nối có thể tăng ngoài dự kiến.
4. Việc đóng tài nguyên ở cuối vòng đời trở nên khó kiểm soát.
5. Các yêu cầu có thể dùng cấu hình khác nhau nếu tài nguyên cấu hình thay đổi giữa các lần dựng.

Cần phân biệt hai tình huống: dựng thêm factory tham chiếu cùng DataSource không đồng nghĩa chắc chắn tạo thêm pool; dựng thêm cả cấu hình DataSource có pool riêng mới tạo thêm pool tương ứng. Dù trong tình huống nào, khởi tạo factory theo từng truy vấn vẫn thường là lựa chọn sai phạm vi.

Một mô hình phù hợp cho Java thuần:

```text
Khởi động ứng dụng
  └─ tạo DataSource/cấu hình và SqlSessionFactory một lần
      ├─ công việc A → mở phiên A → thực thi → đóng phiên A
      ├─ công việc B → mở phiên B → thực thi → đóng phiên B
      └─ công việc C → mở phiên C → thực thi → đóng phiên C
Dừng ứng dụng
  └─ đóng các tài nguyên do ứng dụng sở hữu
```

## 6. Ví dụ khởi tạo trong Java thuần

Ví dụ dùng một bảng đơn giản:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(200) NOT NULL
);
```

Giả định dự án đã có thư viện MyBatis, JDBC driver phù hợp và tài nguyên nằm trên classpath. Không cần thay phiên bản thư viện của dự án chỉ để áp dụng nguyên tắc vòng đời trong ví dụ này.

### 6.1. Cấu hình MyBatis

Tài nguyên `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="learning">
        <environment id="learning">
            <transactionManager type="JDBC"/>
            <dataSource type="POOLED">
                <property name="driver" value="${db.driver}"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper class="example.mybatis.CustomerMapper"/>
    </mappers>
</configuration>
```

Các `${db...}` trong ví dụ là placeholder của cấu hình được giải quyết từ thuộc tính khởi tạo. Chúng khác với việc đưa `${...}` vào SQL để thay thế trực tiếp văn bản đầu vào của người dùng.

Các giá trị kết nối phải được cấp theo môi trường. Không ghi mật khẩu thật vào mã nguồn chỉ để ví dụ chạy nhanh hơn. Kiểu `POOLED` ở đây giúp minh họa mối quan hệ với DataSource; khi dùng pool do framework hoặc môi trường cung cấp, cấu hình và quyền sở hữu pool sẽ khác.

### 6.2. Mapper tối thiểu

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface CustomerMapper {
    @Select("SELECT name FROM customers WHERE id = #{id}")
    String findNameById(@Param("id") long id);

    @Update("UPDATE customers SET email = #{email} WHERE id = #{id}")
    int updateEmail(@Param("id") long id,
                    @Param("email") String email);
}
```

Các `#{...}` trong SQL là tham số bind. Một Mapper khai báo bằng XML thay cho annotation vẫn tuân theo cùng nguyên tắc vòng đời factory và phiên.

### 6.3. Hàm dựng factory ở thời điểm khởi động

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory create(Properties dbProperties) {
        try (InputStream input =
                 Resources.getResourceAsStream("mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                    .build(input, "learning", dbProperties);
        } catch (IOException exception) {
            throw new IllegalStateException(
                    "Không đọc được cấu hình MyBatis", exception);
        }
    }
}
```

`dbProperties` cần chứa các khóa `db.driver`, `db.url`, `db.username`, `db.password` phù hợp. Hàm trên chỉ đóng luồng tài nguyên dùng để đọc cấu hình; nó không mở một phiên nghiệp vụ để giữ lại.

Lớp khởi động của ứng dụng gọi `create(...)` một lần rồi truyền factory cho các service cần dùng. Bản thân hàm `create(...)` không cưỡng chế singleton: nếu gọi nó trong từng request, bạn vẫn đang dựng nhiều factory.

Lỗi phân tích Mapper hoặc cấu hình thường xuất hiện khi dựng factory. Tuy nhiên, dựng factory thành công không luôn chứng minh cơ sở dữ liệu đã sẵn sàng: tùy DataSource và cách khởi tạo, kết nối có thể chỉ được lấy khi thực thi công việc đầu tiên. Kiểm tra khả năng kết nối là một bước có chủ đích riêng.

## 7. Dùng factory để mở phiên đọc dữ liệu

```java
package example.mybatis;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class CustomerReader {
    private final SqlSessionFactory sessionFactory;

    public CustomerReader(SqlSessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public String findName(long customerId) {
        try (SqlSession session = sessionFactory.openSession()) {
            CustomerMapper mapper =
                    session.getMapper(CustomerMapper.class);
            return mapper.findNameById(customerId);
        }
    }
}
```

Điểm quan trọng nằm ở vị trí các biến:

- `sessionFactory` là field dùng lại giữa các lần gọi.
- `session` là biến cục bộ của đơn vị công việc.
- `mapper` được lấy và sử dụng khi phiên còn mở.
- `try-with-resources` bảo đảm phiên được đóng khi khối kết thúc, kể cả khi có ngoại lệ.

Không lưu `session` vào field dùng chung của service. Cũng không trả Mapper trực tiếp cho caller sử dụng sau khi khối `try` đã kết thúc.

Ví dụ trả về một `String` đã được đọc hoàn chỉnh. Khi dùng Cursor hoặc cơ chế tải dữ liệu trì hoãn, dữ liệu có thể còn phụ thuộc vào tài nguyên đang mở; phạm vi sử dụng phải được thiết kế riêng. Không mở phiên trong hàm rồi trả Cursor cho caller sau khi đã đóng phiên đó.

## 8. Phạm vi phiên và ranh giới giao dịch

`openSession()` mặc định không bật auto-commit. Với cách sử dụng MyBatis trực tiếp, ứng dụng cần quản lý commit và rollback phù hợp cho thao tác ghi.

Ví dụ service cập nhật email:

```java
package example.mybatis;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class CustomerWriter {
    private final SqlSessionFactory sessionFactory;

    public CustomerWriter(SqlSessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public void changeEmail(long customerId, String newEmail) {
        if (newEmail == null || newEmail.trim().isEmpty()) {
            throw new IllegalArgumentException("Email không được rỗng");
        }

        try (SqlSession session = sessionFactory.openSession(false)) {
            try {
                CustomerMapper mapper =
                        session.getMapper(CustomerMapper.class);
                int affectedRows = mapper.updateEmail(customerId, newEmail);
                if (affectedRows == 0) {
                    throw new IllegalStateException(
                            "Không có dòng được cập nhật");
                }
                session.commit();
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

Ví dụ chỉ minh họa điều khiển vòng đời. Cách driver tính số dòng tác động, gồm trường hợp giá trị mới bằng giá trị cũ, cần được kiểm tra theo cơ sở dữ liệu và cấu hình driver. Không nên diễn giải `0` thành một kết luận nghiệp vụ quá cụ thể khi chưa xác minh hợp đồng đó.

### Nhiều Mapper trong một đơn vị công việc

Nếu nghiệp vụ cần cập nhật khách hàng và ghi một sự kiện kiểm toán vào cùng cơ sở dữ liệu, có thể lấy hai Mapper từ cùng một phiên và commit sau khi cả hai thao tác thành công.

```text
Một SqlSession
  ├─ CustomerMapper.updateEmail(...)
  ├─ AuditMapper.insertEvent(...)
  └─ commit nếu cả hai thành công; rollback nếu thất bại
```

Nếu mỗi hàm tự mở một phiên riêng và tự commit, chúng không tự nhiên trở thành một giao dịch nguyên tử chỉ vì cùng dùng một factory.

Cũng không nên giữ một phiên trong toàn bộ quá trình người dùng điền biểu mẫu. Một phiên và giao dịch tồn tại quá lâu có thể kéo dài việc giữ tài nguyên, làm tăng thời gian chờ và khiến dữ liệu quan sát được khó dự đoán hơn.

## 9. Factory, phiên, kết nối và pool là bốn khái niệm khác nhau

| Khái niệm | Câu hỏi nó trả lời |
| --- | --- |
| `SqlSessionFactory` | Dùng cấu hình nào để tạo phiên? |
| `SqlSession` | Công việc hiện tại được thực thi trong phiên nào? |
| JDBC Connection | Các câu lệnh được gửi đến cơ sở dữ liệu qua kết nối nào? |
| Connection pool | Các kết nối được cấp phát và tái sử dụng thế nào? |

Gọi `openSession()` không nên được hiểu là chắc chắn tạo ngay một kết nối vật lý mới. Việc lấy kết nối có thể diễn ra khi phiên cần truy cập cơ sở dữ liệu; nếu có pool, kết nối có thể được mượn lại từ pool.

Khi đóng phiên trong cấu hình JDBC thông thường, tài nguyên giao dịch và kết nối được xử lý theo cơ chế quản lý đã cấu hình. Với pool, đóng đối tượng kết nối được mượn thường trả kết nối về pool thay vì đóng ngay kết nối vật lý. Trong môi trường quản lý giao dịch bên ngoài, trách nhiệm đóng thực tế cần theo cơ chế tích hợp.

Do đó:

- Không dùng số factory để suy ra số kết nối đang hoạt động.
- Không dùng số phiên đã tạo để khẳng định số kết nối vật lý đã mở.
- Không giải quyết rò rỉ phiên bằng cách tăng kích thước pool trước khi tìm nơi thiếu đóng tài nguyên.
- Không giữ nhiều phiên đang truy cập cơ sở dữ liệu nếu chỉ cần một đơn vị công việc tuần tự.

## 10. Chia sẻ factory giữa nhiều luồng

Factory được thiết kế để dùng chung sau khi khởi tạo đúng và công bố an toàn cho các thành phần sử dụng. Một service có field `final SqlSessionFactory` và mở phiên cục bộ trong mỗi lần gọi là một mô hình dễ suy luận.

```text
                    SqlSessionFactory
                     /      |      \
                 phiên A  phiên B  phiên C
                   |        |        |
                 luồng A  luồng B  luồng C
```

Phiên có trạng thái gắn với công việc: executor, local cache, giao dịch và các tài nguyên liên quan. Chia sẻ một phiên giữa các luồng có thể khiến các thao tác can thiệp vào cùng trạng thái hoặc một luồng đóng tài nguyên khi luồng khác vẫn dùng.

Ví dụ cấu trúc cần tránh:

```java
// Sai phạm vi trong một service dùng chung.
private final SqlSession sharedSession;
private final CustomerMapper sharedMapper;
```

Việc thêm `synchronized` quanh từng phương thức không biến thiết kế này thành một mô hình giao dịch tốt. Nó có thể làm mọi yêu cầu phải chờ nhau trong khi phiên vẫn sống quá lâu và phạm vi giao dịch vẫn không gắn rõ với nghiệp vụ.

Nếu xử lý bất đồng bộ, tác vụ ở luồng mới cần ngữ cảnh phiên/giao dịch phù hợp của chính nó. Không truyền một SqlSession đang dùng cho tác vụ khác và giả định giao dịch sẽ tự đi theo luồng mới.

## 11. Một ứng dụng có cần đúng một factory không?

Quy tắc hữu ích là **một factory dùng lâu dài cho mỗi cấu hình truy cập dữ liệu cần tách biệt**, không phải “toàn bộ hệ thống bắt buộc chỉ có một factory”.

### Một cơ sở dữ liệu, một cấu hình

Một factory dùng chung cho các Mapper thường là đủ. Tạo một factory cho từng bảng hoặc từng Mapper làm phân mảnh cấu hình mà không mang lại ranh giới nghiệp vụ có ý nghĩa.

### Nhiều cơ sở dữ liệu

Nếu ứng dụng truy cập hai cơ sở dữ liệu có DataSource, Mapper hoặc cấu hình khác nhau, có thể cần hai factory. Việc đăng ký Mapper và chọn factory phải rõ ràng.

```text
Service bán hàng  → factory bán hàng  → DataSource bán hàng
Service báo cáo   → factory báo cáo   → DataSource báo cáo
```

Hai factory không tự phối hợp thành một giao dịch phân tán. Nếu một nghiệp vụ ghi vào cả hai cơ sở dữ liệu, cần thiết kế cơ chế nhất quán riêng theo yêu cầu hệ thống.

### Môi trường phát triển, kiểm thử và production

Đây thường là các lần chạy ứng dụng với cấu hình môi trường khác nhau. Không cần giữ cả ba factory trong một tiến trình chỉ vì XML mô tả ba môi trường.

### Hệ thống nhiều tenant

Không nên tự động tạo một factory hoặc pool mới cho mỗi request của tenant. Có thể dùng một chiến lược định tuyến DataSource hoặc nhiều factory được quản lý, tùy mức độ tách biệt cần có. Cần kiểm soát giới hạn tài nguyên, cách chọn tenant và sự cách ly dữ liệu.

Nếu nhiều factory cùng tham chiếu một DataSource, quyền sở hữu và đóng DataSource phải được xác định chung. Không để một thành phần đóng pool trong khi thành phần khác vẫn đang sử dụng.

## 12. Executor, local cache và phạm vi factory

Một factory có thể tạo phiên với loại executor được lựa chọn theo API hoặc cấu hình:

| Executor | Ý nghĩa chính |
| --- | --- |
| `SIMPLE` | Thực thi theo cơ chế đơn giản, không áp dụng chiến lược tái sử dụng statement của `REUSE` |
| `REUSE` | Tái sử dụng statement trong phạm vi executor phù hợp |
| `BATCH` | Tích lũy thao tác để thực thi theo batch khi đến thời điểm flush |

Đây là lựa chọn gắn với phiên/executor; không nhất thiết phải dựng factory mới chỉ để thực hiện một tác vụ batch.

Ví dụ mở phiên batch trong Java thuần:

```java
try (SqlSession session =
         sessionFactory.openSession(ExecutorType.BATCH, false)) {
    // Lấy Mapper từ session này và thực hiện các thao tác ghi theo lô.
    // Có thể flush theo kích thước lô; flush không phải commit.
    session.commit();
}
```

Đoạn mã chỉ minh họa cách chọn executor; một tác vụ nhập dữ liệu hoàn chỉnh còn cần xử lý lỗi, giới hạn lô và quy tắc chạy lại. Các kiểu `SqlSession` và `ExecutorType` thuộc package `org.apache.ibatis.session`.

Local cache gắn với phiên, không phải một cache nghiệp vụ tự động dùng chung cho mọi phiên do factory tạo. Cache cấp hai, khi được bật và cấu hình, gắn với namespace cùng cơ chế cache liên quan, cũng không có nghĩa toàn bộ đối tượng truy vấn trong hệ thống được chia sẻ tùy ý.

Giữ một phiên quá lâu để “tận dụng cache” làm tăng sự phụ thuộc vào trạng thái phiên và có thể khiến việc đọc dữ liệu khó hiểu. Hãy chọn vòng đời theo đơn vị công việc rồi đánh giá cache bằng yêu cầu nhất quán cụ thể.

## 13. Khi dùng MyBatis-Spring hoặc Spring Boot

Trong ứng dụng Spring, `SqlSessionFactory` thường được đăng ký dưới dạng bean và được dùng lại trong vòng đời ApplicationContext. MyBatis-Spring có `SqlSessionFactoryBean` để tạo factory; đây là thành phần của cơ chế tích hợp Spring, không phải cùng lớp với `SqlSessionFactoryBuilder` của MyBatis core.

Khi dùng cơ chế tự cấu hình phù hợp của Spring Boot, nhiều bước đăng ký có thể được thực hiện từ cấu hình dự án. Cần xác định rõ các bean thực tế, nhất là khi có nhiều DataSource hoặc nhiều factory.

Luồng thường gặp:

```mermaid
flowchart LR
    A[Service Spring] --> B[Mapper được inject]
    B --> C[SqlSessionTemplate]
    C --> D[Phiên theo ngữ cảnh giao dịch]
    D --> E[SqlSessionFactory tương ứng]
    D --> F[DataSource và giao dịch Spring]
```

Sơ đồ thể hiện quan hệ phối hợp; `SqlSessionTemplate` dùng factory để lấy phiên và tích hợp phiên đó với ngữ cảnh giao dịch thích hợp.

### Những điều thay đổi so với Java thuần

- Mapper được inject có thể được giữ trong service dùng chung vì cơ chế tích hợp chuyển lời gọi qua lớp quản lý phiên.
- `SqlSessionTemplate` được thiết kế cho cách sử dụng có thể chia sẻ trong môi trường tích hợp; nó khác một SqlSession trực tiếp được giữ trong field.
- Trong giao dịch Spring được cấu hình đúng, phiên thích hợp được liên kết với ngữ cảnh giao dịch và giải phóng theo cơ chế đó.
- Service dùng ranh giới giao dịch của Spring; không tự commit, rollback hoặc đóng phiên được quản lý như ở ví dụ Java thuần.

Ví dụ minh họa service:

```java
@Service
public class CustomerService {
    private final CustomerMapper customerMapper;

    public CustomerService(CustomerMapper customerMapper) {
        this.customerMapper = customerMapper;
    }

    @Transactional
    public void changeEmail(long id, String email) {
        customerMapper.updateEmail(id, email);
        // Các thao tác bắt buộc cùng giao dịch đặt trong ranh giới này.
    }
}
```

`@Service` thuộc Spring stereotype và `@Transactional` thuộc gói quản lý giao dịch Spring. Ví dụ giả định Mapper, DataSource và transaction manager đã được liên kết đúng.

Chỉ có annotation chưa đủ để chứng minh một lời gọi đang chạy trong giao dịch. Cần kiểm tra cách lời gọi đi qua cơ chế proxy, transaction manager được chọn và quy tắc rollback. Một lần gọi Mapper bên ngoài giao dịch Spring cũng không khiến nhiều lần gọi rời rạc tự động gộp thành một đơn vị nguyên tử.

Khi có nhiều factory, phải đảm bảo Mapper dùng đúng factory và ranh giới `@Transactional` dùng đúng transaction manager liên quan. Tên bean giống nhau về ý nghĩa không tự tạo ra sự liên kết đúng.

## 14. Đóng tài nguyên khi ứng dụng kết thúc

`SqlSessionFactory` không cung cấp một hợp đồng `close()` tương tự `SqlSession` trong API sử dụng thông thường. Không vì vậy mà bỏ qua việc đóng DataSource có pool hoặc tài nguyên do ứng dụng tự tạo.

Cần xác định ai sở hữu tài nguyên:

| Tài nguyên | Thời điểm xử lý điển hình | Bên chịu trách nhiệm |
| --- | --- | --- |
| Stream/Reader đọc cấu hình | Ngay sau khi dựng factory | Mã bootstrap |
| SqlSession trực tiếp | Cuối đơn vị công việc | Mã mở phiên |
| Phiên được MyBatis-Spring quản lý | Theo ngữ cảnh tích hợp | Cơ chế tích hợp được cấu hình |
| DataSource/pool do ứng dụng tạo | Khi dừng ứng dụng | Thành phần sở hữu pool |
| DataSource do container cung cấp | Theo vòng đời container | Container hoặc cấu hình quản lý tương ứng |

Cách đóng pool phụ thuộc loại DataSource. Không ép mọi DataSource về một implementation chỉ để gọi phương thức đóng của implementation đó. Trong Spring, tận dụng quản lý vòng đời bean và kiểm tra bean nào thực sự sở hữu pool.

Ở môi trường kiểm thử hoặc có cơ chế nạp lại ứng dụng, việc dựng rồi bỏ factory nhiều lần nhưng quên đóng pool đi kèm có thể tạo rò rỉ tài nguyên dù từng phiên riêng lẻ đều đã được đóng.

## 15. Chẩn đoán lỗi bằng cách kiểm tra phạm vi

| Triệu chứng | Câu hỏi nên kiểm tra |
| --- | --- |
| Khởi tạo ứng dụng chậm lặp lại khi có request | Factory có bị dựng lại trong service hoặc controller không? |
| Số pool hoặc kết nối tăng bất thường | Mỗi lần dựng factory có tạo DataSource mới không? |
| Lỗi dùng phiên sau khi đóng | Mapper hoặc Cursor có vượt quá phạm vi phiên không? |
| Hành vi khác nhau khi tăng số luồng | Có chia sẻ SqlSession trực tiếp hoặc trạng thái request trong plugin không? |
| Hai thao tác ghi không rollback cùng nhau | Chúng có cùng phiên/giao dịch hay tự mở phiên riêng? |
| Mapper chạy vào cơ sở dữ liệu khác dự kiến | Mapper đang được đăng ký với factory nào? |
| Dựng factory thành công nhưng truy vấn đầu tiên lỗi | Kết nối và quyền truy cập cơ sở dữ liệu đã được kiểm tra chưa? |
| Cạn pool dù SQL riêng lẻ chạy nhanh | Có phiên chưa đóng hoặc giao dịch giữ kết nối quá lâu không? |

Khi tối ưu hoặc điều tra, ghi nhận số lần dựng factory, số phiên mở/đóng theo cơ chế phù hợp và tình trạng pool. Không ghi thông tin kết nối nhạy cảm chỉ để phân biệt hai factory; có thể dùng tên cấu hình hoặc tên DataSource có kiểm soát.

Một sai lầm thường gặp là thấy cạn kết nối rồi chuyển SqlSession thành singleton để giảm số phiên. Điều đó làm sai phạm vi tài nguyên. Cần tìm phiên không được giải phóng, giao dịch quá dài hoặc tải vượt khả năng phục vụ của pool.

## 16. Bài thực hành kiểm chứng phạm vi sử dụng

### Bài 1: một factory, nhiều đơn vị công việc

1. Dựng factory ở thời điểm khởi động của chương trình thử.
2. Gọi hàm đọc tên khách hàng nhiều lần; mỗi lần mở và đóng một phiên.
3. Ghi nhận factory vẫn là cùng đối tượng, còn phiên được tạo cho từng lần gọi.
4. Kiểm tra không còn phiên bị bỏ quên sau khi công việc kết thúc.

Mục tiêu là thấy rõ khả năng tái sử dụng factory mà không tái sử dụng phiên trực tiếp.

### Bài 2: thử lỗi giữa hai thao tác ghi

1. Mở một phiên với auto-commit tắt.
2. Thực hiện một cập nhật hợp lệ.
3. Cố ý thực hiện thao tác vi phạm ràng buộc trong cùng phiên.
4. Rollback và đóng phiên.
5. Dùng một phiên mới đọc trạng thái cuối cùng.

Kết quả kỳ vọng là thao tác đầu tiên không được giữ lại sau rollback. Dùng phiên mới để kiểm tra giúp tránh nhầm kết quả do trạng thái đang giữ trong phiên cũ.

### Bài 3: hai luồng sử dụng chung factory

1. Cho hai tác vụ nhận cùng một factory.
2. Mỗi tác vụ tự mở và đóng phiên cục bộ.
3. Dùng dữ liệu thử độc lập để tập trung quan sát vòng đời tài nguyên.
4. Xác minh một tác vụ đóng phiên không làm tác vụ còn lại mất phiên của nó.

Không dùng bài này để kết luận mọi cập nhật đồng thời đã đúng nghiệp vụ. Tranh chấp dữ liệu, khóa và isolation là các yếu tố khác cần được kiểm tra riêng.

### Bài 4: chuyển sang Spring

1. Đăng ký hoặc dùng cấu hình tích hợp tạo factory và Mapper.
2. Inject Mapper vào service thay cho việc tự giữ phiên.
3. Đặt giao dịch ở ranh giới nghiệp vụ và thử lỗi giữa chừng.
4. Xác minh đúng DataSource, factory và transaction manager được sử dụng.

Bằng chứng hoàn thành là hành vi dữ liệu và tài nguyên đúng, không chỉ việc ứng dụng khởi động được.

## 17. Các nguyên tắc cần nhớ

- Dựng factory ở giai đoạn khởi tạo và dùng lại theo vòng đời của cấu hình tương ứng.
- Chia sẻ factory đã được khởi tạo ổn định; không chia sẻ SqlSession trực tiếp giữa các luồng.
- Mở phiên cho đơn vị công việc, lấy Mapper trong phiên và đóng tài nguyên đúng phạm vi.
- Cùng factory không đồng nghĩa cùng phiên, cùng kết nối hoặc cùng giao dịch.
- Không tạo factory mới chỉ vì đổi phương thức Mapper, thêm một truy vấn hoặc cần batch cho một tác vụ.
- Với Spring, sử dụng cơ chế quản lý phiên và giao dịch của tích hợp; phân biệt Mapper được inject với Mapper lấy từ phiên trực tiếp.
- Xác định rõ quyền sở hữu DataSource và tài nguyên khi ứng dụng dừng hoặc môi trường kiểm thử được tạo lại.

Nắm đúng các phạm vi này tạo nền tảng cho những chủ đề tiếp theo của MyBatis: ánh xạ kết quả, SQL động, TypeHandler, giao dịch, cache, batch và kiểm thử. Khi một lỗi truy cập dữ liệu xuất hiện, câu hỏi “đối tượng nào đang sống trong phạm vi nào?” thường giúp khoanh vùng nguyên nhân trước khi thay đổi SQL hoặc cấu hình.