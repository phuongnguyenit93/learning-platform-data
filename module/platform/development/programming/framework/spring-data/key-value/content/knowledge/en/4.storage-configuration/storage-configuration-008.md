# Quản lý cấu hình theo môi trường và profile của Spring

Một ứng dụng Spring Data KeyValue thường cần nhiều cấu hình cho máy phát triển, môi trường kiểm thử và môi trường triển khai. Ở máy cá nhân, ứng dụng có thể dùng `MapKeyValueAdapter` để thử nghiệm entity và repository. Trong kiểm thử, nhóm phát triển có thể muốn một kho dữ liệu mới theo từng ApplicationContext. Khi triển khai, ứng dụng có thể cần kết nối đến một hệ thống lưu trữ dùng adapter hoặc module tích hợp riêng.

Spring profile giúp lựa chọn nhóm bean phù hợp với môi trường. Spring Boot configuration files và biến môi trường giúp cung cấp giá trị cấu hình tương ứng. Hai cơ chế này phối hợp với nhau: profile quyết định cấu hình nào được kích hoạt; các nguồn thuộc tính cung cấp giá trị mà bean sử dụng.

Với Spring Data KeyValue, cần nhớ rằng cấu hình profile không làm thay đổi bản chất của adapter. Nếu profile local dùng Map adapter, dữ liệu vẫn nằm trong bộ nhớ của JVM và mất khi tiến trình kết thúc. Đặt tên profile là `production` không biến Map thành một database bền vững.

## 1. Phân biệt profile, property và bean cấu hình

Ba khái niệm thường xuất hiện cùng nhau nhưng có trách nhiệm riêng:

- **Property** là một giá trị cấu hình, ví dụ tên keyspace, tên backend hoặc giới hạn kết nối.
- **Profile** là nhãn môi trường như `local`, `test`, `staging` hoặc `prod`. Profile có thể kích hoạt một nhóm cấu hình và bean.
- **Configuration bean** là thành phần Spring tạo ra adapter, template, repository hoặc các dịch vụ phụ thuộc vào cấu hình.

Ví dụ, thuộc tính `app.keyvalue.provider=map` chỉ là một giá trị do ứng dụng định nghĩa. Spring Data KeyValue không tự hiểu tên thuộc tính này và tự tạo Map adapter. Ứng dụng phải bind thuộc tính và viết cấu hình có điều kiện để chọn bean phù hợp.

Có thể hình dung luồng cấu hình như sau:

```mermaid
flowchart TD
    A["Nguồn cấu hình: application.yml, application-local.yml, biến môi trường"]
    B["Spring Environment"]
    C["Profile đang hoạt động"]
    D["Điều kiện tạo bean: @Profile / @ConditionalOnProperty"]
    E["Cấu hình lưu trữ theo môi trường"]
    F["MapKeyValueAdapter cho local/test"]
    G["Adapter hoặc tích hợp cụ thể cho môi trường triển khai"]
    H["Repository / KeyValueTemplate"]

    A --> B
    B --> C
    B --> D
    C --> D
    D --> E
    E --> F
    E --> G
    F --> H
    G --> H
```

Cấu hình lưu trữ cần được thiết kế sao cho chỉ có một hạ tầng phù hợp được kích hoạt trong một ApplicationContext. Nếu hai cấu hình cùng tạo bean có vai trò tương đương, ứng dụng có thể gặp lỗi bean trùng hoặc inject nhầm thành phần.

## 2. Tổ chức file cấu hình theo môi trường

Spring Boot tự động đọc file cấu hình chung `application.yml` và file dành cho profile đang hoạt động như `application-local.yml`, `application-test.yml` hoặc `application-prod.yml`.

Một cấu trúc đơn giản:

```text
src/main/resources/
├── application.yml
├── application-local.yml
├── application-test.yml
└── application-prod.yml
```

File `application.yml` chứa các giá trị dùng chung và profile mặc định:

```yaml
spring:
  application:
    name: spring-data-keyvalue-demo
  profiles:
    default: local

app:
  keyvalue:
    keyspace: customers
```

Ở đây, `spring.profiles.default: local` có nghĩa Spring Boot sử dụng profile `local` nếu không có profile nào được kích hoạt rõ ràng. Khi môi trường triển khai đặt `SPRING_PROFILES_ACTIVE=prod`, profile `prod` được chọn và profile mặc định không còn được dùng.

File `application-local.yml`:

```yaml
app:
  keyvalue:
    provider: map
    keyspace: customers
    clear-on-startup: false
```

File `application-test.yml`:

```yaml
app:
  keyvalue:
    provider: map
    keyspace: test-customers
    clear-on-startup: true
```

File `application-prod.yml`:

```yaml
app:
  keyvalue:
    provider: external
    keyspace: customers
```

Các thuộc tính dưới `app.keyvalue` trong ví dụ là thuộc tính do ứng dụng tự định nghĩa. Chúng không phải một bộ thuộc tính chuẩn mà Spring Data KeyValue tự động cung cấp. Muốn dùng các giá trị này trong mã Java, cần bind chúng vào một lớp cấu hình và triển khai logic lựa chọn adapter tương ứng.

Thuộc tính `clear-on-startup` cũng là ví dụ về cấu hình riêng của ứng dụng. Spring không tự xóa dữ liệu chỉ vì thuộc tính này xuất hiện; ứng dụng phải viết logic rõ ràng nếu thực sự cần thao tác dọn dữ liệu.

## 3. Kích hoạt profile

Có một số cách thường dùng để chọn profile.

### 3.1. Chọn profile bằng biến môi trường

Trên Linux hoặc macOS:

```bash
export SPRING_PROFILES_ACTIVE=local
java -jar app.jar
```

Trong PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "local"
java -jar app.jar
```

Để chạy môi trường production, đặt giá trị thành `prod` trong cấu hình triển khai. Không nên commit một giá trị active profile cố định vào file cấu hình chung nếu cùng một artifact cần được triển khai ở nhiều môi trường.

### 3.2. Chọn profile qua tham số dòng lệnh

Spring Boot hỗ trợ tham số:

```bash
java -jar app.jar --spring.profiles.active=local
```

Tham số dòng lệnh hữu ích khi chạy thủ công hoặc trong một job đặc biệt. Trong môi trường triển khai tự động, biến môi trường hoặc cấu hình của nền tảng chạy ứng dụng thường dễ quản lý hơn.

### 3.3. Chọn profile trong kiểm thử

Một bài kiểm thử tích hợp có thể chỉ định profile bằng `@ActiveProfiles`:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class CustomerRepositoryIntegrationTest {
    // Các kiểm tra repository sử dụng cấu hình của profile test.
}
```

Khi test khởi tạo ApplicationContext, Spring sẽ đọc cấu hình phù hợp với profile `test` và tạo các bean được đánh dấu tương ứng. Điều này giúp kiểm thử có cấu hình riêng mà không cần sửa file cấu hình dành cho local hoặc production.

Không nên để kiểm thử vô tình kết nối đến kho dữ liệu production. Hãy kiểm tra profile đang hoạt động và các thuộc tính kết nối trước khi chạy test tích hợp.

### 3.4. Không đặt active profile trong file cấu hình riêng của profile

Các thuộc tính `spring.profiles.active` và `spring.profiles.default` phải được khai báo ở tài liệu cấu hình không gắn profile. Không đặt chúng bên trong `application-prod.yml` hoặc một tài liệu chỉ được kích hoạt bởi profile khác. Profile-specific configuration được dùng sau khi profile đã được chọn.

Nếu cần kích hoạt một tài liệu YAML theo điều kiện profile trong cùng một file, Spring Boot hỗ trợ `spring.config.activate.on-profile`. Với dự án thông thường, các file `application-{profile}.yml` dễ đọc và dễ bảo trì hơn.

## 4. Bind thuộc tính riêng của ứng dụng

Để truy cập `app.keyvalue.provider`, `app.keyvalue.keyspace` và các thuộc tính liên quan trong Java, có thể dùng `@ConfigurationProperties`.

Ví dụ với Java record:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.keyvalue")
public record KeyValueStorageProperties(
        String provider,
        String keyspace,
        boolean clearOnStartup
) {
}
```

Bật quét cấu hình trong lớp ứng dụng:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

Spring Boot sẽ bind các thuộc tính có tiền tố `app.keyvalue` vào record. Ví dụ profile local tạo giá trị `provider=map`, còn profile prod tạo giá trị `provider=external`.

Nên dùng một namespace riêng như `app.keyvalue` cho thuộc tính do ứng dụng sở hữu. Tránh đặt tên tùy ý dưới namespace `spring.data` vì namespace đó dành cho cấu hình thuộc hệ sinh thái Spring.

Khi thuộc tính ảnh hưởng đến việc chọn backend, nên kiểm tra giá trị hợp lệ lúc khởi động. Nếu ứng dụng chỉ hỗ trợ `map` và `external`, giá trị sai như `mapp` nên làm cấu hình thất bại với thông báo rõ ràng thay vì âm thầm chọn một adapter mặc định.

## 5. Kích hoạt Map repositories cho local và test

Với môi trường học tập hoặc kiểm thử cần lưu trữ trong bộ nhớ, có thể đặt cấu hình Map repositories trong một lớp chỉ hoạt động ở profile `local` và `test`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@Profile({"local", "test"})
@EnableMapRepositories(basePackages = "com.example.keyvalue.repository")
public class InMemoryKeyValueConfiguration {
}
```

Khi profile `local` hoặc `test` hoạt động, Spring bật Map repositories cho package đã chỉ định. Các repository trong package này có thể kế thừa `KeyValueRepository`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Ví dụ entity có keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Cấu hình trên minh họa việc tách Map repositories theo profile. Khi dùng `@EnableMapRepositories`, hạ tầng Map repository được cấu hình cho ứng dụng. Không nên đồng thời tự tạo một bộ adapter/template thứ hai nếu không có lý do và hiểu rõ cách Spring đăng ký bean, vì có thể gây trùng lặp hạ tầng.

Nếu một ứng dụng chỉ dùng `KeyValueTemplate` mà không cần repository, có thể đăng ký template như một bean và inject vào lớp truy cập dữ liệu. Khi tự tạo template, cần bảo đảm adapter được tạo và quản lý trong cùng ApplicationContext.

## 6. Cấu hình adapter cho môi trường triển khai

Profile `prod` thường cần một backend có vòng đời độc lập với tiến trình ứng dụng. Tuy nhiên, Spring Data KeyValue không tự cung cấp một thuộc tính chung kiểu `provider=external` để kết nối đến mọi database key–value. Cần chọn một module tích hợp cụ thể hoặc tự triển khai adapter phù hợp với hệ thống lưu trữ.

Nếu dự án đã cung cấp một bean `KeyValueAdapter` tương thích, có thể tạo `KeyValueTemplate` dựa trên adapter đó:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.adapter.KeyValueAdapter;

@Configuration
@Profile("prod")
public class ExternalKeyValueTemplateConfiguration {

    @Bean
    KeyValueOperations keyValueOperations(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Đoạn cấu hình này chỉ hoạt động khi một cấu hình khác đã đăng ký bean `KeyValueAdapter` thích hợp. Bản thân đoạn code không tạo kết nối mạng, không cung cấp persistence và cũng không biến một adapter Map thành adapter bên ngoài.

Nếu dùng Redis, hãy xem xét tích hợp Spring Data Redis và cấu hình repository/template theo module Redis. Redis có API, kiểu dữ liệu và hạ tầng riêng; không nên giả định `@EnableMapRepositories` sẽ tự chuyển sang Redis khi profile thay đổi.

Một quy tắc thiết kế hữu ích là mỗi profile chỉ bật đúng cấu hình lưu trữ mà môi trường đó cần:

| Profile | Cấu hình điển hình | Mục đích |
|---|---|---|
| `local` | Map repositories | Phát triển và thử nghiệm nhanh trên máy cá nhân |
| `test` | Map repositories hoặc backend test cô lập | Kiểm thử tự động, dữ liệu dễ tái tạo |
| `staging` | Adapter/backend gần với production | Kiểm thử tích hợp trước khi phát hành |
| `prod` | Adapter hoặc module tích hợp của backend triển khai | Lưu trữ dữ liệu theo yêu cầu vận hành thực tế |

Bảng trên là cách tổ chức tham khảo. Backend cụ thể, cách triển khai và yêu cầu độ bền sẽ quyết định cấu hình thực tế.

## 7. Thứ tự ưu tiên của các nguồn cấu hình

Spring Boot có thể nhận thuộc tính từ nhiều nguồn: file cấu hình, biến môi trường, Java system properties, tham số dòng lệnh và các nguồn được tích hợp thêm. Khi cùng một thuộc tính xuất hiện ở nhiều nguồn, nguồn có độ ưu tiên cao hơn sẽ ghi đè giá trị ở nguồn thấp hơn.

Ví dụ, file `application-local.yml` có:

```yaml
app:
  keyvalue:
    keyspace: local-customers
```

Khi chạy ứng dụng với biến môi trường:

```bash
APP_KEYVALUE_KEYSPACE=customers-v2
```

giá trị từ biến môi trường sẽ được ưu tiên hơn giá trị trong file cấu hình. Quy tắc relaxed binding của Spring Boot ánh xạ tên biến môi trường dạng chữ hoa và dấu gạch dưới về thuộc tính dạng dấu chấm.

Cơ chế ghi đè này hữu ích khi cùng một artifact chạy ở nhiều môi trường. File cấu hình có thể chứa giá trị mặc định không nhạy cảm, còn môi trường triển khai cung cấp giá trị riêng mà không cần sửa file hoặc đóng gói lại ứng dụng.

Không nên lưu mật khẩu, token hoặc thông tin xác thực nhạy cảm trực tiếp trong file YAML được commit vào Git. Hãy đưa chúng vào biến môi trường, secret store hoặc cơ chế quản lý bí mật của nền tảng triển khai. Profile chỉ chọn nhóm cấu hình; profile không phải một kho bí mật.

## 8. Kiểm tra cấu hình đang hoạt động

Khi ứng dụng chạy sai backend hoặc không tìm thấy repository, trước tiên cần xác minh profile và các thuộc tính thực tế.

Có thể ghi log profile đang hoạt động trong lúc khởi động:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class EnvironmentDiagnostics {

    @Bean
    ApplicationRunner logActiveProfiles(Environment environment) {
        return args -> {
            for (String profile : environment.getActiveProfiles()) {
                System.out.println("Active Spring profile: " + profile);
            }
        };
    }
}
```

Trong hệ thống thực tế, nên dùng logger thay vì `System.out.println` và tránh ghi giá trị nhạy cảm vào log. Nếu không có profile active, kiểm tra `spring.profiles.default` và cách ứng dụng được khởi chạy.

Có thể kiểm tra các điểm sau:

1. Biến `SPRING_PROFILES_ACTIVE` có được truyền vào đúng tiến trình ứng dụng không?
2. File `application-{profile}.yml` có nằm trong classpath hoặc vị trí cấu hình được Spring Boot đọc không?
3. Giá trị property có bị biến môi trường, system property hoặc tham số dòng lệnh ghi đè không?
4. Lớp cấu hình có `@Profile` đúng với profile hiện tại không?
5. Package khai báo trong `@EnableMapRepositories` có chứa repository interface không?
6. Có nhiều cấu hình cùng tạo adapter, template hoặc repository bean không?
7. Backend được chọn có cung cấp adapter và dependency tương ứng không?

Nếu ứng dụng bật Spring Boot Actuator, endpoint `env` và `configprops` có thể hỗ trợ chẩn đoán property đã bind. Các endpoint này có thể tiết lộ cấu hình nội bộ; chỉ bật và phân quyền chúng theo chính sách vận hành của hệ thống.

## 9. Vòng đời dữ liệu theo profile

Profile có thể thay đổi adapter được tạo, nhưng vòng đời dữ liệu do adapter và backend quyết định.

Với Map adapter:

- Dữ liệu nằm trong bộ nhớ của tiến trình JVM.
- Khởi động lại ứng dụng tạo một vùng Map mới.
- Mỗi instance chạy riêng có vùng dữ liệu riêng nếu không có cơ chế chia sẻ bổ sung.
- Dữ liệu có thể biến mất khi tiến trình dừng hoặc bị thay thế.
- Một ApplicationContext mới thường tạo hạ tầng lưu trữ mới theo cấu hình của context đó.

Do đó, Map adapter phù hợp cho profile `local` hoặc `test` khi dữ liệu có thể tạo lại. Nếu dùng nó trong profile `prod`, ứng dụng vẫn không có độ bền dữ liệu sau khi JVM dừng. Profile không thay đổi đặc tính này.

Đối với backend bên ngoài, hãy xác định rõ persistence, backup, replication, TTL, chính sách phục hồi, phân quyền và hành vi khi mất kết nối. Profile chỉ giúp chọn cấu hình kết nối; các đặc tính lưu trữ phải được xác minh ở backend thực tế.

Nếu cần dọn dữ liệu trong test, nên thực hiện bằng thao tác có phạm vi rõ ràng trong fixture hoặc trước mỗi bài test. Không nên tạo logic xóa dữ liệu chung chạy mỗi khi ứng dụng khởi động, vì cấu hình nhầm profile có thể gây mất dữ liệu ngoài ý muốn.

## 10. Những lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Luôn dùng profile local | Không truyền profile active; ứng dụng đang dùng profile mặc định | Kiểm tra `SPRING_PROFILES_ACTIVE`, tham số dòng lệnh và log profile |
| Không đọc file `application-prod.yml` | Tên file sai hoặc profile `prod` chưa được kích hoạt | Kiểm tra classpath, tên file và active profile |
| Không tìm thấy repository bean | Cấu hình Map repositories không được kích hoạt hoặc package scan sai | Kiểm tra `@Profile`, `@EnableMapRepositories` và package |
| Có nhiều bean cùng loại | Nhiều cấu hình cùng đăng ký adapter/template | Chỉ kích hoạt cấu hình phù hợp hoặc đặt tên/qualifier rõ ràng khi thực sự cần nhiều bean |
| Giá trị cấu hình không đúng như YAML | Nguồn có ưu tiên cao hơn đã ghi đè property | Kiểm tra biến môi trường, system properties và tham số dòng lệnh |
| Production mất dữ liệu sau khi restart | Đang dùng Map adapter hoặc backend chưa bật persistence | Xác minh adapter thực tế và cấu hình độ bền của backend |
| Thuộc tính `app.keyvalue.*` không được dùng | Chưa khai báo `@ConfigurationProperties` hoặc chưa bật scan | Đăng ký properties class và kiểm tra prefix |

Khi điều tra, hãy đọc nguyên nhân gốc trong log và xác định bean nào được tạo. Đừng chỉ dựa vào tên file cấu hình hoặc tên profile để kết luận backend đang hoạt động.

## 11. Quy trình triển khai cấu hình có kiểm soát

Khi thêm một môi trường mới, có thể thực hiện theo trình tự sau:

1. Xác định backend và yêu cầu vòng đời dữ liệu của môi trường.
2. Tạo hoặc cập nhật file `application-{profile}.yml` với các thuộc tính không nhạy cảm.
3. Khai báo lớp `@ConfigurationProperties` cho namespace riêng của ứng dụng.
4. Tạo lớp cấu hình bean có `@Profile` hoặc điều kiện property rõ ràng.
5. Đăng ký đúng adapter, template hoặc repository infrastructure của backend.
6. Đặt profile active trong môi trường chạy thông qua biến môi trường hoặc cơ chế triển khai.
7. Kiểm tra log profile, property đã bind và bean được tạo.
8. Chạy kiểm thử lưu/đọc/xóa dữ liệu với backend tương ứng.
9. Xác minh dữ liệu có tồn tại sau khi restart nếu môi trường yêu cầu độ bền.
10. Kiểm tra secret, quyền truy cập và log trước khi đưa cấu hình vào vận hành.

Quản lý profile tốt giúp cùng một mã nguồn chạy được trong nhiều môi trường với hạ tầng phù hợp. Với Spring Data KeyValue, điều quan trọng là luôn lần theo cấu hình từ profile đến bean adapter rồi đến nơi dữ liệu thực sự được lưu. Khi biết chính xác adapter nào đang hoạt động, ta mới đánh giá đúng được khả năng truy vấn, chia sẻ dữ liệu và độ bền của ứng dụng.
