# Thiết lập global và ghi đè ở từng scrape job

## 1. Tại sao cần phân biệt cấu hình toàn cục và cấu hình theo job?

Trong Prometheus, các nguồn cung cấp metric (ứng dụng, exporter, dịch vụ hệ thống) có đặc điểm khác nhau. Một API phục vụ hàng nghìn request mỗi giây có thể cần được thu thập thường xuyên để giám sát độ trễ và tỷ lệ lỗi; một exporter báo trạng thái cơ sở dữ liệu có thể thay đổi chậm hơn hoặc cần thêm thời gian để phản hồi. Nếu mọi nguồn đều dùng cùng một chu kỳ scrape và cùng một timeout, hệ thống có thể vừa bỏ lỡ tín hiệu quan trọng vừa tiêu tốn tài nguyên không cần thiết.

Prometheus giải quyết bài toán này bằng hai phạm vi cấu hình:

- **`global`:** đặt các giá trị mặc định áp dụng cho nhiều phần của cấu hình Prometheus, nổi bật là chu kỳ scrape, thời gian chờ scrape và chu kỳ đánh giá rules.
- **`scrape_configs`:** định nghĩa từng *scrape job*, gồm các target cần lấy metric và những tùy chọn riêng của job. Một số tùy chọn tại đây có thể **ghi đè (override)** giá trị mặc định từ `global`.

Bài học thuộc chương **Cấu hình** của module **OBSERVABILITY_METRICS_PROMETHEUS**, hướng tới vận hành Prometheus từ scrape, discovery, relabeling, PromQL, recording/alerting rules đến TSDB và tích hợp Grafana. Trọng tâm ở đây là xác định **giá trị cấu hình có hiệu lực** cho từng job; hiểu đúng điều này là tiền đề để điều chỉnh độ chi tiết dữ liệu và khối lượng thu thập khi số target tăng.

Sau bài này, bạn có thể đọc một file `prometheus.yml`, xác định các job dùng mặc định hay override, phát hiện cấu hình sai giữa interval và timeout, chỉnh sửa an toàn và kiểm tra kết quả chạy thực tế.

## 2. Ba phạm vi cần phân biệt

Một cấu hình Prometheus phổ biến có dạng:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ['localhost:9090']

  - job_name: checkout-api
    scrape_interval: 10s
    scrape_timeout: 5s
    static_configs:
      - targets: ['checkout-1:8080', 'checkout-2:8080']
```

Đọc ví dụ từ trên xuống:

1. `global.scrape_interval: 30s` đặt nhịp mặc định là **30 giây**.
2. Job `prometheus` không khai báo `scrape_interval` hoặc `scrape_timeout`, nên dùng **30 giây / 10 giây** từ `global`.
3. Job `checkout-api` khai báo cả hai trường, nên sử dụng **10 giây / 5 giây**, thay cho mặc định.
4. `evaluation_interval: 30s` điều khiển thời gian Prometheus đánh giá recording rules và alerting rules; nó **không có nghĩa mọi job đều scrape 30 giây**.

```mermaid
flowchart TD
    G[global<br/>scrape_interval: 30s<br/>scrape_timeout: 10s<br/>evaluation_interval: 30s]
    G -->|mặc định nếu job không khai báo| P[job: prometheus<br/>scrape: 30s<br/>timeout: 10s]
    G -->|job khai báo ghi đè| A[job: checkout-api<br/>scrape: 10s<br/>timeout: 5s]
    G -->|đánh giá rules| R[Recording / Alerting rules<br/>chu kỳ mặc định 30s]
    P --> T1[localhost:9090]
    A --> T2[checkout-1:8080]
    A --> T3[checkout-2:8080]
```

**Phân biệt job và target:** một job là nhóm target dùng chung các tham số scrape của job. Trong ví dụ, `checkout-api` là một job nhưng có hai target. Mặc định, cả hai target nhận cùng interval và timeout. Những trường `labels` trong `static_configs` là nhãn dữ liệu/target, **không phải** cú pháp thay thế `scrape_interval` của job.

### 2.1. Thứ tự ưu tiên

Với các trường cho phép ghi đè trong `scrape_configs`:

```text
Giá trị khai báo trực tiếp trong scrape job
    ↓ nếu không có
Giá trị khai báo trong global
    ↓ nếu không có
Giá trị mặc định tích hợp của Prometheus
```

Điều này áp dụng **theo từng trường**, không phải toàn bộ cấu hình. Ví dụ job chỉ khai báo `scrape_interval: 15s` vẫn nhận `scrape_timeout` từ `global` nếu không tự khai báo timeout.

Một ngoại lệ nâng cao cần biết: Prometheus hỗ trợ những nhãn nội bộ như `__scrape_interval__` và `__scrape_timeout__` được thay đổi bằng **target relabeling** để tùy biến theo target. Cơ chế này dùng khi có nhu cầu đặc biệt; phần còn lại của bài tập trung vào cách cấu hình rõ ràng, phổ biến nhất là `global` và `scrape_configs`.

## 3. Các thiết lập quan trọng trong `global`

| Trường | Ý nghĩa | Mặc định tích hợp nếu không khai báo | Có thể ghi đè ở `scrape_configs`? |
| --- | --- | --- | --- |
| `scrape_interval` | Khoảng thời gian mặc định giữa các lần scrape của target | `1m` | **Có**, cùng tên trường |
| `scrape_timeout` | Thời gian chờ tối đa cho một lần scrape | `10s` | **Có**, cùng tên trường |
| `evaluation_interval` | Khoảng thời gian mặc định đánh giá recording/alerting rules | `1m` | **Không**; đây không phải thuộc tính scrape job |
| `external_labels` | Nhãn bổ sung khi giao tiếp với hệ thống ngoài như federation, remote storage hoặc Alertmanager | Không có tập nhãn cố định | **Không** theo cách override job; có phạm vi sử dụng khác nhãn target |
| `scrape_protocols` | Thứ tự những định dạng/protocol có thể thương lượng khi scrape | Phụ thuộc phiên bản và tùy chọn histogram | **Có**, khi job khai báo danh sách riêng |

Các mặc định trên mô tả cấu hình Prometheus phổ biến theo tài liệu chính thức; khi chạy một phiên bản cụ thể, nên kiểm tra tài liệu tương ứng với phiên bản đang dùng.

### 3.1. `scrape_interval`: tần suất thu thập

`scrape_interval: 30s` có nghĩa Prometheus lên lịch scrape mỗi target theo chu kỳ 30 giây. Đây **không** phải lệnh cho ứng dụng tạo một sự kiện mới mỗi 30 giây, cũng không phải số giây dữ liệu được giữ lại trong TSDB.

Đối với counter như `http_requests_total`, exporter trả về giá trị tích lũy hiện có tại lúc scrape. PromQL có thể dùng `rate(http_requests_total[5m])` để ước lượng tốc độ tăng. Interval ngắn thường giúp có nhiều điểm đo hơn, nhưng làm tăng số lần gọi HTTP và số mẫu có thể ghi vào TSDB. Interval dài tiết kiệm tài nguyên hơn, đổi lại độ phân giải thấp hơn.

### 3.2. `scrape_timeout`: giới hạn thời gian chờ

`scrape_timeout` là thời gian Prometheus chờ cho một lần scrape trước khi coi thao tác đó thất bại. Điều kiện quan trọng:

**Timeout có hiệu lực không được lớn hơn scrape interval có hiệu lực.**

Ví dụ cấu hình sau **không hợp lệ**:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 20s

scrape_configs:
  - job_name: fast-api
    scrape_interval: 10s
    static_configs:
      - targets: ['fast-api:8080']
```

Job `fast-api` kế thừa timeout **20 giây** nhưng lại scrape mỗi **10 giây**. Sửa bằng cách đặt `scrape_timeout: 5s` ngay trong job, hoặc điều chỉnh lại cấu hình toàn cục sao cho mọi job đều hợp lệ. Không nên đơn giản tăng timeout để che giấu một exporter thường xuyên quá chậm; cần kiểm tra `scrape_duration_seconds`, tải hệ thống và cách exporter truy vấn nguồn dữ liệu.

### 3.3. `evaluation_interval`: nhịp đánh giá rule

Recording rules và alerting rules thường được Prometheus đánh giá định kỳ theo `global.evaluation_interval`. Khoảng này không quyết định nhịp scrape của từng target. Một **rule group** cũng có thể khai báo `interval` riêng trong định nghĩa rule group; đây là cơ chế của rule, không phải ghi đè qua `scrape_configs`.

Ví dụ: API scrape 10 giây nhưng rules mặc định đánh giá 30 giây. Khi đó mẫu mới có thể được thu thập vài lần giữa hai kỳ đánh giá rule. Ngược lại, nếu rule đánh giá nhanh hơn scrape, nhiều lần đánh giá có thể sử dụng cùng những mẫu gần nhất. Cả hai khoảng thời gian phải được lựa chọn dựa trên mục tiêu giám sát và mức chấp nhận trễ cảnh báo.

### 3.4. `external_labels`: phạm vi khác với nhãn của target

```yaml
global:
  external_labels:
    cluster: prod-a
    replica: prometheus-1
```

Các nhãn này giúp hệ thống ngoài phân biệt dữ liệu/alert từ các Prometheus khác nhau, nhất là khi tổng hợp nhiều cụm hoặc nhiều replica. Chúng **không mặc nhiên được gắn như nhãn nội bộ vào mọi series khi truy vấn PromQL cục bộ**. Để phân loại target theo nhóm nghiệp vụ trong dữ liệu được scrape, thường sử dụng nhãn từ service discovery, `static_configs.labels` hoặc `relabel_configs`.

## 4. Ví dụ cấu hình hoàn chỉnh với ba scrape job

Giả sử hệ thống cần giám sát Prometheus, hai instance `checkout` và một database exporter. File minh họa `prometheus.yml`:

```yaml
global:
  # Mặc định cho các job không tự khai báo
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-a
    replica: prom-1

scrape_configs:
  # Job 1: dùng mặc định global
  - job_name: prometheus
    static_configs:
      - targets: ['localhost:9090']

  # Job 2: API cần độ phân giải cao hơn
  - job_name: checkout-api
    scrape_interval: 10s
    scrape_timeout: 5s
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets: ['checkout-1:8080', 'checkout-2:8080']
        labels:
          service: checkout
          environment: production

  # Job 3: exporter cần thời gian phản hồi dài hơn
  - job_name: database-exporter
    scrape_interval: 1m
    scrape_timeout: 20s
    static_configs:
      - targets: ['db-exporter:9104']
```

Các hostname và port chỉ nhằm minh họa; môi trường thực tế phải có endpoint cung cấp metric và kết nối mạng phù hợp. Khi không khai báo `scheme` và `metrics_path`, giá trị mặc định của scrape job lần lượt là **`http`** và **`/metrics`**.

### 4.1. Tính giá trị có hiệu lực

| Job | Số target | Interval thực tế | Timeout thực tế | Nguồn giá trị |
| --- | ---: | --- | --- | --- |
| `prometheus` | 1 | `30s` | `10s` | Kế thừa `global` cả hai trường |
| `checkout-api` | 2 | `10s` | `5s` | Job ghi đè cả hai trường |
| `database-exporter` | 1 | `1m` | `20s` | Job ghi đè cả hai trường |

Tất cả các job trên cùng nằm trong một Prometheus có nhịp mặc định đánh giá rules **30 giây**. `external_labels` được sử dụng trong các đường giao tiếp ra bên ngoài theo vai trò của nó; nó không khiến một job scrape nhanh hoặc chậm hơn.

### 4.2. Ghi đè từng phần

Cấu hình dưới đây hợp lệ khi timeout toàn cục bằng 10 giây:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: inventory-api
    scrape_interval: 15s
    static_configs:
      - targets: ['inventory:8080']
```

Job `inventory-api` scrape **15 giây** và kế thừa timeout **10 giây**. Thêm `scrape_interval` vào job **không tự động điều chỉnh** `scrape_timeout`. Vì vậy sau khi đổi interval luôn kiểm tra lại cả hai giá trị.

### 4.3. Các tùy chọn riêng của job

Ngoài interval và timeout, một `scrape_config` có thể đặt các trường như:

| Trường | Vai trò trong scrape job | Lưu ý |
| --- | --- | --- |
| `job_name` | Tên nhận diện job, thường trở thành nhãn `job` của metric | Tên job cần phân biệt rõ, tránh khai báo trùng |
| `static_configs` | Danh sách target cố định và nhãn bổ sung | Phù hợp demo hoặc hạ tầng ít thay đổi |
| `metrics_path`, `scheme` | Đường dẫn HTTP và giao thức để lấy metric | Mặc định `/metrics`, `http`; đây không phải các trường mặc định trong `global` |
| `relabel_configs` | Thay đổi/lọc nhãn và target **trước** scrape | Có thể thay đổi địa chỉ, job label hoặc bỏ target |
| `metric_relabel_configs` | Thay đổi/lọc các series **sau** scrape và trước khi lưu | Không làm exporter ngừng sinh hoặc trả về metric đã bị lọc |
| `sample_limit`, `target_limit` | Các giới hạn bảo vệ khi thu thập | Cần chọn giá trị và xử lý lỗi theo cấu hình thực tế |

Việc đặt `metrics_path: /actuator/prometheus` cho một ứng dụng Spring Boot là một ví dụ về cấu hình **đường dẫn riêng của job**; endpoint này chỉ tồn tại khi ứng dụng đã bật exporter/Actuator tương ứng. Các job khác vẫn có thể dùng `/metrics`.

## 5. Chọn interval và timeout theo đặc tính workload

Không có một interval tối ưu cho tất cả hệ thống. Quyết định nên dựa vào tốc độ thay đổi chỉ báo, yêu cầu SLO/cảnh báo, thời gian phản hồi exporter và ngân sách tài nguyên.

| Loại workload (minh họa) | Khoảng thời gian có thể cân nhắc | Cần kiểm tra trước khi áp dụng |
| --- | --- | --- |
| API có SLO độ trễ và tỷ lệ lỗi nhạy | `10s`–`30s` | Tăng số mẫu/s, nhiều series và khả năng phát hiện biến động ngắn |
| Exporter hạ tầng phổ thông | `15s`–`60s` | Tải trên exporter và độ chi tiết cần cho dashboard |
| Exporter truy vấn nguồn chậm hoặc thông số ít thay đổi | `1m`–`5m` | Có bỏ lỡ biến động quan trọng hay không; timeout không vượt interval |

Các giá trị trên chỉ là **điểm khởi đầu minh họa**, không phải mặc định hoặc chuẩn bắt buộc. Ví dụ exporter mất 12 giây mỗi lần chạy sẽ không phù hợp với timeout 5 giây, bất kể API của nó quan trọng đến đâu. Cần đo thời gian scrape và tối ưu exporter trước khi tăng tần suất quá mức.

### 5.1. Ước lượng tải scrape

Nếu một job có `N` target, mỗi lần scrape tạo ra khoảng `S` mẫu được lưu và interval là `T` giây, tốc độ mẫu xấp xỉ:

```text
samples_per_second ≈ N × S / T
```

Ví dụ `checkout-api` có 100 target, mỗi target trả 3.000 mẫu/lần:

- Scrape mỗi `30s` → khoảng `100 × 3.000 / 30 = 10.000` mẫu/giây.
- Scrape mỗi `10s` → khoảng `100 × 3.000 / 10 = 30.000` mẫu/giây.

**Giảm interval xuống một phần ba có thể khiến tốc độ ghi mẫu tăng khoảng ba lần**, khi số target và series gần như không đổi. Công thức đơn giản này bỏ qua biến động số series, thất bại scrape, metric nội bộ và chi phí nén/index, nhưng đủ hữu ích khi dự tính tác động lên TSDB, bộ nhớ, CPU và remote write.

Cardinality phụ thuộc số tổ hợp nhãn, không trực tiếp phụ thuộc interval. Tuy nhiên interval ngắn khiến các series đó được lấy mẫu nhiều hơn. Đặc biệt, nhãn có giá trị động như `request_id` hoặc `user_id` còn làm bùng nổ số series, khiến vấn đề nghiêm trọng hơn rất nhiều.

### 5.2. Chọn cửa sổ PromQL phù hợp

Giả sử `checkout-api` scrape 10 giây và `database-exporter` scrape 1 phút. Biểu thức sử dụng range vector cần đủ mẫu để tính toán có ý nghĩa. Chẳng hạn:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

`rate()` cần các mẫu của counter trong cửa sổ để ước lượng tốc độ, có xử lý các counter reset nhận diện được. Cửa sổ quá ngắn so với interval có thể tạo kết quả rỗng hoặc dao động mạnh. Quy tắc kinh nghiệm thường dùng là chọn cửa sổ **ít nhất khoảng bốn lần interval** cho đồ thị `rate()`, sau đó cân nhắc độ mượt và thời gian phản ứng theo SLO. Quy tắc này là hướng dẫn thiết kế dashboard, không phải yêu cầu cú pháp của PromQL.

Đối với cảnh báo, còn phải tính cả chu kỳ đánh giá rule, khoảng `for` trong alerting rule nếu có và độ trễ dữ liệu. Alert không lập tức kích hoạt chỉ vì endpoint có một lần scrape bất thường.

## 6. Kiểm tra cấu hình và áp dụng thay đổi

### 6.1. Kiểm tra cú pháp và tính hợp lệ

Trước khi áp dụng file cấu hình:

```bash
promtool check config prometheus.yml
```

Lệnh trên kiểm tra cấu hình theo công cụ `promtool` của Prometheus. Cần chạy bằng phiên bản công cụ tương thích với Prometheus triển khai. Một lỗi như `scrape_timeout` lớn hơn `scrape_interval`, tên job trùng hoặc trường không hợp lệ có thể khiến cấu hình bị từ chối. Nếu file tham chiếu rule file hay tài nguyên khác, bước kiểm tra có thể còn xác minh các phần liên quan đó.

**Ví dụ sửa lỗi kế thừa timeout:**

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 20s

scrape_configs:
  - job_name: fast-api
    scrape_interval: 10s
    scrape_timeout: 5s  # Sửa: override timeout để không vượt interval
    static_configs:
      - targets: ['fast-api:8080']
```

### 6.2. Reload thay vì khởi động lại khi phù hợp

Prometheus có thể nạp lại cấu hình trong lúc chạy. Hai cách phổ biến:

```bash
# Gửi SIGHUP cho tiến trình Prometheus (môi trường hỗ trợ tín hiệu Unix)
kill -HUP <prometheus-pid>

# Hoặc gửi POST nếu Prometheus được bật --web.enable-lifecycle
curl -X POST http://localhost:9090/-/reload
```

Chỉ gửi yêu cầu reload tới địa chỉ Prometheus có quyền truy cập phù hợp; endpoint lifecycle không nên để lộ ra mạng công cộng. Khi file mới không hợp lệ, Prometheus **không áp dụng cấu hình lỗi**, và cấu hình hợp lệ đang chạy tiếp tục được dùng. Trên một số nền tảng/kiểu triển khai, cách gửi tín hiệu hoặc cách quản lý reload có thể khác nhau. Các trường immutable ở command-line flag, chẳng hạn đường dẫn dữ liệu TSDB, cũng không được thay đổi chỉ bằng reload YAML.

### 6.3. Xác minh cấu hình đã có hiệu lực

Sau khi reload, kiểm tra theo trình tự:

1. Kiểm tra log của Prometheus và trạng thái reload. Metric nội bộ `prometheus_config_last_reload_successful` giúp biết lần reload gần nhất có thành công hay không (`1` là thành công).
2. Mở trang **Status → Configuration** hoặc endpoint API `/api/v1/status/config` để xem cấu hình Prometheus đang dùng, thay vì chỉ đọc file vừa sửa trên máy. Đừng chia sẻ cấu hình chứa thông tin nhạy cảm.
3. Mở **Status → Targets** để xác nhận các target thuộc đúng job, trạng thái scrape thành công và thời gian scrape.
4. Truy vấn metric scrape trong PromQL để nhận diện thất bại hoặc exporter chạy sát timeout.

```promql
# 1: scrape cuối cùng thành công; 0: thất bại
up{job="checkout-api"}
```

```promql
# Thời gian scrape gần nhất, đơn vị giây
scrape_duration_seconds{job="checkout-api"}
```

```promql
# Số mẫu quan sát trong lần scrape, theo target
scrape_samples_scraped{job="checkout-api"}
```

```promql
# Số mẫu còn lại sau metric relabeling
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

Trong giao diện biểu thức, chỉ nhập biểu thức PromQL **không kèm các dòng chú thích** nếu công cụ nhập liệu không hỗ trợ định dạng comment đó. Các giá trị `up`, duration và số mẫu giúp đánh giá scraper có hoạt động; chúng **không tự chứng minh chính xác một target đang chạy với interval nào**. Cần kết hợp với cấu hình đã nạp và thời điểm các mẫu được ghi nhận.

Một target biến mất khỏi service discovery có thể không còn series `up` hiện diện; điều này khác với một target vẫn được đăng ký nhưng có `up=0` vì scrape thất bại.

## 7. Các lỗi cấu hình hay gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Đổi `global.scrape_interval` nhưng API không thay đổi nhịp | Job API có `scrape_interval` riêng | Kiểm tra toàn bộ `scrape_configs` của job và giá trị cuối cùng |
| `promtool check config` báo interval/timeout không hợp lệ | Interval của job ngắn hơn timeout kế thừa | Đặt timeout phù hợp ở job hoặc điều chỉnh global |
| Rule đánh giá chậm hơn kỳ vọng dù API scrape nhanh | Nhầm `evaluation_interval` với scrape interval | Xem `global.evaluation_interval` và interval của rule group |
| Một job bị scrape lỗi, job khác bình thường | Timeout, endpoint hoặc xác thực/cấu hình mạng khác nhau | Kiểm tra `up`, scrape duration, target URL và log lỗi |
| Nhiều mẫu/CPU/đĩa tăng sau khi tăng tần suất | Tăng số lần scrape trên nhiều target, nhất là histogram nhiều bucket | Đo samples/s, số series và tối ưu interval, nhãn, exporter |
| Metric không xuất hiện dù `up=1` | Exporter không phát metric mong đợi hoặc metric bị lọc | Kiểm tra endpoint gốc và `metric_relabel_configs` |
| Không tìm thấy `external_labels` trong truy vấn PromQL cục bộ | Hiểu nhầm phạm vi nhãn khi giao tiếp hệ thống ngoài | Dùng nhãn target/series khi cần truy vấn cục bộ |

**Lưu ý khi thay đổi cấu hình động:** nếu một hệ thống dùng service discovery và target relabeling, target có thể bị loại hoặc bị đổi nhãn `job`/`instance` trước khi scrape. Ngoài ra, các nhãn nội bộ của Prometheus có thể ảnh hưởng cách tạo target. Khi kiểm tra tính kế thừa trong môi trường đó, cần nhìn cả cấu hình relabeling thay vì suy luận chỉ từ tên job.

## 8. Bài thực hành: xác định giá trị có hiệu lực

Cho cấu hình:

```yaml
global:
  scrape_interval: 45s
  scrape_timeout: 12s
  evaluation_interval: 1m

scrape_configs:
  - job_name: frontend
    static_configs:
      - targets: ['frontend:8080']

  - job_name: payments
    scrape_interval: 10s
    scrape_timeout: 4s
    static_configs:
      - targets: ['payments-1:8080', 'payments-2:8080']

  - job_name: reports-exporter
    scrape_interval: 2m
    static_configs:
      - targets: ['reports-exporter:9110']
```

Hãy tự trả lời trước khi xem đáp án:

1. Interval và timeout thực tế của từng job là bao nhiêu?
2. Có bao nhiêu target được cấu hình? Tổng số scrape/giây trung bình xấp xỉ là bao nhiêu nếu tất cả target còn hoạt động?
3. `evaluation_interval` có thay đổi theo job `payments` không?
4. Điều gì xảy ra nếu xóa riêng dòng `scrape_timeout: 4s` ở job `payments`?

### Đáp án và giải thích

| Job | Interval hiệu lực | Timeout hiệu lực | Số target |
| --- | --- | --- | ---: |
| `frontend` | `45s` (kế thừa) | `12s` (kế thừa) | 1 |
| `payments` | `10s` (override) | `4s` (override) | 2 |
| `reports-exporter` | `2m` (override) | `12s` (kế thừa) | 1 |

Tổng cộng **4 target**. Tốc độ scrape trung bình theo lịch xấp xỉ `1/45 + 2/10 + 1/120 ≈ 0,231` lần/giây (khoảng 13,8 lần/phút), không tính sai lệch lịch thực tế, target mất kết nối hoặc reload. Rules vẫn có interval mặc định **1 phút**, trừ khi một rule group khai báo interval khác.

Nếu xóa `scrape_timeout: 4s` của `payments`, job này kế thừa timeout **12 giây** từ global trong khi interval chỉ **10 giây**. Cấu hình trở thành **không hợp lệ** vì timeout lớn hơn interval; cần giữ timeout của job ở mức tối đa 10 giây hoặc thay đổi các giá trị liên quan.

## 9. Ghi nhớ khi vận hành

`global` giúp duy trì mặc định nhất quán; `scrape_configs` cho phép điều chỉnh có chọn lọc với các target có đặc điểm khác nhau. Giá trị có hiệu lực được quyết định **theo từng trường**, vì vậy luôn kiểm tra cặp `scrape_interval`/`scrape_timeout` và tách biệt với `evaluation_interval` của rules. Mọi thay đổi tần suất thu thập đều có tác động lên lượng mẫu, tài nguyên TSDB và độ chi tiết của biểu đồ/cảnh báo. Kết thúc một thay đổi cấu hình bằng **kiểm tra hợp lệ → reload → xác minh cấu hình đang chạy và target**.

### Tham khảo chính thức

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): cấu trúc `global`, các trường `scrape_config`, giá trị mặc định và cơ chế reload.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): lệnh `promtool check config` và các tùy chọn kiểm tra.
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): cấu hình `global`, `scrape_configs` và ví dụ ghi đè theo job.
