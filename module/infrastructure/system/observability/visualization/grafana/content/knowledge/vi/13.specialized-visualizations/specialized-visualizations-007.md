# Nhận diện trường hợp phù hợp với Trend hoặc Candlestick

## 1. Mục tiêu và phạm vi của bài học

Trong chương **Trực quan chuyên biệt** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana được dùng để thiết kế dashboard, truy vấn và trực quan hóa metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc những nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Không phải mọi dữ liệu có nhiều điểm số đều nên vẽ bằng **Time series**. Có những câu hỏi mà trục X là **số lượng người dùng đồng thời, kích thước batch, số lần retry hoặc tải CPU mục tiêu** chứ không phải thời gian; biểu đồ **Trend** có thể hợp lý hơn. Có những câu hỏi muốn biết **giá trị đầu kỳ, cao nhất, thấp nhất và cuối kỳ** trong mỗi khoảng thời gian; biểu đồ **Candlestick** có thể diễn tả cấu trúc **Open–High–Low–Close (OHLC)** rõ hơn một đường trung bình.

Tuy nhiên, chọn sai visualization sẽ khiến dữ liệu đúng bị đọc sai. Một đồ thị Trend vẽ hai mức concurrency có thể khiến người xem tưởng đã đo mọi mức ở giữa. Một cây nến có high rất lớn có thể chỉ đến từ **một sample**, không phải cả khoảng 5 phút đều ở mức đó. Candlestick cũng không tự tạo đủ bốn giá trị OHLC từ một metric bất kỳ.

Sau bài này, người học có thể:

1. Phân biệt **Trend**, **Candlestick**, **Time series**, **Histogram/Heatmap**, **Stat/Gauge** theo mục tiêu và cấu trúc dữ liệu.
2. Xác định trục X đúng của Trend: một biến **số có thứ tự** thay cho timestamp; lựa chọn và kiểm tra các trường Y tương ứng.
3. Xác định đúng bốn trường **open, high, low, close** của Candlestick, mốc thời gian và cách gom cửa sổ.
4. Thiết kế truy vấn SQL và quy trình chuẩn bị dữ liệu để tạo đầu vào có thể kiểm chứng cho cả hai visualization.
5. Tránh áp dụng sai Candlestick cho Prometheus counters, histogram buckets, log counts hoặc phân vị p95; biết khi nào sử dụng các biểu đồ khác.
6. Dùng Query Inspector, field mappings, transformations, variables và dashboard links để kiểm tra dữ liệu trước khi kết luận.
7. Trình bày được lý do chọn Trend hoặc Candlestick trong một tình huống phân tích hiệu năng hay điều tra sự cố.

> **Nguyên tắc:** hãy chọn biểu đồ theo **câu hỏi cần trả lời, đơn vị đo và hình dạng dữ liệu thực**, không chọn vì tên biểu đồ nghe phù hợp hoặc hình ảnh hấp dẫn.

## 2. Nhận diện nhanh: Trend, Candlestick hay biểu đồ khác?

| Câu hỏi của người vận hành | Trục X/đầu vào chính | Lựa chọn ưu tiên | Lý do |
| --- | --- | --- | --- |
| “Latency p95 thay đổi ra sao khi số concurrent users tăng?” | Concurrency **dạng số** | **Trend** | Quan hệ giữa kết quả và mức tải; thời gian thí nghiệm không phải biến giải thích chính. |
| “Throughput tăng thế nào theo batch size?” | Batch size dạng số | **Trend** | So sánh các mức tham số định lượng. |
| “Error rate tăng vào lúc nào trong 24 giờ?” | Timestamp | **Time series** | Cần tiến trình thời gian thực. |
| “Trong mỗi 5 phút, queue depth đầu/cuối, min/max là bao nhiêu?” | Time bucket + bốn số OHLC | **Candlestick** khi bốn số có nghĩa | Thể hiện thay đổi đầu-cuối và biên độ trong từng cửa sổ. |
| “CPU của pod nào cao nhất vào từng thời điểm?” | Timestamp + các series | **Time series**, hoặc **Stat/Table** tùy câu hỏi | OHLC không cần thiết nếu chỉ muốn so giá trị hiện tại/đường. |
| “Phân bố duration request tập trung ở khoảng nào?” | Duration bins và counts | **Histogram** | Cần phân bố tần suất, không phải open/close của các mẫu. |
| “Phân bố latency dịch chuyển ra sao theo thời gian?” | Time buckets × latency buckets | **Heatmap** | Cần mật độ qua hai chiều. |
| “Một request chậm do span nào?” | Traces/spans theo thứ tự | **Trace view** trong Tempo | Một trace không mặc định là OHLC. |
| “Có bao nhiêu log error mỗi phút?” | Timestamp + count/rate | **Time series/Bar chart** | Số log theo thời gian không có sẵn bốn thuộc tính OHLC. |
| “Tỷ lệ lỗi hiện tại vượt SLO chưa?” | Một số với ngưỡng | **Stat/Gauge** | Một KPI tổng hợp có thể dễ đọc hơn. |

~~~mermaid
flowchart TD
  A[Câu hỏi cần trả lời] --> B{X có là thời gian?}
  B -- Không --> C{X là biến số định lượng có thứ tự?}
  C -- Có --> T[Trend: quan hệ Y theo numeric X]
  C -- Không --> O[Bar chart/Table hoặc Scatter tùy dữ liệu]
  B -- Có --> D{Đã có Open High Low Close cho từng khoảng?}
  D -- Có --> E{Bốn giá trị có chung metric, cùng population và ý nghĩa?}
  E -- Có --> K[Candlestick: OHLC từng time bucket]
  E -- Không --> TS[Time series hoặc Table; sửa schema trước]
  D -- Không --> F{Mục tiêu là phân bố theo bins?}
  F -- Có --> H[Histogram hoặc Heatmap]
  F -- Không --> TS2[Time series/Stat/Logs/Trace view]
~~~

**Lưu ý:** Trend không có nghĩa chung là “mọi xu hướng”; trong ngữ cảnh **Grafana Trend visualization**, tính năng cốt lõi là **trục X không dựa vào thời gian**. Candlestick không có nghĩa “bất kỳ chuỗi có Min/Max”, mà cần xác định cả open/close theo một thứ tự nhất quán và trường high/low đúng.

## 3. Trend: biểu diễn quan hệ với một trục X dạng số

### 3.1. Trend khác Time series như thế nào?

Ở **Time series**, mỗi điểm có dạng `(timestamp, value)`. Trục X có ý nghĩa lịch sử: thời điểm mẫu được lấy, cửa sổ được tính, hoặc sự kiện xảy ra.

Ở **Trend**, mỗi điểm có dạng `(numeric_x, numeric_y)`. Trục X có thể là:

- Số concurrent users: `1, 5, 10, 20, 40`.
- Kích thước batch: `64, 128, 256, 512`.
- Kích thước payload (KiB): `1, 4, 16, 64`.
- Số worker: `2, 4, 8, 16`.
- Mức tải giả lập (requests/s mục tiêu): `100, 250, 500, 750`.

Điểm `(20, 420)` có thể có nghĩa **20 người dùng đồng thời → latency p95 = 420 ms**, không phải latency lúc **20:00**. Vì vậy phải đặt đúng tên và unit cho trục.

### 3.2. Một bộ dữ liệu phù hợp với Trend

Dùng tập dữ liệu **giả định** từ load test dịch vụ checkout:

| Concurrent users | Baseline p95 (ms) | Candidate p95 (ms) |
| ---: | ---: | ---: |
| 1 | 120 | 125 |
| 5 | 150 | 155 |
| 10 | 215 | 230 |
| 20 | 410 | 650 |
| 40 | 980 | 1510 |

Nếu dùng Trend:

- **X = Concurrent users**, dạng numeric.
- **Y1 = Baseline p95 (ms)**, **Y2 = Candidate p95 (ms)**.
- Các điểm ở `20` và `40` cho thấy candidate chậm hơn baseline tương đối rõ ở tải cao.
- Sự khác nhau cần được kiểm tra với **số request mỗi thử nghiệm, cấu hình môi trường, duration test và độ tin cậy thống kê**; chỉ hình dạng đường không chứng minh bản build mới là nguyên nhân.

~~~text
p95 latency (ms)
1600 |                                        x  Candidate
1200 |                                        
1000 |                                        o  Baseline
 800 |
 600 |                          x
 400 |                          o
 200 | o/x   o/x   o/x
     +------------------------------------------> Concurrent users
       1     5    10     20                   40
~~~

Hình chỉ minh họa cách đọc, **không phải dữ liệu hệ thống thật**.

### 3.3. Khi nào Trend hữu ích hơn Time series?

Trend phù hợp khi người dùng muốn biết:

- **Độ dốc quan hệ tải → latency**: latency tăng tuyến tính hay tăng đột ngột sau một ngưỡng concurrency?
- **Khả năng mở rộng**: throughput tăng thêm bao nhiêu khi tăng worker count?
- **Ảnh hưởng tham số**: cache size khác nhau tạo kết quả query latency thế nào?
- **So sánh phiên bản**: baseline và candidate có được thử ở **cùng các mức X** không?
- **Phát hiện điểm bão hòa**: tăng load nhưng throughput gần như không tăng, trong khi latency tăng mạnh.

Nếu mục đích là “lúc nào hệ thống bão hòa”, hãy dùng **Time series** để xem thời gian và mốc triển khai. Nếu mục đích là “hệ thống bão hòa ở mức tải nào”, **Trend** giúp đặt tải làm trục X. Một dashboard điều tra tốt có thể sử dụng cả hai, mỗi panel nêu câu hỏi khác nhau.

### 3.4. Trend không tự chứng minh nguyên nhân

Giả sử concurrency được tăng từ 10 → 20 trong lúc database cũng chuyển sang trạng thái thiếu tài nguyên. Điểm dữ liệu candidate cao hơn baseline có thể do nhiều điều kiện đồng thời. Để so sánh đáng tin:

1. Giữ cùng **hardware, namespace/cluster, dataset, request mix, warm-up và cách đo**.
2. Chạy nhiều lần ở mỗi mức X; lưu `run_id`, build version và sample size.
3. Đối chiếu độ phân tán (min/max/quantile theo từng run), thay vì chỉ vẽ một điểm trung bình nếu nhiễu đáng kể.
4. Không dùng đường nối làm chứng cứ rằng đã thử mọi mức concurrency giữa hai điểm. Đây là **interpolation trực quan**, không phải dữ liệu đã đo.
5. Với test không tuyến tính, cân nhắc thêm các mức X gần vị trí có đột biến để kiểm chứng.

## 4. Dữ liệu đầu vào cho Trend: X phải là trường số đúng nghĩa

### 4.1. Hình dạng dữ liệu thường dùng

Một tập **wide table** với một cột X dạng số và hai cột Y:

~~~text
concurrent_users | baseline_p95_ms | candidate_p95_ms
-----------------+-----------------+-----------------
1                | 120             | 125
5                | 150             | 155
10               | 215             | 230
20               | 410             | 650
40               | 980             | 1510
~~~

Thông thường Trend visualization có thể chọn **X field** là cột số tương ứng; các cột số khác tạo đường/series Y nếu plugin/version và field configuration hỗ trợ. Đường X phải có **ý nghĩa định lượng** để khoảng cách giữa 1→5 và 20→40 phản ánh khác biệt thực.

Dữ liệu **long table**:

~~~text
concurrent_users | revision  | p95_ms
-----------------+-----------+-------
1                | baseline  | 120
1                | candidate | 125
5                | baseline  | 150
5                | candidate | 155
...
~~~

Với dạng long, có thể cần **transformation** để pivot/organize thành dạng wide, hoặc query trả sẵn các trường Y. Không mặc định tên `revision` là một series numeric; cột này là category/string. Khi Data frame không đúng, panel có thể hiển thị một đường duy nhất hoặc trống.

### 4.2. X phải là numeric, không phải category giả dạng số

Các giá trị `1, 2, 4, 8` là số nguyên và biểu diễn khoảng cách số học hợp lý. Các nhãn `small, medium, large` **không phải** numeric X: nên dùng **Bar chart**, Table hoặc một mapping minh bạch. Nếu code phiên bản `1.2` và `1.10` được đọc thành số thực, thứ tự/ý nghĩa sẽ sai; dùng category hoặc bảng thay vì Trend.

Tương tự, `status_code = 200, 404, 500` có giá trị số nhưng không có ý nghĩa khoảng cách đo theo kiểu continuous. Vẽ Trend theo status codes có thể gợi ý một quan hệ định lượng không có thật. Với histogram bins, cần phân biệt cận giá trị (X numeric) với **số lượng quan sát trong mỗi bin** (Y) và xem Histogram/Heatmap trước khi chọn Trend.

### 4.3. Giá trị X trùng nhau, bị thiếu hoặc không theo thứ tự

| Vấn đề | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Hai rows có cùng X = 10 và cùng revision | Có thể tạo hai điểm khác nhau tại cùng X; nét nối khó hiểu | Quy định aggregate theo run hoặc vẽ nhiều series nếu cần thấy lần thử. |
| Không có X = 20 của candidate | Nếu nối các điểm còn lại, người xem có thể tưởng có kết quả tại X=20 | Giữ `null`/missing có chủ đích và chú giải; không điền số giả. |
| X đang là chuỗi `"20"` | Trend có thể không nhận là numeric X | Chuyển field type đúng cách trong query/transform, xác minh raw value. |
| X có giá trị `0` nhưng test không chạy ở 0 | Trục bắt đầu 0 không có nghĩa có quan sát tại 0 | Đặt scale, min/max minh bạch, hiển thị points đã đo. |
| X lộn thứ tự 40, 1, 20, 5 | Đường nối có thể không theo thứ tự mong muốn tùy renderer | `ORDER BY concurrent_users ASC` và xác nhận panel đã sắp. |
| Hai Y khác unit (ms và req/s) | Cùng trục Y làm so sánh độ cao sai nghĩa | Tách thành hai Trend panels hoặc cấu hình trục/units rõ ràng nếu hỗ trợ. |

### 4.4. Dữ liệu từ Prometheus và Grafana variables

Prometheus thường trả **time series**, không tự trả bảng số `concurrent_users, p95_ms`. Nhãn `load_level="20"` chỉ là **string label**, không tự trở thành numeric X. Có thể dùng query, recorded metrics, SQL result từ test harness hoặc transformations tạo một cột X numeric, nhưng phải xác nhận:

- Một giá trị Y đại diện cho **một lần thử, một mức tải hoặc phép tổng hợp có định nghĩa**.
- Đồng thời giữ `run_id`/version ở nơi thích hợp để không gộp nhầm nhiều lần thử.
- Cột X đã được chuyển sang numeric hợp lệ.
- Query Prometheus dùng range/time window thống nhất tại từng bước test.
- Nếu có `$__interval` hoặc `$__rate_interval`, chọn cửa sổ không tràn từ mức tải này sang mức khác mà không ghi rõ tác động.

**Không đổi trục X từ timestamp thành một label bất kỳ rồi gọi đó là đo kiểm load test chính xác**, khi chưa làm rõ mỗi giá trị Y được hình thành như thế nào.

## 5. Ví dụ SQL: tạo dữ liệu Trend từ kết quả load test

Giả sử một PostgreSQL database dành cho bài lab có mỗi request một hàng:

~~~sql
-- Ví dụ minh họa: không chạy DDL trên database production.
CREATE TABLE load_test_requests (
  run_id           TEXT NOT NULL,
  revision         TEXT NOT NULL,
  concurrent_users INTEGER NOT NULL,
  observed_at      TIMESTAMPTZ NOT NULL,
  latency_ms       DOUBLE PRECISION NOT NULL
);
~~~

Nếu mỗi `run_id` chỉ chứa một revision và một mức tải, các request trong run đó tạo một population để tính p95. Query dưới đây tính p95 **trên từng run**, sau đó lấy trung bình các lần chạy cùng revision/concurrency nhằm tạo một điểm tham khảo. Cách này được dùng để minh họa biến động các lần thử; nếu số request khác nhiều giữa các runs, trung bình các p95 **không phải p95 gộp của toàn bộ requests**:

~~~sql
WITH per_run AS (
  SELECT
    run_id,
    revision,
    concurrent_users,
    percentile_cont(0.95) WITHIN GROUP (
      ORDER BY latency_ms
    ) AS p95_ms,
    COUNT(*) AS request_count
  FROM load_test_requests
  WHERE revision IN ('baseline', 'candidate')
    AND latency_ms >= 0
  GROUP BY run_id, revision, concurrent_users
),
per_level AS (
  SELECT
    revision,
    concurrent_users,
    AVG(p95_ms) AS mean_p95_of_runs_ms,
    COUNT(*) AS runs
  FROM per_run
  GROUP BY revision, concurrent_users
)
SELECT
  concurrent_users,
  MAX(mean_p95_of_runs_ms) FILTER (
    WHERE revision = 'baseline'
  ) AS baseline_mean_run_p95_ms,
  MAX(mean_p95_of_runs_ms) FILTER (
    WHERE revision = 'candidate'
  ) AS candidate_mean_run_p95_ms
FROM per_level
GROUP BY concurrent_users
ORDER BY concurrent_users ASC;
~~~

**Đọc đúng query này:**

- `percentile_cont(0.95)` trong PostgreSQL tính phân vị liên tục **từ raw request durations của mỗi run**, không phải từ histogram buckets.
- `AVG(p95_ms)` trả **trung bình của p95 từng lần thử**. Nếu yêu cầu “p95 của tất cả requests trong các runs”, phải **gộp raw requests theo revision/concurrency rồi tính percentile một lần**, không lấy trung bình các p95.
- Cần quy định bao nhiêu runs tối thiểu và bao nhiêu requests mỗi run mới xem kết quả đáng tin.
- `ORDER BY concurrent_users ASC` làm rõ thứ tự X; kiểm tra numeric field type trong Query Inspector.

Một biến thể tính **p95 gộp trực tiếp cho tất cả raw requests ở mỗi mức X** (phù hợp khi các requests giữa runs được xem là một population):

~~~sql
WITH per_level AS (
  SELECT
    concurrent_users,
    revision,
    percentile_cont(0.95) WITHIN GROUP (
      ORDER BY latency_ms
    ) AS pooled_p95_ms
  FROM load_test_requests
  WHERE revision IN ('baseline', 'candidate')
    AND latency_ms >= 0
  GROUP BY concurrent_users, revision
)
SELECT
  concurrent_users,
  MAX(pooled_p95_ms) FILTER (
    WHERE revision = 'baseline'
  ) AS baseline_p95_ms,
  MAX(pooled_p95_ms) FILTER (
    WHERE revision = 'candidate'
  ) AS candidate_p95_ms
FROM per_level
GROUP BY concurrent_users
ORDER BY concurrent_users ASC;
~~~

**Chú ý thời gian:** Trend được dùng cho trục X dạng số, nhưng việc lọc thời gian lấy dữ liệu chạy thử vẫn quan trọng. Query trên cố ý không thêm `$__timeFilter` để tránh tình trạng một lần test bị cắt nửa chừng khi dashboard dùng time range tùy ý. Trong môi trường thật, hãy dùng `run_id`, thời gian bắt đầu/kết thúc hoặc khoảng tuyệt đối được xác minh để chọn **các lần thử nguyên vẹn**.

### 5.1. Kiểm tra với bộ dữ liệu mẫu

Ví dụ kết quả SQL đã có năm hàng ở mục 3.2. Trong Grafana:

1. Chọn data source PostgreSQL và query format phù hợp bảng numeric.
2. Xác minh ba field: `concurrent_users` numeric, `baseline_p95_ms` numeric, `candidate_p95_ms` numeric.
3. Chọn **Trend**; đặt X field bằng `concurrent_users`.
4. Chọn hai series Y, đặt unit **milliseconds** (không phải Percent).
5. Kiểm tra các mức tải 1, 5, 10, 20, 40 hiển thị theo đúng vị trí số; bật ký hiệu điểm nếu cần xác minh nơi đã đo.
6. Ghi tiêu đề “Checkout p95 latency theo concurrent users — baseline vs candidate”.

Khi có giá trị `NULL` ở một revision vì chưa thử mức đó, hãy cho phép biểu đồ thể hiện missing, không tự điền 0 ms. 0 có ý nghĩa là latency bằng 0, khác với **không có số liệu**.

## 6. Thiết lập Trend panel trong Grafana

Các bước này mô tả **logic thiết lập**; vị trí và tên nút phụ thuộc phiên bản Grafana.

1. Từ dashboard, chọn **Add visualization** hoặc Edit một panel.
2. Chọn data source và query trả các trường dạng **numeric X, numeric Y**.
3. Trong loại visualization, chọn **Trend** nếu có trong bản triển khai.
4. Xác định **X-axis field** chứa biến định lượng (ví dụ `concurrent_users`); đừng để mặc định sang timestamp hoặc một trường số không liên quan.
5. Xác định field/series Y cần hiển thị; kiểm tra chúng có cùng unit khi đặt chung trục.
6. Chọn trục X linear hoặc logarithmic **chỉ khi ý nghĩa thí nghiệm cho phép**. Ví dụ concurrency từ 1 đến 64 theo cấp số nhân có thể dùng log scale để hiển thị các bậc, nhưng trục log không phù hợp giá trị 0/âm.
7. Chọn **Show points** phù hợp để phân biệt các mức đã thử với đoạn nối được vẽ. Dùng đường nối như quy ước xu hướng, không coi là dữ liệu đã thử tại mọi X.
8. Đặt legend, tooltip, unit Y, tên panel và giải thích population, số lần thử.
9. Kiểm tra **Query Inspector / Data** cho giá trị nguồn, missing và nhãn.
10. Lưu, tải lại dashboard và xác nhận hình dạng sau khi đổi dashboard variables hoặc khoảng thời gian nếu có ảnh hưởng.

**Lưu ý phiên bản:** không khẳng định mọi bản Trend đều hỗ trợ giống Time series các tính năng như stacking, fill, value mappings, multiple axes hay overrides. Hãy kiểm tra các tùy chọn thật mà visualization của bạn cung cấp và xem kết quả sau khi lưu.

### 6.1. Trend không nhất thiết là biểu đồ tốt nhất cho mọi X numeric

Một dữ liệu không có ý nghĩa thứ tự liên tục như **HTTP status codes**, tenant IDs hoặc mã phiên bản dù được lưu bằng integer cũng không nên vẽ Trend chỉ vì “đúng kiểu số”. Với category, **Bar chart** hoặc Table có thể tránh gây hiểu nhầm; với hai đại lượng số muốn xem đám mây điểm không có giả định nối, cân nhắc **XY chart/Scatter** nếu phiên bản Grafana hỗ trợ và mục tiêu đòi hỏi.

## 7. Trường hợp không nên dùng Trend

| Tình huống | Vì sao Trend dễ gây hiểu nhầm | Chọn cách khác |
| --- | --- | --- |
| Điều tra thời điểm xuất hiện lỗi sau deploy | X là thứ tự thời gian, không phải biến số thử nghiệm | Time series + annotations |
| Một metric từ Prometheus được scrape mỗi 15 giây | Đầu vào là time series theo timestamp | Time series, nếu không có bước tạo numeric X rõ ràng |
| Đếm request theo HTTP status 200/404/500 | Codes là category dù viết bằng số | Bar chart/Table |
| Phân bố 10.000 request durations | Cần frequency/bin counts | Histogram |
| So sánh 2 môi trường nhưng đồng thời thay workload, data size và concurrency | Mỗi điểm không so được trên cùng điều kiện | Chuẩn hóa thí nghiệm, bảng có metadata hoặc tách nhóm |
| X chỉ có 1 mức tải | Không đủ quan hệ để đọc “xu hướng” | Stat/Table |
| X trùng nhiều lần nhưng không có run identity | Đường có thể nối ngẫu nhiên giữa lần thử | Dùng per-run series/aggregation có mô tả |
| X là label `pod` mã hóa `"0","1"` | Khoảng cách số không có ý nghĩa pod | Table/Bar chart |
| X là percentage nhưng thang chưa chuẩn | Sai đơn vị/shape làm đường “đẹp” mà không đúng | Kiểm chứng raw/unit/axis trước |

## 8. Candlestick: bốn giá trị OHLC trong từng khoảng

### 8.1. Candlestick được thiết kế để trả lời điều gì?

**Candlestick** truyền thống diễn tả dữ liệu giá theo từng phiên giao dịch, với **Open–High–Low–Close**. Trong observability, nó cũng có thể dùng cho một **đại lượng số có trạng thái/độ lớn hợp lý trong mỗi cửa sổ**, chẳng hạn:

- **Queue depth** được lấy mẫu đều: đầu khoảng, cao nhất, thấp nhất và cuối khoảng.
- **Concurrent sessions** ở các mốc đo: mức mở đầu, min/max và kết thúc.
- **Memory usage** của một instance: giá trị đầu/cuối và biên độ biến thiên trong mỗi khoảng, khi nguồn có đủ mẫu.
- **Latency metric đã được lấy mẫu** theo một quy tắc ổn định: open/close của sample đầu/cuối và high/low của các samples trong khoảng; cần nói rõ đây không phải raw latency của mọi request.

Mỗi cây nến là **một thống kê bốn phần của cùng một biến số trong một nhóm thời gian**. Nó không phải một biểu đồ tự sinh ra “độ tin cậy” hay “phân vị”.

### 8.2. Định nghĩa đúng một cây nến

Giả sử trong cửa sổ `10:00:00 ≤ t < 10:05:00 UTC`, queue depth được đo năm lần:

| Event time (UTC) | Queue depth |
| --- | ---: |
| 10:00:10 | 12 |
| 10:01:05 | 14 |
| 10:02:30 | 9 |
| 10:03:40 | 18 |
| 10:04:50 | 15 |

Khi chọn thứ tự **timestamp tăng dần**, ta có:

~~~text
Open  = 12  (sample đầu tiên trong bucket, 10:00:10)
High  = 18  (giá trị lớn nhất)
Low   =  9  (giá trị nhỏ nhất)
Close = 15  (sample cuối cùng trong bucket, 10:04:50)
N     =  5  (số sample trong bucket)
~~~

**Bốn điều kiện kiểm tra:**

~~~text
low <= open <= high
low <= close <= high
low <= high
t_open <= t_close
~~~

Chúng là những điều kiện cần đối với dữ liệu OHLC hợp lệ nếu mọi sample cùng population và đơn vị. Chưa đủ để bảo đảm candle “đúng” nếu source không đồng bộ thời gian, loại sample sai hoặc vài mẫu bị mất.

**Khi dùng time bucket**, cần quy ước rõ **[start, end)**: điểm đúng tại `10:05:00` thuộc bucket tiếp theo, tránh đếm hai lần.

### 8.3. Đọc thân nến và râu nến

~~~text
            High (18)
                │
                │  upper wick
         ┌──────┤
Open 12 ─┤ BODY │   Close 15 > Open 12
Close 15 ┤      │   hướng tăng trong cửa sổ
         └──────┤
                │
                │  lower wick
             Low (9)
~~~

Sơ đồ ký tự chỉ nhằm diễn đạt bốn giá trị, không mô phỏng chính xác vị trí Open/Close theo hình học của renderer. Trên candlestick thực:

- **Body** nằm giữa Open và Close.
- **Upper wick** nối phía trên body tới High.
- **Lower wick** nối phía dưới body tới Low.
- Nếu Close cao hơn Open, body thường có màu tăng; nếu Close thấp hơn Open, màu giảm. **Màu up/down là quy ước vẽ**, không tự bằng “tốt/xấu” của hệ thống.
- Với **queue depth**, tăng từ 12 lên 15 có thể là tin xấu; với **throughput**, tăng có thể là tin tốt nhưng vẫn cần xem error rate và latency.
- Nếu Open = Close, body có thể mỏng như một đường, song High/Low vẫn có thể khác.

Candlestick cho ta **bốn số**, không cho ta thứ tự mọi biến động bên trong cửa sổ. High có thể xuất hiện trước Low hoặc sau Low; chỉ nhìn râu nến không thể kết luận.

### 8.4. So với Time series và Histogram

- Time series của từng sample có thể cho biết **thứ tự các thời điểm** và mức biến động (nếu không downsample).
- Candlestick tổng hợp một khoảng thành OHLC, làm nổi bật **biên độ và thay đổi đầu-cuối** nhưng mất chi tiết giữa các mẫu.
- Histogram cho biết **bao nhiêu quan sát thuộc từng khoảng giá trị**, không giữ Open/Close theo thứ tự thời gian.
- Heatmap cho biết **phân bố theo giá trị và thời gian** khi có buckets, không có thân/râu nến theo OHLC.
- Nếu chỉ có **min/max** mà không có Open/Close đáng tin cậy, Candlestick có thể không phù hợp. Không tự dùng Mean làm Open hoặc p95 làm High để “đủ bốn trường”.

## 9. Điều kiện dữ liệu để Candlestick có ý nghĩa trong quan sát hệ thống

### 9.1. Cùng một biến số, cùng đơn vị và cùng phạm vi

Open, High, Low, Close phải được suy ra từ **cùng loại measurement**: ví dụ `queue_depth` của **một hàng đợi**. Trộn Open là số request, High là latency ms, Low là CPU%, Close là tỷ lệ lỗi là hoàn toàn vô nghĩa dù bốn giá trị đều numeric.

Nếu cần gộp nhiều pods, phải xác định rõ đang quan sát **tổng queue depth của toàn service tại từng mốc** hay **queue depth của từng pod**. Không được lấy Open của pod A, High của pod B và Close của pod C mà không định nghĩa population tổng hợp thống nhất.

### 9.2. Open và Close có ý nghĩa nhờ thứ tự

“Open” phải là **giá trị đầu tiên theo thứ tự quan sát** trong khoảng (hoặc một quy tắc được công bố). “Close” phải là **giá trị cuối cùng**. Nếu query dùng `MIN(value)` làm Open và `MAX(value)` làm Close thì mọi cây nến đều “tăng” hoặc bằng nhau, đây không phải sự thật về động học của hệ thống.

Nếu có nhiều samples cùng timestamp, cần tie-breaker ổn định như `sample_id`. Nếu timestamp không đáng tin do clock skew, dữ liệu được gửi trễ hoặc sự kiện không có event time, Open/Close có thể sai. Phải thống nhất dùng **event time, scrape time hay ingestion time**.

### 9.3. High/Low từ samples không phải cực trị liên tục tuyệt đối

Một gauge Prometheus được scrape mỗi 30 giây có thể bỏ lỡ một spike xảy ra giữa các lần scrape. High trong candle dựng từ `max(samples)` chỉ là **max của các samples đã có**, không phải max liên tục của hệ thống trong mọi microsecond. Đặc biệt khi so với raw traces/logs có timestamp mịn hơn, phạm vi nguồn khác nhau có thể tạo kết quả khác.

### 9.4. Time window phải nhất quán và có tối thiểu số mẫu có ích

| Cửa sổ | Vấn đề có thể xảy ra | Hướng xử lý |
| --- | --- | --- |
| 1 phút, scrape mỗi 60 giây | Có thể chỉ một sample: O=H=L=C | Đây không phản ánh biên độ trong phút; chọn window dài hơn nếu phù hợp |
| 5 phút, scrape mỗi 15 giây | Khoảng 20 samples trong điều kiện lý tưởng | Hữu ích nếu đủ mẫu, nhưng vẫn mất spike giữa lần scrape |
| 1 giờ với nhiều biến động | Một candle rất rộng, mất trình tự | Cân nhắc time series hoặc chia window nhỏ |
| Một bucket không có sample | Không thể tính OHLC có ý nghĩa | Để No data/missing, không tự đặt bốn giá trị 0 |
| Bucket cuối bị cắt bởi time range | Open/Close chỉ trên phần range đang lọc | Ghi rõ partial bucket hoặc dùng khoảng đầy đủ |

Mỗi candle nên có **sample count** hoặc một dấu hiệu chất lượng khi có thể; một cây nến từ 2 samples không đáng tin ngang một cây nến từ 200 samples nếu mục tiêu là ước lượng biên độ đo được.

## 10. Tạo dữ liệu Candlestick có thể kiểm chứng từ SQL

Nếu data source có **raw samples** theo timestamp, một câu SQL có thể tạo OHLC theo từng cửa sổ. Ví dụ dùng PostgreSQL có `date_bin()` (cần phiên bản hỗ trợ, thường PostgreSQL 14+). Trong hệ thống thật, không tự tạo bảng ở production chỉ để thực hiện bài học.

### 10.1. Lược đồ dữ liệu mẫu

~~~sql
-- Chỉ là lược đồ minh họa cho môi trường học.
CREATE TABLE queue_depth_samples (
  sample_id   BIGINT PRIMARY KEY,
  measured_at TIMESTAMPTZ NOT NULL,
  service     TEXT NOT NULL,
  queue_name  TEXT NOT NULL,
  depth       DOUBLE PRECISION NOT NULL
);
~~~

Định nghĩa: mỗi row là **một mẫu queue depth tại một thời điểm**. `sample_id` dùng để phá hòa khi hai bản ghi có cùng `measured_at`. Nếu metric nguồn không có thứ tự phụ đáng tin, phải quy định rõ hành vi khi trùng timestamp trước khi tính Open/Close.

Một tập dữ liệu giả định:

~~~text
sample_id | measured_at UTC       | service  | queue_name   | depth
----------+-----------------------+----------+--------------+------
1         | 10:00:10              | checkout | payment-work | 12
2         | 10:01:05              | checkout | payment-work | 14
3         | 10:02:30              | checkout | payment-work |  9
4         | 10:03:40              | checkout | payment-work | 18
5         | 10:04:50              | checkout | payment-work | 15
6         | 10:05:10              | checkout | payment-work | 15
7         | 10:06:00              | checkout | payment-work | 17
8         | 10:07:30              | checkout | payment-work | 13
9         | 10:09:00              | checkout | payment-work | 14
~~~

### 10.2. SQL tính OHLC với thứ tự ổn định

~~~sql
WITH source_samples AS (
  SELECT
    date_bin(
      INTERVAL '5 minutes',
      measured_at,
      TIMESTAMPTZ '1970-01-01 00:00:00+00'
    ) AS bucket_start,
    measured_at,
    sample_id,
    depth
  FROM queue_depth_samples
  WHERE $__timeFilter(measured_at)
    AND service = 'checkout'
    AND queue_name = 'payment-work'
    AND depth IS NOT NULL
),
ranked AS (
  SELECT
    bucket_start,
    measured_at,
    sample_id,
    depth,
    ROW_NUMBER() OVER (
      PARTITION BY bucket_start
      ORDER BY measured_at ASC, sample_id ASC
    ) AS rn_open,
    ROW_NUMBER() OVER (
      PARTITION BY bucket_start
      ORDER BY measured_at DESC, sample_id DESC
    ) AS rn_close
  FROM source_samples
)
SELECT
  bucket_start AS "time",
  MAX(depth) FILTER (WHERE rn_open = 1) AS "open",
  MAX(depth) AS "high",
  MIN(depth) AS "low",
  MAX(depth) FILTER (WHERE rn_close = 1) AS "close",
  COUNT(*) AS "sample_count"
FROM ranked
GROUP BY bucket_start
ORDER BY "time" ASC;
~~~

**Giải thích theo từng tầng:**

1. `date_bin('5 minutes', ...)` gán timestamp vào cửa sổ 5 phút bắt đầu tại mốc đồng nhất. Hai bucket ví dụ là `10:00:00Z` và `10:05:00Z`.
2. `$__timeFilter(measured_at)` là **Grafana PostgreSQL macro**; kiểm tra Generated SQL hoặc Query Inspector nếu cần biết cách mở rộng theo time range.
3. `ROW_NUMBER() ... ASC` chọn sample đầu tiên theo `(measured_at, sample_id)` cho từng bucket.
4. `ROW_NUMBER() ... DESC` chọn sample cuối cùng theo cùng quy tắc nhưng đảo chiều.
5. `MAX(depth)` và `MIN(depth)` tính High/Low trên **cùng các samples**.
6. `MAX(depth) FILTER (WHERE rn_open = 1)` lấy giá trị của row đầu tiên; không phải dùng MAX để chọn Open. Tương tự với Close.
7. `COUNT(*)` bổ sung sample count để kiểm tra bucket có đủ quan sát.
8. `ORDER BY "time" ASC` làm rõ thứ tự các cây nến theo thời gian.

Kết quả mong đợi với bảng mẫu:

| Time UTC | Open | High | Low | Close | Sample count |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10:00:00 | 12 | 18 | 9 | 15 | 5 |
| 10:05:00 | 15 | 17 | 13 | 14 | 4 |

Bảng trên là **giá trị kỳ vọng từ dữ liệu mô phỏng**, chưa phải kết quả đã chạy trên database cụ thể. Trong Grafana hãy kiểm tra Query Inspector cho các field: `time` kiểu thời gian; `open`, `high`, `low`, `close` kiểu số; `sample_count` kiểu số.

### 10.3. Lưu ý quan trọng về time range và partial buckets

Truy vấn lọc `$__timeFilter(measured_at)` **trước khi** bucket hóa. Nếu dashboard chọn khoảng `10:02Z → 10:08Z`:

- Bucket bắt đầu 10:00 chỉ thấy các samples từ 10:02 trở đi.
- Bucket bắt đầu 10:05 chỉ thấy các samples đến 10:08.
- Open/Close và High/Low lúc này mô tả **phần dữ liệu được lọc**, không phải đầy đủ cửa sổ 5 phút.

Muốn so sánh **các bucket trọn vẹn**, cần chọn range theo biên cửa sổ hoặc thiết kế truy vấn phụ để lấy mẫu đầy đủ và chỉ lọc **bucket_start** ở tầng ngoài, theo quyền/khả năng data source. Không mặc định truy vấn mới giữ nguyên ý nghĩa nếu thay dashboard time range.

### 10.4. Kiểm tra dữ liệu bẩn trước khi vẽ

Các test có thể thực hiện với output SQL:

~~~sql
WITH candles AS (
  -- Đặt câu query OHLC phù hợp ở đây, không phải mã chạy độc lập.
  SELECT
    "time", "open", "high", "low", "close", "sample_count"
  FROM prepared_candles
)
SELECT *
FROM candles
WHERE
  "low" > "high"
  OR "open" < "low"
  OR "open" > "high"
  OR "close" < "low"
  OR "close" > "high"
  OR "sample_count" < 1;
~~~

`prepared_candles` ở đây là **tên CTE/view giả định** đại diện kết quả đã tính, không phải bảng có sẵn. Ý tưởng là kiểm tra **invariants** trước khi map Candlestick; không sao chép nguyên query vào database nếu chưa có view/CTE tương ứng. Nếu high/low âm trong queue depth vốn không thể âm, kiểm tra nguồn đo trước khi render.

### 10.5. Không thay thế OHLC bằng các phép tổng hợp không liên quan

Đoạn query sau **không phải OHLC đúng**:

~~~sql
SELECT
  AVG(depth) AS "open",
  MAX(depth) AS "high",
  MIN(depth) AS "low",
  percentile_cont(0.95) WITHIN GROUP (
    ORDER BY depth
  ) AS "close"
FROM queue_depth_samples;
~~~

Nó tráo **Mean** thành Open và **p95** thành Close. Một phiên bản Candlestick có thể vẫn vẽ được bốn số nhưng hình kể một câu chuyện không có thật. Khi thiếu Open/Close, chọn **Min/Max band**, Time series hoặc bảng thống kê (nếu hỗ trợ) thay vì tự tạo dữ liệu giả.

## 11. Cấu hình Candlestick panel trong Grafana

Các phiên bản Grafana phổ biến có visualization **Candlestick** với các tùy chọn ghép trường OHLC. Tên chính xác của nhóm **Open, High, Low, Close**, màu tăng/giảm, volume và vị trí field mapping có thể thay đổi theo phiên bản/plug-in.

### 11.1. Quy trình tạo panel

1. Trong dashboard, chọn **Add visualization**, gắn data source PostgreSQL (hoặc nguồn thực sự trả OHLC đã tổng hợp).
2. Chạy câu query ở mục 10 với khoảng thời gian bao gồm **các bucket trọn vẹn**. Dùng **Table** hoặc Query Inspector trước để đọc các con số, không bật Candlestick ngay.
3. Xác nhận output có một field thời gian và bốn fields numeric với cùng đơn vị. Không có duplicate time bucket sau khi group.
4. Chọn visualization **Candlestick**.
5. Tìm phần **field mapping** (tự nhận dạng theo tên hoặc manual mapping, tùy version) và gán:
   - Time → `time`
   - Open → `open`
   - High → `high`
   - Low → `low`
   - Close → `close`
6. Kiểm tra trục Y. Với `queue depth`, dùng **count/none**, không dùng milliseconds hay percent. Nếu dùng latency samples đo bằng seconds, chọn seconds hoặc quy đổi tất cả bốn trường cùng một hệ số.
7. Kiểm tra màu **Up/Down**. Với queue depth tăng, màu “tăng” có thể nghĩa hệ thống đang tích hàng và **xấu hơn**, trong khi màu xanh tài chính thường mang ý nghĩa tích cực. Chỉnh màu/ngôn từ khi panel hỗ trợ và giải thích trong description.
8. Nếu panel hỗ trợ **volume** đi kèm, chỉ gán một trường có ý nghĩa, ví dụ `sample_count`, và ghi rõ đây là **số samples**, không phải “số request” hay volume nghiệp vụ.
9. Kiểm tra tooltip cho từng candle: chính xác Open/High/Low/Close, timestamp bucket, số mẫu và trạng thái thiếu dữ liệu.
10. Lưu dashboard, tải lại và kiểm tra các field mappings/overrides vẫn giữ nguyên.

**Không nên suy đoán auto field mapping.** Nếu dữ liệu có các tên `first`, `last`, `min`, `max` thì panel có thể không nhận theo tên mong muốn; sử dụng mapping cụ thể hoặc đổi alias trong SQL, rồi xác minh tooltip.

### 11.2. Số mẫu và “độ tin cậy” của candle

Một số cấu hình cho phép thêm `sample_count` như bảng phụ hay tooltip. Nếu không hỗ trợ, giữ một **Table/Stat** bên cạnh:

~~~text
Candle A:  Open=12 High=18 Low=9 Close=15 | 5 samples
Candle B:  Open=15 High=17 Low=13 Close=14 | 4 samples
~~~

Không giả định candle thứ hai ổn định hơn chỉ vì thân nến ngắn. Nó có thể có ít mẫu hơn, hoặc bỏ lỡ spike do sampling. Nếu source mất dữ liệu, cần ghi trạng thái No data/Partial, không vẽ “candle 0” để che khoảng trống.

### 11.3. Màu up/down không phải alert threshold

Candlestick thường phân biệt **Close ≥ Open** và **Close < Open**, nhưng alert thực sự cần một **điều kiện nghiệp vụ**: ví dụ backlog > 100 items trong hơn 10 phút, hoặc error rate vượt 2%. “Nến xanh” theo quy ước tài chính không có nghĩa hệ thống khỏe; người thiết kế phải giải thích chiều tốt/xấu của metric và dùng alerting riêng nếu cần.

Đối với một metric cần threshold cố định, Time series + threshold line hoặc Stat/Gauge đôi khi truyền đạt cảnh báo tốt hơn, trong khi Candlestick trả lời câu hỏi về biến động trong mỗi cửa sổ.

## 12. Candlestick trong observability: áp dụng được và không áp dụng được

### 12.1. Gauge từ Prometheus: có thể dùng nếu định nghĩa OHLC rõ

Ví dụ Prometheus thu thập `queue_depth` mỗi 15 giây. Bạn có thể muốn OHLC của các **samples đã được scrape** trong mỗi cửa sổ 5 phút. Điều cần làm:

- Lấy các samples có timestamp và giá trị tương ứng; xác định quy tắc cửa sổ.
- Bảo đảm các mẫu cùng `service/queue/pod` theo population bạn muốn xem.
- Tìm first, last, max, min của samples, không nhầm **last sample** với **last value khi panel refresh**.
- Nếu dùng query/transform hỗ trợ range aggregation, kiểm tra đầu ra có **đúng bốn trường cho cùng cửa sổ**, không phải bốn series lấy ở các mốc lệch nhau.
- Ghi rõ High/Low là cực trị **trong các samples quan sát**, không phải mọi giá trị thực trong khoảng liên tục.

Không khẳng định mọi Prometheus data source tự tạo bốn trường OHLC từ một query. Grafana Candlestick chủ yếu cần dữ liệu đã được chuẩn bị đúng shape; khả năng dùng trực tiếp với Prometheus phụ thuộc query, transformations và phiên bản plugin.

### 12.2. Counter từ Prometheus: thường không nên vẽ Candlestick thô

Counter như `http_requests_total` là tổng tích lũy, thường tăng theo thời gian và có thể **reset**. Nếu tạo OHLC trên giá trị counter:

- Close thường lớn hơn hoặc bằng Open khi không reset, khiến đa số nến “tăng”.
- High/Low chủ yếu phản ánh điểm đầu/cuối, **không nói lên** biến động lưu lượng trong từng cửa sổ.
- Counter reset có thể tạo một cây nến giảm mạnh, trông như “lưu lượng giảm đột ngột”, dù thực chất là restart.

Nếu muốn xem lưu lượng, dùng `rate()`/`increase()` theo cửa sổ và vẽ **Time series** hoặc Stat. Nếu vẫn muốn Candlestick trên **rate đã tính**, hãy định nghĩa rõ OHLC của các **rate samples**, cửa sổ tính rate, step và population; không gọi đó là OHLC của request nguyên thủy.

### 12.3. Histogram buckets và p95 không tự là OHLC

Các metric classic histogram của Prometheus như:

~~~promql
http_request_duration_seconds_bucket{le="0.3"}
~~~

là cumulative bucket **counters**, không phải dãy các request durations. Lấy `open/high/low/close` từ bốn bucket boundaries `0.1, 0.3, 1, +Inf` là **sai ngữ nghĩa**: chúng không đại diện các thời điểm đầu, cao nhất, thấp nhất, cuối.

Tương tự, các giá trị **p50, p90, p95, p99** của một cửa sổ không phải OHLC:

- p50 không đồng nghĩa Open.
- p95 không đồng nghĩa High: giá trị max có thể rất cao hơn p95.
- p99 không đồng nghĩa Close.
- Các phân vị được sắp theo **thứ tự giá trị**, không phải theo **thứ tự thời gian**.

Nếu mục tiêu là **phân bố độ trễ**, chọn Histogram/Heatmap. Nếu mục tiêu là **p95 theo thời gian**, dùng Time series. Candlestick chỉ phù hợp khi bốn giá trị đầu-cuối/min-max được định nghĩa từ **cùng một mẫu chuỗi có thời gian**.

### 12.4. Logs Loki: mỗi dòng có thể tạo mẫu nhưng phải thận trọng

Nếu logs JSON ghi `queue_depth` cùng timestamp:

~~~json
{
  "service_name": "checkout",
  "queue_name": "payment-work",
  "queue_depth": 18,
  "observed_at": "2026-12-08T03:03:40Z"
}
~~~

Có thể xem các log là raw observations sau khi parser chuyển `queue_depth` sang số và timestamp được xác minh. Tuy nhiên:

- **Không mặc định** một log = một lần đo đều đặn. Ứng dụng có thể chỉ log khi queue thay đổi, nên High/Low giữa hai log có thể chưa được biết.
- Nếu dùng ingestion time thay event time, thứ tự Open/Close có thể khác.
- Log sampling, duplicate messages hoặc TTL/retention có thể làm mất mẫu.
- LogQL metric queries như `count_over_time()` trả **log count**, không phải OHLC của trường `queue_depth`.
- Khi không có phép biến đổi đáng tin từ log rows sang OHLC trong plugin, hãy xuất raw rows sang một data source/query phù hợp hoặc dùng Time series/Table/Logs thay vì giả định Candlestick hiểu logs trực tiếp.

### 12.5. Traces Tempo: không tự trộn các spans thành nến

Một trace chứa spans lồng nhau, mỗi span có start/end và duration. Nếu câu hỏi là “request nào chậm vì payment?”, dùng **Tempo trace view** và liên kết metrics→logs→traces. OHLC của các span durations không phản ánh thứ tự request (span đồng thời có thể chồng nhau) và có thể bị thiên lệch do **sampling**.

Một ứng dụng có thể tạo dữ liệu OHLC cho **metric đã suy ra từ traces**, nhưng cần xác định mẫu nào được giữ, window theo event time và cách tổng hợp trước khi vẽ. Nếu chỉ muốn phân bố duration của spans, Histogram/Heatmap thường phù hợp hơn.

## 13. Trend và Candlestick trong cùng một hành trình phân tích sự cố

Giả sử service `checkout` có p95 tăng sau rollout. Kỹ sư nghi ngờ bản candidate **không mở rộng hiệu năng tốt theo concurrency** và cũng muốn biết queue depth có lúc tăng vọt trong các cửa sổ 5 phút hay không.

### 13.1. Phía Trend: kiểm tra sức chịu tải

Dữ liệu load test ở mục 3 có:

~~~text
Concurrent users 20: baseline p95 410 ms; candidate p95 650 ms
Concurrent users 40: baseline p95 980 ms; candidate p95 1510 ms
~~~

Sử dụng Trend để kiểm tra **mức tải nào** bắt đầu có chênh lệch lớn. Kết luận ban đầu:

> Khi tăng concurrency theo các mức đã thử, candidate có p95 cao hơn baseline đáng kể tại mức 20 và 40. Cần kiểm chứng bằng nhiều lần chạy, số mẫu và điều kiện tương đương.

Không nói “candidate chậm từ 10:20 sáng” vì X ở đây không phải đồng hồ.

### 13.2. Phía Candlestick: kiểm tra dao động backlog

Dữ liệu raw queue depth được gom OHLC như mục 10. Candlestick cho thấy:

- Nến 10:00 có `Open=12, High=18, Low=9, Close=15`.
- Nến 10:05 có `Open=15, High=17, Low=13, Close=14`.

Ta biết ở nến đầu, **đã có ít nhất một sample bằng 18**, nhưng không biết queue duy trì ở 18 trong bao lâu. Nến thứ hai kết thúc thấp hơn nến đầu, song không chứng minh queue đã hết backlog hay hệ thống đã phục hồi hoàn toàn.

### 13.3. Ghép tín hiệu mà không nhầm quan hệ nhân quả

~~~mermaid
flowchart LR
  A[Trend: p95 tăng mạnh theo concurrency] --> C[Giả thuyết: checkout bão hòa dưới tải]
  B[Candlestick: queue depth có high lớn theo cửa sổ] --> C
  C --> D[Time series: request rate, p95, errors và queue depth theo thời gian]
  D --> E[Loki: logs timeout hoặc hàng đợi]
  E --> F[Tempo: spans cụ thể và dependencies]
  F --> G[Đánh giá giả thuyết và bằng chứng phản bác]
~~~

Các trục của Trend và Candlestick **không thể trực tiếp đồng bộ bằng một mốc X chung**: Trend dùng mức concurrency, Candlestick dùng thời gian. Để liên hệ, phải biết **mỗi lần load test chạy lúc nào** (run ID, start/end), rồi chọn khoảng thời gian tương ứng trên Time series/Candlestick.

Nếu Grafana hỗ trợ **data links** hoặc drilldown từ panel, truyền đúng run ID, service, environment và khoảng thời gian đến Explore/dashboard tiếp theo. Không đưa trace ID vào labels Prometheus có cardinality rất cao chỉ để liên kết từ Trend; sử dụng exemplars hoặc logs/traces phù hợp.

## 14. Kiểm tra kỹ thuật: dữ liệu, thời gian, mappings, overrides

### 14.1. Những gì cần xem trong Query Inspector

| Kiểm tra | Trend | Candlestick |
| --- | --- | --- |
| Field X/Time | Numeric field với ý nghĩa định lượng | Time field có timezone và bucket semantics |
| Số trường Y | Một hoặc nhiều series numeric có unit rõ | Bốn numeric: open/high/low/close |
| Một row nghĩa là gì? | Một mức tải/tham số hoặc một phép tổng hợp của run | Một time bucket của cùng metric/population |
| Dữ liệu trùng | Hai runs cùng X có được phân biệt không? | Có duplicate bucket time/aggregation sai không? |
| Missing | Không có thử nghiệm ở một mức X | Không có sample trong một time bucket |
| Điểm đặc biệt | Outlier, X không đều, 0/âm khi log scale | Open/Close đảo, high<low, samples ít |
| Unit | ms, req/s, bytes, percent đúng scale | Cả OHLC cùng đơn vị |
| Query cost | Query tổng hợp nhiều runs, pivot | Query row_number/group theo nhiều raw samples |
| Data source | Snapshot load test/version/tenant đúng | Event time hay scrape/ingest time đúng |
| Visualization effects | Lines nối các X chưa đo | Màu up/down không phải alert severity |

### 14.2. Kiểm tra transformations

Các phép **Join**, **Merge**, **Organize fields**, **Convert field type**, **Group by** hoặc transformations tương tự có thể thay đổi shape:

- Trend: nếu pivot hai revisions, cần bảo đảm mỗi hàng dùng **cùng concurrency**; không join nhầm theo row index.
- Candlestick: phép Reduce tạo một giá trị Last/Max của toàn dashboard **không thể tự thay thế** bốn OHLC cho từng time bucket.
- Transformations có thể đổi kiểu Time thành string hoặc numeric x thành string; phải kiểm tra data frame **sau transform** nếu panel khác Query Inspector gốc.
- Field overrides có thể đổi màu/axis/units nhưng **không cứu được** query dùng sai cột hoặc sai đại lượng.
- Với multi-value dashboard variable như `service`, query sau nội suy có thể đưa nhiều services vào một population. Nếu Candlestick cần một hàng đợi duy nhất, tránh vô tình gộp nhiều hàng đợi không tương đương.

### 14.3. Dữ liệu không đủ hoặc không có quyền

Các trường hợp `No data` hoặc `403` không chứng minh metric bằng 0. Kiểm tra data source UID, organization, quyền backend, range/retention, field mapping, macro query và labels. Một panel trả trống sau khi đổi loại visualization có thể do **shape đầu vào không tương thích**, trong khi query vẫn trả rows. Hãy tạm chuyển sang Table để đọc dữ liệu gốc.

### 14.4. Không dùng màu sắc như bằng chứng duy nhất

- Candlestick up/down có thể bị chọn màu tài chính “xanh tăng, đỏ giảm” trái ngữ nghĩa queue backlog.
- Trend nhiều series cần legend/unit/tooltip rõ, không dựa hoàn toàn vào hue khi người dùng khó phân biệt màu.
- Khi cần threshold SLO, dùng một panel KPI có threshold/alert độc lập nếu Candlestick không diễn đạt được điều kiện đó rõ ràng.
- Trong dashboard có nhiều người xem, đặt mô tả: “Candlestick dùng queue-depth samples / 5m; high/low là sample extrema, không phải continuous extrema.”

## 15. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Giả thuyết lỗi | Cách sửa/kiểm tra |
| --- | --- | --- |
| Trend có trục X như ngày giờ | Đang dùng Time field hoặc chọn nhầm X | Chọn numeric X và xác minh giá trị trong Inspector |
| Trend nối từ 40 về 5 gây đường gấp sai | Trật thứ tự X hoặc duplicate levels | ORDER BY X, làm rõ run identity, kiểm tra sorted data |
| Trend “tăng mạnh” dù chỉ có hai phép thử | Nội suy thị giác bị coi là quan hệ đo được | Hiển thị points, tăng mức thử và lặp lại experiment |
| Trend nhận `"20"` là text | Numeric X bị parse thành string | Cast/Convert field type, kiểm tra NULL/invalid |
| Trên Trend, p95 và throughput dùng cùng trục | Trộn ms và req/s | Tách panel hoặc cấu hình axis rõ ràng |
| Candlestick không render | Thiếu Time hoặc một trong bốn numeric OHLC | Xem Table, mapping và field types |
| Candlestick báo High < Close | Các trường không từ cùng population hoặc mapping sai | Kiểm tra invariant và SQL aggregation |
| Mọi candle đều tăng đều | Dùng counter tích lũy hoặc lấy MIN làm Open, MAX làm Close | Dùng gauge/raw samples; định nghĩa first/last đúng |
| Nến có thân bằng 0, râu cũng bằng 0 | Có thể chỉ một sample trong window | Kiểm tra sample_count, time bucket width |
| High trong nến thấp hơn spike ở logs | Scrape bỏ lỡ spike; event times/source khác nhau | Kiểm tra sample rate, ingestion và raw events |
| Nến cuối trông đột nhiên khác | Time range cắt partial bucket | Chọn range khớp bucket hoặc đánh dấu partial |
| OHLC queue depth thành giá trị âm | Dữ liệu/parse sai, nhầm đơn vị hoặc metric không phải queue depth | Kiểm tra query/source raw |
| Màu “nến xanh” bị đọc thành OK | Màu chỉ thể hiện Close so với Open | Chỉnh màu/mô tả và kiểm tra KPI threshold riêng |
| Prometheus histogram buckets bị gán OHLC | Nhầm bucket boundaries với bốn mốc theo thời gian | Dùng Histogram/Heatmap và truy vấn histogram hợp lệ |
| Trend/Candlestick lệch Explore | Khác datasource, range, variables hoặc transformations | Khóa bối cảnh và đối chiếu Query Inspector |

## 16. Bài thực hành A — Chọn visualization trước khi cấu hình

Đọc sáu trường hợp, chọn biểu đồ phù hợp và giải thích **trục X, đơn vị Y và population**.

| Tình huống | Dữ liệu được cung cấp |
| --- | --- |
| A1 | Với mỗi mức 1, 5, 10, 20, 40 concurrent users: p95 latency của baseline và candidate |
| A2 | Mỗi 15 giây: số request lỗi/giây trong 2 giờ sau rollout |
| A3 | Với mỗi 5 phút: queue depth đầu, cao nhất, thấp nhất, cuối và số mẫu |
| A4 | 5.000 giá trị request duration riêng lẻ; cần biết số request trong các khoảng ms |
| A5 | Một trace có 12 spans lồng nhau; cần biết database hay payment chậm |
| A6 | Mỗi phút: số dòng log lỗi, cần kiểm tra lúc nào log surge |

**Gợi ý đáp án:** A1 = **Trend** (X concurrency, Y ms); A2 = **Time series** (X time, Y errors/s); A3 = **Candlestick** nếu OHLC thật (X time buckets, Y queue items); A4 = **Histogram** (X duration bins, Y count); A5 = **Tempo trace view** (X span timeline, details); A6 = **Time series/Bar chart** (X time, Y log lines per minute).

Giải thích vì sao A4 không dùng Candlestick: thứ tự các request không phải mục tiêu; cần **phân bố tần suất**, không phải first/last theo thời gian. Và A1 không nên dùng Time series nếu muốn so sánh theo **concurrency** chứ không phải thời điểm thực nghiệm.

## 17. Bài thực hành B — Tự tính Candlestick và nhận diện lỗi

### 17.1. Tập mẫu

~~~text
Bucket 10:00–10:05 UTC:
10:00:10   12
10:01:05   14
10:02:30    9
10:03:40   18
10:04:50   15

Bucket 10:05–10:10 UTC:
10:05:10   15
10:06:00   17
10:07:30   13
10:09:00   14
~~~

**Câu hỏi:**

1. Tính Open, High, Low, Close và sample_count của hai buckets.
2. Cây nến đầu “tăng” hay “giảm”? Điều đó có nhất thiết là tích cực cho queue depth không?
3. Có thể kết luận queue depth **chưa từng vượt 18** trong toàn bộ 5 phút không?
4. Có thể dùng độ dày thân nến để suy ra phần trăm samples nằm gần Open không?
5. Nếu dashboard chọn `10:02–10:08` và query lọc trước khi bucket hóa, các candles còn biểu diễn toàn bucket không?
6. Nếu có hai mẫu tại cùng timestamp, cần thêm điều kiện gì để Open/Close ổn định?

**Đáp án:**

| Time bucket | Open | High | Low | Close | N |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10:00–10:05 | 12 | 18 | 9 | 15 | 5 |
| 10:05–10:10 | 15 | 17 | 13 | 14 | 4 |

Cây nến đầu **tăng** vì Close 15 > Open 12; queue depth tăng có thể là **xấu** nếu backlog không được xử lý. High 18 chỉ là cực trị **đã quan sát trong các samples**, không bảo đảm queue không từng vượt 18 giữa các mẫu. Thân nến không chứa mật độ phân bố của samples. Khoảng `10:02–10:08` tạo **partial buckets** nếu lọc raw trước khi tính OHLC. Với timestamps trùng nhau, dùng một tie-breaker ổn định như `sample_id`.

### 17.2. Câu hỏi nâng cao: counter có phù hợp không?

Giả sử counter `http_requests_total` có các sample `100, 150, 180, 250` trong một cửa sổ. Nếu chuyển thành Candlestick:

~~~text
Open=100, High=250, Low=100, Close=250
~~~

Bạn có thể tưởng service “tăng mạnh” nhưng đó chỉ là tính chất **tích lũy** của counter. Muốn xem lưu lượng trong khoảng, tính `increase()` hoặc `rate()` trước; một Stat/Time series thường phù hợp hơn. Khi counter reset, giá trị giảm có thể do restart, không phải traffic âm.

## 18. Bài thực hành C — Trend từ hai phiên bản và chẩn đoán sự cố

### 18.1. Bài toán

Hai bản checkout được load test:

| Users | Baseline p95 (ms) | Candidate p95 (ms) |
| ---: | ---: | ---: |
| 1 | 120 | 125 |
| 5 | 150 | 155 |
| 10 | 215 | 230 |
| 20 | 410 | 650 |
| 40 | 980 | 1510 |

Thực hiện:

1. Vẽ Trend với X = Concurrent users, hai Y cùng unit milliseconds.
2. Tính **chênh lệch p95** ở 20 và 40 users; giữ kết luận ở mức “các mức đã thử”.
3. Chỉ ra hai điều kiện cần kiểm soát để so sánh baseline/candidate đáng tin.
4. Khi candidate p95 tăng ở X=20, đề xuất hai tín hiệu đi kèm để kiểm chứng nguyên nhân.
5. Cho biết tại sao **không dùng Candlestick** nếu chỉ có p95 ở mỗi mức X.
6. Nếu muốn so sánh phiên bản **theo thời gian rollout**, cần đổi sang biểu đồ nào?

**Gợi ý kết quả:**

- 20 users: candidate `650 - 410 = 240 ms` cao hơn baseline.
- 40 users: candidate `1510 - 980 = 530 ms` cao hơn baseline.
- Các điều kiện cần giữ: cùng hardware/cluster, request mix, dataset, test duration, warm-up, số request và chính sách retry phù hợp.
- Tín hiệu hỗ trợ: CPU/memory/queue depth theo thời gian (Prometheus), logs timeout (Loki), traces chậm (Tempo).
- Candlestick đòi **Open/High/Low/Close theo cửa sổ**, không thể dùng bốn phân vị hay hai bản p95 như bốn trường OHLC.
- Khi câu hỏi chuyển sang **mốc thời gian**, chọn Time series với annotations về rollout.

### 18.2. Mẫu báo cáo ngắn sau khi thực hành

~~~text
Dashboard / panel UID:
Grafana version / data source UID:
Mục tiêu: Trend hay Candlestick? Vì sao?
Data shape gốc (các fields và types):
X field / time bucket / timezone:
Y unit hoặc OHLC unit:
Population và bộ lọc service/namespace/version:
Cách xử lý duplicate X / duplicate timestamps:
Time range, aggregation window, missing/null:
Trend: các mức X đã thử, số runs, sample sizes:
Candlestick: quy tắc Open/Close, High/Low, sample_count:
Query và transformations (sau nội suy variables):
Bằng chứng Inspector / dữ liệu mẫu đối chiếu:
Kết luận, độ tin cậy và giới hạn:
Hướng drilldown sang metrics/logs/traces:
~~~

Không đưa token, cookie, dữ liệu khách hàng, SQL nhạy cảm hoặc ID nội bộ vào báo cáo chia sẻ công khai. Query Inspector, links và logs có thể chứa những thông tin này.

## 19. Checklist khi review và provisioning dashboard

- [ ] Đã ghi câu hỏi dùng biểu đồ: **Y theo numeric X** hay **OHLC theo time window**?
- [ ] Với Trend, field X **thật sự numeric** và có ý nghĩa khoảng cách, không chỉ là code được lưu dạng số.
- [ ] Với Trend, các series Y cùng unit hoặc đã có axis/unit minh bạch; không trộn ms và req/s vô thức.
- [ ] Có số lượng mức tải và số runs đủ cho kết luận; không suy quan hệ nhân quả từ đường nối.
- [ ] Trend X được sắp đúng, duplicate/missing được giải thích và không tự điền 0 cho No data.
- [ ] Với Candlestick, input có **time**, **open**, **high**, **low**, **close** numeric, cùng metric và scope.
- [ ] Open/Close được chọn **đầu/cuối theo timestamp với tie-breaker**, không phải MIN/MAX hay AVG.
- [ ] Low ≤ Open/Close ≤ High; có số mẫu và cách xử lý giá trị thiếu khi cần.
- [ ] Time bucket width và quy tắc `[start,end)` rõ ràng; tránh partial buckets không chủ ý.
- [ ] High/Low là cực trị của **samples đã quan sát**, không giả định đó là giá trị liên tục tuyệt đối.
- [ ] Không dựng Candlestick từ classic histogram bucket labels, p50/p95/p99 hoặc counter tích lũy thô.
- [ ] Màu nến lên/xuống không tự được đọc là “tốt/xấu”; KPI thresholds và alert rules được xét riêng.
- [ ] Query Inspector xác minh Data frame và field mapping; transformations không đánh tráo đơn vị.
- [ ] Variables, environment, data source UID, time range và quyền của người xem đã được kiểm tra.
- [ ] Khi dùng dashboard JSON/provisioning, đã xem đúng **panel model từ phiên bản Grafana mục tiêu**; không coi cấu hình một plugin hoặc version là bất biến.
- [ ] Đã lưu dashboard, mở lại và xác minh cả tooltip, title/units, legend và trạng thái thiếu dữ liệu.
- [ ] Các liên kết đến Explore, logs hoặc traces giữ phạm vi thời gian/định danh phù hợp và không rò rỉ thông tin nhạy cảm.

**Tiêu chí hoàn thành:** người học giải thích được *vì sao* Trend phù hợp với kết quả load test theo concurrency và Candlestick phù hợp với queue depth đã có OHLC; đồng thời chỉ ra được trường hợp cả hai không phù hợp, chọn visualization thay thế và kiểm chứng bằng dữ liệu gốc.

## 20. Tài liệu tham khảo chính thức

Các nguồn này dùng để đối chiếu thuật ngữ, tùy chọn và định dạng dữ liệu. **Hãy kiểm tra theo phiên bản Grafana/plugin đang được triển khai** vì các menu, field mapping và tính năng visualization có thể đổi.

- Grafana — Trend visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/trend/
- Grafana — Candlestick visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/candlestick/
- Grafana — Time series visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/
- Grafana — Histogram visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/histogram/
- Grafana — Heatmap visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/
- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/
- Grafana — Field overrides: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/
- Grafana — PostgreSQL query editor/macros: https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- PostgreSQL — Date/time functions, `date_bin()`: https://www.postgresql.org/docs/current/functions-datetime.html
- PostgreSQL — Window functions: https://www.postgresql.org/docs/current/functions-window.html

Những ví dụ SQL, dữ liệu tải và OHLC trong bài là **dữ liệu minh họa**. Khi áp dụng ở production, cần xác nhận schema, quyền, thời gian, đơn vị, số mẫu và hành vi của visualization trước khi dùng biểu đồ để đưa ra kết luận về sự cố.

