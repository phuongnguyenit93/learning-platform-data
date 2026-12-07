# Phân biệt trung bình theo mẫu và trung bình có trọng số thời gian

> **Chương:** Tính đúng đắn dữ liệu. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học phân biệt trung bình số học của các lần đo với trung bình theo thời gian mà một giá trị đại diện trong một khoảng quan sát. Trọng tâm là sai lệch khi lấy mẫu không đều, hai mô hình ước lượng phổ biến (giữ giá trị đến lần đo tiếp theo và nội suy tuyến tính), cách tính bằng công thức, lựa chọn phù hợp với gauge/state/counter, cùng các cách triển khai bằng Flux, InfluxQL và SQL của InfluxDB 3.

## 1. Mục tiêu và phạm vi

Một cảm biến nhiệt độ có thể gửi dữ liệu mỗi phút khi môi trường ổn định, nhưng gửi dày hơn khi phát hiện biến động. Một thiết bị công nghiệp có thể chỉ gửi trạng thái khi trạng thái thay đổi. Một hệ thống giám sát có thể mất kết nối trong vài phút rồi gửi lại một loạt điểm. Trong các trường hợp này, câu hỏi “nhiệt độ trung bình trong một giờ là bao nhiêu?” không nhất thiết được trả lời đúng bằng cách cộng các giá trị rồi chia cho số mẫu.

Hai phép tính thường bị nhầm lẫn:

- **Trung bình theo mẫu (sample mean):** mỗi lần đo có trọng số bằng nhau.
- **Trung bình có trọng số thời gian (time-weighted average):** mỗi giá trị được cân theo khoảng thời gian mà nó đại diện.

Sau bài này, người học có thể:

1. Phân biệt câu hỏi “trung bình của các lần đo” với “giá trị trung bình trong suốt thời gian”.
2. Giải thích vì sao lấy mẫu không đều có thể làm sample mean lệch khỏi mức trung bình theo thời gian.
3. Tính sample mean và time-weighted average từ cùng một chuỗi điểm.
4. Phân biệt mô hình giữ giá trị (step/last observation carried forward) với nội suy tuyến tính.
5. Chọn mô hình phù hợp cho gauge, trạng thái, setpoint, counter và event.
6. Xử lý khoảng trống, biên cửa sổ, dữ liệu đến muộn và timestamp trùng.
7. Dùng `timeWeightedAvg()` trong Flux, hiểu vai trò `INTEGRAL()` trong InfluxQL và xây dựng phép tính từ `LAG()` trong SQL InfluxDB 3.
8. Báo cáo mức độ bao phủ thời gian và giả định tính toán để tránh tạo ra một con số có vẻ chính xác nhưng không phản ánh dữ liệu.

**Phạm vi:** tập trung vào tính đúng đắn của hai loại trung bình trong dữ liệu chuỗi thời gian. Bài không đi sâu vào thiết kế schema, downsampling tổng quát, dashboard hay cảnh báo. Các ví dụ SQL và Flux là hướng dẫn; hãy xác minh chức năng có trong đúng phiên bản/edition đang chạy.

## 2. Hai câu hỏi thống kê khác nhau

### 2.1. Trung bình theo mẫu

Với n lần đo có giá trị x₁, x₂, …, xₙ, trung bình số học là:

\[
\bar{x}_{sample} = \frac{1}{n}\sum_{i=1}^{n}x_i
\]

Mỗi lần đo đóng góp như nhau, bất kể hai lần đo cách nhau một giây hay một giờ.

Ví dụ: ba lần đo lần lượt là 10, 20 và 30. Sample mean bằng:

\[
(10+20+30)/3 = 20
\]

Đây là câu trả lời đúng nếu mục tiêu là trung bình của ba bản ghi hoặc trung bình của các lần kiểm tra đã thực hiện.

### 2.2. Trung bình theo thời gian

Nếu x(t) biểu diễn giá trị theo thời gian trong khoảng [T₀,T₁], trung bình theo thời gian là:

\[
\bar{x}_{time} =
\frac{1}{T_1-T_0}\int_{T_0}^{T_1}x(t)\,dt
\]

Một giá trị kéo dài 50 phút có ảnh hưởng lớn hơn một giá trị chỉ tồn tại 10 giây. Đại lượng này phù hợp khi câu hỏi là “thiết bị đã hoạt động ở mức nào trong suốt khoảng thời gian?” hoặc “nhiệt độ trung bình mà môi trường trải qua là bao nhiêu?”.

Để tính từ các điểm rời rạc, phải đưa ra giả định về đường đi của x(t) giữa hai lần đo. Không có một cách nội suy đúng cho mọi loại dữ liệu:

- Với trạng thái hoặc setpoint giữ nguyên cho đến khi có thông báo mới, mô hình bậc thang/giữ giá trị thường hợp lý.
- Với đại lượng vật lý biến đổi liên tục và có thể xấp xỉ tuyến tính giữa các lần đo, mô hình nội suy tuyến tính có thể phù hợp.

Time-weighted average vì thế là một ước lượng dựa trên mô hình, không phải phép tính loại bỏ mọi bất định của dữ liệu.

## 3. Vì sao sample mean sai lệch khi lấy mẫu không đều?

### 3.1. Ví dụ cùng một chuỗi điểm

Giả sử cảm biến ghi ba điểm trong khoảng từ 08:00 đến 08:09:

| Thời điểm | Giá trị | Khoảng tới điểm kế tiếp |
| --- | ---: | ---: |
| 08:00 | 10 | 1 phút |
| 08:01 | 20 | 8 phút |
| 08:09 | 20 | Kết thúc |

Sample mean:

\[
\bar{x}_{sample}=(10+20+20)/3=16.67
\]

Nếu coi mỗi giá trị được giữ đến lần đo tiếp theo (LOCF), giá trị 10 đại diện một phút; giá trị 20 đại diện tám phút:

\[
\bar{x}_{step}=\frac{10\times1+20\times8}{1+8}
=\frac{170}{9}=18.89
\]

Nếu giả định giá trị biến thiên tuyến tính giữa các điểm, diện tích mỗi đoạn là hình thang:

\[
A_1=\frac{10+20}{2}\times1=15
\]

\[
A_2=\frac{20+20}{2}\times8=160
\]

\[
\bar{x}_{linear}=\frac{15+160}{9}=19.44
\]

| Phương pháp | Kết quả | Ý nghĩa |
| --- | ---: | --- |
| Sample mean | 16.67 | Trung bình của ba bản ghi |
| Time-weighted, giữ giá trị | 18.89 | Trung bình nếu mỗi giá trị giữ tới lần đo sau |
| Time-weighted, tuyến tính | 19.44 | Trung bình diện tích hình thang giữa các điểm |

Ba kết quả khác nhau dù sử dụng cùng ba điểm. Chênh lệch không phải lỗi số học; mỗi phép tính trả lời một câu hỏi khác nhau.

### 3.2. Lấy mẫu dày ở thời điểm bất thường làm sample mean bị kéo lệch

Giả sử một cảm biến chỉ gửi một mẫu mỗi 10 phút khi máy chạy ổn định, nhưng gửi một mẫu mỗi giây khi có rung động bất thường. Trong một giờ:

- Phần lớn thời gian máy chạy bình thường và có ít mẫu.
- Một khoảng ngắn rung động mạnh tạo ra hàng trăm mẫu.

Sample mean cho mỗi bản ghi một phiếu ngang nhau nên khoảng rung động được lấy mẫu dày có thể chi phối kết quả. Nếu câu hỏi là “máy rung mạnh trong bao nhiêu phần thời gian?”, cần time weighting và mô hình đại diện phù hợp.

### 3.3. Khi nào sample mean vẫn là đáp án đúng?

Sample mean không phải phép tính kém hơn. Nó phù hợp khi:

- Mục tiêu là trung bình của các lần đo thực tế, ví dụ trung bình kết quả kiểm định từng sản phẩm.
- Lấy mẫu đều đặn và mỗi điểm đại diện một khoảng thời gian gần bằng nhau.
- Mỗi mẫu có ý nghĩa thống kê ngang nhau theo thiết kế thí nghiệm.
- Cần thống kê phân phối của các bản ghi, không phải mức phơi nhiễm theo thời gian.

Nếu lịch lấy mẫu được thiết kế có chủ đích để lấy nhiều mẫu ở vùng quan trọng, sample mean có thể phản ánh phân phối các lần quan sát theo thiết kế; nó không nhất thiết đại diện cho thời gian thực.

## 4. Công thức rời rạc và các mô hình nội suy

Giả sử có các điểm theo thời gian tăng dần:

\[
(t_0,x_0),(t_1,x_1),\ldots,(t_n,x_n)
\]

với Δtᵢ = tᵢ₊₁ − tᵢ.

### 4.1. Mô hình bậc thang: giữ giá trị quan sát gần nhất

Nếu giá trị xᵢ được giữ trong khoảng từ tᵢ đến trước tᵢ₊₁, diện tích là:

\[
A_i=x_i\Delta t_i
\]

Trung bình theo mô hình giữ giá trị:

\[
\bar{x}_{step}=
\frac{\sum_{i=0}^{n-1}x_i\Delta t_i}
{\sum_{i=0}^{n-1}\Delta t_i}
\]

Đây là mô hình phù hợp với:

- Trạng thái `on/off`, `healthy/unhealthy` được gửi khi thay đổi.
- Setpoint của máy cho đến khi operator đổi giá trị.
- Một số hệ thống lưu mẫu kiểu sample-and-hold.
- Trạng thái kết nối hoặc trạng thái vận hành có hiệu lực từ thời điểm phát sinh.

Phải xác định điểm được hiểu là trạng thái bắt đầu có hiệu lực từ timestamp của nó. Nếu timestamp biểu diễn thời điểm kết thúc hiệu lực, cần đổi quy ước trước khi áp dụng công thức.

### 4.2. Mô hình tuyến tính: quy tắc hình thang

Nếu giả định giá trị biến đổi tuyến tính giữa hai điểm, diện tích đoạn là:

\[
A_i=\frac{x_i+x_{i+1}}{2}\Delta t_i
\]

Trung bình tuyến tính:

\[
\bar{x}_{linear}=
\frac{\sum_{i=0}^{n-1}
\left(\frac{x_i+x_{i+1}}{2}\right)\Delta t_i}
{\sum_{i=0}^{n-1}\Delta t_i}
\]

Đây là quy tắc hình thang (trapezoidal rule). Nó phù hợp hơn khi đại lượng được giả định thay đổi liên tục, chẳng hạn nhiệt độ, áp suất hoặc tốc độ, nếu khoảng giữa hai mẫu đủ ngắn và không có biến cố đột ngột.

### 4.3. Hai mô hình không thể thay thế tùy tiện

| Đặc điểm | Giữ giá trị (step/LOCF) | Tuyến tính |
| --- | --- | --- |
| Giả định | Giá trị cũ tiếp tục có hiệu lực tới lần cập nhật kế tiếp | Giá trị thay đổi đều giữa hai lần đo |
| Diện tích đoạn | xᵢ × Δtᵢ | (xᵢ + xᵢ₊₁) × Δtᵢ / 2 |
| Phù hợp | State, setpoint, trạng thái rời rạc | Gauge liên tục, tín hiệu biến thiên mượt |
| Rủi ro | Giữ giá trị cũ quá lâu khi mất dữ liệu | Làm mượt qua bước nhảy hoặc sự kiện đột ngột |

Ví dụ trạng thái `ON` lúc 08:00 và `OFF` lúc 08:30: nếu timestamp là thời điểm đổi trạng thái, mô hình giữ giá trị cho biết thiết bị ON trong 30 phút. Nội suy tuyến tính giữa hai giá trị boolean không có ý nghĩa vật lý.

Ngược lại, với nhiệt độ 20°C lúc 08:00 và 24°C lúc 08:10, nội suy tuyến tính cho rằng nhiệt độ tăng dần trong 10 phút. Mô hình giữ giá trị cho rằng nhiệt độ bằng 20°C cho tới đúng 08:10 rồi đổi sang 24°C. Cần chọn theo đặc tính cảm biến và mục tiêu phân tích.

## 5. Ví dụ theo từng loại dữ liệu

### 5.1. Gauge: nhiệt độ, áp suất, CPU utilization

Gauge thể hiện một mức đo tại thời điểm lấy mẫu. Nếu chu kỳ lấy mẫu ổn định, sample mean thường là thống kê dễ hiểu. Nếu lấy mẫu không đều, time-weighted average có thể phù hợp hơn cho câu hỏi mức trung bình trong thời gian.

Với nhiệt độ môi trường:

- Dùng nội suy tuyến tính khi cảm biến lấy mẫu đủ thường xuyên và nhiệt độ không nhảy đột ngột.
- Dùng giữ giá trị khi dữ liệu là snapshot và nghiệp vụ coi lần đo có hiệu lực cho tới lần cập nhật tiếp theo.
- Nếu sensor mất kết nối 30 phút, không mặc định nhiệt độ cuối cùng vẫn đúng trong cả 30 phút; đặt ngưỡng tuổi dữ liệu tối đa.

### 5.2. Trạng thái rời rạc và setpoint

Với trạng thái máy, mỗi thay đổi tạo event mới. Time-weighted average của biến boolean 0/1 có thể biểu diễn tỷ lệ thời gian ở trạng thái 1:

\[
\text{tỷ lệ ON}=
\frac{\text{thời gian ON}}{\text{thời gian được đánh giá}}
\]

Ví dụ thiết bị ON 45 phút trong cửa sổ một giờ thì tỷ lệ ON là 75%. Sample mean của các event trạng thái không có ý nghĩa tương tự, vì event có thể xảy ra nhiều lần trong một thời gian rất ngắn.

### 5.3. Counter tích lũy

Counter như tổng số byte, số request hoặc số lần khởi động thường tăng theo thời gian và có thể reset. Trung bình các giá trị counter thô thường không trả lời câu hỏi lưu lượng trung bình.

Nếu cần tốc độ trung bình, tính delta counter chia cho thời gian:

\[
\text{rate}=\frac{x_{i+1}-x_i}{t_{i+1}-t_i}
\]

Sau đó xử lý reset, rollover, giá trị âm hoặc điểm bị mất theo quy tắc của counter. Không áp dụng công thức time-weighted average của gauge trực tiếp cho counter tích lũy.

### 5.4. Event count và sự kiện hiếm

Đối với event, các câu hỏi thường là số sự kiện, tần suất mỗi phút/giờ hoặc thời gian giữa các sự kiện. `COUNT` và rate phù hợp hơn sample mean của một field event. Nếu event mang trạng thái có hiệu lực kéo dài, hãy mô hình hóa rõ thời gian hiệu lực rồi tính tỷ lệ thời gian.

## 6. Biên thời gian, khoảng trống và dữ liệu không đầy đủ

### 6.1. Phải xác định chính xác khoảng cần tính

Time-weighted average luôn gắn với một khoảng [T₀,T₁]. Cần thống nhất:

- T₀ và T₁ theo UTC hay múi giờ nghiệp vụ.
- Điểm đúng tại T₀/T₁ được xử lý thế nào.
- Có dùng điểm trước T₀ để xác định giá trị đang có hiệu lực tại đầu khoảng không.
- Có dùng điểm sau T₁ để nội suy ngược về cuối khoảng không.
- Thời gian thiếu dữ liệu có được tính vào mẫu số hay bị loại khỏi coverage.

Không thể coi trung bình của các đoạn quan sát được là trung bình của toàn bộ cửa sổ nếu còn khoảng thời gian không được bao phủ.

### 6.2. Điểm trước và sau cửa sổ

Với mô hình giữ giá trị, muốn tính từ T₀, thường cần biết trạng thái gần nhất trước hoặc đúng T₀; nếu không, không biết giá trị nào đang có hiệu lực ở đầu cửa sổ.

Với mô hình tuyến tính, nếu T₀ nằm giữa hai điểm, cần hai đầu mút để nội suy giá trị tại T₀. Tương tự, nếu T₁ nằm giữa hai điểm, cần điểm sau T₁ để nội suy đến biên.

Quy trình chính xác cần cắt (clip) các đoạn về đúng [T₀,T₁], không cộng cả đoạn nằm ngoài cửa sổ. Không tự ngoại suy trước điểm đầu hoặc sau điểm cuối nếu chưa có chính sách rõ ràng.

### 6.3. Khoảng trống dài và stale value

Giả sử sensor gửi mẫu lúc 08:00, sau đó mất kết nối đến 09:00. Nếu giữ giá trị cuối cùng trong toàn bộ một giờ, kết quả sẽ giả định mức đo không thay đổi dù không có bằng chứng.

Các cách xử lý phổ biến:

1. **Giới hạn khoảng giữ:** chỉ giữ giá trị trong một TTL hoặc `max_gap` đã quy định; sau đó đánh dấu không có coverage.
2. **Bỏ đoạn quá dài:** không cộng diện tích đoạn vượt ngưỡng, đồng thời báo coverage thấp.
3. **Đánh dấu chất lượng:** trả cả average và coverage để người dùng biết kết quả chỉ dựa trên một phần cửa sổ.
4. **Dùng mô hình domain-specific:** với state có event thay đổi, giá trị cũ có thể hợp lệ đến event tiếp theo; với sensor liên tục, một khoảng mất dữ liệu dài có thể không được nội suy.

Không thay khoảng trống bằng 0 trừ khi 0 thật sự là giá trị đo. “Không có mẫu” khác “giá trị bằng 0”.

### 6.4. Báo cáo coverage

Nên tính thêm:

\[
\text{coverage}=
\frac{\text{thời lượng các đoạn hợp lệ}}
{T_1-T_0}
\]

Ví dụ average được tính trên 45 phút dữ liệu hợp lệ trong cửa sổ 60 phút thì coverage là 75%. Cần quyết định liệu có công bố average đó hay trả trạng thái không đủ dữ liệu.

### 6.5. Timestamp trùng, sai thứ tự và đến muộn

Trước khi tính:

- Sắp xếp điểm theo timestamp tăng dần trong từng series.
- Xác định quy tắc khi nhiều bản ghi cùng timestamp; không tạo đoạn có Δt = 0.
- Kiểm tra dữ liệu đến muộn có làm thay đổi kết quả của cửa sổ đã tính hay không.
- Phân biệt event time (thời điểm đo/phát sinh) với ingestion time (thời điểm server nhận).
- Loại hoặc xử lý giá trị null theo chính sách đã chọn.

Phải tính riêng theo từng series/tag set (ví dụ `site`, `device`, `sensor`). Không ghép hai cảm biến khác nhau vào một chuỗi chỉ vì timestamp gần nhau.

## 7. Thực hiện trên InfluxDB OSS 2.x bằng Flux

### 7.1. timeWeightedAvg()

Flux có hàm `timeWeightedAvg()` để tính trung bình có trọng số thời gian của các giá trị khác null trong cột `_value` cho mỗi input table. Tài liệu Flux mô tả thời gian được cân theo tích phân tuyến tính (linearly interpolated integral); tham số `unit` là bắt buộc.

Ví dụ:

~~~flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> timeWeightedAvg(unit: 1s)
~~~

Kết quả trả một giá trị `_value` dạng float cho mỗi table. Group key mặc định của `from()` thường tách các tag/series; vì vậy hãy kiểm tra group key để chắc chắn mỗi table đúng là một sensor/chuỗi cần tính. Nếu đã dùng `group()` trước đó, kiểm tra lại cách nhóm để không gộp nhiều thiết bị vào cùng một phép tính.

`timeWeightedAvg()` là lựa chọn trực tiếp khi giả định nội suy tuyến tính phù hợp. Không dùng nó cho trạng thái boolean hoặc setpoint kiểu giữ giá trị nếu semantics yêu cầu mô hình bậc thang.

### 7.2. integral() và timeWeightedAvg() khác nhau

`integral()` tính diện tích dưới đường cong theo một đơn vị thời gian; nó không tự trả về trung bình đã chuẩn hóa theo thời lượng. Hàm nhận:

- `unit`: đơn vị thời gian để chuẩn hóa diện tích.
- `column`: cột cần tích phân, mặc định `_value`.
- `timeColumn`: cột thời gian, mặc định `_time`.
- `interpolate`: mặc định không nội suy; có thể đặt `"linear"`.

Ví dụ:

~~~flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> integral(unit: 1s, interpolate: "linear")
~~~

Kết quả là diện tích theo đơn vị value·seconds (tùy `unit`). Muốn có trung bình theo thời gian, phải chia diện tích cho thời lượng tương ứng và bảo đảm cả hai cùng bao phủ đúng khoảng cần tính. `integral()` yêu cầu `_start` và `_stop` là cột thuộc group key.

`timeWeightedAvg()` đóng gói phép tính trung bình theo tích phân tuyến tính; `integral()` là công cụ lấy diện tích để tự chuẩn hóa hoặc dùng trong bài toán khác.

### 7.3. Không mặc định dùng aggregateWindow(mean)

Ví dụ:

~~~flux
data
    |> aggregateWindow(every: 5m, fn: mean)
~~~

`mean` trong `aggregateWindow` là trung bình số học của các điểm rơi vào từng cửa sổ. Nếu mỗi cửa sổ lấy mẫu không đều, kết quả không tự trở thành time-weighted average. Chọn `timeWeightedAvg()` hoặc một pipeline có mô hình trọng số rõ ràng nếu mục tiêu là trung bình theo thời gian.

## 8. Thực hiện trên InfluxDB 1.x/InfluxQL

### 8.1. MEAN() là trung bình số học

InfluxQL `MEAN(field)` trả về arithmetic mean của các field values. Ví dụ:

~~~sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND "sensor" = 'th-07';
~~~

Mỗi field value không null đóng góp như một mẫu. Nếu chu kỳ lấy mẫu không đều, `MEAN()` không tự cân trọng số theo khoảng thời gian.

### 8.2. INTEGRAL() trả diện tích, không phải MEAN()

InfluxQL `INTEGRAL(field[, unit])` tính diện tích dưới đường cong của các field values liên tiếp và chuẩn hóa theo `unit` (mặc định 1 giây). Ví dụ:

~~~sql
SELECT INTEGRAL("temperature_c", 1m)
FROM "environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND "sensor" = 'th-07';
~~~

Kết quả có đơn vị value·minute, không phải nhiệt độ trung bình. Về nguyên tắc, có thể chia diện tích cho tổng thời lượng được tích phân để thu được average trên đúng khoảng đó. Phải kiểm tra cách xử lý biên và khoảng trống của query; không lấy một integral bị giới hạn theo mẫu rồi chia cho cả giờ nếu diện tích không bao phủ đủ một giờ.

`INTEGRAL()` hỗ trợ field int64/float64 và không hỗ trợ `fill()`. Không nhầm `INTEGRAL()` với `MEAN()` hoặc coi nó là một hàm trả time-weighted average hoàn chỉnh.

## 9. Thực hiện trên InfluxDB 3 bằng SQL

### 9.1. AVG() là trung bình theo hàng

Trong SQL của InfluxDB 3 Core, `AVG(value)`/`MEAN(value)` là aggregate arithmetic trên các hàng được chọn:

~~~sql
SELECT
  sensor,
  AVG(temperature_c) AS sample_mean
FROM environment
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY sensor;
~~~

Nếu các sensor có số mẫu hoặc lịch lấy mẫu khác nhau, sample mean vẫn cho mỗi hàng trọng số ngang nhau trong nhóm tương ứng.

### 9.2. Dùng LAG() để tính thời lượng giữa các điểm

SQL window function `LAG()` lấy giá trị của hàng trước trong cùng partition. Kết hợp với `to_unixtime()` có thể tính thời gian giữa hai timestamp theo giây.

Ví dụ sau tính trung bình tuyến tính giữa các điểm liên tiếp trong phạm vi lấy mẫu. Nó tính trên đoạn từ điểm đầu tiên đến điểm cuối cùng có mặt trong cửa sổ; chưa tự mở rộng tới hai biên 08:00 và 09:00:

~~~sql
WITH ordered AS (
  SELECT
    site,
    sensor,
    time,
    temperature_c,
    LAG(time) OVER (
      PARTITION BY site, sensor
      ORDER BY time
    ) AS previous_time,
    LAG(temperature_c) OVER (
      PARTITION BY site, sensor
      ORDER BY time
    ) AS previous_value
  FROM environment
  WHERE
    time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
),
segments AS (
  SELECT
    site,
    sensor,
    to_unixtime(time) - to_unixtime(previous_time) AS duration_s,
    ((previous_value + temperature_c) / 2.0)
      * (to_unixtime(time) - to_unixtime(previous_time)) AS area_value_seconds
  FROM ordered
  WHERE previous_time IS NOT NULL
)
SELECT
  site,
  sensor,
  SUM(area_value_seconds) / SUM(duration_s) AS time_weighted_avg_linear,
  SUM(duration_s) AS covered_seconds
FROM segments
WHERE duration_s > 0
GROUP BY site, sensor;
~~~

Giải thích:

1. `LAG()` lấy timestamp và giá trị trước đó theo từng cặp `site/sensor`.
2. `to_unixtime()` đổi timestamp thành giây Unix để lấy `duration_s`.
3. Diện tích mỗi đoạn dùng quy tắc hình thang.
4. Tổng diện tích chia tổng thời lượng tạo time-weighted average tuyến tính.
5. `covered_seconds` cho biết phép tính thực sự bao phủ bao nhiêu giây giữa các điểm.

Đây là mẫu minh họa cho phép tính trên các đoạn giữa các mẫu. Với dữ liệu production, cần xử lý khoảng trống dài, timestamp trùng và biên cửa sổ như mục 6. Nếu cần một cửa sổ đầy đủ từ 08:00 tới 09:00, phải lấy thêm điểm lân cận ngoài cửa sổ nếu cần, cắt đoạn tại hai biên và tính diện tích đúng phần giao với cửa sổ.

### 9.3. Biến thể giữ giá trị (LOCF)

Nếu giá trị trước đó được coi là có hiệu lực cho đến timestamp hiện tại, diện tích đoạn dùng `previous_value * duration_s`:

~~~sql
WITH ordered AS (
  SELECT
    site,
    sensor,
    time,
    temperature_c,
    LAG(time) OVER (
      PARTITION BY site, sensor
      ORDER BY time
    ) AS previous_time,
    LAG(temperature_c) OVER (
      PARTITION BY site, sensor
      ORDER BY time
    ) AS previous_value
  FROM environment
  WHERE
    time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
),
segments AS (
  SELECT
    site,
    sensor,
    to_unixtime(time) - to_unixtime(previous_time) AS duration_s,
    previous_value
      * (to_unixtime(time) - to_unixtime(previous_time)) AS area_value_seconds
  FROM ordered
  WHERE previous_time IS NOT NULL
)
SELECT
  site,
  sensor,
  SUM(area_value_seconds) / SUM(duration_s) AS time_weighted_avg_step,
  SUM(duration_s) AS covered_seconds
FROM segments
WHERE duration_s > 0
GROUP BY site, sensor;
~~~

Chỉ dùng biến thể này khi timestamp của hàng hiện tại đánh dấu thời điểm giá trị mới bắt đầu có hiệu lực, và giá trị trước đó được giữ cho tới thời điểm đó.

### 9.4. Kiểm soát khoảng trống trong SQL

Có thể thêm điều kiện giới hạn `duration_s`, ví dụ chỉ chấp nhận đoạn không dài hơn 300 giây:

~~~sql
WHERE duration_s > 0 AND duration_s <= 300
~~~

Khi loại các đoạn dài, mẫu số `SUM(duration_s)` cũng giảm. Vì vậy phải trả `covered_seconds` hoặc coverage ratio bên cạnh average. Không được công bố average của các đoạn hợp lệ như thể nó đại diện toàn bộ một giờ nếu coverage thấp.

Tài liệu SQL InfluxDB 3 hiện liệt kê `LAG()`/`LEAD()` và `to_unixtime()`; không nên giả định có một aggregate time-weighted average chuyên dụng trong mọi release. Kiểm tra SQL function reference của đúng phiên bản trước khi dùng các hàm bổ sung.

## 10. So sánh cách triển khai theo thế hệ InfluxDB

| Thế hệ/ngôn ngữ | Sample mean | Time-weighted average | Ghi chú |
| --- | --- | --- | --- |
| InfluxDB 1.x InfluxQL | `MEAN()` | `INTEGRAL()` trả diện tích; tự chuẩn hóa theo thời lượng | Cần chú ý biên và coverage |
| InfluxDB OSS 2.x Flux | `mean()` | `timeWeightedAvg(unit:)` | Hàm chuyên dụng dùng tích phân nội suy tuyến tính |
| InfluxDB 3 Core SQL | `AVG()`/`MEAN()` | Dùng `LAG()` + time delta + diện tích đoạn | Cần tự chọn mô hình tuyến tính/step và xử lý biên |

Không chuyển máy móc query giữa các thế hệ. `MEAN`, `mean` và `AVG` có thể cùng là trung bình số học, nhưng các hàm tích phân/time-weighted có semantics và tham số khác nhau.

## 11. Lab: tính hai loại trung bình trên cùng một chuỗi

### 11.1. Dữ liệu mẫu

Sử dụng chuỗi ba điểm sau, với thời gian tương đối tính bằng phút từ đầu cửa sổ:

| t (phút) | value |
| ---: | ---: |
| 0 | 10 |
| 1 | 20 |
| 9 | 20 |

Khoảng quan sát giữa điểm đầu và cuối là 9 phút.

### 11.2. Tính sample mean

\[
\bar{x}_{sample}=(10+20+20)/3=16.67
\]

### 11.3. Tính trung bình theo mô hình giữ giá trị

\[
\bar{x}_{step}=(10\times1+20\times8)/9=18.89
\]

### 11.4. Tính trung bình theo mô hình tuyến tính

\[
\bar{x}_{linear}=
\frac{((10+20)/2)\times1+((20+20)/2)\times8}{9}
=19.44
\]

### 11.5. Thay đổi lịch lấy mẫu

Giữ nguyên trạng thái quan sát của hệ thống nhưng thêm nhiều bản ghi trùng giá trị 20 trong khoảng phút 1–9. Sample mean có thể thay đổi vì số hàng thay đổi, dù khoảng thời gian ở mức 20 gần như không đổi. Time-weighted average theo cùng mô hình thời gian không thay đổi nếu các điểm mới chỉ chia nhỏ đoạn có cùng giá trị.

### 11.6. Thử khoảng trống

Giả sử không có dữ liệu từ phút 1 đến phút 9 và không biết giá trị có tiếp tục ở mức 20 hay không. Tính LOCF qua toàn bộ 8 phút sẽ giả định giá trị 20 được giữ liên tục; tính tuyến tính sẽ giả định đường nối hai đầu. Cả hai đều là giả định. Thử đặt `max_gap` ngắn và quan sát coverage giảm.

### 11.7. Tiêu chí hoàn thành

- Tính đúng sample mean từ các bản ghi.
- Tính đúng time-weighted average theo mô hình step.
- Tính đúng time-weighted average theo mô hình tuyến tính.
- Giải thích được vì sao ba kết quả khác nhau.
- Nêu rõ giả định về khoảng trống và biên thời gian.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Trung bình thay đổi khi tần suất lấy mẫu thay đổi | Dùng sample mean cho lịch lấy mẫu không đều | Chọn time weighting nếu câu hỏi là trung bình theo thời gian |
| Time-weighted average quá cao/thấp sau mất kết nối | Giữ giá trị cuối qua khoảng trống dài | Đặt max_gap/TTL và báo coverage |
| Hai hệ thống cho hai average khác nhau | Một bên nội suy tuyến tính, bên kia giữ giá trị | Thống nhất interpolation model và khoảng thời gian |
| Average không khớp thời gian báo cáo | Không xử lý điểm trước/sau biên hoặc không clip đoạn | Tính đúng giao của từng đoạn với [T0,T1] |
| Trạng thái ON/OFF có average vô nghĩa | Dùng nội suy tuyến tính cho dữ liệu rời rạc | Dùng mô hình step và tính tỷ lệ thời gian ON |
| Counter có rate âm hoặc tăng đột biến | Counter reset/rollover hoặc out-of-order | Phát hiện reset, tính delta theo quy tắc counter |
| Chia cho tổng duration bằng 0 | Chỉ có một điểm hoặc timestamp trùng | Kiểm tra số điểm, loại đoạn duration <= 0 |
| Coverage thấp nhưng average vẫn được công bố như đủ giờ | Chỉ tính trên các đoạn còn dữ liệu | Trả coverage và áp ngưỡng chất lượng |
| Flux timeWeightedAvg() gộp nhiều thiết bị | Group key đã bị thay đổi trước khi tính | Giữ group key theo series hoặc group theo tag định danh |
| Flux integral() báo thiếu _start/_stop | Các cột này không thuộc group key | Giữ range metadata/group key theo yêu cầu hàm |
| InfluxQL INTEGRAL bị dùng như MEAN | Nhầm diện tích với trung bình | Chia area cho đúng thời lượng nếu cần average |
| SQL LAG dùng sai chuỗi | Partition thiếu tag định danh | Partition theo toàn bộ tag xác định một series |

## 13. Checklist để chọn và công bố phép trung bình

- [ ] Xác định câu hỏi là trung bình của các lần đo hay trung bình trong thời gian.
- [ ] Kiểm tra chu kỳ lấy mẫu có đều không và có thay đổi theo trạng thái không.
- [ ] Xác định dữ liệu là gauge, state, setpoint, counter hay event.
- [ ] Chọn mô hình step/LOCF hoặc tuyến tính và ghi rõ lý do.
- [ ] Chọn khoảng [T0,T1], timezone và quy tắc biên.
- [ ] Xác định cách xử lý khoảng trống, stale data và max_gap.
- [ ] Tính coverage và đặt ngưỡng tối thiểu trước khi công bố kết quả.
- [ ] Sắp xếp theo timestamp trong từng series và xử lý timestamp trùng.
- [ ] Không trộn các sensor/tag set vào một chuỗi.
- [ ] Kiểm tra dữ liệu null, outlier và counter reset.
- [ ] Dùng đúng hàm theo InfluxQL, Flux hoặc SQL của phiên bản.
- [ ] Ghi rõ đơn vị của tích phân và đơn vị thời lượng dùng để chuẩn hóa.
- [ ] Kiểm tra kết quả trên một chuỗi mẫu có thể tính tay.

## 14. Câu hỏi tự kiểm tra

1. **Sample mean cho mỗi điểm trọng số bao nhiêu?** Trọng số bằng nhau cho mọi bản ghi.
2. **Time-weighted average trả lời câu hỏi gì?** Giá trị trung bình mà hệ thống trải qua theo thời gian trong một khoảng xác định.
3. **Khi lấy mẫu không đều, vì sao sample mean có thể lệch?** Khoảng được lấy mẫu dày có nhiều bản ghi hơn và được tính trọng số lớn hơn.
4. **Công thức step/LOCF là gì?** Tổng value × duration chia tổng duration.
5. **Công thức tuyến tính là gì?** Tổng diện tích hình thang giữa các điểm chia tổng duration.
6. **Mô hình nào phù hợp cho ON/OFF event?** Step/LOCF nếu timestamp là thời điểm trạng thái mới bắt đầu có hiệu lực.
7. **Mô hình nào thường phù hợp với gauge liên tục?** Có thể dùng tuyến tính nếu giả định biến thiên giữa mẫu hợp lý.
8. **MEAN() trong InfluxQL có phải time-weighted average không?** Không, nó là trung bình số học của field values.
9. **Flux timeWeightedAvg() nội suy thế nào?** Dùng tích phân tuyến tính trên các giá trị _value không null.
10. **integral() khác timeWeightedAvg() ra sao?** integral() trả diện tích theo đơn vị thời gian; timeWeightedAvg trả diện tích đã chuẩn hóa thành average.
11. **Vì sao phải báo coverage?** Để phân biệt trung bình trên các đoạn có dữ liệu với trung bình của toàn bộ cửa sổ yêu cầu.
12. **Vì sao không giữ giá trị cuối vô hạn khi mất kết nối?** Vì dữ liệu cũ có thể không còn đại diện cho trạng thái thực tế.

## 15. Tài liệu tham khảo chính thức

- [Flux timeWeightedAvg()](https://docs.influxdata.com/flux/v0/stdlib/universe/timeweightedavg/): trung bình có trọng số thời gian theo tích phân nội suy tuyến tính.
- [Flux integral()](https://docs.influxdata.com/flux/v0/stdlib/universe/integral/): tính diện tích dưới đường cong, tham số unit, interpolate và yêu cầu _start/_stop.
- [InfluxDB 1 OSS — InfluxQL INTEGRAL()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#integral): diện tích dưới đường cong, chuẩn hóa theo đơn vị thời gian và giới hạn fill().
- [InfluxDB 1 OSS — InfluxQL MEAN()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#mean): trung bình số học của field values.
- [InfluxDB 3 Core — SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/): LAG(), LEAD(), partition và thứ tự hàng.
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): to_unixtime() và các hàm thời gian dùng để tính khoảng cách timestamp.
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): tập aggregate, selector và SQL functions được hỗ trợ.

**Kết quả cần nhớ:** sample mean cân trọng số theo số bản ghi; time-weighted average cân trọng số theo thời gian. Muốn tính đúng phải xác định mô hình giữa các mẫu (giữ giá trị hay nội suy tuyến tính), khoảng quan sát, biên, khoảng trống và coverage. Công bố average cùng giả định và mức bao phủ sẽ giúp người đọc hiểu con số đang mô tả điều gì.
