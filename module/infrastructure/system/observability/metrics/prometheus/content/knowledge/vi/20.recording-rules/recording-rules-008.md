# Thay đổi quy tắc, khoảng trống lịch sử và kế hoạch chuyển truy vấn sử dụng

## 1. Sự cố thường gặp: dashboard “mất một năm lịch sử” sau khi tối ưu truy vấn

Nhóm vận hành checkout có một recording rule mang tên `service:http_requests:rate5m`. Grafana và một số alerting rules dùng series này thay cho truy vấn `sum(rate(...))` trực tiếp. Khi nâng cấp, nhóm đổi tên thành `service_cluster:http_requests:rate5m` để thêm chiều `cluster`, xóa rule cũ, rồi thay tất cả dashboard ngay trong một lần deploy.

Kết quả:

- Query tới metric mới trả dữ liệu **sau lần evaluation đầu tiên** của rule mới, nhưng không có dữ liệu lịch sử trước thời điểm ấy.
- Grafana xem “Last 30 days” có **khoảng trống dài** dù Counter gốc trong TSDB vẫn tồn tại.
- Alert so với baseline 7 ngày `avg_over_time(new_metric[7d])` thiếu dữ liệu, hoặc giá trị có ý nghĩa khác kỳ vọng.
- Rule cũ dừng sinh samples mới, nên các panel chưa được cập nhật lại mất tín hiệu.
- Nếu tên output giữ nguyên nhưng thay công thức hoặc bộ labels, graph dài hạn có thể **nối dữ liệu với hai ngữ nghĩa khác nhau** mà không hiển thị rõ ranh giới.

Đây không hẳn là lỗi scrape, không phải PromQL “tự xóa dữ liệu”, và **không thể khắc phục chỉ bằng cách reload rules lần nữa**. Một recording rule là một bộ máy **đánh giá truy vấn theo lịch rồi ghi samples kết quả mới**. Khi thêm rule, Prometheus không tự chạy ngược lịch sử để điền các samples trước ngày kích hoạt.

Bài thuộc chương **Quy tắc ghi** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Kiến thức đặt trong bối cảnh vận hành metrics từ scrape, discovery/relabeling, thiết kế labels, PromQL và TSDB tới Grafana, alerting, hiệu năng/cardinality. Trọng tâm ở đây là **quản lý vòng đời recording rules**, không phải chỉ hướng dẫn viết câu lệnh `record`.

Sau bài, người học có thể:

1. Giải thích kết quả recording rule được tạo ở đâu, theo lịch nào và vì sao không có lịch sử trước lần đánh giá đầu.
2. Phân biệt khoảng trống do **chưa có series**, do **evaluation bị bỏ lỡ/thất bại**, do **series trở nên stale** và do **query/grafana không match labels**.
3. Chỉ ra tác động của việc đổi tên, sửa `expr`, sửa labels, đổi `interval` hoặc ngưng rule đối với các consumers.
4. Viết kế hoạch **dual-run v1/v2 → so sánh → canary → cutover → giám sát → rollback** có tiêu chí nghiệm thu.
5. Kiểm tra cú pháp/rule tests bằng `promtool`, rồi kiểm tra thực tế bằng PromQL và API.
6. Thiết kế đường đi cho dashboard lịch sử, recording/alerting rules phụ thuộc và yêu cầu backfill nếu có.
7. Hạn chế lặp query nặng, cardinality tăng và downtime quan sát trong quá trình chuyển đổi.

## 2. Recording rule hoạt động thế nào trong Prometheus?

Một recording rule có hai trường cốt lõi:

~~~yaml
groups:
  - name: http-sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="app-http"}[5m])
          )
~~~

- `record`: tên metric **đầu ra**; thường dùng dấu `:` trong metric name để biểu thị kết quả đã được tổng hợp.
- `expr`: PromQL để tính kết quả từ time series nguồn hoặc recording series khác.
- `groups[].interval`: chu kỳ đánh giá quy tắc trong group; nếu không khai báo, dùng `global.evaluation_interval`.
- `groups[].name`: định danh group để tổ chức và quan sát tiến trình evaluation.

Tại mỗi lần đánh giá, Prometheus chạy biểu thức ở **mốc thời gian đánh giá**, tạo một hoặc nhiều samples và ghi vào TSDB dưới tên ở `record`. Những samples của một recording rule **không phải phép biến đổi tại thời điểm query dashboard**: chúng đã được tính và lưu từ trước.

~~~mermaid
flowchart LR
    APP["Ứng dụng / Exporter"] -->|"Scrape S=15s"| RAW["Raw counter samples trong TSDB"]
    RAW -->|"PromQL rate [5m]"| RULE["Recording rule evaluator mỗi E=30s"]
    RULE -->|"Ghi output metric"| TSDB["Recorded series trong TSDB"]
    TSDB --> Q["Grafana / API / Alerting rules"]
    RAW -.->|"Có thể query trực tiếp"| Q
~~~

**Đánh giá E=30s không làm Prometheus scrape thêm 30 giây một lần.** Scrape interval `S` và evaluation interval `E` là hai nhịp riêng. Nếu `E` quá ngắn, rule tốn CPU nhưng không nhất thiết có thêm thông tin mới từ exporter; nếu `E` quá dài, series ghi lại có điểm thưa và alert/dashboard phụ thuộc có thể phản ứng chậm hơn.

### 2.1. Một ví dụ thời gian cụ thể

Giả sử:

- Counter gốc `http_requests_total` có dữ liệu từ **09:00**.
- Prometheus scrape mỗi **15s**.
- Recording rule `service:http_requests:rate5m` được bật vào **10:00**.
- Rule group đánh giá mỗi **30s**.

Khi query kết quả:

| Thời điểm | Raw Counter | Recorded metric | Cách đọc |
| --- | --- | --- | --- |
| 09:30 | Có samples | **Chưa tồn tại** | Rule chưa chạy tại thời điểm này |
| 09:59 | Có samples | **Chưa tồn tại** | Không có backfill tự động |
| 10:00 hoặc lần evaluation gần nhất sau đó | Có samples | Có thể có sample đầu tiên nếu `expr` trả kết quả | Lần ghi đầu |
| 10:10 | Có samples | Có samples định kỳ nếu evaluation thành công | Dùng được cho dashboard/rules |
| 11:00 | Có samples | Có nếu rule duy trì hoạt động | Dữ liệu liên tục khi pipeline khỏe |

**Rule dùng `rate(...[5m])` không có nghĩa nó tự tạo kết quả mỗi 30s cho toàn bộ 5 phút trước khi bật.** Cửa sổ 5 phút chỉ là dữ liệu **đầu vào để tính tại mốc hiện tại**. Nó không thay đổi ngày bắt đầu của metric đầu ra.

### 2.2. Group có nhiều rules phụ thuộc

~~~yaml
groups:
  - name: checkout-rules
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (rate(http_requests_total[5m]))

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )

      - record: service:http_bad_ratio:rate5m
        expr: |
          service:http_5xx:rate5m
          /
          service:http_requests:rate5m
~~~

Các rules **trong cùng group** được đánh giá theo thứ tự, nên rule tỷ lệ cuối có thể sử dụng output các rules được đánh giá trước đó trong group. Với groups khác nhau, không nên giả định chúng chạy đúng cùng thời điểm hoặc có quan hệ phụ thuộc được điều phối; nếu cần sự nhất quán của chuỗi phụ thuộc, tổ chức trong cùng group hoặc thiết kế độ trễ một cách tường minh.

Điểm quan trọng: nếu `service:http_requests:rate5m` được tạo rất gần đây, một rule phụ thuộc `avg_over_time(service:http_requests:rate5m[24h])` **chỉ có những samples mới thực sự được ghi**, không có 24 giờ lịch sử chỉ vì cú pháp `[24h]` hợp lệ.

## 3. Những thay đổi nào ảnh hưởng đến time series và lịch sử?

### 3.1. Tên metric và bộ labels xác định series identity

Trong Prometheus, một time series được xác định bởi **metric name + bộ labels**. Vì vậy hai kết quả:

~~~text
service:http_requests:rate5m{service="checkout",environment="prod"}  240
service_cluster:http_requests:rate5m{service="checkout",environment="prod",cluster="east"}  140
~~~

không phải một series. Chúng là **hai metric names khác nhau**, mỗi tên có bộ labels tương ứng.

Ngay cả khi giữ nguyên tên `service:http_requests:rate5m`, thêm label `cluster` cũng tạo các series khác với series cũ không có label ấy. Nếu v1 gồm một series/service và v2 gồm một series/(service,cluster), lịch sử ở hai tầng label **không thể coi là cùng một time series liên tục**.

### 3.2. Ma trận tác động thay đổi

| Thay đổi | Ảnh hưởng đầu ra | Rủi ro chính |
| --- | --- | --- |
| Đổi `record` từ tên A sang B | Metric B bắt đầu series mới | Dashboard/rules đọc A không tự dùng B; B không có prehistory |
| Giữ tên, thêm `cluster` trong `by(...)` | Series mới với label set khác | Lịch sử nhóm cũ và nhóm mới tách rời; tăng cardinality |
| Giữ tên/labels, đổi `expr` | Series tiếp tục dùng cùng identity, nhưng giá trị có thể đổi nghĩa | Đồ thị có **ranh giới ngữ nghĩa ẩn**, baseline lịch sử khó so sánh |
| Đổi `groups[].interval` từ 30s lên 2m | Samples đầu ra thưa hơn sau thay đổi | Dashboard step, lookback, alert dependencies, độ chính xác |
| Thêm filter `status`/`route` | Thay tập events tham gia numerator/denominator | Giá trị SLI đổi định nghĩa mà tên không đổi |
| Thêm rule mới | Bắt đầu đánh giá từ thời điểm được bật | Không có dữ liệu trước đó; short-range/range aggregations thiếu history |
| Tắt/xóa rule | Không ghi thêm samples của rule ấy | Consumer có thể còn thấy dữ liệu cũ một lúc, rồi rỗng |
| Đổi thứ tự rule phụ thuộc | Rule sau có thể dùng dữ liệu khác thời điểm/đường đi | Inconsistency nếu rule phụ thuộc không còn ở trước |
| Cấu hình reload lỗi | Rule mới có thể không được nạp | Dashboard tưởng đã cutover nhưng output chưa có |
| Prometheus process/rule evaluator gián đoạn | Mất các mốc đánh giá | **Không tự sinh đủ samples cho thời gian bị mất** |

**Không tái sử dụng cùng một metric name cho hai SLI có nghĩa khác nhau** chỉ để giữ đường lịch sử trông liền mạch. Thay đổi contract nên dùng tên output/version mới, có tài liệu chuyển đổi rõ ràng.

### 3.3. Đổi nhãn bằng `labels:` trong rule

~~~yaml
groups:
  - name: sample-label-rule
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="app-http"}[5m])
          )
        labels:
          team: platform
~~~

Trường `labels:` trên rule áp dụng/ghi đè labels bổ sung cho các samples đầu ra. Nếu thay `team: platform` thành `team: payments`, **series identity sẽ đổi**, dù `record` và `expr` không đổi.

Không thêm user ID, token, exception text hoặc raw URLs vào labels của recording rules: output series cũng được lưu trong TSDB và có thể lộ thông tin qua Grafana/Query API.

## 4. Nhận diện năm loại “khoảng trống lịch sử”

Không phải mọi “No data” đều do rule chưa được bật.

| Hiện tượng | Dấu hiệu | Cách phân biệt |
| --- | --- | --- |
| **Không có prehistory của metric mới** | Raw metric có từ trước; recorded metric chỉ xuất hiện kể từ ngày triển khai | Query_range raw và recorded tại cùng time range; kiểm tra thời điểm rule được nạp |
| **Bỏ lỡ hoặc thất bại evaluation** | Recorded metric có những khoảng gián đoạn trong thời gian rule lẽ ra chạy | Kiểm tra rule health, evaluation errors/last duration, logs, CPU |
| **Input mất/đổi nhãn** | Rule chạy nhưng `expr` trả vector rỗng cho một hoặc nhiều groups | Chạy `expr` trực tiếp, kiểm tra `up`, discovery/relabeling, raw labels |
| **Query không match hoặc dashboard che dữ liệu** | Recorded series tồn tại nhưng panel rỗng/chỉ hiện vài groups | Kiểm tra filters, label schema, vector matching, time range, min step, Query Inspector |
| **Series cũ ngừng ghi** | Rule bị tắt/đổi tên, series v1 không có samples mới | Query raw v1 trong các cửa sổ trước/sau ngừng rule |

### 4.1. Không đồng nhất “lookback” với hồi điền dữ liệu

Instant vector selector có cơ chế nhìn ngược đến sample gần nhất trong giới hạn **lookback delta** (thường mặc định 5 phút), trừ các quy tắc liên quan tới **staleness markers** và một số điều kiện dữ liệu khác.

Điều đó **không có nghĩa** Prometheus sinh thêm năm phút samples khi rule ngừng chạy. Nếu một series ngừng được rule xuất, kết quả instant có thể biến mất do marker stale trước khi hết lookback; trong trường hợp không có marker thích hợp, lookback có thể khiến sample cũ xuất hiện một thời gian ngắn. Dù thế nào, các mốc ghi lịch sử thực sự **không được tạo thêm**.

### 4.2. Window của hàm không tự lấp gaps

~~~promql
# Có thể trả kết quả chỉ từ một phần lịch sử nếu series mới 20 phút tuổi.
avg_over_time(service:http_requests:rate5m[24h])
~~~

`avg_over_time` tính trên **những samples có mặt trong 24 giờ**, không tự báo “đủ 24 giờ” và không tự điền zero cho 23 giờ 40 phút chưa có. Một kết quả trả về không có nghĩa cửa sổ đã có độ bao phủ như yêu cầu.

Với các phép đếm samples, có thể kiểm tra tương đối:

~~~promql
count_over_time(service:http_requests:rate5m[1h])

# Độ tuổi sample gần nhất khi time series hiện diện.
time() - timestamp(service:http_requests:rate5m)
~~~

Nếu rule ghi mỗi 30s đều đặn, một giờ có khoảng **120 recorded samples/series** khi có đầy đủ dữ liệu. Đây là số kỳ vọng gần đúng vì giới hạn cửa sổ, điểm đầu/cuối và evaluation scheduling; `count_over_time` không tự chứng minh **mỗi dữ liệu nguồn** là đầy đủ.

### 4.3. TSDB retention cũng quyết định bề dày lịch sử

Ngay cả Counter gốc cũng chỉ truy vấn được trong thời gian retention có sẵn. Nếu Prometheus giữ 15 ngày dữ liệu nhưng dashboard yêu cầu 30 ngày SLO, không thể giải quyết bằng cách đổi tên rule hoặc tăng `[30d]`. Cần hoạch định long-term storage, downsampling hoặc lưu số liệu đủ lâu với semantics phù hợp.

## 5. Đặt “hợp đồng dữ liệu” trước khi đổi recording rule

Hãy coi recording metric như một **API số liệu** mà downstream consumers phụ thuộc. Ví dụ contract v1:

| Thành phần | V1 đang dùng |
| --- | --- |
| Tên | `service:http_requests:rate5m` |
| Đơn vị | Requests/giây |
| Nguồn | `http_requests_total{job="app-http",environment="prod"}` |
| Cửa sổ | `rate(...[5m])` |
| Nhóm output | `service, environment` |
| Chu kỳ recording | 30 giây |
| Chiều bị bỏ | `instance`, `route`, `method`, `status`, `cluster` |
| Consumers | Dashboard RPS, recording error ratio, alert traffic, capacity report |
| Ý nghĩa | Tổng incoming HTTP request rate của mỗi service/environment, từ những targets được quản lý |

Một migration thêm chiều cluster cần contract v2 rõ:

| Thành phần | V2 đề xuất |
| --- | --- |
| Tên | `service_cluster:http_requests:rate5m` |
| Đơn vị | Requests/giây |
| Nguồn/cửa sổ | **Giống v1** |
| Nhóm output | `service, environment, cluster` |
| Chu kỳ | 30 giây |
| Ý nghĩa | Request rate trên mỗi cluster |
| Gộp về scope v1 | `sum by(service,environment)(service_cluster:http_requests:rate5m)` |

Điều kiện để phép gộp v2 về v1 **đúng**: v1 và v2 đọc cùng quần thể Counter, tất cả targets có cluster metadata đúng, không có double-counted sources, không có khác biệt filters/cửa sổ. Nếu v2 lọc thêm/loại bớt traffic, so sánh tổng không còn bằng nhau về định nghĩa.

### 5.1. Kiểm kê consumers trước cutover

Không chỉ tìm dashboard Grafana. Consumers có thể bao gồm:

- Dashboard panels, explore queries, template variables, Grafana transformations.
- Alerting rules Prometheus, Alertmanager routing phụ thuộc nhãn alerts, Grafana-managed alerts.
- **Recording rules downstream** dùng metric cũ làm đầu vào.
- API clients, báo cáo định kỳ, chargeback/capacity jobs, notebooks/queries được nhúng.
- Tài liệu SLO/error budget, runbooks, automated tests và external long-term storage queries.

Với từng consumer, ghi: chủ sở hữu, tên query, nhãn mong đợi, cửa sổ cần lịch sử, mức nhạy cảm với gaps, bước rollback và thời điểm có thể chuyển.

### 5.2. Đừng đổi cả tên, bộ nhãn, đơn vị và công thức cùng lúc

Nếu cùng một release thay:

~~~text
http requests/second → requests/minute
per-service → per-service-per-cluster
job="app-http" → regex chọn mọi ingress
window 5m → window 1m
~~~

thì không thể lấy mức sai khác của hai series làm chỉ báo lỗi migration: chúng **đang đo hai đại lượng khác nhau**. Tách thành các bước nhỏ với contract và phép so sánh tương ứng, hoặc đánh dấu đây là metric/SLI **hoàn toàn mới** và không cố nối lịch sử cũ.

## 6. Thiết kế dual-run v1/v2 không làm gián đoạn consumers

### 6.1. V1 giữ nguyên để làm baseline

~~~yaml
groups:
  - name: http-recording-v1
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="app-http",
              environment="prod"
            }[5m])
          )
~~~

Nếu v1 đang chạy và có người dùng, **giữ v1 hoạt động** trong giai đoạn so sánh. Không sửa trực tiếp `expr` v1 để thành v2 nếu mục tiêu là có hai kết quả độc lập để đối chiếu.

### 6.2. Thêm v2 như một recording rule độc lập

~~~yaml
groups:
  - name: http-recording-v1
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="app-http",environment="prod"
            }[5m])
          )

  - name: http-recording-v2
    interval: 30s
    rules:
      - record: service_cluster:http_requests:rate5m
        expr: |
          sum by (service, environment, cluster) (
            rate(http_requests_total{
              job="app-http",environment="prod"
            }[5m])
          )
~~~

**Vì hai groups riêng có thể đánh giá lệch nhau về thời điểm**, so sánh tức thời có thể thấy chênh lệch nhỏ trong lúc traffic tăng/giảm, dù công thức chính xác. Khi cần kiểm thử số học đúng tại cùng một evaluation timestamp, query raw expressions ở cùng một timestamp hoặc dùng test fixtures; khi cần tín hiệu production, dùng tolerance và nhiều mốc liên tiếp. Không đặt ngưỡng tuyệt đối 0 cho mọi canary.

Nếu `cluster` chưa được gắn cho một target, `sum by(service,environment,cluster)` có thể tạo group **không có nhãn cluster**. Đây là một **lỗi contract**, dù query vẫn chạy. Trước migration, kiểm tra target labels và inventory.

### 6.3. So sánh ở cùng mức aggregation

V1 output theo `service,environment`; phải gộp V2 về đúng mức ấy:

~~~promql
# V1 chuẩn.
service:http_requests:rate5m

# V2 quy về mức service để so sánh.
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)
~~~

Hiệu số:

~~~promql
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)
-
on (service, environment)
service:http_requests:rate5m
~~~

Độ lệch tuyệt đối:

~~~promql
abs(
  sum by (service, environment) (
    service_cluster:http_requests:rate5m
  )
  -
  on (service, environment)
  service:http_requests:rate5m
)
~~~

Kết quả **không có series match** thì PromQL có thể trả vector rỗng; **không coi vector rỗng là độ lệch 0**. Kiểm tra thêm hiện diện riêng của hai metrics, số lượng groups dự kiến và annotations API.

### 6.4. So sánh tương đối và mẫu số nhỏ

Khi traffic v1 khoảng 1.000 RPS, sai khác 0,2 RPS có thể không đáng kể. Khi v1 gần 0, phép chia sai khác tương đối có thể rất lớn. Một chỉ báo sai số tương đối có kiểm soát:

~~~promql
abs(
  sum by (service, environment) (
    service_cluster:http_requests:rate5m
  )
  -
  on (service, environment)
  service:http_requests:rate5m
)
/
clamp_min(service:http_requests:rate5m, 1)
~~~

Vì denominator được clamp về tối thiểu **1 RPS**, đây là phép đo **diagnostic**, không phải phần trăm sai số tuyệt đối chính xác khi traffic thấp. Khi baseline thực sự <1 RPS, so sánh absolute difference và kiểm tra mức traffic thay vì phán đoán từ percentage.

### 6.5. Tình huống tạo kết quả giống nhưng sai dữ liệu

Nếu cả v1 và v2 đều chỉ nhìn những targets còn `up=1`, một instance bị loại khỏi discovery có thể khiến **cả hai metric cùng thấp sai** mà diff vẫn bằng 0. So sánh v1/v2 kiểm chứng **migration parity**, không chứng minh **coverage toàn dịch vụ**. Cần kiểm tra `up`, expected replicas, raw Counter rates và metadata của targets.

## 7. Tại sao cần một khoảng chạy song song đủ dài?

### 7.1. Overlap là dữ liệu so sánh, không tự phục hồi lịch sử trước đó

Ví dụ:

~~~text
09:00             10:00                   11:00
|-----------------|-----------------------|
V1: ================================...         (đã chạy từ trước)
V2:                  ==================...         (bắt đầu 10:00)
                                     ^
                            Bắt đầu đủ thời gian quan sát
~~~

Đến 11:00, V2 có khoảng một giờ recorded samples nếu hoạt động liên tục, **không có samples trước 10:00**. Một dashboard chỉ xem 15 phút gần nhất có thể chuyển sang v2; panel lịch sử 30 ngày chưa thể hiển thị đầy đủ bằng v2 thuần nếu không có dữ liệu đã được hồi điền hợp lệ.

### 7.2. Độ dài overlap phụ thuộc consumer

| Consumer | Nhu cầu lịch sử | Hướng tiếp cận |
| --- | --- | --- |
| Dashboard RPS 15m | Phút đến giờ | Chuyển sau khi v2 ổn định, có đủ điểm và xác minh parity |
| Alert traffic bất thường 5m | Ít nhất vài cửa sổ `[5m]` và `for` | Chạy canary alert, so sánh firing/pending và kiểm tra gaps |
| Cảnh báo dùng baseline 24h | **24h v2 thực sự được ghi** nếu không có backfill | Tiếp tục dùng v1 hoặc raw query đến khi đủ lịch sử |
| Báo cáo 30 ngày | 30 ngày lịch sử theo contract v2 | Dual-run đủ dài, giữ v1 cho lịch sử cũ hoặc backfill có kiểm soát |
| SLI 30d từ raw Counters | Tùy retention raw, không nhất thiết dựa trên recording v2 | Tính đúng từ số good/valid events, không bình quân các rate ratios |

Không đặt “chạy song song một giờ là đủ” cho mọi consumer. Một rule chạy được sau 1 giờ **không đồng nghĩa** đã đủ điều kiện thay thế một query `avg_over_time(metric[7d])` hoặc `increase(metric_counter[30d])`.

### 7.3. Cửa sổ SLI và sự thay đổi ý nghĩa

Nếu thay đổi `good`/`bad` hoặc phạm vi valid events, **overlap giúp đo sự khác biệt**, nhưng không khiến lịch sử v1 trở thành lịch sử có ý nghĩa v2. Cần quyết định rõ báo cáo SLO sẽ:

- Giữ lại SLI cũ cho thời gian trước cutover và công bố chính thức **đổi định nghĩa** từ mốc nào.
- Tính lại từ raw events có đủ thông tin để áp dụng định nghĩa mới, nếu hạ tầng hỗ trợ.
- Bắt đầu một chu kỳ SLO mới theo chính sách đã thống nhất, thay vì nối hai phân số khác quần thể.

Không đổi nghĩa của một chỉ số đang được dùng để báo cáo cam kết mà không ghi mốc và thông báo stakeholders.

## 8. Gaps, lookback và chiến lược query lịch sử

### 8.1. Truy vấn xem trước và sau cutover

Giả sử cutover lúc 10:00. Trên Grafana hoặc HTTP `query_range`:

~~~promql
service:http_requests:rate5m

service_cluster:http_requests:rate5m
~~~

Trước 10:00, V2 không có samples. Sau 10:00, V2 dần xuất hiện. Nếu query V2 tại thời điểm sớm hơn ngày rule được tạo, Prometheus không tính `expr` của rule V2 thay bạn — metric recording chỉ chứa **samples đã thực sự ghi**.

### 8.2. Query fallback `or`: có thể tiện nhưng không là kế hoạch migration

Một query có thể hợp nhất hai nguồn ở cùng độ nhãn:

~~~promql
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)
or on (service, environment)
service:http_requests:rate5m
~~~

Toán tử `or` giữ V2 ở các nhãn có V2, và chỉ dùng V1 khi V2 **không có** phần tử tương ứng ở lần đánh giá đó. Nó có thể giúp hiển thị lịch sử V1 trước ngày V2 được bật.

**Tuy nhiên, không dùng fallback này một cách mù quáng**, bởi:

1. Nếu V2 **thiếu một cluster** nhưng vẫn có một cluster khác trong cùng service, `sum(v2)` vẫn tạo phần tử; `or` sẽ ưu tiên tổng v2 **thiếu contribution**, không chọn lại v1.
2. Nếu V2 có **công thức/đơn vị mới**, việc nối các phần kết quả khác nghĩa tạo đường tưởng liên tục nhưng thực ra không so sánh được.
3. Nếu V2 bị lỗi, fallback V1 có thể **che sự cố** thay vì báo “V2 không đạt”.
4. Với alerting/SLI, tự ý fallback có thể làm mất nguồn gốc số liệu và đổi điều kiện firing.

Nếu muốn **stitch lịch sử ở mốc cutover**, phải chỉ định cutoff tường minh trong thiết kế query hoặc trên tầng báo cáo, kiểm chứng cùng contract và **đánh dấu ranh giới**. Hầu hết dashboard vận hành nên **hiển thị V1/V2 thành hai series trong overlap**, rồi chuyển dứt khoát cho dữ liệu mới khi đã đạt điều kiện, thay vì giữ fallback mãi.

### 8.3. Không tính `rate()` lần nữa trên recorded rate

~~~promql
# SAI về ngữ nghĩa: rate của rate không phải mức tăng request Counter.
rate(service:http_requests:rate5m[1h])
~~~

`service:http_requests:rate5m` đã có đơn vị requests/giây và là Gauge-like recorded value, không phải Counter requests tích lũy. `rate` trên nó cho **tốc độ thay đổi của RPS**, lại còn dùng reset handling Counter không phù hợp. Không dùng nó để suy ra số requests 1 giờ.

Để tính lượng requests trong giờ từ Counters nguồn, ưu tiên:

~~~promql
sum by (service, environment) (
  increase(http_requests_total{
    job="app-http",environment="prod"
  }[1h])
)
~~~

Nếu dữ liệu nguồn đã bị giữ quá ngắn, cần kiến trúc lưu/rollup có bảo toàn **tổng numerator và denominator**, chứ không tự động suy luận một SLI dài hạn từ trung bình các tỷ lệ ngắn hạn.

## 9. Kiểm thử rules trước khi reload

### 9.1. Kiểm tra cú pháp và loading path

Trong thư mục lab có `promtool` và file `rules.yml`:

~~~bash
promtool check rules rules.yml
~~~

Lệnh này kiểm tra YAML và biểu thức/rules theo khả năng của phiên bản `promtool` hiện dùng. **Nó không chứng minh** dữ liệu production tồn tại, không kiểm tra đủ lịch sử, và không đảm bảo tất cả labels nhóm được populate.

Đối với Prometheus config:

~~~bash
promtool check config prometheus.yml
~~~

Kiểm tra file config được nạp, `rule_files` trỏ đúng file, và quy trình deployment thật có copy/mount phiên bản file mong muốn. Sau khi reload, phải kiểm tra **trạng thái rules thực** qua Prometheus UI/API; chỉ có `promtool check` PASS không có nghĩa instance đã nạp phiên bản mới.

### 9.2. Unit test với promtool: bài toán hai clusters

Ví dụ `rules.yml`:

~~~yaml
groups:
  - name: demo-recordings
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="app-http"}[5m])
          )

      - record: service_cluster:http_requests:rate5m
        expr: |
          sum by (service, environment, cluster) (
            rate(http_requests_total{job="app-http"}[5m])
          )
~~~

Ví dụ `rule_tests.yml`:

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 30s

tests:
  - interval: 30s
    input_series:
      - series: 'http_requests_total{job="app-http",service="checkout",environment="prod",cluster="east",instance="a"}'
        values: '0+300x20'
      - series: 'http_requests_total{job="app-http",service="checkout",environment="prod",cluster="west",instance="b"}'
        values: '0+600x20'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout",environment="prod"}'
            value: 30

      - expr: 'service_cluster:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'service_cluster:http_requests:rate5m{service="checkout",environment="prod",cluster="east"}'
            value: 10
          - labels: 'service_cluster:http_requests:rate5m{service="checkout",environment="prod",cluster="west"}'
            value: 20
~~~

`0+300x20` biểu diễn Counter tăng 300 mỗi 30 giây, tương đương 10 requests/giây; `0+600x20` tương đương 20 RPS. Tại mốc đánh giá 10 phút, dự kiến V1 = **30 RPS**, V2 = **10 và 20 RPS**, nếu dữ liệu nguồn đều đặn và rule được thực thi như mô hình test.

Chạy:

~~~bash
promtool test rules rule_tests.yml
~~~

Đây là **fixture hướng dẫn để người học kiểm thử**, không phải kết quả lệnh đã được chạy trong workspace của module. Khi áp dụng thật, dùng `promtool` đúng phiên bản Prometheus và điều chỉnh ví dụ theo syntax/rule group thực tế. Test thêm trường hợp Counter reset, target mất nhãn `cluster`, số samples không đủ và duplicate labels.

### 9.3. Test output semantics, không chỉ syntax

Một checklist unit/regression nên gồm:

- Tính đúng tên output và giữ chính xác labels đã công bố trong contract.
- V1 bằng tổng V2 sau khi aggregate về cùng chiều khi quần thể không đổi.
- Counter reset từng instance không tạo spike lớn vì dùng `rate()` trước `sum()`.
- Nếu source không còn samples, rule không tự tạo số 0 giả.
- Không tạo hai series cùng metric name **và cùng bộ labels** từ một rule evaluation.
- Test cả trường hợp nhiều services, cluster labels thiếu, label value trống, group bị mất source.
- Không tính lại availability bằng `avg()` của per-cluster ratios nếu traffic không đều.

**Trong STEP 4, đây là hướng dẫn thực hành cho người học.** Quy trình Content QA và thực thi test của toàn module thuộc các bước hậu kiểm của Prime, không suy luận rằng bài học đã được chạy thử chỉ từ ví dụ YAML.

## 10. Lab Docker Compose: nhìn thấy lịch sử V1 và khoảng trống V2

Mục tiêu lab: khởi động Prometheus với **V1 đã chạy**, thêm **V2 ở thời điểm sau đó**, reload, chứng kiến series V2 chỉ bắt đầu ghi từ lần evaluation đầu tiên, đối chiếu RPS hai nhóm `cluster` với V1, rồi thử rollback. Lab sinh **Counters giả lập**, không gửi HTTP request nghiệp vụ thật.

Tạo bốn file `app.py`, `prometheus.yml`, `rules.yml` và `compose.yaml` **trong một thư mục thực hành riêng**. Các lệnh/đoạn cấu hình dưới đây chỉ minh họa cho người học, không được thực thi trong lúc worker viết bài.

### 10.1. File `app.py` — hai nguồn có lưu lượng khác nhau

~~~python
import os
import time
from prometheus_client import Counter, start_http_server

PROFILE = os.environ.get("PROFILE", "east")

if PROFILE == "east":
    good_per_tick, bad_per_tick = 48, 2
elif PROFILE == "west":
    good_per_tick, bad_per_tick = 95, 5
else:
    raise ValueError("PROFILE must be east or west")

requests = Counter(
    "demo_http_requests",
    "Synthetic HTTP requests emitted on each tick.",
    ["status"],
)
good = requests.labels(status="200")
bad = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")
while True:
    good.inc(good_per_tick)
    bad.inc(bad_per_tick)
    time.sleep(5)
~~~

Client xuất Counter `demo_http_requests` thành metric `demo_http_requests_total`. Trong trường hợp lý tưởng:

| Exporter | Requests mỗi 5s | RPS | HTTP 5xx mỗi 5s |
| --- | ---: | ---: | ---: |
| east | 50 | 10 | 2 |
| west | 100 | 20 | 5 |
| **Toàn checkout** | **150** | **30** | **7** |

Synthetic error ratio là `7/150≈4,67%`. Lab này dùng RPS đơn giản để chứng minh **nhãn và khoảng trống thời gian**, không triển khai một SLO sản phẩm thật.

### 10.2. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    static_configs:
      - targets: ["east-app:8000"]
        labels:
          service: checkout
          environment: prod
          cluster: east

      - targets: ["west-app:8000"]
        labels:
          service: checkout
          environment: prod
          cluster: west
~~~

Trong lab, `service`, `environment` và `cluster` là target labels do Prometheus gắn. Hai exporters không cần đưa các labels này vào mã Python.

### 10.3. File `rules.yml` ban đầu — chỉ chạy V1

~~~yaml
groups:
  - name: demo-recordings-v1
    interval: 30s
    rules:
      - record: service:demo_http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(demo_http_requests_total{job="app-http"}[5m])
          )
~~~

V1 tổng hợp east và west vào **một series/service**. Giá trị dự kiến gần 30 RPS khi hai exporters hoạt động ổn định và đã đủ samples cho `rate()`.

### 10.4. File `compose.yaml`

~~~yaml
services:
  east-app:
    image: python:3.12-slim
    environment:
      PROFILE: east
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  west-app:
    image: python:3.12-slim
    environment:
      PROFILE: west
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=2d
      - --web.enable-lifecycle
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - east-app
      - west-app

volumes:
  prometheus-data:
~~~

**Cảnh báo bảo mật:** `--web.enable-lifecycle` cho phép gọi endpoint reload, chỉ bật trong **lab local** với port 9090 bind tại `127.0.0.1`. Không bật endpoint quản trị này trên giao diện công khai/production không được kiểm soát. Production dùng quy trình reload/deploy đã phê duyệt, xác thực, network segmentation và automation phù hợp.

Lab tải images và cài `prometheus-client` qua network khi khởi động. Môi trường production cần pin image phiên bản/digest, khóa dependency versions, build image sẵn và thiết lập quyền thích hợp; không copy Compose minh họa thành triển khai production.

### 10.5. Chạy lab và xác minh V1

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 east-app
docker compose logs --tail=30 west-app
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
docker compose exec prometheus \
  promtool check rules /etc/prometheus/rules.yml
~~~

Mở:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/rules
http://127.0.0.1:9090/graph
~~~

Kiểm tra trong Prometheus UI:

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

sum by (service, environment) (
  rate(demo_http_requests_total{job="app-http"}[5m])
)

service:demo_http_requests:rate5m
~~~

Nếu các exporters chưa sẵn sàng, target có thể tạm `DOWN` khi `pip install` đang chạy. Xem logs và xác nhận hai targets `UP`. `rate()` cần ít nhất hai samples; v1 cũng chỉ ghi output khi `expr` thực sự có result.

**Quan sát mốc đầu V1:** Chọn một Graph time range đủ rộng để thấy điểm ghi đầu tiên, không dùng giá trị v1 tức thời làm bằng chứng có đầy đủ lịch sử trước lúc startup.

### 10.6. Thêm V2 mà không xóa V1

Sau khi đã quan sát V1 qua nhiều lần evaluation, sửa file `rules.yml` **trong thư mục lab** thành:

~~~yaml
groups:
  - name: demo-recordings-v1
    interval: 30s
    rules:
      - record: service:demo_http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(demo_http_requests_total{job="app-http"}[5m])
          )

  - name: demo-recordings-v2
    interval: 30s
    rules:
      - record: service_cluster:demo_http_requests:rate5m
        expr: |
          sum by (service, environment, cluster) (
            rate(demo_http_requests_total{job="app-http"}[5m])
          )
~~~

Kiểm tra và reload:

~~~bash
docker compose exec prometheus \
  promtool check rules /etc/prometheus/rules.yml

curl --request POST http://127.0.0.1:9090/-/reload
~~~

`/-/reload` ở đây hoạt động **vì lab đã bật `--web.enable-lifecycle`**. Nếu muốn dùng endpoint trong một môi trường khác, không suy đoán rằng nó được bật hoặc được phép truy cập. Sau reload, kiểm tra `/rules` hoặc `/api/v1/rules` và logs để chắc chắn V2 đã được nạp, không chỉ nhìn status của `curl`.

### 10.7. Chứng minh V2 không có prehistory

Chạy hai queries trong Graph cùng phạm vi thời gian:

~~~promql
service:demo_http_requests:rate5m

service_cluster:demo_http_requests:rate5m
~~~

Kỳ vọng:

- V1 có samples từ **trước thời điểm thêm V2**.
- V2 chỉ có samples **sau lần evaluation thành công đầu tiên** của V2.
- V2 có hai series `cluster=east` và `cluster=west`; giá trị gần **10 RPS** và **20 RPS**.
- V1 có một series `service=checkout,environment=prod`, giá trị gần **30 RPS**.

Nếu V2 không xuất hiện, kiểm tra file `rules.yml` đã thực sự được mount và reload, rule group health, Counter source, labels và số samples cho `rate()`.

So sánh:

~~~promql
# Tổng V2 trên mọi clusters.
sum by (service, environment) (
  service_cluster:demo_http_requests:rate5m
)

# Sai khác so với V1.
abs(
  sum by (service, environment) (
    service_cluster:demo_http_requests:rate5m
  )
  -
  on (service, environment)
  service:demo_http_requests:rate5m
)
~~~

Trong lúc traffic synthetic ổn định, sai khác thường nhỏ. Nếu hai rule groups đánh giá lệch timestamp hoặc exporter tick/scrape không đồng bộ, không yêu cầu chênh lệch luôn đúng 0 đến mọi chữ số.

### 10.8. Kiểm tra độ phủ lịch sử bằng count_over_time

~~~promql
count_over_time(service:demo_http_requests:rate5m[1h])

count_over_time(service_cluster:demo_http_requests:rate5m[1h])
~~~

Nếu V1 đã chạy một khoảng lâu còn V2 chỉ chạy ngắn, số samples V1 có mặt trong một giờ **lớn hơn** V2. Đừng nghĩ query `[1h]` khiến V2 tự có một giờ dữ liệu.

Để xem ghi gần nhất:

~~~promql
time() - timestamp(service:demo_http_requests:rate5m)

time() - timestamp(service_cluster:demo_http_requests:rate5m)
~~~

Các biểu thức `time() - timestamp(...)` cho độ tuổi sample **khi instant selector có kết quả**; nếu series hoàn toàn absent, biểu thức cũng absent, không tự trả “vô cùng”. Chẩn đoán mất nhóm riêng bằng rules health và expected inventory.

### 10.9. Tắt V1 để quan sát consumer bị ngắt

Chỉ **trong lab**, xóa rule V1 khỏi `rules.yml`, giữ V2, kiểm tra và reload. Query V1 trên time range quá khứ vẫn có thể nhìn thấy các samples **đã lưu**, nhưng V1 không tiếp tục ghi samples mới. Khi chạy instant query ở thời gian hiện tại, V1 có thể trở thành stale/absent tùy thời điểm và cơ chế staleness.

**Đừng thực hiện thao tác tắt V1 như trên trong production trước khi consumer inventory, canary, lịch sử và rollback đạt điều kiện.** Bản lab minh họa hậu quả, không phải quy trình cutover mặc định.

Để khôi phục, thêm lại V1 vào `rules.yml` và reload. Lưu ý: việc khôi phục chỉ làm V1 **tiếp tục ghi từ các evaluation mới**, **không tự bù** toàn bộ các mốc V1 bị bỏ qua khi nó tắt.

### 10.10. Dọn lab

~~~bash
docker compose down
~~~

`docker compose down` không mặc định xóa named volume `prometheus-data`. Nếu chạy lại, có thể thấy dữ liệu của phiên lab trước còn trong retention. Chỉ xóa volume khi đã kiểm tra đó là dữ liệu thí nghiệm có thể bỏ.

## 11. Triển khai từng giai đoạn: từ đề xuất tới cutover

### 11.1. Giai đoạn A — Inventory, hợp đồng dữ liệu và kế hoạch thay đổi

Đầu vào:

1. V1 metric name, `expr`, source, labels, unit, evaluation interval và retention.
2. Danh sách consumers (dashboards, alerts, recording dependencies, API clients, SLO reports).
3. V2 contract và lý do thay đổi (thêm `cluster`, sửa event population, performance hay histogram migration).
4. Khoảng lịch sử từng consumer cần; có dùng `[5m]`, `[1h]`, `[7d]` hoặc `[30d]` không.
5. Tiêu chí parity, ngưỡng sai số được chấp nhận, expected target groups, yêu cầu bảo mật và ngân sách TSDB.

**Điều kiện sang B:** owner đồng ý sự khác biệt giữa v1/v2 là gì, và biết chính xác consumer nào không thể cutover ngay vì thiếu lịch sử.

### 11.2. Giai đoạn B — Kiểm thử tĩnh và môi trường giả lập

- `promtool check config` và `promtool check rules`.
- `promtool test rules` với Counter reset, nhiều clusters, no data và duplicate/missing labels.
- Đối chiếu output label set với hợp đồng; cảnh báo nếu V2 vô tình thêm `instance`, raw `uri` hoặc nhãn động.
- Review query cost: nhóm mới có tạo nhiều output series hơn không, một số dashboard có dùng range query dài hơn trước không?

**Điều kiện sang C:** syntax/test fixtures PASS và không có thay đổi ngữ nghĩa ngoài danh sách đã duyệt. Đây chưa phải production parity.

### 11.3. Giai đoạn C — Dual-run ở production

- Giữ V1 như trước.
- Thêm V2 **cùng lúc** nhưng với metric name khác, không ghi đè V1.
- Xác minh V2 thật sự có samples, đầy đủ các `service/environment/cluster` dự kiến.
- So sánh V1 với V2 sau khi aggregate về cùng scope, trong nhiều thời điểm/traffic patterns.
- Kiểm tra rule evaluation health và nguồn `up`/discovery.
- Xem TSDB head series, query duration và tài nguyên do gấp đôi rules có thể tăng.

**Điều kiện sang D:** đủ overlap cho canary consumer cụ thể, parity đạt và không có missing cohorts/nhãn, đánh giá tài nguyên chấp nhận được.

### 11.4. Giai đoạn D — Canary consumers

Chọn một dashboard nội bộ hoặc alert **không gửi thông báo trực tiếp** làm canary:

- Panel V1 và V2 cùng tồn tại, ghi rõ đơn vị/labels và mốc triển khai.
- Canary recording rule downstream dùng V2, đối chiếu với V1 ở cùng scope.
- Canary alert theo dõi điều kiện `firing/pending` nhưng không tạo notifications trùng tới trực vận hành.
- Query SLI/error-budget được so sánh với bộ numerator/denominator; không chỉ so một phần trăm tổng.

**Điều kiện sang E:** dashboard/alert canary có dữ liệu liên tục ở các cửa sổ cần thiết và không phát sinh cảnh báo giả/thiếu cảnh báo do đổi metric.

### 11.5. Giai đoạn E — Cutover có kiểm soát

Chuyển consumers theo nhóm ưu tiên:

1. Dashboard chẩn đoán trong vài phút gần đây.
2. Recording rules downstream không cần prehistory dài.
3. Dashboard operational ngắn hạn.
4. Alerting rules cần đủ historical window và xét hiệu ứng `for`.
5. SLO/report dài hạn hoặc baseline đặc thù, chỉ sau khi xử lý yêu cầu lịch sử.

Với mỗi consumer ghi lại **thời điểm cutover**, phiên bản truy vấn, owner và trạng thái xác nhận. Không đổi tất cả dashboard, alerts và report cùng lúc nếu rủi ro làm mất đường quan sát.

### 11.6. Giai đoạn F — Stabilization và deprecation

Sau cutover, tiếp tục duy trì V1 trong giai đoạn bảo toàn khả năng rollback phù hợp. Chỉ xóa V1 khi:

- Danh sách consumers còn dùng V1 đã về 0 hoặc đã có kế hoạch chuyển hợp lệ.
- Tất cả dashboards, alerts, SLOs cần lịch sử đã có giải pháp.
- V2 đủ tính đúng đắn, dữ liệu coverage, độ ổn định và năng lực tài nguyên.
- Có người chịu trách nhiệm quyết định deprecation và mốc lưu giữ tài liệu/runbook.

**Không tự xóa series v1 khỏi TSDB chỉ vì ngừng rule**; dữ liệu đã ghi được quản lý theo retention. Đừng sửa trực tiếp TSDB đang chạy để “dọn lịch sử”.

## 12. Lập kế hoạch cho khoảng trống lịch sử và backfill

### 12.1. Chọn chiến lược theo nhu cầu thực

| Nhu cầu | Chiến lược | Ưu/nhược điểm |
| --- | --- | --- |
| Chỉ panel ngắn hạn | Đợi V2 có đủ điểm rồi cutover | Đơn giản, không cần hồi điền |
| Graph nhiều tháng nhưng raw còn đủ | Dùng raw expression cho phần lịch sử trước mốc, V2 cho phần mới; phân biệt hai nguồn | Không ghi dữ liệu mới ngược thời gian; raw query có thể tốn CPU |
| Alert baseline 7 ngày | Duy trì V1 hoặc raw query cho đến khi V2 có đủ 7 ngày dữ liệu | Giữ tính liên tục, cần overlap đủ |
| Báo cáo SLO đã đổi định nghĩa | Bắt đầu kỳ mới có chú thích, hoặc tính lại chính xác từ raw events nếu có đủ | Không nối dữ liệu khác nghĩa |
| Bắt buộc V2 có prehistory cùng schema | Lập một dự án backfill **được hỗ trợ và kiểm thử riêng** | Có rủi ro trùng series, thời điểm, TSDB/storage |
| Raw history không còn | Trình bày rõ lỗ hổng và thời điểm bắt đầu dữ liệu mới | Không thể “khôi phục chính xác” từ thông tin không được lưu |

### 12.2. Backfill không phải một lần reload

Một backfill đúng nghĩa là **tính kết quả rule ở các timestamp lịch sử** rồi ghi lại thành samples để query đến các mốc trước ngày rule được bật. Prometheus **không tự làm điều này** khi reload cấu hình recording rules.

Nếu tổ chức buộc phải backfill, kế hoạch cần xác định:

- **Nguồn dữ liệu:** raw Counters/histograms còn đủ retention và có chất lượng tốt không?
- **Điểm thời gian:** đánh giá từ mốc nào tới mốc nào, cùng cadence/step với rule tương lai không?
- **Định nghĩa:** metric name, labels, unit, cửa sổ và rule semantics lịch sử có đúng V2 không?
- **Đích ghi:** local TSDB hay hệ thống long-term storage; cơ chế tạo/nhập blocks hoặc remote writes có **được nhà cung cấp hỗ trợ** không?
- **Trùng lặp:** tránh ghi cùng metric/labels/timestamp hai lần, không đè live TSDB, không trùng phần V2 đã chạy.
- **An toàn dữ liệu:** chạy thử trên môi trường tách biệt/bản sao, backup, kiểm tra blocks/queries, rollback procedure, owner phê duyệt.
- **Giới hạn tài nguyên:** số series, cardinality, kích thước blocks, thời gian truy vấn lịch sử và I/O.

Trong bài này **không đưa lệnh sửa trực tiếp thư mục TSDB đang chạy** vì cách backfill tùy phiên bản Prometheus/backend, dễ gây hỏng dữ liệu nếu áp dụng bừa. Kiểm tra tài liệu chính thức của đúng phiên bản và thử nghiệm trên dữ liệu không quan trọng trước khi thực hiện bất kỳ thao tác ghi lịch sử nào.

### 12.3. Raw expression truy vấn lịch sử khác recording metric

Giả sử V2 thực chất là:

~~~promql
sum by (service, environment, cluster) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Khi dùng biểu thức này trong **query_range** tại những mốc thuộc tháng trước, Prometheus có thể **tính trực tiếp từ raw Counters của tháng trước** nếu raw samples còn trong storage và labels đúng. Còn selector:

~~~promql
service_cluster:http_requests:rate5m
~~~

chỉ đọc **recorded samples** đã được ghi, nên vẫn không có prehistory. Hai cách có cùng ý nghĩa hiện tại nhưng khác **thời điểm và chi phí tính toán**. Không nhầm “có thể query raw lịch sử” với “đã backfill V2”.

## 13. Thay đổi phụ thuộc alerting và recording rules

### 13.1. Alert có thể mất tín hiệu thay vì báo lỗi

Ví dụ alert:

~~~yaml
groups:
  - name: service-traffic-alerts
    rules:
      - alert: CheckoutNoTraffic
        expr: |
          service:http_requests:rate5m{service="checkout"} < 0.1
        for: 10m
        labels:
          severity: warning
~~~

Nếu V1 metric bị ngừng, selector trong `expr` có thể trả **vector rỗng**. Alert trên sẽ không tạo phần tử mới để firing, **không tự báo “rule source missing”**. Đây là rủi ro lớn khi xóa metric cũ mà chưa đổi alert.

Không sửa bằng `or vector(0)` cho mọi service: nó có thể tạo một sample không nhãn, đánh đồng mất quan sát với traffic bằng 0. Nên có **data-presence** và expected inventory alerts riêng:

~~~promql
# Chỉ phát hiện toàn bộ metric/query không có series,
# không phát hiện mất một trong nhiều service.
absent(service:http_requests:rate5m)

# Raw scrape health của các targets còn được quản lý.
up{job="app-http"} == 0
~~~

`absent()` chỉ kiểm tra sự vắng mặt của vector theo selector hiện tại; nếu cần phát hiện **thiếu từng service** hay từng cluster, phải so với tập expected entities từ inventory/metadata được quản trị, không chỉ đếm tổng series còn lại.

### 13.2. Không nên chạy hai production alerts trùng thông báo

Nếu tạo V1 alert và V2 alert song song, cả hai có thể firing cho cùng một sự cố, tạo trùng incidents/pages. Cách canary an toàn:

- Ghi V2 ra metric riêng và có dashboard so sánh.
- Dùng canary alert được định tuyến sang kênh kiểm thử hoặc `no-notify` trong môi trường cho phép.
- So sánh `pending`, `firing`, label sets và độ trễ kích hoạt qua cùng thời gian.
- Chỉ chuyển production alert khi V2 thực sự đủ lịch sử và tất cả nhãn cần cho routing vẫn còn.
- Giữ rollback rõ ràng và tránh hai alert cùng paging một incident.

Nếu label `service`/`team` bị đổi trong V2, Alertmanager routing hoặc Grafana contact points có thể thay đổi ngoài ý muốn. Kiểm thử **nhãn alert đầu ra**, không chỉ giá trị PromQL.

### 13.3. Rule phụ thuộc vào ratio và window dài

Giả sử V2 đã có `requests/s` theo cluster nhưng ratio cần total error requests/s:

~~~promql
sum by (service, environment) (
  service_cluster:http_5xx:rate5m
)
/
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)
~~~

Ví dụ này **giả định** `service_cluster:http_5xx:rate5m` cũng được tạo riêng từ raw HTTP 5xx Counter. Không được sử dụng một metric chưa tồn tại và hiểu vector rỗng là 0 lỗi.

Khi migration SLI, nên chuyển **cặp numerator và denominator cùng lúc** về cùng contract, kiểm tra logic `good/valid/bad` và độ phủ các nhóm. Không chỉ thay tên denominator mà giữ numerator từ quần thể cũ.

## 14. Health metrics và tín hiệu cần quan sát khi đổi rule

### 14.1. Các tín hiệu kỹ thuật

Prometheus có các metrics tự giám sát rule evaluator, ví dụ tên sau ở các phiên bản hỗ trợ:

~~~promql
# Có lỗi evaluation mới không?
rate(prometheus_rule_evaluation_failures_total[5m])

# Có missed iterations do group chạy chậm/tải nặng không?
rate(prometheus_rule_group_iterations_missed_total[5m])

# Lần chạy rule group tốn bao nhiêu giây?
prometheus_rule_group_last_duration_seconds

# Chu kỳ rule group được cấu hình, nếu metric có ở phiên bản này.
prometheus_rule_group_interval_seconds
~~~

**Kiểm tra tên metrics và labels thực tế trong Prometheus đang chạy**, vì chi tiết telemetry có thể thay đổi giữa các phiên bản. Xem thêm `/rules` và `/api/v1/rules` để biết group, rule health, last evaluation và evaluation duration.

Nếu duration của một group thường xuyên gần hoặc vượt interval, hệ thống có nguy cơ **bỏ lỡ evaluations**, khiến recorded samples gián đoạn. Tối ưu PromQL, giảm cardinality, giảm số consumers trùng hoặc điều chỉnh group interval theo nhu cầu; không chỉ thay dashboard step.

### 14.2. Giám sát output completeness

Các truy vấn hữu ích:

~~~promql
# Số series V1 đang xuất hiện, theo service.
count by (service, environment) (
  service:http_requests:rate5m
)

# Số series V2 đang xuất hiện, chia theo service.
count by (service, environment) (
  service_cluster:http_requests:rate5m
)

# Tổng V2 gộp về cùng scope V1.
sum by (service, environment) (
  service_cluster:http_requests:rate5m
)

# Cửa sổ đã ghi được bao nhiêu mốc V2?
count_over_time(service_cluster:http_requests:rate5m[1h])
~~~

**Số series V2 không nhất thiết bằng số targets**, vì rule có thể aggregate theo cluster và nhiều instances trong một cluster. Nếu kỳ vọng hai clusters nhưng chỉ có một v2 series, cần kiểm tra labels của targets, `up`, raw Counter và group evaluation.

### 14.3. SLI của hệ thống giám sát riêng với SLI dịch vụ

Đừng đưa rule evaluation failures vào request-based availability SLI của checkout. Một rule evaluation lỗi nghĩa là **đo lường không đủ tin cậy**, không tự đồng nghĩa checkout đã lỗi với người dùng. Tuy nhiên, nếu hệ thống không đo được SLI, phải ghi nhận đó là **monitoring coverage incident** và xử lý thích hợp.

## 15. Hạn chế hiệu năng, cardinality và chi phí dual-run

### 15.1. V2 tăng số series ở đâu?

Giả sử v1 có:

~~~text
100 services × 2 environments = 200 recorded series
~~~

V2 giữ thêm `cluster` và mỗi service/environment có 4 clusters:

~~~text
100 × 2 × 4 = 800 recorded series
~~~

Trong overlap, chỉ riêng hai recording metrics có khoảng **200 + 800 = 1.000 series** nếu mọi tổ hợp xuất hiện. Mỗi series được đánh giá mỗi 30s, tức tối đa xấp xỉ:

\[
1.000 \times \frac{60}{30}
=2.000\ \text{recorded samples/phút}.
\]

Đó mới chỉ là **output**. Mỗi evaluation còn chạy query trên **raw time series**; hai groups có thể đọc trùng dữ liệu, tăng CPU và TSDB query pressure. Với hàng trăm nghìn raw series, chi phí compute có thể vượt chi phí ghi output.

### 15.2. Thay đổi labels có thể phóng đại đầu ra

Nếu vô tình giữ thêm `instance`, `route`, `status`, `pod_uid` hoặc raw URL trong `sum by(...)`, số recorded series có thể tăng rất mạnh. Không dùng `without(instance)` khi có nhiều labels mới khó kiểm soát; `sum by(service,environment,cluster)` làm contract output rõ ràng và ổn định hơn.

Thêm `customer_id`, email, token, request ID hoặc session ID vào recorded labels vừa gây cardinality, vừa làm dữ liệu nhạy cảm có thể xuất hiện trong TSDB/query API/dashboards.

### 15.3. Điều chỉnh group interval có tác động thực

- `interval=15s` với scrape 60s: có thể ghi nhiều kết quả từ dữ liệu nguồn không đổi giữa hai lần scrape, tăng compute/storage.
- `interval=5m` với consumer chờ tín hiệu nhanh: output quá thưa và alert có độ trễ.
- Interval quá dài so với lookback/refresh có thể khiến các query instant hoặc visualizations có khoảng rỗng.
- Query duration dài hơn interval có thể dẫn tới missed iterations; cần theo dõi rule group health.

Chọn interval dựa trên freshness mong muốn, scrape cadence, số rules/series, nhu cầu alert và ngân sách tài nguyên. Tránh đổi group interval đồng thời đổi metric semantics khi chưa có test.

## 16. Rollback: quay lại rule cũ mà không làm “lịch sử tự lành”

### 16.1. Điều kiện kích hoạt rollback

Ví dụ rollback khi:

- V2 có missing services/clusters hoặc sai lệch vượt tolerance trong nhiều evaluations.
- Rule evaluation failures/missed iterations tăng hoặc Prometheus vượt query/TSDB budget.
- Alerts/grafana ở v2 không có data dù v1 và raw vẫn bình thường.
- V2 đổi nhãn gây sai Alertmanager routing.
- Dữ liệu v2 không đáp ứng history window mà consumer bắt buộc có.

### 16.2. Kịch bản rollback chuẩn

1. **Giữ V1 còn sống trong overlap**: quay dashboard/alert về V1 theo cấu hình đã chụp lại.
2. Ngừng canary V2 paging nếu cần, giữ log và metrics để điều tra.
3. Sửa lỗi v2 hoặc tạm tắt v2 sau khi xác nhận không còn consumer bắt buộc sử dụng.
4. Reload cấu hình theo quy trình quản trị, kiểm tra `/rules` và sample output.
5. Đánh dấu khoảng thời gian ảnh hưởng và tình trạng completeness trong incident report.
6. Nếu V1 cũng từng bị tắt, bật lại V1; chấp nhận rằng **giai đoạn nó không được đánh giá không tự được điền trở lại**.
7. Xác minh ít nhất một dashboard, một alert dependency và raw source, không chỉ tin vào HTTP reload success.

### 16.3. Rollback không tương đương xóa dữ liệu v2

Series đã được V2 ghi có thể còn trong TSDB cho tới khi retention xóa. Khi rollback consumer về V1, không cần và không nên cố xóa mẫu v2 bằng tay để “dọn sạch”. Các sample v2 là bằng chứng hữu ích cho postmortem và có thể giúp phân tích nguyên nhân.

**Đừng biến rollback thành một đợt thay đổi dữ liệu quy mô lớn hơn sự cố ban đầu.** Ưu tiên khôi phục consumers và sức khỏe rule evaluator, rồi giải quyết storage theo kế hoạch riêng.

## 17. Runbook khi recording rule sau thay đổi bị mất dữ liệu

| Triệu chứng | Giả thuyết chính | Kiểm tra/hướng xử lý |
| --- | --- | --- |
| V2 chỉ có dữ liệu từ hôm nay | Rule mới chỉ bắt đầu ghi hôm nay | Đúng kỳ vọng; không có prehistory tự động; giữ lịch sử V1 hoặc cân nhắc backfill |
| V2 không có sample nào | Rule chưa load, expr rỗng, query lỗi | `/rules`, `/api/v1/rules`, eval failures, raw expression |
| V1 mất dữ liệu mới sau cutover | Rule V1 bị tắt/đổi tên | Khôi phục V1 nếu còn consumer; kiểm tra staleness |
| V1/V2 cùng tồn tại nhưng diff lớn | Khác filters, label schema, timestamps, nguồn hoặc reset | So raw query ở cùng timestamp, contract và cohort |
| V2 ít series hơn expected clusters | Một số targets thiếu `cluster`, bị drop/discovery lỗi | Kiểm tra `up`, target labels, counts V2 và raw |
| V2 có series không mang `cluster` | Một số targets không có cluster label | Sửa metadata trước khi tin aggregation |
| Rule query nhanh nhưng panel 30d rỗng phần lớn | Recorded V2 còn quá trẻ | Dùng raw history, tiếp tục overlap hoặc backfill được kiểm soát |
| Rule evaluation thường xuyên lỗi | Expression invalid, metric types, nguồn/memory | Rule health, errors, PromQL API warnings, logs |
| Rule có missed iterations | Tải cao/expr tốn thời gian so với E | Kiểm tra duration, interval, cardinality, tối ưu query |
| Ratio alert không firing dù service lỗi | Input recorded metric bị absent, không phải 0 | Alert query riêng, `up`, expected inventory, empty vector |
| Query ratio đột nhiên gấp 100 | Đơn vị đổi fraction → percent, hoặc rate/s → rate/min | Xác minh contract và Grafana units |
| Query v2 sai lệch sau rollout một cluster | Tập nguồn thay đổi hoặc bucket schema/histogram mix | Target metadata, raw input, API annotations |
| Graph có đường “nhảy” ở cutover | Vẫn giữ cùng name nhưng đổi công thức/labels | Ghi ranh giới semantic và đánh giá việc version tên |
| Query hiển thị sample cũ như mới | Lookback và staleness chưa được hiểu đúng | Kiểm tra timestamp, `time()-timestamp(...)`, markers |
| Báo cáo 30d lấy trung bình các ratio 5m | Mất trọng số requests theo cửa sổ | Dùng numerator/denominator raw hoặc rollup counts hợp lệ |
| Reload trả success nhưng rule không như dự kiến | Nhầm mounted path, config version hoặc thiếu kiểm chứng | So `/rules` với file deploy và phiên bản, logs |
| Head series tăng mạnh | V2 giữ thêm labels/cardinality cao | So group-by, sample ingestion, head series, rollback nếu vượt budget |

### 17.1. Quy trình điều tra tám bước

1. **Xác định sự kiện thay đổi:** metric v1/v2, mốc deploy/reload, thay tên/labels/expr/interval và owner.
2. **Đọc rule runtime:** `/rules`, last evaluation, health, evaluation errors, phiên bản cấu hình được nạp.
3. **Đọc raw input:** Counter/histogram có samples, `up` và discovery/relabeling đúng không?
4. **Chạy `expr` trực tiếp:** nếu raw expression có dữ liệu nhưng recorded series không có, chú ý rule loading/evaluation; nếu raw expression rỗng, sửa input trước.
5. **Kiểm tra time range:** điểm đầu output metric, lịch sử cần bao lâu, retention raw/recorded, gaps do missed evaluation.
6. **So contract:** tên metric, labels, units, group-by, source và reset handling; v1/v2 có thực sự đo cùng quần thể không?
7. **Kiểm tra downstream:** dashboard/alert/query API, vector matching, no data, window dài và Alertmanager routing.
8. **Quyết định:** tiếp tục dual-run, giảm rollout, rollback consumer, hay mở quy trình backfill riêng được phê duyệt.

## 18. Câu hỏi và bài tập tự kiểm tra

1. Recording rule `record: service:http_requests:rate5m` ghi samples mới tại những thời điểm nào?
2. Vì sao bật rule lúc 10:00 không tạo output metric cho 09:00 dù raw Counter đã có từ 09:00?
3. Phân biệt scrape interval với rule group evaluation interval.
4. Nếu `interval=30s`, tại sao `rate(counter[5m])` không ghi ngược 5 phút lịch sử?
5. Điều gì xảy ra khi đổi metric name nhưng giữ nguyên `expr`?
6. Đổi `sum by(service)` thành `sum by(service,cluster)` mà giữ cùng `record` có ảnh hưởng gì đến identity?
7. Đổi công thức mà giữ nguyên output name/labels có nguy cơ gì với đồ thị lịch sử?
8. Vì sao `avg_over_time(new_recording_metric[7d])` có thể trả kết quả sau một giờ V2 hoạt động?
9. Nhìn ở đâu để phân biệt rule chưa load với rule đã load nhưng evaluation trả rỗng?
10. Phân biệt missing prehistory, missed evaluation, input absent và mismatch labels.
11. Vì sao một instant vector selector có lookback delta không đồng nghĩa dữ liệu đã được backfill?
12. Với V1 RPS theo service và V2 theo service+cluster, viết query gộp V2 về cùng scope V1.
13. Viết biểu thức tính hiệu số tuyệt đối giữa V1 và V2 sau khi gộp.
14. Vì sao so sánh hai rule groups đánh giá lệch timestamp có thể thấy sai số nhỏ?
15. Vì sao V1=V2 ở cấp service chưa đảm bảo mọi target đều được scrape?
16. Trong lab, vì sao V1 gần 30 RPS và hai series V2 lần lượt gần 10/20 RPS?
17. Khi V2 chạy 10 phút, `count_over_time(v2[1h])` có tạo đủ một giờ samples không?
18. Vì sao query `v2 or v1` có thể che lỗi thiếu một cluster ở V2?
19. Vì sao `rate(recorded_rate[1h])` không phải lượng requests tăng trong một giờ?
20. Một alert `old_metric < 0.1` sẽ làm gì khi `old_metric` hoàn toàn absent?
21. Những consumers nào ngoài Grafana cần đưa vào danh sách migration?
22. Khi nào việc chạy song song đủ một giờ vẫn chưa thể chuyển một cảnh báo baseline 7 ngày?
23. `promtool check rules` kiểm tra được gì, và **không** kiểm tra được gì?
24. `promtool test rules` có thể giúp kiểm thử Counter reset và output labels bằng cách nào?
25. Một migration đổi định nghĩa SLI từ 5xx-only sang 4xx+5xx có nên nối metric cùng tên mà không ghi chú không? Vì sao?
26. Kể ba biện pháp để đảm bảo rollback không làm mất thêm tín hiệu từ consumers.
27. Vì sao xóa V1 rule không đồng nghĩa xóa ngay những samples V1 đã ghi trong TSDB?
28. Có bắt buộc backfill mọi V2 recording metric không? Những phương án khác là gì?
29. V1 có 200 output series và V2 có 800 output series, cùng ghi mỗi 30s. Dual-run tạo khoảng bao nhiêu recorded samples/phút?
30. Lập một kế hoạch cutover V1→V2 theo sáu giai đoạn, có tiêu chí dừng và rollback.

**Đáp án định hướng:**

- (1) Mỗi lần rule evaluation thành công và expr có result. (2) Rules không tự backfill. (3) Scrape tạo raw samples, evaluation tạo recorded samples.
- (4) `[5m]` là input history của một lần tính, không phải lịch tạo output quá khứ. (5) Series/metric mới không có prehistory.
- (6) Series identity thay đổi do labels. (7) Cùng identity nhưng có ranh giới semantics dễ bị che. (8) Hàm dùng các samples có mặt, không bắt buộc đủ bảy ngày.
- (9) UI/API rules, health, logs, raw expr. (10) Xem time range, last evaluation, raw source, labels/filters.
- (11) Lookback chỉ chọn sample đã tồn tại, staleness còn có thể chặn việc chọn. (12) `sum by(service,environment)(service_cluster:http_requests:rate5m)`.
- (13) `abs(sum by(service,environment)(v2) - on(service,environment) v1)` với tên metric thực. (14) Counter rates thay đổi theo thời gian.
- (15) Cả hai có thể cùng thiếu một target. (16) East 50/5=10, west 100/5=20, tổng 30. (17) Không.
- (18) V2 partial vẫn có phần tử, `or` ưu tiên nó. (19) Rate đã là RPS, rate lần nữa tính biến đổi RPS theo thời gian.
- (20) Không firing vì không có phần tử để so sánh. (21) Alerting rules, downstream recordings, API, báo cáo SLO, autoscaling và tài liệu.
- (22) V2 thiếu bảy ngày samples, trừ khi có backfill hợp lệ hoặc thay nguồn query. (23) Syntax và rules hợp lệ, không chứng minh production data/coverage.
- (24) Synthetic input series và expected output samples/labels, thêm fixture reset. (25) Không, thay tập events/contract.
- (26) Giữ V1 hoạt động, lưu cấu hình consumer cũ, canary và kiểm tra trước/sau. (27) Series cũ vẫn tồn tại theo TSDB retention.
- (28) Không; có thể chờ V2 đủ dữ liệu, dùng raw history, giữ V1 hoặc ghi ranh giới SLO. (29) `(200+800)×2=2.000` samples/phút lý thuyết.
- (30) Inventory/contract → syntax/unit test → dual-run → canary → cutover phân nhóm → stabilization/deprecation, với acceptance và rollback gates.

## 19. Checklist rollout có thể sử dụng thực tế

### 19.1. Trước khi thay rule

- [ ] Ghi rõ lý do thay đổi: rename, performance, thêm labels, sửa ngữ nghĩa hay đổi source.
- [ ] Lưu bản `record`/`expr`, labels, group interval và query result trước thay đổi.
- [ ] Xác định mọi consumers: dashboard, alert, recording dependencies, API, báo cáo và SLO.
- [ ] Với mỗi consumer, ghi **cửa sổ lịch sử tối thiểu** và tiêu chí chuyển.
- [ ] Tách metric V2 với V1 nếu thay contract; không ghi đè semantic history âm thầm.
- [ ] Kiểm tra metadata `service/environment/cluster` của mọi targets, tránh thiếu cohort.
- [ ] Dự tính cardinality và rule evaluation CPU/TSDB budget trong dual-run.
- [ ] Xem retention của raw/recorded samples có đáp ứng báo cáo dài hạn không.

### 19.2. Khi dual-run/canary

- [ ] `promtool check rules` và unit tests qua `promtool test rules` theo version sử dụng.
- [ ] Đã kiểm tra file thực sự được load qua Prometheus `/rules`/API, không chỉ báo reload success.
- [ ] V1 vẫn ghi samples mới, V2 bắt đầu ghi samples mới, không có duplicate names/labels.
- [ ] So sánh V1 với V2 sau khi aggregate về đúng scope, ở nhiều mốc và traffic profiles.
- [ ] Kiểm tra riêng coverage từng service/cluster và `up`/expected inventory.
- [ ] Rule group evaluation failures, missed iterations và duration đều trong giới hạn.
- [ ] Dashboard và alerts canary không tạo thông báo trùng tới on-call.
- [ ] Không dùng `or` fallback tùy tiện để che V2 bị partial.
- [ ] Đã tính cửa sổ đánh giá để consumers dài hạn không vô tình thiếu lịch sử.

### 19.3. Khi cutover/rollback

- [ ] Có lịch chuyển theo nhóm, owner, timestamp và cấu hình rollback cho từng consumer.
- [ ] Không chuyển alerts/SLI dài hạn trước khi V2 đủ lịch sử hoặc có phương án thay thế.
- [ ] Alerting labels/routing/`for` được test, không coi vector rỗng là “healthy”.
- [ ] Có data-presence alert và kiểm tra source metrics độc lập.
- [ ] Dashboard đánh dấu mốc đổi rule/công thức nếu ngữ nghĩa thay đổi.
- [ ] V1 chưa tắt cho tới khi consumers V1 thực sự ngừng sử dụng và rollback window kết thúc.
- [ ] Nếu cần backfill, đã có thiết kế riêng, test trên storage tách biệt, chống trùng samples và phê duyệt.
- [ ] Sau rollback không xóa trực tiếp TSDB blocks; xác minh các consumer cũ đã phục hồi.
- [ ] Đã cập nhật runbooks, migration notes, SLO definitions và thời điểm deprecation.

## 20. Nguồn tham khảo và kết luận

Nguồn chính thức để đối chiếu cú pháp và hành vi theo phiên bản Prometheus đang chạy:

- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — khai báo `record`, `expr`, `labels` và rule groups.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `rule_files`, `evaluation_interval` và tải cấu hình.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules` và các test fixtures.
- [Prometheus — promtool command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `check rules`, `test rules` và thao tác công cụ hợp lệ.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, lookback, staleness và metric identity.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `count_over_time` và reset semantics.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — aggregation, `or` và vector matching.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/rules`, `query_range`, error/warnings.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — TSDB, retention và quản lý dữ liệu lịch sử.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — dashboards, query steps và Query Inspector.

**Kết luận:** Khi đổi recording rules, hãy phân biệt **lịch sử raw metric có sẵn** với **samples ghi từ recording rule**. Việc thêm, đổi tên hoặc reload rule **không tự hồi điền quá khứ**; việc dừng rule cũng không tạo các mẫu bị bỏ qua. Thay đổi metric name, labels hoặc semantics là **thay đổi hợp đồng dữ liệu** với dashboard, alerts và các quy tắc phụ thuộc. Cách làm đáng tin cậy là **giữ V1, tạo V2 độc lập, dual-run, so sánh cùng scope, kiểm thử canary, chuyển consumers theo lịch sử cần thiết, rồi mới ngừng V1**, cùng một đường rollback rõ ràng. Nếu bắt buộc backfill, đó là một dự án dữ liệu riêng cần kiểm soát an toàn TSDB, chứ không phải hiệu ứng phụ của một lần reload.
