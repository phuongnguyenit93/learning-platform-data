# Chọn nguồn log và truy vấn theo dịch vụ, môi trường cùng thời gian

## 1. Mục tiêu: tìm đúng log của đúng dịch vụ trong đúng khoảng thời gian

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Trong chương **Hiển thị log**, bài này tập trung vào ba quyết định đầu tiên khi điều tra: **chọn đúng nguồn log, lọc đúng dịch vụ/môi trường và giới hạn thời gian cần xem**.

Giả sử người dùng báo checkout production trả lỗi thanh toán lúc 14:10. Một truy vấn log chỉ lọc từ khóa `error` có thể trả hàng nghìn dòng từ staging, catalog, worker, gateway và service không liên quan. Một truy vấn chỉ lọc `service_name="checkout"` nhưng không giới hạn thời gian có thể kéo về dữ liệu nhiều ngày. Một truy vấn chọn nhầm Loki datasource hoặc tenant có thể trả rỗng dù log thật đang tồn tại ở nguồn khác.

Sau bài học, bạn có thể:

1. Chọn đúng **Grafana data source** và phân biệt backend lưu log với service/label bên trong log.
2. Xác định **schema nhãn (labels), structured metadata và fields được parse** của nguồn log.
3. Viết bộ lọc theo **service, environment, region/cluster** bằng LogQL hoặc ngôn ngữ truy vấn của datasource tương ứng.
4. Dùng **dashboard time picker**, timezone, query range và time window để giới hạn đúng khoảng điều tra.
5. Tạo **dashboard variables** cho service/environment và hiểu single-select, multi-select, All được nội suy thế nào.
6. Dùng Explore, Logs visualization, Table và Query Inspector để xác minh query và kết quả.
7. Tối ưu selector, line filters, parser, limit và tránh labels có cardinality quá cao.
8. Kết hợp logs với metrics Prometheus và traces Tempo, đồng thời giữ đúng scope và quyền truy cập.

> **Phạm vi ví dụ:** Các truy vấn LogQL dùng **Grafana Loki** với labels giả định `service_name`, `environment`, `region`, `cluster`. Hệ thống thật có thể dùng `app`, `service`, `namespace` hoặc tên khác. Với Elasticsearch/OpenSearch, CloudWatch hay datasource khác, cú pháp truy vấn và biến có thể khác; giữ nguyên tư duy chọn nguồn, phạm vi và thời gian nhưng dùng query language của plugin đó.

## 2. Phân biệt data source, service và log stream

Ba khái niệm thường bị trộn lẫn:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Data source** trong Grafana | `Loki-Production` | Chọn backend/plugin mà Grafana gửi truy vấn |
| **Tenant/workspace** của backend | Tenant production hoặc workspace logs | Xác định phạm vi dữ liệu datasource được phép đọc |
| **Service label** trong log stream | `service_name="checkout"` | Chọn log thuộc dịch vụ |
| **Environment label** | `environment="prod"` | Phân biệt production, staging, dev |
| **Time range** | 14:00–14:30 | Chọn sự kiện trong khoảng điều tra |
| **Line content/parsed fields** | `level="error"`, `status_code=503` | Lọc nội dung hoặc thuộc tính của từng log entry |

Chọn datasource **không tự lọc service**. Chọn `service_name="checkout"` **không tự chọn production** nếu cùng label tồn tại ở nhiều môi trường. Time picker cũng không tự đảm bảo datasource đang truy vấn đúng tenant.

Một dashboard tốt làm rõ cả ba:
- **Nguồn:** Loki production hoặc datasource đúng tenant.
- **Đối tượng:** service/environment/region cụ thể.
- **Thời gian:** cửa sổ phù hợp với incident hoặc câu hỏi vận hành.

## 3. Xác định nguồn log trước khi viết query

Trong Grafana, data source là cấu hình kết nối đến backend. Với Loki, datasource thường chứa URL endpoint, authentication, TLS và cấu hình tenant/header tùy kiến trúc.

Trước khi truy vấn, xác minh:

1. **Tên datasource** mà dashboard hoặc Explore đang dùng.
2. **Loại plugin**: Loki, Elasticsearch/OpenSearch, CloudWatch hay datasource tương thích.
3. **Environment/tenant**: production và staging có cùng backend hay tách datasource?
4. **Quyền truy cập**: tài khoản hiện tại được phép đọc tenant, namespace hoặc index nào?
5. **Kết nối và health**: datasource có hoạt động, timeout hay lỗi xác thực không?
6. **Nguồn dữ liệu và retention**: log đang được gửi vào backend này hay hệ thống khác?
7. **Tên labels/fields thật**: service có tên `service_name`, `app` hay `service`?

Ví dụ một tổ chức có:
- `Loki-Prod`: log production.
- `Loki-NonProd`: log staging/dev.
- `CloudWatch-Edge`: access logs ở gateway.
- `Tempo-Prod`: traces, không phải log datasource.

Tên trên chỉ là ví dụ. Không suy ra datasource tồn tại từ tên dashboard. Mở **Connections/Data sources** hoặc bộ chọn datasource trong Explore theo quyền được cấp, kiểm tra plugin và query test trước khi xây panel.

### 3.1. Không dùng nhầm metrics datasource để tìm log lines

Prometheus lưu **time series metrics**; Loki lưu **log entries/streams**. PromQL có thể cho biết 5xx rate tăng, nhưng không trả raw log message. LogQL có thể tìm dòng timeout, nhưng một số đếm log lines không tự bằng số request lỗi. Tempo lưu trace/span; trace query cũng không phải raw logs.

Chọn nguồn đúng ngay từ đầu giúp tránh tình huống truy vấn cú pháp LogQL trong Prometheus hoặc tìm trace ID trong panel không có datasource tương ứng.

## 4. Khám phá schema log: labels, structured metadata và nội dung dòng

Một log entry thường có ít nhất:
- **Timestamp** mà backend dùng để lập chỉ mục/hiển thị.
- **Stream labels** mô tả nguồn/nhóm log.
- **Log line** chứa message, có thể là plain text hoặc JSON/logfmt.
- **Structured metadata** nếu backend và pipeline hỗ trợ, dành cho thuộc tính có cấu trúc không nhất thiết làm label index.
- **Parsed fields** được trích xuất lúc query để lọc hoặc hiển thị.

Ví dụ một log stream Loki:

```text
{service_name="checkout", environment="prod", region="ap", cluster="payments-a"}
```

Một log line JSON trong stream:

```json
{
  "timestamp": "2026-12-08T07:10:12.421Z",
  "level": "error",
  "message": "upstream payment timeout",
  "route": "/payment",
  "status_code": 504,
  "trace_id": "0123456789abcdef0123456789abcdef"
}
```

**Phân biệt:**
- `service_name`, `environment`, `region`, `cluster` trong ví dụ là **stream labels**.
- `level`, `message`, `route`, `status_code`, `trace_id` nằm trong **JSON line** cho đến khi parser trích xuất chúng.
- `trace_id` có thể phù hợp để correlation, nhưng thường không nên trở thành indexed stream label có cardinality rất cao.
- Timestamp bên trong JSON không tự động thay thế timestamp của log entry mà Loki đã lưu. Muốn dùng timestamp đó làm thời gian chính, cần pipeline ingest được cấu hình phù hợp.

Không giả định một field nhìn thấy trong Logs panel đã là label index. Query phải dùng đúng cú pháp và đúng tầng dữ liệu.

## 5. Chọn đúng service và environment bằng LogQL stream selector

Với Loki, LogQL log query thường bắt đầu bằng **stream selector** để chọn nhóm log. Giả sử labels thực tế là `service_name` và `environment`:

```logql
{service_name="checkout", environment="prod"}
```

Truy vấn trên chọn các log streams của service checkout trong production trong **time range do Grafana gửi kèm query**.

Nếu muốn khoanh thêm region và cluster:

```logql
{service_name="checkout", environment="prod", region="ap", cluster="payments-a"}
```

**Các điều kiện phải đúng:**
- Label tồn tại trong stream.
- Giá trị đúng chính tả/case và quy ước.
- `prod` thật sự là tên environment của nguồn.
- Labels có mặt trên streams cần tìm; nếu thiếu label, selector equality sẽ không khớp.
- Datasource/tenant chứa dữ liệu đó.

### 5.1. Khi schema dùng tên label khác

Nguồn có thể dùng:

```logql
{app="checkout", env="production", namespace="payments"}
```

Đây là schema khác; không được copy selector `service_name/environment` vào mà không kiểm tra. Hãy mở **Label browser/Explore** hoặc query khám phá mà datasource hỗ trợ để xem labels và values thực tế.

### 5.2. Chọn nhiều service hoặc môi trường bằng regex

Nếu dashboard hỗ trợ multi-select, có thể dùng regex matcher:

```logql
{service_name=~"checkout|catalog", environment="prod"}
```

Khi dùng Grafana variable, cú pháp thường gặp là:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
```

`${service:regex}` giúp nội suy một hoặc nhiều giá trị theo định dạng regex của Grafana. Cách đặt All value và formatter phụ thuộc cấu hình variable. Với lựa chọn All, thường cần custom All value phù hợp như `.*`; hãy xác minh preview của query để không vô tình tạo selector khớp sai.

**Không dùng regex rộng vô điều kiện** trên backend lớn. Bắt đầu với labels có tính chọn lọc và một time range hẹp.

## 6. Ba bộ lọc bắt buộc: service, environment và time range

Khi mở dashboard điều tra, hãy xác nhận ba giá trị:

| Bộ lọc | Ví dụ | Vì sao cần |
| --- | --- | --- |
| **Service** | `checkout` | Không trộn log của catalog, worker, gateway |
| **Environment** | `prod` | Không nhầm lỗi staging với production |
| **Time range** | 14:00–14:30 ngày incident | Không đọc nhầm log cũ hoặc quá nhiều dữ liệu |

Một truy vấn cơ bản cho incident:

```logql
{service_name="checkout", environment="prod"}
```

Một truy vấn lọc thêm lỗi:

```logql
{service_name="checkout", environment="prod"} |= "error"
```

Một truy vấn tìm timeout:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

Lọc theo service/environment ở **selector** trước; sau đó mới lọc nội dung dòng. Nếu chỉ dùng `|= "error"` mà selector quá rộng, backend phải xử lý nhiều streams không liên quan và kết quả khó đọc.

**Lưu ý:** log level `error` có thể xuất hiện với cách viết hoa/thường khác nhau, hoặc chỉ nằm trong JSON field `level`; tìm chuỗi `error` không bảo đảm bắt hết các errors.

## 7. Dashboard time picker: phạm vi thời gian được truyền như thế nào?

Grafana dashboard có time picker chung, ví dụ:
- `Last 5 minutes`
- `Last 30 minutes`
- `Last 6 hours`
- Một khoảng tuyệt đối từ 14:00 đến 14:30 ngày xảy ra incident.

Với log query dạng **range**, Grafana gửi khoảng thời gian đã chọn tới datasource. Thông thường, bạn không cần viết timestamp bắt đầu/kết thúc trực tiếp vào LogQL selector để giới hạn logs trên panel.

Một quy trình đúng:
1. Chọn service/environment trước hoặc xác minh variables.
2. Đặt time picker vào cửa sổ incident.
3. Chạy query range trong Explore.
4. Kiểm tra log timestamps đầu/cuối và thứ tự hiển thị.
5. Mở rộng time range khi cần xem bối cảnh trước/sau.

### 7.1. Time range của dashboard khác range selector trong LogQL metric query

Một **log query** như:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

được giới hạn bởi from/to của Grafana.

Còn một **metric query** như:

```logql
count_over_time(
  {service_name="checkout", environment="prod"} |= "timeout" [5m]
)
```

có range selector `[5m]` để tính **số log lines trong cửa sổ 5 phút tại mỗi điểm đánh giá**. Dashboard time picker quyết định trục thời gian của kết quả; `[5m]` quyết định cửa sổ thống kê cho mỗi điểm. Hai khái niệm này không thay thế nhau.

### 7.2. Relative và absolute time

- **Relative** (`Last 30m`) trượt theo thời gian hiện tại; phù hợp trực ca.
- **Absolute** (`14:00–14:30 ngày 08-12-2026`) giữ đúng cửa sổ sự kiện; phù hợp hậu kiểm và chia sẻ incident.
- **Timezone** ảnh hưởng cách người xem đọc giờ trên trục; backend thường lưu timestamps theo epoch/UTC. Luôn xác minh offset khi đối chiếu CI/CD, application logs và Grafana.
- **Ingestion lag** khiến log xuất hiện muộn hơn thời điểm sự kiện; đừng nhầm thời điểm ingest với event time.

Nếu cần điều tra lịch sử, dùng absolute time hoặc chia sẻ dashboard với from/to rõ. Một URL `Last 30m` mở vào ngày hôm sau sẽ hiển thị một khoảng khác.

## 8. Chọn query type và chế độ hiển thị log phù hợp

Với Loki trong Grafana, người học thường gặp hai ngữ cảnh:

| Ngữ cảnh | Mục đích | Kết quả |
| --- | --- | --- |
| **Range log query** | Xem các log entries trong một khoảng | Danh sách dòng log theo thời gian |
| **Instant/metric query** | Lấy kết quả thống kê tại thời điểm đánh giá hoặc chuỗi theo thời gian tùy chế độ | Counts/rates/aggregations từ logs |

Tên lựa chọn trong editor có thể khác theo phiên bản. Với việc **đọc log lines**, dùng truy vấn Logs/Range phù hợp; với panel biểu đồ **số dòng lỗi mỗi phút**, dùng LogQL metric expression như `count_over_time` hoặc `rate` với cấu hình range query thích hợp.

Visualization:
- **Logs**: đọc dòng, timestamp, labels, context và search.
- **Table**: xem các fields đã parse/tổng hợp theo cột.
- **Time series**: biểu diễn count/rate của logs theo thời gian.
- **Stat**: hiển thị một giá trị tổng hợp như số lỗi trong cửa sổ; cần ghi rõ window và reducer.

Đừng dùng một Stat count làm bằng chứng đã đọc tất cả log entries; nó là phép tổng hợp.

## 9. Tạo dashboard variables cho service và environment

Một dashboard dùng chung nhiều service có thể tạo variables để người xem không phải sửa query thủ công.

### 9.1. Variable service

Trong **Dashboard settings → Variables** (tên menu tùy phiên bản):
1. Tạo variable tên `service`.
2. Chọn kiểu **Query** và datasource Loki phù hợp nếu plugin hỗ trợ query variable.
3. Lấy danh sách values từ label thật, ví dụ `service_name`.
4. Bật multi-value nếu người xem cần so nhiều services.
5. Bật Include All option nếu cần; đặt All value có ý nghĩa rõ, thường là `.*` khi dùng regex matcher.
6. Kiểm tra preview values, không để variable trả cả service staging khi dashboard đang giới hạn production nếu mục tiêu là prod-only.

Một số phiên bản/plugin có thể dùng query variable syntax kiểu `label_values(...)`; cú pháp và lựa chọn phụ thuộc datasource plugin. Dùng query editor variable hiện có để tạo đúng loại, không mặc định một cú pháp áp dụng cho mọi backend.

### 9.2. Variable environment

Tạo variable `environment` theo label thật, ví dụ:
- `prod`
- `staging`
- `dev`

Nếu dashboard chuyên dùng cho production, có thể đặt default `prod` và ẩn/khóa lựa chọn theo mục đích, nhưng **RBAC và tenant permissions vẫn phải được thực thi ở datasource**. Variable chỉ là filter giao diện, không phải ranh giới bảo mật.

### 9.3. Nội suy biến trong LogQL

Một query ví dụ:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
```

Nếu chỉ cho chọn một service chính xác, có thể dùng matcher equality theo biến với formatter phù hợp. Với multi-value, dùng regex formatter và `=~`. Hãy xem **Query preview** để biết Grafana đã tạo regex/escaping gì; đừng tự giả định All hoặc giá trị có dấu chấm, gạch ngang được xử lý đúng nếu chưa thử.

### 9.4. Thứ tự variables và phụ thuộc

Nếu `service` values phụ thuộc `environment`, variable `environment` cần được định nghĩa trước và query service variable cần tham chiếu đúng environment. Khi đổi environment, kiểm tra `service` có refresh values hay giữ lại một service không tồn tại ở môi trường mới.

Không tạo vòng phụ thuộc variables, và không để default `All` vô tình mở truy vấn quá rộng.

## 10. Lọc nội dung log: line filters trước, parser sau

Sau stream selector, LogQL hỗ trợ các **line filters** phổ biến:

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `|= "timeout"` | Dòng chứa chuỗi | Tìm timeout |
| `!= "healthcheck"` | Dòng không chứa chuỗi | Bỏ log healthcheck |
| Regex line filter | Regex khớp | Tìm nhiều mẫu |
| `!~ "debug"` | Regex không khớp | Bỏ dòng debug |

Ví dụ:

```logql
{service_name="checkout", environment="prod"}
  |= "timeout"
  != "healthcheck"
```

Line filters hoạt động trên **nội dung log line**. Nếu `level` là một JSON field, `|= "error"` là tìm chuỗi thô, không phải filter field theo kiểu dữ liệu. Parser và field filters sẽ phù hợp hơn nếu muốn lọc cấu trúc.

**Hiệu năng:** so khớp chuỗi đơn giản thường dễ tối ưu hơn regex rộng. Dùng selector trước, chuỗi đặc trưng sau; tránh regex `.*` hoặc biểu thức phức tạp trên lượng streams quá lớn khi có thể chọn label cụ thể.

## 11. Parse JSON hoặc logfmt để lọc theo field

Nếu log line có JSON:

```logql
{service_name="checkout", environment="prod"}
  | json
  | __error__=""
  | level="error"
```

Query:
1. Chọn stream theo service/environment.
2. Parse JSON fields.
3. Giữ dòng parser không báo lỗi qua `__error__=""`.
4. Lọc field `level` bằng `error`.

Tìm HTTP status code từ JSON:

```logql
{service_name="checkout", environment="prod"}
  | json
  | __error__=""
  | status_code >= 500
```

Điều kiện số phụ thuộc parser đã trích xuất field và kiểu dữ liệu; xác minh trong Explore nếu field không parse thành numeric như mong đợi.

Với logfmt:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | __error__=""
  | level="error"
```

**Không parse mọi thứ ngay từ đầu** nếu line filter đủ để giảm tập dữ liệu. Pipeline parser có chi phí; chọn đúng selector và filter trước, parse những trường cần dùng.

### 11.1. Parser error không nên bị giấu

`__error__=""` loại bỏ log entries có lỗi parser khỏi kết quả. Điều này hữu ích khi bạn muốn xem **những dòng JSON parse thành công**, nhưng nếu mục tiêu là điều tra vì sao log schema thay đổi, lọc bỏ parser errors có thể che một manh mối quan trọng.

Trong lúc debug:
- Chạy query chỉ có selector.
- Thêm `| json` và quan sát `__error__`.
- Xem các dòng không parse được.
- Chỉ thêm `__error__=""` khi mục tiêu thực sự là tập parsed entries hợp lệ.

## 12. Một query mẫu đầy đủ theo service, environment và time

Giả sử dashboard variables là `service`, `environment`, và time picker đã chọn incident window. Query logs lỗi JSON:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  |= "payment"
  | json
  | __error__=""
  | level="error"
```

Nếu muốn thêm region variable:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}", region=~"${region:regex}"}
  |= "payment"
  | json
  | __error__=""
  | level="error"
```

**Điều kiện:** label `region` phải tồn tại trên streams, variable `region` phải được cấu hình, và formatter phù hợp với multi-select. Nếu region chỉ nằm trong JSON line, selector `{region=...}` sẽ không khớp; parse trước rồi filter field:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  | json
  | __error__=""
  | region=~"${region:regex}"
  | level="error"
```

Không dùng cả hai cách đồng thời một cách máy móc. Chọn tầng filter dựa trên schema thật.

## 13. Structured metadata và high-cardinality fields

Các thuộc tính như `trace_id`, `request_id`, `user_id`, URL có query parameters hoặc session ID có thể có **rất nhiều giá trị khác nhau**. Nếu biến mỗi giá trị thành stream label, số streams/index cardinality có thể tăng rất nhanh.

Quy tắc thiết kế thường gặp:
- Dùng labels ổn định và có tập giá trị giới hạn cho **service, environment, region, cluster, namespace, level** nếu phù hợp kiến trúc.
- Dùng **structured metadata** hoặc parse từ log line cho các giá trị độ phân biệt cao như trace/request IDs, khi Loki version/pipeline hỗ trợ.
- Không đưa email, token, raw URL query hay dữ liệu cá nhân vào indexed labels.
- Không biến mọi `route` có ID động thành label; chuẩn hóa route template nếu cần nhóm.
- Kiểm tra ingestion pipeline, schema và cách query structured metadata theo phiên bản đang dùng.

Ví dụ stream labels:

```text
{service_name="checkout", environment="prod", region="ap"}
```

JSON fields hoặc structured metadata:

```text
trace_id="012345..."
request_id="req-..."
route="/orders/{order_id}"
user_id="..."
```

Khi cần tìm một trace ID, query theo cơ chế parse/metadata phù hợp; đừng tạo label index mới cho mỗi trace ID chỉ để selector nhìn tiện hơn.

## 14. Query theo thời gian và sự kiện: timestamp nào đang được hiển thị?

Trong log investigation có thể tồn tại nhiều timestamps:

1. **Event timestamp**: thời điểm ứng dụng ghi nhận sự kiện.
2. **Ingestion timestamp**: thời điểm collector/backend nhận log.
3. **Grafana display time**: timestamp được hiển thị theo timezone của dashboard/browser.
4. **Timestamp trong JSON field**: một giá trị text/field có thể khác timestamp của log entry.

Nếu pipeline ingest không parse timestamp trong log body, Loki có thể vẫn sắp xếp theo timestamp được gán lúc ingest/collector. Một field JSON `timestamp` hiển thị trong line không tự thay đổi thứ tự/time index.

### 14.1. Ví dụ lệch thời gian

Ứng dụng ghi event lúc `14:10:00 +07:00`, nhưng collector gửi tới Loki lúc `14:10:45 +07:00`. Nếu dashboard đặt khoảng 14:09–14:11, log có thể xuất hiện gần 14:10:45 tùy timestamp ingest. Khi đối chiếu alert/metrics, cần hiểu độ trễ pipeline.

### 14.2. Timezone không sửa dữ liệu gốc

Grafana có thể hiển thị giờ local hoặc UTC; đổi timezone thay cách đọc thời gian, không thay sự kiện đã xảy ra. Khi báo cáo incident:
- Ghi rõ timezone hoặc dùng ISO 8601 có offset.
- Đối chiếu với CI/CD và Alerting timestamps.
- Không so `14:10` không offset với `14:10Z` như cùng mốc.
- Nếu nghi clock skew, kiểm tra NTP/clock sync và collector pipeline.

## 15. Query range, limit, direction và số dòng hiển thị

Logs panel/Explore thường có **limit** số log entries trả về, và có thể có direction như newest-first/oldest-first. Tên và vị trí tùy phiên bản.

| Tùy chọn | Tác động | Điều không nên suy |
| --- | --- | --- |
| **Limit** | Giới hạn số log entries trả về/render | Không phải tổng số events trong khoảng |
| **Direction** | Thứ tự dòng mới nhất/cũ nhất | Không thay time range |
| **Query range** | Khoảng thời gian backend tìm | Không phải thời lượng mỗi metric window |
| **Line wrapping** | Cách hiển thị dòng dài | Không thay nội dung log |
| **Deduplication** nếu có | Gộp dòng giống nhau theo chế độ | Không chứng minh backend chỉ ghi một event |
| **Refresh** | Khi panel/Explore chạy lại query | Không làm event ingest nhanh hơn |

Nếu limit là 1.000 và panel trả đủ 1.000 dòng, có thể còn nhiều hơn trong khoảng. Đừng dùng số rows nhìn thấy để báo cáo tổng số errors; dùng metric query như `count_over_time` với scope/window rõ, hoặc backend aggregation thích hợp.

Để tìm sự kiện gần hiện tại, newest-first có thể tiện. Để tái dựng incident, oldest-first trong absolute time range có thể giúp đọc theo thứ tự. Kiểm tra timezone và sort thực tế sau khi đổi direction.

## 16. Tối ưu query: giảm dữ liệu trước khi parse

Một chuỗi query dễ bảo trì thường theo thứ tự:

1. **Chọn datasource/tenant đúng.**
2. **Giới hạn dashboard time range** phù hợp.
3. **Stream selector** theo service/environment/region.
4. **Line filter** với chuỗi đặc trưng nếu có.
5. **Parser** JSON/logfmt khi cần fields.
6. **Field filters** theo level/status/route.
7. **Format/transform** để trình bày hoặc tổng hợp.

Ví dụ:

```logql
{service_name="checkout", environment="prod", region="ap"}
  |= "timeout"
  | json
  | __error__=""
  | status_code >= 500
```

Tránh bắt đầu bằng query quá rộng:

```logql
{environment=~".+"}
  |~ "(?i).*(error|exception|timeout).*"
  | json
```

Query rộng như trên có thể đọc lượng lớn streams và parse nhiều lines không liên quan. Khi cần tìm kiếm toàn hệ thống, hãy dùng time range ngắn, selector có tính chọn lọc và mở rộng có kiểm soát.

### 16.1. Line filter trước parser

Nếu chuỗi `timeout` có trong log line, áp dụng `|= "timeout"` trước `| json` thường giúp giảm số dòng cần parse. Nhưng không được lọc từ khóa nếu schema không bảo đảm message chứa từ đó; ví dụ `level="error"` có thể tồn tại mà nội dung message không có chữ error.

Tối ưu phải giữ **đúng semantics**: một query nhanh nhưng bỏ mất loại log cần điều tra không phải query tốt.

### 16.2. Tránh regex quá rộng

Regex hữu ích khi nhiều cách viết hoặc cần mẫu. Tuy nhiên, ưu tiên:
- Exact label matcher cho service/environment.
- Exact line filter khi từ khóa rõ.
- Regex có giới hạn và cụ thể.
- Parser chỉ khi cần.

Nếu dùng `|~ "(?i)timeout|deadline exceeded"`, kiểm tra cú pháp regex và kết quả trên một time range nhỏ trước khi dùng dashboard chung.

## 17. LogQL metric queries: đếm log lines không đồng nghĩa đếm requests

Khi muốn vẽ số log lines lỗi theo thời gian, dùng metric query. Ví dụ đếm timeout logs trong mỗi cửa sổ 5 phút:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Đây là **số log lines khớp điều kiện trong mỗi cửa sổ 5 phút**, không tự là số HTTP requests bị lỗi:
- Một request có thể sinh nhiều log lines.
- Một request lỗi có thể không có log.
- Retry có thể tạo nhiều events.
- Logging pipeline có thể drop/sampling.

Nếu muốn tốc độ log lines/giây, `rate` có thể phù hợp với log range selector:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Ghi rõ đơn vị **log lines/second**. Đừng đặt panel title `HTTP error rate` cho query đếm timeout lines.

### 17.1. Khi cần count theo level

Nếu logs JSON có field `level`:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="prod"}
      | json
      | __error__=""
      | level="error"
    [5m]
  )
)
```

Query trả số log lines parse thành công với level error trong cửa sổ. Nếu field thiếu/parse error, dòng đó không nằm trong kết quả; khi điều tra schema change, cần query riêng để phát hiện parse errors.

## 18. Explore: nơi thử query trước khi đưa vào dashboard

**Explore** phù hợp để học schema và kiểm chứng truy vấn mà không làm dashboard chính rối.

Quy trình:
1. Mở **Explore**.
2. Chọn đúng **Loki datasource/tenant**.
3. Mở label browser hoặc datasource query builder nếu có.
4. Xác minh label `service_name` và values.
5. Chọn service `checkout`.
6. Xác minh label `environment` và chọn `prod`.
7. Chọn absolute time range incident.
8. Chạy selector cơ bản trước.
9. Thêm line filter, parser và field filters từng bước.
10. Kiểm tra logs đầu/cuối, labels, parsed fields và query errors.
11. Dùng Query Inspector/Query details khi cần xem query thực thi, request, response hoặc statistics mà phiên bản cung cấp.
12. Chỉ sau khi kết quả đúng mới chuyển query sang dashboard panel.

### 18.1. Query builder và Code mode

Một số phiên bản Loki editor cung cấp **Builder** để chọn labels/filter, và **Code** để viết LogQL. Builder hữu ích để khám phá labels; Code mode hữu ích khi query có pipeline, parsers, aggregations hoặc regex phức tạp.

Khi chuyển giữa hai chế độ, đọc lại query được sinh ra. Đừng giả định UI builder giữ nguyên toàn bộ pipeline nếu thao tác tiếp theo thay cấu trúc.

## 19. Logs visualization, Table và Time series: chọn đúng cách đọc

| Panel | Dùng khi | Ví dụ |
| --- | --- | --- |
| **Logs** | Đọc entries, timestamp, labels và message | Checkout timeouts trong 15 phút |
| **Table** | So sánh các fields có cấu trúc | `service`, `route`, `status_code`, `duration_ms` |
| **Time series** | Xem count/rate logs theo thời gian | Timeout log lines/5m |
| **Stat** | Một count hoặc rate tổng hợp | Error log lines trong cửa sổ được chọn |
| **Explore** | Thử query và drilldown | Tìm trace ID từ log |

Logs panel có thể hiển thị labels/fields và cho phép mở context hoặc lọc theo giá trị tùy phiên bản. Table panel có thể cần parse JSON/transformations trước để fields xuất hiện thành cột.

**Không nhầm display transformation với dữ liệu gốc:** đổi tên field, ẩn cột hoặc format timestamp không sửa log line đã lưu.

## 20. Kết hợp dashboard variables và data links

Một dashboard service-level có thể có:
- `environment`
- `service`
- `region`
- `cluster`

Dùng variables trong LogQL:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}", region=~"${region:regex}"}
```

Panel metrics Prometheus và panel logs Loki nên dùng **cùng ý nghĩa variables**. Nhưng phải xác nhận label names khác nhau có thể cần mapping:
- Prometheus: `service`
- Loki: `service_name`
- Prometheus: `env`
- Loki: `environment`

Đừng giả định hai datasource có cùng label schema.

Một data link từ metric sang logs có thể giữ `from/to` và variables service/region nếu dashboard/datasource đích hỗ trợ. Nếu click từ một series có labels cụ thể, ưu tiên truyền **clicked series labels**; nếu link chỉ giữ dashboard variable `service=All`, nó có thể mở quá rộng.

Không truyền raw log message, token hoặc thông tin cá nhân trong URL. Trace ID có thể được dùng để mở Tempo khi có ID thật và quyền tương ứng.

## 21. Liên kết logs với metrics Prometheus

Một incident điều tra thường bắt đầu bằng metric:
- 5xx rate tăng.
- p95 latency tăng.
- Request rate ổn định hoặc tăng.
- DB connection pending tăng.

Sau đó mở logs Loki để biết **lỗi cụ thể được ghi nhận**.

Ví dụ metric query (tên giả định):

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
```

LogQL tìm timeout ở cùng service/environment/region:

```logql
{service_name="checkout", environment="prod", region="ap"}
  |= "timeout"
```

**Điều kiện correlation:**
- Cùng service và environment thực sự.
- Cùng region/cluster nếu metric có phân vùng đó.
- Cửa sổ thời gian thống nhất, có xét ingest lag.
- Metric đo HTTP responses; log query đo **log lines**. Không chia hai đại lượng nếu chưa định nghĩa quan hệ.
- Labels `service` và `service_name` đã được map đúng.

Một panel 5xx rate cao cùng logs timeout là **bằng chứng hỗ trợ giả thuyết**, không tự chứng minh timeout là nguyên nhân duy nhất. Xem cả upstream/dependency và traces nếu có.

## 22. Liên kết logs với Tempo traces

Logs có thể chứa `trace_id` hoặc `span_id`. Khi log line được parse hoặc structured metadata sẵn sàng, Grafana có thể hỗ trợ **derived fields/trace correlation** tùy cấu hình và phiên bản.

Ví dụ log JSON:

```json
{
  "service_name": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "upstream timeout",
  "trace_id": "0123456789abcdef0123456789abcdef"
}
```

Một query minh họa:

```logql
{service_name="checkout", environment="prod"}
  | json
  | __error__=""
  | level="error"
```

Nếu `trace_id` được trích xuất và datasource mapping đã cấu hình, người dùng có thể mở trace tương ứng. **Không mặc định** mọi Logs panel tự có link Tempo; cần cấu hình datasource, derived field, trace ID format, tenant và permissions.

TraceQL minh họa tìm traces checkout có duration lớn hơn 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Một trace không đại diện mọi requests: sampling, retention và ingest coverage có thể làm thiếu dữ liệu. Dùng trace để phân tích một request/span cụ thể, không coi số trace tìm được là số HTTP failures.

## 23. Bảo mật: log data và datasource permissions

Log thường chứa thông tin nhạy cảm hơn metrics:
- Authorization headers, session tokens, cookies.
- Email, phone, user IDs, IP addresses.
- Query strings, request/response bodies.
- SQL parameters hoặc dữ liệu nghiệp vụ.
- Trace IDs liên kết tới thông tin request.

**Thực hành an toàn:**
1. Redact secrets/PII **trước khi ingest** khi có thể; không dựa vào việc ẩn field trên dashboard.
2. Cấp quyền đọc datasource/tenant theo vai trò và service/team.
3. Không nhúng credential vào LogQL, dashboard URL hoặc annotation.
4. Tránh labels có dữ liệu định danh cá nhân/high cardinality.
5. Kiểm tra ai có thể xem Explore, export/download hoặc mở log context.
6. Đặt retention và audit theo chính sách dữ liệu.
7. Khi chia sẻ screenshot/query, kiểm tra line content không lộ secret.
8. Với multi-tenant Loki, đảm bảo datasource/header tenant được quản trị đúng; dashboard variable không phải biện pháp cách ly tenant.

**Quyền xem dashboard không tự động đồng nghĩa quyền đọc mọi datasource**; xác minh cả hai lớp quyền.

## 24. Case study: query trả rỗng dù checkout đang có lỗi

Một incident giả định xảy ra tại checkout production lúc 14:10. Prometheus panel cho thấy 5xx tăng, nhưng Logs panel không có dòng nào.

### 24.1. Các giả thuyết ban đầu

| Giả thuyết | Dấu hiệu có thể gặp | Cách kiểm tra |
| --- | --- | --- |
| Chọn nhầm datasource | Explore datasource là Loki staging | Kiểm tra datasource/tenant |
| Label name sai | Query dùng `service` trong khi stream dùng `service_name` | Mở label browser và xem streams |
| Environment mismatch | Metric lọc prod, log query lọc production hoặc staging | Kiểm tra values thật |
| Time range sai | Dashboard đang Last 5m sau khi incident đã qua | Đặt absolute incident window |
| Query selector quá chặt | Region/cluster label không tồn tại trên stream | Bỏ từng matcher để xác định |
| Log pipeline chậm | Ingestion lag, collector queue | So event time/ingest time và pipeline health |
| Log schema thay đổi | JSON parser error, field `level` đổi tên | Chạy selector thô, xem parser errors |
| Không ghi log ở lỗi đó | Metric có 5xx nhưng ứng dụng/gateway không log response | Kiểm tra access logs hoặc instrumentation |

### 24.2. Quy trình xử lý

1. **Kiểm tra Prometheus panel**: xác nhận service/environment/time range và số requests lỗi.
2. **Mở Explore Loki**: chọn đúng datasource production và tenant.
3. **Chạy selector rộng có kiểm soát**:

```logql
{service_name="checkout", environment="prod"}
```

4. Nếu rỗng, kiểm tra label names/values; thử selector theo labels thực tế đã khám phá.
5. Nếu có log, thêm filter `|= "timeout"`; nếu vẫn có kết quả, mới parse JSON và lọc `level/status_code`.
6. So absolute time range với timezone, kiểm tra timestamp và ingest lag.
7. Xem Query Inspector để phân biệt query error, timeout và query hợp lệ trả empty.
8. Nếu không có logs, kiểm tra log pipeline/access gateway và source coverage; không tự kết luận lỗi metric sai.
9. Khi tìm thấy log chứa `trace_id`, mở Tempo và xem span thực; đối chiếu dependency, retries và thời gian.
10. Ghi lại datasource, labels, time range và query cuối cùng để người khác tái hiện.

**Bài học:** query rỗng là một kết quả cần điều tra. Nó có thể phản ánh **không có event**, **sai phạm vi**, **mất telemetry** hoặc **query lỗi**. Không thay đổi selector hàng loạt cho tới khi biết nguyên nhân.

## 25. Bài thực hành: xây panel log theo service/environment/time

Thực hiện trên dashboard thử nghiệm hoặc bản sao có quyền sửa. Dùng datasource được cấp phép; không đưa dữ liệu production nhạy cảm vào bài tập.

### Bước 1 — Xác định nguồn và schema

Chọn Loki datasource của môi trường thực hành. Ghi lại:
- Datasource name và tenant/workspace.
- Labels service/environment/region thực tế.
- Log format: plain text, JSON, logfmt.
- Timezone và retention.
- Một vài log lines mẫu đã được phép xem.

### Bước 2 — Tạo dashboard variables

Tạo variables:
- `environment`: values theo label thật, default `prod` nếu phù hợp.
- `service`: query values theo environment hoặc theo label `service_name`.
- `region`: optional nếu datasource có label.

Thử single-value, multi-value và All; xem query preview. Nếu All dùng `.*`, xác minh matcher đang là `=~`.

### Bước 3 — Tạo Logs panel cơ bản

Dùng selector theo variables:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
```

Chọn dashboard time range 15 phút hoặc absolute incident window. Xác minh logs đúng service/environment.

### Bước 4 — Thêm line filter

Thêm chuỗi đặc trưng như `timeout` hoặc `payment`, rồi so:
- Số dòng trước filter.
- Số dòng sau filter.
- Có loại bỏ message viết hoa/thường hoặc từ đồng nghĩa không?

Thử regex khi cần, nhưng ưu tiên exact substring nếu đủ.

### Bước 5 — Parse JSON

Nếu log line là JSON, thêm `| json`, quan sát fields `level`, `status_code`, `route`, `trace_id`. Kiểm tra parser errors trước khi thêm `| __error__=""`.

### Bước 6 — Tạo query count

Dùng `count_over_time` để vẽ số timeout log lines trong mỗi cửa sổ 5 phút. Đặt title `Timeout log lines / 5m`, không đặt `Failed HTTP requests` nếu chưa có mapping một-một.

### Bước 7 — So sánh môi trường và thời gian

Chọn prod rồi staging, checkout rồi catalog, Last 15m rồi absolute range. Kiểm tra query thay đổi đúng, timezone nhất quán và không trộn scope.

### Bước 8 — Kết hợp metrics

Đặt panel 5xx/RPS Prometheus cạnh Logs panel. Kiểm tra cùng service/environment/region và time range. Ghi rõ metric đếm HTTP responses, log panel đếm lines.

### Bước 9 — Thử trace correlation

Nếu log có trace ID, kiểm tra derived field/trace link theo cấu hình Grafana. Mở một trace thật trong Tempo; xác minh ID, service, tenant và timestamps. Nếu chưa cấu hình, ghi rõ feature còn thiếu, không tự tạo URL giả.

### Bước 10 — Kiểm tra hiệu năng và quyền

Thử time range dài hơn, quan sát query time/returned entries/limit. Dùng tài khoản Viewer để kiểm tra quyền đọc datasource và dashboard. Không tăng limit vô hạn chỉ để nhìn thêm logs.

### Bước 11 — Save và readback

Lưu dashboard theo quyền; nếu provisioning/Git quản lý, cập nhật nguồn đúng quy trình hoặc dùng bản sao. Reload, kiểm tra variables, query, title, units, sort/direction và data links.

## 26. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân thường gặp | Hành động kiểm tra |
| --- | --- | --- |
| Logs panel hoàn toàn rỗng | Sai datasource/tenant/time range/labels | Kiểm tra từng lớp, chạy selector cơ bản |
| Checkout prod có metrics lỗi nhưng không có logs | Log pipeline mất/trễ hoặc query mismatch | So scrape/ingest health, labels, gateway logs |
| Chỉ staging logs hiện trên dashboard prod | Variable/filter environment sai | Kiểm tra matcher và default variable |
| Query `service_name="checkout"` trả rỗng | Nguồn dùng label `app`/`service` | Khám phá schema thật |
| Query chỉ tìm được `error` nhưng bỏ `ERROR` | Case khác nhau hoặc field nằm trong JSON | Regex có kiểm soát hoặc parse `level` |
| Parser JSON trả nhiều lỗi | Log line không phải JSON đồng nhất/schema đổi | Bỏ parser, xem raw lines và `__error__` |
| Logs rất chậm | Selector rộng, time range lớn, regex/parser nặng | Lọc labels/time trước, line filter trước parser |
| Panel dừng đúng 1.000 dòng | Limit kết quả | Không coi đó là tổng; dùng metric aggregation |
| Count log lines cao hơn HTTP errors | Một request tạo nhiều log entries | Phân biệt event grain và request IDs |
| Không thấy logs cũ | Retention hoặc archive khác datasource | Xác minh chính sách lưu trữ |
| Giờ log lệch với metrics | Timezone, clock skew, ingest lag | So timestamp gốc, UTC offset và event/ingest time |
| Variable All trả query quá rộng | Custom All value/regex formatter không đúng | Xem query preview, đặt All có chủ đích |
| Region filter không hoạt động | Region là JSON field, không phải stream label | Parse JSON rồi filter field |
| Trace link không mở được | Thiếu trace ID/derived field/datasource permission | Kiểm tra parsed field và Tempo config |
| Viewer không xem được logs | Datasource/tenant permission | Xác minh RBAC ở datasource |
| Save xong query bị mất | Provisioning/Git ghi đè hoặc chưa lưu | Kiểm tra nguồn quản lý dashboard |

## 27. Checklist và câu hỏi tự đánh giá

### 27.1. Checklist trước khi chia sẻ Logs panel

- [ ] Tôi đã chọn đúng **data source/plugin và tenant/workspace**.
- [ ] Tôi xác minh **tên label service và environment** từ dữ liệu thật.
- [ ] Query lọc **service và environment** đúng scope dashboard.
- [ ] Time picker dùng đúng **relative/absolute range**, timezone và incident window.
- [ ] Tôi phân biệt **dashboard time range** với **LogQL range selector** như `[5m]`.
- [ ] Tôi biết labels nào là stream labels, field nào được parse từ JSON/logfmt và field nào là structured metadata.
- [ ] Variables service/environment có default, multi-value và All value được kiểm tra.
- [ ] Multi-select dùng matcher/formatter phù hợp; query preview được xác minh.
- [ ] Selector có tính chọn lọc trước khi line filter/parser.
- [ ] Parser errors được kiểm tra; không lọc mất dữ liệu quan trọng một cách vô ý.
- [ ] `limit` không bị hiểu nhầm là tổng số log events.
- [ ] Panel title nói rõ log lines, count/rate và cửa sổ thống kê.
- [ ] Không gọi count logs là HTTP request/error count khi chưa chứng minh quan hệ.
- [ ] Timezone, event time, ingest time và pipeline lag được hiểu đúng.
- [ ] Labels tránh high-cardinality/PII/secrets; structured metadata được dùng khi phù hợp.
- [ ] Data links sang Tempo dùng trace ID thật và datasource/tenant có quyền.
- [ ] Metrics Prometheus và logs Loki dùng cùng scope nhưng được phân biệt về đơn vị/semantics.
- [ ] Query được kiểm tra trong Explore/Query Inspector trước khi đưa vào dashboard.
- [ ] Viewer permissions, datasource permissions và provisioning được xác minh.
- [ ] Dashboard đã Save/reload và query vẫn hoạt động.

### 27.2. Câu hỏi

**Câu hỏi 1 — phạm vi:** Vì sao query `{service_name="checkout"}` chưa đủ để khẳng định đang xem checkout production? Cần thêm điều kiện nào và kiểm tra ở đâu?

**Câu hỏi 2 — data source:** Một dashboard có Prometheus và Loki. Vì sao PromQL `rate(http_requests_total[5m])` không trả raw log messages? Bạn chọn datasource nào để tìm dòng timeout?

**Câu hỏi 3 — thời gian:** Phân biệt dashboard time range `Last 30m` với LogQL `count_over_time(...[5m])`. Mỗi cấu hình kiểm soát phần nào?

**Câu hỏi 4 — variables:** Khi service variable cho phép multi-select và All, vì sao thường dùng regex matcher `=~` với `${service:regex}`? Custom All value cần kiểm tra điều gì?

**Câu hỏi 5 — schema:** `trace_id` nằm trong JSON line nhưng không phải stream label. Vì sao selector `{trace_id="..."}` có thể không khớp? Cần parse/metadata hoặc correlation thế nào?

**Câu hỏi 6 — hiệu năng:** Nêu thứ tự hợp lý giữa stream selector, line filter, JSON parser và field filter. Vì sao không parse toàn bộ streams trước khi lọc?

**Câu hỏi 7 — giới hạn:** Logs panel trả đúng 1.000 entries. Có thể báo tổng số lỗi là 1.000 không? Cần query nào để đếm log lines theo cửa sổ?

**Câu hỏi 8 — correlation:** Prometheus cho thấy 100 HTTP 5xx, Loki trả 150 error log lines. Hai con số có mâu thuẫn không? Cần kiểm tra grain và instrumentation nào?

### 27.3. Đáp án định hướng

1. Cần filter environment thật, ví dụ `environment="prod"`, và xác minh labels/datasource/tenant. Service có thể tồn tại ở nhiều môi trường.
2. Prometheus lưu time series metrics; Loki lưu log entries. Chọn Loki datasource để truy vấn dòng timeout bằng LogQL.
3. Dashboard time range giới hạn khoảng Grafana truy vấn/vẽ; `[5m]` là cửa sổ dùng để tính số log lines/rate tại mỗi điểm đánh giá.
4. Regex matcher hỗ trợ nhiều giá trị; `${service:regex}` định dạng danh sách/escaping. Kiểm tra All value, query preview và giá trị label thực.
5. JSON field chưa là stream label nên selector label matcher không tìm thấy. Dùng parser `| json` hoặc structured metadata/derived field theo schema và plugin.
6. Chọn stream selector → line filter → parser → field filter. Điều này giảm streams/lines cần xử lý; nhưng không bỏ line filter nếu schema không bảo đảm chuỗi tồn tại.
7. Không. Limit chỉ giới hạn entries trả về; dùng `count_over_time({...}[5m])` hoặc aggregation thích hợp để đếm theo cửa sổ.
8. Không nhất thiết. Một request có thể tạo nhiều log lines; logs có thể bị duplicate/drop, còn 5xx count đo response events. So request IDs, event types, scope, time windows và coverage.

**Ghi nhớ:** **một truy vấn log đáng tin bắt đầu bằng đúng datasource, đúng service, đúng environment và đúng time range**. Sau đó mới lọc nội dung, parse fields và tổng hợp. Hãy xác minh schema trong Explore, đọc query thực thi, giữ rõ khác biệt giữa log lines và requests, đồng thời đối chiếu metrics/trace bằng cùng scope và quyền. Một panel rỗng hoặc limit chạm trần là tín hiệu cần kiểm tra, không tự là bằng chứng không có lỗi.

