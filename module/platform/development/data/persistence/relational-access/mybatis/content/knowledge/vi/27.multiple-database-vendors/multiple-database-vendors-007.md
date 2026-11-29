# Ánh xạ dữ liệu JSON hoặc kiểu đặc thù bằng TypeHandler

`TypeHandler` là điểm chuyển đổi giữa một giá trị Java và cách JDBC ghi/đọc giá trị đó. Với JSON, UUID, enum riêng của cơ sở dữ liệu hoặc các kiểu không có biểu diễn JDBC đồng nhất, handler giúp giữ chi tiết driver ở tầng persistence thay vì đưa chúng vào model nghiệp vụ.

Một handler đúng cần thống nhất ba hợp đồng: kiểu Java, biểu diễn dữ liệu trong cột và API JDBC mà driver hỗ trợ. Cùng tên “JSON” không có nghĩa PostgreSQL, MySQL, Oracle và SQL Server đều nhận cùng một đối tượng hoặc cùng một `JdbcType`.

## 1. Tách model nghiệp vụ khỏi kiểu của driver

Ví dụ thuộc tính mở rộng của sản phẩm:

```json
{
  "labels": {"color": "blue", "size": "M"},
  "tags": ["sale", "summer"]
}
```

Model Java có thể dùng các kiểu rõ ràng:

```java
package example.catalog;

import java.util.List;
import java.util.Map;

public class ProductMetadata {
    private Map<String, String> labels;
    private List<String> tags;

    public Map<String, String> getLabels() {
        return labels;
    }

    public void setLabels(Map<String, String> labels) {
        this.labels = labels;
    }

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

Model không cần chứa `PGobject`, đối tượng JSON của driver hoặc một kết nối JDBC. Những chi tiết đó thuộc handler hoặc một thành phần persistence phù hợp.

Một `Map<String, Object>` linh hoạt hơn nhưng cũng mở rộng số kiểu runtime có thể xuất hiện. Nếu dữ liệu có cấu trúc ổn định, model có kiểu rõ thường giúp kiểm tra hợp đồng và thay đổi schema dễ hơn.

## 2. JSON có nhiều cách lưu theo vendor

| Môi trường | Cách lưu thường gặp | Điểm cần kiểm tra |
|---|---|---|
| PostgreSQL | `json` hoặc `jsonb` | Kiểu nhận vào, `PGobject`, JDBC `OTHER`, toán tử và index JSON |
| MySQL | Cột JSON | Bind chuỗi/giá trị theo driver và cách máy chủ kiểm tra JSON |
| Oracle | Kiểu JSON hoặc các biểu diễn như CLOB/BLOB có hợp đồng JSON phù hợp | Phiên bản máy chủ/driver, API và cách đọc ghi kiểu thực tế |
| SQL Server | Nhiều schema dùng `NVARCHAR` với quy tắc kiểm tra JSON; khả năng khác phụ thuộc phiên bản | Unicode, hàm JSON và kiểu cột được triển khai |

Không chọn `JdbcType.OTHER` cho tất cả vendor chỉ vì dữ liệu là JSON về mặt nghiệp vụ. `JdbcType` mô tả cách liên kết với JDBC, không phải một nhãn nghiệp vụ dùng chung.

Ngược lại, việc cột lưu text không có nghĩa ứng dụng được bỏ qua tính hợp lệ JSON. Cần xác định ai kiểm tra cấu trúc, giới hạn kích thước và những trường được chấp nhận.

## 3. Xác định hợp đồng null và dữ liệu không hợp lệ

Các giá trị sau không tự có cùng ý nghĩa:

| Giá trị | Ý nghĩa có thể cần phân biệt |
|---|---|
| SQL `NULL` | Không có giá trị cột |
| JSON `null` | Một giá trị JSON null được lưu trong cột |
| `{}` | Một object JSON rỗng |
| `{"tags": null}` | Object tồn tại, một thuộc tính mang null |
| Chuỗi rỗng | Không phải một JSON object hợp lệ theo hợp đồng ví dụ |

Bài này chọn quy tắc: SQL null ánh xạ thành Java null; một giá trị cột khác null phải giải mã được thành `ProductMetadata`, không chấp nhận JSON null ở mức gốc.

Quy tắc khác vẫn có thể hợp lệ, nhưng phải được thể hiện trong model và thử nghiệm. Không để một handler vô tình gộp nhiều trạng thái mà nghiệp vụ cần phân biệt.

Tương tự, cần quyết định cách xử lý trường JSON lạ hoặc thiếu trường. Cấu hình thư viện JSON có thể nghiêm ngặt hoặc cho phép bỏ qua, nhưng phải nhất quán giữa các đường đọc/ghi.

## 4. Ví dụ TypeHandler cho PostgreSQL jsonb

Ví dụ sau dùng API Jackson 2 (`com.fasterxml.jackson...`) và PostgreSQL JDBC driver. Dự án sử dụng thư viện JSON khác cần điều chỉnh các API tương ứng, không trộn các lớp từ những thế hệ thư viện khác nhau.

```java
package example.catalog.persistence;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import example.catalog.ProductMetadata;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;
import org.postgresql.util.PGobject;

@MappedTypes(ProductMetadata.class)
@MappedJdbcTypes(value = JdbcType.OTHER, includeNullJdbcType = true)
public final class PostgresMetadataTypeHandler
        extends BaseTypeHandler<ProductMetadata> {

    private final ObjectMapper objectMapper;

    public PostgresMetadataTypeHandler(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public void setNonNullParameter(PreparedStatement statement,
                                    int index,
                                    ProductMetadata parameter,
                                    JdbcType jdbcType) throws SQLException {
        try {
            PGobject value = new PGobject();
            value.setType("jsonb");
            value.setValue(objectMapper.writeValueAsString(parameter));
            statement.setObject(index, value);
        } catch (JsonProcessingException ex) {
            throw new SQLException("Không mã hóa được metadata sản phẩm", ex);
        }
    }

    @Override
    public ProductMetadata getNullableResult(ResultSet resultSet,
                                              String columnName)
            throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public ProductMetadata getNullableResult(ResultSet resultSet,
                                              int columnIndex)
            throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public ProductMetadata getNullableResult(CallableStatement statement,
                                              int columnIndex)
            throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private ProductMetadata decode(String json) throws SQLException {
        if (json == null) {
            return null;
        }

        try {
            ProductMetadata value =
                    objectMapper.readValue(json, ProductMetadata.class);
            if (value == null) {
                throw new SQLException("Metadata không chấp nhận JSON null ở gốc");
            }
            return value;
        } catch (JsonProcessingException ex) {
            throw new SQLException("Không giải mã được metadata sản phẩm", ex);
        }
    }
}
```

`PGobject` mô tả giá trị PostgreSQL với tên kiểu `jsonb`; đây là chi tiết riêng của driver, không phải một đối tượng JDBC dùng chung cho mọi cơ sở dữ liệu.

Nếu cột là `json` thay vì `jsonb`, cần thiết kế và kiểm chứng cách bind tương ứng. Không chỉ đổi tên handler mà giữ một tên kiểu không còn phù hợp với schema.

Handler giữ `ObjectMapper` đã được cấu hình, không sửa cấu hình JSON theo từng request và không lưu trạng thái của từng dòng vào field. Các đối tượng chuyển đổi dùng chung cần có cách sử dụng an toàn với nhiều lời gọi đồng thời.

## 5. Đăng ký instance có dependency trong Spring Boot

Handler trên nhận `ObjectMapper` qua constructor, nên cần được tạo theo đường có thể cung cấp dependency đó:

```java
@Configuration
public class PostgresJsonConfig {

    @Bean
    public PostgresMetadataTypeHandler postgresMetadataTypeHandler(
            ObjectMapper objectMapper) {
        return new PostgresMetadataTypeHandler(objectMapper);
    }
}
```

Ví dụ giả định có bean `ObjectMapper` tương thích với API Jackson được dùng và starter đang tạo factory PostgreSQL theo cơ chế tích hợp handler bean.

Không đồng thời thêm package scan cho cùng lớp rồi mặc định MyBatis sẽ tạo được một instance có dependency Spring. Khi tạo handler trực tiếp từ class, cơ chế MyBatis không tự cung cấp mọi constructor dependency như Spring.

Với factory thủ công, đưa đúng instance vào factory:

```java
factoryBean.setTypeHandlers(postgresMetadataTypeHandler);
```

Điều này phải nằm trong đường tạo factory mong muốn. Một bean handler tồn tại trong context chưa chứng minh tất cả factory đều dùng nó.

## 6. Ánh xạ tham số và kết quả

Giả sử `product.metadata` là cột `jsonb`, model `ProductRow` có thuộc tính `ProductMetadata metadata`:

```xml
<resultMap id="productMap" type="example.catalog.ProductRow">
    <id property="id" column="id"/>
    <result property="metadata"
            column="metadata"
            javaType="example.catalog.ProductMetadata"
            jdbcType="OTHER"/>
</resultMap>

<select id="findById" resultMap="productMap">
    SELECT id, metadata
    FROM product
    WHERE id = #{id}
</select>

<update id="updateMetadata">
    UPDATE product
    SET metadata = #{metadata,javaType=example.catalog.ProductMetadata,jdbcType=OTHER}
    WHERE id = #{id}
</update>
```

Mapper có thể khai báo:

```java
ProductRow findById(@Param("id") long id);

int updateMetadata(@Param("id") long id,
                   @Param("metadata") ProductMetadata metadata);
```

Các statement nằm trong namespace đúng và handler đã được đăng ký cho Java type/JDBC type phù hợp. Có thể chỉ định `typeHandler` tường minh trong mapping khi cần phân biệt nhiều cách biểu diễn của cùng một model.

Với tham số Java null, `BaseTypeHandler` dùng cơ chế bind null của nó thay vì gọi `setNonNullParameter`. Khai báo `jdbcType` phù hợp giúp driver hiểu kiểu liên quan; vẫn cần kiểm chứng null với cột và driver thực tế.

`includeNullJdbcType=true` trong annotation đăng ký handler còn bao gồm lookup không chỉ định JDBC type. Nó không phải cờ biến JSON null thành SQL null.

## 7. Biểu diễn JSON dạng text ở vendor khác

Một handler cho cột JSON nhận qua chuỗi hoặc cột text có thể dùng cùng ý tưởng mã hóa Jackson nhưng một API bind khác:

```java
statement.setString(index, objectMapper.writeValueAsString(parameter));
```

Đây chỉ minh họa điểm khác biệt ở hướng ghi; một handler hoàn chỉnh vẫn cần xử lý lỗi và các hàm đọc như ví dụ trên, đồng thời chọn Java/JDBC type phù hợp.

Với cột Unicode của SQL Server, có thể cần API hoặc JDBC type tương ứng như `setNString`/`NVARCHAR` theo thiết kế driver và schema. Với CLOB/BLOB ở Oracle, cần xét kích thước, encoding và API LOB thay vì mặc định `setString` giải quyết mọi trường hợp.

Không dùng handler chứa `PGobject` cho các nguồn đó. Phần JSON nghiệp vụ có thể được tái sử dụng, nhưng lớp bind JDBC thường cần phân biệt theo cách lưu thực tế.

## 8. Chọn handler theo factory, không chỉ theo databaseId

`databaseIdProvider` giúp chọn SQL theo vendor, nhưng không tự thay toàn bộ TypeHandler registry bằng một bộ khác theo từng request.

Với nhiều factory, một thiết kế rõ ràng là:

```text
Factory PostgreSQL
    ProductMetadata --> handler jsonb của PostgreSQL

Factory nguồn lưu text
    ProductMetadata --> handler text phù hợp với nguồn đó
```

Mỗi factory có cấu hình và registry riêng. Đưa handler đúng vào factory tương ứng; tránh quét toàn bộ các handler vendor vào mọi registry rồi dựa vào thứ tự đăng ký để chọn.

Nếu một factory có cùng Java type được lưu theo nhiều biểu diễn, có thể dùng mapping `typeHandler` tường minh tại từng cột hoặc tham số. Khi đó, cần bảo đảm instance và dependency được đăng ký đúng, không chỉ viết tên class trong XML.

## 9. Các kiểu đặc thù khác cũng theo cùng nguyên tắc

| Kiểu hoặc nhu cầu | Những điểm handler cần giải quyết |
|---|---|
| UUID | Kiểu JDBC thực tế, biểu diễn native/text/binary, API get/set được driver hỗ trợ |
| Enum native của database | Tên kiểu vendor, mã/tên enum và cách bind; không chỉ nhìn `Enum.name()` |
| SQL array | Kiểu phần tử, `java.sql.Array`, chuyển dữ liệu và vòng đời tài nguyên |
| Kiểu không gian | Định dạng hình học, hệ tọa độ và API riêng của driver |
| Kiểu số hoặc tiền tệ đặc thù | Precision, scale, làm tròn và miền giá trị Java |
| Kiểu thời gian đặc thù | Có/không có múi giờ, ý nghĩa offset và cách driver chuyển đổi |

Không tự động ép mọi kiểu lạ thành `String` rồi bỏ qua ý nghĩa gốc. Đọc được một chuỗi chưa chắc đã giữ nguyên precision, timezone hoặc cấu trúc dữ liệu.

Với các đối tượng JDBC giữ tài nguyên, handler cần chuyển dữ liệu về một giá trị Java có vòng đời phù hợp và giải phóng tài nguyên theo hợp đồng driver. Không trả một wrapper phụ thuộc kết nối đã đóng mà không có chủ đích rõ ràng.

## 10. JSON serialization không thay thế hợp đồng dữ liệu

Một object có thể serialize thành JSON hợp lệ nhưng không đáp ứng nghiệp vụ, chẳng hạn thiếu trường cần thiết hoặc có quá nhiều phần tử. Cần validation ở tầng thích hợp và những ràng buộc cơ sở dữ liệu cần thiết.

Thay đổi model cũng cần chính sách tương thích: dữ liệu cũ có thể thiếu trường mới, trường bị đổi tên hoặc có giá trị enum chưa được hỗ trợ. Không đổi cấu hình bỏ qua mọi lỗi chỉ để quá trình đọc không ném exception.

Với cache cấp hai, model Java sau khi giải mã còn phải đáp ứng hợp đồng cache được chọn, chẳng hạn khả năng serialization nếu cache đọc/ghi yêu cầu. Chuyển đổi JSON và lưu giá trị vào cache là hai bước khác nhau.

Không giữ nội dung JSON tùy biến theo request trong một handler dùng chung. Handler nên là quy tắc chuyển đổi ổn định, không phải nơi lưu trạng thái người dùng.

## 11. Cập nhật toàn bộ document và vấn đề đồng thời

`updateMetadata` ở ví dụ ghi lại toàn bộ giá trị JSON. Hai giao dịch đọc cùng một document rồi sửa các phần khác nhau vẫn có thể ghi đè nhau nếu chỉ cập nhật theo ID.

Có thể cần version trong điều kiện UPDATE, một phép cập nhật JSON từng phần theo vendor hoặc cơ chế khóa phù hợp. TypeHandler chỉ mã hóa giá trị được cung cấp; nó không tự hợp nhất thay đổi đồng thời.

Các toán tử truy vấn và cập nhật JSON là cú pháp SQL riêng của từng hệ quản trị. Không cố giấu mọi khác biệt đó bên trong handler, vì handler không phải bộ viết lại toàn bộ statement.

Nếu chỉ cần một vài trường JSON để tìm kiếm hoặc báo cáo, có thể đọc/chuyển đổi ngay trong SQL theo khả năng DB thay vì luôn giải mã toàn bộ document. Lựa chọn này cần giữ cùng hợp đồng kết quả và được đo hiệu năng.

## 12. Kiểm chứng hai chiều trên driver thật

Một bộ thử có giá trị cần đi qua Mapper và cột thực tế:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Ghi object có đủ labels/tags | Dữ liệu lưu là JSON đúng cấu trúc, không bị mã hóa thành chuỗi JSON lồng ngoài ý muốn |
| Đọc lại bằng phiên mới | Các trường Java giữ cùng ý nghĩa sau chuyển đổi |
| SQL null | Thành Java null theo hợp đồng |
| JSON null ở gốc | Bị từ chối hoặc được biểu diễn đúng theo chính sách đã chọn |
| Ký tự Unicode và ký tự escape | Không mất hoặc đổi nội dung |
| Dữ liệu cũ thiếu/trường lạ | Hành vi tương thích đúng chính sách |
| Nhiều factory | Mỗi nguồn dùng handler JDBC phù hợp |
| Payload lớn | Chi phí parse, heap và thời gian truy vấn chấp nhận được |

Khi đọc lại để kiểm tra, tránh để local cache chỉ trả cùng đối tượng vừa ghi/đọc trong một phiên. Có thể hoàn tất giao dịch rồi đọc bằng phiên mới để kiểm chứng cả đường JDBC giải mã.

So sánh JSON theo ý nghĩa cấu trúc khi đó là hợp đồng. Một kiểu lưu như `jsonb` có thể không giữ nguyên cách định dạng hoặc thứ tự khóa văn bản ban đầu, nên so sánh chuỗi nguyên bản không luôn là phép kiểm phù hợp.

Mock handler hoặc chỉ gọi `ObjectMapper` chưa xác nhận được `PGobject`, kiểu JDBC, null và cách driver gửi dữ liệu. Cần ít nhất những phép thử tích hợp đại diện cho mỗi biểu diễn được hỗ trợ.

## 13. Dấu hiệu cấu hình chưa đúng

| Hiện tượng | Điểm cần kiểm tra |
|---|---|
| Không tìm thấy handler phù hợp | Registry của factory, Java type/JDBC type và mapping tường minh |
| Handler không khởi tạo được | Constructor dependency, bean Spring và cách đăng ký class/instance |
| Database báo sai kiểu tham số | API bind, `JdbcType`, tên kiểu vendor và cột đích |
| Ghi được nhưng đọc lỗi | Nội dung cũ, model Jackson, kiểu root và cấu hình giải mã |
| Nội dung bị thêm dấu nháy/escape ngoài ý muốn | Giá trị đã là chuỗi JSON nhưng lại bị serialize như một chuỗi lần nữa |
| Chỉ một nguồn dữ liệu hoạt động | Handler bị dùng nhầm giữa các factory/vendor |
| Hai người cập nhật làm mất trường của nhau | Chính sách UPDATE/version, không chỉ handler |

## 14. Nguyên tắc triển khai

Thiết kế model Java rõ ràng, xác định biểu diễn cột cùng quy tắc null và dùng API JDBC phù hợp với driver. Giữ chi tiết vendor trong tầng persistence, đăng ký handler vào đúng factory và tránh để lựa chọn phụ thuộc thứ tự quét ngẫu nhiên.

Sau đó kiểm chứng cả hướng ghi và hướng đọc với dữ liệu đại diện. TypeHandler có giá trị khi nó giữ được ý nghĩa dữ liệu qua ranh giới Java–JDBC, đồng thời để các khác biệt SQL, giao dịch và cập nhật đồng thời được xử lý ở đúng nơi.
