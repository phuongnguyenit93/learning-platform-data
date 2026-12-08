# Phân biệt phân bố giá trị với xu hướng theo thời gian

Hai dịch vụ có cùng độ trễ trung bình **300 ms**, nhưng một dịch vụ trả lời mọi request quanh 300 ms, còn dịch vụ kia thường phản hồi trong 100 ms và đôi khi mất hơn 1 giây. Nếu chỉ nhìn **đường trung bình theo thời gian**, người trực có thể kết luận hai dịch vụ giống nhau. Nếu nhìn **phân bố độ trễ**, sự khác biệt về trải nghiệm của nhóm request chậm sẽ hiện rõ.

Bài học thuộc chương **Phân bố và trạng thái** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Chủ đề trực tiếp của bài này là phân biệt **“giá trị thay đổi khi nào?”** với **“các giá trị tập trung ở đâu và phân tán ra sao?”**.

> **Nguyên tắc cốt lõi:** Biểu đồ **Time series** ưu tiên trục **thời gian** và diễn biến của đại lượng; **Histogram** ưu tiên **tần suất/phân bố các giá trị** trong một tập quan sát; **Heatmap** có thể cho thấy **phân bố thay đổi theo thời gian**. Không thể khôi phục phân bố đầy đủ chỉ từ một đường trung bình hoặc p95 đã tổng hợp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chuỗi thời gian**, **phân bố giá trị**, **tần suất**, **bucket/bin**, **percentile** và **nhóm trạng thái**.
2. Chọn đúng giữa **Time series**, **Histogram**, **Heatmap**, **Stat**, **Bar chart** và **State timeline/Status history** cho câu hỏi vận hành cụ thể.
3. Giải thích vì sao hai hệ thống có cùng mean hoặc một đường p95 tương tự vẫn có thể có phân bố khác nhau.
4. Hiểu các điều kiện đầu vào để dựng histogram từ **giá trị quan sát riêng lẻ** hoặc **các bucket đếm đã tổng hợp**, tránh nhầm với một tập điểm time series.
5. Đọc đúng **Prometheus classic histogram** gồm các bucket tích lũy, cách dùng **rate/increase** và **histogram_quantile**.
6. Biết cách dùng dữ liệu từ Loki hoặc SQL để phân tích phân bố và nhận ra giới hạn của dữ liệu traces từ Tempo khi có sampling.
7. Kiểm tra dữ liệu trong **Explore**, **Inspect → Data/Query inspector**, xác minh time range, labels, units, bucket width, sample count và tác động của việc thay đổi khoảng thời gian.
8. Tự xây một panel mô tả **xu hướng** và một panel mô tả **phân bố**, sau đó nêu kết luận có bằng chứng và giới hạn.

## 2. Câu hỏi nào cần thời gian, câu hỏi nào cần phân bố?

### 2.1. Xu hướng theo thời gian

Một câu hỏi về **xu hướng** đặt trọng tâm vào **thời điểm**:

- Request rate tăng từ lúc nào?
- p95 latency tăng sau deployment hay trước deployment?
- Error ratio đã trở về mức nền chưa?
- CPU, queue depth hoặc số request lỗi biến động theo từng phút thế nào?

Biểu đồ thường có **trục X là timestamp**; trục Y là giá trị metric, ví dụ requests/s, %, milliseconds hoặc seconds.

### 2.2. Phân bố giá trị

Một câu hỏi về **phân bố** đặt trọng tâm vào **các giá trị xảy ra với tần suất bao nhiêu**:

- Phần lớn request mất bao nhiêu mili giây?
- Có bao nhiêu request vượt 500 ms, 1 giây?
- Response size tập trung ở 1 KB hay có đuôi lớn?
- Có hai nhóm request nhanh và chậm không?
- Có nhiều ngoại lệ (outlier) hay một phân bố trải rộng?

Biểu đồ Histogram điển hình có **trục X là khoảng giá trị**, ví dụ 0–200 ms, 200–500 ms, 500–1.000 ms; trục Y là **số quan sát** hoặc **tỷ phần/tần suất**, tùy cách cấu hình và dữ liệu.

**Lưu ý:** Histogram thông thường không cho biết **chính xác các request chậm xảy ra lúc nào**, vì vị trí thời gian không phải trục chính.

### 2.3. Phân bố biến đổi theo thời gian

Nếu muốn hỏi: “**Các request chậm xuất hiện nhiều hơn từ lúc nào?**”, có thể cần **Heatmap phân bố theo thời gian**:

- **X:** các khoảng thời gian.
- **Y:** bucket của độ trễ hoặc giá trị.
- **Màu:** số lượng hoặc mức độ trong bucket tại khoảng thời gian đó.

Heatmap kết hợp hai chiều, nhưng muốn đọc đúng phải biết dữ liệu đưa vào là **count per bucket**, **rate per bucket** hay dạng khác.

### 2.4. Chọn nhanh theo mục tiêu

| Câu hỏi | Visualization phù hợp ban đầu | Vì sao |
|---|---|---|
| p95 latency tăng vào lúc nào? | **Time series** | Giữ trục thời gian |
| Request latency thường rơi vào khoảng nào? | **Histogram** | Đếm/tổng hợp theo khoảng giá trị |
| Nhóm latency cao xuất hiện nhiều hơn sau deploy khi nào? | **Heatmap** | Biểu diễn bucket theo thời gian |
| Giá trị p95 hiện tại là bao nhiêu? | **Stat** | Nhấn mạnh một giá trị được chọn |
| Bao nhiêu request thuộc mỗi HTTP status code? | **Bar chart / Table** | Nhóm phân loại rời rạc |
| Instance nào chuyển Healthy → Degraded → Down lúc nào? | **State timeline / Status history** | Trạng thái rời rạc theo thời gian |
| Một request chậm trải qua những span nào? | **Tempo trace view** | Cấu trúc cha–con và thời lượng span |

**State timeline** không phải histogram: nó biểu diễn **các trạng thái theo trục thời gian**, không trả lời trực tiếp phân bố số đo liên tục. Điều này quan trọng trong chương **Phân bố và trạng thái** khi tên visualization có vẻ tương đồng.

## 3. Ví dụ hai nhóm có cùng trung bình nhưng khác trải nghiệm

Xét 10 request trong cùng một khoảng đo, tất cả độ trễ tính bằng **ms**.

**Nhóm A — độ trễ ổn định:**

~~~text
300, 300, 300, 300, 300, 300, 300, 300, 300, 300
~~~

**Nhóm B — phần lớn nhanh nhưng có đuôi chậm:**

~~~text
100, 100, 100, 100, 100, 100, 100, 100, 1100, 1100
~~~

Cả hai đều có **mean = 300 ms**:

~~~text
Mean A = (10 × 300) / 10 = 300 ms
Mean B = (8 × 100 + 2 × 1100) / 10 = 300 ms
~~~

Nhưng:

- **A:** mọi request đều 300 ms.
- **B:** 80% request là 100 ms, còn 20% request phải đợi 1.100 ms.
- **Median (p50) B** theo quy tắc thông dụng = 100 ms, còn A = 300 ms.
- **p90 B** theo cách tính nearest-rank cho 10 điểm là 1.100 ms; **p90 A** là 300 ms.

Có nhiều phương pháp nội suy percentile; với cỡ mẫu nhỏ, kết quả p90 có thể khác theo công cụ. Điểm chính **không phụ thuộc** phương pháp: nhóm B có một **đuôi chậm rõ rệt** dù mean giống A.

### 3.1. Nếu chỉ hiển thị một điểm trung bình

| Nhóm | Số request | Mean latency | Số request trên 500 ms |
|---|---:|---:|---:|
| A | 10 | 300 ms | 0 |
| B | 10 | 300 ms | 2 |

Một panel **Stat** hiển thị mean sẽ cho **300 ms** ở cả hai nhóm. Một **Time series của mean theo phút** cũng có thể trông tương tự nếu mỗi phút đều chứa cùng kiểu phân bố này.

**Kết luận được phép:** Trung bình giống nhau. **Kết luận không được phép:** Mọi request hoặc trải nghiệm tail latency giống nhau.

### 3.2. Nếu nhìn Histogram

Chọn ba khoảng giá trị minh họa:

| Bucket độ trễ | Nhóm A | Nhóm B |
|---|---:|---:|
| [0, 200) ms | 0 | 8 |
| [200, 500) ms | 10 | 0 |
| [500, 1200) ms | 0 | 2 |
| **Tổng** | **10** | **10** |

Histogram của A tập trung vào khoảng 200–500 ms. Histogram của B có một nhóm rất nhanh và một nhóm rất chậm. Hai phân bố khác hẳn nhau dù cùng mean.

**Cách đọc:** Trục X là **khoảng độ trễ**, không phải 10:00, 10:01…; trục Y là **tần suất request** trong mỗi khoảng. Chiều rộng bucket do người thiết kế chọn và phải được ghi rõ.

### 3.3. Sơ đồ tư duy

~~~mermaid
flowchart TD
    R["10 request mỗi nhóm<br/>latency quan sát được"] --> M["Tính mean"]
    R --> H["Phân loại vào latency bins"]
    M --> S["A = 300 ms<br/>B = 300 ms"]
    H --> HA["Histogram A<br/>10 request ở 200–500 ms"]
    H --> HB["Histogram B<br/>8 request dưới 200 ms<br/>2 request trên 500 ms"]
    S --> T["Một số tổng hợp không cho biết<br/>đuôi chậm và độ phân tán"]
    HA --> C["So sánh hình dạng phân bố"]
    HB --> C
~~~

## 4. Ngược lại: hai tập có cùng histogram nhưng khác xu hướng

Giả sử đều có **5 request nhanh (100 ms)** và **5 request chậm (1.000 ms)**. Hai kịch bản:

- **Kịch bản X:** Năm request chậm xảy ra liên tiếp **sau** một deployment.
- **Kịch bản Y:** Request nhanh và chậm xen kẽ trong suốt giai đoạn.

Histogram trên toàn thời gian có thể **giống hệt nhau**: 5 request ở bucket nhanh, 5 request ở bucket chậm. Nhưng diễn biến vận hành khác nhau:

| Mốc | Kịch bản X | Kịch bản Y |
|---|---:|---:|
| 10:00 | 100 ms | 100 ms |
| 10:01 | 100 ms | 1.000 ms |
| 10:02 | 100 ms | 100 ms |
| 10:03 | 100 ms | 1.000 ms |
| 10:04 | 100 ms | 100 ms |
| 10:05 | 1.000 ms | 1.000 ms |
| 10:06 | 1.000 ms | 100 ms |
| 10:07 | 1.000 ms | 1.000 ms |
| 10:08 | 1.000 ms | 100 ms |
| 10:09 | 1.000 ms | 1.000 ms |

**Kịch bản X** gợi ý có sự thay đổi theo mốc thời gian. **Kịch bản Y** gợi ý một đặc tính xen kẽ tồn tại xuyên suốt. Một Histogram gộp toàn giai đoạn không phân biệt được hai kịch bản; **Time series hoặc Heatmap** giúp trả lời “**lúc nào?**”.

> **Hai câu hỏi bổ sung nhau:** “Có bao nhiêu request chậm?” là về phân bố; “Request chậm bắt đầu xuất hiện khi nào?” là về thời gian.

## 5. Một quan sát, một time series point và một bucket khác nhau

Trong hệ thống observability, dữ liệu đến Grafana ở nhiều mức tổng hợp. Hiểu **đơn vị được đếm** là điều kiện tiên quyết.

| Dữ liệu | Một phần tử biểu diễn | Dùng để suy phân bố request latency được không? |
|---|---|---|
| Một log record chứa duration của **một request** | Một request được ghi log | Có thể, nếu dữ liệu đủ đầy và độ bao phủ được hiểu rõ |
| Một span Tempo chứa duration | Một span/operation, có thể nằm trong request được lấy mẫu | Chỉ đại diện các spans/traces có trong tập được lưu |
| Một mẫu **request rate** | Tốc độ ước tính tại một mốc | **Không** phải một request latency |
| Một điểm **p95 latency** | Một percentile đã tính cho một khoảng/group | **Không** thể khôi phục toàn phân bố gốc |
| Một điểm **mean latency** | Trung bình của nhiều request | **Không** cho biết đuôi hay phương sai |
| Một Prometheus **histogram bucket** | Bộ đếm quan sát nằm dưới một ngưỡng (classic histogram) | Có thể ước lượng phân bố nếu có đủ bucket/count và ngữ nghĩa đúng |
| Một row SQL đã **GROUP BY** | Kết quả tổng hợp của nhiều events | Tùy nó lưu count per bucket hay chỉ một giá trị tóm tắt |

Đặc biệt: Nếu panel Histogram nhận **60 giá trị p95**, mỗi giá trị tương ứng một phút, nó có thể tạo ra **“phân bố của 60 p95 theo phút”**. Đây **không phải** phân bố latency của tất cả request trong giờ đó. Hai đối tượng thống kê có thể hoàn toàn khác nhau.

## 6. Cách dựng Histogram từ các giá trị quan sát

### 6.1. Bins/buckets là gì?

Histogram chia trục giá trị thành các khoảng gọi là **bin** hoặc **bucket**, rồi đếm số quan sát trong từng khoảng.

Ví dụ độ trễ đo bằng ms:

~~~text
0–200 ms        : 8 request
200–500 ms      : 0 request
500–1200 ms     : 2 request
~~~

Tổng **10 request** nếu các khoảng không chồng nhau và bao phủ toàn bộ tập quan sát.

Cần xác định quy ước biên, ví dụ:

~~~text
[0, 200)      gồm 0 nhưng không gồm 200
[200, 500)    gồm 200 nhưng không gồm 500
[500, 1200)   gồm 500 nhưng không gồm 1200
~~~

Không chọn một dãy bucket mà vô tình bỏ các quan sát nằm ngoài rìa, như các request trên 1200 ms, mà vẫn gọi biểu đồ là “phân bố toàn bộ request”.

### 6.2. Bucket width làm đổi hình dạng biểu đồ

Với cùng dữ liệu, các cách chia như **mỗi 50 ms**, **mỗi 200 ms** hoặc bucket được thiết kế theo ngưỡng SLO có thể dẫn đến hình dạng biểu đồ rất khác.

| Chọn bin | Lợi ích | Rủi ro |
|---|---|---|
| Rất hẹp | Thấy các cụm nhỏ và outlier chi tiết | Nhiều bin ít count, nhiễu khi dữ liệu ít |
| Rộng | Dễ đọc tổng quan, ít thanh | Che hai cụm nhanh/chậm, che tail |
| Theo ngưỡng kỹ thuật | Dễ biết số request trên SLO | Khó đánh giá hình dạng bên trong từng khoảng |
| Không đều độ rộng | Phù hợp độ trễ có đuôi dài | So chiều cao count giữa bin rộng/hẹp có thể gây hiểu nhầm |

Nếu **các bin có độ rộng khác nhau**, chiều cao **count thô** không nên bị diễn giải như mật độ xác suất ngang nhau theo trục X. Khi cần so mật độ, phải chuẩn hóa theo độ rộng bin và giải thích rõ.

### 6.3. Số lượng, tỷ phần và mật độ

Một histogram có thể biểu diễn:

- **Count:** bao nhiêu quan sát nằm trong từng bucket.
- **Relative frequency:** count / tổng số quan sát; tổng tỷ phần các bucket hợp lệ bằng 1 (hoặc 100%).
- **Density:** cần tính thêm độ rộng bucket; phù hợp khi so sánh các khoảng có kích thước khác nhau.

Ví dụ hai nhóm có lượng request rất khác: A có **100 request**, B có **1.000.000 request**. So sánh các thanh **count** có thể khiến B gần như luôn cao hơn. Muốn so **hình dạng phân bố**, có thể chuẩn hóa sang **tỷ phần** nhưng vẫn cần xem **sample size**; 30% của 10 quan sát không đáng tin như 30% của hàng triệu quan sát trong mọi tình huống.

### 6.4. Percentile không phải là bucket

- **p50 (median):** mốc giá trị mà khoảng một nửa quan sát ở phía không lớn hơn nó, theo quy ước percentile.
- **p95:** mốc giá trị khoảng 95% quan sát không lớn hơn nó.
- **Bucket [200, 500) ms:** khoảng giá trị dùng để đếm, không phải percentile.

**p95 = 800 ms** không có nghĩa **95% request chính xác 800 ms**. Nó mô tả vị trí một phân vị trong phân bố; không cho biết trực tiếp dạng nhiều đỉnh, số lượng mẫu hay phần đuôi phía trên.

## 7. Histogram, Time series và Heatmap: cách đọc trục

| Thuộc tính | Time series | Histogram | Heatmap phân bố theo thời gian |
|---|---|---|---|
| **Trục X** | Thời gian | Khoảng giá trị (latency, bytes...) | Thời gian |
| **Trục Y** | Giá trị metric | Count, tỷ phần hoặc density | Bucket giá trị |
| **Màu** | Phân biệt series/ngưỡng | Nhóm hoặc cách thể hiện tần suất | Số lượng/cường độ trong ô thời gian × bucket |
| **Đầu vào thường gặp** | Numeric series có timestamps | Giá trị quan sát hoặc bảng bucket counts thích hợp | Dữ liệu bucketed theo thời gian |
| **Trả lời** | Thay đổi khi nào? | Phổ giá trị có dạng gì? | Phân bố thay đổi khi nào? |
| **Giữ thứ tự thời gian** | Có | Thường không | Có theo các time bins |
| **Bẫy** | Mean che tail; độ phân giải làm mượt | Gộp toàn range che mốc sự cố | Màu bị ảnh hưởng bởi bucket width/normalization |

### 7.1. Time series có thể chứa percentile nhưng không biến thành phân bố

Một query p95 chạy mỗi phút tạo ra **một dãy giá trị p95 theo thời gian**. Nó rất hữu ích để thấy tail latency bắt đầu tăng khi nào. Tuy nhiên **mỗi điểm p95 là tóm tắt của nhiều request** trong cửa sổ; panel không thể từ dãy p95 này suy ra mỗi request đã mất bao lâu.

### 7.2. Histogram có thể lấy input là time series nhưng vẫn bỏ thứ tự thời gian

Trong một số luồng dữ liệu, Histogram visualization có thể được tạo từ **các giá trị số của một hoặc nhiều series đang có**. Nó nhóm các điểm đầu vào theo **giá trị**, không phải theo timestamp. Nếu mỗi điểm đầu vào là **p95 của một phút**, đơn vị quan sát của histogram là **một p95-per-minute**, không phải **một HTTP request**.

Cần ghi rõ “Histogram của **mỗi request latency**” hay “Histogram của **các giá trị p95 theo phút**”. Nếu không phân biệt, tên panel dễ làm người xem ngộ nhận.

### 7.3. Heatmap cho biết thêm điều gì?

Giả sử sau deploy lúc 14:05, tỷ phần các request ở bucket **trên 1 giây** tăng đột ngột. Một heatmap theo **time × latency bucket** có thể cho thấy vùng màu mạnh xuất hiện ở bucket cao sau mốc 14:05.

Trái lại, histogram của cả 13:00–15:00 chỉ cho biết có một nhóm request chậm, **không chỉ ra lúc nào nhóm đó hình thành**.

**Lưu ý:** Heatmap có thể nhận dữ liệu đã được backend phân bucket hoặc tự tạo bins tùy visualization/phiên bản. Trước khi diễn giải màu, cần biết đó là **count mỗi interval**, **rate**, hay mức được chuẩn hóa. Không so trực tiếp độ đậm màu giữa hai heatmap có time bin, bucket width hoặc thang màu khác nhau.

## 8. Prometheus: Classic histogram chứa dữ liệu gì?

Một ứng dụng instrument HTTP duration bằng **Prometheus classic histogram** có thể xuất các time series như:

~~~text
http_request_duration_seconds_bucket{service="checkout",le="0.1"}  80
http_request_duration_seconds_bucket{service="checkout",le="0.3"}  210
http_request_duration_seconds_bucket{service="checkout",le="1"}    290
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 300
http_request_duration_seconds_count{service="checkout"}           300
http_request_duration_seconds_sum{service="checkout"}             72.5
~~~

Các con số này **chỉ minh họa** ở một thời điểm. Tên metric/labels thực tế có thể khác. Trong classic histogram:

- **_bucket{le="x"}** là **counter tích lũy**: số quan sát có giá trị **nhỏ hơn hoặc bằng x** từ lúc bắt đầu tính counter (và có thể reset khi tiến trình restart).
- **_bucket{le="+Inf"}** bao gồm toàn bộ quan sát, thông thường bằng **_count** nếu cùng phạm vi series và thời điểm.
- **_count** là tổng số quan sát đã ghi nhận.
- **_sum** là tổng các giá trị quan sát, trong ví dụ có đơn vị **giây** nếu đo duration seconds.
- Các bucket với le lớn hơn phải có giá trị tích lũy **không nhỏ hơn** các bucket trước khi cùng nhãn và thời điểm.

**Không vẽ trực tiếp các counter tích lũy như tần suất từng bucket!** Bucket le="1" **đã bao gồm** những request dưới 0.1 s và 0.3 s. Các bucket chồng lấp theo quy tắc tích lũy.

### 8.1. Chuyển bucket tích lũy thành count theo khoảng

Từ ví dụ trên:

| Khoảng độ trễ | Cách tính | Count minh họa |
|---|---|---:|
| Không lớn hơn 0,1 s | le=0.1 | 80 |
| (0,1; 0,3] s | le=0.3 − le=0.1 | 210 − 80 = 130 |
| (0,3; 1] s | le=1 − le=0.3 | 290 − 210 = 80 |
| Lớn hơn 1 s | le=+Inf − le=1 | 300 − 290 = 10 |
| **Tổng** | le=+Inf | **300** |

Bảng này mô tả **toàn bộ quan sát tích lũy từ lúc counter được tính** tại mốc minh họa. Khi muốn phân bố **5 phút gần nhất**, cần dùng **increase** hoặc **rate** trên bucket counters để lấy phần gia tăng trong cửa sổ, chứ không đọc raw cumulative counters và gọi đó là 5 phút.

### 8.2. Truy vấn phân bố trong cửa sổ 5 phút

Một biểu thức PromQL phù hợp cho **tốc độ tích lũy theo ngưỡng le** của checkout:

~~~promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

Mỗi series trả về ứng với một **le** và có đơn vị gần **observations/giây**. Đây vẫn là **các bucket tích lũy theo le**, không phải các khoảng không chồng lấp. Một visualization Heatmap hỗ trợ dữ liệu histogram bucket có thể dùng cấu trúc phù hợp; tùy plugin/phiên bản, dữ liệu có thể phải được chuyển đổi sang dạng bins đúng nghĩa.

Để lấy mức tăng ước lượng của bucket counters trong 5 phút, dùng:

~~~promql
sum by (le) (
  increase(
    http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

Đây là **ước lượng số quan sát không vượt ngưỡng le trong 5 phút**, chứ không phải count nguyên từ một bảng sự kiện gốc; **increase** có thể trả giá trị không nguyên vì cơ chế ngoại suy và xử lý reset counter. Khi biểu diễn tần suất theo từng khoảng, cần lấy **hiệu giữa hai ngưỡng liên tiếp** và giữ cùng thời gian/nhóm.

### 8.3. Vẽ p95 theo thời gian từ classic histogram

Muốn trả lời “p95 latency của checkout tăng khi nào?” dùng:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        env="prod",
        service="checkout"
      }[5m]
    )
  )
)
~~~

Biểu thức này trả **một chuỗi p95 được ước lượng theo thời gian**, phù hợp với **Time series** hoặc **Stat**. Nó không phải là một histogram visualization chứa toàn bộ các bins. Giá trị được **ước lượng từ bucket boundaries**, nên độ chính xác tùy thiết kế buckets, số lượng quan sát và loại histogram.

Để xem request volume tương ứng:

~~~promql
sum(
  rate(
    http_request_duration_seconds_count{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

Đặt p95 cạnh traffic giúp tránh đánh giá thái quá một p95 dao động mạnh khi chỉ có rất ít request.

### 8.4. Classic histogram và native histogram

Prometheus còn có **native histograms**, với cách lưu bucket khác classic histogram. Một số hàm PromQL hỗ trợ native histogram và cú pháp có thể khác cách dùng classic **_bucket{le=...}**. Bài này dùng **classic histogram để minh họa**; không giả định mọi metric cùng tên đều xuất đủ **_bucket**, **_sum**, **_count**, hoặc mọi plugin/Grafana đều chuyển native histogram theo cùng cách.

Trước khi viết query, xem **metric type** thực tế, labels, khả năng backend và định dạng kết quả trong Explore. **Summary** chứa quantile có thể **không gộp được thành phân bố toàn service** theo cách histogram buckets; không lấy trung bình các p95 của instance để coi là p95 toàn service.

## 9. Cần giữ chiều nhóm khi so phân bố

Nếu checkout có nhiều **region** hoặc **route**, một phân bố được tổng hợp toàn bộ có thể che một nhóm nhỏ bị chậm. Ví dụ:

- Region APAC: 99% request nhanh.
- Region EU: một phần lớn request chậm.
- Tổng toàn hệ thống: phần lớn traffic từ APAC nên histogram chung nhìn vẫn tốt.

Để thấy sự khác biệt, có thể giữ một nhãn nhóm trong PromQL:

~~~promql
sum by (region, le) (
  rate(
    http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

Nếu muốn p95 theo vùng:

~~~promql
histogram_quantile(
  0.95,
  sum by (region, le) (
    rate(
      http_request_duration_seconds_bucket{
        env="prod",
        service="checkout"
      }[5m]
    )
  )
)
~~~

**Hai query vẫn phục vụ hai câu hỏi khác nhau:** query đầu giữ thông tin theo **bucket**; query sau trả **p95 theo region theo thời gian**.

**Hạn chế cardinality:** Không nhóm theo ID từng request, URL thô chứa ID, trace ID hoặc biến có số lượng giá trị quá lớn. Nếu cần điều tra một request cụ thể, dùng logs/traces có liên kết phù hợp thay vì thêm nhãn metric có cardinality cao.

## 10. Từ Loki: phân bố các giá trị trong log

Nếu ứng dụng log mỗi request ở định dạng JSON, chẳng hạn:

~~~json
{
  "service": "checkout",
  "duration_ms": 840,
  "status": 200,
  "trace_id": "example-trace-id"
}
~~~

thì mỗi log record có thể chứa một **quan sát latency**. Nhưng việc log có đầy đủ mỗi request hay chỉ một phần phụ thuộc thiết kế ứng dụng, sampling và pipeline.

### 10.1. LogQL theo thời gian

Nếu Loki có stream label **service="checkout"**, parser JSON trích được field **duration_ms** dạng số, có thể dùng LogQL **unwrapped metric query** minh họa:

~~~logql
quantile_over_time(
  0.95,
  {service="checkout"}
    | json
    | unwrap duration_ms
    | __error__="" [5m]
)
~~~

Đây là truy vấn **p95 của các giá trị duration_ms được trích từ log trong cửa sổ 5 phút**, thường trả time series theo stream có dữ liệu. Cần điều chỉnh log format/label và kiểm tra cú pháp trên bản Grafana/Loki thực tế; nếu có nhiều streams, phải xác định cách tổng hợp/nhóm và tính đúng phân vị thay vì lấy trung bình các p95 riêng lẻ.

Nếu log duration là chuỗi như **"840ms"**, thao tác unwrap có thể yêu cầu **duration converter/parser** thích hợp thay vì coi là số đơn vị ms. Khi biểu diễn, cần xác nhận **đơn vị** trước khi đặt ngưỡng hoặc so với metric Prometheus tính bằng seconds.

### 10.2. Vì sao log metric p95 vẫn chưa phải histogram đầy đủ?

Truy vấn trên trả **một percentile theo các mốc thời gian**. Nó không trả danh sách từng log duration đã được phân bucket để tạo histogram đầy đủ.

Nếu muốn xây **phân bố từ các log events**, có thể chọn nguồn truy xuất phù hợp để lấy **các giá trị duration của từng sự kiện** hoặc tính **counts theo bucket** ở tầng có khả năng xử lý. Đừng chỉ đưa một dãy p95 log metric vào Histogram rồi đặt tên “phân bố mọi request”.

**Giới hạn quan trọng:**

- Log có thể bị lọc theo level; nếu chỉ log ERROR, phân bố đại diện lỗi, không đại diện mọi request.
- Có thể có sampling, drop log hoặc ingest lag.
- Truy vấn logs thường có giới hạn số dòng trả về, retention và quyền truy cập.
- Timestamp log khác timestamp metric nếu pipeline có độ trễ.
- Một request có thể có nhiều dòng log, cần nhận biết đơn vị quan sát trước khi đếm.

## 11. SQL: lấy raw durations hay aggregate theo bucket

Nếu môi trường sử dụng SQL data source để lưu **một hàng cho mỗi request**, ta có hai cách có ý nghĩa khác nhau.

### 11.1. Trả durations gốc cho Histogram

Ví dụ PostgreSQL minh họa, với bảng giả định **http_requests(ts, service, env, duration_ms)**:

~~~sql
SELECT
  ts AS time,
  duration_ms
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = 'prod'
  AND service = 'checkout'
  AND duration_ms IS NOT NULL
ORDER BY ts;
~~~

Nếu Grafana Histogram visualization/adapter hỗ trợ kiểu input này, có thể nhóm các **giá trị duration_ms** theo bins ở panel. Người học phải xác nhận cột **duration_ms** là numeric, unit là ms và panel thực sự nhận **đủ quan sát**.

**Không coi LIMIT là một phép lấy mẫu thống kê ngẫu nhiên.** Ví dụ **ORDER BY ts LIMIT 1000** sẽ ưu tiên các request đầu khoảng time range và có thể gây sai lệch phân bố nếu latency đổi theo thời gian. Với khối dữ liệu lớn, nên thiết kế aggregate ở backend hoặc sampling được ghi rõ phương pháp.

### 11.2. Tổng hợp tần suất trong PostgreSQL

PostgreSQL có hàm **width_bucket** để phân khoảng giá trị số. Ví dụ giả định muốn chia từ 0 đến dưới 2000 ms thành 10 bins bằng nhau:

~~~sql
SELECT
  width_bucket(duration_ms, 0, 2000, 10) AS bucket_index,
  COUNT(*) AS request_count
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = 'prod'
  AND service = 'checkout'
  AND duration_ms IS NOT NULL
GROUP BY 1
ORDER BY 1;
~~~

Với cú pháp PostgreSQL minh họa trên:

- Giá trị **0 ≤ duration_ms < 2000** rơi vào bins **1–10**.
- Giá trị nhỏ hơn 0 vào nhóm **0**; giá trị từ 2000 trở lên vào nhóm **11**.
- **bucket_index** là một mã bin, **không phải timestamp**.
- **COUNT(*)** là số request trong mỗi bin, nếu mỗi hàng gốc thực sự đại diện một request.

Kết quả này là **bảng bucket counts đã tổng hợp**. Có thể dùng **Bar chart** hoặc visualization/transformations phù hợp; không đưa count đã tổng hợp vào Histogram rồi để Histogram đếm chính những count values ấy, vì sẽ tạo “**phân bố của counts**” chứ không phải phân bố duration.

### 11.3. SQL theo thời gian là truy vấn khác

Muốn xem mean latency mỗi phút:

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  AVG(duration_ms) AS mean_duration_ms
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = 'prod'
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1;
~~~

Kết quả gồm **time và mean**, phù hợp Time series. Dù truy vấn xuất phát từ cùng bảng dữ liệu, nó đã loại bỏ phân bố của từng request trong mỗi phút.

Tương tự, nếu SQL đã nhóm theo **bucket latency và time bin**, có thể xây dữ liệu cho Heatmap, nhưng phải đảm bảo khung thời gian, đơn vị và số lượng thống kê được hiểu đúng.

## 12. Từ Tempo: trace duration và sampling

Tempo phục vụ **traces** và các **spans**. Một trace có thể chứa thời lượng của nhiều span, quan hệ cha–con và các thuộc tính; không nên nhầm:

- **Thời lượng của cả request/trace**.
- **Thời lượng của một span** như gọi database.
- **Thời lượng HTTP quan sát bởi metrics** ở gateway hoặc ứng dụng.

Chúng không nhất thiết có cùng điểm bắt đầu/kết thúc hay cùng đối tượng thống kê.

### 12.1. Tại sao phân bố traces có thể bị lệch?

Nếu hệ thống chỉ lưu **10% traces theo sampling**, phân bố trace duration là phân bố của **traces được lưu**, không tự động là phân bố của tất cả requests. Nếu sampling ưu tiên giữ request chậm hoặc lỗi, mẫu càng không đại diện cho toàn bộ traffic theo cùng tỷ lệ.

**Không mặc định**: “Trong Tempo có 100 traces, 20 traces trên 1 giây ⇒ 20% tất cả request của hệ thống chậm trên 1 giây”. Muốn suy ra tỷ lệ toàn traffic, cần hiểu sampling, đối tượng đo và cách thống kê.

### 12.2. Vai trò đúng của trace view

- Từ Time series p95, xác định khoảng latency bắt đầu tăng.
- Mở Explore hoặc data link đến Tempo để xem trace cụ thể có liên quan.
- Kiểm tra span nào chiếm thời gian, dependency nào chậm.
- Nếu môi trường có **trace-derived metrics hoặc TraceQL metrics**, xác nhận tính năng và ngữ nghĩa trước khi dựng chart.

Dùng trace để **giải thích cơ chế của một request hoặc nhóm mẫu**, không dùng một số traces tình cờ được mở để khẳng định phân bố của mọi request.

## 13. Chọn Time series, Histogram hay Heatmap trên Grafana

### 13.1. Nếu mục tiêu là phát hiện mốc bất thường

1. Chọn **Time series**.
2. Truy vấn p95, p99, mean, error ratio, throughput theo các cửa sổ có ý nghĩa.
3. Chú thích **window**, **unit** và **service/environment**.
4. Đặt annotation của deployment hoặc mốc thay đổi.
5. Khi thấy spike, thu hẹp time range và mở logs/traces để điều tra.

**Hạn chế:** p95 hoặc mean là thống kê tổng hợp; muốn biết một cụm request chậm có nhiều hay không, cần thêm histogram/heatmap hoặc bucket counts.

### 13.2. Nếu mục tiêu là hình dạng phân bố trên một giai đoạn

1. Chọn **Histogram** nếu có dữ liệu numeric đại diện **các quan sát cần đếm** và visualization hỗ trợ.
2. Chọn đúng **time range**. Histogram của 5 phút trước deploy và histogram của 5 phút sau deploy có thể khác nhau.
3. Chọn **bucket width** có ý nghĩa với độ trễ hay kích thước request.
4. Hiển thị **sample count**, khoảng giá trị và đơn vị.
5. Nếu so hai nhóm có lượng traffic chênh lớn, cân nhắc **tỷ phần** thay vì chỉ so count.
6. Đối chiếu với Time series nếu muốn biết **khi nào** phân bố thay đổi.

### 13.3. Nếu mục tiêu là phân bố biến đổi trong nhiều giai đoạn

1. Chọn **Heatmap**, khi dữ liệu có thể biểu diễn **time bin × value bin × count/intensity**.
2. Chọn thời gian đủ rộng và độ phân giải không che các biến động ngắn.
3. Xác nhận data source cung cấp raw observations hay histogram buckets, và panel có thể diễn giải đúng schema.
4. Kiểm tra các **bucket boundaries** và thang màu.
5. Không so heatmap có **time bins** hoặc chuẩn hóa màu khác nhau mà không quy đổi.

### 13.4. Những lựa chọn khác thuộc “trạng thái”

**State timeline** phù hợp nếu dữ liệu là các trạng thái như **Healthy, Degraded, Down** theo thời gian. Ví dụ muốn thấy checkout chuyển từ Healthy sang Down lúc 14:05, state timeline có thể trực quan hơn Histogram.

Nhưng nếu muốn biết **bao nhiêu phút dịch vụ ở trạng thái Down** trong cả ngày, đó là một **tổng hợp thời lượng theo trạng thái**; cần query/aggregation thích hợp rồi có thể hiển thị Bar chart hoặc Table. Thay đổi visualization mà không đổi dữ liệu không tự tính được thời lượng trạng thái.

## 14. Các bước thực hành trong giao diện Grafana

Tên vị trí nút có thể thay đổi theo phiên bản Grafana và plugin, nhưng có thể theo chu trình **Explore → panel Time series → Histogram/Heatmap → Inspect → so sánh**.

### 14.1. Chuẩn bị môi trường

Cần có:

- Grafana đã kết nối một nguồn có dữ liệu, ưu tiên **Prometheus** với histogram latency hoặc một **SQL data source** có cột numeric đại diện cho các request.
- Quyền tạo/sửa dashboard trong folder thực hành.
- Time range có dữ liệu, ví dụ **Last 1 hour** hoặc một khoảng tuyệt đối quanh incident.
- Kiến thức về **đơn vị**: backend dùng seconds hay milliseconds.
- Một câu hỏi cụ thể: phân bố latency checkout, hay xu hướng p95 checkout?

Nếu không có histogram latency, người học vẫn có thể dùng bảng 10 request ở mục 3 để làm bài phân tích trên giấy. **Không tạo metric giả trên production** chỉ để giống ví dụ.

### 14.2. Bài lab A — Time series p95 trên Prometheus

1. Mở **Explore**, chọn data source **Prometheus**.
2. Kiểm tra metric bucket có tồn tại hay không. Nếu môi trường có **http_request_duration_seconds_bucket**, xác nhận các labels.
3. Chạy biểu thức **histogram_quantile** ở mục 8.3, điều chỉnh metric/labels theo nguồn thật.
4. Quan sát p95 trong time range **Last 1 hour**.
5. Chọn khoảng thời gian có biến động (nếu có) và ghi mốc tăng/giảm.
6. Tạo panel **Time series**, đặt title ví dụ **Checkout p95 latency (5m)**, unit **seconds**.
7. Xem **Query inspector** và **Inspect → Data** để nhận diện kết quả gồm timestamp và giá trị p95.

**Câu hỏi:** Panel này có thể cho biết trong giờ vừa qua có chính xác bao nhiêu request ở khoảng 800–1000 ms không? — **Không**, vì p95 đã tóm tắt phân bố.

### 14.3. Bài lab B — Nhìn bucket counts

1. Trong Explore, chạy query **sum by (le) (increase(...[5m]))** ở mục 8.2.
2. Xem các series gắn nhãn **le**.
3. Ghi vài ngưỡng le và giá trị của một thời điểm truy vấn thích hợp.
4. Xác định đó là **cumulative counts** hay counts của từng khoảng không chồng lấp.
5. Với các ngưỡng sắp theo thứ tự tăng, lấy **hiệu giữa hai bucket liên tiếp** nếu muốn số lượng trong từng khoảng.
6. Kiểm tra có **+Inf**, thời gian cửa sổ, lượng request và số bucket hợp lệ hay không.

**Câu hỏi:** Nếu le=1 tăng 120 và le=0.3 tăng 90 trong cùng cửa sổ, số quan sát ở khoảng (0.3; 1] là bao nhiêu? — **30** (theo mức tăng được ước lượng). Không cộng 120+90 vì hai ngưỡng chồng lấp.

### 14.4. Bài lab C — Histogram từ dữ liệu quan sát

Nếu có SQL data source và bảng event duration:

1. Mở panel mới, chọn data source SQL tương ứng.
2. Truy vấn các giá trị duration_ms theo mục 11.1, giới hạn môi trường/thời gian phù hợp.
3. Kiểm tra trong **Inspect → Data** rằng trường **duration_ms** là numeric và các hàng đại diện cho đúng loại event.
4. Chọn visualization **Histogram** nếu được phiên bản/data frame hỗ trợ.
5. Điều chỉnh **bucket size**, **display name**, **unit**.
6. Thử bucket hẹp và bucket rộng; ghi nhận cách hình dạng thay đổi.
7. Thử một time range **trước deploy** và một time range **sau deploy**, giữ nguyên bucket definitions khi so sánh.
8. Nếu queries quá nặng hoặc dữ liệu đã aggregate theo bucket, dừng cách tải raw records và chuyển sang xử lý bucket counts tại backend.

**Điểm cần chứng minh:** Không thể xem count của một histogram đã tổng hợp như giá trị duration gốc để nhờ Histogram “đếm thêm lần nữa”.

### 14.5. Bài lab D — Heatmap nếu nguồn/phiên bản hỗ trợ

1. Tạo panel **Heatmap** với data source trả dữ liệu thời gian và bucket value phù hợp.
2. Nếu có classic histogram metrics, xác định cách Grafana/plugin xử lý dữ liệu bucket tích lũy; chuyển đúng sang cấu trúc buckets không chồng lấp khi cần.
3. Đặt time range quanh một khoảng có hiện tượng chậm.
4. Kiểm tra **trục Time**, **bucket Y** và **ý nghĩa màu** trong tooltip/legend.
5. Zoom vào một mốc có vùng màu ở bucket latency cao, rồi đối chiếu **Time series p95**.
6. Từ mốc đó, mở **Loki/Tempo** nếu dữ liệu có liên kết.

Nếu không có dữ liệu phù hợp, không cố ép dãy **p95 theo phút** thành heatmap của mọi request latency.

## 15. So sánh hai khoảng thời gian một cách công bằng

Một lỗi phổ biến là đặt histogram “**trước deployment: 5 phút**” cạnh “**sau deployment: 1 giờ**” rồi kết luận sau deploy nhiều request chậm hơn vì số count cao hơn. Hai histogram khác **thời lượng và lượng traffic** sẽ có count khó so trực tiếp.

### 15.1. Các điều kiện cần kiểm soát

| Yếu tố | Câu hỏi kiểm tra |
|---|---|
| **Time range** | Hai giai đoạn có cùng độ dài không? |
| **Traffic** | Số quan sát của mỗi giai đoạn là bao nhiêu? |
| **Sampling** | Dữ liệu có bị lấy mẫu/lọc khác nhau không? |
| **Service/route/region** | Có đang so cùng tập request không? |
| **Unit** | Seconds và milliseconds đã thống nhất chưa? |
| **Bucket boundaries** | Hai histogram dùng cùng các khoảng chưa? |
| **Normalization** | So counts, percentages hay density? |
| **Retained data** | Có giai đoạn nào mất scrape/log/trace không? |
| **Outlier handling** | Có cắt trục hoặc loại request > max bucket không? |

### 15.2. Hai ví dụ diễn giải

**Ví dụ 1:** Trước deploy có 100 request, 5 request trên 1 s; sau deploy có 1000 request, 30 request trên 1 s.

- Count trên 1 s tăng **5 → 30**.
- Tỷ phần trên 1 s giảm **5% → 3%**.

Nếu chỉ xem count, người học dễ nói “chậm hơn”, nhưng về **tỷ phần** tail latency lại giảm. Điều này không tự chứng minh service tốt hơn nếu lượng traffic, route mix hoặc sampling khác nhau.

**Ví dụ 2:** Hai giờ có mean giống nhau nhưng một giờ có nhiều request rất nhanh và rất chậm. Cần xem **histogram/percentiles**, không chỉ mean Time series.

## 16. Phân bố không tự chỉ ra nguyên nhân

Một histogram hai đỉnh có thể gợi ý:

- Hai nhóm route hoặc loại request có thời gian xử lý khác nhau.
- Cache hit và cache miss.
- Request nội vùng và xuyên vùng.
- Một số dependency chậm hoặc retry.
- Dữ liệu bị pha trộn giữa nhiều phiên bản ứng dụng.

Nhưng hình dạng hai đỉnh **không chứng minh** bất kỳ nguyên nhân nào. Quy trình điều tra:

~~~mermaid
flowchart TD
    A["Histogram cho thấy 2 nhóm latency"] --> B["Chia theo route / region / version<br/>giữ bucket/đơn vị nhất quán"]
    B --> C["Time series p95 / heatmap<br/>xem nhóm chậm xuất hiện lúc nào"]
    C --> D["Explore Loki<br/>lọc đúng service và time range"]
    D --> E["Từ trace_id/exemplar<br/>mở Tempo trace view"]
    E --> F["Đối chiếu span, dependency,<br/>triển khai và hành vi retry"]
    F --> G["Kiểm chứng giả thuyết<br/>bằng dữ liệu và thay đổi kiểm soát"]
~~~

Dùng **variables** như env, service, region, route đã chuẩn hóa để chọn nhóm; dùng **data links** hoặc **correlations** để chuyển sang logs/traces khi có đủ ngữ cảnh. **Mixed data source** có thể đặt các numeric series từ nhiều backend trong một panel, nhưng **không tự join phân bố requests** giữa Prometheus và Loki.

## 17. Các lỗi thường gặp

| Hiện tượng | Nhầm lẫn / nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mean latency bình thường nhưng khách hàng báo chậm | Đuôi phân bố cao, mean bị pha loãng | Xem p95/p99, histogram, số request chậm |
| Histogram trông có ít bins | Bucket width quá lớn hoặc dữ liệu ít | Thử bins phù hợp, ghi sample count |
| Histogram quá nhiều thanh rời | Bucket width quá nhỏ, ít quan sát mỗi bin | Tăng width hoặc gộp buckets có chủ đích |
| Histogram trên 24 giờ không cho biết lúc lỗi bắt đầu | Đã bỏ thứ tự thời gian | Dùng Time series hoặc Heatmap |
| Histogram của p95 bị gọi “phân bố mọi request” | Mỗi mẫu là p95 theo phút, không phải request | Quay lại raw observations/histogram buckets |
| Classic histogram le=1 được hiểu là 1 bucket riêng | Bucket le là counter **tích lũy** | Lấy hiệu bucket liên tiếp để có count từng khoảng |
| Cộng tất cả classic buckets cho tổng request | Đếm lặp do bucket cumulative | Dùng bucket **+Inf** hoặc **_count** đúng phạm vi |
| Heatmap màu đậm hơn ở time range dài | Độ rộng time bin/normalization thay đổi | Kiểm tra counts/rates, thang màu và độ phân giải |
| SQL bucket count bị đưa vào Histogram rồi sai | Histogram lại đếm các count values | Dùng Bar chart hoặc cấu trúc histogram bins thích hợp |
| Tỷ phần request chậm tăng bất thường | Trộn hai giai đoạn/route khác sample sizes | Lọc cùng cohort, kiểm tra số quan sát và thời gian |
| Query p95 mất dữ liệu | Histogram bucket vắng, window ngắn, metric sai | Xem raw buckets, traffic, scrape, query Inspector |
| p95 Prometheus khác p95 tính từ logs | Khác mẫu, sampling, window, unit hoặc instrumentation | Kiểm tra tập request, event completeness và labels |
| Không tìm thấy traces chậm | Trace sampling hoặc retention, không hẳn không có lỗi | Kiểm tra sampling và source khác |
| Status history bị hiểu là histogram | Một cái biểu diễn trạng thái theo thời gian, cái kia giá trị/đếm | Chọn visualization theo câu hỏi |
| So hai histogram có cùng count nhưng traffic khác | Không chuẩn hóa theo sample size | Xem counts và percentages song song |
| Một histogram che các giá trị cực đại | Trục bị cắt, thiếu overflow bucket hoặc query lọc | Kiểm tra range đầy đủ và outliers |
| Dùng histogram từ logs chỉ có ERROR | Tập dữ liệu chỉ chứa lỗi, không đại diện request chung | Ghi rõ cohort, log filtering và sampling |
| Thay time range thì histogram đổi | Tập quan sát và traffic đã đổi | So các khung bằng nhau; kiểm tra query filters |

## 18. Kịch bản vận hành: p95 checkout tăng sau deploy

Giả sử đội vận hành ghi nhận p95 tăng từ 300 ms lên 900 ms vào khoảng **14:05**, ngay sau một deployment. Cần làm rõ “toàn bộ request chậm hơn hay chỉ một nhóm nhỏ rất chậm?”.

### 18.1. Bước 1 — Time series tìm thời điểm

Dùng panel Time series với:

- **Request rate** để biết lưu lượng có đổi không.
- **p50/p95/p99 latency** khi backend có metric phù hợp.
- **HTTP 5xx requests/s** hoặc error ratio.
- Annotation deployment để nhìn mốc 14:05.

Câu trả lời ở bước này là **khi nào** các số tổng hợp thay đổi; chưa kết luận hình dạng phân bố.

### 18.2. Bước 2 — Histogram so trước/sau

Chọn hai giai đoạn có **cùng độ dài**, ví dụ **13:55–14:05** và **14:05–14:15**, giữ cùng service, region và bucket definitions.

Tự hỏi:

- Bucket trên 1 s có tăng về count và tỷ phần không?
- Có xuất hiện nhóm latency chậm mới không?
- Số quan sát có đủ lớn và không bị sampling thiên lệch không?
- Mean, median và p95 có đồng biến hay tách nhau?

### 18.3. Bước 3 — Heatmap xem chuyển động phân bố

Nếu có histogram buckets theo thời gian, dùng Heatmap để xác định:

- Vùng màu ở bucket cao bắt đầu gần 14:05 hay tồn tại từ trước?
- Nhóm request chậm có liên tục hay chỉ tạo một đợt ngắn?
- Khi rollback hoặc sửa dependency, vùng màu quay về bucket thấp lúc nào?

### 18.4. Bước 4 — Điều tra nguyên nhân có chứng cứ

Chia theo route/region/version (tránh cardinality quá cao), xem logs Loki ở thời gian liên quan và traces Tempo từ trace ID/exemplar. So sánh các spans chậm với bình thường, kiểm tra database calls, retries, cache misses.

**Kết luận có điều kiện:** “Từ 14:05, tỷ phần request trên 1 s tăng ở route checkout/create-order.” Đây là quan sát từ phân bố theo thời gian. “Deployment làm chậm database” chỉ được nói khi đã có bằng chứng truy vết, log, cấu hình hoặc kiểm thử phù hợp.

## 19. Bài tập thực hành củng cố

### Bài A — Cùng mean, khác phân bố

Cho hai nhóm request A/B ở mục 3:

1. Tính mean của hai nhóm.
2. Đếm số request lớn hơn 500 ms trong mỗi nhóm.
3. Chọn bins [0, 200), [200, 500), [500, 1200) và lập bảng count.
4. Nêu lý do một Stat chỉ hiển thị mean không đủ để kết luận trải nghiệm người dùng.
5. Đề xuất thêm một panel phù hợp cho người trực.

**Kết quả mong đợi:** Hai mean đều **300 ms**; A có **0**, B có **2** request trên 500 ms; Histogram làm rõ nhóm nhanh và tail chậm của B.

### Bài B — Cùng histogram, khác diễn biến

Cho kịch bản X/Y ở mục 4:

1. Vì sao histogram toàn 10 phút giống nhau?
2. Mỗi kịch bản có biểu hiện nào trên Time series?
3. Nếu muốn theo dõi từng phút có bao nhiêu request trên 500 ms, cần bổ sung phép nhóm theo **time window** nào?
4. Vì sao Heatmap phù hợp khi có rất nhiều time bins và latency bins?

**Gợi ý:** Histogram bỏ trục thời gian; để thấy thay đổi cần giữ time bins và counts tương ứng.

### Bài C — Classic histogram cumulative

Trong một cửa sổ 5 phút, giả sử kết quả **increase(_bucket[5m])** theo ngưỡng là:

| le | Tích lũy trong cửa sổ (ước lượng) |
|---|---:|
| 0.1 | 50 |
| 0.3 | 140 |
| 1 | 180 |
| +Inf | 200 |

Hãy tính:

1. Số quan sát trong (0.1, 0.3].
2. Số quan sát trong (0.3, 1].
3. Số quan sát trên 1 s.
4. Tỷ phần trên 1 s.
5. Vì sao **50 + 140 + 180 + 200** không phải tổng số request?

**Đáp án:** (1) **90**; (2) **40**; (3) **20**; (4) **20/200 = 10%**; (5) bucket tích lũy bị đếm lặp. Các số nguyên chỉ là minh họa; increase trong thực tế có thể trả giá trị không nguyên.

### Bài D — Ra quyết định về visualization

Chọn visualization phù hợp nhất:

1. Phân bố kích thước payload của request trong một giờ.
2. p95 tăng từ thời điểm nào sau deploy.
3. Phân bố độ trễ từ 0–2 s thay đổi qua từng 5 phút.
4. Instance nào chuyển **Healthy → Down → Healthy** theo thời gian.
5. Chỉ hiển thị p95 hiện tại của checkout.

**Đáp án gợi ý:** (1) Histogram; (2) Time series; (3) Heatmap; (4) State timeline/Status history; (5) Stat. Cách chọn còn phụ thuộc schema dữ liệu thật của môi trường.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Time series của mean latency ở hai service đều là 300 ms. Có thể khẳng định hai service có trải nghiệm người dùng tương đương không?

**Câu 2.** Vì sao Histogram tổng hợp cả giờ không thể chứng minh nhóm request chậm bắt đầu sau deploy lúc 14:05?

**Câu 3.** Trong classic Prometheus histogram, bucket **le="1"** có bao gồm các quan sát nằm trong **le="0.3"** không?

**Câu 4.** Một Histogram panel nhận 120 điểm p95 (mỗi điểm từ một phút). Nó có mô tả phân bố latency của tất cả request trong 2 giờ không?

**Câu 5.** Khi so hai Histogram, vì sao cần kiểm tra **sample count, bucket width, time range và normalization**?

**Câu 6.** Muốn thấy các request trên 1 s gia tăng vào khoảng thời gian nào, nên chọn Histogram, Time series hay Heatmap?

**Câu 7.** Một trace chậm được tìm thấy trong Tempo. Có thể khẳng định bao nhiêu phần trăm request của toàn service cũng chậm như vậy không?

**Câu 8.** Vì sao một trạng thái **Down** trong State timeline không đồng nghĩa một bin latency cao trong Histogram?

### Đáp án gợi ý

1. **Không.** Mean không mô tả đầy đủ độ phân tán, nhóm giá trị hoặc đuôi chậm.
2. Vì histogram gộp toàn thời gian và bỏ thứ tự các sự kiện; cần giữ time bins.
3. **Có.** Classic histogram buckets tích lũy theo ngưỡng **le**.
4. **Không.** Đây là phân bố của **120 giá trị p95**, không phải từng request.
5. Vì những yếu tố đó quyết định số quan sát, thang đo và tính so sánh của độ cao các bins.
6. **Heatmap** nếu có dữ liệu bucket theo thời gian; Time series của tỷ lệ/số lượng request chậm cũng hữu ích. Histogram đơn lẻ không giữ trục thời gian.
7. **Không.** Traces có thể bị sampling; một trace riêng không đại diện toàn traffic.
8. State timeline biểu diễn **trạng thái rời rạc theo thời gian**; histogram biểu diễn **tần suất của khoảng giá trị số**.

## 21. Checklist trước khi bàn giao panel

- [ ] Tôi đã xác định câu hỏi chính là **“khi nào?”** hay **“phân bố thế nào?”**.
- [ ] Tôi phân biệt **giá trị quan sát gốc** với **mean/p95 theo thời gian**.
- [ ] Tôi dùng Time series cho xu hướng, Histogram cho phân bố, Heatmap cho phân bố theo thời gian khi dữ liệu hỗ trợ.
- [ ] Tôi ghi rõ **trục X/Y**, **đơn vị** và **đơn vị quan sát**.
- [ ] Tôi hiểu **bins** và ranh giới bucket, đặc biệt khi bins không cùng độ rộng.
- [ ] Tôi không cộng các bucket tích lũy **le** như counts độc lập.
- [ ] Tôi dùng đúng query **rate/increase** trên counter và kiểm tra histogram type.
- [ ] Tôi không coi dãy **p95** là raw latency distribution.
- [ ] Tôi kiểm tra **time range, query step, sample count, traffic và sampling**.
- [ ] Tôi giữ đúng nhãn **env, service, region/route** khi cần phân nhóm.
- [ ] Tôi không so count ở hai time ranges/traffic khác nhau mà không chuẩn hóa và giải thích.
- [ ] Tôi kiểm tra **Inspect Data / Query inspector** để hiểu input visualization.
- [ ] Tôi phân biệt Logs/Tempo samples với toàn bộ tập request.
- [ ] Tôi liên kết tới Explore, logs/traces để tìm cơ chế sự cố, không suy nhân quả chỉ từ hình dạng chart.
- [ ] Tôi không nhầm **State timeline** với Histogram khi muốn trực quan hóa trạng thái.
- [ ] Tôi đã **Apply**, **Save dashboard** và mở lại để kiểm tra các panel cùng tên, unit và query.

## 22. Ghi nhớ

**Time series** cho biết **giá trị tổng hợp hoặc đo được biến động theo thời gian**. **Histogram** cho biết **các giá trị thuộc những khoảng nào, với tần suất bao nhiêu**. **Heatmap phân bố theo thời gian** cho biết **các nhóm giá trị xuất hiện và thay đổi ở từng giai đoạn**. Không hình nào thay thế hoàn toàn hai hình còn lại.

Khi thiết kế Grafana, điều quan trọng nhất không phải tên visualization mà là **loại dữ liệu đầu vào**: từng request latency, các counts theo buckets, hay những mean/p95 đã tổng hợp. Hãy chọn đúng câu hỏi, đúng đơn vị quan sát và đúng phép tính trên Prometheus/Loki/SQL; dùng Tempo để điều tra trace cụ thể với nhận thức về sampling. Nhờ vậy dashboard vừa phát hiện đúng **thời điểm bất thường**, vừa thể hiện trung thực **hình dạng phân bố và mức ảnh hưởng**, thay vì che mất tail latency dưới một con số trung bình.
