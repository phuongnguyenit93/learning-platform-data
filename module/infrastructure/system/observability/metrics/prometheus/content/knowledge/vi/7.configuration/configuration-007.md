# Tệp xác thực, chứng chỉ và đường dẫn cấu hình phụ thuộc

## 1. Vì sao cấu hình Prometheus không chỉ có một tệp YAML?

Một cấu hình Prometheus có thể trông đơn giản khi chỉ scrape một endpoint HTTP công khai. Nhưng môi trường vận hành thật thường yêu cầu:

- Xác thực khi Prometheus **truy cập exporter** qua HTTPS.
- Xác minh CA, tên DNS và đôi khi xuất trình **chứng chỉ client** để scrape target dùng mutual TLS (mTLS).
- Bảo vệ **UI và HTTP API của chính Prometheus** bằng HTTPS và HTTP Basic Authentication.
- Đọc **rule files**, **file-based service discovery** và tệp chứa credentials phục vụ `remote_write`.
- Cấp quyền đọc các tệp ấy cho **đúng tiến trình** trong container hoặc Kubernetes mà không phát tán bí mật vào Git, logs hay dashboards.

Bài thuộc chương **Cấu hình** của module `OBSERVABILITY_METRICS_PROMETHEUS`, tập trung vào **tệp xác thực, chứng chỉ và đường dẫn cấu hình phụ thuộc**. Các quyết định này liên quan trực tiếp đến scrape, discovery/relabeling, PromQL, recording/alerting rules, TSDB và tích hợp Grafana: chỉ một tệp CA đọc không được hoặc một token hết hạn cũng có thể làm đứt luồng metrics, dẫn đến cảnh báo thiếu dữ liệu và biểu đồ trống.

Sau bài học, bạn có thể:

1. Phân biệt hướng xác thực **outbound** (Prometheus là client) với **inbound** (Prometheus là server).
2. Xác định đúng vai trò của `ca_file`, `cert_file`, `key_file`, `password_file`, `credentials_file` và `--web.config.file`.
3. Bố trí đường dẫn tuyệt đối, mount tệp và quyền truy cập thích hợp cho container/Kubernetes.
4. Hiểu cách tên DNS trong chứng chỉ, CA chain và vòng đời certificate ảnh hưởng trạng thái `UP/DOWN`.
5. Kiểm tra cấu hình, chứng chỉ và đường đi của secrets mà không in bí mật ra terminal hoặc logs.
6. Xử lý các lỗi `permission denied`, `no such file`, `x509`, `401/403`, `No data` và lỗi nạp rule/discovery.

> Phạm vi: hướng dẫn thiết kế và thực hành. Các cấu hình trong bài có đường dẫn/tên miền giả lập và placeholder. Không sao chép trực tiếp credential hoặc private key thật vào tài liệu. Khóa, mật khẩu và token phải được cấp bởi cơ chế quản lý bí mật của tổ chức.

## 2. Bản đồ các tệp và ranh giới tin cậy

~~~mermaid
flowchart LR
    C["prometheus.yml"] --> P["Prometheus"]
    P -->|"HTTPS scrape / Basic, Bearer, mTLS"| E["Exporter / Application"]
    P -->|"HTTPS remote_write"| RW["Remote metrics backend"]
    G["Grafana / API client"] -->|"HTTPS + auth"| W["Prometheus web server"]
    W --> P
    SC["CA, client cert/key, token/password files"] -.->|"Được tiến trình Prometheus đọc"| P
    WC["web.yml + server cert/key"] -.->|"Cấu hình HTTPS và Basic Auth inbound"| W
    RF["rules/*.yml"] -->|"Recording / alerting"| P
    FD["discovery/*.json"] -->|"Targets động"| P
    P --> TS[("TSDB: samples, labels, WAL/blocks")]
    P -->|"Firing alerts"| AM["Alertmanager"]
~~~

**Hai hướng kết nối quan trọng:**

| Hướng | Prometheus đóng vai gì? | Bảo mật được cấu hình tại đâu? |
| --- | --- | --- |
| Prometheus → HTTPS exporter | **Client** gọi `/metrics` | Trong `scrape_configs`: `scheme`, `tls_config`, `basic_auth` hoặc `authorization` |
| Prometheus → remote write endpoint | **Client** gửi samples | Trong `remote_write`: authentication, `tls_config` và các lựa chọn gửi tương ứng |
| Browser/Grafana → Prometheus UI/API | **Server** nhận HTTP request | Cờ `--web.config.file` trỏ tới tệp web config (HTTPS server và Basic Auth), hoặc hạ tầng reverse proxy |
| Prometheus → Alertmanager | **Client** gửi alerts | Trong `alerting.alertmanagers`, các tùy chọn auth/TLS phù hợp |
| Prometheus → rule/discovery files | **Tiến trình đọc tệp local** | `rule_files` và `file_sd_configs.files`, cùng filesystem mounts/permissions |

Trong ngữ cảnh này, **CA certificate** là chứng chỉ/trust chain dùng để xác minh đối tác; **server certificate + private key** được web server sử dụng để chứng minh danh tính; **client certificate + private key** dùng khi phía exporter yêu cầu mTLS. Một tệp có phần mở rộng `.pem` không tự nói rõ vai trò: cần kiểm tra nội dung, quyền sở hữu và cặp khóa tương ứng.

### 2.1. Tệp nào nên được coi là bí mật?

| Tệp | Ví dụ | Mức độ nhạy cảm |
| --- | --- | --- |
| CA certificate | `ca.crt` | Thường không phải bí mật, nhưng vẫn cần kiểm soát nguồn tin cậy và tính toàn vẹn |
| Server/client certificate (public portion) | `server.crt`, `client.crt` | Thường có thể công bố cho bên liên quan; chứa tên miền và thông tin tổ chức |
| **Private key** | `server.key`, `client.key` | **Bí mật nghiêm ngặt**; không đưa vào Git/log/ảnh màn hình |
| Scrape password / bearer token | `scrape-password.txt`, `remote-write-token` | **Bí mật**, có thể cấp quyền truy cập hoặc gửi dữ liệu |
| Bcrypt password hash cho web Basic Auth | Trường `basic_auth_users` trong `web.yml` | Không phải mật khẩu plaintext, nhưng vẫn là tài liệu xác thực cần kiểm soát truy cập và lưu vết thay đổi |
| Cấu hình scrape/rules/discovery | `prometheus.yml`, `alerts.yml`, `targets.json` | Có thể tiết lộ endpoints, topology và labels; không nhúng bí mật vào đây |

TLS không thay thế phân quyền. Ví dụ một endpoint metrics có HTTPS hợp lệ nhưng **không yêu cầu xác thực** vẫn có thể công khai thông tin topology cho bất kỳ client nào được phép kết nối.

## 3. Bố trí thư mục và các đường dẫn phụ thuộc

Một sơ đồ thư mục tham khảo **ở bên trong container Prometheus**:

~~~text
/etc/prometheus/
├── prometheus.yml
├── web.yml
├── rules/
│   ├── recording.yml
│   └── alerts.yml
├── discovery/
│   └── checkout-targets.json
├── pki/
│   ├── ca.crt
│   ├── client.crt
│   ├── client.key
│   ├── server.crt
│   └── server.key
└── secrets/
    ├── scrape-password.txt
    └── remote-write-token
~~~

Đây là **cấu trúc minh họa**, không phải danh sách các tệp Prometheus tự tạo. Trong thực tế, phần lớn các tệp `pki` và `secrets` được mount qua hệ thống quản lý secret, chứ không nên nằm chung Git repository với các tệp cấu hình có thể commit.

### 3.1. Đường dẫn “đúng” là đường dẫn mà tiến trình thật sự nhìn thấy

Giả sử người vận hành có tệp trên máy host:

~~~text
./secrets/scrape-password.txt
~~~

Và container mount thành:

~~~text
/etc/prometheus/secrets/scrape-password.txt
~~~

Trong cấu hình Prometheus **phải tham chiếu đường dẫn trong container**:

~~~yaml
basic_auth:
  username: "metrics_reader"
  password_file: /etc/prometheus/secrets/scrape-password.txt
~~~

Không dùng đường dẫn host `./secrets/...` nếu process chạy trong container và thư mục ấy không được mount tại đúng vị trí. Cùng nguyên tắc áp dụng cho Kubernetes: `mountPath` trong Pod là vị trí Prometheus đọc, không phải đường dẫn trên máy của người điều khiển cluster.

**Khuyến nghị:** dùng **đường dẫn tuyệt đối** cho những file path quan trọng như `rule_files`, `file_sd_configs.files`, TLS certificates và password/token files. Khi sử dụng đường dẫn tương đối, cần kiểm tra chính xác quy tắc phân giải theo **tùy chọn cấu hình, tiến trình và môi trường triển khai đang dùng**; đừng giả định tất cả tệp đều được phân giải từ thư mục chứa `prometheus.yml`.

### 3.2. Tệp “phụ thuộc” không chỉ là secret

Trong `prometheus.yml` có thể có các tham chiếu:

~~~yaml
rule_files:
  - /etc/prometheus/rules/recording.yml
  - /etc/prometheus/rules/alerts.yml

scrape_configs:
  - job_name: checkout
    file_sd_configs:
      - files:
          - /etc/prometheus/discovery/checkout-targets.json
        refresh_interval: 1m
~~~

Nếu `alerts.yml` không tồn tại, bị sai YAML hoặc không đọc được, việc nạp cấu hình/rules có thể thất bại. Nếu `checkout-targets.json` không tồn tại, sai định dạng hoặc rỗng, job có thể **không có target hợp lệ**. Cần phân biệt lỗi **nạp cấu hình** với lỗi **scrape HTTP** sau khi danh sách target đã được tạo.

Ví dụ định dạng file-based discovery JSON:

~~~json
[
  {
    "targets": ["checkout-exporter.internal.example:9443"],
    "labels": {
      "service": "checkout",
      "environment": "staging"
    }
  }
]
~~~

Đây là file chứa danh sách **targets và labels**, không phải nơi cất password/token. Thông tin nhạy cảm và nhãn định danh khách hàng cũng không nên được đặt ở đây.

## 4. Prometheus làm client: xác thực khi scrape qua HTTPS

Một exporter nội bộ có thể yêu cầu HTTPS và HTTP Basic Authentication. Cấu hình mẫu:

~~~yaml
scrape_configs:
  - job_name: "checkout-secure"
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - "checkout-exporter.internal.example:9443"
        labels:
          service: checkout
          environment: staging

    basic_auth:
      username: metrics_reader
      password_file: /etc/prometheus/secrets/scrape-password.txt

    tls_config:
      ca_file: /etc/prometheus/pki/ca.crt
      server_name: checkout-exporter.internal.example
      insecure_skip_verify: false
~~~

**Luồng kiểm tra:** Prometheus đọc password file tại máy/container đang chạy; gửi request HTTPS tới exporter; xác minh certificate chain bằng `ca.crt` và tên máy chủ trong chứng chỉ; thêm HTTP Basic Auth header; nếu endpoint đồng ý, nhận payload `/metrics`.

| Trường | Vai trò | Lỗi thường gặp |
| --- | --- | --- |
| `scheme: https` | Sử dụng TLS khi gọi exporter | Nhầm HTTP/HTTPS khiến kết nối thất bại |
| `metrics_path` | Đường dẫn HTTP chứa metrics | `404` hoặc không phải exposition endpoint |
| `basic_auth.username` | Tên user exporter chấp nhận | Sai tên user → `401` |
| `basic_auth.password_file` | Đọc mật khẩu từ tệp, tránh đặt plaintext trực tiếp trong YAML | File không mount/không đọc được; password bị xoay vòng |
| `tls_config.ca_file` | CA/trust anchor dùng để kiểm chứng server certificate | Không tin cậy CA → lỗi `x509` |
| `tls_config.server_name` | Tên máy chủ kỳ vọng khi xác minh TLS/SNI | Không khớp DNS SAN của certificate |
| `insecure_skip_verify: false` | Không bỏ qua kiểm chứng TLS | Dùng `true` để “sửa nhanh” tạo rủi ro MITM |

**Lưu ý:** `password_file` chứa **mật khẩu client đọc được ở dạng văn bản**, do đó là một secret. Nó **không** phải tệp bcrypt hash dùng trong `basic_auth_users` phía web server. Hai vị trí có vai trò hoàn toàn khác nhau.

### 4.1. HTTP Bearer token và `credentials_file`

Nếu exporter dùng header `Authorization: Bearer ...`, cấu hình có thể như sau:

~~~yaml
scrape_configs:
  - job_name: "checkout-bearer"
    scheme: https
    static_configs:
      - targets: ["checkout-exporter.internal.example:9443"]
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/scrape-bearer-token
    tls_config:
      ca_file: /etc/prometheus/pki/ca.crt
      server_name: checkout-exporter.internal.example
~~~

`credentials_file` chứa token để Prometheus đọc. Không cấu hình **đồng thời nhiều cách sinh Authorization header** trong cùng một job nếu chúng xung đột, chẳng hạn `basic_auth` và `authorization`. Chọn đúng cơ chế target yêu cầu và xác minh hành vi trên phiên bản Prometheus triển khai.

Một số exporter có thể yêu cầu OAuth 2.0 hoặc cơ chế khác. Khi ấy cần dùng khối cấu hình tương ứng và xử lý bí mật client secret/CA đúng vị trí; không mặc định mọi endpoint HTTPS đều dùng Bearer token.

### 4.2. mTLS: exporter yêu cầu Prometheus xuất trình chứng chỉ client

Với mTLS, **hai bên xác minh danh tính của nhau**. Prometheus vẫn phải xác minh chứng chỉ server exporter; ngoài ra exporter yêu cầu Prometheus xuất trình một chứng chỉ client được CA chấp nhận.

~~~yaml
scrape_configs:
  - job_name: "checkout-mtls"
    scheme: https
    static_configs:
      - targets: ["checkout-exporter.internal.example:9443"]

    tls_config:
      ca_file: /etc/prometheus/pki/exporter-ca.crt
      cert_file: /etc/prometheus/pki/client.crt
      key_file: /etc/prometheus/pki/client.key
      server_name: checkout-exporter.internal.example
      insecure_skip_verify: false
~~~

- `ca_file`: xác minh **server certificate** của exporter.
- `cert_file` và `key_file`: chứng chỉ và private key để **Prometheus chứng minh danh tính client** với exporter.
- `server_name`: tên kỳ vọng trong DNS SAN của certificate phía exporter.

Không đảo vai trò giữa `server.crt`/`server.key` với `client.crt`/`client.key`. Private key phải khớp public key trong certificate của chính nó, và certificate client phải đáp ứng chính sách của exporter (ví dụ client authentication).

Nếu tên trong `targets` là IP hoặc alias không nằm trong DNS SAN, TLS verification có thể thất bại. Có thể dùng `server_name` phù hợp với chứng chỉ được cấp, nhưng chỉ khi đó thật sự là danh tính hợp lệ của dịch vụ đích; **không** giải quyết bằng cách vô hiệu hóa xác minh TLS.

### 4.3. Tự scrape Prometheus khi web server bật HTTPS

Trong lab HTTP đơn giản, Prometheus có thể tự scrape `http://localhost:9090/metrics`. **Sau khi bật HTTPS/Basic Auth trên web listener Prometheus**, target tự scrape cũng phải theo cùng yêu cầu bảo mật, nếu không `up{job="prometheus"}` có thể chuyển từ `1` sang `0`.

Ví dụ chỉ minh họa mối liên hệ, giả sử certificate server chứa DNS SAN `prometheus.internal.example`:

~~~yaml
scrape_configs:
  - job_name: "prometheus"
    scheme: https
    static_configs:
      - targets: ["localhost:9090"]
    basic_auth:
      username: monitoring
      password_file: /etc/prometheus/secrets/web-client-password.txt
    tls_config:
      ca_file: /etc/prometheus/pki/web-ca.crt
      server_name: prometheus.internal.example
      insecure_skip_verify: false
~~~

`localhost:9090` là địa chỉ kết nối từ chính tiến trình, còn `server_name` là danh tính TLS kỳ vọng. Hai giá trị có thể khác nhau có chủ đích, nhưng certificate phải hợp lệ và web server thực sự yêu cầu cơ chế xác thực đó. Không đặt `server_name` tùy ý để vượt qua cảnh báo TLS.

## 5. Prometheus làm server: HTTPS và Basic Auth cho UI/API

Các trường `tls_config` trong một `scrape_configs` **không** tự bật HTTPS cho giao diện Prometheus. Để bảo vệ HTTP listener của chính Prometheus, có thể cấu hình **web config** và truyền đường dẫn qua cờ khởi động:

~~~text
--web.config.file=/etc/prometheus/web.yml
~~~

Ví dụ `web.yml`:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/pki/server.crt
  key_file: /etc/prometheus/pki/server.key

basic_auth_users:
  monitoring: "REPLACE_WITH_VALID_BCRYPT_PASSWORD_HASH"
~~~

**Placeholder không dùng được để xác thực thật.** Hãy thay bằng chuỗi bcrypt hash hợp lệ từ một công cụ được tổ chức chấp nhận; **không** ghi mật khẩu plaintext vào `web.yml`. Ví dụ trên kích hoạt TLS và Basic Auth trực tiếp trên Prometheus web server. Với TLS client authentication, web config có thể cần thiết lập CA của client và chính sách xác minh phù hợp, tùy yêu cầu.

Phân biệt hướng credential:

| Kết nối | Server dùng gì? | Client dùng gì? |
| --- | --- | --- |
| Browser/Grafana → Prometheus | `server.crt` + `server.key`, `basic_auth_users` | Tin cậy CA của web server, gửi user/password hợp lệ |
| Prometheus → exporter HTTPS | Exporter có server certificate/key riêng | `ca_file` để xác minh exporter, `basic_auth.password_file` hoặc Bearer token nếu cần |
| Prometheus → mTLS exporter | Exporter xác minh client certificate | Prometheus dùng `client.crt` + `client.key`, đồng thời xác minh exporter |

### 5.1. Ví dụ khởi động web server

Khi chạy Prometheus trực tiếp:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web.yml \
  --storage.tsdb.path=/prometheus
~~~

Trong Compose/Kubernetes, truyền ba argument tương ứng tới container process. Cần mount `prometheus.yml`, `web.yml` và bộ certificate/key vào đúng vị trí trong **cùng container Prometheus**. Ví dụ nếu đã bind `web.yml` vào `/etc/prometheus/web.yml` nhưng command không có `--web.config.file`, web config sẽ không tự được dùng chỉ vì tệp tồn tại.

### 5.2. Tạo bcrypt hash mà không lộ mật khẩu

Có thể dùng một công cụ hỗ trợ bcrypt (chẳng hạn `htpasswd` ở chế độ tương tác) để tạo hash; ví dụ cú pháp trên môi trường đã cài `htpasswd`:

~~~bash
# Công cụ yêu cầu nhập mật khẩu tương tác thay vì viết mật khẩu vào câu lệnh.
htpasswd -nBC 12 monitoring
~~~

Lệnh có thể in một dòng `monitoring:<bcrypt-hash>`. Chỉ sao chép **phần hash** vào `basic_auth_users.monitoring`; không lưu plaintext, không đưa kết quả vào hệ thống ticket/chat công khai. Hãy kiểm tra khả năng tương thích format bcrypt của công cụ bạn dùng với Prometheus web config đang triển khai.

### 5.3. Reverse proxy cũng là một ranh giới bảo mật

Thay vì bật TLS trực tiếp trong Prometheus, nhiều tổ chức triển khai một reverse proxy hoặc ingress làm TLS termination và xác thực ở biên mạng. Khi đó phải xác định rõ:

1. Client/Grafana kết nối đến **proxy** bằng HTTPS, không đi thẳng vào một cổng Prometheus bị công khai.
2. Proxy có xác thực, kiểm soát quyền, logging an toàn và hạn chế routes/API cần thiết.
3. Kết nối **proxy → Prometheus** vẫn phải được bảo vệ phù hợp với mô hình mạng.
4. Nếu cấu hình cả auth trên proxy và auth trực tiếp trên Prometheus, client/proxy cần đáp ứng cả hai lớp hoặc ủy quyền đúng cách; tránh lỗi `401` do thiết kế chưa thống nhất.

Đừng mặc định Grafana có thể dùng `http://localhost:9090` khi Prometheus ở container khác. URL data source và CA/auth phải được cấu hình từ **môi trường thực hiện truy vấn**, thường là Grafana server.

## 6. Quyền đọc và triển khai an toàn trong container/Kubernetes

### 6.1. Chỉ cấp quyền tối thiểu

Nguyên tắc:

- Các private keys và secret files chỉ cho phép **tài khoản chạy Prometheus** (hoặc nhóm được ủy quyền) đọc.
- Không dùng `chmod 777`, không đặt `0644` cho private key hoặc token trong một môi trường nhiều người dùng nếu file có thể bị người không liên quan đọc.
- Nếu sử dụng `0400`, bảo đảm **UID của tiến trình chạy Prometheus** chính là owner có quyền đọc. Chỉ đặt `0400` cho file do root sở hữu rồi chạy Prometheus bằng user không phải root có thể gây `permission denied`.
- Mount files **read-only** khi không cần tiến trình sửa chúng; quản lý phiên bản/cập nhật từ hệ thống cấp secrets.
- Không đưa private keys, tokens, passwords vào repository, Docker image layers, arguments dòng lệnh, nhãn metric, tài liệu hoặc dashboard.

Một checklist filesystem ở môi trường Linux:

~~~bash
# Chỉ kiểm tra metadata, không in nội dung secret.
ls -l /etc/prometheus/prometheus.yml
ls -l /etc/prometheus/web.yml
ls -l /etc/prometheus/pki/
ls -l /etc/prometheus/secrets/

# Kiểm tra tên tài khoản chạy tiến trình, theo công cụ hệ điều hành có sẵn.
id
~~~

`id` trong shell tương tác **chỉ** cho biết UID hiện tại của shell đó. Để kết luận Prometheus có quyền đọc, phải xác nhận **UID/GID thực tế của process Prometheus** và quyền trên từng thư mục cha/file. Quyền traverse (`x`) trên các thư mục cha cũng cần đúng.

### 6.2. Docker Compose: host path và container path là hai khái niệm

Ví dụ rút gọn minh họa cách mount:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --web.config.file=/etc/prometheus/web.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./web.yml:/etc/prometheus/web.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - ./discovery:/etc/prometheus/discovery:ro
      - ./pki:/etc/prometheus/pki:ro
      - ./secrets:/etc/prometheus/secrets:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus-data:
~~~

Chỉ dành cho **lab cục bộ**. Nếu bật HTTPS/Basic Auth như `web.yml` bên trên, URL truy cập phải dùng `https://...`, có certificate phù hợp, và client phải xác thực. Các thư mục `./pki`, `./secrets` ở host chỉ là ví dụ; production cần provision secrets bằng cơ chế bảo mật phù hợp, không commit cùng project.

`:ro` làm mount chỉ đọc từ phía container, **không thay thế quyền file** và không ngăn người có quyền trên host đọc dữ liệu. Ngoài ra, không nên áp dụng `read_only: true` cho toàn bộ container mà quên cấp nơi ghi TSDB/WAL: Prometheus cần storage có quyền ghi.

### 6.3. Kubernetes: tách ConfigMap và Secret theo nội dung

Trong Kubernetes:

- **ConfigMap** có thể chứa cấu hình không bí mật: `prometheus.yml`, rules và file discovery phù hợp.
- **Secret** (hoặc tích hợp secret manager) chứa token, password, private keys và chứng chỉ cần bảo vệ.
- Các volumes được mount tại những `mountPath` được ghi trong config Prometheus.
- `defaultMode`, `fsGroup`, `runAsUser`, và các chính sách bảo mật phù hợp ảnh hưởng việc tiến trình có thể đọc tệp hay không.
- Một Secret được cập nhật trong Kubernetes không có nghĩa mọi client trong hệ thống **ngay lập tức** dùng credential mới. Phải xác minh cách cập nhật volume và cơ chế reload của thành phần đang dùng.

Không lưu Secret manifest chứa dữ liệu được base64-encode vào Git rồi coi là mã hóa. Base64 chỉ là biểu diễn dữ liệu; nó **không** bảo vệ nội dung.

## 7. Chứng chỉ TLS: xác minh đúng CA, đúng tên và đúng thời hạn

### 7.1. Cơ chế xác minh

Khi Prometheus scrape target HTTPS, client cần:

1. Kết nối đến địa chỉ target và thực hiện TLS handshake.
2. Kiểm tra server certificate do chuỗi CA được tin cậy cấp, theo cấu hình trust.
3. Xác minh tên DNS/IP của dịch vụ (thường dựa trên SAN của certificate) khớp tên kỳ vọng.
4. Xác minh thời hạn và các ràng buộc khác; nếu endpoint yêu cầu mTLS, xuất trình certificate client và private key thích hợp.
5. Chỉ sau khi TLS thành công mới hoàn tất HTTP request, xác thực ứng dụng và nhận `/metrics`.

Một target có thể **healthy ở ứng dụng** nhưng Prometheus báo `DOWN` vì lỗi certificate. Vì vậy lỗi `x509` trong `lastError` không nên được “sửa” bằng cách bỏ kiểm tra TLS.

### 7.2. Lệnh kiểm tra certificate an toàn

Trong môi trường lab đã có OpenSSL:

~~~bash
# Chỉ đọc metadata công khai của certificate.
openssl x509 -in /etc/prometheus/pki/ca.crt -noout -subject -issuer -dates
openssl x509 -in /etc/prometheus/pki/server.crt -noout -subject -issuer -dates -ext subjectAltName

# Kiểm tra certificate bằng CA tin cậy.
openssl verify -CAfile /etc/prometheus/pki/ca.crt /etc/prometheus/pki/server.crt

# Kiểm tra endpoint TLS từ môi trường có thể kết nối tới host/port.
openssl s_client \
  -connect checkout-exporter.internal.example:9443 \
  -servername checkout-exporter.internal.example \
  -CAfile /etc/prometheus/pki/ca.crt
~~~

Các lệnh trên là **minh họa đường dẫn và tên miền**. Kết quả `openssl verify` trên một file chỉ là một lớp kiểm tra certificate, không thay thế kiểm chứng TLS handshake, hostname của endpoint và client authentication đang yêu cầu. Nếu muốn kiểm tra mTLS, dùng cặp cert/key của client trong **môi trường có quyền** và không in nội dung khóa.

### 7.3. Bảng triệu chứng TLS

| Triệu chứng | Khả năng thường gặp | Hướng xử lý |
| --- | --- | --- |
| `x509: certificate signed by unknown authority` | Thiếu CA, dùng sai CA hoặc chain không đầy đủ | Cấp đúng CA chain, kiểm tra `ca_file` và certificate từ target |
| `x509: certificate is valid for ..., not ...` | DNS SAN không khớp target/server name | Dùng tên hợp lệ/cấp lại certificate, kiểm tra `server_name` |
| `certificate has expired` | Certificate quá hạn | Cấp/triển khai certificate mới theo quy trình rotation |
| `tls: bad certificate` hoặc handshake thất bại | Sai cặp cert/key, client auth bị từ chối hoặc trust policy sai | Kiểm tra hai phía mTLS và quyền đọc key |
| `permission denied` khi mở key | UID/GID và permissions/mount sai | Sửa owner/permission và xác minh process chạy thật |
| Kết nối TLS thành công nhưng HTTP `401` | Credential thiếu hoặc sai | Kiểm tra Basic/Bearer token, không debug bằng cách log secret |
| HTTP `403` | Có xác thực nhưng không đủ quyền hoặc chính sách từ chối | Xem policy phía exporter/proxy và quyền tài khoản |
| `connection refused` / timeout | Endpoint/port/firewall/network không thông | Kiểm tra DNS, service, network trước khi đổ lỗi TLS |

### 7.4. Rotation: thay secret và certificate không gián đoạn giám sát

Quy trình khuyến nghị:

1. Lập danh sách các endpoints, certificate owners, hạn hết hiệu lực, CA trust và các client cần thay.
2. Cấp credential/certificate mới có danh tính đúng; tránh ghi secret vào log hoặc commit.
3. Sắp xếp khoảng **overlap** khi hệ thống hỗ trợ, để client/server cùng chấp nhận cũ và mới trong thời gian chuyển tiếp.
4. Cập nhật nguồn cấp secret và bảo đảm mount thực tế trên container/Pod đã thấy nội dung mới.
5. Áp dụng cơ chế reload/restart phù hợp với **từng loại tệp và phiên bản** Prometheus/exporter; không mặc định mọi secret file được đọc lại tự động khi thay nội dung.
6. Kiểm tra `/-/ready`, `/targets`, `up`, `lastError` và truy vấn mẫu trước khi thu hồi hoàn toàn credential cũ.
7. Hoàn tất revoke/rotation, giám sát lỗi `401`, `x509` và mất samples.

Điểm quan trọng: **chứng chỉ tồn tại trên đĩa** chưa chứng minh tiến trình đang dùng nó; **đã thay file** chưa chứng minh kết nối mới thành công. Cần xác minh bằng handshake, trạng thái scrape và kết quả truy vấn.

## 8. Kiểm tra cấu hình và đường dẫn phụ thuộc

### 8.1. Kiểm tra cú pháp trước khi áp dụng

Prometheus cung cấp `promtool` để kiểm tra cấu hình chính và rule files.

~~~bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/alerts.yml
promtool check rules /etc/prometheus/rules/recording.yml
~~~

Những lệnh này chỉ chạy trong **môi trường có Prometheus/promtool và các file path tương ứng**. Nếu dùng Docker:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

**Giới hạn:** việc cú pháp hợp lệ không chứng minh exporter có thể kết nối, certificate được tin cậy, token còn hiệu lực hoặc Grafana có quyền truy cập. Các tệp phụ thuộc phải **có thật và đọc được trong môi trường mà lệnh kiểm tra đang chạy**. Với config có đường dẫn tương đối, khác biệt working directory có thể làm kết quả kiểm tra không khớp runtime.

Không in `cat` toàn bộ tệp password/token/private key để debug. Với rule file, tránh chèn thông tin nhạy cảm vào annotations; các thông điệp alert có thể rời hệ thống qua nhiều receivers.

### 8.2. Kiểm tra process thực tế thấy đường dẫn gì

Trong một container lab, chỉ kiểm tra sự tồn tại và metadata file:

~~~bash
docker compose exec prometheus \
  ls -l /etc/prometheus/prometheus.yml
docker compose exec prometheus \
  ls -l /etc/prometheus/pki/
docker compose exec prometheus \
  ls -l /etc/prometheus/secrets/
~~~

**Không nhất thiết** mọi image đều cung cấp shell hoặc `ls`. Nếu công cụ không có, sử dụng cơ chế kiểm tra mount/permission do nền tảng cung cấp và logs của Prometheus; không thay image production chỉ để chạy tiện ích debug. Quan trọng là xác minh **đúng container, UID, filesystem path và quyền đọc**.

### 8.3. Kiểm tra truy vấn/target sau thay đổi

Khi cấu hình đã áp dụng thành công, mở:

~~~text
https://prometheus.internal.example/targets
~~~

Hoặc dùng HTTP API qua địa chỉ/TLS/auth phù hợp. Nếu chạy trong lab không bật TLS cho server Prometheus, có thể truy cập `http://127.0.0.1:9090/targets`. Không giả định URL HTTPS ở trên sử dụng được trước khi provision DNS, cert và quyền truy cập.

PromQL giúp chứng minh metrics được ingest:

~~~promql
# Target secure đang scrape thành công hay không.
up{job="checkout-secure"}

# Thời điểm (Unix seconds) của sample up mới nhất được chọn.
timestamp(up{job="checkout-secure"})

# Có samples trong 5 phút gần đây hay không.
count_over_time(up{job="checkout-secure"}[5m])

# Dấu hiệu scrape mất thời gian bất thường.
scrape_duration_seconds{job="checkout-secure"}

# Số samples target đã đưa ra ở lần scrape.
scrape_samples_scraped{job="checkout-secure"}
~~~

Với target còn được theo dõi:

- `up = 1` nghĩa là lần scrape thành công.
- `up = 0` nghĩa là lần scrape thất bại; xem Targets `lastError` để xác định nguyên nhân.
- **Không có series `up`** có thể nghĩa là job chưa được nạp, target bị discovery/relabeling loại bỏ hoặc selector labels không khớp.

Một phiên `up = 1` không khẳng định thông tin nhạy cảm trong labels đã an toàn hay dashboard tính đúng SLI. Sau khi xác minh đường kết nối, cần review schema metric, relabeling, recording/alerting rules và quyền data source.

## 9. Lab hướng dẫn kiểm chứng ba lớp bảo mật

Lab này là **quy trình kiểm tra có điều kiện**; không cần cài thêm dịch vụ ngoài phạm vi bài nếu môi trường học đã có exporter HTTPS và Prometheus. Không tạo private key dùng thật bằng cách sao chép từ tài liệu.

### Bước A — Self-scrape HTTP và file phụ thuộc không nhạy cảm

Ban đầu, chỉ dùng một job tự scrape chính Prometheus để xác minh installation và TSDB:

~~~yaml
global:
  scrape_interval: 15s

rule_files:
  - /etc/prometheus/rules/alerts.yml

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["localhost:9090"]
~~~

Rule file ví dụ:

~~~yaml
groups:
  - name: prometheus-selfcheck
    rules:
      - alert: PrometheusSelfScrapeFailed
        expr: up{job="prometheus"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus self-scrape không thành công"
~~~

Đây chỉ là cảnh báo khi server vẫn có thể đánh giá rule; **một Prometheus chết hoàn toàn không thể tự gửi alert về chính sự cố đó**. Production cần thêm external monitoring/HA để kiểm tra tính sẵn sàng từ bên ngoài.

Thử lần lượt `promtool check config`, `/-/ready`, `/targets` và `up{job="prometheus"}`. Nếu rule file không tồn tại ở đường dẫn đã chỉ, hãy cấp file đó trước khi khởi động (hoặc loại bỏ `rule_files` khỏi cấu hình lab khi chưa học rules).

### Bước B — Thêm exporter HTTPS có Basic Auth

Khi có một exporter test đã được provision HTTPS và user/password riêng, thêm job `checkout-secure` như phần 4. Nhớ mount `ca.crt` và `scrape-password.txt`, kiểm tra UID của Prometheus và giữ `insecure_skip_verify: false`. Mở Targets và quan sát:

1. Target hiện trong danh sách → discovery và cấu hình job đã được nạp.
2. Target `UP` → lần scrape gần nhất thành công.
3. `up{job="checkout-secure"} == 1` có kết quả → một sample của target được truy vấn.
4. Metric ứng dụng có labels mong đợi → dữ liệu đã được ingest; không đưa token/password vào labels.

Nếu `UP` nhưng không tìm thấy metric ứng dụng, kiểm tra endpoint exposition, `metric_relabel_configs`, tên metric, labels và khoảng thời gian truy vấn.

### Bước C — Bảo vệ UI/API và kiểm tra client

Khi triển khai `web.yml` và `--web.config.file`, truy cập qua URL HTTPS có tên đúng với certificate. Kiểm tra HTTP status bằng một công cụ hỗ trợ CA trust và Basic Authentication; ví dụ:

~~~bash
# Trên máy có CA trust file và đường mạng phù hợp.
# curl -u sẽ hỏi mật khẩu tương tác nếu không cung cấp password trong đối số.
curl --cacert /path/to/web-ca.crt \
  --user monitoring \
  https://prometheus.internal.example/-/ready
~~~

**Không truyền mật khẩu/token trong URL hoặc trên dòng lệnh** (ví dụ `--user user:plaintext`) vì shell history/process inspection có thể làm lộ thông tin. Nếu vận hành qua reverse proxy/Grafana, cấu hình CA/auth tại chính client đó và xác minh không có đường HTTP không được bảo vệ bypass lớp bảo mật.

### Bước D — Thử một lỗi có kiểm soát

Trong **lab riêng**, đổi `ca_file` của job test sang một CA không tin cậy rồi nạp cấu hình theo quy trình thử nghiệm. Kỳ vọng target chuyển `DOWN` với thông báo xác minh TLS (`x509` hoặc handshake error). Khôi phục CA chính xác, áp dụng lại cấu hình và xác minh `UP`. Không thực hiện bài thử này trên production.

Nếu muốn kiểm thử lỗi đường dẫn, có thể trỏ `password_file` tới một tệp không tồn tại **chỉ trong lab**. Quan sát thông báo nạp cấu hình hoặc scrape tương ứng; khôi phục ngay. Không tạo file password rỗng rồi dùng trong hệ thống thật.

## 10. Bảng phân loại và xử lý sự cố

| Hiện tượng | Chặng nghi ngờ | Việc nên kiểm tra |
| --- | --- | --- |
| Prometheus không khởi động/nạp cấu hình | YAML, rule files, web config, filesystem | `promtool check config`, logs, đường dẫn/permissions |
| `open ...: no such file or directory` | Mount sai hoặc dùng host path trong container | So lại `mountPath` và đường dẫn Prometheus thấy |
| `permission denied` trên key/token | UID/GID/permissions | Kiểm tra owner, mode, quyền traverse thư mục cha và user của process |
| `x509: certificate signed by unknown authority` | TLS trust | Kiểm tra CA chain, `ca_file`, cert server |
| Certificate không khớp DNS | TLS hostname | SAN certificate, `server_name` và target name |
| `401 Unauthorized` | Basic/Bearer auth | Xác minh user, credential file, vòng rotation và auth server |
| `403 Forbidden` | Quyền truy cập endpoint | Kiểm tra policy exporter/proxy/backend |
| HTTPS web UI hoạt động nhưng self-scrape `DOWN` | Loopback scrape chưa chuyển sang HTTPS/auth | Sửa `scheme`, CA, password và hostname cho self-target |
| `rule_files` không tạo alert | Rule file không đọc được hoặc không được nạp | Config path, `promtool check rules`, trang Rules/Alerts |
| File SD không có targets | Discovery file/JSON/path hoặc relabeling | JSON schema, `file_sd_configs.files`, Targets/Service Discovery |
| Targets `UP` nhưng Grafana `No data` | Query, labels, thời gian, data source | Chạy query ở Prometheus trước; xem URL/auth Grafana |
| Remote write đột ngột lỗi auth | Token/cert remote backend | Xem remote write logs/metrics, quyền ghi, CA và rotation |
| Prometheus CPU/TSDB tăng mạnh | Labels/cardinality hoặc tần suất scrape | Xem `prometheus_tsdb_head_series` và schema metric, không chữa bằng cách bỏ TLS |

**Điều tra theo thứ tự:** đường dẫn có đúng và đọc được không → Prometheus có nạp cấu hình không → DNS/network có thông không → TLS chain/hostname có hợp lệ không → credential có đúng/đủ quyền không → `up` có sample không → PromQL/Grafana có lọc nhầm nhãn/thời gian không.

### 10.1. Vùng dữ liệu không nên để lộ khi debug

Không đưa vào ticket, ảnh chụp, console log hoặc tài liệu chia sẻ:

- Nội dung `client.key`, `server.key`, token, password file, cookie.
- Authorization header hoặc URL chứa query parameter là secret.
- Cấu hình đã được điền plaintext password trong `basic_auth.password` hoặc `authorization.credentials`.
- File discovery/target labels chứa tên khách hàng, định danh cá nhân hoặc thông tin mạng nhạy cảm không cần công bố.

Khi cần cung cấp bằng chứng, dùng **HTTP status**, tên key cấu hình, đường dẫn đã lược bớt, loại lỗi TLS, thời điểm xảy ra sự cố và những nhãn tổng hợp an toàn; không in toàn bộ payload nếu chứa bí mật.

## 11. Checklists trước khi đưa vào production

### 11.1. Kiểm tra cấu hình và filesystem

- [ ] `prometheus.yml` được mount đúng, path trong `--config.file` hợp lệ.
- [ ] `--web.config.file` được chỉ định nếu dùng web config trực tiếp; file có nội dung/định dạng hợp lệ.
- [ ] Các path `rule_files` và `file_sd_configs.files` trỏ tới tài liệu thực sự tồn tại.
- [ ] CA, public certificates và private keys ở đúng vị trí; file paths trong config là đường dẫn nhìn thấy từ runtime Prometheus.
- [ ] UID/GID của process có quyền đọc file cần thiết và quyền ghi TSDB.
- [ ] Token/password/private key không nằm trong Git, image layers, logs, dashboard hoặc metric labels.

### 11.2. Kiểm tra xác thực và vận hành

- [ ] Đã xác định Prometheus đang là **client** hay **server** ở từng connection.
- [ ] HTTPS exporter được xác minh chain CA và hostname; không bật `insecure_skip_verify` trong production.
- [ ] Basic Auth hoặc Bearer token phù hợp với server đích; không cấu hình các Authorization mechanisms xung đột.
- [ ] mTLS client cert/key đúng cặp và trust policy đã kiểm thử nếu target yêu cầu.
- [ ] Sau bật TLS/auth cho Prometheus web UI, self-scrape và Grafana cũng kết nối đúng HTTPS/CA/auth.
- [ ] Rule/discovery files và credentials có owner, vòng rotation, lịch expire và cơ chế nạp lại được kiểm chứng.
- [ ] `promtool check config` PASS; runtime ready; targets mong đợi `UP`; PromQL `up` và metrics quan trọng có samples.
- [ ] Theo dõi `401/403`, `x509`, scrape durations, số series và lỗi remote write/alerting.

## 12. Câu hỏi tự kiểm tra

1. Vì sao `tls_config.ca_file` trong `scrape_configs` không tự bảo vệ HTTPS cho UI Prometheus?
2. Khi bật `--web.config.file` và HTTPS cho Prometheus, vì sao self-scrape `localhost:9090` có thể bất ngờ báo `DOWN`?
3. Phân biệt `basic_auth.password_file` với giá trị bcrypt hash trong `basic_auth_users`.
4. Một đường dẫn `./secrets/token` tồn tại trên máy host nhưng Prometheus trong container báo `no such file`. Phải điều tra điều gì?
5. Nếu exporter yêu cầu mTLS, `ca_file`, `cert_file` và `key_file` của Prometheus đang phục vụ các vai trò gì?
6. Vì sao không dùng `insecure_skip_verify: true` để xử lý lỗi certificate không khớp hostname trong production?
7. Vì sao file discovery và rule file phải có quyền đọc, dù chúng không trực tiếp chứa credentials?
8. Tại sao việc mount CA đúng nhưng cấp private key `0400` do root sở hữu vẫn có thể làm process không đọc được?
9. Nếu dùng `metric_relabel_configs` để drop một metric chứa secret, nó có xóa mọi bản sao đã được lưu/remote write trước đó không?
10. Khi `promtool check config` PASS nhưng `up{job="checkout-secure"} == 0`, bạn sẽ kiểm tra gì tiếp theo?
11. Một certificate client được rotate, file mount đã cập nhật nhưng target vẫn `401`. Có thể do những nguyên nhân nào ngoài TLS?
12. Grafana truy cập Prometheus qua HTTPS nhưng báo lỗi certificate trust. File CA cần được cấp cho bên nào?
13. Khi thay `web.yml` hoặc Secret trong Kubernetes, vì sao phải kiểm tra cơ chế reload/restart của tiến trình?
14. Tại sao `sum by (service)(rate(metric[5m]))` làm mất label ở **kết quả query** nhưng không làm sạch dữ liệu nhạy cảm đã ingest?

**Gợi ý đối chiếu:** (1) Scrape TLS là outbound; web TLS là inbound. (2) Self-scrape cần đổi scheme/CA/auth. (3) Password file là bí mật client, web auth dùng bcrypt hash lưu ở server. (4) Container path và mount. (5) CA xác minh server; cert/key chứng minh client. (6) Mất kiểm chứng danh tính TLS. (7) Prometheus cần đọc các cấu hình phụ thuộc lúc nạp/cập nhật. (8) UID process không có quyền đọc file root. (9) Không, chỉ ảnh hưởng luồng mới ở điểm lọc. (10) Network, TLS, auth, target lastError, phiên bản secret. (11) Token/Basic policy, auth proxy, quyền tài khoản. (12) Client Grafana hoặc proxy đang kiểm tra certificate server. (13) Tệp mới không bảo đảm tiến trình đã dùng. (14) Aggregation chỉ tính series kết quả.

## 13. Tài liệu tham khảo chính thức

- [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — cú pháp `scrape_configs`, `tls_config`, `basic_auth`, `authorization`, `rule_files`, `file_sd_configs` và `remote_write`.
- [Prometheus HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) — `--web.config.file`, HTTPS server và Basic Authentication cho web UI/API.
- [Prometheus basic auth guide](https://prometheus.io/docs/guides/basic-auth/) — cấu hình bcrypt hash và xác thực trực tiếp với Prometheus.
- [Prometheus recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — nơi cấu hình và đánh giá recording rules.
- [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — quy tắc và vòng đời alerts trước khi đến Alertmanager.

**Kết luận học tập:** bảo mật và độ tin cậy của Prometheus phụ thuộc vào cả **nội dung cấu hình** lẫn **tệp mà tiến trình thực sự đọc được**. Hãy phân biệt inbound/outbound authentication, dùng CA và hostname verification đúng, mount secrets ở đường dẫn runtime, cấp quyền tối thiểu, kiểm tra cấu hình trước khi áp dụng và xác minh kết quả bằng Targets/PromQL. Một file cấu hình “đúng YAML” chỉ là bước đầu; hệ thống chỉ sẵn sàng khi đường thu thập, lưu trữ, cảnh báo và truy vấn hoạt động như dự định.
