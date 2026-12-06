# Chuẩn hóa nhãn dịch vụ, môi trường, vùng và chủ sở hữu

Khi một hệ thống có hàng chục ứng dụng triển khai ở nhiều môi trường, vùng và cụm máy chủ, câu hỏi “dịch vụ nào đang lỗi, lỗi ở đâu, nhóm nào phải xử lý?” cần được trả lời trực tiếp từ metrics. Nếu cùng một dịch vụ có lúc được gắn <code>app="checkout"</code>, lúc <code>service="checkout-api"</code>, hoặc môi trường production được viết thành <code>prod</code>, <code>production</code> và <code>PRD</code>, các truy vấn tổng hợp, biểu đồ và cảnh báo sẽ bỏ sót hoặc chia nhỏ dữ liệu ngoài ý muốn.

Trong chương **Thiết kế metric** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài học này xây dựng một **hợp đồng nhãn chung** cho dịch vụ, môi trường, vùng và chủ sở hữu. Hợp đồng phải được áp dụng từ instrumentation, scrape và service discovery/relabeling cho đến PromQL, recording/alerting rules, TSDB và Grafana. Thiết kế cũng phải đủ ổn định để kiểm soát **cardinality** và không chuyển sự cố sai nhóm trực.

Sau bài học, bạn có thể:

- Chọn tên nhãn, tập giá trị hợp lệ và nguồn dữ liệu có thẩm quyền cho <code>service</code>, <code>environment</code>, <code>region</code> và <code>owner_team</code>.
- Đặt nhãn tại đúng lớp: **ứng dụng**, **target discovery/relabeling** hay **external labels**.
- Viết PromQL tổng hợp theo dịch vụ, vùng, môi trường; giữ nhãn cần thiết cho alerting rule và Alertmanager.
- Kiểm tra nhãn thiếu, nhãn xung đột, thay đổi nhãn sau deploy và chi phí số series phát sinh.
- Lập quy trình đổi tên nhãn và chuyển chủ sở hữu mà vẫn duy trì khả năng quan sát.

## 1. Tại sao cần một hợp đồng nhãn thống nhất?

Một chuỗi thời gian của Prometheus được nhận diện bằng tên metric và toàn bộ cặp nhãn/giá trị. Ví dụ:

~~~text
http_requests_total{
  job="checkout-exporter",
  instance="10.20.1.15:8080",
  service="checkout",
  environment="prod",
  region="ap-southeast-1",
  owner_team="payments",
  method="POST",
  route="/orders",
  status="200"
} 12842
~~~

Mẫu trên được xuống dòng **chỉ để dễ đọc các nhãn**. Trong định dạng exposition Prometheus thực tế, mỗi sample cùng bộ nhãn và giá trị được viết trên **một dòng**.

<code>http_requests_total</code> là đại lượng được đo; <code>method</code>, <code>route</code> và <code>status</code> là các chiều của request; bốn nhãn **service/environment/region/owner_team** là ngữ cảnh vận hành để xác định dịch vụ, phạm vi và trách nhiệm.

**Đây là quy ước đề xuất cho hệ thống trong bài**, không phải bốn nhãn bắt buộc của Prometheus. Prometheus không tự hiểu rằng <code>service</code> là tên ứng dụng hay <code>owner_team</code> là nhóm trực. Ý nghĩa đến từ hợp đồng của tổ chức và cách tất cả nguồn metrics áp dụng hợp đồng đó.

| Nhãn chuẩn | Câu hỏi trả lời | Ví dụ | Nguồn dữ liệu nên quản lý |
|---|---|---|---|
| <code>service</code> | Đây là dịch vụ logic nào? | <code>checkout</code>, <code>identity</code> | Service catalog hoặc metadata triển khai ổn định |
| <code>environment</code> | Dữ liệu thuộc vòng đời triển khai nào? | <code>dev</code>, <code>staging</code>, <code>prod</code> | Hạ tầng triển khai, cluster/namespace policy |
| <code>region</code> | Workload chạy ở vùng hạ tầng nào? | <code>ap-southeast-1</code>, <code>eu-west-1</code> | Cấu hình hạ tầng/cloud hoặc inventory |
| <code>owner_team</code> | Nhóm chịu trách nhiệm vận hành? | <code>payments</code>, <code>platform</code> | Danh mục dịch vụ và phân công ownership |

Không dùng địa chỉ email cá nhân hoặc tên người trực theo ca làm giá trị <code>owner_team</code>: người trực có thể thay đổi liên tục, trong khi danh tính nhóm nên tương đối ổn định. Lịch trực và receiver cụ thể do hệ thống điều phối cảnh báo quản lý.

### Ba tiêu chí của một nhãn vận hành tốt

1. **Có nghĩa rõ ràng:** <code>service</code> diễn tả dịch vụ logic, không lúc là tên pod, lúc là hostname; <code>region</code> diễn tả vị trí chạy workload, không lúc là thị trường khách hàng.
2. **Có tập giá trị quản lý được:** <code>environment</code> chỉ nhận các giá trị quy định, không tự sinh <code>prod-2026-12-06</code> sau mỗi lần triển khai.
3. **Đủ ổn định:** đổi phiên bản, pod hoặc replica **không** làm thay <code>service</code> và <code>owner_team</code> nếu dịch vụ và nhóm sở hữu thực tế không đổi.

## 2. Định nghĩa giá trị chuẩn trước khi instrument

Một từ điển nhãn dùng chung cần quy định cả tên key và **ngữ nghĩa của value**. Các tên ở đây dùng chữ thường, gạch dưới cho key, giá trị chữ thường; riêng tên vùng cloud có thể chứa dấu gạch ngang.

| Key | Giá trị chấp nhận trong ví dụ | Không nên trộn lẫn | Quy tắc chọn |
|---|---|---|---|
| <code>service</code> | <code>checkout</code>, <code>identity</code>, <code>catalog</code> | <code>checkout-v2</code>, <code>checkout-pod-13</code> | Một ID ổn định từ service catalog; version/replica là chiều riêng nếu cần |
| <code>environment</code> | <code>dev</code>, <code>staging</code>, <code>prod</code> | <code>production</code>, <code>prd</code>, <code>PROD</code> | Dùng enum chung; chuẩn hóa tên khác tại ingestion |
| <code>region</code> | <code>ap-southeast-1</code>, <code>eu-west-1</code> | <code>singapore</code> lẫn mã vùng cloud | Dùng mã vùng từ inventory; nếu hạ tầng on-prem, quy ước vùng nội bộ ổn định |
| <code>owner_team</code> | <code>payments</code>, <code>platform</code>, <code>security</code> | Tên cá nhân, alias email, nhóm của một ca trực | Dùng ID nhóm từ catalog có quy trình chuyển giao |

Nếu cần phân biệt nhiều cụm trong cùng vùng, thêm nhãn <code>cluster</code> được quản lý tập trung, ví dụ <code>prod-sg-01</code>. Nếu cần phân biệt namespace trong Kubernetes, thêm <code>namespace</code>. **Không gộp cluster, namespace, region và environment thành một chuỗi khó phân tích** như <code>prod-sg-cluster-a-namespace-payments</code> rồi buộc dashboard phải tách chuỗi bằng regex.

Đôi khi tổ chức có chiều <code>tenant</code>, <code>product</code> hoặc <code>business_unit</code>. Chỉ thêm khi có câu hỏi truy vấn hoặc phân quyền cụ thể, kiểm soát cardinality và đảm bảo dữ liệu không làm lộ thông tin nhạy cảm. Mục tiêu là **một hệ nhãn đủ dùng**, không phải nhét toàn bộ CMDB vào mỗi series.

### Giá trị thiếu nên xử lý ra sao?

Không nên tự gắn <code>environment="prod"</code> khi không xác định được môi trường: nó có thể khiến metric development lọt vào dashboard hoặc alert production. Tương tự, không tự gán <code>owner_team="payments"</code> chỉ vì tên job chứa chữ checkout.

Có hai hướng quản trị hợp lệ tùy yêu cầu:

- **Chặt chẽ:** target thiếu metadata bắt buộc không được vào một job scrape production đã chuẩn hóa; dùng kiểm tra cấu hình/metadata trước triển khai hoặc quy tắc <code>keep</code> có chủ đích.
- **Cho phép quan sát trong lúc sửa metadata:** dùng một giá trị tường minh như <code>owner_team="unassigned"</code> theo chính sách đã công bố, route cảnh báo đến nhóm kiểm soát chung và tạo tác vụ sửa catalog.

Không áp dụng lẫn lộn: nếu một nhóm dùng nhãn **vắng mặt**, nhóm khác dùng chuỗi rỗng và nhóm khác dùng <code>unknown</code>, các dashboard và alert sẽ dễ bỏ sót. Dù chọn cách nào, cần phát hiện và sửa tận nguồn.

## 3. Nguồn nhãn: ứng dụng, target, external labels

Một nhãn có thể được thêm ở nhiều lớp. Chọn nguồn phù hợp giúp phân chia trách nhiệm:

| Lớp | Nên chứa | Ví dụ | Giới hạn quan trọng |
|---|---|---|---|
| **Instrumentation tại ứng dụng** | Chiều đo nghiệp vụ: method, route template, status, operation | <code>http_requests_total{method="GET",route="/orders"}</code> | App không nhất thiết biết đúng vùng/cluster hay ownership |
| **Service discovery / target labels** | Metadata vận hành từ hạ tầng: service, environment, region, owner_team, cluster | <code>service="checkout"</code> từ pod label; <code>region</code> từ cluster | Phải đảm bảo metadata chính xác và ổn định khi target thay đổi |
| **Target <code>relabel_configs</code>** | Chuẩn hóa nhãn từ discovery, giữ/bỏ target, đặt nhãn hiển thị | Map <code>__meta_*</code> thành <code>service</code> | Chạy **trước scrape** và ảnh hưởng tập target/nhãn target |
| **<code>metric_relabel_configs</code>** | Lọc hoặc thay đổi nhãn sample **trước khi ghi TSDB** | Loại series quá đắt, bỏ nhãn không cần thiết | Có chi phí theo sample; không áp dụng với một số series tự sinh như <code>up</code> |
| **<code>global.external_labels</code>** | Nhận diện nguồn Prometheus khi gửi ra hệ thống ngoài hoặc gửi alert | <code>cluster</code>, <code>prometheus_replica</code> | Không được mặc định coi là nhãn hiển thị trong PromQL cục bộ |

Sơ đồ luồng một target:

~~~mermaid
flowchart LR
    SD["Service discovery<br/>target và __meta_*"] --> REL["Target relabeling<br/>service/environment/region/owner_team"]
    REL --> SCR["Prometheus scrape<br/>GET /metrics"]
    APP["Ứng dụng / exporter<br/>method/route/status"] --> SCR
    SCR --> MREL["Metric relabeling<br/>trước ingestion"]
    MREL --> TSDB["TSDB<br/>series + labels"]
    TSDB --> PROMQL["PromQL / Recording rules<br/>Alerting rules"]
    PROMQL --> GRAF["Grafana dashboards"]
    PROMQL --> AM["Alertmanager<br/>route theo owner_team"]
~~~

Các nhãn bắt đầu bằng <code>__meta_</code> là metadata tạm thời do service discovery tạo ra. Sau target relabeling, những nhãn nội bộ bắt đầu bằng <code>__</code> bị xóa nếu không được chuyển thành nhãn thông thường. Do đó một query như <code>up{__meta_kubernetes_namespace="payments"}</code> không phải cách đáng tin cậy để lọc kết quả đã ingest; hãy chuyển metadata cần thiết thành <code>namespace</code> hoặc nhãn được quy định.

### Quy tắc xử lý khi có hai nguồn cùng một key

Mặc định, <code>honor_labels: false</code> khiến nhãn target do Prometheus quản lý được ưu tiên nếu xung đột với nhãn cùng tên do exporter gửi. Nhãn từ exporter có thể được đổi thành <code>exported_&lt;tên_nhãn&gt;</code>. Nếu bật <code>honor_labels: true</code>, hành vi ưu tiên thay đổi; lựa chọn này thường phục vụ các trường hợp đặc biệt như federation/Pushgateway.

Nếu cùng một metric có <code>service="checkout"</code> từ target nhưng exporter lại xuất <code>service="payment"</code>, đừng xử lý bằng cách tắt một cảnh báo cho xong. Cần xác định **nguồn sự thật** và sửa metadata sai. Không bật <code>honor_labels</code> tùy tiện để che xung đột, vì nó có thể làm thay đổi cách đọc <code>job</code>, <code>instance</code> và các nhãn vận hành khác.

## 4. Ví dụ cơ bản: thêm nhãn ở cấu hình scrape tĩnh

Đối với hai instance của cùng dịch vụ checkout, file <code>prometheus.yml</code> minh họa:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-exporter
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
          environment: prod
          region: ap-southeast-1
          owner_team: payments
~~~

Prometheus sẽ scrape mỗi target, thêm nhãn <code>job</code> và <code>instance</code> nếu cấu hình không định nghĩa lại chúng, cùng bốn nhãn đã khai báo. Ví dụ:

~~~text
up{
  job="checkout-exporter",
  instance="checkout-1:8080",
  service="checkout",
  environment="prod",
  region="ap-southeast-1",
  owner_team="payments"
} 1
~~~

Các hostname chỉ là ví dụ; chúng phải phân giải và kết nối được từ tiến trình Prometheus. Cả hai target ở đây cùng **một vùng và môi trường**. Nếu đưa target ở hai vùng khác nhau vào một block <code>static_configs</code> với cùng <code>region</code>, bạn sẽ gắn sai ngữ cảnh cho cả một phần dữ liệu; cần tách nhóm theo vùng hoặc dùng metadata riêng cho từng target.

**<code>job</code> khác <code>service</code>:** <code>job_name</code> nhận diện một nhóm cấu hình scrape. Có thể có <code>job="checkout-app"</code> và <code>job="checkout-sidecar"</code> nhưng cả hai đều thuộc <code>service="checkout"</code>; cũng có thể một exporter chung phục vụ nhiều ứng dụng. Không dùng <code>job</code> làm tên dịch vụ logic một cách mặc định.

## 5. Khi dùng Kubernetes service discovery

Kubernetes cung cấp metadata của pod để Prometheus có thể lấy nhãn. Với <code>kubernetes_sd_configs</code> có <code>role: pod</code>, một số nhãn thường có dạng:

| Nhãn discovery tạm thời | Nguồn trong Kubernetes | Nhãn đích đề xuất |
|---|---|---|
| <code>__meta_kubernetes_pod_label_app</code> | Pod label <code>app</code> | <code>service</code> |
| <code>__meta_kubernetes_pod_label_environment</code> | Pod label <code>environment</code> | <code>environment</code> |
| <code>__meta_kubernetes_pod_label_owner_team</code> | Pod label <code>owner_team</code> | <code>owner_team</code> |
| <code>__meta_kubernetes_namespace</code> | Namespace chứa pod | <code>namespace</code> |
| Cấu hình cluster/inventory | Vùng triển khai của Prometheus/job đó | <code>region</code> |

Ví dụ **phần ánh xạ nhãn** trong một cấu hình scrape Kubernetes:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      # Chỉ giữ những pod được đánh dấu để scrape.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service
      - source_labels: [__meta_kubernetes_pod_label_environment]
        target_label: environment
      - source_labels: [__meta_kubernetes_pod_label_owner_team]
        target_label: owner_team
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      # Ví dụ chỉ đúng khi toàn bộ target của job này ở cùng vùng.
      - target_label: region
        replacement: ap-southeast-1
~~~

Đoạn trên giả định pod dùng nhãn <code>app</code>, <code>environment</code>, <code>owner_team</code> và annotation <code>prometheus.io/scrape: "true"</code>. Chúng **không tự động tồn tại** ở mọi cluster; cần điều chỉnh theo hợp đồng Kubernetes thực tế. Tên nhãn chứa dấu chấm hoặc gạch ngang trong Kubernetes được chuẩn hóa thành dấu gạch dưới trong tên metadata <code>__meta_*</code> của Prometheus.

Đây là **ví dụ minh họa việc ánh xạ nhãn**, chưa phải cấu hình scrape production hoàn chỉnh: <code>role: pod</code> có thể phát hiện nhiều container/port cho mỗi pod. Khi triển khai, phải kiểm soát cổng, path, annotation, TLS, quyền Kubernetes và nhãn nào được kế thừa. Nếu exporter chỉ phục vụ <code>/metrics</code> trên một cổng nhất định, phải lọc hoặc đổi <code>__address__</code> phù hợp.

### Chuẩn hóa giá trị và kiểm tra bắt buộc

Một policy có thể quy định <code>environment</code> chỉ nhận <code>dev|staging|prod</code>. Có thể dùng target relabeling để **loại target sai chuẩn** trong một job scrape được thiết kế chặt chẽ:

~~~yaml
# Thêm vào relabel_configs sau khi đã tạo nhãn environment.
- source_labels: [environment]
  action: keep
  regex: "dev|staging|prod"
~~~

Hành động <code>keep</code> sẽ **loại target khỏi tập scrape** khi giá trị thiếu hoặc không khớp. Vì vậy chỉ áp dụng khi có dashboard/kiểm soát quy trình phát hiện target bị loại; nếu không, lỗi metadata có thể khiến cả ứng dụng biến mất khỏi quan sát mà không báo rõ nguyên nhân.

Nếu cần ánh xạ giá trị cũ như <code>production</code> thành <code>prod</code>, hãy làm rõ quy tắc chuyển đổi trong deployment hoặc target relabeling và kiểm tra kết quả tại **Status → Service Discovery** và **Status → Targets**. Chọn một nơi áp dụng quy tắc thay vì để mỗi ứng dụng tự chuyển đổi khác nhau.

## 6. External labels không thay thế target labels trong PromQL cục bộ

Trong kiến trúc nhiều Prometheus server, có thể định danh nguồn ở phần cấu hình global:

~~~yaml
global:
  external_labels:
    cluster: prod-sg-01
    prometheus_replica: prometheus-a
~~~

<code>external_labels</code> thường xuất hiện trên dữ liệu truyền tới các hệ thống bên ngoài (chẳng hạn qua remote write hoặc federation) và trên alert được gửi ra, **khi series/alert chưa có nhãn trùng key**. Chúng hữu ích để phân biệt Prometheus replica và cluster nguồn ở phía ngoài.

Một bẫy phổ biến: cấu hình <code>external_labels: {region: ap-southeast-1}</code> **không đảm bảo** truy vấn PromQL cục bộ như <code>up{region="ap-southeast-1"}</code> nhìn thấy nhãn đó trên các series trong TSDB. Nếu cần lọc, tổng hợp hoặc ghi recording rule **ngay tại Prometheus cục bộ** theo <code>region</code>, hãy thêm <code>region</code> ở **target labels** (hoặc tầng ingestion tương ứng) trước khi lưu.

Với nhiều replica Prometheus, <code>prometheus_replica</code> có thể khác nhau để truy vết nguồn. Nếu hai replica gửi cùng alert đến Alertmanager, sự khác biệt nhãn replica có thể ảnh hưởng khả năng gộp/deduplicate; hãy thiết kế <code>alert_relabel_configs</code> và bộ nhãn HA phù hợp với đường gửi alert của hệ thống. Không tự ý loại mọi nhãn <code>replica</code> khỏi metrics vì có thể cần chúng để kiểm tra sức khỏe từng máy.

## 7. PromQL: các nhãn chuẩn giúp truy vấn như thế nào?

Giả sử ứng dụng xuất counter <code>http_requests_total</code>, có nhãn <code>status</code> và các nhãn target được Prometheus gắn theo hợp đồng.

### 7.1. Tốc độ request theo dịch vụ, môi trường và vùng

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Mỗi phần tử kết quả cho biết request/giây của **một dịch vụ ở một vùng trong production**. Nếu nhãn <code>region</code> thiếu tại một target, phần dữ liệu đó có thể bị tổng hợp thành một nhóm thiếu nhãn và khó so với những vùng được định danh chuẩn.

Để xem chi tiết theo route cho một service:

~~~promql
sum by (region, route) (
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
~~~

Phép cộng theo <code>route</code> chỉ có ý nghĩa nếu mọi instance dùng **route template** như <code>/orders/{id}</code>, không đưa ID của từng request vào nhãn.

### 7.2. Tỷ lệ lỗi 5xx theo phạm vi chuẩn

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Tử số và mẫu số phải dùng **cùng phạm vi nhãn và thời gian**. Nếu histogram, counter hoặc metric của các dịch vụ có quy ước ghi nhận request khác nhau, tổng hợp vẫn có thể chạy nhưng mất ý nghĩa nghiệp vụ.

Khi không có bất kỳ series lỗi 5xx nào trong phạm vi, tử số có thể rỗng và kết quả cũng rỗng; cần phân biệt **“không có series lỗi”** với **“tỷ lệ lỗi bằng 0”**, đồng thời kiểm tra mẫu số có traffic và target còn scrape khỏe. Đừng ép mọi trạng thái thiếu dữ liệu thành <code>0</code> trước khi hiểu nguyên nhân.

### 7.3. Nhãn chủ sở hữu để báo cáo

~~~promql
sum by (owner_team, service, environment) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Truy vấn này nhóm request/giây theo nhóm chịu trách nhiệm. Nhưng <code>owner_team</code> chỉ đáng tin khi được cấp từ một catalog hoặc nguồn metadata có quy trình kiểm soát; nếu giá trị bị thay theo lịch trực hằng ngày, mỗi lần thay sẽ tạo series mới, làm đứt biểu đồ và tăng churn trong TSDB.

## 8. Dùng nhãn trong alerting rules và Alertmanager

Alerting rule tại Prometheus xác định **khi nào có sự cố**; Alertmanager quyết định **gửi thông báo tới ai**. Để định tuyến theo nhóm chủ sở hữu, alert tạo ra phải **giữ được nhãn <code>owner_team</code>** hoặc gắn nó bằng một cơ chế có nguồn đáng tin.

Ví dụ alert nếu tỷ lệ HTTP 5xx của một service vượt 5% trong ít nhất 10 phút, đồng thời thông lượng lớn hơn 1 request/giây:

~~~yaml
groups:
  - name: service-errors
    interval: 30s
    rules:
      - alert: ServiceHigh5xxRatio
        expr: |
          (
            sum by (service, environment, region, owner_team) (
              rate(http_requests_total{
                environment="prod",status=~"5.."
              }[5m])
            )
            /
            sum by (service, environment, region, owner_team) (
              rate(http_requests_total{environment="prod"}[5m])
            )
          ) > 0.05
          and on (service, environment, region, owner_team)
          sum by (service, environment, region, owner_team) (
            rate(http_requests_total{environment="prod"}[5m])
          ) > 1
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ HTTP 5xx cao ở {{ $labels.service }}"
          description: "Môi trường {{ $labels.environment }}, vùng {{ $labels.region }}."
~~~

Ở đây, biểu thức <code>sum by (..., owner_team)</code> giữ nhãn ownership trong **alert instance**. Nếu thay bằng <code>sum by (service)</code>, các nhãn <code>environment</code>, <code>region</code> và <code>owner_team</code> biến mất khỏi kết quả; Alertmanager không thể tự khôi phục chúng từ dữ liệu đã bị tổng hợp.

Với dịch vụ có nhiều replica, **tất cả replica của cùng một service và phạm vi nên thống nhất <code>owner_team</code>**. Nếu hai replica có giá trị khác nhau, phép <code>sum by (owner_team)</code> sẽ tách thành hai cảnh báo; một route có thể gửi nhầm hoặc gây lặp thông báo.

Ví dụ nhánh định tuyến minh họa trong <code>alertmanager.yml</code>:

~~~yaml
route:
  receiver: triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: payments-oncall
      matchers:
        - owner_team="payments"
        - environment="prod"
receivers:
  - name: triage
    webhook_configs:
      - url: https://notify.example.test/triage
  - name: payments-oncall
    webhook_configs:
      - url: https://notify.example.test/payments
~~~

Hai URL thuộc miền <code>example.test</code> **chỉ để minh họa**, không phải receiver có thể dùng ngay. Trong triển khai thật phải thay bằng endpoint được quản lý an toàn, kiểm tra thông tin xác thực và kết nối từ Alertmanager.

Route mặc định <code>triage</code> giúp nhận alert thiếu ownership hoặc không có route chuyên biệt; tránh bỏ mặc alert khi <code>owner_team</code> còn rỗng. Một hệ thống nhiều nhóm cần xây routing tree theo catalog đã thống nhất, đồng thời kiểm tra ảnh hưởng của <code>group_by</code>, silence và inhibition.

## 9. Grafana: biến dashboard và phạm vi truy vấn

Khi mọi metric có cùng bộ nhãn, một dashboard có thể đặt các biến **service**, **environment**, **region** để dùng chung trên panel latency, errors, saturation và availability.

Ví dụ query cho một panel request/giây:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    service=~"$service",
    environment=~"$environment",
    region=~"$region"
  }[5m])
)
~~~

Cú pháp <code>$service</code>, <code>$environment</code>, <code>$region</code> trong ví dụ là **biến do Grafana nội suy**, không phải PromQL độc lập có thể chạy nguyên xi trong expression browser của Prometheus. Trong Grafana, cách nội suy regex và xử lý lựa chọn “All”/nhiều giá trị phải được cấu hình theo kiểu biến. Với single-value được chọn, có thể dùng matcher <code>=</code> thay cho <code>=~</code>.

Khi hiển thị trên dashboard:

- Đặt môi trường production rõ ràng để không vô tình cộng traffic staging vào production.
- Đảm bảo danh sách region phản ánh nhãn đã ingest, không chỉ các external labels ở hệ thống khác.
- Giữ nhãn <code>service</code> trong phép <code>sum by</code> khi panel cần phân biệt dịch vụ; bỏ nhãn khi thật sự muốn tổng toàn hệ thống.
- Kiểm tra trường hợp có cả tên nhãn cũ và mới trong giai đoạn chuyển đổi, tránh panel “No data” khi người dùng chọn <code>environment="prod"</code> nhưng metric chỉ có <code>env="production"</code>.
- Phân quyền dữ liệu nếu cùng data source chứa nhiều nhóm khách hàng hoặc môi trường nhạy cảm: **Grafana variable không phải biện pháp bảo mật dữ liệu**; cần áp dụng kiểm soát truy cập phù hợp tại tầng data source và hạ tầng.

## 10. Cardinality: một bộ nhãn chung có thể đắt đến mức nào?

Mỗi tổ hợp **tên metric + tập cặp nhãn/giá trị** tạo ra một series riêng trong TSDB. Với một counter <code>http_requests_total</code>, giả sử mọi chiều độc lập và đều xuất hiện:

~~~text
8 service × 3 environment × 2 region × 4 instance × 5 status
= 960 chuỗi (trước khi thêm route/method)
~~~

Đây là **ước lượng cận trên theo giả định**, không phải số series chắc chắn tồn tại. Các chiều thực tế thường không độc lập: một instance chỉ thuộc một vùng/môi trường, còn một service thường chỉ có một chủ sở hữu tại một thời điểm. Vì vậy **không máy móc nhân thêm số lượng <code>owner_team</code>** nếu ownership có quan hệ một-một với service.

Tuy nhiên, cùng một hệ nhãn có thể được gắn cho hàng nghìn metric và nhiều bucket histogram. Nếu chỉ một metric histogram có 8 ngưỡng hữu hạn, nó có thể tạo **11 series cho mỗi tổ hợp nhãn** (<code>8 bucket</code>, <code>+Inf</code>, <code>_sum</code>, <code>_count</code>), làm chi phí tăng nhanh.

| Cách làm | Tác động tới chi phí/độ tin cậy |
|---|---|
| <code>service</code> là ID ổn định từ catalog | Số giá trị tương ứng số dịch vụ, có thể kiểm soát |
| <code>environment</code> chỉ có dev/staging/prod | Tập nhỏ, dễ lọc, dễ tổng hợp |
| <code>region</code> là mã hạ tầng ổn định | Hữu ích cho phân tích sự cố theo vùng |
| <code>owner_team</code> là ID nhóm | Thường ít thay đổi; phục vụ routing |
| <code>owner_team</code> là tên người trực từng ca | Tạo churn, nguy cơ lộ thông tin, sai routing |
| <code>service</code> gồm version, pod UID hoặc deployment hash | Series đổi liên tục sau rollout, khó so lịch sử |
| Nhãn <code>request_id</code> hoặc <code>user_id</code> | Cardinality gần số request/người dùng; không phù hợp cho metrics |

**Không loại bỏ một nhãn chỉ vì thấy nó tăng series.** Nhãn <code>environment</code> hoặc <code>region</code> có thể là điều kiện bắt buộc để tránh gộp sai dữ liệu và cảnh báo. Mục tiêu là loại các chiều **không giới hạn hoặc không có giá trị vận hành**, giữ những chiều quan trọng theo hợp đồng.

## 11. Chẩn đoán nhãn thiếu và nhãn không thống nhất

### 11.1. Kiểm tra một target đang có nhãn nào

~~~promql
up{job="checkout-exporter"}
~~~

Xem kết quả dạng bảng của Prometheus để đối chiếu nhãn <code>service</code>, <code>environment</code>, <code>region</code>, <code>owner_team</code>. Có thể kiểm tra nhãn thiếu hoặc rỗng bằng matcher chuỗi rỗng:

~~~promql
# Target của job checkout-exporter thiếu/để rỗng nhãn service.
up{job="checkout-exporter",service=""}

# Target của job này thiếu/để rỗng owner_team.
up{job="checkout-exporter",owner_team=""}
~~~

Với PromQL, matcher <code>label=""</code> cũng có thể khớp series **không có nhãn đó**, vì nhãn vắng mặt được xử lý như giá trị rỗng trong matching. Dùng các truy vấn trên để kiểm tra target còn được scrape, kể cả khi <code>up=0</code>; nhưng target **đã bị loại hẳn** bằng <code>relabel_configs</code> sẽ không có series <code>up</code> tương ứng để kiểm tra.

### 11.2. Tìm phiên bản tên môi trường không thống nhất

~~~promql
count by (environment) (
  up{job="checkout-exporter"}
)
~~~

Nếu kết quả xuất hiện <code>prod</code> và <code>production</code>, đó là dấu hiệu metadata hoặc mapping đang lệch. Đếm target theo <code>service</code>, <code>region</code>, <code>owner_team</code> giúp kiểm tra phân phối:

~~~promql
count by (service, region, owner_team) (
  up{job="checkout-exporter"}
)
~~~

Đây là số **series <code>up</code> của các target hiện diện**, bao gồm cả target scrape lỗi <code>up=0</code>; không phải số request hay số phiên bản ứng dụng. Nếu <code>job</code> scrape nhiều endpoint trên cùng pod, số target cũng không nhất thiết bằng số pod.

### 11.3. Kiểm tra trong giao diện và cấu hình

| Triệu chứng | Vị trí kiểm tra | Hướng xử lý |
|---|---|---|
| <code>up</code> có nhưng thiếu <code>service</code> | Target labels, nguồn service discovery và relabeling | Kiểm tra key pod label/source label, quy tắc ánh xạ |
| Có cả <code>environment="prod"</code> và <code>environment="production"</code> | Kết quả <code>count by (environment)(up)</code> | Chuẩn hóa về enum duy nhất từ nguồn triển khai |
| <code>region</code> sai sau khi chuyển target sang cụm khác | Static config, cluster inventory hoặc relabel rule gắn vùng | Không hardcode cùng một vùng cho job chứa nhiều vùng |
| <code>owner_team</code> khác nhau giữa các replica | Service catalog, target labels của từng replica | Thống nhất ownership theo service và scope |
| PromQL cục bộ không lọc được <code>region</code> | Kiểm tra <code>external_labels</code> và target labels | Thêm nhãn region tại ingestion cho local query |
| Target biến mất hẳn khỏi trang Targets | Service Discovery, quy tắc <code>keep/drop</code> | Xác nhận metadata bắt buộc; tránh drop nhầm |
| Có nhãn <code>exported_service</code> | Xung đột nhãn từ exporter và target | Kiểm tra <code>honor_labels</code> và nguồn sự thật |
| Alert route tới nhóm mặc định | Labels trên alert, rule <code>sum by</code>, Alertmanager routing | Giữ hoặc gắn ownership một cách đáng tin |
| Số series tăng mạnh sau deploy | Nhãn instance/pod/version, số tổ hợp, histogram buckets | Loại nhãn động, chuẩn hóa metadata, giám sát series churn |

Trong vận hành, hãy so một target cụ thể ở **Status → Service Discovery** (metadata trước relabel) với **Status → Targets** (nhãn sau relabel), sau đó dùng PromQL để kiểm tra nhãn thực sự được ghi. Đó là ba góc nhìn khác nhau, không nên xem chúng đồng nhất.

## 12. Chuyển đổi từ bộ nhãn cũ sang bộ nhãn chuẩn

Giả sử hệ thống hiện có:

~~~text
api_requests_total{app="checkout",env="production",zone="sg-a",team="pay"}
~~~

Mục tiêu là:

~~~text
api_requests_total{
  service="checkout",
  environment="prod",
  region="ap-southeast-1",
  owner_team="payments"
}
~~~

Thứ tự chuyển đổi nên có kiểm chứng:

1. **Kiểm kê nhãn đang dùng.** Tìm nhãn cũ trong PromQL, recording rules, alerting rules, Alertmanager matchers, Grafana variables và các hệ thống nhận remote write.
2. **Chốt từ điển ánh xạ.** Ví dụ <code>app → service</code>, <code>env=production → environment=prod</code>. Nhưng <code>zone="sg-a"</code> là **availability zone**, không được tự coi là <code>region</code> nếu thiếu bảng ánh xạ chính thức. <code>team="pay"</code> cũng cần đối chiếu catalog trước khi chuyển thành <code>owner_team="payments"</code>.
3. **Sửa nguồn và relabeling.** Ưu tiên triển khai một lần tại tầng metadata/hạ tầng, giữ tên nhất quán giữa replica. Đối chiếu những series mới sau scrape.
4. **Cập nhật nơi tiêu thụ.** Chuyển dashboard, rule và route sang nhãn chuẩn; đối chiếu nhóm series và số lượng alert trước/sau. Đặc biệt tránh tổng hợp nhãn cũ và mới thành hai nhóm độc lập.
5. **Kết thúc giai đoạn chuyển tiếp.** Dữ liệu cũ vẫn có thể còn trong TSDB theo retention; kiểm tra biểu đồ lịch sử và nhu cầu query tương thích trước khi bỏ toàn bộ fallback.

Nếu cần giữ đồng thời nhãn cũ và mới trong một giai đoạn, hãy giới hạn thời gian, tính chi phí và **không hiểu việc thêm một key mới là miễn phí**: thay đổi tập nhãn làm thay danh tính series, có thể tạo lịch sử song song trong giai đoạn rollout. Không được xóa nhãn phân biệt các series sau ingestion nếu việc đó khiến hai chuỗi khác nhau trở thành cùng một danh tính.

## 13. Quy trình quản trị nhãn trong tổ chức

Để hợp đồng tồn tại lâu dài, cần phân chia trách nhiệm và kiểm tra định kỳ:

| Vai trò | Trách nhiệm |
|---|---|
| Nhóm ứng dụng | Instrument metric có ý nghĩa, giữ nhãn nghiệp vụ/cardinality hợp lý, tuân thủ service ID |
| Nhóm nền tảng/observability | Cấu hình discovery, relabeling, inventory region/cluster và kiểm tra nhãn chuẩn |
| Nhóm sở hữu dịch vụ | Duy trì <code>owner_team</code> trong service catalog; xác nhận người nhận cảnh báo khi chuyển giao |
| Nhóm SRE/on-call | Kiểm tra alerting rule giữ đủ nhãn và Alertmanager route đúng nhóm |
| Nhóm dashboard | Dùng biến và query dựa trên nhãn chuẩn, tách phạm vi prod/staging và tránh hiển thị dữ liệu sai |

Những kiểm tra nên có trong quá trình triển khai:

- Nhãn <code>service</code> thuộc danh sách dịch vụ đã đăng ký.
- <code>environment</code> thuộc enum được chấp nhận, <code>region</code> thuộc inventory vùng thực tế.
- <code>owner_team</code> tồn tại trong service catalog và có route hoặc fallback vận hành.
- Tất cả replica cùng phạm vi có nhãn logic giống nhau; các nhãn <code>instance</code>, <code>pod</code> khác nhau là bình thường.
- Không có request ID, email, user ID hoặc giá trị tùy biến không giới hạn trong nhãn.
- Chuyển owner/team hoặc region phải được phản ánh tại discovery/relabeling và được kiểm thử từ PromQL đến Alertmanager.

**Một lưu ý về staleness:** khi đổi giá trị nhãn, Prometheus coi tổ hợp mới là series mới; chuỗi cũ có thể vẫn còn trong dữ liệu lịch sử cho đến khi hết retention. Nếu một biểu đồ dùng range vector hoặc quy tắc tổng hợp khác nhau, nó có thể thể hiện giai đoạn chuyển tiếp không giống một instant query. Tránh giải thích việc một chuỗi biến mất sau deploy là “dịch vụ không có request” khi nguyên nhân là đổi nhãn.

## 14. Thực hành kiểm chứng đầu cuối

Hãy thực hành trong môi trường thử nghiệm với một exporter có metric <code>http_requests_total</code> và hai target của dịch vụ checkout.

**Bước 1 — Cấp nhãn target.** Dùng cấu hình scrape tĩnh ở phần 4; kiểm tra trang **Status → Targets** thấy cả hai target cùng <code>service="checkout"</code>, <code>environment="prod"</code>, <code>region="ap-southeast-1"</code>, <code>owner_team="payments"</code>.

**Bước 2 — So sánh raw và aggregated.** Trong Prometheus thử:

~~~promql
up{service="checkout",environment="prod"}

sum by (service, environment, region) (
  rate(http_requests_total{service="checkout"}[5m])
)

count by (service, environment, region, owner_team) (
  up{service="checkout"}
)
~~~

Query thứ nhất xem trạng thái từng target; query thứ hai gom tốc độ request; query thứ ba đếm target theo bộ nhãn vận hành. Chúng trả lời **ba câu hỏi khác nhau**.

**Bước 3 — Mô phỏng sai metadata.** Trong một bản sao cấu hình thử nghiệm, đổi <code>environment: prod</code> thành <code>environment: production</code> cho đúng một target. Quan sát <code>count by (environment)(up)</code> tách thành hai nhóm. Khôi phục giá trị chuẩn và xác nhận query thống nhất sau scrape.

**Bước 4 — Kiểm thử thiếu nhãn.** Bỏ <code>owner_team</code> tại một target thử nghiệm; chạy <code>up{service="checkout",owner_team=""}</code> để phát hiện. Đối chiếu nhãn trên alert nếu alerting rule có tổng hợp theo owner.

**Bước 5 — Kiểm thử routing.** Tạo sự kiện lỗi HTTP 5xx có kiểm soát, quan sát nhãn của alert ở Prometheus, kiểm tra Alertmanager route đến nhóm <code>payments</code> khi <code>environment="prod"</code>. Khi ownership thiếu, xác nhận receiver <code>triage</code> nhận được thay vì bỏ qua sự cố. URL mẫu trong bài phải được thay bằng receiver có thể nhận thông báo trong môi trường thử nghiệm.

**Bước 6 — Kiểm thử dashboard.** Tạo các biến Grafana theo nhãn chuẩn, chọn service checkout, environment prod và vùng ap-southeast-1; so sánh panel với cùng PromQL và khoảng thời gian trong Prometheus. Kiểm tra rằng không cộng traffic staging vào production.

Để kiểm tra cú pháp cấu hình và rule trong môi trường có các binary tương ứng, có thể dùng:

~~~bash
promtool check config prometheus.yml
promtool check rules service-errors.yml
amtool check-config alertmanager.yml
~~~

Những lệnh này kiểm tra **cấu hình**, không chứng minh dữ liệu nhãn thực tế đã đúng hay notification đã được gửi; việc đó cần kiểm chứng qua target, query, alert và receiver.

### Câu hỏi tự đánh giá

1. **Vì sao cần cả <code>job</code> và <code>service</code>?** <code>job</code> là nhóm cấu hình scrape; <code>service</code> là định danh logic của ứng dụng, có thể trải qua nhiều job/exporter.
2. **Dùng <code>external_labels.region</code> có đủ cho query local <code>up{region="..."}</code> không?** Không; local TSDB cần nhãn này được gắn vào series trước khi lưu.
3. **Đặt <code>owner_team</code> bằng tên người trực ca hôm nay có hợp lý không?** Không; nhãn nên đại diện cho nhóm ổn định, còn lịch trực được quản lý ở hệ thống nhận thông báo.
4. **Có nên tự thay environment thiếu thành prod?** Không; làm vậy có thể gắn sai phạm vi và khiến cảnh báo không đáng tin.
5. **Vì sao alert có thể mất nhãn owner?** Phép tổng hợp như <code>sum by (service)</code> đã loại nhãn đó khỏi kết quả; cần giữ nhãn cần cho routing hoặc áp dụng cơ chế bổ sung có nguồn đúng.
6. **Region và availability zone có thay thế nhau được không?** Không; zone là phạm vi con của region trong nhiều nền tảng, nên phải có bảng ánh xạ từ inventory nếu cần.

## 15. Tài liệu tham khảo chính thức

- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): quy tắc nhãn, tính nhất quán và nguy cơ cardinality cao.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>scrape_configs</code>, <code>relabel_configs</code>, <code>metric_relabel_configs</code>, <code>external_labels</code> và Kubernetes service discovery.
- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): danh tính series theo tên metric và tập nhãn.
- [Prometheus – Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): cách nhãn được giữ hoặc loại khi tổng hợp, phép so sánh và ghép vector.
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): nhãn và annotation của alerting rule.
- [Alertmanager – Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing tree, matchers, grouping và receiver.

Một bộ nhãn vận hành tốt phải giúp trả lời **dịch vụ nào, ở môi trường và vùng nào, do nhóm nào sở hữu**, đồng thời giữ đúng câu trả lời trên mọi target, recording rule, alert và dashboard. Hãy định nghĩa một hợp đồng có nguồn metadata tin cậy, gắn nhãn ở lớp phù hợp, kiểm tra nhãn sau ingestion và coi thay đổi nhãn như thay đổi hợp đồng dữ liệu. Khi đó PromQL, Grafana và Alertmanager mới có thể tổng hợp và điều phối sự cố nhất quán mà không làm cardinality tăng không kiểm soát.
