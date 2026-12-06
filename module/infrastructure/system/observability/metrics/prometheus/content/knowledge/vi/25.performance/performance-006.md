# Chi phí truy vấn cửa sổ dài, matcher rộng và subquery lồng nhau

Một dashboard Prometheus chạy ổn ở khoảng **15 phút** nhưng bắt đầu timeout khi chuyển sang **30 ngày**. Cùng lúc, một kỹ sư chạy biểu thức có selector **{job=~".+"}**, một nhóm khác thử **subquery lồng nhau** để lấy p95 của rate, và một alerting rule bắt đầu bỏ nhịp. Cả ba vấn đề có thể cùng làm query engine phải xét nhiều **time series, samples, evaluation steps** hơn dự kiến, dù kết quả cuối chỉ trả một con số.

Bài thuộc chương **Hiệu năng** trong module **OBSERVABILITY_METRICS_PROMETHEUS**: vận hành Prometheus từ mô hình scrape/discovery/relabeling, thiết kế labels, PromQL, recording/alerting rules, TSDB tới Grafana và xử lý cardinality. Trọng tâm ở đây là **chi phí truy vấn cửa sổ dài, bộ lọc nhãn rộng và subquery lồng nhau** — cách ước lượng, đo bằng dữ liệu thực và tối ưu **mà không đổi ngữ nghĩa của chỉ số**.

**Mục tiêu học tập**

1. Phân biệt **số series đầu vào**, **số raw samples trong range**, **số evaluation steps**, **số samples ở bộ nhớ đỉnh** và **dung lượng response**.
2. Ước lượng độ lớn công việc của **range selector [5m]**, **[1d]**, **[30d]**, cùng **query_range step=15s/1m**.
3. Hiểu vì sao matcher rộng, phủ định hoặc regex có thể tạo nhiều series dù kết quả cuối chỉ là **sum(...)**.
4. Phân tích subquery **[range:resolution]** và trường hợp subquery lồng nhau; biết đâu là mô hình dự tính thô, đâu là chi phí engine đo thực.
5. Tối ưu bằng cách thu hẹp labels/metric name/time window/step, bỏ subquery không cần thiết, cân nhắc recording rules và query frontend/caching.
6. Sử dụng **/api/v1/query**, **/api/v1/query_range**, query log, query statistics và (nếu phiên bản bật) query-cost estimation một cách an toàn.
7. Lập runbook, giám sát query/rule failures, quản lý timeout, concurrency và sample limits.
8. Giải bài tập tính toán chi phí và chọn giải pháp không làm thay đổi correctness, SLO, Counter resets hay labels cách ly tenants.

## 1. Mô hình tâm trí: từ selector đến CPU, bộ nhớ và IO

### 1.1. Query engine phải làm những bước gì?

Xét:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

Một lộ trình xử lý ở mức khái niệm:

~~~mermaid
flowchart TD
  A["API / Grafana: PromQL và time/step"] --> B["Parse + type-check + build execution plan"]
  B --> C["Index: xác định series phù hợp metric + label matchers"]
  C --> D["TSDB blocks / head / remote: lấy samples cần thiết"]
  D --> E["rate: tính mỗi Counter series ở các evaluation timestamps"]
  E --> F["sum by(service): gom các kết quả"]
  F --> G["Vector/Matrix trả về HTTP API"]
  G --> H["Grafana transforms + render"]
~~~

Một biểu thức có thể **trả chỉ một series** nhưng vẫn phải đọc hàng trăm nghìn Counter series để cộng. Một dashboard có nhiều panels refresh liên tục còn nhân **số lượt gọi** lên, khiến query engine cạnh tranh CPU/IO với scrape, rule evaluation và các người dùng khác.

### 1.2. Sáu đại lượng không được đánh đồng

| Đại lượng | Ký hiệu | Ví dụ | Tác động chính |
|---|---|---|---|
| Series phù hợp với selector | **S** | 50.000 Counter series | Index expansion, storage reads, RAM |
| Khoảng thời gian trong range selector | **W** | [5m] hoặc [1d] | Số raw samples tiềm năng mỗi series |
| Scrape interval thực | **s** | 15 giây | Mật độ raw samples |
| Số evaluation timestamps của range query | **E** | 721 bước/6h, step=30s | Số lần expression tạo giá trị |
| Độ phân giải bên trong subquery | **r** | [1h:15s] | Số child evaluations, intermediate points |
| Kích thước output | **O** | sum by service → 20 series | Response size, network/render |

**S không đồng nghĩa O**. Với sum trên 50.000 input series, O có thể bằng 1; engine vẫn phải tính các phần tử đầu vào. Ngược lại, muốn xem mọi pod với grouping rất chi tiết có thể khiến O gần bằng S.

### 1.3. Mô hình số samples của một cửa sổ

Giả sử metrics được scrape đều **mỗi s giây**, không missing samples, và query có range **W giây**. Số vị trí sample mỗi series trong một cửa sổ xấp xỉ:

\[
P(W,s)\approx W/s
\]

Số raw sample positions tiềm năng trên **S** series:

\[
N_{\text{window}}\approx S\times W/s
\]

Đây là **ước lượng bậc độ lớn**: biên thời gian của range selector trong PromQL, offset giữa scrape/query, scrape jitter, missed scrapes, native histograms, chunk boundaries và data retention khiến số thực khác đi. Tùy điểm đầu/cuối có thể chênh một sample mỗi series. Đừng dựa vào công thức này để cam kết mức CPU/RAM chính xác.

### 1.4. Một Instant query vẫn có thể rất đắt

~~~promql
sum(rate(http_requests_total{environment="production"}[30d]))
~~~

là **instant-vector expression**, nhưng tại thời điểm đánh giá T, mỗi matched Counter có thể phải cung cấp nhiều samples trong **30 ngày**. “Instant” chỉ nói biểu thức được đánh giá ở **một timestamp**, không có nghĩa engine chỉ đọc một sample.

Một query rộng:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

có thể rẻ hơn [30d] nhưng vẫn nặng nếu matched series S quá lớn. Cần kiểm soát **cả S lẫn W**, không chỉ một tham số.

### 1.5. Query_range thêm một chiều đánh giá

HTTP API:

~~~text
GET /api/v1/query_range
start = 12:00
end   = 18:00
step  = 30s
~~~

sẽ tạo số timestamps lý tưởng:

\[
E=\left\lfloor\frac{end-start}{step}\right\rfloor+1
\]

Với **6 giờ** và **step 30 giây**:

~~~text
E = floor(21600/30)+1 = 721
~~~

Một range query tính biểu thức ở 721 timestamps, không chỉ đánh giá một lần rồi vẽ thêm 720 điểm. Tuy nhiên các window liền kề thường **chồng lặp**, và Prometheus có thể tái sử dụng dữ liệu/khối đã đọc; **không được kết luận IO hay wall time bằng 721 lần Instant query độc lập**.

### 1.6. Phân biệt “logical samples” với storage reads

Với nhiều evaluation steps, một raw sample có thể được sử dụng trong **nhiều cửa sổ rate()**. Ví dụ step=15s, window=5m khiến các cửa sổ liên tiếp chồng nhau gần toàn bộ.

Khái niệm cần phân biệt:

- **Logical sample consumption**: mẫu được tham chiếu trong từng lần đánh giá/cửa sổ; một sample có thể được tính nhiều lần.
- **Samples read by evaluator**: mẫu mới được đọc khi duyệt dữ liệu; các bước sau có thể chỉ cần bổ sung phần mới của cửa sổ.
- **Physical TSDB IO**: thực sự đọc bytes/chunks từ disk hoặc remote backend; khác samples read vì cache, mmap, compression, chunk decoding.
- **Peak samples in memory**: số sample bị giữ trong bộ nhớ tại đỉnh của engine execution, liên quan các limit/query plan.

Các số này **không thể thay thế nhau**. Query statistics của Prometheus hiện hành phân biệt một số chỉ tiêu trên; chi tiết phụ thuộc feature flags và phiên bản.

### 1.7. Native histogram không có chi phí giống float sample

Classic Histogram có nhiều float series **_bucket{le=...}**, **_sum**, **_count**. Native histogram có thể là một series nhưng mỗi sample chứa buckets và metadata phức tạp hơn float.

Vì vậy **ít series hơn chưa chắc CPU/sample thấp hơn theo tỷ lệ tuyến tính**. Cần đo query stats/peak memory và xem backend có native histogram support hay không. Những công thức S×W/s trong bài chủ yếu dùng để ước lượng thô **float samples**, không phải benchmark histograms.

### 1.8. Kết quả JSON ít phần tử không nói query rẻ

Một response:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {"metric": {}, "value": [1735732800, "1234"]}
    ]
  }
}
~~~

có **một sample output**, nhưng để tạo 1234 requests/s engine có thể đã đọc hàng triệu raw Counter samples. Thêm **limit=1** vào API cũng không làm aggregate chỉ tính 1 input series; nó giới hạn response series, không phải scan budget.

## 2. Cửa sổ dài: chi phí tăng ở đâu?

### 2.1. Ước lượng một Instant rate với nhiều window sizes

Giả sử:

~~~text
S = 50.000 matched Counter series
s = 15s scrape interval
Không missing samples, không schema churn
~~~

Ta có bảng ước tính (mỗi sample vị trí tính là một float sample):

| Range selector | W (giây) | Mẫu/series xấp xỉ | Tổng vị trí mẫu trên 50k series |
|---|---:|---:|---:|
| **[1m]** | 60 | 4 | **200.000** |
| **[5m]** | 300 | 20 | **1.000.000** |
| **[1h]** | 3.600 | 240 | **12 triệu** |
| **[1d]** | 86.400 | 5.760 | **288 triệu** |
| **[7d]** | 604.800 | 40.320 | **2,016 tỷ** |
| **[30d]** | 2.592.000 | 172.800 | **8,64 tỷ** |

Đây là các **vị trí mẫu tiềm năng** trước khi xem retention, uptime, index selectivity, cache, chunks hay tối ưu query engine. **Không phải** dự đoán bộ nhớ phải giữ toàn bộ mẫu cùng lúc, số bytes đọc thật hay CPU seconds.

Ngay cả nếu biểu thức **sum(rate(...))** cuối chỉ trả một scalar-like vector, range [30d] vẫn mô tả một lượng dữ liệu đầu vào rất lớn nếu S=50.000.

### 2.2. [30d] khác nhu cầu “vẽ 30 ngày”

Hai truy vấn phục vụ hai câu hỏi khác nhau:

~~~promql
sum(rate(http_requests_total[30d]))
~~~

tính **tốc độ trung bình 30 ngày tại một T**, có thể rất đắt.

~~~promql
sum(rate(http_requests_total[5m]))
~~~

khi gọi **query_range 30 ngày, step=1h**, tạo chuỗi **tốc độ 5 phút được lấy mẫu mỗi giờ**. Nó không phải một tốc độ trung bình cả 30 ngày, và các cửa sổ 5 phút không phủ kín mọi thời điểm. Nhưng chi phí theo mỗi lần rate có thể thấp hơn [30d], đổi lại engine phải đánh giá nhiều T.

**Không thay hai truy vấn cho nhau** chỉ để giảm CPU; phải xác định doanh nghiệp muốn tốc độ tổng kỳ hay các điểm trend.

### 2.3. Dữ liệu quá khứ có thể nằm ở blocks khác nhau

Prometheus TSDB có dữ liệu trong head/WAL và các blocks đã compact. Truy vấn 5 phút gần hiện tại thường truy cập vùng dữ liệu mới, còn 30 ngày có thể chạm nhiều blocks/index/postings/chunks, tăng công việc lookup, decompression và áp lực IO/cache.

Nếu backend dùng remote read hoặc long-term storage, truy vấn dài có thể tạo **fanout mạng** và tăng latency do object storage/network/replication. Không coi hiệu năng local Prometheus đương nhiên giống Thanos/Mimir hoặc dịch vụ quản lý.

### 2.4. Retention không đảm bảo đủ samples để tính

Một query [30d] với retention chỉ 15 ngày có thể trả một số kết quả dựa trên phần dữ liệu còn tồn tại (nếu các hàm có đủ samples), **không chứng minh đó là số đầy đủ của 30 ngày**. Nếu selector không có samples hợp lệ, kết quả rỗng; nếu metric labels đổi qua các deploy, tập series lịch sử cũng biến động.

Đối với báo cáo tháng/SLO dài hạn, cần bảo đảm nguồn lưu đủ lịch sử, xử lý Counter resets, missing data và thay đổi schema trước khi giảm chi phí query.

### 2.5. Rate và increase trên cửa sổ rất dài

~~~promql
sum by (service) (
  rate(http_requests_total[30d])
)
~~~

trả **rate trung bình/giây** trên một khoảng dài và có thể làm mờ các sự cố ngắn.

~~~promql
sum by (service) (
  increase(http_requests_total[30d])
)
~~~

trả **mức tăng Counter ước lượng** trong 30 ngày (có xử lý reset/extrapolation), nhưng không biến query thành nhẹ hơn một cách thần kỳ; vẫn cần thông tin của các Counter series trong cửa sổ dài.

Prometheus khuyến nghị dùng **rate trước sum** khi xử lý Counter để mỗi series reset được phát hiện riêng:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

Không tính rate của một tổng Counter đã gom nếu cách đó làm mất khả năng nhận biết restart từng instance. **Tối ưu hiệu năng không được làm sai semantics reset**.

### 2.6. Khác biệt giữa tỷ lệ trên toàn kỳ và trung bình của tỷ lệ ngắn

Ví dụ:

~~~text
Giờ A: 10 requests, 2 lỗi -> 20%
Giờ B: 990 requests, 9 lỗi -> 0,91%
~~~

Trung bình hai tỷ lệ:

~~~text
(20% + 0,91%)/2 ≈ 10,45%
~~~

Tỷ lệ lỗi toàn bộ 1.000 requests:

~~~text
(2+9)/(10+990) = 11/1000 = 1,1%
~~~

Không được “tối ưu” query SLO theo tháng bằng cách tính **avg_over_time(error_ratio_recorded[30d])** nếu SLO định nghĩa tổng bad/total requests và traffic các bước không đều. Có thể ghi numerator/denominator Counter rates/increases rồi aggregate đúng theo số observations, hoặc thiết kế recording rules giữ đủ dữ liệu để tính weighted ratio.

### 2.7. Query_range 30 ngày với step rất mịn

Từ **start** đến **end** dài 30 ngày:

| Step | Số evaluation instants xấp xỉ |
|---|---:|
| **15s** | **172.801** |
| **1m** | **43.201** |
| **5m** | **8.641** |
| **1h** | **721** |

Giá trị trên tính cả điểm đầu và cuối nếu chia hết cho bước. Với cùng biểu thức, step=15s tạo số timestamps **240 lần** step=1h (172.801/721 ≈ 239,7). Chi phí không tuyến tính hoàn hảo do cache, overlap, engine planning và tính chất dữ liệu, nhưng sự khác biệt về số điểm **có ý nghĩa lớn** với CPU/network/render.

### 2.8. Không chọn step chỉ để khiến graph đẹp

Step=1h cho panel 30 ngày có thể đủ để xem xu hướng công suất, nhưng không đáp ứng điều tra spike kéo dài 2 phút nếu mỗi giờ chỉ ghi một điểm rate 5 phút. Việc giảm step có đánh đổi giữa **chi phí** và **độ phân giải của vấn đề đang tìm**.

Một quy trình đúng:

1. Nêu mục tiêu: báo cáo dài hạn hay điều tra minute-level incident?
2. Chọn time range đúng.
3. Chọn step lớn nhất vẫn bảo toàn độ phân giải cần quan sát.
4. Chọn rate window hợp lý với scrape interval và mức độ smoothing chấp nhận.
5. Xác minh dữ liệu và quality; sau đó đo stats/cost.

### 2.9. Ưu tiên truy vấn tổng đúng nghĩa thay vì toàn bộ graph

Nếu cần **một số requests trong cả ngày**, một instant query:

~~~promql
sum(increase(http_requests_total{
  service="checkout", environment="production"
}[1d]))
~~~

đúng với yêu cầu “ước lượng số requests trong ngày kết thúc tại T” (giả định Counter đúng và có đủ data). Không cần query_range mỗi 15 giây trong 24 giờ rồi lấy sum các rates ở phía client mà không nhân đúng đơn vị/thời gian.

Nếu cần **số requests cho ngày lịch cố định**, phải dùng **evaluation T ở cuối khoảng ngày theo timezone đã định**, lưu ý biên ngày, offset và dữ liệu trễ; không tự gọi “1d trước now” là ngày hôm qua theo giờ địa phương.

### 2.10. Khi không thể thay cửa sổ dài

Một số công việc như báo cáo 30 ngày, điều tra retention, capacity planning hoặc SLO budget thực sự cần lịch sử dài. Khi đó thay vì làm sai nghĩa:

- Thu hẹp nhãn **job/service/tenant/cluster**.
- Dùng query step và time range phù hợp.
- Dùng backend lưu trữ/tổng hợp lịch sử có khả năng xử lý yêu cầu.
- Cân nhắc recording rules với **tử/mẫu và labels đủ để tái tổng hợp**, có kế hoạch backfill nếu cần.
- Chạy report ở lịch thấp tải có timeout/budget rõ và quan sát chi phí.
- Không sử dụng một truy vấn ad hoc tốn hàng GB bộ nhớ trên shared Prometheus production mà chưa kiểm tra.

## 3. Matcher rộng: ít ký tự PromQL nhưng nhiều series

### 3.1. Các toán tử label matcher

PromQL hỗ trợ:

| Ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|
| **=** | Giá trị đúng bằng | job="checkout" |
| **!=** | Khác giá trị | environment!="staging" |
| **=~** | Regex match toàn bộ chuỗi | job=~"checkout|payments" |
| **!~** | Không match regex | route!~"/health|/ready" |

Regex label matcher của PromQL **được neo toàn chuỗi** (được hiểu như có ^ và $ bao quanh) và dùng biểu thức chính quy hỗ trợ bởi Prometheus/RE2. Muốn “chứa đoạn con”, cần regex phù hợp, ví dụ **service=~".*pay.*"**, nhưng kiểu này có thể rộng hơn dự kiến.

Một regex không luôn chậm hơn equality trong mọi tình huống: engine/index có tối ưu các matcher đơn giản. **Kết quả cardinality thực và query stats** quan trọng hơn một quy tắc “regex luôn xấu”.

### 3.2. Chọn chính xác một metric thường giúp thu hẹp index

Selector có tên metric rõ:

~~~promql
http_requests_total{
  job="checkout",
  environment="production"
}
~~~

thường có tập series nhỏ hơn một selector quá tổng quát:

~~~promql
{__name__=~".+",environment="production"}
~~~

Selector thứ hai có thể chạm **mọi tên metric không rỗng** trong environment production. Nếu một môi trường có metrics từ node exporter, kube-state-metrics, ứng dụng, database và Prometheus self-monitoring, số series matching có thể rất lớn.

**Không dùng selector rộng để lấy metric “mình quan tâm” nếu đã biết tên metric**.

### 3.3. Regex .* có thể làm selector không thu hẹp gì

Ví dụ:

~~~promql
http_requests_total{
  job=~".*"
}
~~~

Regex **.* ** khớp cả chuỗi rỗng; vì vậy matcher có thể chọn cả series **không có nhãn job** (vì giá trị thiếu nhãn được xử lý tương đương empty trong match). Trên thực tế nó không giúp giới hạn job.

~~~promql
http_requests_total{
  environment!="staging"
}
~~~

matcher phủ định cũng khớp các series **thiếu nhãn environment**. Nếu muốn production rõ ràng, chọn:

~~~promql
http_requests_total{
  environment="production"
}
~~~

hoặc regex có đúng tập giá trị đã xác minh.

### 3.4. PromQL không cho selector hoàn toàn “chỉ regex rỗng”

Một selector như:

~~~promql
{job=~".*"}
~~~

không đủ điều kiện nếu các matchers đều có thể khớp chuỗi rỗng và không chỉ định tên metric hoặc matcher hữu hiệu khác. PromQL yêu cầu một vector selector có tên metric hoặc ít nhất một matcher **không khớp empty string**, nhằm tránh truy vấn vô hạn phạm vi theo cú pháp.

Nhưng:

~~~promql
http_requests_total{job=~".*"}
~~~

vẫn hợp lệ do có tên metric; nó có thể chọn rất nhiều series. **“Hợp lệ về cú pháp” không đồng nghĩa “hiệu quả hay đúng phạm vi”.**

### 3.5. Thêm label equality đúng có thể giảm nhiều bậc độ lớn

Giả sử metric **http_requests_total** có:

~~~text
environment: 3 values
cluster:     10 values
service:     200 values
instance:    5000 values tổng
route:       100 values có thể
status:      5 values
~~~

Không phải mọi tổ hợp đều tồn tại. Nếu query chỉ:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

có thể phải đọc toàn bộ series của metric. Nếu chỉ cần checkout production ở một cluster:

~~~promql
sum(rate(http_requests_total{
  environment="production",
  cluster="vn-a",
  service="checkout"
}[5m]))
~~~

tập matching có thể giảm mạnh. Cần đo bằng **count** và thống kê index thực, không lấy tích số lượng labels để cam kết số series chính xác.

### 3.6. Đếm nhanh output của selector trước khi chạy query đắt

Một phương pháp thăm dò nhẹ hơn full rate nhiều ngày (nhưng vẫn cần index/series evaluation):

~~~promql
count(
  http_requests_total{
    environment="production",
    service="checkout"
  }
)
~~~

Và phân nhóm:

~~~promql
count by (job, service) (
  http_requests_total{
    environment="production"
  }
)
~~~

Đây là **số series đang hiện diện tại evaluation time**, không phải toàn bộ series từng xuất hiện trong 30 ngày. Nếu có churn, pod labels đổi hoặc series stale, số series lịch sử có thể cao hơn nhiều. Một count trên selector quá rộng vẫn có chi phí; thử trên phạm vi nhỏ và dùng index/cardinality tooling khi cần.

### 3.7. Matcher có regex trên nhãn route khó kiểm soát

Rủi ro:

~~~promql
http_requests_total{
  route=~".*/.*"
}
~~~

có thể chọn gần như mọi HTTP route, gồm cả nhãn không chuẩn hoặc cardinality rất cao. Nên thiết kế route label từ **templates hữu hạn** như **/users/{id}**, không dùng raw URL/user ID. Khi cần một tập endpoint xác định:

~~~promql
http_requests_total{
  service="checkout",
  route=~"/cart|/payment"
}
~~~

hoặc dùng exact match khi chỉ chọn một route.

**Đừng thêm matcher chỉ để làm query nhanh nếu nó loại mất traffic phải được tính trong SLI**. Với SLO service tổng, phải giữ population đúng, sau đó tối ưu bằng grouping/backend.

### 3.8. Negative matchers có thể rất rộng

~~~promql
http_requests_total{
  namespace!="sandbox"
}
~~~

trả mọi namespace khác sandbox, **bao gồm series không có nhãn namespace**. Khi tổ chức thêm một namespace mới, query tự mở rộng phạm vi, có thể gây tăng S, CPU và thay đổi số liệu.

Một allowlist cụ thể thường dễ kiểm soát hơn nếu business scope cố định:

~~~promql
http_requests_total{
  namespace=~"prod-a|prod-b"
}
~~~

Không cần tuyệt đối tránh phủ định, nhưng phải hiểu tác động về semantics, cardinality và sự thay đổi schema theo thời gian.

### 3.9. Regex theo metric name có thể nhân nhiều metric families

Ví dụ:

~~~promql
{__name__=~"http_.*"}
~~~

có thể khớp Counter, Gauge, Histogram bucket/count/sum và metrics khác, với ngữ nghĩa/đơn vị không tương thích. Nếu gom:

~~~promql
sum({__name__=~"http_.*"})
~~~

bạn có thể đang cộng requests Counter với duration metrics hoặc nhiều bucket cumulative không cùng đơn vị. Query có thể vừa **tốn tài nguyên** vừa **sai về vật lý**.

Dùng tên metric chính xác, thậm chí khi phải viết nhiều expression cho những đại lượng khác nhau.

### 3.10. Kết quả cuối ít series không biện minh matcher rộng

~~~promql
sum(
  rate({__name__=~"http_.*_total",environment="production"}[5m])
)
~~~

có thể trả một kết quả nhưng vẫn cần xét rất nhiều Counter series từ nhiều metric families. Nếu những Counter đó không cùng đơn vị/semantics, tổng này không có ý nghĩa.

Dùng:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
~~~

khi chính metric đó đại diện cho requests cần tính. Một selector cụ thể giúp **cả hiệu năng lẫn correctness**.

### 3.11. Regex không tự “lấy 100 series đầu tiên”

Từ HTTP API:

~~~text
/api/v1/query?query=...&limit=100
~~~

**limit=100** giới hạn **số output series**; engine có thể vẫn phải xét rất nhiều input series trước khi áp giới hạn. Nó không phải một chỉ thị optimizer “ngừng tìm sau 100 matched series”.

**topk(100, ...)** cũng phải đánh giá các ứng viên để biết top N; nó giảm số series output, không nhất thiết giảm đáng kể chi phí đọc input. Chỉ có phép lọc đủ chính xác và chiến lược dữ liệu phù hợp mới trực tiếp làm giảm tập đầu vào.

### 3.12. Khi cần truy vấn discovery/cardinality, đừng dùng PromQL thô vô hạn

Nếu mục tiêu là tìm metric/label values, cân nhắc API metadata, **/api/v1/series** hoặc **/api/v1/status/tsdb** trên Prometheus version hỗ trợ, cùng giới hạn quyền, nhãn và thời gian phù hợp. Các endpoint này vẫn có thể tốn tài nguyên nếu dùng quá rộng.

Không chạy một selector match mọi tên metric ở production chỉ để xem “có metric nào” khi tổ chức đã có catalog hoặc metadata explorer an toàn.


## 4. Subquery: nhiều lần đánh giá trong một biểu thức

### 4.1. Cú pháp và ý nghĩa

~~~text
<instant-vector-expression>[<range>:<resolution>]
~~~

Subquery trả **range vector** bằng cách đánh giá một instant-vector expression ở những mốc cách nhau theo resolution:

~~~promql
max_over_time(
  rate(http_requests_total{job="checkout"}[5m])[1h:1m]
)
~~~

Từ trong ra ngoài: tính **rate Counter [5m]** tại từng mốc con thuộc 1 giờ, bước 1 phút, rồi lấy **đỉnh tốc độ trong các điểm được lấy mẫu** cho mỗi labelset. Không phải tổng requests trong giờ hay latency p95.

### 4.2. Độ lớn child evaluations

Giả sử scrape mỗi 15 giây, có 10.000 series và subquery [1h:1m]:

~~~text
Child timestamps/giờ xấp xỉ 61
Mẫu/series/rate[5m] xấp xỉ 300/15=20
Intermediate rate values xấp xỉ 10.000×61=610.000
Logical window positions xấp xỉ 10.000×61×20=12.200.000
~~~

**12,2 triệu không phải disk reads hoặc peak RAM.** Các cửa sổ rate chồng lặp và engine có thể tái sử dụng dữ liệu. Dùng query statistics để đo logical sample consumption, samplesRead, seriesTouched và peakSamples.

### 4.3. Resolution mặc định

~~~promql
max_over_time(rate(http_requests_total[5m])[1h:])
~~~

Nếu bỏ resolution, Prometheus dùng **global evaluation interval**, không mặc định là step của Grafana. Khi global evaluation_interval=15s, [1h:] có thể tạo khoảng 241 child timestamps thay vì 61 ở [1h:1m]. Subquery timestamps được căn độc lập với outer query; số thực phụ thuộc alignment.

### 4.4. Giảm resolution không luôn bảo toàn kết quả

| Subquery | Child timestamps/giờ xấp xỉ | Đánh đổi |
|---|---:|---|
| [1h:15s] | 241 | Nhạy với biến động ngắn, tốn hơn |
| [1h:30s] | 121 | Trung gian |
| [1h:1m] | 61 | Ít điểm hơn |
| [1h:5m] | 13 | Có thể bỏ peaks giữa các bước |

**max_over_time** và **quantile_over_time** có thể thay đổi khi bỏ bớt các timestamps. Không giảm resolution chỉ để làm query nhanh nếu alert/SLO phải phát hiện spikes.

### 4.5. Aggregation đặt trước hoặc sau subquery khác nhau

Đỉnh tổng throughput tại cùng thời điểm:

~~~promql
max_over_time(
  (sum by (service) (
    rate(http_requests_total{environment="production"}[5m])
  ))[1h:1m]
)
~~~

Khác với tổng đỉnh của từng instance:

~~~promql
sum by (service) (
  max_over_time(
    rate(http_requests_total{environment="production"}[5m])[1h:1m]
  )
)
~~~

Các instances có thể đạt đỉnh ở **những timestamps khác nhau**. Không hoán đổi **max(sum(...))** và **sum(max(...))** để tối ưu mà bỏ qua khác biệt ngữ nghĩa.

### 4.6. Counter resets

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

tính rate theo từng Counter trước rồi sum. Không thay bằng:

~~~promql
rate((sum by (service) (http_requests_total))[5m:1m])
~~~

chỉ vì output của sum ít series hơn. Việc tính rate của tổng Counter có thể làm mất reset information khi instance restart.

### 4.7. Subquery rộng vẫn có thể rất đắt

~~~promql
max_over_time(
  (sum by (service) (
    rate(http_requests_total{environment="production"}[5m])
  ))[1d:15s]
)
~~~

Trong một ngày, resolution 15s có gần **5.761 child evaluation timestamps**. Nếu selector match 100.000 raw Counter series, việc output cuối chỉ có vài chục services không biến phép tính thành rẻ. Hãy thu hẹp labels, chọn resolution phù hợp, dùng query stats và xem xét precompute.


## 5. Subquery lồng nhau: chi phí theo nhiều tầng đánh giá

### 5.1. Ví dụ biểu thức hai tầng

Một query tìm đỉnh của **hourly moving average throughput** trong một ngày:

~~~promql
max_over_time(
  avg_over_time(
    (
      sum by (service) (
        rate(http_requests_total{
          environment="production"
        }[5m])
      )
    )[1h:1m]
  )[1d:5m]
)
~~~

Diễn giải:

1. Tính rate [5m] trên từng raw Counter series, rồi tổng theo service tại mỗi mốc inner.
2. Inner [1h:1m] tạo chuỗi tốc độ service cách nhau 1 phút trong 1 giờ.
3. **avg_over_time** tính trung bình của chuỗi con đó, trả instant value theo service.
4. Outer [1d:5m] lấy hourly moving average ở các mốc cách nhau 5 phút suốt một ngày.
5. **max_over_time** lấy giá trị hourly moving average lớn nhất.

Nó **không tương đương** với max của raw rate 5m trong ngày, không phải requests/day, cũng không phải latency p95.

### 5.2. Đếm logical intermediate positions

Khi các biên chia đều:

~~~text
Inner [1h:1m] ≈ 61 mốc
Outer [1d:5m] ≈ 289 mốc
Tích số child positions ≈ 61×289=17.629
~~~

Nếu inner expression sau sum tạo **200 service series**:

~~~text
Intermediate values / outer step ≈ 200×61=12.200
Logical uses across outer steps ≈ 12.200×289=3.525.800
~~~

**Không gọi 3,5258 triệu là samples đọc disk hay số intermediate series unique được lưu.** Các cửa sổ trượt chồng lặp, engine có thể materialize/reuse child results, và cùng sample có thể tham gia nhiều phép tính. Đây chỉ là phép đếm công việc logic để nhận diện rủi ro.

### 5.3. Query_range bên ngoài lại thêm evaluation timestamps

Nếu Grafana yêu cầu chính query lồng nhau qua **/api/v1/query_range** cho 6 giờ với step 1m, nó có thể tạo **361 outer evaluation timestamps**.

Không nhân 361×17.629 rồi tuyên bố chính xác số lần đọc disk: PromQL engine xử lý nhiều bước cùng một query và có thể tái sử dụng các cửa sổ con. Tuy nhiên **bộ phận điều tra cần kiểm tra query stats/peak memory** khi có nhiều lớp bước thời gian như vậy.

### 5.4. Những viết lại làm sai nghiệp vụ

| Đề xuất “tối ưu” | Vấn đề |
|---|---|
| max hourly average → max raw 5m rate | Giảm smoothing, peak khác |
| max(sum rate instances) → sum(max each instance) | Đỉnh khác timestamps |
| avg ratios 5m → good/total cả ngày | Traffic các cửa sổ khác nhau |
| rate(sum Counter) → sum(rate từng Counter) | Có thể mất reset detection |
| resolution 1m → 10m | Mất peaks hoặc đổi quantiles |
| range [30d] → [5m] | Khác cửa sổ business |
| rate(recorded rate metric) → rate(raw Counter) | Metric recorded rate không phải Counter |

Không gọi một kết quả mới là tương đương chỉ vì **Grafana chart trông gần giống**. Cần so trên dữ liệu có resets, spikes, missing scrapes, label churn và kiểm tra định nghĩa SLO.

### 5.5. Tính sẵn phần chung bằng recording rules

Một recording rule tham khảo:

~~~yaml
groups:
  - name: checkout-throughput
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, environment, service) (
            rate(http_requests_total{
              environment="production"
            }[5m])
          )
~~~

Query trên recorded series:

~~~promql
max_over_time(
  service:http_requests:rate5m{
    service="checkout",environment="production"
  }[1d]
)
~~~

có thể giảm số raw series phải đọc lặp lại, vì rate+sum đã được materialize. Tuy nhiên rule:

- Vẫn chạy định kỳ **kể cả khi không dashboard nào mở**.
- Tạo samples/series trong TSDB, WAL và có thể remote write.
- Chỉ có samples theo **interval 1m**, không tự có lịch sử trước khi tạo rule.
- Loại instance/route labels nên không thể truy vấn lại các dimensions bị mất.
- Có thể bị missed evaluations và thay đổi kết quả peaks nếu cadence thưa.

Không dùng **rate(service:http_requests:rate5m[1h])** để tính requests: recorded rate là tốc độ có thể giảm, không phải Counter. Nếu cần số requests trên kỳ, dùng **increase(raw Counter[...])** hoặc recording data có đủ tử/mẫu và units.

### 5.6. Khi nào đáng materialize thay vì subquery?

Mô hình quyết định:

~~~text
Benefit ≈ số lần direct heavy query tránh được × chi phí mỗi lần
          - CPU rule evaluation định kỳ
          - TSDB/remote write extra series + samples
          - chi phí vận hành, độ trễ/correctness
~~~

Một subquery chạy mỗi giờ từ một report ad hoc có thể rẻ hơn rule đánh giá mỗi 15 giây cả ngày. Một dashboard toàn công ty có hàng nghìn lượt đọc/ngày và cùng expression phức tạp có thể đáng precompute.

Không có điểm hòa vốn cố định cho mọi hệ thống; phải đo query latency/stats, số lượt đọc, output cardinality, storage, HA dedup và backend billing.

### 5.7. Quy trình review subquery lồng nhau

1. Đọc cây biểu thức từ raw selector vào các hàm.
2. Ghi đơn vị và câu hỏi của mỗi tầng (rate, average, peak, total).
3. Đếm matched raw series S và output series sau từng aggregation.
4. Ghi range/resolution ở **mọi** subquery, không bỏ mặc default.
5. Ghi outer API range/step.
6. Ước lượng number of child positions, nhưng không nhầm nó với physical IO.
7. Đo query stats ở một canary scope nhỏ.
8. Kiểm tra hiệu quả của step lớn hơn và nguy cơ bỏ peaks.
9. Nếu dùng recording rules, đo storage/alert freshness/HA effects.
10. Tái kiểm tra kết quả trước/sau tại cùng T, labels và dữ liệu có resets.


## 6. Đo chi phí thật: query statistics, query log và query-cost

### 6.1. Chỉ nhìn wall-clock latency là chưa đủ

Một query chậm có thể vì:

- Matcher phải mở rộng nhiều series trong TSDB index.
- Nhiều float/native histogram samples phải được giải nén và tính rate.
- Disk/cache lạnh hoặc remote read fanout lớn.
- Query chờ **execution queue** do concurrency limit.
- Nhiều subquery steps và intermediate samples chiếm bộ nhớ.
- Response có quá nhiều series/points, network/Grafana render chậm.

**Wall-clock duration không đồng nghĩa CPU seconds.** Cần kết hợp timings, samples, peak memory và số series matched.

### 6.2. Thêm stats=all vào API query

Trên **môi trường lab có quyền**, có thể dùng:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'stats=all' \
  --data-urlencode 'timeout=10s'
~~~

Đối với Range query:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2025-01-01T12:00:00Z' \
  --data-urlencode 'end=2025-01-01T12:10:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'stats=all'
~~~

Các timestamps năm 2025 minh họa cú pháp, không phải hiện tại. Nếu retention lab không còn dữ liệu, kết quả có thể rỗng; chọn T còn trong retention rồi giữ T thống nhất trong phép benchmark.

### 6.3. Các trường thống kê quan trọng

| Trường | Ý nghĩa | Không được hiểu nhầm |
|---|---|---|
| **timings.evalTotalTime** | Thời gian engine đánh giá | Không trực tiếp là CPU seconds |
| **timings.execQueueTime** | Thời gian chờ query slot | Không phải thời gian tính PromQL thuần |
| **samples.totalQueryableSamples** | Logical underlying consumption trong các window; overlap có thể đếm lại | Không phải số bytes đọc disk |
| **samples.samplesRead** | Sample units được evaluator đọc; thường tính delta với overlapping windows | Không đồng nghĩa physical IO |
| **samples.seriesTouched** | Số series tiêu thụ cộng theo selectors; có thể đếm cùng series nhiều lần | Không phải cardinality distinct toàn TSDB |
| **samples.peakSamples** | Peak sample units trong bộ nhớ evaluator | Không phải total samples ở 30 ngày |
| **Per-step stats** | Phân bố số mẫu theo từng evaluation timestamp | Chỉ có khi hỗ trợ/tính năng đã bật |

Theo tài liệu hiện hành, float sample tính một đơn vị; native histogram được quy đổi theo kích thước bộ nhớ. Không dùng công thức **1 histogram sample = 1 float sample** để suy RAM/query cost.

### 6.4. Per-step stats cần capability phù hợp

Prometheus có feature flag **promql-per-step-stats**. Với cấu hình/phiên bản hỗ trợ, **stats=all** có thể trả các arrays như **totalQueryableSamplesPerStep** và **samplesReadPerStep**.

Nếu một instance không có những fields này, không kết luận query không tiêu thụ samples; phải kiểm tra version và feature flags. Việc bật feature trên production phải theo change management, không tùy tiện restart hệ thống chỉ để có một mảng stats.

### 6.5. Query log: biết ai đang tạo tải

Prometheus cho phép cấu hình query log, ví dụ trong môi trường được quản lý:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  query_log_file: /prometheus/query.log

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Sau khi cấu hình được nạp/reload theo phương thức được hỗ trợ, query log có thể chứa **query params, start/end/step, timings, thời điểm hoàn thành** và thông tin HTTP request/rule group tương ứng.

Một JSON log minh họa rút gọn:

~~~json
{
  "params": {
    "query": "sum(rate(http_requests_total[5m]))",
    "start": "2025-01-01T12:00:00Z",
    "end": "2025-01-01T12:10:00Z",
    "step": 60
  },
  "stats": {
    "timings": {
      "evalTotalTime": 0.125,
      "execQueueTime": 0.007
    }
  },
  "ts": "2025-01-01T12:10:01Z"
}
~~~

**Dữ liệu chỉ minh họa, không phải quan trắc thật.** Query log có thể chứa nhãn/metric/địa chỉ nội bộ và tăng IO/disk; kiểm soát quyền đọc, retention và rotation. Hướng dẫn Prometheus lưu ý server không tự xoay file query log; cần cơ chế log rotation phù hợp.

### 6.6. Self-metrics về query log và mẫu

Có thể kiểm tra khi phiên bản đang chạy cung cấp:

~~~promql
prometheus_engine_query_log_enabled
~~~

~~~promql
increase(prometheus_engine_query_log_failures_total[1h])
~~~

Trong Prometheus hiện hành còn có metrics:

~~~promql
rate(prometheus_engine_query_samples_total[5m])
~~~

~~~promql
rate(prometheus_engine_query_samples_read_total[5m])
~~~

Chúng đo các dạng sample consumption/read của engine theo định nghĩa phiên bản, **không phải tốc độ bytes đọc disk**. Nếu một tên metric không xuất hiện, kiểm tra version/feature/backend và endpoint /metrics thực tế, không diễn giải absence là 0.

### 6.7. Query-cost là tính năng có điều kiện

Tài liệu Prometheus mới có feature flag:

~~~text
--enable-feature=query-cost
~~~

Khi **phiên bản hỗ trợ và đã bật**, API có thể cung cấp:

~~~text
GET/POST /api/v1/query_cost
GET/POST /api/v1/query_range_cost
~~~

và **cost=true** trên query/query_range để thêm estimated-vs-actual cost. **Không giả định mọi Prometheus 2.x/3.x hoặc backend PromQL-compatible có tính năng này**.

Việc bật query-cost cần review: estimation dùng index enumeration và sampling chunks, tốn thời gian, concurrency slot và không hoàn toàn chính xác.

### 6.8. Ước lượng cost trước khi chạy query

Ví dụ **chỉ dùng khi feature đã bật**:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_cost' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'timeout=10s'
~~~

Response minh họa:

~~~json
{
  "status": "success",
  "data": {
    "estimate": {
      "seriesTouched": 42,
      "samplesRead": 5040
    }
  }
}
~~~

**42 và 5040 là số giả định**, không phải kết quả benchmark. Estimate có thể vượt hoặc thấp hơn actual do sample density/churn/native histogram sizes/remote read/selector reuse. Nó **không tự chặn query** chỉ vì kết quả ước lượng cao.

### 6.9. So estimated và actual của một query đã chạy

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'cost=true'
~~~

Một phần response theo schema hiện hành:

~~~json
{
  "cost": {
    "estimated": {
      "seriesTouched": 42,
      "samplesRead": 5040
    },
    "actual": {
      "seriesTouched": 40,
      "samplesRead": 4980,
      "peakSamples": 320
    }
  }
}
~~~

Đây là **mảnh cấu trúc ví dụ** nằm trong **data.cost**, không phải JSON response đầy đủ. Estimation có overhead; chỉ bật/tận dụng theo nhu cầu và quyền hạn.

### 6.10. Giới hạn tài nguyên của query engine

Khi query-cost feature được bật ở phiên bản hỗ trợ, có thể cấu hình dưới **global:**:

~~~yaml
global:
  query_max_series: 100000
  query_max_samples_read: 10000000
  query_max_duration: 30s
~~~

Các số trên **chỉ minh họa** cho lab/review, không phải cấu hình production nên sao chép. Các limits này không có hiệu lực khi query-cost feature tắt. Chúng kiểm soát cost **trong lúc query thực thi**, không dùng estimate làm điều kiện reject.

Quan trọng: các query limits cũng có thể ảnh hưởng **recording rules và alerting rules**, nên hạ giới hạn để “bảo vệ Prometheus” mà không kiểm thử có thể làm mất dữ liệu recording/alerts.

### 6.11. Per-request limits khác API limit

Với feature hỗ trợ, một request có thể tự hạ trần xuống:

~~~text
max_series=50000
max_samples_read=5000000
max_query_duration=10s
~~~

Không thể tăng cao hơn ceiling operator chỉ bằng request. Trong khi đó **limit=100** của HTTP API thông thường chỉ cắt **số output series**, không giới hạn evaluator phải quét bao nhiêu raw input.

Phân biệt:

- **--query.max-samples**: giới hạn peak sample units trong PromQL engine.
- **--query.timeout**: thời gian tối đa theo cơ chế chung, có thể chịu override khi query-cost cấu hình duration.
- **--query.max-concurrency**: hạn chế số query execution đồng thời, có thể tạo queue wait.
- **query_max_series/query_max_samples_read/query_max_duration**: các limits khi query-cost feature được bật trong phiên bản hỗ trợ.
- **limit** API: giới hạn response series, không phải CPU budget.

Tên flags và hiệu lực cụ thể phải đối chiếu với phiên bản deployment.

### 6.12. Lỗi cost limit khác timeout

Trong chế độ query-cost enforcement hiện hành:

| Dạng lỗi | Dấu hiệu phổ biến | Cách xử lý |
|---|---|---|
| Vượt actual series/samples-read limit | HTTP 422, errorType **cost_limit** | Giảm S/W/E, tối ưu selector/subquery |
| Hết duration | Thường HTTP 503, **timeout** | Kiểm tra queue/CPU/IO/backend |
| Deadline khi expanding remote/index | Có thể execution error 422 | Kiểm tra remote/index, không chỉ PromQL |
| Request ceiling cao hơn operator | HTTP 400 bad_data | Sửa tham số, không retry y nguyên |

**Không suy ra target checkout down khi query Prometheus bị timeout.** Tách query service health khỏi application health và sử dụng giám sát Prometheus độc lập.

### 6.13. Ghi đủ metadata khi benchmark

Một bảng so sánh cần có:

~~~text
Prometheus/backend version và feature flags
Exact PromQL + selectors + labels
Instant T hoặc Range start/end/step
Input/output cardinality
Timings + queue wait
Logical samples / samplesRead / peakSamples
Cache/remote backend state
CPU/RAM/IO và concurrency
Warnings/infos, errors, timeout/limits
~~~

Không kết luận tối ưu từ **một lần chạy warm cache**, hoặc từ việc “response có ít series hơn” khi CPU và peak memory chưa được đo.


## 7. Tối ưu truy vấn mà không đổi ngữ nghĩa

### 7.1. Thu hẹp tập input bằng nhãn chính xác

Trước:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

Nếu câu hỏi chỉ về checkout production tại cluster vn-a:

~~~promql
sum(rate(http_requests_total{
  environment="production",
  cluster="vn-a",
  service="checkout"
}[5m]))
~~~

Có thể giảm input series rất nhiều, nhưng việc thêm filter chỉ hợp lệ nếu **phạm vi nghiệp vụ** thực sự chỉ gồm các nhãn đó. Không bỏ bớt cluster/tenant chỉ để query nhanh rồi báo một SLO tổng sai.

### 7.2. Không dùng regex bao phủ dữ liệu không cần thiết

Cụ thể hơn:

~~~promql
http_requests_total{service="checkout"}
~~~

so với:

~~~promql
http_requests_total{service=~".*checkout.*"}
~~~

Regex thứ hai còn có thể khớp precheckout/checkout-worker. Khi cần nhiều giá trị cố định:

~~~promql
http_requests_total{service=~"checkout|payments"}
~~~

là hợp lệ và có thể được engine/index tối ưu. Không khẳng định mọi regex chậm hơn equality; **cardinality matched và query stats thực** mới quyết định.

### 7.3. Tránh gộp metric families không cùng đơn vị

~~~promql
sum(rate({__name__=~".*_total"}[5m]))
~~~

có thể cộng HTTP requests, CPU seconds, network bytes và rất nhiều Counter khác. Vừa chọn nhiều series vừa cho tổng không có ý nghĩa về đơn vị.

Tốt hơn:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

### 7.4. Output limit không giảm input workload

HTTP API **limit=10** giới hạn số output series. PromQL:

~~~promql
topk(10, rate(http_requests_total[5m]))
~~~

cũng phải xem các candidates phù hợp trước khi chọn top 10. Nếu mục tiêu là top services theo throughput, có thể viết:

~~~promql
topk(
  10,
  sum by (service) (
    rate(http_requests_total{
      environment="production"
    }[5m])
  )
)
~~~

Nhưng không thay top instances bằng top services: đó là **khác yêu cầu nghiệp vụ**.

### 7.5. Cân đối time range và step

Một báo cáo 30 ngày step=15s có **172.801 evaluation points**; step=1h chỉ khoảng **721 points**. Step lớn hơn thường giảm response/work, nhưng có thể bỏ spikes ngắn.

Nếu điều tra incident 12:00–12:20, không cần scan 30 ngày. Nếu làm SLO 30 ngày, không được rút thành 20 phút chỉ để query nhanh. Chọn window/step theo **độ phân giải sự kiện và yêu cầu thống kê**.

### 7.6. Đừng nhầm rate window, range và step

~~~promql
rate(http_requests_total[5m])
~~~

có **rate window 5 phút**.

~~~text
query_range start=12:00 end=13:00 step=1m
~~~

cho mốc đánh giá cách nhau một phút. Có thể dùng **rate([5m])** với **step=1m**. Thay [5m] bằng [30m] sẽ làm mượt biến động và đổi kết quả; thay step sẽ đổi mốc sampling mà không đổi công thức tại mỗi T.

### 7.7. irate không tự tương đương rate

~~~promql
irate(http_requests_total[5m])
~~~

dựa vào **hai mẫu Counter gần nhất**, có độ nhạy với biến động cao hơn rate(). Có thể khác về tài nguyên nhưng semantics cũng khác. Không thay **rate** bằng **irate** trong SLO/alert mà không kiểm tra detection behavior.

### 7.8. Counter reset và weighted ratio phải giữ đúng

Một error ratio service đúng:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Đừng dùng trung bình đơn giản của **per-instance error ratios** nếu traffic các instances khác nhau. Cũng không cộng raw Counters rồi rate để “ít phép tính hơn” vì có thể làm sai reset handling.

### 7.9. Recording rules chỉ đáng dùng khi có reuse

Với metric raw 500.000 series, recording rule tổng theo 100 services có thể giảm work khi nhiều dashboards cùng query. Nhưng rule chạy liên tục, tạo thêm TSDB/WAL/remote samples và làm mất nhãn chi tiết sau aggregation.

Dự tính:

~~~text
recorded_samples/day = output_series × 86400 / rule_interval_seconds
~~~

Cân đối **số lượt query tránh được**, CPU evaluation định kỳ, storage, remote write, HA dedup, alert freshness và correctness. Không materialize mọi grouping và mọi rate window chỉ vì có thể tạo rule.

### 7.10. Query frontend/caching không thay thế selector đúng

Thanos, Mimir hoặc backend khác có thể cache/range-split/shard queries. Một query cache hit có latency khác query chạy trực tiếp local Prometheus; đo trên **đúng đường datasource mà Grafana dùng**.

Nếu selector rất rộng, cold cache vẫn có thể nặng. Nếu user luôn query “now” với window chuyển động, khả năng cache hit có thể giảm. Tối ưu **S/W/E**, rồi mới đánh giá cache và precompute.

### 7.11. Tách dashboard trực chiến khỏi báo cáo dài hạn

- Dashboard on-call: window tương đối ngắn, step đủ nhìn incident.
- Alerting: biểu thức gọn, rate window/coverage rõ và bảo toàn reset semantics.
- Báo cáo tháng: retention phù hợp, aggregate theo business period, lịch thấp tải.
- Forensic: query raw theo cluster/service/time scope nhỏ trước, tăng dần.

Một subquery lồng nhiều tầng trên tất cả services chạy mỗi 15 giây không nhất thiết phù hợp cho cả dashboard realtime lẫn báo cáo tháng.


## 8. Chi phí của dashboard, rules và backend từ xa

### 8.1. Grafana có thể thay đổi request dù editor PromQL giống nhau

Ví dụ Grafana editor:

~~~promql
sum(rate(http_requests_total[$__rate_interval]))
~~~

Trước khi gửi, Grafana thay **$__rate_interval** bằng một khoảng thời gian cụ thể dựa trên step và scrape interval đã khai báo. Với panel Range, Grafana còn chọn **start/end/step** theo time range/độ rộng/Max data points/Min step.

Muốn đo query cost, mở **Query inspector** lấy:

~~~text
Resolved PromQL, không còn $__rate_interval
Query Type: Range, Instant hoặc Both
Actual start/end/step hoặc Instant time
Datasource UID/backend/tenant
Response timings, warnings/infos khi có
~~~

Hai panel có cùng editor nhưng một panel dùng rate([1m]) và panel kia rate([10m]) **không còn là cùng một query**. Type Both có thể tạo nhiều requests hơn một panel Instant đơn lẻ.

### 8.2. Refresh cadence nhân số lượt truy vấn

Mô hình giả định:

~~~text
30 dashboards đang mở
12 panels/dashboard
Refresh mỗi 30s
30×12=360 panel queries/refresh
360×2=720 panel query attempts/phút
720×60=43.200 attempts/giờ
~~~

Đây là **ước lượng lý tưởng**, chưa tính batching, cache hits, panels không hoạt động, errors và nhiều queries/panel. Nhưng nó minh họa vì sao một query vốn chỉ tốn 300ms vẫn có thể tạo tải đáng kể khi lặp liên tục.

Nếu biểu đồ báo cáo xu hướng không cần làm mới mỗi 10 giây, hãy tăng refresh interval và giảm số queries trùng lặp. Đừng thay rate window hoặc cắt nhãn tenant để chạy nhanh hơn khi chỉ cần thay refresh.

### 8.3. Rule evaluations cũng dùng query engine

Recording và alerting rules tính PromQL theo **evaluation interval**, kể cả không có dashboard đang mở. Nếu một rule chứa subquery nặng, chi phí được lặp lại đều đặn và có thể làm chậm các rules khác.

Các self-metrics hữu ích, tùy phiên bản:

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

Nếu duration group tiệm cận interval, cần điều tra tải expression và contention. Không giảm interval của một rule đang bỏ nhịp vì muốn “có thêm samples”; điều đó có thể làm scheduling pressure nặng hơn.

### 8.4. Giới hạn concurrency là biện pháp bảo vệ, không phải tối ưu query

**--query.max-concurrency** giảm số queries chạy đồng thời, từ đó hạn chế pressure đỉnh nhưng có thể tăng queue wait. Nếu **execQueueTime** cao, nguyên nhân có thể là nhiều request chứ không phải một expression chậm khi chạy độc lập.

Tăng concurrency vô hạn để giảm queue wait có thể khiến CPU, memory hoặc disk IO quá tải. Cần đo arrivals, query duration, peak samples và sức chứa hạ tầng trước khi điều chỉnh.

### 8.5. Remote read, object storage và HA

Với TSDB local, query có thể đọc head và blocks nội bộ. Với backend phân tán:

- Query có thể fanout nhiều shards/nodes/blocks.
- Cache miss tạo IO hoặc network/object storage reads.
- Long time ranges có thể chạm cold data.
- Multi-tenant/replica labels ảnh hưởng series count.
- HA dedup có thể giảm kết quả trùng nhưng vẫn có chi phí upstream.

Không giả định benchmark local Prometheus phản ánh query cost của Mimir/Thanos hoặc dịch vụ quản lý. Dùng **cùng datasource, retention tier, tenant, time window** khi so trước/sau.

### 8.6. Cardinality hiện tại khác series lịch sử

~~~promql
prometheus_tsdb_head_series
~~~

cho số series trong head, không phải **tất cả labelsets từng tồn tại trong 30 ngày**. Một query [30d] có thể chạm nhiều pod/version labels đã stale qua hàng trăm đợt deploy.

Tương tự:

~~~promql
count(http_requests_total)
~~~

ở thời điểm hiện tại đếm output series còn hợp lệ trong lookback, không suy ra số **distinct historical series** toàn retention. Hãy kiểm tra status TSDB/cardinality metrics và cost trên đúng time range.

### 8.7. Sửa cardinality từ instrumentation khi cần

Nếu exporter gắn nhãn raw URL, session ID, request ID hoặc user ID, số series có thể phát triển gần vô hạn. Query tuning/recording rules không tự làm raw TSDB ingest nhẹ hơn.

Phải xem thiết kế nhãn, route templates, metric relabeling có kiểm soát và khả năng mất dữ liệu chẩn đoán trước khi thay đổi. Không drop environment/tenant hoặc status classes quan trọng chỉ để query nhanh.

### 8.8. Chi phí query không chỉ thuộc server

Một query_range trả 5.000 series × 10.000 points là 50 triệu output points tiềm năng; dù server đủ CPU, truyền JSON và render ở browser Grafana vẫn có thể chậm hoặc quá RAM.

Aggregation đúng cấp độ, step hợp lý và hạn chế số series output giúp cả query và client. Nhưng API limit làm mất output series mà không có quy tắc business là giải pháp **không đáng tin** cho reporting.

## 9. Runbook: query timeout, slow dashboard hoặc rule mất nhịp

### 9.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Instant sum(rate(metric[30d])) quá chậm | Raw window cực dài | S, W, sample density, stats |
| Query_range 30d step=15s timeout | Quá nhiều outer evaluation steps | E và payload points |
| sum(...) output một series nhưng CPU cao | Input selectors rất rộng | seriesTouched và raw count |
| Regex job=~".*" tạo tải | Matcher gần như không lọc | Exact job/service/environment |
| Subquery [1d:15s] chậm | Hàng nghìn child timestamps | Resolution, output groups |
| Nested subquery chậm hơn sau rollout | Label cardinality tăng | Head/historical labels, matched S |
| Ở Grafana chậm nhưng curl local nhanh | Backend/tenant/cache/query Type khác | Inspector và actual API route |
| Query bị HTTP 422 cost_limit | Vượt actual cost limits khi enabled | SamplesRead/series budget |
| Query HTTP 503 timeout | Chờ queue/CPU/IO/remote fanout | Timings, concurrency |
| Rule evaluation failures tăng | Query rule quá đắt hoặc lỗi dữ liệu | Rule UI, self-metrics |
| Query trả ít điểm hơn kỳ vọng | Step/retention/stale/missing data | Actual timestamps và sample age |
| Sau khi tăng step đồ thị “mất spike” | Độ phân giải thưa | So raw data quanh incident |
| Tăng limit output nhưng vẫn chậm | Limit không chặn scan | Thu hẹp selector |
| Remote query khác local query | Replica/tenant/lag/cold blocks | Backend, HA, retention |
| Mean ratio thay sau tối ưu | Khác weights/aggregation | Tử/mẫu và scope |

### 9.2. Bước 1 — cố định truy vấn và định nghĩa kết quả

Ghi:

~~~text
Business question và unit
PromQL nguyên văn
Datasource/backend/tenant/version
T hoặc start/end/step
Scrape interval và rule cadence
Matched labels cần thiết
Output labels/định nghĩa aggregation
Query concurrency/cache state
~~~

Không benchmark một query ở “now” rồi so query cũ tại mốc khác. Với Counter rate, cùng T và cùng window là điều kiện để so numeric.

### 9.3. Bước 2 — thu hẹp trước khi đo trên production

Nếu expression đang chọn mọi namespace/cluster và một tháng data, không chạy lại nhiều lần để “xem nó chậm bao nhiêu”. Tách một service/cluster, chọn window ngắn hơn **chỉ để kiểm tra cú pháp và cost mô hình**, không dùng kết quả scope hẹp làm số cuối business.

Khi cần cost full scope, dùng canary hoặc capacity đã được review, timeout và concurrency budget thích hợp.

### 9.4. Bước 3 — đếm input và output series

~~~promql
count(http_requests_total{
  environment="production",
  service="checkout"
})
~~~

~~~promql
count(
  sum by (service, route) (
    rate(http_requests_total{
      environment="production",
      service="checkout"
    }[5m])
  )
)
~~~

Đếm selector chỉ cho cardinality **tại timestamp**, không tự đại diện toàn lịch sử. Nếu query nhiều tháng, kiểm tra churn/TSDB stats và ước lượng density riêng.

### 9.5. Bước 4 — phân tích range và các steps

Tính:

~~~text
Outer steps E ≈ floor((end-start)/step)+1
Raw samples/series/window ≈ window_seconds/scrape_seconds
Subquery child positions ≈ range/resolution
~~~

Sau đó đánh dấu chỗ **nested**, chỗ input S cao và chỗ output O cao. Không cộng các estimates thành một “peak RAM” giả; phần đánh giá thực cần query stats.

### 9.6. Bước 5 — đo query statistics và logs

Nếu có quyền, gọi **stats=all** trên phạm vi kiểm soát. Xem:

- execQueueTime cao → query pressure/concurrency.
- seriesTouched cao → matcher/index cardinality.
- totalQueryableSamples cao → nhiều logical windows/steps.
- samplesRead cao → evaluator đọc nhiều sample units.
- peakSamples cao → memory/sample limit risk.
- evalTotalTime cao → cần tối ưu expression/input/backend.

Query log hữu ích để biết **ai và bao lâu** đã chạy expression. Khi query-cost feature bật, có thể tham khảo estimate endpoint, nhưng không dùng nó thay actual measurement.

### 9.7. Bước 6 — tối ưu một yếu tố mỗi lần

Thử lần lượt khi phù hợp nghiệp vụ:

1. Exact metric name và selectors thay broad regex.
2. Thu hẹp cluster/service/environment khi scope đúng.
3. Tăng outer step với trend dashboard.
4. Chọn rate window phù hợp scrape/SLO.
5. Đặt subquery resolution tường minh, giảm child steps nếu không bỏ peaks quan trọng.
6. Bỏ subquery không cần để tính ra cùng đại lượng.
7. Precompute bằng recording rules nếu có nhiều consumers và đủ ngân sách.
8. Dùng backend/query frontend phù hợp retention/fanout.

Với mỗi phép đổi, **giữ nguyên T và label population** khi so kết quả; nếu điều chỉnh smoothing/resolution làm đổi semantics, phải ghi rõ và chấp nhận có chủ đích.

### 9.8. Bước 7 — kiểm chứng correctness

Kiểm tra những dữ liệu có khả năng làm lộ sai lệch:

- Counter reset từng instance.
- Traffic spike ngắn hơn resolution mới.
- Target down hoặc series stale.
- New deploy đổi instance/pod labels.
- Multi-tenant/cluster cùng tên service.
- Zero traffic gây mẫu số=0.
- Histogram classic thiếu bucket le ở một target.
- Native histogram schema/float-mix warnings.

Một query nhanh hơn 10 lần nhưng báo SLO sai là thất bại.

### 9.9. Bước 8 — xác nhận lợi ích ở đường truy vấn thật

Chạy benchmark nhiều lần ở canary qua **cùng datasource path**, có cả trạng thái cache cold/warm khi có thể, giữ concurrency và interval có kiểm soát. So p50/p95 latency, sample stats, peak memory, CPU, response size và query errors.

Tách **server execution time** khỏi **browser rendering time**. Một panel chậm vì JSON có hàng triệu points cần phương án giảm output/render, không chỉ tăng CPU Prometheus.

### 9.10. Bước 9 — bảo vệ alert và rule health

Sau thay đổi, xem query timeouts, samples limit rejections, missed rule evaluations và recording rule output gaps. Nếu có thay đổi timeout/concurrency/query-cost limits, kiểm thử toàn bộ những rule quan trọng trong cùng môi trường; rule cũng chịu query engine limits.

### 9.11. Bước 10 — kết luận và rollback

Một báo cáo tối thiểu:

~~~text
Bottleneck: input series / long W / outer E / subquery / backend / output
Before: S,W,E,query stats, latency, correctness baseline
After: cùng scope/time/metrics, stats và latency
Semantics: giữ nguyên hay có thay đổi được phê duyệt
Resource protection: timeout, concurrency, query-cost feature
Rule/dashboard health: không bị missed evaluations
Rollback: expression/config và điều kiện kích hoạt
~~~

Không tự mở rộng giới hạn hệ thống để làm một query sai phạm vi chạy xong; sửa đúng nguyên nhân và giữ rollback có thể thực hiện.


## 10. Lab có kiểm soát: tính toán trước khi benchmark

### 10.1. Điều kiện và mục tiêu

Lab sử dụng **dữ liệu giả định** để người học tính chi phí bằng tay; nếu thử trên Prometheus thật, chỉ dùng môi trường có quyền, một service nhỏ và giới hạn timeout. Trong workflow soạn bài này **không thực thi query hoặc tạo thêm tệp khác**.

Giả sử có **2.000 Counter series**, scrape interval **15 giây**, dữ liệu liên tục và không reset trong cửa sổ.

### 10.2. Bài A — độ dài cửa sổ

| Window | Mẫu/series xấp xỉ | Vị trí mẫu trên 2.000 series |
|---|---:|---:|
| [5m] | 300/15 = 20 | 40.000 |
| [1h] | 3.600/15 = 240 | 480.000 |
| [1d] | 86.400/15 = 5.760 | 11.520.000 |

Tỷ số [1d]/[5m] = **288 lần** về **số vị trí mẫu tiềm năng**, không phải cam kết CPU/IO/disk reads 288 lần. Data missing, caching, engine optimizations, chunk layout và native histograms thay đổi cost thực.

### 10.3. Bài B — outer query_range steps

Với **6 giờ** (21.600 giây):

| Step | Công thức | Evaluation timestamps |
|---|---|---:|
| 15s | 21.600/15 + 1 | **1.441** |
| 30s | 21.600/30 + 1 | **721** |
| 1m | 21.600/60 + 1 | **361** |
| 5m | 21.600/300 + 1 | **73** |

Nếu query trả 2.000 series ở mọi step, step=15s có tiềm năng **2.882.000 output points**, còn step=1m **722.000 points**. Nhưng nếu sum by(service) chỉ trả 20 series thì response nhỏ hơn nhiều; raw rate vẫn phải xử lý đầu vào.

### 10.4. Bài C — matcher đúng phạm vi

Giả sử cùng một metric Counter có:

~~~text
Tổng series toàn hệ thống: 120.000
Series production: 80.000
Series checkout production cluster vn-a: 8.000
~~~

Ba selectors:

~~~promql
http_requests_total
~~~

~~~promql
http_requests_total{environment="production"}
~~~

~~~promql
http_requests_total{
  environment="production",
  service="checkout",
  cluster="vn-a"
}
~~~

Theo giả định, chúng match 120.000, 80.000 và 8.000 series. Selector cuối có thể rẻ hơn cho một báo cáo chỉ về checkout vn-a, **nhưng không thể thay thế số liệu tổng production**. Tối ưu và correctness phải được xem đồng thời.

### 10.5. Bài D — subquery resolution

Hai expressions:

~~~promql
max_over_time(rate(http_requests_total[5m])[1h:15s])
~~~

~~~promql
max_over_time(rate(http_requests_total[5m])[1h:1m])
~~~

có gần **241** và **61** child timestamps khi biên chia đều. Nếu có một spike chỉ xuất hiện giữa các mốc 1 phút, query thưa có thể bỏ lỡ, cho max thấp hơn. Chi phí giảm không chứng minh kết quả vẫn đúng với use case alerting.

### 10.6. Bài E — stats trên Prometheus lab

Trên một backend được cấp quyền:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total{service="checkout"}[5m]))' \
  --data-urlencode 'stats=all' \
  --data-urlencode 'timeout=10s'
~~~

Sau khi xác minh query này an toàn và có data, có thể thử cùng scope với [1h] để so **seriesTouched, totalQueryableSamples, samplesRead, peakSamples, timings**.

Không dùng một lần query ở warm cache và một lần ở cold cache rồi khẳng định tỷ lệ CPU đúng bằng phép tính lý thuyết.

### 10.7. Bài F — query-cost chỉ nếu đã bật feature

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

Chỉ chạy nếu Prometheus hỗ trợ **query-cost** và tính năng đã được bật theo quy trình. Estimate có thể sai lệch thực tế, vẫn phải dùng timeout và kiểm soát quyền/truy vấn. Không tự bật feature trên production chỉ để hoàn thành lab.

### 10.8. Mẫu biên bản so sánh

~~~text
Business question:
Datasource/backend/version:
Exact PromQL and selectors:
Instant T hoặc Range start/end/step:
Subquery ranges và resolutions:
Input series S / output series O:
Logical samples / samplesRead / peakSamples:
Query queue time / evaluation time:
Cache/remote storage context:
Correctness baseline / changed output:
Warnings/errors:
Conclusion / rollback:
~~~

Người học đạt yêu cầu nếu biết tính bậc độ lớn, đối chiếu stats thật và **không biến một phép tối ưu performance thành sai số liệu SLO**.


## 11. Bài tập và câu hỏi tình huống có đáp án

### 11.1. Bài 1 — ước lượng input một window

**Đề:** có 50.000 Counter series, scrape 15s, rate window [5m]. Tính số vị trí raw sample tiềm năng.

**Đáp án:** 300/15≈20 mẫu/series. Tổng ≈50.000×20=**1.000.000 vị trí mẫu**. Không có nghĩa engine đọc chính xác 1 triệu mẫu từ disk; biên range, data gaps và cache tạo sai lệch.

### 11.2. Bài 2 — kéo window từ 5m lên 1d

**Đề:** vẫn 50.000 series, 15s scrape. Tính vị trí mẫu của [1d] và tỷ lệ tăng.

**Đáp án:** 86.400/15=5.760 mẫu/series; 50.000×5.760=**288.000.000 vị trí mẫu**. Tỷ lệ vị trí mẫu so [5m] là **288 lần**. Đây là xấp xỉ input density, không phải CPU ratio.

### 11.3. Bài 3 — Instant query [30d]

**Đề:** query **sum(rate(http_requests_total[30d]))** qua /api/v1/query chỉ trả một sample. Có thể gọi là query nhẹ vì output O=1 không?

**Đáp án:** Không. Input vẫn có thể gồm rất nhiều raw Counter series và sample window 30 ngày, chạm nhiều TSDB blocks hoặc remote storage. Output cardinality không đại diện cho input work.

### 11.4. Bài 4 — số bước trong 6 giờ

**Đề:** query_range 6h step=30s có bao nhiêu evaluation timestamps nếu chia đều và gồm hai đầu?

**Đáp án:** floor(21.600/30)+1=**721**.

### 11.5. Bài 5 — đổi step từ 15s sang 1m

**Đề:** query_range 6h, step 15s có 1.441 points, step 1m có 361 points. Tỷ số?

**Đáp án:** 1.441/361≈**3,99 lần về số mốc**. Không khẳng định CPU/disk giảm đúng 3,99 lần vì engine tái sử dụng dữ liệu và cache; độ phân giải spike cũng thay đổi.

### 11.6. Bài 6 — regex khớp nhãn vắng

**Đề:** selector:

~~~promql
http_requests_total{job=~".*"}
~~~

có thể match series thiếu nhãn job không?

**Đáp án:** Có. Regex **.* ** khớp empty value; matcher này có thể không thu hẹp phạm vi như người viết tưởng. Muốn một job cụ thể, dùng **job="checkout"** khi tên job đúng.

### 11.7. Bài 7 — negative matcher

**Đề:** namespace!="sandbox" có thể bao gồm series không có label namespace?

**Đáp án:** Có. Nếu yêu cầu chỉ production, nên lọc một tập giá trị rõ ràng. Không dùng phủ định để âm thầm mở rộng S vào các môi trường mới.

### 11.8. Bài 8 — regex theo tên metric

**Đề:** có nên dùng **sum({__name__=~"http_.*"})** để tính số HTTP requests?

**Đáp án:** Không. Nó có thể trộn Counter, Gauge, Histogram bucket/sum và nhiều đơn vị không tương thích, vừa query rộng vừa trả đại lượng sai. Dùng tên Counter request chính xác, rate trước sum.

### 11.9. Bài 9 — topk và output limit

**Đề:** **topk(10, expensive_expression)** hoặc API **limit=10** có chắc chỉ đọc 10 series nguồn không?

**Đáp án:** Không. topk phải đánh giá candidates trước khi chọn top. API limit cắt output series, không phải cơ chế ngừng scan sau 10 input series.

### 11.10. Bài 10 — tính resolution subquery

**Đề:** [1h:15s] và [1h:1m] có gần bao nhiêu child timestamps?

**Đáp án:** 241 và 61 ở biên chia đều; tỷ lệ ≈**3,95 lần**. Các timestamps thực phụ thuộc alignment, không thể suy CPU theo tỷ lệ cố định đó.

### 11.11. Bài 11 — thiếu resolution trong subquery

**Đề:** nếu viết rate(metric[5m])[1h:] mà global evaluation_interval=15s, có mặc định lấy step=5m của Grafana không?

**Đáp án:** Không. Mặc định subquery resolution theo **global evaluation interval**, có thể xấp xỉ 15s; Grafana outer step không tự thay mặc định này. Ghi resolution rõ khi muốn kiểm soát.

### 11.12. Bài 12 — max(sum) và sum(max)

**Đề:** ở phút 1, instance A=10req/s, B=0; ở phút 2, A=0, B=10. Tính maximum total rate ở hai mốc và sum of per-instance maxima.

**Đáp án:**

~~~text
max(total tại phút 1 và 2) = max(10,10) = 10 req/s
sum(max A, max B)          = 10+10 = 20 req/s
~~~

Hai cách không tương đương vì peaks không đồng thời. Không di chuyển sum qua max để tối ưu mà đổi nghĩa.

### 11.13. Bài 13 — nested subquery

**Đề:** inner [1h:1m] có khoảng 61 timestamps, outer [1d:5m] khoảng 289 timestamps. Tích child-position thô và giới hạn diễn giải?

**Đáp án:** 61×289=**17.629** cặp vị trí logic. Không suy 17.629 lần disk read; cửa sổ chồng lặp và engine có thể materialize/reuse.

### 11.14. Bài 14 — output series của nested query

**Đề:** inner expression sau sum by(service) trả 200 service series; ở một outer step có 61 inner timestamps, và toàn dải có 289 outer timestamps. Tính intermediate positions theo mô hình không reuse.

**Đáp án:**

~~~text
200×61=12.200 output values/outer step
12.200×289=3.525.800 logical repeated uses
~~~

Đây không phải unique raw samples hay peak RAM thực.

### 11.15. Bài 15 — rate trước sum

**Đề:** hai Counter instances có reset độc lập. Có thể thay sum(rate(counter[5m])) bằng rate của tổng Counter để giảm work không?

**Đáp án:** Không coi là phép biến đổi tương đương. Rate theo từng Counter phát hiện reset riêng; rate sau khi cộng Counter có thể thấy tổng giảm/tăng lẫn lộn và cho kết quả sai.

### 11.16. Bài 16 — SLO weighted ratio

**Đề:** giờ A 10 requests, 2 lỗi; giờ B 990 requests, 9 lỗi. Tỷ lệ lỗi toàn bộ là bao nhiêu?

**Đáp án:** (2+9)/(10+990)=**1,1%**. Trung bình (20%+0,909...%)/2≈**10,45%** là một đại lượng khác. Không dùng avg_of_ratios để “tối ưu” SLO 30 ngày.

### 11.17. Bài 17 — stats logic và disk IO

**Đề:** totalQueryableSamples=8 triệu, samplesRead=2 triệu trong query stats. Có thể nói ổ đĩa đã đọc đúng 2 triệu samples không?

**Đáp án:** Không. SamplesRead là số đơn vị sample evaluator đọc theo quy tắc thống kê, không đại diện trực tiếp cho physical disk IO; cache, chunk decoding, mmap và remote read có ảnh hưởng.

### 11.18. Bài 18 — query-cost estimate

**Đề:** query_cost báo estimate.samplesRead=2 triệu. Có chắc actual không vượt 2 triệu, nên bỏ timeout được không?

**Đáp án:** Không. Estimate có thể over/underestimate; chỉ cung cấp thông tin. Dùng timeout, concurrency/resource budgets và đo actual khi cần.

### 11.19. Bài 19 — per-request limits và API limit

**Đề:** muốn ngăn query quét quá nhiều samples, nên dùng **limit=100** hay **max_samples_read**?

**Đáp án:** **limit** chỉ cắt output series. **max_samples_read** liên quan enforcement actual samples read **chỉ ở phiên bản hỗ trợ query-cost khi feature bật**, và chỉ hạ trần operator. Nếu không bật, phải dùng giới hạn query engine/timeout phù hợp và tối ưu expression.

### 11.20. Bài 20 — query-cost limits và alerting

**Đề:** operator đặt query_max_samples_read rất thấp để ngăn Grafana query nặng. Alerting/recording rules có bị ảnh hưởng?

**Đáp án:** Có thể có khi feature query-cost được bật: những rules vượt limit **không đánh giá thành công**. Phải kiểm thử query workload gồm alerting/recording rules trước khi thay production limits.

### 11.21. Bài 21 — Grafana $__rate_interval

**Đề:** cùng editor PromQL nhưng panel A resolved rate([1m]), panel B resolved rate([5m]), cả hai ở T=12:00. Chúng có bắt buộc trả cùng requests/s không?

**Đáp án:** Không. Cửa sổ Counter khác nhau, nên độ làm mượt và dữ liệu ảnh hưởng khác nhau. Để benchmark, dùng exact resolved PromQL từ Query inspector.

### 11.22. Bài 22 — rule materialization có miễn phí không?

**Đề:** một heavy query chỉ được chạy một lần mỗi tuần. Có nên recording rule chạy mỗi 15 giây để “tối ưu CPU” không?

**Đáp án:** Chưa có căn cứ, thường không hòa vốn CPU. Rule chạy đều dù không ai dùng, đồng thời ghi thêm series/samples và có thể remote write. Đo số lượt reuse, cost eval, storage và correctness trước khi quyết định.

### 11.23. Bài 23 — native histogram

**Đề:** hai truy vấn cùng matched 1000 series và 100 samples/series, một dùng floats, một dùng native histogram samples. Có thể kết luận RAM như nhau không?

**Đáp án:** Không. Native histogram sample chứa buckets/metadata và được query stats quy đổi theo kích thước bộ nhớ; số series/samples đơn thuần chưa đủ.

### 11.24. Tiêu chí hoàn thành

Người học đạt yêu cầu khi có thể tính S×W/s, query_range E, subquery resolution và nested logical positions; chỉ ra trường hợp broad matcher làm query rộng/sai; đọc query stats đúng nghĩa; giải thích sự khác biệt query-cost feature; và chọn tối ưu **không làm sai reset, SLO, labels, đơn vị hay khả năng phát hiện spike**.


## 12. Checklist triển khai và tài liệu tham khảo

### 12.1. Checklist khi một PromQL query chậm

**Xác định nhu cầu**

- [ ] Đã viết rõ metric nghiệp vụ, đơn vị, labels và population cần tính?
- [ ] Có xác định request hỏi **instant value**, trend hay kết quả tổng kỳ?
- [ ] Có giữ time range và evaluation timestamps cố định khi so before/after?
- [ ] Có xác minh cùng datasource/backend/tenant/HA dedup khi đo?

**Kiểm soát đầu vào**

- [ ] Selector có tên metric chính xác thay vì regex match nhiều metric families?
- [ ] Exact job/service/environment/cluster labels được dùng đúng phạm vi?
- [ ] Đã xem tác động của **job=~".*"**, negative matchers và labels vắng?
- [ ] Đã đo active series và xem historical churn cho query window dài?
- [ ] Có bảo đảm metric source không chứa nhãn vô hạn như request_id/raw URL?
- [ ] Có kiểm tra float vs native histogram sample types?

**Kiểm soát thời gian**

- [ ] Range selector W đủ cho thống kê nhưng không dài vô lý?
- [ ] Outer query_range start/end/step hợp với độ phân giải cần quan sát?
- [ ] Với mỗi subquery đã ghi rõ **[range:resolution]**?
- [ ] Không vô tình dùng global evaluation interval làm subquery resolution quá dày?
- [ ] Đã tính số child steps và nhận ra nested subquery có thể mở rộng mạnh?
- [ ] Có kiểm tra thay resolution có thể bỏ peak hoặc thay quantiles?
- [ ] Không đồng nhất step, scrape interval, rate window và rule interval?

**Bảo toàn correctness**

- [ ] Counter đã **rate trước sum**?
- [ ] Không hoán đổi max(sum()) với sum(max()) khi các đỉnh không cùng T?
- [ ] Có giữ numerator/denominator có trọng số đúng cho SLO?
- [ ] Có xử lý missing data, staleness, denominator=0 và Counter resets?
- [ ] Không dùng một recording rate metric như Counter raw?
- [ ] Có giữ các nhãn cách ly cluster/environment/tenant?
- [ ] Có đảm bảo retention đủ cho báo cáo dài hạn?
- [ ] Đã thử với dữ liệu có spike, deployment churn và target mất scrape?

**Đo và bảo vệ hạ tầng**

- [ ] Có baseline query duration, queue wait, matched S, output O?
- [ ] Đã lấy **stats=all** và xem totalQueryableSamples/samplesRead/peakSamples khi có?
- [ ] Không diễn giải logical samples hay samplesRead như physical disk IO bytes?
- [ ] Nếu dùng query log, có bảo vệ dữ liệu nhạy cảm và log rotation?
- [ ] Nếu dùng query-cost, đã xác minh **phiên bản và feature flag**?
- [ ] Đã hiểu estimate không phải actual cost và estimation tự có overhead?
- [ ] Có đặt timeout/concurrency/sample budgets phù hợp?
- [ ] Đã kiểm tra tác động của resource limits tới recording/alerting rules?
- [ ] Không dùng API **limit** hoặc PromQL **topk** như một cơ chế quét ít raw samples?
- [ ] Có đo trên backend thật của Grafana, xem cache cold/warm và remote fanout?
- [ ] Có quan sát query errors, HTTP 422 cost_limit, 503 timeout và missed rules?
- [ ] Đã có rollback và kiểm tra numeric correctness sau tối ưu?

### 12.2. Bảng tổng kết nguyên nhân, dấu hiệu, hướng xử lý

| Yếu tố làm query nặng | Dấu hiệu | Can thiệp ưu tiên | Rủi ro khi chỉnh |
|---|---|---|---|
| **Long window W** | [30d] trên Counter nhiều series | Thu hẹp W nếu nghiệp vụ cho phép; backend dài hạn/precompute | SLO/trend thay nghĩa |
| **Broad matcher S** | __name__ regex, negative label, thiếu cluster | Selector chính xác, sửa instrumentation cardinality | Lọc mất population |
| **Outer evaluation steps E** | query_range rất dài với step nhỏ | Tăng step đúng độ phân giải | Bỏ spikes |
| **Subquery resolution r** | [1d:15s] hoặc mặc định quá mịn | Ghi resolution tường minh, đo | Max/quantile thay đổi |
| **Nested subquery** | Nhiều range:resolution lồng nhau | Đơn giản hóa đúng nghĩa, precompute phần chung | Hoán đổi aggregation sai |
| **Large output O** | Nhiều series × points | Aggregation đúng cấp, hạn chế panel data | Mất nhãn cần debug |
| **Remote fanout** | Latency/network cao, cache miss | Xem datasource, caching/retention tiers | Khác backend/tenant |
| **High concurrency** | execQueueTime tăng | Refresh/query cadence, concurrency budgets | Tăng queue latency |
| **Rule load** | Evaluation duration/missed iterations tăng | Tối ưu expression và cadence có kiểm soát | Alert chậm hoặc sai |
| **Query-cost limits** | HTTP 422 cost_limit | Giảm S/W/E, chọn headroom đã kiểm thử | Rules cũng bị chặn |

### 12.3. Các công thức ghi nhớ

**Vị trí raw samples của một window (ước lượng float):**

\[
N_{\text{window}}\approx S\cdot \frac{W}{s}
\]

**Số mốc đánh giá outer range query khi chia đều:**

\[
E=\left\lfloor \frac{end-start}{step}\right\rfloor+1
\]

**Các vị trí subquery trong một range (mô hình gần đúng):**

\[
K\approx \frac{range}{resolution}
\]

**Số mẫu recording rule mới ghi mỗi ngày (nếu liên tục):**

\[
N_{\text{recorded/day}}\approx
N_{\text{output series}}\cdot \frac{86400}{evaluation\ interval}
\]

**Điều kiện:** đây là các phương trình sizing đầu tiên, **không phải CPU/RAM/disk IO models chính xác**. Overlap, caching, histograms, series churn, block/index layout, network backend và engine optimizations tác động mạnh tới số đo thật.

### 12.4. Tài liệu Prometheus chính thức

1. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): matchers, lookback/staleness, query_range vs instant, subquery syntax/resolution và cảnh báo query chậm.
2. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query/query_range, timeout, limit, stats=all, query-cost estimate/actual và cost-limit errors ở phiên bản hỗ trợ.
3. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, irate, avg/max/quantile_over_time, histogram-specific behavior.
4. [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): sum by/without, vector matching, aggregation và topk.
5. [Prometheus — Query log guide](https://prometheus.io/docs/guides/query-log/): query_log_file, query timings, log format, rotation và tự giám sát.
6. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): promql-per-step-stats, query-cost, phạm vi và sự phụ thuộc phiên bản.
7. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape/evaluation intervals, query_log_file và query_max_series/query_max_samples_read/query_max_duration khi được hỗ trợ.
8. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB head/WAL/chunks/index, retention, block compaction và bối cảnh query lịch sử.
9. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cadence, recording rule evaluation và giới hạn kết quả.
10. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): biểu thức alert, for và yêu cầu đánh giá ổn định.
11. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric name, labels và time series identity.
12. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): đơn vị metrics và thiết kế nhãn có kiểm soát cardinality.
13. [Prometheus — Subquery Support (official blog)](https://prometheus.io/blog/2019/01/28/subquery-support/): động cơ subquery, cú pháp và ví dụ nested, alignment độc lập, vấn đề hiệu năng.
14. [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): ví dụ practical PromQL aggregations và topk.

### 12.5. Tài liệu Grafana liên quan

15. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Range/Instant/Both, Min step, Query inspector.
16. [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): $__interval và $__rate_interval, liên hệ với scrape interval.
17. [Grafana — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): lấy resolved queries, timings và data trước/sau transformations khi phiên bản hỗ trợ.

**Lưu ý phiên bản:** các endpoint **/api/v1/query_cost**, **/api/v1/query_range_cost** và các trường **query_max_series/query_max_samples_read/query_max_duration** trong tài liệu mới yêu cầu **query-cost feature flag** và phiên bản Prometheus hỗ trợ. Tùy backend, chúng có thể hoàn toàn không tồn tại hoặc có schema khác. Các subquery và query functions cũng cần kiểm tra phiên bản, đặc biệt khi dùng native histograms hay tính năng thí nghiệm.

**Kết luận:** hiệu năng PromQL không thể suy chỉ từ số output series hoặc một lần đo latency. Truy vấn nặng thường là kết quả của **S quá lớn do matcher rộng, W quá dài, E quá dày hoặc nhiều tầng subquery**, cộng với IO/cache/remote và concurrency. Cách sửa đáng tin là **thu hẹp đúng population, chọn cửa sổ và độ phân giải có chủ đích, đo stats/cost thật, bảo toàn Counter reset và SLO semantics**, rồi mới materialize hoặc thay backend. Một query chạy nhanh nhưng mất dữ liệu quan trọng, bỏ spikes hay nhân đôi traffic không phải kết quả tối ưu thành công.
