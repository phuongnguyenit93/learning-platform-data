# Xác minh cấu hình đang có hiệu lực và hành vi khi cấu hình mới không hợp lệ

Bạn sửa <code>prometheus.yml</code> để thêm một job scrape mới, sau đó mở **Status → Targets** nhưng không thấy job. Đồng nghiệp kiểm tra tệp trên đĩa và khẳng định “YAML đã đúng”. Ai đúng? Cả hai có thể đang quan sát **hai trạng thái khác nhau**: *cấu hình mong muốn trên filesystem* và *cấu hình thực sự đã được tiến trình Prometheus nạp vào bộ nhớ*. Sửa tệp không đồng nghĩa với áp dụng tệp; gọi reload cũng không đảm bảo lần reload thành công.

Trong chương **Cấu hình** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài học này trình bày cách xác minh cấu hình có hiệu lực từ các lớp: tham số khởi động, tệp YAML, runtime HTTP API, metric tự giám sát, target discovery, scrape và rule. Đây là kỹ năng nền tảng khi vận hành Prometheus từ thu thập chuỗi thời gian, service discovery/relabeling, PromQL, recording/alerting rules đến Grafana, TSDB và xử lý cardinality.

Sau bài học, bạn có thể:

- Phân biệt **file đang chỉnh sửa**, **file Prometheus thực sự đọc** và **configuration snapshot đang có hiệu lực**.
- Kiểm tra cấu hình đang được dùng thông qua <code>/api/v1/status/config</code>, các tham số chạy thông qua <code>/api/v1/status/flags</code> và kết quả reload qua runtime information/metrics.
- Dùng <code>promtool check config</code> và <code>promtool check rules</code> để ngăn lỗi trước khi áp dụng.
- Reload bằng tín hiệu <code>SIGHUP</code> hoặc endpoint <code>/-/reload</code> khi đã bật lifecycle; hiểu giới hạn bảo mật của từng phương pháp.
- Giải thích hành vi khi cấu hình mới không hợp lệ lúc **reload** so với lúc **startup**, cũng như phân biệt lỗi cấu hình với lỗi mạng khiến target <code>DOWN</code>.
- Thực hiện bài lab có thể tái hiện: cấu hình ban đầu → reload hợp lệ → cố tình reload sai → khôi phục → kiểm tra hiệu lực.

## 1. Mô hình ba trạng thái của cấu hình Prometheus

Trước khi sửa lỗi, hãy tách rõ các đối tượng:

| Trạng thái | Nằm ở đâu? | Câu hỏi cần trả lời | Cách kiểm tra |
|---|---|---|---|
| **Desired config** | Tệp trong Git, ConfigMap, template, biến triển khai | Ta muốn Prometheus chạy cấu hình nào? | Git diff, manifest, review thay đổi |
| **Config file hiện có** | Filesystem **mà tiến trình Prometheus nhìn thấy** | Đường dẫn thực sự chứa gì? Đã mount/cập nhật đúng chưa? | Kiểm tra <code>--config.file</code>, file trong container/pod |
| **Loaded/effective config** | Trạng thái Prometheus đã nạp | Prometheus hiện đang dùng thiết lập scrape/rules nào? | <code>GET /api/v1/status/config</code>, Status → Configuration |

Tùy tham số, phiên bản và hệ thống triển khai còn có một lớp quan trọng khác: **command-line flags**. Chẳng hạn vị trí TSDB, địa chỉ web listen hay cơ chế reload có thể do flags điều khiển, không suy ra được chỉ bằng việc mở <code>prometheus.yml</code>.

~~~mermaid
flowchart LR
    A["Git / deployment<br/>cấu hình mong muốn"] --> B["Filesystem<br/>prometheus.yml và rule files"]
    B --> C["Validate<br/>promtool"]
    C --> D{"Reload / startup<br/>thành công?"}
    D -->|"Có"| E["Loaded configuration<br/>trong Prometheus"]
    D -->|"Không, khi reload"| F["Ghi nhận lỗi<br/>không áp dụng cấu hình mới không hợp lệ"]
    E --> G["Targets + Rules + TSDB<br/>PromQL / Grafana"]
    F -.->|"Kiểm tra snapshot hiện hành"| E
~~~

**Không dùng một chứng cứ duy nhất để kết luận.** Ví dụ:

- Tệp trên host đã đổi nhưng container mount tệp **khác**: Prometheus không đọc nội dung mới.
- Tệp trong container đã đổi nhưng chưa reload, hoặc auto-reload chưa bật: tiến trình vẫn dùng cấu hình đã nạp trước đó.
- Reload bị từ chối do lỗi định dạng: cấu hình mới không được áp dụng.
- Reload hợp lệ nhưng target mới không kết nối được: job có trong cấu hình và danh sách Targets, nhưng <code>up=0</code>.
- Có thể có rules hiện diện nhưng chưa đánh giá ra series vì chưa đủ dữ liệu hoặc biểu thức sai logic.

## 2. Xác định đúng tiến trình và đường dẫn cấu hình

Prometheus nhận tệp cấu hình chính qua tham số <code>--config.file</code>, mặc định thường là <code>prometheus.yml</code> theo working directory nếu không chỉ rõ. Trong container, đường dẫn thường gặp là <code>/etc/prometheus/prometheus.yml</code>, nhưng **không nên đoán** từ thói quen.

Ví dụ khởi động trực tiếp:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus
~~~

Ở Docker Compose, hãy chú ý **cả command lẫn volume**:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus_data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus_data:
~~~

Trong ví dụ, khi sửa <code>./prometheus.yml</code> đúng thư mục chạy Compose, container nhìn thấy nội dung ở <code>/etc/prometheus/prometheus.yml</code>. Nếu bạn sửa nhầm bản sao của tệp trong thư mục khác hoặc bind mount được trỏ vào một tệp khác, thay đổi không đến được Prometheus.

**Bảo đảm đang hỏi đúng Prometheus instance.** Một hệ thống có thể có nhiều Prometheus replica, Prometheus Agent, reverse proxy hoặc load balancer. Truy vấn <code>localhost:9090</code> trong máy của bạn, truy vấn URL production và truy vấn một port-forward đến pod có thể là **ba server khác nhau**. Nên xác nhận server/replica qua deployment inventory, nhãn vận hành và thông tin build/runtime.

### Kiểm tra command-line flags có hiệu lực

~~~bash
curl -s http://localhost:9090/api/v1/status/flags
~~~

Kết quả thành công có dạng:

~~~json
{
  "status": "success",
  "data": {
    "config.file": "/etc/prometheus/prometheus.yml",
    "storage.tsdb.path": "/prometheus",
    "web.listen-address": "0.0.0.0:9090"
  }
}
~~~

Đây là **ví dụ rút gọn**, không phải toàn bộ JSON server trả về; field và giá trị có thể khác theo phiên bản. API này cho biết các giá trị flag của **tiến trình đang trả lời**, đặc biệt hữu ích khi startup script hoặc Helm/chart ghi đè command. Những giá trị flag chủ yếu được áp dụng khi khởi động, không thể coi sửa YAML hoặc gửi <code>SIGHUP</code> là cách thay đổi chúng.

## 3. Xem cấu hình đang được nạp bằng HTTP API

Endpoint quan trọng nhất của bài:

~~~http
GET /api/v1/status/config
~~~

Ví dụ sử dụng curl và jq:

~~~bash
# Xem toàn bộ phản hồi JSON.
curl -sS http://localhost:9090/api/v1/status/config

# Khi có jq: in YAML mà Prometheus trả về.
curl -fsS http://localhost:9090/api/v1/status/config | jq -r '.data.yaml'
~~~

Response gồm <code>status: "success"</code> và <code>data.yaml</code> là chuỗi chứa **cấu hình hiện đã nạp**, được serialize lại thành YAML; comments trong file gốc không được giữ nguyên. Nội dung có thể được chuẩn hóa hoặc hiện thêm giá trị mặc định; vì vậy **không dùng việc khác biệt từng byte so với file nguồn để kết luận reload sai**. Nên so sánh các trường có ý nghĩa: <code>scrape_configs</code>, <code>job_name</code>, <code>static_configs</code>, <code>relabel_configs</code>, <code>rule_files</code>, <code>alerting</code>...

Trong giao diện Prometheus, trang **Status → Configuration** cũng giúp đọc cấu hình đang nạp (tên mục có thể khác theo phiên bản giao diện).

**Phân biệt rất quan trọng:**

- <code>curl /api/v1/status/config</code> đọc **snapshot đang load**, không đơn thuần mở lại file đang tồn tại trên đĩa.
- <code>cat /etc/prometheus/prometheus.yml</code> đọc **file trong container hiện tại**, không chứng minh một lần reload đã thành công.
- <code>kubectl get configmap ...</code> đọc **nguồn cấu hình Kubernetes**, không chứng minh bản mount vào pod đã cập nhật.
- <code>docker compose config</code> kiểm tra/hiển thị **Compose manifest sau nội suy**, không phải cấu hình Prometheus thực sự đang nạp.

Các endpoint cấu hình, flags và logs có thể chứa thông tin hạ tầng nhạy cảm. Hãy giới hạn truy cập theo chính sách vận hành; không đưa token hoặc thông tin bí mật từ API vào ticket/public dashboard.

## 4. Xác minh tình trạng reload qua runtime và self-metrics

Để biết lần reload gần nhất thành công hay thất bại, dùng **hai nguồn bổ trợ**:

### 4.1. Runtime information

~~~bash
curl -fsS http://localhost:9090/api/v1/status/runtimeinfo | jq '.data | {
  reloadConfigSuccess,
  lastConfigTime,
  startTime
}'
~~~

Những trường quan trọng:

| Field | Ý nghĩa |
|---|---|
| <code>reloadConfigSuccess</code> | Kết quả thành công/thất bại gần đây của việc nạp/reload cấu hình |
| <code>lastConfigTime</code> | Thời điểm **lần nạp cấu hình thành công gần nhất**, không phải mốc của mọi lần thử |
| <code>startTime</code> | Thời điểm tiến trình Prometheus khởi động |

Danh sách field của <code>/api/v1/status/runtimeinfo</code> có thể thay đổi giữa các phiên bản; không xem tất cả field mẫu trong tài liệu là hợp đồng cố định. Khi không có <code>jq</code>, hãy mở response JSON và tìm các key tương ứng.

### 4.2. Hai metric tự giám sát

Prometheus xuất metrics cho chính nó tại <code>/metrics</code>. Hai metric phù hợp nhất:

~~~promql
# 1: lần nạp/reload gần nhất thành công; 0: thất bại.
prometheus_config_last_reload_successful

# Unix timestamp (giây) của lần nạp/reload thành công gần nhất.
prometheus_config_last_reload_success_timestamp_seconds
~~~

Nếu Prometheus tự scrape qua một job như <code>prometheus</code>, bạn có thể query trực tiếp hoặc lọc:

~~~promql
prometheus_config_last_reload_successful{job="prometheus"}

# Thời gian đã trôi qua kể từ lần reload thành công, đơn vị giây.
time() - prometheus_config_last_reload_success_timestamp_seconds{job="prometheus"}
~~~

Không hiểu nhầm metric thứ hai: **nó không ghi thời điểm reload thất bại cuối cùng**. Sau một reload thất bại, giá trị timestamp **giữ mốc thành công trước đó**, trong khi <code>prometheus_config_last_reload_successful</code> chuyển thành <code>0</code>.

Nếu query không thấy metric, trước tiên kiểm tra Prometheus có tự scrape và nhãn <code>job</code> phù hợp chưa. API runtime và HTTP <code>/metrics</code> trực tiếp vẫn có ích khi việc self-scrape không được thiết lập hoặc đang hỏng.

### Ví dụ alert theo dõi reload lỗi

~~~yaml
groups:
  - name: prometheus-configuration
    rules:
      - alert: PrometheusConfigurationReloadFailed
        expr: prometheus_config_last_reload_successful == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không nạp được cấu hình mới"
          description: "Xem log reload, config hiện hành và kiểm tra promtool."
~~~

Rule trên minh họa logic giám sát. Nếu self-scrape lỗi hoặc metric biến mất, biểu thức <code>== 0</code> **có thể không phát sinh alert**; môi trường production nên kết hợp giám sát <code>up</code>, <code>absent()</code> hoặc đánh giá từ hệ thống giám sát độc lập, tránh đặt toàn bộ khả năng phát hiện lỗi của Prometheus **bên trong chính Prometheus**.

## 5. Cấu hình hợp lệ trước khi reload: dùng promtool

Prometheus đi kèm công cụ <code>promtool</code>. Với tệp mới, kiểm tra **trước khi đưa vào vị trí hoạt động**:

~~~bash
# Kiểm tra config chính; kiểm tra cả một số tài nguyên được tham chiếu.
promtool check config prometheus.yml

# Kiểm tra trực tiếp file recording/alerting rules khi sửa rules.
promtool check rules rules.yml
~~~

Điểm quan trọng:

- <code>promtool check config</code> kiểm tra cú pháp và các ràng buộc cấu hình, có thể đọc/kiểm tra các file được tham chiếu như rule files tùy khả năng phiên bản.
- <code>promtool check rules</code> giúp phát hiện lỗi cú pháp rule, YAML hoặc PromQL. Nếu cấu hình dùng <code>rule_files</code>, phải đảm bảo những file rule mà **tiến trình Prometheus** đọc được cũng hợp lệ.
- Trên những phiên bản hỗ trợ, <code>promtool check config --syntax-only prometheus.yml</code> chỉ kiểm tra phần syntax theo phạm vi flag, **không thay thế** kiểm tra đầy đủ file/đường dẫn tham chiếu.
- <code>promtool</code> không chứng minh target DNS được phân giải, exporter đang lắng nghe hay firewall cho phép scrape. Cấu hình đúng vẫn có thể dẫn đến <code>up=0</code>.
- Khi bản kiểm tra chạy trên laptop nhưng Prometheus chạy trong container, đường dẫn rule hoặc credential trong cấu hình có thể **chỉ tồn tại trong container**, khiến kết quả khác nhau. Để kết luận vận hành, kiểm tra trên cùng filesystem/path context hoặc staging image tương đương.

Một ví dụ config hợp lệ để luyện tập:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Nếu file trên được lưu là <code>prometheus.yml</code> và target đi đến chính Prometheus, <code>promtool check config prometheus.yml</code> phải kiểm tra cấu hình trước khi reload. Sau khi reload thành công, target có thể được nhìn thấy trong Status → Targets.

## 6. Các cách reload và điều kiện sử dụng

Một file YAML đã được lưu không tự động cập nhật tiến trình trong mọi bản triển khai. Prometheus hỗ trợ các cách reload sau:

| Cách | Ví dụ | Điều kiện/lưu ý |
|---|---|---|
| Tín hiệu <code>SIGHUP</code> | <code>kill -HUP &lt;PID&gt;</code> | Hệ thống gửi được signal tới process Prometheus |
| HTTP management endpoint | <code>curl -X POST http://127.0.0.1:9090/-/reload</code> | Phải bật <code>--web.enable-lifecycle</code> |
| Tự động reload (ở phiên bản hỗ trợ) | <code>--config.auto-reload</code> | Phải kiểm tra flag trên phiên bản đang chạy và cơ chế triển khai |
| Restart/recreate | systemd, Docker, Kubernetes rollout | Đọc lại cấu hình khi startup; có thể làm gián đoạn dịch vụ nếu file mới sai |

### 6.1. Reload bằng signal

~~~bash
# Ví dụ chạy trên Linux, thay PID bằng PID của tiến trình Prometheus.
kill -HUP <PID>
~~~

Nếu dùng Docker Compose và **Prometheus là tiến trình chính của container**, có thể gửi signal qua công cụ container:

~~~bash
# Chạy từ môi trường quản lý Docker, thay container name phù hợp.
docker kill --signal=HUP prometheus
~~~

Lệnh trên gửi signal, **không phải lệnh dừng Prometheus theo mặc định**; tuy nhiên phải xác nhận container và tiến trình thực tế. Container có tên khác, entrypoint wrapper hoặc supervisor có thể thay đổi việc signal được truyền tới Prometheus.

### 6.2. Reload bằng HTTP API

Nếu Prometheus được khởi động với <code>--web.enable-lifecycle</code>, dùng:

~~~bash
curl -fsS -X POST http://127.0.0.1:9090/-/reload
~~~

Endpoint cho phép yêu cầu đọc lại cấu hình chính và rule files. Mặc định endpoint bị **vô hiệu hóa**; nếu không bật flag, request không thể gọi reload như mong muốn. Không dùng request HTTP GET cho endpoint này: phương thức được hỗ trợ là POST (hoặc PUT tùy tài liệu management API).

**Bảo mật:** bật lifecycle đồng thời mở các endpoint quản trị nhạy cảm như <code>/-/quit</code>. Không publish API quản trị ra Internet hay mạng không đáng tin chỉ để tiện reload. Ưu tiên loopback, mạng quản trị, firewall, reverse proxy/xác thực hoặc gửi <code>SIGHUP</code> qua cơ chế điều phối có quyền hạn phù hợp.

### 6.3. Auto reload không phải lúc nào cũng bật

Những phiên bản Prometheus hiện đại có cờ <code>--config.auto-reload</code> và <code>--config.auto-reload-interval</code>; tài liệu dòng lệnh ghi mặc định auto reload **không bật** nếu không cấu hình. Bản cũ, image hoặc Prometheus Operator có thể dùng cách điều phối khác, như sidecar cấu hình tự động gọi reload.

Không suy ra “file đổi = đã reload” chỉ từ việc có ConfigMap hoặc volume mount. Hãy kiểm tra qua **flags**, endpoint cấu hình đang load và metric reload. Đặc biệt, khi có sidecar, hãy phân biệt **sidecar phát yêu cầu reload** với **Prometheus thực sự chấp nhận cấu hình**.

## 7. Nếu cấu hình mới không hợp lệ, điều gì xảy ra?

Điểm then chốt trong tài liệu chính thức: **nếu cấu hình mới không đúng định dạng/hợp lệ, các thay đổi sẽ không được áp dụng khi reload**.

### 7.1. Khi Prometheus đang chạy và nhận yêu cầu reload sai

Giả sử Prometheus đã nạp cấu hình A, sau đó người vận hành sửa file thành cấu hình B lỗi và gọi reload:

1. Prometheus thử đọc và xác minh cấu hình B.
2. Việc nạp/reload cấu hình B thất bại; **B không trở thành cấu hình có hiệu lực**.
3. Prometheus **tiếp tục chạy** với cấu hình hợp lệ đã được áp dụng trước đó, nếu không có lỗi độc lập khác.
4. <code>prometheus_config_last_reload_successful</code> chuyển thành <code>0</code>; timestamp của lần nạp thành công cuối cùng không tăng.
5. Log chứa lỗi reload; <code>/api/v1/status/config</code> cho phép đối chiếu cấu hình vẫn đang được dùng.
6. Sau khi sửa tệp và reload thành công, metric success trở về <code>1</code>, snapshot config thay đổi và các job/rules mới có thể xuất hiện.

Không hiểu “tiến trình còn sống” là “cấu hình mới đã được áp dụng”. Cũng không xem một lần reload lỗi là rollback tự động **file trên đĩa**: file B sai vẫn có thể đang nằm ở đường dẫn cấu hình và gây lỗi khi Prometheus khởi động lại.

### 7.2. Khi Prometheus khởi động từ đầu với file sai

Nếu tiến trình Prometheus **chưa có cấu hình A hợp lệ trong bộ nhớ** (ví dụ container vừa được tạo mới, hoặc dịch vụ restart), một <code>prometheus.yml</code> không hợp lệ có thể khiến **startup thất bại và tiến trình thoát**. Đây là trường hợp khác hẳn với reload lỗi trong một tiến trình đã chạy.

Lúc đó:

- Không thể trông đợi Prometheus tự khởi động từ cấu hình cũ chỉ vì trước đây đã có một lần reload thành công.
- Có thể không truy vấn được <code>/api/v1/status/config</code>, <code>/-/ready</code> hoặc metric self-scrape từ tiến trình đã thoát.
- Cần sửa file gốc trong cấu hình triển khai, kiểm tra bằng <code>promtool</code> và khởi động lại theo quy trình an toàn.

### 7.3. Phân biệt file hợp lệ nhưng target DOWN

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: service-demo
    static_configs:
      - targets: ["nonexistent-host.invalid:9100"]
~~~

Đoạn config trên có **cú pháp hợp lệ**. Prometheus có thể nạp nó thành công; nhưng target khó phân giải DNS nên scrape không thành công. Khi đó **reload thành công** và **<code>up{job="service-demo"} = 0</code>** có thể xuất hiện đồng thời.

Không sửa lỗi bằng cách cho rằng <code>promtool check config</code> báo PASS là mạng đã khỏe; công cụ kiểm tra **schema/cú pháp** chứ không thay thế phép kết nối thực tế. Cần xem Status → Targets và Last Error để phân biệt DNS, TCP, HTTP, auth, TLS và scrape timeout.

## 8. Bài lab: reload hợp lệ, reload lỗi và khôi phục

Bài lab sau giả định môi trường thử nghiệm có Prometheus, <code>promtool</code>, curl và một Prometheus API tại <code>http://127.0.0.1:9090</code>. Không tiến hành tạo lỗi trên production. File cấu hình đang dùng tên <code>prometheus.yml</code> và các thay đổi đều được thực hiện trong **bản sao lab**. Bạn có thể chạy bằng binary local hoặc Docker với đường mount đã kiểm soát.

### 8.1. Bước 1 — Tạo cấu hình A hợp lệ

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Chạy <code>promtool check config prometheus.yml</code>. Khởi động Prometheus bằng file này. Kiểm tra:

~~~bash
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9090/api/v1/status/config | jq -r '.data.yaml'
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo | jq '.data.reloadConfigSuccess'
~~~

Trong giao diện PromQL:

~~~promql
up{job="prometheus"}
prometheus_config_last_reload_successful
prometheus_config_last_reload_success_timestamp_seconds
~~~

Với môi trường ổn định, bạn kỳ vọng self-scrape thành công và reload success là <code>1</code>. Nếu Prometheus chạy trong container, <code>localhost:9090</code> trong cấu hình này vẫn là **chính container Prometheus**, không phải máy host.

### 8.2. Bước 2 — Thêm cấu hình B hợp lệ

Chỉnh <code>prometheus.yml</code> để giữ job cũ và thêm job kiểm tra:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-extra
    static_configs:
      - targets: ["localhost:9191"]
~~~

Ví dụ không có exporter trên cổng 9191. Đó là **chủ đích** để thấy sự khác nhau giữa *nạp được cấu hình* và *scrape thành công*.

~~~bash
promtool check config prometheus.yml

# Chọn một trong các cách reload phù hợp với môi trường:
# kill -HUP <PID>
# Hoặc, chỉ nếu đã bật --web.enable-lifecycle:
curl -fsS -X POST http://127.0.0.1:9090/-/reload
~~~

Sau reload, đối chiếu API <code>/api/v1/status/config</code> có job <code>demo-extra</code>, runtime <code>reloadConfigSuccess = true</code> và metric success bằng <code>1</code>.

Khi query:

~~~promql
up{job="demo-extra"}
~~~

Target có thể trả về <code>0</code> vì không có service lắng nghe cổng 9191. **Đây không phải bằng chứng reload lỗi.** Để biết lỗi thực tế, đọc <code>Last Error</code> của target.

### 8.3. Bước 3 — Cố tình đặt cấu hình C không hợp lệ

Trên **lab**, đổi một trường từ duration hợp lệ thành giá trị không thể parse:

~~~yaml
global:
  scrape_interval: definitely-not-a-duration
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Trong ví dụ, đây là **YAML vẫn có thể parse ở mức cấu trúc**, nhưng <code>scrape_interval</code> không phải duration hợp lệ cho Prometheus. Vì vậy, nó thích hợp để chứng minh rằng “YAML đúng cú pháp” không đảm bảo “Prometheus config hợp lệ”.

~~~bash
# Phải báo lỗi kiểm tra: không gửi reload nếu quy trình triển khai thật.
promtool check config prometheus.yml

# CHỈ TRONG LAB: cố ý yêu cầu reload cấu hình sai.
# Nếu HTTP lifecycle được bật:
curl -i -X POST http://127.0.0.1:9090/-/reload
~~~

Quan sát kỳ vọng:

| Kiểm tra | Kỳ vọng sau reload C sai |
|---|---|
| <code>promtool check config</code> | **FAIL**; trả thông báo và mã thoát không thành công |
| HTTP reload / signal | Có lỗi reload trong phản hồi/log; với signal, xác nhận qua log/metrics |
| <code>/api/v1/status/config</code> | Vẫn phản ánh **cấu hình B đã nạp trước đó**, không có duration sai |
| <code>prometheus_config_last_reload_successful</code> | <code>0</code> |
| <code>prometheus_config_last_reload_success_timestamp_seconds</code> | Vẫn là mốc thành công trước đó |
| <code>/-/ready</code> | Tiến trình thường vẫn ready nếu không có lỗi độc lập |
| <code>up{job="demo-extra"}</code> | Job từ B còn được cấu hình; có thể vẫn bằng <code>0</code> do exporter không tồn tại |

**Đừng dựa một mình vào HTTP status của reload**: kiểm tra nội dung lỗi, log, metric success và endpoint cấu hình. Chi tiết status/message có thể khác giữa phiên bản hoặc cách gửi signal. Quan trọng nhất là **config C sai không được áp dụng**, không phải một HTTP status cụ thể.

### 8.4. Bước 4 — Sửa lỗi và xác nhận phục hồi

Khôi phục giá trị <code>scrape_interval: 15s</code> và giữ hoặc bỏ job demo theo ý định. Chạy lại <code>promtool check config</code>; chỉ tiếp tục khi PASS. Sau đó reload và đối chiếu:

~~~bash
promtool check config prometheus.yml
curl -fsS -X POST http://127.0.0.1:9090/-/reload
curl -fsS http://127.0.0.1:9090/api/v1/status/config | jq -r '.data.yaml'
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo | jq '.data | {
  reloadConfigSuccess,
  lastConfigTime
}'
~~~

Nếu chưa bật lifecycle, dùng <code>SIGHUP</code> tương ứng và **bỏ lệnh POST**. Kiểm tra <code>prometheus_config_last_reload_successful == 1</code> và timestamp lần thành công đã cập nhật. Kết thúc lab ở trạng thái cấu hình hợp lệ trên **đĩa** và trong **tiến trình**; nếu để C sai trên đĩa, lần restart tiếp theo vẫn có nguy cơ thất bại.

## 9. Vì sao promtool PASS nhưng cấu hình thực tế chưa đúng?

Để kết luận “cấu hình có hiệu lực” cần phân biệt bốn loại kiểm chứng:

| Kiểm chứng | Trả lời được | Không thể tự trả lời |
|---|---|---|
| <code>promtool check config</code> | YAML/schema và một số tài nguyên tham chiếu có hợp lệ? | Prometheus đã reload chưa? Target có reachable không? |
| <code>/api/v1/status/config</code> | Server đang load nội dung cấu hình nào? | Exporter có đang phục vụ metrics tốt không? |
| Reload metrics/runtime/logs | Lần nạp/reload gần đây có thành công? | Mọi rule có tạo dữ liệu đúng về mặt nghiệp vụ không? |
| Status → Targets/Rules, PromQL | Discovery, scrape, rules và series thực tế ra sao? | File trên Git/ConfigMap đã đúng với kế hoạch triển khai chưa? |

Một số trường hợp thường gặp:

1. **Sai đường dẫn tệp:** người quản trị sửa <code>/opt/prometheus/prometheus.yml</code> nhưng tiến trình chạy <code>--config.file=/etc/prometheus/prometheus.yml</code>.
2. **Mount không cập nhật như dự kiến:** volume mount hoặc ConfigMap đã đổi ở control plane nhưng tệp trong container chưa đổi; một số cách mount như <code>subPath</code> có hành vi cập nhật khác so với mount thông thường.
3. **Reload không được kích hoạt:** file đã đúng trên disk nhưng endpoint reload bị vô hiệu hóa, signal không đến tiến trình hoặc cơ chế auto-reload chưa bật.
4. **Rule file được tham chiếu sai:** config chính parse hợp lệ, nhưng đường dẫn rule khác môi trường hoặc rule có lỗi.
5. **Config parse được nhưng scrape target hỏng:** hostname sai, cổng chưa listen, <code>metrics_path</code> sai, TLS/auth chưa phù hợp.
6. **Bộ lọc target làm mất target:** service discovery tìm được target nhưng <code>relabel_configs</code> loại nó; không có series <code>up</code> tương ứng.
7. **Bộ lọc metric làm mất series mong muốn:** target <code>up=1</code>, nhưng <code>metric_relabel_configs</code> bỏ metric; vấn đề không phải reload.
8. **Cấu hình được nạp nhưng chưa thể quan sát ngay:** chu kỳ scrape và rule evaluation chưa chạy, hoặc TSDB/query lookback/staleness làm biểu thức chưa có kết quả.

Khi cần xác minh sâu, kết hợp:

~~~text
--config.file / flags
        ↓
config file bên trong runtime
        ↓
promtool / reload status / last successful timestamp
        ↓
/api/v1/status/config
        ↓
Status → Service Discovery / Targets / Rules
        ↓
PromQL: up, scrape_samples_scraped, rule metrics
~~~

## 10. Cấu hình rules và hành vi reload khi file phụ lỗi

Prometheus cấu hình rule files qua trường <code>rule_files</code>, ví dụ:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Rule file là thành phần được nạp cùng quá trình cấu hình runtime. Một rule YAML sai hoặc biểu thức PromQL không hợp lệ có thể khiến việc reload quy tắc thất bại; các thay đổi rule mới không được áp dụng nếu chúng không hợp lệ. Vì vậy:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/alerts.yml
~~~

Nếu lỗi được sửa và reload thành công, kiểm tra ở **Status → Rules** hoặc API <code>/api/v1/rules</code>, rồi mới kiểm tra series recording rule hoặc alerting rule cụ thể. Không dùng việc một recording-rule series cũ vẫn có dữ liệu lịch sử để kết luận rule hiện tại còn được đánh giá: dữ liệu cũ trong TSDB có thể chưa hết retention, và instant query có quy tắc lookback/staleness riêng.

Thành phần <code>--web.config.file</code> dùng cho cấu hình HTTP/TLS của Prometheus là một ngữ cảnh khác với phần scrape/rules trong <code>prometheus.yml</code>. Các tệp chứng chỉ, secret và web config cần được quản lý, kiểm tra đúng loại công cụ và đường dẫn. Không suy diễn từ việc <code>promtool check config prometheus.yml</code> PASS rằng **mọi** file được web server sử dụng đều hợp lệ.

## 11. Quy trình release cấu hình an toàn

Đối với hệ thống production, tránh sửa trực tiếp file đang nạp mà không có cơ chế kiểm soát. Một quy trình tối thiểu:

1. **Tạo thay đổi có thể review:** dùng Git, template/Helm/manifest được quản lý và tách rõ cấu hình theo environment.
2. **Kiểm tra sớm:** chạy <code>promtool check config</code>, <code>promtool check rules</code> trong môi trường tương đương runtime, kiểm tra đường dẫn tham chiếu và khả năng ghi/đọc cần thiết.
3. **Dự trù tác động:** xem job mới, scrape interval, relabeling, số target, số metric mới và cardinality dự kiến; tránh nhân nhãn không giới hạn vào TSDB.
4. **Chuẩn bị rollback:** giữ bản config và rule files tốt đã kiểm chứng, cùng cách khôi phục trên filesystem/container; rollback cần đủ cả file và tập nhãn liên quan.
5. **Triển khai có kiểm soát:** cập nhật file một cách nguyên tử nếu có thể; tránh để watcher/reloader đọc tệp nửa chừng khi nhiều file liên quan đang được ghi.
6. **Yêu cầu reload theo đúng cơ chế:** signal, API lifecycle có bảo vệ hoặc cơ chế operator/sidecar; không assume auto reload.
7. **Xác minh nhiều lớp:** kiểm tra reload metric/runtime, <code>/api/v1/status/config</code>, Status → Targets, Rules, PromQL, cảnh báo và Grafana.
8. **Hoàn tất hoặc khôi phục:** nếu thất bại, trả file trên disk về bản hợp lệ, chạy lại promtool rồi reload. Không chỉ chấp nhận việc server tạm còn sống với config cũ.

### Một checklist ngắn sau mỗi lần thay đổi

| Câu hỏi | Bằng chứng |
|---|---|
| Đây đúng instance cần sửa? | URL/replica, flags, process, container/pod |
| File mà server đọc đã đúng? | <code>--config.file</code> và nội dung file tại runtime |
| File/rules có hợp lệ? | Exit code <code>promtool</code> |
| Reload đã thực hiện và thành công? | Log + metric success + last success time |
| Cấu hình mới đã có hiệu lực? | <code>/api/v1/status/config</code> cho thấy thay đổi cần thiết |
| Target và rule đã hoạt động? | Targets/Rules, <code>up</code>, dữ liệu PromQL |
| Dữ liệu có ý nghĩa và chi phí hợp lý? | Nhãn đúng, cardinality, query và dashboard |
| File trên disk vẫn hợp lệ để restart? | Kiểm tra lại config sau rollback/chỉnh sửa |

## 12. Các tình huống chẩn đoán thực tế

| Hiện tượng | Có thể là gì? | Hành động xác minh |
|---|---|---|
| File đã chỉnh nhưng <code>/status/config</code> vẫn cũ | Sửa nhầm file hoặc chưa reload | So <code>--config.file</code>, mount, log, reload metric |
| <code>promtool</code> lỗi và reload metric bằng 0 | Cấu hình mới không hợp lệ | Đọc thông báo cụ thể, sửa YAML/rules, recheck rồi reload |
| Reload thành công nhưng target mới <code>DOWN</code> | DNS/TCP/HTTP/permission không phù hợp | Status → Targets, Last Error, thử kết nối từ network namespace Prometheus |
| Reload thành công nhưng không thấy target mới | Discovery chưa thấy, relabel drop hoặc xem sai instance | API config, Status → Service Discovery, Targets |
| Self-metrics Prometheus không thấy trong PromQL | Chưa self-scrape, job đổi nhãn hoặc scrape lỗi | Mở <code>/metrics</code> trực tiếp, kiểm tra <code>up</code> của chính Prometheus |
| Query vẫn thấy series từ rule đã xóa | Dữ liệu lịch sử trong TSDB hoặc lookback | Xem Rules hiện hành và thời gian mẫu mới |
| Runtime reload success là true nhưng Grafana không đổi | Dashboard dùng datasource/server khác hoặc query chưa cập nhật | Đối chiếu datasource, labels, range/step và server cụ thể |
| Sau restart Prometheus không lên | File lỗi đang nằm trên đĩa, dù trước đó reload sai không ảnh hưởng tiến trình cũ | Kiểm tra startup logs, chạy promtool trên file/mount hiện thời |
| Reload 200 nhưng cấu hình mong muốn vẫn không hiện | Reload được cấu hình **khác** với file đang chỉnh | Xác nhận file qua flags, kiểm tra nội dung snapshot /status/config |
| Thay tham số TSDB mà chỉ gửi SIGHUP | Tham số là CLI flag, không phải cấu hình YAML tương ứng | Xem <code>/api/v1/status/flags</code>, lên kế hoạch restart nếu cần |

**Đừng coi <code>/-/healthy</code> và <code>/-/ready</code> là bài kiểm thử cấu hình.** Healthy cho biết tiến trình đang đáp ứng health endpoint; ready cho biết sẵn sàng xử lý truy vấn theo tiêu chí của Prometheus. Chúng **không xác nhận** file mới đã áp dụng, các target đều UP hoặc rules đã trả kết quả đúng.

## 13. Bài tập tự kiểm chứng

**Bài 1 — Phân biệt ba trạng thái.** Một file <code>prometheus.yml</code> trên host đã được sửa nhưng API <code>/api/v1/status/config</code> vẫn hiển thị job cũ. Hãy nêu ba nguyên nhân: **sửa nhầm file/mount**, **chưa reload**, **reload bị lỗi**. Bạn phải kiểm tra từng nguyên nhân trước khi sửa PromQL.

**Bài 2 — Reload lỗi và startup lỗi.** Prometheus đang chạy với config A. Config B chứa <code>scrape_interval: definitely-not-a-duration</code>. Sau khi yêu cầu reload, A vẫn có thể hoạt động và success metric là 0. Nhưng khi tiến trình restart từ file B sai, **startup có thể thất bại**. Hãy giải thích vì sao “last good in memory” không phải bản sao dự phòng trên disk.

**Bài 3 — Xem config có hiệu lực.** Dùng <code>GET /api/v1/status/config</code> để đối chiếu xem <code>job_name: demo-extra</code> có mặt chưa. Dùng <code>GET /api/v1/status/flags</code> để kiểm tra <code>config.file</code>. Hai API trả lời **hai câu hỏi khác nhau**.

**Bài 4 — Tại sao config đúng mà up bằng 0?** Job <code>demo-extra</code> có target <code>localhost:9191</code>, không có service nghe cổng đó. <code>promtool check config</code> PASS, reload success = 1 nhưng <code>up=0</code>. Kết luận: **cấu hình hợp lệ, quá trình scrape không thành công**.

**Bài 5 — Theo dõi lần reload thất bại.** Hãy viết biểu thức:

~~~promql
prometheus_config_last_reload_successful == 0
~~~

Sau đó xác định hạn chế của nó: nếu metrics tự scrape của Prometheus **không có dữ liệu**, biểu thức không tự trở thành true. Cần thiết kế giám sát khả năng tự scrape và/hoặc từ hệ thống khác.

**Bài 6 — Checklist rollback.** Bạn được yêu cầu sửa một file rule lỗi trên production. Các bước hợp lý là: xác định đúng file tham chiếu → khôi phục bản rule tốt trên disk → <code>promtool check config</code> và <code>check rules</code> → reload → quan sát success metric/runtime → xác nhận API config, Rules và PromQL. Không dừng ở bước “hết thấy log lỗi”.

## 14. Tài liệu tham khảo chính thức

- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): cách Prometheus sử dụng file/flags, reload và hành vi khi cấu hình mới không hợp lệ.
- [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/status/config</code>, <code>/api/v1/status/flags</code>, <code>/api/v1/status/runtimeinfo</code>, Targets và Rules.
- [Prometheus – Management API](https://prometheus.io/docs/prometheus/latest/management_api/): <code>/-/reload</code>, <code>/-/healthy</code>, <code>/-/ready</code> và flag <code>--web.enable-lifecycle</code>.
- [Prometheus – promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): <code>check config</code>, <code>check rules</code>, tùy chọn kiểm tra và mã thoát.
- [Prometheus – Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): <code>--config.file</code>, các flags runtime và auto-reload ở phiên bản phù hợp.
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): kiểm tra và reload rule files.

**Kết luận:** đừng nhầm “file đã lưu” với “Prometheus đã áp dụng”. Trình tự đáng tin là **xác định đúng instance và file → promtool kiểm tra → reload có kiểm soát → quan sát metric/log runtime → đọc lại cấu hình đang load → kiểm tra Targets, Rules và PromQL**. Khi reload gặp cấu hình không hợp lệ, Prometheus không áp dụng thay đổi lỗi và tiến trình đang chạy thường tiếp tục với cấu hình hợp lệ trước đó; nhưng **file sai trên disk vẫn là rủi ro cho lần restart tiếp theo**. Xác minh được hai trạng thái *đang chạy* và *sẽ khởi động lại được* mới là hoàn thành thay đổi cấu hình.
