# So sánh phạm vi sử dụng InfluxDB với cơ sở dữ liệu quan hệ, kho phân tích và hệ thống giám sát

> **Chương:** Tổng quan InfluxDB  
> **Phạm vi:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB — tổ chức, ghi và truy vấn chuỗi thời gian cho metrics, cảm biến và sự kiện; chọn đúng công cụ cùng phiên bản InfluxDB, ngôn ngữ truy vấn, phương án thu thập, lưu giữ, cảnh báo và vận hành.

## 1. Câu hỏi kiến trúc: dữ liệu này dùng để làm gì?

InfluxDB là một cơ sở dữ liệu chuỗi thời gian (*time-series database*, TSDB). Đơn vị thông tin điển hình là một phép đo có **thời điểm**, **giá trị** và **ngữ cảnh**: nhiệt độ của cảm biến, độ trễ của API, tải CPU của máy chủ, lưu lượng mạng, trạng thái thiết bị. Câu hỏi thường gặp là: “Trong 15 phút vừa qua, nhiệt độ trung bình của từng nhà máy là bao nhiêu?”, “p95 latency theo dịch vụ thay đổi thế nào sau khi triển khai?”, “Có thiết bị nào ngừng gửi dữ liệu?”.

Lựa chọn công nghệ nên xuất phát từ **hành vi truy vấn và yêu cầu bảo toàn dữ liệu**, không chỉ từ việc mọi bảng đều có cột thời gian:

- **Cơ sở dữ liệu quan hệ (OLTP)** như PostgreSQL, MySQL: hệ thống ghi nhận nghiệp vụ, giao dịch, ràng buộc khóa và tính nhất quán.
- **Kho phân tích (OLAP/data warehouse)** như BigQuery, Snowflake, ClickHouse: phân tích tập dữ liệu lớn qua nhiều chiều, nhiều nguồn và giai đoạn dài; thích hợp cho BI và báo cáo liên phòng ban.
- **Hệ thống giám sát/observability** như Prometheus cùng Alertmanager, hoặc nền tảng giám sát tích hợp: phát hiện sự cố, diễn giải tín hiệu sức khỏe dịch vụ, định tuyến và xử lý cảnh báo. Grafana chủ yếu đảm nhận trình bày/truy vấn qua data source, không mặc nhiên là kho lưu metrics.
- **InfluxDB**: ghi liên tục các điểm theo thời gian, lọc bằng thời gian/nhãn và tính toán tổng hợp theo cửa sổ; có thể là nguồn dữ liệu cho dashboard và cảnh báo, nhưng không tự động thay toàn bộ hệ thống giám sát.

**Nguyên tắc:** một hệ thống có thể cần đồng thời PostgreSQL cho sự thật nghiệp vụ, InfluxDB cho lịch sử telemetry, kho phân tích cho BI và Prometheus/Alertmanager cho giám sát vận hành. Các công cụ bổ sung nhau khi trách nhiệm được phân ranh giới rõ.

## 2. Hiểu mô hình dữ liệu InfluxDB trước khi so sánh

Một dòng **line protocol** minh họa dữ liệu cảm biến:

```text
device_metrics,site=hn_plant,sensor_id=s07 temperature_c=29.7,humidity_pct=61.2 1735689600000000000
```

| Thành phần | Trong ví dụ | Vai trò |
|---|---|---|
| Measurement (InfluxDB 1.x/2.x), hoặc table (InfluxDB 3) | `device_metrics` | Nhóm các phép đo cùng cấu trúc/ý nghĩa |
| Tag | `site=hn_plant`, `sensor_id=s07` | Chiều phân loại để lọc, nhóm và xác định nguồn |
| Field | `temperature_c=29.7`, `humidity_pct=61.2` | Giá trị phép đo dùng cho tính toán |
| Timestamp | `1735689600000000000` | Thời điểm sự kiện, ở đây là nanosecond Unix, tương ứng 2025-01-01 00:00:00 UTC |

Một point có thể mang nhiều field; số field/point khác với số dòng mà một pipeline truyền vào. Khi bỏ timestamp, server thường lấy thời điểm nhận/ghi, vì vậy dữ liệu gửi trễ sẽ mất chính xác về thời điểm đo nếu không truyền thời gian gốc.

**Lưu ý phiên bản:** trong InfluxDB 1.x/2.x dùng engine TSM/TSI, tag là thành phần được lập chỉ mục cho truy vấn theo series, còn field chủ yếu chứa giá trị. Tag có giá trị gần như duy nhất ở mỗi sự kiện (ví dụ `request_id`) có thể làm tăng cardinality và chi phí index/memory. InfluxDB 3 chuyển sang kiến trúc cột dựa trên Arrow/Parquet, có đặc tính chỉ mục và hiệu năng khác; không nên áp dụng nguyên xi mọi quy tắc tối ưu TSM vào 3.x. Tương tự, không được coi InfluxDB 3 chỉ là InfluxDB 2 với cú pháp SQL mới.

Trong cơ sở dữ liệu quan hệ, cấu trúc tương tự có thể nằm ở bảng `sensor_readings(sensor_id, observed_at, temperature_c, humidity_pct)` kèm bảng `devices` và `sites`. Điều làm hai giải pháp khác nhau không phải “có cột timestamp hay không”, mà là ưu tiên: InfluxDB phục vụ dòng phép đo theo thời gian; RDBMS ưu tiên mô hình quan hệ và giao dịch nghiệp vụ.

## 3. Bảng so sánh phạm vi và giới hạn

| Tiêu chí | InfluxDB (TSDB) | RDBMS (OLTP) | Kho phân tích (OLAP) | Stack giám sát |
|---|---|---|---|---|
| Câu hỏi trung tâm | “Giá trị thay đổi theo thời gian thế nào?” | “Trạng thái nghiệp vụ hiện tại và giao dịch có hợp lệ không?” | “Xu hướng và tác động kinh doanh giữa nhiều nguồn là gì?” | “Dịch vụ có khỏe không, ai phải xử lý sự cố?” |
| Đầu vào thường gặp | Metrics, IoT, telemetry, time-stamped events đã chuẩn hóa | Đơn hàng, tài khoản, tồn kho, hợp đồng | CDC, sự kiện, bảng fact/dimension, batch/stream | Metrics, logs, traces, service metadata |
| Dạng truy vấn mạnh | Lọc thời gian + tag, nhóm theo khoảng thời gian, aggregate, downsample | Tra cứu theo khóa, JOIN, cập nhật hàng, transaction | Scan/aggregate quy mô lớn, JOIN nhiều bảng, BI/ad hoc | PromQL/rule theo dịch vụ, SLO, cảnh báo, dashboard, tương quan tín hiệu |
| Ghi và cập nhật | Dòng điểm nối tiếp; xử lý trễ/ghi lại tùy engine | INSERT/UPDATE/DELETE với ràng buộc giao dịch | Append hoặc load theo lô, merge/biến đổi theo engine | Thu thập theo scrape/push/agent tùy sản phẩm |
| Toàn vẹn quan hệ, ACID nhiều bảng | Không phải chức năng cốt lõi để thay sổ cái | Thường là lựa chọn chính | Tùy engine, không thay OLTP thông thường | Không phải mục tiêu |
| Lịch sử dài | Mạnh cho chuỗi thời gian, nhưng giới hạn query/retention khác nhau theo 1.x, 2.x, 3.x và gói sản phẩm | Có thể làm, cần thiết kế index/partition/chi phí | Rất phù hợp cho phân tích lịch sử lớn | Tùy sản phẩm, retention và kho lưu dài hạn |
| Cảnh báo | Cần phối hợp engine/rule/dashboard; khả năng tích hợp tùy bản | Có thể tạo logic, không phải nền tảng alert chuyên dụng | Thường hỗ trợ báo cáo hoặc phát hiện theo batch | Thế mạnh: alert rule, routing, on-call, suppression |
| Rủi ro sử dụng sai | Cardinality, quản lý retention, hiểu nhầm khác biệt phiên bản | Bảng telemetry khổng lồ làm nặng giao dịch và index | Chi phí/độ trễ khó phù hợp truy vấn mỗi vài giây | Dùng chỉ số tổng hợp thay dữ liệu sự kiện chi tiết, giới hạn truy vấn tùy sản phẩm |

Bảng mô tả **định hướng lựa chọn**, không phải tuyên bố tuyệt đối. PostgreSQL có partition và extension thời gian; ClickHouse xử lý telemetry rất tốt; Prometheus cũng có TSDB riêng; InfluxDB 3 có SQL và JOIN. Quyết định phải dựa trên kích thước dữ liệu thực tế, kiểu truy vấn, SLA, chi phí và năng lực vận hành.

## 4. So với cơ sở dữ liệu quan hệ: khi nào InfluxDB phù hợp hơn?

### 4.1. OLTP giữ “sự thật nghiệp vụ”

Ví dụ quản lý 10.000 cảm biến của nhiều nhà máy. Những thông tin sau cần quan hệ và ràng buộc:

- Mã cảm biến thuộc nhà máy nào, đơn vị sở hữu nào, đã hiệu chuẩn chưa.
- Lịch sử thay thiết bị, quyền truy cập và hợp đồng.
- Một lệnh thanh toán, thay thế linh kiện hay điều chuyển tài sản phải xảy ra nguyên tử.

Bảng quan hệ có thể lưu `devices(device_id PRIMARY KEY, site_id, model, commissioned_at)` và `maintenance_orders(order_id, device_id, status, ...)`; khóa ngoại và transaction giúp chống trạng thái nửa vời. Dùng TSDB làm hệ thống nguồn cho số dư tài khoản hay tồn kho là đặt sai kỳ vọng về giao dịch, khóa duy nhất và kiểm toán.

Ngược lại, mỗi thiết bị phát một hoặc nhiều giá trị **10 giây một lần**; ứng dụng cần hiển thị đồ thị liên tục và tính trung bình/đỉnh theo khoảng. Đó là mẫu truy vấn rất phù hợp để đánh giá InfluxDB.

Ví dụ dung lượng logic: 10.000 cảm biến × (86.400 giây / 10 giây) = **86,4 triệu point/ngày**; 30 ngày khoảng **2,592 tỷ point**, giả định mỗi cảm biến gửi một point mỗi kỳ, không mất/gửi lại, và nhiều field có thể gộp trong một point. **Point không bằng byte**: cần benchmark nén, số tag, cardinality, thứ tự ghi, độ trễ truy vấn và tài nguyên trên phiên bản đang chạy.

### 4.2. Không bỏ qua lựa chọn “chỉ PostgreSQL”

Nếu ứng dụng có vài nghìn bản ghi mỗi ngày, chỉ truy vấn theo `device_id` và thời gian, PostgreSQL với composite index `(device_id, observed_at DESC)` hoặc partition theo ngày có thể đã đủ, giảm một hệ thống phải vận hành. Cần đối chiếu kế hoạch truy vấn và tốc độ tăng trưởng thay vì mặc định “cứ có timestamp là InfluxDB”.

InfluxDB nổi bật hơn khi cần ingest liên tục, truy vấn time-window thường xuyên, retention/downsampling định kỳ, nhiều thiết bị/host và các dashboard tương tác. RDBMS vẫn lưu trạng thái chuẩn của thiết bị; khi đổi tên nhà máy, không cần viết lại toàn bộ điểm lịch sử nếu ID được quản lý ổn định và tầng ứng dụng ghép metadata khi cần.

### 4.3. Không đồng nhất tính năng JOIN của các thế hệ

- **InfluxDB 1.x:** InfluxQL giỏi phép tổng hợp theo series nhưng không có SQL JOIN bảng như PostgreSQL.
- **InfluxDB 2.x:** Flux có các phép JOIN, tuy nhiên mô hình/query planner và chi phí khác SQL quan hệ. Không nên chuyển nguyên văn JOIN trong PostgreSQL sang Flux.
- **InfluxDB 3.x:** SQL trên Apache DataFusion hỗ trợ nhiều biểu thức, JOIN, window function; vẫn cần đo hiệu năng và xem sản phẩm cụ thể có phù hợp cho workflow OLTP/BI hay không.

**Quy tắc:** Để tra cứu công nợ/đơn hàng đã được xác nhận, chọn RDBMS. Để thấy điện năng từng máy theo mỗi phút, chọn TSDB hoặc giải pháp thời gian tương đương. Để hiển thị “dòng điện của thiết bị thuộc hợp đồng nào”, giữ khóa `device_id` ổn định và ghép dữ liệu tại tầng đọc, dịch vụ phân tích hoặc pipeline phù hợp.

## 5. So với kho phân tích: hai loại truy vấn thời gian khác nhau

Cả warehouse lẫn TSDB đều có thể làm thống kê theo ngày, tuần hoặc tháng. Phân biệt chúng bằng **mức độ liên kết dữ liệu** và **độ trễ mong muốn**.

**Bài toán thiên về InfluxDB:**

- Mỗi 5 giây nhận nhiệt độ, áp suất, rung động của dây chuyền; vẽ biểu đồ 15 phút gần nhất.
- Tìm thiết bị bị mất tín hiệu, tốc độ tăng áp suất bất thường trong một cửa sổ.
- So sánh p95 latency trước/sau một lần phát hành trong vài giờ (cần bảo đảm cách tính percentile phù hợp với dữ liệu được ghi).
- Giữ dữ liệu thô 7–30 ngày, lưu trung bình/đỉnh theo phút hoặc giờ lâu hơn để điều tra.

**Bài toán thiên về kho phân tích:**

- Kết hợp dữ liệu bán hàng, khách hàng, chiến dịch, tồn kho, khu vực, nhân sự và telemetry để tính ROI.
- Phân tích cohort, funnel, attribution, các báo cáo tài chính đã khóa sổ.
- JOIN fact hàng tỷ dòng với nhiều dimension, kiểm soát lineage, backfill và biến đổi dữ liệu có phiên bản.
- Truy vấn theo năm với nhiều phép nhóm, phục vụ BI tự do cho nhiều nhóm người dùng.

InfluxDB 3 sử dụng nền tảng lưu trữ/query kiểu cột và hỗ trợ SQL, nên có thể đáp ứng một số workload phân tích mà trước đây ta thường đưa sang warehouse. Tuy nhiên SQL **không đồng nghĩa** có sẵn toàn bộ hệ sinh thái ETL/ELT, quản trị dữ liệu, mô hình đa nguồn, SLA của warehouse. Đặc biệt, **InfluxDB 3 Core có giới hạn số file Parquet đọc trong một query; với cấu hình mặc định, khoảng thời gian truy vấn có thể chỉ tương đương ~72 giờ**, dù dữ liệu được giữ lâu hơn. Có thể điều chỉnh cấu hình nhưng đổi lại là CPU/RAM và nguy cơ lỗi bộ nhớ; cần kiểm tra phiên bản/gói khi yêu cầu truy vấn lịch sử dài. InfluxDB 3 Enterprise và các sản phẩm Cloud có khả năng/giới hạn khác, không được suy ra từ Core.

### 5.1. Mẫu kiến trúc dữ liệu phối hợp

```mermaid
flowchart LR
    S[Cảm biến và ứng dụng] --> T[Telegraf / collector]
    T --> I[(InfluxDB: telemetry)]
    I --> V[Dashboard và truy vấn thời gian]
    I --> R[Rule engine / cảnh báo]
    A[Ứng dụng nghiệp vụ] --> P[(RDBMS: giao dịch và thiết bị)]
    A --> E[Event bus / CDC / ETL]
    I --> E
    P --> E
    E --> W[(Warehouse: phân tích đa nguồn)]
    W --> B[BI và báo cáo dài hạn]
```

Sơ đồ là một **mẫu**, không bắt buộc dùng đủ thành phần. Chỉ đồng bộ metadata và dữ liệu tổng hợp cần cho bài toán; phải xác định nơi nào là *source of truth*, cách đối chiếu số liệu và cơ chế retry/dedup. Tránh biến “đẩy thêm một bản sao sang warehouse” thành nhiều nguồn sự thật không thống nhất.

### 5.2. Phép thử theo câu hỏi truy vấn

- “Nhiệt độ trung bình của site A mỗi 5 phút trong một giờ?” → InfluxDB.
- “Tỷ lệ lỗi theo phiên bản release trong hai giờ qua?” → InfluxDB hoặc stack giám sát, tùy dữ liệu sẵn có và yêu cầu cảnh báo.
- “Khách hàng nào mua hàng vì chiến dịch X, khi hệ thống trải qua đợt nghẽn Y?” → Warehouse, kết hợp bảng nghiệp vụ và tín hiệu tổng hợp từ InfluxDB.
- “Đơn hàng 123 có được thanh toán đúng một lần?” → RDBMS/ledger và logic giao dịch.

## 6. So với hệ thống giám sát: InfluxDB lưu và phân tích metrics, monitoring tổ chức phản ứng

Cụm “hệ thống giám sát” không phải một loại database thống nhất. Cần tách ít nhất bốn lớp:

1. **Instrumentation/collection:** ứng dụng, exporter, agent hoặc OpenTelemetry tạo ra metric/log/trace.
2. **Storage/query:** TSDB, log store, trace backend lưu tín hiệu. InfluxDB và Prometheus TSDB đều có thể nằm ở lớp này.
3. **Visualization/correlation:** dashboard, biểu đồ và đường dẫn điều tra; Grafana là ví dụ phổ biến.
4. **Alerting/incident response:** đánh giá rule, gom nhóm, chống báo động lặp, routing on-call, escalation, silence, runbook.

Một hệ thống có InfluxDB và dashboard đẹp **chưa bảo đảm giám sát vận hành tốt**. Nếu thiếu rule cho dịch vụ ngừng phát dữ liệu, thiếu route trực ca, không có đánh giá false positive hoặc runbook, sự cố vẫn có thể bị bỏ sót.

### 6.1. InfluxDB + Telegraf và Prometheus + Alertmanager

| Khía cạnh | InfluxDB + Telegraf + dashboard/rule | Prometheus + Alertmanager |
|---|---|---|
| Thu thập thông thường | Telegraf đọc nhiều input (CPU, SNMP, MQTT, HTTP, v.v.) và ghi vào InfluxDB; ứng dụng có thể gửi line protocol | Prometheus thường **pull/scrape** metrics từ endpoint/exporter; có service discovery |
| Truy vấn | InfluxQL 1.x; Flux 2.x; SQL/InfluxQL 3.x | PromQL với rate, histogram/quantile, vector matching |
| Phạm vi mạnh | Sensor/IoT, industrial telemetry, custom metrics, dashboard thời gian | Theo dõi dịch vụ/Kubernetes, cảnh báo theo metric, service labels, hệ sinh thái exporter/rule |
| Cảnh báo | Tùy phiên bản và thành phần bổ sung: rule trong ứng dụng/Grafana/động cơ xử lý tích hợp | Prometheus rule evaluation + Alertmanager cho grouping/routing/silence |
| Log và trace | Cần lưu trữ/công cụ tương ứng nếu muốn điều tra đầy đủ | Cũng thường kết hợp hệ thống log/trace riêng; Prometheus không tự thay trace backend |
| Lưu trữ dài hạn | Retention/downsample tùy version và triển khai | Thường cần cấu hình retention hoặc remote storage/giải pháp dài hạn |

Đừng diễn giải thành “InfluxDB không cảnh báo được”: các thế hệ InfluxDB có những cơ chế hoặc tích hợp khác nhau (chẳng hạn Kapacitor trong hệ sinh thái 1.x, checks/notification rules ở một số triển khai 2.x, rule engine ngoài hoặc năng lực sản phẩm 3.x). Cần kiểm tra bản cụ thể và thiết kế đường đi của alert. Ngược lại, Prometheus không phải hệ thống quản lý giao dịch nghiệp vụ.

### 6.2. Thiết kế một cảnh báo có ý nghĩa

Ví dụ: nhiệt độ máy > 85°C trong **5 phút**, có dữ liệu mới trong **2 phút**, và chỉ cảnh báo nếu máy đang ở trạng thái `running` trong bảng quản lý thiết bị. Một rule chỉ kiểm tra “giá trị cuối > 85” có thể báo nhầm khi cảm biến bị kẹt hoặc dữ liệu gửi trễ.

Thiết kế nên trả lời: khoảng đánh giá nào; dữ liệu trễ bao lâu; nếu không có sample thì trạng thái là gì; ai nhận thông báo; khi nào tự giải cảnh báo; ngưỡng và thời gian chống dao động; cách liên kết tới biểu đồ và runbook. Logic xác định trạng thái nghiệp vụ có thể ở dịch vụ ngoài InfluxDB.

Đối với giám sát API, độ trễ p95 dựa trên histogram/summary phải tuân theo ngữ nghĩa metric. **Trung bình các giá trị p95 của từng host không tạo thành p95 toàn cụm**. Nếu cần percentile tổng, phải giữ phân phối/histogram hoặc kỹ thuật tập hợp phù hợp; không tính p95 từ các giá trị p95 đã gộp.

## 7. Chọn đúng phiên bản InfluxDB và ngôn ngữ truy vấn

Có các họ sản phẩm cùng tên nhưng khả năng khác biệt đáng kể. Bảng sau mô tả các tuyến sử dụng điển hình; xác nhận phiên bản chính xác trước khi áp dụng lệnh hoặc kế hoạch di chuyển.

| Nội dung | InfluxDB 1.x (OSS) | InfluxDB 2.x (OSS/Cloud TSM) | InfluxDB 3 Core/Enterprise |
|---|---|---|---|
| Đơn vị tổ chức | Database + retention policy (RP) | Organization + bucket (bucket gồm retention) | Database chứa table; retention period theo khả năng sản phẩm |
| Query gốc/tiêu biểu | **InfluxQL** | **Flux**; InfluxQL qua lớp tương thích/DBRP mapping khi được cấu hình | **SQL và InfluxQL**; **không hỗ trợ Flux** |
| Engine/storage | TSM; index theo series (TSI hoặc cơ chế phù hợp bản) | TSM/TSI trên dòng 2.x TSM | Arrow/DataFusion, Parquet/object-store-oriented architecture |
| Đường ghi điển hình | API v1, Telegraf `outputs.influxdb` | API `/api/v2/write`, Telegraf `outputs.influxdb_v2` | API `/api/v3/write_lp`, Telegraf `outputs.influxdb_v3` (Telegraf ≥ 1.38); cũng có API v1/v2 compatibility |
| Downsampling/retention | RP + continuous query (CQ) hoặc pipeline phù hợp | Bucket retention + task/Flux và công cụ tương ứng | Cơ chế retention/downsampling tùy Core/Enterprise/Cloud; không chuyển trực tiếp CQ/Flux |
| Lưu ý khi migration | InfluxQL không phải SQL quan hệ | Flux query không chạy trực tiếp trên 3.x | Hạn mức query và retention của Core khác Enterprise; xem lại schema, scripts, auth, alert |

**Chi tiết quan trọng ở InfluxDB 3 Core:** thời hạn giữ dữ liệu được chọn khi **tạo database** và hiện không đổi trực tiếp được trong Core; nếu cần chính sách khác phải tạo database mới và di chuyển dữ liệu. InfluxDB 3 Enterprise cho phép quản trị retention linh hoạt hơn. Đừng hiểu nhầm `0d` là “vô hạn” trên 3 Core: dùng `none` theo tài liệu tương ứng khi cần không hết hạn. Đối chiếu cả giới hạn query file/time window đã nói ở mục 5.

Nội dung các mục 8.1–8.3 dùng **cùng một mô hình cảm biến** nhưng các câu lệnh dành cho **ba phiên bản khác nhau**. Không chạy Flux lên InfluxDB 3, không dùng CLI `influxdb3` để quản lý instance InfluxDB 2.

## 8. Ví dụ kỹ thuật theo đúng phiên bản

Giả định tập dữ liệu `device_metrics` có tag `site`, `sensor_id` và field `temperature_c`. Trong sản xuất, cần đồng bộ thời gian thiết bị, kiểm tra kiểu dữ liệu và quyền truy cập trước khi ghi.

### 8.1. InfluxDB 1.x: InfluxQL tổng hợp theo cửa sổ 5 phút

Với database `factory`, measurement `device_metrics` đã chứa các point mới:

```sql
-- InfluxQL dành cho InfluxDB 1.x (không phải SQL PostgreSQL).
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "device_metrics"
WHERE "site" = 'hn_plant' AND time >= now() - 1h
GROUP BY time(5m), "sensor_id" fill(none)
```

Kết quả là trung bình từng cảm biến cho các bucket 5 phút. Nếu muốn trung bình toàn site, bỏ `"sensor_id"` trong `GROUP BY`; cách gộp theo point có thể làm cảm biến gửi dày được “nặng ký” hơn cảm biến gửi thưa. Đối với dữ liệu thô lưu ngắn, 1.x có thể dùng RP và continuous query để đổ aggregate sang RP lưu dài. Đây là chức năng của dòng 1.x, không phải cấu hình dùng chung cho 3.x.

### 8.2. InfluxDB 2.x: Telegraf và Flux

Ví dụ `telegraf.conf` tối thiểu cho host Linux, giả định đã tạo organization `example-org` và bucket `ops_metrics`, token có quyền ghi. Cấu hình này tạo metric CPU với field như `usage_idle`, **khác field `temperature_c` của cảm biến** ở ví dụ 8.1:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "example-org"
  bucket = "ops_metrics"
```

Thiết lập biến môi trường `INFLUX_TOKEN` trong môi trường chạy agent và khởi động `telegraf --config /path/to/telegraf.conf`. Không đưa token vào Git. Trên môi trường thật, dùng TLS và quyền ghi tối thiểu. **Đoạn cấu hình trên là cho InfluxDB 2.x**, không nên chỉ thay URL thành cổng 8181 rồi mặc nhiên coi là cấu hình v3 native.

Truy vấn **Flux trên InfluxDB 2.x** cho trung bình CPU idle của tổng CPU host trong mỗi 5 phút:

```flux
from(bucket: "ops_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.cpu == "cpu-total"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "cpu_idle_5m")
```

`from` chọn bucket, `range` bắt buộc giới hạn thời gian, `filter` chọn measurement/field/tag, `aggregateWindow` tạo các cửa sổ. Query sẽ cho ra nhiều series nếu Telegraf thu thập từ nhiều host; dùng nhóm hoặc lọc tag host tùy mục tiêu. Đây **không phải PromQL**, và không chạy trên InfluxDB 3.

Nếu muốn ví dụ của cảm biến trong cùng 2.x, ghi `device_metrics` vào bucket `iot_raw` rồi lọc field `temperature_c`. Các point dòng 8.1 không tự xuất hiện ở bucket 2.x nếu chưa có pipeline nạp dữ liệu.

### 8.3. InfluxDB 3 Core: Telegraf v3 native và SQL

InfluxDB 3 Core dùng port mặc định 8181 trong ví dụ cài đặt phổ biến. Sau khi tạo database `factory`, agent **Telegraf 1.38 trở lên** có thể dùng plugin v3:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "factory"
```

Đây là ví dụ riêng cho **v3 native** với `outputs.influxdb_v3` và API `/api/v3/write_lp`. Phiên bản Telegraf cũ hơn có thể dùng plugin `influxdb_v2` qua endpoint tương thích của InfluxDB 3 Core, nhưng khi đó `organization = ""` và `bucket` là tên database; phải tuân theo hướng dẫn compatibility API chứ không chép nguyên cấu hình 2.x. Với InfluxDB 3, measurement trong line protocol được biểu diễn là table.

Sau khi ingest các point cảm biến `device_metrics` vào database `factory`, truy vấn **SQL InfluxDB 3**:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM device_metrics
WHERE site = 'hn_plant'
  AND time >= NOW() - INTERVAL '1 hour'
GROUP BY window_start, site
ORDER BY window_start, site;
```

Đây là SQL trên DataFusion, không phải cú pháp InfluxQL `GROUP BY time(5m)`. Query tính trung bình mẫu của cả site theo từng 5 phút. Với dữ liệu gửi không đều, nếu cần “trung bình của trung bình từng sensor”, hãy tính hai tầng có cân nhắc trọng số thay vì dùng AVG trực tiếp.

Chạy bằng CLI InfluxDB 3 (bản Core với quyền truy cập hợp lệ; query nên đặt trong nháy phù hợp shell đang sử dụng):

```text
influxdb3 query --database factory --language sql "SELECT time, site, sensor_id, temperature_c FROM device_metrics WHERE time >= NOW() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 20"
```

**Giới hạn có chủ đích:** CLI trên minh họa câu query và database; server, token, cấu hình port và quyền truy cập phải được thiết lập theo môi trường. Ở 3 Core, đừng coi khả năng lưu dữ liệu 12 tháng là bảo đảm một query scan 12 tháng sẽ chạy được trên cấu hình mặc định; phải đo và xem giới hạn file query.

## 9. Quyết định retention, downsampling và chi phí

### 9.1. Khởi đầu từ cách sử dụng lịch sử

Thí dụ một hệ thống điều hòa nhà máy muốn:

- **Dữ liệu thô mỗi 10 giây** phục vụ truy lỗi: 14 ngày.
- **Min/max/avg mỗi 5 phút**, có số lượng mẫu: 180 ngày.
- **Tổng hợp theo ngày**, so sánh mùa vụ: 3 năm trong warehouse hoặc kho chuyên dụng.

Hãy đặt retention tương ứng, tính dung lượng và quy trình downsampling **riêng cho mỗi họ sản phẩm**. Nếu chỉ ghi dữ liệu 10 giây trong 3 năm mà mỗi dashboard đều quét hàng tỷ điểm, chi phí tăng không cần thiết. Nếu chỉ giữ trung bình mà không giữ giá trị lớn nhất, một đỉnh nhiệt nguy hiểm có thể bị che lấp. Tùy use case có thể cần `min`, `max`, `count`, độ lệch chuẩn, phân vị hoặc histogram, và luôn giữ định nghĩa phép gộp.

### 9.2. Những con số phải đo trong thử nghiệm

| Đại lượng | Cách đánh giá |
|---|---|
| Ingestion rate | Point/s, field/point, byte/s, burst/steady, retry/dedup |
| Cardinality | Số tổ hợp tag có ý nghĩa; xác định chiều nào tăng theo từng request/event |
| Dữ liệu trễ | Phân phối `event_time - arrival_time`; độ dài cửa sổ cần sửa kết quả |
| Đọc | p50/p95 latency dashboard theo cửa sổ 1h, 24h, 30d; số series sau filter |
| Lưu trữ | Tổng byte raw, index, WAL, cache, compaction/Parquet, backup |
| Tính sẵn sàng | Recovery, mất kết nối collector, retention, lỗi disk/memory, mô hình HA |
| Chi phí | Hạ tầng/tài nguyên, vận hành, mạng ra, lưu trữ dài hạn, số user query |

Trong TSM 1.x/2.x, các tag như `request_id`, `session_id`, `user_id` có vô số giá trị khác nhau dễ làm index phình to; nên đưa thuộc tính cực kỳ biến động vào field hoặc hệ thống sự kiện/log phù hợp khi không cần lọc theo tag. Trên InfluxDB 3, mô hình bảng cột xử lý cardinality khác nhưng vẫn có chi phí: tránh đưa mọi JSON property thành tag/table riêng và phải đo dữ liệu thật. Quyết định tag/field cần dựa trên mục tiêu lọc, phân nhóm, loại dữ liệu và khả năng của bản đang dùng.

### 9.3. Giá trị thời gian và điều chỉnh dòng dữ liệu

Timestamp là **thời điểm quan sát**, không phải mặc định thời điểm ingest. Dùng UTC và đồng bộ NTP. Khai báo đơn vị/precision rõ: timestamp Unix theo giây gửi vào endpoint mặc định nanosecond sẽ bị diễn giải sai. Phân biệt `°C` và `°F` hoặc `ms` với `s` qua tên field hoặc schema contract. Với cảm biến mất mạng rồi gửi bù, xác định quy tắc event-time, idempotency và cửa sổ cập nhật aggregate. Không dựa vào giả định mọi phiên bản đều xử lý duplicate/overwrite giống nhau.

## 10. Những bài toán chọn kiến trúc thực tế

### Trường hợp A — Nhà máy thông minh

**Đầu vào:** hàng nghìn cảm biến MQTT/SNMP/HTTP, giá trị mỗi vài giây, cần biểu đồ tức thời và cảnh báo ngưỡng.  
**Kiến trúc đề xuất:** collector/Telegraf → InfluxDB → dashboard/rule engine; PostgreSQL giữ danh mục máy, owner, lịch bảo trì; warehouse nhận dữ liệu đã tổng hợp nếu cần báo cáo năng lượng theo năm.  
**Vì sao:** truy vấn chính xoay quanh chuỗi thời gian và thiết bị. **Điểm cần thử:** tag sensor/site, dữ liệu gửi bù, retention, ngưỡng cảnh báo, latency 1h/24h.

### Trường hợp B — Nền tảng thanh toán

**Đầu vào:** ledger, giao dịch, sự kiện thất bại, metrics HTTP.  
**Kiến trúc đề xuất:** PostgreSQL/ledger giữ giao dịch và số dư có tính nhất quán; InfluxDB hoặc Prometheus thu độ trễ, tốc độ lỗi, saturation; warehouse tổng hợp lịch sử doanh thu và funnel.  
**Vì sao:** không dùng InfluxDB để quyết định một lệnh chuyển tiền đã commit hay chưa. **Điểm cần thử:** chính sách dữ liệu nhạy cảm, alert theo tỷ lệ lỗi/SLO, tương quan event với request qua hệ thống log/trace thích hợp.

### Trường hợp C — Kubernetes microservices

**Đầu vào:** metrics exporter, uptime, error rate, latency, saturation và yêu cầu routing trực ca.  
**Kiến trúc thường ưu tiên:** Prometheus + Alertmanager + Grafana (có thể kết hợp remote storage). InfluxDB có thể là nguồn bổ sung cho custom telemetry, cảm biến hoặc phân tích đặc thù.  
**Vì sao:** dịch vụ cần service discovery, label semantics, PromQL, rule evaluation và quy trình incident sẵn có. Không bắt buộc chạy hai TSDB nếu một stack đáp ứng SLA và mức giữ dữ liệu.

### Trường hợp D — Phân tích tăng trưởng sản phẩm

**Đầu vào:** clickstream, đơn hàng, chiến dịch, cohort, retention người dùng.  
**Kiến trúc thường ưu tiên:** warehouse/lakehouse + mô hình fact/dimension; RDBMS giữ nghiệp vụ; TSDB chỉ bổ sung nếu cần metrics thời gian thực.  
**Vì sao:** truy vấn cốt lõi là JOIN đa nguồn, phân tích theo người dùng và lịch sử dài; event id có cardinality cao và yêu cầu backfill/lineage. InfluxDB không mặc nhiên là lựa chọn tốt hơn warehouse chỉ vì sự kiện có timestamp.

## 11. Quy trình ra quyết định có thể lặp lại

1. **Viết 5–10 câu query thực tế.** Ghi khoảng thời gian, khóa lọc, số series, số bảng cần JOIN và SLA trả kết quả. Nếu chưa có query tiêu biểu, chưa nên chốt công nghệ.
2. **Đánh dấu yêu cầu bắt buộc:** transaction/foreign key; giám sát có on-call; BI đa nguồn; hay time-series ingest/query. Chọn *source of truth* cho từng loại dữ liệu.
3. **Chọn đường dữ liệu và sản phẩm cụ thể:** InfluxDB 1.x/2.x/3 Core/3 Enterprise/Cloud, PostgreSQL, warehouse, Prometheus, Grafana… Tính năng phụ thuộc đúng phiên bản và gói.
4. **Dựng proof of concept với dữ liệu thật hoặc đại diện:** đo 1× và burst 5× ingest, p95 latency dashboard, cardinality tăng, query lịch sử, retry khi mất mạng và chi phí retention.
5. **Đánh giá vận hành:** backup/restore, HA, auth/TLS, capacity, alert gap, chuyển đổi schema, cách di chuyển nếu công nghệ không còn phù hợp.
6. **Chỉ bổ sung thành phần khi giải quyết một yêu cầu rõ ràng:** ví dụ cần ACID thì giữ RDBMS; cần tổng hợp lịch sử qua CRM và giao dịch thì thêm warehouse; cần cảnh báo trực ca thì dựng monitoring workflow đúng nghĩa.

### Câu hỏi tự kiểm tra

1. **Có cột `created_at` thì nên chuyển toàn bộ dữ liệu sang InfluxDB?** Không. Hãy xem tính chất ghi/truy vấn, yêu cầu transaction và quan hệ.
2. **Có SQL ở InfluxDB 3 thì thay được warehouse?** Chưa đủ cơ sở. So sánh JOIN thực tế, thời gian lịch sử cần quét, số file/giới hạn Core, BI/data governance và chi phí.
3. **Có InfluxDB và Grafana thì đã có monitoring đầy đủ?** Chưa. Cần rule, xử lý mất dữ liệu, routing, escalation, lịch trực và runbook.
4. **Có thể dùng query Flux của 2.x trên 3 Core?** Không. 3 Core hỗ trợ SQL/InfluxQL, còn Flux không được hỗ trợ.
5. **Cảm biến phát 1 điểm/10 giây trong 30 ngày đã đủ để chọn kích thước server?** Chưa. Phải tính số cảm biến, field, cardinality, compression, burst, retention, query concurrency và HA.
6. **Giữ dữ liệu lâu đồng nghĩa query lịch sử dài không giới hạn?** Không. Kiểm tra khả năng engine, giới hạn cấu hình và gói InfluxDB; riêng 3 Core có giới hạn file/query cần lưu tâm.

## 12. Tài liệu chính thức tham khảo

Các hướng dẫn dưới đây áp dụng cho **họ phiên bản ghi ở URL**, nên đối chiếu lại khi triển khai bản phát hành khác:

- InfluxDB 1.x — [Downsample and retain data: retention policy và continuous query](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/).
- InfluxDB 1.x — [Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- InfluxDB 2.x — [Cấu hình Telegraf `outputs.influxdb_v2`](https://docs.influxdata.com/influxdb/v2/write-data/no-code/use-telegraf/manual-config/).
- InfluxDB 2.x — [Truy vấn Flux với from/range/filter](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/).
- InfluxDB 3 Core — [SQL và InfluxQL; Flux không được hỗ trợ](https://docs.influxdata.com/influxdb3/core/get-started/query/).
- InfluxDB 3 Core — [Query SQL và aggregate theo khoảng](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
- InfluxDB 3 Core — [Telegraf output v3 và chế độ tương thích](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).
- InfluxDB 3 Core — [Data retention và khác biệt với 1.x/2.x](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- InfluxDB 3 Core — [Cấu hình giới hạn số file/query](https://docs.influxdata.com/influxdb3/core/reference/config-options/).

**Kết luận học thuật:** InfluxDB phù hợp khi **chuỗi thời gian là mô hình truy vấn chính** và cần thu thập, lưu giữ, tổng hợp các phép đo liên tục. Cơ sở dữ liệu quan hệ giữ sự thật nghiệp vụ có giao dịch; warehouse phục vụ phân tích đa nguồn; hệ thống giám sát quản lý tín hiệu và phản ứng sự cố. Quyết định đúng bao gồm **họ phiên bản InfluxDB, ngôn ngữ truy vấn, topology thu thập, retention, cảnh báo và khả năng vận hành** chứ không chỉ chọn một tên sản phẩm.
