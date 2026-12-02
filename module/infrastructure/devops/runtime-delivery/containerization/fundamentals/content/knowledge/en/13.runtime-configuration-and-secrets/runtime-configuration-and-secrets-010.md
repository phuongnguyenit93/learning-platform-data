# Cấu hình runtime và quản lý thông tin nhạy cảm

## Xác minh cấu hình bắt buộc khi khởi động mà không ghi secret vào log

Ứng dụng chạy trong container thường nhận cấu hình từ biến môi trường, file được mount, secret manager hoặc hệ thống điều phối. Trước khi nhận traffic, ứng dụng cần xác minh các giá trị bắt buộc đã có, đúng định dạng và có thể sử dụng. Nếu thiếu endpoint, port sai, file secret không đọc được hoặc credential không hợp lệ, ứng dụng nên dừng khởi động với thông báo đủ rõ để vận hành xử lý.

Việc xác minh phải bảo vệ giá trị nhạy cảm. Log cần cho biết **khóa cấu hình nào** có vấn đề và **loại lỗi gì**, nhưng không ghi password, token, private key, connection string có credential hoặc nội dung file secret. Không in toàn bộ environment, object cấu hình hay exception có thể chứa giá trị đầu vào.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Xác minh cấu hình lúc khởi động kết nối trực tiếp với cách container nhận environment, mount secret, báo trạng thái readiness và được restart khi tiến trình thoát.

### 1. Vì sao cần xác minh cấu hình trước khi phục vụ?

Ứng dụng có thể khởi chạy tiến trình thành công nhưng vẫn không thể làm việc nếu thiếu cấu hình. Ví dụ:

- API không có `DATABASE_HOST` hoặc `DATABASE_URL` nên không thể kết nối database.
- Worker không có queue endpoint hoặc tên queue cần xử lý.
- Dịch vụ thanh toán thiếu API token hoặc token file không được mount.
- Server nhận `PORT=abc` hoặc port nằm ngoài phạm vi hợp lệ.
- TLS client không tìm thấy certificate/key cần thiết.
- Hai tùy chọn cấu hình mâu thuẫn, chẳng hạn bật TLS nhưng thiếu đường dẫn certificate.

Nếu ứng dụng tiếp tục chạy và chỉ phát hiện lỗi khi nhận request đầu tiên, hệ thống có thể đưa một instance không hoạt động vào load balancer, gây lỗi từng phần và làm chậm quá trình chẩn đoán. Kiểm tra sớm giúp fail fast: phát hiện cấu hình sai trong startup, trả exit code khác `0` và để hệ thống triển khai đánh dấu instance không sẵn sàng.

Không phải mọi lỗi đều nên làm tiến trình thoát ngay. Cấu hình tĩnh bị thiếu hoặc sai thường là lỗi cần sửa trước khi chạy. Một dependency tạm thời không phản hồi có thể cần retry có giới hạn hoặc để readiness chưa đạt, tùy kiến trúc. Phải phân biệt lỗi cấu hình không thể tự khắc phục với sự cố phụ thuộc có thể hồi phục.

### 2. Phân loại cấu hình trước khi kiểm tra

Không phải mọi biến đều có cùng mức độ bắt buộc hoặc độ nhạy cảm. Nên lập schema cấu hình rõ ràng:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Bắt buộc, không nhạy cảm | `APP_ENV`, `DATABASE_HOST`, `HTTP_PORT` | Kiểm tra tồn tại, không rỗng, đúng định dạng và phạm vi |
| Bắt buộc, nhạy cảm | `PAYMENT_API_TOKEN`, `DB_PASSWORD`, private key | Kiểm tra nguồn cung cấp, khả năng đọc và định dạng; không ghi giá trị ra log |
| Tùy chọn có mặc định | `LOG_LEVEL`, `HTTP_PORT` nếu có default hợp lệ | Áp dụng default có chủ đích, ghi rõ trong tài liệu |
| Tùy chọn theo tính năng | `SMTP_HOST` khi email được bật | Chỉ bắt buộc khi feature tương ứng được bật |
| Cấu hình liên kết | `TLS_ENABLED` và certificate path | Kiểm tra điều kiện giữa nhiều trường |

Nên phân biệt “không được khai báo”, “chuỗi rỗng”, “chỉ có khoảng trắng”, “sai định dạng” và “không thể truy cập nguồn”. Các trạng thái này có cách khắc phục khác nhau.

### 3. Quy trình xác minh cấu hình lúc khởi động

Một quy trình thực tế có thể chia thành các bước:

1. **Nạp cấu hình:** đọc defaults, environment, file mount hoặc secret provider theo thứ tự ưu tiên đã định nghĩa.
2. **Kiểm tra trường bắt buộc:** xác định key thiếu, null, rỗng hoặc chỉ có khoảng trắng.
3. **Chuẩn hóa có kiểm soát:** xử lý khoảng trắng hoặc chữ hoa/thường chỉ với trường mà schema cho phép; không tự ý biến đổi secret.
4. **Phân tích kiểu dữ liệu:** parse port, boolean, duration, URI, enum và số lượng theo kiểu cụ thể.
5. **Kiểm tra ràng buộc:** xác minh range, format, allowlist và quan hệ giữa các trường.
6. **Kiểm tra secret source:** file tồn tại, đọc được, không rỗng; secret provider trả về dữ liệu theo hợp đồng.
7. **Kiểm tra dependency cần thiết:** nếu yêu cầu startup phải xác minh kết nối hoặc credential, thực hiện handshake tối thiểu với timeout và log đã làm sạch.
8. **Công bố trạng thái:** chỉ đánh dấu ứng dụng sẵn sàng khi các kiểm tra bắt buộc đã hoàn tất.

```mermaid
flowchart TD
    A[Container bắt đầu] --> B[Nạp cấu hình và secret source]
    B --> C{Đủ trường bắt buộc?}
    C -->|Không| X[Log key + loại lỗi, không có giá trị]
    X --> E[Thoát với mã lỗi]
    C -->|Có| D[Parse kiểu và kiểm tra ràng buộc]
    D --> F{Cấu hình hợp lệ?}
    F -->|Không| X
    F -->|Có| G[Kiểm tra secret/dependency cần thiết]
    G --> H{Kiểm tra thành công?}
    H -->|Lỗi cấu hình/credential| X
    H -->|Dependency tạm thời lỗi| R[Retry có giới hạn hoặc chưa Ready]
    R --> G
    H -->|Có| I[Khởi tạo listener và đánh dấu Ready]
```

Việc xác minh nên diễn ra trước khi ứng dụng nhận traffic. Với web server, đặt kiểm tra trong giai đoạn khởi tạo application context hoặc trước khi bật listener. Nếu dùng framework có lifecycle riêng, xác định rõ thời điểm validation chạy; một callback sau khi server đã nhận request là quá muộn cho cấu hình bắt buộc.

### 4. Fail fast nhưng thông báo phải an toàn

Khi cấu hình không hợp lệ, thông báo nên chỉ rõ key và nguyên nhân ở mức cần thiết:

```text
startup configuration validation failed
property=PAYMENT_API_TOKEN
reason=required value is missing
```

Hoặc:

```text
startup configuration validation failed
property=HTTP_PORT
reason=must be an integer between 1 and 65535
```

Không ghi nội dung như:

```text
PAYMENT_API_TOKEN=sk_live_...
Database connection failed for jdbc:postgresql://user:password@db/ledger
Invalid secret value: <entire token>
```

Một lỗi tốt cho biết cần sửa biến nào, ở nguồn cấu hình nào và vì sao kiểm tra thất bại, nhưng không phản chiếu dữ liệu đầu vào. Dùng error code ổn định như `CONFIG_REQUIRED_MISSING`, `CONFIG_FORMAT_INVALID`, `SECRET_FILE_UNREADABLE` giúp dashboard và alert phân loại sự cố mà không cần giá trị secret.

Nếu ứng dụng ném exception từ thư viện parser hoặc client, hãy xem xét nội dung exception trước khi log. Một số exception có thể chứa URI, header, payload hoặc giá trị bị từ chối. Chỉ log thông tin đã làm sạch; không tự động ghi toàn bộ exception/cause nếu chưa biết nó có chứa secret hay không.

### 5. Kiểm tra biến bắt buộc trong shell entrypoint

Một entrypoint script có thể kiểm tra các biến cần thiết trước khi chạy tiến trình chính. Ví dụ:

```sh
#!/bin/sh
set -eu

fail() {
  printf '%s\n' "startup configuration error: $1" >&2
  exit 78
}

# Chỉ kiểm tra trạng thái, không in giá trị biến.
case "${APP_ENV:-}" in
  *[![:space:]]*) ;;
  *) fail "APP_ENV is required" ;;
esac

case "${DATABASE_HOST:-}" in
  *[![:space:]]*) ;;
  *) fail "DATABASE_HOST is required" ;;
esac

case "${PAYMENT_TOKEN_FILE:-}" in
  *[![:space:]]*) ;;
  *) fail "PAYMENT_TOKEN_FILE is required" ;;
esac

if [ ! -r "$PAYMENT_TOKEN_FILE" ]; then
  fail "payment token file is not readable"
fi

if [ ! -s "$PAYMENT_TOKEN_FILE" ]; then
  fail "payment token file is empty"
fi

HTTP_PORT=${HTTP_PORT:-8080}
case "$HTTP_PORT" in
  ''|*[!0-9]*) fail "HTTP_PORT must contain digits only" ;;
esac

if [ "$HTTP_PORT" -lt 1 ] || [ "$HTTP_PORT" -gt 65535 ]; then
  fail "HTTP_PORT must be between 1 and 65535"
fi

exec /app/server
```

Script kiểm tra sự hiện diện và khả năng đọc của file secret, nhưng không dùng `cat`, `echo` hoặc `set -x` để in nội dung. Ứng dụng vẫn cần đọc và xác minh định dạng secret theo giao thức tương ứng. Với port, kiểm tra số và giới hạn hợp lệ trước khi khởi chạy server.

`exec` thay thế shell bằng tiến trình ứng dụng để tiến trình chính nhận tín hiệu từ runtime tốt hơn. `set -x` không nên bật trong entrypoint production vì shell có thể ghi lại các lệnh đã mở rộng, bao gồm giá trị secret được truyền qua tham số.

Không nên dùng cách kiểm tra shell làm nơi duy nhất xác minh toàn bộ cấu hình. Validation ngữ nghĩa như URI, certificate, credential và quan hệ giữa các trường thường nên nằm trong ứng dụng vì ứng dụng hiểu chính xác schema của mình.

### 6. Ví dụ xác minh cấu hình trong Spring Boot

Với Spring Boot, có thể tạo một bean eager để kiểm tra cấu hình khi application context khởi tạo. Ví dụ dưới đây đọc các property cần thiết, xác minh URI và port, đồng thời chỉ phát sinh thông báo chứa tên property và loại lỗi:

```java
import java.net.URI;
import java.util.Set;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public final class StartupConfigurationValidator {
    private static final Set<String> DATABASE_SCHEMES =
            Set.of("postgres", "postgresql");

    public StartupConfigurationValidator(Environment environment) {
        String databaseUrl = required(environment, "APP_DATABASE_URL");
        validateDatabaseUrl(databaseUrl);

        // Chỉ xác minh có giá trị; không đưa token vào message hoặc log.
        required(environment, "PAYMENT_API_TOKEN");

        String rawPort = environment.getProperty("SERVER_PORT", "8080");
        validatePort(rawPort);
    }

    private static String required(Environment environment, String key) {
        String value = environment.getProperty(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Invalid startup configuration: " + key + " is required");
        }
        return value;
    }

    private static void validateDatabaseUrl(String value) {
        try {
            URI uri = URI.create(value);
            if (!DATABASE_SCHEMES.contains(uri.getScheme()) || uri.getHost() == null) {
                throw new IllegalStateException(
                        "Invalid startup configuration: APP_DATABASE_URL has invalid format");
            }
        } catch (IllegalArgumentException ex) {
            // Không nối ex.getMessage() hoặc value vào lỗi vì chúng có thể chứa URL.
            throw new IllegalStateException(
                    "Invalid startup configuration: APP_DATABASE_URL has invalid format");
        }
    }

    private static void validatePort(String rawPort) {
        final int port;
        try {
            port = Integer.parseInt(rawPort);
        } catch (NumberFormatException ex) {
            throw new IllegalStateException(
                    "Invalid startup configuration: SERVER_PORT must be an integer");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalStateException(
                    "Invalid startup configuration: SERVER_PORT is out of range");
        }
    }
}
```

Bean này được khởi tạo trong quá trình tạo application context; nếu cấu hình sai, ứng dụng không hoàn tất startup bình thường. Cần bảo đảm bean không bị cấu hình lazy nếu mục tiêu là kiểm tra ngay lúc khởi động.

Ví dụ chỉ minh họa kiểm tra presence và định dạng cơ bản. `APP_DATABASE_URL` có thể chứa userinfo nếu thiết kế cho phép; trong hệ thống thực tế nên cân nhắc tách host/database name khỏi username/password và lấy credential từ secret provider. Không log giá trị `databaseUrl`, không dùng `toString()` của object cấu hình có chứa secret và không nối giá trị vào exception.

Nếu dùng `@ConfigurationProperties` cùng Bean Validation, các thông báo lỗi mặc định của framework có thể hiển thị tên field, rejected value hoặc thông tin binding tùy phiên bản và loại lỗi. Với property nhạy cảm, cần kiểm tra output thực tế, tùy chỉnh message/handler để loại bỏ rejected value và bảo đảm logger không ghi giá trị đầu vào.

### 7. Xác minh secret file thay vì in secret

Trong container, secret thường được mount thành file. Ứng dụng có thể nhận đường dẫn qua biến không nhạy cảm, ví dụ `PAYMENT_TOKEN_FILE=/run/secrets/payment_token`, rồi đọc nội dung file.

Quy trình an toàn:

1. Kiểm tra biến chứa đường dẫn secret file đã được cấu hình.
2. Kiểm tra file tồn tại và tiến trình có quyền đọc.
3. Kiểm tra file không rỗng.
4. Đọc secret vào bộ nhớ theo API phù hợp và kiểm tra định dạng cần thiết.
5. Không ghi nội dung, một phần nội dung hoặc giá trị đã encode ra log.
6. Không đưa secret vào `toString()`, exception message, metric label hoặc trace attribute.

Ví dụ Java đọc file secret:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class SecretFileReader {
    static String readRequiredSecret(Path path, String propertyName) {
        if (!Files.isRegularFile(path) || !Files.isReadable(path)) {
            throw new IllegalStateException(
                    propertyName + " must point to a readable secret file");
        }

        try {
            String value = Files.readString(path);
            if (value.isBlank()) {
                throw new IllegalStateException(propertyName + " secret file is empty");
            }
            return value;
        } catch (IOException ex) {
            // Không đưa path có thông tin nhạy cảm hoặc exception message vào log.
            throw new IllegalStateException(propertyName + " secret file cannot be read");
        }
    }
}
```

Ví dụ giữ lại newline cuối file nếu secret source tạo file có newline. Với token hoặc password, cần thống nhất định dạng file và cách loại bỏ newline theo hợp đồng của secret provider; không gọi `trim()` một cách tùy tiện nếu khoảng trắng có thể là một phần hợp lệ của secret.

Trong Java, `String` là immutable nên không thể bảo đảm xóa nội dung khỏi bộ nhớ ngay sau khi sử dụng. Nếu yêu cầu bảo mật cao, hạn chế số bản sao, phạm vi và thời gian sống của secret; dùng API hỗ trợ buffer có thể ghi đè khi phù hợp, đồng thời hiểu rằng garbage collector và runtime vẫn ảnh hưởng tới khả năng xóa vật lý.

### 8. Kiểm tra credential có thực sự hợp lệ

Secret có mặt và không rỗng chưa chứng minh credential hợp lệ. Có thể chia validation thành hai cấp:

- **Local validation:** kiểm tra secret source đọc được, nội dung không rỗng, định dạng đúng theo hợp đồng, certificate parse được hoặc private key khớp certificate.
- **Remote validation:** thực hiện một request xác thực tối thiểu tới dịch vụ đích để xác nhận credential được chấp nhận và có scope cần thiết.

Remote validation cần timeout, giới hạn retry và phân loại lỗi. HTTP `401`/`403` có thể chỉ ra credential sai hoặc thiếu quyền; timeout/DNS/connect refused có thể là lỗi mạng tạm thời. Không log Authorization header, cookie, request body nhạy cảm, URL query chứa token hoặc response body có thông tin bí mật.

Ví dụ log an toàn:

```text
event=dependency_credential_check_failed
dependency=payments-provider
property=PAYMENT_API_TOKEN
reason=authentication_rejected
```

Không log request headers hoặc toàn bộ client request/response khi bật wire logging trong production. Nếu SDK có debug mode ghi header, phải tắt hoặc cấu hình redaction trước khi khởi động ứng dụng.

Nếu dịch vụ bên ngoài đang tạm thời không khả dụng, quyết định giữa fail startup và retry có giới hạn dựa trên yêu cầu vận hành. Không nên tạo vòng lặp retry vô hạn, không backoff hoặc không có cảnh báo vì sẽ gây khó phát hiện lỗi cấu hình dai dẳng.

### 9. Phân biệt cấu hình bắt buộc với cấu hình tùy chọn

Không nên yêu cầu mọi biến môi trường phải có mặt. Một trường chỉ nên bắt buộc khi tính năng hoặc chế độ đang chạy thực sự cần nó.

Ví dụ:

| Điều kiện | Trường bắt buộc | Trường không cần |
|---|---|---|
| `EMAIL_ENABLED=true` | `SMTP_HOST`, `SMTP_PORT`, `SMTP_CREDENTIAL_FILE` | SMTP settings khi email bị tắt |
| `TLS_ENABLED=true` | `TLS_CERT_FILE`, `TLS_KEY_FILE` | Certificate path khi TLS không dùng ở ứng dụng đó |
| `QUEUE_MODE=consumer` | `QUEUE_URL`, `QUEUE_NAME` | Queue settings khi chạy HTTP-only |
| `STORAGE_BACKEND=s3` | Bucket, region, workload identity/credential source | S3 settings khi dùng local filesystem |

Validation có điều kiện tránh cấu hình thừa và giảm khả năng một deployment không liên quan bị chặn bởi secret không cần thiết. Tuy nhiên, nếu feature được bật thì phải fail fast khi thiếu trường tương ứng.

### 10. Kiểm tra kiểu, phạm vi và quan hệ giữa các trường

Một cấu hình có thể tồn tại nhưng vẫn sai. Các dạng kiểm tra thường gặp:

| Kiểu dữ liệu | Ví dụ | Kiểm tra |
|---|---|---|
| Port | `HTTP_PORT=8080` | Số nguyên trong `1..65535` |
| Boolean | `TLS_ENABLED=true` | Chấp nhận danh sách literal rõ ràng như `true/false` |
| Duration | `REQUEST_TIMEOUT=5s` | Parse theo format được hỗ trợ và giới hạn tối đa |
| URI | `APP_DATABASE_URL=postgresql://db:5432/app` | Scheme, host, port và path theo yêu cầu |
| Enum | `LOG_LEVEL=INFO` | Nằm trong allowlist `TRACE/DEBUG/INFO/WARN/ERROR` |
| File path | `TLS_CERT_FILE=/run/secrets/tls.crt` | Tồn tại, readable và đúng loại file |
| Cross-field | `TLS_ENABLED=true` | Certificate và key phải cùng có mặt |

Không đưa giá trị sai vào log chỉ để giúp debug. Có thể log kiểu mong đợi và tên key:

```text
property=HTTP_PORT reason=out_of_range expected=1..65535
property=TLS_KEY_FILE reason=required_when_TLS_ENABLED
```

Với trường có phạm vi giá trị rộng hoặc chứa thông tin nội bộ, tránh ghi cả giá trị vào metric label hay trace attribute. Dùng reason code có số lượng hữu hạn để theo dõi.

### 11. Secret qua Docker environment, file mount và Compose

Có thể truyền cấu hình không nhạy cảm bằng environment:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV=production \
  -e HTTP_PORT=8080 \
  -e PAYMENT_TOKEN_FILE=/run/secrets/payment_token \
  --mount type=bind,src=/srv/secrets/payment_token,dst=/run/secrets/payment_token,readonly \
  my-company/orders-api:1.0
```

Trong ví dụ, environment chứa đường dẫn file; nội dung token nằm trong file mount. Không truyền token trực tiếp qua `-e PAYMENT_API_TOKEN=...` nếu có lựa chọn secret file/provider phù hợp. Environment có thể xuất hiện trong container configuration và được người có quyền Docker daemon đọc qua `docker inspect`; tiến trình cũng có thể đọc environment của chính nó.

Docker Compose có thể khai báo secret:

```yaml
services:
  api:
    image: my-company/orders-api:1.0
    environment:
      APP_ENV: production
      HTTP_PORT: "8080"
      PAYMENT_TOKEN_FILE: /run/secrets/payment_token
    secrets:
      - payment_token

secrets:
  payment_token:
    file: ./secrets/payment_token
```

Ứng dụng xác minh `PAYMENT_TOKEN_FILE` tồn tại và đọc được trước khi phục vụ. File nguồn cần được bảo vệ khỏi commit vào Git, backup không kiểm soát hoặc quyền đọc rộng. Cơ chế Compose secrets và mức cô lập phụ thuộc cách triển khai; cần kiểm tra quyền file thực tế trên host và trong container.

### 12. Secret trong Kubernetes

Kubernetes có thể cung cấp Secret qua environment variable hoặc volume. Với secret file, mount volume read-only vào đường dẫn được kiểm soát:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders/api:1.0
          env:
            - name: APP_ENV
              value: production
            - name: PAYMENT_TOKEN_FILE
              value: /run/secrets/payment_token
          volumeMounts:
            - name: payment-secret
              mountPath: /run/secrets
              readOnly: true
      volumes:
        - name: payment-secret
          secret:
            secretName: orders-api-credentials
            items:
              - key: payment-token
                path: payment_token
```

Container cần xác minh file `/run/secrets/payment_token` có tồn tại, readable và không rỗng. Không dùng `cat /run/secrets/payment_token` trong init log hoặc startup log. Kubernetes Secret được biểu diễn dưới dạng base64 trong API object; base64 không phải mã hóa. Cần RBAC giới hạn quyền đọc Secret, bật encryption at rest phù hợp và tránh in manifest có dữ liệu nhạy cảm vào log/CI artifact.

### 13. Readiness, liveness và startup probe

Validation cấu hình bắt buộc và health probe giải quyết các vấn đề khác nhau:

- **Startup validation:** xác minh cấu hình và dependency cần thiết trước khi ứng dụng bắt đầu phục vụ.
- **Startup probe:** cho Kubernetes biết ứng dụng có đủ thời gian khởi động hay chưa; tránh liveness probe kết luận ứng dụng chết quá sớm.
- **Readiness probe:** cho biết instance có thể nhận traffic hay chưa.
- **Liveness probe:** phát hiện tiến trình đã mắc kẹt hoặc không thể tự phục hồi theo tiêu chí đã chọn.

Nếu cấu hình bắt buộc bị thiếu, ứng dụng thường nên fail startup và thoát. Nếu cấu hình hợp lệ nhưng database tạm thời chưa sẵn sàng, có thể giữ readiness false hoặc retry theo chính sách. Không nên dùng liveness probe để kiểm tra mọi dependency bên ngoài vì sự cố database có thể khiến Kubernetes restart hàng loạt ứng dụng dù tiến trình vẫn hoạt động.

Readiness endpoint không nên trả secret, token hoặc nội dung cấu hình. Nó chỉ cần trả trạng thái tổng quát và mã lỗi nội bộ an toàn.

### 14. Tránh ghi secret vào log, trace và telemetry

Secret có thể rò rỉ qua nhiều đường ngoài câu lệnh `print`:

- Log toàn bộ environment hoặc object cấu hình.
- Shell tracing (`set -x`) làm lộ lệnh sau khi mở rộng biến.
- Exception message chứa rejected value, URI có userinfo hoặc payload.
- HTTP client wire logging ghi `Authorization`, cookie hoặc header.
- APM/tracing ghi request header, query string hoặc span attribute.
- Metrics label chứa token, username, endpoint có credential hoặc giá trị cấu hình nhạy cảm.
- CI log ghi command line, build args hoặc nội dung file secret.
- `docker inspect`, process environment hoặc debug endpoint hiển thị cấu hình runtime.

Các nguyên tắc bảo vệ:

1. Log theo allowlist các key không nhạy cảm; không dump toàn bộ environment.
2. Log tên property, reason code và nguồn cấu hình tổng quát; không log value.
3. Tắt shell tracing trong môi trường có secret.
4. Redact header/token ở HTTP client, reverse proxy, APM và log collector.
5. Không serialize object chứa secret bằng `toString()` hoặc JSON tự động.
6. Không gắn secret vào metric label, trace baggage hoặc URL query string.
7. Không log exception thô nếu message/cause có thể chứa đầu vào nhạy cảm.
8. Bảo vệ quyền đọc log và thời hạn lưu log; secret không được ghi ra thì vẫn cần giới hạn dữ liệu cấu hình nhạy cảm khác.

Không nên log hash của secret như cách thay thế. Với secret có entropy thấp hoặc định dạng dễ đoán, hash có thể hỗ trợ dò ngoại tuyến. Nếu cần correlation, dùng một identifier không bí mật do secret manager cấp, không tự tạo fingerprint từ credential.

### 15. Log cấu hình an toàn bằng allowlist

Có thể ghi nhận một số cấu hình không nhạy cảm sau khi validation thành công:

```text
event=startup_configuration_validated
app=orders-api
environment=production
http_port=8080
payment_token_configured=true
database_endpoint_configured=true
```

Chỉ ghi trạng thái boolean khi chính sách cho phép; không ghi token, password hoặc URI có credential. Ngay cả hostname nội bộ hoặc tên database cũng có thể là thông tin nhạy cảm trong một số môi trường, vì vậy allowlist cần được chủ sở hữu hệ thống phê duyệt.

Ví dụ logger trong Java:

```java
logger.info("Startup configuration validated: app={}, environment={}, tokenConfigured={}",
        "orders-api", appEnvironment, paymentTokenConfigured);
```

Không dùng:

```java
logger.info("Runtime configuration: {}", configuration);
logger.debug("Environment: {}", System.getenv());
logger.error("Invalid token: {}", token);
```

Nếu dùng Lombok `@Data`, Java record hoặc serializer tự động cho object cấu hình có trường secret, phương thức `toString()`/JSON có thể đưa giá trị ra log. Tách secret khỏi object được log hoặc triển khai biểu diễn an toàn chỉ chứa trạng thái cấu hình.

### 16. Exit code, restart policy và lỗi cấu hình

Khi cấu hình bắt buộc thiếu, ứng dụng nên kết thúc với exit code khác `0` để hệ thống giám sát nhận biết startup thất bại. Có thể dùng mã lỗi tổng quát của ứng dụng hoặc quy ước riêng được tài liệu hóa; không dùng exit code để mã hóa giá trị secret hay thông tin chi tiết nhạy cảm.

Nếu container dùng restart policy như `always` hoặc `on-failure`, lỗi cấu hình cố định có thể tạo vòng lặp restart. Vì vậy:

- Ghi log an toàn và rõ key/reason để người vận hành thấy nguyên nhân.
- Dùng restart backoff của runtime/orchestrator và cảnh báo số lần restart.
- Không retry vô hạn trong entrypoint với khoảng chờ bằng 0.
- Phân biệt lỗi cấu hình không hợp lệ với secret manager hoặc dependency tạm thời không truy cập được.
- Khi secret được cập nhật, xác định ứng dụng có cần restart để đọc lại hay hỗ trợ reload an toàn.

Với secret được mount từ file, một số nền tảng có thể cập nhật nội dung volume theo cơ chế riêng. Ứng dụng không tự động đọc lại file nếu chỉ nạp một lần khi startup. Cần thiết kế reload, rotation và connection refresh có kiểm soát; không giả định mọi secret update đều tự động áp dụng cho tiến trình đang chạy.

### 17. Kiểm thử validation mà không dùng secret thật

Validation cần được kiểm thử với dữ liệu giả và tình huống lỗi có kiểm soát:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Thiếu biến bắt buộc | Startup thất bại, log tên key và reason |
| Biến chỉ có khoảng trắng | Bị xem là rỗng nếu schema yêu cầu non-blank |
| Port không phải số | Startup thất bại với thông báo format, không in giá trị |
| Port ngoài phạm vi | Startup thất bại với thông báo range |
| Secret file không tồn tại | Startup thất bại với reason file missing/unreadable |
| Secret file rỗng | Startup thất bại với reason empty |
| Secret sai định dạng | Startup thất bại với reason format invalid, không in nội dung |
| Credential bị dịch vụ từ chối | Log dependency, property và reason authentication rejected |
| Dependency timeout | Retry/readiness theo policy đã định nghĩa |
| Cấu hình hợp lệ | Startup hoàn tất và readiness đạt |

Kiểm thử thêm rằng log không chứa giá trị giả đã dùng trong test. Có thể đặt một marker giả dễ nhận biết trong secret test, chạy ứng dụng với cấu hình sai, thu log và xác nhận marker không xuất hiện. Không dùng production token để thử redaction.

### 18. Checklist triển khai

- [ ] Có schema hoặc tài liệu liệt kê cấu hình bắt buộc, tùy chọn và mặc định.
- [ ] Phân loại trường nhạy cảm và chọn nguồn cấp secret phù hợp.
- [ ] Kiểm tra non-blank, type, range, format và cross-field trước khi phục vụ.
- [ ] Kiểm tra file secret tồn tại, readable và không rỗng mà không in nội dung.
- [ ] Kiểm tra credential từ xa bằng request tối thiểu, timeout và retry có giới hạn nếu cần.
- [ ] Log tên property và reason code, không log value hoặc exception thô chưa làm sạch.
- [ ] Tắt `set -x`, tránh `env`, `printenv`, `cat` secret và dump object cấu hình.
- [ ] Redact header, URL, request/response body và telemetry attribute.
- [ ] Không lưu secret trong Dockerfile, image layer, label, build arg hoặc CI log.
- [ ] Chỉ đánh dấu readiness sau khi validation bắt buộc thành công.
- [ ] Thiết kế restart/backoff và quy trình cập nhật/rotation secret.
- [ ] Kiểm thử log bằng secret giả để xác nhận không rò rỉ.

Xác minh cấu hình bắt buộc khi khởi động giúp container thất bại sớm khi thiếu hoặc sai dữ liệu cần thiết, đồng thời ngăn instance chưa sẵn sàng nhận traffic. Cách làm an toàn là kiểm tra sự hiện diện, định dạng, phạm vi, quyền đọc và tính hợp lệ của credential nhưng chỉ ghi tên property cùng reason code vào log. Khi secret được cấp qua file mount hoặc secret provider, không xuất nội dung ra environment dump, exception, trace hay telemetry; nhờ đó đội vận hành có thể chẩn đoán startup mà không biến log thành nơi lưu trữ thông tin xác thực.
