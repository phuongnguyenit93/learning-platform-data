# Đánh giá phụ thuộc và tương thích trước khi chọn thư viện DSL bổ sung

Một thư viện DSL có thể giúp biểu đạt truy vấn bằng các đối tượng Java có kiểu, tái sử dụng metadata bảng và cột hoặc tích hợp với mã được sinh. Đổi lại, ứng dụng nhận thêm một hợp đồng về dependency, phiên bản, API, quá trình build và cách chuyển SQL sang MyBatis.

Vì vậy, trước khi thêm DSL vào một module MyBatis, cần xác định lợi ích cụ thể và kiểm chứng nó trên chính tổ hợp JDK, MyBatis, Spring, JDBC driver và cơ sở dữ liệu mà ứng dụng sử dụng. Việc một ví dụ biên dịch được ở dự án mẫu chưa đủ chứng minh thư viện phù hợp với môi trường triển khai.

Bài học trình bày một quy trình đánh giá. Nó không ấn định một phiên bản thư viện cụ thể: phiên bản và yêu cầu hỗ trợ phải được xác nhận từ tài liệu, release notes và artifact tương ứng tại thời điểm áp dụng.

## 1. Trước tiên xác định vấn đề cần giải quyết

Không nên thêm DSL chỉ vì nó cho phép viết SQL bằng Java. MyBatis đã có nhiều cách biểu đạt SQL, và mỗi cách giải quyết một phạm vi khác nhau.

| Cách hiện có hoặc lựa chọn | Khi có thể đáp ứng nhu cầu |
| --- | --- |
| SQL cố định trên annotation | Statement ngắn, ít biến thể, mapping đơn giản |
| Mapper XML | SQL động có cấu trúc, fragment dùng chung và result map phức tạp |
| `org.apache.ibatis.jdbc.SQL` | Builder có sẵn trong MyBatis core để ghép các mệnh đề bằng Java |
| MyBatis Dynamic SQL | Mô hình bảng/cột và DSL có cơ chế rendering, adapter cho MyBatis |
| DSL tổng quát hoặc thư viện khác | Chỉ nên chọn sau khi xác nhận cách tích hợp và tính năng thực sự cần |

Nếu nhu cầu chỉ là bỏ một đoạn nối chuỗi WHERE, builder có sẵn hoặc XML có thể đủ. Nếu nhiều truy vấn cùng dùng metadata cột, điều kiện và mã sinh, một DSL bổ sung có thể đem lại giá trị rõ hơn.

Viết yêu cầu dưới dạng hành vi quan sát được, chẳng hạn:

- Dùng chung định nghĩa bảng và cột giữa nhiều truy vấn.
- Diễn đạt bộ lọc tùy chọn mà vẫn giữ tham số bind.
- Giảm lỗi khi đổi tên hoặc bổ sung cột.
- Có cách sinh mapper và support class nhất quán.
- Duy trì được các truy vấn JOIN, phân trang và mapping mà hệ thống đang cần.

Một tiêu chí như “code hiện đại hơn” khó dùng để quyết định hoặc kiểm thử.

## 2. Phân biệt package với artifact và dependency thực tế

Tên package Java không luôn đủ để suy ra artifact cần thêm.

| Thành phần | Ví dụ artifact thường gặp |
| --- | --- |
| MyBatis core | `org.mybatis:mybatis` |
| Tích hợp MyBatis-Spring | `org.mybatis:mybatis-spring` |
| Spring Boot starter cho MyBatis | `org.mybatis.spring.boot:mybatis-spring-boot-starter` |
| MyBatis Dynamic SQL | `org.mybatis.dynamic-sql:mybatis-dynamic-sql` |

`org.apache.ibatis.jdbc.SQL` thuộc MyBatis core. Nếu ứng dụng đã dùng MyBatis, không cần thêm một thư viện DSL khác chỉ để import lớp đó.

Ngược lại, các lớp trong package `org.mybatis.dynamic.sql` thuộc thư viện MyBatis Dynamic SQL riêng. Việc có MyBatis core hoặc starter không có nghĩa mọi artifact bổ sung đều đã hiện diện hoặc được quản lý phiên bản.

Trước khi thêm dependency, kiểm tra nó có đang được đưa vào trực tiếp, transitively hay chỉ trong phạm vi test. Không quyết định chỉ từ một dòng import mà IDE gợi ý.

## 3. Chụp lại tổ hợp môi trường cần hỗ trợ

Một bảng kiểm chứng nên ghi giá trị thực của dự án:

| Trục | Thông tin cần ghi nhận |
| --- | --- |
| JDK build | Java dùng cho compiler, toolchain và plugin |
| Java runtime | Java trong container, máy chủ hoặc môi trường chạy thật |
| MyBatis core | Phiên bản đã resolve ở runtime |
| MyBatis-Spring hoặc starter | Phiên bản và nhánh framework đang sử dụng |
| DSL | Phiên bản dự định thêm và module tích hợp cần dùng |
| JDBC driver | Phiên bản driver thực sự đóng gói |
| Cơ sở dữ liệu | Sản phẩm, phiên bản và các dialect cần hỗ trợ |
| Build tool | Gradle hoặc Maven, plugin liên quan và cách quản lý phiên bản |
| Generator | Công cụ sinh mã, cấu hình và phiên bản API mà mã sinh tham chiếu |

Không chỉ ghi các phiên bản khai báo trực tiếp. Dependency resolution có thể chọn một phiên bản khác do platform, BOM, ràng buộc hoặc quy tắc conflict resolution.

Nếu ứng dụng có nhiều `SqlSessionFactory`, hãy đánh giá từng cấu hình sử dụng DSL. Dependency Java có thể dùng chung trong ứng dụng, nhưng mapper, TypeHandler và tài nguyên thuộc từng factory vẫn cần được đăng ký đúng.

## 4. Kiểm tra JDK và bytecode trước API nâng cao

Một thư viện có thể yêu cầu Java runtime cao hơn ứng dụng đang triển khai. Các tình huống cần phân biệt:

- Source code ứng dụng sử dụng cú pháp Java mới.
- Compiler được cấu hình target hoặc release cụ thể.
- Dependency đã được biên dịch thành bytecode cần runtime mới hơn.
- Plugin build hoặc generator yêu cầu JDK khác với runtime ứng dụng.

Dự án biên dịch thành công trên máy phát triển không bảo đảm chạy được trên máy chủ có Java cũ hơn. Các lỗi như `UnsupportedClassVersionError` thuộc tầng bytecode/runtime, không phải lỗi Mapper XML hoặc result map.

Cần xác nhận yêu cầu Java từ tài liệu và artifact của đúng phiên bản dự kiến dùng. Đừng suy ra yêu cầu chỉ từ việc phiên bản trước đó chạy được.

Nếu DSL hoặc mã sinh sử dụng API không có trong JDK mục tiêu, việc đổi một tùy chọn compiler không tự làm dependency trở nên tương thích. Phải chọn tổ hợp phiên bản hoặc runtime phù hợp với phạm vi hỗ trợ của dự án.

## 5. Kiểm tra API và tích hợp MyBatis

Một DSL có thể cung cấp builder đẹp nhưng tích hợp với MyBatis theo nhiều cách khác nhau:

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| SQL được đưa tới mapper bằng cách nào? | Provider adapter, XML, custom SqlSource hay mã sinh |
| Giá trị bind nằm ở đâu? | Map tham số và đường dẫn placeholder phải phù hợp |
| Kiểu trả về của DSL là gì? | Chuỗi SQL đơn thuần hay statement provider chứa cả SQL và tham số |
| Mapping kết quả do ai quyết định? | `@Results`, `@ResultMap`, XML, constructor hoặc mã sinh |
| Generated keys được hỗ trợ thế nào? | Đường dẫn property và hợp đồng JDBC driver |
| Những API nào thuộc phiên bản mới? | Các lớp, constructor hoặc method mã nguồn thật đang gọi |

Ví dụ với MyBatis Dynamic SQL, statement được render theo chiến lược dành cho MyBatis và có thể đi qua `SqlProviderAdapter`. Nếu chỉ lấy chuỗi SQL nhưng làm mất cấu trúc tham số đi kèm, câu truy vấn không còn cùng hợp đồng bind.

Ngược lại, nếu DSL chỉ tạo SQL dùng dấu `?`, không thể mặc định MyBatis tự biết thứ tự và giá trị cần bind. Cần một cơ chế tích hợp đã xác định rõ.

### Các loại lỗi tương thích thường xuất hiện

- `ClassNotFoundException` hoặc `NoClassDefFoundError`: lớp cần thiết không có ở runtime hoặc không tải được như mong đợi.
- `NoSuchMethodError`: mã được biên dịch theo một API nhưng runtime có phiên bản không cung cấp method đó.
- Lỗi phân giải tham số: adapter, wrapper hoặc đường dẫn placeholder không khớp.
- Lỗi result mapping: SQL được tạo đúng nhưng alias hoặc kiểu Java đích không phù hợp.

Không khắc phục bằng cách thêm nhiều phiên bản JAR cùng lúc. Trước tiên xác định artifact nào cung cấp lớp và phiên bản nào thực sự được classpath chọn.

## 6. Xem dependency graph thay vì chỉ file build

Với Gradle trên Windows, các lệnh minh họa có thể là:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
```

```powershell
.\gradlew.bat dependencyInsight --dependency mybatis --configuration runtimeClasspath
```

```powershell
.\gradlew.bat dependencyInsight --dependency mybatis-dynamic-sql --configuration runtimeClasspath
```

Trong dự án nhiều module, chạy task đúng module ứng dụng cần đánh giá, chẳng hạn thêm prefix `:catalog-service:` theo cấu trúc thực tế. Tên configuration có thể khác tùy plugin hoặc loại module.

Với Maven, có thể dùng:

```powershell
mvn dependency:tree "-Dincludes=org.mybatis:mybatis,org.mybatis.dynamic-sql:mybatis-dynamic-sql"
```

Các lệnh trên chỉ là cách quan sát. Cần đọc kết quả để biết:

1. Phiên bản nào được chọn cuối cùng.
2. Dependency đến từ khai báo trực tiếp hay một nhánh transitive.
3. Có nhiều yêu cầu phiên bản không đồng nhất hay không.
4. Phạm vi compile, runtime và test có khác nhau không.
5. Artifact có được đóng gói trong sản phẩm chạy thật không.

Một dependency mới chỉ có ở test có thể khiến kiểm thử qua nhưng ứng dụng đóng gói thất bại. Chiều ngược lại, test runtime sử dụng phiên bản khác production cũng có thể che lỗi ABI.

### Không dùng force hoặc exclusion như phép sửa tự động

Ép phiên bản có thể làm graph trông gọn nhưng vẫn để lại mã gọi API không tương thích. Exclude một dependency transitive có thể loại trùng lặp, cũng có thể xóa chính phần adapter cần lúc chạy.

Chỉ áp dụng các quy tắc đó sau khi hiểu artifact bị thay thế phục vụ vai trò gì và phiên bản được giữ có đáp ứng các nơi gọi không. Ghi rõ lý do để người nâng cấp sau này không phải suy đoán.

## 7. Kiểm tra cách quản lý phiên bản của Spring và build

Ứng dụng dùng Spring Boot thường có cơ chế quản lý dependency, nhưng không nên mặc định mọi DSL bổ sung đều được BOM của ứng dụng quản lý.

Cần phân biệt:

- Phiên bản do platform hoặc BOM quản lý.
- Phiên bản do starter kéo vào.
- Phiên bản ứng dụng tự khai báo.
- Phiên bản bị constraint hoặc resolution rule thay đổi.

Nếu cần ghi đè MyBatis core chỉ để đáp ứng một DSL, phải đánh giá tác động tới MyBatis-Spring hoặc starter hiện có. Đừng xem riêng hai artifact rồi bỏ qua toàn bộ tổ hợp framework.

Với các thế hệ framework khác nhau, API tích hợp và yêu cầu Java có thể khác nhau. Một DSL không phụ thuộc trực tiếp Spring vẫn có thể được sử dụng qua các adapter và mapper thuộc hệ sinh thái ứng dụng, nên đường tích hợp cần được thử thật.

Sau khi chọn được tổ hợp, lưu phiên bản bằng cơ chế thống nhất của dự án như version catalog, dependency management hoặc lockfile. Không dùng version động cho một quyết định cần build có thể tái lập.

## 8. Đánh giá sự khớp giữa schema, kiểu Java và TypeHandler

Một DSL mô hình hóa cột bằng generic type có thể giảm lỗi viết code, nhưng không xác nhận schema đang chạy giống mô hình Java.

Các điểm cần kiểm tra:

| Nhóm dữ liệu | Vấn đề tương thích điển hình |
| --- | --- |
| Số | Phạm vi giá trị, wrapper, precision và scale |
| Boolean | Kiểu cột vật lý và cách driver chuyển đổi |
| Thời gian | Múi giờ, kiểu cột và kiểu Java được chọn |
| Enum | Tên enum, mã lưu trong DB và handler tương ứng |
| JSON hoặc kiểu riêng | Driver type, cast trong SQL hoặc handler tùy biến |
| Nullable | Phân biệt bỏ điều kiện, bind NULL và dùng IS NULL |

Cũng cần phân biệt các loại metadata có tên gần nhau, như `java.sql.JDBCType` trong mô hình DSL với `org.apache.ibatis.type.JdbcType` trong cấu hình MyBatis. Việc chuyển thư viện có thể yêu cầu điều chỉnh nơi khai báo, không chỉ đổi import cho biên dịch qua.

Một kiểu Java được DSL chấp nhận ở compile time chưa chứng minh JDBC driver bind và đọc kiểu đó đúng trên hệ quản trị mục tiêu.

## 9. Đánh giá ngữ nghĩa SQL động và các trường hợp biên

Thư viện có thể có quy tắc riêng về điều kiện tùy chọn, list rỗng và trường hợp mọi điều kiện bị loại. Các quy tắc này có thể khác code MyBatis hiện tại hoặc thay đổi giữa phiên bản thư viện.

Trước khi chọn, phải có câu trả lời rõ cho các tình huống:

| Đầu vào hoặc trạng thái | Câu hỏi cần giải quyết |
| --- | --- |
| Giá trị lọc null | Bỏ điều kiện, bind NULL, dùng IS NULL hay báo lỗi? |
| Danh sách IN rỗng | Báo lỗi, trả không có hàng hay dùng một quy tắc khác? |
| Tất cả bộ lọc tùy chọn bị bỏ | SELECT được phép đọc toàn bộ hay phải bị chặn? |
| UPDATE không còn trường cần sửa | Có chặn trước khi tạo SQL không hợp lệ? |
| DELETE không còn WHERE | Có cơ chế bảo vệ và cơ chế đó được cấu hình ra sao? |
| Boolean false | Có giữ điều kiện hay nhầm thành không có bộ lọc? |
| Alias trong JOIN | Có được giữ đúng khi render và map không? |

Không đổi hành vi cũ một cách vô tình chỉ vì DSL có một phương thức tên tương tự helper hiện tại. Hãy kiểm thử bằng dữ liệu mà các cách diễn giải khác nhau cho kết quả khác nhau.

Các phần SQL thô, tên cột động hoặc biểu thức tùy biến cũng cần được xem xét. Một thư viện hỗ trợ bind dữ liệu không làm mọi chuỗi SQL do ứng dụng truyền vào đều trở nên an toàn hoặc đúng cú pháp.

## 10. Kiểm tra dialect và tính năng thực sự sử dụng

“Có hỗ trợ SELECT” là tiêu chí quá rộng. Một thử nghiệm nên bao gồm những đặc tính mà module cần:

- JOIN theo các kiểu thực tế đang sử dụng.
- GROUP BY, HAVING, subquery hoặc CTE nếu có.
- Phân trang theo dialect mục tiêu.
- Generated keys hoặc dữ liệu trả về từ DML nếu nghiệp vụ cần.
- Nhiều collection hoặc projection có alias.
- Batch, giới hạn bind parameter và insert nhiều hàng nếu có tải lớn.

DSL không nhất thiết cung cấp đầy đủ mọi đặc tính của hệ quản trị. Nếu vẫn phải chèn nhiều raw SQL để hoàn thành các truy vấn chính, lợi ích về kiểu và khả năng bảo trì có thể thấp hơn dự kiến.

Không kết luận hiệu năng từ nơi chứa SQL. So sánh SQL cuối cùng, kiểu tham số bind, số statement và execution plan với phương án hiện tại. Hai cách viết Java khác nhau có thể tạo cùng SQL; hai DSL nhìn tương tự có thể tạo những câu lệnh khác đáng kể.

## 11. Đánh giá mã sinh và quy trình nâng cấp

Nếu dùng generator, dependency không chỉ ảnh hưởng runtime mà còn ảnh hưởng mã nguồn được tạo.

Ví dụ một support class có thể dùng `SqlTable` ở mẫu này và `AliasableSqlTable` ở mẫu khác. Constructor hoặc API helper được generator tạo phải tồn tại trong thư viện mà ứng dụng biên dịch và chạy.

Một thử nghiệm nên thực hiện trọn vòng:

1. Sinh mã từ schema hoặc cấu hình đại diện.
2. Biên dịch với dependency được chọn.
3. Chạy truy vấn qua mapper thật.
4. Sinh lại và quan sát diff.
5. Xác nhận phần tùy biến của ứng dụng không bị ghi đè ngoài ý muốn.

Không mặc định phiên bản generator và runtime bắt buộc có số giống nhau; phải theo ma trận tương thích hoặc hợp đồng API của công cụ. Điều cần chứng minh là đầu ra generator dùng được với runtime đã chọn.

Giữ truy vấn nghiệp vụ hoặc helper tùy biến ở vị trí có chiến lược bảo toàn khi regenerate. Một thư viện đem lại ít lợi ích nếu mỗi lần nâng cấp đều cần sửa tay nhiều file được sinh.

## 12. Làm một thử nghiệm nhỏ có tiêu chí chấp nhận

Chọn một truy vấn đủ đại diện nhưng chưa cần chuyển toàn bộ module. Ví dụ tìm sản phẩm có danh mục, giá tối thiểu, trạng thái Boolean và phân trang.

So sánh hai phương án trên cùng dữ liệu:

| Tiêu chí | Phương án hiện tại | Phương án dùng DSL |
| --- | --- | --- |
| SQL và số statement | Ghi nhận làm mốc | Đối chiếu cấu trúc và phạm vi dữ liệu |
| Hành vi null và list rỗng | Ghi rõ hợp đồng | Xác nhận giữ hoặc chủ động đổi hợp đồng |
| Mapping và TypeHandler | Xác nhận đang dùng | Thử với mapper thật |
| Generated keys nếu có | Ghi nhận cách nhận khóa | Kiểm tra đúng object và đúng thời điểm |
| Dependency runtime | Chụp graph trước | Chụp graph sau và giải thích chênh lệch |
| Khả năng đọc và sửa | Thử một thay đổi điển hình | Đánh giá có giảm bước sửa và lỗi không |
| Build và đóng gói | Dùng cấu hình triển khai | Chạy đúng JDK, classpath và tài nguyên cần thiết |

Tiêu chí hoàn thành nên cụ thể, ví dụ:

- Cùng đầu vào trả cùng tập dữ liệu và thứ tự đã yêu cầu.
- Không tăng số truy vấn ngoài thiết kế.
- Dữ liệu vẫn được bind, không nối vào SQL.
- Không có xung đột runtime hoặc API đã biết trong phạm vi thử nghiệm.
- Mã sinh và mã viết tay có ranh giới bảo trì rõ.
- Lợi ích lặp lại được ở những truy vấn tương tự, không chỉ ở một ví dụ trình diễn.

Không cần viết lại hàng chục mapper trước khi biết thư viện có đáp ứng được các ranh giới cơ bản đó hay không.

## 13. Xem xét khả năng vận hành và bảo trì dependency

Ngoài tính năng, ghi nhận:

- Nguồn artifact và cách đưa vào kho nội bộ hoặc pipeline hiện có.
- License theo quy trình đánh giá của dự án.
- Tình trạng bảo trì, tài liệu và cách công bố thay đổi không tương thích.
- Kết quả quét dependency trong công cụ của tổ chức.
- Khả năng tái lập build khi không dựa vào bản snapshot hoặc version động.
- Người chịu trách nhiệm cập nhật và xử lý thay đổi API.

Một cảnh báo từ công cụ cần được đánh giá theo artifact, phiên bản và phạm vi sử dụng thực tế. Không bỏ qua nó chỉ vì “đây chỉ là thư viện tạo SQL”, nhưng cũng không suy diễn rằng mọi dependency bổ sung đều tạo cùng mức rủi ro.

Đánh giá kích thước và dependency transitive bằng graph thực tế. Một DSL nhỏ có thể chỉ thêm ít artifact; một giải pháp tổng quát có thể kéo thêm nhiều thành phần mà module không dùng. Cần đo sự thay đổi thay vì mặc định rằng thêm thư viện luôn nặng hoặc luôn không đáng kể.

## 14. Ghi quyết định cùng phương án quay lại

Một bản ghi quyết định ngắn có thể gồm:

| Mục | Nội dung cần lưu |
| --- | --- |
| Vấn đề | Những khó khăn cụ thể của truy vấn hoặc mã hiện tại |
| Lựa chọn | Thư viện, artifact và phiên bản đã kiểm chứng |
| Tổ hợp tương thích | JDK, MyBatis, tích hợp Spring, driver và DB đã thử |
| Phạm vi dùng | Loại truy vấn áp dụng, nơi vẫn dùng XML hoặc annotation |
| Bằng chứng | Build, kiểm thử, SQL mẫu và kết quả thử nghiệm |
| Giới hạn | Tính năng chưa hỗ trợ hoặc cần raw SQL |
| Nâng cấp | Cách quản lý version, generator và kiểm tra lại |
| Phương án thay thế | Có thể giữ Mapper interface và chuyển statement về cách nào |

Có thể áp dụng DSL cho một nhóm truy vấn và tiếp tục dùng XML ở nhóm khác. Một quyết định có phạm vi rõ thường dễ bảo trì hơn việc yêu cầu mọi câu SQL phải đi qua cùng thư viện bất kể độ phù hợp.

Khi thiết kế được, giữ lớp service phụ thuộc vào hợp đồng repository hoặc Mapper phù hợp với ứng dụng, thay vì làm lộ chi tiết DSL ở mọi tầng. Điều đó giảm phạm vi sửa khi cần thay cách dựng SQL, nhưng không cần thêm abstraction nếu nó chỉ chuyển tiếp lời gọi mà không mang lại lợi ích thực tế.

## 15. Dấu hiệu chưa nên đưa vào phạm vi rộng

| Dấu hiệu | Điều cần hoàn tất trước |
| --- | --- |
| Chưa biết dependency runtime đã resolve | Quan sát graph và sản phẩm đóng gói |
| Ví dụ chỉ chạy trên JDK khác môi trường triển khai | Xác nhận bytecode và runtime mục tiêu |
| Chỉ có test tạo chuỗi | Thêm đường bind, mapping và dialect thật |
| Cần ép nhiều version nhưng chưa rõ lý do | Xác minh hợp đồng API giữa các artifact |
| Không rõ list rỗng hoặc WHERE bị loại sẽ làm gì | Xác định ngữ nghĩa và ca kiểm thử |
| Generator tạo API không có trong runtime | Chọn lại tổ hợp hoặc cấu hình sinh mã |
| Truy vấn chính vẫn cần nhiều chuỗi raw khó đọc | So sánh lại với XML hoặc builder hiện có |
| Lợi ích chỉ được mô tả bằng sở thích cú pháp | Đo một thay đổi bảo trì cụ thể |

## 16. Những điểm cần nhớ

Chọn DSL bổ sung là chọn cả một hợp đồng dependency và tích hợp. Bắt đầu từ vấn đề thực tế, quan sát phiên bản đã resolve, kiểm tra JDK cùng API runtime và thử các ngữ nghĩa truy vấn quan trọng trên mapper thật.

Một quyết định tốt có bằng chứng ở phạm vi đủ nhỏ để kiểm soát: SQL đúng, bind đúng, mapping đúng, dependency tương thích và lợi ích bảo trì rõ. Sau khi có bằng chứng đó, mở rộng từng nhóm truy vấn theo cùng tiêu chí sẽ đáng tin cậy hơn việc thêm thư viện rồi mặc định mọi phần còn lại đã tương thích.