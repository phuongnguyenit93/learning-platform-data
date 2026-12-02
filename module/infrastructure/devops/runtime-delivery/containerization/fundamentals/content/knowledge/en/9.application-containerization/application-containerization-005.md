# Đưa log ứng dụng ra stdout hoặc stderr

Trong chương **Chuẩn bị ứng dụng để chạy đúng trong container**, bài học này giải thích cách thiết kế ứng dụng để ghi log ra hai luồng chuẩn `stdout` và `stderr`. Khi ứng dụng chạy trong container, runtime có thể thu nhận các luồng này và chuyển log đến logging driver, từ đó người vận hành đọc, lọc, lưu trữ và chuyển tiếp log mà không cần truy cập trực tiếp filesystem bên trong container.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Log ra `stdout`/`stderr` là một phần quan trọng của quá trình vận hành vì container có thể được thay thế hoặc tạo lại nhiều lần; log cần được thu thập từ luồng tiến trình và chuyển đến hệ thống quan sát bên ngoài.

## 1. Vì sao ứng dụng container nên ghi log ra stdout hoặc stderr?

Trong môi trường máy chủ truyền thống, ứng dụng thường ghi log vào file như `/var/log/app/application.log`. Người vận hành phải quản lý đường dẫn, quyền ghi, dung lượng đĩa, xoay vòng file và cách thu thập log từ từng máy.

Container thường có vòng đời ngắn và filesystem gắn với vòng đời instance. Khi container bị xóa hoặc thay thế, file log chỉ nằm trong writable layer có thể mất theo container. Việc ghi log vào file riêng trong mỗi container cũng khiến hệ thống phải có thêm cơ chế mount volume, agent đọc file hoặc quy trình gom log.

Khi ứng dụng ghi log ra `stdout` hoặc `stderr`:

- Tiến trình ghi log vào các file descriptor chuẩn của nó.
- Container runtime thu nhận dữ liệu từ các luồng chuẩn của tiến trình chính.
- Docker Engine chuyển log đến logging driver đã cấu hình.
- Logging driver có thể lưu log cục bộ hoặc chuyển log đến hệ thống tập trung, tùy driver và nền tảng.
- Người vận hành có thể xem log bằng Docker CLI hoặc công cụ quan sát của nền tảng.

```mermaid
flowchart LR
    APP[Ứng dụng trong container]
    OUT[stdout]
    ERR[stderr]
    RUNTIME[Container runtime / Docker Engine]
    DRIVER[Logging driver]
    STORE[Log storage / hệ thống tập trung]
    VIEW[CLI / dashboard / cảnh báo]

    APP --> OUT
    APP --> ERR
    OUT --> RUNTIME
    ERR --> RUNTIME
    RUNTIME --> DRIVER
    DRIVER --> STORE
    STORE --> VIEW
```

Ứng dụng chỉ cần xuất log đúng cách. Việc lưu trữ lâu dài, tìm kiếm, phân quyền truy cập và cảnh báo nên được giao cho logging pipeline hoặc nền tảng vận hành phù hợp.

## 2. Phân biệt stdout và stderr

Mỗi tiến trình trên hệ điều hành thường có ba file descriptor chuẩn:

| File descriptor | Tên | Mục đích |
|---|---|---|
| `0` | `stdin` | Nhận dữ liệu đầu vào |
| `1` | `stdout` | Xuất dữ liệu thông thường |
| `2` | `stderr` | Xuất lỗi và thông tin chẩn đoán |

`stdout` thường dành cho log vận hành và thông tin mà ứng dụng muốn xuất ra. `stderr` thường dành cho lỗi, cảnh báo nghiêm trọng hoặc thông báo chẩn đoán. Đây là quy ước giúp phân loại luồng; ứng dụng và logging framework cần được cấu hình để thực hiện đúng ý định.

Không phải ứng dụng nào cũng tự động đưa log mức `ERROR` sang `stderr`. Một số framework gửi tất cả log ra `stdout` theo mặc định. Điều đó vẫn cho phép Docker thu thập log, nhưng nếu muốn phân biệt luồng lỗi và luồng thông thường thì cần cấu hình appender hoặc handler tương ứng.

Hai luồng được thu nhận riêng khi container không cấp TTY. Nếu chạy container với tùy chọn `-t`, các luồng có thể được ghép vào cùng một pseudo-terminal; khi đó khả năng phân biệt stdout và stderr trong log bị hạn chế. Với ứng dụng server chạy nền, thường không cần cấp TTY.

## 3. Nguyên tắc thiết kế log cho container

Một ứng dụng phù hợp với môi trường container nên tuân theo các nguyên tắc sau:

1. **Ghi log ra console:** gửi log vận hành đến stdout hoặc stderr để runtime thu nhận.
2. **Không phụ thuộc file log cục bộ:** tránh coi file nằm trong writable layer của container là nơi lưu log lâu dài.
3. **Ghi log có cấu trúc:** ưu tiên một sự kiện trên mỗi dòng, thường là JSON, để hệ thống tập trung dễ phân tích.
4. **Có timestamp và mức độ:** mỗi bản ghi nên có thời gian, level, tên logger hoặc thành phần và thông điệp.
5. **Thêm ngữ cảnh tương quan:** đưa request ID, trace ID, correlation ID hoặc thông tin định danh phù hợp vào log.
6. **Không ghi bí mật:** không ghi password, access token, cookie, private key hoặc dữ liệu cá nhân không cần thiết.
7. **Kiểm soát lượng log:** chọn level phù hợp, tránh log lặp quá nhiều và tránh ghi payload lớn không cần thiết.
8. **Để hệ thống bên ngoài quản lý lưu trữ:** cấu hình logging driver, agent hoặc nền tảng tập trung để lưu, xoay vòng, tìm kiếm và đặt thời hạn lưu giữ.

Log là dữ liệu vận hành. Nếu ghi quá ít, việc điều tra sự cố khó khăn; nếu ghi quá nhiều, log làm tăng chi phí lưu trữ, truyền tải và truy vấn. Cần cân bằng giữa khả năng quan sát và lượng dữ liệu thực sự hữu ích.

## 4. Đưa log của ứng dụng Java/Spring Boot ra console

Spring Boot thường sử dụng SLF4J làm facade logging và Logback làm logging implementation mặc định khi dùng starter logging. Cấu hình mặc định của Spring Boot ghi log ra console. Vì vậy, với ứng dụng Spring Boot thông thường, có thể bắt đầu bằng cách dùng logger thay vì tự ghi file.

Ví dụ trong một service:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final Logger log =
            LoggerFactory.getLogger(OrderService.class);

    public void createOrder(String orderId) {
        log.info("Creating order: orderId={}", orderId);
        try {
            // Thực hiện xử lý nghiệp vụ
            log.info("Order created: orderId={}", orderId);
        } catch (RuntimeException ex) {
            log.error("Failed to create order: orderId={}", orderId, ex);
            throw ex;
        }
    }
}
```

Log được gửi qua logger và logging framework. Với cấu hình console mặc định, Logback ghi sự kiện ra console để Docker thu nhận từ luồng chuẩn của tiến trình Java.

Không nên dùng `System.out.println()` cho mọi log trong ứng dụng lớn. Cách đó thiếu level, logger name, cấu hình format, quản lý exception và khả năng điều chỉnh mức log theo package. Dùng SLF4J giúp thay đổi implementation hoặc cấu hình logging mà ít phải sửa code nghiệp vụ.

### 4.1. Cấu hình mức log

Có thể đặt level trong `application.properties`:

```properties
logging.level.root=INFO
logging.level.com.example.orders=DEBUG
```

Hoặc trong `application.yml`:

```yaml
logging:
  level:
    root: INFO
    com.example.orders: DEBUG
```

Level thường dùng gồm `TRACE`, `DEBUG`, `INFO`, `WARN` và `ERROR`. Nên dùng `INFO` cho sự kiện vận hành quan trọng, `DEBUG` cho thông tin điều tra chi tiết trong môi trường phù hợp, `WARN` cho tình huống bất thường cần chú ý và `ERROR` cho lỗi khiến một thao tác thất bại hoặc cần điều tra.

Không nên bật DEBUG toàn bộ trong production nếu chưa đánh giá lượng log và dữ liệu nhạy cảm có thể xuất hiện.

### 4.2. Không cấu hình file appender khi không cần

Spring Boot mặc định ghi log ra console. Nếu đặt `logging.file.name` hoặc `logging.file.path`, ứng dụng có thể đồng thời ghi log ra file. Ví dụ:

```properties
logging.file.name=/var/log/orders/application.log
```

Trong container, chỉ nên cấu hình file log khi có yêu cầu cụ thể và đã thiết kế volume, quyền ghi, rotation, backup và agent thu thập file. Nếu mục tiêu là để Docker hoặc nền tảng container thu thập log, không cần bật file appender này; giữ console logging làm đầu ra chính.

Nếu dự án có `logback-spring.xml` hoặc `logback.xml`, hãy kiểm tra appender đang được tham chiếu. Một cấu hình tự định nghĩa có thể thay thế cấu hình console mặc định của Spring Boot và chuyển log sang file.

## 5. Phân luồng log ra stdout và stderr

Trong nhiều ứng dụng, tất cả log được gửi ra stdout là đủ để logging driver thu nhận. Nếu có yêu cầu phân biệt luồng, có thể cấu hình logging framework để gửi log thông thường ra stdout và log cảnh báo/lỗi ra stderr.

Với Logback, `ConsoleAppender` có thuộc tính `target`. Giá trị mặc định thường là `System.out`; có thể đặt `System.err` cho appender lỗi. Ví dụ minh họa cấu hình:

```xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.out</target>
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>

    <logger name="com.example.critical" level="WARN" additivity="false">
        <appender-ref ref="STDERR"/>
    </logger>
</configuration>
```

Đây là ví dụ định tuyến theo logger name: log của package `com.example.critical` được gửi đến stderr, còn log từ root logger được gửi đến stdout. Nếu muốn phân luồng theo level trên toàn ứng dụng, cần thêm filter phù hợp cho từng appender để tránh một sự kiện được ghi trùng ra cả hai luồng. Cấu hình thực tế cần kiểm tra thứ tự filter, additivity và logger hierarchy của Logback.

Không nên cho rằng chỉ cần gọi `log.error()` là Logback mặc định tự chuyển sang stderr. Hãy kiểm tra appender đang sử dụng và xác minh output thực tế trong container.

## 6. Log có cấu trúc và JSON

Log văn bản tự do dễ đọc với con người nhưng khó truy vấn ổn định khi format thay đổi. Log JSON giúp hệ thống thu thập có thể phân tích các trường riêng biệt.

Ví dụ một sự kiện JSON trên một dòng:

```json
{"timestamp":"2026-12-01T10:15:30.123Z","level":"INFO","service":"orders-api","logger":"com.example.orders.OrderService","message":"Order created","orderId":"ORD-1024","traceId":"4bf92f3577b34da6a3ce929d0e0e4736"}
```

Các trường thường hữu ích:

| Trường | Mục đích |
|---|---|
| `timestamp` | Thời điểm sự kiện, nên dùng định dạng chuẩn và múi giờ rõ ràng |
| `level` | Mức độ log |
| `service` | Tên dịch vụ phát sinh log |
| `logger` | Thành phần hoặc class ghi log |
| `message` | Mô tả ngắn sự kiện |
| `traceId` / `requestId` | Liên kết log với request hoặc trace |
| `durationMs` | Thời gian xử lý nếu có ý nghĩa |
| `error` | Loại lỗi và thông tin stack trace đã được kiểm soát |

Với Spring Boot, có thể dùng encoder JSON của logging framework hoặc tính năng structured logging nếu phiên bản Spring Boot đang dùng hỗ trợ. Hãy bảo đảm mỗi sự kiện được xuất thành một JSON object trên một dòng (NDJSON), tránh format nhiều dòng làm hệ thống thu thập hiểu nhầm một stack trace là nhiều sự kiện độc lập. Một số nền tảng hỗ trợ phân tích stack trace nhiều dòng, nhưng vẫn nên có định dạng rõ ràng.

Log JSON không tự động bảo đảm an toàn dữ liệu. Cần lọc hoặc che thông tin nhạy cảm trước khi ghi. Tránh đưa toàn bộ request/response body vào log nếu nội dung có token, mật khẩu hoặc dữ liệu cá nhân.

## 7. Kiểm tra log bằng Docker

### 7.1. Chạy container và xem log

Ví dụ chạy Nginx:

```bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
```

Xem log:

```bash
docker logs web-demo
```

Theo dõi log mới:

```bash
docker logs -f web-demo
```

Lấy 100 dòng cuối và tiếp tục theo dõi:

```bash
docker logs --tail 100 -f web-demo
```

Chỉ xem log từ một thời điểm:

```bash
docker logs --since 10m --timestamps web-demo
```

`docker logs` đọc dữ liệu log mà Docker Engine có thể cung cấp theo logging driver và cấu hình của container. Không phải mọi logging driver đều cung cấp khả năng đọc log qua `docker logs` theo cùng cách; với driver từ xa hoặc cấu hình không lưu log cục bộ, cần xem log trong hệ thống đích. Một số cấu hình dùng dual logging cache để vẫn hỗ trợ đọc log gần đây bằng Docker CLI.

### 7.2. Quan sát stdout và stderr

Khi container được tạo mà không cấp TTY, Docker có thể giữ metadata phân biệt stdout và stderr. Dùng `docker logs` để xem nội dung tổng hợp; để kiểm tra chính xác stream nào nhận dữ liệu, có thể dùng công cụ runtime hoặc thử nghiệm với ứng dụng phát một thông điệp riêng trên mỗi luồng.

Ví dụ shell đơn giản:

```bash
docker run --rm alpine:3.21 sh -c 'echo "normal message"; echo "error message" >&2'
```

Lệnh `echo` đầu ghi vào stdout; lệnh thứ hai chuyển output sang stderr bằng `>&2`. Docker thu nhận cả hai luồng. Khi cấp TTY bằng `-t`, stdout và stderr có thể được hợp nhất trong pseudo-terminal nên không còn dễ phân biệt.

### 7.3. Docker Compose

Với ứng dụng chạy bằng Compose:

```bash
docker compose logs -f api
```

Lấy log của service và các dòng gần nhất:

```bash
docker compose logs --tail=200 api
```

Compose tập hợp log của container thuộc service được chọn. Tên service trong lệnh phải khớp với khóa service trong file Compose.

## 8. Logging driver và vòng đời lưu trữ

Ứng dụng ghi ra stdout/stderr chỉ là bước đầu. Docker Engine cần logging driver để quyết định cách log được lưu hoặc chuyển tiếp.

Một số driver thường gặp:

| Driver | Cách hoạt động khái quát | Trường hợp sử dụng |
|---|---|---|
| `json-file` | Lưu log dưới dạng JSON trên host | Phổ biến trong cấu hình Docker Engine truyền thống |
| `local` | Lưu log theo định dạng tối ưu cho Docker, có rotation mặc định | Lưu log cục bộ với kiểm soát dung lượng tốt hơn |
| `journald` | Chuyển log vào systemd journal | Máy chủ Linux dùng systemd |
| `syslog` | Gửi log đến syslog endpoint | Hạ tầng đã có syslog collector |
| `fluentd` | Chuyển log đến Fluentd | Pipeline tập trung qua Fluentd |
| `gelf` | Gửi log theo Graylog Extended Log Format | Hệ thống thu thập tương thích GELF |

Driver khả dụng và cách cấu hình phụ thuộc môi trường Docker Engine. Có thể xem driver mặc định bằng:

```bash
docker info --format '{{.LoggingDriver}}'
```

Và xem driver của một container:

```bash
docker inspect web-demo --format '{{.HostConfig.LogConfig.Type}}'
```

### 8.1. Giới hạn dung lượng và rotation

Nếu dùng `json-file`, cần cấu hình giới hạn kích thước và số file log để tránh log chiếm đầy đĩa host. Ví dụ cấu hình daemon:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Các giá trị trong `log-opts` của daemon thường cần được biểu diễn dưới dạng chuỗi. Sau khi thay đổi cấu hình daemon, cần áp dụng theo quy trình quản trị của môi trường; cấu hình mặc định mới thường chỉ ảnh hưởng đến container được tạo sau khi thay đổi.

Có thể chỉ định driver và giới hạn cho một container:

```bash
docker run -d \
  --name api-demo \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  example/api:1.0
```

Driver `local` thường có rotation mặc định và được thiết kế để quản lý log cục bộ hiệu quả:

```bash
docker run -d \
  --name api-demo \
  --log-driver local \
  example/api:1.0
```

Không nên mặc định rằng logging driver sẽ tự động giữ log vô thời hạn. Cần đặt retention, dung lượng, cảnh báo đầy đĩa và chính sách chuyển log sang nơi lưu trữ tập trung.

### 8.2. Logging driver không thay thế log application

Logging driver nhận dữ liệu ứng dụng đã xuất ra stdout/stderr. Nó không tự bổ sung request ID, phân loại nghiệp vụ hoặc stack trace nếu ứng dụng không ghi những thông tin đó. Ngược lại, ứng dụng không nên tự đảm nhiệm toàn bộ việc rotation và quản lý dung lượng log cục bộ khi nền tảng đã cung cấp logging pipeline.

## 9. Trường hợp cần ghi log vào file

Có thể có phần mềm bên thứ ba chỉ hỗ trợ ghi log ra file hoặc yêu cầu định dạng file cụ thể. Trong trường hợp này, cần thiết kế đường đi log rõ ràng:

- Cấu hình ứng dụng ghi vào file nằm trên volume hoặc mount có vòng đời phù hợp.
- Dùng agent hoặc collector đọc file và chuyển log đến hệ thống tập trung.
- Cấu hình rotation, quyền truy cập, giới hạn dung lượng và retention.
- Theo dõi collector để tránh file log tăng dung lượng mà không được thu thập.

Một cách khác là dùng tiến trình chuyển tiếp log từ file sang stdout, nhưng cần bảo đảm tiến trình theo dõi file xử lý được rotation, truncate, quyền truy cập và kết thúc đúng cách. Đây là giải pháp tương thích khi chưa thể sửa ứng dụng; với ứng dụng do nhóm phát triển kiểm soát, ghi log trực tiếp ra stdout/stderr thường đơn giản hơn.

Không nên ghi log vào filesystem writable layer rồi kỳ vọng dữ liệu tồn tại sau khi container bị xóa. Nếu file log cần được giữ, phải đặt nó trên storage có vòng đời được quản lý và có cơ chế backup/retention thích hợp.

## 10. Tránh mất log và giảm rủi ro vận hành

### 10.1. Flush và buffering

Một số runtime hoặc thư viện có thể buffer output trước khi ghi ra file descriptor. Nếu tiến trình bị dừng đột ngột, dữ liệu còn trong buffer có thể chưa được gửi đến Docker. Hãy dùng logging framework được cấu hình phù hợp, bảo đảm appender flush theo yêu cầu và không giữ buffer quá lâu.

Với Java, logging framework thường quản lý việc ghi console; tránh tự xây dựng buffer lớn cho log nếu không có nhu cầu đo lường rõ ràng. Nếu dùng shell pipeline hoặc công cụ trung gian, kiểm tra chế độ buffering của từng chương trình.

### 10.2. Ghi sự kiện theo dòng

Ưu tiên một sự kiện log trên một dòng. Với stack trace, có thể ghi như một event có trường exception/stack trace hoặc dùng định dạng mà collector hỗ trợ. Log nhiều dòng không được đóng gói có thể làm hệ thống thu thập tách một lỗi thành nhiều bản ghi.

### 10.3. Không làm nghẽn ứng dụng

Logging quá nhiều hoặc ghi đồng bộ đến một endpoint chậm có thể ảnh hưởng độ trễ của request. Nên đánh giá appender đồng bộ/bất đồng bộ, queue, backpressure và hành vi khi logging backend không sẵn sàng. Nếu dùng hàng đợi bất đồng bộ, phải cân nhắc giới hạn queue và nguy cơ mất log khi tiến trình bị dừng.

### 10.4. Bảo vệ dữ liệu

- Không ghi password, token, session cookie, authorization header hoặc private key.
- Che hoặc loại bỏ dữ liệu cá nhân và dữ liệu nghiệp vụ nhạy cảm.
- Kiểm soát ký tự xuống dòng và nội dung do người dùng cung cấp để tránh log injection.
- Hạn chế quyền đọc log vì log có thể chứa thông tin nội bộ.
- Đặt thời hạn lưu giữ phù hợp và xóa log theo chính sách dữ liệu của tổ chức.

## 11. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `docker logs` không có dữ liệu | Ứng dụng ghi vào file, chưa phát log hoặc logging driver không hỗ trợ truy xuất qua Docker CLI | Kiểm tra appender, `docker inspect` logging driver và hệ thống log đích |
| Log xuất hiện trong file nhưng không có trên console | Cấu hình appender ghi file thay vì console | Kiểm tra `logback-spring.xml`, `logging.file.*` và appender được gắn vào logger |
| Log mức ERROR không nằm ở stderr | Framework gửi mọi level đến stdout theo cấu hình hiện tại | Kiểm tra target của console appender và filter theo level |
| Log bị mất khi container dừng | Output còn trong buffer hoặc collector chưa kịp nhận | Kiểm tra flush, appender, logging driver và cơ chế shutdown |
| Log chiếm đầy đĩa host | Thiếu rotation hoặc retention | Kiểm tra driver, `max-size`, `max-file`, driver `local` và dung lượng host |
| Log JSON không parse được | Log nhiều dòng, format không hợp lệ hoặc có text ngoài JSON | Kiểm tra encoder, một-event-một-dòng và cấu hình collector |
| Không xem được log bằng `docker logs` | Dùng remote logging driver hoặc cấu hình dual logging cache không phù hợp | Đọc log tại backend đích và kiểm tra khả năng hỗ trợ của driver |
| Log bị trùng | Appender được gắn ở cả logger con và root, additivity chưa đúng | Kiểm tra logger hierarchy, `additivity` và appender references |
| Container chậm khi log nhiều | Appender đồng bộ hoặc logging backend bị nghẽn | Đo throughput, độ trễ, queue và backpressure; giảm log không cần thiết |

Trình tự chẩn đoán gợi ý:

1. Xác nhận container đang chạy và đúng container/service cần kiểm tra.
2. Dùng `docker inspect` xác định logging driver và TTY configuration.
3. Kiểm tra ứng dụng đang dùng console appender hay file appender.
4. Phát một thông điệp thử nghiệm có định danh riêng ra stdout và stderr.
5. Kiểm tra `docker logs` nếu driver hỗ trợ; nếu không, kiểm tra backend log được cấu hình.
6. Kiểm tra rotation, retention, quyền truy cập và dung lượng host.

## 12. Thực hành: xác minh ứng dụng ghi log ra console

### 12.1. Thêm log vào ứng dụng

Trong một controller hoặc service Spring Boot, dùng SLF4J:

```java
private static final Logger log =
        LoggerFactory.getLogger(HealthController.class);

@GetMapping("/health-demo")
public String healthDemo() {
    log.info("Health check requested");
    return "ok";
}
```

Với cấu hình console mặc định của Spring Boot, sự kiện được ghi ra console. Nếu dự án có cấu hình Logback riêng, hãy xác minh console appender vẫn được bật.

### 12.2. Build và chạy container

```bash
docker build -t sample-api:logging .
docker run -d --name sample-api-logging -p 8080:8080 sample-api:logging
```

Gửi request thử nghiệm:

```bash
curl http://localhost:8080/health-demo
```

Xem log:

```bash
docker logs --tail 100 -f sample-api-logging
```

Nếu request trả về `ok` nhưng không thấy log, kiểm tra level của logger, console appender, cấu hình file logging và logging driver. Không nên lập tức thêm volume để ghi file nếu mục tiêu là kiểm tra console output.

### 12.3. Dọn dẹp

```bash
docker rm -f sample-api-logging
```

## 13. Kết luận

Ứng dụng container nên xuất log vận hành ra `stdout` và log lỗi/chẩn đoán ra `stderr` theo quy ước của hệ thống. Container runtime và Docker logging driver thu nhận các luồng này để hiển thị hoặc chuyển log đến nơi lưu trữ tập trung. Với Spring Boot, console logging mặc định là điểm khởi đầu phù hợp; cần kiểm tra cấu hình Logback nếu dự án có appender tùy chỉnh hoặc ghi log ra file.

Log có cấu trúc, timestamp, level và thông tin tương quan giúp điều tra sự cố. Logging driver và nền tảng vận hành chịu trách nhiệm lưu trữ, rotation và chuyển tiếp; ứng dụng cần kiểm soát buffering, lượng log và dữ liệu nhạy cảm. Thiết kế như vậy giúp log tồn tại độc lập với vòng đời container và hỗ trợ vận hành ứng dụng nhất quán trong môi trường container hóa.
