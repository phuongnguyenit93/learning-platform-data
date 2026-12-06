# Ngăn gửi trùng khi vừa dùng appender vừa thu thập cùng tệp

Một ứng dụng Java/Spring Boot có thể đưa log vào OpenTelemetry theo hai đường độc lập: logging appender gửi log record qua OTLP, và OpenTelemetry Collector đọc tệp log mà ứng dụng ghi ra. Nếu cả hai đường cùng lấy một sự kiện rồi gửi đến cùng backend, backend sẽ nhận hai bản ghi cho một lần log. Đây là lỗi cấu hình pipeline thường gặp khi chuyển từ thu thập file sang OTLP hoặc khi bật thêm appender mà chưa tắt file receiver.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, cần xác định rõ nguồn nào sở hữu từng luồng log. Bài này mô tả hai pipeline, cách chọn một đường thu thập, trường hợp chia luồng có chủ đích, cấu hình Collector minh họa, ảnh hưởng của file rotation/checkpoint và cách xác minh duplicate ingestion trong môi trường Spring Boot.

## 1. Hai pipeline có thể đọc cùng một sự kiện

Một lời gọi `logger.info(...)` trong ứng dụng có thể được xử lý bởi nhiều appender của logging framework. Ví dụ, Logback vừa ghi sự kiện vào rolling file vừa chuyển sự kiện qua OpenTelemetry appender. Trong khi đó, Collector có thể tail chính rolling file đó bằng `filelog` receiver.

Hai đường thu thập khác nhau:

```mermaid
flowchart TD
    A[logger.info event] --> B[SLF4J / Logback]
    B --> C[File appender]
    B --> D[OpenTelemetry appender]
    C --> E[Application log file]
    E --> F[Collector filelog receiver]
    D --> G[OpenTelemetry Logs SDK]
    G --> H[OTLP exporter]
    F --> I[Collector logs pipeline]
    H --> I
    I --> J[Logs backend]
```

Nếu appender và file receiver cùng gửi sự kiện đó vào một logs pipeline hoặc hai pipeline cùng export đến một backend, bản ghi có thể xuất hiện hai lần. Một bản có thể mang trace/span context trực tiếp từ logging integration; bản còn lại có thể mang file path, parser attributes hoặc metadata khác. Khác biệt về metadata không có nghĩa đó là hai sự kiện nghiệp vụ khác nhau.

Tình huống tương tự xảy ra khi ứng dụng vừa gửi log qua OTLP appender vừa ghi stdout, trong khi Collector hoặc agent cũng thu container stdout. Cần kiểm tra tất cả các đầu vào có thể đang thu cùng nguồn, không chỉ file receiver.

## 2. Phân biệt hai đường thu thập

| Đường thu thập | Nguồn nhận | Thành phần đọc | Đích tiếp theo |
|---|---|---|---|
| Appender trực tiếp | Log event từ SLF4J/Logback/Log4j2 | OpenTelemetry appender/bridge | Logs SDK, OTLP exporter, Collector |
| Thu thập file | Dòng text/JSON đã ghi vào file | Collector `filelog` receiver | Collector processors và exporter |
| Thu thập stdout | Dòng log ứng dụng ghi ra stdout/stderr | Agent hoặc Collector receiver tương ứng | Logs pipeline |

Appender hoạt động tại thời điểm logging framework phát event. Nó có thể giữ severity, body, attributes và trace context mà integration hỗ trợ. File receiver đọc dữ liệu đã được serialize thành text/JSON; Collector cần parser để khôi phục timestamp, severity và các trường cần thiết.

Hai đường có thể tạo ra metadata khác nhau. Chẳng hạn appender có thể đưa trace ID/span ID vào LogRecord fields, còn file parser chỉ đọc được các trường đã được ghi vào JSON. Nếu cả hai bản ghi xuất hiện trong backend, trace correlation có thể có ở một bản nhưng thiếu ở bản kia.

## 3. Chọn một nguồn sở hữu cho mỗi luồng log

Với cùng một logger category và cùng một sự kiện, hãy chọn một đường chính thức để đưa bản ghi vào backend.

### 3.1. Chọn appender gửi OTLP

Mô hình này phù hợp khi muốn gửi LogRecord có cấu trúc từ logging framework qua OpenTelemetry Logs SDK. Ứng dụng có thể tiếp tục ghi file cục bộ cho mục đích debug hoặc lưu trữ tại host, nhưng Collector không được tail file đó để gửi lại cùng luồng log vào backend đang nhận OTLP.

```mermaid
flowchart LR
    A[Spring Boot logger] --> B[File appender for local use]
    A --> C[OpenTelemetry appender]
    C --> D[Logs SDK]
    D --> E[OTLP]
    E --> F[Collector OTLP receiver]
    F --> G[Logs backend]
```

Trong mô hình này:

- Cấu hình appender/bridge tương thích với phiên bản OpenTelemetry Java và logging framework.
- Chỉ định một OTLP endpoint và cấu hình processor/exporter của Logs SDK.
- Nếu file vẫn được ghi, loại file đó khỏi `filelog` receiver đang export cùng backend.
- Nếu Collector còn thu stdout, kiểm tra console appender có ghi cùng event và loại trừ nguồn bị trùng.
- Kiểm tra trace context được gắn vào LogRecord khi log phát trong span hiện hành.

### 3.2. Chọn Collector đọc file

Mô hình này phù hợp khi ứng dụng đã ghi structured JSON logs ra file và nền tảng vận hành muốn Collector quản lý việc tail, parse, checkpoint và export. Khi chọn đường này, không bật thêm OTLP appender để gửi cùng logger category và cùng sự kiện đến backend đó.

```mermaid
flowchart LR
    A[Spring Boot logger] --> B[File appender]
    B --> C[JSON log file]
    C --> D[Collector filelog receiver]
    D --> E[Parse and enrich]
    E --> F[OTLP exporter]
    F --> G[Logs backend]
```

Trong mô hình này:

- Dùng định dạng structured logs ổn định, tốt nhất là JSON một event trên một dòng.
- Cấu hình `filelog` receiver đọc đúng các file cần thu thập.
- Parse timestamp, severity và attributes từ JSON theo schema của ứng dụng.
- Dùng storage/checkpoint phù hợp để receiver theo dõi offset qua lần khởi động lại.
- Không gửi cùng logger event qua OTLP appender vào cùng backend.

### 3.3. Có thể dùng cả hai nếu chia luồng rõ ràng

Hai đường có thể cùng tồn tại khi chúng thu các tập sự kiện không giao nhau. Ví dụ, appender gửi audit events đã được chọn sang một pipeline OTLP, trong khi file receiver chỉ thu log hệ thống từ một file riêng. Điều kiện là ranh giới phải rõ ràng và có thể kiểm tra.

Có thể tách theo:

- Logger category riêng, chẳng hạn `com.example.audit` và `com.example.application`.
- File path riêng, mỗi file chỉ chứa một nhóm sự kiện.
- Filter theo level hoặc marker nếu logging framework hỗ trợ và filter được áp dụng nhất quán.
- Pipeline/endpoint riêng với mục đích và retention khác nhau.

Không chỉ dựa vào tên file khác nhau nếu cả hai file đều được ghi từ cùng một appender và cùng chứa mọi event. Cũng không dựa vào việc hai pipeline export đến hai endpoint khác nhau nếu cả hai backend sau đó hợp nhất dữ liệu vào cùng một nơi.

## 4. Cấu hình Collector khi chọn OTLP appender

Khi appender gửi log record qua OTLP, Collector cần một OTLP receiver trong logs pipeline. Ví dụ cấu hình tối giản:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:

exporters:
  otlphttp/logs-backend:
    endpoint: http://logs-backend:4318

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs-backend]
```

Đây là cấu hình minh họa; cần cấu hình TLS, xác thực, retry và endpoint theo backend thực tế. Trong kiến trúc này, không khai báo cùng file ứng dụng trong `filelog` receiver của pipeline đang gửi đến cùng backend. Nếu Collector dùng nhiều logs pipeline, hãy kiểm tra receiver/exporter dùng chung có tạo đường vòng hoặc bản sao ngoài ý muốn không.

## 5. Cấu hình Collector khi chọn filelog receiver

Khi file là nguồn chính, Collector đọc file và export log records sau khi parse. Ví dụ dưới đây minh họa một file JSON, mỗi dòng là một log event:

```yaml
receivers:
  filelog/checkout:
    include:
      - /var/log/checkout/checkout.json
    start_at: end
    include_file_path: true
    operators:
      - type: json_parser
        parse_from: body
        timestamp:
          parse_from: attributes.timestamp
          layout: '%Y-%m-%dT%H:%M:%S.%L%z'
        severity:
          parse_from: attributes.level

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:

exporters:
  otlphttp/logs-backend:
    endpoint: http://logs-backend:4318

service:
  pipelines:
    logs:
      receivers: [filelog/checkout]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs-backend]
```

Ví dụ giả định file có các trường `timestamp` và `level` phù hợp với parser. Định dạng timestamp phải khớp dữ liệu thật. `filelog` receiver thuộc các distribution Collector có component này, thường là bản contrib hoặc distribution tùy chỉnh; hãy xác nhận component có trong binary/container đang triển khai.

`start_at: end` khiến receiver bắt đầu từ cuối file khi chưa có offset đã lưu, nên các dòng cũ không được đọc lại trong lần khởi tạo đầu tiên. Khi cần ingest lịch sử, có thể chọn `beginning`, nhưng phải hiểu rằng việc khởi tạo lại mà không có checkpoint có thể đọc lại dữ liệu cũ. Trong production, cấu hình storage/checkpoint bền vững nếu cần theo dõi offset qua restart.

Nếu ứng dụng ghi đồng thời JSON file và stdout, kiểm tra Collector có receiver khác đang thu stdout hay không. Một file receiver duy nhất không đảm bảo không trùng nếu cùng event còn đi qua container log receiver.

## 6. Cấu hình logging framework trong Spring Boot

Spring Boot thường dùng SLF4J facade với Logback mặc định, nhưng ứng dụng có thể dùng Log4j2 hoặc backend khác. Một logger có thể được gắn nhiều appender; vì vậy cần kiểm tra toàn bộ appender được gắn vào logger và root logger.

Ví dụ về cấu trúc có thể gây trùng:

```text
Root logger
  ├── ConsoleAppender  -> stdout -> Collector container log receiver
  ├── RollingFileAppender -> checkout.json -> Collector filelog receiver
  └── OpenTelemetry appender -> Logs SDK -> OTLP -> Collector
```

Nếu cả ba nhánh đều đưa cùng một event đến backend, một lời gọi log có thể tạo ba bản ghi. Không nên giả định chỉ có một appender vì cấu hình có thể kế thừa từ root logger hoặc được bổ sung bởi profile Spring, thư viện và cấu hình môi trường.

Trước khi bật OTLP appender:

1. Kiểm tra `logback-spring.xml`, `logback.xml` hoặc cấu hình logging framework thực tế của ứng dụng.
2. Xem appender nào được gắn vào root logger và logger category cụ thể.
3. Kiểm tra Collector/agent đang thu stdout, stderr hoặc file path nào.
4. Xác định nguồn nào sẽ được export đến backend cho từng nhóm log.
5. Loại bỏ đường thu thập trùng hoặc đặt filter sao cho hai tập event không giao nhau.

Tên class và cú pháp khai báo OpenTelemetry appender phụ thuộc integration và phiên bản. Dùng hướng dẫn đúng artifact đã cài; tránh sao chép một class appender từ phiên bản khác mà chưa xác nhận tương thích.

## 7. File rotation, checkpoint và đọc lại dữ liệu

Ngay cả khi chỉ có một `filelog` receiver, cấu hình file rotation và checkpoint có thể làm một dòng log được đọc lại hoặc bị bỏ sót. Đây là vấn đề khác với việc appender và file receiver cùng gửi một event, nhưng biểu hiện ở backend có thể giống duplicate ingestion.

Các yếu tố cần xem xét:

- **`start_at`:** quyết định vị trí bắt đầu khi receiver chưa có offset đã lưu. `beginning` có thể đọc lại toàn bộ file; `end` bắt đầu từ cuối file.
- **Checkpoint/storage:** lưu offset giúp receiver tiếp tục đọc sau restart. Nếu trạng thái lưu trữ bị xóa hoặc không bền vững, receiver có thể đọc lại dữ liệu cũ.
- **Rotation:** ứng dụng có thể rename file hiện tại và tạo file mới; receiver cần theo dõi đúng file cũ và mới.
- **Glob overlap:** hai receiver hoặc hai include patterns có thể cùng khớp một file.
- **Nhiều Collector agent:** hai instance cùng tail một shared volume có thể gửi cùng nội dung.
- **Multiline:** stack trace nhiều dòng cần được ghép thành một event; parser sai có thể tạo nhiều bản ghi hoặc tách một event thành nhiều phần.

Nếu cần đọc file bền vững qua restart, cấu hình `file_storage` extension và tham chiếu nó từ receiver theo schema của phiên bản Collector đang dùng. Đảm bảo thư mục lưu checkpoint nằm trên volume bền vững và có quyền ghi phù hợp. Không dùng cùng một file checkpoint cho các receiver không liên quan nếu cấu hình không hỗ trợ chia sẻ trạng thái đó.

## 8. Nhận diện duplicate ingestion

Để xác định hai bản ghi có phải cùng một sự kiện, cần so sánh nhiều thuộc tính thay vì chỉ so body. Một event có thể được appender serialize khác với file parser nhưng vẫn là cùng lời gọi logging ban đầu.

Các dấu hiệu hữu ích:

- Body hoặc message giống nhau.
- Timestamp event gần như trùng nhau.
- Cùng severity và logger category.
- Một bản có metadata OTLP/appender, bản còn lại có `log.file.path` hoặc thuộc tính từ file receiver.
- Hai bản xuất hiện với tần suất gần bằng nhau sau khi bật thêm pipeline.
- Trace ID/span ID giống nhau nếu cả hai đường giữ được correlation.

Có thể tạo một log event thử nghiệm với marker duy nhất trong môi trường staging, sau đó kiểm tra backend nhận bao nhiêu bản và metadata của từng bản. Không dùng dữ liệu nhạy cảm hoặc ID người dùng làm marker.

### 8.1. Không dựa vào dedup theo body

Hai log event hợp lệ có thể có cùng body, ví dụ nhiều request cùng ghi `Cache miss`. Nếu backend loại mọi bản ghi có body và timestamp gần giống nhau, nó có thể xóa nhầm sự kiện hợp lệ.

Dedup chỉ đáng tin hơn khi có một event identifier ổn định được tạo tại nguồn và được bảo toàn qua mọi đường thu thập. Ngay cả khi có identifier, backend phải hỗ trợ xử lý idempotent/dedup theo identifier đó. Đây là biện pháp bổ sung cho tình huống đặc biệt, không thay thế việc thiết kế pipeline không chồng lấn.

## 9. Chia luồng có chủ đích mà không trùng

Nếu cần dùng appender và file receiver cùng lúc, hãy chia theo tập event rõ ràng. Ví dụ:

| Nhóm log | Nguồn chính | Đường thu thập |
|---|---|---|
| Audit events | Logger category `com.example.audit` | OpenTelemetry appender đến OTLP |
| Application diagnostics | File `checkout-app.json` | Collector `filelog` receiver |
| Access logs từ proxy | File riêng của ingress/proxy | Collector `filelog` receiver riêng |

Trong ví dụ, audit events không được ghi vào file mà receiver diagnostics đang đọc; nếu chúng vẫn được ghi vào cùng file thì phân tách theo logger name ở phía appender không đủ để ngăn file receiver thu lại. Tương tự, filter ở Collector phải được áp dụng trước khi export và phải dựa trên metadata có thể phân biệt chắc chắn.

Không dùng filter severity đơn giản nếu cả hai đường vẫn nhận cùng level. Ví dụ appender chỉ gửi `ERROR` còn file receiver thu tất cả mức log thì mọi `ERROR` vẫn bị trùng. Cần phân chia event bằng logger category, marker, file riêng hoặc routing key không giao nhau.

## 10. Checklist xác minh cấu hình

Trước khi triển khai production:

1. Liệt kê mọi appender của root logger và logger category quan trọng.
2. Liệt kê mọi Collector receiver/agent đang thu stdout, stderr và file.
3. Vẽ luồng của một event từ lời gọi logging đến backend.
4. Chọn một đường chính cho mỗi nhóm event.
5. Kiểm tra include patterns không chồng lấn và không có nhiều agent tail cùng file.
6. Kiểm tra `start_at`, checkpoint storage và file rotation.
7. Phát một marker test duy nhất trong staging và đếm số bản ghi ở backend.
8. So sánh Resource, scope, logger name, file path, timestamp và trace context của bản ghi.
9. Tắt lần lượt từng đường thu thập để xác định nguồn tạo duplicate.
10. Sau khi sửa, kiểm tra cả log thường, exception stack trace và multiline logs.

## 11. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mỗi log xuất hiện hai lần sau khi bật appender | Appender OTLP và Collector filelog cùng thu một file | Chọn một đường hoặc chia tập event không giao nhau |
| Log xuất hiện nhiều hơn hai lần | Đồng thời thu file, stdout và OTLP | Kiểm tra toàn bộ appender và Collector receivers |
| Duplicate chỉ xuất hiện sau Collector restart | `start_at: beginning` hoặc checkpoint không bền vững | Dùng storage/checkpoint phù hợp và kiểm tra offset |
| Duplicate khi rotation | Nhiều glob/receiver cùng theo dõi file cũ và file mới | Rà soát include patterns, rotation và ownership |
| Bản appender có trace ID nhưng bản file không có | File format không ghi trace context hoặc parser không map trường | Chọn một nguồn chính hoặc bổ sung JSON fields có kiểm soát |
| Filter không loại được bản trùng | Filter dựa trên level nhưng cả hai đường vẫn thu cùng level | Phân chia theo logger, marker hoặc file riêng |
| Một log multiline thành nhiều record | Parser chưa ghép stack trace | Cấu hình multiline operator theo format thực tế |

## 12. Quy trình triển khai trong Java/Spring Boot

1. Xác định logging framework và toàn bộ appender đang hoạt động theo từng Spring profile.
2. Xác định Collector/agent đang thu những file và stream stdout/stderr nào.
3. Chọn OTLP appender hoặc file collection làm đường chính cho mỗi nhóm log.
4. Nếu chọn appender, loại cùng file/stream khỏi Collector receiver gửi đến backend đó.
5. Nếu chọn file collection, không bật appender OTLP cho cùng logger events và cùng backend.
6. Nếu cần cả hai, tách theo logger category, marker hoặc file riêng với filter không giao nhau.
7. Cấu hình file rotation, `start_at`, checkpoint và multiline parsing.
8. Dùng marker test trong staging để xác nhận mỗi event chỉ được ingest một lần.
9. Kiểm tra trace correlation, Resource, scope, severity và body sau khi chọn pipeline.
10. Ghi lại pipeline owner cho từng nhóm log để tránh duplicate khi thay đổi deployment.

## 13. Những điểm cần ghi nhớ

- OTLP appender và Collector `filelog` receiver là hai đường độc lập có thể cùng thu một log event.
- Ghi file để lưu cục bộ vẫn có thể được giữ khi dùng appender, miễn Collector không gửi lại cùng file vào backend đó.
- Nếu chọn file collection, không bật OTLP appender cho cùng tập event và cùng backend.
- Có thể dùng cả hai khi chia nhóm event bằng logger, marker hoặc file riêng và bảo đảm các tập không giao nhau.
- Kiểm tra cả stdout/stderr vì console appender cũng có thể được Collector thu lại.
- `start_at`, checkpoint, file rotation, glob overlap và nhiều agent có thể gây đọc lại hoặc thu trùng.
- Không dedup chỉ theo body/timestamp vì có thể loại nhầm các event hợp lệ.
- Xác minh bằng marker test và metadata của bản ghi tại backend trước khi triển khai rộng.
