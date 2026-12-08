# Khởi động lại và quan sát sự khác biệt giữa bộ nhớ tạm với lưu trữ bền vững

Một trace xuất hiện trong Jaeger UI chưa có nghĩa dữ liệu sẽ còn sau khi Jaeger khởi động lại. Kết quả phụ thuộc vào storage backend và nơi backend đó ghi dữ liệu. Với cấu hình all-in-one mặc định, Jaeger v2 lưu trace trong RAM; khi process dừng, dữ liệu biến mất. Khi dùng Badger và lưu thư mục dữ liệu trên volume bền vững, trace có thể được đọc lại sau khi process hoặc container được tạo lại.

Bài thực hành này dựng hai môi trường cục bộ để so sánh. Môi trường thứ nhất dùng memory storage mặc định. Môi trường thứ hai dùng Badger với Docker named volume. Cùng một công cụ tạo trace sẽ gửi dữ liệu trước khi restart; sau đó kiểm tra Jaeger UI để xác nhận dữ liệu còn hay mất.

Phạm vi thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**: Jaeger v2 là backend truy vết phân tán nhận trace qua OpenTelemetry/OTLP, chạy pipeline tiếp nhận và xử lý, lưu trữ và phục vụ truy vấn. Bài tập tập trung vào vòng đời dữ liệu tại máy phát triển, không nhằm thay thế thiết kế storage, backup hoặc high availability cho production.

## 1. Hiểu đúng vòng đời process và vòng đời dữ liệu

Có hai vòng đời cần phân biệt:

- **Vòng đời process/container:** Jaeger có thể dừng, restart hoặc được tạo lại khi image hay cấu hình thay đổi.
- **Vòng đời storage:** dữ liệu có thể nằm trong RAM của process, trong filesystem của container, trong Docker volume hoặc trong một storage service bên ngoài.

Nếu storage chỉ nằm trong RAM, restart process làm mất trace. Nếu storage ghi vào filesystem bên ngoài vòng đời container và filesystem đó vẫn còn, process mới có thể đọc lại dữ liệu. Chỉ gắn một volume vào container chưa đủ để bảo đảm tính bền vững: cấu hình Jaeger phải ghi đúng vào đường dẫn được mount.

### 1.1. Memory storage

Cấu hình all-in-one mặc định của Jaeger v2 sử dụng storage trong bộ nhớ tạm thời. Đây là cách nhanh nhất để chạy Jaeger trên máy cá nhân, nhưng dữ liệu không được ghi thành kho lưu trữ bền vững.

| Sự kiện | Kết quả với memory storage |
|---|---|
| Đóng tab Jaeger UI | Trace vẫn ở trong RAM nếu process còn chạy |
| Restart process/container | Trace đã lưu trong RAM bị mất |
| Xóa và tạo lại container | Trace cũ không còn |
| Máy chủ hoặc Docker Desktop khởi động lại | Trace trong RAM không còn |
| Tăng số replica | Mỗi process có vùng nhớ riêng; các replica không tự chia sẻ trace |

Điểm cần quan sát là việc đóng trình duyệt không làm mất trace. Dữ liệu mất khi process Jaeger dừng hoặc storage trong RAM được khởi tạo lại.

### 1.2. Badger storage

Badger là cơ sở dữ liệu key-value nhúng, lưu dữ liệu trên filesystem cục bộ. Jaeger v2 tích hợp Badger nên có thể dùng mà không cần triển khai database riêng. Khi cấu hình Badger với chế độ không ephemeral và thư mục dữ liệu được giữ lại, dữ liệu có thể tồn tại qua process restart.

Badger có các giới hạn quan trọng:

- Phù hợp với triển khai một node; không mở rộng ngang bằng cách cho nhiều Jaeger node cùng ghi một kho Badger cục bộ.
- Jaeger v2 chỉ hỗ trợ dùng Badger trực tiếp trong cấu hình all-in-one hoặc thông qua remote storage component; không thể tách collector và query thành hai process độc lập rồi cùng truy cập trực tiếp một backend Badger.
- Cần quản lý quyền ghi filesystem, dung lượng đĩa, TTL, backup và phục hồi.

Đây là lựa chọn hữu ích cho bài thực hành hoặc một triển khai nhỏ cần giữ trace qua lần restart. Nó không thay thế storage phân tán khi cần HA hay mở rộng nhiều node. [Tài liệu Badger của Jaeger v2](https://www.jaegertracing.io/docs/2.23/storage/badger/).

### 1.3. Volume quyết định dữ liệu có còn sau khi tạo lại container hay không

Docker container có filesystem riêng. Dữ liệu ghi vào lớp filesystem có thể mất khi container bị xóa và tạo lại. Docker volume có vòng đời độc lập với container; named volume vẫn còn sau khi container bị xóa, trừ khi người vận hành yêu cầu xóa volume.

Trong bài này, đường dẫn Badger bên trong container sẽ được mount vào named volume:

~~~text
Jaeger process
    |
    +-- Badger keys   -> /var/lib/jaeger/badger/keys
    |
    +-- Badger values -> /var/lib/jaeger/badger/values
                              |
                              v
                    Docker named volume
                              |
                              v
                   Host disk / Docker storage
~~~

Cấu hình storage và volume phải khớp nhau. Nếu Badger ghi vào /tmp/jaeger nhưng volume lại mount ở /var/lib/jaeger, dữ liệu sẽ không được giữ trong volume đó.

## 2. Chuẩn bị môi trường thực hành

Cần có:

- Docker Engine hoặc Docker Desktop đang chạy.
- Docker Compose plugin.
- Kết nối để tải image Jaeger v2.
- Công cụ gửi trace qua OTLP. Bài này dùng **telemetrygen** của OpenTelemetry Collector Contrib.

Cài telemetrygen bằng Go:

~~~bash
go install github.com/open-telemetry/opentelemetry-collector-contrib/cmd/telemetrygen@latest
~~~

Mở terminal mới nếu thư mục cài đặt binary chưa có trong PATH. Xác nhận công cụ hoạt động:

~~~bash
telemetrygen traces --help
~~~

telemetrygen tạo trace thử nghiệm và gửi qua OTLP. Dùng OTLP/gRPC trên cổng 4317 để tránh phải cấu hình HTTP path. Tùy chọn **--service** đặt tên service để dễ tìm trong Jaeger UI. [Hướng dẫn telemetrygen](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen).

Các ví dụ dưới đây dùng image Jaeger v2.23.0 để kết quả có thể tái lập. Khi đổi phiên bản, hãy kiểm tra lại cấu hình storage và các component được đóng gói trong image. [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/).

## 3. Thí nghiệm A: xác nhận memory storage mất dữ liệu sau restart

Khởi chạy Jaeger all-in-one với cấu hình mặc định:

~~~bash
docker run -d --name jaeger-memory -p 16686:16686 -p 4317:4317 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Chờ container khởi động rồi gửi một số trace:

~~~bash
telemetrygen traces --otlp-endpoint localhost:4317 --otlp-insecure --traces 3 --service jaeger-memory-restart-lab
~~~

Mở **http://localhost:16686**. Trong danh sách service, chọn **jaeger-memory-restart-lab**, tìm trace mới và mở một trace để xác nhận span đã được lưu trong Jaeger. Ghi lại một Trace ID hoặc thời điểm gửi để so sánh sau restart.

Kiểm tra container đang chạy:

~~~bash
docker ps --filter name=jaeger-memory
docker logs --tail 50 jaeger-memory
~~~

Restart container:

~~~bash
docker restart jaeger-memory
~~~

Đợi Jaeger sẵn sàng, sau đó tải lại UI và tìm service **jaeger-memory-restart-lab** trong khoảng thời gian phù hợp. Trace đã gửi trước restart sẽ không còn trong memory storage. Nếu cần xác nhận đường gửi vẫn hoạt động, gửi một batch mới bằng telemetrygen; trace mới sẽ xuất hiện.

Kết quả mong đợi:

| Thời điểm | Kết quả |
|---|---|
| Sau khi gửi trace lần đầu | Trace xuất hiện trong UI |
| Trước khi restart | Có thể tìm Trace ID đã ghi lại |
| Sau khi restart | Trace cũ biến mất |
| Sau khi gửi batch mới | Trace mới xuất hiện |

Kết quả này cho thấy UI và receiver có thể hoạt động bình thường trong khi dữ liệu lịch sử không được giữ lại. Đây là hành vi đúng của memory storage, không phải lỗi truy vấn.

Dọn container thử nghiệm trước khi chạy thí nghiệm tiếp theo:

~~~bash
docker rm -f jaeger-memory
~~~

## 4. Thí nghiệm B: cấu hình Badger để giữ trace trên volume

Trong một thư mục làm việc mới, tạo hai file: **jaeger.yaml** và **compose.yaml**. File cấu hình Jaeger sẽ chỉ định Badger ghi vào /var/lib/jaeger/badger; Compose mount named volume vào đúng đường dẫn đó.

### 4.1. Tạo cấu hình Jaeger

Nội dung file **jaeger.yaml**:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local:
        badger:
          directories:
            keys: /var/lib/jaeger/badger/keys
            values: /var/lib/jaeger/badger/values
          ephemeral: false
          ttl:
            spans: 168h

  jaeger_query:
    storage:
      traces: local
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Các phần chính:

- **jaeger_storage.backends.local.badger** khai báo backend Badger có tên local.
- **directories.keys** và **directories.values** chỉ định nơi lưu index/key và dữ liệu span.
- **ephemeral: false** yêu cầu Badger dùng lưu trữ filesystem bền vững thay vì vùng tạm thời.
- **ttl.spans: 168h** đặt thời gian tồn tại của span là bảy ngày. Trace cũ có thể hết hạn theo TTL ngay cả khi volume còn nguyên.
- **jaeger_query.storage.traces: local** khiến Query đọc từ backend local.
- **jaeger_storage_exporter.trace_storage: local** khiến pipeline ghi vào cùng backend.

Cấu hình này dựa trên sample Badger của Jaeger v2.23.0. Tên backend trong phần Query và exporter phải khớp với tên khai báo trong jaeger_storage. [Sample cấu hình Badger v2.23.0](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-badger.yaml).

### 4.2. Tạo Docker Compose với named volume

Nội dung file **compose.yaml**:

~~~yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    command: ["--config", "/etc/jaeger/jaeger.yaml"]
    ports:
      - "16686:16686"
      - "4317:4317"
      - "4318:4318"
    volumes:
      - ./jaeger.yaml:/etc/jaeger/jaeger.yaml:ro
      - jaeger-data:/var/lib/jaeger
    restart: unless-stopped

volumes:
  jaeger-data:
~~~

Mount đầu tiên đưa cấu hình vào container ở chế độ chỉ đọc. Mount thứ hai đưa named volume jaeger-data vào thư mục chứa dữ liệu Badger. Container có thể được tạo lại mà volume vẫn tồn tại.

Khởi chạy:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail 100 jaeger
~~~

Kiểm tra log để xác nhận Jaeger đã nạp cấu hình, khởi tạo Badger và mở receiver. Nếu container thoát ngay, kiểm tra lỗi parse YAML, tên component, đường dẫn và quyền ghi của volume.

### 4.3. Gửi trace và xác nhận trước restart

Gửi trace với tên service riêng để phân biệt thí nghiệm:

~~~bash
telemetrygen traces --otlp-endpoint localhost:4317 --otlp-insecure --traces 5 --service jaeger-badger-restart-lab
~~~

Mở **http://localhost:16686**, tìm service **jaeger-badger-restart-lab** và mở một trace. Ghi lại Trace ID cùng thời điểm gửi. Chờ exporter hoàn thành và xác nhận trace đã xuất hiện trong UI trước khi restart.

Kiểm tra container và volume:

~~~bash
docker compose ps
docker volume ls
~~~

Tên volume thực tế thường được Compose thêm tiền tố theo project. Không cần biết đường dẫn vật lý của Docker Desktop để xác nhận volume được khai báo và gắn vào service; có thể xem chi tiết mount bằng Docker Desktop hoặc lệnh inspect của Docker.

### 4.4. Restart process và kiểm tra lại trace

Restart service:

~~~bash
docker compose restart jaeger
docker compose logs --tail 100 jaeger
~~~

Đợi endpoint sẵn sàng rồi mở lại Jaeger UI. Tìm **jaeger-badger-restart-lab** và Trace ID đã ghi. Trace phải còn nếu dữ liệu đã được ghi thành công, Badger mở lại đúng thư mục và volume không bị xóa.

Tiếp tục thử nghiệm với việc xóa container nhưng giữ volume:

~~~bash
docker compose down
docker compose up -d
~~~

Lệnh **docker compose down** xóa container và network của project nhưng giữ named volume. Sau khi service khởi động lại, trace cũ vẫn có thể truy vấn từ Badger trên volume đó.

| Thao tác | Memory mặc định | Badger + named volume |
|---|---|---|
| Gửi trace và mở UI | Trace xuất hiện | Trace xuất hiện |
| Restart container | Trace cũ mất | Trace cũ còn |
| Xóa và tạo lại container | Trace cũ mất | Trace cũ còn nếu giữ volume |
| Xóa volume | Không áp dụng cho RAM | Dữ liệu Badger bị xóa |
| Hết thời hạn TTL | Memory bị thay thế theo giới hạn lưu trữ | Span có thể hết hạn theo TTL |

## 5. Thử nghiệm xóa volume và hiểu giới hạn của persistence

Sau khi đã xác nhận trace tồn tại qua restart, có thể thử xóa volume để thấy ranh giới lưu trữ. **Lệnh sau xóa dữ liệu volume của project Compose:**

~~~bash
docker compose down -v
~~~

Khi chạy lại:

~~~bash
docker compose up -d
~~~

Jaeger khởi tạo một kho Badger mới, vì vậy trace cũ không còn. Đây là thao tác reset dữ liệu có chủ đích; không dùng lệnh này khi cần giữ trace.

Một named volume giúp dữ liệu sống lâu hơn container, nhưng không tự tạo bản sao lưu. Nếu xóa volume, Docker data root bị hỏng, ổ đĩa mất hoặc máy phát triển bị mất, dữ liệu vẫn có thể mất. Đối với dữ liệu quan trọng, cần quy trình backup/restore và storage có độ sẵn sàng phù hợp. Badger là storage cục bộ một node, không phải kho phân tán.

### 5.1. Phân biệt restart, recreate và xóa volume

| Thao tác | Container | Named volume | Trace trong Badger |
|---|---|---|---|
| **docker compose restart** | Khởi động lại container hiện tại | Giữ nguyên | Còn |
| **docker compose down** rồi **up -d** | Xóa và tạo lại container | Giữ nguyên | Còn |
| **docker compose down -v** | Xóa container | Xóa volume của project | Mất |
| Xóa volume bằng Docker CLI | Không nhất thiết xóa container ngay | Xóa volume | Mất hoặc Jaeger không thể mở lại kho |
| Mất filesystem/host disk | Có thể mất container | Volume có thể mất | Có thể mất |

Với memory storage, mọi lần process được khởi tạo mới đều bắt đầu với vùng nhớ rỗng. Với Badger, việc tạo lại process không làm mất dữ liệu nếu process mới đọc đúng thư mục cũ và dữ liệu chưa hết TTL.

## 6. Kiểm tra cấu hình và dữ liệu khi kết quả khác mong đợi

Nếu trace vẫn biến mất khi dùng Badger, hãy kiểm tra lần lượt từ cấu hình tới filesystem:

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
|---|---|---|
| Jaeger không khởi động | YAML sai cấu trúc hoặc component không có trong image | Xem **docker compose logs jaeger**, đối chiếu sample cấu hình cùng phiên bản |
| Báo lỗi không ghi được Badger | Container không có quyền ghi thư mục | Kiểm tra user/UID của image và quyền trên volume hoặc bind mount |
| UI mở được nhưng không có trace | SDK không gửi, endpoint sai hoặc sampler loại span | Kiểm tra telemetrygen, cổng 4317, log và traces pipeline |
| Trace có trước restart nhưng mất sau recreate | Badger ghi vào đường dẫn không nằm trong volume | Đối chiếu directories.keys, directories.values với mount path |
| Trace mất sau down rồi up | Volume bị xóa hoặc project Compose thay đổi tên volume | Kiểm tra docker volume ls, tên project và lệnh đã chạy |
| Trace biến mất sau vài ngày | Span đã hết TTL | Kiểm tra ttl.spans và thời điểm gửi |
| Jaeger mở kho mới hoặc lỗi lock | Nhiều process cùng mở một kho Badger hoặc dữ liệu bị hỏng | Chỉ chạy một owner cho thư mục Badger; dừng process khác và điều tra filesystem |
| Trace mới xuất hiện nhưng trace cũ không còn | Đang truy vấn sai khoảng thời gian hoặc service | Mở rộng time range, tìm theo Trace ID và kiểm tra service name |

### 6.1. Quyền filesystem

Badger cần quyền đọc/ghi đối với cả thư mục keys và values. Khi chạy container bằng user không phải root, volume có thể được tạo với owner không phù hợp. Dấu hiệu thường gặp là lỗi permission denied khi Jaeger khởi tạo hoặc ghi dữ liệu.

Cách xử lý:

1. Đọc log để xác định đường dẫn bị từ chối.
2. Xác định UID/GID mà image chạy.
3. Cấp quyền sở hữu hoặc quyền ghi tối thiểu cho đúng thư mục volume.
4. Khởi động lại và gửi một trace mới để xác minh.

Tránh khắc phục bằng cách cấp quyền ghi rộng cho mọi user. Nếu dùng bind mount trên Windows, kiểm tra quyền chia sẻ thư mục trong Docker Desktop; với named volume, kiểm tra owner và quyền bên trong volume theo user của container. [Troubleshooting Badger permissions](https://www.jaegertracing.io/docs/2.23/storage/badger/).

### 6.2. Đảm bảo trace đã được ghi trước khi restart

Một lệnh tạo trace kết thúc không nhất thiết là bằng chứng backend đã ghi dữ liệu xuống filesystem. Trong bài thực hành, hãy chờ log exporter không còn lỗi, xác nhận trace xuất hiện trong UI và ghi lại Trace ID trước khi restart.

Khi hệ thống production cần bảo đảm chặt chẽ thời điểm một span được xem là đã lưu, cần đọc tài liệu Data Durability của Jaeger v2 và cấu hình queue/acknowledgement của storage exporter phù hợp. Ví dụ, queue có thể xác nhận khi span mới được đưa vào queue; cấu hình chờ kết quả ghi storage sẽ có ngữ nghĩa khác. Không nên suy ra durability chỉ từ việc OTLP client nhận được phản hồi. [Jaeger v2 — Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/).

## 7. TTL, retention và backup

Dữ liệu còn trên volume không có nghĩa sẽ được giữ vô thời hạn. TTL xác định khoảng thời gian span được lưu. Trong cấu hình bài thực hành, **168h** tương ứng bảy ngày. Khi TTL hết, span có thể bị dọn khỏi storage trong quá trình bảo trì dữ liệu.

Cần phân biệt:

- **Persistence:** dữ liệu sống qua restart hoặc recreate process/container.
- **Retention/TTL:** thời gian backend giữ dữ liệu trước khi hết hạn.
- **Backup:** bản sao độc lập có thể dùng để phục hồi sau khi volume hoặc host bị mất.
- **High availability:** khả năng tiếp tục phục vụ khi một node hoặc thành phần bị lỗi.

Badger cung cấp persistence cục bộ qua filesystem, nhưng không tự cung cấp backup hay HA. Đối với triển khai nhiều node, lưu lượng lớn hoặc yêu cầu phục hồi nghiêm ngặt, chọn backend phân tán được Jaeger hỗ trợ và thiết kế retention, backup, restore cùng giám sát dung lượng. [Jaeger v2 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/).

## 8. Bài tập mở rộng

Sau khi hoàn thành hai thí nghiệm, thực hiện thêm các bài tập sau:

1. Đổi TTL từ bảy ngày xuống một giờ, gửi trace mới và xác định cách TTL ảnh hưởng tới khả năng truy vấn sau thời gian lưu.
2. Thay named volume bằng bind mount vào một thư mục cụ thể trên máy, rồi kiểm tra dữ liệu có còn khi recreate container.
3. Tạo hai project Compose với hai volume khác nhau để chứng minh hai kho Badger độc lập.
4. Thử đổi tên volume hoặc thư mục mount trong khi giữ nguyên cấu hình Jaeger; quan sát vì sao process có thể mở một kho mới.
5. Tạo bản sao lưu khi Jaeger đã dừng, khởi tạo volume mới từ bản sao và xác nhận trace có thể truy vấn sau phục hồi.
6. So sánh hành vi của Badger một node với một backend phân tán khi cần nhiều replica collector/query.

Với bài tập backup, hãy dừng Jaeger trước khi sao chép thư mục Badger để tránh sao chép dữ liệu đang được ghi. Trong hệ thống thực tế, sử dụng quy trình snapshot hoặc backup được backend hỗ trợ và kiểm tra khả năng restore định kỳ.

## 9. Checklist hoàn thành

- [ ] Đã chạy Jaeger v2 all-in-one với memory storage mặc định.
- [ ] Đã gửi trace OTLP và tìm thấy trace trong Jaeger UI.
- [ ] Đã restart Jaeger và xác nhận trace memory cũ biến mất.
- [ ] Đã cấu hình Badger với **ephemeral: false**.
- [ ] Đã mount thư mục Badger vào Docker named volume.
- [ ] Đã gửi trace mới và ghi lại Trace ID trước restart.
- [ ] Đã restart container và xác nhận trace Badger vẫn còn.
- [ ] Đã recreate container bằng **docker compose down** rồi **up -d** và xác nhận volume còn dữ liệu.
- [ ] Đã hiểu **docker compose down -v** xóa volume và dữ liệu.
- [ ] Đã kiểm tra TTL, quyền filesystem và giới hạn single-node của Badger.
- [ ] Đã phân biệt persistence, retention, backup và high availability.

## Tài liệu tham khảo

- [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2 — Badger Storage](https://www.jaegertracing.io/docs/2.23/storage/badger/)
- [Jaeger v2 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23.0 — Sample Badger configuration](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-badger.yaml)
- [OpenTelemetry Collector Contrib — telemetrygen](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen)
- [Jaeger v2 — Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
