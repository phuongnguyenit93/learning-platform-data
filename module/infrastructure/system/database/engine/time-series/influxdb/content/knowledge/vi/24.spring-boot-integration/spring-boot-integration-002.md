# Khai báo cấu hình có kiểu và nạp bí mật từ môi trường

> **Chương:** Tích hợp Spring Boot  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Tổ chức cấu hình InfluxDB thành bean có kiểu bằng @ConfigurationProperties, kiểm tra cấu hình ngay khi khởi động và nạp token từ environment hoặc configuration tree được nền tảng triển khai mount. Ví dụ client minh họa dùng InfluxDB 2.x Java client; phần cuối phân biệt cấu hình theo các thế hệ InfluxDB.

## 1. Vì sao cần cấu hình có kiểu?

Một ứng dụng Spring Boot thường chạy ở nhiều môi trường: máy lập trình, kiểm thử, staging và production. Mỗi môi trường có thể dùng InfluxDB server, organization, bucket và token khác nhau. Nếu viết URL hoặc token trực tiếp trong mã nguồn, mỗi lần đổi môi trường lại phải sửa code hoặc đóng gói artifact mới.

Spring Boot cung cấp cơ chế externalized configuration để cùng một mã ứng dụng nhận giá trị từ:

- application.yaml hoặc application.properties.
- File cấu hình bên ngoài JAR.
- Environment variables do shell, container hoặc nền tảng triển khai cấp.
- Java system properties và command-line arguments.
- Configuration tree được mount từ Kubernetes Secret, Docker secret hoặc hệ thống triển khai khác.
- Config data integration của hệ thống quản lý secret, ví dụ Spring Cloud Vault.

@ConfigurationProperties gom các giá trị liên quan vào một đối tượng Java có kiểu. Nhờ vậy, ứng dụng có thể kiểm tra URL, token, organization, bucket và timeout trước khi tạo InfluxDB client.

Bài này giải quyết ba việc:

1. Khai báo một nhóm cấu hình InfluxDB có cấu trúc và kiểu dữ liệu rõ ràng.
2. Ràng buộc giá trị hợp lệ để ứng dụng fail fast khi cấu hình sai hoặc thiếu.
3. Nạp bí mật từ môi trường hoặc file secret được mount mà không đưa token vào Git hay JAR.

Sau bài học, người học có thể:

- Phân biệt @ConfigurationProperties, @Value và Environment.
- Khai báo POJO cấu hình InfluxDB với @ConfigurationProperties.
- Bật binding bằng @ConfigurationPropertiesScan hoặc @EnableConfigurationProperties.
- Dùng Jakarta Bean Validation để kiểm tra cấu hình.
- Hiểu relaxed binding và quy tắc đổi tên environment variable.
- Biết nguồn cấu hình nào ghi đè nguồn nào.
- Nạp token từ environment variable hoặc configtree.
- Tạo InfluxDB client bean từ cấu hình đã được kiểm tra.
- Quản lý token, rotation và vòng đời client trong Spring context.
- Kiểm thử cấu hình mà không cần ghi dữ liệu thật vào database.

## 2. Luồng cấu hình từ môi trường đến InfluxDB client

Không nên để từng service tự đọc biến môi trường hoặc tự tạo client. Một luồng cấu hình rõ ràng giúp tập trung validation, bảo mật và quản lý lifecycle.

~~~mermaid
flowchart TD
    A["application.yaml / profile config"] --> E["Spring Environment"]
    B["Environment variables"] --> E
    C["Mounted secrets / configtree"] --> E
    D["System properties / command line"] --> E
    E --> F["Configuration Binder"]
    F --> G["InfluxProperties"]
    G --> H{"Bean Validation"}
    H -->|Hợp lệ| I["InfluxDBClient bean"]
    H -->|Không hợp lệ| J["Application startup fails"]
    I --> K["Service beans"]
    K --> L["InfluxDB API"]
~~~

| Thành phần | Trách nhiệm |
| --- | --- |
| Property source | Cung cấp giá trị từ file, environment hoặc secret mount |
| Environment | Hợp nhất các nguồn cấu hình theo quy tắc precedence |
| Binder | Chuyển key/value thành thuộc tính của Java object |
| InfluxProperties | Mô tả cấu hình InfluxDB bằng kiểu Java |
| Bean Validation | Từ chối cấu hình thiếu hoặc sai |
| InfluxDBClient bean | Tạo và quản lý client dùng chung trong Spring context |
| Service | Dùng client đã được inject để thực hiện nghiệp vụ |

Nếu validation thất bại, Spring không hoàn tất ApplicationContext. Đây là hành vi mong muốn đối với cấu hình kết nối bắt buộc: service không nên khởi động trong trạng thái URL hoặc token bị thiếu.

## 3. Phạm vi phiên bản và dependency

Ví dụ trong bài dùng API phổ biến của Spring Boot 3.5.x/4.0.x và InfluxDB 2.x Java client 8.x. Spring Boot 3.x và 4.x dùng namespace jakarta.validation; không trộn import javax.validation của ứng dụng Spring Boot cũ.

Với InfluxDB 2.x Java client, dependency tham khảo:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Thêm validation starter của đúng Spring Boot BOM:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

Nếu dự án cần gợi ý cấu hình và autocomplete trong IDE, thêm configuration processor ở chế độ optional:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-configuration-processor</artifactId>
    <optional>true</optional>
</dependency>
~~~

Không tự thêm version riêng cho dependency Spring Boot nếu dự án đã dùng spring-boot-starter-parent hoặc spring-boot-dependencies BOM. Hãy để BOM của ứng dụng quản lý version đồng bộ. Pin version InfluxDB Java client theo release đã được kiểm thử với JDK của dự án.

spring-boot-starter-validation cung cấp Jakarta Bean Validation implementation cho các constraint như @NotBlank, @Min, @Max và @AssertTrue. Chỉ khai báo annotation mà không có validation implementation trên classpath thì các constraint không được thực thi như mong muốn.

## 4. Khai báo application.yaml không chứa token thật

Một file cấu hình cơ bản có thể đặt URL, organization, bucket và timeout mặc định. Token được tham chiếu từ environment variable:

~~~yaml
app:
  influx:
    url: ${INFLUX_URL:http://localhost:8086}
    org: ${INFLUX_ORG:factory-ops}
    bucket: ${INFLUX_BUCKET:factory-raw}
    token: ${INFLUX_TOKEN:}
    connect-timeout-ms: ${INFLUX_CONNECT_TIMEOUT_MS:5000}
    read-timeout-ms: ${INFLUX_READ_TIMEOUT_MS:30000}
    write-timeout-ms: ${INFLUX_WRITE_TIMEOUT_MS:10000}
~~~

Giải thích:

- app.influx là prefix do ứng dụng tự đặt, không phải property namespace bắt buộc của InfluxData.
- url là base URL của InfluxDB 2.x, ví dụ http://localhost:8086 hoặc URL HTTPS của InfluxDB Cloud.
- org là tên organization.
- bucket là bucket mặc định cho write.
- token được lấy từ INFLUX_TOKEN; giá trị mặc định rỗng để Bean Validation phát hiện thiếu token.
- Các timeout là số mili giây và được chuyển thành timeout của HTTP client.

Các giá trị mặc định trong ví dụ chỉ phục vụ môi trường local. Production phải cung cấp URL, organization, bucket và token của môi trường tương ứng. Không ghi token thật vào application.yaml, kể cả file mang tên application-prod.yaml.

Nếu không muốn dùng placeholder trong YAML, có thể để các property được bind trực tiếp từ environment variable theo quy tắc relaxed binding ở phần sau.

## 5. Tạo lớp InfluxProperties có kiểu

Thay vì rải nhiều @Value trong các service, tạo một lớp duy nhất mô tả cấu hình kết nối.

~~~java
package com.example.telemetry.config;

import java.net.URI;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "app.influx")
@Validated
public class InfluxProperties {

    @NotNull
    private URI url;

    @NotBlank
    private String token;

    @NotBlank
    private String org;

    @NotBlank
    private String bucket;

    @Min(1)
    @Max(120000)
    private long connectTimeoutMs = 5000;

    @Min(1)
    @Max(300000)
    private long readTimeoutMs = 30000;

    @Min(1)
    @Max(300000)
    private long writeTimeoutMs = 10000;

    @AssertTrue(message =
        "app.influx.url must be an absolute http(s) URL without user info")
    public boolean isUrlSupported() {
        if (url == null) {
            return true;
        }

        String scheme = url.getScheme();
        boolean supportedScheme =
            "http".equalsIgnoreCase(scheme)
                || "https".equalsIgnoreCase(scheme);

        return url.isAbsolute()
            && url.getHost() != null
            && url.getUserInfo() == null
            && supportedScheme;
    }

    public URI getUrl() {
        return url;
    }

    public void setUrl(URI url) {
        this.url = url;
    }

    public String getToken() {
        return token;
    }

    public void setToken(String token) {
        this.token = token;
    }

    public String getOrg() {
        return org;
    }

    public void setOrg(String org) {
        this.org = org;
    }

    public String getBucket() {
        return bucket;
    }

    public void setBucket(String bucket) {
        this.bucket = bucket;
    }

    public long getConnectTimeoutMs() {
        return connectTimeoutMs;
    }

    public void setConnectTimeoutMs(long connectTimeoutMs) {
        this.connectTimeoutMs = connectTimeoutMs;
    }

    public long getReadTimeoutMs() {
        return readTimeoutMs;
    }

    public void setReadTimeoutMs(long readTimeoutMs) {
        this.readTimeoutMs = readTimeoutMs;
    }

    public long getWriteTimeoutMs() {
        return writeTimeoutMs;
    }

    public void setWriteTimeoutMs(long writeTimeoutMs) {
        this.writeTimeoutMs = writeTimeoutMs;
    }
}
~~~

### 5.1. Vì sao dùng từng kiểu dữ liệu?

| Property | Kiểu Java | Lý do |
| --- | --- | --- |
| url | URI | Có thể kiểm tra scheme, host và user info |
| token | String | Binder nhận secret từ nhiều property source; chuyển sang char[] tại thời điểm tạo client |
| org | String | Tên organization |
| bucket | String | Tên bucket |
| connectTimeoutMs | long | Giá trị số, có thể giới hạn min/max |
| readTimeoutMs | long | Giá trị số, có thể giới hạn min/max |
| writeTimeoutMs | long | Giá trị số, có thể giới hạn min/max |

Dùng URI thay cho chuỗi thuần cho phép phát hiện URL thiếu host hoặc chứa user information. Dùng số nguyên cho timeout giúp Binder chuyển giá trị từ YAML/environment sang kiểu số trước khi ứng dụng khởi tạo HTTP client.

### 5.2. Validation bảo vệ điều gì?

- @NotNull yêu cầu URL tồn tại.
- @NotBlank từ chối token, organization hoặc bucket rỗng/chỉ có khoảng trắng.
- @Min và @Max giới hạn timeout trong khoảng vận hành hợp lệ.
- @AssertTrue kiểm tra URL có scheme HTTP/HTTPS, host và không nhúng username/password.

isUrlSupported() trả true khi URL null để lỗi được báo bởi @NotNull tại property url; điều này tránh tạo thêm một lỗi URL phụ khi giá trị gốc còn thiếu.

Validation ở đây kiểm tra hình dạng cấu hình. Nó không chứng minh server tồn tại, token được chấp nhận hoặc bucket thực sự có trên server. Các điều kiện đó chỉ được xác minh khi ứng dụng gọi InfluxDB API.

## 6. Đăng ký ConfigurationProperties bean

Có hai cách phổ biến. Chọn một cách theo cấu trúc dự án, không cần bật cả hai cho cùng một class.

### 6.1. Quét tự động bằng ConfigurationPropertiesScan

Trong application class:

~~~java
package com.example.telemetry;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class TelemetryApplication {

    public static void main(String[] args) {
        SpringApplication.run(TelemetryApplication.class, args);
    }
}
~~~

@ConfigurationPropertiesScan quét từ package của application class và các package con. Đặt InfluxProperties trong package com.example.telemetry.config để class được phát hiện.

Nếu properties class nằm ngoài cây package được quét, chỉ định package rõ ràng:

~~~java
@ConfigurationPropertiesScan({
    "com.example.telemetry.config",
    "com.example.shared.config"
})
~~~

### 6.2. Đăng ký tường minh bằng EnableConfigurationProperties

Nếu muốn đăng ký từng class:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {
}
~~~

Khi dùng cách này, không cần @ConfigurationPropertiesScan cho InfluxProperties. Cách đăng ký tường minh phù hợp với module cấu hình nhỏ hoặc auto-configuration riêng.

## 7. Tạo InfluxDB client bean từ cấu hình đã validate

Sau khi Spring bind và validate InfluxProperties, tạo client như một bean dùng chung.

Ví dụ với InfluxDB 2.x Java client:

~~~java
package com.example.telemetry.config;

import java.util.concurrent.TimeUnit;

import okhttp3.OkHttpClient;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxClientConfiguration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDBClient(InfluxProperties properties) {

        OkHttpClient.Builder httpClient =
            new OkHttpClient.Builder()
                .connectTimeout(
                    properties.getConnectTimeoutMs(),
                    TimeUnit.MILLISECONDS
                )
                .readTimeout(
                    properties.getReadTimeoutMs(),
                    TimeUnit.MILLISECONDS
                )
                .writeTimeout(
                    properties.getWriteTimeoutMs(),
                    TimeUnit.MILLISECONDS
                );

        InfluxDBClientOptions options =
            new InfluxDBClientOptions.Builder()
                .url(properties.getUrl().toString())
                .authenticateToken(
                    properties.getToken().toCharArray()
                )
                .org(properties.getOrg())
                .bucket(properties.getBucket())
                .okHttpClient(httpClient)
                .build();

        return InfluxDBClientFactory.create(options);
    }
}
~~~

Lợi ích của cách đăng ký này:

- Chỉ có một nơi tạo client.
- Mọi service nhận cùng bean đã được cấu hình.
- Validation xảy ra trước khi Spring tạo client bean.
- Timeout được cấu hình tập trung.
- Spring gọi close() khi ApplicationContext đóng nhờ destroyMethod.

Không tạo client mới cho mỗi request hoặc mỗi point. Client giữ tài nguyên HTTP và nên được tái sử dụng theo vòng đời ứng dụng. Nếu dùng thêm WriteApi bất đồng bộ, hãy quản lý và đóng writer theo lifecycle tương ứng để flush dữ liệu đang chờ.

### 7.1. Inject client vào service

~~~java
import com.influxdb.client.InfluxDBClient;
import org.springframework.stereotype.Service;

@Service
public class SensorMetricsService {

    private final InfluxDBClient influxDBClient;

    public SensorMetricsService(InfluxDBClient influxDBClient) {
        this.influxDBClient = influxDBClient;
    }
}
~~~

Ví dụ này chỉ minh họa constructor injection và lifecycle. Nó không chứng minh token có quyền ghi hoặc server đang reachable; muốn xác minh kết nối thật cần thực hiện một query/write kiểm thử có kiểm soát.

## 8. Vì sao nên dùng ConfigurationProperties thay cho nhiều Value?

Value phù hợp khi một bean cần một hoặc hai giá trị đơn giản. Khi có một nhóm cấu hình liên quan, ConfigurationProperties dễ bảo trì hơn.

| Tiêu chí | Value | ConfigurationProperties |
| --- | --- | --- |
| Một property đơn | Phù hợp | Có thể dùng nhưng hơi dư |
| Nhóm property có cấu trúc | Khó gom | Tự nhiên |
| Relaxed binding | Hỗ trợ hạn chế hơn | Hỗ trợ đầy đủ |
| Validation theo object | Không có sẵn ở cấp nhóm | Kết hợp Validated và Jakarta Validation |
| Metadata/autocomplete | Không | Có thể sinh metadata |
| Dễ unit test | Cần test từng bean sử dụng | Có thể test trực tiếp properties bean |
| Nested properties | Thường phải thêm nhiều placeholder | Hỗ trợ object lồng nhau |

Không cần thay toàn bộ Value trong ứng dụng. Chọn ConfigurationProperties cho cấu hình do ứng dụng định nghĩa, có nhiều field và cần validation.

## 9. Relaxed binding và tên environment variable

Spring Boot cho phép nhiều cách viết property name tương ứng với cùng một Java property. Với prefix app.influx, tên property chuẩn là:

~~~text
app.influx.url
app.influx.org
app.influx.bucket
app.influx.token
~~~

Các tên environment variable trực tiếp tương ứng:

| Property key | Environment variable |
| --- | --- |
| app.influx.url | APP_INFLUX_URL |
| app.influx.org | APP_INFLUX_ORG |
| app.influx.bucket | APP_INFLUX_BUCKET |
| app.influx.token | APP_INFLUX_TOKEN |

Quy tắc chuyển canonical property name thành environment variable:

1. Thay dấu chấm bằng dấu gạch dưới.
2. Loại bỏ dấu gạch ngang.
3. Chuyển tất cả thành chữ hoa.

Ví dụ property app.influx.connect-timeout-ms chuyển trực tiếp thành APP_INFLUX_CONNECTTIMEOUTMS, không phải APP_INFLUX_CONNECT_TIMEOUT_MS.

Trong YAML ở phần trước, ta dùng placeholder ${INFLUX_CONNECT_TIMEOUT_MS:5000}. Với cách đó, tên environment variable là do người viết placeholder lựa chọn, nên có thể giữ dấu phân tách dễ đọc. Cần phân biệt tên biến placeholder với tên được Binder suy ra tự động.

### 9.1. Cấu hình trực tiếp bằng environment

Nếu không khai báo các placeholder cho từng field trong YAML, có thể bind trực tiếp:

~~~bash
export APP_INFLUX_URL="https://influx.example.internal:8086"
export APP_INFLUX_ORG="factory-ops"
export APP_INFLUX_BUCKET="factory-raw"
export APP_INFLUX_TOKEN="replace-with-a-scoped-token"
export APP_INFLUX_CONNECTTIMEOUTMS="5000"
export APP_INFLUX_READTIMEOUTMS="30000"
export APP_INFLUX_WRITETIMEOUTMS="10000"
~~~

Binder chuyển các giá trị số thành long. Nếu giá trị không phải số hoặc ngoài giới hạn validation, ApplicationContext không khởi động.

Trên Windows PowerShell, cách khai báo biến môi trường cho tiến trình hiện tại:

~~~powershell
$env:APP_INFLUX_URL = "http://localhost:8086"
$env:APP_INFLUX_ORG = "factory-ops"
$env:APP_INFLUX_BUCKET = "factory-raw"
$env:APP_INFLUX_TOKEN = "<SCOPED_TOKEN>"
~~~

Không đưa token thật vào script được commit hoặc chia sẻ rộng. Cấu hình shell chỉ tồn tại theo phạm vi tiến trình/shell; cách cấp secret cho production nên do nền tảng triển khai quản lý.

## 10. Nguồn cấu hình và thứ tự ghi đè

Spring Boot hợp nhất nhiều property sources vào Environment. Khi cùng một property được khai báo ở nhiều nguồn, nguồn có precedence cao hơn sẽ quyết định giá trị cuối cùng.

Một số nguồn quan trọng, theo thứ tự từ thấp lên cao:

| Mức tương đối | Nguồn | Ví dụ |
| --- | --- | --- |
| Thấp | Default properties | SpringApplication.setDefaultProperties() |
| | File config data | application.yaml, application-prod.yaml |
| | OS environment variables | APP_INFLUX_URL |
| | Java system properties | -Dapp.influx.url=... |
| Cao | SPRING_APPLICATION_JSON | JSON trong environment/system property |
| Cao hơn | Command-line arguments | --app.influx.url=... |

Thứ tự đầy đủ còn có các nguồn như @PropertySource, JNDI, servlet parameters và test property sources. Bảng trên tập trung vào các nguồn thường gặp trong ứng dụng service.

Ví dụ:
- application.yaml đặt URL local.
- Deployment đặt APP_INFLUX_URL thành URL staging.
- JVM argument -Dapp.influx.url=... có thể ghi đè environment.
- Command-line argument --app.influx.url=... có thể ghi đè các giá trị trên.

Không dùng command-line argument để truyền token production. Command line có thể xuất hiện trong process listing, lịch sử shell, log của hệ thống triển khai hoặc công cụ chẩn đoán.

### 10.1. Không nhầm precedence với profile

application-prod.yaml là file config data theo profile. Nó được nạp khi profile prod active và có thể ghi đè cấu hình không theo profile. Environment variables có precedence cao hơn config data.

Vì vậy, nếu application-prod.yaml có URL production nhưng APP_INFLUX_URL vẫn trỏ staging, environment variable có thể khiến ứng dụng kết nối staging. Khi điều tra sai môi trường, kiểm tra giá trị cuối cùng trong Environment và nguồn đã cung cấp giá trị đó.

## 11. Dùng profile cho cấu hình không nhạy cảm

Có thể tách các giá trị theo môi trường.

application.yaml:

~~~yaml
app:
  influx:
    url: ${INFLUX_URL:http://localhost:8086}
    org: ${INFLUX_ORG:dev-org}
    bucket: ${INFLUX_BUCKET:dev-raw}
    token: ${INFLUX_TOKEN:}
    connect-timeout-ms: 5000
    read-timeout-ms: 30000
    write-timeout-ms: 10000
~~~

application-prod.yaml:

~~~yaml
app:
  influx:
    url: https://influx.production.example:8086
    org: production-ops
    bucket: metrics-raw
~~~

Kích hoạt profile:

~~~bash
export SPRING_PROFILES_ACTIVE=prod
~~~

File profile nên chứa endpoint và tên tài nguyên không nhạy cảm nếu chính sách tổ chức cho phép. Token production vẫn nên đến từ secret source riêng. Không tạo application-prod.yaml chứa token rồi commit vào repository.

Profile là cách chọn cấu hình theo môi trường, không phải cơ chế bảo mật. Người có quyền đọc JAR hoặc file config vẫn có thể đọc secret được lưu trực tiếp trong đó.

## 12. Nạp token từ environment variable

Đối với container hoặc VM, nền tảng triển khai có thể inject environment variable:

~~~text
INFLUX_URL=https://influx.production.example:8086
INFLUX_ORG=production-ops
INFLUX_BUCKET=metrics-raw
INFLUX_TOKEN=<SECRET_INJECTED_AT_RUNTIME>
~~~

Với YAML dùng placeholder, INFLUX_TOKEN được thay vào app.influx.token. Với relaxed binding trực tiếp, dùng APP_INFLUX_TOKEN.

Ưu điểm:
- Không phải sửa hoặc build lại JAR khi rotate token.
- Cùng artifact có thể chạy trên nhiều môi trường.
- Nền tảng container/orchestrator có thể quản lý giá trị theo deployment.

Giới hạn:
- Environment variable có thể bị đọc bởi tiến trình hoặc người có quyền kiểm soát runtime.
- Một số công cụ có thể hiển thị environment trong diagnostics.
- Việc cập nhật secret ở nền tảng không tự động thay giá trị đã bind trong một Spring ApplicationContext đang chạy.

Environment variable là phương thức cấp cấu hình phổ biến, nhưng không phải secret manager tự thân. Với production, dùng cơ chế secrets của nền tảng để cấp giá trị và giới hạn quyền đọc.

## 13. Nạp secret dạng file bằng configtree

Kubernetes Secret hoặc Docker secret thường được mount thành file. Spring Boot có configtree để biến tên file và cấu trúc thư mục thành property keys.

Ví dụ thư mục được mount:

~~~text
/run/secrets/
  app/
    influx/
      token
~~~

Nội dung file token chỉ chứa token của InfluxDB, không chứa tên key hoặc YAML wrapper.

Trong application-prod.yaml:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/"

app:
  influx:
    url: https://influx.production.example:8086
    org: production-ops
    bucket: metrics-raw
    connect-timeout-ms: 5000
    read-timeout-ms: 30000
    write-timeout-ms: 10000
~~~

Spring Boot tạo property app.influx.token từ đường dẫn /run/secrets/app/influx/token. InfluxProperties bind property đó như các giá trị khác.

### 13.1. Khi nào dùng optional?

Nếu secret mount là bắt buộc để ứng dụng chạy production, không thêm tiền tố optional:. Nếu directory không tồn tại, ứng dụng dừng ngay và báo lỗi config data location.

Nếu cùng một artifact còn chạy ở local không có secret mount, có thể dùng profile riêng hoặc import optional:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
~~~

Tuy nhiên, optional: chỉ bỏ qua lỗi thiếu location. Nó không làm token trở thành không bắt buộc. @NotBlank vẫn khiến application fail nếu không có token từ nguồn nào khác.

### 13.2. Tách config thường và secret

Có thể mount nhiều file:

~~~text
/run/secrets/
  app/
    influx/
      token
  external/
    api-key
~~~

Mỗi đường dẫn tạo property tương ứng:
- app.influx.token
- external.api-key

Cấu hình thường như URL, bucket, timeout có thể ở application-prod.yaml hoặc ConfigMap. Token nằm trong Secret mount. Phân tách này giúp người quản trị endpoint không nhất thiết phải có quyền đọc token.

## 14. Tích hợp secret manager

Spring Boot không tự mã hóa/giải mã mọi property bằng một cơ chế encryption built-in. Nếu tổ chức dùng hệ thống quản lý secret tập trung, hãy dùng integration phù hợp thay vì tự viết thuật toán mã hóa trong @ConfigurationProperties.

Ví dụ với HashiCorp Vault, Spring Cloud Vault có thể đưa secret vào Spring Environment thông qua Config Data integration. Khi cấu hình đúng, InfluxProperties vẫn bind như bình thường; lớp Java không cần biết secret đến từ environment, configtree hay Vault.

Nguyên tắc:
- Dùng secret manager được tổ chức hỗ trợ.
- Cấp token InfluxDB theo quyền tối thiểu.
- Hạn chế quyền đọc secret theo workload/service account.
- Không ghi secret vào log hoặc exception message.
- Theo dõi rotation và thời hạn token.
- Không nhầm việc Base64-encode một secret với mã hóa bảo mật.

Base64 chỉ là encoding, không bảo vệ secret khỏi người đọc được giá trị.

## 15. Fail fast khi thiếu hoặc sai cấu hình

Với các property bắt buộc, không đặt default giả cho production. Token rỗng phải làm ứng dụng dừng ở startup thay vì đợi tới request đầu tiên mới gặp 401.

| Giá trị | Kết quả mong đợi |
| --- | --- |
| app.influx.token không có | @NotBlank làm validation thất bại |
| app.influx.org rỗng | @NotBlank làm validation thất bại |
| app.influx.bucket rỗng | @NotBlank làm validation thất bại |
| URL là ftp://host | @AssertTrue từ chối scheme |
| URL không có host | @AssertTrue từ chối URL |
| Timeout bằng 0 | @Min(1) từ chối |
| Timeout lớn hơn giới hạn | @Max từ chối |
| Timeout chứa chữ không chuyển thành số | Binder báo lỗi binding |

Fail fast không đồng nghĩa phải query InfluxDB ngay khi ApplicationContext tạo bean. Factory có thể tạo client mà chưa thực hiện network request. Nếu cần readiness check thật, xây một health indicator hoặc startup check riêng với timeout và chính sách retry rõ ràng; không trộn network availability với validation cấu hình.

## 16. Kiểm thử ConfigurationProperties

Có thể kiểm tra binding bằng Spring test properties mà không cần token thật hoặc database production.

Ví dụ một test khởi động context với giá trị giả:

~~~java
package com.example.telemetry.config;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
    "app.influx.url=http://localhost:8086",
    "app.influx.org=test-org",
    "app.influx.bucket=test-bucket",
    "app.influx.token=test-token",
    "app.influx.connect-timeout-ms=1000",
    "app.influx.read-timeout-ms=2000",
    "app.influx.write-timeout-ms=2000"
})
class InfluxPropertiesTest {

    @Autowired
    private InfluxProperties properties;

    @Test
    void bindsInfluxConfiguration() {
        assertEquals("test-org", properties.getOrg());
        assertEquals("test-bucket", properties.getBucket());
        assertEquals(1000, properties.getConnectTimeoutMs());
    }
}
~~~

Test cần import JUnit Jupiter và Spring Boot Test theo BOM của dự án. Nếu test chỉ xác minh binding, không cần gọi write hoặc query InfluxDB.

### 16.1. Kiểm tra validation thất bại

Một test khác có thể dùng ApplicationContextRunner hoặc context test với token rỗng để xác nhận startup thất bại. Mục tiêu là kiểm tra thông báo lỗi chỉ rõ property sai, không in giá trị token.

Không dùng token production trong test. Không chạy test cấu hình bằng cách gọi endpoint ghi thật vào bucket dùng chung.

### 16.2. Kiểm tra nguồn cấu hình

Khi cần xác minh precedence, cấp hai giá trị khác nhau:
- application.yaml: app.influx.org=file-org
- Environment: APP_INFLUX_ORG=env-org

Giá trị sau binding phải là env-org. Gỡ biến môi trường sau test để tránh ảnh hưởng lần chạy local tiếp theo.

## 17. Xem cấu hình mà không làm lộ secret

Actuator có các endpoint chẩn đoán như env và configprops giúp kiểm tra property source và kết quả binding. Các endpoint này có thể hữu ích khi điều tra vì sao URL hoặc bucket không đúng.

Tuy nhiên:
- Không expose env hoặc configprops công khai.
- Chỉ bật endpoint cần thiết trong mạng quản trị.
- Kiểm tra sanitization đối với property nhạy cảm, nhất là custom key token.
- Không copy toàn bộ output diagnostics vào ticket hoặc log nếu có thể chứa thông tin nhạy cảm.
- Không in object InfluxProperties bằng toString() nếu nó có trường token.

Một lỗi bảo mật thường gặp là dùng Lombok @Data trên properties class chứa token. @Data tự sinh toString() và có thể in token. Nếu dùng Lombok, loại trường token khỏi toString() bằng @ToString.Exclude, hoặc tự triển khai toString() chỉ chứa thông tin không nhạy cảm.

## 18. Rotation token và vòng đời client

Khi token bị rotate:

1. Tạo token mới với quyền tương đương hoặc hẹp hơn.
2. Cập nhật secret ở môi trường triển khai.
3. Khởi động lại instance hoặc dùng cơ chế refresh/recreate client đã được thiết kế.
4. Xác minh write/query bằng token mới.
5. Thu hồi token cũ sau khi các instance đã chuyển đổi.

@ConfigurationProperties được bind vào object trong quá trình khởi động ApplicationContext. Thay environment variable trong container đang chạy không tự cập nhật object đã bind và không tự thay token bên trong client đã tạo.

Với cấu hình thông thường, rolling restart là cách đơn giản để mỗi instance nhận secret mới và tạo client mới. Nếu hệ thống cần hot rotation không restart, phải thiết kế bean/lifecycle có khả năng thay client an toàn; không chỉ sửa file secret rồi giả định client hiện tại tự đọc lại.

Không đóng client singleton khi một request kết thúc. Spring quản lý bean và gọi destroy method khi context đóng. Khi thay client trong runtime, cần ngăn request mới dùng instance cũ trước khi đóng nó.

## 19. Khác biệt cấu hình theo thế hệ InfluxDB

Ví dụ bean ở phần 7 dùng InfluxDB 2.x Java client và bộ tham số URL, token, organization, bucket.

| Server | Nhóm cấu hình nên bind | Client |
| --- | --- | --- |
| InfluxDB 1.x native | URL, username, password, database, retention policy | org.influxdb:influxdb-java |
| InfluxDB 1.8 compatibility API v2 | URL, compatibility token, database/RP mapping theo API | com.influxdb:influxdb-client-java với createV1() hoặc API compatibility phù hợp |
| InfluxDB 2.x | URL, API token, organization, bucket | com.influxdb:influxdb-client-java |
| InfluxDB 3.x | Host, database token, database | com.influxdb:influxdb3-java |

Nếu module dùng InfluxDB 3, tạo một properties class riêng, ví dụ prefix app.influx3, với host, database và database-token; bean dùng factory/API của Java client v3. Không đổi URL trong bean v2 rồi giữ nguyên org, bucket và InfluxDBClientFactory.create() để giả định đã tương thích.

Nếu một ứng dụng cần kết nối nhiều thế hệ InfluxDB cùng lúc, tách cấu hình theo prefix và tách bean bằng tên hoặc qualifier. Không dùng một properties object mơ hồ chứa cả bucket, database, org, username và nhiều token nếu các giá trị không thuộc cùng một kết nối.

## 20. Troubleshooting cấu hình Spring Boot

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Could not resolve placeholder | Placeholder bắt buộc không có nguồn | Kiểm tra environment variable hoặc thêm default phù hợp |
| BindException | Giá trị không chuyển được sang URI/long | Kiểm tra định dạng URL và timeout |
| BindValidationException | Vi phạm NotBlank, Min, Max hoặc URL validation | Đọc tên property trong lỗi; sửa nguồn cấu hình |
| Token luôn rỗng | Dùng sai tên biến hoặc secret mount chưa đúng | Kiểm tra placeholder và relaxed binding |
| URL local vẫn được dùng ở production | Environment override chưa được inject hoặc profile chưa active | Kiểm tra active profile và property source |
| Environment có token nhưng bean không nhận | Tên biến không khớp prefix hoặc placeholder | Dùng APP_INFLUX_TOKEN cho direct binding hoặc INFLUX_TOKEN khi YAML tham chiếu |
| Configtree không tìm thấy file | Sai mount path hoặc sai cấu trúc thư mục | Kiểm tra spring.config.import và tên file |
| Token không bị cập nhật sau rotation | Properties/client đã được tạo khi startup | Restart hoặc triển khai cơ chế recreate client |
| 401 sau khi app start | Token sai, hết hiệu lực hoặc không đúng cluster | Xác minh credential với server |
| 403 khi write | Token thiếu quyền Write trên bucket | Cấp đúng scope; không cấp admin toàn cục |
| Client dùng nhầm bucket | Profile/env ghi đè giá trị mặc định | Kiểm tra giá trị cuối cùng của app.influx.bucket |
| Secret xuất hiện trong log | Log toàn bộ properties object hoặc request | Loại secret khỏi toString, log và diagnostics |

### 20.1. Quy trình điều tra

1. Xác nhận SPRING_PROFILES_ACTIVE và file profile được nạp.
2. Kiểm tra tên biến môi trường theo prefix app.influx.
3. Kiểm tra placeholder có default rỗng hay bắt buộc.
4. Xác nhận configtree path và file secret được mount.
5. Đọc lỗi Binder/Bean Validation để xác định property cụ thể.
6. Kiểm tra URL, organization và bucket mà không in token.
7. Xác minh token có quyền Read/Write trên đúng bucket.
8. Nếu token vừa rotate, xác nhận instance đã tạo client mới.
9. Chỉ sau khi cấu hình hợp lệ mới kiểm tra network/TLS và InfluxDB API.

## 21. Bài thực hành có đáp án

**Bài 1 — Khai báo prefix.** Với class InfluxProperties có @ConfigurationProperties(prefix = "app.influx"), property URL có tên chuẩn nào?

**Đáp án:** app.influx.url.

**Bài 2 — Relaxed binding.** Environment variable nào bind trực tiếp tới app.influx.bucket?

**Đáp án:** APP_INFLUX_BUCKET.

**Bài 3 — Validation.** Vì sao token dùng @NotBlank thay vì chỉ @NotNull?

**Đáp án:** @NotNull vẫn chấp nhận chuỗi rỗng hoặc chỉ có khoảng trắng; @NotBlank từ chối cả hai.

**Bài 4 — Timeout.** Giá trị connect-timeout-ms: 0 có hợp lệ với class ở bài không?

**Đáp án:** Không. @Min(1) yêu cầu ít nhất 1 millisecond.

**Bài 5 — Config precedence.** application.yaml đặt factory-ops, environment đặt APP_INFLUX_ORG=prod-ops. Giá trị nào được bind?

**Đáp án:** prod-ops, vì environment variable có precedence cao hơn config data.

**Bài 6 — Secret file.** File /run/secrets/app/influx/token được import bằng configtree:/run/secrets/ tạo property nào?

**Đáp án:** app.influx.token.

**Bài 7 — Optional import.** Dùng optional:configtree: có làm token bắt buộc trở thành tùy chọn không?

**Đáp án:** Không. Nó chỉ cho phép bỏ qua location không tồn tại; @NotBlank vẫn yêu cầu token có giá trị từ một nguồn khác.

**Bài 8 — Bean lifecycle.** Vì sao InfluxDB client được tạo bằng @Bean(destroyMethod = "close")?

**Đáp án:** Spring gọi close() khi ApplicationContext đóng, giúp giải phóng tài nguyên HTTP client.

**Bài 9 — Rotation.** Cập nhật environment variable trong container đang chạy có tự đổi token trong client bean hiện tại không?

**Đáp án:** Không. Cấu hình đã bind và client đã tạo không tự đọc lại environment; cần restart hoặc cơ chế recreate client có kiểm soát.

**Bài 10 — Phiên bản.** Có thể dùng bean InfluxDBClientFactory.create(url, token, org, bucket) cho InfluxDB 3 chỉ bằng cách đổi URL không?

**Đáp án:** Không. InfluxDB 3 dùng Java client và API riêng, với host, database token và database.

## 22. Checklist trước khi triển khai

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Prefix | Property prefix có nhất quán? | Dùng app.influx hoặc prefix được quy định |
| Binding | Class có được scan/enable? | Properties bean xuất hiện trong context |
| Types | URI, String và timeout có kiểu phù hợp? | Không để mọi giá trị là String |
| Validation | Field bắt buộc có constraint? | Thiếu token/URL làm startup fail |
| URL | Có scheme/host hợp lệ? | Chỉ HTTP/HTTPS và không nhúng credentials |
| Environment | Tên biến có đúng relaxed binding? | APP_INFLUX_* map đúng field |
| Precedence | Đã biết nguồn ghi đè? | Không vô tình kết nối nhầm môi trường |
| Secret | Token có nằm ngoài Git/JAR? | Dùng environment hoặc secret manager |
| Configtree | Mount path và file key đúng? | app.influx.token được bind |
| Permissions | Token chỉ có quyền cần thiết? | Writer/reader không dùng operator token |
| Client bean | Client có được tạo một lần? | Service inject bean dùng chung |
| Lifecycle | Client có destroy method? | Đóng khi context shutdown |
| Rotation | Có kế hoạch thay token? | Restart/recreate client được kiểm soát |
| Diagnostics | Không expose secret? | Không log token/toString |
| Tests | Có test binding và validation? | Test dùng token giả, không ghi production |
| Version | Client family đúng server? | Không dùng v2 factory cho v3 |

## 23. Phạm vi phiên bản và nguyên tắc ghi nhớ

Bài tập trung vào Spring Boot 3.5.x/4.0.x với Jakarta Validation và InfluxDB 2.x Java client. Cấu trúc @ConfigurationProperties, Binder, relaxed binding, configtree và validation là cơ chế của Spring Boot; ví dụ InfluxDBClientFactory là API của Java client 2.x.

Ghi nhớ:

- application.yaml chứa cấu hình thường và placeholder, không chứa token production.
- @ConfigurationProperties gom cấu hình thành object có kiểu.
- @Validated kích hoạt Bean Validation cho properties class.
- APP_INFLUX_TOKEN là tên trực tiếp theo relaxed binding của app.influx.token.
- configtree biến file secret được mount thành property.
- Spring Boot không tự mã hóa property; dùng secret manager phù hợp.
- Thay environment variable không tự thay cấu hình đã bind hoặc client bean đang chạy.
- Client v1, v2 và v3 có namespace và factory khác nhau.

## 24. Tài liệu chính thức để tra cứu

1. [Spring Boot 4.0 — Externalized Configuration](https://docs.spring.io/spring-boot/4.0/reference/features/external-config.html) — property sources, precedence, environment variables, relaxed binding và configtree.
2. [Spring Boot 3.5 — Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html) — cùng cơ chế external configuration cho ứng dụng Boot 3.5.
3. [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties) — @ConfigurationProperties, scanning, relaxed binding và validation.
4. [Spring Boot — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html) — tích hợp Jakarta Bean Validation.
5. [InfluxDB Java client — InfluxDBClientFactory API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClientFactory.html) — factory cho URL, token, organization, bucket và options.
6. [InfluxDB Java client — InfluxDBClientOptions.Builder API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClientOptions.Builder.html) — token authentication, org/bucket và custom OkHttp client.
7. [InfluxDB Java client repository](https://github.com/influxdata/influxdb-client-java) — dependency, Java runtime và ví dụ client 2.x.
8. [Spring Cloud Vault Reference](https://docs.spring.io/spring-cloud-vault/reference/) — tích hợp secret/config data từ HashiCorp Vault.

> **Nguyên tắc triển khai:** khai báo cấu hình InfluxDB thành một properties bean có kiểu, validate trước khi tạo client, nạp token từ environment hoặc secret mount, cấp quyền token tối thiểu và để Spring quản lý vòng đời client. Cùng một artifact có thể chạy ở nhiều môi trường mà không cần đưa credentials vào mã nguồn.
