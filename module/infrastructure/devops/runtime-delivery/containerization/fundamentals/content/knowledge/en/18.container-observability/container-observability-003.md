# Logging driver và giới hạn khả năng truy xuất log theo driver

Trong chương **Quan sát trạng thái, log và dấu vết vận hành**, bài học này giải thích cách Docker chuyển nội dung stdout và stderr của container tới logging driver, cách lựa chọn nơi lưu hoặc chuyển tiếp log và vì sao khả năng đọc lại log bằng Docker phụ thuộc vào driver đang sử dụng. Người vận hành cần hiểu sự khác biệt giữa log được giữ cục bộ, log được gửi tới hệ thống tập trung và log không được lưu; từ đó thiết kế truy xuất, retention, rotation và xử lý sự cố phù hợp.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Logging driver là một phần của runtime delivery: nó quyết định log container đi đâu, có thể truy vấn bằng công cụ nào, giữ được bao lâu và điều gì xảy ra khi backend log chậm hoặc mất kết nối.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích luồng stdout/stderr từ tiến trình container tới logging driver.
- Phân biệt logging driver mặc định của daemon với driver cấu hình riêng cho từng container.
- So sánh json-file, local, journald và các remote logging driver phổ biến.
- Xác định driver nào hỗ trợ đọc log qua docker logs.
- Giải thích dual logging cache và giới hạn của bản cache cục bộ.
- Cấu hình driver và log options bằng Docker CLI, daemon configuration và Compose.
- Thiết kế rotation, retention và delivery mode phù hợp với workload.
- Phân biệt blocking mode với non-blocking mode và đánh đổi khi buffer đầy.
- Truy vấn log bằng Docker, system journal hoặc hệ thống log tập trung.
- Chẩn đoán trường hợp container chạy bình thường nhưng docker logs không trả dữ liệu.
- Tránh làm lộ secret qua log options, labels, environment hoặc log message.

## 1. Luồng log của một container

Docker logging driver nhận nội dung mà tiến trình chính của container ghi vào stdout và stderr. Runtime chuyển dữ liệu này tới driver được cấu hình, sau đó driver lưu cục bộ hoặc gửi tới backend khác.

~~~mermaid
flowchart LR
    A["Ứng dụng trong container"] --> B["stdout / stderr"]
    B --> C["Container runtime / Docker Engine"]
    C --> D["Logging driver"]
    D --> E["Lưu cục bộ"]
    D --> F["Host journal"]
    D --> G["Remote log backend"]
    E --> H["docker logs nếu driver hỗ trợ đọc"]
    F --> I["journalctl / công cụ hệ thống"]
    G --> J["UI / API / truy vấn tập trung"]
~~~

Docker không tự động thu thập mọi file log mà ứng dụng ghi vào filesystem. Nếu ứng dụng ghi vào /var/log/app/app.log, nội dung đó không tự xuất hiện trong docker logs chỉ vì file nằm trong container. Muốn thu thập, ứng dụng có thể ghi log ra stdout/stderr, hoặc một agent/sidecar được thiết kế để đọc file và chuyển tiếp.

Luồng log có thể bị giới hạn ở nhiều điểm:

- Ứng dụng không ghi thông tin ra stdout/stderr.
- Driver không lưu log hoặc không hỗ trợ đọc lại qua Docker API.
- Backend từ xa không sẵn sàng hoặc từ chối dữ liệu.
- Buffer đầy khiến log bị chặn hoặc bị loại bỏ tùy delivery mode.
- Rotation hoặc retention đã xóa phần log cũ.
- Quyền truy cập hoặc filter ở backend làm người vận hành không nhìn thấy bản ghi.
- Container đã bị xóa và log cục bộ không còn tồn tại.

Vì vậy, trước khi điều tra bằng docker logs, cần xác định container dùng driver nào và log được lưu ở đâu.

## 2. Logging driver là gì?

Logging driver là thành phần Docker Engine dùng để chuyển tiếp log container tới nơi lưu trữ hoặc hệ thống thu thập. Driver được cấu hình ở hai cấp:

1. **Cấp daemon:** đặt driver mặc định cho các container mới do daemon quản lý.
2. **Cấp container:** chỉ định driver riêng khi tạo container; cấu hình này ghi đè mặc định của daemon.

Kiểm tra driver mặc định mà daemon báo cáo:

~~~bash
docker info --format '{{.LoggingDriver}}'
~~~

Lệnh trên cho biết default logging driver của daemon đang được CLI kết nối. Nó không chứng minh mọi container hiện có đều dùng driver đó, vì một container có thể được tạo với override riêng.

Kiểm tra driver của một container:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api
~~~

Xem cả log options đã lưu:

~~~bash
docker inspect --format '{{json .HostConfig.LogConfig}}' api
~~~

Cấu hình này thuộc container đã tạo. Thay đổi default của daemon không tự chuyển driver cho các container đang chạy.

## 3. Các logging driver thường gặp

Docker hỗ trợ nhiều driver. Tên và khả năng cụ thể phụ thuộc phiên bản Engine, nền tảng và plugin đã cài.

| Driver | Nơi nhận log | Khả năng truy xuất điển hình |
|---|---|---|
| json-file | File JSON do Docker quản lý trên host | Hỗ trợ docker logs |
| local | Định dạng lưu cục bộ tối ưu do Docker quản lý | Hỗ trợ docker logs |
| journald | Systemd journal trên Linux | Hỗ trợ đọc qua Docker và truy vấn bằng journalctl |
| syslog | Syslog daemon hoặc endpoint syslog | Thường cần dual logging cache hoặc truy vấn ở syslog backend |
| fluentd | Fluentd collector | Thường cần dual logging cache hoặc truy vấn Fluentd backend |
| gelf | Graylog Extended Log Format endpoint | Truy vấn ở hệ thống nhận GELF; Docker logs phụ thuộc cache |
| awslogs | Amazon CloudWatch Logs | Truy vấn bằng CloudWatch; Docker logs phụ thuộc cache |
| splunk | Splunk HTTP Event Collector | Truy vấn bằng Splunk; Docker logs phụ thuộc cache |
| gcplogs | Google Cloud Logging | Truy vấn bằng Cloud Logging; Docker logs phụ thuộc cache |
| none | Không lưu log qua Docker logging driver | Không có log để đọc bằng Docker |

Các driver remote khác có thể có trong bản Docker Engine cụ thể. Cần kiểm tra tài liệu đúng phiên bản và cấu hình daemon đang chạy.

### Chọn driver theo nơi cần truy xuất

- Nếu cần lệnh docker logs hoạt động trực tiếp, chọn driver hỗ trợ đọc lại như json-file, local hoặc journald.
- Nếu tổ chức đã có hệ thống log tập trung, remote driver có thể chuyển log trực tiếp tới backend.
- Nếu dùng remote driver nhưng vẫn cần docker logs để xử lý sự cố tại host, kiểm tra dual logging cache.
- Nếu không cần log container và đã có phương án thu thập khác được xác nhận, none có thể được cân nhắc; phải hiểu rằng Docker sẽ không cung cấp log container qua driver này.

Không chọn driver chỉ dựa trên tên hoặc nơi lưu. Cần kiểm tra retention, khả năng tìm kiếm, xác thực, mã hóa, giới hạn throughput và quy trình vận hành của backend.

## 4. json-file: log JSON cục bộ

json-file là driver phổ biến và thường là mặc định của Docker Engine nếu daemon chưa được cấu hình driver khác. Mỗi bản ghi được lưu theo định dạng JSON, thường có nội dung log, stream và timestamp.

Ưu điểm:

- Tích hợp trực tiếp với docker logs.
- Dễ dùng trong môi trường phát triển và host đơn lẻ.
- Không cần triển khai log collector bên ngoài để bắt đầu.
- Có thể cấu hình rotation theo kích thước và số file.

Giới hạn:

- Log nằm trên host nơi Docker daemon chạy.
- Không tự cung cấp tìm kiếm tập trung trên nhiều host.
- Nếu không cấu hình rotation, file có thể tăng không giới hạn.
- File nội bộ do Docker quản lý; không nên chỉnh sửa trực tiếp.
- Xóa container có thể làm mất log cục bộ gắn với container.

Đọc log:

~~~bash
docker logs api
docker logs --tail 200 api
docker logs --since 15m api
docker logs --timestamps api
docker logs --follow api
~~~

Một số tùy chọn thường dùng:

- --tail: giới hạn số dòng cuối.
- --since: chỉ lấy log sau một mốc thời gian hoặc khoảng tương đối.
- --until: giới hạn tới một mốc thời gian.
- --timestamps: hiển thị timestamp.
- --follow hoặc -f: theo dõi log mới.
- --details: hiển thị metadata bổ sung nếu driver và cấu hình có cung cấp.

### Cấu hình rotation cho json-file

Không nên để file log tăng vô hạn trên host production. Ví dụ cấu hình daemon:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "5",
    "compress": "true"
  }
}
~~~

Các giá trị trong log-opts của daemon configuration cần được viết dưới dạng chuỗi. max-size giới hạn kích thước mỗi file log trước khi rotate; max-file giới hạn số file giữ lại; compress cho phép nén file đã rotate nếu driver/phiên bản hỗ trợ tùy chọn đó.

Sau khi sửa daemon configuration, cần khởi động lại Docker daemon để cấu hình mặc định mới có hiệu lực với container được tạo sau đó. Các container hiện có không tự chuyển sang cấu hình mới; cần recreate container nếu muốn áp dụng driver/options mới.

## 5. local: driver lưu cục bộ tối ưu

local là driver lưu log cục bộ theo định dạng tối ưu cho Docker, có cơ chế rotation và nén nhằm hạn chế dung lượng log tăng không kiểm soát. Đây thường là lựa chọn phù hợp khi muốn lưu log trên host và tiếp tục dùng docker logs.

Ví dụ tạo container:

~~~bash
docker run -d \
  --name api-local \
  --log-driver local \
  nginx:alpine
~~~

Đọc log:

~~~bash
docker logs --tail 100 api-local
~~~

Có thể cấu hình giới hạn dung lượng bằng log options được hỗ trợ, ví dụ:

~~~bash
docker run -d \
  --name api-local \
  --log-driver local \
  --log-opt max-size=20m \
  --log-opt max-file=5 \
  nginx:alpine
~~~

Driver local được thiết kế để lưu log hiệu quả trên host, nhưng log vẫn là dữ liệu cục bộ. Nó không tự gửi log sang hệ thống tập trung và không thay thế backup hoặc retention policy của tổ chức.

Không truy cập hoặc sửa trực tiếp file nội bộ trong thư mục Docker để tìm log. Hãy dùng docker logs và các API được hỗ trợ để tránh phụ thuộc cấu trúc lưu trữ nội bộ.

## 6. journald: lưu trong systemd journal

Driver journald gửi log container tới systemd journal trên Linux host. Đây là lựa chọn hữu ích khi máy chủ đã dùng journald làm nơi tập trung log hệ thống.

Tạo container:

~~~bash
docker run -d \
  --name api-journal \
  --log-driver journald \
  nginx:alpine
~~~

Đọc qua Docker:

~~~bash
docker logs api-journal
~~~

Truy vấn journal trên host:

~~~bash
journalctl CONTAINER_NAME=api-journal
~~~

Có thể dùng container ID để lọc chính xác hơn:

~~~bash
journalctl CONTAINER_ID_FULL=<full-container-id>
~~~

Các field journal cụ thể phụ thuộc driver và phiên bản. Có thể xem field của bản ghi bằng:

~~~bash
journalctl -o verbose CONTAINER_NAME=api-journal
~~~

Ưu điểm:

- Log được quản lý cùng journal của host.
- Có thể lọc theo field, thời gian, unit hoặc container metadata.
- Dùng được công cụ vận hành systemd sẵn có.
- Có thể kết hợp với forwarding của journald.

Giới hạn:

- Phụ thuộc Linux và systemd journal.
- Retention phụ thuộc cấu hình journald, dung lượng và policy của host.
- Người dùng cần quyền phù hợp để đọc journal.
- Khi container bị xóa, khả năng truy vấn vẫn phụ thuộc bản ghi còn trong journal và field nhận diện.
- Không nên giả định mọi hệ thống container đều có systemd.

Đọc log bằng journalctl là truy vấn journal backend, không phải truy cập file log riêng của Docker.

## 7. Remote logging driver: chuyển log ra ngoài host

Remote driver gửi log tới một dịch vụ hoặc collector khác. Các ví dụ gồm syslog, Fluentd, GELF, AWS CloudWatch Logs, Splunk và Google Cloud Logging.

~~~text
Container stdout/stderr
        |
        v
Docker logging driver
        |
        +---- mạng / socket ----> Log collector
                                     |
                                     +--> lưu trữ
                                     +--> index/search
                                     +--> alert/dashboard
                                     +--> retention policy
~~~

Lợi ích:

- Log có thể được tập trung từ nhiều host.
- Truy vấn và đối chiếu sự kiện giữa nhiều service thuận tiện hơn.
- Backend có thể cung cấp retention, alert, dashboard và quyền truy cập theo tổ chức.
- Log vẫn có thể được giữ khi container bị xóa nếu đã gửi thành công và backend lưu trữ.

Rủi ro và giới hạn:

- Driver phụ thuộc kết nối tới collector hoặc dịch vụ đích.
- Xác thực, certificate, token và quyền IAM phải được cấu hình đúng.
- Backend có thể từ chối, throttle hoặc mất kết nối.
- Delivery mode quyết định ứng dụng bị block hay log bị drop khi driver không theo kịp.
- docker logs không nhất thiết đọc được log đã gửi tới backend.
- Retention và khả năng tìm kiếm do backend quyết định, không phải Docker.

### Ví dụ Fluentd

~~~bash
docker run -d \
  --name api-fluentd \
  --log-driver fluentd \
  --log-opt fluentd-address=tcp://127.0.0.1:24224 \
  --log-opt tag=container.api \
  nginx:alpine
~~~

Ví dụ giả định Fluentd collector có thể truy cập tại địa chỉ đã cấu hình. Nếu collector chạy trong container hoặc host khác, cần dùng địa chỉ có thể truy cập từ network namespace và daemon context phù hợp. Không mặc định 127.0.0.1 là cùng một host đối với mọi Docker context.

### Ví dụ syslog

~~~bash
docker run -d \
  --name api-syslog \
  --log-driver syslog \
  --log-opt syslog-address=tcp://logs.example.net:514 \
  --log-opt tag=api \
  nginx:alpine
~~~

Địa chỉ, transport, TLS và format cần khớp với syslog receiver. Không đưa credential vào tag hoặc metadata.

### Ví dụ AWS CloudWatch Logs

~~~bash
docker run -d \
  --name api-cloudwatch \
  --log-driver awslogs \
  --log-opt awslogs-region=ap-southeast-1 \
  --log-opt awslogs-group=/containers/api \
  --log-opt awslogs-stream=api-instance-01 \
  nginx:alpine
~~~

Ví dụ minh họa các tham số cơ bản; môi trường cần cấu hình credential/IAM phù hợp, quyền tạo log group nếu bật tùy chọn tương ứng và chính sách region. Truy vấn log ở CloudWatch Logs. Không nhúng access key vào Dockerfile, command line hoặc log options.

### Ví dụ Splunk

~~~bash
docker run -d \
  --name api-splunk \
  --log-driver splunk \
  --log-opt splunk-url=https://splunk.example.net:8088 \
  --log-opt splunk-token=<hec-token> \
  nginx:alpine
~~~

Token trong ví dụ là placeholder. Trong vận hành thật, secret cần được cấp qua cơ chế bảo vệ phù hợp. Không commit token vào Compose file hoặc script chia sẻ. Xác minh TLS, quyền token và index/source được phép sử dụng.

## 8. Vì sao docker logs có thể không đọc được log?

docker logs yêu cầu Docker Engine đọc log qua logging driver hoặc qua một bản cache cục bộ. Một số driver hỗ trợ đọc log; các remote driver khác chỉ gửi dữ liệu ra backend và không cung cấp khả năng đọc lại trực tiếp qua Docker API.

Ví dụ tình huống:

- Container dùng json-file: docker logs đọc log cục bộ.
- Container dùng local: docker logs đọc log cục bộ.
- Container dùng journald: có thể đọc qua Docker và truy vấn trực tiếp bằng journalctl.
- Container dùng remote driver: khả năng docker logs phụ thuộc hỗ trợ đọc của driver hoặc dual logging cache.
- Container dùng none: không có log qua Docker logging driver.

Khi chạy:

~~~bash
docker logs api
~~~

Nếu nhận thông báo driver không hỗ trợ reading hoặc không có log trả về, điều đó không nhất thiết có nghĩa ứng dụng không ghi log. Log có thể đang nằm trong remote backend.

Hãy kiểm tra driver trước:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api
docker inspect --format '{{json .HostConfig.LogConfig.Config}}' api
~~~

Sau đó truy vấn backend tương ứng hoặc kiểm tra dual logging cache nếu môi trường có bật.

### docker compose logs có cùng giới hạn

docker compose logs sử dụng khả năng đọc log container qua Docker Engine. Nó không tự biến một remote driver không hỗ trợ readback thành driver có thể đọc.

~~~bash
docker compose logs api
docker compose logs --tail 200 --follow api
~~~

Nếu driver không cung cấp log qua Docker API và không có cache, cần truy vấn hệ thống log bên ngoài. Việc dùng Compose không thay đổi giới hạn của driver.

### docker service logs

Với Docker Swarm, docker service logs cũng phụ thuộc khả năng đọc log của driver và cấu hình logging. Khi task dùng remote driver, kiểm tra log backend hoặc cache thay vì giả định CLI luôn truy vấn được mọi driver.

## 9. Dual logging cache

Dual logging cache là cơ chế Docker giữ một bản cache log cục bộ để lệnh Docker có thể đọc lại log ngay cả khi driver chính gửi log tới backend không hỗ trợ readback.

~~~mermaid
flowchart TD
    A["stdout / stderr"] --> B["Docker logging pipeline"]
    B --> C["Remote logging driver"]
    C --> D["Remote backend"]
    B --> E["Dual logging cache cục bộ"]
    E --> F["docker logs"]
~~~

Cache hỗ trợ truy xuất gần host, nhưng không thay thế backend chính. Cần hiểu các giới hạn:

- Cache có kích thước hữu hạn và có thể loại bỏ log cũ.
- Log cache không nhất thiết giữ toàn bộ lịch sử mà backend đã lưu.
- Cache có thể bị mất khi container hoặc dữ liệu cục bộ bị xóa.
- Cache không bảo đảm remote backend đã nhận thành công mọi bản ghi.
- Việc bật/tắt và cấu hình cache phụ thuộc phiên bản Docker Engine và driver.

Nếu remote backend là nơi lưu trữ chính thức, cần truy vấn backend để lấy lịch sử đầy đủ theo retention policy. docker logs chỉ nên được xem là kênh tiện lợi để xem phần log cache mà Engine còn giữ.

Một số driver và phiên bản hỗ trợ log options liên quan cache như:

- cache-disabled
- cache-max-size
- cache-max-file
- cache-compress

Tên tùy chọn và giá trị mặc định phải được xác minh theo tài liệu của phiên bản Engine đang dùng. Không sao chép các giá trị giả định từ một host sang môi trường khác mà không kiểm tra.

## 10. Delivery mode: blocking và non-blocking

Logging pipeline cần xử lý trường hợp ứng dụng ghi log nhanh hơn tốc độ driver hoặc backend nhận dữ liệu.

### Blocking mode

Blocking là chế độ mặc định phổ biến. Khi driver không thể tiếp nhận dữ liệu, thao tác ghi log từ tiến trình container có thể bị chặn cho đến khi pipeline tiếp tục nhận dữ liệu.

Ưu điểm:

- Giảm nguy cơ mất log do buffer đầy trong đường ghi thông thường.
- Áp lực được truyền ngược về tiến trình ghi log.

Giới hạn:

- Nếu backend chậm hoặc mất kết nối, ứng dụng có thể bị chậm khi ghi stdout/stderr.
- Log volume lớn có thể ảnh hưởng latency hoặc throughput của ứng dụng.
- Một lỗi ở hệ thống logging có thể gây tác động tới workload.

### Non-blocking mode

Non-blocking dùng buffer trong bộ nhớ giữa ứng dụng và logging driver. Khi buffer đầy, log mới có thể bị loại bỏ để tránh làm block ứng dụng.

Ví dụ:

~~~bash
docker run -d \
  --name api-nonblocking \
  --log-driver json-file \
  --log-opt mode=non-blocking \
  --log-opt max-buffer-size=4m \
  nginx:alpine
~~~

Ưu điểm:

- Giảm khả năng ứng dụng bị chặn vì logging backend chậm.
- Có thể phù hợp với service ưu tiên latency và chấp nhận mất một phần log.

Giới hạn:

- Khi buffer đầy, một số log có thể bị drop.
- Log bị drop có thể khiến điều tra sự cố thiếu dấu vết.
- Buffer trong bộ nhớ không phải durable queue.

Chọn mode dựa trên mục tiêu của ứng dụng. Với audit event hoặc log phục vụ yêu cầu tuân thủ, cần một thiết kế delivery và lưu trữ có bảo đảm phù hợp; non-blocking có thể không đáp ứng yêu cầu nếu không có cơ chế bổ sung.

## 11. Cấu hình logging driver ở cấp daemon

Docker daemon có thể đặt default logging driver trong daemon configuration, thường là /etc/docker/daemon.json trên Linux Engine tiêu chuẩn. Đường dẫn có thể khác tùy cách cài đặt và nền tảng.

Ví dụ:

~~~json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "20m",
    "max-file": "5"
  }
}
~~~

Các bước vận hành:

1. Xác định đúng daemon và file cấu hình của nó.
2. Kiểm tra JSON hợp lệ và các key hiện có.
3. Cập nhật log-driver và log-opts.
4. Xác minh cấu hình trước khi restart nếu môi trường có công cụ kiểm tra.
5. Khởi động lại daemon theo quy trình của host.
6. Tạo container thử nghiệm mới.
7. Kiểm tra driver bằng docker inspect và truy xuất bằng docker logs.
8. Lập kế hoạch recreate workload cần dùng cấu hình mới.

Cấu hình daemon chỉ đặt default cho container mới không khai báo override. Container hiện có giữ cấu hình log đã được ghi lúc tạo. Không nên chỉnh daemon production mà không xem xét tác động restart và quy trình khôi phục dịch vụ.

## 12. Cấu hình riêng cho container bằng Docker CLI

Chọn driver khi tạo container:

~~~bash
docker run -d \
  --name api-json \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  nginx:alpine
~~~

Xem cấu hình:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api-json
docker inspect --format '{{json .HostConfig.LogConfig.Config}}' api-json
~~~

Driver và log options được gắn với container tại thời điểm tạo. Docker không cung cấp thao tác đổi logging driver của container đang chạy như một cập nhật trực tiếp đơn giản. Thông thường cần tạo lại container với cấu hình mới.

Với container có state hoặc volume, phải bảo đảm mount và dữ liệu được giữ khi recreate. Không xóa volume chỉ để thay logging driver.

## 13. Khai báo logging trong Docker Compose

Compose hỗ trợ mục logging ở cấp service:

~~~yaml
services:
  api:
    image: nginx:alpine
    logging:
      driver: local
      options:
        max-size: "20m"
        max-file: "5"
~~~

Ví dụ remote driver:

~~~yaml
services:
  api:
    image: nginx:alpine
    logging:
      driver: fluentd
      options:
        fluentd-address: "tcp://logs.example.net:24224"
        tag: "container.api"
~~~

Các giá trị trong options nên được viết dạng chuỗi. Không lưu token hoặc password trực tiếp trong Compose file được commit. Dùng cơ chế secret và cấu hình runtime phù hợp nếu driver yêu cầu credential.

Kiểm tra cấu hình Compose đã hợp nhất:

~~~bash
docker compose config
~~~

Tạo lại service để áp dụng:

~~~bash
docker compose up -d --force-recreate api
~~~

Kiểm tra:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' "$(docker compose ps -q api)"
docker compose logs --tail 100 api
~~~

Nếu service dùng remote driver không hỗ trợ readback, lệnh Compose logs vẫn có thể không trả log đầy đủ. Truy vấn backend hoặc dual logging cache theo cấu hình.

## 14. Rotation và retention không giống nhau

Rotation giới hạn lượng log lưu ở một vị trí cụ thể, thường bằng cách chia file theo kích thước và số lượng. Retention là chính sách giữ log theo thời gian hoặc yêu cầu nghiệp vụ ở hệ thống lưu trữ.

Ví dụ cấu hình json-file:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "4"
  }
}
~~~

Cấu hình này giới hạn số file theo option của driver, nhưng không phải policy retention theo ngày. Nếu log volume thay đổi theo traffic, thời gian giữ thực tế có thể khác nhau.

Với remote backend, retention được cấu hình ở hệ thống nhận log. Docker driver có thể gửi log liên tục, nhưng backend vẫn có thể:

- Loại bỏ log theo retention.
- Giới hạn dung lượng hoặc số ingest.
- Áp dụng sampling hoặc filtering.
- Từ chối log do quota hoặc quyền.
- Lưu log ở index/stream khác với nơi người vận hành đang truy vấn.

Cần thống nhất trách nhiệm: Docker quản lý việc gửi log và cache cục bộ theo driver; backend quản lý indexing, retention và truy vấn tập trung.

## 15. Metadata, labels và environment trong log

Một số logging driver cho phép thêm label hoặc environment variable vào metadata của log. Ví dụ:

~~~bash
docker run -d \
  --name api \
  --log-driver json-file \
  --log-opt labels=service,environment \
  --log-opt env=REGION \
  --label service=orders \
  --label environment=production \
  -e REGION=ap-southeast-1 \
  nginx:alpine
~~~

Metadata có thể giúp lọc log theo service, môi trường hoặc region. Tuy nhiên, không đưa secret vào label hoặc environment được chọn để đính kèm log.

Cần kiểm soát:

- Chỉ thêm label không nhạy cảm.
- Không đưa password, token, private key hoặc dữ liệu cá nhân vào metadata.
- Dùng allowlist thay vì thu thập toàn bộ environment.
- Xác định ai có quyền truy vấn và export log.
- Tránh để metadata làm tăng cardinality quá mức trong hệ thống log.

Log thường được chia sẻ rộng hơn dữ liệu ứng dụng gốc; hãy coi metadata log là dữ liệu có thể bị nhiều nhóm vận hành truy cập.

## 16. docker logs chỉ đọc stdout/stderr, không phải mọi file log

Nếu ứng dụng ghi log vào file nội bộ, Docker logging driver không tự động theo dõi file đó. Có một số cách xử lý:

### Ứng dụng ghi ra stdout/stderr

Đây thường là lựa chọn đơn giản nhất trong container. Ứng dụng có thể dùng console appender hoặc cấu hình logging framework để gửi log ra standard output/error.

### Dùng agent hoặc sidecar

Một agent có thể đọc file log được mount từ volume và gửi tới backend. Cần quản lý checkpoint, rotation, quyền file, duplicate và backpressure. Không nên chạy agent có quyền đọc toàn bộ host filesystem nếu chỉ cần một thư mục.

### Dùng process supervisor

Nếu container chạy nhiều process, supervisor có thể quản lý stdout/stderr của từng process. Tuy nhiên, cần bảo đảm signal handling và exit status vẫn được truyền đúng.

Không nên chỉ tạo symlink file log tới /dev/stdout hoặc /dev/stderr mà không kiểm tra ứng dụng, quyền file và hành vi rotate. Một số logger mở file theo cách riêng và có thể giữ file descriptor cũ sau khi rotate.

## 17. Log container khác log Docker daemon

Có hai lớp log thường bị nhầm:

- **Container application log:** nội dung ứng dụng ghi ra stdout/stderr và được logging driver xử lý.
- **Docker daemon log:** thông tin vận hành của dockerd, chẳng hạn lỗi pull image, network, volume, runtime hoặc daemon.

docker logs <container> chỉ truy vấn log của container, không phải log của dockerd.

Trên Linux dùng systemd, daemon log thường có thể xem bằng:

~~~bash
journalctl -u docker.service
~~~

Trên nền tảng khác, vị trí và công cụ truy vấn daemon log có thể khác. Docker Desktop có cơ chế log riêng cho thành phần desktop/VM. Khi container không khởi động hoặc logging driver không kết nối được, cần xem cả daemon log lẫn log backend.

## 18. Giới hạn truy xuất theo từng driver

| Driver | Lệnh truy vấn chính | Giới hạn cần nhớ |
|---|---|---|
| json-file | docker logs | Chỉ log còn trong file và trong retention/rotation |
| local | docker logs | Log cục bộ, rotation giới hạn lịch sử |
| journald | docker logs, journalctl | Phụ thuộc journal retention và quyền đọc |
| syslog | Syslog query tool | Docker logs phụ thuộc dual logging cache |
| fluentd | Fluentd backend/query UI | Cần collector nhận và lưu log; Docker logs phụ thuộc cache |
| gelf | Graylog hoặc GELF receiver | Truy vấn ở backend; phụ thuộc network/receiver |
| awslogs | CloudWatch Logs | IAM, region, group/stream và retention |
| splunk | Splunk search | HEC token, index, ingest và retention |
| gcplogs | Google Cloud Logging | IAM, project/resource và retention |
| none | Không có | Không có bản log qua Docker logging driver |

Khả năng truy xuất thực tế còn phụ thuộc phiên bản, dual logging cache, backend, quyền người dùng và cấu hình retention. Khi thiết kế runbook, ghi rõ lệnh truy vấn tương ứng với driver thay vì chỉ ghi chung chung xem docker logs.

## 19. Quy trình chẩn đoán khi không thấy log

~~~mermaid
flowchart TD
    A["Không thấy log"] --> B["Ứng dụng có ghi stdout/stderr?"]
    B -->|Không| C["Kiểm tra app logger / file log"]
    B -->|Có| D["Xác định logging driver của container"]
    D --> E{"Driver có hỗ trợ readback?"}
    E -->|Có| F["Kiểm tra docker logs và retention"]
    E -->|Không| G["Kiểm tra dual logging cache"]
    G --> H["Truy vấn remote backend"]
    F --> I["Kiểm tra rotation, quyền và thời gian"]
    H --> J["Kiểm tra network, auth, quota, collector"]
    C --> K["Điều chỉnh stdout/stderr hoặc agent"]
    I --> L["Đối chiếu daemon/backend logs"]
    J --> L
    K --> L
~~~

Trình tự điều tra:

1. Xác nhận đúng container và đúng Docker context.
2. Kiểm tra ứng dụng có ghi log ra stdout/stderr không.
3. Xem logging driver và log options bằng inspect.
4. Thử docker logs --tail 50 với container.
5. Nếu driver không hỗ trợ readback, truy vấn remote backend.
6. Kiểm tra dual logging cache nếu được cấu hình.
7. Kiểm tra thời gian, filter, stream, index, group và retention.
8. Kiểm tra collector, network, DNS, TLS, token và IAM.
9. Xem daemon log để tìm lỗi driver hoặc kết nối.
10. Xác định log có bị drop do non-blocking buffer hoặc quota không.

### Một số biểu hiện và nguyên nhân

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| docker logs báo driver không hỗ trợ | Remote driver không cung cấp readback và không có cache phù hợp | Truy vấn backend, kiểm tra dual logging |
| docker logs rỗng | Ứng dụng không ghi stdout/stderr, filter sai hoặc log đã rotate | Kiểm tra app logging, inspect và backend |
| Log chỉ có gần đây | Rotation hoặc cache giới hạn lịch sử | Kiểm tra max-size/max-file và backend retention |
| Log đến backend chậm | Collector/network/backend quá tải | Kiểm tra queue, latency, retry và quota |
| Ứng dụng bị chậm khi ghi log | Blocking mode và driver không theo kịp | Kiểm tra backend và delivery mode |
| Thiếu một số dòng | Non-blocking buffer đầy hoặc backend drop | Kiểm tra buffer, metrics và collector |
| Không đọc được journal | Thiếu quyền hoặc journal retention đã xóa bản ghi | Kiểm tra group/policy và journal configuration |
| Container mới có driver khác container cũ | Container cũ giữ cấu hình lúc tạo | Inspect từng container và recreate có kiểm soát |

## 20. Bảo vệ dữ liệu và tính sẵn sàng của logging pipeline

Log có thể chứa dữ liệu nhạy cảm như token, email, query, request body, session identifier hoặc thông tin cá nhân. Chọn driver tốt không thay thế việc thiết kế nội dung log và quyền truy cập.

Các nguyên tắc:

- Không ghi password, token, private key hoặc credential vào log.
- Mask hoặc redact dữ liệu cá nhân và dữ liệu thanh toán theo policy.
- Bảo vệ TLS và xác thực khi gửi log qua mạng.
- Cấp quyền backend theo vai trò và nhu cầu.
- Giới hạn retention theo mục đích và quy định.
- Ghi audit cho thao tác truy vấn/export log nhạy cảm.
- Giám sát lỗi ingest, drop, retry và quota.
- Thiết kế fallback khi collector mất kết nối.
- Dùng rotation để tránh log lấp đầy disk host.
- Không cấp quyền truy cập trực tiếp thư mục log nội bộ của Docker cho người dùng không cần thiết.

Logging pipeline cũng là một phụ thuộc vận hành. Nếu log driver làm block ứng dụng, sự cố backend có thể ảnh hưởng dịch vụ. Nếu non-blocking làm drop log, sự cố có thể khó điều tra. Cần thử nghiệm hành vi khi collector dừng, mạng chậm, quota đầy và disk gần hết.

## 21. Ví dụ lựa chọn driver cho ba môi trường

### Máy phát triển đơn lẻ

Một cấu hình local hoặc json-file có rotation giúp người phát triển xem nhanh bằng docker logs. Dữ liệu log không cần tập trung lâu dài nhưng vẫn cần giới hạn dung lượng để tránh chiếm disk.

~~~bash
docker run -d \
  --name dev-api \
  --log-driver local \
  nginx:alpine
~~~

### Host Linux dùng systemd

Nếu tổ chức quản lý log máy chủ qua journald, driver journald có thể đưa container log vào cùng hệ thống truy vấn:

~~~bash
docker run -d \
  --name system-api \
  --log-driver journald \
  nginx:alpine
~~~

Runbook cần nêu field dùng để lọc container và quyền đọc journal.

### Production nhiều host

Remote driver hoặc agent/collector tập trung có thể gửi log tới nền tảng có index, alert và retention. Cần xác minh delivery mode, dual logging cache, xác thực, network policy, quota và cách truy vấn khi Docker host không còn tồn tại.

Không dựa vào local cache làm kho lưu trữ dài hạn. Backend phải có retention và backup phù hợp với yêu cầu vận hành.

## 22. Checklist trước khi chọn logging driver

- [ ] Xác định ứng dụng ghi log ra stdout/stderr hay file.
- [ ] Xác nhận driver mặc định của daemon.
- [ ] Kiểm tra driver thực tế của từng container.
- [ ] Chọn nơi lưu log theo yêu cầu truy vấn và retention.
- [ ] Xác minh driver có hỗ trợ docker logs hay cần dual logging cache.
- [ ] Ghi rõ công cụ truy vấn thay thế cho remote driver.
- [ ] Cấu hình rotation cho log cục bộ.
- [ ] Xác định retention ở remote backend.
- [ ] Chọn blocking hoặc non-blocking theo yêu cầu latency và độ đầy đủ log.
- [ ] Kiểm tra hành vi khi collector/network/backend bị lỗi.
- [ ] Bảo vệ credential, TLS và quyền truy cập backend.
- [ ] Không đính kèm secret vào labels hoặc environment metadata.
- [ ] Kiểm tra cấu hình mới có yêu cầu recreate container hay restart daemon không.
- [ ] Giám sát ingest error, dropped logs, buffer và dung lượng disk.
- [ ] Tách runbook container logs khỏi daemon logs.
- [ ] Kiểm thử khả năng truy xuất sau khi container bị recreate hoặc xóa.

## Những nhầm lẫn thường gặp

### docker logs luôn đọc được mọi logging driver

Không phải driver nào cũng hỗ trợ readback qua Docker API. Remote driver có thể cần dual logging cache; nếu không, truy vấn ở backend.

### docker compose logs có thể vượt giới hạn của driver

Compose gọi khả năng đọc log do Docker Engine cung cấp. Nó không tự tạo ra readback cho driver không hỗ trợ.

### Đổi log-driver mặc định sẽ chuyển mọi container hiện có

Container đã tạo giữ cấu hình log của nó. Cấu hình daemon mới áp dụng cho container được tạo sau đó; muốn đổi container cũ thường phải recreate.

### Docker tự thu thập mọi file log trong container

Docker logging driver nhận stdout/stderr. File log trong filesystem cần ứng dụng ghi ra console hoặc một agent được cấu hình để thu thập.

### Remote logging đồng nghĩa log đã được lưu bền vững

Driver có thể gửi log nhưng backend vẫn có thể từ chối, drop, throttle hoặc xóa theo retention. Cần giám sát ingest và xác nhận dữ liệu tại backend.

### Non-blocking không làm mất log

Khi buffer đầy, non-blocking có thể loại bỏ log mới để không chặn ứng dụng. Cần cân nhắc yêu cầu audit và khả năng chấp nhận mất dữ liệu.

### Blocking luôn an toàn hơn

Blocking giảm nguy cơ drop do buffer nhưng có thể làm ứng dụng chậm khi driver/backend không theo kịp. Đánh đổi cần được kiểm thử.

### Rotation và retention là một

Rotation quản lý file cục bộ; retention thường là policy ở hệ thống lưu trữ. Hai cơ chế có phạm vi và mục đích khác nhau.

### Log cục bộ có thể được đọc trực tiếp từ file nội bộ Docker

File nội bộ thuộc quyền quản lý của Docker. Dùng docker logs hoặc công cụ backend được hỗ trợ, không chỉnh sửa trực tiếp file lưu trữ.

### Log của dockerd nằm trong docker logs

docker logs đọc log container. Log của daemon cần truy vấn qua journal hoặc cơ chế log của nền tảng.

## Tự kiểm tra

1. Logging driver nhận dữ liệu từ đâu trong container?
2. Vì sao log ghi vào file trong container không tự xuất hiện trong docker logs?
3. Logging driver mặc định của daemon khác driver riêng của container như thế nào?
4. json-file và local khác nhau ở cách lưu và rotation ra sao?
5. journald lưu log ở đâu và có thể truy vấn bằng công cụ nào?
6. Vì sao remote logging driver có thể khiến docker logs không đọc được?
7. Dual logging cache giúp gì và không thay thế được điều gì?
8. Blocking và non-blocking khác nhau ra sao khi backend chậm?
9. Vì sao cần cấu hình rotation cho log cục bộ?
10. Docker Compose logging options được khai báo như thế nào?
11. Khi đổi log-driver ở daemon, container hiện có có tự đổi theo không?
12. Làm thế nào điều tra trường hợp ứng dụng ghi log nhưng docker logs rỗng?
13. Cần bảo vệ những loại dữ liệu nào trong log metadata và log message?
14. Hãy chọn logging driver cho một host phát triển, một host Linux dùng journald và một production cluster nhiều host; mô tả cách truy vấn log trong từng trường hợp.

Khi hiểu rõ logging driver, readback, cache, delivery mode và retention, người học có thể chọn đúng đường đi của log, biết chính xác nơi cần truy vấn và phát hiện sớm những khoảng trống quan sát trong vòng đời container.

