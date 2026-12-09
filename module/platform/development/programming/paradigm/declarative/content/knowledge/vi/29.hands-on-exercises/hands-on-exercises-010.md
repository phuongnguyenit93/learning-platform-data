# Thiết kế cấu hình có kiểu với mặc định, ghi đè và kiểm tra hợp lệ

Trong một hệ thống khai báo, cấu hình mô tả trạng thái hoặc hành vi mong muốn: cổng mạng, thời gian chờ, số worker, feature flag, danh sách nguồn được phép hoặc giới hạn tài nguyên. Nếu cấu hình chỉ là một tập chuỗi tùy ý, lỗi kiểu và giá trị thường chỉ xuất hiện khi chương trình đã chạy. Một cấu hình có kiểu (typed configuration) biến dữ liệu cấu hình thành một hợp đồng rõ ràng: mỗi trường có kiểu, mặc định, quy tắc ghi đè và điều kiện hợp lệ.

Trong bài thực hành này, bạn sẽ thiết kế bộ phân giải cấu hình cho một dịch vụ báo cáo nhỏ. Bộ phân giải nhận các lớp cấu hình theo thứ tự ưu tiên, hợp nhất chúng thành một cấu hình cuối cùng, chuyển dữ liệu thô thành các kiểu Java và kiểm tra các ràng buộc trước khi ứng dụng khởi động.

Bạn sẽ thực hành các khái niệm cốt lõi của lập trình khai báo: mô tả trạng thái mong muốn, áp dụng quy tắc ưu tiên, giữ semantics nhất quán và để engine kiểm tra hợp đồng trước khi thực thi.

## 1. Mục tiêu và sản phẩm cần hoàn thành

Sau bài thực hành, bạn có thể:

- Thiết kế schema cấu hình có kiểu và giá trị mặc định.
- Xác định thứ tự ưu tiên giữa default, file, environment và command line.
- Hợp nhất object lồng nhau với quy tắc rõ ràng cho map, list, scalar và null.
- Phân biệt trường bị thiếu với trường được đặt thành null.
- Chuyển dữ liệu thô thành Java record, enum và Duration một cách nghiêm ngặt.
- Kiểm tra ràng buộc trên từng trường và giữa nhiều trường.
- Báo tất cả lỗi cấu hình có thể phát hiện trong một lần kiểm tra.
- Truy vết giá trị cuối cùng đến nguồn đã cung cấp nó.
- Viết test cho precedence, merge, type conversion và validation.

*Môi trường gợi ý: Java 17 trở lên. Các ví dụ dùng Java record và thư viện chuẩn; phần đọc YAML/JSON có thể dùng parser mà dự án đang sử dụng.*

Sản phẩm cuối cùng gồm:

1. Một schema cấu hình cho dịch vụ báo cáo.
2. Một resolver áp dụng defaults và các lớp override.
3. Một cấu hình Java bất biến đã được bind và validate.
4. Bộ test xác nhận các quy tắc hợp đồng.
5. Một bản giải thích cho biết mỗi giá trị cuối đến từ nguồn nào.

## 2. Bài toán: cấu hình dịch vụ báo cáo

Dịch vụ cần cấu hình cổng HTTP, timeout, worker và một tính năng preview. Ta muốn người vận hành có thể đặt giá trị mặc định trong ứng dụng, ghi đè bằng file theo môi trường, dùng biến môi trường trong container và dùng command line cho một lần chạy đặc biệt.

Schema nghiệp vụ:

| Đường dẫn | Kiểu | Mặc định | Quy tắc |
| --- | --- | --- | --- |
| server.port | integer | 8080 | Từ 1 đến 65535. |
| server.request-timeout | Duration | PT3S | Lớn hơn 0 và không quá 5 phút. |
| worker.max-concurrency | integer | 8 | Từ 1 đến 128. |
| worker.queue-capacity | integer | 128 | Từ 1 đến 10000. |
| features.preview | boolean | false | Chỉ nhận true/false. |
| features.allowed-origins | list of string | [] | Không có phần tử rỗng hoặc trùng nhau. |

Có thêm một ràng buộc giữa các trường: nếu features.preview là true, danh sách features.allowed-origins phải có ít nhất một phần tử. Điều này giúp tránh bật preview mà không xác định origin được phép.

## 3. Xác định precedence trước khi viết code

Một trường có thể xuất hiện ở nhiều nguồn. Cần quy định thứ tự ưu tiên một lần và áp dụng nhất quán.

Trong bài này, thứ tự từ thấp đến cao là:

~~~text
Built-in defaults
      ↓
Configuration file
      ↓
Environment variables
      ↓
Command-line arguments
~~~

Nguồn nằm dưới cung cấp giá trị nền; nguồn nằm trên chỉ ghi đè những trường mà nó khai báo.

### 3.1. Tạo dữ liệu cho từng nguồn

Default được định nghĩa trong ứng dụng:

~~~yaml
server:
  port: 8080
  request-timeout: PT3S
worker:
  max-concurrency: 8
  queue-capacity: 128
features:
  preview: false
  allowed-origins: []
~~~

File application-prod.yml:

~~~yaml
server:
  port: 9000
worker:
  max-concurrency: 12
features:
  allowed-origins:
    - https://reports.example.test
~~~

Environment variables:

~~~text
APP_SERVER_PORT=9100
APP_FEATURES_PREVIEW=true
~~~

Command line:

~~~text
--server.port=9200
--worker.queue-capacity=256
~~~

### 3.2. Tính kết quả mong đợi bằng tay

Trước khi viết resolver, hãy xác định kết quả cuối:

| Đường dẫn | Default | File | Environment | CLI | Kết quả |
| --- | --- | --- | --- | --- | --- |
| server.port | 8080 | 9000 | 9100 | 9200 | **9200** |
| server.request-timeout | PT3S | — | — | — | **PT3S** |
| worker.max-concurrency | 8 | 12 | — | — | **12** |
| worker.queue-capacity | 128 | — | — | 256 | **256** |
| features.preview | false | — | true | — | **true** |
| features.allowed-origins | [] | [reports origin] | — | — | [reports origin] |

Kết quả này sẽ là oracle cho test precedence.

Đừng để precedence phụ thuộc thứ tự file được load ngẫu nhiên hoặc thứ tự key trong map. Nó là một phần của contract và cần được tài liệu hóa.

## 4. Quy định semantics của merge

“Ghi đè cấu hình” chưa đủ rõ nếu không nói cách xử lý object lồng, list và null.

Trong bài thực hành, dùng các quy tắc sau:

| Giá trị ở lớp trên | Quy tắc |
| --- | --- |
| Scalar (port, preview) | Thay thế giá trị lớp dưới. |
| Map/object (server, worker) | Merge đệ quy theo từng key. |
| List (allowed-origins) | Thay toàn bộ list, không nối tự động. |
| Trường không xuất hiện | Giữ giá trị từ lớp dưới. |
| Trường xuất hiện với null | Coi là giá trị được cung cấp và từ chối nếu trường không nullable. |
| Key không nằm trong schema | Báo lỗi unknown key. |

### 4.1. Vì sao map merge đệ quy?

File chỉ đặt server.port không nên xóa server.request-timeout. Hai trường là hai thuộc tính độc lập của cùng object.

### 4.2. Vì sao list thay thế toàn bộ?

Nếu file khai báo hai origin và environment khai báo một origin, nối list có thể vô tình cho phép origin cũ. Quy tắc replace dễ dự đoán và an toàn hơn cho allowlist. Nếu nghiệp vụ muốn append, hãy định nghĩa một thao tác riêng như allowed-origins-add thay vì ngầm hiểu.

### 4.3. Missing khác với null

- **Missing:** nguồn hiện tại không đưa ra ý kiến; giữ giá trị lớp dưới.
- **Null:** nguồn hiện tại chủ động đưa giá trị null.

Với server.port, null là không hợp lệ. Không tự hiểu null là “dùng default” vì điều đó che lỗi cấu hình. Với trường nullable thực sự, contract có thể định nghĩa null là xóa giá trị, nhưng phải áp dụng rõ ràng theo từng trường.

## 5. Thiết kế kiểu Java bất biến

Dùng record để biểu diễn cấu hình sau khi đã bind và validate. Ứng dụng không nên đọc map thô ở khắp nơi.

~~~java
import java.time.Duration;
import java.util.List;

public record AppConfig(
    ServerConfig server,
    WorkerConfig worker,
    FeatureConfig features
) {}

public record ServerConfig(
    int port,
    Duration requestTimeout
) {}

public record WorkerConfig(
    int maxConcurrency,
    int queueCapacity
) {}

public record FeatureConfig(
    boolean preview,
    List<String> allowedOrigins
) {
    public FeatureConfig {
        allowedOrigins = List.copyOf(allowedOrigins);
    }
}
~~~

Các record này là immutable ở mức tham chiếu và list đã được copy. Không truyền Map<String,Object> thô xuống tầng nghiệp vụ.

### 5.1. Dùng kiểu biểu diễn đúng ý nghĩa

- Port và concurrency là integer.
- Timeout là Duration, không phải chuỗi "3s" rải rác trong code.
- Feature flag là boolean.
- Danh sách origin là List<String>.
- Nếu cấu hình có đơn vị tiền hoặc kích thước, cân nhắc kiểu domain như Money hoặc DataSize thay vì số không đơn vị.

### 5.2. Không dùng chuỗi cho mọi trường

Nếu mọi giá trị đều là String, chương trình có thể vô tình so sánh "100" với "20" theo thứ tự từ điển hoặc dùng timeout theo đơn vị không rõ. Bind sang kiểu cụ thể ngay sau merge để lỗi xuất hiện tại startup.

## 6. Cài đặt merge đệ quy

Giả sử parser YAML/JSON đã chuyển mỗi nguồn thành Map<String, Object>. Resolver chỉ xử lý merge và binding, không phụ thuộc parser cụ thể.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class ConfigMerge {
    private ConfigMerge() {}

    public static Map<String, Object> merge(
        Map<String, Object> lower,
        Map<String, Object> higher
    ) {
        Map<String, Object> result = new LinkedHashMap<>(lower);

        for (var entry : higher.entrySet()) {
            String key = entry.getKey();
            Object lowerValue = result.get(key);
            Object higherValue = entry.getValue();

            if (lowerValue instanceof Map<?, ?> lowerMap
                    && higherValue instanceof Map<?, ?> higherMap) {
                result.put(key, merge(
                    asStringMap(lowerMap),
                    asStringMap(higherMap)
                ));
            } else {
                // Scalar, list hoặc null: lớp cao hơn thay thế lớp thấp hơn.
                result.put(key, higherValue);
            }
        }

        return result;
    }

    private static Map<String, Object> asStringMap(Map<?, ?> source) {
        Map<String, Object> result = new LinkedHashMap<>();
        for (var entry : source.entrySet()) {
            if (!(entry.getKey() instanceof String key)) {
                throw new IllegalArgumentException(
                    "Configuration object keys must be strings"
                );
            }
            result.put(key, entry.getValue());
        }
        return result;
    }
}
~~~

Hàm trên chỉ làm merge. Nó chưa kiểm tra unknown key, kiểu dữ liệu, nullability hoặc giới hạn kích thước; các bước đó phải được thực hiện trước khi cấu hình được sử dụng.

### 6.1. Kiểm tra merge bằng ví dụ nhỏ

Lower layer:

~~~yaml
server:
  port: 8080
  request-timeout: PT3S
~~~

Higher layer:

~~~yaml
server:
  port: 9000
~~~

Kết quả:

~~~yaml
server:
  port: 9000
  request-timeout: PT3S
~~~

Nếu server bị thay nguyên object, timeout mặc định sẽ mất. Test này xác nhận merge đệ quy.

## 7. Chuẩn hóa environment và command line thành cùng một dạng

Sau khi đọc các nguồn, hãy chuẩn hóa chúng về map lồng nhau dùng cùng key schema.

| Nguồn bên ngoài | Đường dẫn chuẩn |
| --- | --- |
| APP_SERVER_PORT | server.port |
| APP_SERVER_REQUEST_TIMEOUT | server.request-timeout |
| APP_WORKER_MAX_CONCURRENCY | worker.max-concurrency |
| APP_FEATURES_PREVIEW | features.preview |
| --server.port=9200 | server.port |

### 7.1. Environment variable cần parser nghiêm ngặt

Environment variable luôn là chuỗi. Chuyển "9100" thành integer và "true" thành boolean theo schema.

Không dùng Boolean.parseBoolean nếu muốn phát hiện giá trị sai, vì hàm này trả false cho mọi chuỗi không phải "true", kể cả "yes" hoặc "tru".

~~~java
static boolean parseBooleanStrict(String raw, String path) {
    if (raw.equalsIgnoreCase("true")) return true;
    if (raw.equalsIgnoreCase("false")) return false;
    throw new IllegalArgumentException(
        path + " must be 'true' or 'false'"
    );
}
~~~

### 7.2. Command line không nên tự đoán kiểu

--worker.max-concurrency=12 có thể được parse thành chuỗi rồi bind theo schema. Nếu người dùng truyền --worker.max-concurrency=fast, resolver cần báo lỗi kiểu integer, không bỏ qua và dùng default.

### 7.3. Unknown environment variable

Không phải mọi biến môi trường của process đều thuộc ứng dụng. Chỉ xét prefix đã định nghĩa, ví dụ APP_. Nhưng nếu một biến có prefix APP_ mà key sau mapping không nằm trong schema, nên báo unknown key để bắt lỗi chính tả.

## 8. Bind map sang kiểu Java một cách nghiêm ngặt

Sau khi merge, chuyển map thô sang AppConfig. Không nên để conversion lỗi xuất hiện muộn ở lúc request đầu tiên.

Các helper có thể được triển khai như sau:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;

static Object required(Map<String, Object> map, String key, String path) {
    if (!map.containsKey(key)) {
        throw new IllegalArgumentException(path + " is required");
    }
    Object value = map.get(key);
    if (value == null) {
        throw new IllegalArgumentException(path + " must not be null");
    }
    return value;
}

static int asInt(Object value, String path) {
    try {
        return new BigDecimal(value.toString()).intValueExact();
    } catch (NumberFormatException | ArithmeticException ex) {
        throw new IllegalArgumentException(
            path + " must be an integer", ex
        );
    }
}

static boolean asBoolean(Object value, String path) {
    if (value instanceof Boolean bool) return bool;
    if (value instanceof String raw) {
        if (raw.equalsIgnoreCase("true")) return true;
        if (raw.equalsIgnoreCase("false")) return false;
    }
    throw new IllegalArgumentException(
        path + " must be true or false"
    );
}

static Duration asDuration(Object value, String path) {
    if (!(value instanceof String raw)) {
        throw new IllegalArgumentException(
            path + " must be an ISO-8601 duration"
        );
    }
    try {
        return Duration.parse(raw);
    } catch (DateTimeParseException ex) {
        throw new IllegalArgumentException(
            path + " has invalid duration: " + raw, ex
        );
    }
}

static List<String> asStringList(Object value, String path) {
    if (!(value instanceof List<?> rawList)) {
        throw new IllegalArgumentException(path + " must be a list");
    }
    for (Object item : rawList) {
        if (!(item instanceof String)) {
            throw new IllegalArgumentException(
                path + " must contain only strings"
            );
        }
    }
    return rawList.stream().map(String.class::cast).toList();
}
~~~

Ví dụ này minh họa conversion nghiêm ngặt. Trong ứng dụng thật, hãy dùng exception/domain error riêng để giữ path, source và error code thay vì chỉ ghép message.

### 8.1. Tạo AppConfig

Sau khi lấy các object con từ map, tạo record:

~~~java
AppConfig config = new AppConfig(
    new ServerConfig(
        asInt(required(server, "port", "server.port"), "server.port"),
        asDuration(
            required(server, "request-timeout", "server.request-timeout"),
            "server.request-timeout"
        )
    ),
    new WorkerConfig(
        asInt(required(worker, "max-concurrency", "worker.max-concurrency"),
              "worker.max-concurrency"),
        asInt(required(worker, "queue-capacity", "worker.queue-capacity"),
              "worker.queue-capacity")
    ),
    new FeatureConfig(
        asBoolean(required(features, "preview", "features.preview"),
                  "features.preview"),
        asStringList(
            required(features, "allowed-origins", "features.allowed-origins"),
            "features.allowed-origins"
        )
    )
);
~~~

Ở đây server, worker và features là các map con đã được kiểm tra kiểu object. Nếu thiếu một map hoặc map bị null, binder cần báo lỗi đường dẫn tương ứng.

## 9. Kiểm tra hợp lệ sau khi bind

Binding kiểm tra kiểu. Validation kiểm tra giá trị có hợp lệ trong miền nghiệp vụ hay không.

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;

static List<String> validate(AppConfig config) {
    List<String> errors = new ArrayList<>();

    int port = config.server().port();
    if (port < 1 || port > 65535) {
        errors.add("server.port must be between 1 and 65535");
    }

    Duration timeout = config.server().requestTimeout();
    if (timeout.isZero() || timeout.isNegative()
            || timeout.compareTo(Duration.ofMinutes(5)) > 0) {
        errors.add(
            "server.request-timeout must be greater than 0 and at most 5 minutes"
        );
    }

    int concurrency = config.worker().maxConcurrency();
    if (concurrency < 1 || concurrency > 128) {
        errors.add("worker.max-concurrency must be between 1 and 128");
    }

    int queueCapacity = config.worker().queueCapacity();
    if (queueCapacity < 1 || queueCapacity > 10000) {
        errors.add("worker.queue-capacity must be between 1 and 10000");
    }

    List<String> origins = config.features().allowedOrigins();
    if (origins.stream().anyMatch(String::isBlank)) {
        errors.add("features.allowed-origins must not contain blank values");
    }
    if (new HashSet<>(origins).size() != origins.size()) {
        errors.add("features.allowed-origins must not contain duplicates");
    }
    if (config.features().preview() && origins.isEmpty()) {
        errors.add(
            "features.allowed-origins is required when features.preview is true"
        );
    }

    return List.copyOf(errors);
}
~~~

### 9.1. Vì sao validate sau binding?

Sau binding, code làm việc với int, Duration và List<String> thay vì liên tục kiểm tra Object. Điều này tách hai câu hỏi:

- Dữ liệu có đúng kiểu không?
- Giá trị đúng kiểu đó có hợp lệ theo nghiệp vụ không?

Ví dụ "70000" có thể bind thành integer nhưng không hợp lệ vì port vượt giới hạn.

### 9.2. Báo nhiều lỗi trong một lần chạy

Validation nên thu thập nhiều lỗi độc lập rồi trả cùng lúc. Người vận hành có thể sửa tất cả thay vì khởi động lại nhiều lần cho từng lỗi.

Nếu một trường không bind được, binder có thể tiếp tục kiểm tra các trường khác và gom lỗi. Không tạo AppConfig hoàn chỉnh nếu có lỗi kiểu; kết quả cuối phải là cấu hình hợp lệ hoặc một danh sách diagnostics.

### 9.3. Cross-field validation

Quy tắc preview = true yêu cầu ít nhất một origin là ví dụ của validation liên trường. Các quy tắc này thường không thể biểu diễn chỉ bằng type của một field.

Trong hệ thống lớn, nên nhóm validation theo domain để dễ test và giải thích.

## 10. Unknown key và typo detection

Giả sử file có:

~~~yaml
server:
  prot: 9000
~~~

Nếu resolver bỏ qua key không biết, ứng dụng có thể chạy với port mặc định 8080 dù người vận hành nghĩ đã đổi sang 9000.

Chính sách nên là reject unknown key trong namespace thuộc ứng dụng, với diagnostic gợi ý tên gần đúng:

~~~text
CONFIG_UNKNOWN_KEY
path: server.prot
message: Unknown configuration key 'server.prot'. Did you mean 'server.port'?
source: application-prod.yml:2
~~~

Nếu cần forward compatibility cho extension, hãy dành namespace rõ ràng như extensions.* và xác định ai sở hữu nó. Đừng âm thầm chấp nhận mọi key.

## 11. Truy vết nguồn của từng giá trị

Sau khi merge, người vận hành thường hỏi vì sao server.port là 9200. Vì vậy resolver nên lưu provenance bên cạnh giá trị.

Một mô hình:

~~~java
public record ConfigValue<T>(T value, String source, String location) {}
~~~

Ví dụ explanation:

| Đường dẫn | Giá trị cuối | Nguồn thắng |
| --- | --- | --- |
| server.port | 9200 | CLI --server.port=9200 |
| server.request-timeout | PT3S | Built-in default |
| worker.max-concurrency | 12 | application-prod.yml |
| worker.queue-capacity | 256 | CLI --worker.queue-capacity=256 |
| features.preview | true | APP_FEATURES_PREVIEW |
| features.allowed-origins | [reports origin] | application-prod.yml |

Provenance rất hữu ích khi điều tra cấu hình bị ghi đè. Không log giá trị secret; chỉ log source reference hoặc trạng thái đã được thiết lập.

### 11.1. Provenance phải theo từng field

Nếu file override server.port, trường server.request-timeout vẫn đến từ default. Không gán nguồn của cả object server thành file vì điều đó gây hiểu nhầm.

### 11.2. Giữ cả giá trị gốc và giá trị đã parse khi cần

Với environment variable, có thể giữ source key và raw value đã redact cùng typed value. Điều này giúp giải thích lỗi conversion mà không tiết lộ secret.

## 12. Resolver hoàn chỉnh theo pipeline

Kết hợp các bước thành một pipeline xác định:

~~~mermaid
flowchart TD
    A[Built-in defaults] --> F[Deep merge]
    B[Configuration file] --> F
    C[Environment variables] --> D[Normalize keys and values]
    D --> F
    E[CLI arguments] --> G[Normalize keys and values]
    G --> F
    F --> H[Reject unknown keys]
    H --> I[Bind to typed records]
    I --> J[Field and cross-field validation]
    J --> K{No errors?}
    K -->|Yes| L[Immutable AppConfig + provenance]
    K -->|No| M[Diagnostics; startup rejected]
~~~

Thứ tự xử lý đề xuất:

1. Nạp defaults.
2. Parse file và chuẩn hóa key.
3. Đọc environment theo prefix và map sang key chuẩn.
4. Parse CLI thành key/value theo schema.
5. Deep merge theo precedence.
6. Kiểm tra unknown key và nullability.
7. Bind sang kiểu Java.
8. Validate field và cross-field.
9. Trả cấu hình immutable cùng provenance, hoặc trả toàn bộ lỗi.

Không khởi động server hoặc tạo worker trước khi bước validation thành công.

## 13. Viết test cho resolver

Test là nơi khóa semantics của configuration contract. Các trường hợp tối thiểu:

| Test | Input | Kết quả mong đợi |
| --- | --- | --- |
| Default only | Không có override | Dùng toàn bộ default. |
| File override | File đặt port 9000 | Port là 9000. |
| Environment override | Env đặt port 9100 | Env thắng file. |
| CLI override | CLI đặt port 9200 | CLI thắng mọi nguồn thấp hơn. |
| Nested map merge | File chỉ đặt port | Timeout mặc định vẫn còn. |
| List replace | Lớp trên khai báo một origin | List cuối chỉ có origin đó. |
| Missing field | Lớp trên bỏ qua timeout | Giữ giá trị lớp dưới. |
| Explicit null | server.port: null | Lỗi nullability. |
| Wrong type | preview: yes | Lỗi boolean, không đổi thành false. |
| Unknown key | server.prot | Lỗi unknown key. |
| Range violation | Port 70000 | Lỗi validation. |
| Cross-field violation | Preview true, origins rỗng | Lỗi validation liên trường. |
| Provenance | CLI đặt port | Nguồn port là CLI. |

### 13.1. Ví dụ JUnit 5 cho precedence

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ConfigMergeTest {
    @Test
    void higherLayerWinsForScalar() {
        var defaults = Map.<String, Object>of(
            "server", Map.of("port", 8080, "request-timeout", "PT3S")
        );
        var cli = Map.<String, Object>of(
            "server", Map.of("port", 9200)
        );

        var merged = ConfigMerge.merge(defaults, cli);
        var server = (Map<?, ?>) merged.get("server");

        assertEquals(9200, server.get("port"));
        assertEquals("PT3S", server.get("request-timeout"));
    }
}
~~~

### 13.2. Test list replacement

~~~java
@Test
void higherLayerReplacesList() {
    var lower = Map.<String, Object>of(
        "features", Map.of("allowed-origins", List.of("https://a.test"))
    );
    var higher = Map.<String, Object>of(
        "features", Map.of("allowed-origins", List.of("https://b.test"))
    );

    var merged = ConfigMerge.merge(lower, higher);
    var features = (Map<?, ?>) merged.get("features");

    assertEquals(List.of("https://b.test"), features.get("allowed-origins"));
}
~~~

### 13.3. Test validation liên trường

~~~java
@Test
void previewRequiresAnAllowedOrigin() {
    var config = new AppConfig(
        new ServerConfig(8080, Duration.ofSeconds(3)),
        new WorkerConfig(8, 128),
        new FeatureConfig(true, List.of())
    );

    assertTrue(validate(config).contains(
        "features.allowed-origins is required when features.preview is true"
    ));
}
~~~

Test này kiểm tra quy tắc nghiệp vụ, không cần khởi động toàn bộ service.

## 14. Thực hành theo từng chặng

Hãy thực hiện theo thứ tự và giữ mỗi thay đổi nhỏ để dễ xác định lỗi.

### Chặng A — Định nghĩa schema và defaults

1. Tạo các record AppConfig, ServerConfig, WorkerConfig, FeatureConfig.
2. Khai báo default map theo bảng ở mục 2.
3. Viết test xác nhận default-only tạo ra cấu hình hợp lệ.

**Điều kiện hoàn thành:** code nghiệp vụ chỉ nhận typed config, không đọc raw map.

### Chặng B — Merge các nguồn

1. Implement deep merge cho map.
2. Xác nhận scalar được thay thế.
3. Xác nhận list được thay thế toàn bộ.
4. Xác nhận missing giữ giá trị lớp dưới.
5. Xác nhận null được giữ như một giá trị riêng để binder có thể từ chối.
6. Ghép file, environment và CLI đúng precedence.

**Điều kiện hoàn thành:** ví dụ ở mục 3 cho ra chính xác port 9200, concurrency 12, queue 256 và preview true.

### Chặng C — Bind và validate

1. Viết strict parser cho integer, boolean, Duration và list string.
2. Kiểm tra required field và null.
3. Từ chối unknown key.
4. Validate range và cross-field.
5. Gom nhiều diagnostics độc lập trong một lần chạy.

**Điều kiện hoàn thành:** cấu hình sai không thể tạo AppConfig được đưa vào service.

### Chặng D — Provenance và diagnostics

1. Theo dõi nguồn của từng key trong lúc merge.
2. Lưu file/line hoặc tên environment variable/CLI argument nếu có.
3. Khi bind hoặc validate lỗi, báo path và source.
4. Không ghi secret hoặc raw value nhạy cảm vào log.

**Điều kiện hoàn thành:** có thể trả lời vì sao server.port có giá trị cuối và nguồn nào đã thắng.

### Chặng E — Hoàn thiện test

1. Viết test precedence cho cả bốn nguồn.
2. Viết test map merge và list replacement.
3. Viết test missing/null/unknown key.
4. Viết test sai kiểu và sai range.
5. Viết test cross-field và provenance.
6. Viết test nhiều lỗi cùng lúc.

**Điều kiện hoàn thành:** test khóa được contract, không phụ thuộc thứ tự ngẫu nhiên của map hoặc environment máy phát triển.

## 15. Kết quả mong đợi của ví dụ chính

Với default, file, environment và CLI ở mục 3, cấu hình typed cuối cùng tương đương:

~~~java
new AppConfig(
    new ServerConfig(9200, Duration.ofSeconds(3)),
    new WorkerConfig(12, 256),
    new FeatureConfig(
        true,
        List.of("https://reports.example.test")
    )
);
~~~

Validation phải thành công vì:

- Port 9200 nằm trong khoảng hợp lệ.
- Timeout 3 giây lớn hơn 0 và nhỏ hơn 5 phút.
- Concurrency 12 nằm trong khoảng 1–128.
- Queue capacity 256 nằm trong khoảng 1–10000.
- Preview được bật và có một allowed origin.
- Origin không rỗng và không trùng lặp.

Provenance phải chỉ ra:

- server.port đến từ CLI.
- server.request-timeout đến từ default.
- worker.max-concurrency đến từ file.
- worker.queue-capacity đến từ CLI.
- features.preview đến từ environment.
- features.allowed-origins đến từ file.

## 16. Các tình huống lỗi để tự kiểm tra

Thử từng cấu hình sau và ghi lại diagnostic mong đợi.

### Trường hợp 1: Sai chính tả

~~~yaml
server:
  prot: 9000
~~~

Mong đợi: CONFIG_UNKNOWN_KEY, chỉ ra server.prot và gợi ý server.port.

### Trường hợp 2: Sai kiểu

~~~yaml
worker:
  max-concurrency: many
~~~

Mong đợi: lỗi type binding tại worker.max-concurrency, kèm nguồn file.

### Trường hợp 3: Giá trị ngoài miền

~~~yaml
server:
  port: 70000
~~~

Mong đợi: binding thành integer thành công, sau đó validation báo port vượt giới hạn.

### Trường hợp 4: Null tường minh

~~~yaml
server:
  port: null
~~~

Mong đợi: lỗi nullability; không fallback âm thầm về 8080.

### Trường hợp 5: Cross-field không hợp lệ

~~~yaml
features:
  preview: true
  allowed-origins: []
~~~

Mong đợi: lỗi features.allowed-origins vì preview yêu cầu ít nhất một origin.

### Trường hợp 6: CLI ghi đè file và environment

~~~text
file: server.port = 9000
env:  APP_SERVER_PORT = 9100
cli:  --server.port=9200
~~~

Mong đợi: port cuối là 9200 và provenance chỉ ra CLI.

## 17. Các câu hỏi mở rộng

Sau khi hoàn thành phiên bản cơ bản, hãy cân nhắc:

1. Nếu cấu hình thay đổi khi service đang chạy, phần nào có thể reload an toàn?
2. Nếu request-timeout đổi từ 3 giây sang 1 giây, request đang chạy có bị ảnh hưởng không?
3. Có cần phân biệt cấu hình bí mật và cấu hình thường không?
4. Làm sao hỗ trợ secret reference mà không đưa secret vào file hoặc log?
5. Nếu có profile dev, test, prod, thứ tự áp dụng profile nằm ở đâu?
6. Nếu một trường bị deprecated, resolver cảnh báo hay từ chối ở version nào?
7. Nếu schema config thay đổi, làm sao phát hiện file cũ không còn tương thích?
8. Làm sao bảo đảm hai instance cùng nhận một cấu hình đã resolve trong một lần deploy?

### 17.1. Reload cấu hình

Reload cần có semantics riêng. Có thể phân loại field:

- **Startup-only:** chỉ áp dụng khi khởi động, như port listener hoặc thread pool đã tạo.
- **Reloadable:** có thể đổi an toàn, như feature flag hoặc log level.
- **Requires-drain/restart:** cần dừng request hoặc worker trước khi áp dụng.

Hãy validate toàn bộ cấu hình mới trước, sau đó thay snapshot cấu hình nguyên tử. Không cập nhật từng field rời rạc nếu request có thể quan sát trạng thái nửa cũ nửa mới.

### 17.2. Secret reference

Thay vì ghi password trực tiếp:

~~~yaml
database:
  password: plain-text-secret
~~~

có thể khai báo tham chiếu:

~~~yaml
database:
  password-ref: secret://reporting/database-password
~~~

Resolver cần kiểm tra quyền đọc secret, không in giá trị ra diagnostics và xác định behavior khi secret provider không khả dụng.

## 18. Checklist đánh giá thiết kế

| Câu hỏi | Đạt khi |
| --- | --- |
| Mỗi field có type rõ ràng? | Không dùng chuỗi tùy ý trong domain config. |
| Có default xác định? | Cùng schema và input cho cùng kết quả. |
| Precedence có tài liệu? | CLI > environment > file > default trong bài này. |
| Map/list/null có semantics? | Merge không phụ thuộc implementation ngầm. |
| Unknown key được xử lý? | Typo không bị bỏ qua. |
| Binding nghiêm ngặt? | Không coercion tùy tiện. |
| Validation đầy đủ? | Có range và cross-field constraints. |
| Diagnostics có nguồn? | Biết field và lớp cấu hình gây lỗi/ghi đè. |
| Config immutable? | Domain không thể sửa cấu hình sau resolve. |
| Có test contract? | Có precedence, merge, type, validation và provenance tests. |
| Secret an toàn? | Không lộ trong log hoặc explanation. |

## 19. Liên hệ với lập trình khai báo

Cấu hình có kiểu là một đặc tả khai báo: người dùng nêu giá trị mong muốn và các ràng buộc; resolver kết hợp các nguồn, binder tạo cấu trúc có kiểu, validator xác nhận hợp đồng trước khi hệ thống hành động.

Thiết kế tốt tách rõ:

- **Declaration:** giá trị được khai báo ở từng nguồn.
- **Resolution:** quy tắc precedence và merge tạo một cấu hình duy nhất.
- **Binding:** chuyển dữ liệu thô sang kiểu domain.
- **Validation:** kiểm tra điều kiện từng trường và giữa các trường.
- **Application:** hệ thống sử dụng một snapshot cấu hình đã hợp lệ.

Khi các bước này có semantics rõ và test được, cấu hình trở thành đầu vào có thể kiểm chứng thay vì một tập biến môi trường khó dự đoán.

## Kết luận

Hãy định nghĩa schema, defaults, precedence và merge semantics trước khi viết resolver. Hợp nhất map đệ quy, thay list toàn bộ theo contract đã chọn, phân biệt missing với null, bind kiểu nghiêm ngặt và validate cả ràng buộc liên trường. Ghi provenance theo từng field để giải thích nguồn của giá trị cuối, đồng thời từ chối unknown key và bảo vệ secret.

Bộ test cần chứng minh cấu hình cuối xác định, đúng kiểu, hợp lệ và có thể giải thích. Khi ứng dụng chỉ nhận một cấu hình immutable đã qua validation, lỗi cấu hình được phát hiện sớm và hành vi mong muốn trở nên rõ ràng giữa môi trường phát triển, kiểm thử và production.
