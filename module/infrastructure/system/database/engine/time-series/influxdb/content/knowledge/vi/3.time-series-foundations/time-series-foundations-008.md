# Phân biệt đại lượng tức thời, bộ đếm tích lũy và sự kiện

> **Chương:** Nền tảng thời gian. **Phạm vi:** Dữ liệu chuỗi thời gian dùng cho metrics, cảm biến và sự kiện trong InfluxDB. Phần thực hành dùng cú pháp **InfluxDB OSS 1.8.x / InfluxQL / line protocol** và nói rõ các nguyên tắc có thể áp dụng cho thế hệ InfluxDB khác. Các câu lệnh `CREATE DATABASE`, `CREATE RETENTION POLICY` và `NON_NEGATIVE_DERIVATIVE` ở đây **không phải** cú pháp để dán nguyên vẹn vào SQL của InfluxDB 3.x hay Flux của InfluxDB 2.x.

## 1. Vì sao phải phân loại dữ liệu trước khi lưu?

Ba điểm dữ liệu đều có thể chứa một con số và một timestamp, nhưng lại trả lời ba câu hỏi khác nhau:

- **Đại lượng tức thời (gauge):** “Giá trị tại thời điểm quan sát là bao nhiêu?” Ví dụ nhiệt độ hiện tại, số yêu cầu đang xử lý, dung lượng RAM đang dùng.
- **Bộ đếm tích lũy (cumulative counter):** “Đã cộng dồn bao nhiêu kể từ một mốc khởi tạo?” Ví dụ tổng request đã phục vụ, tổng byte mạng đã nhận, tổng kWh đã tiêu thụ.
- **Sự kiện (event):** “Điều gì đã xảy ra và xảy ra lúc nào?” Ví dụ triển khai bản phát hành, thiết bị ngắt kết nối, request thất bại cụ thể, cảnh báo được kích hoạt.

Nếu lấy `MEAN` của tổng request tích lũy, số thu được không phải request/giây. Nếu dùng `DIFFERENCE` trên nhiệt độ, kết quả là **độ thay đổi nhiệt độ**, không phải nhiệt độ hiện tại. Nếu biểu diễn một lần triển khai dưới dạng một gauge “số lần triển khai”, ta đánh mất thời điểm và nội dung của từng lần. Phân loại đúng dẫn tới schema, phép tổng hợp, cửa sổ thời gian, retention và cảnh báo đúng.

### 1.1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Nhận diện gauge, cumulative counter và event dựa vào **ngữ nghĩa**; phân biệt phép đo thô với số liệu dẫn xuất theo cửa sổ.
2. Tính độ tăng và tốc độ từ counter, phát hiện reset/wrap, lý giải vì sao `COUNT` các mẫu counter không đếm được số request.
3. Mô hình hóa ba loại dữ liệu bằng measurement, tag, field, timestamp của InfluxDB; hiểu tác động của việc trùng point và tag cardinality.
4. Thực hành một lab có dữ liệu và thời điểm cố định, so sánh `MEAN/LAST`, `NON_NEGATIVE_DERIVATIVE` và `COUNT` bằng InfluxQL 1.x.
5. Chọn chiến lược thu thập, downsampling và cảnh báo phù hợp với từng loại dữ liệu.

### 1.2. Bảng phân biệt nhanh

| Câu hỏi | Gauge / đại lượng tức thời | Counter / bộ đếm tích lũy | Event / sự kiện |
|---|---|---|---|
| Đối tượng được ghi | Một trạng thái hoặc mức đo tại `t` | Một tổng tăng dần trong một vòng đời | Một lần xảy ra, có thời điểm và thuộc tính |
| Ví dụ | `temperature_c=29.0`, `queue_depth=12i` | `requests_total=160i`, `bytes_recv=9000i` | `kind=deploy`, `success=true` |
| Thay đổi theo thời gian | Có thể tăng, giảm, đứng yên | Thường không giảm **trong cùng vòng đời**, có thể reset/wrap | Mỗi sự kiện là một lần xuất hiện độc lập |
| Phép đọc hữu ích | `LAST`, `MIN`, `MAX`, `MEAN`, percentile nếu có ý nghĩa | Delta, tốc độ trên giây, tăng trưởng theo khoảng | Đếm sự kiện theo cửa sổ, lọc loại, xem chuỗi diễn biến |
| Lỗi suy diễn phổ biến | Coi số đo thiếu là 0; lấy tổng trên các thời điểm | Coi giá trị counter là throughput; bỏ qua reset | Coi “0 sự kiện” đồng nghĩa pipeline hoạt động tốt |
| Cảnh báo mẫu | Nhiệt độ vượt 35 °C liên tục 5 phút | Tốc độ lỗi tăng hoặc tỷ lệ lỗi vượt ngưỡng | Có sự kiện triển khai thất bại hoặc số sự kiện tăng đột biến |

**Quy tắc ra quyết định:** Nếu một giá trị mới **thay thế** trạng thái đang quan sát, thường là gauge. Nếu nó **cộng tiếp** vào giá trị cũ kể từ khi một thiết bị/tiến trình bắt đầu, thường là counter. Nếu mỗi bản ghi diễn tả **một lần điều gì đó xảy ra**, là event. Tên field hoặc kiểu số nguyên/float **không tự quyết định** ý nghĩa.

```mermaid
flowchart TD
    A["Đang quan sát điều gì?"] --> B{"Một lần xảy ra riêng biệt?"}
    B -->|Có| E["Event: ghi từng lần + timestamp"]
    B -->|Không| C{"Có cộng dồn từ mốc khởi tạo?"}
    C -->|Có| D["Cumulative counter: tính delta/rate"]
    C -->|Không| F["Gauge: đọc last/min/max/mean"]
    D --> G["Kiểm tra reset, mất mẫu, đơn vị"]
    E --> H["Đếm theo cửa sổ và giữ bối cảnh"]
    F --> I["Kiểm tra tần suất lấy mẫu và dữ liệu cũ"]
```

## 2. Gauge: đại lượng tại thời điểm quan sát

Giả sử cảm biến đo nhiệt độ phòng. Một mẫu tại thời điểm `tᵢ` là `g(tᵢ)`, đơn vị độ C. Có thể đo 29 °C ở 10:00, 30 °C ở 10:01, rồi 28,5 °C ở 10:02. Các giá trị mới không cần lớn hơn giá trị cũ và không phải các phần cộng vào nhau.

Các gauge phổ biến:

- **Cảm biến:** nhiệt độ, độ ẩm, áp suất, mức nước, điện áp.
- **Hạ tầng:** CPU usage %, RAM đang dùng, dung lượng đĩa còn trống, số kết nối đang mở, số message đang nằm trong queue.
- **Trạng thái:** `door_open=true`, `service_healthy=false` hoặc trạng thái thiết bị được mã hóa có định nghĩa rõ ràng.

Lưu ý kỹ thuật: `cpu_usage_percent` thường được agent **tính trên một khoảng đo** từ chênh lệch các CPU tick counter. Khi xuất ra dưới dạng %, nó là một mẫu mức sử dụng (*gauge dẫn xuất theo cửa sổ*), dù dữ liệu gốc để tính là counter. Tương tự, `requests_per_second` là tốc độ đã tính, không phải counter tích lũy. Do đó phải phân loại theo **ý nghĩa và đơn vị của giá trị xuất ra**, không theo nguồn thô.

### 2.1. Chọn phép tổng hợp cho gauge

| Phép tổng hợp | Ý nghĩa | Dùng khi nào |
|---|---|---|
| `LAST` | Giá trị mới nhất **trong phạm vi truy vấn** | Trạng thái gần đây, màn hình thiết bị |
| `MIN` / `MAX` | Đáy / đỉnh trong khoảng | Nhiệt độ cao nhất, tải đỉnh, mức pin thấp nhất |
| `MEAN` | Trung bình các **mẫu** quan sát được | Các mẫu gần đều về thời gian và có ý nghĩa lấy trung bình |
| `PERCENTILE` | Phân vị của tập mẫu | Phân bố mức đo; phải hiểu cách lấy mẫu và ý nghĩa thống kê |
| `COUNT` | Số mẫu có giá trị | Theo dõi số lần lấy mẫu, **không** phải tổng của đại lượng |

Nếu mỗi 10 giây có một mẫu, trung bình các mẫu có thể đại diện hợp lý cho mức trung bình theo thời gian. Nếu mẫu không đều, trung bình số học có thể bị lệch: giá trị 20 °C tồn tại 59 phút và 30 °C tồn tại 1 phút nhưng mỗi mức chỉ lấy đúng một mẫu sẽ có `MEAN = 25 °C`, trong khi trung bình theo thời gian khi coi giá trị giữ nguyên tới mẫu tiếp theo xấp xỉ **20,17 °C**. Với dữ liệu lấy mẫu không đều, cần nội suy/ước lượng có giả định phù hợp và tính trung bình có trọng số theo thời gian; `MEAN` trực tiếp của InfluxQL không tự thay thế phép tính này.

### 2.2. Gauge và khoảng không có dữ liệu

Tại 10:00 đo `temperature_c=29`, sau đó cảm biến ngừng gửi. Một truy vấn `LAST` vào 11:00 vẫn có thể trả `29` nếu khoảng truy vấn bao trùm mẫu cũ. Điều đó **không chứng minh** nhiệt độ tại 11:00 vẫn là 29 °C. Dashboard và cảnh báo phải kiểm tra **độ mới của timestamp** hoặc một heartbeat/telemetry health riêng.

Tương tự:

- `fill(0)` cho gauge có thể tạo ra một lần rơi về 0 **không hề xảy ra**.
- `fill(previous)` giúp vẽ đường liên tục nhưng có thể che mất lỗi kết nối.
- `MAX` của nhiệt độ sau downsampling có thể còn ý nghĩa cho cảnh báo quá nhiệt, trong khi chỉ giữ `MEAN` có thể làm mất một đỉnh nguy hiểm.

**Hình dung:** Gauge là *ảnh chụp trạng thái* tại thời điểm đo; ảnh cũ không đương nhiên là hiện trạng.

## 3. Cumulative counter: tổng tăng dần trong một vòng đời

Một counter ghi tổng số đơn vị đã phát sinh kể từ một thời điểm khởi tạo. Chẳng hạn `requests_total=100` nghĩa là tiến trình đã xử lý 100 request **từ khi bộ đếm bắt đầu**, không phải 100 request trong phút gần nhất. `bytes_recv=9000` là 9.000 byte tích lũy, không phải 9.000 byte/giây.

Theo cùng một vòng đời không reset, với hai mẫu liên tiếp `C(tᵢ₋₁)` và `C(tᵢ)`:

```text
delta   = C(t_i) - C(t_(i-1))          [request hoặc byte]
rate    = delta / (t_i - t_(i-1))     [request/giây hoặc byte/giây]
```

Mẫu thứ hai cách mẫu thứ nhất 60 giây, counter tăng từ 100 lên 160 thì:

```text
delta = 160 - 100 = 60 request
rate  = 60 / 60 = 1 request/giây
```

Nếu cùng 60 request được đo trong 30 giây thì tốc độ tương ứng là 2 request/giây. Vì vậy, **không chia chênh lệch cho “số mẫu”**; phải chia cho thời gian thực giữa các mẫu hoặc thời lượng cửa sổ đã xác định.

### 3.1. Timeline có reset

Một service xuất `requests_total` mỗi phút:

| Thời điểm UTC | `requests_total` | Chênh lệch thô | Tốc độ có thể kết luận |
|---|---:|---:|---|
| 00:00 | 100 | Chưa có mẫu trước | Chưa xác định |
| 00:01 | 160 | +60 | 1,00 request/s |
| 00:02 | 175 | +15 | 0,25 request/s |
| 00:03 | 10 | −165 | **Không thể coi là −2,75 request/s**; nghi reset |
| 00:04 | 40 | +30 | 0,50 request/s nếu cùng vòng đời từ 00:03 |

```mermaid
flowchart LR
    A["00:00 C=100"] -->|"+60"| B["00:01 C=160"]
    B -->|"+15"| C["00:02 C=175"]
    C -->|"C giảm"| D["00:03 C=10; reset?"]
    D -->|"+30"| E["00:04 C=40"]
```

Counter có thể về 0 do **process restart**, thiết bị khởi động lại, làm mới bộ nhớ của exporter, thay instance, hoặc tràn giới hạn số học (*wrap-around*). Một counter phải được hiểu trong phạm vi từng nguồn riêng như `instance` hoặc `device`; gom nhiều tiến trình vào một chuỗi trước khi xử lý reset có thể tạo đột biến sai.

Quy tắc tối thiểu khi thấy giá trị mới nhỏ hơn giá trị cũ:

1. Không diễn giải chênh lệch âm thành “trừ số request đã xử lý”.
2. Đối chiếu thời điểm restart, `process_start_time` nếu có, thế hệ thiết bị và các log/sự kiện liên quan.
3. Nếu không biết counter đã tăng bao nhiêu **trước khi reset và trong khoảng mất mẫu**, không thể khôi phục chính xác tổng request chỉ từ hai giá trị.
4. Nếu yêu cầu chính xác tổng số giao dịch theo cửa sổ, thiết kế nguồn dữ liệu với increment/delta, log sự kiện hoặc một pipeline xử lý reset có ngữ nghĩa rõ ràng.

Hàm InfluxQL `NON_NEGATIVE_DERIVATIVE` hữu ích để loại bỏ **tốc độ âm** từ counter, nhưng **không tự suy ra số tăng chưa được thấy qua một lần reset**. Hàm `DERIVATIVE` thông thường có thể cho tốc độ âm ở khoảng reset; tùy bài toán, tốc độ âm đó là dấu hiệu lỗi dữ liệu/đổi vòng đời chứ không phải thông lượng âm.

### 3.2. Counter khác gì so với “số lượng trong khoảng”?

| Tên giá trị | Thường là gì? | Vì sao? |
|---|---|---|
| `requests_total=160` | Cumulative counter | Tích lũy từ lúc tiến trình bắt đầu |
| `requests_last_minute=60` | **Delta/count theo cửa sổ** | Đếm trong một phút, có thể tăng hoặc giảm giữa các cửa sổ; không đơn điệu |
| `request_rate_rps=1.0` | **Rate dẫn xuất** | Đơn vị request/giây; không phải tổng tích lũy |
| `active_requests=12` | Gauge | Số request đồng thời đang mở, có thể tăng/giảm |
| `energy_total_kwh=1200` | Cumulative counter | Năng lượng tích lũy theo thiết bị/mốc khởi tạo |
| `power_watts=550` | Gauge | Công suất hiện tại; lấy tích phân theo thời gian để ước lượng năng lượng |

Tên `count` trong một field chưa đủ chứng minh đó là counter tích lũy. Hãy hỏi **giá trị có được đặt lại mỗi cửa sổ không**, **đơn vị là gì**, **ai sở hữu vòng đời counter**, **khoảng lấy mẫu ra sao**. Một field `error_count=3` có thể là tổng từ lúc ứng dụng chạy hoặc số lỗi chỉ trong 60 giây vừa rồi; hai trường hợp cần cách truy vấn khác hẳn.

### 3.3. Mất mẫu và cộng counter của nhiều instance

Giữa 00:00 và 00:03 chỉ có hai mẫu counter 100 và 280, ta biết đã có 180 đơn vị tăng **nếu không reset**, và tốc độ trung bình cả ba phút là 1 đơn vị/giây. Ta **không biết** từng phút có bao nhiêu request. Không được tự gán các delta đều nhau khi xem spike hoặc cảnh báo ngắn hạn.

Khi cần tổng request/giây của nhiều instance, ý nghĩa thường là: **tính tốc độ riêng từng instance → cộng các tốc độ hợp lệ**. Nếu lấy `SUM(requests_total)` các giá trị tích lũy từ các instance sống/chết khác thời điểm rồi đạo hàm tổng, việc scale-out, scale-in hoặc restart có thể tạo đột biến hay giảm giả. Query engine và giới hạn phiên bản quyết định cách hiện thực; đôi khi cần pipeline xuất tốc độ hoặc delta đã chuẩn hóa thay vì một InfluxQL query ngắn.

## 4. Event: một lần xảy ra trên dòng thời gian

Event là bản ghi một lần xảy ra, chẳng hạn “triển khai phiên bản `v1.4.2` lúc 10:02:30”, “thiết bị `thermo-01` mất kết nối lúc 10:03:00” hoặc “thanh toán thất bại lúc 10:03:12”. Event thường có:

- **Thời gian xảy ra**: `event_time` (thường lưu làm timestamp chính).
- **Loại sự kiện**: `kind=deploy`, `kind=disconnect`, `kind=payment_failed`.
- **Ngữ cảnh có giá trị ổn định**: `service`, `environment`, `site` hoặc `device`.
- **Payload**: phiên bản, mã lỗi, kết quả thành công, lời giải thích, request ID hoặc đường dẫn tới log/trace.

Không phải cứ có field boolean thì là event. `door_open=true` đo trạng thái cửa đang mở là **gauge trạng thái**; bản ghi `door_opened` ở thời điểm cửa chuyển từ đóng sang mở là **event**. Cũng vậy, mỗi request lỗi có thể là event; số lỗi **cộng dồn** là counter; số lỗi **trong 5 phút** là số đo dẫn xuất bằng cách đếm event theo cửa sổ.

### 4.1. Đếm event theo cửa sổ

Với một cửa sổ nửa mở `[t_start, t_end)`, số sự kiện bằng **số bản ghi có event_time nằm trong cửa sổ**. Sử dụng đầu đóng, cuối mở tránh đếm trùng các event nằm đúng ranh giới giữa hai cửa sổ liên tiếp.

Ví dụ có sự kiện vào 00:00:30, 00:01:15, 00:03:10. Theo mỗi phút:

| Cửa sổ UTC | Số event |
|---|---:|
| [00:00, 00:01) | 1 |
| [00:01, 00:02) | 1 |
| [00:02, 00:03) | 0 |
| [00:03, 00:04) | 1 |

Tổng là **3 sự kiện trong 4 phút**, và nếu cần *tần suất trung bình* trên cả khoảng thì 3/240 = **0,0125 sự kiện/giây**. Nhưng con số trung bình này không cho biết thời gian giữa các lần xảy ra hay một đợt dồn dập ở giây cụ thể.

Với event có trường `duration_ms` (ví dụ request hoặc job hoàn tất), ta còn có thể phân tích phân bố độ trễ của từng lần xảy ra. **Đếm event** và **lấy trung bình duration** là hai phép toán khác nhau trên cùng measurement.

### 4.2. Đúng timestamp, đúng danh tính event

Cần phân biệt:

| Mốc thời gian | Ý nghĩa |
|---|---|
| **Event time** | Sự kiện thực sự xảy ra trên thiết bị/ứng dụng |
| **Ingest time** | InfluxDB nhận/gán thời điểm cho dữ liệu |
| **Processing time** | Một job, dashboard hoặc hệ thống cảnh báo xử lý dữ liệu |

Nếu cảm biến mất mạng 10 phút rồi gửi bù, event “mất điện” lúc 10:00 không nên bị hiển thị thành “mất điện lúc 10:10” chỉ vì đó là lúc server nhận. Khi timestamp do client cung cấp, phải đồng bộ đồng hồ (NTP) và quy ước múi giờ rõ ràng. Với sự kiện gửi bù, ngưỡng retention và logic cảnh báo cũng phải tính đến dữ liệu đến trễ.

Trong line protocol của InfluxDB 1.x, **measurement + tập tag + timestamp** xác định vị trí của point trên một series. Ghi hai event có cùng ba thành phần này có thể **hợp nhất field**, giá trị field trùng tên của lần ghi sau thay thế lần trước. Việc thêm `event_id` vào **field** không làm hai point cùng series/timestamp trở nên khác nhau. Hãy dùng timestamp đủ độ phân giải và chiến lược tạo point rõ ràng; nếu cần bảo toàn mọi event với định danh duy nhất, thứ tự tuyệt đối hoặc bảo đảm exactly-once, cân nhắc một hệ thống event/log chuyên dụng bên cạnh InfluxDB. Tránh chữa trùng point bằng cách biến UUID của *mỗi* event thành tag nếu chưa đánh giá cardinality.

## 5. Biểu diễn ba loại dữ liệu trong InfluxDB

InfluxDB tổ chức dữ liệu chuỗi thời gian bằng **measurement**, **tags**, **fields** và **timestamp**. Ba loại dữ liệu đang học đều có thể dùng line protocol, song cách đặt tên và truy vấn cần thể hiện đúng ý nghĩa.

### 5.1. Ba mẫu line protocol

```text
# Gauge: nhiệt độ hiện tại của một cảm biến.
room_temp,device=thermo-01,site=hcm celsius=29.0 1735689600000000000

# Counter: tổng request của một instance từ lúc bắt đầu.
http_requests,instance=api-01,service=checkout requests_total=100i 1735689600000000000

# Event: một lần triển khai ứng dụng.
operation_event,environment=prod,kind=deploy,service=checkout occurred=1i,success=true,release="2025.01.01-a" 1735689630000000000
```

Các dòng bắt đầu bằng `#` ở trên là **chú thích minh họa**, không phải line protocol để gửi nguyên văn đến endpoint `/write`. Khi gửi dữ liệu, chỉ gửi các dòng bắt đầu bằng measurement.

| Thành phần | Gauge | Counter | Event |
|---|---|---|---|
| Measurement | `room_temp` | `http_requests` | `operation_event` |
| Tags | `device`, `site` | `instance`, `service` | `environment`, `kind`, `service` |
| Fields | `celsius=29.0` (float) | `requests_total=100i` (integer) | `occurred=1i`, `success=true`, `release="..."` |
| Timestamp | Lúc đo nhiệt độ | Lúc đọc giá trị bộ đếm | Lúc event xảy ra |
| Câu hỏi truy vấn | Last/max/mean trong khoảng | Chênh lệch/rate giữa các mẫu | Count/filter/sắp xếp theo thời gian |

Các nguyên tắc viết line protocol của InfluxDB 1.x:

1. Mỗi point có **ít nhất một field**; tag key/value đều là chuỗi. Field có thể là float, integer, boolean hoặc string.
2. Giá trị `100i` là integer (hậu tố `i`); `100` không có `i` được hiểu là float trong line protocol 1.x. Chuỗi field cần nháy kép như `release="v1"`.
3. Timestamp trong ví dụ là Unix time **nanoseconds** (UTC), bắt đầu từ `2025-01-01T00:00:00Z`. Khi dùng HTTP API v1 với timestamp ở đơn vị khác, phải truyền `precision=s`, `ms`... tương ứng.
4. Trong cùng measurement/shard của InfluxDB 1.x, một field key cần nhất quán kiểu; tránh ghi `requests_total=100i` rồi đổi thành `requests_total=101.5`.
5. Tag thường được index và dùng để lọc/nhóm. Chọn tag có tập giá trị được kiểm soát như `service`, `region`, `instance`; không đưa request ID, UUID hay URL chứa tham số vô hạn vào tag khi không thực sự cần, vì dễ làm tăng **series cardinality**.

### 5.2. Không đánh đồng vị trí lưu và ngữ nghĩa

Một measurement `room_temp` không tự động “biết” rằng `celsius` là gauge. Một measurement `http_requests` cũng không tự động “biết” `requests_total` là counter. InfluxDB lưu điểm theo timestamp; **người thiết kế schema và phép truy vấn** chịu trách nhiệm bảo toàn đơn vị và ngữ nghĩa.

Giả sử có hai host trả số liệu CPU. Nếu một host xuất `usage_percent=40` và host còn lại xuất `usage_ratio=0.40`, cộng hoặc lấy trung bình hai field như thể cùng đơn vị sẽ sai. Cần chuẩn hóa **tên, đơn vị, cửa sổ tính toán, nguồn và reset semantics** trước khi đưa lên dashboard hay tạo cảnh báo.

## 6. Lab InfluxDB 1.8.x: nhìn thấy ba phép toán khác nhau

**Môi trường:** Một InfluxDB OSS 1.8.x thử nghiệm chạy tại `http://localhost:8086` và có CLI `influx` v1.x. Ví dụ giả định chưa có database `ts_kind_lab` và CLI có quyền tạo database/RP. Nếu InfluxDB bật authentication, bạn cần tài khoản có quyền phù hợp.

Lab dùng timestamp cố định từ **ngày 01/01/2025 UTC** để có kết quả đối chiếu lặp lại. Vì dữ liệu nằm trong quá khứ, tạo retention policy **`DURATION INF`** (không hết hạn) riêng cho database lab. Nếu đưa các điểm quá khứ này vào RP 7 ngày, server có thể từ chối ghi hoặc xóa theo retention; đó là cấu hình sai cho bài thực hành cố định này. Môi trường thật nên dùng retention có giới hạn phù hợp với dữ liệu đang thu thập.

### 6.1. Tạo database và RP cho lab

Mở CLI từ shell hệ điều hành:

```bash
influx -precision rfc3339
```

Trong dấu nhắc `>` của InfluxDB CLI, chạy **từng câu lệnh trên một dòng**:

```sql
CREATE DATABASE "ts_kind_lab"
USE "ts_kind_lab"
CREATE RETENTION POLICY "lab_infinite" ON "ts_kind_lab" DURATION INF REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "ts_kind_lab"
```

Xác minh `lab_infinite` có cột `default=true` và thời hạn vô hạn. Tùy cấu hình, RP `autogen` cũng có thể tồn tại; lab chỉ dùng `lab_infinite` là mặc định. Trong InfluxDB OSS 1.x đơn nút, `REPLICATION 1` là cú pháp quản trị RP, không cung cấp clustering/HA.

### 6.2. Ghi bốn mẫu gauge

Lệnh `INSERT` trong CLI nhận **line protocol**, với timestamp nanoseconds ở cuối:

```sql
INSERT room_temp,device=thermo-01,site=hcm celsius=29.0 1735689600000000000
INSERT room_temp,device=thermo-01,site=hcm celsius=30.0 1735689660000000000
INSERT room_temp,device=thermo-01,site=hcm celsius=28.5 1735689720000000000
INSERT room_temp,device=thermo-01,site=hcm celsius=29.5 1735689780000000000
```

Tương ứng `00:00, 00:01, 00:02, 00:03` UTC. Kiểm tra:

```sql
SELECT "celsius" FROM "lab_infinite"."room_temp" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' ORDER BY time ASC

SELECT MEAN("celsius") AS "mean_c" FROM "lab_infinite"."room_temp" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY time(2m), "device" fill(none)

SELECT LAST("celsius") AS "last_c" FROM "lab_infinite"."room_temp" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY "device"
```

Kết quả kỳ vọng:

- Trung bình ở cửa sổ `[00:00, 00:02)` là `(29 + 30)/2 = 29,5 °C`.
- Trung bình ở cửa sổ `[00:02, 00:04)` là `(28,5 + 29,5)/2 = 29,0 °C`.
- `LAST` trong toàn khoảng trả `29,5 °C` tại mẫu 00:03. Đây là **mẫu mới nhất trong dữ liệu lịch sử**, không phải nhiệt độ của ngày hiện tại.

Lưu ý: timestamp kết quả tổng hợp `GROUP BY time(2m)` là thời điểm bắt đầu cửa sổ, chứ không phải thời điểm một cảm biến thực sự phát ra mẫu bằng giá trị trung bình.

### 6.3. Ghi counter có một lần reset

```sql
INSERT http_requests,instance=api-01,service=checkout requests_total=100i 1735689600000000000
INSERT http_requests,instance=api-01,service=checkout requests_total=160i 1735689660000000000
INSERT http_requests,instance=api-01,service=checkout requests_total=175i 1735689720000000000
INSERT http_requests,instance=api-01,service=checkout requests_total=10i 1735689780000000000
INSERT http_requests,instance=api-01,service=checkout requests_total=40i 1735689840000000000
```

Trước tiên xem giá trị gốc:

```sql
SELECT "requests_total" FROM "lab_infinite"."http_requests" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:05:00Z' ORDER BY time ASC
```

Sau đó tính tốc độ không âm, theo từng cửa sổ một phút:

```sql
SELECT NON_NEGATIVE_DERIVATIVE(LAST("requests_total"), 1s) AS "requests_per_second" FROM "lab_infinite"."http_requests" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:05:00Z' GROUP BY time(1m), "instance" fill(none)
```

**Đặc thù cú pháp InfluxQL 1.x:** Khi dùng `NON_NEGATIVE_DERIVATIVE` cùng `GROUP BY time()`, cần **lồng một hàm tổng hợp/chọn giá trị** như `LAST("requests_total")`. Đối số `1s` yêu cầu trả tốc độ theo giây. Nếu không chỉ rõ đơn vị trong cú pháp nâng cao này, đơn vị mặc định là **khoảng `GROUP BY time()`** (ở đây 1 phút), dễ làm hiểu sai tên chỉ số.

Trên dữ liệu đều mỗi phút, các khoảng hợp lệ cho tốc độ:

| Khoảng quan sát | Counter trước → sau | Rate |
|---|---|---:|
| 00:00 → 00:01 | 100 → 160 | 1,00 request/s |
| 00:01 → 00:02 | 160 → 175 | 0,25 request/s |
| 00:02 → 00:03 | 175 → 10 | **Không xuất rate âm**; giá trị bị loại do reset |
| 00:03 → 00:04 | 10 → 40 | 0,50 request/s |

Đây là ví dụ cách InfluxQL xử lý **chênh lệch không âm**; nó không thể biết tổng request đã phát sinh xuyên qua thời điểm restart. Cũng không nên thay nó bằng `MEAN("requests_total")`: trung bình mức counter cộng dồn không có đơn vị request/giây.

**Một phép kiểm tra có chủ ý sai:**

```sql
SELECT COUNT("requests_total") AS "samples" FROM "lab_infinite"."http_requests" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:05:00Z'
```

Lệnh trên trả **5**, vì có 5 mẫu counter, **không phải 5 request**. Đây là lỗi rất phổ biến khi đọc một measurement có tên gợi ý “request”.

### 6.4. Ghi ba event riêng biệt

Ba sự kiện có timestamp không trùng nhau:

```sql
INSERT operation_event,environment=prod,kind=deploy,service=checkout occurred=1i,success=true,release="2025.01.01-a" 1735689630000000000
INSERT operation_event,environment=prod,kind=deploy,service=checkout occurred=1i,success=true,release="2025.01.01-b" 1735689675000000000
INSERT operation_event,environment=prod,kind=rollback,service=checkout occurred=1i,success=false,release="2025.01.01-b" 1735689790000000000
```

Các mốc tương ứng `00:00:30`, `00:01:15` và `00:03:10` UTC. Trường `occurred=1i` là một **marker có mặt tại mỗi event**, để `COUNT` đếm một điểm mỗi lần xảy ra; không phải cumulative counter.

```sql
SELECT "occurred", "success", "release" FROM "lab_infinite"."operation_event" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' ORDER BY time ASC

SELECT COUNT("occurred") AS "events" FROM "lab_infinite"."operation_event" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY time(1m) fill(0)

SELECT COUNT("occurred") AS "deploy_events" FROM "lab_infinite"."operation_event" WHERE "kind" = 'deploy' AND time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY time(1m) fill(0)
```

Đối chiếu:

- `COUNT("occurred")` trên toàn bộ event trả 1, 1, 0, 1 lần theo bốn cửa sổ phút liên tiếp; tổng 3.
- Lọc `"kind" = 'deploy'` chỉ giữ hai lần triển khai: các cửa sổ có số lượng lần lượt 1, 1, 0, 0.
- `fill(0)` hợp lý khi mục tiêu là **số event nhận được trong khoảng và bạn biết ingestion hoạt động**. Nếu đường truyền mất sự kiện, số 0 trong database chỉ cho biết **không quan sát thấy event**, không chứng minh không có event ngoài đời.
- Với `COUNT` trong InfluxQL 1.x, cửa sổ không có điểm có thể đã được trả 0 theo hành vi của `COUNT`; `fill(0)` cho thấy rõ ý định trình bày số lượng, nhưng không phải cơ chế sửa thiếu dữ liệu.

### 6.5. Kiểm tra schema và phân biệt field/tag

```sql
SHOW MEASUREMENTS
SHOW FIELD KEYS FROM "room_temp"
SHOW FIELD KEYS FROM "http_requests"
SHOW FIELD KEYS FROM "operation_event"
SHOW TAG KEYS FROM "operation_event"
SHOW RETENTION POLICIES ON "ts_kind_lab"
```

Kỳ vọng có ba measurement, field `celsius`, `requests_total` và `occurred/success/release` ở vị trí phù hợp. `kind` là tag nên có thể lọc theo `WHERE "kind" = 'deploy'` và nhóm theo `GROUP BY "kind"`; `release` trong ví dụ là field string, phù hợp khi các giá trị có thể thay đổi nhiều.

**Không chạy `DROP DATABASE` trên môi trường chung.** Database lab được đặt tên riêng và RP vô hạn để dữ liệu lịch sử vẫn đọc được. Khi cần dọn dẹp, hãy xác nhận đây là môi trường thử nghiệm và không có dữ liệu ai khác cần giữ.

## 7. Thu thập bằng Telegraf và liên hệ giữa các thế hệ InfluxDB

Telegraf có thể thu thập **nhiều loại ngữ nghĩa khác nhau** trong cùng chu kỳ. Ví dụ cấu hình đầu vào CPU và network với đầu ra InfluxDB **v1**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.net]]

[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "ts_kind_lab"
  retention_policy = "lab_infinite"
```

Đây là **đoạn cấu hình mẫu trong lab** (trên máy Telegraf có các plugin đó), không bắt buộc mọi hệ điều hành phải có cùng tên interface mạng. Plugin `inputs.cpu` thường xuất **CPU usage %** được tính theo chu kỳ từ các tick counter, có thể trình bày như gauge. Plugin `inputs.net` xuất các byte/packet counter theo interface; với các field như `bytes_recv` và `bytes_sent`, cần tính tốc độ theo thời gian nếu muốn xem bandwidth thay vì tổng từ lúc khởi tạo. Hãy kiểm tra field thực tế bằng `SHOW FIELD KEYS` vì phiên bản plugin và cấu hình có thể khác.

Nếu gửi event từ ứng dụng, hệ thống thu thập có thể chuyển thành line protocol theo schema `operation_event` hoặc dùng pipeline log/event riêng. Với InfluxDB 1.x, endpoint ghi là HTTP `POST /write?db=...&rp=...` và truy vấn InfluxQL qua `/query`. **Telegraf `outputs.influxdb` là output kiểu v1**; `outputs.influxdb_v2` sử dụng cơ chế cấu hình và API khác.

### 7.1. Phân biệt phiên bản công cụ với ngữ nghĩa dữ liệu

| Vấn đề | InfluxDB 1.x (lab) | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| Tổ chức lưu giữ | Database + retention policy | Bucket gắn với tổ chức và thời hạn lưu | Database và cấu hình retention theo sản phẩm/phiên bản |
| Ngôn ngữ/query API chủ đạo | InfluxQL và `/query` | Flux và/hoặc khả năng tương thích InfluxQL tùy triển khai | SQL và InfluxQL theo khả năng bản 3.x cụ thể; không giả định hỗ trợ đầy đủ lệnh 1.x |
| Cách suy luận gauge/counter/event | Dựa trên ý nghĩa, timestamp, đơn vị | Giữ nguyên nguyên tắc, đổi tên/cú pháp hàm | Giữ nguyên nguyên tắc, chọn hàm/đường truy vấn phiên bản tương ứng |
| Điều không nên làm | Lấy `MEAN` counter tích lũy để tính RPS | Coi mọi bucket có cùng schema/API như RP 1.x | Mang nguyên `CREATE RETENTION POLICY` hay InfluxQL CQ của 1.x sang SQL 3.x |

Hệ thống cảnh báo cần hiểu đúng bản chất chỉ số **dù dùng InfluxQL, Flux hay SQL**. Không có một câu lệnh rate, reset hoặc event-count dùng nguyên vẹn cho mọi thế hệ InfluxDB; đặc biệt đừng suy rằng cơ chế continuous query 1.x tồn tại đồng nhất trên mọi phiên bản 3.x.

## 8. Thiết kế dashboard, cảnh báo và chính sách lưu giữ

### 8.1. Từ kiểu dữ liệu sang biểu đồ

| Kiểu dữ liệu | Biểu đồ/đầu ra thường hữu ích | Quy tắc cảnh báo gợi ý | Lỗi cần tránh |
|---|---|---|---|
| Gauge nhiệt độ | Giá trị mới nhất có kiểm tra độ mới, đường min/max/mean | `MAX(temp) > 35°C` trong thời gian đáng kể, có cảnh báo mất mẫu riêng | `fill(0)` làm giả tụt nhiệt; `LAST` quá cũ |
| Counter request | RPS theo instance và tổng RPS hợp lệ | Tỷ lệ lỗi hoặc RPS bất thường **trên delta/rate** | Coi `requests_total` là RPS, không nhận biết reset |
| Counter byte mạng | Byte/s (có thể đổi sang bit/s bằng nhân 8) | Tốc độ gần bão hòa băng thông | Dùng trung bình giá trị byte cộng dồn |
| Event triển khai | Marker trên timeline, nhật ký các bản phát hành | Báo ngay khi có `kind=deploy` và `success=false` | Chỉ xem tổng count rồi bỏ mất phiên bản và context |
| Event lỗi ứng dụng | Số sự kiện theo 1m/5m; drill down vào log/trace | Đếm lỗi tăng quá ngưỡng, có điều kiện về lưu lượng | Coi “không có event” là khỏe mạnh khi hệ thống ghi có thể đang ngừng |

**Ví dụ tỷ lệ lỗi:** Với hai counter `requests_total` và `errors_total` từ cùng service, tỷ lệ lỗi trong cửa sổ nên dựa trên **số request lỗi phát sinh / số request phát sinh** trong cùng cửa sổ (đã xử lý reset). Không chia trực tiếp hai *giá trị counter tích lũy* nếu mục tiêu là tỷ lệ lỗi của 5 phút gần đây. Với lưu lượng nhỏ, đặt điều kiện đủ số mẫu/request để tránh báo động từ một lỗi duy nhất.

**Ví dụ sự kiện và gauge liên quan:** Khi có `deploy` lúc 10:00, có thể đặt marker trên biểu đồ `cpu_usage_percent` hoặc `error_rate`. Khi metric tăng sau deploy, đó mới là **tương quan theo thời gian**; cần thêm kiểm chứng để kết luận nguyên nhân. Event cung cấp bối cảnh thay đổi, gauge/counter cung cấp quan sát hành vi sau thay đổi.

### 8.2. Downsampling: phải giữ đúng phép toán

Giữ dữ liệu thô rất lâu tốn đĩa; retention policy quy định thời gian lưu, còn việc tạo tổng hợp cần query/pipeline riêng (trong InfluxDB 1.x có thể dùng continuous query). Nhưng phép rollup phải phụ thuộc ý nghĩa:

| Loại | Rollup phù hợp | Mất mát cần cân nhắc |
|---|---|---|
| Gauge | `MIN`, `MAX`, `MEAN`, `LAST`, số mẫu | Chỉ lưu `MEAN` có thể mất đỉnh; mẫu không đều gây lệch |
| Cumulative counter | Tổng các delta hợp lệ, tốc độ trung bình trên khoảng, cờ reset, độ phủ mẫu | `MEAN(counter)` không cho throughput; reset trong cửa sổ làm kết quả sai nếu bỏ qua |
| Event | `COUNT` theo loại/trạng thái và cửa sổ; giữ các event quan trọng | Nếu xóa raw event, mất payload, thứ tự và khả năng điều tra từng lần |

Với dữ liệu metric thời gian thực, có thể lưu raw trong RP ngắn và rollup trong RP dài. Khi lưu counter, cân nhắc xử lý reset **trước** khi nén thành tổng theo giờ; nếu chỉ lưu một mẫu counter cuối mỗi giờ, một restart giữa giờ có thể xóa dấu vết request đã xử lý. Với event, bản tổng hợp theo phút không thay thế lịch sử chi tiết cần cho forensic/audit.

**Một kiểm soát vận hành bắt buộc:** Theo dõi sức khỏe pipeline ingest riêng (mẫu heartbeat, độ trễ ingest, lỗi ghi, số series, độ lệch timestamp). Dashboard chỉ hiển thị “không có điểm” không đủ phân biệt hệ thống yên ổn và hệ thống telemetry đã hỏng.

## 9. Những lỗi suy luận phổ biến

| Dấu hiệu | Vì sao sai? | Cách sửa |
|---|---|---|
| “Counter 17.000 nghĩa là 17.000 request trong một phút” | 17.000 có thể là tổng từ khi service khởi động | Tính delta/rate trên đúng khoảng và đúng instance |
| “Counter về 5 thì service xử lý −200 request” | Counter reset/wrap, không thể giảm số request đã phục vụ | Phát hiện và phân tách vòng đời; đối chiếu log restart |
| “`COUNT(requests_total)` = số request” | `COUNT` đếm **mẫu có field**, không cộng số request | Tính tăng trưởng của counter hoặc đếm event từng request |
| “Cứ có giá trị số thì lấy `MEAN` được” | Trung bình counter tích lũy hoặc mã sự kiện không trả metric hữu ích | Xác định đơn vị, ý nghĩa và toán tử trước |
| “Nhiệt độ thiếu một phút thì nhiệt độ bằng 0” | Không quan sát thấy không có nghĩa là số đo 0 | Tách missing/stale khỏi zero |
| “Đếm được 0 lỗi = chắc chắn 0 lỗi đã xảy ra” | Collector có thể chết, buffer tràn, event đến trễ | Giám sát pipeline và độ phủ dữ liệu |
| “Sự kiện là mọi dòng có `success=true`” | Boolean cũng có thể là trạng thái mẫu định kỳ | Hỏi dòng đó đại diện một lần xảy ra hay trạng thái hiện tại |
| “Thêm `event_id` làm field thì không trùng point” | Field không thay đổi identity point theo measurement + tags + timestamp | Thiết kế timestamp/series phù hợp; cân nhắc event store chuyên biệt |
| “Lấy tốc độ bằng delta/10 vì agent gửi mỗi 10 giây” | Khoảng thời gian thực có thể khác do trễ/mất mẫu | Dùng timestamp quan sát để tính `Δt` |
| “SUM counter của các instance trước rồi đạo hàm là đủ” | Instance restart, biến mất và được tạo mới sẽ làm tổng nhảy sai | Tính rate ở từng instance, rồi tổng hợp các rate hợp lệ |

## 10. Bài tập ứng dụng và lời giải

### Bài 1 — Phân loại và chọn phép toán

Một hệ thống cửa hàng có các field:

1. `items_in_cart=3`, số món hiện nằm trong giỏ.
2. `orders_total=7600`, tổng đơn hàng từ khi tiến trình chạy.
3. `order_completed`, một event với `order_id` và timestamp.
4. `orders_last_5m=42`, số đơn đã hoàn tất trong 5 phút gần nhất.
5. `battery_pct=87`, pin thiết bị giao hàng.

**Lời giải:** (1) gauge; (2) cumulative counter; (3) event; (4) số đếm **theo cửa sổ**, không phải counter tích lũy; (5) gauge. Với (2), tính rate/delta để xem đơn hàng mới; với (3), đếm event theo cửa sổ; với (4), phải biết cửa sổ có trượt/chồng nhau hay không trước khi cộng các giá trị.

### Bài 2 — Tính tốc độ và phát hiện reset

Mẫu `bytes_sent` của `device=edge-01` vào 12:00:00, 12:00:20, 12:00:50 lần lượt là 1000, 3000, 4500 byte. Tính byte/s cho hai khoảng, và giải thích vì sao chia delta thứ hai cho 20 là sai.

**Lời giải:** Khoảng 1: `(3000−1000)/20 = 100 byte/s`. Khoảng 2: `(4500−3000)/30 = 50 byte/s`. Hai mẫu cuối cách nhau **30 giây**, không phải 20. Nếu mẫu cuối là 100 byte, cần xét reset/wrap thay vì diễn giải tốc độ âm.

### Bài 3 — Viết truy vấn đúng trên lab

**Yêu cầu A:** Lấy nhiệt độ cao nhất theo cảm biến trong khoảng lịch sử đã nạp.

```sql
SELECT MAX("celsius") AS "max_c" FROM "lab_infinite"."room_temp" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY "device"
```

**Yêu cầu B:** Tìm số lần event `rollback` trong 4 phút đầu.

```sql
SELECT COUNT("occurred") AS "rollbacks" FROM "lab_infinite"."operation_event" WHERE "kind" = 'rollback' AND time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z'
```

**Yêu cầu C:** Tính số request/giây từ counter tại mỗi cửa sổ phút.

```sql
SELECT NON_NEGATIVE_DERIVATIVE(LAST("requests_total"), 1s) AS "rps" FROM "lab_infinite"."http_requests" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:05:00Z' GROUP BY time(1m), "instance" fill(none)
```

**Đối chiếu:** (A) nhiệt độ tối đa 30,0 °C; (B) một rollback; (C) các tốc độ không âm trên các khoảng không reset lần lượt 1,00, 0,25 và 0,50 request/s, cùng một khoảng reset không có tốc độ không âm hợp lệ.

### Bài 4 — Phát hiện lỗi thiết kế schema

Một nhóm định ghi dữ liệu mỗi request dưới dạng `api,request_id=<UUID>,route=/orders/123 latency_ms=25`, rồi nói sẽ dùng `MEAN(latency_ms)` theo route. Có vấn đề gì?

**Gợi ý lời giải:** `request_id` có cardinality rất lớn; `route=/orders/123` có ID động và cũng có thể tạo vô số tag value; dùng `route_template=/orders/:id` hoặc một route chuẩn hóa (nếu loại truy vấn cần nhóm theo route), đặt request ID vào field/log/trace khi cần drill down. `latency_ms` là số đo **cho từng event request**, có thể tổng hợp trung bình/phân vị nhưng phải phân biệt phân phối số request với gauge trạng thái hiện tại. Với lưu lượng rất lớn, cân nhắc metrics tổng hợp/histogram cùng kho trace thay vì ghi mọi request làm một series riêng trong InfluxDB.

## 11. Ghi nhớ và tài liệu tham khảo

1. **Gauge** biểu diễn *mức đo tại một thời điểm*; hỏi “hiện tại bao nhiêu, min/max/mean thế nào?”. Dữ liệu thiếu và dữ liệu bằng 0 là hai trường hợp khác nhau.
2. **Cumulative counter** biểu diễn *tổng cộng dồn trong một vòng đời*; hỏi “tăng bao nhiêu, nhanh đến mức nào?”. Luôn tính theo timestamp, kiểm tra reset và không nhầm số mẫu với tổng đơn vị đã xử lý.
3. **Event** biểu diễn *một lần xảy ra*; hỏi “xảy ra lúc nào, loại gì, bao nhiêu lần, trong bối cảnh nào?”. Lưu event time và đánh giá nguy cơ trùng point, thiếu hoặc đến trễ.
4. **Rate và windowed count** là đại lượng **dẫn xuất**. Chúng có thể được ghi như field số, nhưng không vì thế trở thành counter tích lũy.
5. Trong InfluxDB, measurement/tag/field/timestamp là **hình thức lưu trữ**; ngữ nghĩa gauge/counter/event thuộc về dữ liệu nguồn và thiết kế truy vấn. Cú pháp khác giữa các thế hệ, nguyên tắc phân tích không đổi.

Tài liệu chính thức (đối chiếu cụ thể cho lab InfluxDB 1.x):

- [InfluxDB OSS v1 — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — field types, timestamp, duplicate points, precision.
- [InfluxDB OSS v1 — InfluxQL functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/) — `LAST`, `MEAN`, `COUNT`, `NON_NEGATIVE_DERIVATIVE`; yêu cầu hàm lồng khi kết hợp `GROUP BY time()`.
- [InfluxDB OSS v1 — Explore data with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — lọc thời gian, `GROUP BY time()`, `fill()`, nhóm theo tag.
- [InfluxDB OSS v1 — Manage your database](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — database, retention policy, `DURATION INF`.
- [InfluxDB OSS v1 — Write data](https://docs.influxdata.com/influxdb/v1/guides/write_data/) — CLI `INSERT` và HTTP `/write`.
- [Telegraf — Inputs](https://docs.influxdata.com/telegraf/v1/plugins/inputs/) và [Outputs](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — plugin và hình thức ingest theo phiên bản.
