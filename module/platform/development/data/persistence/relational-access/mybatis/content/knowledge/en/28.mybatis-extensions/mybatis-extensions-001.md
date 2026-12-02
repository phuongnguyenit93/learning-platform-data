# Những trường hợp cần mở rộng thay vì cấu hình sẵn có

MyBatis cung cấp nhiều khả năng qua SQL, `resultMap`, SQL động, setting, TypeHandler có sẵn và cơ chế tích hợp Spring. Chỉ nên viết phần mở rộng khi đã xác định một hành vi cần thiết mà những công cụ đó chưa diễn tả được rõ ràng hoặc nhất quán.

Mở rộng không chỉ là viết interceptor. Có thể cần một `TypeHandler`, `ObjectFactory`, `LanguageDriver`, cache tùy chỉnh hoặc một điểm mở rộng khác. Chọn đúng tầng giúp giữ phạm vi thay đổi nhỏ và tránh vô tình can thiệp vào cache, giao dịch hoặc SQL của toàn ứng dụng.

## 1. Phân biệt sử dụng khả năng có sẵn với mở rộng hành vi

Viết SQL riêng cho một nghiệp vụ là cách sử dụng bình thường của MyBatis, chưa phải lý do để thêm plugin. Tương tự, một `resultMap` tường minh có thể giải quyết tên cột, constructor hoặc quan hệ mà không cần sửa cơ chế ánh xạ.

| Cách làm | Loại thay đổi |
|---|---|
| Thêm `WHERE`, JOIN hoặc SQL động trong Mapper | Mô tả truy vấn nghiệp vụ bằng khả năng sẵn có |
| Đặt `mapUnderscoreToCamelCase` | Cấu hình hành vi được MyBatis hỗ trợ |
| Khai báo alias hoặc ánh xạ constructor | Cấu hình metadata ánh xạ |
| Viết lớp chuyển một kiểu miền riêng sang JDBC | Mở rộng bằng TypeHandler |
| Chặn một điểm thực thi bằng Interceptor | Mở rộng luồng thực thi |
| Viết bộ xử lý ngôn ngữ SQL script mới | Mở rộng cách tạo SQL |

Mục tiêu không phải tránh mọi mã tùy chỉnh. Mục tiêu là không viết một cơ chế tổng quát khi cấu hình trực tiếp đã thể hiện đúng yêu cầu.

## 2. Bắt đầu bằng một khoảng thiếu cụ thể

Trước khi chọn interface để triển khai, mô tả ba điều:

1. Đầu vào và kết quả mong muốn là gì?
2. Hành vi hiện tại thiếu đúng phần nào?
3. Những setting, mapping hoặc API có sẵn nào đã được xem xét?

Ví dụ một mô tả rõ:

```text
Cột VARCHAR lưu mã P, model dùng OrderStatus.PAID.
Cần ghi và đọc hai chiều theo bảng mã nghiệp vụ.
Enum handler mặc định theo tên enum không biểu diễn quy tắc P này.
```

Từ đó có thể chọn TypeHandler. Ngược lại, mô tả “muốn tự động hóa Mapper” quá rộng để quyết định có nên can thiệp Executor, SQL động hay service.

Một nhu cầu xuất hiện trong nhiều statement có thể là dấu hiệu cần dùng chung, nhưng số lần lặp không phải tiêu chí duy nhất. Một quy tắc chuyển đổi nhỏ vẫn nên nằm trong TypeHandler dù chỉ một cột dùng nó; một điều kiện nghiệp vụ lặp ở vài SQL chưa chắc nên trở thành interceptor toàn cục.

## 3. Những trường hợp cấu hình thường đã đủ

### 3.1. Tên cột khác tên thuộc tính

Nếu chỉ khác quy ước dấu gạch dưới:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
```

Hoặc ánh xạ tường minh:

```xml
<resultMap id="productMap" type="example.ProductRow">
    <id property="id" column="product_id"/>
    <result property="displayName" column="product_name"/>
</resultMap>
```

Không cần một interceptor đổi tên mọi cột hoặc một cơ chế reflection riêng cho sự khác biệt này.

### 3.2. Điều kiện truy vấn tùy chọn

```xml
<where>
    <if test="status != null">
        status = #{status}
    </if>
    <if test="minimumPrice != null">
        AND price &gt;= #{minimumPrice}
    </if>
</where>
```

SQL động có sẵn giải quyết việc có/không có điều kiện. Không cần plugin sửa chuỗi SQL sau khi MyBatis đã dựng xong chỉ để thêm một điều kiện thông thường mà Mapper đã biết.

### 3.3. Khác biệt dialect đã có thể chọn bằng statement

Nếu PostgreSQL và SQL Server cần hai cú pháp phân trang, `databaseIdProvider` cùng các statement riêng hoặc `_databaseId` có thể phù hợp.

Không cần tự viết một bộ chuyển đổi toàn bộ SQL giữa các vendor chỉ vì một mệnh đề khác nhau. Provider cũng không thay việc viết đúng các biến thể và kiểm thử từng driver.

### 3.4. Mô hình tạo đối tượng thông thường

Nếu DTO dùng constructor thay vì setter, xem khả năng ánh xạ constructor của `resultMap`. Nếu nhiều cột JOIN tạo association/collection, xem mapping quan hệ có sẵn trước khi viết bộ dựng đồ thị riêng.

Tạo lớp `ObjectFactory` chỉ để gọi một constructor mà mapping chuẩn đã hỗ trợ thường làm cấu hình khó hiểu hơn mà không đem lại một hành vi mới cần thiết.

## 4. Khi nào một TypeHandler là lựa chọn đúng?

TypeHandler phù hợp khi vấn đề nằm ở ranh giới **một giá trị Java ↔ một giá trị JDBC**:

| Nhu cầu | Lý do có thể cần handler riêng |
|---|---|
| Enum có mã nghiệp vụ khác tên/ordinal | Cần bảng chuyển đổi rõ ràng |
| JSON ánh xạ vào model cụ thể | Cần serialization, parse, null và hợp đồng lỗi |
| UUID lưu theo biểu diễn đặc thù | Cần chọn API và kiểu JDBC phù hợp |
| Kiểu riêng của vendor | Cần giữ chi tiết driver ở tầng persistence |

Ví dụ:

```text
OrderStatus.NEW  <--> N
OrderStatus.PAID <--> P
```

Handler giữ quy tắc đó ở một nơi, thay vì mỗi Mapper và service tự chuyển đổi một lần.

Trước khi viết, kiểm tra handler có sẵn và cấu hình kiểu enum mà dự án đang dùng. Nếu handler chuẩn đã đúng hợp đồng, chỉ cần đăng ký hoặc chọn nó.

Đừng đưa một quy trình nghiệp vụ vào TypeHandler. Việc gửi sự kiện, gọi một service khác hoặc chạy thêm truy vấn để quyết định quyền truy cập thường không phải chuyển đổi một giá trị JDBC thuần túy.

## 5. Khi nào cần Interceptor?

Interceptor phù hợp với một hành vi cắt ngang những điểm thực thi MyBatis được hỗ trợ. Các nhóm điểm thường liên quan đến `Executor`, `StatementHandler`, `ParameterHandler` và `ResultSetHandler`.

Những nhu cầu có thể đáng cân nhắc gồm quan sát thời gian theo mapped statement, tích hợp một công cụ theo dõi hoặc một chính sách thực thi dùng chung mà không có setting đáp ứng.

Trước đó, xem logging chuẩn, instrumentation của hạ tầng hoặc một lớp bao ở repository đã đủ chưa. Chỉ muốn nhìn SQL và tham số trong môi trường phát triển chưa chắc cần plugin riêng.

### 5.1. Chọn đúng ý nghĩa quan sát

Nếu đo ở `Executor`, số đo có thể bao gồm cache hoặc thời gian thêm lệnh vào batch, không nhất thiết chỉ là thời gian máy chủ thực thi SQL. Nếu đo ở một điểm JDBC thấp hơn, phạm vi lại khác.

Phần mở rộng cần đặt tên và diễn giải số liệu đúng với điểm nó quan sát. Không dùng một timer ở bất kỳ method nào rồi gọi chung là “thời gian truy vấn cơ sở dữ liệu”.

### 5.2. Giữ nguyên hợp đồng của lời gọi

Một interceptor quan sát không nên nuốt exception, tự commit, đổi kết quả trả về hoặc lặp lại thao tác ghi ngoài chính sách. Nó cần gọi tiếp luồng thực thi theo hợp đồng và giữ nguyên nguyên nhân lỗi.

Nếu can thiệp SQL hoặc tham số, phạm vi rủi ro lớn hơn nhiều. Cần xét cả placeholder, thứ tự bind, cache key, generated keys, batch và những plugin khác đang cùng hoạt động.

## 6. SQL dùng chung như tenant hoặc xóa mềm: cần cân nhắc kỹ

Một nhu cầu phổ biến là tự động thêm tenant hoặc điều kiện chưa xóa vào mọi truy vấn. Không nên bắt đầu bằng phép nối chuỗi đơn giản như “thêm `AND tenant_id = ...` ở cuối SQL”.

SQL có thể có subquery, UNION, alias, JOIN, CTE và nhiều vị trí WHERE khác nhau. Một thay đổi tưởng nhỏ có thể sai cú pháp hoặc đổi ý nghĩa truy vấn.

Trước khi mở rộng, xem các lựa chọn:

- Viết điều kiện tường minh ở Mapper và dùng fragment để giảm lặp khi phù hợp.
- Tổ chức view, nguồn dữ liệu hoặc cơ chế bảo vệ ở cơ sở dữ liệu theo thiết kế hệ thống.
- Dùng một giải pháp phân tích/biến đổi SQL đã được đánh giá nếu nhu cầu thực sự là chính sách diện rộng.

Nếu vẫn chọn plugin, cần có hợp đồng về những dạng SQL được hỗ trợ và cách xử lý dạng không nhận diện được. Phải bảo đảm tenant có mặt trong logic tạo cache key phù hợp; sửa SQL quá muộn sau khi một cache key không chứa ngữ cảnh cần thiết đã được tạo có thể dẫn tới tái sử dụng dữ liệu sai.

Đây là ví dụ phần mở rộng cần đánh giá theo cả chuỗi xử lý, không chỉ xác nhận câu SQL cuối cùng chạy được ở một Mapper đơn giản.

## 7. Các điểm mở rộng khác và phạm vi của chúng

| Điểm mở rộng | Khi có thể cần | Nên kiểm tra trước |
|---|---|---|
| `ObjectFactory` | Có quy tắc tạo đối tượng đặc biệt mà cơ chế mặc định không đáp ứng | Constructor/resultMap có sẵn |
| `ObjectWrapperFactory` | Có mô hình truy cập thuộc tính đặc biệt cần tích hợp | JavaBean, Map và mapping chuẩn |
| `ReflectorFactory` | Có yêu cầu đặc thù ở cơ chế metadata reflection | Khả năng reflection mặc định và hợp đồng model |
| `LanguageDriver` | Cần hỗ trợ một ngôn ngữ hoặc cách xử lý SQL script khác | XML dynamic SQL hoặc SQL provider phù hợp |
| `DatabaseIdProvider` tùy chỉnh | Cần nhận diện khả năng DB ngoài ánh xạ vendor thông thường | `VendorDatabaseIdProvider` và phạm vi version được hỗ trợ |
| `Cache` tùy chỉnh | Cần một backend/chính sách cache mà triển khai tích hợp không đáp ứng | Cache cấp một/cấp hai và các thuộc tính có sẵn |

Những điểm này không thể thay cho nhau. Một quy tắc giải mã JSON không nên được giấu trong `ObjectFactory`; một chính sách điều phối giao dịch không nên nằm trong cache.

Mỗi interface mở rộng cần được hiểu theo vòng đời gọi, đối tượng dùng chung và hợp đồng lỗi của nó. Chỉ tìm được một method có thể sửa dữ liệu chưa đủ để chứng minh đó là điểm phù hợp.

## 8. LanguageDriver và SQL provider: chọn theo nhu cầu sinh SQL

Nếu muốn viết một phần SQL bằng Java thay vì XML, các cơ chế SQL provider có thể đáp ứng mà chưa cần một `LanguageDriver` mới.

`LanguageDriver` có ý nghĩa khi cần một cách phân tích hoặc ngôn ngữ script khác để tạo SQL/parameter handling theo hợp đồng MyBatis. Đó là mức mở rộng sâu hơn việc ghép một truy vấn nghiệp vụ.

Trước khi chọn, xác định người sẽ viết và bảo trì truy vấn, công cụ kiểm tra SQL, cách bind tham số và khả năng quan sát SQL cuối. Một ngôn ngữ mới tạo thêm chi phí học tập cùng một nơi có thể phát sinh khác biệt hành vi.

Không tự dựng cơ chế thay thế `${...}` bằng chuỗi rồi coi đã tạo một giải pháp sinh SQL an toàn. Phần mở rộng phải giữ được ranh giới giữa cú pháp SQL và giá trị được bind.

## 9. Cache tùy chỉnh không chỉ là đổi nơi cất dữ liệu

Một backend cache khác có thể cần cân nhắc khi có yêu cầu chia sẻ, giới hạn bộ nhớ hoặc vận hành mà cache tích hợp không đáp ứng. Nhưng triển khai phải giữ đúng hợp đồng lưu, lấy, xóa và phối hợp vòng đời mà MyBatis sử dụng.

Cần xem cả khả năng serialization, giá trị mutable, khóa cache, namespace và thời điểm công bố/làm sạch theo giao dịch. Đưa dữ liệu lên một nơi dùng chung không tự làm mọi nguồn ghi khác biết vô hiệu hóa.

Nếu vấn đề thực tế là một truy vấn chậm, trước hết kiểm tra SQL, index, số hàng và ánh xạ. Thêm cache tùy chỉnh cho một truy vấn chưa được hiểu có thể che chi phí đọc nhưng tạo một bài toán dữ liệu cũ khó kiểm soát hơn.

## 10. Những nhu cầu thường nằm ngoài tầng mở rộng MyBatis

| Nhu cầu | Tầng thường cần xem xét |
|---|---|
| Nhiều DataSource và lựa chọn transaction manager | Cấu hình nguồn dữ liệu/Spring transaction |
| Retry toàn bộ nghiệp vụ khi deadlock | Bộ điều phối và ranh giới giao dịch |
| Ngăn trùng một khóa nghiệp vụ | Unique constraint cùng xử lý kết quả ghi |
| Ngăn lost update | SQL có điều kiện/version và chính sách giao dịch |
| Giảm N+1 | Thiết kế truy vấn, JOIN, đọc tập khóa và resultMap |
| Giới hạn bộ nhớ khi đọc lớn | SQL theo lô/Cursor/driver và cách tiêu thụ dữ liệu |
| Cập nhật trường audit | Service, giá trị mặc định/trigger hoặc cơ chế dùng chung được thiết kế phù hợp |

Có thể có một phần hỗ trợ ở MyBatis, nhưng không nên dùng interceptor làm nơi sở hữu mọi quy tắc của ứng dụng. Đặt logic ở tầng có đủ thông tin và quyền quyết định tương ứng.

Ví dụ plugin retry một lệnh UPDATE không thể tự biết các bước đọc trước đó cần chạy lại hay một sự kiện đã được gửi ra ngoài. Bộ điều phối nghiệp vụ và transaction boundary mới quyết định được đơn vị phải thử lại.

## 11. Điểm mở rộng của starter là công cụ cấu hình

Trong Spring Boot, `ConfigurationCustomizer` và `SqlSessionFactoryBeanCustomizer` có thể giúp đăng ký hoặc cấu hình thành phần mà không cần xây lại factory từ đầu.

Chúng tham gia giai đoạn khởi tạo, không tự trở thành plugin theo từng truy vấn. Nếu nhu cầu chỉ là gọi một setter theo chính sách cấu hình, customizer có thể đủ; nếu nhu cầu là quan sát mỗi lần thực thi, cần một thành phần hành vi tương ứng.

Khi tự tạo factory, những customizer của starter không mặc nhiên được áp dụng vào tất cả factory người dùng cung cấp. Cần làm rõ đường tạo factory và registry nào nhận phần mở rộng.

Tránh đăng ký cùng một plugin/handler qua bean, package scan, XML và customizer cùng lúc mà không có chủ đích. Hành vi chạy hai lần hoặc đăng ký bị ghi đè thường xuất phát từ quyền sở hữu cấu hình không rõ ràng.

## 12. Đánh giá phạm vi trước khi triển khai

Một phần mở rộng có lợi khi hành vi được mô tả được, có ranh giới nhỏ và có thể kiểm chứng. Cần trả lời:

1. Nó tác động tới một cột, một statement, một nhóm Mapper hay mọi factory?
2. Đối tượng có được dùng chung giữa nhiều luồng không?
3. Có thay đổi SQL, parameter binding, cache key hoặc thời điểm thực thi không?
4. Nó giữ nguyên exception, transaction và kết quả của lời gọi như thế nào?
5. Những driver, dialect và phiên bản thư viện nào được hỗ trợ?
6. Khi gặp một trường hợp không hỗ trợ, nó báo lỗi hay tiếp tục theo quy tắc nào?

Nếu câu trả lời đòi hỏi xử lý mọi SQL và mọi transaction nhưng nhu cầu ban đầu chỉ thuộc một Mapper, nên thu hẹp thiết kế trước khi viết mã.

Đừng mở rộng dựa vào chi tiết nội bộ có thể thay đổi khi một API công khai đã đáp ứng được. Phần mở rộng càng phụ thuộc một cấu trúc không được cam kết, chi phí nâng cấp càng khó dự đoán.

## 13. Kiểm chứng phần mở rộng theo tác động thật

| Loại thay đổi | Những phép kiểm quan trọng |
|---|---|
| TypeHandler | Ghi/đọc hai chiều, null, dữ liệu không hợp lệ, driver thật |
| Plugin quan sát | Đúng số lần gọi, đúng phạm vi số đo, không thay kết quả hoặc nuốt lỗi |
| Plugin sửa SQL | SQL động, tham số, JOIN/subquery, cache, batch, nhiều plugin |
| Tạo/bao đối tượng | Constructor, collection, model không hỗ trợ và tính an toàn luồng |
| Ngôn ngữ SQL mới | Parse, bind, SQL cuối và chẩn đoán lỗi |
| Cache | Hit/miss, xóa, serialization, giao dịch và cạnh tranh |

Kiểm thử đơn vị hữu ích cho quy tắc thuần Java. Những tác động đi qua JDBC, cache và transaction cần kiểm thử tích hợp đại diện.

Với phần mở rộng cắt ngang nhiều Mapper, nên có một tập statement đại diện thay vì chỉ một câu SELECT đơn giản. Chạy được ví dụ thuận lợi chưa xác nhận plugin không làm thay đổi các luồng khác.

## 14. Một quy trình quyết định thực tế

Đầu tiên thử mô tả yêu cầu bằng SQL, mapping và setting có sẵn. Nếu còn khoảng thiếu, chọn điểm mở rộng gần nhất với bản chất vấn đề: chuyển đổi giá trị dùng TypeHandler, tạo đối tượng dùng cơ chế tương ứng, hành vi thực thi dùng plugin, ngôn ngữ script dùng LanguageDriver.

Sau đó giới hạn phạm vi đăng ký và viết hợp đồng đầu vào/kết quả/lỗi rõ ràng. Chỉ đưa vào ứng dụng sau khi đã kiểm chứng các đường dữ liệu mà nó tác động.

Một phần mở rộng tốt giải quyết một khoảng thiếu cụ thể và vẫn giữ SQL cùng vòng đời MyBatis dễ hiểu. Nó nên giảm sự phân tán của một quy tắc cần dùng chung, đồng thời giữ các quyết định nghiệp vụ, giao dịch và tính đúng đắn dữ liệu ở đúng tầng.
