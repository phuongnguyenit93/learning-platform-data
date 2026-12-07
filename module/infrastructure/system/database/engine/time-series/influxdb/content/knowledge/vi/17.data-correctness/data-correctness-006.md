# Dữ liệu đến muộn và tính lại khoảng tổng hợp bị ảnh hưởng

> **Chương:** Tính đúng đắn dữ liệu. **Phạm vi:** nhận biết dữ liệu đến muộn theo event time, xác định các cửa sổ tổng hợp bị ảnh hưởng, thiết kế chính sách allowed lateness và chạy lại đúng phần lịch sử cần sửa. Bài so sánh Continuous Query của InfluxDB 1.x, Flux Task của InfluxDB 2.x và Downsampler/Processing Engine của InfluxDB 3 Core. Ví dụ dùng database/bucket **telemetry**, measurement/table **env_sensor**, tag **site**/**device_id** và field **temperature_c**.

Một điểm dữ liệu có thể được ghi vào InfluxDB sau thời điểm nó thực sự xảy ra. Thiết bị mất kết nối, hàng đợi mạng bị nghẽn, Telegraf retry hoặc một batch được gửi bù đều có thể khiến dữ liệu đến sau khi dashboard đã tính xong trung bình của cửa sổ tương ứng. Khi đó, dữ liệu thô vẫn có thể đúng nhưng số liệu downsample đã lưu lại trở nên cũ.

Để giữ kết quả tổng hợp đúng, pipeline cần biết **thời điểm sự kiện**, **thời điểm tiếp nhận**, **khoảng thời gian bị ảnh hưởng**, và **cách ghi bản tính lại**. Việc chạy lại phải bao phủ đủ dữ liệu nguồn, giữ nguyên ranh giới cửa sổ và chiều tag, đồng thời xử lý an toàn khi một job được retry. Các phiên bản InfluxDB có cơ chế khác nhau, đặc biệt là cách xử lý point trùng khóa, nên không thể dùng cùng một giả định ghi đè cho mọi thế hệ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt event time, ingestion/arrival time và processing time.
2. Nhận diện dữ liệu đến muộn, dữ liệu ngoài thứ tự và bản ghi hiệu chỉnh.
3. Tính chính xác cửa sổ thời gian và nhóm tag bị ảnh hưởng bởi một point đến muộn.
4. Thiết lập allowed lateness, watermark, schedule offset và lookback phù hợp.
5. Chọn chạy lại một cửa sổ, một khoảng nhiều cửa sổ hay backfill cả giai đoạn.
6. Hiểu cách InfluxDB 1.x Continuous Query dùng **RESAMPLE EVERY/FOR** để phủ lại dữ liệu gần đây.
7. Hiểu cách InfluxDB 2.x Flux Task dùng **offset** và khoảng **range** chồng lấn để tính lại aggregate.
8. Nhận biết cách InfluxDB 3 Core Downsampler hỗ trợ scheduled downsampling và backfill theo yêu cầu.
9. Thiết kế đầu ra có thể kiểm tra, retry và truy vết; tránh giả định ghi đè duplicate point luôn an toàn.
10. Xác minh số liệu sau khi tính lại và kiểm soát chi phí đọc lại dữ liệu thô.

## 2. Ba loại thời gian cần phân biệt

### 2.1 Event time — thời điểm sự kiện xảy ra

**Event time** là timestamp gắn với phép đo hoặc sự kiện tại nguồn. Với cảm biến, đây là lúc cảm biến lấy mẫu; với metric máy chủ, đây có thể là lúc agent thu thập giá trị; với sự kiện nghiệp vụ, đây là thời điểm giao dịch thực sự xảy ra.

Trong InfluxDB, timestamp của point thường được dùng làm event time. Khi ghi Line Protocol, client nên gửi timestamp đo được thay vì để server tự gán thời điểm nhận nếu cần phân tích lịch sử chính xác.

### 2.2 Arrival/ingestion time — thời điểm dữ liệu đến hệ thống

**Arrival time** là thời điểm InfluxDB hoặc tầng ingest nhận dữ liệu. Nó có thể muộn hơn event time do mạng, buffer, retry, batch hoặc đồng hồ thiết bị sai.

Nếu chỉ lưu event timestamp, ta biết điểm thuộc cửa sổ nào nhưng khó đo được độ trễ đến. Nên ghi thêm một field như **received_at_ns** hoặc **arrival_delay_ms** khi pipeline cần giám sát lateness. Không cần biến timestamp tiếp nhận thành tag vì mỗi lần ghi có thể tạo giá trị cardinality cao.

Ví dụ một cảm biến lấy mẫu lúc 10:02:30 UTC nhưng mất kết nối và chỉ gửi lại lúc 10:17:00 UTC:

| Thuộc tính | Giá trị |
|---|---|
| Event time | 10:02:30 |
| Arrival time | 10:17:00 |
| Arrival lag | 14 phút 30 giây |
| Cửa sổ 5 phút | 10:00–10:05 |
| Thời điểm phát hiện | Sau khi cửa sổ đã được tổng hợp lần đầu |

### 2.3 Processing time — thời điểm job xử lý

**Processing time** là lúc task, continuous query hoặc plugin chạy để tính aggregate. Job có thể chạy lúc 10:05, 10:10 hoặc 10:20, tùy lịch và độ trễ cấu hình.

Ba thời điểm này trả lời ba câu hỏi khác nhau:

- Event time: dữ liệu thuộc cửa sổ nào?
- Arrival time: dữ liệu đến trễ bao lâu?
- Processing time: hệ thống đã tính hoặc tính lại nó khi nào?

Không thay event time bằng processing time khi tính cửa sổ. Nếu làm vậy, một phép đo lấy lúc 10:02 nhưng đến lúc 10:17 sẽ bị chuyển nhầm sang cửa sổ 10:15.

## 3. Dữ liệu đến muộn, ngoài thứ tự và hiệu chỉnh

Các trường hợp sau có liên quan nhưng không giống nhau:

| Trường hợp | Mô tả | Tác động |
|---|---|---|
| Late arrival | Point có event time cũ nhưng đến sau | Aggregate của cửa sổ cũ có thể thiếu point |
| Out-of-order | Point đến sau point có event time mới hơn | Thứ tự nhận không trùng thứ tự thời gian |
| Duplicate delivery | Cùng một sự kiện được gửi lại | Có thể tạo duplicate point hoặc bị hợp nhất theo khóa |
| Corrected event | Nguồn gửi giá trị sửa cho một sự kiện đã ghi | Aggregate trước đó có thể cần thay đổi hoặc loại dữ liệu cũ |
| Clock skew | Đồng hồ thiết bị lệch so với UTC | Point có thể rơi vào cửa sổ sai dù được gửi ngay |

Một point đến muộn không tự động làm mọi bản aggregate đã lưu được tính lại. Truy vấn trực tiếp trên raw data thường thấy point sau khi nó được ghi; measurement/bucket downsample đã ghi từ trước là một kết quả riêng và cần pipeline cập nhật.

### 3.1 Ví dụ aggregate bị sai sau khi có point muộn

Giả sử cửa sổ 5 phút 10:00–10:05 của thiết bị **s-01** đã có năm mẫu:

| Nhiệt độ | Giá trị |
|---|---:|
| Mẫu 1 | 28.0 |
| Mẫu 2 | 28.2 |
| Mẫu 3 | 28.4 |
| Mẫu 4 | 28.6 |
| Mẫu 5 | 29.3 |
| **Tổng** | **142.5** |
| **Trung bình** | **28.5°C** |
| **Số mẫu** | **5** |

Job chạy lúc 10:06 và ghi trung bình 28.5°C vào rollup. Đến 10:17, thiết bị gửi bù một mẫu 31.0°C có event time 10:03:20. Kết quả đúng phải là:

```text
new_sum   = 142.5 + 31.0 = 173.5
new_count = 5 + 1 = 6
new_mean  = 173.5 / 6 = 28.9167 °C
```

Nếu dashboard chỉ đọc rollup cũ, nó tiếp tục hiển thị 28.5°C. Nếu đọc raw data và tính lại, nó thấy 28.9167°C. Nhiệm vụ của pipeline correction là đồng bộ kết quả đã lưu với dữ liệu nguồn mới nhất.

## 4. Xác định cửa sổ và nhóm bị ảnh hưởng

### 4.1 Cửa sổ tumbling cố định

Với cửa sổ cố định có độ dài **W** và mốc gốc **O**, cửa sổ chứa event time **t** có thể xác định bằng:

```text
window_start = O + floor((t - O) / W) * W
window_end   = window_start + W
```

Ví dụ W = 5 phút, O = 00:00 UTC và event time = 10:03:20 UTC thì cửa sổ là [10:00, 10:05). Point đến lúc 10:17 vẫn thuộc cửa sổ 10:00–10:05.

Dùng quy ước nửa mở **[start, end)**: start được bao gồm, end bị loại trừ. Một point đúng tại 10:05:00 thuộc cửa sổ 10:05–10:10, không thuộc cửa sổ 10:00–10:05.

### 4.2 Cửa sổ bị ảnh hưởng gồm cả chiều tag

Aggregate thường không chỉ nhóm theo thời gian. Nếu kết quả được nhóm theo **site** và **device_id**, point đến muộn chỉ làm thay đổi nhóm tương ứng:

```text
window = [10:00, 10:05)
site = hcm
device_id = s-01
field = temperature_c
```

Không cần tính lại thiết bị **s-02** hoặc site **hn** nếu phép tổng hợp độc lập theo từng nhóm và không có phép tính liên nhóm. Giữ tag dimensions trong khóa aggregate để tránh ghi kết quả của một thiết bị lên kết quả thiết bị khác.

### 4.3 Cửa sổ trượt có thể ảnh hưởng nhiều cửa sổ

Với cửa sổ trượt có độ rộng **W** và bước trượt **S**, một event có thể thuộc nhiều cửa sổ. Nếu W = 15 phút và S = 5 phút, một point có thể ảnh hưởng tối đa khoảng ba cửa sổ, tùy vị trí timestamp và quy ước ranh giới.

Vì vậy, không áp dụng công thức “một point muộn chỉ sửa một bucket” cho mọi pipeline. Xác định chính xác window width, slide/step, offset/origin và các chiều group trước khi lập danh sách bucket cần tính lại.

## 5. Chính sách allowed lateness và watermark

### 5.1 Allowed lateness là gì?

**Allowed lateness** là khoảng trễ mà pipeline chấp nhận để một event vẫn được tính vào kết quả có thể thay đổi. Ví dụ hệ thống chọn 20 phút: cửa sổ vừa kết thúc vẫn được coi là provisional trong khoảng thời gian chờ này.

Không có một giá trị chung cho mọi workload. Hãy đo arrival lag thực tế theo nguồn, site hoặc loại thiết bị. Nếu 99% point đến trong 8 phút, có thể bắt đầu thử chính sách 15–20 phút rồi quan sát số correction còn sót.

### 5.2 Watermark là mốc đóng cửa sổ theo chính sách

Watermark là mốc event time mà pipeline coi dữ liệu trước mốc đó đã đủ hoàn chỉnh theo chính sách lateness. Một cách vận hành đơn giản là:

```text
watermark = current_utc_time - allowed_lateness
```

Với pipeline có nhiều nguồn hoặc đồng hồ nguồn không đồng đều, có thể dựa trên event time lớn nhất đã quan sát trừ đi allowed lateness. Cách tính cụ thể cần phù hợp với luồng dữ liệu và tình trạng nguồn.

Watermark là khái niệm chính sách của pipeline, không phải một cài đặt chung tự động làm InfluxDB tính lại aggregate. Khi một cửa sổ đã qua watermark, hệ thống có thể đánh dấu nó final cho dashboard; nếu một point rất muộn vẫn đến, cần một đường backfill/correction riêng.

### 5.3 Đừng coi final là bất biến tuyệt đối

Một cửa sổ đã final theo SLA vẫn có thể bị thay đổi do backfill, dữ liệu sửa, hoặc thiết bị gửi bù ngoài dự kiến. Nên phân biệt:

- **Provisional**: còn nằm trong allowed lateness; job thường xuyên có thể tính lại.
- **Final theo SLA**: đã qua watermark; không còn được cập nhật trong luồng thường.
- **Corrected/Restated**: được tính lại bằng một quy trình backfill có kiểm soát.

Sự phân biệt này giúp dashboard giải thích vì sao một số liệu có thể thay đổi sau khi đã được công bố.

## 6. Offset, lookback và cửa sổ tính lại

Ba khái niệm dễ nhầm:

| Khái niệm | Vai trò | Câu hỏi trả lời |
|---|---|---|
| Schedule interval | Tần suất job chạy | Bao lâu chạy một lần? |
| Offset/delay | Chờ trước khi job chạy | Chờ bao lâu để point trễ có cơ hội đến? |
| Lookback/recompute range | Phạm vi lịch sử được đọc lại | Mỗi lần chạy lại bao nhiêu dữ liệu cũ? |

**Offset không tự mở rộng phạm vi query.** Nó chỉ trì hoãn thời điểm chạy theo ngữ nghĩa của scheduler. Muốn tính lại nhiều cửa sổ trước đó, query phải có range đủ rộng hoặc trigger phải được cấu hình với window/backfill phù hợp.

### 6.1 Chọn lookback

Gọi:

- **L**: allowed lateness cần bao phủ.
- **W**: độ rộng cửa sổ aggregate.
- **R**: chu kỳ job chạy.
- **M**: biên an toàn cho lịch trễ, retry và sai lệch vận hành.

Một điểm khởi đầu thận trọng cho cửa sổ tumbling là:

```text
lookback >= L + W + R + M
```

Đây là quy tắc lập kế hoạch, không phải hằng số của InfluxDB. Nếu query chỉ xử lý các cửa sổ đã đóng và dùng offset để chờ L, lookback có thể được thiết kế khác; phải kiểm tra rõ time range thực tế mà job đọc.

Ví dụ: W = 5 phút, R = 5 phút, L = 20 phút và M = 5 phút thì lookback khởi đầu có thể là 35 phút. Dùng 1 giờ giúp có thêm biên an toàn, nhưng đọc nhiều dữ liệu hơn. Đo chi phí thực tế rồi điều chỉnh.

### 6.2 Ví dụ timeline

```text
10:05  Cửa sổ 10:00–10:05 kết thúc
10:06  Job tính lần đầu, chưa nhận mẫu bị trễ
10:17  Mẫu event-time 10:03:20 đến
10:20  Job tiếp theo quét lại lookback và tính lại cửa sổ 10:00–10:05
10:25  Cửa sổ vượt watermark nếu allowed lateness là 20 phút
```

Nếu job chỉ query khoảng 10:15–10:20, nó không thể thấy point có event time 10:03:20. Lookback phải quay về đủ xa để đọc lại toàn bộ cửa sổ cũ.

## 7. Quy trình tính lại một khoảng tổng hợp

Một quy trình correction có thể triển khai theo các bước sau:

1. **Nhận diện point muộn:** ghi nhận event time, arrival time, nguồn và độ trễ.
2. **Tính cửa sổ:** xác định start/end bằng cùng interval và origin đã dùng khi downsample.
3. **Xác định nhóm:** giữ đúng measurement/table và tag dimensions.
4. **Đọc raw data:** truy vấn lại toàn bộ dữ liệu nguồn trong cửa sổ bị ảnh hưởng.
5. **Tính lại từ nguồn:** chạy cùng aggregate, null policy và điều kiện lọc.
6. **Ghi correction:** dùng cơ chế phù hợp với phiên bản để kết quả cũ không còn được chọn nhầm.
7. **Xác minh:** so sánh count/sum/min/max/avg với dữ liệu nguồn.
8. **Ghi dấu vết:** lưu thời điểm tính lại, khoảng nguồn, số point và trạng thái job.
9. **Theo dõi backlog:** cảnh báo khi dữ liệu đến muộn vượt policy hoặc correction job bị lỗi.

Nếu point muộn ảnh hưởng nhiều cửa sổ, tạo danh sách các bucket bị ảnh hưởng rồi xử lý từng bucket hoặc theo batch. Tránh chạy lại toàn bộ lịch sử cho mỗi point.

## 8. Giữ công thức và ranh giới tổng hợp nhất quán

### 8.1 Tính lại từ raw data

Cách đáng tin cậy nhất là đọc lại raw points trong đúng cửa sổ rồi áp dụng cùng công thức. Không lấy aggregate đã downsample làm nguồn để tính lại raw average nếu không giữ đủ thông tin thống kê.

Ví dụ muốn tính lại trung bình, có thể lưu **sum** và **count** trong rollup để hợp nhất các nhóm đúng trọng số. Chỉ lưu **avg** là không đủ để tính trung bình của nhiều bucket có số mẫu khác nhau.

### 8.2 Không lấy trung bình của các trung bình một cách tùy tiện

Giả sử hai nhóm có:

- Thiết bị A: 100 mẫu, trung bình 20°C.
- Thiết bị B: 10 mẫu, trung bình 30°C.

Trung bình đơn giản của hai average là 25°C. Trung bình của 110 mẫu thực tế là:

```text
(100 * 20 + 10 * 30) / (100 + 10) = 20.9091 °C
```

Khi tính lại một site từ các rollup theo thiết bị, cần dùng **sum/count** hoặc đọc raw data. Không tính AVG của AVG nếu số mẫu giữa các nhóm khác nhau.

### 8.3 Dùng cùng origin, timezone và group key

Một cửa sổ 5 phút phải có cùng ranh giới trong lần tính đầu và lần tính lại. Giữ nguyên:

- Interval/window width.
- Origin hoặc offset của cửa sổ.
- Timezone và quy tắc ngày lịch nếu dùng wall-clock.
- Tag dimensions và điều kiện lọc.
- Cách xử lý NULL, fill và dữ liệu không hợp lệ.
- Timestamp đại diện cho aggregate ở đầu hay cuối cửa sổ.

Nếu đổi một trong các yếu tố này giữa các lần chạy, kết quả có thể ghi sang bucket khác hoặc thay đổi ý nghĩa của số liệu.

## 9. InfluxDB 1.x: Continuous Query và RESAMPLE

InfluxDB 1.x dùng InfluxQL Continuous Query (CQ) để chạy aggregate theo lịch và ghi vào measurement đích. Cú pháp nâng cao có **RESAMPLE EVERY** và **FOR**:

- **EVERY** xác định tần suất CQ chạy lại.
- **FOR** xác định độ dài khoảng dữ liệu mà mỗi lần chạy phủ lại.
- CQ tự tạo time range theo thời gian server và ranh giới bucket; không thêm một time filter tùy ý rồi nghĩ rằng nó sẽ thay thế phạm vi CQ tự sinh.

Ví dụ tính lại các cửa sổ 5 phút trong 30 phút gần nhất:

```sql
CREATE CONTINUOUS QUERY "cq_env_sensor_5m" ON "telemetry"
RESAMPLE EVERY 5m FOR 30m
BEGIN
  SELECT mean("temperature_c") AS "mean_temperature_c"
  INTO "rollup_5m"
  FROM "env_sensor"
  GROUP BY time(5m), "site", "device_id"
END
```

Với EVERY 5m, job chạy mỗi 5 phút. FOR 30m khiến mỗi lần chạy xem lại khoảng thời gian 30 phút thay vì chỉ tính bucket vừa đóng. Một point đến trễ trong khoảng phủ lại có cơ hội cập nhật aggregate của bucket cũ.

### 9.1 Chọn FOR theo độ trễ

Nếu allowed lateness là 20 phút và cửa sổ 5 phút, FOR 30–35 phút là điểm bắt đầu để thử nghiệm, có tính đến chu kỳ chạy. Chọn FOR quá ngắn sẽ bỏ sót point đến sau; chọn quá dài làm CQ đọc lại nhiều dữ liệu ở mỗi lần chạy.

### 9.2 Giữ tag khi ghi INTO

Kết quả aggregate phải giữ chiều tag cần thiết. Trong ví dụ, **site** và **device_id** được đưa vào GROUP BY để mỗi thiết bị có series riêng trong rollup. Nếu dùng wildcard cho INTO/GROUP BY trong các CQ tổng quát, kiểm tra hành vi giữ tag của InfluxQL và không để tag bị chuyển thành field ngoài ý muốn.

### 9.3 Giới hạn của CQ

CQ là cơ chế theo lịch cho dữ liệu gần thời gian thực; nó không thay thế quy trình backfill tùy ý cho một giai đoạn lịch sử rất cũ. Khi dữ liệu đến muộn vượt FOR hoặc cần sửa schema/công thức, hãy chạy truy vấn backfill có kiểm soát và xác minh dữ liệu đích.

## 10. InfluxDB 2.x: Flux Task, offset và range chồng lấn

InfluxDB OSS 2.x dùng Flux Task để chạy pipeline theo lịch. Task option **offset** trì hoãn việc thực thi để chờ dữ liệu có thể đến muộn. Phạm vi lịch sử được tính lại vẫn phải được chỉ rõ bằng **range()**.

Ví dụ task chạy mỗi 5 phút, chờ 10 phút rồi đọc lại một giờ raw data:

```flux
option task = {
  name: "env_sensor_5m_recompute",
  every: 5m,
  offset: 10m,
}

lookback = 1h

from(bucket: "telemetry_raw")
  |> range(start: -lookback, stop: 0s)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false
  )
  |> to(bucket: "telemetry_rollup", org: "my-org")
```

Trong ví dụ, **offset: 10m** làm task chạy trễ hơn để dữ liệu từ thiết bị có thời gian tới. **lookback = 1h** làm mỗi lần chạy quét lại một giờ dữ liệu theo event time. Hai cấu hình giải quyết hai vấn đề khác nhau; chỉ thêm offset mà range vẫn chỉ bao phủ một bucket thì các point đến muộn hơn khoảng đó vẫn bị bỏ sót.

### 10.1 Chọn lookback và overlap

Nếu task chạy mỗi 5 phút nhưng range đọc lại một giờ, các lần chạy có vùng dữ liệu chồng lấn. Các bucket trong vùng overlap được tính lại nhiều lần; điều đó có chủ đích để bắt các point tới muộn.

Trong InfluxDB 2.x, các lần ghi có cùng measurement, tag set và timestamp được hợp nhất; field trùng khóa dùng giá trị của lần ghi mới. Vì vậy, nếu timestamp aggregate và group tags ổn định, việc ghi lại cùng rollup point có thể cập nhật field aggregate. Tuy nhiên, nếu thay đổi tập field, tag hoặc group key, cần kiểm tra dữ liệu cũ còn sót trong destination và có thể phải dọn/rebuild khoảng bị ảnh hưởng.

### 10.2 Chọn timeSrc ổn định

Hàm **aggregateWindow()** mặc định gán timestamp aggregate theo cột **_stop**. Hãy giữ cùng cấu hình **timeSrc**/**timeDst** giữa lần chạy đầu và lần tính lại. Nếu một pipeline dùng đầu cửa sổ còn pipeline kia dùng cuối cửa sổ, chúng có thể ghi hai point khác timestamp cho cùng bucket và dashboard sẽ hiển thị cả hai.

### 10.3 Retry và lỗi ghi

Task có thể chạy lại sau lỗi. Thiết kế range và destination để retry không tạo ra một tập aggregate khác với lần chạy thành công trước. Theo dõi task run status, lỗi **to()**, số point nguồn và số point đích; đừng chỉ kiểm tra task có được schedule hay không.

## 11. InfluxDB 3 Core: Downsampler và backfill

InfluxDB 3 Core hỗ trợ SQL và InfluxQL; Flux không được hỗ trợ trong Core. Với downsampling theo lịch, có thể dùng Processing Engine và **Downsampler plugin**. Plugin hỗ trợ scheduled batch trên dữ liệu lịch sử và xử lý backfill theo HTTP request.

Ví dụ tạo scheduled trigger đọc lại cửa sổ 6 giờ, mỗi lần gom theo interval 5 phút:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path "gh:influxdata/downsampler/downsampler.py" \
  --trigger-spec "every:5m" \
  --trigger-arguments 'source_measurement=env_sensor,target_measurement=env_sensor_5m,interval=5min,window=6h,calculations=avg,specific_fields=temperature_c' \
  env_sensor_5m_downsample
```

Trong cấu hình này:

- **source_measurement** là nguồn raw.
- **target_measurement** là nơi ghi dữ liệu downsample.
- **interval** là độ dài mỗi bucket aggregate.
- **window** là phạm vi lịch sử của mỗi scheduled job.
- **calculations** chọn phép tổng hợp.
- **specific_fields** giới hạn field cần downsample.

**window=6h** làm mỗi job xem lại vùng lịch sử rộng hơn một bucket, tạo cơ hội bắt dữ liệu đến muộn. Chọn window theo lateness policy và lịch chạy; kiểm tra log của trigger để xác nhận đúng vùng dữ liệu được xử lý.

### 11.1 Backfill theo yêu cầu

Downsampler hỗ trợ trigger kiểu request để xử lý một giai đoạn lịch sử. HTTP request có thể chỉ định **backfill_start**, **backfill_end** và **batch_size**. Cách này phù hợp khi:

- Một thiết bị gửi bù dữ liệu của một ca/ngày trước đó.
- Hệ thống ingest ngừng hoạt động rồi được khôi phục.
- Công thức aggregate được sửa và cần tái tính một khoảng.
- Một khoảng bị bỏ sót do trigger lỗi.

Chia backfill thành các batch có ranh giới không chồng lấn, lưu thời gian bắt đầu/kết thúc và theo dõi số batch hoàn tất. Không chạy một backfill toàn lịch sử nếu chỉ một số cửa sổ bị ảnh hưởng.

### 11.2 Chú ý duplicate point trong InfluxDB 3 Core

InfluxDB 3 Core không đảm bảo giá trị ghi sau sẽ ghi đè xác định giá trị cũ khi hai point có cùng table, tag set và timestamp. Vì vậy không nên giả định rằng chạy Downsampler lần hai sẽ thay thế chắc chắn aggregate cũ tại cùng khóa. Thiết kế correction cần xem xét tính chất append-only hoặc quy trình rebuild riêng.

## 12. Ghi correction an toàn theo từng thế hệ

### 12.1 InfluxDB 1.x và 2.x

Trong InfluxDB 1.x/2.x, point được nhận diện theo measurement, tag set và timestamp. Khi ghi lại cùng point, field set được hợp nhất và giá trị field xung đột dùng giá trị ghi mới. Đây là cơ chế thuận tiện để cập nhật rollup nếu:

- Timestamp aggregate luôn giống nhau.
- Tag set giữ nguyên.
- Field key aggregate giữ nguyên.
- Lần tính lại đọc đủ dữ liệu nguồn.
- Không có field cũ cần xóa mà lần ghi mới không gửi lại.

Cơ chế hợp nhất không tự xóa field đã tồn tại nếu lần ghi sau bỏ field đó. Nếu schema aggregate thay đổi, cân nhắc xóa/rebuild đúng khoảng đích thay vì cho rằng write mới đã làm sạch mọi dữ liệu cũ.

### 12.2 InfluxDB 3 Core

Với InfluxDB 3 Core, duplicate point có cùng table, tag set và timestamp có thể hợp nhất field set nhưng giá trị xung đột không được đảm bảo theo thứ tự ghi. Vì vậy, không dùng ghi đè cùng khóa làm cơ chế sửa aggregate có yêu cầu tính đúng đắn nghiêm ngặt.

Một mẫu an toàn hơn là lưu **các phiên bản aggregate append-only**:

- Dùng timestamp của point đích làm **revision_time**, một timestamp duy nhất cho từng hàng revision trong cùng table/tag set.
- Lưu thời điểm thực tế bắt đầu/kết thúc tính lại trong field **calculated_at_ns** hoặc metadata của job.
- Lưu **window_start_ns** và **window_end_ns** thành field để chỉ ra bucket nguồn.
- Giữ **site**, **device_id** và các chiều cần thiết làm tag.
- Lưu **avg**, **sum**, **count**, **min**, **max** cùng mã lần tính nếu cần truy vết.
- Mỗi hàng aggregate cần một revision_time duy nhất trong cùng tag set. Một job có thể tạo nhiều bucket cho cùng site/device; nếu dùng cùng một timestamp tính toán cho mọi hàng, các bucket đó sẽ trùng khóa point và bị hợp nhất. Có thể cấp timestamp tăng đơn điệu theo từng hàng, đồng thời lưu calculated_at_ns thực tế thành field.

Ví dụ Line Protocol minh họa:

```text
env_sensor_5m_revision,site=hcm,device_id=s-01 window_start_ns=1796647200000000000i,window_end_ns=1796647500000000000i,calculated_at_ns=1796648220000000000i,avg_temperature_c=28.9167,sum_temperature_c=173.5,sample_count=6i,run_id="recalc-20261207-101800" 1796648220000000001
```

Ở đây timestamp cuối dòng là revision_time duy nhất của hàng; **calculated_at_ns** lưu thời điểm tính thực tế, còn **window_start_ns**/**window_end_ns** mô tả cửa sổ event-time đã tổng hợp. Với nhiều bucket của cùng site/device trong một lần chạy, cấp revision_time khác nhau cho từng hàng để tránh trùng khóa. Một lần correction khác ghi point mới với revision_time mới. Ứng dụng đọc phiên bản mới nhất cho mỗi tổ hợp window và tag, chẳng hạn bằng truy vấn chọn **ROW_NUMBER()** theo **window_start_ns**, site, device_id và sắp xếp revision_time giảm dần, hoặc bằng logic tương đương ở tầng ứng dụng.

Cách append-only làm tăng số record và cần chính sách retention cho revision history. Đổi lại, nó giữ được lịch sử correction và tránh phụ thuộc vào hành vi overwrite không xác định. Một phương án khác là dựng lại một table đích mới, xác minh đầy đủ rồi chuyển consumer sang table đó theo quy trình phát hành có kiểm soát.

### 12.3 Không dùng revision id làm tag một cách vô hạn

Có thể tạo tag **revision_id** để phân biệt mỗi lần chạy, nhưng tag mới liên tục làm tăng cardinality. Nếu dùng mô hình revision, hãy chọn khóa có chủ đích, giới hạn retention và kiểm tra chi phí index. Mô hình timestamp calculated_at duy nhất kết hợp window_start field thường diễn đạt rõ hơn quan hệ “một bucket có nhiều phiên bản tính”.

## 13. Backfill lịch sử có kiểm soát

Một job backfill cần khai báo rõ:

| Tham số | Ví dụ | Ý nghĩa |
|---|---|---|
| Source range start | 2026-12-07 00:00 UTC | Điểm bắt đầu đọc raw |
| Source range end | 2026-12-07 06:00 UTC | Cận trên loại trừ |
| Window | 5m | Kích thước aggregate |
| Dimensions | site, device_id | Các chiều nhóm |
| Formula | avg, sum, count | Các giá trị cần tính |
| Target | env_sensor_5m | Nơi nhận kết quả |
| Run ID | backfill-20261207-01 | Truy vết lần chạy |

### 13.1 Dùng khoảng nửa mở

Luôn dùng **[start, end)** cho batch liền kề:

```sql
-- Batch 1
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T06:00:00Z'

-- Batch 2
WHERE time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T12:00:00Z'
```

Point đúng tại 06:00 chỉ thuộc batch 2. Điều này giúp tránh bỏ sót hoặc đọc trùng ở ranh giới.

### 13.2 Tính lại cả cửa sổ bị cắt ở biên

Nếu range backfill bắt đầu lúc 10:02 trong khi bucket là 10:00–10:05, aggregate đầu tiên chỉ có một phần point. Muốn kết quả bucket đầy đủ, mở source range về đầu bucket 10:00. Tương tự, nếu end nằm giữa bucket, quyết định có chờ bucket đóng hay tính partial và gắn trạng thái provisional.

### 13.3 Không lấy raw data từ rollup cũ

Backfill cần đọc nguồn có độ phân giải đủ cao. Nếu đọc rollup đã cũ để tạo rollup mới, point muộn vốn không có trong rollup cũ sẽ vẫn bị thiếu. Với các aggregate không thể hợp nhất chính xác như median/percentile, đọc raw source là đặc biệt quan trọng.

## 14. Xác minh sau khi tính lại

Không đánh dấu correction thành công chỉ vì job trả exit code 0. Hãy kiểm tra:

1. **Coverage:** range nguồn thực tế có bao gồm cửa sổ và event time của point muộn không?
2. **Group identity:** site/device/host và các tag có được giữ nguyên không?
3. **Window key:** timestamp đại diện và window start có đúng origin/interval không?
4. **Sample count:** số mẫu sau correction có tăng đúng số point hợp lệ không?
5. **Aggregate values:** sum, count, min, max và avg có nhất quán không?
6. **Target behavior:** lần ghi mới cập nhật, tạo revision hay để lại record cũ?
7. **Downstream:** dashboard/API có chọn phiên bản mới nhất hoặc đúng rollup table không?
8. **Traceability:** có run ID, thời điểm chạy, source range và trạng thái không?

Ví dụ kiểm tra lại raw window bằng SQL trong InfluxDB 3:

```sql
SELECT
  site,
  device_id,
  COUNT(temperature_c) AS sample_count,
  SUM(temperature_c) AS sum_temperature_c,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:05:00Z'
GROUP BY site, device_id;
```

Đối chiếu nhóm **hcm/s-01** với rollup sau correction. Nếu raw count là 6 nhưng rollup vẫn là 5, pipeline có thể chưa quét lại range, lọc nhầm field hoặc chưa cập nhật consumer output.

## 15. Giám sát lateness và correction backlog

Nên theo dõi ít nhất các chỉ số:

| Metric vận hành | Câu hỏi |
|---|---|
| Arrival lag p50/p95/p99 | Phần lớn point đến trễ bao lâu? |
| Late point count | Có bao nhiêu point đến sau khi bucket đã được tính? |
| Beyond-watermark count | Có bao nhiêu point đến sau allowed lateness? |
| Recompute jobs queued/running/failed | Correction backlog đang tăng hay giảm? |
| Recompute duration | Tính lại một giờ/ngày dữ liệu mất bao lâu? |
| Recomputed window count | Có bao nhiêu bucket được sửa? |
| Raw-to-rollup count delta | Rollup có khớp số mẫu nguồn không? |
| Correction age | Bucket cũ nhất vẫn đang chờ sửa là khi nào? |

Tách lỗi ingest khỏi lỗi correction. Nếu raw point chưa vào database, chạy lại aggregate cũng không thể sửa kết quả. Nếu raw point đã có nhưng rollup cũ, cần điều tra scheduler, lookback và ghi đích.

## 16. Hiệu năng và vận hành an toàn

### 16.1 Tính lại đúng phần bị ảnh hưởng

Một point đến muộn trong một thiết bị không nên kích hoạt scan toàn database nếu aggregate được nhóm độc lập. Thu hẹp theo time range, measurement, site/device và field. Với backfill lớn, chia batch theo thời gian để kiểm soát bộ nhớ, thời lượng và retry.

### 16.2 Cân bằng lookback và chi phí

Lookback quá ngắn bỏ sót late points; lookback quá dài đọc lại nhiều dữ liệu không đổi. Dùng phân phối arrival lag và số correction thực tế để điều chỉnh. Có thể dùng lookback thường xuyên ngắn hơn và một job reconciliation thưa hơn cho dữ liệu rất muộn.

### 16.3 Retry có kiểm soát

Khi job thất bại một phần, ghi checkpoint cho batch hoàn tất. Retry batch lỗi với cùng source bounds và cùng công thức. Nếu destination không hỗ trợ overwrite xác định, dùng revision output hoặc rebuild strategy; không gửi lặp vô hạn cùng duplicate key rồi hy vọng bản mới nhất thắng.

### 16.4 Retention phải bao phủ cửa sổ sửa

Raw data phải còn tồn tại đủ lâu để tính lại. Nếu retention raw ngắn hơn allowed lateness cộng thời gian phát hiện, queue backlog và thời gian backfill, hệ thống có thể mất nguồn để sửa aggregate. Đảm bảo raw retention bao phủ SLA correction và khoảng dự phòng.

### 16.5 Đặt giới hạn cho backfill

Chạy backfill ngoài giờ cao điểm nếu nó cạnh tranh CPU, I/O và cache với truy vấn dashboard. Giới hạn số batch đồng thời, theo dõi thời lượng và tạm dừng khi tải vượt ngưỡng vận hành. Ưu tiên sửa khoảng gần đây trước nếu dashboard đang hiển thị sai.

## 17. Bài tập tự kiểm tra

### Bài A — Xác định event time

Một cảm biến lấy mẫu lúc 10:02:30 nhưng gửi lại lúc 10:17. Timestamp nào quyết định bucket 5 phút?

**Đáp án:** Event time 10:02:30. Arrival time dùng để đo lateness, không dùng thay timestamp sự kiện khi phân bucket.

### Bài B — Tính bucket bị ảnh hưởng

Window 5 phút, origin 00:00 UTC, point có event time 10:03:20. Bucket nào cần tính lại?

**Đáp án:** [10:00, 10:05). Nếu aggregate nhóm theo site/device, chỉ nhóm tag tương ứng cần cập nhật.

### Bài C — Phân biệt offset và lookback

Task chạy mỗi 5 phút, có offset 10 phút nhưng query chỉ đọc 5 phút gần nhất. Điều gì có thể xảy ra?

**Đáp án:** Task chờ 10 phút nhưng phạm vi query vẫn chỉ là một bucket theo cấu hình range. Point đến muộn hơn hoặc sau bucket đó vẫn bị bỏ sót. Cần mở rộng range/lookback để quét lại cửa sổ cũ.

### Bài D — Chọn RESAMPLE

CQ có GROUP BY time(5m), EVERY 5m và FOR 30m. FOR có ý nghĩa gì?

**Đáp án:** Mỗi lần CQ chạy sẽ xem lại khoảng lịch sử dài 30 phút; EVERY là tần suất chạy lại. FOR không phải độ dài bucket, vì bucket vẫn là 5 phút.

### Bài E — Trung bình có trọng số

Nhóm A có 100 mẫu trung bình 20°C, nhóm B có 10 mẫu trung bình 30°C. Tính trung bình toàn bộ mẫu.

**Đáp án:** (100 × 20 + 10 × 30) / 110 = 20.9091°C. Không lấy trung bình đơn giản 25°C.

### Bài F — InfluxDB 3 Core

Có nên dựa vào lần ghi sau để ghi đè aggregate cùng table/tag/timestamp trong InfluxDB 3 Core không?

**Đáp án:** Không. Tài liệu Core nêu overwrite duplicate point không deterministic. Dùng append-only revision hoặc rebuild-and-switch nếu cần correction có thể kiểm chứng.

### Bài G — Raw hay rollup?

Một point đến muộn không có trong rollup cũ. Nên tính lại từ nguồn nào?

**Đáp án:** Đọc raw data có độ phân giải đủ cao trong toàn bộ cửa sổ bị ảnh hưởng. Dùng rollup cũ sẽ tiếp tục bỏ thiếu point muộn.

## 18. Checklist thiết kế pipeline late-data

- [ ] Timestamp lưu trong point phản ánh event time.
- [ ] Có cách đo arrival lag bằng received_at hoặc metric tương đương.
- [ ] Xác định window width, origin, timezone và tag dimensions.
- [ ] Đã chọn allowed lateness dựa trên phân phối trễ thực tế.
- [ ] Đã phân biệt schedule offset với lookback/recompute range.
- [ ] Lookback bao phủ lateness, cửa sổ, chu kỳ job và biên an toàn.
- [ ] Query tính lại đọc raw data trong range nửa mở [start, end).
- [ ] Công thức, null policy và group key giống lần aggregate đầu.
- [ ] InfluxDB 1.x dùng RESAMPLE EVERY/FOR với coverage phù hợp.
- [ ] InfluxDB 2.x Task dùng offset và range chồng lấn đủ rộng.
- [ ] InfluxDB 3 Core không dựa vào overwrite duplicate point; đã có revision/rebuild strategy.
- [ ] Backfill có batch, checkpoint, retry và run ID.
- [ ] Raw retention đủ dài để phục vụ correction SLA.
- [ ] Sau correction đã đối chiếu count/sum/avg với nguồn.
- [ ] Có giám sát late-point count, beyond-watermark và correction backlog.

## 19. Kết luận

Dữ liệu đến muộn làm thay đổi kết quả của những cửa sổ đã được tổng hợp, dù timestamp sự kiện của point vẫn chính xác. Pipeline cần dùng event time để xác định bucket, arrival time để đo độ trễ và processing time để điều phối job. Từ allowed lateness và chu kỳ chạy, thiết kế offset cùng lookback đủ rộng để đọc lại toàn bộ cửa sổ bị ảnh hưởng. InfluxDB 1.x có CQ với RESAMPLE EVERY/FOR; InfluxDB 2.x dùng Flux Task với offset và range chồng lấn; InfluxDB 3 Core có Downsampler hỗ trợ scheduled processing và backfill. Đặc biệt, Core không bảo đảm overwrite duplicate point theo thứ tự ghi, nên correction nghiêm ngặt cần output append-only có phiên bản hoặc quy trình rebuild. Xác minh lại count, sum và aggregate từ raw data là bước cuối để chứng minh kết quả đã được sửa đúng.

### Tài liệu chính thức

- [InfluxDB 1.x — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/).
- [InfluxDB 1.x — Frequently asked questions: duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
- [InfluxDB 2.x — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/).
- [InfluxDB 2.x — Downsample data in an InfluxDB task](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/).
- [InfluxDB 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB 3 Core — Downsampler plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/downsampler/).
- [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
