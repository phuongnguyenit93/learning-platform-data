# Chuyển lỗi truy cập dữ liệu sang DataAccessException

Trong ứng dụng Spring, MyBatis-Spring có thể chuyển nhiều lỗi phát sinh khi chạy Mapper sang hệ exception `DataAccessException` của Spring. Nhờ đó, service có thể xử lý một nhóm lỗi như trùng khóa hoặc lỗi kết nối mà không phải phụ thuộc trực tiếp vào mã lỗi JDBC của từng hệ quản trị cơ sở dữ liệu.

Cơ chế này chủ yếu nằm trên đường thực thi qua `SqlSessionTemplate` và bộ dịch `MyBatisExceptionTranslator`. Nó không sửa câu SQL bị lỗi, không tự quyết định cách phản hồi nghiệp vụ và không bảo đảm mọi exception ở mọi vị trí đều được chuyển thành cùng một loại.

## 1. Vì sao cần một hệ exception thống nhất?

Một lỗi truy cập dữ liệu có thể xuất hiện qua nhiều lớp:

```text
Cơ sở dữ liệu báo lỗi
    --> JDBC driver tạo SQLException
    --> MyBatis bọc ngữ cảnh thực thi
    --> MyBatis-Spring dịch lỗi
    --> service nhận DataAccessException phù hợp
```

Nếu service chỉ phụ thuộc mã lỗi hoặc thông báo của một driver, mã nghiệp vụ dễ trở nên khó thay đổi và khó kiểm thử. Ví dụ cùng một tình huống trùng khóa, hai cơ sở dữ liệu có thể cung cấp mã vendor khác nhau.

Spring tổ chức lỗi truy cập dữ liệu thành các nhóm có ý nghĩa tương đối ổn định. Các thư viện tích hợp có thể sử dụng hệ này để ứng dụng có một cách phân loại lỗi nhất quán hơn.

Tuy nhiên, sự nhất quán đó không loại bỏ mọi khác biệt giữa cơ sở dữ liệu. Một loại lỗi cụ thể vẫn phụ thuộc thông tin driver cung cấp và chiến lược dịch đang được dùng.

## 2. DataAccessException là gì?

`org.springframework.dao.DataAccessException` là lớp gốc của hệ exception truy cập dữ liệu của Spring. Đây là một runtime exception, nên mã gọi không bắt buộc khai báo `throws` cho mỗi phương thức repository hoặc service.

Một phần của hệ phân cấp có thể hình dung như sau:

```text
DataAccessException
    +-- NonTransientDataAccessException
    |       +-- DataIntegrityViolationException
    |       |       +-- DuplicateKeyException
    |       +-- các nhóm lỗi không mang tính tạm thời khác
    |
    +-- TransientDataAccessException
    |       +-- các nhóm lỗi có thể liên quan đến tình trạng tạm thời
    |
    +-- các nhóm khác theo phân loại của Spring
```

Không cần nhớ toàn bộ cây kế thừa để sử dụng. Điều quan trọng là xử lý ở mức đủ cụ thể cho quyết định của ứng dụng, đồng thời giữ nguyên nguyên nhân gốc để chẩn đoán.

Tên nhóm transient không phải lời hứa “cứ thử lại là thành công”. Nó là tín hiệu phân loại, còn việc có retry hay không vẫn phụ thuộc đơn vị công việc, tính lặp an toàn và trạng thái giao dịch.

## 3. Luồng dịch lỗi trong MyBatis-Spring

Mapper được Spring quản lý thường gọi thông qua `SqlSessionTemplate`. Khi phần thực thi MyBatis ném lỗi thuộc dạng mà cơ chế dịch nhận diện, template có thể chuyển lỗi cho `MyBatisExceptionTranslator`.

```text
Service
    |
    +-- Mapper proxy
            |
            +-- SqlSessionTemplate
                    |
                    +-- MyBatis / JDBC phát sinh lỗi
                    |
                    +-- MyBatisExceptionTranslator
                            |
                            +-- SQLException translator của Spring
                            |
                            +-- DataAccessException hoặc loại phù hợp
```

Với lỗi SQL, translator xem thông tin lỗi JDBC, chẳng hạn mã lỗi, SQLState hoặc kiểu exception theo chiến lược được cấu hình. Từ đó, nó cố gắng phân loại lỗi vào một exception Spring tương ứng.

Nếu không có một loại cụ thể phù hợp, ứng dụng có thể nhận exception tổng quát hơn. Với lỗi nội bộ MyBatis không thể phân loại như lỗi SQL cụ thể, `MyBatisSystemException` là một dạng có thể xuất hiện trên đường dịch của MyBatis-Spring.

Không nên chỉ nhìn tên exception ngoài cùng rồi bỏ qua chuỗi nguyên nhân. Các chi tiết về statement, lỗi driver và ràng buộc bị vi phạm thường vẫn nằm trong exception hoặc nguyên nhân được giữ lại.

## 4. Cần đi qua hạ tầng tích hợp đúng cách

Với cấu hình thông thường:

```java
@Configuration
@MapperScan(
        basePackages = "example.persistence.mapper",
        sqlSessionTemplateRef = "appSqlSessionTemplate"
)
public class MapperConfig {

    @Bean("appSqlSessionTemplate")
    public SqlSessionTemplate appSqlSessionTemplate(
            @Qualifier("appSqlSessionFactory")
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory);
    }
}
```

Đoạn mã giả định `appSqlSessionFactory` đã được tạo và dùng đúng nguồn dữ liệu. Các lớp cấu hình tương ứng thuộc Spring và MyBatis-Spring; Mapper được inject sẽ dùng template đã chỉ định.

`SqlSessionTemplate` thông thường đã có cơ chế dịch exception mặc định. Không cần thêm `@Repository` vào từng Mapper interface chỉ để khiến đường thực thi qua template có khả năng dịch lỗi.

Nếu service tự mở một `SqlSession` trực tiếp từ factory rồi gọi Mapper theo đường riêng, không nên kỳ vọng mọi hành vi của `SqlSessionTemplate` tự được áp dụng. Trong ứng dụng Spring, ưu tiên dùng Mapper được container quản lý để giữ nhất quán việc quản lý phiên, giao dịch và exception.

Khi dùng MyBatis Spring Boot starter, các thành phần tương ứng có thể được tự cấu hình. Cần kiểm tra factory/template mà Mapper thực sự sử dụng, thay vì thêm một bean template tùy chỉnh nhưng không liên kết Mapper tới bean đó.

## 5. Những nhóm lỗi thường gặp

| Tình huống | Loại Spring có thể gặp | Cách diễn giải |
|---|---|---|
| Vi phạm khóa duy nhất | `DuplicateKeyException` hoặc nhóm vi phạm toàn vẹn rộng hơn | Không thể insert/update vì ràng buộc dữ liệu |
| Vi phạm khóa ngoại, `NOT NULL` hoặc ràng buộc khác | `DataIntegrityViolationException` | Dữ liệu hoặc thứ tự thao tác không thỏa ràng buộc |
| SQL không hợp lệ hoặc tham chiếu cấu trúc không phù hợp | `BadSqlGrammarException` trong các trường hợp được nhận diện | Kiểm tra SQL, tên bảng/cột và sự phù hợp schema |
| Không lấy được kết nối | Nhóm lỗi tài nguyên, có thể gồm `CannotGetJdbcConnectionException` | Kiểm tra nguồn dữ liệu, pool, driver và khả năng kết nối |
| Hết thời gian thực thi truy vấn | `QueryTimeoutException` khi được nhận diện | Xem timeout, khóa và thời gian thực thi SQL |
| Không lấy được khóa hoặc xung đột đồng thời | Các nhóm như `CannotAcquireLockException` tùy thông tin lỗi | Xem giao dịch, thứ tự khóa và khả năng thử lại |
| Lỗi MyBatis không phân loại được thành lỗi SQL cụ thể | Có thể là `MyBatisSystemException` | Đọc nguyên nhân gốc, ánh xạ, kiểu tham số và cấu hình |

Bảng mô tả các khả năng thường gặp, không phải ánh xạ tuyệt đối giữa mọi mã lỗi cơ sở dữ liệu và một lớp Java duy nhất. Không viết mã nghiệp vụ dựa trên giả định rằng mọi driver đều phân loại một ràng buộc theo cùng một subclass chi tiết.

`DuplicateKeyException` là một trường hợp cụ thể trong nhóm `DataIntegrityViolationException`. Nếu bắt lớp cha trước, nhánh xử lý lớp con phía sau sẽ không có ý nghĩa; trong Java, thứ tự các khối `catch` cũng phải phù hợp với quan hệ kế thừa.

## 6. Ví dụ chuyển lỗi trùng mã thành lỗi nghiệp vụ

Giả sử bảng `product` có ID được cơ sở dữ liệu tạo và ràng buộc duy nhất trên trường nghiệp vụ `code`. Mapper insert không nhận ID từ người gọi:

```java
public interface ProductMapper {
    int insert(@Param("code") String code,
               @Param("name") String name);
}
```

```xml
<mapper namespace="example.persistence.mapper.ProductMapper">
    <insert id="insert">
        INSERT INTO product (code, name)
        VALUES (#{code}, #{name})
    </insert>
</mapper>
```

Service có thể chuyển một lỗi dữ liệu đã được phân loại sang lỗi của miền nghiệp vụ:

```java
public class ProductCodeAlreadyExistsException extends RuntimeException {
    public ProductCodeAlreadyExistsException(String code, Throwable cause) {
        super("Mã sản phẩm đã tồn tại: " + code, cause);
    }
}
```

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional
    public void create(String code, String name) {
        try {
            productMapper.insert(code, name);
        } catch (DuplicateKeyException ex) {
            throw new ProductCodeAlreadyExistsException(code, ex);
        }
    }
}
```

`DuplicateKeyException` thuộc `org.springframework.dao`; các annotation service và transaction thuộc Spring. Ví dụ giả định lỗi trùng khóa của statement này được nhận diện đúng và ràng buộc nghiệp vụ cần xử lý là mã sản phẩm.

Nếu statement có nhiều ràng buộc duy nhất với ý nghĩa khác nhau, không gán mọi lỗi trùng khóa thành “mã sản phẩm đã tồn tại”. Cần phân loại dựa trên hợp đồng của thao tác và thông tin ràng buộc đáng tin cậy mà ứng dụng có thể sử dụng.

Giữ `cause` giúp tầng vận hành còn truy được lỗi gốc. Tầng API có thể ánh xạ lỗi nghiệp vụ sang phản hồi phù hợp, nhưng không cần đưa SQL, thông tin schema hoặc toàn bộ stack trace vào thông báo cho người dùng cuối.

## 7. Dịch exception và rollback liên quan thế nào?

`DataAccessException` là runtime exception. Khi nó truyền ra ngoài phương thức được quản lý bởi proxy `@Transactional`, quy tắc rollback mặc định của Spring thường áp dụng.

```java
@Transactional
public void createProductAndAudit(...) {
    productMapper.insert(...);
    auditMapper.insert(...); // Nếu lỗi runtime truyền ra, giao dịch rollback.
}
```

Điều này giả định hai Mapper dùng đúng tài nguyên giao dịch và cơ sở dữ liệu hỗ trợ giao dịch cho các thao tác đó. Exception translation không sửa được việc một Mapper đang dùng nguồn dữ liệu khác transaction manager.

### 7.1. Bắt rồi nuốt lỗi có thể thay đổi kết quả giao dịch

```java
@Transactional
public void create(...) {
    try {
        productMapper.insert(...);
    } catch (DataAccessException ex) {
        // Chỉ ghi log rồi trả về bình thường.
    }
}
```

Nếu mã che mất tín hiệu thất bại, proxy giao dịch có thể không có cùng căn cứ để rollback như khi lỗi được truyền ra. Trạng thái thực tế còn phụ thuộc lỗi và hành vi của cơ sở dữ liệu; một số lỗi SQL có thể làm giao dịch không còn tiếp tục được.

Không nên biến “bắt được exception” thành “giao dịch vẫn khỏe và có thể chạy tiếp mọi statement”. Cần chọn rõ: làm cả đơn vị công việc thất bại, đánh dấu rollback hoặc thiết kế một ranh giới giao dịch khác phù hợp.

### 7.2. Bọc thành checked exception cần xem lại rollback

Nếu chuyển `DataAccessException` thành một checked exception, quy tắc rollback mặc định có thể khác. Khi nghiệp vụ muốn checked exception đó làm rollback, khai báo quy tắc cụ thể như `rollbackFor` cho loại lỗi cần thiết.

Không thêm quy tắc rollback rộng chỉ để che một cấu hình sai nguồn dữ liệu. Trước tiên phải bảo đảm các thao tác cùng tham gia giao dịch mong muốn.

## 8. Không dùng chuỗi thông báo làm hợp đồng chính

Một cách xử lý mong manh là:

```java
if (ex.getMessage().contains("duplicate")) {
    // Xem đây là lỗi trùng mã.
}
```

Thông báo có thể đổi theo driver, phiên bản, ngôn ngữ hoặc lớp bọc exception. Một từ trong thông báo cũng không đủ xác định ràng buộc nghiệp vụ nào đã bị vi phạm.

Ưu tiên dùng kiểu exception đã được phân loại cho quyết định tổng quát. Nếu cần phân biệt ràng buộc cụ thể, thiết kế một lớp xử lý ở tầng persistence dựa trên thông tin có cấu trúc hoặc quy ước được kiểm chứng cho hệ quản trị đang sử dụng.

Service không nên rải việc phân tích SQLState, mã vendor và tên constraint ở nhiều nơi. Cô lập chi tiết đó giúp thay đổi driver hoặc schema dễ kiểm soát hơn.

## 9. Không phải mọi lỗi Mapper đều là lỗi SQL được dịch

Các tình huống sau cần được phân biệt:

- Không tìm thấy statement do namespace hoặc ID sai.
- Tham số thiếu tên hoặc dùng biểu thức SQL động không phù hợp.
- Ánh xạ kết quả không khớp constructor hoặc kiểu thuộc tính.
- Mã Java ở service tự ném `NullPointerException`.
- Lỗi xảy ra trước khi lời gọi đi vào phần thực thi của template.

Một số lỗi MyBatis đi qua cơ chế dịch có thể thành `MyBatisSystemException`; một số lỗi ở đường thực thi khác có thể giữ nguyên dạng. Không nên viết hợp đồng “mọi lỗi từ phương thức service gọi Mapper đều là `DataAccessException`”.

Tương tự, một `UPDATE` trả số hàng bằng 0 không tự trở thành exception. Service phải diễn giải kết quả đó theo nghiệp vụ nếu “không cập nhật được hàng nào” là thất bại.

Với truy vấn đơn không có kết quả, MyBatis có thể trả `null` theo API và cách ánh xạ được dùng. Không tự giả định nó luôn ném cùng loại exception như một API truy vấn đơn của thư viện khác.

## 10. Retry cần một chính sách riêng

Một lỗi thuộc nhóm tạm thời có thể gợi ý khả năng thử lại, nhưng retry phải được thiết kế ở cấp đơn vị công việc:

- Xác định giao dịch hiện tại đã cần rollback hay chưa.
- Nếu thử lại, dùng ranh giới giao dịch phù hợp thay vì tiếp tục tùy tiện trên một giao dịch đã lỗi.
- Giới hạn số lần thử và có thời gian chờ phù hợp với loại lỗi.
- Kiểm tra tính lặp an toàn của các tác động như ghi đơn, gửi sự kiện hoặc gọi hệ thống khác.
- Không retry lỗi SQL sai cấu trúc hoặc lỗi trùng ràng buộc chỉ vì tất cả đều cùng là `DataAccessException`.

Đặc biệt, sau lỗi kết nối ở giai đoạn commit, ứng dụng có thể cần làm rõ trạng thái hoàn tất trước khi lặp lại một thao tác có tác dụng phụ. Một tên exception tổng quát chưa đủ để quyết định chạy lại toàn bộ lời gọi.

## 11. Khi nào cần tùy chỉnh translator?

Cấu hình mặc định thường là điểm khởi đầu phù hợp. Chỉ cân nhắc tùy chỉnh khi đã có lỗi thực tế không được phân loại đúng hoặc khi dự án cần một chiến lược JDBC translation cụ thể.

`SqlSessionTemplate` có thể nhận một `PersistenceExceptionTranslator` phù hợp khi được khởi tạo. `MyBatisExceptionTranslator` là triển khai của MyBatis-Spring phục vụ đường tích hợp này.

Khi thay thế hoặc tùy chỉnh, cần giữ các nguyên tắc:

- Không làm mất exception gốc và thông tin chẩn đoán cần thiết.
- Chỉ dịch các loại lỗi mà translator nhận diện; không gán mọi runtime exception vào một lỗi nghiệp vụ chung.
- Kiểm tra loại exception đầu ra bằng driver và schema thực tế.
- Đảm bảo Mapper thực sự dùng template có translator đã cấu hình.

Không tạo một translator tùy chỉnh ở service chỉ để bọc tất cả lỗi thành một thông báo “lỗi cơ sở dữ liệu”. Cách đó làm giảm khả năng phân biệt lỗi lập trình, lỗi ràng buộc và lỗi hạ tầng.

## 12. Kiểm thử hành vi dịch lỗi

Một kiểm thử tích hợp nên dùng Mapper thật, template thật và cơ sở dữ liệu đại diện cho môi trường triển khai. Có thể kiểm tra các kịch bản:

| Kịch bản | Điều cần xác nhận |
|---|---|
| Insert trùng khóa nghiệp vụ | Exception thuộc nhóm dữ liệu mong muốn và nguyên nhân gốc còn được giữ |
| Vi phạm khóa ngoại hoặc `NOT NULL` | Không bị diễn giải nhầm thành lỗi trùng mã nghiệp vụ |
| Lỗi ở lần ghi thứ hai trong một service giao dịch | Lần ghi đầu được rollback khi lỗi truyền ra theo chính sách |
| Mapper dùng XML sai namespace | Chẩn đoán được lỗi cấu hình, không che thành lỗi nghiệp vụ chung |
| Service chuyển lỗi dữ liệu thành runtime exception nghiệp vụ | Phản hồi đúng và quy tắc rollback vẫn đáp ứng yêu cầu |

Nếu môi trường kiểm thử dùng một hệ quản trị khác môi trường thật, đừng chỉ kiểm tra lớp exception chi tiết ở hệ thử rồi coi đó là bảo đảm cho driver triển khai. Hãy kiểm chứng phần phân loại quan trọng trên hệ đại diện phù hợp.

Không mock Mapper để ném sẵn `DuplicateKeyException` rồi xem đó là bằng chứng MyBatis-Spring dịch đúng lỗi JDBC. Mock hữu ích cho logic service; cơ chế dịch cần một phép thử đi qua tầng truy cập dữ liệu thực tế.

## 13. Cách sử dụng trong ứng dụng

Để Mapper đi qua MyBatis-Spring, xử lý một số lỗi dữ liệu cụ thể khi nghiệp vụ có quyết định rõ ràng và giữ nguyên nguyên nhân gốc. Những lỗi cần làm toàn bộ đơn vị công việc thất bại nên được truyền qua ranh giới giao dịch theo chính sách đã chọn.

`DataAccessException` giúp thống nhất ngôn ngữ xử lý lỗi giữa các công nghệ truy cập dữ liệu. Giá trị của nó nằm ở việc phân loại và giữ ngữ cảnh, còn quyết định thông báo gì, rollback thế nào và có thử lại hay không vẫn cần được thiết kế theo hành vi thực tế của ứng dụng.
