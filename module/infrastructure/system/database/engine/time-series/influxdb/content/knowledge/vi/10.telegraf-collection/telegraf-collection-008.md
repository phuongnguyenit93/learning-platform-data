# Cấu hình chu kỳ thu thập, chu kỳ gửi, batch và buffer

> **Chương:** Thu thập với Telegraf  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Điều chỉnh lịch thu thập của input plugins, lịch flush của output plugins, kích thước batch và dung lượng buffer để cân bằng độ trễ, throughput, tài nguyên agent và khả năng chịu gián đoạn khi gửi metrics, cảm biến và sự kiện vào InfluxDB. Ví dụ output phân biệt InfluxDB OSS 2.x và InfluxDB 3 Core.

## 1. Bài toán: thu thập nhanh không đồng nghĩa gửi nhanh

Một cụm 300 máy chủ chạy Telegraf, mỗi máy thu thập CPU và memory theo chu kỳ 10 giây. Nếu mọi agent đều thu thập đúng cùng một thời điểm và gửi request cùng lúc, InfluxDB có thể nhận các đợt tải tăng vọt. Nếu đặt chu kỳ flush quá dài, dữ liệu lên dashboard chậm. Nếu batch quá nhỏ, số request tăng; nếu buffer quá nhỏ, một đợt mất kết nối có thể làm rơi metrics đang chờ. Nếu buffer quá lớn, chính Telegraf lại tiêu thụ nhiều RAM hoặc dung lượng đĩa.

Để điều chỉnh đúng, cần tách bốn cơ chế:

1. **Collection interval:** input polling plugin lấy dữ liệu bao lâu một lần.
2. **Flush interval:** output plugin đẩy dữ liệu đang chờ đi bao lâu một lần.
3. **Metric batch size:** tối đa bao nhiêu Telegraf metrics trong một lần ghi của output.
4. **Metric buffer limit / buffer strategy:** giữ bao nhiêu metrics chưa ghi thành công và giữ chúng ở RAM hay trên đĩa.

Các cơ chế này liên quan nhau nhưng **không phải một timer duy nhất**. Input có thể thu thập mỗi 5 giây trong khi output flush mỗi 10 giây; một batch có thể được gửi sớm khi đầy trước thời điểm flush; một output bị lỗi có thể có buffer riêng đang tăng dù output khác vẫn hoạt động.

Sau bài học, người học có thể:

- Cấu hình **interval**, **round_interval**, **collection_jitter**, **collection_offset**.
- Phân biệt **flush_interval**, **flush_jitter** và các tùy chọn flush riêng từng output.
- Ước lượng tốc độ sinh metrics, thời gian đầy batch và khoảng thời gian buffer chịu được khi đích ngừng nhận.
- Chọn **metric_batch_size**, **metric_buffer_limit** theo tải, độ trễ và giới hạn RAM/đĩa.
- Hiểu khác biệt giữa buffer **memory** và **disk**, biết rủi ro khi buffer đầy hoặc ổ đĩa hết dung lượng.
- Kiểm tra cấu hình bằng **telegraf --test**, kiểm thử đường ghi bằng chế độ chạy một lần và xác minh dữ liệu ở InfluxDB.
- Giải thích vì sao cùng cấu hình agent có thể cần điều chỉnh khác nhau giữa host đơn lẻ, fleet nhiều agent và input sự kiện.

## 2. Nhìn toàn bộ đường đi của một metric

~~~mermaid
flowchart LR
    A["Input plugins<br/>interval / collection jitter"] --> B["Telegraf metrics"]
    B --> C["Processors / aggregators<br/>(tùy chọn)"]
    C --> D["Buffer riêng của từng output"]
    D --> E["Output plugin<br/>batch size / flush interval"]
    E --> F["InfluxDB endpoint"]
    E -->|Ghi lỗi| D
~~~

**Input plugin** thu thập hoặc tiếp nhận dữ liệu. Polling input chạy theo collection interval; service input phát metric khi dữ liệu đến, ví dụ message hoặc event. Processor/aggregator có thể biến đổi hay gom dữ liệu. Sau đó, mỗi output có **buffer riêng**, áp dụng filter của chính output và gửi batch đến đích.

| Thành phần | Điều khiển | Câu hỏi vận hành |
| --- | --- | --- |
| Input scheduling | **interval**, **round_interval**, **collection_jitter**, **collection_offset** | Dữ liệu được lấy lúc nào và các agent có dồn cùng thời điểm không? |
| Output scheduling | **flush_interval**, **flush_jitter** | Dữ liệu chờ tối đa bao lâu trước khi được gửi? |
| Batch | **metric_batch_size** | Mỗi lần ghi chứa tối đa bao nhiêu metrics? |
| Buffer | **metric_buffer_limit**, **buffer_strategy**, **buffer_directory** | Đích ngừng nhận thì agent giữ được bao nhiêu dữ liệu và ở đâu? |
| Plugin override | Tùy chọn chung ở từng input/output | Một plugin cụ thể có lịch khác lịch toàn agent không? |

Một **Telegraf metric** là một đối tượng dữ liệu gồm measurement, tags, fields và timestamp. Một metric có thể chứa nhiều field; vì vậy hai field trong cùng metric **không tự động được tính thành hai metrics** khi sizing batch/buffer. Đây là điểm cần nắm trước khi nhân số cảm biến với số field.

## 3. Chu kỳ thu thập: input lấy dữ liệu lúc nào?

### 3.1. Interval: nhịp polling mặc định

Trong phần cấu hình agent, **interval** đặt chu kỳ mặc định cho các input plugin dạng polling. Ví dụ:

~~~toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]
~~~

Telegraf yêu cầu hai input trên thu thập theo nhịp 10 giây, trừ khi một input được cấu hình override. **Interval** ngắn làm dữ liệu mới nhanh hơn nhưng tăng số lần gọi hệ điều hành/API, số metrics và tải ghi. **Interval** dài giảm overhead nhưng có thể bỏ lỡ biến động ngắn hoặc làm dashboard kém mượt.

Một số plugin hỗ trợ **interval** riêng:

~~~toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.disk]]
  interval = "60s"
~~~

Ở đây CPU lấy mẫu theo lịch toàn cục 10 giây, còn disk được kiểm tra mỗi 60 giây. Tùy chọn chung của input cho phép override; hãy xác nhận plugin cụ thể hỗ trợ và ý nghĩa thu thập của nó. Không phải mọi input đều là polling input.

### 3.2. Round interval: căn thời điểm theo ranh giới đồng hồ

Khi bật **round_interval = true**, Telegraf căn lịch thu thập theo bội số của **interval**. Với **interval = "10s"**, các lần thu thập được căn theo mốc giây **:00, :10, :20, :30...** thay vì bắt đầu lệch theo thời điểm process vừa khởi động.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
~~~

Lợi ích:

- Metrics từ nhiều host có mốc lịch gần nhau, thuận tiện so sánh.
- Dễ dự đoán thời điểm polling và đối chiếu với log.
- Giảm sự trôi lịch do agent được khởi động ở các thời điểm khác nhau.

Cần nhớ: căn lịch không đồng nghĩa mọi host sẽ được phân tán tải. Nếu hàng trăm agent cùng dùng **round_interval = true** và không có jitter, chúng có thể đồng loạt gọi API/ghi dữ liệu tại ranh giới 10 giây.

### 3.3. Collection jitter: ngẫu nhiên hóa thời điểm polling

**collection_jitter** thêm một khoảng trễ ngẫu nhiên trước khi input thu thập, giúp tránh nhiều agent hoặc plugin cùng truy vấn tài nguyên ở một thời điểm.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  collection_jitter = "2s"
~~~

Nếu lịch dự kiến là mốc **:00**, mỗi input có thể đợi một khoảng ngẫu nhiên trong cửa sổ jitter trước khi lấy dữ liệu. Jitter giảm hiện tượng **thundering herd** trên hệ thống được giám sát, API thiết bị hoặc hệ thống điều khiển.

Jitter là **độ trễ có chủ đích**, không phải tăng collection interval thành một giá trị cố định. Khi đặt quá lớn so với interval, thời điểm dữ liệu có thể phân tán đáng kể; cần đánh giá yêu cầu freshness.

Có thể override ở một input:

~~~toml
[agent]
  interval = "10s"
  collection_jitter = "2s"

[[inputs.disk]]
  interval = "60s"
  collection_jitter = "5s"
~~~

### 3.4. Collection offset: dịch lịch theo một khoảng cố định

**collection_offset** là thiết lập ở cấp agent, dịch lịch thu thập của agent theo một khoảng được cấu hình. Nó hữu ích khi muốn phân lịch các nhóm agent theo pha khác nhau thay vì để toàn fleet thu thập cùng thời điểm.

Ví dụ, một nhóm agent/host có thể được dịch lịch thu thập so với nhóm còn lại:

~~~toml
[agent]
  interval = "60s"
  collection_offset = "15s"
~~~

Ví dụ trên dịch lịch polling của agent 15 giây. Offset là lịch dịch có chủ đích; jitter là độ trễ ngẫu nhiên. Dùng offset khi muốn phân pha dự đoán được giữa các nhóm agent, jitter khi muốn làm mềm các đợt đồng bộ. Nếu cần điều chỉnh một input riêng, dùng **interval** hoặc **collection_jitter** override khi plugin hỗ trợ; không đặt **collection_offset** bên trong block input.

### 3.5. Polling input và service input không giống nhau

Polling input như CPU, memory, disk thường được gọi theo **interval**. Service input như listener nhận event/message thường phát metric khi dữ liệu đến, không chờ chu kỳ polling.

Vì vậy, **interval = "10s"** không có nghĩa mọi event của service input được gom đúng 10 giây một lần. Dữ liệu service input có thể đến liên tục; output batch/flush mới quyết định khi nào các metric đó được gửi đi.

Nếu đặt precision làm tròn timestamp cho service input, nhiều event đến trong cùng một mốc thời gian có thể bị trùng timestamp ở đích. Không nên thay đổi precision chỉ để giảm số chữ số mà chưa xem xét danh tính point.

## 4. Chu kỳ gửi: output flush lúc nào?

### 4.1. Flush interval: thời gian tối đa giữa các lần flush

**flush_interval** đặt chu kỳ mặc định để output plugin gửi các metrics đang chờ. Ví dụ:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
~~~

Với input polling 10 giây và flush 10 giây, một đợt metric thu thập có thể được gửi trong lần flush kế tiếp. **flush_interval** không điều khiển input chạy; nó điều khiển output đẩy buffer.

Telegraf có thể flush sớm hơn khi batch đã đầy. Vì vậy không nên diễn giải **flush_interval = "10s"** là mọi request luôn cách nhau chính xác 10 giây.

Với polling inputs, thường không nên đặt **flush_interval** thấp hơn collection interval nếu không có lý do cụ thể: output có thể flush nhiều batch nhỏ hoặc rỗng. Service inputs phát metric theo event arrival nên cần đánh giá theo tốc độ sự kiện thực tế thay vì chỉ so hai timer.

### 4.2. Flush jitter: phân tán thời điểm ghi

Khi nhiều agent cùng flush, InfluxDB có thể nhận một đợt write spike. **flush_jitter** thêm khoảng trễ ngẫu nhiên cho flush để làm phẳng tải.

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "5s"
~~~

Theo ví dụ tài liệu Telegraf, **flush_interval = "10s"** và **flush_jitter = "5s"** có thể làm các lần flush diễn ra trong khoảng **10–15 giây**. Jitter hữu ích với fleet có nhiều agent, nhất là khi các agent được triển khai cùng một đợt.

Đổi lại, dữ liệu có thể ở buffer lâu hơn trước khi gửi. Nếu yêu cầu cảnh báo gần thời gian thực, hãy tính cả jitter vào ngân sách độ trễ.

### 4.3. Override flush ở từng output

Mỗi output có thể dùng lịch flush riêng, độc lập với mặc định agent:

~~~toml
[agent]
  flush_interval = "10s"
  flush_jitter = "2s"

[[outputs.influxdb_v2]]
  urls = ["http://influxdb-v2:8086"]
  token = "REPLACE_WITH_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "system_metrics"

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  flush_interval = "30s"
  flush_jitter = "0s"
~~~

Output InfluxDB dùng lịch mặc định 10 giây và jitter 2 giây; output file có thể override flush thành 30 giây. Mỗi output chỉ nhận metrics vượt qua bộ lọc của output đó, và buffer của chúng được quản lý riêng.

Đừng đặt flush interval quá ngắn chỉ để dashboard “có vẻ cập nhật nhanh”: nếu input chỉ tạo dữ liệu mỗi 60 giây, flush mỗi 1 giây phần lớn thời gian chỉ tạo các lần kiểm tra buffer rỗng hoặc batch rất nhỏ.

## 5. Batch: mỗi lần gửi tối đa bao nhiêu metrics?

### 5.1. Metric batch size là giới hạn trên của một write

~~~toml
[agent]
  metric_batch_size = 1000
~~~

Telegraf gửi metrics tới output thành các batch có kích thước **không vượt quá 1.000 metrics**. Batch đầy có thể được gửi sớm hơn thời điểm flush định kỳ.

**Batch size không phải số field, số dòng cảm biến hoặc số byte cố định.** Một metric có nhiều fields vẫn là một metric trong bộ đếm của Telegraf. Kích thước byte thực tế phụ thuộc tên measurement, tags, số fields, kiểu dữ liệu và serializer.

Ví dụ:

~~~text
# Một Telegraf metric với hai fields:
environment,device=s-17 temperature_c=26.4,humidity_pct=61.2
~~~

Metric này có hai fields nhưng là một metric. Nếu 300 cảm biến mỗi cảm biến tạo một metric như vậy mỗi 10 giây, tốc độ là 30 metrics/giây, không phải 60.

### 5.2. Batch lớn và batch nhỏ

| Cấu hình | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Batch nhỏ | Độ trễ chờ batch thấp; payload mỗi request nhỏ | Nhiều request, overhead HTTP/TLS và xử lý cao hơn |
| Batch lớn | Giảm số lần gọi output, tận dụng throughput tốt | Có thể tăng độ trễ chờ đủ batch, payload/RAM lớn, retry một batch có nhiều dữ liệu |
| Batch vừa phải | Cân bằng throughput và latency | Cần đo bằng kích thước metric thực tế |

**metric_batch_size** có thể được override ở output riêng:

~~~toml
[agent]
  metric_batch_size = 1000

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_INFLUXDB3_TOKEN"
  database = "telemetry"
  metric_batch_size = 2000
~~~

Trong ví dụ, output v3 có giới hạn batch 2.000 metrics; output khác nếu có vẫn dùng mặc định 1.000. Không phải mọi output đều có cùng throughput hoặc cùng giới hạn payload; hãy đối chiếu plugin và giới hạn server/proxy.

### 5.3. Batch đầy trước hay flush timer đến trước?

Hai điều kiện thường quyết định lần gửi:

- Batch đã đủ **metric_batch_size** → output có thể gửi sớm.
- Đến **flush_interval** (cộng jitter) → output flush các metrics đang có, dù batch chưa đầy.

Với tốc độ thấp, phần lớn batch sẽ là batch nhỏ được flush theo timer. Với tốc độ cao, batch có thể đầy trước timer. Điều này giải thích vì sao tăng **metric_batch_size** không nhất thiết giảm số request trong mọi workload.

## 6. Buffer: giữ metrics khi output chưa ghi thành công

### 6.1. Mỗi output có buffer riêng

Telegraf giữ các metrics chưa ghi thành công trong buffer của từng output. Nếu output InfluxDB tạm thời không truy cập được, metrics tiếp tục tích lũy và được thử gửi ở các lần flush tiếp theo. Output file hoặc một destination khác có thể vẫn ghi thành công nếu chúng có buffer/đường kết nối riêng.

**metric_buffer_limit** đặt số metrics chưa ghi tối đa được giữ cho **mỗi output**. Khi buffer memory đầy, Telegraf loại metrics cũ nhất để nhường chỗ cho dữ liệu mới. Tăng giới hạn giúp chịu gián đoạn lâu hơn nhưng tăng mức RAM tối đa có thể cần.

~~~toml
[agent]
  metric_batch_size = 1000
  metric_buffer_limit = 10000
~~~

Với ví dụ này, một output có thể giữ tối đa 10.000 metrics chưa ghi theo cấu hình buffer. **metric_buffer_limit** không phải giới hạn tổng số metrics Telegraf thu thập trong suốt vòng đời, và cũng không phải giới hạn số points InfluxDB lưu.

Một mức khởi đầu thực tế là chọn buffer đủ chứa nhiều batch, sau đó tính theo tốc độ metrics thực và thời gian gián đoạn cần chịu. Kiểm tra cấu hình của binary đang cài trước khi áp dụng giá trị lớn trên fleet.

### 6.2. Ước lượng thời gian chịu gián đoạn

Gọi:

- \(R_{out}\): tốc độ metrics/giây đi vào một output.
- \(L\): số metrics buffer tối đa của output.
- \(T_{outage}\): thời gian lý thuyết trước khi buffer đạt giới hạn.

Công thức xấp xỉ:

\[
T_{outage} \approx \frac{L}{R_{out}}
\]

Công thức này ước lượng thời gian của buffer được giới hạn theo **số metrics**. Với disk buffer, không dùng **metric_buffer_limit** như một quota dung lượng đĩa; hãy ước lượng bytes theo kích thước metric đã serialize, tốc độ ghi và thời gian outage cần chịu, rồi chừa dung lượng dự phòng cho filesystem.

Ví dụ có 300 sensor, mỗi sensor tạo **một Telegraf metric chứa hai fields** mỗi 10 giây:

\[
R_{out} = \frac{300 \times 1}{10} = 30\ \text{metrics/giây}
\]

Với **metric_buffer_limit = 10000**:

\[
T_{outage} \approx \frac{10000}{30}
= 333.3\ \text{giây}
\approx 5.56\ \text{phút}
\]

Đây là **ước lượng lý thuyết** nếu mọi metric đều đi tới output, không có overhead hoặc burst khác. Khi vượt mức buffer memory, metrics cũ nhất có thể bị loại; không được hiểu 5,56 phút là SLA hay bảo đảm không mất dữ liệu.

Nếu cùng sensor tạo **hai metric riêng biệt** mỗi 10 giây thay vì một metric hai fields, tốc độ thành 60 metrics/giây và thời gian lý thuyết giảm còn khoảng 166,7 giây. Vì vậy phải đếm Telegraf metrics, không đếm fields.

### 6.3. Memory: buffer mặc định

**buffer_strategy = "memory"** là chế độ buffer mặc định:

- Metrics chờ nằm trong RAM.
- Nếu buffer đầy, metrics cũ nhất bị loại để nhường chỗ.
- Khi Telegraf dừng hoặc host restart, metrics còn trong RAM không còn.
- Buffer lớn hơn làm tăng mức memory tối đa có thể sử dụng.

Chế độ này đơn giản và phù hợp khi hệ thống chấp nhận mất một lượng telemetry trong outage ngắn, hoặc khi nguồn có thể tái tạo dữ liệu. Cần đặt **metric_buffer_limit** theo ngân sách RAM, không chỉ theo thời gian outage mong muốn.

### 6.4. Disk: buffer dựa trên write-ahead log

Các bản Telegraf hỗ trợ disk-backed buffer có thể cấu hình:

~~~toml
[agent]
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
~~~

Trong chế độ này, buffer của từng output được ghi xuống write-ahead log dưới **buffer_directory**; khi write thành công, các entry tương ứng được loại bỏ. Sau khi restart, Telegraf có thể tiếp tục flush dữ liệu tồn trong log trước khi xử lý metrics mới.

Các điểm cần lưu ý:

- Tài liệu Telegraf hiện mô tả disk buffer là **experimental**; xác minh trạng thái và hành vi ở phiên bản cụ thể trước khi dùng production.
- Mỗi output có thư mục con riêng trong **buffer_directory**.
- Tài liệu hiện tại nêu Telegraf **không tự giới hạn dung lượng đĩa** mà các file buffer sử dụng. Phải giám sát thư mục, filesystem quota và dung lượng còn lại.
- Không coi **metric_buffer_limit** là giới hạn dung lượng disk buffer; đặt quota/giám sát ở tầng filesystem nếu cần một mức trần.
- Disk buffer không thay thế durable queue ở nguồn và không tự tạo giao dịch exactly-once giữa output và broker.
- Khi filesystem đầy hoặc quyền ghi thư mục sai, chính buffer cũng có thể thất bại.

Chỉ bật disk strategy khi đã chọn filesystem có dung lượng và độ bền phù hợp, phân quyền thư mục, giám sát tăng trưởng, và thử nghiệm restart/recovery trên đúng phiên bản agent.

## 7. Công thức thiết kế lịch, batch và buffer

### 7.1. Tính tốc độ metrics đầu vào

Với các nhóm polling inputs:

\[
R = \sum_{i=1}^{n} \frac{M_i}{T_i}
\]

Trong đó:

- \(M_i\): số Telegraf metrics trung bình mỗi lần gather của nhóm input \(i\).
- \(T_i\): interval của nhóm input tính theo giây.
- \(R\): tổng tốc độ metrics/giây trước khi tính filter/processor/aggregator.

Nếu có service input, cộng thêm tốc độ event thực tế trung bình và burst theo thời gian; không lấy **interval** toàn agent làm mẫu số cho nguồn event.

Sau filter của output, dùng tốc độ riêng \(R_{out}\) cho output đó. Nếu một output chỉ nhận 20% metrics, buffer của nó không cần sizing theo toàn bộ R.

### 7.2. Ước lượng thời gian để batch đầy

Với batch cap \(B\) metrics và tốc độ \(R_{out}\):

\[
T_{batch} \approx \frac{B}{R_{out}}
\]

Ví dụ **metric_batch_size = 1000** và output nhận 30 metrics/giây:

\[
T_{batch} \approx \frac{1000}{30}
= 33.3\ \text{giây}
\]

Nếu flush interval là 10 giây, output sẽ flush batch chưa đầy theo timer trước khi chờ đủ 33,3 giây. Batch trung bình theo nhịp 10 giây khoảng 300 metrics (bỏ qua jitter và burst).

Nếu output nhận 500 metrics/giây, batch 1.000 có thể đầy sau khoảng 2 giây và được gửi sớm hơn timer 10 giây.

### 7.3. Độ trễ dữ liệu không chỉ là flush interval

Độ trễ tổng thể gần đúng có thể xem là:

\[
T_{visible} =
T_{collect\_wait} +
T_{processing} +
T_{buffer\_wait} +
T_{write} +
T_{query\_refresh}
\]

- **T_collect_wait:** chờ đến lần gather tiếp theo; với polling input có thể gần một interval.
- **T_processing:** thời gian processor/aggregator.
- **T_buffer_wait:** chờ batch đầy hoặc flush timer/jitter.
- **T_write:** thời gian network và InfluxDB nhận batch.
- **T_query_refresh:** thời gian panel/query cập nhật.

Không thể khẳng định dashboard luôn cập nhật trong 10 giây chỉ vì **flush_interval = "10s"**. Nếu polling interval là 60 giây, dữ liệu mới có thể chưa được thu thập trong gần một phút; nếu aggregator chờ một window, độ trễ còn dài hơn.

### 7.4. Mẫu tính toán đầy đủ

Giả định:

- 300 sensors.
- Mỗi sensor tạo 1 Telegraf metric/10 giây, mỗi metric có 2 fields.
- **metric_batch_size = 1000**.
- **flush_interval = "10s"**.
- **flush_jitter = "2s"**.
- **metric_buffer_limit = 10000**.

Kết quả:

| Đại lượng | Phép tính | Kết quả |
| --- | --- | --- |
| Metrics mỗi vòng gather | 300 × 1 | 300 |
| Tốc độ metrics | 300 / 10s | 30 metrics/s |
| Thời gian đầy batch | 1000 / 30 | 33,3s |
| Metrics mỗi flush 10s | 30 × 10 | 300 metrics |
| Khoảng flush có jitter | 10s đến tối đa khoảng 12s | Batch thường khoảng 300–360 metrics |
| Buffer chịu outage lý thuyết | 10000 / 30 | 333,3s (~5,56 phút) |

Mẫu này cho thấy batch 1.000 là **giới hạn trên** chứ không phải mục tiêu phải lấp đầy. Nếu cần giảm độ trễ, có thể giảm flush interval; nếu muốn giảm số request, có thể tăng interval/batch phù hợp, nhưng phải đánh giá thời gian chờ và payload size.

## 8. Cấu hình mẫu cho InfluxDB OSS 2.x

Giả định bucket **system_metrics** và token đã được tạo sẵn. Cấu hình dưới đây minh họa một agent thu CPU/memory, flush theo nhịp 10 giây, có jitter và buffer memory:

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  collection_jitter = "2s"

  flush_interval = "10s"
  flush_jitter = "2s"

  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "REPLACE_WITH_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "system_metrics"
~~~

Giải thích:

- CPU và memory được thu thập theo interval toàn agent.
- **round_interval** căn lịch theo ranh giới 10 giây.
- **collection_jitter** phân tán thời điểm gather.
- **flush_interval** và **flush_jitter** điều khiển lịch output.
- **metric_batch_size** đặt mức tối đa 1.000 metrics mỗi write.
- **metric_buffer_limit** giữ tối đa 10.000 metrics chưa ghi cho output theo cấu hình.
- Output **influxdb_v2** dùng URL, token, organization và bucket của OSS 2.x.

Nếu output InfluxDB cần flush nhanh hơn file log hoặc output phụ, có thể override:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "REPLACE_WITH_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "system_metrics"
  flush_interval = "5s"
  metric_batch_size = 500
~~~

Không thêm hai output cùng ghi một bucket chỉ để thử override; ví dụ thứ hai là cách cấu hình **thay thế** output ban đầu. Nếu có nhiều outputs thật, tính buffer và write rate cho từng output.

## 9. Cấu hình mẫu cho InfluxDB 3 Core

InfluxDB 3 Core dùng output plugin native **outputs.influxdb_v3**, target là database. Lịch và batch vẫn là thiết lập của Telegraf; phần endpoint/auth khác OSS 2.x:

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  collection_jitter = "2s"

  flush_interval = "10s"
  flush_jitter = "2s"

  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "REPLACE_WITH_INFLUXDB3_TOKEN"
  database = "system_metrics"
~~~

Các thông tin cần kiểm tra:

- Phiên bản Telegraf đã cài có plugin **outputs.influxdb_v3**.
- Database **system_metrics** tồn tại và token có quyền ghi.
- Endpoint/port phù hợp cấu hình Core.
- Batch size và tốc độ flush phù hợp payload, server và giới hạn network/proxy.

Nếu dùng endpoint tương thích v2, phải cấu hình output và tham số theo compatibility API; không trộn **organization/bucket** của output v2 vào native v3.

## 10. Tuning theo loại workload

### 10.1. Metrics hệ điều hành

CPU, memory, disk và network thường là polling inputs. Cấu hình interval 10–30 giây là điểm bắt đầu phổ biến trong lab; workload production cần dựa vào mục đích cảnh báo, số host, độ nhạy và chi phí ingest.

- Chọn interval đủ nhanh để phát hiện sự cố trong thời gian yêu cầu.
- Dùng **round_interval** nếu cần căn mốc giữa các host.
- Dùng **collection_jitter** để tránh mọi agent đọc hệ thống đồng thời.
- Batch có thể lớn hơn khi nhiều inputs cùng thu thập theo chu kỳ.
- Tránh tăng precision không cần thiết nếu nguồn chỉ có dữ liệu giây.

### 10.2. Cảm biến công nghiệp

Sensor có thể có nhịp đo khác nhau: nhiệt độ mỗi 10 giây, áp suất mỗi giây, trạng thái relay khi thay đổi.

- Polling input: interval theo tốc độ thay đổi và yêu cầu phát hiện.
- Event/service input: nhận theo event arrival, không bị ràng buộc bởi interval polling.
- Không làm tròn timestamp quá thô khiến hai event khác nhau va vào cùng thời điểm.
- Chọn flush interval theo độ trễ cảnh báo; batch cap theo throughput.
- Nếu gateway gửi theo burst sau khi mất mạng, phải sizing buffer và output capacity cho cả traffic bình thường lẫn burst replay.

### 10.3. Hệ thống nhiều Telegraf agents

Khi có hàng trăm/hàng nghìn agents:

- Căn lịch bằng **round_interval** nếu cần so sánh mốc thời gian.
- Thêm **collection_jitter** và **flush_jitter** để phân tán tải.
- Không triển khai tất cả agents cùng một cấu hình interval/flush không jitter rồi kỳ vọng server luôn nhận tải đều.
- Theo dõi write requests, batch size thực, HTTP latency, lỗi output và buffer occupancy.
- Thử nghiệm với một nhóm agent đại diện trước khi mở rộng toàn fleet.

### 10.4. Input chậm và output nhanh (hoặc ngược lại)

Nếu input chỉ phát 1 metric mỗi phút nhưng flush mỗi giây, output có thể gửi nhiều batch rất nhỏ. Nếu input phát 10.000 metrics/giây còn output chỉ flush 1.000 metrics mỗi 10 giây, buffer tăng nhanh và có nguy cơ đầy.

Cần cân bằng:

- Tổng tốc độ metric đầu vào.
- Tốc độ xử lý processor/aggregator.
- Throughput thực tế của output.
- Kích thước batch và flush cadence.
- Thời gian outage cần hấp thụ.

## 11. Cấu hình input/output riêng và nhiều đích

### 11.1. Mỗi input có thể có interval riêng

~~~toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.disk]]
  interval = "60s"

[[inputs.net]]
  interval = "15s"
~~~

Ba input có ba nhịp khác nhau. Tốc độ metrics tổng không thể tính bằng cách lấy số plugin chia cho global interval; cần ước lượng số metrics mỗi lần gather của từng input.

### 11.2. Mỗi output có thể có batch/flush riêng

~~~toml
[agent]
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "REPLACE_WITH_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "raw_metrics"

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  flush_interval = "30s"
  metric_batch_size = 500
~~~

Output InfluxDB nhận toàn bộ metrics phù hợp và dùng batch mặc định; output file có thể có batch/flush khác. Mỗi output có buffer riêng; nếu output file ghi thành công nhưng InfluxDB mất kết nối, buffer InfluxDB vẫn có thể tăng.

Đừng quên metric filters: **namepass**, **namedrop**, **tagpass**, **tagdrop** có thể khiến các output nhận tập metrics khác nhau. Khi tính \(R_{out}\), chỉ tính metrics thực sự đi tới output đó.

## 12. Kiểm tra cấu hình và đo hoạt động thực tế

### 12.1. Sinh file cấu hình đúng plugin

Telegraf có thể sinh file cấu hình chỉ gồm các input/output cần dùng:

~~~bash
telegraf \
  --input-filter cpu:mem \
  --output-filter influxdb_v2 \
  config > telegraf.conf
~~~

Trên Windows:

~~~powershell
.\telegraf.exe --input-filter cpu:mem --output-filter influxdb_v2 config | Out-File -Encoding utf8 telegraf.conf
~~~

Cấu hình là TOML; khi dùng PowerShell 5, chú ý encoding UTF-8 của file. Sau đó chỉnh các tham số interval, batch, buffer và thông tin target theo môi trường.

### 12.2. Test kiểm tra input, không chứng minh output đã ghi

~~~bash
telegraf --config ./telegraf.conf --test
~~~

Chế độ **--test** thu thập và in metrics ra stdout rồi thoát; đây là cách kiểm tra input/plugin và cấu trúc metric nhanh. Nó không chứng minh output InfluxDB đã nhận dữ liệu. Với mục tiêu kiểm tra đường ghi, dùng chế độ chạy một lần (**--once**) nếu phiên bản hỗ trợ và xác nhận dữ liệu ở đích bằng query.

Với service input chờ dữ liệu được đẩy vào, **--test** có thể kết thúc trước khi event đến; dùng **--test-wait** để giữ tiến trình trong khoảng chờ phù hợp khi cần kiểm tra input loại này.

~~~bash
telegraf --config ./telegraf.conf --once
~~~

Sau đó truy vấn bucket/database tương ứng trong InfluxDB. Nếu có nhiều output, xác minh từng đích; thành công của một output không đảm bảo output còn lại thành công.

### 12.3. Quan sát Telegraf và output

Bật log debug tạm thời khi chẩn đoán:

~~~toml
[agent]
  debug = true
~~~

Theo dõi các dấu hiệu:

- Gather duration và lỗi input.
- Write duration, batch flush và lỗi output.
- Số metrics bị dropped/filtered nếu plugin/phiên bản cung cấp.
- Memory/RSS của process Telegraf.
- Kích thước thư mục disk buffer nếu dùng disk.
- Độ trễ giữa timestamp metric và lúc query thấy point.

Có thể bật **inputs.internal** để thu metrics nội bộ của Telegraf theo khả năng phiên bản. Khi chạy production, chỉ giữ debug log trong thời gian cần thiết vì log quá chi tiết làm tăng I/O và dung lượng.

## 13. Những lỗi cấu hình phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Dashboard cập nhật chậm dù flush 1s | Input interval 60s hoặc aggregator giữ window | Kiểm tra lịch input và aggregator, không chỉ output |
| InfluxDB nhận write spike mỗi 10s | Nhiều agent cùng flush, thiếu jitter | Thêm collection/flush jitter và triển khai theo đợt |
| Rất nhiều HTTP requests nhỏ | Batch nhỏ, traffic thấp hoặc flush quá ngắn | Đo metrics/flush; tăng batch hoặc flush hợp lý |
| Batch không bao giờ đầy | Tốc độ input thấp hơn B/F | Bình thường; timer sẽ gửi batch nhỏ |
| Buffer đầy và mất metrics cũ | Output lỗi lâu, memory buffer đạt limit | Tăng năng lực đích, điều chỉnh buffer, cảnh báo sớm |
| Telegraf tăng RAM sau khi mất kết nối | Buffer lớn, nhiều outputs, tốc độ metric cao | Tính \(R_{out}\), \(L\), thời gian outage và số output |
| Disk buffer làm filesystem đầy | Không có giới hạn disk usage tự động | Giám sát dung lượng, quota, cảnh báo và dọn theo quy trình |
| Thời gian giữa các metrics không như mong đợi | **round_interval**, jitter, offset, input override | Xem lịch hiệu lực của từng input |
| Hai event service input bị gộp | Precision làm tròn quá thô hoặc timestamp trùng | Giữ precision phù hợp, kiểm tra point identity |
| **--test** thành công nhưng InfluxDB trống | Test mode không chứng minh output ghi | Chạy **--once**/service thật và query readback |
| Một output hoạt động, output khác lỗi | Buffer và filters độc lập theo output | Kiểm tra từng plugin, target và buffer riêng |
| TOML hợp lệ nhưng plugin không chạy | Thiếu input/output, sai plugin name hoặc config directory | Kiểm tra file hợp nhất và plugin hỗ trợ trong binary |

## 14. Checklist sizing trước khi triển khai

| Hạng mục | Cần xác định | Kết quả đầu ra |
| --- | --- | --- |
| Collection | Interval từng polling input, service input event rate | Metrics/s theo nhóm |
| Scheduling | **round_interval**, **collection_jitter**, **collection_offset** | Thời điểm gather và mức phân tán |
| Flush | **flush_interval**, **flush_jitter**, output overrides | Độ trễ tối đa dự kiến |
| Batch | **metric_batch_size** theo output | Metrics/write và payload size thực tế |
| Buffer | **metric_buffer_limit** theo output | Thời gian outage lý thuyết |
| Durability | Memory hay disk, version support | Mức mất dữ liệu có thể chấp nhận |
| Disk | Dung lượng, filesystem, permission, monitoring | Ngân sách buffer trên đĩa |
| Fleet | Số agents, lịch deploy, jitter | Write spike dự kiến |
| Validation | **--test**, **--once**, query readback | Minh chứng input và output |
| Observability | Gather/write errors, dropped metrics, buffer growth | Alert khi agent bị nghẽn |

Trước khi tăng buffer, kiểm tra output có đủ throughput để giải phóng backlog sau outage không. Nếu output chỉ xử lý 20 metrics/giây trong khi input tạo 30 metrics/giây, buffer vẫn tiếp tục tăng sau khi kết nối khôi phục. Buffer chỉ hấp thụ gián đoạn tạm thời; nó không sửa được tình trạng **tốc độ vào lớn hơn tốc độ ra kéo dài**.

## 15. Bài tập thực hành có đáp án

**Bài 1 — Phân biệt interval và flush.** Agent thu thập CPU mỗi 10 giây, flush mỗi 30 giây. Điều gì xảy ra?

**Đáp án:** Input tạo metrics theo nhịp 10 giây; output gom các metrics chờ và flush theo lịch tối đa 30 giây (hoặc sớm hơn khi batch đầy). Ba đợt gather có thể được gom trong một lần flush, tùy thời điểm và lượng metrics.

**Bài 2 — Batch không đầy.** Output nhận 40 metrics/giây, **metric_batch_size = 1000**, **flush_interval = "10s"**. Khoảng bao nhiêu metrics được gửi mỗi lần flush khi tải đều và không có burst?

**Đáp án:** Khoảng **400 metrics/flush**, vì timer 10 giây đến trước thời gian đầy batch \(1000/40=25\) giây. Batch size là mức tối đa, không phải số bắt buộc.

**Bài 3 — Tính buffer.** Output nhận 50 metrics/giây và **metric_buffer_limit = 15000**. Thời gian chịu outage lý thuyết là bao lâu?

**Đáp án:** \(15000/50=300\) giây, tức **5 phút**, nếu rate ổn định và buffer không bị các yếu tố khác chi phối. Với memory buffer, sau khi đầy metrics cũ nhất có thể bị loại.

**Bài 4 — Đếm metric hay field?** 100 sensors mỗi 10 giây gửi một metric gồm 5 fields. Tốc độ là bao nhiêu metrics/giây?

**Đáp án:** \(100/10=10\) metrics/giây, không phải 50. Batch/buffer đếm Telegraf metrics, còn kích thước payload chịu ảnh hưởng của cả 5 fields.

**Bài 5 — Vì sao dùng jitter?** 500 agent đều flush đúng mốc 10 giây. Rủi ro và cách xử lý?

**Đáp án:** Tạo write spike đồng thời lên InfluxDB. Dùng **flush_jitter** để phân tán thời điểm gửi; có thể thêm **collection_jitter** để giảm đợt polling đồng thời.

**Bài 6 — Khi nào chọn disk buffer?** Agent đặt ở gateway có thể mất điện hoặc restart trong lúc InfluxDB tạm mất kết nối. Memory buffer có đủ không?

**Đáp án:** Memory buffer mất khi process/host dừng. Disk buffer có thể giữ các metrics chưa ghi qua restart nếu phiên bản hỗ trợ và filesystem còn hoạt động; cần kiểm tra tính experimental, quyền thư mục, dung lượng và giám sát disk.

**Bài 7 — Output mất kết nối lâu hơn buffer.** Khi buffer memory đầy thì Telegraf xử lý thế nào?

**Đáp án:** Theo tài liệu pipeline, metrics cũ nhất bị loại để nhường chỗ cho metrics mới. Cần cảnh báo buffer sắp đầy, sửa năng lực output hoặc dùng buffer strategy phù hợp; tăng buffer đơn thuần chỉ kéo dài thời gian trước khi đầy.

**Bài 8 — Vì sao --test chưa đủ?** **telegraf --test** in CPU metrics thành công nhưng bucket không có điểm. Có thể kết luận InfluxDB hỏng không?

**Đáp án:** Không. **--test** chủ yếu kiểm tra input/gather và in ra stdout, không chứng minh output ghi. Dùng **--once** hoặc chạy service thật, xem log output và query readback.

## 16. Tài liệu chính thức để tra cứu

1. [Telegraf — Configuration options](https://docs.influxdata.com/telegraf/v1/configuration/) — agent settings, input/output overrides, interval, jitter, batch, buffer và buffer strategy.
2. [Telegraf — The data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/) — input → processor/aggregator → output buffer → output, batch/flush và delivery.
3. [Telegraf — Glossary](https://docs.influxdata.com/telegraf/v1/glossary/) — collection interval, collection jitter, flush interval, flush jitter.
4. [Telegraf — Configuration file](https://docs.influxdata.com/telegraf/v1/configuration/file/) — TOML, cấu trúc file và cách sinh cấu hình.
5. [Telegraf — Commands](https://docs.influxdata.com/telegraf/v1/commands/) — config, test, once và cách chạy agent.
6. [Telegraf — Input/output plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/) — interval/precision override ở input và flush/batch/buffer override ở output.
7. [Telegraf — Internal input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/) — metrics quan sát hoạt động nội bộ của agent.
8. [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
9. [Telegraf — InfluxDB v3 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/).

> **Nguyên tắc vận hành:** Hãy sizing theo **metrics/giây của từng output**, không chỉ số field hay số host. Collection interval quyết định lúc lấy dữ liệu; flush interval và batch quyết định nhịp gửi; buffer quyết định khả năng hấp thụ gián đoạn. Chọn các giá trị từ workload đo được, thêm jitter cho fleet, kiểm tra disk/RAM và xác minh đường ghi thực tế trước khi mở rộng.
