# Erlang cookie và xác thực giữa các node

> **Chương:** Cụm và tính sẵn sàng  
> **Phạm vi:** RabbitMQ cluster chạy trên Linux, Docker, Kubernetes hoặc Windows; tìm hiểu Erlang distribution, shared secret (Erlang cookie), cấu hình tên node và mạng, quyền đọc file, TLS giữa các node, chẩn đoán lỗi và quy trình quản lý/luân chuyển bí mật. Liên hệ với Java/Spring AMQP để phân biệt bảo mật kết nối ứng dụng và kết nối nội bộ cụm.

## 1. Tình huống: ba node RabbitMQ không thể tạo thành cụm

Một hệ thống xử lý đơn hàng có ba RabbitMQ node `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3`. Mỗi node đều khởi động, port AMQP `5672` có thể kết nối từ ứng dụng Java, nhưng thao tác tạo cụm hoặc lệnh `rabbitmqctl cluster_status` gặp lỗi:

```text
TCP connection succeeded but Erlang distribution failed
Authentication failed ... please check the Erlang cookie
```

Lỗi này không nhất thiết do mật khẩu người dùng AMQP, vhost hay quyền truy cập queue. RabbitMQ được xây dựng trên **Erlang/OTP**; các RabbitMQ nodes và phần lớn công cụ dòng lệnh sử dụng **Erlang distribution protocol** để giao tiếp với nhau. Giao thức này có một bước xác thực giữa các Erlang nodes dựa trên **Erlang cookie**: chuỗi bí mật dùng chung mà các bên phải biết.

Nếu một node khởi động với cookie riêng sinh ngẫu nhiên, trong khi hai node khác sử dụng cookie do automation cấp, ba broker có thể đều phục vụ AMQP độc lập nhưng **không chứng thực được nhau để tạo cluster**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả Erlang cookie là gì và nó được dùng lúc nào trong RabbitMQ.
2. Phân biệt cookie giữa node/CLI với user/password, TLS certificate và quyền `configure/write/read` của AMQP.
3. Xác định vị trí cookie trên Linux, Docker/Kubernetes và Windows, cùng yêu cầu ownership/permissions.
4. Cấp **một cookie bảo mật cho cả cụm** từ secret store mà không hard-code vào mã nguồn.
5. Giải thích vì sao trùng cookie **chưa đủ** để cluster hoạt động: node name, DNS, EPMD, distribution port và TLS phải tương thích.
6. Dùng các lệnh chẩn đoán không làm lộ cookie để tìm nguyên nhân CLI/cluster authentication thất bại.
7. Lập kế hoạch đổi cookie khi bị lộ mà không gây trạng thái cụm chia đôi hoặc làm mất dữ liệu.
8. Thiết kế bài kiểm thử cho failover, quyền file, kết nối mạng và ứng dụng Java/Spring AMQP.

## 2. Phân biệt ba lớp kết nối và xác thực

Một RabbitMQ deployment thường có ba nhóm kết nối:

| Kết nối | Ví dụ | Cơ chế xác thực chính | Cookie Erlang có vai trò? |
| --- | --- | --- | --- |
| **Ứng dụng → broker** | `RabbitTemplate` gửi vào exchange, `@RabbitListener` nhận queue | AMQP SASL username/password, OAuth token hoặc TLS client certificate tùy cấu hình | **Không** |
| **Node → node** | `rabbit@rmq2` giao tiếp với `rabbit@rmq1` | Erlang distribution với **shared cookie**; có thể gia cố bằng TLS | **Có** |
| **CLI → RabbitMQ node** | `rabbitmqctl`, `rabbitmq-diagnostics`, `rabbitmq-queues` | Erlang distribution với cookie, đúng tên node/mạng và TLS nếu đã bật | **Có** |
| **HTTP Management API** | Trình duyệt, `rabbitmqadmin` | HTTP authentication/authorization theo cấu hình management | **Không dùng cookie** cho HTTP API |

Ví dụ Spring Boot:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5671,rmq2.internal:5671,rmq3.internal:5671
    virtual-host: orders
    username: orders_producer
    password: ${RABBITMQ_APP_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
```

`spring.rabbitmq.username/password` là thông tin xác thực **ứng dụng với AMQP listener**, **không phải Erlang cookie**. Thay chúng không tự sửa lỗi hai RabbitMQ nodes không chứng thực được nhau; ngược lại, thay cookie không có nghĩa tự đổi user AMQP.

### Phân biệt cookie với các thành phần bảo mật khác

- **Erlang cookie:** shared secret để Erlang distribution xác thực peers/CLI.
- **Mật khẩu AMQP:** chứng thực một user/service account trong RabbitMQ; chịu vhost permissions.
- **TLS của client (`5671`):** mã hóa và xác thực kênh ứng dụng → broker.
- **Inter-node distribution TLS:** mã hóa/kiểm tra peer cho kênh Erlang distribution giữa các node và CLI.
- **Certificate mTLS:** chứng thực bằng chứng chỉ trong các luồng đã bật cơ chế tương ứng.
- **Quorum queue replication:** bảo đảm dữ liệu theo majority, **không** phải cơ chế thay thế xác thực giữa node.

Cookie chỉ chứng minh bên kia biết cùng một shared secret; nó **không cho phép tách quyền** theo từng queue, vhost hay từng vai trò node.

## 3. Erlang distribution xác thực bằng cookie như thế nào?

Ở mức khái niệm:

1. Node A cần liên lạc với node B, ví dụ `rabbit@rmq2`.
2. A phân giải hostname của B, hỏi **EPMD** (Erlang Port Mapper Daemon) trên B để biết cổng distribution.
3. A kết nối tới Erlang distribution listener của B.
4. Trong bước authentication challenge/response, các bên chứng minh khả năng sử dụng **cùng cookie**, thay vì sử dụng username/password AMQP.
5. Chỉ khi xác thực và điều kiện giao thức thành công, các Erlang nodes mới có thể thiết lập kênh phân tán.

```mermaid
sequenceDiagram
    participant A as rabbit@rmq1
    participant DNS as DNS / hostname resolver
    participant E as EPMD on rmq2:4369
    participant B as rabbit@rmq2:25672
    A->>DNS: Resolve rmq2
    DNS-->>A: IP of rmq2
    A->>E: Ask distribution port for node rabbit
    E-->>A: Distribution port
    A->>B: Establish distribution connection
    A<->>B: Erlang cookie challenge/response
    alt Cookie and protocol compatible
        B-->>A: Peer accepted
    else Wrong cookie or incompatible mode
        B-->>A: Authentication/protocol failed
    end
```

**Cookie không phải TLS key:** mặc dù giao thức tránh gửi trực tiếp giá trị cookie dưới dạng mật khẩu AMQP, Erlang distribution thông thường **không tự mã hóa toàn bộ traffic**. Nếu inter-node traffic đi qua mạng không hoàn toàn tin cậy, cần xem xét **distribution TLS** và firewall theo hướng dẫn RabbitMQ.

### Cookie là shared secret rất nhạy cảm

RabbitMQ dùng **cùng cookie cho tất cả thành viên một cluster**. Một process khác có cookie đúng, khả năng truy cập distribution port và môi trường Erlang tương thích có thể xác thực ở **mức Erlang distribution**, nơi khả năng điều khiển có quyền lực rất lớn. Vì thế cookie phải được xem như **secret đặc quyền cao**, không phải “mật khẩu chỉ giúp join cluster”.

Không dùng cùng một cookie cho development, staging và production. Việc reuse tạo thêm bề mặt tấn công: môi trường ít bảo vệ hơn có thể làm lộ shared secret của môi trường quan trọng hơn.

## 4. Định dạng cookie và ba nguyên tắc sống còn

Theo tài liệu RabbitMQ, Erlang cookie là một chuỗi **chữ và số**, dài tối đa **255 ký tự**. Trong thực tế hãy dùng một chuỗi **ngẫu nhiên đủ entropy**, ví dụ 64 ký tự hex được sinh bởi CSPRNG và cung cấp cho tất cả thành viên cụm.

| Nguyên tắc | Lý do |
| --- | --- |
| **Giống nhau trên mọi node của cùng cluster** | Các peers cần cùng shared secret để chứng thực |
| **Khác nhau giữa các cluster độc lập** | Giảm ảnh hưởng khi một môi trường bị lộ |
| **Không được để lộ trong log, Git, history hay image** | Cookie có thể tạo quyền truy cập đặc biệt vào Erlang distribution |
| **File chỉ readable bởi chủ sở hữu** | Giảm nguy cơ user/container khác đọc cookie |
| **Ổn định qua restart và pod replacement** | Node khởi động lại với cookie khác sẽ không kết nối lại cluster |
| **CLI có cookie đúng** | Lệnh `rabbitmqctl` dùng một Erlang node tạm thời để liên lạc broker |

Đừng lấy một từ dễ đoán như `rabbitmq` hoặc copy một secret minh họa từ tài liệu. Đừng cho node tự sinh cookie độc lập rồi hy vọng sẽ tự đồng bộ với các node còn lại.

### Cookie sinh tự động khi không có file

Nếu Erlang VM không tìm được file cookie theo vị trí mà effective user dùng, nó có thể tạo một cookie ngẫu nhiên khi node khởi động. Điều này tiện cho **một broker dùng để học**, nhưng nguy hiểm cho cluster:

```text
rmq1 -> cookie X (auto-generated)
rmq2 -> cookie Y (auto-generated)
rmq3 -> cookie Z (auto-generated)

Broker processes có thể chạy riêng lẻ.
Inter-node authentication: X != Y != Z -> lỗi.
```

Giải pháp là **provision cookie trước lần khởi động đầu**, theo cùng một nguồn secret trong triển khai; không sửa tùy tiện sau khi các node đã có dữ liệu.

## 5. Vị trí cookie trên Linux/Unix và công cụ CLI

Với Linux/Unix, đường dẫn thường gặp:

| Tiến trình | Effective user | Đường dẫn thường gặp |
| --- | --- | --- |
| RabbitMQ server | `rabbitmq` | `/var/lib/rabbitmq/.erlang.cookie` |
| CLI chạy bởi `rabbitmq` | `rabbitmq` | `/var/lib/rabbitmq/.erlang.cookie` |
| CLI chạy bởi user `alice` | `alice` | `/home/alice/.erlang.cookie` |
| CLI chạy bởi `root` | `root` | `/root/.erlang.cookie` |

Đây là **đường dẫn thông dụng**, không bắt buộc trong mọi image hoặc triển khai. Khi home directory của service thay đổi, Erlang có thể tìm ở vị trí khác. Một câu lệnh được chạy qua `sudo` cũng có thể dùng home khác so với lệnh chạy bằng account dịch vụ.

### Kiểm tra không lộ cookie

```bash
# Thực hiện trên node test với quyền phù hợp:
rabbitmq-diagnostics erlang_cookie_sources

# Xem nơi file của RabbitMQ service thường được lưu:
sudo ls -l /var/lib/rabbitmq/.erlang.cookie
sudo stat /var/lib/rabbitmq/.erlang.cookie

# Kiểm tra lệnh CLI với effective user rabbitmq:
sudo -u rabbitmq rabbitmq-diagnostics ping
```

`erlang_cookie_sources` báo vị trí file mà **CLI** sử dụng, effective user, home directory và các nguồn override nếu có. Nó **không in raw cookie**. Đọc output để kiểm tra CLI có đang dùng cookie ở account khác với server hay không.

**Không dùng `cat /var/lib/rabbitmq/.erlang.cookie` để dán cookie vào ticket hoặc CI log.** Cũng không yêu cầu người khác gửi nội dung cookie vào chat để chẩn đoán.

### Quyền sở hữu trên UNIX

Yêu cầu phổ biến: file thuộc user RabbitMQ và mode `0600` (chỉ owner đọc/ghi). Ví dụ thao tác sau **chỉ trên máy test/host đã được quản trị**:

```bash
sudo chown rabbitmq:rabbitmq /var/lib/rabbitmq/.erlang.cookie
sudo chmod 600 /var/lib/rabbitmq/.erlang.cookie
sudo stat -c '%U %G %a %n' /var/lib/rabbitmq/.erlang.cookie
```

Nếu file thuộc root và RabbitMQ không đọc được, node có thể không khởi động hoặc dùng không đúng nguồn cookie. Nếu file có quyền `0644`, secret có thể bị user khác đọc và Erlang có thể từ chối file quá rộng quyền. Chỉ cấp đúng quyền cần thiết.

**Chỉ sửa permission khi biết file đang là cookie của node mục tiêu.** Đừng ghi đè file đang chạy hoặc thay nội dung cookie trên một thành viên cụm đang hoạt động để thử vận may.

## 6. Cấp cookie bảo mật trước khi dựng cluster

Nguồn chuẩn phải là **secret manager, orchestrator secret hoặc hệ thống provisioning được duyệt**. Quy trình mẫu:

1. Sinh cookie bằng CSPRNG **một lần cho mỗi cluster**.
2. Lưu nó trong secret store có ACL và audit, không trong repository hoặc `application.yml` của Spring.
3. Provision cùng giá trị vào đúng vị trí/nguồn mà mọi RabbitMQ node dùng **trước khi start**.
4. Đặt owner và file permission chặt; xác minh file không có ký tự ngoài quy ước hoặc whitespace bất ngờ.
5. Kiểm tra mỗi node đang dùng cùng bản secret mà không in nội dung ra log.
6. Bảo đảm CLI automation cũng có cách dùng cookie được bảo vệ.
7. Khởi động cluster và kiểm tra membership bằng CLI.

Ví dụ **tạo secret mới trên một máy cấp secret an toàn**, không phải tự tạo riêng trên mỗi node:

```bash
# CSPRNG, tạo 64 ký tự hex. Chỉ chạy MỘT LẦN cho MỘT cluster.
# Ví dụ minh họa; lưu kết quả trực tiếp vào secret store.
umask 077
openssl rand -hex 32
```

**Trong production không nên in secret ra stdout.** Có thể dùng API của secret manager để nhận bytes trực tiếp. Lệnh trên minh họa loại entropy/độ dài, **không phải runbook đầy đủ**.

### Cấp file bằng provisioning đã được bảo vệ

Nếu agent cấu hình nhận được file secret an toàn tại `/run/secrets/rabbitmq-cookie`:

```bash
# Agent đã lấy secret qua kênh an toàn, file nguồn có ACL hạn chế.
sudo install -o rabbitmq -g rabbitmq -m 0600 \
  /run/secrets/rabbitmq-cookie \
  /var/lib/rabbitmq/.erlang.cookie

# Xác minh owner/mode mà không đọc nội dung:
sudo stat -c '%U:%G %a %n' /var/lib/rabbitmq/.erlang.cookie
```

Các thao tác này phải được thực hiện **trước lần khởi động node mới** hoặc theo quy trình rotation được phê duyệt. Tài khoản triển khai cần đủ quyền tạo file đích, nhưng user ứng dụng AMQP **không** cần quyền xem cookie.

### Vì sao không đưa cookie vào command line?

Ví dụ truyền secret bằng flag `--erlang-cookie ...` hoặc Erlang runtime `-setcookie ...` có thể làm secret xuất hiện trong process list, shell history hoặc log của deployment. RabbitMQ ghi nhận đây là những lựa chọn **ít an toàn nhất**, không nên dùng mặc định.

Tương tự, biến môi trường có thể bị lộ qua pod specs, crash reports hoặc hệ thống giám sát cấu hình nếu không quản lý tốt; nên dùng secret injection có kiểm soát và hạn chế ai có quyền quan sát môi trường process.

## 7. Docker: cookie là một phần của deployment configuration

Community RabbitMQ Docker image hỗ trợ biến môi trường `RABBITMQ_ERLANG_COOKIE` để thiết lập cookie. Khi chạy nhiều container cùng một cluster, **mọi container phải nhận cùng secret**; các container khác cluster phải dùng secret khác.

Ví dụ cấu hình khái niệm trong Docker Compose cho **một node test**, dùng biến được orchestrator/secret store đưa vào, không hard-code giá trị:

```yaml
services:
  rmq1:
    image: rabbitmq:4-management
    hostname: rmq1
    environment:
      RABBITMQ_NODENAME: rabbit@rmq1
      RABBITMQ_ERLANG_COOKIE: ${RABBITMQ_ERLANG_COOKIE:?set-securely}
    volumes:
      - rmq1_data:/var/lib/rabbitmq
    networks:
      - rmq_internal

volumes:
  rmq1_data:

networks:
  rmq_internal:
    internal: true
```

Đây **không phải cluster hoàn chỉnh**: còn phải chạy thêm các nodes với nodename/DNS riêng, chung cookie, cấu hình peer discovery hoặc join, và những network/port rules phù hợp. Đừng copy thẳng ra production; nên pin image version cụ thể, quản lý secrets, volumes và health checks theo nền tảng đang dùng.

**Vấn đề thường gặp với volume:** container mới được cấp cookie mới nhưng volume `/var/lib/rabbitmq` vẫn lưu cookie cũ. Nếu image/entrypoint không thay thế file theo cách mong muốn, effective cookie có thể **khác secret mới**. Phải kiểm tra thực tế ở từng node và tuân thủ cơ chế image/operator của đúng phiên bản; không xóa volume để “làm hết lỗi”.

### File-mounted secret tốt hơn việc lộ rõ trong manifest

Có thể mount một secret vào file riêng và dùng init/provisioning cơ chế có kiểm soát để đặt vào vị trí cookie với mode `0600`, không cấp quyền read cho container khác. Tuy nhiên **image entrypoint có thể tự quản lý file cookie**; nếu vừa mount read-only vào đích, vừa có entrypoint cố ghi file, startup có thể lỗi. Cần test end-to-end theo image/version cụ thể.

## 8. Kubernetes: cùng secret và định danh ổn định trên mọi pod

Trong Kubernetes, RabbitMQ cluster thường chạy bằng **StatefulSet** hoặc **RabbitMQ Cluster Operator** để có stable pod names, DNS và persistent volumes.

```mermaid
flowchart TB
    S[(Secret store / Kubernetes Secret)] --> P0["rabbitmq-0 (cookie C)"]
    S --> P1["rabbitmq-1 (cookie C)"]
    S --> P2["rabbitmq-2 (cookie C)"]
    P0 <-->|Erlang distribution| P1
    P1 <-->|Erlang distribution| P2
    P0 <-->|Erlang distribution| P2
```

Với mô hình tự quản lý (không phải cấu hình hoàn chỉnh), các pod có thể đọc cùng một Kubernetes Secret:

```yaml
# Fragment pod template, không phải toàn bộ StatefulSet.
spec:
  containers:
    - name: rabbitmq
      image: rabbitmq:4-management
      env:
        - name: RABBITMQ_ERLANG_COOKIE
          valueFrom:
            secretKeyRef:
              name: rabbitmq-cluster-cookie
              key: cookie
```

**Không đưa giá trị cookie vào manifest.** Kubernetes Secret cần RBAC tối thiểu, encryption at rest theo policy, khả năng audit và giới hạn ai được phép `get/list/watch` secrets. Không coi base64 là encryption.

Nếu dùng **RabbitMQ Cluster Operator**, ưu tiên để operator quản lý những secrets, identity và cluster lifecycle thuộc phạm vi của nó; không tự ý ghi đè Secret hay biến môi trường mà operator đã sở hữu. Với operator thực tế, hãy kiểm tra cách credential/cookie được quản lý và hỗ trợ rotation theo **phiên bản operator** đang chạy.

### Những điều kiện không do cookie giải quyết

- `RABBITMQ_NODENAME` phải unique, thường dùng FQDN của pod.
- Pod DNS và headless Service phải phân giải ổn định trước khi broker khởi động.
- `RABBITMQ_USE_LONGNAME=true` nếu dùng FQDN/long node name.
- Các node phải thấy nhau qua EPMD/distribution ports theo policy.
- PVC không được đổi sai khi pod reschedule.
- Peer discovery hoặc cluster formation phải được cấu hình riêng.
- Mạng phải đủ ổn định cho quorum queue/metadata replication.

Một pod có cookie đúng nhưng hostname trỏ tới pod cũ vẫn không thể join cluster. Đừng sửa bằng cách xóa dữ liệu của pod đang giữ quorum queue member khi chưa đánh giá tác động.

## 9. Windows: cookie của service account và CLI user

Trên Windows, RabbitMQ có thể chạy dưới **Windows service account**. CLI chạy từ phiên đăng nhập của người quản trị có thể tìm cookie ở **thư mục profile khác**, nên xảy ra trường hợp node hoạt động bình thường nhưng `rabbitmqctl.bat` báo lỗi xác thực.

Các vị trí thường gặp:

| Tiến trình | Vị trí thường gặp |
| --- | --- |
| RabbitMQ Windows service chạy như system profile | `C:\Windows\System32\config\systemprofile\.erlang.cookie` |
| CLI của user tương tác | `%USERPROFILE%\.erlang.cookie` |
| Một số cấu hình Windows khác | Theo `HOMEDRIVE`/`HOMEPATH` hoặc profile thực của service |

Vị trí cụ thể phụ thuộc account, Erlang version và môi trường service. Dùng hướng dẫn RabbitMQ Windows của phiên bản đang chạy để xác định đường dẫn; **không mặc định mọi file cookie đều nằm trong một profile**.

Ví dụ lệnh chẩn đoán:

```powershell
rabbitmq-diagnostics.bat erlang_cookie_sources
rabbitmq-diagnostics.bat ping
rabbitmqctl.bat cluster_status
```

Nếu CLI dùng cookie của user tương tác trong khi broker service dùng cookie khác, cần **đồng bộ bản secret đúng** theo quy trình đã duyệt, với Windows ACL chỉ cho các identities cần thiết. Không công khai file hoặc copy nó vào thư mục chia sẻ cho mọi người để xử lý nhanh.

## 10. Node name và DNS: cùng cookie vẫn có thể không kết nối

RabbitMQ node name theo dạng `prefix@hostname`:

```text
rabbit@rmq1
rabbit@rmq2
rabbit@rmq3

hoặc với tên dài:
rabbit@rmq1.messaging.svc.cluster.local
rabbit@rmq2.messaging.svc.cluster.local
rabbit@rmq3.messaging.svc.cluster.local
```

Các thành viên phải sử dụng **node names duy nhất**, hostname phân giải được **từ mọi node**, và cùng quy ước **short names** hoặc **long names**.

Ví dụ cấu hình môi trường cho FQDN:

```bash
export RABBITMQ_NODENAME='rabbit@rmq1.messaging.svc.cluster.local'
export RABBITMQ_USE_LONGNAME=true
```

CLI khi gọi node tên dài cũng cần chạy ở chế độ longnames (ví dụ `--longnames` hoặc `RABBITMQ_USE_LONGNAME=true` theo công cụ).

**Không đổi node name chỉ để chữa cookie mismatch.** Đổi node name sau khi đã có data và membership có thể dẫn tới yêu cầu migration/cluster recovery khác. Trước tiên xác minh DNS, chính xác tên node đang chạy và nguồn cookie.

### Kiểm tra tên node và hostname resolution

```bash
# Từ môi trường quản trị test:
rabbitmqctl cluster_status
rabbitmq-diagnostics resolve_hostname rmq2
rabbitmq-diagnostics resolver_info

# Kiểm tra OS DNS trên host tương ứng:
getent hosts rmq2
```

Một số lệnh `rabbitmq-diagnostics` tùy phiên bản và tham số; dùng `rabbitmq-diagnostics help <command>` để xác minh. Chỉ vì `ping` tới IP thành công không có nghĩa Erlang có thể phân giải đúng node name. Cần xem DNS search path, shortname/longname và hostname resolver theo Erlang.

## 11. EPMD, distribution port và firewall

Khi Erlang node kết nối peer, nó cần liên hệ EPMD rồi truy cập Erlang distribution listener.

| Cổng thường gặp | Chức năng | Hướng mở |
| --- | --- | --- |
| **4369/TCP** | EPMD trên node đích | Chỉ từ cluster nodes và nơi chạy CLI được phép |
| **25672/TCP** | Erlang distribution server port mặc định | Chỉ giữa peers và hosts quản trị CLI tin cậy |
| **35672–35682/TCP** | Khoảng cổng distribution client mà CLI dùng mặc định | Theo topology/chiều kết nối quản trị thực tế |
| **5672/TCP** | AMQP client plaintext | Chỉ ứng dụng/hạ tầng được phép; ưu tiên TLS nếu cần |
| **5671/TCP** | AMQPS client TLS | Chỉ ứng dụng/hạ tầng được phép |
| **15672/TCP** | Management UI/API khi bật plugin | Giới hạn mạng quản trị |
| **6000–6500/TCP** | RabbitMQ Streams replication khi dùng Streams | Chỉ khi workload/protocol yêu cầu |

Cổng distribution mặc định thường bằng **cổng AMQP listener + 20000**, nên `5672 + 20000 = 25672`. Nó có thể được thay đổi bằng `RABBITMQ_DIST_PORT` hoặc cấu hình distribution listener. Phần trăm lớn các lỗi `nodedown` liên quan DNS, firewall, sai cổng hoặc cookie/TLS mode không nhất quán.

```mermaid
flowchart LR
    N1[rabbit@rmq1] -->|EPMD 4369| E2[EPMD rmq2]
    E2 -->|Port discovery| N1
    N1 -->|Distribution 25672| N2[rabbit@rmq2]
    C[Approved CLI host] -->|4369 / distribution| N2
    APP[Spring AMQP] -->|AMQP 5671| N2
```

**Không mở `4369`/`25672` ra Internet công cộng.** Cookie là shared secret có tác động lớn; firewall/NetworkPolicy giới hạn source IP/subnet là lớp phòng vệ bắt buộc dù đã cấu hình cookie phức tạp.

### Kiểm tra EPMD

```bash
# Chạy trên host node trong lab:
epmd -names

# Ví dụ mong đợi:
# epmd: up and running on port 4369 with data:
# name rabbit at port 25672
```

Nếu EPMD trả port đúng nhưng xác thực Erlang distribution vẫn thất bại, cần kiểm tra cookie, short/long name, TLS và cấu hình runtime; **không kết luận firewall là nguyên nhân duy nhất**.

## 12. Tạo cluster: cookie là điều kiện cần, không phải thao tác join

Một RabbitMQ node có cookie giống peer **không tự trở thành thành viên cluster** chỉ vì nó nhìn thấy peer trên mạng. Cụm vẫn cần cơ chế **cluster formation / peer discovery** hoặc lệnh join được hỗ trợ.

```mermaid
flowchart TD
    C[Same Erlang cookie on all nodes] --> DNS{Node names / DNS valid?}
    DNS -->|No| F1[Cluster cannot form]
    DNS -->|Yes| NET{EPMD + distribution reachable?}
    NET -->|No| F2[Cluster cannot form]
    NET -->|Yes| TLS{Distribution TLS modes compatible?}
    TLS -->|No| F3[Protocol/handshake failure]
    TLS -->|Yes| JOIN{Peer discovery or join_cluster?}
    JOIN -->|Not configured| SOLO[Standalone RabbitMQ nodes]
    JOIN -->|Configured| CL[(Cluster membership)]
```

### Manual join chỉ dành cho lab hoặc khôi phục có quy trình

Với RabbitMQ **4.1 trở lên** theo hướng dẫn chính thức, một node **mới, không chứa dữ liệu cần giữ** có thể join cluster:

```bash
# Chỉ trên node rmq2 mới và đang đủ điều kiện join:
rabbitmqctl join_cluster rabbit@rmq1

# Kiểm tra từ node quản trị được phép:
rabbitmqctl cluster_status
```

Các phiên bản cũ có thể yêu cầu những bước `stop_app`/`reset`/`start_app` khác. **Không copy quy trình cũ sang version mới hoặc ngược lại** mà không đọc đúng tài liệu.

**Cảnh báo dữ liệu:** đưa một node đang có dữ liệu sang cluster khác có thể làm mất/trở nên không tương thích với trạng thái dữ liệu hiện tại. `reset` là thao tác phá trạng thái; **không dùng reset để chữa lỗi cookie mismatch** nếu node đang chứa queues, quorum replicas hay metadata cần giữ. Production nên dùng peer discovery tự động và operator phù hợp.

### Kiểm tra cluster thay vì đoán

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics ping
```

`cluster_status` phải liệt kê đúng các member; `ping` chỉ là dấu hiệu một node local/target có thể trả lời. Ngay cả khi cluster thành công, **quorum queue replica count** và khả dụng dữ liệu vẫn cần kiểm tra riêng.

## 13. CLI cũng là một Erlang node tạm thời

Khi gọi `rabbitmqctl`, công cụ tạo một Erlang node tạm thời để kết nối RabbitMQ node đích. Vì vậy:

- CLI phải sử dụng cookie đúng.
- CLI phải phân giải node name đúng, đồng thời dùng short/longname tương thích.
- CLI phải kết nối được EPMD/distribution port.
- Nếu đã bật **distribution TLS**, CLI cũng phải được cấu hình TLS, không phải chỉ server nodes.
- User chạy CLI có thể có `$HOME` khác với RabbitMQ service account.

### Một cách chẩn đoán có thứ tự

1. Xác định user đang chạy CLI và vị trí cookie mà nó sẽ dùng.
2. Kiểm tra file có tồn tại và readable, quyền không quá rộng.
3. Xác định đúng node target `rabbit@hostname`.
4. Kiểm tra DNS từ nơi chạy CLI tới node đích.
5. Kiểm tra EPMD và distribution port có thể kết nối từ subnet quản trị.
6. Kiểm tra mode TLS của CLI có khớp node.
7. Chỉ khi các điều kiện đó đúng, mới điều tra mismatch cookie value qua quy trình bảo mật.

Ví dụ:

```bash
whoami
rabbitmq-diagnostics erlang_cookie_sources
rabbitmq-diagnostics -n rabbit@rmq1 ping
rabbitmqctl -n rabbit@rmq1 cluster_status
```

Tùy môi trường, việc dùng `sudo rabbitmqctl` có thể thay đổi home/cookie file. Ưu tiên chạy bằng đúng service user đã được phép, hoặc cấp cookie cho CLI identity theo quy trình an toàn; không ghi secret qua option `--erlang-cookie` vì dễ rò rỉ.

### Thông báo lỗi hay gặp

```text
epmd reports node 'rabbit' running on port 25672
TCP connection succeeded but Erlang distribution failed
Authentication failed ... please check the Erlang cookie
```

Đây là chỉ dấu mạnh của **cookie mismatch hoặc lỗi protocol/authentication**, nhưng vẫn cần xem node name và TLS. Một số phiên bản log báo `Invalid challenge reply` hoặc `Connection attempt from disallowed node` khi peer có cookie khác.

## 14. Khi cookie bị sai: phương pháp chẩn đoán an toàn

Không nên chữa vấn đề bằng cách lấy secret từ node A dán thẳng vào lệnh `--erlang-cookie` ở máy B. Cần phân biệt **sai file**, **sai giá trị**, **sai quyền** và **sai môi trường**.

| Triệu chứng | Giả thuyết | Cách kiểm tra an toàn |
| --- | --- | --- |
| CLI `ping` fail, node vẫn xử lý AMQP | CLI user đọc cookie khác server | `erlang_cookie_sources`, effective home, owner/mode |
| Hai node mới không join được | Khác cookie hoặc thiếu peer discovery | Kiểm tra secret version và join/cluster logs |
| Log `Invalid challenge reply` | Peer dùng sai cookie | So secret identity/metadata trong secret store; không log giá trị |
| `TCP connection succeeded but distribution failed` | Cookie mismatch hoặc TLS/longname sai | Kiểm tra cả cookie, TLS mode, nodename |
| `epmd` không trả tên node | Broker chưa start hoặc EPMD/distribution sai | `epmd -names`, listener log, network |
| `nodedown` từ subnet khác | DNS/firewall/TLS/EPMD | Kiểm tra resolution và ports ở đúng chiều |
| Node start fail báo file cookie inaccessible | Quyền file/ownership/volume mount sai | `stat`, user ID, container securityContext |
| Node restart thì không join lại | Secret mới khác cookie đã dùng trước | Kiểm tra secret rollout, PVC, entrypoint |
| CLI bằng root fail, CLI bằng rabbitmq pass | Hai home/cookie files khác | Chạy đúng user, phân phối credential CLI chuẩn |
| Network partition sau update | Cookie/TLS/node config không đồng bộ | Rollout plan, so config version và peer health |

### So cookie mà không tiết lộ giá trị

Ưu tiên dùng **secret manager metadata**: các node cùng reference một secret object/version được phê duyệt. Nếu cần đối chiếu file thật, thực hiện đối chiếu **bên trong môi trường bảo mật** và chỉ xuất **kết luận match/mismatch**, không in raw cookie, hash bền vững của secret hoặc file ra hệ thống log công khai.

Trong incident security, một bản sao cookie hoặc hash của secret bị gửi qua ticket/public chat có thể bị lưu lâu dài ngoài phạm vi bảo vệ. Không đính kèm file cookie vào bug report.

## 15. Cookie không mã hóa kết nối: TLS giữa các node

Erlang cookie chỉ là điều kiện **authentication** của Erlang distribution. Trong cluster hoạt động trên mạng cần bảo vệ cao, RabbitMQ hỗ trợ **TLS cho inter-node và CLI communication**.

### Hai luồng TLS khác nhau

```mermaid
flowchart TB
    J[Java / Spring AMQP] -->|AMQPS listener TLS, thường 5671| R1[Node rmq1]
    R1 <-->|Erlang distribution TLS| R2[Node rmq2]
    R2 <-->|Erlang distribution TLS| R3[Node rmq3]
    ADMIN[Trusted CLI] -->|Erlang distribution TLS| R1
```

Cấu hình `listeners.ssl.default` hoặc `spring.rabbitmq.ssl.enabled=true` bảo vệ **AMQP client link**, **không tự bật TLS giữa các RabbitMQ nodes**. Inter-node TLS yêu cầu cấu hình Erlang runtime riêng, certificate/CA và CLI settings tương ứng.

### Cấu hình định hướng cho inter-node TLS

RabbitMQ mô tả cách bật Erlang distribution TLS bằng runtime flag `-proto_dist inet_tls`, TLS options hoặc file cấu hình tập trung.

Ví dụ **minh họa biến cấu hình** (đường dẫn/CA/certs chỉ hợp lệ khi thực sự đã provision):

```bash
# /etc/rabbitmq/rabbitmq-env.conf — các biến dưới đây minh họa ý tưởng.
SERVER_ADDITIONAL_ERL_ARGS="-proto_dist inet_tls -ssl_dist_optfile /etc/rabbitmq/inter_node_tls.config"

# CLI cũng phải dùng TLS distribution:
RABBITMQ_CTL_ERL_ARGS="-proto_dist inet_tls -ssl_dist_optfile /etc/rabbitmq/inter_node_tls.config"
```

Trong một số Erlang/OTP version hoặc layout cài đặt, cần bổ sung đường dẫn tới ứng dụng Erlang `ssl` và các tham số certificate riêng. File `inter_node_tls.config` phải được cấu hình theo **đúng tài liệu inter-node TLS của phiên bản RabbitMQ/Erlang**; chỉ hai dòng trên **chưa phải deployment TLS hoàn chỉnh**.

Những kiểm tra cần có:

1. Certificate/key được provision bảo mật cho từng node và CLI host được phép.
2. CA bundle tin cậy, certificate còn hạn, hostname/identity verification đáp ứng policy.
3. Mọi node dùng cùng chế độ distribution TLS và cấu hình phù hợp.
4. CLI cũng bật TLS distribution; nếu không, `rabbitmqctl` có thể thất bại dù cookie đúng.
5. Port EPMD/distribution chỉ mở trong private network/allowlist; TLS không thay firewall.
6. Bật log/alert cho TLS handshake failure, expiry và node disconnect.
7. Có kế hoạch rolling deployment được thử nghiệm; thay đổi đột ngột từng node từ plaintext sang TLS có thể cắt liên lạc cluster.

### Authentication không đồng nghĩa authorization chi tiết

Ngay cả với distribution TLS/mTLS, **cookie vẫn cần đồng nhất** theo yêu cầu Erlang distribution. TLS bổ sung confidentiality, integrity và kiểm chứng peer theo cấu hình, không tự thay thế cluster membership hay RabbitMQ policy permissions.

## 16. Khi nào thay cookie? Rủi ro và vòng đời

Các thời điểm cần xem xét rotation:

- Cookie bị lộ trong Git, log, CI artifact, shell history hoặc backup ngoài phạm vi.
- Người không còn được ủy quyền có thể truy cập secret.
- Shared secret của staging vô tình giống production.
- Chính sách tổ chức yêu cầu rotation định kỳ và đã có runbook.
- Secret store/credential-provisioning bị compromise.

**Thay cookie là thay shared secret của cả cluster**, không phải thao tác độc lập trên từng node như rotate password AMQP.

### Vì sao không thay node-by-node một cách ngẫu nhiên?

```text
Ban đầu:
rmq1 = C1, rmq2 = C1, rmq3 = C1   -> giao tiếp được

Một node đổi trước:
rmq1 = C2, rmq2 = C1, rmq3 = C1   -> rmq1 có thể mất liên lạc peers

Đổi thiếu kiểm soát:
một phần nodes = C2, phần còn lại = C1 -> cluster gián đoạn
```

Một số thiết lập Erlang/cookie có chi tiết runtime riêng; **đừng giả định một chiến lược rolling zero-downtime luôn khả thi**. Nếu không có quy trình tương thích và đã kiểm thử cho chính bản RabbitMQ/Erlang/operator, hãy lên kế hoạch **maintenance window có thể gián đoạn** và phối hợp toàn cluster.

### Quy trình rotation có kiểm soát (khung runbook)

1. **Xác định phạm vi:** cluster nào, node names, queue types, quorum members, CLI automation, deployment controllers và nơi lưu cookie.
2. **Ghi baseline:** `cluster_status`, replica health, queues, backlog, publisher confirms/consumer ACK rate; xác minh không có network partition và broker đang đủ quorum.
3. **Bảo vệ dữ liệu:** đảm bảo backups/DR phù hợp, producer/consumer có outbox/idempotency; chuẩn bị kế hoạch dừng/điều tiết traffic.
4. **Sinh secret mới:** một lần cho toàn cluster, lưu trong secret manager với version riêng và quyền truy cập tối thiểu.
5. **Thử trên staging tương đương:** bao gồm CLI, node restart, quorum recovery, producers/consumers và automation.
6. **Điều phối thay đổi:** nếu chưa có quy trình rolling được hỗ trợ, dừng các RabbitMQ nodes theo **quy trình controlled shutdown** đã thử, giữ nguyên dữ liệu/PVC, thay cookie trên **tất cả nodes và CLI identities**.
7. **Khởi động lại đồng nhất:** không để hai nhóm có cookie khác chạy song song; tuân thủ quy trình startup/quorum recovery cho version.
8. **Xác minh:** tất cả nodes có đúng secret version, node names, distribution authentication, CLI access và queue replica health.
9. **Khôi phục traffic:** monitor reconnect, publisher confirms, consumer ACK/retry/DLQ, đảm bảo không có duplicate business effects.
10. **Kết thúc incident:** thu hồi secret cũ khỏi nơi lưu không cần thiết, giới hạn quyền truy cập, xử lý log/backup chứa secret bị lộ theo policy và ghi audit.

**Không chạy `rabbitmqctl reset`, `forget_cluster_node` hoặc xóa PVC chỉ để “đồng bộ cookie”.** Những thao tác đó thay đổi membership/dữ liệu và có thể làm mất quorum replicas; không phải cách sửa shared secret.

### Nếu cookie bị lộ nghiêm trọng

Bên cạnh rotation, cần hạn chế distribution ports tới dải mạng được phép, rà soát quyền truy cập vào nodes/containers, audit logs và đánh giá khả năng kẻ tấn công đã truy cập Erlang distribution. Đổi cookie **không tự đảo ngược** mọi thao tác có thể đã được thực hiện bằng credential cũ.

## 17. Cookie có liên hệ thế nào với quorum queues và HA?

Quorum queues dùng cơ chế đồng thuận/replication giữa các member. Nếu inter-node authentication thất bại, các replicas không thể giao tiếp bình thường; có thể ảnh hưởng tới leader election, replication và availability.

```mermaid
flowchart TD
    S[3-node quorum queue, 3 replicas] --> OK{Node-to-node communication healthy?}
    OK -->|3/3 or 2/3 majority| M[Can usually operate with quorum]
    OK -->|Only 1/3| Q[No majority for normal commits]
    BAD[Cookie mismatch / network / TLS failure] --> OK
```

Với quorum queue ba replica:

- Mất liên lạc với **một** replica có thể còn majority `2/3`.
- Mất liên lạc với **hai** replica làm mất majority, các ghi mới không thể commit bình thường.
- Một node có cùng cookie **không chứng minh** queue đã có replica trên node đó.
- Một `cluster_status` khỏe mạnh **không tự chứng minh** publisher confirm, queue replication hay business idempotency đều đúng.
- Khi cookie thay đổi hoặc cluster restart, người vận hành cần kiểm tra **quorum membership và số online replicas**, không chỉ process `Running`.

**Cookie là điều kiện bảo mật/vận hành của liên lạc giữa node, không phải cơ chế bảo đảm dữ liệu.** Để bảo vệ message end-to-end, vẫn cần publisher confirms, consumer ACK đúng thời điểm, DLQ/retry và idempotency ở Java/Spring AMQP.

## 18. Java/Spring AMQP: ứng dụng không cần biết cookie

Ứng dụng Java chỉ kết nối một broker endpoint (hoặc danh sách endpoints) qua giao thức messaging. Nó **không tham gia Erlang distribution** và không cần quyền đọc file `.erlang.cookie`.

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                orderId);
    }
}
```

Với Spring Boot, cấu hình vhost/user/AMQPS đúng, kết nối nhiều endpoints theo nhu cầu:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.example.net:5671,rmq2.example.net:5671,rmq3.example.net:5671
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_APP_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Các property này **không** chọn Erlang cookie. Nếu app vẫn connect được vào rmq1 nhưng rmq1 đã bị tách khỏi cluster vì cookie/TLS/DNS sai, một số hoạt động liên quan quorum queue có thể timeout hoặc fail. Cần kiểm tra **cả health cluster** lẫn lỗi Java AMQP.

### Sự khác nhau giữa publisher confirms và cluster authentication

| Dấu hiệu | Nó chứng minh gì? | Không chứng minh gì? |
| --- | --- | --- |
| TCP `5671` kết nối được | Client reachability/TLS có thể hoạt động | Erlang distribution giữa nodes có hoạt động |
| AMQP login thành công | User/password, OAuth hoặc certificate được broker chấp nhận | CLI cookie đúng |
| `rabbitmqctl cluster_status` đủ members | Một lệnh CLI có thể nói chuyện với cluster và thấy membership | Mọi quorum queue có majority |
| Publisher confirm ACK | Broker đã chấp nhận trách nhiệm publish theo semantics của queue | Consumer đã xử lý |
| Consumer ACK | Delivery đã được xác nhận ở broker | Business side effect exactly-once |

Một thiết kế vận hành tốt phải quan sát đồng thời network, cluster distribution, queues và business delivery.

## 19. Ma trận kiểm thử cho Erlang cookie và inter-node auth

Tất cả bài kiểm thử phải chạy trên **cluster lab** có khả năng khôi phục, không gây mất node thật trong production.

| Kịch bản | Cách tạo tình huống | Kỳ vọng |
| --- | --- | --- |
| Cookie giống trên ba nodes | Provision cùng secret version | Peers có thể authentication; cluster formation hoạt động nếu DNS/port/peer discovery đúng |
| Node mới có cookie khác | Cấp sai secret vào node mới chưa có dữ liệu | Join bị từ chối, không thể hoạt động như cluster peer |
| CLI user có cookie khác | Chạy CLI bằng user dùng file khác | CLI Erlang distribution failed, không ảnh hưởng AMQP user login |
| File cookie `0644` | Lab permission rộng | Node/CLI có thể báo lỗi hoặc bị đánh giá vi phạm security baseline |
| File cookie unreadable | Lab ACL/owner sai | Startup/CLI authentication fail, phải sửa quyền file |
| EPMD blocked | Chặn `4369` trong lab | Peer discovery/CLI không xác định port |
| Distribution port blocked | Chặn `25672` trong lab | Node không establish distribution connection |
| DNS short/longname mismatch | Dùng nodename sai, vẫn giữ cookie | Không nhận dạng/kết nối đúng peer |
| TLS mode lệch | Node A distribution TLS, B plaintext | Handshake thất bại dù cookie đúng |
| CLI không dùng distribution TLS | Server TLS đã bật | CLI fail cho tới khi cấu hình đúng TLS |
| Pod restart cookie đổi | Restart pod test với secret khác | Node không reconnect như mong muốn |
| Cookie giống nhưng chưa join | Không cấu hình peer discovery | Nodes vẫn độc lập, `cluster_status` không đủ members |
| Một node mất kết nối | Kill node theo kịch bản được phê duyệt | Đánh giá quorum availability, không suy ra data safety chỉ từ cookie |
| Rotate cookie đồng loạt | Áp dụng maintenance runbook đã thử | Nodes/CLI auth lại, queue health và workload được xác minh |
| Cookie lộ trong artifact | Simulate incident không dùng secret thật | Kiểm tra alert, response và revocation process |

**Không dùng phép thử với cookie sai trên một node có dữ liệu quan trọng rồi tự `reset` nếu không join được.** Nên tạo node/cluster lab có thể huỷ hoặc phục hồi từ snapshot được phép.

## 20. Bài thực hành: ba node với cookie do secret manager cấp

**Bối cảnh:** dựng cụm RabbitMQ trong mạng lab với ba node `rmq1`, `rmq2`, `rmq3`; người học cần chứng minh cookie là shared secret, CLI dùng cùng secret và cookie chỉ là một điều kiện của cluster formation.

### Phần A — Chuẩn bị

1. Cấp ba VM hoặc containers trong mạng nội bộ riêng; xác nhận hostname resolution hai chiều.
2. Đặt tên nodes `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3`.
3. Sinh **một** cookie an toàn trong secret manager, lưu version và owner.
4. Provision cookie tới ba nodes trước start, mode `0600` và owner RabbitMQ nếu dùng Linux.
5. Cho automation/CLI có cách truy cập đúng cookie theo least privilege.
6. Chỉ mở `4369`/distribution port giữa nodes và nơi quản trị đã được phép.

### Phần B — Kiểm tra và tạo cluster

1. Start các nodes, kiểm tra `rabbitmq-diagnostics erlang_cookie_sources` từ nơi chạy CLI.
2. Dùng `epmd -names` kiểm tra node distribution listener.
3. Cấu hình peer discovery hoặc manual join **chỉ trên node trống** theo đúng RabbitMQ version.
4. Dùng `rabbitmqctl cluster_status` xác nhận cả ba member.
5. Đảm bảo không có secrets trong terminal output/CI logs.

### Phần C — Negative test cookie mismatch

1. Tạo **node test thứ tư mới, không chứa dữ liệu** và cấp một cookie khác.
2. Thử kết nối/join tới cluster; ghi log **mã lỗi**, không ghi raw cookie.
3. Xác định nguyên nhân xác thực thất bại.
4. Dừng node test thứ tư; provision đúng cluster secret, kiểm tra file permission và khởi động lại theo kế hoạch.
5. Nếu dùng manual join, chỉ chạy lại trên node **không có dữ liệu cần giữ**.
6. Xác minh node mới được nhận vào cụm nếu DNS, ports và peer discovery/join đã đúng.

### Phần D — CLI và TLS

1. Chạy `rabbitmq-diagnostics erlang_cookie_sources` bằng một user không có cookie đúng.
2. Thử `rabbitmq-diagnostics ping`, xác minh lỗi.
3. Chạy lại bằng identity có cookie đúng và permission hợp lệ.
4. Bật distribution TLS trên **một cluster test khác hoặc maintenance window có kiểm soát**, cấu hình CA/certs và CLI.
5. Thử TLS mismatch, sau đó khôi phục cấu hình tương thích.
6. Ghi rõ AMQPS TLS và distribution TLS là hai kênh khác nhau.

### Phần E — Ảnh hưởng đến Java/Spring AMQP

1. Cấu hình Spring Boot app connect tới nodes qua AMQP credentials, không cấp cookie cho app.
2. Publish sự kiện có `messageId` và chờ correlated confirm; consumer ACK sau xử lý.
3. Gây lỗi inter-node trong lab và quan sát cluster health, queue replication/majority và kết quả publish.
4. Chứng minh user/password AMQP đúng không thể sửa lỗi Erlang distribution.
5. Khi cluster hồi phục, đối soát message đã confirm, consumer processing và duplicate side effects nếu có.

### Tiêu chí đạt

- Cùng một cookie bảo mật được provision đến mọi node, file đúng owner/mode.
- Tên node/DNS và EPMD/distribution ports phù hợp.
- CLI dùng đúng cookie và distribution TLS mode.
- Cluster formation thực sự thành công (không chỉ từng node start riêng).
- Cookie mismatch được nhận diện mà không lộ secret hoặc xóa dữ liệu.
- Nếu áp dụng TLS, peer/CLI connection được bảo vệ và xác minh.
- App Java/Spring AMQP hoạt động với credentials riêng, không sử dụng cookie.
- Nhận xét đúng giới hạn: cookie không tự bảo đảm replication, availability hay exactly-once.

## 21. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ cookie là mật khẩu `guest` hoặc AMQP user | Chẩn đoán sai tầng | Tách Erlang distribution khỏi SASL AMQP |
| Để từng node tự tạo cookie rồi cluster | Values khác nhau | Cấp một cookie trước startup |
| Cookie giống nhau nên cho rằng auto-join | Standalone nodes | Peer discovery hoặc `join_cluster` |
| Dùng cookie giống giữa staging và production | Tăng blast radius khi lộ | Mỗi cluster/miền tin cậy có secret riêng |
| File cookie mode `0644` | Lộ secret hoặc bị từ chối | Owner-only `0600` |
| Service chạy dưới user khác vị trí cookie đã cấp | Không tìm/đọc được file | Kiểm tra effective home và file permissions |
| `sudo rabbitmqctl` không chạy nhưng `sudo -u rabbitmq` chạy | Home/cookie CLI khác | Dùng identity đúng và cấp cookie an toàn |
| Dán raw cookie vào issue/log hoặc `--erlang-cookie` | Secret leak | Chẩn đoán bằng source metadata, log an toàn |
| Chỉ mở `5672`/`5671` | AMQP hoạt động nhưng nodes không cluster | Cho phép EPMD/distribution trong internal network |
| Expose `4369`/`25672` ra Internet | Bề mặt tấn công Erlang distribution | NetworkPolicy/firewall allowlist |
| Dùng FQDN nhưng CLI dùng shortnames | Không kết nối đúng node | `RABBITMQ_USE_LONGNAME` / `--longnames` nhất quán |
| Cookie đúng nhưng TLS mode lệch | Handshake thất bại | Đồng bộ server + CLI distribution TLS |
| Chỉ bật AMQPS rồi nghĩ inter-node TLS đã bật | Traffic phân tán chưa được mã hóa | Cấu hình `inet_tls` riêng |
| Thay cookie một node đang chạy | Mất inter-node communication | Rotation đồng bộ theo runbook |
| Đổi secret trong K8s nhưng quên PVC cookie cũ | Pod restart không join lại | Xác minh effective cookie theo image/operator |
| `reset` node để chữa lỗi cookie | Có thể xóa metadata/queue replicas | Sửa nguồn secret/quyền, không reset dữ liệu |
| Chỉ nhìn `cluster_status` rồi kết luận queue chịu lỗi | Replica count của queue có thể khác | Kiểm tra quorum queue membership |
| Lộ cookie nhưng chỉ đổi password AMQP | Erlang distribution secret vẫn bị lộ | Incident response và rotate cookie |
| Copy cookie trong image Docker | Secret đi theo image/registry | Secret injection runtime, ACL hạn chế |

## 22. Câu hỏi tự kiểm tra

1. Erlang cookie dùng trong kết nối nào và không dùng trong kết nối nào?
2. Vì sao `RabbitTemplate` không cần biết giá trị `.erlang.cookie`?
3. Những công cụ CLI nào thường cần cookie và công cụ nào (HTTP API client) không?
4. Cùng cookie là điều kiện **cần** nhưng không phải điều kiện **đủ** để cluster formation thành công vì sao?
5. Port `4369` và `25672` thường có vai trò gì?
6. Vì sao không nên mở Erlang distribution port ra mạng công cộng?
7. Cookie có mã hóa toàn bộ inter-node traffic không?
8. Khi nào cần cấu hình `-proto_dist inet_tls` và vì sao CLI cũng phải đổi cấu hình?
9. Trên Linux, file cookie của server và file mà CLI user tìm tới có thể khác nhau thế nào?
10. `rabbitmq-diagnostics erlang_cookie_sources` cho biết điều gì? Nó có in raw cookie không?
11. Tại sao mode `0600` và file ownership quan trọng?
12. Những điều kiện gì giúp một Pod RabbitMQ reconnect sau restart?
13. Khi dùng FQDN, `RABBITMQ_USE_LONGNAME` ảnh hưởng gì?
14. Vì sao thay cookie một node trong cluster có thể gây gián đoạn?
15. Vì sao không nên dùng `rabbitmqctl reset` để “fix cookie mismatch”?
16. Một cluster ba node có cùng cookie có mặc nhiên cho mọi quorum queue ba replica không?
17. Nếu app AMQP login được nhưng `rabbitmqctl` báo `Invalid challenge reply`, ưu tiên kiểm tra gì?
18. Khi Erlang cookie bị lộ, vì sao đổi password user AMQP là chưa đủ?
19. Làm thế nào kiểm thử khác biệt giữa cookie mismatch với network/TLS failure?
20. Vì sao việc bật publisher confirms và idempotency vẫn cần thiết dù Erlang distribution đã xác thực đúng?

## 23. Ghi nhớ

**Erlang cookie là shared secret của Erlang distribution**, dùng để RabbitMQ nodes và nhiều công cụ CLI chứng thực với nhau. Nó **khác hoàn toàn** username/password AMQP, OAuth token, TLS certificate, virtual host permissions và routing rules.

Để cluster hoạt động an toàn, mọi member phải dùng cùng cookie được cấp từ secret store, file chỉ owner đọc, giá trị ổn định qua restart và khác nhau giữa các cluster. Nhưng **cookie đúng chưa đủ**: node names, DNS, EPMD, distribution ports, cơ chế join/peer discovery và TLS mode phải tương thích. Cookie cũng **không tự mã hóa** kết nối giữa nodes: dùng firewall, TLS distribution và least-privilege administration để bảo vệ bề mặt này.

Khi gặp lỗi `Invalid challenge reply` hay `Erlang distribution failed`, hãy chẩn đoán có thứ tự thay vì dán cookie hoặc reset node. Khi cần rotation, quản lý thay đổi **đồng bộ toàn cụm**, kiểm tra quorum/data safety và có plan khôi phục. Trong hệ thống Java/Spring AMQP, vẫn phải cấu hình credentials AMQP riêng cùng publisher confirms, consumer ACK, retry/DLQ và idempotency để bảo đảm luồng nghiệp vụ.

## Tài liệu tham khảo

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Command Line Tools and Erlang Cookie](https://www.rabbitmq.com/docs/cli)
- [RabbitMQ — Networking and EPMD](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Securing Cluster and CLI Connections with TLS](https://www.rabbitmq.com/docs/clustering-ssl)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Windows Installation](https://www.rabbitmq.com/docs/install-windows)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
