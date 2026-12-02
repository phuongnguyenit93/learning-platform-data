# Khoanh vùng lỗi do driver, SQL, cấu hình hoặc mô hình Java

Một lời gọi mapper có thể thất bại ở nhiều nơi: không tạo được kết nối, không tìm thấy statement, SQL sai, không bind được tham số hoặc không chuyển được một cột thành thuộc tính Java. Exception ngoài cùng thường chỉ cho biết MyBatis đang thực hiện công việc gì; nó chưa đủ để kết luận thành phần nào cần sửa.

Cách chẩn đoán hiệu quả là xác định **ranh giới cuối cùng đã hoạt động** và **ranh giới đầu tiên thất bại**, rồi thực hiện một phép kiểm tra nhỏ chỉ thay đổi một yếu tố. Từ đó mới phân loại nguyên nhân liên quan đến JDBC driver, SQL, cấu hình MyBatis hay mô hình Java.

Bài học thuộc chương **Chẩn đoán lỗi** của **MYBATIS**, tổng hợp một quy trình dùng được khi làm việc với mapper, `SqlSession`, `resultMap`, SQL động, `TypeHandler` và tích hợp Spring Boot. Mục tiêu là tìm đúng nơi cần sửa bằng bằng chứng từ lần thực thi, thay vì thay nhiều cấu hình cho đến khi lỗi tạm biến mất.

## 1. Bốn nhóm nguyên nhân không phải bốn hộp độc lập

Trước hết, phân biệt phạm vi của từng nhóm:

| Nhóm | Nội dung thường thuộc nhóm | Ví dụ |
|---|---|---|
| Driver và JDBC | Nạp driver, giao tiếp JDBC, hỗ trợ kiểu, hành vi chuyển đổi và protocol | Driver không nhận URL hoặc không hỗ trợ cách bind một kiểu dữ liệu |
| SQL và database | Cú pháp, schema, tên đối tượng, quyền, điều kiện truy vấn, dữ liệu và ràng buộc | Sai tên cột, thiếu quyền, vi phạm unique constraint |
| Cấu hình | Tạo datasource, tạo factory, quét mapper, nạp XML, alias, handler, plugin và setting | Mapper XML không được đóng gói hoặc gắn nhầm factory |
| Mô hình Java và hợp đồng ánh xạ | Tên tham số, thuộc tính, constructor, kiểu trả về và cấu trúc đối tượng | XML đọc thuộc tính không tồn tại hoặc mapper kỳ vọng một kết quả nhưng nhận nhiều |

Một lỗi có thể liên quan đến nhiều nhóm. Chẳng hạn:

- `jdbcTypeForNull=OTHER` là cấu hình; driver có thể không chấp nhận kiểu đó cho tham số cụ thể.
- SQL trả `VARCHAR`, trong khi `resultMap` yêu cầu chuyển thành số; nguyên nhân là hợp đồng giữa SQL và mô hình Java.
- Mapper dùng đúng SQL nhưng gắn vào datasource sai schema; cấu hình làm câu SQL không còn đúng với môi trường thực tế.

Do đó, phân loại phục vụ việc chọn phép kiểm tra tiếp theo, không phải để ép mọi exception vào một nhãn duy nhất.

## 2. Vẽ lại đường đi của một lời gọi

```mermaid
flowchart TD
    A[Khởi tạo cấu hình và nạp mapper] --> B[Chọn statement và phân giải tham số]
    B --> C[Tạo SQL động và BoundSql]
    C --> D[Lấy kết nối]
    D --> E[Chuẩn bị JDBC statement]
    E --> F[Bind tham số]
    F --> G[Thực thi SQL]
    G --> H[Đọc ResultSet]
    H --> I[Ánh xạ vào mô hình Java]
    I --> J[Kiểm tra và trả kết quả theo hợp đồng mapper]
```

Đây là mô hình để chẩn đoán; thứ tự chi tiết có thể thay đổi tùy executor, cache, plugin và loại statement. Ví dụ cache hit có thể làm một truy vấn không đi xuống JDBC.

Câu hỏi ở mỗi bước là: **có bằng chứng bước này đã xảy ra thành công chưa?**

- Nếu ứng dụng chưa tạo được `SqlSessionFactory`, chưa có cơ sở điều tra một lỗi cú pháp SQL khi chạy mapper.
- Nếu SQL đã chạy và trả các cột nhưng Java nhận sai giá trị, cần tập trung vào metadata kết quả, handler và mapping.
- Nếu lỗi xuất hiện khi bind, việc sửa setter của đối tượng kết quả thường không liên quan.

## 3. Đọc exception theo chuỗi nguyên nhân

Ứng dụng Spring có thể bọc lỗi MyBatis trong một exception tích hợp hoặc một `DataAccessException`. Lớp ngoài cùng hữu ích để biết ngữ cảnh, nhưng cần đọc xuống nguyên nhân cụ thể.

Một cấu trúc minh họa:

```text
Exception của tầng tích hợp Spring
  -> PersistenceException hoặc exception MyBatis khác
      -> TypeException: Error setting null for parameter #1
          -> SQLException từ driver
```

Ví dụ khác:

```text
Exception của tầng tích hợp Spring
  -> ReflectionException
      -> Không tìm thấy getter cho thuộc tính được XML yêu cầu
```

Hai lỗi đều xuất hiện lúc gọi mapper, nhưng phép sửa cần thực hiện khác nhau.

### 3.1 Thông tin nên thu thập

| Dữ kiện | Dùng để làm gì? |
|---|---|
| Statement ID | Xác định đúng namespace và câu lệnh mapper |
| Giai đoạn được báo lỗi | Phân biệt tạo SQL, bind, execute và đọc kết quả |
| Exception gốc và thông báo cụ thể | Xác định thao tác thất bại |
| SQL thực tế sau xử lý động | Đối chiếu với đầu vào đã gây lỗi |
| Kiểu, thứ tự và giá trị tham số cần thiết | Tái hiện đúng cách bind |
| Datasource, database, schema và tài khoản thực tế | Tránh kiểm tra nhầm môi trường |
| Phiên bản MyBatis, thư viện tích hợp, driver và Java đang chạy | Phát hiện khác biệt giữa môi trường |

Không ghi toàn bộ object graph hoặc dữ liệu nhạy cảm chỉ để có thêm log. Cần giữ đủ bằng chứng cho lỗi đang điều tra và tuân theo cách ghi log của ứng dụng.

### 3.2 SQLException còn có chuỗi nextException

Ngoài `Throwable.getCause()`, `SQLException` có `getSQLState()`, `getErrorCode()` và `getNextException()`. Điều này hữu ích với lỗi batch, nơi một exception tổng quát có thể đi kèm chi tiết về một lệnh cụ thể.

Một số nhóm SQLState thường gặp:

| Tiền tố SQLState | Gợi ý phân loại ban đầu |
|---|---|
| `08` | Lỗi liên quan kết nối |
| `22` | Lỗi dữ liệu hoặc chuyển đổi dữ liệu |
| `23` | Vi phạm ràng buộc toàn vẹn |
| `28` | Lỗi xác thực |
| `40` | Transaction bị rollback, có thể liên quan cạnh tranh |
| `42` | Lỗi cú pháp hoặc quy tắc truy cập, có thể bao gồm quyền |

Đây là gợi ý, không phải kết luận cuối cùng. Driver có thể không cung cấp SQLState hoặc dùng mã theo đặc thù. Mã lỗi vendor phải được đọc theo hệ quản trị đang sử dụng, không diễn giải bằng bảng mã của database khác.

## 4. Bước đầu: xác nhận đúng artifact và đúng môi trường

Trước khi thay mã, xác nhận rằng lỗi đang đến từ phiên bản ứng dụng và cấu hình dự kiến:

- Mapper Java và XML trong artifact có cùng phiên bản không?
- File XML có thực sự được đóng gói vào classpath không?
- Profile đang hoạt động có chọn datasource khác không?
- Mapper thuộc factory nào nếu có nhiều datasource?
- Driver tại runtime có giống driver mà dự án khai báo hoặc môi trường kiểm thử sử dụng không?
- Database, schema mặc định và quyền của tài khoản ứng dụng có đúng không?

Một file XML đã sửa trong thư mục nguồn không chứng minh bản đang chạy đã nạp file đó. Tương tự, một lần chạy SQL thành công bằng tài khoản quản trị không chứng minh tài khoản ứng dụng có đủ quyền.

Nếu có nhiều `SqlSessionFactory`, mỗi factory có thể có `Configuration`, mapper, plugin và handler khác nhau. Cần kiểm tra factory thực tế của mapper lỗi trước khi bật một setting chung trong file cấu hình không được factory đó sử dụng.

## 5. Khoanh vùng lỗi cấu hình trước khi điều tra SQL

### 5.1 Không tìm thấy statement

Thông báo có thể giống:

```text
Invalid bound statement (not found):
example.persistence.UserMapper.findById
```

Điểm kiểm tra:

1. XML có được nạp không?
2. `namespace` có đúng tên đầy đủ của mapper interface không?
3. `id` của statement có khớp phương thức được gọi không?
4. Mapper có được quét và gắn vào đúng factory không?
5. Đường dẫn tài nguyên có khớp cấu hình `mapper-locations` thực tế không?

Ở giai đoạn này, database chưa nhất thiết nhận được SQL. Chạy câu SQL trong một công cụ quản trị không xác minh được việc MyBatis đã đăng ký statement.

Trong mã chẩn đoán hoặc kiểm thử, có thể kiểm tra cấu hình đang dùng:

```java
String statementId = "example.persistence.UserMapper.findById";

boolean registered = sqlSessionFactory
        .getConfiguration()
        .hasStatement(statementId);
```

`registered=true` chỉ xác nhận statement có trong factory đó. Nó chưa xác nhận SQL, tham số hoặc mapping là đúng.

### 5.2 XML không phân tích được

Các lỗi XML, tên alias không tồn tại, tham chiếu `resultMap` sai hoặc cấu hình không hợp lệ thường xuất hiện trong lúc tạo factory hoặc nạp mapper.

Cần đọc tên tài nguyên và vị trí được parser báo. Đừng chuyển hướng sang JDBC driver khi nguyên nhân cụ thể là một thẻ XML chưa đóng hoặc một kiểu Java không tìm thấy.

Nếu cấu hình handler hoặc plugin mới là thay đổi gần nhất, kiểm tra chính cấu hình đó trước. Việc driver vẫn có trong dependency không giải thích được một lỗi tạo class hoặc phân giải alias ở lúc khởi động.

## 6. Khoanh vùng driver và kết nối

### 6.1 Phân biệt nạp driver với kết nối thất bại

| Triệu chứng | Những nguyên nhân cần kiểm tra |
|---|---|
| `ClassNotFoundException` đối với lớp driver | Tên lớp sai hoặc driver không nằm trong runtime classpath |
| `No suitable driver` | URL không phù hợp, driver không được nạp hoặc không nhận dạng URL |
| Lỗi xác thực | Tài khoản, mật khẩu, cơ chế xác thực hoặc chính sách database |
| Lỗi TLS hoặc chứng chỉ | Cấu hình kết nối và yêu cầu bảo mật của server |
| Timeout khi mở kết nối | Mạng, host, port, server hoặc giới hạn tài nguyên |
| Timeout chờ connection từ pool | Pool cạn, connection bị giữ lâu hoặc database không đáp ứng nhu cầu |

Timeout của pool không tự chứng minh driver bị lỗi. Có thể toàn bộ connection đang được các transaction dài giữ lại. Ngược lại, việc pool đã được tạo không chứng minh mọi kết nối tới database sẽ thành công.

### 6.2 Kiểm tra metadata của kết nối thực tế

Trong một môi trường kiểm thử hoặc phiên chẩn đoán phù hợp, metadata giúp xác nhận database và driver đang dùng:

```java
DatabaseMetaData metadata = connection.getMetaData();

String databaseName = metadata.getDatabaseProductName();
String databaseVersion = metadata.getDatabaseProductVersion();
String driverName = metadata.getDriverName();
String driverVersion = metadata.getDriverVersion();
```

`DatabaseMetaData` thuộc `java.sql`. Không cần đưa URL chứa thông tin nhạy cảm vào log để xác nhận tên driver.

Nếu metadata khác dự kiến, sửa giả định về môi trường trước. Thay SQL cho một dialect không phải dialect đang chạy có thể làm vấn đề phức tạp hơn.

## 7. Kiểm tra SQL và bind ở tầng JDBC

Một phép thử JDBC nhỏ giúp tách MyBatis khỏi đường thực thi đang điều tra. Tuy nhiên, phép thử chỉ có ý nghĩa khi dùng cùng database, cùng driver, cùng tài khoản và các tham số có kiểu tương ứng.

Ví dụ đọc một cột văn bản bằng một connection do bên gọi cung cấp:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class JdbcProbe {

    private JdbcProbe() {
    }

    public static String loadDisplayName(
            Connection connection,
            long userId) throws SQLException {
        String sql = "SELECT display_name FROM app_user WHERE id = ?";

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setLong(1, userId);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return null;
                }
                return resultSet.getString("display_name");
            }
        }
    }
}
```

Phương thức đóng statement và result set do nó tạo, nhưng không đóng connection được truyền vào. Vòng đời connection vẫn thuộc bên gọi, đặc biệt khi connection đang do transaction hoặc session quản lý.

### Diễn giải kết quả phép thử

| Kết quả | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Không mở được connection | Cần điều tra kết nối, datasource hoặc driver | Chưa có bằng chứng lỗi `resultMap` |
| Prepare hoặc execute thất bại với cùng SQL | Lỗi nằm trong phần đã được tái hiện ở JDBC/database | Chưa chắc driver là nguyên nhân; SQL hoặc quyền có thể sai |
| JDBC đọc đúng dữ liệu nhưng mapper lỗi | Tập trung vào cấu hình MyBatis, bind khác biệt, handler hoặc mapping | Không loại trừ mọi vấn đề driver với các cột chưa được phép thử đọc |
| SQL rút gọn chạy được | Phần rút gọn hoạt động | Chưa chứng minh SQL đầy đủ hoạt động |

Nếu phép thử dùng literal thay cho placeholder, nó chưa tái hiện chính xác cách driver xử lý tham số. Nếu lỗi liên quan null hoặc kiểu thời gian, phải dùng cùng giá trị và cùng kiểu bind tương ứng.

### Công cụ SQL chạy được nhưng ứng dụng vẫn lỗi

Kiểm tra các khác biệt:

- Công cụ dùng tài khoản khác hoặc schema mặc định khác.
- SQL trong ứng dụng đã bị SQL động hoặc plugin biến đổi.
- Công cụ chèn literal, còn ứng dụng dùng prepared statement.
- Transaction nhìn thấy trạng thái dữ liệu khác nhau.
- Thiết lập session, múi giờ hoặc cách phân giải đối tượng khác nhau.
- Công cụ chỉ hiển thị giá trị, còn ứng dụng yêu cầu chuyển giá trị sang một kiểu Java cụ thể.

Thành công trong công cụ SQL là một bằng chứng hữu ích, nhưng cần biết nó đã kiểm tra đúng điều gì.

## 8. Kiểm tra SQL thực tế thay vì chỉ đọc template XML

XML sau là một template, không phải một câu SQL cố định:

```xml
<select id="findUsers" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    <where>
        <if test="status != null">
            status = #{status}
        </if>
        <if test="ownerId != null">
            AND owner_id = #{ownerId}
        </if>
    </where>
</select>
```

Đầu vào khác nhau tạo điều kiện khác nhau. Khi chẩn đoán, cần nhìn SQL sau khi MyBatis đã áp dụng `if`, `choose`, `foreach` và các fragment `include`.

Những lỗi thường chỉ xuất hiện ở một nhánh:

- Danh sách rỗng tạo câu `IN` không hợp lệ.
- Tất cả trường cập nhật đều bị bỏ qua, làm `UPDATE` thiếu phần gán.
- Một nhánh thêm tên cột không tồn tại ở schema hiện tại.
- Điều kiện định danh bị bỏ qua khiến truy vấn trả nhiều kết quả.
- Dấu ngoặc trong tổ hợp `AND` và `OR` không đúng ý định.

`BoundSql` có thể giúp quan sát SQL và parameter mapping của statement trong kiểm thử. Tuy nhiên, nếu plugin tiếp tục biến đổi SQL sau thời điểm quan sát, cần kiểm tra cả tác động của plugin trước khi coi chuỗi đó là SQL cuối cùng được gửi xuống JDBC.

## 9. Khoanh vùng mô hình tham số Java

### 9.1 Tên tham số không phải tên cột

Mapper:

```java
User findById(@Param("userId") Long id);
```

SQL cần dùng tên được công khai qua annotation:

```xml
WHERE id = #{userId,jdbcType=BIGINT}
```

`#{id}` không đúng chỉ vì cột tên `id` hoặc tên biến Java là `id`. Với nhiều đối số, metadata biên dịch và annotation còn quyết định hình dạng map tham số mà MyBatis tạo ra.

Thông báo `Parameter not found` thường là bằng chứng về hợp đồng tham số, không phải lỗi cú pháp SQL của database.

### 9.2 Thuộc tính phải tồn tại ở đúng cấp

Nếu phương thức nhận:

```java
List<User> search(@Param("filter") UserFilter filter);
```

thì đường dẫn có thể là `#{filter.status}`. Nếu phương thức nhận một POJO duy nhất không có annotation, các thuộc tính thường được truy cập ở gốc, như `#{status}`.

Lỗi getter có thể xuất hiện vì đường dẫn sai, không nhất thiết vì phải tạo thêm getter mới. Trước khi sửa DTO, kiểm tra xem XML có đang thêm hoặc bỏ nhầm một lớp bọc tham số hay không.

### 9.3 Giá trị có đúng kiểu và đúng ý nghĩa không?

Các câu hỏi cần đối chiếu:

- Một chuỗi có đang được truyền vào cột số không?
- Một ID bắt buộc có bị truyền null không?
- Cột nullable có được biểu diễn bằng kiểu wrapper thay vì primitive khi cần không?
- Giá trị thời gian có đi qua handler phù hợp không?
- Map đầu vào có thiếu khóa và vô tình tạo giá trị null không?

Không dùng `String.valueOf` hoặc ép mọi giá trị thành chuỗi để làm lỗi kiểu biến mất. Điều đó có thể đẩy việc chuyển đổi sang database, làm thay đổi kết quả hoặc gây lỗi ở các dữ liệu khác.

## 10. Khoanh vùng mô hình kết quả và resultMap

Nếu JDBC đã thực thi và đọc được dữ liệu, bước tiếp theo là đối chiếu tên cột, alias, kiểu Java và cơ chế khởi tạo đối tượng.

Ví dụ SQL:

```sql
SELECT id AS user_id, display_name
FROM app_user
WHERE id = ?;
```

Mô hình Java:

```java
package example.domain;

public class UserView {
    private Long id;
    private String displayName;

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
}
```

Một mapping tường minh:

```xml
<resultMap id="userViewMap" type="example.domain.UserView">
    <id property="id" column="user_id"/>
    <result property="displayName" column="display_name"/>
</resultMap>

<select id="findViewById" resultMap="userViewMap">
    SELECT id AS user_id, display_name
    FROM app_user
    WHERE id = #{userId,jdbcType=BIGINT}
</select>
```

Ở đây `column` là nhãn cột trong kết quả SQL và `property` là thuộc tính Java. Không đảo ngược hai phía.

### Những giả định cần kiểm tra

| Giả định | Cách xác minh |
|---|---|
| Alias khớp thuộc tính | Đối chiếu nhãn cột và cấu hình auto-mapping hoặc resultMap |
| Java nhận được kiểu dữ liệu đó | Đọc giá trị bằng JDBC và handler tương ứng |
| Đối tượng có thể được khởi tạo | Kiểm tra constructor và cấu hình constructor mapping nếu cần |
| Thuộc tính có thể được gán | Kiểm tra mô hình và cơ chế truy cập MyBatis sử dụng |
| Quan hệ một nhiều được ánh xạ đúng | Kiểm tra khóa đối tượng gốc, collection và cột định danh con |
| Kiểu trả về phù hợp số kết quả | Phân biệt đối tượng đơn với danh sách, map và cursor |

`mapUnderscoreToCamelCase` có thể hỗ trợ một quy tắc đặt tên, nhưng không giải quyết mọi khác biệt. Chẳng hạn `user_id` được chuyển theo quy tắc sang `userId`, không tự mang nghĩa thuộc tính `id` trong mọi mô hình.

### Không có exception chưa chắc mapping đã đúng

Một số sai lệch mapping có thể để lại thuộc tính null hoặc giá trị mặc định thay vì gây lỗi ngay. Kiểm thử cần xác nhận giá trị quan trọng và cấu trúc collection, không chỉ xác nhận phương thức không ném exception.

Có thể dùng một mapper chẩn đoán trả `List<Map<String, Object>>` trong kiểm thử để quan sát các cột trước khi ánh xạ vào domain. Nhưng phép thử này thay đổi đường chuyển đổi dữ liệu; nó không chứng minh một `TypeHandler` riêng hoặc constructor mapping của model ban đầu đã đúng.

## 11. Kiểm tra TypeHandler khi lỗi nằm giữa JDBC và Java

`TypeHandler` có thể tham gia cả bind đầu vào và đọc đầu ra. Vì vậy, cần xác định chiều đang thất bại.

| Giai đoạn | Điều cần kiểm tra |
|---|---|
| Bind khác null | Handler có được chọn đúng không, gọi setter JDBC nào, giá trị có hợp lệ không? |
| Bind null | Placeholder có `jdbcType` không, fallback là gì, driver có chấp nhận không? |
| Đọc cột | Nhãn cột và getter JDBC có đúng không, dữ liệu có chuyển được sang kiểu Java không? |
| Đọc null | Handler có giữ đúng ý nghĩa null và mô hình có biểu diễn được không? |

Nếu thay một handler tùy chỉnh bằng kiểu chuẩn trong một kiểm thử tối thiểu làm lỗi biến mất, đó là dấu hiệu để điều tra handler và dữ liệu nó xử lý. Nó chưa tự chứng minh handler sai trong mọi trường hợp; có thể kiểu dữ liệu thực tế hoặc cách đăng ký không khớp dự kiến.

Không đăng ký một handler quá rộng cho `Object` hoặc `String` chỉ để sửa một cột đặc thù nếu phạm vi đó làm thay đổi các cột khác. Hãy kiểm tra kiểu Java, kiểu JDBC và phạm vi mapping cần thiết.

## 12. Dùng phép thử có kiểm soát để thu nhỏ nguyên nhân

Một chuỗi thu nhỏ hữu ích:

```text
1. Lời gọi mapper đang lỗi với đầu vào cụ thể
2. Cùng SQL và kiểu bind ở JDBC với cùng driver/database
3. Cùng SQL, ánh xạ sang cấu trúc kết quả đơn giản trong kiểm thử
4. Thêm lại resultMap hoặc TypeHandler đang bị nghi ngờ
5. Thêm lại các nhánh động hoặc plugin có liên quan
```

Không phải sự cố nào cũng cần đủ năm bước. Chọn bước có thể bác bỏ giả thuyết hiện tại với chi phí thấp nhất.

Mỗi lần chỉ thay một yếu tố và ghi lại:

- Điều kiện giữ nguyên.
- Yếu tố được thay đổi.
- Kết quả quan sát.
- Kết luận được phép rút ra.
- Những phần chưa được kiểm tra.

Ví dụ:

```text
Giữ nguyên: driver, datasource, SQL và userId.
Thay đổi: bỏ custom TypeHandler trong một statement kiểm thử riêng.
Quan sát: đọc được dữ liệu bằng kiểu JDBC chuẩn.
Kết luận: tập trung vào chuyển đổi của handler hoặc hợp đồng kiểu của cột.
Chưa kết luận: mapper đầy đủ và mọi nhánh SQL động đều đúng.
```

Cách ghi này tránh biến một lần “chạy được” thành kết luận quá rộng.

## 13. Khi lỗi chỉ xuất hiện ở một môi trường hoặc một thời điểm

### 13.1 Khác môi trường

Lập bảng đối chiếu thay vì nâng cấp đồng loạt:

| Thành phần | Môi trường chạy được | Môi trường lỗi |
|---|---|---|
| Artifact ứng dụng và mapper XML | Phiên bản thực tế | Phiên bản thực tế |
| MyBatis và thư viện tích hợp | Phiên bản thực tế | Phiên bản thực tế |
| JDBC driver | Tên và phiên bản runtime | Tên và phiên bản runtime |
| Database và schema | Phiên bản, migration | Phiên bản, migration |
| Cấu hình đang có hiệu lực | Factory, setting, plugin | Factory, setting, plugin |
| Dữ liệu và quyền | Fixture, tài khoản | Dữ liệu, tài khoản |

Chỉ khi tìm thấy khác biệt liên quan mới kiểm tra giả thuyết tương ứng. Việc thay cùng lúc driver, MyBatis và SQL làm mất khả năng biết yếu tố nào đã tác động.

### 13.2 Lỗi theo dữ liệu

Nếu chỉ một số dòng gây lỗi, tìm đặc điểm của các dòng đó: null, chuỗi không chuyển được thành số, giá trị enum không hợp lệ, số vượt miền Java hoặc cấu trúc JSON khác kỳ vọng.

Một nghìn dòng đọc thành công không loại trừ lỗi chuyển đổi ở dòng thứ một nghìn lẻ một.

### 13.3 Lỗi liên quan giao dịch, cache hoặc cạnh tranh

Dữ liệu không như dự kiến có thể đến từ transaction chưa commit, mức cô lập, replica chậm cập nhật hoặc cache. Đây là các giả thuyết cần kiểm tra bằng ngữ cảnh thực tế, không phải lý do mặc định để xóa cache.

Nếu dùng một phiên đọc mới trong kiểm thử để so sánh, phải ghi rõ rằng phạm vi transaction và session đã thay đổi. `useCache=false` của statement không đồng nghĩa đã vô hiệu mọi tầng cache, vì local cache của session là một cơ chế riêng.

Deadlock, lock timeout hoặc lỗi rollback do cạnh tranh cũng không tự động là bug driver. Đối chiếu SQLState, mã vendor, transaction và thứ tự cập nhật trước khi chọn cách xử lý.

## 14. Ma trận triệu chứng để chọn bước kiểm tra tiếp theo

| Triệu chứng | Ranh giới ưu tiên điều tra | Phép kiểm tra đầu tiên |
|---|---|---|
| Không tạo được factory | Cấu hình và tài nguyên | Đọc lỗi XML, class, alias hoặc tham chiếu cụ thể |
| Không tìm thấy bound statement | Đăng ký mapper | Kiểm tra statement trong đúng Configuration |
| Không nạp được driver | Runtime classpath và cấu hình driver | Xác nhận lớp driver và artifact đang chạy |
| Không lấy được connection | Datasource, mạng, pool, xác thực | Phân biệt mở kết nối với chờ pool |
| SQL syntax hoặc thiếu bảng/cột | SQL và schema thực tế | Chạy đúng SQL với đúng tài khoản và schema |
| Không tìm thấy tên tham số | Hợp đồng tham số Java/MyBatis | Đối chiếu @Param, đường dẫn và khóa map |
| Lỗi khi setNull | Kiểu JDBC và driver | Xem jdbcType tại placeholder và fallback |
| Lỗi getter hoặc setter | Đường dẫn và mô hình Java | Đối chiếu property, đối tượng gốc và mapping |
| Lỗi chuyển dữ liệu cột | Kiểu cột, handler và kiểu Java | Đọc cột bằng JDBC và thu nhỏ chuyển đổi |
| TooManyResultsException | Hợp đồng số lượng và SQL | Kiểm tra số kết quả, tính duy nhất và join |
| Kết quả null hoặc thiếu thuộc tính | Mapping và dữ liệu | Xác nhận alias, giá trị cột và assertion kết quả |
| Log SQL có nhưng dữ liệu không đổi | Transaction, số dòng tác động và phạm vi dữ liệu | Kiểm tra update count, commit/rollback và datasource |

Bảng dùng để chọn hướng điều tra, không thay thế việc đọc nguyên nhân gốc. Ví dụ lỗi chuyển dữ liệu có thể do SQL trả sai cột, không phải model Java tự nhiên bị sai.

## 15. Chốt cách sửa bằng kiểm thử đúng ranh giới

Một bản sửa cần có bằng chứng tương ứng với nguyên nhân:

- Sửa nạp mapper: kiểm thử context hoặc factory thực sự đăng ký statement cần dùng.
- Sửa SQL: thực thi trên schema và dialect phù hợp với các nhánh đầu vào gây lỗi.
- Sửa bind hoặc handler: kiểm tra cả null, khác null và kiểu dữ liệu biên có liên quan.
- Sửa `resultMap`: xác nhận giá trị thuộc tính, khóa gốc và collection con.
- Sửa cấu hình driver hoặc datasource: xác nhận runtime dùng đúng cấu hình và kết nối được với driver đích.
- Sửa vấn đề duy nhất hoặc ràng buộc: kiểm tra cả dữ liệu hợp lệ và trường hợp vi phạm.

Mock mapper chỉ kiểm tra mã gọi mapper; nó không kiểm tra được SQL, bind JDBC hay mapping. Ngược lại, một phép thử JDBC không có MyBatis không kiểm tra được việc XML đã được đăng ký đúng hay mô hình Java đã được ánh xạ đúng. Chọn công cụ theo ranh giới cần chứng minh.

Khi đã khoanh vùng, cách diễn đạt kết luận nên cụ thể: “placeholder thứ hai bind null bằng kiểu OTHER mà driver từ chối”, hoặc “statement chưa có trong factory của datasource này”. Một kết luận như vậy chỉ rõ cần sửa ở đâu và cần kiểm tra điều gì sau sửa, hữu ích hơn việc chỉ gọi chung là “lỗi MyBatis”.