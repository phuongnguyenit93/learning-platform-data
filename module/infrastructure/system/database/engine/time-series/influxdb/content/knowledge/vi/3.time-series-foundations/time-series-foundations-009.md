# Đơn vị đo, chu kỳ lấy mẫu và ảnh hưởng đến ý nghĩa kết quả

> **Chương:** Nền tảng thời gian. **Phạm vi:** hệ thống chuỗi thời gian với **InfluxDB**, cảm biến, metrics và sự kiện. Các ví dụ thao tác sử dụng **InfluxDB OSS 2.x**, cú pháp line protocol, CLI `influx` 2.x, **Telegraf** và **Flux**. Khái niệm đơn vị, nhịp lấy mẫu và ý nghĩa thống kê áp dụng cho nhiều thế hệ InfluxDB; cú pháp truy vấn từng thế hệ khác nhau.

Một biểu đồ hiển thị “nhiệt độ trung bình 35” chưa đủ để đưa ra quyết định. **35 là °C hay °F?** Giá trị là trung bình của **bốn bản ghi**, trung bình theo **thời gian**, hay trung bình của **các thiết bị**? Cảm biến lấy mẫu mỗi 10 giây hay 10 phút? Có một đoạn mất tín hiệu 30 phút không? Tất cả đều ảnh hưởng đến ý nghĩa kết quả, dù câu truy vấn vẫn chạy thành công.

## 1. Sau bài học, bạn có thể

1. Phân biệt **đại lượng, đơn vị, độ phân giải cảm biến, độ chính xác và độ phân giải timestamp**.
2. Phân biệt **chu kỳ đo ở thiết bị, chu kỳ thu thập, chu kỳ gửi/flush, cửa sổ tổng hợp** và độ phân giải biểu đồ.
3. Chọn cách tính phù hợp cho **gauge**, **counter**, **event**, **rate**; nêu rõ đơn vị đầu ra.
4. Giải thích vì sao lấy mẫu thưa bỏ sót đỉnh, dữ liệu thiếu gây lệch và lấy trung bình theo số mẫu khác với trung bình theo thời gian.
5. Thực hành ghi điểm có đơn vị/timestamp rõ ràng, truy vấn `mean`, `max`, `count`, `derivative` và kiểm tra khoảng cách mẫu bằng **Flux trên InfluxDB 2.x**.
6. Xây dựng tiêu chuẩn lấy mẫu, retention và cảnh báo phù hợp nhu cầu giám sát mà không làm sai diễn giải dữ liệu.

## 2. Bốn tầng ý nghĩa của một giá trị

Trong một hệ thống đo đạc, cần phân biệt:

| Tầng | Câu hỏi | Ví dụ nhiệt độ |
|---|---|---|
| **Đại lượng (quantity)** | Đang đo thứ gì? | Nhiệt độ không khí trong phòng |
| **Đơn vị (unit)** | Giá trị được biểu diễn bằng đơn vị nào? | `°C` |
| **Cách đo** | Mẫu tức thời, trung bình trong 10 giây hay giá trị cao nhất trong 10 giây? | Nhiệt độ tại thời điểm cảm biến đọc |
| **Thời điểm/tần suất** | Mẫu ứng với lúc nào và khoảng cách giữa các mẫu là bao lâu? | Mỗi 10 giây, dùng thời điểm thiết bị đo |

Ví dụ `temperature_c=30.0` chỉ có nghĩa đầy đủ khi biết thiết bị đang báo **30,0°C** là mẫu tức thời, không phải giá trị trung bình đã lọc qua 5 phút. Một thống kê có thể đúng về mặt số học nhưng **không đúng về mặt nghiệp vụ** nếu thiếu những thông tin này.

### 2.1 Đơn vị trong schema InfluxDB

Trong InfluxDB OSS 2.x, **field số không mang kiểu đơn vị vật lý**. Giá trị `28.4` là số thực; server không biết đó là 28,4°C hay 28,4°F và **không tự đổi đơn vị**. Hãy đặt field có đơn vị rõ ràng, nhất quán ở khâu thu thập:

| Field đề xuất | Nghĩa | Đơn vị | Kiểu dữ liệu |
|---|---|---|---|
| `temperature_c` | Nhiệt độ | °C | float |
| `humidity_pct` | Độ ẩm tương đối | % | float |
| `pressure_pa` | Áp suất | pascal (Pa) | float |
| `latency_ms` | Thời gian chờ | mili giây (ms) | float hoặc integer |
| `bytes_total` | Số byte tích lũy | byte | integer |
| `energy_kwh_total` | Năng lượng tích lũy | kWh | float |
| `event_count` | Số sự kiện trong một khoảng **đã biết** | sự kiện/khoảng | integer |

Một dòng line protocol có cấu trúc `measurement,tag=value field=value timestamp`:

```text
room_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2 1704067200
```

Với tham số ghi `precision=s`, timestamp cuối dòng là **2024-01-01T00:00:00Z**. `device_id` và `site` là **tags** dùng nhận dạng/lọc; hai đại lượng đo là **fields**. Các suffix `_c` và `_pct` là quy ước schema của chúng ta, không phải cú pháp đặc biệt mà InfluxDB tự xử lý.

**Sai lầm phổ biến:** Một cảm biến gửi 86°F còn cảm biến khác gửi 30°C nhưng đều ghi vào field `temperature_c`. Khi đó phép `mean()` trộn hai thang đo và không mang ý nghĩa vật lý.

### 2.2 Chuyển đơn vị trước khi tổng hợp

- Từ °C sang °F: \(\displaystyle F = \frac{9}{5}C + 32\).
- Từ °F sang °C: \(\displaystyle C = \frac{5}{9}(F-32)\).
- Từ °C sang kelvin: \(\displaystyle K = C + 273{,}15\).
- `1 s = 1.000 ms = 1.000.000 μs = 1.000.000.000 ns`.
- `1 byte = 8 bit`; **MB** (thập phân) và **MiB** (nhị phân) khác nhau: `1 MB = 10⁶ byte`, `1 MiB = 2²⁰ byte`.

Ví dụ, **86°F = 30°C**. Nếu thiết bị xuất °F, phải chuyển thành °C trước khi ghi vào `temperature_c`; hoặc ghi field riêng `temperature_f` và truy vấn có bước chuẩn hóa trước khi gộp.

Trong **Flux 2.x**, chuyển đơn vị cho các hàng nhiệt độ có kiểu float:

```flux
from(bucket: "metrics_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "room_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> map(fn: (r) => ({
    r with
    _value: r._value * 9.0 / 5.0 + 32.0,
    _field: "temperature_f"
  }))
```

Đoạn này đổi **giá trị kết quả truy vấn**, không sửa các point đã lưu trong bucket. Nếu lưu cả Celsius và Fahrenheit cho cùng một hiện tượng, phải mô tả cột nào là dữ liệu chuẩn để tránh đếm trùng hoặc dùng nhầm.

### 2.3 Độ phân giải, độ chính xác và timestamp precision

Ba thuật ngữ dễ bị đánh đồng:

- **Độ phân giải phép đo:** bước thay đổi nhỏ nhất sensor báo được, ví dụ 0,1°C.
- **Độ chính xác phép đo:** mức sai lệch so với chuẩn, ví dụ ±0,5°C trong điều kiện hiệu chuẩn cụ thể.
- **Timestamp precision:** số mức thời gian mà dữ liệu mã hóa (`s`, `ms`, `us`, `ns`), **không nói lên độ chính xác của đồng hồ hay sensor**.

Một sensor có độ phân giải 0,1°C không thể được biến thành sensor chính xác 0,001°C chỉ bằng cách lưu `28.400`. Tương tự, dùng nanosecond timestamp không khiến dữ liệu lấy mẫu mỗi phút trở thành dữ liệu một tỷ mẫu mỗi giây.

Ở **InfluxDB OSS 2.x**, API `/api/v2/write` mặc định dùng **nanoseconds** cho timestamp số nếu không khai báo `precision`. Với epoch giây `1704067200` phải dùng `precision=s`; nếu gửi sai precision, điểm có thể rơi vào thời gian gần năm 1970 hoặc bị từ chối do giới hạn retention.

## 3. Các loại chu kỳ thời gian không thay thế cho nhau

Xét một hệ thống cảm biến chuyển dữ liệu về Telegraf rồi vào InfluxDB:

```mermaid
flowchart LR
    S["Sensor: đo mỗi 2 s"] -->|"Gateway"| C["Telegraf: thu mỗi 10 s"]
    C -->|"Đệm / batch, flush mỗi 30 s"| I["InfluxDB: ghi các point"]
    I -->|"aggregateWindow: 5 phút"| A["Đồ thị / cảnh báo"]
    A --> D["Dashboard: mỗi pixel tương ứng nhiều giây"]
```

| Chu kỳ/thời gian | Định nghĩa | Điều gì thay đổi khi điều chỉnh? |
|---|---|---|
| **Chu kỳ lấy mẫu ở sensor** `Δt_sensor` | Khoảng giữa hai lần thiết bị đo thực tế | Khả năng nhìn thấy biến động ngắn |
| **Chu kỳ thu thập/scrape** `Δt_collect` | Khoảng giữa hai lần agent đọc/nhận dữ liệu | Số mẫu nhìn thấy nếu agent chỉ đọc trạng thái hiện tại |
| **Chu kỳ flush** `Δt_flush` | Bao lâu agent cố đẩy dữ liệu đã gom | Độ trễ gửi, số lần request; không nhất thiết đổi timestamp mẫu |
| **Cửa sổ tổng hợp** `W` | Khoảng ghép các điểm khi tính mean/max/count | Số điểm đầu ra và thông tin chi tiết bị làm mờ |
| **Bước hiển thị** `Δt_display` | Mức thời gian được đại diện bởi mỗi điểm/pixel chart | Độ mịn của đồ thị, không tăng dữ liệu thực |
| **Retention** `R` | Dữ liệu được giữ trong bucket bao lâu | Khả năng tra cứu lịch sử, dung lượng |

**Ví dụ:** Cảm biến đo mỗi 2 giây nhưng Telegraf chỉ đọc “giá trị mới nhất” mỗi 10 giây: một số thay đổi giữa hai lần đọc có thể **mất trước khi đến DB**. Ngược lại, nếu gateway **buffer toàn bộ mẫu đo mỗi 2 giây** và agent lấy cả batch, flush mỗi 30 giây vẫn có thể bảo toàn từng mẫu 2 giây cùng timestamp gốc. Điểm khác biệt nằm ở cách lấy dữ liệu, không nằm ở tham số flush riêng lẻ.

### 3.1 Tần số lấy mẫu và số mẫu kỳ vọng

Với chu kỳ đều `Δt` giây, tần số mẫu `f_s = 1/Δt` (Hz). Nếu không mất mẫu, trong một ngày 86.400 giây, số mẫu xấp xỉ:

\[
N_{\text{ngày}} \approx \frac{86400}{\Delta t_{\text{giây}}}
\]

| Chu kỳ | Tần số | Mẫu/kênh/ngày | Ý nghĩa |
|---|---:|---:|---|
| 1 giây | 1 Hz | 86.400 | Theo dõi biến động nhanh hơn, nhiều dữ liệu |
| 10 giây | 0,1 Hz | 8.640 | Thường phù hợp metrics máy chủ, tùy SLA |
| 1 phút | 1/60 Hz | 1.440 | Thích hợp xu hướng chậm; có thể lỡ đỉnh ngắn |
| 5 phút | 1/300 Hz | 288 | Nhẹ về lưu trữ nhưng không phát hiện được nhiều sự kiện thoáng qua |

Đây là **ước lượng cho lịch đều**, không bảo đảm có đúng từng ấy point. Số thực tế phụ thuộc gián đoạn, retry, dedup, thay đổi thời gian lấy mẫu và cách ghi nhiều field trong cùng point.

**Bài toán dung lượng:** Với 250 cảm biến, mỗi sensor ghi **1 point chứa 3 fields** mỗi 10 giây, mỗi ngày có khoảng:

\[
250 \times \frac{86400}{10} = 2.160.000\ \text{point/ngày}.
\]

Đó là **2,16 triệu point/ngày** chứa tối đa **6,48 triệu giá trị field/ngày** nếu cả ba field luôn có mặt. Không thể suy thẳng ra số byte lưu trữ chỉ bằng nhân với một kích thước point cố định; còn có compression, tag index, metadata, retention và engine. Nếu chuyển sang 1 giây, số point danh nghĩa tăng khoảng **10 lần**.

### 3.2 Cấu hình Telegraf: interval khác flush_interval

Ví dụ cho input thu CPU và output InfluxDB **2.x**:

```toml
[agent]
  interval = "10s"
  round_interval = true
  collection_jitter = "0s"
  flush_interval = "30s"
  flush_jitter = "0s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  organization = "plant-ops"
  bucket = "metrics_raw"
  token = "$INFLUX_WRITE_TOKEN"
```

- `interval="10s"`: lịch thu thập của các **service input** thông thường; từng plugin có thể có cơ chế nhận dữ liệu hay tùy chọn interval riêng.
- `flush_interval="30s"`: lịch output cố gửi dữ liệu đang đệm. Đây **không phải** lệnh “chỉ giữ một mẫu trên 30 giây”.
- `metric_batch_size` và `metric_buffer_limit`: kiểm soát số metric gửi mỗi batch và giới hạn đệm; khi output bị nghẽn, buffer hữu hạn có thể mất dữ liệu.
- `collection_jitter`, `flush_jitter`: khi khác 0, thời điểm thực tế có thể lệch lịch; không nên mặc định các khoảng mẫu hoàn toàn bằng nhau.

Đoạn trên chỉ minh họa **nhịp lấy mẫu và nhịp gửi**. Cần triển khai đúng plugin thu, token có quyền **write** bucket và giám sát output errors. Không dùng giá trị giả định `30s` làm “thời gian sự kiện” của mọi point trong batch.

## 4. Lấy mẫu thưa gây mất thông tin như thế nào?

### 4.1 Bỏ sót đỉnh ngắn

Một nhiệt độ tăng đột ngột lên **80°C** trong 3 giây rồi trở về 28°C:

```text
Thời gian       00s    05s    08s    10s    20s
Nhiệt độ        28     80     28     28     28   (°C)
Mẫu mỗi 10s     ●                    ●      ●
Giá trị ghi     28                   28     28
```

Kết quả lưu không hề có giá trị 80°C. Không có câu truy vấn `max()` nào trên **các mẫu đã ghi** có thể khôi phục chính xác đỉnh đã bỏ lỡ. Cần tăng nhịp lấy mẫu hoặc cho thiết bị gửi **max trong khoảng**, alarm/event theo ngưỡng hay buffer mẫu tốc độ cao.

### 4.2 Aliasing: biến động nhanh có thể thành hình dạng sai

Với tín hiệu tuần hoàn có tần số cao nhất `f_max`, lý thuyết lấy mẫu lý tưởng đòi hỏi **`f_s > 2f_max`** để tránh aliasing với điều kiện phù hợp; trong hệ thống thực cần **bộ lọc chống alias, dư địa và hiểu biết về nhiễu**. Công thức này **không bảo đảm** bắt được mọi spike ngắn, sự kiện hiếm hay tín hiệu không giới hạn băng thông.

Ví dụ dao động hoàn chỉnh mỗi 20 giây được lấy mẫu đúng 20 giây một lần và luôn vào cùng pha: đồ thị có thể trông **phẳng**, dù quá trình thật liên tục dao động. “Nhìn thấy đồ thị mượt” không có nghĩa tín hiệu thật ít biến động.

### 4.3 Chọn chu kỳ theo câu hỏi nghiệp vụ

| Nhu cầu | Cách tiếp cận thường hợp lý | Cần lưu ý |
|---|---|---|
| Đồ thị nhiệt độ môi trường thay đổi chậm | Mẫu 10–60 giây, tổng hợp vài phút | Xác nhận có cần bắt sự cố nhiệt ngắn |
| CPU spike 2 giây | Mẫu nhanh hơn 2 giây **hoặc** thu thập max/event phù hợp | Trung bình 1 phút làm mờ spike |
| Giám sát yêu cầu HTTP | Event per request hoặc bộ đếm/histogram đúng định nghĩa | Poll giá trị “số request hiện tại” không tương đương đếm event |
| Số điện tăng dần | Ghi **counter tích lũy** cùng timestamp và tính rate/increase | Reset, wraparound, thiếu mẫu, đơn vị kWh |
| Báo cáo xu hướng theo ngày | Có thể downsample sau khi giữ raw đủ thời gian | Tách mean/max/count; xác định chính sách late arrival |

Không có chu kỳ “đúng cho mọi metrics”. Quyết định nên bám vào **thời gian biến động quan tâm**, giới hạn sensor, SLA phát hiện, mạng, pin, dung lượng và độ trễ chấp nhận.

## 5. Chọn đúng phép tổng hợp theo kiểu metric

Một dữ liệu “số” có thể là các đại lượng rất khác nhau:

| Kiểu | Ví dụ | Hàm thường hữu ích | Sai lầm cần tránh |
|---|---|---|---|
| **Gauge** — mức tức thời | nhiệt độ °C, bộ nhớ bytes | `mean`, `min`, `max`, `last`, percentile | `sum` nhiều gauge rồi gọi là “tổng nhiệt độ” |
| **Counter tích lũy** | `bytes_total`, `requests_total` | độ tăng/`derivative` theo thời gian, xử lý reset | `mean` các giá trị counter rồi gọi là throughput |
| **Event** — từng lần xảy ra | lỗi, mở cửa, request | `count` các bản ghi, nhóm theo khoảng | `count` số mẫu polling để suy số sự kiện |
| **Rate** — lượng trên thời gian | request/s, bytes/s | `mean`, `max`, phân phối theo cửa sổ đúng nghĩa | Nhầm rate với tổng lượng trong cửa sổ |
| **Duration/latency** | thời gian phản hồi ms | median/p95/p99, max, phân bố | Cộng latency rồi gọi là thời gian trôi qua |

### 5.1 Cùng tập mẫu, mean và max kể câu chuyện khác nhau

Trong một phút, có bốn giá trị nhiệt độ `20°C, 20°C, 50°C, 50°C`:

- **Trung bình theo số mẫu:** \((20 + 20 + 50 + 50)/4 = 35\,°C\).
- **Giá trị lớn nhất:** \(50\,°C\).
- **Số mẫu đã quan sát:** 4.

Nếu cảnh báo “đã từng vượt 45°C” thì `max` quan trọng hơn `mean`. Nếu báo cáo mức trung bình, trước tiên phải hỏi: **trung bình theo số mẫu** hay **trung bình theo thời gian**?

### 5.2 Mean theo số mẫu khác mean theo thời gian

Giả sử cảm biến báo giá trị theo mô hình **giữ nguyên đến mẫu kế tiếp** (piecewise-constant/last observation carried forward), trong cửa sổ từ 00:00:00 đến **00:01:00 (không gồm mốc kết thúc)**:

| Thời điểm mẫu | Nhiệt độ | Giả định giá trị giữ đến |
|---|---:|---|
| 00:00:00 | 20°C | 00:00:10 (10 s) |
| 00:00:10 | 20°C | 00:00:20 (10 s) |
| 00:00:20 | 50°C | 00:00:50 (30 s) |
| 00:00:50 | 50°C | 00:01:00 (10 s) |

Trung bình **theo thời gian** theo giả định giữ giá trị là:

\[
\bar T_{\mathrm{time}}
=\frac{20\times10+20\times10+50\times30+50\times10}{60}
=\mathbf{40\,^\circ C}.
\]

Vì vậy **35°C** (`mean` bốn mẫu) và **40°C** (time-weighted mean giả định giữ mẫu) **đều đúng theo hai định nghĩa khác nhau**. Nếu sensor đo tức thời và nhiệt độ đổi liên tục giữa mẫu, 40°C vẫn chỉ là **ước lượng phụ thuộc giả định**; không phải nhiệt độ thật được chứng minh.

Trong InfluxDB 2.x, `aggregateWindow(every: 1m, fn: mean)` là **trung bình số học của các điểm hiện diện trong cửa sổ**, **không tự gán trọng số cho khoảng cách thời gian**. Nếu cần time-weighted average, phải định nghĩa phương pháp nội suy/giữ mẫu, xử lý đầu-cuối cửa sổ và khoảng mất tín hiệu, rồi tính tích phân có trọng số một cách có chủ đích.

### 5.3 Count, rate và dimension của kết quả

Với một measurement `door_open` ghi **một point trên mỗi sự kiện**, `count()` trong cửa sổ 1 phút trả **số lần mở cửa/phút** khi hiểu rõ chiều rộng cửa sổ. Nhưng nếu sensor xuất field `opened_total` là counter và bạn poll 10 giây/lần, `count` trả **số lần poll**, không phải số lần mở cửa. Phải lấy **độ tăng counter** có xử lý reset.

Các phép biến đổi thường đi cùng đổi đơn vị:

- `count`: số point/sự kiện **trong cửa sổ** (đơn vị count).
- `rate = Δcounter / Δt`: byte/s, request/s hoặc count/s tùy counter.
- `mean(temperature_c)`: °C; `max(temperature_c)`: °C.
- `integral(power_w)` theo thời gian: W·s = joule; nếu muốn Wh phải đổi đơn vị thời gian và chia hệ số phù hợp.
- `derivative(energy_kwh_total)` theo **giờ**: kWh/h = **kW** (công suất trung bình trên khoảng lấy vi phân).

Không gọi một con số là “lượng” khi nó thật ra là “tốc độ”; ví dụ **100 KB/s trong 30 s** tương đương khoảng **3.000 KB** (nếu rate không đổi), không phải 100 KB.

## 6. Thực hành: dữ liệu thưa và sự khác nhau giữa mean, max, elapsed

**Yêu cầu:** InfluxDB OSS 2.x chạy ở `http://localhost:8086`; có organization `plant-ops`, CLI `influx` 2.x và token quản trị phù hợp. Các lệnh sau dành cho **Bash**. Sử dụng dữ liệu cố định **2024-01-01** để kết quả có thể kiểm chứng bất kể ngày thử nghiệm; tạo bucket `sampling_lab` **retention vô hạn** (`0`) nhằm không loại bỏ timestamp lịch sử. Dùng bucket này riêng cho bài thực hành và xóa khi xong.

### Bước 1 — Tạo bucket và cấu hình CLI

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="THAY_BANG_TOKEN_CO_QUYEN"

# Nếu sampling_lab đã tồn tại thì không tạo lại.
influx bucket create --org "$INFLUX_ORG" \
  --name sampling_lab --retention 0

influx bucket list --org "$INFLUX_ORG"
```

Token phải được bảo vệ; bản ghi ví dụ chỉ dùng placeholder. Trong sản xuất, tách token ghi/đọc theo **quyền tối thiểu**.

### Bước 2 — Ghi bốn mẫu nhiệt độ không đều

Ghi lần lượt tại `00:00:00`, `00:00:10`, `00:00:20` và `00:00:50 UTC`. Mỗi dòng thuộc measurement `room_sensor`, một series định danh bởi `site=hcm,device_id=s-01` và field `temperature_c`:

```bash
influx write --org "$INFLUX_ORG" --bucket sampling_lab --precision s \
  'room_sensor,device_id=s-01,site=hcm temperature_c=20.0 1704067200'
influx write --org "$INFLUX_ORG" --bucket sampling_lab --precision s \
  'room_sensor,device_id=s-01,site=hcm temperature_c=20.0 1704067210'
influx write --org "$INFLUX_ORG" --bucket sampling_lab --precision s \
  'room_sensor,device_id=s-01,site=hcm temperature_c=50.0 1704067220'
influx write --org "$INFLUX_ORG" --bucket sampling_lab --precision s \
  'room_sensor,device_id=s-01,site=hcm temperature_c=50.0 1704067250'
```

Timestamp trong dòng là **epoch seconds**; `--precision s` bắt buộc để diễn giải đúng đơn vị. Không dùng `range(start: -1h)` cho dữ liệu lịch sử này; hãy chọn thời gian tuyệt đối.

### Bước 3 — Truy vấn bốn mẫu thô

```flux
from(bucket: "sampling_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> sort(columns: ["_time"])
```

Flux `range()` lấy `start` **bao gồm** và `stop` **loại trừ**. Vì vậy cả bốn điểm trong 00:00–00:01 được lấy, còn điểm đúng `00:01:00Z` nếu có sẽ thuộc cửa sổ sau.

### Bước 4 — Tính trung bình theo số mẫu trong một cửa sổ

```flux
from(bucket: "sampling_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "sample_mean_c")
```

**Kết quả mong đợi:** `_value = 35.0`, **đơn vị °C**. Flux mặc định đặt timestamp cho điểm tổng hợp ở **cuối cửa sổ** qua `timeSrc: "_stop"`, nên `_time` của kết quả thường là **00:01:00Z**. Đây là **mốc đại diện cho cửa sổ tổng hợp**, không phải timestamp của một phép đo gốc lúc 00:01:00.

Đổi `fn: mean` thành `fn: max` thì kết quả **50°C**; thành `fn: min` thì **20°C**. Để đếm bốn point, dùng `fn: count`:

```flux
from(bucket: "sampling_lab")
  |> range(start: 2024-01-01T00:00:00Z, stop: 2024-01-01T00:01:00Z)
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
```

Kết quả **4 point** là số mẫu trong cửa sổ, **không phải** độ dài cửa sổ hay số giây có dữ liệu.

### Bước 5 — Tìm khoảng lấy mẫu bị kéo dài

`elapsed()` dùng chênh lệch `_time` giữa các hàng kế tiếp (trong cùng bảng) và bỏ hàng đầu không có điểm đứng trước:

```flux
from(bucket: "sampling_lab")
  |> range(start: 2024-01-01T00:00:00Z, stop: 2024-01-01T00:01:00Z)
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> group(columns: ["site", "device_id"])
  |> sort(columns: ["_time"])
  |> elapsed(unit: 1s)
  |> keep(columns: ["_time", "site", "device_id", "elapsed"])
```

**Kết quả mong đợi:** các khoảng `10s, 10s, 30s`. Điểm sau cùng có `elapsed=30` là dấu hiệu một khoảng dài bất thường nếu lịch mong đợi là 10 giây. Nhưng **một khoảng 30 giây tự nó không chứng minh đã mất đúng hai điểm**: sensor có thể thay đổi lịch, pause, backpressure hoặc không phát dữ liệu trong khoảng này.

### Bước 6 — So sánh với yêu cầu an toàn

Giả sử ngưỡng cảnh báo nhiệt độ **45°C**. Trong dữ liệu này:

- `mean = 35°C` → nếu chỉ nhìn trung bình 1 phút, sẽ **không vượt ngưỡng**.
- `max = 50°C` → phát hiện **có ít nhất một mẫu vượt ngưỡng**.
- Trung bình theo thời gian ước lượng **40°C** theo giả định giữ giá trị; cũng thấp hơn ngưỡng 45°C.

Do đó, nếu yêu cầu là **phát hiện mọi lần vượt 45°C**, truy vấn `max` theo cửa sổ và cách lấy mẫu đủ nhanh quan trọng hơn phép `mean`. Thậm chí `max` từ dữ liệu đã ghi vẫn có thể **lỡ spike** xảy ra giữa các lần đo.

## 7. Tính rate từ counter — không nhầm đơn vị và khoảng đo

Giả sử ứng dụng báo `requests_total` là **counter tăng dần** trong measurement `http_service`. Các điểm mẫu:

| Thời điểm | Counter | Diễn giải |
|---|---:|---|
| 12:00:00 | 1.000 | 1.000 request tích lũy |
| 12:00:10 | 1.050 | +50 request trong 10 giây |
| 12:00:30 | 1.150 | +100 request trong 20 giây |

Hai khoảng đều có **tốc độ 5 request/s**, dù độ tăng tuyệt đối lần lượt là 50 và 100. Nếu chỉ vẽ `requests_total`, ta thấy đường đi lên nhưng không biết trực tiếp throughput.

Truy vấn **Flux trên InfluxDB 2.x**:

```flux
from(bucket: "metrics_raw")
  |> range(start: -2h)
  |> filter(fn: (r) =>
    r._measurement == "http_service" and r._field == "requests_total"
  )
  |> derivative(unit: 1s, nonNegative: true)
  |> yield(name: "requests_per_second")
```

`derivative(unit: 1s)` tính thay đổi giá trị chia theo khoảng thời gian, trả kết quả **request/s** trong ví dụ. `nonNegative: true` tránh phát ra tốc độ âm khi counter giảm, nhưng **không tự sửa mọi trường hợp reset**. Khi counter restart từ 1.150 về 0, cần kiểm tra reset/wraparound, cũng như ý nghĩa bỏ mẫu và hiệu ứng dài khoảng.

**Ví dụ năng lượng:** Nếu `energy_kwh_total` là counter kWh tích lũy, dùng `derivative(unit: 1h, nonNegative: true)` sẽ trả đơn vị `kWh/h = kW`. Chọn `unit: 1s` thay vì `1h` thì giá trị có đơn vị **kWh/s**, không thể đặt tên cột là kW mà không nhân hệ số thích hợp. Đơn vị trong hàm derivative thay đổi **ý nghĩa vật lý của số**.

Một lỗi khác là dùng `aggregateWindow(every: 5m, fn: sum)` trực tiếp trên counter tích lũy: cộng các bản ghi 1.000, 1.050, 1.150 không cho tổng request phát sinh. Phải **tính tăng lượng** trước rồi mới tổng hợp đúng cửa sổ, xử lý reset và thiếu mẫu.

## 8. Cửa sổ thời gian cũng tạo ra ý nghĩa riêng

### 8.1 Chọn width, boundary và timestamp đại diện

Hai truy vấn cùng dữ liệu:

```flux
// Xu hướng trung bình 5 phút cho dashboard
from(bucket: "metrics_raw")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

```flux
// Đỉnh trong mỗi cửa sổ 5 phút cho điều tra vượt ngưỡng
from(bucket: "metrics_raw")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
```

Cả hai cùng bước `5m` nhưng trả lời **hai câu hỏi khác nhau**. Nếu chỉ giữ mean, sau này không thể khôi phục max đã mất; nếu chỉ giữ max, không suy ra mean. Việc thiết kế bucket downsampled nên giữ đủ **count, sum/mean, min, max** hoặc các thống kê phù hợp với các câu hỏi thật sự cần trả lời. Percentile sau khi chỉ lưu mean cũng không thể khôi phục chính xác.

Cần chú ý:

- `aggregateWindow(every: 5m)` nhóm theo **cửa sổ thời gian**, không mặc định là tổng hợp mọi thiết bị. Các tag/`group keys` có thể làm kết quả thành nhiều series riêng.
- `_time` của point tổng hợp thường biểu diễn **cuối cửa sổ**, cần gắn nhãn trục và giải thích đúng trong dashboard.
- Cửa sổ `5m` với `max` cho thấy **đỉnh trong số các mẫu đã nhận**, không cho biết đỉnh liên tục giữa mẫu.
- `createEmpty: false` bỏ cửa sổ trống khỏi kết quả; **khoảng không có dữ liệu** không tự thành `0`.
- Cần thống nhất timezone, bước và đường biên cửa sổ, nhất là lịch “mỗi ngày” ở múi giờ có daylight saving time. Một “ngày theo lịch” có thể không đúng 24 giờ vật lý.

### 8.2 Cửa sổ lăn khác cửa sổ rời

Giả sử tính trung bình 5 phút mỗi 1 phút:

- **Cửa sổ rời** (tumbling): [00:00,00:05), [00:05,00:10), ...; các phần không chồng lên nhau.
- **Cửa sổ lăn** (sliding): [00:00,00:05), [00:01,00:06), ...; nhiều cửa sổ dùng chung mẫu.

Phải chỉ rõ công cụ và cách tạo cửa sổ khi triển khai; `aggregateWindow(every: 5m)` đơn giản thông thường tạo các cửa sổ rời. Nếu cửa sổ báo cáo chồng lắp, không được cộng các tổng mà không tính đến **mẫu bị đếm nhiều lần**.

### 8.3 Khoảng trống: “không có dữ liệu” khác “giá trị bằng 0”

Một máy chủ không báo CPU trong 10 phút **không** chứng minh CPU bằng 0%. Một sensor không gửi nhiệt độ cũng **không** chứng minh nhiệt độ 0°C. Nội suy, điền 0 hoặc kéo dài điểm trước có thể hữu ích cho một báo cáo cụ thể, nhưng mỗi cách dựa trên **giả định** và có thể che lỗi nguồn.

Trên một dashboard quan trọng nên thể hiện riêng:

- **Giá trị đo** (gauge/rate/counter).
- **Tình trạng nguồn** (tuổi điểm mới nhất, khoảng trống, tỷ lệ điểm nhận/điểm kỳ vọng).
- **Độ trễ** (thời gian đo → thu thập → ghi nếu có mốc để đo).

Một đường đồ thị phẳng sau khi `fill(usePrevious: true)` không chứng minh hệ thống ổn định: có thể chỉ là **giá trị cũ được lặp lại khi sensor offline**.

## 9. Quan hệ giữa timestamp, chu kỳ và retention

### 9.1 Timestamp của point khác thời điểm gửi batch

Lấy mẫu 10 giây nhưng Telegraf flush 30 giây:

```text
Sample event time:    10:00:00  10:00:10  10:00:20
Agent write/flush:                             khoảng 10:00:30
Query by _time:       10:00:00  10:00:10  10:00:20
```

Nếu Telegraf giữ timestamp gốc của metric, InfluxDB lưu ba point theo **thời gian đo**. Nếu không gửi timestamp, **InfluxDB 2.x** dùng thời gian máy chủ khi tiếp nhận cho mỗi line thiếu timestamp; các point có thể bị gán mốc đến gần nhau và mất ý nghĩa nhịp đo gốc. **Cấu hình output không tự chứng minh nguồn timestamp**: phải kiểm tra plugin input/parser và sample line protocol thực tế.

### 9.2 Retention theo thời gian dữ liệu, không theo thời gian màn hình

Bucket retention 7 ngày không có nghĩa “giữ lại 7 ngày kể từ lúc người dùng mở dashboard”. Với OSS 2.x, retention dựa vào **timestamp của dữ liệu và shard group**, dữ liệu quá hạn đủ điều kiện bị dọn theo chu kỳ; write có timestamp quá cũ có thể bị từ chối. Đẩy bù dữ liệu offline 10 ngày vào bucket 7 ngày sẽ gặp vấn đề dù request gửi **bây giờ**.

Nếu hệ thống cần giữ 90 ngày xu hướng nhưng chỉ giữ chi tiết 7 ngày, cách phổ biến là tách:

- Bucket **raw**: mẫu 10 giây, retention 7 ngày.
- Bucket **rollup**: mean, max, count hoặc các thống kê thiết yếu theo cửa sổ 5 phút, retention 90 ngày.

Một số loại báo cáo cần phát hiện **late arrivals** và chạy lại cửa sổ đã tổng hợp. Task Flux đã chạy **không tự suy ra** dữ liệu gửi bù sau đó; cần kế hoạch lookback/recompute và kiểm soát ghi trùng.

## 10. Chọn cấu hình tối ưu cho nhu cầu thực tế

Quy trình ra quyết định:

1. **Đặt câu hỏi cần trả lời:** “Nhiệt độ có từng vượt 45°C trong 5 giây?” khác với “Nhiệt độ trung bình theo giờ là bao nhiêu?”.
2. **Xác định kiểu metric và đơn vị chuẩn:** gauge/counter/event/rate, ý nghĩa count, độ phân giải/độ chính xác sensor.
3. **Ước lượng thời gian biến đổi quan trọng:** spike 2 giây cần cách ghi nhận nhanh hoặc summary max/event; xu hướng 1 ngày có thể lấy mẫu thưa hơn.
4. **Chọn nhịp đo và nhịp thu:** xác định liệu collector nhìn thấy mọi mẫu hay chỉ đọc trạng thái mới nhất, phân biệt `interval` với `flush_interval`.
5. **Chọn cách tính:** mean, max, count, derivative, time-weighted estimator hoặc phân vị; ghi rõ cửa sổ, các tag grouping và đơn vị đầu ra.
6. **Thử với lỗi thực:** mất mạng, ghi bù, counter reset, clock skew, timestamp precision sai, dữ liệu thiếu và cửa sổ không đủ mẫu.
7. **Đánh giá dung lượng và lưu giữ:** point/day, số field, cardinality, retention, downsampled data; kiểm tra tác động đến SLA truy vấn và cảnh báo.

### 10.1 Một ví dụ thiết kế cho ba mục đích

| Mục tiêu | Dữ liệu cần lưu | Chu kỳ/khả năng quan sát | Thống kê hữu ích |
|---|---|---|---|
| Cảnh báo nhiệt độ vượt 45°C trong thời gian ngắn | Nhiệt độ raw đủ nhanh **và/hoặc** peak/event từ thiết bị | Phải tương thích thời lượng đỉnh cần bắt | `max`, event vượt ngưỡng, thời gian mất tín hiệu |
| Báo cáo nhiệt độ phòng mỗi giờ | Nhiệt độ chuẩn °C, timestamp đo | Có thể lấy mẫu vừa phải nếu môi trường đổi chậm | mean **định nghĩa rõ**, min/max và số mẫu |
| Giám sát throughput API | `requests_total` tăng dần, timestamp chuẩn | Cần đủ mẫu để phát hiện thay đổi tốc độ | derivative request/s, tổng tăng trong cửa sổ, lỗi reset |

### 10.2 Kiểm tra chất lượng chuỗi thời gian trước khi tin dashboard

Tạo chỉ số vận hành về **tính đầy đủ**:

\[
\text{coverage (tương đối)} \approx \frac{N_{\mathrm{nhận}}}{N_{\mathrm{kỳ\ vọng}}}
\quad\text{với lịch đều, trong một khoảng quan sát xác định}.
\]

Ví dụ dự kiến 60 mẫu/10 phút khi chu kỳ 10 giây, nhưng chỉ nhận 45 mẫu → coverage theo số lượng **75%**. Tuy nhiên, 75% **không cho biết vị trí khoảng trống**: có thể mất liên tục 150 giây, nguy hiểm hơn mất 15 mẫu rải rác. Vì vậy cần thêm **max gap**, **age of last sample**, phân bố lag và chỉ số retry.

Nếu sampling thay đổi động, không thể lấy `N_kỳ vọng = thời lượng / interval` mà không xét lịch thực. Nếu hai thiết bị phát cadence khác nhau, phải đo coverage **theo thiết bị/series**, không gộp tất cả thành một tỷ lệ che lấp.

## 11. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Vì sao xảy ra | Cách xử lý |
|---|---|---|
| 25 và 77 bị tính trung bình thành 51 | Trộn °C và °F trong cùng field | Chuẩn hóa đơn vị trước ingest/tổng hợp |
| CPU max thấp dù máy bị đơ trong vài giây | Lấy mẫu thưa, khoảng spike nằm giữa hai lần lấy | Tăng cadence, đo peak/event hoặc thêm nguồn telemetry thích hợp |
| `aggregateWindow(mean)` trả 35°C nhưng báo cáo theo thời gian cần 40°C | Khoảng giữa các mẫu khác nhau, mean mặc định không tính trọng số thời gian | Định nghĩa interpolation/time-weighted mean và tính trọng số |
| Rate throughput tăng/giảm kỳ lạ | Counter reset, timestamp lệch, `unit` derivative sai | Xem raw counter và timestamp, xử lý reset, ghi rõ request/s hay request/min |
| `count` báo 6 “sự kiện” dù chỉ có 2 lần mở cửa | Count trên sáu mẫu polling, không phải event | Dùng event mỗi lần mở hoặc delta của counter tích lũy |
| Biểu đồ 1 phút trơn nhưng bỏ lỡ cảnh báo | Mean làm mờ đỉnh, sampling thưa | Giữ max/raw/event, chọn nhịp theo SLA |
| Điểm tổng hợp xuất hiện lúc 00:01 dù không có mẫu lúc đó | Timestamp kết quả nằm ở cuối cửa sổ (Flux mặc định) | Gắn nhãn “cửa sổ kết thúc lúc ...”; xem `timeSrc` |
| Dữ liệu thô “mất” sau khi gửi bù | Timestamp ngoài retention hoặc gửi sai precision | Kiểm tra bucket retention, timestamp, đơn vị epoch và phản hồi API |
| Biểu đồ trông liên tục khi nguồn offline | Đã điền giá trị cũ hoặc điền 0 cho cửa sổ trống | Hiển thị missingness/coverage riêng, cẩn trọng khi fill |
| Dung lượng tăng x10 không dự tính | Đổi interval 10s thành 1s trên mọi thiết bị | Tính point/day, field count, cardinality, downsampling trước khi mở rộng |

## 12. Tự luyện tập

**Bài 1 — Đơn vị và conversion.** Hai thiết bị báo cùng hiện tượng: A = 30°C, B = 86°F. Có được lấy trung bình thẳng hai số 30 và 86 không? Hãy chuẩn hóa về °C rồi tính trung bình. **Đáp án:** 86°F = 30°C, nên trung bình đúng là **30°C**, không phải 58°C.

**Bài 2 — Dung lượng theo nhịp.** Một hệ thống có 120 cảm biến, mỗi sensor ghi một point có hai field mỗi 15 giây, liên tục 24 giờ. Hãy tính point/day và field values/day (bỏ qua mất mẫu). **Đáp án:** `120 × 86400/15 = 691200 point/ngày` và `1.382.400 giá trị field/ngày`.

**Bài 3 — Mean và time-weighted mean.** Dùng bốn mẫu 20, 20, 50, 50°C ở `00s, 10s, 20s, 50s`, với quy ước giữ giá trị đến mẫu kế và cửa sổ kết thúc ở 60s. Tại sao trung bình số học bằng **35°C** còn trung bình theo thời gian bằng **40°C**? Có thể khẳng định 40°C là nhiệt độ trung bình *thực tế* khi không biết quá trình giữa các mẫu không? **Đáp án:** không thể, vì 40°C phụ thuộc mô hình giữ mẫu.

**Bài 4 — Counter và tốc độ.** Counter request tăng từ 2.000 lên 2.400 trong **40 giây**. Rate trung bình là bao nhiêu? **Đáp án:** `(2400−2000)/40 = 10 request/s`, giả sử không reset hay mất dữ liệu quan trọng.

**Bài 5 — Thiết kế cảnh báo.** Sensor chỉ đo mỗi 60 giây, nhưng sự cố nguy hiểm có thể kéo dài 5 giây. Có thể bảo đảm phát hiện mọi sự cố bằng `max` sau khi ingest không? Hãy đề xuất ít nhất hai cải tiến. **Gợi ý:** tăng cadence đủ thích hợp; sensor phát event khi vượt ngưỡng; ghi cực đại trong mỗi khoảng 60 giây; giám sát trạng thái/mất tín hiệu.

**Bài 6 — Telegraf.** Khi `interval=10s`, `flush_interval=30s`, nếu điểm vẫn giữ timestamp thời gian đo, một batch thường gồm khoảng bao nhiêu lần lấy mẫu? Thay đổi flush sang 60s có nhất thiết mất một nửa dữ liệu không? **Gợi ý:** khoảng ba chu kỳ/30 giây trong điều kiện lý tưởng; đổi flush chỉ đổi cách gom/gửi nếu buffer và output hoạt động tốt, không tự làm mất mẫu.

## 13. Kết luận

Đối với InfluxDB, **đơn vị** quyết định giá trị số có nghĩa gì, **chu kỳ lấy mẫu** quyết định thông tin nào được quan sát, còn **phép tổng hợp** quyết định câu hỏi mà kết quả trả lời. Một đồ thị đúng cú pháp chỉ có ý nghĩa khi biết mẫu là gauge, counter hay event; timestamp gắn với thời điểm nào; mức độ đầy đủ; và mean/max/rate tính trên cửa sổ nào.

Hãy giữ tên field mang đơn vị rõ ràng, đo với nhịp tương thích hiện tượng quan tâm, tách chu kỳ thu thập khỏi chu kỳ flush và kiểm tra missingness trước khi kết luận từ dashboard hoặc cảnh báo. Với hệ thống vận hành, nên quản trị **raw + rollup + kiểm tra chất lượng dữ liệu** như ba phần bổ sung cho nhau.

### Tài liệu chính thức để tra cứu theo phiên bản

- [InfluxDB OSS 2.x — line protocol, data types và timestamp precision](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — ghi dữ liệu với CLI/API](https://docs.influxdata.com/influxdb/v2/get-started/write/).
- [InfluxDB Flux — `aggregateWindow()`](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/), [`derivative()`](https://docs.influxdata.com/flux/v0/stdlib/universe/derivative/) và [`elapsed()`](https://docs.influxdata.com/flux/v0/stdlib/universe/elapsed/).
- [Telegraf — cấu hình agent: interval, flush_interval và metric buffer](https://docs.influxdata.com/telegraf/v1/configuration/).
- [InfluxDB OSS 2.x — bucket retention](https://docs.influxdata.com/influxdb/v2/admin/buckets/).
- [Flux: maintenance mode, giới hạn khi chuyển thế hệ InfluxDB](https://docs.influxdata.com/flux/v0/future-of-flux/).
