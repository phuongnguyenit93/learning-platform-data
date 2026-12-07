# Chuỗi không đều, khoảng ngừng thiết bị và nội suy có kiểm soát

> **Chương:** Tính đúng đắn dữ liệu. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Bài này hướng dẫn nhận diện chuỗi thời gian lấy mẫu không đều, phân biệt dữ liệu đến trễ với thiết bị ngừng gửi, phát hiện khoảng trống và lựa chọn cách xử lý khoảng trống có kiểm soát. Trọng tâm là bảo toàn ý nghĩa của số đo: một giá trị được nội suy hoặc giữ từ lần trước phải được nhận diện là giá trị ước tính, không được nhầm với phép đo thực.

Một chuỗi sensor thường được kỳ vọng phát dữ liệu theo chu kỳ, nhưng thực tế có thể lệch lịch do jitter, mạng chập chờn, buffer của agent, thiết bị mất nguồn hoặc pipeline ingest bị nghẽn. Một dashboard có thể nối các điểm thành đường liên tục và khiến người xem tưởng dữ liệu đầy đủ, dù giữa hai điểm có khoảng trống dài. Nếu tự động điền 0, giữ giá trị trước vô thời hạn hoặc nội suy qua cả một lần mất kết nối, hệ thống có thể biến thiếu dữ liệu thành một sự thật giả.

Cách xử lý đúng bắt đầu từ câu hỏi: **nguồn dữ liệu được kỳ vọng gửi khi nào, và khoảng trống có thể được giải thích bằng điều gì?** Chỉ sau khi hiểu lịch lấy mẫu, độ trễ cho phép, loại tín hiệu và mục đích phân tích mới quyết định giữ NULL, LOCF, nội suy tuyến tính hay đánh dấu thiết bị stale/offline.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt sampling interval, jitter, missing sample, late arrival và downtime.
2. Đo khoảng cách giữa hai timestamp liên tiếp theo từng thiết bị.
3. Xác định thiết bị có dấu hiệu ngừng gửi dựa trên lịch lấy mẫu và ngưỡng trễ.
4. Phân biệt thời điểm sự kiện/đo đạc với thời điểm dữ liệu đến hệ thống.
5. Chọn giữa giữ NULL, LOCF, nội suy tuyến tính và điền 0 theo ý nghĩa của metric.
6. Dùng gap-fill theo bucket trong InfluxDB 3 SQL và hiểu giới hạn của InfluxQL/Flux ở các thế hệ trước.
7. Đặt maximum-gap policy để không nội suy xuyên qua một khoảng mất dữ liệu dài.
8. Giữ provenance hoặc quality flag để phân biệt số đo thật và giá trị ước tính.
9. Kiểm thử kết quả bằng chuỗi dữ liệu có khoảng trống, sampling không đều và thiết bị mất kết nối.

## 2. Mô hình thời gian: lịch lấy mẫu và khoảng trống

### 2.1. Sampling interval là kỳ vọng, không phải cam kết tuyệt đối

Giả sử cảm biến nhiệt độ được cấu hình gửi một mẫu mỗi 60 giây. Ta gọi:

- `Δ`: sampling interval kỳ vọng, ví dụ 60 giây.
- `t_i`: timestamp của mẫu thứ i.
- `g_i = t_i - t_(i-1)`: khoảng cách thực giữa hai mẫu liên tiếp.
- `ε`: dung sai cho jitter và độ trễ chấp nhận được.

Nếu `g_i` gần `Δ`, chuỗi đang theo nhịp dự kiến. Nếu `g_i` lớn hơn `Δ + ε`, có thể đã mất một hoặc nhiều mẫu. Nếu `g_i` rất lớn, cần điều tra thiết bị, mạng hoặc pipeline ingest.

Ví dụ sampling mỗi 5 phút, dung sai 30 giây:

| Timestamp | Khoảng cách từ mẫu trước | Diễn giải |
| --- | ---: | --- |
| 10:00:00 | — | Mốc đầu |
| 10:05:08 | 308 giây | Lệch 8 giây, vẫn trong dung sai |
| 10:10:24 | 316 giây | Lệch 16 giây, vẫn trong dung sai |
| 10:20:10 | 586 giây | Thiếu hoặc trễ khoảng một mẫu |
| 10:35:00 | 890 giây | Khoảng trống dài, cần điều tra |

Không nên yêu cầu timestamp phải cách nhau chính xác 300 giây nếu thiết bị, mạng và agent có jitter. Hãy định nghĩa dung sai theo khả năng thực tế của nguồn, đồng thời giữ nguyên timestamp gốc để phục vụ phân tích.

### 2.2. Jitter không giống mất dữ liệu

Jitter là dao động nhỏ quanh lịch lấy mẫu. Ví dụ các khoảng 298, 303, 307 giây có thể là bình thường với chu kỳ 5 phút. Missing sample là một hoặc nhiều lần lấy mẫu dự kiến không xuất hiện. Một khoảng cách 900 giây trong chuỗi 5 phút có thể cho thấy hai lần đo bị thiếu, nhưng chỉ khi nguồn thực sự được kỳ vọng gửi đều đặn.

Đừng dùng một ngưỡng cố định cho mọi thiết bị. Một bộ đo công nghiệp gửi mỗi giây, một sensor môi trường gửi mỗi 10 phút và một nguồn event-driven không có cùng tiêu chuẩn về “im lặng”.

### 2.3. Chuỗi periodic và chuỗi event-driven

| Loại dữ liệu | Đặc điểm | Có thể kết luận offline từ im lặng? |
| --- | --- | --- |
| Periodic telemetry | Gửi theo chu kỳ đã cấu hình | Có thể đánh dấu stale khi vượt ngưỡng, sau khi tính grace period |
| Heartbeat | Gửi thông điệp sống định kỳ | Thường phù hợp để phát hiện mất liên lạc |
| Event-driven | Chỉ ghi khi có sự kiện hoặc thay đổi | Không; không có event có thể là trạng thái bình thường |
| On-change state | Chỉ ghi khi giá trị thay đổi | Không thể suy ra downtime chỉ từ khoảng trống |
| Batch upload | Thu thập cục bộ rồi gửi theo lô | Phải tính độ trễ và thời điểm event riêng |

Nếu thiết bị chỉ gửi khi cửa đổi trạng thái, 8 giờ không có bản ghi không có nghĩa thiết bị offline. Muốn phát hiện offline, cần heartbeat hoặc một tín hiệu liveness có lịch gửi xác định.

### 2.4. Missing, zero và NULL là ba ý nghĩa khác nhau

- **Zero** là một giá trị đo hoặc kết quả nghiệp vụ có nghĩa bằng 0.
- **NULL** là không có giá trị được quan sát hoặc không thể xác định.
- **Missing row** là không có bản ghi nào trong bucket/thời điểm đó.

Nhiệt độ 0°C không giống sensor không gửi dữ liệu. CPU utilization 0% có thể là số đo thật; NULL có thể là agent ngừng gửi. Với metric đếm sự kiện, một bucket không có event có thể được diễn giải là 0 nếu nguồn event và phạm vi thu thập đều hoạt động bình thường. Nhưng nếu pipeline ingest mất kết nối, cùng bucket trống phải được đánh dấu unknown chứ không phải zero.

### 2.5. Event time và arrival/ingest time

Timestamp trong chuỗi thường đại diện cho thời điểm đo hoặc thời điểm sự kiện xảy ra. Dữ liệu có thể đến server muộn hơn vì buffer, retry, batch upload hoặc mạng gián đoạn.

Ví dụ:

| Event time | Arrival time | Độ trễ |
| --- | --- | ---: |
| 10:00 | 10:00:02 | 2 giây |
| 10:05 | 10:05:04 | 4 giây |
| 10:10 | 10:18:00 | 8 phút |

Mẫu 10:10 đến muộn không nhất thiết là thiết bị ngừng đo trong 8 phút; có thể agent đã lưu buffer rồi gửi bù. Khi đánh giá freshness, cần phân biệt:

- **Event-time gap:** khoảng cách giữa timestamp đo/sự kiện.
- **Arrival delay:** thời gian từ event time tới khi hệ thống nhận dữ liệu.
- **Ingest pipeline lag:** thời gian dữ liệu chờ trong agent, gateway, queue hoặc dịch vụ ghi.

Nếu chỉ lưu timestamp event mà không có thông tin arrival/ingest hoặc metrics theo dõi pipeline, khó phân biệt thiết bị im lặng với dữ liệu bị kẹt trên đường truyền. Với hệ thống cần điều tra sự cố, nên thu thập thêm thời điểm nhận dữ liệu ở lớp ingest hoặc một metric về queue/agent lag.

## 3. Phát hiện khoảng trống trong chuỗi

### 3.1. Đo khoảng cách giữa hai mẫu liên tiếp

Trong InfluxDB 3 SQL, có thể dùng window function `LAG(time)` để lấy timestamp trước theo từng thiết bị:

~~~sql
WITH ordered AS (
    SELECT
        time,
        device_id,
        temp_c,
        LAG(time) OVER (
            PARTITION BY device_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
    WHERE
        time >= '2025-01-01T10:00:00Z'
        AND time < '2025-01-01T12:00:00Z'
)
SELECT
    time,
    device_id,
    previous_time,
    to_unixtime(time) - to_unixtime(previous_time) AS gap_seconds
FROM ordered
WHERE previous_time IS NOT NULL
ORDER BY device_id, time;
~~~

Mỗi hàng cho biết khoảng cách thời gian tới lần đo trước của cùng device. Nếu sampling interval kỳ vọng là 300 giây, các khoảng gần 300 giây là bình thường; khoảng 900 giây cần được xem xét.

Điều kiện thời gian trong CTE có thể làm mất mẫu ngay trước đầu cửa sổ. Nếu cần đo gap của hàng đầu tiên trong khoảng hiển thị, hãy lấy thêm lookback trước mốc bắt đầu, tính LAG trên dữ liệu mở rộng rồi mới lọc kết quả hiển thị.

### 3.2. Xác định gap vượt dung sai

Giả sử chu kỳ là 5 phút và dung sai là 60 giây. Có thể lọc những khoảng cách lớn hơn 360 giây:

~~~sql
WITH ordered AS (
    SELECT
        time,
        device_id,
        LAG(time) OVER (
            PARTITION BY device_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
    WHERE
        time >= '2025-01-01T10:00:00Z'
        AND time < '2025-01-01T12:00:00Z'
)
SELECT
    device_id,
    previous_time,
    time AS current_time,
    to_unixtime(time) - to_unixtime(previous_time) AS gap_seconds
FROM ordered
WHERE previous_time IS NOT NULL
  AND to_unixtime(time) - to_unixtime(previous_time) > 360
ORDER BY device_id, current_time;
~~~

Ngưỡng 360 giây chỉ là ví dụ: 300 giây chu kỳ cộng 60 giây dung sai. Với sampling không đều theo lịch hoặc có lịch bảo trì, nên dùng cấu hình riêng theo device/group thay vì hard-code một ngưỡng chung.

### 3.3. Ước lượng số mẫu có thể bị thiếu

Với nguồn periodic có chu kỳ ổn định, nếu khoảng cách giữa hai mẫu xấp xỉ bội số của `Δ`, có thể ước lượng số lần gửi bị thiếu:

\[
\text{missing estimate} \approx \max(0,\operatorname{round}(g/\Delta)-1)
\]

Ví dụ `Δ = 300s`:

| Gap thực tế | Số chu kỳ dự kiến | Số mẫu có thể thiếu |
| ---: | ---: | ---: |
| 300 giây | 1 | 0 |
| 600 giây | 2 | 1 |
| 900 giây | 3 | 2 |
| 1.200 giây | 4 | 3 |

Đây chỉ là ước lượng khi timestamp được tạo theo lịch ổn định. Với jitter lớn, clock drift, event-driven data hoặc batch upload, không thể suy ra chính xác số mẫu thiếu chỉ bằng phép chia gap cho interval.

### 3.4. Kiểm tra lần cuối thiết bị gửi dữ liệu

Một truy vấn tổng hợp có thể phát hiện thiết bị lâu chưa có mẫu:

~~~sql
SELECT
    device_id,
    MAX(time) AS last_seen,
    to_unixtime(now()) - to_unixtime(MAX(time)) AS silence_seconds
FROM temperature
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY device_id
ORDER BY silence_seconds DESC;
~~~

Đặt ngưỡng stale theo chu kỳ và grace period. Ví dụ thiết bị gửi mỗi 5 phút, grace period 2 phút thì có thể đánh dấu stale khi đã quá 7 phút kể từ lần quan sát cuối, nếu dữ liệu event-time được cập nhật kịp thời.

Truy vấn này chỉ trả về device có ít nhất một hàng trong 24 giờ được lọc. Nếu một thiết bị chưa từng gửi dữ liệu trong khoảng đó, nó không xuất hiện trong kết quả. Muốn phát hiện cả thiết bị hoàn toàn không có hàng, cần đối chiếu với danh sách inventory/thiết bị được kỳ vọng hoạt động, sau đó LEFT JOIN hoặc kiểm tra ở lớp quản lý thiết bị.

### 3.5. Phân biệt device downtime và ingest outage

Một khoảng trống ở một device chưa đủ để kết luận chính thiết bị hỏng. Hãy đối chiếu nhiều tín hiệu:

| Quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| Một device mất mẫu, các device cùng gateway vẫn bình thường | Device hoặc kết nối riêng của device |
| Nhiều device sau cùng gateway cùng mất mẫu | Gateway, mạng hoặc agent |
| Tất cả nguồn cùng ngừng cập nhật | Ingest service, queue, database hoặc network chung |
| Event-time cũ nhưng dữ liệu đến dồn thành lô | Buffer/retry hoặc pipeline lag |
| Heartbeat còn đều nhưng metric chính mất | Plugin/input metric, quyền truy cập hoặc lỗi thu thập riêng |
| Không có heartbeat lẫn metric | Mất kết nối hoặc thiết bị dừng, cần xác minh thêm |

Nên dùng trạng thái “suspected stale/offline” trước khi có bằng chứng đủ mạnh. Alert có thể phân biệt warning do quá hạn một chu kỳ và critical khi vượt thời gian outage dài hơn.

### 3.6. Chờ grace period cho dữ liệu đến trễ

Nếu agent có thể buffer 3 phút, alert offline ngay khi quá chu kỳ 5 phút sẽ tạo cảnh báo giả. Đặt grace period theo độ trễ thực tế và dùng watermark/late-arrival window trong quy trình phân tích:

1. Mẫu chưa tới hạn: bình thường.
2. Vượt cadence nhưng còn trong grace period: pending/late.
3. Vượt cadence + grace period: suspected missing/stale.
4. Dữ liệu tới bù: cập nhật lại phân loại và các aggregate/bucket liên quan.

Một dashboard near-real-time có thể hiển thị trạng thái tạm thời; báo cáo đã chốt cần có quy tắc xử lý late data rõ ràng để số liệu không thay đổi bất ngờ mà không có dấu vết.


## 4. Chọn cách xử lý khoảng trống

### 4.1. Bắt đầu bằng việc giữ nguyên khoảng trống

Không phải mọi gap đều cần được lấp. Nếu mục tiêu là kiểm tra độ tin cậy của sensor, NULL hoặc bucket rỗng chính là thông tin quan trọng. Nếu mục tiêu là tính toán trên lưới thời gian cố định, có thể cần một hàng cho mỗi bucket nhưng vẫn giữ giá trị NULL.

Hãy tách hai thao tác:

1. **Gap generation:** tạo hàng đại diện cho những bucket không có dữ liệu.
2. **Gap filling:** thay giá trị NULL trong những hàng đó bằng một giá trị ước tính hoặc giá trị giữ từ lần trước.

Tạo hàng không đồng nghĩa với có thêm phép đo. Điền giá trị không đồng nghĩa với khôi phục được dữ liệu đã mất.

### 4.2. Bảng chọn phương pháp

| Phương pháp | Cách làm | Phù hợp khi | Rủi ro chính |
| --- | --- | --- | --- |
| Giữ NULL | Không điền giá trị | Phân tích chất lượng dữ liệu, alert, khoảng outage | Biểu đồ có đoạn đứt; một số phép tính bỏ qua NULL |
| LOCF (last observation carried forward) | Giữ giá trị quan sát gần nhất cho bucket sau | Trạng thái dạng bậc, cấu hình hoặc biến đổi chậm có giả định giữ nguyên | Kéo dài giá trị cũ qua lúc thiết bị đã ngừng hoạt động |
| Nội suy tuyến tính | Ước lượng điểm giữa hai quan sát bằng đường thẳng | Đại lượng liên tục, biến đổi tương đối mượt và gap ngắn | Tạo giá trị không từng được đo; làm phẳng spike hoặc transition |
| Điền 0 | Gán zero cho bucket trống | Số event/count khi bucket không có event thực sự có nghĩa là 0 | Biến mất dữ liệu thành số đo 0 |
| Nearest observation | Chọn mẫu gần nhất theo quy tắc khoảng cách | Một số tác vụ hiển thị hoặc phân loại có quy tắc rõ ràng | Có thể chọn mẫu quá xa hoặc gây thiên lệch về phía trước/sau |

Không có phương pháp nào đúng cho mọi field. Cùng một thiết bị có thể cần LOCF cho trạng thái bật/tắt, nội suy tuyến tính cho nhiệt độ và giữ NULL cho heartbeat.

### 4.3. LOCF: giữ giá trị quan sát gần nhất

LOCF giả định giá trị vẫn giữ nguyên cho tới lần quan sát tiếp theo. Ví dụ trạng thái van chỉ đổi khi có event; giữa hai event, trạng thái trước đó có thể tiếp tục có hiệu lực.

LOCF có thể phù hợp cho:
- Trạng thái bật/tắt hoặc mode vận hành nếu nguồn chỉ ghi khi state thay đổi.
- Giá trị cấu hình ít thay đổi.
- Một số gauge có đặc tính giữ mẫu và có maximum age được quy định.

LOCF không phù hợp nếu:
- Thiết bị có thể thay đổi liên tục giữa hai lần lấy mẫu.
- Bucket trống thực chất là thiết bị offline.
- Giá trị cũ có thể nguy hiểm nếu được hiểu là hiện tại, ví dụ áp suất hoặc nhiệt độ của thiết bị đã mất liên lạc.
- Dùng cho heartbeat để làm cho dashboard trông như thiết bị vẫn sống.

Luôn giới hạn tuổi của giá trị được giữ. Ví dụ chỉ giữ giá trị trước trong tối đa hai chu kỳ lấy mẫu; nếu vượt quá, trả NULL và đánh dấu stale. Nếu công cụ gap-fill không có tham số max-age, thực hiện giới hạn bằng logic query bổ sung hoặc ở lớp xử lý sau query.

### 4.4. Nội suy tuyến tính

Với hai quan sát `(t_0, v_0)` và `(t_1, v_1)`, giá trị ước tính tại `t` nằm giữa hai mốc là:

\[
v(t)=v_0+(v_1-v_0)\frac{t-t_0}{t_1-t_0}
\]

Ví dụ cảm biến ghi 22°C lúc 10:10 và 25°C lúc 10:25. Nếu tạo bucket 5 phút, các giá trị nội suy là:

| Bucket | Giá trị | Nguồn |
| --- | ---: | --- |
| 10:10 | 22°C | Quan sát thực |
| 10:15 | 23°C | Nội suy |
| 10:20 | 24°C | Nội suy |
| 10:25 | 25°C | Quan sát thực |

Phương pháp này giả định biến đổi gần tuyến tính giữa hai điểm. Không dùng cho:
- Trạng thái phân loại như healthy/critical hoặc open/closed.
- Số request, số lỗi, số giao dịch.
- Counter tích lũy.
- Event rời rạc hoặc metric có spike ngắn mà nội suy sẽ che mất.
- Khoảng outage dài hoặc có khả năng xảy ra transition không được quan sát.

Nội suy không phải dự báo. Nó chỉ ước lượng giá trị ở giữa hai quan sát đã biết; không được ngoại suy trước điểm đầu hoặc sau điểm cuối như thể đã có dữ liệu.

### 4.5. Khi nào điền 0?

Điền 0 chỉ đúng khi định nghĩa metric cho biết bucket không có event tương đương số lượng event bằng 0, và pipeline ingest/nguồn được xác nhận hoạt động trong bucket đó.

Ví dụ:
- Số lần gửi email thành công mỗi phút: bucket không có event nhưng hệ thống thu thập event vẫn hoạt động có thể là 0.
- Nhiệt độ: không có mẫu không có nghĩa nhiệt độ 0°C.
- Request counter không cập nhật: không có mẫu không có nghĩa không có request.
- Heartbeat mất: không có record là tín hiệu cần điều tra, không phải heartbeat count 0 để làm trơn biểu đồ.

Nếu không chứng minh được rằng nguồn vẫn hoạt động, để NULL/unknown thay vì điền 0.

### 4.6. Đặt maximum-gap policy

Nội suy qua một gap ngắn có thể hợp lý; nội suy qua outage dài thường tạo ra dữ liệu giả. Đặt ngưỡng dựa trên chu kỳ và đặc tính vật lý:

- `Δ` là cadence dự kiến.
- `max_gap` là khoảng cách lớn nhất giữa hai quan sát mà nghiệp vụ chấp nhận nội suy.
- Với cadence 5 phút, có thể thử `max_gap = 10 phút` nếu chấp nhận tối đa một mẫu bị thiếu.
- Nếu khoảng cách hai quan sát là 15 phút, giữ gap là NULL hoặc đánh dấu outage; không nội suy xuyên qua hai mẫu liên tiếp bị thiếu.

Đây là chính sách ví dụ, không phải mặc định của InfluxDB. Cần kiểm tra với domain owner và SLO. Các hàm gap-fill trong SQL được mô tả bên dưới không cung cấp tham số maximum-gap trong chữ ký; phải áp dụng giới hạn này ở bước kiểm tra gap, chia đoạn liên tục hoặc lớp xử lý sau truy vấn.

### 4.7. Không dùng một chuỗi đã điền làm nguồn sự thật duy nhất

Giữ dữ liệu raw không sửa đổi. Nếu cần lưu kết quả resample/interpolate:
- Ghi vào measurement/bảng dẫn xuất riêng hoặc pipeline có thể tái tạo.
- Giữ cột/cờ thể hiện bucket có quan sát thực hay là ước tính.
- Lưu phương pháp (LOCF/linear/zero), cadence và ngưỡng max-gap đã dùng.
- Giữ số mẫu gốc hoặc sample count trong bucket.
- Có thể tái tính kết quả khi dữ liệu đến trễ hoặc quy tắc nội suy thay đổi.

Một báo cáo có giá trị 23°C cần cho người dùng biết đó là phép đo thực hay giá trị nội suy từ 22°C và 25°C.

## 5. Gap-fill trong InfluxDB 3 SQL

### 5.1. date_bin_gapfill() tạo bucket rỗng

InfluxDB 3 SQL cung cấp `date_bin_gapfill(interval, time)` để gom dữ liệu theo cửa sổ thời gian và chèn hàng cho bucket không có dữ liệu. Các cột trong GROUP BY được điền giá trị nhóm; các cột aggregate ở bucket rỗng nhận NULL.

Ví dụ cơ bản:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    AVG(temp_c) AS avg_temp
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket;
~~~

Nếu device có quan sát ở 10:10 và 10:25 nhưng không có row trong bucket 10:15, 10:20, gap-fill tạo các bucket đó với aggregate NULL. Nó tạo lưới thời gian để phân tích; không phục hồi phép đo đã mất.

`date_bin_gapfill()` yêu cầu có cả lower và upper time bounds trong WHERE. Interval hỗ trợ các đơn vị từ nanosecond đến week; các interval tháng, năm và thế kỷ hiện không được hỗ trợ trong hàm này. Mốc căn bucket mặc định dựa trên Unix epoch; có thể chỉ định origin khi cần ranh giới khác.

### 5.2. Nội suy tuyến tính bằng interpolate()

Với cùng dataset:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    interpolate(AVG(temp_c)) AS temp_c_estimated,
    COUNT(temp_c) AS sample_count
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket;
~~~

`interpolate(AVG(temp_c))` nội suy các bucket NULL ở giữa những bucket có giá trị aggregate. Biểu thức truyền vào interpolate phải là aggregate function. `COUNT(temp_c)` được giữ riêng để cho biết bucket có dữ liệu đầu vào hay không; hàng gap được tạo bởi gap-fill có aggregate NULL, nên sample_count giúp nhận diện bucket không có mẫu gốc.

Ví dụ cho device th-01:

| bucket | temp_c_estimated | sample_count | Diễn giải |
| --- | ---: | ---: | --- |
| 10:00 | 20.0 | 1 | Quan sát |
| 10:05 | 21.0 | 1 | Quan sát |
| 10:10 | 22.0 | 1 | Quan sát |
| 10:15 | 23.0 | NULL | Nội suy |
| 10:20 | 24.0 | NULL | Nội suy |
| 10:25 | 25.0 | 1 | Quan sát |
| 10:30 | 26.0 | 1 | Quan sát |

Giá trị 23°C và 24°C là estimates, không phải sensor đã gửi. Không xóa thông tin sample_count khi đưa kết quả lên dashboard hoặc lưu thành dữ liệu dẫn xuất.

### 5.3. LOCF bằng locf()

Nếu biến có semantics giữ nguyên giữa các lần cập nhật, có thể dùng:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    locf(AVG(temp_c)) AS temp_c_carried,
    COUNT(temp_c) AS sample_count
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket;
~~~

Với device th-01, bucket 10:15 và 10:20 sẽ mang giá trị 22°C từ bucket 10:10. Đây là cách biểu diễn giả định “giá trị cuối cùng vẫn có hiệu lực”, không phải phép đo mới.

Không dùng LOCF vô hạn. Nếu 10:25 và 10:30 đều không có mẫu do thiết bị mất nguồn, việc giữ 22°C qua toàn bộ outage khiến biểu đồ đánh lừa người vận hành. Hãy giữ sample_count/quality flag và áp dụng max-age.

### 5.4. Interpolate và LOCF tạo hai cách diễn giải khác nhau

| Bucket | Quan sát thực | interpolate | locf |
| --- | ---: | ---: | ---: |
| 10:10 | 22 | 22 | 22 |
| 10:15 | NULL | 23 | 22 |
| 10:20 | NULL | 24 | 22 |
| 10:25 | 25 | 25 | 25 |

Không chọn phương pháp vì đường biểu đồ nhìn mượt hơn. Chọn theo semantics của tín hiệu:
- Biến liên tục, gap ngắn và giả định biến đổi tuyến tính hợp lý: cân nhắc interpolate.
- Trạng thái dạng bậc hoặc giá trị được giữ cho đến khi có cập nhật: cân nhắc LOCF.
- Gap có thể là downtime, dữ liệu dùng cho alert/SLA hoặc giả định không đủ chắc chắn: giữ NULL và đánh dấu stale.
- Count/event: chỉ điền 0 khi absence thực sự có nghĩa zero và nguồn vẫn hoạt động.

### 5.5. Gap-fill không tự đặt maximum-gap

Cú pháp `date_bin_gapfill`, `interpolate` và `locf` không có tham số max-gap trong tài liệu SQL được tham chiếu. Nếu query có khoảng thời gian dài giữa hai quan sát, nội suy có thể lấp các bucket ở giữa. Vì vậy:

1. Chạy kiểm tra gap theo từng device trước hoặc song song với query gap-fill.
2. Xác định khoảng cách giữa hai quan sát thực, không chỉ nhìn giá trị đã fill.
3. Chỉ chấp nhận đoạn có gap không vượt max-gap đã phê duyệt.
4. Để NULL hoặc gắn cờ outage cho bucket thuộc gap quá dài.
5. Không dùng giá trị đã fill để thay thế dữ liệu raw hoặc làm bằng chứng uptime.

Nếu cần thực thi max-gap tự động, hãy tách các đoạn liên tục theo ranh giới gap hợp lệ hoặc dùng lớp xử lý sau query để mask những bucket không đủ điều kiện. Kiểm thử logic với gap ngay dưới, đúng bằng và vượt ngưỡng.


## 6. Xử lý khoảng trống theo InfluxQL và Flux

### 6.1. InfluxQL: GROUP BY time() và fill()

Trong InfluxQL của InfluxDB 1.x, có thể gom kết quả theo time interval và chọn cách biểu diễn bucket không có dữ liệu:

~~~sql
SELECT MEAN("temp_c")
FROM "temperature"
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY time(5m), "device_id" fill(null);
~~~

Các lựa chọn phổ biến:

| fill option | Hành vi |
| --- | --- |
| `fill(null)` | Giữ NULL và timestamp bucket |
| `fill(none)` | Không trả bucket rỗng |
| `fill(previous)` | Lấy giá trị aggregate của bucket trước |
| `fill(linear)` | Nội suy tuyến tính giữa các bucket có giá trị |
| `fill(0)` hoặc số khác | Điền giá trị số được chỉ định |

Ví dụ LOCF:

~~~sql
SELECT MEAN("temp_c")
FROM "temperature"
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY time(5m), "device_id" fill(previous);
~~~

Ví dụ nội suy:

~~~sql
SELECT MEAN("temp_c")
FROM "temperature"
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY time(5m), "device_id" fill(linear);
~~~

`fill()` phải nằm ở cuối GROUP BY. Với InfluxQL 1.x, fill không tạo kết quả nếu toàn bộ time range không có điểm nào; `fill(previous)` cũng không lấy giá trị nằm ngoài query time range. `fill(linear)` cần có giá trị bao quanh ở cả trước và sau trong phạm vi truy vấn. Nếu rút ngắn WHERE làm mất một đầu mút, bucket có thể vẫn NULL.

InfluxDB 3 Core InfluxQL cũng có `fill()` trong GROUP BY time với các lựa chọn null, none, previous, linear và numeric literal. Tuy nhiên, hãy kiểm tra đúng engine/edition và không suy luận rằng mọi hành vi legacy hoặc mọi cú pháp InfluxQL đều giống nhau.

### 6.2. Flux trong InfluxDB OSS 2.x: fill() chỉ thay NULL ở hàng đã có

Trong Flux, `fill()` có thể dùng giá trị trước hoặc một giá trị cố định:

~~~flux
data
    |> fill(usePrevious: true)
~~~

Hoặc:

~~~flux
data
    |> fill(value: 0.0)
~~~

Điểm khác biệt quan trọng: `fill()` của Flux chỉ thay NULL trong những hàng đã tồn tại. Nó không tự tạo các hàng cho time windows hoàn toàn trống. Vì vậy, nếu `aggregateWindow()` hoặc pipeline trước đó không phát ra hàng cho bucket không có dữ liệu, chỉ thêm `fill(usePrevious: true)` sẽ không tự tạo bucket bị thiếu.

Trước khi điền, cần kiểm tra stream có thật sự có hàng với giá trị NULL hay không. Không nhầm “thay NULL” với “tạo time grid đầy đủ”. Nếu cần một lưới thời gian đầy đủ trong Flux, phải thiết kế bước tạo bucket/stream thời gian hoặc xử lý gap ở lớp phù hợp; đừng kỳ vọng `fill()` tự làm việc đó.

### 6.3. So sánh theo thế hệ

| Thế hệ | Ngôn ngữ/cơ chế | Điền bucket trống | Lưu ý |
| --- | --- | --- | --- |
| InfluxDB 1.x | InfluxQL `GROUP BY time() fill(...)` | Có thể trả null, previous, linear, none hoặc số | Linear cần hai đầu mút trong query range; không có điểm nào trong range thì fill không tự tạo dữ liệu |
| InfluxDB 2.x | Flux `fill()` | Chỉ thay NULL trong hàng hiện có | Không tự sinh hàng cho time windows hoàn toàn trống |
| InfluxDB 3 Core SQL | `date_bin_gapfill()` + `interpolate()` hoặc `locf()` | Tạo hàng bucket rỗng rồi điền aggregate NULL | Cần time bounds; interpolate/locf nhận aggregate expression |
| InfluxDB 3 InfluxQL | `GROUP BY time() fill(...)` | Có các fill options theo tài liệu InfluxQL 3 Core | Xác minh hỗ trợ trên edition/release cụ thể |

Không chuyển nguyên xi query gap-fill giữa InfluxQL, Flux và SQL. Mỗi ngôn ngữ có mô hình bucket, NULL và fill khác nhau.

## 7. Chính sách chất lượng dữ liệu cho vận hành

### 7.1. Đặt cadence và grace period theo từng nguồn

Với mỗi device hoặc loại sensor, ghi rõ:
- Sampling interval dự kiến.
- Jitter/tolerance bình thường.
- Grace period cho dữ liệu đến trễ.
- Ngưỡng stale và ngưỡng outage.
- Có heartbeat hay chỉ gửi khi thay đổi.
- Tín hiệu có được phép LOCF/interpolate không.
- Maximum gap được phép ước tính.

Ví dụ chính sách cho sensor nhiệt độ mỗi 5 phút:

| Quy tắc | Giá trị minh họa | Ý nghĩa |
| --- | ---: | --- |
| Cadence | 5 phút | Kỳ vọng một mẫu mỗi 300 giây |
| Jitter tolerance | 30 giây | Không cảnh báo cho lệch nhỏ |
| Late-arrival grace | 2 phút | Chờ agent/network gửi bù |
| Stale threshold | 7 phút | Cadence + grace đã vượt |
| Max interpolation gap | 10 phút | Chỉ chấp nhận tối đa một bucket thiếu |
| Outage threshold | 20 phút | Chuyển mức cảnh báo cao hơn |

Các giá trị này chỉ minh họa cách thiết kế. Nguồn công nghiệp, mạng vệ tinh hoặc thiết bị chạy pin có thể cần lịch và ngưỡng khác.

### 7.2. Trạng thái chất lượng nên tách khỏi giá trị đo

Một giá trị số không thể tự nói rằng nó là observed hay estimated. Hãy giữ thông tin chất lượng riêng, ví dụ:

| Quality | Ý nghĩa | Có nên dùng làm số đo thực? |
| --- | --- | --- |
| observed | Có mẫu gốc trong bucket | Có |
| interpolated | Ước tính từ hai bucket quan sát | Chỉ cho phân tích cho phép ước tính |
| carried_forward | Lấy giá trị từ bucket trước | Chỉ khi semantics giữ mẫu hợp lệ |
| missing | Không có mẫu trong bucket | Không |
| stale | Quá hạn so với cadence/grace | Không nên xem là hiện tại |
| late | Mẫu đến sau thời điểm kỳ vọng | Có thể là dữ liệu thật, nhưng cần cập nhật báo cáo |
| invalid | Mẫu bị loại do kiểm tra chất lượng | Không |

Có thể trả `sample_count`, `is_estimated`, `quality` hoặc `source_time` cùng giá trị trong bảng dẫn xuất. Nếu lưu vào InfluxDB, giữ field type ổn định; không ghi cùng một field lúc là boolean, lúc là string. Tránh dùng tag cardinality cao như timestamp hoặc request ID để mã hóa từng mẫu.

### 7.3. Giữ dữ liệu raw và dữ liệu dẫn xuất riêng biệt

Không ghi đè các điểm gốc bằng giá trị nội suy. Một thiết kế có thể có:
- Measurement raw chứa các quan sát thực.
- Query/view hoặc measurement derived chứa bucket đã resample.
- Metadata mô tả thuật toán, cadence, max-gap và thời điểm tính.
- Quality flag để người dùng biết giá trị nào là estimate.

Nếu dữ liệu đến trễ, có thể tái tính các bucket dẫn xuất bị ảnh hưởng. Nếu chỉ lưu chuỗi đã fill mà bỏ raw, sẽ khó khôi phục nguồn gốc và kiểm tra sai lệch.

### 7.4. Dữ liệu đến muộn và cập nhật lại kết quả

Khi một điểm 10:15 đến muộn lúc 10:27, bucket 10:15 trước đó có thể đã được nội suy từ 10:10 và 10:20. Sau khi điểm thật đến, giá trị ước tính phải được thay bằng quan sát thật và các bucket lân cận có thể cần tính lại.

Vì vậy, với báo cáo có yêu cầu độ chính xác:
1. Xác định lateness window.
2. Đánh dấu kết quả trong cửa sổ đó là provisional.
3. Cho phép cập nhật bucket khi dữ liệu đến bù.
4. Chốt báo cáo sau watermark/grace period.
5. Giữ log hoặc metadata nếu cần truy vết thay đổi từ estimated sang observed.

### 7.5. Căn bucket, timezone và ranh giới thời gian

Bucket 5 phút phải có ranh giới nhất quán giữa thiết bị, query và dashboard. Trong InfluxDB 3 SQL, `date_bin_gapfill()` có origin timestamp và mặc định căn theo Unix epoch. Nếu một hệ thống chia bucket từ 10:02, còn hệ thống khác chia từ 10:00, chúng có thể cho kết quả khác dù đọc cùng raw data.

Đối với telemetry kỹ thuật, ưu tiên UTC để tránh nhầm giờ mùa hè hoặc giờ địa phương. Nếu báo cáo theo ca làm việc hoặc lịch địa phương, xác định timezone và quy tắc đổi giờ rõ ràng. Đừng tự đổi timestamp gốc; chỉ chuyển timezone ở lớp trình bày hoặc khi tạo bucket theo lịch nghiệp vụ.

### 7.6. Alert dựa trên dữ liệu observed

Đối với cảnh báo an toàn, SLA hoặc uptime:
- Không dùng giá trị nội suy để kết luận thiết bị vẫn hoạt động.
- Không LOCF heartbeat để che khoảng mất liên lạc.
- Theo dõi freshness/last_seen độc lập với giá trị sensor.
- Tách alert về giá trị bất thường khỏi alert về thiếu dữ liệu.
- Chỉ dùng estimate trong dashboard/phân tích đã ghi rõ quality.

Ví dụ: nhiệt độ nội suy 90°C có thể hữu ích để nhìn xu hướng, nhưng không phải phép đo thực để kích hoạt một ngưỡng an toàn nếu quy trình yêu cầu sample trực tiếp.


## 8. Bài lab: phát hiện gap và nội suy một chuỗi sensor

### 8.1. Dữ liệu đầu vào

Giả sử hai cảm biến được cấu hình gửi một mẫu mỗi 5 phút. Dữ liệu UTC:

| time | device_id | temp_c |
| --- | --- | ---: |
| 10:00 | th-01 | 20.0 |
| 10:05 | th-01 | 21.0 |
| 10:10 | th-01 | 22.0 |
| 10:25 | th-01 | 25.0 |
| 10:30 | th-01 | 26.0 |
| 10:00 | th-02 | 30.0 |
| 10:05 | th-02 | 30.5 |
| 10:10 | th-02 | 31.0 |
| 10:15 | th-02 | 31.5 |
| 10:20 | th-02 | 32.0 |
| 10:25 | th-02 | 32.5 |
| 10:30 | th-02 | 33.0 |

th-01 thiếu các bucket 10:15 và 10:20. th-02 có đủ dữ liệu theo cadence. Với th-01, khoảng cách từ 10:10 đến 10:25 là 900 giây; nếu max interpolation gap là 600 giây thì gap này vượt ngưỡng và cần được giữ NULL hoặc đánh dấu outage.

### 8.2. Kiểm tra gap theo device

~~~sql
WITH ordered AS (
    SELECT
        time,
        device_id,
        temp_c,
        LAG(time) OVER (
            PARTITION BY device_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
    WHERE
        time >= '2025-01-01T10:00:00Z'
        AND time <= '2025-01-01T10:30:00Z'
)
SELECT
    device_id,
    previous_time,
    time AS current_time,
    to_unixtime(time) - to_unixtime(previous_time) AS gap_seconds
FROM ordered
WHERE previous_time IS NOT NULL
ORDER BY device_id, current_time;
~~~

Kết quả mong đợi:
- th-01 có gap 300, 300, 900 và 300 giây.
- th-02 có sáu gap, mỗi gap 300 giây.

Nếu đặt cadence 300 giây và max interpolation gap 600 giây, gap 900 giây của th-01 không đủ điều kiện nội suy theo policy. Bản thân hàm interpolate không tự biết policy này; bước kiểm tra gap phải được thực hiện riêng.

### 8.3. Gap-fill để quan sát các bucket trống

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    AVG(temp_c) AS avg_temp,
    COUNT(temp_c) AS sample_count
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket;
~~~

Kỳ vọng th-01 có hàng cho 10:15 và 10:20 nhưng aggregate NULL; th-02 có giá trị ở tất cả bucket. Đây là bước tạo khung thời gian, chưa nội suy.

### 8.4. Thử interpolate và LOCF để so sánh

Chạy query interpolate ở mục 5.2, sau đó chạy query LOCF ở mục 5.3. Đối chiếu hai bucket trống của th-01:

- Interpolate: 10:15 = 23°C, 10:20 = 24°C.
- LOCF: 10:15 = 22°C, 10:20 = 22°C.

Đây là kết quả thuật toán, không phải dữ liệu sensor. Với max-gap policy 600 giây, cả hai bucket thuộc gap 900 giây phải được đánh dấu không đủ điều kiện dùng như dữ liệu ước tính. Trong lab này, hãy giữ giá trị ước tính để so sánh phương pháp, nhưng kết luận vận hành là không chấp nhận chúng khi policy yêu cầu gap không quá 10 phút.

### 8.5. Kiểm tra ảnh hưởng của time bounds

Thử thu hẹp WHERE để chỉ còn từ 10:15 đến 10:30. Các hàm nội suy có thể không còn đủ điểm quan sát ở phía trước hoặc phía sau để lấp bucket đầu/cuối. Hãy mở rộng time range để lấy điểm neo cần thiết, sau đó chỉ hiển thị khoảng thời gian cần báo cáo ở lớp query ngoài hoặc ứng dụng.

Không nhầm bucket đầu tiên của kết quả với thời điểm thiết bị bắt đầu hoạt động. Nó chỉ là điểm đầu của phạm vi dữ liệu đã truy vấn.

### 8.6. Kiểm thử late arrival

Giả sử điểm th-01 lúc 10:15 đến muộn vào 10:27:
1. Trước 10:27, hệ thống chỉ thấy 10:10 và 10:25; bucket 10:15/10:20 có thể đã được đánh dấu missing hoặc ước tính.
2. Sau 10:27, bucket 10:15 có quan sát thật; bucket 10:20 vẫn có thể là gap.
3. Tính lại aggregate và nội suy của các bucket lân cận.
4. Cập nhật quality từ estimated sang observed cho 10:15.
5. Giữ dấu vết thời điểm cập nhật để báo cáo đã phát hành có thể được giải thích.

## 9. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Mọi khoảng trống đều bị coi là offline | Nguồn event-driven hoặc on-change | Xác định cadence/heartbeat trước khi đánh giá im lặng |
| Cảnh báo offline dù dữ liệu tới sau | Grace period quá ngắn hoặc agent buffer | Đo late-arrival distribution, điều chỉnh watermark/grace |
| Gap không xuất hiện trong query | Time range cắt mất predecessor hoặc query chỉ trả bucket có dữ liệu | Mở rộng lookback; dùng gap-fill khi cần khung bucket |
| Flux fill không tạo hàng bị thiếu | fill() chỉ thay NULL ở hàng hiện có | Phân biệt null replacement với empty-window generation |
| Đường nhiệt độ phẳng bất thường | LOCF giữ giá trị qua outage | Giới hạn max-age, giữ NULL khi stale |
| Đường dữ liệu mượt nhưng sai | Nội suy tuyến tính qua gap dài hoặc qua transition | Đặt max-gap, không nội suy state/count/counter |
| Sensor offline hiển thị 0°C | Điền 0 cho missing row | Giữ NULL và trạng thái stale/unknown |
| Device hoàn toàn không xuất hiện trong last_seen query | WHERE loại device không có hàng trong time range | Đối chiếu inventory hoặc bảng danh sách device kỳ vọng |
| Interpolate không lấp bucket đầu/cuối | Thiếu giá trị neo ở một phía | Mở rộng time bounds; không ngoại suy |
| Giá trị bucket thay đổi sau khi báo cáo | Có late-arriving data | Dùng provisional window, tính lại và lưu provenance |
| Nhiều device bị gộp vào cùng bucket | Thiếu device_id trong GROUP BY | Group theo mọi dimension định danh cần giữ |
| Bucket lệch giữa dashboard và query | Origin/timezone khác nhau | Thống nhất UTC, interval và origin timestamp |

### Checklist trước khi triển khai

- [ ] Xác định periodic hay event-driven cho từng nguồn.
- [ ] Ghi cadence, jitter tolerance, grace period, stale threshold và outage threshold.
- [ ] Đo event-time gap theo từng device/series.
- [ ] Phân biệt late arrival với ngừng thu thập.
- [ ] Giữ NULL khi không đủ căn cứ để suy ra giá trị.
- [ ] Chọn LOCF/linear/zero theo semantics của field.
- [ ] Đặt maximum-gap và maximum-age rõ ràng.
- [ ] Giữ sample_count và quality/provenance cho dữ liệu dẫn xuất.
- [ ] Không dùng giá trị đã fill làm bằng chứng uptime hoặc sample thực.
- [ ] Kiểm thử query trên đúng InfluxDB version, edition và ngôn ngữ.

## 10. Quy trình quyết định cho một khoảng trống

Có thể áp dụng quy trình sau cho mỗi gap:

1. **Nguồn có lịch gửi không?** Nếu không, im lặng chưa đủ để kết luận mất dữ liệu.
2. **Đã qua grace period chưa?** Nếu chưa, đánh dấu late/pending và chờ.
3. **Các nguồn khác cùng gateway có hoạt động không?** Nếu không, điều tra ingest/gateway.
4. **Khoảng cách có vượt max-gap không?** Nếu có, giữ NULL/stale thay vì nội suy.
5. **Field có semantics liên tục hay dạng bậc?** Chọn linear hoặc LOCF khi giả định phù hợp.
6. **Bucket trống có nghĩa là zero không?** Chỉ điền 0 khi định nghĩa metric xác nhận.
7. **Có quality flag và raw data không?** Nếu không, không phát hành chuỗi đã fill như số đo đáng tin cậy.

~~~text
Periodic? -- No --> Silence is not proof of downtime
    |
   Yes
    v
Within grace? -- Yes --> Mark pending/late
    |
    No
    v
Gap <= max-gap? -- No --> Keep NULL / stale / investigate
    |
   Yes
    v
Signal semantics?
    +-- Continuous numeric, smooth --> Linear interpolation
    +-- Step/state, held value -----> LOCF with max-age
    +-- Event count, source healthy -> Zero if absence means zero
    +-- Unknown / safety / SLA -----> Keep NULL and flag quality
~~~

## 11. Bài tập tự kiểm tra

### Bài 1 — Jitter hay missing sample?

Sensor gửi mỗi 60 giây. Các gap quan sát được là 58, 63, 61 và 180 giây. Nếu dung sai là 10 giây, gap nào cần điều tra?

**Đáp án:** 58, 63 và 61 giây nằm trong khoảng 50–70 giây. Gap 180 giây lớn hơn nhiều so với cadence cộng dung sai và cần điều tra; có thể thiếu hai lần gửi hoặc có dữ liệu đến trễ.

### Bài 2 — Có thể kết luận offline từ event-driven sensor không?

Cảm biến cửa chỉ ghi một event khi cửa đổi trạng thái. Không có bản ghi trong 12 giờ. Có thể kết luận thiết bị offline không?

**Đáp án:** Không. Nếu cửa không thay đổi thì không có event là bình thường. Cần heartbeat hoặc tín hiệu liveness có lịch gửi riêng.

### Bài 3 — Phân biệt event time và arrival time

Một điểm có event time 10:00 nhưng đến server lúc 10:08. Có phải thiết bị đã ngừng đo trong 8 phút không?

**Đáp án:** Không thể kết luận. Đây có thể là dữ liệu được buffer rồi gửi muộn. Cần so sánh event-time gap với arrival delay và trạng thái ingest.

### Bài 4 — Chọn cách điền nhiệt độ

Nhiệt độ 22°C lúc 10:10 và 25°C lúc 10:25; có hai bucket 10:15, 10:20 bị trống. Nếu chấp nhận giả định tuyến tính, giá trị nội suy là gì?

**Đáp án:** 23°C tại 10:15 và 24°C tại 10:20. Đây là estimates, không phải quan sát thật.

### Bài 5 — LOCF có phù hợp với heartbeat không?

Heartbeat cuối cùng ghi lúc 10:00. Thiết bị không gửi thêm đến 10:30. Nếu LOCF giữ trạng thái “alive” tới 10:30, dashboard sẽ gây hiểu nhầm gì?

**Đáp án:** Nó làm thiết bị trông như vẫn sống dù heartbeat đã quá hạn. Heartbeat cần freshness/stale detection; không LOCF để che downtime.

### Bài 6 — Maximum-gap

Cadence là 5 phút và max interpolation gap là 10 phút. Hai quan sát cách nhau 10 phút có bao nhiêu bucket bị thiếu? Có thể nội suy nếu policy cho phép khoảng cách tối đa bằng 10 phút không?

**Đáp án:** Có một bucket 5 phút bị thiếu. Nếu policy dùng điều kiện gap không lớn hơn 10 phút, có thể nội suy bucket đó. Cần thống nhất rõ ngưỡng là inclusive hay exclusive.

### Bài 7 — Vì sao fill(0) có thể sai?

Một bucket nhiệt độ không có mẫu. Nếu điền 0°C, người xem có thể hiểu điều gì sai?

**Đáp án:** Họ có thể hiểu đó là phép đo 0°C, trong khi thực tế sensor không gửi dữ liệu. Giữ NULL và quality stale/missing.

### Bài 8 — Flux fill có tạo empty window không?

Một time window không có hàng nào. Chỉ thêm `fill(usePrevious: true)` có tạo hàng cho window đó không?

**Đáp án:** Không. Flux fill chỉ thay NULL trên hàng đã tồn tại; nó không tự tạo các hàng cho time window hoàn toàn trống.

### Bài 9 — Device không xuất hiện trong last_seen query

Query last_seen lọc time range 24 giờ và group theo device_id. Một device không có bất kỳ mẫu nào trong 24 giờ không xuất hiện. Làm sao phát hiện?

**Đáp án:** Đối chiếu kết quả với inventory/danh sách thiết bị kỳ vọng hoạt động; cần phát hiện cả thiết bị không có hàng nào trong time range.

### Bài 10 — Nội suy có phải khôi phục dữ liệu?

Bucket 10:15 được nội suy thành 23°C. Có thể coi đó là giá trị sensor thực đã đo không?

**Đáp án:** Không. Đó là estimate từ các điểm bao quanh. Phải giữ quality/provenance để phân biệt observed với interpolated.

## 12. Ghi nhớ

- Sampling interval là kỳ vọng; jitter, late arrival, missing sample và downtime là các tình huống khác nhau.
- Chỉ kết luận thiết bị stale/offline khi nguồn có cadence hoặc heartbeat xác định và đã qua grace period.
- Event time mô tả thời điểm đo/sự kiện; arrival time mô tả lúc dữ liệu tới server. Dữ liệu đến muộn không tự chứng minh thiết bị ngừng đo.
- Zero, NULL và missing row không đồng nghĩa. Không điền 0 cho sensor chỉ vì bucket trống.
- InfluxDB 3 SQL dùng `date_bin_gapfill()` để tạo bucket trống, sau đó `interpolate(aggregate)` hoặc `locf(aggregate)` để lấp giá trị.
- InfluxQL dùng `GROUP BY time() fill(...)`; InfluxDB OSS 2 Flux `fill()` chỉ thay NULL trong hàng đã có và không tự tạo empty windows.
- Nội suy tuyến tính phù hợp với tín hiệu số liên tục, gap ngắn và giả định biến đổi mượt. LOCF phù hợp với trạng thái/giá trị dạng bậc có giả định giữ mẫu.
- Đặt maximum-gap và maximum-age; không nội suy xuyên qua outage dài hoặc LOCF vô hạn.
- Giữ raw data, sample count, quality flag và provenance. Giá trị ước tính không phải phép đo thực và không nên làm bằng chứng uptime.
- Kiểm thử đúng engine, edition, query language, time bounds và origin/timezone trước khi triển khai.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Fill gaps in data with SQL: date_bin_gapfill, interpolate và locf](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/)
2. [InfluxDB 3 Core — SQL time and date functions: date_bin, date_bin_gapfill và origin timestamp](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/)
3. [InfluxDB 3 Core — InfluxQL miscellaneous functions: fill()](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/misc/)
4. [InfluxDB 1 OSS — Explore data using InfluxQL: GROUP BY time() và fill(linear/previous/null/none)](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
5. [InfluxDB OSS v2 — Fill null values in data with Flux: fill(usePrevious) và giới hạn empty windows](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/)
6. [InfluxDB 3 Core — Query data with SQL: time-series SQL và date_bin](https://docs.influxdata.com/influxdb3/core/query-data/sql/)

*Nội dung về SQL gap-fill dựa trên tài liệu InfluxDB 3 Core; InfluxQL và Flux được phân biệt theo thế hệ. Kiểm thử trên đúng edition/release và schema trước khi dùng trong production. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*






