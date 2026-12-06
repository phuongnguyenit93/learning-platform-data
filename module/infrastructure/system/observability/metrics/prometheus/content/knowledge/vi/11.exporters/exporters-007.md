# Exporter cho cơ sở dữ liệu hoặc hệ thống trung gian và quyền truy cập tối thiểu

## 1. Vì sao cần exporter và vì sao phải kiểm soát quyền?

PostgreSQL, MySQL, Redis, RabbitMQ hay Kafka có các cách công bố thông tin vận hành khác nhau: bảng thống kê, lệnh quản trị, API hoặc JMX. Prometheus không nhất thiết hiểu từng giao thức đó. **Exporter** đóng vai trò bộ chuyển đổi: kết nối tới hệ thống được giám sát, đọc các thống kê đã được cho phép, chuyển thành metrics và công bố endpoint Prometheus-compatible, thường là `/metrics`.

Ví dụ một dịch vụ checkout dùng PostgreSQL:

~~~mermaid
flowchart LR
    DB[("PostgreSQL :5432")] -->|"SQL thống kê, tài khoản monitoring"| EX["postgres_exporter :9187"]
    PR["Prometheus :9090"] -->|"HTTP GET /metrics"| EX
    EX -->|"Exposition: pg_* và pg_up"| PR
    PR --> TS[("TSDB / WAL / blocks")]
    TS --> PQ["PromQL / recording & alerting rules"]
    GF["Grafana"] -->|"HTTP API query"| PQ
    PQ -->|"Time series"| GF
    PQ -->|"Alerts khi rule firing"| AM["Alertmanager"]
~~~

**Có hai kết nối có ranh giới bảo mật khác nhau:**

1. **Exporter → PostgreSQL:** dùng tài khoản cơ sở dữ liệu và các quyền đọc thống kê. Đây là điểm cần áp dụng **least privilege** để một exporter bị xâm nhập không trở thành tài khoản quản trị database.
2. **Prometheus → Exporter:** dùng HTTP/HTTPS scrape endpoint metrics. Đây là điểm cần giới hạn mạng, xác thực/TLS khi phù hợp để tránh lộ thông tin hạ tầng hoặc bị lạm dụng.

Exporter **không nên** cần tài khoản superuser, quyền sửa dữ liệu ứng dụng hoặc quyền quản trị toàn hệ thống chỉ để đo lưu lượng, kết nối, bộ nhớ, độ trễ và trạng thái hàng đợi.

Bài thuộc chương **Exporter** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Nội dung liên hệ trực tiếp đến scrape, discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, lưu trữ TSDB, Grafana và kiểm soát hiệu năng/cardinality. Không có ghi chú học thuật riêng bổ sung.

Sau bài học, người học có thể:

- Phân biệt exporter của database/middleware với instrumentation trong ứng dụng.
- Chọn đúng exporter hoặc endpoint metrics tích hợp sẵn cho từng công nghệ.
- Thiết kế tài khoản giám sát riêng, quyền tối thiểu, cơ chế cấp/luân chuyển secrets và network policy.
- Triển khai ví dụ PostgreSQL exporter với Prometheus và kiểm chứng bằng `up` và `pg_up`.
- Phân biệt lỗi **Prometheus không scrape được exporter** với lỗi **exporter không truy cập được hệ thống nguồn**.
- Tránh thu thập thông tin nhạy cảm, nhãn cardinality cao và các truy vấn thống kê gây tải không cần thiết.
- Viết truy vấn, cảnh báo và quy trình xử lý sự cố thực tế.

## 2. Chọn exporter hoặc endpoint tích hợp theo loại hệ thống

| Hệ thống | Cách thu thập phổ biến | Cổng/điểm nhận dạng thường gặp | Nhóm chỉ số chính |
| --- | --- | --- | --- |
| **PostgreSQL** | Prometheus Community `postgres_exporter` truy cập views/functions thống kê | Exporter HTTP thường ở `:9187/metrics` | Connections, transactions, deadlocks, activity, database statistics |
| **MySQL/MariaDB** | `mysqld_exporter` đọc status và metadata qua tài khoản riêng | Exporter HTTP thường ở `:9104/metrics` | Threads, queries, InnoDB, replication, errors |
| **Redis/Valkey** | `redis_exporter` truy vấn các lệnh giám sát của server | Exporter HTTP thường ở `:9121/metrics` | Memory, connections, commands, persistence, replication, latency |
| **RabbitMQ** | Plugin `rabbitmq_prometheus` tích hợp trong broker | Endpoint `:15692/metrics` theo cấu hình mặc định | Queue totals, ready/unacked messages, connections, node/broker state |
| **Kafka** | JMX exporter cho broker/JVM; exporter/collector phù hợp để đo consumer groups/lag | Tùy mô hình; không có một cổng chuẩn cho mọi triển khai | Broker health, partitions, throughput, replica state, consumer lag |
| **Middleware khác** | Exporter chuyên dụng hoặc endpoint Prometheus tích hợp | Phụ thuộc sản phẩm và phiên bản | Queue depth, errors, throughput, saturation |

**Không phải mọi sản phẩm đều cần một tiến trình exporter tách biệt.** RabbitMQ có Prometheus plugin tích hợp; Kafka có thể dùng JMX exporter để xuất MBeans từ broker JVM. Chọn giải pháp phù hợp với phiên bản, nền tảng đang chạy và quyền truy cập được phép.

**Không đồng nhất các metric names giữa exporter.** Ví dụ PostgreSQL exporter thường xuất `pg_up` trong khi Redis exporter xuất `redis_up`. Một số metric names, collectors hoặc labels có thể đổi giữa các phiên bản exporter; cần kiểm tra `/metrics`, tài liệu release và dashboard tương thích với phiên bản thực tế.

### 2.1. Instrumentation, exporter và agent khác nhau

- **Instrumentation trực tiếp:** ứng dụng tự cập nhật Counter, Gauge, Histogram; thư viện client phục vụ `/metrics`.
- **Exporter:** đọc trạng thái từ phần mềm không được instrument trực tiếp hoặc có giao diện thống kê riêng rồi chuyển thành metrics.
- **Agent/collector:** có thể nhận, xử lý, gửi telemetry theo kiến trúc khác; không mặc định là exporter và không nhất thiết công bố HTTP endpoint kiểu Prometheus.

Trong cả ba trường hợp, Prometheus chỉ có thể truy vấn nếu **data source/target và quyền truy cập** được cấu hình đúng. Bài này tập trung vào exporter kết nối database/middleware.

## 3. Mô hình quyền tối thiểu: chia thành hai tài khoản và hai tuyến mạng

### 3.1. Quyền thực sự cần của exporter

Tài khoản exporter chỉ nên có những đặc quyền **đủ để đọc metrics đã chọn**:

1. Được xác thực đến database/broker từ địa chỉ hoặc identity được cấp phép.
2. Được đọc các views/system statistics hoặc gọi các lệnh quản lý cần thiết.
3. Không có quyền ghi/sửa/xóa dữ liệu nghiệp vụ, tạo user quản trị, thay cấu hình hoặc thực thi lệnh tùy ý, trừ khi một collector cụ thể thực sự yêu cầu và rủi ro đã được phê duyệt.
4. Không dùng lại credentials của ứng dụng, admin, superuser hoặc tài khoản CI.
5. Có owner, vòng đời, giới hạn mạng, khả năng thu hồi và audit phù hợp.

**Least privilege là theo yêu cầu của các collectors được bật**, không có một lệnh `GRANT` chung cho mọi hệ thống. Một quyền đọc thống kê vẫn có thể tiết lộ thông tin vận hành hoặc nội dung câu lệnh SQL; “read-only” không đồng nghĩa “không nhạy cảm”.

| Đối tượng | Quyền nên có | Quyền nên tránh |
| --- | --- | --- |
| Exporter → PostgreSQL | `CONNECT` và quyền xem các thống kê cần dùng | `SUPERUSER`, `CREATEDB`, `CREATEROLE`, quyền DML/DDL trên dữ liệu ứng dụng |
| Exporter → MySQL | Quyền quan sát status/metadata theo collector và phiên bản | `ALL PRIVILEGES`, quyền DML/DDL, cấp toàn quyền database |
| Exporter → Redis | ACL user cho tập lệnh giám sát thực sự cần | `+@all`/`+@admin`, `MONITOR`, quét/tải dữ liệu key tùy ý |
| Exporter/metrics endpoint → RabbitMQ | Chỉ đọc các số liệu aggregate được cấp phép; nếu plugin public nội bộ thì hạn chế mạng | Dùng tài khoản management administrator chỉ để lấy metrics |
| Kafka metrics exporter | Quyền đọc metadata/group/topic cần đo, broker/JMX access đúng phạm vi | Principal admin cluster toàn quyền khi không cần |
| Prometheus → Exporter | Chỉ HTTP scrape endpoint, TLS/auth khi cần | Quyền truy cập database trực tiếp hoặc quyền gọi mọi admin API |

### 3.2. Phân vùng hai chiều kết nối

~~~text
Mạng A: database/private subnet
  postgres:5432  ← chỉ cho exporter/ứng dụng có quyền truy cập

Mạng B: observability/internal
  postgres-exporter:9187 ← chỉ Prometheus/đội vận hành cần thiết
  prometheus:9090        ← chỉ Grafana/API clients được ủy quyền

Không publish database/admin API hoặc /metrics ra Internet chỉ vì lab hoạt động.
~~~

Mỗi hop có bảo vệ độc lập: PostgreSQL xác thực client database; endpoint exporter có thể được bảo vệ bằng mạng hoặc TLS/auth; Prometheus HTTP API lại có chính sách riêng. **Thêm Basic Auth ở Prometheus scrape job không thay thế quyền hạn tài khoản exporter đối với PostgreSQL.**

## 4. PostgreSQL: dùng user monitoring chuyên biệt

### 4.1. Điều kiện và quyền PostgreSQL

Prometheus Community `postgres_exporter` thường đọc những thông tin thống kê như `pg_stat_database`, `pg_stat_activity` và các views liên quan. PostgreSQL có predefined roles hữu ích:

- `pg_read_all_stats`: xem các thống kê và một số thông tin giám sát thông thường bị giới hạn với user thường.
- `pg_read_all_settings`: xem cả cấu hình thường chỉ superuser thấy; vì vậy có thể nhạy cảm.
- `pg_stat_scan_tables`: dùng một số monitoring functions có thể khóa bảng khi thực thi; cần cân nhắc chi phí.
- `pg_monitor`: role giám sát **bao gồm** ba nhóm quyền trên, do đó **rộng hơn** `pg_read_all_stats`.

**Một cách cấp quyền phổ biến, không phải tối thiểu tuyệt đối**, cho PostgreSQL 10+:

~~~sql
-- Thực hiện bằng tài khoản quản trị được ủy quyền,
-- trên PostgreSQL test hoặc theo quy trình thay đổi của tổ chức.
CREATE ROLE prometheus_exporter LOGIN;
GRANT CONNECT ON DATABASE postgres TO prometheus_exporter;
GRANT pg_monitor TO prometheus_exporter;
~~~

Lệnh này **không** cấp `SUPERUSER`, quyền ghi dữ liệu ứng dụng hay `CREATEROLE`. Tuy nhiên, `pg_monitor` có thể xem thông tin khá rộng, bao gồm một số cấu hình và activity; nó không nên được mô tả là “chỉ đọc dữ liệu vô hại”.

Khi mục tiêu thật sự là quyền hẹp nhất, có thể **thử `pg_read_all_stats` trước** và chỉ bổ sung các quyền mà collector đã được duyệt chứng minh cần. Một số exporter/collectors có yêu cầu khác nhau theo PostgreSQL version, extensions (chẳng hạn `pg_stat_statements`) và cấu hình ứng dụng. Nếu thiếu quyền, ưu tiên tắt collector không cần thiết hoặc cấp quyền **có mục tiêu**, không chuyển ngay sang superuser.

### 4.2. Đặt mật khẩu an toàn

Trong `psql`, có thể đặt mật khẩu tương tác:

~~~text
\password prometheus_exporter
~~~

Lệnh nhập mật khẩu tương tác giúp tránh viết secret trực tiếp vào SQL script hoặc shell history. Đối với production, ưu tiên cơ chế cấp identity/secret, rotation và audit được tổ chức phê duyệt. Không copy mật khẩu thật vào bài học, ticket, ConfigMap hoặc repository.

Sau khi tạo role, kiểm tra bằng quyền thích hợp:

~~~sql
SELECT rolname, rolcanlogin, rolsuper, rolcreaterole, rolcreatedb
FROM pg_roles
WHERE rolname = 'prometheus_exporter';
~~~

Kỳ vọng có login, **không** phải superuser, không có quyền tạo role/database. Kiểm tra quyền hiện hữu qua `pg_roles`/`pg_auth_members` hoặc công cụ quản trị của tổ chức; không cần hiển thị hash/password.

### 4.3. Không bỏ qua `pg_hba.conf` và TLS

Đúng role chưa đủ: PostgreSQL còn áp dụng `pg_hba.conf`, cơ chế xác thực và có thể là TLS. Một kết nối có thể thất bại do:

- Địa chỉ client exporter không nằm trong mạng/host được phép.
- Sai database name, user, password hoặc phương thức xác thực.
- Certificate server không được CA của exporter tin cậy.
- Hostname không khớp certificate khi dùng `sslmode=verify-full`.
- Server đạt giới hạn connections hoặc không đáp ứng kịp thời.

Trong môi trường thật, ưu tiên kết nối TLS có xác minh danh tính, hạn chế địa chỉ nguồn, và nếu phù hợp sử dụng secrets/identity ngắn hạn. **Không giảm `sslmode` chỉ để làm lỗi xác thực biến mất.** Trong lab hoàn toàn cô lập có thể dùng `sslmode=disable` để tập trung vào cấu hình exporter, nhưng phải gắn nhãn rõ rằng đó không phải cấu hình production.

## 5. Các exporter middleware: hạn chế quyền theo câu lệnh và phạm vi

### 5.1. Redis/Valkey exporter

`redis_exporter` có thể lấy các nhóm thống kê từ Redis/Valkey. Với Redis có ACL, tạo **một user giám sát chuyên dụng** thay vì dùng `default` hoặc tài khoản admin. Quyền cần phụ thuộc các collector đang bật và lệnh thực tế chúng gọi.

Các câu hỏi cần review:

- Exporter cần `INFO`, `PING`, `SLOWLOG`, `LATENCY` hoặc lệnh `CONFIG GET` nào?
- Có thật sự cần đọc key-level metrics không? Các chế độ quét keys, đọc giá trị key, liệt kê clients hoặc xuất client ports có thể tăng tải, lộ thông tin và cardinality.
- Có thể giới hạn theo ACL command categories hoặc từng lệnh/subcommand để không cấp `+@all` hay quyền thay cấu hình?
- Redis có bật TLS, certificate validation và giới hạn network đúng không?

Exporter hỗ trợ `redis://` cho endpoint thường và `rediss://` khi Redis dùng TLS. Cấu hình user/password và **password file** là tùy chọn của chính Redis exporter. **Quan trọng:** `--redis.password-file` của dự án `oliver006/redis_exporter` được thiết kế để đọc file theo định dạng mapping JSON URI→password trong các chế độ hỗ trợ nhiều targets; **không mặc định giống tệp plaintext một dòng** của một số exporter khác. Phải theo tài liệu version của exporter đang triển khai.

Hạn chế các tính năng “export key values” khi không có nhu cầu rõ ràng; metrics chứa giá trị key có thể lộ dữ liệu khách hàng. Quyền ACL hẹp làm cho thất bại thu thập có thể xuất hiện ở từng nhóm metrics; cần kiểm tra exporter logs (đã redacted) và trạng thái thu thập.

### 5.2. RabbitMQ: plugin metrics sẵn có

RabbitMQ có plugin `rabbitmq_prometheus`; khi được bật, endpoint HTTP metrics thường nằm ở `:15692/metrics`. Điều này khác với việc cho exporter dùng tài khoản quản trị gọi RabbitMQ Management API để truy vấn từng queue.

~~~bash
# Thao tác minh họa chỉ trên một RabbitMQ node được quản trị cho phép.
rabbitmq-plugins enable rabbitmq_prometheus
~~~

Không coi việc mở endpoint mới là hoàn tất bảo mật. Cần giới hạn mạng của `15692` để Prometheus được phép truy cập, chọn mức chi tiết metrics cần thiết, xem xét chi phí khi có rất nhiều queues/vhosts và bảo vệ endpoint bằng cơ chế mạng/TLS/proxy phù hợp.

Đừng dùng số lượng queue rất lớn với tên queue sinh động làm labels không giới hạn nếu dashboard chỉ cần tổng số message. Việc bật các chế độ per-object/per-queue thường tăng số series; phải cân đối giữa giá trị vận hành và tải của broker.

### 5.3. Kafka: phân biệt broker metrics với consumer lag

Kafka có nhiều nguồn metrics:

- **Broker/JVM metrics:** thường thông qua JMX và JMX exporter hoặc lớp quan sát phù hợp.
- **Topics/partitions/consumer groups và lag:** có thể cần exporter đọc metadata/group offsets hoặc hệ thống monitoring hỗ trợ Kafka protocol.
- **Client-side metrics:** có thể được instrument tại producer/consumer ứng dụng.

Một exporter muốn đọc consumer lag không nhất thiết cần quyền admin cluster. Hãy xác định **những topics/groups cần đo** và ACLs tương ứng với API requests thực sự dùng. Không mặc định một principal có thể đọc mọi topic/group, cũng không dùng tài khoản superuser chỉ để dashboard hiện dữ liệu.

Kafka có thể có hàng nghìn partitions và consumer groups: labels `topic`, `partition`, `group`, `broker` có thể tạo cardinality lớn. Cần chủ động chọn mức chi tiết ở exporter và trong recording rules thay vì luôn giữ mọi chiều.

### 5.4. MySQL/MariaDB: quyền status không phải quyền dữ liệu ứng dụng

`mysqld_exporter` thường cần các quyền để đọc status và metadata (phụ thuộc collectors, phiên bản MySQL/MariaDB và đối tượng cần giám sát). Một số hướng dẫn cũ gợi ý quyền rộng như `PROCESS`, `REPLICATION CLIENT` và `SELECT`; **không sao chép nguyên nhóm quyền đó vào mọi môi trường** khi chỉ cần metrics giới hạn.

Đánh giá:

1. Collectors nào đã được bật và có thật sự cần table-level stats, replication, InnoDB, performance schema?
2. Những quyền nào cho phép xem dữ liệu hoặc câu SQL của user khác?
3. Có thể cấp theo schema/table/view cụ thể hoặc chỉ sử dụng performance metadata thay vì dữ liệu nội dung không?
4. Một user read-only có thể vẫn thấy thông tin nhạy cảm; cần phân vùng và kiểm soát log, network, TLS.

Thực hành theo tài liệu của **đúng exporter và version** đang dùng, thử trong staging, sau đó mới đưa quyền bổ sung vào production.

## 6. Bảo vệ hai kết nối và cách lưu credentials

### 6.1. Exporter → database/middleware

Đây thường là kết nối có mật khẩu, token, mTLS hoặc IAM identity. Credential của exporter:

- Chỉ cho phép truy cập **nguồn cụ thể**, không dùng chung mọi database.
- Được mount từ secret store/tệp đọc được bởi user chạy exporter hoặc identity workload; áp dụng quyền tối thiểu.
- Có thời hạn/rotation và khả năng revoke độc lập với credentials ứng dụng.
- Không nằm trong metrics labels, query strings, dashboard, shell history, container args hoặc Git.
- Có TLS validation phù hợp (CA, DNS SAN, client certificate khi cần).

### 6.2. Prometheus → exporter

Đây là tuyến scrape HTTP. Prometheus có thể dùng `scheme: https`, `tls_config`, `basic_auth.password_file` hoặc `authorization.credentials_file` khi exporter/proxy hỗ trợ:

~~~yaml
scrape_configs:
  - job_name: secure-postgres-exporter
    scheme: https
    static_configs:
      - targets: ["postgres-exporter.internal.example:9187"]
    basic_auth:
      username: metrics_scraper
      password_file: /etc/prometheus/secrets/scrape-password
    tls_config:
      ca_file: /etc/prometheus/pki/exporter-ca.crt
      server_name: postgres-exporter.internal.example
      insecure_skip_verify: false
~~~

Đây là **cấu hình có điều kiện**, chỉ dùng khi đầu bên kia thực sự cung cấp HTTPS và Basic Auth (trực tiếp hoặc qua proxy). `basic_auth` trong Prometheus **không** tự bật authentication cho exporter. Các exporter phổ biến có thể mặc định phục vụ HTTP không xác thực; production cần bảo vệ bằng network policy, TLS/auth hoặc proxy phù hợp.

### 6.3. Secrets và quyền hệ điều hành

Đối với container/Kubernetes:

- Tách tệp cấu hình không bí mật (ConfigMap) khỏi secret/password/private keys.
- Mount secrets bằng filesystem permissions phù hợp với **UID thực tế chạy exporter**, không đơn giản chỉ cấp `0400` cho root khi process không phải root.
- Mount chỉ đọc; kiểm soát quyền traversal ở thư mục cha.
- Không dùng `chmod 777` để khắc phục lỗi.
- Không đặt mật khẩu trong `DATA_SOURCE_NAME` chứa toàn bộ URL có password nếu có cách dùng password file, vì có thể lộ qua process metadata/logs.
- Đừng hiểu base64 trong Kubernetes Secret là mã hóa; secret-at-rest và RBAC là trách nhiệm triển khai riêng.

Việc thay secret trên volume **không bảo đảm** mọi exporter tự đọc lại ngay. Cần xác minh cơ chế reload/restart của exporter, token và TLS sessions; thiết kế rotation có overlap khi được hỗ trợ.

## 7. Lab PostgreSQL exporter với user riêng và Prometheus

Lab này minh họa **tài khoản monitoring chuyên dụng**, exporter đọc password từ file và Prometheus chỉ scrape exporter. Có thể thực hành trên Docker Compose trong mạng local. Người học tạo các file được nêu **trong thư mục lab riêng**; không tạo file mới trong thư mục module bài học.

**Giới hạn bảo mật lab:** PostgreSQL kết nối không TLS trong network Docker nội bộ để tập trung vào ý tưởng. Dùng dữ liệu giả, chỉ bind Prometheus API về `127.0.0.1`. Không dùng nguyên cấu hình này cho production. Mật khẩu postgres admin ví dụ bên dưới là placeholder chỉ dùng lab; phải thay bằng secret được cấp an toàn trong triển khai thật.

### 7.1. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: postgres-exporter
    static_configs:
      - targets: ["postgres-exporter:9187"]
        labels:
          service: checkout-db
          environment: lab
~~~

Prometheus scrape endpoint `http://postgres-exporter:9187/metrics` bên trong Compose network. Exporter **mới là thành phần kết nối tới PostgreSQL**; Prometheus không cần user/password database.

### 7.2. File `compose.yaml`

~~~yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: postgres
      POSTGRES_DB: postgres
      POSTGRES_PASSWORD: "LAB_ONLY_CHANGE_ME"
    volumes:
      - postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 15

  postgres-exporter:
    image: quay.io/prometheuscommunity/postgres-exporter:v0.21.0
    command:
      - "--datasource.uri=postgres:5432/postgres?sslmode=disable"
      - "--datasource.pass-file=/run/secrets/pg_monitor_password"
    environment:
      DATA_SOURCE_USER: prometheus_exporter
    volumes:
      - ./secrets/pg_monitor_password:/run/secrets/pg_monitor_password:ro
    depends_on:
      postgres:
        condition: service_healthy

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - postgres-exporter

volumes:
  postgres-data:
  prometheus-data:
~~~

**Tại sao khác hai loại credential?** `POSTGRES_PASSWORD` ở service `postgres` là mật khẩu quản trị **chỉ phục vụ bootstrap lab**. `postgres-exporter` không sử dụng mật khẩu admin đó: nó đọc mật khẩu **user `prometheus_exporter`** từ mount riêng `pg_monitor_password`. Trong triển khai thật, không ghi bất kỳ mật khẩu nào thành literal trong Compose; cấp từ secret manager và pin versions/digests đã kiểm thử.

Ở ví dụ này, `--datasource.uri` là **địa chỉ database và tham số kết nối**, không chứa username/password; `DATA_SOURCE_USER` khai báo user; `--datasource.pass-file` trỏ tới tệp secret trong exporter container. Cú pháp này phù hợp với postgres_exporter 0.21.x. Một số biến môi trường cũ như `DATA_SOURCE_URI` hay `DATA_SOURCE_PASS_FILE` đã được deprecate trong nhánh gần đây; cần theo tài liệu phiên bản exporter.

### 7.3. Chuẩn bị mật khẩu exporter và tạo role

Trước khi chạy Compose, tạo thư mục `secrets` và tệp `secrets/pg_monitor_password` chứa **chỉ mật khẩu của user monitoring**, không có khoảng trắng hoặc newline ngoài ý muốn. Dùng editor/secret manager hoặc nhập tương tác; không sử dụng thông tin thật từ production.

Một ví dụ trong Bash trên Linux/macOS để nhập bí mật mà không ghi vào history:

~~~bash
mkdir -p secrets
umask 077
read -r -s -p "Exporter role password (lab): " MONITOR_PASSWORD
printf '\n'
printf '%s' "$MONITOR_PASSWORD" > secrets/pg_monitor_password
unset MONITOR_PASSWORD
~~~

Trong PowerShell, cách nhập SecureString và ghi secret file phải được thiết kế theo nền tảng/encoding; người học có thể dùng editor riêng của lab để tạo tệp. Không commit thư mục `secrets`, không upload nội dung file, và xác minh nó thực sự được mount/readable với user trong container.

Chạy database trước:

~~~bash
docker compose up -d postgres
docker compose ps
docker compose exec postgres psql -U postgres -d postgres
~~~

Tại dấu nhắc `psql`, cấp quyền bằng user quản trị lab:

~~~sql
CREATE ROLE prometheus_exporter LOGIN;
GRANT CONNECT ON DATABASE postgres TO prometheus_exporter;
GRANT pg_monitor TO prometheus_exporter;
~~~

Sau đó trong `psql` sử dụng:

~~~text
\password prometheus_exporter
~~~

Nhập **chính xác mật khẩu vừa lưu trong `secrets/pg_monitor_password`** khi được hỏi. Thoát bằng `\q`. Không đặt mật khẩu trong chuỗi `CREATE ROLE ... PASSWORD '...'` của tài liệu mẫu hoặc truyền trong command-line args thật.

Lệnh PostgreSQL `GRANT pg_monitor` là lựa chọn phổ biến cho bài thực hành với postgres_exporter, **không tuyên bố quyền tối thiểu tuyệt đối cho mọi collector**. Trong production, review grants/collectors theo chính sách riêng; có thể thử role hẹp hơn trước và cấp bổ sung có kiểm chứng.

### 7.4. Chạy exporter và Prometheus

~~~bash
docker compose up -d postgres-exporter prometheus
docker compose ps
docker compose logs --tail=60 postgres-exporter
docker compose logs --tail=60 prometheus
~~~

Kiểm tra Prometheus config:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Nếu role được tạo **sau** lần khởi động đầu của exporter, hãy đợi một vòng scrape mới và kiểm tra logs/metrics. Không phải exporter nào cũng khởi động thành công khi secret file chưa tồn tại; vì thế cần **tạo file trước khi chạy exporter**.

### 7.5. Xác minh từ ngoài vào trong

Mở trên máy học:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

| Điểm kiểm tra | Truy vấn hoặc thao tác | Ý nghĩa |
| --- | --- | --- |
| Exporter reachable | `up{job="postgres-exporter"}` | `1` khi Prometheus scrape endpoint exporter thành công |
| Exporter kết nối PostgreSQL | `pg_up{job="postgres-exporter"}` | `1` khi exporter kết nối và lấy thống kê từ PostgreSQL được; `0` khi không |
| Self-scrape của Prometheus | `up{job="prometheus"}` | Xác minh riêng Prometheus tự scrape |
| Thời gian scrape | `scrape_duration_seconds{job="postgres-exporter"}` | Phát hiện scrape tăng thời gian/tiệm cận timeout |
| Số samples scrape | `scrape_samples_scraped{job="postgres-exporter"}` | Kiểm tra số lượng samples endpoint công bố |
| Chỉ số DB | `pg_stat_database_numbackends` hoặc tên hiện diện trên `/metrics` | Quan sát số kết nối backend theo database |

Ví dụ:

~~~promql
up{job="postgres-exporter"}

pg_up{job="postgres-exporter"}

pg_stat_database_numbackends{job="postgres-exporter",datname="postgres"}

sum by (service, environment) (
  rate(pg_stat_database_xact_commit{job="postgres-exporter"}[5m])
)
~~~

Query tốc độ `pg_stat_database_xact_commit` yêu cầu nhiều samples sau scrape. Tên metrics/labels có thể khác theo collector và version, vì vậy nếu raw query rỗng hãy xem `/metrics` của exporter và tài liệu version trước khi sửa truy vấn bằng phỏng đoán.

**Hai trạng thái khác nhau dễ bị nhầm:**

| `up` | `pg_up` | Diễn giải |
| ---: | ---: | --- |
| 1 | 1 | Prometheus scrape được exporter và exporter kết nối DB được |
| 1 | 0 | Exporter HTTP vẫn chạy nhưng không truy cập được DB hoặc truy cập thống kê thất bại |
| 0 | Có thể không có sample mới | Prometheus không scrape được exporter; không suy ra database đã hỏng |
| Không có series | Không có series | Target có thể chưa được discovery, job chưa nạp, bị relabel drop hoặc samples đã stale |

Một exporter có thể trả HTTP 200 chứa `pg_up 0`, nên **chỉ dựa vào `up=1` là chưa đủ**. Ngược lại, `up=0` không kết luận database chết vì lỗi có thể nằm ở network/endpoint exporter.

### 7.6. Xác minh endpoint từ đúng network

Trong Compose, exporter không publish cổng `9187` lên máy host; điều này có chủ đích nhằm hạn chế bề mặt truy cập. Nếu muốn thử HTTP từ Prometheus container, image `prom/prometheus` có thể không có `curl`. Thay vì thay image production chỉ để debug, dùng Prometheus Targets/API hoặc công cụ tạm thời trong network lab có quyền hạn phù hợp.

Trong môi trường thật, không mở cổng database hoặc metrics ra Internet cho việc “kiểm tra nhanh”. Chỉ kiểm tra từ nguồn mạng có quyền truy cập, ghi nhận HTTP status và metrics đã được duyệt; không dump toàn bộ payload nếu có labels nhạy cảm.

### 7.7. Kết thúc lab

~~~bash
docker compose down
~~~

Lệnh trên mặc định không xóa named volumes. Nếu dùng volume cũ, PostgreSQL đã bootstrap từ lần đầu sẽ **không áp dụng lại** giá trị `POSTGRES_PASSWORD` mới chỉ vì bạn sửa Compose; thay password phải theo cơ chế PostgreSQL và đồng bộ secret exporter. Không xóa volumes của môi trường có dữ liệu cần bảo toàn.

## 8. PromQL, recording rules, alerting và Grafana

### 8.1. Tạo panel có ý nghĩa

Một số ví dụ dựa trên metrics PostgreSQL thường gặp:

~~~promql
# Số backend connections của các database, theo instance/database.
pg_stat_database_numbackends{job="postgres-exporter"}

# Tốc độ transaction commits theo instance/database, khi metric có mặt.
sum by (service, instance) (
  rate(pg_stat_database_xact_commit{job="postgres-exporter"}[5m])
)

# Tình trạng collector DB, không trộn với khả năng scrape HTTP.
pg_up{job="postgres-exporter"}
~~~

Đơn vị `pg_stat_database_numbackends` là số kết nối (Gauge); không dùng `rate()` như một Counter. `pg_stat_database_xact_commit` là Counter theo thống kê database; nên dùng `rate()` hoặc `increase()` khi hỏi tốc độ/số giao dịch trong cửa sổ. Với các database có nhiều exporter, giữ nhãn `instance`, `datname` phù hợp trước khi `sum()` để không vô tình gộp metrics khác nguồn.

Grafana trỏ đến **Prometheus HTTP API**, không truy cập PostgreSQL trực tiếp qua exporter. Nếu Grafana và Prometheus ở cùng Compose network, URL data source thường là `http://prometheus:9090`. Dashboard chỉ nên hiển thị các labels tổng hợp cần thiết, không đưa username, raw query text hay dữ liệu nhạy cảm thành dimension.

### 8.2. Recording rule tổng hợp thống kê

~~~yaml
groups:
  - name: database-traffic
    interval: 30s
    rules:
      - record: service:postgres_xact_commit:rate5m
        expr: |
          sum by (service, environment) (
            rate(pg_stat_database_xact_commit{job="postgres-exporter"}[5m])
          )
~~~

Rule tạo series mới đại diện tốc độ giao dịch/giây. Nó giúp các dashboard dùng chung truy vấn, nhưng không thay thế việc kiểm tra nguồn exporter hoặc quyền DB. Không dùng recording rule để che việc dữ liệu nhạy cảm đã ingest; raw series có thể vẫn còn trong TSDB.

### 8.3. Tách hai loại alert

~~~yaml
groups:
  - name: exporter-health
    rules:
      - alert: PostgresExporterUnreachable
        expr: up{job="postgres-exporter"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được postgres_exporter tại {{ $labels.instance }}"
          description: "Kiểm tra exporter process, DNS, network, metrics endpoint và scrape config."

      - alert: PostgresExporterCannotReadDatabase
        expr: pg_up{job="postgres-exporter"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "postgres_exporter không đọc được PostgreSQL tại {{ $labels.instance }}"
          description: "Kiểm tra quyền role, password, DB network, pg_hba và TLS."
~~~

Đây là hai alerts **khác nguyên nhân và khác hướng xử lý**. Nếu exporter mất hoàn toàn thì `pg_up` có thể stale/không hiện; alert thứ hai không thay thế alert thứ nhất. Nếu target biến mất khỏi discovery hoặc Prometheus dừng hoàn toàn, cả hai điều kiện cũng có thể không đủ; cần giám sát target count/expected state và external monitoring.

Alertmanager nhận và định tuyến alerts; nó **không tự kết nối PostgreSQL** để kiểm tra. Đừng chèn DB password, user-specific query hoặc địa chỉ nhạy cảm không cần thiết vào alert annotations.

## 9. Cardinality, chi phí thu thập và tác động lên nguồn

### 9.1. Chọn mức độ chi tiết phù hợp

Exporter có thể xuất metrics theo database, table, index, queue, topic, partition, consumer group hoặc Redis key. Những labels này có thể nhân số series:

~~~text
Ví dụ Kafka:
  12 brokers × 100 topics × 20 partitions
  = 24.000 tổ hợp series lý thuyết cho một metric có cả ba chiều.

Scrape mỗi 15 giây:
  24.000 × 4 ≈ 96.000 samples/phút cho metric đó,
  nếu mọi tổ hợp đều tồn tại và được xuất liên tục.
~~~

Ví dụ minh họa, không phải khẳng định Kafka exporter cụ thể luôn xuất đủ các chiều ấy. Nếu có thêm consumer group, cluster hoặc region, số tổ hợp có thể tăng mạnh.

Đừng dùng metrics để lưu:

- Redis key names/values có dữ liệu khách hàng.
- SQL query text, username/connection strings có secrets.
- RabbitMQ message payload, queue names chứa mã giao dịch riêng.
- Kafka message keys, customer identifiers hoặc topic/partition dimensions không phục vụ vận hành.

Một số exporter có tùy chọn mở collectors nâng cao hoặc key-level/queue-level metrics. Chỉ bật sau khi đo cardinality, độ trễ query và khả năng bảo mật. Việc dùng `metric_relabel_configs` để drop samples **sau scrape** có thể giảm TSDB ingest nhưng **không giảm lượng công việc exporter đã làm với database/broker**.

### 9.2. Tránh exporter tạo tải đột biến

Đối với PostgreSQL, một số views/functions thống kê vẫn có chi phí CPU, I/O hoặc locking; với MySQL performance schema, Redis SCAN, RabbitMQ per-queue metrics và Kafka metadata scans cũng có thể tốn tài nguyên. Để tránh hệ thống quan sát làm hại hệ thống được quan sát:

1. Chọn collectors hữu ích nhất trước; không bật mọi collector chỉ vì có sẵn.
2. Đặt `scrape_interval` dựa trên giá trị vận hành, tải DB/broker và thời gian mỗi lần thu thập.
3. Đặt `scrape_timeout` **nhỏ hơn** `scrape_interval` và có giới hạn timeout của collector/DB.
4. Giám sát `scrape_duration_seconds`, `scrape_samples_scraped`, số kết nối exporter, tài nguyên và errors.
5. Khi mở rộng số targets, tránh một exporter serially truy vấn quá nhiều nguồn gây nghẽn; xem mô hình multi-target exporter hoặc deploy per-instance có giới hạn hợp lý.
6. Có kế hoạch rollback khi bật collector mới làm tăng query time/cardinality.

Nếu scrape timeout quá ngắn, một exporter chậm có thể khiến Prometheus đánh dấu `up=0` dù database vẫn khỏe. Nếu quá dài, tác vụ thu thập làm ảnh hưởng nguồn và chiếm tài nguyên. Cần đo thực tế và cân đối.

### 9.3. Nhãn và recording rules

Nhãn `service`, `environment`, `cluster`, `instance`, `datname` từ discovery/target relabeling cần ổn định. Không dùng tên deployment chứa timestamp hoặc ID ngẫu nhiên làm label nếu không cần. PromQL `sum by(service)` chỉ thay đổi kết quả truy vấn, không xóa nhãn gốc trong TSDB. Recording rules giúp giảm query lặp lại nhưng tự tạo series mới và có chi phí evaluation/storage.

## 10. Xử lý sự cố theo đường dữ liệu

| Triệu chứng | Câu hỏi kiểm tra | Cách xử lý |
| --- | --- | --- |
| `/targets` không có exporter | Job đã nạp và discovery có target chưa? | Xác minh `prometheus.yml`, `promtool check config`, config/relabeling |
| `up=0` | Prometheus có kết nối được HTTP exporter không? | Kiểm tra DNS, port, network, TLS/auth, timeout, `lastError` |
| `up=1` nhưng `pg_up=0` | Exporter có kết nối DB và đọc thống kê được không? | Xem DB network, `pg_hba`, role, password, CA, quyền collectors |
| `pg_up=1` nhưng một metric vắng | Collector có bật/được cấp quyền không? Metric name có khác version? | Kiểm tra `/metrics`, docs collector, label selectors |
| Exporter process khởi động rồi thoát | Secret mount/flag sai, file quyền đọc lỗi? | Xem logs đã redacted, đường dẫn trong container, UID/GID |
| `permission denied` | OS permission hay DB ACL? | Phân biệt lỗi đọc file với lỗi SQL/ACL, sửa đúng cấp |
| PostgreSQL `password authentication failed` | User/password hoặc secret rotation sai? | Cập nhật password role và file secret đồng bộ; không log plaintext |
| PostgreSQL `no pg_hba.conf entry` | Địa chỉ nguồn/phương thức xác thực chưa được cho phép? | Review `pg_hba.conf` và network trong phạm vi hẹp |
| `x509` / hostname mismatch | CA, server certificate hoặc tên đích không khớp? | Cấp CA/đúng hostname, không tắt TLS verify trong production |
| RabbitMQ metrics mất sau upgrade | Plugin/endpoint hay cấu hình scrape đổi? | Kiểm tra `rabbitmq_prometheus`, cổng `15692`, plugin/versions |
| Redis exporter mất một số metrics | ACL thiếu commands hoặc collector bị tắt? | Review exact Redis ACL/flags, không cấp `+@all` bừa bãi |
| Kafka lag metrics tăng series | Topic/partition/group labels có tăng mạnh? | Tối ưu collector/retention, recording rule, scope ACLs |
| Grafana `No data` | Prometheus có raw metric không? | Kiểm tra `up`, exporter-specific health, labels, time range, data source |
| TSDB RAM/CPU tăng | Samples/labels/cardinality tăng sau thêm exporter? | Xem `prometheus_tsdb_head_series`, `scrape_samples_scraped`, collectors |
| Alert không firing dù DB hỏng | Target biến mất hoặc rules không được đánh giá? | Kiểm tra `pg_up`, `up`, /rules, expected targets và external monitoring |

### 10.1. Runbook 7 bước

1. **Prometheus alive/ready?** Kiểm tra `/-/healthy`, `/-/ready` và `/targets`.
2. **Exporter có trong target list?** Nếu không, kiểm tra discovery và relabeling.
3. **HTTP scrape thành công?** Chạy `up{job="postgres-exporter"}`; xem `lastError`.
4. **Exporter kết nối nguồn?** Chạy `pg_up` (hoặc health metric tương ứng của exporter); xem logs đã loại bỏ secrets.
5. **Quyền và secret?** Kiểm tra user, database/ACL, secret mount, network, TLS, rotation; không tăng quyền theo cảm tính.
6. **Metric nào bị thiếu?** Truy vấn raw metric, kiểm tra exporter collector, phiên bản và `metric_relabel_configs`.
7. **Dashboard/rules?** Kiểm tra PromQL, group-by, Grafana data source, recording/alerting rules, khoảng thời gian và số series.

Điều tra theo **chặng đầu tiên thất bại**, không sửa Grafana trước khi biết exporter có dữ liệu. Không dùng `GRANT ALL`, tắt TLS verify hoặc in password để xử lý lỗi nhanh.

## 11. Rotation, backup, audit và giới hạn truy cập

### 11.1. Quy trình xoay vòng credentials

1. Lập danh sách exporters, DB/broker identities, mounts, secret owners, endpoints và phụ thuộc.
2. Tạo credential mới cho **tài khoản riêng**; nếu nền tảng hỗ trợ, có giai đoạn chấp nhận credential cũ/mới đồng thời.
3. Cập nhật secret store và các mounts; xác minh exporter process thực sự dùng secret mới (reload/restart theo exporter version).
4. Kiểm tra exporter-specific health và `up` sau ít nhất một vài vòng scrape.
5. Thu hồi credential cũ, xác minh audit và không còn client dùng secret cũ.
6. Kiểm tra alerts/dashboards, số lượng failures và ghi lại thời điểm rotation.

Một tệp secret trên đĩa đã thay **không có nghĩa** process đã sử dụng nội dung mới. Nếu exporter đọc secret chỉ khi khởi động, cần restart có kiểm soát.

### 11.2. Không đưa dữ liệu nhạy cảm vào telemetry

Tài khoản monitoring vẫn có thể thấy các thông tin nhạy cảm: ví dụ SQL statements, database names gắn khách hàng, consumer group names, Redis key patterns hoặc RabbitMQ queue names. Không copy nguyên dữ liệu này vào Prometheus labels/HELP, exemplar hay alert annotations.

Nếu phải thu thập một dimension cụ thể, kiểm tra cardinality và phân quyền người có thể query Prometheus, Grafana, remote write hoặc backup. Prometheus TSDB lưu cả **tên metric + labels**, vì vậy không thể coi một label đã biến mất khỏi legend Grafana là dữ liệu đã được xóa.

## 12. Bài tập và câu hỏi tự kiểm tra

**Bài tập 1 — Kiến trúc.** Vẽ hai luồng: PostgreSQL exporter → PostgreSQL và Prometheus → exporter. Mỗi luồng dùng loại identity nào? Secret của luồng nào không nên chia sẻ cho luồng kia?

**Bài tập 2 — Role riêng.** Trong PostgreSQL test, tạo `prometheus_exporter`, chỉ cấp quyền giám sát đã được phê duyệt, xác minh `rolsuper=false` và thử đọc các thống kê cần thiết. Ghi lại collectors nào thực sự yêu cầu `pg_monitor` rộng hơn `pg_read_all_stats`.

**Bài tập 3 — Failure isolation.** Prometheus báo `up{job="postgres-exporter"}=1` nhưng `pg_up=0`. Nêu ít nhất năm nguyên nhân có thể có và vị trí cần kiểm tra.

**Bài tập 4 — Network.** Tại sao không nên publish `postgres:5432` hoặc `postgres-exporter:9187` lên tất cả network interfaces của host chỉ để Grafana hiển thị metrics?

**Bài tập 5 — Password file.** Giải thích vì sao password-file của postgres_exporter trong bài lab là file plaintext được mount, còn password-file của Redis exporter có thể yêu cầu định dạng JSON mapping.

**Bài tập 6 — Redis ACL.** Phân nhóm các quyền Redis exporter cần để đo memory/connections, những lệnh đặc biệt không nên cấp mặc định, và những metrics key-level có nguy cơ rò rỉ thông tin.

**Bài tập 7 — RabbitMQ.** RabbitMQ có `rabbitmq_prometheus` rồi; vì sao vẫn cần network policy/controls cho port 15692? Per-queue metrics có thể gây vấn đề gì?

**Bài tập 8 — Kafka.** Một exporter tạo metric theo 12 brokers × 100 topics × 20 partitions. Tính số series lý thuyết và số samples/phút ở chu kỳ 15 giây khi mọi tổ hợp hiện diện.

**Bài tập 9 — PromQL.** Vì sao phải dùng `rate(pg_stat_database_xact_commit[5m])` để đo commits/giây mà không dùng `rate(pg_stat_database_numbackends[5m])`?

**Bài tập 10 — Security review.** Hãy đề xuất một checklist về user/role, transport TLS, ACL/network, secret rotation, exporter collectors và labels.

**Bài tập 11 — Alert.** Viết hai biểu thức alert riêng cho exporter HTTP DOWN và exporter không kết nối database. Tại sao một alert không thể thay thế cho cả hai?

**Bài tập 12 — Giới hạn của Prometheus.** Nếu target exporter bị xóa khỏi service discovery hoặc Prometheus dừng hoàn toàn, tại sao chỉ dùng `up == 0` có thể bỏ sót tình huống mất giám sát?

**Gợi ý đối chiếu:** (1) Hai kết nối và hai identity độc lập. (2) Tài khoản monitoring không được tự động có DML/DDL/superuser; `pg_monitor` vẫn là tập quyền khá rộng. (3) Sai password, mạng, `pg_hba`, TLS, database name, role, collector. (4) Grafana đọc Prometheus, không cần kết nối DB/exporter công khai. (5) Mỗi dự án có schema credential riêng; không suy từ tên tùy chọn. (6) Allowlist commands và tránh key export/SCAN tràn lan. (7) Endpoint và labels có thể lộ topology, số series tăng. (8) `12 × 100 × 20 = 24.000` tổ hợp, `24.000 × 4 = 96.000` samples/phút. (9) Commit là Counter, connections là Gauge. (10) Phân tách identity, quyền tối thiểu, TLS, secrets và kiểm soát dữ liệu. (11) `up=0` là lỗi Prometheus→exporter, `pg_up=0` là lỗi exporter→DB. (12) Series có thể biến mất, Prometheus không còn rule evaluator khi chính nó chết.

## 13. Checklist trước khi vận hành production

- [ ] Chọn đúng exporter hoặc metrics endpoint tích hợp cho sản phẩm/phiên bản đang dùng.
- [ ] Có tài khoản/identity riêng cho exporter; không dùng user admin/superuser hoặc credentials ứng dụng.
- [ ] Quyền được review theo từng collector; không áp dụng `GRANT ALL` theo thói quen.
- [ ] Database/broker chỉ cho phép client từ exporter/địa chỉ hoặc workload identity đã được ủy quyền.
- [ ] Prometheus chỉ cần truy cập HTTP/HTTPS endpoint exporter; hai hop xác thực độc lập.
- [ ] Các secrets/token/private keys nằm trong secret store hoặc mount được bảo vệ, không trong Git/logs/metric labels/command-line args.
- [ ] Xác minh TLS CA/hostname; không tắt kiểm chứng certificate trong production.
- [ ] HTTP metrics endpoint, Prometheus API và Grafana chỉ có đối tượng được cấp quyền truy cập.
- [ ] Đã kiểm tra `up` **và** exporter-specific health như `pg_up`; biết cách phân biệt nguyên nhân.
- [ ] `scrape_interval`, timeout và collectors không tạo tải quá lớn lên database/broker.
- [ ] Đã đánh giá label cardinality/churn, dữ liệu nhạy cảm, recording/alerting rules và downstream remote write.
- [ ] Có runbook, rotation/revoke, audit, rollback và giám sát độc lập khi Prometheus gặp sự cố.

## 14. Tài liệu chính thức và nguồn dự án

- [Prometheus Community postgres_exporter](https://github.com/prometheus-community/postgres_exporter) — cách cấu hình phiên bản, datasource, collectors và quyền database.
- [PostgreSQL predefined roles](https://www.postgresql.org/docs/current/predefined-roles.html) — ý nghĩa `pg_monitor`, `pg_read_all_stats`, `pg_read_all_settings` và `pg_stat_scan_tables`.
- [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs`, TLS/auth, discovery/relabeling và remote write.
- [Redis/Valkey exporter](https://github.com/oliver006/redis_exporter) — Redis ACL, password file, TLS và các collectors.
- [RabbitMQ monitoring](https://www.rabbitmq.com/docs/monitoring) — plugin Prometheus và endpoint metrics.
- [Prometheus best practices: naming](https://prometheus.io/docs/practices/naming/) — thiết kế tên metric, labels và cardinality.

**Kết luận:** exporter là một **cầu nối quan sát**, không phải tài khoản quản trị. Một triển khai tốt phải xác định quyền đọc thống kê đúng mức ở nguồn, bảo vệ đường kết nối exporter↔database và Prometheus↔exporter riêng biệt, đồng thời quản lý secret, network, TLS, collectors và cardinality có chủ đích. Khi lỗi, kiểm tra lần lượt **target discovery → `up` → exporter-specific health → quyền/kết nối DB → raw metrics → PromQL/Grafana**, thay vì tăng quyền hoặc tắt bảo mật để có dữ liệu bằng mọi giá.
