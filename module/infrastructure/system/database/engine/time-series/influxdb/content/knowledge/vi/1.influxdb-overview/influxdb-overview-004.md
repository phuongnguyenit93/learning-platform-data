# Luồng dữ liệu từ thu thập đến lưu trữ, xử lý và trực quan hóa

> **Chương:** Tổng quan InfluxDB  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Bối cảnh:** InfluxDB dùng để tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics hệ thống, cảm biến và sự kiện. Bài này đi theo một điểm dữ liệu từ nơi phát sinh đến dashboard và cảnh báo, đồng thời chỉ rõ điểm khác biệt giữa InfluxDB 1.x, 2.x và 3 Core/Enterprise.

## 1. Mục tiêu và bức tranh tổng thể

Sau bài học, người học có thể:

- Mô tả đường đi **nguồn dữ liệu → thu thập → chuẩn hóa → ghi → lưu trữ → truy vấn/xử lý → trực quan hóa/cảnh báo**, cùng các điểm có thể gây mất dữ liệu.
- Phân biệt **measurement/table, tag, field, timestamp**, quyết định dữ liệu nào cần làm nhãn lọc và dữ liệu nào là giá trị đo.
- Chọn đúng cách ghi, mô hình lưu trữ và ngôn ngữ truy vấn cho phiên bản InfluxDB đang vận hành.
- Cấu hình ví dụ **Telegraf → InfluxDB OSS 2.x** và hiểu cách chuyển output sang **InfluxDB 3 Core**.
- Thiết kế retention, downsampling, dashboard, cảnh báo và các chỉ số theo dõi độ tin cậy của pipeline.

Một bản ghi nhiệt độ được đo lúc 10:00 không tự trở thành đường biểu diễn trên dashboard. Cảm biến phải tạo sự kiện đo; gateway hoặc agent phải đọc nó; dữ liệu cần được đổi về một định dạng hợp lệ; InfluxDB phải chấp nhận, lưu và trả lời truy vấn; cuối cùng công cụ biểu đồ mới vẽ được. Mỗi bước có độ trễ, định dạng đầu vào và cơ chế xử lý lỗi riêng.

~~~mermaid
flowchart LR
    A["Nguồn: cảm biến, ứng dụng, máy chủ"] --> B["Gateway / MQTT / HTTP / exporter"]
    B --> C["Telegraf: input plugins"]
    C --> D["Parse, lọc, gắn tags, timestamp"]
    D --> E["Telegraf output / client HTTP API"]
    E --> F["InfluxDB: bucket (v2) hoặc database (v3)"]
    F --> G["Truy vấn: Flux (v2), SQL/InfluxQL (v3)"]
    G --> H["Dashboard: InfluxDB UI / Grafana"]
    G --> I["Rule đánh giá ngưỡng và thiếu dữ liệu"]
    I --> J["Thông báo: email / webhook / on-call"]
    F --> K["Lưu giữ, tổng hợp, xóa dữ liệu hết hạn"]
    K --> G
~~~

Sơ đồ là **luồng logic**. Không phải hệ thống nào cũng cần MQTT, Telegraf hay một bước xử lý riêng. Ứng dụng có thể ghi trực tiếp qua client library/HTTP API. Kafka hoặc hàng đợi có thể nằm giữa nguồn và agent khi cần chống đột biến tải hoặc phát lại, nhưng InfluxDB không mặc nhiên cung cấp hàng đợi bền vững cho mọi nguồn dữ liệu.

| Chặng | Dữ liệu đi vào | Kết quả đi ra | Điều cần quan sát |
| --- | --- | --- | --- |
| Phát sinh | Nhiệt độ, CPU usage, sự kiện ứng dụng | Giá trị và thời điểm đo | Sai đồng hồ, thiếu mẫu, sai đơn vị |
| Thu thập | MQTT, HTTP, hệ điều hành, logs | Metric do agent nhận | Mất kết nối, agent quá tải, sai định dạng |
| Chuẩn hóa | Metric thô | Measurement, tags, fields, timestamp chuẩn | Thay đổi kiểu field, thiếu tag, nhầm đơn vị |
| Ghi | Line protocol theo lô | Phản hồi HTTP 2xx hoặc lỗi | 4xx, 429, 5xx, retry, buffer đầy |
| Lưu trữ | Các điểm được ghi | Dữ liệu có thể truy vấn theo thời gian | Retention, dung lượng, độ trễ hiển thị |
| Truy vấn/xử lý | Raw series | Lọc, tổng hợp theo cửa sổ, rollup | Quét quá nhiều series, nhóm sai, dữ liệu đến muộn |
| Hiển thị/cảnh báo | Kết quả truy vấn | Biểu đồ, trạng thái, thông báo | Trễ refresh, ngưỡng nhiễu, thiếu dữ liệu |

## 2. Mô hình dữ liệu xuyên suốt pipeline

### 2.1. Một điểm dữ liệu được biểu diễn như thế nào?

InfluxDB nhận dữ liệu ở định dạng **line protocol**. Ví dụ dưới đây là một bản ghi minh họa có timestamp cố định:

~~~text
environment,site=plant-a,device=s-17 temperature_c=26.4,humidity_pct=64.2,ok=true 1735689600000000000
~~~

Dấu phẩy đầu tiên phân tách tên measurement với các tags; dấu cách đầu tiên phân tách tag set với field set; dấu cách cuối cùng phân tách fields với timestamp. Mốc **1735689600000000000** là **2025-01-01 00:00:00 UTC** ở độ chính xác nano giây (ns).

| Thành phần | Trong ví dụ | Vai trò |
| --- | --- | --- |
| Measurement (v1/v2), table (v3) | **environment** | Nhóm dữ liệu cùng ý nghĩa: phép đo môi trường |
| Tag | **site=plant-a**, **device=s-17** | Nhãn dạng chuỗi giúp lọc, nhóm và xác định series |
| Field | **temperature_c=26.4**, **humidity_pct=64.2**, **ok=true** | Giá trị quan sát, dùng để tính toán hoặc biểu diễn |
| Timestamp | **1735689600000000000** | **Thời điểm xảy ra phép đo**, lưu trữ và truy vấn theo trục thời gian |

Đối với line protocol:

- Field số thực viết như **26.4**, số nguyên có hậu tố **i** (ví dụ **count=7i**), boolean viết **true/false**, chuỗi field đặt trong dấu nháy kép (ví dụ **state="running"**).
- Tags luôn là giá trị chuỗi; không đặt dấu nháy kép quanh tag như thể đó là field string. Tên/tag chứa dấu cách, dấu phẩy hoặc dấu bằng cần escape đúng quy tắc line protocol.
- Timestamp có thể bỏ qua: lúc đó hệ thống nhận dữ liệu sẽ gán thời gian hiện tại. Đây là cách tiện để thử nghiệm nhanh nhưng có thể làm mất **event time** thực tế khi dữ liệu bị chuyển tiếp trễ.
- Khi gửi timestamp dưới dạng số nguyên, phải ghi rõ **precision** phù hợp ở API ghi. Độ chính xác mặc định của endpoint v2 là **ns**; endpoint native v3 có cơ chế suy đoán nhưng cấu hình tường minh vẫn an toàn hơn.

**Đặt tag hay field?** Với cảm biến nhiệt độ, **site** và **device** thường là tags vì cần vẽ từng khu vực hoặc lọc thiết bị. **temperature_c** và **humidity_pct** là fields vì sẽ dùng trong AVG, MAX, MIN. **event_id**, request ID hoặc một chuỗi gần như duy nhất ở mỗi mẫu không nên tùy tiện biến thành tag trong v1/v2 vì làm bùng nổ số lượng series. Với InfluxDB 3, tổ chức lưu trữ khác nhưng vẫn phải cân nhắc số cột, kích thước chuỗi và chi phí truy vấn.

### 2.2. Event time, ingest time và thời gian hiển thị

Một sensor đo nhiệt độ lúc **10:00:00**, gateway bị ngắt mạng và chuyển mẫu lúc **10:02:30**. Nếu payload có timestamp chuẩn của sensor, điểm đó nằm trên biểu đồ tại **10:00:00**; nếu bỏ timestamp, nó có thể xuất hiện tại thời điểm hệ thống nhận. Tình huống này ảnh hưởng trực tiếp đến cảnh báo và số liệu thống kê theo cửa sổ thời gian.

Trong triển khai thực tế, hãy đồng bộ đồng hồ bằng NTP hoặc cơ chế tương đương, thống nhất UTC khi ghi, chỉ chuyển múi giờ tại giao diện hiển thị. Theo dõi thời gian từ lúc đo đến lúc InfluxDB có thể trả dữ liệu để phát hiện nghẽn pipeline. Khi triển khai xử lý theo cửa sổ, cần định nghĩa **cho phép đến muộn bao lâu**, trước khi xem một cửa sổ là hoàn chỉnh.

### 2.3. Điểm trùng không phải luôn là sự kiện mới

Một point trong line protocol được nhận diện theo measurement/table, tập tags và timestamp. Đẩy nhiều lần cùng danh tính có thể làm hợp nhất fields; cách xử lý xung đột của field trùng tùy sản phẩm. Đặc biệt, **InfluxDB 3 Core không bảo đảm thao tác ghi đè cùng điểm có kết quả xác định**. Vì vậy không được coi việc ghi lại cùng timestamp là một phép cập nhật trạng thái có thứ tự. Với log sự kiện hoặc trạng thái thay đổi, thiết kế **append-only**, timestamp riêng cho sự kiện và cơ chế phát hiện trùng ở hệ thống nguồn nếu cần.

## 3. Ba thế hệ InfluxDB: chọn đúng đường ghi và truy vấn

Tên gọi “InfluxDB” có nhiều phiên bản và sản phẩm cloud. Cần xác định **sản phẩm đang chạy** trước khi copy cấu hình hoặc câu lệnh.

| Khía cạnh | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| Không gian dữ liệu chính | Database + retention policy | Organization + bucket | Database chứa các table |
| Đối tượng dữ liệu time series | Measurement, tags, fields, time | Measurement, tags, fields, time | Table, tags, fields, time |
| Cách ghi phổ biến | Endpoint **/write**, client v1, Telegraf **outputs.influxdb** | Endpoint **/api/v2/write**, token, org/bucket, Telegraf **outputs.influxdb_v2** | Native **/api/v3/write_lp**, Telegraf **outputs.influxdb_v3**; hỗ trợ endpoint tương thích v1/v2 |
| Truy vấn cần ưu tiên | **InfluxQL** | **Flux** với các bucket/task; InfluxQL qua khả năng tương thích phù hợp | **SQL** hoặc **InfluxQL**; **không hỗ trợ Flux** trong 3 Core |
| Xử lý định kỳ | Continuous Queries (CQ), hoặc thành phần như Kapacitor | **Tasks** chạy Flux | Processing Engine plugins / tiến trình ngoài, tùy sản phẩm và nhu cầu |
| Lưu trữ điển hình | Engine TSM | Engine TSM (OSS v2) | Write buffer, WAL, Parquet trên object storage; kiến trúc truy vấn cột |

**Không đồng nhất các sản phẩm cloud:** InfluxDB Cloud (TSM), Cloud Serverless, Cloud Dedicated và InfluxDB 3 Core không có toàn bộ chức năng giống nhau. Chẳng hạn một sản phẩm cloud có thể liệt kê Flux trong khả năng truy vấn, trong khi **InfluxDB 3 Core không hỗ trợ Flux**. Nếu hướng dẫn dự án nhắc đến **bucket** nhưng server thực tế chạy InfluxDB 3 Core, hãy đọc tài liệu về **v2 compatibility API**; tên tham số “bucket” ở endpoint tương thích map sang **database** v3, không biến v3 thành sản phẩm v2.

**Lưu ý cho 3 Core:** truy vấn trên InfluxDB 3 Core có giới hạn khoảng thời gian được truy xuất hiệu quả, mặc định khoảng **72 giờ cho một truy vấn** tùy giới hạn file/cấu hình. Đây là **giới hạn phạm vi truy vấn**, không phải mặc nhiên chỉ lưu được 72 giờ dữ liệu và không đồng nghĩa retention là 72 giờ. Phân tích lịch sử dài hạn cần thiết kế rollup, chia truy vấn hoặc chọn sản phẩm/kiến trúc phù hợp.

## 4. Thu thập dữ liệu: từ cảm biến tới Telegraf

### 4.1. Chọn cách đưa dữ liệu vào

- **Metrics máy chủ:** Telegraf có thể lấy dữ liệu từ plugin hệ điều hành (CPU, RAM, disk, network); hoặc ứng dụng xuất metrics ở một HTTP endpoint.
- **Cảm biến IoT:** Thiết bị/gateway phát MQTT, Telegraf dùng **inputs.mqtt_consumer** đăng ký topic, parse payload rồi gửi InfluxDB.
- **Metrics ứng dụng:** SDK hoặc service tự tạo line protocol và ghi HTTP API; Telegraf không bắt buộc.
- **Sự kiện nghiệp vụ:** Xác định xem mục tiêu là đo theo thời gian hay lưu đầy đủ thông tin giao dịch. InfluxDB phù hợp để tổng hợp/sắp theo thời gian nhưng không thay thế hệ thống giao dịch có yêu cầu quan hệ và cập nhật phức tạp.

Telegraf có kiến trúc **input → parser → processors/aggregators (nếu cấu hình) → output**. Input có thể hoạt động theo chu kỳ (poll CPU mỗi 10 giây) hoặc theo sự kiện (MQTT consumer lắng nghe liên tục). Processor lọc hoặc chuyển đổi dữ liệu, aggregator gom các mẫu theo khoảng thời gian, còn output gom lô ghi. Telegraf không tự biến mọi payload JSON thành tags và fields hợp lý nếu chưa chỉ định định dạng parser hoặc quy tắc ánh xạ.

### 4.2. Thực hành: MQTT → Telegraf → InfluxDB OSS 2.x

**Môi trường giả định:** đã có InfluxDB OSS 2.x tại **http://127.0.0.1:8086**, organization **plant-ops**, token có quyền ghi, MQTT broker tại **127.0.0.1:1883**, Telegraf và (nếu muốn gửi mẫu thử) công cụ **mosquitto_pub**. Ví dụ này dành **riêng cho 2.x**. Người học có thể thay địa chỉ và tên thực tế.

**Bước 1 — Tạo bucket nhận dữ liệu thô.** Tạo bằng giao diện InfluxDB, hoặc CLI đã đăng nhập:

~~~bash
influx bucket create --name env_raw --org plant-ops --retention 168h
~~~

Lệnh trên đặt retention **7 ngày**, nên dữ liệu cũ hơn 7 ngày không còn nằm trong cửa sổ lưu giữ của bucket. Bucket và organization cần tồn tại/có quyền đúng; không dùng lệnh này trên 3 Core.

**Bước 2 — Cấu hình Telegraf** (ví dụ nội dung **telegraf.conf**):

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  omit_hostname = true

[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/environment"]
  qos = 1
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "env_raw"
~~~

Giải thích:

1. **inputs.mqtt_consumer** lắng nghe topic **factory/+/environment**; dấu **+** của MQTT khớp đúng một cấp topic. Payload phải là **line protocol**, bởi **data_format = "influx"**.
2. **outputs.influxdb_v2** kết nối đến API của InfluxDB OSS 2.x. Token nên được truyền qua biến môi trường hoặc secret store, không đặt thẳng trong repository.
3. **flush_interval**, **metric_batch_size**, **metric_buffer_limit** giúp cân bằng số request và mức đệm khi ghi. Buffer có giới hạn; nếu đích lỗi đủ lâu, bộ đệm có thể đầy và mất metric. QoS MQTT hỗ trợ xác nhận giao nhận theo mức cấu hình, nhưng không tự tạo ra đảm bảo “exactly once” từ đầu đến cuối pipeline.
4. Plugin MQTT là **service input**: tham số **interval** của agent không khiến MQTT chỉ lắng nghe mỗi 10 giây, và chạy **telegraf --test** có thể không quan sát được message đến sau; hãy chạy agent thực và phát một message để kiểm chứng.

**Bước 3 — Cấp token và chạy agent.** Ví dụ trên Bash:

~~~bash
export INFLUX_TOKEN='THAY_BANG_TOKEN_CO_QUYEN_WRITE'
telegraf --config telegraf.conf
~~~

Trong PowerShell có thể đặt biến môi trường bằng **$env:INFLUX_TOKEN = "..."** trước khi chạy Telegraf. Tên biến phải đúng với tham chiếu trong cấu hình.

**Bước 4 — Phát thử một phép đo ở thời điểm hiện tại:**

~~~bash
mosquitto_pub -h 127.0.0.1 -t factory/line-1/environment \
  -m 'environment,site=plant-a,device=s-17 temperature_c=26.4,humidity_pct=64.2,ok=true'
~~~

Message không có timestamp nên thời gian sẽ được gán khi được parse/nhận. Khi triển khai sensor thật, **nên chuyển cả timestamp xảy ra phép đo** do thiết bị/gateway đáng tin cậy cung cấp. Lệnh phát thử giả định broker không cần credential; nếu có xác thực/TLS, cấu hình thêm ở cả publisher và Telegraf.

**Bước 5 — Kiểm chứng một điểm đã chạy hết pipeline.** Mở giao diện Data Explorer của OSS 2.x, chọn bucket **env_raw** và lọc measurement **environment**. Có thể chạy Flux ở mục 6 để xem trung bình nhiệt độ. Nếu không có dữ liệu, kiểm tra kết nối MQTT, log Telegraf, quyền token, đúng bucket, thời gian dashboard, rồi mới phân tích câu truy vấn.

### 4.3. Nếu đích là InfluxDB 3 Core

Với **Telegraf phiên bản 1.38 trở lên**, plugin native **outputs.influxdb_v3** ghi qua endpoint v3. Tạo database trước (ví dụ retention 30 ngày) và thay **toàn bộ output 2.x** bằng output v3 như sau:

~~~bash
influxdb3 create database --retention-period 30d plant_env
~~~

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "$INFLUX_TOKEN"
  database = "plant_env"
~~~

Input MQTT vẫn có thể dùng cấu hình cũ. Lệnh CLI giả định kết nối, quyền admin và cấu hình token cho InfluxDB 3 Core đã được thiết lập. **Không dùng organization/bucket như trường native v3.** Với Telegraf cũ hơn, tài liệu v3 Core còn hỗ trợ **outputs.influxdb_v2** qua compatibility endpoint: sử dụng **organization = ""**, **bucket = "plant_env"**, URL cổng **8181**, token v3. Đó là **API tương thích**, không phải cấu hình native v3.

## 5. Ghi và lưu trữ: điều gì xảy ra sau HTTP request?

### 5.1. Chu trình ghi

Theo khái niệm, client gom nhiều dòng line protocol thành batch và gửi tới write API. Server kiểm tra token, cú pháp, kiểu dữ liệu, timestamp, quy tắc schema và quyền ghi. Khi được chấp nhận, bản ghi sẽ xuất hiện trong đường lưu trữ và thành dữ liệu truy vấn được. Phản hồi thành công cần được hiểu theo **cam kết của sản phẩm và endpoint**, không mặc nhiên có nghĩa dashboard vừa refresh hoặc mọi bản sao đã lập tức quan sát thấy dữ liệu.

Tại **InfluxDB 3 Core**, dữ liệu được kiểm tra và đi qua **write buffer**, **write-ahead log (WAL)**, vùng dữ liệu truy vấn được, rồi được ghi ra các file **Parquet** trong object storage. WAL và các bước đồng bộ liên quan đến độ bền dữ liệu; option ghi không đợi đồng bộ (ví dụ **no_sync**) có thể giảm độ trễ nhưng làm tăng rủi ro mất dữ liệu nếu server gặp sự cố. Kiến trúc này khác với engine TSM của OSS 1.x/2.x.

### 5.2. Retention và downsampling là hai quyết định khác nhau

**Retention** trả lời: “Giữ dữ liệu này bao lâu?”. **Downsampling** trả lời: “Ở độ phân giải nào vẫn đủ hữu ích?”. Ví dụ dữ liệu nhiệt độ phát mỗi 10 giây cần độ phân giải gốc cho cảnh báo hiện tại nhưng dashboard thống kê quý có thể chỉ cần **trung bình, min, max mỗi 5 phút**.

Một chính sách minh họa:

| Lớp dữ liệu | Độ phân giải | Thời gian lưu gợi ý | Dùng cho |
| --- | --- | --- | --- |
| **env_raw** | Mỗi 10 giây | 7 ngày | Điều tra sự cố, xem spike, cảnh báo gần thời gian thực |
| **env_5m** | Trung bình + min/max mỗi 5 phút | 90 ngày | Dashboard vận hành, so sánh theo ca/ngày |
| **env_daily** | Tổng hợp theo ngày | 1–2 năm nếu nghiệp vụ yêu cầu | Xu hướng dài hạn, hoạch định năng lực |

Các con số là **ví dụ thiết kế**, cần thay bằng yêu cầu truy vết, chi phí, quy định lưu trữ và tần suất sử dụng. Nếu chỉ giữ trung bình, một đỉnh nhiệt độ bất thường ngắn có thể bị che lấp; nên giữ thêm **max** hoặc số mẫu vượt ngưỡng.

Trong **InfluxDB OSS 2.x**, tạo bucket riêng cho raw và rollup với retention tương ứng; dùng **Flux Tasks** hoặc tiến trình ngoài để tính và ghi tổng hợp trước khi raw hết hạn. Trong **InfluxDB 1.x**, kết hợp retention policies và **Continuous Queries**. Trong **InfluxDB 3 Core**, cấu hình retention khi tạo database, còn bước tổng hợp có thể dùng SQL, Processing Engine plugin hoặc job ngoài theo khả năng bản triển khai. Lưu ý việc 3 Core hỗ trợ SQL **không có nghĩa** nó chạy Flux Tasks của 2.x.

### 5.3. Ước lượng tải trước khi chọn tài nguyên

Với **500 cảm biến**, mỗi cảm biến gửi **1 point mỗi 10 giây**:

- Tốc độ đầu vào trung bình: **500 / 10 = 50 points/giây**.
- Trong một ngày: **50 × 86.400 = 4.320.000 points/ngày**.
- Trong 30 ngày: **129.600.000 points** trước khi xét retention, nén, fields, tags và chỉ mục.

Số points **không phải** phép tính trực tiếp ra số GB: kích thước còn tùy field count, phân bố tag, dữ liệu chuỗi, compression, số file và sản phẩm InfluxDB. Dùng kết quả này để dự kiến batch, buffer, dung lượng, nhịp downsampling và thử tải thực tế. Lưu ý 500 cảm biến phát đồng thời vào đầu mỗi phút có tải đỉnh khác với 500 cảm biến phân bố đều trên toàn thời gian.

## 6. Truy vấn và xử lý: mỗi phiên bản một cú pháp

Cùng một yêu cầu nghiệp vụ: **vẽ nhiệt độ trung bình theo cửa sổ 5 phút, tách theo thiết bị trong nhà máy plant-a, cho 1 giờ gần nhất**. Các câu lệnh dưới đây giả định dữ liệu đang được đẩy liên tục như ví dụ MQTT ở mục 4; nếu chỉ ghi bản mẫu có timestamp năm 2025, truy vấn “1 giờ gần nhất” sẽ không thấy bản mẫu lịch sử đó.

### 6.1. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "env_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "plant-a"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temperature_5m")
~~~

Flux biểu diễn dữ liệu theo các bảng có cột **_time**, **_measurement**, **_field**, **_value** và tags. Lệnh **filter** chọn đúng phép đo và field. **aggregateWindow** tạo các cửa sổ 5 phút rồi tính mean; các bảng/series được phân nhóm theo tag có trong group key, vì vậy dữ liệu của các **device** khác nhau được giữ tách biệt theo cấu trúc series thông thường. Nếu cần group/pivot cụ thể cho dashboard, kiểm tra group key và cấu trúc bảng trả về.

Khi cần lưu kết quả dài hạn, có thể biến một truy vấn tổng hợp thành **Flux Task** ghi sang bucket rollup thông qua **to()**. Phải thiết kế thời gian chạy, khoảng tổng hợp, trường hợp mẫu đến muộn và khả năng chạy lặp; chỉ mở rộng lệnh **range(start: -task.every)** mà không kiểm tra offset có thể khiến cửa sổ chưa hoàn chỉnh.

### 6.2. InfluxDB 3 Core — SQL

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS time,
  device,
  AVG(temperature_c) AS temp_avg_c
FROM environment
WHERE time >= NOW() - INTERVAL '1 hour'
  AND site = 'plant-a'
GROUP BY 1, device
ORDER BY time, device;
~~~

Đây là cú pháp SQL dùng trên **InfluxDB 3 Core**, chọn database **plant_env** trong công cụ kết nối hoặc CLI. Hàm **DATE_BIN** đưa timestamp vào các khoảng 5 phút; **GROUP BY 1, device** gom theo cột thời gian đã chuyển đổi và thiết bị; **AVG** cho ra một điểm tổng hợp của mỗi nhóm. Với CLI có thể chạy theo dạng:

~~~bash
influxdb3 query --database plant_env --language sql \
  "SELECT time, device, temperature_c FROM environment WHERE time >= NOW() - INTERVAL '1 hour' LIMIT 20"
~~~

Lệnh CLI trên giả định server/credential được cấu hình hoặc truyền qua biến môi trường và dùng kết quả ngắn để xác minh dữ liệu gốc trước khi xây dashboard. Đừng mang nguyên pipeline Flux của 2.x sang 3 Core: **Flux không được hỗ trợ trong 3 Core**.

### 6.3. InfluxDB 1.x — InfluxQL

Trong database **plant** đã được chọn, câu truy vấn tương đương:

~~~sql
SELECT MEAN("temperature_c") AS "temp_avg_c"
FROM "environment"
WHERE time >= now() - 1h
  AND "site" = 'plant-a'
GROUP BY time(5m), "device"
fill(none);
~~~

Ở v1.x, điều kiện thời gian và phép **GROUP BY time(5m)** được viết bằng InfluxQL. Nếu truy cập InfluxQL từ sản phẩm mới hơn qua lớp compatibility, cần kiểm tra cách map tên database và retention policy trước.

### 6.4. Phân biệt các kiểu xử lý

| Kiểu xử lý | Diễn ra ở đâu | Ví dụ | Cạm bẫy |
| --- | --- | --- | --- |
| **Tại nguồn/ingest** | Gateway, Telegraf parser/processor | Đổi °F → °C, chuẩn hóa tên tag, loại mẫu vô nghĩa | Mất raw không thể phục hồi nếu loại quá sớm |
| **Khi truy vấn (on demand)** | Flux/SQL/InfluxQL | AVG 5 phút, lọc site, tìm MAX | Quét quá nhiều điểm nếu thiếu time range |
| **Theo lịch/ghi rollup** | CQ v1, Task v2, plugin/job ở v3 | Ghi dữ liệu tổng hợp sang lớp lưu trữ dài hạn | Trễ dữ liệu, chạy lặp, cửa sổ chưa hoàn thành |
| **Cảnh báo** | Check/rule engine hoặc Grafana | MAX nhiệt độ vượt 32°C, thiếu heartbeat | Báo động giả nếu chỉ dùng một mẫu hay hiểu “không có dữ liệu” là “OK” |

Với bộ đếm tăng dần (request count, bytes sent), phải tính **rate/increase** phù hợp, không coi AVG của giá trị tích lũy là số yêu cầu mỗi giây. Với gauge như nhiệt độ hoặc CPU usage, trung bình theo cửa sổ thường có ý nghĩa nhưng cần thêm MIN/MAX nếu quan tâm điểm cực trị.

## 7. Trực quan hóa: biến câu truy vấn thành hành động

Một dashboard vận hành có thể gồm:

1. **Time series nhiệt độ theo thiết bị:** trục X là thời gian, trục Y là °C, mỗi đường là một **device**; dùng AVG mỗi 5 phút cho trang tổng quan và raw khi phóng to điều tra.
2. **Stat nhiệt độ gần nhất:** hiển thị giá trị mới nhất theo site, kèm timestamp mẫu; tránh báo “hiện tại” khi thiết bị đã im lặng 2 giờ.
3. **Số thiết bị đang gửi dữ liệu:** đếm thiết bị có điểm đo trong cửa sổ gần đây; cảnh báo lỗi nguồn sẽ khó thấy nếu dashboard chỉ biểu diễn thiết bị còn hoạt động.
4. **Đồ thị MAX và số lần vượt ngưỡng:** giúp thấy sự kiện bị che khuất bởi đường trung bình.

**InfluxDB OSS 2.x** có giao diện khám phá và dashboard của sản phẩm; có thể kết nối **Grafana** bằng data source InfluxDB với cấu hình phù hợp cho Flux. Với **InfluxDB 3 Core**, Grafana có thể truy vấn qua **SQL/InfluxQL**; cần chọn đúng loại sản phẩm, URL/cổng, database và thông tin xác thực của plugin Grafana. Khả năng SQL phụ thuộc phiên bản Grafana/data source đang dùng, vì vậy nên kiểm tra tài liệu của cả hai bên.

Một luồng hiển thị điển hình là: chọn data source → kiểm chứng query có hàng trả về → khai báo cột thời gian và giá trị → chia series theo **device** → chọn khoảng thời gian và refresh → thiết lập đơn vị °C → đối chiếu với raw point. Không sửa dữ liệu gốc chỉ để “làm đẹp” biểu đồ; ghi rõ trong panel khi đang dùng trung bình, max hay giá trị gần nhất.

## 8. Cảnh báo: dùng cùng dòng dữ liệu nhưng tiêu chí khác dashboard

Giả sử nhiệt độ an toàn dưới **32°C**. Dashboard có thể dùng AVG 5 phút để ít nhiễu, trong khi cảnh báo nên đánh giá **MAX hoặc mẫu gần nhất** trên cửa sổ ngắn, ví dụ “nhiệt độ vượt 32°C liên tục hoặc nhiều lần trong 3 phút”. Một cảnh báo riêng theo dõi **thiếu dữ liệu**: thiết bị **s-17** không có mẫu nào trong 2 phút dù bình thường gửi mỗi 10 giây. Ngưỡng, thời gian xác nhận và quy tắc phục hồi cần được xác định theo hệ thống vật lý thực tế.

- **InfluxDB OSS 2.x:** dùng **Checks** (threshold, deadman), **Notification Rules** và notification endpoints, hoặc dùng Grafana Alerting. Check đánh giá điều kiện và tạo trạng thái; notification rule quyết định gửi thông báo dựa trên trạng thái đó.
- **InfluxDB 1.x:** có thể dùng công cụ giám sát/alerting như Kapacitor hoặc Grafana, tùy kiến trúc cài đặt.
- **InfluxDB 3 Core:** dùng **Grafana Alerting**, Processing Engine plugin hoặc worker riêng tùy môi trường. Không tìm chức năng Flux Check/Task của OSS v2 trong v3 Core.

Một cảnh báo vận hành hữu ích cần đủ thông tin: **site**, **device**, giá trị và đơn vị, ngưỡng, thời gian đo cuối, thời gian rule đánh giá, link dashboard, người/nhóm nhận. Theo dõi cả **nguồn không gửi dữ liệu** và **pipeline không ghi được**; nếu chỉ cảnh báo khi có điểm nhiệt độ mới, mất kết nối sẽ khiến hệ thống im lặng đúng lúc cần báo động.

## 9. Độ tin cậy, hiệu năng và bảo mật xuyên suốt đường dữ liệu

### 9.1. Kiểm soát khả năng mất mẫu

- Ghi rõ kỳ vọng tốc độ nguồn, ví dụ mỗi sensor phải có khoảng **6 điểm/phút**. Đếm số điểm thực tế theo site/device để phát hiện thiếu mẫu.
- Khi InfluxDB trả **401/403**, xem lại token/quyền; **400** thường gợi ý payload, schema hoặc precision; **429/5xx** cần cơ chế retry/backoff có giới hạn và theo dõi buffer. Không retry vô hạn mọi lỗi 4xx vì có thể đẩy lại payload sai liên tục.
- Sử dụng batching và nén theo khả năng client/output; đồng thời bảo đảm buffer có giới hạn, đo được số metric bị drop. Nếu yêu cầu không mất dữ liệu khi mất mạng kéo dài, cân nhắc **hàng đợi bền vững ở gateway/broker** thay vì chỉ dựa vào bộ đệm RAM của agent.
- Khi khôi phục hoặc replay, cẩn thận **điểm trùng** và dữ liệu đến muộn. Tránh cùng đo một sensor rồi tự tạo hai timestamp khác nhau chỉ vì retry; cách này có thể khiến biểu đồ/aggregate đếm đôi.

### 9.2. Kiểm soát chi phí truy vấn và lưu trữ

- Luôn giới hạn **time range**, lọc measurement/table và tags liên quan trước khi dựng biểu đồ.
- Tránh biến request ID, UUID ngẫu nhiên, timestamp viết thành chuỗi tag hoặc đường dẫn đầy đủ không ổn định thành tags ở hệ thống v1/v2; series cardinality quá cao tốn bộ nhớ và index.
- Giữ schema dễ hiểu: một đơn vị đo nhất quán cho mỗi field, không lúc viết float lúc viết string vào cùng field; dùng tên rõ như **temperature_c**, **humidity_pct**.
- Thiết kế downsampling trước khi dữ liệu raw hết hạn. Chọn MAX/percentile phù hợp nếu SLA cần bắt được đỉnh ngắn.
- Dùng TLS và token quyền tối thiểu; tránh hardcode credential trong config commit công khai. Với nhiều tổ chức/site, tách quyền đọc và ghi theo nhu cầu sản phẩm.

### 9.3. Checklist kiểm tra khi dashboard rỗng

| Hiện tượng | Điểm kiểm tra đầu tiên | Cách xác minh |
| --- | --- | --- |
| MQTT có message nhưng không có metric | Topic đăng ký, MQTT credential, **data_format** | Xem payload và log input Telegraf |
| Agent thu được nhưng ghi lỗi 401/403 | Token, organization/bucket hoặc database | Xem mã lỗi và quyền ghi đúng phiên bản |
| Ghi thành công nhưng query không thấy | Time range, timestamp precision, retention | Truy vấn raw với phạm vi thời gian đúng |
| Query có kết quả nhưng chart trống | Kiểu cột time, chọn field, biến tag, định dạng data source | Thử query trả về thời gian + giá trị đơn giản |
| Thiết bị hiện tại nhưng giá trị đã cũ | Source ngắt hoặc backlog | So thời điểm mẫu mới nhất với hiện tại |
| Mức nhiệt độ trung bình có vẻ “thấp” | Đang dùng AVG thay cho MAX | So các point raw với MAX cùng cửa sổ |
| Truy vấn chậm/tiêu tốn tài nguyên | Time range rộng, group theo tag quá nhiều giá trị | Giới hạn thời gian, dùng rollup, giảm cardinality |
| Dữ liệu lịch sử v3 Core không đọc qua một query dài | Giới hạn phạm vi query của Core | Chia khoảng nhỏ hơn hoặc dùng giải pháp lịch sử phù hợp |

Nếu dashboard và alert khác kết quả, hãy so **cùng source, cùng field, cùng tag filter, cùng time zone, cùng cửa sổ và cùng hàm tổng hợp** trước khi kết luận dữ liệu sai.

## 10. Thiết kế tham chiếu cho hệ thống cảm biến thực tế

Giả sử nhà máy có **3 khu vực, 500 cảm biến**, gửi nhiệt độ và độ ẩm mỗi 10 giây. Mỗi gateway phát line protocol qua MQTT; Telegraf subscribe topic theo khu vực, parse message và batch-write InfluxDB. Nhóm vận hành cần thấy nhiệt độ gần nhất, đồ thị 24 giờ, MAX theo ca, mất kết nối thiết bị và lịch sử 90 ngày.

Một phương án triển khai hợp lý:

1. **Tại nguồn:** đồng bộ đồng hồ, gán timestamp tại thời điểm đo, thống nhất **temperature_c** và **humidity_pct**. Chọn tags như **site** và **device** để lọc.
2. **Tại ingest:** xác thực broker, ghi log lỗi parse, buffer hữu hạn và đo tỉ lệ drop/retry. Theo dõi độ trễ sự kiện từ sensor đến dữ liệu có thể query.
3. **Tại storage:** lưu raw 7 ngày, tạo rollup 5 phút có AVG/MIN/MAX cho 90 ngày; tổ chức bucket/database theo đúng phiên bản.
4. **Tại query:** dashboard nhanh sử dụng lớp rollup khi xem dài hạn; panel điều tra sự cố dùng raw gần đây. Dùng Flux trên 2.x; SQL hoặc InfluxQL trên 3 Core.
5. **Tại alert:** cảnh báo nhiệt độ cao có thời gian xác nhận, cảnh báo mất heartbeat và cảnh báo lỗi ingest. Kiểm tra được mọi thông báo bằng dữ liệu nguồn và timestamp.

Điểm then chốt là **thiết kế toàn bộ đường dữ liệu theo mục tiêu nghiệp vụ**. Lưu thành công một point chỉ là một mắt xích: nếu timestamp sai, lọc nhầm tag, downsample mất đỉnh hoặc alert không nhận biết thiếu dữ liệu, kết quả cuối vẫn không đáng tin dù InfluxDB đang chạy khỏe.

## 11. Tài liệu đối chiếu theo phiên bản

Các trang sau là tài liệu chính thức để đối chiếu cú pháp trước khi triển khai thực tế:

- [Nhận biết phiên bản và sản phẩm InfluxDB](https://docs.influxdata.com/platform/identify-version/)
- [Line protocol của InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
- [Telegraf MQTT Consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/)
- [Cấu hình Telegraf cho InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/write-data/no-code/use-telegraf/manual-config/)
- [Cấu hình Telegraf cho InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/)
- [InfluxDB OSS 2.x: Tasks và xử lý dữ liệu](https://docs.influxdata.com/influxdb/v2/process-data/)
- [InfluxDB OSS 2.x: Checks và Notifications](https://docs.influxdata.com/influxdb/v2/monitor-alert/)
- [InfluxDB 3 Core: SQL và DATE_BIN](https://docs.influxdata.com/influxdb3/core/query-data/sql/)
- [InfluxDB 3 Core: cơ chế ghi, WAL, Parquet](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/)
- [InfluxDB 3 Core: retention và giới hạn](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/)
- [InfluxDB 3 Core: trực quan hóa bằng Grafana](https://docs.influxdata.com/influxdb3/core/visualize-data/grafana/)

> **Ghi nhớ khi vận hành:** Luôn xác định rõ phiên bản InfluxDB, chọn đúng API và ngôn ngữ truy vấn; kiểm chứng dữ liệu từ thời điểm đo đến dashboard; coi retention, downsampling và alert là một phần của thiết kế ingestion, không phải công việc bổ sung sau khi hệ thống đã ghi dữ liệu.
