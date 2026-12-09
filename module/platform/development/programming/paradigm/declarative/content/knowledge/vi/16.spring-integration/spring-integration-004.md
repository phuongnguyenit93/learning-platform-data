# Điều kiện cấu hình, profile và tập thành phần có hiệu lực

Một ứng dụng Spring có thể chứa nhiều cách triển khai cho cùng một vai trò: cơ sở dữ liệu thật hoặc cơ sở dữ liệu giả cho kiểm thử, gửi email qua SMTP hoặc ghi email ra log, lưu file cục bộ hoặc lưu trên object storage. Không phải mọi thành phần đều phù hợp với mọi môi trường. Spring cung cấp profiles và các điều kiện cấu hình để quyết định bean nào được đăng ký trong ApplicationContext.

Đây là cách tổ chức khai báo: cấu hình mô tả điều kiện để một bean hoặc một nhóm bean được đưa vào context; container đánh giá điều kiện trong quá trình xây dựng context rồi tạo tập bean phù hợp. Tập thành phần có hiệu lực phụ thuộc vào profile đang hoạt động, thuộc tính cấu hình, classpath, các bean khác và những điều kiện mà ứng dụng khai báo.

Điều quan trọng là phân biệt ba việc: một bean definition có được đăng ký hay không, bean có được khởi tạo hay không, và bean được chọn để inject khi có nhiều ứng viên. Profiles và conditional annotations chủ yếu điều khiển việc đăng ký; lazy initialization ảnh hưởng thời điểm khởi tạo; @Primary và @Qualifier giúp chọn ứng viên khi inject.

## 1. ApplicationContext và tập bean có hiệu lực

ApplicationContext là container trung tâm của Spring. Khi khởi động, Spring đọc các nguồn cấu hình, xử lý component scan, configuration class, bean method, điều kiện và các bean definition. Sau đó container khởi tạo những bean cần thiết theo scope và chế độ khởi tạo.

Có thể mô hình hóa khái quát:

~~~text
Nguồn cấu hình + Profiles + Properties + Classpath
                         |
                         v
               Configuration processing
                         |
             +-----------+-----------+
             |                       |
             v                       v
       Component scan          @Configuration
             |                 và @Bean methods
             +-----------+-----------+
                         |
                         v
                Evaluate conditions
                         |
                         v
                Bean definitions được chọn
                         |
                         v
              Dependency resolution / creation
                         |
                         v
                ApplicationContext sẵn sàng
~~~

Ví dụ, môi trường production có thể đăng ký SmtpEmailSender, còn môi trường test đăng ký InMemoryEmailSender. Hai bean cùng thực hiện một interface nhưng chỉ một cấu hình được chọn trong mỗi context.

~~~java
public interface EmailSender {
    void send(String recipient, String message);
}
~~~

~~~java
@Configuration
@Profile("production")
class ProductionEmailConfiguration {
    @Bean
    EmailSender emailSender() {
        return new SmtpEmailSender();
    }
}

@Configuration
@Profile("test")
class TestEmailConfiguration {
    @Bean
    EmailSender emailSender() {
        return new InMemoryEmailSender();
    }
}
~~~

Khi profile production hoạt động, cấu hình test không được áp dụng. Khi profile test hoạt động, cấu hình production không được áp dụng. Nếu không profile nào phù hợp và không có bean khác cung cấp EmailSender, nơi inject EmailSender có thể thất bại lúc khởi động.

## 2. Spring Profile dùng để chọn cấu hình theo môi trường

Profile là nhãn mô tả một nhóm cấu hình cần bật trong một context. Các tên thường gặp là dev, test, staging và production, nhưng ứng dụng có thể định nghĩa profile theo năng lực hoặc vai trò như local-mail, cloud-storage hay metrics.

Đánh dấu configuration class:

~~~java
@Configuration
@Profile("production")
class ProductionDataSourceConfiguration {
    @Bean
    DataSource dataSource() {
        return createProductionDataSource();
    }
}
~~~

Hoặc đánh dấu một bean cụ thể:

~~~java
@Component
@Profile("development")
class ConsoleNotificationSender implements NotificationSender {
    // ...
}
~~~

@Profile cũng có thể đặt trên phương thức @Bean:

~~~java
@Configuration
class NotificationConfiguration {
    @Bean
    @Profile("development")
    NotificationSender consoleSender() {
        return new ConsoleNotificationSender();
    }

    @Bean
    @Profile("production")
    NotificationSender smtpSender() {
        return new SmtpNotificationSender();
    }
}
~~~

Điều kiện profile được đánh giá trong lúc Spring xử lý cấu hình. Bean không được đăng ký trong context nếu biểu thức profile không khớp.

### Kích hoạt profile

Có thể kích hoạt profile bằng thuộc tính spring.profiles.active:

~~~yaml
spring:
  profiles:
    active: development
~~~

Hoặc qua biến môi trường:

~~~text
SPRING_PROFILES_ACTIVE=production
~~~

Hoặc qua tham số dòng lệnh:

~~~bash
java -jar app.jar --spring.profiles.active=production
~~~

Có thể kích hoạt nhiều profile cùng lúc, ví dụ:

~~~text
SPRING_PROFILES_ACTIVE=production,metrics
~~~

Khi đó cả cấu hình production và metrics có thể được áp dụng. Nếu chúng cùng khai báo bean trùng tên hoặc cùng cung cấp một dependency mà không có quy tắc giải quyết rõ ràng, context có thể lỗi hoặc việc chọn bean trở nên mơ hồ.

Nếu không có profile active nào, Spring sử dụng profile mặc định có tên default cho những điều kiện phù hợp với profile mặc định. Có thể thay tên profile mặc định bằng spring.profiles.default. Một profile default không có nghĩa tất cả bean đều được bật; chỉ những cấu hình không yêu cầu profile cụ thể hoặc khai báo phù hợp với default mới được áp dụng.

### Biểu thức profile

@Profile hỗ trợ biểu thức:

~~~java
@Profile("production & cloud")
class CloudProductionConfiguration {
}

@Profile("development | test")
class LocalSupportConfiguration {
}

@Profile("!production")
class NonProductionConfiguration {
}
~~~

- Dấu & yêu cầu tất cả profile được nối phải hoạt động.
- Dấu | cho phép một trong các profile hoạt động.
- Dấu ! phủ định profile.
- Có thể dùng ngoặc để nhóm biểu thức phức tạp.

Khi kết hợp AND và OR, hãy dùng ngoặc để thể hiện rõ ý định và tránh biểu thức khó đọc.

## 3. Tổ chức profile trong Spring Boot

Từ Spring Boot 2.4, cơ chế Config Data chuẩn hóa cách nạp cấu hình theo profile. Một file cấu hình cơ sở có thể được bổ sung bởi file theo profile, ví dụ:

~~~text
application.yaml
application-development.yaml
application-production.yaml
~~~

Ví dụ:

~~~yaml
# application.yaml
server:
  port: 8080

app:
  feature:
    reports: false
~~~

~~~yaml
# application-development.yaml
app:
  feature:
    reports: true
~~~

Khi profile development hoạt động, cấu hình riêng cho profile được nạp cùng cấu hình cơ sở theo quy tắc Config Data của Spring Boot. Giá trị cuối cùng còn phụ thuộc thứ tự và mức ưu tiên của các property source khác.

### Profile groups

Một profile có thể đại diện cho một nhóm profile con. Ví dụ:

~~~yaml
spring:
  profiles:
    group:
      production:
        - prod-database
        - smtp
        - metrics
~~~

Khi production được kích hoạt, các profile trong nhóm cũng được kích hoạt. Cách này giúp người vận hành chọn một tên môi trường trong khi cấu hình được chia thành các nhóm năng lực.

Profile group hữu ích khi cần tái sử dụng các cấu hình con, nhưng không nên biến nó thành một danh sách ẩn quá dài. Hãy ghi rõ profile nào kéo theo profile nào và kiểm tra các tổ hợp có thể tạo xung đột. Các thuộc tính điều khiển profile như active, include, group và default phải được khai báo trong document không gắn điều kiện profile.

### Kích hoạt document theo profile

Spring Boot cho phép một document trong file cấu hình chỉ có hiệu lực khi profile expression phù hợp:

~~~yaml
app:
  banner: "Default banner"
---
spring:
  config:
    activate:
      on-profile: production
app:
  banner: "Production banner"
~~~

Document thứ hai chỉ được kích hoạt khi profile production phù hợp. Thuộc tính spring.config.activate.on-profile dùng để điều kiện hóa document. Nó khác với spring.profiles.active: một thuộc tính chọn profile hoạt động, thuộc tính kia quyết định document nào được nạp khi điều kiện profile khớp.

Spring Boot không cho phép khai báo spring.profiles.active, spring.profiles.include, spring.profiles.group hoặc spring.profiles.default bên trong document đã được kích hoạt theo profile. Các thuộc tính điều khiển profile như vậy cần được đặt trong document không gắn điều kiện profile theo quy tắc Config Data.

## 4. Property source và thứ tự ưu tiên cấu hình

Một điều kiện như @ConditionalOnProperty không tự đọc trực tiếp một file cụ thể. Nó truy vấn Environment, nơi hợp nhất nhiều property source. Giá trị cuối cùng có thể đến từ:

- application.yaml hoặc application.properties.
- File cấu hình theo profile.
- Biến môi trường.
- Java system properties.
- Tham số dòng lệnh.
- Test property source hoặc giá trị được thêm qua API.
- Nguồn cấu hình ngoài được Spring Boot hoặc ứng dụng tích hợp.

Spring Boot có thứ tự ưu tiên property source được quy định. Nói chung, nguồn có độ ưu tiên cao hơn có thể ghi đè nguồn thấp hơn; ví dụ tham số dòng lệnh và biến môi trường thường có thể ghi đè giá trị trong file cấu hình. Tuy nhiên, khi debug cần kiểm tra property source thực tế và phiên bản Spring Boot đang dùng thay vì suy luận từ tên file.

Ví dụ:

~~~yaml
app:
  mail:
    enabled: false
~~~

Nếu biến môi trường APP_MAIL_ENABLED=true được cung cấp, giá trị trong Environment có thể trở thành true theo quy tắc relaxed binding và thứ tự ưu tiên của Spring Boot. Conditional annotation nhìn thấy giá trị đã được resolve trong Environment, không nhất thiết là giá trị trong file YAML gốc.

Không nên lưu secret trực tiếp trong file cấu hình được commit. Hãy dùng secret store hoặc cơ chế cung cấp secret phù hợp và bảo đảm giá trị không bị lộ trong diagnostic hay log.

## 5. @Conditional là cơ chế nền cho điều kiện cấu hình

Spring Framework cung cấp @Conditional để chỉ đăng ký cấu hình hoặc bean khi một Condition trả về true.

~~~java
@Configuration
@Conditional(FeatureEnabledCondition.class)
class FeatureConfiguration {
    @Bean
    FeatureService featureService() {
        return new FeatureService();
    }
}
~~~

Condition triển khai logic kiểm tra:

~~~java
public class FeatureEnabledCondition implements Condition {
    @Override
    public boolean matches(
            ConditionContext context,
            AnnotatedTypeMetadata metadata) {
        String value = context.getEnvironment()
            .getProperty("app.feature.enabled");
        return Boolean.parseBoolean(value);
    }
}
~~~

Ví dụ trên kiểm tra property app.feature.enabled. Nếu giá trị được phân tích thành true, cấu hình được chọn; nếu không, cấu hình không được áp dụng.

Condition nên đọc context được cung cấp như Environment, BeanFactory, ResourceLoader hoặc ClassLoader. Không nên khởi tạo ứng dụng phụ hoặc thực hiện side effect trong matches(): điều kiện có thể được đánh giá trong giai đoạn xử lý cấu hình và không phải nơi để gửi request, ghi dữ liệu hoặc tạo tài nguyên bên ngoài.

### Điều kiện có thể áp dụng ở đâu?

@Conditional có thể được dùng trên configuration class và @Bean method. Các annotation điều kiện khác của Spring Boot được xây dựng dựa trên cơ chế này và có thể được đặt trên auto-configuration hoặc bean method theo hợp đồng của annotation.

Nếu điều kiện trên configuration class không khớp, các bean method bên trong cấu hình đó không được xử lý như nguồn đăng ký bean. Nếu điều kiện đặt trên một @Bean method không khớp, bean definition từ method đó không được đăng ký.

## 6. Các conditional annotation thường dùng trong Spring Boot

Spring Boot cung cấp các annotation giúp biểu đạt những điều kiện phổ biến mà không cần tự viết Condition.

| Annotation | Điều kiện điển hình | Ví dụ sử dụng |
|---|---|---|
| @ConditionalOnProperty | Một property có giá trị phù hợp. | Chỉ bật tích hợp thanh toán khi app.payment.enabled=true. |
| @ConditionalOnClass | Một class có trên classpath. | Chỉ cấu hình client khi thư viện client được thêm. |
| @ConditionalOnMissingClass | Một class không có trên classpath. | Chọn fallback khi driver hoặc integration không tồn tại. |
| @ConditionalOnBean | Một bean phù hợp đã có trong context. | Tạo adapter khi có client bean. |
| @ConditionalOnMissingBean | Chưa có bean phù hợp. | Cung cấp implementation mặc định có thể được ứng dụng thay thế. |
| @ConditionalOnResource | Resource được chỉ định tồn tại. | Bật cấu hình khi có file schema hoặc script. |
| @ConditionalOnWebApplication | Ứng dụng thuộc loại web phù hợp. | Chỉ cấu hình thành phần web trong web context. |
| @ConditionalOnNotWebApplication | Ứng dụng không phải web application. | Cung cấp cấu hình cho tác vụ command-line. |

Các annotation trên thuộc Spring Boot, không phải tất cả đều thuộc Spring Framework core. Cần dùng đúng dependency và phiên bản Spring Boot có cung cấp chúng.

### @ConditionalOnProperty

Ví dụ chỉ đăng ký client khi tính năng được bật:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    @ConditionalOnProperty(
        prefix = "app.payment",
        name = "enabled",
        havingValue = "true",
        matchIfMissing = false
    )
    PaymentClient paymentClient() {
        return new HttpPaymentClient();
    }
}
~~~

~~~yaml
app:
  payment:
    enabled: true
~~~

Các thuộc tính quan trọng:

- prefix là phần tên property dùng chung.
- name chỉ định property cần kiểm tra.
- havingValue chỉ định giá trị phải khớp.
- matchIfMissing quyết định điều kiện có khớp khi property không tồn tại hay không.

Mặc định matchIfMissing là false. Nếu không chỉ định havingValue, Spring Boot dùng quy tắc mặc định: property khớp nếu giá trị không bằng chuỗi false, không nhất thiết chỉ khi giá trị là true. Với cờ bật/tắt, nên chỉ rõ havingValue = "true" để ý định không mơ hồ.

Nếu property có thể mang giá trị true, false, auto hoặc disabled, hãy định nghĩa rõ miền giá trị và dùng điều kiện phù hợp. Không nên coi một chuỗi bất kỳ khác false là trạng thái bật nếu hợp đồng yêu cầu Boolean nghiêm ngặt.

### @ConditionalOnClass

~~~java
@Configuration
@ConditionalOnClass(name = "com.example.payment.PaymentSdk")
class PaymentSdkConfiguration {
    // ...
}
~~~

Điều kiện này hữu ích cho thư viện tự động cấu hình tùy chọn. Nếu SDK không có trên classpath, cấu hình tương ứng không được áp dụng. Dạng name là chuỗi giúp tránh phải tham chiếu trực tiếp tới class tùy chọn ở nơi có thể được load trước khi class đó tồn tại.

### @ConditionalOnMissingBean

~~~java
@Configuration
class DefaultClockConfiguration {
    @Bean
    @ConditionalOnMissingBean(Clock.class)
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

Nếu ứng dụng đã cung cấp một bean Clock phù hợp, bean mặc định không được đăng ký. Đây là mẫu thường gặp trong auto-configuration để ứng dụng có thể override implementation mặc định.

Điều kiện bean phụ thuộc vào những bean definition mà Spring đã biết tại thời điểm đánh giá. Trong auto-configuration, thứ tự cấu hình có thể quan trọng; các auto-configuration có thể dùng @AutoConfigureBefore, @AutoConfigureAfter hoặc @AutoConfigureOrder để điều khiển thứ tự phù hợp. Không nên dùng @ConditionalOnMissingBean như một cách tùy tiện để giải quyết mọi xung đột bean trong cấu hình ứng dụng.

## 7. Profile, property condition và bean selection giải quyết việc khác nhau

Ba cơ chế thường bị nhầm:

| Cơ chế | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| @Profile | Nhóm cấu hình này có dành cho profile đang hoạt động không? | Cấu hình SMTP chỉ cho production. |
| @ConditionalOnProperty | Một cờ hoặc giá trị cấu hình có thỏa điều kiện không? | Bật/tắt payment integration. |
| @Primary / @Qualifier | Khi có nhiều bean đã đăng ký, bean nào được inject? | Chọn implementation chính hoặc bean có qualifier cụ thể. |

@Primary không ngăn bean khác được đăng ký. Nó chỉ giúp Spring chọn ứng viên ưu tiên trong một số tình huống injection theo type. @Qualifier thu hẹp lựa chọn theo qualifier. Nếu hai bean cùng tồn tại và không có cách chọn phù hợp, injection có thể mơ hồ.

Ví dụ:

~~~java
@Bean
@Primary
NotificationSender defaultSender() {
    return new SmtpNotificationSender();
}

@Bean
@Qualifier("audit")
NotificationSender auditSender() {
    return new AuditLogNotificationSender();
}
~~~

Nếu muốn loại hẳn một implementation khỏi context trong môi trường nhất định, dùng profile hoặc condition trên bean definition thay vì chỉ dựa vào @Primary.

## 8. Kết hợp profile và property condition

Một cấu hình có thể cần đồng thời hai điều kiện: đúng môi trường và feature flag được bật.

~~~java
@Configuration
@Profile("production")
class ProductionSearchConfiguration {
    @Bean
    @ConditionalOnProperty(
        prefix = "app.search",
        name = "enabled",
        havingValue = "true"
    )
    SearchClient searchClient() {
        return new RemoteSearchClient();
    }
}
~~~

Bean chỉ được đăng ký khi profile production hoạt động và property app.search.enabled có giá trị true. Nếu một trong hai điều kiện không thỏa, bean không có trong context.

Có thể đặt nhiều điều kiện trên cùng một class hoặc method. Các điều kiện độc lập được kết hợp theo hướng tất cả đều phải khớp. Hãy chia cấu hình thành các class nhỏ theo trách nhiệm để người đọc thấy rõ vì sao một nhóm bean được bật.

Tránh tạo một lớp cấu hình chứa quá nhiều biểu thức điều kiện lồng nhau. Khi điều kiện trở nên phức tạp, cân nhắc custom Condition có tên rõ ràng và có test riêng.

## 9. Tập thành phần có hiệu lực không đồng nghĩa với mọi bean đã được khởi tạo

Condition quyết định bean definition có được đăng ký hay không. Sau đó, container mới tạo bean theo nhu cầu và chế độ khởi tạo.

Các trường hợp:

- Bean singleton mặc định thường được khởi tạo eager khi context refresh hoàn tất.
- Bean có @Lazy có thể chỉ được tạo khi lần đầu được yêu cầu, tùy cách nó được tham chiếu.
- Prototype được tạo mỗi lần container được yêu cầu cung cấp instance.
- Bean definition có thể tồn tại nhưng việc tạo bean thất bại do thiếu dependency hoặc lỗi khởi tạo.

Vì vậy, cần phân biệt:

1. Bean có được đăng ký trong context?
2. Bean có được khởi tạo thành công?
3. Bean có được inject vào đúng consumer?
4. Bean có hoạt động đúng khi nhận request?

Một condition match không bảo đảm ứng dụng khởi động thành công nếu bean cần dependency không tồn tại. Ngược lại, một bean không được khởi tạo eager không có nghĩa nó không thuộc context.

## 10. Điều kiện của auto-configuration và thứ tự xử lý

Spring Boot auto-configuration cung cấp bean mặc định dựa trên classpath, property và bean đã có. Đây là một dạng lập trình khai báo: ứng dụng khai báo dependency và cấu hình; Boot chọn các cấu hình phù hợp.

Ví dụ khái quát:

~~~java
@AutoConfiguration
@ConditionalOnClass(DataSource.class)
@ConditionalOnProperty(
    prefix = "app.datasource",
    name = "enabled",
    havingValue = "true"
)
public class DataSourceAutoConfiguration {
    // Các bean cấu hình datasource
}
~~~

Đây là minh họa cấu trúc điều kiện, không phải thay thế auto-configuration JDBC thực tế của Spring Boot. Cấu hình thực tế cần các điều kiện bổ sung về loại datasource, classpath, bean hiện có và property.

Annotation @AutoConfiguration được cung cấp trong các phiên bản Spring Boot mới (từ 2.7). Với phiên bản cũ hơn, auto-configuration thường được khai báo bằng @Configuration và đăng ký qua cơ chế metadata tương ứng của phiên bản đó.

Các điều kiện có thể được đánh giá ở những giai đoạn xử lý cấu hình khác nhau. Điều kiện trên class thường quyết định có xử lý cấu hình đó hay không; điều kiện trên bean method quyết định có đăng ký bean từ method hay không. Điều kiện liên quan bean hiện có đặc biệt nhạy với thứ tự đăng ký.

Khi viết auto-configuration:

- Chỉ tạo bean mặc định khi ứng dụng chưa cung cấp bean tương đương.
- Dùng @ConditionalOnClass để không yêu cầu thư viện tùy chọn khi integration không được dùng.
- Dùng @ConditionalOnProperty cho tính năng có thể bật/tắt.
- Xác định thứ tự trước/sau khi phụ thuộc bean của auto-configuration khác.
- Kiểm thử cả trường hợp classpath thiếu, property thiếu, property tắt và người dùng override bean.

## 11. Điều kiện không phải cơ chế bật/tắt bean động

Profiles và conditional annotations được đánh giá khi Spring xây dựng ApplicationContext. Nếu một file cấu hình hoặc biến môi trường thay đổi sau khi context đã khởi động, Spring không tự động chạy lại toàn bộ configuration processing để thêm hoặc loại bỏ bean.

Ví dụ, app.search.enabled đổi từ false thành true trong một nguồn cấu hình bên ngoài không có nghĩa SearchClient tự xuất hiện trong context đang chạy. Muốn thay đổi tập bean, ứng dụng thường cần tạo lại context hoặc triển khai một cơ chế dynamic routing/configuration riêng.

Nếu yêu cầu là bật/tắt hành vi khi runtime mà không restart:

- Có thể giữ bean luôn tồn tại và kiểm tra feature flag ở tầng service.
- Dùng dynamic configuration service có cơ chế cập nhật an toàn.
- Dùng router/strategy chọn implementation dựa trên trạng thái runtime.
- Quản lý lifecycle của tài nguyên động bằng abstraction riêng, thay vì mong @Profile tự thay đổi context.

Không nên dùng @ConditionalOnProperty để mô tả một công tắc UI cần thay đổi ngay lập tức sau khi ứng dụng đã chạy.

## 12. Điều kiện trên @Bean method và các trường hợp dễ nhầm

Một @Bean method có thể có @Profile hoặc conditional annotation. Nhưng cách đặt điều kiện cần ổn định và không mâu thuẫn.

~~~java
@Configuration
class StorageConfiguration {
    @Bean
    @Profile("local")
    StorageClient localStorageClient() {
        return new FileSystemStorageClient();
    }

    @Bean
    @Profile("cloud")
    StorageClient cloudStorageClient() {
        return new CloudStorageClient();
    }
}
~~~

Ví dụ dùng tên method khác nhau, nên điều kiện mỗi bean rõ ràng.

### Overloaded @Bean method

Không nên overload nhiều @Bean method cùng tên rồi gắn điều kiện profile khác nhau lên từng overload. Spring yêu cầu điều kiện profile trên các method cùng tên phải nhất quán; trong trường hợp cần các điều kiện khác nhau, hãy dùng tên method khác nhau và chỉ định bean name tường minh nếu cần.

### Cấu hình cùng đăng ký một bean name

Nếu nhiều cấu hình cùng đăng ký bean với cùng tên, kết quả phụ thuộc quy tắc bean definition overriding và cấu hình container. Không nên dựa vào việc một cấu hình sẽ âm thầm ghi đè cấu hình khác. Hãy thiết kế tên và điều kiện không xung đột, hoặc định nghĩa rõ chính sách override.

### Component scan và điều kiện

@Profile trên component được component scanning đánh giá khi Spring tìm bean candidate. Nếu component không thỏa profile, nó không được đăng ký. Một class có @Component nhưng không được scan cũng không xuất hiện trong context; profile không thay thế quy tắc scan hoặc import cấu hình.

## 13. Chẩn đoán vì sao một bean có hoặc không có

Khi một bean không xuất hiện, hãy kiểm tra theo thứ tự:

1. Configuration class hoặc component có được import/scan không?
2. Profile nào đang active, có profile group hoặc default profile nào được áp dụng không?
3. Property mà condition đọc có tồn tại trong Environment không?
4. Giá trị cuối cùng đến từ property source nào?
5. Class cần thiết có trên classpath không?
6. Bean phụ thuộc mà condition yêu cầu đã được đăng ký trước chưa?
7. Một condition khác trên class hoặc method có loại bean ra không?
8. Bean definition có được đăng ký nhưng việc tạo bean thất bại không?
9. Có nhiều bean cùng type khiến injection mơ hồ không?
10. Cấu hình có bị profile expression hoặc document activation loại ra không?

Spring Boot có thể hiển thị condition evaluation report khi chạy với debug mode:

~~~bash
java -jar app.jar --debug
~~~

Report giúp xem auto-configuration nào match và không match, cùng điều kiện liên quan. Trong môi trường có Actuator, conditions endpoint có thể cung cấp thông tin chẩn đoán nếu endpoint được cấu hình và expose phù hợp; cần bảo vệ endpoint này vì nó tiết lộ cấu trúc cấu hình nội bộ.

Đừng chỉ nhìn log rằng một bean không tồn tại. Cần xác định bean definition bị loại bởi điều kiện nào, hay bean đã đăng ký nhưng thất bại trong quá trình khởi tạo.

## 14. Kiểm thử profile và conditional configuration

Kiểm thử điều kiện nên tạo ApplicationContext với các đầu vào khác nhau rồi xác minh tập bean. Không cần khởi chạy toàn bộ ứng dụng cho mọi trường hợp.

### Kiểm thử profile bằng Spring Test

~~~java
@SpringBootTest
@ActiveProfiles("test")
class NotificationIntegrationTest {
    @Autowired
    NotificationSender sender;

    @Test
    void usesTestSender() {
        assertThat(sender)
            .isInstanceOf(InMemoryNotificationSender.class);
    }
}
~~~

@ActiveProfiles đặt profile cho ApplicationContext của test. Nó giúp kiểm tra cấu hình dành riêng cho môi trường test mà không phải thay đổi profile của máy đang chạy.

### Kiểm thử property condition bằng ApplicationContextRunner

~~~java
class PaymentConfigurationTest {
    private final ApplicationContextRunner contextRunner =
        new ApplicationContextRunner()
            .withUserConfiguration(PaymentConfiguration.class);

    @Test
    void registersClientWhenEnabled() {
        contextRunner
            .withPropertyValues("app.payment.enabled=true")
            .run(context -> {
                assertThat(context)
                    .hasSingleBean(PaymentClient.class);
            });
    }

    @Test
    void doesNotRegisterClientWhenDisabled() {
        contextRunner
            .withPropertyValues("app.payment.enabled=false")
            .run(context -> {
                assertThat(context)
                    .doesNotHaveBean(PaymentClient.class);
            });
    }
}
~~~

ApplicationContextRunner thuộc Spring Boot test support và hữu ích để kiểm thử auto-configuration hoặc conditional bean isolation. Nó tạo context nhỏ, cho phép cung cấp property và kiểm tra bean mà không cần boot toàn bộ ứng dụng.

### Ma trận kiểm thử cần có

| Profile | Property | Classpath/Bean dependency | Kết quả cần xác minh |
|---|---|---|---|
| development | enabled=true | SDK có | Bean được đăng ký. |
| development | enabled=false | SDK có | Bean không được đăng ký. |
| production | enabled=true | SDK có | Bean production phù hợp được đăng ký. |
| production | thiếu property | SDK có | Kết quả theo matchIfMissing và havingValue. |
| test | enabled=true | SDK thiếu | Cấu hình phụ thuộc SDK không được áp dụng. |
| nhiều profile | cùng bật hai implementation | Cả hai class có | Không có bean trùng hoặc injection mơ hồ ngoài ý muốn. |

Ngoài việc xác minh bean tồn tại, hãy kiểm tra bean đúng implementation, dependency được inject đúng và context có thể refresh thành công.

## 15. Nguyên tắc thiết kế cấu hình có điều kiện

- Đặt tên profile theo môi trường hoặc năng lực có ý nghĩa, không theo tên cá nhân hay máy phát triển.
- Giữ một nguồn chuẩn cho mỗi quyết định cấu hình và ghi rõ thứ tự ưu tiên.
- Dùng profile để phân nhóm cấu hình theo môi trường; dùng property condition cho feature flag hoặc tùy chọn cụ thể.
- Chỉ dùng @ConditionalOnMissingBean khi thật sự cung cấp fallback có thể được ứng dụng override.
- Đặt havingValue tường minh cho Boolean condition.
- Giữ điều kiện nhỏ, dễ đọc; tách custom Condition khi logic có nhiều nhánh.
- Tránh nhiều cấu hình cùng đăng ký một bean name hoặc cùng cung cấp implementation không có chính sách chọn.
- Không dùng profile như cơ chế bật/tắt động sau khi context đã khởi động.
- Không thực hiện side effect trong Condition.matches().
- Kiểm thử các tổ hợp profile, property, classpath và bean dependency.
- Dùng condition report để chẩn đoán và bảo vệ thông tin cấu hình nhạy cảm.

## Ghi nhớ

Spring Profiles chọn nhóm cấu hình theo môi trường; conditional annotations quyết định bean hoặc configuration có được áp dụng dựa trên property, classpath, resource hay bean hiện có. Spring đánh giá các điều kiện trong quá trình xây dựng ApplicationContext để hình thành tập bean definition có hiệu lực. Việc đăng ký bean khác với thời điểm khởi tạo và khác với lựa chọn bean khi inject. Hãy quản lý property source và profile rõ ràng, tránh xung đột bean, không xem condition là công tắc runtime, và kiểm thử context theo từng tổ hợp điều kiện.
