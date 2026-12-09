# ConfigurationProperties và ánh xạ cấu hình có kiểu

Một ứng dụng Spring thường nhận cấu hình từ nhiều nguồn: tệp `application.yml`, `application.properties`, biến môi trường, tham số dòng lệnh, cấu hình theo profile hoặc nguồn cấu hình bên ngoài. Khi số lượng lựa chọn tăng lên, việc đọc từng giá trị bằng `@Value` khiến cấu hình bị phân tán trong nhiều lớp và khó kiểm tra tính nhất quán.

Spring Boot cung cấp `@ConfigurationProperties` để gom các khóa có chung prefix thành một object Java có kiểu. Thay vì đọc từng chuỗi rời rạc, ứng dụng mô tả cấu trúc cấu hình bằng class hoặc record; Binder của Spring Boot ánh xạ property source vào object, chuyển đổi kiểu và có thể kết hợp validation trước khi bean được sử dụng.

Đây là một cách lập trình khai báo: class cấu hình mô tả những giá trị ứng dụng cần và kiểu dữ liệu mong đợi; framework đảm nhiệm việc tìm nguồn, bind, chuyển đổi và báo lỗi. Chất lượng của mô hình phụ thuộc vào tên khóa, kiểu, mặc định, phạm vi, validation và quy tắc ưu tiên giữa các nguồn.

## 1. Vì sao gom cấu hình bằng ConfigurationProperties?

Giả sử một dịch vụ gọi sang hệ thống thanh toán cần URL, timeout, số lần retry và thông tin pool:

```yaml
payment:
  gateway:
    base-url: https://payments.example.internal
    connect-timeout: 2s
    read-timeout: 5s
    max-retries: 3
    pool:
      max-connections: 20
      pending-acquire-timeout: 500ms
```

Nếu mỗi lớp tự đọc các khóa riêng bằng `@Value`, tên property và cách chuyển đổi có thể xuất hiện rải rác. Một thay đổi tên khóa phải được tìm và sửa ở nhiều nơi. Cấu hình còn khó kiểm tra quan hệ giữa các trường, chẳng hạn `max-retries` không âm hoặc URL phải có scheme hợp lệ.

Với `@ConfigurationProperties`, ta gom chúng thành một mô hình:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
    URI baseUrl,
    Duration connectTimeout,
    Duration readTimeout,
    int maxRetries,
    Pool pool
) {
    public record Pool(
        int maxConnections,
        Duration pendingAcquireTimeout
    ) {}
}
```

Thành phần sử dụng nhận một object đã được bind:

```java
@Service
public class PaymentGatewayClient {
    private final PaymentGatewayProperties properties;

    public PaymentGatewayClient(PaymentGatewayProperties properties) {
        this.properties = properties;
    }
}
```

Lớp client không phải tự tìm tên property hoặc phân tích chuỗi. Nó phụ thuộc vào một hợp đồng Java có kiểu, có thể được kiểm tra và kiểm thử độc lập.

## 2. Prefix và quy tắc ánh xạ tên khóa

`@ConfigurationProperties` xác định một prefix để gom các khóa liên quan:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public class PaymentGatewayProperties {
    private String baseUrl;
    private int maxRetries;
    // getters và setters
}
```

Các property dưới `payment.gateway` được bind vào những thuộc tính tương ứng. Spring Boot hỗ trợ *relaxed binding*: nhiều cách viết tên tương đương có thể ánh xạ về cùng một thuộc tính Java.

Ví dụ, thuộc tính `maxRetries` có thể được biểu diễn trong YAML theo dạng chuẩn kebab-case:

```yaml
payment:
  gateway:
    max-retries: 3
```

Kebab-case là cách nên dùng trong file cấu hình vì dễ đọc, ổn định và phù hợp quy ước Spring Boot. Không nên tạo nhiều alias không cần thiết cho cùng một khóa; tên chuẩn cần được tài liệu hóa để tránh cấu hình phân tán.

### 2.1. Ánh xạ từ biến môi trường

Quy tắc phổ biến khi chuyển property sang tên biến môi trường của Spring Boot là:

1. Thay dấu chấm phân cấp bằng dấu gạch dưới.
2. Bỏ dấu gạch ngang.
3. Chuyển thành chữ hoa.

Ví dụ:

| Property | Biến môi trường |
|---|---|
| `payment.gateway.base-url` | `PAYMENT_GATEWAY_BASEURL` |
| `payment.gateway.max-retries` | `PAYMENT_GATEWAY_MAXRETRIES` |
| `server.port` | `SERVER_PORT` |

Với danh sách, chỉ số phần tử được đặt giữa các dấu gạch dưới theo quy tắc tên biến môi trường của Spring Boot, ví dụ `MY_SERVICE_0_NAME` cho phần tử đầu tiên của `my.service`.

Tên biến môi trường có thể không phân biệt hoa thường trên một số hệ điều hành, nhưng không nên dựa vào đặc tính đó để tạo nhiều tên khác nhau. Hãy thống nhất tên property chuẩn và ánh xạ môi trường trong manifest triển khai.

## 3. Đăng ký ConfigurationProperties bean

Khai báo `@ConfigurationProperties` giúp định nghĩa metadata và quy tắc bind, nhưng ứng dụng còn phải đăng ký lớp cấu hình để Spring tạo bean.

### 3.1. EnableConfigurationProperties

Có thể đăng ký rõ lớp cần bind từ một configuration class:

```java
@Configuration
@EnableConfigurationProperties(PaymentGatewayProperties.class)
public class PaymentConfiguration {
}
```

Cách này phù hợp khi muốn kiểm soát rõ những properties class nào được đưa vào application context.

### 3.2. ConfigurationPropertiesScan

Với ứng dụng có nhiều properties class, có thể dùng scanning:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class PaymentApplication {
    public static void main(String[] args) {
        SpringApplication.run(PaymentApplication.class, args);
    }
}
```

Spring Boot quét các lớp `@ConfigurationProperties` trong phạm vi package được chọn và các package con. Có thể chỉ định package cụ thể bằng thuộc tính của annotation nếu cấu trúc dự án yêu cầu.

### 3.3. Đăng ký bằng Component

Một properties class cũng có thể được đăng ký như component trong một số cách tổ chức ứng dụng:

```java
@Component
@ConfigurationProperties(prefix = "payment.gateway")
public class PaymentGatewayProperties {
    // fields, getters và setters
}
```

Không nên đồng thời dùng nhiều cơ chế đăng ký cho cùng một lớp. Hãy chọn một cách nhất quán để tránh bean trùng hoặc cấu hình khó truy vết. Với cấu hình tập trung, `@EnableConfigurationProperties` hoặc `@ConfigurationPropertiesScan` thường làm rõ ý định hơn.

Lưu ý: constructor binding cần Spring Boot tạo properties object theo cơ chế binding của nó. Vì vậy, lớp dùng constructor binding không nên được đăng ký bằng `@Component` hoặc một phương thức `@Bean` thông thường; hãy dùng `@EnableConfigurationProperties` hoặc `@ConfigurationPropertiesScan`. Cách đăng ký bằng component phù hợp với kiểu mutable JavaBean binding.

## 4. JavaBean binding và constructor binding

Spring Boot hỗ trợ các cách bind khác nhau tùy kiểu properties class.

### 4.1. Mutable JavaBean với setter

Kiểu truyền thống dùng constructor không tham số, field và setter:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public class PaymentGatewayProperties {
    private URI baseUrl;
    private int maxRetries = 3;

    public URI getBaseUrl() {
        return baseUrl;
    }

    public void setBaseUrl(URI baseUrl) {
        this.baseUrl = baseUrl;
    }

    public int getMaxRetries() {
        return maxRetries;
    }

    public void setMaxRetries(int maxRetries) {
        this.maxRetries = maxRetries;
    }
}
```

Binder tạo instance rồi gán các thuộc tính thông qua setter hoặc cơ chế binding tương ứng. Cách này quen thuộc với JavaBean và thuận tiện khi cần bind từng thuộc tính, nhưng object có thể tồn tại ở trạng thái chưa hoàn chỉnh trong quá trình khởi tạo.

### 4.2. Immutable configuration với record

Với Java record và Spring Boot hiện đại, có thể dùng constructor binding:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
    URI baseUrl,
    Duration connectTimeout,
    int maxRetries
) {}
```

Record làm rõ danh sách giá trị cấu hình và cung cấp object bất biến sau khi tạo. Với record chỉ có canonical constructor, Spring Boot 3 tự nhận diện constructor binding; không cần thêm `@ConstructorBinding` trong trường hợp thông thường.

Nếu một class có nhiều constructor, cần chỉ rõ constructor dùng để bind theo quy tắc của phiên bản Spring Boot đang sử dụng. Annotation `@ConstructorBinding` và package của nó đã thay đổi qua các phiên bản lớn; hãy kiểm tra tài liệu đúng phiên bản trước khi áp dụng.

### 4.3. Chọn cách nào?

| Tiêu chí | JavaBean/setter | Constructor/record |
|---|---|---|
| Khởi tạo | Tạo object rồi gán thuộc tính | Bind qua constructor |
| Tính bất biến | Thường mutable | Tự nhiên phù hợp immutable |
| Trường tùy chọn | Có thể giữ giá trị khởi tạo | Cần quy định default hoặc kiểu biểu diễn phù hợp |
| Validation | Có thể kiểm tra sau binding | Có thể kiểm tra qua validation và constructor |
| Phù hợp | Tương thích JavaBean, cấu hình thay đổi theo setter | Cấu hình ổn định, muốn object hoàn chỉnh sau bind |

Với cấu hình ứng dụng thường chỉ đọc khi khởi động, immutable record là lựa chọn dễ hiểu. Nếu cần cập nhật động, vẫn nên tạo object cấu hình mới đã validate rồi thay thế nguyên tử, thay vì sửa từng field mà các thành phần khác có thể quan sát trạng thái dở dang.

## 5. Ánh xạ object lồng nhau

Các khóa phân cấp có thể được ánh xạ vào object con:

```yaml
payment:
  gateway:
    base-url: https://payments.example.internal
    retry:
      max-attempts: 4
      backoff: 250ms
```

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
    URI baseUrl,
    Retry retry
) {
    public record Retry(
        int maxAttempts,
        Duration backoff
    ) {}
}
```

`retry.max-attempts` được bind vào `Retry.maxAttempts`, còn `retry.backoff` được chuyển thành `Duration`. Object lồng nhau giúp cấu trúc Java phản ánh namespace cấu hình và nhóm những lựa chọn cùng trách nhiệm.

### 5.1. Validation lồng nhau cần cascade

Nếu dùng Bean Validation cho object con, cần kích hoạt cascade validation bằng `@Valid` tại thuộc tính lồng nhau:

```java
@ConfigurationProperties(prefix = "payment.gateway")
@Validated
public record PaymentGatewayProperties(
    @NotNull URI baseUrl,
    @Valid Retry retry
) {
    public record Retry(
        @Min(1) int maxAttempts,
        @NotNull Duration backoff
    ) {}
}
```

Nếu không có `@Valid`, validator có thể kiểm tra thuộc tính `retry` nhưng không đi sâu vào các constraint trên trường bên trong theo cách mong đợi. Nếu `retry` là bắt buộc, cần thêm `@NotNull` cho chính thuộc tính đó.

### 5.2. Metadata annotation cho object lồng nhau

`@NestedConfigurationProperty` có thể được dùng để giúp configuration metadata processor hiểu một thuộc tính là nhóm cấu hình lồng nhau trong một số cấu trúc Java. Annotation này chủ yếu hỗ trợ metadata/documentation; nó không phải điều kiện chung bắt buộc để Binder có thể bind object lồng nhau.

## 6. Ánh xạ List, Set và Map

Spring Boot có thể bind collection từ YAML hoặc properties.

### 6.1. List

```yaml
payment:
  gateway:
    endpoints:
      - https://primary.example.internal
      - https://backup.example.internal
```

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(List<URI> endpoints) {}
```

List giữ thứ tự phần tử. Nếu cấu hình theo profile hoặc property source có giá trị list ở độ ưu tiên cao hơn, Spring Boot thường thay thế toàn bộ list thay vì ghép phần tử giữa các nguồn. Vì vậy, một profile chỉ khai báo endpoint đầu tiên có thể làm mất các endpoint mặc định còn lại.

### 6.2. Map

```yaml
payment:
  gateway:
    providers:
      bank-a:
        base-url: https://a.example.internal
        enabled: true
      bank-b:
        base-url: https://b.example.internal
        enabled: false
```

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(Map<String, Provider> providers) {
    public record Provider(URI baseUrl, boolean enabled) {}
}
```

Map phù hợp khi khóa con là định danh động như tên provider, vùng hoặc mã tenant. Khi nhiều property source được kết hợp, map thường được merge theo khóa; các giá trị lồng nhau có thể được ghi đè theo precedence. Cần kiểm thử kết quả merge thực tế, nhất là khi map chứa object phức tạp.

### 6.3. List và Map không có cùng ngữ nghĩa merge

Không nên giả định mọi collection đều được hợp nhất giống nhau. Quy tắc thường gặp của Spring Boot external configuration:

- List ở nguồn ưu tiên cao hơn thay thế list ở nguồn thấp hơn.
- Map có thể kết hợp các entry theo key, với giá trị ở nguồn ưu tiên cao hơn ghi đè entry tương ứng.

Nếu nghiệp vụ yêu cầu append list, hãy tạo một cơ chế cấu hình hoặc bước hợp nhất tường minh và kiểm thử; đừng dựa vào một phép merge ngầm không đúng với hợp đồng mong muốn.

## 7. Chuyển đổi kiểu: Duration, DataSize, URI và Enum

Một lợi ích lớn của `@ConfigurationProperties` là Binder có thể chuyển đổi chuỗi property sang kiểu Java phù hợp.

```yaml
service:
  connect-timeout: 1500ms
  cache-ttl: 10m
  max-payload: 8MB
  endpoint: https://api.example.internal/v1
  mode: READ_ONLY
```

```java
@ConfigurationProperties(prefix = "service")
public record ServiceProperties(
    Duration connectTimeout,
    Duration cacheTtl,
    DataSize maxPayload,
    URI endpoint,
    Mode mode
) {
    public enum Mode { READ_ONLY, READ_WRITE }
}
```

Các kiểu như `Duration`, `DataSize`, `URI` và enum giúp biểu diễn ý nghĩa thay vì lưu mọi thứ thành `String`. Giá trị sai định dạng hoặc không chuyển đổi được sẽ gây lỗi binding.

### 7.1. Đơn vị của Duration

`Duration` hỗ trợ hậu tố như `ns`, `us`, `ms`, `s`, `m`, `h` và `d`. Nếu không có hậu tố, quy tắc mặc định là mili giây, trừ khi thuộc tính được cấu hình đơn vị mặc định khác bằng `@DurationUnit`.

```java
@ConfigurationProperties(prefix = "service")
public record ServiceProperties(
    @DurationUnit(ChronoUnit.SECONDS)
    Duration timeout
) {}
```

```yaml
service:
  timeout: 5
```

Trong ví dụ, số `5` được hiểu theo đơn vị giây nhờ annotation. Dù vậy, ghi `5s` trong file thường dễ đọc và ít gây nhầm lẫn hơn.

### 7.2. Đơn vị DataSize

`DataSize` hỗ trợ đơn vị như `B`, `KB`, `MB`, `GB` và các đơn vị nhị phân tương ứng theo quy tắc parser. Nếu không có hậu tố, mặc định là byte; có thể khai báo đơn vị mặc định bằng `@DataSizeUnit`.

Hãy thống nhất dùng đơn vị có hậu tố trong file cấu hình, ví dụ `8MB`, để tránh nhầm byte với megabyte hoặc đơn vị nhị phân.

### 7.3. Enum và giá trị không được hỗ trợ

Enum giới hạn lựa chọn vào một tập hữu hạn. Nếu cấu hình có `mode: READ_ONLY` nhưng Java enum không có giá trị đó, binding sẽ thất bại. Đây thường là điều tốt: ứng dụng phát hiện cấu hình không tương thích khi khởi động thay vì âm thầm chọn một hành vi khác.

Không nên tự động ánh xạ mọi giá trị lạ về một enum mặc định nếu điều đó có thể làm thay đổi quyền, chế độ ghi hoặc chính sách bảo mật.

## 8. Giá trị mặc định và trạng thái thiếu khóa

Một thuộc tính không xuất hiện trong property source có thể nhận giá trị mặc định theo cách thiết kế properties class. Cần phân biệt “không được cung cấp” với “được cung cấp giá trị rỗng hoặc null” theo schema và quy tắc Binder.

Với JavaBean, có thể đặt giá trị ban đầu:

```java
@ConfigurationProperties(prefix = "service")
public class ServiceProperties {
    private int maxRetries = 3;
    private Duration timeout = Duration.ofSeconds(5);

    // getters và setters
}
```

Nếu không có property ghi đè, giá trị khởi tạo có thể được giữ lại. Cần kiểm tra hành vi của kiểu binding và cấu hình cụ thể, nhất là với nested object hoặc collection.

Với constructor binding, Spring Boot hỗ trợ `@DefaultValue` trên tham số constructor ở các phiên bản hiện đại:

```java
@ConfigurationProperties(prefix = "service")
public record ServiceProperties(
    @DefaultValue("3") int maxRetries,
    @DefaultValue("5s") Duration timeout
) {}
```

`@DefaultValue` và constructor binding có khác biệt theo phiên bản Spring Boot. Nếu dự án dùng phiên bản cũ, cần kiểm tra API tương ứng hoặc áp dụng default trong constructor/record compact constructor.

### 8.1. Giá trị mặc định phải có ý nghĩa vận hành

Mặc định `max-retries = 3` có thể làm tăng số lần gọi dịch vụ ngoài; mặc định `timeout = 0` có thể được diễn giải là không giới hạn hoặc hết hạn ngay tùy API. Không chọn default chỉ vì tiện cho binding.

Mỗi default cần có lý do: giới hạn tài nguyên, độ trễ chấp nhận được, hành vi an toàn khi cấu hình thiếu và tác động khi thay đổi ở phiên bản sau.

## 9. Validation với Jakarta Bean Validation

Binding chỉ bảo đảm giá trị có thể được chuyển đổi sang kiểu Java. Nó không tự bảo đảm mọi giá trị đều hợp lệ về nghiệp vụ. Ví dụ, `maxRetries = -5` vẫn là một số nguyên hợp lệ về kiểu nhưng có thể không hợp lệ về ý nghĩa.

Có thể kết hợp `@Validated` và constraint của Jakarta Bean Validation:

```java
@ConfigurationProperties(prefix = "payment.gateway")
@Validated
public record PaymentGatewayProperties(
    @NotNull URI baseUrl,
    @NotNull Duration connectTimeout,
    @Min(0) @Max(10) int maxRetries
) {}
```

Để validation hoạt động, ứng dụng cần có implementation Bean Validation trên classpath, thường được cung cấp qua starter validation phù hợp. Khi có lỗi binding hoặc validation, Spring Boot thường báo lỗi khởi tạo context để ứng dụng không chạy với cấu hình sai.

### 9.1. Kiểm tra miền giá trị

Các constraint thường dùng:

| Annotation | Điều kiện ví dụ |
|---|---|
| `@NotNull` | Giá trị không null |
| `@NotBlank` | Chuỗi có ít nhất một ký tự không phải khoảng trắng |
| `@NotEmpty` | Chuỗi/collection không rỗng |
| `@Min` / `@Max` | Giới hạn số nguyên |
| `@Positive` / `@PositiveOrZero` | Số dương hoặc không âm |
| `@Size` | Độ dài hoặc số phần tử trong khoảng |
| `@Pattern` | Chuỗi khớp biểu thức chính quy |

Chọn constraint đúng với kiểu dữ liệu. Ví dụ `@NotBlank` dành cho chuỗi; với `Duration`, nên dùng `@NotNull` và custom constraint hoặc kiểm tra constructor để bảo đảm duration dương.

### 9.2. Cross-field validation

Một số điều kiện liên quan nhiều thuộc tính:

- `min-connections <= max-connections`.
- `connect-timeout < read-timeout`.
- Nếu `tls.enabled = true`, certificate và key phải được cấu hình.

Có thể kiểm tra bằng class-level custom constraint, một validator riêng hoặc compact constructor của record. Nên đặt quy tắc gần với mô hình cấu hình và trả thông báo có đường dẫn hoặc tên thuộc tính để người vận hành biết cách sửa.

Ví dụ dùng compact constructor:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
    int minConnections,
    int maxConnections
) {
    public PaymentGatewayProperties {
        if (minConnections < 0 || maxConnections < 1
                || minConnections > maxConnections) {
            throw new IllegalArgumentException(
                "expected 0 <= minConnections <= maxConnections"
            );
        }
    }
}
```

## 10. Xử lý khóa không biết và lỗi binding

Mặc định `@ConfigurationProperties` thường cho phép bỏ qua property không biết (`ignoreUnknownFields = true`). Điều này hỗ trợ khả năng tương thích trong một số tình huống nhưng có thể che lỗi chính tả.

Với một nhóm cấu hình được quản lý chặt, có thể yêu cầu từ chối khóa lạ:

```java
@ConfigurationProperties(
    prefix = "payment.gateway",
    ignoreUnknownFields = false
)
public record PaymentGatewayProperties(
    URI baseUrl,
    int maxRetries
) {}
```

Khi đó, một khóa như `max-retrys` có thể làm binding thất bại thay vì bị bỏ qua âm thầm. Tùy chọn `ignoreInvalidFields` có ý nghĩa khác: nó liên quan đến việc xử lý giá trị không bind được; không nên bật bỏ qua lỗi kiểu nếu cấu hình ảnh hưởng đến tính đúng hoặc bảo mật.

### 10.1. Lỗi binding thường gặp

- Sai prefix hoặc bean chưa được đăng ký.
- Sai tên khóa, ví dụ `max-retrys`.
- Giá trị không chuyển đổi được sang `Duration`, `DataSize`, URI hoặc enum.
- Thiếu thuộc tính bắt buộc.
- Nested object không được khởi tạo hoặc không có giá trị cần thiết.
- Validation thất bại vì giá trị nằm ngoài miền.
- Nhiều nguồn cấu hình ghi đè nhau ngoài dự kiến.
- Biến môi trường được đặt sai quy tắc ánh xạ.

Lỗi binding khi startup thường chứa đường dẫn property và lý do chuyển đổi/validation thất bại. Không nên log toàn bộ object nếu có trường chứa mật khẩu, token hoặc thông tin nhạy cảm.

## 11. Thứ tự ưu tiên giữa các nguồn cấu hình

Spring Boot có thể lấy property từ nhiều `PropertySource`. Giá trị hiệu lực phụ thuộc thứ tự ưu tiên của nguồn, không chỉ phụ thuộc nội dung file YAML.

Các nguồn thường gặp gồm:

- Giá trị mặc định trong ứng dụng.
- `application.yml` hoặc `application.properties`.
- File cấu hình theo profile như `application-prod.yml`.
- Biến môi trường của tiến trình/container.
- Java system properties.
- `SPRING_APPLICATION_JSON`.
- Tham số dòng lệnh.
- Property được cung cấp bởi test hoặc nguồn cấu hình tích hợp.

Một số nguồn có ưu tiên cao hơn nguồn khác. Thứ tự đầy đủ thay đổi theo phiên bản, loại ứng dụng và cơ chế tích hợp; hãy tham khảo tài liệu Spring Boot đúng phiên bản thay vì ghi nhớ một danh sách rút gọn như quy tắc tuyệt đối.

Ví dụ, file mặc định có:

```yaml
payment:
  gateway:
    max-retries: 3
```

Container có biến môi trường:

```text
PAYMENT_GATEWAY_MAXRETRIES=5
```

Nếu environment property source có ưu tiên cao hơn file cấu hình, giá trị được bind sẽ là 5. Khi chẩn đoán, hãy kiểm tra effective property và nguồn thắng cuộc thay vì chỉ đọc file YAML.

### 11.1. Profile-specific configuration

Có thể đặt giá trị theo môi trường:

```yaml
# application.yml
payment:
  gateway:
    connect-timeout: 2s
    max-retries: 3
```

```yaml
# application-prod.yml
payment:
  gateway:
    connect-timeout: 1s
```

Khi profile `prod` hoạt động, giá trị theo profile có thể ghi đè thuộc tính tương ứng. Với list, giá trị ở nguồn ưu tiên cao hơn thường thay thế toàn bộ list; với map, các entry có thể được kết hợp theo khóa. Phải kiểm thử effective configuration cho các profile quan trọng.

## 12. Cấu hình từ biến môi trường, command line và nguồn ngoài

Mỗi môi trường triển khai có thể cung cấp cùng một mô hình cấu hình qua nguồn khác nhau:

- Developer dùng `application-local.yml`.
- Container nhận environment variables.
- Lệnh chạy có thể truyền `--payment.gateway.max-retries=5`.
- Nền tảng triển khai có thể mount secret hoặc import config từ nguồn ngoài.

Ưu điểm của mô hình có kiểu là lớp Java không cần biết giá trị đến từ đâu. Binder giải quyết property source và chuyển đổi trước khi inject properties bean.

Không nên lưu bí mật trong command line nếu môi trường có thể ghi lại process arguments. Mật khẩu, token và private key nên đến từ secret manager hoặc cơ chế mount secret được kiểm soát.

## 13. Secrets và config tree

Spring Boot hỗ trợ import cấu hình dạng config tree trong các môi trường như Kubernetes secret mount. Ví dụ một thư mục chứa từng file:

```text
/run/secrets/payment/
  api-key
  client-secret
```

Có thể import thư mục như một nguồn cấu hình:

```properties
spring.config.import=optional:configtree:/run/secrets/payment/
```

Tên file trở thành tên property theo quy tắc config tree; nội dung file trở thành giá trị. Cần kiểm tra chính xác prefix và cách ánh xạ theo cấu trúc thư mục được mount.

Một properties class có thể nhận giá trị bí mật như một trường `String`, nhưng cần giới hạn quyền truy cập, không tạo `toString()` làm lộ secret và không log toàn bộ object. Với các secret cần xoay vòng khi ứng dụng đang chạy, phải có cơ chế reload hoặc khởi động lại theo chính sách triển khai; `@ConfigurationProperties` tự nó không bảo đảm hot reload.

## 14. Metadata cho IDE và tài liệu cấu hình

Spring Boot có thể sinh metadata để IDE gợi ý tên khóa, kiểu, mô tả và giá trị mặc định. Thư viện `spring-boot-configuration-processor` đọc các properties class và annotation liên quan trong quá trình build.

Với Gradle, dependency thường được khai báo ở cấu hình annotation processor:

```kotlin
dependencies {
    annotationProcessor("org.springframework.boot:spring-boot-configuration-processor")
}
```

Với Maven, cấu hình processor theo cách build của dự án. Artifact metadata thường được tạo trong `META-INF/spring-configuration-metadata.json` trong output build.

Có thể bổ sung mô tả và ví dụ cho trường bằng `@Description` hoặc metadata bổ sung phù hợp. Metadata cải thiện trải nghiệm authoring nhưng không thay thế validation runtime: IDE gợi ý đúng không có nghĩa deployment thực tế luôn cung cấp đúng giá trị.

## 15. So sánh ConfigurationProperties và @Value

`@Value` phù hợp khi cần inject một giá trị đơn lẻ hoặc dùng biểu thức SpEL trong một vị trí cụ thể. `@ConfigurationProperties` phù hợp khi có một nhóm cấu hình có cấu trúc và cần binding có kiểu.

| Tiêu chí | `@Value` | `@ConfigurationProperties` |
|---|---|---|
| Phạm vi | Thường một giá trị tại một điểm inject | Một nhóm thuộc tính theo prefix |
| Cấu trúc lồng nhau | Có thể truy cập từng path nhưng dễ phân tán | Hỗ trợ object lồng nhau tự nhiên |
| Kiểu | Conversion service có thể chuyển đổi giá trị | Binder hỗ trợ binding object và collection có cấu trúc |
| Validation | Thường cần kiểm tra riêng hoặc method validation | Có thể kết hợp `@Validated` và Bean Validation |
| Metadata IDE | Hạn chế theo từng injection point | Có thể sinh configuration metadata |
| SpEL | Hỗ trợ biểu thức `#{...}` | Không dùng SpEL làm cơ chế cấu hình thông thường |
| Kiểm thử | Kiểm tra bean chứa giá trị | Có thể kiểm thử riêng properties object và Binder |

Không cần thay mọi `@Value` trong ứng dụng. Hãy dùng `@ConfigurationProperties` khi cấu hình tạo thành một nhóm có ý nghĩa, nhiều trường liên quan hoặc cần schema và validation rõ ràng.

## 16. Kiểm thử binding và validation

Một properties class nên được kiểm thử như một hợp đồng dữ liệu. Kiểm thử cần xác minh tên khóa, chuyển đổi kiểu, default, nested object, collection và lỗi validation.

### 16.1. Kiểm thử ApplicationContextRunner

`ApplicationContextRunner` hữu ích để tạo context nhỏ, đăng ký properties class và cung cấp property test:

```java
class PaymentGatewayPropertiesTest {
    private final ApplicationContextRunner contextRunner =
        new ApplicationContextRunner()
            .withUserConfiguration(TestConfiguration.class)
            .withPropertyValues(
                "payment.gateway.base-url=https://pay.example.test",
                "payment.gateway.connect-timeout=2s",
                "payment.gateway.max-retries=4"
            );

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(PaymentGatewayProperties.class)
    static class TestConfiguration {}

    @Test
    void bindsTypedProperties() {
        contextRunner.run(context -> {
            assertThat(context).hasNotFailed();

            PaymentGatewayProperties properties = context.getBean(
                PaymentGatewayProperties.class
            );
            assertThat(properties.maxRetries()).isEqualTo(4);
            assertThat(properties.connectTimeout())
                .isEqualTo(Duration.ofSeconds(2));
        });
    }
}
```

Đây là ví dụ minh họa; import và cấu hình AssertJ, JUnit, Spring Boot test cần khớp phiên bản dự án. Nếu không cần `AutoConfigurations`, có thể dùng một runner tối giản chỉ với user configuration.

### 16.2. Kiểm thử giá trị không hợp lệ

Nên có test cho:

- Thiếu property bắt buộc.
- URL sai định dạng hoặc thiếu scheme theo hợp đồng.
- Duration âm hoặc bằng không khi không được phép.
- `max-retries` âm hoặc vượt giới hạn.
- Enum không tồn tại.
- Nested object có trường con không hợp lệ.
- Property lạ khi `ignoreUnknownFields = false`.
- Hai property source ghi đè nhau.
- Profile thay thế list hoặc merge map ngoài dự kiến.

Kiểm tra context khởi động thất bại đúng trường hợp giúp phát hiện lỗi cấu hình trước khi triển khai.

### 16.3. Kiểm thử Binder trực tiếp

Nếu muốn kiểm tra quy tắc bind độc lập với toàn application context, có thể dùng `Binder` và các `ConfigurationPropertySource` trong Spring Boot. Cách này hữu ích cho thư viện hoặc module cần xác minh ánh xạ property mà không khởi động toàn bộ ứng dụng.

Tuy nhiên, test Binder trực tiếp không kiểm tra bean registration, profile, auto-configuration hoặc toàn bộ thứ tự property source trong ứng dụng. Cần có ít nhất một integration test ở context thật cho các cấu hình quan trọng.

## 17. Chẩn đoán lỗi khi cấu hình không được bind như mong đợi

Khi properties bean có giá trị null, default hoặc khác dự kiến, hãy kiểm tra theo thứ tự:

1. Lớp có `@ConfigurationProperties` đúng prefix không?
2. Bean đã được đăng ký bằng `@EnableConfigurationProperties`, scanning hoặc cơ chế tương ứng chưa?
3. Package scan có bao phủ lớp đó không?
4. Tên khóa trong file có đúng canonical kebab-case không?
5. Biến môi trường có đúng quy tắc chuyển đổi không?
6. Profile nào đang hoạt động và file profile có được nạp không?
7. Property source nào có ưu tiên cao hơn và đang ghi đè giá trị?
8. Kiểu dữ liệu có chuyển đổi được không; duration và data size có đúng đơn vị không?
9. Nested object, list hoặc map có đúng cấu trúc không?
10. Validation có thất bại hoặc bị thiếu provider không?
11. Có khóa lạ bị bỏ qua do `ignoreUnknownFields` không?
12. Có nhầm lẫn giữa giá trị thiếu, default, null hoặc list bị thay thế không?

Khi debug, nên xem effective property theo key và nguồn cung cấp nếu công cụ của ứng dụng cho phép. Tránh in toàn bộ configuration object nếu chứa mật khẩu, token hoặc dữ liệu nhạy cảm.

## 18. Thời điểm binding và thay đổi cấu hình khi chạy

Trong mô hình phổ biến, `@ConfigurationProperties` được bind khi application context khởi tạo. Properties bean được inject vào các service và dùng trong suốt vòng đời bean.

Nếu file hoặc environment variable thay đổi sau khi ứng dụng đã chạy, object đã bind không tự động cập nhật chỉ vì nguồn bên ngoài đổi. Một số nền tảng bổ sung cơ chế refresh hoặc tạo context mới, nhưng đó là hành vi của hệ tích hợp và cần hiểu rõ lifecycle, proxy, tính nhất quán và thread safety.

Nếu cần cập nhật động:

- Nạp cấu hình mới vào object riêng.
- Validate toàn bộ trước khi công bố.
- Chỉ thay thế cấu hình hiệu lực sau khi hợp lệ.
- Tránh sửa từng field khi các thread có thể đọc đồng thời.
- Xác định thành phần nào cần được tái tạo hoặc đồng bộ lại.
- Kiểm thử hành vi khi refresh thất bại giữa chừng.

Với cấu hình thay đổi hiếm, restart/redeploy có thể là cách đơn giản và an toàn hơn. Không nên thiết kế hot reload chỉ vì nguồn cấu hình hỗ trợ cập nhật.

## 19. Checklist thiết kế ConfigurationProperties

1. Các khóa có chung trách nhiệm đã được gom dưới một prefix rõ chưa?
2. Tên property dùng quy ước kebab-case ổn định chưa?
3. Properties class đã được đăng ký đúng cách chưa?
4. Nên dùng JavaBean binding hay immutable constructor/record?
5. Nested object, List và Map có phản ánh đúng cấu trúc nghiệp vụ không?
6. Quy tắc merge list/map giữa profile và property source đã được hiểu và kiểm thử chưa?
7. Các giá trị có dùng kiểu phù hợp như `Duration`, `DataSize`, `URI`, enum không?
8. Đơn vị mặc định có rõ; có nên ghi hậu tố tường minh trong YAML không?
9. Giá trị mặc định có lý do và có an toàn khi cấu hình thiếu không?
10. Có `@Validated`, constraint trường và validation liên trường cần thiết không?
11. Có cần từ chối khóa không biết bằng `ignoreUnknownFields = false` không?
12. Precedence giữa file, profile, environment, system property và command line có rõ không?
13. Secret có được cấp từ nguồn bảo mật và tránh log không?
14. Configuration metadata có được sinh để hỗ trợ IDE và tài liệu không?
15. Có test binding đúng, binding sai, profile, precedence, nested collection và context startup không?
16. Cấu hình được bind lúc nào; có yêu cầu refresh/hot reload thực sự không?

`@ConfigurationProperties` biến một nhóm property rời rạc thành một hợp đồng cấu hình có kiểu. Prefix xác định namespace; class hoặc record mô tả cấu trúc; Binder chuyển đổi và ánh xạ dữ liệu; validation bảo vệ miền giá trị; property-source precedence quyết định giá trị hiệu lực. Khi những phần này được thiết kế và kiểm thử rõ ràng, cấu hình Spring trở thành một đặc tả khai báo dễ đọc, dễ thay đổi và có thể phát hiện sai sót ngay khi ứng dụng khởi động.
