# Dùng nguồn Mixed khi một panel cần nhiều backend

Một biểu đồ vận hành đôi khi cần đặt **hai tín hiệu đến từ hai nơi lưu trữ khác nhau** cạnh nhau. Ví dụ, kỹ sư trực hệ thống muốn nhìn trên **cùng trục thời gian** xem số HTTP 5xx ghi nhận trong **Prometheus** có tăng đồng thời với số dòng log lỗi từ **Loki** hay không. Trong Grafana, **Mixed** là tùy chọn data source đặc biệt dành cho nhu cầu **một panel có nhiều query, mỗi query dùng một backend riêng**.

Bài học thuộc chương **Nguồn dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Bài này tập trung vào cách dùng **Mixed** đúng tình huống, từ lựa chọn data source đến cách diễn giải hai series khác nguồn.

> **Điểm cốt lõi:** Mixed là **cách cấu hình truy vấn trong một panel**, không phải một backend lưu trữ mới và cũng **không tự động join, đồng bộ, biến đổi hoặc tìm tương quan** giữa dữ liệu. Mỗi query vẫn được thực thi trên nguồn đã chọn; panel quyết định cách hiển thị các kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Mixed** là gì và phân biệt Mixed với nhiều panel trên một dashboard hoặc liên kết từ metrics sang logs/traces.
2. Xác định lúc nào **hai truy vấn từ hai backend** có thể hiển thị hữu ích trong cùng một panel.
3. Tạo một **Time series panel** chứa query **PromQL** từ Prometheus và query **LogQL metric** từ Loki.
4. Kiểm tra nhãn, đơn vị, khoảng thời gian, độ hạt, dữ liệu thiếu và giới hạn của việc so sánh hai series.
5. Biết khi nào cần **transformations**, khi nào nên chuyển sang **Explore**, và khi nào nên dùng **data links/correlations** đến Tempo thay vì cố hiển thị trace dạng chuỗi thời gian.
6. Khắc phục lỗi cấu hình thường gặp và lưu được panel Mixed có thể mở lại.

## 2. Mixed giải quyết vấn đề gì?

### 2.1. Một panel, nhiều truy vấn, nhiều nguồn dữ liệu

Grafana thường cho phép một panel có nhiều query A, B, C… Nếu panel dùng một data source thông thường, các query của panel được gửi tới cùng một nguồn. Khi chọn **Mixed**, mỗi hàng query có thể chọn data source riêng, chẳng hạn:

- **Query A → Prometheus**: HTTP 5xx requests/giây.
- **Query B → Loki**: dòng log mức ERROR/giây.
- **Panel → Time series**: hiển thị hai series theo trục thời gian chung để xem xu hướng.

~~~mermaid
flowchart LR
    U["Người dùng mở panel Mixed"] --> P["Grafana: panel / query editor"]
    P --> A["Query A: PromQL"]
    P --> B["Query B: LogQL metric"]
    A --> M["Prometheus<br/>metrics"]
    B --> L["Loki<br/>logs"]
    M --> RA["Time series: HTTP 5xx/s"]
    L --> RB["Time series: ERROR log lines/s"]
    RA --> V["Panel Time series<br/>so sánh hai xu hướng"]
    RB --> V
~~~

Hai query được cấu hình và xử lý riêng theo khả năng của backend. Grafana hiển thị kết quả trong cùng panel nếu **kiểu dữ liệu trả về** tương thích với visualization. Việc có chung panel **không làm dữ liệu từ Prometheus chuyển vào Loki, hoặc ngược lại**.

### 2.2. Phân biệt các giải pháp có vẻ tương tự

| Nhu cầu thực tế | Cách phù hợp | Vì sao |
|---|---|---|
| Vẽ 5xx/s từ Prometheus và log ERROR/s từ Loki trên **cùng biểu đồ** | **Mixed**, hai metric queries, Time series | Mỗi query chọn backend riêng; đều trả numeric time series |
| Đặt một biểu đồ metrics bên cạnh một danh sách logs | **Hai panel**, mỗi panel có data source của nó | Hai cách hiển thị phù hợp hai kiểu dữ liệu khác nhau |
| Mở các log tại thời điểm metric tăng | **Data link / Explore**, có thể có correlations | Điều tra chi tiết, giữ ngữ cảnh thời gian và service |
| Từ log chứa trace ID mở trace Tempo | **Derived field / correlation / data link** theo cấu hình | Trace là cấu trúc span, cần giao diện trace phù hợp |
| Phân tích quan hệ giữa hai nguồn có khóa và độ hạt tương đồng | **Mixed + transformation** phù hợp, kiểm tra join | Mixed chỉ cấp dữ liệu; phép ghép phải được định nghĩa |
| Kết hợp nhiều nhãn/metric **trong cùng Prometheus** | Nhiều PromQL queries trên **Prometheus** | Không cần Mixed khi mọi query dùng cùng backend |
| Truy vấn quy mô lớn, tổng hợp thường xuyên trên nhiều hệ thống | Tiền xử lý hoặc hệ thống phân tích phù hợp | Join trong panel có giới hạn về hiệu năng và ngữ nghĩa |

**Quy tắc chọn nhanh:** Hãy hỏi “**một người xem có cần đối chiếu các series này trên cùng trục và cùng ngữ cảnh không?**” Nếu câu trả lời là có và mỗi series đến từ backend khác nhau, Mixed là một lựa chọn tốt. Nếu kết quả là text logs và waterfall traces, trình bày trong các panel hoặc Explore riêng thường dễ hiểu hơn.

## 3. Điều kiện và dữ liệu giả định

Để thực hành, cần có:

1. Tài khoản Grafana có quyền tạo và lưu dashboard/panel trong folder được giao.
2. Một data source **Prometheus** đang truy vấn được metrics.
3. Một data source **Loki** đang truy vấn được logs.
4. Hai nguồn có dữ liệu trong **cùng khoảng thời gian** cần phân tích, tốt nhất cùng service hoặc môi trường.
5. Quyền truy cập data sources tương ứng. Quyền sửa dashboard không bảo đảm tự động truy vấn được mọi data source trong mọi cấu hình Grafana.

### 3.1. Giả định về metric và log

Ví dụ trong bài dùng dịch vụ giả định **checkout** và hai định dạng:

**Prometheus** có counter:

~~~text
http_requests_total{service="checkout",status="200"}
http_requests_total{service="checkout",status="500"}
~~~

Các dòng trên chỉ minh họa tên metric và labels. Counter thực tế có thể dùng **http_server_requests_total**, **http_requests_received_total**, **status_code** thay cho **status**, hoặc có thêm label **env**, **cluster**, **route**.

**Loki** có log stream gắn label **service="checkout"**, nội dung JSON:

~~~json
{"level":"error","message":"inventory timeout","trace_id":"sample-trace-id"}
~~~

Giả sử Loki lưu bản ghi này tại timestamp của sự kiện và parser LogQL **json** trích được field **level**. Tên field, giá trị chữ hoa/thường và label thực tế có thể khác. Không đưa **trace_id** của từng request vào label stream có cardinality cao; thường để trong nội dung log cho việc liên kết trace.

**Lưu ý quan trọng:** Một request HTTP 5xx có thể sinh nhiều dòng ERROR, có request 5xx lại không sinh dòng log nào, và có dòng ERROR không làm request trả 5xx. Vì vậy hai đường biểu đồ có thể có xu hướng cùng tăng nhưng **không đại diện hai cách đếm cùng một thực thể**.

### 3.2. Kiểm tra từng backend trước khi chọn Mixed

Trong Grafana **Explore**, kiểm tra riêng từng nguồn:

- **Prometheus:** thử query **up** hoặc một metric chắc chắn tồn tại, sau đó kiểm tra **http_requests_total** và đúng nhãn của service.
- **Loki:** dùng bộ chọn stream theo nhãn có thật, chẳng hạn **{service="checkout"}**, mở một số log để xem có JSON và field **level** hay không.
- **Time picker:** đặt cùng khung thời gian, ví dụ **Last 1 hour**, rồi xác nhận cả hai nguồn đều có mẫu trong khoảng đó.

Nếu nguồn chưa có dữ liệu hoặc tên metric/label khác giả định, **thay theo dữ liệu thực tế** trước khi tiếp tục. Không thể dùng Mixed để tự tạo dữ liệu còn thiếu.

## 4. Ví dụ thực hành: đặt HTTP 5xx cạnh log ERROR

### 4.1. Câu hỏi cần trả lời

Khi checkout bị báo lỗi, ta muốn thấy:

- Lỗi HTTP 5xx tăng từ lúc nào?
- Số dòng log ERROR có tăng tại cùng thời điểm không?
- Hai tín hiệu có khác nhau theo đợt, có bị trễ hoặc thiếu một phía không?

Chúng ta dùng chung panel **Time series** để nhận diện **thời điểm và xu hướng**. Muốn giải thích chính xác từng lỗi vẫn phải mở log, trace hoặc truy vấn theo request ID/trace ID.

### 4.2. Query A — Prometheus: tốc độ HTTP 5xx

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
~~~

**Ý nghĩa:** Tính tốc độ tăng trung bình mỗi giây của counter HTTP 5xx trong cửa sổ 5 phút, rồi cộng các series phù hợp. Kết quả là **request 5xx/giây**.

- Hàm **rate** phù hợp với **counter** tăng theo thời gian và xử lý reset counter.
- **status=~"5.."** khớp mã status có ba chữ số bắt đầu bằng 5, nếu label thực sự lưu chuỗi như **500**, **503**.
- **sum** gộp các instance/route/region trong phạm vi lọc. Nếu lỗi chỉ ở một nhóm nhỏ, cần query chẩn đoán theo nhãn riêng.

Nếu metric chưa có, có thể thử một truy vấn Prometheus **đã biết hợp lệ** để luyện thao tác chọn backend; tuy nhiên muốn **so sánh tỷ lệ lỗi** phải dùng metric lỗi với đơn vị tương thích.

### 4.3. Query B — Loki: tốc độ dòng log ERROR

~~~logql
sum(
  rate(
    {service="checkout"}
      | json
      | level="error"
    [5m]
  )
)
~~~

**Ý nghĩa:** Chọn các log stream của checkout, phân tích JSON, giữ các log có trường **level** bằng **error**, tính tốc độ **số dòng log phù hợp/giây** trong 5 phút và cộng lại.

- Đây là **LogQL metric query** trả **chuỗi số theo thời gian** để vẽ Time series; khác truy vấn trả trực tiếp từng dòng log.
- Nếu log ghi **ERROR** thay vì **error**, bộ lọc trên có thể không khớp. Sửa biểu thức cho đúng format thực tế.
- Nếu log không phải JSON, cần chọn parser/filter phù hợp; ví dụ với thông điệp văn bản có chuỗi **ERROR** có thể dùng:

~~~logql
sum(
  rate({service="checkout"} |= "ERROR" [5m])
)
~~~

Bộ lọc chứa chuỗi ký tự và bộ lọc JSON có thể đếm những sự kiện khác nhau. Chọn một cách lọc nhất quán theo quy ước log của hệ thống.

### 4.4. Hai series sẽ biểu diễn gì?

| Query | Nguồn | Kết quả | Đơn vị gốc | Chú giải đề xuất |
|---|---|---|---|---|
| **A** | Prometheus | Số HTTP 5xx/giây trong cửa sổ 5 phút | request/s | **HTTP 5xx/s** |
| **B** | Loki | Số dòng log ERROR/giây trong cửa sổ 5 phút | log line/s | **ERROR log lines/s** |

Hai đại lượng là hai loại **sự kiện/giây** và có thể chia sẻ một trục với nhãn trung tính **events/s** nếu mục đích là xem xu hướng. Tuy nhiên, **không** được đặt legend khiến người đọc nhầm log lines/s là request errors/s. Không nên lấy tỷ số hai chuỗi để tính “tỷ lệ request lỗi” vì mẫu số/đơn vị không tương thích về mặt ngữ nghĩa.

### 4.5. Lưu ý thời gian và độ hạt

Cả hai query dùng cửa sổ **[5m]** để có cơ sở so sánh. Điều đó **không** đồng nghĩa chúng sử dụng cùng chu kỳ lấy mẫu:

- Prometheus phụ thuộc scrape interval và lịch ghi metric.
- Loki phụ thuộc thời điểm log được ghi/đẩy tới hệ thống, độ trễ ingestion và cách log được timestamp.
- Grafana gửi truy vấn trên time range và độ phân giải dựa vào chiều rộng panel, Min interval và giới hạn từng data source.
- Một đường có thể bắt đầu muộn, thiếu điểm hoặc cập nhật chậm hơn đường kia.

Nếu thay cửa sổ Prometheus bằng **[$__rate_interval]**, hãy nhớ biến này được Grafana hỗ trợ cho truy vấn Prometheus; không mặc định dùng nguyên xi cho LogQL. Khi so sánh, cần ghi rõ cửa sổ đo và thực tế độ phân giải của từng query.

## 5. Các bước cấu hình Mixed trong giao diện Grafana

Tên nút và vị trí menu khác nhau theo phiên bản Grafana; tìm thao tác **theo chức năng** nếu giao diện lab dùng tên khác.

### Bước 1 — Tạo hoặc mở panel cần kết hợp

1. Mở Grafana, vào **Dashboards** và chọn dashboard thực hành có quyền chỉnh sửa; hoặc tạo một dashboard mới.
2. Chọn **Add visualization / Add panel**, hoặc chỉnh sửa một panel đã có.
3. Chọn visualization **Time series** để hiển thị numeric series theo thời gian.
4. Đặt tên panel, ví dụ **Checkout: HTTP 5xx và ERROR logs**.

Nếu một panel cũ đã có query cần giữ nguyên, ghi nhận data source và nội dung query trước khi đổi sang Mixed.

### Bước 2 — Chọn data source Mixed

1. Trong panel editor, tìm trường **Data source**.
2. Chọn tùy chọn đặc biệt **Mixed** (đôi khi hiển thị **-- Mixed --** hoặc ở nhóm built-in data sources).
3. Sau khi chọn, mỗi hàng query có thể cấu hình **data source riêng**.
4. Kiểm tra Query A đã có bộ chọn data source; nếu hệ thống yêu cầu thêm query trước, dùng **Add query**.

**Điểm thường nhầm:** Chọn data source Prometheus ở cấp panel rồi thêm Query B **chưa chắc** làm được query Loki. Hãy xác nhận panel đang ở chế độ **Mixed** và từng hàng query chọn backend tương ứng.

### Bước 3 — Cấu hình Query A bằng Prometheus

1. Ở **Query A**, chọn data source **Prometheus**.
2. Chọn chế độ **Code** nếu muốn nhập PromQL trực tiếp.
3. Dán truy vấn ở mục 4.2 và chạy query/refresh preview.
4. Kiểm tra kết quả là numeric time series và không có lỗi cú pháp.
5. Đặt tên series/legend là **HTTP 5xx/s** nếu giao diện hỗ trợ legend riêng từng query; nếu không, dùng display name override hoặc tên trường thích hợp.

Trong môi trường chưa có metric ví dụ, chỉnh đúng tên metric/labels ngay tại Query A. Mở rộng time range không giúp khi metric vốn không tồn tại.

### Bước 4 — Thêm Query B bằng Loki

1. Chọn **Add query** để thêm **Query B**.
2. Ở **Query B**, chọn data source **Loki**.
3. Dùng chế độ nhập LogQL (Code nếu có) và dán truy vấn ở mục 4.3.
4. Đảm bảo chọn kết quả/trình chỉnh sửa theo dạng **metric / time series** nếu phiên bản UI phân biệt log query và metric query.
5. Chạy truy vấn và đặt tên chuỗi **ERROR log lines/s**.

Nếu Query B trả các **dòng log văn bản** thay vì **giá trị số theo thời gian**, hãy sửa thành một LogQL metric query sử dụng **rate** hoặc **count_over_time** rồi chạy lại.

### Bước 5 — Kiểm tra biểu đồ và chuẩn hóa trình bày

Trong preview, cần nhìn thấy hai series A và B, khi cả hai có dữ liệu. Kiểm tra:

| Thuộc tính panel | Thiết lập gợi ý | Lý do |
|---|---|---|
| Visualization | **Time series** | So sánh xu hướng theo trục thời gian |
| Panel title | **Checkout: HTTP 5xx và ERROR logs** | Nêu rõ hai loại tín hiệu |
| Time range | **Last 1 hour** hoặc bao trùm incident | Cùng ngữ cảnh thời gian |
| Query A legend | **HTTP 5xx/s** | Không nhầm với số dòng log |
| Query B legend | **ERROR log lines/s** | Thể hiện đúng đơn vị |
| Unit | **events/s** nếu có đơn vị thích hợp, hoặc unit chung không gây hiểu nhầm | Cả hai là tốc độ nhưng khác loại sự kiện |
| Axis | Dùng trục phù hợp, có thể chọn trục trái/phải cho series nếu chênh nhiều bậc | Tránh đường nhỏ bị ép sát 0 |
| Missing data | Hiển thị gaps/No data rõ ràng, tránh tự biến thành 0 | Tránh suy luận sai |
| Legend | Hiển thị ít nhất tên hai series | Người xem biết mỗi đường thuộc backend nào |

Nếu dữ liệu quá chênh lệch, có thể dùng **hai trục Y** được ghi rõ nhãn hoặc tách thành hai panel. Trục kép hữu ích về khả năng nhìn nhưng có thể khiến hai đường trông “khớp” do thang đo độc lập; không dùng làm bằng chứng nhân quả.

### Bước 6 — Apply, Save và mở lại

1. Chọn **Apply** hoặc hành động tương đương để đưa thay đổi panel về dashboard.
2. Chọn **Save dashboard** và xác nhận lưu vào folder hợp lệ.
3. Rời dashboard, tìm lại trong **Dashboards** hoặc mở URL dashboard vừa lưu.
4. Tải lại trang trình duyệt.
5. Mở panel editor và xác minh **Query A còn Prometheus; Query B còn Loki; các biểu thức và tiêu đề vẫn đúng**.

**Apply** chỉ chốt phần chỉnh panel trong phiên dashboard; **Save dashboard** mới lưu cấu hình dashboard. Khi thay đổi query, legend, transformation hoặc data source, cần Save lại.

## 6. Đọc biểu đồ Mixed đúng cách

Giả sử dashboard trả các giá trị minh họa sau (không phải dữ liệu hệ thống thật):

| Thời điểm | Query A: 5xx/s | Query B: ERROR log lines/s | Giả thuyết ban đầu |
|---|---:|---:|---|
| 10:00 | 0,02 | 0,01 | Ít lỗi được ghi nhận |
| 10:10 | 0,30 | 1,20 | Cả hai tín hiệu cùng tăng |
| 10:20 | 0,25 | 0,05 | Lỗi HTTP vẫn cao, log ERROR giảm |
| 10:30 | 0,02 | 0,02 | Các chỉ số gần mức ban đầu |

Từ đó có thể nói: “Có thời điểm cả 5xx và log ERROR tăng; sau đó hai đường thay đổi khác nhau”. **Chưa đủ** để nói “mỗi request lỗi sinh bốn dòng log” hoặc “Loki ghi thiếu log” khi chưa kiểm tra cách instrumentation, retry, log level, thời điểm ingestion và nhãn lọc.

### 6.1. Nếu cả hai đường cùng tăng

Kiểm tra mốc deployment, lưu lượng, phụ thuộc và log cụ thể. Sự trùng thời điểm là dấu hiệu tìm hiểu tiếp, **không phải chứng minh log ERROR gây ra HTTP 5xx**.

### 6.2. Nếu chỉ 5xx tăng

Khả năng cần kiểm tra: ứng dụng không log các đường lỗi đó, log bị lọc theo level khác, lỗi phát sinh ở gateway, Loki ingestion lag hoặc query Loki không khớp nhãn.

### 6.3. Nếu chỉ log ERROR tăng

Khả năng: ứng dụng ghi lỗi đã được xử lý để request vẫn trả 2xx, background job lỗi, một request ghi nhiều log, hoặc query chọn cả các luồng không liên quan. Lúc này hãy mở **Explore → Loki** để xem nội dung log.

### 6.4. Nếu một đường có No data

Không vội hiểu là “không có lỗi”. **No data** có thể do không có series trong khoảng thời gian, dữ liệu hết retention, filter sai, query lỗi hoặc thiếu quyền. Cần kiểm tra query gốc độc lập và so sánh time range.

## 7. Mixed và transformations: làm được gì, giới hạn gì?

**Mixed đưa các query từ nhiều backend vào cùng panel.** Sau khi queries trả dữ liệu, **transformations** của Grafana có thể áp dụng lên các data frames đã nhận. Đây là hai khái niệm khác nhau.

### 7.1. Trường hợp không cần transformation

Với Query A và B trả các numeric time series, **Time series** thường có thể vẽ trực tiếp cả hai. Không cần ép kết quả vào một bảng hay join chỉ để đặt hai đường lên cùng trục thời gian.

Sử dụng legend hoặc field override để phân biệt tên series trước khi cân nhắc transformation.

### 7.2. Khi transformation có ích

| Nhu cầu | Transformation/cấu hình có thể xem xét | Cần kiểm tra |
|---|---|---|
| Đổi tên các field/query hiển thị trong Table | **Organize fields**, **Rename** hoặc display name override | Tên không khiến mất ý nghĩa đơn vị |
| Chỉ giữ các field cần thiết | **Filter fields by name** | Không vô ý ẩn query cần so sánh |
| Tính toán từ các field số tương thích | **Add field from calculation** | Đơn vị và độ hạt của phép tính |
| Đặt dữ liệu từ nhiều query vào bảng chung | **Join by field**, **Merge** khi phù hợp với frame | Khóa ghép, timestamp và hàng thiếu |
| Chuyển đổi dạng dữ liệu để trực quan hóa | Transformation phù hợp với từng frame | Visualization đích hiểu kiểu đầu ra |

Tên transformation cụ thể và cách xử lý data frames có thể khác theo phiên bản/plugin Grafana.

### 7.3. Vì sao join theo thời gian cần thận trọng?

Giả sử Prometheus trả mẫu tại **10:00:00, 10:00:15, 10:00:30**, Loki trả tại **10:00:05, 10:00:20, 10:00:35**. Một phép join đòi hỏi timestamp **trùng chính xác** có thể tạo nhiều ô rỗng dù hai chuỗi đều có dữ liệu.

Ngay cả khi cùng timestamp, hai series khác bản chất:

- Prometheus đếm request HTTP 5xx, có thể có nhiều labels.
- Loki đếm dòng log ERROR, cũng có thể có nhiều labels.
- Một dòng log không ánh xạ một-một tới một request lỗi.

Nếu cần so sánh thống kê nghiêm túc, cần làm rõ **phép chuẩn hóa thời gian**, cách chọn nhóm nhãn, định nghĩa sự kiện và giới hạn dữ liệu. Transformations xử lý ở tầng kết quả panel **không tạo ra khóa quan hệ hay bảo đảm quan hệ nhân quả**.

### 7.4. Đừng dùng Mixed để thay thế một hệ thống phân tích xuyên nguồn

Phép tính trên nhiều series khối lượng lớn thường cần chuẩn hóa ở pipeline hoặc hệ thống phân tích được thiết kế cho nhu cầu đó. Panel transformations có chi phí xử lý, phụ thuộc dữ liệu query đã trả về và không nhất thiết hỗ trợ đầy đủ các phép join phức tạp.

## 8. Có nên thêm Tempo vào panel Mixed?

Grafana và Tempo có thể hỗ trợ truy vấn traces bằng **TraceQL** trong Explore hoặc các giao diện tích hợp. Tuy nhiên, **trace của một request** thường chứa tập span, quan hệ cha–con và thời lượng riêng; dữ liệu dạng đó **không tự trở thành một numeric time series** để đặt lên panel Time series cùng Prometheus/Loki.

Phân biệt ba nhu cầu:

1. **Xem một trace cụ thể**: mở Tempo trace view từ Explore, data link, exemplar hoặc một trường **trace_id** trong log.
2. **Xem số liệu tổng hợp rút từ traces**: khi môi trường và phiên bản Tempo hỗ trợ tạo/truy vấn **trace-derived metrics** hoặc TraceQL metrics, có thể cân nhắc hiển thị dữ liệu numeric phù hợp; cần kiểm tra tính năng và kiểu kết quả thực tế.
3. **Khám phá quan hệ metrics → logs → traces**: nên thiết kế **liên kết tín hiệu** có cùng service, time range và trace ID thay vì ép dữ liệu không cùng kiểu vào một biểu đồ.

~~~mermaid
flowchart TD
    A["Panel Mixed<br/>5xx/s + ERROR logs/s"] --> B{"Cần biết request nào lỗi?"}
    B -- "Không" --> C["Tiếp tục theo dõi xu hướng"]
    B -- "Có" --> D["Explore Loki<br/>lọc service, khoảng thời gian"]
    D --> E{"Log có trace_id?"}
    E -- "Có" --> F["Mở trace Tempo<br/>xem các span"]
    E -- "Không" --> G["Kiểm tra log context<br/>hoặc trace sampling"]
    F --> H["Đối chiếu dependency / thời lượng"]
    G --> H
~~~

**Tóm lại ở đây:** Mixed phù hợp khi các query trả dữ liệu **tương thích với visualization**. Việc cùng dùng Grafana không có nghĩa mọi nguồn trả về cùng schema.

## 9. Variables, khoảng thời gian và hiệu năng

### 9.1. Dùng một variable cho nhiều backend

Giả sử cả Prometheus và Loki đều có nhãn **service** với các giá trị giống nhau. Tạo variable **service** trong dashboard và dùng:

**Prometheus:**

~~~promql
sum(
  rate(http_requests_total{
    service=~"$service",
    status=~"5.."
  }[5m])
)
~~~

**Loki:**

~~~logql
sum(
  rate({service=~"$service"} | json | level="error" [5m])
)
~~~

Khi variable hỗ trợ Multi-value hoặc All, toán tử regex **=~** thường là lựa chọn phù hợp với cách Grafana nội suy danh sách lựa chọn ở hai ngôn ngữ truy vấn. Cần thử dữ liệu thực tế và kiểm tra variable có được escape/nội suy đúng không. Nếu Prometheus và Loki dùng tên nhãn khác nhau (ví dụ **app** và **service_name**), phải ánh xạ từng query cho đúng; Mixed **không tự chuẩn hóa labels**.

Một variable lấy danh sách giá trị từ Prometheus **không bảo đảm** mọi giá trị đều tồn tại trong Loki; trường hợp chỉ một nguồn có dữ liệu là hoàn toàn có thể xảy ra.

### 9.2. Chọn cửa sổ phù hợp

- **Last 15 minutes** hợp với triage gần thời gian thực, nhưng nguồn ingest chậm có thể chưa đồng bộ.
- **Last 1 hour** cho thấy xu hướng trong một sự cố ngắn.
- Khoảng cố định **từ lúc trước incident tới sau incident** giúp đánh giá trước/sau.
- Cửa sổ rate **[5m]** là độ dài tính tốc độ, không phải toàn bộ time range của dashboard.

Time range và rate window cần được ghi rõ khi người khác dùng biểu đồ để ra quyết định.

### 9.3. Hạn chế chi phí truy vấn

- Chỉ lấy các nhãn phục vụ câu hỏi đang điều tra; dùng bộ lọc stream Loki đủ cụ thể như **service, env, namespace** nếu có.
- Tránh regex quá rộng hoặc **Include All** trên môi trường có nhiều logs.
- Dùng metric aggregation sớm nếu chỉ cần tổng; nhưng giữ panel breakdown riêng khi cần khoanh vùng.
- Kiểm tra interval, time range và số query trước khi nhân bản panel.
- Nếu một query chậm, panel Mixed có thể cho trải nghiệm tải không đồng đều; mở từng query trong Explore/Query inspector để xác định nguồn gây chậm.
- Giữ quyền truy vấn theo đúng phạm vi môi trường; panel Mixed không vượt qua được quyền truy cập nguồn.

## 10. Kiểm tra và khắc phục lỗi

### 10.1. Checklist chẩn đoán theo query

Khi panel không hiển thị như mong đợi:

1. Mở **panel editor**, xác nhận **Mixed** còn đang được chọn.
2. Xác nhận **Query A → Prometheus**, **Query B → Loki**; không chỉ dựa vào tên query.
3. Thử chạy query A riêng trong **Explore Prometheus**.
4. Thử chạy query B riêng trong **Explore Loki**, bắt đầu từ stream selector để xác minh có log và parser khớp.
5. Kiểm tra cả hai trong cùng time range và filters.
6. Xem **Query inspector** hoặc thông báo lỗi trong panel khi cần phân biệt lỗi mạng, lỗi cú pháp và No data.
7. Kiểm tra visualization đang là **Time series**, truy vấn Loki trả **numeric series**, và không có transformation/override làm ẩn field.
8. Sửa, **Apply**, **Save dashboard**, rồi tải lại trang để xác minh cấu hình.

### 10.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy **Mixed** | Nhầm menu cấp dashboard với panel, khác giao diện/phiên bản | Tìm trong bộ chọn **Data source** của panel editor |
| Chỉ có Prometheus, không chọn được Loki ở Query B | Panel chưa ở chế độ Mixed | Chọn **Mixed**, sau đó chọn data source từng query |
| Query A báo lỗi | Metric/label không tồn tại, PromQL sai, thiếu quyền | Thử query trong Explore Prometheus và kiểm tra tên thực |
| Query B No data | Loki không có stream, parser JSON không khớp, level khác | Thử selector **{service="checkout"}**, xem log mẫu, sửa filter |
| Query B trả log text thay vì đường số | Đang dùng truy vấn log, chưa dùng LogQL metric | Dùng **rate** hoặc **count_over_time** với range phù hợp |
| Hai đường có vẻ tăng cùng lúc nhưng giá trị rất khác | Log lines và HTTP 5xx requests là hai loại sự kiện khác nhau | Hiển thị legend/đơn vị đúng và đọc theo xu hướng, không đòi giá trị bằng nhau |
| Một đường mất khi áp dụng transformation | Filter fields, join không có khóa chung hoặc kiểu dữ liệu khác | Tắt thử transformation và xem frame gốc từng query |
| Mất điểm hoặc đường lệch thời gian | Khác interval, ingestion lag, thiếu dữ liệu, clock lệch | Kiểm tra timestamp, rate window, time range và trạng thái ingestion |
| Loki query quá chậm | Stream filter quá rộng, time range lớn, quá nhiều series | Thu hẹp nhãn/time range; điều chỉnh query và interval |
| Dashboard mở lại nhưng Mixed mất | Thay đổi chưa được Save hoặc lưu nhầm dashboard | Save sau Apply; mở đúng URL/folder và kiểm tra hai data sources |
| Chỉ người tạo xem được một đường | Quyền data source hoặc folder khác nhau | Kiểm tra quyền truy cập của người xem đối với cả Prometheus và Loki |
| Panel có kết quả nhưng thông tin khó hiểu | Thiếu legend, trục hoặc đơn vị ghi không rõ | Đặt lại title, legend, unit và chú thích nguồn |

### 10.3. Phân biệt No data, 0 và lỗi query

- **0**: nguồn trả về series có giá trị bằng 0; trong cửa sổ đo không ghi nhận sự kiện phù hợp hoặc giá trị đã về 0.
- **No data**: truy vấn không trả series hợp lệ trong ngữ cảnh đã chọn; chưa đủ cơ sở khẳng định không có lỗi.
- **Query error**: truy vấn thất bại (cú pháp, quyền, kết nối, timeout…), cần sửa trước khi diễn giải số liệu.
- **Partial success**: một query có dữ liệu và query kia lỗi/No data; đừng để đường còn lại khiến người xem tưởng cả hai nguồn đều khỏe.

## 11. Kịch bản vận hành: log và metric bất đồng

Một sự cố giả định bắt đầu lúc **14:05**, đúng lúc ứng dụng checkout được triển khai phiên bản mới:

| Khoảng thời gian | Prometheus HTTP 5xx/s | Loki ERROR log lines/s | Câu hỏi điều tra |
|---|---:|---:|---|
| 13:50–14:00 | Gần 0 | Gần 0 | Mức nền trước deploy thế nào? |
| 14:05–14:10 | Tăng rõ | Gần 0 | Log bị lọc sai, mất log hay lỗi phát sinh trước ứng dụng? |
| 14:10–14:20 | Tiếp tục cao | Tăng nhanh | Có độ trễ ingestion hay một thay đổi khác? |
| 14:20–14:30 | Giảm | Còn cao | Log retry kéo dài, backlog hay cửa sổ đo khác nhau? |

Kỹ sư có thể triển khai trình tự:

1. **Xác minh dữ liệu:** Query A có thực sự chỉ đếm 5xx checkout? Query B có lọc đúng service, environment và level?
2. **Kiểm tra thời gian:** Cả hai series có dùng cùng 5 phút rolling window? Loki có ingestion lag hay timestamp không chuẩn?
3. **Mở log cụ thể:** Tìm ERROR theo khoảng 14:05–14:20, xem request_id/trace_id nếu có.
4. **Đối chiếu traces:** Mở Tempo với trace_id liên quan để xác định span chậm/lỗi, và kiểm tra hệ thống phụ thuộc.
5. **Kiểm chứng giả thuyết:** So sánh với deploy, quy tắc log và trạng thái ghi nhận request; nếu cần, chọn phạm vi hẹp hơn theo route/region.
6. **Đánh giá phục hồi:** Sau biện pháp xử lý, kiểm tra xu hướng các metrics và logs cùng với trải nghiệm người dùng.

**Không được kết luận** “log tăng làm phát sinh 5xx” chỉ vì hai đường gần nhau. Kết luận về nguyên nhân cần thêm bằng chứng từ dữ liệu request, traces, mã hoặc thử nghiệm phù hợp.

## 12. Bài thực hành củng cố

### Bài A — Tạo panel Mixed tối thiểu

**Yêu cầu:** Trong dashboard thực hành có quyền sửa, tạo **một Time series panel** với:

- Data source ở cấp panel: **Mixed**.
- Query A: **Prometheus**, PromQL đo 5xx/s.
- Query B: **Loki**, LogQL metric đo ERROR log lines/s.
- Hai legend rõ ràng; cùng time range; cửa sổ rate được ghi trong phần mô tả hoặc tài liệu.
- Panel được **Apply, Save và mở lại** mà vẫn có đúng hai query gắn hai backend.

**Tiêu chí đạt:** Khi vào lại panel editor, Query A và B vẫn trỏ tới đúng data sources, cú pháp hợp lệ và dữ liệu hiển thị phù hợp với nguồn đã cấu hình. Nếu môi trường không có traffic lỗi, hai đường có thể gần 0; cần phân biệt với No data.

### Bài B — Thay đổi bộ lọc

Nếu hệ thống có nhiều service, thử variable **service** và xác minh lựa chọn của variable được áp dụng vào **cả hai backend**. Ghi lại trường hợp hai backend dùng nhãn khác nhau hoặc một nguồn thiếu dữ liệu. Không chỉnh label/metric của hệ thống thật chỉ để phù hợp bài lab.

### Bài C — Quyết định có nên dùng Mixed không

Chọn cách triển khai cho mỗi tình huống:

1. Muốn so sánh request rate từ Prometheus với error log rate từ Loki trong một biểu đồ.
2. Muốn hiển thị một bảng log text Loki bên cạnh biểu đồ CPU Prometheus.
3. Muốn bấm từ một log có trace_id sang Tempo để đọc waterfall của request.
4. Muốn vẽ p95 latency và tỷ lệ lỗi đều có sẵn trong cùng một Prometheus.

**Gợi ý:** (1) Mixed; (2) hai panel; (3) data link/correlation đến trace view; (4) nhiều query cùng nguồn Prometheus, chưa cần Mixed.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Mixed có phải là một data source mới lưu bản sao của dữ liệu Prometheus và Loki không?

**Câu 2.** Vì sao query Loki trả về các dòng log text thường không thể đặt trực tiếp thành một đường số trong Time series?

**Câu 3.** Hai đường HTTP 5xx/s và ERROR log lines/s đều tăng từ 14:00. Bạn có thể tính chính xác tỷ lệ request lỗi bằng cách chia chúng cho nhau không?

**Câu 4.** Một query có dữ liệu, query còn lại báo No data. Cần kiểm tra ít nhất những yếu tố nào?

**Câu 5.** Khi cần điều tra từng trace trong Tempo, có nên ép nguyên trace vào cùng Time series panel Mixed không?

### Đáp án gợi ý

1. **Không.** Mixed chỉ cho phép **mỗi query trong panel chọn một data source riêng**.
2. Vì Time series cần **numeric time series**; dùng LogQL metric query như **rate** để chuyển log events thành tốc độ theo thời gian.
3. **Không.** Một request 5xx không đồng nhất với một dòng ERROR; hai tập sự kiện có thể khác nhau về số lượng và điều kiện lọc.
4. Kiểm tra data source thực tế của từng query, cú pháp, nhãn lọc, time range, retention, ingestion, quyền truy cập và query inspector.
5. **Không nhất thiết.** Thường nên mở Tempo trace view hoặc Explore từ log/metric bằng trace ID; chỉ vẽ trực tiếp khi backend thực sự trả kết quả số thích hợp cho visualization.

## 14. Checklist trước khi bàn giao dashboard Mixed

- [ ] Tôi xác định được lý do **hai series cần chung panel**.
- [ ] Tôi đã chọn **Mixed** và cấu hình data source **riêng cho từng query**.
- [ ] Query Prometheus và Loki chạy độc lập được trong Explore.
- [ ] Hai query trả dữ liệu phù hợp với **Time series**, gồm cả LogQL metric query.
- [ ] Tôi đặt legend để phân biệt **HTTP 5xx/s** với **ERROR log lines/s**.
- [ ] Tôi xác nhận time range, rate window, timestamps và đơn vị có ý nghĩa khi so sánh.
- [ ] Tôi hiểu Mixed **không tự join** và không chứng minh quan hệ nhân quả.
- [ ] Tôi xử lý tình huống **No data**, **0** và lỗi query khác nhau.
- [ ] Tôi không ép log text hoặc trace waterfall vào visualization không tương thích.
- [ ] Tôi đã lưu dashboard, mở lại và kiểm tra query A/B còn đúng backend.
- [ ] Người cần dùng dashboard có quyền truy cập dữ liệu từ **cả hai nguồn**.
- [ ] Khi cần điều tra sâu, tôi có đường chuyển từ metrics đến logs và traces đúng ngữ cảnh.

## 15. Ghi nhớ

**Mixed** phù hợp nhất khi **một panel phải chạy nhiều truy vấn trên những backend khác nhau** và trả về các **kiểu dữ liệu có thể trực quan hóa cùng nhau**, ví dụ numeric series từ **Prometheus** và LogQL metric series từ **Loki**. Chọn Mixed, gắn data source cho từng query, kiểm tra cú pháp/kết quả riêng, thống nhất thời gian và đơn vị, rồi lưu panel trong dashboard.

Việc đặt hai đường trên cùng biểu đồ giúp **phát hiện sự trùng hoặc lệch xu hướng**, nhưng không tự tạo phép ghép dữ liệu hay chứng minh nguyên nhân. Khi câu hỏi chuyển sang **log cụ thể hoặc trace cụ thể trong Tempo**, hãy dùng Explore và liên kết tín hiệu; khi cần join phức tạp, cần xác minh khóa, độ hạt và khả năng xử lý của tầng dữ liệu phù hợp.
