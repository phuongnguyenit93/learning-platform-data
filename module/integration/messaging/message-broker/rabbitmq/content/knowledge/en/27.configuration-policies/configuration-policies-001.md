# `rabbitmq.conf`, `advanced.config` và biến môi trường

## 1. Vai trò của cấu hình RabbitMQ

Trong hệ thống nhắn tin bất đồng bộ, ứng dụng Java hoặc Spring AMQP gửi và nhận message thông qua RabbitMQ broker. Broker quyết định cổng AMQP, TLS, node name, giới hạn bộ nhớ/đĩa, logging và những cơ chế vận hành khác. Các thành phần exchange, queue, binding, routing, publisher confirms, consumer acknowledgements, retry, dead-letter và quorum queue chỉ hoạt động đúng khi ứng dụng và broker có một hợp đồng cấu hình nhất quán.

RabbitMQ có **nhiều nguồn cấu hình**, không phải một file duy nhất. Người vận hành thường làm việc với:

- `rabbitmq.conf`: cấu hình broker và plugin theo kiểu `key = value`, là lựa chọn mặc định cho phần lớn tùy chọn phổ biến.
- `advanced.config`: danh sách Erlang terms dành cho tùy chọn đặc biệt không được biểu diễn bằng cú pháp `rabbitmq.conf`.
- **Biến môi trường**: điều khiển một số khía cạnh của quá trình khởi động như đường dẫn file, danh tính node, thư mục dữ liệu và tùy chọn runtime.
- `rabbitmq-env.conf`: file biến khởi động được script RabbitMQ hỗ trợ trên những nền tảng/packaging phù hợp.
- **Policies/runtime parameters**: một lớp quản trị trên broker có thể thay đổi động cho những chức năng được hỗ trợ.

Bài này thuộc chương **Cấu hình và chính sách** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Sau bài học, bạn cần phân biệt đúng nguồn cấu hình, sửa và áp dụng an toàn, xác minh giá trị đang có hiệu lực và tránh nhầm cấu hình RabbitMQ server với cấu hình client Spring Boot.

## 2. Bản đồ các lớp cấu hình

```mermaid
flowchart TB
    ENV[OS environment / service manager] --> BOOT[Script khởi động node]
    ENVFILE[rabbitmq-env.conf] --> BOOT
    BOOT --> NODE[Node name, paths, Erlang VM options]
    CONF[rabbitmq.conf] --> SETTINGS[Cấu hình broker / plugins]
    ADV[advanced.config] --> SETTINGS
    NODE --> BROKER[(RabbitMQ broker)]
    SETTINGS --> BROKER
    POL[Policies / runtime parameters] --> BROKER
    CLIENT[Java Client / Spring AMQP] <-->|AMQP TCP / TLS| BROKER
```

| Nguồn | Cú pháp | Mục đích | Vòng đời áp dụng |
| --- | --- | --- | --- |
| `rabbitmq.conf` | `key = value` | Listener, bộ nhớ, đĩa, heartbeat, TLS, log, cấu hình plugin. | Phần lớn đọc khi node khởi động. |
| `advanced.config` | Erlang terms, dấu chấm kết thúc. | Một số thiết lập Erlang nâng cao khi không có mapping tiện dụng trong `rabbitmq.conf`. | Đọc khi khởi động; phải hợp lệ với phiên bản. |
| Biến môi trường | `RABBITMQ_...` và giá trị tại process startup. | Chọn path config, nodename, Erlang cookie, thư mục, startup flags. | Có hiệu lực khi khởi động process theo tính năng tương ứng. |
| `rabbitmq-env.conf` | Khai báo biến cho script startup trên hệ thống hỗ trợ. | Tập trung startup settings. | Script RabbitMQ đọc khi start. |
| Policies/runtime parameters | CLI, HTTP API hoặc definitions. | DLX, TTL, queue limits và các tham số chức năng. | Có thể cập nhật lúc broker chạy tùy loại. |

**Không giả định mọi biến môi trường ghi đè mọi key trong `rabbitmq.conf`.** Từng biến có ý nghĩa và thứ tự xử lý riêng. Khi có hai nguồn cùng điều chỉnh một thuộc tính, ưu tiên tránh khai báo mâu thuẫn rồi dùng lệnh diagnostics để xác minh kết quả.

## 3. `rabbitmq.conf`: cấu hình broker phổ biến

`rabbitmq.conf` là định dạng text dễ quản lý qua Git hoặc ConfigMap (không chứa secret). Một ví dụ phù hợp để **học và thử nghiệm trong môi trường cô lập**:

```ini
# AMQP 0-9-1 TCP listener.
listeners.tcp.default = 5672

# HTTP Management chỉ khi plugin rabbitmq_management được bật.
management.tcp.ip = 127.0.0.1
management.tcp.port = 15672

# Resource alarms.
vm_memory_high_watermark.relative = 0.4
disk_free_limit.absolute = 2GB

# AMQP heartbeat và console logging.
heartbeat = 60
log.console.level = info
```

| Tham số | Vai trò | Lưu ý |
| --- | --- | --- |
| `listeners.tcp.default` | Cổng TCP nhận AMQP không TLS. | `5672` là thông dụng, khác cổng Management UI. |
| `management.tcp.ip` | Địa chỉ bind HTTP Management listener. | `127.0.0.1` chỉ loopback của nơi broker đang chạy; trong container đó là loopback của container. |
| `management.tcp.port` | Cổng HTTP API/UI của plugin. | Thường `15672`, không dùng làm port `RabbitTemplate`. |
| `vm_memory_high_watermark.relative` | Ngưỡng memory alarm tương đối theo cơ chế broker. | Không phải hạn mức RAM cứng; cần cân đối với container memory limit. |
| `disk_free_limit.absolute` | Ngưỡng dung lượng đĩa trống gây disk alarm. | Cần xét volume và backlog persistent message. |
| `heartbeat` | Thời lượng heartbeat được thương lượng với AMQP client. | Cân đối giữa phát hiện sự cố và network. |
| `log.console.level` | Mức log console. | Không bật debug dài hạn khi lưu lượng cao. |

Các giá trị ví dụ **không phải cấu hình production tối ưu**. Chẳng hạn `disk_free_limit.absolute = 2GB` có thể không phù hợp với volume quá nhỏ, còn memory watermark phải đối chiếu resource limits thực tế và phiên bản RabbitMQ.

### Quy tắc cú pháp và lỗi thường gặp

- Dùng khóa hợp lệ đúng phiên bản, mỗi dòng thường có dạng `key = value`; dòng chú thích bắt đầu bằng `#`.
- Không viết cấu trúc JSON, Erlang terms hoặc Spring YAML vào `rabbitmq.conf`.
- Các key đơn vị thời gian, bytes hay tỷ lệ có cách biểu diễn riêng; không đoán rằng mọi key chấp nhận `ms` hay `GB`.
- Một key sai hoặc value không hợp lệ có thể gây lỗi chuyển đổi cấu hình làm node không khởi động.
- Không commit mật khẩu, private key hoặc Erlang cookie vào file được chia sẻ.

## 4. `advanced.config`: định dạng Erlang cho tình huống đặc biệt

RabbitMQ chạy trên Erlang/OTP. File `advanced.config` sử dụng **danh sách Erlang terms** thay vì dạng `key = value`:

```erlang
[
  {rabbit, [
    {channel_max, 1024}
  ]}
].
```

Đây là ví dụ **minh họa cú pháp**, không phải khuyến nghị dùng `advanced.config` cho `channel_max`. Với RabbitMQ có key tương ứng, cách thông thường dễ đọc hơn là:

```ini
channel_max = 1024
```

Mỗi phần tử Erlang term gồm tên ứng dụng, danh sách cặp cấu hình; file có dấu chấm kết thúc. Chú thích Erlang dùng `%` thay vì `#`. Khi thực sự cần `advanced.config`, hãy lấy đúng cấu trúc từ tài liệu **cùng phiên bản RabbitMQ, plugin và Erlang/OTP** đang chạy.

### Khi nào cần, khi nào nên tránh?

| Trường hợp | Lựa chọn |
| --- | --- |
| Tùy chọn broker đã có key rõ trong `rabbitmq.conf`. | Dùng `rabbitmq.conf`. |
| Tùy chọn Erlang nâng cao được tài liệu chính thức hướng dẫn dùng advanced config. | Dùng `advanced.config`, kiểm thử kỹ trước rollout. |
| Muốn chỉnh queue DLX/TTL cho nhóm queue. | Xem xét broker policy thay vì dùng advanced config. |
| Muốn đổi node name hoặc đường dẫn config. | Dùng biến khởi động có phạm vi phù hợp. |
| Không có nhu cầu cấu hình đặc biệt. | Không cần tạo `advanced.config`. |

Không khai báo cùng một thiết lập ở cả hai file chỉ để “chắc chắn”. Cấu hình trùng có thể gây xung đột hoặc khiến việc điều tra khó khăn. Lỗi thiếu ngoặc, dấu phẩy, dấu chấm hoặc dùng sai Erlang atom có thể chặn startup; cần kiểm tra trên node test trước.

## 5. Biến môi trường của RabbitMQ broker

Một số biến thường gặp:

| Biến | Ý nghĩa | Cần chú ý |
| --- | --- | --- |
| `RABBITMQ_CONFIG_FILE` | Đường dẫn file `rabbitmq.conf` cho startup. | Kiểm tra path bên trong container chứ không chỉ trên host. |
| `RABBITMQ_ADVANCED_CONFIG_FILE` | Đường dẫn `advanced.config` nếu dùng. | File phải có cú pháp Erlang hợp lệ. |
| `RABBITMQ_CONF_ENV_FILE` | Chọn file biến khởi động khi script hỗ trợ. | Không phải file `rabbitmq.conf` thứ hai. |
| `RABBITMQ_NODENAME` | Tên node Erlang như `rabbit@mq-node-1`. | Gắn với danh tính node/cluster và storage; đổi bừa có thể khiến node không thấy dữ liệu cũ. |
| `RABBITMQ_NODE_PORT` | Tham số cổng AMQP qua cơ chế startup. | Tránh để mâu thuẫn với cấu hình listener và kiểm tra giá trị hiệu lực. |
| `RABBITMQ_MNESIA_BASE` | Cơ sở đường dẫn dữ liệu/metadata theo packaging hỗ trợ. | Không tự ý chuyển, xóa hoặc đổi volume khi chưa có migration. |
| `RABBITMQ_LOG_BASE` | Thư mục log khi dùng file logging theo startup settings. | Container thường phù hợp với console logs. |
| `RABBITMQ_ERLANG_COOKIE` | Secret Erlang node authentication/distribution và CLI. | Bảo vệ như credential; không in log và không commit. |
| `RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS` | Thêm argument cho Erlang VM/server. | Chỉ dùng khi biết rõ tác động ở cấp runtime. |

Ví dụ đặt biến khi khởi động trên Linux:

```bash
RABBITMQ_CONFIG_FILE=/etc/rabbitmq/rabbitmq.conf \
RABBITMQ_ADVANCED_CONFIG_FILE=/etc/rabbitmq/advanced.config \
rabbitmq-server
```

Nếu không cần file advanced, bỏ dòng tương ứng. Các biến phải nằm trong **môi trường của process broker** (systemd service, Docker container hoặc Kubernetes pod), không phải chỉ trong terminal của developer hoặc process Spring Boot.

### `rabbitmq-env.conf` khác `rabbitmq.conf`

Ví dụ biến trong `rabbitmq-env.conf` trên hệ thống hỗ trợ:

```bash
NODENAME=rabbit@mq-node-1
NODE_PORT=5672
```

Trong loại file này, tên biến thường **bỏ tiền tố `RABBITMQ_`** theo quy ước script startup, trong khi môi trường process bên ngoài dùng `RABBITMQ_NODENAME`, `RABBITMQ_NODE_PORT`. Vị trí file và thứ tự ưu tiên có thể khác nhau theo cách đóng gói hoặc hệ điều hành.

Không đặt `RABBITMQ_NODENAME = rabbit@mq-node-1` trong `rabbitmq.conf` rồi kỳ vọng nó hoạt động như một key cấu hình broker. Mỗi dạng phải dùng đúng nơi đọc nó.

## 6. Tìm file thực sự được sử dụng

Các đường dẫn hay gặp, nhưng phải xác minh:

| Môi trường | Vị trí thường gặp | Điểm cần kiểm tra |
| --- | --- | --- |
| Linux package | `/etc/rabbitmq/rabbitmq.conf`, `/etc/rabbitmq/advanced.config`. | systemd environment, file permissions và script startup. |
| Official Docker image | Mount vào `/etc/rabbitmq/rabbitmq.conf` trong container. | Host path khác container path, volume mount có thể sai. |
| Kubernetes | ConfigMap/Secret mount vào pod broker. | Operator/StatefulSet, namespace, rolling rollout. |
| Windows | Folder config thuộc tài khoản chạy RabbitMQ service. | Quyền và đường dẫn của service account. |

Các lệnh diagnostics hữu ích:

```bash
# Trạng thái node, đường dẫn config, thông tin môi trường.
rabbitmq-diagnostics status

# Application environment hiệu lực; lưu ý có thể chứa dữ liệu nhạy cảm.
rabbitmq-diagnostics environment

# Danh sách TCP/TLS/HTTP listeners đang hoạt động.
rabbitmq-diagnostics listeners

# Plugin đã bật, ví dụ rabbitmq_management.
rabbitmq-plugins list -E
```

Lệnh `rabbitmq-diagnostics environment` có thể in các thuộc tính nhạy cảm: **không copy nguyên output vào log/ticket công khai**. Che secret và chỉ lưu phần cần thiết để chẩn đoán. Các CLI cần kết nối đúng node và có cơ chế xác thực/phân quyền phù hợp; một lỗi Erlang cookie có thể khiến CLI không nói chuyện được với node dù broker vẫn đang chạy.

## 7. Docker, Kubernetes và Spring Boot: tránh nhầm phía server/client

Ví dụ Docker Compose mount config cho broker test:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.1-management
    volumes:
      - ./rabbitmq.conf:/etc/rabbitmq/rabbitmq.conf:ro
      - rabbitmq_data:/var/lib/rabbitmq
    ports:
      - "127.0.0.1:5672:5672"

volumes:
  rabbitmq_data:
```

Đây là **ví dụ local**, không phải manifest production đầy đủ. Image cần được pin theo chính sách phiên bản; tài khoản/vhost/permissions cần được provisioning phù hợp. Host port được bind vào loopback để giảm rủi ro lộ AMQP ra ngoài. Nếu file config có `management.tcp.ip = 127.0.0.1`, đó là loopback **bên trong container**, nên mapping HTTP từ host cũng phải tính đến địa chỉ bind trong container chứ không chỉ map port.

Trong Kubernetes, ConfigMap/Secret được mount thành file hoặc biến môi trường cho **pod RabbitMQ**; sửa ConfigMap không đảm bảo process RabbitMQ đã reload mọi setting. Kế hoạch restart/rolling update phải xét quorum queue, cluster state, network partition và resource alarms.

Ứng dụng Java/Spring Boot lại có cấu hình **khác**:

```yaml
# application.yml của Spring Boot, KHÔNG phải rabbitmq.conf.
spring:
  rabbitmq:
    host: rabbitmq
    port: 5672
    virtual-host: /
```

| Cấu hình | Ai đọc? | Hậu quả |
| --- | --- | --- |
| `listeners.tcp.default = 5672` | RabbitMQ broker. | Broker mở listener AMQP. |
| `RABBITMQ_CONFIG_FILE` | RabbitMQ startup scripts. | Chọn file broker config. |
| `spring.rabbitmq.host`, `spring.rabbitmq.port` | Spring Boot/RabbitMQ client. | Java kết nối tới endpoint đã cấu hình. |
| Biến `RABBITMQ_HOST` do code Java tự tham chiếu | Ứng dụng Java, nếu dùng. | Không tự thay đổi broker bind address. |

**Sửa client port không mở thêm cổng broker; sửa broker port không tự cập nhật mọi client.** Hai phía phải thống nhất địa chỉ, vhost, credentials, TLS và network.

## 8. Ví dụ cấu hình AMQP TLS

Trong mạng production hoặc giữa các vùng hạ tầng, AMQP TLS giúp bảo vệ dữ liệu trên đường truyền và xác thực endpoint. Ở phía broker, có thể sử dụng cấu hình minh họa sau **khi đã chuẩn bị file certificate hợp lệ**:

```ini
# Tắt listener TCP không mã hóa.
listeners.tcp = none

# Bật AMQP over TLS.
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/certs/ca.pem
ssl_options.certfile = /etc/rabbitmq/certs/server.pem
ssl_options.keyfile = /etc/rabbitmq/certs/server-key.pem

# Xác thực chứng chỉ theo chính sách TLS.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false
```

`fail_if_no_peer_cert = false` minh họa TLS phía server **không bắt buộc client xuất trình chứng chỉ**. Nếu tổ chức yêu cầu **mutual TLS (mTLS)**, cần thiết kế xác thực client certificate, CA/trust và quyền truy cập tương ứng; không chỉ sao chép file này rồi khẳng định đã có mTLS.

Kiểm tra trước khi triển khai:

1. File CA/certificate/key tồn tại **bên trong container/node** theo đúng path, broker có quyền đọc và private key được bảo vệ.
2. Certificate có hostname/SAN phù hợp với địa chỉ mà Java Client hoặc Spring Boot kết nối.
3. Client bật TLS và xác minh trust chain/hostname. Không dùng cấu hình vô hiệu hóa certificate verification để che lỗi.
4. Network cho phép `5671`; không còn lộ listener không TLS `5672` nếu chính sách bắt buộc TLS.
5. Sau khi áp dụng, chạy `rabbitmq-diagnostics listeners` và thử kết nối bằng client có xác minh TLS.

Chỉ bật `ssl_options.verify = verify_peer` không thay thế việc quản lý user/vhost permissions của RabbitMQ. TLS và cơ chế authorization trên broker giải quyết hai lớp trách nhiệm khác nhau.

## 9. Policies khác gì với cấu hình node?

Một queue có thể cần dead-letter exchange, TTL hoặc giới hạn độ dài. Những thuộc tính này có thể liên quan tới **queue arguments**, broker **policies**, và đôi khi **operator policies**. Không nên đưa mọi quyết định về từng queue vào `advanced.config` hoặc `rabbitmq.conf`.

Ví dụ dùng policy để cấp DLX cho một nhóm queue (thực hiện trong vhost test phù hợp):

```bash
rabbitmqctl set_policy --apply-to queues --priority 10 \
  orders-dead-letter "^orders\." \
  '{"dead-letter-exchange":"orders.dlx"}'
```

Đây là thao tác quản trị có ảnh hưởng tới queue khớp pattern trên vhost mà lệnh lựa chọn. Trong hệ thống nhiều vhost cần chỉ định `-p` đúng vhost; kiểm tra pattern và quyền trước khi áp dụng. Policy **không tự tạo DLX, DLQ hoặc binding**; cần provision những tài nguyên đó.

| Quyết định | Nguồn thường phù hợp | Lý do |
| --- | --- | --- |
| AMQP/TLS listener, heartbeat, alarms, logging | `rabbitmq.conf`. | Thuộc node/broker runtime. |
| Nodename, path config, Erlang cookie, data directory | Startup environment. | Thuộc danh tính và vòng đời node. |
| Erlang application setting đặc biệt | `advanced.config` theo tài liệu đúng version. | Khi không có key `rabbitmq.conf` tương ứng. |
| TTL, dead-letter, queue length cho một nhóm queue | Broker policy nếu được hỗ trợ. | Quản lý tập trung, có thể cập nhật linh hoạt. |
| Exchange, queue, binding cụ thể | IaC/definitions hoặc Spring RabbitAdmin có owner rõ. | Là topology contract giữa services. |
| Cấu hình trong Java/Spring Client | `application.yml` hoặc cấu hình Java. | Quyết định endpoint và hành vi publisher/consumer. |

**Cẩn trọng với precedence:** một số optional arguments do client khai báo tường minh có thể được ưu tiên hơn **user policy**; operator policies có cơ chế ưu tiên/giới hạn riêng. Vì vậy thay policy không nhất thiết ghi đè được mọi `x-argument` đã gắn vào queue. Các định nghĩa queue cùng tên nhưng `durable`, queue type hoặc arguments không tương thích có thể gây `PRECONDITION_FAILED`.

**Đổi classic queue sang quorum queue không phải thao tác sửa file rồi restart.** Đó là thay đổi dữ liệu/topology cần migration có kế hoạch, ví dụ tạo queue mới, chuyển binding và consumer, kiểm soát message cũ rồi mới loại bỏ queue cũ.

## 10. Áp dụng thay đổi: restart hay hot update?

Nguyên tắc an toàn:

- Phần lớn thay đổi trong `rabbitmq.conf`, `advanced.config` và biến khởi động phải được áp dụng bằng **restart node** hoặc một cơ chế khởi động lại tương ứng.
- Policies và một số runtime parameters có thể được cập nhật khi broker đang chạy qua CLI/API.
- Thay nội dung ConfigMap, bind mount hoặc secret file **không chứng minh** RabbitMQ đang chạy đã nạp cấu hình mới.
- Một số tính năng chuyên biệt có đường reload riêng tùy phiên bản; không suy diễn thành “RabbitMQ hot reload toàn bộ file”.

### Quy trình thay đổi an toàn

1. **Xác định ownership và phạm vi:** một node, một cluster hay một vhost? Có policy nào đang quản lý cùng thuộc tính không?
2. **Chọn đúng nguồn:** `rabbitmq.conf`, `advanced.config`, environment hoặc runtime policy; không khai báo một ý nghĩa ở nhiều chỗ.
3. **Kiểm thử đúng phiên bản:** dùng staging có RabbitMQ/Erlang/OTP/plugins phù hợp với production.
4. **Kiểm tra path và secrets:** file mount, certificate, disk volume, quyền đọc, Erlang cookie; không lộ bí mật qua CI.
5. **Lên kế hoạch rollout:** với cluster/quorum queue, tránh restart đồng loạt khi điều đó làm mất quorum hoặc gián đoạn availability.
6. **Xác minh sau restart:** `rabbitmq-diagnostics status`, `environment` và `listeners` phải cho kết quả đúng kỳ vọng.
7. **Kiểm tra từ client:** publish/consume thật với Java/Spring, quan sát confirms, acknowledgements, latency, DLQ và resource alarms.
8. **Có rollback:** lưu phiên bản cấu hình cũ, biết những thay đổi nào có thể rollback và những thay đổi storage/topology cần migration ngược có kiểm soát.

Nếu node đang gặp memory hoặc disk alarm, sửa một giá trị để “tắt cảnh báo” không giải quyết tận gốc backlog hoặc resource exhaustion. Cần kiểm tra nguyên nhân, dung lượng và giới hạn tải đồng thời.

## 11. Quyền truy cập và quản lý secret

Các cấu hình hạ tầng có thể làm lộ cổng mạng hoặc thông tin xác thực:

- **Không commit** password, private key, Erlang cookie hoặc URI chứa secret vào Git.
- Chỉ cấp quyền truy cập cần thiết cho tài khoản broker; publisher/consumer không mặc định cần `configure` toàn vhost.
- Không mở Management API/UI ra mạng công khai chỉ để quản trị thuận tiện. Khi cần truy cập, áp dụng các biện pháp network, authentication, TLS và audit phù hợp.
- Không dùng `loopback_users.guest = false` như “mẹo sửa lỗi” guest remote login; tạo tài khoản riêng có quyền hạn giới hạn.
- Dùng secret manager/Kubernetes Secret theo chuẩn của tổ chức; hạn chế ai xem được environment và mounted secrets.
- Không đưa nguyên output `rabbitmq-diagnostics environment` lên CI/log công khai, vì có thể chứa dữ liệu nhạy cảm.
- Khi thay Erlang cookie trong cluster, phải hiểu cơ chế Erlang distribution và đồng bộ secret giữa các node có liên quan; không đổi từng node tùy tiện.

Một số Docker images/entrypoints hỗ trợ `RABBITMQ_DEFAULT_USER` và `RABBITMQ_DEFAULT_PASS` để **khởi tạo** user tại lần triển khai phù hợp. Đây là cơ chế phụ thuộc image/phiên bản và trạng thái dữ liệu ban đầu, **không phải** phương án xoay vòng password bền vững cho node đã có volume. Production nên có quy trình provisioning/rotation được quản lý.

## 12. Chẩn đoán khi cấu hình không hoạt động

| Triệu chứng | Nguyên nhân cần xem | Cách kiểm tra |
| --- | --- | --- |
| Node không start sau khi sửa config | Key không hợp lệ, sai value, `advanced.config` sai Erlang syntax. | Startup logs; rollback file; kiểm tra dấu ngoặc/dấu chấm và version. |
| `Connection refused` từ Java | Sai host/port, listener không chạy, firewall/network. | `rabbitmq-diagnostics listeners`, container DNS, port mapping. |
| Spring Boot kết nối cổng cũ | Broker và client dùng hai nguồn config riêng. | So sánh listener thực với `spring.rabbitmq.port`/TLS client. |
| Management UI không truy cập được | Plugin chưa bật, bind loopback sai namespace, port map/firewall. | `rabbitmq-plugins list -E`, listener diagnostics, network. |
| Sửa file nhưng không có thay đổi | Mount sai, process chưa restart, file khác được chọn. | `rabbitmq-diagnostics status`, config paths, env của process. |
| Node có tên khác sau deploy | `RABBITMQ_NODENAME` hoặc hostname thay đổi. | Kiểm tra node name, data dir, cluster membership; không xóa volume. |
| CLI không truy cập node | Cookie không khớp, nodename khác hoặc network Erlang distribution. | Kiểm tra cookie an toàn, DNS/node name và logs. |
| Memory/disk alarm xuất hiện | Watermark, volume, message backlog hoặc resource limit. | Theo dõi actual disk/RAM, `ready`/`unacked` và publisher flow control. |
| Queue bị `PRECONDITION_FAILED` | `x-arguments`, type, durable, DLX hoặc topology khác nhau. | Đối chiếu queue/policies và kế hoạch migration. |
| TLS handshake thất bại | CA, SAN/hostname, certificate hết hạn, key hoặc protocol sai. | Kiểm tra cert/chain và cả server/client config, không tắt verification. |
| Biến môi trường “không tác dụng” | Đặt ở process khác, tên biến không phù hợp hoặc chưa restart. | Xác minh runtime env và đường startup đúng. |

### Checklist chẩn đoán nhanh

1. Xác định broker instance, node, vhost và version chính xác.
2. Đọc startup logs để biết node đã nạp file nào và có lỗi syntax không.
3. Chạy `rabbitmq-diagnostics status` và `listeners` để xem trạng thái **đang chạy**.
4. Đối chiếu `environment` với config dự kiến, lọc secret trước khi chia sẻ.
5. Kiểm tra firewall, TLS, Docker/Kubernetes network và đường dẫn mount.
6. Thử publish/consume một message **trong broker test**, quan sát confirms/acks, không suy đoán từ việc port đang mở.

## 13. Bài thực hành theo từng bước

### Bài A — Thay đổi một listener trong môi trường học tập

1. Chuẩn bị broker test, tạo `rabbitmq.conf` với AMQP port `5672` và Management plugin đã bật.
2. Ghi lại kết quả `rabbitmq-diagnostics listeners`.
3. Đổi Management port sang một cổng thử nghiệm khác như `15673`; chỉnh port mapping tương ứng nếu chạy container.
4. Áp dụng bằng cơ chế restart phù hợp và xem lại listener diagnostics.
5. Kiểm tra UI/API ở đúng địa chỉ đã được cho phép; ghi lại lý do vì sao chỉ sửa file không nhất thiết có hiệu lực ngay.

### Bài B — Xác định đúng nguồn config

1. Ghi `RABBITMQ_CONFIG_FILE` cho broker test và bảo đảm file được mount ở đúng đường dẫn.
2. Dùng `rabbitmq-diagnostics status` để đối chiếu vị trí config thực tế.
3. Chỉ ra `RABBITMQ_NODENAME` khác `spring.rabbitmq.host` của ứng dụng Java ở điểm nào.
4. Đề xuất cách xử lý nếu nodename thay đổi khiến node không thấy dữ liệu cũ mà **không xóa dữ liệu**.

### Bài C — So sánh `advanced.config` và policy

1. Viết một file `advanced.config` minh họa đúng Erlang syntax và đối chiếu cấu hình cùng ý nghĩa trong `rabbitmq.conf` nếu có hỗ trợ.
2. Trong vhost riêng, thiết lập policy DLX cho nhóm queue test và provision queue/binding đích.
3. Thử một message reject `requeue=false` rồi xác minh nó được dead-letter đúng nơi.
4. Giải thích vì sao policy/queue argument khác nhau về ownership và có thể xảy ra xung đột.

### Bài D — Kiểm thử TLS broker và client

1. Dùng certificate test hợp lệ và mount vào broker với quyền đọc phù hợp.
2. Bật AMQP TLS listener, cấu hình trust/hostname verification cho Java/Spring AMQP client.
3. Kiểm tra listener diagnostics và thực hiện một lần publish/consume thực tế.
4. Đánh giá nguy cơ nếu vô tình giữ listener không TLS hoặc tắt xác minh certificate.

Không thực hiện các thử nghiệm restart, đổi cookie, xóa volume hoặc can thiệp DLX trên broker production có dữ liệu thật.

## 14. Câu hỏi tự đánh giá

1. `rabbitmq.conf` và `advanced.config` khác nhau về cú pháp và trường hợp sử dụng nào?
2. Vì sao không nên đặt `RABBITMQ_NODENAME` như một key tùy ý trong `rabbitmq.conf`?
3. `RABBITMQ_CONFIG_FILE` ảnh hưởng điều gì? Tại sao giá trị đường dẫn phải được kiểm tra bên trong container?
4. `rabbitmq-diagnostics status`, `environment` và `listeners` cung cấp những loại bằng chứng cấu hình nào?
5. Port `15672` khác `5672` như thế nào? Java Client nên kết nối vào cổng nào cho AMQP không TLS?
6. Đổi `spring.rabbitmq.port` của ứng dụng có làm broker mở cổng mới không?
7. Trong mTLS, tại sao cấu hình certificate phía server chưa đủ nếu client không có đúng trust/certificates?
8. Khi nào nên dùng policy DLX, và tại sao policy không tự tạo DLQ/binding?
9. Nếu client khai báo queue với `x-argument` khác policy, cần kiểm tra quy tắc ưu tiên nào?
10. Tại sao `PRECONDITION_FAILED` do queue type mismatch không thể giải quyết bằng một lần restart?
11. Thay file ConfigMap trong Kubernetes có đồng nghĩa RabbitMQ tự hot reload tất cả config không?
12. Vì sao phải hạn chế quyền đọc Erlang cookie và tránh gửi toàn bộ output `environment` cho người khác?

**Tiêu chí hoàn thành:** người học phân biệt được `rabbitmq.conf`, `advanced.config` và biến môi trường; viết được cấu hình broker cơ bản; xác minh được file/giá trị có hiệu lực bằng diagnostics; hiểu lúc nào cần restart hoặc runtime policy; và biết thay đổi cấu hình an toàn cho một hệ thống RabbitMQ được ứng dụng Java/Spring AMQP sử dụng.
