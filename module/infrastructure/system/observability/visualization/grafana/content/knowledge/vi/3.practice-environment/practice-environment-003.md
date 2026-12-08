# Tổ chức cấu hình, cổng truy cập và vùng dữ liệu bền vững

> **Chương:** Môi trường thực hành  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Chuẩn bị một môi trường Grafana có thể lặp lại để truy vấn và trực quan hóa **metrics**, **logs**, **traces** từ **Prometheus**, **Loki**, **Tempo** hoặc nguồn tương thích. Bài tập trung vào cách quản lý **cấu hình**, **cổng truy cập**, **mạng nội bộ** và **dữ liệu lưu bền**; các bước tạo panel, variables, transformations, Explore và liên kết tín hiệu sẽ dựa trên nền tảng này.

## 1. Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Phân biệt **cấu hình khai báo**, **cấu hình được tạo trong Grafana**, **dữ liệu telemetry** và **dữ liệu bền vững** của từng thành phần.
2. Phác họa các luồng kết nối giữa trình duyệt, Grafana, Prometheus, Loki, Tempo và ứng dụng phát telemetry.
3. Giải thích sự khác nhau giữa **cổng bên trong container**, **cổng xuất ra máy host** và **tên dịch vụ trên mạng Docker Compose**.
4. Tổ chức thư mục cấu hình, datasource provisioning và Docker volumes để môi trường có thể khởi động lại mà không mất dữ liệu không chủ ý.
5. Áp dụng một mẫu Docker Compose cho môi trường thực hành cục bộ, kiểm tra endpoint, phân biệt **dịch vụ chạy được** với **thực sự có dữ liệu**.
6. Chẩn đoán các lỗi thường gặp về sai URL datasource, xung đột cổng, quyền ghi, dữ liệu biến mất, sai phạm vi truy cập và cấu hình chưa được nạp.

**Nguyên tắc:** Cấu hình cần **dễ tái tạo**, kết nối cần **dễ kiểm chứng**, còn vùng dữ liệu ghi được phải có **vòng đời độc lập với container**. Một dashboard Grafana chỉ đáng tin khi ba nền tảng này được quản lý rõ ràng.

## 2. Ba lớp của một môi trường quan sát hệ thống

Một lab Grafana thường có ba lớp vận hành liên quan nhau:

| Lớp | Nội dung | Ví dụ | Nếu làm sai |
|---|---|---|---|
| **Cấu hình** | Khai báo dịch vụ, datasource, đường dẫn, tài khoản, chính sách lưu giữ và dashboard được provision | compose.yaml, prometheus.yml, grafana/provisioning/datasources/*.yml | Khởi động khác nhau giữa các máy; datasource sai URL; panel biến mất sau khi thay môi trường |
| **Kết nối và cổng** | Service DNS, mạng container, cổng HTTP và cổng nhận telemetry | Grafana :3000, Prometheus :9090, Loki :3100, Tempo :3200, OTLP :4317/:4318 | Trình duyệt truy cập được Grafana nhưng Grafana không kết nối được datasource; ứng dụng không gửi được traces |
| **Dữ liệu bền vững** | Cơ sở dữ liệu Grafana, Prometheus TSDB, Loki storage, Tempo traces/WAL | /var/lib/grafana, /prometheus, /loki, /var/tempo | Restart/recreate container làm mất dashboard, metric, log hoặc trace; đĩa đầy khiến ingestion lỗi |

Cần tách thêm **hai loại trạng thái**:

- **Trạng thái khai báo:** các file cấu hình và dashboard JSON được lưu trong thư mục dự án, có thể quản lý phiên bản và triển khai lại.
- **Trạng thái sinh trong khi chạy:** người dùng, tổ chức, dashboard tạo qua giao diện, alerting state và các bản ghi telemetry. Phần này nằm trong database hoặc storage của dịch vụ và phải được lưu, sao lưu hoặc khôi phục theo cách riêng.

Provisioning giúp tái tạo những tài nguyên đã **khai báo**, nhưng **không thay thế** việc sao lưu dữ liệu runtime. Ngược lại, lưu volume có thể giữ được dữ liệu, nhưng không đảm bảo có thể dựng lại đúng cấu hình sau khi chuyển sang máy khác.

## 3. Kiến trúc tham chiếu: ai truy cập ai?

~~~mermaid
flowchart LR
    User["Trình duyệt trên máy host"] -->|"HTTP localhost:3000"| Grafana["Grafana :3000"]
    Grafana -->|"Query API"| Prom["Prometheus :9090"]
    Grafana -->|"Query API"| Loki["Loki :3100"]
    Grafana -->|"Query API"| Tempo["Tempo HTTP :3200"]
    Prom -->|"Scrape /metrics"| App["Ứng dụng / exporter"]
    Logs["Agent thu thập logs"] -->|"Push logs"| Loki
    OTel["SDK / OpenTelemetry Collector"] -->|"OTLP gRPC :4317 / HTTP :4318"| Tempo
    Grafana --- GD[("Volume Grafana")]
    Prom --- PD[("Volume TSDB")]
    Loki --- LD[("Volume logs")]
    Tempo --- TD[("Volume traces")]
~~~

Đây là **sơ đồ luồng**, không phải toàn bộ stack thu thập hoàn chỉnh. Trong mẫu bên dưới, Grafana, Prometheus, Loki và Tempo được chạy bằng Docker Compose. **Ứng dụng, exporter, agent gửi log và OpenTelemetry Collector chưa được tự động cài đặt**; cần triển khai hoặc kết nối riêng để có dữ liệu ứng dụng.

### 3.1. Các vai trò cần phân biệt

- **Grafana** là nơi người dùng tạo dashboard, truy vấn datasource, dùng Explore, panels, variables, transformations và chuyển qua log/trace. Grafana không mặc nhiên là nơi lưu trữ tất cả metrics, logs hoặc traces.
- **Prometheus** thường chủ động **scrape** các HTTP endpoint xuất metrics và lưu thành chuỗi thời gian. Nó cũng cho phép Grafana truy vấn bằng PromQL.
- **Loki** nhận và lưu log được agent/ứng dụng gửi vào; Grafana truy vấn bằng LogQL.
- **Tempo** nhận spans/traces, phổ biến qua giao thức **OTLP**, để Grafana điều tra đường đi request.
- **Docker Compose** quản lý cách container khởi động, mạng, biến môi trường, mount và các volume. Compose không quyết định ý nghĩa chỉ số hay tự phát sinh log, trace.

### 3.2. Đừng nhầm hướng kết nối

| Hành động | Máy/chương trình bắt đầu kết nối | Địa chỉ thích hợp trong lab |
|---|---|---|
| Mở giao diện Grafana | Trình duyệt chạy trên host | http://localhost:3000 |
| Grafana truy vấn Prometheus | **Container Grafana** | http://prometheus:9090 |
| Grafana truy vấn Loki | **Container Grafana** | http://loki:3100 |
| Grafana truy vấn Tempo | **Container Grafana** | http://tempo:3200 |
| Prometheus tự thu thập metric | **Container Prometheus** | http://prometheus:9090/metrics |
| Ứng dụng cùng mạng Compose gửi OTLP | **Container ứng dụng/Collector** | tempo:4317 (gRPC) hoặc http://tempo:4318 (HTTP) |
| Ứng dụng chạy trên host gửi OTLP | **Tiến trình chạy trên host** | localhost:4317 hoặc http://localhost:4318, nếu đã publish cổng |

**Lỗi phổ biến:** khai báo datasource trong Grafana container là **http://localhost:9090**. Với mạng container thông thường, **localhost** lúc đó là container Grafana, không phải container Prometheus. Hãy sử dụng tên service của Compose hoặc hostname/DNS truy cập được từ chính nơi chạy Grafana.

## 4. Bản đồ cổng và quy tắc công bố cổng

Các cổng thường gặp trong môi trường này:

| Dịch vụ | Cổng nội bộ phổ biến | Giao thức / công dụng | Có cần publish ra host? |
|---|---:|---|---|
| Grafana | 3000 | HTTP giao diện và API | **Có** nếu mở từ browser trên host |
| Prometheus | 9090 | HTTP API, UI, readiness | Tùy nhu cầu kiểm tra; Grafana truy vấn nội bộ không cần |
| Loki | 3100 | HTTP query và push API | Tùy agent/nhu cầu kiểm tra; agent cùng mạng không cần |
| Tempo | 3200 | HTTP query API cho Grafana | Không cần cho Grafana nếu cùng mạng |
| Tempo OTLP gRPC | 4317 | Nhận traces từ SDK/Collector | Chỉ cần nếu sender ở ngoài mạng Compose cần kết nối qua host |
| Tempo OTLP HTTP | 4318 | Nhận traces qua HTTP | Tương tự 4317 |

Các cổng trên là **mặc định/thường dùng**, không phải bảo đảm mọi cấu hình Tempo/Loki đều bật chúng. Cổng OTLP chỉ nhận dữ liệu khi **receiver được cấu hình**.

Docker Compose có cú pháp publish:

~~~yaml
ports:
  - "127.0.0.1:3030:3000"
~~~

- **127.0.0.1:** chỉ cho tiến trình trên host truy cập qua loopback IPv4 trong bối cảnh lab cục bộ.
- **3030:** cổng bên ngoài, trình duyệt mở **http://localhost:3030**.
- **3000:** cổng thực tế mà Grafana đang lắng nghe **trong container**.

Đổi 3000 thành 3030 **ở phía host** không bắt buộc đổi cổng Grafana **bên trong container**; các service nội bộ vẫn có thể sử dụng **grafana:3000**. Ngược lại, nếu sửa Grafana để lắng nghe cổng khác bên trong thì phải cập nhật cả mapping và các client liên quan.

**Lưu ý:** Các container cùng một mạng Compose có thể kết nối tới cổng nội bộ qua tên service, ngay cả khi không khai báo **ports**. **expose** có thể dùng như metadata tài liệu, nhưng thường không phải điều kiện bắt buộc để hai container cùng mạng giao tiếp. Để giảm bề mặt truy cập khi không còn cần chẩn đoán từ host, chỉ publish cổng Grafana và cổng ingestion cần thiết.

## 5. Cấu trúc thư mục để có thể dựng lại lab

Đặt các file cấu hình cùng một thư mục dự án và tách khỏi vị trí lưu dữ liệu có thể ghi:

~~~text
grafana-lab/
├── compose.yaml
├── .env                       # Giá trị cục bộ; không commit thông tin bí mật
├── grafana/
│   ├── provisioning/
│   │   ├── datasources/
│   │   │   └── datasources.yaml
│   │   └── dashboards/
│   │       └── provider.yaml
│   └── dashboards/
│       └── README-placeholder  # Thay bằng dashboard JSON khi có
├── prometheus/
│   └── prometheus.yaml
├── loki/
│   └── loki.yaml
└── tempo/
    └── tempo.yaml
~~~

**README-placeholder** trong sơ đồ chỉ là ký hiệu cho một thư mục có thể đang trống; không cần tạo file đó để Compose khởi động. Trong thực tế, người học tạo đúng thư mục **grafana/dashboards/** và đặt file JSON khi triển khai dashboard theo provisioning.

Nên quản lý phiên bản **compose.yaml** và các file YAML cấu hình, dashboard JSON, tài liệu mô tả. Giữ riêng secret thực tế (mật khẩu, token, chứng chỉ riêng); file **.env** của máy học có thể bị lộ nếu đưa vào repository hoặc chia sẻ nguyên bản.

### 5.1. Vì sao dùng bind mount cho config và named volume cho data?

| Loại mount | Điểm mạnh | Ví dụ | Mục đích |
|---|---|---|---|
| **Bind mount** đường dẫn dự án, chỉ đọc | Có thể xem diff, sửa cấu hình và quản lý phiên bản | ./prometheus/prometheus.yaml → /etc/prometheus/prometheus.yml:ro | Nạp cấu hình |
| **Named volume** do Docker quản lý | Không phụ thuộc vòng đời một container cụ thể; dễ dùng trên Docker Desktop | prometheus-data → /prometheus | Lưu dữ liệu phát sinh |
| **Bind mount dữ liệu**, có quyền ghi | Chủ động vị trí tệp để backup/kiểm tra | ./data/prometheus → /prometheus | Chỉ dùng khi biết cách quản lý quyền, chủ sở hữu và backup |

**Không trộn** config cần giữ bất biến với dữ liệu dịch vụ phải ghi liên tục. Cũng không mount cùng một vùng dữ liệu ghi làm storage chung cho nhiều service chỉ vì chúng đều là observability.

## 6. Ví dụ Docker Compose cho máy thực hành

Mẫu sau thể hiện **bố trí và cách nối dịch vụ**. Để chạy, trước hết phải chọn các image tag **cụ thể, còn được hỗ trợ và đã kiểm tra tương thích**. Không dùng tag **latest** làm nền cho bài thực hành cần tái lập kết quả. Các trường ở **.env** minh họa bên dưới phải được thay bằng giá trị thật trước khi chạy.

**compose.yaml:**

~~~yaml
name: grafana-observability-lab

services:
  grafana:
    image: grafana/grafana:${GRAFANA_TAG:?set_GRAFANA_TAG}
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: "${GRAFANA_ADMIN_PASSWORD:?set_GRAFANA_ADMIN_PASSWORD}"
      GF_USERS_ALLOW_SIGN_UP: "false"
      GF_SERVER_ROOT_URL: "http://localhost:3000/"
      GF_METRICS_ENABLED: "true"
    volumes:
      - grafana-data:/var/lib/grafana
      - ./grafana/provisioning:/etc/grafana/provisioning:ro
      - ./grafana/dashboards:/etc/grafana/dashboards:ro
    depends_on:
      - prometheus
      - loki
      - tempo
    networks:
      - observability

  prometheus:
    image: prom/prometheus:${PROMETHEUS_TAG:?set_PROMETHEUS_TAG}
    restart: unless-stopped
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--storage.tsdb.retention.time=7d"
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yaml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    networks:
      - observability

  loki:
    image: grafana/loki:${LOKI_TAG:?set_LOKI_TAG}
    restart: unless-stopped
    command:
      - "-config.file=/etc/loki/loki.yaml"
    ports:
      - "127.0.0.1:3100:3100"
    volumes:
      - ./loki/loki.yaml:/etc/loki/loki.yaml:ro
      - loki-data:/loki
    networks:
      - observability

  tempo:
    image: grafana/tempo:${TEMPO_TAG:?set_TEMPO_TAG}
    restart: unless-stopped
    command:
      - "-config.file=/etc/tempo/tempo.yaml"
    ports:
      - "127.0.0.1:3200:3200"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    volumes:
      - ./tempo/tempo.yaml:/etc/tempo/tempo.yaml:ro
      - tempo-data:/var/tempo
    networks:
      - observability

networks:
  observability:
    driver: bridge

volumes:
  grafana-data:
  prometheus-data:
  loki-data:
  tempo-data:
~~~

**.env — điền trước khi chạy:**

~~~dotenv
GRAFANA_TAG=THAY_BANG_TAG_DA_KIEM_TRA
PROMETHEUS_TAG=THAY_BANG_TAG_DA_KIEM_TRA
LOKI_TAG=THAY_BANG_TAG_DA_KIEM_TRA
TEMPO_TAG=THAY_BANG_TAG_DA_KIEM_TRA
GRAFANA_ADMIN_PASSWORD=THAY_BANG_MAT_KHAU_RIENG_DU_MANH
~~~

Các chuỗi **THAY_BANG_...** là placeholder để tránh nhầm rằng một phiên bản minh họa nào đó là chuẩn cho mọi thời điểm. Khi thay, chọn bộ phiên bản phù hợp với schema cấu hình Loki/Tempo dưới đây; một bản nâng major có thể đòi hỏi thay đổi storage schema, trường config hoặc quy trình migration. Hãy kiểm tra lại cấu hình bằng chính image được lựa chọn trước khi dùng lâu dài.

Với mục đích học, ví dụ publish cả Prometheus, Loki và Tempo trên **127.0.0.1** để có thể kiểm tra endpoint bằng máy host. Khi triển khai thực tế hoặc đưa ra mạng chung, xem lại cổng nào thật sự phải publish. **depends_on** trong ví dụ chủ yếu đặt thứ tự khởi động container; nó **không bảo đảm** API datasource đã sẵn sàng hay đã nhận dữ liệu.

### 6.1. Prometheus: cấu hình thu thập tối thiểu

**prometheus/prometheus.yaml:**

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: "grafana"
    metrics_path: /metrics
    static_configs:
      - targets: ["grafana:3000"]
~~~

Prometheus **tự scrape** endpoint của nó và thử scrape Grafana. Grafana trong Compose được cấu hình bật endpoint metrics. Truy vấn **up{job="prometheus"}** bằng Grafana Explore là phép kiểm tra đầu tiên. Nếu trả **1**, nó chỉ chứng minh **Prometheus đã scrape thành công target này**; chưa nói gì về tình trạng ứng dụng checkout, đơn hàng hay hệ thống thật.

Khi thêm service ứng dụng, cần gắn endpoint **/metrics** vào đúng mạng hoặc cấu hình discovery/target thích hợp. Không giả định một exporter chạy trên host có thể được truy cập từ container bằng **localhost**.

### 6.2. Loki: lưu log trên filesystem cho lab một nút

**loki/loki.yaml — mô hình minh họa cho dòng Loki hỗ trợ TSDB schema v13:**

~~~yaml
auth_enabled: false

server:
  http_listen_port: 3100

common:
  instance_addr: 127.0.0.1
  path_prefix: /loki
  storage:
    filesystem:
      chunks_directory: /loki/chunks
      rules_directory: /loki/rules
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory

schema_config:
  configs:
    - from: 2024-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h

compactor:
  working_directory: /loki/compactor
~~~

- **auth_enabled: false**, **replication_factor: 1** và **inmemory ring** chỉ phù hợp với mô hình **lab cục bộ, một nút và được giới hạn truy cập**. Không sao chép nguyên trạng cho hệ thống nhiều tenant hoặc truy cập công khai.
- Storage nằm dưới **/loki**, tương ứng với named volume **loki-data** trong Compose.
- **schema_config** phải tương thích với phiên bản Loki đã chọn. Đừng tự ý đổi schema của một kho dữ liệu đang có lịch sử mà chưa đọc hướng dẫn migration tương ứng.
- File cấu hình này **không triển khai agent thu thập log**. Loki có thể ở trạng thái ready trong khi Explore chưa thấy bất kỳ log ứng dụng nào.
- Ví dụ không kích hoạt chính sách retention cho Loki. **Có volume không đồng nghĩa có thời hạn lưu giữ tự động**; khi cần giới hạn thời gian, cấu hình compactor/retention theo phiên bản sử dụng và kiểm tra cơ chế xóa.

### 6.3. Tempo: tách query API và OTLP receiver

**tempo/tempo.yaml — mẫu local storage cho một tiến trình Tempo:**

~~~yaml
server:
  http_listen_port: 3200

distributor:
  receivers:
    otlp:
      protocols:
        grpc:
          endpoint: 0.0.0.0:4317
        http:
          endpoint: 0.0.0.0:4318

storage:
  trace:
    backend: local
    local:
      path: /var/tempo/blocks
    wal:
      path: /var/tempo/wal

compactor:
  compaction:
    block_retention: 48h
~~~

**Tempo :3200** là cổng HTTP Grafana dùng cho truy vấn; **:4317** và **:4318** là các cổng receiver theo giao thức OTLP đã bật. Grafana không gửi trace mới vào Tempo chỉ vì datasource trỏ tới **tempo:3200**. Để có trace, cần SDK/Collector hoặc ứng dụng được instrument gửi spans tới receiver.

Thư mục **/var/tempo** phải có quyền ghi phù hợp với user của container Tempo. Trong ví dụ, Tempo giữ các block tối đa theo **block_retention: 48h** khi compactor hoạt động; không thể hiểu con số đó là đảm bảo tất cả trace có mặt đủ 48 giờ, vì còn sampling, lỗi ingestion, tài nguyên và thời gian xử lý. **Local filesystem** phù hợp lab một nút; triển khai nhiều instance và môi trường quan trọng thường cần thiết kế lưu trữ, bảo mật và backup khác.

### 6.4. Grafana: khai báo datasource bằng provisioning

**grafana/provisioning/datasources/datasources.yaml:**

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prom-main
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false

  - name: Loki
    uid: loki-main
    type: loki
    access: proxy
    url: http://loki:3100
    editable: false

  - name: Tempo
    uid: tempo-main
    type: tempo
    access: proxy
    url: http://tempo:3200
    editable: false
~~~

Đường dẫn trên có nghĩa là **container Grafana** đọc các file trong **/etc/grafana/provisioning/datasources** khi khởi động. Các URL dùng tên service trên mạng Compose, không dùng địa chỉ browser. Tùy phiên bản và cách triển khai, quy trình provisioning sẽ có cơ chế tải lại riêng; với lab, **khởi động lại Grafana sau khi sửa config** là bước rõ ràng và dễ kiểm chứng.

**uid** là định danh ổn định để panel, dashboard và liên kết tham chiếu datasource. Đổi uid có thể khiến các dashboard JSON đã lưu tham chiếu tới datasource cũ. Vì vậy, không đổi uid khi không có kế hoạch chuyển đổi.

**editable: false** giúp làm rõ rằng datasource này được quản lý bằng file. File provisioning có thể áp dụng lại thay đổi khi khởi động. Cấu hình cấp qua provisioning là một phần của môi trường; không nên âm thầm sửa trong UI rồi cho rằng trạng thái trên đĩa đã được cập nhật.

### 6.5. Grafana: provisioning dashboard từ file JSON

**grafana/provisioning/dashboards/provider.yaml:**

~~~yaml
apiVersion: 1

providers:
  - name: lab-dashboards
    orgId: 1
    folder: Practice Lab
    type: file
    disableDeletion: false
    allowUiUpdates: false
    options:
      path: /etc/grafana/dashboards
      foldersFromFilesStructure: false
~~~

Sau này đặt dashboard JSON được xuất từ Grafana vào **grafana/dashboards/**, hệ thống sẽ đọc file theo cấu hình provider. Với **allowUiUpdates: false**, dashboard do file quản lý được cập nhật ở **nguồn JSON**, không trực tiếp coi thao tác sửa trong UI là bản lưu chuẩn. Khi muốn vừa thử nhanh trong UI vừa quản lý Git, có thể làm trên dashboard chưa provision hoặc dùng quy trình xuất/cập nhật JSON, review rồi áp dụng lại.

Hai vị trí này có vai trò riêng:

- **/etc/grafana/provisioning/**: định nghĩa **cách nạp** datasource, dashboard và các tài nguyên được hỗ trợ.
- **/etc/grafana/dashboards/**: chứa **nội dung dashboard JSON** mà provider trên sẽ đọc.

Đừng nhầm hai thư mục này với **/var/lib/grafana**, là vùng dữ liệu runtime của Grafana khi dùng cấu hình lưu trữ mặc định.

## 7. Quản lý dữ liệu bền vững

Docker image và container có thể bị thay thế khi nâng cấp, sửa Compose hoặc deploy lại. Dữ liệu cần giữ phải nằm ngoài filesystem tạm của container, thường bằng named volume hoặc một storage backend phù hợp.

| Thành phần | Vùng dữ liệu trong ví dụ | Loại dữ liệu | Named volume | Ghi chú vòng đời |
|---|---|---|---|---|
| Grafana | /var/lib/grafana | Database nội bộ mặc định, dashboard tạo qua UI, tổ chức, người dùng, metadata, plugin tùy cài đặt | grafana-data | Giữ khi thay container; phải backup riêng, kể cả khi datasource/dashboard được provision |
| Prometheus | /prometheus | TSDB blocks và WAL của metrics | prometheus-data | Ví dụ đặt retention 7 ngày; dung lượng và thời gian lưu chịu ràng buộc của cấu hình thực |
| Loki | /loki | Chunks, index và trạng thái storage filesystem | loki-data | Ví dụ chưa đặt retention; phải chủ động quản trị dung lượng |
| Tempo | /var/tempo | Blocks và WAL traces | tempo-data | Ví dụ đặt block_retention 48 giờ; tracing sampling/ingestion vẫn ảnh hưởng dữ liệu tồn tại |

### 7.1. Thao tác nào tác động đến dữ liệu?

| Thao tác | Container | Named volumes đang dùng | Kết quả thường gặp |
|---|---|---|---|
| **docker compose restart** | Restart | Giữ | Dữ liệu bền vững giữ nguyên nếu ứng dụng ghi đúng vào volume |
| **docker compose up -d** sau khi đổi image/config | Có thể recreate | Giữ | Config mới áp dụng; dữ liệu lưu được gắn lại cho container |
| **docker compose down** | Xóa container và mạng Compose | Thông thường giữ | Có thể **up -d** lại với cùng tên project để dùng volume cũ |
| **docker compose down --volumes** | Xóa container | **Xóa cả named volumes do Compose quản lý** | Có nguy cơ mất toàn bộ dữ liệu lab; chỉ thực hiện khi chủ ý hủy dữ liệu |
| Đổi **name** của Compose project | Có thể tạo stack khác | Các volume cũ không tự gắn qua project mới | Dễ nhầm là dữ liệu mất dù volume cũ vẫn tồn tại |
| Đổi **mount path** trong container | Có thể tạo lại | Volume còn, nhưng app có thể ghi sang chỗ khác | Ứng dụng có thể khởi động với kho dữ liệu trống mới |

Không dùng **down --volumes**, **docker volume prune** hoặc thao tác xóa thủ công khi chỉ định restart lab. Khi cần reset dữ liệu cho một bài tập, phải xác định chính xác volume, kế hoạch khôi phục và phạm vi ảnh hưởng.

### 7.2. Lưu bền vững không đồng nghĩa với sao lưu

Named volume bảo toàn dữ liệu trước **recreate container thông thường**, nhưng không thay thế backup. Volume vẫn có thể mất khi ổ đĩa lỗi, môi trường Docker Desktop bị xóa, người dùng xóa volume hoặc thao tác phục hồi sai.

Một chính sách có thể áp dụng cho lab quan trọng hoặc môi trường nhóm:

1. Xác định dữ liệu phải giữ: **Grafana DB**, metrics, log, traces, dashboard JSON, config và thông tin kết nối/tài khoản.
2. Đặt retention theo mục tiêu quan sát và dung lượng; tính đến WAL, index, block và chi phí tăng trưởng.
3. Sao lưu với cách làm nhất quán phù hợp backend (ví dụ quiesce dịch vụ/snapshot hỗ trợ ứng dụng trước khi copy vùng dữ liệu đang được ghi).
4. Thử **restore vào môi trường khác** và xác minh query có kết quả, dashboard mở được, datasource kết nối đúng.
5. Quản lý và kiểm tra quyền truy cập của bản backup vì logs/traces có thể chứa dữ liệu nhạy cảm.

Ví dụ thiết lập retention 7 ngày cho Prometheus **không** tự giới hạn log Loki hay trace Tempo. Mỗi thành phần có cơ chế lưu trữ, compaction và retention riêng.

### 7.3. Quyền ghi trên thư mục và volume

Khi log báo **permission denied**, đừng vội chạy tất cả container dưới quyền root. Hãy kiểm tra:

- Đường dẫn mount trong container có đúng và **không gắn :ro** với vùng dữ liệu cần ghi?
- Image đang chạy dưới **UID/GID** nào, image có tạo trước đường dẫn storage với quyền phù hợp không?
- Volume mới, bind mount Windows/Linux, SELinux hoặc host filesystem có giới hạn quyền khác nhau không?
- Có mount nhầm một file cấu hình thành thư mục, hoặc ngược lại, vì file nguồn chưa tồn tại?

Sửa owner/quyền của **đúng volume hoặc đường dẫn** theo yêu cầu chính thức của image đang dùng, rồi chạy lại. Với Docker Desktop, việc gắn bind mount từ Windows có thêm lớp chia sẻ file; tránh dùng đường dẫn dữ liệu không được Docker Desktop cấp quyền truy cập.

## 8. Quy trình khởi động và kiểm tra từng lớp

Giả sử đã cài Docker Engine/Compose hoặc Docker Desktop, có đủ tài nguyên máy, đã tạo đúng cấu trúc thư mục và thay các placeholder image tag/password. Từ thư mục chứa **compose.yaml**, chạy:

~~~powershell
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=80 grafana prometheus loki tempo
~~~

**docker compose config** xác minh cú pháp Compose và phép nội suy biến môi trường, nhưng không kiểm tra đầy đủ schema cấu hình riêng của Prometheus, Loki và Tempo. Lệnh này có thể in ra mật khẩu đã nội suy; không chia sẻ output đầy đủ khi chứa secret.

Nếu service restart liên tục, xem log riêng của service để phân biệt YAML sai, quyền ghi không đủ, xung đột cổng, dung lượng thiếu hoặc lỗi phiên bản. **Container chạy** chỉ chứng minh tiến trình còn hoạt động; chưa chứng minh API sẵn sàng hoặc dữ liệu hợp lệ.

### 8.1. Kiểm tra API từ máy host

Ví dụ cho PowerShell trên Windows (dùng **curl.exe** để tránh alias **curl** của PowerShell cũ):

~~~powershell
curl.exe -fsS http://127.0.0.1:3000/api/health
curl.exe -fsS http://127.0.0.1:9090/-/ready
curl.exe -fsS http://127.0.0.1:3100/ready
curl.exe -fsS http://127.0.0.1:3200/ready
~~~

Các URL chỉ truy cập được khi cổng tương ứng được publish tới host như ví dụ Compose. Một số dịch vụ có thể cần thời gian khởi tạo trước khi ready; kết quả lỗi cần đối chiếu log. **Grafana API health** và các endpoint readiness kiểm tra trạng thái dịch vụ ở một mức nhất định, **không bảo đảm** metrics/logs/traces đã được ingest.

### 8.2. Kiểm tra datasource trong Grafana

1. Mở **http://localhost:3000**, đăng nhập bằng admin và mật khẩu đã đặt khi khởi tạo database Grafana lần đầu.
2. Vào phần **Connections / Data sources** (vị trí menu có thể khác theo phiên bản), xác nhận có **Prometheus**, **Loki**, **Tempo** với UID và URL mong đợi.
3. Kiểm tra datasource bằng chức năng **Save & test** hoặc chức năng tương đương được cung cấp. Nếu datasource không cho sửa vì **editable: false**, xác minh qua provisioning log và Explore.
4. Mở **Explore**, chọn Prometheus, truy vấn:

~~~promql
up{job="prometheus"}
~~~

Nếu nhận được series giá trị **1**, đường truyền Grafana → Prometheus và target scrape Prometheus tự thân đang hoạt động. Tiếp tục thử **up{job="grafana"}** nếu bật Grafana metrics. Nếu kết quả **0**, target có thể không được scrape; nếu **No data**, có thể sai job, time range hoặc thiếu sample.

5. Mở Loki và Tempo trong Explore để xác minh datasource truy cập được. **Kết quả log/trace rỗng là bình thường** nếu chưa có ứng dụng/agent gửi telemetry. Để hoàn thành kiểm chứng end-to-end, phải thêm tác nhân phát log và trace rồi tìm được **bản ghi đã gửi**.

### 8.3. Kiểm tra dữ liệu bền vững mà không xóa volume

Để thực hành, tạo một **dashboard mới bằng UI** (không dùng dashboard đã provision), thêm panel PromQL **up{job="prometheus"}** và lưu với tên dễ nhận biết. Sau đó:

~~~powershell
docker compose restart grafana prometheus loki tempo
docker compose ps
~~~

Đăng nhập lại, kiểm tra dashboard UI vẫn còn. Nếu muốn kiểm tra vòng đời recreate, có thể dùng **docker compose down** rồi **docker compose up -d** với **cùng thư mục và tên project**; không thêm tùy chọn xóa volumes. Đối chiếu dữ liệu Prometheus trước/sau trong khoảng retention và điều kiện thu thập thực tế.

**Không nên dùng ví dụ này để kết luận đã có chiến lược backup.** Bài test chỉ kiểm chứng mount và vòng đời container trong một máy hiện tại.

## 9. Cấu hình bảo mật trong lab và khi mở rộng

Mẫu chạy cục bộ đã giới hạn port publish về **127.0.0.1**, vô hiệu hóa đăng ký người dùng tự do ở Grafana, và đặt mật khẩu admin qua biến môi trường. Tuy nhiên, đó **chưa phải mô hình production**.

### 9.1. Quy tắc truy cập tối thiểu

- Chỉ publish endpoint cần thiết cho người dùng hoặc agent. Grafana thường là giao diện công khai duy nhất; API lưu trữ/ingestion nên ở mạng nội bộ có kiểm soát.
- Dùng **HTTPS** khi truy cập từ máy khác hoặc qua Internet, với reverse proxy/gateway và cơ chế xác thực phù hợp.
- Xem xét xác thực và phân quyền trên từng datasource; Loki **auth_enabled: false** và Tempo nhận OTLP trong lab không phải cấu hình an toàn để mở mạng.
- Phân quyền **Viewer / Editor / Admin** trong Grafana theo vai trò, giới hạn sửa dashboard, datasource, folders và provisioning.
- Phân loại dữ liệu bí mật trong logs/traces; tránh gửi mật khẩu, token, payload nhạy cảm, số định danh cá nhân vào telemetry.
- Không commit **.env**, token, file chứng chỉ riêng hoặc bản sao Grafana DB. Với triển khai thật, dùng secrets manager, secret files hoặc cơ chế quản lý bí mật được tổ chức phê duyệt.

### 9.2. Lưu ý về mật khẩu admin

**GF_SECURITY_ADMIN_PASSWORD** thường dùng khi **khởi tạo tài khoản admin/database lần đầu**. Sau khi **grafana-data** đã có database, thay giá trị environment variable **không nên được coi là cách chắc chắn để xoay mật khẩu tài khoản hiện hữu**. Hãy sử dụng cơ chế đổi/reset mật khẩu được Grafana hỗ trợ cho phiên bản đang chạy hoặc hệ thống xác thực ngoài đang dùng.

### 9.3. Khi lab thành môi trường dùng chung

Đề xuất tách ít nhất ba vùng:

- **Truy cập người dùng:** qua DNS/HTTPS và cơ chế đăng nhập; hạn chế ai được xem log/trace.
- **Kết nối backend:** Grafana truy vấn Prometheus/Loki/Tempo trên mạng nội bộ có chính sách, không nhất thiết publish cổng lưu trữ ra ngoài.
- **Luồng ingest:** exporter/collector gửi telemetry tới endpoint được phép; thực hiện kiểm soát danh tính, bandwidth, retention và tenant theo kiến trúc.

Với môi trường production, thường cần storage và triển khai phù hợp khả năng mở rộng/HA, nhiều thành phần hơn một nút, quản trị secret, giới hạn tài nguyên, monitoring cho chính stack và backup/restore có kiểm thử. Không nâng cấp một lab single-node thành hệ thống nhiều tenant chỉ bằng cách mở thêm cổng ra Internet.

## 10. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân cần kiểm tra | Bước xử lý có cơ sở |
|---|---|---|
| Mở được Grafana nhưng **Save & test Prometheus** lỗi | URL dùng localhost sai ngữ cảnh; sai service name/network; backend chưa ready | Từ góc nhìn container Grafana, dùng **http://prometheus:9090**, kiểm tra container/network và logs |
| Browser không vào được **localhost:3000** | Cổng host bị chiếm, mapping sai, Grafana crash, chưa ready | **docker compose ps**, logs Grafana, kiểm tra mapping; chuyển host port nếu cần |
| Prometheus trả **up=0** | Scrape target lỗi, DNS sai, service không có /metrics, sai đường dẫn | Kiểm tra Targets trong Prometheus, endpoint từ mạng Prometheus và cấu hình scrape |
| Query Prometheus trả **No data** | Không có sample, time range sai, job/label không tồn tại, ingestion chưa diễn ra | Đối chiếu target status, thời gian và series có thực trước khi thêm filter |
| Loki ready nhưng Explore không có log | Không có agent/pipeline gửi log, sai label, sai time range | Cấu hình một agent/ứng dụng gửi log thử, đối chiếu nhãn và thời gian |
| Tempo ready nhưng Explore không có trace | Chưa instrument ứng dụng, sai endpoint OTLP, sampling loại trace, network sai | Xác nhận receiver :4317/:4318, SDK/collector, sampling và trace test |
| Grafana UI dashboard mất sau **recreate** | Grafana DB không gắn vào /var/lib/grafana; đổi project/volume | Kiểm tra volume mapping, project name và trạng thái Grafana DB |
| Dữ liệu Prometheus/Loki/Tempo mất sau restart | Storage path thực tế khác mount path, retention, dữ liệu chưa ghi xong hoặc volume mới | So khớp cấu hình path, Compose mounts, logs và retention từng hệ |
| Container liên tục restart với **permission denied** | UID/GID không ghi được named volume/bind mount | Kiểm tra quyền volume, image user và đường dẫn, sửa đúng đối tượng |
| Datasource hiện tại khác file khai báo | Provisioning sai đường dẫn, file không được mount, chưa reload/restart, đang xem sai tổ chức | Kiểm tra mount **:ro**, provisioning logs, UID/name/org và restart có kiểm soát |
| Sửa dashboard provisioned trong UI nhưng không lưu bền | File JSON là nguồn khai báo, UI update bị hạn chế hoặc không ghi ra file | Sửa dashboard JSON và triển khai lại theo quy trình quản lý cấu hình |
| Đổi mật khẩu trong .env nhưng đăng nhập vẫn dùng mật khẩu cũ | Database Grafana tồn tại từ lần khởi tạo trước | Đổi/reset bằng cơ chế quản trị hợp lệ, không xóa volume để thử mật khẩu |
| Grafana có thể query nhưng log/trace không liên kết | Thiếu **trace_id**, nhãn không thống nhất, data link/derived field chưa cấu hình | Kiểm tra telemetry correlation và liên kết giữa datasource |
| Disk tăng liên tục | Loki chưa có retention; query/ingestion cao; backup và WAL chiếm dung lượng | Đo dung lượng từng volume, bổ sung chính sách giữ/xóa và capacity |

**Trình tự điều tra có ích:** **container → API readiness → datasource URL/network → có sample hay không → query/label/time range → panel → persistence**. Nếu chưa xác định dữ liệu có thực, thay đổi biểu đồ hoặc transformation trong Grafana thường không giải quyết được nguyên nhân.

## 11. Kịch bản thực hành có tiêu chí nghiệm thu

### Bài tập A — Lập bản đồ kết nối

Cho mô hình Grafana, Prometheus, Loki, Tempo đều chạy trong Compose và trình duyệt mở từ Windows host. Hãy điền:

1. URL browser truy cập Grafana.
2. URL Prometheus datasource dùng trong Grafana.
3. URL Tempo query API của Grafana.
4. Endpoint OTLP HTTP mà ứng dụng **trên host** gửi vào.
5. Endpoint OTLP HTTP mà ứng dụng **cùng mạng Compose** gửi vào.

**Đáp án kiểm tra:** lần lượt là **http://localhost:3000**, **http://prometheus:9090**, **http://tempo:3200**, **http://localhost:4318** và **http://tempo:4318** nếu giữ đúng mapping/receiver như mẫu. Khi ứng dụng ở mạng khác, địa chỉ/route có thể thay đổi.

### Bài tập B — Đổi cổng bên ngoài và giữ nguyên nội bộ

Trên host có tiến trình đang dùng cổng 3000. Hãy thiết kế đổi Grafana sang **http://localhost:3030** mà vẫn giữ Grafana lắng nghe cổng 3000 trong container.

**Gợi ý:** sửa mapping thành **127.0.0.1:3030:3000**, cập nhật **GF_SERVER_ROOT_URL** thành **http://localhost:3030/**; URL Prometheus scrape Grafana **grafana:3000** vẫn dùng cổng nội bộ. Khởi động lại có kiểm soát và xác minh browser truy cập được.

### Bài tập C — Kiểm tra persistence sau recreate

1. Tạo dashboard UI riêng sử dụng metric **up{job="prometheus"}**, không lưu vào provider provisioning.
2. Ghi lại tên dashboard, time range và một giá trị series quan sát được.
3. Restart Grafana và các service, kiểm tra dashboard còn.
4. Nếu được phép trong môi trường lab, dùng **docker compose down** rồi **up -d** cùng project và kiểm tra lại. **Không thêm tùy chọn xóa volume.**
5. So sánh dữ liệu Grafana và chuỗi Prometheus sau restart; giải thích điều gì được bảo đảm, điều gì vẫn cần backup.

**Đạt:** dashboard UI còn trong Grafana, datasource được provision lại đúng, Prometheus truy vấn được, người học phân biệt được volume với backup. Nếu dashboard thiếu hoặc Prometheus không có sample như trước, phải xác định lý do thay vì tự kết luận “Docker mất dữ liệu”.

### Bài tập D — Kiểm chứng logs và traces

Loki, Tempo đã ready nhưng Explore rỗng. Hãy nêu chuỗi bằng chứng cần bổ sung để chứng minh **end-to-end**:

- Với Loki: có **agent/ứng dụng gửi log** vào đúng endpoint, có dòng log thử với timestamp và nhãn xác định, Explore truy xuất được trong đúng time range.
- Với Tempo: có **SDK/Collector xuất spans OTLP**, receiver hoạt động, có trace thử gắn đúng service, Explore tìm được trace; sampling không loại toàn bộ.
- Với liên kết signals: log có **trace_id** phù hợp với span/trace đã ghi, Grafana có data link/derived field hoặc tính năng tương quan được cấu hình và người xem có quyền datasource.

**Đạt:** chỉ ra được đường đi từ nguồn phát tới API ingest, storage, query datasource và Explore; không đánh đồng “healthy” với “có dữ liệu ứng dụng”.

### Bài tập E — Đánh giá mức an toàn trước khi chia sẻ lab

Một đồng nghiệp đề xuất publish tất cả cổng bằng mapping **0.0.0.0**, giữ **auth_enabled: false**, dùng mật khẩu admin mẫu và chia sẻ file **.env** vào repository. Hãy đánh giá ít nhất bốn rủi ro và đề xuất thay đổi cụ thể.

**Gợi ý:** giảm cổng publish; dùng HTTPS/reverse proxy cho người truy cập từ xa; xác thực và phân quyền đối với backend; thay secret bằng giá trị riêng được quản lý phù hợp; kiểm soát tenant/log nhạy cảm; giữ config trong repository nhưng không đưa secret thật lên Git.

## 12. Checklist triển khai

- [ ] Có sơ đồ luồng và phân biệt rõ **host**, **container**, **service DNS**.
- [ ] Cổng publish cần thiết được liệt kê và giới hạn phạm vi truy cập.
- [ ] Config YAML và provisioning được đặt trong thư mục dự án, mount **:ro**.
- [ ] Các vùng dữ liệu ghi đúng path theo config thực của từng image và được gắn volume.
- [ ] Image tag và schema cấu hình đã chọn là bộ tương thích, có thể tái tạo.
- [ ] Mật khẩu, token và các secret thật không nằm trong file công khai/repository.
- [ ] Grafana, Prometheus, Loki, Tempo khởi động và API/readiness có phản hồi phù hợp.
- [ ] Các datasource trỏ đến **URL có thể truy cập từ Grafana container**.
- [ ] Query Prometheus mẫu có kết quả; phân biệt **No data** với **up=0**.
- [ ] Có kế hoạch tạo log/trace thử và kiểm tra ingestion end-to-end khi cần.
- [ ] Thử restart/recreate vẫn giữ dashboard/dữ liệu như yêu cầu.
- [ ] Hiểu retention từng hệ, dung lượng tăng trưởng và quy trình backup/restore.
- [ ] Người xem có quyền phù hợp; provisioning, dashboard JSON và database runtime có người chịu trách nhiệm.

## 13. Ghi nhớ

Môi trường thực hành Grafana dễ vận hành khi có thể trả lời rõ **ba câu hỏi**:

1. **Cấu hình nào tạo ra dịch vụ, datasource và dashboard?** — Nằm ở các file được quản lý phiên bản, đi qua provisioning hoặc cấu hình từng service.
2. **Kết nối đi từ đâu đến đâu qua cổng nào?** — Phân biệt địa chỉ browser trên host với địa chỉ service nội bộ; nhận biết HTTP query API và OTLP ingest.
3. **Dữ liệu cần giữ nằm ở đâu, được bảo vệ và khôi phục thế nào?** — Có named volumes/backend storage, retention, quyền ghi, cơ chế backup và kiểm thử phục hồi.

Từ nền tảng này, người học có thể đi tiếp sang Explore, xây dựng panels, sử dụng variables và transformations, liên kết metrics–logs–traces, thực hành phân quyền và provisioning mà không bị lỗi cơ bản của môi trường làm sai lệch kết quả phân tích sự cố.
