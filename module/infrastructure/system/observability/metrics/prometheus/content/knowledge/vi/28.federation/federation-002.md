# Endpoint /federate và tham số match[] để chọn chuỗi

Giả sử tổ chức vận hành ba cụm Kubernetes ở ba khu vực. Mỗi cụm có Prometheus riêng thu thập hàng trăm nghìn time series ở độ phân giải 15 giây. Nhóm SRE muốn một Prometheus trung tâm có thể xem **error rate, request rate và latency p95 theo service/region** để làm dashboard Grafana và alert cấp hệ thống. Nếu trung tâm kéo toàn bộ raw metrics từ ba cụm, số series, HTTP payload, CPU và dung lượng TSDB đều có thể tăng đáng kể. Nếu chỉ chọn một số recording rules tổng hợp ở từng cụm, trung tâm vẫn có bức tranh toàn cục mà không phải sao chép mọi nhãn pod/instance.

**Federation** là cơ chế một Prometheus **scrape các time series được chọn từ Prometheus khác**. Giao diện trọng tâm là <code>GET /federate</code> với tham số lặp <code>match[]</code>, dùng instant vector selectors để chỉ rõ dữ liệu nào cần phơi bày. Hiểu đúng selector, nhãn và thời điểm lấy mẫu là điều kiện để federation không làm sai số liệu hoặc gây bùng nổ cardinality.

Bài này thuộc chương **Federation** của module **OBSERVABILITY_METRICS_PROMETHEUS**: vận hành Prometheus từ scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana đến hiệu năng và cardinality. Nội dung tập trung vào endpoint và chọn chuỗi, nhưng sẽ liên kết đầy đủ đến kiến trúc, nhãn, truy vấn, bảo mật, kiểm thử và lỗi thực tế.

> **Phạm vi:** Những URL/hostname, metrics và dữ liệu trong ví dụ là giả định cho lab. Bài không hướng dẫn mở endpoint Prometheus ra Internet. Không có lệnh HTTP nào trong ví dụ đã được thực thi trên hệ thống thật khi soạn nội dung.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích federation là cơ chế **pull từ Prometheus nguồn**, khác scrape exporter, Remote Write, Remote Read, federation qua query API và backup.
2. Gọi <code>/federate</code> bằng <code>curl</code> với <code>match[]</code> được URL-encode hợp lệ.
3. Hiểu vì sao bắt buộc có **ít nhất một** <code>match[]</code> và mỗi giá trị là **instant vector selector**, không phải PromQL expression tùy ý.
4. Phân biệt **nhiều <code>match[]</code> = OR (union)** và **nhiều label matchers trong một selector = AND**.
5. Chọn theo <code>__name__</code>, <code>job</code>, <code>service</code>, <code>environment</code>, <code>region</code> bằng exact/regex/negative matchers có kiểm soát.
6. Viết <code>scrape_configs</code> phía nhận với <code>metrics_path: /federate</code>, <code>params: {'match[]': [...]}</code> và <code>honor_labels: true</code>.
7. Giải thích xung đột nhãn <code>job/instance</code>, tác dụng của external labels, timestamps gốc và nguy cơ trùng series.
8. Phân biệt **giá trị hiện hành** trả bởi federation với các truy vấn lịch sử qua <code>/api/v1/query_range</code>.
9. Chọn recording rules tổng hợp ở nguồn để federate thay vì kéo mọi raw series từ pod/instance.
10. Ước lượng chi phí HTTP payload, số series, scrape cadence, retention TSDB cấp trên và tác động Grafana/alerting.
11. Biết giới hạn/staleness của federation, gồm trường hợp source target stale hoặc downstream scrape thất bại.
12. Kiểm thử native histogram qua federation bằng Protobuf scrape khi phiên bản cho phép.
13. Thiết kế quy trình preview chỉ đọc, canary, monitoring, rollback và phân quyền an toàn.
14. Chẩn đoán các lỗi phổ biến: 400 do selector, No data, nhãn bị đổi, scrape timeout, trùng dữ liệu, histogram thiếu và lưu trữ phình.

## 2. Federation được dùng khi nào?

~~~mermaid
flowchart TB
    A["Exporters vùng A"] --> PA["Prometheus vùng A<br/>raw + recording rules"]
    B["Exporters vùng B"] --> PB["Prometheus vùng B<br/>raw + recording rules"]
    C["Exporters vùng C"] --> PC["Prometheus vùng C<br/>raw + recording rules"]
    PA -->|"/federate?match[]=..."| PG["Prometheus trung tâm<br/>selected aggregated series"]
    PB -->|"/federate?match[]=..."| PG
    PC -->|"/federate?match[]=..."| PG
    PG --> G["Grafana / global alerting"]
~~~

Có hai kiểu sử dụng điển hình được tài liệu Prometheus mô tả:

| Kiểu | Tình huống | Điều nên federate |
|---|---|---|
| **Hierarchical federation** | Nhiều datacenters/clusters với Prometheus khu vực và Prometheus toàn cục | Chọn recording metrics đã tổng hợp theo service/region, không kéo hết labels instance |
| **Cross-service federation** | Prometheus của service cần vài chỉ số cơ sở hạ tầng từ Prometheus cluster khác | Một nhóm metrics được giới hạn theo job/namespace/service cần cho alert hoặc điều tra |

Federation không tự tạo hệ thống lưu trữ dài hạn có HA/deduplication/retention riêng. Nếu yêu cầu chính là lưu **toàn bộ raw samples nhiều tháng**, remote write tới long-term backend hoặc kiến trúc query như Thanos/Mimir có thể phù hợp hơn, tùy hệ sinh thái. Không dùng federation như lệnh “copy lịch sử từ A sang B”.

## 3. Endpoint <code>/federate</code> trả dữ liệu gì?

Prometheus nguồn cung cấp endpoint:

~~~http
GET /federate?match[]=up
~~~

Nó trả các **giá trị gần nhất còn hợp lệ tại thời điểm truy vấn** của tập time series phù hợp selector. Đó là một **ảnh chụp trạng thái hiện tại**, không phải tập samples lịch sử từ lúc series ra đời. Response dùng định dạng **metrics exposition** có thể được Prometheus đích scrape, không phải cấu trúc JSON <code>status/data/resultType/result</code> của HTTP query API.

Ví dụ **nội dung minh họa** của một lần gọi có selector <code>up{job="node"}</code>:

~~~text
# TYPE up untyped
up{instance="node-a:9100",job="node"} 1 1796169600000
up{instance="node-b:9100",job="node"} 0 1796169600000
~~~

Ví dụ timestamps là Unix **milliseconds** và số liệu minh họa, không phải samples thật. Exposition từ federation có thể chứa **timestamps của samples nguồn**, nên người nhận phải hiểu <code>honor_timestamps</code> và stale data.

### Ba điều thường bị hiểu sai

- Gọi <code>/federate</code> một lần **không trả 24 giờ raw samples**, kể cả source giữ 30 ngày dữ liệu.
- Phía đích scrape mỗi 60 giây **không có** toàn bộ samples nguồn nếu nguồn scrape mỗi 15 giây; nó chỉ chọn các giá trị được nguồn phơi bày tại mỗi lần đích gọi.
- <code>/federate</code> **không tự thực thi** một biểu thức PromQL tùy ý như <code>sum(rate(...))</code>; để phơi bày kết quả tổng hợp, thường tạo **recording rule** tại nguồn trước.

## 4. <code>match[]</code> là tham số gì?

Endpoint yêu cầu **ít nhất một** tham số URL có tên chính xác:

~~~text
match[]
~~~

Mỗi giá trị là **instant vector selector** chọn tập series ở nguồn:

~~~text
match[]=up
match[]=http_requests_total{job="checkout"}
match[]={job="prometheus"}
match[]={__name__=~"service:.*",region="ap-southeast-1"}
~~~

Ở đây dấu <code>[]</code> là **một phần tên parameter**, không biểu thị range selector của PromQL. Nó cho biết **tham số có thể lặp lại nhiều lần** trong URL. Còn <code>{...}</code> là danh sách các label matchers trong **một** selector.

Đừng viết:

~~~text
# SAI: parameter tên match, không phải match[].
?match=up

# SAI: đây là range selector thay vì instant selector.
?match[]=http_requests_total[5m]

# SAI: một biểu thức PromQL hoàn chỉnh, không phải series selector.
?match[]=sum(rate(http_requests_total[5m]))
~~~

Mỗi kiểu dữ liệu nguồn đều được chọn bằng series selector phù hợp. Khi cần biểu thức như <code>rate</code>, <code>sum by</code>, <code>histogram_quantile</code>, hãy tính qua recording rules hoặc query API tùy mục đích, chứ không nhét công thức vào <code>match[]</code>.

## 5. Cách gọi <code>/federate</code> với <code>curl</code>

Trong lab Prometheus nguồn nằm ở <code>http://127.0.0.1:9090</code>:

~~~bash
# READ-ONLY: lấy giá trị hiện tại của tất cả series tên up.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up'

# READ-ONLY: chỉ lấy up của job node.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="node"}'

# READ-ONLY: theo tên metric và hai labels.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=http_requests_total{service="checkout",environment="prod"}'
~~~

<code>--get</code> đặt các <code>--data-urlencode</code> vào **query string của GET**; <code>--data-urlencode</code> xử lý những ký tự như <code>{}</code>, <code>[]</code>, dấu ngoặc kép, dấu phẩy và regex. <code>-g</code> tắt URL globbing của curl, hữu ích khi URL chứa dấu ngoặc vuông; với trường hợp này vẫn nên encode toàn bộ selector.

**Không tự dùng lệnh POST** với <code>/federate</code> như thể đây là endpoint Remote Write. Đây là giao diện federation cho downstream **scrape GET**, không phải endpoint nhận dữ liệu.

## 6. Nhiều <code>match[]</code> là OR, không phải AND

Theo tài liệu chính thức: khi có nhiều tham số <code>match[]</code>, endpoint chọn **hợp tập** tất cả series match với **bất kỳ** selector nào.

~~~bash
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="prometheus"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="prometheus"}'
~~~

Giả sử nguồn có:

~~~text
up{job="prometheus",instance="prom-a:9090"}
up{job="node",instance="node-a:9100"}
process_start_time_seconds{job="prometheus",instance="prom-a:9090"}
process_start_time_seconds{job="node",instance="node-a:9100"}
~~~

Response chỉ chọn hai series:

~~~text
up{job="prometheus",instance="prom-a:9090"}
process_start_time_seconds{job="prometheus",instance="prom-a:9090"}
~~~

**Không phải** tìm một series vừa có tên <code>up</code> vừa có tên <code>process_start_time_seconds</code> (điều đó bất khả). Đây là hợp tập logic:

~~~text
match[] A = tập series thỏa selector A
match[] B = tập series thỏa selector B

Kết quả = A ∪ B
~~~

Nếu một series khớp cả hai selectors, nó được chọn theo **hợp tập**, không vì trùng điều kiện mà cố ý tạo hai bản sao của cùng series trong một response.

## 7. Nhiều label matchers trong **một** selector mới là AND

Ví dụ:

~~~text
match[]={__name__="http_requests_total",service="checkout",environment="prod",region="vn"}
~~~

Nghĩa là series cần thỏa **đồng thời**:

1. Tên metric là <code>http_requests_total</code>.
2. <code>service="checkout"</code>.
3. <code>environment="prod"</code>.
4. <code>region="vn"</code>.

Ngược lại:

~~~text
match[]={service="checkout"}
match[]={environment="prod"}
~~~

cho hợp tập: **mọi series của checkout** cộng **mọi series ở prod**; nó rộng hơn rất nhiều so với chỉ checkout **trong prod**.

### Ví dụ ngân sách do selector sai

~~~text
{service="checkout"}  →  150.000 series
{environment="prod"}  →  800.000 series
Giao nhau checkout AND prod → 120.000 series
Hợp tập OR                → 830.000 series
~~~

Số lượng minh họa, nhưng sai sót thiết kế là thật: tách hai nhãn mong muốn thỏa đồng thời thành **hai <code>match[]</code>** có thể làm downstream ingest nhiều lần lượng dữ liệu dự kiến.

## 8. Bảng cách chọn chuỗi bằng <code>match[]</code>

| Mục tiêu | Selector trong một <code>match[]</code> | Lưu ý |
|---|---|---|
| Một metric | <code>up</code> | Có thể rất rộng qua toàn jobs |
| Một metric theo job | <code>up{job="node"}</code> | Gọn, dễ kiểm |
| Mọi metric một job | <code>{job="api-server"}</code> | **Rộng**, match mọi metric có job đó |
| Một metric theo service và môi trường | <code>http_requests_total{service="checkout",environment="prod"}</code> | AND các điều kiện |
| Một nhóm metric names bằng regex | <code>{__name__=~"service:.*"}</code> | Regex áp dụng tên metric |
| Các Counter có suffix | <code>{__name__=~".*_total",job="api"}</code> | Có thể match những Counter không mong muốn |
| Nhóm recording rules có prefix | <code>{__name__=~"service:.*:rate5m"}</code> | Cần chuẩn hóa convention rule names |
| Trừ metrics debug | <code>{job="api",__name__!~"debug_.*"}</code> | Kiểm thực tế regex và label thiếu |
| Hai service cụ thể | <code>{service=~"checkout|billing",environment="prod"}</code> | Một selector, AND với environment |
| Một vùng | <code>{region="vn",environment="prod"}</code> | Giữ region làm contract nhất quán |

Đừng dùng <code>{__name__=~".*"}</code> hoặc selector tương đương **match gần như tất cả** như mặc định federation. Nó có thể không hợp lệ theo quy tắc vector selector khi mọi matcher đều match chuỗi rỗng; kể cả một selector rất rộng hợp lệ, việc kéo toàn bộ raw data có thể gây timeout và cardinality lớn.

## 9. Regex, anchors và nhãn không tồn tại

PromQL dùng regex kiểu **RE2**, và label regex matchers được hiểu là **anchored toàn bộ**. Ví dụ:

~~~text
{__name__=~"service:.*"}
~~~

match các tên bắt đầu bằng <code>service:</code>, còn:

~~~text
{__name__=~".*service.*"}
~~~

match tên có chứa <code>service</code> ở bất kỳ vị trí nào. Khi xây selector cho federation, hãy xem prefix/suffix thực tế để tránh chọn nhầm hàng nghìn metrics.

Một matcher có thể match giá trị nhãn rỗng, ví dụ <code>env=~".*"</code>, cũng có thể match **series không có nhãn env**, vì nhãn thiếu thường được xử lý như giá trị rỗng trong matching. Nếu muốn buộc nhãn tồn tại và không rỗng, dùng <code>env=~".+"</code> cùng các điều kiện khác phù hợp.

**Đừng cố dùng một selector chỉ chứa matchers đều có thể match chuỗi rỗng** (ví dụ <code>{job=~".*"}</code>) làm “chọn mọi thứ”: PromQL yêu cầu selector phải có ít nhất một matcher không match rỗng hoặc metric name cụ thể.

## 10. Cấu hình Prometheus đích scrape <code>/federate</code>

Một ví dụ đầy đủ về **hướng dữ liệu**:

~~~yaml
# prometheus.yml PHÍA ĐÍCH (global aggregator), chỉ minh họa sandbox.
global:
  scrape_interval: 30s
  evaluation_interval: 30s
  external_labels:
    prometheus_role: global

scrape_configs:
  - job_name: "federate-selected"
    scrape_interval: 30s
    scrape_timeout: 15s
    honor_labels: true
    metrics_path: "/federate"
    params:
      "match[]":
        - '{__name__=~"service:.*:rate5m",environment="prod"}'
        - '{__name__=~"service:.*:error_ratio5m",environment="prod"}'
    static_configs:
      - targets:
          - "source-prometheus-vn:9090"
          - "source-prometheus-sg:9090"
~~~

Ý nghĩa các trường:

| Trường | Tác dụng |
|---|---|
| <code>job_name</code> | Tên scrape job **ở Prometheus đích**, không phải tên job gốc của series |
| <code>scrape_interval</code> | Tần suất đích đến gọi <code>/federate</code> |
| <code>scrape_timeout</code> | Ngưỡng thời gian chờ response; không lớn hơn scrape interval |
| <code>honor_labels: true</code> | **Giữ nhãn** do nguồn export, tránh overwrite <code>job/instance</code> đã có |
| <code>metrics_path: "/federate"</code> | Dùng endpoint federation thay <code>/metrics</code> |
| <code>params."match[]"</code> | Một danh sách instant selectors, gửi thành nhiều tham số URL <code>match[]</code> |
| <code>static_configs.targets</code> | **Prometheus nguồn**, không phải exporter pods |
| <code>external_labels</code> phía đích | Dùng trong giao tiếp với hệ thống bên ngoài; không tự thêm như series label của mọi local sample |

Ví dụ source/target hostnames là **giả định**, cần thay bằng DNS/TLS/auth thật. Trước khi chuyển production, xác minh tên recording rules tồn tại ở Prometheus nguồn và có nhãn <code>environment</code>; nếu không, selector sẽ trả rỗng.

### Vì sao key YAML nên viết <code>"match[]"</code>?

Trong YAML, có thể đặt key đặc biệt trong dấu ngoặc kép để người đọc hiểu đây là **tên tham số HTTP chính xác**. Prometheus sẽ xây query string dạng:

~~~text
GET /federate?match[]=selectorA&match[]=selectorB
~~~

Trên wire, ký tự thường được URL-encode; hiển thị literal ở đây chỉ nhằm giải thích. Đừng tạo key <code>matches</code>, <code>match</code> hoặc <code>match[0]</code>, vì endpoint được thiết kế nhận đúng <code>match[]</code>.

## 11. <code>honor_labels: true</code> và việc bảo toàn <code>job</code>/<code>instance</code>

Một time series ở nguồn:

~~~text
up{job="node",instance="node-a:9100"} 1
~~~

Nếu Prometheus đích scrape nguồn như target <code>source-prometheus-vn:9090</code> qua job <code>federate-selected</code>, nó thường tạo nhãn scrape job/instance theo target đích, **có thể xung đột** với nhãn đã có trong payload.

### Khi <code>honor_labels: false</code> (mặc định)

Prometheus đích giải quyết xung đột bằng cách gắn nhãn scrape-side <code>job</code>, <code>instance</code> và đổi nhãn gốc thành các tên như <code>exported_job</code>, <code>exported_instance</code>:

~~~text
up{
  job="federate-selected",
  instance="source-prometheus-vn:9090",
  exported_job="node",
  exported_instance="node-a:9100"
}
~~~

Kết quả: dashboard/alerts truy vấn <code>up{job="node"}</code> có thể **không thấy** series đó; aggregation theo job/instance cũng không còn đúng điều mong muốn.

### Khi <code>honor_labels: true</code>

Giữ các nhãn do nguồn export; nhãn scrape-side xung đột bị bỏ qua:

~~~text
up{job="node",instance="node-a:9100"}
~~~

Đây là cấu hình được **Prometheus Federation docs khuyến nghị** cho downstream scrape <code>/federate</code>. Những nhãn target khác không xung đột vẫn có thể được bổ sung; vì vậy cần xem kết quả thực tế và tránh tự thêm nhãn tạo danh tính trùng.

**Cảnh báo:** nếu hai Prometheus nguồn cùng phơi bày một series có **cùng toàn bộ nhãn** tới một đích, <code>honor_labels: true</code> **không tự deduplicate HA replicas**. Phải xác định nhãn cluster/replica/routing sao cho series identity đúng, không “sửa” collision bằng cách vô hiệu hóa <code>honor_labels</code> không có kế hoạch.

## 12. External labels, nhãn region và tránh collision

Prometheus có:

~~~yaml
global:
  external_labels:
    cluster: cluster-vn
    region: vn
~~~

Theo tài liệu cấu hình, external labels được dùng khi giao tiếp với hệ thống bên ngoài, **bao gồm federation**; chúng được thêm khi series chưa có nhãn tương ứng, không tự overwrite nhãn nguồn đã tồn tại.

**Một khác biệt đặc biệt quan trọng:** <code>match[]</code> được đánh giá trên **các series/labels lưu trong TSDB nguồn**; <code>external_labels</code> thường chỉ được thêm **sau khi chọn series, khi xuất federation response**. Vì vậy label <code>cluster="cluster-vn"</code> nhìn thấy trong response có thể **không match** trong selector <code>match[]={cluster="cluster-vn"}</code> nếu nó chỉ tồn tại ở <code>global.external_labels</code>, không tồn tại trong series local. Để chọn dữ liệu của một cluster, hãy scrape **đúng source cluster** rồi chọn metrics bằng nhãn local có thật. Sau khi dữ liệu đã được ingest ở downstream, mới có thể query theo external cluster label đã được bảo toàn.

~~~text
Source local series:       up{job="node",instance="node-a:9100"}
Source external_labels:    cluster="cluster-vn"

/federate?match[]=up{job="node"}:
  chọn series local → response có cluster="cluster-vn"

/federate?match[]={cluster="cluster-vn"}:
  có thể TRỐNG nếu cluster không phải nhãn lưu trong local TSDB
~~~

Một thiết kế đơn giản:

~~~text
Source VN:
  http_requests_total{service="checkout",cluster="cluster-vn",region="vn"}

Source SG:
  http_requests_total{service="checkout",cluster="cluster-sg",region="sg"}
~~~

Prometheus đích giữ hai time series riêng nhờ <code>cluster/region</code>, sau đó có thể tổng hợp bằng PromQL:

~~~promql
sum by (service, region) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

**Không thêm nhãn <code>region</code> vào nguồn bằng một giá trị mặc định sai** chỉ để làm dashboard hoạt động. Nếu label đã có trong series, external label cùng tên không ghi đè giá trị ấy; hãy kiểm tra labels thực sự sau scrape.

### Hai bẫy khi gộp dữ liệu

1. Hai source cùng xuất <code>service="checkout"</code> nhưng một nơi dùng <code>region="vn"</code>, nơi kia không có region, làm mất phân biệt trong aggregation và có thể collision.
2. Khi federation từ **HA replicas**, hai nguồn có thể xuất cùng raw series nhưng khác replica label; nếu downstream lấy cả hai mà không có chiến lược dedup, <code>sum</code> có thể **đếm đôi traffic**.

Với hierarchical federation, nên định rõ **một nguồn authoritative** cho mỗi cluster/region hoặc một tầng query có dedup semantics; không chỉ nhìn thấy hai scrape targets UP là kết luận dữ liệu không trùng.

## 13. <code>honor_timestamps</code> và timestamps gốc

Khi <code>/federate</code> phơi bày samples, chúng thường mang **timestamp được ghi ở Prometheus nguồn**. <code>honor_timestamps</code> quyết định Prometheus đích có tôn trọng timestamp đi kèm metric exposition không:

~~~yaml
scrape_configs:
  - job_name: "federate"
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true   # mặc định true ở cấu hình Prometheus hiện hành
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

Điều quan trọng:

- Nếu <code>honor_timestamps: true</code>, downstream ghi theo **timestamp gốc** của sample; không giả vờ đo tại giây scrape federation.
- Nếu <code>honor_timestamps: false</code>, downstream **bỏ timestamp được exposition cung cấp** và dùng timestamp scrape phía đích; điều này làm thay đổi ngữ nghĩa thời gian, có thể khiến giá trị cũ trông mới hơn.
- Lịch upstream recording rule, scrape gốc, scheduler federation và thời gian network có thể không trùng nhau.
- Nếu nguồn không có sample mới, một lần federation có thể trả giá trị cũ còn nằm trong cửa sổ lookback. Đích không nên hiểu một response 200 là mọi series vừa có **raw measurement mới**.

**Không dùng <code>honor_timestamps: false</code> như một cách che stale source**. Khi phải thay do tương thích nghiệp vụ, ghi nhận rõ việc biểu đồ/truy vấn có thể lệch thời điểm thực của nguồn và kiểm thử alert behavior.

## 14. Federation là ảnh chụp hiện tại, không phải tải lịch sử

Giả sử nguồn scrape một Counter mỗi 15 giây:

~~~text
Timestamps upstream:  12:00:00, 12:00:15, 12:00:30, 12:00:45,
                      12:01:00, 12:01:15, 12:01:30 ...
~~~

Và downstream gọi <code>/federate</code> mỗi 60 giây:

~~~text
Downstream GET /federate tại: 12:00:05, 12:01:05, 12:02:05 ...
Selected current samples:      12:00:00, 12:01:00, 12:02:00 ...
~~~

Phần lớn samples upstream **không được tái tạo ở downstream**. Thậm chí khi downstream query lịch sử, nó chỉ có dữ liệu đã được scrape qua federation từ thời điểm cấu hình hoạt động, **không tự có** dữ liệu cũ trước khi kết nối.

Một hình dung:

~~~mermaid
flowchart TD
    A["Source TSDB: nhiều samples qua thời gian"] --> B["Tại thời điểm GET /federate"]
    B --> C["Chọn tối đa một sample hiện hành/series phù hợp"]
    C --> D["Downstream scrape, ghi sample theo timestamp phù hợp"]
    D --> E["Downstream TSDB: lịch sử từ các lần federation đã thực hiện"]
    A -. "Không tự truyền full history" .-> E
~~~

Nếu cần **lịch sử từng 15 giây**, Federation **không phải giải pháp backfill**. Hãy dùng Remote Write, storage backup/restore hoặc luồng backfill có kiểm soát theo khả năng hạ tầng.

## 15. Federation khác <code>/api/v1/query</code> và <code>/api/v1/query_range</code>

| Giao diện | Nhận input | Output | Phù hợp |
|---|---|---|---|
| <code>GET /federate</code> | Một hoặc nhiều <code>match[]</code> (instant series selectors) | Metrics exposition hiện hành | Một Prometheus **scrape chọn lọc** từ Prometheus khác |
| <code>GET /api/v1/query</code> | <code>query=</code> PromQL expression, <code>time</code> tùy chọn | JSON kết quả instant query | Tính toán tại một thời điểm |
| <code>GET /api/v1/query_range</code> | PromQL + <code>start/end/step</code> | JSON matrix/range query result | Vẽ lịch sử, phân tích chuỗi qua mốc |
| <code>GET /api/v1/series</code> | <code>match[]</code> với phạm vi thời gian tùy chọn | JSON danh sách **labelsets** | Preview metadata/chọn series, không phải raw samples |

Ví dụ:

~~~bash
# Federation: trả exposition, giá trị gần hiện tại.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="node"}'

# Instant query: trả JSON, có thể dùng PromQL aggregation.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(up{job="node"})'

# Series metadata: trả JSON các labelsets, không phải values lịch sử.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="node"}'
~~~

**Hai API dùng tên <code>match[]</code> không có cùng output**: <code>/api/v1/series</code> cho labelsets, <code>/federate</code> cho metrics exposition. Không nhầm <code>match[]</code> với <code>query=</code> và không thêm <code>start/end</code> vào <code>/federate</code> rồi kỳ vọng chọn lịch sử giống <code>/api/v1/series</code>.

## 16. Chọn raw metrics hay recording rules?

Federation **chỉ chọn series**, nên mô hình dữ liệu được chọn có ảnh hưởng trực tiếp tới tải và tính đúng đắn của kết quả.

| Chiến lược | Lợi ích | Rủi ro |
|---|---|---|
| Federate raw <code>http_requests_total</code> theo <code>instance/pod/route</code> | Còn khả năng drill-down một phần | Nhiều series, băng thông/TSDB lớn, cần áp quy tắc reset đúng |
| Federate các recording metrics đã aggregate theo <code>service,region</code> | Ít series, query global nhẹ, nhãn ổn định | Không thể tái tạo pod/route đã bị loại; phụ thuộc rule ở nguồn |
| Federate cả raw và recorded cùng loại | Dễ đối chiếu trong canary | Chi phí tăng; dashboard dễ đếm đôi nếu chọn cả hai |
| Chỉ federate <code>up</code> | Dễ xem health từng target | Không có SLI error/latency; số target lớn vẫn tốn tài nguyên |

### Một recording rule nguồn để chọn lọc

~~~yaml
# Rule file tại Prometheus nguồn, minh họa:
groups:
  - name: service-federation
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total[5m])
          )
      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
~~~

Nếu nguồn có 1.000 pods × 100 routes × nhiều codes, việc tổng hợp có thể giảm số series từ hàng chục nghìn xuống vài chục/từng service–region. **Con số thực phụ thuộc labels sau aggregation**; recording rule không tự thay thế việc giữ raw metrics tại nguồn khi cần điều tra.

Prometheus đích sau đó chỉ chọn:

~~~yaml
scrape_configs:
  - job_name: federate-service-slis
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"service:http_requests(_5xx)?:rate5m",environment="prod"}'
    static_configs:
      - targets: ["prometheus-source:9090"]
~~~

Đặt recording rules ở **nguồn** để phép toán dựa vào raw samples đầy đủ 15s/30s và biết Counter resets từng pod. Đích chỉ nhận **một chuỗi kết quả đã ghi** theo service/region; nó không tự chạy phép <code>rate()</code> trên các raw series không được gửi.

## 17. Giữ đúng phép toán khi tổng hợp ở cấp toàn cục

Giả sử hai vùng có các recorded values:

~~~text
service:http_requests:rate5m{service="checkout",region="vn"} 120
service:http_requests:rate5m{service="checkout",region="sg"} 80

service:http_requests_5xx:rate5m{service="checkout",region="vn"} 6
service:http_requests_5xx:rate5m{service="checkout",region="sg"} 2
~~~

Ở Prometheus trung tâm:

~~~promql
# Tổng request rate theo service:
sum by (service) (service:http_requests:rate5m)

# Tỷ lệ 5xx toàn hệ thống từ tổng tử và mẫu:
sum by (service) (service:http_requests_5xx:rate5m)
/
sum by (service) (service:http_requests:rate5m)
~~~

Kỳ vọng theo số minh họa:

~~~text
Global requests/s = 120 + 80 = 200
Global 5xx/s      =   6 +  2 =   8
Global error ratio = 8 / 200 = 4%
~~~

**Không** lấy trung bình đơn giản của hai tỷ lệ vùng:

~~~text
VN 6/120=5%
SG 2/80=2.5%
(5%+2.5%)/2=3.75%  ← không phải tỷ lệ toàn hệ thống
~~~

Nếu federation trùng dữ liệu từ HA replicas, cả tử/mẫu có thể sai ngay từ đầu. **Dedup và nhãn vùng** phải đúng trước khi aggregation.

### Histogram và quantile

Không thể lấy **trung bình p95 của từng vùng** để ra global p95. Với classic histogram, nên federate **các bucket rates** đã tổng hợp theo <code>le,service,region</code>, rồi tổng hợp bucket rates giữa vùng và mới gọi <code>histogram_quantile</code> ở trung tâm:

~~~yaml
- record: service:http_request_duration_seconds_bucket:rate5m
  expr: |
    sum by (service, environment, region, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
~~~

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
~~~

Đảm bảo bucket boundaries nhất quán giữa vùng. Nếu dùng native histogram, cần xác minh compatibility và bucket schema trước khi <code>sum</code>/<code>histogram_quantile</code>; không ép native histogram sang <code>le</code> nếu nó không có classic <code>_bucket</code>.

## 18. Một anti-pattern: federation trực tiếp mọi raw histogram bucket

Ví dụ source có:

~~~text
80 services
20 pods/service
10 routes/pod
6 status values
20 classic histogram buckets
~~~

Số series bucket ước lượng:

~~~text
80 × 20 × 10 × 6 × 20 = 1.920.000 bucket series
~~~

Chưa cộng <code>_sum</code>, <code>_count</code>, Counter requests, JVM metrics và nhãn region/environment. Nếu config đích dùng:

~~~yaml
params:
  "match[]":
    - '{__name__=~".*_bucket"}'
~~~

thì chỉ riêng selector này có thể kéo **hàng triệu series**, khiến <code>/federate</code> phải serialize dữ liệu lớn, downstream scrape timeout hoặc TSDB/remote write quá tải. Thay vì vậy, tổng hợp bucket rates theo service/region/le ở nguồn và chỉ federate recorded metrics cần thiết.

**Quan trọng:** <code>metric_relabel_configs</code> phía đích chạy **sau khi response được tải và parse**. Nếu upstream trả hàng triệu series rồi downstream mới drop, chi phí serialization/network/parse vẫn đã phát sinh; tối ưu **<code>match[]</code> ngay ở nguồn** là ưu tiên đầu tiên.

## 19. Chi phí tài nguyên của federation có những thành phần nào?

Một scrape federation có thể tốn:

1. CPU/IO phía **source Prometheus** để chọn các series hiện hành theo matchers, serialize Protobuf/text exposition và truyền HTTP.
2. Network egress/ingress giữa source và destination.
3. CPU phía **destination** để parse, áp relabeling, validate và append samples.
4. RAM/index/TSDB WAL/chunks/storage cho các series thêm vào destination.
5. CPU khi recording/alerting rules và Grafana query dữ liệu đã federate.
6. Remote write outbound phía destination nếu nó tiếp tục gửi dữ liệu sang long-term backend.

Một mô hình sơ bộ:

~~~text
F = số series đang trả bởi /federate cho mỗi source
I = scrape interval của job federation tính bằng giây
N = số sources/targets tương đương
B = HTTP payload trung bình một response

Scrape HTTP requests/s ≈ N / I
Federated sample rate/s ≈ Σ F_source / I_source
Network payload bytes/s ≈ Σ B_source / I_source
~~~

Ví dụ ba sources, mỗi nơi trả 20.000 series, interval 30s:

~~~text
Total selected series = 3 × 20.000 = 60.000
Destination receives ≈ 60.000/30 = 2.000 samples/s
HTTP requests        ≈ 3/30 = 0,1 requests/s
~~~

So sánh nếu mỗi source trả 300.000 series raw:

~~~text
900.000/30 = 30.000 samples/s
~~~

Khác biệt khoảng **15 lần về sample ingestion**. Tuy nhiên <code>60.000 selected series</code> vẫn có chi phí head cardinality; nếu labels bị thay đổi liên tục, churn có thể khiến tổng số series tạo mới cao hơn dự đoán.

## 20. Tần suất federation và độ phân giải dữ liệu

Nguồn scrape raw metrics mỗi 15s và ghi recording rules mỗi 30s. Đích gọi <code>/federate</code> mỗi 60s. Khi đó:

- Downstream không có thêm điểm recording mới giữa hai lần scrape federation.
- Nếu source rule evaluate cách nhau 30s, downstream lấy được một số points, **không giữ mọi point 30s**.
- Một alert ở trung tâm dựa trên <code>rate()</code> của raw Counter đã federate có thể kém ổn định do dữ liệu thưa, timestamp skew và missing samples.
- Với recorded rate đã tính sẵn ở nguồn, dashboard/alert trung tâm có thể query trực tiếp giá trị recorded, không cần chạy <code>rate()</code> lần hai.

Ví dụ:

~~~promql
# Đúng: metric này ĐÃ là rate/giây, không gọi rate thêm lần nữa.
service:http_requests:rate5m

# Sai về ý nghĩa: rate(rate) là đạo hàm của rate/giây.
rate(service:http_requests:rate5m[5m])
~~~

Tương tự, metric <code>service:http_requests:rate5m</code> là **Gauge đã tính toán**, nên <code>increase()</code> trên nó không có ý nghĩa đếm events như trên raw Counter.

## 21. Staleness, lookback và giá trị cũ

PromQL instant vector selector tìm **sample gần nhất còn hợp lệ** trong lookback window, mặc định khoảng **5 phút** trong cấu hình thường gặp, trừ khi có staleness marker làm series biến mất sớm hơn.

Ở nguồn:

~~~text
12:00:00  service:http_requests:rate5m = 120
12:00:30  service:http_requests:rate5m = 118
12:01:00  rule evaluation thất bại / sample không còn
12:01:15  downstream gọi /federate
~~~

Tùy cơ chế stale/rule evaluation và timestamps, federation có thể **không trả series**, hoặc trả giá trị hợp lệ gần nhất trong lookback nếu chưa bị đánh dấu stale. Không được suy “nó luôn trả 118” hay “nó luôn trả rỗng” khi chưa biết cơ chế staleness của nguồn và target.

Một rủi ro lớn: một bảng dashboard có thể vẫn hiển thị giá trị được lấy từ **upstream sample cũ**, nếu downstream tái sử dụng cùng timestamps hoặc thay timestamps. Vì vậy cần:

- Theo dõi **lần scrape source và federation target**, không chỉ kiểm existence của metric.
- Quan sát sample timestamps thực, khoảng cách tới hiện tại, up/health và rule evaluation failures.
- Với alert quan trọng, thiết kế tín hiệu **No data/absent**, không chuyển vector rỗng thành 0 rồi kết luận hệ thống an toàn.
- Không sửa <code>honor_timestamps</code> hoặc <code>lookback_delta</code> theo cảm tính để che gaps.

### <code>up</code> ở nguồn khác <code>up</code> của job federation

Prometheus đích có thể có hai nghĩa:

~~~text
# Federated metric từ source:
up{job="checkout",instance="checkout-pod-a:8080"} 0

# Metric tự sinh cho lần scrape federate của đích:
up{job="federate-selected",instance="source-prometheus-vn:9090"} 1
~~~

Hai chỉ số nói về **hai đường kết nối khác nhau**. Job federation <code>up=1</code> chỉ cho biết source endpoint trả scrape thành công, **không bảo đảm** mọi original target ở source đều <code>up=1</code>.

## 22. Native histogram qua federation cần Protobuf scrape

Tài liệu Federation và Native Histograms chính thức lưu ý: nếu muốn **federate native histogram**, Prometheus đích cần bật:

~~~yaml
scrape_configs:
  - job_name: "federate-native-hist-lab"
    metrics_path: "/federate"
    scrape_interval: 30s
    scrape_timeout: 10s
    honor_labels: true
    scrape_native_histograms: true
    params:
      "match[]":
        - '{__name__="http_request_duration_seconds",environment="lab"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

Khi bật <code>scrape_native_histograms</code>, Prometheus ưu tiên hoặc đàm phán **Protobuf exposition** phù hợp để mang histogram samples, tùy phiên bản và <code>scrape_protocols</code>. Native histogram không thể được bảo toàn qua một phương thức exposition chỉ hỗ trợ float samples.

### Những điều kiện vẫn phải kiểm tra

1. Exporter đã instrument histogram đúng và nguồn Prometheus **đang ingest native samples**.
2. Nguồn <code>/federate</code> có selected metric/histogram.
3. Đích phiên bản đang chạy hỗ trợ native histogram và Protobuf scrape.
4. Config <code>scrape_native_histograms: true</code> thực sự áp dụng cho **job federation**.
5. <code>honor_labels</code>, timestamps, collision và histogram schema không làm mất dữ liệu.
6. Downstream query engine/Grafana hiểu loại histogram được ingest.

Không suy từ việc classic <code>_bucket</code> được federate rằng native histogram cũng chắc chắn được federate.

## 23. Mixed float và histogram có thể dùng cùng metric name

Một dataset có thể chứa **cả float samples và native histogram samples** mang cùng tên metric (ví dụ trong quá trình chuyển đổi instrumentation). Tài liệu Federation nêu rằng response có thể chứa **nhiều metric families cùng tên nhưng khác kiểu**. Vì lý do kỹ thuật, float samples được federate dưới kiểu <code>untyped</code>; histogram samples giữ thông tin kiểu histogram.

Điều này **không hoàn toàn phù hợp với quy tắc Protobuf exposition thông thường**, nhưng Prometheus triển khai xử lý và ingest đúng các trường hợp được nêu trong tài liệu.

Hệ quả:

- Một parser tự viết hoặc gateway chỉ mong **một metric family/type cho mỗi tên** có thể báo lỗi.
- Một exporter/converter trung gian có thể âm thầm bỏ histogram/float samples.
- Một dashboard chỉ nhìn tên metric không biết series tại mốc đó là float hay histogram.
- Không phải mọi PromQL operation dùng trên float cũng dùng được trên native histogram.

Để xử lý, dùng **Prometheus nguồn và đích có compatibility được kiểm thử**, không định tuyến response federation qua middleware chuyển đổi loại dữ liệu mà chưa thử cả hai sample types.

### NHCB (native histogram with custom buckets)

Tài liệu Native Histograms cũng mô tả việc **NHCB có thể được trình bày lại thành các classic float histogram series ở <code>/federate</code>**. Nếu phía đích cấu hình chuyển classic thành NHCB khi scrape, có thể lấy lại native representation, nhưng cần kiểm soát:

- Tính nhất quán của <code>_bucket/_sum/_count</code> sau conversion.
- Không ingested đồng thời classic và NHCB thành hai bộ metrics trùng định danh.
- Hỗ trợ schema/quantile của phiên bản Prometheus.
- Chênh lệch identity/nhãn nếu dữ liệu mixed types.

**Không xem NHCB qua federation là một cam kết “giữ nguyên byte-for-byte”** của mọi histogram representation. Thử bằng dữ liệu synthetic và đối chiếu quantile/count/sum trước khi dùng cho SLO.

## 24. Bảo vệ endpoint <code>/federate</code>

Một endpoint Federation có thể phơi bày tên metrics và nhãn về dịch vụ, môi trường, topology, cloud region, internal hostnames, thậm chí dữ liệu nhạy cảm nếu instrumentation đã sử dụng nhãn không an toàn. Dù chỉ là HTTP GET, nó vẫn là **đọc dữ liệu vận hành**.

Khuyến nghị:

1. Không công khai Prometheus web endpoint ra Internet nếu không có lý do và lớp bảo vệ.
2. Dùng mạng nội bộ, TLS, xác thực và phân quyền phù hợp giữa downstream và upstream.
3. Hạn chế truy cập theo danh tính service account/namespace/tenant, không tái sử dụng quyền admin không cần thiết.
4. Không cho downstream scrape toàn bộ jobs qua <code>match[]</code> rộng chỉ vì đã có TLS; nguyên tắc **least data** quan trọng như least privilege.
5. Không đặt token/password trong URL, Git hoặc Markdown; dùng cơ chế secret provider/credentials file.
6. Xem giới hạn số series, timeout, network firewall, query limits và chính sách quan sát truy cập.
7. Nếu nguồn dùng proxy, xác minh route <code>/federate</code>, query string lặp <code>match[]</code> và URL encoding không bị proxy/WAF làm hỏng.

### Cấu hình TLS/auth phía Prometheus đích

~~~yaml
# Ví dụ trong môi trường được quản lý, TLS CA và bearer token là file nội bộ.
scrape_configs:
  - job_name: federate-secure
    scheme: https
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"service:.*:rate5m"}'
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/source-token
    tls_config:
      ca_file: /etc/prometheus/certs/source-ca.pem
    static_configs:
      - targets: ["source-prometheus.internal:9090"]
~~~

Đây là **mẫu cấu hình** để giải thích vị trí auth, không có quyền tự bật endpoint hoặc thay TLS ở production. Filesystem paths phải tồn tại **trong tiến trình/container Prometheus đích**. Không dùng <code>insecure_skip_verify: true</code> như giải pháp lâu dài cho lỗi CA.

## 25. Match selectors và chi phí regex

Khi dùng:

~~~text
match[]={__name__=~"service:.*"}
~~~

Prometheus cần tìm các series có tên match regex. Nếu số metric names hoặc label values/cardinality lớn, việc chọn quá nhiều series có thể tạo **đáp ứng HTTP khổng lồ**, vượt timeout hoặc làm tăng CPU cho source.

Chọn selector chặt hơn:

~~~text
match[]={__name__=~"service:http_requests(_5xx)?:rate5m",environment="prod",cluster=~"cluster-vn|cluster-sg"}
~~~

Và cân nhắc danh sách names tường minh:

~~~yaml
params:
  "match[]":
    - 'service:http_requests:rate5m{environment="prod"}'
    - 'service:http_requests_5xx:rate5m{environment="prod"}'
~~~

Trong cả hai trường hợp, **biết trước số series và kỳ vọng labelsets** quan trọng hơn cố viết một regex ngắn. Regex có hiệu quả khác nhau tùy TSDB postings, số matchers, active series và churn; benchmark trước khi đưa vào topology lớn.

### Đừng dùng <code>metric_relabel_configs</code> làm bộ lọc chính

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "debug_.*"
    action: drop
~~~

Rule này giúp không ghi một số samples vào downstream TSDB **sau khi đã scrape source**, nhưng không làm source trả response nhỏ hơn. Nên **làm hẹp <code>match[]</code>** trước, rồi dùng metric relabeling nếu còn nhu cầu lọc cục bộ.

## 26. Không phải endpoint đích nào cũng nên bị scrape cùng nhịp

Job federation có:

~~~yaml
scrape_interval: 30s
scrape_timeout: 15s
~~~

Nếu upstream trả 100.000 series mất 18 giây, downstream có thể **scrape timeout** liên tục; <code>up{job="federate-selected",...}=0</code> và các samples không được nạp dù những targets gốc ở source vẫn khỏe.

Tăng <code>scrape_timeout</code> lên 30 giây mà giữ interval 30s không tự khắc phục nguy cơ source/đích bị quá tải. Hãy xét:

- Giảm số series chọn qua <code>match[]</code>.
- Federate recording rules đã tổng hợp.
- Tách các sources/jobs có tải khác nhau nếu hợp đồng dữ liệu cho phép.
- Nâng cấp nguồn/đích hoặc điều chỉnh interval theo yêu cầu freshness.
- Giám sát latency của endpoint <code>/federate</code> và CPU/network cả hai phía.
- Đánh giá payload size, native histogram overhead, các timeout tại proxy/LB trung gian.

Nếu dùng native histograms, một histogram sample có thể chiếm nhiều bytes hơn một float sample; **đừng chỉ nhân số series với số bytes float** khi sizing băng thông.

## 27. Tín hiệu cần giám sát ở Prometheus đích

Một số metrics tự sinh theo scrape target:

~~~promql
# Endpoint /federate của source có scrape thành công không?
up{job="federate-selected"}

# Thời gian của lần scrape federation gần nhất.
scrape_duration_seconds{job="federate-selected"}

# Số samples trong một response scrape thành công gần nhất.
scrape_samples_scraped{job="federate-selected"}

# Số samples còn lại sau metric relabeling.
scrape_samples_post_metric_relabeling{job="federate-selected"}

# Số series thêm mới (churn) theo lần scrape.
scrape_series_added{job="federate-selected"}
~~~

Các gauges/counters trên phụ thuộc phiên bản và việc target hiện diện. Một số phiên bản có thể bổ sung:

~~~promql
scrape_body_size_bytes{job="federate-selected"}
scrape_timeout_seconds{job="federate-selected"}
~~~

Những metrics mở rộng có thể cần bật <code>extra_scrape_metrics</code> và kiểm tra version. <code>scrape_body_size_bytes</code> phản ánh kích thước response body không nén theo semantics tương ứng, không nhất thiết chính là bytes truyền qua network khi HTTP compression bật.

### Tốc độ ingest vào downstream TSDB

~~~promql
# Tốc độ tổng samples append vào head của Prometheus đích.
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Tổng head series.
prometheus_tsdb_head_series

# Số series được tạo trong head mỗi giây (ước lượng churn).
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Đây là **self-metrics của downstream**, không chỉ phần federation; nếu đích còn scrape các exporters khác, phải xem theo job/target để tách ảnh hưởng. Khi tăng <code>match[]</code> quá rộng, <code>scrape_samples_scraped</code>, head cardinality và disk growth có thể tăng cùng lúc.

## 28. Kiểm chứng độ tươi bằng timestamp

Nếu downstream giữ original timestamp:

~~~promql
# Tuổi sample hiện tại của metric đã federate, đơn vị giây.
time() - timestamp(service:http_requests:rate5m{service="checkout"})
~~~

Giá trị lớn bất thường có thể do source recording rule dừng, federation scrape thưa, clock skew, rule evaluation delay hoặc stale samples. Chỉ số này cần được xét cùng:

- <code>up</code> của job federation và của source targets.
- Rule evaluation duration/failures tại nguồn.
- <code>scrape_duration_seconds</code> và <code>lastScrape</code> ở đích.
- Timestamps thực trong instant/range query.

**Đừng suy một ngưỡng freshness chung cho mọi metrics**. Recording rule mỗi 1 phút và job federation 2 phút có độ trễ tự nhiên khác một job 15 giây. Chọn alert threshold dựa trên tổng pipeline và test tình huống mất một scrape.

## 29. Lab A — Khảo sát <code>/federate</code> chỉ với GET

**Mục tiêu:** xem endpoint, kiểm tra selector và output mà **không sửa cấu hình hay ghi dữ liệu**. Lab có thể làm trên Prometheus sandbox hoặc Prometheus được cấp quyền **đọc**; thay <code>127.0.0.1:9090</code> bằng endpoint quản trị được phép truy cập.

### Bước 1 — Phiên bản và cấu hình đang chạy

~~~bash
# READ-ONLY: tìm phiên bản trước khi chọn options.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# READ-ONLY: xem cấu hình đã nạp, cần giữ kín thông tin nhạy cảm.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

Không dán output có secret references/URLs nội bộ lên ticket công khai. Nếu không có quyền xem status/config, lab vẫn có thể làm thử riêng <code>/federate</code> theo quyền hiện có.

### Bước 2 — Preview labelsets trước khi federation

~~~bash
# READ-ONLY: API /series chỉ trả nhãn, có thể chứa series lịch sử.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="prometheus"}'

# READ-ONLY: instant query trả sample đang có ở thời điểm query.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

**Khác biệt:** <code>/series</code> có thể trả metadata labelsets cũ không còn samples trong instant query. Vì vậy không dùng số lượng labelsets từ <code>/series</code> làm cam kết chính xác số series mà <code>/federate</code> sẽ trả tại thời điểm khác.

### Bước 3 — Gọi federation đúng selector

~~~bash
# READ-ONLY:
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="prometheus"}'
~~~

Kiểm tra:

- HTTP 2xx và response là metrics exposition chứ không phải JSON.
- Những series có <code>job="prometheus"</code> đúng danh tính và nhãn?
- Sample timestamps có mặt và hợp lý?
- Có trả một hoặc nhiều metric families hay response trống do selector?

### Bước 4 — Dùng hai <code>match[]</code> cho hợp tập

~~~bash
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="prometheus"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="prometheus"}'
~~~

So response với hai requests riêng. Không có chuyện “hai selectors AND cùng tên metric”; điều cần chứng minh là **hợp tập**.

**PASS lab A** khi người học giải thích đúng ba loại output của <code>/series</code>, <code>/query</code> và <code>/federate</code>, đồng thời xác nhận <code>match[]</code> được encode và hiểu là OR. **Không gọi endpoint thay đổi TSDB**, không bật lifecycle/admin flags để làm lab.

## 30. Lab B — Luyện tư duy OR và AND trên một bảng synthetic

Giả sử nguồn có:

| Series | Tên metric | service | environment | region |
|---|---|---|---|---|
| A | <code>http_requests_total</code> | checkout | prod | vn |
| B | <code>http_requests_total</code> | checkout | staging | vn |
| C | <code>http_requests_total</code> | billing | prod | vn |
| D | <code>http_requests_total</code> | billing | staging | sg |
| E | <code>service:http_requests:rate5m</code> | checkout | prod | vn |
| F | <code>service:http_requests:rate5m</code> | checkout | prod | sg |

Đếm bằng tay:

~~~text
Tập X: {service="checkout"}          → A, B, E, F
Tập Y: {environment="prod"}           → A, C, E, F

X ∪ Y (hai match[] URL params)         → A, B, C, E, F
X ∩ Y (một selector, hai matchers)    → A, E, F
~~~

So sánh:

~~~bash
# OR: các series checkout HOẶC tất cả series prod.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]={service="checkout"}' \
  --data-urlencode 'match[]={environment="prod"}'

# AND: chỉ checkout trong prod.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]={service="checkout",environment="prod"}'
~~~

Ví dụ trên là **logic trên tập dữ liệu giả định**; lệnh có thể trả dữ liệu khác nếu server lab không có các series ấy. Học viên phải nêu được vì sao hai selectors **không tương đương** và đánh giá được hiệu quả giảm cardinality khi gộp điều kiện đúng.

## 31. Lab C — Canary Federation giữa hai Prometheus sandbox

**Điều kiện:** chuẩn bị **hai Prometheus sandbox được cấp quyền**. Source có dữ liệu synthetic; destination dùng TSDB path riêng, không nhận traffic production. Không tạo cấu hình federation mới trên cluster chung chỉ để học.

### Bước 1 — Source chuẩn bị metrics có nhãn

Ví dụ source đã có:

~~~text
lab_requests_total{service="checkout",environment="lab",region="vn"}
lab_requests_total{service="billing",environment="lab",region="vn"}
lab_queue_depth{service="checkout",environment="lab",region="vn"}
~~~

Để quan sát kết quả đáng tin cậy, cần có samples liên tục qua nhiều scrape cycles. Nếu fixture không có Counter reset hoặc có label thiếu, ghi rõ điều đó trong baseline.

### Bước 2 — Preview bằng GET

~~~bash
curl -g -fsS --get 'http://SOURCE_HOST:9090/federate' \
  --data-urlencode 'match[]=lab_requests_total{service="checkout",environment="lab"}'
~~~

Chỉ tiếp tục khi selector trả đúng series, có sample timestamps, không lộ dữ liệu nhạy cảm.

### Bước 3 — Cấu hình destination

~~~yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: "fed-checkout-lab"
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: "/federate"
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - 'lab_requests_total{service="checkout",environment="lab"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

Đây là **file config lab**, không thay thế các jobs khác trong production. Dùng DNS/port đúng của source sandbox trong môi trường chạy destination.

### Bước 4 — Validate và triển khai

~~~bash
# SANDBOX: dùng promtool tương thích với binary Prometheus thực.
promtool check config /etc/prometheus/prometheus.yml
~~~

Apply/reload qua cách quản lý sandbox được cấp quyền. Nếu sử dụng <code>POST /-/reload</code>, endpoint lifecycle phải được bật/bảo vệ; không khuyến khích tự bật nó ở production. Không cần bật TSDB Admin API để thực hành federation.

### Bước 5 — Readback bằng API đích

~~~bash
# READ-ONLY: kiểm target federation.
curl -fsS 'http://DEST_HOST:9090/api/v1/targets?state=active'

# READ-ONLY: query series đã nhập qua federation.
curl -fsS --get 'http://DEST_HOST:9090/api/v1/query' \
  --data-urlencode 'query=lab_requests_total{service="checkout",environment="lab"}'
~~~

Ghi nhận <code>lastScrape</code>, <code>lastError</code>, <code>health</code>, nhãn thực, timestamp và tốc độ mẫu. Chờ đủ vài chu kỳ nguồn/đích để xem samples lặp theo kỳ như dự kiến.

### Bước 6 — Kiểm đúng phạm vi

- Có series checkout trong lab.
- Không có billing/queue depth từ source trong phạm vi selector vừa chọn, **trừ khi được destination scrape từ nguồn khác**; cần tách rõ provenance.
- Source và destination không vô tình ghi vào cùng TSDB path.
- <code>up{job="fed-checkout-lab"}</code> có mặt và scrape khỏe.
- Raw sample rate downstream gần với kỳ vọng, không có duplicate target jobs.

**PASS lab C** khi downstream giữ đúng nhãn/timestamps, selected series xuất hiện mà không kéo những series ngoài scope; người học có kế hoạch rollback config đích. Việc metric không hiện ngay khi vừa reload không tự chứng minh bug; cần kiểm readiness, số cycles và timestamp.

## 32. Lab D — Federate recording rule thay raw Counters

Tại nguồn, có raw Counter:

~~~text
lab_requests_total{service="checkout",environment="lab",instance="a"}
lab_requests_total{service="checkout",environment="lab",instance="b"}
lab_requests_total{service="billing",environment="lab",instance="a"}
~~~

Tạo **recording rule trong sandbox source**:

~~~yaml
groups:
  - name: federation-lab
    interval: 30s
    rules:
      - record: service:lab_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(lab_requests_total[5m])
          )
~~~

Sau khi rule evaluate thành công và có đủ raw Counter samples:

~~~bash
# READ-ONLY: xem recorded series tại source.
curl -g -fsS --get 'http://SOURCE_HOST:9090/federate' \
  --data-urlencode 'match[]=service:lab_requests:rate5m{service="checkout",environment="lab"}'
~~~

Downstream chọn recorded metric này trong <code>params.match[]</code>, thay raw Counter để giảm labels/series. Query <code>service:lab_requests:rate5m</code> trực tiếp ở đích; **không gọi thêm <code>rate</code>** lên metric đã là request rate.

**PASS lab D:** có đủ số liệu để giải thích giảm cardinality do bỏ <code>instance</code>, giữ nguyên đơn vị <code>requests/giây</code> và tránh double-rate. Nếu cần 5xx ratio, ghi hai recorded series tử/mẫu cùng window và nhãn tương ứng để chia đúng.

## 33. Lab E — Native histogram qua federation có điều kiện

Chỉ thực hiện khi cả hai Prometheus sandbox có version hỗ trợ native histogram, exporter/fixture thực sự xuất native samples và các <code>scrape_protocols</code> thích hợp.

### Hai phương án

~~~yaml
# Phương án A: cần native histogram, scrape Protobuf.
scrape_configs:
  - job_name: "fed-native-hist"
    metrics_path: /federate
    scrape_native_histograms: true
    honor_labels: true
    params:
      "match[]":
        - '{__name__="lab_request_duration_seconds",environment="lab"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

~~~yaml
# Phương án B: phiên bản không hỗ trợ native histogram,
# không kỳ vọng cùng fidelity khi chỉ nhận classic float buckets.
scrape_configs:
  - job_name: "fed-classic-hist"
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"lab_request_duration_seconds_(bucket|sum|count)",environment="lab"}'
    static_configs:
      - targets: ["source-prometheus:9090"]
~~~

Chạy **mỗi phương án trên môi trường cô lập** với dataset tương ứng; không đặt chúng song song cùng ghi vào series labelsets trùng nhau rồi đánh giá quantile.

### Đối chiếu

~~~promql
# Native histogram:
histogram_quantile(
  0.95,
  sum by (service) (
    rate(lab_request_duration_seconds{environment="lab"}[5m])
  )
)

# Classic buckets:
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_request_duration_seconds_bucket{environment="lab"}[5m])
  )
)
~~~

**Không yêu cầu hai kết quả p95 phải giống tuyệt đối**: bucket layout/estimation và nguồn dữ liệu có thể khác. Kiểm tra histogram sample type, count/sum, bucket coverage, warning annotations và nhãn. Cần hiểu hạn chế NHCB cùng những trường hợp float/hist cùng tên nêu ở mục 23.

**PASS lab E** khi kết quả phù hợp semantics từng loại và có evidence về Protobuf negotiation/đường scrape. Nếu không có native histogram ở **source**, đó là điều kiện lab chưa đạt, không phải chứng cứ federation không hoạt động.

## 34. Case study — Hai <code>match[]</code> khiến cardinality tăng gấp nhiều lần

Một nhóm muốn chuyển metrics **checkout production** từ Prometheus vùng lên trung tâm. Cấu hình ban đầu:

~~~yaml
params:
  "match[]":
    - '{service="checkout"}'
    - '{environment="prod"}'
~~~

Nhóm nghĩ hai hàng trong danh sách là hai điều kiện bắt buộc. Thực tế endpoint chọn:

~~~text
(mọi series có service="checkout")
OR
(mọi series có environment="prod")
~~~

Kết quả trả thêm metrics của mọi service production, gồm cả JVM, node, exporter và raw histogram buckets. Source cần CPU serialize nhiều hơn, downstream <code>scrape_samples_scraped</code> tăng đột ngột, HTTP scrape mất nhiều giây, WAL/head cardinality ở trung tâm tăng, rồi có thể timeout/No data.

### Quy trình xử lý

1. **Không tăng timeout ngay** và cũng không xóa dữ liệu TSDB bằng Admin API.
2. Chụp baseline từ source GET/instant query theo hai selectors; đếm labelsets dự kiến.
3. Xác nhận nhu cầu thật là **checkout AND prod**.
4. Sửa thành **một** selector:

   ~~~yaml
   params:
     "match[]":
       - '{service="checkout",environment="prod"}'
   ~~~

5. Tốt hơn, chọn **metric names cụ thể/recording rules** nếu không cần toàn bộ metrics checkout.
6. Chạy <code>promtool check config</code>, canary và kiểm response/series count/ingest ở đích.
7. Ghi nhận quá trình xóa những series đã tạo trước đó theo **retention**; sửa selector ngăn ingest mới nhưng **không tự xóa lịch sử** từng được ghi sai.

**Bài học:** <code>match[]</code> lặp là **OR**, còn matchers nằm trong cùng <code>{...}</code> là **AND**. Đây vừa là vấn đề tính đúng đắn, vừa là chi phí TSDB.

## 35. Case study — <code>honor_labels</code> sai làm hỏng Grafana và alert

Source có:

~~~text
up{job="node",instance="node-vn-1:9100"} 1
~~~

Destination cấu hình:

~~~yaml
- job_name: federate-node
  metrics_path: /federate
  honor_labels: false
  params:
    "match[]":
      - 'up{job="node"}'
  static_configs:
    - targets: ["source-prometheus-vn:9090"]
~~~

Sau scrape, destination có thể thấy:

~~~text
up{
  job="federate-node",
  instance="source-prometheus-vn:9090",
  exported_job="node",
  exported_instance="node-vn-1:9100"
}
~~~

Dashboard đang query <code>up{job="node"}</code> trở nên rỗng, dù <code>up{job="federate-node"}</code> của chính scrape federation vẫn là 1.

### Phân tích và khắc phục

- Xác định sự khác nhau giữa **source <code>up</code>** và **destination scrape <code>up</code>**.
- Kiểm tra <code>exported_job/exported_instance</code> của metrics đã ingest.
- Đặt <code>honor_labels: true</code> trên **scrape job federation** theo tài liệu Prometheus.
- Xem external labels và đảm bảo không tạo collision/duplicates giữa các source HA replicas.
- Sửa panel/alerts theo nhãn đúng, đối chiếu local vs destination query.
- Không đổi mọi Prometheus scrape jobs sang <code>honor_labels: true</code> một cách toàn cục không kiểm soát; chọn riêng use case federation.

**Bài học:** endpoint trả data hợp lệ vẫn có thể gây sai **ngữ nghĩa nhãn** khi downstream overwrite <code>job/instance</code>.

## 36. Case study — Lọc theo <code>external_labels</code> làm response trống

Source có config:

~~~yaml
global:
  external_labels:
    cluster: cluster-vn
~~~

Nhưng series trong local TSDB chỉ mang:

~~~text
up{job="node",instance="node-vn-1:9100"}
~~~

Một kỹ sư thấy federation response chứa <code>cluster="cluster-vn"</code>, rồi đổi selector thành:

~~~bash
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]={cluster="cluster-vn"}'
~~~

Response bỗng trống. Nguyên nhân có thể là **external label được bổ sung sau khi local series selection đã diễn ra**. Selector <code>cluster="cluster-vn"</code> tìm nhãn lưu trong source TSDB mà không có.

### Cách kiểm chứng

~~~bash
# READ-ONLY: xác minh nhãn local thật sự.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="node"}'

# READ-ONLY: xem source response và external label được thêm lúc expose.
curl -g -fsS --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="node"}'
~~~

Thay vì match cluster label không có ở local, chọn source target <code>cluster-vn</code> trực tiếp trong <code>static_configs.targets</code>, rồi match metrics/labels đã được lưu thật. Khi downstream đã ingest external label, Grafana có thể query <code>up{cluster="cluster-vn"}</code> ở **destination**, với điều kiện nhãn được bảo toàn.

**Không sửa toàn bộ instrumentation để thêm nhãn cluster vào mỗi raw metric nếu không cần**; thay đổi đó có thể tăng chi phí hoặc làm nhầm nhãn trong hệ thống. Chọn cách bảo toàn nhãn theo contract và preview kết quả.

## 37. Runbook khi <code>/federate</code> không cho kết quả mong đợi

| Triệu chứng | Câu hỏi cần kiểm | Hành động |
|---|---|---|
| HTTP 400 từ source | Có thiếu <code>match[]</code>, sai selector, dùng range/expression? | Gọi một instant selector hợp lệ, URL encode |
| HTTP 404 | <code>metrics_path</code>, proxy route hoặc base path đúng chưa? | Xem upstream route, HTTP logs |
| HTTP 401/403 | Token/TLS/auth/tenant có hợp lệ? | Xin quyền đúng, không bypass auth |
| HTTP 200 nhưng body rỗng | Source có series hiện hành? Matcher có quá chặt/nhãn external-only? | So <code>/query</code> và <code>/series</code>, xem external labels |
| Body quá lớn | <code>match[]</code> rộng, nhiều raw hist/labels động? | Chọn recording rules và metric names hẹp |
| Destination <code>up=0</code> | Source timeout, protocol mismatch, response lỗi? | <code>/api/v1/targets</code>, lastError và duration |
| <code>exported_job</code> xuất hiện | <code>honor_labels</code> đang false? | Chỉ bật true ở federation job |
| Series duplicate | Hai nguồn/HA/labels gây collision? | Kiểm contract cluster/region/replica và jobs |
| Grafana nhìn nhãn khác source | Downstream target labels hoặc metric relabel? | Readback labelsets và pipeline |
| Raw rate rỗng | Federation interval quá dài cho window? | Tăng window hoặc federate recorded rate |
| Tăng <code>rate</code> vô lý | Đang rate một recorded rate hoặc reset/duplicate? | Kiểm unit/series lineage |
| Native histogram mất | Protobuf scrape và <code>scrape_native_histograms</code> đã bật? | Test sample type local/destination |
| NHCB thành classic | Federation rendering/conversion theo version? | Kiểm bucket/count/sum và query semantics |
| Timestamp trễ | Source rule delay, scrape cadence, source stale? | <code>time()-timestamp(...)</code>, up và rule health |
| Metric bị thiếu giữa các lần scrape | Source target stale/label churn, scrape timeout? | Kiểm source/dest target health |
| Disk trung tâm phình | Quá nhiều selected series, retention/capacity thiếu? | Thu hẹp match[], đo head/append rate |
| Source CPU tăng | Chọn nhiều series, serialize payload lớn | Benchmark /federate và giảm tải |
| Alert toàn cục sai | Tính ratio/quantile sai hoặc double-count HA | Tổng tử/mẫu, histogram buckets, dedup |
| Source raw tồn tại, đích không | Job chưa nạp config, selector sai, federation scrape lỗi? | Runtime config và target health |
| <code>/series</code> có metric, <code>/federate</code> rỗng | Metadata tồn tại nhưng không còn instant sample | Query tức thời, staleness và timestamps |

**Thứ tự chẩn đoán:** từ endpoint/permissions → selector/instant data → exposition/protocol → target scrape config → labels/timestamps → TSDB ingest → PromQL/Grafana → capacity. Không sửa đồng thời <code>honor_labels</code>, timeout, selector và relabeling vì sẽ mất khả năng tìm nguyên nhân.

## 38. Câu hỏi tự đánh giá có đáp án

**1. Federation có phải cơ chế Prometheus đẩy tất cả raw data sang backend không?**

**Đáp án:** không. Prometheus **đích pull** các current series được chọn từ <code>/federate</code> của nguồn; nó không tự sao chép full historical TSDB.

**2. Endpoint chính của federation là gì?**

**Đáp án:** <code>GET /federate</code>.

**3. Phải có ít nhất bao nhiêu tham số <code>match[]</code>?**

**Đáp án:** ít nhất **một**.

**4. Mỗi giá trị <code>match[]</code> nhận toàn bộ PromQL <code>sum(rate(...))</code> được không?**

**Đáp án:** không; nó phải là **instant vector selector**. Kết quả tính toán cần được ghi bằng recording rules ở nguồn hoặc hỏi query API.

**5. <code>match[]=up</code> có ý nghĩa gì?**

**Đáp án:** chọn các time series tên <code>up</code> đang có giá trị hợp lệ tại nguồn, bất kể job/instance (nếu không giới hạn thêm).

**6. Hai tham số <code>match[]</code> kết hợp bằng AND hay OR?**

**Đáp án:** **OR (union)**. Một series match **bất kỳ** selector nào sẽ được chọn.

**7. Muốn checkout VÀ production, viết ra sao?**

**Đáp án:** viết **một** selector <code>{service="checkout",environment="prod"}</code>, không tách hai <code>match[]</code>.

**8. Muốn chỉ lấy tên metric bắt đầu bằng <code>service:</code>, dùng matcher nào?**

**Đáp án:** <code>{__name__=~"service:.*"}</code> (regex RE2 được anchored).

**9. <code>match[]</code> có phải range selector <code>metric[5m]</code> không?**

**Đáp án:** không. Dấu <code>[]</code> ở <code>match[]</code> thuộc tên query parameter và cho phép tham số lặp; giá trị vẫn là instant selector.

**10. Tại sao <code>{job=~".*"}</code> không phù hợp để chọn tất cả?**

**Đáp án:** tất cả matchers có thể match chuỗi rỗng nên selector không thỏa quy tắc PromQL; ngoài ra federation toàn bộ metrics không phải thiết kế an toàn về chi phí.

**11. curl nên dùng cách nào để encode <code>match[]</code> chứa braces/quotes?**

**Đáp án:** dùng <code>curl -g --get --data-urlencode 'match[]=...'</code>.

**12. Tại sao <code>metrics_path: /federate</code> cần có trong scrape job đích?**

**Đáp án:** mặc định scrape vào <code>/metrics</code> của Prometheus nguồn chỉ lấy **self-metrics Prometheus**, không lấy selected source TSDB series như federation.

**13. Trong YAML, dùng <code>params."match[]"</code> với hai chuỗi có tương đương hai HTTP params lặp không?**

**Đáp án:** có; Prometheus tạo URL params <code>match[]</code> lặp, endpoint thực hiện union.

**14. Vì sao khuyến nghị <code>honor_labels: true</code>?**

**Đáp án:** giữ <code>job/instance</code> và nhãn đã có từ nguồn thay vì overwrite bằng scrape job/target của đích, tránh labels <code>exported_job/exported_instance</code> ngoài ý muốn.

**15. <code>honor_labels: true</code> có tự xử lý duplicate HA replicas không?**

**Đáp án:** không. Cần hợp đồng nhãn cluster/replica và nguồn authoritative/dedup architecture.

**16. External label <code>cluster="vn"</code> trong federation response có chắc match được với <code>match[]={cluster="vn"}</code> ở nguồn không?**

**Đáp án:** không. Nếu chỉ có ở <code>global.external_labels</code> và chưa lưu trong TSDB, nó có thể được **thêm sau khi chọn series**, nên selector nguồn không tìm thấy.

**17. <code>honor_timestamps</code> mặc định thường là gì?**

**Đáp án:** <code>true</code>; Prometheus đích dùng timestamp được exposition cung cấp thay vì tự ghi timestamp của lần scrape.

**18. Vì sao không nên đặt <code>honor_timestamps: false</code> để che việc source stale?**

**Đáp án:** nó thay timestamp gốc bằng thời điểm scrape đích, có thể khiến sample cũ trông mới, làm sai ý nghĩa query/alert.

**19. Source scrape 15s, đích federate 60s: đích có tất cả samples 15s không?**

**Đáp án:** không. <code>/federate</code> chỉ lấy giá trị hiện hành của mỗi series vào thời điểm GET, không sao chép các points giữa hai lần federation.

**20. Đặt retention đích 90d có tự backfill 90d lịch sử từ nguồn không?**

**Đáp án:** không. Retention chỉ quyết định giữ bao lâu các samples **đã được destination ingest**, không hồi phục points source chưa từng federate.

**21. <code>/api/v1/series?match[]=...</code> khác <code>/federate</code> thế nào?**

**Đáp án:** <code>/series</code> trả JSON **label metadata**, có thể kể cả series cũ; <code>/federate</code> trả **metrics exposition của current samples**.

**22. Muốn federate <code>sum(rate(...))</code> thì làm thế nào?**

**Đáp án:** tạo **recording rule** ở nguồn và dùng <code>match[]</code> chọn tên recorded metric khi nó đã tồn tại.

**23. Đích nhận <code>service:http_requests:rate5m</code>. Có nên <code>rate(metric[5m])</code> nữa không?**

**Đáp án:** không. Nó đã là rate/giây; rate lần hai đổi đơn vị và ý nghĩa.

**24. Muốn tính error ratio toàn hệ thống từ các vùng, trung bình tỷ lệ vùng có đúng không?**

**Đáp án:** không nói chung. Cần **tổng error-rate / tổng request-rate** với nhãn/độ phủ tương ứng, tránh đếm đôi HA.

**25. Muốn global p95 từ classic buckets, có thể trung bình p95 các vùng không?**

**Đáp án:** không. Tổng hợp **bucket rates** theo <code>le</code> và labels phù hợp, sau đó <code>histogram_quantile</code>.

**26. <code>scrape_native_histograms: true</code> được bật ở đâu khi federate native histogram?**

**Đáp án:** trong **scrape config phía đích** để ưu tiên/nhận Protobuf exposition phù hợp; nguồn cũng phải có native histogram đã ingest.

**27. Tại sao <code>up{job="federate"}</code> bằng 1 không đảm bảo mọi source targets khỏe?**

**Đáp án:** nó chỉ phản ánh scrape <code>/federate</code> thành công; metric <code>up</code> từ nguồn có thể có <code>job</code> khác và target khác đang down.

**28. Metric có cả float và histogram samples cùng tên có thể khiến downstream parser tự viết gặp vấn đề gì?**

**Đáp án:** response federation có thể có nhiều metric families cùng tên nhưng type khác; parser không tương thích có thể reject/drop dữ liệu.

**29. NHCB qua federation luôn giữ nguyên native representation không?**

**Đáp án:** không. Tài liệu Prometheus mô tả NHCB được render thành classic floats trong federation, phía scrape có thể chọn chuyển lại NHCB theo cấu hình/phiên bản.

**30. Chọn <code>match[]={job="api"}</code> rộng có thể gây vấn đề gì?**

**Đáp án:** chọn tất cả metrics của job, gồm buckets và nhãn cardinality cao; HTTP payload và TSDB downstream tăng, có nguy cơ timeout.

**31. <code>metric_relabel_configs</code> ở đích có tiết kiệm HTTP payload từ nguồn không?**

**Đáp án:** không; nó chạy sau khi response đã được tải/parse. Làm hẹp <code>match[]</code> từ đầu tốt hơn.

**32. Khi <code>/federate</code> trả rỗng, có thể kết luận source chưa từng có series không?**

**Đáp án:** không. Có thể metadata lịch sử còn, nhưng không có sample hiện hành, source stale, label external-only, selector sai hoặc thiếu quyền.

**33. Nếu gặp lỗi 400 do selector, nên tăng <code>scrape_timeout</code> không?**

**Đáp án:** không. Sửa cú pháp instant selector/URL encoding và kiểm <code>match[]</code>.

**34. Nếu destination head series tăng rất mạnh sau khi mở rộng <code>match[]</code>, xử lý đầu tiên là gì?**

**Đáp án:** rollback/thu hẹp selector, dùng recording rules hoặc metrics chọn lọc, kiểm source/destination capacity và series identity.

**35. Một nguyên tắc bảo mật quan trọng của federation là gì?**

**Đáp án:** dùng HTTPS, authentication, mạng nội bộ/least privilege và chỉ phơi bày **những series cần thiết**, không public Prometheus endpoint.

## 39. Checklist trước, trong và sau khi vận hành federation

| Giai đoạn | Kiểm tra | Tiêu chí PASS |
|---|---|---|
| **Trước** | Đúng source Prometheus, hostname, port, protocol, tenant? | Không nhầm cluster/HA replica |
| Trước | Có lý do cần federation thay Remote Write/remote query? | Rõ nhu cầu global/cross-service |
| Trước | Đã xác định metric families/recording rules cần lấy? | Danh sách đủ nhỏ và có owner |
| Trước | Mỗi <code>match[]</code> là instant selector hợp lệ? | <code>curl -g --get --data-urlencode</code> trả đúng data |
| Trước | Nhiều selectors có **OR** đúng chủ đích? | Không nhầm AND giữa service/environment |
| Trước | Các label matchers trong selector có thật trong **local source TSDB**? | Không lọc nhầm external-only labels |
| Trước | Source timestamps, lookback, rule schedules được hiểu? | Không hứa sao chép full history |
| Trước | Series cardinality/payload/timeout đã được sizing? | Có baseline và budget |
| Trước | Nhãn job/instance, cluster/region/replica có contract rõ? | Không collision/HA double count |
| Trước | TLS/auth/secret và network access phù hợp? | Không public/không bypass CA |
| Trước | Cần native histogram hoặc NHCB? | Version, Protobuf scrape và converter đã thử |
| Trước | Recording rules tại nguồn dùng rate trước sum? | Đơn vị/phép toán đúng, không double rate |
| **Trong** | Thay đổi ở GitOps/Operator/config owner đúng? | Không sửa tạm trong container |
| Trong | <code>promtool check config</code> PASS? | YAML hợp lệ trên binary tương thích |
| Trong | Canary một job/nguồn nhỏ trước? | Response labelsets/samples đúng phạm vi |
| Trong | <code>/api/v1/targets</code> ở đích cho source khỏe? | LastError rỗng, duration hợp budget |
| Trong | <code>scrape_samples_scraped</code>, head series, append rate không đột biến? | Không tăng cardinality ngoài dự tính |
| **Sau** | Đích chỉ có những metrics mong đợi? | Query raw/recorded labelsets |
| Sau | <code>honor_labels</code> bảo toàn labels? | Không có <code>exported_job</code> ngoài ý muốn |
| Sau | Timestamps/freshness đúng? | So source/destination với <code>timestamp()</code> |
| Sau | Global error ratio/quantile đúng? | Sum numerator/denominator, bucket math |
| Sau | Không kéo trùng HA replicas? | Có dedup/authoritative policy |
| Sau | Grafana/alerting xử lý No data đúng? | Không coi nguồn mất telemetry là khỏe |
| Sau | Disk/WAL/CPU/network ở cả source và destination có headroom? | Không timeout/cạn tài nguyên |
| Sau | Rollback có thể khôi phục scrape config? | Có owner, diff, incident note |

**Điều kiện buộc phải dừng rollout:** không giải thích được tập series match, response tăng đột biến, nhãn collision/đếm đôi, source hoặc đích timeout, histogram mất, hoặc SLO alert sai. Giảm phạm vi và khôi phục config an toàn trước khi tiếp tục.

## 40. Tài liệu tham khảo chính thức

Các tài liệu dưới đây được đối chiếu với **Prometheus docs hiện hành** khi soạn bài. Đối với hệ thống đang chạy phiên bản cố định, ưu tiên tài liệu theo đúng release, nhất là các phần native histogram, Protobuf và scrape configuration:

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hai mô hình hierarchical/cross-service, endpoint <code>/federate</code>, bắt buộc <code>match[]</code>, union giữa selectors, <code>honor_labels</code> và ví dụ scrape config.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>scrape_configs</code>, <code>metrics_path</code>, <code>params</code>, <code>honor_labels</code>, <code>honor_timestamps</code>, external labels, auth/TLS, <code>scrape_native_histograms</code>, <code>metric_relabel_configs</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selectors, label matching, anchored regex, lookback, staleness và cấu trúc PromQL.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/query</code>, <code>/api/v1/query_range</code>, <code>/api/v1/series</code>, status/config, target health.
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/): native histogram qua federation/Protobuf, mixed float/histogram types và NHCB rendering/conversion.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): classic text/Protobuf exposition, labels và timestamps.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): biểu thức <code>rate</code>, aggregation, nhãn và chu kỳ đánh giá.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, No data và tác động của thiếu samples.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>histogram_quantile</code>, <code>timestamp</code> và các hàm range.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB chunks, WAL, retention và limits của việc thu thêm series.
- [Prometheus — Security Model](https://prometheus.io/docs/operating/security/): nguy cơ lộ dữ liệu qua HTTP endpoints, nguyên tắc hạn chế truy cập.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): chuẩn metric/labels, kiểm soát cardinality.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): validate config trước khi reload/rollout.

Trong tất cả examples, <code>source-prometheus</code>, <code>checkout</code>, các timestamps và values là **dữ liệu minh họa**; lab có tác động chỉ dành cho **sandbox được cấp quyền**. Không có thao tác API quản trị TSDB hoặc thay đổi production nào được thực hiện trong quá trình viết tài liệu.

## 41. Kết luận

<code>/federate</code> là endpoint để một Prometheus **lấy các giá trị hiện hành của những time series được chọn** từ Prometheus khác. Tham số <code>match[]</code> bắt buộc phải có ít nhất một, mỗi giá trị là **instant vector selector**; **nhiều tham số <code>match[]</code> là OR (union)**, còn **nhiều label matchers trong cùng một selector là AND**. Đây là nền tảng để tránh kéo quá nhiều dữ liệu hoặc bỏ sót metrics.

Một job federation đúng hướng dùng <code>metrics_path: /federate</code>, <code>params: {"match[]": [...]}</code> và thường đặt <code>honor_labels: true</code> để giữ nhãn nguồn. Cần hiểu <code>honor_timestamps</code>, staleness, external labels **được thêm sau khi chọn local series** và nguy cơ double-count HA replicas. Federation không thay việc lấy **lịch sử đầy đủ** bằng Remote Write hoặc long-term storage: downstream chỉ ghi những snapshots nó đã scrape tại từng thời điểm.

Để vận hành hiệu quả, hãy **tạo recording rules tổng hợp tại nguồn**, federate đúng metrics cấp service/region, đo số series/response/TSDB budget, bảo vệ TLS/auth và theo dõi health ở **cả source lẫn destination**. Native histograms đòi scraper đích hỗ trợ Protobuf và được kiểm thử riêng; classic/NHCB/mixed types không thể được xem là tương đương hoàn toàn. Bằng việc preview selectors bằng GET, canary nhỏ, đọc lại labels/timestamps và kiểm tra PromQL/Grafana, bạn có thể mở rộng hệ thống giám sát theo tầng mà vẫn giữ **độ chính xác dữ liệu, khả năng truy nguyên và ngân sách tài nguyên**.
