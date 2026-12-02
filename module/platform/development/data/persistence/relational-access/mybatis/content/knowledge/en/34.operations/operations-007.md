# Kiểm tra phụ thuộc và tài nguyên khi nâng cấp MyBatis hoặc driver

Nâng một dòng version chưa bảo đảm ứng dụng sẽ chạy với đúng thư viện dự kiến. Version có thể bị BOM hoặc dependency management chi phối, một dependency bắc cầu có thể kéo thêm thư viện khác, và artifact cuối cùng có thể thiếu Mapper XML hoặc metadata mà cơ chế nạp lớp cần dùng.

Với MyBatis, việc nâng cấp còn đi qua nhiều lớp: MyBatis lõi, MyBatis Spring, Spring Boot Starter nếu có, JDBC driver, connection pool, JDK và database server. Một tổ hợp biên dịch thành công vẫn có thể lỗi khi khởi động, bind tham số, đọc kết quả, chạy batch hoặc hoàn tất giao dịch.

Bài này hướng dẫn kiểm tra chuỗi phụ thuộc và tài nguyên từ khai báo build đến runtime, sau đó xác minh các hợp đồng JDBC/MyBatis quan trọng trước khi triển khai.

## 1. Xác định phạm vi thay đổi và đường tương thích

Lập danh sách các thành phần liên quan:

| Thành phần | Cần ghi nhận |
| --- | --- |
| MyBatis core | Version khai báo, version resolve và version runtime |
| MyBatis Spring | Tương thích với MyBatis và thế hệ Spring đang dùng |
| Spring Boot Starter | Các dependency và cơ chế tự cấu hình đi kèm |
| JDBC driver | Version thực tế, database server/JDK hỗ trợ, thuộc tính kết nối |
| Connection pool | Version, integration và cách truyền thuộc tính xuống driver |
| JDK | Version build và version chạy, mức bytecode, reflection/module |
| Database | Sản phẩm, version server và cấu hình session liên quan |
| Plugin/extension | Thư viện phụ thuộc API hoặc hành vi MyBatis |

Các bảng tương thích và ghi chú phát hành cần được kiểm tra cho đúng phiên bản mục tiêu. Không suy ra rằng hai thư viện có cùng major version thì tương thích, hoặc một patch version sẽ không ảnh hưởng hành vi đang sử dụng.

Nếu ứng dụng dùng Starter và BOM, ưu tiên hiểu tổ hợp phiên bản do chúng quản lý trước khi ép riêng MyBatis core lên một version khác. Ghi đè có thể hợp lệ, nhưng phải có bằng chứng tương thích và kiểm thử cho tổ hợp cuối cùng.

Giữ phạm vi nâng cấp rõ ràng. Nếu đồng thời đổi JDK, driver, framework và cách đóng gói, cần có các bước kiểm chứng đủ để phân biệt nguồn lỗi; một lần thay tất cả làm việc tìm nguyên nhân và rollback khó hơn.

## 2. Kiểm tra version được resolve, không chỉ version trong file build

### 2.1. Maven

Ví dụ PowerShell dùng wrapper của dự án:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.mybatis:*,org.mybatis.spring.boot:*,org.postgresql:postgresql,com.mysql:mysql-connector-j"
```

Bộ lọc chỉ minh họa một số tọa độ phổ biến. Điều chỉnh theo driver, pool và extension thật; một dự án dùng driver khác hoặc tọa độ cũ cần bộ lọc phù hợp.

Cần đọc:

- Dependency nào đưa MyBatis/driver vào dự án.
- Version cuối cùng được chọn.
- Version nào bị bỏ qua do xung đột hoặc quản lý phụ thuộc.
- Scope nào thực sự đưa thư viện vào runtime.
- Dependency test có đang che một thiếu sót của dependency sản xuất không.

Khi version bị quản lý bởi parent/BOM, xem effective configuration của module tạo artifact. Một thuộc tính version được khai báo nhưng không được dependency tham chiếu sẽ không tạo ra thay đổi mong muốn.

### 2.2. Gradle

Ví dụ:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency mybatis --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency postgresql --configuration runtimeClasspath
```

Với nhiều module, chạy trên module ứng dụng tương ứng, chẳng hạn tác vụ của `:app`. `runtimeClasspath` là ví dụ cho source set Java thông thường; dùng configuration thực tế nếu dự án có cấu trúc khác.

`dependencyInsight` giúp biết lý do version được chọn, gồm constraint, platform hoặc quy tắc resolution. Không giả định Maven và Gradle luôn giải quyết xung đột theo cùng một cách.

### 2.3. Giữ build có thể tái lập

Dùng version xác định và cơ chế lock/constraint đang được dự án áp dụng. Các version động hoặc dependency snapshot làm kết quả build có thể đổi dù mã ứng dụng không đổi.

Lưu bằng chứng dependency trước và sau trong hồ sơ nâng cấp của dự án. Đặc biệt kiểm tra thay đổi ngoài dự kiến: một lần nâng Starter có thể cập nhật nhiều dependency hơn MyBatis core.

## 3. Kiểm tra artifact thực sự sẽ triển khai

Dependency tree là bằng chứng ở bước build, chưa phải toàn bộ nội dung runtime. Artifact có thể được biến đổi bởi repackage, shading, assembly hoặc quy trình container.

Với JAR, có thể liệt kê các entry liên quan:

```powershell
jar tf '.\target\app.jar' |
    Select-String 'mybatis|postgresql|mysql-connector|mappers/|mybatis-config.xml'
```

Thay bằng artifact thực tế, kể cả JAR trong `build/libs` nếu dùng Gradle. Với Spring Boot executable JAR, thư viện thường ở `BOOT-INF/lib`, tài nguyên ứng dụng thường ở `BOOT-INF/classes`.

Cần xác nhận:

1. Có đúng các dependency mong đợi, không còn một bản cũ ngoài ý muốn.
2. Mapper XML và file cấu hình cần thiết có trong artifact/runtime classpath.
3. Artifact được đưa vào image/gói triển khai đúng là artifact vừa kiểm tra.
4. Lệnh khởi động dùng đúng cơ chế của kiểu artifact.

Nếu Mapper XML hoặc metadata nằm trong dependency, danh sách entry của JAR ngoài không liệt kê đệ quy nội dung mọi JAR lồng bên trong. Kiểm tra JAR dependency tương ứng khi cần.

Tên file JAR giúp định hướng nhưng không thay thế mọi kiểm chứng version. Một artifact được đổi tên, shading hoặc chứa metadata không đầy đủ có thể làm việc suy luận từ tên file sai.

## 4. Xác minh thư viện đang chạy bằng metadata runtime

### 4.1. Nguồn nạp lớp

Có thể lấy nguồn của lớp MyBatis như một dữ liệu chẩn đoán:

```java
import java.security.CodeSource;
import java.security.ProtectionDomain;

import org.apache.ibatis.session.SqlSession;

static String sourceOf(Class<?> type) {
    ProtectionDomain domain = type.getProtectionDomain();
    CodeSource source = domain == null ? null : domain.getCodeSource();
    return source == null
        ? "<unavailable>"
        : source.getLocation().toExternalForm();
}

String myBatisSource = sourceOf(SqlSession.class);
String myBatisVersion =
    SqlSession.class.getPackage().getImplementationVersion();
```

`Implementation-Version` có thể là `null` nếu manifest hoặc cách đóng gói không cung cấp. Đường dẫn nguồn cũng phụ thuộc classloader và kiểu artifact; giữ nó như một bằng chứng chẩn đoán, không viết logic nghiệp vụ phân tích chuỗi URL đó.

Khi có nhiều classloader hoặc dependency cũ được thêm qua môi trường chạy, nguồn nạp lớp giúp phân biệt artifact dự kiến với thư viện thực sự đã được chọn.

### 4.2. Driver và database của connection đang dùng

Lấy metadata từ một connection thực sự của datasource cần kiểm tra:

```java
DatabaseMetaData metadata = connection.getMetaData();

String driverName = metadata.getDriverName();
String driverVersion = metadata.getDriverVersion();
String databaseName = metadata.getDatabaseProductName();
String databaseVersion = metadata.getDatabaseProductVersion();
```

Các kiểu thuộc `java.sql`; connection được cấp và giải phóng theo mô hình quản lý tài nguyên của ứng dụng.

Đây là metadata của kết nối đang sử dụng. Việc chỉ liệt kê các driver đã được nạp vào `DriverManager` chưa chứng minh driver nào đang phục vụ một datasource cụ thể. `connection.getClass()` cũng thường cho thấy lớp proxy của pool thay vì lớp driver gốc.

Với nhiều datasource, kiểm tra từng datasource. Ghi tên/version cần thiết, tránh đưa credential hoặc URL chứa bí mật vào log.

## 5. Kiểm kê tài nguyên MyBatis và tài nguyên driver

### 5.1. Mapper XML

Đường dẫn dự kiến cần ổn định giữa các bản build, ví dụ:

```text
mappers/orders/OrderMapper.xml
```

Ở cây nguồn, file có thể nằm tại:

```text
src/main/resources/mappers/orders/OrderMapper.xml
```

Trong Spring Boot executable JAR, entry có thể là:

```text
BOOT-INF/classes/mappers/orders/OrderMapper.xml
```

Cấu hình tra cứu classpath vẫn dùng đường dẫn tài nguyên, không thêm tiền tố vật lý `BOOT-INF/classes`.

Nâng plugin build hoặc đổi cấu trúc module có thể làm lộ một cấu hình resource trước đó phụ thuộc IDE. Đặc biệt chú ý XML nằm cạnh `.java` nhưng chưa được khai báo là tài nguyên, hoặc XML chỉ nằm trong `src/test/resources`.

### 5.2. File cấu hình và profile

Kiểm tra các nguồn cấu hình thực sự được dùng:

- `mybatis-config.xml` nếu có.
- `application.yml` và profile đang hoạt động.
- Cấu hình bên ngoài hoặc biến môi trường ghi đè.
- Cấu hình Java tự tạo `SqlSessionFactory`.

Đối chiếu tên thuộc tính và cách binding của phiên bản Starter mục tiêu. Một thuộc tính không còn được đọc có thể không gây lỗi biên dịch nhưng làm mất cấu hình handler, mapper location hoặc timeout mong đợi.

Tránh duy trì hai nguồn cùng cấu hình một nội dung mà không biết nguồn nào hiệu lực. Với factory tạo thủ công, xác nhận nó nhận các tài nguyên và setting cần thiết thay vì mặc định mọi thuộc tính tự cấu hình sẽ tự áp dụng.

### 5.3. TypeHandler, alias và plugin

Các package scan và tên lớp trong XML phải còn đúng sau refactor hoặc đổi dependency. Kiểm tra các lớp tùy chỉnh có trong runtime artifact và có thể được tạo theo cơ chế đang dùng.

Một handler có trong source chưa chứng minh nó đã đăng ký trong đúng `Configuration`. Một plugin biên dịch được chưa chứng minh chữ ký method chặn, thứ tự plugin và SQL rewrite vẫn đúng trên phiên bản mới.

### 5.4. Service descriptor và đóng gói đặc biệt

JDBC driver có thể được khám phá qua service provider metadata như:

```text
META-INF/services/java.sql.Driver
```

Nếu ứng dụng dựa vào cơ chế này, shading/assembly phải giữ hoặc hợp nhất descriptor phù hợp. Một cấu hình driver class tường minh có đường nạp khác; vì vậy không kết luận mọi lỗi driver đều do descriptor thiếu.

Với native image hoặc đóng gói có xử lý reflection/resources riêng, kiểm tra metadata và quy trình được dùng cho chính kiểu artifact đó. Một JAR chạy được trên JVM không tự chứng minh native image có đủ Mapper XML và constructor metadata.

## 6. Phát hiện tài nguyên trùng và lớp bị trộn phiên bản

Một logical resource path có thể xuất hiện ở nhiều dependency. Có thể kiểm tra một đường dẫn cụ thể:

```java
ClassLoader loader = OrderMapper.class.getClassLoader();
Enumeration<URL> resources =
    loader.getResources("mappers/orders/OrderMapper.xml");

while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
```

Các kiểu `Enumeration` và `URL` thuộc `java.util` và `java.net`. Đoạn mã chỉ minh họa chẩn đoán; dùng logger có phạm vi trong ứng dụng thật.

Nhiều kết quả là tín hiệu cần kiểm tra quyền sở hữu tài nguyên. Nếu hai XML cùng namespace và statement id đều được nạp, có thể gặp lỗi khai báo trùng. Nếu chỉ một bản được chọn theo classpath, một bản cũ có thể làm hành vi khác với mã đang xem.

Tương tự, một thư viện có thể tồn tại ngoài artifact do classpath khởi động hoặc cơ chế container. Xác minh nguồn nạp lớp và danh sách dependency thực tế thay vì thêm tiếp exclusion theo phỏng đoán.

| Lỗi runtime | Hướng kiểm tra |
| --- | --- |
| `NoSuchMethodError` | Tổ hợp thư viện không tương thích nhị phân hoặc lớp cũ được nạp |
| `ClassNotFoundException` | Thiếu dependency runtime, sai tên lớp hoặc đổi package |
| `UnsupportedClassVersionError` | JDK chạy không hỗ trợ mức bytecode của thư viện |
| Lỗi truy cập reflection/module | JDK, cấu trúc lớp và khả năng hỗ trợ của phiên bản đang dùng |
| Không tìm thấy mapped statement | XML/annotation chưa nạp, namespace/id hoặc factory sai |
| Statement trùng | Tài nguyên/đăng ký trùng hoặc hai nguồn cùng khai báo |

## 7. Kiểm thử các hợp đồng JDBC thường thay đổi biểu hiện

### 7.1. Bind tham số và SQL động

Kiểm tra tham số null, danh sách rỗng, danh sách lớn, `<foreach>`, `<bind>` và các nhánh động quan trọng. Ghi SQL cuối cùng cùng thứ tự và kiểu bind khi có khác biệt.

Driver có thể phản ứng khác với cách đặt null hoặc biểu diễn một kiểu đặc thù. Nếu một mapping cần JDBC type rõ ràng, khai báo theo kiểu dữ liệu đúng. Không đổi một setting null toàn cục chỉ để làm một statement hết lỗi mà chưa kiểm tra tác động còn lại.

### 7.2. Kết quả, constructor và TypeHandler

Xác minh alias/nhãn cột, JavaBean hoặc constructor mapping, enum và các kiểu domain tùy chỉnh. Với JSON, UUID, ARRAY hoặc kiểu đặc thù database, kiểm thử bằng driver và server mục tiêu.

Các giá trị nên có cả null, chuỗi Unicode, số ở giới hạn miền dữ liệu và dữ liệu không hợp lệ theo quy tắc domain. “Không ném exception” chưa đủ nếu giá trị được chuyển đổi sai.

### 7.3. Decimal và thời gian

Kiểm tra precision/scale, làm tròn và phạm vi số. Với thời gian, phân biệt `LocalDateTime`, `Instant`, `OffsetDateTime` và kiểu SQL có hoặc không có timezone.

Ghi rõ timezone/session setting dùng khi thử. Cùng một chuỗi hiển thị chưa chắc biểu thị cùng thời điểm, và thay driver có thể làm một giả định ngầm trước đây lộ ra.

### 7.4. Generated keys và batch

Kiểm tra id sinh ra được gán đúng object và đúng hàng, gồm trường hợp ghi nhiều hàng/batch nếu ứng dụng dùng.

Kết quả JDBC batch không phải luôn cung cấp số dòng chính xác cho từng statement. Có thể có giá trị biểu thị thành công nhưng không biết số dòng, hoặc lỗi theo cơ chế driver. Kiểm thử cả thành công và thất bại từng phần theo giao dịch đã thiết kế.

Không tự retry một batch chỉ vì chưa nhận được kết quả như cũ mà chưa biết phần nào đã được thực thi và commit. Idempotency và ranh giới giao dịch quyết định đường phục hồi.

### 7.5. Giao dịch và lỗi

Xác minh commit, rollback, timeout/cancel và khả năng tái sử dụng connection sau lỗi. Với Spring, transaction manager phải quản lý đúng datasource và factory phải tiếp tục dùng cơ chế giao dịch phù hợp.

Kiểm tra cách exception được phân loại/translate ở các luồng quan trọng. Việc so khớp nguyên chuỗi thông báo lỗi từ driver thường mong manh; dùng loại lỗi và mã phù hợp với chiến lược của ứng dụng.

Khi mất kết nối ở thời điểm commit, kết quả có thể chưa được ứng dụng xác nhận chắc chắn. Quy trình xử lý cần biết cách đối chiếu hoặc sử dụng tính idempotent, không mặc định mọi lỗi connection đều có nghĩa database chưa ghi gì.

## 8. Kiểm thử phần vận hành có thể không lộ ở unit test

| Hành vi | Cần kiểm tra |
| --- | --- |
| Fetch và Cursor | Driver có thực sự lấy theo đợt, vòng đời session/cursor còn hợp lệ |
| Bộ nhớ | Peak khi đọc/mapping/serialize và khả năng giữ graph trong cache |
| Prepared statement | Kiểu bind, cách prepare và hiệu năng với dữ liệu lệch |
| Connection pool | Acquire, usage, validation và lỗi tạo connection |
| Timeout | Đơn vị, phạm vi và trạng thái connection/giao dịch sau timeout |
| TLS/xác thực | Tổ hợp cấu hình được driver/server hỗ trợ và yêu cầu bảo mật của môi trường |
| Cache/plugin | Key, invalidation, SQL rewrite và thứ tự plugin |
| Nhiều datasource | Mỗi driver/factory/manager có cấu hình đúng và không bị trộn |

Tham số URL hoặc thuộc tính connection có thể có tên, đơn vị và ý nghĩa riêng theo driver. Đối chiếu cấu hình với phiên bản mục tiêu, gồm giá trị mặc định mà ứng dụng trước đây dựa vào.

Nếu kết nối thất bại sau nâng cấp do xác thực/TLS, điều tra cấu hình được hỗ trợ và trust material tương ứng. Làm cho một kết nối “chạy được” bằng việc vô hiệu hóa kiểm tra không chứng minh cấu hình vận hành đã đúng.

Hiệu năng nên được đo trên cả đường thường và các tình huống biên: nhiều hàng, batch lớn, thời gian chờ lock, cache miss và concurrency đại diện. Một unit test dùng mock JDBC không thể xác nhận các hành vi đó.

## 9. Một số kiểm tra khởi động có mục tiêu

Có thể xác minh các statement quan trọng trong factory:

```java
String statementId =
    "com.example.order.OrderMapper.findById";

boolean registered = sqlSessionFactory.getConfiguration()
    .hasStatement(statementId);

if (!registered) {
    throw new IllegalStateException(
        "Missing statement: " + statementId
    );
}
```

Kiểm tra này không thực thi SQL và không xác nhận toàn bộ hợp đồng database. Nó hữu ích để phát hiện tài nguyên/đăng ký bị mất trước khi một request thật đi tới method đó.

Với TypeHandler dựa vào đăng ký toàn cục, kiểm tra đúng Java/JDBC type trong registry của factory đang dùng. Nếu mapping chỉ định handler trực tiếp, đọc mapping đó thay vì chỉ dựa vào một phép tra registry.

Các kiểm tra khởi động nên tập trung vào các ranh giới quan trọng. Không chạy hàng loạt truy vấn ghi trên môi trường thật chỉ để chứng minh dependency đã nâng thành công.

## 10. Chạy kiểm thử bằng bản đóng gói

Một lần chạy từ IDE hoặc test classpath có thể thấy tài nguyên và dependency mà artifact sản xuất không có. Sau khi kiểm thử mã nguồn:

1. Build theo quy trình phát hành của dự án.
2. Kiểm tra dependency và tài nguyên trong artifact cuối cùng.
3. Khởi động artifact với JDK, profile và cấu hình tương đương môi trường đích.
4. Lấy metadata runtime xác nhận MyBatis/driver dự kiến.
5. Thực hiện các luồng đọc/ghi trên database kiểm thử.
6. Quan sát log khởi tạo, pool, transaction, exception và kết quả nghiệp vụ.

Với Spring Boot executable JAR, dùng cơ chế launcher phù hợp, thường là `java -jar`. Với container, xác nhận image chứa đúng JAR và phiên bản image đang chạy đúng bản ứng viên.

Nếu native image hoặc một gói triển khai khác là sản phẩm phát hành thực tế, kiểm thử chính sản phẩm đó. Không thay bằng một JAR thông thường rồi coi kiểm chứng đã đầy đủ.

## 11. Triển khai có đối chiếu và đường quay lại

Một kế hoạch nâng cấp có thể gồm:

```text
Bản hiện tại
   -> ghi nhận dependency/runtime/resource baseline
   -> build ứng viên
   -> kiểm thử tương thích và đóng gói
   -> thử tải đại diện
   -> triển khai phạm vi có kiểm soát
   -> đối chiếu metrics và hành vi
   -> mở rộng theo quy trình phát hành
```

So sánh trước/sau theo cùng phạm vi: tỷ lệ lỗi, loại exception, query count, độ trễ, pool wait/usage, thời gian giao dịch và bộ nhớ. Ít lỗi khởi động không đủ để xác nhận driver không làm thay đổi đường batch hoặc thời gian cancel dưới tải.

Giữ artifact trước đó và cấu hình cần thiết để quay lại theo quy trình dự án. Nếu có thay đổi schema hoặc biểu diễn dữ liệu, xác định bản cũ có còn đọc/ghi đúng sau khi ứng viên đã chạy hay không.

Tách các thay đổi schema phá vỡ tương thích khỏi một lần nâng thư viện thuần túy khi có thể. Khả năng khôi phục phụ thuộc dữ liệu và cấu hình, không chỉ việc đổi lại một dòng version.

## 12. Hồ sơ bằng chứng tối thiểu

| Nhóm | Bằng chứng |
| --- | --- |
| Phạm vi | Thành phần/version trước và sau, lý do nâng |
| Resolution | Dependency tree/insight và các thay đổi bắc cầu |
| Artifact | Định danh bản build và tài nguyên/driver được đóng gói |
| Runtime | Nguồn nạp lớp khi cần, metadata driver/server/JDK |
| Tính đúng | Kết quả các luồng bind, mapping, batch, giao dịch quan trọng |
| Vận hành | So sánh tải, độ trễ, lỗi, pool, bộ nhớ và timeout |
| Khôi phục | Artifact/cấu hình trước và điều kiện tương thích dữ liệu |

Việc nâng cấp hoàn tất khi có thể nối liền ba bằng chứng: build đã chọn đúng dependency, artifact/runtime đã nạp đúng thư viện và tài nguyên, còn các hợp đồng dữ liệu/giao dịch/vận hành vẫn được kiểm chứng trên tổ hợp mục tiêu.