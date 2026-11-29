# Bật log theo Mapper hoặc statement cần chẩn đoán

Khi một truy vấn MyBatis có vấn đề, bật DEBUG cho toàn bộ ứng dụng thường tạo quá nhiều dữ liệu để đọc và có thể làm lộ những tham số không liên quan. Một cách chẩn đoán rõ hơn là bật log đúng mapper hoặc đúng statement đang cần quan sát, trong một phạm vi và khoảng thời gian xác định.

Điểm quan trọng là SQL log của MyBatis thường dùng **tên statement**, không phải chỉ dùng logger dưới package `org.apache.ibatis`. Vì vậy, chọn đúng tên logger là điều kiện đầu tiên để có log hữu ích.

Bài học thuộc chương **Vận hành** của **MYBATIS**, hướng dẫn xác định logger, cấu hình DEBUG hoặc TRACE trong Spring Boot, đọc thông tin đúng ngữ cảnh và khôi phục mức log sau khi hoàn tất chẩn đoán.

## 1. Tên logger SQL được hình thành từ đâu?

Với mapper:

```java
package example.persistence;

public interface UserMapper {
    User findById(Long id);
    User findByEmail(String email);
}
```

Và XML:

```xml
<mapper namespace="example.persistence.UserMapper">
    <select id="findById" resultType="example.domain.User">
        SELECT id, display_name
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

Statement ID là:

```text
example.persistence.UserMapper.findById
```

Nếu không có `logPrefix`, đây cũng là tên logger mà MyBatis sử dụng cho statement tương ứng.

Cây tên logger có thể hình dung:

```text
example
└── persistence
    └── UserMapper
        ├── findById
        └── findByEmail
```

Mức log theo mapper áp dụng cho các logger statement bên dưới. Mức log theo statement chỉ nhắm đến tên cụ thể đó, theo cơ chế phân cấp logger của backend đang sử dụng.

### 1.1 Namespace mới là bằng chứng cần dùng

Với XML, tên logger dựa trên statement ID đã đăng ký. Đừng lấy đường dẫn file XML hoặc tên ngắn của mapper để đoán logger.

Với mapper dùng annotation, statement thông thường cũng có tên đầy đủ của mapper interface và phương thức. Với lời gọi `SqlSession` trực tiếp, hãy xác định namespace và statement ID mà mã thực sự truyền vào.

Nếu có nhiều factory hoặc nhiều bản XML, cần xác định statement trong đúng cấu hình đang chạy.

### 1.2 Bật org.apache.ibatis chưa chắc hiện SQL mong muốn

Cấu hình:

```yaml
logging:
  level:
    org.apache.ibatis: DEBUG
```

có thể bật log nội bộ của MyBatis, nhưng không tự làm logger `example.persistence.UserMapper.findById` trở thành DEBUG. Hai tên nằm ở hai nhánh logger khác nhau.

Log nội bộ hữu ích khi điều tra khởi tạo, transaction hoặc thành phần MyBatis. Log theo statement hữu ích khi muốn quan sát SQL và bind của một truy vấn cụ thể.

## 2. Bật DEBUG cho một mapper trong Spring Boot

Ví dụ `application.yml`:

```yaml
logging:
  level:
    root: INFO
    "example.persistence.UserMapper": DEBUG
```

Cấu hình này giữ mức mặc định của ứng dụng ở INFO và bật DEBUG cho các statement thuộc mapper được chọn.

Trong `application.properties`, cách tương đương:

```properties
logging.level.root=INFO
logging.level.example.persistence.UserMapper=DEBUG
```

Tên logger cần khớp chính xác namespace, bao gồm chữ hoa và chữ thường. Không dùng đường dẫn dạng `example/persistence/UserMapper.xml`.

Nếu cần đặt cấu hình trong một profile chẩn đoán riêng, kiểm tra profile đó thực sự đang được áp dụng vào instance cần điều tra. Một file cấu hình đúng nhưng không được nạp không thay đổi mức log hiệu lực.

## 3. Bật DEBUG chỉ cho một statement

Nếu mapper có nhiều statement, thu hẹp thêm:

```yaml
logging:
  level:
    root: INFO
    "example.persistence.UserMapper.findById": DEBUG
```

Hoặc:

```properties
logging.level.example.persistence.UserMapper.findById=DEBUG
```

Chỉ statement được chọn và các logger con tương ứng mới nhận mức này, theo cấu hình phân cấp. Những statement khác vẫn theo mức kế thừa nếu không có cấu hình riêng.

Ví dụ:

| Logger | Mức khai báo | Kết quả dự kiến |
|---|---|---|
| `root` | INFO | Mặc định ứng dụng không ghi DEBUG |
| `example.persistence.UserMapper.findById` | DEBUG | Có SQL log DEBUG cho statement này |
| `example.persistence.UserMapper.findByEmail` | Không khai báo | Kế thừa mức từ cha, nếu cha không bật DEBUG thì không có SQL DEBUG |

Nếu parent `example.persistence.UserMapper` đã được đặt DEBUG ở nơi khác, statement `findByEmail` vẫn có thể ghi DEBUG. Cần kiểm tra mức hiệu lực, không chỉ đọc một file cấu hình riêng lẻ.

## 4. Chọn backend log để cấu hình có hiệu lực

MyBatis dùng một lớp trừu tượng logging và có thể tích hợp với nhiều backend. Trong ứng dụng Spring Boot dùng SLF4J, có thể khai báo rõ:

```yaml
mybatis:
  configuration:
    log-impl: org.apache.ibatis.logging.slf4j.Slf4jImpl
```

Với cấu hình MyBatis XML:

```xml
<settings>
    <setting name="logImpl" value="SLF4J"/>
</settings>
```

Hai ví dụ là những cách cấu hình ở các cơ chế tích hợp tương ứng. Không cần thêm cả hai nếu ứng dụng đã có một nguồn cấu hình rõ ràng.

### 4.1 Vì sao STDOUT_LOGGING khó điều khiển theo logger?

`STDOUT_LOGGING` ghi qua cơ chế stdout của implementation đó, không có cùng đường điều khiển mức và appender như SLF4J/Logback.

Nếu ứng dụng đang dùng stdout logging, thay `logging.level.example.persistence.UserMapper` có thể không tạo hành vi bật/tắt như mong muốn. Khi cần vận hành theo logger và mức log, chọn backend phù hợp với hệ thống logging của ứng dụng.

Không dùng `STDOUT_LOGGING` như cách mặc định để quan sát production rồi kỳ vọng mọi chính sách phân loại, lọc và định tuyến của backend log đều tự áp dụng.

### 4.2 logPrefix làm thay đổi tên logger

Nếu MyBatis cấu hình:

```xml
<settings>
    <setting name="logPrefix" value="sql."/>
</settings>
```

logger statement trở thành:

```text
sql.example.persistence.UserMapper.findById
```

Khi đó cấu hình Spring Boot tương ứng:

```yaml
logging:
  level:
    "sql.example.persistence.UserMapper.findById": DEBUG
```

Prefix được ghép vào tên, nên dấu chấm trong `sql.` là một phần của giá trị đã chọn. Đừng tiếp tục cấu hình tên không có prefix rồi kết luận statement không chạy.

`logPrefix` là cấu hình đặt tên logger khi xây dựng statement, không phải một mức log runtime để bật tắt tùy ý cho từng request.

## 5. DEBUG và TRACE cung cấp thông tin gì?

Một log minh họa ở DEBUG:

```text
==>  Preparing: SELECT id, display_name FROM app_user WHERE id = ?
==> Parameters: 42(Long)
<==      Total: 1
```

Định dạng cụ thể còn phụ thuộc backend, driver wrapper và loại thao tác, nhưng những dòng này thường tương ứng với:

- SQL dùng placeholder được chuẩn bị.
- Tham số được bind, thường kèm kiểu Java được biểu diễn trong log.
- Thông tin tổng số dòng đọc hoặc số dòng tác động ở các đường thực thi tương ứng.

Ở TRACE, MyBatis có thể ghi thêm tên cột và giá trị từng dòng kết quả:

```text
<==    Columns: id, display_name
<==        Row: 42, Linh
```

### 5.1 Bắt đầu bằng DEBUG

DEBUG thường đủ để điều tra:

- Điều kiện SQL động có xuất hiện không.
- Danh sách `IN` được mở rộng thành bao nhiêu placeholder.
- Tham số có null hoặc sai thứ tự không.
- Statement nào thực sự xuống JDBC.
- Query hoặc update có trả/tác động dữ liệu theo dấu hiệu log không.

Chỉ bật TRACE khi cần đọc dữ liệu kết quả để chẩn đoán mapping và đã kiểm soát phạm vi. TRACE trên một result set lớn có thể tạo lượng log nhiều hơn đáng kể so với DEBUG.

### 5.2 Dòng Parameters không thay thế metadata JDBC đầy đủ

Một giá trị có thể được log là `null` mà không cho thấy đầy đủ `jdbcType` dùng trong `setNull`. Khi điều tra lỗi kiểu, cần đối chiếu placeholder, `ParameterMapping`, `TypeHandler` và exception JDBC.

Tương tự, kiểu Java trong log không tự mô tả mọi thuộc tính của cột database, precision, scale hoặc chính sách múi giờ.

## 6. Đọc log cùng vòng đời thực thi

### 6.1 Preparing không đồng nghĩa transaction đã commit

Log SQL và tham số cho biết một bước chuẩn bị hoặc bind đã xảy ra theo đường thực thi. Nó không tự chứng minh transaction cuối cùng thành công.

Một thao tác có thể:

```text
Chuẩn bị SQL -> bind -> thực thi -> logic service lỗi -> rollback
```

Nếu cần xác định dữ liệu đã được ghi bền vững chưa, kiểm tra kết quả thực thi, ranh giới transaction và trạng thái sau commit theo thiết kế.

### 6.2 Batch có thể ghi tham số trước khi executeBatch

Trong chế độ batch, tham số có thể được ghi khi command được thêm vào batch. Việc có log `Parameters` không chứng minh batch đã được flush hoặc commit.

Ngoài ra, nhiều lời gọi mapper có thể dùng lại một JDBC statement, nên số dòng `Preparing` không nhất thiết bằng số bản ghi đầu vào.

Khi điều tra batch, ghi thêm các mốc ứng dụng như số command đưa vào, thời điểm flush và thời điểm công việc hoàn tất, thay vì chỉ đếm dòng SQL log.

### 6.3 Cache hit có thể không tạo log SQL JDBC

Một lời gọi mapper được trả từ local cache hoặc cache cấp hai có thể không chuẩn bị statement JDBC mới. Vì vậy không có `Preparing` không đủ để kết luận phương thức mapper chưa được gọi.

Để xác minh logger, chọn một phép thử có đường thực thi database rõ ràng trong môi trường kiểm thử. Không tùy tiện tắt cache toàn ứng dụng chỉ để làm log xuất hiện.

### 6.4 Cursor và xử lý dừng sớm có vòng đời log khác

Kết quả có thể được đọc sau khi phương thức trả về, hoặc quá trình đọc dừng trước khi đi hết result set. Không diễn giải mọi dòng `Total` hay việc chưa có dòng đó như một phép đếm độc lập đầy đủ trong mọi cách tiêu thụ kết quả.

Cần đối chiếu với kiểu trả về, cursor, result handler và vòng đời session thực tế.

## 7. Cấu hình trực tiếp bằng Logback khi cần

Nếu ứng dụng quản lý log qua file Logback, có thể đặt logger cụ thể trong `logback-spring.xml`:

```xml
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{HH:mm:ss.SSS} %-5level [%thread] %logger{100} trace=%X{traceId} - %msg%n</pattern>
        </encoder>
    </appender>

    <logger name="example.persistence.UserMapper.findById"
            level="DEBUG"/>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
```

Pattern giữ tên logger đủ rõ để phân biệt statement và thêm `traceId` nếu ngữ cảnh logging của ứng dụng đã cung cấp trường MDC đó.

`%X{traceId}` chỉ đọc giá trị trong MDC; nó không tự tạo trace ID hoặc tự truyền ngữ cảnh qua mọi luồng. Nếu hệ thống đã có tracing, dùng quy ước hiện có để các dòng SQL liên hệ được với request.

### 7.1 Kiểm tra appender và filter

Logger đã DEBUG nhưng appender có filter loại mọi sự kiện dưới INFO thì SQL DEBUG vẫn có thể không xuất hiện ở đầu ra đang xem.

Các trường hợp cần kiểm tra:

- Appender đang ghi ra file hay stream nào?
- Có threshold filter chặn DEBUG không?
- Logger có `additivity=false` nhưng thiếu appender nhận sự kiện không?
- Hệ thống thu thập log có loại, lấy mẫu hoặc chậm chuyển sự kiện không?
- Tên logger trên giao diện đã bị rút gọn khiến đọc nhầm statement không?

Không cần thêm một appender mới chỉ để bật một statement nếu hệ thống hiện tại đã nhận DEBUG đúng cách. Trước hết xác định đường sự kiện từ logger đến nơi quan sát.

## 8. Thay đổi mức log lúc chạy nếu hệ thống hỗ trợ

Nếu ứng dụng đã có Spring Boot Actuator với endpoint `loggers` được cung cấp trong phạm vi quản trị phù hợp, có thể kiểm tra và đổi mức log mà không sửa SQL hoặc mapper.

Các request minh họa, với base path Actuator mặc định:

```http
GET /actuator/loggers/example.persistence.UserMapper.findById
```

Phản hồi có thể cho biết `configuredLevel` và `effectiveLevel`. Giá trị cấu hình trực tiếp có thể trống trong khi mức hiệu lực được kế thừa từ parent.

Bật DEBUG:

```http
POST /actuator/loggers/example.persistence.UserMapper.findById
Content-Type: application/json

{"configuredLevel":"DEBUG"}
```

Nếu trước đó logger không có mức khai báo riêng, có thể bỏ cấu hình trực tiếp để trở về kế thừa:

```http
POST /actuator/loggers/example.persistence.UserMapper.findById
Content-Type: application/json

{"configuredLevel":null}
```

Nếu trước đó logger được đặt một mức khác, khôi phục chính mức đó thay vì luôn gửi null.

Ví dụ giả định endpoint đã được bật và người vận hành có quyền sử dụng. Không cần công khai endpoint quản trị để chẩn đoán SQL; sử dụng cơ chế quản trị đã được triển khai của hệ thống.

### 8.1 Đổi trên một instance chưa chắc đổi toàn cụm

Mức log runtime thường tác động tới process nhận thay đổi. Với nhiều replica, xác định instance đang xử lý request và instance đang được thay đổi mức log.

Nếu nền tảng có cơ chế áp dụng toàn cụm, vẫn cần kiểm tra phạm vi thực tế. Một request đi qua load balancer có thể đến instance khác với nơi vừa bật log.

Cũng cần xác định cấu hình sẽ ra sao sau restart hoặc rollout: mức runtime và cấu hình khởi động không nhất thiết có cùng vòng đời.

## 9. Giới hạn phạm vi theo tên logger không phải theo một request

Bật:

```text
example.persistence.UserMapper.findById = DEBUG
```

thường áp dụng cho mọi lời gọi của logger đó trên instance tương ứng trong khoảng thời gian bật. Nó không tự chỉ chọn request của người đang chẩn đoán.

Nếu statement có lưu lượng cao, dù chỉ một tên logger vẫn có thể tạo nhiều sự kiện. Các cách thu hẹp có thể gồm:

- Chọn một instance phục vụ phép kiểm tra được kiểm soát theo kiến trúc hiện có.
- Bật trong một khoảng thời gian ngắn đã xác định.
- Dùng trace ID hoặc diagnostic ID để tìm các dòng liên quan.
- Dùng filter theo MDC hoặc cơ chế lấy mẫu đã được kiểm thử nếu hệ thống có hỗ trợ.

Thêm trace ID vào pattern giúp tìm log, nhưng không tự giảm số dòng được ghi. Bộ lọc theo request là một chức năng khác với việc in thêm trường correlation.

Không thêm giá trị request tùy ý vào tên logger hoặc sửa SQL chỉ để mang trace ID nếu chưa đánh giá tác động. Tên statement ổn định và trường correlation riêng thường dễ quản lý hơn.

## 10. Kiểm soát dữ liệu xuất hiện trong SQL log

DEBUG có thể chứa giá trị tham số; TRACE có thể chứa giá trị kết quả. Các giá trị đó có thể bao gồm email, token, nội dung tự do hoặc thông tin nghiệp vụ không dành cho log.

Cần biết rõ statement đã chọn có nhận và trả những dữ liệu gì trước khi bật. Việc ứng dụng đã che dữ liệu trong response không tự làm tham số JDBC được che trong log MyBatis.

MyBatis logging thông thường không phải một hệ thống tự hiểu và che mọi trường nhạy cảm theo mô hình domain. Nếu yêu cầu là chỉ quan sát statement ID, thời gian và số lượng, dùng instrumentation phù hợp ghi metadata đó thay vì bật toàn bộ tham số.

### Không tái tạo SQL bằng thay thế chuỗi đơn giản

Log thường tách SQL có `?` khỏi danh sách tham số. Ghép chúng bằng thao tác thay ký tự có thể sai với:

- Chuỗi chứa dấu nháy hoặc dấu hỏi.
- Giá trị null.
- Kiểu nhị phân.
- Ngày giờ và múi giờ.
- Kiểu database đặc thù.

Khi tái hiện, giữ mô hình prepared statement và bind đúng kiểu trong môi trường phù hợp. Không coi một chuỗi SQL được ghép từ log là bản sao hoàn toàn chính xác của thao tác JDBC.

## 11. SQL log giúp chẩn đoán, không tự là phép đo thời gian chuẩn

Log mặc định của một statement không tự cung cấp mọi thành phần thời gian của truy vấn. Chênh lệch timestamp giữa các dòng có thể gồm việc đọc kết quả, logging, xử lý trên luồng và các công việc xen kẽ.

Khi cần đo latency hoặc slow query, dùng metric hoặc instrumentation đúng tầng:

| Điểm đo | Phạm vi cần diễn giải |
|---|---|
| Mapper hoặc Executor | Có thể gồm cache, JDBC và ánh xạ tùy đường gọi |
| JDBC execute | Tập trung vào thao tác JDBC nhưng còn phụ thuộc cách driver đọc dữ liệu |
| Đọc hết và ánh xạ kết quả | Phản ánh thêm chi phí tải và tạo mô hình Java |
| Endpoint | Bao gồm công việc ngoài MyBatis |

Bật DEBUG cho một logger chỉ chọn sự kiện theo tên và mức; nó không tự biến thành bộ lọc “chỉ những truy vấn chậm hơn 200 ms”. Muốn điều kiện theo thời gian cần một cơ chế đo và phát sự kiện tương ứng.

Cũng cần đo overhead khi lượng log lớn. Appender, hàng đợi bất đồng bộ, ghi file và hệ thống thu thập đều có thể chịu tải; chính việc chẩn đoán không nên làm sai lệch phép đo mà không được nhận biết.

## 12. Quy trình bật log để điều tra một statement

### Bước 1: Xác định mục tiêu cụ thể

Ví dụ: cần biết nhánh `if` nào được tạo, tham số nào đang null hoặc query nào trả nhiều hàng. Chọn statement ID và thông tin thật sự cần đọc.

### Bước 2: Kiểm tra backend, prefix và mức hiện tại

Xác định MyBatis đang dùng SLF4J hay implementation khác, logger có prefix không, mức khai báo và mức hiệu lực là gì. Ghi lại trạng thái cần khôi phục.

### Bước 3: Bật DEBUG ở phạm vi nhỏ nhất hữu ích

Chọn statement trước nếu đã biết tên. Chọn mapper nếu cần so sánh một nhóm truy vấn liên quan. Chỉ tăng TRACE khi cần dữ liệu từng dòng kết quả.

### Bước 4: Thực hiện phép tái hiện và giữ correlation

Ghi nhận instance, trace hoặc diagnostic ID và đầu vào cần thiết theo chính sách dữ liệu. Đảm bảo lời gọi thực sự đi tới statement đang quan sát và hiểu tác động của cache hoặc batch.

### Bước 5: Đối chiếu với bằng chứng khác

Liên hệ SQL và bind với exception, transaction, update count, execution plan hoặc metric. Không dùng một dòng `Preparing` để kết luận mọi tầng phía sau đều thành công.

### Bước 6: Khôi phục và xác minh

Khôi phục mức đã ghi lại, kiểm tra mức hiệu lực và xác nhận không còn phát sinh SQL log ngoài phạm vi dự kiến. Nếu cấu hình chẩn đoán được thêm vào file, loại bỏ hoặc đưa về trạng thái được vận hành chấp nhận theo quy trình dự án.

## 13. Kiểm tra cấu hình trước khi dùng trên lưu lượng thật

Trong môi trường kiểm thử, có thể xác nhận:

1. Statement mục tiêu phát SQL DEBUG khi thực sự thực thi JDBC.
2. Statement khác không phát SQL DEBUG ngoài ý định.
3. TRACE chỉ có khi được bật và dữ liệu kết quả phù hợp với phạm vi kiểm tra.
4. Tên logger hiển thị đúng với namespace và prefix.
5. Dòng SQL có thể liên hệ với request hoặc công việc bằng ngữ cảnh hiện có.
6. Mức log được khôi phục đúng, kể cả khi ban đầu nó được kế thừa.

Nếu dùng cache, chuẩn bị một lời gọi kiểm thử không bị cache che mất đường JDBC, chẳng hạn một dữ liệu hoặc session được quản lý phù hợp. Không lấy việc thiếu SQL log trong một cache hit làm tiêu chí thất bại của cấu hình logger.

## 14. Khi không thấy log hoặc thấy quá nhiều log

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Bật mapper nhưng không có SQL | Sai namespace, sai instance, sai backend, có logPrefix hoặc statement không xuống JDBC |
| Bật `org.apache.ibatis` nhưng không thấy query | Logger SQL nằm theo statement ID bên ngoài package đó |
| SQL vẫn hiện dù đã hạ logger được chọn | Parent còn DEBUG, nguồn log khác hoặc stdout logging |
| Logger DEBUG nhưng đầu ra không có dòng | Appender/filter/hệ thống thu thập loại sự kiện hoặc đang xem sai đích |
| Toàn bộ mapper phát DEBUG | Đã bật ở parent mapper/package hoặc cấu hình kế thừa rộng hơn |
| Có SQL nhưng không có từng dòng kết quả | Đang dùng DEBUG, dữ liệu row thường cần TRACE |
| Có Parameters nhưng dữ liệu chưa ghi | Batch chưa flush, transaction chưa commit hoặc sau đó rollback |
| Không có Preparing ở lần gọi sau | Có thể là cache hit hoặc tái sử dụng statement theo đường thực thi |
| Log bị lặp | Additivity/appender trùng hoặc nhiều nguồn cùng ghi thao tác JDBC |
| Tắt DEBUG mà kết quả vẫn còn nhiều log | TRACE/DEBUG ở logger khác, driver, datasource wrapper hoặc nguồn database |

Bật log có ích khi tên logger, mức log và câu hỏi chẩn đoán khớp nhau. Với MyBatis, hãy bắt đầu từ statement ID, quan sát đúng đường thực thi, rồi trả hệ thống về mức log đã được xác định sau khi thu đủ bằng chứng.