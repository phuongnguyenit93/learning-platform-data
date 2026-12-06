# Thu thập bằng thư viện ứng dụng và thu thập qua exporter

Trong kiến trúc Prometheus, **scrape** là thao tác Prometheus chủ động lấy dữ liệu metrics từ một HTTP endpoint, thường là đường dẫn **/metrics**. Có hai cách phổ biến để tạo endpoint đó:

- **Instrumentation bằng thư viện ứng dụng (client library):** lập trình viên nhúng mã đo lường vào ứng dụng. Ứng dụng tự công bố metrics về hoạt động nội bộ, yêu cầu nghiệp vụ và thời gian xử lý.
- **Thu thập qua exporter:** một tiến trình hoặc thành phần trung gian lấy số liệu từ hệ điều hành, cơ sở dữ liệu, thiết bị mạng, dịch vụ cũ hoặc một endpoint cần thăm dò, rồi chuyển dữ liệu thành định dạng Prometheus có thể scrape.

Cả hai đều phục vụ mô hình **pull** của Prometheus, nhưng khác nhau ở nơi số liệu được tạo ra, mức độ hiểu biết về hoạt động bên trong và cách xử lý sự cố. Bài này thuộc chương **Kiến trúc** của module **OBSERVABILITY_METRICS_PROMETHEUS**, đặt hai cách thu thập vào toàn bộ quy trình từ instrumentation, discovery và relabeling đến PromQL, quản lý nhãn, cảnh báo và TSDB.

## 1. Vị trí của client library và exporter trong kiến trúc Prometheus

~~~mermaid
flowchart LR
    A["Ứng dụng nghiệp vụ"] -->|"Ghi nhận sự kiện"| L["Client library"]
    L --> M["HTTP /metrics của ứng dụng"]
    DB[("Cơ sở dữ liệu / thiết bị / dịch vụ ngoài")] <-->|"Truy vấn API, SQL, giao thức khác"| E["Exporter"]
    E --> X["HTTP /metrics của exporter"]
    P["Prometheus server"] -->|"GET /metrics theo lịch"| M
    P -->|"GET /metrics theo lịch"| X
    P -->|"Ghi mẫu thời gian"| T[("TSDB")]
    T --> Q["PromQL / Recording rules / Alerts"]
    Q --> G["Grafana hoặc Alertmanager"]
~~~

Một mục tiêu thu thập (target) là một endpoint mà Prometheus gọi HTTP để nhận các mẫu. Sau khi cấu hình static target hoặc service discovery tìm ra endpoint, Prometheus áp dụng target relabeling, thực hiện scrape, phân tích các mẫu, áp dụng metric relabeling nếu có, rồi lưu các chuỗi thời gian trong TSDB.

Định danh cơ bản của một chuỗi thời gian gồm **tên metric** cùng toàn bộ tập **label**. Mỗi tổ hợp label mới là một chuỗi khác nhau. Chẳng hạn:

~~~text
orders_processed_total{job="checkout",instance="checkout-1:8000",result="success"} 1024
orders_processed_total{job="checkout",instance="checkout-1:8000",result="error"} 12
~~~

Hai dòng trên là hai chuỗi thời gian khác nhau vì giá trị label **result** khác nhau. Prometheus gắn thêm timestamp của lần scrape vào mẫu nếu endpoint không cung cấp timestamp; trong phần lớn trường hợp, ứng dụng và exporter nên để Prometheus tự gắn timestamp.

**Điểm mấu chốt:** Prometheus thường scrape một endpoint trực tiếp; nó không tự biết endpoint đó lấy số liệu từ code của ứng dụng hay đã chuyển đổi từ một hệ thống khác. Sự khác biệt xuất hiện ở cách thiết kế metrics, các quyền truy cập cần cấp và cách hiểu tín hiệu sức khỏe.

## 2. Thu thập bằng thư viện ứng dụng (direct instrumentation)

### 2.1. Cơ chế hoạt động

Client library cung cấp các kiểu metric, hàm cập nhật giá trị và HTTP handler để xuất số liệu. Những thư viện tương ứng có ở nhiều hệ sinh thái như Go, Python, Java và .NET. Trong code ứng dụng, lập trình viên có thể đo được hành vi mà CPU, RAM hoặc một exporter bên ngoài không nhìn thấy:

- Số đơn hàng tạo thành công, bị từ chối hoặc thất bại.
- Số tác vụ đang xử lý và độ dài hàng đợi nội bộ.
- Thời gian xử lý của API theo route đã chuẩn hóa.
- Số lượt cache hit/miss hoặc lần retry gọi dịch vụ khác.
- Độ trễ của thao tác nghiệp vụ và số kết nối trong pool.

Prometheus có các loại metric cơ bản:

| Loại | Ý nghĩa | Ví dụ và cách sử dụng |
|---|---|---|
| **Counter** | Giá trị tăng tích lũy, có thể đặt lại khi tiến trình khởi động lại | **orders_processed_total**; dùng **rate()** hoặc **increase()** để xem mức tăng |
| **Gauge** | Giá trị có thể tăng hoặc giảm | **orders_in_progress**, kích thước hàng đợi hoặc số kết nối đang mở |
| **Histogram** | Đếm quan sát trong các bucket; thường xuất thêm tổng và số lượng | **order_processing_duration_seconds_bucket**, **_sum**, **_count**; dùng **histogram_quantile()** |
| **Summary** | Tổng hợp quan sát, có thể xuất quantile phía client tùy thư viện và cấu hình | Phù hợp một số trường hợp cục bộ; quantile phía client thường không thể gộp chính xác giữa nhiều instance |

Việc chọn metric phản ánh câu hỏi muốn trả lời. Ví dụ, nếu cần tính **tỷ lệ lỗi trên nhiều replica**, dùng Counter với label kết quả. Nếu cần **p95 độ trễ toàn cụm**, thường chọn Histogram với bucket nhất quán để tổng hợp giữa các replica, thay vì lấy trung bình các p95 riêng lẻ.

### 2.2. Ví dụ Python: ứng dụng tự công bố metrics

Ví dụ dưới đây là một chương trình chạy độc lập. Vòng lặp giả lập một yêu cầu checkout mỗi 0,5 giây; khi tích hợp thật, đặt lệnh cập nhật metric tại luồng xử lý yêu cầu tương ứng.

~~~python
import time
from prometheus_client import Counter, Gauge, Histogram, start_http_server

CHECKOUTS = Counter(
    "shop_checkouts_total",
    "Number of processed checkout requests",
    ["result"],
)
IN_PROGRESS = Gauge(
    "shop_checkouts_in_progress",
    "Number of checkouts currently being processed",
)
DURATION = Histogram(
    "shop_checkout_duration_seconds",
    "Checkout processing duration in seconds",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)

def checkout():
    IN_PROGRESS.inc()
    try:
        with DURATION.time():
            # Thay bằng logic checkout thực tế.
            time.sleep(0.08)
        CHECKOUTS.labels(result="success").inc()
    except Exception:
        CHECKOUTS.labels(result="error").inc()
        raise
    finally:
        IN_PROGRESS.dec()

if __name__ == "__main__":
    # Cổng metrics nên chỉ truy cập được từ mạng giám sát.
    start_http_server(8000)
    while True:
        checkout()
        time.sleep(0.5)
~~~

Cài client library bằng **pip install prometheus-client**, chạy chương trình, rồi gọi **curl http://localhost:8000/metrics**. Nội dung trả về sẽ có các dòng tương tự:

~~~text
# HELP shop_checkouts_total Number of processed checkout requests
# TYPE shop_checkouts_total counter
shop_checkouts_total{result="success"} 23.0
# HELP shop_checkout_duration_seconds Checkout processing duration in seconds
# TYPE shop_checkout_duration_seconds histogram
shop_checkout_duration_seconds_bucket{le="0.1"} 23.0
shop_checkout_duration_seconds_bucket{le="+Inf"} 23.0
shop_checkout_duration_seconds_count 23.0
~~~

Các giá trị trên chỉ minh họa, thay đổi theo thời điểm. Thư viện histogram cũng xuất các bucket khác và tổng thời gian quan sát (**_sum**). Các bucket là các bộ đếm tích lũy: giá trị của bucket **le="0.5"** bao gồm mọi quan sát có thời lượng không quá 0,5 giây.

Trong ứng dụng HTTP thật, thông thường chỉ cần gắn handler Prometheus vào route **/metrics** hiện hữu. Chạy một HTTP server metrics riêng có thể thích hợp nếu muốn cách ly lưu lượng giám sát. Khi ứng dụng có nhiều process (ví dụ nhiều worker Python trong cùng một deployment), việc cộng gộp metrics nội bộ cần cấu hình tương ứng với mô hình multiprocess của thư viện; không nên giả định mỗi worker tự ghi vào endpoint chung là đủ.

### 2.3. Quy tắc thiết kế instrumentation

**Đo ở ranh giới nghiệp vụ.** Counter nên được tăng một lần cho mỗi sự kiện thành công hoặc thất bại thật sự. Với tác vụ đang chạy, Gauge cần tăng trước khi xử lý và giảm ở khối **finally** để tránh mắc kẹt khi có exception.

**Dùng đơn vị và tên rõ ràng.** Dùng hậu tố **_total** cho Counter, **_seconds** cho thời lượng và **_bytes** cho kích thước. Tên metric không nên thay đổi tùy người dùng hoặc request.

**Tránh label có nhiều giá trị không giới hạn.** Các label như **user_id**, **order_id**, **trace_id**, email, IP từ Internet hoặc URL chứa ID sẽ tạo lượng chuỗi thời gian rất lớn. Với HTTP, dùng route mẫu như **/orders/{id}** thay cho đường dẫn thực **/orders/928374**. Dùng trace/log để tìm một yêu cầu cụ thể, không dùng metric labels như kho dữ liệu từng request.

**Giới hạn chi phí của đoạn đo.** Instrumentation chạy trong request path nên tránh I/O nặng, lock kéo dài và tính toán đắt đỏ. Nếu một metric cần gọi cơ sở dữ liệu mỗi khi Prometheus scrape, cân nhắc cache hoặc thiết kế riêng vì thao tác scrape có thể trở thành nguồn tải bổ sung.

**Không tự gắn các label hạ tầng trong mọi nơi.** Các label như **job**, **instance**, **cluster** hoặc **environment** thường được bổ sung nhất quán khi cấu hình scrape hoặc qua service discovery. Điều này giảm sự lệch chuẩn giữa nhiều ứng dụng.

## 3. Thu thập qua exporter

### 3.1. Exporter làm gì?

Exporter là một tiến trình cung cấp endpoint metrics bằng cách đọc dữ liệu từ một hệ thống khác rồi chuyển thành các mẫu phù hợp với Prometheus. Nó đặc biệt hữu ích khi **không thể hoặc không nên sửa mã** của hệ thống cần quan sát.

Ví dụ:

| Exporter | Nguồn dữ liệu điển hình | Loại câu hỏi trả lời |
|---|---|---|
| **node_exporter** | Linux host: CPU, RAM, filesystem, network | Máy chủ còn tài nguyên không, đĩa sắp đầy chưa? |
| **postgres_exporter** | PostgreSQL thông qua kết nối và truy vấn thống kê | Số kết nối, trạng thái database, một số thống kê hoạt động |
| **blackbox_exporter** | HTTP, TCP, ICMP, DNS tùy module | Người dùng hoặc mạng giám sát có truy cập được endpoint không? |
| **Ứng dụng exporter tự viết** | Thiết bị, API hoặc hệ thống nội bộ chưa có tích hợp | Chuyển các giá trị có sẵn thành metrics để scrape |

Ví dụ, node_exporter đọc counters của hệ điều hành và công bố metrics như **node_cpu_seconds_total** hoặc **node_memory_MemAvailable_bytes**. Exporter không hiểu rằng “người dùng checkout thất bại vì giỏ hàng không hợp lệ”; tín hiệu nghiệp vụ đó nên được đo trong ứng dụng.

Với exporter truy vấn dịch vụ qua SQL hoặc API, mỗi lần Prometheus scrape có thể khiến exporter thực hiện các truy vấn mới. Nếu nguồn dữ liệu chậm, tăng scrape interval, tối ưu truy vấn, đặt timeout hợp lý hoặc dùng caching theo đặc điểm exporter; không nên dùng truy vấn thống kê quá nặng chỉ để có một metric.

### 3.2. Mô hình một target và nhiều target

Có hai dạng thường gặp:

1. **Exporter gắn với một nguồn:** một node_exporter trên từng máy chủ, hoặc một exporter phục vụ một database. Endpoint thường là **host:port/metrics**.
2. **Exporter nhận target qua tham số:** một blackbox_exporter có thể kiểm tra nhiều URL; Prometheus gửi URL cần thăm dò qua tham số HTTP, ví dụ **/probe?module=http_2xx&target=https://example.org/health**.

Dạng thứ hai cần đặc biệt chú ý label **instance**. Nếu để mặc định, instance có thể là địa chỉ exporter thay vì đích đang được thăm dò. Sử dụng relabeling để Prometheus lưu kết quả theo endpoint đích thực sự.

### 3.3. Ví dụ blackbox_exporter kiểm tra HTTP

Giả sử blackbox_exporter lắng nghe ở **blackbox-exporter:9115**, còn dịch vụ cần theo dõi là **https://example.org/health**. Job sau gửi yêu cầu scrape đến exporter nhưng giữ lại tên đích trong label instance:

~~~yaml
scrape_configs:
  - job_name: blackbox_http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://example.org/health
    relabel_configs:
      # Lấy URL đích ban đầu làm tham số "target" cho exporter.
      - source_labels: [__address__]
        target_label: __param_target
      # Ghi instance bằng URL đích được giám sát.
      - source_labels: [__param_target]
        target_label: instance
      # Địa chỉ scrape thực tế là blackbox_exporter.
      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

Sau khi scrape thành công, Prometheus có thể lưu:

~~~text
probe_success{job="blackbox_http",instance="https://example.org/health"} 1
probe_duration_seconds{job="blackbox_http",instance="https://example.org/health"} 0.142
~~~

**probe_success = 1** có nghĩa phép thăm dò theo module đã thành công; **probe_success = 0** báo phép thăm dò thất bại. Trong khi đó, **up = 1** cho biết Prometheus vẫn scrape được endpoint **/probe** của blackbox_exporter. Vì vậy hoàn toàn có thể thấy **up = 1** nhưng **probe_success = 0** khi đích HTTP hỏng. Giá trị **probe_duration_seconds** ở ví dụ chỉ là minh họa.

Nếu exporter dùng database hoặc API nội bộ, quy tắc cũng tương tự: **up** của Prometheus phản ánh tình trạng scrape exporter, còn metric riêng của exporter (nếu có, chẳng hạn một chỉ báo kết nối nguồn) phản ánh tình trạng truy cập nguồn. Không được xem **up = 1** là bằng chứng database hoặc dịch vụ phía sau đang khỏe.

## 4. Cấu hình scrape kết hợp cả hai cách

Prometheus không cần biết endpoint thuộc loại nào để bắt đầu scrape. Ví dụ sau minh họa cấu hình tĩnh trong một hệ thống có ứng dụng checkout, node_exporter và một exporter của database:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 15s

scrape_configs:
  - job_name: checkout_app
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1:8000
          - checkout-2:8000
        labels:
          service: checkout
          environment: production

  - job_name: linux_nodes
    static_configs:
      - targets:
          - node-a:9100
          - node-b:9100
        labels:
          environment: production

  - job_name: postgres_stats
    static_configs:
      - targets:
          - postgres-exporter:9187
        labels:
          service: orders-db
          environment: production
~~~

Đây là địa chỉ minh họa; tên host phải phân giải được và port phải truy cập được từ Prometheus. Cấu hình giả định từng exporter đã được cài, chạy và có quyền đọc nguồn dữ liệu cần thiết. Giá trị **scrape_timeout** phải nhỏ hơn hoặc bằng **scrape_interval**.

Trong thực tế, target có thể thay đổi khi autoscaling hoặc rolling deployment. **Service discovery** (ví dụ Kubernetes hoặc file-based discovery) dùng để tìm endpoint động. **relabel_configs** xử lý nhãn target trước scrape: lọc target không cần thiết, đặt nhãn **service**, lấy metadata pod hoặc thay endpoint như ví dụ blackbox. **metric_relabel_configs** chạy trên các mẫu đã được scrape, trước khi lưu, để bỏ hoặc chỉnh một số metric và label; điều này có thể tiết kiệm số chuỗi lưu trữ nhưng **không** giảm chi phí exporter tạo và gửi dữ liệu trên mạng.

Để kiểm tra cấu hình trước khi áp dụng, có thể dùng **promtool check config prometheus.yml**. Sau khi Prometheus tải cấu hình, vào trang **Status → Targets** để xem từng endpoint, lần scrape cuối, thời gian scrape và lỗi nếu có. Không kết luận cấu hình đúng chỉ vì YAML parse thành công; exporter có thể trả lỗi HTTP, timeout hoặc payload metrics không hợp lệ.

## 5. So sánh: nên chọn cách thu thập nào?

| Tiêu chí | Client library trong ứng dụng | Exporter |
|---|---|---|
| Dữ liệu rõ nhất | Yêu cầu, transaction, độ trễ logic, luồng nghiệp vụ | Host, database, thiết bị, dịch vụ bên ngoài, kết nối và thăm dò |
| Có cần sửa mã ứng dụng? | Thường có | Thường không cần sửa mã nguồn của hệ thống nguồn |
| Endpoint được Prometheus scrape | Chính ứng dụng hoặc cổng metrics của nó | Endpoint của tiến trình exporter |
| Nơi phát sinh tải đo lường | Bên trong tiến trình ứng dụng | Exporter và có thể cả API/DB được exporter truy vấn |
| Khi hệ thống nguồn gặp lỗi | Tiến trình ứng dụng có thể mất luôn endpoint metrics | Exporter có thể vẫn trả metrics để báo nguồn hỏng |
| Mức độ chi tiết về nguyên nhân nghiệp vụ | Cao nếu instrument đúng chỗ | Giới hạn theo dữ liệu hệ thống nguồn cung cấp |
| Quản lý vòng đời | Theo release và phiên bản ứng dụng | Theo cấu hình, bản phát hành và quyền truy cập exporter |

Thực tế thường **kết hợp cả hai**, không chọn duy nhất một cách. Ví dụ một dịch vụ thanh toán cần Counter về kết quả giao dịch và Histogram về độ trễ từ client library; node_exporter theo dõi CPU/RAM của máy chạy; exporter database theo dõi số kết nối; blackbox_exporter đo khả năng truy cập qua HTTP từ bên ngoài. Mỗi lớp trả lời một câu hỏi khác nhau.

Không nên xây exporter chỉ để đi vòng qua việc instrument một hành vi nghiệp vụ đã có sẵn trong code. Nếu thông tin chỉ tồn tại trong luồng request, cố suy đoán nó từ CPU hoặc log có thể thiếu chính xác và tăng độ trễ giám sát. Ngược lại, nhúng code đo mọi filesystem hoặc network interface của host vào từng ứng dụng cũng làm trùng lặp trách nhiệm vốn phù hợp với exporter chuyên dụng.

## 6. Truy vấn PromQL theo từng nguồn metrics

Giả sử đã triển khai ví dụ Python ở mục 2. Các lệnh sau minh họa cách dùng dữ liệu sau khi Prometheus scrape:

**Tốc độ checkout thành công, đơn vị yêu cầu/giây, trung bình trong 5 phút:**

~~~promql
sum(rate(shop_checkouts_total{result="success"}[5m]))
~~~

**Tỷ lệ checkout lỗi trên tổng số checkout, theo cửa sổ 5 phút:**

~~~promql
sum(rate(shop_checkouts_total{result="error"}[5m]))
/
sum(rate(shop_checkouts_total[5m]))
~~~

Nếu chưa có request trong cửa sổ truy vấn, mẫu số có thể bằng 0; dashboard hoặc recording rule cần chủ động xử lý trường hợp không có lưu lượng thay vì mặc định coi đó là tỷ lệ lỗi bằng 0.

**P95 thời gian checkout của toàn bộ instance, đơn vị giây:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (rate(shop_checkout_duration_seconds_bucket[5m]))
)
~~~

Các bucket cần đồng nhất giữa các replica để tổng hợp theo cách này. Truy vấn trên áp dụng cho **classic histogram** với chuỗi **_bucket** và label **le**; native histogram có dạng truy vấn khác khi được bật và hỗ trợ. Giá trị p95 là xấp xỉ theo ranh giới bucket, không phải phân vị chính xác từ từng request.

**CPU của host tính theo phần trăm sử dụng (minh họa với node_exporter):**

~~~promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

Ở đây **rate** xử lý Counter thời gian CPU; **avg by (instance)** lấy trung bình tỷ lệ idle trên các CPU của từng máy. Khi đọc giá trị cần hiểu node_exporter và workload host tương ứng, đặc biệt trong môi trường container.

**Kiểm tra endpoint thăm dò HTTP thất bại:**

~~~promql
probe_success{job="blackbox_http"} == 0
~~~

**Kiểm tra Prometheus không scrape được một target:**

~~~promql
up{job=~"checkout_app|linux_nodes|postgres_stats|blackbox_http"} == 0
~~~

Hai truy vấn cuối có ý nghĩa khác nhau: **up == 0** là lỗi của đường scrape; **probe_success == 0** là lỗi kết quả thăm dò, kể cả khi scrape exporter vẫn thành công. Khi một target biến mất hoàn toàn khỏi service discovery, truy vấn **up == 0** có thể không còn chuỗi tương ứng; quy tắc cảnh báo cần xét thêm tình huống “không có dữ liệu” hoặc số lượng target kỳ vọng.

## 7. Nhãn, cardinality và chi phí vận hành

Một thiết kế metrics tốt phải trả lời được câu hỏi điều hành **mà không làm nổ số lượng chuỗi thời gian**. Giả sử ứng dụng có 100 replica, 6 route và 5 loại kết quả:

- Với Counter chia theo route và kết quả, có thể tạo đến **100 × 6 × 5 = 3.000** chuỗi khi tính cả nhãn instance.
- Nếu Histogram cũng chia theo hai label đó và mỗi tổ hợp tạo 12 chuỗi bucket (đã tính bucket +Inf), thêm **_sum** và **_count**, có thể tạo khoảng **100 × 6 × 5 × 14 = 42.000** chuỗi cho một họ histogram, chưa kể các chuỗi bổ sung do thư viện xuất ra.

Ví dụ là phép tính thiết kế, không phải số liệu đo thực tế. Nó cho thấy thêm một label nhiều giá trị hoặc thêm nhiều bucket có thể nhân chi phí lưu trữ và truy vấn. Càng nhiều target cùng xuất cùng một metric, số chuỗi càng tăng.

Khi thêm label, hãy hỏi: “Sẽ lọc, nhóm hoặc cảnh báo theo chiều này không?”, “Có giới hạn tập giá trị không?”, “Nhãn có đổi theo từng request không?”. Nếu cần theo dõi từng **order_id** hoặc **request_id**, sử dụng trace/log gắn correlation ID; metric chỉ nên chứa nhóm có số lượng giá trị nhỏ và ổn định.

Có thể theo dõi sức khỏe quá trình scrape bằng các metric Prometheus tự tạo, chẳng hạn **scrape_duration_seconds**, **scrape_samples_scraped** và **scrape_samples_post_metric_relabeling**. Theo dõi số lượng chuỗi đang nằm trong head của TSDB bằng **prometheus_tsdb_head_series**. Khi tăng đột biến, điều tra metric family, label mới, số target và tần suất scrape trước khi tăng dung lượng máy.

## 8. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| Target ứng dụng có **up = 0** | HTTP /metrics, DNS, port, network policy, log ứng dụng, thời gian phản hồi | Khôi phục endpoint hoặc kết nối, xem lại timeout và đường dẫn |
| Exporter có **up = 1** nhưng nguồn dữ liệu hỏng | Metric kết nối nguồn (nếu có), log exporter, quyền SQL/API, thời hạn credentials | Sửa kết nối/credentials/nguồn, không chỉ restart Prometheus |
| **up = 1** nhưng **probe_success = 0** | URL đích, DNS/TLS, HTTP status, cấu hình module blackbox | Sửa đích hoặc tiêu chí probe; giữ phân biệt exporter với đối tượng được thăm dò |
| Metrics có nhưng không thấy kết quả nghiệp vụ | Đoạn code tăng Counter, label thực tế, thời điểm có event, PromQL filter | Đặt instrumentation đúng nhánh xử lý và truy vấn đúng bộ nhãn |
| Số chuỗi tăng bất thường | Label chứa ID/URL động, số bucket Histogram, số replica | Chuẩn hóa route, bỏ label có cardinality cao, điều chỉnh bucket |
| Scrape bị timeout hoặc kéo dài | **scrape_duration_seconds**, exporter log, DB query/API latency | Tối ưu nguồn, cache hợp lý, giảm tần suất hoặc điều chỉnh timeout trong giới hạn |
| Giá trị Counter giảm đột ngột | Thời điểm ứng dụng/exporter restart, thời gian chạy process | Dùng **rate()**/**increase()** thay vì lấy hiệu Counter thủ công |
| Target không xuất hiện trên Targets | File discovery, relabel drop rules, job selector, service discovery permissions | Kiểm tra danh sách target trước và sau relabeling, cập nhật selectors |

Quy trình kiểm tra hợp lý là: **(1)** kiểm tra target có được discovery hay không, **(2)** xác nhận Prometheus kết nối được endpoint, **(3)** đọc phản hồi metrics và trạng thái nguồn nếu là exporter, **(4)** kiểm tra nhãn thực tế của chuỗi, **(5)** thử PromQL trong biểu thức ngắn trước khi kết luận dashboard sai. Đừng nhảy thẳng đến lỗi Grafana khi Prometheus chưa có mẫu hợp lệ.

## 9. Bảo mật và vận hành lâu dài

Endpoint metrics có thể tiết lộ tên dịch vụ, cấu trúc route, trạng thái hệ thống và thông tin hạ tầng. Chỉ cho phép Prometheus và những thành phần giám sát được cấp quyền truy cập; giới hạn mạng và cân nhắc TLS hoặc cơ chế xác thực phù hợp. Không đặt mật khẩu, token, thông tin cá nhân hay ID bí mật vào label hoặc giá trị metric. Các exporter truy cập database/API nên dùng tài khoản ít quyền nhất, chỉ đủ đọc thống kê cần thiết, và quản lý credential bằng secret manager hoặc cơ chế tương đương.

Metrics phải tồn tại ổn định qua deploy: đổi tên hoặc đổi bộ label là thay đổi giao diện dữ liệu đối với dashboard, recording rule và alerting rule. Khi cần chuyển đổi, nên duy trì tương thích trong giai đoạn phù hợp và kiểm tra các truy vấn, cảnh báo phụ thuộc. Với exporter, nên ghép dashboard và cảnh báo theo phiên bản exporter, vì bộ metric có thể thay đổi giữa các bản phát hành.

Chọn **scrape_interval** theo tốc độ biến động và yêu cầu phát hiện sự cố. Khoảng thời gian ngắn làm tăng số mẫu và lưu lượng; khoảng thời gian dài làm giảm độ chi tiết. **scrape_timeout** phải đủ để endpoint đáp ứng nhưng phải không vượt scrape interval. Các truy vấn **rate()** cần cửa sổ đủ dài để có nhiều mẫu và chịu được một số lần scrape bị trễ; ví dụ cửa sổ 5 phút với scrape mỗi 15 giây chỉ là một lựa chọn ban đầu.

## 10. Bài thực hành: quan sát một dịch vụ từ ba góc nhìn

**Bối cảnh:** có hai replica của dịch vụ checkout, mỗi replica chạy client library và cổng metrics riêng; dịch vụ nằm trên Linux host được node_exporter theo dõi; blackbox_exporter kiểm tra endpoint công khai **/health**.

Thực hiện lần lượt:

1. Thêm **shop_checkouts_total{result="success"|"error"}** và **shop_checkout_duration_seconds** vào luồng checkout, bảo đảm Counter chỉ tăng một lần cho mỗi kết quả.
2. Cấu hình job **checkout_app** với hai target; dùng nhãn tĩnh **service=checkout** để gộp số liệu hai replica. Xác nhận cả hai target có **up = 1**.
3. Thêm job node_exporter để đọc metrics CPU và RAM của host. Quan sát sự khác biệt giữa tài nguyên máy chủ và kết quả checkout.
4. Thêm job blackbox theo mẫu mục 3.3; xác nhận label instance mang URL được thăm dò và đọc **probe_success**.
5. Tạo ba biểu đồ: tốc độ checkout thành công, p95 độ trễ checkout và tỷ lệ probe thành công; hiển thị riêng trạng thái **up** cho từng target.
6. Giả lập mất kết nối tới endpoint ứng dụng rồi kiểm tra **up**; sau đó khôi phục và giả lập phản hồi **/health** thất bại để quan sát trường hợp **up = 1** nhưng **probe_success = 0**.
7. Kiểm tra nhãn route/result: xác nhận không có nhãn theo từng order ID hoặc người dùng; xem **prometheus_tsdb_head_series** khi tăng số replica.

**Tiêu chí hoàn thành:** giải thích được metric nào được sinh trong code, metric nào do exporter chuyển đổi; Prometheus scrape đúng endpoint; phân biệt tình trạng exporter với hệ thống nguồn; viết được PromQL tổng hợp nhiều replica; xác định được rủi ro cardinality trước khi thêm label.

## Ghi nhớ

- **Client library** phù hợp với dữ liệu nghiệp vụ và hành vi nội bộ cần người viết ứng dụng chủ động đo.
- **Exporter** phù hợp với dữ liệu sẵn có từ host, database, thiết bị, API và các bài kiểm tra từ bên ngoài.
- Cả hai thường công bố HTTP endpoint để **Prometheus pull theo chu kỳ**, lưu mẫu trong TSDB và truy vấn bằng PromQL.
- **up** phản ánh khả năng scrape target; muốn biết hệ thống ở sau exporter khỏe hay không, cần xem metric riêng như **probe_success** hoặc tín hiệu trạng thái nguồn.
- Chọn metric, label và Histogram bucket có chủ đích để giữ độ chính xác của quan sát mà vẫn kiểm soát cardinality, tải scrape và chi phí lưu trữ.
