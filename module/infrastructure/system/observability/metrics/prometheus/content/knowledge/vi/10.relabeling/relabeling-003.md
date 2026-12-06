# source_labels, separator, regex, replacement và target_label

Trong một hệ thống Prometheus, service discovery có thể trả về một target với nhãn <code>__meta_kubernetes_pod_label_app="checkout"</code>, nhưng dashboard và alerting rules lại cần nhãn ổn định <code>service="checkout"</code>. Làm thế nào chuyển thông tin từ nhãn nguồn sang nhãn đích? Tại sao một rule nhìn có vẻ đúng vẫn không đặt được nhãn, hoặc vô tình làm mọi target biến mất khỏi danh sách scrape?

Đó là những bài toán của **relabeling**, cụ thể là năm trường cấu hình <code>source_labels</code>, <code>separator</code>, <code>regex</code>, <code>replacement</code> và <code>target_label</code>. Trong chương **Tái gán nhãn** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài học này giúp bạn hiểu đúng ý nghĩa từng trường, cách Prometheus xử lý chúng theo thứ tự, và cách dùng chúng để chuẩn hóa nhãn trước khi thu thập metrics, lưu TSDB, viết PromQL, recording/alerting rules hoặc đưa dữ liệu vào Grafana.

Sau bài học, bạn có thể:

- Đọc một <code>relabel_config</code> và tự tính **giá trị nhãn đầu ra**, không cần đoán bằng trực giác.
- Phân biệt nhãn nguồn, chuỗi đầu vào đã nối bằng separator, biểu thức chính quy RE2 và nhóm bắt <code>$1</code>, <code>$2</code>.
- Biết khi nào cần <code>target_label</code>, khi nào <code>regex</code> không khớp thì nhãn giữ nguyên, và khi nào action khác thực sự loại target.
- Áp dụng quy tắc cho nhãn tĩnh, metadata của Kubernetes/service discovery, nhãn kỹ thuật như <code>__address__</code> và nhãn metric như <code>__name__</code>.
- Kiểm tra quy tắc bằng <code>promtool</code>, giao diện Service Discovery/Targets và PromQL; hạn chế lỗi cardinality, xung đột tên và mất dữ liệu sau deploy.

## 1. Relabeling làm gì và chạy ở đâu?

Relabeling là cơ chế **biến đổi tập nhãn theo các quy tắc có thứ tự**. Trong ngữ cảnh scrape, target được phát hiện với một bộ nhãn ban đầu; các quy tắc trong <code>relabel_configs</code> lần lượt được áp dụng **trước khi thực hiện HTTP scrape**. Prometheus có thể giữ, bỏ, sửa nhãn hoặc thay đổi cả địa chỉ/cổng/path đích cần scrape.

~~~mermaid
flowchart LR
    SD["Service discovery<br/>nhãn thường + __meta_*"] --> R1["Relabel rule 1<br/>tạo/sửa label"]
    R1 --> R2["Relabel rule 2<br/>dùng kết quả rule 1"]
    R2 --> T{"Target được giữ?"}
    T -->|"Không"| D["Dropped target<br/>không scrape"]
    T -->|"Có"| S["HTTP scrape<br/>/metrics"]
    S --> MR["Metric relabeling<br/>trước ingest"]
    MR --> DB["TSDB"]
    DB --> Q["PromQL / Alerts / Grafana"]
~~~

Một thuật ngữ quan trọng:

- **Target relabeling:** cấu hình trong <code>scrape_configs[].relabel_configs</code>, chạy trên **nhãn target** trước scrape.
- **Metric relabeling:** cấu hình trong <code>scrape_configs[].metric_relabel_configs</code>, chạy trên **nhãn từng sample** sau scrape, trước ingestion. Không áp dụng cho những series được Prometheus tự sinh như <code>up</code>.
- **Write relabeling:** <code>remote_write[].write_relabel_configs</code>, xử lý nhãn samples trước khi gửi remote write; chạy sau khi thêm external labels trong pipeline remote write.
- **Alert relabeling:** <code>alert_relabel_configs</code>, xử lý nhãn alert trước khi gửi đến Alertmanager.

Những ngữ cảnh này sử dụng **cùng kiểu cấu hình relabeling** nhưng không có cùng thời điểm và nguồn nhãn đầu vào. Bài tập trung vào cách hoạt động của năm trường ở action <code>replace</code> và cách áp dụng an toàn cho target; những action như <code>keep</code>, <code>drop</code> được so sánh để tránh nhầm.

## 2. Năm trường cốt lõi và giá trị mặc định

Trong Prometheus, một rule thường có hình thức:

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [env, app]
    separator: ";"
    regex: 'prod;([a-z0-9_-]+)'
    replacement: '$1'
    target_label: service
~~~

Các trường và giá trị mặc định:

| Trường | Ý nghĩa | Mặc định / điều kiện |
|---|---|---|
| <code>source_labels</code> | Danh sách **tên nhãn nguồn**, được đọc theo thứ tự khai báo | Tùy chọn; nhãn nguồn không tồn tại được đọc là chuỗi rỗng |
| <code>separator</code> | Chuỗi nối **giữa các giá trị** lấy từ <code>source_labels</code> | <code>;</code> |
| <code>regex</code> | Biểu thức chính quy **RE2** dùng để so khớp chuỗi đã nối | <code>(.*)</code>; được neo ở **cả hai đầu** |
| <code>replacement</code> | Giá trị ghi vào nhãn đích khi regex khớp, có thể tham chiếu capture groups | <code>$1</code> |
| <code>target_label</code> | **Tên nhãn đích** nhận giá trị trong action <code>replace</code> | Bắt buộc đối với <code>replace</code> |

Ngoài năm trường đó, <code>action</code> quyết định **phải làm gì**; mặc định là <code>replace</code>. Vì thế, nếu bạn bỏ <code>action</code> nhưng khai báo <code>target_label</code>, Prometheus vẫn hiểu đây là thao tác thay giá trị khi regex khớp.

**Không nhầm tên nhãn với giá trị:** <code>source_labels: [env, app]</code> chỉ tên hai key đang có trên target. Giá trị cụ thể như <code>prod</code> và <code>checkout</code> được đọc **lúc rule chạy**, không viết trong mảng <code>source_labels</code>.

## 3. Cơ chế xử lý theo từng bước

Giả sử nhãn ban đầu của target:

~~~text
__address__="api-1.internal:8080"
job="api-exporter"
env="prod"
app="checkout"
region="ap-southeast-1"
~~~

Và rule:

~~~yaml
- action: replace
  source_labels: [env, app]
  separator: ";"
  regex: 'prod;([a-z0-9_-]+)'
  replacement: '$1'
  target_label: service
~~~

Prometheus thực hiện logic:

1. **Lấy giá trị** <code>env="prod"</code> và <code>app="checkout"</code>, giữ đúng thứ tự của <code>source_labels</code>.
2. **Nối** bằng <code>separator: ";"</code> thành <code>prod;checkout</code>.
3. **So khớp toàn bộ chuỗi** bằng RE2 <code>prod;([a-z0-9_-]+)</code>.
4. Regex khớp; phần trong dấu ngoặc bắt <code>checkout</code> thành **nhóm 1**.
5. Thay <code>$1</code> bằng <code>checkout</code>, rồi **ghi giá trị vào nhãn <code>service</code>**.

Kết quả sau rule:

~~~text
__address__="api-1.internal:8080"
job="api-exporter"
env="prod"
app="checkout"
region="ap-southeast-1"
service="checkout"       # Nhãn mới từ relabel
~~~

Các nhãn ban đầu **không tự bị xóa**; rule này chỉ thêm hoặc ghi đè <code>service</code>. Muốn loại <code>env</code> hay <code>app</code>, cần chủ động thiết kế bước khác, đồng thời kiểm tra không làm mất tính duy nhất giữa các series.

### Cùng rule, nhiều bộ dữ liệu đầu vào

| <code>env</code> | <code>app</code> | Chuỗi sau nối | Regex khớp? | Kết quả |
|---|---|---|---|---|
| <code>prod</code> | <code>checkout</code> | <code>prod;checkout</code> | Có | <code>service="checkout"</code> |
| <code>prod</code> | <code>identity-api</code> | <code>prod;identity-api</code> | Có | <code>service="identity-api"</code> |
| <code>staging</code> | <code>checkout</code> | <code>staging;checkout</code> | Không | Không sửa <code>service</code> |
| <code>prod</code> | *(nhãn vắng mặt)* | <code>prod;</code> | Không | Không sửa <code>service</code> |
| *(nhãn vắng mặt)* | <code>checkout</code> | <code>;checkout</code> | Không | Không sửa <code>service</code> |
| <code>prod</code> | <code>CheckOut</code> | <code>prod;CheckOut</code> | Không | Không sửa <code>service</code> |

Với action <code>replace</code>, **regex không khớp không có nghĩa là drop target**; Prometheus chỉ bỏ qua phép thay thế của rule ấy. Nếu cần chỉ scrape các target production, dùng action <code>keep</code> có chủ đích thay vì mong <code>replace</code> tự lọc.

## 4. <code>source_labels</code>: thứ tự và nhãn vắng mặt

<code>source_labels</code> là một **danh sách có thứ tự**. Quy tắc:

~~~yaml
source_labels: [env, app]
~~~

đọc khác:

~~~yaml
source_labels: [app, env]
~~~

Với <code>separator: ";"</code>, đầu vào lần lượt là <code>prod;checkout</code> và <code>checkout;prod</code>. Nếu chỉ đổi thứ tự mà giữ nguyên regex <code>prod;(.+)</code>, rule sẽ ngừng khớp.

### Thiếu nhãn được xử lý thành chuỗi rỗng

Prometheus không báo lỗi chỉ vì một key trong <code>source_labels</code> không tồn tại. Nó lấy giá trị rỗng <code>""</code>:

~~~text
source_labels: [environment, region]
environment = ""          (không tồn tại)
region = "ap-southeast-1"
separator = ";"
input = ";ap-southeast-1"
~~~

Nếu bạn dùng mặc định <code>regex: (.*)</code>, **chuỗi rỗng cũng khớp**. Vì vậy, một rule sao chép nhãn không được guard cẩn thận có thể ghi giá trị rỗng hoặc xử lý không như mong đợi.

Để chỉ ghi nhãn khi giá trị có ít nhất một ký tự, thường dùng:

~~~yaml
- source_labels: [__meta_kubernetes_pod_label_app]
  regex: '(.+)'
  target_label: service
  replacement: '$1'
  action: replace
~~~

Khi metadata <code>app</code> không tồn tại, <code>regex: '(.+)'</code> **không khớp** và rule không thay giá trị hiện tại của <code>service</code>. Điều này không tự biến metadata thiếu thành một lỗi scrape; cần một chính sách riêng để phát hiện và sửa metadata thiếu.

### Không suy ra quan hệ giữa nhãn chỉ từ tên key

Một số source label do target discovery cung cấp: <code>__meta_kubernetes_namespace</code>, <code>__meta_kubernetes_pod_label_app</code>, <code>__meta_consul_service</code>... Chúng **không tồn tại** ở mọi loại discovery. Nếu cấu hình dùng <code>static_configs</code> mà lấy <code>__meta_kubernetes_pod_label_app</code>, đầu vào thường rỗng vì không có metadata Kubernetes tương ứng.

Hãy kiểm tra **discovered labels thực tế** trước khi viết rule, thay vì sao chép YAML từ hệ thống discovery khác.

## 5. <code>separator</code>: nối giá trị trước khi regex xử lý

Nếu có nhiều <code>source_labels</code>, Prometheus ghép các giá trị với một chuỗi phân cách. Mặc định separator là dấu chấm phẩy <code>;</code>.

~~~yaml
- source_labels: [env, region]
  # Mặc định separator: ';'
  regex: 'prod;([a-z0-9-]+)'
  replacement: '$1'
  target_label: production_region
~~~

Với <code>env="prod"</code>, <code>region="ap-southeast-1"</code>, rule tạo:

~~~text
joined source  = "prod;ap-southeast-1"
capture group1 = "ap-southeast-1"
production_region = "ap-southeast-1"
~~~

### Thay separator để tạo chuỗi dễ phân tích

~~~yaml
- source_labels: [namespace, app]
  separator: "/"
  regex: '([a-z0-9-]+)/([a-z0-9-]+)'
  replacement: '$1/$2'
  target_label: workload
~~~

Với <code>namespace="payments"</code> và <code>app="checkout"</code>:

~~~text
joined = "payments/checkout"
capture 1 = "payments"
capture 2 = "checkout"
workload = "payments/checkout"
~~~

Điều cần kiểm soát: nếu giá trị nguồn **đã chứa separator**, regex dựa vào separator có thể phân tích sai. Ví dụ app có slash nhưng regex kỳ vọng chỉ một slash sẽ không khớp. Nếu nguồn không có schema kiểm soát, hãy chuẩn hóa giá trị trước, hoặc dùng quy tắc không mơ hồ, thay vì chọn separator tùy ý.

Separator là chuỗi ký tự thông thường; nó **không tự được escape** thành regex. Nếu dùng dấu chấm <code>.</code> làm separator rồi đưa vào regex, nhớ rằng dấu chấm của RE2 có ý nghĩa “một ký tự bất kỳ” trừ khi escape.

## 6. <code>regex</code>: RE2 và so khớp toàn chuỗi

Trường <code>regex</code> nhận một biểu thức thuộc cú pháp **RE2**. Prometheus **neo biểu thức ở cả hai đầu chuỗi đầu vào** đối với relabeling, nên:

~~~text
input = "checkout-api"
regex = "checkout"         -> KHÔNG khớp
regex = "checkout.*"       -> khớp
regex = ".*checkout.*"     -> khớp
regex = "(checkout)-api"   -> khớp, $1 = checkout
~~~

Đây là khác biệt hay bị bỏ qua khi người học quen với các API regex tìm chuỗi con. Nếu chỉ muốn xem tên có chứa cụm <code>checkout</code> ở bất cứ vị trí nào, dùng <code>.*checkout.*</code>; nếu muốn bắt đầu bằng checkout, dùng <code>checkout.*</code>. Không cần bổ sung <code>^</code>/<code>$</code> cho mỗi biểu thức nếu mục tiêu đã là toàn chuỗi.

### Các ký hiệu thường gặp

| Regex | Ý nghĩa trong bài | Ví dụ khớp |
|---|---|---|
| <code>(.*)</code> | Bắt 0 hoặc nhiều ký tự, mặc định | Chuỗi rỗng hoặc <code>checkout</code> |
| <code>(.+)</code> | Bắt ít nhất một ký tự | <code>checkout</code> nhưng không phải rỗng |
| <code>(prod\|staging\|dev)</code> | Một trong ba giá trị được phép | <code>staging</code> |
| <code>([a-z0-9_-]+)</code> | Bắt tên chữ thường, số, gạch dưới/gạch ngang | <code>checkout-api</code> |
| <code>prod;(.+)</code> | Chỉ nhận môi trường prod, bắt phần còn lại | <code>prod;checkout</code> |
| <code>.+\.internal</code> | Tên có hậu tố literal <code>.internal</code> | <code>api.internal</code> |

<code>regex</code> là RE2, **không phải mọi tính năng của PCRE**. Những biểu thức dựa vào lookahead/lookbehind hoặc backreference trong **pattern** không được RE2 hỗ trợ. Capture groups trong pattern vẫn có thể được dùng trong <code>replacement</code>.

Để tránh lỗi YAML escaping với backslash, có thể dùng **nháy đơn YAML** cho regex, ví dụ:

~~~yaml
- source_labels: [__address__]
  regex: '(.+)\.internal:([0-9]+)'
  replacement: '$1.metrics.svc:$2'
  target_label: __address__
  action: replace
~~~

Trong ví dụ, chỉ địa chỉ có dạng host kết thúc bằng <code>.internal:PORT</code> mới được thay đổi; regex không khớp thì địa chỉ giữ nguyên. Đường đi và DNS sau khi thay phải thực sự truy cập được từ Prometheus. Ví dụ chỉ mô tả **biến đổi địa chỉ**, không bảo đảm mạng đã được cấu hình.

## 7. <code>replacement</code>: literal và nhóm bắt <code>$1</code>, <code>$2</code>

Sau khi regex khớp, <code>replacement</code> quyết định **giá trị mới**. Nó có thể chứa chữ cố định, capture group hoặc kết hợp cả hai.

~~~yaml
- source_labels: [namespace, app]
  separator: ";"
  regex: '(.+);(.+)'
  replacement: '$1/$2'
  target_label: workload
~~~

Với input <code>payments;checkout</code>:

| Thành phần | Giá trị |
|---|---|
| Chuỗi gốc | <code>payments;checkout</code> |
| <code>$1</code> | <code>payments</code> |
| <code>$2</code> | <code>checkout</code> |
| Replacement sau nội suy | <code>payments/checkout</code> |
| Kết quả | <code>workload="payments/checkout"</code> |

Một số ví dụ khác:

~~~yaml
# Chuẩn hóa tên cũ "production" thành "prod" khi khớp chính xác.
- source_labels: [env]
  regex: 'production'
  replacement: prod
  target_label: environment

# Tạo prefix cố định và nội suy capture group.
- source_labels: [app]
  regex: '([a-z0-9_-]+)'
  replacement: 'svc_$1'
  target_label: service_id

# Chỉ sao chép giá trị app khi không rỗng.
- source_labels: [app]
  regex: '(.+)'
  target_label: service
  # replacement mặc định là '$1'
~~~

Trong replacement, Prometheus hỗ trợ cả cú pháp <code>$1</code> và <code>${1}</code>. Cú pháp có ngoặc nhọn đặc biệt hữu ích khi ghép nhóm bắt với chữ liền kề; ví dụ <code>${1}_api</code> tránh bị diễn giải nhầm thành một tên biến/capture khác. Dấu <code>$</code> ở đây là cú pháp **thế nhóm regex của Prometheus**, không phải biến shell.

Khi lưu YAML qua shell, Helm hoặc template engine, hãy chú ý tầng **nội suy bên ngoài**: nội dung cuối cùng nạp vào Prometheus phải giữ nguyên ký hiệu capture group mong muốn. Không cho shell tự thay <code>$1</code> khi bạn đang dựng tệp theo cách dễ bị shell expansion.

## 8. <code>target_label</code>: nhãn được viết và các nhãn đặc biệt

Với action <code>replace</code>, <code>target_label</code> là **tên key** sẽ nhận giá trị đã tạo từ replacement, không phải tên của một nhãn nguồn. Ví dụ:

~~~yaml
- source_labels: [__meta_kubernetes_pod_label_app]
  regex: '(.+)'
  replacement: '$1'
  target_label: service
  action: replace
~~~

Nhãn đích <code>service</code> sẽ tồn tại sau target relabeling nếu regex khớp và giá trị hợp lệ. Nếu <code>service</code> đã có sẵn, rule có thể **ghi đè** nó; cần xác định nguồn metadata nào có thẩm quyền và thứ tự các rule.

### Nhãn target đặc biệt

Trước scrape, Prometheus có những key nội bộ có ý nghĩa:

| Key nội bộ | Tác động khi gán qua target relabeling |
|---|---|
| <code>__address__</code> | Địa chỉ host:port dùng để scrape |
| <code>__scheme__</code> | Giao thức scrape, thường <code>http</code> hoặc <code>https</code> |
| <code>__metrics_path__</code> | Đường dẫn HTTP tới metrics |
| <code>__param_&lt;name&gt;</code> | Giá trị query parameter tương ứng dùng trong scrape |
| <code>__meta_*</code> | Metadata tạm do discovery đưa vào, tùy cơ chế |
| <code>__tmp*</code> | Nhãn trung gian do người thiết kế rule tạo khi cần |

Ví dụ ghi lại địa chỉ sang một cổng metrics cố định:

~~~yaml
# Ví dụ IPv4 trong Kubernetes: lấy pod IP, chuyển thành IP:8080.
- source_labels: [__meta_kubernetes_pod_ip]
  regex: '(.+)'
  replacement: '$1:8080'
  target_label: __address__
  action: replace
~~~

Sau rule, Prometheus scrape địa chỉ mới; nếu nhãn <code>instance</code> chưa được gán trước đó, nó thường mặc định nhận giá trị <code>__address__</code> sau relabeling. Đừng đổi <code>__address__</code> thành một tên máy ngẫu nhiên không phân giải được, vì target có thể có nhãn rất đẹp nhưng scrape vẫn <code>DOWN</code>. Với IPv6 cần xử lý dạng địa chỉ có ngoặc vuông đúng chuẩn; ví dụ này giả định IPv4 để minh họa.

Một cách thay path theo annotation:

~~~yaml
- source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
  regex: '(/.+)'
  replacement: '$1'
  target_label: __metrics_path__
~~~

Chỉ chấp nhận path bắt đầu bằng <code>/</code> và không rỗng. Metadata annotation trên đây giả định cluster có sử dụng key <code>prometheus.io/path</code>; không phải mọi Kubernetes cluster đều có annotation ấy.

**Quan trọng:** các nhãn bắt đầu bằng <code>__</code> thường bị loại khỏi nhãn target cuối cùng sau target relabeling. Muốn giữ một metadata trong TSDB để query, hãy **sao chép nó sang một tên nhãn thông thường** như <code>service</code>, <code>namespace</code> hoặc <code>region</code> trước khi kết thúc relabeling.

## 9. Cấu hình chạy được: kết hợp 5 trường với static_configs

Ví dụ dưới đây không cần Kubernetes. Hai target có chung nhãn <code>app</code>, <code>env</code> và <code>region</code> do <code>static_configs</code> gán. Mục tiêu là tạo <code>service</code>, <code>environment</code> và <code>scope</code> có ý nghĩa ổn định.

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout-exporter
    static_configs:
      - targets:
          - api-a.internal:8080
          - api-b.internal:8080
        labels:
          app: checkout
          env: prod
          region: ap-southeast-1

    relabel_configs:
      # 1) Chỉ copy app không rỗng sang service.
      - source_labels: [app]
        regex: '(.+)'
        target_label: service
        replacement: '$1'
        action: replace

      # 2) Chuẩn hóa enum môi trường đã biết.
      - source_labels: [env]
        regex: '(dev|staging|prod)'
        replacement: '$1'
        target_label: environment
        action: replace

      # 3) Ghép hai chiều theo separator tùy chọn.
      - source_labels: [environment, region]
        separator: "/"
        regex: '(prod)/([a-z0-9-]+)'
        replacement: '$1/$2'
        target_label: scope
        action: replace
~~~

Những label có hiệu lực dự kiến trên cả hai target:

~~~text
job="checkout-exporter"
app="checkout"
env="prod"
region="ap-southeast-1"
service="checkout"
environment="prod"
scope="prod/ap-southeast-1"
instance="api-a.internal:8080"   # hoặc api-b.internal:8080
~~~

**Thứ tự rule có ý nghĩa:** rule số 3 đọc <code>environment</code> đã được rule số 2 tạo; nếu đảo thứ tự, giá trị này chưa có và chuỗi đầu vào có thể thành <code>/ap-southeast-1</code>, khiến regex không khớp. Rule số 3 dùng <code>separator: "/"</code>, khác mặc định <code>;</code>, nên regex cũng phải dùng dấu slash.

Địa chỉ <code>api-a.internal</code>, <code>api-b.internal</code> chỉ là **DNS minh họa**. Nếu không phân giải được hoặc chưa có exporter trên cổng 8080, config vẫn có thể nạp nhưng scrape nhận <code>up=0</code>. Không đánh đồng một relabel rule đúng với một endpoint chắc chắn reachable.

Trong production, việc giữ đồng thời <code>env</code> và <code>environment</code> là quyết định chuyển đổi cần quản lý. Nếu hai tên đại diện cùng một chiều, về lâu dài nên chỉ có một hợp đồng nhãn chuẩn, sau khi đã kiểm tra dashboard/rules không còn phụ thuộc tên cũ.

## 10. Kubernetes discovery: sử dụng nhãn tạm <code>__meta_*</code>

Kubernetes pod discovery có thể cung cấp nhãn như <code>__meta_kubernetes_namespace</code> và <code>__meta_kubernetes_pod_label_app</code>. Rule thường có dạng:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      # Chỉ scrape pod đã opt-in bằng annotation.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: 'true'

      # Giữ lại namespace để query/alert.
      - source_labels: [__meta_kubernetes_namespace]
        regex: '(.+)'
        replacement: '$1'
        target_label: namespace

      # Chuyển tên app tạm thành service ổn định.
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: '(.+)'
        replacement: '$1'
        target_label: service

      # Có annotation path thì đổi __metrics_path__.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
        regex: '(/.+)'
        replacement: '$1'
        target_label: __metrics_path__
~~~

**Điều kiện cần hiểu trước khi dùng nguyên ví dụ:**

- Cluster phải thật sự có pod label <code>app</code> và annotation <code>prometheus.io/scrape</code>; chúng là chính sách instrumentation của tổ chức, **không tự có trên mọi pod**.
- <code>role: pod</code> có thể khám phá nhiều container/port; cấu hình thực tế thường cần các rule để chọn cổng metrics, lọc target không phù hợp, TLS/auth và policy Kubernetes.
- Nếu annotation scrape không tồn tại, quy tắc <code>keep</code> loại pod khỏi target scrape; không tạo <code>up=0</code> cho pod bị loại.
- Nhãn <code>__meta_*</code> chỉ có ý nghĩa ở giai đoạn target discovery/relabeling; một metric đã ingest không còn giữ nguyên các nhãn nội bộ đó.

### Phân biệt <code>replace</code> và <code>keep</code>

~~~yaml
# Có nhãn app thì ghi service; không có thì không ghi.
- source_labels: [__meta_kubernetes_pod_label_app]
  regex: '(.+)'
  target_label: service
  action: replace

# Chỉ giữ target có annotation scrape đúng "true".
- source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
  regex: 'true'
  action: keep
~~~

Rule đầu **không loại target** khi app thiếu; rule sau **loại target** nếu annotation không khớp <code>true</code>. Cả hai đều dùng <code>source_labels</code> và <code>regex</code>, nhưng khác ở **action**. Không thể nhìn chỉ hai trường đầu rồi kết luận tác động.

## 11. Phân biệt action <code>replace</code> với các action khác

Năm trường của bài không phải action nào cũng dùng theo cách giống nhau:

| Action | Dữ liệu được so khớp | Vai trò của các trường |
|---|---|---|
| <code>replace</code> | Giá trị các <code>source_labels</code> đã nối | Regex khớp → dùng <code>replacement</code> ghi <code>target_label</code> |
| <code>keep</code> | Giá trị các <code>source_labels</code> đã nối | Chỉ giữ target/sample khi regex khớp; không cần <code>target_label</code> |
| <code>drop</code> | Giá trị các <code>source_labels</code> đã nối | Loại target/sample khi regex khớp |
| <code>lowercase</code> / <code>uppercase</code> | Giá trị đã nối | Ghi chữ thường/chữ hoa vào <code>target_label</code>, không phụ thuộc capture regex như <code>replace</code> |
| <code>hashmod</code> | Giá trị đã nối | Hash và lấy modulus, ghi kết quả vào <code>target_label</code>; dùng khi phân chia target theo shard |
| <code>labelmap</code> | **Tên của các label hiện có**, không phải chuỗi từ <code>source_labels</code> | Regex chọn tên nguồn, <code>replacement</code> tạo **tên label mới**, sao chép giá trị |
| <code>labeldrop</code> / <code>labelkeep</code> | Tên label | Xóa label theo tên; cẩn trọng làm mất phân biệt series |

Ví dụ về <code>labelmap</code>:

~~~yaml
- action: labelmap
  regex: '__meta_kubernetes_pod_label_(app|environment|team)'
  replacement: '$1'
~~~

Nếu metadata có <code>__meta_kubernetes_pod_label_app="checkout"</code>, rule sẽ tạo nhãn <code>app="checkout"</code>. **Khác với <code>replace</code>**, <code>regex</code> trong <code>labelmap</code> khớp **tên key**, không phải giá trị <code>checkout</code>; <code>replacement</code> xác định **tên nhãn mới**, không phải giá trị mới.

Không áp dụng <code>labelmap</code> quá rộng với <code>regex: '__meta_kubernetes_pod_label_(.+)'</code> nếu pod có vô số nhãn động, nhãn không phù hợp hoặc nhãn chứa dữ liệu nhạy cảm. Chỉ giữ những key thực sự phục vụ truy vấn và vận hành.

## 12. Các rule chạy tuần tự: dùng nhãn trung gian <code>__tmp*</code>

Một bước có thể tạo nhãn cho bước sau đọc. Prometheus dành tiền tố <code>__tmp</code> cho nhãn trung gian không bị hệ thống dùng cho mục đích riêng.

~~~yaml
relabel_configs:
  # Bước 1: ghép namespace và app.
  - source_labels: [__meta_kubernetes_namespace, __meta_kubernetes_pod_label_app]
    separator: "/"
    regex: '(.+)/(.+)'
    replacement: '$1/$2'
    target_label: __tmp_workload

  # Bước 2: chỉ nhận các workload trong namespace payments.
  - source_labels: [__tmp_workload]
    regex: 'payments/(.+)'
    replacement: '$1'
    target_label: service
~~~

Nếu namespace là <code>payments</code> và app là <code>checkout</code>:

~~~text
Trước rule 1: __meta_kubernetes_namespace="payments"
              __meta_kubernetes_pod_label_app="checkout"
Sau rule 1:   __tmp_workload="payments/checkout"
Sau rule 2:   service="checkout"
~~~

Sau giai đoạn **target relabeling**, nhãn nội bộ bắt đầu bằng <code>__</code> như <code>__tmp_workload</code> sẽ bị loại khỏi tập nhãn được lưu. Đây là cách nối nhiều bước mà không đưa nhãn tạm vào TSDB.

**Không nhầm với lọc:** ở ví dụ trên, nếu namespace không phải payments thì rule số 2 chỉ **không đặt service**, target vẫn còn. Nếu yêu cầu **chỉ** scrape namespace payments, phải thêm action <code>keep</code> thích hợp (và kiểm tra tác động tới target discovery).

### Trường hợp target_label trùng với một key đã tồn tại

~~~yaml
- source_labels: [__meta_kubernetes_pod_label_team]
  regex: '(.+)'
  replacement: '$1'
  target_label: owner_team
~~~

Nếu <code>owner_team</code> đã được gán từ catalog ở rule trước, bước này có thể ghi đè nó bằng pod label. Việc thay đổi thứ tự rule có thể đổi **nhóm nhận alert**. Hãy định nghĩa một **nguồn sự thật** cho mỗi nhãn, và chỉ overwrite khi đó là chủ đích.

## 13. Metric relabeling: cùng cú pháp, khác dữ liệu đầu vào

Đối với <code>metric_relabel_configs</code>, source label có thể là nhãn từ **một sample metrics**, bao gồm tên metric ảo <code>__name__</code> dùng để chọn tên:

~~~yaml
scrape_configs:
  - job_name: app
    static_configs:
      - targets: ["app:8080"]
    metric_relabel_configs:
      # Loại các metric debug nếu không cần lưu TSDB.
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop

      # Gán nhãn operation ổn định cho các sample có nhãn op.
      - source_labels: [op]
        regex: '(.+)'
        replacement: '$1'
        target_label: operation
        action: replace
~~~

Các điểm khác biệt:

- Target relabeling thay đổi **mục tiêu scrape** và nhãn mục tiêu trước HTTP request.
- Metric relabeling xử lý **mẫu đã được scrape**, nên không sửa được lỗi DNS, HTTP 404 hoặc scrape timeout.
- Metric relabeling có thể giảm số series/samples **được ingest** nhưng thường **không giảm** khối lượng dữ liệu exporter đã gửi qua mạng và chi phí parse payload.
- Các series tự sinh trong quá trình scrape như <code>up</code> không chịu ảnh hưởng của <code>metric_relabel_configs</code>.
- Trong target relabeling thông thường không có nhãn metric <code>__name__</code> để match; muốn lọc theo **tên metric**, dùng metric relabeling tại giai đoạn phù hợp.

Ví dụ phân biệt:

~~~text
up{job="app"} = 1
debug_queue_length{job="app"} không xuất hiện trong TSDB
~~~

Hai điều này có thể cùng đúng: scrape thành công nhưng <code>debug_queue_length</code> bị loại theo <code>metric_relabel_configs</code>.

## 14. Kiểm tra rule: từ config đến nhãn thật của target

Một quy trình xác minh cần có **cấu hình hợp lệ** lẫn **kết quả thực tế**.

### Bước 1 — Kiểm tra trước khi áp dụng

~~~bash
promtool check config prometheus.yml
~~~

Lệnh phát hiện nhiều lỗi cú pháp và ràng buộc cấu hình, nhưng **không chứng minh** các <code>__meta_*</code> thực tế có tồn tại hoặc DNS/HTTP target có hoạt động.

Trên các phiên bản có lệnh hỗ trợ khám phá dịch vụ, có thể chạy:

~~~bash
# Tên job phải đúng job_name trong prometheus.yml.
promtool check service-discovery prometheus.yml kubernetes-pods
~~~

Lệnh này yêu cầu service discovery của job và báo cáo kết quả **bao gồm relabeling**. Nó có thể cần quyền truy cập Kubernetes/cloud API, credential và kết nối mạng tương ứng; không thể coi kết quả trống là lỗi regex nếu nguồn discovery không trả target.

### Bước 2 — Đối chiếu trước/sau relabel

Trên Prometheus, mở **Status → Service Discovery** để xem metadata và trạng thái relabeling, rồi **Status → Targets** để xem active targets, endpoint và labels sau relabeling. Với API:

~~~bash
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

Trong response, các field như <code>discoveredLabels</code>, <code>labels</code>, <code>scrapeUrl</code>, <code>health</code> giúp đối chiếu:

~~~text
Discovered labels:
  __meta_kubernetes_namespace="payments"
  __meta_kubernetes_pod_label_app="checkout"

Active target labels:
  namespace="payments"
  service="checkout"
  job="kubernetes-pods"
  instance="10.0.2.15:8080"
~~~

Thông tin trên là minh họa. Địa chỉ thực tế, số label và DNS phụ thuộc môi trường. Nếu target **không có** trong active targets, kiểm tra dropped targets và rule <code>keep/drop</code>; nó không nhất thiết là lỗi scrape <code>up=0</code>.

### Bước 3 — Kiểm tra kết quả trong PromQL

~~~promql
up{job="kubernetes-pods",service="checkout"}

count by (namespace, service) (
  up{job="kubernetes-pods"}
)

sum by (service) (
  rate(http_requests_total{job="kubernetes-pods"}[5m])
)
~~~

Truy vấn đầu xác nhận target còn được scrape và có nhãn <code>service</code>. Truy vấn thứ hai kiểm tra phân bố nhãn. Truy vấn thứ ba chỉ có kết quả nếu exporter thực sự cung cấp counter <code>http_requests_total</code>; không có metric ấy **không chứng minh relabeling sai**.

Nhớ rằng <code>up=1</code> đo thành công scrape, không khẳng định ứng dụng đang phục vụ nghiệp vụ tốt. Đừng tự gắn <code>environment="prod"</code> cho target không rõ môi trường để buộc nó xuất hiện trong dashboard; phải sửa nguồn metadata và hợp đồng nhãn.

## 15. Lỗi phổ biến và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
|---|---|---|
| Rule <code>replace</code> không tạo <code>service</code> | <code>source_labels</code> sai tên hoặc regex không match toàn chuỗi | Đối chiếu discovered labels, chuỗi nối và regex |
| Match <code>env=prod</code> thất bại | Dùng regex <code>production</code> hoặc case không đúng | Xác nhận enum đầu vào; dùng regex đầy đủ với case chuẩn |
| Thiếu dấu <code>;</code> trong regex | Quên separator mặc định khi có nhiều nhãn | Tính lại chuỗi nguồn theo thứ tự; đặt separator rõ ràng |
| Regex <code>api</code> không match <code>checkout-api</code> | Regex relabel được neo toàn chuỗi | Dùng <code>.*api.*</code> nếu thực sự muốn match chuỗi con |
| Output bị trống | Source vắng mặt, regex <code>(.*)</code> match rỗng hoặc capture sai | Dùng <code>(.+)</code> và bổ sung kiểm tra metadata |
| Dùng <code>target_label</code> nhưng target biến mất | Có rule <code>keep</code>/<code>drop</code> khác đang lọc | Xem **tất cả** rule theo thứ tự và danh sách dropped targets |
| Query không thấy <code>__meta_*</code> | Nhãn nội bộ bị xóa sau target relabeling | Copy sang nhãn thường như <code>service</code> |
| Mọi target của hai job có cùng <code>instance</code> | Ghi đè instance cố định sai cách | Kiểm tra nhãn khác biệt và danh tính series |
| Cardinality TSDB tăng sau rollout | Copy hàng loạt nhãn pod, request ID hoặc version không ổn định | Giới hạn key/giá trị, xem series churn và TSDB |
| <code>up=1</code> nhưng thiếu metric | <code>metric_relabel_configs</code> lọc sample hoặc exporter không xuất | So raw exporter với TSDB, số sample trước/sau relabel |
| Cấu hình hợp lệ nhưng target DOWN | <code>__address__</code>, <code>__scheme__</code> hoặc path đổi sai | Xem Scrape URL, Last Error, kiểm tra từ mạng Prometheus |
| Alert được gửi tới sai nhóm | <code>owner_team</code> bị ghi đè bởi rule sau | Kiểm tra nguồn metadata, thứ tự relabel và alert labels |

### Ba phép thử đơn giản khi debug

1. **Viết ra chuỗi input thật** bằng cách thay từng source label với giá trị tìm thấy trong discovered labels. Đừng đoán dựa vào tên key.
2. **So regex với toàn bộ input**: kể cả separator, chữ hoa/chữ thường và dấu đặc biệt; phân biệt <code>.*</code> với <code>.+</code>.
3. **Đi qua từng rule theo thứ tự**: giá trị đầu ra của rule trước là đầu vào của rule sau; kiểm tra cả action có thể drop, ghi đè hoặc đổi địa chỉ scrape.

## 16. Migration, cardinality và ranh giới an toàn

Relabeling có thể đổi tên một series mà không đổi code exporter, nhưng nó là **thay đổi dữ liệu quan sát được**. Nếu <code>service</code> đổi từ <code>checkout-v2</code> sang <code>checkout</code>, Prometheus coi đây là **tập nhãn khác**; chuỗi thời gian mới có thể bắt đầu tại thời điểm rollout, còn dữ liệu cũ tồn tại tới khi hết retention.

Một cách chuyển đổi hợp lý:

1. **Ghi hợp đồng nhãn:** tên key mới, nguồn dữ liệu chuẩn, regex chấp nhận và danh sách giá trị dự kiến.
2. **Đối chiếu người tiêu thụ:** PromQL, recording rules, alerting rules, Grafana dashboards, remote write và bộ định tuyến Alertmanager.
3. **Test với dữ liệu discovered thực:** kiểm tra target có nhãn thiếu, tên bất thường, namespace khác, IP/port không đúng và nhãn chứa dấu đặc biệt.
4. **Triển khai thử trên một job/cluster:** kiểm tra target count và các nhãn mới sau relabel; không chỉ xem file YAML.
5. **Theo dõi scrape success và số series:** so <code>up</code>, <code>scrape_samples_scraped</code>, nhãn/cardinality trước/sau; kiểm tra các rule có bị tách nhóm không.
6. **Cập nhật các consumer và kết thúc giai đoạn tương thích:** tránh giữ đồng thời nhiều key đồng nghĩa vô thời hạn.

Đặc biệt cẩn trọng khi dùng:

- <code>target_label: __address__</code> hoặc <code>__scheme__</code>: một giá trị sai có thể làm **toàn bộ scrape hỏng**.
- <code>labeldrop</code>/<code>labelkeep</code>: xóa một nhãn phân biệt hai series có thể khiến chúng va chạm danh tính.
- <code>labelmap</code> với regex quá rộng: đưa hàng loạt pod labels hoặc metadata động vào TSDB, tăng cardinality.
- <code>owner_team</code>, <code>environment</code>, <code>region</code>: sai metadata có thể gây sai tuyến alert, cộng nhầm môi trường hoặc che khuất lỗi vùng.
- Nhãn nhạy cảm: không sao chép user ID, email, token, thông tin bí mật vào series chỉ vì chúng xuất hiện trong metadata; nhãn có thể được lưu và xuất sang nhiều hệ thống.

Không nên dùng relabeling như một cách “chữa cháy” mọi lỗi nguồn. Nếu một nhãn dịch vụ luôn sai trên từng pod, ưu tiên sửa catalog hoặc deployment metadata, rồi dùng relabeling có kiểm chứng để chuẩn hóa khi cần.

## 17. Bài tập vận dụng có đáp án

### Bài 1 — Tính nhãn đầu ra theo năm trường

Target có <code>env="prod"</code>, <code>app="search-api"</code>. Rule:

~~~yaml
- source_labels: [env, app]
  regex: 'prod;(.+)'
  target_label: service
~~~

**Đáp án:** separator mặc định <code>;</code> tạo <code>prod;search-api</code>, regex khớp, replacement mặc định <code>$1</code> tạo <code>service="search-api"</code>. Action mặc định là <code>replace</code>.

### Bài 2 — Đảo thứ tự nguồn

Vẫn dữ liệu trên, nhưng đổi <code>source_labels: [app, env]</code> và giữ nguyên regex. **Đáp án:** input thành <code>search-api;prod</code>, không khớp <code>prod;(.+)</code>; <code>service</code> không bị cập nhật. Target **không tự bị drop**.

### Bài 3 — Nhãn nguồn không tồn tại

Rule dùng <code>source_labels: [namespace, app]</code>, separator <code>/</code>, regex <code>(.+)/(.+)</code>, nhưng thiếu namespace. **Đáp án:** input là <code>/search-api</code>; nhóm đầu yêu cầu ít nhất một ký tự nên không khớp. Cần bổ sung metadata, không lấy app làm namespace giả định.

### Bài 4 — <code>regex</code> neo ở hai đầu

Input <code>payment-service</code>. Regex nào khớp khi cần nhận bất cứ chuỗi nào chứa chữ service?

~~~yaml
regex: '.*service.*'
~~~

**Đáp án:** regex <code>service</code> đơn lẻ không khớp vì Prometheus so toàn chuỗi; dùng <code>.*service.*</code> nếu mục tiêu là substring match.

### Bài 5 — Dùng hai nhóm bắt

Cho <code>namespace="billing"</code> và <code>app="worker"</code>. Hãy tạo <code>workload="billing-worker"</code>:

~~~yaml
- source_labels: [namespace, app]
  separator: ";"
  regex: '(.+);(.+)'
  replacement: '$1-$2'
  target_label: workload
~~~

**Đáp án:** input <code>billing;worker</code>, <code>$1=billing</code>, <code>$2=worker</code>, tạo <code>workload="billing-worker"</code>.

### Bài 6 — Replace không phải filter

Rule <code>replace</code> có regex <code>prod;(.+)</code> nhưng target staging không khớp. Target có bị loại không? **Không.** Nếu chính sách chỉ scrape production, sử dụng <code>action: keep</code> trên <code>env</code> và regex <code>prod</code>, sau khi xác nhận rằng việc drop các target khác là chủ đích.

### Bài 7 — <code>__name__</code> xuất hiện ở đâu?

Muốn bỏ các metric có tên bắt đầu bằng <code>debug_</code> nhưng giữ target và metric khác. **Đáp án:** dùng <code>metric_relabel_configs</code>, <code>source_labels: [__name__]</code>, <code>regex: 'debug_.*'</code>, <code>action: drop</code>. Không dùng target relabeling để lọc trực tiếp tên metric chưa được scrape.

### Bài 8 — Rule order và alert owner

Hai rule cùng ghi <code>owner_team</code>: rule đầu dùng catalog, rule sau dùng pod label. Kết quả cuối thuộc nguồn nào? **Nếu rule sau match và thực hiện replace, nhãn cuối lấy từ pod label.** Vì vậy, nếu catalog là nguồn sự thật, phải sửa thứ tự/quy tắc và test alerts trước khi triển khai.

## 18. Tài liệu tham khảo chính thức

- [Prometheus – Configuration / relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): định nghĩa chính xác của <code>source_labels</code>, <code>separator</code>, <code>regex</code>, <code>replacement</code>, <code>target_label</code>, action và giá trị mặc định.
- [Prometheus – Configuration / metric_relabel_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#metric_relabel_configs): vị trí áp dụng sau scrape, trước ingest và ngoại lệ của series tự sinh.
- [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/targets</code> và thông tin discovered/active target.
- [Prometheus – promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): <code>check config</code> và <code>check service-discovery</code>.
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế nhãn ổn định, tính nhất quán và kiểm soát cardinality.
- [Prometheus – Use file-based service discovery](https://prometheus.io/docs/guides/file-sd/): ví dụ discovery và relabeling khi có danh sách target động.

**Kết luận:** hãy đọc một quy tắc <code>replace</code> như một phép biến đổi tuần tự: **lấy giá trị theo thứ tự từ <code>source_labels</code> → nối bằng <code>separator</code> → so khớp toàn chuỗi bằng RE2 <code>regex</code> → nội suy <code>replacement</code> → ghi vào <code>target_label</code>**. Regex không khớp thì không ghi, không tự loại target; muốn lọc cần action phù hợp. Chỉ khi áp dụng đúng thứ tự rule, đúng nguồn metadata và xác minh nhãn thực tế sau relabeling, Prometheus mới có tập time series ổn định cho PromQL, alerting rules, TSDB và Grafana.
