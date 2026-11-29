# Tùy biến cấu hình bằng các điểm mở rộng của starter

MyBatis Spring Boot starter cung cấp các điểm mở rộng để ứng dụng thay đổi cấu hình mà vẫn sử dụng quá trình tạo `SqlSessionFactory` tự động. Hai điểm thường gặp là `ConfigurationCustomizer` và `SqlSessionFactoryBeanCustomizer`; ngoài ra, một số bean như `Interceptor`, `TypeHandler` hoặc `DatabaseIdProvider` có thể được starter đưa vào factory.

Chọn đúng điểm mở rộng giúp giữ cấu hình rõ ràng: thuộc tính tĩnh đặt trong YAML, chính sách cần mã Java đặt trong customizer, còn thành phần hành vi được đăng ký bằng loại bean phù hợp. Không cần tự xây lại toàn bộ factory chỉ để thêm một tùy biến nhỏ.

## 1. Trước hết phải biết ai đang tạo factory

Các điểm mở rộng của starter tham gia vào đường tự cấu hình mà starter cung cấp. Có một bean customizer trong Spring context không có nghĩa nó tự chỉnh mọi factory ở mọi nơi.

```text
Starter được kích hoạt
    |
    +-- đọc MybatisProperties và các bean mở rộng
    |
    +-- chuẩn bị Configuration / SqlSessionFactoryBean
    |
    +-- áp dụng các customizer tương ứng
    |
    +-- xây dựng SqlSessionFactory
```

Nếu ứng dụng tự khai báo một `SqlSessionFactory`, bước tạo factory tự động có thể rút lui. Khi đó, mã tạo factory phải chủ động áp dụng cấu hình và thành phần mở rộng mong muốn; customizer của starter không phải một bộ hậu xử lý toàn cục tự chạy trên mọi factory.

Các interface được trình bày trong bài cần tồn tại ở phiên bản starter của dự án. Chọn phiên bản tương thích với Spring Boot và Java đang dùng, thay vì sao chép một import từ ví dụ vào một thế hệ thư viện không hỗ trợ nó.

## 2. Chọn đúng công cụ cho từng nhu cầu

| Nhu cầu | Cách thường phù hợp |
|---|---|
| Đặt setting tĩnh như ánh xạ tên cột hoặc timeout mặc định | `mybatis.configuration.*` |
| Đặt đường dẫn XML, package alias hoặc package handler | Các thuộc tính `mybatis.*` tương ứng |
| Thay đổi đối tượng cấu hình MyBatis bằng Java | `ConfigurationCustomizer` |
| Điều chỉnh bước chuẩn bị `SqlSessionFactoryBean` | `SqlSessionFactoryBeanCustomizer` |
| Can thiệp một điểm thực thi được MyBatis hỗ trợ | Bean `Interceptor` |
| Chuyển đổi một kiểu Java với JDBC | Bean `TypeHandler` hoặc đăng ký handler phù hợp |
| Chọn statement theo hệ quản trị cơ sở dữ liệu | Bean `DatabaseIdProvider` |

Customizer cấu hình và plugin thực thi không cùng vai trò. Customizer thường chạy lúc khởi tạo hạ tầng; interceptor chạy ở các điểm thực thi mà plugin khai báo.

## 3. Dùng thuộc tính khi chỉ cần giá trị tĩnh

Ví dụ:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 15
```

Các giá trị này dễ nhìn thấy trong cấu hình môi trường và không cần một lớp Java riêng chỉ để gọi setter tương ứng.

Không đặt cùng một giá trị ở YAML, file cấu hình XML và nhiều customizer rồi dựa vào việc ghi đè để đoán kết quả cuối cùng. Khi một setting có nhiều nơi sở hữu, việc chẩn đoán cấu hình thực tế trở nên khó khăn hơn.

Nếu dùng `mybatis.config-location` để nạp file cấu hình MyBatis, cần xem cách phiên bản starter kết hợp hoặc giới hạn các nguồn cấu hình. Không mặc định rằng mọi setting từ XML và `mybatis.configuration` luôn được cộng dồn hợp lệ.

## 4. ConfigurationCustomizer: chỉnh cấu hình MyBatis

Interface này làm việc với `org.apache.ibatis.session.Configuration`, tức đối tượng giữ các thiết lập cốt lõi của MyBatis.

Ví dụ minh họa áp dụng timeout từ một chính sách cấu hình của ứng dụng:

```java
package example.config;

import org.mybatis.spring.boot.autoconfigure.ConfigurationCustomizer;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MyBatisPolicyConfig {

    @Bean
    public ConfigurationCustomizer statementTimeoutPolicy(
            @Value("${app.persistence.statement-timeout-seconds:15}")
            int timeoutSeconds) {
        if (timeoutSeconds <= 0) {
            throw new IllegalArgumentException("Timeout phải lớn hơn 0");
        }

        return mybatisConfiguration ->
                mybatisConfiguration.setDefaultStatementTimeout(timeoutSeconds);
    }
}
```

Ví dụ này hữu ích khi chính sách cần được kiểm tra hoặc tính toán trong Java. Nếu chỉ cần một số cố định cho từng môi trường, `mybatis.configuration.default-statement-timeout` thường ngắn gọn hơn.

Tên biến `mybatisConfiguration` giúp phân biệt đối tượng cấu hình MyBatis với annotation `@Configuration` của Spring.

### 4.1. Những việc phù hợp với điểm mở rộng này

Tùy nhu cầu, customizer có thể đặt các setting hỗ trợ bằng Java, đăng ký alias tường minh vào registry hoặc thiết lập một thành phần cốt lõi của MyBatis mà API cấu hình cho phép.

Nên giữ customizer nhỏ và có một mục đích rõ ràng. Không chạy truy vấn nghiệp vụ hoặc bắt đầu giao dịch trong lúc đang cấu hình factory.

Đặc biệt, không inject chính factory đang được tạo vào customizer cần chạy trước khi factory hoàn tất. Quan hệ đó có thể tạo vòng phụ thuộc trong quá trình khởi tạo bean.

### 4.2. Customizer không sửa các statement đã được xây tùy tiện

Thời điểm áp dụng cấu hình quan trọng vì nhiều setting được dùng khi dựng mapped statement hoặc result mapping. Thay một thuộc tính sau khi factory đã phục vụ yêu cầu không tương đương việc xây lại tất cả metadata liên quan.

Hãy coi customizer là cấu hình lúc khởi tạo. Không dùng nó như API thay đổi setting theo từng request, người dùng hoặc giao dịch đang chạy.

## 5. SqlSessionFactoryBeanCustomizer: chỉnh bước tạo factory

`SqlSessionFactoryBeanCustomizer` nhận đối tượng `SqlSessionFactoryBean` mà starter đang chuẩn bị trước khi lấy `SqlSessionFactory` hoàn chỉnh.

Điểm này phù hợp với các tùy biến thuộc quá trình xây dựng factory, ví dụ phối hợp tài nguyên Mapper từ một module tùy chọn. Nó khác với `ConfigurationCustomizer`, vốn làm việc với cấu hình lõi MyBatis.

### 5.1. Ví dụ bổ sung XML khi bật một module

Giả sử ứng dụng muốn nạp thêm Mapper XML của module audit khi `app.persistence.audit-mappers-enabled=true`. Các đường dẫn tĩnh thông thường vẫn nằm trong `mybatis.mapper-locations`.

```java
package example.config;

import java.io.IOException;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.Set;

import org.mybatis.spring.boot.autoconfigure.MybatisProperties;
import org.mybatis.spring.boot.autoconfigure.SqlSessionFactoryBeanCustomizer;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;

@Configuration
public class OptionalMapperConfig {

    @Bean
    @ConditionalOnProperty(
            prefix = "app.persistence",
            name = "audit-mappers-enabled",
            havingValue = "true"
    )
    public SqlSessionFactoryBeanCustomizer auditMapperResources(
            MybatisProperties properties) throws IOException {
        Set<Resource> resources = new LinkedHashSet<>(
                Arrays.asList(properties.resolveMapperLocations()));

        resources.addAll(Arrays.asList(
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:audit-mapper/**/*.xml")));

        Resource[] mergedResources = resources.toArray(new Resource[0]);
        return factoryBean -> factoryBean.setMapperLocations(mergedResources);
    }
}
```

Đoạn mã giữ các tài nguyên từ thuộc tính của starter rồi bổ sung tài nguyên module. Đây là chủ đích quan trọng: gọi `setMapperLocations` với riêng đường dẫn bổ sung có thể thay thế tập tài nguyên đã được cấu hình trước đó.

Nếu danh sách tài nguyên không phụ thuộc logic module, khai báo nhiều mẫu đường dẫn trong thuộc tính thường dễ duy trì hơn customizer này.

Nạp XML không thay thế việc đăng ký Mapper interface vào Spring. Package interface của module vẫn cần được quét hoặc đăng ký theo thiết kế tương ứng.

### 5.2. Cẩn thận với setter có nghĩa thay thế

Một số API nhận mảng hoặc đối tượng cấu hình là thao tác đặt lại giá trị, không phải tự động thêm vào danh sách có sẵn. Khi customizer gọi chúng, cần xác định rõ liệu có đang ghi đè tài nguyên, plugin hoặc handler mà starter vừa thu thập hay không.

Không suy luận rằng mọi lời gọi `set...` đều cộng dồn an toàn. Đọc hợp đồng API đang dùng và kiểm tra cấu hình cuối cùng của factory.

## 6. Đăng ký Interceptor dưới dạng bean

Với starter hỗ trợ tự tích hợp các bean `Interceptor`, ứng dụng có thể khai báo plugin MyBatis để nó được đưa vào factory tự cấu hình:

```java
@Bean
public Interceptor statementObserver() {
    return new StatementObserverInterceptor();
}
```

`Interceptor` thuộc `org.apache.ibatis.plugin`; `StatementObserverInterceptor` là lớp triển khai do dự án viết. Plugin vẫn phải khai báo đúng điểm intercept và tuân thủ hợp đồng của MyBatis.

Không cần đồng thời đưa cùng một plugin vào cấu hình XML, bean tự động và một customizer gọi `setPlugins` nếu mục tiêu chỉ là đăng ký một lần. Đăng ký lặp có thể khiến hành vi quan sát hoặc biến đổi được thực hiện nhiều lần.

Nếu plugin đo thời gian, hãy đặt tên phép đo theo điểm thực thi thật. Ví dụ thời gian của một lời gọi ghi ở Executor BATCH có thể là thời gian thêm vào batch, chưa phải toàn bộ thời gian cơ sở dữ liệu thực thi batch lúc flush.

Nếu plugin sửa SQL hoặc tham số, việc đăng ký tự động không bảo đảm nó tương thích với cache, batch và các plugin khác. Cần kiểm chứng các luồng dữ liệu liên quan.

## 7. Bean TypeHandler và DatabaseIdProvider

### 7.1. TypeHandler cần Spring quản lý

Một handler chuyển đổi kiểu có thể được khai báo là bean để starter tích hợp vào factory. Cách này hữu ích khi thực sự cần một đối tượng được Spring tạo, thay vì để MyBatis khởi tạo lớp từ package scan.

```java
@Bean
public OrderStatusTypeHandler orderStatusTypeHandler() {
    return new OrderStatusTypeHandler();
}
```

Handler vẫn phải mô tả đúng Java type/JDBC type và quy tắc đọc ghi. Đừng vừa quét package chứa cùng lớp vừa tạo bean theo một đường khác mà chưa xác định đăng ký nào là nguồn chính.

Chỉ đưa các phụ thuộc cần thiết vào handler; tránh để một chuyển đổi dữ liệu đơn giản kéo theo cả service nghiệp vụ hoặc một đường truy vấn khác trong lúc đọc kết quả.

### 7.2. DatabaseIdProvider

Nếu Mapper có SQL dành riêng cho từng hệ quản trị, có thể cung cấp một `DatabaseIdProvider`:

```java
@Bean
public DatabaseIdProvider databaseIdProvider() {
    VendorDatabaseIdProvider provider = new VendorDatabaseIdProvider();

    Properties vendors = new Properties();
    vendors.setProperty("PostgreSQL", "postgres");
    vendors.setProperty("H2", "h2");

    provider.setProperties(vendors);
    return provider;
}
```

Các lớp provider thuộc `org.apache.ibatis.mapping`; `Properties` thuộc `java.util`. Các giá trị tên sản phẩm cần phù hợp metadata mà driver thực tế trả về.

Mapped statement có thể dùng `databaseId` tương ứng:

```xml
<select id="findCurrentTime" resultType="java.time.LocalDateTime"
        databaseId="postgres">
    SELECT localtimestamp
</select>
```

Ví dụ chỉ minh họa liên kết ID với statement. `DatabaseIdProvider` chọn biến thể SQL trong cấu hình; nó không phải cơ chế định tuyến từng request sang nhiều nguồn dữ liệu.

## 8. Thứ tự tùy biến và quyền sở hữu cấu hình

Nhiều customizer có thể cùng tồn tại trong Spring context. Khi cần một thứ tự xác định, dùng cơ chế thứ tự bean phù hợp như `@Order` và kiểm chứng cách phiên bản starter thu thập, áp dụng chúng.

Tuy nhiên, thứ tự không nên là cách chính để giải quyết cấu hình xung đột. Ví dụ:

```text
Customizer A đặt timeout = 10
Customizer B đặt timeout = 30
YAML cũng đặt timeout = 15
```

Trước khi hỏi giá trị nào thắng, nên xác định thành phần nào sở hữu chính sách timeout. Một nơi sở hữu duy nhất dễ hiểu hơn việc dựa vào thứ tự ghi đè giữa nhiều nguồn.

Tương tự, customizer ở mức factory có thể tác động đến những thành phần đã được chuẩn bị từ properties hoặc bean. Không xem các điểm mở rộng là các ngăn độc lập không bao giờ ảnh hưởng nhau.

## 9. Nhiều factory và factory thủ công

Trong ứng dụng một nguồn dữ liệu, starter thường có thể cung cấp một bộ factory/template mặc định. Với nhiều nguồn hoặc nhiều factory, mỗi factory có cấu hình riêng.

Một bean `ConfigurationCustomizer` không tự cho biết nó dành cho factory bán hàng hay factory báo cáo. Nếu chuyển sang xây dựng các factory thủ công, cần thiết kế rõ:

- Factory nào nhận setting và registry nào.
- Plugin, handler hoặc database provider nào áp dụng cho từng factory.
- Có gọi customizer dùng chung hay có cấu hình riêng theo nhóm.
- Mapper scan và transaction manager nào liên kết với factory đó.

Không mặc định rằng cơ chế auto-configuration sẽ lặp toàn bộ customizer trên mọi factory do người dùng tạo. Nếu mã thủ công muốn tái sử dụng các customizer, chính mã đó phải điều phối chúng theo chủ đích.

Tương tự, một bean `Interceptor` có trong context chưa chứng minh mọi factory đều sử dụng nó. Cần nhìn vào cấu hình factory thực tế phục vụ Mapper.

## 10. Giữ tùy biến ở thời điểm khởi tạo

Customizer nên cấu hình đối tượng trước khi factory được sử dụng. Tránh lưu đối tượng `Configuration` hoặc `SqlSessionFactoryBean` vào một service rồi thay đổi theo từng lời gọi.

Một số metadata, mapped statement và ánh xạ đã được tạo có thể giữ quyết định cấu hình từ trước. Thay đổi setting ở runtime không tương đương một quá trình khởi tạo đồng bộ và an toàn.

Nếu yêu cầu là hành vi theo statement, hãy xem cấu hình statement hoặc plugin được thiết kế đúng điểm mở rộng. Nếu yêu cầu là nhiều nguồn dữ liệu, xem cấu trúc factory và routing phù hợp. Không dùng customizer khởi tạo như một bộ điều khiển giao dịch đang chạy.

## 11. Kiểm tra kết quả tùy biến

Sau khi context khởi tạo, quan sát factory mà Mapper thực sự sử dụng:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

System.out.println(configuration.getDefaultStatementTimeout());

configuration.getInterceptors().forEach(interceptor ->
        System.out.println(interceptor.getClass().getName()));
```

Nếu customizer bổ sung Mapper XML, kiểm tra statement dự kiến có trong cấu hình và gọi một truy vấn đại diện. Nếu đăng ký handler, kiểm tra cả hướng ghi và hướng đọc bằng giá trị thật.

Một kiểm thử tích hợp nên tập trung vào kết quả của tùy biến:

| Tùy biến | Điều cần xác nhận |
|---|---|
| Setting cấu hình | Giá trị cuối cùng đúng tại factory thực tế |
| Tài nguyên XML bổ sung | Statement được nạp, không trùng ID và gọi được qua Mapper |
| Interceptor | Được đăng ký đúng số lần và chạy ở điểm mong muốn |
| TypeHandler | Chuyển đổi đúng dữ liệu Java/JDBC, gồm null và dữ liệu không hợp lệ |
| DatabaseIdProvider | Factory chọn ID phù hợp và dùng biến thể statement dự kiến |

Context khởi động thành công là bước đầu. Hành vi thực thi mới xác nhận plugin, tài nguyên và registry phối hợp đúng với SQL của ứng dụng.

## 12. Các dấu hiệu tùy biến chưa được áp dụng

| Hiện tượng | Điểm cần kiểm tra |
|---|---|
| Customizer có trong mã nhưng không chạy | Lớp cấu hình có được nạp, bean có được tạo và starter có đang tạo factory không |
| Setting vẫn giữ giá trị khác | Nguồn cấu hình xung đột, customizer khác hoặc kiểm tra nhầm factory |
| Mất các XML đã khai báo trong YAML | Customizer dùng setter thay thế danh sách mà không giữ tài nguyên cũ |
| Plugin chạy hai lần | Đăng ký lặp qua bean, XML hoặc customizer |
| Handler bean không được chọn | Factory thủ công, registry/mapping không khớp hoặc đăng ký vào factory khác |
| Tạo bean bị vòng phụ thuộc | Customizer cần factory trong khi factory cần customizer để hoàn tất |
| Chỉ một nguồn dữ liệu nhận tùy biến | Cơ chế tự cấu hình và cấu hình từng factory đang khác nhau |

Khi chẩn đoán, xác định đường tạo factory trước, rồi kiểm tra bean customizer và trạng thái cấu hình cuối cùng. Thứ tự này giúp phân biệt “không được gọi” với “đã gọi nhưng bị ghi đè hoặc áp dụng nhầm đối tượng”.

## 13. Nguyên tắc lựa chọn điểm mở rộng

Bắt đầu từ thuộc tính có sẵn cho cấu hình tĩnh. Dùng `ConfigurationCustomizer` khi cần logic cấu hình lõi bằng Java, dùng `SqlSessionFactoryBeanCustomizer` khi cần can thiệp bước xây dựng factory và dùng các bean mở rộng cho đúng thành phần hành vi của MyBatis.

Giữ mỗi tùy biến có một mục đích rõ ràng, tránh đăng ký trùng và kiểm tra trên factory thật. Khi cần tự tạo factory, hãy coi đó là việc nhận quyền sở hữu toàn bộ mối liên kết cấu hình tương ứng, thay vì mặc định các điểm mở rộng của starter vẫn tự áp dụng như trước.
