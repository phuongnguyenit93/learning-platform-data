# Hiển thị bảng tổng hợp lỗi mà vẫn giữ đường đến log gốc

Một dashboard vận hành hiển thị hàng nghìn dòng lỗi từ Loki. Người trực cần trả lời nhanh: **dịch vụ nào có nhiều lỗi nhất, loại lỗi nào tăng, và lỗi bắt đầu lúc nào?** Một bảng tổng hợp theo service/error code giúp so sánh số lượng lỗi, nhưng khi đã gom hàng nghìn log lines thành vài dòng, người xem có thể mất **dấu vết quay về log gốc**. Nếu chỉ hiển thị `error_code` và `count` mà không có link/drill-down, họ phải tự mở Explore, nhập lại labels và khoảng thời gian.

Bài này hướng dẫn thiết kế một **bảng tổng hợp lỗi có đường dẫn điều tra**: từ hàng tổng hợp → dashboard/log query chi tiết → log line gốc → trace/runbook liên quan khi có dữ liệu. Mục tiêu là giúp người trực đi từ “lỗi nào đang tăng?” đến “dòng log cụ thể nào ghi nhận lỗi này?” mà vẫn giữ đúng service, environment, thời gian và quyền truy cập.

Bài thuộc chương **Hiển thị log** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố.

> **Nguyên tắc:** Bảng tổng hợp là một **phép gom nhóm các log lines**. Một hàng summary đại diện cho nhiều bản ghi, không phải một log line duy nhất. Link từ hàng summary nên mở **truy vấn log gốc trong cùng phạm vi**; chỉ link đến một log cụ thể khi có định danh/timestamp đủ chính xác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **log line gốc**, **field được parse**, **label Loki**, **nhóm lỗi** và **hàng tổng hợp**.
2. Viết LogQL lọc lỗi theo service/environment và đếm log lines theo nhóm bằng `count_over_time()` và `sum by (...)`.
3. Chọn các chiều group-by có cardinality thấp, tránh gom theo `trace_id`, `request_id`, user ID hoặc message tùy ý.
4. Tạo **Table panel** từ kết quả LogQL metric query và định dạng số liệu/tên cột dễ đọc.
5. Dùng transformations có kiểm soát để chuyển labels thành cột, sắp xếp và lọc dữ liệu.
6. Phân biệt **số log lines lỗi** với **số HTTP requests lỗi**, vì một request có thể sinh nhiều log lines hoặc không sinh log.
7. Giữ `service`, `environment`, `error_code`, khoảng thời gian và các filter cần thiết khi drill-down.
8. Cấu hình **Data links** từ hàng summary sang dashboard chi tiết có Logs panel.
9. Tạo link từ **log line gốc** tới context/Explore/trace khi field và quyền cho phép.
10. Hiểu vì sao một hàng summary không thể trỏ tới một log duy nhất nếu chưa có khóa định danh.
11. Kiểm chứng URL, variable interpolation, query sau nội suy và dữ liệu bằng **Explore, Query inspector, Inspect → Data**.
12. Giữ bảo mật, retention, tenant scope và đường dẫn truy vết khi chia sẻ dashboard hoặc provisioning.

## 2. Kiến trúc: summary → raw logs → trace

Một thiết kế dễ vận hành có ba lớp:

```mermaid
flowchart TD
    A["Loki: raw log streams"] --> B["LogQL: parse + filter errors"]
    B --> C["count_over_time + sum by service/error_code"]
    C --> D["Grafana Table: error summary"]
    D -->|"Click service/error group"| E["Dashboard B: filtered Logs panel"]
    E -->|"Open in Explore / show context"| F["Raw log lines + surrounding context"]
    F -->|"trace_id exists and access allowed"| G["Tempo trace"]
    D --> H["Keep time range, environment, cluster"]
    H --> E
```

| Lớp | Hiển thị | Câu hỏi trả lời |
|---|---|---|
| **A — Summary** | Service, error code, log count, last-seen nếu nguồn hỗ trợ | Lỗi nào xuất hiện nhiều? |
| **B — Detail** | Các log lines lọc theo nhóm và thời gian | Những log nào tạo ra con số đó? |
| **C — Context** | Surrounding logs, request/trace ID, Tempo, runbook | Bản ghi thuộc request nào và xảy ra trong ngữ cảnh nào? |

Bảng A giúp **ưu tiên điều tra**. Dashboard B giúp **tái tạo tập log gốc**. Explore/log context giúp đọc **nội dung thực**. Tempo là nhánh liên kết tùy dữ liệu, không phải điều kiện để log line có giá trị.

### 2.1. Tại sao không chỉ dùng Logs panel cho mọi thứ?

Logs panel rất tốt để xem nội dung từng log line, nhưng khi có hàng nghìn dòng, người trực khó so sánh nhóm lỗi và tìm xu hướng. Table summary giúp:

- Xếp nhóm theo service/error code.
- So sánh số dòng lỗi trong một cửa sổ.
- Lọc top groups để ưu tiên.
- Tạo link theo từng hàng.
- Giữ một bảng gọn trong dashboard overview.

Tuy vậy, **Logs panel phải còn ở trang chi tiết** để xem log gốc; Table summary không thay thế nội dung log.

### 2.2. Vì sao không group-by theo message hoặc ID?

Message có thể chứa path, user ID, request ID, timestamp hoặc dữ liệu động. Group-by theo toàn bộ message thường tạo cardinality rất cao, mỗi dòng gần như thành một nhóm riêng. Dùng các field đã chuẩn hóa như:

- `service_name`
- `environment`
- `error_code`
- `error_type`
- `component`
- `http_status`

Chỉ chọn các field thực sự có trong log schema và cần cho vận hành.

## 3. Hiểu cấu trúc log trước khi viết LogQL

Một log line JSON minh họa:

```json
{
  "timestamp": "2026-12-08T10:12:34.120Z",
  "level": "ERROR",
  "service": "checkout",
  "environment": "production",
  "error_code": "PAYMENT_TIMEOUT",
  "message": "upstream payment request timed out",
  "request_id": "req-7f31",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Loki thường lưu **log stream** theo labels và log entries có timestamp/line. Các labels có thể là `service_name`, `environment`, `cluster`; JSON fields như `error_code`, `request_id`, `trace_id` có thể chỉ nằm trong **nội dung log** cho đến khi parser `json` trích xuất chúng.

### 3.1. Label Loki khác JSON field

| Thuộc tính | Ví dụ | Vai trò |
|---|---|---|
| Stream label | `service_name="checkout"` | Chọn stream ở selector `{...}` |
| Stream label | `environment="production"` | Phân vùng dữ liệu |
| Parsed JSON field | `error_code="PAYMENT_TIMEOUT"` | Lọc/group sau parser |
| Parsed JSON field | `trace_id="4bf..."` | Liên kết trace |
| Parsed JSON field | `request_id="req-7f31"` | Định danh request |
| Log line | Toàn bộ JSON/text | Nội dung gốc cần xem lại |

Không đặt `trace_id` hay `request_id` thành **index label** tùy tiện trong Loki: cardinality cao có thể làm tăng chi phí và ảnh hưởng hiệu năng. Dùng structured metadata hoặc field trong log theo kiến trúc ingestion phù hợp.

### 3.2. Đặt tên field nhất quán

Các ứng dụng có thể dùng `service`, `service_name`, `app`; `level`, `severity`, `log_level`; `error_code`, `code` hoặc `exception_type`. Trước khi xây dashboard, thống nhất schema hoặc tạo bước normalize. Không giả định `level="ERROR"` giống `level="error"` nếu chưa kiểm tra dữ liệu và cách parser.

### 3.3. Log line gốc phải còn đủ ngữ cảnh

Một summary tốt không cần hiển thị mọi field. Nhưng khi drill-down, cần còn:

- Timestamp.
- Stream labels (service, environment, cluster, namespace).
- Nội dung log nguyên bản hoặc phần đã redact.
- Error code/type.
- Request ID/trace ID nếu có và được phép.
- Source/pod/container khi hữu ích.

Nếu pipeline đã loại bỏ field/line gốc, Grafana không thể tái tạo nội dung không còn trong Loki.

## 4. LogQL: lọc log lỗi trước khi tổng hợp

Ví dụ selector:

```logql
{environment="production", service_name=~"checkout|payment"}
```

Selector chỉ chọn stream labels. Sau đó có thể lọc nội dung và parse JSON:

```logql
{environment="production", service_name=~"checkout|payment"}
| json
| level="ERROR"
| __error__=""
```

Ý nghĩa:

1. Chọn stream production và service checkout/payment.
2. `| json` parse fields từ JSON log line.
3. `| level="ERROR"` chỉ giữ log có level tương ứng.
4. `| __error__=""` giữ các dòng không có parser error ở bước đó.

Nếu hệ thống ghi `severity="error"` thay cho `level="ERROR"`, phải sửa query theo schema thực. Không dùng một parser/filter mẫu cho mọi ứng dụng.

### 4.1. Lọc error code sau parse

```logql
{environment="production", service_name="checkout"}
| json
| level="ERROR"
| error_code="PAYMENT_TIMEOUT"
| __error__=""
```

`error_code` trong ví dụ là **field được parser trích xuất**. Nếu nó không tồn tại, query có thể không trả kết quả. Cần mở raw logs trong Explore để xác nhận parser tạo field đúng tên và đúng kiểu.

### 4.2. LogQL pipeline filter không phải selector label

- `{service_name="checkout"}`: lọc **stream labels**.
- `| json`: parse log content.
- `| level="ERROR"`: lọc **parsed label/field** sau parser.
- `|= "timeout"`: tìm chuỗi trong log line.
- `|~ "timeout|deadline"`: lọc bằng regex trên nội dung.

Đặt selector label có độ chọn lọc tốt trước các pipeline stages giúp giới hạn dữ liệu đọc. Tránh bắt đầu bằng selector quá rộng như `{}` trên production.

### 4.3. Parser errors cần được quan sát

Nếu nhiều dòng không phải JSON hoặc schema không đồng nhất, `| json` có thể sinh `__error__`. Lọc `| __error__=""` giúp loại dòng parse lỗi khỏi phép tổng hợp dựa vào JSON fields, nhưng cũng có thể **che một vấn đề chất lượng log** nếu không có panel riêng đếm parser failures.

Có thể tạo panel riêng tìm parse errors theo cách phù hợp với LogQL/version, và giữ raw Logs panel để xem dòng gốc. Đừng chỉ bỏ mọi parser error rồi kết luận không có lỗi ứng dụng.

## 5. Tạo bảng tổng hợp lỗi bằng count_over_time

Giả sử muốn đếm log ERROR theo service và error code trong **toàn bộ time range đang chọn**.

```logql
sum by (service_name, error_code) (
  count_over_time(
    {environment="production", service_name=~"checkout|payment"}
    | json
    | level="ERROR"
    | __error__=""
    [$__range]
  )
)
```

**Cấu hình quan trọng:** dùng query dạng **Metric** và chế độ **Instant** để trả một kết quả tổng hợp cho time range hiện tại. Nếu dùng Range query với `[$__range]`, tại mỗi evaluation step nó có thể tính một cửa sổ trượt dài bằng toàn bộ range; Table khi đó không còn đơn giản là tổng duy nhất của cả khoảng.

### 5.1. Từng phần của query

| Thành phần | Ý nghĩa |
|---|---|
| Selector `{environment=..., service_name=...}` | Chọn log streams |
| `| json` | Parse fields từ log line |
| `| level="ERROR"` | Chỉ lấy dòng ERROR |
| `| __error__=""` | Bỏ log parse lỗi trong query này |
| `count_over_time(...[$__range])` | Đếm log entries trong cửa sổ dashboard |
| `sum by (service_name, error_code)` | Cộng nhóm theo service và error code |

Kết quả là **log lines** khớp bộ lọc, không tự là số requests, số người dùng hoặc số incident.

### 5.2. Ví dụ kết quả mong đợi

| service_name | error_code | Value (log lines) |
|---|---|---:|
| checkout | PAYMENT_TIMEOUT | 184 |
| checkout | DB_POOL_EXHAUSTED | 36 |
| payment | GATEWAY_502 | 92 |
| payment | TOKEN_EXPIRED | 17 |

Đây là số liệu giả lập. Một request có thể sinh nhiều dòng PAYMENT_TIMEOUT, hoặc một request chỉ có một log ở gateway. Không đổi tiêu đề cột thành “Số request lỗi” nếu chưa có định nghĩa one-log-per-request và đã xác minh.

### 5.3. Chọn cửa sổ tổng hợp

- `[$__range]`: tổng log lines khớp trong time range dashboard, phù hợp bảng summary theo khoảng.
- `[5m]`: đếm trong 5 phút gần nhất tại mỗi evaluation.
- `[1h]`: đếm trong một giờ trượt tại mỗi evaluation.

Nếu muốn **trend** theo thời gian, dùng Range query với cửa sổ ngắn và step thích hợp. Nếu muốn **tổng cả dashboard range**, dùng Instant query với `[$__range]`.

### 5.4. Bảng top errors

Có thể sắp xếp theo Value giảm dần trong Grafana Table, hoặc giới hạn top nhóm bằng chức năng/biểu thức phù hợp. Nếu dùng `topk`, phải xác định rõ top theo **toàn bộ tập service** hay theo từng service. Ví dụ:

```logql
topk(
  10,
  sum by (service_name, error_code) (
    count_over_time(
      {environment="production"}
      | json
      | level="ERROR"
      | __error__=""
      [$__range]
    )
  )
)
```

Query này minh họa top 10 nhóm `(service_name,error_code)` trong tập chọn; không đảm bảo mỗi service có top 10. Nếu mục tiêu là top 10 mỗi service, cần thiết kế grouping/query khác và xác minh hỗ trợ trong LogQL version.
### 5.5. Không group-by theo message hoặc ID

Không nên group theo toàn bộ `message`, `trace_id` hoặc `request_id`. Message/trace/request ID thường có cardinality cao và mỗi nhóm có thể chỉ một vài entries. Kết quả vừa tốn tài nguyên vừa không phải bảng tổng hợp hữu ích. Giữ ID trong **raw log detail** để drill-down, không dùng làm dimension summary trừ use case rất cụ thể.

## 6. Tạo Table panel từ LogQL metric query

Sau khi query trả về các series có labels `service_name`, `error_code` và value count, tạo **Table visualization** để hiển thị một hàng cho mỗi nhóm.

Quy trình giao diện có thể khác theo Grafana/Loki version:

1. Thêm panel mới, chọn Loki data source.
2. Chọn query type **Metric**.
3. Dán LogQL aggregation ở mục 5.
4. Chọn **Instant** nếu mục tiêu là một tổng cho toàn dashboard time range.
5. Chuyển Visualization thành **Table**.
6. Mở **Inspect → Data** để xem fields và labels thực tế.
7. Nếu labels còn nằm trong metadata/frame, dùng transformation **Labels to fields** khi phù hợp.
8. Dùng **Organize fields by name** để đặt thứ tự/tên cột, ẩn cột không cần.
9. Sort Value giảm dần; chỉ dùng Limit/top-k nếu người trực hiểu rõ đó là top của tập nào.
10. Save và thử đổi service/time range.

### 6.1. Cấu trúc bảng đề xuất

| Cột | Nguồn | Hiển thị | Có nên group-by? |
|---|---|---|---|
| Service | Stream label | checkout | Có |
| Environment | Stream label | production | Có nếu bảng nhiều môi trường |
| Error code | Parsed JSON field | PAYMENT_TIMEOUT | Có |
| Log lines | `count_over_time` | 184 | Giá trị aggregate |
| Last seen | Query/field riêng nếu có | Timestamp | Không nhất thiết |
| Drill down | Data link | Xem log gốc | Không phải dữ liệu metric |

Không tạo `Last seen` bằng cách gắn nhãn một timestamp giả. Nếu cần cột này, phải có query/field trả về **thời điểm cuối thực sự quan sát được** và kiểm tra time semantics.

### 6.2. Labels to fields

Khi Loki metric query trả series labels, transformation **Labels to fields** có thể biến labels thành columns trong Table. Kiểm tra:

- Label nào được chuyển thành field?
- Value field có bị rename hoặc lặp?
- Có duplicate field names khi nhiều queries?
- Service/environment có còn sau Join?
- Field `error_code` được parse từ log content hay là stream label?

Không cần thêm transformation nếu datasource đã trả data frame với columns đúng. Mỗi bước thừa có thể làm thay đổi shape mà data link đang tham chiếu.

### 6.3. Organize fields by name

Dùng **Organize fields** để:

- Đặt tên `Value` thành `Log lines`.
- Đưa `service_name`, `environment`, `error_code` lên trước.
- Ẩn labels nội bộ không cần cho người xem.
- Giữ các field phục vụ data link.

Ẩn cột trên Table **không có nghĩa field không còn trong data frame** ở mọi cấu hình, nhưng transformation Filter/Organize có thể loại bỏ field downstream. Sau khi thay đổi, phải thử link; đừng giả định `__data.fields["service_name"]` vẫn có nếu field đã bị loại.

### 6.4. Group by transformation khi nào cần?

Nếu query trả **raw rows** thay vì LogQL metric aggregation, transformation **Group by** có thể gom rows theo service/error code và áp dụng Count/other calculations lên fields phù hợp.

Tuy nhiên, với Loki, ưu tiên **aggregate tại LogQL** khi có thể:
- Giảm số log lines phải gửi/render.
- Tận dụng cơ chế query/aggregation của Loki.
- Giữ định nghĩa metric summary ở một nơi.
- Tránh đưa hàng nghìn raw lines về Grafana rồi mới Group by.

Nếu dùng Group by ở Grafana, phải kiểm tra Count đang đếm **rows**, **non-null values** hay một field cụ thể theo semantics của transformation; không gọi là số requests nếu input là log lines.

### 6.5. Giữ bảng có thể điều tra

Không chỉ hiển thị số lượng. Người trực cần biết nhóm đó thuộc đâu và link sẽ lọc ra gì. Cột tối thiểu nên có:

- Service.
- Error code/type.
- Count log lines.
- Environment hoặc cluster nếu dashboard nhiều scope.
- Link/drill-down.
- Khoảng thời gian đang áp dụng ở dashboard.

Một bảng có 184 errors mà không có service/time/context có thể đẹp nhưng không giúp điều tra.

## 7. Hai kiểu “đường đến log gốc”

Phải xác định link cần làm gì:

**Kiểu A — Link từ hàng tổng hợp tới tập log gốc:** click `checkout / PAYMENT_TIMEOUT / 184` sẽ mở dashboard chi tiết với Logs panel đã lọc checkout + PAYMENT_TIMEOUT + cùng time range. Người xem có thể thấy nhiều raw log lines thuộc nhóm đó.

**Kiểu B — Link từ một log line cụ thể tới đúng bản ghi/context:** click một raw row có timestamp và request/trace ID sẽ mở context/Explore/trace theo định danh đó. Đây mới là link có thể hướng đến **một sự kiện cụ thể** nếu khóa đủ duy nhất.

```text
Summary row:
  checkout | PAYMENT_TIMEOUT | 184
      |
      v
Detail query:
  tất cả log lines checkout/PAYMENT_TIMEOUT trong time range
      |
      v
Raw log line:
  10:12:34.120Z | request_id=req-7f31 | trace_id=4bf...
      |
      v
Trace context:
  trace 4bf... (nếu có, còn retention và có quyền)
```

### 7.1. Một nhóm summary không thể chỉ ra một log duy nhất

Nếu có 184 dòng PAYMENT_TIMEOUT, không tồn tại một log line “đại diện duy nhất” trừ khi bạn định nghĩa thêm:
- Dòng đầu tiên trong khoảng.
- Dòng mới nhất.
- Dòng có severity cao nhất.
- Một sample được chọn có quy tắc rõ.
- Một request/trace ID cụ thể.

Không gắn data link bằng một `trace_id` tùy tiện từ một row sau Join nếu không biết nó thuộc log nào. Link nhóm nên mở **tập logs đã lọc**, và người dùng chọn raw line cụ thể sau đó.

### 7.2. Giữ nguyên log line trong lớp detail

Dashboard B nên có:
1. Logs panel truy vấn các dòng gốc.
2. Thứ tự mới nhất hoặc cũ nhất theo hướng điều tra.
3. Context view để xem các dòng xung quanh nếu plugin/version hỗ trợ.
4. Các fields đã parse (level, error_code, request_id, trace_id).
5. Data link tới trace/runbook nếu có.
6. Không chỉ dùng Table transformation đã gộp khiến log message biến mất.

Nếu chỉ còn data frame aggregate, không thể tái tạo `message`, timestamp và raw labels của từng bản ghi.
## 8. Data link từ hàng summary sang dashboard log detail

Giả sử Dashboard A có Table fields `service_name`, `environment`, `error_code`. Dashboard B có UID minh họa `log-error-detail`, variables `service`, `environment`, `error_code` và một Logs panel truy vấn raw lines.

Mẫu URL cho **Table row data link**:

```text
/d/log-error-detail/error-detail?var-service=${__data.fields["service_name"]:percentencode}&var-environment=${__data.fields["environment"]:percentencode}&var-error_code=${__data.fields["error_code"]:percentencode}&from=${__from}&to=${__to}
```

UID, slug và variable names phải khớp dashboard thật. Dùng URL editor suggestions của Grafana để chọn biến được hỗ trợ, sau đó kiểm tra URL thực sau interpolation.

### 8.1. Các biến link thường dùng

| Biểu thức | Giá trị |
|---|---|
| `${__data.fields["service_name"]}` | Giá trị service ở row được click, nếu field còn trong data frame |
| `${__data.fields["environment"]}` | Environment của row |
| `${__data.fields["error_code"]}` | Error code của row |
| `${__from}` | Bắt đầu time range hiện tại, epoch milliseconds |
| `${__to}` | Kết thúc time range hiện tại, epoch milliseconds |
| `:percentencode` | Mã hóa value cho URL query parameter |

### 8.2. Row fields khác với value đang click

`__value.raw` thường là raw value của field đang click. Nếu click cột `Log lines`, giá trị này có thể là 184; nó không phải service hay error code. Với Table row link, tham chiếu các field khác trong cùng row bằng `__data.fields["field_name"]` khi visualization hỗ trợ.

Kiểm tra sau **tất cả transformations**. Nếu `Organize fields`/Filter fields đã loại `service_name`, expression có thể rỗng hoặc không resolve như dự định. Thử click hai rows khác nhau và xác nhận URL chứa service/error code tương ứng.

### 8.3. Giữ time range của summary

`from=${__from}&to=${__to}` chuyển khoảng dashboard A sang B bằng epoch milliseconds. Nhờ vậy truy vấn chi tiết tìm cùng khoảng log đã được tổng hợp. Nếu dùng tùy chọn **Include current time range** cùng lúc, tránh truyền tham số trùng không cần thiết và kiểm tra URL sau cùng.

Không thay time range incident cũ bằng `now-1h`: đó là cửa sổ trượt, mỗi lần mở sẽ chỉ một khoảng khác. Nếu cần tìm quanh một log line, dùng time range nhỏ được xác định từ timestamp thực hoặc data link theo row.

### 8.4. Percent encoding và tên biến đích

`service_name` là **field** trong Table, còn `service` là **variable** trong dashboard B. Tên hai thứ không cần giống nhau, nhưng link phải map rõ:

```text
field service_name -> query parameter var-service
field error_code   -> query parameter var-error_code
```

Dùng `:percentencode` cho từng giá trị đơn để ký tự như dấu cách, `&`, `#` không phá cấu trúc URL. URL encoding không thay thế regex escaping khi B nội suy giá trị vào LogQL.

Summary row thường có một service và một error code nên single-value là phù hợp. Nếu cần Multi-value, phải dùng repeated query parameters/formatter đúng với variable đích; không nối values bằng dấu phẩy rồi mặc định Grafana tách chúng.

## 9. Dashboard B: truy vấn raw logs theo summary row

Trong Dashboard B, định nghĩa variables:
- `service` — chọn service.
- `environment` — chọn môi trường.
- `error_code` — chọn loại lỗi, nếu dashboard cho phép.

Raw Logs panel có thể dùng:

```logql
{environment="$environment", service_name=~"${service:regex}"}
| json
| level="ERROR"
| error_code=~"${error_code:regex}"
| __error__=""
```

Kiểm tra:
1. Các variable có đúng tên và option values?
2. `service_name`/`environment` có phải Loki stream labels?
3. `error_code` có được parse từ JSON không?
4. Multi-value có dùng `=~` và formatter regex phù hợp không?
5. Có log parse errors cần panel riêng?
6. Có cần filter `cluster`, `namespace`, `container` để tránh lẫn scope?

Nếu service/error code có ký tự đặc biệt, kiểm tra query interpolation và regex escaping. URL encoding ở link chỉ truyền giá trị tới B; parser/regex của LogQL là **tầng escaping riêng**.

### 9.1. Raw Logs panel không nên tiếp tục aggregate

Ở Dashboard B, query nên trả **log stream entries** để Logs visualization hiển thị từng line. Không dùng `count_over_time()` cho panel cần nội dung `message`. Dùng hai queries/panels khác nhau nếu cần vừa có số lượng vừa có raw logs.

### 9.2. Sắp xếp và giới hạn

- Chọn order newest/oldest theo hướng điều tra.
- Dùng time range hẹp hơn khi cần.
- Lọc service/error_code trước.
- Giữ labels quan trọng.
- Tránh tải hàng trăm nghìn lines một lúc.
- Dùng context around selected line khi cần và khi datasource hỗ trợ.

Giới hạn hiển thị giúp UI nhẹ hơn, nhưng **không có nghĩa những log bị giới hạn là không tồn tại**. Nói rõ panel hiển thị một phần khi có limit.
## 10. Giữ đường đến đúng log line, không chỉ đúng nhóm

Khi đã vào raw Logs panel, mỗi dòng nên cung cấp timestamp, message, labels và fields đã parse. Nếu có request ID/trace ID, có thể tạo data link để mở trang detail hoặc Tempo.

### 10.1. Link theo request ID

Giả sử raw log row có `request_id` và dashboard đích có variable `request_id`:

```text
/d/log-line-detail/request?var-service=${__data.fields["service_name"]:percentencode}&var-request_id=${__data.fields["request_id"]:percentencode}&from=${__from}&to=${__to}
```

Link chỉ hướng tới đúng một request nếu:
- request_id thực sự tồn tại trong raw row.
- request_id đủ duy nhất trong tenant/time scope.
- Query detail dùng đúng labels/service/environment.
- ID được giữ nguyên và không bị cắt/đổi kiểu.
- Người click có quyền xem log đó.

Nếu `request_id` không tồn tại hoặc bị loại khỏi data frame, link không thể tự suy ra nó từ summary count.

### 10.2. Link theo timestamp và error code chưa chắc là một log duy nhất

Một URL chỉ truyền service + error code + from/to sẽ mở **nhiều log lines** cùng nhóm. Muốn lọc chính xác hơn, cần:
- Một ID duy nhất (request_id/event_id) nếu được phép.
- Hoặc timestamp cụ thể + một cửa sổ hẹp + fingerprint/message criteria.
- Hoặc click trực tiếp raw log row trong Logs panel.

Timestamp có thể trùng nhau giữa nhiều events; không gọi nó là unique identifier.

### 10.3. Giữ trace_id để đi tiếp tới Tempo

Nếu log line có `trace_id`, giữ nó dưới dạng **string** và tạo link tới trace view theo cách Tempo/Grafana version hỗ trợ. Không đưa `trace_id` vào group-by summary, vì sẽ tạo một row cho mỗi trace và phá ý nghĩa tổng hợp.

Có thể:
- Dùng Data links từ raw log field.
- Dùng derived fields/correlation nếu datasource hỗ trợ.
- Dùng trace-to-logs/log-to-traces configuration phù hợp.
- Dùng Explore hoặc Tempo datasource query để mở trace cụ thể.

Không tự dựng một Explore URL JSON dài nếu chưa kiểm tra cấu trúc URL/UID/version; ưu tiên URL được Grafana tạo hoặc data link editor có sẵn.

### 10.4. Link đến Explore và context

Logs visualization/Explore có các thao tác hỗ trợ mở log trong **Explore** hoặc xem **context** xung quanh log đã chọn, tùy phiên bản và datasource. Context hữu ích khi cần xem dòng trước/sau của cùng stream.

- Dùng thao tác built-in nếu có để giữ query/time/labels đúng.
- Không nhầm context quanh một dòng với toàn bộ request trace.
- Kiểm tra context có cùng tenant và stream labels.
- Nếu query bị giới hạn số dòng, context không tự khôi phục các dòng đã hết retention.

## 11. Giữ timestamp và time range khi drill-down

Bảng summary tính log count theo dashboard time range. Nếu link không giữ khoảng này, người dùng có thể thấy số liệu khác và tưởng summary sai.

### 11.1. Thời gian của dashboard và timestamp của log line

| Giá trị | Ý nghĩa |
|---|---|
| Dashboard `from/to` | Khoảng đã dùng để tạo summary |
| Log timestamp | Thời điểm log event theo nguồn |
| Ingestion time | Thời điểm log được ingest, có thể trễ |
| Browser local time | Cách UI hiển thị timestamp theo timezone |
| Trace start | Thời điểm span/trace bắt đầu theo telemetry |

Đừng trộn event time và ingest time. Một dòng log xảy ra 10:12 UTC nhưng đến Loki 10:14 có thể xuất hiện muộn; query theo thời gian sự kiện cần dùng timestamp mà pipeline thực sự index.

### 11.2. Absolute range cho điều tra và postmortem

```text
from=1796700000000
to=1796701800000
```

Các số trên chỉ minh họa epoch milliseconds. Khi tạo link, ưu tiên built-in `__from`/`__to` từ dashboard A để giữ đúng range. Với postmortem cần tái hiện lâu dài, absolute time range đáng tin hơn `now-1h`.

### 11.3. Mở rộng khoảng xem cho context

Một bảng tổng hợp lỗi trong 30 phút có thể link sang B với đúng 30 phút đó. Nếu người trực muốn xem log xung quanh một dòng cụ thể, họ có thể thu hẹp time picker hoặc dùng context built-in.

Không tự cộng/trừ timestamp bằng phép toán trong data-link expression nếu Grafana không hỗ trợ expression đó. Dùng time picker hoặc cơ chế URL/time variables được hỗ trợ.

### 11.4. Timezone

Epoch milliseconds biểu diễn một thời điểm tuyệt đối. Timezone chỉ điều khiển cách hiển thị. Nếu dashboard A ở UTC và B ở timezone địa phương, timestamp trên đồng hồ có thể khác nhưng cùng epoch. Ghi rõ UTC/offset trong runbook và incident report để tránh nhầm.

## 12. Correlation: log gốc tới metrics và traces

Một lỗi có thể xuất hiện ở nhiều tín hiệu:
- Prometheus cho biết tần suất lỗi/traffic.
- Loki cho biết nội dung log line.
- Tempo cho biết trace/span liên quan nếu được thu thập.

Bảng summary không cần chứa tất cả các tín hiệu; nó cần giữ **keys đủ để mở đúng ngữ cảnh**.

### 12.1. Giữ các labels chung

| Khái niệm | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | `service` hoặc `service_name` | `service_name` | `resource.service.name` |
| Environment | `environment` | `environment` | resource attribute tương ứng |
| Cluster | `cluster` | `cluster` | resource attribute tương ứng |
| Trace | Có thể có exemplar/trace ID theo instrumentation | `trace_id` trong log field | trace ID |
| Request | Tùy metric labels, tránh cardinality cao | `request_id` trong log field | span attributes nếu có |

Các tên chỉ là ví dụ. Cần một contract mapping để service/env/cluster thật sự cùng nghĩa; đổi tên field không làm các giá trị khác nhau trở nên tương đương.

### 12.2. Từ log line sang Tempo

Khi log line có trace ID:
1. Xác nhận ID là chuỗi hợp lệ và đúng trace format.
2. Dùng data link/derived field theo cấu hình Tempo của Grafana.
3. Mở trace với đúng Tempo datasource/tenant.
4. Kiểm tra time range/retention và quyền.
5. Nếu trace không còn, vẫn giữ log line gốc làm bằng chứng.

Không đưa trace ID vào URL nếu policy coi nó là thông tin nhạy cảm hoặc có thể nhận diện người dùng.
## 13. Transformations: giữ các field cần cho đường dẫn

Data link chỉ hoạt động nếu data frame sau transformations còn các fields mà link tham chiếu.

Một pipeline có thể là:

```text
Loki Metric query
  → Labels to fields
  → Organize fields
  → Sort by Log lines DESC
  → Table + row data link
```

### 13.1. Thứ tự và hậu quả

| Transformation | Dùng để | Rủi ro với drill-down |
|---|---|---|
| Labels to fields | Chuyển labels thành cột | Field có thể đổi tên/kiểu |
| Organize fields | Đổi thứ tự/tên/ẩn | Link tham chiếu tên cũ |
| Filter fields by name | Chỉ giữ cột cần | Loại service/error_code |
| Join by field | Ghép query frames | Nhân rows hoặc null |
| Group by | Tổng hợp raw rows | Mất log message/request_id |
| Reduce | Rút gọn series | Không còn từng event |
| Sort by | Xếp thứ tự | Không làm sai giá trị nhưng thay thứ tự hàng |

### 13.2. Không Join summary với một raw log row tùy tiện

Một nhóm lỗi có 184 log lines; nếu Join summary với một raw query trả nhiều rows, có thể nhân bản summary hoặc ghép nhầm error_code/trace_id. Nếu cần thêm field `last_seen`, tạo query summary độc lập có cùng khóa `(service_name,error_code)` và kiểm tra Join cardinality.

Không gắn trace ID của một row bất kỳ thành trace ID của toàn nhóm.

### 13.3. Bảo toàn keys qua transformations

Trước khi cấu hình link, mở **Inspect → Data** và ghi tên field cuối cùng. Sau khi đổi transformation:
- Kiểm tra field có tồn tại.
- Kiểm tra giá trị ở đúng row.
- Kiểm tra kiểu string/numeric.
- Thử link từ ít nhất hai rows.
- Đảm bảo hidden field vẫn khả dụng trong data-link context của visualization; nếu không, giữ field trong data frame và chỉ ẩn bằng cách an toàn đã thử.

## 14. Bảo mật và dữ liệu nhạy cảm

Logs thường có dữ liệu tự do và có thể chứa secrets/PII. Một dashboard tổng hợp lỗi có thể an toàn hơn raw logs, nhưng link drill-down vẫn dẫn tới dữ liệu nhạy cảm.

### 14.1. Không đưa nội dung nhạy cảm vào summary

Tránh group/display theo:
- Email, số điện thoại, tên người dùng.
- Authorization headers, cookies, tokens.
- Request/response bodies có dữ liệu khách hàng.
- SQL có literal nhạy cảm.
- URL query string chứa credentials.
- Session IDs hoặc định danh cá nhân không cần thiết.

Chỉ hiển thị error code/type đã chuẩn hóa và số lượng. Dùng pipeline redaction ở nguồn khi cần; ẩn field trên Grafana không thay việc bảo vệ dữ liệu ở backend.

### 14.2. Data link không cấp quyền

Một link tới Dashboard B/Explore không vượt qua Loki tenant authorization. Người nhận phải có quyền đọc data source, organization/tenant và dashboard. Nếu link mở ra No data/403, kiểm tra quyền; không nhúng token vào URL để “làm cho link hoạt động”.

### 14.3. Tránh biến high-cardinality thành query variable rộng

Không tạo variable dropdown gồm hàng triệu request IDs. Nếu cần tìm request cụ thể, dùng data link/context từ một raw row và một query giới hạn time range. Cân nhắc privacy và audit trước khi đưa ID vào browser URL/history.

### 14.4. Giữ đường dẫn nội bộ trong phạm vi được phép

Dashboard links/runbooks có thể lộ hostname hoặc project nội bộ. Dùng URL tương đối/đích đã được phê duyệt; không để log field không tin cậy quyết định host ngoài. Review quyền khi share dashboard.

## 15. Hiệu năng: tổng hợp trước, raw logs sau

- Dùng stream selectors có độ chọn lọc tốt: service/environment/cluster.
- Đặt parser và line filters hợp lý.
- Chọn time range cần thiết, không query toàn retention nếu không có lý do.
- Group theo labels/fields cardinality thấp.
- Dùng metric query `count_over_time` cho summary thay vì đưa tất cả log lines về Grafana.
- Dùng raw Logs panel chỉ khi drill-down.
- Tránh nhiều regex không cần thiết và parse toàn bộ JSON khi chỉ cần một field.
- Kiểm tra query duration/bytes/series trong Query inspector hoặc Loki metrics theo quyền.
- Dùng recording/rules hoặc hệ thống tổng hợp phù hợp nếu dashboard summary rất phổ biến và chi phí cao, nhưng xác định retention/freshness.

### 15.1. Limit không phải bằng chứng dữ liệu không tồn tại

Nếu Logs panel giới hạn 1.000 lines, nó chỉ hiển thị một phần kết quả. Không được kết luận “có đúng 1.000 errors” từ panel raw logs bị cắt. Summary `count_over_time` có thể đếm nhiều hơn vì nó tổng hợp ở backend.

### 15.2. Chọn cửa sổ và step

Summary cả dashboard range nên dùng Instant với `[$__range]`. Trend errors theo 5 phút dùng Range với `[5m]` và step phù hợp. Hai panel có thể hiển thị số khác nhau vì **một panel đếm tổng khoảng**, panel kia là **cửa sổ trượt tại từng evaluation**.
## 16. Troubleshooting: bảng có số nhưng link không mở đúng log

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| Table không có cột service/error_code | Labels chưa chuyển thành fields hoặc parser không trích xuất | Inspect Data, sửa parser/Labels to fields |
| Count bằng 0 dù có raw errors | Filter level/code sai hoặc parser field khác tên | Mở Explore, kiểm tra log schema |
| Bảng tổng hợp có quá nhiều rows | Group theo message/request ID/trace ID | Chọn dimensions cardinality thấp |
| Link mở B nhưng biến trống | Sai tên field hoặc target variable | Kiểm tra data frame cuối và `var-*` mapping |
| Tất cả rows mở cùng service | Data link dùng template variable dashboard thay row field | Dùng `__data.fields[...]` đúng context |
| Link chỉ truyền số 184 | Dùng `__value.raw` cho cột count | Tham chiếu service/error_code theo row |
| Link mở sai time range | Không truyền from/to hoặc dùng relative | Dùng current absolute time range |
| B không có raw logs | LogQL detail query sai labels/parser | Chạy query độc lập trong Explore |
| Link trả nhiều log lines | Summary row là một nhóm, không phải một event | Giữ link nhóm; chọn raw row cụ thể |
| Không mở được một request | Thiếu request_id hoặc ID không unique | Bổ sung key/giảm time range |
| Trace link không mở | Không có trace_id, sai datasource/tenant, retention | Kiểm tra log field và Tempo |
| Link rỗng sau Organize fields | Transformation loại field | Giữ field và kiểm tra Inspect Data |
| Link lỗi ký tự đặc biệt | URL value chưa encode | Dùng formatter phù hợp, test ampersand/slash |
| Summary count khác raw log panel | Time range, limit, filters hoặc query mode khác | So cùng range, filters, count semantics |
| Bảng top 10 thiếu một service | top-k toàn cục, không phải top 10/service | Ghi rõ phạm vi hoặc đổi thiết kế |
| Dashboard chậm | Query quá rộng, parser nhiều, cardinality cao | Tăng selectivity, rút time range, aggregate |
| Viewer không thấy logs | RBAC/tenant/data source permissions | Kiểm tra quyền thật |
| Link lộ dữ liệu nhạy cảm | ID/message trong URL hoặc table | Redact, bỏ field, review sharing |

### 16.1. Trình tự debug link

1. Click một hàng và copy/inspect URL thực.
2. Xác nhận UID/dashboard đích.
3. Xác nhận `var-service`, `var-environment`, `var-error_code` có giá trị từ đúng row.
4. Xác nhận `from`/`to` đúng.
5. Mở B và kiểm tra dropdown variables.
6. Chạy raw LogQL trong Explore với cùng variables.
7. Kiểm tra log lines trả về và labels.
8. Nếu vẫn rỗng, kiểm tra tenant, retention, permissions và ingestion delay.

### 16.2. Trình tự debug count

1. Chạy selector stream labels không pipeline.
2. Thêm parser `json` và quan sát parsed fields.
3. Thêm `level` filter.
4. Thêm `error_code` filter.
5. Thêm `count_over_time`.
6. Thêm `sum by`.
7. So query Instant/Range và time range.
8. So với raw Logs panel cùng filters; nhớ raw panel có thể giới hạn số dòng.

Không thay toàn query cùng lúc vì sẽ khó biết bước nào loại mất dữ liệu.

## 17. Quy trình nghiệm thu: chứng minh đường đi từ summary tới raw log

Một bảng summary chỉ hoàn thành khi người trực có thể **tái tạo nhóm log đã đếm** và mở được bản ghi gốc trong quyền cho phép.

### Bước 1 — Kiểm tra summary query

- Chọn service/environment rõ.
- Chạy query Metric/Instant với `[$__range]`.
- Xác minh count theo `service_name` và `error_code`.
- Kiểm tra parser errors và cardinality.
- Ghi time range.

### Bước 2 — Kiểm tra Table data frame

Mở Inspect → Data:
- Có service/environment/error_code không?
- Value là count log lines hay metric khác?
- Các fields có tên ổn định?
- Có row duplicate?
- Có transformations loại keys?

### Bước 3 — Kiểm tra data link

- URL sau interpolation có UID đúng?
- Giá trị row checkout khác payment?
- Ký tự đặc biệt được encode?
- From/to được giữ?
- Không có token/PII trong URL?

### Bước 4 — Kiểm tra dashboard detail

- Variables ở B chọn đúng.
- Raw Logs panel có cùng filters.
- Query trả log lines chứ không phải metric aggregate.
- Số log lines có thể lớn hơn limit hiển thị; ghi rõ.
- Click raw row để mở context/Explore nếu hỗ trợ.

### Bước 5 — Kiểm tra trace/runbook

- Trace ID có thật trong row và còn retention?
- Tempo datasource/tenant đúng?
- Viewer có quyền?
- Runbook link đúng môi trường?
- Không kết luận missing trace là missing request.

### Bước 6 — Save, reload và provisioning

1. Save dashboard A và B.
2. Reload A, click link.
3. Thử ít nhất hai nhóm lỗi.
4. Thử thay time range/service.
5. Nếu dashboard được provision, cập nhật source-of-truth và readback sau deploy.
6. Thử tài khoản Viewer, không chỉ Editor/Admin.
7. Ghi các giới hạn/NOT TESTED.
## 18. Tình huống điều tra: payment timeout tăng đột biến

### 18.1. Bối cảnh giả lập

Dashboard A trong 30 phút qua có summary:

| service_name | error_code | Log lines |
|---|---|---:|
| checkout | PAYMENT_TIMEOUT | 184 |
| checkout | DB_POOL_EXHAUSTED | 36 |
| payment | GATEWAY_502 | 92 |

Người trực click `checkout / PAYMENT_TIMEOUT / 184`. Dashboard B mở ra, nhưng Logs panel trả về **không có dòng nào**. Điều này chưa chứng minh summary sai; có thể link không truyền đúng variables, time range khác, query parser sai, hoặc log đã hết retention.

### 18.2. Cách điều tra

1. Copy URL sau click; kiểm tra `var-service=checkout`, `var-error_code=PAYMENT_TIMEOUT`, environment và from/to.
2. So sánh time range B với A; xác nhận absolute epoch ms.
3. Mở Explore Loki, chạy selector `{service_name="checkout", environment="production"}` trong cùng khoảng.
4. Thêm `| json` và xem parsed fields thực.
5. Kiểm tra `level` có thực là ERROR, `error_code` có đúng spelling/case.
6. Thêm filters lần lượt; xác định stage nào làm kết quả trống.
7. Kiểm tra query summary dùng `[$__range]` và Logs panel có cùng filter semantics.
8. Xem tenant, retention, ingestion delay và permissions.
9. Nếu raw logs có kết quả nhưng dashboard B không có, kiểm tra variables, query mode và dashboard datasource.
10. Nếu raw logs thật sự không còn, ghi rõ giới hạn retention; không tự tạo lại log lines từ count.

### 18.3. Kết luận có căn cứ

- Nếu query summary trả 184 nhưng detail query không trả, cần tìm **sự khác biệt giữa hai query**, time range, data source hoặc retention.
- Nếu summary và raw logs cùng trả dữ liệu, link drill-down hoạt động.
- Nếu log gốc đã hết retention, summary có thể không còn tái tạo được đầy đủ; cân nhắc retention/policy hoặc lưu event reference phù hợp.
- Không tạo một log giả để làm link “có kết quả”.
## 19. Bài thực hành: tạo bảng tổng hợp lỗi và giữ đường về log gốc

### Điều kiện lab

Cần Grafana, Loki data source và quyền sửa **hai dashboards thử nghiệm**. Có log JSON test với labels `service_name`, `environment` và fields `level`, `error_code`, `message`. Có thể dùng Loki test data hoặc nguồn lab tương thích.

Không cần gửi logs nhạy cảm vào lab. Nếu chưa có Loki hoặc không đủ quyền, đánh dấu phần tương ứng **NOT TESTED**.

### Phần A — Xác minh raw log schema

1. Mở Explore, chọn Loki datasource.
2. Chạy selector theo `service_name` và `environment`.
3. Mở một log line JSON.
4. Parse `json`; xác nhận fields `level`, `error_code`, `request_id`, `trace_id`.
5. Ghi rõ fields nào là stream labels và fields nào chỉ nằm trong log content.
6. Kiểm tra có dòng parse error không.
7. Xác định các field được phép hiển thị trên dashboard.

### Phần B — Tạo summary query

1. Tạo Dashboard A và một Table panel.
2. Chọn Loki, query type **Metric**.
3. Dùng mẫu:
   ```logql
   sum by (service_name, error_code) (
     count_over_time(
       {environment="production", service_name=~"checkout|payment"}
       | json
       | level="ERROR"
       | __error__=""
       [$__range]
     )
   )
   ```
4. Chọn **Instant**.
5. Chuyển sang Table.
6. Dùng Labels to fields nếu cần; Inspect Data để xác nhận labels/cột.
7. Đặt Value thành Log lines; sort giảm dần.
8. Không group-by request_id/trace_id/message.
9. Ghi lại time range và query thực.

### Phần C — Tạo Dashboard B có raw Logs panel

1. Tạo Dashboard B có UID/slug lab rõ.
2. Định nghĩa variables `service`, `environment`, `error_code`.
3. Thêm Logs panel query:
   ```logql
   {environment="$environment", service_name=~"${service:regex}"}
   | json
   | level="ERROR"
   | error_code=~"${error_code:regex}"
   | __error__=""
   ```
4. Xác nhận panel trả **log lines**, không phải metric aggregation.
5. Chọn thứ tự newest/oldest phù hợp.
6. Giới hạn khoảng thời gian và số dòng khi cần.
7. Kiểm tra có giữ message, timestamp và labels.

### Phần D — Data link từ summary row

1. Trên Table A, tạo **Data link**.
2. Đặt URL theo dashboard B:
   ```text
   /d/log-error-detail/error-detail?var-service=${__data.fields["service_name"]:percentencode}&var-environment=${__data.fields["environment"]:percentencode}&var-error_code=${__data.fields["error_code"]:percentencode}&from=${__from}&to=${__to}
   ```
3. Thay UID/slug theo dashboard lab.
4. Dùng URL editor suggestions nếu tên biến built-in khác phiên bản.
5. Click row checkout/PAYMENT_TIMEOUT.
6. Xác minh B chọn đúng service, environment, error code và time range.
7. Thử row payment/GATEWAY_502; URL và kết quả phải thay theo row.
8. Nếu URL rỗng, kiểm tra field names sau transformations.

### Phần E — Drill-down tới raw log và trace

1. Trong B, chọn một raw log line cụ thể.
2. Xác nhận timestamp và nội dung gốc.
3. Nếu có request_id, tạo data link tới detail page có filter request_id.
4. Nếu có trace_id và quyền Tempo, tạo link/derived field tới trace.
5. Xác minh trace đúng tenant và còn retention.
6. Không group trace_id trong summary.
7. Ghi rõ khi một link mở cả nhóm log thay vì một log line.

### Phần F — Kiểm tra biên và lỗi

1. Service name chứa dấu gạch hoặc ký tự đặc biệt.
2. Error code không có trong log schema.
3. Log JSON parse error.
4. Không có log lines trong time range.
5. Summary count khác số dòng panel raw do limit.
6. A và B dùng timezone khác.
7. Thay đổi variable service/environment.
8. Người Viewer thiếu quyền Loki.
9. Trace ID không có/trace hết retention.
10. Thử Save/reload và kiểm tra URL link.

### Phần G — Nghiệm thu

1. So count summary với LogQL độc lập trong Explore.
2. So detail query với cùng service/error/time range.
3. Kiểm tra URL sau interpolation.
4. Kiểm tra hai rows mở hai nhóm khác nhau.
5. Xác nhận raw log line có thể được đọc.
6. Kiểm tra bảo mật fields/tags/URL.
7. Nếu provisioning được dùng, readback cấu hình sau deploy.
8. Ghi các bước NOT TESTED.

### Phiếu nghiệm thu

| Mã | Tiêu chí đạt |
|---|---|
| **AC-01** | Phân biệt raw log, parsed field, stream label và summary row |
| **AC-02** | Query LogQL lọc đúng service/environment/error level |
| **AC-03** | Đếm log lines bằng `count_over_time` đúng time range |
| **AC-04** | Query tổng hợp dùng Instant khi cần một tổng cho dashboard range |
| **AC-05** | Không gọi số log lines là số HTTP requests nếu chưa có hợp đồng |
| **AC-06** | Chọn group-by cardinality thấp, giữ request/trace ID ở detail |
| **AC-07** | Table hiển thị service, environment, error_code và count |
| **AC-08** | Data link lấy đúng values từ row được click |
| **AC-09** | Link giữ from/to và mở đúng dashboard B |
| **AC-10** | Raw Logs panel truy vấn log entries, không aggregate |
| **AC-11** | Drill-down nhóm và drill-down một log cụ thể được phân biệt |
| **AC-12** | Field names sau transformations vẫn đáp ứng data link |
| **AC-13** | Trace link đúng trace ID/tenant khi có |
| **AC-14** | Không để log fields nhạy cảm lộ trong Table/URL |
| **AC-15** | Query inspector/Explore/Inspect Data xác minh được |
| **AC-16** | Save/reload/provisioning và Viewer permission được thử |
## 20. Checklist trước khi phát hành

- [ ] Định nghĩa rõ một hàng summary đại diện cho nhóm log nào.
- [ ] Selector có service/environment/cluster/tenant phù hợp.
- [ ] JSON/logfmt parser phù hợp schema thực.
- [ ] Parser errors không bị âm thầm bỏ mà không có kiểm soát.
- [ ] Metric query đếm log lines, không tự gọi là requests.
- [ ] `[$__range]` và Instant/Range mode được chọn đúng.
- [ ] Group-by dùng labels/fields cardinality thấp.
- [ ] Không group-by message, request_id, trace_id một cách tùy tiện.
- [ ] Table có service, error code, count và context cần thiết.
- [ ] Data link từ summary mở **nhóm raw logs** cùng filters/time range.
- [ ] Data link từ raw row mới dùng unique ID để hướng tới một log/request cụ thể.
- [ ] URL variables map đúng field → target `var-*`.
- [ ] Value có ký tự đặc biệt được URL encode.
- [ ] `from`/`to` giữ đúng khoảng dashboard A.
- [ ] Dashboard B có variables và Logs panel tương thích.
- [ ] Raw log panel còn timestamp, message và labels.
- [ ] Transformation không loại field mà data link cần.
- [ ] Log line/trace ID vẫn giữ string, không bị convert numeric.
- [ ] Tempo link được kiểm tra quyền, tenant và retention.
- [ ] Không coi log count bằng request count khi chưa có contract.
- [ ] Raw panel limit không bị hiểu là tổng số bản ghi.
- [ ] Không để PII/secrets trong Table, URL, tags hoặc links.
- [ ] RBAC/Loki tenant authorization được thử bằng Viewer.
- [ ] Query performance và time range hợp lý.
- [ ] Dashboard Save/reload và provisioning readback đạt.

## 21. Câu hỏi tự kiểm tra

1. Một row summary có 184 errors có đại diện một log line hay 184 log lines?
2. Vì sao `service_name` có thể là Loki label nhưng `error_code` là JSON field?
3. Parser `json` có vai trò gì trong LogQL?
4. `count_over_time` đếm log lines hay HTTP requests?
5. Vì sao query summary nên dùng Instant khi tính tổng `[$__range]`?
6. Range query với `[$__range]` khác Instant query thế nào?
7. Vì sao không group-by toàn bộ message?
8. Vì sao không đưa trace_id/request_id thành index labels tùy tiện?
9. `Labels to fields` giúp gì cho Table?
10. Organize fields có thể ảnh hưởng data link thế nào?
11. Vì sao summary row nên mở một tập logs thay vì một raw log tùy tiện?
12. Khi nào mới có thể link tới một log/request duy nhất?
13. `__value.raw` khác `__data.fields["service_name"]` ra sao?
14. Tại sao phải giữ `from`/`to`?
15. URL encoding và regex escaping khác nhau thế nào?
16. Bảng summary count có thể khác số dòng raw panel do nguyên nhân gì?
17. Vì sao log lines không tự bằng số requests?
18. Tại sao không thấy trace trong Tempo không chứng minh không có request?
19. Khi nào dùng `trace_id` để mở Tempo?
20. Nếu link mở sai service, cần kiểm tra fields/variables nào?
21. Nếu link mở đúng dashboard nhưng không có logs, nên debug theo thứ tự nào?
22. Vì sao một summary count không thể tái tạo raw message nếu log gốc đã hết retention?
23. Query parse errors bị loại có thể che vấn đề gì?
24. Vì sao không để PII/request body trong summary?
25. Data link có vượt qua Loki tenant authorization không?
26. Query limit trong Logs panel có nghĩa log không tồn tại không?
27. Vì sao nên aggregate tại Loki thay vì gửi mọi raw lines về Grafana?
28. Data frame sau Join có thể tạo duplicate count như thế nào?
29. Cần kiểm tra gì sau Save/reload/provisioning?
30. Bằng chứng nào chứng minh đường summary → detail → raw log hoạt động đúng?

## Ghi nhớ

**Bảng tổng hợp lỗi giúp tìm nhóm đáng điều tra; Logs panel/Explore giữ đường đến từng log line gốc.** LogQL `count_over_time` đếm **log entries** trong một cửa sổ, không tự đếm requests hoặc incidents. Chọn group-by có cardinality thấp như service/error code; giữ request ID và trace ID ở lớp raw detail thay vì biến chúng thành dimension summary.

Một link từ summary row nên truyền đúng **service, environment, error code và time range** tới dashboard detail. Nó thường mở **tập log lines thuộc nhóm**, không phải một log duy nhất. Để đến một bản ghi cụ thể, cần raw row với timestamp và khóa phù hợp. Sau transformations, hãy xác minh field names và row values; sau interpolation, hãy kiểm tra URL thật.

Quy trình đáng tin là **parse/filter → aggregate tại Loki → Table → row data link → raw Logs panel → Explore/context → trace khi có**. Giữ quyền truy cập, retention, redaction và tenant scope xuyên suốt. Người trực phải có thể nhìn thấy **con số nào được tổng hợp, từ log nào, trong khoảng nào và có thể mở lại bằng chứng gốc**.

## Tài liệu tham khảo

- [Grafana Docs — Logs visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/logs/): Logs panel, hiển thị log lines và thao tác điều tra.
- [Grafana Docs — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): data link variables, field/row values và URL.
- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Labels to fields, Organize fields, Group by, Reduce và thứ tự transformations.
- [Grafana Loki Docs — LogQL](https://grafana.com/docs/loki/latest/query/): stream selectors, parsers, line filters và pipeline stages.
- [Grafana Loki Docs — Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/): count_over_time, rate và range aggregations.
- [Grafana Loki Docs — Labels and cardinality](https://grafana.com/docs/loki/latest/get-started/labels/cardinality/): cardinality, lựa chọn labels và hiệu năng.
- [Grafana Docs — Explore logs](https://grafana.com/docs/grafana/latest/explore/logs-integration/): điều tra logs trong Explore và tích hợp.
- [Grafana Docs — Loki derived fields](https://grafana.com/docs/grafana/latest/datasources/loki/configure/): derived fields và liên kết trace từ log fields.

### 12.3. Từ summary tới metric context

Có thể tạo dashboard B có panel Prometheus theo cùng service/error/time range, để xem:
- Request rate.
- Error rate/ratio với denominator hợp lệ.
- Latency histogram/quantile được tính đúng.
- Pod/instance health.

Metric panel là **bằng chứng tương quan**, không tự chứng minh mỗi log line tương ứng một request hay một trace.
