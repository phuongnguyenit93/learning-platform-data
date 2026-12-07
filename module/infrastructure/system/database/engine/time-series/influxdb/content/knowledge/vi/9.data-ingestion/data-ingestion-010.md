# Lưu tạm khi mất kết nối và phục hồi tiến độ sau khởi động lại

> **Chương:** Ghi dữ liệu. **Phạm vi:** Thiết kế buffer cho Telegraf khi InfluxDB hoặc mạng không khả dụng; lưu hàng đợi ra đĩa; khôi phục sau khi tiến trình/host khởi động lại; phối hợp với nguồn có khả năng phát lại thông điệp; và lưu trạng thái của plugin. Bài này tập trung vào **độ bền của luồng ingest**, không đi sâu vào cấu trúc line protocol hay cách xử lý point trùng.

Một agent thu thập metrics mỗi 10 giây. InfluxDB ngừng nhận dữ liệu trong 20 phút. Khi dịch vụ hoạt động trở lại, Telegraf phải gửi được phần dữ liệu đã thu thập trong thời gian gián đoạn. Nếu máy chạy Telegraf cũng reboot giữa lúc đó, dữ liệu còn trong RAM có thể biến mất. Với nguồn là MQTT hoặc Kafka, một câu hỏi khác xuất hiện: làm sao để nguồn chưa xóa thông điệp cho tới khi Telegraf chuyển dữ liệu thành công tới output?

Muốn trả lời đúng, phải tách ba cơ chế thường bị gọi chung là “lưu tiến độ”:

1. **Output buffer:** giữ metrics đã đi vào pipeline nhưng chưa ghi thành công tới output.
2. **Tracking/acknowledgment ở nguồn:** giữ thông điệp trong message broker cho đến khi output xác nhận đã nhận metric.
3. **Statefile:** lưu trạng thái riêng của những plugin có hỗ trợ state để khôi phục khi Telegraf chạy lại.

Ba cơ chế bổ trợ nhau nhưng không thay thế nhau. Bật disk buffer không tự tạo khả năng phát lại dữ liệu cho mọi input; có statefile không có nghĩa toàn bộ queue đã được lưu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích đường đi của metric từ input qua processor/aggregator đến output buffer và write plugin.
- Phân biệt buffer trong RAM, disk-backed buffer, tracking metrics và statefile.
- Cấu hình Telegraf chịu được mất kết nối ngắn hoặc dài, kể cả khi agent khởi động lại.
- Ước lượng dung lượng RAM/đĩa theo tốc độ ingest và thời gian outage.
- Thiết kế redelivery cho MQTT queue input, hiểu acknowledgment và giới hạn của bảo đảm giao nhận.
- Kiểm tra backlog, dropped metrics, write errors và xác minh quá trình drain sau phục hồi.

## 2. Xác định dữ liệu đang nằm ở đâu khi hệ thống gặp sự cố

### 2.1. Đường đi của một metric trong Telegraf

~~~text
Nguồn dữ liệu
   |
   v
Input plugin
   |
   v
Processor / Aggregator (nếu cấu hình)
   |
   v
Output buffer riêng của từng output
   |
   v
Batch + serialize + HTTP/network write
   |
   v
InfluxDB
~~~

Input có hai kiểu phổ biến:

- **Polling input** như CPU, memory, disk: Telegraf chủ động lấy mẫu theo interval. Khi agent dừng hoàn toàn, nó không tạo các mẫu trong khoảng thời gian dừng.
- **Service/queue input** như MQTT consumer, Kafka consumer, AMQP: plugin chạy liên tục và nhận sự kiện khi nguồn gửi. Nếu nguồn giữ message và hỗ trợ redelivery, Telegraf có thể đọc lại sự kiện sau khi kết nối phục hồi.

Mỗi output plugin có **buffer riêng**. Nếu một agent ghi cùng metrics tới InfluxDB và một output khác, hai đích có hàng đợi và trạng thái ghi độc lập. InfluxDB lỗi không nhất thiết khiến output khác dừng; ngược lại, output khác thành công cũng không chứng minh InfluxDB đã nhận dữ liệu.

### 2.2. Bốn trạng thái dữ liệu cần phân biệt

| Trạng thái | Dữ liệu đang ở đâu? | Điều gì có thể xảy ra khi Telegraf dừng? |
| --- | --- | --- |
| Chưa được input thu thập | Thiết bị, ứng dụng, broker hoặc nguồn bên ngoài | Chỉ phục hồi nếu nguồn có lưu và phát lại; polling input thường không tự bù mẫu đã bỏ lỡ |
| Đã thu thập, còn trong memory buffer | RAM của tiến trình Telegraf | Mất khi tiến trình dừng hoặc host reboot |
| Đã thu thập, được disk buffer ghi ra WAL | Thư mục buffer trên đĩa | Có thể nạp lại sau restart nếu thư mục còn nguyên và đọc/ghi được |
| Message còn trong broker vì chưa acknowledgment | Queue/session của broker | Có thể được giao lại sau reconnect/restart, tùy cấu hình và chính sách lưu message |

Không thể khôi phục một metric chưa từng được Telegraf thu thập nếu nguồn không giữ lại dữ liệu. Ví dụ, Telegraf dừng 15 phút thì input CPU không tự quay ngược đồng hồ để tạo lại 90 mẫu đã bỏ lỡ. Với sensor đẩy dữ liệu vào MQTT, broker có thể giữ message trong thời gian Telegraf offline nếu QoS, persistent session và thời hạn lưu message được cấu hình đúng.

## 3. Memory buffer: chống outage ngắn, không chống restart

### 3.1. Cách hoạt động

Mặc định, Telegraf giữ metrics chờ ghi trong RAM. Khi output lỗi (mạng đứt, server không phản hồi, endpoint tạm thời không sẵn sàng), batch chưa ghi thành công được giữ trong buffer và thử lại ở lần flush tiếp theo.

Các tham số chính:

| Tham số | Ý nghĩa |
| --- | --- |
| `metric_batch_size` | Số metrics tối đa trong một lần gửi tới output |
| `metric_buffer_limit` | Số metrics chưa ghi tối đa mà mỗi output giữ trong buffer RAM |
| `flush_interval` | Khoảng thời gian tối đa giữa các lần flush |
| `flush_jitter` | Khoảng ngẫu nhiên cộng thêm để tránh nhiều agent cùng flush một lúc |

Khi buffer RAM đầy, Telegraf loại **metrics cũ nhất** để nhường chỗ cho metrics mới. Đây là chính sách giữ dữ liệu mới nhất khi nguồn vẫn tiếp tục phát trong lúc đích không nhận. Nếu agent dừng/restart, phần metrics còn trong RAM mất theo tiến trình.

### 3.2. Tính thời gian chịu outage từ giới hạn buffer

Gọi `L` là `metric_buffer_limit` (metrics/output), `R` là tốc độ metrics đi vào một output (metrics/giây), `T` là thời gian có thể giữ dữ liệu khi output không nhận.

~~~text
T_buffer ≈ L / R
~~~

Ví dụ: một output nhận trung bình 2.000 metrics/giây, `metric_buffer_limit = 120000`. Thời gian chịu outage lý tưởng là `120000 / 2000 = 60 giây`. Sau khoảng một phút mất kết nối, buffer có thể đầy. Nếu outage kéo dài thêm, dữ liệu cũ nhất bắt đầu bị loại bỏ. Thời gian thực tế còn phụ thuộc burst, số plugin, số metrics mỗi lần gather và mức lọc ở output.

Một cấu hình minh họa cho memory buffer:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  metric_batch_size = 10000
  metric_buffer_limit = 120000

[[inputs.cpu]]
  percpu = true
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://influxdb.example:8086"]
  token = "TOKEN_FROM_SECRET_STORE"
  organization = "ops"
  bucket = "metrics"
~~~

Với cấu hình này, `metric_buffer_limit` là giới hạn **mỗi output**, không phải tổng dung lượng cho mọi output. Nên đặt giới hạn là bội số của `metric_batch_size` và không nhỏ hơn hai batch để tránh buffer quá nhỏ so với cách Telegraf gửi batch. Bộ đếm metrics không tương đương byte RAM: metric có nhiều tags/fields hoặc string dài có thể tiêu tốn bộ nhớ khác nhau.

### 3.3. Khi nào memory buffer là đủ?

Memory buffer phù hợp khi mất mạng chỉ kéo dài vài giây hoặc vài chục giây, mất một số metrics cũ được chấp nhận, agent chạy trên thiết bị có ít dung lượng đĩa hoặc có một nguồn khác đã lưu lịch sử và có thể replay.

Không chọn memory buffer làm cơ chế phục hồi sau reboot. Tăng `metric_buffer_limit` chỉ kéo dài thời gian giữ dữ liệu trong RAM; nó không biến RAM thành hàng đợi bền vững.

## 4. Disk-backed buffer: giữ hàng đợi qua lần khởi động lại

### 4.1. Nguyên lý và vòng đời WAL

Telegraf bổ sung disk-backed buffer trong nhánh **Telegraf v1.32.0** dưới dạng tính năng **experimental**. Cấu hình dùng `buffer_strategy = "disk"` ở cấp `[agent]`. Mỗi output có một thư mục con riêng trong `buffer_directory`; các metrics được ghi vào write-ahead log (WAL), sau đó được loại khỏi hàng đợi khi output ghi thành công.

~~~text
Telegraf nhận metric
      |
      v
Output buffer (disk)
      |
      +---- write WAL vào buffer_directory
      |
      v
Thử ghi batch tới InfluxDB
      |
      +---- thất bại --> giữ WAL, thử lại ở flush tiếp theo
      |
      +---- thành công --> loại entries đã ghi khỏi WAL
                              |
                              v
                         backlog giảm
~~~

Khi Telegraf khởi động lại, agent đọc lại buffer trên đĩa và **flush các entries cũ trước metrics mới**. Vì vậy, nếu InfluxDB tạm ngừng trong khi Telegraf vẫn chạy hoặc agent reboot, các metrics đã được đưa vào disk buffer có thể tiếp tục được gửi khi đích hoạt động trở lại.

Disk buffer làm giảm rủi ro mất dữ liệu nhưng không phải một hệ thống lưu trữ vô hạn hoặc cam kết exactly-once. Nó chỉ giữ những metrics đã đi vào output buffer, phụ thuộc filesystem còn nguyên, thư mục có quyền truy cập và đĩa không bị hỏng/đầy.

### 4.2. Các tùy chọn disk buffer

| Tùy chọn | Chức năng | Cách vận hành |
| --- | --- | --- |
| `buffer_strategy` | Chọn kiểu buffer | `memory` là mặc định; `disk` dùng WAL trên đĩa |
| `buffer_directory` | Nơi lưu các buffer files | Mỗi output tạo một thư mục con theo plugin ID |
| `buffer_disk_sync` | Điều khiển đồng bộ ghi ra storage | Mặc định `true`; tắt sync tăng hiệu năng nhưng tăng rủi ro mất dữ liệu |

Khi output buffer rỗng và plugin dừng, Telegraf xóa thư mục con tương ứng. Không tự ý xóa hoặc di chuyển WAL của output đang hoạt động; thao tác thủ công có thể làm mất backlog hoặc khiến agent không đọc lại được dữ liệu.

### 4.3. Disk buffer không bị giới hạn bởi metric_buffer_limit

`metric_buffer_limit` mô tả số metrics chờ tối đa của **memory buffer**. Với disk buffer, Telegraf không đặt giới hạn dung lượng đĩa cho các file WAL. Vì thế, outage kéo dài có thể làm thư mục buffer lớn dần cho tới khi filesystem hết dung lượng. Biến `buffer_limit` trong thống kê output không áp dụng cho disk buffer; `buffer_fullness` có thể vượt 1.0 (100%).

Đây là khác biệt vận hành quan trọng: tăng dung lượng ổ đĩa, theo dõi tốc độ tăng thư mục và đặt cảnh báo free space là trách nhiệm của người vận hành. Không nên giả định `metric_buffer_limit` đang giới hạn dung lượng disk queue.

### 4.4. Độ bền của lần ghi ra đĩa

`buffer_disk_sync = true` là mặc định. Nếu tắt đồng bộ, Telegraf có thể ghi nhanh hơn nhưng các metrics được buffer trong khoảng `flush_interval` gần nhất có thể mất khi mất điện đột ngột. Cần phân biệt:

- **Restart có kiểm soát:** Telegraf nhận tín hiệu dừng và hoàn tất quá trình đóng plugin; trạng thái buffer được xử lý theo cơ chế shutdown.
- **Process crash:** tiến trình kết thúc bất thường, có thể còn dữ liệu chưa được ghi bền vững.
- **Power loss / filesystem hỏng:** dữ liệu trên volume cũng có thể mất, kể cả khi agent có disk buffer.

Với dữ liệu quan trọng, giữ sync mặc định, đặt buffer trên volume bền vững và kiểm tra quyền của tài khoản chạy Telegraf. Không đặt thư mục trong vùng tạm, thư mục container ephemeral hoặc volume bị xóa mỗi lần deploy.

### 4.5. Phiên bản cần kiểm tra

- Disk buffer có từ **Telegraf v1.32.0**; tài liệu hiện hành vẫn mô tả đây là tính năng experimental. Hãy kiểm thử trên đúng bản Telegraf sẽ triển khai.
- Output `influxdb_v3` được giới thiệu trong **Telegraf v1.38.0**. Ví dụ kết hợp disk buffer với output v3 ở phần sau yêu cầu Telegraf v1.38 trở lên.
- Với Telegraf cũ hơn v1.38 hoặc cấu hình cũ, có thể dùng `outputs.influxdb_v2` hoặc `outputs.influxdb` để ghi qua API tương thích mà InfluxDB 3 hỗ trợ.


## 5. Tracking metrics: để nguồn chưa xóa message trước khi output nhận

### 5.1. Cơ chế acknowledgment

Với nguồn dạng queue, chỉ giữ metrics trong output buffer có thể chưa đủ. Telegraf cần báo cho nguồn biết message nào đã được chuyển qua pipeline và được output ghi thành công. **Tracking metrics** gắn trạng thái giao nhận với metric:

~~~text
Broker / Queue
     |
     | message chưa ACK
     v
Input plugin (tracking metric)
     |
     v
Processor / Aggregator
     |
     v
Output plugin
     |
     | write thành công
     v
ACK về broker
     |
     v
Broker có thể loại message khỏi queue
~~~

Nếu output không ghi được, Telegraf chưa xác nhận message đó về nguồn. Queue input có thể ngừng đọc thêm khi đạt `max_undelivered_messages`. Đây là cơ chế backpressure: khi đích chậm, số message đang chờ xác nhận tăng lên và nguồn sẽ giữ dữ liệu thay vì đẩy vô hạn vào agent.

Telegraf hỗ trợ tracking metrics trong một số input nội bộ như MQTT consumer, Kafka consumer và AMQP. **Không mặc định mọi input plugin đều có tracking.** Tài liệu cũng lưu ý acknowledgment này áp dụng cho internal plugins; external plugins có thể được Telegraf xác nhận mà không chờ output thực sự hoàn tất.

### 5.2. Disk buffer và tracking metrics qua restart

**Tracking metadata không được giữ qua lần restart.** Khi Telegraf khởi động lại với disk buffer, các tracking metrics được ghi trước lần restart bị loại khỏi buffer và Telegraf dựa vào nguồn gửi lại các message chưa được acknowledgment. Vì vậy, muốn phục hồi message queue an toàn, cần đồng thời cấu hình:

- Disk buffer giữ metrics đã nhận và hỗ trợ output phục hồi.
- Input có tracking để chỉ ACK sau khi output hoàn tất.
- Broker có khả năng giữ message và redeliver khi client reconnect.
- Session/consumer identity ổn định để broker biết đó vẫn là consumer cũ.

Nếu nguồn không thể phát lại message chưa ACK, việc mất tracking metadata có thể làm mất những metrics tương ứng. Disk buffer một mình không khắc phục được giới hạn này.

### 5.3. Ví dụ MQTT Consumer

Với MQTT, Telegraf cần QoS 1 hoặc 2, `persistent_session = true` và `client_id` cố định để broker khôi phục session. Publisher cũng phải gửi ở QoS phù hợp; broker cần được cấu hình thời gian sống session và giới hạn queue đủ dài cho outage dự kiến.

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://broker.example:1883"]
  topics = ["sensors/+/+/temperature"]

  # QoS 1: at-least-once delivery
  qos = 1
  persistent_session = true
  client_id = "telegraf-plant-01"

  # Thử khởi tạo lại plugin nếu broker chưa sẵn sàng lúc agent start
  startup_error_behavior = "retry"

  data_format = "value"
  data_type = "float"
~~~

Ý nghĩa:

- `qos = 1` yêu cầu broker giao message ít nhất một lần; message có thể được giao lại.
- `persistent_session = true` yêu cầu broker giữ session thay vì xóa khi client disconnect.
- `client_id` phải ổn định qua restart; nếu để Telegraf sinh ID ngẫu nhiên, broker có thể xem đó là client mới.
- Publisher cũng cần publish ở QoS 1 hoặc 2. Nếu publisher chỉ dùng QoS 0, persistent session của consumer không thể tạo lại message mà broker chưa có nghĩa vụ giữ.
- Khi thay đổi topic subscription, lưu ý persistent session dùng danh sách topic của kết nối đầu tiên; thay đổi subscription cần kế hoạch cập nhật session/client ID.

`max_undelivered_messages` kiểm soát số message Telegraf đọc nhưng chưa được output xác nhận. Không đặt quá cao nếu output không thể theo kịp, vì agent có thể liên tục đẩy batch; không đặt quá thấp so với `metric_batch_size` và lượng metrics sinh ra từ mỗi message, vì input có thể không gom đủ dữ liệu để flush hiệu quả. Hãy đo message rate, metric rate và batch thực tế để chọn giá trị.

### 5.4. Bảo đảm giao nhận: at-least-once không phải exactly-once end-to-end

MQTT QoS 1 cho phép message được giao lại. Trường hợp Telegraf đã ghi thành công tới InfluxDB nhưng tiến trình dừng trước khi broker nhận ACK, broker có thể gửi lại message khi reconnect. Do đó, pipeline có thể xử lý cùng một sự kiện nhiều lần. QoS 2 kiểm soát việc giao message giữa MQTT client và broker, nhưng không tự tạo một transaction exactly-once bao trùm cả broker, Telegraf và InfluxDB.

Với event cần đối soát, nên có event identifier ổn định ở nguồn, theo dõi số lần redelivery và thiết kế quy trình ingest có thể chịu retry. Không tự suy luận rằng bật disk buffer + QoS 2 đồng nghĩa dữ liệu được ghi đúng một lần trong toàn hệ thống.

### 5.5. Polling input khác queue input

`inputs.cpu` hoặc `inputs.mem` đọc trạng thái hiện tại theo interval, không nhận một message lịch sử đang được broker giữ. Nếu agent dừng 10 phút, sau khi khởi động nó chỉ thu thập trạng thái ở thời điểm mới; không thể tái tạo các mẫu 10 giây đã bỏ lỡ.

Với nguồn có lịch sử (ví dụ database lưu event, file log còn giữ, object storage hoặc API hỗ trợ cursor), cần cấu hình plugin/job đọc lại từ mốc cuối đã xử lý nếu plugin có hỗ trợ. Nếu không có cursor/checkpoint, cần tạo cơ chế backfill riêng ở tầng nguồn hoặc job ETL. Không thể thay thế chức năng này chỉ bằng `buffer_strategy`.

## 6. Statefile: lưu trạng thái riêng của plugin

### 6.1. Statefile giải quyết việc gì?

Một số plugin có trạng thái nội bộ cần được dùng ở lần chạy sau. Telegraf cung cấp tùy chọn `statefile` trong `[agent]` để lưu trạng thái của các **stateful plugins** khi agent kết thúc và nạp lại khi agent khởi động nếu file tồn tại.

Ví dụ, `processors.dedup` có thể nhớ các giá trị gần nhất để lọc metrics lặp lại. Nếu bật statefile, plugin này có thể tiếp tục dùng state sau khi Telegraf chạy lại:

~~~toml
[agent]
  statefile = "/var/lib/telegraf/telegraf.state"

[[processors.dedup]]
  dedup_interval = "600s"
~~~

Statefile phải nằm trên vùng lưu trữ bền vững, có quyền đọc/ghi cho tài khoản chạy Telegraf và được bảo vệ khỏi việc xóa khi nâng cấp hoặc redeploy.

### 6.2. Statefile không phải output buffer hay checkpoint phổ quát

| Cơ chế | Lưu gì? | Có giữ metrics chờ ghi? | Phạm vi phục hồi |
| --- | --- | --- | --- |
| Memory buffer | Metrics chưa ghi trong RAM | Có | Chỉ khi process còn chạy |
| Disk buffer | Metrics chờ ghi trong WAL của từng output | Có | Qua restart nếu WAL còn truy cập được |
| Tracking metrics | Quan hệ giữa message nguồn, metric và ACK | Không phải kho lưu queue riêng | Nguồn có thể redeliver message chưa ACK |
| Statefile | State do plugin hỗ trợ xuất/nhập | Không | Chỉ plugin triển khai cơ chế state |

Không phải plugin nào cũng có state để lưu. `statefile` cũng không tự ghi offset của mọi file input, checkpoint của mọi Kafka consumer hoặc snapshot của toàn bộ pipeline. Cần kiểm tra tài liệu của plugin cụ thể để biết nó có hỗ trợ state hay không và trạng thái nào được lưu.

Tài liệu Telegraf mô tả state được lưu khi **Telegraf kết thúc**. Vì vậy, không xem statefile như một journal được fsync sau từng metric. Nếu host mất điện hoặc tiến trình bị kill đột ngột, lần lưu state gần nhất có thể chưa được thực hiện. Với nguồn queue cần redelivery, dùng tracking + broker persistence; với output backlog, dùng disk buffer.

## 7. Cấu hình kết hợp: MQTT -> Telegraf disk buffer -> InfluxDB 3 Core

Ví dụ sau giả định Telegraf **v1.38 trở lên** để dùng `outputs.influxdb_v3`, và disk buffer đã được kiểm thử trên bản phát hành được chọn. Đường dẫn Linux chỉ là ví dụ; Windows service cần một thư mục bền vững khác mà tài khoản dịch vụ có quyền đọc/ghi.

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  flush_jitter = "1s"
  metric_batch_size = 5000

  # Disk-backed output buffer (Telegraf v1.32+; experimental)
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
  buffer_disk_sync = true

  # Chỉ có tác dụng với plugin có hỗ trợ state
  statefile = "/var/lib/telegraf/telegraf.state"

[[inputs.mqtt_consumer]]
  servers = ["tcp://broker.example:1883"]
  topics = ["sensors/+/+/temperature"]
  qos = 1
  persistent_session = true
  client_id = "telegraf-plant-01"
  startup_error_behavior = "retry"
  data_format = "value"
  data_type = "float"

[[outputs.influxdb_v3]]
  urls = ["https://influxdb3.example:8181"]
  token = "${INFLUX_TOKEN}"
  database = "plant_metrics"

  # Đợi InfluxDB 3 xác nhận WAL persistence
  sync = true
~~~

Các điểm cần hiểu:

1. `buffer_strategy` nằm trong `[agent]`, không nằm bên trong `[[outputs.influxdb_v3]]`. Telegraf quản lý một buffer riêng cho mỗi output.
2. `buffer_directory` phải là thư mục local bền vững, không phải volume tạm của container. Dự trù quyền truy cập cho tài khoản dịch vụ và dung lượng filesystem.
3. `buffer_disk_sync = true` ưu tiên độ bền của WAL. Chỉ cân nhắc tắt sync sau khi đã đo hiệu năng và chấp nhận rủi ro mất phần ghi gần nhất khi power loss.
4. `persistent_session`, `qos` và `client_id` thuộc MQTT input; chúng giúp broker giữ và giao lại message. Cần xác nhận cấu hình broker/publisher tương ứng.
5. `sync = true` ở output v3 yêu cầu InfluxDB 3 đợi WAL persistence hoàn tất trước khi trả lời write. Tắt `sync` giảm độ trễ nhưng làm tăng rủi ro mất dữ liệu nếu server gặp sự cố trước khi WAL bền vững.
6. `statefile` chỉ lưu state của plugin hỗ trợ state; nó không phải bản sao thứ hai của disk buffer.

Giữ token trong secret store hoặc biến môi trường thay vì ghi credential trực tiếp vào file cấu hình. Với Telegraf cũ hơn v1.38, thay output v3 bằng plugin v1/v2 phù hợp và API tương thích mà InfluxDB đích hỗ trợ.

## 8. Ước lượng dung lượng buffer và thời gian phục hồi

### 8.1. Ước lượng dung lượng đĩa

Với disk buffer, dung lượng cần thiết phụ thuộc vào tốc độ metrics đi vào output, thời gian outage và kích thước trung bình của metric khi serialize. Một ước lượng ban đầu:

~~~text
Disk_required ≈ R × T × S × H
~~~

Trong đó:

- `R`: tốc độ metrics/giây của một output.
- `T`: số giây muốn chịu outage.
- `S`: kích thước trung bình của metric đã serialize (byte/metric).
- `H`: hệ số dự phòng cho overhead của WAL, biến động lưu lượng và khoảng an toàn.

Ví dụ: output nhận 2.000 metrics/giây, outage mục tiêu 30 phút (`1.800 giây`), metric trung bình khoảng 200 byte và dùng hệ số dự phòng `H = 2`:

~~~text
2.000 × 1.800 × 200 × 2
= 1.440.000.000 bytes
≈ 1,44 GB
~~~

Đây chỉ là ước lượng lập kế hoạch, không phải kích thước WAL chính xác. Hãy đo dung lượng thư mục buffer trên workload thật vì metric có tags/fields dạng string dài, batch và metadata khác nhau. Dự phòng dung lượng cho hệ điều hành, log và các output khác; không để buffer chiếm hết filesystem.

### 8.2. Backlog phục hồi nhanh hay chậm?

Sau khi InfluxDB hoạt động lại, Telegraf phải vừa gửi backlog cũ vừa xử lý metrics mới. Gọi:

- `B`: số metrics đang tồn trong buffer.
- `μ`: tốc độ output ghi thành công (metrics/giây).
- `λ`: tốc độ metrics mới tiếp tục đi vào output.

Nếu `μ > λ`, thời gian drain ước lượng:

~~~text
T_drain ≈ B / (μ - λ)
~~~

Ví dụ backlog 3.600.000 metrics; output phục hồi có thể ghi 5.000 metrics/giây trong khi agent tiếp tục thu 2.000 metrics/giây. Tốc độ giảm backlog ròng là 3.000 metrics/giây, nên cần khoảng 1.200 giây (20 phút) để drain hết nếu tốc độ ổn định.

Nếu `μ = λ`, backlog không giảm. Nếu `μ < λ`, hàng đợi tiếp tục tăng dù InfluxDB đã online. Vì vậy, “server đã lên” chưa đồng nghĩa “đã bắt kịp dữ liệu”. Có thể cần tăng throughput, giảm số metrics, điều chỉnh batch hoặc mở rộng tài nguyên output/server trong giai đoạn catch-up.

### 8.3. Một output hay nhiều output?

Mỗi output có buffer riêng. Nếu một metric được gửi tới hai output, có thể một output đã drain xong trong khi output kia còn backlog. Khi sizing, tính riêng `R`, `S` và thời gian outage cho từng output. Đừng chỉ đo tổng lưu lượng của agent rồi áp cùng một con số cho mọi đích.

## 9. Giám sát buffer và phát hiện mất dữ liệu

### 9.1. Những chỉ số cần theo dõi

Telegraf cung cấp thống kê nội bộ cho agent và output. Các trường hữu ích:

| Chỉ số | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| `metrics_added` | Metrics được thêm vào output buffer | Tốc độ ingest vào queue |
| `metrics_written` | Metrics output ghi thành công | Throughput đã được giao tới đích |
| `metrics_dropped` | Metrics bị loại, ví dụ buffer đầy | Tín hiệu mất dữ liệu cần điều tra |
| `metrics_rejected` | Metrics bị service/serialization từ chối | Có thể là dữ liệu sai schema hoặc lỗi định dạng |
| `errors` / `startup_errors` | Lỗi ghi hoặc lỗi khởi động plugin | Phân biệt lỗi kết nối và plugin không start được |
| `buffer_size` | Số metrics hiện đang chờ trong buffer | Backlog hiện tại |
| `buffer_limit` | Sức chứa buffer | Không áp dụng cho disk buffer |
| `buffer_fullness` | Tỷ lệ buffer đang sử dụng | Có thể vượt 1.0 với disk buffer |

Nên theo dõi cả **số metrics bị drop/reject**, số lỗi output, tốc độ `metrics_added` so với `metrics_written`, dung lượng thư mục `buffer_directory` và free space của filesystem. Với queue input, theo dõi thêm số message pending/unacknowledged và tuổi message cũ nhất trong broker.

### 9.2. Cảnh báo theo CEL agent status

Nếu triển khai Telegraf Agent Status Evaluation/heartbeat, có thể kiểm tra lỗi output bằng CEL:

~~~text
has(outputs.influxdb_v3) &&
  outputs.influxdb_v3.exists(o, o.errors > 0)
~~~

Kiểm tra backlog còn trong buffer:

~~~text
has(outputs.influxdb_v3) &&
  outputs.influxdb_v3.exists(o, o.buffer_size > 0)
~~~

Kiểm tra buffer fullness cao:

~~~text
has(outputs.influxdb_v3) &&
  outputs.influxdb_v3.exists(o, o.buffer_fullness > 0.8)
~~~

Với disk buffer, `buffer_limit` không có ý nghĩa và `buffer_fullness` có thể lớn hơn 100%. Do đó, không giới hạn biểu đồ ở 0–100% hoặc dùng nó thay cho phép đo dung lượng ổ đĩa. Theo dõi trực tiếp bytes của thư mục buffer và phần trăm dung lượng filesystem còn trống.

Nếu heartbeat cũng gửi qua output đang mất kết nối, cảnh báo có thể không tới đích. Nên có một đường giám sát độc lập (health endpoint, agent controller, hệ thống giám sát host hoặc cảnh báo filesystem) để phát hiện agent im lặng, buffer tăng và disk gần đầy.

### 9.3. Cách đọc tín hiệu sau outage

| Quan sát | Diễn giải có thể | Hành động |
| --- | --- | --- |
| `metrics_added` tăng, `metrics_written` đứng yên | Output chưa nhận dữ liệu, buffer đang tích lũy | Kiểm tra DNS, route, TLS, token, endpoint và trạng thái InfluxDB |
| `buffer_size` tăng liên tục | Tốc độ ingest cao hơn tốc độ drain hoặc output đang lỗi | Ước lượng thời gian tới khi đầy; tăng capacity/throughput |
| `metrics_dropped` tăng | Buffer RAM đầy hoặc dữ liệu bị loại theo cơ chế output | Xác định outage window và nguồn mất dữ liệu; không chỉ restart agent |
| `metrics_rejected` tăng | Server/serializer từ chối một phần dữ liệu | Kiểm tra kiểu field, schema, payload và phản hồi write |
| Agent chạy lại nhưng backlog không giảm | Output chưa sẵn sàng hoặc `μ ≤ λ` | Kiểm tra write rate, lỗi kết nối và throughput |
| Broker còn nhiều unacknowledged messages | Output chưa xác nhận hoặc agent chưa xử lý kịp | Kiểm tra tracking, max undelivered và tốc độ consumer |
| Thư mục buffer tăng nhưng RAM ổn định | Disk queue đang giữ backlog | Kiểm tra dung lượng filesystem và dự báo outage |

## 10. Quy trình kiểm thử outage và restart trước production

Thực hiện trên môi trường thử nghiệm với database/broker riêng. Mục tiêu là kiểm tra hành vi của đúng phiên bản Telegraf, plugin input/output và filesystem đang dùng.

1. **Ghi nhận baseline:** lưu cấu hình, phiên bản Telegraf, tốc độ metrics/giây, `metric_batch_size`, output write rate và kích thước buffer directory khi rỗng.
2. **Kiểm tra cấu hình:** dùng `telegraf --config telegraf.conf --test` cho polling inputs phù hợp; xác nhận plugin, token và TOML hợp lệ. Service inputs như MQTT cần có message thật và thời gian chờ để kiểm tra.
3. **Tạo outage có kiểm soát:** ngăn Telegraf kết nối tới endpoint InfluxDB thử nghiệm trong một khoảng thời gian xác định; tiếp tục phát dữ liệu ở nguồn.
4. **Quan sát buffer:** xác nhận `metrics_added` tăng, `metrics_written` không tăng tương ứng, WAL xuất hiện/tăng trong `buffer_directory` và filesystem vẫn còn chỗ trống.
5. **Khôi phục kết nối:** cho phép output ghi lại. Xác nhận `metrics_written` tăng và `buffer_size` giảm dần; đo thời gian catch-up.
6. **Thử restart Telegraf khi backlog còn tồn:** dừng agent có kiểm soát rồi khởi động lại trên cùng cấu hình, cùng thư mục buffer và cùng tài khoản dịch vụ. Xác nhận WAL cũ được flush trước metrics mới.
7. **Thử message queue:** publish message vào MQTT khi consumer offline, sau đó khởi động lại với cùng `client_id` và persistent session. Xác nhận broker redeliver message chưa ACK.
8. **Thử crash/power-loss trong môi trường lab:** nếu cần đánh giá `buffer_disk_sync`, kiểm thử riêng trên VM/test host. Không dùng production để thử tắt nguồn đột ngột.
9. **Đối soát nguồn và đích:** so số message nguồn đã phát, số message broker đã ACK, số metrics output đã ghi và các khoảng thời gian bị thiếu. Tính đến redelivery/duplicate theo chính sách nguồn.

Một lần kiểm thử “Telegraf chạy lại thành công” chưa đủ. Phải chứng minh backlog còn đọc được, có thể drain, dung lượng không vượt ngưỡng và nguồn queue thật sự redeliver các message chưa được xác nhận.

## 11. Ma trận quyết định theo loại nguồn và sự cố

| Tình huống | Cơ chế ưu tiên | Giới hạn cần nhớ |
| --- | --- | --- |
| Mất kết nối vài giây, agent vẫn chạy | Memory buffer có capacity đủ | Buffer đầy thì loại metrics cũ; restart làm mất RAM queue |
| Mất kết nối vài phút, cần giữ metrics qua restart | Disk buffer + persistent volume | Disk buffer experimental, không tự giới hạn disk usage |
| MQTT/Kafka broker giữ message | Tracking metrics + cấu hình redelivery của broker | Cần kiểm tra QoS/session/consumer group và ACK; có thể redeliver |
| Telegraf restart, plugin có state riêng | Statefile | Chỉ plugin hỗ trợ state; state được lưu khi agent kết thúc |
| Polling input bỏ lỡ khoảng thời gian agent dừng | Backfill từ nguồn có lịch sử hoặc hệ thống lưu riêng | Disk buffer không thể tạo lại dữ liệu chưa thu thập |
| InfluxDB trở lại nhưng backlog không giảm | Đo `μ` và `λ`; tăng throughput/capacity | Nếu tốc độ ghi không vượt tốc độ dữ liệu mới, queue không thể drain |
| Host/volume bị mất hoàn toàn | Broker/source replay hoặc bản sao lưu bên ngoài | Disk buffer trên cùng host không chống được mất volume |

## 12. Bài tập tự kiểm tra

### Bài 1 — Tính sức chịu outage của memory buffer

Một Telegraf output nhận 3.000 metrics/giây và có `metric_buffer_limit = 180000`. Ước lượng thời gian chịu outage trước khi buffer đầy.

**Đáp án:**

~~~text
T ≈ 180.000 / 3.000 = 60 giây
~~~

Nếu InfluxDB mất kết nối lâu hơn một phút và input vẫn tiếp tục phát, metrics cũ nhất sẽ bị loại khỏi memory buffer. Tăng giới hạn có thể kéo dài thời gian nhưng không bảo vệ dữ liệu qua restart.

### Bài 2 — Tính dung lượng disk buffer

Một agent ghi 1.500 metrics/giây, metric trung bình 240 byte, cần giữ outage 20 phút và chọn hệ số dự phòng 2. Tính dung lượng sơ bộ.

**Đáp án:**

~~~text
R × T × S × H
= 1.500 × 1.200 × 240 × 2
= 864.000.000 bytes
≈ 864 MB
~~~

Cần đo WAL thực tế, cộng overhead và dự phòng dung lượng cho filesystem, log và các output khác. Đây không phải một giới hạn disk buffer do Telegraf áp đặt.

### Bài 3 — Vì sao disk buffer chưa đủ cho MQTT restart?

Agent dùng disk buffer, đọc MQTT QoS 0 và bị reboot. Vì sao message được publish khi agent offline có thể không được nhận lại?

**Đáp án:** Disk buffer chỉ chứa metrics đã đi vào Telegraf. QoS 0 không yêu cầu broker giữ/giao lại message khi client offline. Cần QoS 1 hoặc 2, persistent session, client ID ổn định, publisher QoS phù hợp và broker có chính sách lưu message đủ dài.

### Bài 4 — Statefile có khôi phục backlog không?

Cấu hình `statefile` đã bật nhưng output InfluxDB ngừng hoạt động. Sau khi agent restart, queue metrics cũ trong RAM có tự xuất hiện lại không?

**Đáp án:** Không. Statefile lưu state của plugin có hỗ trợ, không lưu output buffer. Muốn giữ metrics chờ ghi qua restart, cần disk buffer và thư mục WAL còn nguyên. Nếu là queue input, cần thêm tracking/redelivery để nguồn gửi lại message chưa ACK.

### Bài 5 — Vì sao backlog không giảm dù server online?

Backlog là 2.400.000 metrics. Sau khi InfluxDB online, output ghi được 4.000 metrics/giây, trong khi input tiếp tục tạo 3.500 metrics/giây. Ước lượng thời gian drain.

**Đáp án:**

~~~text
T_drain = 2.400.000 / (4.000 - 3.500)
        = 4.800 giây
        = 80 phút
~~~

Nếu output chỉ ghi được 3.500 metrics/giây hoặc thấp hơn, backlog không giảm. Phải đo throughput thực tế, không chỉ kiểm tra endpoint đã trả lời health check.

### Bài 6 — Chọn cơ chế cho CPU polling

Telegraf thu thập CPU mỗi 10 giây. Agent bị tắt trong 5 phút, sau đó bật lại với disk buffer. Có thể kỳ vọng InfluxDB nhận đủ 30 mẫu CPU đã bỏ lỡ không?

**Đáp án:** Không. Khi agent dừng, polling input không thu thập các mẫu đó nên chúng chưa bao giờ vào disk buffer. Chỉ có thể bù nếu nguồn lịch sử hỗ trợ đọc lại hoặc dùng một hệ thống backfill riêng.

## 13. Ghi nhớ

- Memory buffer giữ metrics trong RAM, có giới hạn theo từng output và loại metrics cũ nhất khi đầy; nó không sống qua restart.
- Disk buffer `buffer_strategy = "disk"` lưu output backlog bằng WAL và đọc lại sau restart; có từ Telegraf 1.32, còn được tài liệu mô tả experimental.
- Disk buffer không tự giới hạn dung lượng đĩa. Theo dõi `buffer_directory`, free space, tốc độ thêm metrics và khả năng drain.
- Tracking metrics kết nối message nguồn với ACK sau khi output ghi thành công. Khi restart, tracking metadata cũ không được giữ; queue input cần redelivery từ broker.
- Với MQTT, cần QoS 1/2, persistent session, client ID ổn định, publisher QoS phù hợp và chính sách lưu message của broker.
- Statefile lưu state của plugin hỗ trợ khi Telegraf kết thúc; không phải output queue và không phải checkpoint phổ quát.
- Polling input không thể tự bù mẫu trong lúc agent dừng. Muốn backfill cần nguồn có lịch sử hoặc job riêng.
- Sau outage, backlog chỉ giảm khi tốc độ ghi thành công lớn hơn tốc độ metrics mới tiếp tục đến.

## Tài liệu tham khảo chính thức

1. [Telegraf — The data pipeline: output buffer, retry và disk buffer](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/)
2. [Telegraf — Metrics và tracking metrics](https://docs.influxdata.com/telegraf/v1/concepts/metrics/)
3. [Telegraf — Configuration: buffer_strategy, buffer_directory, buffer_disk_sync và statefile](https://docs.influxdata.com/telegraf/v1/configuration/)
4. [Telegraf — MQTT Consumer Input Plugin: QoS, persistent session, client ID và tracking](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/)
5. [Telegraf — Agent status CEL variables: output buffer và metrics dropped](https://docs.influxdata.com/telegraf/v1/agent-status-eval/variables/)
6. [Telegraf — Dedup Processor: state được lưu qua statefile](https://docs.influxdata.com/telegraf/v1/processor-plugins/dedup/)
7. [Telegraf v1.32 release notes: giới thiệu disk-backed metric buffer](https://docs.influxdata.com/telegraf/v1/about_the_project/release-notes-changelog/)
8. [Telegraf — InfluxDB v3 Output Plugin: sync và WAL persistence](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/)
9. [InfluxDB 3 Core — Configure Telegraf: output plugin và API tương thích](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/)

*Ví dụ output v3 yêu cầu Telegraf v1.38+. Disk buffer được giới thiệu ở v1.32 và vẫn cần kiểm thử trên đúng bản phát hành. Nội dung chưa qua vòng Content QA chuyên môn của STEP 6 NEW.*


