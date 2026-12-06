# Prometheus là gì và giải quyết bài toán giám sát nào?

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích vì sao hệ thống đang chạy vẫn cần được giám sát bằng các chỉ số đo lường theo thời gian.
2. Mô tả Prometheus, mô hình thu thập metrics qua *scrape* và các thành phần trong luồng giám sát.
3. Nhận diện metric, nhãn (*label*), chuỗi thời gian (*time series*) và một số loại metric thông dụng.
4. Dùng các truy vấn PromQL đơn giản để quan sát lưu lượng, lỗi và độ trễ dịch vụ.
5. Phân biệt bài toán Prometheus giải quyết tốt với những nhu cầu cần kết hợp logs, traces hoặc công cụ khác.

## 1. Vì sao cần giám sát hệ thống?

Giả sử một dịch vụ đặt hàng có ba instance chạy phía sau bộ cân bằng tải. Trạng thái triển khai báo **Running**, nhưng khách hàng vẫn phản ánh rằng thao tác đặt hàng chậm hoặc trả lỗi. Việc biết tiến trình còn chạy không trả lời được các câu hỏi quan trọng:

- Trong năm phút vừa qua, có bao nhiêu yêu cầu đến API? Tỷ lệ HTTP 5xx là bao nhiêu?
- Độ trễ ở phân vị 95 (*p95*) tăng ở tất cả instance hay chỉ một instance?
- CPU, bộ nhớ, số kết nối hoặc hàng đợi có đang tiệm cận giới hạn?
- Hiện tượng bắt đầu lúc nào? Có trùng với thời điểm triển khai phiên bản mới không?
- Khi vượt ngưỡng ảnh hưởng người dùng, ai được cảnh báo và bằng tín hiệu nào?

Kiểm tra thủ công bằng lệnh tại một thời điểm chỉ cho thấy một lát cắt. Giám sát vận hành cần **thu thập liên tục, lưu diễn biến, tổng hợp nhiều instance, truy vấn và phát hiện bất thường**. Đây là bài toán mà Prometheus được thiết kế để giải quyết, đặc biệt đối với ứng dụng và hạ tầng có thành phần thay đổi thường xuyên.

Một bộ chỉ số hữu ích thường bắt đầu từ bốn tín hiệu của dịch vụ: **lưu lượng** (*traffic*), **lỗi** (*errors*), **độ trễ** (*latency*) và **mức bão hòa tài nguyên** (*saturation*). Chẳng hạn, số yêu cầu tăng mạnh là một thay đổi về lưu lượng; lỗi 5xx tăng là dấu hiệu thất bại; p95 tăng thể hiện trải nghiệm chậm đi; CPU duy trì ở mức rất cao có thể báo trước thiếu năng lực xử lý. Mỗi tín hiệu có ý nghĩa riêng, nên cần đặt chúng trong cùng ngữ cảnh.

## 2. Prometheus là gì?

**Prometheus** là hệ thống giám sát và cảnh báo mã nguồn mở, chuyên thu thập và lưu các **metrics dạng chuỗi thời gian**: giá trị đo được gắn với thời điểm và tập nhãn nhận diện. Prometheus cung cấp ngôn ngữ truy vấn **PromQL**, cơ chế định nghĩa **recording rules** để tính trước các biểu thức thường dùng và **alerting rules** để nhận diện điều kiện cần cảnh báo.

Trong mô hình phổ biến, Prometheus chủ động gửi yêu cầu HTTP tới endpoint metrics của ứng dụng hoặc *exporter* theo chu kỳ. Quá trình đó gọi là **scrape**. Kết quả được ghi vào cơ sở dữ liệu chuỗi thời gian (*TSDB*) của Prometheus, sau đó được dùng cho truy vấn, dashboard và đánh giá quy tắc cảnh báo.

Prometheus phù hợp với việc trả lời các câu hỏi như: “Tốc độ yêu cầu mỗi giây của API trong 5 phút qua là bao nhiêu?”, “Có instance nào không được scrape thành công?”, “Lỗi có vượt ngưỡng liên tục trong 10 phút?” hoặc “Dung lượng và tài nguyên đang có xu hướng thay đổi thế nào?”.

Prometheus đo các tín hiệu định lượng. Muốn xem nội dung cụ thể của một lỗi, chuỗi lời gọi xuyên nhiều dịch vụ hoặc sự kiện nghiệp vụ chi tiết, ta thường cần thêm **logs** và **distributed traces**. Việc phối hợp ba loại dữ liệu này tạo ra bức tranh quan sát hệ thống đầy đủ hơn.

## 3. Kiến trúc cơ bản và luồng dữ liệu

```mermaid
flowchart LR
    SD[Service discovery] -->|Danh sách target| P[Prometheus server]
    P -->|HTTP GET /metrics theo chu kỳ| APP[Ứng dụng có instrumentation]
    APP -->|Metrics response| P
    P -->|HTTP GET /metrics| EX[Exporter: máy chủ, DB, dịch vụ]
    EX -->|Metrics response| P
    P <--> TSDB[(TSDB)]
    P -->|PromQL| GF[Grafana / người vận hành]
    P -->|Đánh giá alerting rules| AM[Alertmanager]
    AM --> NT[Kênh thông báo / trực vận hành]
```

Các thành phần có vai trò khác nhau:

| Thành phần | Vai trò |
| --- | --- |
| **Ứng dụng được instrument** | Phơi bày số liệu về yêu cầu, lỗi, độ trễ hoặc nghiệp vụ, thường tại `/metrics`. |
| **Exporter** | Chuyển thông tin từ hệ thống chưa có endpoint Prometheus sang định dạng metrics mà Prometheus có thể scrape, chẳng hạn số liệu hệ điều hành hoặc cơ sở dữ liệu. |
| **Prometheus server** | Xác định các *target*, thực hiện scrape, lưu mẫu dữ liệu, xử lý PromQL và đánh giá rules. |
| **Service discovery và relabeling** | Tìm target theo môi trường đang thay đổi và chọn, đổi hoặc chuẩn hóa nhãn trước khi sử dụng dữ liệu. |
| **TSDB** | Lưu các mẫu chuỗi thời gian để truy vấn dữ liệu gần đây và lịch sử trong thời gian lưu giữ đã cấu hình. |
| **Grafana** | Trực quan hóa metrics bằng dashboard; cũng có thể dùng giao diện truy vấn của Prometheus để kiểm tra nhanh. |
| **Alertmanager** | Nhận alert do Prometheus phát sinh, gom nhóm, định tuyến và kiểm soát thông báo theo cấu hình. |

Một chu kỳ giám sát thường diễn ra như sau:

1. **Khám phá mục tiêu:** Prometheus biết địa chỉ cần scrape qua cấu hình tĩnh hoặc service discovery (ví dụ trong Kubernetes).
2. **Thu thập:** Theo `scrape_interval`, Prometheus gọi endpoint HTTP tương ứng và nhận các mẫu metric.
3. **Gắn nhãn và lưu:** Mỗi mẫu thuộc một chuỗi thời gian xác định bởi tên metric và bộ nhãn; Prometheus ghi các mẫu cùng dấu thời gian vào TSDB.
4. **Đọc và tính toán:** Người vận hành hoặc Grafana chạy PromQL; recording rules có thể lưu kết quả tính toán định kỳ thành chuỗi mới.
5. **Phát hiện và thông báo:** Alerting rules đánh giá điều kiện; khi alert thỏa điều kiện, Prometheus gửi nó sang Alertmanager để xử lý thông báo.

**Lưu ý về cơ chế pull:** Trong trường hợp thông thường, Prometheus **chủ động truy cập** ứng dụng/exporter. Do đó Prometheus phải có kết nối mạng tới target. Với tác vụ batch sống rất ngắn, có thể cân nhắc Pushgateway trong trường hợp phù hợp, nhưng đây không phải cách thay thế scrape mặc định cho mọi ứng dụng.

## 4. Metric, label và time series

Một metric mô tả một đại lượng, ví dụ tổng số yêu cầu HTTP. **Label** bổ sung chiều phân tích như `job`, `instance`, `method`, `route` hay `status`. Mỗi tổ hợp duy nhất của **tên metric + tập label** tương ứng với một chuỗi thời gian; nhiều mẫu của chuỗi đó được ghi ở các thời điểm khác nhau.

Ví dụ định dạng exposition của endpoint `/metrics`:

```text
# HELP http_requests_total Total HTTP requests served.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders/{id}",status="200"} 12840
http_requests_total{method="GET",route="/orders/{id}",status="500"} 52
```

Hai dòng cùng tên metric nhưng có `status` khác nhau tạo ra **hai time series** riêng biệt. Khi Prometheus scrape, nó thường bổ sung các nhãn nhận diện target như `job` và `instance` (trừ khi cấu hình làm thay đổi hành vi đó). Có thể hình dung một chuỗi được truy vấn như sau:

```promql
http_requests_total{job="api",instance="api-1:8080",method="GET",route="/orders/{id}",status="200"}
```

Những tên nhãn trên chỉ là ví dụ; metric thực tế phải được ứng dụng hoặc exporter cung cấp. `route="/orders/{id}"` là **mẫu đường dẫn đã chuẩn hóa**. Nếu đưa từng URL như `/orders/12345` vào label, số lượng chuỗi có thể tăng theo số đơn hàng.

### Bốn kiểu metric cơ bản

| Kiểu | Ý nghĩa | Ví dụ và cách đọc |
| --- | --- | --- |
| **Counter** | Giá trị tích lũy thường chỉ tăng; có thể reset khi tiến trình khởi động lại. | `http_requests_total`; dùng `rate()` hoặc `increase()` để phân tích tốc độ hoặc mức tăng. |
| **Gauge** | Giá trị có thể tăng hoặc giảm tại một thời điểm. | `process_resident_memory_bytes`, số kết nối đang mở, độ dài hàng đợi. |
| **Histogram** | Ghi số quan sát trong các bucket và tổng/số lượng quan sát; hỗ trợ phân tích phân bố độ trễ, kích thước. | Histogram kiểu *classic* dùng các chuỗi `_bucket`, `_sum`, `_count`, có thể ước lượng p95 qua `histogram_quantile()`. |
| **Summary** | Ghi `_sum`, `_count` và có thể có các quantile được tính ở phía ứng dụng. | Hữu ích trong một số trường hợp đo cục bộ; các quantile đã tính không thể trực tiếp cộng hoặc lấy trung bình để có quantile toàn hệ thống. |

Ví dụ, **Counter không phải số request/giây**: giá trị `12840` là tổng tích lũy kể từ khi bộ đếm bắt đầu hoặc reset. Để suy ra request/giây trong một cửa sổ thời gian, hãy dùng `rate(http_requests_total[5m])` rồi tổng hợp các chuỗi thích hợp.

### Cardinality: vì sao thiết kế nhãn quan trọng?

*Cardinality* là số lượng chuỗi thời gian phân biệt mà hệ thống phải theo dõi. Giả sử một metric có 4 `method`, 30 `route`, 5 `status` và 20 `instance`: trường hợp tất cả tổ hợp xuất hiện, nó đã có thể tạo ra **4 × 30 × 5 × 20 = 12.000 chuỗi**. Histogram kiểu classic còn tạo nhiều chuỗi cho các bucket.

Đưa `user_id`, `request_id`, email, token hay URL đầy đủ vào label thường làm cardinality tăng theo từng người dùng hoặc từng request, gây tốn RAM, CPU, dung lượng lưu trữ và làm truy vấn chậm. Hãy dùng nhãn có tập giá trị hữu hạn, ổn định; đặt thông tin định danh của từng sự kiện trong logs/traces khi phù hợp.

## 5. Ví dụ: từ metrics đến câu hỏi vận hành

Giả sử đội ngũ đang theo dõi API `api`, đã instrument các metric `http_requests_total` và `http_request_duration_seconds` (histogram kiểu classic). Khi đó có thể bắt đầu bằng các truy vấn PromQL sau.

**Kiểm tra Prometheus có scrape được target hay không:**

```promql
up{job="api"}
```

`up = 1` nghĩa là lần scrape gần nhất thành công, `up = 0` là lần scrape gần nhất thất bại. Đây là chỉ báo về **khả năng thu thập metrics**, chưa đủ để khẳng định toàn bộ luồng nghiệp vụ đang hoạt động. Nếu target biến mất khỏi service discovery, chuỗi `up` của target đó cũng có thể không còn xuất hiện trong kết quả tức thời; cần xem thêm tính đầy đủ của tập target.

**Tổng tốc độ yêu cầu của API, tính theo request/giây:**

```promql
sum(rate(http_requests_total{job="api"}[5m]))
```

`rate(...[5m])` ước lượng tốc độ tăng của Counter trong năm phút, có xử lý các lần reset Counter; `sum(...)` cộng tốc độ của những chuỗi phù hợp, gồm các instance và các nhãn còn lại.

**Tỷ lệ lỗi HTTP 5xx trong cùng cửa sổ:**

```promql
sum(rate(http_requests_total{job="api",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="api"}[5m]))
```

Kết quả `0.03` tương ứng khoảng **3%**. Biểu thức này giả định nhãn `status` có mã HTTP dạng chuỗi và mẫu metric có sẵn. Nếu không có request trong cửa sổ, mẫu số có thể bằng 0 và tỷ lệ không xác định; khi xây dựng alert thực tế phải xét thêm điều kiện có lưu lượng, mức nhiễu và dữ liệu bị thiếu.

**Ước lượng độ trễ p95 từ histogram kiểu classic:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Hàm trên ước lượng p95 của phân bố gộp trong cửa sổ năm phút từ các bucket tích lũy. Đơn vị là giây nếu histogram được instrument theo giây; độ chính xác phụ thuộc ranh giới bucket. Đây là ví dụ dành cho **classic histogram**; native histogram có biểu thức truy vấn khác.

Truy vấn PromQL rất hữu ích vì cho phép lọc (`{job="api"}`), tính biến thiên (`rate`), tổng hợp (`sum`) và so sánh ngưỡng trên một tập chuỗi. Các truy vấn có thể chạy trong giao diện Prometheus, qua API hoặc làm nguồn dữ liệu cho Grafana.

## 6. Cấu hình scrape tối thiểu

Ví dụ `prometheus.yml` cho Prometheus đang truy cập được ứng dụng tại `api:8080`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    static_configs:
      - targets:
          - api:8080
```

Với cấu hình này, Prometheus định kỳ gửi yêu cầu đến `http://api:8080/metrics` và nhận các mẫu. `job_name` thường trở thành nhãn `job="api"`; mỗi địa chỉ target thường được thể hiện qua nhãn `instance`. Host `api` trong ví dụ chỉ hoạt động nếu tên đó được phân giải và endpoint có thể truy cập từ môi trường chạy Prometheus.

Trong môi trường nhiều pod hoặc instance thường xuyên được tạo, xóa, việc duy trì danh sách tĩnh có thể khó khăn. **Service discovery** cập nhật danh sách target dựa trên trạng thái nền tảng; **relabeling** hỗ trợ quyết định giữ/bỏ target và chuẩn hóa nhãn. Cấu hình scrape cho biết **thu thập ở đâu**, trong khi PromQL cho biết **dữ liệu được dùng để trả lời câu hỏi nào**.

### Từ truy vấn tới cảnh báo

Khi phát hiện lỗi tăng, thay vì luôn quan sát màn hình, người vận hành có thể tạo alerting rule. Ví dụ trong một tệp rules được cấu hình cho Prometheus tải vào:

```yaml
groups:
  - name: api-availability
    rules:
      - alert: ApiHighErrorRate
        expr: |
          (
            sum(rate(http_requests_total{job="api",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{job="api"}[5m]))
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "API có tỷ lệ lỗi HTTP 5xx cao"
          description: "Tỷ lệ lỗi vượt 5% liên tục trong 10 phút."
```

Điều kiện trên xét tỷ lệ lỗi tính từ cửa sổ năm phút và chỉ chuyển sang trạng thái *firing* nếu kết quả tiếp tục vượt ngưỡng qua thời gian `for: 10m`. Prometheus **đánh giá rule và phát alert**; Alertmanager được cấu hình riêng để định tuyến thông báo đến đúng nhóm. Đây là ví dụ học tập: một cảnh báo sản xuất cần cân nhắc lượng request tối thiểu, ngưỡng theo mục tiêu dịch vụ, dữ liệu bị thiếu và mức độ nghiêm trọng.

Khi có những biểu thức phức tạp, được nhiều dashboard dùng lặp lại, **recording rules** có thể tính trước và lưu kết quả thành metric mới, giúp truy vấn tiếp theo đơn giản hơn. Cần đặt tên và gắn nhãn có chủ đích vì kết quả ghi lại cũng chiếm tài nguyên TSDB.

## 7. Các bài toán Prometheus giải quyết trong thực tế

| Bài toán | Tín hiệu và cách sử dụng Prometheus | Giá trị vận hành |
| --- | --- | --- |
| **Phát hiện dịch vụ không được scrape** | `up`, số target đang hoạt động, lỗi scrape. | Nhanh chóng phát hiện vấn đề kết nối tới endpoint metrics hoặc hỏng target. |
| **Đánh giá chất lượng API** | Request/giây, tỷ lệ 4xx/5xx, histogram độ trễ. | Nhìn thấy trải nghiệm xấu đi trước khi số lượng phản ánh của người dùng tăng mạnh. |
| **Giám sát hạ tầng** | CPU, RAM, đĩa, network, database metrics qua exporter. | Nhận diện nghẽn tài nguyên và hỗ trợ lập kế hoạch dung lượng. |
| **So sánh instance và phiên bản** | Nhãn `instance`, `service`, `version` với tập giá trị có kiểm soát. | Khoanh vùng sự cố ở một nhóm máy hoặc sau một lần phát hành. |
| **Cảnh báo theo tác động** | Alerting rules dựa trên tỷ lệ lỗi, độ trễ và ngưỡng liên tục. | Đưa vấn đề đến nhóm trực vận hành sớm hơn, giảm phụ thuộc vào quan sát thủ công. |
| **Báo cáo xu hướng** | PromQL, recording rules, dashboard Grafana, dữ liệu trong khoảng retention. | Theo dõi biến động, so sánh mốc thời gian và hỗ trợ quyết định mở rộng hệ thống. |

Một cách triển khai hiệu quả là bắt đầu từ các **câu hỏi của người vận hành** và mục tiêu chất lượng dịch vụ, rồi xác định metric cần instrument. Ví dụ: “Trong giờ cao điểm, bao nhiêu phần trăm yêu cầu đặt hàng hoàn tất dưới 500 ms?” dẫn đến đo histogram độ trễ của luồng đặt hàng, thay vì chỉ tạo dashboard CPU mà chưa biết kết nối với trải nghiệm khách hàng.

## 8. Giới hạn và những quyết định thiết kế quan trọng

Prometheus có nhiều khả năng, nhưng chất lượng giám sát phụ thuộc vào dữ liệu và kiến trúc sử dụng:

1. **Metrics là dữ liệu tổng hợp, không thay thế logs/traces.** Một đường biểu diễn lỗi tăng cho biết mức độ và thời điểm. Logs giúp biết lỗi cụ thể; traces giúp theo dõi đường đi của từng request qua nhiều dịch vụ.
2. **Scrape có chu kỳ.** Những thay đổi tồn tại rất ngắn có thể không xuất hiện trực tiếp trong Gauge được lấy mẫu; nên dùng Counter/Histogram phù hợp để tích lũy sự kiện giữa các lần scrape.
3. **Local TSDB có giới hạn tài nguyên và tính sẵn sàng.** Một Prometheus đơn lẻ có thể là điểm lỗi của hệ giám sát. Với yêu cầu lưu dài hạn, truy vấn nhiều cụm hoặc tính sẵn sàng cao, cần thiết kế replication/HA và tích hợp lưu trữ từ xa phù hợp; chỉ bật thêm retention không tự giải quyết bài toán này.
4. **Cardinality tăng làm giám sát trở nên đắt đỏ.** Cần kiểm soát nhãn, số bucket histogram, tần suất scrape và thời gian lưu giữ. Không đặt định danh riêng của từng request hoặc người dùng vào label.
5. **Alert cần phản ánh điều người vận hành có thể hành động.** `up = 0` cảnh báo lỗi scrape, nhưng không trực tiếp nói khách hàng có đặt hàng thành công hay không. Cần kết hợp tín hiệu mức ứng dụng, lưu lượng, tỷ lệ lỗi và độ trễ; sử dụng `for` và ngưỡng thích hợp để tránh thông báo nhiễu.
6. **Thiếu dữ liệu cũng cần được theo dõi.** Target bị xóa khỏi discovery hoặc metric ngừng được export có thể khiến một biểu thức trả về không có chuỗi, thay vì giá trị 0. Hệ thống cảnh báo cần được kiểm chứng với cả trường hợp mất dữ liệu.

Prometheus thường xuất hiện cùng **Grafana** để xem dashboard và **Alertmanager** để gửi cảnh báo. Nó cũng có thể liên kết với các hệ thống quan sát khác. Việc lựa chọn thành phần nên xuất phát từ mục tiêu đo lường, số lượng chuỗi, tốc độ cập nhật, thời gian lưu trữ và yêu cầu sẵn sàng của tổ chức.

## 9. Tình huống thực hành: giám sát dịch vụ đặt hàng

Bạn phụ trách API đặt hàng chạy trên nhiều instance. Người dùng báo thỉnh thoảng gặp HTTP 500 và chờ lâu. Hãy thử xây dựng bản thiết kế giám sát ban đầu theo trình tự sau:

1. **Xác định câu hỏi:** API có đang phục vụ request? Tốc độ request, tỷ lệ 5xx và p95 biến động ra sao theo thời gian? Tài nguyên nào sắp đạt giới hạn?
2. **Chọn metrics:** Instrument `http_requests_total` theo `method`, `route`, `status`; instrument histogram `http_request_duration_seconds`; bổ sung CPU/bộ nhớ hoặc queue metrics từ ứng dụng/exporter. Dùng `route` đã chuẩn hóa, tránh `order_id` và `user_id`.
3. **Thu thập và kiểm tra:** Cấu hình scrape, mở trang Targets của Prometheus để xem trạng thái; truy vấn `up{job="api"}` và kiểm tra tên metric thực tế có được xuất ra.
4. **Tạo dashboard:** Hiển thị request/giây, tỷ lệ 5xx, p95 và mức tiêu thụ tài nguyên trên cùng trục thời gian; khi phù hợp có thể phân tách theo instance hoặc route.
5. **Đặt cảnh báo có kiểm chứng:** Thử nghiệm rule lỗi 5xx trên môi trường kiểm soát; xác định ngưỡng theo mục tiêu dịch vụ và lượng traffic, kiểm tra nhánh thông báo Alertmanager cũng như trường hợp target hoặc metric biến mất.

**Tự kiểm tra:**

- Tại sao `http_requests_total` nên dùng `rate()` để xem request/giây? Vì Counter biểu diễn tổng tích lũy và có thể reset, còn `rate()` ước lượng tốc độ tăng theo một cửa sổ thời gian.
- Vì sao không nên đặt `order_id` vào label? Vì số lượng giá trị tăng theo đơn hàng, tạo rất nhiều chuỗi riêng biệt.
- `up = 1` đã chứng minh giao dịch đặt hàng thành công chưa? Chưa; nó chỉ cho biết thao tác scrape target gần nhất thành công.
- Thành phần nào chịu trách nhiệm gửi thông báo alert đến nhóm trực? Prometheus đánh giá alerting rules, còn Alertmanager xử lý nhóm, định tuyến và thông báo theo cấu hình.

## Kết luận

Prometheus biến các tín hiệu vận hành thành **dữ liệu chuỗi thời gian có thể đo, truy vấn và cảnh báo**. Nhờ scrape, labels, PromQL, rules và TSDB, nhóm kỹ thuật có thể quan sát sức khỏe dịch vụ, phát hiện lỗi, đánh giá độ trễ và dự đoán sức ép tài nguyên. Để vận hành tốt ở quy mô thực tế, cần thiết kế nhãn có kiểm soát, instrument đúng tín hiệu, kiểm tra dữ liệu thiếu và phối hợp Prometheus với Grafana, Alertmanager, logs và traces khi cần.
