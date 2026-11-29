# Phân biệt configuration-properties với các thiết lập của Configuration

Trong MyBatis Spring Boot Starter, `mybatis.configuration-properties` và `mybatis.configuration` phục vụ hai việc khác nhau:

- `configuration-properties` cung cấp một tập biến kiểu `Properties` để MyBatis thay thế các placeholder như `${lookupTimeoutSeconds}` trong cấu hình XML hoặc mapper XML.
- `configuration` khai báo trực tiếp các thiết lập của `org.apache.ibatis.session.Configuration`, chẳng hạn ánh xạ tên cột có dấu gạch dưới, timeout mặc định và phạm vi local cache.

Một biến có tên giống setting không tự trở thành setting. Ví dụ, đặt `mapUnderscoreToCamelCase=true` trong `configuration-properties` không tự bật ánh xạ camel case nếu không có nơi sử dụng biến đó.

Hiểu ranh giới này giúp tránh cấu hình hợp lệ về YAML nhưng không tạo hành vi mong muốn.

## 1. Ba nhóm thuộc tính nên nhìn riêng

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml

  configuration-properties:
    productLookupTimeoutSeconds: "8"

  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 20
```

Ba nhóm trong ví dụ:

| Thuộc tính | Vai trò |
|---|---|
| `mapper-locations` | Cho starter biết nơi tìm mapper XML |
| `configuration-properties.productLookupTimeoutSeconds` | Tạo biến để MyBatis dùng khi thay placeholder |
| `configuration.map-underscore-to-camel-case` | Bật một thiết lập thực tế của MyBatis |
| `configuration.default-statement-timeout` | Đặt timeout mặc định cho statement, theo giây |

`productLookupTimeoutSeconds` là tên biến do ứng dụng chọn. Nó chỉ có tác dụng khi được sử dụng, chẳng hạn trong thuộc tính `timeout` của một SELECT:

```xml
<select id="findById"
        resultType="com.example.catalog.ProductRow"
        timeout="${productLookupTimeoutSeconds}">
    SELECT id, display_name, price
    FROM product
    WHERE id = #{id}
</select>
```

SELECT này nhận timeout 8 giây từ biến. Một statement không đặt timeout riêng có thể sử dụng timeout mặc định 20 giây được khai báo trong `configuration`.

Ví dụ cho thấy hai nhóm có thể cùng tồn tại: một nhóm thiết lập hành vi chung, nhóm kia cung cấp biến được nơi khác tham chiếu.

## 2. `Configuration` là đối tượng thiết lập hành vi MyBatis

`org.apache.ibatis.session.Configuration` chứa các thiết lập mà executor, mapper và cơ chế ánh xạ sử dụng. Starter chuyển nhóm `mybatis.configuration` thành các thiết lập tương ứng khi xây dựng factory theo cơ chế tự cấu hình.

Ví dụ:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 15
    local-cache-scope: STATEMENT
```

| Setting | Ý nghĩa |
|---|---|
| `map-underscore-to-camel-case` | Hỗ trợ ánh xạ tên cột kiểu `display_name` sang thuộc tính kiểu `displayName` trong các trường hợp auto-mapping phù hợp |
| `default-statement-timeout` | Timeout mặc định của statement theo giây, còn phụ thuộc hỗ trợ của driver và cấu hình ghi đè |
| `local-cache-scope` | Phạm vi giữ local cache, ví dụ `SESSION` hoặc `STATEMENT` |

Đây là các thiết lập có kiểu và ý nghĩa đã được MyBatis định nghĩa. Không tự thêm một tên nghiệp vụ vào `configuration` rồi kỳ vọng MyBatis coi nó là biến tùy ý.

Cũng cần phân biệt setting chung với giá trị ghi đè ở statement. Timeout riêng trên một `<select>` có thể được ưu tiên so với timeout mặc định; một `resultMap` tường minh vẫn có vai trò riêng dù auto-mapping camel case đang bật.

## 3. `configuration-properties` là dữ liệu đầu vào cho thay biến

Ví dụ:

```yaml
mybatis:
  configuration-properties:
    lookupTimeoutSeconds: "10"
    mapCamelCase: "true"
```

Nhóm này cung cấp các cặp tên/giá trị cho cơ chế biến của MyBatis. Giá trị cuối cùng được sử dụng như chuỗi trong quá trình thay placeholder, rồi nơi tiêu thụ có thể chuyển chuỗi sang kiểu cần thiết.

Nó không tự gọi tương đương:

```java
configuration.setDefaultStatementTimeout(10);
configuration.setMapUnderscoreToCamelCase(true);
```

Muốn hai biến trên thiết lập hành vi qua XML, cần có phần tiêu thụ rõ ràng:

```xml
<settings>
    <setting name="defaultStatementTimeout"
             value="${lookupTimeoutSeconds}"/>
    <setting name="mapUnderscoreToCamelCase"
             value="${mapCamelCase}"/>
</settings>
```

Nếu không có các placeholder đó, biến có thể tồn tại trong `Configuration.getVariables()` nhưng không làm thay đổi các setting tương ứng.

Đây là khác biệt cốt lõi giữa **khai báo dữ liệu cấu hình** và **áp dụng dữ liệu đó vào một thiết lập**.

## 4. Hai cách cấu hình settings cần chọn rõ ràng

### 4.1. Cách A: khai báo trực tiếp bằng Spring Boot properties

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 10
    local-cache-scope: SESSION
```

Cách này phù hợp khi muốn các setting nằm cùng hệ thống cấu hình của Spring Boot và không cần một file MyBatis config XML để chứa chúng.

Không cần tạo một biến trung gian chỉ để lặp lại từng setting. Có thể dùng placeholder của Spring cho giá trị môi trường ngay tại setting:

```yaml
mybatis:
  configuration:
    default-statement-timeout: ${MYBATIS_TIMEOUT_SECONDS:10}
```

Ở đây, Spring xử lý biến môi trường rồi binding vào giá trị timeout. Không có bước MyBatis đọc `${MYBATIS_TIMEOUT_SECONDS:10}` trong XML.

### 4.2. Cách B: dùng config-location và biến cho MyBatis XML

`application.yml`:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  configuration-properties:
    lookupTimeoutSeconds: "10"
    mapCamelCase: "true"
```

File `src/main/resources/mybatis/mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="defaultStatementTimeout"
                 value="${lookupTimeoutSeconds}"/>
        <setting name="mapUnderscoreToCamelCase"
                 value="${mapCamelCase}"/>
    </settings>
</configuration>
```

Trong mô hình này, XML quyết định biến nào được dùng cho setting nào. `configuration-properties` cung cấp giá trị để thay vào.

Với tích hợp datasource Spring, không cần khai báo lại một môi trường JDBC thủ công trong XML chỉ để dùng `<settings>`. Factory tích hợp Spring sẽ nhận datasource theo wiring của ứng dụng.

## 5. Không khai báo đồng thời config-location và configuration cho cùng factory

Một cấu hình cần tránh:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration:
    map-underscore-to-camel-case: true
```

Trong cách xây dựng factory tiêu chuẩn, `configLocation` và một đối tượng `Configuration` được cung cấp trực tiếp là hai nguồn cấu hình loại trừ nhau. Việc dùng đồng thời có thể làm khởi tạo factory thất bại thay vì tạo một cơ chế trộn setting theo thứ tự người viết mong muốn.

Các cách kết hợp hợp lệ cần phân biệt:

| Kết hợp | Mục đích |
|---|---|
| `configuration` + `configuration-properties` | Setting trực tiếp, đồng thời cung cấp biến cho các tài nguyên cần dùng |
| `config-location` + `configuration-properties` | XML định nghĩa setting và tham chiếu biến được truyền vào |
| `config-location` + `configuration` | Không dùng như hai nguồn setting song song trong factory tiêu chuẩn |

`configuration-properties` không phải đối tượng `Configuration`, nên nó không tạo ra cùng loại xung đột với `config-location`.

Nếu cần cấu hình tùy chỉnh sâu hơn bằng Java, hãy thiết kế một nguồn chính rõ ràng và kiểm tra giá trị cuối trên factory, thay vì dựa vào một thứ tự ghi đè không được xác định.

## 6. Một ví dụ “đặt nhầm chỗ nhưng không có hiệu quả”

Cấu hình dễ gây nhầm:

```yaml
mybatis:
  configuration-properties:
    mapUnderscoreToCamelCase: "true"
```

Giả sử mapper dùng `resultType` cho một bean có thuộc tính `displayName` và SQL trả cột `display_name`. Người viết kỳ vọng camel-case mapping tự bật, nhưng chỉ tạo một biến cùng tên.

Có hai cách sửa theo mô hình đã chọn.

Cách trực tiếp:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
```

Hoặc dùng XML:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration-properties:
    mapUnderscoreToCamelCase: "true"
```

và trong XML:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase"
             value="${mapUnderscoreToCamelCase}"/>
</settings>
```

Tên biến trùng tên setting là hợp lệ, nhưng không tạo liên kết tự động. Chính placeholder trong XML tạo ra liên kết đó.

## 7. Cùng ký hiệu `${...}` nhưng khác bộ xử lý

Trong một ứng dụng có ít nhất ba ngữ cảnh dễ nhầm:

| Vị trí | Bộ xử lý và ý nghĩa |
|---|---|
| `${MYBATIS_TIMEOUT_SECONDS:10}` trong `application.yml` | Placeholder của Spring, có thể đọc môi trường và giá trị mặc định theo cú pháp Spring |
| `${lookupTimeoutSeconds}` trong thuộc tính XML MyBatis | Biến cấu hình MyBatis được thay khi phân tích tài nguyên |
| `${columnName}` trong nội dung SQL động | Có thể là nội suy chuỗi SQL ở thời gian chạy nếu còn được xử lý như biểu thức động |
| `#{id}` trong SQL MyBatis | Bind tham số qua JDBC, không phải nội suy trực tiếp chuỗi SQL |

Không mặc định cú pháp giá trị mặc định của Spring được hỗ trợ y hệt trong mọi placeholder XML MyBatis. MyBatis có bộ phân tích và tùy chọn thay biến riêng.

Ví dụ hai tầng xử lý rõ ràng:

```yaml
mybatis:
  configuration-properties:
    lookupTimeoutSeconds: ${MYBATIS_TIMEOUT_SECONDS:10}
```

```xml
<select id="findById"
        resultType="com.example.catalog.ProductRow"
        timeout="${lookupTimeoutSeconds}">
    SELECT id, display_name
    FROM product
    WHERE id = #{id}
</select>
```

Trình tự:

1. Spring giải quyết biến môi trường hoặc giá trị mặc định 10.
2. Starter truyền giá trị thành property `lookupTimeoutSeconds` cho MyBatis.
3. MyBatis thay placeholder trong thuộc tính timeout.
4. Khi gọi mapper, `id` được bind qua `#{id}`.

Các bước có thời điểm và mục đích khác nhau.

## 8. Biến cấu hình trong SQL vẫn cần kiểm soát nội dung

Một số ứng dụng dùng biến cấu hình để chọn schema hoặc phần SQL cố định:

```xml
SELECT id, name FROM ${schemaName}.product WHERE id = #{id}
```

Nếu `schemaName` được thay từ cấu hình tin cậy khi nạp mapper, nó trở thành một phần của SQL. Nhưng nó vẫn không có đặc tính bind tham số của `#{id}`.

Tên schema, tên bảng hoặc tên cột cần có tập giá trị được kiểm soát. Không chuyển dữ liệu request vào một chuỗi SQL theo cách đó rồi coi nó an toàn chỉ vì nằm trong một nhóm có tên `configuration-properties`.

Nếu một placeholder không được thay như dự định, nó có thể gây lỗi phân tích, lỗi chuyển kiểu hoặc còn được xử lý ở một giai đoạn khác tùy vị trí trong XML. Vì vậy, nên kiểm tra biến bắt buộc khi khởi động thay vì chờ một đường SQL hiếm gặp mới phát hiện cấu hình thiếu.

Đối với giá trị nghiệp vụ như mã sản phẩm, tên tìm kiếm, ngày hoặc số lượng, dùng tham số mapper và `#{...}` theo kiểu dữ liệu phù hợp.

## 9. Thứ tự ưu tiên giữa các nguồn biến MyBatis

MyBatis XML có thể khai báo `<properties>` trực tiếp hoặc đọc từ resource/URL. Khi kết hợp với các properties được truyền từ bên ngoài, cần phân biệt thứ tự nguồn biến với thứ tự setting.

Theo cơ chế MyBatis thông thường, mức ưu tiên biến tăng theo hướng:

```text
Properties khai báo trực tiếp bên trong <properties>
    < properties đọc từ resource hoặc URL
    < properties được truyền vào lúc xây dựng cấu hình
```

Ví dụ XML:

```xml
<configuration>
    <properties>
        <property name="lookupTimeoutSeconds" value="5"/>
    </properties>

    <settings>
        <setting name="defaultStatementTimeout"
                 value="${lookupTimeoutSeconds}"/>
    </settings>
</configuration>
```

YAML:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration-properties:
    lookupTimeoutSeconds: "12"
```

Trong cách tích hợp tiêu chuẩn truyền properties vào lúc xây dựng, biến từ Spring Boot có thể ghi đè giá trị inline 5, nên setting nhận 12.

Đây là thứ tự ưu tiên **của biến**. Nó không có nghĩa application code có thể khai báo `configuration` và `config-location` cùng lúc rồi hy vọng mọi setting tự trộn theo quy tắc tương tự.

Phía Spring còn có thứ tự ưu tiên riêng giữa file cấu hình, profile, biến môi trường và nguồn thuộc tính khác. Giá trị đến MyBatis đã là kết quả của bước xử lý đó; khi chẩn đoán cần xem cả hai tầng.

## 10. Tên biến và relaxed binding không phải một khái niệm

Spring Boot hỗ trợ cách viết tên thuộc tính theo quy tắc binding của nó, ví dụ dạng kebab-case cho setting. Nhưng MyBatis thay placeholder theo tên biến được cung cấp.

Không mặc định các tên sau đều là cùng một biến:

```text
lookupTimeoutSeconds
lookup-timeout-seconds
LOOKUP_TIMEOUT_SECONDS
```

Nếu YAML cung cấp `lookupTimeoutSeconds`, hãy tham chiếu chính xác `${lookupTimeoutSeconds}` trong XML.

Một biến môi trường có thể được Spring chuyển thành giá trị của biến đó qua placeholder tường minh. Điều này khác với việc MyBatis tự áp dụng relaxed binding cho tên trong XML.

Nên đặt tên biến có ý nghĩa và dùng nhất quán, tránh tên quá giống một setting nhưng thực tế lại phục vụ mục đích khác.

## 11. Khi tự tạo SqlSessionFactory bằng Java

Properties trong YAML không tự tác động vào mọi factory do application code tạo. Nếu cơ chế tự cấu hình lùi lại vì ứng dụng khai báo bean riêng, cần chủ động áp dụng phần cấu hình cần dùng.

Phân biệt hai lời gọi:

```java
org.mybatis.spring.SqlSessionFactoryBean factoryBean =
    new org.mybatis.spring.SqlSessionFactoryBean();

// Truyền các biến cấu hình:
factoryBean.setConfigurationProperties(properties);
```

và:

```java
org.apache.ibatis.session.Configuration configuration =
    new org.apache.ibatis.session.Configuration();
configuration.setMapUnderscoreToCamelCase(true);
configuration.setDefaultStatementTimeout(10);

// Truyền trực tiếp đối tượng thiết lập:
factoryBean.setConfiguration(configuration);
```

Hai API tương ứng với hai vai trò đã học. Một `Properties` chứa khóa `defaultStatementTimeout` không tự gọi setter trên đối tượng `Configuration`.

Nếu dùng `setConfigLocation(...)` để nạp MyBatis XML, không đồng thời cung cấp một `Configuration` trực tiếp theo mô hình factory tiêu chuẩn. Có thể cung cấp configuration properties để XML tham chiếu các biến.

Với nhiều factory, mỗi factory cần nhận đúng setting và biến riêng. Một property toàn cục không tự phân phối khác nhau theo package mapper hoặc theo datasource.

## 12. Cách kiểm tra giá trị thực tế

Sau khi Spring đã tạo factory, có thể xem các thiết lập đang có hiệu lực:

```java
org.apache.ibatis.session.Configuration configuration =
    sqlSessionFactory.getConfiguration();

boolean camelCase = configuration.isMapUnderscoreToCamelCase();
Integer timeout = configuration.getDefaultStatementTimeout();
org.apache.ibatis.session.LocalCacheScope scope =
    configuration.getLocalCacheScope();
```

Với các biến:

```java
java.util.Properties variables = configuration.getVariables();
String lookupTimeout = variables == null
    ? null
    : variables.getProperty("lookupTimeoutSeconds");
```

Hai kết quả kiểm tra không thay thế nhau. Có biến `lookupTimeoutSeconds=12` chưa chứng minh setting timeout bằng 12; cần kiểm tra setter/placeholder nào đã áp dụng biến đó.

Một test tích hợp có thể assert các setting quan trọng và thực thi mapper trên dữ liệu fixture. Với ví dụ camel case, kiểm tra giá trị `displayName` sau khi đọc cột `display_name`, không chỉ kiểm tra ứng dụng khởi động được.

Không ghi toàn bộ variables ra log nếu tập biến có dữ liệu nhạy cảm. Chỉ quan sát các giá trị chẩn đoán cần thiết.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Đặt setting nhưng hành vi không đổi | Có đặt nhầm vào `configuration-properties` mà không có nơi dùng biến không? |
| Lỗi tạo factory khi thêm config XML | Có đồng thời `config-location` và `configuration` không? |
| Lỗi chuyển chuỗi timeout sang số | Placeholder chưa được thay hoặc giá trị biến không phải số hợp lệ |
| Một biến không được tìm thấy | Tên biến khác chữ hoa/chữ thường hoặc khác dạng viết giữa YAML và XML |
| Chạy profile này đúng, profile khác sai | Nguồn cấu hình hoặc override môi trường khác nhau |
| Đặt property nhưng factory riêng không nhận | Code tự tạo factory chưa áp dụng properties/setting tương ứng |
| Có biến trong `getVariables()` nhưng setting khác mong đợi | Biến chưa được tiêu thụ, hoặc nơi tiêu thụ/ghi đè không như dự kiến |
| Kết quả mapping đúng ở statement này nhưng sai ở statement khác | Có result map/alias hoặc cấu hình ánh xạ riêng; không chỉ do setting toàn cục |

Khi có lỗi, hãy xác định nó nằm ở bước Spring binding, MyBatis thay biến, phân tích XML hay thực thi mapper. Sửa ở đúng tầng thường đơn giản hơn việc chuyển toàn bộ cấu hình sang một hình thức khác.

## 14. Cách tổ chức cấu hình dễ hiểu

Với ứng dụng không cần MyBatis config XML riêng, dùng `mybatis.configuration` cho các setting chuẩn và chỉ dùng `configuration-properties` khi thực sự có placeholder cần biến cấu hình.

Với ứng dụng đã dùng XML làm nguồn định nghĩa settings, dùng `config-location` và truyền biến từ Spring Boot qua `configuration-properties`. Giữ tên biến rõ ràng và tránh khai báo cùng setting ở nhiều nơi mà không có quy tắc.

Ranh giới cần nhớ là: `configuration-properties` cung cấp giá trị để tham chiếu; `Configuration` chứa hành vi cuối cùng mà MyBatis thực thi. Khi một cấu hình không có tác dụng, hãy tìm đường từ giá trị đầu vào đến setting thực tế, thay vì chỉ nhìn tên khóa có vẻ đúng.