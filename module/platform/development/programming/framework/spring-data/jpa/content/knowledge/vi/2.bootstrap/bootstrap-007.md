# Cấu hình ghi nhật ký SQL và tham số truy vấn theo môi trường

Khi khởi tạo một ứng dụng Spring Data JPA, SQL log giúp kiểm tra Hibernate có tạo đúng truy vấn, join đúng bảng và gọi cơ sở dữ liệu vào thời điểm nào. Log tham số giúp đi thêm một bước: biết giá trị nào được bind vào dấu giữ chỗ của prepared statement.

Hai loại log có mục đích và chi phí khác nhau. Một cấu hình phù hợp cho máy phát triển dùng dữ liệu giả có thể không phù hợp cho staging có bản sao dữ liệu thật hoặc production.

Trong chương **Khởi tạo**, bài học này thiết lập logging theo profile, giải thích cách đọc SQL và bind parameters, đồng thời chỉ ra những giới hạn khi dùng log để chẩn đoán persistence. Ví dụ theo Spring Boot 3.5 và Hibernate ORM 6.6; tên logger cần được đối chiếu với phiên bản Hibernate thực tế.

## 1. Xác định đúng lớp tạo log

Luồng truy vấn đơn giản:

```mermaid
flowchart LR
    R[Spring Data JPA Repository] --> J[JPQL hoặc truy vấn được suy ra]
    J --> H[Hibernate ORM]
    H --> S[SQL và JDBC parameter binding]
    S --> D[JDBC driver]
    D --> DB[Cơ sở dữ liệu]
```

Spring Data JPA tạo hoặc tiếp nhận truy vấn ở mức repository. Hibernate chuyển nó sang SQL theo mapping và dialect, rồi bind giá trị qua JDBC.

Vì vậy bật DEBUG cho package repository của ứng dụng không tự bật log SQL của Hibernate. Tương tự, bật SQL logger của Hibernate không đảm bảo thấy mọi câu lệnh được một công cụ migration, JdbcTemplate hoặc stored procedure chạy bên ngoài Hibernate.

Truy vấn được suy ra từ tên method và truy vấn khai báo bằng @Query đều có thể đi qua provider để tạo SQL. Xem [Spring Data JPA: Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

## 2. Phân biệt ba cơ chế thường bị nhầm

| Cấu hình | Mục đích |
|---|---|
| `spring.jpa.show-sql` | Yêu cầu provider hiển thị SQL theo cơ chế tương ứng |
| Logger `org.hibernate.SQL` | Ghi câu SQL qua logging framework |
| Logger `org.hibernate.orm.jdbc.bind` | Ghi thông tin bind tham số của Hibernate 6 |
| Logger `org.hibernate.orm.jdbc.extract` | Ghi thông tin lấy giá trị từ JDBC result |
| `hibernate.format_sql` | Định dạng SQL cho dễ đọc |
| `hibernate.highlight_sql` | Tô màu SQL bằng mã ANSI khi áp dụng |

Với Hibernate, show_sql là cơ chế ghi SQL ra console; logger SQL đi qua hệ thống logging có level, appender và cấu hình định dạng.

Để quản lý tập trung, ví dụ trong bài dùng logger và giữ show-sql=false. Không bật cả hai cùng lúc theo thói quen vì có thể tạo output lặp và khó hiểu nguồn nào đang ghi.

Các thuộc tính SHOW_SQL, FORMAT_SQL và HIGHLIGHT_SQL được mô tả trong [Hibernate JdbcSettings](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/JdbcSettings.html).

Bật format_sql không bật logger. Nó cũng không thay đổi ý nghĩa truy vấn, thêm index hoặc cải thiện execution plan.

## 3. Các mức quan sát cần chọn riêng

Một câu hỏi chẩn đoán nên quyết định mức logging:

| Câu hỏi | Dữ liệu thường cần |
|---|---|
| Có truy vấn được chạy không? | SQL ở DEBUG |
| Có lặp nhiều SELECT giống nhau không? | SQL và ngữ cảnh request |
| Giá trị bind có sai không? | SQL và bind TRACE trong phạm vi kiểm soát |
| Result mapping có vấn đề không? | Có thể cần extract TRACE trong một lần tái hiện hẹp |
| Query chậm do database hay do ứng dụng? | Timing, execution plan và telemetry bổ sung |
| Production có dữ liệu nào trong truy vấn? | Không mặc định dùng bind log diện rộng để trả lời |

Không bật TRACE cho toàn org.hibernate hoặc toàn ứng dụng chỉ để xem một parameter. Phạm vi rộng có thể tạo lượng log lớn hơn nhiều và đưa thêm dữ liệu không liên quan vào hệ thống lưu trữ.

## 4. Cấu hình nền hạn chế dữ liệu

Ví dụ application.yml:

```yaml
spring:
  jpa:
    show-sql: false
    properties:
      hibernate:
        format_sql: false
        highlight_sql: false

logging:
  level:
    root: INFO
    "org.hibernate.SQL": INFO
    "org.hibernate.orm.jdbc.bind": OFF
    "org.hibernate.orm.jdbc.extract": OFF
```

SQL statement thường được logger ghi ở DEBUG, nên mức INFO không xuất các dòng DEBUG đó. Bind và extract được tắt rõ ràng.

Cấu hình nền không thay thế quản lý nguồn override. Environment variable, command line, tệp cấu hình bên ngoài hoặc thay đổi runtime vẫn có thể đổi level. Cần kiểm tra cấu hình có hiệu lực trong môi trường triển khai.

Không đặt logging.* chỉ trong một @PropertySource được nạp muộn rồi kỳ vọng điều khiển đúng logging từ lúc bootstrap. Một số thuộc tính logging được đọc trước khi context refresh. Xem [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Các khóa Hibernate trong spring.jpa.properties phải đúng tên provider hỗ trợ. Với ví dụ này dùng format_sql, không tự đổi thành format-sql chỉ vì nhiều thuộc tính Boot dùng dấu gạch nối.

## 5. Profile local chỉ bật câu SQL

Ví dụ application-local.yml:

```yaml
spring:
  jpa:
    show-sql: false
    properties:
      hibernate:
        format_sql: true
        highlight_sql: false

logging:
  level:
    "org.hibernate.SQL": DEBUG
    "org.hibernate.orm.jdbc.bind": OFF
    "org.hibernate.orm.jdbc.extract": OFF
```

Kết quả mong đợi:

- Nhìn được cấu trúc SQL.
- Vẫn dùng dấu ? cho tham số bind.
- Không có dòng bind value từ category đã tắt.
- SQL có thể được chia dòng để dễ đọc.
- Không thêm mã màu ANSI vào log lưu trữ.

Chạy executable jar với profile local:

```powershell
java -jar .\learning-app.jar --spring.profiles.active=local
```

Tên jar là ví dụ. Ứng dụng phải có cấu hình datasource và schema phù hợp trước khi gọi repository.

Profile-specific configuration chỉ có hiệu lực khi profile được kích hoạt. Không đặt spring.profiles.active bên trong chính một tài liệu profile-specific để tự kích hoạt nó. Xem [Spring Boot: Profiles](https://docs.spring.io/spring-boot/3.5/reference/features/profiles.html).

## 6. Profile tham số phải là lựa chọn chủ động

Một profile tùy chọn, ví dụ application-sql-params.yml:

```yaml
logging:
  level:
    "org.hibernate.SQL": DEBUG
    "org.hibernate.orm.jdbc.bind": TRACE
    "org.hibernate.orm.jdbc.extract": OFF
```

Kích hoạt cùng profile local khi đang tái hiện bằng dữ liệu tổng hợp:

```powershell
java -jar .\learning-app.jar --spring.profiles.active=local,sql-params
```

Profile sql-params không nên được đưa mặc định vào production hoặc mọi profile test. Tên profile không tự biết dữ liệu bên dưới có an toàn không; staging cũng có thể chứa dữ liệu thật.

Hibernate 6 tách category bind và extract. Bind ghi tham số gửi xuống JDBC, extract ghi giá trị đọc lên; chúng không phải hai tên khác nhau của cùng một chức năng. Xem [Hibernate 6.6 logging categories](https://docs.hibernate.org/orm/6.6/logging/logging.html).

Thứ tự và nguồn cấu hình có thể quyết định giá trị cuối cùng khi nhiều profile cùng đặt một logger. Giữ quy tắc rõ ràng và kiểm tra active profiles của lần chạy.

## 7. Chính sách gợi ý theo môi trường

| Môi trường | SQL DEBUG | Bind TRACE | Format | Cách dùng |
|---|---|---|---|---|
| Local với dữ liệu giả | Khi cần | Bật riêng khi cần giá trị | Thường bật | Tái hiện và học mapping/query |
| Unit test thuần | Thường không liên quan | Không | Không cần | Không có persistence thật |
| JPA integration test | Có thể bật khi chẩn đoán | Chỉ dữ liệu fixture | Theo nhu cầu | Giữ CI output gọn |
| Staging | Hẹp và có thời hạn | Theo dữ liệu và quyền được cấp | Cân nhắc | Không coi staging luôn vô hại |
| Production | Mặc định hạn chế | Mặc định tắt | Thường tắt | Dựa vào telemetry và chẩn đoán có kiểm soát |

Đây là chính sách minh họa, cần điều chỉnh theo hệ thống. Điều quan trọng là SQL và tham số có quyết định độc lập, có người sở hữu và có cách khôi phục level sau khi điều tra.

Nếu bật tạm thời trong một cửa sổ sự cố, xác định target, thời gian, phạm vi lưu lượng và nơi lưu log. Không để một thay đổi chẩn đoán trở thành mặc định lâu dài mà không được review.

## 8. Đọc SQL và bind parameters cùng nhau

Giả sử dự án có entity Course, thuộc tính status được map bằng EnumType.STRING, và enum CourseStatus chứa PUBLISHED.

Repository fragment:

```java
package com.example.course;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository extends JpaRepository<Course, Long> {

    @Query("select c from Course c where c.status = :status")
    List<Course> findForStatus(@Param("status") CourseStatus status);
}
```

Course và CourseStatus là các kiểu đã có trong ví dụ dự án, không được định nghĩa lại ở đây vì bài tập trung vào logging.

Gọi:

```java
repository.findForStatus(CourseStatus.PUBLISHED);
```

SQL minh họa:

```text
DEBUG org.hibernate.SQL -
    select
        c1_0.id,
        c1_0.status,
        c1_0.title
    from
        courses c1_0
    where
        c1_0.status=?
```

Bind log minh họa:

```text
TRACE org.hibernate.orm.jdbc.bind -
    binding parameter (1:VARCHAR) <- [PUBLISHED]
```

Tên alias, danh sách cột, kiểu JDBC và cách trình bày có thể khác theo mapping, dialect và phiên bản. Không viết một parser nghiệp vụ dựa vào đúng chuỗi minh họa này.

Những điểm cần đọc:

- SQL tham chiếu bảng/cột database, không nhất thiết giống tên entity/field.
- :status trong JPQL đã trở thành vị trí bind JDBC.
- PUBLISHED là giá trị theo mapping STRING của giả định.
- Nếu dùng mapping khác hoặc converter, kiểu và giá trị bind có thể thay đổi.
- Thêm phân trang hoặc IN có thể sinh thêm vị trí tham số.

Không xem tên parameter Java là cam kết rằng JDBC log giữ nguyên tên đó.

## 9. SQL và tham số không tạo thành một câu SQL nội suy chính xác

Prepared statement giữ SQL và giá trị theo các kênh khác nhau. Log có thể cho biết một phần quá trình bind, nhưng không phải mọi driver và kiểu dữ liệu đều có một dạng chuỗi đủ để dán chạy lại.

Không thay từng dấu ? bằng text bằng một phép replace đơn giản:

- Dấu ? có thể xuất hiện trong literal hoặc cấu trúc SQL đặc thù.
- Kiểu ngày giờ, timezone, array và binary có quy tắc riêng.
- Null cần đi kèm kiểu.
- Giá trị chuỗi cần escape theo database.
- Statement và bind log có thể xen kẽ giữa nhiều luồng.

Nếu cần tái hiện trên database, dùng một môi trường kiểm soát và công cụ hỗ trợ parameter binding đúng. Đừng mang nguyên câu SQL có dữ liệu thật sang nơi chia sẻ để tiện thảo luận.

Logging giá trị không làm prepared statement tự biến thành nối chuỗi. Ngược lại, việc thấy dấu ? không chứng minh mọi phần dynamic SQL trong ứng dụng đều an toàn; phải review cách xây truy vấn.

## 10. Vì sao SQL có dấu ? nhưng không thấy giá trị?

Các nguyên nhân thường gặp:

1. SQL logger đang DEBUG nhưng bind logger chưa TRACE.
2. Dùng logger dành cho Hibernate 5 trên Hibernate 6.
3. Active profile không đúng.
4. Một nguồn cấu hình ưu tiên cao hơn đang đổi level.
5. Appender hoặc filter loại TRACE.
6. Statement không có bind parameter ở phần đang xem.
7. Đang xem SQL của một công cụ khác, không phải Hibernate.
8. Log bị cắt, gom hoặc lọc ở hệ thống thu thập.

Hibernate 5 thường dùng category như:

```properties
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
```

Hibernate 6 dùng:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Đây là hai lựa chọn theo phiên bản, không phải hai dòng luôn cần bật cùng nhau. Lớp binder của Hibernate 5 có thể đối chiếu tại [BasicBinder API 5.6](https://docs.hibernate.org/orm/5.6/javadocs/org/hibernate/type/descriptor/sql/BasicBinder.html).

Trước khi sửa logging, xác nhận phiên bản Hibernate thực trong dependency/runtime của dự án. Không chỉ dựa vào một đoạn cấu hình được sao chép từ bài viết cũ.

## 11. Vì sao gọi save nhưng chưa thấy INSERT hoặc UPDATE?

JPA quản lý persistence context và có thể trì hoãn SQL tới flush hoặc commit. Việc method save trả về không phải cam kết mọi câu SQL đã được gửi ngay tại dòng đó.

Các trường hợp cần phân biệt:

- Chiến lược sinh ID có thể buộc INSERT sớm.
- Dirty checking có thể phát sinh UPDATE khi flush.
- Một truy vấn có thể gây flush theo flush mode và tình huống.
- Tác vụ nằm trong transaction có thể bị rollback sau khi SQL đã được gửi.
- Entity được lấy từ persistence context có thể không cần SELECT mới.
- Query/cache behavior có thể làm số lần chạm database khác kỳ vọng.

Vì thế:

- Có SQL log không chứng minh transaction đã commit.
- Không thấy SQL tại một dòng Java không tự chứng minh logger hỏng.
- Không thêm flush vào mọi method chỉ để có log đẹp.
- Khi thử trong test, flush có chủ đích chỉ khi mục tiêu cần quan sát SQL đã được gửi.

Khái niệm flush và vòng đời persistence cần đọc cùng [Hibernate ORM User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/). Logging là công cụ quan sát, không phải lý do thay đổi ranh giới giao dịch.

## 12. Quản lý log trong test JPA

@DataJpaTest có lựa chọn showSql và bật SQL output theo mặc định của annotation. Vì vậy một test có thể tiếp tục in SQL dù cấu hình nền ứng dụng tắt show-sql.

Khi muốn dùng logger thay vì output của showSql:

```java
@DataJpaTest(
        showSql = false,
        properties = {
                "logging.level.org.hibernate.SQL=DEBUG",
                "logging.level.org.hibernate.orm.jdbc.bind=OFF"
        })
class CourseRepositoryTest {
    // Các test repository của dự án.
}
```

Đoạn mã là cấu hình test, cần các import và test method phù hợp của dự án. Nếu muốn thử bind, dùng dữ liệu fixture tổng hợp và bật TRACE riêng cho lần chẩn đoán.

Xem [DataJpaTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html).

Không giữ log tham số chỉ vì “đó là test” nếu suite kết nối dữ liệu tích hợp thật. CI log cũng có người đọc, thời hạn lưu và hệ thống chuyển tiếp.

Khi cần chứng minh query result đúng, dùng assertion dữ liệu. Không chỉ nhìn console có SELECT rồi đánh dấu test thành công.

## 13. Tránh ghi trùng và cấu hình quá rộng

Nếu thấy một statement in hai lần, kiểm tra:

- show-sql có bật đồng thời với org.hibernate.SQL DEBUG không.
- Có JDBC proxy hoặc datasource logger khác không.
- Appender additivity có làm cùng event đi tới nhiều đích không.
- Hệ thống log collector có thu trùng stdout và file không.
- Statement thực sự đã chạy hai lần hay chỉ một event được trình bày hai lần.

Không đếm số dòng console để kết luận N+1 khi chưa loại output trùng.

Spring Boot quản lý level qua logging.level.<logger-name>. Logger name có phân biệt tên; đặc biệt org.hibernate.SQL chứa phần SQL viết hoa. Khi cấu hình bằng environment variable, quá trình chuyển đổi tên có thể làm khó việc chỉ định những tên cần giữ case. Có thể dùng cơ chế cấu hình giữ nguyên khóa hoặc logging group phù hợp thay vì đoán.

Log group rộng như sql có thể bao gồm cả công nghệ SQL khác. Nếu chỉ điều tra Hibernate, logger cụ thể giúp kiểm soát phạm vi tốt hơn. Xem [Spring Boot: Logging](https://docs.spring.io/spring-boot/3.5/reference/features/logging.html).

## 14. Bảo vệ dữ liệu ở nguồn ghi

Bind log có thể chứa:

- Email, số điện thoại và địa chỉ.
- Mã định danh khách hàng.
- Access token hoặc dữ liệu xác thực được lưu.
- Nội dung tài liệu.
- Giá trị INSERT/UPDATE nhạy cảm.
- Danh sách tham số lớn hoặc payload dài.

Không cần extract TRACE để rò dữ liệu; chỉ bind TRACE đã có thể ghi dữ liệu đầu vào. SQL text cũng có thể chứa literal, comment hoặc tên đối tượng nội bộ.

Các lựa chọn thực tế:

1. Ưu tiên tái hiện bằng dữ liệu giả.
2. Chỉ bật category cần thiết trên target cần thiết.
3. Giới hạn thời gian và lưu lượng chẩn đoán.
4. Kiểm soát quyền đọc, nơi chuyển tiếp và thời hạn lưu.
5. Xác minh log thực tế, không giả định framework tự mask mọi giá trị.
6. Khôi phục cấu hình sau khi đủ bằng chứng.

Regex che một vài trường trong appender không đảm bảo nhận diện mọi giá trị SQL nhạy cảm. Việc không ghi tham số ngay từ đầu thường dễ kiểm soát hơn cố làm sạch một luồng log đã phát tán.

Nếu dữ liệu thật đã bị ghi, tắt logger chỉ dừng những bản ghi tương lai. Nó không tự xóa file, bản sao trên collector hoặc kho tìm kiếm.

## 15. Chi phí và giới hạn chẩn đoán hiệu năng

SQL DEBUG và bind TRACE có thể tạo nhiều event, format chuỗi và I/O. Mỗi statement có nhiều parameter có thể sinh nhiều dòng. Extract TRACE còn có thể tăng theo lượng dữ liệu đọc.

Bật async logging không làm chi phí bằng 0. Nó chuyển một phần công việc sang luồng khác và có thể có hàng đợi, backpressure hoặc chính sách bỏ log.

Khi tìm query chậm:

- SQL text giúp xác định cấu trúc.
- Bind value có thể giúp nhận diện phân bố dữ liệu, nhưng cần kiểm soát.
- Database execution plan cho biết cách database thực thi.
- Timing cần có phạm vi rõ ràng.
- Metrics/tracing có thể giúp chọn request cần phân tích.

Không dùng thời gian giữa hai dòng log SQL làm thời gian thực thi chính xác của statement. Nó có thể bao gồm công việc khác, chờ kết nối, logging hoặc xen kẽ nhiều luồng.

Để chứng minh N+1 hoặc số statement, dùng kiểm tra có phạm vi, statistics hoặc công cụ JDBC phù hợp ngoài việc đọc một đoạn log thủ công. Không bật mọi loại statistics vĩnh viễn chỉ vì đang thêm cấu hình logging.

## 16. Một quy trình chẩn đoán theo môi trường

### Khi phát triển local

1. Chạy profile local với SQL DEBUG, bind tắt.
2. Tạo một request hoặc lời gọi repository có thể tái hiện.
3. Xem cấu trúc SQL và các join.
4. Chỉ bật sql-params nếu cần xác nhận giá trị.
5. Đối chiếu giá trị với mapping và điều kiện truy vấn.
6. Tắt profile bổ sung khi đã hiểu vấn đề.

### Khi lỗi chỉ có ở staging/production

1. Xác định request, instance, thời gian và dữ liệu liên quan.
2. Thu bằng chứng hiện có từ lỗi, metrics và query phía database.
3. Đánh giá có thể tái hiện bằng dữ liệu được làm sạch không.
4. Nếu cần tăng logging, chọn phạm vi hẹp và thời hạn.
5. Theo dõi lượng log và tác động tải.
6. Lưu kết luận bằng dữ liệu đã được xử lý phù hợp.
7. Khôi phục level và kiểm tra đường thu thập không tiếp tục ghi giá trị.

Không dùng một command line mở root TRACE như bước đầu tiên.

## 17. Bảng chẩn đoán nhanh

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không có SQL | Profile, level, appender, provider và truy vấn có thực sự chạm database không |
| Có SQL nhưng không có bind | Category/version, TRACE, statement có tham số không |
| Có dòng Hibernate: dù SQL logger tắt | show-sql hoặc DataJpaTest.showSql |
| SQL xuất hai lần | show-sql + logger, appender hoặc collector trùng |
| Không thấy SQL ngay sau save | Flush/commit, ID strategy và persistence context |
| Có SQL nhưng dữ liệu không còn | Transaction rollback hoặc kiểm tra nhầm database/schema |
| Kiểu bind khác mong đợi | Entity mapping, converter, enum và dialect |
| Log rất lớn | Bind/extract TRACE, batch, payload và lưu lượng |
| Local đúng nhưng CI khác | Profile, test annotation và nguồn override |
| Mất màu/đầy mã ANSI | highlight_sql và định dạng đích nhận |
| SQL đúng nhưng query vẫn chậm | Execution plan, index, lock, connection và dữ liệu |
| Hệ thống có dữ liệu nhạy cảm trong log | Phạm vi category, giá trị literal/bind và retention |

Mỗi dấu hiệu cần được gắn với nguồn thực tế. Tắt logger SQL không tắt logging của JDBC proxy hoặc database server nếu những hệ thống đó đã được cấu hình riêng.

## 18. Bài thực hành

Dùng datasource và dữ liệu tổng hợp của môi trường học:

1. Đặt cấu hình nền show-sql=false, SQL INFO, bind/extract OFF.
2. Bật profile local và gọi một truy vấn repository có tham số.
3. Xác nhận SQL có dấu giữ chỗ, chưa có bind value.
4. Bật thêm sql-params, tìm parameter index và kiểu JDBC.
5. Thử một enum được map STRING, giải thích giá trị bind.
6. Tắt profile tham số và xác nhận không còn giá trị mới được ghi.
7. Với một thao tác ghi trong transaction, quan sát thời điểm flush mà không thay ranh giới nghiệp vụ chỉ để phục vụ log.
8. Nếu dùng DataJpaTest, đặt showSql=false và so sánh nguồn output.
9. Ghi một chính sách ngắn cho local, CI, staging và production.

Cần giải thích được:

- Vì sao org.hibernate.SQL DEBUG khác show-sql=true?
- Vì sao bật SQL chưa chắc thấy giá trị tham số?
- Vì sao logger BasicBinder của Hibernate 5 có thể không phù hợp Hibernate 6?
- Vì sao format_sql không làm query nhanh hơn?
- Vì sao save chưa chắc gửi SQL ngay?
- Vì sao có SQL log chưa chứng minh commit?
- Vì sao bind log không phải câu SQL đã nội suy đủ để dán chạy lại?
- Vì sao staging và CI vẫn cần chính sách dữ liệu log?

Cấu hình logging tốt giúp nhìn đúng truy vấn ở đúng thời điểm với lượng dữ liệu cần thiết. Với Spring Data JPA, hãy bắt đầu từ câu SQL, chỉ mở thêm bind khi câu hỏi yêu cầu và luôn gắn cấu hình đó với môi trường cùng dữ liệu thực sự đang được xử lý.
