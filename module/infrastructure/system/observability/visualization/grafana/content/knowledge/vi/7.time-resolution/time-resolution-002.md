# Phân biệt múi giờ trình duyệt, dashboard và dữ liệu nguồn

## 1. Mục tiêu bài học

Trong chương **Thời gian và độ phân giải** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, mọi biểu đồ metrics, logs và traces đều gắn với trục thời gian. Một sự kiện có thể hiện là **10:15** trên máy kỹ sư ở Việt Nam nhưng là **03:15 UTC** trong log hoặc trên máy đồng nghiệp. Nếu nhầm múi giờ, người điều tra có thể tìm log ở sai khoảng thời gian, hiểu nhầm thứ tự sự kiện hoặc kết luận rằng dữ liệu từ Prometheus, Loki và Tempo không khớp nhau.

Sau bài học, người học có thể:

1. Phân biệt **múi giờ của trình duyệt/người xem**, **múi giờ của dashboard Grafana**, và **múi giờ/quy tắc timestamp của dữ liệu nguồn**.
2. Giải thích vì sao cùng một thời điểm có thể hiển thị nhiều giờ địa phương nhưng vẫn là cùng một sự kiện.
3. Đọc được timestamp có ký hiệu `Z`, độ lệch `+07:00` và Unix epoch; tránh suy đoán múi giờ khi timestamp không có offset.
4. Chọn chế độ **Browser time**, **UTC** hoặc múi giờ IANA cố định theo nhu cầu làm việc nhóm; hiểu tác động tới khoảng thời gian `Last 1 hour` và `Today`.
5. Dò lỗi lệch 7 giờ, sai giờ mùa hè (DST), lệch đồng hồ, nhầm mili-giây/giây và phép nhóm theo ngày khi truy vấn Prometheus, Loki, Tempo hoặc SQL.
6. Lập quy trình kiểm tra thời gian từ dữ liệu nguồn qua Explore, dashboard panel và liên kết metrics–logs–traces.

**Nguyên tắc cốt lõi:** Một thời điểm thật (*instant*) không đổi khi người xem đổi múi giờ. **Cách ghi giờ trên trục thời gian** có thể đổi. Ngược lại, nếu hệ thống thu thập đã **gán sai múi giờ cho timestamp**, đổi hiển thị trong Grafana không sửa được thời điểm sai đã được lưu ở nguồn.

## 2. Ba lớp thời gian cần tách riêng

| Lớp | Ai quyết định? | Thực tế điều khiển | Có sửa timestamp ở backend không? |
|---|---|---|---|
| **Múi giờ trình duyệt** (*browser timezone*) | Hệ điều hành/cấu hình vùng giờ của thiết bị chạy trình duyệt | Giờ địa phương mà chế độ **Browser time** dùng để hiển thị | **Không** |
| **Múi giờ dashboard** (*dashboard timezone*) | Thiết lập của dashboard; có thể kế thừa cấu hình mặc định của người dùng/instance tùy phiên bản | Nhãn trục X, lựa chọn khoảng thời gian theo lịch và cách diễn giải một số mốc thời gian nhập vào | **Không** |
| **Timestamp và múi giờ dữ liệu nguồn** (*source event time*) | Ứng dụng, agent, collector, backend và kiểu dữ liệu lưu trữ | **Thời điểm thực** mà backend ghi nhận và trả về để Grafana đặt mẫu trên trục thời gian | Có thể sai từ **trước khi** dữ liệu tới Grafana; muốn sửa phải xử lý tại nguồn/pipeline hoặc chuyển đổi đúng ngữ nghĩa |

### 2.1. Đường đi của một sự kiện

~~~mermaid
flowchart LR
    A[Ứng dụng phát sinh sự kiện<br/>event time] --> B[Agent / collector<br/>parse timestamp, gắn offset]
    B --> C[(Prometheus / Loki / Tempo<br/>hoặc backend tương thích)]
    C -->|Thời điểm theo timestamp| D[Grafana query<br/>Explore / panel]
    E[Múi giờ dashboard] --> F[Hiển thị giờ trên biểu đồ]
    G[Múi giờ trình duyệt] -->|Khi chọn Browser time| E
    D --> F
~~~

Grafana chủ yếu truyền **khoảng truy vấn** và nhận kết quả mang timestamp. Múi giờ hiển thị giúp người xem đọc giờ cho thuận tiện; nó không tự chuyển một log được ingest sai timestamp thành một log đúng.

**Ví dụ:** Ứng dụng `checkout` ghi một lỗi vào thời điểm `2026-12-08T03:15:00Z`. Đây là **03:15 theo UTC**. Một dashboard hiển thị theo múi giờ `Asia/Ho_Chi_Minh` sẽ ghi **10:15 ngày 08/12/2026**. Nếu dashboard đặt UTC thì ghi **03:15 ngày 08/12/2026**. Hai nhãn đều chỉ **một instant**.

## 3. Nền tảng: UTC, offset, IANA và Unix epoch

### 3.1. Đọc timestamp ISO 8601/RFC 3339

| Biểu diễn | Ý nghĩa | Thời điểm theo UTC |
|---|---|---|
| `2026-12-08T03:15:00Z` | Ký tự `Z` nghĩa là UTC (offset `+00:00`) | 03:15 UTC |
| `2026-12-08T10:15:00+07:00` | 10:15 ở vùng đang đi trước UTC 7 giờ | 03:15 UTC |
| `2026-12-07T22:15:00-05:00` | 22:15 ở vùng chậm hơn UTC 5 giờ | 03:15 UTC ngày 08/12 |
| `2026-12-08 10:15:00` | **Không có offset hoặc timezone** | **Không thể biết chắc** nếu thiếu quy ước của hệ thống phát sinh |

Ba dòng đầu có thể chỉ **cùng một sự kiện**. Dòng cuối là **giờ trên đồng hồ** (*wall-clock time*) và cần biết ứng dụng muốn hiểu đó là UTC, giờ Việt Nam hay giờ của máy chủ khác.

Lưu ý:

- **UTC** là chuẩn thời gian chung; trong nhiều backend timestamp được trao đổi dưới dạng Unix epoch hoặc chuỗi có offset.
- **UTC+07:00** là độ lệch tại một thời điểm; **Asia/Ho_Chi_Minh** là tên vùng giờ theo cơ sở dữ liệu IANA. Dùng tên vùng giờ giúp hệ thống áp dụng quy tắc lịch sử và thay đổi chính sách nếu có.
- **America/New_York** có lúc là UTC−05:00, có lúc là UTC−04:00 vì giờ mùa hè. Không thay cả một timezone có DST bằng một offset cứng.
- Định dạng ngày `08/12/2026` cũng có thể bị hiểu nhầm theo locale; với dữ liệu trao đổi giữa hệ thống, ưu tiên ISO 8601 có offset rõ ràng.

### 3.2. Unix epoch là thời điểm, không gắn với múi giờ

**Unix timestamp** là số giây (có thể có phần thập phân) tính từ `1970-01-01T00:00:00Z`. Cùng một instant có cùng Unix timestamp bất kể người dùng sống ở Việt Nam, Hoa Kỳ hay châu Âu.

Các API/công cụ thường dùng **đơn vị khác nhau**:

| Nơi sử dụng | Đơn vị timestamp thường gặp | Cần cảnh giác |
|---|---|---|
| Prometheus/PromQL và các HTTP API của Prometheus | **Giây** kể từ Unix epoch (có thể có phần thập phân) | Không tự xem một giá trị giây là mili-giây |
| Biến thời gian `$__from`, `$__to` trong Grafana | **Mili-giây** kể từ Unix epoch ở dạng số mặc định | Chia 1000 khi API đích yêu cầu giây; ưu tiên formatter được hỗ trợ |
| Loki log entry API | Timestamp độ chính xác **nano-giây** trong nhiều payload/API | Không suy ra đúng đơn vị chỉ từ số chữ số mà không xem hợp đồng API |
| OpenTelemetry span/Tempo | Timestamp độ chính xác **nano-giây** hoặc định dạng thời gian theo API | Chú ý cách collector/SDK chuyển đổi |
| Cơ sở dữ liệu SQL | Phụ thuộc kiểu cột: `timestamp`, `timestamptz`, số epoch, chuỗi | Kiểm tra ngữ nghĩa múi giờ của **cột**, không chỉ format |

Nếu nhầm giây với mili-giây, dữ liệu có thể xuất hiện ở năm 1970 hoặc xa tương lai. Đây là **lỗi đơn vị timestamp**, không phải lỗi dashboard timezone.

## 4. Múi giờ trình duyệt: Browser time

Khi dashboard dùng **Browser time**, Grafana dựa trên timezone của môi trường trình duyệt để hiển thị các mốc thời gian. Với máy được cấu hình `Asia/Ho_Chi_Minh`, dữ liệu lúc 03:15 UTC thường hiện thành 10:15. Đồng nghiệp ở London hay New York có thể thấy nhãn khác.

### 4.1. Xác nhận timezone của trình duyệt

Trong DevTools → Console của trình duyệt, chạy:

~~~javascript
Intl.DateTimeFormat().resolvedOptions().timeZone
// Ví dụ trên máy dùng múi giờ Việt Nam: "Asia/Ho_Chi_Minh"

const eventTime = new Date("2026-12-08T03:15:00Z");
eventTime.toISOString(); // "2026-12-08T03:15:00.000Z"
eventTime.toString();    // Hiển thị theo timezone của môi trường chạy JS
~~~

Kết quả `toString()` phụ thuộc máy đang chạy, nên không thể mặc định mọi học viên đều nhìn thấy `10:15`. `toISOString()` luôn xuất thời điểm UTC khi input hợp lệ.

### 4.2. Khi nào nên dùng Browser time?

Phù hợp với **dashboard cá nhân**, quá trình trực vận hành theo giờ địa phương, hoặc đội ngũ mà mỗi người muốn xem dữ liệu theo múi giờ của mình. Lợi ích là dễ đối chiếu sự kiện với lịch làm việc cá nhân; nhược điểm là ảnh chụp dashboard từ hai người ở hai vùng có thể hiển thị nhãn giờ khác nhau.

**Bài toán chuyển giao ca trực:** một kỹ sư ở Việt Nam ghi “sự cố lúc 10:15” trong khi đồng nghiệp xem theo UTC thấy 03:15. Nếu không ghi cả **ngày, timezone và khoảng thời gian**, việc tìm log có thể bị lệch. Trong báo cáo sự cố chia sẻ, ưu tiên thời điểm UTC/ISO 8601 hoặc ghi rõ offset.

## 5. Múi giờ dashboard: Browser, UTC và vùng giờ cố định

Grafana hỗ trợ đặt timezone cho dashboard; vị trí menu và các lựa chọn có thể thay đổi theo phiên bản. Thông thường có lựa chọn **Browser time**, **UTC** hoặc một vùng IANA như `Asia/Ho_Chi_Minh`, cùng cơ chế **Default** để kế thừa cài đặt thích hợp khi phiên bản hỗ trợ.

### 5.1. Đổi timezone của dashboard qua giao diện

1. Mở dashboard cần chỉnh sửa bằng tài khoản có quyền sửa.
2. Mở **Dashboard settings** (biểu tượng bánh răng hoặc menu cài đặt).
3. Tìm **Time options → Time zone** hoặc mục tương đương.
4. Chọn **Browser time**, **UTC** hoặc vùng giờ IANA được hỗ trợ.
5. **Save dashboard** để người xem khác sử dụng cấu hình đã lưu.
6. Mở lại dashboard, quan sát nhãn trục thời gian ở panel, khung time range và giá trị của một event timestamp đã biết.

Nếu dashboard đặt timezone cụ thể, cấu hình này có thể được dùng thay cho lựa chọn mặc định hoặc timezone trình duyệt. **Đừng nhầm “Default” với “Browser time”**: chế độ default có thể kế thừa cài đặt người dùng, tổ chức hoặc instance tùy phiên bản/cấu hình. Khi cần tính nhất quán cho runbook, hãy chọn UTC hoặc tên IANA **tường minh** và xác minh trên môi trường đang dùng.

### 5.2. So sánh các chế độ

| Cấu hình | Người xem ở Việt Nam | Người xem ở New York tháng 12 | Phù hợp với |
|---|---|---|---|
| **Browser time** | Cùng instant có thể ghi 10:15 | Cùng instant ghi 22:15 **ngày trước** | Dashboard cá nhân, trực vận hành theo địa phương |
| **UTC** | 03:15 | 03:15 | Báo cáo sự cố, phối hợp đa vùng, đối soát timestamps |
| **Asia/Ho_Chi_Minh** | 10:15 | 10:15 | Nghiệp vụ cần “ngày làm việc” theo Việt Nam |

Ví dụ lấy instant `2026-12-08T03:15:00Z`; dòng New York có **22:15 ngày 07/12/2026** vì khi đó vùng giờ là UTC−05:00.

**Khuyến nghị cho nhóm observability:** chọn **UTC** cho dashboard và mốc thời gian trong runbook chung khi cần phân tích chéo Prometheus/Loki/Tempo; chọn vùng giờ nghiệp vụ tường minh khi KPI, kỳ báo cáo và ca làm việc được định nghĩa theo lịch địa phương. Không có một lựa chọn tối ưu cho mọi dashboard.

### 5.3. Cấu hình trong dashboard JSON

Một dashboard có thể lưu một số thiết lập thời gian dưới dạng JSON như:

~~~json
{
  "title": "Checkout - Incident Review",
  "timezone": "utc",
  "time": {
    "from": "now-6h",
    "to": "now"
  }
}
~~~

Đây là **đoạn minh họa**, chưa phải một dashboard JSON hoàn chỉnh. Giá trị timezone và cấu trúc trường phụ thuộc định dạng/phiên bản API hoặc tài nguyên được công cụ provisioning hỗ trợ. Khi quản lý dashboard dưới dạng mã, cần kiểm tra JSON xuất từ **chính phiên bản Grafana đang chạy** và giữ thiết lập thời gian nhất quán giữa các môi trường.

## 6. Múi giờ và timestamp của dữ liệu nguồn

Phần quan trọng nhất khi điều tra lệch giờ là xác nhận **backend đang lưu thời điểm nào**.

### 6.1. Prometheus: mẫu metrics gắn với thời điểm scrape

Prometheus lưu các mẫu thời gian dưới dạng timestamp gắn với instant; truy vấn PromQL được đánh giá tại thời điểm/tập thời điểm mà API nhận. Với metrics thông thường, Prometheus gắn timestamp khi scrape; một số exporter/định dạng có thể cung cấp timestamp mẫu riêng nếu được chấp nhận.

Ví dụ trong Explore, chọn data source Prometheus:

~~~promql
up{job="prometheus"}
~~~

`up = 1` nghĩa lần scrape target gần nhất thành công; `up = 0` nghĩa scrape thất bại. Trục thời gian thay đổi từ UTC sang Browser time không làm giá trị `up` hay timestamp mẫu ở Prometheus tự tăng thêm 7 giờ.

Để xem thời điểm đánh giá PromQL theo epoch **giây**:

~~~promql
time()
~~~

Để xem timestamp của mẫu mới nhất được chọn:

~~~promql
timestamp(up{job="prometheus"})
~~~

Đây là các biểu thức hỗ trợ kiểm tra ngữ nghĩa thời gian; `timestamp(...)` trả về **giá trị số giây** của mẫu, không phải nhãn trục đã đổi timezone. Nếu `up` không tồn tại, cần kiểm tra target, nhãn và time range trước khi suy ra lỗi múi giờ.

### 6.2. Loki: chú ý thời điểm phát sinh và thời điểm nhận log

Một dòng log có thể có:

~~~text
2026-12-08T03:15:00Z ERROR checkout payment timeout trace_id=abc123
~~~

Nếu agent/collector phân tích đúng timestamp có `Z` và gửi tới Loki, Grafana có thể hiển thị **10:15** theo `Asia/Ho_Chi_Minh` nhưng instant được bảo toàn.

Ngược lại, log nguồn như:

~~~text
2026-12-08 10:15:00 ERROR checkout payment timeout
~~~

**Không đủ thông tin để xác định timezone**. Nếu ứng dụng thực ra ghi giờ Việt Nam nhưng pipeline parser gán nhầm **UTC**, Loki sẽ lưu log tại **10:15 UTC** thay vì **03:15 UTC**. Người xem ở Việt Nam lúc này có thể thấy **17:15**, trễ 7 giờ so với sự kiện thật. **Đổi Grafana sang UTC không sửa lỗi này**: phải cấu hình parser/collector hiểu đúng timezone nguồn, rồi xử lý dữ liệu sai đã ingest theo khả năng và chính sách hệ thống.

Ngoài ra, tùy pipeline, logs có thể bị gắn **ingestion time** thay vì **event time**, khiến thời điểm hiển thị là lúc nhận log, không phải lúc ứng dụng phát sinh. Khi so log với trace, hãy xem cả cấu hình timestamp parser, thời gian nhận, hàng đợi và độ trễ ingest.

Ví dụ LogQL minh họa:

~~~logql
{service_name="checkout"} |= "timeout"
~~~

Truy vấn chỉ có kết quả khi Loki đã nhận logs mang nhãn `service_name="checkout"` và nội dung tương ứng. `No data` có thể do nhãn sai, thiếu ingest hoặc khung thời gian chưa chứa event, không nhất thiết vì timezone.

### 6.3. Tempo/OpenTelemetry: span timestamps và đồng hồ hệ thống

Trace gồm các span có **start time** và **end time** xác định thời điểm thực và khoảng thực thi của thao tác. OpenTelemetry/Tempo dùng timestamp có độ chính xác cao và thường trao đổi dưới dạng epoch nano-giây hoặc định dạng phù hợp API. Trình xem trace có thể hiển thị giờ theo timezone dashboard/giao diện.

Nếu hai dịch vụ dùng đồng hồ hệ thống **lệch nhau**, có thể thấy thứ tự span bất hợp lý hoặc duration lạ dù Grafana được đặt UTC. Khắc phục bằng đồng bộ đồng hồ (ví dụ NTP) và kiểm tra instrumentation, SDK, collector; đổi timezone hiển thị không sửa được clock skew.

Khi liên kết Loki → Tempo bằng trace ID, cần **cùng trace context**, đúng nguồn Tempo và quyền truy cập. Cùng một instant có thể mang các biểu diễn giờ khác nhau, nhưng các liên kết đúng phải dựa trên timestamp và ID chuẩn hóa, không dựa vào việc người xem thấy cùng chuỗi giờ trên màn hình.

### 6.4. Nguồn SQL: phân biệt cột có và không có timezone

Grafana cũng có thể truy vấn PostgreSQL, MySQL hoặc backend SQL tương thích. Vấn đề thường gặp không nằm ở Grafana mà ở **kiểu dữ liệu cột** và timezone phiên kết nối.

Trong PostgreSQL:

- `timestamp with time zone`, thường viết `timestamptz`, biểu diễn một instant. PostgreSQL chuẩn hóa để lưu/so sánh và có thể hiển thị theo timezone của session; **không lưu riêng tên timezone gốc** trong giá trị.
- `timestamp without time zone` chỉ chứa ngày/giờ trên đồng hồ, **không mang thông tin timezone**; cần biết quy ước hệ thống trước khi diễn giải thành instant.

Ví dụ khi cột `observed_at` có kiểu `timestamptz`:

~~~sql
SELECT
  observed_at AS "time",
  latency_ms AS "value"
FROM request_samples
WHERE $__timeFilter(observed_at)
ORDER BY observed_at;
~~~

Đây là ví dụ cho **Grafana PostgreSQL query editor**, không phải SQL độc lập chạy nguyên văn ngoài Grafana vì `$__timeFilter` là macro của plugin. Nó chỉ đúng nếu bảng và cột minh họa thực sự tồn tại.

Nếu cột `local_time` kiểu `timestamp without time zone` **được quy định luôn ghi giờ Việt Nam**, một phép chuyển đổi có ý nghĩa trong PostgreSQL là:

~~~sql
SELECT
  (local_time AT TIME ZONE 'Asia/Ho_Chi_Minh') AS "time",
  latency_ms AS "value"
FROM request_samples
WHERE (local_time AT TIME ZONE 'Asia/Ho_Chi_Minh')
      >= $__timeFrom()
  AND (local_time AT TIME ZONE 'Asia/Ho_Chi_Minh')
      < $__timeTo()
ORDER BY "time";
~~~

Với PostgreSQL, `AT TIME ZONE` ở biểu thức trên **diễn giải** giá trị local_time theo `Asia/Ho_Chi_Minh` để thu được instant. Nó không đơn giản “cộng 7 giờ” vào dữ liệu. Cú pháp macro phụ thuộc plugin/phiên bản; kiểm tra **Generated SQL/Query inspector** khi triển khai. Với bảng lớn, chuyển đổi mỗi hàng có thể ảnh hưởng hiệu suất lọc; thiết kế lưu instant trong cột `timestamptz` từ lúc ingest thường đơn giản và dễ lập chỉ mục hơn.

**Không chuyển mọi cột SQL thêm 7 giờ một cách máy móc.** Nếu backend đã lưu đúng UTC hoặc `timestamptz`, cộng thêm offset có thể gây **chuyển đổi hai lần** và tạo sai lệch mới.

## 7. Time range: cùng một giờ trước nhưng khác “hôm nay”

Múi giờ không chỉ ảnh hưởng nhãn hiển thị. Với **khoảng thời gian theo lịch** (ngày, tuần, tháng hoặc mốc nhập không có offset), timezone có thể ảnh hưởng cả **biên UTC** của khoảng truy vấn.

### 7.1. Relative range: Last 1 hour

Giả sử “bây giờ” là `2026-12-08T03:15:00Z`. Một khoảng **Last 1 hour** về mặt thời điểm thực là:

~~~text
Từ: 2026-12-08T02:15:00Z
Đến: 2026-12-08T03:15:00Z
~~~

Theo `Asia/Ho_Chi_Minh`, hai nhãn tương ứng là **09:15 → 10:15**; theo UTC là **02:15 → 03:15**. **Số giây trong khoảng vẫn là 3.600** và các mẫu trong khoảng là như nhau, nếu truy vấn chạy tại cùng một thời điểm và không có cấu hình đặc biệt khác.

### 7.2. Calendar range: Today

Đối với **ngày 08/12/2026**:

| Ngày được hiểu theo múi giờ | Khoảng UTC tương ứng (biên kết thúc không bao gồm) |
|---|---|
| **UTC**, 00:00–24:00 ngày 08/12 | `2026-12-08T00:00:00Z` → `2026-12-09T00:00:00Z` |
| **Asia/Ho_Chi_Minh**, 00:00–24:00 ngày 08/12 | `2026-12-07T17:00:00Z` → `2026-12-08T17:00:00Z` |

Hai khoảng **không giống nhau**, dù cả hai được gọi là “ngày 08/12”. Đây là lý do số lượng lỗi 5xx, lưu lượng request, log count hoặc báo cáo KPI “theo ngày” có thể khác khi người xem dùng múi giờ khác.

Trong Grafana, các lựa chọn thời gian dạng `Today`, `now/d`, nhập giờ tuyệt đối hay phép nhóm theo ngày có thể phụ thuộc timezone dashboard và cách plugin/backend xử lý. **Kiểm tra khoảng bắt đầu/kết thúc thực tế trong Query inspector** thay vì suy đoán bằng tên preset.

### 7.3. DST: ngày không luôn dài 24 giờ

Một số vùng giờ có **Daylight Saving Time (DST)**. Ví dụ `America/New_York` vào năm 2026:

- Ngày **08/03/2026** bắt đầu theo UTC−05:00 và kết thúc theo UTC−04:00; ngày lịch địa phương có **23 giờ** vì đồng hồ nhảy từ khoảng 02:00 lên 03:00.
- Ngày **01/11/2026** chuyển từ UTC−04:00 về UTC−05:00; ngày lịch địa phương có **25 giờ**, khoảng 01:00 xuất hiện hai lần với hai offset khác nhau.

Với việc tính tổng metrics/logs theo ngày, “một ngày lịch địa phương” không nhất thiết bằng `24h`. Khi biểu đồ hiện hai nhãn `01:30` trong ngày đổi DST, cần xem **offset hoặc timestamp UTC** để phân biệt hai instant. Việt Nam hiện không áp dụng DST theo lịch thông thường, nhưng người xem ở các vùng khác vẫn có thể gặp.

### 7.4. Phân biệt timezone và độ phân giải

**Timezone** trả lời “hiển thị và xác định ngày theo vùng nào?”. **Độ phân giải truy vấn** trả lời “lấy bao nhiêu điểm theo thời gian?”, với các thông số như **step**, **min interval**, `$__interval` hoặc khoảng bucket.

Đổi timezone từ UTC sang Việt Nam **không tự làm số mẫu trong Prometheus dày hơn** và không thay chu kỳ scrape 15 giây. Ngược lại, đổi bucket từ 1 phút sang 1 giờ có thể làm biến mất các spike ngắn nhưng không phải do lệch timezone.

Đối với **group theo ngày/tuần/tháng**, timezone có thể làm đổi vị trí biên bucket theo lịch, còn bước theo **thời lượng cố định** có thể không bám vào 00:00 địa phương. Luôn xác định rõ báo cáo dùng “24 giờ liên tục” hay “ngày theo lịch của vùng”.

## 8. Thực hành: ba góc nhìn về cùng một sự kiện

### 8.1. Chuẩn bị

Cần một Grafana có **ít nhất một data source trả kết quả chứa timestamp**, ví dụ Prometheus, Loki, Tempo hoặc TestData. Có quyền tạo dashboard lab hoặc chỉnh dashboard thử, không sửa dashboard production. Thời điểm kiểm thử chuẩn là:

~~~text
UTC instant:       2026-12-08T03:15:00Z
Asia/Ho_Chi_Minh:  2026-12-08 10:15:00 +07:00
America/New_York: 2026-12-07 22:15:00 -05:00
~~~

Các giá trị này được chọn làm **mốc minh họa**, không khẳng định backend thật của người học có event chính xác tại thời điểm đó.

### 8.2. Thao tác A — So sánh UTC với Browser time

1. Tạo dashboard thử `Timezone Lab` hoặc sử dụng dashboard lab đang có một Time series panel.
2. Đặt time range đủ rộng chứa dữ liệu đang tồn tại, chẳng hạn **Last 6 hours** nếu backend có mẫu mới.
3. Vào **Dashboard settings → Time zone**, chọn **UTC**, lưu và ghi lại nhãn của một điểm dữ liệu có timestamp xác định.
4. Đổi sang **Browser time**, lưu và xem cùng điểm đó. Nếu trình duyệt đang ở `Asia/Ho_Chi_Minh`, nhãn giờ sẽ lệch **+7 giờ** so với UTC.
5. Kiểm tra **giá trị mẫu**, thứ tự điểm và thời điểm thực: chúng phải giữ nguyên nếu không thay đổi vùng truy vấn, step hoặc dữ liệu.

**Kết quả mong đợi:** chỉ khác **cách trình bày giờ** cho cùng instant. Nếu điểm biến mất sau khi chuyển timezone, kiểm tra xem dashboard đang dùng time range dạng calendar/absolute khiến biên khoảng bị đổi.

### 8.3. Thao tác B — Kiểm tra biên ngày

1. Đặt dashboard sang **UTC**, chọn một khoảng tuyệt đối tương ứng ngày 08/12/2026, từ 00:00 đến 24:00 UTC. Ghi nhận biên UTC ở Query inspector nếu có.
2. Đổi dashboard sang **Asia/Ho_Chi_Minh**, chọn đúng **ngày lịch 08/12/2026** (00:00 đến 24:00 theo vùng giờ ấy). Ghi nhận biên UTC mới.
3. So sánh với bảng ở mục 7.2. Hai khoảng khác nhau 7 giờ tại các biên; số log/request theo ngày có thể khác.

Không dùng time range quá xa retention thực tế rồi kết luận “No data vì timezone”. Nếu backend không còn dữ liệu cho ngày ví dụ, có thể chỉ thao tác trên **time picker/Query inspector** để xác minh biên truy vấn, hoặc dùng dữ liệu có sẵn với ngày tương đương.

### 8.4. Thao tác C — Đối chiếu metric, log, trace

Giả sử dashboard báo tăng HTTP 5xx ở service `checkout`:

1. Từ panel Prometheus, ghi nhận **instant UTC của đỉnh lỗi** hoặc khoảng thời gian có lỗi, không chỉ chụp nhãn “10:15”.
2. Mở **Explore → Loki**, chọn đúng thời gian xung quanh instant đó và chạy LogQL theo nhãn thực tế, ví dụ:

   ~~~logql
   {service_name="checkout"} |= "ERROR"
   ~~~

3. Nếu log có `trace_id` và data link/correlation đã cấu hình, mở trace trên **Tempo**, so start/end time của span với log và mốc metric.
4. Nếu log lệch đúng +7 giờ, kiểm tra **timestamp được collector ingest**. Nếu trace có duration hoặc thứ tự span bất hợp lý, kiểm tra **đồng hồ của các service**.
5. Chuyển timezone dashboard qua UTC để dễ chia sẻ mốc trong báo cáo; việc đổi này **không thể thay thế** bước kiểm tra timestamp nguồn.

Prometheus, Loki và Tempo trong ví dụ phải được kết nối và có dữ liệu thật; không thể yêu cầu LogQL/TraceQL trả kết quả trong một lab chỉ có Prometheus.

## 9. Công cụ kiểm tra khi nghi có lệch giờ

### 9.1. Trình duyệt và dashboard

Trên máy người học, kiểm tra:

~~~javascript
Intl.DateTimeFormat().resolvedOptions().timeZone
new Date("2026-12-08T03:15:00Z").toISOString()
new Date("2026-12-08T03:15:00Z").toString()
~~~

Trên Grafana, xem timezone đang chọn trong dashboard, time range và mốc giờ của cùng sample. Nếu chỉ một người thấy lệch giờ, so cấu hình browser/OS và dashboard của họ với đồng nghiệp.

### 9.2. Query inspector / API

Trong panel, mở **Inspect → Query** hoặc **Query inspector** tùy phiên bản. Kiểm tra những trường mà plugin cung cấp:

- **Start / end** của request dưới dạng epoch hoặc timestamp ISO.
- **Step / interval** của Prometheus hoặc bước lấy dữ liệu; tránh nhầm thiếu điểm vì step lớn với lệch timezone.
- **Query expression** và loại data source thực sự đang được gọi.
- **Raw response** và timestamp có offset, nếu chức năng inspect cho phép.

Lưu ý một số phần API có thể sử dụng **giây**, một số biến Grafana sử dụng **mili-giây**. Xác định đơn vị trước khi chuyển đổi, nhất là khi copy thời gian sang công cụ khác.

### 9.3. Bảng phân loại nguồn lỗi

| Biểu hiện | Khả năng cao | Cách xác nhận và sửa |
|---|---|---|
| Hai kỹ sư thấy 03:15 và 10:15 nhưng dữ liệu giống nhau | Khác timezone hiển thị | Đặt dashboard về UTC hoặc ghi mốc kèm offset |
| Mọi log trễ chính xác 7 giờ so với trace dù UTC đã cố định | Parser gán nhầm UTC cho giờ địa phương | So log gốc, cấu hình agent, timestamp ingest; sửa pipeline và xử lý dữ liệu sai theo chính sách |
| Biểu đồ theo “Today” khác người xem khác vùng | **Biên ngày** theo timezone khác nhau | So UTC start/end, chốt timezone nghiệp vụ |
| Một số giờ bị lặp hoặc thiếu khi phân tích cuối tuần đầu/tháng 3 hoặc 11 ở Mỹ | DST | Dùng vùng IANA, kiểm tra offset của từng instant |
| Sample hiện năm 1970 hoặc tương lai | Nhầm giây/mili-giây/nano-giây | So tài liệu API và số lượng đơn vị; chuyển đúng |
| Span có end time trước start time, duration âm | Clock skew/SDK instrumentation | Kiểm tra đồng bộ đồng hồ các service, exporter, collector |
| Explore có dữ liệu nhưng panel thiếu điểm | Time range, filter, step, transformation hoặc downsampling | So query và khoảng UTC; kiểm tra step, transformations |
| `No data` khi xem ngày cũ | Ngoài retention hoặc không có ingest | Kiểm tra backend retention và dữ liệu nguồn trước khi sửa timezone |
| SQL dữ liệu lệch giờ cố định hoặc lệch theo DST | Cột `timestamp` không có timezone, session timezone, chuyển đổi hai lần | Xác định kiểu cột, timezone ứng dụng và cách macro/filter được mở rộng |

## 10. Quy ước vận hành để tránh sai lệch

### 10.1. Chuẩn hóa thời gian ngay tại nguồn

- Cấu hình thiết bị và máy chủ đồng bộ đồng hồ bằng cơ chế phù hợp (thường NTP hoặc nguồn thời gian được quản trị).
- Ứng dụng nên phát log/timestamp với **UTC và offset rõ ràng**, ví dụ `2026-12-08T03:15:00.123Z`.
- Nếu bắt buộc nhận giờ địa phương không có offset, **khai báo rõ vùng IANA tại pipeline** trước khi chuyển thành instant.
- Lưu nguồn SQL bằng kiểu hỗ trợ instant rõ ràng (ví dụ PostgreSQL `timestamptz`) khi cần truy vấn xuyên vùng giờ.
- Ghi nhận độ trễ giữa **event time**, **ingest time** và **query time** nếu hệ thống có buffer, queue hoặc sampling.

### 10.2. Quy ước trong Grafana

- Chọn timezone dashboard **có chủ đích**: UTC cho dashboard điều tra sự cố chung, IANA cố định cho ngày nghiệp vụ, Browser time cho góc nhìn cá nhân.
- Ghi timezone trong tiêu đề/ghi chú khi dashboard được dùng cho báo cáo theo ngày hoặc khi chia sẻ ảnh chụp.
- Dùng mốc UTC đầy đủ **ngày + giờ + offset** trong ticket, runbook và liên kết điều tra sự cố.
- Với dashboard SQL, kiểm tra macro và timezone của session/column để tránh cộng offset hai lần.
- Kiểm thử các vùng giờ có DST và khoảng ngày qua nửa đêm khi xây dashboard theo lịch.
- Đặt time range thực tế trước khi dùng **Explore**, **data links**, **correlations**, **variables** và **transformations**; các phép biến đổi chỉ thao tác trên kết quả đã truy vấn, không chữa được event time sai.

### 10.3. Ví dụ ghi nhận sự cố đúng chuẩn

**Thông tin chưa rõ:** “Checkout lỗi 10:15, log không thấy.”

**Thông tin hữu ích hơn:**

~~~text
Service: checkout
Sự kiện: HTTP 5xx tăng
Thời điểm gốc (UTC): 2026-12-08T03:15:00Z
Hiển thị ở VN:        2026-12-08T10:15:00+07:00
Khoảng truy vấn UTC:  2026-12-08T03:10:00Z → 2026-12-08T03:20:00Z
Nguồn cần kiểm tra:   Prometheus metrics, Loki logs, Tempo traces
~~~

Đây là **biên bản minh họa**, không phải sự cố thực. Người nhận ở bất kỳ múi giờ nào đều có thể mở Grafana với khoảng UTC đã định mà không phải suy đoán người viết ở đâu.

## 11. Bài tập tự kiểm tra

### Bài tập A — Đổi nhãn giờ mà không đổi instant

Một trace được ghi đúng tại `2026-12-08T03:15:00Z`. Hãy ghi:

1. Giờ hiển thị theo UTC.
2. Giờ hiển thị theo `Asia/Ho_Chi_Minh`.
3. Giờ hiển thị theo `America/New_York` vào ngày này.
4. Nếu đổi dashboard từ UTC sang Browser time, trace có trở thành một sự kiện khác không?

**Đáp án định hướng:** (1) 03:15 ngày 08/12; (2) 10:15 ngày 08/12; (3) 22:15 ngày 07/12; (4) không, timestamp gốc/instant giữ nguyên.

### Bài tập B — Hai cách hiểu “ngày 08/12”

Đội vận hành tính số lỗi trong **ngày 08/12/2026**:

- Báo cáo A sử dụng UTC.
- Báo cáo B sử dụng `Asia/Ho_Chi_Minh`.

Hãy viết hai cặp mốc **UTC start/end**, giải thích vì sao tổng số lỗi có thể khác và nêu cách ghi chú timezone trên dashboard.

**Đáp án định hướng:** A là `2026-12-08T00:00:00Z` → `2026-12-09T00:00:00Z`; B là `2026-12-07T17:00:00Z` → `2026-12-08T17:00:00Z`. Hai khoảng khác ở các mốc đầu/cuối.

### Bài tập C — Tìm nguyên nhân lệch 7 giờ

Ứng dụng ghi `2026-12-08 10:15:00` không có offset. Agent mặc định coi chuỗi này là UTC. Người vận hành ở Việt Nam thấy log thành 17:15 nhưng trace đúng là 10:15.

**Câu hỏi:** đây là lỗi của browser timezone, dashboard timezone hay nguồn/pipeline? Chỉnh dashboard sang UTC có sửa được dữ liệu đã lưu không?

**Đáp án định hướng:** parser/pipeline đã **hiểu sai múi giờ của event time**; phải sửa cách parse timestamp tại nguồn, sau đó xử lý các bản ghi sai nếu cần/được phép. Chỉnh timezone dashboard chỉ đổi nhãn hiển thị.

### Bài tập D — Nhận diện DST và đơn vị thời gian

1. Vì sao “ngày 08/03/2026 ở New York” chỉ có 23 giờ?
2. Nếu Prometheus API trả Unix epoch theo giây nhưng một đoạn script truyền số ấy tới nơi yêu cầu mili-giây, điều gì có thể xảy ra?
3. Vì sao một biểu đồ `Last 24 hours` không đồng nghĩa một **ngày lịch địa phương** trong ngày có DST?

**Đáp án định hướng:** (1) chuyển giờ mùa hè làm nhảy một giờ; (2) instant bị diễn giải sai đơn vị, có thể rơi về quá khứ xa; (3) 24 giờ là thời lượng cố định còn ngày lịch địa phương có thể dài 23/25 giờ.

### Checklist hoàn thành bài

- [ ] Đọc đúng ISO 8601 với `Z` và offset `+07:00`; nhận biết timestamp thiếu timezone là mơ hồ.
- [ ] Phân biệt được timezone browser, timezone dashboard và event timestamp nguồn.
- [ ] Giải thích vì sao đổi Browser time/UTC không làm backend tự sửa timestamp.
- [ ] Xác định được start/end UTC của một ngày lịch theo Việt Nam và theo UTC.
- [ ] Biết kiểm tra time range, Query inspector, ingestion parser và clock skew khi log/trace không khớp.
- [ ] Biết phân biệt thay đổi timezone với thay đổi step/interval hoặc đơn vị giây/mili-giây.
- [ ] Ghi được mốc điều tra sự cố dưới dạng ISO 8601 có timezone, dùng cho liên kết metrics–logs–traces.

## 12. Tài liệu tham khảo chính thức

- [Grafana — Manage dashboard time range](https://grafana.com/docs/grafana/latest/dashboards/use-dashboards/#set-dashboard-time-range).
- [Grafana — Dashboard settings và time options](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/modify-dashboard-settings/).
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/#query-inspector).
- [Grafana — Global variables, $__from, $__to và $__interval](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/#global-variables).
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [OpenTelemetry — Specification: timestamps](https://opentelemetry.io/docs/specs/otel/common/#timestamp).
- [IANA — Time Zone Database](https://www.iana.org/time-zones).

**Ghi nhớ:** **Browser timezone** quyết định giờ địa phương của người xem khi chọn Browser time; **dashboard timezone** xác định cách dashboard hiển thị và diễn giải các mốc theo lịch; **source timestamp** quyết định instant mà hệ thống quan sát đang ghi nhận. Để phân tích sự cố chính xác, phải kiểm tra cả ba lớp và luôn có thể quy đổi về **mốc UTC không mơ hồ**.
