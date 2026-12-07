# Thiết kế measurement cho dữ liệu cảm biến, máy chủ và ứng dụng

> **Chương: Thiết kế schema — InfluxDB.** Trong module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, InfluxDB được dùng để tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này hướng dẫn thiết kế **measurement** (InfluxDB 1.x/2.x) hay **table** (InfluxDB 3 Core) theo ba nhóm nguồn: thiết bị cảm biến, máy chủ/hạ tầng và ứng dụng. Trọng tâm là chọn measurement, tags, fields, timestamp dựa trên câu hỏi truy vấn; kiểm soát cardinality, schema rộng/thưa, kiểu dữ liệu, retention, thu thập bằng Telegraf và cảnh báo. Ví dụ được phân biệt rõ theo phiên bản và ngôn ngữ truy vấn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Thiết kế các measurement/table riêng cho nhóm số đo cùng ý nghĩa, nguồn và tốc độ lấy mẫu; mô tả đầy đủ **tags, fields, timestamp** và đơn vị.
2. Giải thích vì sao **giá trị thường lọc/nhóm** hợp với tags, còn **số đo thay đổi theo thời gian** hợp với fields; nhận ra trường hợp ngoại lệ cần đánh đổi.
3. Ước lượng series cardinality trên InfluxDB 1.x/2.x TSM, phân biệt rủi ro cardinality với **wide/sparse schema** và thứ tự tag trong InfluxDB 3 Core.
4. Đưa ra schema thực tế cho cảm biến môi trường, host CPU/RAM/disk/network và HTTP/application metrics; tránh động hóa tên measurement, tên field và URL path.
5. Viết line protocol và truy vấn đúng ngôn ngữ: **InfluxQL 1.x**, **Flux 2.x OSS**, **SQL 3 Core**; hiểu việc một schema tốt phải phục vụ cả ghi, truy vấn và cảnh báo.
6. Áp dụng Telegraf, retention, chuẩn hóa timestamp, kiểm thử đọc lại và quy trình thay đổi schema an toàn.

## 2. Bắt đầu từ câu hỏi truy vấn, không bắt đầu từ JSON đầu vào

Một hệ thống có ba nguồn dữ liệu:

- **Cảm biến**: đọc nhiệt độ, độ ẩm, pin cho mỗi thiết bị mỗi 10 giây; muốn xem trung bình theo nhà xưởng và phát hiện cảm biến quá nóng.
- **Máy chủ**: thu CPU, RAM, disk I/O, network throughput mỗi 10 giây; muốn so sánh các host trong một cluster và cảnh báo khi CPU cao.
- **Ứng dụng**: thu số lượng request, lỗi, tổng thời gian xử lý theo service/route/status mỗi phút; muốn tìm dịch vụ nào giảm tỷ lệ thành công.

Nếu đổ toàn bộ vào một measurement tên `metrics` với hàng trăm fields tùy loại nguồn, việc truy vấn và quản trị sẽ khó hơn. Thay vào đó, cần tạo **nhóm số đo nhất quán về ngữ nghĩa và schema**.

Một schema được xem là phù hợp khi trả lời rõ:

| Câu hỏi thiết kế | Ví dụ câu trả lời |
|---|---|
| Một hàng/điểm biểu diễn sự kiện gì? | “Một lần đo nhiệt độ và độ ẩm của sensor s01 tại 10:00:00 UTC.” |
| Người vận hành sẽ lọc/nhóm theo chiều nào? | `site`, `sensor_id`, đôi khi `environment`. |
| Đại lượng cần tổng hợp là gì? | `temperature_c`, `humidity_pct`. |
| Đồng hồ nào cung cấp timestamp? | Thời điểm đo từ thiết bị đã đồng bộ; gateway ghi bổ sung thời điểm nhận nếu cần. |
| Các fields có cùng tốc độ lấy mẫu hay không? | Nhiệt độ và độ ẩm cùng gói 10 giây; sự kiện pin yếu có thể khác. |
| Bao lâu cần dữ liệu thô? | 14 ngày thô, có thể giữ rollup theo giờ trong 180 ngày (chỉ là ví dụ). |
| Phiên bản InfluxDB nào sẽ chạy? | 2.x OSS dùng TSM/Flux; 3 Core có table/SQL và giới hạn schema khác. |

**Quy trình gợi ý:** liệt kê 5–10 câu query/dashboard/alert quan trọng → nhóm dữ liệu theo ý nghĩa và nhịp lấy mẫu → chọn tags/fields → tính cardinality, số cột và sản lượng điểm → viết vài mẫu line protocol → chạy query thực tế → mới triển khai đầy đủ.

## 3. Cấu trúc chung: measurement/table, tags, fields, timestamp

Line protocol có dạng:

```text
measurement,tag_key=tag_value,tag_key2=tag_value2 field_a=1.23,field_b=42i 1796119200000000000
```

Timestamp ví dụ `1796119200000000000` là Unix **nanoseconds**, tương đương `2026-12-01T10:00:00Z`. Nếu bỏ timestamp, server gán thời gian hiện tại của máy chủ khi nhận điểm; với dữ liệu cảm biến gửi bù, hành vi này có thể làm sai lịch sử.

| Thành phần | Đặc tính | Ví dụ nên dùng | Điều cần tránh |
|---|---|---|---|
| Measurement (1.x/2.x), table (3 Core) | Nhóm dữ liệu cùng loại | `sensor_environment`, `host_cpu`, `app_http_1m` | `sensor_s01_temperature` sinh tên mới theo ID; nhét mọi nguồn vào `metrics`. |
| Tag | Metadata dạng **chuỗi**, hữu ích để lọc/nhóm | `site=hcm-a`, `device_id=s01`, `service=checkout` | Biến đổi nhanh như nhiệt độ; mã request duy nhất vô hạn trên TSM. |
| Field | Giá trị cần đo/tổng hợp; float, integer, string, boolean… | `temperature_c=28.4`, `count=42i`, `healthy=true` | Ghi `temperature_c="28.4"` thành string rồi muốn tính `MEAN`. |
| Timestamp | Thời điểm quan sát theo UTC, độ chính xác được khai báo | Unix ns hoặc giây với `precision` đúng | Nhầm milliseconds với nanoseconds; mỗi field một timestamp khác dù cùng một mẫu. |

Ví dụ điểm hợp lệ:

```text
sensor_environment,site=hcm-a,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0,battery_v=3.74 1796119200000000000
```

Ở đây `site` và `sensor_id` giúp xác định nguồn; `temperature_c`, `humidity_pct`, `battery_v` đều là số đo; `time` xác định lúc đo. Các field đo **cùng lúc** được ghi vào **một điểm**, hạn chế tạo nhiều hàng thưa (đặc biệt trong InfluxDB 3).

**Cú pháp line protocol:** giữa measurement/tags và fields có **một dấu cách**; giữa field set và timestamp có một dấu cách; số nguyên dùng hậu tố `i`, float viết `28.4`, boolean `true`, string được bao bằng dấu ngoặc kép. Dấu cách, dấu phẩy, dấu bằng trong key/tag có quy tắc escape; ví dụ ưu tiên key đơn giản `temperature_c` để không phải escape. Timestamp trong mẫu là nanoseconds; nếu gửi giây thì phải khai báo precision ở API.

### 3.1. Một điểm không đồng nghĩa một hàng giao dịch

Trong cả hai họ, nhận dạng điểm liên quan measurement/table + tập tags + timestamp. Nếu ghi hai điểm cùng định danh, field sets có thể được hợp nhất. InfluxDB 1.x/2.x TSM dùng giá trị mới cho field cùng tên khi ghi trùng; **InfluxDB 3 Core không bảo đảm điểm ghi sau thắng** nếu có giá trị field xung đột. Vì thế schema cho giao dịch đơn hàng, thanh toán và những cập nhật cần tính nguyên tử vẫn thuộc hệ OLTP, không dựa vào cách overwrite điểm TSDB.

## 4. Quy tắc đặt tên và chia measurement

### 4.1. Nhóm theo đối tượng đo và hình dạng hàng

Tên measurement/table nên mô tả tập điểm có **cùng ngữ nghĩa, kiểu dữ liệu và nhịp ghi tương tự**. Một số lựa chọn:

| Nguồn | Measurement/table đề xuất | Tags gợi ý | Fields gợi ý |
|---|---|---|---|
| Cảm biến không khí | `sensor_environment` | `site`, `sensor_id` | `temperature_c`, `humidity_pct`, `battery_v` |
| Gia tốc/rung máy | `machine_vibration` | `site`, `machine_id`, `axis` | `rms_mm_s`, `peak_mm_s` |
| CPU host | `host_cpu` | `environment`, `host`, `cpu` | `usage_user`, `usage_system`, `usage_idle` |
| RAM host | `host_memory` | `environment`, `host` | `available_bytes`, `used_percent` |
| Disk I/O | `host_diskio` | `host`, `device` | `read_bytes`, `write_bytes` |
| Tổng hợp HTTP theo phút | `app_http_1m` | `environment`, `service`, `route`, `method`, `status_class` | `requests`, `duration_sum_ms` |

Đây là **schema do người thiết kế đề xuất**, không phải danh sách tên measurement mặc định do Telegraf phát ra. Telegraf `inputs.cpu` mặc định xuất measurement `cpu`, `inputs.mem` xuất `mem`. Nếu muốn chuẩn `host_cpu`/`host_memory`, dùng `name_override` hoặc processor có cấu hình rõ ràng.

### 4.2. Đừng giấu dữ liệu trong tên measurement hoặc tên field

```text
# KHÔNG KHUYẾN NGHỊ: mỗi sensor và site tạo tên measurement mới
sensor_hcm_s01_temperature value=28.4 1796119200000000000
sensor_hcm_s02_temperature value=28.7 1796119200000000000

# KHÔNG KHUYẾN NGHỊ: field key thay đổi theo ID thiết bị
sensor_environment s01_temperature_c=28.4,s02_temperature_c=28.7 1796119200000000000

# KHUYẾN NGHỊ: tên cố định, metadata ở tags, giá trị đo ở fields
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4 1796119200000000000
sensor_environment,site=hcm,sensor_id=s02 temperature_c=28.7 1796119200000000000
```

Hai anti-pattern đầu gây khó lọc theo site, tạo nhiều measurement/tên cột và biến schema thành dữ liệu. Hãy đặt **một thuộc tính vào một tag/field có tên ổn định**, dữ liệu biến thiên nằm trong **giá trị**.

### 4.3. Gộp fields hay tách measurement?

**Gộp các fields** khi chúng mô tả cùng một lần đo, cùng chiều phân loại, cùng timestamp và thường được truy vấn cùng nhau: nhiệt độ + độ ẩm trong một gói.

**Tách measurement/table** khi chúng khác nhịp lấy mẫu, đơn vị, độ hạt của tags, retention, quyền truy cập hoặc thường được truy vấn độc lập: dữ liệu rung 1 kHz và pin mỗi 5 phút; host CPU theo core và memory theo host; log sự kiện lỗi và metrics đã tổng hợp.

Trong **InfluxDB 3 Core**, bảng có nhiều cột nhưng phần lớn hàng không có giá trị sẽ thành **sparse schema**; bảng quá nhiều cột là **wide schema**. Cả hai đều có chi phí lưu và đọc. Không cố gộp CPU, MQTT sensor và HTTP request vào cùng một table chỉ vì đều có `time`.

Trong InfluxDB 1.x/2.x, việc tạo quá nhiều measurement hoặc tag combinations cũng tác động metadata/series index. Vì vậy **một measurement mỗi thực thể** và **một measurement cho cả vũ trụ** đều là cực đoan cần tránh.

## 5. Thiết kế đầy đủ cho dữ liệu cảm biến

### 5.1. Tình huống và câu hỏi truy vấn

Nhà máy có 300 cảm biến môi trường phân bố tại 3 site; mỗi cảm biến gửi nhiệt độ và độ ẩm 10 giây/lần, điện áp pin 60 giây/lần. Người vận hành hỏi:

1. Trung bình nhiệt độ mỗi 5 phút ở site HCM?
2. Sensor nào đo nhiệt độ vượt 38°C trong 2 phút?
3. Sensor nào chưa gửi dữ liệu trong 3 phút?
4. Sensor nào pin yếu, và pin yếu có ảnh hưởng chất lượng dữ liệu không?
5. Có cần vẽ lịch sử sau khi thiết bị mất mạng và gửi bù không?

Schema cơ bản:

| Thành phần | Đề xuất | Vì sao |
|---|---|---|
| Measurement | `sensor_environment` | Chỉ nhóm số đo môi trường. |
| Tags | `site`, `sensor_id` | Lọc/nhóm theo khu vực và thiết bị. |
| Fields | `temperature_c`, `humidity_pct` | Giá trị float được tổng hợp AVG/MIN/MAX. |
| Timestamp | `measured_at` quy về UTC | Bảo toàn thời gian đo kể cả gửi muộn. |
| Bảng/measurement riêng nếu cần | `sensor_battery` | Pin được đo ít hơn; tránh hàng thưa khi lấy mẫu khác thời điểm. |

Ví dụ line protocol, cùng một thời điểm đo:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0 1796119200000000000
sensor_environment,site=hcm,sensor_id=s02 temperature_c=29.1,humidity_pct=65.1 1796119200000000000
sensor_battery,site=hcm,sensor_id=s01 battery_v=3.74,low_battery=false 1796119200000000000
```

**Lý do dùng `sensor_battery` riêng:** nếu pin chỉ được báo mỗi phút, không nên bịa `battery_v` cho chín mẫu còn lại. Tuy nhiên nếu cùng một payload 10 giây đã có pin đầy đủ, gộp `battery_v` vào `sensor_environment` là hợp lý; quyết định phụ thuộc dữ liệu thật.

Không lưu `sensor_location="VN/HCM/Line1/Air"` rồi phải dùng regex để tìm site. Thay bằng tags có cấu trúc nhất quán `site=hcm`, `zone=line1` khi `zone` thực sự cần query; tránh tạo tag thừa không được sử dụng.

### 5.2. Khi thiết bị thay vị trí hoặc thay thế phần cứng

- `sensor_id` nên là định danh **ổn định của thiết bị vật lý** hoặc logic đã được định nghĩa rõ. Nếu đổi phần cứng, quyết định có giữ identity đo hay tạo identity mới.
- `site`/`zone` là trạng thái theo thời gian; khi thiết bị chuyển site, các điểm mới mang site mới, điểm cũ giữ site cũ. **Không** kỳ vọng cập nhật thông tin một lần sẽ sửa tags lịch sử.
- Các thông tin mô tả dài (bảo trì, số serial chi tiết, chủ sở hữu, sơ đồ máy) thuộc asset registry/RDBMS. Đừng copy toàn bộ JSON cấu hình thiết bị thành hàng chục tags.
- Nếu chuỗi đọc theo `sensor_id` vượt quá giới hạn cardinality TSM, cân nhắc gom theo `site`/nhóm hoặc chiến lược kiến trúc khác; không tùy tiện bỏ `sensor_id` nếu truy vấn đòi hỏi chi tiết từng sensor.

### 5.3. Một schema chống sai lệch timestamp

Với dữ liệu cảm biến, có ít nhất hai thời điểm: **event time** khi đo và **receive time** khi gateway nhận. InfluxDB dùng `time` cho mốc được chọn; nếu client bỏ timestamp, server gán giờ nhận.

Thiết kế nên giữ timestamp đo đáng tin và có thêm metadata chất lượng:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0,clock_offset_ms=12i 1796119200000000000
```

`clock_offset_ms` chỉ đáng đưa vào khi gateway thực sự đo được độ lệch. Một số thiết bị không có đồng hồ chuẩn có thể cần dùng thời điểm gateway nhận, kèm nhãn “source timestamp unknown”. Schema tốt không thể tự sửa timestamp vốn đã sai.

## 6. Thiết kế measurement cho metrics máy chủ

### 6.1. Không trộn cấp host và cấp CPU core

CPU có thể được đo theo **tổng máy** và **từng core**, trong khi RAM ở cấp **toàn host**. Nếu gộp hết vào một measurement và dùng cùng tag `cpu` cho CPU nhưng không có tag đó cho RAM, query GROUP BY sẽ phức tạp và schema dễ thưa. Phân chia:

```text
# Ví dụ do hệ thống chuẩn hóa; Telegraf mặc định đặt tên cpu/mem.
host_cpu,environment=prod,host=web-01,cpu=cpu-total usage_user=11.2,usage_system=7.1,usage_idle=81.7 1796119200000000000
host_cpu,environment=prod,host=web-01,cpu=cpu0 usage_user=13.5,usage_system=8.2,usage_idle=78.3 1796119200000000000
host_memory,environment=prod,host=web-01 available_bytes=8589934592i,used_percent=62.4 1796119200000000000
```

**Nếu chỉ cần CPU tổng máy**, thu `cpu-total` và bỏ `percpu` sẽ giảm lượng series, dữ liệu ghi và chi phí query. Nếu cần phát hiện một core bị nóng bất thường, giữ từng core và xác định rõ cách dashboard tổng hợp.

### 6.2. Các nhóm metrics gợi ý

| Measurement | Granularity | Tags nên có | Fields / ngữ nghĩa |
|---|---|---|---|
| `host_cpu` | Theo host hoặc core | `environment,host,cpu` | `usage_user`, `usage_system`, `usage_idle` là phần trăm của khoảng đo. |
| `host_memory` | Theo host | `environment,host` | `available_bytes`, `used_percent`. |
| `host_diskio` | Theo disk device | `environment,host,device` | `read_bytes`, `write_bytes` là cumulative counters nếu nguồn cho như vậy. |
| `host_network` | Theo interface | `environment,host,interface` | `bytes_recv`, `bytes_sent` counters; tính rate ở query/xử lý. |
| `host_disk_usage` | Theo filesystem/mount | `environment,host,mount` | `free_bytes`, `used_percent`. |

**Ranh giới ngữ nghĩa:** CPU usage (một gauge theo khoảng đo) khác với `bytes_recv` là counter tăng dần. Không lấy `MEAN(bytes_recv)` rồi gọi là băng thông! Băng thông xấp xỉ `delta(bytes_recv)/delta(time)`, cần xử lý counter reset sau reboot và biến động bộ đếm.

**Label biến động:** host sinh từ container orchestration có thể thay tên hoặc ID thường xuyên. `host`, `cluster`, `environment` là tags hữu ích, nhưng `container_id`/`pod_uid` làm số series tăng theo vòng đời. Trong TSM, quyết định giữ các ID này ở tag hay đưa ra kho logs/traces phải dựa trên nhu cầu truy vấn và dung lượng.

### 6.3. Tên và đơn vị phải nhất quán

Các trường `used_percent` đo theo **0–100**; `usage_fraction` theo **0–1** phải được đặt tên khác. `available_bytes` có đơn vị bytes, `available_gib` có GiB; không được trộn hai đơn vị trong cùng field. Mặc định nên chọn đơn vị SI/IEC được mô tả rõ và chuyển đơn vị tại tầng hiển thị.

Nếu các host dùng CPU core count khác nhau, tuyệt đối không cộng phần trăm CPU của từng core rồi coi là phần trăm toàn cluster. Hãy quy định công thức/weighted average và tài liệu hóa.

## 7. Thiết kế measurement cho ứng dụng

### 7.1. Quan sát yêu cầu HTTP từ service

Đội ứng dụng cần các chỉ số:

- Request rate (RPS) theo service, route, method.
- Error rate theo status class (2xx/4xx/5xx).
- Latency trung bình, p95/p99 theo route và thời gian.
- Sự thay đổi sau deployment và cảnh báo khi tỷ lệ lỗi tăng.

Với lưu lượng cao, không nhất thiết ghi **một điểm InfluxDB cho mỗi request**. Có thể tạo **rollup mỗi phút** cho mỗi tổ hợp tags:

```text
app_http_1m,environment=prod,service=checkout,route=/orders/{id},method=POST,status_class=2xx requests=320i,duration_sum_ms=47200.0 1796119200000000000
app_http_1m,environment=prod,service=checkout,route=/orders/{id},method=POST,status_class=5xx requests=8i,duration_sum_ms=3410.0 1796119200000000000
```

Đây là **hai điểm khác nhau** vì `status_class` khác. Timestamp đại diện **đầu cửa sổ một phút** (ví dụ 10:00:00 UTC), không phải thời điểm mỗi request; mọi dịch vụ phải dùng cùng quy tắc bucketing.

Các field được tổng hợp:

- `requests`: số yêu cầu trong cửa sổ; integer.
- `duration_sum_ms`: tổng thời gian xử lý các yêu cầu trong nhóm; float.
- Có thể thêm `duration_count`, `duration_max_ms`, `error_count` nếu có định nghĩa nhất quán; đừng ghi các đại lượng tương đương bằng tên khác nhau tùy service.

Từ hai điểm mẫu: tổng requests = `320 + 8 = 328`, số 5xx = 8, tỷ lệ lỗi 5xx xấp xỉ `8/328 ≈ 2.44%`. Nếu trạng thái 4xx không xuất hiện trong dữ liệu thì không tự suy ra chúng bằng 0; phụ thuộc điều kiện lọc và luồng thu thập.

**Lưu ý p95:** Không lấy trung bình các giá trị p95 theo service/route để suy ra p95 của toàn hệ thống. Percentile không tổng hợp bằng phép trung bình đơn giản. Nếu cần p95 gộp chính xác hoặc gần đúng, dùng histogram buckets/distribution có schema thống nhất và thuật toán phù hợp, hoặc giữ samples/raw data ở hệ phân tích đáp ứng khối lượng.

### 7.2. Chọn route template, không lưu URL cụ thể vào tag

```text
# KHÔNG NÊN: mỗi ID tạo một tag value mới
app_http_1m,route=/orders/10001 requests=1i 1796119200000000000
app_http_1m,route=/orders/10002 requests=1i 1796119200000000000

# NÊN: chuẩn hóa thành route của router/HTTP framework
app_http_1m,service=checkout,route=/orders/{id},method=GET,status_class=2xx requests=145i 1796119200000000000
```

`route=/orders/{id}` giữ số nhãn có kiểm soát và cho phép tính error rate theo endpoint. Không đưa `request_id`, `trace_id`, `user_id`, email hoặc full URL có query string vào tags trên TSM nếu tăng không giới hạn. Trace ID nên đi vào hệ tracing; khi cần correlation, có thể lưu một field mẫu hoặc tham chiếu trace trong logs theo chính sách dữ liệu.

Trong **InfluxDB 3 Core**, cardinality cao được engine hỗ trợ tốt hơn TSM, nhưng điều đó **không buộc** phải dùng ID duy nhất làm tag cho mọi request. Chỉ làm vậy khi có query cần truy cập theo ID, biết sản lượng dữ liệu và đã thử tải thật. Tags nhiều cũng làm khóa sort phức tạp.

### 7.3. Tránh mơ hồ giữa request events và đã tổng hợp

Nếu measurement tên `app_http_1m` biểu diễn số liệu **mỗi phút**, không ghi thêm sự kiện request đơn lẻ vào nó. Sự kiện request riêng nên nằm ở `app_http_events` (nếu thật sự cần raw data), hoặc logs/traces. Hai dạng có granularity, retention và quy tắc dedup khác nhau.

**Đừng dùng overwrite điểm cùng timestamp để tăng `requests` từ 1 → 2 → 3.** InfluxDB không thực hiện thao tác cộng nguyên tử trên field như bộ đếm OLTP. Client phải tổng hợp đúng trước khi ghi hoặc xử lý idempotency/recompute cho cửa sổ; đặc biệt InfluxDB 3 Core không bảo đảm “last write wins” khi ghi trùng field.

## 8. Tags, fields và cardinality theo đúng phiên bản

### 8.1. InfluxDB 1.x/2.x TSM: series cardinality là chi phí thiết kế trọng yếu

Trong TSM, **series key** trong glossary gồm measurement, tag set và **field key**. Ví dụ:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0 1796119200000000000
```

Có một tổ hợp measurement + tag set, nhưng hai field keys `temperature_c` và `humidity_pct` tạo **hai series theo định nghĩa TSM**. Đây là lý do cần phân biệt số **tag-set combinations** với số **series** khi ước lượng.

Công thức ước lượng:

```text
S_TSM ≈ Σ_m Σ_{tag_set ∈ m} số field_keys thực có trong tag_set

Ví dụ 300 sensors, mỗi sensor thuộc đúng 1 site, 2 field keys:
S ≈ 300 × 2 = 600 series (trong measurement sensor_environment).
```

**Không** nhân tiếp với 3 site trong ví dụ trên, vì `site` là thuộc tính **phụ thuộc** của mỗi sensor chứ không tạo mọi tổ hợp độc lập. Nhưng nếu mỗi sensor có 4 trạng thái `mode` khác nhau theo thời gian và mode cũng là tag thì số tổ hợp thực có thể tăng gần 4 lần.

Ví dụ ảnh hưởng của từng thiết kế:

| Thiết kế | Ước lượng TSM minh họa | Nhận xét |
|---|---|---|
| 300 sensor × 2 fields, site cố định theo sensor | Khoảng **600 series** | Thường chấp nhận được nhưng cần kiểm thử tải. |
| 500 host × (8 CPU cores + 1 total) × 3 fields | Khoảng **13.500 series** | Có thể giảm bằng `percpu=false` nếu chỉ cần CPU total. |
| 100.000 request IDs duy nhất/ngày × 1 field | Khoảng **100.000 series mới/ngày** | TSM có nguy cơ tăng metadata/index nhanh, đặc biệt retention dài. |
| 20 route templates × 3 status classes × 2 fields | Tối đa **120 series** cho một service/method/environment cố định | Chỉ nhân các chiều thực sự độc lập và tồn tại. |

Đây là **ước lượng minh họa**, không phải giới hạn cứng chung cho mọi InfluxDB 1.x/2.x. Index, phiên bản, phần cứng, tốc độ tạo series mới và truy vấn thực sẽ quyết định độ bền hệ thống.

**Truy vấn kiểm tra trên InfluxQL 1.x** (có thể yêu cầu quyền phù hợp):

```sql
SHOW SERIES CARDINALITY ON "observability"
SHOW TAG KEYS FROM "sensor_environment"
SHOW FIELD KEYS FROM "sensor_environment"
```

Trong 2.x, Flux có `influxdb.cardinality()`; InfluxQL qua tương thích có thể dùng các lệnh cardinality khi API/mapping được cấu hình. Kiểm tra nguồn dữ liệu và cơ chế query của instance đang chạy trước khi copy.

### 8.2. InfluxDB 3 Core: tránh chuyển nguyên kinh nghiệm TSM

InfluxDB 3 Core sử dụng IOx, lưu dữ liệu cột/Parquet và **hỗ trợ cardinality tag cao**; không nên áp dụng quy tắc “tất cả tag có ID cao đều sai” một cách máy móc. Nhưng schema thiết kế kém vẫn gây lỗi/chi phí:

- **Primary key điểm** là table + tập tag + timestamp; tổ hợp tags xác định hàng và cách sắp xếp.
- **Quá nhiều tag columns** khiến khóa sort phức tạp và làm tăng chi phí xử lý.
- **Wide table:** quá nhiều cột tags/fields vượt giới hạn columns cấu hình hoặc gây chậm.
- **Sparse table:** các rows không cùng bộ fields/tags, hầu hết cột để null và tiêu tốn tài nguyên.
- **Tên trùng tag/field trong cùng table** là xung đột cột, ghi thất bại.
- **Kiểu field không nhất quán** theo schema table có thể khiến batch bị từ chối.
- **Thứ tự tag trong lần ghi đầu tiên** thiết lập thứ tự các cột khóa. Đưa tags thường lọc trước, rồi các tags ít dùng hơn; thứ tự cột đã thiết lập không thể sắp lại tùy ý bằng lần ghi tiếp theo.

Ví dụ với bảng `sensor_environment` có truy vấn lọc site trước rồi sensor:

```text
# Một dòng định hình schema khi table mới hình thành trên InfluxDB 3 Core.
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0 1796119200000000000
```

Nếu đa số query lọc `site` trước rồi `sensor_id`, thứ tự tag như trên phù hợp. **Lưu ý phiên bản:** trên InfluxDB 1.x/2.x TSM, tài liệu khuyến nghị sort tag keys theo thứ tự từ điển để tối ưu ghi; trên **3 Core**, tài liệu hướng dẫn cân nhắc **query priority trong lần ghi đầu tiên**. Hai lời khuyên thuộc **hai engine khác nhau**, không nên trộn lẫn.

### 8.3. So sánh phiên bản ở góc nhìn schema

| Tiêu chí | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core |
|---|---|---|---|
| Đơn vị nhóm điểm | measurement trong database/RP | measurement trong bucket | table trong database |
| Cơ chế lưu chính | TSM/TSI tùy cấu hình | TSM/TSI | IOx/Parquet |
| Áp lực cardinality | Series cardinality cao gây chi phí RAM/index | Tương tự họ TSM | Thiết kế hỗ trợ tag cardinality cao, nhưng vẫn phải tối ưu bảng và truy vấn |
| Truy vấn chính | InfluxQL | Flux, InfluxQL tương thích | SQL hoặc InfluxQL; **không Flux** |
| Kiểu dữ liệu, schema | Tag là chuỗi, field có kiểu; phải tránh type conflict | Tương tự 1.x | Tag/field là cột với schema và giới hạn số cột; primary key tag/time |
| Tách measurement | Dựa trên query và số series | Dựa trên query và số series | Dựa trên query, wide/sparse schema, tag order |
| Retention | Retention policy | Bucket retention | Database retention |

**Cảnh báo:** khác biệt trong Core/Enterprise/Cloud phải xác nhận theo sản phẩm. Các hướng dẫn về first-write tag ordering và native SQL trong bài này nhắm đến **InfluxDB 3 Core**. Không suy rằng mọi dịch vụ tên “InfluxDB 3” đều có cùng giới hạn resource/API.

## 9. Xử lý dữ liệu thưa, thiếu field và field type

### 9.1. Sparse schema không phải “một kiểu nén thần kỳ”

Giả sử cùng table `all_metrics`:

```text
all_metrics,source=sensor,sensor_id=s01 temperature_c=28.4 1796119200000000000
all_metrics,source=server,host=web-01 cpu_usage_pct=75.0 1796119200000000000
all_metrics,source=app,service=checkout requests=320i 1796119200000000000
```

Sau vài tháng, table có thể có cột `sensor_id,host,service,temperature_c,cpu_usage_pct,requests` mà mỗi hàng chỉ có một vài cột hiện diện. Với Core, đây là **sparse table**; với 1.x/2.x, truy vấn cũng phải xử lý những measurement và field subsets không đồng nhất.

Schema nên tách:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4 1796119200000000000
host_cpu,environment=prod,host=web-01 usage_idle=25.0 1796119200000000000
app_http_1m,service=checkout requests=320i 1796119200000000000
```

### 9.2. Phân biệt null, mất điểm và giá trị zero

- **Zero** là giá trị đo được: `requests=0i` nghĩa thật sự không có request trong một cửa sổ *nếu producer đã đo được cửa sổ đó*.
- **Không có điểm** nghĩa chưa nhận được dữ liệu, có thể do agent hỏng/mất mạng, không thể tự hiểu là zero.
- **Thiếu field** trong cùng một điểm không có nghĩa giá trị đó bằng zero; có thể sensor không cung cấp trong lần đo.

Ví dụ bộ đo nhiệt độ hỏng nhưng độ ẩm vẫn hoạt động: chỉ ghi `humidity_pct` nếu đó là dữ liệu thật; giám sát chất lượng bằng field/tag có ngữ nghĩa rõ ràng và **cảnh báo freshness/no-data** riêng. Không nên ép trường thiếu thành 0°C vì kết quả AVG sẽ sai.

### 9.3. Thống nhất loại dữ liệu trước khi chạy ingestion

```text
# ĐÚNG: float
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4 1796119200000000000

# ĐÚNG: boolean
sensor_quality,site=hcm,sensor_id=s01 calibrated=true 1796119200000000000

# ĐÚNG: integer, có hậu tố i
app_http_1m,service=checkout requests=320i 1796119200000000000

# SAI CHO FIELD temperature_c ĐÃ KHAI BÁO LÀ float:
sensor_environment,site=hcm,sensor_id=s01 temperature_c="error" 1796119210000000000
```

Hãy tách lỗi cảm biến sang field/bảng trạng thái, ví dụ `sensor_quality error_code="E42",healthy=false`, không đổi kiểu `temperature_c` từ float thành string khi thiết bị báo lỗi.

InfluxDB 1.x/2.x TSM có hành vi kiểm tra kiểu field theo shard/các ranh giới lưu trữ cần lưu ý; dữ liệu cùng field key khác kiểu giữa các shard có thể tạo khó khăn cho query. InfluxDB 3 Core áp schema cột của table chặt chẽ hơn. Quy tắc triển khai an toàn cho cả hai là **một field key có một ý nghĩa và một kiểu xuyên suốt vòng đời**.

## 10. Ví dụ truy vấn sử dụng schema đã thiết kế

Ba ngôn ngữ dưới đây **không thay thế cú pháp cho nhau**. Truy vấn trên dữ liệu cần tồn tại trong đúng đích và khoảng thời gian; các ví dụ dùng cửa sổ gần hiện tại để minh họa workload liên tục.

### 10.1. InfluxDB 1.x OSS — InfluxQL

Yêu cầu: nhiệt độ trung bình từng sensor tại site HCM trong một giờ, mỗi cửa sổ 5 phút:

```sql
-- InfluxQL 1.x, trong database có measurement sensor_environment.
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "sensor_environment"
WHERE time >= now() - 1h
  AND "site" = 'hcm'
GROUP BY time(5m), "sensor_id"
fill(none)
```

Tag `site` lọc theo site và `sensor_id` tạo nhóm. Nếu đặt toàn bộ `site`/`sensor_id` trong fields, InfluxQL sẽ không hỗ trợ `GROUP BY` theo cùng cách như tag được index.

Ví dụ server CPU:

```sql
SELECT MEAN("usage_idle")
FROM "host_cpu"
WHERE time >= now() - 30m
  AND "environment" = 'prod'
  AND "cpu" = 'cpu-total'
GROUP BY time(1m), "host" fill(none)
```

Nếu muốn CPU busy xấp xỉ 100% trừ idle, có thể tính thêm ở bước query/dashboard theo semantics CPU do agent thu; không tự suy ra `usage_user` bao trùm cả system, iowait, steal.

### 10.2. InfluxDB 2.x OSS — Flux

Truy vấn nhiệt độ cảm biến theo thời gian:

```flux
// InfluxDB 2.x OSS: bucket observability, measurement sensor_environment.
from(bucket: "observability")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false
  )
  |> yield(name: "mean_temperature")
```

Flux mặc định duy trì group keys phù hợp với các series; nếu bạn cần gộp **tất cả sensor thành trung bình site**, cần chủ động thay đổi grouping và xác định có muốn trung bình **theo mẫu** hay **theo sensor** (cảm biến lấy mẫu dày hơn có thể được trọng số lớn hơn).

### 10.3. InfluxDB 3 Core — SQL

Query trung bình nhiệt độ theo site và cửa sổ 5 phút:

```sql
-- SQL trên InfluxDB 3 Core; thực thi với database observability.
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM sensor_environment
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY 1, 2
ORDER BY window_start
```

Đây là cú pháp SQL của **InfluxDB 3 Core** (`date_bin`). Không gửi query này vào InfluxQL 1.x hoặc Flux 2.x.

Với bảng tổng hợp HTTP theo phút, có thể tính requests và tỷ lệ 5xx theo nhóm:

```sql
-- SQL 3 Core: tổng yêu cầu và số 5xx theo service, window 5 phút.
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  service,
  SUM(requests) AS total_requests,
  SUM(CASE WHEN status_class = '5xx' THEN requests ELSE 0 END) AS server_errors
FROM app_http_1m
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, 2
ORDER BY window_start, service
```

Tỷ lệ lỗi = `server_errors / total_requests` khi mẫu số lớn hơn 0, chuyển kiểu số nếu cần để tránh phép chia integer theo client. Quan trọng hơn, `app_http_1m` phải là rollup chính xác và không có các cửa sổ bị thiếu/trùng; một schema đúng không tự bảo đảm pipeline aggregation đúng.

## 11. Thu thập bằng Telegraf mà vẫn kiểm soát schema

Telegraf có input plugins như `cpu`, `mem`, `diskio`, `net`, `prometheus`, `mqtt_consumer`. Output plugin chọn endpoint InfluxDB; schema cuối cùng còn phụ thuộc tên measurement, tags mặc định và phép biến đổi (processors/aggregators).

### 11.1. Ví dụ CPU + memory tới InfluxDB 2.x OSS

```toml
# telegraf.conf cho 2.x OSS; thay host, token, org và bucket thực tế.
[agent]
  interval = "10s"
  flush_interval = "10s"

[global_tags]
  environment = "prod"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  name_override = "host_cpu"

[[inputs.mem]]
  name_override = "host_memory"

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "observability"
```

**Kết quả kỳ vọng:** thay vì `cpu` và `mem`, Telegraf gửi measurement `host_cpu`, `host_memory`; CPU chỉ có dòng tổng `cpu=cpu-total`, memory ở cấp host; `environment=prod` là global tag. Telegraf thường gắn tag `host` dựa trên cấu hình agent/hostname. **Tên fields vẫn theo plugin**: `inputs.mem` dùng những field như `available`, `used_percent`; nếu chuẩn nội bộ muốn `available_bytes`, cần processor chuyển tên một cách rõ ràng, tránh giả định `name_override` cũng đổi field names.

Lệnh kiểm tra mẫu thu:

```bash
# Kiểm tra dữ liệu do input tạo, không thay thế query readback từ InfluxDB.
telegraf --config telegraf.conf --test
```

`--test` thường hữu ích với input polling như CPU/memory; với **service inputs** (MQTT listener, v.v.) cần cơ chế test/wait phù hợp. Không coi test input thành công là bằng chứng output server đã nhận.

### 11.2. Giữ input và đổi output sang InfluxDB 3 Core

Nếu đích là **InfluxDB 3 Core**, với Telegraf **1.38 trở lên** có thể dùng output native v3:

```toml
# Thay cho outputs.influxdb_v2 ở trên, không bật đồng thời nếu không dual-write.
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "observability"
```

InfluxDB 3 Core cũng nhận API ghi tương thích v1/v2, nhưng việc ghi thành công không có nghĩa dashboard **Flux** của 2.x chạy được trên Core: Core dùng **SQL hoặc InfluxQL**, không hỗ trợ Flux. Database Core tương ứng đích ghi, không có cùng mô hình organization/bucket như 2.x.

**Quan trọng trước lần ghi đầu tiên trên Core:** nếu đã quyết định thứ tự tags khóa, hãy kiểm soát bản line protocol đầu tiên chạm vào table. Telegraf có thể bổ sung tags hoặc sắp xếp tags khác so với ví dụ viết tay; hãy **kiểm tra output thực tế ở môi trường thử nghiệm** trước khi tạo table production để tránh thứ tự cột không như dự kiến.

### 11.3. Sensor MQTT: parser phải bảo toàn timestamp và schema

Payload từ cảm biến (Unix milliseconds UTC):

```json
{
  "sensor_id": "s01",
  "site": "hcm",
  "measured_at_ms": 1796119200000,
  "temperature_c": 28.4,
  "humidity_pct": 66.0
}
```

Ví dụ input sử dụng `json_v2`:

```toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://localhost:1883"]
  topics = ["factory/sensors/+/environment"]
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_environment"
    timestamp_path = "measured_at_ms"
    timestamp_format = "unix_ms"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "site"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "sensor_id"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "humidity_pct"
      type = "float"
```

Có thể dùng **cùng output** như 11.1 (2.x) hoặc 11.2 (3 Core), tùy đích. Parser lấy `measured_at_ms` làm **event timestamp**; nếu bỏ cấu hình timestamp, điểm có thể mang giờ nhận và tạo sai lệch khi gateway gửi bù. Telegraf chỉ parse; nó không tự xác minh đồng hồ cảm biến đúng. Cần kiểm tra clock skew và dữ liệu đến muộn ở tầng nguồn/gateway.

### 11.4. Thu Prometheus metrics vào InfluxDB 3 Core

Khi dùng `inputs.prometheus` của Telegraf gửi Core, InfluxData khuyến nghị `metric_version = 1`:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  metric_version = 1
```

Ở định dạng `metric_version=1`, tên metric Prometheus trở thành tên Telegraf metric/table với field phù hợp; `metric_version=2` có thể gom rất nhiều metric names thành các **field columns của một table lớn và thưa**. Đây là khác biệt đặc biệt đáng chú ý với InfluxDB 3 Core. Trước khi bật, kiểm tra kết quả parser và số lượng tables/columns theo giới hạn hệ thống thực.

## 12. Retention, downsampling và cảnh báo theo schema

### 12.1. Schema và retention phải thiết kế chung

Cảm biến tạo mẫu mỗi 10 giây với 300 thiết bị:

```text
300 devices × (86,400 seconds/day ÷ 10 seconds/sample)
= 2,592,000 device-samples/day

Nếu mỗi sample gồm 2 fields tại cùng timestamp:
- số điểm raw xấp xỉ 2,592,000 điểm/ngày;
- số field values xấp xỉ 5,184,000 giá trị/ngày.
```

Đó là **ước lượng trước compression và trước metadata/overhead**, không phải số bytes dữ liệu. Nếu thực tế sensor chỉ online 80% thời gian hoặc pin chỉ ghi mỗi phút, tính lại theo pattern thực. Tính số điểm, số field values và lượng retention riêng; đừng dùng mỗi “số measurement” làm dự báo dung lượng.

Ví dụ chính sách dữ liệu (giả định, phải điều chỉnh theo mục tiêu):

| Loại dữ liệu | Raw retention minh họa | Dữ liệu tổng hợp | Lý do |
|---|---|---|---|
| Cảm biến 10 giây | 14 ngày | 5 phút / 1 giờ trong 180 ngày | Phát hiện lỗi gần đây và xem xu hướng. |
| Host CPU/RAM 10 giây | 7 ngày | 1 phút / 1 giờ trong 90 ngày | Alert realtime, capacity planning. |
| HTTP request rollup mỗi phút | 30 ngày | Theo 15 phút / 1 giờ trong 365 ngày | Theo dõi SLO theo dịch vụ và xu hướng. |
| Sự kiện kiểm toán/tài chính | Kho nghiệp vụ phù hợp | Metrics tách riêng nếu cần | Không dùng retention TSDB làm kho chứng từ duy nhất. |

**Phiên bản retention:** InfluxDB 1.x dùng **retention policy**, InfluxDB 2.x OSS dùng **bucket retention**, InfluxDB 3 Core dùng **database retention**. Khi cần raw và rollup có thời hạn lưu khác nhau, thiết kế các đích dữ liệu riêng theo **khả năng sản phẩm**; không sao chép script v2 bucket API sang Core.

Với dữ liệu sensor đến muộn, retention thường dựa trên **timestamp của điểm** (event time nếu đã cung cấp), không đơn thuần tính từ thời gian vừa gửi. Hãy bảo đảm replay horizon nhỏ hơn thời gian lưu raw, hoặc có đường backfill/archive khác.

### 12.2. Downsampling làm thay đổi schema lẫn ngữ nghĩa

Một rollup nhiệt độ có thể là measurement `sensor_environment_5m` với:

```text
sensor_environment_5m,site=hcm,sensor_id=s01 temperature_avg_c=28.7,temperature_min_c=28.0,temperature_max_c=29.1,sample_count=30i 1796119200000000000
```

Điểm ghi ở **đầu cửa sổ 5 phút** và `sample_count` giúp đánh giá chất lượng/độ đầy đủ; nếu sensor offline, không tự lấy `sample_count=30i` như một điều hiển nhiên.

InfluxDB 1.x có Continuous Queries với khả năng resample, 2.x có Flux tasks, InfluxDB 3 Core có Processing Engine và cơ chế query/processing riêng. Các công cụ này **không tương đương một-một**; cần kiểm tra câu lệnh, cửa sổ, data lateness, retention và nguy cơ ghi trùng từng phiên bản.

### 12.3. Thiết kế schema phục vụ cảnh báo đúng

- Sensor temperature alert cần `site`, `sensor_id`, `temperature_c` và thời gian mới nhất.
- Host CPU alert cần `host`, `cpu=cpu-total` (nếu alert toàn máy) và một field CPU sử dụng có ngữ nghĩa rõ.
- App error rate cần **tử số và mẫu số tương thích về route/method/service/cửa sổ**; không lấy tổng 5xx của một service chia cho toàn traffic ở một service khác.
- Mọi alert cần quy định cách xử lý **no data**, điểm đến muộn, timestamp tương lai và tình huống rollup bị thiếu.

Một điểm quan trọng: **tags là phương tiện phân nhóm cảnh báo**, nhưng nếu một rule tạo một alert instance cho mọi `trace_id` hoặc `request_id`, hệ thống sẽ bùng nổ số rule instances. Cách chọn tags ảnh hưởng trực tiếp độ hữu ích của alert.

## 13. Một quy trình thay đổi schema có kiểm soát

Một khi nhiều dashboard và alert cùng dựa vào schema, thay `temperature_c` thành `temp` không còn là sửa tên đơn giản. Quy trình đề xuất:

1. **Lập schema contract:** với mỗi measurement/table ghi tên, định nghĩa hàng, tag keys và domain giá trị, field keys, kiểu, đơn vị, timestamp semantics, chu kỳ và retention.
2. **Chốt câu query quan trọng:** ai cần lọc theo `site/host/service/route`, cửa sổ nào, kết quả query phải có những cột gì.
3. **Tạo dữ liệu kiểm thử:** mỗi nguồn vài điểm với trường hợp missing field, late arrival, reconnect, field type sai, nhiều sensor/host.
4. **Kiểm tra cardinality/cột:** dự báo số tag combinations và field keys trên TSM; số tag/field columns, null density và thứ tự khóa đầu tiên trên Core.
5. **Triển khai song song khi đổi tên:** nếu đổi measurement, producer có thể ghi hai phiên bản trong giai đoạn chuyển tiếp có giới hạn; dashboard chuyển sang schema mới; có kế hoạch ngừng dữ liệu cũ.
6. **Đọc lại dữ liệu:** xác nhận HTTP write success, query thực sự trả điểm đúng table, tags, field type, timestamp, số mẫu và quyền.
7. **Đo hiệu năng:** query latency p95, tốc độ ghi, lỗi schema, series cardinality TSM, số cột/null Core, kích thước lưu trữ và timeouts.
8. **Di chuyển/quản trị:** backfill nếu cần; tính lại rollup cho cửa sổ bị ảnh hưởng; theo dõi mọi alert và retention trước khi bỏ schema cũ.

### 13.1. Schema contract mẫu để một đội có thể thực hiện

| Thuộc tính | Quy định cho `sensor_environment` |
|---|---|
| Ý nghĩa điểm | Một lần đo môi trường của **một sensor** theo event time. |
| Measurement/table | `sensor_environment` |
| Tags bắt buộc | `site`, `sensor_id` |
| Fields bắt buộc | Ít nhất một giá trị số đo hợp lệ: `temperature_c` hoặc `humidity_pct`; trong pipeline bình thường nên có cả hai. |
| Kiểu/đơn vị | `temperature_c`: float °C; `humidity_pct`: float %. |
| Timestamp | Unix ns UTC của thời điểm đo; clock được đánh giá chất lượng. |
| Chu kỳ kỳ vọng | 10 giây/sensor; mất mẫu được đánh dấu no-data, không tự ghi zero. |
| Dữ liệu đến muộn | Chấp nhận và phân biệt arrival time; raw retention phải đủ cho replay, rollup có lịch tính lại. |
| Truy vấn chính | Trung bình/giá trị lớn nhất theo site/sensor, từng 5 phút. |
| Alert chính | `temperature_c > 38` trong khoảng xác định; stale data nếu sensor im lặng hơn ngưỡng. |
| Chủ sở hữu schema | Nhóm ingestion + nhóm telemetry chịu trách nhiệm review mọi thay đổi. |

### 13.2. Checklist kiểm tra dữ liệu sau write

- [ ] Measurement/table đúng tên, không sinh tên theo sensor/host ID.
- [ ] Tags đúng tập cho từng nguồn, không chứa URL động/user ID bí mật.
- [ ] Fields có kiểu và đơn vị ổn định; không ghi giá trị lỗi thành string trong field float.
- [ ] Timestamp và precision đúng; gửi bù không đổi event time.
- [ ] Một lần đo có nhiều fields được ghi với cùng timestamp/tags khi phù hợp.
- [ ] Không có các bảng vừa wide vừa sparse do trộn nguồn dữ liệu khác loại.
- [ ] Trên TSM, ước lượng series gồm field keys và các tổ hợp tags có thật.
- [ ] Trên 3 Core, xác nhận tag order ở lần ghi đầu, số cột và giới hạn table theo phiên bản.
- [ ] Query chính hoạt động trong InfluxQL/Flux/SQL đúng hệ đang chạy.
- [ ] Retention, downsampling, cảnh báo no-data và replay/backfill được kiểm thử.

## 14. Bài tập và lời giải

### Bài tập 1 — Chọn tags hay fields?

Hệ thống có 1.000 cảm biến. Mỗi mẫu gồm `factory_id`, `device_id`, `temperature_c`, `battery_v`, `firmware_version` và timestamp. Bạn cần lọc sensor theo nhà máy, xem biểu đồ nhiệt độ và phân tích lỗi của firmware.

**Đáp án gợi ý:**

- `factory_id`, `device_id` là tags vì là chiều định danh/lọc.
- `temperature_c`, `battery_v` là fields float.
- `firmware_version` có thể là tag **nếu** cần so sánh/alert theo phiên bản firmware và số giá trị ổn định; nếu chỉ ghi để lưu lịch sử, có thể là field string hoặc tra asset registry.
- Timestamp là giờ đo đã được đồng bộ. Trên TSM, phải đánh giá trường hợp `firmware_version` thay đổi làm tăng số tag combinations theo thời gian.

### Bài tập 2 — Tính cardinality

Có 200 máy chủ, mỗi máy có 8 CPU cores và một CPU total, ghi 3 fields CPU mỗi 10 giây. Tags `host` và `cpu`; `environment` cố định theo host.

**Câu hỏi:** ước lượng series TSM nếu lưu cả core lẫn total? Nếu chỉ lưu total?

**Lời giải:**

- Cả core và total: `200 × (8+1) × 3 = 5.400` series.
- Chỉ total: `200 × 1 × 3 = 600` series.
- Không nhân thêm số môi trường nếu một host chỉ thuộc một môi trường; tag phụ thuộc không sinh tổ hợp mới.
- 3 Core không dùng cùng mô hình “ngưỡng series TSM” để đưa ra kết luận; cần kiểm tra số tags, các cột và truy vấn thực.

### Bài tập 3 — Sửa schema HTTP sai

Một nhóm ghi:

```text
http,request_id=req_12345,path=/orders/10001 latency_ms=176.0 1796119200000000000
http,request_id=req_12346,path=/orders/10002 latency_ms=191.0 1796119201000000000
```

Trong 2.x TSM, request ID và URL có giá trị mới liên tục. Cần query p95 theo endpoint và error rate theo service.

**Lời giải:**

1. Bỏ `request_id` khỏi tags của metrics chính; để logs/tracing giữ correlation ID.
2. Chuẩn hóa `path` thành `route=/orders/{id}`, thêm `service`, `method`, `status_class` với tập giá trị kiểm soát.
3. Chọn metric dạng histogram/distribution hoặc raw request sample phù hợp để tính p95; không lấy trung bình các p95 rollups.
4. Nếu dùng rollup phút, ghi `requests` và `duration_sum_ms` theo khóa service/route/method/status_class/cửa sổ; định nghĩa cách dedup.
5. Đánh giá số tag combinations, throughput, retention và query alert trước khi production.

### Bài tập 4 — Phân chia các fields

Cảm biến nhiệt độ gửi 10 giây/lần, điện áp pin 5 phút/lần, GPS một giờ/lần. Có nên ghi vào một measurement với cột `temperature_c`, `battery_v`, `lat`, `lon`?

**Lời giải:** Nếu phần lớn rows chỉ có nhiệt độ còn pin/GPS hiếm khi xuất hiện, **InfluxDB 3 Core** sẽ có schema thưa; nên cân nhắc measurement/table `sensor_environment`, `sensor_battery`, `sensor_location`. Khi các fields cùng được đo tại một timestamp và thường truy vấn chung, gộp có thể hợp lý hơn. Quyết định dựa trên tần suất và query; không có quy tắc “tất cả fields cùng device luôn phải trong một measurement”.

### Bài tập 5 — Debug các mẫu ghi

Một điểm bị từ chối khi gửi:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c="29.1" 1796119200000000000
```

Trong table `sensor_environment` hiện có `temperature_c` kiểu float. Hỏi nguyên nhân và cách sửa.

**Lời giải:** Dấu ngoặc kép biến `"29.1"` thành **string field value**, xung đột với schema float đang dùng. Producer nên parse/validate thành `29.1` rồi gửi; nếu payload không thể parse, giữ lỗi ở event/status riêng. Không đổi tên field hoặc phá schema cũ chỉ để chấp nhận payload sai.

## 15. Kết luận

Thiết kế measurement/table cho InfluxDB bắt đầu từ **đại lượng nào được đo, trên thực thể nào, lúc nào và sẽ được truy vấn như thế nào**. Dữ liệu cảm biến cần nhận dạng thiết bị và bảo toàn thời điểm đo; metrics máy chủ cần chia cấp host/core/device và phân biệt gauge với counter; dữ liệu ứng dụng cần các nhãn route/status/service ổn định và định nghĩa rollup rõ ràng. Tags giúp lọc và nhóm, fields chứa giá trị đo; cả hai phải có kiểu, đơn vị và vòng đời nhất quán.

**Điểm quyết định theo phiên bản:** InfluxDB **1.x/2.x TSM** cần kiểm soát series cardinality từ measurement + tag set + field keys; InfluxDB **3 Core** chịu tag cardinality cao tốt hơn nhưng cần chú ý bảng rộng/thưa, giới hạn số cột và thứ tự tag khi tạo table. Một schema chỉ có thể coi là hoàn thành khi dữ liệu từ Telegraf/ứng dụng ghi đúng, đọc lại được bằng ngôn ngữ phù hợp, dashboard/alert chính xác và retention đáp ứng yêu cầu vận hành.

## Tài liệu tham khảo chính thức

1. InfluxData, **InfluxDB 1.x Glossary**, series key và series cardinality: https://docs.influxdata.com/influxdb/v1/concepts/glossary/
2. InfluxData, **InfluxDB 2.x Schema Design**, design to query, tags và fields: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/
3. InfluxData, **InfluxDB 2.x Resolve high series cardinality**: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/
4. InfluxData, **InfluxDB 2.x Glossary**, measurement, series và field key: https://docs.influxdata.com/influxdb/v2/reference/glossary/
5. InfluxData, **InfluxDB 3 Core Schema Design**, sort tags, homogeneity, wide/sparse schemas: https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/
6. InfluxData, **InfluxDB 3 Core Line Protocol**, types, timestamp và duplicate points: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
7. InfluxData, **InfluxDB 3 Core Optimize Writes**, batch và tag order: https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/
8. InfluxData, **InfluxDB 3 Core SQL date_bin**: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/
9. InfluxData, **Telegraf Input CPU**, fields/tags và `percpu`: https://docs.influxdata.com/telegraf/v1/input-plugins/cpu/
10. InfluxData, **Telegraf Configuration**, `name_override`, tags và filters: https://docs.influxdata.com/telegraf/v1/configuration/
11. InfluxData, **InfluxDB 3 Core Telegraf** và output v3: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/
12. InfluxData, **Telegraf Prometheus Input**, `metric_version`: https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/
13. InfluxData, **Telegraf JSON v2 Parser**, timestamp và tags/fields: https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/
