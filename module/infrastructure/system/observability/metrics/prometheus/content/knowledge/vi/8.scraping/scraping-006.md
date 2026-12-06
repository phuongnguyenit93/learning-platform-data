# Dấu thời gian từ đích thu thập và lựa chọn honor_timestamps trong Prometheus

## 1. Tại sao timestamp cần được thiết kế đúng?

Prometheus định kỳ truy cập endpoint metrics theo cơ chế **pull**. Mỗi điểm dữ liệu lưu vào TSDB cần có ba thành phần quan trọng: tên metric, bộ nhãn và **timestamp**. Khi vẽ biểu đồ Grafana, tính `rate()` bằng PromQL hoặc đánh giá alerting rules, timestamp quyết định điểm dữ liệu nằm ở đâu trên trục thời gian.

Hầu hết exporter chỉ xuất tên metric, nhãn và giá trị; Prometheus tự gắn timestamp khi scrape. Một số exporter hoặc hệ thống trung gian lại **cung cấp timestamp tường minh** ngay trong payload metrics. Khi đó, tùy chọn `honor_timestamps` quyết định Prometheus **giữ dấu thời gian phía target** hay **ghi nhận dấu thời gian của lần scrape**.

Chọn sai có thể gây những hiện tượng khó hiểu:

- Trang Targets hiển thị `UP` nhưng PromQL không có giá trị mới.
- Biểu đồ “đứng yên”, có khoảng trống hoặc hiển thị dữ liệu ở thời điểm quá khứ.
- Counter bị lỗi mẫu trùng timestamp, sai thứ tự thời gian, hoặc không tính được `rate()` như dự kiến.
- Alert dùng dữ liệu cũ làm bằng chứng cho trạng thái hiện tại, trong khi `up=1` vẫn báo target scrape thành công.
- Một thay đổi cấu hình làm lịch sử và ngữ nghĩa dữ liệu không còn nhất quán.

Bài học trong chương **Thu thập** thuộc module vận hành Prometheus. Nội dung kết nối timestamp với scrape, thiết kế exporter, TSDB, truy vấn PromQL, recording/alerting rules, Grafana, và chẩn đoán các lỗi liên quan đến time series.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **scrape time**, **sample timestamp**, **thời điểm sự kiện** và **thời điểm đánh giá PromQL**.
2. Hiểu cú pháp và đơn vị timestamp tường minh trong định dạng text exposition của Prometheus.
3. Giải thích tác dụng, giá trị mặc định và phạm vi của `honor_timestamps`.
4. Dự đoán ảnh hưởng của hai lựa chọn `true`/`false` lên dữ liệu TSDB.
5. Nhận diện dữ liệu quá cũ, timestamp lệch đồng hồ, lỗi out-of-order, duplicate timestamp và staleness.
6. Viết cấu hình và PromQL để kiểm tra tình trạng timestamp.
7. Lựa chọn cách biểu diễn tuổi của sự kiện hoặc kết quả batch mà vẫn giữ ý nghĩa dữ liệu.

## 2. Bốn thời điểm thường bị nhầm lẫn

| Khái niệm | Nguồn tạo | Ví dụ | Tác động |
| --- | --- | --- | --- |
| **Scrape time** | Prometheus thực hiện một lần thu thập | `09:00:00` | Thời điểm dùng cho mẫu khi target không khai báo timestamp, hoặc khi không tôn trọng timestamp target |
| **Sample timestamp** | Thời điểm gắn với mẫu lưu vào TSDB | `08:59:40` hoặc `09:00:00` | Vị trí thực của mẫu trên trục thời gian |
| **Event time** | Thời điểm một sự kiện nghiệp vụ xảy ra | `08:58:12` | Có thể được mã hóa trong **giá trị của một gauge** thay vì timestamp của mẫu |
| **Evaluation time** | Thời điểm PromQL/rule được tính | `09:00:15` | Xác định cửa sổ truy vấn và cách lựa chọn mẫu sẵn có |

Các thời điểm trên có thể trùng nhau nhưng không bắt buộc.

Ví dụ: lúc `09:00:00` Prometheus scrape một exporter. Exporter đang báo trạng thái của job batch hoàn thành lúc `08:58:12`. Ta có ít nhất hai cách biểu diễn khác nhau:

**Cách A — Metric có giá trị là timestamp sự kiện, nhưng sample có timestamp của scrape:**

```text
# TYPE batch_last_success_timestamp_seconds gauge
batch_last_success_timestamp_seconds 1796518692
```

Số `1796518692` ở đây chỉ **minh họa cho giá trị Unix seconds** mà exporter tính từ thời điểm thành công; nó không phải một timestamp đính kèm phía sau mẫu. Prometheus có thể gắn sample timestamp theo thời điểm scrape. Để tính tuổi sự kiện, dùng:

```promql
time() - batch_last_success_timestamp_seconds
```

**Cách B — Chính sample được exporter gắn timestamp tường minh:**

```text
# TYPE batch_last_success gauge
batch_last_success 1 1796518692000
```

Số cuối dòng được hiểu là timestamp của **mẫu**, không phải giá trị đo. Với `honor_timestamps: true`, mẫu có thể được ghi vào TSDB tại timestamp đó; giá trị `1` sẽ nằm ở thời điểm quá khứ đã chỉ định.

Đối với nhiều use case như “job batch hoàn thành lần gần nhất khi nào?”, **cách A thường dễ giám sát hơn**. Prometheus vẫn scrape trạng thái hiện tại và có thể cảnh báo tuổi sự kiện trực tiếp, trong khi dữ liệu không mất khỏi instant query chỉ vì sample mang timestamp cũ.

## 3. Timestamp trong định dạng metrics text

Trong định dạng Prometheus text exposition truyền thống, mỗi mẫu có dạng tổng quát:

```text
metric_name{label_name="label_value"} value [timestamp]
```

Trong đó:

- `metric_name` là tên metric hợp lệ.
- Phần nhãn `{...}` có thể không xuất hiện.
- `value` là giá trị float của mẫu.
- `[timestamp]` là trường **tùy chọn** ở cuối, biểu diễn Unix timestamp bằng **mili giây** cho định dạng text exposition truyền thống (Prometheus text 0.0.4).

Ví dụ hai mẫu text:

```text
# HELP queue_depth Number of queued items
# TYPE queue_depth gauge
queue_depth{queue="payments"} 12
queue_depth{queue="refunds"} 7 1796518800000
```

Mẫu đầu không có timestamp tường minh. Mẫu thứ hai có timestamp cuối dòng là `1796518800000` (milliseconds since Unix epoch).

**Cần phân biệt định dạng:** các giao thức và phiên bản exposition khác, đặc biệt OpenMetrics, có thể quy định cú pháp/đơn vị timestamp khác. Không tự ghép Unix seconds vào trường timestamp của text format rồi hy vọng Prometheus hiểu thành mili giây. Khi tự xây exporter, hãy dùng thư viện instrumentation và encoder tương thích thay vì tự tạo payload text nếu có thể.

### 3.1. Unix seconds và Unix milliseconds khác nhau một nghìn lần

```text
Unix seconds       : 1796518800
Unix milliseconds  : 1796518800000
```

Một số thư viện ngôn ngữ trả `time.time()` theo giây, một số API trả milliseconds. Nếu đơn vị sai, mẫu có thể nằm rất xa thời điểm hiện tại. Hệ thống sẽ có dấu hiệu dữ liệu quá cũ, ở tương lai hoặc bị từ chối khi ingest.

### 3.2. Timestamp của sample không phải nhãn

Ví dụ **không nên dùng**:

```text
queue_depth{queue="payments",timestamp="1796518800000"} 12
```

Trong trường hợp trên, `timestamp` chỉ là một **nhãn string**. Nếu mỗi lần scrape nó đổi giá trị, Prometheus tạo thêm labelset và có nguy cơ tăng cardinality/series churn. Nó không thay thế trường timestamp thực của mẫu trong TSDB.

Để lưu “thời điểm tác vụ thành công gần nhất”, nên dùng một **gauge có giá trị là Unix seconds**, tên gợi ý `*_timestamp_seconds`, và để Prometheus gắn timestamp của scrape bình thường.

## 4. Mặc định Prometheus làm gì nếu target không có timestamp?

Với phần lớn exporter ứng dụng, payload có dạng:

```text
# TYPE http_requests_total counter
http_requests_total{method="GET",status="200"} 5284
```

Không có trường timestamp phía sau giá trị. Prometheus chọn timestamp cho mẫu dựa vào thời điểm scrape. Tùy thời điểm hoàn tất và cách nội bộ xử lý scrape, không nên giả định nó trùng chính xác thời gian bạn chạy lệnh `curl` bên ngoài.

Luồng cơ bản:

```mermaid
flowchart TD
    A["Prometheus bắt đầu scrape target"] --> B["HTTP GET /metrics"]
    B --> C{"Mẫu có timestamp tường minh?"}
    C -->|"Không"| D["Dùng timestamp scrape"]
    C -->|"Có"| E{"honor_timestamps?"}
    E -->|"true"| F["Giữ timestamp từ target"]
    E -->|"false"| D
    D --> G["Kiểm tra, ingest TSDB"]
    F --> G
    G --> H["PromQL, Rules, Grafana"]
```

Khi exporter không xuất timestamp tường minh, `honor_timestamps: true` và `false` thường cho cùng kết quả về **nguồn timestamp**: Prometheus tự gắn timestamp cho mẫu.

Vì vậy, phần lớn ứng dụng web và hệ thống exporter phổ biến không cần đặt `honor_timestamps` riêng. Việc hiểu trường hợp có timestamp tường minh hữu ích hơn là cấu hình tùy chọn này trên tất cả các job theo thói quen.

## 5. honor_timestamps: true và false khác nhau ở đâu?

`honor_timestamps` là một tùy chọn ở **scrape config của job**. Giá trị mặc định của Prometheus là **`true`**.

| Tình huống | `honor_timestamps: true` | `honor_timestamps: false` |
| --- | --- | --- |
| Target **không** gắn timestamp tường minh | Dùng timestamp của scrape | Dùng timestamp của scrape |
| Target có timestamp tường minh hợp lệ | **Giữ** timestamp target cung cấp | **Bỏ qua** timestamp target, dùng timestamp scrape |
| Target lặp lại cùng timestamp nhiều lần | Không tự tạo thời điểm mới chỉ vì scrape lại | Mỗi lần scrape được ghi nhận bằng timestamp scrape mới |
| Exporter có timestamp lệch đồng hồ | Có thể lưu quá khứ/tương lai, bị từ chối hoặc khó query tùy mức lệch | Đưa mẫu vào thời điểm scrape, nhưng có thể che sự sai lệch event time |
| Dữ liệu cố tình báo trạng thái ở thời điểm cũ | Giữ ý nghĩa timestamp gốc nếu được chấp nhận vào TSDB | Diễn giải giá trị cũ như được đo ở thời điểm scrape hiện tại |

Đoạn cấu hình minh họa giữ mặc định:

```yaml
scrape_configs:
  - job_name: checkout-api
    honor_timestamps: true
    scrape_interval: 15s
    static_configs:
      - targets: ["checkout.internal:8080"]
```

Nếu muốn bỏ qua timestamp target:

```yaml
scrape_configs:
  - job_name: checkout-api
    honor_timestamps: false
    scrape_interval: 15s
    static_configs:
      - targets: ["checkout.internal:8080"]
```

Khi có nhiều job, mỗi job có thể đưa ra lựa chọn riêng; không cần tắt `honor_timestamps` trên toàn bộ Prometheus chỉ vì một exporter có vấn đề.

### 5.1. Ví dụ dòng thời gian

Giả sử exporter xuất:

```text
payment_batch_size 42 1796518780000
```

Trong khi Prometheus scrape target lúc mốc thời gian tương ứng `1796518800000` (sau 20 giây).

- Với `honor_timestamps: true`, TSDB nhận mẫu theo timestamp **`1796518780000`** nếu mẫu hợp lệ với những kiểm tra ingest hiện hành.
- Với `honor_timestamps: false`, TSDB ghi mẫu theo timestamp của lần scrape, trong minh họa là **`1796518800000`**.
- Giá trị của metric vẫn là `42`. Tùy chọn thay đổi **thời điểm ghi nhận mẫu**, không đổi `value` hay tự đổi bộ nhãn.

Cần nhớ Prometheus có thể áp dụng kiểm tra tính hợp lệ của timestamp khi ghi. `honor_timestamps: true` không đảm bảo mọi timestamp bất kỳ đều được lưu thành công.

### 5.2. Không nhầm với honor_labels

`honor_timestamps` và `honor_labels` xử lý hai vấn đề khác nhau:

| Tùy chọn | Điều khiển | Ví dụ |
| --- | --- | --- |
| `honor_timestamps` | Giữ hay bỏ timestamp tường minh trong mẫu target | Mẫu có timestamp cũ 20 giây |
| `honor_labels` | Cách giải quyết xung đột nhãn exporter với nhãn target | Exporter tự phát ra `job`/`instance` |

Bật `honor_labels: true` **không** có nghĩa timestamp exporter được ưu tiên. Tương tự, bật `honor_timestamps: false` không đổi cách giải quyết nhãn `job` hay `instance`.

## 6. Khi nào nên giữ timestamp từ exporter?

Giữ timestamp tường minh có thể hợp lý khi **thời điểm lấy mẫu thực sự khác đáng kể thời điểm Prometheus đến thu thập**, và việc bảo toàn thời điểm đó là một yêu cầu dữ liệu.

Ví dụ:

- Thiết bị đo tạo phép đo định kỳ tại thời điểm chính xác, một gateway gửi trễ dữ liệu đến exporter.
- Một nguồn ngoại vi thu thập theo đợt và cung cấp giá trị cùng timestamp đo gốc.
- Một quy trình chuyển đổi có cơ chế timestamp được định nghĩa rõ, được kiểm soát độ trễ và đảm bảo thứ tự.

Trong các trường hợp này, người vận hành phải trả lời trước:

1. Timestamp target có đúng **đơn vị và múi giờ quy đổi** không?
2. Đồng hồ nguồn có được đồng bộ không?
3. Mẫu có được gửi theo thứ tự không giảm theo thời gian cho từng series không?
4. Độ trễ có lớn hơn cửa sổ **lookback** của instant queries không?
5. Cơ chế xử lý dữ liệu đến trễ có phù hợp khả năng ingest và chính sách TSDB hiện hành không?
6. Khi nguồn ngừng cập nhật nhưng exporter vẫn trả cùng dữ liệu, dashboard và alert phải hiểu điều đó thế nào?

Nên có thử nghiệm về trễ, trùng, mất mạng và thay đổi đồng hồ trước khi chọn timestamp target như một phần của thiết kế monitoring chính thức.

### 6.1. Dữ liệu batch có thời điểm sự kiện cũ: chọn metric nào?

Với nhu cầu “lần cuối batch xử lý thành công khi nào?”, mẫu sau thường đơn giản và dễ theo dõi hơn:

```text
# TYPE batch_last_success_timestamp_seconds gauge
batch_last_success_timestamp_seconds 1796518692
```

Prometheus lưu **giá trị** `1796518692` như số giây Unix trong metric gauge, nhưng sample timestamp gắn theo lần scrape. Alert kiểm tra tuổi:

```promql
time() - batch_last_success_timestamp_seconds > 600
```

Điều này tách hai ý nghĩa:

- Exporter vẫn **đang hoạt động và có thể scrape**.
- Sự kiện **thành công gần nhất đã quá 10 phút**.

Nếu viết luôn timestamp cũ của event ở cuối mẫu, rất có thể instant query không còn thấy mẫu sau khi nó nằm ngoài lookback; alert tuổi sự kiện có thể không hoạt động như mong đợi.

### 6.2. Vì sao exporter thông thường nên tránh timestamp tường minh?

Hầu hết bộ đếm request, histogram latency, gauge RAM/CPU và trạng thái kết nối nên được scrape như **ảnh chụp trạng thái hiện tại**. Nhúng timestamp thủ công vào mỗi sample tạo thêm công việc đồng bộ thời gian và lỗi ingestion mà ít đem lại giá trị vận hành.

Các thư viện client Prometheus phổ biến thường tự xuất metrics theo định dạng phù hợp và để Prometheus gắn timestamp scrape. Nên tận dụng cách làm này thay vì tự tạo Unix timestamp cho mọi metric.

## 7. Khi nào cân nhắc honor_timestamps: false?

`honor_timestamps: false` là một lựa chọn có chủ đích khi Prometheus cần coi dữ liệu là **trạng thái quan sát được tại lần scrape**, bất kể timestamp mà target khai báo. Chẳng hạn:

- Một exporter cũ không thể sửa ngay, luôn gắn timestamp sai định dạng hoặc lệch đồng hồ.
- Một endpoint được thiết kế như snapshot trạng thái hiện tại, nhưng lại xuất timestamp không cần thiết và liên tục lặp.
- Cần cô lập một job có timestamp bất thường trong khi đang điều tra nguyên nhân gốc.

Tuy vậy, đây **không phải cách sửa đúng cho mọi nguồn**. Nếu một phép đo thực sự được lấy lúc `08:00` nhưng đến `09:00` mới được cung cấp, ghi nó vào `09:00` làm biểu đồ trông như dữ liệu mới đo lúc đó. Điều này có thể gây hiểu nhầm mức độ cập nhật, làm sai thời điểm thay đổi và ảnh hưởng truy vấn tốc độ.

**Nguyên tắc lựa chọn:** trước tiên sửa hoặc làm rõ ý nghĩa timestamp tại exporter. Chỉ đổi `honor_timestamps` khi đã xác định nguồn dữ liệu và mong muốn của người sử dụng.

## 8. Scrape thành công không đồng nghĩa sample timestamp đang mới

Metric `up` là chỉ báo scrape do Prometheus tạo:

```promql
up{job="checkout-api"}
```

- `1`: lần scrape gần nhất của target thành công.
- `0`: lần scrape gần nhất thất bại.
- Không có series `up` hiện hành: có thể target bị loại khỏi discovery, chưa xuất hiện hoặc query không khớp.

Trong tình huống exporter trả HTTP thành công nhưng liên tục xuất **cùng các mẫu có timestamp cũ**, `up` vẫn có thể bằng `1`. Điều đó chỉ chứng minh đường scrape hoạt động; **nó không xác nhận dữ liệu metric nghiệp vụ mới nhất**.

Ví dụ:

```text
# Mỗi 15 giây exporter trả lại cùng một dòng:
queue_backlog 25 1796518800000
```

Với `honor_timestamps: true`, lần scrape mới không tự thay đổi timestamp `1796518800000`. Instant query về sau có thể không thấy giá trị này nếu nó đã nằm ngoài lookback. Với `honor_timestamps: false`, Prometheus có thể ghi các mẫu mới ở thời điểm scrape, làm giá trị backlog `25` tiếp tục có vẻ mới — dù exporter thực tế chưa cập nhật giá trị.

Do đó, nếu metric phải biểu diễn **độ mới của phép đo**, nên bổ sung tín hiệu kiểm soát thời điểm cập nhật (chẳng hạn một gauge `last_update_timestamp_seconds`) và kiểm tra riêng.

## 9. Lookback, staleness và metric mang explicit timestamp

Trong một instant-vector query, Prometheus tìm mẫu gần nhất theo timestamp trước hoặc tại thời điểm truy vấn, trong một **lookback window**. Mặc định thường là khoảng **5 phút**, nhưng có thể được thay đổi theo cấu hình hoặc ngữ cảnh truy vấn.

Nếu lần scrape hiện tại trả về một sample gắn timestamp cách đây 20 phút, instant query ở thời điểm hiện tại **không mặc nhiên hiển thị mẫu ấy** chỉ vì HTTP scrape vừa thành công. Với `honor_timestamps: true`, mẫu vẫn gắn mốc 20 phút trước, nên nó có thể nằm ngoài lookback.

### 9.1. Staleness marker không phải giá trị 0

Prometheus có cơ chế đánh dấu series không còn hiện hành (*staleness*). Các marker này không phải `0` và thông thường không hiển thị như sample số trong PromQL.

Cần phân biệt:

| Tình huống | Kết quả có thể thấy | Diễn giải |
| --- | --- | --- |
| Target còn active, scrape thành công, exporter phát mẫu không có timestamp | Mẫu mới ở mốc scrape | Trạng thái hiện tại được lấy mẫu |
| Target còn active, scrape thành công, exporter phát explicit timestamp cũ | Có thể thiếu mẫu trong instant query | Dữ liệu có thời gian quá cũ so với lookback |
| Target còn active nhưng scrape lỗi | `up=0`; series exporter có thể bị đánh dấu stale | Lỗi đường thu thập, khác với một phép đo cũ |
| Target không còn active sau discovery | Series mục tiêu có thể stale và biến mất | Không tự sinh `up=0` cho target đã bị loại |
| Exporter lặp giá trị nhưng timestamp mới theo scrape | Biểu đồ vẫn có điểm đều | Không chứng minh nguồn nghiệp vụ đang cập nhật |

### 9.2. Tùy chọn track_timestamps_staleness

Một số phiên bản Prometheus hỗ trợ `track_timestamps_staleness` trong `scrape_config`, với mục đích theo dõi staleness của các series có explicit timestamps khi chúng ngừng được target xuất ra. Trong các cấu hình hỗ trợ, giá trị mặc định thường là `false`.

Ví dụ minh họa khi môi trường đã xác minh phiên bản hỗ trợ:

```yaml
scrape_configs:
  - job_name: delayed-measurements
    honor_timestamps: true
    track_timestamps_staleness: true
    static_configs:
      - targets: ["gateway.internal:9200"]
```

**Không đánh đồng hai tùy chọn:**

- `honor_timestamps` quyết định timestamp nào được sử dụng cho mẫu mà target có xuất.
- `track_timestamps_staleness` liên quan đến việc đánh dấu staleness cho các series mang timestamp tường minh khi chúng biến mất khỏi phản hồi.

Trước khi áp dụng, kiểm tra tài liệu cấu hình **đúng phiên bản Prometheus đang chạy** và kết quả `promtool check config`. Hành vi staleness và việc xử lý timestamp có thể có chi tiết phụ thuộc phiên bản; không nên đoán rằng tùy chọn này chữa được mọi lỗi dữ liệu đến trễ.

### 9.3. Đừng dùng up để đo tuổi phép đo nghiệp vụ

Nếu yêu cầu là “tác vụ batch phải có kết quả mới trong vòng 10 phút”, hãy sử dụng một metric biểu diễn thời điểm thành công gần nhất:

```promql
time() - batch_last_success_timestamp_seconds > 600
```

Và tách cảnh báo khả năng scrape:

```promql
up{job="batch-exporter"} == 0
```

Khi một metric timestamp value biến mất, biểu thức đầu tiên cũng có thể không trả series; nếu muốn phát hiện cả **dữ liệu không còn tồn tại**, cần một điều kiện thiếu dữ liệu riêng (như `absent()` theo phạm vi mong đợi) cùng quy tắc inventory/target rõ ràng.

## 10. Timestamp cũ, trùng, không theo thứ tự: vì sao TSDB từ chối mẫu?

Đối với mỗi series, Prometheus TSDB có những quy tắc về tính hợp lệ của timestamp và thứ tự sample. Có thể gặp các tình huống:

1. **Out-of-order sample:** một sample đến sau nhưng có timestamp nhỏ hơn mẫu đã lưu cho cùng series, nằm ngoài khả năng/chính sách chấp nhận dữ liệu ngoài thứ tự của hệ thống.
2. **Duplicate sample for timestamp:** có hai mẫu cho cùng series tại cùng timestamp nhưng mang giá trị khác nhau.
3. **Out-of-bounds/too-old sample:** timestamp nằm ngoài khoảng được TSDB chấp nhận, ví dụ quá cũ so với retention hoặc cửa sổ ingest hiện hành.
4. **Sample quá xa tương lai:** timestamp không phù hợp thời gian hiện tại và giới hạn của hệ thống.
5. **Timestamp không hợp lệ/đơn vị sai:** exporter dùng Unix seconds ở vị trí cần milliseconds, hoặc dữ liệu định dạng sai.

Ví dụ một exporter gửi cho cùng series:

```text
temperature_celsius{sensor="a"} 25 1796518800000
temperature_celsius{sensor="a"} 28 1796518740000
```

Nếu hai mẫu này được đưa vào TSDB theo thứ tự như trên và TSDB không được cấu hình chấp nhận mẫu ngoài thứ tự, mẫu thứ hai có timestamp sớm hơn mẫu thứ nhất có thể bị từ chối.

**Một lưu ý quan trọng:** hành vi ingest khi xảy ra lỗi, khả năng ghi dữ liệu ngoài thứ tự và các metric/log liên quan phụ thuộc phiên bản Prometheus, cấu hình TSDB và đường dữ liệu cụ thể. Cần xem log, self-metrics và kết quả truy vấn thay vì suy ra chắc chắn toàn bộ scrape bị từ chối hay mọi sample đều bị mất.

### 10.1. Timestamp trùng không phải lúc nào cũng là lỗi

Nếu hai lần scrape trả **cùng timestamp và cùng giá trị**, Prometheus có thể coi là dữ liệu lặp lại có cùng thời điểm thay vì tạo điểm mới. Nhưng nếu timestamp trùng mà giá trị khác nhau, dữ liệu có thể bị từ chối vì không thể có hai giá trị khác nhau cho một series tại cùng một thời điểm.

Không nên sửa hiện tượng này bằng cách gắn request ID làm nhãn metric: cách đó chỉ né xung đột bằng **high cardinality**, làm sai thiết kế metrics.

### 10.2. Đồng hồ không đồng bộ

Một exporter có thể lấy timestamp từ host bị lệch đồng hồ, gateway hoặc nguồn dữ liệu khác. Nếu host chậm 8 phút so với Prometheus, một gauge có explicit timestamp có thể không xuất hiện trong instant query hiện tại. Nếu host chạy nhanh, TSDB có thể nhận sample ở tương lai hoặc áp dụng giới hạn tương ứng, gây hành vi khó giải thích.

Cần kiểm tra đồng bộ thời gian của máy nguồn (ví dụ NTP), thời gian UTC, đơn vị timestamp và chênh lệch giữa thời điểm thu thập thực với scrape. Dùng `honor_timestamps: false` có thể giảm triệu chứng ingest nhưng làm mất ý nghĩa thời điểm đo gốc.

## 11. PromQL kiểm tra timestamp và tuổi dữ liệu

### 11.1. Xem timestamp thực của sample

PromQL có hàm:

```promql
timestamp(queue_backlog{job="queue-exporter"})
```

Hàm `timestamp()` trả về timestamp của **mẫu được chọn**, đơn vị **giây** kể từ Unix epoch. Đây không phải tên nhãn `timestamp` và cũng không phải giá trị của gauge.

Ví dụ kiểm tra tuổi của mẫu:

```promql
time() - timestamp(queue_backlog{job="queue-exporter"})
```

- `time()` trả thời điểm đánh giá PromQL, đơn vị Unix seconds.
- `timestamp(...)` trả sample timestamp đã lưu cho instant vector.
- Hiệu số cho biết độ tuổi của sample tại thời điểm truy vấn.

Khi `honor_timestamps: true` và exporter gửi sample cũ 2 phút, kết quả có thể gần `120` giây. Khi `honor_timestamps: false` và scrape gần đây, kết quả có thể gần thời gian trôi qua từ lần scrape mới nhất.

**Giới hạn:** nếu sample quá cũ nên instant vector không còn xuất hiện trong lookback, biểu thức trên cũng không trả về series. Vì vậy nó không tự phát hiện mọi trường hợp “mất dữ liệu quá lâu”.

### 11.2. Phân biệt tuổi sample với tuổi sự kiện

Xem hai biểu thức:

```promql
time() - timestamp(batch_last_success_timestamp_seconds)
```

```promql
time() - batch_last_success_timestamp_seconds
```

Chúng **khác nhau hoàn toàn**.

Biểu thức đầu đo số giây kể từ timestamp **của mẫu được scrape/ingest**. Biểu thức sau đo số giây từ **thời điểm sự kiện được lưu trong giá trị gauge**. Ví dụ exporter vẫn scrape tốt nhưng batch không chạy suốt một giờ:

- `time() - timestamp(batch_last_success_timestamp_seconds)` có thể chỉ khoảng 10 giây.
- `time() - batch_last_success_timestamp_seconds` có thể gần 3600 giây.

Trong giám sát tác vụ định kỳ, biểu thức thứ hai mới trả lời câu hỏi “batch đã ngừng hoàn thành bao lâu?”.

### 11.3. Range queries và rate()

Ví dụ:

```promql
rate(http_requests_total{job="checkout-api"}[5m])
```

`rate()` dùng các sample có timestamp nằm trong cửa sổ 5 phút, không dựa vào thời điểm scrape của HTTP request nếu target đã gắn timestamp tường minh khác. Nếu samples cũ, trùng nhau hoặc thiếu sau ingest, phép tính có thể không đủ mẫu, không có kết quả hoặc kém ổn định.

Với counter HTTP, giải pháp phổ biến là để Prometheus tự gắn timestamp scrape, không cố xuất timestamp riêng cho từng phép tăng counter.

Với histogram classic:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="checkout-api"}[5m])
  )
)
```

Các bucket cũng chịu ảnh hưởng bởi timestamp của mẫu. Gắn timestamp cũ khiến các histogram samples có thể rơi ngoài cửa sổ `[5m]`, dù target scrape endpoint thành công.

### 11.4. Kiểm tra thiếu series

Để kiểm tra không có bất kỳ mẫu `queue_backlog` nào trong khoảng 10 phút:

```promql
absent_over_time(queue_backlog{job="queue-exporter"}[10m])
```

Biểu thức này hữu ích để phát hiện thiếu mẫu trong một khoảng, nhưng phải chọn matcher đúng và hiểu rằng nó chỉ báo **không có chuỗi khớp** trong khoảng đó. Nếu job còn nhiều queue nhưng thiếu riêng một queue kỳ vọng, cần danh sách queue/định danh kỳ vọng để kiểm tra chính xác.

## 12. Bài lab: scrape cùng endpoint với honor_timestamps khác nhau

Ta sẽ tạo một exporter thử nghiệm rất nhỏ, cố tình xuất **timestamp cố định**. Hai job Prometheus scrape cùng endpoint: một job giữ timestamp, job còn lại bỏ timestamp.

Đây là bài tập **chỉ dành cho môi trường local**. Nó dùng Python standard library để tạo endpoint HTTP, không cần thư viện bên ngoài; không chạy thử nghiệm này trên Prometheus production.

### 12.1. Tạo exporter có timestamp giữ nguyên

Lưu ví dụ dưới đây thành `fixed_timestamp_exporter.py` trong thư mục lab cục bộ:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import time

# Cố tình cố định tại thời điểm tiến trình bắt đầu.
FIXED_TIMESTAMP_MS = int(time.time() * 1000)

class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return

        body = (
            "# HELP lab_measurement A gauge with explicit fixed timestamp\n"
            "# TYPE lab_measurement gauge\n"
            f"lab_measurement{{source=\"demo\"}} 42 {FIXED_TIMESTAMP_MS}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

HTTPServer(("127.0.0.1", 8008), MetricsHandler).serve_forever()
```

Chạy:

```bash
python3 fixed_timestamp_exporter.py
```

Mở terminal khác để kiểm tra:

```bash
curl -fsS http://127.0.0.1:8008/metrics
```

Mỗi lần gọi endpoint, giá trị là `42` và timestamp sau giá trị **không đổi** cho đến khi restart exporter. Điều này mô phỏng một nguồn cứ trả phép đo cũ.

### 12.2. Cấu hình hai job scrape

Nếu Prometheus đang chạy local trên cổng `9090`, bổ sung hai job vào `scrape_configs` của tệp cấu hình lab:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: honor-true
    honor_timestamps: true
    static_configs:
      - targets: ["127.0.0.1:8008"]

  - job_name: honor-false
    honor_timestamps: false
    static_configs:
      - targets: ["127.0.0.1:8008"]
```

Đây là hai job riêng, nhưng cùng gọi một endpoint để so sánh. Hai series được phân biệt bằng nhãn `job`, tránh nhầm chúng là cùng một series. Cách scrape lặp này chỉ dùng cho lab, không phải thiết kế khuyến nghị cho production.

Kiểm tra:

```bash
promtool check config prometheus.yml
```

Sau đó reload hoặc restart Prometheus theo cơ chế phù hợp của môi trường. Kiểm tra trang Targets để chắc chắn cả hai job đều được scrape thành công.

### 12.3. So sánh ngay sau khởi động

Chạy:

```promql
up{job=~"honor-true|honor-false"}
```

Nếu endpoint đang hoạt động, cả hai job có thể có `up=1`.

Tiếp theo, truy vấn:

```promql
timestamp(lab_measurement{job="honor-true"})
```

```promql
timestamp(lab_measurement{job="honor-false"})
```

Kỳ vọng:

- Với `honor-true`, timestamp của sample là thời điểm exporter khởi động.
- Với `honor-false`, timestamp của sample là thời điểm scrape gần nhất.
- Vì exporter luôn xuất cùng timestamp và cùng giá trị, job `honor-true` không tạo dữ liệu mới theo trục thời gian chỉ vì có scrape mới.

Có thể xem tuổi mẫu:

```promql
time() - timestamp(lab_measurement{job="honor-true"})
```

```promql
time() - timestamp(lab_measurement{job="honor-false"})
```

### 12.4. Quan sát sau khi timestamp đã cũ

Để exporter tiếp tục chạy sau nhiều chu kỳ scrape. Sau khi timestamp cố định vượt quá cửa sổ lookback thường dùng (mặc định khoảng 5 phút), instant query `lab_measurement{job="honor-true"}` **có thể không còn kết quả** dù `up{job="honor-true"}` vẫn bằng `1`.

Trong khi đó, `lab_measurement{job="honor-false"}` vẫn có những mẫu với timestamp mới ở từng lần scrape thành công.

Điểm cần rút ra: **“target scrape thành công” và “metric nghiệp vụ có mẫu mới theo timestamp” là hai điều khác nhau**.

Nếu cần xem lịch sử của job giữ timestamp, dùng một range selector chứa mốc mẫu cũ, ví dụ trong khoảng đủ dài:

```promql
lab_measurement{job="honor-true"}[15m]
```

Giá trị 15 phút chỉ mang tính minh họa; phải chọn khoảng chứa timestamp đã xuất. Nếu timestamp quá cũ, dữ liệu bị từ chối hoặc đã hết retention, query cũng có thể không thấy nó.

### 12.5. Dọn dẹp bài lab

Dừng exporter bằng Ctrl+C; khôi phục tệp cấu hình Prometheus thử nghiệm theo nhu cầu, chạy `promtool check config` và reload/restart. Nếu các job bị loại khỏi cấu hình, series của chúng sẽ dần không còn trong instant query theo cơ chế staleness, còn dữ liệu lịch sử được giữ theo retention.

## 13. Chẩn đoán sự cố timestamp trong vận hành

| Triệu chứng | Giải thích có thể | Kiểm tra |
| --- | --- | --- |
| Targets `UP` nhưng metric mất khỏi instant query | Exporter trả explicit timestamp quá cũ so với lookback | Xem text `/metrics`, `honor_timestamps`, query range và timestamp nguồn |
| Grafana hiện một điểm ở quá khứ dù scrape liên tục | Client luôn phát cùng sample timestamp | So sánh `timestamp(metric)` với `time()`, xem exporter |
| Counter `rate()` rỗng | Trong cửa sổ không đủ mẫu ingest với timestamp khác nhau | Kiểm tra scrape interval, timestamp tường minh, out-of-order và cửa sổ `rate` |
| TSDB báo out-of-order samples | Timestamp của cùng series đi lùi hoặc có nhiều nguồn ghi vào cùng labelset | Kiểm tra đồng hồ, thứ tự xuất, labelset và logs ingest |
| Lỗi duplicate timestamp | Cùng series/timestamp được gửi với các giá trị khác nhau | Rà soát exporter gắn timestamp lặp và giá trị bị thay đổi |
| Mẫu bị từ chối vì quá cũ/xa tương lai | Timestamp không hợp lệ với cửa sổ ingest hoặc đồng hồ lệch | Kiểm tra Unix unit, NTP, retention và cấu hình TSDB |
| Alert “batch cũ” không firing | Mẫu đã nằm ngoài lookback nên biểu thức không trả series | Dùng gauge `*_last_success_timestamp_seconds` chứa thời điểm sự kiện trong **giá trị**, thêm kiểm tra absent |
| Khi bật `honor_timestamps: false` thì dữ liệu “hồi phục” | Prometheus bỏ timestamp cũ và dùng timestamp scrape | Đánh giá lại ý nghĩa dữ liệu; sửa exporter nếu nguồn thật sự bị cũ |
| Một số series biến mất nhưng job vẫn hoạt động | Exporter ngừng xuất một tập metric hoặc bị metric relabeling loại | So sánh payload, nhãn, metric relabeling, staleness và dashboard |

### 13.1. Quy trình điều tra theo thứ tự

1. Xem **Status → Targets**: target có active không, `up` và lỗi scrape hiện tại là gì?
2. Gọi trực tiếp endpoint `/metrics` từ môi trường mà Prometheus truy cập được; xem có trường timestamp cuối dòng hay không.
3. Kiểm tra cấu hình hiệu lực của job: `honor_timestamps` là `true`, `false` hay để mặc định?
4. Dùng `timestamp(metric)` và `time() - timestamp(metric)` nếu instant vector còn tồn tại.
5. Dùng range query phù hợp để tìm các mẫu có timestamp trong quá khứ.
6. Kiểm tra log ingest, chỉ số sample bị từ chối, đồng hồ hệ thống và đơn vị Unix timestamp.
7. Xác định điều kiện nghiệp vụ: cần **tuổi sample** hay **tuổi sự kiện**? Nếu cần tuổi sự kiện, cân nhắc metric `*_timestamp_seconds`.
8. Sau khi sửa, so sánh `up`, số series, sample count, biểu đồ Grafana và kết quả recording/alerting rules.

### 13.2. Các metric scrape giúp phân định lớp lỗi

Prometheus tự tạo những metric như:

```promql
up{job="checkout-api"}
```

```promql
scrape_duration_seconds{job="checkout-api"}
```

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

- `up` cho biết kết quả scrape.
- `scrape_duration_seconds` giúp nhận biết scrape chậm.
- `scrape_samples_scraped` cho biết số mẫu đọc được từ target trước metric relabeling.
- `scrape_samples_post_metric_relabeling` cho biết số mẫu còn sau bước metric relabeling.

Chúng hữu ích để phân biệt target trống/không truy cập được với target có payload metrics. Tuy nhiên, những metric này **không tự bảo đảm** mọi sample trong payload được ingest thành công với timestamp hợp lệ. Khi nghi lỗi timestamp, luôn xem logs và dấu hiệu từ TSDB.

## 14. Tác động lên rules, dashboard và cardinality

### 14.1. Recording rules xử lý mẫu theo thời gian TSDB

Recording rule:

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

Rule chạy theo lịch evaluation, nhưng nguồn `rate` lấy các điểm **đã được lưu** với timestamps của chúng. Nếu exporter gắn thời điểm quá khứ và `honor_timestamps: true`, thay đổi `evaluation_interval` không làm các điểm cũ trở nên mới hơn.

Tương tự, một dashboard Grafana refresh mỗi 5 giây không thể tạo mẫu mới trong TSDB khi exporter cứ gửi lại cùng timestamp cũ.

### 14.2. Alert có thể im lặng khi series biến mất

Xét biểu thức:

```promql
time() - timestamp(batch_result{job="batch-exporter"}) > 300
```

Nếu `batch_result` không còn hiện hữu trong instant vector vì quá cũ, biểu thức có thể không tạo alert instance nào cả. Giám sát chất lượng dữ liệu cần phân biệt:

- Scrape được hay không: `up`.
- Giá trị nghiệp vụ có cập nhật không: metric `last_update_timestamp_seconds` hoặc counter/gauge phù hợp.
- Series kỳ vọng có tồn tại không: `absent()`/`absent_over_time()` kết hợp định danh mục tiêu kỳ vọng.

Một chiến lược hợp lý là **dùng snapshot gauge được scrape hiện tại chứa Unix seconds của event trong giá trị**. Alert `time() - last_update_timestamp_seconds` vẫn có dữ liệu cho đến khi exporter không còn scrape được hoặc không còn xuất metric.

### 14.3. Đừng giải quyết timestamp bằng nhãn động

Không thêm các nhãn như:

```text
measurement_timestamp="1796518800000"
request_id="req-unique-123"
```

để ép Prometheus nhận dữ liệu thành nhiều chuỗi khác nhau. Đây là thiết kế sai vì dễ nhân **cardinality**, tăng churn, gây áp lực RAM/TSDB và làm truy vấn gộp không còn ý nghĩa.

Timestamp phải được diễn đạt bằng **timestamp của sample** hoặc bằng **giá trị metric chứa thời điểm nghiệp vụ** tùy mục tiêu; không bằng một nhãn đổi giá trị theo mỗi lần đo.

## 15. Ma trận quyết định honor_timestamps

| Loại nguồn | Khuyến nghị ban đầu | Lý do và điều kiện |
| --- | --- | --- |
| Exporter chuẩn cho HTTP app, host, JVM | Không cần đặt riêng, dùng hành vi mặc định; tốt nhất không xuất timestamp tường minh | Prometheus gắn thời điểm scrape, đơn giản cho rate và monitoring hiện tại |
| Batch exporter chỉ báo thời điểm hoàn tất gần nhất | Dùng gauge `*_timestamp_seconds` chứa event time; tránh ép sample timestamp thành event time | Dễ cảnh báo tuổi dữ liệu trong PromQL ngay cả khi batch không chạy |
| Gateway thực sự lưu phép đo trễ có timestamp gốc | Cân nhắc `honor_timestamps: true` sau khi xác minh timestamp và TSDB | Giữ đúng thời gian đo, chấp nhận phức tạp lookback và ingest |
| Exporter cũ gắn timestamp sai nhưng dữ liệu thực là trạng thái hiện tại | Có thể tạm chọn `honor_timestamps: false` cho job | Đưa mẫu về scrape time; cần sửa nguồn để tránh mất ngữ nghĩa |
| Exporter trả timestamp cũ vì hệ thống nguồn ngừng cập nhật | Không vội tắt `honor_timestamps` để che dấu hiệu | Cần cảnh báo nguồn stale và sửa pipeline; bảo đảm dữ liệu hiển thị đúng sự thật |
| Có timestamp ở tương lai, đồng hồ lệch | Sửa đơn vị thời gian/đồng bộ đồng hồ trước | Bật/tắt tùy chọn không thay thế khắc phục nguyên nhân gốc |

Nếu chưa có yêu cầu dữ liệu hồi tố rõ ràng, **để Prometheus quyết định timestamp lúc scrape và xuất một metric riêng cho thời điểm sự kiện** thường là thiết kế dễ kiểm soát nhất.

## 16. Bài tập tự đánh giá

**Bài 1 — Xác định sample time**

Một target được scrape lúc 10:00:00, xuất:

```text
queue_depth 18 1796518790000
```

Nếu `1796518790000` tương ứng một thời điểm trước scrape:

1. Timestamp của sample sẽ là gì với `honor_timestamps: true`?
2. Điều gì thay đổi với `honor_timestamps: false`?
3. `queue_depth` có đổi giá trị không?

*Gợi ý:* Với `true` dùng timestamp tường minh nếu TSDB chấp nhận; với `false` dùng timestamp scrape; giá trị vẫn là `18`.

**Bài 2 — Hai câu hỏi về thời gian**

Exporter xuất:

```text
batch_last_success_timestamp_seconds 1796518500
```

Hãy cho biết khác biệt giữa:

```promql
time() - timestamp(batch_last_success_timestamp_seconds)
```

và:

```promql
time() - batch_last_success_timestamp_seconds
```

*Gợi ý:* Biểu thức đầu đo tuổi của điểm dữ liệu trong TSDB; biểu thức sau đo tuổi sự kiện batch.

**Bài 3 — up=1 nhưng không thấy metric**

Exporter liên tục trả `lab_measurement 42 <timestamp cố định>`. Sau hơn 5 phút, `up=1` nhưng instant query `lab_measurement` không có kết quả với mặc định lookback. Nêu ít nhất ba kiểm tra cần làm.

*Gợi ý:* Kiểm tra payload, `honor_timestamps`, thời điểm của sample và range query; xem thêm logs ingest và đồng hồ nguồn.

**Bài 4 — Counter rate**

Vì sao một counter tăng đều nhưng lại không có kết quả `rate(counter[5m])` khi exporter gắn các sample timestamp quá cũ?

*Gợi ý:* Range vector chọn theo timestamp đã lưu, không dựa trên số lần HTTP scrape thành công.

**Bài 5 — Lựa chọn cho batch**

Yêu cầu: cảnh báo nếu batch không thành công trong 15 phút nhưng exporter vẫn chạy. Bạn chọn:

A. Thêm nhãn `batch_run_id` khác nhau ở mỗi lần chạy.

B. Đặt timestamp của sample `batch_success=1` bằng thời điểm batch chạy rồi scrape mãi.

C. Xuất gauge `batch_last_success_timestamp_seconds` có **giá trị** là Unix seconds của lần chạy thành công và để Prometheus gắn scrape timestamp.

*Đáp án:* C. Dùng `time() - batch_last_success_timestamp_seconds > 900`, bổ sung kiểm tra thiếu target/metric khi cần.

**Bài 6 — Lỗi trùng timestamp**

Hai lần gửi cùng series cùng timestamp nhưng khác giá trị. Vì sao TSDB có thể từ chối?

*Gợi ý:* Một time series không thể có hai giá trị không nhất quán tại cùng một timestamp trong mô hình dữ liệu thông thường.

## 17. Những điểm cần ghi nhớ

- Trong quá trình scrape, Prometheus nhận các mẫu có hoặc không có timestamp tường minh. Timestamp quyết định **vị trí mẫu trên trục thời gian** trong TSDB và PromQL.
- **`honor_timestamps: true` là mặc định**: mẫu có explicit timestamp được dùng theo giá trị target cung cấp; nếu không có thì sử dụng scrape time. Với `false`, Prometheus bỏ qua timestamp target.
- `honor_timestamps` xử lý **thời gian**, khác hoàn toàn `honor_labels` xử lý xung đột **nhãn**.
- `up=1` chứng minh scrape thành công, không đảm bảo metrics nghiệp vụ đang có **sample timestamp mới**.
- Mẫu quá cũ có thể bị loại khỏi instant vector theo lookback; timestamp đi lùi, trùng không nhất quán hoặc lệch đồng hồ có thể tạo lỗi ingest.
- Phân biệt **timestamp của sample** với **giá trị gauge là timestamp sự kiện**. Đối với “lần cuối batch hoàn thành”, gauge `*_timestamp_seconds` thường dễ truy vấn và cảnh báo hơn.
- Không dùng `user_id`, `request_id` hoặc timestamp biến động làm nhãn để né lỗi ingest: chúng có thể tạo cardinality và series churn lớn.
- Khi chọn `honor_timestamps`, đánh giá ý nghĩa phép đo, khả năng lưu timestamp thực tế, quy tắc lookback/staleness, hệ quả PromQL/rules và tính đúng đắn của dashboard.

### Tài liệu tham khảo chính thức

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `honor_timestamps`, `track_timestamps_staleness` và scrape configuration.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/) — cấu trúc mẫu metrics và trường timestamp trong text format.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — tên metric, labels, timestamp và time series.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — lookback và staleness trong instant/range queries.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `timestamp()`, `time()`, `rate()` và `absent_over_time()`.
