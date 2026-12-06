# Phân biệt cờ khởi động với cấu hình có thể nạp lại

## Mục tiêu bài học

Trong quá trình vận hành Prometheus, cùng là thao tác “đổi cấu hình” nhưng có thay đổi chỉ cần **nạp lại tệp YAML**, trong khi thay đổi khác bắt buộc **khởi động lại tiến trình**. Nhầm lẫn hai nhóm này có thể khiến scrape không chạy theo lịch mới, retention không đổi như mong muốn hoặc gián đoạn truy vấn vì restart không cần thiết.

Bài học thuộc chương **Cấu hình** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nằm trong lộ trình vận hành Prometheus từ scrape, discovery, relabeling và PromQL đến recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality.

Sau bài học, bạn có thể:

1. Nhận diện **cờ khởi động (command-line flags)** và **cấu hình runtime trong YAML**.
2. Xác định thay đổi nào có hiệu lực sau một lần **reload**, thay đổi nào yêu cầu **restart**.
3. Kiểm tra tệp cấu hình, nạp lại một cách có kiểm soát và xác nhận bản cấu hình mới đã được áp dụng.
4. Xử lý tình huống reload thất bại, thay đổi nhãn gây mất chuỗi metrics, hoặc flags không có hiệu lực.
5. Áp dụng quy trình thay đổi trong môi trường chạy bằng service, container hoặc Kubernetes.

## 1. Hai lớp cấu hình của Prometheus

Prometheus thường nhận cấu hình qua **hai lớp độc lập về cơ chế áp dụng**:

- **Cờ dòng lệnh:** được truyền khi tiến trình khởi động, chẳng hạn đường dẫn tệp cấu hình, địa chỉ lắng nghe HTTP, đường dẫn TSDB và chính sách retention. Đổi giá trị cờ phải cập nhật cách khởi chạy rồi **restart** tiến trình.
- **Tệp cấu hình YAML:** được trỏ tới bằng cờ `--config.file`. Tệp mô tả đối tượng scrape, discovery, relabeling, các khoảng thời gian mặc định, nơi gửi metrics từ xa, quy tắc và điểm nhận alert. Những phần cấu hình được hỗ trợ có thể **reload** mà không cần restart.

Hai lớp này có quan hệ với nhau: **flag `--config.file` chỉ định đọc tệp nào**, còn **nội dung của tệp đó** quyết định cách Prometheus vận hành nhiều chức năng sau khi khởi động. Đổi đường dẫn ở flag và sửa nội dung trong tệp hiện hành là hai thao tác khác nhau.

| Tiêu chí | Cờ khởi động | Tệp YAML có thể reload |
| --- | --- | --- |
| Nơi định nghĩa | Lệnh `prometheus ...`, unit systemd, tham số container/Pod | Tệp được trỏ tới bởi `--config.file` và tệp rules được tham chiếu |
| Thời điểm đọc | Khi tiến trình bắt đầu | Khi khởi động và mỗi lần reload thành công |
| Ví dụ | `--web.listen-address`, `--storage.tsdb.path`, `--storage.tsdb.retention.time`, `--agent` | `global.scrape_interval`, `scrape_configs`, `rule_files`, `alerting`, `remote_write` |
| Cách kích hoạt thay đổi | Restart hoặc thay thế tiến trình bằng cấu hình khởi động mới | Reload cấu hình qua cơ chế được bật và hỗ trợ |
| Rủi ro cần quản lý | Gián đoạn tiến trình, TSDB/WAL, thay đổi đường dẫn hoặc quyền lưu trữ | Lỗi cú pháp, target bị loại, label thay đổi, tắc remote write hoặc rules sai |

**Lưu ý về phiên bản:** Prometheus phát triển liên tục; tên flag, phạm vi được reload và cơ chế tự reload có thể khác giữa các phiên bản. Xem output `prometheus --version`, `prometheus --help` và tài liệu đúng phiên bản trước khi áp dụng vào production. Không nên giả định rằng việc lưu YAML đồng nghĩa Prometheus đang dùng YAML mới.

## 2. Cờ khởi động: các quyết định của vòng đời tiến trình

Ví dụ chạy Prometheus Server cho môi trường lab:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --storage.tsdb.retention.time=15d \
  --web.listen-address=127.0.0.1:9090 \
  --web.enable-lifecycle
~~~

Lệnh minh họa dùng cú pháp shell Unix/Linux. Trên Windows, Docker hoặc systemd, cách truyền tham số khác nhau nhưng **ý nghĩa flags không đổi**.

| Cờ | Tác dụng thực tế | Nếu sửa thì sao? |
| --- | --- | --- |
| `--config.file` | Chọn tệp YAML chính | Restart để thay **đường dẫn**; nội dung tệp đang chọn có thể reload |
| `--web.listen-address` | Chọn IP và cổng HTTP/PromQL API | Restart để đổi socket lắng nghe |
| `--web.external-url` | Đặt URL công khai khi chạy sau reverse proxy | Restart để đổi URL |
| `--web.enable-lifecycle` | Bật các endpoint quản trị vòng đời như `/-/reload` | Restart để bật/tắt |
| `--storage.tsdb.path` | Chọn vị trí dữ liệu cục bộ của Server mode | Restart; cần quản lý quyền và dữ liệu của thư mục |
| `--storage.tsdb.retention.time` | Giới hạn thời gian giữ dữ liệu TSDB cục bộ | Restart để thay giá trị |
| `--storage.tsdb.retention.size` | Giới hạn dung lượng giữ dữ liệu TSDB cục bộ | Restart để thay giá trị |
| `--query.max-concurrency` | Giới hạn số truy vấn chạy đồng thời | Restart để thay giá trị |
| `--log.level` | Điều chỉnh mức log của tiến trình | Restart để thay giá trị flag |
| `--agent` | Chạy Agent mode chuyên scrape và remote write | Restart; đổi chế độ còn phải thiết kế lại lưu trữ và truy vấn |

Chẳng hạn, thay `--storage.tsdb.retention.time=15d` thành `30d` trong manifest hoặc service unit **không thể áp dụng bằng POST `/-/reload`**. Phải cập nhật lệnh khởi động và restart/recreate tiến trình. Cần kiểm tra đủ dung lượng và phạm vi dữ liệu sau restart: đổi retention không khôi phục dữ liệu đã bị TSDB xóa.

Prometheus Server mode có TSDB cục bộ để phục vụ PromQL và recording/alerting rules. **Agent mode** giữ đường thu thập và chuyển tiếp bằng remote write nhưng không cung cấp truy vấn PromQL hoặc đánh giá rules cục bộ theo cách Server mode làm. Vì vậy không nên coi đổi `--agent` như thay một thông số scrape thông thường.

## 3. YAML runtime: scrape, rules, alerting và remote write

Giả sử tệp `/etc/prometheus/prometheus.yml` có nội dung sau:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    environment: lab
    cluster: training-01

rule_files:
  - /etc/prometheus/rules/checkout.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: checkout
    metrics_path: /metrics
    scrape_interval: 20s
    static_configs:
      - targets:
          - "checkout-1.internal:9100"
          - "checkout-2.internal:9100"
        labels:
          team: payments
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop
~~~

Ví dụ này có các chi tiết cần hiểu:

- `global.scrape_interval` đặt mặc định 15 giây; job `checkout` ghi đè bằng 20 giây, còn job `prometheus` dùng mặc định.
- `scrape_timeout` phải phù hợp chu kỳ scrape; ở ví dụ, 10 giây ngắn hơn cả hai interval.
- `rule_files` liệt kê tệp rules. Khi chỉnh nội dung rules, cần bảo đảm Prometheus nạp lại cấu hình/rules theo cơ chế triển khai hiện có.
- `static_configs` chỉ định target và nhãn cố định. Với `kubernetes_sd_configs`, `consul_sd_configs`, `file_sd_configs` và các kiểu discovery được hỗ trợ, target có thể thay đổi liên tục theo nguồn discovery.
- `metric_relabel_configs` ở job `checkout` loại bỏ những sample có tên bắt đầu bằng `debug_` **trước khi ingest**. Điều này giảm series lưu trữ, nhưng các metrics bị loại sẽ không còn sẵn cho PromQL, recording rules hoặc remote write từ dữ liệu đã bị lọc.

Một recording/alerting rule tham chiếu trong `rule_files` có thể là:

~~~yaml
groups:
  - name: checkout-availability
    interval: 30s
    rules:
      - record: checkout:up:ratio
        expr: avg(up{job="checkout"})
      - alert: CheckoutScrapeFailing
        expr: up{job="checkout"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được {{ $labels.instance }}"
~~~

Đây là ví dụ về **cú pháp**, không phải bộ cảnh báo đầy đủ cho production. Cảnh báo `up == 0` chỉ thấy các target vẫn tồn tại trong dữ liệu nhưng scrape lỗi; nếu target biến mất khỏi discovery, cần thêm kiểm tra expected targets, `absent()` hoặc giám sát discovery phù hợp. Recording rule `avg(up)` cũng chỉ là chỉ số **sức khỏe scrape**, không đại diện đầy đủ cho mức đáp ứng SLO của dịch vụ.

Các khối YAML khác thường được reload gồm:

| Phần cấu hình | Tác dụng | Điều phải xác nhận sau reload |
| --- | --- | --- |
| `scrape_configs` | Targets, interval, path, auth, TLS, discovery | Target mong muốn xuất hiện; `up` và số sample hợp lý |
| `relabel_configs` | Chuyển đổi nhãn hoặc lọc target trước scrape | Không làm mất target hoặc biến đổi nhãn ngoài ý muốn |
| `metric_relabel_configs` | Chuyển đổi/lọc sample trước ingest | Metrics quan trọng cho SLO, alerts vẫn còn |
| `rule_files`, `global.evaluation_interval` | Nạp và đánh giá rules theo chu kỳ | Rules hợp lệ, group đang đánh giá, không có lỗi query |
| `alerting.alertmanagers` | Chỉ định nơi gửi cảnh báo | Alert được định tuyến đúng Alertmanager |
| `remote_write` | Gửi metrics đến backend từ xa | Không có backlog kéo dài, backend nhận dữ liệu mong đợi |
| `remote_read` | Kết nối backend đọc dữ liệu tương thích | Truy vấn hoạt động, hiệu năng và quyền truy cập đúng |

**Điểm dễ nhầm về discovery:** cập nhật **nội dung tệp** mà `file_sd_configs` theo dõi có thể được phát hiện tự động theo cơ chế file discovery, không nhất thiết phải reload cả `prometheus.yml`. Nhưng đổi **cấu hình `file_sd_configs`** trong YAML chính vẫn cần được nạp lại. Các nguồn discovery khác cũng có vòng đời cập nhật riêng; phải phân biệt **discovery refresh** với **configuration reload**.

## 4. Reload hoạt động như thế nào?

Khi yêu cầu reload, Prometheus đọc lại tệp cấu hình hiện được trỏ tới bởi `--config.file`, phân tích và kiểm tra nội dung, rồi áp dụng các phần hỗ trợ nạp lại nếu hợp lệ. Một số thành phần có thể được thiết lập lại trong quá trình áp dụng, nên reload tuy tránh restart cả tiến trình vẫn có thể tác động ngắn hạn đến scrape, rules hoặc remote write. Với lỗi cấu hình được phát hiện, Prometheus báo reload thất bại; không xem nội dung mới là đã được áp dụng chỉ vì lệnh được gửi.

Hai cách kích hoạt thủ công thường gặp:

**Cách A: tín hiệu SIGHUP trên hệ điều hành hỗ trợ**

~~~bash
# Ví dụ Linux: thay <PID> bằng PID thực tế của tiến trình prometheus.
kill -HUP <PID>
~~~

**Cách B: HTTP lifecycle endpoint**

~~~bash
# Chỉ hoạt động khi tiến trình đã được chạy với --web.enable-lifecycle.
curl --fail --silent --show-error \
  --request POST \
  http://127.0.0.1:9090/-/reload
~~~

SIGHUP là cơ chế của môi trường Unix/Linux; không thể mặc định dùng lệnh này trên Windows. Trong container/Kubernetes, dùng cơ chế tín hiệu hoặc HTTP thích hợp với process namespace, network và quyền vận hành. **HTTP reload cần được bảo vệ**: đặt Prometheus sau mạng quản trị, xác thực/reverse proxy hoặc ràng buộc loopback phù hợp. Flag `--web.enable-lifecycle` cũng mở tính năng vòng đời khác, nên không nên bật endpoint này ra Internet công khai.

Một số bản phát hành và công cụ triển khai có cơ chế tự động quan sát thay đổi tệp rồi reload. Không dựa vào điều đó nếu chưa kiểm tra phiên bản, flags và công cụ reloader đang chạy. Để xác minh chắc chắn, hãy kiểm tra **thời điểm reload và trạng thái reload**, thay vì chỉ nhìn file trên đĩa.

### Cách xác nhận Prometheus thực sự dùng cấu hình mới

Prometheus xuất các metric tự giám sát, trong đó thường có:

~~~promql
# 1 khi lần reload gần nhất thành công, 0 khi thất bại.
prometheus_config_last_reload_successful

# Unix timestamp của lần reload cấu hình thành công gần nhất.
prometheus_config_last_reload_success_timestamp_seconds
~~~

Có thể dùng chúng cùng **Status → Configuration**, **Status → Targets**, trang Rules và logs của tiến trình để đối chiếu. Nếu đổi target, xác nhận target mới được phát hiện và scrape; nếu đổi rules, xác nhận group/rule có trong trang Rules; nếu đổi remote write, kiểm tra hàng đợi và backend. Việc metric báo lần reload gần nhất thành công **không tự chứng minh mọi thay đổi nghiệp vụ đều đúng**.

## 5. Quy trình thay đổi YAML an toàn

Ví dụ cần bổ sung `checkout-3.internal:9100` vào job `checkout`. Quy trình vận hành nên gồm các bước sau:

1. **Xác định nơi có hiệu lực:** kiểm tra tên tệp thực sự được tham chiếu bởi `--config.file`, bản cấu hình hiện hành và các tệp rule liên quan. Trong môi trường container, đường dẫn bên trong container có thể khác đường dẫn trên host.
2. **Chuẩn bị thay đổi:** thêm target hoặc điều chỉnh relabeling, kiểm tra nhãn `job`, `instance`, `route`, `status_code` và các nhãn được dùng trong dashboard/rules.
3. **Kiểm tra trước khi áp dụng:** dùng `promtool` có phiên bản tương thích với Prometheus đang chạy.
4. **Reload:** dùng tín hiệu, HTTP hoặc cơ chế reloader đã thiết lập.
5. **Đọc kết quả và quan sát:** kiểm tra logs, metric reload, danh sách Targets, `up`, số series, rules và remote write.
6. **Nếu xảy ra lỗi:** khôi phục bản YAML hợp lệ trước đó rồi reload lại; xác nhận hệ thống quay về trạng thái mong muốn.

Lệnh kiểm tra:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/checkout.yml
~~~

`promtool check config` kiểm tra cấu hình Prometheus và có thể phát hiện nhiều lỗi ở tệp rule tham chiếu. `promtool check rules` giúp kiểm tra độc lập tệp rules đang chỉnh. Kiểm tra cú pháp thành công vẫn **không thay thế** việc xác minh target thực sự truy cập được, backend remote write chấp nhận mẫu, nhãn còn phù hợp hay PromQL phản ánh đúng ý định.

Sau khi reload, các truy vấn cơ bản để đối chiếu là:

~~~promql
# Kiểm tra scrape của từng instance trong job.
up{job="checkout"}

# Xác định số chuỗi đang tồn tại cho job trong kết quả up.
count(up{job="checkout"})

# Kiểm tra mức series hiện tại của head TSDB (Server mode).
prometheus_tsdb_head_series
~~~

Nếu có 3 target mong đợi mà chỉ thấy 2 series `up`, cần kiểm tra discovery và relabeling, không thể kết luận “target thứ ba đang up = 0”. Giá trị `up = 0` chỉ xuất hiện đối với target đã được Prometheus biết đến nhưng scrape không thành công. Với thay đổi metric relabeling, kiểm tra các metric được giữ lại theo từng job và instance.

## 6. Quy trình thay đổi flags cần restart

Giả sử cần chuyển từ retention 15 ngày sang 30 ngày và chuyển Prometheus sang cổng 9091. Đây là thay đổi **flags**:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --storage.tsdb.retention.time=30d \
  --web.listen-address=127.0.0.1:9091
~~~

Để có hiệu lực, cần thay lệnh khởi chạy trong service manager/manifest và **restart hoặc recreate** tiến trình. Hãy kiểm tra các điều kiện trước khi thao tác:

- Dung lượng đĩa phù hợp với retention và cardinality thực tế. Retention dài hơn có thể tăng dung lượng; không có khả năng khôi phục block đã bị xóa.
- Đường dẫn TSDB và volume giữ nguyên nếu muốn tiếp tục dùng dữ liệu cũ; không vô tình khởi tạo thư mục trống hoặc gắn sai quyền.
- Grafana, reverse proxy, health check, firewall và scraper khác có đang phụ thuộc cổng 9090 không; các thành phần đó cần cập nhật theo.
- Triển khai có bản dự phòng/HA không; kiểm tra tác động của khoảng downtime, WAL replay và lịch đánh giá rules sau khi tiến trình trở lại.
- Nếu có remote write, xác minh queue gửi lại backlog và backend không thiếu mẫu kéo dài sau restart.

Khi chạy bằng Kubernetes, các flags thường nằm ở `args` trong Pod template của Deployment/StatefulSet. Thay `args` dẫn đến việc tạo Pod mới theo cơ chế rollout của controller; chỉnh riêng ConfigMap chứa YAML chưa chắc làm process restart. Nếu ConfigMap được mount bằng `subPath`, các thay đổi cũng có thể không xuất hiện tự động trong file đã mount: hãy xác nhận cơ chế cập nhật volume và reloader thực tế.

Trong một số môi trường, chart/operator sinh `prometheus.yml` từ custom resources. Khi đó **nguồn cấu hình cần sửa là cấu hình quản lý bởi chart/operator**, thay vì sửa trực tiếp tệp đã sinh trong container rồi để lần reconcile tiếp theo ghi đè.

## 7. Tình huống thực hành: quyết định reload hay restart

| Yêu cầu thay đổi | Hành động phù hợp | Cách kiểm chứng sau đó |
| --- | --- | --- |
| Đổi scrape interval của job checkout từ 20s thành 30s | Sửa YAML, kiểm tra, reload | Target mới scrape theo interval mong muốn; kiểm tra độ mới mẫu |
| Thêm hoặc bỏ target trong `static_configs` | Sửa YAML, kiểm tra, reload | Targets và `up` phản ánh tập target mong đợi |
| Đổi nhãn `route` bằng `metric_relabel_configs` | Sửa YAML, kiểm tra, reload | PromQL, dashboard, alert và cardinality còn phù hợp |
| Đổi biểu thức recording rule, thời gian `for` của alert | Sửa rule file, kiểm tra, reload | Trạng thái rules, query result và alert phản ánh logic mới |
| Thay endpoint `remote_write` | Sửa YAML, kiểm tra, reload | Backend đích nhận samples, queue không tích backlog |
| Đổi `--storage.tsdb.retention.time` | Đổi flag, restart | Flags tiến trình mới và retention/đĩa hợp lý |
| Đổi `--web.listen-address` | Đổi flag, restart | API và Grafana truy cập được địa chỉ mới |
| Bật `--web.enable-lifecycle` | Đổi flag, restart | Có thể POST `/-/reload` qua đường quản trị được bảo vệ |
| Đổi tệp được theo dõi bởi `file_sd_configs` mà không đổi cấu hình job | Để file discovery cập nhật theo cơ chế của nó | Danh sách Targets phản ánh tệp discovery mới |
| Đổi Server mode sang Agent mode | Thiết kế lại luồng dữ liệu, đổi flag, restart | Agent gửi remote write; query/rules do hệ thống ngoài đảm nhiệm |

### Ví dụ A — Reload báo lỗi cú pháp

Bạn chỉnh `scrape_configs` nhưng indent YAML sai. Khi `promtool check config` báo lỗi, dừng trước khi reload và sửa ngay. Nếu chỉ phát hiện sau khi gọi reload, xem log lỗi, sửa hoặc khôi phục YAML đã biết hợp lệ, yêu cầu reload lại, rồi kiểm tra `prometheus_config_last_reload_successful`. Không đánh dấu thành công chỉ vì endpoint đã nhận HTTP request.

### Ví dụ B — Reload thành công, biểu đồ lại trống

Bạn thay nhãn `service` thành `app` bằng relabeling. Prometheus có thể reload thành công, nhưng truy vấn Grafana `sum by (service) (...)` không còn tạo ra kết quả như kỳ vọng; các time series mới mang bộ nhãn khác. Cần đối chiếu cấu trúc nhãn trong PromQL, cập nhật dashboard/rules và xem xét ảnh hưởng đến các chuỗi cũ trong phạm vi retention. Đây là lỗi **ngữ nghĩa của cấu hình**, không phải lỗi cú pháp.

### Ví dụ C — Đổi retention trong YAML mà vẫn giữ 15 ngày

Bạn thêm `retention: 30d` tùy ý dưới `global`. Đây không phải trường YAML Prometheus hợp lệ cho TSDB retention. `promtool` sẽ giúp phát hiện trường không hợp lệ. Giá trị cần đổi là flag khởi động tương ứng, rồi restart và xác minh. Không suy đoán rằng mọi tùy chọn vận hành đều có thể đưa vào YAML.

## 8. Những điểm cần giám sát sau mỗi lần thay đổi

Một thay đổi nhỏ về scrape/discovery/nhãn đôi khi làm số series tăng gấp nhiều lần. Ví dụ thêm `user_id` vào metrics theo request sẽ gây cardinality lớn dù YAML nạp lại hoàn toàn hợp lệ. Khi đổi cấu hình, hãy nhìn cả:

- **Độ bao phủ:** target thực sự được phát hiện, `up`, lỗi scrape, số sample lấy được và samples bị loại.
- **Chất lượng truy vấn:** PromQL, recording rules, alerting rules, SLI/SLO và Grafana dashboards còn có số liệu đúng ngữ nghĩa.
- **Tài nguyên:** số active series, tốc độ ingest, CPU/RAM, kích thước WAL/TSDB, thời gian đánh giá rule và truy vấn.
- **Remote write:** độ trễ, queue/backlog, lỗi gửi, retries, cấu hình nhãn và tính tương thích của backend.
- **An toàn vận hành:** thông tin xác thực trong config nên dùng cơ chế secret thích hợp và phân quyền tệp; hạn chế endpoint lifecycle; giữ đường rollback đã kiểm chứng.

Ngoài ra, cần phân biệt **reload Prometheus** với thay đổi cấu hình của **Alertmanager** và **Grafana**: mỗi thành phần có cơ chế cấu hình, reload và triển khai riêng. Reload Prometheus không mặc nhiên cập nhật cấu hình nội bộ của những sản phẩm đó.

## 9. Bài tập tự kiểm tra

**Bài 1.** Bạn đổi `scrape_interval: 15s` thành `30s` trong `prometheus.yml` và đã chạy `promtool check config` thành công. Sau đó đồ thị vẫn có sample cách nhau 15 giây. Bạn phải xác minh gì?

**Gợi ý:** xác minh process đang dùng đúng tệp qua `--config.file`; cấu hình có được reload chưa; job có `scrape_interval` riêng ghi đè mặc định không; và xem target/scrape thực tế.

**Bài 2.** Bạn cần giảm thời gian lưu TSDB cục bộ từ 30 ngày còn 7 ngày, nhưng không muốn mất các dữ liệu chưa được sao lưu. Có thể dùng HTTP reload để giải quyết ngay không?

**Gợi ý:** retention là flag khởi động. Lập kế hoạch bảo vệ dữ liệu trước khi đổi flag và restart; retention ngắn hơn có thể khiến dữ liệu cũ bị xóa theo chính sách mới.

**Bài 3.** Bạn thấy `prometheus_config_last_reload_successful == 1` nhưng `up{job="checkout"}` không còn series nào. Vì sao?

**Gợi ý:** reload thành công chỉ có nghĩa cấu hình được chấp nhận. Target có thể bị discovery hoặc relabeling loại bỏ, hoặc job/label bị đổi. Kiểm tra Targets, nhãn đang hiện diện và nguồn discovery.

**Bài 4.** Một đội thay đổi `--web.enable-lifecycle` trong file service unit rồi ngay lập tức gửi `POST /-/reload`, nhưng nhận lỗi. Lỗi nằm ở đâu?

**Gợi ý:** flag chỉ được đọc khi tiến trình bắt đầu. Cần restart service đúng cách, bảo vệ endpoint quản trị, sau đó mới dùng HTTP reload cho các thay đổi YAML.

## 10. Checklist áp dụng

- [ ] Biết phiên bản Prometheus và lệnh khởi chạy thực tế.
- [ ] Phân loại thay đổi là **flags phải restart**, **YAML cần reload** hay **dữ liệu của discovery được cập nhật riêng**.
- [ ] Sao lưu hoặc lưu trong version control bản cấu hình trước thay đổi.
- [ ] Kiểm tra YAML với `promtool check config` và rule files với `promtool check rules`.
- [ ] Đã kích hoạt reload hoặc restart qua cơ chế phù hợp với môi trường.
- [ ] Đọc kết quả reload, logs và trạng thái Targets/Rules thay vì chỉ quan sát mã trả về của lệnh.
- [ ] Xác nhận `up`, nhãn, số series, query và alert quan trọng.
- [ ] Với remote write, xác nhận backend nhận dữ liệu và queue không tồn đọng kéo dài.
- [ ] Với restart, kiểm tra TSDB path, retention, endpoint, quyền truy cập và ảnh hưởng HA.
- [ ] Có khả năng rollback được kiểm chứng nếu thay đổi không đạt mục tiêu.

**Điểm cần ghi nhớ:** sự khác nhau giữa reload và restart xuất phát từ **nơi tham số được khai báo và vòng đời áp dụng của nó**. Dùng YAML cho công việc scrape/discovery/relabeling/rules/remote write có thể nạp lại; dùng flags cho những đặc điểm của tiến trình, HTTP listener và TSDB cần restart. Muốn vận hành an toàn, phải **kiểm tra trước, kích hoạt đúng cơ chế và xác nhận bằng dữ liệu sau thay đổi**.

## Tài liệu tham khảo

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Getting started và reload configuration](https://prometheus.io/docs/prometheus/latest/getting_started/)
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
