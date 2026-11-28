# Cổng AMQP, cổng quản trị và cách ánh xạ cổng RabbitMQ

## Mục tiêu bài học

Khi chạy RabbitMQ bằng Docker, nhiều người mở được trang quản trị ở `http://localhost:15672` nhưng ứng dụng Java vẫn báo `Connection refused`, hoặc sửa cổng host thành `5673` rồi lại cấu hình `rabbitmq.conf` để broker nghe `5673`. Nguyên nhân thường không nằm ở exchange, queue hay publisher confirm: người học đang nhầm **giao thức**, **listener của RabbitMQ**, **cổng phía container** và **cổng công bố trên máy host**.

Bài thuộc chương **Môi trường thực hành** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Module hướng tới việc xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ: exchange, queue, binding, routing, Java hoặc Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, bảo mật và vận hành cluster. Trước khi học các kỹ thuật đó, bạn cần nối đúng **client → broker** và **trình duyệt → Management UI**.

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa cổng **AMQP 5672**, **AMQPS 5671**, **Management HTTP 15672** và **Management HTTPS 15671**.
2. Đọc cú pháp Docker `-p HOST_IP:HOST_PORT:CONTAINER_PORT` và xác định cổng đúng trong từng ngữ cảnh.
3. Chạy RabbitMQ lab cô lập với cổng host tùy chọn, ví dụ `5673 → 5672` và `15673 → 15672`.
4. Kết nối Java Client, Spring AMQP, trình duyệt và HTTP API tới **đúng host, cổng, giao thức và vhost**.
5. Giải thích vì sao `localhost` bên trong container ứng dụng không trỏ đến container RabbitMQ.
6. Kiểm tra ánh xạ bằng `docker port`, listener thực bằng `rabbitmq-diagnostics listeners` và quyền truy cập bằng công cụ TCP/HTTP phù hợp.
7. Phân biệt `Connection refused`, timeout, HTTP 401, `ACCESS_REFUSED`, lỗi TLS và lỗi sai topology `404 NOT_FOUND`.
8. Tránh công bố Management UI hoặc AMQP ra Internet khi thực hành.

> **Phạm vi:** Các ví dụ tập trung RabbitMQ 4.x, Docker bridge networking, Java Client và Spring AMQP. `rabbitmq:4-management` là image dành cho lab; ví dụ tài khoản/mật khẩu có chủ đích chỉ dùng ở máy cục bộ. Không áp dụng nguyên xi cấu hình port/password trên production. Bài này không thực hiện QA học thuật hoặc chạy bài thực nghiệm trực tiếp; người học có thể tự thực thi trong môi trường riêng.

## 1. Nhìn bảng cổng trước khi cấu hình

RabbitMQ là một broker có **nhiều listener**. Các cổng thường gặp:

| Cổng mặc định | Giao thức / chức năng | Ai kết nối? | Có sẵn trên lab `rabbitmq:4-management`? |
| --- | --- | --- | --- |
| **`5672/TCP`** | AMQP 0-9-1; AMQP 1.0 khi được hỗ trợ/bật | Java Client, Spring AMQP, ứng dụng publisher/consumer **không TLS** | **Có** theo cấu hình lab mặc định |
| **`5671/TCP`** | AMQP qua TLS, thường gọi **AMQPS** | Ứng dụng Java/Spring dùng TLS | **Không tự bật** chỉ vì dùng image management; phải cấu hình certificate/listener |
| **`15672/TCP`** | Management **HTTP**: giao diện web, REST API, `rabbitmqadmin` | Trình duyệt, `curl`, công cụ quản trị | **Có** trong image `-management` |
| **`15671/TCP`** | Management **HTTPS** qua TLS | Trình duyệt/API có xác thực TLS | **Chỉ khi đã cấu hình HTTPS listener** |
| `15692/TCP` | Prometheus HTTP metrics | Prometheus/scraper | Chỉ khi plugin `rabbitmq_prometheus` được bật |
| `15691/TCP` | Prometheus metrics over TLS | Monitoring với TLS | Chỉ khi plugin và listener TLS được cấu hình |
| `4369/TCP` | Erlang Port Mapper Daemon (epmd) | RabbitMQ nodes và CLI phân tán | Có thể hiện ở mạng nội bộ; **không công bố ra Internet** |
| `25672/TCP` | Erlang distribution, liên lạc cluster/CLI | Các RabbitMQ nodes và CLI | Thường có nội bộ; **không cần `-p` cho lab một node** |
| `5552/5551` | RabbitMQ Stream protocol, thường/tls | Stream clients | Tùy plugin/cấu hình |
| `1883/8883` | MQTT thường/TLS | MQTT clients | Tùy plugin/cấu hình |
| `61613/61614` | STOMP thường/TLS | STOMP clients | Tùy plugin/cấu hình |

**Hai điểm cần thuộc lòng:**

- **AMQP client không kết nối qua `15672`.** Đó là HTTP API/UI, không nói giao thức AMQP. Mở trang UI thành công **không chứng minh** cổng AMQP 5672 đang hoạt động.
- **Trình duyệt không mở `http://localhost:5672` để quản trị.** Cổng đó chờ AMQP protocol frames, không phục vụ HTML/REST.

Cổng trong bảng là **giá trị thường dùng**, không phải quy định bất biến. Operator, container, firewall, proxy và cấu hình `rabbitmq.conf` có thể dùng cổng khác. Luôn kiểm tra **listener runtime** trước khi kết luận.

### 1.1. Bốn từ dễ nhầm

| Khái niệm | Nghĩa | Ví dụ |
| --- | --- | --- |
| **Listener** | TCP socket broker **thực sự lắng nghe** bên trong môi trường chạy RabbitMQ | RabbitMQ nghe `0.0.0.0:5672` trong container |
| **Container port** | Cổng ở network namespace của container | `5672` là cổng RabbitMQ trong container |
| **Host port** | Cổng được Docker công bố ở máy chạy Docker | `5673` là cổng máy host |
| **Publish/mapping** | Luật chuyển kết nối đến host port sang container port | `127.0.0.1:5673 → container:5672` |

Từ “publish” ở Docker là **công bố cổng**, khác “publisher” của RabbitMQ là **gửi message**. Hai hành động không liên quan tới exchange, queue, routing key hay publisher confirms.

### 1.2. Phân biệt port và vhost

`5672` và `5673` là **cổng TCP**. `/` hoặc `lab_vhost` là **virtual host của RabbitMQ**, một namespace logic chứa exchanges, queues, bindings và permissions.

Một kết nối có thể tới **đúng port AMQP** nhưng vẫn thất bại vì:

- User/password không đúng.
- User không có permission trên vhost.
- Client chọn `/` trong khi tài nguyên nằm ở `lab_vhost`.
- Exchange/queue không tồn tại trong vhost mà client đang dùng.

**Không sửa port để chữa lỗi vhost**. Phân loại lỗi theo từng lớp mạng, xác thực và topology trước.

## 2. Sơ đồ: từ máy host tới RabbitMQ trong Docker

Giả sử Docker Engine/Docker Desktop chạy trên laptop và bạn chọn **host AMQP 5673, host Management 15673** để tránh trùng với broker khác.

```mermaid
flowchart LR
    subgraph HOST["Máy của người học (host)"]
        J["Java / Spring AMQP<br/>127.0.0.1:5673"]
        B["Browser / curl<br/>http://127.0.0.1:15673"]
    end
    subgraph DOCKER["Docker bridge / container rmq-ports-lab"]
        A["RabbitMQ AMQP listener<br/>container:5672"]
        M["Management HTTP listener<br/>container:15672"]
    end
    J -->|"Docker port mapping<br/>127.0.0.1:5673 → 5672"| A
    B -->|"Docker port mapping<br/>127.0.0.1:15673 → 15672"| M
```

Nhìn theo chiều truy cập:

```text
                         MÁY HOST                     CONTAINER RABBITMQ

Java/Spring Client  -->  127.0.0.1:5673  --Docker-->  0.0.0.0:5672 AMQP
Browser / curl      -->  127.0.0.1:15673 --Docker-->  0.0.0.0:15672 HTTP

Lưu ý:
  - Docker mapping ở host không đổi port listener của RabbitMQ.
  - Client chạy trên host dùng HOST PORT 5673.
  - rabbitmq-diagnostics chạy trong container thấy port 5672.
  - Không có mapping không có nghĩa broker không lắng nghe nội bộ.
```

Docker sử dụng cơ chế network translation/proxy tùy môi trường để chuyển lưu lượng. Điều quan trọng với người học là **đích từ góc nhìn client**, không cần giả định Docker Desktop chạy cùng một network namespace với host.

### 2.1. Công thức đọc `-p`

```text
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT IMAGE

Ví dụ:
-p 127.0.0.1:5673:5672

127.0.0.1 = địa chỉ host được phép nhận kết nối
5673      = cổng host nơi Java Client kết nối
5672      = cổng broker lắng nghe trong container

-p 127.0.0.1:15673:15672

15673     = cổng host nơi trình duyệt/curl kết nối
15672     = cổng HTTP Management bên trong container
```

Khi viết `-p 5673:5672` mà **không ghi host IP**, Docker thường công bố cổng trên **mọi network interface** (`0.0.0.0`, có thể cả IPv6). Với lab có mật khẩu đơn giản và Management HTTP không TLS, điều này là rủi ro. Ưu tiên `127.0.0.1:...` cho máy cá nhân.

**Không cần ánh xạ `4369`, `25672` hay `15692`** trong bài kiểm tra hai cổng cơ bản. Càng công bố nhiều port, bề mặt tấn công càng lớn.

## 3. Chuẩn bị trước khi tạo container

### 3.1. Yêu cầu

- Docker Engine hoặc Docker Desktop đã chạy.
- Terminal Linux/macOS Bash hoặc Windows PowerShell.
- Trình duyệt truy cập loopback.
- Nếu muốn thử Java Client: JDK 17+, Maven 3.9+.
- Không có RabbitMQ instance production dùng chung container, volume hoặc credentials với lab.
- Host ports `5673` và `15673` còn trống; có thể thay bằng cặp cổng khác nếu bị chiếm.

Kiểm tra Docker:

```bash
docker version
docker info
```

Nếu Docker daemon chưa chạy, lệnh sẽ báo lỗi kết nối đến Docker Engine; đây không phải lỗi RabbitMQ.

### 3.2. Kiểm tra cổng host trước khi chạy

Trên Windows PowerShell:

```powershell
# Có listener TCP nào đang trả lời ở host port dự định không?
Test-NetConnection 127.0.0.1 -Port 5673
Test-NetConnection 127.0.0.1 -Port 15673

# Xem local TCP listeners (chỉ để tham khảo, cần quyền phù hợp).
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 5673, 15673 } |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Trên Linux:

```bash
ss -ltn '( sport = :5673 or sport = :15673 )'
```

Trên macOS nếu có `lsof`:

```bash
lsof -nP -iTCP:5673 -sTCP:LISTEN
lsof -nP -iTCP:15673 -sTCP:LISTEN
```

**Diễn giải:** trước khi RabbitMQ lab chạy, `TcpTestSucceeded: False` hoặc không thấy listener là bình thường. Sau khi chạy, mong đợi kết nối thành công. Các công cụ host có thể hiển thị khác nhau với Docker Desktop, NAT hoặc userland proxy; **`docker port` và kiểm tra kết nối thực** là bằng chứng đáng tin hơn chỉ nhìn `ss`.

Nếu cổng đã bị chiếm, **không kết thúc một tiến trình lạ bằng `kill`/`taskkill`**. Xác định chủ sở hữu rồi đổi host port của lab.

## 4. Thực hành A — Chạy RabbitMQ với port mapping mặc định

Để hiểu cú pháp cơ bản, image chính thức có thể chạy với ánh xạ **cùng số cổng**. Chỉ thực hiện nếu 5672/15672 chưa được sử dụng:

```bash
# Chỉ dùng khi cổng host 5672 và 15672 rảnh.
# Không chạy cùng lúc với lệnh "rmq-ports-lab" ở phần kế tiếp.
docker run --rm -d --name rmq-ports-default -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=lab_vhost rabbitmq:4-management
```

Kiểm tra:

```bash
docker ps --filter name=rmq-ports-default
docker port rmq-ports-default
docker exec rmq-ports-default rabbitmq-diagnostics -q ping
docker exec rmq-ports-default rabbitmq-diagnostics -s listeners
```

**Kỳ vọng ánh xạ:**

```text
5672/tcp  -> 127.0.0.1:5672
15672/tcp -> 127.0.0.1:15672
```

**Kết nối từ host:**

- Java/Spring AMQP: `127.0.0.1:5672`.
- Browser: `http://127.0.0.1:15672/`.
- Management HTTP API: `http://127.0.0.1:15672/api/overview` (cần auth).

**Không nhầm:** RabbitMQ image `-management` bật plugin UI/HTTP API, nhưng **không tự bật TLS listeners** `5671` và `15671`. Nếu publish hai cổng TLS bằng Docker mà RabbitMQ không lắng nghe bên trong, client TLS vẫn thất bại.

Kết thúc container **lab riêng này** trước khi thực hành B:

```bash
# Chỉ khi đã xác minh đúng container lab không chứa dữ liệu cần giữ.
docker stop rmq-ports-default
```

Vì `--rm` được dùng và không mount volume, container lab được xóa sau khi dừng. Đây là hành vi chủ ý, **không** áp dụng với RabbitMQ production.

## 5. Thực hành B — Ánh xạ 5673 → 5672 và 15673 → 15672

Đây là phương án chính của bài. **Số cổng ở trái dấu hai chấm thay đổi, bên phải giữ nguyên**.

### 5.1. Một lệnh phù hợp mọi terminal

Lệnh **một dòng** chạy được trong PowerShell và terminal hỗ trợ Docker CLI:

```bash
docker run --rm -d --name rmq-ports-lab -p 127.0.0.1:5673:5672 -p 127.0.0.1:15673:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=lab_vhost rabbitmq:4-management
```

Nếu sử dụng Bash có thể xuống dòng với `\`:

```bash
docker run --rm -d \
  --name rmq-ports-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -e RABBITMQ_DEFAULT_USER=lab_user \
  -e RABBITMQ_DEFAULT_PASS=lab_only_123 \
  -e RABBITMQ_DEFAULT_VHOST=lab_vhost \
  rabbitmq:4-management
```

**Lưu ý PowerShell:** Không copy các dòng có `\` ở cuối theo cú pháp Bash vào PowerShell; dùng bản một dòng, hoặc sử dụng ký tự nối dòng backtick của PowerShell đúng cách. Mật khẩu `lab_only_123` **chỉ là dữ liệu huấn luyện**, sẽ lộ trong lệnh khởi chạy/container configuration; với production phải dùng Docker/Kubernetes Secrets và user/permissions tối thiểu.

### 5.2. Kiểm tra container và runtime

```bash
docker ps --filter name=rmq-ports-lab

# Nếu broker chưa sẵn sàng, docker exec ping có thể lỗi lúc startup.
docker exec rmq-ports-lab rabbitmq-diagnostics -q ping

# Listener thực bên trong container
docker exec rmq-ports-lab rabbitmq-diagnostics -s listeners

# Docker publish mapping từ host
docker port rmq-ports-lab

# Kiểm tra vhost/user lab (không cần in credentials)
docker exec rmq-ports-lab rabbitmqctl list_vhosts
docker exec rmq-ports-lab rabbitmqctl list_users
```

Kỳ vọng trong kết quả `docker port`:

```text
5672/tcp  -> 127.0.0.1:5673
15672/tcp -> 127.0.0.1:15673
```

Trong kết quả `rabbitmq-diagnostics -s listeners`, mong đợi có ít nhất:

```text
Interface: [::], port: 5672, protocol: amqp
Interface: [::], port: 15672, protocol: http
```

**Không kỳ vọng listener bên trong hiển thị 5673 hoặc 15673.** Những cổng đó là phần Docker host mapping, không phải thông số `rabbitmq.conf` của broker.

Nếu listener hiển thị `0.0.0.0`, `[::]` hoặc địa chỉ khác tùy nền tảng IPv4/IPv6 thì vẫn phải kiểm tra thực tế. Broker listener phải có khả năng nhận traffic từ network namespace của container; nếu broker chỉ bind vào `127.0.0.1` **bên trong container**, Docker publish forwarding từ host có thể không truy cập được. Đừng đổi listener address một cách mù quáng; xác minh runtime.

### 5.3. Kết nối UI và HTTP API từ host

Mở trình duyệt:

```text
URL:       http://127.0.0.1:15673/
Username:  lab_user
Password:  lab_only_123
Vhost:     lab_vhost
```

Quy trình:

1. UI hiển thị màn hình đăng nhập RabbitMQ Management.
2. Đăng nhập tài khoản lab.
3. Xem **Overview**, **Connections** và **Queues and Streams**.
4. Nếu Management UI đã mở nhưng chưa thấy connection nào, điều này **bình thường**: chưa chạy Java Client.
5. Chọn đúng vhost `lab_vhost` để không nhầm tài nguyên trong default vhost `/`.

Kiểm tra API ở terminal:

```bash
# Không cung cấp credentials: một HTTP 401 có thể là dấu hiệu
# HTTP listener/API đã nhận request và yêu cầu xác thực.
curl -i http://127.0.0.1:15673/api/overview
```

Với Windows PowerShell, lệnh `curl` có thể là alias `Invoke-WebRequest`. Dùng:

```powershell
curl.exe -i http://127.0.0.1:15673/api/overview
```

Một response HTTP `401 Unauthorized` trong ví dụ không có credentials **không đồng nghĩa port mapping lỗi**; ngược lại, request đã tới HTTP API. Một lỗi `Failed to connect`/`Connection refused` mới gợi ý lớp TCP/mapping/listener không hoạt động.

Để gọi API có authentication, dùng công cụ quản lý credentials được cấp quyền; tránh đưa mật khẩu thật vào URL, shell history, ảnh chụp hoặc issue tracker. Chỉ riêng việc mở UI/GET API không gửi AMQP message.

### 5.4. Kiểm tra cổng AMQP từ host

Trên Windows:

```powershell
Test-NetConnection 127.0.0.1 -Port 5673
Test-NetConnection 127.0.0.1 -Port 15673
```

Trên Linux/macOS nếu có `nc`:

```bash
nc -vz 127.0.0.1 5673
nc -vz 127.0.0.1 15673
```

Kết quả TCP connect thành công **chỉ chứng minh socket chấp nhận kết nối**. Nó **chưa** chứng minh:

- Ứng dụng nói đúng AMQP protocol.
- User/password được broker xác thực.
- Vhost hợp lệ và user có quyền.
- Exchange/queue/binding đã được khai báo.
- Publisher confirm/consumer ACK hoạt động.

Để kiểm tra AMQP thực sự, chạy một Java Client smoke test như phần 7.

## 6. Bảng địa chỉ theo vị trí chạy của client

Đây là phần quan trọng nhất khi chuyển từ máy cá nhân sang Docker Compose/Kubernetes.

| Client nằm ở đâu? | Hostname nên dùng | AMQP port | Management URL |
| --- | --- | ---: | --- |
| Java chạy **trực tiếp trên máy host**, lab B | `127.0.0.1` | **5673** | `http://127.0.0.1:15673` |
| Browser/curl trên **máy host**, lab B | `127.0.0.1` | Không dùng AMQP | **`15673`** |
| `docker exec` **bên trong RabbitMQ container** | RabbitMQ local listener | **5672** | `http://127.0.0.1:15672` nếu Management local sẵn |
| App **container cùng Docker Compose network** | `rabbitmq` (tên service) | **5672** | `http://rabbitmq:15672` nếu được phép |
| App container **khác network** | Không tự thấy service DNS | Không có kết nối cho tới khi cấu hình network | Không tự dùng localhost |
| App ở máy khác trên LAN | IP/DNS host thật, nếu được phép publish ra interface đó | Host port đã mở theo firewall | HTTP Management nên qua HTTPS/private access |
| App trong Kubernetes cùng namespace/network | Service DNS của broker | **Service port**, thường 5672 hoặc TLS 5671 | Service management port nếu được expose nội bộ |
| Người vận hành qua `kubectl port-forward` | `127.0.0.1` trên laptop | Local port được forward | Local management port được forward |

### 6.1. Tại sao `localhost` không luôn chỉ RabbitMQ?

Mỗi container trên Docker bridge thường có **network namespace riêng**:

```text
Máy host:
  localhost = chính máy host / Docker host networking endpoint

Container "orders-api":
  localhost = chính container orders-api
  KHÔNG PHẢI container rabbitmq

Container "rabbitmq":
  localhost = chính container RabbitMQ

Nếu orders-api và rabbitmq cùng Compose network:
  orders-api -> rabbitmq:5672  [đúng]
  orders-api -> localhost:5672 [sai, trừ khi RabbitMQ nằm cùng namespace]
  orders-api -> localhost:5673 [sai, đây không phải host port của app container]
```

Đừng hardcode `127.0.0.1` ở Spring Boot rồi chạy ứng dụng trong container tách biệt; lỗi `Connection refused` rất thường do app đang gọi **chính nó**.

### 6.2. Host port không phải service-to-service port

Nếu Docker Compose file có:

```yaml
ports:
  - "127.0.0.1:5673:5672"
  - "127.0.0.1:15673:15672"
```

Khi cùng Compose network, app vẫn kết nối RabbitMQ service ở `rabbitmq:5672`. Port `5673` chỉ dùng để **công bố ra host**. Không cần đổi service-to-service connection khi sửa host port từ `5673` thành `5674`.

**`expose` khác `ports`:** `expose` ghi cổng dự kiến sử dụng nội bộ, không công bố ra host. Các containers trong cùng network vẫn có thể kết nối container port dù không có `ports` hay `expose`, miễn là listener/firewall/permissions cho phép.

## 7. Java Client: smoke test thật qua cổng AMQP

Để chứng minh kết nối không chỉ dừng ở TCP handshake, ta tạo **một queue tạm độc quyền** trong vhost lab, publish một message qua default exchange, nhận lại và gửi manual ACK.

### 7.1. Project Maven tối thiểu

```text
rabbitmq-port-smoke/
├── pom.xml
└── src/main/java/vn/example/PortSmoke.java
```

Nội dung `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>rabbitmq-port-smoke</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.38.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Phiên bản RabbitMQ Java Client ở trên là một phiên bản đã phát hành tính đến thời điểm soạn bài, dùng làm ví dụ **pin dependency cho lab**. Khi đưa vào ứng dụng thật, hãy theo BOM và bản vá bảo mật do tổ chức phê duyệt; Java Client phát hành độc lập với RabbitMQ Server.

### 7.2. Mã chạy từ host

Tạo `src/main/java/vn/example/PortSmoke.java`:

```java
package vn.example;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public final class PortSmoke {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();

        // Ứng dụng chạy trên HOST, nên dùng host port 5673.
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5673")));
        factory.setVirtualHost("lab_vhost");
        factory.setUsername("lab_user");
        factory.setPassword(password);
        factory.setConnectionTimeout(5000);

        try (Connection connection =
                 factory.newConnection("port-smoke-host");
             Channel channel = connection.createChannel()) {

            // Server-generated queue name, không durable, exclusive,
            // auto-delete. Tài nguyên chỉ dùng trong connection lab.
            AMQP.Queue.DeclareOk declared =
                channel.queueDeclare("", false, true, true, null);
            String queueName = declared.getQueue();

            channel.confirmSelect();
            byte[] data = "port-mapping-ok"
                .getBytes(StandardCharsets.UTF_8);

            // Default exchange "", routingKey = server-named queue.
            channel.basicPublish(
                "", queueName, true, MessageProperties.BASIC, data);
            channel.waitForConfirmsOrDie(5000);

            GetResponse delivery = channel.basicGet(queueName, false);
            if (delivery == null) {
                throw new IllegalStateException("Broker không trả message");
            }

            String body = new String(
                delivery.getBody(), StandardCharsets.UTF_8);
            if (!"port-mapping-ok".equals(body)) {
                throw new IllegalStateException(
                    "Sai nội dung message: " + body);
            }

            channel.basicAck(
                delivery.getEnvelope().getDeliveryTag(), false);

            System.out.printf(
                "PASS: host=%s port=%d vhost=lab_vhost queue=%s body=%s%n",
                factory.getHost(), factory.getPort(), queueName, body);
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }
}
```

**Tại sao test này đáng tin hơn `nc`?** Vì nó kiểm tra cùng lúc TCP, AMQP connection handshake, user/password, vhost, queue declare, publish/confirm, routing qua default exchange, delivery và manual ACK.

**Giới hạn:** Queue tạm non-durable, message không persistent; bài này **chỉ kiểm tra kết nối và mapping**, không tuyên bố độ bền qua restart. Với nghiệp vụ thật, cần durable exchange/queue, publisher confirms có correlation/outbox, manual consumer ACK sau DB commit và idempotency.

### 7.3. Chạy bằng Bash

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5673
export RABBITMQ_PASSWORD=lab_only_123

mvn -q compile exec:java -Dexec.mainClass=vn.example.PortSmoke
```

PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5673"
$env:RABBITMQ_PASSWORD = "lab_only_123"

mvn -q compile exec:java "-Dexec.mainClass=vn.example.PortSmoke"
```

Kết quả kỳ vọng tương tự:

```text
PASS: host=127.0.0.1 port=5673 vhost=lab_vhost
      queue=amq.gen-... body=port-mapping-ok
```

Queue name ngẫu nhiên khác mỗi lần. Khi chương trình đóng connection, queue exclusive/auto-delete sẽ bị dọn. Một cảnh báo logging SLF4J do chưa cấu hình backend có thể xuất hiện tùy Java Client dependency nhưng **không đồng nghĩa kiểm tra AMQP thất bại**.

### 7.4. Nếu Java chạy trong container thay vì host

Phần code không đổi, chỉ chỉnh:

```text
RABBITMQ_HOST=rabbitmq
RABBITMQ_PORT=5672
RABBITMQ_PASSWORD=<mật khẩu lab từ secret/compose>
```

Container ứng dụng phải ở **cùng Docker network** với service tên `rabbitmq`. `127.0.0.1:5673` sẽ không đúng trong trường hợp này. Để so sánh, hãy chạy cùng smoke test từ máy host trước, rồi từ app container trong môi trường Compose ở phần 9.

## 8. Spring AMQP: hai cấu hình theo nơi ứng dụng chạy

### 8.1. Spring Boot chạy trên máy host

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5673
    username: lab_user
    password: ${RABBITMQ_PASSWORD}
    virtual-host: lab_vhost
    connection-timeout: 5s
    requested-heartbeat: 30s
```

Nếu dự án Spring Boot sử dụng Spring AMQP auto-configuration, các khóa `spring.rabbitmq.*` trên điều khiển connection factory của client. Không gán `spring.rabbitmq.port: 15673` vì “UI mở được”; ứng dụng sẽ nói AMQP vào HTTP Management và thất bại.

### 8.2. Spring Boot chạy trong Docker Compose cùng RabbitMQ

```yaml
spring:
  rabbitmq:
    host: rabbitmq
    port: 5672
    username: lab_user
    password: ${RABBITMQ_PASSWORD}
    virtual-host: lab_vhost
    connection-timeout: 5s
    requested-heartbeat: 30s
```

Chỉ **hostname/port** thay đổi vì client chạy trong network khác; user/password/vhost có thể giữ nguyên. **Không đổi `rabbitmq.conf` để listener từ 5672 thành 5673** chỉ vì port host là 5673.

### 8.3. Nếu ứng dụng dùng AMQPS

Lúc dùng TLS, cấu hình sẽ khác nhiều hơn số cổng:

- Broker phải có **AMQP TLS listener** hoạt động; thường cổng **5671 container**.
- Java/Spring phải dùng SSL/TLS, trust CA, xác minh hostname/SAN và có thể client certificates khi mTLS.
- URI phải đúng `amqps://...` nếu dùng URI configuration, không nhầm với `https://...`.
- Nếu Docker publish `127.0.0.1:5674:5671`, Java trên host kết nối **5674** với TLS; container cùng network dùng **5671**.
- Số host port khác 5671 **không tự làm TLS mất tác dụng**, nhưng certificate hostname phải khớp tên server client sử dụng.

**Không bật `useSslProtocol()` rồi chỉ trỏ vào lab `5672` non-TLS**, cũng không tắt xác minh certificate để làm kết nối “hết lỗi”.

## 9. Docker Compose: phân biệt host port và DNS service

Đây là phương án nên dùng khi bài thực hành có cả publisher/consumer container và RabbitMQ. Compose tạo một network mặc định cho project, và mỗi service được tìm bằng **tên service**.

### 9.1. File `compose.yaml` mẫu

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: lab_user
      RABBITMQ_DEFAULT_PASS: lab_only_123
      RABBITMQ_DEFAULT_VHOST: lab_vhost
    ports:
      # Để app trên HOST có thể truy cập cặp host ports:
      - "127.0.0.1:5673:5672"
      - "127.0.0.1:15673:15672"
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

  # MẪU tích hợp: chỉ thêm service này nếu bạn có image
  # vn-example/rabbitmq-port-smoke:lab được build trong project riêng.
  # app:
  #   image: vn-example/rabbitmq-port-smoke:lab
  #   environment:
  #     RABBITMQ_HOST: rabbitmq
  #     RABBITMQ_PORT: "5672"
  #     RABBITMQ_PASSWORD: lab_only_123
  #   depends_on:
  #     rabbitmq:
  #       condition: service_healthy
```

**Không cần `networks` tường minh:** Compose tự tạo project network để container `app` phân giải tên `rabbitmq`. Không dùng IP động container vì IP có thể thay đổi sau recreate.

**`depends_on: condition: service_healthy`** giúp khởi động app khi healthcheck của broker đạt, nhưng **không thay thế** retry/recovery của client, xác thực vhost, topology provisioning hay xử lý khi broker restart về sau.

Tài khoản trong YAML là **demo password**; nếu dùng repo chia sẻ, hãy thay bằng secret management và không commit credential thật. Image không mount volume nên dữ liệu mất khi container bị loại bỏ/recreated; đây là lab tạm thời.

### 9.2. Lệnh Compose

```bash
# Chạy tại thư mục có compose.yaml
docker compose up -d
docker compose ps
docker compose port rabbitmq 5672
docker compose port rabbitmq 15672
docker compose exec rabbitmq rabbitmq-diagnostics -s listeners
docker compose exec rabbitmq rabbitmqctl list_vhosts
```

Kỳ vọng:

- `docker compose port rabbitmq 5672` trả host port **5673** (và host bind).
- `docker compose port rabbitmq 15672` trả host port **15673**.
- `rabbitmq-diagnostics` trong container vẫn báo listener `5672`/`15672`.
- Nếu thêm `app` service cùng project, `RABBITMQ_HOST=rabbitmq` và `RABBITMQ_PORT=5672`.

**Không chạy đồng thời** `docker run --name rmq-ports-lab` và Compose dùng cùng host ports `5673/15673`. Chọn một phương án; nếu không, container khởi động sau sẽ báo **address/port already allocated**.

### 9.3. Compose không cần publish AMQP để app cùng network dùng được

Nếu lab **chỉ** có các services trong cùng Compose network và không cần Java trên host, bạn có thể bỏ:

```yaml
ports:
  - "127.0.0.1:5673:5672"
```

App container vẫn có thể gọi `rabbitmq:5672` trên network nội bộ. Chỉ cần công bố cổng host khi có client **ngoài network** cần truy cập. Có thể giữ Management port host local cho browser, nhưng nên tắt hoặc giới hạn quyền nếu không dùng.

## 10. Port conflict và cách đổi cổng an toàn

### 10.1. Trường hợp nhiều RabbitMQ labs cùng máy

Hai containers có thể cùng lắng nghe `5672` **bên trong từng container**, vì chúng có network namespaces khác nhau. Điều không thể làm cùng lúc là **cùng bind một host IP:port**.

| Lab | Container AMQP | Host AMQP | Container HTTP | Host HTTP |
| --- | ---: | ---: | ---: | ---: |
| `rmq-lab-a` | 5672 | 5673 | 15672 | 15673 |
| `rmq-lab-b` | 5672 | 5674 | 15672 | 15674 |
| `rmq-lab-c` | 5672 | 5675 | 15672 | 15675 |

Dù các containers đều có `container:5672`/`container:15672`, mỗi host port phải khác trong cùng interface.

Ví dụ tạo một lab B độc lập, **chỉ nếu host ports mới còn trống**:

```bash
docker run --rm -d --name rmq-lab-b -p 127.0.0.1:5674:5672 -p 127.0.0.1:15674:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=lab_vhost rabbitmq:4-management
```

**Không đổi RabbitMQ listener trong container thành 5674**. Thay host port không làm đổi exchange, queue, vhost, user, credentials hay RabbitMQ node internals.

### 10.2. Một cổng host không được map đến hai containers cùng lúc

Khi bạn thấy lỗi Docker kiểu:

```text
Ports are not available: exposing port TCP
127.0.0.1:5673 ... bind: address already in use
```

Hướng xử lý:

1. Chạy `docker ps` để biết container nào đã publish cổng này.
2. Xác nhận có service khác (database, RabbitMQ local, ứng dụng) đang sử dụng.
3. Chọn host port khác, ví dụ `5676`, và cập nhật **duy nhất** client chạy từ host.
4. Giữ container port `5672` nếu broker vẫn nghe mặc định.
5. Chạy `docker port` + smoke test để xác nhận.

Không hủy container của người khác hoặc thay firewall production chỉ để giải phóng cổng cho bài học.

### 10.3. Mapping không tự thay đổi khi container đã tạo

Các `-p` mappings thường được quyết định lúc **tạo container**. Không có cách sửa port mapping của một container Docker đã chạy như sửa giá trị trong config ứng dụng.

Nếu muốn đổi host port của **container lab không có dữ liệu cần giữ**, có thể dừng/xóa rồi tạo container mới với `-p` khác. Nếu container có **data volume thật**, phải quản lý lifecycle/volume và backups trước khi recreate. **Không xóa volume production để đổi port**.

## 11. Listener RabbitMQ khác Docker mapping như thế nào?

Có hai lớp cấu hình độc lập.

### 11.1. Cấu hình broker `rabbitmq.conf`

Ví dụ mô tả listener:

```ini
# Chỉ minh họa cấu hình RabbitMQ, không phải Docker.
listeners.tcp.default = 5672
management.tcp.port = 15672
```

Khi RabbitMQ đã lắng nghe hai cổng này trong container, Docker có thể publish ra host **5673 và 15673** mà không cần sửa `rabbitmq.conf`.

Ngược lại, nếu bạn chủ động đổi:

```ini
listeners.tcp.default = 5678
management.tcp.port = 15678
```

thì Docker mapping cũng phải trỏ đến **container ports mới**, ví dụ:

```text
-p 127.0.0.1:5673:5678
-p 127.0.0.1:15673:15678
```

Nhưng đây là **hai bước cấu hình**, không phải một hiệu ứng tự động. Không cần thực hiện trường hợp này để học port mapping.

### 11.2. Mở cổng Docker không khiến RabbitMQ tự tạo listener

Giả sử bạn chạy:

```text
-p 127.0.0.1:5674:5671
-p 127.0.0.1:15674:15671
```

Nó chỉ công bố **container ports 5671 và 15671**. Nếu broker không được cấu hình AMQP TLS/Management HTTPS:

- `rabbitmq-diagnostics listeners` **không** có 5671/15671.
- Java `amqps://127.0.0.1:5674` và browser `https://127.0.0.1:15674` không hoạt động.
- Sửa lỗi bằng cách **cấu hình TLS listeners/certificates đúng** hoặc quay về port non-TLS trong lab cô lập, chứ không dùng `http` tới TLS port.

**Cần phân biệt:** `5671` là **AMQP over TLS**, `15671` là **HTTPS** cho Management; TLS là lớp bảo mật, không biến hai giao thức thành một.

### 11.3. TLS lab và production

Trong production, nên:

1. Cấu hình broker AMQP TLS listener cùng certificate/private key và CA phù hợp.
2. Dùng `amqps`, client truststore/CA và hostname verification; mTLS khi chính sách yêu cầu.
3. Cấu hình Management HTTPS listener độc lập hoặc đặt Management phía sau reverse proxy TLS được bảo vệ.
4. Chỉ công bố Management qua private network, VPN/bastion hoặc ingress có auth/ACL.
5. Không log private keys, password hay URI chứa credentials; lưu secrets trong cơ chế bảo mật được phê duyệt.
6. Test certificate expiration/rotation và SNI/SAN khi chạy qua load balancer.

**Không dùng `useSslProtocol()` với broker chỉ nghe plaintext và không tắt certificate verification để làm bài “qua test”.** Docker `-p` không hỗ trợ làm TLS handshake thay cho broker/proxy.

## 12. HTTP Management, AMQP và CLI là ba con đường khác nhau

Người học thường gộp mọi thứ dưới tên “kết nối RabbitMQ”. Thực tế có nhiều phương thức:

| Công cụ | Cổng/giao thức thường dùng | Mục tiêu |
| --- | --- | --- |
| Java `ConnectionFactory` | `5672`/`5671` AMQP | Publish/consume, declare topology |
| Spring `RabbitTemplate` | `5672`/`5671` AMQP | Publish, confirms/returns |
| Spring `@RabbitListener` | `5672`/`5671` AMQP | Consume, manual ACK |
| Browser Management UI | `15672` HTTP hoặc `15671` HTTPS | Xem exchange/queue/binding/metrics |
| `curl /api/overview` | `15672`/`15671` HTTP(S) | REST API |
| `rabbitmq-diagnostics`/`rabbitmqctl` | Erlang distribution/epmd tới node | Nội bộ vận hành/CLI node, **không dùng AMQP 5672** |
| Prometheus scraper | `15692` HTTP nếu bật plugin | Thu thập metrics |

### 12.1. Vì sao `rabbitmqctl` chạy từ host không dùng port 5673?

`rabbitmqctl` là CLI quản trị node qua **Erlang distribution** và xác thực bằng Erlang cookie, không phải AMQP publisher. Nó không tự biến cổng `-p 5673:5672` thành đường để gọi RabbitMQ CLI.

Trong bài lab, cách dễ nhất:

```bash
docker exec rmq-ports-lab rabbitmqctl list_vhosts
docker exec rmq-ports-lab rabbitmq-diagnostics -s listeners
```

Không cần công bố `4369` hoặc `25672` ra host. Đối với cluster production, CLI cần node names/cookie/nội bộ network và quyền phù hợp; đừng mở distribution port công khai chỉ để có thể gọi CLI từ laptop.

### 12.2. Prometheus port không đồng nghĩa Management port

Nếu muốn đo queue backlog, consumer count, publisher confirms hoặc resource alarms bằng Prometheus, cần plugin `rabbitmq_prometheus` và listener tương ứng. Thường dùng `15692` nội bộ.

```bash
# Chỉ khi lab cần Prometheus, không phải yêu cầu cho bài này.
docker exec rmq-ports-lab rabbitmq-plugins enable rabbitmq_prometheus
docker exec rmq-ports-lab rabbitmq-diagnostics -s listeners
```

**Chú ý:** Nếu container **không được tạo với `-p` cho 15692**, việc bật plugin chỉ khiến scraper trong cùng network có thể truy cập listener (nếu network/ACL cho phép), không tự bổ sung mapping host. Muốn cho scraper từ host truy cập, phải cấu hình publish/cổng host có chủ đích và cân nhắc bảo mật. Không công bố Prometheus metrics ra Internet.

## 13. Kubernetes: port-forward không giống Service port

Khi học lên mức cluster, cặp host/container của Docker tương ứng một phần với **Service port / targetPort / local port-forward** ở Kubernetes.

Ví dụ ý tưởng:

```text
Spring app trong Kubernetes:
  host = rabbitmq.messaging.svc.cluster.local
  port = Service port (ví dụ 5672)

RabbitMQ Pod:
  AMQP listener = targetPort 5672
  HTTP Management = targetPort 15672

Người quản trị trên laptop:
  kubectl port-forward svc/<rabbitmq-service> 5673:5672 15673:15672
  Java local -> 127.0.0.1:5673
  Browser local -> http://127.0.0.1:15673
```

Các lệnh **chỉ để minh họa môi trường đã cấp quyền**:

```bash
# Lệnh read-only: kiểm tra services trong namespace
kubectl -n messaging get svc

# Khi service thực sự có các ports tương ứng:
kubectl -n messaging port-forward svc/rabbitmq 5673:5672 15673:15672
```

Tên service `rabbitmq`/namespace `messaging` phải được thay bằng tên thật; RabbitMQ Cluster Operator có thể tạo nhiều services với vai trò khác nhau. Port-forward chỉ có hiệu lực **khi phiên terminal còn chạy** và có thể bị ngắt khi pod/network thay đổi. Nó hữu ích cho debug, **không phải đường kết nối production HA**.

**Không nhập `127.0.0.1:5673` vào cấu hình của một app Pod** chỉ vì laptop đang port-forward. Pod vẫn phải kết nối **Service DNS** theo cluster network. Cũng không đồng nhất Kubernetes NodePort/Ingress/LoadBalancer với Docker `-p` mà chưa hiểu network và security boundaries.

## 14. Bảng chẩn đoán lỗi theo từng lớp

| Triệu chứng | Nguyên nhân đáng kiểm tra | Cách xác minh | Hướng xử lý |
| --- | --- | --- | --- |
| `docker run` báo `address already in use` | Host port đã bị chiếm | `docker ps`, `Get-NetTCPConnection`/`lsof` | Đổi **host port**, giữ container port |
| `docker ps` không thấy container | Container chưa chạy hoặc đã exit | `docker ps -a`, `docker logs` | Kiểm tra startup/image/config |
| `docker port` đúng nhưng Java `Connection refused` | Listener chưa sẵn sàng, wrong IP/port, container down | `rabbitmq-diagnostics listeners`, TCP test | Khởi động broker, dùng đúng `5673` từ host |
| `localhost:5672` không kết nối, `localhost:5673` thành công | Mapping host `5673:5672` | `docker port` | Java host dùng 5673 |
| Java container gọi `localhost:5673` bị refused | Localhost của **app container**, không phải broker | Compose network/DNS, app config | Gọi `rabbitmq:5672` |
| Browser mở `http://127.0.0.1:5673` bị lỗi | Cổng 5673 là AMQP, không HTTP | `docker port` | Dùng `http://127.0.0.1:15673` |
| Java AMQP tới `15673` bị `protocol/header` lỗi | Đang nói AMQP vào HTTP listener | Logs, effective port | Dùng AMQP host port 5673 |
| HTTP API trả `401 Unauthorized` | API hoạt động nhưng chưa xác thực | `curl -i /api/overview` | Dùng account/credentials có quyền |
| UI trả `403 Forbidden` | Account đã auth nhưng thiếu role/permissions | User tags, server logs | Cấp quyền phù hợp, không dùng admin app user |
| `ACCESS_REFUSED` khi AMQP connect | Wrong password/vhost permissions/guest restriction | Server auth logs, `list_users`, `list_permissions` | Sửa account và vhost, không đổi cổng mù |
| TLS handshake error ở 5672 | Client dùng TLS vào listener plaintext | `listeners`, Java SSL config | TLS listener đúng 5671 (hoặc mapped host port) |
| HTTP tới 15671 báo SSL/protocol error | Dùng sai scheme/HTTPS chưa bật | `listeners`, certificate | Bật HTTPS listener và dùng `https://` |
| `404 NOT_FOUND - no exchange` sau khi đã connect | Exchange không tồn tại trong vhost | `list_exchanges -p` | Provision/sửa tên exchange, mở channel mới |
| `312 NO_ROUTE` | Exchange tồn tại nhưng binding không match | `list_bindings`, returns | Sửa routing/binding; không liên quan port mapping |
| `406 PRECONDITION_FAILED` | Redeclare queue/exchange sai thuộc tính | Queue/exchange inventory | Sửa declaration, không xóa queue chứa dữ liệu |
| Cổng TCP mở nhưng Java auth timeout | Broker overload, TLS mismatch, network proxy, startup chưa xong | Broker logs, handshake, alarms | Kiểm tra từ socket tới protocol/auth |
| `rabbitmqctl` từ host không kết nối qua 5673 | CLI cần Erlang distribution, không phải AMQP | `docker exec ... rabbitmqctl` | Dùng CLI trong container hoặc môi trường quản trị đúng |
| `http://127.0.0.1:15673` vào được từ LAN | Host port bị công bố rộng hoặc firewall/proxy sai | `docker port`, host bind addr | Bind `127.0.0.1`, kiểm soát firewall/auth |
| Browser UI vào được nhưng publisher không thể connect | 15672 listener khỏe, AMQP listener không nhất thiết khỏe | Check riêng 5672 + Java handshake | Xác minh cả hai cổng và vhost |
| App chạy trong Compose chỉ truy cập được sau restart | Race startup, broker chưa ready, missing recovery | Healthcheck, logs, client retries | Readiness + retries/reconnect đúng lifecycle |

### 14.1. Quy trình 6 bước khi “không kết nối được RabbitMQ”

**Bước 1 — Xác định client chạy ở đâu.** Host, Compose container, VM hay Pod? Ghi lại effective hostname/port. Không thay IP/cổng theo cảm giác.

**Bước 2 — Xác định giao thức.** AMQP, AMQPS, HTTP, HTTPS hay Erlang CLI? Dùng đúng cổng/protocol.

**Bước 3 — Kiểm tra công bố cổng.** Với Docker từ host, chạy `docker port <container>`. Nếu không có ánh xạ mong đợi, phải điều chỉnh cách tạo container, không sửa Java để gọi cổng nội bộ không được công bố.

**Bước 4 — Kiểm tra listener thực.** Chạy `docker exec ... rabbitmq-diagnostics -s listeners`. Cổng không xuất hiện trong danh sách listener nghĩa là broker không nhận kết nối ở đó.

**Bước 5 — Kiểm tra TCP và handshake.** `Test-NetConnection` hoặc `nc` rồi Java smoke test/HTTP API. TCP connect thành công **không bảo đảm** auth/vhost/TLS đúng.

**Bước 6 — Chỉ khi connect thành công mới kiểm tra topology.** `list_exchanges`, `list_queues`, `list_bindings`, permissions và confirms/returns. Đừng chữa `404 no exchange` bằng cách thay `5673` thành `15673`.

### 14.2. Mẫu nhật ký chẩn đoán

```text
Environment:                  local Docker lab B
Client location:              Windows host
Client protocol:              AMQP 0-9-1 (no TLS)
Effective endpoint:           127.0.0.1:5673
Docker port mapping:          5673 -> 5672
Broker AMQP listener:         5672
Broker Management listener:   15672
Management URL from host:     http://127.0.0.1:15673
Vhost / username:             lab_vhost / lab_user
TCP connect test:             PASS
AMQP Java smoke test:         PASS
HTTP /api/overview (no auth): 401 expected
Exchange/queue scope:         lab only
Secrets in logs:              NONE
Decision:                     PASS / FAIL / INCOMPLETE
```

Thông tin này đủ để người khác kiểm tra routing sau đó mà không phải đoán mỗi công cụ đang kết nối tới node/vhost nào.

## 15. Bảo mật khi công bố cổng

### 15.1. Các mặc định dễ gây rủi ro

```text
-p 5672:5672
-p 15672:15672
```

Khi thiếu host IP, Docker thường bind ra **mọi interface**. Trên laptop nối Wi-Fi công cộng hoặc một máy có public IP, RabbitMQ/Management có thể bị truy cập ngoài ý muốn nếu firewall cho phép.

Thay bằng:

```text
-p 127.0.0.1:5673:5672
-p 127.0.0.1:15673:15672
```

Đây là phòng vệ cho **local lab**, không phải chiến lược security đầy đủ. Các phiên bản Docker Engine cũ trước **28.0.0** có caveat liên quan tới việc host cùng LAN có thể truy cập port được bind vào loopback trong một số cấu hình; nên cập nhật Docker và dùng firewall nếu yêu cầu bảo mật chặt.

### 15.2. Không dùng user `guest` để nối từ app container

RabbitMQ có user mặc định `guest` nhưng mặc định **chỉ được phép kết nối local loopback từ góc nhìn broker**. Một ứng dụng ở container khác qua bridge network bị xem như remote client, nên `guest/guest` có thể bị từ chối dù host/port đúng.

**Không sửa:**

```ini
# KHÔNG KHUYẾN NGHỊ: làm mất bảo vệ mặc định của guest.
loopback_users = none
```

Hãy tạo user ứng dụng riêng, cấp permissions trên **đúng vhost**. Bài đã dùng `lab_user` qua biến môi trường khởi tạo image. Trong production, giới hạn từng user có quyền `configure`/`write`/`read` cần thiết, ưu tiên TLS và secret management.

### 15.3. Management UI là bề mặt quản trị

UI/HTTP API có thể đọc topology và thực hiện hành động thay đổi/xóa resources tùy quyền. Do đó:

- Không công bố `15672` ra Internet bằng image lab có password đơn giản.
- Dùng VPN/bastion/private network, reverse proxy có TLS, authentication/authorization và audit.
- Không để dev/test account có role quản trị production.
- Bật `management` chỉ nơi cần; tách quyền monitor read-only với quyền mutate.
- API screenshots/logs có thể chứa topology và thông tin nhạy cảm; lọc trước khi chia sẻ.
- Docker `127.0.0.1` binding không phải quyền truy cập của RabbitMQ; vẫn cần đúng account/vhost.

### 15.4. Cluster port không phải cổng ứng dụng

`4369` và `25672` phục vụ Erlang node discovery/distribution và CLI, liên quan cluster cookies/names. Không mở ra public Internet chỉ để Docker host `rabbitmqctl` chạy được. Với production cluster, cấu hình mạng nội bộ giữa nodes theo hướng dẫn RabbitMQ và hạn chế quyền truy cập.

Publisher/consumer app bình thường chỉ cần AMQP/AMQPS listener; browser/admin cần Management endpoint được bảo vệ; observability dùng Prometheus listener nội bộ nếu bật plugin.

## 16. Bài tập kiểm chứng, lỗi có chủ đích và đáp án

### Bài 1 — Đọc mapping

Cho:

```text
-p 127.0.0.1:5678:5672
-p 127.0.0.1:15678:15672
```

**Hỏi:** Java Client chạy trên host dùng port nào? Browser vào URL nào? Trong container `rabbitmq-diagnostics listeners` hiển thị cổng nào?

> **Đáp án:** Java host dùng **5678**; browser `http://127.0.0.1:15678`; broker bên trong vẫn nghe AMQP **5672** và HTTP Management **15672**.

### Bài 2 — Ứng dụng chạy trong Docker Compose

`compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    ports:
      - "127.0.0.1:5673:5672"
  app:
    image: my-app:lab
    environment:
      RABBITMQ_HOST: localhost
      RABBITMQ_PORT: "5673"
```

**Hỏi:** Tại sao `app` bị `Connection refused`?

> **Đáp án:** `localhost` trong `app` là chính container ứng dụng. Vì hai services cùng Compose network, cần `RABBITMQ_HOST=rabbitmq` và `RABBITMQ_PORT=5672`; cổng host 5673 không dành cho kết nối service-to-service.

### Bài 3 — UI đã mở, Java vẫn lỗi

Browser truy cập `http://127.0.0.1:15673` bình thường. Java đang gọi `127.0.0.1:15673` qua AMQP.

> **Đáp án:** Port `15673` được map vào Management **HTTP**. Java phải gọi host AMQP port **5673**. UI thành công không chứng minh AMQP connect đúng.

### Bài 4 — Phân biệt TCP và xác thực

Lệnh `Test-NetConnection 127.0.0.1 -Port 5673` trả `TcpTestSucceeded=True`. Java vẫn nhận `ACCESS_REFUSED`.

> **Đáp án:** TCP đã tới broker, nhưng xác thực/vhost/permissions hoặc `guest` loopback restriction có vấn đề. Kiểm tra broker auth logs và client effective credentials; không sửa Docker port mapping nếu TCP đã ổn.

### Bài 5 — Mở HTTPS không thành công

Bạn thêm `-p 127.0.0.1:15674:15671` vào Docker `run` nhưng `https://127.0.0.1:15674` không hoạt động.

> **Đáp án:** Docker `-p` không tạo **Management TLS listener**. Phải cấu hình `management.ssl.port`/certificates và xác minh listener 15671 hoặc dùng HTTP 15672 trong lab local.

### Bài 6 — Hai RabbitMQ containers

Lab A dùng `127.0.0.1:5673:5672`. Lab B có thể dùng `127.0.0.1:5674:5672` không?

> **Có.** Mỗi container có riêng port 5672 nội bộ; điều cần khác nhau là **host port**. Khi ứng dụng trỏ tới A/B, phải chọn đúng hostname/port/vhost tương ứng.

### Bài 7 — Port AMQP TLS

Broker có listener `5671` TLS bên trong và Docker map `127.0.0.1:5679:5671`. Java trên host kết nối ở đâu?

> **Đáp án:** `127.0.0.1:5679` **với TLS được bật và trust certificate hợp lệ**. Không dùng plaintext chỉ vì host port mang số 5679.

### Bài 8 — CLI RabbitMQ

Bạn chạy `rabbitmqctl` từ laptop với địa chỉ `127.0.0.1:5673` và thất bại, trong khi Java publish được.

> **Đáp án:** `rabbitmqctl` không dùng AMQP port mà dùng Erlang distribution/CLI authentication. Với Docker lab, dùng `docker exec rmq-ports-lab rabbitmqctl ...`; không công bố cluster ports ra Internet.

### Bài 9 — API trả 401

`curl -i http://127.0.0.1:15673/api/overview` cho status `401`; có phải mapping lỗi?

> **Không.** Đây là response HTTP của Management API yêu cầu xác thực. Cần credentials có quyền; không đổi cổng sang 5673.

### Bài 10 — Quản trị cluster từ Internet

Một học viên định dùng `docker run -p 4369:4369 -p 25672:25672 -p 15672:15672` trên VM có public IP cho dễ debug.

> **Không an toàn.** Không công bố Erlang distribution/epmd và Management ra public network theo cách này. Dùng private network/bastion, truy cập được cấp quyền và HTTPS; với local lab bind loopback.

### 16.1. Thử nghiệm đối chứng theo thứ tự

Thực hiện trên máy cá nhân được phép chạy Docker:

1. Chạy lab B với `5673:5672` và `15673:15672`.
2. Xem `docker port` và ghi lại hai mappings.
3. Xem `rabbitmq-diagnostics listeners` và ghi lại hai listeners bên trong.
4. Mở UI `http://127.0.0.1:15673` và login `lab_user`.
5. Test TCP host port `5673` và `15673`.
6. Chạy Java smoke test từ host tới `127.0.0.1:5673`; chụp output `PASS`.
7. **Cố ý** đổi Java port thành `15673` trong **một lần lab** rồi ghi nhận lỗi protocol/handshake; khôi phục cổng `5673`.
8. **Cố ý** đổi Java port thành `5672` (không map trong lab B) để so sánh `Connection refused`; kiểm tra trước rằng host không có RabbitMQ khác đang nghe 5672.
9. Thử Compose: dùng `rabbitmq:5672` từ app container và xác nhận không dùng `localhost:5673`.
10. Hoàn thiện bảng evidence, xóa container lab có chủ đích khi không cần nữa.

**Không làm lỗi có chủ đích trên production.** Bước 7/8 phải diễn ra ở lab cô lập và không có app/queue thật bị ảnh hưởng.

### 16.2. Phiếu ghi kết quả

| Hạng mục | Kết quả cần ghi | PASS khi |
| --- | --- | --- |
| Docker published AMQP | Host `127.0.0.1:5673` → container `5672` | `docker port` khớp |
| Docker published Management | Host `127.0.0.1:15673` → container `15672` | `docker port` khớp |
| RabbitMQ listeners | AMQP 5672, HTTP 15672 | `rabbitmq-diagnostics` xác nhận |
| Browser UI | `http://127.0.0.1:15673` | Login hiển thị Overview |
| HTTP GET không auth | `401` được hiểu đúng | API trả HTTP, không phải TCP refusal |
| AMQP TCP | `127.0.0.1:5673` | TCP connect thành công |
| Java smoke | Queue tạm, publish confirm, get + ack | Chương trình trả `PASS` |
| Docker app connection | `rabbitmq:5672` | App container kết nối đúng |
| TLS listener | Không tự giả định 5671/15671 có sẵn | Kiểm tra listener trước khi cấu hình client |
| Security | Published ports chỉ loopback, lab credentials | Không đưa credentials production hoặc public ports |

## 17. Dọn lab, tổng kết và tài liệu tham khảo

### 17.1. Dừng lab đúng cách

Nếu đang dùng `docker run --rm`:

```bash
# Chỉ thực hiện sau khi xác minh đúng container lab cá nhân.
docker stop rmq-ports-lab
```

Nếu đã dùng Docker Compose:

```bash
# Chạy tại thư mục có compose.yaml của lab.
docker compose down
```

**Không chạy `docker compose down -v` hoặc xóa volumes của dự án khác.** Docker lab mẫu cố ý không mount volume; nếu người học đã bổ sung volume để giữ dữ liệu, cần sao lưu/kiểm tra data ownership trước khi xóa. Không dừng broker production để hoàn thành bước này.

### 17.2. Năm quy tắc ghi nhớ

1. **5672 là AMQP, 15672 là HTTP Management**; 5671/15671 là hai TLS listeners **khác nhau** và phải cấu hình.
2. Docker `-p HOST_PORT:CONTAINER_PORT` **không** đổi cổng RabbitMQ nghe trong container.
3. Java chạy **trên host** dùng **host port**, Java chạy **trong Compose network** dùng **service name + container/service port**.
4. `docker port` chứng minh mapping, `rabbitmq-diagnostics listeners` chứng minh listener, **smoke test AMQP** chứng minh handshake/auth/vhost/publish thực sự.
5. Với lab, **bind `127.0.0.1`**, dùng user riêng, tránh công bố Management/cluster ports ra Internet; production yêu cầu TLS, RBAC và monitoring.

### Tài liệu tham khảo

- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): cổng AMQP 5672/5671, Management 15672/15671, Erlang distribution, plugins và listener interfaces.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): Management UI/API, plugin enablement, HTTP/HTTPS ports và cổng cấu hình.
- [RabbitMQ — Troubleshooting Network Connectivity](https://www.rabbitmq.com/docs/troubleshooting-networking): `rabbitmq-diagnostics listeners`, TCP/firewall và broker interfaces.
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl): AMQP TLS listeners, certificate issues và protocol mismatch.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): user/vhost permissions, guest loopback-only restrictions và security.
- [RabbitMQ — Installing RabbitMQ / Docker](https://www.rabbitmq.com/docs/download): image `rabbitmq:4-management` và các lệnh Docker dùng trong local lab.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java ConnectionFactory, channel, publish/consume và recovery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): xác nhận publish, manual consumer ACK và ranh giới độ tin cậy.
- [Docker Docs — Publishing and Exposing Ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): cú pháp host IP/host port/container port, ngữ nghĩa `EXPOSE`.
- [Docker Docs — Port Publishing and Mapping](https://docs.docker.com/engine/network/port-publishing/): port exposure, loopback binding và lưu ý firewall/phiên bản Docker.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): default network, DNS theo service name và container port.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `ConnectionFactory`, `RabbitTemplate`, `@RabbitListener` và cấu hình Spring Boot liên quan.

**Kết luận:** Khi gặp lỗi kết nối RabbitMQ trong lab, đừng đổi port ngẫu nhiên. Hãy xác định **client chạy ở đâu → giao thức gì → địa chỉ/host port nào → Docker mapping gì → broker listener nào → user/vhost nào**. Với cấu hình `127.0.0.1:5673:5672` và `127.0.0.1:15673:15672`, Java host dùng **5673**, trình duyệt host dùng **15673**, còn broker và các ứng dụng cùng Docker network vẫn sử dụng **5672/15672**.
