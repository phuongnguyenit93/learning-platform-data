# Summary: phân vị tính tại ứng dụng, tổng giá trị và số quan sát

Trong Prometheus, **Summary** là loại metric dùng để ghi nhận một dòng các **quan sát** (observations), ví dụ thời gian phản hồi của một yêu cầu, kích thước payload hoặc thời gian xử lý một công việc. Summary thường có **hai bộ đếm tích lũy** và, khi thư viện client hỗ trợ và được cấu hình, có thêm **các phân vị (quantiles) được tính ngay tại ứng dụng**. Prometheus scrape các giá trị đó thành những chuỗi thời gian thông thường, sau đó dùng PromQL để phân tích.

Điểm dễ nhầm là **phân vị của Summary không thể cộng hoặc lấy trung bình giữa các instance để thu được phân vị toàn hệ thống**. Ngược lại, **_sum** và **_count** có thể được tổng hợp đúng cách để tính mức trung bình có trọng số. Việc phân biệt hai nhóm đầu ra này quyết định cách thiết kế dashboard Grafana, recording/alerting rules và cách chuyển từ Summary sang Histogram khi triển khai nhiều replica.

Bài thuộc chương **Loại phép đo** của module **OBSERVABILITY_METRICS_PROMETHEUS**, kết nối instrumentation, scrape, thiết kế nhãn, PromQL, TSDB, cardinality và vận hành cảnh báo. Sau bài này, người học cần đọc được dữ liệu Summary, diễn giải chính xác các trường hợp có hoặc không có quantile, biết cách tính mean và nhận ra lúc phải dùng classic/native histogram.

## 1. Summary đo điều gì?

Khi ứng dụng xử lý một request, ta có thể ghi lại một giá trị số:

~~~text
request 1: 0.080 giây
request 2: 0.120 giây
request 3: 0.070 giây
request 4: 0.500 giây
request 5: 0.230 giây
~~~

Với 5 quan sát ở trên:

- **Count:** 5 quan sát đã được ghi nhận.
- **Sum:** 0.080 + 0.120 + 0.070 + 0.500 + 0.230 = **1.000 giây**.
- **Mean:** sum / count = **0.200 giây**.
- **p50 (median):** quan sát giữa sau khi sắp xếp = **0.120 giây**.
- **p95:** gần phía cuối phân phối, nhạy với các request chậm; với ít quan sát, cách ước lượng khác nhau có thể cho giá trị khác nhau.

Summary cho ứng dụng đăng ký giá trị qua thao tác tương đương **Observe(value)**. Tùy client library, Summary duy trì bộ đếm và thuật toán ước lượng phân vị theo một cửa sổ thời gian. Trong phần lớn tình huống đo latency, nên sử dụng **giây** làm đơn vị và đặt tên metric có hậu tố **_seconds**.

~~~mermaid
flowchart LR
    R["Luồng request / tác vụ"] --> O["Client library: Observe(duration)"]
    O --> C["Tăng count và cộng sum"]
    O --> Q["Bộ ước lượng quantile nếu bật"]
    C --> M["Endpoint /metrics"]
    Q --> M
    P["Prometheus"] -->|"HTTP scrape"| M
    P --> T[("TSDB: các chuỗi float")]
    T --> G["PromQL / Grafana / rules"]
~~~

Các quantile có thể được tính trong ứng dụng, còn **_sum** và **_count** là các tổng tích lũy. Prometheus không cần biết từng request gốc: thông tin đã được nén thành các đại lượng Summary công bố.

### 1.1. Phân vị là gì?

Với một tập **N** quan sát đã sắp xếp tăng dần, phân vị ở mức **φ** (0 ≤ φ ≤ 1) mô tả một ngưỡng giá trị quanh vị trí **φ × N** trong phân phối. Chẳng hạn:

| Quantile | Ý nghĩa thường dùng | Câu hỏi liên quan |
|---|---|---|
| **φ = 0.50**, p50 | Trung vị | Khoảng một nửa request nhanh đến mức nào? |
| **φ = 0.90**, p90 | Ngưỡng 90% | Phần lớn người dùng có trải nghiệm ra sao? |
| **φ = 0.95**, p95 | Ngưỡng 95% | Độ trễ phần đuôi xấu đến mức nào? |
| **φ = 0.99**, p99 | Ngưỡng 99% | Request rất chậm có tác động tới người dùng không? |

Với thuật toán streaming, quantile thường là **ước lượng**, không bảo đảm trùng giá trị phân vị tính từ toàn bộ danh sách quan sát đã lưu đầy đủ. Ngoài ra, p95 không phải “95% thời gian CPU” hay “95% mức độ sử dụng”. Nếu metric đo latency, p95 là **ngưỡng thời gian** theo đơn vị latency.

## 2. Những chuỗi thời gian Summary xuất ra

Giả sử Summary có tên cơ sở **http_request_duration_seconds**, nhãn **job="api"**, **instance="api-1"**, **route="/checkout"**, và được cấu hình xuất p50, p90, p99. Endpoint có thể trả các mẫu tương tự:

~~~text
# HELP http_request_duration_seconds Time spent processing HTTP requests.
# TYPE http_request_duration_seconds summary
http_request_duration_seconds{job="api",instance="api-1",route="/checkout",quantile="0.5"} 0.080
http_request_duration_seconds{job="api",instance="api-1",route="/checkout",quantile="0.9"} 0.270
http_request_duration_seconds{job="api",instance="api-1",route="/checkout",quantile="0.99"} 0.940
http_request_duration_seconds_sum{job="api",instance="api-1",route="/checkout"} 460.0
http_request_duration_seconds_count{job="api",instance="api-1",route="/checkout"} 2000
~~~

Đây là **ví dụ nội dung scrape**; các nhãn **job**, **instance** trong nhiều triển khai được Prometheus gắn ở cấu hình scrape, không nhất thiết do ứng dụng xuất trực tiếp trong endpoint. Mỗi dòng phía trên biểu diễn **một chuỗi thời gian chứa mẫu số thực**, vì tên metric hoặc nhãn khác nhau. Các giá trị chỉ minh họa.

| Chuỗi | Kiểu giá trị | Phạm vi thời gian | Ý nghĩa |
|---|---|---|---|
| **http_request_duration_seconds{quantile="0.5"}** | Float, ngữ nghĩa gần Gauge | Cửa sổ tính quantile của client | Ước lượng median trong ứng dụng |
| **http_request_duration_seconds{quantile="0.9"}** | Float, ngữ nghĩa gần Gauge | Cửa sổ tính quantile của client | Ước lượng p90 |
| **http_request_duration_seconds{quantile="0.99"}** | Float, ngữ nghĩa gần Gauge | Cửa sổ tính quantile của client | Ước lượng p99 |
| **http_request_duration_seconds_sum** | Float tích lũy | Từ lúc bộ đo được tạo/reset | Tổng giá trị quan sát |
| **http_request_duration_seconds_count** | Float tích lũy | Từ lúc bộ đo được tạo/reset | Số quan sát đã ghi |

Với giá trị quan sát **không âm**, **_sum** hoạt động như Counter: nó tăng theo thời gian và có thể reset sau khi ứng dụng khởi động lại; **_count** cũng tăng tích lũy và có thể reset. Phân vị là một **giá trị biến động** theo phân phối quan sát trong cửa sổ gần đây: có thể tăng hoặc giảm nên không dùng **rate()** như với Counter.

**Cẩn thận với đơn vị:** phần **_sum** của Summary đo latency bằng giây cũng có đơn vị giây, nhưng **rate(_sum[5m])** là tổng số giây quan sát trên mỗi giây đồng hồ. Chia cho **rate(_count[5m])** (số quan sát/giây) mới thu được **số giây/quan sát**, tức mean latency.

### 2.1. Không phải Summary nào cũng có nhãn quantile

Nhiều thư viện hỗ trợ Summary chỉ với **_sum** và **_count**. Đây vẫn là Summary hợp lệ:

~~~text
# TYPE task_duration_seconds summary
task_duration_seconds_sum 15.6
task_duration_seconds_count 120
~~~

Ví dụ, **prometheus_client của Python** cung cấp Summary đếm/tính tổng, nhưng không tính và xuất các quantile của Summary theo cách thư viện Go có thể làm với **Objectives**. Một Summary không xuất quantile **không chứng tỏ scrape lỗi**. Phải kiểm tra thư viện và cấu hình instrumentation cụ thể.

Một số thư viện còn xuất chuỗi phụ như **_created**. Khi ước lượng cardinality nên xem dữ liệu thực sự scrape thay vì giả định chỉ có đúng hai hoặc đúng năm time series.

### 2.2. Summary không có chuỗi _bucket

Không có các chuỗi **http_request_duration_seconds_bucket{le="..."}** trừ khi cùng một hệ thống còn instrument **Histogram** theo cách riêng. Nhãn **quantile** của Summary không phải nhãn **le** của classic histogram:

- Summary đã tính trước một số phân vị **ở ứng dụng**.
- Classic histogram giữ các **đếm bucket tích lũy**, cho phép Prometheus tính quantile bằng **histogram_quantile()**.
- Native histogram lưu phân phối (count, sum, buckets) trong một sample histogram, thay vì một series float riêng cho mỗi bucket.

Một client đang xuất Summary không thể chuyển thành Histogram chỉ bằng cách đổi **quantile** thành **le** trong PromQL.

## 3. Thực hành instrumentation bằng Go client library

Ví dụ sau dùng Go và client library Prometheus. Thư viện Go hỗ trợ **Objectives** để chọn quantile cần xuất cùng sai số mục tiêu ở **không gian phân vị φ**. Chương trình tạo endpoint **/metrics** và một endpoint giả lập **/checkout**.

~~~go
package main

import (
    "log"
    "net/http"
    "time"

    "github.com/prometheus/client_golang/prometheus"
    "github.com/prometheus/client_golang/prometheus/promhttp"
)

var checkoutDuration = prometheus.NewSummaryVec(
    prometheus.SummaryOpts{
        Name: "checkout_duration_seconds",
        Help: "Duration of checkout requests in seconds.",
        Objectives: map[float64]float64{
            0.50: 0.05,
            0.90: 0.01,
            0.99: 0.001,
        },
        MaxAge:     10 * time.Minute,
        AgeBuckets: 5,
    },
    []string{"route", "result"},
)

func main() {
    prometheus.MustRegister(checkoutDuration)

    http.Handle("/metrics", promhttp.Handler())
    http.HandleFunc("/checkout", func(w http.ResponseWriter, r *http.Request) {
        started := time.Now()
        result := "success"

        // Đây là mô phỏng. Code thực tế cập nhật result khi xử lý thất bại.
        time.Sleep(40 * time.Millisecond)

        checkoutDuration.WithLabelValues("/checkout", result).
            Observe(time.Since(started).Seconds())
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ok"))
    })

    log.Fatal(http.ListenAndServe(":8080", nil))
}
~~~

Chạy trong thư mục Go module thử nghiệm đã có dependency tương ứng:

~~~bash
go mod init summary-demo
go get github.com/prometheus/client_golang/prometheus
go run main.go

# Ở terminal khác:
curl http://localhost:8080/checkout
curl http://localhost:8080/metrics
~~~

Nếu đã có **go.mod** thì bỏ bước **go mod init**. Để tạo nhiều quan sát cần gọi **/checkout** nhiều lần. Giá trị quantile sẽ thay đổi theo dữ liệu được quan sát; khi có quá ít request, chúng có thể không đại diện tốt cho p99. Cổng metrics cần giới hạn truy cập trong mạng giám sát ở môi trường thật.

### 3.1. Ý nghĩa ba cấu hình quantile

~~~go
Objectives: map[float64]float64{
    0.50: 0.05,
    0.90: 0.01,
    0.99: 0.001,
}
~~~

- **0.50: 0.05:** ước lượng p50 với sai số mục tiêu ±0.05 trên thứ hạng phân vị, tùy thuật toán/library.
- **0.90: 0.01:** ước lượng p90 với sai số mục tiêu ±0.01 trên thứ hạng.
- **0.99: 0.001:** đặt mục tiêu chính xác cao hơn về thứ hạng ở vùng p99, có thể làm tăng chi phí tính toán trong ứng dụng.

**Đây không phải sai số bằng 0.01 giây hay 1% giá trị latency.** Trong ví dụ Go, một kết quả được gắn **quantile="0.9"** có thể tương ứng với phân vị thực nằm quanh vùng **0.89–0.91**, không có nghĩa giá trị độ trễ sai lệch tối đa 0.01 giây. Khi phần đuôi của phân phối tăng đột ngột, sai số thứ hạng nhỏ cũng có thể thành sai số thời gian lớn.

### 3.2. MaxAge và AgeBuckets chỉ điều khiển cửa sổ quantile

~~~go
MaxAge:     10 * time.Minute,
AgeBuckets: 5,
~~~

Trong thư viện Go, **MaxAge** quy định thời gian một quan sát còn liên quan tới **quantile được tính trước**; **AgeBuckets** chia cửa sổ theo các nhóm tuổi để các quan sát cũ dần bị loại. Cửa sổ này gần với cấu trúc sliding window và độ chính xác thời gian phụ thuộc triển khai.

**MaxAge không reset _sum và _count sau mỗi 10 phút.** Hai chuỗi đó vẫn tích lũy trong vòng đời metric/tiến trình, trừ reset. Vì vậy **quantile="0.99"** và biểu thức **rate(_sum[5m]) / rate(_count[5m])** dùng **hai cửa sổ và hai phép thống kê khác nhau**; không nên kỳ vọng chúng phản ánh cùng một tập request chính xác trong mọi điều kiện.

### 3.3. Quy tắc gắn label

Dùng label có tập giá trị giới hạn, ví dụ **route="/checkout"**, **result="success"|"error"**. Nếu gắn **user_id**, **order_id**, **request_id**, URL chứa ID hoặc email, mỗi giá trị mới tạo series bổ sung và cả bộ cấu trúc Summary phải được theo dõi riêng.

Trong thực tế, một Summary dùng **route và result** sẽ có quantile trên từng tổ hợp. Khi so sánh tốc độ lỗi hoặc độ trễ chung, cần hiểu kết quả của từng nhóm; không lấy trung bình trực tiếp các quantile của các nhóm này để gọi là phân vị của toàn bộ checkout.

## 4. PromQL trên _sum và _count: thứ có thể tổng hợp

Giả sử cả hai instance checkout đều xuất **checkout_duration_seconds_sum** và **checkout_duration_seconds_count**, các quan sát latency đều **không âm**.

### 4.1. Tốc độ request

Vì **_count** là Counter, truy vấn số request/giây trong 5 phút:

~~~promql
sum by (route) (
  rate(checkout_duration_seconds_count[5m])
)
~~~

Đây là mức trung bình theo giây trong cửa sổ truy vấn, có xử lý trường hợp Counter reset theo khả năng của **rate()**. Nó không phải số request của đúng thời điểm tức thời.

Để lấy số request tăng trong cửa sổ, dùng:

~~~promql
sum by (route) (
  increase(checkout_duration_seconds_count[5m])
)
~~~

Nếu cần số nguyên tuyệt đối từ event log, lưu ý **increase()** có thể trả giá trị không nguyên vì nội suy/ngoại suy ra ranh giới khoảng thời gian.

### 4.2. Mean latency đúng trên toàn bộ instance

Tổng **_sum** đo tổng thời gian xử lý; tổng **_count** đo số request. Khi lấy tốc độ từng counter rồi cộng theo route:

~~~promql
sum by (route) (
  rate(checkout_duration_seconds_sum[5m])
)
/
sum by (route) (
  rate(checkout_duration_seconds_count[5m])
)
~~~

Cả tử và mẫu **phải được cộng riêng trước khi chia**. Kết quả có đơn vị **giây/request**. Với Summary đo duration, không có quan sát trong cửa sổ thì mẫu số có thể bằng 0; dashboard hoặc cảnh báo phải xử lý trường hợp không có lưu lượng.

Một ví dụ về **trung bình có trọng số**:

| Instance | Số request | Tổng latency | Mean latency |
|---|---:|---:|---:|
| api-1 | 100 | 10 giây | 0.10 giây |
| api-2 | 10 | 10 giây | 1.00 giây |
| **Toàn dịch vụ** | **110** | **20 giây** | **≈ 0.182 giây** |

Lấy trung bình hai mean riêng lẻ sẽ ra **(0.1 + 1.0) / 2 = 0.55 giây**, sai vì mỗi instance phục vụ lưu lượng khác nhau. Tính từ **_sum/_count** cho kết quả đúng theo trọng số số quan sát.

### 4.3. Kiểm tra mức sử dụng tổng tích lũy

~~~promql
checkout_duration_seconds_sum{route="/checkout"}
~~~

Biểu thức trên cho thấy giá trị _sum tích lũy **theo từng series**, không phải tổng thời gian xử lý của một khoảng 5 phút. Nếu mục đích là thời gian xử lý trong một khoảng, dùng **increase()** hoặc **rate()** trên Counter phù hợp. Không lấy hiệu hai điểm một cách thủ công khi deployment có thể reset.

**Trường hợp ngoại lệ:** Summary có thể Observe giá trị âm (ví dụ nhiệt độ dưới 0). Khi đó **_sum có thể giảm**, không còn hành vi Counter tăng đơn điệu; **rate(_sum)** không phải phép tính phù hợp để mô tả tổng thay đổi theo logic Counter. Với durations và sizes không âm, tình huống này thường không xảy ra.

## 5. PromQL trên quantile: đã tính tại client và không thể gộp lại

Với Summary có quantile được xuất, muốn lấy p95 **của một instance**:

~~~promql
checkout_duration_seconds{
  route="/checkout",
  quantile="0.95"
}
~~~

Điều kiện là client đã được cấu hình xuất **0.95**. Nếu chỉ có 0.5, 0.9 và 0.99 như ví dụ Go ở phần trước thì **không có series quantile="0.95"**. Prometheus không tự tính p95 từ p90/p99 hay _sum/_count.

Biểu thức dưới đây có thể vẽ p99 của từng instance:

~~~promql
checkout_duration_seconds{quantile="0.99"}
~~~

Và truy vấn chọn một instance:

~~~promql
checkout_duration_seconds{
  instance="api-1:8080",
  quantile="0.99"
}
~~~

Các giá trị quantile là các **float sample giống Gauge**, nên có thể so sánh với ngưỡng độ trễ. Tuy nhiên, từng điểm của chuỗi là một ước lượng phân vị trên cửa sổ do client quản lý, không phải một request hay Counter có thể tính rate.

### 5.1. Không tính p95 toàn cụm bằng trung bình p95 của các replica

Ví dụ có hai instance; mỗi instance ghi 100 request:

- **api-1:** 95 request mất 0.10 giây; 5 request mất 10 giây. p95 của instance là khoảng **0.10 giây** theo phép nearest-rank.
- **api-2:** 95 request mất 0.40 giây; 5 request mất 10 giây. p95 của instance là khoảng **0.40 giây**.
- **Tập 200 request:** 95 request ở 0.10 giây, 95 ở 0.40 giây và 10 ở 10 giây. Giá trị ở hạng 190/200 là **0.40 giây**.

Trung bình hai p95 bằng **0.25 giây**, không phải p95 toàn hệ thống (**0.40 giây**). Đây là ví dụ với phân vị lý tưởng để làm rõ bản chất toán học; ước lượng streaming của client còn có sai số riêng.

Do đó, các biểu thức sau **không tạo p95 toàn hệ thống**, dù chúng là PromQL hợp lệ:

~~~promql
# Sai mục đích: trung bình p95 từng instance
avg(checkout_duration_seconds{quantile="0.95"})

# Sai mục đích: cộng các mức p95
sum(checkout_duration_seconds{quantile="0.95"})
~~~

**max()** giữa các quantile từng instance có thể trả “p95 lớn nhất trong các replica” phục vụ chẩn đoán, nhưng vẫn **không phải p95 gộp tất cả request**. Nếu biểu đồ cần phân vị toàn cụm, nên chọn Histogram với bucket hoặc native histogram phù hợp ngay ở bước instrumentation.

### 5.2. Những phép toán nhầm lẫn khác

- **rate(summary{quantile="0.99"}[5m])** không đo tốc độ request hoặc latency vì quantile biến động lên/xuống, không phải Counter.
- **histogram_quantile(0.99, summary{quantile="0.99"})** không áp dụng đúng: chuỗi quantile của Summary là một số đã tính, không chứa bucket hay native histogram.
- **avg_over_time(summary{quantile="0.95"}[1h])** lấy trung bình các ước lượng p95 qua thời gian; không phải p95 của tất cả request trong một giờ.
- **sum by (route) (summary{quantile="0.95"})** cộng ngưỡng latency của các instance; không trả phân vị toàn route.
- **rate(_sum[5m])** một mình cho thời lượng tổng/giây; chưa phải mean cho mỗi request nếu thiếu phép chia cho **rate(_count[5m])**.

## 6. Cửa sổ quan sát và độ chính xác: những gì Summary không thể thay đổi bằng PromQL

### 6.1. Quantile đã được tính theo thời gian ở ứng dụng

Ví dụ **MaxAge=10 phút** trong Go nghĩa là p99 được ước lượng dựa trên quan sát trong một cửa sổ gần đây khoảng 10 phút do client quản lý; ngược lại **_sum/_count** vẫn tích lũy lâu dài. Prometheus scrape mỗi 15 giây chỉ lấy lại kết quả ước lượng đang có tại thời điểm scrape.

~~~mermaid
flowchart LR
  A["Request latency trong 10 phút gần nhất"] --> B["Thuật toán streaming tại ứng dụng"]
  B --> C["p50 / p90 / p99 đã tính"]
  C --> D["Prometheus scrape mỗi 15 giây"]
  D --> E["Mỗi lần scrape: sample float"]
  E --> F["Grafana vẽ theo thời gian"]
~~~

Nếu dashboard chọn range “1 giờ” và hiển thị chuỗi quantile, nó hiển thị **nhiều lần chụp của quantile 10 phút**. Điều đó **không biến các quantile thành p99 của cả 1 giờ**. Tương tự, khi Grafana thay đổi vùng chọn từ 10 phút sang 24 giờ, cửa sổ tính quantile bên trong client **không thay đổi**.

Không có PromQL nào khôi phục chính xác toàn bộ phân phối request chỉ từ vài quantile, sum và count đã được lưu. Nếu cần cửa sổ linh hoạt như 1 phút, 30 phút, 6 giờ, nên dùng Histogram để tính trên dữ liệu bucket thích hợp.

### 6.2. Khi không có quan sát mới

Với Summary có streaming quantiles, nếu quá thời gian cửa sổ mà không có request mới, một số triển khai có thể xuất quantile là **NaN** hoặc biểu diễn không có đủ dữ liệu hợp lệ. Trong khi đó **_count** vẫn có thể giữ nguyên giá trị tích lũy từ các request trước.

**Không gộp nhầm hai tín hiệu**:

- **up=1**: Prometheus scrape được endpoint metrics.
- **rate(summary_count[5m])≈0**: gần như không có quan sát mới trong 5 phút.
- **quantile là NaN/không có**: dữ liệu phân phối đang thiếu, quá ít hoặc client không xuất quantile.
- **summary quantile thấp**: chỉ có nghĩa phân vị được ước lượng thấp trên cửa sổ có quan sát phù hợp; không chứng minh dịch vụ khỏe khi lưu lượng bằng 0.

Đối với SLO, cần hiển thị **lưu lượng và lỗi** bên cạnh latency. Một latency p99 bằng 0.05 giây khi chỉ có 2 request không phải bằng chứng mạnh bằng một p99 tương tự trên hàng triệu request.

### 6.3. Sai số trong φ khác sai số giá trị

So sánh hai kiểu sai số:

- **Summary (ví dụ Go Objectives):** sai số mục tiêu thường được xác định theo **thứ hạng phân vị**. Một p95 ±0.01 có thể tương ứng một giá trị nằm giữa phân vị thứ 94 và 96 của phân phối; nếu vùng đuôi có bước nhảy lớn, sai khác latency có thể rất lớn.
- **Classic histogram:** phân vị tính bằng **histogram_quantile()**, sai số phụ thuộc độ rộng và vị trí bucket. Đặt nhiều bucket quanh ngưỡng SLO giúp điều khiển sai số trên trục giá trị.
- **Native histogram:** phân vị cũng được ước lượng từ phân phối bucket, thường với độ phân giải tốt hơn và cấu trúc lưu trữ khác classic histogram, tùy schema được chọn.

Do đó, khi mục tiêu là “p95 dưới 300 ms”, phải xét cả **mức chịu sai số gần ngưỡng 300 ms**. Một Summary với sai số φ nhỏ không có nghĩa sai số latency nhỏ như 1 ms.

## 7. Summary, classic histogram và native histogram: chọn loại nào?

| Tiêu chí | Summary có quantiles | Classic histogram | Native histogram |
|---|---|---|---|
| Nơi ước lượng phân vị | Ứng dụng, trước khi scrape | PromQL, từ các bucket tích lũy | PromQL, từ phân phối native |
| Có thể tính quantile bất kỳ sau khi ingest? | Không, chỉ các mức đã cấu hình | Có thể ước lượng theo mức φ tùy ý | Có thể ước lượng theo mức φ tùy ý |
| Gộp quantile giữa nhiều instance | **Không** | **Có**, khi gộp các bucket đúng cách | **Có**, khi các histogram tương thích |
| Có chuỗi **_sum**, **_count** | Có | Có | Count/sum là thành phần của sample native; có thể trích bằng hàm |
| Có chuỗi **_bucket{le=...}** | Không | Có | Không có các chuỗi classic bucket riêng cho native |
| Điều khiển sai số chính | Sai số thứ hạng φ và thuật toán của client | Bucket boundaries | Bucket schema/độ phân giải |
| Cửa sổ quantile | Chọn ở client library | Chọn linh hoạt trong PromQL | Chọn linh hoạt trong PromQL |
| Chi phí ở ứng dụng | Có thuật toán streaming và lưu trạng thái quantile | Chủ yếu tăng các bộ đếm bucket | Cập nhật phân phối native theo schema |
| Nhu cầu thường gặp | Quantile cục bộ không cần gộp hoặc chỉ count/sum | Tương thích môi trường chưa hỗ trợ native | Phân tích phân phối và tổng hợp ở hệ thống hỗ trợ |

Tài liệu Prometheus hiện hành thường ưu tiên **native histogram khi hệ sinh thái hỗ trợ đầy đủ**, rồi classic histogram cho khả năng tương thích. Summary vẫn phù hợp nếu thật sự chỉ cần quantile cục bộ theo cửa sổ cố định, hoặc khi client muốn dùng cặp sum/count để đo chi phí trung bình mà không cần phân phối.

### 7.1. Ví dụ truy vấn p95 của toàn cụm với Histogram

Giả sử cùng dịch vụ đã được instrument với **classic histogram** có base name **checkout_duration_seconds**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(checkout_duration_seconds_bucket[5m])
  )
)
~~~

Với **native histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_duration_seconds[5m])
  )
)
~~~

Trong hai truy vấn, **rate() được tính trước khi gộp** để xử lý Counter reset trên từng instance. Với classic histogram, nhãn **le** phải được giữ khi gộp bucket để hàm quantile biết các ranh giới. Với native histogram, thông tin bucket nằm trong sample, nên không có nhãn **le** cần giữ.

**Không áp dụng hai truy vấn này trực tiếp cho quantile của Summary**: cùng một tên base metric không bảo đảm cùng kiểu dữ liệu. Khi thiết kế lại instrumentation, tránh đặt đồng thời Summary và Histogram với cùng tên trong cùng registry nếu gây trùng metric family; hãy xác định chiến lược chuyển đổi và cập nhật dashboard/rules.

### 7.2. Khi nào có thể dùng Summary chỉ với sum/count?

Khi mục tiêu là **request rate** hoặc **mean latency**, cặp **_count/_sum** của Summary đủ cho nhiều câu hỏi:

~~~promql
# Tốc độ request theo service
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)

# Mean latency theo service
sum by (service) (rate(http_request_duration_seconds_sum[5m]))
/
sum by (service) (rate(http_request_duration_seconds_count[5m]))
~~~

Những phép tính này vẫn tổng hợp giữa nhiều instance **nếu nhãn và đơn vị nhất quán**. Nhưng nếu SLO đặt mục tiêu “95% request dưới 300 ms”, **mean latency không cho biết tỷ lệ request dưới 300 ms**. Cần histogram (hoặc counter đếm riêng số request đạt ngưỡng) để tính tỷ lệ đạt SLO theo toàn hệ thống.

## 8. Thiết kế dashboard, recording và alerting rules

### 8.1. Dashboard theo hai lớp thông tin

Một dashboard có Summary nên hiển thị:

1. **Quantile theo từng instance/route** để tìm replica có đuôi latency bất thường; rõ chú thích đây là quantile phía client.
2. **Request rate** từ **rate(_count[5m])** để nhận diện lưu lượng thấp hoặc mất traffic.
3. **Mean latency gộp** từ **rate(_sum)/rate(_count)**; không hiển thị trung bình các quantile của replicas như p95 toàn hệ thống.
4. **Error rate** từ một Counter riêng theo kết quả nghiệp vụ nếu cần đánh giá SLA/SLO lỗi.
5. **Scrape health** từ **up** và tín hiệu **scrape_duration_seconds** để phân biệt lỗi instrumentation với lỗi endpoint.

Ví dụ trong Grafana, một biểu đồ **checkout_duration_seconds{quantile="0.99"}** có thể gồm nhiều đường (mỗi replica/route). Không gọi biểu đồ này là “p99 toàn dịch vụ”. Khi cần một KPI duy nhất cho toàn dịch vụ, hãy chọn một metric có khả năng aggregate như Histogram.

### 8.2. Recording rules cho mean latency

Một recording rule hợp lệ cho độ trễ trung bình theo route:

~~~yaml
groups:
  - name: checkout-summary
    interval: 30s
    rules:
      - record: route:checkout_duration_seconds:mean5m
        expr: |
          sum by (route) (
            rate(checkout_duration_seconds_sum[5m])
          )
          /
          sum by (route) (
            rate(checkout_duration_seconds_count[5m])
          )
      - record: route:checkout_requests:rate5m
        expr: |
          sum by (route) (
            rate(checkout_duration_seconds_count[5m])
          )
~~~

Cần bảo đảm route có đủ lưu lượng để mean có ý nghĩa và xử lý trường hợp mẫu số bằng 0. Hai recording rules này cho ra số float bình thường; **không tạo phân phối mới** cho PromQL để tính p95.

### 8.3. Cảnh báo quantile cục bộ và điều kiện lưu lượng

Ví dụ alert khi p99 của một instance cao hơn **0.4 giây** trong 5 phút, đồng thời mỗi giây có trung bình ít nhất 0.1 quan sát trong 5 phút:

~~~yaml
groups:
  - name: checkout-summary-alerts
    rules:
      - alert: CheckoutInstanceHighP99
        expr: |
          (
            checkout_duration_seconds{quantile="0.99"} > 0.4
          )
          and on (job, instance, route, result)
          (
            rate(checkout_duration_seconds_count[5m]) > 0.1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "p99 checkout cao trên một instance"
          description: "Giá trị p99 vượt 0.4 giây theo cửa sổ Summary của client."
~~~

**Lưu ý:**

- Alert trên đánh giá **mỗi nhóm instance/route/result**, không phải SLO p99 gộp toàn hệ thống.
- Nhãn đặt trong **on(...)** phải khớp tập nhãn thực tế. Nếu exporter/ứng dụng không có **result** hoặc nhãn bổ sung khác, cần chỉnh quy tắc match cho phù hợp.
- Cửa sổ **for: 5m** là thời gian một điều kiện alert phải liên tục đúng; nó **không thay đổi MaxAge** của Summary phía client.
- Nếu Summary **không xuất quantile="0.99"**, biểu thức bên trái rỗng. Cần kiểm tra từ nguồn instrumentation trước khi tạo alert.
- Nên giám sát riêng việc scrape mất dữ liệu (ví dụ **up == 0**) và không có request, tránh xem “không có quantile” như hệ thống đang nhanh.

### 8.4. Thận trọng khi đưa quantile vào SLO

Một alert từ Summary cục bộ như trên hữu ích cho **chẩn đoán một replica**. Với một dịch vụ nhiều replica và SLO kiểu “95% request trong 5 phút nhanh hơn 300 ms”, công thức đúng thường dựa trên **tổng số request đạt ngưỡng / tổng request** sau khi cộng dữ liệu từ tất cả instance. Classic histogram có bucket khớp ngưỡng 0.3 giây hoặc native histogram có độ phân giải phù hợp sẽ giúp thực hiện phép tính này.

Không dùng **max(instance_p95)**, **avg(instance_p95)** hay **sum(instance_p95)** làm tỷ lệ SLO toàn dịch vụ. Ngay cả quantile cục bộ rất chính xác vẫn thiếu thông tin phân phối để hợp nhất.

## 9. Cardinality và chi phí của Summary

Với **Q** quantiles được xuất, một Summary cơ bản thường sinh **Q + 2** chuỗi thời gian cho mỗi tổ hợp nhãn: Q chuỗi quantile cộng một chuỗi **_sum** và một **_count**.

Ví dụ:

- **8 instance** chạy dịch vụ.
- **6 route** được instrument.
- **3 result** có thể xuất.
- **3 quantiles** được cấu hình: p50, p90, p99.

Số chuỗi tối đa của phần Summary cơ bản trong giả định này là:

~~~text
8 × 6 × 3 × (3 quantiles + 2 counters)
= 720 time series
~~~

Con số này không bao gồm metric phụ như **_created** và không phải số đo thực tế. Nếu cùng metric được xuất ở hai Prometheus replica độc lập, mỗi TSDB có bộ series riêng. Cardinality tăng theo số lượng **bộ giá trị label**, nên thêm một label **order_id** có hàng triệu giá trị còn nghiêm trọng hơn việc thêm một vài quantiles.

Chi phí của Summary có hai phần:

- **Trong ứng dụng:** cập nhật mỗi quan sát, duy trì thuật toán streaming và cửa sổ quantile, CPU/RAM có thể tăng theo số lượng tổ hợp nhãn và mức độ chính xác yêu cầu.
- **Trong Prometheus:** scrape và ingest Q+2 chuỗi float cho mỗi tổ hợp, kèm WAL, index, query và retention. Bản thân Summary quantile không tạo thêm histogram buckets trong TSDB.

Quy tắc thiết kế:

1. **Chọn quantiles có mục đích:** không cần xuất hàng chục mức nếu dashboard chỉ nhìn p50 và p99.
2. **Giữ nhãn có cardinality hữu hạn:** route template thay vì URL chứa ID; result từ danh sách được chuẩn hóa.
3. **Tránh chia theo request/user:** dùng log/tracing khi cần truy vết từng giao dịch.
4. **Kiểm tra phiên bản client:** có thư viện không xuất quantiles dù loại metric là Summary; không dự đoán cardinality chỉ từ tên kiểu metric.
5. **Đánh giá khi tăng replica:** số instance lớn làm chi phí tăng, nhưng quantile của Summary vẫn không thể gộp thành quantile toàn dịch vụ.

## 10. Sự cố thường gặp khi dùng Summary

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| Thấy **_sum**, **_count** nhưng không thấy **quantile** | Client không hỗ trợ tính quantile hoặc chưa cấu hình Objectives | Kiểm tra instrumentation và thư viện; Python Summary thường chỉ xuất sum/count |
| P99 trên Grafana là **NaN** hoặc mất điểm | Không có quan sát trong cửa sổ, dữ liệu quá ít, hoặc trạng thái client | Kiểm tra lưu lượng từ **rate(_count)** và scrape health |
| Thêm **rate()** vào quantile cho biểu đồ lạ | Quantile không phải Counter | Truy vấn quantile trực tiếp; rate chỉ áp dụng với _count/_sum phù hợp |
| P95 tính bằng **avg(instance p95)** khác kết quả theo log | Trung bình các quantile sai về toán học | Dùng classic/native histogram để aggregate đúng |
| Mean latency toàn cụm bị sai | Lấy trung bình các mean theo instance không theo trọng số | Cộng **rate(_sum)**, cộng **rate(_count)** rồi chia |
| Mean không có dữ liệu dù scrape thành công | Mẫu số bằng 0 hoặc thiếu quan sát | Xem **rate(_count)**, số series và nhãn match |
| **histogram_quantile()** trả rỗng trên Summary | Summary không xuất bucket histogram | Dùng quantile phía client; muốn quantile gộp phải instrument Histogram |
| Dashboard đổi vùng thời gian mà p99 gần như không đổi | Cửa sổ quantile do client quyết định, không phải Grafana | Xem **MaxAge**; chọn Histogram để thay đổi cửa sổ truy vấn |
| CPU/RAM ứng dụng tăng khi thêm quantiles | Thuật toán streaming và quá nhiều tập label | Giảm quantiles, label cardinality hoặc đổi chiến lược instrument |
| Phân vị trở về thấp/rỗng sau restart | Bộ ước lượng reset, cửa sổ quan sát chưa đủ | So sánh thời điểm triển khai với request rate và uptime |
| Tốc độ của **_sum** âm/không hợp lý | Có quan sát âm hoặc counter reset/phần tính bị lỗi | Kiểm tra ngữ nghĩa dữ liệu, reset và hàm PromQL phù hợp |
| Cùng một job có cả Summary và Histogram khác định dạng | Dashboard/rules dùng sai họ metric | Kiểm tra dạng exposition thực tế và chuyển dần truy vấn |

**Quy trình chẩn đoán hiệu quả:** mở endpoint **/metrics** hoặc truy vấn trực tiếp trên Prometheus để xác định các tên series thực có; kiểm tra **up**, bộ label, **_count**, **_sum** và quantile; đọc cấu hình thư viện client; đối chiếu PromQL; sau đó kiểm tra dashboard và recording/alerting rules. Nếu Summary có sum/count mà không có quantile, điều này có thể hoàn toàn đúng theo thiết kế.

## 11. Bài thực hành: thiết kế Summary cho API nhiều replica

**Bối cảnh:** dịch vụ checkout có ba replica và một endpoint **/checkout**. Yêu cầu quan sát là:

- Biết số request/giây và mean latency toàn dịch vụ.
- Biết p99 cục bộ của mỗi replica trong một cửa sổ khoảng 10 phút.
- Có cảnh báo khi một replica có latency cao với lưu lượng đủ lớn.
- Không để số lượng series bùng nổ khi có thêm người dùng.

### 11.1. Cài đặt và scrape

1. Tạo Go Summary như mục 3 với **Objectives** cho p50, p90, p99 và nhãn **route**, **result**.
2. Chạy ứng dụng trên ba replica, mỗi replica có HTTP endpoint metrics riêng. Gắn route bằng mẫu chuẩn hóa **/checkout**.
3. Cấu hình Prometheus scrape các endpoints theo lịch:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout_api
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
          - checkout-3:8080
        labels:
          service: checkout
          environment: lab
~~~

Các host trên là minh họa, phải có thể phân giải trong mạng thử nghiệm. Đảm bảo **/metrics** có phản hồi hợp lệ trước khi phân tích PromQL.

### 11.2. Thực hiện các truy vấn

**a. Xem các quantiles cục bộ:**

~~~promql
checkout_duration_seconds{job="checkout_api"}
~~~

**b. Xem p99 của từng instance:**

~~~promql
checkout_duration_seconds{
  job="checkout_api",
  quantile="0.99"
}
~~~

**c. Tính tốc độ request toàn dịch vụ:**

~~~promql
sum(rate(checkout_duration_seconds_count{job="checkout_api"}[5m]))
~~~

**d. Tính mean latency toàn dịch vụ:**

~~~promql
sum(rate(checkout_duration_seconds_sum{job="checkout_api"}[5m]))
/
sum(rate(checkout_duration_seconds_count{job="checkout_api"}[5m]))
~~~

**e. Theo dõi mất khả năng scrape:**

~~~promql
up{job="checkout_api"} == 0
~~~

**f. Tự thử phép tính sai có chủ đích:**

~~~promql
avg(checkout_duration_seconds{job="checkout_api",quantile="0.99"})
~~~

Giải thích vì sao biểu thức **f** chỉ trả **trung bình của các p99 cục bộ**, không trả p99 của tập tất cả request. Thử thay bằng **max()** và giải thích vì sao “p99 lớn nhất của ba replica” vẫn khác p99 toàn dịch vụ.

### 11.3. Thử các tình huống vận hành

- **Tăng độ trễ ở một replica:** thêm thời gian chờ tại một instance; quan sát p99 cục bộ và mean toàn dịch vụ. Mean có thể thay đổi ít hơn vì các replica còn lại xử lý nhiều request nhanh.
- **Giảm lưu lượng:** ngừng gọi **/checkout** đủ lâu; kiểm tra **_count** không đổi, **rate(_count)** gần 0, còn quantile có thể thành NaN/không có dữ liệu tùy implementation.
- **Thử label xấu trên môi trường lab:** giả sử thêm **request_id** vào từng quan sát, ước lượng số series tạo ra rồi giải thích vì sao không được triển khai.
- **Đổi khoảng chọn trên Grafana:** từ 15 phút sang 24 giờ; ghi nhận p99 vẫn phản ánh cửa sổ tính toán của client tại từng thời điểm scrape.
- **Chuyển yêu cầu SLO sang toàn cụm:** đề xuất classic hoặc native histogram, chọn bucket/độ phân giải phù hợp và viết lại truy vấn thay cho phép trung bình p99.

### 11.4. Câu hỏi tự đánh giá và đáp án

**Câu 1:** Một Summary không xuất chuỗi **{quantile="0.95"}** nhưng có **_sum** và **_count** có bị lỗi không?

**Đáp án:** Không nhất thiết. Client có thể không hỗ trợ hoặc không cấu hình quantile. Summary chỉ có sum/count vẫn hợp lệ.

**Câu 2:** **_sum = 100 giây** và **_count = 200** có khẳng định mean 5 phút gần nhất là 0.5 giây không?

**Đáp án:** Không. Đó là mean tích lũy từ lúc các bộ đếm được tạo/reset. Muốn mean trong 5 phút phải lấy rate hoặc increase của cả _sum và _count trên cửa sổ 5 phút rồi chia.

**Câu 3:** Hai instance có p95 lần lượt 0.1 và 0.5 giây, vậy p95 toàn dịch vụ có bằng 0.3 giây không?

**Đáp án:** Không đủ dữ liệu để xác định. Không thể tính quantile của hợp hai phân phối chỉ từ hai quantile cục bộ.

**Câu 4:** Có thể dùng **histogram_quantile(0.95, summary_metric)** không?

**Đáp án:** Không đúng cách. Summary quantile đã là float, không mang histogram buckets. Dùng Histogram nếu cần hàm histogram_quantile.

**Câu 5:** **MaxAge=10 phút** có làm **_count** về 0 sau 10 phút không?

**Đáp án:** Không. MaxAge áp dụng cho quantile streaming theo thư viện, còn _count/_sum là bộ đếm tích lũy, trừ các lần reset.

**Câu 6:** Nếu yêu cầu SLO là “95% request dưới 300 ms trên toàn hệ thống”, nên dùng Summary nào?

**Đáp án:** Summary per-instance không đủ cho tỷ lệ toàn cụm. Chọn Histogram có thể gộp giữa instances (native histogram nếu hỗ trợ, hoặc classic bucket khớp ngưỡng) hay Counter riêng đếm số request đạt ngưỡng.

**Tiêu chí hoàn thành:** giải thích đúng các chuỗi **_sum**, **_count**, **{quantile}**; phân biệt cửa sổ quantile với cửa sổ PromQL; tính đúng request rate và mean toàn cụm; không cộng/trung bình các quantile để ra p99 toàn cụm; kiểm soát cardinality và chọn Histogram khi cần SLO tổng hợp.

## Ghi nhớ

- **Summary** đo các quan sát. Nó luôn có **_count**, **_sum** theo định dạng thông thường; các quantile chỉ được xuất **khi client hỗ trợ/cấu hình**.
- **Quantile của Summary được tính tại ứng dụng** trên cửa sổ mà client quản lý. Prometheus scrape các giá trị float đã tính sẵn.
- **_count** là Counter; **_sum** có hành vi Counter với quan sát không âm. Có thể tổng hợp **rate(_sum) / rate(_count)** giữa nhiều instances để tính mean.
- **Quantiles không thể cộng hoặc trung bình để thành quantile toàn dịch vụ**. Không dùng **histogram_quantile()** trực tiếp trên Summary quantile.
- **Cửa sổ MaxAge của client độc lập với [5m] trong PromQL và vùng thời gian Grafana**. Không khôi phục phân phối từ vài quantile đã ghi.
- **Chọn Histogram khi cần quantile/SLO trên nhiều replica và cửa sổ truy vấn linh hoạt**; tiếp tục kiểm soát nhãn, tần suất scrape và chi phí client/TSDB.

## Tài liệu tham khảo

- [Prometheus – Metric types: Summary](https://prometheus.io/docs/concepts/metric_types/): cơ chế Summary và ba loại chuỗi được xuất.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): quantile, sai số, tổng hợp giữa nhiều instance và lựa chọn loại metric.
- [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_quantile và các hàm xử lý vector.
- [Prometheus – Writing client libraries](https://prometheus.io/docs/instrumenting/writing_clientlibs/): yêu cầu client library đối với Summary và quantile tùy chọn.
- [Prometheus Go client – SummaryOpts](https://pkg.go.dev/github.com/prometheus/client_golang/prometheus#SummaryOpts): Objectives, MaxAge, AgeBuckets và các cấu hình tương ứng.
- [Prometheus – Recording rules](https://prometheus.io/docs/practices/rules/): gộp các tỷ số và thực hành đặt tên recording rules.
