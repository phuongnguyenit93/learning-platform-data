# Chia màn hình để so sánh nguồn dữ liệu hoặc giả thuyết

## 1. Bối cảnh: vì sao cần Split View trong Grafana Explore?

Khi phân tích một sự cố, kỹ sư thường phải đặt hai câu hỏi cạnh nhau: “Lỗi HTTP tăng có trùng với log timeout không?” hoặc “Dịch vụ checkout bị lỗi do payment chậm hay do pod vừa khởi động lại?”. Chuyển liên tục giữa nhiều tab dễ làm thay đổi thời gian, nguồn dữ liệu và bộ lọc mà người phân tích không nhận ra.

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana dùng để truy vấn và trực quan hóa **metrics** từ Prometheus, **logs** từ Loki, **traces** từ Tempo hoặc nguồn tương thích. **Explore Split View** cho phép đặt hai ngữ cảnh khám phá cạnh nhau để so sánh trực tiếp dữ liệu hoặc kiểm tra các giả thuyết độc lập. Đây là một thao tác điều tra tương tác; dashboard và provisioning vẫn có vai trò lưu cấu hình bền vững, chia sẻ và vận hành lâu dài.

Sau bài học, người học sẽ có thể:

1. Mở chế độ chia màn hình trong Explore, lựa chọn hai data source và chạy query ở từng phía.
2. So sánh hai query cùng một nguồn dữ liệu hoặc hai tín hiệu khác loại mà không đánh đồng ý nghĩa của chúng.
3. Kiểm soát **time range, timezone, nhãn, variables, query step, units và quyền truy cập** để kết quả có thể đối chiếu.
4. Đặt **hai giả thuyết cạnh nhau**, nêu bằng chứng ủng hộ, phản bác và còn thiếu trước khi kết luận.
5. Chuyển từ dấu hiệu trên metrics sang log rồi trace và lưu được hồ sơ điều tra có thể tái hiện.

> **Nguyên tắc:** hai đồ thị cùng tăng tại một thời điểm mới cho thấy **tương quan về thời gian**. Để nói một thành phần gây ra sự cố, cần thêm bằng chứng như trace ID, span lỗi, thay đổi triển khai, log nghiệp vụ hoặc kiểm tra loại trừ giả thuyết khác.

## 2. Split View là gì và khác việc thêm hai query trong một panel ra sao?

Trong **Explore**, mỗi phía của Split View là một ngữ cảnh truy vấn có thể chọn data source, nhập câu truy vấn, xem kết quả và sử dụng những tùy chọn hỗ trợ ở phiên bản đang chạy. Tính năng được thiết kế cho **so sánh tương tác**: cùng metric ở hai môi trường, metric đối chiếu với log, hoặc hai cách lọc một tập dữ liệu.

~~~mermaid
flowchart LR
    O[Người điều tra] --> E[Grafana Explore: Split View]
    E --> L[Pane trái: giả thuyết A]
    E --> R[Pane phải: giả thuyết B]
    L --> P[Data source / query / time range]
    R --> Q[Data source / query / time range]
    P --> X[Kết quả và bằng chứng A]
    Q --> Y[Kết quả và bằng chứng B]
    X --> C[So sánh điều kiện tương đương]
    Y --> C
    C --> D[Giữ, bác bỏ hoặc mở rộng giả thuyết]
~~~

| Cách thao tác | Thích hợp khi | Giới hạn cần nhớ |
| --- | --- | --- |
| **Explore Split View** | Hai phép truy vấn hoặc hai nguồn dữ liệu cần quan sát cạnh nhau | Tình trạng đồng bộ thời gian và các thiết lập có thể phụ thuộc phiên bản; phải kiểm tra. |
| **Nhiều query A/B trong một panel** | Cần vẽ nhiều series trên cùng một biểu đồ, hỗ trợ phép tính/transform | Một số khác biệt về đơn vị, định dạng kết quả hoặc data source khiến việc vẽ chung khó hiểu. |
| **Hai panel trên dashboard** | Cần báo cáo có bố cục ổn định để dùng lâu dài | Thêm công chỉnh sửa/lưu; ít linh hoạt hơn khi thử nhanh nhiều giả thuyết. |
| **Hai tab trình duyệt** | Cần hai màn hình hoặc hai phiên làm việc riêng | Dễ lệch time range, môi trường, tài khoản hoặc lựa chọn data source. |

**Chia màn hình không có nghĩa hai phía tự động tương đương.** Một phía có thể đang xem `Last 15 minutes`, phía kia là `Last 1 hour`; một phía chọn production, phía còn lại staging. Nếu bản Grafana hỗ trợ nút đồng bộ thời gian giữa hai phía, hãy kiểm tra trạng thái của nút đó. Nếu không có, nhập cùng một khoảng **thời gian tuyệt đối** cho từng bên và ghi lại bằng chứng.

## 3. Chuẩn bị dữ liệu và một “hợp đồng so sánh”

Để học nhất quán, dùng tình huống **giả định**: dịch vụ `checkout` ở môi trường `staging` tăng lỗi HTTP 5xx gần **2026-12-08 10:00 (Asia/Ho_Chi_Minh)**, tương đương **2026-12-08 03:00 UTC**. Nhóm có Prometheus, Loki và Tempo; các nhãn cần thiết **chỉ được dùng nếu hệ thống thật có chúng**.

| Nguồn | Dữ liệu giả định | Điều kiện tối thiểu để thử |
| --- | --- | --- |
| Prometheus | Counter `http_requests_total` có labels `service`, `environment`, `status`; `status` mang mã HTTP | Có query được và có ít nhất vài sample trước/sau sự cố. |
| Loki | Log stream có labels `service_name`, `environment`; nội dung JSON chứa `level`, `message`, `trace_id` | Logs nằm trong retention và có timestamp gắn đúng. |
| Tempo | Traces có resource attribute `service.name` và các spans của request | Tempo nhận/giữ trace trong khoảng cần điều tra và tài khoản được phép truy vấn. |
| Bằng chứng triển khai (nếu có) | Thời điểm rollout, restart hoặc thay đổi cấu hình | Có nguồn đáng tin cậy để đối chiếu, không suy từ dạng đường biểu đồ. |

**Không phải mọi hệ thống đều dùng các tên nhãn này.** Một exporter có thể gọi `http_status`, `code` hoặc `status_code` thay vì `status`. Một pipeline Loki có thể dùng `service` thay cho `service_name`. Trước khi chạy query mẫu, kiểm tra danh sách nhãn hoặc một query thô đang trả dữ liệu thật.

### Hợp đồng so sánh

Trước khi đọc hai kết quả như bằng chứng cùng vụ việc, đối chiếu các thuộc tính sau:

| Thuộc tính | Phải thống nhất hoặc ghi rõ khác biệt |
| --- | --- |
| **Môi trường và phạm vi** | Production/staging, tenant, cluster, namespace, service và các bộ lọc pod/instance. |
| **Khoảng thời gian** | Tốt nhất cùng `from` và `to` tuyệt đối; ghi timezone. |
| **Nguồn dữ liệu** | Tên và **UID data source**, tổ chức, endpoint và quyền truy vấn; không chỉ nhìn tên hiển thị. |
| **Ngữ nghĩa phép đo** | Counter/rate/gauge, số dòng log, duration/span; không so sánh như cùng một đơn vị. |
| **Độ phân giải** | Scrape interval, query step, range selector, log timestamp precision, time bucket. |
| **Lựa chọn biến** | Query trong Explore có đang dùng đúng giá trị dashboard variable hay đã phải thay bằng literal? |
| **Trạng thái kết quả** | Có kết quả, No data, lỗi query, lỗi permission, thiếu telemetry hoặc dữ liệu đến muộn. |

**Time range cùng nhau không đảm bảo thời điểm sự kiện là như nhau.** Prometheus thường gắn mốc các sample tại lúc scrape; logs thường dùng timestamp sự kiện hoặc timestamp agent; traces dùng start/end của span. Vì vậy cần dự liệu một khoảng chênh lệch hợp lý giữa các tín hiệu.

## 4. Cách mở và sử dụng chế độ chia màn hình

Các nhãn nút hoặc vị trí menu có thể khác giữa các bản Grafana OSS, Enterprise và Cloud. Quy trình khái niệm vẫn nhất quán:

1. Mở **Grafana → Explore** từ menu điều hướng. Chọn đúng organization và data source cho phía đầu.
2. Chọn khoảng thời gian và timezone. Trong ví dụ, chọn khoảng tuyệt đối **2026-12-08 02:55:00Z → 03:10:00Z** (tương đương **09:55 → 10:10 UTC+07**).
3. Nhập và chạy một query **đơn giản, đã biết có dữ liệu** ở phía đầu, ví dụ `up` hoặc tên metric/log selector hợp lệ.
4. Dùng thao tác **Split / Split view** trong Explore để mở ngữ cảnh bên cạnh. Chọn data source cho phía thứ hai; có thể là cùng loại hoặc khác loại.
5. Kiểm tra tùy chọn **đồng bộ time range** nếu bản đang dùng cung cấp. Nếu hai bên vẫn có bộ chọn thời gian riêng, đặt cùng khoảng thời gian tuyệt đối bằng tay.
6. Nhập query phía thứ hai, chạy và quan sát dữ liệu. Đổi một biến hoặc một bộ lọc mỗi lần, rồi so sánh sự thay đổi có chủ đích.
7. Khi cần đi sâu vào log hoặc trace, mở dòng/span cụ thể, lưu timestamp và `trace_id` để có thể quay lại cùng bằng chứng. Nếu thao tác điều hướng làm thay đổi trạng thái một phía, khôi phục query và time range đã ghi.
8. Kết thúc bằng việc ghi query và lựa chọn ở **cả hai phía**; đóng Split View theo nút/menu tương ứng mà không mặc định những thay đổi tạm thời đã được lưu thành dashboard.

> **Lưu ý:** một số bản Grafana cung cấp thao tác sao chép query hoặc mở một query trong split view. Nếu có, đây là cách hữu ích để giữ nguyên query mẫu trước khi chỉ đổi một điều kiện. Tên nút và hành vi phải được xác nhận trên phiên bản thực tế.

### Mẹo thực hành

- **Chạy query riêng ở mỗi phía** trước khi so sánh: một pane rỗng vì lỗi data source không phải là bằng chứng phủ nhận giả thuyết.
- **Đặt tên/tự ghi rõ giả thuyết A và B** trong ghi chú, ví dụ “A: lỗi HTTP sau rollout” và “B: payment timeout”.
- **Cố định time range** khi muốn so sánh hai giả thuyết; mở rộng thời gian có chủ đích khi kiểm tra nguyên nhân đến trước sự cố.
- **Giữ query mẫu**, đổi duy nhất bộ lọc muốn kiểm tra. Nhiều điều kiện thay đổi cùng lúc làm khó xác định tác động của từng biến.
- Nếu màn hình nhỏ khiến hai biểu đồ bị nén, hãy dùng bảng kết quả, Query Inspector hoặc chuyển qua cửa sổ lớn hơn; không suy kết luận từ hình dạng biểu đồ bị co.

## 5. So sánh hai query từ cùng một data source

Cách đầu tiên giúp cô lập một giả thuyết bằng cách giữ nguyên nguồn, khoảng thời gian, loại metric và chỉ đổi bộ lọc hoặc phép tổng hợp.

### 5.1. Ví dụ Prometheus: lỗi 5xx và tổng request

**Pane trái — request lỗi mỗi giây:**

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      status=~"5.."
    }[5m]
  )
)
~~~

**Pane phải — tổng request mỗi giây:**

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="staging"
    }[5m]
  )
)
~~~

Dùng cùng data source Prometheus, cùng khoảng thời gian và cùng `[5m]`. Hai biểu đồ cùng đơn vị **requests/second**; nếu muốn ước lượng tỷ lệ lỗi, dùng thêm query có phép chia đúng ngữ nghĩa:

~~~promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  environment="staging",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout",
    environment="staging"
  }[5m])),
  1e-9
)
~~~

Giá trị tính từ `clamp_min` tránh phép chia 0 trong ví dụ, nhưng khi **không có traffic hoặc dữ liệu bị thiếu**, một tỷ lệ gần 0 được hiển thị không đồng nghĩa dịch vụ hoạt động tốt. Cần xem thêm tổng request và tình trạng scrape.

**Câu hỏi nên đặt:**

- Lỗi 5xx tăng vì **traffic tổng tăng** hay vì **tỷ lệ lỗi thực sự tăng**?
- Hai query có lọc cùng `service`, `environment`, cluster và các nhãn liên quan không?
- Dữ liệu có đủ mẫu trong cửa sổ `[5m]` không? Có restart counter hoặc target mất scrape không?
- Một đợt lỗi ngắn có bị làm mượt bởi cửa sổ `[5m]` không? Nếu đổi cửa sổ, ghi lại thay đổi.

### 5.2. Ví dụ cùng Prometheus: giả thuyết theo pod

**Pane trái — lỗi theo từng pod:**

~~~promql
sum by (pod) (
  rate(http_requests_total{
    service="checkout",
    environment="staging",
    status=~"5.."
  }[5m])
)
~~~

**Pane phải — request theo từng pod:**

~~~promql
sum by (pod) (
  rate(http_requests_total{
    service="checkout",
    environment="staging"
  }[5m])
)
~~~

Nếu metric thật **không có label `pod`**, kết quả `sum by (pod)` có thể bị gộp thành series không có phân biệt pod. Cần kiểm tra labels thực bằng query đơn giản và chỉnh tên nhãn. Đừng kết luận “mọi pod lỗi như nhau” chỉ từ một biểu đồ đã mất nhãn.

**Giả thuyết:** một pod nhận nhiều traffic hơn những pod khác, hoặc chỉ một pod có tỷ lệ lỗi bất thường. Từ hai phía có thể chọn ra pod cần kiểm tra bằng logs/traces; chưa đủ kết luận nguyên nhân.

### 5.3. So sánh hai điều kiện cùng Loki

**Pane trái — mọi log lỗi của checkout:**

~~~logql
{service_name="checkout", environment="staging"} | json | level="error"
~~~

**Pane phải — log chứa từ khóa timeout của cùng stream:**

~~~logql
{service_name="checkout", environment="staging"} | json | message=~".*timeout.*"
~~~

Bộ lọc thứ hai tìm theo trường `message` sau parse JSON. Nếu trường thực tế là `msg` hoặc bản ghi không phải JSON, query phải được điều chỉnh. Hai tập này có thể **giao nhau**: cùng một log `level=error` cũng chứa `timeout`. **Không cộng hai số dòng** để suy ra tổng lỗi vì sẽ đếm trùng.

Khi đọc logs, ghi chiều sắp xếp thời gian (mới nhất trước hoặc cũ nhất trước). Để phục dựng trình tự, chọn cách xem từ cũ đến mới nếu được hỗ trợ, hoặc sắp lại theo timestamp đã ghi. Thứ tự log nhận vào backend không nhất thiết là thứ tự phát sinh sự kiện.

## 6. So sánh khác data source: metrics bên trái, logs bên phải

Đây là trường hợp quen thuộc khi điều tra tăng lỗi: metric nêu **định lượng** và log nêu **ngữ cảnh**.

### 6.1. Cấu hình hai phía

| Pane | Data source | Câu hỏi | Query ví dụ |
| --- | --- | --- | --- |
| Trái | Prometheus | Lỗi checkout tăng khi nào? | `sum(rate(http_requests_total{service="checkout",environment="staging",status=~"5.."}[5m]))` |
| Phải | Loki | Ở cùng khoảng thời gian, checkout báo lỗi gì? | `{service_name="checkout",environment="staging"} | json | level="error"` |

Mã nguồn có thể sao chép:

**PromQL — pane trái:**

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  environment="staging",
  status=~"5.."
}[5m]))
~~~

**LogQL — pane phải:**

~~~logql
{service_name="checkout", environment="staging"}
| json
| level="error"
~~~

### 6.2. Đọc kết quả theo đúng ngữ nghĩa

- **PromQL `rate()`** ước lượng tốc độ lỗi mỗi giây dựa trên các mẫu counter trong cửa sổ `[5m]`. Nó không cung cấp từng request riêng lẻ.
- **LogQL** trả bản ghi log nếu pipeline thực sự gửi chúng, giữ đúng nhãn và retention. Một request có thể sinh nhiều dòng log, hoặc không sinh dòng nào; số log **không đồng nghĩa** số request lỗi.
- Một đợt tăng metric gần `03:00Z` và nhiều log timeout trong vài phút cùng thời gian là **bằng chứng tương quan**. Chưa xác nhận timeout gây 5xx nếu thiếu trace/ID hoặc đối chiếu khác.
- Nếu Loki không có log, kiểm tra ingestion, time range, labels, parser, pipeline sampling và quyền trước khi bác bỏ giả thuyết.

### 6.3. Khi nên mở rộng thời gian

Một sự cố có thể bắt đầu do dependency chậm từ **02:57Z**, nhưng metric chỉ tăng rõ tại **03:00Z** do scrape, window `rate()` và traffic. Khi cần xác định điều xảy ra trước, mở rộng **cả hai phía** sang `02:50Z → 03:15Z`, ghi lại lần thay đổi. Đừng mở rộng chỉ một pane rồi so sánh sự khác biệt như thể dữ liệu được lấy trên cùng khoảng.

## 7. So sánh logs với traces để kiểm chứng giả thuyết

Loki cung cấp dòng log, Tempo cung cấp khoảng thời gian thực hiện công việc và ngữ cảnh span. Split View hữu ích khi bên trái giữ danh sách log lỗi, bên phải truy vấn/mở trace liên quan.

### 7.1. Pane trái: tìm log có trace ID

~~~logql
{service_name="checkout", environment="staging"}
| json
| level="error"
| trace_id=~"[0-9a-f]{32}"
~~~

Biểu thức giả định log có trường `trace_id` dạng hex 32 ký tự trong JSON. Nếu hệ thống ghi trace ID bằng tên `traceId`, có ký tự hoa hoặc ở structured metadata, chỉnh parser và bộ lọc tương ứng. Có thể bắt đầu với query không có điều kiện `trace_id` để kiểm tra dữ liệu thô.

### 7.2. Pane phải: truy vấn trace

Nếu Tempo data source và phiên bản TraceQL hỗ trợ, thử tìm traces theo service:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Để **xác minh một request cụ thể**, lấy trace ID từ một dòng log rồi dùng chức năng truy vấn **Trace ID** tương ứng của Tempo trong Explore, hoặc liên kết từ log tới trace khi derived fields/correlations được cấu hình. Tránh tự ghép TraceQL theo cú pháp chưa được phiên bản Tempo hỗ trợ. Một trace ID chuẩn OpenTelemetry thường dài **32 ký tự hex**; ví dụ `c9e0a6028b8442dab4de84995b3ad1f2` chỉ là ID minh họa, không có trong hệ thống.

### 7.3. Bằng chứng cần đối chiếu trong trace

1. Resource `service.name` có đúng `checkout` hoặc các dịch vụ downstream không?
2. Span root bắt đầu/kết thúc lúc nào, có nằm gần timestamp log không?
3. Span nào đánh dấu lỗi, có thuộc tính `http.response.status_code`, `error.type` hoặc event mô tả timeout không?
4. Có span downstream liên quan `payment` hay database không? Duration của span đó có giải thích chậm trễ không?
5. Trace có bị thiếu span do sampling, instrumentation hoặc retention không?
6. Log và trace có **cùng trace ID** hay chỉ cùng service và gần thời điểm?

Nếu một log có trace ID nhưng pane Tempo trống, cần thử tìm trực tiếp ID, kiểm tra data source UID, time range, quyền và retention trước khi kết luận trace không tồn tại. Các lựa chọn điều hướng và khả năng giữ hai pane sau khi mở trace có thể thay đổi theo phiên bản Grafana.

## 8. So sánh hai giả thuyết: phương pháp có kiểm soát

Giả sử checkout có tỷ lệ lỗi tăng. Nhóm đặt ra hai giả thuyết:

- **H1:** dependency `payment` timeout làm checkout trả HTTP 5xx.
- **H2:** checkout pod khởi động lại, làm request bị lỗi trong lúc rollout/restart.

Mỗi giả thuyết cần **quan sát dự đoán được**, **bằng chứng phản bác**, và **điều kiện kiểm tra đã có dữ liệu**.

| Thành phần | H1: payment timeout | H2: pod restart |
| --- | --- | --- |
| Dự đoán | Logs có timeout ở payment; traces có span payment chậm/lỗi gần request 5xx | Mốc restart pod gần đợt lỗi; logs có restart/connection reset hoặc target mất phục vụ |
| Pane cần dùng | Loki lỗi checkout/payments bên trái; Tempo trace chứa call payment bên phải | Prometheus rate 5xx bên trái; metrics restart hoặc dữ liệu vận hành bên phải |
| Bằng chứng ủng hộ mạnh | Cùng trace ID nối 5xx với span payment timeout và thời gian hợp lý | Restart cụ thể xảy ra trước hoặc trong khoảng lỗi, cùng pod, kèm log/availability tương ứng |
| Bằng chứng phản bác | Nhiều trace lỗi không gọi payment; payment span nhanh và thành công | Không có restart trong khoảng được kiểm tra và telemetry vận hành đầy đủ |
| Điểm chưa chắc | Trace sampling, log thiếu `trace_id`, downstream không instrument | Không có metric restart, scrape mất, pod bị thay tên hoặc metric đã stale |

### 8.1. Kiểm tra H1 trên Split View

**Pane trái — lỗi checkout ở Loki:**

~~~logql
{service_name="checkout", environment="staging"}
| json
| level="error"
~~~

**Pane phải — logs payment timeout trong cùng khoảng, nếu có stream tương ứng:**

~~~logql
{service_name="payment", environment="staging"}
|= "timeout"
~~~

Kết quả có thể cho thấy timeout payment và lỗi checkout xảy ra gần nhau. Hãy **chọn một request checkout đã biết**, lấy `trace_id`, rồi tìm trong Tempo để kiểm tra span của dependency. Hai stream có log trùng thời gian nhưng **khác trace ID** chưa đủ để nói payment là nguyên nhân cho request này.

### 8.2. Kiểm tra H2 trên Split View

**Pane trái — tốc độ lỗi checkout từ Prometheus:**

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  environment="staging",
  status=~"5.."
}[5m]))
~~~

**Pane phải — số lần container checkout restart trong 15 phút gần mỗi mốc đánh giá** (chỉ chạy khi có kube-state-metrics và metric này):

~~~promql
sum by (pod) (
  increase(kube_pod_container_status_restarts_total{
    namespace="shop",
    container="checkout"
  }[15m])
)
~~~

Ở đây `namespace="shop"` chỉ là ví dụ; phải thay bằng namespace thật. `increase()` là ước lượng dựa trên samples, có thể cho giá trị không nguyên; dùng để xác định tín hiệu restart trong khoảng thay vì xem như log từng sự kiện. Metric này có thể vắng mặt khi cluster không cài kube-state-metrics. Không có series ≠ không có restart.

Nếu có nguồn đáng tin cậy về deployment (event hoặc log vận hành), bổ sung mốc rollout để kiểm tra **thứ tự thời gian**. Nếu có nhiều pod, cố gắng đối chiếu theo cùng tên pod/UID và thời gian tồn tại; pod mới tạo có thể làm chuỗi metric thay đổi.

### 8.3. Bảng quyết định sau so sánh

| Quan sát | Kết luận thận trọng |
| --- | --- |
| Có lỗi checkout và log payment timeout trùng khoảng | **Ủng hộ H1**, cần trace ID và span để tăng độ tin cậy. |
| Có restart gần đợt lỗi và log pod mất kết nối | **Ủng hộ H2**, cần chứng minh pod chịu ảnh hưởng. |
| Cả timeout payment và restart cùng xuất hiện | Hai giả thuyết có thể đồng thời đúng hoặc có quan hệ nhân quả; tiếp tục điều tra. |
| Không thấy restart metric nhưng target scrape bị mất | **Chưa đủ bằng chứng bác bỏ H2.** |
| Có log timeout, nhưng các trace lỗi không gọi payment | H1 yếu hơn đối với những request đã kiểm tra; cần xét tính đại diện của trace mẫu. |
| Metric tăng nhưng Loki/Tempo đều không có dữ liệu | Điều tra chất lượng pipeline telemetry trước khi kết luận nguyên nhân. |

Để tránh thiên lệch xác nhận, nên tìm **bằng chứng phản bác** cho mỗi giả thuyết, không chỉ tìm thêm ví dụ phù hợp với ý tưởng ban đầu.

## 9. So sánh staging và production hoặc trước/sau thay đổi

### 9.1. Hai môi trường

Cùng query logic ở hai data source khác nhau có thể giúp phát hiện cấu hình riêng của môi trường. Ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
~~~

Chạy ở một data source Prometheus staging (pane trái) và một data source Prometheus production (pane phải), **nếu cả hai thật sự dùng cùng metric schema và có quyền truy cập**. Giữ cùng khoảng tuyệt đối để so sánh. Sau đó kiểm tra khác biệt về version dịch vụ, traffic, label cardinality, scrape interval và số pod.

**Không dùng số lỗi tuyệt đối để đánh giá môi trường ít traffic và môi trường nhiều traffic**. Có thể so sánh tỷ lệ lỗi, phân phối latency hay mức tăng so với baseline phù hợp; dù vậy mẫu traffic khác nhau vẫn hạn chế khả năng kết luận.

### 9.2. Trước và sau rollout

Chia hai phía để xem cùng metric ở hai khoảng thời gian **khác nhau** là một phép so sánh trước/sau có chủ ý. Khi đó, không cố đồng bộ cả hai khoảng thành cùng thời điểm. Ghi rõ:

- Pane trái: `before`, khoảng tuyệt đối nào.
- Pane phải: `after`, khoảng tuyệt đối nào.
- Cùng query, cùng nhãn, cùng thời lượng cửa sổ, cùng đơn vị.
- Traffic/khối lượng workload có tương đương không, có yếu tố khác cùng thay đổi không.

Nếu chỉ thấy tỷ lệ lỗi sau rollout cao hơn trước, đây là **tương quan với thời điểm thay đổi**; để xác định lỗi do rollout cần thêm kiểm thử rollback/canary, log lỗi mới, diff cấu hình hoặc trace.

## 10. Thời gian, thứ tự và độ phân giải: nguồn gây hiểu nhầm lớn nhất

### 10.1. Đồng bộ time range không đồng bộ nghĩa của timestamp

~~~text
UTC
02:59:58.200  Checkout bắt đầu request (trace start)
03:00:00.100  Payment timeout (span end/log event time)
03:00:01.000  Checkout trả HTTP 500 (log event time)
03:00:15.000  Prometheus scrape counter mới (sample time)
03:01:00.000  Người vận hành mở Explore (query time)
~~~

Đây là **timeline mô phỏng**, không phải dữ liệu thu thập từ hệ thống thật. Nếu metrics tăng ở `03:00:15` còn log ghi `03:00:01`, điều đó có thể hoàn toàn hợp lý; Prometheus scrape sau khi lỗi xảy ra.

### 10.2. Các lựa chọn cần giữ giống nhau khi đối chiếu

| Yếu tố | Cách kiểm tra | Sai lầm thường gặp |
| --- | --- | --- |
| Time range | Ghi `from/to` tuyệt đối ở từng pane | Một bên `Last 15m`, bên kia `Last 1h`. |
| Timezone | Xem UTC hay giờ địa phương | Cùng instant được hiển thị lệch 7 giờ. |
| Prometheus `[5m]` và query step | Xem range selector, step/Min step, scrape interval | So một rate 1 phút với rate 10 phút rồi đọc như cùng độ phân giải. |
| Logs timestamp | Kiểm tra timestamp metadata và thứ tự hiển thị | Dùng ingestion time để đại diện event time. |
| Traces start/end | Kiểm tra duration và clock skew | Coi thứ tự hàng span là trình tự nhân quả. |
| Data source retention | Kiểm tra nguồn còn giữ dữ liệu ở khoảng đó không | Pane rỗng bị diễn giải là không có sự kiện. |
| Units | Kiểm tra req/s, request count, ms, seconds, log lines | Coi hai đường khác đơn vị có thể so sánh độ cao. |

**Không gán quan hệ nhân quả bằng việc kéo thẳng một đường từ đỉnh biểu đồ metric sang một log.** Hãy dùng timestamp, trace ID, nhãn tương ứng, bối cảnh nghiệp vụ và thứ tự triển khai.

### 10.3. Variables khi đi từ dashboard sang Explore

Nếu bắt đầu từ dashboard có biến `$service` hoặc `$environment`, cần xác nhận khi mở Explore:

- Query đã được nội suy từ panel sang giá trị cụ thể hay vẫn chứa cú pháp biến?
- Tham số URL/điều kiện lọc từ dashboard đã được chuyển đủ chưa?
- Với Multi-value, matcher `=~` và escaping có giữ được ngữ nghĩa không?
- Khi mở một pane mới, data source và query của pane đó có đúng môi trường không?

Không mặc định rằng Explore độc lập có cùng tập biến và lựa chọn như dashboard. Nếu cần, thay các biến bằng **literal đã xác minh** cho bài so sánh và lưu lại giá trị để tái hiện. Ví dụ:

~~~promql
# Query dashboard dùng biến, chỉ có ý nghĩa khi biến đã được nội suy phù hợp:
http_requests_total{service=~"${service:regex}"}

# Query kiểm chứng trong Explore với giá trị cố định:
http_requests_total{service="checkout"}
~~~

Không copy query của dashboard chứa variable/macro vào một công cụ backend thuần túy rồi mong backend hiểu nội suy của Grafana.

## 11. Xác minh bằng Query Inspector và đọc dữ liệu thô

Khi hai pane mâu thuẫn, hãy kiểm tra từng pane độc lập trước khi suy ra điều gì về hệ thống:

1. **Data source:** đúng tên, UID, tổ chức và quyền.
2. **Query:** biểu thức thực tế sau xử lý của Grafana/plugin; chú ý `refId` khi có nhiều query.
3. **Request options:** `from/to`, query step, range/instant mode, giới hạn số dòng, direction của logs.
4. **Response:** trạng thái HTTP, lỗi parser, rate limit, timeout, No data hay series đã trả về.
5. **Raw data:** nhãn và giá trị trong bảng/frame; timestamps và units có phù hợp?
6. **Cách hiển thị:** time series/logs/table, cách sắp xếp, panel-specific processing và số điểm bị giới hạn.

Tên vị trí **Query Inspector** hoặc tab Stats/Data/JSON có thể khác theo phiên bản; chức năng cốt lõi là xem request, response và dữ liệu thay vì chỉ nhìn hình. Một Query Inspector có thể hiển thị query model và request trung gian chứ không luôn chứng minh được văn bản cuối cùng backend thực thi; cần phân biệt các tầng nếu có macro/plugin xử lý tiếp.

### Không biến “No data” thành “không có lỗi”

| Hiện tượng | Kiểm tra phân biệt |
| --- | --- |
| Pane A có series, pane B `No data` | B có cùng time range/label không? Data source có nhận telemetry không? |
| Prometheus `up = 0` hoặc series mất | Có scrape lỗi, target down, selector sai hoặc series đã stale không? |
| Loki không có log lỗi | Có log thô chưa? `| json` parse được `level` không? Log nằm ngoài retention? |
| Tempo tìm theo service rỗng | Có trace ID đã biết để mở trực tiếp không? Search có độ trễ/sampling không? |
| Query lỗi 401/403 | Danh tính, role, data source permissions và backend auth có phù hợp không? |
| Một phía vẽ nhiều đường ngoài dự kiến | Query có bị gộp/mất label, khác tổ hợp nhãn hoặc All quá rộng không? |

Chỉ khi có bằng chứng rằng nguồn thu thập **đầy đủ, truy vấn đúng và không có bản ghi phù hợp**, việc không thấy một sự kiện mới có giá trị phản bác giả thuyết. Nếu thiếu dữ liệu, kết luận phải là **chưa xác định**.

## 12. Điều tra có kiểm soát: mẫu ghi chép cho mỗi lần Split View

Thay vì ghi “nhìn thấy hai biểu đồ tăng cùng lúc”, dùng một mẫu có thể kiểm chứng:

~~~text
Incident ID:
Thời điểm điều tra:
Grafana version / organization / user role:
Sự cố cần giải thích:
Time range tuyệt đối / timezone:
Trạng thái đồng bộ time range (nếu có):
Giả thuyết H1:
  Pane trái - data source UID / query / time range:
  Pane phải - data source UID / query / time range:
  Kết quả quan sát / labels / đơn vị:
  Bằng chứng ủng hộ:
  Bằng chứng phản bác:
  Điều kiện dữ liệu chưa xác minh:
Giả thuyết H2:
  Pane trái - data source UID / query / time range:
  Pane phải - data source UID / query / time range:
  Kết quả quan sát / labels / đơn vị:
  Bằng chứng ủng hộ:
  Bằng chứng phản bác:
  Điều kiện dữ liệu chưa xác minh:
Trace ID / log timestamp đã kiểm tra:
Kết luận: ỦNG HỘ / BÁC BỎ / CHƯA ĐỦ BẰNG CHỨNG
Bước xác minh tiếp theo:
~~~

Nếu người dùng có quyền, có thể lưu liên kết Explore hoặc chia sẻ dashboard/panel đã tái hiện điều kiện quan sát. Trước khi chia sẻ URL và ảnh chụp, kiểm tra thông tin nhạy cảm: query, labels, trace ID, tenant, đường dẫn nội bộ, token, cookies và nội dung logs. Quyền truy cập vào data source và folder/dashboard vẫn quyết định người nhận xem được gì; link không cấp quyền mới.

## 13. Bài thực hành theo kịch bản: checkout lỗi sau một thay đổi

### 13.1. Dữ liệu đầu vào giả định

Bạn nhận được các bằng chứng sau (UTC):

| Nguồn | Mốc thời gian | Quan sát |
| --- | --- | --- |
| Lịch triển khai | `02:57:00` | Bắt đầu rollout phiên bản checkout mới. |
| Loki checkout | `03:00:01` | Log error `payment request timed out`; có trace ID `c9e0a6028b8442dab4de84995b3ad1f2`. |
| Tempo | `02:59:59.800 → 03:00:01.100` | Trace có span payment kéo dài 1,2 giây và đánh dấu lỗi. |
| Prometheus | `03:00:15` | Counter HTTP 5xx lần đầu tăng ở sample sau thời điểm log. |
| Kube-state-metrics | `02:57 → 03:10` | Metric restart container có thể dùng để kiểm tra, **chưa biết kết quả**. |

Mọi dữ kiện trên là **mô phỏng nhằm luyện phương pháp**, không phải khẳng định về môi trường cụ thể của người học.

### 13.2. Phần A — So sánh metrics với logs

- Pane trái dùng query PromQL rate 5xx tại mục 6.
- Pane phải dùng query LogQL lỗi checkout tại mục 6.
- Chọn `02:55:00Z → 03:10:00Z` cho cả hai pane.
- Tìm mốc tăng lỗi, ghi số series và timestamp của ít nhất một log lỗi.
- Giải thích vì sao metric có thể tăng ở sample muộn hơn log.

**Kết quả học tập mong đợi:** phân biệt sample time với event time; không so số log với số request như một đơn vị đếm.

### 13.3. Phần B — So sánh hai giả thuyết

- Thử H1: ở pane trái giữ log checkout lỗi; pane phải tìm log payment timeout, rồi lấy trace ID để kiểm chứng trong Tempo.
- Thử H2: pane trái hiển thị rate HTTP 5xx; pane phải hiển thị metric container restart (chỉ nếu kube-state-metrics có dữ liệu).
- Với mỗi giả thuyết, ghi **một bằng chứng ủng hộ**, **một bằng chứng có thể phản bác** và **một dữ kiện còn thiếu**.
- Nếu cả H1 và H2 đều có tín hiệu, nêu cách phân biệt: truy vết request cụ thể, so sánh pod bị ảnh hưởng, đối chiếu timestamp rollout và sự kiện restart.

**Đáp án định hướng:** trace nối lỗi checkout với span payment timeout **ủng hộ H1** cho request đã xét. Nó chưa chứng minh mọi lỗi 5xx đều do payment. Nếu có restart gần thời gian lỗi, **H2 vẫn có thể đúng đồng thời**; phải kiểm tra pod tương ứng và tính đại diện của mẫu. Nếu không có metric restart, không được suy ra H2 sai.

### 13.4. Phần C — Kiểm tra dữ liệu và khả năng tái hiện

Thử cố ý đổi một pane sang `Last 1 hour`, giữ pane còn lại ở khoảng tuyệt đối. Ghi lại vì sao so sánh không còn công bằng. Sau đó khôi phục cùng time range, mở Query Inspector và lưu lại hai query thực tế. Thử thay `service="checkout"` bằng một service chắc chắn không có dữ liệu: kết quả No data chỉ phản ánh **điều kiện truy vấn đó**, không phải tình trạng hệ thống.

Cuối bài, học viên cần nộp được:

1. Hai cặp query đã dùng cho H1 và H2, kèm data source UID và time range.
2. Một bảng bằng chứng có nhãn **quan sát / suy luận / phần chưa xác minh**.
3. Trace ID đã kiểm tra hoặc lý do thiếu trace.
4. Kết luận có giới hạn, ví dụ: “Ở request có trace ID X, span payment lỗi trước phản hồi HTTP 500; H1 được ủng hộ cho request này. Chưa đủ mẫu để tổng quát cho mọi 5xx.”

## 14. Lỗi thường gặp khi chia màn hình

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Hai đồ thị trông lệch thời gian | Time range/timezone khác, scrape vs event time, clock skew | Ghi mốc tuyệt đối; kiểm tra timestamp nguồn và đồng bộ thời gian. |
| Cùng query nhưng hai kết quả khác | Data source khác instance, labels, tenant, version hoặc quyền | Kiểm tra UID, endpoint, tổ chức, time range, query options. |
| Đổi filter ở bên phải làm số series khác quá nhiều | Multi-value/All, regex hoặc bộ lọc chưa tương đương | So sánh query đã nội suy và labels trả về. |
| Pane Loki trả logs, pane Prometheus rỗng | Metric khác tên, target mất scrape, query step/cửa sổ sai | Xem `up`, danh sách metric, raw counter và interval. |
| Pane Tempo không tìm thấy trace | Sampling, ingest delay, retention, TraceQL khác phiên bản, quyền | Mở trực tiếp trace ID đã biết; kiểm tra backend và range. |
| Logs hiển thị từ mới đến cũ, người học hiểu ngược | Chiều sort của logs khác timeline | Ghi thứ tự và dựa vào timestamp để phục dựng. |
| Hình dạng hai đường giống nhau nhưng đơn vị khác | req/s so với log count hoặc ms | Ghi units, không so độ cao trên trục Y. |
| Đang dùng dashboard variable nhưng query Explore rỗng | Biến chưa được mang sang Explore hoặc nội suy khác | Kiểm tra query thực tế, thay bằng giá trị literal kiểm chứng. |
| Split View chạy chậm | Hai query nặng, All quá rộng, time range dài | Thu hẹp phạm vi, giảm cardinality, điều chỉnh range, inspect Stats. |
| Link chia sẻ không mở cùng dữ liệu | Thiếu from/to, quyền, UID hoặc biến đã thay đổi | Lưu query, mốc tuyệt đối, quyền và xác minh từ tài khoản đích. |

## 15. Checklist trước khi đưa giả thuyết vào báo cáo sự cố

- [ ] Hai phía dùng đúng **data source UID**, môi trường và tập nhãn cần đối chiếu.
- [ ] Đã ghi `from/to` tuyệt đối và **timezone**; kiểm tra trạng thái time sync nếu có.
- [ ] Đã phân biệt **counter/rate, log entry và trace/span** cùng units tương ứng.
- [ ] Đã kiểm tra scrape interval, query step/range selector và độ phân giải của dữ liệu.
- [ ] Đã xác nhận giá trị variables, bộ lọc, regex, query thật sau nội suy.
- [ ] Mỗi pane đã chạy thành công; không nhầm lỗi query/permission với No data.
- [ ] Đã mở Query Inspector hoặc dữ liệu thô để xác minh labels và timestamps.
- [ ] Tìm được ít nhất một **trace ID hoặc định danh request** khi kết luận về cùng một giao dịch.
- [ ] Với mỗi giả thuyết, ghi đủ bằng chứng ủng hộ, phản bác và điều kiện chưa xác minh.
- [ ] Đã cân nhắc sampling, ingest delay, retention, clock skew và các tín hiệu bị thiếu.
- [ ] Báo cáo nêu phạm vi kết luận và tránh khẳng định nhân quả chỉ vì hai đường trùng thời điểm.
- [ ] Liên kết/ảnh chụp được chia sẻ đã loại bỏ thông tin nhạy cảm và giữ điều kiện tái hiện.

## 16. Tài liệu tham khảo

Các nguồn chính thức sau hữu ích khi đối chiếu giao diện và cú pháp của **phiên bản Grafana, Prometheus, Loki và Tempo đang chạy**:

- Grafana Explore: https://grafana.com/docs/grafana/latest/visualizations/explore/
- Grafana Explore Inspector: https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/
- Grafana Prometheus data source và query editor: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana Loki data source và LogQL: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Prometheus query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Loki LogQL: https://grafana.com/docs/loki/latest/query/
- Tempo TraceQL: https://grafana.com/docs/tempo/latest/traceql/

Tài liệu dùng nhánh `latest` có thể mô tả menu hoặc tính năng mới hơn bản triển khai. Hãy ghi chính xác phiên bản, data source plugin, quyền người dùng và điều kiện query khi áp dụng hướng dẫn thực tế.
