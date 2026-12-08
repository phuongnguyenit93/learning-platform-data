# Kiểm thử các trạng thái bình thường, lỗi, dữ liệu thưa và không có dữ liệu

## 1. Một dashboard có thể trông “xanh” trong khi hệ thống đang mất telemetry

Trong ca trực, một dashboard Grafana theo dõi Checkout hiển thị:

- Panel HTTP 5xx màu xanh với giá trị `0`;
- Panel latency không có đường dữ liệu;
- Panel Logs hiện `No data`;
- Panel Trace search trả về bảng rỗng;
- Một panel khác báo `Query failed: context deadline exceeded`.

Người trực có thể hiểu nhầm rằng dịch vụ đang khỏe vì không thấy lỗi. Thực tế có thể là datasource mất kết nối, metric không được scrape, logs không được ingest, trace bị sampling hoặc query chọn sai time range.

Các trạng thái này **không tương đương**:

- **Bình thường:** có dữ liệu hợp lệ, đúng phạm vi và nằm trong kỳ vọng;
- **Zero:** query trả về giá trị số 0 có ý nghĩa;
- **Dữ liệu thưa (sparse):** có một số điểm đo nhưng giữa chúng có khoảng trống;
- **Không có dữ liệu (No data):** query chạy thành công nhưng không trả về series, rows, logs hoặc traces;
- **Null/missing sample:** field hoặc điểm không có giá trị tại một vị trí cụ thể;
- **Lỗi truy vấn (Error):** query hoặc quá trình đánh giá thất bại;
- **Dữ liệu cũ (stale):** có kết quả nhưng timestamp/sample age không đáp ứng yêu cầu;
- **Chưa kiểm thử (Not tested):** chưa có bằng chứng để kết luận.

Bài học thuộc chương **Chẩn đoán và kiểm thử** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Grafana được dùng để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Mục tiêu là thiết kế và kiểm thử dashboard trong **trạng thái bình thường, lỗi, dữ liệu thưa và không có dữ liệu**, biết cách tái hiện từng trạng thái, phân loại nguyên nhân và xác minh kết quả dưới góc nhìn người vận hành.

> **Nguyên tắc:** Một panel chỉ được đánh giá là bình thường khi dữ liệu có mặt, đúng thời gian, đúng nguồn, đúng service/tenant, đúng ngữ nghĩa và đủ mới. **Không có dữ liệu không đồng nghĩa với không có lỗi.**

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt zero, empty result, null, sparse series, stale data và query error.
2. Xây dựng ma trận test cho từng trạng thái và từng datasource.
3. Dùng Grafana TestData hoặc synthetic telemetry để mô phỏng tình huống mà không gây lỗi trên production.
4. Dùng Query Inspector/Panel Inspector và Explore để xem request, response, data frames, thời gian và lỗi.
5. Kiểm tra PromQL để phát hiện series vắng mặt, metric không được scrape hoặc filter sai.
6. Chẩn đoán Loki empty results theo stream labels, time range, retention và ingestion pipeline.
7. Chẩn đoán Tempo trace không tìm thấy do trace ID, sampling, retention, time range hoặc ingestion.
8. Kiểm tra ảnh hưởng của variables, dashboard time range, transformations và field options tới trạng thái hiển thị.
9. Thiết kế visualization không che giấu khoảng trống, dữ liệu cũ hoặc lỗi nguồn.
10. Phân biệt trạng thái của panel với trạng thái của Grafana Alerting.
11. Ghi bằng chứng kiểm thử và xác nhận kết quả bằng đúng role người nhận.
12. Xây dựng regression checklist cho thay đổi query, datasource, labels, retention và instrumentation.

## 2. Mô hình trạng thái: dữ liệu và lỗi là hai trục khác nhau

### 2.1. Bảng phân loại trạng thái

| Trạng thái | Query có thực thi thành công? | Kết quả | Ý nghĩa |
|---|---|---|---|
| **Normal / có dữ liệu** | Có | Có điểm/rows/logs/traces đúng kỳ vọng | Có thể đánh giá hệ thống theo metric |
| **Zero** | Có | Một hoặc nhiều giá trị số bằng 0 | Giá trị đo được bằng 0, không phải empty |
| **Sparse** | Có | Có một số điểm, giữa các điểm có gap | Telemetry không liên tục hoặc event-based |
| **No data / empty** | Có | Không có datapoints/series/rows | Không đủ bằng chứng về trạng thái hệ thống |
| **Null / missing field** | Có | Một field hoặc vị trí không có value | Có thể do dữ liệu thiếu hoặc phép biến đổi |
| **Stale** | Có | Có kết quả nhưng quá cũ | Dữ liệu không đủ mới cho quyết định |
| **Error** | Không | Query lỗi, timeout, 401/403/5xx hoặc lỗi plugin | Không lấy được kết quả hợp lệ |
| **Not tested** | Chưa xác định | Chưa có kết quả thử | Không được coi là PASS hoặc Normal |

### 2.2. Sơ đồ quyết định đầu tiên

```mermaid
flowchart TD
    A[Chạy query]
    B{Query thực thi thành công?}
    C[Error: auth, network, syntax, timeout]
    D{Có kết quả?}
    E[No data: time, labels, ingestion, retention]
    F{Timestamp/sample đủ mới?}
    G[Stale: xác minh freshness và pipeline]
    H{Có khoảng trống đáng kể?}
    I[Sparse: xác minh chu kỳ phát sinh và scrape]
    J{Giá trị có bằng 0?}
    K[Zero: kiểm tra ý nghĩa và denominator]
    L[Normal: đối chiếu expected range]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Có| I
    H -->|Không| J
    J -->|Có| K
    J -->|Không| L
```

Đây là trình tự phân loại thực dụng, không phải mọi panel có đủ metadata để tự nhận diện tất cả trạng thái. Người thiết kế phải xác định **ngưỡng stale, gap và expected range** theo loại dữ liệu.

### 2.3. Hai trục cần kiểm tra song song

**Trục A – Tính hợp lệ của phép đo:**

- Query có đúng metric/label/aggregation không?
- Kết quả có đúng đơn vị, population và time range không?
- Có mẫu số/denominator hợp lệ không?
- Có bị biến đổi thành zero/null/empty không?

**Trục B – Sức khỏe của đường telemetry:**

- Application có phát metric/log/trace không?
- Collector/agent có scrape/receive không?
- Exporter/Alloy/OpenTelemetry Collector có lỗi không?
- Backend có ingest và lưu dữ liệu không?
- Grafana có kết nối và đủ quyền truy vấn không?

Ví dụ: query error ratio trả 0% nhưng scrape target mất kết nối. Đây không phải trạng thái khỏe; đó là **không có bằng chứng cập nhật**. Dashboard cần panel freshness/telemetry health để phát hiện tình huống này.

## 3. Xây dựng bộ test có kiểm soát

### 3.1. Chọn môi trường và danh tính

Thử nghiệm nên chạy trên:

- Grafana lab/staging hoặc folder test đã được cấp;
- Datasource test riêng hoặc dữ liệu synthetic có thể xóa;
- Viewer/Editor test identities tương đương người dùng thực;
- Khoảng thời gian và timezone đã xác định;
- Dashboard UID/variable values đã ghi rõ;
- Backend có thể quan sát trạng thái ingestion và query.

Không cố tình làm Prometheus, Loki, Tempo production mất kết nối hoặc ngừng ingest để tạo screenshot. Không xóa metric/log/trace thật và không dùng tenant ngoài quyền.

### 3.2. Dùng Grafana TestData datasource

Grafana có **TestData datasource** tích hợp để tạo dữ liệu thử mà không cần backend telemetry bên ngoài. Những scenario hữu ích:

| Scenario | Dùng để kiểm thử |
|---|---|
| **Random Walk** | Dữ liệu time series bình thường, thay đổi liên tục |
| **No Data Points** | Query thành công nhưng trả về rỗng |
| **Datapoints Outside Range** | Có điểm đo nhưng nằm ngoài dashboard time range |
| **CSV Content / CSV Metric Values** | Bộ dữ liệu xác định, có thể kiểm thử zero, null và nhiều series |
| **Annotations** | Mốc sự kiện trên time series |
| **Logs** (nếu scenario/version hỗ trợ) | Cách trình bày log line và timestamp |
| **Error scenario** (nếu có trong phiên bản) | Trạng thái lỗi của panel/query |

Tên scenario và input có thể khác theo Grafana version. Mở query editor, chọn scenario có sẵn và đọc mô tả trước khi dùng; không giả định mọi phiên bản có cùng danh sách.

### 3.3. Bộ dữ liệu synthetic nên có giá trị biết trước

Ví dụ CSV đơn giản cho test panel:

```csv
time,value
2026-12-08T09:00:00Z,0
2026-12-08T09:01:00Z,2
2026-12-08T09:02:00Z,0
2026-12-08T09:10:00Z,5
```

Bộ dữ liệu này có:

- Giá trị zero thực ở 09:00 và 09:02;
- Một điểm 2 ở 09:01;
- Gap từ 09:02 tới 09:10;
- Một điểm 5 ở 09:10.

Dùng nó để kiểm tra việc nối đường, null handling, tooltip, điểm dữ liệu và cách dashboard biểu diễn gap. Timestamp chỉ là dữ liệu lab minh họa; thay bằng thời gian test phù hợp khi chạy.

### 3.4. Chuẩn bị expected results trước khi chạy

| Test ID | Scenario | Expected result | Pass criteria |
|---|---|---|---|
| T-N01 | Random Walk | Có series và điểm dữ liệu | Đúng time range, render bình thường |
| T-Z01 | CSV có value 0 | Hiện giá trị 0 | Không đổi zero thành No data |
| T-S01 | CSV có khoảng trống | Gap được thể hiện đúng | Không nối gây hiểu nhầm |
| T-E01 | No Data Points | Không có datapoints | Hiển thị No data/empty đúng thiết kế |
| T-R01 | Datapoints Outside Range | Query rỗng trong range hiện tại | Chẩn đoán time range, không kết luận service down |
| T-Q01 | Query sai syntax | Error có thể nhận diện | Không hiển thị như zero/healthy |
| T-D01 | Datasource unreachable trong lab | Connection error/timeout | Error được phân biệt với empty result |
| T-F01 | Dữ liệu có timestamp cũ | Stale theo freshness budget | Hiển thị cảnh báo stale |

### 3.5. Ghi context cho mỗi test

Mỗi lần chạy cần ghi:

- Grafana version/edition;
- Dashboard UID, panel ID và datasource UID;
- Query và variables đã chọn;
- Time range/timezone;
- Scenario hoặc test dataset;
- User role;
- Expected vs observed;
- Query Inspector stats/error;
- Thời điểm thực hiện và người kiểm tra.

Không lưu token, cookie, password hoặc raw customer data vào evidence. Nếu cần ảnh chụp, che dữ liệu nhạy cảm.

## 4. Kiểm tra panel và Query Inspector

### 4.1. Đừng bắt đầu bằng việc đổi visualization

Khi panel hiển thị sai hoặc rỗng, kiểm tra theo thứ tự:

1. Panel có đang chọn đúng datasource không?
2. Query có chạy và trả response không?
3. Query dùng đúng time range, step/interval và variables không?
4. Raw response có dữ liệu hay empty?
5. Transformations có loại bỏ hoặc thay đổi dữ liệu không?
6. Field config, units, thresholds, value mappings có che kết quả không?
7. Visualization có hỗ trợ kiểu data frame trả về không?

Một panel có thể rỗng vì query trả empty, transformation lọc hết rows, hoặc visualization không hiểu data frame. Các nguyên nhân này cần cách xử lý khác nhau.

### 4.2. Query Inspector trong panel và Explore

Query Inspector giúp xem request/response và thống kê của query:

- **Stats:** thời gian query, thời gian xử lý, lượng dữ liệu/rows/series;
- **Query:** request/response thô và thời điểm Grafana gửi query;
- **JSON:** JSON kết quả và cấu trúc data frame;
- **Data:** dữ liệu raw, có thể kiểm tra/download nếu được phép;
- **Error:** chỉ xuất hiện khi query có lỗi.

Các tab có thể khác đôi chút theo context/version. Query Inspector không phải công cụ để bỏ qua quyền truy cập: chỉ inspect/export dữ liệu mà role được phép xem.

### 4.3. Quy trình mở Inspector

1. Mở dashboard và chọn panel cần kiểm tra.
2. Mở Edit hoặc menu Inspect tùy phiên bản.
3. Chạy lại query trong điều kiện đã ghi.
4. Mở Query Inspector.
5. Đọc tab Stats để biết thời gian/rows/data volume.
6. Đọc Query để xem request và response.
7. Đọc JSON/Data để xác định raw response có dữ liệu không.
8. Đọc Error nếu có.
9. So raw result với dữ liệu sau transformations và visualization.

### 4.4. Raw response và rendered panel

| Raw query result | Sau transformation | Panel hiển thị | Hướng chẩn đoán |
|---|---|---|---|
| Có rows | Còn rows | Có dữ liệu | Đối chiếu semantics/unit |
| Có rows | 0 rows | No data | Transformation/filter đã loại hết |
| Có series | Có series | Blank | Field mapping, axis, time field, panel config |
| Empty | Empty | No data | Query, time range, datasource, labels |
| Error | Không có data frame hợp lệ | Error | Syntax/auth/network/timeout/backend |
| Có điểm cũ | Có điểm cũ | Có đường | Freshness/staleness cần đánh giá |

### 4.5. Query response không có dữ liệu khác với query lỗi

**Empty response** có thể là kết quả hợp lệ của query không match dữ liệu. **Error response** cho biết query không thực thi thành công. Không chuyển Error thành 0 bằng value mapping hoặc transformation; điều đó biến lỗi quan sát thành trạng thái khỏe giả.

## 5. Kiểm thử trạng thái bình thường (Normal)

### 5.1. Normal phải có expected range

Không thể kết luận “bình thường” chỉ vì panel có một đường hoặc một số xanh. Mỗi panel quan trọng nên xác định:

- Metric/log/trace đang trả lời câu hỏi gì;
- Service, environment, tenant và population;
- Unit và cách tính;
- Khoảng giá trị kỳ vọng hoặc SLO;
- Time range và sample freshness;
- Tần suất scrape/ingestion;
- Khi không có traffic thì kết quả nên là gì.

Ví dụ: error ratio 0% chỉ có ý nghĩa khi có request population và query tính được numerator/denominator đúng. Nếu không có request, ratio có thể undefined/No data chứ không mặc định là 0%.

### 5.2. Kiểm tra normal cho Metrics

Ví dụ query request rate:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
```

Kiểm tra:

1. Metric `http_requests_total` có đúng là counter?
2. Labels service/environment có tồn tại và đúng giá trị?
3. Query range có đủ sample cho `rate()`?
4. Có series từ các instance dự kiến?
5. Kết quả có đúng requests/second?
6. Tổng traffic có hợp lý với dữ liệu độc lập?
7. Khi chọn service khác, panel có đổi đúng?

### 5.3. Kiểm tra normal cho Logs

Ví dụ LogQL:

```logql
{service_name="checkout", environment="production"}
```

Kỳ vọng:

- Có stream phù hợp;
- Timestamp trong time range;
- Log line được parse và hiển thị đúng;
- Volume graph và log rows có quan hệ hợp lý;
- Có thể lọc theo severity/trace ID khi field tồn tại;
- Data links giữ đúng service/time/trace context.

### 5.4. Kiểm tra normal cho Traces

Với Tempo, chọn một trace ID test đã biết:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
```

Đây là trace ID ví dụ theo định dạng W3C Trace Context; chỉ dùng khi trace đã được ingest vào test backend. Kỳ vọng:

- Trace được tìm thấy trong phạm vi thời gian và tenant;
- Trace ID đầy đủ;
- Root span và child spans có quan hệ đúng;
- Service/resource/span attributes hiển thị;
- Duration và timestamp hợp lý;
- Link từ logs/exemplars tới trace hoạt động.

### 5.5. Kiểm tra normal bằng đối chiếu độc lập

Không chỉ so một panel với chính query của nó. Dùng một nguồn xác minh độc lập:

- Prometheus query với expression browser hoặc API trong quyền được cấp;
- LogCLI hoặc Loki query test;
- Trace ID fixture được xác nhận;
- Service health endpoint hoặc test transaction;
- Deploy event/annotation đã biết.

Nếu hai nguồn có định nghĩa khác nhau, ghi rõ sự khác biệt trước khi so số.

## 6. Kiểm thử giá trị zero (0) và trạng thái không có dữ liệu

### 6.1. Zero là một giá trị thực

| Kết quả | Ý nghĩa |
|---|---|
| `http_5xx_total = 0` | Có series và counter value bằng 0 |
| Error ratio = `0%` với request denominator > 0 | Đã quan sát requests và không có lỗi trong population |
| Query trả empty vector | Không có series nào khớp |
| Panel có null field | Field tồn tại nhưng không có value tại một vị trí |
| Query timeout | Không có kết quả hợp lệ do lỗi thực thi |

Các trạng thái không thể thay thế lẫn nhau.

### 6.2. PromQL: series vắng mặt khác với series bằng 0

Prometheus `absent()` trả về vector một phần tử có giá trị 1 nếu input vector không có phần tử; nếu có bất kỳ phần tử nào thì trả empty vector. `absent_over_time()` áp dụng cho range vector trong một khoảng thời gian.

Ví dụ metric không xuất hiện:

```promql
absent(up{job="checkout"})
```

Nếu không có series `up{job="checkout"}`, kết quả có thể là một sample giá trị 1. Nếu series có mặt với value 0, `absent()` trả empty vector vì series tồn tại.

Ví dụ phát hiện metric vắng mặt liên tục:

```promql
absent_over_time(
  http_requests_total{
    service="checkout",
    environment="production"
  }[10m]
)
```

Đây là cách phát hiện series không có sample trong cửa sổ 10 phút. Cần chọn labels cụ thể và hiểu cardinality; không dùng `absent()` với selector quá rộng rồi suy ra toàn bộ service đã ngừng.

### 6.3. Không tự động dùng `or vector(0)` cho mọi query

Ví dụ:

```promql
sum(rate(http_requests_total{status_code=~"5.."}[5m]))
or vector(0)
```

Có thể hữu ích để hiển thị zero khi không có series lỗi, nhưng cũng có thể che việc **toàn bộ telemetry mất**. Nếu metric tổng requests cũng biến mất, zero lỗi không chứng minh hệ thống khỏe.

Thiết kế tốt hơn là kiểm tra song song:

- Error count/ratio;
- Total request volume;
- `up`/scrape health hoặc telemetry heartbeat;
- Freshness của sample;
- Trạng thái query.

Chỉ hiển thị 0% khi denominator và telemetry health đủ tin cậy.

### 6.4. Kiểm thử zero và empty riêng biệt

| Test | Input | Expected |
|---|---|---|
| Z01 | Counter có series value 0 | Hiển thị số 0 |
| Z02 | Error counter tồn tại nhưng rate = 0 | Hiển thị 0 lỗi/s |
| Z03 | Error series không tồn tại nhưng total requests tồn tại | Có thể hiển thị 0 lỗi theo policy |
| N01 | Metric tổng requests không tồn tại | No data/telemetry warning |
| N02 | Selector không match label | Empty result, không phải zero |
| E01 | Query sai cú pháp | Error |

### 6.5. Unit và value mapping

Không dùng value mapping để biến `null`, `No data`, `N/A` hoặc lỗi thành `0`, `OK` hay `Healthy`. Value mappings chỉ định dạng/diễn giải giá trị thực; chúng không thay đổi tính đúng đắn của query. Với zero:

- Unit phải chính xác;
- Threshold phải dựa vào SLI/SLO;
- Tooltip phải cho biết sample/time;
- Panel description phải nêu population/denominator nếu cần.

## 7. Kiểm thử dữ liệu thưa (Sparse data)

### 7.1. Dữ liệu thưa là gì?

Dữ liệu thưa có một số điểm nhưng không liên tục. Tình huống thường gặp:

- Metric chỉ phát khi có event;
- Batch job chạy mỗi giờ;
- Log chỉ xuất hiện khi có lỗi;
- Traces được sampling;
- Scrape interval dài;
- Collector mất kết nối tạm thời;
- Label mới chỉ xuất hiện sau một deploy.

Dữ liệu thưa không tự động là lỗi. Cần biết **chu kỳ phát sinh dự kiến** và **khoảng trống tối đa có thể chấp nhận**.

### 7.2. Nối đường có thể tạo ấn tượng sai

Grafana time series có thể nối đường giữa các điểm tùy cấu hình null handling. Với event-based metrics, đường nối có thể khiến người xem nghĩ dữ liệu được quan sát liên tục trong khoảng trống.

Kiểm tra:

- Null value mode: connected, null hoặc null as zero tùy visualization/version;
- Point visibility;
- Tooltip và timestamp;
- Min interval/step;
- Dashboard range;
- Scrape/ingestion interval.

Nếu cần biểu diễn gap, cấu hình null handling phù hợp và thử trên synthetic data có khoảng trống rõ.

### 7.3. Kiểm thử khoảng trống có chủ ý

Với bộ CSV trong mục 3:

1. Mở panel ở range bao phủ 09:00–09:10;
2. Xác nhận hai điểm zero hiển thị như zero;
3. Xác nhận khoảng trống 09:02–09:10 không bị tô thành zero;
4. Chuyển null mode và quan sát khác biệt;
5. Bật point markers để xác định thời điểm thực có sample;
6. Xác nhận tooltip không tạo sample giả giữa các điểm;
7. Ghi lại mode được chọn và lý do.

### 7.4. Dữ liệu thưa trong Prometheus

Prometheus instant vector selector chỉ trả series nếu sample mới nhất nằm trong lookback period. Khi sample quá cũ, series có thể biến mất khỏi kết quả instant query; điều này không giống giá trị 0.

Với range query, kết quả phụ thuộc step và sample range. Kiểm tra:

- Scrape interval;
- Staleness markers/lookback behavior;
- Missing scrape target;
- `rate()` window có đủ samples không;
- Min step/Max data points;
- Query time range.

Không khắc phục bằng cách tăng lookback hoặc dùng `or vector(0)` nếu nguyên nhân là scrape pipeline mất dữ liệu.

### 7.5. Event-based metric và counter

Metric chỉ tăng khi có event có thể không phát sample mới khi không có event. Phân biệt:

- “Không có event” là trạng thái bình thường theo nghiệp vụ;
- “Exporter không gửi sample” là vấn đề telemetry;
- “Series bị stale” là vấn đề freshness;
- “Query selector không match” là vấn đề filter/label.

Thiết kế heartbeat hoặc metric scrape health riêng để biết nguồn có còn sống.

## 8. Kiểm thử lỗi truy vấn (Error)

### 8.1. Các nhóm lỗi thường gặp

| Nhóm | Ví dụ | Dấu hiệu |
|---|---|---|
| Syntax | PromQL/LogQL/TraceQL sai | Parse error/400 |
| Datasource unavailable | Backend down, network refused | Timeout/connection refused |
| Authentication | Credential hết hạn | 401 |
| Authorization | Không có quyền query/tenant | 403/access denied |
| Query limits | Quá nhiều series/bytes/concurrency | 429/limit exceeded |
| Query timeout | Range quá rộng/query nặng | Deadline exceeded/timeout |
| Plugin/data frame | Plugin lỗi hoặc response schema không đúng | Panel error/invalid data |
| Transformations | Join/reduce/field reference sai | Không render hoặc kết quả sai |
| TLS/DNS | Certificate/hostname/DNS lỗi | TLS handshake/x509/resolve |

### 8.2. Phân biệt lỗi query với lỗi visualization

Nếu raw query response có dữ liệu nhưng panel không render:

1. Xem Data/JSON trong Query Inspector;
2. Kiểm tra data frame có time field và value fields đúng;
3. Kiểm tra transformations;
4. Kiểm tra field overrides, units, thresholds;
5. Kiểm tra panel type có hỗ trợ dữ liệu trả về;
6. Đối chiếu với Table visualization tạm thời trong lab.

Nếu raw response rỗng, thay visualization không tạo được dữ liệu.

### 8.3. Bắt đầu bằng query đơn giản rồi tăng độ phức tạp

Đối với Loki:

```logql
{service_name="checkout"}
```

Sau khi xác nhận stream có dữ liệu, thêm filter:

```logql
{service_name="checkout"} |= "timeout"
```

Sau đó mới thêm parser/field filters:

```logql
{service_name="checkout"} |= "timeout" | json | level="error"
```

Nếu query đầu tiên đã rỗng, không tiếp tục thêm parser; hãy kiểm tra labels, time range và ingestion trước.

### 8.4. Kiểm thử lỗi có kiểm soát

Trong TestData/lab:

- Dùng query sai cú pháp để xác nhận panel Error;
- Dùng datasource test không tồn tại hoặc URL test không truy cập được nếu môi trường cho phép;
- Dùng role test không có query permission để xác nhận 403;
- Dùng query có giới hạn/timeout trong lab với ngưỡng an toàn;
- Không tắt backend production hoặc cố ý làm quá tải hệ thống thật.

### 8.5. Error không nên bị che thành trạng thái bình thường

Không:

- Map lỗi thành 0;
- Dùng fallback series khiến panel xanh khi datasource fail;
- Dùng `Keep last value` mà không hiển thị timestamp/freshness;
- Xóa error panel khỏi dashboard trong khi ca trực vẫn cần;
- Dùng threshold xanh cho empty result;
- Bỏ qua `Error` trong Alerting chỉ để giảm số notification.

## 9. Kiểm thử No data trong Prometheus

### 9.1. Nguyên nhân cần phân biệt

| Nguyên nhân | Kiểm tra |
|---|---|
| Time range không chứa sample | Mở rộng time range có kiểm soát |
| Metric name sai/đã đổi | Duyệt metric names hoặc query đơn giản |
| Label filter quá chặt | Bỏ từng matcher để tìm điều kiện loại series |
| Variable rỗng hoặc nội suy sai | Query Inspector → Query |
| Scrape target down | `up` và target health |
| Series stale/không có sample gần đây | Sample timestamp và scrape interval |
| Metric chưa từng được phát | Instrumentation/service code |
| Datasource/tenant sai | UID, endpoint, org/tenant |
| Query aggregation loại mất series | Thử query từng phần |

### 9.2. Ví dụ kiểm tra target scrape

```promql
up{job="checkout"}
```

Kết quả:

- `1`: target được scrape thành công ở sample gần nhất;
- `0`: target tồn tại nhưng scrape thất bại;
- Empty: không có series phù hợp, target/job có thể chưa được discover, label khác hoặc sample đã stale.

Không kết luận service khỏe chỉ từ `up=1`: điều đó chỉ xác nhận scrape target trả lời thành công, không xác nhận application logic hoặc SLI.

### 9.3. Kiểm tra metric không tồn tại

```promql
absent(http_requests_total{service="checkout"})
```

Nếu query trả vector có value 1, metric selector không có series tương ứng. Xem thêm:

- Có đổi metric name/version?
- Service có traffic và đã instrument?
- Label service có đổi từ `service` sang `service_name`?
- Metric chỉ được tạo sau request đầu tiên?
- Scrape target và exporter có còn?

## 10. Kiểm thử No data và empty result trong Loki

### 10.1. Nguyên nhân thường gặp

Một LogQL query chạy thành công nhưng trả empty có thể do:

- Stream selector không match labels;
- Time range không có log;
- Logs đã hết retention;
- Log ingestion bị ngừng hoặc chậm;
- Label schema thay đổi;
- Query filter loại hết log;
- Tenant header/scope không đúng.

### 10.2. Bắt đầu từ stream selector

Query đơn giản:

```logql
{service_name="checkout"}
```

Nếu có dữ liệu, thêm filter:

```logql
{service_name="checkout"} |= "error"
```

Sau đó mới thêm parser:

```logql
{service_name="checkout"} |= "error" | json | level="error"
```

Nếu selector cơ bản đã empty, kiểm tra stream labels bằng label browser hoặc truy vấn series/labels theo datasource hỗ trợ.

### 10.3. Kiểm tra ingestion

Với Loki, các metric hữu ích:

- `loki_discarded_samples_total` – số log samples bị loại theo reason;
- `loki_discarded_bytes_total` – lượng dữ liệu bị loại theo reason.

Xem label `reason` để phát hiện rate limit, validation hoặc các nguyên nhân discard. Nếu log cũ bị từ chối, kiểm tra timestamp, clock skew và giới hạn old-sample age.

### 10.4. Phân biệt No data với 400/429/500

| Kết quả | Diễn giải |
|---|---|
| HTTP 200, empty results | Query hợp lệ nhưng không có dòng log phù hợp |
| HTTP 400 | Query syntax, API mode hoặc required labels có thể sai |
| HTTP 401/403 | Auth/tenant/permission |
| HTTP 429 | Query/ingestion limit hoặc rate limit |
| HTTP 5xx | Backend/query/storage/internal error |
| Timeout | Query nặng, backend chậm hoặc network |

Mã HTTP cụ thể phụ thuộc lỗi và lớp trả response; đọc error body/logs thay vì chỉ dựa vào status.

## 11. Kiểm thử No data và missing trace trong Tempo

### 11.1. Vì sao trace không tìm thấy?

Một trace ID không có kết quả không tự chứng minh Tempo bị lỗi. Các nguyên nhân:

- Trace ID sai hoặc thiếu ký tự;
- Trace đã bị head/tail sampling loại bỏ;
- Trace không được ingest do collector/exporter lỗi;
- Trace nằm ngoài retention;
- Time range trong TraceID query quá hẹp;
- Tenant/datasource sai;
- Attribute name/value trong TraceQL không tồn tại;
- Trace search giới hạn bởi query parameters hoặc backend capacity.

### 11.2. Quy trình chẩn đoán

1. Xác nhận trace ID đầy đủ và định dạng hợp lệ.
2. Mở rộng time range trong giới hạn retention.
3. Kiểm tra đúng Tempo datasource và tenant.
4. Thử query rộng để xác nhận traces gần đây có được ingest:

```traceql
{ } | count() > 0
```

5. Nếu có traces nhưng không thấy ID cụ thể, kiểm tra sampling và ingestion pipeline.
6. Kiểm tra attributes và scope trong TraceQL; tên thuộc tính phân biệt chữ hoa/thường.
7. Xác nhận link từ Loki/Prometheus có truyền đúng trace ID/time context.

### 11.3. Trace không có span lỗi không đồng nghĩa không có lỗi hệ thống

Sampling có thể giữ hoặc loại traces theo policy. Một trace search rỗng không đại diện cho toàn bộ request population. Kết hợp:

- Metrics error rate và latency;
- Logs có trace IDs;
- Sampling configuration;
- Collector/exporter health;
- Tempo ingestion/search metrics.

### 11.4. Trace view và trace search là hai kiểu kiểm thử

| Kiểu | Điều cần kiểm tra |
|---|---|
| Trace ID lookup | Trace ID có được lưu và tìm thấy? |
| Search query | TraceQL attributes và filters có match? |
| Waterfall view | Span tree/timestamps/duration đúng? |
| Data link | Từ log/exemplar có mở đúng trace? |
| Retention | Trace còn trong khoảng lưu trữ? |
| Sampling | Có lý do hợp lệ khiến trace không tồn tại? |

## 12. Freshness, stale data và time range

### 12.1. No data không phải là dữ liệu cũ

- **No data:** không có kết quả;
- **Stale:** có kết quả nhưng quá cũ;
- **Sparse:** có một số điểm mới và một số khoảng trống;
- **Error:** không thể lấy kết quả hợp lệ.

Một panel hiển thị giá trị cuối cùng 30 phút trước có thể không rỗng, nhưng không đủ mới cho incident dashboard refresh mỗi 30 giây.

### 12.2. Hiển thị sample age

Nếu nguồn có timestamp, tính tuổi dữ liệu:

\[
\text{Sample age} = \text{now} - \text{timestamp cuối cùng}
\]

Đặt freshness budget theo loại panel. Ví dụ:

| Panel | Freshness budget minh họa | Khi vượt budget |
|---|---|---|
| Incident error rate | 30 giây | Stale / kiểm tra scrape |
| Request rate | 60 giây | Cảnh báo dữ liệu cũ |
| Capacity trend | 5 phút | Có thể chấp nhận tùy workload |
| Deployment history | Theo chu kỳ event | Kiểm tra nguồn event |
| Trace search | Theo ingestion/retention | Không suy từ trace rỗng |

Các con số chỉ dùng trong lab; production cần dựa trên scrape/ingestion delay và SLO thực.

### 12.3. Kiểm tra dashboard time range

Grafana hỗ trợ dashboard-wide time range và panel-specific time range. Kiểm tra:

- `from`/`to` có đúng không;
- Timezone browser/dashboard có làm lệch cách đọc?
- Panel có override time range hoặc time shift không?
- Query có dùng built-in variables `__from`, `__to` đúng format?
- Relative time range có bao phủ lúc xảy ra sự kiện?
- Logs/traces có ingestion delay hoặc clock skew?

### 12.4. Time range có thể làm variable trả rỗng

Variable query có thể refresh khi dashboard load hoặc khi time range thay đổi. Nếu variable phụ thuộc thời gian, range mới có thể trả danh sách trống; các panel dùng variable đó sẽ empty theo. Kiểm tra Preview values và query của variable trước khi kết luận datasource không có dữ liệu.

## 13. Kiểm thử Variables và Transformations

### 13.1. Variables

Với variables `service`, `environment`, `cluster`, `namespace`:

1. Xác nhận default value;
2. Preview values và kiểm tra danh sách trả về;
3. Chọn một giá trị đơn;
4. Chọn nhiều giá trị;
5. Chọn All;
6. Đổi time range;
7. Kiểm tra dependent variables;
8. Mở Query Inspector để xác nhận variable interpolation.

Variable rỗng có thể làm query selector không match hoặc tạo query không hợp lệ. Không dùng default value cố định để che một variable query đang lỗi.

### 13.2. Transformations

| Transformation | Lỗi cần thử |
|---|---|
| Reduce | Last/Mean/Max làm mất khoảng trống hoặc chọn sai thời điểm |
| Filter data by values | Lọc hết rows |
| Join by field | Join không có key hoặc key không khớp |
| Merge series/tables | Trộn series có labels khác nhau |
| Organize fields | Ẩn field quan trọng |
| Group by | Aggregation làm mất service/tenant dimension |
| Add field from calculation | Chia cho 0/null tạo NaN/empty |

Kiểm tra data frame trước và sau transformation. Nếu raw result có dữ liệu nhưng panel rỗng, tìm transformation đầu tiên làm mất rows/fields.

### 13.3. Field options và visualization

Thử:

- Unit và decimals;
- Min/Max;
- Thresholds;
- Value mappings;
- Null value mode;
- No value text;
- Tooltip/legend;
- Axis/scale;
- Field overrides.

Đảm bảo trạng thái Error/No data/Stale không bị trình bày như Healthy.

## 14. Kiểm thử Grafana Alerting: Normal, No Data và Error

### 14.1. Alert state không đồng nhất với panel state

Grafana Alerting có các trạng thái như:

| Alert state | Ý nghĩa |
|---|---|
| Normal | Không có điều kiện Alerting/Pending/No data/Error |
| Pending | Điều kiện đã xuất hiện nhưng pending period chưa hết |
| Alerting | Điều kiện vượt ngưỡng sau pending period |
| Recovering | Điều kiện đã hết nhưng còn trong keep-firing period |
| No Data | Query chạy thành công nhưng không trả datapoints hoặc all values null |
| Error | Query/evaluation gặp lỗi hoặc timeout |

No Data/Error special states được hỗ trợ cho **Grafana-managed alert rules**. Các nguồn alerting khác có thể có semantics khác.

### 14.2. No Data và Error là hai trường hợp riêng

- **No Data:** query thực thi thành công nhưng trả về không có điểm;
- **Error:** query không chạy thành công, timeout hoặc evaluation thất bại.

Grafana-managed alert rules có thể cấu hình cách xử lý No Data/Error: tạo state riêng, chuyển sang Alerting, chuyển Normal hoặc giữ last state. Không chọn Keep last state mà không có kiểm tra bổ sung về mất telemetry kéo dài.

### 14.3. Kiểm thử pending period và recovery

Với mỗi alert rule:

1. Dùng dữ liệu normal;
2. Tạo threshold breach có kiểm soát;
3. Kiểm tra Pending và thời gian chuyển Alerting;
4. Khôi phục giá trị normal;
5. Kiểm tra Recovering/keep firing nếu cấu hình;
6. Tạo No Data scenario;
7. Tạo Error scenario trong lab;
8. Xác minh notification và labels của alert.

Không gây lỗi trên production chỉ để kiểm tra alert lifecycle.

### 14.4. Không dùng dashboard thay thế alerting

Dashboard chỉ được xem khi có người mở/refresh. Alert rule được đánh giá theo lịch riêng. Một panel No data không tự tạo notification trừ khi có alert rule và cấu hình phù hợp.

## 15. Ma trận kiểm thử end-to-end cho Metrics, Logs và Traces

### 15.1. Ma trận trạng thái

| Trạng thái | Prometheus | Loki | Tempo | Kỳ vọng dashboard |
|---|---|---|---|---|
| Normal | Có series mới, query đúng | Có logs | Trace ID hợp lệ | Hiển thị dữ liệu đúng |
| Zero | Giá trị 0 có nghĩa | Không có dòng match theo nghiệp vụ | Có thể không có trace do sampling | Không nhầm zero với empty |
| Sparse | Series event-based/gap | Logs xuất hiện theo sự kiện | Một số traces được sampling | Hiển thị gap/freshness đúng |
| No data | Selector không có series | Empty stream/query | Không tìm thấy trace | Hiển thị No data và gợi ý chẩn đoán |
| Error | Timeout/syntax/auth | 400/429/5xx/auth | Query/connection error | Hiển thị Error, không Healthy |
| Stale | Sample quá cũ | Logs cũ hoặc ingestion delay | Trace ngoài thời gian kỳ vọng | Hiển thị freshness warning |

### 15.2. Luồng điều tra liên tín hiệu

```mermaid
flowchart LR
    A[Prometheus metrics]
    B[Grafana panel]
    C[Loki logs]
    D[Tempo trace]
    E[Root cause / runbook]
    A --> B --> C --> D --> E
    B -->|No data/error| F[Query Inspector]
    C -->|Empty/error| F
    D -->|Trace missing| F
```

Mỗi liên kết phải được thử bằng role người nhận. Nếu một nguồn không có dữ liệu, ghi rõ đó là expected sampling/retention hay lỗi telemetry.

### 15.3. Positive và negative tests

**Positive tests:**

- Query metrics có data đúng service/environment;
- Logs link trả đúng stream và time range;
- Trace link mở đúng trace ID;
- Viewer xem được dashboard và các nguồn được cấp;
- Variable filters hoạt động.

**Negative tests:**

- Query sai syntax phải báo Error;
- Datasource test unreachable phải báo lỗi;
- Viewer thiếu quyền phải nhận access denied;
- Selector ngoài scope không được trả data;
- Time range không có data phải được nhận diện là empty;
- No data không được map thành healthy zero.

Chỉ chạy negative tests trên test identities/datasets được phê duyệt.

## 16. Quy trình chẩn đoán có thứ tự

### 16.1. Bắt đầu từ quan sát, không sửa ngay

1. Ghi panel UID/ID, datasource, query và variables.
2. Ghi time range/timezone và thời điểm người dùng nhìn thấy lỗi.
3. Xác định kết quả là zero, empty, sparse, stale hay error.
4. Mở Query Inspector để xem request/response/stats.
5. Kiểm tra datasource Save & Test và quyền query.
6. Chạy query đơn giản nhất có thể trong Explore.
7. Kiểm tra telemetry pipeline và backend.
8. Kiểm tra transformations/field config.
9. Test bằng user role thực.
10. Chỉ sửa đúng lớp đã xác định và chạy regression tests.

### 16.2. Cây quyết định tổng quát

```mermaid
flowchart TD
    A[Panel có vấn đề]
    B{Có error response?}
    C[Kiểm tra auth/network/syntax/limits]
    D{Raw response có rows/series?}
    E[Kiểm tra query, time range, labels, tenant]
    F{Raw data đúng nhưng panel sai?}
    G[Kiểm tra transformations, fields, visualization]
    H{Dữ liệu đủ mới?}
    I[Kiểm tra ingestion/scrape/staleness]
    J[Đối chiếu SLI và expected range]
    A --> B
    B -->|Có| C
    B -->|Không| D
    D -->|Không| E
    D -->|Có| F
    F -->|Có| G
    F -->|Không| H
    H -->|Không| I
    H -->|Có| J
```

### 16.3. Mẫu test record

```text
Test ID:
Dashboard UID / Panel ID:
Grafana version:
Datasource UID / backend version:
User role:
Query:
Variables:
Time range / timezone:
Expected state:
Observed state:
Query Inspector evidence:
Backend / ingestion evidence:
Root cause:
Fix / owner:
Regression cases:
Final result: PASS / FAIL / BLOCKED / NOT TESTED
```

## 17. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Bước đầu tiên |
|---|---|---|
| Panel No data | Time range/selector/labels/retention | Query Inspector + query đơn giản |
| Panel Error | Syntax/auth/timeout/network/plugin | Error tab và datasource test |
| Panel zero bất thường | Counter thật bằng 0, empty bị map thành zero, denominator 0 | Kiểm tra raw response và denominator |
| Đường time series nối qua gap | Null mode/step/sparse samples | Bật points, xem raw timestamps |
| Giá trị không cập nhật | Stale scrape/ingestion/cache | Sample age và pipeline health |
| Variable dropdown rỗng | Variable query/time refresh/permissions | Preview values và Query Inspector |
| Loki query empty | Labels/time/retention/ingestion | Selector cơ bản, label browser |
| Loki 400 | LogQL syntax/required matchers | Simplify query |
| Loki 429 | Rate/query limit | Query range, volume, limits |
| Tempo trace missing | ID/sampling/retention/ingestion | Trace ID + broaden range + recent trace query |
| Tempo TraceQL empty | Attribute/scope/case-sensitive value | Search builder/attribute inspection |
| Viewer thấy No data nhưng Admin thấy data | Permission/tenant/identity | Test datasource grants và backend scope |
| Query chạy chậm | Range/cardinality/rows/series | Stats, reduce range, aggregate |
| Dashboard có data nhưng SLI sai | Wrong query semantics/units/aggregation | Compare với SLI definition |

## 18. Checklist nghiệm thu dashboard có trạng thái rõ ràng

### 18.1. Data states

- [ ] Normal có dữ liệu và expected range được xác định.
- [ ] Zero được kiểm thử riêng với empty result.
- [ ] Sparse data có gap và null behavior đúng.
- [ ] No data được mô phỏng bằng TestData hoặc test dataset.
- [ ] Error được mô phỏng an toàn.
- [ ] Stale data có freshness indicator.
- [ ] Không map No data/Error/null thành Healthy.

### 18.2. Datasource và query

- [ ] Datasource UID/endpoint/tenant đúng.
- [ ] Query syntax và semantics được xác minh.
- [ ] Query Inspector request/response đã được kiểm tra.
- [ ] Variables Single/Multi/All và dependent refresh hoạt động.
- [ ] Transformations không lọc mất rows/fields ngoài ý muốn.
- [ ] Time range/timezone/step/min interval phù hợp.
- [ ] Backend ingestion/scrape/retention được kiểm tra khi cần.

### 18.3. Correlation và quyền

- [ ] Metrics → Logs → Traces links hoạt động.
- [ ] Viewer/on-call mở được đúng nguồn và tenant.
- [ ] Negative scope tests được kiểm tra trong test environment.
- [ ] Explore/Inspect/export theo đúng policy.
- [ ] Raw data evidence đã được redacted.

### 18.4. Alerting và vận hành

- [ ] Alert Normal/Pending/Alerting/Recovering được thử.
- [ ] No Data và Error behavior được xác định.
- [ ] Có cách phát hiện telemetry pipeline mất dữ liệu.
- [ ] Dashboard description ghi rõ cách diễn giải No data/zero/stale.
- [ ] Có owner và runbook cho lỗi datasource/ingestion.

## 19. Bài thực hành: kiểm thử bốn trạng thái và điều tra một panel rỗng

### 19.1. Bối cảnh lab

Bạn nhận dashboard Checkout gồm:

- HTTP request rate và 5xx ratio từ Prometheus;
- Recent logs từ Loki;
- Trace lookup từ Tempo;
- Variables `service`, `environment`;
- Data links giữa metrics, logs và traces.

Người dùng báo “dashboard trống”. Bạn chưa biết đó là trạng thái bình thường, thiếu dữ liệu hay lỗi.

### Phần A — Chuẩn bị test

1. Tạo folder/dashboard test hoặc dùng dashboard lab được cấp.
2. Ghi Grafana version, UID, datasource UIDs và user role.
3. Thêm TestData datasource nếu lab cho phép.
4. Chọn Random Walk, No Data Points và Datapoints Outside Range.
5. Tạo CSV có zero và gap theo ví dụ mục 3.
6. Ghi expected result cho từng panel.

### Phần B — Kiểm thử Normal và Zero

7. Dùng Random Walk, xác nhận panel có data.
8. Dùng CSV có zero, xác nhận zero hiển thị đúng.
9. Tạo query PromQL trả 5xx ratio 0% khi denominator có traffic.
10. Đối chiếu total requests để chứng minh có population.
11. Ghi query, unit, threshold và timestamp.

### Phần C — Kiểm thử Sparse và No data

12. Dùng CSV có khoảng trống, kiểm tra null mode.
13. Bật point markers để phân biệt sample thực và đoạn nối.
14. Dùng No Data Points scenario.
15. Dùng Datapoints Outside Range scenario.
16. Đổi dashboard time range để kiểm tra dữ liệu nằm ngoài range.
17. Xác nhận No data không bị map thành 0/Healthy.

### Phần D — Kiểm thử Error

18. Tạo query syntax sai trong panel test.
19. Xác nhận Error hiển thị khác No data.
20. Dùng datasource test unreachable nếu môi trường hỗ trợ.
21. Dùng role test thiếu quyền để xác nhận access denied.
22. Dùng Query Inspector ghi request/response/error.

### Phần E — Điều tra Prometheus

23. Kiểm tra `up{job="checkout"}`.
24. Kiểm tra metric `http_requests_total`.
25. Dùng `absent()` để mô phỏng series không tồn tại.
26. Bỏ từng label matcher để tìm filter loại series.
27. So sample age với freshness budget.

### Phần F — Điều tra Loki

28. Chạy stream selector `{service_name="checkout"}`.
29. Thêm filter `|= "error"`.
30. Kiểm tra label browser/series và tenant.
31. Kiểm tra ingestion metrics `loki_discarded_samples_total`.
32. Kiểm tra retention và timestamp.
33. Dùng Query Inspector Stats để ghi bytes/chunks/time.

### Phần G — Điều tra Tempo

34. Dùng trace ID fixture hợp lệ.
35. Mở rộng time range.
36. Chạy `{ } | count() > 0` trong test environment.
37. Kiểm tra sampling và retention.
38. Kiểm tra link từ log `trace_id` sang Tempo.

### Phần H — Regression và báo cáo

39. Chạy lại bằng Viewer identity.
40. Kiểm tra variables Single/Multi/All.
41. Ghi PASS/FAIL/BLOCKED/NOT TESTED.
42. Viết root cause và fix đúng lớp.
43. Tạo checklist regression để tránh lặp lỗi.
44. Trình bày cách dashboard phân biệt Normal/Zero/Sparse/No data/Error/Stale.

### 19.2. Kết quả bàn giao

- Ma trận test trạng thái;
- Ảnh/snapshot đã redacted;
- Query Inspector evidence;
- Query/variables/time range đã thử;
- Root-cause report;
- Regression checklist;
- Gợi ý cải thiện panel No data/stale/error.

### 19.3. Rubric đánh giá

| Năng lực | Điểm | Tiêu chí |
|---|---:|---|
| Phân biệt trạng thái dữ liệu | 20 | Zero/empty/null/sparse/stale/error |
| TestData/synthetic data | 10 | Tái hiện an toàn, expected rõ |
| Query Inspector/Explore | 15 | Đọc request/response/stats/errors |
| Prometheus diagnostics | 15 | `up`, selectors, `absent`, sample age |
| Loki diagnostics | 10 | labels, time range, ingestion, retention |
| Tempo diagnostics | 10 | trace ID, sampling, retention, TraceQL |
| Alerting states | 10 | Normal/No Data/Error/pending/recovery |
| Evidence và regression | 10 | Có record, owner, test role |
| **Tổng** | **100** | Gợi ý đạt từ 80 và không có false-healthy critical |

## 20. Câu hỏi tự kiểm tra

1. Zero khác No data ở điểm nào?
2. Query thành công nhưng trả empty có phải Error không?
3. Null khác empty vector như thế nào?
4. Sparse series có thể bị hiểu nhầm ra sao khi Grafana nối đường?
5. Vì sao một panel 0% lỗi cần kiểm tra denominator?
6. `absent()` và `absent_over_time()` khác nhau thế nào?
7. Vì sao `or vector(0)` có thể che mất telemetry outage?
8. `up=1` chứng minh điều gì và không chứng minh điều gì?
9. Vì sao `up` empty khác `up=0`?
10. Những nguyên nhân nào khiến Loki query trả empty?
11. Làm sao phân biệt Loki empty result với HTTP 400/429/5xx?
12. Metric `loki_discarded_samples_total` giúp tìm lỗi nào?
13. Vì sao trace ID hợp lệ có thể không tìm thấy trong Tempo?
14. Sampling và retention ảnh hưởng trace search ra sao?
15. Query Inspector Stats/Query/JSON/Data/Error cung cấp gì?
16. Nếu raw data có rows nhưng panel rỗng, kiểm tra gì tiếp theo?
17. Vì sao phải kiểm tra transformations trước khi đổi visualization?
18. Variable query refresh theo time range có thể làm panel rỗng thế nào?
19. Stale data khác No data như thế nào?
20. Freshness budget nên được xác định dựa trên yếu tố nào?
21. Grafana Alerting No Data và Error khác nhau thế nào?
22. No Data/Error special states áp dụng cho loại alert rules nào?
23. Vì sao Keep last state có thể che một sự cố datasource kéo dài?
24. Làm sao mô phỏng No data an toàn?
25. Vì sao không nên làm backend production mất kết nối để thử Error?
26. Một panel No data có tự gửi alert không?
27. Vì sao cần thử Viewer role thay vì chỉ Admin?
28. Khi nào cần dùng TestData Random Walk và No Data Points?
29. Vì sao cần test Datapoints Outside Range?
30. Những bằng chứng nào đủ để kết luận dashboard đã phân biệt đúng các trạng thái?

**Gợi ý đáp án:** (1) zero là giá trị có thật, No data là không có điểm; (2) không; (3) null là thiếu value tại field/position, empty vector không có series; (4) tạo đường giả liên tục; (5) không traffic có thể không tính được ratio; (6) instant vs range; (7) metric vắng mặt bị hiển thị như zero; (8) scrape target trả lời, không chứng minh app khỏe; (9) empty không có series, 0 có series scrape fail; (10) labels/time/retention/ingestion/tenant; (11) status/error response; (12) discarded logs theo reason; (13) sampling, retention, ingestion, time range, tenant; (14) trace có thể bị loại hoặc hết hạn; (15) stats/request/response/data/error; (16) transformations, field config, visualization; (17) raw data có thể đã bị lọc; (18) variable rỗng kéo query empty; (19) stale có kết quả cũ; (20) scrape/ingest/SLO; (21) query empty vs evaluation fail; (22) Grafana-managed; (23) trạng thái cũ tiếp tục che mất lỗi; (24) TestData; (25) tránh ảnh hưởng thật; (26) không; (27) quyền khác; (28) normal vs empty; (29) test time range; (30) expected/observed, Inspector, timestamps, source/role và regression.

## 21. Ghi nhớ

**Kiểm thử các trạng thái bình thường, lỗi, dữ liệu thưa và không có dữ liệu** là yêu cầu cơ bản của dashboard vận hành. Hãy phân biệt **zero, empty, null, sparse, stale và error** trước khi kết luận về hệ thống. Query Inspector giúp xem request, response, data frame, thời gian và lỗi; Explore cho phép thu hẹp truy vấn theo từng datasource. Với Prometheus, kiểm tra series, labels, `up`, `absent()` và sample freshness. Với Loki, kiểm tra stream selector, time range, retention và ingestion/discard metrics. Với Tempo, xác minh trace ID, sampling, retention, tenant và time range.

Không dùng value mapping, transformations hoặc fallback zero để biến trạng thái thiếu dữ liệu thành Healthy. Kiểm thử bằng TestData/synthetic telemetry trong môi trường an toàn, lập expected results cho từng trạng thái, thử cả Viewer và alert lifecycle. Một dashboard đáng tin phải cho người trực biết **đang thấy số đo bình thường, một giá trị zero thật, dữ liệu thưa, dữ liệu cũ, không có dữ liệu hay một lỗi truy vấn** — và phải chỉ ra bước tiếp theo để chẩn đoán.

## 22. Tài liệu tham khảo chính thức

Các tài liệu sau được dùng để đối chiếu thao tác và semantics. Menu, tính năng và error messages có thể thay đổi theo Grafana/backend version:

1. [Grafana – Troubleshoot queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/troubleshoot-queries/)
2. [Grafana – Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
3. [Grafana – The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/)
4. [Grafana – Troubleshoot general data source issues](https://grafana.com/docs/grafana/latest/datasources/troubleshooting/)
5. [Grafana – No Data and Error states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/)
6. [Grafana – Troubleshoot dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/)
7. [Grafana Loki – Troubleshoot log queries](https://grafana.com/docs/loki/latest/query/troubleshoot-query/)
8. [Grafana Loki – Troubleshoot log ingestion](https://grafana.com/docs/loki/latest/operations/troubleshooting/troubleshoot-ingest/)
9. [Grafana Tempo – Troubleshoot data source issues](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/)
10. [Prometheus – Query functions: absent and absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
11. [Grafana – TestData data source](https://grafana.com/docs/grafana/latest/datasources/testdata/)

Khi áp dụng trong production, dùng tài liệu đúng version và xác nhận dữ liệu, quyền, retention cùng telemetry pipeline thực tế của tổ chức.
