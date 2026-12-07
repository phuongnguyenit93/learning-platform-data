# Vai trò Chronograf, Kapacitor trong hệ thống TICK sử dụng InfluxDB 1.x

> **Chương:** Dashboard và cảnh báo. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giải thích hai thành phần thường bị nhầm lẫn trong TICK stack: Chronograf là giao diện khám phá dữ liệu, tạo dashboard và quản lý rule; Kapacitor là engine xử lý chuỗi thời gian, chạy TICKscript, phát hiện điều kiện và gửi alert hoặc thực hiện tác vụ ETL. InfluxDB 1.x vẫn là nơi lưu dữ liệu chính; Telegraf thu thập và ghi số đo.

## 1. Mục tiêu và phạm vi

Một hệ thống giám sát cần trả lời ba câu hỏi khác nhau:

- Dữ liệu hiện tại và lịch sử trông như thế nào? Dashboard và Data Explorer giải quyết câu hỏi này.
- Khi nào một điều kiện cần được thông báo? Alert engine đánh giá điều kiện và gửi thông báo.
- Làm sao xử lý dữ liệu liên tục hoặc theo cửa sổ để tạo cảnh báo, biến đổi dữ liệu hay phát hiện bất thường? Đây là phần việc của Kapacitor.

Sau bài này, người học có thể:

1. Giải thích vai trò của Telegraf, InfluxDB, Chronograf và Kapacitor trong TICK.
2. Phân biệt Chronograf với Kapacitor và hiểu mối liên hệ giữa chúng.
3. Kết nối Chronograf với InfluxDB 1.x và Kapacitor.
4. Dùng InfluxQL Data Explorer, dashboard, template variables và dashboard JSON.
5. Phân biệt Kapacitor stream task với batch task.
6. Đọc và viết TICKscript cơ bản để tạo threshold alert và deadman alert.
7. Định nghĩa, bật, tắt, kiểm tra task và theo dõi InfluxDB subscriptions.
8. Vận hành an toàn các cổng dịch vụ, credential và dữ liệu cấu hình của TICK stack.

**Phạm vi phiên bản:** bài tập trung vào InfluxDB 1.x với InfluxQL, Chronograf 1.x và Kapacitor 1.x. Các ví dụ TICKscript và lệnh CLI là của Kapacitor v1. InfluxDB 2.x có thể dùng một số compatibility API trong Chronograf; mô hình bucket/Flux Tasks của 2.x và InfluxDB 3 Explorer/Alerting nằm ngoài phạm vi bài này.

## 2. TICK stack là gì?

TICK là viết tắt của bốn thành phần:

| Thành phần | Vai trò chính | Việc nó chịu trách nhiệm |
| --- | --- | --- |
| **T — Telegraf** | Thu thập | Đọc metrics từ hệ điều hành, ứng dụng, database, thiết bị và dịch vụ; chuẩn hóa rồi gửi line protocol |
| **I — InfluxDB** | Lưu trữ và truy vấn | Lưu time series theo database/retention policy/measurement; cung cấp InfluxQL và HTTP API |
| **C — Chronograf** | Giao diện | Data Explorer, dashboard, Host List, cấu hình connection và giao diện quản lý Kapacitor alert rules |
| **K — Kapacitor** | Xử lý và cảnh báo | Nhận stream hoặc query batch, biến đổi/phân tích dữ liệu bằng TICKscript, phát alert, ETL hoặc hành động tự động |

### 2.1. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    A[Host / application / sensor] --> B[Telegraf]
    B -->|line protocol write| C[(InfluxDB 1.x)]
    C -->|InfluxQL query| D[Chronograf Data Explorer]
    C -->|read data| E[Chronograf dashboards]
    C -->|subscription: stream points| F[Kapacitor stream task]
    F --> G[TICKscript pipeline]
    C -->|periodic query: batch data| H[Kapacitor batch task]
    H --> G
    D --> E
    E --> I[Operator]
    G --> J[Alert / log / HTTP / Slack / PagerDuty]
    G -->|optional ETL output| C
    K[Chronograf Alert Rule Builder] -->|define / manage task| F
    K -->|define / manage task| H
~~~

Điểm quan trọng: Chronograf không phải nơi thực thi điều kiện cảnh báo. Chronograf cung cấp UI để tạo và quản lý rule; Kapacitor thực thi task. Dashboard chỉ đọc và hiển thị dữ liệu từ InfluxDB, không thay thế alert engine.

### 2.2. Luồng đọc và luồng xử lý khác nhau

- Chronograf truy vấn InfluxDB khi người dùng mở Data Explorer hoặc dashboard.
- Kapacitor stream task nhận các điểm ghi mới thông qua InfluxDB subscription.
- Kapacitor batch task định kỳ truy vấn InfluxDB để lấy một khoảng dữ liệu rồi xử lý.
- Kapacitor có thể ghi kết quả đã biến đổi trở lại InfluxDB, nhưng phải tránh ghi vòng lặp vào chính measurement mà task đang đọc.

## 3. Phiên bản và ranh giới công nghệ

| Thành phần | Phiên bản trong bài | Giao thức/ngôn ngữ thường dùng | Cổng mặc định |
| --- | --- | --- | --- |
| InfluxDB OSS/Enterprise | 1.x | HTTP API, InfluxQL, line protocol | TCP 8086 |
| Telegraf | 1.x | Input/output plugins, line protocol | Tùy plugin; agent thường chủ động kết nối ra ngoài |
| Chronograf | 1.x (nhánh 1.11.x trong tài liệu hiện hành) | HTTP UI, InfluxQL query tới InfluxDB | TCP 8888 |
| Kapacitor | 1.x | HTTP API/CLI, TICKscript, InfluxDB subscriptions | TCP 9092 |

Các cổng là mặc định; deployment có thể đổi qua cấu hình hoặc reverse proxy. Kapacitor có thể dùng cổng UDP ngẫu nhiên cho subscription nếu cấu hình subscription protocol là UDP; với ví dụ trong bài, dùng HTTP subscription trên TCP 9092.

Không nhầm các mô hình sau:

- InfluxDB 1.x + Chronograf + Kapacitor: TICK stack cổ điển, InfluxQL và TICKscript.
- InfluxDB 2.x: tổ chức dữ liệu theo organization/bucket, Flux Tasks là cơ chế task tích hợp của 2.x. Chronograf vẫn có thể dùng trong một số trường hợp compatibility nhưng không biến Flux Tasks thành Kapacitor tasks.
- InfluxDB 3.x: dùng Explorer và các cơ chế processing/alerting phù hợp với dòng 3.x; không lấy TICKscript/Kapacitor 1.x làm kiến trúc mặc định cho triển khai mới.

## 4. Chronograf: giao diện khám phá và quan sát

### 4.1. Kết nối InfluxDB 1.x

Chronograf là web application. Sau khi cài và khởi động, mở:

~~~text
http://localhost:8888
~~~

Trong Configuration, thêm InfluxDB source với các thông tin:

- **Connection URL:** hostname/IP của InfluxDB và cổng HTTP, mặc định http://influxdb:8086.
- **Connection Name:** tên dễ nhận biết, ví dụ production-influxdb.
- **Username/Password:** chỉ điền khi InfluxDB bật authentication.
- **Telegraf Database Name:** database Telegraf ghi metrics, mặc định thường là telegraf.
- **Default Retention Policy:** retention policy mặc định, thường là autogen nếu chưa cấu hình khác.

Sau khi thêm source, Chronograf có thể dùng connection đó trong Data Explorer, Host List và dashboard. Một database connection có thể có quyền đọc riêng; không nhất thiết dùng tài khoản quản trị.

### 4.2. Data Explorer và InfluxQL

Data Explorer cho phép:

1. Chọn database và retention policy.
2. Chọn measurement, field và tag.
3. Xây query hoặc nhập InfluxQL trực tiếp.
4. Chọn time range và interval.
5. Xem kết quả dưới dạng biểu đồ hoặc bảng.

Ví dụ truy vấn CPU idle trung bình theo host trong 15 phút:

~~~sql
SELECT mean("usage_idle")
FROM "telegraf"."autogen"."cpu"
WHERE time > now() - 15m
GROUP BY time(30s), "host"
fill(null)
~~~

Đây là InfluxQL của InfluxDB 1.x. GROUP BY time(30s) tạo các bucket thời gian 30 giây; host giữ phân nhóm theo máy; fill(null) biểu diễn khoảng không có điểm bằng null thay vì giả định giá trị 0.

### 4.3. Dashboard dựng từ cells

Một Chronograf dashboard gồm nhiều cell. Mỗi cell có query, loại visualization, cách hiển thị, kích thước và tùy chọn màu. Các bước phổ biến:

1. Mở Dashboards và tạo dashboard mới.
2. Thêm cell bằng query từ Data Explorer.
3. Chọn visualization phù hợp: line, single stat, gauge, table hoặc loại biểu đồ có sẵn trong bản đang cài.
4. Đặt tên, đơn vị và legend để người xem hiểu số đo.
5. Chọn time range và auto-refresh phù hợp.
6. Sắp xếp cell theo luồng điều tra: tình trạng tổng quan, sau đó đi sâu theo service/host/measurement.

Chronograf có dashboard dựng sẵn cho một số Telegraf input plugins. Ví dụ, dashboard host/system phụ thuộc các metrics được thu thập từ plugin hệ thống. Dashboard dựng sẵn giúp bắt đầu nhanh; dashboard tự tạo phù hợp hơn với chỉ số nghiệp vụ.

### 4.4. Template variables

Template variable giúp tái sử dụng dashboard cho nhiều database, measurement, host hoặc môi trường mà không phải sửa từng query. Chronograf hỗ trợ các loại biến như:

- Database, measurement, field key, tag key và tag value.
- CSV và Map do người dùng cung cấp.
- InfluxQL meta query và text.
- Flux query trong các chế độ hỗ trợ Flux.

Ví dụ dùng biến hostVar trong InfluxQL:

~~~sql
SELECT mean("usage_idle")
FROM "telegraf"."autogen"."cpu"
WHERE time > :dashboardTime:
  AND "host" = :hostVar:
GROUP BY time(:interval:)
fill(null)
~~~

Tên biến được bao quanh bởi dấu hai chấm theo cú pháp template variable của Chronograf. Với predefined meta-query variables như Tag Values, không tự thêm dấu nháy nếu tài liệu loại biến yêu cầu giá trị đã được định dạng. Kiểm tra query sau khi thay biến để tránh lỗi quoting.

### 4.5. Import, export và lưu trữ dashboard

Chronograf có thể export dashboard thành JSON và import vào instance khác. File export chứa cấu trúc dashboard như:

- Template variables.
- Cells và InfluxQL query.
- Kích thước, loại visualization và color scheme.
- Các thông tin cấu hình liên quan tới dashboard.

File JSON không chứa time-series data. Khi import vào instance có tên source khác, cần reconcile các source không khớp để dashboard truy vấn đúng InfluxDB connection.

Chronograf lưu dashboard và connection metadata trong datastore nội bộ chronograf-v1.db. Hãy đặt file này trên volume bền vững và sao lưu khi thay đổi dashboard/connection. Khi nâng Chronograf, giữ datastore cũ ở vị trí persistent để không mất cấu hình.

## 5. Kapacitor: engine xử lý và cảnh báo

### 5.1. Task và TICKscript

Kapacitor thực thi các task. Task mô tả:

- Nguồn dữ liệu: measurement, database/retention policy hoặc query.
- Phạm vi dữ liệu: tag/group key, time window và điều kiện lọc.
- Phép biến đổi: filter, eval, mean, percentile, derivative, join, state count hoặc state duration.
- Điều kiện và hành động: alert, log, HTTP post, ghi InfluxDB hoặc event handler khác.

TICKscript là ngôn ngữ khai báo pipeline của Kapacitor. Pipeline gồm các node nối với nhau; node nhận dữ liệu, biến đổi hoặc tạo hành động. Hai loại task cơ bản là stream và batch.

### 5.2. Stream task

Stream task xử lý điểm dữ liệu khi điểm đó được ghi vào InfluxDB. Với InfluxDB 1.x, Kapacitor dùng InfluxDB subscription để nhận bản sao dữ liệu ghi mới:

- InfluxDB gửi các điểm thuộc database/retention policy đã subscribe tới Kapacitor.
- Kapacitor nhận điểm, đưa qua TICKscript pipeline và phát hành alert/ETL output.
- Luồng này tránh việc query InfluxDB cho từng điểm mới và chuyển tải xử lý sang Kapacitor.
- Kapacitor lưu trạng thái/dữ liệu cần thiết trên đĩa; thư mục data của Kapacitor phải được giữ persistent.

Stream task phù hợp với cảnh báo gần thời gian thực như CPU, latency hoặc sensor vượt ngưỡng.

### 5.3. Batch task

Batch task truy vấn InfluxDB theo khoảng dữ liệu. Task khai báo:

- period: chiều dài khoảng dữ liệu cần lấy.
- every: tần suất bắt đầu một batch mới.
- Query InfluxQL: lấy dữ liệu từ database/retention policy/measurement.

Ví dụ period(5m).every(1m) nghĩa là mỗi phút Kapacitor lấy một cửa sổ dữ liệu 5 phút gần nhất để xử lý. Các cửa sổ có thể chồng lấp; chọn period/every theo mục tiêu, chi phí query và độ trễ.

Batch task phù hợp với đánh giá theo cửa sổ lịch sử, tổng hợp định kỳ, kiểm tra xu hướng hoặc tính toán cần đọc lại dữ liệu đã lưu.

### 5.4. So sánh stream và batch

| Tiêu chí | Stream | Batch |
| --- | --- | --- |
| Cách nhận dữ liệu | InfluxDB subscription chuyển điểm ghi mới | Kapacitor truy vấn InfluxDB theo lịch |
| Độ trễ | Thường thấp, theo luồng ghi | Phụ thuộc every, period và thời gian query |
| Tải lên InfluxDB | Subscription write sang Kapacitor; không query lại mỗi điểm | Tạo query định kỳ |
| Yêu cầu chính | Subscription hoạt động và Kapacitor nhận được dữ liệu | Query đúng database/RP và cửa sổ thời gian |
| Ứng dụng | Threshold gần thời gian thực, deadman, trạng thái | Rollup, đánh giá cửa sổ lịch sử, báo cáo định kỳ |

Hai loại task không thể ghép chung thành một pipeline task duy nhất. Chọn loại task từ node đầu tiên và định nghĩa đúng type khi tạo task.

## 6. TICKscript: pipeline và node thường dùng

Một pipeline thường bắt đầu bằng stream hoặc batch, sau đó dùng from() hoặc query() để chỉ định nguồn. Các node tiếp theo có thể:

| Node/chaining method | Công dụng |
| --- | --- |
| from() | Nhận dữ liệu stream theo measurement/database/RP |
| query() | Chạy InfluxQL để tạo batch |
| where() | Lọc theo tag hoặc field |
| groupBy() | Tách luồng theo tag dimensions |
| window() | Tạo cửa sổ thời gian cho stream |
| mean(), max(), percentile() | Tổng hợp dữ liệu |
| eval() | Tạo hoặc tính lại field |
| stateCount(), stateDuration() | Đếm số điểm hoặc thời gian ở một trạng thái |
| alert() | Đánh giá mức cảnh báo và gửi event |
| deadman() | Tạo alert khi throughput giảm dưới ngưỡng |
| influxDBOut() | Ghi kết quả pipeline trở lại InfluxDB |

Tên field/tag trong lambda dùng dấu nháy kép; chuỗi literal dùng dấu nháy đơn. Không ghi kết quả trở lại cùng measurement và cùng nguồn đọc theo cách tạo vòng lặp vô hạn.

## 7. Ví dụ stream alert: CPU idle thấp

Giả sử Telegraf ghi measurement cpu với tag host, tag cpu=cpu-total và field usage_idle. Ta muốn cảnh báo khi CPU idle trung bình dưới 20% trong cửa sổ một phút.

### 7.1. TICKscript

~~~text
stream
    |from()
        .database('telegraf')
        .retentionPolicy('autogen')
        .measurement('cpu')
    |where(lambda: "cpu" == 'cpu-total')
    |groupBy('host')
    |window()
        .period(1m)
        .every(10s)
    |mean('usage_idle')
    |alert()
        .id('{{ .Name }}/{{ index .Tags "host" }}')
        .message('{{ .ID }}: CPU idle mean={{ index .Fields "mean" }}%')
        .crit(lambda: "mean" < 20.0)
        .stateChangesOnly()
        .log('/var/log/kapacitor/cpu-idle-alert.log')
~~~

Giải thích:

1. from() lấy điểm mới từ measurement cpu.
2. where() chỉ giữ CPU tổng, tránh trộn các CPU core riêng lẻ.
3. groupBy('host') tạo một nhóm độc lập cho từng máy.
4. window() gom dữ liệu trong 1 phút và cập nhật mỗi 10 giây.
5. mean('usage_idle') tính giá trị idle trung bình cho cửa sổ.
6. alert() đặt mức critical khi mean idle nhỏ hơn 20.
7. stateChangesOnly() chỉ gửi khi trạng thái chuyển đổi, tránh lặp thông báo liên tục khi điều kiện vẫn đúng.

CPU idle thấp thường tương ứng CPU bận cao. Nếu muốn cảnh báo CPU utilization cao trực tiếp, có thể tạo field mới bằng eval() như 100.0 - usage_idle rồi so sánh field mới với ngưỡng utilization.

### 7.2. Định nghĩa và bật task

Lưu script thành cpu_idle_alert.tick, sau đó chạy:

~~~bash
kapacitor define cpu_idle_alert \
  -tick cpu_idle_alert.tick \
  -type stream \
  -dbrp telegraf.autogen

kapacitor enable cpu_idle_alert
kapacitor list tasks
kapacitor show cpu_idle_alert
~~~

Task mới được tạo ở trạng thái disabled. define đăng ký TICKscript và DBRP; enable mới bắt đầu thực thi. Khi chỉnh script, cập nhật task theo CLI/API rồi disable/enable lại nếu thay đổi cần nạp vào task đang chạy.

## 8. Ví dụ batch task: kiểm tra CPU theo cửa sổ lịch sử

Batch task có thể tính mean CPU idle của 5 phút gần nhất, chạy mỗi phút:

~~~text
batch
    |query('SELECT mean("usage_idle") AS "idle" FROM "telegraf"."autogen"."cpu" GROUP BY "host", "cpu"')
        .period(5m)
        .every(1m)
    |alert()
        .id('{{ .Name }}/{{ index .Tags "host" }}')
        .message('{{ .ID }}: 5-minute CPU idle mean={{ index .Fields "idle" }}%')
        .crit(lambda: "idle" < 20.0)
        .stateChangesOnly()
        .log('/var/log/kapacitor/cpu-batch-alert.log')
~~~

Query InfluxQL nhóm riêng theo tag host và cpu, vì vậy mỗi host/CPU tag combination được đánh giá độc lập. Nếu chỉ muốn cảnh báo CPU tổng (tag cpu=cpu-total), có thể thêm điều kiện lọc theo cú pháp escaping chuỗi mà TICKscript parser của version Kapacitor đang dùng hỗ trợ. Kiểm tra script bằng kapacitor define và log task trước khi enable ở production.

Định nghĩa task:

~~~bash
kapacitor define cpu_idle_batch \
  -tick cpu_idle_batch.tick \
  -type batch \
  -dbrp telegraf.autogen

kapacitor enable cpu_idle_batch
~~~

period(5m) và every(1m) tạo cửa sổ chồng lấp 4 phút. Điều này hữu ích để đánh giá liên tục nhưng có thể tạo alert lặp; dùng stateChangesOnly() hoặc logic dedup phù hợp.

## 9. Deadman alert: phát hiện dữ liệu ngừng đến

Threshold alert chỉ phát hiện giá trị vượt ngưỡng. Một vấn đề khác là không có điểm mới nào được gửi đến: thiết bị mất kết nối, Telegraf dừng hoặc subscription bị lỗi. Khi không có dữ liệu, threshold task có thể không nhận được point để đánh giá.

deadman() là helper tạo alert khi throughput thấp hơn ngưỡng số điểm trong một khoảng thời gian. Ví dụ với host dự kiến gửi CPU metrics thường xuyên:

~~~text
stream
    |from()
        .database('telegraf')
        .retentionPolicy('autogen')
        .measurement('cpu')
    |groupBy('host')
    |deadman(1.0, 2m)
        .id('{{ .Name }}/{{ index .Tags "host" }}')
        .message('{{ .ID }}: telemetry throughput is too low')
        .log('/var/log/kapacitor/deadman.log')
~~~

Ngưỡng 1.0 nghĩa là throughput giảm dưới một điểm trong khoảng kiểm tra hai phút sẽ kích hoạt. Điều chỉnh theo sampling interval thực tế; nếu thiết bị gửi chậm hơn hai phút, ngưỡng này sẽ báo sai. Có thể thêm điều kiện thời gian để tránh cảnh báo trong maintenance window.

Deadman chỉ hữu ích khi task đã từng có nhóm dữ liệu cần theo dõi. Với host mới chưa gửi điểm lần nào, cần một cơ chế inventory/heartbeat độc lập để phát hiện host chưa xuất hiện.

## 10. Chronograf quản lý Kapacitor alert rules

### 10.1. Kết nối Kapacitor

Trong Chronograf:

1. Mở Configuration.
2. Chọn Add Kapacitor Connection hoặc thêm Kapacitor cho InfluxDB source hiện tại.
3. Nhập Kapacitor URL, mặc định `http://kapacitor:9092`.
4. Đặt connection name.
5. Nhập username/password nếu Kapacitor đã bật authorization.
6. Lưu connection và cấu hình alert endpoints.

Một Kapacitor connection được liên kết với InfluxDB source tương ứng. Cả Chronograf và Kapacitor phải có thể truy cập tới đúng InfluxDB instance/database mà task sử dụng.

### 10.2. Alert Rule Builder

Chronograf cung cấp giao diện để tạo các nhóm alert phổ biến:

- **Threshold:** cảnh báo khi field vượt ceiling/floor hoặc nằm ngoài range cố định.
- **Relative threshold:** cảnh báo khi giá trị thay đổi theo tỷ lệ hoặc đơn vị so với baseline.
- **Deadman:** cảnh báo khi số điểm/throughput giảm dưới ngưỡng.

Rule trong Chronograf tương ứng với Kapacitor task và được biểu diễn bằng TICKscript. Chronograf giúp tạo nhanh và quản lý enable/disable, history và endpoints; task phức tạp hơn có thể viết TICKscript trực tiếp rồi quản lý trong Kapacitor/Chronograf.

### 10.3. Alert endpoints và event handlers

Kapacitor có thể gửi alert tới nhiều handler, tùy cấu hình:

- Log file để phục vụ điều tra.
- HTTP POST tới webhook hoặc hệ thống incident.
- Slack, PagerDuty và các integration được hỗ trợ trong bản Kapacitor cài đặt.
- Email hoặc handler khác nếu đã cấu hình endpoint tương ứng.

Có hai phần cấu hình cần phân biệt:

1. **Event handler/endpoint:** thông tin kết nối, token, channel, routing key hoặc URL.
2. **Alert rule:** điều kiện, mức độ, message và handler nào sẽ nhận event.

Không đưa secret vào TICKscript hoặc dashboard JSON. Lưu credential trong cấu hình Kapacitor được bảo vệ và giới hạn quyền đọc file cấu hình.

## 11. InfluxDB subscriptions: cầu nối giữa InfluxDB và Kapacitor

### 11.1. Subscription hoạt động thế nào?

InfluxDB subscription là một endpoint nhận bản sao của dữ liệu được ghi vào database/retention policy. Kapacitor đăng ký subscription để nhận dữ liệu stream:

- InfluxDB phải bật subscriber service.
- Kapacitor cấu hình InfluxDB URL, database/RP cần subscribe và subscription protocol.
- User InfluxDB dùng để tạo subscription cần quyền admin theo cơ chế subscription của InfluxDB 1.x.
- Kapacitor giữ server/cluster ID trong data directory để nhận diện subscription khi khởi động lại.

Ví dụ cấu hình subscriber trong `influxdb.conf`:

~~~toml
[subscriber]
  enabled = true
  http-timeout = "30s"
  write-concurrency = 40
  write-buffer-size = 1000
~~~

### 11.2. Cấu hình Kapacitor subscription

Một đoạn cấu hình minh họa trong `kapacitor.conf`:

~~~toml
[[influxdb]]
  enabled = true
  default = true
  name = "primary"
  urls = ["http://influxdb:8086"]
  username = "kapacitor_subscription_admin"
  password = "LOAD_FROM_SECRET"
  disable-subscriptions = false
  subscription-mode = "server"
  subscription-protocol = "http"
  subscriptions-sync-interval = "1m0s"

  [influxdb.subscriptions]
    telegraf = ["autogen"]
~~~

Tên database và retention policy trong phần subscription phải khớp dữ liệu thực tế. Nếu không khai báo danh sách subscription cụ thể, Kapacitor có thể subscribe rộng hơn theo cấu hình include/exclude; nên giới hạn vào DBRP cần xử lý để giảm lưu lượng không cần thiết.

### 11.3. Giữ persistent data directory

Kapacitor lưu ID và trạng thái cần thiết trong data directory, thường là `/var/lib/kapacitor`. Trong container, nếu thư mục này bị xóa mỗi lần container restart, Kapacitor có thể tạo ID mới và đăng ký subscription mới, để lại subscription cũ không còn được dùng.

Do đó:

- Mount volume persistent cho `/var/lib/kapacitor`.
- Sao lưu cấu hình và BoltDB storage của Kapacitor.
- Khi decommission Kapacitor, drop subscription cũ khỏi InfluxDB.
- Kiểm tra `SHOW SUBSCRIPTIONS` trong InfluxQL khi phát hiện dữ liệu bị gửi lặp hoặc subscription endpoint không còn tồn tại.

### 11.4. Subscription không thay thế batch query

Subscription chuyển các điểm ghi mới; nó không tự replay toàn bộ lịch sử đã có trước khi task được bật. Nếu cần xử lý dữ liệu lịch sử, dùng batch task hoặc cơ chế replay phù hợp. Đây là khác biệt quan trọng khi triển khai alert sau một thời gian hệ thống đã chạy.

## 12. Quản lý task qua CLI và HTTP API

### 12.1. Lệnh CLI thường dùng

~~~bash
# Liệt kê task
kapacitor list tasks

# Xem định nghĩa và trạng thái một task
kapacitor show cpu_idle_alert

# Tắt task khi bảo trì
kapacitor disable cpu_idle_alert

# Bật lại task
kapacitor enable cpu_idle_alert

# Xem thống kê Kapacitor
kapacitor stats general
~~~

`kapacitor define` tạo hoặc cập nhật định nghĩa task; task mới mặc định disabled. Sau khi kiểm tra script và DBRP, mới enable. Lệnh CLI gọi HTTP API của Kapacitor, vì vậy host/port/credential trong cấu hình CLI phải trỏ đúng instance.

### 12.2. HTTP API

Kapacitor v1 cung cấp API quản lý task tại `/kapacitor/v1/tasks`. Có thể POST task definition với các thuộc tính như:

- `id`: định danh duy nhất.
- `type`: `stream` hoặc `batch`.
- `dbrps`: danh sách database/retention policy task được phép truy cập.
- `script`: nội dung TICKscript.
- `status`: `enabled` hoặc `disabled`.
- `vars`: giá trị thay thế biến trong TICKscript nếu task dùng variables.

Khi PATCH task, thay đổi định nghĩa không tự động thay đổi task đang chạy; cần disable rồi enable lại để nạp cấu hình mới.

### 12.3. Lưu trữ task và cấu hình

Kapacitor lưu cấu hình/trạng thái trong BoltDB file store. Chronograf có datastore riêng `chronograf-v1.db`. Hai kho này khác nhau:

- Backup `chronograf-v1.db` giữ dashboards, connections và UI metadata.
- Backup Kapacitor data/BoltDB giữ task/configuration state theo deployment.
- InfluxDB backup giữ time-series data và metadata database.

Không chỉ backup InfluxDB rồi kỳ vọng khôi phục được dashboard và alert rule; ba thành phần có dữ liệu vận hành riêng.

## 13. Bảo mật và phân quyền

### 13.1. Tách tài khoản theo vai trò

Một triển khai nên phân biệt:

- **Telegraf writer:** quyền ghi database/RP cần thu thập.
- **Chronograf reader:** quyền đọc để xem dashboard và Data Explorer.
- **Kapacitor subscription account:** quyền cần thiết để quản lý subscription của InfluxDB 1.x; subscription setup có yêu cầu admin.
- **Kapacitor task user:** quyền đọc database/query và ghi output nếu task cần ghi lại dữ liệu.

Không dùng một admin credential cho mọi thành phần. Nếu Kapacitor cần quyền admin để tạo subscription, giới hạn credential đó vào đúng instance, bảo vệ secret và giảm quyền sau khi cấu hình nếu mô hình vận hành cho phép.

### 13.2. Chronograf users và InfluxDB users là hai hệ thống khác nhau

Chronograf có user/role riêng cho UI. Credential trong InfluxDB connection là credential mà Chronograf dùng khi truy cập database. User Chronograf không tự động trở thành user InfluxDB.

Chronograf hỗ trợ OAuth 2.0 và TLS/HTTPS. OAuth 2.0 là lựa chọn ưu tiên khi có thể cấu hình. Basic authentication có thể bật cho trường hợp không có OAuth; tài liệu Chronograf lưu ý cơ chế này gán SuperAdmin cho người dùng và không áp dụng authorization rules như mô hình OAuth role.

### 13.3. Bảo vệ network và secret

- Không expose cổng 8086, 8888 hoặc 9092 trực tiếp ra Internet nếu không có lớp bảo vệ.
- Dùng TLS/reverse proxy và network policy phù hợp.
- Bật InfluxDB authentication khi instance có thể truy cập từ network không tin cậy.
- Bật Kapacitor authorization nếu API không được bảo vệ bằng network isolation.
- Không ghi token, password hoặc routing key vào TICKscript hoặc dashboard export.
- Giới hạn quyền ghi file log alert và quyền chạy `.exec()`; không cho phép người tạo rule tùy ý thực thi shell command.

## 14. Vận hành, giám sát và xử lý sự cố

### 14.1. Các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Chronograf không tải được dashboard | Sai InfluxDB URL, auth, database hoặc retention policy | Kiểm tra connection và thử InfluxQL query trực tiếp |
| Host List trống | Telegraf không ghi vào database được Chronograf đang dùng | Kiểm tra Telegraf output và tên database |
| Dashboard cell không có điểm | Measurement/field sai, time range quá ngắn hoặc tag filter quá chặt | Mở query trong Data Explorer, bỏ dần filter |
| Chronograf không kết nối Kapacitor | Sai URL/port, Kapacitor dừng hoặc auth mismatch | Kiểm tra TCP 9092 và Kapacitor logs |
| Stream task không nhận điểm mới | InfluxDB subscriber tắt, DBRP chưa subscribe, endpoint unreachable | Kiểm tra subscriber config, kapacitor.conf và SHOW SUBSCRIPTIONS |
| Có duplicate subscription sau restart | Kapacitor data directory không persistent, server ID thay đổi | Kiểm tra /var/lib/kapacitor và subscription list |
| Batch task không có kết quả | Query DBRP sai, period/every sai hoặc không có dữ liệu lịch sử | Chạy InfluxQL query độc lập và kiểm tra task log |
| Alert không gửi tới Slack/PagerDuty | Event handler chưa cấu hình hoặc secret/routing key sai | Kiểm tra endpoint config và Kapacitor logs |
| Alert lặp liên tục | Không dùng stateChangesOnly(), task chia group không đúng hoặc threshold dao động | Xem group key, window và alert state |
| Deadman báo sai | Threshold/interval không khớp sampling frequency hoặc host chưa có group | Kiểm tra tần suất ingest và inventory host |
| Kapacitor CPU/RAM cao | Subscribe quá nhiều DBRP, window/group cardinality lớn hoặc batch query nặng | Giới hạn subscriptions, groupBy và query period |
| InfluxDB log báo subscriber retry | Kapacitor endpoint không reachable hoặc protocol/port mismatch | Kiểm tra mạng, subscription protocol và Kapacitor service |

### 14.2. Kiểm tra subscription

Trên InfluxDB 1.x:

~~~sql
SHOW SUBSCRIPTIONS
~~~

Kiểm tra database, retention policy, subscription name, mode và destination. Nếu một Kapacitor endpoint đã bị gỡ, InfluxDB không tự động xóa subscription đó; cần drop subscription cũ sau khi xác nhận nó không còn được dùng.

### 14.3. Kiểm tra task

- Dùng `kapacitor list tasks` xem task có tồn tại và đang enabled hay không.
- Dùng `kapacitor show <task-id>` xem loại task, DBRP, script và status.
- Xem Kapacitor logs để tìm lỗi parse TICKscript, query, subscription hoặc event handler.
- Khi sửa task đang chạy, disable/enable để nạp script mới.
- Dùng replay/test flow trong môi trường thử nghiệm trước khi enable alert quan trọng.

### 14.4. Không tạo vòng lặp ETL

Nếu một task đọc measurement cpu, biến đổi rồi ghi lại chính measurement cpu trong cùng database/RP mà subscription đang theo dõi, điểm đầu ra có thể lại kích hoạt task. Đặt output vào measurement/database khác hoặc lọc rõ dữ liệu đầu vào để tránh vòng lặp.

## 15. Lab: dựng TICK stack và tạo CPU alert

### Bước 1. Chuẩn bị InfluxDB 1.x

- Cài InfluxDB 1.x và xác định database/retention policy, ví dụ `telegraf.autogen`.
- Bật authentication nếu phù hợp với môi trường.
- Bật subscriber service để Kapacitor nhận stream subscription.
- Đảm bảo HTTP API mặc định lắng nghe trên cổng 8086.

### Bước 2. Thu thập bằng Telegraf

Cấu hình Telegraf có system input và InfluxDB output trỏ tới database `telegraf`. Xác minh measurement cpu, mem, disk có dữ liệu và tag host xuất hiện.

### Bước 3. Cài và kết nối Chronograf

- Cài Chronograf 1.x tương thích.
- Khởi động service và mở `http://localhost:8888`.
- Thêm InfluxDB source tại `http://influxdb:8086`.
- Chọn database Telegraf và retention policy mặc định.
- Mở Data Explorer, chạy query CPU idle ở mục 4.2.

### Bước 4. Cài và cấu hình Kapacitor

- Cài Kapacitor 1.x.
- Cấu hình InfluxDB URL và subscription cho `telegraf.autogen`.
- Bật subscription ở InfluxDB.
- Giữ persistent volume cho `/var/lib/kapacitor`.
- Khởi động Kapacitor và kiểm tra API cổng 9092.

### Bước 5. Kết nối Chronograf với Kapacitor

Trong Chronograf Configuration, thêm Kapacitor connection `http://kapacitor:9092`. Xác minh trạng thái connection và cấu hình endpoint nhận alert.

### Bước 6. Tạo stream alert

1. Lưu TICKscript CPU idle thấp ở mục 7 thành `cpu_idle_alert.tick`.
2. Chạy `kapacitor define` với type stream và DBRP `telegraf.autogen`.
3. Xem task bằng `kapacitor show`.
4. Enable task.
5. Tạo tải CPU trong môi trường lab hoặc replay dữ liệu thử.
6. Kiểm tra log/alert endpoint khi mean idle thấp hơn ngưỡng.

### Bước 7. Tạo deadman rule

Tạo task deadman với sampling interval phù hợp. Dừng Telegraf trên một host lab và xác minh alert chỉ xuất hiện sau khoảng thời gian đã đặt.

### Bước 8. Kiểm tra phục hồi

- Khởi động lại Kapacitor và xác minh subscription không nhân đôi.
- Tạm dừng InfluxDB/Kapacitor trong môi trường lab và kiểm tra log retry.
- Disable task, sửa TICKscript rồi enable lại.
- Export dashboard JSON và import vào Chronograf lab khác; xác nhận JSON không chứa time-series data.

### Tiêu chí hoàn thành

- Chronograf truy vấn và hiển thị được dữ liệu InfluxDB 1.x.
- Dashboard có cell theo host và time range.
- Kapacitor nhận được stream subscription.
- Stream task và batch task được phân biệt đúng.
- CPU threshold alert và deadman alert hoạt động trong lab.
- Người học biết backup riêng chronograf-v1.db, Kapacitor data và InfluxDB data.

## 16. Bảng lựa chọn Chronograf và Kapacitor

| Nhu cầu | Thành phần phù hợp | Lý do |
| --- | --- | --- |
| Xem dữ liệu, khám phá InfluxQL | Chronograf Data Explorer | UI cho query và trực quan hóa |
| Dashboard vận hành theo host/service | Chronograf | Cells, templates và variables |
| Tạo rule threshold/relative/deadman qua UI | Chronograf + Kapacitor | Chronograf tạo/quản lý rule, Kapacitor thực thi |
| Xử lý điểm mới gần thời gian thực | Kapacitor stream task | Nhận dữ liệu qua subscription |
| Tính toán lại cửa sổ lịch sử định kỳ | Kapacitor batch task | Query dữ liệu theo period/every |
| ETL và anomaly detection theo TICKscript | Kapacitor | Pipeline node để biến đổi và hành động |
| Lưu dashboard definition | Chronograf datastore | chronograf-v1.db chứa cấu hình/dashboard |
| Lưu alert task và trạng thái | Kapacitor datastore | BoltDB/data directory của Kapacitor |

## 17. Câu hỏi tự kiểm tra

1. **TICK là viết tắt của gì?** Telegraf, InfluxDB, Chronograf, Kapacitor.
2. **Chronograf có thực thi TICKscript không?** Không; nó cung cấp UI để tạo và quản lý Kapacitor tasks.
3. **Kapacitor dùng ngôn ngữ nào?** TICKscript.
4. **Chronograf dùng query language nào với InfluxDB 1.x?** InfluxQL.
5. **Chronograf mặc định chạy cổng nào?** TCP 8888.
6. **Kapacitor mặc định lắng nghe cổng nào?** TCP 9092.
7. **InfluxDB HTTP API mặc định ở cổng nào?** TCP 8086.
8. **Stream task lấy dữ liệu thế nào?** InfluxDB subscription chuyển các điểm ghi mới tới Kapacitor.
9. **Batch task lấy dữ liệu thế nào?** Kapacitor chạy query định kỳ theo period/every.
10. **Task mới sau kapacitor define ở trạng thái nào?** Disabled; cần enable để chạy.
11. **DBRP có ý nghĩa gì?** Database và retention policy mà task được phép truy cập.
12. **Deadman alert phát hiện điều gì?** Throughput/điểm dữ liệu giảm dưới ngưỡng trong khoảng kiểm tra.
13. **Dashboard JSON export có chứa time-series data không?** Không; chỉ chứa dashboard structure và cấu hình cell/variables.
14. **Chronograf lưu dashboard ở đâu?** Trong datastore chronograf-v1.db.
15. **Kapacitor lưu server ID/state ở đâu?** Trong data directory, thường là /var/lib/kapacitor.
16. **Vì sao cần persistent Kapacitor volume?** Để giữ ID/state và tránh tạo duplicate InfluxDB subscriptions sau restart.
17. **Vì sao không ghi ETL output về cùng measurement đầu vào?** Có thể tạo vòng lặp subscription và xử lý lại chính dữ liệu vừa ghi.

## 18. Checklist trước khi triển khai

- [ ] Đã xác định InfluxDB 1.x, Chronograf 1.x và Kapacitor 1.x tương thích.
- [ ] Telegraf đang ghi đúng database và retention policy.
- [ ] Chronograf kết nối đúng InfluxDB source và có quyền đọc cần thiết.
- [ ] Dashboard dùng InfluxQL query và tag filters có kiểm soát.
- [ ] chronograf-v1.db được lưu trên volume persistent và có backup.
- [ ] Chronograf được bảo vệ bằng OAuth/TLS hoặc cơ chế phù hợp.
- [ ] Kapacitor kết nối đúng InfluxDB và cổng 9092.
- [ ] InfluxDB subscriber service được bật cho stream tasks.
- [ ] Kapacitor subscription user được bảo vệ và có quyền cần thiết.
- [ ] Kapacitor /var/lib/kapacitor được persist.
- [ ] Subscription chỉ bao gồm database/RP cần thiết.
- [ ] Task có ID duy nhất, đúng stream/batch type và DBRP.
- [ ] TICKscript đã được kiểm tra trước khi enable.
- [ ] Threshold, window, period/every và deadman interval khớp sampling frequency.
- [ ] Alert handler/endpoint có credential riêng và được kiểm tra.
- [ ] ETL output không tạo vòng lặp với measurement đầu vào.
- [ ] Có theo dõi subscription, task status, Kapacitor logs và alert delivery.
- [ ] Backup riêng InfluxDB, Chronograf và Kapacitor.

## 19. Tài liệu tham khảo chính thức

- [InfluxData Platform — TICK stack and InfluxDB 1](https://docs.influxdata.com/platform/): vai trò Telegraf, InfluxDB, Chronograf và Kapacitor.
- [Chronograf — Install and connect](https://docs.influxdata.com/chronograf/v1/introduction/installation/): cài Chronograf, cổng 8888, InfluxDB source và Kapacitor connection.
- [Chronograf — Get started](https://docs.influxdata.com/chronograf/v1/introduction/getting-started/): Data Explorer, dashboard, template variables, alert rules và alert endpoints.
- [Chronograf — Create dashboards](https://docs.influxdata.com/chronograf/v1/guides/create-a-dashboard/): cells, pre-created dashboards, visualization và refresh.
- [Chronograf — Template variables](https://docs.influxdata.com/chronograf/v1/guides/dashboard-template-variables/): biến database, measurement, tag values, CSV, Map và InfluxQL meta query.
- [Chronograf — Import and export dashboards](https://docs.influxdata.com/chronograf/v1/administration/import-export-dashboards/): JSON export/import và giới hạn không chứa time-series data.
- [Chronograf — Create alert rules](https://docs.influxdata.com/chronograf/v1/guides/create-alert-rules/): threshold, relative threshold, deadman và Kapacitor task integration.
- [Kapacitor — Get started](https://docs.influxdata.com/kapacitor/v1/introduction/getting_started/): stream/batch tasks và ví dụ TICKscript.
- [Kapacitor — TICKscript language](https://docs.influxdata.com/kapacitor/v1/tick/introduction/): pipeline, nodes và stream/batch processing.
- [Kapacitor — TICKscript nodes](https://docs.influxdata.com/kapacitor/v1/reference/nodes/): node reference.
- [Kapacitor — CLI client](https://docs.influxdata.com/kapacitor/v1/working/cli_client/): define, enable, disable và task management.
- [Kapacitor — Subscription management](https://docs.influxdata.com/kapacitor/v1/administration/subscription-management/): InfluxDB subscriptions, persistence và duplicate subscription troubleshooting.
- [InfluxDB 1.x — Subscription management](https://docs.influxdata.com/influxdb/v1/administration/subscription-management/): subscriber config, SHOW SUBSCRIPTIONS và DROP SUBSCRIPTION.
- [Chronograf — Security](https://docs.influxdata.com/chronograf/v1/administration/managing-security/): OAuth 2.0, TLS và basic authentication.

**Kết quả cần nhớ:** Chronograf giúp con người khám phá dữ liệu, xây dashboard và quản lý rule; Kapacitor xử lý dữ liệu bằng TICKscript và thực thi cảnh báo. Trong TICK stack với InfluxDB 1.x, stream task dựa vào InfluxDB subscription, còn batch task truy vấn dữ liệu theo lịch. Muốn vận hành ổn định phải giữ persistent data của Chronograf/Kapacitor, kiểm tra subscription, phân quyền credential và phân biệt rõ dashboard với alert engine.
