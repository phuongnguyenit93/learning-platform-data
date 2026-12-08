# Gom nhóm và tính tổng, trung bình hoặc số lượng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **Group by** và các phép tổng hợp **Total/Sum**, **Mean/Average**, **Count** trong luồng biến đổi dữ liệu của Grafana.
- Chọn **khóa nhóm** phù hợp theo service, route, environment, cluster, instance, thời gian hoặc các thuộc tính log được phép sử dụng.
- Phân biệt **tổng số sự kiện**, **tốc độ sự kiện**, **trung bình**, **số hàng dữ liệu**, **số series** và **số đối tượng duy nhất**; không coi chúng là những đại lượng thay thế nhau.
- Tính tổng, trung bình và số lượng trên một bảng mẫu; kiểm tra kết quả bằng tay trước khi tin vào panel.
- Hiểu khi nào nên tổng hợp trực tiếp trong **PromQL/LogQL**, khi nào nên dùng transformation **Group by**, **Reduce** hoặc **Add field from calculation** của Grafana.
- Tránh lỗi **trung bình của các trung bình**, tính trung bình tỷ lệ lỗi không trọng số, cộng trùng sau Join, cộng các điểm rate như tổng request, và đánh đồng null với 0.
- Thiết kế Table, Bar chart, Stat và Time series có nhãn, đơn vị và phạm vi truy vấn đúng; liên kết kết quả tổng hợp tới Explore Prometheus, Loki và Tempo để điều tra.
- Kiểm tra chi phí, quyền, giá trị biến, dữ liệu bị thiếu và thứ tự transformations trước khi lưu hoặc provision dashboard.

## 1. Gom nhóm trả lời câu hỏi vận hành nào?

Trong Grafana, dữ liệu có thể chứa hàng trăm series metric hoặc hàng nghìn dòng log. Người trực thường không muốn đọc từng quan sát mà muốn hỏi:

1. **Tổng** số HTTP 5xx của từng service trong 30 phút là bao nhiêu?
2. **Trung bình** thời gian đáp ứng của các request theo route là bao nhiêu?
3. **Số lượng** instance được quan sát hoặc số log ERROR của từng service là bao nhiêu?
4. Những kết quả ấy có thể so sánh công bằng giữa production và staging không?

Gom nhóm giúp chuyển dữ liệu chi tiết sang một tập kết quả có cấu trúc phù hợp với quyết định. Nhưng ba phép tổng hợp tưởng như đơn giản có **ngữ nghĩa rất khác nhau**:

| Phép tính | Câu hỏi | Ví dụ đúng ngữ nghĩa |
| --- | --- | --- |
| **Total / Sum** | Cộng các giá trị của một đại lượng có thể cộng | Tổng HTTP 5xx theo service trong cùng cửa sổ |
| **Mean / Average** | Trung bình các giá trị quan sát hợp lệ | Trung bình độ trễ của các request, khi biết tổng độ trễ và số mẫu |
| **Count** | Đếm số phần tử/hàng/mẫu phù hợp với quy tắc | Số log lines khớp filter hoặc số series target hiện được quan sát |

**Một số Count không tự cho biết đó là đếm thứ gì.** Count của 4 hàng tổng hợp theo instance là 4 hàng, không phải 4 request. Tương tự, lấy Mean của bốn tỷ lệ lỗi theo instance không tự là tỷ lệ lỗi của cả service.

> Nguyên tắc: **Đặt tên đúng đối tượng được nhóm, đại lượng được tính và khoảng thời gian.** Tên “Tổng lỗi” chưa đủ; “Tổng HTTP 5xx của checkout trong 30 phút” rõ hơn rất nhiều.

## 2. Hình dung Group by: khóa nhóm và trường tính toán

**Khóa nhóm** là một hay nhiều fields dùng để xác định các quan sát thuộc cùng một nhóm. Chẳng hạn:

- `service`: cộng tất cả routes/instances của một dịch vụ.
- `service + route`: giữ từng route bên trong từng dịch vụ.
- `environment + cluster + service`: không trộn service có tên giống nhau ở các môi trường hoặc cụm.
- `service_name + level`: đếm log lines theo service và mức log, nếu các trường đó có thật.

Khi thực hiện Group by trên bảng:

~~~text
Input rows
   │
   ├── Group key: environment, service
   ├── Aggregate numeric field A: Total
   ├── Aggregate numeric field B: Mean
   └── Aggregate field C: Count
   │
   ▼
Output: một hàng hoặc một nhóm kết quả cho mỗi khóa distinct
~~~

Số hàng đầu ra thường giảm khi nhiều hàng có cùng key. Nhưng nếu khóa chứa `request_id` riêng cho từng request, mỗi hàng gần như vẫn là một nhóm riêng: phép tổng hợp không làm dữ liệu nhỏ đi.

### 2.1. Sơ đồ luồng trong Grafana

~~~mermaid
flowchart TD
    A["Prometheus / Loki / nguồn tương thích"] --> B["Query A, B, C..."]
    B --> C["Data frames: fields, labels, values, time"]
    C --> D["Chuẩn hóa fields / Join khi thật sự cần"]
    D --> E["Group by theo khóa được chọn"]
    E --> F["Total, Mean, Count..."]
    F --> G["Add field from calculation nếu cần ratio"]
    G --> H["Organize fields / field overrides"]
    H --> I["Table, Bar chart, Stat, Time series"]
    I --> J["Explore metrics → logs → traces"]
~~~

Đây là sơ đồ khái niệm. Trong thực tế, nhiều phép tổng hợp nên được thực hiện ngay ở backend để tránh chuyển số lượng lớn chuỗi/dòng vào Grafana. Transformations và kiểu dữ liệu được hỗ trợ phụ thuộc phiên bản và data source plugin.

### 2.2. Chọn nhóm chưa đủ, còn phải chọn phép tính

Nếu chọn `service` làm khóa, Grafana không tự biết cột `latency_seconds` cần Sum, Mean hay Max. Người thiết kế phải quyết định theo ngữ nghĩa:

| Trường | Có nên cộng? | Có nên trung bình? | Khi nào đếm? |
| --- | --- | --- | --- |
| `http_5xx_count` trong cùng cửa sổ, các phần không chồng lấn | Có | Hiếm khi có ích | Đếm số hàng **khác** đếm sự kiện |
| `requests_per_second` cùng thời điểm giữa các instance không đếm trùng | Có, cho tổng requests/s | Có nếu cần tốc độ trung bình mỗi instance | Count cho số series được quan sát |
| `latency_seconds` của từng request | Có để tính tổng độ trễ | Có để tính mean latency | Đếm số request có latency mẫu |
| `p95_latency_seconds` theo instance | Không cộng percentile | Không dùng mean p95 để suy p95 chung | Count chỉ cho số series p95 |
| `up` của Prometheus | Cộng 1/0 để đếm targets có scrape thành công trong tập hiện diện | Trung bình có thể là tỷ phần targets scrape thành công trong tập hiện diện | Count cả series 0 và 1 nếu field được đếm |
| `trace_id` | Không | Không | Đếm ID xuất hiện hay distinct IDs là hai câu hỏi khác |

## 3. Bộ dữ liệu mẫu: checkout và payment

Để tính được bằng tay, giả sử hệ thống xuất một bảng đã được tổng hợp theo **service, route và pod** cho **cùng một khoảng 30 phút**. Mỗi hàng chứa bốn phép đo:

- `requests`: số requests ước tính trong cửa sổ.
- `http_5xx`: số requests có mã HTTP 5xx trong cùng cửa sổ.
- `latency_sum_seconds`: tổng thời gian xử lý của các requests có quan sát latency, đơn vị giây.
- `latency_count`: số quan sát latency tương ứng với tổng độ trễ.

| service | route | pod | requests | http_5xx | latency_sum_seconds | latency_count |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| checkout | /cart | a | 1.200 | 12 | 240 | 1.200 |
| checkout | /cart | b | 800 | 8 | 200 | 800 |
| checkout | /pay | a | 500 | 25 | 250 | 500 |
| checkout | /pay | b | 100 | 10 | 70 | 100 |
| payment | /charge | a | 400 | 20 | 360 | 400 |
| payment | /charge | b | 100 | 10 | 140 | 100 |

**Toàn bộ số liệu là giả định để học phép tính, không phải telemetry thật.** Dữ liệu đã được dựng với các phần không chồng lấn. Trong production phải xác minh rằng mỗi request không được đếm lại ở nhiều replicas, exporters, services hoặc các span/log khác nhau.

### 3.1. Gom theo service và tính Total

Gom theo `service`, cộng lần lượt bốn cột số:

| service | Total requests | Total HTTP 5xx | Total latency (s) | Total latency samples |
| --- | ---: | ---: | ---: | ---: |
| checkout | 2.600 | 55 | 760 | 2.600 |
| payment | 500 | 30 | 500 | 500 |

Kiểm chứng:

~~~text
checkout requests = 1200 + 800 + 500 + 100 = 2600
checkout HTTP 5xx =   12 +   8 +  25 +  10 =   55
checkout latency  =  240 + 200 + 250 +  70 =  760 giây

payment requests  = 400 + 100 = 500
payment HTTP 5xx  =  20 +  10 =  30
payment latency   = 360 + 140 = 500 giây
~~~

Nhờ giữ khóa `service`, kết quả vẫn phân biệt được hai dịch vụ; nếu **không chọn khóa**, phép Total có thể cho ra tổng chung 3.100 requests và 85 HTTP 5xx, nhưng không còn biết nguồn gốc theo service.

### 3.2. Gom theo service + route

Nếu cần khoanh vùng route checkout có lỗi:

| service | route | Total requests | Total HTTP 5xx |
| --- | --- | ---: | ---: |
| checkout | /cart | 2.000 | 20 |
| checkout | /pay | 600 | 35 |
| payment | /charge | 500 | 30 |

Ở ví dụ này, `/pay` có **ít requests hơn /cart** nhưng lại có **nhiều HTTP 5xx hơn**. Khi điều tra, nên tính cả tỷ lệ lỗi để không chỉ nhìn số lượng tuyệt đối.

### 3.3. Đừng gộp nhầm route cùng tên ở nhiều services

Nếu checkout và payment đều có `/health`, Group by chỉ theo `route` sẽ gộp hai dịch vụ vào một hàng. Để so từng route bên trong service, dùng khóa kép `service + route`.

Tương tự, `namespace=default` có thể tồn tại ở nhiều cluster. Nếu câu hỏi yêu cầu mỗi cluster, nên giữ `cluster` trong nhóm hoặc hạn chế scope ở query. Chọn khóa nhóm là một quyết định **nghiệp vụ**, không chỉ là thao tác chọn cột.

## 4. Total / Sum: chỉ cộng các đại lượng có thể cộng

**Total** cộng các giá trị trong từng nhóm. Trong Grafana, tên calculation có thể hiển thị là **Total**, **Sum** hoặc tên tương đương tùy chế độ/phiên bản; cần xem đúng khả năng của transformation.

Ví dụ hai instance của checkout đo:

~~~text
api-1: 50 requests/s
api-2: 70 requests/s
----------------------
Tổng: 120 requests/s
~~~

Phép cộng hợp lý nếu chúng đại diện cho hai phần lưu lượng **không bị đếm trùng**, cùng thời điểm/cửa sổ tính và cùng đơn vị.

### 4.1. Tổng theo đối tượng khác tổng theo thời gian

Giả sử một chuỗi có ba điểm:

~~~text
14:00 → 50 requests/s
14:01 → 70 requests/s
14:02 → 60 requests/s
~~~

Cộng ba số được **180 (tổng các mẫu tốc độ)**, không thể tự gọi là **180 requests**. Muốn tính số requests trong một khoảng, phải dùng semantics counter/tích phân theo thời gian.

Với Prometheus counter `http_requests_total`:

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      service=~"checkout|payment"
    }[30m]
  )
)
~~~

`increase` ước lượng mức tăng counter trong cửa sổ, có xử lý resets và ngoại suy ở biên; kết quả có thể là số thập phân. `sum by (service)` cộng kết quả của những series khác labels còn lại theo service.

Với dashboard có thể thay đổi time range, dùng macro Grafana khi phù hợp:

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__range]
  )
)
~~~

Macro `$__range` phải được Grafana nội suy; muốn một giá trị cho toàn khung, cân nhắc **Instant query** và kiểm tra dạng kết quả thực. Một query Range có thể đánh giá cửa sổ tăng nhiều lần theo từng timestamp, không phải một bảng tổng kết duy nhất.

### 4.2. Cộng theo chiều nào?

| Ý định | Ví dụ | Đơn vị kết quả |
| --- | --- | --- |
| Cộng request-rate giữa các pod ở cùng thời điểm | `sum by (service)(rate(...))` | requests/s |
| Cộng số request trong 30 phút giữa các pod | `sum by (service)(increase(...[30m]))` | số requests ước tính |
| Cộng byte đã gửi theo interfaces không trùng | `sum by (host)(...)` theo dữ liệu thích hợp | bytes hoặc bytes/s |
| Cộng thời lượng của spans lồng nhau | Thường **không đúng** để suy latency end-to-end | Có thể đếm trùng thời gian |
| Cộng p95 latency của hai pods | **Không có ý nghĩa** làm p95 service | Percentile không cộng được |

### 4.3. Tránh đếm trùng khi backend có bản sao

Một hệ thống có thể scrape cùng metric từ các replicas hoặc thu log/traces với duplication. Nếu một request được tính hai lần ở hai series, Total cũng tăng gấp đôi. Trước khi Sum, xác minh:

1. Metric là counter/gauge đúng nghĩa và được instrument ở điểm nào.
2. Các labels có phân biệt **nguồn độc lập** hay hai bản sao của cùng một nguồn.
3. Có lớp HA/deduplication hoặc remote write nào cần xem xét không.
4. Query đã chọn đúng tenant, environment, cluster, service.
5. Phép cộng có đang trộn success/error subsets chồng lấn không.

**Tổng đúng về phép toán có thể vẫn sai về số liệu nghiệp vụ nếu đầu vào bị trùng.**

## 5. Mean / Average: trung bình của những gì?

**Mean** thường là tổng các giá trị được tính chia cho số giá trị tham gia phép tính. Nhưng “trung bình theo service” cần nêu rõ **đơn vị quan sát**:

- Trung bình latency của **các requests**?
- Trung bình latency của **các pods**?
- Trung bình các **mốc thời gian** trên đồ thị?
- Trung bình tỷ lệ lỗi của **các routes**?

Những lựa chọn này có thể tạo ra kết quả rất khác nhau.

### 5.1. Trung bình đơn giản giữa các quan sát ngang trọng số

Nếu bốn request thực có latency:

~~~text
0.10 s, 0.20 s, 0.30 s, 0.40 s
Mean = (0.10 + 0.20 + 0.30 + 0.40) / 4 = 0.25 s
~~~

Đây là trung bình đúng vì bốn số đại diện cho bốn request riêng biệt có cùng trọng số. Nếu dữ liệu chỉ chứa **trung bình từng pod**, một pod xử lý 10 requests và pod kia xử lý 10.000 requests, trung bình hai mean pod không tự là mean latency toàn service.

### 5.2. Trung bình có trọng số theo số mẫu

Với bảng dữ liệu ở mục 3:

\[
\text{Mean latency} =
\frac{\sum \text{latency\_sum\_seconds}}{\sum \text{latency\_count}}
\]

Checkout:

~~~text
760 seconds / 2600 samples = 0.292307... seconds
                           ≈ 292.3 milliseconds
~~~

Payment:

~~~text
500 seconds / 500 samples = 1.0 seconds
~~~

Đây là cách phù hợp để tính **trung bình latency chung** nếu hai bộ `sum` và `count` bao phủ cùng các request quan sát và không đếm trùng. Khi nguồn có số lần quan sát khác tổng HTTP requests, dùng **latency_count** làm mẫu số, không tự thay bằng requests count.

### 5.3. Trung bình của các trung bình có thể sai

Giả sử hai pods có:

| Pod | Số latency samples | Latency trung bình |
| --- | ---: | ---: |
| a | 100 | 100 ms |
| b | 900 | 300 ms |

Trung bình hai pod means:

~~~text
(100 + 300) / 2 = 200 ms
~~~

Nhưng mean của **1.000 requests**:

~~~text
(100 × 100 + 900 × 300) / (100 + 900)
= 280 ms
~~~

Nếu mục tiêu là mean latency của tất cả requests, **280 ms** mới phù hợp trong ví dụ. Mean theo hai pods ngang trọng số 200 ms trả lời một câu hỏi khác: “Trung bình của hai pod means”.

### 5.4. Đừng tính trung bình các percentile

Một pod có p95 = 200 ms, pod khác p95 = 600 ms. Phép tính `(200 + 600)/2 = 400 ms` **không phải p95 chung của service**. Percentile không có tính chất cộng hay trung bình đơn giản.

Với Prometheus classic histogram, p95 chung cần dựa trên **phân phối/buckets đã tổng hợp đúng**:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
~~~

Ví dụ áp dụng cho **classic histogram bucket metric** với nhãn `le`. Native histograms hoặc nguồn khác có cách truy vấn riêng; không giả định mọi hệ thống có tên metric như trên. Kiểm chứng unit seconds và cách group theo service.

## 6. Vì sao trung bình tỷ lệ lỗi cũng có thể sai?

Với dữ liệu checkout tại mục 3:

| Pod/route | Requests | HTTP 5xx | Tỷ lệ lỗi riêng |
| --- | ---: | ---: | ---: |
| /cart – a | 1.200 | 12 | 1% |
| /cart – b | 800 | 8 | 1% |
| /pay – a | 500 | 25 | 5% |
| /pay – b | 100 | 10 | 10% |

Nếu một Group by theo `service` lấy **Mean** của bốn tỷ lệ phần trăm:

~~~text
(1% + 1% + 5% + 10%) / 4 = 4.25%
~~~

Nhưng tỷ lệ lỗi trên **tất cả requests checkout** là:

~~~text
Total errors / Total requests × 100
= 55 / 2600 × 100
≈ 2.115%
~~~

Hai kết quả khác nhau vì bốn pods/routes có **trọng số traffic khác nhau**. Phép Mean của rates trả lời “trung bình tỷ lệ lỗi theo bốn nhóm ngang trọng số”, không phải “tỷ lệ request lỗi của service”.

### 6.1. Cách tính đúng nếu muốn tỷ lệ trên tất cả requests

Trong Grafana:

1. Group by `service`.
2. Tính **Total** của `http_5xx`.
3. Tính **Total** của `requests`.
4. Tạo field mới bằng `100 × Total 5xx / Total requests`.
5. Kiểm tra mẫu số, null và unit percent 0–100.

Với PromQL counter:

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{environment="production"}[$__rate_interval]
  )
)
~~~

Hai phía phải có **cùng khung thời gian, scope và nhãn grouping**. Đối với 5xx, những series không được phát khi không có lỗi có thể khiến kết quả thiếu; không tự xem thiếu series là 0% khi chưa xác minh cách instrument và ngữ nghĩa.

### 6.2. Khi nào Mean của percentages là điều được hỏi?

Nếu câu hỏi thực sự là **“Một pod trung bình có error rate bao nhiêu, coi mỗi pod ngang trọng số?”**, Mean theo pod có thể có ý nghĩa. Nhưng phải đặt tên rõ, đồng thời biết pod ít traffic có sức ảnh hưởng ngang pod nhiều traffic trong phép tính ấy.

Đừng đặt title “Tỷ lệ lỗi toàn service (%)” cho Mean của các pod percentages khi chưa dùng trọng số.

## 7. Count: đếm hàng, đếm mẫu hay đếm sự kiện?

**Count** đặc biệt dễ nhầm vì có nhiều tầng dữ liệu:

1. **Count rows/values** của một field trong Table sau transformations.
2. **Count series** trong một instant vector Prometheus.
3. **Count samples** có mặt trong một range-vector.
4. **Count log lines** khớp LogQL trong cửa sổ.
5. **Count distinct entities** như user IDs hoặc trace IDs, cần logic loại trùng riêng.
6. **Count requests** từ counter tăng theo thời gian, **không giống** các số đếm trên.

### 7.1. Ví dụ Count trong bảng đã tổng hợp theo pod

Bảng mục 3 có:

~~~text
checkout: 4 hàng pod/route
payment:  2 hàng pod/route
~~~

Nếu Group by `service` rồi Count các giá trị hợp lệ của cột `pod` theo cấu trúc đã có, kết quả có thể là:

| service | Count các hàng có pod | Tổng requests |
| --- | ---: | ---: |
| checkout | 4 | 2.600 |
| payment | 2 | 500 |

**4 không phải bốn pod duy nhất:** `pod="a"` và `pod="b"` xuất hiện ở hai routes. Nếu mục tiêu là **số pod riêng biệt** mỗi service, phải dùng định nghĩa distinct keys và công cụ hỗ trợ distinct count hoặc một truy vấn riêng có danh sách pod duy nhất.

Count của một field có thể chịu ảnh hưởng **null/non-null và reducer** theo phiên bản. Luôn thử với bảng có null để biết chính xác loại giá trị nào được tính.

### 7.2. Count rows sau Join có thể bị nhân

Giả sử Query A có 3 service keys, Query B có hai hàng cho cùng service vì còn label `route`. Join chỉ theo `service` có thể tạo nhiều hàng cho một service. Count sau Join sẽ đếm **các hàng đã ghép**, không còn đơn giản là số đối tượng ban đầu.

Muốn đếm đối tượng duy nhất, phải xác định khóa và deduplicate/group ở đúng cấp. Không đặt tên “Số services” nếu Count thực ra đang đếm `service × route × status` rows.

### 7.3. Count trên Prometheus

~~~promql
count by (job) (
  up{environment="production"}
)
~~~

Đây là **số series `up` hiện diện** theo job trong kết quả truy vấn, bao gồm cả series có giá trị `up=0` nếu có. Nó **không phải số request**, và không tự phát hiện target mong đợi đã biến mất khỏi service discovery.

Để đếm các series đang có giá trị `up=1`:

~~~promql
count by (job) (
  up{environment="production"} == 1
)
~~~

Phép so sánh không dùng `bool` chỉ giữ những samples thỏa điều kiện; khi không có kết quả phù hợp, output có thể **không có series**, không nhất thiết trả một hàng với 0.

Muốn đếm **số mẫu** của một target trong 5 phút:

~~~promql
count_over_time(
  up{job="checkout",instance="api-1:9090"}[5m]
)
~~~

Hàm này đếm mẫu hiện diện, gồm cả mẫu `up=0`. Nó không cho biết bao nhiêu lần scrape thành công trừ khi có phép lọc tính đúng ngữ nghĩa.

### 7.4. Count không mặc định là distinct count

Một field `trace_id` có:

~~~text
trace-a
trace-a
trace-b
trace-c
trace-c
~~~

Count các dòng là **5**, trong khi số ID khác nhau là **3**. Ngay cả 3 trace IDs cũng chưa chắc đại diện cho ba request độc lập nếu một trace chứa nhiều requests hoặc instrumentation/sampling tạo quan hệ khác.

Khi muốn “số request duy nhất”, cần một **định nghĩa request ID ổn định, phạm vi và cơ chế deduplication** ở dữ liệu, không chỉ đổi calculation từ Total thành Count.

## 8. Cấu hình Group by transformation trong Grafana

Grafana có transformation **Group by** phù hợp khi dữ liệu đầu ra dạng bảng có một hay nhiều trường định danh nhóm và các trường cần tính toán. Tên menu và danh sách calculations phụ thuộc phiên bản Grafana và data frame.

Quy trình khái niệm:

1. Mở panel editor và kiểm tra query trả Table/data frame đúng cấu trúc.
2. Vào **Transformations**, thêm **Group by**.
3. Đối với các trường `environment`, `service` hoặc `route` cần giữ, chọn chế độ **Group by**.
4. Với field số `requests`, chọn calculation **Total/Sum** theo tùy chọn hiện có.
5. Với `http_5xx`, chọn **Total/Sum**.
6. Với trường cần kiểm tra số quan sát, chọn **Count** và ghi rõ field được đếm.
7. Nếu muốn tính trung bình, chọn **Mean/Average** cho trường có ngữ nghĩa phù hợp, hoặc ưu tiên sum/count có trọng số.
8. Xem output **sau Group by**, kiểm tra số hàng, keys, field names và giá trị bằng tay.
9. Nếu cần ratio, thêm **Add field from calculation** ở bước tiếp theo.
10. Dùng **Organize fields** hoặc overrides để đổi tên/đơn vị sau khi tính đúng.
11. Lưu dashboard khi các lựa chọn single/multi/All, null và các time ranges quan trọng đều đã được thử.

### 8.1. Ví dụ từ bảng gốc đến bảng tóm tắt

~~~text
Input:
  service | route | pod | requests | http_5xx | latency_sum_seconds | latency_count

Group by:
  service               → Group by
  requests              → Total
  http_5xx              → Total
  latency_sum_seconds   → Total
  latency_count         → Total
  pod                   → Count (nếu muốn biết số dòng có pod)

Then calculate:
  error_rate_percent    = 100 × Total(http_5xx) / Total(requests)
  mean_latency_seconds  = Total(latency_sum_seconds) / Total(latency_count)

Finally:
  Organize fields / Unit / Display name
~~~

Kết quả mong đợi ở ví dụ:

| Service | Requests | 5xx | Error rate (%) | Mean latency (ms) |
| --- | ---: | ---: | ---: | ---: |
| checkout | 2.600 | 55 | ≈2,115 | ≈292,3 |
| payment | 500 | 30 | 6,0 | 1.000 |

Giá trị được làm tròn **cho trình bày**; nội bộ nên giữ đủ độ chính xác trong phép tính. Không dùng cột mean latency tính từ trung bình các mean pod nếu mẫu có trọng số khác nhau.

### 8.2. Group by không phải Join

**Group by** gom các hàng cùng key trong một tập kết quả và áp phép tổng hợp. **Join by field** kết hợp các data frames/bảng khác nhau theo khóa.

Nếu Query A trả requests, Query B trả errors:

~~~text
Query A (service, requests) ---\
                               Join on service --> (service, requests, errors)
Query B (service, errors) -----/                         |
                                                    Group/Calculate
~~~

Hoặc có thể **tổng hợp ở từng backend query trước**, rồi Join hai bảng đã có một hàng mỗi service. Quy trình nào tốt hơn phụ thuộc shape data và tránh many-to-many duplication.

### 8.3. Có thể không cần Group by transformation

Nếu PromQL đã trả:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

thì phép nhóm theo service đã được Prometheus thực hiện. Thêm Group by trên cùng kết quả có thể dư thừa hoặc sai nếu nó giảm những điểm thời gian thành một số không đúng mục tiêu.

**Chỉ thêm transformation khi đầu ra thực sự cần biến đổi thêm để đáp ứng panel.**

## 9. Khi nào Group by trên backend tốt hơn Group by trong Grafana?

Một quyết định quan trọng là **đưa phép nhóm xuống nơi có dữ liệu** hay chờ Grafana nhận dữ liệu chi tiết rồi mới nhóm.

| Tiêu chí | Tổng hợp bằng PromQL/LogQL/backend | Group by transformation trong Grafana |
| --- | --- | --- |
| Lượng dữ liệu truyền về | Thường có thể giảm trước khi gửi | Có thể phải gửi nhiều series/rows trước |
| Biểu thức | Dùng ngôn ngữ nguồn, giàu ngữ nghĩa thời gian | Dễ thao tác trên data frames đã nhận |
| Kết hợp nhiều data sources | Thường phải tách truy vấn theo backend | Có thể biến đổi/ghép frames trong một panel |
| Chi phí | Backend tính toán và dùng chỉ mục/cơ chế của nguồn | Grafana/browser xử lý phần hậu kỳ theo phiên bản |
| Kiểm tra | Explore và query inspector | Debug transformations, inspect input/output |
| Rủi ro | Grouping sai labels; query nặng | Join/filter/range reduction sai; cardinality lớn |

### 9.1. Ưu tiên backend khi cần tổng hợp lượng lớn metrics

Nếu Prometheus có 200.000 series thô nhưng dashboard chỉ cần requests/s theo 10 services, query `sum by (service)(rate(...))` thường hợp lý hơn việc tải hàng trăm nghìn series về Grafana rồi Group by.

Không đồng nghĩa mọi phép tính luôn phải nằm ở backend: khi cần tạo một Table từ vài query hoặc enrich vài fields nhỏ, transformations có thể là giải pháp rõ ràng và tiện bảo trì.

### 9.2. Group by trên dữ liệu logs cần cẩn trọng

Nếu dùng Loki tìm hàng nghìn log lines rồi đếm theo service ở Grafana, kết quả có thể chịu giới hạn **log line limit**, phân trang, retention hoặc search bounds. Vì vậy Count trong panel **không nhất thiết đại diện tổng số log lines** trong cả khoảng.

Khi cần metric **số dòng log theo thời gian** và backend hỗ trợ, cân nhắc LogQL metric query với `count_over_time` rồi `sum by (...)`. Nhưng đó vẫn chỉ là số dòng log khớp query, không phải số requests.

### 9.3. Không dùng Group by để thay cơ chế phân quyền

Việc biến đổi hoặc ẩn dữ liệu sau khi backend đã trả về không phải là biện pháp bảo mật. Nếu query trả logs/trace IDs nhạy cảm, dữ liệu có thể vẫn tồn tại trong response hoặc inspection. Phải áp **authorization và tenant isolation** tại Grafana/data source/backend.

## 10. Group by và Reduce: hai câu hỏi khác nhau

Các transformations dễ bị nhầm:

- **Group by:** tách kết quả thành các nhóm theo một hay nhiều khóa, rồi tính aggregate trong từng nhóm.
- **Reduce:** rút một hay nhiều series/fields có nhiều giá trị thành các giá trị tổng hợp theo calculation.

Ví dụ Time series:

~~~text
checkout requests/s:
14:00 = 100
14:01 = 150
14:02 = 120
~~~

Nếu Reduce bằng **Mean**, kết quả là khoảng `123,33 requests/s` trên **ba điểm đánh giá**, không phải số requests trong ba phút.

Nếu query trước đó trả **hai series** checkout/payment và dùng Group by trên nhãn service khi đã chuyển về bảng thích hợp, kết quả có thể là **một nhóm cho mỗi service**. Nhưng nếu không giữ trường Time đúng cách, ta có thể **làm mất hoàn toàn đường thời gian**.

### 10.1. Group by theo Time và Service

Khi cần nhiều series theo thời gian từ một bảng dạng dài:

| Time | service | requests_per_second |
| --- | --- | ---: |
| 14:00 | checkout | 100 |
| 14:00 | payment | 40 |
| 14:01 | checkout | 150 |
| 14:01 | payment | 65 |

Nếu nhóm **chỉ theo service**, rồi Mean, ta được:

~~~text
checkout → 125 requests/s trung bình trên hai mốc
payment  → 52.5 requests/s trung bình trên hai mốc
~~~

Nếu mục tiêu là Time series, cần **giữ chiều Time** hoặc dùng truy vấn backend trả series thời gian đúng hình dạng, không thu gọn mọi timestamps thành một điểm. Trường Time trong nhóm thường đòi hỏi timestamp alignment và output phù hợp visualization.

### 10.2. Mean theo thời gian không giống Mean theo requests

Mean của các điểm requests/s cách đều có thể ước lượng một tốc độ trung bình theo các mốc đánh giá, nhưng với khoảng thời gian không đều hoặc mất mẫu, nó không phải phép trung bình trọng số thời gian chính xác.

Nếu mục tiêu là **số request trong toàn khoảng**, dùng counter và `increase` phù hợp hoặc một phép tích phân được định nghĩa rõ; đừng dùng Total của các samples tốc độ với đơn vị “requests”.

## 11. Thực hành PromQL: tổng, trung bình và số lượng

PromQL có các toán tử tổng hợp `sum`, `avg`, `count`, `min`, `max` với `by` hoặc `without` ở nơi cú pháp cho phép. Cần phân biệt phép tổng hợp **giữa các series tại thời điểm đánh giá** với phép tính **trên các mẫu trong cửa sổ thời gian**.

### 11.1. Tổng requests/s theo service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Khi dashboard chọn checkout + payment, kết quả có thể có hai series nếu metrics tồn tại. Khi bỏ `by (service)`, kết quả có thể bị cộng thành một tổng của tập lựa chọn; **khác mục tiêu “theo từng service”**.

### 11.2. Số request lỗi trong toàn khoảng

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      service=~"${service:regex}",
      status=~"5.."
    }[$__range]
  )
)
~~~

Với một panel tóm tắt một giá trị mỗi service, hãy thử **Instant query** và kiểm tra kết quả tại điểm đánh giá. Cửa sổ `$__range` không phải giá trị cứng; khi dashboard đổi từ 15 phút sang 24 giờ, số requests ước tính thay đổi theo độ dài khoảng.

### 11.3. Trung bình gauge theo service: hiểu trọng số

Nếu một gauge `worker_queue_depth` được xuất theo instance, query:

~~~promql
avg by (service) (
  worker_queue_depth{
    environment="production"
  }
)
~~~

tính **trung bình giá trị gauge giữa các series instance hiện diện** tại thời điểm đánh giá, với mỗi series tham gia ngang trọng số theo cách của phép `avg`. Nó không tự cho trung bình thời gian, cũng không tự là giá trị trải nghiệm người dùng.

Nếu mục tiêu là **tổng queue depth** của mọi workers có hàng đợi độc lập, thường cần `sum by (service)` chứ không phải `avg`. Cần xác minh metric được instrument có cộng được không.

### 11.4. Trung bình gauge theo thời gian

~~~promql
avg_over_time(
  worker_queue_depth{
    environment="production",
    service="checkout"
  }[30m]
)
~~~

Đây là **trung bình các mẫu trong cửa sổ 30 phút của từng series**, không tự gộp giữa các instances. Sau đó có thể áp thêm `avg by (service)` hoặc `sum by (service)` nếu thật sự muốn, nhưng cần hiểu trọng số mẫu và ngữ nghĩa của phép gộp hai tầng.

### 11.5. Count series theo service

~~~promql
count by (service) (
  worker_queue_depth{
    environment="production"
  }
)
~~~

Đây là số series `worker_queue_depth` hiện diện trong kết quả theo service, không phải số tasks đã được xử lý. Nếu muốn đếm tasks hoàn thành, cần một **counter sự kiện** và `increase` hoặc biểu thức có định nghĩa tương ứng.

## 12. Thực hành LogQL: Group by và Count logs

Loki chứa log streams được xác định bằng labels. Nếu môi trường ghi nhãn `service_name` và `environment`, một LogQL metric query có thể đếm dòng log khớp:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "ERROR" [5m]
  )
)
~~~

Đơn vị là **số log lines chứa “ERROR” trong cửa sổ 5 phút**, tính theo service_name. `count_over_time` đếm log entries trong cửa sổ theo stream; `sum by (service_name)` gộp các stream thuộc service đó.

### 12.1. Đếm log không đồng nghĩa đếm request lỗi

Một request có thể ghi:

~~~text
ERROR retry 1
ERROR retry 2
ERROR retry exhausted
~~~

Một request thất bại đã tạo 3 log lines ERROR. Nếu tính Count logs, kết quả là **3 dòng**, không phải 3 failed requests. Một service ít logging hơn có thể trông “ít lỗi” hơn dù tỷ lệ 5xx cao hơn.

Muốn xác minh tác động request, hãy đối chiếu metric HTTP requests/error rate từ Prometheus hoặc một nguồn request events có định danh đáng tin. Không đổi Display name của LogQL count thành “HTTP 5xx requests” nếu phép đo không có cùng ngữ nghĩa.

### 12.2. Đếm theo nhiều nhóm

~~~logql
sum by (service_name, namespace) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "timeout" [5m]
  )
)
~~~

Nếu tất cả streams có labels `namespace` với ý nghĩa nhất quán, query giữ cả service và namespace. Nếu namespace vắng hoặc không được gắn lên stream, grouping không tự tạo metadata bị thiếu.

### 12.3. Group by sau parser của logs

Một query logs có thể được parse để tạo fields như:

~~~text
timestamp | service_name | level | message | trace_id
~~~

Khi dữ liệu đã thành Table, Grafana Group by `service_name, level` rồi Count các dòng có thể tạo bảng thống kê **trong tập log rows mà panel thực nhận**. Nhưng nếu query logs bị giới hạn 500 dòng, bảng đó không phải toàn bộ số log của 24 giờ.

Để thống kê số log trên dữ liệu lớn, ưu tiên phép tổng hợp ở Loki với query phù hợp; kiểm tra time range, search limits, ingestion và quyền. Chỉ dùng transformation Group by khi tập đầu vào nhỏ và đầy đủ theo yêu cầu.

## 13. Tempo: số trace tìm thấy không phải traffic đầy đủ

TraceQL ví dụ:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Tempo trả kết quả tìm kiếm traces/spans tùy query, plugin và phiên bản. Nếu một bảng trace search có 100 dòng, Count trong Grafana chỉ đếm **100 dòng mà truy vấn đã trả**; con số có thể chịu:

- Trace sampling, span ingestion và instrumentation.
- Search limits, pagination hoặc các giới hạn trả kết quả.
- Time range, retention và tenant.
- Quyền truy vấn, backend và điều kiện TraceQL.
- Đếm trace IDs, spans hay rows với quan hệ không nhất thiết 1–1.

Không dùng Count của trace search làm **tổng request checkout** hoặc denominator của SLO nếu không có định nghĩa thu thập đủ và độ tin cậy phù hợp.

### 13.1. Khi muốn metrics từ traces

Một hệ thống có thể cấu hình **span metrics hoặc metrics-generator** để tạo metrics từ spans, gửi tới backend metrics tương thích. Khi đó, Group by theo service, operation hoặc status có thể được thực hiện trên metrics đã định nghĩa.

Phải xác nhận metric name, labels, sampling và đường ingest thực tế; **Tempo không mặc định biến mọi kết quả trace search thành chuỗi Prometheus phù hợp tính requests/s**.

### 13.2. Dùng kết quả tổng hợp để điều tra, không suy root cause

Một Bar chart cho thấy checkout có số HTTP 5xx cao nhất. Hành trình hợp lý:

1. Mở Time series để tìm khoảng thời gian lỗi tăng.
2. Xác định service, route hoặc instance qua nhóm dữ liệu phù hợp.
3. Mở Explore Loki với cùng thời gian và các labels có thật.
4. Nếu log có trace ID, mở Tempo để xem spans liên quan.
5. Ghi kết luận theo bằng chứng; việc một nhóm có Total lớn không tự chứng minh nó là nguyên nhân gốc.

## 14. Ghép nhiều truy vấn trước khi Group by

Đôi khi query A và B đã được tổng hợp tại backend nhưng cần hiển thị trong cùng Table.

Ví dụ:

~~~text
A (requests/s):
service   requests_per_second
checkout  120
payment    40
inventory  60

B (HTTP 5xx/s):
service   http_5xx_per_second
checkout    6
payment     1
~~~

### 14.1. Join by field theo khóa service

Khi Join by `service` theo kiểu **inner join**, có thể được:

| service | requests_per_second | http_5xx_per_second |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| payment | 40 | 1 |

Inventory biến mất khỏi bảng do B không có khóa tương ứng. **Không suy ra inventory có 0 requests**: Query A vẫn có 60 requests/s.

Với kiểu join giữ các khóa chỉ có ở A (khi phiên bản/transform hỗ trợ), hàng inventory có thể giữ lại và `http_5xx_per_second = null`. Giá trị null **không tự bằng 0 HTTP 5xx/s**.

### 14.2. Cần Group by trước hay sau Join?

Nếu A có một hàng service/pod còn B có một hàng service/route, Join chỉ theo service có thể tạo **tích các hàng**. Ví dụ checkout có 3 pods ở A và 4 routes ở B, Join có thể tạo nhiều cặp từ hai phía tùy mode, làm các giá trị requests/error bị nhân lên nếu lại Sum.

Một thiết kế an toàn hơn khi mục tiêu là bảng theo service:

~~~text
Query A: Tổng hợp requests/s theo service  → một hàng mỗi service
Query B: Tổng hợp HTTP 5xx/s theo service  → một hàng mỗi service
                                              │
                                              ▼
                                  Join by service có khóa duy nhất
                                              │
                                              ▼
                              Calculate error rate, Organize fields
~~~

Tùy nguồn và câu hỏi, có thể Group by từng frame **trước Join** hoặc để backend aggregate sẵn. Điều kiện cốt lõi là **khóa join có cardinality đúng**, không phải thao tác nào trông ngắn hơn.

### 14.3. Không bỏ qua thời gian khi join Time series

Một query có samples tại 14:00, 14:01; query khác có samples tại 14:00:30, 14:01:30. Join theo Time có thể không khớp các timestamps.

Trước khi ghép, kiểm tra:

- Query step và time range.
- Time fields có cùng kiểu và quy ước timestamp.
- Có cần phép alignment/resampling hợp lệ không?
- Các giá trị có cùng cửa sổ `rate` không?
- Có cho phép đoán giá trị giữa hai mốc không?

Một transformation fill/interpolation có thể thay đổi ý nghĩa trạng thái mất dữ liệu; không lấp null chỉ vì muốn bảng luôn đủ cột.

## 15. Thứ tự transformations: Group, Calculate, Filter và Organize

Transformations tạo thành một pipeline; **thứ tự ảnh hưởng kết quả**.

### 15.1. Đúng mục tiêu: tính tổng trước rồi tính tỷ lệ

~~~text
Raw per-pod counts
   ↓
Group by service: Total(http_5xx), Total(requests)
   ↓
Add field from calculation: 100 × Total(5xx) / Total(requests)
   ↓
Filter nếu cần nhóm vượt ngưỡng
   ↓
Organize fields, Unit/Display name
~~~

Nếu tính tỷ lệ từng pod trước rồi **Mean** các tỷ lệ, kết quả có thể sai với tỷ lệ lỗi toàn service như đã chứng minh ở mục 6.

### 15.2. Filter trước hay sau Group?

Giả sử muốn tìm **service có tổng HTTP 5xx > 10**.

**Đúng câu hỏi:**

~~~text
Group by service → Total(5xx) → Filter Total(5xx) > 10
~~~

**Khác câu hỏi:**

~~~text
Filter từng hàng có 5xx > 10 → Group by service → Total(5xx)
~~~

Ở bảng mục 3, /pay–b có 10 lỗi sẽ bị loại bởi điều kiện `> 10` trước Group, dù phần đó vẫn đóng góp vào tổng 55 của checkout. Hai cách không tương đương.

### 15.3. Organize/Filter fields trước Calculate

Nếu xóa hoặc ẩn sai cột `requests` trước Add field from calculation, phép tính tỷ lệ lỗi có thể không còn mẫu số. Nếu Rename `http_5xx` thành tên khác, các transformations/overrides phụ thuộc tên cũ có thể không tìm thấy field.

Tốt nhất **giữ trường cần tính cho tới khi phép tính hoàn tất**, rồi mới tổ chức cột cho người xem.

### 15.4. Group theo môi trường trước khi bỏ field môi trường

Nếu dữ liệu chứa cả staging và production, hãy:

- Lọc đúng môi trường trong query, **hoặc**
- Giữ `environment` trong Group by khi cần so hai môi trường.

Đừng bỏ `environment` sớm rồi Sum theo service và đặt title “Production – requests”. Đổi title không khôi phục phạm vi đã bị trộn.

## 16. Null, dữ liệu vắng mặt và số 0 trong các aggregate

Một Group by có thể trả:

- Một nhóm với **Total = 0** vì đầu vào có những giá trị 0 thật.
- Một nhóm có **null** ở cột nào đó do Join hoặc nguồn thiếu field.
- **Không có hàng cho nhóm** vì query không trả dữ liệu của nhóm ấy.
- **Lỗi query** và không có kết quả để aggregate.

Những trường hợp này **không tương đương**.

### 16.1. Count và Mean khi có null

Giả sử:

~~~text
service=checkout, latency_ms = 120
service=checkout, latency_ms = null
service=checkout, latency_ms = 180
~~~

Tùy calculation và phiên bản, Count của field có thể đếm **các giá trị hợp lệ** thay vì mọi hàng; Mean cũng có quy tắc xử lý null/NaN riêng. Không giả định mẫu số bằng 3 mà không kiểm tra output của phép reducer thực tế.

Nếu mục tiêu là **số requests có latency**, cần dữ liệu đếm mẫu đáng tin (ví dụ histogram `_count`) thay vì Count một cột có thể thiếu sample.

### 16.2. Mean khi không có mẫu

Khi không có giá trị hợp lệ, Mean không thể có giá trị trung bình có nghĩa. Không gán Mean = 0 rồi tô màu xanh trừ khi đó là chính sách dữ liệu được xác định, có thể kiểm chứng và đúng nghiệp vụ.

### 16.3. Null sau outer join

Nếu một service có requests/s nhưng thiếu series HTTP 5xx/s, tỷ lệ `errors / requests` có thể không được tính. Không tự thay null bằng 0% nếu chưa chứng minh không có lỗi là lý do duy nhất series không tồn tại.

Đặc biệt, counter event-based có thể không được xuất cho label chưa từng có lỗi; cần quyết định cách tạo series 0 đúng ngữ nghĩa và cách nhận diện mất telemetry riêng.

### 16.4. NaN, Inf và chia 0

Nếu mẫu số là 0, biểu thức tỷ lệ có thể sinh giá trị không hữu hạn hoặc không trả kết quả. Trên dashboard:

1. Xem raw operands và source.
2. Xác định có requests trong khoảng không.
3. Quyết định chính sách **No traffic/Unknown**, không tự ép 0% healthy.
4. Phân biệt query error với giá trị NaN tính ra từ một query thành công.

## 17. Nhãn, đơn vị và cách trực quan hóa aggregate

Một phép tổng hợp đúng vẫn có thể bị người trực hiểu sai nếu title, unit hoặc legend không phản ánh đầu vào.

| Visualization | Tập dữ liệu | Cấu hình quan trọng |
| --- | --- | --- |
| **Table** | Mỗi service một hàng, nhiều cột số | Tên, unit cho từng field, sort, null |
| **Bar chart** | Category service/route và một hay nhiều values | Trục bắt đầu hợp lý, Top N, unit chung |
| **Stat** | Một hay vài giá trị tổng hợp | Calculation đúng, label scope, No data |
| **Time series** | Giá trị theo Time và series labels | Giữ chiều thời gian, step, rate window |
| **Bar gauge** | Một số tóm tắt cho mỗi series | Unit, min/max, không trộn count và percent |

### 17.1. Table: nhiều đại lượng khác đơn vị

Một Table có `requests`, `5xx`, `error_percent` và `mean_latency_seconds` cần **field overrides** hoặc standard options phù hợp:

- Requests: số sự kiện, không phải requests/s.
- HTTP 5xx: số sự kiện, cùng khoảng.
- Error rate: percent 0–100.
- Mean latency: seconds hoặc milliseconds với chuyển đổi đúng.

Không dùng một unit percent cho cả bốn cột. Không gắn màu thresholds tùy tiện khiến người dùng tưởng số Count từ 4 rows là 4 errors.

### 17.2. Bar chart: so từng nhóm cùng định nghĩa

Ví dụ “Tổng HTTP 5xx theo route – 30 phút” phù hợp với Bar chart:

~~~text
/pay      35
/charge   30
/cart     20
~~~

Nhưng /charge thuộc payment trong bảng dữ liệu mẫu; khi dashboard so nhiều services, nên dùng nhãn `service / route` để tránh nhầm /charge là route của checkout.

### 17.3. Stat: tổng và tỷ lệ không hoán đổi

Một Stat “HTTP 5xx requests” trên một khoảng có giá trị 55 khác với Stat “HTTP 5xx/s” tại mốc cuối có giá trị 2.4. Người trực cần biết phép đo **count trong toàn cửa sổ** hay **rate tại thời điểm**.

### 17.4. Phân biệt phép Reduce khi hiển thị

Một Time series có thể có 100 điểm; Stat dùng Reduce **Last**, **Mean**, **Max** hoặc **Total** sẽ trả những ý nghĩa khác nhau. Nếu muốn “Max HTTP 5xx/s trong 1 giờ”, hãy đặt tên đúng, đừng chỉ ghi “HTTP 5xx”.

## 18. Kiểm tra kết quả theo từng bước

Khi Group by hoặc calculation cho kết quả bất ngờ:

1. **Xác định câu hỏi nghiệp vụ:** tổng request, trung bình latency theo request hay số series?
2. **Cố định time range và variables:** tránh so dữ liệu thay đổi trong lúc debug.
3. **Kiểm tra data source UID/tenant:** backend đang đọc đúng môi trường?
4. **Xem input frames:** danh sách fields, types, labels và số rows/series.
5. **Kiểm tra khóa Group by:** có giữ service, route, cluster, environment cần thiết không?
6. **Kiểm tra phép aggregate:** Total, Mean, Count đặt đúng field và đúng đối tượng đếm chưa?
7. **Kiểm tra thứ tự:** Group trước Calculate khi muốn tỷ lệ có trọng số; Filter sau aggregate nếu mục tiêu là lọc theo tổng.
8. **Tạm disable transformation nghi vấn** trong panel thử nếu phiên bản hỗ trợ; xem input/output và bật lại.
9. **Tính tay một nhóm mẫu:** ví dụ checkout 55/2.600 ≈ 2,115%.
10. **So với Explore:** dùng query backend tương đương để đối chiếu.
11. **Xem field options:** unit, overrides, thresholds có diễn giải đúng không?
12. **Kiểm tra No data:** 0, null, absent và query error được tách biệt chưa?
13. **Lưu/đọc lại:** trong dashboard được phép sửa hoặc nguồn provisioning.

### 18.1. Query inspector không thể thay việc kiểm tra phép tính

Query inspector giúp xem request nội suy, response, lỗi, thời gian và data frames theo khả năng plugin. Nhưng nếu phép Group by nằm **sau khi backend đã trả dữ liệu**, query inspector có thể không cho thấy sai sót của calculation downstream. Cần cả **input/output transformation** và một phép tính độc lập.

### 18.2. Tạm tắt transformation phải hoàn nguyên

Nếu tạm disable Group by, Table có thể hiện lại mọi pod/route và một phép Calculate downstream không còn tìm đúng cột Total. Đây là hệ quả phụ thuộc schema, **không phải backend mất metric**.

Tắt một bước, ghi kết quả, bật lại hoặc sửa logic có chủ đích. Không Save dashboard production với một bước bị tắt do quên.

### 18.3. Khi nhiều người xem cùng dashboard

Một dashboard được provision hay chia sẻ cần giữ trạng thái nhất quán. Dùng bản lab/sandbox cho thử nghiệm phá vỡ schema, và thực hiện review trước khi thay phép nhóm có thể ảnh hưởng các panels hoặc data links liên quan.

## 19. Tối ưu hiệu năng và độ hạt dữ liệu

Group by trong Grafana không tự làm giảm số series/rows **backend đã phải đọc và trả về**. Với tập dữ liệu lớn, nên xem cách tổng hợp ở nguồn hoặc tạo recording rules/metrics phù hợp theo quy trình đội.

### 19.1. Ba yếu tố làm phép nhóm đắt

- **Cardinality nhóm:** 20 service nhưng mỗi service có 100 routes × 500 instances có thể tạo nhiều nhóm.
- **Time range/độ phân giải:** 7 ngày với query step nhỏ tạo nhiều điểm hơn 15 phút.
- **Số queries/panels:** Dashboard có repeated rows hoặc chọn All có thể nhân số biểu thức truy vấn.

### 19.2. Chọn khóa nhóm vừa đủ

Nếu mục tiêu là throughput **theo service**, không cần giữ `pod` hoặc `request_id`. Nếu cần tìm instance bị lỗi, mở dashboard details hoặc Explore để drilldown sau khi xác định service bất thường.

Không dùng metric labels mang giá trị động theo từng request, user hoặc trace ID để Group by làm dashboard tổng quan: cardinality có thể rất lớn và gây vấn đề quyền riêng tư.

### 19.3. Tách overview khỏi investigation

~~~mermaid
flowchart LR
    A["Overview: sum/rate theo service"] --> B["Top services bất thường"]
    B --> C["Details: route + instance"]
    C --> D["Explore Prometheus: raw query"]
    D --> E["Loki logs theo scope/time range"]
    E --> F["Tempo trace khi có trace ID"]
~~~

Overview nên dùng số nhóm vừa đủ, có legend/đơn vị rõ; details có thể chọn một service và nhiều nhãn hơn. Không ép tất cả series của toàn tổ chức vào một Table khổng lồ.

### 19.4. Những gì cần đo

| Dấu hiệu | Phép kiểm tra |
| --- | --- |
| Panel tải chậm khi All | Số series và thời gian query ở Query inspector |
| Group by tiêu tốn nhiều tài nguyên | Số rows/frames trước/sau transformation |
| Dữ liệu bị giảm độ phân giải | Time range, query step, Min interval, Max data points |
| Timeout ở Loki | Stream selector, phạm vi thời gian, log volume |
| Join gây phình hàng | Kiểm tra uniqueness/cardinality của khóa mỗi phía |
| Stat thiếu giá trị | No data, null, reducer, query errors |

## 20. Phân quyền, provisioning và khả năng bảo trì

### 20.1. Đúng kết quả nhưng sai quyền vẫn không chấp nhận được

Một Table đã Group by service vẫn có thể tiết lộ dữ liệu ngoài phạm vi tổ chức cho phép nếu backend trả nó. **Transformations không thay thế phân quyền**.

Kiểm tra:

- Dashboard/folder RBAC.
- Quyền truy vấn data source.
- Tenant hoặc policy ở Prometheus/Loki/Tempo/backend tương thích.
- Không đưa token/credential hoặc thông tin nhạy cảm vào fields, links hay dashboard title.

### 20.2. Provisioning và dashboard-as-code

Nếu dashboard được quản lý bằng JSON/provisioning:

- Thay query/group keys/transformations ở **nguồn cấu hình đã được đội quản lý**.
- Review những thay đổi chuyển `sum by (service, route)` thành `sum by (service)` vì có thể làm mất chiều điều tra.
- Kiểm tra field names sau Group by: Data links và overrides có thể vẫn tham chiếu tên cũ.
- Thử với quyền Viewer và data source UID của môi trường đích.
- Không mặc định chỉnh trong UI sẽ tồn tại sau khi provisioning đồng bộ.

### 20.3. Trích đoạn cấu hình để hiểu khái niệm

Một dashboard có thể lưu transformations bên trong panel JSON. Cấu hình chính xác phụ thuộc phiên bản/plugin; **không copy nguyên một cấu hình rút gọn để import production**:

~~~json
{
  "transformations": [
    {
      "id": "groupBy",
      "options": {
        "fields": {
          "service": { "operation": "groupby" },
          "requests": {
            "operation": "aggregate",
            "aggregations": ["sum"]
          }
        }
      }
    }
  ]
}
~~~

Trích đoạn chỉ giúp hình dung nhóm theo field và chọn aggregate; mã calculation, cấu trúc `options` hoặc thứ tự có thể khác. Hãy tạo một panel trên Grafana phiên bản mục tiêu, **export JSON thực tế** rồi review.

## 21. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Count các hàng đã tổng hợp theo pod rồi gọi là số request | Sai hoàn toàn đơn vị | Dùng counter/increase để đếm requests |
| Mean các tỷ lệ lỗi theo pod làm tỷ lệ service | Pod nhỏ có trọng số bằng pod lớn | Sum errors, sum requests rồi chia |
| Mean các p95 của instances | Không có percentile chung hợp lệ | Tổng hợp histogram/phân phối đúng |
| Sum các điểm rate theo thời gian thành request count | Sai đơn vị | Dùng increase/cách tích phân phù hợp |
| Group by chỉ route trong nhiều services | Gộp route giống tên | Giữ service + route hoặc scope query |
| Group by service rồi quên environment | Trộn production với staging | Giữ environment hoặc lọc tại nguồn |
| Join nhiều-nhiều rồi Sum | Nhân bản values và đếm trùng | Tổng hợp đúng khóa trước Join |
| Count log lines rồi gọi failed requests | Một request tạo nhiều logs | Đặt tên đúng, đối chiếu HTTP metrics |
| Count các trace rows và gọi total traffic | Sampling/search limits | Dùng metrics có ngữ nghĩa rõ |
| Filter theo 5xx trước Group khi muốn lọc tổng 5xx | Loại nhóm nhỏ đóng góp vào tổng | Group/Total trước, Filter sau |
| Organize ẩn field mẫu số trước Calculate | Không tính được tỷ lệ hoặc ra null | Giữ fields cần tính tới cuối |
| Chỉ nhìn output cuối mà không inspect input | Không xác định bước sai | Debug từng transformation |
| Group time series theo service làm mất Time | Không còn đường diễn biến | Giữ chiều Time hoặc aggregate backend |
| Đổi unit thay vì sửa công thức | Dữ liệu vẫn sai | Kiểm tra operands và thang giá trị |
| Xem null sau Join như 0 | Che dữ liệu thiếu | Xác minh missing series và policy |
| Tưởng All chỉ chọn service trong environment hiện tại | Query có thể khớp ngoài scope | Kiểm tra bộ lọc cha và nội suy |
| Tưởng Group by trong Grafana giảm tải nguồn | Backend vẫn trả nhiều dữ liệu | Tổng hợp/lọc từ query khi thích hợp |
| Màu threshold bị hiểu là alert | Không có thông báo chủ động | Thiết kế alert rule độc lập |
| Dùng UI hide để ngăn đọc dữ liệu nhạy cảm | Không bảo mật | Enforce quyền backend/tenant |
| Quên khôi phục transformation sau thử | Lưu dashboard sai | Kiểm tra toàn chuỗi và Save/reload |

## 22. Tình huống điều tra: payment có lỗi ít nhưng tỷ lệ cao

**Bối cảnh giả định:** Trong cùng một cửa sổ 30 phút, checkout có 2.600 requests và 55 HTTP 5xx; payment có 500 requests và 30 HTTP 5xx.

### Bước 1 — Tổng theo nhóm service

| Service | Requests | HTTP 5xx |
| --- | ---: | ---: |
| checkout | 2.600 | 55 |
| payment | 500 | 30 |

**Số lỗi tuyệt đối:** checkout nhiều hơn payment (55 so với 30). Điều này có thể giúp đánh giá số request thất bại trong khoảng.

### Bước 2 — Tính tỷ lệ có trọng số

~~~text
checkout: 55 / 2600 × 100 ≈ 2.115%
payment:  30 / 500  × 100 = 6.0%
~~~

**Tỷ lệ lỗi:** payment cao hơn checkout. Một dashboard chỉ có Total có thể bỏ qua nhóm tương đối nghiêm trọng; một dashboard chỉ có tỷ lệ có thể bỏ qua nhóm rất nhiều traffic.

### Bước 3 — Kiểm tra Count

Count của các hàng gốc là checkout 4, payment 2. Con số này **không cho biết payment chỉ có hai requests**; nó cho biết bảng input có hai tổ hợp route/pod được ghi cho payment.

### Bước 4 — Khoanh vùng route

Group by `service + route` cho thấy:

~~~text
checkout /cart    20 HTTP 5xx trên 2000 requests → 1.0%
checkout /pay     35 HTTP 5xx trên  600 requests → ≈5.83%
payment  /charge  30 HTTP 5xx trên  500 requests → 6.0%
~~~

Khi điều tra checkout, route /pay có tỷ lệ lỗi cao hơn /cart dù ít traffic hơn. Điều đó hướng người trực tới kiểm tra dependency payment, nhưng chưa đủ bằng chứng kết luận nguyên nhân gốc.

### Bước 5 — Đối chiếu diễn biến và logs/traces

Mở Time series Prometheus theo service/route để thấy lỗi tăng lúc nào. Dùng Explore Loki tìm log của checkout/payment cùng time range; nếu log chứa trace ID, mở Tempo. Không gọi log count hoặc trace search count là số failed requests nếu không có quan hệ đo lường đã được chứng minh.

### Bước 6 — Lưu điều kiện kết luận

Ghi:

- Window 30 phút và time range tuyệt đối khi cần tái hiện.
- Environment, data source UID và biến đã chọn.
- Định nghĩa `http_5xx` và denominator requests.
- Khóa grouping `service, route`.
- Việc dedup, missing series, sampling và dữ liệu log/trace có giới hạn hay không.

Kết luận phù hợp: **“Checkout có nhiều HTTP 5xx hơn về số lượng, payment có tỷ lệ HTTP 5xx cao hơn trong tập telemetry đang được quan sát; cần so thời gian và dependency để xác định tác động/nguyên nhân.”**

## 23. Bài thực hành

**Điều kiện:** Có Grafana lab, quyền sửa một dashboard thử, backend metrics Prometheus hoặc nguồn tương thích. Loki và Tempo được sử dụng nếu đã được cấu hình, có dữ liệu và quyền. Không tuyên bố PASS cho thao tác không chạy được.

### Phần A — Tính tay từ bảng mẫu

1. Dùng sáu hàng ở mục 3 làm input.
2. Tính Total requests và Total HTTP 5xx theo service.
3. Tính Total theo khóa `service + route`.
4. Tính số hàng thuộc mỗi service; phân biệt số rows với số pod distinct và số requests.
5. Tính mean latency bằng tổng latency chia tổng latency samples.
6. Tính error rate bằng Total 5xx/Total requests, rồi so với Mean các tỷ lệ pod.
7. Giải thích vì sao không thể trung bình hai p95 để được p95 chung.

### Phần B — Group by trong Grafana

8. Dùng nguồn dữ liệu lab phù hợp để có bảng dạng `service, route, pod, requests, http_5xx`.
9. Mở panel editor và kiểm tra input fields bằng Table view/Inspect.
10. Thêm transformation **Group by**, chọn `service` làm khóa.
11. Chọn Total cho requests và http_5xx, thêm Count trên field phù hợp để đếm các hàng quan sát.
12. Kiểm tra output so với tính tay trước khi tạo visualization.
13. Thay khóa bằng `service + route`, ghi số hàng và values thay đổi.
14. Tạo Add field from calculation để tính `100 × 5xx/requests`, kiểm tra null/mẫu số 0.
15. Dùng Organize fields và field overrides để đặt tên/unit đúng.
16. Thử Filter sau Group để chỉ giữ service có error rate vượt mốc minh họa; xác định rõ title chỉ là tập con.

### Phần C — Đối chiếu backend

17. Trong Explore Prometheus, chạy `sum by (service)(rate(http_requests_total{...}[5m]))` với labels có thật.
18. Chạy một truy vấn `increase` trên cửa sổ đã chọn và so **count** với **rate**.
19. Chạy `avg by (service)` trên một gauge có ý nghĩa; giải thích đó là mean theo series chứ không phải mean theo requests.
20. Chạy `count by (service)` trên một tập series phù hợp; giải thích nó đang đếm series gì.
21. Nếu dùng query variable Multi-value, kiểm tra `${service:regex}` và query đã nội suy sau khi chọn hai service và All.

### Phần D — Logs và traces

22. Trong Loki, dùng `count_over_time` để đếm log lines ERROR theo service trong cửa sổ ngắn; ghi rõ đơn vị và sampling/ingest nếu có.
23. Nếu có Table log với nhiều dòng cùng trace ID, thử Count rows và distinct IDs theo công cụ hỗ trợ; so khác biệt.
24. Nếu có Tempo, tìm trace thật và xem span details; không dùng Count kết quả tìm kiếm làm request count production.
25. Thử đường drilldown từ nhóm service/route tới Explore theo cùng time range và environment.

### Phần E — Debug và nghiệm thu

26. Tạm disable Group by ở bản thử và xác minh các hàng chi tiết xuất hiện lại.
27. Bật lại Group by; thay thứ tự Filter để xem kết quả khác nhau thế nào.
28. Thử trường hợp một service không có series 5xx và trường hợp một field null.
29. Kiểm tra Query inspector: Ref ID, UID, time range, step, labels và errors.
30. Save dashboard và mở lại trong quyền Viewer; xác nhận bảng/tên/đơn vị và links ổn định.

### Bảng đánh giá thực hành

| Tiêu chí | Bằng chứng cần có | Ghi nhận |
| --- | --- | --- |
| Group keys | Phân biệt service và service + route | PASS / FAIL / NOT TESTED |
| Total | Tổng requests/5xx khớp tính tay | PASS / FAIL / NOT TESTED |
| Mean | Biết dùng trọng số latency samples | PASS / FAIL / NOT TESTED |
| Count | Nói rõ đang đếm rows, samples hay series | PASS / FAIL / NOT TESTED |
| Error rate | Tỷ lệ tính từ tổng numerator/denominator | PASS / FAIL / NOT TESTED |
| Join | Không làm mất hoặc nhân hàng ngoài ý định | PASS / FAIL / NOT TESTED |
| Null/No data | Không ép thành 0 vô căn cứ | PASS / FAIL / NOT TESTED |
| Prometheus | Phân biệt `rate` và `increase` | PASS / FAIL / NOT TESTED |
| Loki/Tempo | Count không bị nhầm sang request count | PASS / FAIL / NOT TESTED |
| Performance | Kiểm tra số rows/series và query duration | PASS / FAIL / NOT TESTED |
| Save/reload | Cấu hình cuối đúng sau khi mở lại | PASS / FAIL / NOT TESTED |

## 24. Câu hỏi tự đánh giá

### Câu 1

Một service có 4 hàng pod/route và 2.600 requests. Nếu Group by service rồi Count cột pod ra 4, giá trị 4 là gì?

**Gợi ý:** Count các hàng/giá trị pod được đưa vào phép tính, không phải tổng requests và chưa chắc là số pod distinct.

### Câu 2

Hai instances có 100 và 900 latency samples, mean lần lượt 100 ms và 300 ms. Mean latency của tất cả samples là bao nhiêu?

**Gợi ý:** `(100×100 + 900×300) / 1000 = 280 ms`; không phải 200 ms.

### Câu 3

Checkout có tổng 55 HTTP 5xx trên 2.600 requests. Vì sao Mean của bốn tỷ lệ pod bằng 4,25% nhưng tỷ lệ lỗi thật theo request chỉ khoảng 2,115%?

**Gợi ý:** Mỗi pod/route không có cùng lưu lượng. Tỷ lệ chung phải chia tổng lỗi cho tổng requests.

### Câu 4

Một Bar chart có `sum by (service)(rate(...))` nhưng title “Tổng requests trong 1 giờ”. Đơn vị và title có đúng không?

**Gợi ý:** Không. `rate` là requests/s; muốn số requests trong cửa sổ cần `increase` hoặc phép tính theo counter có ngữ nghĩa thích hợp.

### Câu 5

Inner join làm inventory mất khỏi bảng vì Query B thiếu hàng. Có thể kết luận inventory không có request không?

**Gợi ý:** Không. Cần xem Query A và khóa join, sau đó quyết định outer join/null hoặc điều chỉnh mục đích Table.

### Câu 6

Một LogQL Count trả 1.500 dòng ERROR. Có thể ghi dashboard “1.500 failed HTTP requests” không?

**Gợi ý:** Không, trừ khi đã chứng minh mỗi dòng tương ứng duy nhất một failed request và dữ liệu đầy đủ. Mặc định đó là log lines.

### Câu 7

Một truy vấn Tempo tìm thấy 40 traces nhưng một lượng lớn request không được sample. Có thể dùng 40 để tính traffic checkout không?

**Gợi ý:** Không. Cần metric request/metrics pipeline có định nghĩa đúng và xác minh sampling.

### Câu 8

Khi nào chọn Group by + Total trước rồi mới Add field from calculation? Khi nào trung bình đơn giản là hợp lý?

**Gợi ý:** Tỷ lệ từ tổng numerator/denominator cần tổng trước, chia sau; Mean đơn giản phù hợp khi mỗi quan sát có cùng trọng số theo câu hỏi được đặt ra.

## 25. Checklist trước khi lưu panel

- [ ] Câu hỏi là tổng, trung bình hay số lượng, và đơn vị quan sát được định nghĩa rõ.
- [ ] Khóa nhóm giữ đủ service, route, environment, cluster hoặc Time khi cần.
- [ ] Không dùng nhãn động cardinality cao để Group by ở overview.
- [ ] Total chỉ cộng các đại lượng cộng được và không bị đếm trùng.
- [ ] Không Sum các điểm requests/s theo thời gian rồi gọi là số requests.
- [ ] Mean không lấy trung bình của trung bình hoặc percentile khi không có cơ sở.
- [ ] Tỷ lệ lỗi chung tính từ **tổng số lỗi / tổng requests** cùng scope.
- [ ] Count được gắn nhãn rows, series, samples, logs hay distinct entities đúng nghĩa.
- [ ] Join keys và modes được kiểm tra trước khi tổng hợp sau Join.
- [ ] Group/Calculate/Filter/Organize có thứ tự đúng với mục đích.
- [ ] Null, zero, absent series, NaN và query error được phân biệt.
- [ ] Unit, display name, thresholds và legend phản ánh phép tính thực.
- [ ] Query step và time range được kiểm tra khi dữ liệu có chiều thời gian.
- [ ] Đã đối chiếu input/output từng transformation và Explore khi cần.
- [ ] Không tổng hợp logs/traces chưa đầy đủ thành các KPI request sai nghĩa.
- [ ] Số series/rows và query duration chấp nhận được khi chọn Multi-value hoặc All.
- [ ] Quyền backend/tenant, data source UID và environment được kiểm chứng.
- [ ] Dashboard provisioned được sửa tại nguồn quản lý.
- [ ] Đã Save/reload và ghi PASS/FAIL/NOT TESTED cho các trường hợp chưa kiểm.

## 26. Ghi nhớ

**Gom nhóm giúp biến nhiều quan sát thành câu trả lời theo service, route, cluster hoặc các chiều có ý nghĩa.** Nhưng **Total**, **Mean** và **Count** chỉ đúng khi biết **đang cộng đại lượng nào, lấy trung bình của đối tượng nào và đếm phần tử nào**. Một Count của rows không phải số requests; một Mean của percentages không phải tỷ lệ của tổng traffic; một Total các điểm requests/s không phải số requests.

Trong Grafana, hãy đặt phép tổng hợp ở backend Prometheus/Loki khi đó là cách đúng và hiệu quả; dùng Group by transformation, Join và Add field from calculation khi cần chuẩn hóa các bảng nhỏ hoặc kết hợp dữ liệu đã có. Luôn chọn khóa nhóm và thứ tự transformations có chủ đích, kiểm tra giá trị bằng tay, phân biệt null với 0, giữ time range và unit rõ ràng. Kết quả tổng hợp là **điểm bắt đầu cho điều tra**, không phải root cause: khi bất thường, hãy mở Explore để so metrics, logs và traces của cùng service, môi trường và thời điểm.
