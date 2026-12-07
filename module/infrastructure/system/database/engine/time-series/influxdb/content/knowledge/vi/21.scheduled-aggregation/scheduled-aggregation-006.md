# Xử lý dữ liệu muộn, cửa sổ chồng lấn và chạy lại không tạo sai số

> **Chương:** Tổng hợp định kỳ. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này tập trung vào ba vấn đề thường làm sai kết quả của scheduled aggregation: dữ liệu đến sau khi cửa sổ đã được tổng hợp, nhiều lần chạy xử lý lại cùng một cửa sổ và job phải chạy lại sau lỗi hoặc backfill. Trọng tâm là thiết kế ranh giới thời gian, phạm vi replay và định danh đầu ra để một lần chạy lặp không làm tăng số liệu hoặc tạo nhiều bản ghi sai.

Scheduled aggregation không chỉ là chạy phép tính trung bình hoặc tổng theo lịch. Một job có thể chạy đúng lịch nhưng vẫn bỏ sót dữ liệu đến muộn; một job có thể bắt lại dữ liệu nhưng cộng dồn hai lần; một lần retry có thể ghi một phần kết quả trước khi lỗi. Muốn kết quả đáng tin cậy, cần phân biệt thời điểm sự kiện với thời điểm ingest, xác định khoảng dữ liệu được phép đến muộn, xử lý lại một phạm vi chồng lấn có giới hạn và chọn cách ghi đầu ra phù hợp với semantics của phiên bản InfluxDB.

Bài so sánh InfluxDB 1.x Continuous Queries (CQ), InfluxDB 2.x Flux Tasks và InfluxDB 3 Core/Enterprise Processing Engine. Ba thế hệ có cơ chế lịch và cách xử lý duplicate point khác nhau; không thể chuyển nguyên xi một chiến lược retry/idempotency từ TSM 1.x/2.x sang InfluxDB 3.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt event time, arrival/ingest time, processing time và late-arriving data.
2. Xác định allowed lateness, execution offset và replay horizon.
3. Thiết kế cửa sổ thời gian có ranh giới nhất quán và không đếm trùng điểm ở biên.
4. Dùng RESAMPLE EVERY/FOR để chạy lại các cửa sổ gần đây trong InfluxDB 1.x.
5. Dùng Flux Task every, offset, range() và aggregateWindow() để xử lý trễ trong InfluxDB 2.x.
6. Phân biệt task scheduling offset với window alignment offset.
7. Dùng Processing Engine scheduled trigger và SQL DATE_BIN trong InfluxDB 3.
8. Giải thích khi nào duplicate writes có thể cập nhật kết quả trong 1.x/2.x và vì sao không được dựa vào overwrite trong InfluxDB 3 Core.
9. Thiết kế replay, backfill và retry có thể kiểm chứng.
10. Theo dõi watermark, task lag, sample count và trạng thái hoàn tất của aggregate.

## 2. Thời gian sự kiện và dữ liệu đến muộn

### 2.1. Ba thời điểm không nên đánh đồng

Một telemetry record có thể mang nhiều mốc thời gian:

| Mốc thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Event time | Thời điểm sensor đo hoặc sự kiện thực sự xảy ra | Sensor đo lúc 09:04:30 |
| Arrival/ingest time | Thời điểm InfluxDB nhận được point | Agent gửi bù lúc 09:12:00 |
| Processing time | Thời điểm task/CQ đọc và tổng hợp point | Job chạy lúc 09:15:00 |

Khi tổng hợp lịch sử, hãy bucket theo event time được ghi trong timestamp của point. Nếu dùng arrival time thay cho event time, một mẫu đo lúc 09:04 nhưng gửi lúc 09:12 sẽ bị xếp vào cửa sổ 09:10–09:15; xu hướng lịch sử và độ trễ của sensor đều bị hiểu sai.

Arrival time vẫn hữu ích để đo độ trễ ingest. Có thể giữ thêm một field ingested_at hoặc metadata tương đương nếu pipeline hỗ trợ, nhưng không thay timestamp sự kiện bằng thời điểm server nhận dữ liệu.

### 2.2. Ví dụ một điểm đến sau khi job đã chạy

Giả sử cảm biến nhiệt độ ghi một mẫu mỗi 30 giây. Cửa sổ tổng hợp là 5 phút, dùng quy ước nửa mở:

\[
[09{:}00{:}00,\ 09{:}05{:}00)
\]

Job chạy lúc 09:05 và tính trung bình từ các point có event time trong cửa sổ. Một point có event time 09:04:30 nhưng chỉ đến server lúc 09:12 sẽ không có mặt trong lần chạy 09:05. Nếu không có cơ chế replay, aggregate 09:00–09:05 giữ kết quả thiếu mẫu mãi mãi.

Nếu job chạy lại lúc 09:15 và truy vấn lại đúng cửa sổ 09:00–09:05, mẫu đến muộn được tính vào kết quả mới. Điều này chỉ đúng nếu đầu ra của lần chạy sau thay thế hoặc được quản lý như một phiên bản mới; nếu mỗi lần chạy chỉ cộng thêm kết quả cũ vào kết quả mới, số liệu sẽ bị nhân đôi.

### 2.3. Allowed lateness và watermark

**Allowed lateness** là khoảng trễ mà hệ thống chấp nhận chờ hoặc xử lý lại. Ví dụ, nếu phần lớn telemetry đến trong 2 phút nhưng có thể chậm tới 10 phút, có thể đặt allowed lateness là 10 phút và theo dõi các điểm trễ hơn như ngoại lệ.

**Watermark** là mốc thời gian sự kiện mà pipeline coi là đã đủ dữ liệu theo chính sách lateness. Với InfluxDB CQ/Flux Task/Processing Engine, không nên giả định hệ thống tự hiểu một watermark nghiệp vụ cho mọi nguồn. Operator phải chọn khoảng truy vấn, độ trễ thực thi và phạm vi replay để thực hiện chính sách đó.

Một cửa sổ có thể được phân loại:

- **Open:** chưa đến thời điểm kết thúc cửa sổ.
- **Provisional:** cửa sổ đã kết thúc nhưng vẫn nằm trong allowed-lateness window; kết quả có thể thay đổi.
- **Final theo policy:** đã qua watermark và thời gian chờ; không còn dự kiến dữ liệu bình thường đến muộn.
- **Corrected:** đã được tính lại do backfill hoặc dữ liệu đến rất muộn sau khi chốt.

Không xóa hoặc bỏ qua các point trễ chỉ vì aggregate đã chạy. Cần quyết định rõ chúng được replay tự động, backfill thủ công hay ghi nhận là late-beyond-policy.

### 2.4. Chọn execution offset

Execution offset là thời gian trì hoãn trước khi job bắt đầu sau mốc lịch. Nếu task dự kiến chạy lúc 09:05, offset 10 phút làm job chạy khoảng 09:15 để có thêm thời gian nhận point của cửa sổ vừa kết thúc.

Offset giúp giảm số lần phải sửa aggregate, nhưng không thay thế replay. Nếu một point đến trễ 25 phút mà job chỉ chờ 10 phút và chỉ đọc một cửa sổ, point đó vẫn bị bỏ sót. Cần kết hợp offset với truy vấn chồng lấn đủ dài.

### 2.5. Đặt giới hạn lateness và cách xử lý ngoại lệ

Đừng chọn allowed lateness chỉ dựa trên cảm giác. Hãy đo phân phối arrival_time - event_time theo nguồn, gateway hoặc loại thiết bị. Ví dụ:

| Độ trễ | Tỷ lệ mẫu minh họa | Cách xử lý |
| --- | ---: | --- |
| 0–1 phút | 95% | Chờ lịch bình thường |
| 1–5 phút | 4% | Execution offset và replay ngắn |
| 5–15 phút | 0,8% | Replay chồng lấn hoặc backfill |
| Trên 15 phút | 0,2% | Gắn cờ late; xử lý theo quy trình ngoại lệ |

Các tỷ lệ chỉ minh họa. Nếu dữ liệu trễ kéo dài do mất kết nối nhiều giờ, cần một backfill job riêng thay vì tăng replay horizon vô hạn cho task chạy mỗi phút.

## 3. Thiết kế cửa sổ và phạm vi replay

### 3.1. Dùng khoảng nửa mở [start, stop)

Mỗi cửa sổ nên có start bao gồm và stop loại trừ:

- Cửa sổ 09:00–09:05: time >= 09:00 AND time < 09:05.
- Cửa sổ 09:05–09:10: time >= 09:05 AND time < 09:10.

Point đúng 09:05 chỉ thuộc cửa sổ thứ hai. Cách này tránh một point ở biên bị tính vào hai cửa sổ liền kề.

InfluxQL CQ tự tạo time range cho cửa sổ. Flux range() bao gồm start và loại trừ stop. Với SQL, viết rõ time >= start AND time < stop. Không trộn điều kiện <= stop ở một job và < stop ở job khác.

### 3.2. Phân biệt kích thước cửa sổ với tần suất job

Đặt các ký hiệu:

- W: độ dài cửa sổ aggregate, ví dụ 5 phút.
- F: tần suất job chạy, ví dụ mỗi 5 phút hoặc mỗi giờ.
- L: allowed lateness.
- O: execution offset.
- M: margin để bù thời gian job gián đoạn hoặc ingest chậm bất thường.
- R: độ dài phạm vi dữ liệu được đọc lại ở mỗi lần chạy.

Nếu job chạy mỗi F, phạm vi replay tối thiểu thường cần bao phủ một chu kỳ chưa được xử lý cộng allowed lateness và margin:

\[
R \geq F + L + M
\]

Đây là quy tắc thiết kế thực dụng, không phải công thức bắt buộc của InfluxDB. Nếu lịch job, offset hoặc watermark có cách định nghĩa khác, phải tính lại start và stop theo thời điểm thực thi.

Ví dụ:
- Job chạy mỗi 5 phút (F = 5m).
- Cho phép point đến muộn 10 phút (L = 10m).
- Thêm 5 phút dự phòng (M = 5m).
- Mỗi lần chạy đọc lại ít nhất 20 phút (R = 20m), kết thúc ở mốc cửa sổ đã đóng sau khi trừ offset.

### 3.3. Overlap phải có giới hạn

Nếu mỗi lần chạy đều đọc lại nhiều cửa sổ cũ, đầu ra sẽ được ghi nhiều lần. Đây là chủ đích để sửa aggregate khi có dữ liệu đến muộn. Tuy nhiên:
- Overlap quá ngắn làm sót dữ liệu trễ.
- Overlap quá dài tăng CPU, IO và write amplification.
- Overlap không có giới hạn khiến job liên tục đọc lại lịch sử không cần thiết.
- Overlap không có cơ chế thay thế kết quả có thể tạo duplicate hoặc cộng dồn sai.

Hãy đặt một replay horizon hữu hạn cho job thường xuyên. Tách backfill lịch sử dài ngày thành một quy trình riêng, có phạm vi, tiến độ và kiểm tra kết quả rõ ràng.

### 3.4. Căn thời gian và timestamp đầu ra

Mọi lần chạy phải dùng cùng:
- Timezone và quy ước UTC.
- Độ dài cửa sổ.
- Origin/alignment của cửa sổ.
- Quy tắc timestamp đại diện (đầu cửa sổ hoặc cuối cửa sổ).
- Tập tag dùng để phân biệt series.
- Tên measurement/table và field đầu ra.

Nếu lần đầu gắn timestamp ở đầu cửa sổ, lần chạy lại gắn timestamp ở cuối cửa sổ, hai kết quả sẽ có hai point identity khác nhau và không ghi đè lẫn nhau.

Trong Flux, aggregateWindow() mặc định dùng timeSrc: "_stop" và ghi timestamp vào _time; nếu muốn timestamp ở đầu cửa sổ, đặt timeSrc: "_start" rõ ràng. aggregateWindow(offset: ...) dịch ranh giới cửa sổ, không phải trì hoãn lịch chạy task.

### 3.5. Tính aggregate từ dữ liệu nguồn, không cộng lại aggregate cũ

Khi replay một cửa sổ, hãy tính lại từ raw hoặc từ một lớp dữ liệu trung gian có thể kết hợp chính xác. Không cộng kết quả aggregate cũ vào aggregate mới nếu truy vấn đã bao gồm lại toàn bộ raw window.

Ví dụ, nếu lần đầu sum(requests)=100 và lần replay trả sum(requests)=120, ghi đè kết quả 100 bằng 120. Nếu lấy 100 + 120, kết quả 220 là sai vì hai lần chạy cùng đại diện một cửa sổ.

Với mean nhiều cấp, giữ sum và count để có thể kết hợp có trọng số. Không lấy trung bình của các mean có số mẫu khác nhau.

## 4. InfluxDB 1.x: Continuous Queries và RESAMPLE

### 4.1. CQ cơ bản

Continuous Query (CQ) trong InfluxDB 1.x là InfluxQL query chạy tự động trên dữ liệu real-time và ghi kết quả vào measurement đích. Cú pháp cơ bản yêu cầu hàm aggregate, INTO và GROUP BY time():

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m" ON "telemetry"
BEGIN
    SELECT mean("usage_user")
    INTO "rollup_400d"."cpu_5m"
    FROM "raw_30d"."cpu"
    GROUP BY time(5m), "host"
END
~~~

Ví dụ tạo mean 5 phút theo host, đọc từ RP raw_30d và ghi vào RP rollup_400d. GROUP BY time(5m) cũng là chu kỳ thực thi mặc định của CQ cơ bản.

CQ cơ bản tự tạo time range khi chạy. Time filter do người dùng thêm vào WHERE của CQ bị bỏ qua; CQ chỉ xử lý cửa sổ real-time tương ứng, không phải cơ chế tự backfill lịch sử.

### 4.2. Dùng RESAMPLE EVERY/FOR để chạy lại cửa sổ gần đây

Cú pháp nâng cao cho phép đặt chu kỳ thực thi (EVERY) và phạm vi thời gian mỗi lần truy vấn (FOR):

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m_replay" ON "telemetry"
RESAMPLE EVERY 5m FOR 15m
BEGIN
    SELECT mean("usage_user")
    INTO "rollup_400d"."cpu_5m"
    FROM "raw_30d"."cpu"
    GROUP BY time(5m), "host"
END
~~~

Với EVERY 5m, CQ chạy mỗi 5 phút. Với FOR 15m, mỗi lần chạy đọc lại 15 phút dữ liệu gần nhất, tức ba cửa sổ 5 phút. Các cửa sổ đã tính ở lần trước được tính lại nếu vẫn nằm trong phạm vi FOR.

Trong CQ nâng cao, FOR phải ít nhất bằng GROUP BY time() hoặc EVERY, tùy giá trị nào lớn hơn. Nếu FOR ngắn hơn khoảng thực thi, InfluxDB từ chối query để tránh khoảng trống giữa các lần chạy.

### 4.3. Vì sao CQ chạy lại không tự cộng trùng?

InfluxDB 1.x định danh point bằng measurement, tag set và timestamp. Khi CQ ghi lại cùng measurement/tag/timestamp, field key trùng được cập nhật bởi giá trị mới. Tài liệu CQ mô tả rõ ví dụ một cửa sổ được tính hai lần: lần chạy sau tính thêm dữ liệu mới đến và ghi kết quả mới lên point của cửa sổ cũ.

Điều này giúp mô hình RESAMPLE hoạt động như cập nhật aggregate theo cửa sổ, với điều kiện đầu ra giữ nguyên:
- Measurement đích.
- Tag set (ví dụ host).
- Timestamp bucket.
- Field key.

Nếu query thay đổi tag set hoặc measurement đích, điểm cũ không tự biến mất. Cần xử lý dọn/rebuild riêng nếu muốn thay thế toàn bộ kết quả của một vùng dữ liệu.

### 4.4. CQ không phải công cụ backfill lịch sử

CQ vận hành trên dữ liệu real-time. Khi cần tính lại dữ liệu cũ hơn phạm vi RESAMPLE, chạy một INTO query thủ công với time range cụ thể:

~~~sql
SELECT mean("usage_user")
INTO "rollup_400d"."cpu_5m"
FROM "raw_30d"."cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z'
GROUP BY time(5m), "host"
~~~

Chia backfill thành các khoảng thời gian có giới hạn để kiểm tra và tiếp tục khi lỗi. Không thêm WHERE time vào định nghĩa CQ rồi mong CQ tự chạy lại ngày cũ; time filter của CQ được hệ thống tự sinh và bỏ qua filter thời gian do người dùng khai báo.

### 4.5. Khi nào CQ không ghi kết quả?

CQ cơ bản không ghi point cho một time interval nếu không có dữ liệu. Cú pháp cơ bản cũng bỏ qua fill() nếu được đặt trong CQ; nếu cần xử lý interval rỗng, phải xem xét cú pháp nâng cao và semantics của fill(). Đừng coi “không có output point” là số 0 nếu nghiệp vụ chưa định nghĩa như vậy.

## 5. InfluxDB 2.x: Flux Tasks, offset và aggregateWindow

### 5.1. Lịch task và offset

Flux Task có thể chạy theo every hoặc cron; hai tùy chọn này loại trừ lẫn nhau. offset trì hoãn thời điểm thực thi để chờ dữ liệu đến muộn, đồng thời giữ nguyên time range theo mốc lịch gốc.

Ví dụ:

~~~flux
option task = {
    name: "cpu_5m_rollup",
    every: 5m,
    offset: 10m,
}
~~~

Task được lên lịch mỗi 5 phút nhưng chạy trễ 10 phút. InfluxDB không cam kết task luôn chạy đúng chính xác thời điểm lịch; hãy theo dõi run log và độ trễ thực tế thay vì giả định lịch là watermark.

### 5.2. Tạo phạm vi replay trong Flux

Giả sử task chạy mỗi 5 phút, offset 10 phút và muốn replay thêm 10 phút trước chu kỳ vừa đến hạn. Tại thời điểm chạy 10:10:
- Mốc lịch gốc là 10:00.
- task.offset là 10 phút.
- task.every là 5 phút.
- Phần overlap bổ sung là 10 phút.
- Query range cần là 09:45 đến 10:00.

Có thể biểu diễn range tương đối:

~~~flux
from(bucket: "metrics-raw")
    |> range(
        start: -(task.every + task.offset + 10m),
        stop: -task.offset,
    )
~~~

range() bao gồm start và loại trừ stop. Biểu thức trên đọc lại 15 phút dữ liệu, gồm chu kỳ 5 phút cần xử lý và 10 phút overlap. Nếu cần bắt lateness dài hơn hoặc outage ngắn, tăng overlap; không thay đổi cửa sổ aggregate chỉ để kéo dài replay.

### 5.3. Tổng hợp theo cửa sổ ổn định

Ví dụ hoàn chỉnh:

~~~flux
option task = {
    name: "cpu_5m_rollup",
    every: 5m,
    offset: 10m,
}

from(bucket: "metrics-raw")
    |> range(
        start: -(task.every + task.offset + 10m),
        stop: -task.offset,
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
    )
    |> set(key: "_measurement", value: "cpu_5m")
    |> to(bucket: "metrics-rollup")
~~~

Các điểm cần giữ nhất quán:
- range() cung cấp _start và _stop cho aggregateWindow().
- every: 5m xác định kích thước cửa sổ tổng hợp.
- timeSrc: "_start" đặt timestamp output ở đầu cửa sổ.
- host hoặc tag dimension khác phải còn trong group key để đầu ra giữ đúng series.
- to() ghi _time, _measurement, _field, _value cùng các tag columns vào bucket đích.

### 5.4. Hai loại offset hoàn toàn khác nhau

| Offset | Nơi cấu hình | Tác dụng |
| --- | --- | --- |
| task.offset | option task | Trì hoãn lịch chạy để đợi dữ liệu đến muộn |
| aggregateWindow(offset: ...) | Hàm aggregateWindow() | Dịch ranh giới các cửa sổ thời gian |

Không dùng aggregateWindow(offset: 10m) thay cho task offset. Nếu chỉ dịch window boundary, job vẫn có thể chạy quá sớm và không thấy point đến muộn. Ngược lại, task offset không tự thay đổi cách căn bucket.

### 5.5. Replay dài hơn và backfill

Nếu job chạy mỗi 5 phút nhưng cần bắt lại 2 giờ sau một đợt mất kết nối, tăng range(start: ...) để bao phủ 2 giờ đó và giữ stop tại mốc đã đóng. Chạy cùng một phép biến đổi với time range hữu hạn. Vì task chạy thường xuyên, tránh để mỗi lần chạy đều quét nhiều ngày lịch sử.

Để backfill một ngày cũ, chạy phần Flux transformation như query thủ công với range(start: <absolute>, stop: <absolute>), bỏ lịch option task nếu cần chạy ad hoc. Dùng cùng aggregateWindow, cùng alignment và cùng destination để kết quả có cùng identity với task định kỳ.

## 6. InfluxDB 3 Core/Enterprise: scheduled trigger và SQL


### 6.1. Scheduled aggregation trong Processing Engine

InfluxDB 3 Core và Enterprise có Processing Engine để chạy Python plugin theo sự kiện ghi dữ liệu, lịch định kỳ hoặc HTTP request. Scheduled trigger dùng:
- `every:DURATION`, ví dụ `every:5m`.
- `cron:EXPRESSION`, dùng cron sáu trường gồm giây, phút, giờ, ngày trong tháng, tháng và ngày trong tuần.

Khác với Flux Task, scheduled trigger gọi hàm Python `process_scheduled_call()`. Plugin tự tính time range, chạy SQL, xử lý kết quả và ghi dữ liệu. Engine không tự suy ra allowed lateness theo từng sensor; logic đó nằm trong plugin hoặc pipeline.

Ví dụ tạo trigger:

~~~bash
influxdb3 create trigger \
  --database telemetry \
  --token "$AUTH_TOKEN" \
  --path cpu_rollup.py \
  --trigger-spec every:5m \
  --error-behavior retry \
  cpu_rollup_5m
~~~

Processing Engine phải được bật/cấu hình cho deployment và plugin file phải có sẵn trong plugin directory hoặc được upload theo cơ chế được hỗ trợ. CLI hiện hành dùng `--path`; `--plugin-filename` là tùy chọn cũ đã deprecated.

### 6.2. Xác định cửa sổ từ schedule_time

Entry point có dạng:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    ...
~~~

`schedule_time` là thời điểm trigger được gọi dưới dạng datetime không có timezone (naive), theo timezone local của server và bị cắt tới độ chính xác giây. Không mặc định coi giá trị naive này là UTC. Hãy cấu hình server dùng UTC hoặc chuyển đổi bằng timezone thực tế của server trước khi tính ranh giới cửa sổ.

Ví dụ dưới đây giả định server InfluxDB được cấu hình timezone UTC. Task chạy mỗi 5 phút; cho phép dữ liệu đến muộn 10 phút và replay thêm 10 phút ngoài chu kỳ gần nhất:

~~~python
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo
import time as clock

SERVER_TZ = ZoneInfo("UTC")  # Chỉ đúng khi timezone local của server là UTC.

def floor_5m(value):
    minute = (value.minute // 5) * 5
    return value.replace(minute=minute, second=0, microsecond=0)

def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    scheduled_utc = schedule_time.replace(
        tzinfo=SERVER_TZ
    ).astimezone(timezone.utc)

    # Dừng ở một ranh giới đã đóng sau khi chờ allowed lateness.
    stop = floor_5m(scheduled_utc - timedelta(minutes=10))

    # 5 phút chu kỳ + 10 phút replay bổ sung.
    start = stop - timedelta(minutes=15)

    sql = """
    SELECT
        DATE_BIN(
            INTERVAL '5 minutes',
            time,
            '1970-01-01T00:00:00Z'::TIMESTAMP
        ) AS window_start,
        host,
        AVG(usage_user) AS mean_usage,
        COUNT(usage_user) AS sample_count
    FROM cpu_raw
    WHERE time >= CAST($start AS TIMESTAMP)
      AND time < CAST($stop AS TIMESTAMP)
    GROUP BY 1, host
    """

    rows = influxdb3_local.query(
        sql,
        {
            "start": start.isoformat(),
            "stop": stop.isoformat(),
        },
    )

    # Ghi các revision append-only; timestamp của point là thời điểm tính.
    computed_at_ns = clock.time_ns()

    for index, row in enumerate(rows):
        line = LineBuilder("cpu_5m_revisions")
        line.tag("host", row["host"])
        line.int64_field("window_start_ns", int(row["window_start"]))
        line.float64_field("mean_usage", float(row["mean_usage"]))
        line.int64_field("sample_count", int(row["sample_count"]))
        line.time_ns(computed_at_ns + index)
        influxdb3_local.write(line)
~~~

Trong Python API, `influxdb3_local.query()` trả về danh sách dictionary; timestamp trong kết quả query được biểu diễn bằng số nguyên nanosecond. `LineBuilder` được runtime cung cấp sẵn và hỗ trợ tag, field, timestamp. `influxdb3_local.write()` xếp line protocol vào hàng đợi và flush khi plugin kết thúc bình thường.

Đoạn code là mẫu minh họa cho một server dùng UTC, một table raw có tag `host`, field số `usage_user` và một bảng revision riêng. Khi server dùng timezone khác, thay `SERVER_TZ` bằng timezone thật; không gắn UTC vào datetime local nếu server không chạy UTC.

### 6.3. Vì sao InfluxDB 3 dùng revision table?

Trong InfluxDB 3 Core, hai point trùng table, tag set và timestamp được gộp thành một identity, nhưng nếu hai lần ghi có cùng field key với giá trị khác nhau, InfluxDB không đảm bảo phiên bản nào được giữ. Không thể dựa vào quy tắc “write sau luôn ghi đè write trước” như một chiến lược sửa aggregate.

Vì vậy, ví dụ trên ghi timestamp của point là `computed_at`, còn `window_start_ns` là field cho biết aggregate thuộc cửa sổ nào. Mỗi lần chạy tạo một timestamp mới, do đó lưu được revision mới mà không cố overwrite revision cũ.

Để lấy revision mới nhất của từng host và từng cửa sổ:

~~~sql
WITH ranked AS (
    SELECT
        host,
        window_start_ns,
        mean_usage,
        sample_count,
        ROW_NUMBER() OVER (
            PARTITION BY host, window_start_ns
            ORDER BY time DESC
        ) AS revision_rank
    FROM cpu_5m_revisions
)
SELECT
    host,
    window_start_ns,
    mean_usage,
    sample_count
FROM ranked
WHERE revision_rank = 1;
~~~

`time` trong bảng revision là thời điểm tính; `window_start_ns` mới là thời điểm của cửa sổ dữ liệu. Query tiêu thụ phải chọn revision mới nhất cho mỗi tổ hợp host/cửa sổ. Nếu cần dashboard đọc trực tiếp một point tại timestamp cửa sổ, có thể xây dựng lớp phục vụ riêng từ kết quả latest-revision đã được kiểm chứng.

Revision table sẽ tăng số hàng khi replay. Hãy đặt retention và quy trình dọn revision cũ sau khi phiên bản mới đã được xác minh; không xóa revision trước khi kiểm tra kết quả mới.

Một replay không trả về row cho một host/window cũ không tự xóa revision trước đó: query latest vẫn chọn revision cũ vì không có revision mới để thay thế. Nếu một group/window thực sự bị loại bỏ, ghi một tombstone revision (ví dụ field `is_tombstone=true` cho đúng host và window key) rồi để consumer loại tombstone khỏi kết quả, hoặc rebuild serving table theo quy trình có kiểm soát. Cùng nguyên tắc này áp dụng cho 1.x/2.x: không có point mới không có nghĩa point cũ đã bị xóa.

Timestamp revision phải duy nhất trong phạm vi table/tag set. Mẫu dùng `time.time_ns()` cộng chỉ số row tạo timestamp riêng cho từng hàng trong một invocation; nếu nhiều process node có thể ghi đồng thời, cần bảo đảm uniqueness trên toàn bộ writer, không chỉ trong một process. Thêm run ID vào tag có thể tách identity nhưng làm tăng cardinality; cân nhắc chi phí đó trước khi dùng.

### 6.4. Retry và chạy đồng thời trong Processing Engine

Trigger có thể cấu hình cách xử lý lỗi:
- `log`: ghi lỗi và giữ trigger hoạt động.
- `retry`: thử lại invocation lỗi; tài liệu Core hiện hành mô tả retry với exponential backoff tối đa 5 lần, trừ lỗi được xác định là permanent.
- `disable`: tự tắt trigger khi có lỗi để operator kiểm tra.

Mặc định trigger chạy đồng bộ (`run_async: false`), invocation kế tiếp chờ invocation hiện tại hoàn tất. Nếu bật asynchronous, nhiều lần chạy có thể đồng thời thực thi theo giới hạn cấu hình server. Khi có retry hoặc chạy đồng thời, không giả định một cửa sổ chỉ được xử lý đúng một lần. Plugin phải chịu được việc cùng một khoảng thời gian được xử lý nhiều lần.

## 7. Idempotency và duplicate point theo từng thế hệ

### 7.1. InfluxDB 1.x và 2.x: cùng identity thì field set được hợp nhất

Trong InfluxDB 1.x và OSS 2.x, point được nhận diện bằng measurement, tag set và timestamp. Khi ghi lại cùng identity:
- Field key mới được thêm vào field set.
- Nếu field key đã tồn tại, giá trị mới thay thế giá trị cũ.
- Field key không có trong lần ghi mới vẫn còn trong point cũ.

Ví dụ:

~~~text
# Lần đầu
cpu_5m,host=api-01 mean_usage=42.0,sample_count=30i 1700000000000000000

# Chạy lại cùng measurement, tags và timestamp
cpu_5m,host=api-01 mean_usage=47.0 1700000000000000000

# Point sau khi ghi
cpu_5m,host=api-01 mean_usage=47.0,sample_count=30i 1700000000000000000
~~~

Vì vậy, rerun một aggregate với cùng measurement/tag/timestamp và cùng tập field là cách cập nhật kết quả phù hợp trong 1.x/2.x. Nhưng đây không phải thao tác thay thế toàn bộ point: field cũ bị bỏ khỏi query mới không tự bị xóa.

### 7.2. Điều kiện để rerun có tính idempotent trong 1.x/2.x

Một lần chạy lặp có thể cho cùng kết quả logic nếu giữ ổn định:
1. Measurement đích.
2. Tag set của từng series.
3. Timestamp bucket.
4. Field keys và kiểu dữ liệu.
5. Quy tắc tính aggregate và time range đầu vào.

Không thêm tag `run_id` hoặc `execution_time` vào output thông thường nếu mục tiêu là ghi đè cùng bucket; mỗi giá trị tag mới tạo một series khác và làm các lần chạy tích lũy thành nhiều bản ghi.

Nếu query mới không còn tạo ra một series hoặc một field từng tồn tại ở lần chạy trước, duplicate-write semantics không tự xóa dữ liệu cũ. Với yêu cầu rebuild toàn bộ một vùng, cần xóa đúng phạm vi đích trước khi ghi lại hoặc dùng staging/versioning rồi chuyển consumer sang phiên bản đã xác minh.

### 7.3. InfluxDB 3 Core: không dựa vào overwrite

Trong InfluxDB 3 Core, duplicate point vẫn được gộp theo table, tag set và timestamp. Tuy nhiên, khi các lần ghi đặt giá trị khác nhau cho cùng field key, giá trị cuối cùng được lưu không xác định. Độ trễ giữa hai write không bảo đảm thứ tự thắng.

Do đó:
- Không dùng cùng timestamp cửa sổ để ghi lại một aggregate đã thay đổi.
- Không thêm field `version` để mong tạo point mới; field không tham gia point identity.
- Không dùng delay ngắn giữa hai write để ép thứ tự.
- Dùng append-only revision có timestamp riêng và truy vấn latest revision, hoặc thiết kế pipeline/materialization có cơ chế thay thế được hỗ trợ rõ ràng.

### 7.4. Bảng so sánh

| Hành vi | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Point identity | Measurement + tag set + timestamp | Measurement + tag set + timestamp | Table + tag set + timestamp |
| Ghi trùng identity | Hợp nhất field set | Hợp nhất field set | Hợp nhất field set |
| Cùng field key, giá trị mới khác | Giá trị mới thắng | Giá trị mới thắng | Không bảo đảm giá trị nào thắng |
| Field cũ bị bỏ khỏi lần ghi lại | Vẫn còn | Vẫn còn | Không dựa vào overwrite để xóa |
| Chiến lược replay phổ biến | Ghi lại cùng point identity | Ghi lại cùng point identity | Append-only revision và chọn bản mới nhất |

### 7.5. Giữ field type và dimension ổn định

Nếu một lần chạy ghi `sample_count` là integer, lần khác ghi cùng field thành float hoặc string, write có thể thất bại hoặc tạo vấn đề schema tùy engine. Giữ kiểu field ổn định qua mọi lần chạy.

Các tag dùng phân biệt series cũng phải ổn định. Ví dụ, nếu lần đầu group theo `host`, lần sau group theo `host, region`, identity đầu ra thay đổi và point cũ có thể vẫn tồn tại. Khi đổi dimension, coi đó là migration schema/rollup, không phải một lần replay thông thường.

## 8. Replay, retry và backfill có kiểm soát

### 8.1. Retry một lần chạy khác với backfill lịch sử

| Tác vụ | Mục tiêu | Phạm vi |
| --- | --- | --- |
| Scheduled replay | Bắt dữ liệu đến muộn trong khoảng gần đây | Cửa sổ overlap hữu hạn |
| Retry invocation | Chạy lại job bị lỗi | Cùng schedule/window hoặc cùng tham số |
| Backfill | Tính lại dữ liệu lịch sử theo yêu cầu | Khoảng thời gian chỉ định, có tiến độ |
| Rebuild | Tạo lại toàn bộ bảng/measurement aggregate | Phạm vi lớn, có staging và kiểm tra trước cutover |

Không dùng một task chạy mỗi phút để backfill nhiều tháng. Backfill cần batch hữu hạn, checkpoint và khả năng tiếp tục từ khoảng thời gian đã hoàn tất.

### 8.2. Chọn lại cùng input range khi retry

Mỗi lần chạy nên xác định được:
- Start và stop của cửa sổ.
- Window size và origin.
- Tag dimensions.
- Phiên bản công thức aggregate.
- Thời điểm bắt đầu/kết thúc chạy.
- Số point nguồn và số point đầu ra.

Nếu retry tính lại theo now() mới mà không giữ start/stop ban đầu, phạm vi đầu vào có thể khác lần chạy lỗi. Hãy lưu lại tham số cửa sổ hoặc tái tạo chúng từ schedule time một cách xác định.

### 8.3. Tránh cộng dồn kết quả của lần chạy trước

Nếu lần đầu tính sum 100 và lần replay tính lại sum 120 cho cùng cửa sổ, kết quả đúng là 120. Không cộng 100 + 120. Nếu nghiệp vụ thật sự cần tăng dần theo delta, phải thiết kế rõ checkpoint/offset của nguồn và bảo đảm mỗi event chỉ được áp dụng một lần; không suy ra điều đó từ việc task chạy định kỳ.

### 8.4. Partial failure và ghi theo batch

Một job có thể xử lý nhiều host hoặc nhiều cửa sổ. Nếu ghi một phần rồi gặp lỗi:
- Trong 1.x/2.x, retry cùng point identity có thể cập nhật lại các field đã ghi.
- Trong 3 Core, retry nên tạo revision mới; consumer chọn revision mới nhất theo window key.
- Ghi log số hàng đã query, số hàng đã ghi và khoảng thời gian đang xử lý.
- Không đánh dấu một khoảng là final chỉ vì plugin đã bắt đầu chạy.

Nếu cần một lần publish nguyên tử cho cả batch, phải dùng cơ chế staging/validation và chuyển consumer sau khi batch hoàn tất; không giả định nhiều write line protocol được commit như một transaction toàn bộ.

### 8.5. Backfill theo lát thời gian

Ví dụ cần backfill 7 ngày dữ liệu, chia thành batch 1 giờ:
- Batch 1: [00:00, 01:00).
- Batch 2: [01:00, 02:00).
- ...
- Batch cuối: [23:00, 24:00).

Sau mỗi batch:
1. Ghi trạng thái hoàn tất cùng start/stop.
2. Đối chiếu số bucket, sample count và các tag group.
3. Chỉ tiến sang batch tiếp theo khi kết quả hợp lệ.
4. Nếu retry, chạy lại đúng start/stop của batch lỗi.
5. Sau khi backfill hoàn tất, so sánh một số cửa sổ với raw trước khi công bố aggregate.

## 9. Kiểm tra chất lượng và giám sát job

### 9.1. Theo dõi freshness và task lag

Các chỉ số nên theo dõi:
- Scheduled time so với actual start time.
- Actual finish time và execution duration.
- Window stop mới nhất đã tổng hợp.
- Khoảng cách giữa event-time watermark và latest finalized window.
- Số point nguồn trong mỗi cửa sổ.
- Số point aggregate đã ghi.
- Số lần replay/retry và số cửa sổ được sửa.
- Số điểm đến muộn hơn allowed lateness.

Không chỉ theo dõi “task success”. Một task có thể chạy thành công nhưng truy vấn sai time range hoặc không có dữ liệu đầu vào.

### 9.2. Giữ sample_count và nguồn gốc aggregate

Khi có thể, lưu `sample_count` cùng mean/min/max/sum. Một cửa sổ có mean 42 với 30 mẫu khác với cửa sổ mean 42 chỉ có 1 mẫu. Sample count giúp phát hiện ingest thiếu hoặc aggregate bất thường.

Có thể lưu thêm metadata như:
- `window_start`/`window_end`.
- `sample_count`.
- `late_sample_count`.
- `computed_at` hoặc revision timestamp.
- `aggregation_version`.
- `source_watermark` hoặc mốc đã xử lý.

Không đưa `run_id` có giá trị mới cho mọi lần chạy thành tag của bảng rollup 1.x/2.x nếu mục tiêu là overwrite cùng point; nó sẽ làm tăng series. Trong 3 Core, revision timestamp có thể nằm ở timestamp point và window start là field để truy vấn phiên bản.

### 9.3. Kiểm tra tính đầy đủ và tính hợp lý

Một số kiểm tra:
- Số bucket output có khớp số cửa sổ dự kiến không?
- `sample_count` có thấp bất thường so với cadence không?
- Tổng count/sum có khớp raw trong khoảng mẫu không?
- Có host/tag group nào biến mất bất thường sau replay không?
- Có timestamp output lệch origin hoặc lệch timezone không?
- Có cửa sổ nào bị xử lý hai lần nhưng tạo hai series thay vì cập nhật không?
- Có điểm đến muộn vượt quá replay horizon không?

Với counter, cần tính delta/rate và xử lý reset đúng. Không dùng sum của giá trị counter tích lũy qua các lần lấy mẫu như thể đó là số event mới.

### 9.4. Ghi log có thể điều tra

Log tối thiểu nên có task/trigger name, start/stop, số hàng đọc, số hàng ghi, thời lượng, lỗi và retry count. Trong InfluxDB 3 Processing Engine, có thể dùng `influxdb3_local.info()`, `warn()` và `error()`; log được lưu trong `system.processing_engine_logs`.

Trong InfluxDB 2.x, xem task run logs để kiểm tra lần chạy, trạng thái và lỗi. Trong InfluxDB 1.x, dùng `SHOW CONTINUOUS QUERIES` để kiểm kê CQ và theo dõi vận hành của server.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Aggregate thiếu point dù task thành công | Job chạy trước khi dữ liệu đến | Tăng execution offset hoặc replay horizon |
| Point đến muộn bị ghi vào bucket mới | Dùng arrival time thay event time | Bucket theo timestamp sự kiện |
| Một point bị tính hai lần | Cộng kết quả cũ với kết quả replay | Tính lại từ nguồn và ghi cùng identity ở 1.x/2.x |
| Mỗi lần chạy tạo thêm series | Gắn run ID hoặc processing time vào tag | Giữ tag set ổn định; dùng revision pattern riêng cho 3.x |
| Field cũ vẫn xuất hiện sau rerun | Duplicate write hợp nhất field set, không xóa field vắng mặt | Xóa có phạm vi hoặc rebuild staging khi cần thay toàn bộ schema |
| Flux Task chạy trễ nhưng query lệch cửa sổ | Hiểu nhầm task offset là aggregateWindow offset | Tính range theo mốc lịch gốc; căn window riêng |
| CQ không backfill ngày cũ | CQ chỉ chạy trên dữ liệu real-time | Chạy INTO query thủ công với time range cụ thể |
| InfluxDB 3 Core trả một trong hai aggregate revision | Duplicate overwrite không xác định | Dùng append-only revision timestamp và query latest |
| Task chạy đúng lịch nhưng dữ liệu vẫn thiếu | Task schedule không được đảm bảo chạy đúng chính xác giờ hoặc source chưa ingest xong | Theo dõi run logs, watermark và freshness |
| Backfill thất bại giữa chừng | Không có checkpoint hoặc batch quá lớn | Chia lát thời gian, lưu start/stop và tiếp tục từ batch lỗi |
| Mean dài hạn sai | Trung bình của các mean không có trọng số | Lưu sum/count và tính mean có trọng số |
| Một cửa sổ không có output | Không có point nguồn hoặc selector/aggregate bỏ empty window | Phân biệt missing với zero; kiểm tra sample_count và createEmpty |
| Hai job cùng sửa một cửa sổ | Lịch chồng lấn hoặc async concurrency | Tuần tự hóa, khóa phạm vi hoặc dùng revision có thứ tự rõ ràng |

## 11. Bài lab: xử lý một sensor đến muộn

### 11.1. Dữ liệu đầu vào

Một sensor gửi nhiệt độ mỗi phút. Cửa sổ aggregate là 5 phút. Dữ liệu có event time:

| Event time | temp_c | Arrival time |
| --- | ---: | --- |
| 09:00 | 20 | 09:00:02 |
| 09:01 | 21 | 09:01:01 |
| 09:02 | 22 | 09:02:02 |
| 09:03 | 23 | 09:03:03 |
| 09:04 | 24 | 09:12:00 |
| 09:05 | 25 | 09:05:01 |
| 09:06 | 26 | 09:06:02 |

Point 09:04 đến trễ 8 phút. Nếu job tính cửa sổ [09:00, 09:05) trước 09:12, kết quả lần đầu chỉ dùng 4 mẫu:

\[
(20 + 21 + 22 + 23) / 4 = 21.5
\]

Sau khi point 09:04 đến, kết quả đúng của cửa sổ là:

\[
(20 + 21 + 22 + 23 + 24) / 5 = 22
\]

### 11.2. Chọn chính sách

Giả sử:
- Window: 5 phút.
- Schedule: mỗi 5 phút.
- Allowed lateness: 10 phút.
- Execution offset: 10 phút.
- Replay bổ sung: 10 phút.

Job cần đọc lại ít nhất 15 phút đã đóng ở mỗi lần chạy. Với Flux Task/Processing Engine ví dụ có độ trễ thực thi 10 phút, nếu callback chạy lúc 09:20 thì stop được căn về 09:10 và replay từ 08:55 đến 09:10; cửa sổ [09:00, 09:05) được tính lại với đủ 5 mẫu. Với CQ 1.x, RESAMPLE tự tạo time range theo now và FOR; lần chạy lúc 09:15 với FOR 15m cũng bao phủ [09:00, 09:15), gồm cửa sổ cần sửa.

### 11.3. Đối chiếu theo phiên bản

- **InfluxDB 1.x:** cấu hình CQ với `RESAMPLE EVERY 5m FOR 15m`; lần chạy sau ghi lại point có cùng timestamp/tag và cập nhật mean từ 21.5 thành 22.
- **InfluxDB 2.x:** cấu hình Flux Task với every 5m, offset 10m; dùng range có stop tại mốc lịch gốc và start lùi thêm replay horizon; `to()` ghi lại cùng output identity.
- **InfluxDB 3 Core:** scheduled plugin truy vấn lại cửa sổ bằng SQL DATE_BIN; ghi revision mới với timestamp tính mới và `window_start_ns` giữ khóa cửa sổ; query latest revision trả mean 22.

### 11.4. Kiểm tra kết quả

- [ ] Cửa sổ 09:00–09:05 có sample_count = 5.
- [ ] Mean sau replay bằng 22.
- [ ] Cửa sổ 09:05–09:10 vẫn có dữ liệu riêng và không bị gộp nhầm.
- [ ] Replay không làm tăng tổng sample count thành 9 hoặc 10.
- [ ] Tag host/device giữ nguyên.
- [ ] Timestamp output được căn cùng origin và timezone.
- [ ] Trong InfluxDB 3, query latest revision chọn phiên bản mới có computed_at mới nhất.
- [ ] Log ghi lại start, stop, số hàng đọc/ghi và kết quả kiểm tra.

## 12. Bài tập tự kiểm tra

### Bài 1 — Event time và arrival time

Một point có event time 10:02 nhưng đến InfluxDB lúc 10:14. Khi tổng hợp theo cửa sổ 5 phút, point thuộc cửa sổ nào?

**Đáp án:** Thuộc [10:00, 10:05) vì bucket theo event time. Arrival time chỉ cho biết point đến trễ 12 phút.

### Bài 2 — Chọn replay horizon

Task chạy mỗi 5 phút, allowed lateness 10 phút và margin 5 phút. Replay horizon tối thiểu theo quy tắc thực dụng là bao nhiêu?

**Đáp án:** 20 phút (F + L + M = 5 + 10 + 5). Cần căn stop về cửa sổ đã đóng và tính lại theo execution offset.

### Bài 3 — Cửa sổ nửa mở

Point có timestamp đúng 10:05 thuộc cửa sổ [10:00, 10:05) hay [10:05, 10:10)?

**Đáp án:** Thuộc [10:05, 10:10), vì stop của cửa sổ trước là exclusive.

### Bài 4 — CQ RESAMPLE

CQ group theo 5 phút, EVERY 5m và FOR 15m. Mỗi lần chạy đọc lại bao nhiêu cửa sổ 5 phút?

**Đáp án:** Ba cửa sổ 5 phút trong phạm vi FOR 15 phút. Các cửa sổ cũ được tính lại khi còn trong phạm vi replay.

### Bài 5 — CQ backfill

Vì sao thêm WHERE time >= ... vào định nghĩa CQ không làm CQ backfill dữ liệu lịch sử?

**Đáp án:** CQ tự tạo time range real-time khi chạy và bỏ qua time filter do người dùng khai báo. Backfill cần một INTO query thủ công với time range cụ thể.

### Bài 6 — Flux task offset

Task every 5m, offset 10m. offset trong option task có làm aggregateWindow dịch ranh giới cửa sổ 10 phút không?

**Đáp án:** Không. Task offset trì hoãn execution nhưng giữ time range theo mốc lịch gốc. Muốn dịch ranh giới bucket, dùng aggregateWindow(offset: ...), đây là một khái niệm khác.

### Bài 7 — Duplicate point trong 1.x/2.x

Lần đầu ghi mean_usage=42 và sample_count=30. Lần rerun chỉ ghi mean_usage=47 với cùng measurement, tag set và timestamp. Field nào còn sau ghi?

**Đáp án:** mean_usage được cập nhật thành 47; sample_count cũ vẫn còn do duplicate writes hợp nhất field set chứ không xóa field bị bỏ khỏi lần ghi mới.

### Bài 8 — Duplicate point trong 3 Core

Hai lần chạy ghi cùng table, tag set và timestamp nhưng mean_usage lần lượt là 42 và 47. Có thể chắc chắn giá trị cuối là 47 không?

**Đáp án:** Không. InfluxDB 3 Core không đảm bảo thứ tự thắng khi overwrite duplicate point. Dùng append-only revision với timestamp duy nhất và truy vấn latest revision.

### Bài 9 — Retry sau partial failure

Một plugin đã ghi một phần aggregate rồi gặp lỗi và được retry. Vì sao không thể mặc định retry chỉ chạy phần còn thiếu?

**Đáp án:** Retry có thể gọi lại cùng invocation và cùng phạm vi. Thiết kế phải an toàn khi xử lý lại toàn bộ range, dùng identity/revision và validation rõ ràng.

### Bài 10 — Trung bình nhiều cấp

Một rollup có mean 10 với 100 mẫu, rollup khác mean 20 với 10 mẫu. Mean kết hợp có phải 15 không?

**Đáp án:** Không. Mean có trọng số là (10×100 + 20×10) / 110 ≈ 10.91. Giữ sum/count để tổng hợp tiếp chính xác.

### Bài 11 — Cửa sổ không có dữ liệu

Một task không ghi point cho cửa sổ 10:00–10:05. Có thể tự kết luận nhiệt độ bằng 0 không?

**Đáp án:** Không. Có thể không có mẫu, nguồn ngừng gửi hoặc aggregate bỏ empty window. Cần sample_count, freshness và chính sách missing-data riêng.

### Bài 12 — Thay đổi tag dimension

Lần đầu rollup group theo host; sau đó đổi query group theo host và region. Vì sao rerun có thể để lại point cũ?

**Đáp án:** Tag set mới tạo series identity khác. Ghi point mới không tự xóa series cũ; cần migration/rebuild hoặc delete có phạm vi.

## 13. Checklist trước khi đưa scheduled aggregation vào production

- [ ] Xác định timestamp của point là event time hay ingest time.
- [ ] Đo phân phối late-arrival theo nguồn và chọn allowed lateness.
- [ ] Chọn execution offset đủ chờ dữ liệu bình thường đến.
- [ ] Chọn replay horizon bao phủ chu kỳ, lateness và margin.
- [ ] Dùng ranh giới [start, stop) và timezone UTC nhất quán.
- [ ] Giữ window size, origin, timeSrc và tag dimensions ổn định.
- [ ] InfluxDB 1.x: kiểm tra CQ RESAMPLE, FOR và RP đích.
- [ ] InfluxDB 2.x: kiểm tra task every/offset, range và aggregateWindow.
- [ ] InfluxDB 3: kiểm tra Processing Engine, timezone schedule_time và chiến lược append-only revision.
- [ ] Đảm bảo cùng một input range có thể được chạy lại an toàn.
- [ ] Không cộng kết quả aggregate cũ vào kết quả replay.
- [ ] Theo dõi run logs, task lag, sample_count và late-beyond-policy.
- [ ] Có quy trình backfill riêng và checkpoint theo start/stop.
- [ ] Kiểm thử retry, partial failure và hai lần chạy chồng lấn trước production.

## 14. Ghi nhớ

- Bucket theo event time, không theo arrival time, nếu mục tiêu là thống kê thời điểm sự kiện thực sự xảy ra.
- Execution offset giúp đợi dữ liệu đến muộn; replay horizon giúp sửa lại các cửa sổ đã tính.
- Dùng cửa sổ nửa mở [start, stop), cùng timezone, origin và timestamp đại diện qua mọi lần chạy.
- InfluxDB 1.x CQ dùng RESAMPLE EVERY/FOR để xử lý lại các cửa sổ gần đây; CQ cơ bản không phải công cụ backfill.
- InfluxDB 2.x Flux Task dùng every/cron và offset; aggregateWindow offset chỉ dịch ranh giới bucket.
- InfluxDB 3 Core/Enterprise dùng Processing Engine scheduled Python trigger; plugin tự tính range và xử lý lateness.
- Duplicate writes trong 1.x/2.x cập nhật field key trùng nhưng giữ field cũ không được gửi lại.
- InfluxDB 3 Core không bảo đảm overwrite duplicate; dùng append-only revision và query latest.
- Retry và replay phải được thiết kế như những lần xử lý lặp có chủ đích, không giả định exactly-once.
- Backfill cần range hữu hạn, batch, checkpoint, validation và khả năng tiếp tục sau lỗi.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — InfluxQL Continuous Queries: basic syntax, RESAMPLE EVERY/FOR, scheduling và backfill](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/)
2. [InfluxDB 1 OSS — Frequently asked questions: duplicate points và field-set merge](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/)
3. [InfluxDB OSS v2 — Task configuration options: every, cron và offset](https://docs.influxdata.com/influxdb/v2/process-data/task-options/)
4. [InfluxDB OSS v2 — Get started with tasks: offset, range, aggregateWindow và to](https://docs.influxdata.com/influxdb/v2/process-data/get-started/)
5. [Flux — aggregateWindow(): every, period, offset, timeSrc, timeDst và createEmpty](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/)
6. [Flux — range(): start inclusive và stop exclusive](https://docs.influxdata.com/flux/v0/stdlib/universe/range/)
7. [InfluxDB OSS v2 — Handle duplicate data points: field-set union và overwrite](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/)
8. [InfluxDB 3 Core — Line protocol: duplicate points và overwrite không xác định](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
9. [InfluxDB 3 Core — Processing Engine: scheduled triggers và plugin API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/)
10. [InfluxDB 3 Core — Processing Engine Python API: schedule_time, query, write và LineBuilder](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/)
11. [InfluxDB 3 Core — SQL aggregation: DATE_BIN và GROUP BY time](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/)
12. [InfluxDB 3 Core — SQL window functions: ROW_NUMBER và PARTITION BY](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/)

*Nội dung so sánh InfluxDB OSS 1.x, OSS 2.x, 3 Core và 3 Enterprise. Các thời gian lateness/offset trong ví dụ là giả định để minh họa; hãy đo độ trễ nguồn và kiểm thử đúng release/edition trước khi triển khai. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*


