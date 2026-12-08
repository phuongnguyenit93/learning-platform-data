# Chạy và điều chỉnh truy vấn trong Explore

## 1. Mục tiêu bài học

Trong chương **Explore và Drilldown** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, **Grafana Explore** là không gian để kỹ sư đặt câu hỏi trực tiếp với dữ liệu trước khi quyết định tạo dashboard, alert hay điều tra sâu một sự cố. Người học có thể dùng Explore để truy vấn **metrics** từ Prometheus/nguồn tương thích, tìm **logs** trong Loki và xem **traces** qua Tempo; mỗi loại backend có trình soạn truy vấn và cấu trúc dữ liệu khác nhau.

Sau khi hoàn thành, người học có thể:

1. Mở Explore, chọn đúng data source và chạy truy vấn đầu tiên với khoảng thời gian rõ ràng.
2. Chuyển giữa **Builder** và **Code** (khi plugin hỗ trợ), điều chỉnh điều kiện, label, phép tổng hợp và bộ lọc theo từng bước.
3. Sử dụng **time range**, **Run query**, **refresh**, **instant/range**, giới hạn log và độ phân giải truy vấn phù hợp.
4. Dùng **Split view** (nếu khả dụng) để so sánh truy vấn hoặc đối chiếu hai tín hiệu trong cùng ngữ cảnh thời gian.
5. Đọc kết quả, xử lý **No data**, lỗi cú pháp, lỗi kết nối hoặc truy vấn tốn tài nguyên bằng **Query inspector** và kiểm tra backend.
6. Từ một chỉ số bất thường, thu hẹp tới log và trace liên quan, lưu lại câu truy vấn đủ để đồng nghiệp có thể tái hiện.

**Phạm vi:** Bài học tập trung vào **thao tác và điều chỉnh truy vấn trong Explore**. Panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning được nhắc đến khi giúp quá trình tìm nguyên nhân sự cố; việc thiết kế dashboard hoặc cấu hình từng tính năng là bước tiếp theo.

> **Điều kiện cần:** Grafana có sẵn ít nhất một data source hoạt động và tài khoản có quyền truy vấn. Các ví dụ sử dụng tên metric, label và service **minh họa**. Nếu môi trường của bạn chỉ có Prometheus self-scrape thì hãy thực hành nhánh Prometheus; phần Loki/Tempo chỉ chạy được khi những backend ấy **đã nhận logs/traces thật**. Không có dữ liệu đầu vào thì Explore không tự sinh ra sự kiện.

## 2. Explore là gì và khi nào dùng?

Trong dashboard, một panel thường trả lời câu hỏi đã được thiết kế sẵn, chẳng hạn “Tỉ lệ lỗi HTTP của checkout trong 30 phút gần đây là bao nhiêu?”. Trong **Explore**, người điều tra có thể đổi câu hỏi liên tục: “Lỗi chỉ tăng ở route nào?”, “Có log timeout nào cùng thời điểm?”, “Trace chậm đang bị nghẽn ở span nào?”.

| Thành phần trong Explore | Tác dụng | Sai lầm thường gặp |
|---|---|---|
| **Data source picker** | Chọn Prometheus, Loki, Tempo hoặc nguồn khác | Viết PromQL trong Loki hoặc LogQL trong Prometheus |
| **Query editor** | Nhập hoặc xây dựng biểu thức truy vấn | Dùng metric/label đoán theo ví dụ mà không kiểm tra dữ liệu |
| **Builder / Code** | Chọn biểu thức qua UI hoặc viết cú pháp trực tiếp khi plugin hỗ trợ | Nghĩ mọi backend có cùng một loại Builder |
| **Time range** | Quy định khoảng thời gian xét dữ liệu | Dùng `Last 5 minutes` để tìm sự cố xảy ra hôm qua |
| **Run query / Refresh** | Gửi truy vấn và cập nhật kết quả | Nghĩ thay bộ lọc luôn đồng nghĩa request đã chạy |
| **Visualization / Table / Logs / Traces** | Xem kết quả bằng dạng hiển thị phù hợp | Nhầm đơn vị rate, counter hoặc timestamp |
| **Split view** | Đặt hai truy vấn cạnh nhau để so sánh | So sánh hai bên khác time range hoặc môi trường mà không nhận ra |
| **Query inspector** | Xem request, response, lỗi và dữ liệu thô khi được hỗ trợ | Kết luận backend không có dữ liệu chỉ dựa vào panel trống |

Một chu kỳ làm việc hiệu quả:

~~~mermaid
flowchart LR
    A[Đặt câu hỏi cụ thể] --> B[Chọn data source và time range]
    B --> C[Chạy truy vấn đơn giản nhất]
    C --> D{Có kết quả đáng tin cậy?}
    D -->|Chưa| E[Kiểm tra label, cú pháp, quyền,<br/>time range và backend]
    E --> B
    D -->|Có| F[Thêm một điều kiện hoặc<br/>một phép tổng hợp]
    F --> G[Đối chiếu logs / traces,<br/>ghi lại bằng chứng]
~~~

Mỗi vòng thay đổi **một giả thuyết hoặc một điều kiện chính** giúp bạn biết chính xác bộ lọc nào làm dữ liệu biến mất.

## 3. Chuẩn bị: xác nhận đúng nguồn và khả năng truy vấn

Trước khi chạy biểu thức phức tạp, hãy kiểm tra:

- **Quyền:** tài khoản có thể mở Explore và query data source dự kiến; quyền trên dashboard/folder không tự bảo đảm quyền ở backend.
- **Nguồn:** trong **Connections → Data sources** (tên mục tùy phiên bản), data source cần thiết đã được cấu hình với URL, TLS/auth và UID phù hợp.
- **Dữ liệu:** Prometheus đã scrape target, Loki đã ingest log, Tempo đã ingest trace; Save & test thành công chỉ kiểm tra kết nối, không chứng minh service `checkout` đang phát dữ liệu.
- **Khoảng thời gian:** biết thời điểm xảy ra sự cố, múi giờ và retention của backend. Dùng khoảng UTC rõ ràng khi trao đổi qua nhiều khu vực.
- **Nhãn thực tế:** metric có thể dùng `job`, `service`, `service_name`, `namespace`, `status` hay `code` tùy instrumentation; không được mặc định mọi hệ thống dùng cùng tên.

### 3.1. Mở Explore

1. Đăng nhập Grafana, mở mục **Explore** từ thanh điều hướng; giao diện hoặc quyền truy cập có thể khác theo phiên bản/role.
2. Trong **Data source picker**, chọn nguồn muốn kiểm tra, ví dụ `Prometheus Lab`.
3. Chọn khung thời gian **Last 15 minutes** nếu đang kiểm tra dữ liệu mới; chọn **Absolute time range** nếu điều tra sự cố đã biết mốc.
4. Mở trình soạn truy vấn, nhập biểu thức tương ứng, chọn **Run query** hoặc thao tác tương đương.
5. Đối chiếu cả **dữ liệu** và **thời gian** trên kết quả trước khi thêm bộ lọc.

**Điểm kiểm tra đầu tiên:** nếu có Prometheus tự scrape, chạy:

~~~promql
up
~~~

Giá trị `up=1` biểu thị scrape target đó thành công ở lần gần nhất; `up=0` là scrape không thành công. `No data` có thể do chưa cấu hình target, sai data source hoặc khoảng thời gian không chứa mẫu. Với Loki/Tempo, phải kiểm tra bằng log/trace có thật tương ứng.

## 4. Làm chủ time range, chế độ chạy và độ phân giải

### 4.1. Relative và absolute time range

Trong góc chọn thời gian của Explore, các preset phổ biến gồm **Last 5 minutes**, **Last 15 minutes**, **Last 1 hour**, **Last 6 hours** hoặc khoảng tuyệt đối.

| Trường hợp | Nên chọn | Lý do |
|---|---|---|
| Kiểm tra service vẫn đang phát metrics | Last 15 minutes | Đủ vài chu kỳ scrape để xác nhận dữ liệu |
| Sự cố đang diễn ra, cần quan sát tác động | Last 30 minutes hoặc Last 1 hour | Thấy được trước và trong giai đoạn bất thường |
| Sự cố đã kết thúc lúc 14:20 UTC | Khoảng tuyệt đối, ví dụ 14:00–14:40 UTC | Dữ liệu không “trôi” khi thời gian hiện tại thay đổi |
| Tìm trace ID đã biết | Khoảng bao quanh thời điểm trace được ghi | Giảm phạm vi tìm kiếm và tránh quét vô ích |

Với dashboard/Explore ở chế độ Browser time, “14:20” có thể là giờ địa phương; khi gửi runbook cho đội khác, nên ghi rõ timestamp như `2026-12-08T14:20:00Z`. **Đổi timezone hiển thị** không sửa timestamp đã ingest sai.

### 4.2. Instant query và range query trong Prometheus

Với cùng biểu thức:

~~~promql
up{job="prometheus"}
~~~

- **Instant** đánh giá tại một thời điểm, thích hợp để hỏi “target hiện ở trạng thái nào?”.
- **Range** đánh giá nhiều thời điểm trong một khoảng, thích hợp vẽ đường `up` theo thời gian để tìm khi nào target bị DOWN.

Một điểm dữ liệu tại thời điểm hiện tại và một biểu đồ lịch sử không có ý nghĩa hoàn toàn giống nhau. Một target có `up=1` **bây giờ** vẫn có thể từng `up=0` trong 20 phút trước.

### 4.3. Step, interval và refresh

Đối với metrics, **step** là khoảng cách giữa các thời điểm đánh giá của range query; khác với **scrape interval** (chu kỳ Prometheus thu thập mẫu). Grafana có thể tính step từ độ rộng khung thời gian, kích thước hiển thị và cấu hình Min interval/Max data points. Chọn step quá lớn có thể che khuất biến đổi ngắn, nhưng step quá nhỏ trên khoảng rất dài làm tăng số điểm và chi phí truy vấn.

Nếu truy vấn dùng phép tính rate, `[$__rate_interval]` (khi được plugin Prometheus hỗ trợ) thường là lựa chọn tiện lợi vì Grafana suy ra cửa sổ rate từ interval/scrape interval cấu hình. `$__interval` là biến macro phục vụ độ phân giải hiển thị, **không phải lúc nào cũng thích hợp** để thay trực tiếp cho cửa sổ `rate()`.

**Refresh** gửi lại truy vấn theo chu kỳ hoặc thủ công; không buộc backend phải nhận thêm dữ liệu. Hạn chế bật auto-refresh vài giây trên truy vấn logs rộng, đặc biệt khi nhiều người dùng cùng truy vấn backend production.

## 5. Prometheus: điều chỉnh PromQL từ đơn giản đến có mục tiêu

Chọn một data source kiểu Prometheus trong Explore. Trình soạn có thể hỗ trợ **Builder** để chọn metric, label filter, operation và **Code** để viết PromQL trực tiếp. Vị trí chuyển chế độ thay đổi theo phiên bản. Nếu biểu thức chưa quen, Builder giúp tránh lỗi dấu ngoặc; Code phù hợp với phép tổng hợp/phép toán phức tạp. Khi chuyển chế độ, luôn **kiểm tra biểu thức cuối cùng** vì không phải mọi cấu trúc phức tạp đều được Builder biểu diễn đầy đủ.

### 5.1. Mức 1 — Xem metric gốc

~~~promql
up
~~~

Chạy với **Last 15 minutes**. Xem legend/labels của các series. Nếu có nhiều instance, thêm điều kiện vào biểu thức:

~~~promql
up{job="prometheus"}
~~~

Thêm bộ lọc `job="prometheus"` không làm Grafana “phát hiện” một job mới; nó chỉ chọn những series **đã có** nhãn và giá trị ấy.

### 5.2. Mức 2 — Lọc dịch vụ và tính tốc độ request

Với ứng dụng đã instrument một counter `http_requests_total` có label `service="checkout"`, truy vấn:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Ý nghĩa:

1. `http_requests_total` là **counter** tăng theo số request.
2. `{service="checkout"}` giới hạn các series có label khớp.
3. `rate(...[5m])` ước lượng **số request mỗi giây**, xử lý reset counter; cửa sổ 5 phút làm mượt các biến động ngắn.
4. `sum(...)` cộng tất cả series đáp ứng bộ lọc thành tốc độ toàn dịch vụ.

Truy vấn này chỉ chạy được khi metric và label ví dụ tồn tại. Nếu không biết label đúng, dùng autocomplete/metric browser của data source, quan sát metric thực tế hoặc hỏi người quản trị instrumentation.

### 5.3. Mức 3 — Phân rã theo nhóm để tìm phạm vi lỗi

~~~promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Biểu thức trả về tốc độ request theo label `route`, **nếu metric thật có label ấy**. Khi số series tăng cao vì nhãn route mang ID động (ví dụ `/orders/12345`), truy vấn có thể nặng và khó đọc; instrumentation nên dùng route đã chuẩn hóa như `/orders/{id}`.

Để tìm tốc độ request 5xx nếu metric có label `status`:

~~~promql
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
~~~

`=~"5.."` dùng regex match một chuỗi 3 ký tự bắt đầu bằng 5, ví dụ 500 hoặc 503. Một số hệ thống dùng `code`/`status_code` thay vì `status`. Nếu label không đúng, kết quả có thể rỗng dù ứng dụng thật có lỗi.

### 5.4. Mức 4 — Tỉ lệ lỗi

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Kết quả là **tỉ lệ từ 0 đến 1**, không phải phần trăm đã nhân 100. Nếu mẫu số không có dữ liệu hoặc bằng 0, kết quả có thể trống/NaN; đừng diễn giải `No data` thành “tỉ lệ lỗi bằng 0%”. Đặt visualization/units thích hợp khi đưa vào panel.

### 5.5. Khi cần thay cửa sổ

~~~promql
sum(rate(http_requests_total{service="checkout"}[1m]))
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**Đây là hai truy vấn độc lập**, hãy chạy từng dòng riêng hoặc tạo hai query rows phù hợp thay vì dán cả hai như một biểu thức PromQL. Cửa sổ **1m** phản ứng nhanh nhưng có thể dao động mạnh, nhất là khi scrape interval dài; **5m** làm mượt nhưng phản ứng chậm hơn. Nếu scrape interval là 30 giây, cửa sổ 1 phút chỉ có ít điểm; lựa chọn `$__rate_interval` được Grafana hỗ trợ có thể an toàn hơn cho dashboard nhiều thang thời gian.

**Cần nhớ:** đổi query có thể ảnh hưởng cả **đơn vị** và **ý nghĩa**. Counter thô, `rate` (request/s) và tỉ lệ lỗi (%) là ba đại lượng khác nhau.

## 6. Loki: từ label selector đến lọc nội dung log

Chọn data source **Loki** trong Explore. Query editor có thể hỗ trợ chọn labels, dựng filter hoặc chuyển sang **Code** để viết **LogQL**. Hãy bắt đầu bằng selector **hẹp** rồi mới thêm điều kiện nội dung.

### 6.1. Mức 1 — Chọn stream logs

~~~logql
{service_name="checkout"}
~~~

Biểu thức chọn các log streams có label `service_name="checkout"`. Điều kiện này chỉ đúng khi pipeline ingest gắn đúng label ấy; ứng dụng khác có thể dùng `app`, `service`, `job`, `k8s_container_name`...

Chọn time range quanh sự cố, ví dụ **Last 30 minutes**, và đặt **log line limit** ở mức vừa phải khi giao diện có tùy chọn. Số dòng hiển thị giới hạn **kết quả trả về**, không làm dữ liệu backend biến mất.

### 6.2. Mức 2 — Lọc đúng log nghi vấn

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

`|= "ERROR"` lọc dòng chứa chuỗi `ERROR`; kiểu lọc này phân biệt chữ hoa/chữ thường theo ngữ nghĩa lọc chuỗi. Nếu log dùng chữ `error` thường, biểu thức trên có thể bỏ sót. Có thể dùng regex khi thật sự cần:

~~~logql
{service_name="checkout"} |~ "(?i)error|timeout"
~~~

`(?i)` bật so khớp không phân biệt hoa/thường trong regex được hỗ trợ. Regex có thể tốn chi phí hơn lựa chọn label/chứa chuỗi đơn giản; ưu tiên phạm vi stream nhỏ trước.

### 6.3. Mức 3 — Parse JSON có cấu trúc

Nếu một dòng log có dạng:

~~~json
{"level":"error","service_name":"checkout","status":503,"trace_id":"4bf92f3577b34da6a3ce929d0e0e4736"}
~~~

Có thể thử:

~~~logql
{service_name="checkout"} | json | level="error"
~~~

Pipeline `| json` trích trường từ **nội dung log JSON** để dùng trong filter. Trường `level` từ JSON khác với label stream đã được index tại bước ingest. Nếu log không phải JSON hợp lệ, cần xem parse error và chọn parser phù hợp (ví dụ `logfmt` khi dữ liệu có dạng logfmt); không tự coi mọi trường trong log body là indexed label.

Sau khi tìm được `trace_id`, có thể mở trace tương ứng nếu Grafana đã cấu hình **derived fields / correlations** từ Loki sang Tempo. Nếu chưa có, sao chép trace ID để tra trong Tempo theo quyền và dữ liệu cho phép.

### 6.4. Mức 4 — Tổng hợp số log lỗi theo thời gian

~~~logql
sum by (service_name) (
  count_over_time({service_name="checkout"} |= "ERROR" [5m])
)
~~~

Đây là **metric query trong LogQL**: đếm log lines thỏa điều kiện trong mỗi cửa sổ 5 phút, sau đó cộng theo service. Đơn vị là **số dòng trong cửa sổ**, không phải request/giây. Tránh đánh đồng số log với số request lỗi: một request có thể sinh nhiều dòng log hoặc không ghi dòng nào.

### 6.5. Vì sao Explore chỉ hiển thị một phần log?

Loki có giới hạn số dòng/byte, thời gian truy vấn, retention và khả năng trả kết quả. Khi điều tra, hãy:

- Thu hẹp **time range** và **label selector** trước khi tăng limit.
- Lọc bằng label có sẵn, sau đó thêm `|=`/`|~`/parser; tránh selector quá rộng hoặc regex quét toàn bộ log.
- Nhận biết các dòng bị bỏ qua vì limit khác với **No data** hoàn toàn.
- Kiểm tra **timestamp nguồn** và độ trễ ingest; log xuất hiện ngoài khoảng quan sát có thể do parser timezone sai.

## 7. Tempo: tìm và mở trace phục vụ điều tra

Chọn data source **Tempo** trong Explore. Tùy phiên bản, giao diện có thể hỗ trợ tìm theo **Trace ID**, **Search** với các thuộc tính hoặc **TraceQL** ở dạng Code/Builder. Trace không phải chuỗi counter hay dòng log: đó là tập các **span** có thời điểm bắt đầu, kết thúc, quan hệ cha–con và attributes.

### 7.1. Mở trace bằng ID có thật

Nếu log chứa `trace_id`, chọn chế độ tìm theo **Trace ID**, dán ID hợp lệ và chạy. Kết quả có thể hiển thị waterfall, service/operation, độ trễ từng span và trạng thái lỗi.

Nếu trả **Trace not found**, kiểm tra:

1. ID có bị cắt, thêm dấu cách hoặc copy nhầm span ID không?
2. Grafana đang chọn đúng Tempo backend/tenant và tài khoản có quyền query không?
3. Trace có được ingest và còn trong retention không? Có bị sampling/collector drop không?
4. Data link hoặc correlation có dẫn sang **đúng data source UID** không?

### 7.2. Tìm trace bằng TraceQL

Với Tempo hỗ trợ TraceQL, ví dụ truy vấn theo resource attribute:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Đây là ví dụ chỉ có kết quả nếu spans được gắn `service.name="checkout"` theo cấu trúc resource attribute của nguồn. Hãy thu hẹp khoảng thời gian, dùng autocomplete/attribute browser của plugin (nếu có) và kiểm tra giới hạn kết quả. Có thể thêm điều kiện duration hoặc span attribute sau khi biết schema thực tế của hệ thống.

**Khi đọc trace:** nhìn vị trí span chậm, quan hệ service gọi service, thời gian chờ mạng/database và span có error. Một trace không nhất thiết đại diện cho toàn bộ request của mọi người dùng vì có thể áp dụng sampling; không dùng một trace đơn lẻ để khẳng định tỉ lệ lỗi của cả dịch vụ.

### 7.3. Tại sao chọn Tempo nhưng không có TraceQL?

Khả năng Search/TraceQL phụ thuộc phiên bản Grafana, Tempo, cấu hình backend, quyền và giao diện plugin. Trong trường hợp chỉ có thể tra Trace ID, vẫn có thể thực hành điều tra từ log có trace_id. **Không tự coi việc thiếu tùy chọn TraceQL là do Grafana không có khả năng xem traces.**

## 8. Builder và Code: cách chỉnh truy vấn có kiểm soát

Builder hữu ích khi cần khám phá metric names, labels, operators, field filters hoặc cấu trúc truy vấn mà plugin hỗ trợ. Code cho phép viết đầy đủ biểu thức và sao chép chính xác vào tài liệu kỹ thuật.

| Nhu cầu | Chọn cách nào trước? | Cách xác minh |
|---|---|---|
| Chưa biết tên metric/label | Builder, autocomplete hoặc browser của data source | Xem metric/label thật trước khi thêm filter |
| Truy vấn PromQL có phép cộng/tỉ lệ/nhóm | Code | Chạy từng phần của biểu thức, đối chiếu unit |
| Chọn Loki labels rồi lọc một chuỗi log | Builder nếu hỗ trợ | Chuyển Code để đọc selector và pipeline tạo ra |
| TraceQL nhiều điều kiện | Builder hoặc Code tùy plugin | Kiểm tra cú pháp, schema attribute, cửa sổ thời gian |
| Chia sẻ câu truy vấn để tái hiện | Code/copy exact query | Ghi kèm data source và time range |

**Nguyên tắc điều chỉnh tăng dần:** chạy query gốc → thêm một selector label → chạy lại → thêm phép lọc nội dung/aggregation → chạy lại → so kết quả. Nếu một bước làm kết quả trống, quay về biểu thức ngay trước bước đó để kiểm tra giả thuyết.

Một biểu thức Grafana dùng macro như `$__rate_interval` không nhất thiết chạy nguyên văn trong UI Prometheus độc lập; đây là macro do Grafana nội suy. Tương tự, **dashboard variables** như `$service` có thể không có cùng ngữ cảnh khi mở một phiên Explore độc lập. Khi chia sẻ query sang công cụ khác, thay macro và biến bằng giá trị rõ ràng hoặc dùng cơ chế tương thích của công cụ đó.

## 9. Split view: so sánh mà vẫn giữ ngữ cảnh

Khi giao diện hỗ trợ, **Split view** chia Explore thành hai vùng query riêng. Người học có thể:

- Chọn **cùng Prometheus** hai bên để so biểu thức trước/sau khi thêm filter.
- Chọn **Prometheus bên trái, Loki bên phải** để đối chiếu đỉnh lỗi với log trong cùng giai đoạn.
- Chọn **Loki bên trái, Tempo bên phải** để tìm trace ID và mở waterfall.

Ví dụ so sánh hai truy vấn:

| Bên trái: tổng request/s | Bên phải: HTTP 5xx request/s |
|---|---|
| `sum(rate(http_requests_total{service="checkout"}[5m]))` | `sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))` |

Cả hai phải dùng **cùng thời gian và backend/tenant có chủ đích**. Nếu một bên là production, một bên là staging hoặc bước `step` khác đáng kể, kết luận từ hai biểu đồ có thể sai.

### 9.1. Thao tác

1. Trong Explore, cấu hình truy vấn đầu tiên và chạy thành công.
2. Chọn **Split** hoặc **Split view** ở giao diện đang dùng.
3. Ở ô thứ hai, chọn data source và chạy truy vấn so sánh.
4. Đồng bộ/đối chiếu **time range** ở hai ô; nếu UI cho phép liên kết thời gian hoặc dùng cùng một khung thời gian, xác nhận trạng thái ấy.
5. Di chuột vào cùng mốc để xem chênh lệch, sau đó ghi lại kết quả bằng timestamp UTC và query nguyên văn.

Nếu không có nút Split trong phiên bản/role hiện tại, có thể dùng hai phiên Explore/tab song song và **đặt cùng khoảng tuyệt đối**. Mục tiêu là so sánh nhất quán, không phụ thuộc vào tên nút.

## 10. Từ metric bất thường đến log và trace: quy trình drilldown

Giả sử `checkout` bắt đầu có nhiều HTTP 5xx lúc **2026-12-08T03:15:00Z**. Đây là ví dụ minh họa; các lệnh cần metric và labels có thật trong hệ thống.

### Bước 1 — Xác nhận biến động bằng metric

Chọn Prometheus, đặt khoảng tuyệt đối **03:05–03:25 UTC** cùng ngày, rồi chạy:

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
~~~

Đọc đơn vị là request lỗi/giây. So với tổng request/giây để xác định lỗi tăng tuyệt đối hay do lưu lượng tăng. Nếu có label `route`, thử phân rã theo route để xác định điểm nóng.

### Bước 2 — Mở Loki trong cùng khung thời gian

Trong Split view hoặc Explore mới, chọn Loki, giữ **03:05–03:25 UTC**:

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

Nếu có log, mở chi tiết dòng lỗi và đọc các field về `trace_id`, `route`, `status`, `error_type`. Trường hợp không có log, kiểm tra log level, label selector, độ trễ ingest và retention; không suy ra “không có lỗi” chỉ từ query rỗng.

### Bước 3 — Theo dấu bằng Tempo

Khi có trace ID từ log hoặc exemplar/correlation đã cấu hình, chọn Tempo và tra ID. Mở trace để xem span nào chậm/lỗi. Nếu chưa có trace ID, thử TraceQL trên thuộc tính service ở cùng khoảng thời gian:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Kết quả tra bằng thuộc tính có thể là một **tập trace ứng viên**. Cần đối chiếu thời điểm, request attributes và trace ID trước khi kết luận trace nào liên quan tới log cụ thể.

### Bước 4 — Kiểm tra hướng giả thuyết

Ví dụ metrics 5xx tăng tại route checkout payment, logs liên tiếp có `payment timeout` và trace cho thấy span gọi payment provider mất nhiều thời gian. Khi đó có **bằng chứng đồng thời** cho giả thuyết nghẽn downstream; vẫn cần xét tracing sampling, tên nhãn, retry và log của dependency trước khi kết luận nguyên nhân gốc.

~~~mermaid
flowchart TD
    M[Prometheus: tỉ lệ hoặc tốc độ 5xx tăng] --> T[Chốt time range UTC và service]
    T --> L[Loki: lọc logs lỗi]
    L --> I{Có trace_id?}
    I -->|Có| P[Tempo: mở trace theo ID]
    I -->|Không| S[TraceQL theo service/time<br/>nếu backend hỗ trợ]
    S --> P
    P --> H[Đối chiếu spans, logs và metric<br/>đánh giá giả thuyết]
~~~

**Vai trò của liên kết tín hiệu:** derived fields/correlations (Loki → Tempo), trace-to-logs, exemplars (metrics → trace), data links hoặc plugin tích hợp có thể rút ngắn thao tác. Để hoạt động cần instrumentation dùng cùng trace context, đúng data source UID, cấu hình liên kết và phân quyền. Nếu liên kết chưa có, Explore vẫn cho phép điều tra **thủ công** theo timestamp, nhãn và trace ID.

## 11. Quan sát request thực tế với Query inspector

Khi truy vấn lỗi hoặc trả kết quả bất ngờ, hãy mở **Query inspector** hoặc mục **Inspect** tương ứng với phiên bản Explore/panel. Công cụ có thể hiện request đã gửi, phản hồi, thời gian thực thi, dạng dữ liệu, stats và thông báo lỗi; trường hiển thị khác nhau theo plugin.

Kiểm tra lần lượt:

1. **Data source/UID**: request có gửi tới Prometheus/Loki/Tempo đúng môi trường không?
2. **Biểu thức thực**: macro và variable được nội suy ra gì? Có thiếu dấu ngoặc, đổi label hoặc thêm filter không?
3. **Khoảng UTC start/end**: truy vấn có thật sự bao quanh thời điểm sự cố không?
4. **Step/interval/limit**: số điểm hoặc số dòng có bị giới hạn do cấu hình không?
5. **HTTP/permission**: có lỗi `401`/`403`, `404`, `429`, timeout hoặc backend unavailable không?
6. **Raw result**: backend có trả series/streams/traces mà visualization không hiện đúng không?

Không chia sẻ Query inspector nguyên vẹn nếu request/response có URL nội bộ, query chứa dữ liệu nhạy cảm hoặc thông tin xác thực. Khi tạo ticket, chỉ trích phần cần thiết và xóa secret/token.

### 11.1. Phân biệt bốn kiểu kết quả

| Quan sát | Ý nghĩa ban đầu | Bước tiếp theo |
|---|---|---|
| Có series/log/trace | Query và data source đã trả kết quả | Kiểm tra nhãn, đơn vị, time range, mức độ liên quan |
| **No data** / empty result | Truy vấn không khớp dữ liệu ở phạm vi đang chọn | Bỏ dần filter, mở rộng time range, kiểm tra ingest |
| **Parse/query error** | Cú pháp sai hoặc thao tác không được backend hỗ trợ | Đọc thông báo, chạy biểu thức tối giản, xem plugin/query language |
| **Network/permission error** | Request không tới được backend hoặc bị từ chối | Kiểm tra URL, TLS, token, RBAC, tenant và giới hạn truy vấn |

**No data không bằng “hệ thống ổn định”.** Ví dụ lọc logs theo `|= "ERROR"` nhưng ứng dụng chỉ ghi `error` có thể tạo kết quả trống dù lỗi đang xảy ra.

## 12. Giữ truy vấn nhanh, an toàn và tái hiện được

### 12.1. Điều chỉnh hiệu suất

- **Bắt đầu hẹp:** lọc service/namespace/tenant và time range cụ thể trước khi thêm biểu thức nặng.
- **Metrics:** hạn chế nhóm theo nhãn cardinality cao như request ID, user ID, raw URL; kiểm tra step, range vector, `$__rate_interval` và số series trả về.
- **Logs:** dùng label selector có chọn lọc trước `|=`, parser và regex; giới hạn số dòng; không quét nhiều ngày logs production chỉ để tìm một dòng.
- **Traces:** ưu tiên Trace ID nếu đã có; nếu tìm bằng TraceQL, thu hẹp thời gian, service, duration/attributes phù hợp và giới hạn kết quả.
- **Refresh:** tránh auto-refresh dày trên query nặng; query backend có thể chịu rate limit hoặc timeout.
- **Quyền:** không dùng nguồn dữ liệu rộng hơn mức được phép; hiểu chính sách multi-tenant và quyền query data source/backend.

### 12.2. Ghi lại bằng chứng để người khác tái hiện

Một ghi chú sự cố tốt nên gồm:

~~~text
Incident: checkout HTTP 5xx
Time range (UTC): 2026-12-08T03:05:00Z to 2026-12-08T03:25:00Z
Grafana source: Prometheus Main (metrics-main), Loki Main (logs-main)
PromQL: sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
LogQL: {service_name="checkout"} |= "ERROR"
Trace: trace ID thực tế nếu có, Tempo data source / tenant
Quan sát: ghi giá trị, nhãn, số log, thời điểm, thao tác đã kiểm tra
~~~

Ví dụ trên dùng các giá trị minh họa. **Không** ghi mật khẩu, token hay nội dung log nhạy cảm vào ticket công khai. Thời gian và query đầy đủ giúp người tiếp nhận kiểm tra được cùng tập dữ liệu thay vì đoán “khoảng lúc nãy”.

Khi xác định được một query có ích lâu dài, có thể chuyển nó thành **dashboard panel** hoặc cơ sở cho **alert rule** sau khi kiểm tra ngữ nghĩa, quyền, cardinality và chi phí. Explore dành cho tìm hiểu; dashboard/alerting dành cho theo dõi lặp lại.

## 13. Bài tập thực hành

### Bài tập A — Metrics: ba lần tinh chỉnh

Trong Explore với Prometheus:

1. Chạy `up` và xác định label `job`/`instance` của target đang có.
2. Lọc đúng một job: `up{job="prometheus"}` nếu môi trường có job đó.
3. Chuyển instant/range để quan sát trạng thái hiện tại và diễn biến trong 15 phút.

**Câu hỏi:** `up=1` hiện tại có loại trừ khả năng target DOWN 10 phút trước không? Vì sao?

**Định hướng:** không; instant query chỉ phản ánh thời điểm đánh giá, range query cho thấy lịch sử khi đủ mẫu/retention.

### Bài tập B — Logs: từ stream đến filter

Với Loki đã có log ứng dụng:

1. Chọn stream theo nhãn service thật trong hệ thống.
2. Thêm một filter chứa chuỗi lỗi, ghi số log hoặc những dòng thay đổi.
3. Thử thay chữ hoa/thường, sau đó kiểm tra cách sử dụng regex khi cần.
4. Chọn một log và đối chiếu timestamp UTC của nó với mốc sự cố.

**Câu hỏi:** vì sao kết quả có thể rỗng sau khi thêm `|= "ERROR"` dù stream vẫn có log?

**Định hướng:** log không chứa chuỗi hoa `ERROR`, nhãn/time range sai, không có lỗi trong phạm vi đã chọn hoặc log đã bị lọc bởi điều kiện khác.

### Bài tập C — Split view và truy vết

Nếu có đủ backend:

1. Chọn Prometheus ở bên trái, Loki ở bên phải, cùng khoảng thời gian.
2. Chạy biểu thức HTTP 5xx rate và log filter `ERROR` theo service.
3. Tìm log có trace ID; tra trong Tempo hoặc mở bằng correlation có sẵn.
4. Ghi lại ít nhất một quan sát được xác nhận và một giả thuyết chưa được chứng minh.

**Câu hỏi:** nếu Tempo không tìm thấy trace, nên kiểm tra gì trước khi kết luận không xảy ra request?

**Định hướng:** ID, thời gian, ingest/sampling, retention, đúng data source/tenant và quyền; không thấy trace không đủ phủ định request.

### Bài tập D — Chẩn đoán No data

Một kỹ sư chạy:

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
~~~

Explore trả **No data**, trong khi panel khác có tổng request. Hãy mô tả cách thu hẹp nguyên nhân theo thứ tự.

**Định hướng:** kiểm tra cùng nguồn/tenant/time range → thử metric không filter → thêm `service` → xem các label status thực → kiểm tra có series 5xx hay không → xác nhận metric là counter và cửa sổ rate đủ mẫu. Không sửa dashboard timezone hay tăng refresh rate một cách ngẫu nhiên.

### Checklist hoàn thành

- [ ] Mở Explore, chọn đúng data source và chạy query đơn giản có dữ liệu.
- [ ] Biết dùng time range tương đối/tuyệt đối và ghi mốc UTC khi chia sẻ.
- [ ] Điều chỉnh được ít nhất một PromQL query qua label, `rate` và aggregation.
- [ ] Điều chỉnh được LogQL từ label selector sang content filter khi có Loki.
- [ ] Biết tra trace ID hoặc dùng TraceQL khi Tempo hỗ trợ và có traces.
- [ ] Biết so hai truy vấn trong Split view hoặc hai phiên Explore cùng thời gian.
- [ ] Phân biệt No data, lỗi cú pháp, lỗi quyền/mạng và kết quả bị giới hạn.
- [ ] Ghi được một query, data source, UTC time range và quan sát để tái hiện.

## 14. Tài liệu tham khảo chính thức

- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Explore query management](https://grafana.com/docs/grafana/latest/explore/query-management/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Loki — LogQL](https://grafana.com/docs/loki/latest/query/).
- [Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).

**Ghi nhớ:** một phiên Explore hữu ích bắt đầu bằng **đúng data source, đúng time range và một query đủ đơn giản để kiểm chứng**. Mỗi lần tinh chỉnh phải làm rõ giả thuyết; kết quả chỉ đáng tin khi người học hiểu label, đơn vị, giới hạn và sự khác nhau giữa “không có dữ liệu” với “truy vấn bị lỗi”. Từ đó, metrics, logs và traces mới tạo thành chuỗi bằng chứng giúp phân tích sự cố.
