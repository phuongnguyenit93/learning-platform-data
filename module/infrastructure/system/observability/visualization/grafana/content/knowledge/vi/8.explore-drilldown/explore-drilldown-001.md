# Khi nào nên khám phá dữ liệu trước khi tạo dashboard Grafana?

## 1. Tư duy đầu tiên: tìm hiểu dữ liệu rồi mới cố định cách hiển thị

Dashboard Grafana được thiết kế để **trả lời lặp lại một nhóm câu hỏi đã xác định**: dịch vụ có khỏe không, tỷ lệ lỗi vượt SLO chưa, độ trễ đang tăng hay instance nào quá tải? Trong khi đó, **Explore** là không gian làm việc phù hợp khi **chưa biết chắc dữ liệu nào tồn tại, nên hỏi gì, dùng bộ lọc nào hoặc truy vấn đã đúng chưa**. Đây là khác biệt quan trọng trong chương **Explore và Drilldown** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`.

Một panel có thể trông thuyết phục dù truy vấn sai. Ví dụ, hiển thị “Error rate = 0%” từ một metric không tồn tại có thể gây hiểu lầm nghiêm trọng nếu giá trị thiếu bị ép thành 0. Việc khám phá trước khi tạo dashboard giúp người học xác nhận nguồn dữ liệu, ngữ nghĩa metric/log/trace và giới hạn đo đạc thay vì dựng giao diện dựa trên giả định.

Mô-đun này hướng đến thiết kế dashboard truy vấn, trực quan hóa **metrics từ Prometheus**, **logs từ Loki**, **traces từ Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Explore là nơi kiểm chứng những thành phần ấy trước khi biến chúng thành trải nghiệm theo dõi ổn định.

Sau bài học, người học có thể:

1. Nhận diện tình huống **cần khám phá trước** và tình huống **có thể tạo dashboard ngay**.
2. Kiểm tra một nguồn có dữ liệu, nhãn, timestamp, đơn vị và mức độ bao phủ đúng kỳ vọng.
3. Xây dựng truy vấn từ đơn giản đến phức tạp trong Explore, đối chiếu metrics–logs–traces mà không vội kết luận nguyên nhân.
4. Sử dụng drilldown để thu hẹp phạm vi từ dịch vụ → thành phần → yêu cầu/trace cụ thể.
5. Xác định khi nào kết quả khám phá đủ ổn định để đưa vào panel, dashboard và cấu hình quản lý.

> **Nguyên tắc:** Explore phục vụ **khám phá và kiểm chứng giả thuyết**; dashboard phục vụ **quan sát và ra quyết định lặp lại**. Không nhất thiết phải Explore trước *mọi* thay đổi nhỏ, nhưng cần làm điều đó khi có bất định về dữ liệu, truy vấn hoặc ý nghĩa của chỉ số.

## 2. Phân biệt Explore, dashboard và drilldown

| Khái niệm | Chức năng chính | Câu hỏi phù hợp | Đầu ra thường có |
|---|---|---|---|
| **Explore** | Thử query, kiểm tra nhãn/trường, thay thời gian, xem kết quả thô, điều tra giả thuyết | “Nguồn này có metric nào? Log nào khớp sự cố? Trace ID này có tồn tại?” | Truy vấn đã kiểm tra, ghi chú về dữ liệu, bằng chứng điều tra |
| **Dashboard** | Sắp xếp nhiều panel để theo dõi định kỳ; chia sẻ cùng biến lọc và time range | “Dịch vụ đang đáp ứng SLO không? Những tín hiệu nào cần nhìn trong ca trực?” | Panel có tên, đơn vị, ngưỡng, liên kết và quyền truy cập |
| **Drilldown** | Từ góc nhìn tổng hợp đi sâu vào một phạm vi chi tiết hơn | “Vì sao tỷ lệ lỗi tăng? Pod, endpoint hay request nào liên quan?” | Chuỗi quan sát có ngữ cảnh: service → pod/route → log → trace |

**Drilldown** vừa là kỹ thuật điều tra, vừa có thể được hỗ trợ bởi các giao diện hoặc ứng dụng chuyên biệt như Metrics/Logs/Traces Drilldown trong những bản triển khai Grafana có tính năng tương ứng. Tên nút, khả năng truy cập và ứng dụng có sẵn tùy phiên bản, plugin, quyền và cấu hình. Quy trình trong bài vẫn có thể thực hiện bằng **Explore, data links, derived fields** và thao tác chọn thời gian/lọc thủ công khi không có ứng dụng chuyên biệt.

```mermaid
flowchart LR
    Q[Câu hỏi hoặc triệu chứng<br/>chưa rõ dữ liệu]
    E[Explore<br/>đặt giả thuyết, thử query]
    V{Dữ liệu và phép đo<br/>đã được kiểm chứng?}
    D[Dashboard<br/>panel theo dõi lặp lại]
    R[Drilldown<br/>dịch vụ → pod/log/trace]
    F[Điều chỉnh query, nhãn,<br/>thời gian hoặc telemetry]
    Q --> E --> V
    V -->|Chưa| F --> E
    V -->|Rồi| D
    D -->|Có bất thường| R --> E
```

Việc đi **từ dashboard trở lại Explore** là hoàn toàn bình thường: một dashboard cho biết *có vấn đề*, nhưng không phải dashboard nào cũng phải chứa mọi truy vấn dùng khi điều tra nguyên nhân. Nếu đưa toàn bộ truy vấn tạm thời vào dashboard, giao diện có thể rối và backend phải xử lý nhiều query nặng liên tục.

## 3. Khi nào nên Explore trước khi tạo dashboard?

### 3.1. Dữ liệu mới được tích hợp hoặc chưa rõ schema

Bạn vừa kết nối Prometheus, Loki hoặc Tempo, hoặc một dịch vụ mới bắt đầu phát telemetry. Trước khi tạo panel, cần trả lời: data source đã truy cập được chưa; metric/log stream/trace nào có thật; nhãn có đúng tên không; dữ liệu xuất hiện theo khoảng thời gian nào?

Ví dụ, tài liệu ứng dụng gọi nhãn là `service` nhưng telemetry gửi tới Loki lại dùng `service_name`. Nếu sao chép một selector cũ vào panel, query có thể không trả log, khiến người xem tưởng dịch vụ không có lỗi. Explore giúp xem nhãn và dòng log thực trước khi chuẩn hóa dashboard.

### 3.2. Câu hỏi chưa đủ rõ hoặc chưa chọn được đại lượng

Nhóm nói “dashboard phải thể hiện hệ thống chậm”. “Chậm” có thể là **p95 HTTP duration**, **thời gian xử lý queue**, **thời gian gọi database** hoặc **duration của một trace cụ thể**. Đây là lúc Explore giúp xác định phép đo nào thực sự trả lời câu hỏi.

Nếu mới có log dạng text “slow query”, hãy khám phá field và tần suất xuất hiện; **không đặt tên panel là “p95 latency”** khi chưa có dữ liệu thời lượng và cách tính phân vị hợp lệ.

### 3.3. Truy vấn được sao chép nhưng chưa hiểu ngữ nghĩa

Một query có `rate()`, `increase()`, `histogram_quantile()` hoặc phép join có thể chạy mà vẫn đo sai đại lượng. Trước khi đưa vào dashboard dùng chung, chạy từng phần trong Explore và hỏi:

- Metric là counter, gauge, classic histogram hay native histogram?
- Nhãn nào được giữ hoặc mất sau aggregation?
- Mẫu số có bao phủ đúng tập request được tính ở tử số?
- Unit đầu ra là giây, requests/s hay tỷ số 0–1?
- Khoảng tính thống kê khác dashboard time range như thế nào?

Đây là cách kiểm tra **định nghĩa chỉ số**, chứ không chỉ kiểm tra query có báo lỗi cú pháp hay không.

### 3.4. Dashboard hiện tại trả No data, biến động lạ hoặc mâu thuẫn giữa tín hiệu

Explore phù hợp khi cần phân biệt **không có dữ liệu**, **giá trị bằng 0**, **mất scrape/ingest**, **lọc sai nhãn**, **thiếu quyền** hay **quy tắc tính sai**. Ví dụ tỷ lệ lỗi Prometheus tăng nhưng log lỗi ở Loki không tăng: hai nguồn có thể đo ở các lớp khác nhau hoặc pipeline logs bị lọc; không nên coi một trong hai mặc nhiên sai.

### 3.5. Điều tra sự cố chưa biết nguyên nhân

Người trực phát hiện spike 5xx lúc 10:05. Thay vì thêm ngay mười panel cố định, họ cần thu hẹp qua service, route, pod, cụm, thời gian và request cụ thể. Explore và drilldown phù hợp để thay đổi giả thuyết linh hoạt; sau sự cố, chỉ những góc nhìn có giá trị **lặp lại** mới nên đưa vào dashboard hoặc runbook.

### 3.6. Muốn kiểm chứng tính khả thi và chi phí của truy vấn

Một panel được refresh mỗi 10 giây với truy vấn log phạm vi 30 ngày có thể gây tải lớn. Trong Explore, hãy thử phạm vi nhỏ, quan sát thời gian phản hồi, số series/streams và dữ liệu trả về. Kiểm chứng truy vấn trước giúp quyết định nên **aggregate ở backend**, dùng recording rule, giới hạn selector hoặc điều chỉnh refresh.

### Bảng quyết định nhanh

| Tình huống | Ưu tiên | Lý do |
|---|---|---|
| Data source vừa được tạo, chưa biết nhãn/field | **Explore trước** | Phải xác nhận dữ liệu có thật |
| Sự cố mới, chưa biết route/pod/dependency nào liên quan | **Explore + drilldown** | Cần thay đổi giả thuyết và bộ lọc liên tục |
| Query phức tạp mới viết, chưa xác nhận unit/mẫu số | **Explore trước** | Tránh panel hợp lệ về cú pháp nhưng sai ngữ nghĩa |
| Panel đang No data hoặc sai số | **Quay lại Explore** | Tách lỗi query/backend khỏi lỗi hiển thị |
| Cần theo dõi cùng một SLI đã được nhóm xác nhận | **Tạo/cập nhật dashboard** | Câu hỏi và phép đo đã ổn định |
| Chỉ sửa tên panel hoặc vị trí bố cục, query không đổi | **Có thể sửa dashboard trực tiếp** | Không phát sinh bất định mới về dữ liệu |
| Muốn điều tra một trace ID đã biết | **Explore/trace view** | Truy vấn theo request cụ thể phù hợp hơn panel tổng hợp |
| Cần hiển thị một con số cho ca trực lặp lại | **Thử query rồi tạo Stat/Time series** | Cần thống nhất định nghĩa, time range, unit và No data |

## 4. Những điều cần xác minh trước khi tin vào kết quả khám phá

Explore trả **kết quả query theo dữ liệu backend**, nhưng không tự chứng minh telemetry đầy đủ và chính xác. Khi chưa biết nguồn, nên ghi lại ít nhất sáu yếu tố sau:

| Thành phần | Câu hỏi | Ví dụ cho dịch vụ `checkout` |
|---|---|---|
| **Nguồn và điểm đo** | Metric do server, ingress hay exporter phát? Log do process nào tạo? | HTTP counter ở server của checkout |
| **Tên và nhãn** | Metric, stream label, resource/span attribute tên gì? | Prometheus `service`; Loki có thể dùng `service_name` |
| **Phạm vi** | Môi trường, cụm, instance, route và status nào được tính? | `environment=prod`, toàn bộ instance checkout |
| **Thời gian** | From/To, timezone, cửa sổ `rate()`, độ tươi và retention? | Sự cố 09:50–10:20 giờ Việt Nam |
| **Đơn vị/phép tính** | Requests/s, tỷ lệ 0–1, giây, dòng log/s hay duration trace? | 5xx / tổng request, hiển thị percent |
| **Độ phủ/giới hạn** | Scrape có thiếu? Log có thất lạc? Trace có sampling? | Một pod không scrape sẽ làm thiếu traffic |

Đặc biệt, **Prometheus metric**, **Loki log** và **Tempo trace** thường có cách đặt tên nhãn khác nhau; không tự động đồng nhất chỉ vì chúng cùng thuộc một dịch vụ. Một dòng log có `trace_id` có thể liên kết đến trace, nhưng chỉ khi instrumentation đã propagate ID, Tempo còn dữ liệu và liên kết được cấu hình.

## 5. Quy trình khám phá dữ liệu trong Grafana Explore

Giao diện và tên chức năng có thể khác theo phiên bản Grafana hoặc plugin, nhưng tiến trình kiểm chứng có thể thực hiện theo thứ tự:

1. **Đặt một câu hỏi có thể kiểm chứng.** Ví dụ: “Tỷ lệ HTTP 5xx của checkout có tăng sau deploy không?” Tránh bắt đầu bằng “vẽ vài biểu đồ cho đẹp”.
2. **Chọn data source đúng môi trường.** Xác nhận Prometheus/Loki/Tempo, endpoint hoặc tên nguồn, quyền truy cập và tenant nếu backend dùng nhiều tenant.
3. **Chốt time range và timezone.** Dùng khoảng tương đối để quan sát hiện tại; khi điều tra một sự kiện quá khứ, chuyển sang khoảng **tuyệt đối** có đệm quanh timestamp.
4. **Chạy query tối thiểu.** Kiểm tra dữ liệu có tồn tại trước khi thêm regex, group by, phép chia hoặc transformations.
5. **Bổ sung mỗi lần một điều kiện.** Lọc theo service → environment → route/pod; quan sát số series/stream và giá trị thay đổi ra sao.
6. **Kiểm tra dạng kết quả.** Metrics là numeric series, logs là bản ghi sự kiện, traces là tập span; không nhầm lẫn các đơn vị.
7. **Thử giả thuyết thay thế.** So sánh lỗi 5xx với tổng traffic, log timeout với thời gian gọi dependency, trace có span chậm; ghi nhận cả điều không quan sát thấy.
8. **Kiểm tra truy vấn được gửi và lỗi.** Dùng Query inspector hoặc khả năng xem request/result khi có; phân biệt lỗi kết nối, quyền, cú pháp với query hợp lệ không khớp dữ liệu.
9. **Lưu bằng chứng.** Ghi query, data source, From/To, timezone, nhãn, giá trị, giới hạn sampling/retention, và bước kiểm chứng tiếp theo.
10. **Đánh giá khả năng tái sử dụng.** Nếu query trả lời một câu hỏi định kỳ và có tính toán ổn định, mới đưa thành panel; nếu chỉ phục vụ request cá biệt, lưu vào ghi chú sự cố/runbook thay vì dashboard chính.

```mermaid
flowchart TD
    A[Câu hỏi vận hành]
    B[Chọn nguồn và time range]
    C[Query tối thiểu trong Explore]
    D{Có kết quả đúng loại?}
    E[Kiểm tra URL, quyền,<br/>nhãn, ingest, thời gian]
    F[Thêm lọc và phép tính]
    G{Ngữ nghĩa, unit,<br/>phạm vi đã rõ?}
    H[Đối chiếu log / trace<br/>hoặc nguồn khác]
    I[Đưa query ổn định vào panel<br/>và ghi giới hạn]
    A --> B --> C --> D
    D -->|Không| E --> C
    D -->|Có| F --> G
    G -->|Chưa| F
    G -->|Rõ| H --> I
```

**Lưu ý:** Không cố sửa mọi vấn đề trong Grafana. Nếu metric chưa được instrument, log không được gửi hoặc trace đã hết retention, cần xử lý ở **ứng dụng, collector, pipeline hoặc backend**. Thay panel visualization không tái tạo được dữ liệu chưa tồn tại.

## 6. Ví dụ xuyên suốt: điều tra checkout lỗi sau triển khai

Giả sử dashboard vận hành cho thấy tỷ lệ lỗi `checkout` tăng gần 10:05. Hệ thống có Prometheus lưu metrics, Loki lưu logs và Tempo lưu traces. Các tên metric, label và thuộc tính dưới đây là **giả định minh họa**; phải kiểm tra trong Explore trước khi áp dụng vào môi trường thật.

### Bước 1 — Khóa khoảng thời gian để tái hiện

Người trực chọn khoảng **09:50–10:20 ngày 08/12/2026, Asia/Ho_Chi_Minh (UTC+07:00)**. Khoảng này tương đương **02:50–03:20 UTC** cùng ngày. Dùng absolute time range giúp so sánh metrics, logs và traces trong cùng giai đoạn, kể cả khi mở lại sau vài ngày. Nếu sự cố chưa biết thời điểm bắt đầu, ban đầu có thể chọn khoảng rộng hơn, sau đó thu hẹp khi thấy spike.

### Bước 2 — Explore Prometheus: bắt đầu từ việc metric có thật

Trong Explore, chọn data source Prometheus. Bắt đầu với:

```promql
up
```

`up` thường thể hiện trạng thái scrape target (1 là scrape thành công, 0 là thất bại) đối với các target có trong dữ liệu được truy vấn. Nó **không chứng minh** tất cả request hoặc tất cả dịch vụ đã được instrument; nếu metric `up` không có series trong phạm vi/tenant đang xem, cần kiểm tra cấu hình scrape hoặc nguồn thực.

Sau khi xác nhận có metric request `http_requests_total` và nhãn `service`, `environment`, chạy truy vấn tốc độ request:

```promql
sum(
  rate(
    http_requests_total{service="checkout",environment="prod"}[5m]
  )
)
```

Giá trị là **requests/second** ước lượng theo cửa sổ trượt 5 phút. Cần xác nhận metric là counter và không đếm cùng request ở nhiều lớp. Nếu muốn breakdown theo route, trước hết hãy kiểm tra có nhãn `route` ổn định và không chứa ID động.

### Bước 3 — Thử giả thuyết tỷ lệ HTTP 5xx tăng

Chạy **tử số và mẫu số riêng** trong Explore trước khi chia:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Khi xác nhận cả hai query có cùng điểm đo và phạm vi phù hợp, tỷ lệ lỗi là:

```promql
sum(rate(http_requests_total{
  service="checkout",environment="prod",status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",environment="prod"
}[5m]))
```

Kết quả là **tỷ số 0–1**, có thể trình bày bằng unit **Percent (0.0–1.0)** khi đưa vào panel. Tỷ lệ này không tự bao gồm lỗi trước khi request đến điểm phát metric, và không có giá trị tin cậy nếu mẫu số bằng 0 hoặc scrape thiếu dữ liệu. Cần đối chiếu độ trễ ingestion/scrape, version triển khai, thay đổi traffic và nhãn.

### Bước 4 — Khoanh vùng bằng nhãn

Nếu metric có nhãn `route` với các giá trị có nghĩa, ví dụ `/checkout` và `/confirm`, có thể tách query theo route:

```promql
sum by (route) (
  rate(http_requests_total{
    service="checkout",environment="prod",status=~"5.."
  }[5m])
)
```

Đây là **5xx requests/s theo route**, chưa phải **tỷ lệ lỗi theo route**. Muốn tỷ lệ theo route phải chia cho tổng request của **cùng route** và kiểm tra vector matching. Nếu nhãn route không có, dùng giá trị động như `/order/123456` hoặc metric nằm ở tầng khác, cần điều chỉnh giả thuyết; không tự tạo bộ lọc dựa trên nhãn chưa được instrument.

Khi phát hiện chỉ `/confirm` tăng lỗi, đó là một **phạm vi drilldown mới** để xem log/trace, không phải bằng chứng đủ để kết luận nguyên nhân gốc.

### Bước 5 — Explore Loki: tìm sự kiện cùng thời gian

Chọn Loki trong Explore, giữ **cùng absolute time range**. Nếu stream có các nhãn `service`, `environment`, dùng LogQL:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Query trả **dòng log chứa chuỗi "timeout"**, không trả metric request/giây. Bộ lọc `|=` thường phân biệt chữ hoa/chữ thường; nếu log là JSON với trường `level`, `message` hay `trace_id`, kiểm tra raw log trước rồi mới dùng parser thích hợp. Ví dụ:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Trong ví dụ này, `service`/`environment` là **stream labels** còn `level` là trường lấy từ JSON. Nếu label thực tế là `service_name`, phải sửa selector theo dữ liệu. Một record giả định:

```json
{
  "service": "checkout",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4f2c8ab40ff14708a68237b613bad4d1"
}
```

Đừng coi một dòng log ERROR là một request HTTP 5xx: một request có thể sinh nhiều dòng, không sinh dòng nào hoặc log liên quan tác vụ nền. Lợi ích của log trong bước này là **gợi ý loại lỗi và trace ID cần kiểm tra**.

### Bước 6 — Explore Tempo: kiểm tra đường thực thi của request

Khi đã có `trace_id`, dùng tính năng tra cứu **trace ID** trong Tempo. Nếu muốn tìm theo thuộc tính service và giai đoạn sự cố, một ví dụ TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

Truy vấn theo thuộc tính chỉ phù hợp khi trace có attribute đó và backend hỗ trợ tìm kiếm tương ứng. Mở trace đã tìm thấy để xem parent/child spans, thời lượng, lỗi và lời gọi sang `payment`. Nếu span gọi `payment` kéo dài bất thường, đó là **bằng chứng để kiểm tra giả thuyết dependency bị chậm**, chưa đủ một mình chứng minh đây là nguyên nhân gốc.

Traces có thể thiếu do **sampling, retention, chưa propagate trace context, collector trục trặc** hoặc phạm vi truy vấn không phù hợp. Không thấy một trace trong Tempo không có nghĩa request tương ứng chưa từng xảy ra.

### Bước 7 — Kết luận tạm và quyết định panel nào cần giữ

Ví dụ kết quả khám phá:

| Quan sát | Nguồn | Ý nghĩa có thể kiểm chứng | Hành động |
|---|---|---|---|
| 5xx ratio tăng từ 0,2% lên 3% | Prometheus | HTTP server ghi nhận nhiều response 5xx hơn trong cửa sổ | Giữ panel tỷ lệ lỗi có định nghĩa rõ |
| Tăng 5xx chủ yếu ở route `/confirm` | Prometheus | Sự cố có phạm vi hẹp theo route nếu label đúng | Bổ sung panel/breakdown theo route khi dùng định kỳ |
| Log `payment timeout` tăng cùng thời gian | Loki | Có nhiều sự kiện timeout được ghi log | Thêm data link đến Logs/Explore |
| Một trace cho thấy span gọi payment chậm | Tempo | Request cụ thể chịu thời gian chờ dependency | Tạo liên kết trace theo ID; điều tra thêm |

Các giá trị trên **chỉ là tình huống mô phỏng**. Nếu chỉ xuất hiện một lần và query rất tốn chi phí, không nhất thiết tạo panel cố định; có thể giữ trong runbook và dùng Explore khi cần. Nếu lỗi này tái diễn hoặc liên quan SLO, panel giám sát route/dependency có thể đáng để đưa vào dashboard.

## 7. Thiết kế drilldown từ dashboard sang chi tiết

Drilldown nên **thu hẹp ngữ cảnh từng bước**, đồng thời giữ được thời gian và định danh để người xem biết các dữ liệu đang nói về cùng một sự kiện.

```mermaid
flowchart TD
    A[Dashboard tổng quan<br/>checkout: 5xx ratio tăng]
    B[Phân tích theo route/pod<br/>Prometheus Explore]
    C[Log trong cùng khoảng<br/>Loki Explore]
    D[Trace ID cụ thể<br/>Tempo Explore]
    E[Giả thuyết nguyên nhân<br/>kiểm chứng triển khai / dependency]
    A -->|Chọn mốc và service| B
    B -->|Lọc route / pod| C
    C -->|Có trace_id| D
    D --> E
```

Các thành phần thường hỗ trợ đường đi này:

- **Panel data links:** tạo liên kết từ điểm dữ liệu/series đến dashboard khác hoặc Explore khi plugin hỗ trợ, chuyển service, thời gian và biến lọc.
- **Derived fields của Loki:** trích `trace_id` từ log và liên kết đến data source Tempo được cấu hình.
- **Exemplars của metrics:** nếu pipeline và data source có exemplar gắn trace ID, có thể mở trace từ điểm metric tương ứng.
- **Dashboard variables:** duy trì lựa chọn `service`, `environment`, `cluster`, `route` qua các panel; mỗi nguồn cần ánh xạ đúng tên label/attribute của nó.
- **Explore hoặc ứng dụng Drilldown:** giúp mở rộng truy vấn, xem nhãn và tìm tín hiệu cụ thể mà không phải chỉnh mọi panel production.

Khi triển khai, kiểm tra ba yếu tố: **đúng time range**, **đúng entity** (dịch vụ/route/pod/trace ID) và **đúng quyền truy cập**. Link hợp lệ về mặt URL vẫn có thể mở ra `No data` nếu trace hết retention, user thiếu quyền Tempo hoặc biến lọc khác với tên thuộc tính trong backend.

### Một drilldown tốt cần giữ những gì?

| Ngữ cảnh | Vì sao quan trọng? | Lỗi thường gặp |
|---|---|---|
| From/To tuyệt đối và timezone | Hai người xem cùng giai đoạn | Link dùng `now-1h` nên khi mở sau 1 ngày đã trôi khỏi sự cố |
| Service/environment | Tránh nhầm production với staging | Variable không được truyền hoặc backend dùng tên nhãn khác |
| Pod/route/namespace nếu phù hợp | Thu hẹp đúng phạm vi điều tra | Nhãn có giá trị thay đổi hoặc thiếu ở một nguồn |
| Trace ID | Ghép một log với request cụ thể | ID không được propagate/parse, trace hết retention |
| Query và unit | Cho phép kiểm chứng kết quả | Biểu đồ 5xx requests/s bị gọi là tỷ lệ 5xx (%) |
| Quyền/tenant | Người nhận thực sự truy vấn được nguồn | Người tạo link có quyền, người mở link bị 403 |

Không để token, mật khẩu, PII hoặc nội dung log nhạy cảm trong URL, annotation hoặc dashboard JSON. Phân quyền phải được thực thi ở Grafana và backend/gateway theo kiến trúc; variable không phải cơ chế bảo mật tenant.

## 8. Khi nào kết quả Explore đủ điều kiện để thành panel?

Không phải query nào chạy thành công cũng đáng đưa vào dashboard. Một panel theo dõi định kỳ nên đạt được các tiêu chí:

| Tiêu chí | Câu hỏi xác nhận |
|---|---|
| **Có người dùng và quyết định rõ** | Ai nhìn panel? Khi giá trị đổi, họ cần hành động gì? |
| **Nguồn kiểm chứng được** | Biết instrumentation, data source, tenant, metric/label hoặc log field thật? |
| **Ngữ nghĩa chính xác** | Đơn vị, tử/mẫu, phép tổng hợp, population và cửa sổ thống kê đúng? |
| **Không nhầm 0 với No data** | Khi scrape/ingest thiếu, panel có thể hiện thiếu dữ liệu và dễ nhận biết không? |
| **Có time range/refresh phù hợp** | Panel dùng range chung, override hoặc query step có chủ đích? |
| **Chi phí chấp nhận được** | Query chạy ở tần suất refresh dự kiến mà không quá tải backend? |
| **Giảm nhiễu** | Panel giúp giải quyết câu hỏi lặp lại, thay vì chỉ phục vụ một trace cá biệt? |
| **Có khả năng drilldown** | Có thể từ chỉ số tổng hợp đi đến nhãn, log, trace hoặc runbook? |
| **Quyền và quản lý rõ** | Người xem cần quyền nào? Panel/dashboard được lưu ở folder và provisioning thế nào? |

### Ví dụ chuyển một query đã khám phá thành dashboard

1. Trong Explore đã xác nhận `http_requests_total` là counter và `service`/`status` tồn tại.
2. Dùng query `rate()` cho tỷ lệ 5xx với cùng mẫu số, chuyển cửa sổ cố định thử nghiệm sang macro `$__rate_interval` nếu phù hợp cấu hình Prometheus.
3. Tạo panel **Time series – Checkout HTTP 5xx ratio**, unit **Percent (0.0–1.0)**, có description ghi điểm đo và giới hạn.
4. Thêm variable `service` và `environment`; kiểm thử một giá trị, nhiều giá trị và “All” theo nội suy thực tế.
5. Bổ sung liên kết đến Explore/Logs cùng time range, cùng service; thêm trace correlation khi đã có `trace_id` hoặc exemplars.
6. Đánh giá hiệu năng ở khoảng thời gian và refresh mà dashboard dùng thật; xác nhận quyền người trực.
7. Lưu dashboard vào folder phù hợp. Nếu đội sử dụng **provisioning**, sửa cấu hình quản lý bằng mã qua quy trình review để tránh bản trong UI bị ghi đè.

**Không thể giải quyết tính thiếu dữ liệu bằng transformations.** Chuyển `No data` sang `0` có thể làm bảng nhìn gọn, nhưng khi pipeline mất scrape, panel sẽ phát tín hiệu “khỏe” sai. Nếu cần biểu diễn riêng trạng thái ingest, tạo tín hiệu về sức khỏe của nguồn và diễn giải độc lập.

## 9. Khám phá thiếu dữ liệu và phân biệt những lỗi thường gặp

| Biểu hiện trong Explore | Câu hỏi cần kiểm tra | Hướng xử lý |
|---|---|---|
| Không chọn được data source | Data source có tồn tại và người dùng có quyền truy vấn? | Kiểm tra kết nối, tổ chức/folder, quyền data source |
| `401` / `403` | Thiếu authentication hay không đủ authorization/tenant? | Xác minh cấu hình token/identity và quyền backend |
| `No data` khi query `up` | Sai nguồn, tenant, time range, hoặc chưa có scrape targets? | Kiểm tra backend/pipeline và nhãn trước |
| Metric có dữ liệu, thêm filter thì mất | Nhãn/tên label không khớp hoặc chọn sai environment | Xem các label values thật, thêm từng filter |
| Tỷ lệ lỗi bằng 0 bất ngờ | Counter/status labels thiếu, mẫu số 0, hoặc query bị ép thiếu dữ liệu thành 0? | Xem numerator/denominator riêng, kiểm tra scrape |
| LogQL không thấy `error` | Phân biệt chữ hoa, JSON field sai, không phải stream label, time range sai? | Xem raw logs, rồi mới thêm parse/filter |
| Log có nhưng link trace không mở | `trace_id` bị trích sai, Tempo thiếu dữ liệu, sai quyền, retention? | Tra cứu trace ID trực tiếp trong Tempo Explore |
| Trace search không có kết quả | Thuộc tính không có, sampling, search limit, thời gian sai? | Dùng trace ID đã biết, xác minh instrumentation/ingest |
| Panel và Explore hiển thị khác | Khác query, time range, variable interpolation, reduce, transformation? | So truy vấn thực gửi và dữ liệu thô |
| Query chậm | Phạm vi quá rộng, cardinality cao, query quét logs nhiều, quá nhiều series? | Thu hẹp bộ lọc/thời gian, tối ưu phép tổng hợp |

### Không có dữ liệu ≠ không có sự cố

Một metric không xuất hiện có thể là vì ứng dụng **không phát metric**, vì **Prometheus không scrape được**, vì **backend mất dữ liệu**, vì **nhãn lọc sai** hoặc vì thời gian truy vấn đã hết retention. Tương tự, **không có log lỗi** chưa chứng minh không có lỗi; còn **không thấy trace** chưa chứng minh request không xảy ra vì traces có thể bị sampling.

Điều tra đúng cần ghi nhận **độ bao phủ**: các instance có được scrape đầy đủ không, log pipeline có lọc/trễ không, trace có sampling hay không, và điểm phát telemetry có bao phủ hành vi người dùng quan tâm không.

### Explore cũng không tự chứng minh quan hệ nhân quả

Nếu spike 5xx và log `payment timeout` xuất hiện gần nhau, đó là **tương quan thời gian**. Để xác nhận nguyên nhân, cần xem thêm các span liên quan, thay đổi triển khai, dependency metrics, tải, retry, network errors hoặc kết quả thử nghiệm có kiểm soát. Tránh gắn nhãn “root cause” cho một quan sát đơn lẻ từ Explore.

## 10. Những thực hành giúp Explore hữu ích và an toàn

1. **Đặt giả thuyết trước mỗi truy vấn.** Ví dụ: “route `/confirm` bị lỗi nhiều hơn các route khác?” Thay đổi query để kiểm tra câu hỏi đó, rồi ghi nhận kết quả.
2. **Khởi đầu hẹp, mở rộng khi cần.** Chọn data source đúng, time range vừa đủ và nhãn ổn định trước khi quét diện rộng.
3. **Tách phép đo khỏi cách hiển thị.** `rate` trên counter là requests/s; `count_over_time` là số dòng log trong một cửa sổ; trace duration của một request không đại diện p95 toàn hệ thống.
4. **Không dùng label có cardinality quá cao để chia metric.** `trace_id`/`request_id` nên phục vụ correlation ở log/trace, không phải tạo một series metric cho từng request.
5. **Đối chiếu dạng dữ liệu gốc.** Xem raw logs, labels, samples, spans và query response; transformations có thể làm ẩn nhãn/field cần kiểm tra.
6. **Giữ thời gian và mốc thực tế.** Dùng absolute time range khi chia sẻ incident; ghi UTC hoặc timezone rõ ràng.
7. **Kiểm tra quyền và độ nhạy dữ liệu.** Không sao chép log chứa secret/PII vào panel public hoặc issue công khai; hạn chế quyền theo môi trường, tenant và vai trò.
8. **Tách điều tra tạm thời khỏi dashboard trực ca.** Những truy vấn nhiều bước hoặc tốn chi phí nên ở Explore/runbook nếu chỉ phục vụ tình huống cá biệt.
9. **Ghi giới hạn của kết luận.** Khi không có series, thiếu span hoặc mất log, ghi trạng thái dữ liệu để không bị hiểu là hệ thống hoạt động bình thường.

## 11. Bài thực hành: quyết định Explore hay tạo panel

**Tình huống:** dịch vụ `checkout` ở môi trường `prod` vừa triển khai phiên bản mới. Người trực thấy biểu đồ 5xx tăng trong 10 phút gần đây. Metric từ Prometheus, logs từ Loki và traces từ Tempo đều đã được cấu hình nhưng chưa chắc có nhãn và độ bao phủ nhất quán. Nhóm yêu cầu tạo thêm dashboard “tất cả lỗi của checkout”.

### Nhiệm vụ

1. **Phân loại câu hỏi.** Xác định phần nào nên tìm trong Explore trước (định nghĩa lỗi, nhãn, đơn vị, phạm vi, nguồn, retention) và phần nào là nhu cầu dashboard định kỳ (5xx ratio, throughput, p95).
2. **Khám phá metric.** Dùng `up` và metric request thực tế để kiểm tra dữ liệu; chạy tử/mẫu của 5xx ratio riêng trong Explore. Giải thích tại sao cần cùng điểm đo và không được hiểu `No data` là 0%.
3. **Khóa thời gian.** Chọn absolute time range 15 phút trước và 15 phút sau mốc spike; ghi timestamp kèm timezone, rồi thử đối chiếu các nguồn.
4. **Khoanh vùng.** Nếu metric có `route`, chạy query breakdown để tìm route ảnh hưởng; phân biệt **5xx requests/s** và **5xx ratio**.
5. **Khám phá logs.** Tìm raw log của checkout, xác định đúng stream labels và trường JSON. Chỉ rõ `trace_id` có tồn tại không, có log bị lọc hay đến muộn không.
6. **Mở traces.** Từ log có trace ID, thử tìm trace trong Tempo; ghi lại các span chậm hoặc lỗi, đồng thời nêu hai lý do một trace có thể không tìm thấy.
7. **Đề xuất drilldown.** Vẽ đường đi Dashboard 5xx → Explore theo route → Loki logs → Tempo trace. Liệt kê thời gian, service và trace ID phải được giữ.
8. **Chọn panel production.** Đề xuất tối đa bốn panel thật sự hữu ích lâu dài, ghi query, unit, nhãn, thời gian, refresh và cách xử lý No data.
9. **Đưa bằng chứng.** Viết một đoạn kết luận phân biệt quan sát trực tiếp, giả thuyết, điều chưa kiểm chứng và bước tiếp theo; không kết luận nguyên nhân chỉ từ việc hai đường tăng cùng lúc.

### Tiêu chí đánh giá

| Năng lực | Dấu hiệu đạt |
|---|---|
| Quyết định công cụ | Phân biệt rõ khám phá bất định và quan sát lặp lại |
| Tính đúng dữ liệu | Kiểm tra nguồn, nhãn, thời gian, unit, tử/mẫu, coverage |
| Khả năng drilldown | Duy trì context để chuyển metrics → logs → traces |
| Chất lượng kết luận | Không nhầm tương quan với nguyên nhân; nêu sampling/retention |
| Tính vận hành | Chỉ đưa query ổn định vào dashboard, có description/links/quyền |

## 12. Ghi nhớ

Hãy **Explore trước khi tạo dashboard** khi chưa chắc metric có tồn tại, nhãn/đơn vị chưa rõ, truy vấn phức tạp chưa được xác minh, tín hiệu mâu thuẫn hoặc cần điều tra một sự cố mới. Trong Explore, bắt đầu bằng câu hỏi, chọn đúng nguồn và thời gian, truy vấn tối thiểu, mở rộng bộ lọc từng bước, rồi đối chiếu metrics–logs–traces. Khi phép đo đã ổn định và có giá trị giám sát lặp lại, chuyển nó thành panel với đơn vị, ngữ cảnh, giới hạn và quyền truy cập rõ ràng. **Drilldown** giúp đi sâu từ chỉ số tổng hợp đến sự kiện và request cụ thể; **dashboard** giữ góc nhìn lâu dài; **Explore** là nơi kiểm chứng câu trả lời và tìm ra câu hỏi tiếp theo.
