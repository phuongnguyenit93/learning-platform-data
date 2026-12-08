# Rút gọn chuỗi thành giá trị theo mục đích của panel trong Grafana

## 1. Mục tiêu: một chuỗi thời gian, nhiều câu trả lời khác nhau

Một time series cho biết một chỉ số **biến động theo thời gian**. Nhưng dashboard thường cần một con số ngắn gọn để trả lời những câu hỏi khác nhau:

- **“Bây giờ queue dài bao nhiêu?”** → giá trị hợp lệ gần nhất, kèm kiểm tra độ tươi.
- **“Queue từng đầy đến mức nào trong 30 phút?”** → giá trị lớn nhất trong phạm vi.
- **“Tải trung bình quan sát được là bao nhiêu?”** → trung bình với quy tắc lấy mẫu đã biết.
- **“Có bao nhiêu request lỗi trong 20 phút?”** → số lỗi được đếm trong đúng cửa sổ, **không** phải cộng các điểm của một counter tích lũy.
- **“Tỷ lệ lỗi của toàn khoảng là bao nhiêu?”** → tổng lỗi chia tổng requests, **không** mặc nhiên là trung bình các tỷ lệ tại mỗi thời điểm.

Trong Grafana, hành động đưa **nhiều mẫu/giá trị của một chuỗi về một hoặc một số giá trị đại diện** thường được gọi là **reduction**. Bước này có thể được thực hiện ở **query/backend**, ở **transformation Reduce**, hoặc do **Value options/Calculation** của một visualization như Stat hay Gauge chọn.

Bài học thuộc chương **Ghép và tính toán** trong mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`: thiết kế dashboard để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Kết quả học tập

Sau bài học, người học có thể:

1. Lựa chọn **Last, Last not null, First, Min, Max, Mean, Sum, Count** theo câu hỏi vận hành, không chỉ theo tên có sẵn trong UI.
2. Phân biệt **rút gọn theo trục thời gian**, **tổng hợp nhiều series/nhãn** và **gộp số liệu trong một cửa sổ**.
3. Xác định reduction nằm ở **PromQL/LogQL/SQL**, **Grafana Reduce transformation** hay **calculation của Stat/Gauge**.
4. Tránh phép tổng sai với **counter**, tỷ lệ lỗi, percentiles, histogram, dữ liệu mẫu không đều và số đo khác đơn vị.
5. Giữ đúng **labels, service, time range, đơn vị, độ tươi và No data** khi đưa kết quả sang Table, Stat, Gauge, Bar gauge hoặc ghép với nguồn khác.
6. Dùng Explore, Query inspector, Inspect data và các tình huống biên để xác minh con số người xem nhìn thấy.

> **Quy tắc nhớ:** Reduction không phải “làm cho nhiều điểm gọn lại” một cách trung tính. **Phép tính được chọn chính là định nghĩa của con số cuối cùng**. Cùng một time series, Last và Max có thể dẫn tới hai quyết định vận hành hoàn toàn khác.

## 2. Reduction là gì và khác các thao tác gần giống thế nào?

Xét chuỗi một service có các điểm `(t₁, v₁), (t₂, v₂), …, (tₙ, vₙ)`. Một phép reduction nhận các giá trị trong tập được xét và trả **giá trị đại diện**, ví dụ:

\[
\operatorname{Last}(v_1,\ldots,v_n)=v_n,\qquad
\operatorname{Max}(v_1,\ldots,v_n)=\max_i(v_i)
\]

\[
\operatorname{Mean}(v_1,\ldots,v_n)=\frac{\sum_i v_i}{n}
\]

Những công thức trên chỉ là **ý nghĩa toán học trong trường hợp dữ liệu hữu hạn, đầy đủ và được sắp đúng theo thời gian**. Khi có null, NaN, không đồng đều về thời điểm, mẫu đến muộn hoặc nhiều frames, cách áp dụng cần được kiểm chứng trong Grafana và đúng nguồn dữ liệu.

### 2.1. Ba phép “gom” không nên đánh đồng

| Loại thao tác | Đầu vào | Kết quả điển hình | Câu hỏi |
|---|---|---|---|
| **Reduction theo thời gian** | Nhiều điểm của **một series** | Một Last/Max/Mean cho series | “Đỉnh queue của checkout trong 20 phút?” |
| **Aggregate theo nhãn** | Nhiều series `pod` của cùng `service` | Tổng CPU cores của service tại từng thời điểm | “Tất cả pod của checkout đang dùng bao nhiêu cores?” |
| **Tổng hợp sự kiện theo cửa sổ** | Counter/log events trong một khoảng | Số request/log events trong 20 phút | “Tổng số lỗi đã xảy ra?” |

Ví dụ `sum by (service)(rate(counter[5m]))` trong PromQL **gộp các series theo service tại từng thời điểm** và tạo một time series mới. Nó không tự biến cả đường 1 giờ thành **một số**. Ngược lại, Reduce Last trên series ấy chọn một điểm đại diện cho thời gian, nhưng không tự cộng các pod nếu query chưa nhóm đúng.

### 2.2. Reduction khác field formatting

Nếu ratio raw là `0.025`:

- Đặt Unit **Percent (0.0–1.0)** để hiện **2,5%** là **định dạng**; raw không tự đổi.
- Dùng **Reduce Max** thay cho Last làm kết quả đổi từ `0.025` thành một đỉnh khác là **phép tính/chọn giá trị**.
- Dùng **Calculate × 100** tạo raw mới `2.5` là **phép tính**, cần Unit Percent (0–100).
- Dùng **Thresholds** tô đỏ chỉ thay cách hiển thị ngưỡng, không tự gửi Grafana Alerting.

## 3. Sơ đồ: reduction có thể diễn ra ở nhiều lớp

```mermaid
flowchart LR
    A[Telemetry nguồn<br/>counter / gauge / log / trace]
    B[Query backend<br/>rate, increase,<br/>aggregate theo nhãn]
    C[Data frame<br/>Time, labels, values]
    D{Cần một giá trị<br/>cho mỗi series?}
    E[Reduce transformation<br/>Series to rows / Reduce fields]
    F[Value options của panel<br/>Last, Max, Mean...]
    G[Field config<br/>unit / decimals / color]
    H[Stat / Gauge / Table]
    I[Time series<br/>giữ đường lịch sử]
    A --> B --> C --> D
    D -->|Có: cần frame đã giảm| E --> G --> H
    D -->|Có: panel tự chọn phép tính| F --> G
    D -->|Không| I
```

Trong một panel cụ thể có thể có **nhiều cấp rút gọn nối tiếp**: query đã aggregate, transformation lại Reduce, rồi visualization tiếp tục chọn Calculation. Không nên đặt một phép tính ở ba nơi một cách vô thức. Mỗi cấp phải có lý do và được kiểm tra với dữ liệu thực.

**Lưu ý về phiên bản:** tên tùy chọn và các mode của Reduce transformation/Value options có thể khác theo phiên bản Grafana và loại visualization. Nguyên tắc cần giữ là **xác định input, phép reduction, output và chỗ thực thi**, rồi kiểm tra frame thực tế thay vì đoán từ giao diện.

## 4. Bảng quyết định: dùng phép nào cho câu hỏi nào?

| Câu hỏi của người trực | Phép gợi ý | Vì sao | Điều cần kiểm tra |
|---|---|---|---|
| Queue hiện tại bao nhiêu? | **Last**, hoặc Last not null có kiểm tra freshness | Cần mẫu gần cuối có nghĩa | Mẫu cuối có mới? Null cuối có bị bỏ qua? |
| Pod từng dùng bao nhiêu CPU cores nhiều nhất? | **Max** trên series cores đúng cửa sổ | Cần đỉnh đã quan sát | Rate window, độ mịn và scrape gaps |
| Mức sử dụng trung bình đã quan sát là bao nhiêu? | **Mean** khi lấy mẫu phù hợp | Tóm tắt các mẫu | Khoảng cách giữa mẫu và trọng số thời gian |
| Mức tối thiểu của remaining capacity? | **Min** | Giá trị nhỏ nhất có thể nguy hiểm | Không có số âm bất hợp lý, missing |
| Bao nhiêu điểm vượt ngưỡng? | **Count theo điều kiện** ở query/transform phù hợp | Đếm số mẫu thỏa | **Số điểm** không phải số lần sự cố độc lập |
| Bao nhiêu HTTP requests trong 20 phút? | **increase(counter[20m])** hoặc đếm event có kiểm soát | Counter là số tích lũy | Reset, scrape gap, phạm vi |
| Bao nhiêu log lines timeout trong 20 phút? | **count_over_time(log stream[20m])** rồi sum đúng labels | Đếm dòng log | Log line ≠ HTTP request; sampling/drop |
| Tỷ lệ 5xx của toàn 20 phút? | **Tổng 5xx / tổng requests** | Tính đúng mẫu số | Không Mean các ratio từng bucket vô điều kiện |
| p95 latency toàn service? | Histogram/quantile query phù hợp | Cần phân phối, không phải một số trung bình | Bucket, sampling, population |
| Bao nhiêu đối tượng đang ở trạng thái down? | **Đếm theo predicate** tại một snapshot | Cần số target, không phải tổng giá trị 0/1 tùy nghĩa | Missing target khác `up=0` |

Khi câu hỏi là **“khi nào spike xuất hiện?”**, reduction sẽ làm mất trục thời gian. Hãy giữ **Time series** bên cạnh Stat/Gauge hoặc cung cấp data link sang Explore. Một số duy nhất không thể thay đường lịch sử khi điều tra nguyên nhân.

## 5. Ví dụ xuyên suốt: bốn bucket 5 phút của checkout

Giả sử hệ thống có **bốn bucket rời nhau**, mỗi bucket dài 5 phút, tổng cộng 20 phút. Mỗi request được đếm **đúng một lần tại cùng điểm đo**, và toàn bộ thuộc `service=checkout, environment=prod`.

| Bucket bắt đầu | HTTP 5xx | Tất cả HTTP requests | Tỷ lệ 5xx của bucket |
|---|---:|---:|---:|
| 10:00 | 1 | 100 | 1% |
| 10:05 | 7 | 100 | 7% |
| 10:10 | 2 | 200 | 1% |
| 10:15 | 0 | 100 | 0% |

Đây là **dữ liệu giả định để học**, không phải số liệu production. “Bucket 10:00” đại diện khoảng `[10:00,10:05)`; các bucket **không chồng nhau**. Nếu dữ liệu thực trả `rate[5m]` tại nhiều timestamp sát nhau, các cửa sổ có thể chồng lặp; lúc đó không được cộng tùy tiện như bảng minh họa này.

### 5.1. Last: trạng thái ở bucket gần nhất

Last của chuỗi tỷ lệ bucket = **0%** tại 10:15. Câu diễn giải hợp lệ: **“Bucket 5 phút cuối trong tập dữ liệu đã chọn có 0 lỗi trên 100 requests.”**

Không được kết luận: **“Checkout không hề có lỗi trong 20 phút”**. Những bucket trước có tổng 10 lỗi, bao gồm spike 7% lúc 10:05. Và cũng không được gọi số này là **hiện tại** nếu mẫu 10:15 đã cũ so với giờ người xem đang mở dashboard.

### 5.2. Max: phát hiện đỉnh trong khoảng

Max của chuỗi tỷ lệ bucket = **7%**. Câu diễn giải hợp lệ: **“Trong bốn bucket 5 phút, tỷ lệ lỗi cao nhất đã quan sát là 7%.”**

Đặt tên panel **“Peak 5xx ratio (5m buckets, last 20m)”**, không ghi “Current 5xx ratio” vì người trực có thể tưởng sự cố vẫn kéo dài.

### 5.3. Mean: trung bình của **bốn giá trị bucket**

\[
\operatorname{Mean}(1\%,7\%,1\%,0\%)=\frac{1+7+1+0}{4}\%=2.25\%
\]

Mean trả **2,25%**, vì mọi bucket được cân bằng trọng số **như nhau** trong phép trung bình đơn giản. Dù các bucket có cùng thời lượng 5 phút, chúng **không có cùng số requests**. Mean của ratio bucket **không** đại diện cho tỷ lệ lỗi trên toàn bộ requests nếu tải mỗi bucket khác nhau.

### 5.4. Tỷ lệ lỗi trên **toàn bộ 20 phút**

\[
\text{HTTP 5xx ratio}_{20m}
=\frac{\sum \text{5xx}}{\sum \text{requests}}
=\frac{1+7+2+0}{100+100+200+100}
=\frac{10}{500}
=2\%
\]

Kết quả là **2%**, không phải **Mean 2,25%**. Đây là **tỷ lệ có trọng số theo tổng request**.

### 5.5. Sum của tỷ lệ bucket thường sai ý nghĩa

`1% + 7% + 1% + 0% = 9%` là phép cộng các tỷ lệ độc lập; **9% không phải tỷ lệ lỗi của 20 phút**. Sum chỉ có nghĩa với đại lượng **cộng được theo cách đo**. Ví dụ tổng 5xx **10 requests** và tổng requests **500 requests** là hợp lệ vì các bucket rời nhau.

### 5.6. Bảng kết quả để nhớ

| Cách rút gọn/aggregate | Kết quả | Diễn giải đúng |
|---|---:|---|
| Last(5xx ratio) | **0%** | Tỷ lệ trong bucket cuối |
| Max(5xx ratio) | **7%** | Đỉnh tỷ lệ của một bucket |
| Mean(5xx ratio) | **2,25%** | Trung bình số học của bốn tỷ lệ |
| Sum(5xx ratio) | **9%** | Một tổng thường **không có nghĩa SLI** |
| Sum(5xx count) | **10** | Tổng request lỗi trong 4 bucket rời nhau |
| Sum(request count) | **500** | Tổng request trong 4 bucket rời nhau |
| Sum(5xx count)/Sum(request count) | **2%** | Tỷ lệ lỗi của toàn 20 phút |

**Bài học quan trọng:** Đôi khi **không nên Reduce trực tiếp chuỗi đã chia**. Hãy giữ tử số/mẫu số, cộng đúng cửa sổ rồi chia, thay vì chọn một phép Reduce theo tỷ lệ đã tính từng bước.

## 6. Ví dụ thứ hai: Queue depth và câu hỏi “hiện tại” hay “đỉnh”

Giả sử queue depth (đơn vị **items**) tại bốn thời điểm lần lượt là:

| Time | Queue depth |
|---|---:|
| 10:00 | 12 |
| 10:05 | 8 |
| 10:10 | 31 |
| 10:15 | 4 |

Khi ấy:

- **Last = 4 items:** queue ở lần quan sát cuối là 4.
- **Max = 31 items:** đỉnh backlog quan sát là 31.
- **Min = 4 items:** nhỏ nhất trong bốn mẫu là 4.
- **Mean = (12+8+31+4)/4 = 13,75 items:** trung bình số học của bốn mẫu.
- **Sum = 55 items:** **thường không phải tổng số công việc đã xử lý**; đây chỉ là tổng các **snapshot cùng một queue ở nhiều thời điểm**.

Nếu dùng Gauge “Queue now”, `Last` có ý nghĩa hơn `Max` **khi mẫu mới**. Nếu dùng Stat “Queue peak – last 20m”, `Max` phù hợp. Không nên thay Max bằng Last chỉ vì muốn màu xanh sau sự cố; hai phép trả lời hai câu hỏi khác nhau.

### 6.1. Giá trị cuối không có nghĩa “mới”

Giả sử collector dừng lúc 10:15, nhưng dashboard được xem lúc 11:00:

- `Last not null` có thể vẫn cho **4 items** trong time range đủ rộng.
- Text “Queue hiện tại = 4” là gây hiểu nhầm.
- Nên có phép kiểm tra tuổi mẫu (observed_at, ingestion/collection health) hoặc tách trạng thái **stale/No data**.

**Dữ liệu thiếu không phải số 0.** Mất điểm 10:15 không đồng nghĩa queue đã trống; khoảng thiếu cần được thể hiện và điều tra.

## 7. Reduce transformation trong Grafana hoạt động ở đâu?

Grafana nhận kết quả truy vấn thành các **data frames**, thường có **Time field**, numeric fields và metadata/labels. Trong Panel editor, người học có thể thêm **Reduce transformation** để rút bớt các giá trị.

### 7.1. Mô hình đầu vào/đầu ra

Ví dụ query A trả hai series:

```text
Series: queue_depth{service="checkout"}
Time       Value
10:00      12
10:05       8
10:10      31
10:15       4

Series: queue_depth{service="catalog"}
Time       Value
10:00       2
10:05       7
10:10       3
10:15       1
```

Với Reduce **Max**, ta muốn một giá trị đại diện cho từng service:

| service | Max(queue_depth) |
|---|---:|
| checkout | **31** |
| catalog | **7** |

Nhưng phải quan sát **hình dạng frame đầu ra thực tế**: các mode Reduce có thể đưa kết quả thành **một hàng trên mỗi series/field**, hoặc giữ cấu trúc field theo quy tắc tương ứng. Nếu dữ liệu có nhiều frames và nhãn, chọn mode phù hợp để không đánh mất `service`.

### 7.2. Series to rows và Reduce fields

Trong nhiều phiên bản Grafana, **Reduce transformation** cung cấp những chế độ như:

- **Series to rows:** biểu diễn mỗi series/field đã rút gọn thành một hàng, thường thuận tiện để lập bảng so sánh nhiều series theo phép tính.
- **Reduce fields:** rút giá trị của những numeric fields, với hình dạng frame khác; có thể hữu ích khi muốn giữ các field đại diện trong cấu trúc đầu ra.

Tên tùy chọn, quy tắc giữ labels và các phép tính có thể thay đổi theo phiên bản hoặc kiểu frame. **Đừng giả định mọi query sẽ tự tạo một cột `service`**; đôi khi service đang nằm trong **series label metadata**. Khi cần Table/Join theo service, phải xác minh output và dùng biến đổi labels-to-fields/organize/prepare tương thích nếu cần.

### 7.3. Quy trình thao tác trong Panel editor

1. **Chạy query gốc** và xem Time series hoặc Table trước khi áp Reduce.
2. Vào **Transformations**, thêm **Reduce**.
3. Chọn **mode** phù hợp với mục tiêu: một hàng/series để so service hay field summary cho một panel.
4. Chọn phép tính có nghĩa, chẳng hạn **Last**, **Max** hoặc **Mean**.
5. Dùng **Table/Inspect data** kiểm tra giá trị, nhãn, field types và số hàng sau Reduce.
6. Nếu cần Join với bảng khác, xác minh có khóa `service` hoặc `pod` **thực sự tồn tại** sau bước này.
7. Chọn visualization phù hợp; đặt Unit/Decimals sau khi chắc chắn raw đã đúng.
8. Đổi time range và variable để kiểm tra ngữ nghĩa “last”/“maximum” có còn đúng không.

### 7.4. Những gì bị mất khi Reduce

Reduction từ nhiều timestamps còn một giá trị thường **làm mất thông tin thời gian chi tiết**. Người xem không tự biết:

- Đỉnh xảy ra lúc nào;
- Spike kéo dài bao lâu;
- Có missing samples ở giữa không;
- Kết quả đại diện cho timestamp hoặc bucket nào.

Với mục tiêu sự cố, nên **giữ Time series liên quan ở cùng dashboard** hoặc thêm data link đến Explore với đúng service/time range. **Không coi Max = 31 là bằng chứng queue vẫn đang có 31 items.**

## 8. Reduce của visualization khác Reduce transformation

Một **Stat**, **Gauge** hoặc **Bar gauge** thường có phần **Value options/Calculation** (tên và vị trí tùy phiên bản) để chọn cách lấy một giá trị đại diện từ series, chẳng hạn Last hoặc Max.

| Cơ chế | Nó xử lý ở đâu? | Ảnh hưởng chính | Khi nào phù hợp? |
|---|---|---|---|
| **Reduce transformation** | Trong pipeline biến đổi **data frame của panel** | Frame sau transformation thay đổi; bước sau có thể dùng kết quả | Cần Table sau Reduce, Join, Sort, tạo field mới |
| **Calculation của Stat/Gauge** | Lúc visualization chọn **giá trị để render** | Một series được trình bày bằng số đại diện; không nhất thiết tạo frame mới ở cùng vị trí pipeline | Panel cần hiển thị một con số, không cần downstream transforms |
| **Backend query aggregate** | Prometheus, Loki, SQL hoặc engine tương thích | Query result đã được tính trước khi Grafana nhận | Cần ngữ nghĩa backend/cửa sổ chính xác, tối ưu query hoặc tái sử dụng |

Ví dụ Stat `queue_depth` có thể chọn **Max** ở Value options mà không cần thêm một Reduce transformation riêng. Nếu sau đó thêm Reduce **Last** trước visualization, rồi Stat tiếp tục hiển thị Max, kết quả Stat sẽ dựa trên **frame chỉ còn Last**, không còn Max của toàn đường gốc.

**Hậu quả:** Hai panel cùng tiêu đề “Peak queue” nhưng một panel chọn Max từ raw series, panel kia đã Reduce Last trước đó, có thể hiện hai số khác nhau. Đọc toàn bộ **query → transformations → visualization calculation** trước khi so sánh.

## 9. Last, Last not null và dữ liệu không liên tục

### 9.1. Null ở cuối series

Giả sử:

| Time | queue_depth |
|---|---:|
| 10:00 | 12 |
| 10:05 | 8 |
| 10:10 | 31 |
| 10:15 | null |

Hai ý định khác nhau:

- **Last (giữ null nếu mẫu cuối là null)**: người trực nhìn thấy điểm cuối **không có giá trị hợp lệ**.
- **Last not null**: lấy **31** từ 10:10, nhưng đó là **giá trị cuối biết được**, không phải bằng chứng queue ở 10:15 vẫn bằng 31.

Tên và cách xử lý null chính xác của các phép tính trong Grafana phụ thuộc phiên bản và data frame; hãy xem lựa chọn `Last`, `Last not null`/`Last*` đang có và kiểm tra bằng dữ liệu mẫu chứa null. Không dùng một tên UI mà suy ra luôn cách engine xử lý.

### 9.2. Khoảng trống do mất thu thập

Prometheus có thể có **scrape gap**, Loki có thể có ingest delay và Tempo có thể bị sampling. Một Reduce Mean trên các điểm còn lại **bỏ qua giai đoạn không có số liệu** hoặc xử lý theo chính sách riêng, khiến giá trị đại diện thay đổi mà không có thay đổi thực về hệ thống.

Muốn dashboard “hiện tại” đáng tin:

1. Xác minh khoảng thời gian query và tuổi mẫu cuối.
2. Giữ trạng thái **No data** và **stale** riêng với `0`.
3. Kiểm tra sức khỏe scrape/ingest theo nguồn thích hợp.
4. Không dùng `Last not null` để biến sự cố mất telemetry thành màu xanh.

### 9.3. Null, NaN, Inf, zero và empty

| Trạng thái | Cách hiểu | Điều nên làm |
|---|---|---|
| **0 thật** | Query đo được số không trong tập hợp hợp lệ | Hiển thị 0 đúng unit |
| **null** | Một hàng/điểm không có giá trị hợp lệ | Kiểm tra nguyên nhân, không tự điền 0 |
| **No data** | Không có series/rows phù hợp | Kiểm tra selector, time range, nguồn, quyền |
| **NaN/Inf** | Phép tính không xác định, ví dụ chia cho 0 | Xử lý công thức và trạng thái không xác định |
| **Stale** | Có giá trị cũ nhưng không còn đại diện hiện tại | Hiển thị freshness hoặc loại theo tuổi mẫu |
| **Số nhỏ bị làm tròn 0** | Formatter thiếu decimals | Kiểm tra raw và precision |

Reduce không tự khắc phục những vấn đề này. Đặc biệt, Sum của một field với null **không có nghĩa** null chắc chắn bằng 0 theo nghiệp vụ.

## 10. Mean của mẫu có thực sự là trung bình theo thời gian?

Giả sử một gauge CPU cores có ba mẫu:

| Time | cpu_cores |
|---|---:|
| 10:00 | 1.0 |
| 10:01 | 2.0 |
| 10:10 | 3.0 |

Mean của **ba mẫu** là:

\[
\frac{1+2+3}{3}=2.0\ \text{cores}
\]

Nhưng điểm 10:01 đến 10:10 cách nhau **9 phút**, khác khoảng 10:00 đến 10:01. Nếu ứng dụng muốn trung bình **theo thời gian thực** thì phải có quy ước về giá trị giữa các mẫu: giữ giá trị trước (step), nội suy tuyến tính hay cách khác, và dữ liệu thiếu có được coi là không đo được hay không.

**Không mặc định Mean(samples) là time-weighted mean.** Với dữ liệu đều thời gian và không bị mất mẫu, trung bình số học có thể là một đại diện phù hợp. Với scrape gaps lớn, nó có thể không đại diện cho mức sử dụng trung bình trong khoảng.

Trong Prometheus, `avg_over_time(gauge[20m])` thường lấy **trung bình các mẫu có mặt trong range**, không tự trọng số theo khoảng cách thời gian giữa chúng. Nếu cần integral/time-weighted metric, phải xác định công thức phù hợp ở nguồn/pipeline và đặc tính lấy mẫu; không chỉ đổi Unit hoặc Mean ở Grafana.

### 10.1. “Số lần” và “thời lượng” khác nhau

Nếu 3 trong 10 mẫu có CPU trên một ngưỡng, ta có thể nói **3/10 mẫu vượt ngưỡng**. Không thể trực tiếp nói **30% thời gian vượt ngưỡng** nếu các mẫu không đều hoặc có khoảng mất telemetry. Tương tự, **Count** điểm dữ liệu thường đếm **số mẫu**, không đếm số incident độc lập.

## 11. Counter: không Reduce Sum trực tiếp raw counter

Một Prometheus counter như `http_requests_total` chứa **giá trị tích lũy từ khi tiến trình bắt đầu/đặt lại**, chứ không chứa số request trong từng bucket rời nhau.

Giả sử raw counter tại ba thời điểm là:

| Time | counter |
|---|---:|
| 10:00 | 1.000 |
| 10:05 | 1.050 |
| 10:10 | 1.120 |

`Sum(1000,1050,1120)=3170` **không phải 3.170 requests trong 10 phút**. Counter đã chứa các request trước đó ở mỗi mẫu. Với counter có thể reset, phép chênh thô `1120-1000` cũng có hạn chế.

Để tính tốc độ/tổng tăng trong cửa sổ, Prometheus cung cấp `rate()` và `increase()` xử lý đặc tính counter, bao gồm các trường hợp reset và ngoại suy theo cách engine thực thi. Chọn phù hợp:

- **requests/s:** `rate(http_requests_total[5m])`.
- **Ước lượng số requests tăng trong 20 phút:** `increase(http_requests_total[20m])`.
- **Tổng mọi pod:** thường cộng các giá trị **increase/rate của từng series trước**, rồi aggregate theo service với nhãn phù hợp.

Một field Unit “requests/s” gắn trên counter thô **không** tự tính rate. Reduce Sum trên các mẫu raw counter cũng không biến nó thành total requests.

## 12. Prometheus: tính ở backend khi cần cửa sổ và reset đúng

### 12.1. Trạng thái gần nhất của gauge

Giả sử `queue_depth` là gauge có nhãn `service` và `environment`:

```promql
queue_depth{service="checkout", environment="prod"}
```

Đây là **instant vector query** khi đánh giá tại một thời điểm; giá trị được Prometheus chọn theo hành vi lookback/staleness của engine. Nó không nhất thiết là “mẫu đo đúng ngay giây đó”. Nếu cần lấy mẫu gần nhất trong một cửa sổ có chủ đích:

```promql
last_over_time(
  queue_depth{service="checkout", environment="prod"}[10m]
)
```

`last_over_time` trả **mẫu cuối trong cửa sổ truy vấn** khi có mẫu; nó có thể lấy giá trị cũ trong 10 phút dù nguồn vừa ngừng gửi. Cần kiểm tra tuổi mẫu riêng nếu dùng chữ “hiện tại”.

### 12.2. Đỉnh và trung bình quan sát trong cửa sổ

```promql
max_over_time(
  queue_depth{service="checkout", environment="prod"}[20m]
)
```

```promql
avg_over_time(
  queue_depth{service="checkout", environment="prod"}[20m]
)
```

- `max_over_time`: giá trị lớn nhất của các **mẫu gauge** trong cửa sổ.
- `avg_over_time`: trung bình các **mẫu có mặt** trong cửa sổ, không tự là trung bình có trọng số thời gian.
- Cả hai có thể được dùng trong **Instant query** để ra snapshot tổng hợp 20 phút.

Đừng thay `max_over_time(queue_depth[20m])` bằng `max(queue_depth)` rồi gọi là “đỉnh 20 phút”: `max()` không có range ở ví dụ này, chỉ aggregate các series tại thời điểm đánh giá.

### 12.3. Tính tổng số 5xx trong khoảng

Giả sử `http_requests_total` là counter có các nhãn `service`, `status` và `environment` (phải kiểm tra tên thật trong Explore).

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[20m]
  )
)
```

Giá trị là **ước lượng số request lỗi tăng trong 20 phút** theo service. Prometheus có thể trả số không nguyên do cách nội suy/extrapolation; đó không có nghĩa event đếm được “một phần request”. **Không Reduce Sum của các giá trị counter thô** để thay `increase`.

### 12.4. Tính tỷ lệ lỗi **của toàn cửa sổ**

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[20m]
  )
)
/
sum by (service) (
  increase(
    http_requests_total{
      environment="prod"
    }[20m]
  )
)
```

Kết quả là **tỷ số 0–1** khi tử/mẫu cùng population, mẫu số tồn tại và khác 0. Chọn Unit **Percent (0.0–1.0)** trong Grafana. Với các buckets của mục 5, tổng tỷ lệ là 2% trên dữ liệu giả định. **Không thay bằng `avg_over_time` của bốn tỷ lệ** nếu muốn tỷ lệ của toàn bộ requests.

Nếu backend metric không có `status` mà dùng `code` hoặc `status_class`, phải sửa filter. Kiểm tra cardinality, duplicate instrumentation, scrape gaps và kết quả khi mẫu số bằng 0.

### 12.5. p95 không phải Mean của các p95

Với **classic histogram** phù hợp:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod"
      }[5m]
    )
  )
)
```

Phép tính sử dụng các **bucket của phân phối latency**; đầu ra thường là **seconds**. Một panel p95 dịch vụ không nên lấy **Mean của p95 mỗi pod** hoặc **Max của vài trace được tìm thấy** rồi gọi là p95 toàn bộ requests.

Nếu muốn p95 của **toàn 20 phút** thay vì p95 tại một thời điểm tính từ cửa sổ rate 5 phút, cần thiết kế query/phân phối theo đúng cửa sổ và loại histogram. Thay Calculation của Stat từ Last sang Max trên đường p95 5 phút chỉ trả **đỉnh các p95 5 phút**, không tự thành p95 của toàn 20 phút.

## 13. Nhãn, nhiều series và phép gộp trước/sau Reduce

### 13.1. Ví dụ ba pod và một service

Giả sử queue depth tại thời điểm cuối:

| pod | service | Last queue_depth |
|---|---|---:|
| checkout-a | checkout | 4 |
| checkout-b | checkout | 7 |
| checkout-c | checkout | 2 |

**Sum tại một thời điểm** có thể cho tổng queue 13 nếu **ba queue là độc lập, không trùng việc**. Nhưng nếu cả ba pod chỉ **báo lại cùng một queue chung**, Sum=13 là sai; cần định nghĩa metric và điểm instrumentation.

**Reduce Last từng pod rồi Sum** có thể là cách tính snapshot **chỉ khi các mẫu cuối đủ mới và cùng ngữ cảnh thời gian**. Nếu pod-a có mẫu từ 10:15, pod-b từ 09:30 và pod-c từ 10:14, cộng ba Last not null có thể tạo một “trạng thái tổng” chưa từng tồn tại cùng lúc.

Khi cần snapshot hệ thống, nên ưu tiên phép aggregate theo series ở backend với **evaluation time và staleness semantics rõ**. Khi muốn tổng/max trong **toàn cửa sổ**, xác định rõ thứ tự: aggregate pod rồi Reduce time hay Reduce từng pod rồi aggregate. Hai cách có thể khác kết quả.

### 13.2. Đổi thứ tự `sum` và `max` có thể đổi nghĩa

Ví dụ hai pod có giá trị theo hai thời điểm:

| Time | Pod A | Pod B | Tổng tại thời điểm |
|---|---:|---:|---:|
| 10:00 | 10 | 1 | **11** |
| 10:05 | 1 | 10 | **11** |

- **Max theo thời gian của tổng pod** = `max(11,11) = 11`.
- **Tổng các Max theo thời gian của từng pod** = `max(10,1) + max(1,10) = 20`.

`20` **không phải đỉnh tổng usage đã xảy ra cùng lúc**; hai pod đạt đỉnh ở hai thời điểm khác nhau. Vì vậy, muốn **peak total CPU cores của service**, hãy tổng các pod **theo từng thời điểm** rồi mới tìm Max trên thời gian, với điều kiện series time alignment và dữ liệu hợp lệ.

```mermaid
flowchart TD
    A[Time series theo pod]
    B{Câu hỏi?}
    C[Peak của tổng service]
    D[Tổng các peak từng pod]
    E[Aggregate pod theo timestamp<br/>SUM theo service]
    F[Reduce thời gian<br/>MAX của tổng]
    G[Reduce mỗi pod<br/>MAX riêng]
    H[SUM các Max pod]
    A --> B
    B -->|Đỉnh tổng thực tế| C --> E --> F
    B -->|Tổng các peak riêng| D --> G --> H
```

Hai nhánh là **hai đại lượng khác nhau**. Không chọn nhánh theo việc dashboard có transformation dễ kéo thả hơn; chọn theo câu hỏi của người trực.

## 14. Loki: từ log events sang giá trị đại diện

Loki lưu **log streams**, thường dùng Logs visualization/Explore để đọc từng dòng. Nếu muốn một **số lượng** hoặc **tốc độ log** cho Stat, cần query metric phù hợp thay vì áp Mean/Last lên văn bản.

### 14.1. Tổng log lines timeout trong 20 phút

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [20m]
  )
)
```

Đây là **số dòng log chứa “timeout”** được lưu trong cửa sổ 20 phút và theo selector. Nếu truy vấn được đánh giá ở chế độ Instant để lấy một số, Stat có thể hiện giá trị kết quả mà không cần Reduce thêm đường Range.

### 14.2. Tốc độ log lines/s

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Giá trị là **log lines/second**. Nếu query này chạy ở dạng Range, nó tạo chuỗi tốc độ theo các thời điểm; chọn **Last** cho tốc độ gần cuối, **Max** cho đỉnh tốc độ đã quan sát. Nhưng **Sum của các rate samples** không phải tổng số log events trong khoảng.

**Giới hạn ngữ nghĩa:** một request HTTP có thể tạo nhiều dòng log, không có log hoặc bị sampling/drop. Vì vậy số dòng timeout từ Loki **không tự** bằng số request HTTP 5xx từ Prometheus. Nếu dùng cả hai trong dashboard, title và unit phải khác rõ ràng.

### 14.3. Logs query không tự có field số

Một Logs query:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

trả các sự kiện theo thời gian. Muốn đếm/tổng hợp, hãy dùng **LogQL metric query** hoặc pipeline được định nghĩa phù hợp; Reduce một cột message dạng string trong Grafana không tự trở thành tỷ lệ request. Việc lọc log level hoặc đếm dòng phải được mô tả rõ mẫu dữ liệu/retention.

## 15. Tempo và traces: giảm dữ liệu có thể tạo ngộ nhận thống kê

Tempo lưu traces/spans; một truy vấn TraceQL ví dụ:

```traceql
{ resource.service.name = "checkout" }
```

Traces thường dùng để **điều tra đường đi và thời lượng của một request**. Một span duration 800 ms không phải p95 dịch vụ. Nếu dùng bảng trace results rồi Reduce/Max vài durations:

- Kết quả chỉ phản ánh **những traces/spans thực sự trả về**.
- Search limit, sampling, ingestion delay và retention có thể làm tập mẫu không đại diện.
- Nhiều spans thuộc cùng một trace, nên Sum durations không tự bằng request latency.
- Đỉnh của vài spans không phải p95 của toàn request population.

Nếu cần số liệu dịch vụ bền vững như request rate, error ratio hoặc p95 latency, hãy dùng metrics đã instrument (Prometheus histograms hoặc hệ thống sinh span metrics phù hợp với cấu hình/khả năng triển khai), rồi tính reduction theo cửa sổ và population xác định.

**Drilldown đúng:** từ Stat “Peak p95 5m = 820 ms” → mở Time series quanh thời điểm đỉnh → tìm Loki logs tương ứng service/time → mở trace ID trong Tempo nếu có. **Không** coi Stat đã chứng minh nguyên nhân từ một trace riêng lẻ.

## 16. SQL: tính summary trong nguồn khi dữ liệu nhiều hàng

Với nguồn dạng bảng, có thể tính một số đại diện ngay trong SQL, giảm khối lượng dữ liệu về Grafana và làm rõ công thức.

### 16.1. Số lỗi và tỷ lệ lỗi trên toàn khoảng

Giả sử PostgreSQL có bảng **giả định** `http_request_events`, mỗi hàng ứng với **một request không đếm trùng**, với `created_at`, `service`, `environment` và `status_code`:

```sql
SELECT
  service,
  COUNT(*) AS request_count,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  )::numeric / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_request_events
WHERE $__timeFilter(created_at)
  AND environment = 'prod'
GROUP BY service
ORDER BY service;
```

Query tạo **một hàng/service** cho dashboard time range:

- `request_count`: tổng requests.
- `errors_5xx`: tổng HTTP 5xx requests.
- `error_ratio`: tỷ số **0–1** của toàn cửa sổ.

Chọn Unit Percent (0.0–1.0) cho `error_ratio`. Không cần Mean qua các bucket; query đã tính mẫu số đúng từ tập sự kiện cùng scope. Macro `$__timeFilter` là cú pháp của Grafana SQL plugin phù hợp, không dùng trực tiếp trong PromQL/LogQL.

### 16.2. “Giá trị cuối” của từng service với snapshot time series

Giả sử PostgreSQL có bảng `queue_samples(service, observed_at, depth)`. Một truy vấn Postgres lấy **bản ghi cuối trong time range** cho mỗi service:

```sql
SELECT DISTINCT ON (service)
  service,
  observed_at,
  depth
FROM queue_samples
WHERE $__timeFilter(observed_at)
ORDER BY service, observed_at DESC;
```

Trong PostgreSQL, `DISTINCT ON (service)` và `ORDER BY service, observed_at DESC` chọn hàng mới nhất của mỗi service **trong tập đã lọc**. Cần kiểm tra trường hợp có **nhiều hàng cùng timestamp**; nếu có, nên thêm khóa/tie-break ổn định theo schema thật.

Đây vẫn chỉ là **Last within range**, không đảm bảo giá trị còn mới khi người xem mở dashboard. Muốn “Current queue” có nghĩa, phải kiểm tra độ tươi theo thời gian thực và nêu rõ độ tuổi được chấp nhận.

### 16.3. Vì sao chọn `MAX(depth)` khác chọn “hàng có timestamp lớn nhất”?

- `MAX(depth)`: giá trị queue **cao nhất** trong khoảng.
- `MAX(observed_at)`: **timestamp mới nhất** trong khoảng.
- `depth` ở **hàng mới nhất**: giá trị queue tương ứng timestamp lớn nhất.

Không được viết `SELECT service, MAX(observed_at), MAX(depth)` rồi gọi cột thứ hai là “queue tại thời điểm mới nhất”. Hai phép Max có thể đến từ **hai hàng khác nhau**. Nếu cần Last, hãy truy vấn đúng hàng mới nhất như ví dụ hoặc dùng phép window/ranking phù hợp.

## 17. Ghép nhiều chỉ số sau Reduce: giữ khóa và bối cảnh

### 17.1. Ví dụ dashboard Table theo service

Giả sử:

- Query A từ Prometheus trả **requests/s** theo `service`.
- Query B từ Prometheus trả **5xx ratio** theo `service`.
- Query C từ một nguồn inventory trả **service owner**.

Muốn Table:

| service | Requests/s (Last) | 5xx ratio (Last) | Owner |
|---|---:|---:|---|
| checkout | 120 | 0.025 | commerce |
| catalog | 85 | 0.004 | platform |

Cần bảo đảm:

1. Mỗi metric được định nghĩa trên **cùng environment, tenant và evaluation time hoặc cửa sổ phù hợp**.
2. Sau Reduce, `service` vẫn là **khóa có thể Join** (field hay label được biến thành field phù hợp).
3. Query inventory có **một owner row/service** hoặc đã giải quyết quan hệ 1–n trước khi Join.
4. Unit ở Table được đặt theo field: requests/s khác Percent (0–1).
5. Query A/B không thiếu service vì selector/permissions; Join mode được chọn theo mục đích.

**Không Join chỉ theo Time** nếu dữ liệu có timestamp lệch nhau do scrape interval hoặc query step. Với Table snapshot theo service, khóa service có ý nghĩa; với Time series, cần định nghĩa cách **align timestamps** trước khi tính field hai nguồn.

### 17.2. Thứ tự transformations thường dùng

```mermaid
flowchart LR
    A[Query A: throughput by service]
    B[Query B: error ratio by service]
    C[Query C: owner by service]
    D[Reduce mỗi numeric series<br/>Last / phép được chọn]
    E[Chuẩn hóa labels<br/>thành field service]
    F[Join by service<br/>khóa duy nhất]
    G[Organize / Overrides<br/>unit, title, color]
    H[Table để drilldown]
    A --> D
    B --> D
    D --> E
    C --> F
    E --> F --> G --> H
```

Sơ đồ mang tính **khái niệm**: Grafana transformations chạy theo thứ tự trên **các frame mà panel nhận được**; một phép Reduce áp lên tất cả numeric fields của query khác nhau có thể không tự biết ý định của bạn. Hãy kiểm tra từng bước và cách giữ field service thay vì giả định pipeline GUI luôn tự chạy thành ba nhánh độc lập.

### 17.3. Join sau Reduce có thể nhân hàng

Nếu bảng owner có **hai hàng** cho checkout hoặc Query A còn nhiều timestamps/service, Join có thể tạo các hàng trùng hoặc kết quả phụ thuộc mode. Kiểm tra số hàng **trước/sau Join**, uniqueness của khóa và trường hợp service chỉ có ở một nguồn. Một Inner Join có thể làm service thiếu metrics biến mất; một kiểu join giữ hàng thiếu cần hiển thị null và giải thích nguồn nào vắng.

**Lọc/Join trong panel không thay phân quyền:** nếu query trả email/tenant nhạy cảm, ẩn field sau Join không bảo đảm người dùng không thể truy xuất dữ liệu trong response/export; phải kiểm soát dữ liệu ở nguồn và quyền backend.

## 18. Time range, step và cửa sổ làm biến đổi kết quả reduction

### 18.1. Last của một Range query không luôn bằng Instant query

Range query trả mẫu tại **nhiều thời điểm đánh giá** với `step`; Instant query được đánh giá tại một **thời điểm duy nhất**. Last của đường Range là **điểm cuối mà Grafana thực nhận**, có thể khác Instant nếu:

- Thời điểm cuối của Range không trùng thời điểm Instant đánh giá;
- Step và `$__rate_interval` dẫn đến cửa sổ rate khác;
- Scrape/ingest delay hoặc timeout;
- Panel có time shift/relative time override;
- Nguồn trả dữ liệu không đồng đều hoặc thiếu mẫu cuối.

Hai panel có cùng Unit và title chưa chắc so được nếu query scope/cửa sổ/step khác nhau. Khi so với Stat “hiện tại”, hãy kiểm tra **query sau nội suy** và timestamp của mẫu cuối.

### 18.2. Max từ chuỗi độ phân giải thấp có thể bỏ lỡ spike

Nếu nguồn thực có đỉnh ngắn 15 giây nhưng dashboard chỉ lấy một điểm/5 phút hoặc lấy **mean mỗi bucket**, Max của các giá trị đã được giảm độ phân giải có thể **thấp hơn đỉnh thực**. Không coi Max trên chuỗi đã downsample là **giá trị cực đại tuyệt đối của mọi sự kiện gốc**.

Muốn phân tích spike, cân nhắc khoảng bước/độ phân giải phù hợp, nguồn histogram/sampling đúng và query `max_over_time` trên raw gauge khi có dữ liệu với scrape frequency đủ. Không tự đặt “peak exact” nếu hệ thống không có đủ mẫu để chứng minh.

### 18.3. Relative vs absolute time

Với dashboard “Last 1h”, mỗi lần refresh, cả khoảng và giá trị Max/Mean có thể thay đổi dù hệ thống không phát sinh giá trị mới đáng chú ý: các điểm cũ **ra khỏi cửa sổ**. Khi ghi báo cáo sự cố, chuyển sang **absolute time range** để có thể tái hiện phép reduction.

### 18.4. Giữ đơn vị và population

Không Reduce Mean của:

- bytes cùng CPU cores;
- latency seconds và milliseconds chưa chuẩn hóa;
- tỷ lệ 5xx của nhiều service có mẫu số khác nhau;
- HTTP requests/s và Loki log lines/s;
- p95 latency của những pod rồi gọi p95 tổng.

Các field numeric chỉ có thể tổng hợp **khi phép toán có nghĩa với định nghĩa đại lượng**. “Tất cả đều là số” không đủ để cộng hay lấy trung bình.

## 19. Hướng dẫn theo từng kiểu panel

### 19.1. Stat: một SLI hoặc số tóm tắt

**Câu hỏi “5xx ratio hiện tại?”**

1. Dùng query tính đúng **5xx rate / all request rate** theo cùng population và rate window.
2. Chọn Instant hoặc Value option **Last** với định nghĩa thời điểm.
3. Unit Percent (0–1), decimals hợp lý, ngưỡng phù hợp SLO.
4. Hiện `No data` khi mẫu không đủ; không tự hiển thị xanh.
5. Link tới Time series 5xx ratio để xem xu hướng.

**Câu hỏi “số lỗi trong 20 phút?”**: nên query `increase` counter 20 phút (hoặc đếm đúng sự kiện ở SQL), rồi Stat hiển thị tổng. Đừng lấy Sum trên raw counter samples hoặc Sum trên 5xx ratio.

### 19.2. Gauge/Bar gauge: giá trị đại diện và thang đo

Với gauge queue utilization `used/capacity`:

- Nếu hỏi **mức đầy hiện tại**, chọn Last của một tỷ số hợp lệ, Min=0 Max=1, Unit Percent (0–1).
- Nếu hỏi **mức đầy cao nhất trong 20 phút**, chọn Max và ghi rõ “Peak”.
- Cùng một giá trị 0.8 có thể chiếm khác tỷ lệ thanh nếu người thiết kế đổi Min/Max; **thang hiển thị không thay raw value**.
- Không dùng Last not null để che một queue đã ngừng gửi telemetry.

Bar gauge có thể so **Last/Max theo service** sau khi Reduce giữ được labels. Nếu service thiếu kết quả, cần hiển thị/đối chiếu danh sách nguồn để không hiểu là 0.

### 19.3. Table: nhiều service, nhiều loại reduction

Table thường phù hợp khi người trực cần so:

| Service | Current 5xx ratio | Peak 5xx ratio (20m) | Requests (20m) |
|---|---:|---:|---:|
| checkout | 0.0% | 7.0% | 500 |
| catalog | 0.4% | 2.0% | 900 |

Các giá trị catalog chỉ là **minh họa**. Đặt Unit riêng cho từng field; title/description của cột phải ghi rõ **phép reduction và cửa sổ**. Không đặt mọi cột tên “Error ratio” nếu một cột là Last và cột kia là Max.

### 19.4. Time series: giữ để điều tra

Đừng Reduce toàn bộ lịch sử rồi mong Time series vẫn trả lời **“sự cố bắt đầu lúc nào?”**. Nên:

- Giữ Time series cho diễn biến, có thể hiển thị annotations/deployments nếu nguồn hỗ trợ.
- Thêm Stat/Gauge kế bên để tóm tắt Last/Max.
- Dùng link từ số tóm tắt sang Explore cùng service/time range.
- Với tỷ lệ lỗi/p95, hiển thị denominator/traffic khi cần đánh giá độ tin cậy.

## 20. Lỗi thường gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm chứng/sửa |
|---|---|---|
| “Current queue = 31” dù Time series cuối = 4 | Stat dùng **Max** thay vì Last | Đọc Calculation và title |
| Stat màu xanh khi target mất scrape | Last not null giữ mẫu cũ hoặc mapping null thành OK | Kiểm tra freshness/No data |
| Error ratio cả khoảng = 2,25% thay vì 2% | Mean của tỷ lệ bucket, không trọng số request | Cộng tử/mẫu từ bucket rời nhau rồi chia |
| “Tổng 5xx = 9%” | Sum của các tỷ lệ bucket | Không Sum các ratio; dùng tổng errors/count |
| Tổng requests tăng vô lý | Sum raw counter samples | Dùng increase/rate theo loại counter |
| Peak total pod CPU cao giả | Sum của Max từng pod khác thời điểm | Sum tại từng timestamp rồi Max theo thời gian |
| p95 service là mean các p95 pod | Không có phân phối/histogram tổng hợp | Tính histogram quantile đúng population |
| Stat Last khác điểm cuối Time series | Step/Instant/Range/time shift khác | So timestamps và query sau nội suy |
| Table chỉ còn một hàng dù có nhiều service | Reduce mode làm mất labels/frame shape | Inspect và chuyển labels thành field để Join |
| Reduce trả null/NaN | Mẫu cuối null, phép tính chia 0 hoặc type sai | Kiểm tra raw frame, null handling, conversion |
| Giá trị 0% nhưng vẫn có lỗi | Formatter làm tròn quá mạnh | Tăng decimals, xem raw value |
| Giá trị Max thấp hơn spike trong logs | Query downsample/aggregation mất đỉnh | Xem resolution, scrape, nguồn metrics |
| Metric Loki được ghi “requests/s” | Query là **log lines/s** | Sửa title/unit, không đánh đồng HTTP requests |
| Link từ peak Stat không thấy sự cố | Dashboard đích không giữ absolute time range | Truyền đúng From/To, labels, quyền |

### 20.1. Luồng chẩn đoán con số tóm tắt đáng ngờ

```mermaid
flowchart TD
    A[Stat/Gauge/Table tóm tắt sai?]
    B{Raw query từ Explore<br/>có đúng population & unit?}
    C[Kiểm tra source, labels,<br/>rate/increase, time range]
    D{Frame có đúng series<br/>và timestamp?}
    E[Kiểm tra missing, type,<br/>step, freshness]
    F{Phép Reduce ở đâu<br/>và có đúng câu hỏi?}
    G[Kiểm tra backend, Transformations,<br/>Value options & thứ tự]
    H{Cộng/Mean có hợp lệ<br/>về toán học?}
    I[Kiểm tra numerator/denominator,<br/>counter, distribution, alignment]
    J[Kiểm tra Unit, Decimals,<br/>Overrides, No data và title]
    A --> B
    B -->|Không| C --> J
    B -->|Có| D
    D -->|Không| E --> J
    D -->|Có| F
    F -->|Không| G --> J
    F -->|Có| H
    H -->|Không| I --> J
    H -->|Có| J
```

## 21. Hiệu năng, bảo mật và quản trị dashboard

### 21.1. Reduce ở panel không tự giảm tải backend

Nếu SQL query trả 200.000 rows hoặc một Prometheus query trả hàng nghìn series, **Reduce transformation trong Grafana** thường chạy **sau khi dữ liệu đã được truy vấn và truyền về**. Nó có thể làm panel gọn hơn nhưng không mặc nhiên giảm CPU/network của nguồn.

Khi mục tiêu là một số hoặc bảng summary nhỏ, hãy cân nhắc:

- Aggregate tại backend với `sum by`, `increase`, `count_over_time` hoặc `GROUP BY` phù hợp.
- Chỉ lấy labels/fields cần thiết và giới hạn scope của biến dashboard.
- Với query lặp nhiều dashboard, cân nhắc recording rules/views khi kiến trúc và quy trình cho phép.
- Dùng Grafana transformations chủ yếu khi phải ghép/chuẩn bị **frames nhỏ**, hoặc tính tại panel là hợp lý.
- Đo latency, số series và query cost bằng công cụ được phép; không kết luận chỉ từ số hàng cuối panel.

### 21.2. Reduce và ẩn field không phải RBAC

Nếu backend trả dữ liệu của tenant khác, Reduce/Filter/Organize fields để ẩn nó khỏi Table **không phải biện pháp bảo vệ**. Dữ liệu có thể vẫn nằm trong query response, Inspect hoặc export tùy cơ chế. Quyền data source, folder, tenant isolation, database account và API phải được kiểm soát ở tầng thích hợp.

Biến `environment` hoặc `service` chỉ là bộ lọc tiện dụng; thay giá trị biến hoặc URL không được cấp thêm quyền. Không đưa token, password, PII vào query parameters/field labels hoặc dashboard JSON.

### 21.3. Provisioning và code review

Với dashboard-as-code, nên review riêng:

1. **Query/expression:** có đổi công thức SLI, time window, reset handling hoặc population không?
2. **Transformations:** có đổi Reduce mode, Calculation, thứ tự, data frame shape hoặc Join key không?
3. **Value options của panel:** có đổi Last thành Max/Mean làm đổi ý nghĩa chữ “current” không?
4. **Field configuration:** unit, decimals, display name, thresholds, null mapping có đúng raw domain không?
5. **Links/permissions:** có giữ đúng service/time range/tenant và kiểm soát quyền không?

Một thay đổi nhỏ như **Max → Last** là **thay câu hỏi được panel trả lời**, không chỉ sửa màu sắc. Khi provision dashboard, kiểm tra schema/option của **phiên bản Grafana đích**, test trên staging và ghi thay đổi vào version control.

## 22. Thực hành: ba panel cho ba câu hỏi khác nhau

**Bối cảnh:** đội SRE trực dịch vụ `checkout` ở `prod`. Prometheus có counters HTTP, gauge queue depth và histogram latency; Loki có logs timeout, Tempo có traces. Bảng bốn bucket của mục 5 là **dữ liệu giả định** để tự tính và đối chiếu.

### Phần A — Tính tay trước khi chọn Grafana Calculation

1. Từ bảng bốn bucket, tính `Last(error_ratio)`, `Max(error_ratio)` và `Mean(error_ratio)`.
2. Tính tổng 5xx=10, tổng requests=500 và ratio toàn khoảng **2%**.
3. Giải thích vì sao `Mean 2,25%` không bằng ratio toàn khoảng 2%.
4. Từ queue depth `12, 8, 31, 4`, tính Last, Max và Mean; đặt tên phù hợp cho từng số.
5. Nêu vì sao `Sum(queue_depth)=55` không có nghĩa “55 công việc đã được xử lý”.

### Phần B — Tạo Time series và hai Stat

6. Trong Explore, xác nhận metric `queue_depth` có labels thực và đủ mẫu, kiểm tra time range/step.
7. Tạo Time series `Queue depth – checkout`, đặt Unit items và hiển thị khoảng trống khi mất mẫu nếu phù hợp.
8. Tạo Stat `Queue current` dùng Calculation **Last**; đối chiếu với điểm cuối Time series.
9. Tạo Stat `Queue peak – last 20m` dùng **Max** trên cùng cửa sổ; đối chiếu với đỉnh trong đường.
10. Tạo một bản sao với **Reduce transformation** và xem frame sau Reduce có giữ đúng service label hay không; phân biệt với Calculation của Stat.
11. Thử null ở mẫu cuối và so Last với Last not null theo phiên bản; ghi rõ trường hợp dùng giá trị cũ.

### Phần C — Tỷ lệ lỗi và tổng lỗi đúng nghĩa

12. Chạy PromQL `increase(http_requests_total[20m])` theo service, sau đó query 5xx/all bằng **tỷ số của hai tổng tăng**.
13. So với việc Mean tỷ lệ của các bucket; giải thích khác biệt khi requests giữa các bucket không bằng nhau.
14. Thử query `max_over_time(queue_depth[20m])`; kiểm tra ý nghĩa khác với `max(queue_depth)` tại một thời điểm.
15. Nếu hệ thống có classic histogram `http_request_duration_seconds_bucket`, dùng `histogram_quantile` đúng ngữ nghĩa; không tính p95 bằng Mean của p95 pod.

### Phần D — Ghép Table và drilldown

16. Chuẩn bị hai series requests/s và 5xx ratio theo service. Reduce **Last** có chủ đích để tạo bảng snapshot, rồi chuẩn hóa `service` thành join key khi cần.
17. Join với bảng `service → owner` nhỏ, có khóa duy nhất; thử một row owner trùng và quan sát nguy cơ nhân hàng.
18. Đặt overrides cho requests/s, ratio %, queue items; không áp một Unit cho mọi field.
19. Thêm Stat “Timeout log lines – last 20m” từ LogQL `count_over_time`; giải thích vì sao khác HTTP 5xx count.
20. Từ spike trên Time series, mở Loki logs cùng service/time range; tìm trace ID và mở Tempo nếu có quyền/dữ liệu. Nêu vì sao một trace không đại diện p95 toàn service.
21. Thử trường hợp collector dừng 15 phút; kiểm tra Stat dùng Last not null có giữ giá trị quá cũ không, và đề xuất hiển thị freshness.
22. Lưu dashboard với description ghi rõ **phép tính, cửa sổ, nguồn, đơn vị, tập dữ liệu và hạn chế**, bảo đảm phiên bản/provisioning phù hợp.

### Tiêu chí đạt

| Tiêu chí | Kết quả/bằng chứng |
|---|---|
| Last vs Max | Queue current 4; peak 31 trong bộ dữ liệu giả định |
| Mean | Queue mean 13,75; tỷ lệ bucket mean 2,25% |
| Weighted ratio | 10/500 = **2%**, không phải 2,25% |
| Counter | Dùng increase/rate, không Sum raw counter samples |
| Panel Calculation | Biết khác Reduce transformation và backend aggregate |
| Labels & Join | Giữ service, time context, khóa duy nhất, không cộng mẫu stale |
| Null/No data | Phân biệt 0, null, giá trị cũ và dữ liệu mất |
| Multi-signal | Không coi log line/trace span là request count/p95 |
| Vận hành | Link đúng khoảng, Unit đúng, kiểm tra quyền/provisioning |

## 23. Tự kiểm tra kiến thức

1. Một chuỗi queue depth có 12, 8, 31, 4. Panel “Queue hiện tại” nên dùng Last hay Max?
2. Cùng chuỗi ấy, Sum=55 có nói được queue đã xử lý 55 công việc không? Vì sao?
3. Bốn bucket có 5xx counts 1,7,2,0 và requests 100,100,200,100. Mean các ratio và tỷ lệ của cả khoảng lần lượt là bao nhiêu?
4. Vì sao `Last not null` có thể làm Stat báo xanh trong lúc collector đã dừng?
5. Giữa Reduce transformation và Calculation của Stat, khác biệt chính nằm ở đâu trong pipeline?
6. Vì sao `avg_over_time(gauge[20m])` không mặc nhiên là trung bình **có trọng số theo thời gian**?
7. Vì sao `sum_over_time(http_requests_total[20m])` không phù hợp để đếm requests trong 20 phút?
8. Max của tổng hai pod theo thời gian có nhất thiết bằng tổng Max riêng của từng pod không?
9. Một Time series p95 5 phút có Max 820 ms; có được gọi 820 ms là p95 của toàn 1 giờ không?
10. LogQL `count_over_time` trả 80 dòng timeout. Có thể khẳng định 80 request HTTP 5xx không?
11. Khi Join bảng summary theo service, phải kiểm tra điều gì về labels, timestamp, khóa và dữ liệu thiếu?
12. Vì sao Stat “current” từ Range Last có thể khác Instant query dù dùng cùng tên metric?
13. Nếu Reduce xong không còn trường `service`, phải làm gì trước khi Join theo service?
14. Khi một giá trị được rút gọn rồi hiển thị 0%, làm sao phân biệt **0 thật** với **0 do làm tròn** và **No data**?

**Gợi ý:** (1) Last nếu mẫu còn mới; (2) không, tổng snapshot theo thời gian không phải throughput; (3) 2,25% và 2%; (4) giữ mẫu cũ; (5) transformation đổi frame, Calculation chọn giá trị render; (6) tính trên mẫu có mặt, không tự tính khoảng cách; (7) counter tích lũy, nên dùng increase; (8) không, đỉnh có thể lệch thời điểm; (9) không, đó là max của các p95 cửa sổ ngắn; (10) không; (11) uniqueness, scope, freshness; (12) step/evaluation time khác; (13) chuyển nhãn thành field/đổi shape có chủ đích; (14) xem raw query/frame, decimals và trạng thái nguồn.

## 24. Ghi nhớ

**Rút gọn chuỗi thành giá trị phải phục vụ câu hỏi của panel**: Last cho tình trạng cuối **khi dữ liệu mới**, Max cho đỉnh quan sát, Min cho đáy, Mean cho trung bình của mẫu theo quy tắc xác định; Sum chỉ dùng khi các giá trị **cộng được**. Với counter, tính `rate/increase` trước; với tỷ lệ, tổng tử/mẫu rồi chia khi cần tỷ lệ cả khoảng; với p95, cần phân phối/histogram phù hợp, không trung bình vài p95. Trong Grafana, phân biệt **backend query**, **Reduce transformation**, **Value options/Calculation** và **Field options chỉ định dạng**. Luôn kiểm tra time range, step, nhãn, thứ tự aggregate, null/No data, freshness và quyền; giữ Time series hoặc liên kết sang Explore/Loki/Tempo để con số tóm tắt còn truy ngược được đến diễn biến và sự cố thật.
