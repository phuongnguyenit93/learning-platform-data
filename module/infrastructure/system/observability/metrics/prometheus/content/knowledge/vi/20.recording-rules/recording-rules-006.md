# Chi phí thêm chuỗi lưu trữ và đánh đổi với chi phí truy vấn

**Recording rule** trong Prometheus giúp tính trước một biểu thức PromQL theo lịch và lưu kết quả thành **time series mới**. Nhờ đó, những dashboard và alert thường xuyên đọc cùng một phép tính đắt tiền có thể truy vấn nhanh hơn. Nhưng việc tính sẵn không miễn phí: hệ thống phải đánh giá rule định kỳ, ghi thêm mẫu vào TSDB, duy trì nhãn/index/WAL và đôi khi gửi các mẫu mới tới remote storage.

Câu hỏi thiết kế không phải **“có thể tạo recording rule không?”**, mà là **“giảm được bao nhiêu chi phí truy vấn so với số chuỗi, số mẫu, CPU đánh giá và độ trễ dữ liệu phải trả thêm?”**. Nếu một dashboard hiếm khi mở, một rule chạy liên tục mỗi 15 giây có thể tốn tài nguyên hơn chính truy vấn trực tiếp. Ngược lại, nếu hàng nghìn lượt đọc cùng biểu thức **sum(rate(...))** trên hàng trăm nghìn series, một rule gộp xuống vài chục series có thể giảm đáng kể tải.

Bài thuộc chương **Quy tắc ghi** của module **OBSERVABILITY_METRICS_PROMETHEUS**, kết nối thực hành thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana, remote write và kiểm soát hiệu năng/cardinality.

**Sau bài học, bạn có thể:**

1. Diễn giải recording rule như một dạng **kết quả tính sẵn theo thời gian** nhưng không nhầm với bộ nhớ đệm truy vấn.
2. Dự tính **số series mới**, **số samples/ngày**, dung lượng lưu trữ ước lượng và tác động tới head, WAL, index, remote write.
3. So sánh **CPU truy vấn trực tiếp nhiều lần** với **CPU đánh giá rule định kỳ** bằng mô hình định lượng có giả định rõ.
4. Thiết kế **grouping labels** và **interval** hợp lý; tránh tạo gần như một bản sao đầy đủ của dữ liệu nguồn.
5. Xác minh hiệu quả bằng self-metrics của Prometheus, benchmark A/B, rule evaluation health và quan sát Grafana.
6. Chọn giải pháp thay thế khi recording rule không có lợi, đồng thời bảo vệ ý nghĩa thống kê, SLO và khả năng chẩn đoán.

## 1. Recording rule làm gì với dữ liệu?

### 1.1. Truy vấn trực tiếp so với tính sẵn

Giả sử endpoint checkout xuất Counter theo instance, route, method và status:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

Nếu có nhiều người mở một panel Grafana và mỗi panel làm mới liên tục, biểu thức này được tính lại ở các thời điểm truy vấn. Một recording rule có thể tính nó một lần theo lịch:

~~~yaml
groups:
  - name: checkout-rates
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{environment="production"}[5m])
          )
~~~

Sau khi Prometheus nạp và đánh giá rule, dashboard có thể dùng:

~~~promql
service:http_requests:rate5m{service="checkout"}
~~~

Biểu thức mới chọn **các sample tốc độ đã được lưu**, thay vì mỗi lượt truy vấn phải scan raw Counter samples của cửa sổ 5 phút và thực hiện tổng hợp.

**Điều không thay đổi:** metric **http_requests_total** gốc vẫn được ingest và lưu theo retention như trước. Tạo recording rule **không xóa**, **không giảm cardinality nguồn**, **không giảm số mẫu scrape**, và **không tự thay mọi panel** sang metric mới.

### 1.2. Sơ đồ chi phí trước và sau

~~~mermaid
flowchart TB
  A["Exporters / ứng dụng"] --> S["Scrape raw metrics"]
  S --> TS["Prometheus TSDB: raw series"]
  TS --> Q1["Query trực tiếp: rate + sum"]
  Q1 --> D1["Grafana / API / alerts"]
  TS --> EV["Rule evaluator: chạy theo interval"]
  EV --> NEW["Ghi series mới vào TSDB"]
  NEW --> Q2["Truy vấn tên recording rule"]
  Q2 --> D2["Grafana / API / alerts"]
  NEW -.-> RW["Remote write nếu cấu hình gửi"]
~~~

Hai đường có chi phí khác nhau:

| Thành phần | Truy vấn trực tiếp | Có recording rule |
|---|---|---|
| Đọc raw series khi mở dashboard | Có, trong mỗi lần query | Thường giảm nếu panel chỉ đọc kết quả ghi |
| Tính rate/aggregation theo lịch | Không, trừ các consumers khác | **Có**, ngay cả khi không ai xem |
| Series mới trong local TSDB | Không | **Có** |
| Samples, WAL, chunks, index mới | Không | **Có** |
| Remote write samples mới | Không | **Có thể có** nếu pipeline gửi metric |
| Tính linh hoạt thay bộ nhãn/khung thời gian | Cao khi raw data còn | Giới hạn bởi dữ liệu đã ghi |
| Độ phân giải của kết quả | Theo raw samples, query step | Bị ràng buộc bởi interval của rule và query step |
| Giá trị trong lịch sử trước khi tạo rule | Có thể tính từ raw metrics còn lưu | **Không tự có** cho recording rule mới |

### 1.3. Rule không phải cache theo yêu cầu

Một cache thông thường chỉ giữ kết quả sau khi có truy vấn, có thể hết hạn và phụ thuộc cache key. Recording rule **chạy chủ động theo lịch**, kể cả khi không dashboard nào mở. Kết quả được **ingest vào TSDB như time series mới**, không chỉ tồn tại trong bộ nhớ của query engine.

Vì vậy, câu hỏi về lợi ích phải tính cả **những lần rule chạy khi không có người dùng**, và câu hỏi về lưu trữ phải xét **mỗi labelset đầu ra** cộng với **tần suất evaluation**.

### 1.4. Tên và nhóm nhãn là một hợp đồng dữ liệu mới

Recording rule tạo series mới dưới tên trong **record:**. Ví dụ:

~~~promql
service:http_requests:rate5m
~~~

là một metric đã tính tốc độ/giây, **không phải Counter**. Không dùng:

~~~promql
rate(service:http_requests:rate5m[5m])
~~~

để “tính tốc độ request lần hai”; đang lấy rate của một Gauge-like result nên không còn ngữ nghĩa request rate ban đầu.

Một rule đặt sai tên hoặc làm mất nhãn **cluster/environment** có thể khiến dashboard đọc nhầm service giữa các cụm. Chi phí vận hành của recording rule bao gồm cả **bảo trì hợp đồng nhãn**, không chỉ byte trên ổ đĩa.

## 2. Bốn loại chi phí cần đặt lên bàn cân

### 2.1. Ma trận chi phí

| Loại chi phí | Gây ra bởi | Biểu hiện thực tế | Đo bằng gì |
|---|---|---|---|
| **CPU/RAM đánh giá rule** | Truy vấn PromQL chạy lặp lại theo interval | Rule evaluation chậm, query contention, missed iterations | Rule self-metrics, query instrumentation |
| **Local TSDB storage** | Ghi mỗi output series theo lịch | WAL, head chunks, index, compressed blocks, retention | Head series, samples appended, dung lượng TSDB |
| **Remote pipeline** | Gửi series recorded tới remote backend | WAL/queue pressure, network traffic, backend ingestion và lưu trữ | Remote-write metrics, backend billing |
| **Chi phí đọc của consumers** | Dashboard, alert, API truy vấn trực tiếp/recorded | Latency, CPU/query, samples touched, fanout | Benchmark, query timings, dashboard load |
| **Độ trễ/độ chính xác** | Evaluation cadence, dữ liệu đến muộn, grouping | Stale values, không có lịch sử trước rule, mất dimension | So raw với recorded, lag, SLO checks |
| **Vận hành và quản trị** | Thêm rule files, deployments, migration | Quy tắc lỗi, tên trùng, schema churn, rollback | Kiểm thử, review labels, runbook |

Điều quan trọng: **không cộng trực tiếp CPU giây với byte ổ đĩa** như thể chúng cùng đơn vị. Muốn đánh giá hòa vốn bằng tiền, phải quy đổi chi phí CPU, lưu trữ, egress/remote ingest và vận hành theo mức giá/hạ tầng của tổ chức. Nếu chưa có quy đổi, sử dụng **một bảng nhiều tiêu chí** và ngưỡng chấp nhận được cho từng loại tài nguyên.

### 2.2. Chi phí cố định theo thời gian và chi phí theo nhu cầu

Một recording rule chạy mỗi phút có khoảng **1.440 lần đánh giá mỗi ngày**, dù số lần người dùng mở dashboard là 0 hay 10.000.

Truy vấn trực tiếp tăng theo **số consumers**, **số refreshes**, **số evaluation steps trong range query**, lượng dữ liệu phải đọc và khả năng dùng cache/query frontend của backend. Như vậy:

- **Ít người dùng, query rẻ** → tính sẵn có thể không đáng.
- **Nhiều người dùng, query nặng, cùng biểu thức** → khả năng có lợi cao.
- **Query nặng nhưng trả hàng trăm nghìn series** → recording rule vẫn có thể quá đắt do output cardinality cao.
- **Query ít được đọc nhưng cần cho alert quan trọng** → có thể ưu tiên độ ổn định/tách tải, dù không hòa vốn thuần CPU.

### 2.3. Kết quả tính sẵn cũng cần CPU để được truy vấn

Một panel đọc:

~~~promql
service:http_requests:rate5m
~~~

vẫn thực hiện label matching, đọc samples đã lưu, giải nén chunks và truyền dữ liệu tới Grafana. Nó **thường rẻ hơn** phép rate+sum trên tập raw lớn, nhưng **không phải truy vấn miễn phí**.

Nếu dashboard yêu cầu 30 ngày dữ liệu mỗi 5 giây, truy vấn recording rule vẫn phải đọc một lượng samples lớn nếu retention và evaluation interval phù hợp. Không dùng câu “recording rule làm query bằng O(1)” như một bảo đảm thuật toán.

## 3. Số series đầu ra: yếu tố chi phí quan trọng nhất

### 3.1. Mỗi tổ hợp nhãn đầu ra là một series riêng

Giả sử ứng dụng xuất:

| Chiều nhãn | Số giá trị giả định |
|---|---:|
| instance | 500 |
| route | 40 |
| method | 3 |
| status_class | 5 |

Nếu mọi tổ hợp đều có metrics, một Counter có thể tạo:

\[
500 \times 40 \times 3 \times 5=300.000\ \text{series}.
\]

**300.000** là số tổ hợp **tối đa theo giả định dữ liệu dense**, không phải khẳng định production nào cũng xuất đầy đủ; nhiều route/method/status combinations có thể không bao giờ xuất hiện. Cần đo cardinality thực trước khi quyết định.

Một recording rule tổng theo service:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

có thể trả **1 series** nếu selector chỉ chứa một service. Một rule theo route:

~~~promql
sum by (service, route) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

có thể trả khoảng **40 series**. Nhưng rule giữ instance, route, method và status:

~~~promql
sum by (instance, route, method, status_class) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

có thể trả gần **300.000 series**, tương đương gần nguyên tập Counter rate gốc. Dù có lợi ở một số truy vấn, rule này thêm chi phí ingest/retention rất lớn và **ít hiệu quả thu gọn cardinality**.

### 3.2. Công thức series theo nhãn

Với một recording rule có output groups được định danh bởi các labels giữ lại:

\[
N_{\text{output}}=\text{số labelsets khác nhau thực sự có kết quả}.
\]

Khi chưa có dữ liệu thực, có thể ước tính biên trên:

\[
N_{\text{output}} \leq \prod_{i=1}^{k} |L_i|
\]

trong đó **|L_i|** là số giá trị của chiều nhãn i được giữ; biên trên này thường **phóng đại** vì các chiều có thể phụ thuộc hoặc tổ hợp không tồn tại.

Ví dụ **service × environment × route** với 20 services, 3 environments, 40 routes:

~~~text
Upper bound = 20 × 3 × 40 = 2.400 series/rule
~~~

Nếu mỗi service chỉ có 10 routes trong một environment, số thực có thể nhỏ hơn rất nhiều. Không lấy tích các chiều rồi cam kết chính xác số series sẽ xuất hiện.

### 3.3. Dùng PromQL để ước lượng trên dữ liệu hiện tại

Trước khi tạo rule, chạy biểu thức trực tiếp nhưng chỉ cần đếm output groups:

~~~promql
count(
  sum by (service, route) (
    rate(http_requests_total{environment="production"}[5m])
  )
)
~~~

Nếu trả **250**, tức tại timestamp đang query biểu thức dự kiến tạo khoảng **250 output series**. Để xem phân bố theo service:

~~~promql
count by (service) (
  sum by (service, route) (
    rate(http_requests_total{environment="production"}[5m])
  )
)
~~~

Các con số là **ảnh chụp tại thời điểm hiện tại**, không phải đỉnh 30 ngày. Khi rollout, auto-scaling hoặc metric churn xảy ra, số output labelsets có thể khác. Hãy so vài timestamps, peak hours và đợt deploy.

### 3.4. by và without thay đổi cardinality lẫn ý nghĩa

~~~promql
sum by (service, route) (
  rate(http_requests_total[5m])
)
~~~

giữ đúng service/route, còn:

~~~promql
sum without (instance) (
  rate(http_requests_total[5m])
)
~~~

giữ **mọi nhãn trừ instance**, có thể vẫn giữ method, status_class, pod, namespace, version, cluster và các nhãn mới sau rollout. Đầu ra có thể lớn hơn rất nhiều dự tính khi schema thay đổi.

**by(...)** cho schema kết quả rõ và ổn định; **without(...)** có ích khi chủ đích giữ mọi chiều khác. Cả hai đều hợp lệ, nhưng phải đánh giá chi phí theo **nhãn thực sự của nguồn**.

Không loại nhãn **cluster, tenant, environment** chỉ để giảm series nếu điều đó làm cộng lẫn các nguồn không tương thích. Một recording rule rẻ nhưng ghi dữ liệu sai sẽ tạo chi phí vận hành lớn hơn chi phí tài nguyên tiết kiệm được.

### 3.5. Một rule không nhất thiết luôn ghi cùng số series

Một output group chỉ tồn tại khi biểu thức trả sample phù hợp. Nếu rate cần ít nhất hai mẫu mà một instance mới khởi động, group có thể tạm vắng. Nếu labelset đổi, series cũ và mới có thể cùng chiếm head/index trong một khoảng dù chỉ một nhóm đang active.

Đánh giá storage phải phân biệt **active output series**, **total unique series trong retention** và **series churn**. Hai rule có cùng số active series tại một thời điểm nhưng một rule đổi labels mỗi lần deploy sẽ tạo nhiều series lịch sử/index hơn.

## 4. Từ số series đến số samples và dung lượng TSDB

### 4.1. Công thức đầu tiên: samples mỗi ngày

Nếu rule ghi **N output series**, chạy mỗi **I giây**, và mỗi series liên tục có một sample ở mỗi evaluation thành công:

\[
\text{samples/ngày} \approx N \times \frac{86.400}{I}.
\]

Nếu có **R ngày retention**, tổng số samples trong quãng thời gian đó:

\[
\text{samples/retention} \approx N \times \frac{86.400\times R}{I}.
\]

Đây là **ước lượng trạng thái ổn định**. Nếu một số output groups vắng, rule thất bại, hoặc series mới liên tục sinh ra, số samples thực và chi phí index/head sẽ khác.

### 4.2. Bảng đối chiếu theo số series và interval

| Output series | Evaluation interval | Số lần/ngày | Samples/ngày | Samples/30 ngày |
|---:|---:|---:|---:|---:|
| 100 | 60s | 1.440 | **144.000** | **4,32 triệu** |
| 500 | 30s | 2.880 | **1,44 triệu** | **43,2 triệu** |
| 1.000 | 60s | 1.440 | **1,44 triệu** | **43,2 triệu** |
| 10.000 | 60s | 1.440 | **14,4 triệu** | **432 triệu** |
| 10.000 | 30s | 2.880 | **28,8 triệu** | **864 triệu** |
| 10.000 | 15s | 5.760 | **57,6 triệu** | **1,728 tỷ** |

Chỉ riêng việc đổi interval từ **60s** xuống **15s** làm số điểm ghi lý tưởng tăng **4 lần**, khi giữ nguyên output series và khoảng retention.

### 4.3. Ước lượng compressed blocks: 1–2 byte/sample chỉ là chỉ dẫn

Tài liệu Prometheus Storage đưa ra mức nén bình quân **khoảng 1–2 byte/sample** cho dữ liệu sample lưu trong TSDB, hữu ích để dự trù sơ bộ.

Với **10.000 output series**, interval **30s**, retention **30 ngày**:

~~~text
Samples/ngày  = 10.000 × (86.400/30) = 28.800.000
Samples/30d   = 28.800.000 × 30 = 864.000.000

Với 1 byte/sample ≈ 864.000.000 byte ≈ 0,864 GB (hệ 10)
Với 2 byte/sample ≈ 1.728.000.000 byte ≈ 1,728 GB (hệ 10)
~~~

Đây là **ước lượng phần sample compression**, **không phải dự báo đầy đủ disk**. Thực tế còn:

- Index tên metric, labels và series postings.
- WAL và checkpoint, head chunks và bộ nhớ head.
- Metadata và các khối đang compaction.
- Churn do labels đổi, series ngắn tồn tại, giá trị không nén tốt.
- Replication, remote storage policy và hệ số dự phòng capacity.
- Khác biệt giữa các loại sample, đặc biệt **native histogram**.

Không dùng con số 1–2 byte/sample làm mức phí/billing cố định cho mọi backend hoặc đảm bảo tổng dung lượng.

### 4.4. Vì sao WAL, head và index cũng tăng?

Prometheus ghi samples vào **head** và **WAL** để khôi phục sau sự cố trước khi nén thành TSDB blocks. Mỗi recorded labelset mới làm tăng nhu cầu quản lý series identity, symbols/postings và chunks. Series churn có thể khiến số series **từng xuất hiện** trong retention cao hơn active series.

Dữ liệu thường được gộp thành các blocks ban đầu khoảng hai giờ rồi compaction dần. Trong giai đoạn compaction, block cũ và mới có thể cùng tồn tại tạm thời, khiến disk đỉnh lớn hơn kích thước compressed blocks ở trạng thái ổn định.

Vì thế một rule có 10.000 output series cập nhật mỗi 30s **không chỉ trả thêm vài GB chunks**; nó còn có thể tạo tác động tới restart/WAL replay, RAM, query index và retention cleanup.

### 4.5. Remote write có thể nhân chi phí

Nếu Prometheus gửi mẫu mới qua **remote_write**, recorded series cũng có thể trở thành nguồn ingest tại backend remote, tùy **write_relabel_configs** và cấu hình pipeline.

Điều cần xem:

- Số samples/giây phát sinh do rule tại Prometheus.
- Các mẫu này có được gửi lên backend không?
- Backend tính phí theo samples, active series, GB stored, retention hay query?
- Có nhiều replicas HA cùng tạo/gửi recording rules không?
- Remote backend có dedup phù hợp theo replica label không?
- Nếu đã có rule tính ở tầng khác, có đang materialize cùng phép tính hai lần không?

**Không nên mặc định rằng rule chỉ tốn disk local.** Một số tổ chức phải trả thêm cả ingest và storage của remote backend, và mô hình giá phụ thuộc nhà cung cấp.

## 5. Chi phí truy vấn: quy mô đầu vào và mức độ tái sử dụng

### 5.1. Truy vấn trực tiếp đắt ở đâu?

Một biểu thức:

~~~promql
sum by (service, route) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

có thể cần:

1. Xác định các series khớp selectors từ index.
2. Đọc các samples trong range **[5m]** cho từng Counter series.
3. Xử lý missing samples, Counter resets, extrapolation.
4. Tạo các sample rate tại mỗi thời điểm đánh giá.
5. Tổng hợp theo nhãn **service, route**.
6. Trả một instant vector hoặc nhiều điểm cho range query.

Nếu có 300.000 Counter series thì query có thể phải xử lý rất nhiều samples, dù chỉ trả vài chục route groups. Độ nặng cụ thể phụ thuộc cách index, blocks trong cache, RAM, scrape interval, matcher selectivity, query step và tối ưu hóa của query engine.

**Không suy ra CPU chỉ từ số output series.** Một truy vấn sum trên 300.000 input series trả một kết quả vẫn có thể đắt. Ngược lại, một truy vấn đơn giản trên vài chục series thường không cần recording rule.

### 5.2. Range query còn đánh giá ở nhiều timestamp

Grafana thường dùng **range query** cho biểu đồ:

~~~text
start = 10:00
end   = 11:00
step  = 30s
~~~

Trong một giờ có khoảng **121 evaluation timestamps** nếu tính cả hai đầu theo quy ước bước. Tại từng bước, biểu thức rate+sum có thể cần đọc dữ liệu thời gian liên quan đến cửa sổ **[5m]**.

Prometheus có thể tận dụng bộ nhớ đệm, index và các tối ưu hóa nội bộ; không được lấy 121 lần query rồi khẳng định chi phí luôn chính xác 121× một instant query. Nhưng đó là lý do **range query dài với step mịn** có thể tốn hơn nhiều so với một phép đọc instant.

Khi panel chuyển sang recorded metric:

~~~promql
service_route:http_requests:rate5m
~~~

engine có thể đọc các sample đã tính sẵn, giảm công việc rate trên raw Counter. Tuy nhiên nếu panel vẽ 30 ngày ở step 10 giây trong khi rule chạy 60 giây, việc đọc nhiều points gần nhau **không tăng độ phân giải thực của recorded samples**.

### 5.3. Số người dùng và refresh cadence

Giả sử một tổ chức có:

- 40 người dùng mở một panel trong 30 phút mỗi ngày.
- Panel refresh mỗi 30 giây.
- Mỗi lượt refresh thực hiện một request datasource tương ứng.

Số request/ngày ước tính:

~~~text
40 users × (30 phút × 60 / 30 giây)
= 40 × 60
= 2.400 request/ngày
~~~

Đây chỉ là mô hình **một panel và một kiểu session**, không phải con số đo của Grafana. Dashboard có thể có nhiều panels, nhiều variables, query cache hoặc những người dùng trùng session. Trong thực tế, phải đo lượng truy vấn thật ở datasource, nhất là khi có Grafana query caching hoặc remote query frontend.

### 5.4. Lợi ích tính sẵn phụ thuộc mức độ dùng chung biểu thức

| Tình huống | Khả năng có lợi của recording rule | Lý do |
|---|---|---|
| Một người chạy query ad hoc mỗi tháng | Thấp | Rule vẫn chạy định kỳ |
| Nhiều dashboard dùng **cùng expression và grouping** | Cao | Chia sẻ một kết quả được tính trước |
| Dashboard nào cũng đổi **route, environment, window** tùy ý | Hạn chế | Rule không linh hoạt đủ; vẫn cần raw |
| Alert cần tính cùng request rate cho nhiều điều kiện | Có thể cao | Alert có thể dùng metric đã chuẩn hóa |
| Query cơ bản chỉ chọn một Gauge | Thấp | Chi phí trực tiếp đã rẻ |
| Query có subquery, nhiều histogram buckets, aggregation lớn | Có thể cao | Tính sẵn phần nặng giúp giảm tải nhiều lần |
| Query raw đã được backend cache hiệu quả | Cần đo lại | Lợi ích tính sẵn có thể nhỏ |
| Rule output gần bằng raw cardinality | Rủi ro cao | Thêm ingestion nhiều mà vẫn phải xử lý dữ liệu lớn |

### 5.5. Khi query trực tiếp vẫn cần thiết

Người vận hành đôi lúc cần thay đổi query để điều tra một incident:

~~~promql
sum by (instance, route, status_class) (
  rate(http_requests_total{job="checkout"}[1m])
)
~~~

Nếu chỉ recording rule theo service được giữ, kết quả đã mất các dimensions **instance, status_class**. Không thể khôi phục chúng từ service-level rate. Do đó giữ raw metric phục vụ debugging hoặc thiết kế thêm mức tổng hợp phù hợp nếu nhu cầu lặp lại đủ lớn.

Tạo quá nhiều recording rules để dự phòng mọi tổ hợp labels/window lại làm tăng series và CPU. Cần chọn **một số mức tổng hợp thực sự được tái sử dụng**, không biến Prometheus thành hệ thống materialize mọi phép nhóm có thể có.

## 6. Mô hình hòa vốn: khi nào recording rule đáng trả chi phí?

### 6.1. Công thức so sánh CPU đơn giản

Đặt:

- **Q**: số lượt truy vấn một biểu thức/ngày, trong cùng điều kiện so sánh.
- **C_raw**: CPU giây trung bình của một lượt query raw.
- **C_rec**: CPU giây trung bình của một lượt query đọc recording rule.
- **E**: số lần recording rule được đánh giá/ngày.
- **C_eval**: CPU giây trung bình của một lần rule evaluation.
- **C_store**: chi phí storage/remote_write/vận hành thêm, chưa quy đổi về CPU.

Phần CPU tiết kiệm ước lượng:

\[
\mathrm{CPU}_{saved/day}
=Q(C_{raw}-C_{rec})-EC_{eval}.
\]

Nếu chỉ so về CPU và giả định **C_raw > C_rec**, điểm hòa vốn là:

\[
Q_{break-even}=\frac{E\times C_{eval}}{C_{raw}-C_{rec}}.
\]

**Giới hạn mô hình:** công thức bỏ qua tác động contention, cache khác nhau, chi phí ghi TSDB trực tiếp và các lợi ích phi CPU. Nếu dùng **wall-clock duration** thay CPU giây, mô hình chỉ là so sánh độ trễ tương đối, **không phải kế toán CPU chính xác** vì các query có thể chạy song song hoặc chờ IO.

### 6.2. Ví dụ giả định có lợi

Giả sử quan sát hoặc mô phỏng cho một expression:

~~~text
Rule interval = 60 giây
E = 86.400/60 = 1.440 evaluations/ngày

C_eval = 0,25 CPU-giây/evaluation
C_raw  = 0,35 CPU-giây/query trực tiếp
C_rec  = 0,03 CPU-giây/query qua recorded series

Q = 2.400 lượt truy vấn/ngày
~~~

Phép tính:

~~~text
Tiết kiệm CPU mỗi query = 0,35 - 0,03 = 0,32 CPU-giây

Tiết kiệm ở 2.400 queries = 2.400 × 0,32 = 768 CPU-giây/ngày
Chi phí rule evaluation  = 1.440 × 0,25 = 360 CPU-giây/ngày

Tiết kiệm ròng mô hình   = 768 - 360 = 408 CPU-giây/ngày

Điểm hòa vốn CPU        = 360/0,32 = 1.125 queries/ngày
~~~

Với Q=2.400, recording rule **có vẻ có lợi về CPU** trong mô hình giả định. Nhưng trước khi quyết định vẫn cần cộng chi phí TSDB, WAL, remote backend, query cache, tải khi compaction và kiểm tra độ trễ/sai số.

**Không lấy các con số CPU 0,25/0,35/0,03 như benchmark thực tế của Prometheus**: chúng được chọn hoàn toàn để minh họa mô hình. Phải đo hoặc ước lượng có căn cứ trên chính hạ tầng sử dụng.

### 6.3. Ví dụ ít người dùng: không hòa vốn

Giữ mọi giả định chi phí như trên nhưng chỉ có **600 queries/ngày**:

~~~text
Tiết kiệm khi không lặp raw query = 600 × 0,32 = 192 CPU-giây
Rule evaluation                    = 360 CPU-giây
Hiệu quả CPU mô hình               = 192 - 360 = -168 CPU-giây/ngày
~~~

Ở đây rule **tốn thêm CPU**, chưa kể storage. Với nhu cầu ít, nên cân nhắc tối ưu query, panel refresh, cache hoặc truy vấn trực tiếp trước.

### 6.4. Thêm storage vào quyết định

Giả sử recording rule tạo 500 output series và chạy mỗi 60 giây:

~~~text
500 × 1.440 = 720.000 samples/ngày
30 ngày = 21.600.000 samples
Chunk sample data ≈ 21,6–43,2 MB (1–2 byte/sample, sơ bộ)
~~~

Phần này chưa gồm label index, WAL, head, compaction, remote write hoặc những metric series do rules khác sinh ra.

Nếu backend remote tính phí theo samples, 720.000 samples/ngày là đầu vào hữu ích để tính ngân sách, nhưng **đơn giá và điều kiện dedup phải lấy từ hợp đồng thật**. Không tự gán giá mỗi triệu samples.

### 6.5. Quy đổi tài nguyên thành một quyết định vận hành

Thay vì kết luận từ CPU đơn lẻ, có thể áp dụng:

\[
\mathrm{Benefit}
=
\mathrm{Query\ cost\ avoided}
-
\mathrm{Rule\ evaluation}
-
\mathrm{Local\ storage}
-
\mathrm{Remote\ ingest/storage}
-
\mathrm{Operations\ overhead}.
\]

Đơn vị của các hạng mục phải được quy đổi thống nhất (ví dụ tiền/tháng hoặc CPU/memory/disk budgets riêng). Ngoài lợi ích số học, còn cần một số **điều kiện bắt buộc**: alert không bị trễ ngoài SLO, output labels đúng, rule không liên tục missed evaluations và không mất dữ liệu quan trọng.

### 6.6. Những biến làm break-even thay đổi

- **Rule interval giảm** → E tăng, CPU evaluation và samples ghi tăng.
- **Q tăng** → lợi ích tái sử dụng recorded metric tăng.
- **Grouping hẹp tạo nhiều output series** → storage và query recorded có thể tăng.
- **Cache/query frontend mạnh** → C_raw hiệu dụng giảm.
- **Raw input cardinality tăng** → C_eval và C_raw thường tăng.
- **Retention tăng** → chi phí storage tăng, không làm CPU evaluation mỗi ngày tự tăng.
- **HA replicas cùng đánh giá rules** → CPU local có thể nhân theo replica; remote storage còn phụ thuộc dedup.
- **Biểu thức thay đổi thường xuyên** → chi phí duy trì/migrate recording rules tăng.

## 7. Thiết kế nhóm nhãn: ví dụ checkout và đánh đổi độ chi tiết

### 7.1. Bối cảnh

Giả sử checkout có:

~~~text
100 instances
40 routes
3 HTTP methods
5 status classes
= tối đa 100 × 40 × 3 × 5 = 60.000 Counter series
~~~

Các consumers có nhu cầu khác nhau:

- Dashboard tổng traffic toàn service.
- Dashboard traffic/error ratio theo route.
- On-call tìm instance và status gây lỗi.
- SLO tính tỷ lệ 5xx cho từng route.

Một recording rule chỉ giữ **service** có output rất ít, nhưng không đủ cho dashboard theo route. Một rule giữ mọi nhãn trả đủ chi tiết, nhưng gần như nhân đôi lượng series đã có.

### 7.2. Ba cấp độ ghi kết quả

| Recording level | Grouping labels | Output tối đa sơ bộ | Công dụng |
|---|---|---:|---|
| Service | service, environment | 1 cho checkout production | Tổng throughput/SLO chung |
| Service-route | service, environment, route | ~40 | Panel theo endpoint và error ratio |
| Instance-route-method-status | instance, route, method, status_class, environment | ~60.000 | Debug cực chi tiết, storage lớn |

Nếu chọn interval 30 giây cho một rule với **60.000 series**:

~~~text
Samples/ngày = 60.000 × 2.880 = 172.800.000
Samples/30d  = 5.184.000.000
Chunk bytes sơ bộ ≈ 5,184–10,368 GB (hệ 10)
~~~

Không bao gồm TSDB head/WAL/index/remote backend. Trong khi đó rule 40 series chỉ ghi **115.200 samples/ngày**. Chênh lệch là **1.500 lần về samples** ở cùng interval.

### 7.3. Chọn chiều nhóm theo consumers có thật

Một nhóm nhãn có thể cân nhắc:

~~~promql
sum by (service, environment, route) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

Muốn tính error ratio theo route, ghi riêng tử và mẫu:

~~~promql
sum by (service, environment, route) (
  rate(http_requests_total{
    job="checkout",
    environment="production",
    status_class="5xx"
  }[5m])
)
~~~

~~~promql
sum by (service, environment, route) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

Sau đó chia hai rates theo cùng nhãn. Đừng chỉ lưu một **avg(error_ratio_per_instance)**, vì tỷ lệ đúng của toàn requests cần **tổng lỗi/tổng request** có trọng số theo traffic.

### 7.4. Khi nào cần ghi thêm tỷ lệ đã tính?

Ba lựa chọn:

1. **Ghi numerator và denominator**, chia khi truy vấn. Có hai tập series được lưu, linh hoạt cho nhiều alert/dashboard và phân tích lỗi.
2. **Ghi riêng ratio**, nếu đa số consumers chỉ cần tỷ lệ và muốn ít output series hơn. Nhưng ratio không đủ để tái tạo số lỗi, mẫu số hoặc chất lượng dữ liệu nguồn.
3. **Ghi cả numerator, denominator, ratio**, thuận tiện cho nhiều use cases nhưng thêm tập series thứ ba và chi phí đánh giá/lưu.

Không có cách tốt nhất tuyệt đối. Nếu ratio được tính rất rẻ từ hai recording metrics, ghi thêm tỷ lệ có thể không đáng chi phí storage. Nếu nhiều alert/dashboard đánh giá cùng phép chia rất thường xuyên hoặc cần một API contract ratio nhất quán, rule thứ ba có thể có ích.

### 7.5. Nhãn nào không nên đi vào output?

Những nhãn như **request_id**, **session_id**, raw URL, user_id hoặc pod UID làm cardinality tăng và có thể mang thông tin nhạy cảm. Các metric labels từ nguồn nên được thiết kế có giới hạn ngay tại instrumentation.

Một rule:

~~~promql
sum without (instance) (
  rate(http_requests_total[5m])
)
~~~

vẫn giữ mọi label còn lại, có thể gồm **pod, route, status, method, deployment**, thậm chí nhãn mới sau rollout. Đừng kỳ vọng nó chỉ còn service-level; hãy kiểm tra labels thật.

Mặt khác, **không được loại cluster/environment/tenant** chỉ để giảm series nếu các nguồn cần tách biệt. Một recorded metric trộn production và staging hoặc hai tenants sẽ gây sai số liệu dù rẻ hơn về lưu trữ.

## 8. Cấu hình recording rules có ngân sách rõ ràng

### 8.1. Rule file ví dụ

Giả sử các raw metrics có nhãn **cluster, environment, service, route, status_class** và cần hai rates cho checkout production:

~~~yaml
groups:
  - name: checkout-precompute
    interval: 1m
    limit: 500
    rules:
      - record: service_route:http_requests:rate5m
        expr: |
          sum by (cluster, environment, service, route) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )

      - record: service_route:http_5xx_requests:rate5m
        expr: |
          sum by (cluster, environment, service, route) (
            rate(http_requests_total{
              job="checkout",
              environment="production",
              status_class="5xx"
            }[5m])
          )
~~~

**Các điều kiện giả định:**

- Raw metrics thực sự có nhãn **cluster** ở bên trong Prometheus query. Global **external_labels** không tự xuất hiện trên các raw samples trong local PromQL, nên không được nêu cluster trong by rồi cho rằng Prometheus tự lấy từ external_labels.
- Rule tính **rate trước sum**, để Counter reset được xử lý theo từng series.
- **interval: 1m** nghĩa mỗi rule trong nhóm được đánh giá định kỳ một phút, không phải cứ mỗi scrape mới chạy.
- **limit: 500** là giới hạn số series một recording rule được phép tạo tại một evaluation (theo giới hạn cấp nhóm), không phải ngân sách ổ đĩa 500 series vĩnh viễn.
- Rule thứ hai có thể không tạo sample cho route không có series 5xx; không mặc định rằng tỷ lệ lỗi route vắng đồng nghĩa 0%.

### 8.2. Cảnh báo quan trọng về limit

Nếu số output series vượt **limit** trong cấu hình rule group, Prometheus **không giữ 500 series đầu và bỏ phần còn lại**. Theo tài liệu, việc đánh giá rule vượt giới hạn được ghi là **lỗi**, các series output của evaluation đó bị bỏ và **không ghi stale markers** trong trường hợp này.

Vì vậy **limit không phải một cơ chế lấy mẫu hay tự động thu gọn data**. Chọn limit cao hơn upper bound thực tế có headroom, thêm giám sát failures và chủ động sửa grouping/cardinality nếu chạm ngưỡng.

### 8.3. Gắn rules vào cấu hình Prometheus

Ví dụ trong cấu hình Prometheus được quản lý riêng:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - "/etc/prometheus/rules/checkout.yml"

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8080"]
~~~

Đây là **ví dụ độc lập**, không phải cấu hình production hoàn chỉnh: cần discovery, TLS/auth, labels cluster/environment, scrape target đúng và hạn mức bảo mật theo môi trường.

Cấu hình thực tế có thể chỉ định interval riêng tại group, khi đó **group interval** được ưu tiên so với global **evaluation_interval**.

### 8.4. Đọc recorded metric

Sau khi rule đã đánh giá thành công:

~~~promql
service_route:http_requests:rate5m{environment="production"}
~~~

và tỷ lệ 5xx theo route:

~~~promql
service_route:http_5xx_requests:rate5m
/
on(cluster, environment, service, route)
service_route:http_requests:rate5m
~~~

Điều kiện matching là hai sides cùng xuất các labels đã nêu. Nếu numerator vắng, ratio có thể vắng, không tự thành 0. Nếu denominator bằng 0, phép chia không cho một tỷ lệ hữu dụng.

**Không áp dụng rate() lần nữa** cho recording metric đã có tên **rate5m**: nó là tốc độ ước tính, không phải Counter raw.

### 8.5. Đặt tên rule có mục đích

Quy ước Prometheus thường dùng dạng **level:metric:operations**, ví dụ **service_route:http_requests:rate5m**. Tên có thể điều chỉnh theo tiêu chuẩn tổ chức, nhưng nên bảo đảm:

- Nhìn tên biết cấp độ grouping, metric nguồn, phép toán và thời gian.
- Kết quả rate không mang tên giống Counter **_total**.
- Tên khác nhau cho rate theo 1m, 5m, 30m nếu các consumers cần phân biệt.
- Có mô tả đi kèm về selectors/environment/cluster và các nhãn giữ lại.
- Không tạo series output trùng tên + labelset với một rule khác, tránh collisions.

Nếu phải đổi grouping labels hoặc định nghĩa metric, nên xem đó là **thay đổi hợp đồng dữ liệu** vì recorded series cũ và mới có thể cùng nằm trong retention.

## 9. Đánh đổi độ phân giải, độ mới và lịch sử truy vấn

Recording rule giảm chi phí query bằng cách **ghi các giá trị đã tính ở những timestamps rời rạc**. Điều này khác biệt với việc mỗi lần query đọc raw samples và đánh giá biểu thức theo timestamps được yêu cầu.

### 9.1. Evaluation interval là độ phân giải cơ bản của recorded series

Giả sử:

~~~text
Scrape interval       = 15 giây
Rule evaluation       = 60 giây
PromQL trong rule     = rate(http_requests_total[5m])
Grafana query step    = 15 giây
~~~

Raw Counter có thể có một sample mỗi 15 giây, nhưng recording rule **chỉ tạo một sample tốc độ mỗi 60 giây** cho mỗi output series đang tồn tại. Khi Grafana query recorded metric tại các bước 15 giây, nó không tự tính lại rate từ Counter trong những mốc không được ghi.

Trong truy vấn instant-vector, một timestamp nằm giữa hai lần đánh giá có thể dùng sample recorded gần nhất còn nằm trong lookback. Biểu đồ dễ xuất hiện **các đoạn giữ nguyên giá trị**, không phải thông tin rate mới mỗi 15 giây.

**Không kết luận:** vì panel refresh mỗi 15 giây nên recording rule 60 giây cho phép phân tích traffic thay đổi với độ phân giải 15 giây. Độ phân giải dữ liệu gốc được lưu là do **interval của rule** quyết định.

### 9.2. Biểu đồ nhanh và alert phản ứng nhanh có thể cần dữ liệu khác

Nếu một traffic spike kéo dài chỉ **20 giây**, rule đánh giá mỗi **60 giây** có thể không bắt đúng đỉnh hoặc chỉ ghi lại ảnh hưởng đã được làm mượt của rate 5 phút. Một alert dựa vào recorded metric 60 giây còn có thể chậm thêm một nhịp evaluation so với truy vấn trực tiếp.

Ví dụ đường dữ liệu:

~~~text
Scrape samples       mỗi 15s
Rate window          [5m]
Recording rule       mỗi 1m
Alerting evaluation  mỗi 1m
Alert for            5m
~~~

Tổng thời gian từ sự kiện đến cảnh báo **không đơn giản bằng 5 phút**. Nó chịu tác động của cửa sổ 5 phút, scrape delay, lần rule evaluation tiếp theo, lần alert evaluation tiếp theo và thời gian for cần duy trì. Khi chọn interval cần xem SLO và yêu cầu phát hiện sự cố, không chỉ disk.

### 9.3. Quy tắc chọn interval có điều kiện

| Mục đích | Interval thường cân nhắc | Đánh đổi |
|---|---|---|
| Dashboard xu hướng lâu dài, không cần phản ứng tức thời | 1–5 phút | Ít samples/CPU hơn, mất biến động ngắn |
| Dashboard vận hành làm mới thường xuyên | 30–60 giây | Cân bằng tương đối, tùy scrape |
| Alert cần phản ứng nhanh | Có thể 15–30 giây hoặc query raw | Tăng CPU/storage; phải kiểm thử latency |
| Báo cáo công suất theo giờ/ngày | Có thể dùng recorded aggregates thưa | Ít điểm, nhưng mất chi tiết và khả năng truy ngược |
| Phân tích forensic từng pod/route | Truy vấn raw/retention phù hợp | Không thay bằng service-level rule |

Đây **không phải giá trị bắt buộc**. Một rule interval 15 giây không hợp lý nếu raw scrape mỗi 60 giây mà query rate thiếu samples; ngược lại rule 5 phút có thể không đáp ứng alert cần phản ứng trong 2 phút.

### 9.4. Dữ liệu đến muộn và query_offset

Khi raw samples được ingest chậm (ví dụ remote write receiver hoặc pipeline có độ trễ), rule đánh giá ở thời điểm hiện tại có thể không đọc đủ dữ liệu. Prometheus hỗ trợ **query_offset** ở cấp rule group để dịch thời điểm đánh giá truy vấn về quá khứ.

Ví dụ chỉ để minh họa:

~~~yaml
groups:
  - name: delayed-source
    interval: 1m
    query_offset: 2m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

Chỉ bật offset sau khi đo được ingest delay và hiểu đúng tác động tới **freshness**. Một query_offset 2 phút có thể làm biểu đồ/alert dựa trên recorded metric **chậm hơn ít nhất khoảng tương ứng** so với dữ liệu raw mới nhất. Nó không giải quyết mất targets hoặc Counter instrumentation sai.

### 9.5. Rule mới không tự có dữ liệu lịch sử

Khi triển khai recording rule hôm nay, các series recorded thông thường chỉ có samples **từ những lần evaluation sau khi bật rule**, không tự tái tạo 30 ngày lịch sử từ raw TSDB.

Do đó:

~~~promql
service:http_requests:rate5m[30d]
~~~

có thể chỉ có vài giờ samples dù Counter gốc lưu được 30 ngày. Không được đọc một dashboard 30 ngày từ recorded metric mới tạo rồi kết luận traffic 30 ngày trước bằng 0.

Prometheus có hỗ trợ quy trình **backfill recording rules** bằng promtool/TSDB blocks, nhưng cần kế hoạch riêng về lịch sử, overlapping blocks, rule dependencies và an toàn dữ liệu; **không tự chạy backfill trên production** khi chưa xác minh tài liệu cho phiên bản và quy trình backup.

### 9.6. Recorded rate không khôi phục được Counter gốc

Một recorded metric như:

~~~promql
service:http_requests:rate5m
~~~

là **tốc độ trung bình đã được tổng hợp** tại từng evaluation. Không thể dùng nó để khôi phục chính xác Counter raw theo instance/status nếu những nhãn đó đã bị loại.

Tương tự:

~~~promql
increase(service:http_requests:rate5m[1h])
~~~

**sai ngữ nghĩa** vì increase dành cho Counter, trong khi giá trị rate có thể tăng/giảm bình thường. Một phép **avg_over_time(recorded_rate[1h])** có thể cho tốc độ trung bình của các samples đã ghi theo lịch, nhưng không mặc nhiên bằng rate của Counter gốc trên cửa sổ 1 giờ khi có resets, gaps hoặc khác trọng số thời gian.

Nếu consumers cần nhiều cửa sổ chính xác hoặc SLO dài hạn, phải giữ raw data hoặc thiết kế tập recording rules chuyên biệt theo số quan sát/tử-mẫu tương ứng.

## 10. Những chi phí ẩn khiến recording rule phản tác dụng

### 10.1. Nhiều interval và nhiều levels cho cùng metric

Giả sử một team materialize 4 nhóm chiều nhãn, mỗi nhóm lại tạo 3 cửa sổ **[1m]**, **[5m]**, **[30m]**:

~~~text
4 grouping levels × 3 rate windows = 12 recording rules
~~~

Nếu mỗi rule trả 2.000 series:

~~~text
12 × 2.000 = 24.000 output series hoạt động
~~~

Với interval 30 giây:

~~~text
24.000 × 2.880 = 69.120.000 samples/ngày
~~~

Một thiết kế “đã aggregate nên chắc rẻ” có thể tạo lượng dữ liệu mới rất lớn. Có thể thay bằng vài rules chia sẻ được cho use cases phổ biến, còn những truy vấn đặc thù chạy trực tiếp trên raw metrics.

### 10.2. Churn và label schema change

Giả sử một rule giữ nhãn **pod** và mỗi lần rollout tạo pod names mới. Dù cùng lúc chỉ có 1.000 pods, sau nhiều đợt deploy có thể có hàng nghìn **series identities lịch sử**.

Với nhóm nhãn ổn định như **service, route, environment**, recording rule giảm churn hơn. Nhưng nếu cần incident response theo pod, phải quyết định rõ retention và khả năng truy vấn raw. Không giữ pod_uid hoặc deployment hash chỉ vì có sẵn nếu đó không phải dimension của chỉ số cần ghi.

### 10.3. Hai Prometheus HA có thể tính và gửi cùng rule

Trong một cặp HA, mỗi Prometheus thường vẫn phải scrape và đánh giá recording rule độc lập để có khả năng hoạt động khi một replica lỗi. Khi remote write, hai output series có thể được phân biệt bởi nhãn **replica**.

Nếu remote backend chưa dedup đúng, các recorded samples có thể bị lưu hai lần; nếu backend có HA dedup, cần hiểu điều kiện chọn replica và quy tắc giá thành. **Không dùng sum without(replica)** như một phép dedup: đó là phép cộng dữ liệu và có thể double-count.

### 10.4. Trùng tên hoặc labelset output

Hai rule khác nhau cùng đặt:

~~~yaml
record: service:http_requests:rate5m
~~~

và cùng tạo **labelset giống nhau tại cùng timestamp** có thể gây duplicate-sample hoặc xung đột ingestion. Dù rule files hợp lệ về cú pháp, tên trùng và nhãn trùng có thể tạo lỗi vận hành hoặc dữ liệu khó giải thích.

Trong quy trình review, cần kiểm tra toàn bộ **recording rule names + output labels + rule groups** liên quan trong hệ thống vận hành, không chỉ xem mỗi expression độc lập.

### 10.5. Recording rule không làm giảm raw ingestion

Nếu bài toán gốc là TSDB quá tải vì Counter có **user_id** hoặc raw URL, một rule tổng hợp theo service **không hề giảm** số series raw đã scrape. Nó thêm một tập series mới lên trên.

Phải sửa cardinality từ ứng dụng/exporter/discovery hoặc áp dụng metric relabeling trước ingest có kiểm soát nếu dữ liệu đó thực sự không cần. **Không nên dùng recording rule làm giải pháp che nhãn vô hạn ở nguồn**.

### 10.6. Native histogram có chi phí khác float sample

Một native histogram sample có cấu trúc bucket phức tạp hơn một float sample. Không áp dụng mù quáng định mức **1–2 byte/sample** cho mọi Histogram sample.

Nếu recording rule:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

xuất **native histogram samples**, số series đầu ra có thể ít nhưng dung lượng mỗi sample và chi phí xử lý schema/buckets khác float. Ngược lại, classic histogram có nhiều float series **_bucket** theo le, dễ nhân cardinality khi giữ le.

Phải xem version backend, khả năng xử lý native histogram, tính tương thích bucket layouts và đo byte thực tế thay vì chỉ dựa trên số series.

## 11. Các giải pháp thay thế trước khi materialize

### 11.1. Tối ưu selectors và grouping của query gốc

Một query quá rộng:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

có thể đọc mọi tenants/clusters. Nếu chỉ cần checkout production:

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

việc lọc đúng nguồn có thể giảm input series và latency mà **không thêm series lưu trữ nào**. Kiểm tra các matcher, regex, nhãn và time range trước khi quyết định precompute.

### 11.2. Điều chỉnh dashboard refresh và step

Nếu panel tổng hợp 30 ngày chỉ để báo cáo xu hướng, refresh mỗi 10 giây có thể không hợp lý. Tăng refresh interval, tăng query step phù hợp hoặc giảm số panel trùng nhau có thể giảm load.

Dùng Grafana query inspector/datasource metrics để đo số request thực. Một dashboard có 30 panels mỗi panel chạy cùng expression có thể hưởng lợi từ hợp nhất query hoặc caching trước khi cần recording rules mới.

### 11.3. Cache ở query frontend/remote backend

Một backend có query frontend, caching hoặc dedup có thể trả các range query lặp lại nhanh hơn. Chi phí của query direct trên local Prometheus không nhất thiết đại diện cho chi phí hiệu dụng khi qua Thanos/Mimir/Cortex hay dịch vụ quản lý khác.

**Điểm quyết định:** chỉ tạo recording rule khi có bằng chứng từ đường query thật mà consumers dùng, không so một benchmark trực tiếp với một đường query cached không cùng điều kiện.

### 11.4. Thay đổi tần suất/level của rule thay vì bỏ hoàn toàn

Nếu một rule 15 giây tạo quá nhiều samples, có thể đánh giá lại yêu cầu latency và tăng interval lên 30 hoặc 60 giây. Nếu rule có quá nhiều labelsets, chọn **by(service,route)** thay vì giữ toàn bộ instance/status labels.

Nhưng không giảm interval quá mạnh để “tiết kiệm disk” khi metric dùng cho alert cần phát hiện lỗi nhanh. Phải đo lại độ trễ/cửa sổ SLO và quy trình vận hành.

### 11.5. Chọn tầng thực thi phù hợp

Trong một hệ thống nhiều Prometheus:

- **Rule local Prometheus:** gần raw data, giảm query fanout nếu các consumers truy cập local; vẫn chạy ở mỗi replica.
- **Rule evaluator tại backend tập trung:** có thể tạo aggregate trên nhiều clusters nếu kiến trúc cho phép, nhưng phải xem latency ingest/HA dedup và chi phí remote query.
- **Federation:** có thể thu những series đã aggregate từ cấp dưới; cần hiểu danh tính nhãn và nguồn dữ liệu.
- **Dashboard query trực tiếp remote backend:** linh hoạt nhưng có thể tốn query cost lặp lại.

Không có quy tắc bắt buộc mọi recording rule phải chạy ở local hay remote. Chọn tầng theo quyền sở hữu dữ liệu, SLO, chi phí, retention, dedup và tính nhất quán labels.

### 11.6. Remote-write filtering cần thận trọng

Trong môi trường đã được review, có thể cấu hình **write_relabel_configs** để không gửi một số recording metrics lên remote backend:

~~~yaml
remote_write:
  - url: "https://metrics.example.invalid/api/v1/write"
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "service_route:http_requests:rate5m|service_route:http_5xx_requests:rate5m"
        action: drop
~~~

**Đây chỉ là ví dụ cấu hình**, không phải thao tác đã được thực hiện. Nó minh họa cách lọc **hai recorded metric names** khỏi luồng remote write khi các consumers tại remote backend **không cần** chúng. Nếu Grafana/alert ở remote cần metric này, việc drop sẽ làm chúng mất dữ liệu.

Write relabeling diễn ra **trước khi gửi tới remote endpoint** và sau khi external labels được áp dụng; nó **không xóa các series đã được lưu local**, không retroactively xóa dữ liệu remote đã gửi. Phải test trên canary và xác minh nhu cầu consumers trước khi sử dụng.

## 12. Đo lường rule cost bằng self-metrics và A/B benchmark

### 12.1. Thu thập baseline trước khi bật rule

Trong ít nhất một khoảng đủ đại diện cho giờ cao điểm và thấp điểm, ghi:

- Số raw series được selector và expression xử lý.
- Query latency p50/p95/p99 trên đường datasource thật.
- Số queries/day, refresh rates, step và time ranges.
- CPU/RAM/IO áp lực của Prometheus/query frontend.
- Active head series và tốc độ samples appended.
- Dung lượng blocks, WAL/head và remote write backlog.
- Tình trạng slow queries, timeout và missed alert evaluations.

Nếu không có baseline, khó khẳng định rule mới giúp hay gây hại. Ví dụ CPU giảm lúc traffic thấp hơn không chứng minh recording rule là nguyên nhân.

### 12.2. Những self-metrics hữu ích

Các phiên bản Prometheus phổ biến có những metrics như:

~~~promql
prometheus_tsdb_head_series
~~~

để nhìn số series trong head; và:

~~~promql
sum(
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

để ước lượng tốc độ samples appended/giây. Metric này có thể có nhãn **type** hoặc các nhãn khác tùy version; dùng **sum** khi chỉ cần tổng mọi sample types.

Với rule groups:

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

~~~promql
prometheus_rule_group_interval_seconds
~~~

~~~promql
increase(prometheus_rule_group_iterations_missed_total[1h])
~~~

~~~promql
increase(prometheus_rule_evaluation_failures_total[1h])
~~~

Ý nghĩa:

- **last_duration_seconds**: thời gian group vừa đánh giá, theo labels của group.
- **interval_seconds**: cadence group được cấu hình.
- **iterations_missed_total**: những iterations bị bỏ vì một evaluation kéo dài.
- **evaluation_failures_total**: số lần đánh giá rule thất bại được ghi nhận.

Tên metric có thể được bổ sung/thay đổi giữa phiên bản Prometheus và chế độ rule evaluator; xác minh bằng selector và endpoint **/metrics** thực tế thay vì khẳng định mọi backend đều có chính xác những tên này.

### 12.3. Theo dõi duration/interval

Khi hai metrics có bộ nhãn group tương thích, một phép so sánh có thể dùng:

~~~promql
(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
) > 0.8
~~~

Giá trị 0,8 là **ngưỡng cảnh báo sớm minh họa**: nếu một group mất gần hết interval để đánh giá, nguy cơ missed iterations tăng. Tuy nhiên không phải group nào cũng có cùng mức tải, và timing có thể biến động; cần theo dõi nhiều evaluation cycles và cân nhắc jitter/concurrency.

Nếu group evaluation vượt interval, Prometheus có thể bỏ các evaluation kế tiếp cho tới khi lần chạy hiện tại kết thúc hoặc timeout. Điều này tạo **khoảng trống trong recorded series** và ghi tăng **prometheus_rule_group_iterations_missed_total**.

### 12.4. Kiểm tra trực tiếp output cardinality

Sau khi bật rule, đếm số output series hiện tại:

~~~promql
count(service_route:http_requests:rate5m)
~~~

Và theo service:

~~~promql
count by (service) (
  service_route:http_requests:rate5m
)
~~~

So với phép đếm dự đoán trước khi bật:

~~~promql
count(
  sum by (cluster, environment, service, route) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

Cần dùng **cùng selector, thời điểm đánh giá và dữ liệu có mặt** khi so sánh, vì output nhóm vắng có thể do scrape failures hoặc rule chưa đánh giá. Count tại một timestamp không đủ để kết luận không có churn lịch sử.

### 12.5. Kiểm tra thông tin rule qua API

Prometheus có HTTP API để liệt kê rules. Ví dụ với môi trường lab:

~~~bash
curl -sS "http://localhost:9090/api/v1/rules?type=record"
~~~

Các thông tin như trạng thái rule, lần evaluation, nhóm và biểu thức giúp xác định rule có được nạp hay không. Đừng chỉ dựa vào việc tên metric recorded có data để khẳng định rule hiện tại khỏe: một số samples lịch sử có thể còn trong lookback hoặc retention sau lỗi.

### 12.6. Thiết lập phép đo A/B đúng cách

Thực hiện trên **lab/canary hoặc trong môi trường có quyền**:

1. Chạy biểu thức raw nguyên gốc trên một tập timestamps và time ranges đã chọn.
2. Đo query latency và, nếu có công cụ, CPU/query, peak memory, samples touched.
3. Bật recording rule với grouping và interval dự kiến.
4. Đợi có đủ samples recorded cho cửa sổ so sánh; không dùng các mốc trước khi rule được tạo.
5. Chạy selector recorded trên cùng datasource và cùng time range/step phù hợp.
6. So giá trị và output labels, xem sai lệch do evaluation cadence/lookback.
7. Đo chi phí rule evaluation và samples appended/disk/remote_write tăng.
8. Lặp lại trong giờ cao điểm, trạng thái cache khác nhau và khi nhiều clients truy vấn đồng thời.
9. Tính CPU hòa vốn và đối chiếu storage/alert latency cùng một bảng.
10. Rollback trên canary nếu rule gây missed evaluations hoặc mất SLO coverage.

**Không đồng nhất latency giảm với CPU tiết kiệm**. Một query có thể nhanh hơn nhờ concurrency hoặc cache trong khi tổng CPU/work của hệ thống không giảm. Khi dùng chi phí tiền, đo theo số billed units thật của backend.

## 13. Triển khai an toàn: từ rule file đến kiểm thử và rollback

### 13.1. Không tạo rule trước khi thống nhất contract

Trước khi triển khai, mô tả ngắn gọn:

~~~text
Nguồn: http_requests_total
Counter reset: có, dùng rate trước sum
Selector: job=checkout, environment=production
Cửa sổ rate: 5m
Grouping: cluster, environment, service, route
Evaluation interval: 1m
Output cardinality dự kiến: khoảng 40–80 series
Consumers: panel traffic, error ratio, một số alerts
Data retention: theo cấu hình TSDB/remote backend
SLO độ mới: chấp nhận recorded values tối đa khoảng một kỳ rule
~~~

Giá trị chỉ minh họa. Với môi trường thật, hãy lấy số từ inventory/datasource và thống nhất các ngưỡng chấp nhận được.

### 13.2. Kiểm tra rule YAML và PromQL syntax

Sau khi học viên tạo file rules **trong môi trường riêng**, dùng:

~~~bash
promtool check rules /etc/prometheus/rules/checkout.rules.yml
~~~

Lệnh kiểm tra cú pháp/cấu trúc rule files. **PASS không có nghĩa chi phí hợp lý, nhãn đúng, ratio thống kê chính xác hay remote write an toàn**.

Trong một deployment Prometheus được cấp quyền, file rules phải được tham chiếu từ **rule_files** và cấu hình mới phải được nạp theo phương thức reload hỗ trợ. Việc nạp rules chỉ nên tiến hành sau khi review và kiểm thử; không thay đổi config production ngoài quy trình triển khai.

### 13.3. Unit test rule với dữ liệu Counter có tốc độ biết trước

Đây là **hai mẫu YAML độc lập** để học viên sử dụng trong một lab. Rule giả định tên file **checkout.rules.yml**:

~~~yaml
groups:
  - name: checkout-test
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

Unit test giả định đặt trong một tệp riêng của lab, ví dụ **checkout.test.yml**:

~~~yaml
rule_files:
  - checkout.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{job="checkout",service="checkout",instance="a"}'
        values: '0+60x10'
      - series: 'http_requests_total{job="checkout",service="checkout",instance="b"}'
        values: '0+120x10'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 3
~~~

Diễn giải: series A tăng **60 requests/phút ≈ 1 request/giây**; B tăng **120 requests/phút ≈ 2 requests/giây**. Tổng tốc độ kỳ vọng **3 requests/giây** khi đã đủ mẫu cho cửa sổ [5m].

Lệnh thử trên môi trường lab:

~~~bash
promtool test rules checkout.test.yml
~~~

Bài học này **không thực thi lệnh** và **không tạo các file YAML thử nghiệm trong repository được giao**. Trên môi trường thật, cần thêm tests cho Counter reset, dữ liệu vắng, labels mới và ratio có mẫu số 0.

### 13.4. Canary và tiêu chí triển khai

Trên một Prometheus canary hoặc môi trường staging được cấp quyền:

1. Xác minh raw metrics có đủ labels cần dùng.
2. Chạy trực tiếp expression gốc để đếm output groups.
3. Cài rule với interval dự kiến, kiểm tra status bằng Prometheus UI/API.
4. Quan sát rule duration, failures và missed iterations.
5. So kết quả recorded với raw tại các mốc đánh giá tương thích.
6. Quan sát delta head series, sample append rate và remote write.
7. Xác minh Grafana/alerts không mất series do ghi nhãn sai.
8. Kiểm tra khả năng rollback trước khi tăng phạm vi deployment.

Không bật một rule mới trên toàn bộ HA replicas cùng lúc rồi dùng spike disk tổng để kết luận nó có chi phí bao nhiêu; cần baseline, nhận dạng nơi tạo rule và phạm vi rollout.

### 13.5. Theo dõi những tín hiệu thất bại

Sau deploy, cần kiểm tra ít nhất:

~~~promql
increase(prometheus_rule_evaluation_failures_total[1h])
~~~

~~~promql
increase(prometheus_rule_group_iterations_missed_total[1h])
~~~

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Nếu một group liên tục mất nhịp, có thể:

- Query nguồn quá nặng và rule group kéo dài hơn interval.
- Rule group chứa nhiều rules chạy nối tiếp; chia group theo mục tiêu có thể giảm tắc nghẽn nhưng cần xem dependency.
- TSDB/remote backend bị áp lực IO/RAM.
- Biểu thức tạo output series nhiều hơn dự đoán hoặc có lỗi matching.
- Query nguồn không có đủ samples vì scrape/remote ingest delay.

Sửa nhóm nguyên nhân, không chỉ tăng ngưỡng alert giám sát rule.

### 13.6. Rollback không xóa dữ liệu lịch sử ngay lập tức

Khi bỏ recording rule hoặc đổi tên metric, những series cũ vẫn có thể tồn tại trong TSDB cho tới khi hết retention và được dọn theo lifecycle. Các query instant có thể còn thấy sample cũ trong khoảng lookback/staleness tùy thời điểm, phiên bản và tình huống.

Rollback nên gồm:

- Hoàn nguyên rule config và reload an toàn.
- Đưa dashboard/alerts về query raw hoặc metric vẫn hợp lệ.
- Kiểm tra rule khác có phụ thuộc recorded metric vừa gỡ không.
- Quan sát series cũ sau khi ngừng ghi để xác nhận không còn samples mới.
- Không xóa blocks/WAL thủ công chỉ để “giải phóng ngay” vài MB của recording rule, vì có thể gây mất dữ liệu thật hoặc làm hỏng TSDB.

## 14. Runbook: recording rule gây tốn tài nguyên hoặc dữ liệu sai

### 14.1. Bảng triệu chứng và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Hành động kiểm chứng |
|---|---|---|
| Disk tăng sau khi bật rule | Nhiều output series, interval quá ngắn, WAL/index/remote | Tính samples/day, đo head/blocks/WAL |
| CPU vẫn cao dù dashboard đã chuyển recorded metric | Rule evaluation nặng, raw queries khác vẫn chạy | Đo rule duration và traffic query thực |
| Recorded metric không có series | Rule chưa nạp, expression empty, lần eval lỗi | Rules API, expression trực tiếp, self-metrics |
| Rule chỉ có một phần series rồi biến mất | Vượt group limit hoặc query lỗi | Xem rule evaluation error/limit |
| Grafana trả kết quả thấp hơn raw | Rule chưa đủ lịch sử, lag, grouping khác | So timestamps, window, labelsets |
| Alert chậm hơn trước | Evaluation cadence, query_offset, for, freshness | Dựng timeline scrape→rule→alert |
| Recorded values bị nhân đôi ở remote | HA dedup chưa đúng hoặc hai tầng cùng ghi | Kiểm tra replicas và nguồn remote |
| Một route biến mất | Counter không có samples, rate thiếu hai điểm, numerator vắng | Run raw selector, count_over_time |
| Số output series tăng sau rollout | Rule giữ version/pod/deployment labels | Xem schema labels và grouping |
| Query đổi [5m] sang [1h] không giống recorded | Rule chỉ materialize window 5m | Tạo query/raw phù hợp, không rate lại gauge |
| Ratio trung bình sai | Avg của per-instance ratios | Tổng numerator và denominator rồi chia |
| Head series tăng nhưng disk block chưa tăng ngay | Samples mới nằm ở head/WAL | Theo dõi theo chu kỳ compaction |
| Remote storage chi phí tăng | Recorded samples được gửi qua remote_write | Xem write relabel, billed ingest và retention |
| Rule bị ngắt nhịp | Evaluation > interval | Kiểm tra missed iterations và group duration |

### 14.2. Bước 1 — tìm ai đang đọc expression

Nếu rule materialize một query rất hiếm được sử dụng, chỉ riêng việc output nhỏ chưa chứng minh nó đáng giữ. Kiểm tra Grafana dashboards, alerting rules, query logs/metrics của backend và lịch refresh. Phân biệt **panel requests** với **số evaluation steps** và với **cache hits**.

Nếu nhiều consumers dùng cùng metric recorded nhưng thực tế grouping/window của họ khác nhau, có thể họ đang sử dụng kết quả không đúng yêu cầu. Lợi ích hiệu năng không bù được mất chính xác.

### 14.3. Bước 2 — đo series output thay vì đoán

~~~promql
count(service_route:http_requests:rate5m)
~~~

~~~promql
count by (service) (
  service_route:http_requests:rate5m
)
~~~

Nếu rule giữ labels gần tương đương raw metrics, có thể cần giảm dimensions. Nhưng trước khi đổi, hỏi consumers có thực sự cần route/status/instance hay không và labels nào bắt buộc để cách ly environment/cluster.

Nếu cardinality tăng do release label mới, **without(instance)** có thể vẫn giữ nhãn đó. Kiểm tra schema trước/sau rollout.

### 14.4. Bước 3 — đo storage và WAL sau nhiều chu kỳ

Chỉ so dung lượng trước và ngay sau khi thêm rule có thể gây hiểu lầm: samples chưa chuyển hoàn toàn từ head/WAL sang blocks, compaction có thể tăng disk tạm thời.

Cần đo:

- Tốc độ ingest samples tổng và theo các sources nếu có instrumentation.
- Head active series và churn series.
- Disk blocks, WAL và head m-mapped chunks.
- Remote write queue/pending và backend ingestion.
- Dung lượng sau một số chu kỳ compaction/retention hợp lý.

Đừng dùng **1–2 byte/sample** để suy ra chính xác dung lượng WAL hoặc toàn bộ TSDB.

### 14.5. Bước 4 — xem evaluation failures và missed intervals

Nếu group evaluation mất lâu hơn interval, Prometheus có thể bỏ lượt tiếp theo. Không nên giải quyết bằng cách **giảm interval để “có thêm samples”**: điều này thường tăng áp lực và có thể tạo thêm missed iterations.

Thử giảm expression cost, nhóm labels ít hơn hoặc tăng interval nếu độ mới dữ liệu cho phép. Nếu group có nhiều rules độc lập, cân nhắc chia nhóm và đo lại; nếu rules phụ thuộc thứ tự, phải bảo toàn quan hệ phụ thuộc.

### 14.6. Bước 5 — so ý nghĩa dữ liệu recorded với raw

Query raw:

~~~promql
sum by (service, route) (
  rate(http_requests_total{
    job="checkout", environment="production"
  }[5m])
)
~~~

Query recorded:

~~~promql
service_route:http_requests:rate5m{environment="production"}
~~~

So các groups và values ở những timestamps có rule evaluation. Nếu recorded value chậm một nhịp, kiểm tra interval và query_offset. Nếu recorded thiếu cluster, có thể input metric không có label cluster hoặc grouping đã loại nó.

Không áp dụng một **rate() mới lên recording metric đã là rate**, và không tự dùng **or vector(0)** để che mọi trường hợp missing.

### 14.7. Bước 6 — kết luận bằng chi phí và tính đúng

Một thay đổi đạt yêu cầu khi:

1. Raw expression và recorded metric đo **cùng đại lượng** trong phạm vi đã định.
2. Grouping labels đúng, không cộng lẫn tenants/clusters.
3. Chi phí query của consumers giảm rõ hoặc độ ổn định tăng.
4. Rule evaluation, ingest, WAL, storage và remote backend nằm trong ngân sách.
5. Không có failures/missed iterations đáng kể.
6. Độ trễ dữ liệu phù hợp nhu cầu dashboard/alerts.
7. Có kế hoạch rollback và đủ raw data cho điều tra.

## 15. Bài tập định lượng và tình huống có đáp án

### 15.1. Bài 1 — số samples của 500 series, interval 60s

**Đề:** rule tạo 500 series liên tục, mỗi 60 giây đánh giá, retention 30 ngày. Tính samples/ngày và samples/30 ngày.

**Đáp án:**

~~~text
86400/60 = 1440 evaluations/ngày
500 × 1440 = 720.000 samples/ngày
720.000 × 30 = 21.600.000 samples/30 ngày
~~~

Nếu dùng mức sơ bộ 1–2 byte/sample, compressed sample data khoảng **21,6–43,2 MB** (hệ 10), **chưa bao gồm index/WAL/head/compaction và remote**.

### 15.2. Bài 2 — tác động giảm interval từ 60s xuống 15s

**Đề:** vẫn 500 output series, đổi interval thành 15 giây. Chi phí samples tăng bao nhiêu?

**Đáp án:**

~~~text
86400/15 = 5760 evaluations/ngày
500 × 5760 = 2.880.000 samples/ngày
Tỷ lệ tăng = 2.880.000 / 720.000 = 4 lần
~~~

Nếu biểu thức nặng tương đương ở mỗi evaluation, CPU rule evaluation cũng có thể tăng gần **4 lần**, nhưng không có cam kết tỉ lệ chính xác vì cache/concurrency và khối lượng samples thay đổi.

### 15.3. Bài 3 — một rule ghi gần toàn bộ raw cardinality

**Đề:** raw Counter có tối đa 100 instances × 40 routes × 3 methods × 5 status classes. Một rule giữ tất cả dimensions và chạy 30s. Tính số series/samples ngày tối đa trong mô hình dense.

**Đáp án:**

~~~text
100 × 40 × 3 × 5 = 60.000 output series
86400/30 = 2.880 evaluations/ngày
60.000 × 2.880 = 172.800.000 samples/ngày
~~~

Với 30 ngày: **5,184 tỷ samples**. Rule này có thể làm query rate từng series nhanh hơn nhưng tạo lượng ingest recorded rất lớn; cần bằng chứng rõ ràng mới nên triển khai.

### 15.4. Bài 4 — so cấp độ service-route với cấp độ đầy đủ

**Đề:** từ bộ dữ liệu trên, nếu chỉ cần route-level throughput cho một service với 40 routes, rule giữ **service,route**. So samples/ngày ở 30s với rule giữ toàn bộ dimensions.

**Đáp án:**

~~~text
Service-route: 40 × 2880 = 115.200 samples/ngày
Full grouping: 60.000 × 2880 = 172.800.000 samples/ngày

Tỷ số = 172.800.000 / 115.200 = 1.500 lần
~~~

Kết quả giả định mọi routes và tổ hợp raw đều có mặt; số thực phải đo bằng count output groups.

### 15.5. Bài 5 — hòa vốn CPU

**Đề:** một rule chạy 60s, mỗi evaluation tốn 0,25 CPU-s. Một lượt query direct tốn 0,35 CPU-s; query recorded tốn 0,03 CPU-s. Hỏi cần ít nhất bao nhiêu queries/ngày để hòa vốn **CPU**?

**Đáp án:**

~~~text
Rule evaluations/ngày = 1.440
Rule CPU cost = 1.440 × 0,25 = 360 CPU-s

CPU saved/query = 0,35 - 0,03 = 0,32 CPU-s
Break-even Q = 360 / 0,32 = 1.125 queries/ngày
~~~

Nếu Q=1.125, mô hình hòa vốn CPU **trước storage và remote write**. Muốn có lợi tổng thể phải tính thêm những chi phí đó. Các CPU số trên chỉ là giả định bài tập.

### 15.6. Bài 6 — cùng rule nhưng lưu remote

**Đề:** 500 series, interval 60s, backend remote thu phí theo số samples ingest. Hỏi số samples mới có thể được gửi mỗi ngày nếu không có write relabeling và toàn bộ rules được remote write?

**Đáp án:** khoảng **720.000 samples/ngày cho một Prometheus**, theo số output series lý tưởng. Nếu có hai HA replicas và backend tính cả hai bản mà không dedup, lượng samples trước dedup có thể gần gấp đôi; con số billed thực phụ thuộc cơ chế backend.

Không tự nhân tiền khi chưa biết chính sách tính phí và dedup.

### 15.7. Bài 7 — SLO cần đủ nhãn

**Đề:** một hệ thống có hai clusters đều có service="checkout". Tạo:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

có phải lựa chọn tốt nhất để tối thiểu series không?

**Đáp án:** Không, nếu clusters phải được báo cáo và alert riêng. Query đang **cộng hai nguồn** vì đã bỏ cluster khỏi khóa nhóm. Có thể dùng:

~~~promql
sum by (cluster, environment, service) (
  rate(http_requests_total[5m])
)
~~~

nhưng phải xác minh raw metrics **thực sự có nhãn cluster/environment**. Số series tăng nhẹ có chủ đích để giữ tính đúng ngữ nghĩa.

### 15.8. Bài 8 — average của ratios

**Đề:** A có 1 lỗi/1.000 requests (0,1%), B có 5 lỗi/10 requests (50%). Có thể ghi một rule **avg(instance_error_ratio)** làm tỷ lệ lỗi cả service không?

**Đáp án:** Không. Trung bình hai tỷ lệ là 25,05%, trong khi tỷ lệ lỗi thật toàn requests là **(1+5)/(1000+10) ≈ 0,594%**. Nên ghi tốc độ numerator và denominator riêng rồi chia sau khi tổng hợp; không materialize một ratio thống kê sai chỉ vì nó rẻ hơn.

### 15.9. Bài 9 — quyền truy vấn lịch sử sau khi thêm rule

**Đề:** raw Counter giữ 30 ngày; rule mới triển khai 2 giờ trước. Panel ghi metric recorded cho 30 ngày có thể đọc lại chính xác những ngày trước khi rule được tạo không?

**Đáp án:** **Không tự động**. Rule mới chỉ có samples từ những lần evaluation sau khi bật. Muốn lịch sử cần query raw hoặc kế hoạch backfill chuyên biệt có kiểm thử. Không zero-fill toàn bộ giai đoạn trước rồi coi là không có traffic.

### 15.10. Bài 10 — limit thấp hơn cardinality output

**Đề:** một rule có **limit: 100** nhưng expression trả 150 series. Prometheus có lưu 100 series đầu tiên không?

**Đáp án:** Không. Theo tài liệu, rule evaluation bị đánh dấu lỗi, các series output của lần đánh giá đó bị bỏ. **limit không phải topk(100)**. Nếu thật sự chỉ cần top N, phải thiết kế một biểu thức topk với ý nghĩa rõ ràng, chấp nhận sự thay đổi thành viên top N và hệ quả churn.

### 15.11. Bài 11 — chọn giải pháp khi rất ít dashboards đọc

**Đề:** rule mất 360 CPU-s/ngày để chạy; mỗi lượt query chuyển sang recorded tiết kiệm 0,32 CPU-s. Tổ chức chỉ có 100 queries/ngày. Có nên triển khai rule để tiết kiệm CPU không?

**Đáp án:**

~~~text
Savings = 100 × 0,32 = 32 CPU-s/ngày
Cost = 360 CPU-s/ngày
Net = 32 - 360 = -328 CPU-s/ngày
~~~

Về CPU, rule **không có lợi** trong mô hình. Hãy tối ưu query trực tiếp, refresh cadence hoặc caching. Có thể vẫn dùng vì độ tin cậy của alert quan trọng, nhưng phải nói rõ đây là **ưu tiên vận hành**, không phải hòa vốn CPU.

### 15.12. Bài 12 — sai lệch do evaluation interval

**Đề:** raw scrape mỗi 15s, rule ghi mỗi 60s, Grafana vẽ với step 15s. Có thể đọc recorded metric như một phép tính rate mới mỗi 15s không?

**Đáp án:** Không. Rule chỉ ghi một sample mỗi 60s cho mỗi output group. Grafana có thể vẽ các mốc trung gian dựa vào sample gần nhất trong lookback, nhưng không tạo lại biến động sub-minute từ Counter raw. Nếu cần độ chi tiết này, phải query raw hoặc thiết kế interval khác với chi phí cao hơn.

### 15.13. Bài 13 — diễn giải cảnh báo missed evaluation

**Đề:** sau khi thêm rule, **prometheus_rule_group_iterations_missed_total** tăng, và group duration thường cao hơn interval. Nên giảm interval để có nhiều điểm data hơn không?

**Đáp án:** Không. Giảm interval làm lịch chạy dày hơn và có thể khiến missed iterations nghiêm trọng hơn. Điều tra query cost, số series, group dependencies, resource saturation. Có thể tăng interval sau khi xác minh SLO độ mới, giảm output dimensions, tối ưu expression hoặc chia các nhóm độc lập.

### 15.14. Bài 14 — tính ngân sách cho nhiều rules

**Đề:** 12 rules độc lập, mỗi rule có 2.000 output series, cùng interval 30s. Tính output active series và samples/ngày trong mô hình liên tục.

**Đáp án:**

~~~text
Series = 12 × 2.000 = 24.000
Evaluations/day = 86.400/30 = 2.880
Samples/day = 24.000 × 2.880 = 69.120.000
~~~

Lưu ý nếu hai rules vô tình ghi vào cùng metric name+labelsets, còn có nguy cơ collision; con số 24.000 series giả định chúng có **danh tính series khác nhau**.

### 15.15. Tiêu chí hoàn thành bài tập

Người học có thể tính samples/retention, nhận ra grouping làm output nổ cardinality, áp dụng công thức hòa vốn CPU kèm giới hạn của nó, nhận biết chi phí remote/HA, chọn cadence theo nhu cầu và giải thích vì sao recording rule không tự làm nhẹ TSDB của raw metrics.

## 16. Checklist vận hành, kết luận và nguồn tham khảo

### 16.1. Checklist trước khi thêm một recording rule

- [ ] Biểu thức có thực sự được nhiều consumers dùng lại, hoặc là bottleneck đã đo?
- [ ] Có baseline query count, latency, CPU và cache behavior?
- [ ] Dữ liệu raw có labelsets, type và units đúng?
- [ ] Với Counter đã **rate trước sum** chưa?
- [ ] Cần ghi **numerator/denominator**, ratio, hay cả ba?
- [ ] Đã chọn grouping theo nhu cầu thật, tránh giữ nhãn cardinality cao?
- [ ] Có giữ **cluster/environment/tenant** cần để cách ly dữ liệu?
- [ ] Đã đo số output groups bằng PromQL tại nhiều timestamps?
- [ ] Đã tính samples/ngày và samples/retention theo interval?
- [ ] Ước lượng disk có tính WAL/head/index, compaction và hệ số dự phòng?
- [ ] Remote backend có nhận thêm recorded samples và tính phí/dedup thế nào?
- [ ] Đã tính break-even CPU hoặc lập bảng đa tiêu chí với storage/operations?
- [ ] Độ trễ rule evaluation có đáp ứng alert/SLO freshness?
- [ ] Nếu nguồn đến muộn, query_offset có được thiết kế có chủ đích?
- [ ] Có kiểm tra giới hạn **limit** và failures thay vì kỳ vọng truncate output?
- [ ] Đã kiểm tra naming convention, collision và output labels?
- [ ] Có unit test, promtool check, canary, rollback?
- [ ] Đã bật self-metrics cho rule duration, missed iterations, failures và TSDB growth?
- [ ] Raw dữ liệu còn được giữ đủ cho debugging và những truy vấn ad hoc không?
- [ ] Không coi recorded metric mới tự có lịch sử trước khi tạo rule?

### 16.2. Kết luận cần ghi nhớ

- **Recording rule đổi CPU query lặp lại thành CPU evaluation định kỳ + chi phí ghi thêm series.**
- Rule **không thay thế hoặc tự xóa raw metrics**; TSDB vẫn lưu Counter/Gauge gốc và thêm series output.
- Số series mới được quyết định bởi **metric name + labelsets output**, nên **by/without** ảnh hưởng trực tiếp cardinality và tính đúng nghiệp vụ.
- Ước lượng samples đơn giản nhất là **N series × 86.400/interval**, rồi nhân retention. Số byte thực cần đo vì WAL/head/index và remote write khác compressed chunks.
- **1–2 byte/sample** là hướng dẫn ước lượng dữ liệu mẫu nén của Prometheus, không phải cam kết toàn bộ disk, đặc biệt với native histograms.
- Rule chạy **ngay cả khi không ai xem dashboard**; lợi ích tăng khi biểu thức đắt được đọc thường xuyên và nhiều consumers dùng chung.
- Break-even CPU chỉ là **một phần** quyết định, không đồng nhất với tiền, độ trễ hay độ tin cậy.
- Interval thấp làm samples và evaluation dày hơn, nhưng rule interval quá thưa làm mất độ phân giải và tăng freshness lag.
- **limit** bảo vệ bằng cách gây evaluation error khi output quá lớn, **không phải** giới hạn giữ N series đầu.
- Recording rule mới **không tự có dữ liệu lịch sử** trước khi triển khai; không dùng increase trên recorded rate như Counter.
- Muốn giữ hệ thống ổn định, cần **đo trước/sau**, kiểm soát HA dedup, query cost, TSDB growth và luôn có đường rollback.

### 16.3. Nguồn chính thức để kiểm tra và học thêm

1. [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cú pháp record, interval, limit, query_offset, missed iterations, promtool check rules và cách nạp rule files.
2. [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): tên level:metric:operations, tổng hợp tử/mẫu trước khi chia và chiến lược nhãn.
3. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB head/WAL/chunks/index, compaction, retention, ước lượng 1–2 byte/sample và backfill.
4. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate/increase, Counter resets, native histogram behavior.
5. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation by/without, vector matching, toán tử và xử lý histogram samples.
6. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, subqueries và evaluation timestamps.
7. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): global evaluation_interval, rule_files, remote_write và write_relabel_configs.
8. [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm tra rule files và unit testing với promtool test rules.
9. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query, query_range, rules API, result labels và errors.
10. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): danh tính series và labels.
11. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): đơn vị, tên metrics và tránh nhãn không giới hạn.
12. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): ảnh hưởng expr/for và labels khi alert đọc recording metrics.
13. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): các phép tổng hợp đúng cho latency, bucket cardinality và quantile.
14. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): query editor, dashboard, interpolation variables và cách hiển thị PromQL.

**Phạm vi bài học:** tập trung vào **chi phí series lưu trữ do recording rules bổ sung và sự đánh đổi với chi phí truy vấn**, sử dụng các trường hợp về grouping, interval, TSDB/remote write, dashboard và alert để minh họa. Những số liệu benchmark trong bài đều được ghi rõ là **giả định**; kết luận triển khai phải dựa trên số liệu thực tế của Prometheus và backend đang vận hành, không chỉ trên công thức dự tính.
