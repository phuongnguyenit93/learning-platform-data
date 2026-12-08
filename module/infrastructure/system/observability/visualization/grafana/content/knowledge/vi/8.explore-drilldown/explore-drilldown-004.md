# Sử dụng lịch sử truy vấn và giữ bối cảnh điều tra

## 1. Khi điều tra sự cố, truy vấn đúng vẫn có thể dẫn đến kết luận sai

Giả sử lúc 14:10, người trực vận hành nhìn thấy tỷ lệ lỗi HTTP 5xx của dịch vụ `checkout` tăng. Họ mở **Explore** trong Grafana, thử một truy vấn PromQL, chuyển sang Loki để xem timeout, rồi theo một `trace_id` sang Tempo. Một giờ sau, đồng nghiệp tiếp quản và muốn tái hiện các bước vừa làm.

Nếu người đầu tiên chỉ nhắn “Mình đã thấy lỗi trên Grafana”, đồng nghiệp không biết:

- **Data source nào** đã được truy vấn: Prometheus production hay staging, Loki ở cụm nào, Tempo nào?
- **Khoảng thời gian thực tế** của sự cố là 14:00–14:20 hay “20 phút gần nhất” tính tại thời điểm đọc tin?
- **Nhãn và điều kiện lọc** là gì: `service=checkout`, `environment=prod`, `route=/checkout` hay mọi route?
- **Query phiên bản nào** tạo ra kết quả: sau khi thêm lọc `timeout`, hoặc trước đó?
- **Dấu vết liên quan** là dòng log và trace ID nào, có còn truy cập được sau thời hạn retention không?
- **Quan sát nào là bằng chứng**, và đâu mới là giả thuyết cần kiểm chứng?

**Query history (lịch sử truy vấn)** trong Grafana Explore giúp quay lại các câu truy vấn đã chạy. Nhưng lịch sử truy vấn chỉ là **một phần** của bối cảnh điều tra. Muốn điều tra có thể tái hiện, cần ghi rõ nguồn, thời gian, điều kiện truy vấn, kết quả, liên kết tín hiệu và quyết định tiếp theo.

Bài học nằm trong chương **Explore và Drilldown** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module sử dụng Grafana để thiết kế dashboard truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích, kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning trong quy trình phân tích sự cố.

Sau bài này, người học có thể dùng lịch sử truy vấn để tiếp tục điều tra, tái tạo một query trong đúng thời gian và nguồn, chuyển từ metrics sang logs/traces mà không mất ngữ cảnh, chia sẻ bằng chứng một cách có kiểm soát và phân biệt các cơ chế lưu/khôi phục truy vấn trong Grafana.

> **Nguyên tắc:** Truy vấn, thời gian, nguồn dữ liệu và phạm vi lọc hợp lại thành **bối cảnh điều tra**. Sao chép riêng câu lệnh thường chưa đủ để người khác thu được kết quả tương đương.

## 2. Query history, Explore và Drilldown phục vụ những việc gì?

**Explore** là không gian tương tác để thử, sửa và chạy truy vấn trong quá trình đặt câu hỏi. Dashboard là góc nhìn đã được thiết kế để theo dõi định kỳ; Explore phù hợp khi cần thu hẹp một giả thuyết: từ tỷ lệ lỗi tăng sang đúng service, route, log và trace liên quan.

**Query history** là chức năng xem lại những truy vấn đã thực hiện trong Explore, khi được hỗ trợ và bật trong môi trường Grafana. Giao diện có thể cho phép xem truy vấn trước đó, sử dụng lại trong editor, tìm kiếm/lọc hoặc đánh dấu những truy vấn quan trọng. **Tên mục, vị trí, cách lưu và những thao tác cụ thể phụ thuộc phiên bản Grafana, cấu hình và quyền truy cập.**

**Drilldown** mô tả hành trình đi từ bức tranh tổng quan tới đối tượng hẹp hơn. Tùy phiên bản và plugin, người dùng có thể thực hiện bằng data links, dashboard links, Explore, các trải nghiệm Metrics/Logs/Traces Drilldown hoặc các màn hình chuyên biệt tương ứng. Đích đến luôn cần giữ thông tin đủ để tiếp tục điều tra.

| Cơ chế | Nên dùng khi | Dữ liệu/bối cảnh thường cần giữ |
| --- | --- | --- |
| **Dashboard** | Theo dõi SLI/SLO và phát hiện bất thường | Dashboard UID, time range, variables, panel |
| **Explore query editor** | Thử giả thuyết hoặc đổi bộ lọc nhanh | Data source, query, time range, query options |
| **Query history** | Mở lại câu truy vấn đã chạy | Query và thông tin mà phiên bản thực sự lưu; kiểm tra lại thời gian |
| **Data link / dashboard link** | Chuyển từ biểu đồ sang góc nhìn chi tiết | Nhãn đối tượng, time range, trường được chọn |
| **Loki logs** | Xem sự kiện cụ thể | Timestamp, stream labels, message, `trace_id` nếu có |
| **Tempo trace** | Xem đường đi một yêu cầu | Trace ID, spans, service attributes, thời lượng |
| **Ghi chú sự cố / runbook** | Bàn giao, kiểm toán và tái hiện | Query, nguồn, mốc thời gian tuyệt đối, kết quả, giả thuyết |

### 2.1. Lịch sử truy vấn khác với lịch sử thay đổi dashboard

Ba loại “lịch sử” thường bị nhầm:

- **Query history:** ghi nhận những câu truy vấn từng được dùng trong Explore theo khả năng của hệ thống.
- **Dashboard version history:** theo dõi các bản dashboard đã lưu và thay đổi cấu hình, khi chức năng này được hỗ trợ/cho phép.
- **Browser history:** ghi nhận URL đã truy cập; có thể không lưu đủ trạng thái Explore, truy vấn hoặc quyền, và không phải bản ghi bằng chứng vận hành.

Một query đang nằm trong Query history **không chứng minh dashboard đã được lưu**, cũng không bảo đảm truy vấn đó luôn chạy được trong tương lai. Metric có thể đổi tên, dữ liệu quá cũ có thể bị retention xóa, quyền truy cập hoặc data source có thể thay đổi.

### 2.2. Thế nào là giữ bối cảnh thành công?

Một đồng nghiệp không có mặt trong ca trực vẫn có thể trả lời:

1. Dấu hiệu đầu tiên xuất hiện lúc nào và ảnh hưởng tới ai?
2. Những truy vấn nào đã chạy, với data source và bộ lọc nào?
3. Tại sao các kết quả đáng tin cậy: tên metric, mẫu số, labels, khoảng thời gian và đơn vị có đúng không?
4. Các log/trace nào củng cố hoặc bác bỏ giả thuyết?
5. Kết luận tạm thời và bước kiểm chứng tiếp theo là gì?

Nếu một mục chưa rõ, cần bổ sung thông tin đó vào ghi chú điều tra hoặc liên kết có thể mở được.

## 3. Bốn thành phần cốt lõi của bối cảnh truy vấn

Một câu PromQL như `sum(rate(http_requests_total[5m]))` cho biết cách tính, nhưng **không cho biết** mọi điều kiện tạo ra kết quả. Cần mô tả ít nhất bốn thành phần sau.

| Thành phần | Ví dụ cho checkout | Rủi ro khi bỏ sót |
| --- | --- | --- |
| **Nguồn dữ liệu** | Prometheus production, Loki production, Tempo production; UID nếu cần | Query cùng cú pháp được chạy trên nguồn khác |
| **Khoảng thời gian và timezone** | 2026-12-08 06:50–07:20 UTC, hiển thị 13:50–14:20 UTC+7 | “Last 30m” sẽ trượt theo thời điểm mở lại |
| **Điều kiện lọc/ngữ nghĩa** | `service=checkout`, `environment=prod`, `route=/checkout`, HTTP 5xx | Kết luận trên cả cụm bị gán cho một service hoặc ngược lại |
| **Kết quả và bằng chứng** | Error rate tăng; log timeout; trace ID liên quan | Không phân biệt được quan sát với giả thuyết |

Khi làm việc nhiều người, nên ghi thêm organization/folder hoặc tài khoản kiểm thử có quyền, **tên/UID của dashboard và panel gốc**, query options như step/interval, tình trạng sampling và retention nếu chúng ảnh hưởng kết quả.

### 3.1. Dùng mốc tuyệt đối để bàn giao

Ví dụ: tại 14:20, cả nhóm xem dashboard `Last 30 minutes`, tức khung 13:50–14:20. Đến 15:00, người khác bấm lại `Last 30 minutes` sẽ xem **14:30–15:00**, bỏ lỡ sự cố.

Hãy chuyển khoảng điều tra sang **From/To tuyệt đối** trước khi ghi bằng chứng hoặc chia sẻ liên kết tái hiện. Chú ý timezone của dashboard và tài khoản; 14:00 tại Việt Nam khác 14:00 UTC. Nên ghi **mốc UTC hoặc mốc ISO 8601 có offset**, cùng cách hiển thị tại địa phương.

Ví dụ một mốc có thể ghi trong runbook:

```text
Incident window:
  local: 2026-12-08 13:50–14:20 (Asia/Ho_Chi_Minh, UTC+07:00)
  UTC:   2026-12-08T06:50:00Z → 2026-12-08T07:20:00Z
Environment: prod
Service: checkout
```

Mốc này dùng để **minh họa**, không phải thời gian của một sự cố đã được xác nhận.

### 3.2. Định nghĩa phép đo và điều kiện lọc

Chẳng hạn, “error rate 3%” phải trả lời rõ:

- Lỗi là **HTTP 5xx**, HTTP 4xx, lỗi nghiệp vụ hay số log chứa từ `error`?
- Tử số và mẫu số có cùng dịch vụ, route, môi trường và thời gian không?
- Chỉ số là giá trị trung bình trong 5 phút, phân vị hay một giá trị tức thời?
- Tình trạng không có traffic được hiển thị ra sao?

Trong một ca điều tra, thay bộ lọc mà không ghi lý do dễ dẫn đến kết luận mâu thuẫn: tỷ lệ lỗi của `POST /checkout` không giống tỷ lệ lỗi của **toàn bộ API checkout**.

## 4. Làm việc với Query history trong Explore

### 4.1. Tạo một lịch sử truy vấn có thể dùng lại

Một quy trình thực hành an toàn:

1. Mở **Explore** trong Grafana và chọn data source cần truy vấn, ví dụ Prometheus production.
2. Chọn time range tương đối để theo dõi hiện tại, hoặc tuyệt đối nếu đang tái hiện một thời điểm đã biết.
3. Nhập truy vấn đầu tiên, chạy và xem kết quả. Ghi chú ngắn mục tiêu của truy vấn.
4. Thay đổi một yếu tố, chẳng hạn thêm bộ lọc `service="checkout"`, chạy lại.
5. Nếu có hỗ trợ, mở mục **Query history** (hoặc mục có tên tương ứng trong phiên bản đang dùng) để xem những truy vấn đã chạy.
6. Chọn lại truy vấn phù hợp, khôi phục vào editor hoặc chạy lại theo các điều khiển sẵn có. Kiểm tra **data source, time range và biến** trước khi so sánh kết quả.
7. Nếu phiên bản hỗ trợ đánh dấu/sao lưu truy vấn quan trọng, sử dụng chức năng đó; vẫn ghi bằng chứng vào nơi bàn giao theo quy trình nhóm.

**Không giả định** Query history luôn bật, có cùng giao diện hoặc cùng chính sách lưu ở mọi phiên bản. Một số môi trường có chính sách quyền/retention riêng hoặc không giữ các truy vấn đủ lâu. Khi không có Query history, lưu câu truy vấn, mốc tuyệt đối và nguồn dữ liệu vào ghi chú sự cố là phương án thay thế phù hợp.

### 4.2. Quay lại truy vấn cũ: những gì phải kiểm tra trước khi Run

Giả sử bạn tìm được truy vấn:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

Trước khi chạy lại, xác minh:

| Kiểm tra | Câu hỏi |
| --- | --- |
| **Data source** | Đây có đúng Prometheus production đã chạy lần trước? |
| **Time range** | Đang xem thời điểm sự cố, hay vô tình ở “Last 15 minutes” hiện tại? |
| **Nhãn** | Truy vấn đã lọc environment, cluster, route chưa? |
| **Query options** | Step, resolution hoặc cửa sổ `rate()` có làm số liệu khác đi? |
| **Dữ liệu gốc** | Metrics còn trong retention, tên metric và labels còn khớp? |
| **Bảo mật** | Query/log có vô tình chứa thông tin nhạy cảm khi chia sẻ? |

Query history có thể lưu **câu truy vấn**, nhưng chưa chắc là **bản snapshot hoàn chỉnh của kết quả, time range, biến hoặc cấu hình plugin**. Luôn quan sát lại những thông tin mà giao diện thực sự khôi phục.

### 4.3. Khi nào nên đánh dấu truy vấn quan trọng?

Trong một ca sự cố, nhiều truy vấn chỉ là thăm dò. Những truy vấn đáng lưu lại thường:

- Có phạm vi rõ ràng và kết quả kiểm chứng được.
- Phản ánh một SLI quan trọng: request rate, error rate, p95 latency.
- Đưa tới một phát hiện cụ thể, ví dụ lỗi chỉ tập trung ở `route="/checkout"`.
- Làm đường dẫn để tiếp tục điều tra, ví dụ một LogQL tìm timeout hoặc TraceQL lọc spans chậm.
- Có thể chạy lại nhờ biết data source, time range và tên/nhãn dữ liệu.

Đừng biến toàn bộ Query history thành một báo cáo không cấu trúc; chọn những query thực sự hỗ trợ chuỗi suy luận.

## 5. Ví dụ thực hành: khôi phục một giả thuyết từ Prometheus

**Tình huống giả định:** lúc 14:10, checkout có tỷ lệ lỗi 5xx cao. Nhóm cần xác định sự cố bắt đầu từ lúc nào, có ảnh hưởng traffic không, và có liên quan tới payment hay không. Môi trường có Prometheus, Loki, Tempo đã cấu hình trong Grafana.

Các ví dụ sử dụng metric giả định `http_requests_total` và nhãn `service`, `environment`, `status`. Tên metric/labels có thể khác ở lab; cần kiểm tra trong Explore trước khi sao chép.

### 5.1. Query M1 — thông lượng checkout

Trong Explore chọn Prometheus production, time range 13:50–14:20 theo giờ được ghi rõ:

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

Kết quả là **requests/s**. Nếu RPS ổn định nhưng p95 và tỷ lệ lỗi tăng, dữ liệu gợi ý vấn đề không chỉ do traffic tăng; chưa đủ để kết luận nguyên nhân gốc.

### 5.2. Query M2 — tỷ lệ HTTP 5xx

```promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Vì đã nhân 100, đơn vị cần là **Percent (0–100)**. Trong ca điều tra, ghi nhận **giá trị quan sát theo thời điểm**, phạm vi lọc, cùng tình trạng mẫu số. Không có traffic hoặc không có series lỗi có thể khiến kết quả thiếu/không xác định; không nên ép thành “0% lỗi” nếu chưa xác minh.

Nếu muốn so sánh trước và sau 14:00, hãy **giữ nguyên định nghĩa M2** và thay khoảng xem, thay vì vừa đổi công thức vừa đổi thời gian rồi kết luận sự cố đã cải thiện.

### 5.3. Query M3 — lỗi tập trung ở route nào?

```promql
100 *
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Query này yêu cầu nguồn có nhãn `route` nhất quán. Nó trả tỷ lệ theo route khi có series phù hợp, không phải số lượng request lỗi tuyệt đối. Một route có rất ít request có thể cho tỷ lệ dao động mạnh; nên đối chiếu thêm lưu lượng hoặc số mẫu.

**Dùng Query history như thế nào?** Sau khi chạy M1, M2, M3, người học mở lịch sử truy vấn để quay lại M2 nếu phát hiện M3 chưa phản ánh đúng route. Khi chạy lại, kiểm tra data source và time range vẫn giống nhau. Trong ghi chú sự cố, đặt nhãn dễ nhớ như “M2 — checkout 5xx (%) — prod — 13:50–14:20”.

### 5.4. Không thay kết luận chỉ vì giá trị mới khác

Nếu 20 phút sau bạn chạy lại M2 với `Last 30 minutes`, biểu đồ có thể khác vì khoảng xem đã trượt. Đây **không phải bằng chứng** M2 cũ sai. Để đánh giá một giả thuyết, cần chạy lại đúng time range, kiểm tra retention và dữ liệu đến trễ.

Trên hệ thống quan sát, dữ liệu metrics có thể được ingest muộn hoặc ghi lại do cơ chế của nguồn; kết quả lịch sử có thể khác đôi chút khi chạy lại. Ghi các khác biệt có ý nghĩa thay vì đòi hỏi mọi điểm phải giống tuyệt đối trong mọi thời điểm.

## 6. Drilldown sang Loki: giữ nhãn và thời gian

Khi metric lỗi tăng quanh 14:05, mục tiêu không còn là “bao nhiêu request lỗi” mà là **“Những sự kiện nào xuất hiện cùng thời điểm?”**.

### 6.1. Lọc logs theo cùng service/environment

Chọn data source Loki và giữ **cùng khoảng tuyệt đối** 13:50–14:20, sau đó thử:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Truy vấn tìm những dòng log trong các streams phù hợp nhãn có chứa chuỗi `timeout`. Nếu ứng dụng đặt nhãn `app` thay cho `service`, phải dùng nhãn thật ở Loki. **Không thể giả định bộ nhãn Prometheus tồn tại y hệt trong Loki.**

Với log JSON, một số field có thể được parse ngay khi truy vấn:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Ví dụ này giả định log là JSON hợp lệ và có field `level`. Đây là lọc trường do parse, không có nghĩa `level` luôn là nhãn index của Loki.

### 6.2. Ghi bối cảnh cho một dòng log quan trọng

Một log có thể gồm:

```json
{
  "timestamp": "2026-12-08T07:05:42.100Z",
  "service": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Đây là **ví dụ giả định**, không phải sự kiện có thật. Để người khác kiểm tra, cần ghi timestamp, nguồn Loki, bộ lọc và `trace_id` nếu được phép. Chỉ chụp mỗi thông báo “timeout” mà mất service và thời gian sẽ khiến chứng cứ khó tái sử dụng.

Nếu có nhiều log với cùng nội dung, không được kết luận rằng mỗi dòng tương đương một request lỗi. Log volume chịu ảnh hưởng chính sách ghi, batch ingest và cách ứng dụng xử lý ngoại lệ.

### 6.3. Khi nào mở Logs Drilldown, khi nào dùng Explore?

Trong những môi trường hỗ trợ trải nghiệm **Logs Drilldown** hoặc tiện ích tương đương, người học có thể khám phá nhãn và trường của log theo thao tác trực quan. **Explore** hữu ích khi cần chỉnh LogQL và kiểm chứng một selector cụ thể.

Dù dùng giao diện nào, vẫn cần giữ cùng **source, environment, service, time range và field quan trọng**. Tên tính năng và nút điều hướng phụ thuộc phiên bản Grafana và các plugin đã cài.

## 7. Từ Loki sang Tempo: giữ đúng trace ID

Nếu log có `trace_id` hợp lệ và Tempo đã lưu trace tương ứng, bạn có thể mở trace để xem đường đi của một request.

Có hai cách khởi đầu:

1. **Mở trực tiếp bằng trace ID** khi data link/derived field trong Grafana được cấu hình và người dùng có quyền.
2. **Tìm kiếm bằng TraceQL** trong Explore nếu nguồn Tempo và phiên bản hỗ trợ câu truy vấn.

Ví dụ TraceQL tìm spans của dịch vụ checkout có thời lượng lớn hơn 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Truy vấn này có phạm vi là **spans/traces phù hợp điều kiện**, không phải một phép tính p95 trên toàn bộ request. Có thể không trả kết quả nếu trace chưa được instrument đầy đủ, sampling loại bỏ request, hoặc dữ liệu đã hết retention. Không kết luận “không có giao dịch chậm” chỉ vì một TraceQL không ra trace.

### 7.1. Điều kiện để link log → trace có ích

- Ứng dụng hoặc logging pipeline phải ghi `trace_id` (và đôi khi `span_id`) đúng định dạng.
- Trong Loki, Grafana phải có cách trích xuất trường và cấu hình liên kết tới đúng Tempo data source.
- Trace cần tồn tại trong khoảng lưu trữ và người xem cần quyền tra cứu.
- Khi mở link, phải kiểm tra **trace ID hiển thị trùng với trace ID trong log**.
- Timestamp của trace và log cần được đối chiếu; có thể có lệch do đồng hồ hệ thống, ingest delay hoặc sampling.

**Trace là bằng chứng của một yêu cầu hoặc một tập spans**, không tự chứng minh toàn bộ traffic đều lỗi. Sau khi thấy span `payment` chậm, quay lại metrics của payment và các log liên quan để đánh giá quy mô ảnh hưởng.

### 7.2. Phân biệt “không tìm thấy trace” với “trace không tồn tại”

Một log có `trace_id` nhưng Tempo không trả trace có thể do: chọn nhầm Tempo data source, trace chưa được gửi đến Tempo, sampling, retention, thiếu quyền hoặc ID bị ghi sai. Cần kiểm tra từng lớp trước khi kết luận instrumentation không có tác dụng.

## 8. Data links và cách mang bối cảnh qua các nguồn

Không phải ai cũng mở trực tiếp Explore và tự gõ query. Một dashboard tốt cho phép **từ panel bất thường mở Explore với bộ lọc và khoảng thời gian phù hợp**, sau đó đi tiếp tới log/trace.

```mermaid
flowchart LR
    A["Dashboard metrics<br/>Checkout 5xx tăng"] -->|"service, environment, time"| B["Explore Prometheus<br/>Xác nhận xu hướng"]
    B -->|"bộ lọc và thời gian"| C["Explore Loki<br/>Tìm timeout"]
    C -->|"trace_id"| D["Explore Tempo<br/>Xem trace waterfall"]
    D -->|"Bằng chứng + giả thuyết"| E["Ghi chú sự cố<br/>Tái hiện và bàn giao"]
```

### 8.1. Những trường nên truyền

| Từ panel/log gốc | Đích nhận | Cần bảo toàn |
| --- | --- | --- |
| Metrics theo `service` | Loki Explore | Tên dịch vụ, environment, time range |
| Metrics theo `route` | Dashboard chi tiết | Route chuẩn hóa, service và thời gian |
| Log timeout | Tempo Explore | Trace ID chính xác, data source và quyền |
| Trace có span chậm | Metrics/Logs liên quan | Tên service, span attributes và thời gian sự kiện |
| Dashboard có variables | Dashboard khác | Ánh xạ biến tương ứng; không tự giả định cùng tên |

**Lưu ý với panel có time override:** time range của dashboard không nhất thiết là time range mà một panel dùng nếu panel có Relative time hoặc Time shift. Liên kết chỉ truyền time picker của dashboard có thể đưa người xem tới Loki ở **sai giai đoạn**. Hãy kiểm tra From/To thực tế ở trang đích và điều chỉnh data link hoặc hướng dẫn điều tra nếu cần.

### 8.2. Một link mở đúng trang vẫn có thể sai ngữ cảnh

Ví dụ một panel hiển thị lỗi tuần trước nhờ `Time shift = 1w`. Data link mở Loki Explore nhưng để mặc định “Last 15m” của hiện tại. Người xem sẽ không thấy log tuần trước và có thể kết luận sai.

Kiểm tra link theo tiêu chí:

1. Có mở đúng data source/organization không?
2. Service và environment có giữ nguyên hoặc được ánh xạ đúng không?
3. Khoảng From/To có phản ánh **thời điểm dữ liệu thật** không?
4. Các biến có được URL-encode và nội suy đúng trong bối cảnh đích không?
5. Quyền có cho người dùng đích truy cập truy vấn/trace không?

## 9. Tái hiện query sau khi dashboard hoặc variables thay đổi

Explore không tồn tại tách biệt khỏi cấu hình vận hành. Dashboard được provision có thể đổi tên, biến `$service` có thể nhận giá trị khác, data source UID có thể thay đổi, và query history có thể chỉ còn câu truy vấn đã dùng trong một phiên bản cũ.

### 9.1. Câu query có variables chưa chắc đủ để tái hiện

Giả sử query từng dùng:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Nếu người khác mở lại, họ cần biết:

- `$environment` từng nhận `prod` hay `staging`?
- `$service` từng chọn `checkout` hay tất cả services?
- Nội suy regex thành giá trị gì?
- `$__rate_interval` đã tương ứng với khoảng thời gian/scrape interval nào?
- Data source đang chọn có đúng như lần điều tra không?

Với một bằng chứng quan trọng, hãy lưu **query đã nội suy hoặc query cố định dùng để kiểm chứng**, kèm giá trị variables. Không chỉ lưu ký hiệu biến rồi giả định lần sau sẽ cho kết quả tương đương.

### 9.2. Thay đổi cấu hình không nên làm mất chuỗi suy luận

Khi dashboard, panel hoặc data source được quản lý bằng **provisioning**, thay đổi từ file nguồn có thể thay thế các chỉnh sửa UI. Một query trong Explore không bảo đảm đã được thêm vào dashboard được quản lý. Khi thấy một truy vấn hữu ích lặp lại nhiều lần, nhóm có thể quyết định bổ sung panel, data link hoặc mô tả vào nguồn dashboard theo quy trình của họ; sau đó xác minh lại kết quả và quyền.

Query history phục vụ **khám phá và lặp lại thao tác**. Dashboard và tài liệu sự cố phục vụ **chia sẻ và duy trì kết quả**. Hai mục đích cần được kết nối nhưng không đánh đồng.

## 10. Chia sẻ điều tra: URL, query và thông tin nhạy cảm

Tùy phiên bản, Explore có thể cung cấp thao tác **Share**, **Copy link** hoặc cách mở Explore từ dashboard với query/time range trong URL. Những liên kết này giúp người khác đến gần trạng thái đang làm việc, nhưng cần kiểm tra **chúng thực sự mang theo gì**: data source, query, thời gian, chế độ hiển thị, nhãn và các tùy chọn khác.

Không nên cho rằng URL là **snapshot bất biến** của dữ liệu. Query có thể chạy lại với dữ liệu hiện có và chịu retention, quyền, thay đổi data source hoặc phiên bản plugin. Có thể người nhận không có quyền mở nguồn, dù URL hợp lệ.

**Thực hành an toàn khi chia sẻ:**

- Gửi link chỉ cho người có quyền cần thiết; không đưa đường dẫn chứa query/log nhạy cảm lên nơi công khai.
- Kiểm tra URL hoặc nội dung query có chứa email, token, ID khách hàng, dữ liệu cá nhân hoặc thông tin vận hành nhạy cảm không.
- Dùng **mốc tuyệt đối** cho điều tra lịch sử; ghi kèm timezone trong ghi chú.
- Kèm **diễn giải một câu**: “M2 chứng minh 5xx tăng ở checkout trong 13:50–14:20, M3 gợi ý route /checkout bị ảnh hưởng”.
- Không nhúng credentials trong query hay trong URL; xác thực thông qua cơ chế được hệ thống cấp phép.
- Nếu cần bằng chứng tồn tại lâu hơn retention, sử dụng quy trình lưu trữ/chia sẻ dữ liệu và ảnh đã được phê duyệt của nhóm.

## 11. Mẫu ghi chú bàn giao: bảo toàn bối cảnh điều tra

Một bản ghi ngắn, có cấu trúc rõ ràng giúp chuyển giao ca trực nhanh hơn nhiều tin nhắn rời rạc.

```text
Case: checkout-5xx-lab (minh họa)
Time window: 2026-12-08T06:50:00Z to 2026-12-08T07:20:00Z
Display timezone: Asia/Ho_Chi_Minh (UTC+07:00)
Organization: [tổ chức/không gian đang xem]
Dashboard/panel: Checkout Overview / Error Rate (UID nếu có)
Metric source: Prometheus production
Log source: Loki production
Trace source: Tempo production

M1: request rate, service=checkout, environment=prod
M2: HTTP 5xx percent, cùng bộ lọc; query và unit được ghi lại
M3: phân nhóm theo route (nếu metric có nhãn route)
L1: Loki selector service=checkout, environment=prod, contains "timeout"
T1: trace_id từ log L1; mở được/không mở được và lý do

Observations:
- Khoảng bất thường bắt đầu gần [mốc kiểm chứng]
- Error rate tăng [giá trị đã đo], RPS [thông tin quan sát]
- Log timeout xuất hiện [mốc], trace [ID được phép chia sẻ]

Hypotheses:
- Phụ thuộc payment chậm là giả thuyết, chưa kết luận gốc rễ

Next checks:
- Đối chiếu metrics và traces ở payment
- Kiểm tra thay đổi deploy/config gần mốc bất thường
- Xác minh vấn đề ảnh hưởng bao nhiêu request

Links:
- [Explore/dashboard links đã kiểm tra quyền, time range và bộ lọc]
```

Các giá trị trong mẫu là **minh họa**. Khi làm bài thực hành, chỉ điền kết quả đã thực sự quan sát và nêu rõ nguồn; không báo có trace ID nếu nguồn chưa instrument hoặc đã hết retention.

### 11.1. Ghi nhận kết luận theo độ chắc chắn

| Mức độ | Ví dụ | Cách ghi |
| --- | --- | --- |
| **Quan sát** | Panel cho thấy HTTP 5xx tăng trong 10 phút | Ghi query, nguồn, time range, giá trị |
| **Tương quan** | Logs timeout xuất hiện cùng khoảng 5xx tăng | Ghi bộ lọc và timestamp; chưa khẳng định nhân quả |
| **Giả thuyết** | Payment có thể gây chậm checkout | Nêu bằng chứng hiện có và kiểm tra tiếp |
| **Kết luận có kiểm chứng** | Một lỗi cấu hình được tái hiện và khắc phục | Ghi phương pháp kiểm chứng trước/sau và giới hạn kết quả |

Lịch sử truy vấn hỗ trợ quay lại quá trình kiểm chứng, nhưng không tự phân biệt được đâu là một giả thuyết sai đã bị loại bỏ. Ghi chú điều tra cần nói rõ điều đó.

## 12. Thực hành từng bước: dùng lịch sử để tiếp tục một ca sự cố

**Mục tiêu:** sau khi thực hành, người học có thể quay lại một query đã chạy, mở đúng thời gian, đi từ metrics đến log/trace và bàn giao đủ ngữ cảnh.

**Điều kiện lab:** Grafana có Explore và ít nhất một data source Prometheus truy vấn được. Nếu có Loki/Tempo, thực hiện thêm các bước tương ứng. Có thể dùng dịch vụ/metric của lab; các tên `checkout` và `http_requests_total` chỉ là minh họa.

### Bước 1 — Chọn mốc và xác định phạm vi

Chọn một khoảng thời gian có metrics trong Explore. Ghi **From/To tuyệt đối** và timezone, tên/UID Prometheus data source, `service` và `environment` thật.

### Bước 2 — Chạy hai query rồi truy xuất lịch sử

Chạy query M1 (RPS) và M2 (HTTP 5xx %) ở mục 5. Quan sát kết quả. Mở **Query history** nếu tính năng có sẵn, tìm lại query M1 rồi chuyển về editor/Run. Kiểm tra query đã chọn đúng nguồn, vẫn cùng khoảng thời gian và trả dữ liệu hợp lý.

**Kết quả mong đợi:** người học chỉ ra được query nào là M1, query nào là M2, dữ liệu của chúng đo những đại lượng gì và vì sao dùng cùng bộ lọc.

### Bước 3 — Thu hẹp bằng một nhãn có ý nghĩa

Nếu metric có nhãn `route`, chạy M3 và tìm route nổi bật. Trường hợp không có nhãn route hoặc dữ liệu quá ít, ghi rõ giới hạn thay vì tự bịa kết quả. Nếu có lỗi tập trung, ghi mốc xuất hiện đỉnh và phạm vi.

### Bước 4 — Chuyển sang Loki (nếu có)

Mở Explore với Loki production, dùng cùng mốc tuyệt đối và lọc theo `service`, `environment`, ví dụ query ở mục 6. Chọn một log liên quan và ghi timestamp, một phần message không nhạy cảm, `trace_id` nếu có.

**Kết quả mong đợi:** người học không nhầm số log timeout với tỷ lệ lỗi HTTP và giải thích được vì sao phải giữ time range.

### Bước 5 — Mở Tempo (nếu có)

Nếu log có trace ID và Tempo có thể truy vấn, mở trace theo ID từ log hoặc tìm kiếm theo thuộc tính. Xem thứ tự spans và thời lượng. Nếu không có trace, ghi “chưa có dữ liệu trace kiểm chứng” cùng nguyên nhân đã quan sát; không tự nhận có kết quả.

### Bước 6 — Tái hiện sau khi đổi thời gian

Tạm chuyển Explore về “Last 15 minutes”, chạy lại M1 hoặc M2; quan sát nó có thể khác do thời gian đã thay đổi. Sau đó **trở về khoảng tuyệt đối ban đầu** và chạy lại query. So sánh ngữ nghĩa và dữ liệu; ghi nếu retention hoặc ingestion làm thay đổi số liệu.

### Bước 7 — Tạo ghi chú bàn giao và kiểm tra link

Viết ghi chú theo mẫu mục 11 gồm query, data source, khoảng tuyệt đối, labels, quan sát và giả thuyết. Nếu có nút Copy link/Share, thử mở bằng tài khoản có quyền phù hợp hoặc trong ngữ cảnh khác được phép. Xác minh link đến đúng nguồn, bộ lọc và thời gian.

### Bước 8 — Ghi trạng thái bài tập

| Bước | Bằng chứng cần có | Đánh giá |
| --- | --- | --- |
| Query M1/M2 | Query và đơn vị, time range, data source | PASS / FAIL |
| Query history | Tìm và mở lại được query; hoặc ghi tính năng không khả dụng | PASS / N/A / FAIL |
| Tái hiện thời gian | From/To tuyệt đối trước/sau thống nhất | PASS / FAIL |
| Logs Loki | Selector, timestamp, log phù hợp nếu tích hợp | PASS / N/A / FAIL |
| Trace Tempo | Trace ID và waterfall nếu tích hợp | PASS / N/A / FAIL |
| Giữ ngữ cảnh khi drilldown | Source, labels, time range, quyền đúng | PASS / N/A / FAIL |
| Bàn giao | Có quan sát, giả thuyết, giới hạn, bước tiếp theo | PASS / FAIL |

**Tiêu chí hoàn thành:** có thể giải thích tại sao query lịch sử **không tự mang toàn bộ ngữ cảnh**, tái chạy đúng nguồn và thời gian, và ghi lại đường điều tra mà đồng nghiệp có thể tiếp tục. Không đánh dấu PASS cho tích hợp chưa có; ghi N/A với lý do.

## 13. Những lỗi thường gặp khi dùng lịch sử và drilldown

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Mở lại query cũ nhưng không thấy spike | Dùng “Last 15m” hiện tại thay vì thời gian sự cố | Đổi sang From/To tuyệt đối đã ghi |
| Query history không có truy vấn muốn tìm | Không bật tính năng, cấu hình/quyền khác, lịch sử đã hết phạm vi lưu | Kiểm tra tính năng hiện có; dùng ghi chú sự cố làm nguồn tái hiện |
| Query cùng cú pháp nhưng số khác | Khác data source, labels, time range, step, ingest/retention | So sánh dữ liệu và tùy chọn từng nguồn |
| Loki không có log mặc dù metrics có lỗi | Sai labels, lọc từ khóa quá hẹp, logs không được ingest hoặc hết retention | Thử selector rộng hơn có kiểm soát, kiểm tra pipeline |
| Nhiều log timeout nhưng HTTP 5xx thấp | Một request có thể ghi nhiều logs; timeout không nhất thiết trả 5xx | Phân biệt đơn vị và định nghĩa lỗi |
| Log có `trace_id` nhưng trace không mở | Sai Tempo source/field link, sampling, thiếu quyền, hết retention | Kiểm tra ID, mapping, nguồn và thời gian |
| Bấm link từ panel dịch tuần trước sang log hiện tại | Link truyền dashboard time picker thay vì effective time | Kiểm tra thời điểm dữ liệu gốc và From/To Explore |
| Người khác mở URL được nhưng thấy dashboard khác | Organization/permissions hoặc data source khác | Ghi UID, source, kiểm tra quyền và phạm vi |
| Query dùng `$service` nhưng kết quả của đồng nghiệp khác | Giá trị variable khác, khác interpolation | Ghi giá trị biến hoặc query đã nội suy |
| Query history bị dùng như bằng chứng bất biến | Lịch sử lưu query nhưng dữ liệu nguồn đã thay đổi | Ghi kết quả/mốc tuyệt đối, dùng quy trình lưu bằng chứng riêng |
| Có trace chậm, kết luận mọi request đều chậm | Trace là một mẫu/yêu cầu; sampling có thể thiên lệch | Đối chiếu với metrics trên toàn tập |
| Chia sẻ link làm lộ thông tin nhạy cảm | Query/URL/log chứa ID hoặc dữ liệu chưa được làm sạch | Giới hạn quyền, loại dữ liệu nhạy cảm và dùng kênh được phép |

## 14. Checklist giữ bối cảnh cho mỗi lần điều tra

Trước khi chuyển ca hoặc kết thúc một phiên Explore, xác nhận:

1. **Thời gian:** đã ghi From/To tuyệt đối và timezone chưa?
2. **Nguồn:** đã ghi đúng Prometheus/Loki/Tempo source và organization chưa?
3. **Bộ lọc:** service, environment, cluster, route và các variables đã rõ chưa?
4. **Query:** đã lưu những câu truy vấn **thực sự tạo bằng chứng** thay vì chỉ một ảnh biểu đồ chưa?
5. **Đơn vị:** error rate, request rate, log count và latency có được phân biệt đúng chưa?
6. **Trạng thái dữ liệu:** `No data`, null, dữ liệu thiếu hoặc hết retention có được mô tả đúng chưa?
7. **Liên kết:** khi bấm từ metrics sang logs rồi traces, có giữ đúng thời điểm và đối tượng không?
8. **Trace:** trace ID có liên quan trực tiếp tới log/request và có quyền truy cập không?
9. **Ghi chú:** quan sát, giả thuyết và kết luận đã được phân biệt?
10. **Bàn giao:** người khác có thể mở truy vấn và kiểm chứng phát hiện mà không cần hỏi lại người đã trực ca?
11. **Bảo mật:** links, queries, logs, ảnh chụp có loại thông tin nhạy cảm và chỉ chia sẻ đúng người?
12. **Duy trì:** nếu phát hiện hữu ích lặp lại, đã cân nhắc chuyển thành panel/data link được quản lý qua quy trình dashboard/provisioning?

## 15. Tổng kết

**Query history trong Explore** giúp tìm lại và sử dụng tiếp các câu truy vấn đã chạy. Nhưng một câu truy vấn cũ không tự bảo toàn **data source, time range, timezone, variables, nhãn, kết quả và quyền truy cập** của thời điểm điều tra. Muốn phân tích có thể tái hiện, hãy coi các thành phần đó là **một bộ bối cảnh không thể tách rời**.

Khi quan sát checkout có lỗi, quy trình phù hợp là **từ dashboard metrics → kiểm chứng bằng PromQL trong Explore → xem logs Loki đúng mốc → mở trace Tempo đúng ID → ghi bằng chứng và giả thuyết**. Giữ đúng ngữ cảnh ở mỗi lần chuyển màn hình biến thao tác drilldown từ một chuỗi bấm thử thành một cuộc điều tra có thể chia sẻ, kiểm chứng và tiếp tục sau khi đổi ca trực.
