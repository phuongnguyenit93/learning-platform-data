# Dùng Heatmap để biểu diễn phân bố thay đổi theo thời gian

Khi một dịch vụ bắt đầu chậm, biểu đồ p95 latency có thể tăng từ 300 ms lên 1.500 ms. Tuy nhiên, **chỉ một đường p95** chưa cho biết chuyện gì xảy ra với toàn bộ request: tất cả request đều chậm hơn, chỉ một nhóm nhỏ rất chậm, hay có hai nhóm request nhanh và chậm xuất hiện song song? Một **Heatmap** giúp nhìn thấy cách các giá trị được **phân bố theo những dải** và **thay đổi qua từng khoảng thời gian**.

Bài học thuộc chương **Phân bố và trạng thái** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong phạm vi module, Grafana dùng Explore, panels, variables, transformations, liên kết metrics–logs–traces, phân quyền và provisioning để điều tra sự cố, với dữ liệu từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Ở đây chúng ta tập trung vào **Heatmap cho phân bố số đo qua thời gian**, đặc biệt là độ trễ request; đồng thời học cách kiểm tra kiểu dữ liệu và chọn biểu đồ phù hợp, thay vì chỉ chọn một visualization có màu sắc hấp dẫn.

Sau bài này, bạn có thể:

- Giải thích ba chiều của Heatmap: **thời gian**, **dải giá trị** và **cường độ/số lượng quan sát**.
- Phân biệt Heatmap với Time series, Histogram tĩnh, Stat, State timeline và Status history.
- Nhận biết bucket histogram **cộng dồn** của Prometheus và phân biệt chúng với **số lượng trong từng dải**.
- Cấu hình Heatmap có trục, đơn vị, khoảng chia, bảng màu và bộ lọc giúp người trực đọc đúng.
- Đọc các dấu hiệu phân bố dịch chuyển, đuôi dài, hai đỉnh, mất dữ liệu và biến động do số lượng mẫu.
- Dùng Heatmap kết hợp request rate, error rate, logs và traces để tìm giả thuyết điều tra.
- Thử nghiệm và ghi lại một Heatmap có thể tái hiện, không che khuất lỗi dữ liệu bằng phép làm mượt.

## 1. Heatmap trả lời câu hỏi gì?

Hãy tưởng tượng bạn quan sát **latency của dịch vụ checkout** trong 15 phút. Nếu vẽ Time series p95, mỗi thời điểm chỉ còn một con số đại diện. Nếu vẽ Heatmap, mỗi cột thời gian có nhiều ô tương ứng các dải latency khác nhau; màu cho biết có bao nhiêu quan sát rơi vào từng dải (hoặc mật độ/tỷ lệ tương ứng, tùy cách dữ liệu được chuẩn hóa).

| Chiều | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Trục X** | Bucket/khoảng thời gian | 10:00–10:05, 10:05–10:10, 10:10–10:15 |
| **Trục Y** | Bucket/dải của đại lượng được đo | 0–100 ms, 100–300 ms, 300 ms–1 s, trên 1 s |
| **Màu mỗi ô** | Cường độ dữ liệu trong **giao điểm** thời gian × dải | 25 request có latency trên 1 s trong khoảng 10:05–10:10 |

Điều quan trọng là: **màu không có một đơn vị mặc định**. Nó có thể biểu diễn số request, số quan sát/giây, mật độ hay phần trăm sau khi xử lý. Phải đọc tiêu đề, legend và ngữ nghĩa đầu vào trước khi kết luận.

### Ví dụ bằng số trước khi tô màu

Giả sử dữ liệu sau đây là **số request thực sự thuộc từng dải**, đã được gom theo các khoảng **không chồng lấn** và đủ độ bao phủ. Không phải dữ liệu sản xuất:

| Dải latency | 10:00–10:05 | 10:05–10:10 | 10:10–10:15 |
| --- | ---: | ---: | ---: |
| 0–100 ms | 130 | 100 | 135 |
| Trên 100–300 ms | 70 | 80 | 75 |
| Trên 300 ms–1 s | 20 | 40 | 18 |
| Trên 1 s | 5 | 25 | 7 |
| **Tổng request** | **225** | **245** | **235** |

Một Heatmap tạo từ bảng này sẽ thấy ô **trên 1 s** đậm hơn rõ trong khoảng **10:05–10:10**. Tổng traffic chỉ tăng từ 225 lên 245 trong mỗi khoảng năm phút; vì vậy không thể giải thích toàn bộ sự thay đổi bằng số request lớn hơn. Trong ví dụ này, **tỷ trọng request trên 1 s** tăng từ khoảng 2,2% lên 10,2%, rồi về khoảng 3,0%.

Như vậy câu hỏi tiếp theo là: **request nào bị chậm, chậm ở route/region nào và sự cố bắt đầu cùng thời điểm với điều gì?** Heatmap giúp phát hiện đặc tính phân bố, không tự xác định nguyên nhân gốc.

### Một mô hình trực quan

```mermaid
flowchart LR
    A["Request latency từng quan sát"] --> B["Chia theo khoảng thời gian"]
    B --> C["Chia tiếp theo dải latency"]
    C --> D["Đếm hoặc tính mật độ mỗi ô"]
    D --> E["Heatmap: X=time, Y=latency, màu=cường độ"]
    E --> F["Chọn vùng bất thường để drilldown"]
    F --> G["Prometheus metrics / Loki logs / Tempo traces"]
```

## 2. Khi nào nên chọn Heatmap, khi nào không?

| Visualization | Tốt cho câu hỏi | Hạn chế khi dùng sai ngữ cảnh |
| --- | --- | --- |
| **Heatmap** | Phân bố latency, kích thước payload, thời lượng job thay đổi theo thời gian ra sao? | Cần đủ dữ liệu và các bucket đúng nghĩa; khó xem giá trị chính xác của từng request |
| **Time series** | p95, p99, request rate hoặc error rate tăng lúc nào? | Các đường percentile có thể che hai nhóm hoặc phần đuôi phân bố |
| **Histogram** (không nhấn trục thời gian) | Phân bố một đại lượng trong **một khoảng được chọn** là gì? | Không nhìn rõ khi nào phân bố thay đổi |
| **Stat/Gauge** | Một KPI hoặc trạng thái hiện tại là bao nhiêu? | Làm mất hình dạng và biến động của phân bố |
| **Table** | So sánh nhiều thuộc tính giữa services/routes/regions? | Không biểu diễn dễ dàng toàn bộ phân bố theo thời gian |
| **State timeline/Status history** | Trạng thái rời rạc (Healthy, Warning, Critical, Deploying) thay đổi lúc nào? | Không dùng thay Heatmap của nhiều giá trị latency liên tục |
| **Logs/Trace view** | Điều gì xảy ra trong một sự kiện/request cụ thể? | Không tự thể hiện phân bố thống kê của toàn bộ traffic |

Trong chương **Phân bố và trạng thái**, cần tránh đánh đồng Heatmap với **State timeline**. Heatmap có thể có nhiều dải latency xuất hiện đồng thời tại cùng một thời điểm; State timeline thường trình bày trạng thái theo đối tượng hoặc chuỗi trạng thái. Màu “đỏ” trên hai biểu đồ có thể mang ý nghĩa hoàn toàn khác nhau: **nhiều mẫu thuộc một dải** so với **một trạng thái nguy cấp**.

**Quy tắc thực dụng:** chọn Heatmap khi bạn cần **hình dạng phân bố** theo thời gian. Khi chỉ muốn biết p95 có vượt SLO hay không, Time series và cảnh báo có thể trực tiếp hơn; khi đã thấy phân bố bất thường, mở logs/traces để tìm request cụ thể.

## 3. Nguồn dữ liệu nào phù hợp làm Heatmap?

Heatmap cần dữ liệu để biết **mỗi dải giá trị trong mỗi khoảng thời gian có bao nhiêu quan sát**. Có hai cách cung cấp về mặt khái niệm:

1. **Quan sát gốc:** nhiều giá trị số có timestamp, ví dụ các độ trễ request riêng lẻ. Grafana hoặc tầng xử lý phù hợp thực hiện bucket hóa. Cần kiểm tra panel/data source có hỗ trợ định dạng đầu vào và lượng dữ liệu có an toàn để truyền về hay không.
2. **Các bucket đã được tổng hợp:** nguồn trả số đếm hoặc tốc độ ở mỗi dải theo thời gian, ví dụ histogram latency từ Prometheus. Cần bảo đảm **mỗi ô mang số quan sát của đúng dải**, không nhầm với bộ đếm tích lũy.

| Nguồn | Dạng dữ liệu | Điều cần kiểm tra |
| --- | --- | --- |
| **Prometheus** | Classic histogram `_bucket` có label `le`; native histogram nếu phiên bản hỗ trợ | Buckets là **cumulative** hay đã chuyển sang non-cumulative; unit và cửa sổ `rate/increase` |
| **Loki** | Logs chứa trường duration được parse hoặc các metric queries từ logs | Raw log lines có chuyển thành dữ liệu số theo bucket được không; line limit, sampling/filter |
| **Tempo** | Traces/spans với duration, có thể được tổng hợp qua metrics generator hoặc nguồn phù hợp | Traces có lấy mẫu; search results không tự là histogram đầy đủ của mọi request |
| **Nguồn SQL/tương thích** | Bảng đã group theo time bucket × value bucket, với count | Trường thời gian, lower/upper bounds, số đếm, schema và timezone |

**Không có quy tắc rằng chọn visualization Heatmap sẽ tự biến mọi truy vấn log hoặc trace thành histogram.** Plugin phải trả data frames có cấu trúc mà panel đang sử dụng được. Cần xác minh kết quả thật qua Explore và Inspect → Data.

## 4. Hiểu đúng Prometheus classic histogram trước khi vẽ

Độ trễ request thường được instrument bằng histogram. Với **classic histogram**, Prometheus có các time series:

- `http_request_duration_seconds_bucket{le="..."}`: **counter cộng dồn** số quan sát có giá trị **nhỏ hơn hoặc bằng** ranh giới `le`.
- `http_request_duration_seconds_count`: tổng số quan sát.
- `http_request_duration_seconds_sum`: tổng giá trị đã quan sát, tính theo giây khi metric duration có đơn vị seconds.

Tên metric là ví dụ; phải kiểm tra hệ thống có instrument metric tương ứng và histogram buckets có ranh giới nào.

### 4.1. Cumulative bucket không phải số lượng trong riêng từng dải

Trong khoảng 10:05–10:10 của bảng mục 1, hãy xét bốn ranh giới **0,1 s; 0,3 s; 1 s; +Inf**. Kết quả cộng dồn có thể là:

| Label `le` | Số request có latency ≤ ranh giới | Ý nghĩa |
| --- | ---: | --- |
| `0.1` | 100 | 100 request có latency ≤ 100 ms |
| `0.3` | 180 | Bao gồm cả 100 request ở bucket trước |
| `1.0` | 220 | Bao gồm cả 180 request ≤ 300 ms |
| `+Inf` | 245 | Tổng tất cả request trong khoảng |

Muốn có số quan sát trong **mỗi dải không chồng lấn**:

```text
0–100 ms:       100
>100–300 ms:    180 - 100 = 80
>300 ms–1 s:    220 - 180 = 40
>1 s:           245 - 220 = 25
```

Nếu tô trực tiếp 100, 180, 220, 245 như thể chúng là **bốn dải riêng biệt**, hàng `+Inf` luôn đậm nhất vì chứa mọi quan sát. Heatmap sẽ sai ngữ nghĩa, mặc dù các con số nguồn đều đúng.

**Cần phân biệt hai bước:**

1. **Counter theo thời gian → lượng tăng/tốc độ:** `rate` hoặc `increase` trên từng series `_bucket`, có xử lý counter reset.
2. **Bucket cộng dồn theo ranh giới → bucket riêng biệt:** lấy chênh lệch giữa các ranh giới `le` liên tiếp cho cùng nhóm/cửa sổ.

Một số phiên bản Grafana và plugin Prometheus cung cấp định dạng truy vấn hoặc đường chuyển đổi dữ liệu cho Heatmap (ví dụ tùy chọn **Format = Heatmap** theo khả năng phiên bản). Khi đó phải **kiểm tra data frame cuối** xem việc chuyển cumulative → per-bucket đã được thực hiện chưa. Không tự trừ thêm lần nữa nếu data source đã chuyển, cũng không bỏ qua chuyển đổi nếu panel đang nhận cumulative values.

### 4.2. Chạy query Prometheus cho histogram latency

Giả sử `http_request_duration_seconds_bucket` có labels `service`, `environment`, `instance` và `le`, dùng:

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="lab"
    }[$__rate_interval]
  )
)
```

Query này trả **tốc độ quan sát/giây cộng dồn theo ranh giới `le`** tại mỗi điểm đánh giá. Nó **chưa phải** số quan sát riêng ở mỗi dải. Nếu hiển thị thành Heatmap, cần chọn luồng định dạng/biến đổi phù hợp của phiên bản Grafana để mỗi ô màu biểu diễn **đúng dải**.

Khi Grafana dùng một cửa sổ động `$__rate_interval`, kết quả được làm mượt theo cửa sổ đó và phụ thuộc nhịp scrape. Giá trị màu sau khi chuyển sang bucket riêng, nếu vẫn là rate, mang đơn vị **quan sát/giây trong mỗi dải**, không phải số request trong một ô thời gian.

Nếu cần **số quan sát ước tính trong một cửa sổ**, có thể thử:

```promql
sum by (le) (
  increase(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="lab"
    }[5m]
  )
)
```

Lúc này mỗi series là **lượng tăng counter cộng dồn theo `le` trong cửa sổ 5 phút nhìn lùi**, vẫn cần chuyển sang bucket riêng nếu vẽ theo dải. Chạy nó dưới dạng **Range** mỗi phút tạo các cửa sổ năm phút **chồng nhau**, vì vậy không được cộng tất cả các ô theo X rồi gọi là tổng request trong kỳ. Nếu mục tiêu là những khoảng thời gian độc lập, phải thiết kế cách bucket hóa thời gian tương ứng ở nguồn/panel và kiểm chứng bằng tổng count trên khoảng.

### 4.3. Chọn một nhóm nhãn nhất quán

Nếu cần Heatmap **theo một dịch vụ**, dùng `sum by (le)` sau khi lọc `service`/`environment`. Nếu muốn Heatmap riêng cho mỗi route hoặc region, phải giữ nhóm nhãn phù hợp và **định nghĩa rõ đang hiển thị nhóm nào**; không được lẫn buckets của các nhóm khác nhau vào cùng một phân bố.

Hãy tránh giữ `instance`, `pod`, `path` chứa ID hay các nhãn cardinality cao nếu mục tiêu là Heatmap toàn service. Một số panels/versions có thể xử lý nhiều nhóm histogram khác nhau theo cách không mong đợi. Trước khi ghép, xác minh các series có cùng đơn vị, schema buckets và quy tắc tổng hợp.

### 4.4. Đối chiếu với request rate và p95

Query tổng số quan sát mỗi giây:

```promql
sum(
  rate(
    http_request_duration_seconds_count{
      service="checkout",
      environment="lab"
    }[$__rate_interval]
  )
)
```

Với histogram có cấu trúc đúng, tổng các **per-bucket rates** của cùng nhóm/cửa sổ nên xấp xỉ tốc độ từ `_count` hoặc bucket `+Inf`. Nếu không khớp, kiểm tra nhãn, time window, counter reset, transformations, dữ liệu thiếu và cách đổi units.

Query p95 để đặt bên cạnh Heatmap:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

Đây là **Time series của p95 latency ước lượng**, không phải nguồn dữ liệu để tái dựng mọi bucket Heatmap. Một đường p95 được tính từ các bucket sẽ mất nhiều thông tin về hình dạng phân bố. Không thể đảo ngược chính xác từ một chuỗi p95 để lấy số request trong từng dải.

### 4.5. Native histogram khác classic histogram

Prometheus có hỗ trợ **native histogram** ở các cấu hình/phiên bản phù hợp. Native histogram không sử dụng cùng sơ đồ series `_bucket{le=...}` như classic histogram, và Grafana/plugin có thể có mức hỗ trợ khác nhau theo phiên bản.

Không áp dụng nguyên văn query `_bucket` hoặc giả định mọi Heatmap đều đọc được native histogram. Trước khi thiết kế, kiểm tra **kiểu metric thực tế**, khả năng query/backend, định dạng dữ liệu trả về và cơ chế chuyển thành bins của visualization đang triển khai.

## 5. Thiết kế trục X: chia thời gian đủ để thấy sự cố

Trục X thường chia time range thành các **time buckets**. Một lỗi latency tăng trong hai phút sẽ không rõ nếu dashboard gom tất cả quan sát vào một ô 30 phút.

| Mục đích | Time range | Độ rộng time bucket để thử | Điều cần lưu ý |
| --- | --- | --- | --- |
| Điều tra đỉnh lỗi ngắn | 30–60 phút | 30 giây–2 phút, nếu dữ liệu đủ | Có thể xuất hiện ô thưa ở traffic thấp |
| Nhìn xu hướng ca trực | 6–12 giờ | 2–10 phút | Cân bằng độ mịn và số lượng ô |
| So sánh ngày | 24 giờ | 5–30 phút | Đỉnh ngắn có thể hòa vào trung bình |
| Khảo sát nhiều ngày | 7 ngày | 15–60 phút | Cần kiểm tra retention, hiệu năng và tải queries |

Các khoảng trên chỉ là **gợi ý minh họa**, không phải mặc định cố định của Grafana. Chúng phụ thuộc traffic, scrape interval, kích thước panel và mục tiêu điều tra.

### Phân biệt step với calculation window

Nếu Prometheus trả một giá trị `rate(...[5m])` mỗi **1 phút**, mỗi điểm được tính trên **năm phút lịch sử** và các cửa sổ chồng nhau. Trục X của Heatmap có thể hiển thị một ô/phút, nhưng không có nghĩa đó là số request mới chỉ trong phút ấy.

`$__interval` của Grafana thường phản ánh độ phân giải mong muốn; `$__rate_interval` giúp cửa sổ `rate/increase` đủ sample trong ngữ cảnh Prometheus. **Hai biến không đồng nghĩa**. Thay một biến bằng biến kia vì màu quá nhạt có thể làm đổi ý nghĩa thống kê.

Khi chia sẻ kết quả của một ô Heatmap trong sự cố, ghi:

1. **From/To** tuyệt đối và múi giờ.
2. **Step/time bucket** theo trục X.
3. **Calculation window** của query, ví dụ `[5m]` hoặc giá trị nội suy của `$__rate_interval`.
4. **Đơn vị màu** và các ranh giới value buckets.

Nếu đổi time range hoặc kéo panel rộng hơn làm đỉnh Heatmap thay đổi, hãy so lại bốn thông số trước khi kết luận backend trả dữ liệu sai.

## 6. Thiết kế trục Y: những dải giá trị nào có ý nghĩa?

Trục Y phải biểu diễn **đại lượng và units** mà người đọc hiểu. Với latency, dữ liệu Prometheus thường dùng **giây**, còn người vận hành thích đọc **mili giây**. Một ranh giới `le="0.5"` thường là **0,5 giây = 500 ms**, không phải 0,5 ms.

### Linear buckets và logarithmic buckets

| Cách chia | Ví dụ dải latency | Hợp với |
| --- | --- | --- |
| **Tuyến tính (linear)** | 0–100, 100–200, 200–300 ms, ... | Phân bố tập trung trong khoảng hẹp, muốn so độ lệch đều |
| **Phi tuyến/nhân (logarithmic)** | 10–20, 20–40, 40–80, 80–160 ms, ... | Dữ liệu trải trên nhiều bậc độ lớn |
| **Buckets do nguồn quyết định** | ≤ 0,1s; ≤ 0,3s; ≤ 1s; +Inf | Classic histogram có ranh giới cố định trong instrumentation |

Với classic histogram, việc ranh giới có tính chất log không đồng nghĩa có thể tạo thêm bucket chi tiết ở giữa hai `le` đã instrument. Nếu source chỉ có hai ranh giới 300 ms và 1 s, bạn **không có đủ dữ liệu gốc** để biết chi tiết bên trong dải này. Heatmap không thể tái tạo độ phân giải chưa từng được đo.

**Nguyên tắc:** chọn bins trước tiên dựa trên **đại lượng, SLO và nhu cầu quan sát**. Nếu yêu cầu phát hiện request vượt 1 s, cần bucket đủ phù hợp quanh 1 s. Không chỉ chọn dải log vì Heatmap trông bắt mắt.

### Bucket cuối và ký hiệu `+Inf`

Trong classic histogram, bucket `+Inf` là **tổng tất cả quan sát**, không phải những request có latency bằng vô cực. Khi đã chuyển sang các dải riêng, phần trên ranh giới hữu hạn cuối cùng biểu diễn **giá trị lớn hơn ranh giới đó**.

Nếu Heatmap hiển thị dải trên cùng có nhãn `+Inf`, chú giải phải nói rõ đây là **đuôi vượt ngưỡng**, chứ không suy ra các phép đo vô hạn. Trường hợp latency cực lớn có thể cần log/trace cụ thể để xem giá trị chính xác.

## 7. Màu và legend: đậm hơn nghĩa là gì?

Trên Heatmap, màu thường mã hóa **cường độ** mỗi ô. Nếu không ghi đơn vị, người trực rất dễ diễn giải sai.

### Ba kiểu cường độ thường gặp

| Kiểu | Một ô màu có nghĩa | Ưu điểm | Cảnh báo |
| --- | --- | --- | --- |
| **Số đếm** | 25 request rơi vào dải trên 1 s trong time bucket | Phản ánh quy mô tác động | Traffic cao thường làm nhiều ô đậm hơn |
| **Tốc độ** | Trung bình 0,08 request/s trong dải đó ở cửa sổ tính | Dễ so theo thời gian khi window hợp lệ | Không được gọi nhầm là 25 requests |
| **Tỷ lệ theo từng thời điểm** | 10,2% request thuộc dải đó trong cửa sổ | Làm rõ thay đổi hình dạng phân bố | Với ít mẫu, màu dễ dao động; cần xem traffic song song |

Đối với phân bố latency, **dữ liệu đếm/tốc độ** trả lời “có bao nhiêu request chậm”; **tỷ lệ chuẩn hóa** trả lời “phần trăm request chậm tăng hay giảm”. Hai biểu đồ này có thể dẫn tới ưu tiên khác nhau.

Ví dụ: một phút chỉ có 5 requests và 1 request rất chậm → 20% chậm; một phút khác có 5.000 requests và 100 request rất chậm → 2% chậm. Chọn Heatmap theo **tỷ lệ** sẽ nhấn mạnh phút đầu; chọn theo **số lượng** sẽ nhấn mạnh phút sau. Cả hai đều đúng cho hai câu hỏi khác nhau.

### Phối màu và cách đọc

- Dùng bảng màu có độ tương phản đủ tốt và legend chỉ rõ **giá trị màu đại diện cho gì**.
- Nếu một vài ô cực lớn làm phần còn lại quá nhạt, cân nhắc thang màu phi tuyến theo khả năng panel, nhưng **ghi rõ** thang này để không tưởng màu biến thiên tuyến tính.
- Phân biệt **0 quan sát** với **không có dữ liệu**. Không nên tô cùng một màu gây hiểu rằng dịch vụ chắc chắn không có request chậm khi thực tế nguồn đã ngừng phát mẫu.
- Ngưỡng màu của Heatmap để phân biệt mật độ cao **không tự là cảnh báo SLO**. Muốn cảnh báo p95 hay error rate, cần query và alert rule được đánh giá theo cơ chế phù hợp.
- Khi có yêu cầu accessibility, không truyền thông tin chỉ bằng màu: thêm trục có đơn vị, legend, tooltip, tiêu đề và lời mô tả.

Một tooltip Heatmap tốt nên cho người đọc biết **khoảng thời gian, khoảng giá trị và số lượng/tỷ lệ/tốc độ** tại ô được chỉ. Nếu tooltip chỉ có một số mà không rõ đơn vị, cấu hình panel chưa hoàn thành.

## 8. Các dấu hiệu phân bố nên biết cách đọc

### 8.1. Phân bố dịch chuyển lên trên

Các dải latency thấp nhạt dần, các dải trung/cao đậm lên xuyên suốt nhiều time buckets. Điều này gợi ý **nhiều request chậm hơn**, không chỉ một ít outliers. Hãy kiểm tra độ trễ của downstream dependency, CPU, queue hoặc concurrency; vẫn cần bằng chứng logs/traces để chẩn đoán.

### 8.2. Xuất hiện đuôi dài

Phần lớn quan sát vẫn ở latency thấp, nhưng các ô trên 1 s sáng lên trong một khoảng ngắn. Điều này gợi ý một **nhóm request đặc biệt chậm** hoặc những trường hợp retry/timeout. Cần khoanh vùng route, region, payload hoặc traces có spans bất thường.

### 8.3. Hai dải đậm đồng thời

Nếu hai vùng latency rất khác nhau cùng sáng ở một thời điểm, có thể tồn tại **hai nhóm hành vi**: ví dụ cache hit và cache miss, request nhỏ và lớn, hoặc hai khu vực có hạ tầng khác nhau. Không khẳng định “hệ thống phân hai chế độ” trước khi xem cách dữ liệu được nhóm và khả năng thay đổi mix traffic.

### 8.4. Một cột gần như rỗng

Cột ít màu có thể do **ít request**, **không phát sinh sự kiện**, **scrape/ingest lỗi**, **sai time range**, hoặc query không đủ mẫu cho `rate`. Một heatmap rỗng không chứng minh latency đã về 0 ms.

### 8.5. Dải đậm ở mọi giá trị

Khi traffic tăng mạnh, nhiều dải cùng đậm vì **số quan sát tổng tăng**. Phải xem request rate và có thể thử biểu diễn tỷ lệ phân bố theo từng time bucket (nếu luồng dữ liệu cho phép) để biết liệu **hình dạng** phân bố có đổi hay chỉ volume đổi.

### Bảng diễn giải nhanh

| Hình dạng Heatmap | Giả thuyết hợp lý | Chỉ số cần đối chiếu |
| --- | --- | --- |
| Toàn bộ phân bố lên các dải cao | Nhiều request bị chậm hơn | p50/p95, queue depth, downstream latency |
| Chỉ đuôi trên cùng tăng | Một nhóm request có outlier chậm | p99, route, trace span, timeout logs |
| Hai vùng giá trị tách biệt | Hai lớp request hoặc hạ tầng khác nhau | Route, region, cache hit/miss |
| Tất cả ô đậm lên | Traffic tăng hoặc nguồn được bucket hóa khác | Request rate, count, kiểu chuẩn hóa màu |
| Nhiều ô trống đột ngột | Traffic thấp hoặc mất quan sát | `up`, `_count`, ingestion/freshness |
| Dải trên cùng luôn lớn nhất | Có thể đang vẽ cumulative buckets | Data frame, label `le`, phép chuyển bucket |

## 9. Quy trình cấu hình một Heatmap trong Grafana

Các tên menu, tùy chọn bucket sizing và cách nhận pre-bucketed data thay đổi theo phiên bản Grafana và plugin. Quy trình sau cố ý nhấn vào **kiểm chứng kết quả**, không phụ thuộc một ảnh chụp UI cụ thể.

### Bước 1 — Xác định câu hỏi và dữ liệu đầu vào

Ví dụ: **“Trong 60 phút gần đây, phân bố HTTP latency của checkout tại lab dịch chuyển như thế nào?”**

Xác định:

- Đại lượng: latency request, đơn vị **seconds** từ nguồn (hoặc milliseconds nếu đã chuyển đúng).
- Grain: một service tại một environment; thêm region/route chỉ khi mục tiêu cần.
- Nguồn: Prometheus classic histogram của checkout, có buckets và đủ samples.
- Cường độ mong muốn: **observations/second theo mỗi dải**, hoặc **số quan sát trong mỗi time bucket**; không ghi chung “mật độ” khi chưa định nghĩa.

### Bước 2 — Kiểm tra histogram ở Explore

1. Chọn đúng **Prometheus data source** và time range.
2. Chạy query `sum by (le)(rate(...[$__rate_interval]))` từ mục 4.
3. Xem các `le`, quan sát có `+Inf` và ranh giới cần thiết không.
4. Chạy `_count` hoặc đối chiếu bucket `+Inf` để kiểm tra tổng.
5. Xác nhận query không vô tình trộn service/environment/region.

Nếu không có metric histogram, **không bịa dữ liệu bucket**. Có thể đề xuất bổ sung instrumentation thích hợp hoặc dùng một phân bố từ nguồn khác thực sự có dữ liệu.

### Bước 3 — Tạo panel Heatmap và chọn đường nhập dữ liệu

Tạo panel mới, chọn **Heatmap**. Sau đó xác định Grafana đang nhận:

- Dữ liệu quan sát gốc cần **Calculate buckets** trong panel, hay
- Dữ liệu **pre-bucketed** từ query/plugin (đôi khi có tùy chọn định dạng Heatmap hoặc cơ chế tương đương).

Với Prometheus classic histogram, cần xác nhận việc xử lý **cumulative buckets → non-cumulative buckets** tại đường nhập dữ liệu. Một thao tác biến đổi sai ở đây làm tất cả phần trình bày về sau mất ý nghĩa.

### Bước 4 — Cấu hình time buckets và value buckets

- Chọn trục X theo time range, số lượng điểm và mức thay đổi cần quan sát.
- Chọn trục Y theo latency, các ranh giới metric gốc hoặc bucket size được panel hỗ trợ.
- Đặt units: `s`, `ms` hoặc thời lượng đúng; kiểm tra tooltip.
- Không chọn time bucket nhỏ hơn mức dữ liệu đủ tin cậy chỉ để có nhiều ô.
- Không cố chia nhỏ ranh giới classic histogram đã được instrument nếu chỉ có số đếm cộng dồn của các buckets lớn.

### Bước 5 — Đặt thang màu và thông tin hỗ trợ

Đặt legend/tooltip biểu thị **count** hay **observations/s**, không mập mờ. Thử thay thang màu và đối chiếu một ô với dữ liệu nguồn. Nếu cần nhấn mạnh tỷ lệ request chậm, thêm panel **request rate** hoặc một phân bố chuẩn hóa có chủ đích, không coi màu tuyệt đối là tỷ lệ.

### Bước 6 — Kiểm chứng dữ liệu sau transforms

Mở **Inspect → Data** hoặc Query Inspector (nếu giao diện hỗ trợ) để xác nhận:

1. X là thời gian đúng; Y là dải latency, không phải tên instance.
2. Các dải không chồng lấn nếu màu được gọi là **count/rate trong mỗi bucket**.
3. Tổng các dải tương thích với `_count` của cùng service/cửa sổ.
4. Các ô trống, 0 và lỗi query được hiển thị khác nhau khi ý nghĩa khác nhau.
5. Query được lưu đúng data source UID, variables và time range.

**Đừng chỉ dựa vào việc Heatmap đã hiển thị màu** để kết luận cấu hình đúng. Một panel tô được màu từ cumulative buckets vẫn có thể đánh lừa người trực.

### Bước 7 — Bổ sung drilldown

Đặt Heatmap cạnh các panels **request rate**, **error rate** và **p95 latency**. Khi thấy đuôi latency đậm lên trong 10:05–10:10:

- Giữ khoảng thời gian tuyệt đối này khi chuyển sang Explore.
- Chọn route hoặc region tương ứng nếu có cơ sở từ labels.
- Mở Loki logs tìm timeout/chậm; chỉ dùng các trường log có thật.
- Khi log hoặc exemplar có Trace ID, mở đúng Tempo data source để xem waterfall.

Trong một số phiên bản, tính năng nhấp ô trực tiếp để lấy time/value filters có giới hạn; cần kiểm tra cách cấu hình data link của Heatmap thực tế. Không cam kết rằng mọi panel Heatmap đều truyền được chính xác ranh giới bucket khi click.

## 10. Các sai lầm kỹ thuật làm Heatmap “đẹp nhưng sai”

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng trực tiếp `_bucket{le}` cumulative làm số riêng mỗi dải | Dải `+Inf` đậm nhất; đếm trùng quan sát | Chuyển thành non-cumulative và kiểm tra với `_count` |
| Dùng counter thô thay cho `rate/increase` | Màu phản ánh tuổi đời counter, reset sau restart | Xử lý counter reset và window trước khi bucket hóa |
| Gọi giá trị rate là “số request” | Sai đơn vị và mức tác động | Ghi **observations/s** hoặc dùng count/window phù hợp |
| Cộng các cửa sổ `increase(...[5m])` chồng lấn | Tính trùng tổng request | Dùng các cửa sổ không chồng lấn hoặc truy vấn tổng kỳ |
| So sánh hai màu khi traffic rất khác nhưng không xem volume | Nhầm thay đổi volume với thay đổi phân bố | Đặt request rate cạnh Heatmap; cân nhắc tỷ lệ từng bucket |
| Bucket thời gian quá rộng | Che đuôi latency ngắn | Zoom, giảm step khi dữ liệu đủ mẫu |
| Bucket thời gian quá hẹp | Nhiều ô thiếu dữ liệu hoặc dao động do ít mẫu | Kiểm tra scrape/cadence và sample count |
| Chia nhỏ trục Y hơn dữ liệu nguồn | Tạo cảm giác có độ chính xác không tồn tại | Tôn trọng histogram buckets đã instrument |
| Đổi seconds thành milliseconds ở label nhưng không đổi giá trị | Sai ngưỡng và cách đọc latency | Chuyển đơn vị đúng, kiểm tra một bucket |
| Điền 0 mọi ô trống | Che mất scrape/ingest/query lỗi | Giữ trạng thái missing và theo dõi freshness |
| Trộn buckets của nhiều vùng có hành vi khác | Không còn biết vùng nào gây đuôi chậm | Lọc/nhóm theo region trước khi tổng hợp |
| Dùng một vài traces được sampling để tạo heatmap “toàn traffic” | Phân bố không đại diện đầy đủ | Chỉ dùng nếu biết độ bao phủ/sampling; ưu tiên histogram đo toàn traffic |

### Kiểm tra quan trọng: số lượng quan sát có tự nhất quán không?

Giả sử trong một khoảng, các bucket riêng có số đếm 100, 80, 40, 25. Tổng = 245. Nếu `_count` của cùng khoảng là khoảng 245, kết quả hợp lý. Nếu Heatmap được gắn nhãn “số request” nhưng tổng các dải là **745**, có thể bạn đã cộng 100 + 180 + 220 + 245 — tức cộng lại các cumulative counts. Cần sửa dữ liệu trước khi điều chỉnh bảng màu.

Khi dùng `rate`, các giá trị có thể là số thập phân và tổng dải cũng phải so với **`rate(_count)`**, không so với **`increase(_count)`** hoặc số đếm lịch sử.

## 11. Hiệu năng, độ tin cậy và khả năng duy trì

### 11.1. Đừng tải từng request về panel nếu đã có histogram

Một backend nhận hàng triệu requests không nên xuất từng latency riêng lẻ chỉ để trình duyệt tự nhóm thành Heatmap, trừ khi lượng dữ liệu/giới hạn thật sự cho phép và mục tiêu yêu cầu. Histogram metrics cho phép **tổng hợp trước tại nguồn**, giảm dữ liệu truyền và tránh phụ thuộc log line limits.

Tuy nhiên, histogram chỉ cung cấp độ phân giải theo buckets đã định nghĩa. Nếu nhu cầu điều tra yêu cầu phân biệt 200 ms với 220 ms nhưng bucket gốc chỉ tách 100 ms và 1 s, cần thay đổi instrumentation/nguồn phù hợp về lâu dài chứ không chỉ chỉnh Y-axis.

### 11.2. Tránh cardinality quá lớn

Một bộ histogram có nhiều buckets nhân với các chiều `service`, `instance`, `route`, `status`, `region` sẽ tạo số lượng series lớn. Không thêm request ID/trace ID làm label metric histogram. Giữ các chiều có mục đích điều tra rõ ràng và dùng drilldown sang logs/traces cho request cá biệt.

### 11.3. Chú ý scrape, retention và thời gian ingest

Một heatmap trống có thể do time range không chứa sample hoặc service chưa instrument histogram. Giữ một panel **tình trạng scrape** như `up` và một panel request rate để phân biệt traffic thấp với mất telemetry.

Những giá trị `rate/increase` yêu cầu đủ mẫu. Nếu service mới khởi động hoặc pod restart liên tục, phép tính có thể dao động/thiếu; không suy ra 0 latency từ việc không có kết quả.

### 11.4. Kiểm tra plugin/phiên bản và provisioning

Khi chuyển dashboard giữa môi trường hoặc nâng cấp Grafana:

- Xác nhận data source plugin và panel Heatmap hỗ trợ **kiểu dữ liệu đầu vào** đang dùng.
- Kiểm tra query format, transformations và cách xử lý cumulative buckets.
- Giữ data source **UID**, variables, time range, units và các options Heatmap đã thử nghiệm.
- Kiểm tra lại một ô mẫu và tổng các buckets sau khi áp dụng provisioning.
- Đảm bảo người nhận có quyền mở dashboard, data source và các link sang Loki/Tempo tương ứng.

Việc JSON dashboard được import thành công **không chứng minh** Heatmap vẫn tính hoặc diễn giải màu đúng như trước nâng cấp.

## 12. Kịch bản điều tra: latency p95 tăng nhưng không phải tất cả request đều chậm

**Bối cảnh minh họa:** tại 10:06 UTC, p95 của `checkout` tăng mạnh sau một đợt thay đổi cấu hình. Người trực muốn phân biệt **dịch chuyển toàn bộ latency** với **một nhóm request rất chậm**.

### Bước 1 — Quan sát time series

Panel p95 cho thấy tăng từ khoảng 350 ms lên 1.500 ms trong vài phút. Error rate chưa tăng tương ứng và request rate vẫn gần ổn định. Đây là dấu hiệu cần kiểm tra, chưa đủ để kết luận nguyên nhân.

### Bước 2 — Xem Heatmap

Trong cửa sổ 10:05–10:10, bảng dữ liệu minh họa cho thấy số quan sát trên 1 s tăng từ 5 lên 25, trong khi nhóm dưới 300 ms vẫn có 180 request. Heatmap có thể lộ một **đuôi chậm lớn hơn**, không phải tất cả request đồng loạt tăng lên 1,5 s.

### Bước 3 — Khoanh vùng

Tạo hoặc lọc Heatmap theo route/region có dữ liệu và cardinality phù hợp. Nếu dải chậm chủ yếu ở `POST /orders` còn `GET /catalog` giữ bình thường, điều tra nên tập trung vào đường xử lý đơn hàng. Điều này phải được xác minh bằng nhãn thực tế, không suy luận chỉ từ màu.

### Bước 4 — Đọc logs và traces

Trong Loki Explore, tìm logs của checkout quanh 10:05–10:10, cùng environment và route nếu trường đã được ghi. Nếu tìm được log `inventory timeout` có `trace_id` hợp lệ, mở trace tương ứng trong Tempo để xem các spans và thời lượng.

Một trace chậm chỉ đại diện cho request được trace; cần xem nhiều bằng chứng hoặc các metric dependency trước khi kết luận inventory là nguyên nhân gốc. Nếu trace bị sampling, việc không thấy một trace khác cũng chưa chứng minh nó không tồn tại.

### Bước 5 — Ghi kết quả tái hiện

Biên bản ngắn cần lưu: Grafana instance/data source UIDs; **From–To tuyệt đối + timezone**; PromQL histogram query và format; ranh giới `le`/units; query options; trục màu count hay rate; biểu đồ p95/request rate đối chiếu; các LogQL/trace ID liên quan; điều đã chứng minh và điều còn là giả thuyết.

**Kết luận phù hợp với bằng chứng ví dụ:** “Từ 10:05–10:10 UTC, phần đuôi latency trên 1 s của checkout tăng rõ, trong khi nhiều request vẫn dưới 300 ms. Cần xác minh route/dependency tạo ra nhóm chậm.” Không khẳng định một thay đổi cấu hình là nguyên nhân chỉ vì nó xảy ra gần thời điểm đó.

## 13. Bài thực hành: dựng Heatmap latency có thể kiểm chứng

### Chuẩn bị

Sử dụng Grafana và Prometheus trong môi trường lab với classic histogram latency, ví dụ `http_request_duration_seconds_bucket`. Nếu backend không có histogram, chỉ làm phần thiết kế/kiểm chứng dữ liệu minh họa và nêu rõ không có bằng chứng thực thi. Không tăng tải hoặc gây gián đoạn production để tạo màu cho Heatmap.

### Phần A — Phân biệt cumulative và per-bucket

1. Mở Explore, tìm các labels `le` thực tế và xác định đơn vị metric latency.
2. Chạy `sum by(le)(rate(...[$__rate_interval]))` và xác định kết quả **cộng dồn theo ranh giới**.
3. Chạy query `rate(_count)` với cùng service, environment, cửa sổ; xác minh bucket `+Inf` gần bằng count rate.
4. Dựa vào dữ liệu mẫu 100, 180, 220, 245 ở mục 4, tính lại số dải riêng: 100, 80, 40, 25 và giải thích tại sao tổng bằng 245.

### Phần B — Cấu hình panel

5. Tạo panel **Heatmap** với query histogram lab.
6. Xác định panel đang nhận pre-bucketed data hay cần tính buckets; sử dụng khả năng chuyển cumulative → per-bucket mà phiên bản hỗ trợ.
7. Đặt time range, Y-axis latency với đơn vị chính xác, legend màu rõ là **observations/s** hoặc **count**.
8. Kiểm tra Inspect → Data hoặc query output và đối chiếu **một ô** với số tính được từ nguồn.
9. Thử zoom từ 1 giờ sang 15 phút; ghi sự thay đổi về step, calculation window, độ mịn và khả năng đọc.

### Phần C — Diễn giải phân bố

10. Chạy thêm p95 và request rate của cùng service/cửa sổ.
11. Tìm một khoảng Heatmap đậm lên; trả lời đó là thay đổi **volume**, **hình dạng phân bố**, hay chưa đủ bằng chứng.
12. Nếu có nhãn route/region phù hợp, lọc hai nhóm để xem đuôi latency có tập trung ở một nhóm không.
13. Thử một khoảng không có dữ liệu hợp lệ và diễn giải sự khác nhau giữa **0 quan sát**, **không có sample** và **No data**.

### Phần D — Drilldown và bàn giao

14. Mở Loki logs của khoảng đáng chú ý và service tương ứng, nếu nguồn có dữ liệu.
15. Nếu có Trace ID, mở trace trong Tempo, kiểm tra spans chậm và ghi rõ sampling/retention nếu biết.
16. Ghi link dashboard/Explore với time range tuyệt đối và variables; xác minh người khác có thể tái hiện cùng phạm vi.
17. Hoàn thành mẫu phiếu kết quả bên dưới.

### Phiếu kết quả

| Mục | Kết quả cần ghi |
| --- | --- |
| Service / environment / data source UID | … |
| Tên histogram / loại classic hay native | … |
| Ranh giới value buckets và đơn vị | … |
| Query và cửa sổ `rate/increase` | … |
| Time range và step | … |
| Màu là count, rate hay tỷ lệ? | … |
| Cumulative → per-bucket đã kiểm chứng? | PASS/FAIL/UNKNOWN |
| Tổng per-bucket so với `_count` | … |
| Một ô bất thường, thời điểm và dải | … |
| Request rate/p95 đối chiếu | … |
| Logs/traces hỗ trợ hoặc giới hạn | … |
| Kết luận và giả thuyết cần kiểm tra | … |

**Tiêu chí đạt:** Heatmap hiển thị **đúng những quan sát thuộc từng dải ở từng khoảng thời gian**, có nhãn đơn vị, phép tính và biến thời gian rõ ràng; người học chứng minh được không nhầm cumulative buckets, biết cách đọc thay đổi phân bố so với traffic, và liên kết tới logs/traces khi điều tra sự cố.

## 14. Câu hỏi tự kiểm tra

**1. Trục X, Y và màu của Heatmap thường đại diện cho gì?**  
X là khoảng thời gian, Y là dải của đại lượng đo (ví dụ latency), màu là count, rate hoặc mức cường độ đã được định nghĩa cho giao điểm hai chiều đó.

**2. Bucket `le="1"` của Prometheus có phải chỉ đếm request trong dải 300 ms–1 s không?**  
Không. Classic histogram bucket `le="1"` cộng dồn **mọi quan sát ≤ 1 giây**. Muốn lấy dải trên 300 ms đến 1 s, cần chênh lệch với bucket `le="0.3"` cùng nhóm/cửa sổ.

**3. Vì sao không lấy các cumulative bucket counts tô trực tiếp thành các dải Heatmap?**  
Vì quan sát ở bucket nhỏ xuất hiện lại trong mọi bucket lớn hơn. Màu sẽ đếm trùng, đặc biệt bucket `+Inf`.

**4. Một Heatmap có nhiều ô nhạt hơn sau 10:15. Có thể kết luận latency giảm không?**  
Chưa chắc. Traffic có thể giảm hoặc telemetry mất. Cần xem tổng count/request rate, trạng thái scrape và cách thang màu hoạt động.

**5. Thay Heatmap bằng biểu đồ p95 có giữ được hình dạng phân bố không?**  
Không. p95 chỉ là một phân vị tại mỗi thời điểm, không thể hiện đầy đủ nhóm nhanh/chậm hoặc hình dạng nhiều đỉnh.

**6. Vì sao số trace chậm tìm được trong Tempo không tự là số request chậm của toàn dịch vụ?**  
Tracing có thể sampling, thiếu spans, retention hoặc giới hạn tìm kiếm; cần nguồn thống kê đại diện và biết độ bao phủ.

**7. Nếu dùng `rate(...[5m])` mỗi phút rồi cộng tất cả các giá trị để có số request trong kỳ, có đúng không?**  
Không. Rate có đơn vị quan sát/giây và các cửa sổ năm phút chồng lấn. Muốn tổng cần phép tính thời gian/counter phù hợp, không cộng trực tiếp các điểm rate.

**8. Để Heatmap theo service có ý nghĩa, vì sao cần kiểm tra các nhãn?**  
Vì gộp nhầm service/region/route có thể trộn những phân bố khác nhau; giữ quá nhiều nhãn lại gây nhiều series và làm bảng khó đọc. Cần nhóm đúng grain theo câu hỏi điều tra.

## Ghi nhớ

**Heatmap cho biết phân bố của một đại lượng thay đổi ra sao theo thời gian**, không chỉ một giá trị trung bình hay phân vị. Hãy xác định rõ **trục X = thời gian, trục Y = dải giá trị, màu = count/rate/tỷ lệ**. Với Prometheus classic histogram, nhớ rằng `_bucket{le}` **cộng dồn**: trước khi tô màu theo dải, phải có dữ liệu **non-cumulative** đúng nghĩa và kiểm tra tổng với `_count`. Giữ đúng đơn vị, cửa sổ `rate/increase`, dữ liệu thiếu và cách chuẩn hóa màu; đặt Heatmap cạnh request rate/p95 và dùng Explore, Loki, Tempo để tìm bằng chứng cụ thể. Khi đó Heatmap trở thành công cụ khoanh vùng sự cố chứ không chỉ là một biểu đồ nhiều màu.
