# Quản lý phụ thuộc và thứ tự phân tích tài nguyên

Khi một mapper include fragment của mapper khác hoặc tham chiếu resultMap dùng chung, việc đặt đúng `refid` mới giải quyết một phần vấn đề. Tài nguyên chứa định nghĩa còn phải được nạp vào đúng cấu hình, các định danh phải khớp và những phụ thuộc cần phân giải phải có mặt khi MyBatis hoàn thiện statement.

Trong chương **Tái sử dụng SQL** của MYBATIS, quản lý phụ thuộc giúp việc chia sẻ fragment giữ được tính rõ ràng khi ứng dụng có nhiều XML, nhiều module hoặc nhiều SqlSessionFactory. MyBatis vẫn cho phép chủ động viết SQL và ánh xạ dữ liệu Java; quá trình nạp cấu hình là bước nối những định nghĩa đó thành các mapper có thể thực thi.

Bài học dùng ba tài nguyên: một nơi định nghĩa SQL/resultMap chung, một mapper đọc sản phẩm và một mapper báo cáo. Ví dụ SQL phù hợp PostgreSQL. Các đường dẫn tài nguyên được trình bày là cấu trúc minh họa cho ứng dụng, không phải yêu cầu đọc hoặc tạo file ngoài bài học.

## 1. Một tham chiếu tạo ra phụ thuộc gì?

Giả sử:

```xml
<include refid="example.shared.ProductSql.visibleProductQuery"/>
```

Statement đang sử dụng phụ thuộc vào một fragment có định danh đầy đủ đó. Fragment lại có thể include những fragment khác.

Một đồ thị đơn giản:

```text
ProductReadMapper.xml
    → ProductSql.visibleProductQuery
        → ProductSql.productColumns
        → ProductSql.visibleScope

ProductReportMapper.xml
    → ProductSql.visibleProductQuery
    → ProductSql.productViewMap
```

Mũi tên biểu diễn “cần định nghĩa này để xây dựng hoặc sử dụng cấu hình”, không phải một truy vấn SQL phụ chạy cho mỗi hàng.

Các loại phụ thuộc khác nhau gồm:

| Tham chiếu | Phụ thuộc cần xem xét |
|---|---|
| `include refid` | Fragment sql được đăng ký đúng định danh |
| `resultMap="..."` | ResultMap đích có trong cấu hình |
| `extends="..."` | ResultMap nền có thể phân giải |
| `association/collection select="..."` | Statement lấy quan hệ tồn tại và nhận đúng tham số |
| `type`, `resultType`, `javaType` | Lớp hoặc bí danh kiểu Java có thể phân giải |
| `typeHandler` | Handler có thể được tạo và đăng ký phù hợp |
| `cache-ref` nếu sử dụng | Namespace cache được tham chiếu có cấu hình tương ứng |

Không phải mọi loại đều được tra cứu ở cùng một thời điểm. Vì vậy cần phân biệt lỗi nạp cấu hình với lỗi chỉ xuất hiện khi statement hoặc quan hệ thực sự được dùng.

## 2. Phân biệt đường dẫn tài nguyên, namespace và ID

Ví dụ cấu trúc:

```text
src/main/resources/
    mybatis/shared/ProductSql.xml
    mybatis/product/ProductReadMapper.xml
    mybatis/report/ProductReportMapper.xml
```

Có thể khai báo:

```text
Namespace chung: example.shared.ProductSql
Fragment:       visibleProductQuery
Tên đầy đủ:     example.shared.ProductSql.visibleProductQuery
```

Ba loại tên có nhiệm vụ riêng:

| Loại | Ví dụ | Được dùng ở đâu? |
|---|---|---|
| Đường dẫn classpath | `mybatis/shared/ProductSql.xml` | Cấu hình nạp tài nguyên |
| Namespace | `example.shared.ProductSql` | Không gian đăng ký định nghĩa |
| ID cục bộ | `visibleProductQuery` | Tên fragment trong namespace |
| Định danh đầy đủ | `example.shared.ProductSql.visibleProductQuery` | Tham chiếu từ namespace khác |

`refid` không phải đường dẫn file. Đổi tên file không tự sửa namespace, và đổi namespace không tự cập nhật những refid đầy đủ đã được ghi ở nơi khác.

Với cấu trúc resources minh họa, đường dẫn runtime thường không bao gồm phần `src/main/resources/`. Đây là thư mục nguồn để đóng gói, còn cấu hình MyBatis cần chỉ đúng tài nguyên trên classpath của ứng dụng.

## 3. Có bốn bước cần giữ riêng

```text
Phát hiện tài nguyên
    → mở và phân tích XML
    → đăng ký các định nghĩa
    → phân giải phụ thuộc, hoàn thiện statement
```

Một file tồn tại trong source không chứng minh nó có trong bản đóng gói. Một tài nguyên có trong JAR cũng chưa chứng minh pattern nạp mapper của ứng dụng đã chọn nó.

Tương tự, XML đọc được chưa có nghĩa mọi tham chiếu đều có định nghĩa phù hợp trong cùng cấu hình. Và một cấu hình hoàn thiện chưa chứng minh SQL có cú pháp đúng với cơ sở dữ liệu hoặc mọi tham số runtime đều được cung cấp đúng.

| Bước | Ví dụ lỗi |
|---|---|
| Phát hiện | Pattern không bao gồm thư mục shared |
| Phân tích XML | XML không hợp lệ hoặc tên lớp không phân giải được |
| Đăng ký | Trùng định danh giữa các tài nguyên |
| Phân giải | Include hoặc resultMap trỏ tới tên chưa tồn tại |
| Thực thi sau đó | Sai tên tham số, alias SQL hoặc kiểu dữ liệu thực tế |

Việc chẩn đoán nên xác định đang thất bại ở bước nào trước khi đổi thứ tự file.

## 4. MyBatis có cơ chế xử lý một số phụ thuộc đến sau

Không nên mô tả MyBatis như một bộ đọc chỉ xử lý từng dòng một lần rồi từ chối mọi tham chiếu nằm ở tài nguyên đến sau.

Trong quá trình dựng cấu hình, MyBatis có thể giữ lại một số cấu phần chưa hoàn thiện vì thiếu phụ thuộc, chẳng hạn một statement chưa phân giải được fragment include hoặc một resultMap còn thiếu định nghĩa nền. Khi có thêm tài nguyên và ở các bước hoàn thiện cấu hình, những phần này có thể được thử phân giải lại.

Điều này cho phép nhiều trường hợp tham chiếu chéo hoạt động dù tài nguyên sử dụng được phát hiện trước tài nguyên cung cấp.

Tuy nhiên, cơ chế đó không:

- Tự quét toàn bộ classpath để tìm một XML bất kỳ chưa được cấu hình nạp.
- Tự đoán namespace hoặc sửa refid viết sai.
- Chia sẻ định nghĩa giữa hai Configuration độc lập.
- Làm một tên lớp hoặc bí danh kiểu chưa hợp lệ tự trở thành đúng.
- Cung cấp điểm dừng cho một vòng include.

Không nên dựa vào cách đổi tên file thành `00-Shared.xml` như lời giải mặc định cho mọi lỗi tham chiếu. Trước hết phải xác định định nghĩa có thực sự được đăng ký với đúng tên hay không.

## 5. Ví dụ dữ liệu và kiểu kết quả

### 5.1. Schema

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    unit_price NUMERIC(15, 2) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO product (
    product_id, tenant_id, product_name, unit_price, deleted
)
VALUES
    (101, 1, 'Sổ tay', 45000.00, FALSE),
    (102, 1, 'Bút máy', 120000.00, FALSE),
    (103, 1, 'Sản phẩm đã xóa', 80000.00, TRUE),
    (201, 2, 'Sản phẩm tenant khác', 60000.00, FALSE);
```

### 5.2. ProductView

```java
package example.products;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String name;
    private BigDecimal price;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

Ví dụ dùng tên lớp đầy đủ trong XML để hợp đồng không phụ thuộc thêm một bí danh kiểu tự đặt. Nếu dùng type alias trong ứng dụng, việc đăng ký alias trở thành một phần cấu hình cần quản lý trước khi giải quyết tên kiểu.

## 6. Tài nguyên cung cấp SQL chung

Nội dung minh họa của `mybatis/shared/ProductSql.xml`:

```xml
<mapper namespace="example.shared.ProductSql">
    <resultMap id="productViewMap"
               type="example.products.ProductView"
               autoMapping="false">
        <id property="id" column="product_id"/>
        <result property="name" column="product_name"/>
        <result property="price" column="unit_price"/>
    </resultMap>

    <sql id="productColumns">
        p.product_id AS product_id,
        p.product_name AS product_name,
        p.unit_price AS unit_price
    </sql>

    <sql id="visibleScope">
        p.tenant_id = #{tenantId}
        AND p.deleted = FALSE
    </sql>

    <sql id="visibleProductQuery">
        SELECT
        <include refid="example.shared.ProductSql.productColumns"/>
        FROM product p
        WHERE
        <include refid="example.shared.ProductSql.visibleScope"/>
    </sql>
</mapper>
```

Các XML mapper có thể sử dụng khai báo XML/DOCTYPE chuẩn tương ứng khi được đặt trong ứng dụng. Phần trên tập trung vào các định nghĩa bên trong mapper.

Namespace dùng chung này cung cấp fragment và resultMap. Nó không bắt buộc phải có một interface Java cùng tên nếu được dùng như tài nguyên cấu hình XML thuần, không phải một mapper interface để gọi phương thức.

Các nested include đều dùng định danh đầy đủ để giữ đích tham chiếu rõ khi fragment ngoài được sử dụng từ namespace khác.

Hợp đồng của `visibleProductQuery` gồm:

- SQL dùng alias p.
- Caller cung cấp tenantId.
- Projection trả ba nhãn mà productViewMap mong đợi.
- Fragment đã có SELECT, FROM và WHERE.
- Caller muốn bổ sung bộ lọc phải nối thêm điều kiện đúng vị trí.

## 7. Hai tài nguyên sử dụng định nghĩa chung

### 7.1. Mapper đọc theo ID

Interface:

```java
package example.products;

import org.apache.ibatis.annotations.Param;

public interface ProductReadMapper {
    ProductView findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );
}
```

Nội dung minh họa của `mybatis/product/ProductReadMapper.xml`:

```xml
<mapper namespace="example.products.ProductReadMapper">
    <select id="findById"
            resultMap="example.shared.ProductSql.productViewMap">
        <include refid="example.shared.ProductSql.visibleProductQuery"/>
        AND p.product_id = #{id}
    </select>
</mapper>
```

### 7.2. Mapper báo cáo theo giá tối thiểu

Interface:

```java
package example.reports;

import example.products.ProductView;
import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductReportMapper {
    List<ProductView> findAtLeast(
        @Param("tenantId") Long tenantId,
        @Param("minPrice") BigDecimal minPrice
    );
}
```

Nội dung minh họa của `mybatis/report/ProductReportMapper.xml`:

```xml
<mapper namespace="example.reports.ProductReportMapper">
    <select id="findAtLeast"
            resultMap="example.shared.ProductSql.productViewMap">
        <include refid="example.shared.ProductSql.visibleProductQuery"/>
        AND p.unit_price &gt;= #{minPrice}
        ORDER BY p.product_id
    </select>
</mapper>
```

Mapper báo cáo cần minPrice không NULL theo hợp đồng của ví dụ. Đây là dữ liệu runtime; MyBatis không cần có một giá trị minPrice cụ thể lúc đọc tài nguyên XML.

Cả hai mapper phụ thuộc vào ProductSql, còn ProductSql không include ngược statement của hai mapper. Hướng phụ thuộc này giúp nhóm cấu hình dễ phân tích hơn.

## 8. Đăng ký đầy đủ tài nguyên trong MyBatis thuần

Trong phần `mappers` của một cấu hình MyBatis hợp lệ, có thể liệt kê rõ:

```xml
<mappers>
    <mapper resource="mybatis/shared/ProductSql.xml"/>
    <mapper resource="mybatis/product/ProductReadMapper.xml"/>
    <mapper resource="mybatis/report/ProductReportMapper.xml"/>
</mappers>
```

Đây là đoạn cấu hình tài nguyên, đặt trong cấu hình ứng dụng đã có môi trường và data source phù hợp.

Đặt tài nguyên cung cấp trước các tài nguyên sử dụng làm danh sách dễ đọc và thể hiện hướng phụ thuộc. Nhưng sự rõ ràng này không nên được hiểu thành kết luận rằng mọi trường hợp thứ tự ngược đều không được MyBatis hỗ trợ.

Điều kiện cơ bản là tất cả định nghĩa cần thiết được nạp vào cùng Configuration và có thể phân giải khi các statement được hoàn thiện.

### Không đăng ký resource bằng namespace

Ví dụ:

```xml
<mapper resource="example.shared.ProductSql"/>
```

không tự trỏ tới file ProductSql.xml theo namespace. `resource` là đường dẫn tài nguyên classpath. Namespace chỉ được biết khi XML tương ứng được mở và phân tích.

### Không coi source path là classpath path

Đường dẫn `src/main/resources/mybatis/shared/ProductSql.xml` thể hiện vị trí trong source tree. Sau đóng gói, phần cần tìm trên classpath thường là `mybatis/shared/ProductSql.xml` trong ví dụ này.

Một ứng dụng chạy được từ IDE nhưng lỗi trong JAR cần được xem lại tài nguyên đóng gói và cách phát hiện, không chỉ thứ tự tên file trong source.

## 9. Khi tích hợp Spring Boot và MyBatis-Spring

Trong một cấu hình dùng MyBatis Spring Boot Starter, ứng dụng có thể chọn tài nguyên XML bằng một pattern phù hợp, chẳng hạn:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/**/*.xml
```

Pattern minh họa bao gồm cả thư mục shared, product và report của ví dụ. Nó phải phù hợp cấu trúc tài nguyên thật của ứng dụng; không coi một pattern sao chép từ nơi khác là bằng chứng mọi XML cần thiết đã được nạp.

Cần phân biệt:

| Cấu hình | Phạm vi công việc |
|---|---|
| Quét mapper interface | Tìm và đăng ký các interface Java để tạo bean mapper |
| Chọn mapper XML | Tìm các tài nguyên định nghĩa SQL/resultMap |
| Chọn SqlSessionFactory cho mapper | Xác định Configuration và data source mà mapper sử dụng |

Một số cách đăng ký có thể tự tìm XML tương ứng với interface theo quy ước, nhưng không nên dựa vào điều đó để mặc định tài nguyên shared ở một thư mục khác đã được tìm thấy.

Nếu ứng dụng có nhiều factory, có thể cần chỉ rõ mapper thuộc factory nào. Ví dụ annotation minh họa cho một cấu hình đã có bean `catalogSqlSessionFactory`:

```java
@org.mybatis.spring.annotation.MapperScan(
    basePackages = {"example.products", "example.reports"},
    sqlSessionFactoryRef = "catalogSqlSessionFactory"
)
```

Các XML của cả consumer lẫn provider phải được cấp cho chính factory đó. Chỉ scan interface đúng package chưa giải quyết việc factory thiếu fragment.

## 10. Mỗi Configuration có tập định nghĩa riêng

Giả sử ứng dụng có:

```text
catalogSqlSessionFactory
reportingSqlSessionFactory
```

Nếu ProductSql.xml chỉ được nạp vào catalogSqlSessionFactory, một statement thuộc reportingSqlSessionFactory không tự dùng được fragment đó bằng cách ghi refid đầy đủ.

Tên đầy đủ chỉ giải quyết định danh trong phạm vi cấu hình; nó không chuyển định nghĩa giữa các factory.

| Tình huống | Điều cần bảo đảm |
|---|---|
| Một factory, nhiều mapper XML | Tất cả tài nguyên liên quan được nạp vào cấu hình chung |
| Hai factory cùng cần fragment | Mỗi cấu hình được cấp các định nghĩa cần dùng |
| Hai factory dùng DTO khác nhau | Mapping từng cấu hình phù hợp kiểu Java và SQL của nó |
| Mapper bean nối nhầm factory | Sửa việc liên kết mapper/factory, không chỉ đổi tên refid |

Dùng chung một data source cũng không tự có nghĩa hai Configuration dùng chung registry fragment. Ngược lại, việc copy cùng fragment vào hai cấu hình cần có chủ đích để tránh chúng thay đổi lệch nhau qua thời gian.

## 11. Thứ tự phân tích không chỉ là thứ tự dòng XML

Trong một mapper, MyBatis xử lý các nhóm định nghĩa của cấu hình, không đơn giản coi mọi phần tử như lệnh chạy lần lượt trong một script SQL.

Đặt resultMap và sql trước những statement sử dụng chúng là quy ước giúp người đọc dễ hiểu. Nó không nên trở thành cách suy luận duy nhất về việc tham chiếu nào đã có mặt.

Giữa nhiều tài nguyên, thứ tự phát hiện từ pattern có thể chịu ảnh hưởng môi trường, classpath hoặc cách đóng gói. Không nên dựa vào việc máy cá nhân tình cờ liệt kê Shared trước Report để xem cấu hình phụ thuộc đã được quản lý đúng.

Một thiết kế rõ thường có:

- Danh sách hoặc phạm vi tài nguyên được nạp có thể giải thích được.
- Định danh namespace đầy đủ ở chỗ chia sẻ liên mapper.
- Hướng phụ thuộc đơn giản.
- Bước xác nhận các statement cần dùng đã hoàn thiện sau khi nạp tài nguyên.

Nếu một thay đổi thứ tự làm lỗi biến mất, đó là thông tin chẩn đoán cần phân tích, chưa phải bằng chứng tên file là nguyên nhân gốc.

## 12. Tham chiếu trì hoãn có giới hạn và thời điểm lỗi khác nhau

Có thể phân biệt những nhóm sau:

| Phụ thuộc | Thời điểm cần quan sát |
|---|---|
| Include và resultMap cần để xây dựng statement | Khi dựng hoặc hoàn thiện mapped statement; có thể có bước thử lại phần chưa hoàn thiện |
| ResultMap nền qua extends | Khi xây dựng cấu hình mapping và phân giải phần còn thiếu |
| Tên lớp, type alias hoặc handler không hợp lệ | Có thể thất bại ngay khi định nghĩa đó được xử lý |
| Tên tham số trong `#{...}` hoặc OGNL | Có thể chỉ lỗi với một lời gọi runtime tương ứng |
| Statement lấy quan hệ qua nested select | Cần được kiểm tra khi quan hệ đó được phân giải hoặc tải, không mặc định mọi lỗi đã bị phát hiện ở cùng thời điểm đọc XML |
| Alias, tên cột và cú pháp SQL theo hệ quản trị | Khi SQL được cơ sở dữ liệu xử lý |

Vì vậy, “ứng dụng đã tạo được factory” không phải tiêu chí duy nhất để chứng minh mọi luồng mapper hợp lệ. Một mapper ít được gọi hoặc một quan hệ lazy chưa được truy cập có thể giữ lỗi đến muộn.

Ngược lại, một thông báo thiếu định nghĩa xuất hiện trong giai đoạn hoàn thiện không tự chứng minh rằng phải bắt provider đứng trước consumer bằng tên file. Cần kiểm tra provider có được nạp, tên có đúng và cấu hình có cùng phạm vi hay không.

## 13. Xác nhận các statement cần thiết sau khi dựng cấu hình

Một bước xác nhận cấu hình có thể yêu cầu những mapped statement quan trọng tồn tại trong factory đã xây dựng:

```java
org.apache.ibatis.session.Configuration configuration =
    sqlSessionFactory.getConfiguration();

configuration.getMappedStatement(
    "example.products.ProductReadMapper.findById"
);
configuration.getMappedStatement(
    "example.reports.ProductReportMapper.findAtLeast"
);
```

Việc tra cứu mapped statement theo cơ chế thông thường của MyBatis có thể kéo theo các bước hoàn thiện phần cấu hình đang chờ phân giải. Nó giúp đưa một số lỗi phụ thuộc ra trước khi request nghiệp vụ đầu tiên dùng statement đó.

Đoạn mã không thực hiện hai SELECT sản phẩm. Nó đang kiểm tra các định nghĩa cấu hình cần dùng.

Giới hạn của bước này cũng cần rõ:

- Không chứng minh mọi biểu thức động đều nhận đầu vào đúng.
- Không kiểm tra toàn bộ cú pháp SQL theo cơ sở dữ liệu đang chạy.
- Không chứng minh một câu JOIN hoặc bộ lọc đúng nghiệp vụ.
- Không thay thế việc đi qua các nhánh quan hệ cần dùng trong một luồng tích hợp.

Một cơ chế khởi tạo sớm của framework có thể hỗ trợ mục tiêu phát hiện cấu hình lỗi trước khi nhận request. Cần xác định chính framework và phiên bản đang dùng thực hiện bước nào thay vì mặc định mọi ứng dụng Spring Boot đều kiểm tra mọi phụ thuộc theo cùng cách.

## 14. Tránh trùng tài nguyên và trùng định danh

MyBatis có cơ chế theo dõi tài nguyên đã nạp trong các luồng đăng ký được hỗ trợ. Điều đó không có nghĩa mọi cách liệt kê trùng hoặc mọi bản sao XML trên classpath đều được hợp nhất đúng ý định.

Các tình huống cần xem xét:

- Một mapper XML bị đóng gói thành hai bản khác nhau trong các module/JAR.
- Một pattern rộng chọn thêm tài nguyên cũ không còn phù hợp.
- Một statement vừa được khai báo bằng annotation vừa được khai báo trong XML với cùng định danh ngoài ý định.
- Hai file dùng cùng namespace và cùng ID cho những định nghĩa đáng lẽ khác nhau.
- Một tài nguyên bị tiếp cận bằng các cách đăng ký không nhất quán.

Định danh đầy đủ như:

```text
example.products.ProductReadMapper.findById
```

cần có một nghĩa rõ trong cấu hình đang xét. Không giải quyết lỗi trùng bằng cách đổi ngẫu nhiên ID mà không cập nhật những nơi tham chiếu và phương thức interface.

Với các biến thể có `databaseId`, còn phải kiểm tra định nghĩa phù hợp với databaseId đang được chọn. File được nạp không tự chứng minh mọi biến thể bên trong đều được đăng ký như nhau.

## 15. Vòng phụ thuộc và cách tổ chức lại

Một vòng include:

```text
ProductColumns → ReportColumns → ProductColumns
```

không tạo ra một câu truy vấn đệ quy có điều kiện dừng. Nó là một vòng mở rộng cấu hình và cần được loại bỏ.

Tương tự, resultMap A extends B và B extends A không tạo một nền kế thừa có thể phân giải bình thường.

Có thể tổ chức lại theo hướng:

```text
Các cấu phần dùng chung nhỏ, ổn định
    ↑
Các mapper của tính năng
    ↑
Các mapper hoặc projection báo cáo cần dùng
```

Ở đây mũi tên hướng từ nơi dùng tới nơi cung cấp. Provider chung nên chứa những định nghĩa có hợp đồng ổn định, không include ngược các statement đặc thù của consumer.

Không phải mọi quan hệ dữ liệu hai chiều đều là vòng tài nguyên cần loại bỏ. Một nested result mô tả quan hệ đối tượng và một vòng include là hai cơ chế khác nhau. Cần phân loại đúng trước khi đổi cấu trúc.

## 16. Quy trình chẩn đoán lỗi phụ thuộc

### Xác định định danh đầy đủ đang thiếu

Từ thông báo lỗi, lấy tên như:

```text
example.shared.ProductSql.visibleProductQuery
```

Đối chiếu namespace và ID thật trong tài nguyên được dự định cung cấp. Phân biệt sai tên fragment với sai đường dẫn nạp XML.

### Xác định factory đang sử dụng

Mapper lỗi thuộc bean nào, nối với SqlSessionFactory nào và Configuration đó được cấp những tài nguyên nào? Không chỉ nhìn một file cấu hình chung khi ứng dụng có nhiều factory.

### Xác định tài nguyên có được tìm và đóng gói không

Xem phạm vi mapper locations hoặc danh sách resource. Một thay đổi di chuyển XML sang thư mục mới có thể làm provider rơi khỏi pattern dù refid vẫn đúng.

### Đọc chuỗi phụ thuộc sâu hơn

Fragment ngoài tồn tại nhưng nested include bên trong có thể thiếu hoặc trỏ sai namespace. Tên đầy đủ ở từng cạnh giúp xác định đích mà không phải suy từ tên file.

### Kiểm tra kiểu, biến cấu hình và định nghĩa trùng

Nếu lỗi thật sự là type alias, property dùng khi mở rộng include hoặc một key trùng, đổi thứ tự XML có thể không giải quyết. Cần sửa đúng lớp cấu hình.

### Phân biệt lỗi runtime

Nếu statement đã hoàn thiện nhưng lúc gọi mới báo không có tenantId, đó là hợp đồng tham số. Nếu cơ sở dữ liệu báo alias p không tồn tại, đó là SQL cuối. Hai lỗi này khác lỗi không tìm được fragment.

## 17. Gọi hai mapper dùng cùng provider

Đoạn mã sau giả định các tài nguyên đã được đăng ký trong một factory:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    example.products.ProductReadMapper products =
        session.getMapper(example.products.ProductReadMapper.class);
    example.reports.ProductReportMapper reports =
        session.getMapper(example.reports.ProductReportMapper.class);

    example.products.ProductView selected = products.findById(1L, 101L);
    java.util.List<example.products.ProductView> expensive =
        reports.findAtLeast(1L, new java.math.BigDecimal("50000.00"));

    if (selected == null) {
        throw new IllegalStateException("Không tìm thấy sản phẩm mẫu");
    }

    System.out.println(selected.getName());
    for (example.products.ProductView product : expensive) {
        System.out.println(product.getId());
    }
}
```

Theo dữ liệu mẫu, báo cáo giá tối thiểu của tenant 1 chỉ có sản phẩm 102. Định nghĩa chung giữ điều kiện không deleted và tenant cho cả hai mapper.

Hai lời gọi thực thi hai statement. Những include bên trong mỗi statement không tạo thêm các truy vấn riêng chỉ vì chúng đến từ một tài nguyên XML khác.

## 18. Bài tập thực hành

Với cấu trúc minh họa:

1. Vẽ đồ thị từ hai consumer tới fragment ngoài, các fragment con và resultMap dùng chung.
2. Xác định đường dẫn classpath, namespace và ID đầy đủ của từng định nghĩa; phân biệt chúng trong cấu hình nạp và refid.
3. Nạp đủ ba tài nguyên vào một factory và yêu cầu các mapped statement cần dùng được phân giải.
4. Trong một cấu hình thực hành riêng, bỏ provider khỏi danh sách tài nguyên; xác định vì sao cơ chế thử phân giải lại không thể tự tìm một file chưa được nạp.
5. Thay thứ tự consumer/provider trong danh sách thực hành và quan sát quá trình hoàn thiện mà không kết luận chỉ từ tên file.
6. Thiết kế hai factory, chỉ ra những định nghĩa mỗi Configuration phải có trước khi mapper tương ứng sử dụng được.
7. Phân loại ba lỗi giả định: sai refid, thiếu tham số tenantId và sai alias SQL; xác định giai đoạn cần chẩn đoán của từng lỗi.
8. Tổ chức lại một vòng include thành các fragment nền không phụ thuộc ngược vào consumer.

Quản lý thứ tự phân tích tốt bắt đầu từ tập tài nguyên được nạp, định danh và phạm vi Configuration rõ ràng. Cơ chế phân giải trì hoãn hỗ trợ nhiều tham chiếu đến sau, còn đồ thị phụ thuộc có chủ đích giúp ứng dụng không dựa vào một thứ tự phát hiện file tình cờ để hoạt động đúng.