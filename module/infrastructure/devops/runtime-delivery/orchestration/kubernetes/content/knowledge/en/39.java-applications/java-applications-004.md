# Tách cấu hình ứng dụng cùng bí mật bằng ConfigMap và Secret

## 1. Vì sao ứng dụng Java trên Kubernetes phải tách cấu hình khỏi image?

Giả sử dịch vụ Java `checkout` có cùng một bản build chạy ở môi trường kiểm chứng và production. Mã ứng dụng và JAR không thay đổi, nhưng URL dịch vụ thanh toán, thời gian timeout, log level và tài khoản kết nối database lại khác. Nếu đưa tất cả thông tin đó vào `application.yml` trong image, mỗi lần đổi endpoint hoặc xoay vòng mật khẩu sẽ phải build lại image. Nguy hiểm hơn, mật khẩu có thể bị đưa vào Git, container image, pipeline log hoặc tài liệu phát hành.

Kubernetes cung cấp hai đối tượng chính để tách giá trị vận hành khỏi image:

- **ConfigMap:** lưu cấu hình không nhạy cảm, ví dụ endpoint nội bộ, feature flag, timeout và log level.
- **Secret:** lưu dữ liệu cần kiểm soát truy cập chặt hơn, ví dụ mật khẩu, access token, private key hoặc chứng chỉ.

Ứng dụng có thể nhận các giá trị này qua **biến môi trường** hoặc **tệp được mount vào container**. Cách cập nhật tùy phương pháp cấp phát: một giá trị env không tự thay đổi trong tiến trình đang chạy, trong khi tệp từ volume ConfigMap/Secret có thể được kubelet cập nhật dần nhưng ứng dụng Java **không tự động đọc lại** nếu chưa được thiết kế để reload.

Trong chương **Ứng dụng Java** thuộc mô-đun Kubernetes, trọng tâm là triển khai, cập nhật và vận hành ứng dụng theo **trạng thái mong muốn (desired state)**: image được tái sử dụng giữa các môi trường, Deployment mô tả cấu hình cần thiết, controller tạo Pod phù hợp, và quá trình thay đổi phải có khả năng quan sát/khôi phục an toàn.

**Sau bài này, bạn có thể:**

1. Phân loại giá trị nào thuộc ConfigMap, Secret hoặc hệ quản lý bí mật bên ngoài.
2. Viết manifest ConfigMap, Secret và Deployment cho dịch vụ Java/Spring Boot.
3. Dùng `env`, `envFrom`, `configMapKeyRef`, `secretKeyRef` và volume mount đúng trường hợp.
4. Hiểu `SPRING_CONFIG_IMPORT=configtree:...` để Spring Boot đọc Secret như một cấu hình dạng file.
5. Kiểm chứng thay đổi cấu hình, triển khai rolling update và xoay vòng credential.
6. Chẩn đoán các lỗi thiếu key, sai namespace, file permission, reload không xảy ra và lộ secret.

## 2. Chọn đúng nơi đặt giá trị

| Loại dữ liệu | Ví dụ | Nơi phù hợp | Lý do |
| --- | --- | --- | --- |
| URL dịch vụ không kèm credential | `https://payments.internal.example.test` | ConfigMap | Cần thay theo môi trường nhưng không phải mật khẩu |
| Timeout, retry, log level | `2s`, `INFO` | ConfigMap | Có thể thay theo hiệu năng/vận hành |
| Feature flag không nhạy cảm | `CHECKOUT_NEW_FLOW=false` | ConfigMap | Nằm ngoài image và dễ kiểm soát phiên bản |
| Database password | Mật khẩu DB | Secret hoặc secret manager được tích hợp | Cần hạn chế quyền đọc, audit và rotation |
| API token, private key | Token ký request, khóa TLS | Secret hoặc hệ quản lý bí mật | Giá trị có thể cấp quyền hoặc giải mã dữ liệu |
| Dữ liệu người dùng | Họ tên, đơn hàng, giao dịch | Database/storage với chính sách dữ liệu | Không dùng ConfigMap/Secret làm kho dữ liệu ứng dụng |
| Binary lớn hoặc chứng từ | File dung lượng lớn | PV/object storage phù hợp | ConfigMap/Secret không dành cho lưu trữ dữ liệu khối lượng lớn |

**Không nhầm "ConfigMap không bí mật" với "được phép công khai".** Endpoint nội bộ, topology và feature flag vẫn có thể là thông tin hạn chế theo chính sách công ty. Nhưng dữ liệu có khả năng xác thực hoặc truy cập tài nguyên phải được quản lý như Secret, không đặt vào ConfigMap chỉ vì tiện.

### 2.1. ConfigMap và Secret giống, khác nhau ở đâu?

| Thuộc tính | ConfigMap | Secret |
| --- | --- | --- |
| API | `v1/ConfigMap` | `v1/Secret` |
| Dữ liệu phổ biến | `data`, `binaryData` | `data`, `stringData` |
| Tham chiếu vào Pod | Env key/value, `envFrom`, volume | Env key/value, `envFrom`, volume |
| Namespace | Có namespace; Pod thường tham chiếu đối tượng cùng namespace | Có namespace; Pod thường tham chiếu đối tượng cùng namespace |
| Dữ liệu nhạy cảm | Không phù hợp để chứa credential | Được thiết kế cho dữ liệu nhạy cảm nhưng còn phụ thuộc vào bảo vệ cluster |
| Giới hạn kích thước | Không quá 1 MiB cho một ConfigMap | Giới hạn 1 MiB cho một Secret |
| Có thể immutable | Có hỗ trợ `immutable: true` | Có hỗ trợ `immutable: true` |
| Cập nhật env của Pod đang chạy | Không tự thay đổi | Không tự thay đổi |
| Cập nhật projected volume | Có thể được kubelet cập nhật sau một khoảng trễ | Có thể được kubelet cập nhật sau một khoảng trễ |

**Base64 không phải mã hóa.** Trong Secret, trường `data` được biểu diễn bằng Base64 để vận chuyển dữ liệu nhị phân; bất kỳ ai có quyền đọc giá trị đều có thể giải mã. Mức an toàn phụ thuộc RBAC, bảo vệ etcd, mã hóa lúc lưu, TLS, quản lý khóa, kiểm toán và quyền của workload.

## 3. Luồng cấu hình từ Git tới tiến trình Java

```mermaid
flowchart TD
    APP["Source code Java + JAR<br/>image bất biến"] --> DEP["Deployment / Pod template"]
    CM["ConfigMap<br/>cấu hình không nhạy cảm"] --> DEP
    SEC["Secret / external secret manager<br/>credential, private key"] --> DEP
    DEP --> ENV["Biến môi trường<br/>snapshot khi container khởi động"]
    DEP --> VOL["Tệp mount trong container<br/>có thể được kubelet cập nhật"]
    ENV --> JVM["JVM / Spring Boot<br/>configuration binding"]
    VOL --> JVM
    JVM --> PROBE["Health / readiness<br/>logs và SLI"]
```

**Điểm phân tách trách nhiệm:**

- **Developer** định nghĩa tên property, kiểu dữ liệu, default an toàn và logic validation.
- **Đội vận hành/GitOps** định nghĩa Deployment cùng tham chiếu ConfigMap/Secret, tài nguyên, probes và chiến lược rollout.
- **Hệ thống cấp Secret** hoặc người có quyền phù hợp cung cấp credential qua pipeline bảo mật, secret manager hoặc operator chuyên dụng.
- **Kubernetes** chuyển cấu hình vào Pod theo spec và duy trì desired state; Kubernetes không tự xác minh mật khẩu database còn hợp lệ.
- **Monitoring** xác nhận ứng dụng thực sự đọc được cấu hình, Ready và phục vụ request; `kubectl apply` thành công không đủ chứng minh.

Vì ConfigMap/Secret nằm trong namespace, khi triển khai các môi trường khác nhau có thể giữ chung image digest nhưng tạo resource với giá trị riêng. Cần bảo đảm reference trong Pod template trỏ đúng namespace và đúng version của cấu hình được triển khai.

## 4. Xây dựng ứng dụng Spring Boot dùng cấu hình ngoài

Giả định một ứng dụng Spring Boot 3 chạy Java hiện đại, có Spring Boot Actuator và dùng JDBC. Mục tiêu:

- URL cổng thanh toán và timeout đến từ **ConfigMap**.
- JDBC URL đến từ **ConfigMap**, không chứa username/password trong chuỗi URL.
- JDBC username/password đến từ **Secret**.
- Nếu thiếu thuộc tính bắt buộc, ứng dụng không dùng credential mặc định thiếu an toàn.

### 4.1. Cấu hình typed bằng `@ConfigurationProperties`

```java
package example.checkout;

import java.net.URI;
import java.time.Duration;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "checkout.payment")
public record PaymentProperties(
        @NotNull URI endpoint,
        @NotNull Duration timeout
) {
    public PaymentProperties {
        if (timeout != null &&
                (timeout.isZero() || timeout.isNegative())) {
            throw new IllegalArgumentException(
                    "checkout.payment.timeout must be positive"
            );
        }
    }
}
```

Khai báo scan cho configuration properties:

```java
package example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class CheckoutApplication {
    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }
}
```

**Phạm vi ví dụ:** dùng `@Validated` và Jakarta Validation cần dependency thích hợp (ví dụ Spring Boot validation starter); yêu cầu Java/Spring Boot version phù hợp với record và cơ chế constructor binding. Spring Boot 3 có thể bind record single constructor mà không cần `@ConstructorBinding` trong ví dụ này.

Các property tương ứng:

```properties
checkout.payment.endpoint=https://payments.internal.example.test
checkout.payment.timeout=2s
```

Khi cấp qua biến môi trường, Spring Boot hỗ trợ relaxed binding; hai tên rõ ràng là:

```text
CHECKOUT_PAYMENT_ENDPOINT=https://payments.internal.example.test
CHECKOUT_PAYMENT_TIMEOUT=2s
```

**Lưu ý quy tắc tên:** relaxed binding cho biến môi trường thường chuyển dấu chấm thành gạch dưới, bỏ dấu gạch ngang trong segment và viết hoa. Vì vậy hãy thử binding với tên property thực tế; không tùy tiện giả định mọi kiểu đặt dấu gạch dưới đều đồng nghĩa.

### 4.2. Không ghi Secret vào log khi khởi động

Một antipattern:

```java
// KHÔNG NÊN:
System.out.println("Database password = " +
        System.getenv("SPRING_DATASOURCE_PASSWORD"));
System.out.println("All environment = " + System.getenv());
```

Hãy log **mã phiên bản cấu hình, tên môi trường và trạng thái validation** mà không in giá trị nhạy cảm. Ngay cả việc log object `@ConfigurationProperties` có thể làm lộ credential nếu `toString()` in các field. Khi lỗi, ưu tiên thông điệp kiểu `Missing required database credential` thay vì in toàn bộ cấu hình.

### 4.3. Không dùng default cho credential nhạy cảm

Với property không nhạy cảm, có thể đặt default hợp lý trong `application.yml`:

```yaml
checkout:
  payment:
    timeout: ${CHECKOUT_PAYMENT_TIMEOUT:2s}
    endpoint: ${CHECKOUT_PAYMENT_ENDPOINT}
```

Đây là nội dung **Spring Boot `application.yml`**, không phải Kubernetes resource. Chuỗi `${...}` là placeholder của Spring; phải còn nguyên khi nằm trong file ứng dụng.

Với password, không đặt `${DB_PASSWORD:admin123}` hoặc fallback dễ đoán. Nếu Secret thiếu, nên fail fast và trả thông điệp vận hành đủ để chẩn đoán mà không làm lộ credential.

## 5. ConfigMap: cấu hình không nhạy cảm theo môi trường

Ví dụ namespace `shop-test` cho môi trường kiểm chứng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config
  namespace: shop-test
  labels:
    app.kubernetes.io/name: checkout
data:
  SPRING_PROFILES_ACTIVE: "staging"
  CHECKOUT_PAYMENT_ENDPOINT: "https://payments.sandbox.example.test"
  CHECKOUT_PAYMENT_TIMEOUT: "2s"
  SPRING_DATASOURCE_URL: "jdbc:postgresql://postgres.shop-test.svc.cluster.local:5432/checkout"
  MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED: "true"
  LOGGING_LEVEL_ROOT: "INFO"
```

Điểm cần chú ý:

- `data` là mapping **string → string**; giá trị thời gian hay số cũng nên viết dạng chuỗi trong ConfigMap.
- URL JDBC minh họa **không chứa password**; database username/password sẽ đến từ Secret.
- `SPRING_PROFILES_ACTIVE` chọn profile Spring Boot, không tự bảo đảm đã nạp đúng file profile trong image.
- `MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED` yêu cầu Spring Boot Actuator và cấu hình tương thích nếu muốn dùng các health probe Actuator.
- ConfigMap không tự cấp quyền gọi API hay quyền truy cập database; những quyền đó thuộc ServiceAccount/RBAC và hệ thống database.

Đọc dữ liệu ConfigMap trong môi trường lab:

```bash
kubectl --context staging -n shop-test get configmap checkout-config
kubectl --context staging -n shop-test describe configmap checkout-config
```

ConfigMap có thể chứa địa chỉ hạ tầng nội bộ, vì vậy cũng cần giới hạn người xem khi đưa đầu ra lên ticket hoặc log CI.

### 5.1. Cấp toàn bộ key thành biến môi trường với `envFrom`

Đoạn sau nằm trong `containers[]` của Pod template:

```yaml
envFrom:
  - configMapRef:
      name: checkout-config
```

Kubernetes sẽ cố tạo env var cho các key hợp lệ. Những key không thể dùng làm tên biến môi trường có thể bị bỏ qua và phát sinh Event; ứng dụng có thể thiếu cấu hình dù ConfigMap tồn tại. Dùng `envFrom` khi các key đã được đặt tên theo quy tắc env rõ ràng và muốn cấp toàn bộ cấu hình.

**Rủi ro:** `envFrom` cấp *mọi* key trong resource cho container. Nếu ConfigMap về sau chứa trường không dành cho ứng dụng này, nó vẫn có thể đi vào env. Với cấu hình cần kiểm soát chặt, chọn lọc từng key qua `configMapKeyRef`.

### 5.2. Cấp từng key qua `configMapKeyRef`

```yaml
env:
  - name: CHECKOUT_PAYMENT_TIMEOUT
    valueFrom:
      configMapKeyRef:
        name: checkout-config
        key: CHECKOUT_PAYMENT_TIMEOUT
```

Với `optional` không khai báo, key và ConfigMap phải tồn tại để Pod được cấu hình thành công. Chỉ đặt `optional: true` khi ứng dụng có cách xử lý giá trị thiếu hợp lệ; đừng dùng nó để che một cấu hình bắt buộc.

## 6. Secret: cấp dữ liệu đăng nhập mà không đóng gói vào image

### 6.1. Biểu diễn Secret trong YAML

Manifest **chỉ để giải thích cú pháp trên môi trường lab**, với password giả:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: checkout-db
  namespace: shop-test
type: Opaque
stringData:
  spring.datasource.username: "lab_checkout"
  spring.datasource.password: "DEMO_ONLY_NOT_A_REAL_PASSWORD"
```

`stringData` cho phép cung cấp string, API Server sẽ chuyển thành `data` trong đối tượng được lưu. Việc xuất file Secret sẽ hiển thị `data` dạng Base64, **không phải** dữ liệu đã được mã hóa bằng Base64. `stringData` là trường chỉ dành cho lúc ghi; nó có những hạn chế nhất định khi dùng với **server-side apply**, do đó cần xem xét cơ chế Secret management thực tế.

**Không đưa manifest chứa credential thật vào Git, chat, PR, CI artifact hoặc image.** Giá trị ở đây là chuỗi giả minh họa và tuyệt đối không dùng làm mật khẩu thực. Với production, tạo Secret qua hệ thống cấp bí mật được phê duyệt, operator tích hợp secret manager hoặc quy trình an toàn khác có kiểm toán.

### 6.2. Secret có các loại khác nhau

`Opaque` phù hợp dữ liệu ứng dụng tùy ý. Kubernetes còn có các loại như `kubernetes.io/tls` dành cho chứng chỉ và private key TLS, hoặc `kubernetes.io/dockerconfigjson` cho image pull credentials. Các loại có yêu cầu nội dung/ý nghĩa tương ứng; không tùy tiện dùng Secret type sai chỉ để vượt một tool validation.

Secret là resource theo **namespace**. Một Pod trong `shop-test` không thể dùng `secretKeyRef.name: checkout-db` để trực tiếp lấy Secret chỉ tồn tại trong `shop-prod`. Giải pháp đúng là cấp Secret riêng theo môi trường hoặc tích hợp secret manager, không sao chép credential production sang staging.

## 7. Hai cách đưa Secret vào Java: env hay file

### 7.1. Cách A — `secretKeyRef` thành biến môi trường

Trong container spec:

```yaml
env:
  - name: SPRING_DATASOURCE_USERNAME
    valueFrom:
      secretKeyRef:
        name: checkout-db
        key: spring.datasource.username
  - name: SPRING_DATASOURCE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: checkout-db
        key: spring.datasource.password
```

Spring Boot tự ánh xạ các env này đến `spring.datasource.username` và `spring.datasource.password` khi cấu hình DataSource phù hợp đã có dependency/driver. Cách này đơn giản cho ứng dụng hiện hữu, không cần sửa code đọc file.

**Giới hạn quan trọng:** Giá trị env được chụp khi container khởi động. Khi Secret đổi, tiến trình Java đang chạy **không nhận giá trị mới** từ biến môi trường; Pod/container phải được tạo lại theo quy trình rollout để nhận env mới.

Env có thể xuất hiện trong process inspection, diagnostic dump, log môi trường hoặc công cụ debug nếu người dùng có quyền phù hợp. Không xem env injection là cơ chế giấu Secret khỏi chính tiến trình hoặc khỏi người quản trị có quyền trên node/container.

### 7.2. Cách B — Mount Secret thành tệp

Trong `spec.volumes`:

```yaml
volumes:
  - name: db-credentials
    secret:
      secretName: checkout-db
      defaultMode: 0440
```

Trong container spec:

```yaml
volumeMounts:
  - name: db-credentials
    mountPath: /run/secrets/checkout
    readOnly: true
```

Kubernetes sẽ cung cấp các tệp tương ứng với key trong Secret:

```text
/run/secrets/checkout/spring.datasource.username
/run/secrets/checkout/spring.datasource.password
```

`defaultMode: 0440` minh họa quyền đọc owner/group trên các tệp trong volume. Trong YAML biểu diễn JSON, giá trị tương đương thập phân là `288`; cần xem cách parser/tool xử lý literal bát phân và kiểm tra quyền thực tế. Quyền truy cập còn phụ thuộc UID/GID, `fsGroup`, volume implementation và security policy.

Volume Secret là **read-only** và thường được kubelet cung cấp bằng cơ chế mount phù hợp. Không tạo tệp chứa password trong image hoặc copy Secret ra lớp ghi container để "cho dễ đọc".

### 7.3. Spring Boot đọc `configtree`

Spring Boot 2.4+ hỗ trợ config data import từ thư mục tệp:

```text
SPRING_CONFIG_IMPORT=configtree:/run/secrets/checkout/
```

Với mount ở trên, tên tệp `spring.datasource.username` và `spring.datasource.password` trở thành property keys tương ứng, còn nội dung tệp là giá trị. Có thể khai báo `SPRING_CONFIG_IMPORT` trong `env` của Deployment hoặc trong `application.yml`.

Nếu chọn kiểu **bắt buộc**, dùng `configtree:/run/secrets/checkout/` để startup báo lỗi khi không tìm thấy nguồn cấu hình theo cơ chế của Spring. Chỉ dùng tiền tố `optional:` nếu thực sự có trường hợp chạy hợp lệ không có Secret. Việc Secret volume chưa mount được cũng có thể khiến Pod không khởi tạo trước khi JVM chạy.

Để Spring Boot tự cấu hình JDBC connection, ứng dụng cần dependency DataSource/JDBC driver và các cấu hình khác thích hợp. `configtree` chỉ cung cấp **property**, không tạo database hoặc kiểm tra rằng username/password có quyền.

### 7.4. So sánh hai cách

| Tiêu chí | Secret thành env | Secret mount thành file |
| --- | --- | --- |
| Dễ áp dụng với ứng dụng cũ | Thường dễ, hỗ trợ `System.getenv`/Spring env | Có thể cần config import hoặc code đọc file |
| Giá trị cập nhật khi Secret thay đổi | Không cập nhật trong process hiện tại | Tệp projected có thể cập nhật sau một khoảng trễ |
| Java tự reload không? | Không | **Không mặc định**; cần refresh logic hoặc restart |
| Rủi ro phơi lộ | Env dump, process inspection, diagnostics | File permission/mount visibility, debug/copy file |
| Quản lý quyền | Quyền đọc Secret từ Kubernetes và quyền quan sát process | Quyền đọc Secret từ Kubernetes, mount/file mode |
| Khi phù hợp | Ứng dụng cấu hình lúc startup | Framework hỗ trợ file, chứng chỉ/khóa, rotation có kế hoạch |

Không có cách nào "miễn nhiễm" với kẻ tấn công đã chiếm quyền root trên Node hoặc tiến trình ứng dụng. Hãy chọn theo lifecycle và rủi ro của hệ thống.

## 8. Manifest Deployment hoàn chỉnh cho ví dụ Spring Boot

Ví dụ dưới đây sử dụng **ConfigMap qua `envFrom`** và **Secret qua volume `configtree`**. Giả định đã tạo namespace `shop-test`, ConfigMap `checkout-config`, Secret `checkout-db` với các key ở phần trước, và có image Spring Boot 3 đã được kiểm thử.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop-test
  labels:
    app.kubernetes.io/name: checkout
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: checkout
          image: registry.example.test/checkout:replace-with-tested-image
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: checkout-config
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "configtree:/run/secrets/checkout/"
          resources:
            requests:
              cpu: 200m
              memory: 384Mi
            limits:
              cpu: "1"
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: db-credentials
              mountPath: /run/secrets/checkout
              readOnly: true
            - name: temp-files
              mountPath: /tmp
      volumes:
        - name: db-credentials
          secret:
            secretName: checkout-db
            defaultMode: 0440
        - name: temp-files
          emptyDir:
            sizeLimit: 128Mi
```

**Đây là manifest học tập, không phải bản production dùng trực tiếp.**

- Image `registry.example.test/...` là placeholder; phải thay bằng image thực, ưu tiên digest bất biến theo chính sách supply chain.
- Actuator starter và đường health phải hiện diện, đúng context path/port; một số ứng dụng yêu cầu cấu hình thêm để expose probes.
- Với Spring Boot, `/actuator/health/liveness` chỉ thể hiện health group đã cấu hình; không phải kiểm tra tất cả dependency. Readiness có thể được tùy biến để phản ánh khả năng tiếp nhận traffic, nhưng tránh buộc liveness vào dependency ngoài khiến nhiều Pod restart dây chuyền.
- `runAsUser: 10001` chỉ hợp lệ khi image và thư mục ứng dụng cho phép; `readOnlyRootFilesystem` cần volume ghi riêng cho thư mục tạm nếu runtime/framework cần.
- `fsGroup` có thể ảnh hưởng quyền một số volume; thực tế đọc tệp tùy mount implementation và policy. Không coi `fsGroup` là phương pháp cho mọi filesystem/PVC.
- `emptyDir` không lưu dữ liệu bền vững; nó chỉ dùng file tạm, có thể bị xóa khi Pod bị xóa.
- `maxUnavailable: 0` giúp hạn chế giảm replica trong một số rollout, nhưng **không bảo đảm zero downtime** nếu thiếu cluster capacity, probe sai, Pod crash, node failure hoặc Service routing lỗi.

### 8.1. Tại sao không đưa password vào ConfigMap?

Deployment chỉ biết **tham chiếu** đến Secret. Giá trị password không có trong source Deployment. Quy trình quản lý Secret có thể thay đổi credential độc lập với source code và image; khi cần, điều phối rollout/reload theo cách tương thích ứng dụng. Tuy nhiên, người có quyền đọc Secret hoặc truy cập container đúng đặc quyền vẫn có thể xem giá trị, vì vậy RBAC và platform security vẫn cần thiết.

## 9. Cấu hình Spring Boot: thứ tự ưu tiên và biến môi trường

Spring Boot tập hợp nhiều property source: file `application.yml` đóng gói, profile-specific config, môi trường OS, system properties, command-line arguments và config data import. **Thứ tự ưu tiên cụ thể** phụ thuộc version và cách import; không đoán từ tên nguồn.

Ví dụ:

```text
Trong JAR:
  checkout.payment.timeout=5s

Từ ConfigMap / env:
  CHECKOUT_PAYMENT_TIMEOUT=2s

Kết quả mong muốn:
  Checkout PaymentProperties.timeout = 2s
```

Với cấu hình Spring Boot thông dụng, environment variable có ưu tiên cao hơn giá trị đóng gói trong `application.yml`. Nhưng nếu đồng thời dùng environment, command-line option, external profile file và configtree cho cùng một khóa, có thể xuất hiện giá trị override ngoài ý muốn.

**Nguyên tắc:** mỗi nhóm giá trị nên có một **nguồn sở hữu (source of truth)** rõ ràng. Chẳng hạn:

- Non-secret vận hành: ConfigMap được quản lý từ GitOps/config repository.
- Credential: secret manager hoặc quy trình Secret riêng.
- Defaults an toàn: `application.yml` trong image cho những giá trị không bắt buộc.
- Overrides khẩn cấp: yêu cầu change record; đồng bộ lại nguồn chuẩn sau sự cố.

Tránh một key xuất hiện ở ConfigMap, env `value:`, command-line `--spring.datasource.password=...` và configtree cùng lúc. Việc tìm kiếm "giá trị nào thắng" có thể làm lộ secret qua log/tham số process.

### 9.1. Phân biệt biến môi trường và tệp `application.yml`

Khi dùng `envFrom`, key phải là tên env hợp lệ và được Spring Boot bind theo cơ chế của nó. Khi mount ConfigMap `application.yml` thành file, Spring Boot cần được chỉ đường nạp file phù hợp (`spring.config.import`, external config location hoặc cơ chế hỗ trợ). **Chỉ mount file vào thư mục bất kỳ không tự khiến Spring Boot đọc nó**.

## 10. Mount ConfigMap thành tệp thay vì env

Một ConfigMap có thể chứa `application.yaml` dưới dạng một key:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-spring-config
  namespace: shop-test
data:
  application.yaml: |
    checkout:
      payment:
        endpoint: https://payments.sandbox.example.test
        timeout: 2s
    logging:
      level:
        root: INFO
```

Mount nó vào container:

```yaml
# Trích đoạn Pod spec; không phải manifest đầy đủ.
containers:
  - name: checkout
    image: registry.example.test/checkout:replace-with-tested-image
    volumeMounts:
      - name: spring-settings
        mountPath: /etc/checkout-config
        readOnly: true
    env:
      - name: SPRING_CONFIG_ADDITIONAL_LOCATION
        value: "file:/etc/checkout-config/"
volumes:
  - name: spring-settings
    configMap:
      name: checkout-spring-config
```

Tệp `/etc/checkout-config/application.yaml` sau đó có thể được nạp như external config theo cơ chế Spring Boot. Phải kiểm tra version Spring Boot và thứ tự ưu tiên property sources, vì cơ chế nạp file bổ sung khác với `configtree` trong ví dụ Secret.

Nếu cần chỉ một vài key, dùng `items` để giới hạn file được tạo:

```yaml
volumes:
  - name: spring-settings
    configMap:
      name: checkout-spring-config
      items:
        - key: application.yaml
          path: application.yaml
```

**Cảnh báo:** việc mount toàn bộ volume vào một thư mục có thể che các tệp vốn nằm ở đường dẫn đó trong image; chọn mount path dành riêng cho cấu hình. Nếu dùng `subPath` để mount riêng một file vào đường dẫn sẵn có, cơ chế cập nhật sau khi ConfigMap/Secret thay đổi **không được phản ánh tự động** vào mount đó.

## 11. Cập nhật ConfigMap/Secret có làm Java nhận giá trị mới không?

### 11.1. Bảng vòng đời cấu hình

| Cách cấp | Giá trị thay đổi sau khi sửa ConfigMap/Secret? | JVM/Spring Boot tự dùng giá trị mới? |
| --- | --- | --- |
| `env` với `configMapKeyRef`/`secretKeyRef` | **Không** trong container đang chạy | Không; cần restart/recreate Pod |
| `envFrom` | **Không** trong container đang chạy | Không; cần restart/recreate Pod |
| Volume ConfigMap/Secret thông thường | Kubelet có thể cập nhật file sau một khoảng trễ | Không mặc định; phải reload hoặc restart |
| Volume có `subPath` | Không tự nhận cập nhật của source | Không; cần tái tạo mount/Pod |
| External secret provider/CSI | Phụ thuộc driver/config, khả năng rotation | Vẫn phụ thuộc ứng dụng có đọc lại hoặc restart |

Với ConfigMap/Secret volume thông thường, kubelet có thể cập nhật tệp theo cơ chế đồng bộ/caching của Node. Việc cập nhật không tức thời và không có SLA toàn cluster chung. Các tệp dạng projected volume có thể được thay thế theo cơ chế atomically-switched path/symlink, nên một ứng dụng chỉ giữ file descriptor cũ hoặc không reopen file có thể không thấy dữ liệu mới.

**Đặc biệt với Java:** Spring Boot thường bind các giá trị khởi tạo vào object/bean một lần. Thấy file đổi trên mount **không chứng minh** bean DataSource, HTTP client hay `PaymentProperties` đã đổi. Nếu không có thiết kế reload động an toàn, dùng rolling restart có kiểm soát.

### 11.2. Rollout restart sau thay đổi env hoặc Secret

Ví dụ thao tác **thay đổi workload**, chỉ thực hiện theo quy trình triển khai:

```bash
# Xác minh object và đối tượng trước:
kubectl --context staging -n shop-test get deployment checkout
kubectl --context staging -n shop-test get configmap checkout-config
kubectl --context staging -n shop-test get secret checkout-db

# Sau khi cập nhật và xác nhận chính sách thay đổi:
kubectl --context staging -n shop-test rollout restart deployment/checkout
kubectl --context staging -n shop-test rollout status deployment/checkout
```

`kubectl rollout restart` làm thay đổi Pod template annotation để controller tạo Pod mới. Đây không phải hành động chỉ đọc: có thể tạo thay đổi replica, ảnh hưởng kết nối, gây chậm startup hoặc áp lực tài nguyên. Trước rollout, kiểm tra requests/limits, probes, PDB, khả năng còn capacity và tình trạng các phụ thuộc.

Trong GitOps, thao tác restart trực tiếp có thể bị controller đồng bộ lại hoặc tạo drift. Nên dùng cơ chế rollout theo nguồn cấu hình được quản lý, ví dụ:

- Đổi tên ConfigMap/Secret có phiên bản, cập nhật reference trong Pod template qua PR.
- Thay một annotation của Pod template theo bản cấu hình không nhạy cảm để tạo revision mới.
- Dùng controller/reloader chuyên dụng nếu tổ chức đã kiểm thử, phân quyền và theo dõi hoạt động của nó.

Không tự đặt hash của password yếu trong public annotation để báo đổi Secret: digest của secret ít entropy có thể tạo điều kiện đoán giá trị offline. Thiết kế trigger rollout phải tránh tiết lộ nội dung nhạy cảm.

### 11.3. Rotation database credential cần phối hợp hai phía

Một quy trình rotation thực tế thường gồm:

1. Chuẩn bị credential mới trong database/identity provider, xác nhận quyền và thời gian chồng lấn cho phép.
2. Cấp credential mới vào Secret quản lý an toàn, với audit trail và khả năng rollback theo policy.
3. Kích hoạt rollout/reload trong phạm vi có thể chấp nhận; kiểm tra Pod mới lấy credential đúng mà không log giá trị.
4. Kiểm tra kết nối JDBC, connection pool, request error rate, p95/p99 và readiness.
5. Chỉ sau khi tất cả workload/replica chuyển sang credential mới và không còn connection cũ cần thiết, mới thu hồi credential cũ.

Nếu database chỉ có một mật khẩu dùng chung và không hỗ trợ hai credential đồng thời, phải lập kế hoạch cutover phù hợp để giảm downtime và xử lý reconnect. Không đơn giản thay Secret rồi thu hồi mật khẩu cũ ngay khi Pod đang chạy còn sử dụng giá trị trong env hoặc connection pool.

## 12. Immutable ConfigMap/Secret và version hóa cấu hình

Kubernetes hỗ trợ trường:

```yaml
immutable: true
```

cho ConfigMap và Secret. Khi đặt immutable, nội dung `data`/`binaryData` không thể chỉnh sửa thông thường trên cùng đối tượng; đây là cách giảm thay đổi ngoài ý muốn và có thể hữu ích với khối lượng Pod lớn.

Ví dụ naming theo release:

```text
checkout-config-v14
checkout-db-v8
```

Deployment template tham chiếu tên phiên bản cụ thể; khi thay cấu hình, tạo đối tượng phiên bản mới rồi cập nhật template để rolling update. Cách này giúp theo dõi **release nào dùng config nào**.

**Điểm cần lưu ý:**

- Không thể sửa trực tiếp dữ liệu immutable resource như resource bình thường; muốn thay cần đối tượng mới hoặc xóa/tạo lại theo chính sách và hậu quả đã xem xét.
- Xóa rồi tạo lại cùng tên có thể gây gián đoạn với các Pod/volume đang dùng; versioned-name + rollout được kiểm soát thường dễ dự đoán hơn.
- Xóa resource phiên bản cũ chỉ khi không còn workload hoặc rollback nào cần dùng nó.
- Việc immutable ngăn sửa một đối tượng không thay thế RBAC, mã hóa, audit hoặc backup.

Nếu dùng công cụ quản lý như Kustomize configMapGenerator, hãy hiểu cách tên kèm hash được tạo và reference được cập nhật. Khi sử dụng generator cho dữ liệu nhạy cảm, quản lý bí mật và artifact render cẩn thận; không coi một secret được Base64 hóa trong YAML là đã bảo vệ.

## 13. Bảo vệ Secret trong cụm Kubernetes

### 13.1. RBAC và phạm vi namespace

Không cấp quyền đọc Secret rộng cho mọi developer, CI runner hoặc ứng dụng. Người có quyền `get/list/watch` Secret tại phạm vi phù hợp có thể tiếp cận credential của workload khác.

Ví dụ kiểm tra quyền **không in giá trị**:

```bash
kubectl --context staging auth can-i get secrets -n shop-test
kubectl --context staging auth can-i list secrets -n shop-test
kubectl --context staging -n shop-test get secret checkout-db
kubectl --context staging -n shop-test describe secret checkout-db
```

`kubectl describe secret` thường hiển thị metadata và kích thước key, **không hiển thị giá trị**. Tuy nhiên tên/key và metadata cũng có thể là thông tin cần hạn chế. Tránh `kubectl get secret checkout-db -o yaml`, `jsonpath='{.data...}'` hoặc giải mã trực tiếp khi chỉ cần kiểm tra Secret tồn tại.

**Một hiểu lầm phổ biến:** ServiceAccount mà Pod sử dụng không nhất thiết cần RBAC `get secrets` chỉ để kubelet mount một Secret được tham chiếu trong Pod spec. Kubelet truy xuất Secret theo cơ chế và quyền Node/Kubernetes được thiết kế. Đừng cấp `get/list secrets` cho ứng dụng nếu ứng dụng không trực tiếp gọi Kubernetes API để lấy Secret.

### 13.2. Các lớp bảo vệ khác

- **Mã hóa at rest:** cấu hình mã hóa Secret trong etcd/KMS khi nền tảng hỗ trợ; xác định ai quản lý khóa và cách rotate/restore.
- **TLS trên đường API:** xác thực CA, không dùng `insecure-skip-tls-verify` để bypass lỗi chứng chỉ.
- **Audit log:** ghi nhận thay đổi/đọc Secret theo mức độ được phép mà không ghi giá trị dữ liệu vào log.
- **Namespace isolation + workload security:** giới hạn quyền Pod và quyền host, tránh privileged container không cần thiết.
- **CI/Git security:** kiểm tra secret scanning, không commit plaintext hoặc bản render chứa Secret, hạn chế artifact retention.
- **External secret store:** tích hợp cloud secret manager/Vault hay operator tương ứng khi cần rotation/audit/central governance; kiểm tra rủi ro của identity, CSI driver và webhook.
- **Chính sách phục hồi:** backup Secret, KMS keys và cách phục hồi cluster/ứng dụng phải nhất quán; backup cũng có thể chứa credential.

**Secret không phải là hệ thống bảo mật hoàn chỉnh tự thân.** Nó vẫn có thể bị lộ qua Pod process, log, exec, backups hoặc tài khoản được cấp quyền quá rộng.

### 13.3. Không nên xem/sao chép giá trị trong lúc chẩn đoán

Khi Pod không start, kỹ sư thường chỉ cần kiểm tra **tên Secret, danh sách key, namespace, event mount và quyền truy cập file**. Không cần in password ra terminal để xác nhận một key tồn tại.

Nếu buộc phải xác minh credential, dùng một bài test ứng dụng/nghiệp vụ hoặc cơ chế kiểm tra chuyên biệt có kiểm soát; tránh lưu credential vào shell history hoặc CI log. Với sự cố nghi ngờ lộ Secret, thực hiện rotation/revoke và điều tra audit theo runbook.

## 14. Kiểm tra manifest trước khi đưa vào cluster

Đối với ứng dụng Java ví dụ, cần kiểm tra **ba đối tượng cùng nhau**: ConfigMap, Secret reference và Deployment.

| Kiểm tra | Lý do |
| --- | --- |
| Cả ba cùng namespace | Tham chiếu env/volume không tìm được Secret/ConfigMap khác namespace |
| Key viết đúng | Spring Boot binding phụ thuộc chính xác tên property/env |
| Không có credential trong ConfigMap | Tránh lộ bí mật vào Git/CLI/CI artifact |
| Secret có đủ key | Thiếu key có thể khiến container không khởi tạo |
| `SPRING_CONFIG_IMPORT` và mount path khớp | Spring Boot có đường đọc file đúng |
| File permission và UID/GID hợp lệ | Tránh `AccessDeniedException` |
| Image và dependency đúng | Config không thể sửa JAR thiếu JDBC driver hoặc Actuator |
| Probes/port đúng | Tránh Pod Running nhưng chưa Ready |
| Resource requests/limits hợp lý | Tránh `Pending` hoặc JVM OOM |
| Rollout plan và SLI | Cấu hình mới có thể làm request thất bại dù Pod Ready |

### 14.1. Validate với Kubernetes API trong staging

Ví dụ giả định các manifest không chứa Secret thật nằm trong các file đã được chuẩn bị tại máy quản trị/CI:

```bash
kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f configmap-lab.yaml

kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f deployment-lab.yaml

kubectl --context staging -n shop-test \
  diff -f deployment-lab.yaml
```

`configmap-lab.yaml` và `deployment-lab.yaml` là tên file ví dụ; phải chuẩn bị thật trước khi chạy. **Không đưa một file Secret plaintext chứa credential production vào pipeline** chỉ để dry-run. Với Secret thực, dùng công cụ quản lý nguồn bí mật phù hợp.

`--dry-run=server` không lưu object, nên nếu Deployment tham chiếu ConfigMap/Secret chưa được tạo thật trong staging, dry-run vẫn có thể chấp nhận Pod spec mà không chứng minh lúc runtime mount được. Lệnh `diff` có thể trả exit code 1 khi *có khác biệt*, đây không mặc định là lỗi; cần review output có kiểm soát.

### 14.2. Triển khai và kiểm chứng trên staging

Chỉ sau khi được phê duyệt thao tác:

```bash
# Lệnh thay đổi cluster: chỉ chạy với manifest lab đã kiểm tra.
kubectl --context staging -n shop-test apply -f configmap-lab.yaml
kubectl --context staging -n shop-test apply -f deployment-lab.yaml

kubectl --context staging -n shop-test rollout status deployment/checkout
kubectl --context staging -n shop-test get pods -l app.kubernetes.io/name=checkout -o wide
kubectl --context staging -n shop-test get events \
  --sort-by=.metadata.creationTimestamp
```

Secret `checkout-db` được cấp trước bởi quy trình bảo mật, không tạo với giá trị thật bằng script minh họa này. Sau khi Pod Ready, cần thực hiện request test và kiểm tra kết nối database sandbox, không chỉ đọc `rollout status`.

## 15. Chẩn đoán lỗi cấu hình trong Java/Kubernetes

### 15.1. Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần xem |
| --- | --- | --- |
| `CreateContainerConfigError` | Thiếu ConfigMap/Secret key dùng cho env, hoặc cấu hình container không hợp lệ | `kubectl describe pod`, Events, tên/key/namespace |
| `FailedMount`, Pod kẹt `ContainerCreating` | Secret/ConfigMap volume không tồn tại hoặc mount lỗi | Pod Events, volume spec, node/kubelet |
| Java startup fail vì property thiếu | Env sai tên, `SPRING_CONFIG_IMPORT` sai path, source không nạp | Log Spring Boot **không in secret**, config binding/validation |
| `AccessDeniedException` khi đọc file | UID/GID, `defaultMode`, mount policy, image file path | `id`, `stat`, securityContext và mount |
| Pod `Running` nhưng `NotReady` | Probe path/port hoặc dependency chưa hoạt động | Pod Events, Actuator status, app logs |
| ConfigMap đã sửa nhưng ứng dụng vẫn dùng giá trị cũ | Env không đổi hoặc Java không reload bean | Pod creationTimestamp, env injection method, rollout history |
| Secret mount file đã cập nhật nhưng JDBC vẫn dùng password cũ | Connection pool/bean giữ giá trị từ startup | App version, pool metrics, rollout/rotation timeline |
| DB trả `authentication failed` | Credential không hợp lệ, trỏ sai DB, quyền tài khoản | Log mã lỗi đã che secret, database audit sandbox |
| `Secret not found` | Sai namespace/tên hoặc chưa đồng bộ external secret | Resource metadata, operator status, Events |
| Một số env key không được tạo | `envFrom` chứa key không hợp lệ cho env name | Events của Pod, danh sách key ConfigMap |
| Pod bị `OOMKilled` sau rollout | Heap/native memory và memory limits không phù hợp | Last State, exit reason, memory usage, JVM flags |

**Thứ tự điều tra:** Pod Event → Pod spec (tham chiếu) → trạng thái ConfigMap/Secret **không đọc giá trị** → log Java có timestamp → mốc rollout/change → test kết nối/probe phù hợp.

### 15.2. Lệnh đọc phù hợp

```bash
kubectl --context staging -n shop-test get deployment checkout -o wide
kubectl --context staging -n shop-test get pods -l app.kubernetes.io/name=checkout -o wide
kubectl --context staging -n shop-test describe pod <pod-name>
kubectl --context staging -n shop-test logs <pod-name> -c checkout \
  --timestamps --tail=200
kubectl --context staging -n shop-test get configmap checkout-config
kubectl --context staging -n shop-test describe secret checkout-db
kubectl --context staging -n shop-test rollout history deployment/checkout
```

Không dùng `kubectl exec ... env` hay `printenv` trên Pod có Secret khi chỉ cần chẩn đoán metadata: lệnh này có thể làm lộ password/token. Cũng không ghi toàn bộ object Secret vào ticket.

### 15.3. Mất file và file đổi khi JVM đang giữ handle

Nếu dùng volume projected Secret/ConfigMap, kubelet có thể thay liên kết tới thế hệ file mới. Code Java dùng `Files.readString(path)` mỗi lần đọc có cơ hội thấy file mới sau khi cập nhật, nhưng code giữ `InputStream` cũ hoặc bean đã bind property lúc startup có thể không thấy thay đổi. Nên thiết kế reload theo cách **thread-safe**, kiểm tra giá trị mới hợp lệ rồi thay thế cấu hình đang dùng một cách nguyên tử ở tầng ứng dụng; nếu không có thiết kế đó, ưu tiên controlled restart.

## 16. Case study: xoay vòng mật khẩu, một số Pod vẫn lỗi JDBC

**Bối cảnh minh họa:** `checkout` chạy ba replica. Đội bảo mật xoay vòng database password vào Secret `checkout-db`. Hai Pod mới được tạo sau rollout hoạt động bình thường, nhưng Pod cũ còn chạy và tiếp tục trả lỗi authentication khi tạo connection mới.

**Timeline ví dụ:**

```text
10:00 UTC  Cấp tài khoản/credential mới trong database
10:03 UTC  Cập nhật checkout-db trong shop-prod
10:04 UTC  Hai Pod mới lên, datasource kết nối được
10:05 UTC  Một Pod cũ chưa được thay vì rollout bị kẹt
10:06 UTC  Thu hồi credential cũ quá sớm
10:07 UTC  Pod cũ mở connection mới: authentication failed
```

Đây là ví dụ giả định, không phải dữ liệu từ một sự cố thực.

**Phân tích:** Nếu Pod cũ nhận password qua `secretKeyRef` thành env, việc sửa Secret **không thay đổi env của Pod đó**. Nếu nhận qua file configtree, Spring Boot/DataSource cũng không mặc định rebuild connection pool khi file đổi. Thu hồi credential cũ trước khi toàn bộ Pod chuyển sang credential mới gây lỗi cục bộ.

**Quy trình an toàn:**

1. Ghi nhận Pod UID, image digest, thời điểm Pod được tạo và timeline thay đổi Secret **không đọc password**.
2. Kiểm tra Deployment desired/available replicas, Events, `rollout status` và DB errors theo Pod/version.
3. Xác định Pod nào dùng phương thức env và Pod nào dùng volume/configtree; xác nhận cơ chế reload thực tế của ứng dụng.
4. Trong staging, diễn tập overlap credential và rollout toàn bộ replica; nếu production đã lỗi, ưu tiên phục hồi theo runbook DB/Secret được duyệt.
5. Khi mọi Pod mới phục vụ ổn định và không còn kết nối sử dụng credential cũ, mới thu hồi credential cũ.
6. Xác minh error rate JDBC, readiness và tỷ lệ request thành công sau rotation.

**Bài học:** thay Secret là một sự kiện quản lý cấu hình; chuyển đổi credential được ứng dụng **sử dụng thật** là một quá trình rollout/refresh và phải đo bằng tín hiệu nghiệp vụ.

## 17. Thực hành có kiểm soát trong môi trường lab

**Điều kiện:** Có namespace staging/lab, image Spring Boot chứa endpoints test, database sandbox hoặc mock phù hợp; tài khoản có quyền thao tác các resource lab. Không sử dụng Secret hoặc database production.

### Bài A — Đổi ConfigMap mà không build lại image

1. Tạo ConfigMap chứa `CHECKOUT_PAYMENT_TIMEOUT=2s` và endpoint sandbox.
2. Triển khai Deployment hai replica với `envFrom`, quan sát ứng dụng nhận config khi startup.
3. Đổi timeout trong ConfigMap test sang `4s`; quan sát tiến trình Java hiện tại **không tự nhận env mới**.
4. Thực hiện rollout restart được phê duyệt trong lab, chờ `rollout status` và xác minh timeout mới.
5. Kiểm tra image digest trước/sau **không đổi**; chỉ Pod template/revision và cấu hình thay đổi.

### Bài B — Secret env so với Secret volume

1. Tạo Secret với **giá trị giả** trong namespace lab theo quy trình được phép.
2. Dựng hai Pod mẫu: một dùng `secretKeyRef` thành env, một dùng volume `configtree`.
3. Kiểm tra cả hai khởi động mà không in credential; chỉ kiểm tra thành công/kết quả test authentication với DB sandbox.
4. Xoay vòng giá trị trong Secret test, theo dõi mốc cập nhật. Xác minh env không tự đổi; tệp volume có thể đổi sau độ trễ đồng bộ.
5. Kiểm tra Spring Boot/DataSource có thực sự nhận credential mới không. Nếu không, thực hiện rollout theo chính sách.

### Bài C — Lỗi thiếu key hoặc sai mount path

1. Trong staging, đổi key tham chiếu thành tên không tồn tại trong `secretKeyRef`.
2. Thu Pod Events và nhận diện `CreateContainerConfigError` hoặc lỗi tương ứng; không cố in nội dung Secret.
3. Trả key về đúng; xác minh Pod khởi động.
4. Dùng bản test configtree có mount path sai, quan sát log startup và xác định khác biệt giữa **Secret chưa mount** với **Spring chưa import đúng path**.

### Bài D — Chặn lộ Secret

1. Kiểm tra ServiceAccount ứng dụng không có quyền `list secrets` nếu không cần.
2. Xác minh pipeline không in env/password, không giữ plaintext Secret trong artifact.
3. Chỉ với tài khoản kiểm thử, kiểm tra quyền truy cập Secret theo RBAC; ghi lại kết quả allow/deny và audit, không ghi giá trị.
4. Tạo checklist rotation/thu hồi credential và người chịu trách nhiệm phê duyệt.

**Tiêu chí hoàn thành:** cùng một image Java có thể được triển khai với cấu hình môi trường khác nhau; secret không nằm trong image/repository; người học nêu được vì sao env và volume có đặc tính cập nhật khác nhau; Pod khởi động/Ready và bài test nghiệp vụ thành công mà không làm lộ credential.

## 18. Checklist trước khi triển khai production

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Cấu hình nào không nhạy cảm, cấu hình nào là bí mật? | Phân loại và chủ sở hữu rõ ràng |
| Image Java có độc lập môi trường không? | Image digest dùng lại, không hardcode endpoint/password |
| ConfigMap đúng namespace, tên và key? | Trùng với `envFrom`/`configMapKeyRef`/volume |
| Secret được cấp an toàn? | Không lưu plaintext production trong Git/CI/Containerfile |
| Secret key và mount path đúng? | `secretKeyRef`/file configtree và ứng dụng mapping được |
| Spring Boot có nhận đúng property không? | Typed config/validation, startup check trong staging |
| Đã hiểu precedence giữa các property source? | Không có overrides vô ý |
| Có quyền UID/GID đọc Secret file? | Mount/file mode và `securityContext` phù hợp |
| Probe và cổng ứng dụng đúng? | Readiness/liveness/startup kiểm chứng thật |
| Secret có được bảo vệ ở API/etcd/KMS? | RBAC, encryption at rest, audit và TLS theo policy |
| Có cơ chế cập nhật/rollout rõ ràng? | Env restart; volume refresh + Java reload hoặc restart |
| Rotation có chồng lấn credential an toàn? | Không thu hồi quá sớm, kiểm soát connection pool |
| Có quan sát theo Pod/version? | Log/metric/SLI, rollout status, Events |
| Có phương án rollback cấu hình? | Versioned config/Secret hoặc restore plan hợp lệ |
| Không dùng `subPath` nếu cần auto-update? | Đánh giá hạn chế của `subPath` |
| Có kiểm thử với ConfigMap/Secret thiếu? | Fail fast hoặc xử lý optional có chủ đích |
| GitOps quản lý thay đổi và drift? | PR, approval, field ownership, release audit |

## 19. Tổng kết

Đưa ứng dụng Java lên Kubernetes an toàn không chỉ là tạo Deployment chạy JAR. **ConfigMap** cung cấp cấu hình không nhạy cảm theo môi trường; **Secret** cung cấp cách quản lý và cấp dữ liệu nhạy cảm có kiểm soát hơn, nhưng cần RBAC, mã hóa, audit và quản lý khóa để thực sự an toàn. Kubernetes có thể đưa cả hai vào Pod bằng env hoặc tệp; cách cấp đó quyết định cơ chế làm mới cấu hình.

Với Spring Boot, `@ConfigurationProperties` giúp bind/validate dữ liệu vận hành, còn `configtree:` có thể đọc credential được mount thành file. Khi ConfigMap/Secret thay đổi, **đừng giả định JVM hoặc connection pool tự reload**: phải thiết kế refresh an toàn hoặc rollout lại Pod theo đúng version cấu hình. Luôn xác minh startup, readiness, Service traffic và kết nối phụ thuộc, không chỉ nhìn `kubectl apply` thành công.

Tách rõ nguồn cấu hình, nguồn bí mật và vòng đời rollout giúp dùng lại image giữa staging/production, giảm rủi ro lộ credential, nâng cao khả năng truy vết và giúp các controller Kubernetes hội tụ về trạng thái mong muốn mà không làm gián đoạn dịch vụ ngoài ý muốn.
