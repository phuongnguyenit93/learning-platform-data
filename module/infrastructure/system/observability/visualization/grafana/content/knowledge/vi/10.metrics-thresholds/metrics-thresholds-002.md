# Chọn phép rút gọn: cuối cùng, cuối hợp lệ, trung bình, nhỏ nhất hoặc lớn nhất

> **Chương:** Chỉ số và ngưỡng  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để trực quan hóa metrics từ Prometheus và các nguồn tương thích, đồng thời liên hệ logs ở Loki, traces ở Tempo khi phân tích sự cố. Bài tập trung vào cách chọn phép **Reduce** phù hợp trong panel và transformations: **Last**, **Last (not null)**, **Mean**, **Min** và **Max**; cách một con số được rút từ chuỗi thời gian ảnh hưởng đến thresholds, trạng thái No data và quyết định vận hành.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao Stat, Gauge và Bar gauge thường cần rút nhiều điểm dữ liệu về **một con số đại diện**, trong khi Time series giữ lịch sử các điểm.
2. Phân biệt **giá trị cuối cùng (Last)**, **giá trị cuối hợp lệ (Last not null)**, **trung bình (Mean)**, **nhỏ nhất (Min)** và **lớn nhất (Max)**.
3. Tính được kết quả của năm phép rút gọn trên một chuỗi có giá trị thường, **0** và **null**.
4. Chọn reducer theo câu hỏi vận hành: trạng thái gần hiện tại, giá trị điển hình trong khoảng, cực tiểu hoặc cực đại.
5. Nhận ra trường hợp **Last not null hiển thị dữ liệu cũ như hiện tại**, hoặc **Mean che khuất một spike ngắn**.
6. Phân biệt phép rút gọn trong panel Grafana với **PromQL aggregation** theo series và **range functions** của Prometheus.
7. Kết hợp reducer với units, thresholds, màu sắc, No data và time picker mà không làm sai ngữ nghĩa của SLI.
8. Kiểm chứng kết quả trong Grafana bằng Explore, Table view, transformations, Query Inspector và nguồn metrics/logs/traces liên quan.

**Câu hỏi cốt lõi:** “Con số duy nhất trên panel này đại diện cho **thời điểm cuối**, **mẫu hợp lệ cuối**, **mức điển hình**, hay **cực trị trong một khoảng thời gian**?”

## 2. Vì sao cần phép rút gọn?

Một biểu thức PromQL chạy ở chế độ Range có thể trả hàng chục đến hàng nghìn điểm cho mỗi series. **Time series panel** thường vẽ toàn bộ đường; nhưng **Stat** hoặc **Gauge** cần quyết định nên hiện con số nào. Đó là việc của **calculation/reducer** trong Grafana hoặc một phép tính được thực hiện sẵn trong truy vấn.

Ví dụ một service có chuỗi độ trễ đo được trong năm mốc:

| Thời điểm | Giá trị latency (ms) | Ý nghĩa |
|---|---:|---|
| 10:00 | 120 | Giá trị đã nhận |
| 10:01 | 150 | Giá trị đã nhận |
| 10:02 | null | Không có giá trị tại mốc đang xét |
| 10:03 | 900 | Spike độ trễ |
| 10:04 | null | Thiếu mẫu ở điểm cuối |

Từ cùng một chuỗi, người dùng có thể muốn biết:

- **Giá trị tại mốc cuối?** Kết quả Last có thể là **null**.
- **Giá trị gần cuối nhất còn hiện diện?** Last (not null) là **900 ms**.
- **Độ trễ trung bình của các giá trị hiện diện?** Mean là **390 ms**.
- **Giá trị nhỏ nhất?** Min là **120 ms**.
- **Giá trị lớn nhất?** Max là **900 ms**.

Cả năm kết quả đều có thể được tính đúng, nhưng chúng trả lời **năm câu hỏi khác nhau**. Một Gauge màu đỏ nếu Max = 900 ms không thể tự động được mô tả là “độ trễ hiện tại 900 ms”. Một Stat dùng Last (not null) = 900 ms cũng không cho biết target đã ngừng gửi dữ liệu lúc nào.

~~~mermaid
flowchart TD
    A["Dữ liệu query trả về: một hoặc nhiều series"] --> B["Phạm vi thời gian / field cần xét"]
    B --> C{"Câu hỏi của panel?"}
    C -->|Tại điểm cuối| D["Last"]
    C -->|Mẫu cuối có giá trị| E["Last not null"]
    C -->|Mức điển hình của mẫu| F["Mean"]
    C -->|Mức thấp nhất| G["Min"]
    C -->|Đỉnh cao nhất| H["Max"]
    D --> I["Stat / Gauge / Table"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["Units, thresholds, màu sắc và quyết định"]
~~~

## 3. Những điều kiện phải giữ cố định khi so sánh reducer

Một phép rút gọn chỉ có ý nghĩa khi biết nó được áp lên **dữ liệu nào**. Trước khi so Last với Mean hay Max, hãy ghi lại:

| Yếu tố | Câu hỏi kiểm tra |
|---|---|
| **Datasource** | Query lấy từ Prometheus nào? Có chọn đúng môi trường không? |
| **Biểu thức** | Đang trả request/s, error ratio, p95 latency hay tổng counter? |
| **Số series** | Query trả một series đã tổng hợp hay nhiều series theo service/region? |
| **Time range** | Last 5m, Last 1h, Last 24h hay khoảng lịch sử tuyệt đối? |
| **Query mode** | Instant một lần tại mốc T hay Range nhiều lần từ start tới end? |
| **Query step** | Mỗi điểm được đánh giá cách nhau bao lâu? Có bỏ qua spike không? |
| **Cửa sổ hàm** | rate(counter[5m]) hay avg_over_time(gauge[1h])? |
| **Null và No data** | Có sample cuối cùng không? Không có series hay series có điểm null? |
| **Unit** | Milli giây, giây, requests/s, bytes, tỷ lệ 0–1 hay phần trăm 0–100? |
| **Transformations** | Đã join, merge, group hay reduce nhiều lần trước khi hiển thị? |

**Giữ nguyên query, time range và các bộ lọc rồi mới thử đổi reducer**. Nếu hai panel khác cả expression lẫn phép rút gọn, sự khác nhau của kết quả không thể quy hết cho reducer.

## 4. Last — giá trị cuối cùng

**Last** lấy **giá trị cuối trong một field/series** theo thứ tự dữ liệu mà Grafana nhận và xử lý. Đối với một Time series có thứ tự tăng theo timestamp, đó thường là giá trị tại **điểm cuối đang có trong kết quả**.

Với ví dụ:

~~~text
10:00       10:01       10:02       10:03       10:04
 120         150         null         900        null
                                                ↑
                                       Last = null
~~~

Last phản ánh trạng thái tại điểm cuối của dữ liệu đã đưa vào reducer; cách biểu diễn null có thể tùy panel và phiên bản. **Không mặc định** Grafana luôn tạo một điểm null ở cuối time range nếu backend ngừng trả series. Nếu backend không trả điểm sau 10:03, điểm cuối thực trong frame có thể là 900, khi đó Last cũng lấy 900 dù thời gian hiện tại đã là 10:04.

### 4.1. Khi nào chọn Last?

- Một query trả series gauge có sample đều và muốn xem giá trị ở cuối phạm vi hiển thị.
- Cần Stat về trạng thái cuối cùng mà **null ở điểm cuối phải được chú ý** nếu dữ liệu có điểm null rõ ràng.
- Dữ liệu có timestamp tin cậy, được sắp xếp đúng và time range/step phù hợp.
- Muốn so một điểm cuối với các giá trị đầu tiên hoặc lịch sử mà không gộp toàn bộ cửa sổ.

Ví dụ: khi có series **queue_depth** cập nhật đều, Last thể hiện queue depth ở điểm cuối được query.

### 4.2. Hạn chế của Last

- **Last không tự kiểm tra freshness**: giá trị cuối có thể cũ hơn thời điểm hiện tại.
- Nếu time picker ở khoảng lịch sử, Last phản ánh **điểm cuối khoảng lịch sử**, không phải hiện trạng.
- Khi điểm cuối không có dữ liệu, kết quả phụ thuộc dữ liệu thực và cách panel biểu diễn null.
- Với nhiều series, mỗi series có một Last riêng; chưa chắc tạo thành một con số toàn dịch vụ.
- Nếu query đã dùng rate hoặc sum, Last là giá trị cuối **của phép tính đã xử lý**, không phải giá trị counter gốc.

**Gợi ý đặt tên:** “Queue depth — giá trị cuối được ghi nhận” rõ nghĩa hơn “Queue depth hiện tại” nếu chưa kiểm tra độ mới.

## 5. Last (not null) — giá trị cuối hợp lệ

**Last (not null)**, thường có nhãn hiển thị như **Last \*** hoặc **Last (not null)** trong Grafana tùy phiên bản, bỏ qua giá trị **null** và chọn **mẫu cuối cùng không null** trong field/series.

Với chuỗi minh họa:

~~~text
10:00       10:01       10:02       10:03       10:04
 120         150         null         900        null
                                   ↑
                         Last not null = 900
~~~

Phép tính trả **900 ms**, mặc dù điểm 10:04 đang thiếu. Điều này tiện khi dữ liệu có khoảng null ngắn do cách query, phép join hoặc dữ liệu thưa, nhưng dễ gây hiểu nhầm khi backend không còn ingest.

### 5.1. Khi nào chọn Last (not null)?

- Muốn hiện **mẫu đo cuối cùng khả dụng** thay vì để một null ở cuối làm panel trống.
- Một số series được xuất theo sự kiện và có khoảng trống tự nhiên; trạng thái trước đó vẫn có giá trị tham khảo.
- Dashboard diễn giải rõ rằng đây là **“giá trị cuối quan sát được”**, không tự khẳng định là dữ liệu đang cập nhật.

Ví dụ: panel về thời điểm xuất hiện một lỗi log gần nhất có thể quan tâm tới giá trị/bản ghi cuối tồn tại, nhưng phải kèm **timestamp của sự kiện**, vì thiếu log mới có thể là điều bình thường hoặc pipeline bị ngắt.

### 5.2. Rủi ro lớn nhất: giữ số cũ thành số “hiện tại”

Giả sử dịch vụ ngừng xuất metrics ở 10:03. Đến 10:20, Stat dùng Last (not null) vẫn có thể hiện **900 ms** nếu truy vấn trong khoảng còn chứa mẫu 10:03. Người xem dễ nhầm “latency lúc 10:20 là 900 ms”.

Để xử lý:

1. Ghi rõ **“Mẫu cuối ghi nhận”** thay vì **“Hiện tại”**.
2. Hiển thị hoặc kiểm tra **timestamp mẫu mới nhất**.
3. Có một phép đo **freshness** hoặc target scrape health độc lập.
4. Dùng ngưỡng thời gian mất dữ liệu phù hợp với chu kỳ thu thập.
5. Với dashboard trực vận hành, không để Last not null là dấu hiệu duy nhất chứng minh service khỏe.

### 5.3. Không được bỏ qua số 0

**0 là giá trị hợp lệ**, không phải null.

~~~text
Series B: [15, null, 8, 0, null]
Last            = null
Last not null   = 0
Mean            = 7.666... 
Min             = 0
Max             = 15
~~~

Last (not null) chọn **0**, không được tự nhảy về **8** chỉ vì người thiết kế dashboard cho rằng 0 “không quan trọng”. Nếu metric là **request rate**, 0 có thể là không có traffic; nếu metric là **error ratio**, 0 có thể là không có lỗi trong điều kiện có traffic; nếu metric là tín hiệu bị hỏng, 0 có thể là kết quả sai cần kiểm chứng bằng nguồn.

## 6. Mean — trung bình của các giá trị trong field

**Mean** tính trung bình cộng của các giá trị số hiện diện trong một field/series mà phép reduce nhận được. Với các điểm null thông thường không tham gia phép tính:

~~~text
[120, 150, null, 900, null]
Mean = (120 + 150 + 900) / 3
     = 390 ms
~~~

### 6.1. Mean trả lời câu hỏi gì?

Mean phù hợp với câu hỏi:

- “Giá trị **trung bình của những điểm đã query** trong khoảng này là bao nhiêu?”
- “Tải CPU hoặc queue depth **điển hình** trong ca trực?”
- “Chỉ số gauge có dao động quanh mức chấp nhận được không?”
- “Giá trị đã giảm theo thời gian hay chỉ có một spike ngắn?”

Nó không tự động là trung bình có trọng số theo thời gian hoặc theo số lượng request.

### 6.2. Cạm bẫy: Mean của các điểm không đồng nghĩa trung bình thời gian chính xác

Giả sử kết quả Grafana chỉ có ba sample tại 10:00, 10:01 và 10:10. Lấy trung bình cộng ba sample là cho mỗi điểm **trọng số bằng nhau**, dù khoảng 10:01–10:10 dài hơn khoảng 10:00–10:01.

Khi query step đều, dữ liệu đầy đủ và biểu thức phù hợp, Mean của các điểm có thể gần với trung bình trong khoảng. Nhưng khi điểm thiếu, downsampling, dữ liệu thưa hoặc cách backend làm tròn step khác, không được coi Mean là **time-weighted average** tuyệt đối.

### 6.3. Cạm bẫy: Mean che spike

Từ ví dụ, spike **900 ms** bị “làm mượt” còn **390 ms**. Nếu ngưỡng lỗi là 700 ms:

- Mean = 390 ms → panel có thể màu xanh.
- Max = 900 ms → đã từng vượt ngưỡng trong các điểm được query.

Vì thế, Mean tốt cho **mức tổng quan** nhưng có thể bỏ lỡ một sự kiện bất thường ngắn. Trên dashboard SLO hoặc incident, cân nhắc thêm **Max**, **p95/p99** hoặc Time series để thấy rủi ro ở đuôi phân phối.

### 6.4. Mean của tỷ lệ không nhất thiết là tỷ lệ toàn hệ thống

Giả sử hai region:

| Region | Request trong khoảng | Lỗi | Error ratio |
|---|---:|---:|---:|
| A | 1.000 | 10 | 1% |
| B | 10 | 5 | 50% |

Trung bình cộng hai tỷ lệ vùng là **(1% + 50%) / 2 = 25,5%**. Nhưng tỷ lệ lỗi của toàn hệ thống là **(10 + 5)/(1.000 + 10) ≈ 1,49%**.

Đây là hai đại lượng khác nhau. Để tính tỷ lệ tổng, phải tổng hợp **tử số và mẫu số phù hợp** trước khi chia, thay vì lấy Mean từ hai tỷ lệ vốn có traffic chênh lệch rất lớn.

## 7. Min — giá trị nhỏ nhất

**Min** lấy giá trị số thấp nhất trong field/series thuộc phạm vi đã query:

~~~text
[120, 150, null, 900, null]
Min = 120 ms
~~~

### 7.1. Khi nào chọn Min?

- Muốn biết **mức thấp nhất** của dung lượng còn trống, số replica available hoặc queue depth trong một khoảng.
- Theo dõi **đáy** của chỉ số mà giá trị thấp là nguy hiểm, ví dụ free disk space, minimum healthy replicas.
- Tìm thời điểm/thời lượng giảm mạnh sau một sự kiện.

Ví dụ, với tỷ lệ **free disk percent**, một Stat “Min free disk trong 24h” cho biết thời điểm rủi ro nhất được quan sát trong khoảng. Nếu chỉ hiển thị Last, ổ đĩa có thể đã được dọn và panel không thể hiện mức nguy hiểm từng xảy ra.

### 7.2. Tránh dùng Min cho chỉ số mà “thấp là tốt” nhưng câu hỏi khác

Nếu error ratio có một điểm **0%** giữa nhiều điểm 20%, Min = 0% có thể làm dashboard trông hoàn hảo nhưng không đại diện chất lượng dịch vụ. Trường hợp muốn biết **mức lỗi xấu nhất**, dùng Max; muốn biết hiện còn lỗi hay không, dùng Last/Instant phù hợp; muốn thấy cả quá trình, dùng Time series.

### 7.3. Min phụ thuộc độ phân giải

Nếu dữ liệu chỉ được query mỗi 5 phút, một giá trị thấp diễn ra giữa hai mốc có thể không có trong frame. Min là **minimum của các điểm dữ liệu đã trả về**, không bảo đảm là cực tiểu liên tục tuyệt đối của hệ thống.

Nếu thật sự cần cực tiểu của gauge raw trong một cửa sổ, có thể dùng hàm PromQL như **min_over_time** để backend xem các sample trong cửa sổ, rồi đối chiếu độ phân giải được lưu.

## 8. Max — giá trị lớn nhất

**Max** lấy giá trị số cao nhất trong field/series đã query:

~~~text
[120, 150, null, 900, null]
Max = 900 ms
~~~

### 8.1. Khi nào chọn Max?

- Muốn biết một chỉ số **đã từng đạt đỉnh bao nhiêu** trong khoảng.
- Tìm spike về CPU utilization, queue depth, latency hoặc số connection.
- Đánh giá mức vi phạm ngưỡng của chỉ số mà giá trị lớn hơn là xấu hơn.
- So phiên bản/region theo cực đại được quan sát, có ghi rõ cửa sổ và độ phân giải.

Ví dụ: “Max checkout p95 latency — 1 giờ” có thể hữu ích bên cạnh “p95 latency — 5 phút gần nhất”. Một panel diễn giải đỉnh lịch sử, panel còn lại diễn giải trạng thái gần mốc end.

### 8.2. Max không đo thời lượng sự cố

Max = 900 ms không nói spike kéo dài **một điểm**, **năm phút** hay **một giờ**. Để đánh giá ảnh hưởng, cần:

- Time series với mốc và step đủ chi tiết.
- Traffic/request count trong thời gian vượt ngưỡng.
- Thống kê thời lượng hoặc số lần vượt ngưỡng được định nghĩa rõ.
- Logs, traces và thời điểm deployment để tìm nguyên nhân.

**Max quá nhạy với outlier** khi dữ liệu nhiễu hoặc có sample lỗi. Đừng để một mẫu đo bất thường không đáng tin tự động quyết định hành động production; cần xác minh chất lượng tín hiệu.

### 8.3. Max cũng có thể bỏ lỡ đỉnh thật

Khi panel nhận query Range với step 5 phút, Max chỉ nhìn những điểm backend đánh giá. Một spike tồn tại 30 giây giữa hai mốc có thể không xuất hiện. Đặt query step nhỏ hơn có thể giúp nếu backend có đủ raw samples và biểu thức không làm mượt spike; tăng độ phân giải panel không thể tạo sample đã không được thu thập.

Nếu cần đỉnh raw của một gauge theo thời gian, **max_over_time(metric[1h])** ở Prometheus có thể phản ánh tối đa của các sample trong 1 giờ đầu vào, khác với Max của các điểm sau khi query và transformation.

## 9. Bảng so sánh năm phép rút gọn

Với chuỗi ví dụ **[120, 150, null, 900, null]** (ms), giả sử các điểm đã được sắp theo thời gian:

| Reducer | Kết quả | Câu hỏi trả lời | Rủi ro dễ gặp |
|---|---:|---|---|
| **Last** | null | Điểm cuối trong frame có giá trị gì? | Điểm cuối thiếu mẫu hoặc frame không có null cuối |
| **Last (not null)** | 900 | Mẫu cuối còn hiện diện là bao nhiêu? | Số cũ bị hiểu nhầm là hiện tại |
| **Mean** | 390 | Trung bình cộng các điểm hợp lệ là bao nhiêu? | Che spike, không tự time-weighted |
| **Min** | 120 | Giá trị thấp nhất trong các điểm là bao nhiêu? | Làm chỉ số xấu trông tốt nếu chọn sai chiều |
| **Max** | 900 | Giá trị cao nhất trong các điểm là bao nhiêu? | Không biểu thị thời lượng; có thể bị outlier |

| Mục đích thực tế | Reducer gợi ý | Tên panel nên có |
|---|---|---|
| CPU cuối cửa sổ, có kiểm tra freshness | Last | “CPU — mẫu cuối” |
| Giá trị cuối còn đo được của một series thưa | Last (not null) | “Giá trị quan sát cuối — có timestamp” |
| Mức queue depth thông thường trong 1h | Mean | “Queue depth trung bình các điểm — 1h” |
| Mức free disk tệ nhất trong 24h | Min | “Free disk thấp nhất — 24h” |
| Mức p95 latency cao nhất trong 1h | Max | “Đỉnh p95 latency — 1h” |
| Đường lỗi tăng từ lúc nào | **Không rút gọn thành một số** | “Error rate qua thời gian” (Time series) |

Chọn phép rút gọn **sau khi xác định hành động người xem cần thực hiện**. Nhiều câu hỏi không nên ép thành một số duy nhất.

## 10. Cách cấu hình trong Grafana Stat, Gauge và Bar gauge

Cách gọi tên menu có thể đổi theo phiên bản Grafana, nhưng luồng thao tác chung như sau:

1. Mở dashboard và chọn **Edit** ở panel cần kiểm tra, hoặc tạo panel mới.
2. Chọn đúng datasource, query và time range.
3. Đặt query type **Range** nếu muốn backend trả một chuỗi theo thời gian để panel tính Last/Mean/Min/Max trên các điểm của chuỗi.
4. Chọn visualization **Stat**, **Gauge** hoặc **Bar gauge** phù hợp.
5. Trong **Value options**, chọn chế độ **Show = Calculate** (nếu có) và chọn **Calculation**: Last, Last (not null), Mean, Min hoặc Max.
6. Đặt tên panel/description thể hiện rõ reducer, khoảng thời gian và đơn vị.
7. Kiểm tra **field** đang áp dụng: nếu query trả nhiều series hoặc nhiều fields, panel có thể hiển thị nhiều giá trị hoặc cần thêm aggregation.
8. Chỉ sau đó mới cấu hình **Thresholds**, **Value mappings**, **Standard options/Unit** và màu sắc.
9. Mở **Table view/Inspect** hoặc **Explore** để đối chiếu giá trị trước và sau rút gọn.

### 10.1. Show = Calculate và Show = All values

Nhiều visualization có lựa chọn theo tinh thần:

- **Calculate:** tính một reducer cho từng field/series mà panel đang xử lý.
- **All values:** hiển thị nhiều giá trị dữ liệu từ frame, có thể giới hạn số hàng/điểm hiện và cách chọn trường.

Không nhầm **chọn một calculation** với **giới hạn một field duy nhất**. Nếu PromQL trả 12 series theo region, một phép tính Last có thể tạo **12 số**, một cho mỗi region, thay vì một “Last toàn hệ thống”.

### 10.2. Một query, nhiều series

Giả sử query:

~~~promql
sum by (region) (
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

Truy vấn trả một series cho từng **region**. Nếu Stat chọn Last:

- Region A có một giá trị Last.
- Region B có một giá trị Last khác.
- Nếu chưa tổng hợp lại, không có lý do gì để coi trung bình hoặc tổng của chúng là một giá trị mặc định duy nhất.

Nếu cần **tốc độ request toàn checkout**, thay query thành:

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

Sau đó mới dùng Last hoặc Mean **theo thời gian** tùy câu hỏi. Đây là hai phép tính ở hai chiều khác nhau: **sum giữa các series** và **reduce theo các mốc thời gian**.

### 10.3. Gauge không tự quyết định ngưỡng đúng

Gauge hiện một số và mức độ so với min/max hoặc thresholds. Nếu chọn **Max** trong 24h, Gauge đang biểu thị đỉnh 24h, không phải CPU tức thời. Nếu chọn **Mean**, Gauge đang biểu thị giá trị trung bình của điểm được query.

Đặt đơn vị và tên cho đúng. Một Gauge có vùng đỏ không tự động là một cảnh báo vận hành chính thức.

## 11. Reduce transformation và phép rút gọn ở lớp query

Grafana có **Transformations → Reduce** để tính các phép như Last, Last not null, Mean, Min, Max từ dữ liệu frame đã nhận. Nhiều visualization cũng có **Value options → Calculation**.

Hai nơi này có thể liên quan nhau nhưng không hoàn toàn giống cách sử dụng:

| Cách làm | Nơi thực thi | Ý nghĩa |
|---|---|---|
| **Value options → Calculation** | Cấp visualization của panel | Chọn số đại diện mà Stat/Gauge hiển thị từ field/series |
| **Transformations → Reduce** | Sau khi query dữ liệu, trước khi visualization | Biến các field/series thành kết quả đã rút gọn cho các bước xử lý tiếp theo |
| **PromQL avg_over_time / max_over_time** | Backend Prometheus | Tính trực tiếp trên raw samples trong một cửa sổ tại mỗi mốc đánh giá |
| **PromQL sum / avg / min / max** | Backend Prometheus | Tổng hợp nhiều series tại từng mốc theo vector matching/grouping |
| **Recording rules** | Backend, trước khi Grafana query | Tạo series đã tính sẵn theo chu kỳ rule |

### 11.1. Reduce transformation có thể thay cấu trúc bảng

Theo phiên bản Grafana, Reduce transformation có các cách trình bày kết quả như **reduce fields** hoặc **series to rows**:

- **Reduce fields:** thay các trường chuỗi bằng kết quả rút gọn tương ứng trong cấu trúc output.
- **Series to rows:** đưa mỗi series/field thành một hàng với các cột calculation, có thể tiện để làm Table hoặc sắp hạng.

Hãy xem kết quả sau mỗi transformation vì **bước tiếp theo xử lý dữ liệu đã đổi cấu trúc**, không phải toàn bộ raw time series ban đầu.

Ví dụ khi chọn **Mean** và **Max** cho mỗi region, kết quả kiểu bảng có thể là:

| Region | Mean latency | Max latency |
|---|---:|---:|
| A | 180 ms | 450 ms |
| B | 280 ms | 900 ms |
| C | 120 ms | 150 ms |

Các con số là minh họa; nếu Time series chuyển sang Reduce rồi không còn cột thời gian, bạn có thể mất khả năng drill-down theo mốc timestamp trong chính panel đó.

### 11.2. Thứ tự transformations có ý nghĩa

Ví dụ một panel có nhiều query:

~~~text
Query Prometheus A/B
       ↓
Join / Merge / Filter
       ↓
Reduce (Mean, Max, Last not null)
       ↓
Sort / Organize fields
       ↓
Table / Stat
~~~

Nếu thay **Join** trước Reduce bằng **Reduce** trước Join, kết quả có thể khác, đặc biệt khi các series có timestamp không đồng bộ hoặc nhiều giá trị null. Vì vậy, khi Debug một panel, kiểm tra **thứ tự transformations**, fields đầu vào và cách null được sinh ra trong phép join.

### 11.3. Tránh reduce hai lần mà không nhận ra

Một query PromQL đã tính **avg_over_time** có thể trả chuỗi trung bình cuộn 5 phút. Nếu Grafana lại dùng Mean trên chuỗi ấy trong 1 giờ, bạn đang lấy **trung bình của các trung bình cuộn 5 phút**. Đây không nhất thiết là trung bình raw samples hoặc latency người dùng trong cả giờ.

Đặt description rõ: “Mean của p95 5m theo các điểm trong 1h” khác hoàn toàn “p95 latency toàn bộ request trong 1h”.

## 12. So sánh reducer panel và PromQL range function

Prometheus có các hàm như:

~~~promql
last_over_time(node_memory_MemAvailable_bytes[1h])
~~~

~~~promql
avg_over_time(node_memory_MemAvailable_bytes[1h])
~~~

~~~promql
min_over_time(node_memory_MemAvailable_bytes[1h])
~~~

~~~promql
max_over_time(node_memory_MemAvailable_bytes[1h])
~~~

Những biểu thức trên được đánh giá **ở phía Prometheus**, sử dụng các sample trong cửa sổ một giờ trước mỗi mốc T. Giá trị trả về không nhất thiết giống các reducer cùng tên trong panel:

| Chức năng | Phạm vi dữ liệu thường xét | Vì sao có thể khác? |
|---|---|---|
| Grafana **Last** | Điểm cuối trong field/frame nhận được | Query step, frame structure và timestamp |
| Grafana **Last not null** | Điểm cuối không null trong field/frame | Có thể chọn số cũ trong toàn khoảng query |
| PromQL **last_over_time(metric[1h])** | Mẫu cuối của metric nằm trong cửa sổ 1h tại T | Cửa sổ do PromQL kiểm soát; backend không thấy dữ liệu ngoài cửa sổ |
| Grafana **Mean** | Trung bình các điểm số trong frame sau query | Có thể đã qua step, aggregation và transformations |
| PromQL **avg_over_time(metric[1h])** | Trung bình sample raw thuộc cửa sổ 1h | Có thể dùng nhiều sample hơn các điểm Range query trả về |
| Grafana **Min/Max** | Cực trị của điểm đã trả về | Có thể bỏ lỡ đỉnh giữa các bước đánh giá |
| PromQL **min_over_time/max_over_time** | Cực trị của sample trong cửa sổ đã chọn | Phụ thuộc raw sampling, retention và cửa sổ |

### 12.1. Ví dụ đỉnh CPU 30 giây và step 5 phút

Giả sử CPU lên 95% trong 30 giây rồi về 25%. Prometheus scrape mỗi 15 giây; Grafana Range query **cpu_usage_ratio** với step 5 phút.

- Panel Reduce **Max** chỉ thấy các điểm trong frame Range query; có thể bỏ sót spike 95%.
- Một Instant query dùng **max_over_time(cpu_usage_ratio[1h])** tại cuối khoảng có thể thấy mẫu 95% nếu spike nằm trong cửa sổ và raw samples còn lưu.
- Nếu nguồn chưa bao giờ thu được sample trong 30 giây đó, cả hai cách đều không phục hồi được spike.

**Không phải lúc nào backend calculation cũng tốt hơn panel Reduce.** Chọn nơi tính theo ý nghĩa, nhu cầu kiểm chứng, chi phí backend và cách tái sử dụng expression.

### 12.2. Phân biệt avg_over_time và avg giữa các series

~~~promql
avg_over_time(node_load1{instance="node-a"}[1h])
~~~

Tính trung bình theo **thời gian** cho series node-a trong cửa sổ 1 giờ.

~~~promql
avg by (cluster) (node_load1)
~~~

Tính trung bình **giữa các series** theo cluster tại mỗi thời điểm đánh giá.

Kết hợp cả hai cần cân nhắc cả hai chiều, chẳng hạn trung bình theo thời gian trước rồi tổng hợp theo cluster, hoặc ngược lại. Kết quả có thể khác nếu các instance thiếu dữ liệu hoặc có số mẫu khác nhau.

## 13. Instant và Range thay đổi ý nghĩa của reducer

Trong Grafana Prometheus datasource, cùng một biểu thức có thể được chạy bằng **Instant** hoặc **Range**.

| Chế độ | Dữ liệu đưa vào panel | Ý nghĩa reducer |
|---|---|---|
| **Instant** | Một lần đánh giá tại T, thường một giá trị cho mỗi series | Last/Mean/Min/Max trên một điểm thường trùng nhau ở từng series |
| **Range** | Nhiều lần đánh giá từ start đến end, có step | Mean/Min/Max tổng hợp các điểm theo khoảng; Last lấy điểm cuối |
| **Range + Reduce** | Chuỗi được rút về các số | Phải ghi rõ độ dài và độ phân giải của khoảng |
| **Instant với hàm over_time** | Backend tổng hợp raw samples trong range selector trước khi trả | Một số nhưng đã tính trên cửa sổ dữ liệu rõ ràng |

Ví dụ cùng biểu thức:

~~~promql
sum(rate(http_requests_total{service="checkout", env="prod"}[5m]))
~~~

- **Instant:** giá trị RPS trong cửa sổ 5 phút trước T.
- **Range:** chuỗi RPS mỗi lần đánh giá tương ứng với cửa sổ cuộn 5 phút.
- **Range + Mean:** trung bình của các điểm RPS 5 phút cuộn trong time range dashboard.
- **Range + Max:** đỉnh trong các giá trị RPS cuộn mà query đã trả về.

Nếu muốn **tổng số request trong toàn bộ khoảng**, không được coi Mean hoặc Max của RPS là tổng request. Cần một biểu thức tích hợp hoặc tính tăng counter phù hợp, ví dụ **increase(counter[1h])** trong phạm vi và ngữ nghĩa xác định.

### 13.1. Câu hỏi cần tự đặt khi dùng Stat

“Trong panel này, Calculate = Mean là trung bình của **những điểm nào**?”

Nếu không biết câu trả lời, trước tiên mở Time series/Table view hoặc Explore để nhìn số điểm và timestamps. Đây là bước đơn giản nhưng tránh rất nhiều dashboard sai ngữ nghĩa.

## 14. Reducer và thresholds: một ngưỡng, nhiều diễn giải

Threshold trong Grafana thường được dùng để tô màu, đổi trạng thái hiển thị hoặc đánh dấu ngưỡng trên panel. **Threshold chỉ đánh giá con số đi vào visualization**, vì vậy thay reducer có thể đổi màu dù telemetry gốc không hề thay đổi.

Giả sử latency ms có ngưỡng minh họa:

| Giá trị | Mức |
|---:|---|
| Nhỏ hơn 300 ms | Xanh |
| Từ 300 ms đến dưới 700 ms | Vàng |
| Từ 700 ms trở lên | Đỏ |

Với chuỗi **[120, 150, null, 900, null]**:

| Calculation | Giá trị | Màu nếu áp dụng ngưỡng trên | Thông điệp thật |
|---|---:|---|---|
| Last | null | Phụ thuộc No data/value mapping | Điểm cuối không có giá trị trong frame minh họa |
| Last (not null) | 900 ms | Đỏ | Mẫu cuối có giá trị lớn, nhưng cần xem timestamp |
| Mean | 390 ms | Vàng | Trung bình các điểm đã query ở mức vàng |
| Min | 120 ms | Xanh | Đã có ít nhất một điểm tốt |
| Max | 900 ms | Đỏ | Đã có ít nhất một điểm vượt ngưỡng |

**Ngưỡng không sai; câu hỏi đặt cho reducer có thể sai.** Nếu dashboard muốn phản ánh “độ trễ hiện tại”, dùng Max trên 24h khiến màu đỏ vẫn tồn tại dù dịch vụ đã phục hồi. Nếu dashboard muốn “tệ nhất hôm nay”, dùng Last khiến sự cố đã hết biến mất khỏi số tổng quan.

### 14.1. Threshold trực quan không tự động là Grafana Alerting

Một Stat màu đỏ **không đồng nghĩa đã có alert rule** chạy, gửi thông báo hoặc được quản lý trong Grafana Alerting. Alert rules có lịch đánh giá, expression, condition, No data/error handling, pending period và notification policies riêng.

Nếu muốn alert theo ngưỡng, xác định **biểu thức alerting độc lập**, cửa sổ tính và quy trình cảnh báo. Không chỉ dựa vào cấu hình màu của panel.

### 14.2. Chiều ngưỡng tùy metric

- **Lỗi HTTP 5xx, latency, CPU saturation, queue depth:** cao thường xấu, nên Max có thể giúp tìm đỉnh.
- **Free disk, available replicas, cache hit rate:** thấp thường xấu, nên Min có thể tìm thời điểm tệ nhất.
- **Throughput/request rate:** cao hoặc thấp đều có thể cần chú ý tùy tải kỳ vọng, nên một chiều màu đơn giản có thể gây hiểu nhầm.
- **Error ratio:** cần có traffic làm mẫu số. 0/0 không phải “0% lỗi tốt”.
- **SLO burn rate:** cần tính đúng thời gian và mức burn; Mean/Max của một chuỗi burn rate phải được mô tả rõ khoảng.

### 14.3. Units và threshold phải cùng thang đo

Nếu PromQL trả **error ratio = 0.05**, đó là **5%**. Với Grafana unit kiểu phần trăm thang **0–1**, threshold tương ứng 1% và 5% có thể đặt theo giá trị **0.01** và **0.05**. Nếu query đã nhân 100 để trả **5**, phải dùng đơn vị theo thang 0–100 và threshold **1**, **5**.

Tương tự, histogram latency trả **seconds** mà panel gắn đơn vị **milliseconds** không có chuyển đổi phù hợp sẽ làm threshold sai. Kiểm tra giá trị raw và unit/scale trước khi tô màu.

## 15. No data, null, NaN, 0 và dữ liệu cũ

Phép reduce có thể trả một con số “có vẻ ổn” ngay cả khi nguồn đang gặp sự cố. Cần phân biệt các tình huống:

| Trạng thái | Ví dụ | Điều phải kiểm tra |
|---|---|---|
| **0 hợp lệ** | Rate lỗi bằng 0 với đủ request và mẫu | Mẫu số/traffic, query, phạm vi |
| **null trong frame** | Điểm 10:04 không có giá trị | Frame sau join/transform, cách panel xử lý |
| **No data / không có series** | Prometheus không trả series cho query | Target, labels, staleness, time range |
| **NaN/Inf** | Tỷ lệ chia cho 0 hoặc phép tính bất thường | Mẫu số, expression, cách datasource/panel biểu diễn |
| **Sample cũ** | Điểm gần nhất 10:03, hiện tại 10:20 | Timestamp, scrape health, ingestion delay |
| **Query/backend error** | Timeout, lỗi xác thực hoặc cú pháp | Data source API, quyền, expression |

### 15.1. Last not null không phải bộ kiểm tra độ mới

Một cách kiểm tra sample age với Prometheus trên metric còn được chọn trong instant query:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

Kết quả biểu thị tuổi sample **up** tính bằng giây tại thời điểm đánh giá, nếu series còn tồn tại trong kết quả. Vì Prometheus có cơ chế **staleness/lookback**, khi target không còn series hợp lệ, query có thể trả **No data**, không phải một số tuổi rất lớn.

Nên kết hợp:

- Scrape health của **up** tại đúng job/instance.
- Độ mới sample ở series quan trọng.
- Độ trễ pipeline ingestion nếu nguồn có batch/collector.
- Quy tắc hiển thị **No data** rõ ràng, không im lặng thay null thành 0.
- Tiêu chí freshness dựa trên chu kỳ scrape thực (ví dụ target scrape 15s khác target 60s).

### 15.2. Không lẫn No data và “không có sự kiện”

Không có logs lỗi trong Loki có thể là **không phát sinh log lỗi**, **không có traffic**, **pipeline bị ngắt**, **filter sai** hoặc **retention đã xóa**. Một phép Reduce trên metric query LogQL không tự xác định lý do.

Một trace không xuất hiện trong Tempo có thể do **sampling**, **không có instrumentation**, **receiver lỗi**, **time range sai** hoặc **trace hết retention**. Giảm Max/Mean trên panel không giải quyết nguyên nhân thiếu trace.

## 16. Dùng LogQL và traces đúng ngữ nghĩa

Grafana không chỉ hiển thị Prometheus. Cùng khái niệm reducer có thể xuất hiện trong các panel sử dụng **metric queries từ log** hoặc các số liệu được suy ra từ trace.

### 16.1. Metric query từ Loki

Ví dụ đếm số log lỗi trong mỗi cửa sổ 5 phút, giả sử stream có labels và log JSON theo schema minh họa:

~~~logql
sum(
  count_over_time(
    {service_name="checkout", env="lab"}
    | json
    | level="error"
    [5m]
  )
)
~~~

Nếu Range query trả các điểm đếm log lỗi 5 phút cuộn:

- **Last:** số log lỗi tính cho cửa sổ gần mốc cuối.
- **Mean:** trung bình các điểm đếm log lỗi 5 phút cuộn trong time range.
- **Max:** đỉnh số log lỗi ở những cửa sổ được đánh giá.
- **Min:** cửa sổ có số log lỗi thấp nhất trong các điểm query.
- **Last not null:** điểm cuối còn giá trị, có thể cũ nếu thiếu stream hoặc query.

**Quan trọng:** số log lỗi không nhất thiết bằng số HTTP request lỗi. Một request có thể ghi nhiều log hoặc không ghi log. Không dùng “Max logs trong 5m” như “Max requests lỗi” khi thiếu định nghĩa tương quan.

### 16.2. Traces và các chỉ số suy ra từ traces

Tempo lưu spans/traces; khi Explore truy vấn TraceQL để xem trace cụ thể:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Kết quả thường dùng để **mở trace/spans và phân tích hành trình request**, không mặc định là một chuỗi metrics có thể rút bằng Mean/Max như Prometheus.

Nếu hệ thống có **TraceQL metrics** hoặc metrics-generator tương thích, có thể có chuỗi số liệu về latency, lỗi hay throughput **suy ra từ traces**. Khi đó cần kiểm tra:

- Phiên bản và tính năng datasource hỗ trợ.
- Sampling có khiến tập traces không đại diện toàn bộ request không.
- Đơn vị duration và phạm vi query.
- Cách tính statistic gốc trước khi Grafana Reduce một lần nữa.

Đối với việc điều tra một spike Max latency, nên mở các traces chậm cùng thời gian, lọc service/operation và xem spans bị chậm. **Một reducer không thay thế việc đọc trace.**

## 17. Thiết kế dashboard phối hợp Last, Mean, Min, Max

Một dashboard trực vận hành tốt thường không bắt người xem chọn đúng **một reducer cho mọi câu hỏi**. Nó cung cấp các góc nhìn bổ sung.

Giả sử muốn theo dõi checkout theo ca trực 1 giờ:

~~~text
┌───────────────────────────────────────────────────────────────────────┐
│ Checkout | env=prod | Time range: Last 1h | Refresh: 30s             │
├─────────────────────┬─────────────────────┬───────────────────────────┤
│ Stat: Error ratio    │ Stat: RPS gần cuối  │ Stat: sample freshness    │
│ Last hoặc Instant    │ Last hoặc Instant  │ Instant + No data rõ      │
├─────────────────────┼─────────────────────┼───────────────────────────┤
│ Stat: Mean RPS 1h    │ Stat: Max 5xx 1h   │ Stat: Min free disk 1h    │
│ Mean                │ Max                │ Min                       │
├─────────────────────┴─────────────────────┴───────────────────────────┤
│ Time series: Error ratio, RPS, p95 — giữ toàn bộ diễn biến 1 giờ       │
├───────────────────────────────────────────────────────────────────────┤
│ Liên kết Explore Prometheus → Logs Loki → Traces Tempo               │
└───────────────────────────────────────────────────────────────────────┘
~~~

**Khuyến nghị thiết kế:**

- Mỗi Stat ghi rõ **cửa sổ** và **calculation**.
- Các Stat về **hiện trạng** có freshness/No data rõ ràng.
- Các Stat về **tệ nhất/tốt nhất** đi cùng Time series để thấy thời gian và mức độ kéo dài.
- Nếu nhiều series theo region, có Table so từng region thay vì gộp thiếu cơ sở.
- Đối với SLI quan trọng, PromQL tổng hợp traffic/error đúng trước khi gửi kết quả cho Grafana.
- Có data links tới log/trace trong khoảng có spike nếu hệ thống đã instrument và cấu hình liên kết.
- Dashboard/description không coi màu đỏ là một alert chính thức.

## 18. Bài thực hành trên Grafana

### 18.1. Điều kiện đầu vào

Giả sử môi trường có Grafana và một datasource Prometheus có thể truy vấn. Nhiều môi trường lab có metric **up** từ Prometheus tự scrape; nếu không có, chọn một metric gauge hoặc counter đã tồn tại thực tế.

Bài tập có hai nhánh:

- **Nhánh A:** thực hành reducer bằng một series có dữ liệu thật từ Prometheus. Với **up** ổn định bằng 1, các reducer có thể cùng trả 1; kết quả đó vẫn minh họa đúng cấu hình.
- **Nhánh B:** dùng một bộ giá trị minh họa trong bài để tự tính kết quả và giải thích null/spike. Nếu muốn hiển thị trực tiếp mẫu số trong Grafana, có thể dùng TestData DB hoặc fixture được cài sẵn **nếu môi trường hỗ trợ**; không mặc định đã có plugin/dữ liệu thử.

Không gây sự cố hoặc thay đổi scrape production để tạo ví dụ có điểm null.

### 18.2. Bước 1 — Xác minh dữ liệu nguồn trong Explore

Mở Explore, chọn datasource Prometheus và chạy:

~~~promql
up
~~~

Chọn một job/instance có series và dữ liệu trong time range. Kiểm tra nhãn, timestamps và trạng thái target. Nếu **up=1**, chỉ kết luận target scrape thành công tại mẫu tương ứng; không có nghĩa ứng dụng nghiệp vụ khỏe.

Nếu đã có metric giao động như queue depth, CPU hoặc request rate, ưu tiên dùng nó cho phần Mean/Min/Max để quan sát khác biệt.

### 18.3. Bước 2 — Tạo Stat với Last

1. Mở dashboard trong lab, tạo **Stat panel**.
2. Chọn query Range của một series đã xác minh.
3. Đặt time range **Last 1h**.
4. Trong **Value options**, chọn **Show = Calculate**, calculation **Last**.
5. Ghi kết quả và cách panel biểu diễn trường hợp không có dữ liệu cuối.
6. Lưu tên panel có ý nghĩa như **“Target up — last sample trong 1h”**.

Nếu query trả nhiều target, mỗi target có thể tạo Stat riêng; hãy lọc một target hoặc quản lý số series hiển thị phù hợp.

### 18.4. Bước 3 — So Last và Last not null

Tạo bản sao Stat:

- Panel A: **Last**.
- Panel B: **Last (not null)**.

Giữ nguyên datasource, query, time range, variables. Nếu nguồn luôn có mẫu hợp lệ, hai panel có thể hiển thị giống nhau. **Không suy rằng cấu hình không có tác dụng**. Hãy dùng bộ dữ liệu minh họa với null hoặc một fixture lab an toàn để giải thích khác biệt, đồng thời thảo luận tình huống Last not null giữ giá trị cũ.

### 18.5. Bước 4 — Thử Mean, Min và Max

Tạo ba Stat từ cùng một Range query, chỉ thay calculation:

- **Mean:** mức trung bình của các điểm trả về.
- **Min:** mức thấp nhất.
- **Max:** mức cao nhất.

Ghi time range, query step nếu có và kết quả từng panel. Chuyển cùng query sang **Time series** để tìm nơi xuất hiện mức thấp/cao; quan sát tại sao một số như Max không nói được spike kéo dài bao lâu.

### 18.6. Bước 5 — Thử thresholds

Trên series latency hoặc CPU đã xác định đơn vị, đặt một bộ thresholds minh họa.

Ví dụ với latency **milliseconds**:

| Band | Khoảng giá trị |
|---|---|
| Xanh | Dưới 300 ms |
| Vàng | Từ 300 đến dưới 700 ms |
| Đỏ | Từ 700 ms trở lên |

So màu của Mean và Max trên **cùng dữ liệu**. Nếu Mean xanh/vàng và Max đỏ, phải ghi rõ đó là hai phép đo khác nhau, không phải Grafana báo mâu thuẫn. Kiểm tra số raw, field unit và hướng ngưỡng.

### 18.7. Bước 6 — Thử với một error-rate query

Nếu service demo có counter HTTP request theo nhãn:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="lab", status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{service="checkout", env="lab"}[5m])
)
~~~

Chạy Range, tạo:

- Stat **Last**: tỷ lệ lỗi gần mốc end.
- Stat **Mean**: trung bình các điểm tỷ lệ lỗi cuộn 5 phút.
- Stat **Max**: tỷ lệ lỗi cao nhất ở các mốc được query.
- Time series: đường diễn biến lỗi để so sánh.

Không coi Mean ratio là ratio tổng requests nếu traffic thay đổi mạnh trong giờ. Nếu thiếu counter thật trong lab, không bịa kết quả; dùng dữ liệu thử có nhãn synthetic hoặc hoàn thành phần lý thuyết.

### 18.8. Bước 7 — Đối chiếu trong Query Inspector và transformations

Với một panel đang hiển thị số:

1. Xem **Table view / Inspect data** để nhận diện các điểm/fields đầu vào.
2. Xem **Query Inspector** khi có quyền để biết mode, time range và step thực.
3. Kiểm tra transformations có **Reduce** hay không, và **thứ tự** của chúng.
4. Bỏ tạm một transformation trong môi trường lab, quan sát dữ liệu trước/sau để xác định nó thay kết quả thế nào.
5. Hoàn nguyên hoặc lưu thay đổi chỉ khi ngữ nghĩa của panel đã được giải thích rõ.

### 18.9. Mẫu bảng nghiệm thu

| Panel | Query | Time range | Calculation | Giá trị | Nhận định |
|---|---|---|---|---|---|
| A | up của target được chọn | 1h | Last | Ghi thực tế | Trạng thái ở điểm cuối nhận được |
| B | Như A | 1h | Last not null | Ghi thực tế | Có thể là mẫu cũ; kiểm tra freshness |
| C | Gauge/latency đã biết | 1h | Mean | Ghi thực tế | Trung bình của điểm trong frame |
| D | Như C | 1h | Min | Ghi thực tế | Giá trị thấp nhất đã query |
| E | Như C | 1h | Max | Ghi thực tế | Giá trị cao nhất đã query |
| F | Error ratio demo nếu có | 1h | Last/Max | Ghi thực tế | Hiện trạng so với đỉnh lịch sử |

**Tiêu chí đạt:** Người học nói đúng **đại lượng đang đo**, **phạm vi thời gian**, **nơi thực hiện phép tính**, **tác động của null**, và biết khi nào màu threshold không đủ để quyết định xử lý sự cố.

## 19. Tình huống phân tích: checkout lỗi rồi tự phục hồi

Giả sử trong giờ vừa qua checkout có error ratio tại các mốc đánh giá hợp lệ sau (chỉ là số liệu minh họa):

| Thời điểm | Error ratio | Chú thích |
|---|---:|---|
| 14:10 | 0,2% | Bình thường |
| 14:20 | 0,5% | Sau deployment |
| 14:25 | 12% | Spike lỗi |
| 14:30 | 5% | Đang phục hồi |
| 14:40 | 0,1% | Gần mức bình thường |
| 14:45 | 0,1% | Mốc cuối |

Nếu các điểm được đưa vào reducer đúng như bảng:

- **Last = 0,1%**: mức gần cuối.
- **Last not null = 0,1%**: bằng Last vì không có null cuối.
- **Mean ≈ 2,98%**: trung bình số học của 6 điểm (17,9/6).
- **Min = 0,1%**: mức thấp nhất được quan sát.
- **Max = 12%**: đỉnh tại 14:25.

Lưu ý 3,15% chỉ là trung bình **các điểm error ratio đã query**, không nhất thiết là tỷ lệ request lỗi của toàn một giờ. Nếu service có hàng nghìn request trong 14:10–14:20 nhưng ít request ở 14:25, tỷ lệ lỗi thật tính theo tổng requests có thể khác đáng kể.

### 19.1. Mỗi panel hỗ trợ quyết định gì?

- **Last:** Xem tỷ lệ lỗi đã xuống mức chấp nhận được ở mốc cuối chưa.
- **Mean:** So mức lỗi trung bình của các điểm theo thời gian với ca trước, khi có đủ dữ liệu và cấu hình tương đồng.
- **Max:** Phát hiện rằng đã có một thời điểm vượt ngưỡng; không coi như sự cố vẫn đang diễn ra.
- **Min:** Ít hữu ích nếu dùng đơn lẻ cho lỗi, vì việc từng có mốc 0,1% không phủ nhận spike 12%.
- **Time series:** Xác định thời điểm bắt đầu, đỉnh, diễn biến phục hồi và mối tương quan với deployment.
- **Loki/Tempo:** Tìm log lỗi, trace chậm hoặc dependency tại 14:25 để kiểm tra nguyên nhân, nếu instrumentation và liên kết đã sẵn sàng.

### 19.2. Khi cần dùng ngưỡng

Một ngưỡng đỏ là error ratio >= 5% có thể làm **Max đỏ** nhưng **Last xanh**. Hai màu đều phù hợp với hai câu hỏi khác nhau:

- **“Hiện còn lỗi ở mốc cuối không?”** — Last.
- **“Trong giờ vừa qua có lúc vượt ngưỡng không?”** — Max.

Khi triển khai cảnh báo thực, cần định nghĩa điều kiện alert, khoảng đánh giá và tác động đủ lớn, không chỉ lấy màu của panel.

## 20. Những lỗi phổ biến và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng **Last not null** cho panel “trạng thái hiện tại” mà không xem timestamp | Che mất telemetry đã ngừng | Hiển thị freshness/No data và ghi rõ mẫu cuối |
| Chọn **Mean** cho câu hỏi “đỉnh lỗi lớn nhất” | Spike bị làm mượt | Dùng Max hoặc Time series |
| Chọn **Max** cho câu hỏi “hiện hệ thống khỏe chưa” | Đỉnh quá khứ khiến panel đỏ mãi trong khoảng | Dùng Last/Instant và giữ Max như panel lịch sử |
| Chọn **Min** cho metric lỗi | Một mốc tốt che nhiều mốc xấu | Dùng Max, xu hướng hoặc ratio tổng đúng |
| Coi 0 là null | Mất số liệu 0 hợp lệ | Tách null/No data khỏi 0 |
| Coi No data là 0% lỗi | Che thiếu telemetry hoặc zero traffic | Kiểm tra mẫu số, scrape, time range |
| Dùng Mean của ratio các region thành ratio tổng | Bị méo do traffic chênh lệch | Tổng tử/mẫu trước khi chia |
| Lấy Mean của p95 thành p95 toàn hệ thống | Sai ngữ nghĩa phân vị | Dùng histogram/quantile aggregation đúng |
| Không biết panel có nhiều series | Hiện nhiều Stat hoặc gộp sai | Kiểm tra labels, group/sum và field count |
| Step quá lớn nhưng dùng Max | Bỏ lỡ spike giữa các mốc | Giảm step có cơ sở hoặc tính max_over_time raw |
| Unit percent sai thang | 0.05 hiển thị 0.05% thay vì 5% | Đặt unit/scale đúng |
| Dùng Reduce transformation rồi lại tính Reduce ở visualization | Kết quả khó giải thích | Kiểm tra thứ tự transformations và field đầu vào |
| Không ghi time range vào title/description | Người xem coi “Max hôm qua” là hiện trạng | Ghi cửa sổ và reducer rõ |
| Cho rằng Stat đỏ nghĩa là đã có alert | Không có thông báo/condition thực | Thiết kế Grafana Alerting riêng |
| Đổ lỗi datasource khi logs/traces trống | Có thể thiếu ingestion, sampling, retention | Kiểm tra đúng pipeline và thời gian |

## 21. Bài tập tự đánh giá

### Bài tập A — Tính năm reducer

Chuỗi latency ở năm mốc là **[120, 150, null, 900, null]** ms.

Hãy điền Last, Last not null, Mean, Min, Max và giải thích vì sao Last khác Last not null.

**Đáp án đối chiếu:** Last = null (theo frame giả định có điểm null cuối), Last not null = 900, Mean = 390, Min = 120, Max = 900.

### Bài tập B — Zero không phải null

Chuỗi **[15, null, 8, 0, null]** là queue depth của một service.

1. Last là gì?
2. Last not null là gì?
3. Mean tính trên bao nhiêu điểm?
4. Nếu queue depth cuối hợp lệ bằng 0, có nên bỏ qua 0 không?
5. Nếu muốn biết lần cuối còn backlog, câu hỏi và dữ liệu bổ sung cần là gì?

**Đáp án định hướng:** null, 0, 3 điểm; 0 là giá trị hợp lệ. Muốn biết backlog tồn tại lần cuối, cần tìm timestamp của sự kiện/giá trị dương hoặc truy vấn khoảng tương ứng, không dùng Last not null như “Last dương”.

### Bài tập C — Chọn reducer cho mục tiêu

Với các câu hỏi, chọn Last, Last not null, Mean, Min, Max hoặc giữ Time series:

1. CPU usage gần mốc cuối với sample mới.
2. Mức free disk thấp nhất trong 24h.
3. Đỉnh queue depth trong ca trực.
4. Trung bình queue depth của các điểm 1h.
5. Lỗi tăng từ lúc nào và kéo dài bao lâu?
6. Giá trị cuối quan sát được của series thưa, có timestamp minh họa.

**Gợi ý:** 1 Last, 2 Min, 3 Max, 4 Mean, 5 Time series, 6 Last not null cùng freshness.

### Bài tập D — Chọn đúng phép tính tỷ lệ

Region A có 1.000 request, 10 lỗi; region B có 10 request, 5 lỗi.

Tính:

1. Ratio của từng region.
2. Mean hai tỷ lệ region.
3. Ratio toàn hệ thống từ tổng lỗi/tổng requests.
4. Vì sao hai kết quả ở câu 2 và câu 3 khác nhau?
5. Nên dùng giá trị nào khi báo cáo “checkout error ratio toàn hệ thống”?

**Đáp án:** 1%, 50%; Mean = 25,5%; ratio tổng ≈ 1,49%; dùng tổng lỗi/tổng requests cho SLI toàn hệ thống theo định nghĩa request.

### Bài tập E — Stat đỏ nhưng dịch vụ đã phục hồi

Một Stat “Checkout error ratio” dùng **Range query 1h + Max** và đang đỏ vì lỗi 12% lúc 14:25; query Instant hiện tại là 0,1%.

Hãy giải thích:

- Có mâu thuẫn không?
- Nên đổi tên Stat Max thành gì?
- Nên thêm panel nào để thấy mức hiện tại?
- Cần kiểm tra log/trace ở khoảng nào?
- Có đủ dữ liệu để rollback deployment ngay không?

**Gợi ý:** Không mâu thuẫn; Max cho đỉnh lịch sử, Instant/Last cho gần cuối. Cần thêm trend, traffic, freshness và bằng chứng nguyên nhân trước quyết định.

### Bài tập F — Phép tính ở đâu?

So sánh:

~~~promql
max_over_time(node_memory_MemAvailable_bytes[1h])
~~~

với query Range:

~~~promql
node_memory_MemAvailable_bytes
~~~

rồi dùng **Grafana Reduce → Max**.

Giải thích vì sao hai kết quả có thể khác nếu Range step = 5 phút trong khi backend scrape mỗi 15 giây. Nếu cần cực tiểu free memory trong 1h, thay biểu thức backend thế nào?

**Gợi ý:** max_over_time xét raw samples trong cửa sổ; panel Max chỉ xét điểm trả về theo step. Để tìm mức thấp nhất dùng **min_over_time(node_memory_MemAvailable_bytes[1h])** theo ngữ nghĩa và labels thực của nguồn.

### Bài tập G — Kiểm tra freshness

Một panel Last not null hiển thị latency 150 ms, nhưng sample cuối từ 20 phút trước.

Hãy liệt kê ít nhất bốn bước kiểm tra: scrape target, timestamp mẫu, time range, query/filter, Grafana panel reduction, backend ingestion. Đề xuất cách hiển thị để người xem không diễn giải 150 ms thành latency hiện tại.

### Bài tập H — Nhiều series và transformation

PromQL trả RPS riêng cho 5 region. Người học muốn một Stat “Tổng RPS” và một Table “RPS theo region”.

Hãy giải thích khi nào dùng **sum()** trong PromQL, khi nào giữ **sum by (region)**, và tại sao chọn Mean/Last trong Grafana không tự biến RPS từng region thành tổng RPS.

## 22. Checklist trước khi công bố dashboard

- [ ] Panel ghi rõ **đại lượng**, **đơn vị**, **service/env** và **time range**.
- [ ] Đã chọn đúng câu hỏi: cuối, cuối hợp lệ, trung bình, thấp nhất hay cao nhất.
- [ ] Đã kiểm tra query có một hay nhiều series/fields.
- [ ] Hiểu Last có thể lấy điểm cuối nhận được, không bảo đảm dữ liệu mới.
- [ ] Last not null không che mất sự cố thu thập; có freshness/No data.
- [ ] Giá trị 0 không bị nhầm với null hoặc NaN.
- [ ] Mean của điểm query không bị gọi nhầm là trung bình có trọng số theo thời gian.
- [ ] Mean error ratio không thay ratio tổng khi traffic giữa nhóm khác nhau.
- [ ] p95/p99 không bị lấy trung bình sai ngữ nghĩa.
- [ ] Min/Max được gắn với đúng chiều xấu/tốt của metric.
- [ ] Query step và cửa sổ tính đủ độ phân giải cho spike cần quan sát.
- [ ] Biết Reduce thực hiện ở panel, transformation hay PromQL backend.
- [ ] Đã kiểm tra transformations không rút gọn sai hoặc rút gọn hai lần.
- [ ] Threshold dùng thang đơn vị và tỷ lệ phần trăm chính xác.
- [ ] Không coi màu của panel là một alert rule đã được triển khai.
- [ ] Có Time series, Explore và liên kết logs/traces khi cần điều tra.
- [ ] Đã thử với time range lịch sử, thiếu dữ liệu và trường hợp nhiều series.
- [ ] Nội dung tooltip/description giúp người xem ra quyết định đúng.

## 23. Ghi nhớ

**Last** lấy điểm cuối của chuỗi được trả về; **Last (not null)** lấy điểm cuối không null, nhưng có thể đã cũ. **Mean** tóm tắt mức trung bình các điểm, dễ che spike và không tự đồng nghĩa với trung bình theo request hoặc theo thời gian. **Min** và **Max** cho biết cực trị được quan sát trong dữ liệu đầu vào, không tự nói thời lượng sự kiện hay bảo đảm đã thấy mọi điểm thô.

Khi thiết kế panel Grafana, hãy bắt đầu từ **câu hỏi vận hành**, sau đó xác định **datasource, expression, series, time range, step, transformations và reducer**. Chọn ngưỡng phù hợp với ý nghĩa của kết quả, kiểm tra No data/freshness, và giữ đường điều tra metrics → logs → traces. Một dashboard đáng tin không chỉ hiện được một số đẹp: nó cho biết **con số đó được tính từ đâu và hỗ trợ quyết định nào**.
