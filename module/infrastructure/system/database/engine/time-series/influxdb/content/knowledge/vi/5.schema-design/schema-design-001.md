# Xuất phát từ câu hỏi truy vấn, độ phân giải và thời hạn lưu dữ liệu

> **Chương:** Thiết kế schema. **Bối cảnh:** cơ sở dữ liệu chuỗi thời gian InfluxDB cho metrics hệ thống, dữ liệu cảm biến và sự kiện. Bài thực hành dùng **InfluxDB OSS 2.x**, CLI `influx`, **line protocol** và **Flux**; các khái niệm thiết kế có thể áp dụng rộng hơn nhưng cần đối chiếu theo phiên bản. **Câu hỏi trung tâm:** Trước khi chọn measurement, tags, fields hay bucket, chúng ta muốn *trả lời câu hỏi gì, với độ chi tiết nào, trong bao lâu*?

Một biểu đồ nhiệt độ trong 15 phút và một báo cáo mức nhiệt cao nhất của từng kho trong sáu tháng đều có thể được xây dựng từ cùng một luồng dữ liệu. Tuy nhiên, nếu chỉ lưu trung bình theo giờ, sẽ không thể khôi phục đỉnh 10 giây; nếu lưu mọi mẫu 10 giây mãi mãi, chi phí và vận hành có thể tăng mà không tạo thêm giá trị cho báo cáo. Một schema hữu ích phải thỏa mãn đồng thời **hình dạng truy vấn**, **độ phân giải thời gian**, **khả năng quan sát sự cố** và **thời hạn lưu dữ liệu**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuyển một yêu cầu nghiệp vụ như “cảnh báo nhiệt độ quá cao” hoặc “báo cáo theo khu vực 90 ngày” thành **truy vấn dự kiến**, nhóm dữ liệu và chỉ tiêu kiểm chứng.
2. Chọn **measurement, tag, field, timestamp** theo các bộ lọc, phép nhóm và phép thống kê thực sự cần dùng.
3. Phân biệt **chu kỳ đo**, **chu kỳ thu thập/gửi**, **độ phân giải dữ liệu được lưu** và **khoảng tổng hợp/hiển thị**.
4. Thiết kế bucket **raw** và **downsampled** với retention riêng, hiểu giới hạn của việc chỉ lưu mean hay chỉ lưu max.
5. Ước lượng khối lượng point, field values và series cardinality; biết yếu tố nào gây chậm truy vấn và tăng tài nguyên trên engine InfluxDB 2.x.
6. Viết và kiểm tra được các truy vấn Flux 2.x để lọc theo tag, nhóm theo thiết bị, tính mean/max và phát hiện điểm vượt ngưỡng.
7. Phác thảo kế hoạch triển khai, kiểm tra dữ liệu đến muộn, độ đúng timestamp, quyền token và những thay đổi cần xem xét khi dùng InfluxDB 3.x.

## 2. Bắt đầu bằng câu hỏi cần trả lời

Đừng khởi đầu bằng việc tạo hàng loạt measurement theo tên thiết bị. Hãy phỏng vấn người dùng về truy vấn họ thực sự dùng.

**Tình huống xuyên suốt:** Một hệ thống theo dõi **120 cảm biến môi trường** tại các khu vực vận hành. Mỗi thiết bị đo `temperature_c` (°C), `humidity_pct` (%), `battery_pct` (%). Dữ liệu được chuyển qua Telegraf vào InfluxDB 2.x.

| Người dùng / nhu cầu | Câu hỏi có thể kiểm tra được | Dải thời gian | Độ chi tiết cần có | Điều kiện lọc, nhóm | Kết quả cần lưu |
|---|---|---|---|---|---|
| Nhân viên vận hành | “Thiết bị `s-01` hiện có nhiệt độ bao nhiêu?” | 15 phút gần nhất | Mẫu mới nhất; biết **tuổi mẫu** | `device_id` | **Last value**, thời điểm đo |
| Cảnh báo | “Có điểm đo nhiệt độ nào vượt 35°C?” | Gần thời gian thực | Đủ để bắt biến động ngắn | `site`, `device_id` | **Max / sự kiện vượt ngưỡng**, trạng thái nguồn |
| Dashboard kho | “Nhiệt độ trung bình và cực đại mỗi 5 phút của các thiết bị ở HCM?” | 24 giờ | Các cửa sổ 5 phút | `site`, `device_id` | **Mean, max**, số mẫu nếu cần |
| Quản lý | “Các khu vực có xu hướng nhiệt độ thế nào trong 90 ngày?” | 90 ngày | 5 phút hoặc 1 giờ tùy báo cáo | `site`, `zone` | Dữ liệu tổng hợp còn đủ ý nghĩa |
| Điều tra sự cố | “Trước khi alarm lúc 11:02, thiết bị thay đổi ra sao?” | 14 ngày | Mẫu gốc 10 giây | `device_id`, `_time` | **Raw**, không chỉ mean |
| Quản trị nền tảng | “Những thiết bị nào bị mất mẫu?” | Giờ/ngày | Theo từng thiết bị | `device_id` | **Count**, khoảng trống, sample age |

Đây là ví dụ thiết kế **có giả định rõ**. Nếu yêu cầu thực tế cần giữ bằng chứng thô 1 năm hoặc phát hiện spike dưới 1 giây, kiến trúc phải thay đổi tương ứng.

### 2.1 Đặc tả một truy vấn trước khi viết schema

Có thể ghi yêu cầu dưới dạng:

```text
Mã truy vấn: Q-ALERT-TEMP
Mục đích: phát hiện mẫu đo nhiệt độ vượt 35 °C
Nguồn: env_sensor
Khoảng tra cứu: 5 phút gần nhất
Độ trễ tối đa chấp nhận được: do vận hành quy định
Bộ lọc: site, device_id (tùy chọn)
Thống kê: kiểm tra từng mẫu và max của mẫu đã ghi
Khóa nhóm: device_id
Đơn vị kết quả: °C
Trường hợp dữ liệu thiếu: trạng thái "không đủ dữ liệu", không mặc định 0
Điều kiện lưu giữ: raw 14 ngày để điều tra
```

Một yêu cầu như “phải phát hiện mọi lần vượt 35°C kéo dài tối thiểu 2 giây” **không được bảo đảm** bởi lấy mẫu mỗi 10 giây, ngay cả khi dùng `max()` khi truy vấn. Khi đó cần xem lại khả năng lấy mẫu, thu cực đại trên thiết bị, hoặc phát riêng sự kiện vượt ngưỡng.

### 2.2 Câu hỏi giúp tránh thiết kế lại sau này

- Truy vấn **lọc theo gì** (site, device, loại thiết bị, trạng thái)? Trường nào cần là tag?
- Truy vấn **tính gì** (last, mean, max, count, rate, percentile)? Cần giữ giá trị gốc hay thống kê trung gian?
- Truy vấn **trải bao lâu** (15 phút, 14 ngày, 90 ngày) và có cần truy cứu dữ liệu gốc lâu dài không?
- Cần **phân biệt từng nguồn** hay chỉ tính tổng theo khu vực? Nhóm theo site có làm mất chi tiết của từng device?
- Khi có **khoảng trống, dữ liệu đến muộn, thiết bị lệch đồng hồ**, dashboard và cảnh báo phải xử lý thế nào?
- Truy vấn chạy **bao nhiêu lần**, đồng thời bởi bao nhiêu người, có ràng buộc p95 latency hay chi phí không?
- Ai được đọc/ghi: thiết bị, Telegraf, dashboard, tác vụ tổng hợp? **Quyền truy cập** gắn với tài nguyên nào?

## 3. Từ truy vấn đến measurement, tags, fields và timestamp

### 3.1 Schema đề xuất cho InfluxDB OSS 2.x

Chọn một measurement ổn định `env_sensor` cho cùng nhóm hiện tượng. Mỗi point biểu diễn một lần lấy mẫu của **một thiết bị**, có thể chứa ba field cùng timestamp:

```text
env_sensor,site=hcm,zone=cold_a,device_id=s-01 temperature_c=30.0,humidity_pct=65.5,battery_pct=94.0 1704067200
```

Dòng trên chỉ minh họa dữ liệu lịch sử **2024-01-01T00:00:00Z** khi ghi với `precision=s`. Đây là **line protocol**: measurement và tags trước khoảng trắng thứ nhất; các fields sau đó; timestamp ở cuối.

| Thành phần | Giá trị ví dụ | Lý do |
|---|---|---|
| **Measurement** | `env_sensor` | Tên ổn định cho quan sát môi trường, dễ lọc `_measurement` |
| **Tag** | `site=hcm` | Nhiều truy vấn lọc/nhóm theo địa điểm; tập giá trị nhỏ |
| **Tag** | `zone=cold_a` | Phân tích theo khu vực; giá trị được quản lý theo danh mục |
| **Tag** | `device_id=s-01` | Tách chuỗi theo thiết bị, định danh nguồn phục vụ alarm và điều tra |
| **Field (float)** | `temperature_c=30.0` | Giá trị đo bằng °C, cần tính trung bình và ngưỡng |
| **Field (float)** | `humidity_pct=65.5` | Giá trị đo bằng %, không dùng làm tag |
| **Field (float)** | `battery_pct=94.0` | Giá trị đo thay đổi theo thời gian |
| **Timestamp** | `1704067200` với `precision=s` | *Event time* UTC do cảm biến/cổng thu cung cấp và kiểm chứng |

**Lý do query-first:** `site` và `device_id` xuất hiện trong `filter()` và `group()` thường xuyên, nên là ứng viên tag; `temperature_c` liên tục thay đổi và phải so sánh, tổng hợp, nên là field. Trong engine TSM của InfluxDB OSS 2.x, measurement/tags được lập chỉ mục còn field values không. Không chuyển mọi thuộc tính thành tag chỉ vì lọc theo tag nhanh hơn.

### 3.2 Chọn tag dựa trên cardinality và vai trò

| Ứng viên | Chọn | Nhận xét |
|---|---|---|
| `site`: vài địa điểm cố định | Tag | Thường lọc/nhóm, ít giá trị |
| `zone`: nhóm vùng trong site | Tag | Dễ query theo vùng |
| `device_id`: 120 thiết bị đã quản lý | Tag | Nhu cầu lấy chuỗi từng thiết bị rõ ràng; kiểm tra khả năng tăng lên hàng triệu thiết bị |
| `firmware_version` | Tùy truy vấn | Nếu thay đổi thường xuyên, cần xác định muốn gắn với từng mẫu hay tra inventory riêng |
| `temperature_c` | Field | Số thực, cần phép so sánh và thống kê |
| `request_id` / `trace_id` duy nhất từng event | Thường không là tag | Số giá trị tăng liên tục gây cardinality cao ở 2.x; cân nhắc lưu field hoặc hệ trace/log |
| `timestamp` dạng chuỗi | Không là tag | Timestamp có cột chuyên biệt; nhét timestamp vào tag tạo series mới theo mỗi mẫu |
| `error_message` với chuỗi gần như độc nhất | Thường field / log store | Tag theo toàn bộ message không phù hợp chỉ mục series |

**Series cardinality** của InfluxDB 2.x phụ thuộc vào số tổ hợp series thực sự xuất hiện, trong đó có measurement, tag set và field key theo định nghĩa tài liệu 2.x; không nên ước lượng bằng cách nhân bừa số lượng mọi tag value nếu chúng phụ thuộc nhau. Ví dụ mỗi `device_id` thuộc đúng một site: 120 thiết bị và 4 site **không tự động tạo 480 kết hợp thiết bị-site**. Có ba field key trên mỗi device có thể tạo thêm các chuỗi logic theo định nghĩa của engine/tài liệu. Hãy **đo cardinality thực tế** sau khi ingest mẫu.

Tránh tạo measurement `env_sensor_s01`, `env_sensor_s02`, ... hoặc field key `temperature_s01`, `temperature_s02`. Nên đưa các định danh này vào **giá trị tag** `device_id` để truy vấn không phải dựng regex từ tên measurement/key. Không đặt cùng tên cho tag và field.

### 3.3 Các trường hợp cần schema khác

- **CPU / memory metrics:** measurement `cpu` hay `mem`, tags như `host`, `region`, fields như `usage_user`, `used_percent`, timestamp theo thời điểm đo. Metrics dạng counter như `requests_total` cần tính **rate/increase**, không lấy mean counter như thông lượng.
- **Sự kiện cửa mở:** nếu mỗi point tương ứng **một lần mở cửa**, cần schema giúp `count()` sự kiện theo site/device. Nếu chỉ poll trạng thái cửa `open=true` mỗi 10 giây, `count()` trả số lần poll, **không phải số lần mở cửa**.
- **HTTP request có ID duy nhất:** lưu metrics đếm/histogram theo route/status hoặc hệ log/trace để tra từng request; tránh thổi phồng series cardinality bằng `request_id` là tag trong InfluxDB 2.x.
- **Thiết bị ở nhiều vị trí theo thời gian:** quy định site/zone là **ngữ cảnh tại lúc đo** hay thông tin hiện hành từ inventory; cần giữ lịch sử thay đổi để truy vấn “lúc đó thiết bị ở đâu?” có ý nghĩa.

### 3.4 Timestamp không thể tách khỏi câu hỏi truy vấn

Trong dữ liệu cảm biến, thông thường chọn **thời gian sự kiện** làm timestamp chính của point. Với Telegraf, thời gian lấy mẫu/thu thập và thời gian flush có thể khác nhau. Nếu dòng line protocol **bỏ timestamp**, InfluxDB 2.x gán thời gian máy chủ khi tiếp nhận, làm sự kiện đến muộn xuất hiện ở mốc mới.

- Chuẩn hóa epoch UTC, ghi rõ precision (`s`, `ms`, `us`, `ns`).
- API `POST /api/v2/write` của InfluxDB 2.x mặc định nhận timestamp số ở **nanoseconds** nếu không khai báo precision; gửi epoch giây cần `precision=s`.
- Chọn độ phân giải timestamp đủ phân biệt hai mẫu trong cùng series. Hai điểm cùng **measurement + tag set + timestamp** có thể bị hợp nhất field; nếu trùng field key thì giá trị mới ghi đè giá trị trước.
- Múi giờ hiển thị của dashboard không làm thay đổi timestamp UTC; kiểm tra clock skew, event time và thu thập trước khi kết luận “dữ liệu đến trễ”.

## 4. Độ phân giải: muốn nhìn thấy gì và đang lưu gì?

Có bốn khái niệm khác nhau:

| Khái niệm | Ví dụ | Tác động |
|---|---|---|
| **Chu kỳ cảm biến đo** | Đo nhiệt độ mỗi **10 giây** | Xác định những biến động có cơ hội được quan sát |
| **Chu kỳ thu thập của agent** | Telegraf poll mỗi **10 giây** | Chỉ giữ được mỗi lần poll nếu không buffer toàn bộ mẫu |
| **Chu kỳ gửi/flush** | Telegraf gửi batch mỗi **30 giây** | Điều khiển cách vận chuyển, không mặc nhiên làm mẫu 10 giây thành 30 giây |
| **Độ phân giải lưu/hiển thị** | Raw 10 giây; rollup mean/max **5 phút** | Quyết định chi tiết được giữ và trả về |

`W = 5m` khi truy vấn `aggregateWindow()` là **độ rộng cửa sổ thống kê**, không phải chứng cứ rằng thiết bị lấy mẫu 5 phút một lần. Một điểm rollup có `_time` ở **cuối cửa sổ**, đó thường là timestamp đại diện cho thống kê, không phải phép đo mới lúc cuối cửa sổ.

### 4.1 Chọn nhịp theo hiện tượng và SLA phát hiện

Giả sử sensor mỗi 10 giây nhưng sự cố quá nhiệt chỉ tồn tại **2 giây**. Dù gọi `max()` trên bucket raw, nếu không có mẫu nào trong 2 giây đó, kết quả vẫn không nhìn thấy sự cố.

Cách giải quyết có thể là tăng tần số đo, ghi riêng **max của khoảng quan sát** ở thiết bị, hoặc phát event vượt ngưỡng tại nguồn. Những lựa chọn này không thể thay thế bằng việc vẽ dashboard nhiều pixel hơn.

Mặt khác, dữ liệu môi trường biến đổi chậm có thể chỉ cần 10–60 giây để báo cáo xu hướng; tối ưu nhịp phải bám **tốc độ biến động quan tâm**, khả năng sensor, độ trễ cảnh báo và chi phí vận hành.

### 4.2 Mean, max, count và tính đầy đủ kể câu chuyện khác nhau

Trong một cửa sổ 5 phút, giả sử cảm biến ghi các giá trị `20°C, 20°C, 50°C, 50°C`:

- **Mean theo số mẫu** = 35°C.
- **Max** = 50°C, cho biết từng có mẫu vượt 45°C.
- **Count** = 4 mẫu, giúp đánh giá tính đầy đủ nếu lịch dự kiến có 30 mẫu/5 phút ở nhịp 10 giây.
- **Mean theo thời gian** không suy ra trực tiếp từ mean theo số mẫu nếu khoảng cách giữa các mẫu không đều; cần định nghĩa cách nội suy/giữ giá trị giữa mẫu.

Nếu chỉ giữ `mean=35`, sau khi xóa raw bạn không thể khôi phục `max=50`. Nếu chỉ giữ `max=50`, không thể tái tạo chính xác mean. Nếu cần **tổng hợp lại mean của nhiều cửa sổ có số mẫu khác nhau**, nên giữ **sum và count** (hoặc mean cùng count) để tính trung bình có trọng số mẫu:

\[
\overline{x}_{A\cup B}
=\frac{n_A\overline{x}_A+n_B\overline{x}_B}{n_A+n_B}.
\]

**Không nên** tính `mean(mean_5m)` trên các cửa sổ có số mẫu rất khác nhau rồi mặc nhiên gọi là “trung bình tất cả mẫu” nếu không cân nhắc `count`. Cũng không thể suy percentile p95 từ mỗi `mean_5m`; cần lưu thông tin phân phối/histogram hoặc raw phù hợp.

### 4.3 Missingness không được biến thành 0

Nếu kỳ vọng 30 mẫu mỗi 5 phút nhưng chỉ nhận 12 mẫu, kết quả mean vẫn có thể tính được từ 12 mẫu đó. Nó không mang nghĩa “trung bình 5 phút trên toàn bộ quá trình thực”.

Một tiêu chí tối thiểu có thể là:

\[
\text{coverage} = \frac{\text{số mẫu hợp lệ đã nhận}}{\text{số mẫu kỳ vọng trong cửa sổ}}.
\]

Với lịch cố định 10 giây, 5 phút dự kiến 30 điểm. Nếu có 12 điểm thì coverage theo số điểm = **40%**. Quy tắc cảnh báo có thể đánh dấu kết quả **thiếu tin cậy** nếu coverage thấp, và kiểm tra riêng khoảng trống lớn nhất. Tránh `fill(value: 0.0)` cho điểm đo mất tín hiệu nếu 0 là giá trị vật lý có thật.

### 4.4 Mức dữ liệu cần cho từng truy vấn

```mermaid
flowchart TD
    Q["Câu hỏi: cần xem gì, trong bao lâu?"]
    Q --> A["Alarm vài giây / điều tra chi tiết"]
    Q --> B["Dashboard 24 giờ"]
    Q --> C["Xu hướng 90 ngày"]
    A --> R["Raw 10 giây + sự kiện/peak tại nguồn nếu cần"]
    B --> W["Raw hoặc aggregateWindow 5 phút"]
    C --> D["Bucket rollup 5 phút hay 1 giờ"]
    R --> P["Retention raw theo nhu cầu điều tra"]
    W --> P
    D --> L["Retention rollup theo nhu cầu báo cáo"]
```

Một kiến trúc có thể vừa phục vụ dashboard, vừa hỗ trợ audit nếu **thiết kế nhiều lớp thời gian có mục tiêu cụ thể**. Chỉ tăng retention cho raw không thay thế công việc xác định thống kê dài hạn cần bảo toàn.

## 5. Thời hạn lưu dữ liệu: bucket theo vòng đời, không theo từng thiết bị

Trong **InfluxDB OSS 2.x**, bucket nằm trong **organization** và có **retention period** riêng. Retention được áp ở **cấp bucket**, không ở cấp measurement, tag hay từng field.

Đề xuất cho bối cảnh 120 thiết bị:

| Bucket (ví dụ) | Dữ liệu | Độ phân giải | Retention | Vì sao |
|---|---|---|---|---|
| `env_raw_14d` | Point cảm biến gốc | 10 giây | **14 ngày** | Điều tra alarm và truy vấn chi tiết ngắn hạn |
| `env_5m_180d` | Mean, max, count hoặc sum theo từng device/site | 5 phút | **180 ngày** | Dashboard và xu hướng 90 ngày có dự phòng lưu giữ |
| `ops_metrics_7d` | Telemetry của Telegraf/server/queue | 10–60 giây | **7 ngày** | Giám sát sức khỏe pipeline, kiểm tra thiếu dữ liệu |

Tên bucket và kỳ hạn trên chỉ là **lựa chọn thiết kế cho tình huống minh họa**. Nhu cầu pháp lý, audit, khả năng truy hồi và chi phí có thể buộc chọn giá trị khác.

### 5.1 Kiểm tra khoảng thời gian thực sự cần giữ

Khi người dùng nói “báo cáo 90 ngày”, hãy hỏi liệu có cần:

- **Mọi mẫu 10 giây** trong 90 ngày?
- **Thống kê 5 phút** trong 90 ngày?
- **Giá trị max của từng ngày** trong 2 năm?
- **Sự kiện alarm gốc** trong 1 năm với bằng chứng truy nguyên?

Mỗi câu trả lời dẫn đến mô hình lưu trữ khác nhau. Nếu chỉ giữ `mean_5m`, một báo cáo sau 90 ngày không thể kiểm chứng mọi điểm vượt ngưỡng 35°C.

### 5.2 Độ chính xác của retention

Một số quy tắc **đúng với OSS 2.x**:

- Thời gian retention hữu hạn tối thiểu là **1 giờ**.
- `--retention 0` nghĩa là **lưu vô hạn** trong 2.x; **không sao chép ý nghĩa này sang 3.x** mà không đối chiếu.
- Điểm có timestamp quá hạn so với retention có thể bị từ chối khi ghi hoặc được dọn theo cơ chế retention.
- Dữ liệu hết hạn **không bị xóa chính xác từng giây**: cơ chế dọn theo **shard group** và chu kỳ thực thi.
- Retention **không phải bản sao lưu**, không đảm bảo khôi phục khi hỏng ổ đĩa hoặc ghi sai.
- Dữ liệu backfill cần kế hoạch riêng: ghi lại lịch sử cũ vào bucket raw chỉ 14 ngày có thể không còn hợp lệ.

### 5.3 Các bucket theo quyền truy cập

Telegraf chỉ cần token có quyền **write** đúng bucket raw; dashboard chỉ cần **read** các bucket báo cáo; một tác vụ rollup phải có quyền **read** bucket nguồn và **write** bucket đích theo cơ chế task. Đừng dùng token quản trị cho toàn bộ collector nếu có thể cấp token quyền tối thiểu.

Bucket chỉ là một ranh giới logic/vòng đời dữ liệu; **không tạo bucket mới cho mỗi cảm biến** nếu tất cả có cùng retention/quyền/truy vấn. Quá nhiều bucket cũng tăng gánh nặng quản trị và khiến truy vấn xuyên nhóm trở nên phức tạp.

## 6. Ước lượng số lượng point trước khi chọn retention

Với 120 sensor, mỗi sensor ghi 1 point chứa **3 field** mỗi 10 giây:

\[
N_{\text{points/day}}
=120\times\frac{86\,400}{10}
=1\,036\,800.
\]

Nếu không mất mẫu:

- **Raw 1 ngày:** khoảng **1,04 triệu point**, chứa tối đa **3,11 triệu giá trị field**.
- **Raw 14 ngày:** khoảng **14,52 triệu point**.
- **Rollup 5 phút:** 288 cửa sổ/ngày × 120 sensor = **34.560 point/ngày** nếu mỗi sensor/cửa sổ ghi 1 point chứa thống kê cần thiết.
- **Rollup 180 ngày:** khoảng **6,22 triệu point**.

Số point danh nghĩa giảm theo tỷ lệ **30:1** khi chuyển từ 10 giây sang 5 phút, nếu luôn đủ mẫu và mỗi lần lấy mẫu/rollup ghi một point. **Đây không phải phép tính tỷ lệ byte trên đĩa**: kích thước thực chịu ảnh hưởng số field, tags, cardinality, compression, index, shard, dữ liệu thiếu và cách ghi các thống kê.

Một công thức dự kiến:

\[
N_{\mathrm{points}}\approx
N_{\mathrm{devices}}\times
\frac{86400}{\Delta t_{\mathrm{seconds}}}\times
D_{\mathrm{days}}.
\]

Nếu có số lượng thiết bị tăng dần, chu kỳ lấy mẫu động, các nguồn khác nhau hoặc message đến trễ, cần đo theo workload thực và dự phòng dung lượng.

### 6.1 Định lượng cardinality khác đếm point

Một sensor tạo 8.640 point/ngày không đồng nghĩa tạo 8.640 series mới mỗi ngày. Series cardinality phụ thuộc vào các tổ hợp khóa (measurement, tags, field key theo định nghĩa 2.x), trong khi **số point** phụ thuộc số timestamp được ghi.

Ví dụ:

- 120 device cố định, ba field đo ổn định và tags site/zone đi kèm → số series có thể kiểm soát.
- Thêm tag `sample_id` khác nhau trên từng point → số kết hợp tăng theo số mẫu, làm tag cardinality phình to.
- Thay một measurement mỗi ngày hoặc mỗi sensor → query phức tạp và khó quản lý.

Các phép đo cần theo dõi trên môi trường thật gồm cardinality, mức dùng bộ nhớ, độ trễ write/query, tốc độ ghi, dung lượng theo shard/bucket và số điểm bị từ chối. InfluxDB 2.x có hàm `influxdb.cardinality()` trong Flux (cần kiểm tra quyền và phiên bản) để giám sát; với cardinality quá cao, việc quét toàn bucket cũng có thể tốn kém.

## 7. Thực hành 1: viết schema tối thiểu và kiểm chứng câu hỏi

Để dữ liệu thử **có thể truy vấn độc lập với ngày chạy**, phần này dùng timestamp **2024-01-01 UTC** cố định và bucket thực hành `schema_lab` có **retention=0 (vô hạn trong OSS 2.x)**. Sau khi học xong cần dọn bucket thử. **Không** dùng bucket sản xuất 14 ngày để thử dữ liệu năm 2024.

**Điều kiện:** máy chủ InfluxDB OSS **2.x** trên `http://localhost:8086`, organization `plant-ops` đã thiết lập, CLI `influx` 2.x và token có quyền tạo bucket/ghi/truy vấn. Ví dụ lệnh dưới dùng **Bash**; PowerShell dùng cách khai báo biến môi trường khác.

### Bước 1 — Tạo bucket lab

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="THAY_BANG_TOKEN_HOP_LE"

# Bỏ qua lệnh tạo nếu schema_lab đã tồn tại.
influx bucket create --org "$INFLUX_ORG" \
  --name schema_lab --retention 0

influx bucket list --org "$INFLUX_ORG"
```

Đặt token thật qua cơ chế quản lý bí mật phù hợp; **không commit token vào cấu hình hay mã nguồn**. Các điểm thực hành chỉ là dữ liệu giả.

### Bước 2 — Ghi ba thiết bị, hai thời điểm

Ghi năm điểm có `_time` trong khoảng **00:00:00–00:00:30 UTC**:

```bash
influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hcm,zone=cold_a,device_id=s-01 temperature_c=30.0,humidity_pct=65.5,battery_pct=94.0 1704067200'

influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hcm,zone=cold_a,device_id=s-01 temperature_c=32.0,humidity_pct=65.8,battery_pct=94.0 1704067210'

influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hcm,zone=cold_b,device_id=s-02 temperature_c=34.0,humidity_pct=60.0,battery_pct=91.0 1704067200'

influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hcm,zone=cold_b,device_id=s-02 temperature_c=36.0,humidity_pct=61.0,battery_pct=91.0 1704067210'

influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hn,zone=cold_c,device_id=s-03 temperature_c=27.0,humidity_pct=58.0,battery_pct=88.0 1704067200'
```

Trong line protocol:

- `temperature_c=30.0` là **float**, phù hợp với `mean()`.
- `site`, `zone`, `device_id` là **tags**.
- Epoch `1704067200` là **giây**, do `--precision s` khai báo.
- Cả ba field thuộc **cùng point** tại một timestamp; Flux thường trả các field thành **các hàng** riêng với `_field`/`_value`.

### Bước 3 — Truy vấn giá trị của một device

```flux
from(bucket: "schema_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "hcm" and r.device_id == "s-01")
  |> sort(columns: ["_time"])
```

Kết quả mong đợi của `s-01` là **30.0°C ở 00:00:00Z** và **32.0°C ở 00:00:10Z**. Truy vấn theo thời điểm tuyệt đối vì dữ liệu lab là lịch sử; `range(start: -1h)` vào thời điểm khác năm 2024 không thể tìm thấy chúng.

### Bước 4 — Lấy trung bình mỗi thiết bị trong cửa sổ 30 giây

```flux
from(bucket: "schema_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:00:30Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> aggregateWindow(every: 30s, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "site", "zone", "device_id", "_value"])
```

Mỗi thiết bị thường là một nhóm do các tags nằm trong **group key** của Flux. Do đó:

| `device_id` | `_time` của cửa sổ | `_value` | Ý nghĩa |
|---|---|---:|---|
| `s-01` | 00:00:30Z | 31.0 | Mean (30 + 32) / 2 °C |
| `s-02` | 00:00:30Z | 35.0 | Mean (34 + 36) / 2 °C |

`aggregateWindow()` dùng `_stop` làm `_time` đầu ra theo mặc định, nên **00:00:30Z là thời điểm kết thúc cửa sổ**, không phải một mẫu mới từ sensor. Một truy vấn “mean toàn bộ thiết bị HCM” cần chủ động **thay đổi nhóm**; không mặc định hàm trên tự gộp hai thiết bị thành một.

### Bước 5 — Nhóm theo site thay vì device

```flux
from(bucket: "schema_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:00:30Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> group(columns: ["site", "_measurement", "_field"])
  |> aggregateWindow(every: 30s, fn: mean, createEmpty: false)
  |> yield(name: "hcm_sample_mean")
```

Với bốn **mẫu** HCM (30, 32, 34, 36), kết quả mean của site là **33°C**. Đây là **trung bình của các mẫu trong cửa sổ**, không mặc định là trung bình cân bằng theo từng thiết bị nếu một device gửi nhiều mẫu hơn device khác. Nếu cần “mỗi thiết bị có trọng số bằng nhau”, trước tiên tính mean từng device, sau đó mới lấy mean các device theo yêu cầu; cần chú ý nhóm và timestamp khi xây pipeline.

### Bước 6 — Phát hiện mẫu vượt 35°C

```flux
from(bucket: "schema_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> filter(fn: (r) => r._value > 35.0)
```

Trong bộ dữ liệu lab có **một** mẫu vượt 35°C: `s-02` lúc **00:00:10Z** với giá trị **36.0°C**. Truy vấn này **chưa tạo notification**; cảnh báo vận hành cần thêm cơ chế đánh giá định kỳ, xử lý thiếu dữ liệu, tránh báo lặp và gửi thông báo phù hợp với phiên bản InfluxDB đang dùng.

## 8. Thực hành 2: thiết kế bucket raw và rollup cho sản xuất

Đối với một hệ thống thật có organization `plant-ops`, tạo các bucket có retention riêng:

```bash
influx bucket create --org "$INFLUX_ORG" \
  --name env_raw_14d --retention 14d

influx bucket create --org "$INFLUX_ORG" \
  --name env_5m_180d --retention 180d

influx bucket list --org "$INFLUX_ORG"
```

Đây là **đề xuất khởi tạo**, không phải lệnh cần chạy lại nhiều lần khi bucket đã tồn tại.

### 8.1 Từ raw sang rollup: không đánh mất thống kê quan trọng

Một cách biểu diễn rollup hợp lý:

```text
env_sensor_5m,site=hcm,zone=cold_a,device_id=s-01 temperature_c_mean=31.0,temperature_c_max=32.0,temperature_c_count=2i 1704067230
```

Giả sử timestamp cuối là **00:00:30Z** và `precision=s`. Chỉ hai raw point được dùng nên `count=2`. Trong production với chu kỳ 10 giây và cửa sổ đầy đủ, `count` dự kiến thường là 30, nhưng vẫn có thể thấp hơn do gián đoạn.

Cách chọn field trên nhằm trả lời đồng thời:

- **Mean:** báo cáo xu hướng.
- **Max:** truy vấn đỉnh đã quan sát; phù hợp kiểm tra vượt ngưỡng sau khi raw hết hạn.
- **Count:** biết độ đầy đủ của dữ liệu và có thể làm trọng số khi gộp mean.
- Nếu phải tổng hợp chính xác nhiều cửa sổ, có thể bổ sung **sum** và **min**, hoặc bộ thống kê/histogram thích hợp.

**Cẩn trọng:** `mean(mean_5m)` trên các cửa sổ có `count` khác nhau không phải luôn là mean của tất cả mẫu. Để xem trung bình theo thời gian thực khi mẫu không đều, cần một phương pháp riêng dựa trên ý nghĩa của mẫu và khoảng thời gian; `mean` thông thường không tự tính trọng số thời gian.

### 8.2 Prototype Flux để xem mean/max/count từ raw

Giả sử dữ liệu mới đang nằm trong bucket `env_raw_14d` và có timestamp đủ gần để lọt vào khoảng truy vấn:

```flux
base = from(bucket: "env_raw_14d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )

base
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temperature_c_mean")

base
  |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
  |> yield(name: "temperature_c_max")

base
  |> aggregateWindow(every: 5m, fn: count, createEmpty: false)
  |> yield(name: "temperature_c_count")
```

Ví dụ này dùng **Flux của InfluxDB 2.x** để so sánh kết quả; **chưa tự ghi** bucket rollup. Để sản xuất rollup định kỳ, xây **Flux task** với `aggregateWindow()` và `to(bucket: "env_5m_180d", org: "plant-ops")`, ánh xạ `_field` sang tên thống kê riêng (`temperature_c_mean`, `temperature_c_max`, `temperature_c_count`) và dùng measurement rollup ổn định `env_sensor_5m`.

Một pipeline minh họa ghi **mean** từ khoảng raw theo cùng cách làm của `to()`:

```flux
from(bucket: "env_raw_14d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> set(key: "_measurement", value: "env_sensor_5m")
  |> set(key: "_field", value: "temperature_c_mean")
  |> to(bucket: "env_5m_180d", org: "plant-ops")
```

**Đây là pipeline ghi minh họa**, không phải một task production hoàn chỉnh: nó quét 1 giờ gần nhất và ghi lại những cửa sổ có thể đang mở hoặc thay đổi. Thiết kế lịch thực thi thật cần đảm bảo **cửa sổ đã hoàn tất**, cân nhắc **offset**, cho phép dữ liệu đến muộn, tái tính có kiểm soát và giám sát lỗi, trước khi tự động chạy nhiều lần. Đồng thời cần các pipeline bổ sung cho `max`/`count`, và token/task identity có quyền read raw + write rollup.

### 8.3 Chính sách dữ liệu đến muộn và backfill

Nếu cảm biến mất mạng 20 phút, dữ liệu đo trong thời gian mất mạng có thể được ghi vào raw **sau khi task rollup đã tính cửa sổ tương ứng**. Vì vậy:

1. Xác định **mức trễ tối đa** có thể chấp nhận.
2. Chọn lịch chạy và khoảng nhìn lại (`lookback`) phù hợp; tránh chỉ xử lý một lần duy nhất rồi mặc định cửa sổ đã “chốt”.
3. Khi tính lại, bảo đảm dữ liệu rollup không bị đếm trùng; kiểm tra quy tắc thay thế point theo measurement + tag set + timestamp.
4. Giám sát lịch chạy task, số cửa sổ thiếu, giá trị `count` thực tế, độ trễ và lỗi ghi.
5. Hoàn tất downsampling **trước khi raw bị dọn theo retention**; có lối phục hồi nếu task lỗi liên tiếp nhiều ngày.

Nếu có yêu cầu **audit mọi sự kiện gốc** lâu dài, một bucket chỉ giữ rollup mean/max/count không đủ. Phải giữ bản ghi gốc theo thời hạn tương ứng hoặc hệ lưu trữ riêng có chi phí/cơ chế quản trị phù hợp.

## 9. Telegraf và metadata ở cửa vào

Telegraf giúp thu và gửi dữ liệu đến InfluxDB 2.x, nhưng **cấu hình interval không tự quyết định schema có tốt hay không**. Có thể cấu hình ví dụ:

```toml
[agent]
  interval = "10s"
  flush_interval = "30s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

# Cấu hình input cho nguồn thực tế tùy sensor/plugin.
# Ví dụ nếu thu metrics CPU:
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  organization = "plant-ops"
  bucket = "ops_metrics_7d"
  token = "$INFLUX_WRITE_TOKEN"
```

**Lưu ý thực hành:** `inputs.cpu` minh họa nhịp thu agent và sinh measurement `cpu`, **không** sinh dữ liệu `env_sensor` như trong thiết kế cảm biến. Vì vậy output của cấu hình minh họa được định tuyến tới `ops_metrics_7d` (bucket này cần được tạo trước, với token có quyền ghi). Để thu cảm biến cần thêm input thích hợp (MQTT, HTTP, file hoặc plugin riêng), chuẩn hóa tag/field và định tuyến output tới `env_raw_14d` theo chính sách dữ liệu đã chọn.

Các điều cần kiểm chứng tại cửa vào:

- Payload có **đơn vị nhất quán** không? °C và °F trộn trong một field sẽ tạo mean sai.
- Nguồn có gửi **event timestamp** không? Nếu parser/agent gán giờ thu thập, `_time` mang nghĩa khác.
- Các tags có được chuẩn hóa bằng danh mục site/zone/device không, hay bị biến thành chuỗi tuỳ tiện?
- Token có quyền **write** đúng bucket không? Không dùng token operator/all-access khi không cần.
- Có metrics về **buffer drop, retry, flush lag và ingestion errors** không?
- Field type có nhất quán xuyên các lần ghi không (ví dụ không lúc float, lúc string)?
- Độ phân giải timestamp có đủ để phân biệt các mẫu cùng một series, nhất là nguồn nhiều mẫu mỗi giây?

## 10. Tiêu chí kiểm thử schema trước khi triển khai

Một bài kiểm thử không chỉ xác minh “write trả HTTP 204” mà còn phải chứng minh **câu hỏi nghiệp vụ được trả lời đúng**.

| Mục kiểm tra | Dữ liệu thử | Điều kiện chấp nhận |
|---|---|---|
| Lọc theo thiết bị/site | Hai site, ba device, điểm cùng và khác thời điểm | Chỉ trả device/site được chọn |
| Mean và max | Một cửa sổ có 20, 20, 50, 50 | Mean = 35; max = 50; count = 4 |
| Cửa sổ | Điểm ở đúng đầu/cuối cửa sổ | Xác định rõ `start` bao gồm, `stop` loại trừ trong `range()` |
| Định dạng timestamp | Epoch s/ms và RFC3339 đã biết | `_time` khớp UTC; không xuất hiện điểm năm 1970 vì precision sai |
| Mất mẫu | Thiếu 18/30 điểm | Coverage = 40% và không bị hiển thị như “0°C” |
| Dữ liệu đến muộn | Ghi bù sau task rollup | Có phương án tính lại hoặc trạng thái thiếu rõ ràng |
| Trùng point | Cùng measurement, tags, timestamp, field | Hiểu chính sách hợp nhất/thay thế của OSS 2.x |
| Cardinality | Thêm device mới và tag request ID | Cardinality được đo và có giới hạn hợp lý |
| Quyền | Token ghi của Telegraf, token đọc dashboard | Không cấp quyền vượt nhu cầu |
| Retention | Raw 14 ngày, rollup 180 ngày | Truy vấn 90 ngày dùng rollup; backfill tuân policy |

### 10.1 Hai truy vấn đại diện cho hai nhu cầu

**Dashboard chi tiết 15 phút** — đọc bucket raw:

```flux
from(bucket: "env_raw_14d")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.device_id == "s-01"
  )
  |> sort(columns: ["_time"])
```

**Xu hướng dài hạn 90 ngày** — đọc bucket đã tổng hợp:

```flux
from(bucket: "env_5m_180d")
  |> range(start: -90d)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor_5m" and
    r._field == "temperature_c_max" and
    r.site == "hcm"
  )
  |> aggregateWindow(every: 1h, fn: max, createEmpty: false)
```

Truy vấn thứ hai giữ ý nghĩa **max của các điểm đã quan sát trong từng giờ** nếu rollup thực sự lưu max 5 phút đầy đủ. Dùng `fn: mean` trên max 5 phút sẽ tạo **mean của max**, không phải mean của raw. Cần hiểu đơn vị và phép tổng hợp qua từng tầng.

## 11. Phân biệt InfluxDB 1.x, 2.x và 3.x khi thiết kế

| Điểm cần chú ý | InfluxDB 1.x | **InfluxDB OSS 2.x (ví dụ bài này)** | InfluxDB 3.x |
|---|---|---|---|
| Vòng đời dữ liệu | Database + retention policy | **Organization → bucket có retention** | Database/bảng theo engine 3.x; retention theo cơ chế 3.x |
| Mô hình tên nguồn | Measurement, tag, field, timestamp | Measurement, tag, field, timestamp | Table/tag/field/time theo engine 3.x |
| Truy vấn | InfluxQL; Flux ở một số cấu hình | **Flux** qua `/api/v2/query`; InfluxQL tương thích khi có cấu hình phù hợp | **SQL/InfluxQL** trọng tâm, không chạy trực tiếp Flux task kiểu 2.x |
| Ghi dữ liệu | API `/write` kiểu v1 | **`/api/v2/write`**, token/org/bucket | API v3 hoặc API tương thích tùy sản phẩm |
| Cardinality | Quan trọng với engine TSM | **Rất quan trọng** với tag index/series | Kiến trúc index/columnar khác, giới hạn và khuyến nghị khác |
| Retention `0` | Phụ thuộc cấu hình RP | **Vô hạn** với OSS 2.x | **Không suy diễn `0` là vô hạn**; kiểm tra đúng 3.x |

**Không bê nguyên kết luận hiệu năng từ 2.x sang 3.x.** Đặc biệt, InfluxDB 3 Core dùng kiến trúc lưu trữ/index khác TSM; giới hạn số cột, thiết kế tag và ưu tiên truy vấn có thể khác. Flux được duy trì ở trạng thái maintenance mode và không phải ngôn ngữ truy vấn mặc định của InfluxDB 3. Bài này minh họa một quy trình thiết kế đúng cho **OSS 2.x**; khi nâng cấp cần kiểm chứng lại schema, task, query và API cụ thể.

## 12. Bài tập áp dụng

### Bài tập A — Đi từ câu hỏi đến schema

Một công ty có 500 cảm biến độ rung, yêu cầu:

- Xem giá trị rung hiện tại từng máy.
- Phát hiện đỉnh rung kéo dài 1 giây.
- Tra lại dữ liệu chi tiết 7 ngày.
- Xem xu hướng cực đại theo giờ trong 1 năm.

**Nhiệm vụ:** Đề xuất measurement, tags/fields, phương án thu đỉnh 1 giây, raw/rollup retention. Giải thích vì sao sampling 60 giây rồi tính `max` trong InfluxDB không bảo đảm phát hiện đỉnh 1 giây.

**Gợi ý:** Tag `machine_id`, `site`; field `vibration_rms_mm_s` hoặc giá trị đại lượng được định nghĩa; dữ liệu đỉnh/event nếu sensor hỗ trợ; raw 7 ngày; rollup max theo cửa sổ với retention dài. Cần xác nhận nhịp sensor trước khi định lịch Telegraf.

### Bài tập B — Cardinality và định danh

Có 120 device, ba field ổn định, hai tag site/zone được kiểm soát. Một developer đề xuất tag `sample_uuid` duy nhất cho từng lần đo để tìm mẫu nhanh.

**Nhiệm vụ:** Nêu ảnh hưởng đến cardinality của InfluxDB 2.x, đề xuất cách lưu ID phụ và tiêu chí nào mới khiến cần query ID ở hệ thống khác. **Đáp án cốt lõi:** UUID duy nhất tạo một tag set mới cho phần lớn point; field/log/trace thường hợp lý hơn cho ID duy nhất.

### Bài tập C — Mean 5 phút có đủ cho alarm?

Trong một cửa sổ có bốn giá trị 20, 20, 50, 50°C. Nếu hệ thống chỉ lưu mean 35°C, có thể trả lời “có từng vượt 45°C” sau khi raw bị xóa không? **Không.** Cần lưu max, sự kiện vượt ngưỡng hoặc raw.

### Bài tập D — Số lượng point

200 sensor, một point có bốn field mỗi **15 giây**, raw 30 ngày, rollup 5 phút một point/cảm biến/cửa sổ.

- Raw mỗi ngày: \(200\times 86400/15=\mathbf{1\,152\,000}\) point.
- Raw 30 ngày: **34.560.000 point** giả sử đủ mẫu.
- Rollup mỗi ngày: \(200\times 288=\mathbf{57\,600}\) point.
- Vì sao tỷ lệ point không đồng nghĩa tỷ lệ dung lượng? **Trả lời:** field count, indexes, compression, cardinality, dữ liệu thiếu và cơ chế lưu trữ.

### Bài tập E — Trễ và tính lại rollup

Một sensor ghi bù point vào cửa sổ 11:00–11:05 **lúc 11:20** sau khi task 11:06 đã tạo rollup. Hãy thiết kế tiêu chí **lookback**, lịch tính lại, kiểm soát duplicate và kiểm thử để báo cáo 90 ngày không bị sai.

### Bài tập F — Chọn nguồn cho hai truy vấn

- “Nhiệt độ lúc 12:03:17 hai ngày trước là bao nhiêu?” → cần **raw** (nếu có mẫu tương ứng; việc nội suy phải được chỉ rõ).
- “Đỉnh nhiệt độ theo giờ của site HCM ba tháng trước?” → có thể dùng **max rollup** (nếu đã lưu đủ và chính xác).
- “Số lần mở cửa trong tuần?” → cần **event/độ tăng counter**; không suy từ `count` các mẫu polling.

## 13. Quy trình thiết kế có thể áp dụng cho dự án thật

1. **Ghi 5–10 truy vấn nghiệp vụ** cùng khoảng thời gian, bộ lọc, nhóm, metric và SLA.
2. **Định nghĩa đại lượng và đơn vị**; phân biệt gauge, counter, event, histogram, duration; xác định thời gian sự kiện.
3. **Thiết kế measurement ổn định**, tag theo bộ lọc/nhóm và field theo giá trị cần tính; không đưa dữ liệu động vào key/measurement.
4. **Quyết định chu kỳ đo dựa trên biến động cần bắt**; phân biệt sampling, collection, flush và aggregation; ghi nhận xử lý missing/late data.
5. **Tách dữ liệu raw và rollup theo vòng đời**; chọn thống kê bảo toàn câu hỏi dài hạn (mean + count/sum, max, min, event...).
6. **Ước lượng point, cardinality, dung lượng và chi phí**, sau đó ingest thử dữ liệu đủ giống thực tế để đo latency.
7. **Chạy truy vấn kiểm chứng** cho giá trị biên, timestamp precision, site/device, dữ liệu thiếu, giá trị vượt ngưỡng, backfill và token quyền tối thiểu.
8. **Duy trì bản mô tả schema**: tên measurement, field key, đơn vị, tags và phạm vi giá trị, timestamp semantic, cadence, retention, thay đổi tương thích phiên bản.
9. **Đo liên tục các chỉ số vận hành**: ingestion throughput, cardinality, độ trễ đọc/ghi, tỉ lệ drop/retry, coverage và lịch chạy downsampling.

**Nguyên tắc quan trọng nhất:** Schema chuỗi thời gian tốt không chỉ “lưu được dữ liệu”. Nó phải **giữ đúng thông tin cần trả lời**, ở **độ phân giải cần thiết**, trong **khoảng thời gian được cam kết**, với **chi phí và độ tin cậy có thể kiểm soát**.

### Tài liệu chính thức theo phiên bản

- [InfluxDB OSS 2.x — Schema design: design to query, tags và fields](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
- [InfluxDB OSS 2.x — Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/).
- [InfluxDB OSS 2.x — Series, series key, field và tag (glossary)](https://docs.influxdata.com/influxdb/v2/reference/glossary/).
- [InfluxDB OSS 2.x — Tạo bucket và retention period](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/) và [cơ chế data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB OSS 2.x — Downsample dữ liệu bằng Flux task](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/).
- [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/), [group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/), [to()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/to/).
- [Telegraf — Agent configuration](https://docs.influxdata.com/telegraf/v1/configuration/) và [Output InfluxDB v2](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
- [InfluxDB 3 Core — Schema design considerations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) và [Flux maintenance mode](https://docs.influxdata.com/flux/v0/future-of-flux/).
