# Ngưỡng cảnh báo, thời gian duy trì và phát hiện mất dữ liệu

> **Chương:** Dashboard và cảnh báo  
> **Phạm vi:** Thiết kế điều kiện cảnh báo cho dữ liệu chuỗi thời gian: ngưỡng WARN/CRIT, điều kiện phải tồn tại đủ lâu trước khi báo, phát hiện một series hoặc thiết bị ngừng gửi dữ liệu, và xử lý độ trễ thu thập. Bài phân biệt cách triển khai trong InfluxDB 1.x với Kapacitor, InfluxDB 2.x với Checks/Flux, và InfluxDB 3 với Processing Engine plugins.
>
> **Kết quả cần đạt:** Chọn được ngưỡng và chu kỳ đánh giá hợp lý; phân biệt ngưỡng tức thời với điều kiện duy trì; cấu hình deadman cho heartbeat; hiểu cách đếm số lần vi phạm và thời lượng theo từng thế hệ; giảm cảnh báo giả do dữ liệu đến muộn hoặc dao động; và kiểm thử được cả trạng thái cảnh báo lẫn trạng thái phục hồi.

## 1. Ba câu hỏi khác nhau khi thiết kế một cảnh báo

Một cảnh báo vận hành tốt phải trả lời ba câu hỏi độc lập:

1. **Giá trị có vượt ngưỡng không?** Ví dụ CPU trung bình trên 80% là WARN, trên 95% là CRIT.
2. **Điều kiện có kéo dài đủ lâu không?** Một mẫu CPU 98% có thể chỉ là spike ngắn. Chỉ báo CRIT nếu trạng thái cao kéo dài ít nhất 5 phút hoặc xuất hiện trong số cửa sổ liên tiếp đã định.
3. **Dữ liệu có còn đến không?** Một thiết bị không gửi bản ghi nào khác với thiết bị gửi giá trị bằng 0. Deadman kiểm tra sự vắng mặt của bản ghi hoặc throughput thấp.

| Loại kiểm tra | Điều kiện | Ví dụ | Cơ chế phù hợp |
| --- | --- | --- | --- |
| Threshold | Giá trị đo nằm ngoài giới hạn | CPU > 95% | Threshold check/plugin |
| Persistence | Threshold vẫn đúng đủ lâu hoặc đủ số lần liên tiếp | CPU > 95% trong 5 phút | stateDuration, duration threshold, trigger_count |
| Deadman | Không có bản ghi trong khoảng thời gian cho phép | Heartbeat không đến trong 5 phút | Deadman check/plugin, Kapacitor deadman |
| Low throughput | Số bản ghi mỗi khoảng thấp hơn mức tối thiểu | Telegraf chỉ gửi 2 point/phút thay vì 60 | Kapacitor deadman hoặc kiểm tra count |
| Recovery | Giá trị quay lại vùng an toàn hoặc dữ liệu xuất hiện trở lại | CPU xuống dưới 75%, heartbeat hoạt động lại | OK/recovery status |

Không dùng một threshold check để thay cho deadman. Nếu cảm biến ngừng gửi, không có giá trị mới để so sánh với ngưỡng. Ngược lại, nếu cảm biến vẫn gửi đều nhưng field bằng 0, deadman không nên báo mất dữ liệu.

### 1.1. Ví dụ chuỗi thời gian

Giả sử một máy gửi CPU mỗi 30 giây:

~~~text
Thời gian       CPU       Heartbeat
10:00:00        42%       Có
10:00:30        44%       Có
10:01:00        97%       Có
10:01:30        98%       Có
10:02:00        96%       Có
10:02:30        97%       Có
10:03:00        95%       Có
10:03:30        45%       Có
~~~

Nếu chỉ kiểm tra CPU > 95%, hệ thống có thể gửi cảnh báo ngay ở 10:01. Nếu yêu cầu duy trì 2 phút, chỉ phát cảnh báo sau khi trạng thái vượt ngưỡng liên tục đủ thời lượng. Khi CPU trở lại 45%, cảnh báo cần chuyển về OK hoặc phát thông báo phục hồi.

Nếu từ 10:04 không còn bản ghi heartbeat, deadman cần phát hiện riêng. Không được hiểu việc CPU không có giá trị mới là CPU bằng 0.

---

## 2. Xây dựng ngưỡng có ý nghĩa

### 2.1. Chọn đúng measurement, field và tag set

Trước khi đặt ngưỡng, xác định chính xác:
- Measurement hoặc table chứa dữ liệu cần theo dõi.
- Field số cần đánh giá.
- Tag xác định đối tượng: host, device, site, service, sensor hoặc region.
- Chu kỳ thu thập dự kiến.
- Aggregation phù hợp: mean, max, min, count hoặc percentile.

Ví dụ Telegraf ghi CPU:

~~~text
cpu,cpu=cpu-total,host=app-01 usage_idle=4.2,usage_user=72.1,usage_system=18.4 1796630400000000000
~~~

Nếu mục tiêu là CPU utilization, cần đổi từ idle sang busy hoặc thu thập field usage_active nếu plugin/phiên bản đang dùng cung cấp field đó. Không đặt ngưỡng CPU > 80 lên usage_idle; ý nghĩa của hai field ngược nhau.

Ví dụ dữ liệu cảm biến:

~~~text
temperature,device_id=sensor-17,site=warehouse-a value=38.7
~~~

Ngưỡng nhiệt độ cần gắn với thiết bị hoặc nhóm thiết bị có cùng giới hạn vận hành. Một nhiệt độ 38.7°C có thể bình thường với máy móc này nhưng nguy hiểm với thiết bị khác.

### 2.2. Dùng nhiều mức severity

Nên có các mức rõ ràng:

| Mức | Mục đích | Ví dụ CPU utilization |
| --- | --- | ---: |
| OK | Trạng thái bình thường | < 75% |
| INFO | Cần quan sát | 75–80% |
| WARN | Có nguy cơ ảnh hưởng | >= 80% |
| CRIT/ERROR | Cần hành động ngay | >= 95% |

Đặt điều kiện không chồng lấn hoặc xác định thứ tự ưu tiên rõ ràng. Nếu một giá trị đồng thời thỏa WARN và CRIT, hệ thống phải phát mức nghiêm trọng hơn.

Ngưỡng ví dụ không phải chuẩn cho mọi workload. Hãy dùng dữ liệu lịch sử, SLO và giới hạn của ứng dụng để chọn mức phù hợp.

### 2.3. Aggregation và cửa sổ thời gian

Một điểm đơn lẻ có thể nhiễu. Aggregation giúp đánh giá xu hướng trong một cửa sổ:

- mean: tải trung bình trong cửa sổ.
- max: phát hiện spike; nhạy với một mẫu bất thường.
- min: phát hiện sụt áp hoặc nhiệt độ thấp bất thường.
- count: kiểm tra số lượng bản ghi/heartbeat.
- percentile: đánh giá latency theo phân phối, ví dụ p95 hoặc p99 nếu hệ query hỗ trợ phù hợp.

Ví dụ: CPU mean trên 80% trong cửa sổ 1 phút thường ít nhạy với một spike đơn lẻ hơn max. Ngược lại, với nhiệt độ tối đa hoặc áp suất vượt giới hạn an toàn, dùng max có thể phù hợp hơn.

Không nhầm:
- **Aggregation window:** khoảng dữ liệu được gom để tính một giá trị.
- **Evaluation cadence:** tần suất chạy check.
- **Persistence duration:** thời gian hoặc số lần điều kiện phải liên tiếp đúng.
- **Notification cadence:** tần suất rule gửi thông báo.

Bốn tham số này có thể khác nhau.

### 2.4. Hysteresis để tránh flapping

Nếu WARN bật tại 80% và tắt ngay khi CPU xuống dưới 80%, số liệu dao động 79.9–80.1% có thể tạo nhiều lần chuyển trạng thái.

Dùng hai ngưỡng:
- Bật WARN khi CPU >= 80%.
- Chỉ phục hồi về OK khi CPU <= 75%.

Khoảng cách giữa ngưỡng bật và ngưỡng phục hồi gọi là hysteresis. Nó giảm flapping khi số đo dao động quanh ranh giới.

Ví dụ:
- WARN bật ở 80%.
- CRIT bật ở 95%.
- CRIT hạ xuống WARN khi CPU < 90%.
- WARN hạ xuống OK khi CPU < 75%.

Nếu công cụ không hỗ trợ ngưỡng phục hồi riêng, có thể dùng custom check/state machine hoặc xử lý trạng thái ở tầng cảnh báo.

---

## 3. Thời gian duy trì: cadence, số lần và duration

### 3.1. Đừng coi số lần vi phạm là thời lượng tuyệt đối

Nếu dữ liệu đến mỗi 30 giây:
- 3 mẫu liên tiếp thường tương ứng khoảng 60 giây giữa mẫu đầu và mẫu thứ ba.
- 5 mẫu liên tiếp thường tương ứng khoảng 2 phút giữa mẫu đầu và mẫu thứ năm.

Không phải lúc nào số mẫu nhân chu kỳ cũng bằng thời gian duy trì. Điểm đầu tiên thường có duration bằng 0; khoảng cách thực tế giữa timestamp mới quyết định thời lượng.

Nếu dữ liệu đến không đều, “3 lần liên tiếp” có thể kéo dài 20 giây hoặc 10 phút. Khi yêu cầu là thời gian thật, ưu tiên duration dựa trên timestamp thay vì count đơn thuần.

### 3.2. Độ trễ phát hiện

Giả sử:
- dữ liệu đến mỗi 30 giây;
- check chạy mỗi 1 phút;
- cần trạng thái duy trì 5 phút;
- có offset 10 giây để chờ dữ liệu đến muộn.

Thời điểm cảnh báo thực tế có thể trễ hơn 5 phút vì phải chờ mẫu đủ điều kiện và lần check tiếp theo. Khi thiết kế SLA cảnh báo, tính cả:
1. chu kỳ thu thập;
2. aggregation window;
3. persistence duration;
4. evaluation cadence;
5. offset/late-data allowance;
6. thời gian gửi notification.

Không đặt mọi khoảng thời gian bằng nhau theo thói quen. Ví dụ check mỗi 5 phút nhưng muốn cảnh báo sau 1 phút là không khả thi với độ trễ thấp.

### 3.3. Count-based và time-based

| Cơ chế | Điều kiện | Khi phù hợp |
| --- | --- | --- |
| Consecutive count | N lần liên tiếp vượt ngưỡng | Dữ liệu có cadence ổn định |
| State duration | Trạng thái đúng liên tục trong X giây/phút | Cần biểu diễn thời gian duy trì thực |
| Scheduled trigger count | N lần đánh giá liên tiếp vi phạm | Cảnh báo theo lịch |
| Deadman duration | Không có dữ liệu trong X thời gian | Heartbeat/sensor/agent ngừng gửi |

Nếu chu kỳ thu thập thay đổi theo thiết bị, dùng duration thay vì suy luận từ count.

---

## 4. Phát hiện mất dữ liệu đúng cách

### 4.1. Heartbeat là tín hiệu sống riêng

Đối với sensor hoặc agent, nên có một bản ghi heartbeat định kỳ, tách biệt với giá trị nghiệp vụ. Ví dụ:

~~~text
heartbeat,device_id=sensor-17,site=warehouse-a alive=1i
~~~

Thiết bị gửi heartbeat mỗi phút. Nếu không có bản ghi mới trong 5 phút, deadman có thể phát cảnh báo.

Heartbeat giúp phân biệt:
- Thiết bị vẫn hoạt động nhưng giá trị đo bằng 0.
- Thiết bị không đo được giá trị nhưng vẫn gửi trạng thái.
- Telegraf/agent không gửi dữ liệu.
- Đường truyền hoặc InfluxDB không nhận được dữ liệu.

Nếu chỉ dùng một measurement nhiệt độ, hệ thống khó phân biệt “nhiệt độ không đổi” với “sensor mất kết nối” nếu sensor không phát bản ghi khi giá trị không đổi.

### 4.2. Xác định series nào được kỳ vọng

Deadman thường đánh giá các series đã xuất hiện hoặc có trong tập truy vấn. Nếu một host chưa từng gửi bất kỳ point nào, nó có thể không có group để đánh giá.

Để phát hiện thiết bị mới chưa từng gửi:
- Duy trì danh sách inventory thiết bị kỳ vọng.
- Sinh heartbeat từ control plane hoặc provisioning service.
- So sánh inventory với danh sách series đang gửi.
- Tạo check cho từng nhóm thiết bị có lịch hoạt động xác định.

Không kết luận “mọi thiết bị đều khỏe” chỉ vì deadman không trả kết quả; có thể query không có group nào.

### 4.3. Phân biệt zero với no row

| Quan sát | Ý nghĩa |
| --- | --- |
| Bản ghi có value = 0 | Dữ liệu đã đến, giá trị bằng 0 |
| Bản ghi có status = offline | Thiết bị đã gửi trạng thái offline |
| Không có bản ghi trong cửa sổ | Không quan sát thấy dữ liệu trong khoảng đó |
| Không có series trong query result | Có thể chưa từng gửi, bị filter sai hoặc nằm ngoài retention |

Không dùng fill(value: 0) hoặc thay null bằng 0 trước deadman nếu việc đó khiến query tạo ra giá trị giả và che mất sự vắng mặt của bản ghi.

### 4.4. Dữ liệu đến muộn và lệch đồng hồ

Một point có timestamp cũ có thể đến sau thời điểm check. Nếu check đánh giá cửa sổ ngay khi kết thúc, nó có thể phát deadman giả.

Cách giảm false positive:
- Đặt offset để check chạy trễ sau khi cửa sổ kết thúc.
- Đồng bộ NTP trên agent và server.
- Xác định late-data allowance theo đường truyền.
- Chọn window đủ dài so với chu kỳ thu thập.
- Theo dõi timestamp event và thời điểm ingest nếu pipeline lưu cả hai.

Offset làm chậm cảnh báo nhưng giảm báo nhầm. Không tăng offset quá dài nếu mục tiêu là phát hiện sự cố nhanh.

### 4.5. Bảo trì và giờ không hoạt động

Một sensor chỉ hoạt động trong ca ngày không nên bị deadman cảnh báo ban đêm. Có thể:
- Giới hạn lịch kiểm tra theo thời gian hoạt động.
- Dùng tag/metadata trạng thái bảo trì.
- Tạm disable check trong maintenance window.
- Tạo inventory riêng cho thiết bị đang được kỳ vọng gửi.

Deadman không tự biết lịch bảo trì nếu dữ liệu hoặc cấu hình không thể hiện điều đó.

---

## 5. InfluxDB 2.x: Threshold Check và Deadman Check

InfluxDB OSS v2 có pipeline monitoring/alerting gồm:
1. Check truy vấn dữ liệu và gán status.
2. Status được ghi vào measurement statuses trong bucket hệ thống _monitoring.
3. Notification rule đọc status và điều kiện tag/status.
4. Notification endpoint gửi thông báo tới dịch vụ ngoài.
5. Notification history được lưu trong measurement notifications của _monitoring.

### 5.1. Threshold Check trong UI

Trong InfluxDB OSS v2:
1. Mở Alerts > Alerts.
2. Chọn Create và chọn Threshold Check.
3. Chọn bucket, measurement, field và tag set cần theo dõi.
4. Chọn aggregate function và aggregate interval.
5. Đặt Schedule Every trùng với interval aggregation.
6. Đặt Offset nếu dữ liệu có thể đến muộn.
7. Định nghĩa WARN, CRIT, INFO và OK.
8. Đặt status message template.

Threshold check hỗ trợ điều kiện trên, dưới, trong hoặc ngoài khoảng giá trị. Kết quả status được ghi vào cột _level; message được ghi vào _message.

Ví dụ:
- Query field cpu_usage.
- Aggregate mean mỗi 1 phút.
- Schedule Every 1 phút.
- WARN khi mean > 80.
- CRIT khi mean > 95.
- OK khi mean <= 75.

Offset trì hoãn thực thi để chờ late data; offset phải ngắn hơn check interval. Offset không thay đổi khoảng thời gian query.

**Lưu ý:** UI Threshold Check có schedule và aggregation interval; trường duration for trong giao diện Deadman Check là thời gian vắng dữ liệu. Đừng nhầm trường deadman for với một bộ đếm persistence có sẵn cho mọi threshold. Nếu cần một threshold phải duy trì đủ lâu, dùng Flux stateDuration hoặc custom check.

### 5.2. Deadman Check trong UI

Deadman Check phát status khi một series hoặc group không báo dữ liệu trong khoảng thời gian chỉ định.

Cấu hình:
- Query chọn bucket, measurement, field và tag set.
- Schedule Every xác định tần suất đánh giá.
- Offset chờ dữ liệu đến muộn.
- Trường for xác định thời gian không có dữ liệu trước khi đổi status.
- Set status chọn WARN hoặc CRIT cho series chết.
- And stop checking after xác định thời điểm ngừng tiếp tục kiểm tra series đó.

Ví dụ:
- Sensor gửi mỗi phút.
- Schedule Every = 1m.
- Offset = 10s.
- Deadman for = 5m.
- Status = CRIT.

Khi sensor không báo trong khoảng 5 phút theo logic check, trạng thái deadman chuyển sang CRIT. Hãy kiểm tra thực tế lịch chạy và late-data allowance trước khi coi 5 phút là độ trễ chính xác tuyệt đối.

### 5.3. Flux stateDuration để đo threshold persistence

Flux stateDuration() tính tổng thời gian liên tiếp mà predicate đúng. Với mỗi record liên tiếp thỏa điều kiện, thời lượng tăng theo khoảng cách timestamp giữa các record. Khi predicate sai, duration reset thành -1.

Ví dụ query tính thời gian CPU cao:

~~~flux
from(bucket: "telegraf")
    |> range(start: -10m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user" and
        r.cpu == "cpu-total"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r._value > 80.0,
        column: "cpu_high_seconds",
        unit: 1s
    )
    |> last()
~~~

Kết quả có một dòng mới nhất cho mỗi host:
- cpu_high_seconds = 0 ở record đầu tiên thỏa điều kiện.
- Duration tăng theo chênh lệch timestamp của các record liên tiếp.
- Duration = -1 khi giá trị không còn vượt 80%.

Để coi CPU cao liên tục 5 phút, điều kiện là cpu_high_seconds >= 300.

**Giới hạn quan trọng:** stateDuration() chỉ tính dựa trên các record thực sự có mặt. Nếu hai record cách nhau 5 phút và cả hai đều cao, hàm có thể cộng khoảng cách timestamp; nó không chứng minh thiết bị đã gửi đủ dữ liệu trong toàn bộ 5 phút. Hãy kiểm tra cadence hoặc kết hợp deadman/heartbeat để phát hiện khoảng trống.

### 5.4. Gắn stateDuration vào custom check

Một custom Flux task có thể dùng stateDuration để tạo status:

~~~flux
import "influxdata/influxdb/monitor"

option task = {
    name: "cpu-high-for-five-minutes",
    every: 1m,
    offset: 10s,
}

from(bucket: "telegraf")
    |> range(start: -10m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user" and
        r.cpu == "cpu-total"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r._value > 80.0,
        column: "cpu_high_seconds",
        unit: 1s
    )
    |> last()
    |> monitor.check(
        crit: (r) => r.cpu_high_seconds >= 300,
        warn: (r) =>
            r.cpu_high_seconds >= 180 and
            r.cpu_high_seconds < 300,
        ok: (r) => r.cpu_high_seconds < 180,
        messageFn: (r) =>
            "CPU high duration is " + string(v: r.cpu_high_seconds) + " seconds",
        data: {
            _check_id: "cpu_high_5m",
            _check_name: "CPU above 80 percent for five minutes",
            _type: "custom",
            tags: {},
        },
    )
~~~

Task chạy mỗi phút và có offset 10 giây. Nó đọc 10 phút gần nhất, tính duration theo từng host, lấy record mới nhất rồi gán status.

Sau khi tạo custom check:
- Kiểm tra status trong _monitoring.
- Tạo notification rule dựa trên status và tag.
- Đặt Schedule Every/Offset cho notification rule.
- Chọn endpoint nhận thông báo.
- Kiểm thử cả lúc chuyển WARN/CRIT và lúc trở về OK.

Nếu muốn chỉ phát thông báo khi mức status thay đổi, Flux có monitor.stateChangesOnly() để lấy các record đại diện cho thay đổi trạng thái trong custom notification pipeline. Đừng nhầm nó với stateDuration(): stateChangesOnly giảm lặp thông báo, còn stateDuration quyết định điều kiện đã kéo dài bao lâu.

### 5.5. Flux monitor.deadman() để kiểm tra dữ liệu vắng mặt

Ví dụ kiểm tra heartbeat của từng host:

~~~flux
import "date"
import "influxdata/influxdb/monitor"

from(bucket: "telegraf")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "heartbeat" and
        r._field == "alive"
    )
    |> group(columns: ["host"])
    |> monitor.deadman(
        t: date.add(d: -5m, to: now())
    )
~~~

monitor.deadman() giữ record mới nhất của mỗi group và thêm cột dead:
- dead = false nếu có record sau thời điểm t.
- dead = true nếu record mới nhất không sau thời điểm t.

Query chỉ có thể đánh giá group có record trong input. Host chưa từng gửi heartbeat có thể không xuất hiện trong kết quả. Dùng inventory hoặc expected-host list để phát hiện cả thiết bị chưa bao giờ báo.

### 5.6. Notification rule và endpoint

Sau khi check ghi status:
1. Tạo notification endpoint, ví dụ Slack, PagerDuty hoặc HTTP.
2. Tạo notification rule.
3. Đặt Schedule Every và Offset.
4. Điều kiện chọn status như warn hoặc crit.
5. Có thể lọc thêm tag host, service, site.
6. Chọn endpoint và message template.

Status check và notification rule là hai tầng riêng. Check quyết định dữ liệu có bất thường; notification rule quyết định khi nào và gửi đi đâu.

---

## 6. InfluxDB 3 Core/Enterprise: Processing Engine plugins

InfluxDB 3 dùng mô hình khác InfluxDB 2. Các ví dụ bên dưới dựa trên official Processing Engine plugins, không phải Flux Tasks hoặc UI Checks của InfluxDB 2.

Các plugin Threshold Deadman Checks và State Change được tài liệu InfluxDB 3 Core công bố cho Core/Enterprise có bật Processing Engine. Việc gửi notification cần Notification Sender/Notifier plugin và cấu hình channel tương ứng.

### 6.1. Threshold Deadman Checks plugin

Plugin này hỗ trợ:
- Scheduled aggregation threshold checks.
- Real-time threshold checks khi có data write.
- Deadman detection khi measurement không còn dữ liệu.
- Severity nhiều mức.
- trigger_count cho các lần vi phạm liên tiếp.

Các tham số quan trọng:

| Tham số | Ý nghĩa |
| --- | --- |
| measurement | Measurement/table cần theo dõi |
| field_aggregation_values | Điều kiện threshold dựa trên aggregation cho scheduled check |
| field_conditions | Điều kiện threshold theo field khi có data write |
| window | Khoảng thời gian kiểm tra data presence |
| interval | Khoảng DATE_BIN để aggregate |
| deadman_check | Bật kiểm tra dữ liệu vắng mặt |
| trigger_count | Số lần vi phạm liên tiếp trước khi gửi alert |
| senders | Kênh notification như Slack, Discord hoặc HTTP |

Các đơn vị window/interval được tài liệu hóa gồm giây, phút, giờ, ngày và tuần.

### 6.2. Scheduled threshold check

Ví dụ theo dõi CPU trung bình và bộ nhớ cực đại:

~~~bash
influxdb3 create trigger \
  --database monitoring \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "every:5m" \
  --trigger-arguments "measurement=system_metrics,senders=slack,field_aggregation_values='cpu_usage:avg@>=80-WARN cpu_usage:avg@>=95-ERROR memory_usage:max@>=90-WARN',window=5min,interval=1min,trigger_count=3,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  system_threshold_monitor

influxdb3 enable trigger \
  --database monitoring \
  system_threshold_monitor
~~~

Cách đọc cấu hình:
- Trigger chạy mỗi 5 phút.
- Plugin xét dữ liệu trong window 5 phút.
- DATE_BIN chia dữ liệu theo interval 1 phút.
- CPU mean >= 80 tạo WARN; >= 95 tạo ERROR.
- Memory max >= 90 tạo WARN.
- trigger_count = 3 yêu cầu các lần breach liên tiếp theo row identifier.

Trong scheduled mode, threshold check đếm các bin vi phạm liên tiếp, kể cả các bin trong cùng một lần chạy. Vì vậy không thể luôn diễn giải trigger_count = 3 là “3 lần chạy” hoặc “15 phút”. Hãy tính theo interval và window thực tế.

### 6.3. Real-time threshold theo data write

Nếu muốn đánh giá ngay khi dữ liệu được ghi:

~~~bash
influxdb3 create trigger \
  --database applications \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "all_tables" \
  --trigger-arguments "measurement=response_times,field_conditions=latency>500-WARN:latency>1000-ERROR:error_rate>0.05-CRITICAL,senders=slack,trigger_count=2,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  app_performance_monitor

influxdb3 enable trigger \
  --database applications \
  app_performance_monitor
~~~

Trigger all_tables chạy theo write event. trigger_count = 2 yêu cầu hai match liên tiếp theo row identifier. Đây là số lần match, không phải một duration cố định nếu cadence write thay đổi.

### 6.4. Deadman check theo lịch

Ví dụ heartbeat dự kiến mỗi phút, cảnh báo khi không có dữ liệu:

~~~bash
influxdb3 create trigger \
  --database sensors \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "every:5m" \
  --trigger-arguments "measurement=heartbeat,senders=slack,window=5min,deadman_check=true,trigger_count=2,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  heartbeat_deadman

influxdb3 enable trigger \
  --database sensors \
  heartbeat_deadman
~~~

Trong cấu hình này:
- Mỗi 5 phút có một lần scheduled run.
- Plugin kiểm tra dữ liệu trong window 5 phút.
- deadman_check bật phát hiện data absence.
- trigger_count = 2 yêu cầu hai lần chạy liên tiếp không thấy data trước khi cảnh báo.

Thời gian thực tế xấp xỉ hai lần cadence chạy, cộng với window và scheduler delay. Không coi đây là deadline chính xác đến từng giây.

### 6.5. State Change plugin: duration-based threshold

Official State Change plugin hỗ trợ field_thresholds theo số lần hoặc duration khi xử lý data write.

Ví dụ theo dõi field status giữ giá trị error trong 5 phút:

~~~bash
influxdb3 create trigger \
  --database applications \
  --path "gh:influxdata/state_change/state_change_check_plugin.py" \
  --trigger-spec "all_tables" \
  --trigger-arguments "measurement=app_health,field_thresholds=status:error:5min,senders=slack,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  app_status_error_5m

influxdb3 enable trigger \
  --database applications \
  app_status_error_5m
~~~

Format time-based threshold trong plugin là field, value, duration. Ví dụ status:error:5min có nghĩa theo dõi field status ở giá trị error trong 5 phút theo semantics của plugin.

Plugin cũng hỗ trợ count-based threshold. Ví dụ cấu hình temp:30:10 biểu diễn điều kiện giá trị temp ở mức 30 xuất hiện 10 lần liên tiếp theo định dạng plugin. Không thay duration bằng count khi tốc độ write không ổn định.

Các đơn vị duration được tài liệu hóa gồm microsecond, millisecond, second, minute, hour, day và week.

Trigger State Change dùng ở chế độ all_tables được gọi khi có data write. Vì vậy, duration threshold của plugin đánh giá trạng thái khi có bản ghi mới; nếu luồng ngừng ghi hoàn toàn, không có write mới để kích hoạt lần đánh giá tiếp theo. Hãy ghép nó với scheduled Deadman Check nếu cần phát hiện cả trường hợp thiết bị im lặng.

### 6.6. State Change stability và flapping

State Change plugin có:
- state_change_window: số giá trị gần nhất dùng để đánh giá độ ổn định.
- state_change_count: số lần thay đổi trong stability window khiến notification bị suppress.

Stability check chỉ hoạt động khi state_change_window >= 2. Mặc định 1 nghĩa là không bật bộ lọc này. Ví dụ state_change_window = 5 và state_change_count = 3 sẽ suppress notification khi cửa sổ có 3 lần thay đổi; tức là dung sai hai lần flip trước khi suppress.

Không dùng stability filter để thay cho duration persistence. Duration kiểm tra trạng thái tồn tại đủ lâu; stability filter giảm nhiễu do trạng thái đổi qua lại.

### 6.7. Cài đặt và gửi notification trên InfluxDB 3

Các plugin cần:
- InfluxDB 3 Core/Enterprise với Processing Engine bật.
- Plugin directory được cấu hình khi chạy server.
- Các Python package mà plugin yêu cầu.
- Notification Sender/Notifier plugin nếu gửi ra Slack, Discord, HTTP, SMS hoặc WhatsApp.

Ví dụ cài dependencies cho Threshold Deadman Checks và Notifier trong môi trường InfluxDB 3 Core:

~~~bash
influxdb3 install package "influxdata-plugin-utils>=0.3.0"
influxdb3 install package requests
influxdb3 install package httpx
~~~

Plugin SMS/WhatsApp qua Twilio cần thêm package twilio và credentials tương ứng. Tên package và requirements phải được đối chiếu với phiên bản plugin đang triển khai.

Threshold Deadman Checks và State Change plugin dùng các channel theo notifier. Không coi trigger đã enable là chắc chắn gửi được message; phải kiểm tra notifier plugin, webhook, credential và plugin logs.

Không hard-code webhook token/credential vào file cấu hình hoặc source control. Dùng environment variables/secret manager và quyền token tối thiểu cần thiết.

---

## 7. InfluxDB 1.x: Kapacitor

InfluxDB 1.x thường dùng Kapacitor/TICKscript cho stream/batch processing và alerting. Threshold, persistence và deadman được tạo ở Kapacitor; InfluxDB lưu time-series data.

### 7.1. stateDuration cho trạng thái duy trì

Ví dụ CPU idle thấp liên tục:

~~~text
var cpu = stream
    |from()
        .measurement('cpu')
    |where(lambda: "cpu" == 'cpu-total')
    |groupBy('host')

cpu
    |stateDuration(lambda: "usage_idle" <= 10)
        .unit(1m)
    |alert()
        .warn(lambda: "state_duration" >= 1)
        .crit(lambda: "state_duration" >= 5)
        .stateChangesOnly()
        .slack()
~~~

Giải thích:
- stateDuration tạo field state_duration.
- unit(1m) biểu diễn duration theo phút.
- WARN khi idle <= 10% kéo dài ít nhất 1 phút.
- CRIT khi trạng thái kéo dài ít nhất 5 phút.
- stateChangesOnly chỉ gửi event khi mức cảnh báo thay đổi, giảm lặp notification.

Ví dụ dùng usage_idle thấp để đại diện CPU busy cao. Nếu đo field khác, điều chỉnh predicate đúng semantics của field.

### 7.2. Deadman theo throughput

Kapacitor có helper deadman(threshold, interval). Nó phát alert khi throughput giảm dưới ngưỡng số point trong khoảng kiểm tra.

Ví dụ tài liệu:

~~~text
var data = stream
    |from()
        .measurement('cpu')

data
    |deadman(100.0, 10 s)
        .slack()
        .channel('#dead_tasks')
~~~

Ngưỡng 100 point/10 giây là ví dụ. Trong production, chọn theo throughput tối thiểu bình thường của stream. Nếu chỉ cần phát hiện im lặng, đặt ngưỡng phù hợp với số point kỳ vọng trong mỗi interval và kiểm tra ranh giới thực tế.

### 7.3. stateDuration không phát hiện mất dữ liệu

Kapacitor StateDurationNode chỉ tạo output khi nhận point. Nếu không có dữ liệu mới, nó không tự giả định rằng trạng thái trước đó vẫn tiếp diễn và không tính được duration tiếp theo.

Vì vậy:
- Dùng stateDuration để đo một trạng thái được quan sát qua các point.
- Dùng deadman để phát hiện throughput giảm hoặc ngừng gửi.
- Dùng cả hai nếu cần cảnh báo “CPU cao liên tục” và “agent ngừng gửi”.

Không cố dùng stateDuration làm deadman. Không có point thì stateDuration không có sự kiện để đánh giá.

### 7.4. Chống lặp cảnh báo

Kapacitor AlertNode hỗ trợ stateChangesOnly(). Khi bật, event chỉ được gửi khi trạng thái OK/INFO/WARNING/CRITICAL thay đổi. Có thể đặt maxInterval để vẫn gửi nhắc lại nếu đã quá lâu kể từ lần alert trước.

Phân biệt:
- stateDuration quyết định bao lâu mới đủ điều kiện cảnh báo.
- stateChangesOnly quyết định khi nào gửi event theo thay đổi trạng thái.
- deadman quyết định throughput thấp hoặc dữ liệu ngừng đến.

---

## 8. So sánh cơ chế theo thế hệ

| Nhu cầu | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| Threshold tức thời | Kapacitor AlertNode | UI Threshold Check hoặc Flux monitor.check | Threshold Deadman Checks data-write trigger |
| Aggregated threshold | Kapacitor batch/stream pipeline | Threshold Check với aggregate interval | Threshold Deadman Checks scheduled trigger |
| Duy trì theo thời gian | Kapacitor stateDuration | Flux stateDuration | State Change plugin field_thresholds duration |
| Duy trì theo số lần | Kapacitor stateCount hoặc custom logic | Flux stateCount/custom task | trigger_count hoặc count-based field_thresholds |
| Phát hiện mất dữ liệu | Kapacitor deadman | UI Deadman Check hoặc monitor.deadman | Threshold Deadman Checks deadman_check |
| Gửi notification | Kapacitor handlers | Notification endpoints/rules | Notifier plugin và sender channels |

Không copy nguyên cấu hình giữa các thế hệ:
- InfluxDB 1 dùng TICKscript/Kapacitor.
- InfluxDB 2 dùng Checks, Flux tasks và notification pipeline.
- InfluxDB 3 dùng Processing Engine triggers/plugins; SQL/InfluxQL là query languages chính, không dùng Flux Check UI của v2 như thể nó là API v3.

---

## 9. Chọn tham số để tránh false positive và false negative

### 9.1. Chọn window so với sample interval

Ví dụ sensor gửi mỗi 60 giây:
- window 1 phút quá sát; chỉ một lần trễ có thể tạo deadman.
- window 3–5 phút dung sai một vài lần gửi trễ.
- window 30 phút phát hiện chậm và có thể không phù hợp với cảnh báo sự cố nhanh.

Chọn window theo:
- Sample interval thực tế.
- P95/P99 ingestion delay.
- Mạng có mất gói hay không.
- Mức độ quan trọng của sensor.
- Thời gian đội vận hành chấp nhận phát hiện.

### 9.2. Chọn trigger_count theo cadence

Nếu scheduled trigger chạy mỗi 5 phút và deadman cần hai lần chạy không có data, thời gian phát hiện gần 10 phút cộng scheduler/window delay.

Nếu trigger_count = 3 cho scheduled threshold và interval aggregation là 1 phút, plugin có thể đếm ba bin vi phạm liên tiếp trong một lần chạy. Đừng nhân trigger_count với 5 phút của trigger schedule trong trường hợp này.

Đọc semantics của plugin trước khi chuyển số lần thành duration.

### 9.3. Dùng offset cho late data

Nếu Telegraf gửi theo phút nhưng có thể trễ 20 giây:
- check interval: 1 phút.
- offset: 20–30 giây.
- query range phải phù hợp execution time và window.

Trong InfluxDB 2, offset phải ngắn hơn check interval. Offset trì hoãn task để dữ liệu đến muộn có thời gian xuất hiện; nó không thay đổi queried time range.

Trong InfluxDB 3 scheduled trigger, chọn window và lịch chạy phù hợp với thời điểm ingest; nếu plugin không có offset riêng cho trigger, đưa late-data allowance vào window/cadence và kiểm thử.

### 9.4. Hysteresis và recovery

Một cảnh báo cần có điều kiện phục hồi rõ ràng:
- CRIT bật khi >= 95%.
- CRIT hạ khi < 90%.
- WARN bật khi >= 80%.
- WARN hạ khi < 75%.

Nếu plugin chỉ hỗ trợ một predicate, có thể tạo các mức hoặc state riêng; không tạo nhiều rule trùng nhau mà không có deduplication.

### 9.5. Grouping theo tag

Deadman phải đánh giá đúng series cần theo dõi:
- Group theo host/device_id.
- Giữ tag site/service để lọc notification.
- Không group quá rộng làm mất khả năng phát hiện từng thiết bị.
- Không đưa tag có cardinality cao không cần thiết vào trạng thái/alert identity.

Nếu gom tất cả host vào một group, một host vẫn gửi dữ liệu có thể che việc host khác đã mất kết nối.

---

## 10. Thiết kế thông báo và trạng thái phục hồi

### 10.1. Message phải giúp hành động

Một thông báo tốt nên có:
- Check name.
- Severity.
- Host/device/service/site.
- Giá trị hiện tại.
- Ngưỡng.
- Duration hoặc số lần vi phạm.
- Thời điểm bắt đầu/đánh giá.
- Link tới dashboard hoặc runbook.

Ví dụ:

~~~text
[CRIT] CPU cao liên tục
Host: app-01
Giá trị: 97.4%
Ngưỡng: 95%
Duy trì: 5 phút
Bắt đầu: 2026-12-07T08:15:00Z
Hành động: kiểm tra tải process và hàng đợi request
~~~

Với deadman:

~~~text
[CRIT] Mất heartbeat
Device: sensor-17
Site: warehouse-a
Chu kỳ dự kiến: 60 giây
Không nhận dữ liệu trong: 5 phút
Hành động: kiểm tra nguồn điện, mạng và Telegraf agent
~~~

### 10.2. Tách cảnh báo và phục hồi

Một rule nên có trạng thái:
- OK.
- WARN.
- CRIT.
- RECOVERED hoặc chuyển về OK.

Khi dữ liệu trở lại, deadman cần chuyển về trạng thái sống. Khi metric xuống dưới ngưỡng phục hồi, threshold cần chuyển về OK/WARN thấp hơn.

Nếu notification pipeline chỉ gửi trạng thái lỗi mà không gửi recovery, người trực có thể tiếp tục xử lý một cảnh báo đã hết hiệu lực.

### 10.3. Chống notification storm

Giảm thông báo lặp bằng:
- stateChangesOnly hoặc cơ chế dedup tương đương.
- Gộp alert theo service/site.
- Giới hạn số notification mỗi khoảng.
- Hysteresis.
- Thời gian duy trì.
- Severity routing: WARN vào kênh theo dõi, CRIT vào kênh on-call.
- Repeat interval nếu sự cố chưa phục hồi.

Không đặt trigger_count quá lớn chỉ để giảm thông báo; làm vậy có thể khiến phát hiện sự cố chậm ngoài SLO.

---

## 11. Kiểm thử cảnh báo

Một cấu hình alert chưa được coi là hoàn tất nếu chỉ thấy trigger đã tạo. Phải kiểm tra cả đầu vào, status, notification và recovery.

### 11.1. Test threshold

1. Ghi giá trị bình thường.
2. Ghi một spike ngắn hơn persistence duration.
3. Xác nhận không phát CRIT nếu điều kiện yêu cầu duy trì.
4. Ghi giá trị vượt ngưỡng đủ lâu.
5. Xác nhận đúng severity và message.
6. Hạ xuống dưới recovery threshold.
7. Xác nhận status phục hồi.

### 11.2. Test deadman

1. Gửi heartbeat theo cadence bình thường.
2. Xác nhận trạng thái sống.
3. Dừng agent hoặc ngắt luồng dữ liệu trong môi trường test.
4. Chờ hết deadman window/for duration.
5. Xác nhận cảnh báo.
6. Khôi phục agent.
7. Xác nhận trạng thái phục hồi.

### 11.3. Test late data

1. Tạo một point có timestamp thuộc cửa sổ trước nhưng gửi trễ.
2. Kiểm tra check có chạy trước khi point đến hay không.
3. Điều chỉnh offset/window.
4. Xác nhận không báo deadman giả do độ trễ bình thường.

### 11.4. Test flapping

Ghi giá trị dao động quanh ngưỡng:
- 79.9%.
- 80.1%.
- 79.8%.
- 80.2%.

Kiểm tra hysteresis và state-change suppression. Nếu alert bật/tắt liên tục, điều chỉnh ngưỡng phục hồi hoặc persistence.

### 11.5. Test thiết bị chưa từng gửi

Tạo một device_id trong inventory nhưng không ghi heartbeat lần nào. Xác nhận hệ thống có cách phát hiện device chưa từng xuất hiện; deadman chỉ dựa trên series đã thấy có thể không phát hiện trường hợp này.

---

## 12. Sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Threshold báo ngay sau một spike | Chưa có persistence hoặc aggregation window quá ngắn | Dùng duration/count phù hợp |
| Cảnh báo trễ hơn dự kiến | Evaluation cadence, offset hoặc trigger_count lớn | Tính lại tổng độ trễ |
| Deadman không báo khi host tắt | Query không có group cho host đó hoặc inventory chưa được theo dõi | Duy trì expected-host list/heartbeat |
| Deadman báo khi thiết bị vẫn chạy | Late data, offset quá ngắn hoặc timestamp sai | Đồng bộ clock và tăng late-data allowance |
| Không báo khi field bằng 0 | Check nhầm zero với missing data | Dùng heartbeat và deadman riêng |
| Cảnh báo lặp mỗi chu kỳ | Thiếu state-change suppression hoặc dedup | Dùng stateChangesOnly, dedup hoặc repeat interval |
| Threshold không phục hồi | Không có OK predicate hoặc recovery threshold | Định nghĩa điều kiện phục hồi |
| Nhiều host gộp chung thành một alert | Grouping/tag set không đúng | Group theo host/device |
| v3 trigger tạo nhưng không gửi Slack | Chưa cài/enable Notifier plugin hoặc webhook sai | Kiểm tra Processing Engine, plugin logs và channel config |
| v3 threshold_count không khớp thời gian | Nhầm scheduled run với DATE_BIN intervals | Đọc semantics trigger_count và interval |
| Kapacitor stateDuration không báo khi dữ liệu dừng | StateDuration chỉ đánh giá khi có point | Bổ sung deadman |
| Flux stateDuration tính thời gian quá dài | Timestamp giữa hai point cách xa do thiếu sample | Kiểm tra cadence và kết hợp deadman |

---

## 13. Bài thực hành: CPU cao 5 phút và mất heartbeat 5 phút

Giả sử:
- Host app-01 gửi CPU metrics mỗi 30 giây.
- Device sensor-17 gửi heartbeat mỗi 60 giây.
- WARN CPU khi > 80%.
- CRIT CPU khi > 95% trong 5 phút.
- Deadman khi sensor không gửi heartbeat trong 5 phút.
- Recovery CPU khi < 75%.

### Bước 1 — Xác nhận dữ liệu đầu vào

Đảm bảo CPU measurement có tag host và field số. Heartbeat có tag device_id/site và field alive.

~~~text
cpu,host=app-01 usage_user=82.5,cpu=cpu-total
heartbeat,device_id=sensor-17,site=warehouse-a alive=1i
~~~

### Bước 2 — Chọn evaluation cadence

- CPU sample interval: 30 giây.
- CPU evaluation: 1 phút.
- CPU persistence: 5 phút.
- Heartbeat interval: 60 giây.
- Deadman window: 5 phút.
- Late-data offset: xác định từ ingestion latency đo thực tế.

### Bước 3 — Chọn engine theo server

- InfluxDB 1.x: Kapacitor stateDuration cho CPU, deadman cho heartbeat.
- InfluxDB 2.x: Flux stateDuration/custom check cho CPU, Deadman Check cho heartbeat.
- InfluxDB 3: State Change plugin duration threshold cho trạng thái/field phù hợp, Threshold Deadman Checks cho scheduled aggregation và missing data.

### Bước 4 — Kiểm tra severity và recovery

Đưa CPU lên 82%, sau đó 97% liên tục 5 phút. Xác nhận WARN/CRIT đúng. Hạ CPU xuống 70% và xác nhận phục hồi.

### Bước 5 — Dừng heartbeat

Ngừng gửi heartbeat sensor-17 trong môi trường test. Xác nhận deadman phát cảnh báo sau thời gian đã cấu hình. Gửi lại heartbeat và xác nhận recovery.

### Bước 6 — Kiểm tra log và lịch sử

- Xem check status.
- Xem notification history hoặc trigger logs.
- Xác nhận tag host/device đúng.
- Đối chiếu thời gian alert với timestamp point và thời điểm ingest.

### Tiêu chí hoàn thành

- [ ] Phân biệt threshold, persistence và deadman.
- [ ] Chọn đúng measurement, field và tag set.
- [ ] Dùng aggregation phù hợp với loại metric.
- [ ] Tính được độ trễ từ cadence, window, offset và persistence.
- [ ] Thiết kế WARN/CRIT và recovery/hysteresis.
- [ ] Biết threshold UI và Deadman Check trong InfluxDB 2.
- [ ] Biết stateDuration và monitor.deadman trong Flux.
- [ ] Biết State Change và Threshold Deadman Checks plugins trong InfluxDB 3.
- [ ] Biết Kapacitor stateDuration và deadman trong InfluxDB 1.x.
- [ ] Phân biệt count-based với time-based threshold.
- [ ] Phân biệt giá trị 0 với không có record.
- [ ] Phát hiện thiết bị chưa từng gửi bằng inventory/expected series.
- [ ] Kiểm tra late data và offset.
- [ ] Có kiểm thử threshold, recovery, deadman và flapping.

---

## 14. Checklist production

### Threshold và persistence

- [ ] Measurement/field/tag set đúng.
- [ ] Aggregation window phù hợp với dữ liệu.
- [ ] WARN/CRIT có severity rõ ràng.
- [ ] Persistence dùng duration hoặc count đúng semantics.
- [ ] Không diễn giải trigger_count thành thời gian nếu cadence không ổn định.
- [ ] Có recovery threshold hoặc trạng thái OK.
- [ ] Có hysteresis/debounce khi metric dễ dao động.

### Missing data

- [ ] Có heartbeat hoặc tín hiệu sống riêng.
- [ ] Deadman window lớn hơn độ trễ bình thường.
- [ ] Có offset/late-data allowance phù hợp.
- [ ] Group theo host/device/site đúng.
- [ ] Có inventory để phát hiện series chưa từng gửi.
- [ ] Phân biệt zero với missing record.
- [ ] Có lịch bảo trì/giờ không hoạt động.

### Notification và vận hành

- [ ] Notification endpoint/channel đã được kiểm thử.
- [ ] Có message chứa host/device, severity, value, threshold và duration.
- [ ] Có recovery notification.
- [ ] Có state-change suppression/dedup.
- [ ] Có log/history để điều tra.
- [ ] Đã test false positive, false negative, late data và flapping.
- [ ] Đã kiểm tra version/server generation và plugin/task compatibility.

**Ghi nhớ:** Threshold trả lời “giá trị có vượt ngưỡng không”; persistence trả lời “điều kiện có kéo dài đủ lâu không”; deadman trả lời “dữ liệu có còn đến không”. Ba câu hỏi này cần logic riêng. Luôn tính độ trễ từ cadence, window, offset và persistence; đồng thời dùng heartbeat/inventory để phát hiện mất dữ liệu thay vì suy luận từ một field không có record.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS v2 — Create checks](https://docs.influxdata.com/influxdb/v2/monitor-alert/checks/create/) — threshold/deadman checks, schedule, offset, deadman duration và status.
2. [InfluxDB OSS v2 — Monitor data and send alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/) — pipeline check, statuses, notification rules và endpoints.
3. [InfluxDB OSS v2 — Create notification rules](https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-rules/create/) — Schedule Every, Offset, status và tag conditions.
4. [Flux — stateDuration()](https://docs.influxdata.com/influxdb/v2/query-data/flux/monitor-states/) — tính thời lượng của trạng thái liên tiếp.
5. [Flux — monitor.deadman()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/monitor/deadman/) — phát hiện group ngừng gửi dữ liệu.
6. [Flux — monitor.check()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/check/) — severity, status message và lưu check status.
7. [Flux — monitor.stateChangesOnly()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/statechangesonly/) — chỉ lấy record đại diện cho thay đổi trạng thái.
8. [InfluxDB 3 Core — Threshold Deadman Checks plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/threshold-deadman-checks/) — scheduled/data-write thresholds, DATE_BIN, trigger_count và deadman_check.
9. [InfluxDB 3 Core — State Change plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/state-change/) — count-based và duration-based field thresholds.
10. [InfluxDB 3 Core — Notifier plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/notifier/) — Slack, Discord, HTTP, SMS, WhatsApp và notification dispatch.
11. [Kapacitor — StateDurationNode](https://docs.influxdata.com/kapacitor/v1/nodes/state_duration_node/) — thời lượng trạng thái và giới hạn khi không có point.
12. [Kapacitor — AlertNode](https://docs.influxdata.com/kapacitor/v1/reference/nodes/alert_node/) — severity, handlers, stateChangesOnly và recovery events.
