# Phân biệt biểu thức phía server với biến đổi dữ liệu trong panel

> **Chương:** Ghép và tính toán  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Khi thiết kế một bảng sức khỏe dịch vụ, người học có thể tính **tỷ lệ lỗi HTTP 5xx** theo ba cách: viết phép chia trực tiếp trong **PromQL**, kết hợp hai query bằng **Grafana server-side expression**, hoặc ghép hai bảng rồi dùng **panel transformation** để thêm cột tính toán. Ba đường đi có thể cho cùng một con số trên màn hình, nhưng **nơi thực thi, dữ liệu đầu vào, hành vi khi thiếu dữ liệu, chi phí và khả năng dùng cho cảnh báo rất khác nhau**.

Đây là chủ đề dễ nhầm vì cả **Expressions** lẫn **Transformations** đều nằm trong panel editor và đều có thể có các thao tác “Reduce”, “Math” hoặc “Join”. Tuy nhiên, có hai hệ thống tính toán khác nhau: expression engine chạy **trên Grafana server**, còn transformation pipeline xử lý **kết quả để trình bày trong panel**. Không nên hiểu mọi tính toán được cấu hình trong Grafana đều chạy tại Prometheus, hoặc một bảng đã tính ở frontend sẽ tự được Grafana Alerting sử dụng.

Bài này hướng dẫn chọn tầng thực thi, sử dụng **RefID A/B/C**, thực hiện Math–Reduce–Resample, hiểu SQL expressions ở các phiên bản có hỗ trợ, đối chiếu với các transformation như **Join by field**, **Add field from calculation** và **Organize fields**, rồi kiểm tra một bài toán thực tế trước khi đưa vào dashboard/alerting.

**Kết quả học tập:** Người học có thể xác định một phép tính thực hiện tại data source, Grafana server hay panel; xây phép chia số liệu đúng đơn vị; xử lý khớp nhãn và thời điểm; phân biệt thiếu series với số 0; chọn loại phép ghép phù hợp; nhận diện giới hạn alerting, hiệu năng, quyền và provisioning; chứng minh output bằng ví dụ tính tay và Inspect.

## 1. Ba tầng xử lý cần phân biệt

~~~mermaid
flowchart TD
    S["Nguồn: Prometheus / Loki / Tempo / SQL"] --> Q["Query tại data source: PromQL, LogQL, TraceQL, SQL..."]
    Q --> G["Grafana backend nhận kết quả"]
    G --> E["Server-side expressions: Math / Reduce / Resample / SQL"]
    E --> F["Data frames đưa tới panel"]
    F --> T["Panel transformations: Join, Merge, Reduce, Calculate, Filter..."]
    T --> V["Visualization + field overrides + data links"]
    E --> A["Grafana-managed alert rule: evaluation server-side khi được cấu hình riêng"]
~~~

Sơ đồ trên mô tả **đường logic**. Nếu một panel không dùng expressions, dữ liệu từ query đi thẳng tới phần xử lý của panel; nếu một alert rule được cấu hình riêng, nó chạy query/expressions của **rule**, không phụ thuộc việc người dùng có đang mở dashboard hay không.

| Tầng | Chạy ở đâu? | Ví dụ | Đầu ra / mục đích |
|---|---|---|---|
| **Query nguồn** | **Prometheus/Loki/Tempo/SQL backend** theo loại dữ liệu | `sum by (service)(rate(...))` | Chọn/tổng hợp dữ liệu theo ngữ nghĩa của nguồn |
| **Grafana server-side expressions** | **Grafana backend**, sau khi lấy query results | Math `$A / $B`, Reduce, Resample, SQL expression | Tạo kết quả mới từ query/expressions đã có |
| **Panel transformations** | Trong **đường xử lý frontend/panel** trước visualization | Join by field, Add field from calculation, Filter/Organize fields | Đổi cấu trúc, ghép và tính dữ liệu để một panel hiển thị |
| **Visualization/field options** | Phần trình bày panel | Unit, decimals, threshold màu, legend | Giúp người xem đọc đúng kết quả, không thay công thức ở nguồn |

**Điểm quan trọng:** Server-side expression **không phải** PromQL hay một query SQL chạy trên database gốc. Grafana **lấy dữ liệu từ nguồn trước**, sau đó expression engine xử lý trên **máy chủ Grafana**. Vì vậy, nếu Prometheus đã tính được phép chia một cách chính xác, thường nên cân nhắc để Prometheus thực hiện, thay vì chuyển nhiều series sang Grafana chỉ để chia hai cột.

## 2. Vì sao một kết quả giống nhau chưa đủ để coi hai cách tương đương?

Giả sử dashboard cần hiển thị:

~~~text
HTTP 5xx ratio = 5xx requests / all requests
~~~

Với hai con số tại một thời điểm, cả Math expression và Add field from calculation đều có thể tính `3 / 120 = 0,025 = 2,5%`. Nhưng khi dữ liệu gồm:

- **Nhiều service:** checkout, payment, inventory.
- **Nhiều timestamps:** A và B có thể không cùng mốc.
- **Nhiều sources:** lỗi được lưu ở một hệ, tổng lưu lượng ở hệ khác.
- **Dữ liệu thiếu:** một service có tổng requests nhưng không có series 5xx.
- **Một quy tắc cảnh báo:** cần chạy mỗi phút dù không ai mở dashboard.

thì cách tính có thể đưa ra **số hàng khác nhau, series không ghép được, khoảng trống hoặc tỷ lệ sai**.

### Bảng quyết định nhanh

| Nhu cầu | Lựa chọn nên xem trước | Lý do |
|---|---|---|
| Tính tỷ lệ trên **cùng metric Prometheus** | **PromQL tại nguồn** | Prometheus hiểu labels, vector matching, rates và aggregation |
| Kết hợp **hai backend data sources** hỗ trợ expressions | **Server-side expression** | Math/Reduce/Resample chạy tại Grafana backend |
| Dùng SQL-like JOIN giữa kết quả của các queries | **SQL expression** nếu phiên bản/nguồn hỗ trợ | Có JOIN, WHERE, GROUP BY trên data đã trả về |
| Ghép hai bảng để tạo **Table trình bày**, đổi tên/ẩn cột | **Panel transformations** | Hợp với xử lý cấu trúc dữ liệu cho visualization |
| Muốn điều kiện **Grafana-managed alert** chạy độc lập | **Query và server-side expressions của alert rule** | Alert rule được evaluate phía server, không lấy output transformation của panel |
| Cần tính toán lại rất nhiều dữ liệu thường xuyên | **Query/recording rules tại nguồn** | Giảm chuyển dữ liệu và lặp phép tính ở Grafana khi thích hợp |

Một dashboard có thể **kết hợp** các cách: PromQL chuẩn bị số liệu, expression lấy một kết quả so sánh nhẹ, transformation đổi tên và sắp cột. Nhưng mỗi bước cần có lý do và phải giữ được khả năng truy ra dữ liệu gốc.

## 3. Server-side expression là gì?

Grafana gọi những phép tính đặt cùng hàng với query trong **Queries & Expressions** là **expressions**. Mỗi query hoặc expression có **RefID** (thường `A`, `B`, `C`). Một expression tham chiếu kết quả của query/expression khác bằng cú pháp `$A`, `$B` hoặc `${ten refId}` nếu tên có dấu cách.

Ví dụ:

~~~text
Query A: requests_per_second, trả về các series theo service
Query B: errors_per_second, trả về các series theo service
Expression C (Math): $B / $A
Expression D (Math): $C > 0.05
~~~

Với các phép so sánh Math, kết quả logic thường là **0 (false) hoặc 1 (true)** cho những dữ liệu đã được khớp hợp lệ. `$C > 0.05` là phép kiểm tra tỷ lệ lớn hơn 5%, nhưng không đủ để định nghĩa một **alert rule production**: còn cần evaluation interval, pending period, No Data/Error handling và routing phù hợp.

### Các đặc điểm chính

1. **Đánh giá phía server:** Không cần trình duyệt tiếp tục mở, đặc biệt khi expression nằm trong Grafana-managed alert rule được cấu hình.
2. **Tạo output mới:** Expression không chỉnh sửa trực tiếp dữ liệu trong Prometheus/Loki/Tempo; nó dùng query results để sinh kết quả khác.
3. **Phụ thuộc RefID:** Cần có output `A`/`B` để expression tham chiếu. Tắt query nguồn một cách làm mất execution có thể làm expression thất bại.
4. **Có giới hạn input:** Math/Reduce/Resample hướng tới **time series** hoặc **number data** có nhãn; không phải mọi bảng JSON/log/span tùy ý đều hợp lệ.
5. **Khả năng phụ thuộc data source plugin:** Chỉ những **backend data sources** và query formats được expression engine hỗ trợ mới chạy được. Frontend-only Dashboard data source không được giả định tương thích.

### “Tính toán phía server” có hai nghĩa khác nhau

| Cụm từ | Nơi thực thi thực tế |
|---|---|
| `rate()` hoặc `histogram_quantile()` trong **PromQL** | Prometheus hoặc backend Prometheus-compatible |
| `$A + $B` trong **Grafana Math expression** | Grafana server |
| `SELECT ... FROM A JOIN B ...` trong **SQL expression** | Engine SQL expressions của Grafana |
| `SELECT ... FROM metrics_table` ở PostgreSQL query editor | PostgreSQL server |
| **Add field from calculation** trong Transformations | Đường xử lý của panel trước visualization |

Việc cùng dùng chữ “server” **không** có nghĩa mọi phép tính cùng một máy chủ, cùng dữ liệu, cùng giới hạn hoặc có thể dùng thay thế trong alerting.

## 4. Math expression: phép tính giữa số và chuỗi thời gian

**Math** cho phép biểu thức số học, so sánh và logic trên các kết quả đã có. Ví dụ:

~~~text
$A + 1
$A * 100
$B / $A
$C > 0.05
~~~

Nếu `A` và `B` là **number** một giá trị, phép tính giống số học thông thường. Nếu cả hai là **time series**, Math cần **khớp series theo labels và thời điểm**.

### 4.1. Khớp theo labels, không theo thứ tự dòng

Giả sử có kết quả:

| A: total RPS | Giá trị | B: 5xx RPS | Giá trị |
|---|---:|---|---:|
| `{service="checkout"}` | 120 | `{service="checkout"}` | 3 |
| `{service="payment"}` | 40 | `{service="payment"}` | 0.2 |
| `{service="inventory"}` | 0 | Không có series | — |

Math `$B / $A` cho:

| Service | Kết quả từ các cặp khớp | Diễn giải |
|---|---:|---|
| checkout | 3 / 120 = **0.025** | 2,5% |
| payment | 0,2 / 40 = **0.005** | 0,5% |
| inventory | **Không có cặp B hợp lệ** | Không tự suy ra 0% |

Đây là **giá trị minh họa**, không phải kết quả metric mặc định. Việc thiếu series 5xx có thể do chưa từng tạo series `status=5xx` trong cửa sổ, do query/retention hoặc do nhãn sai. Chỉ có thể điền 0 khi **nguồn dữ liệu và định nghĩa phép đo cho phép** kết luận “không có lỗi”, chứ không vì muốn biểu đồ đầy đủ.

### 4.2. Khi labels không giống nhau

Ví dụ `A` có các nhãn `{service="checkout",cluster="stg-a"}` còn `B` chỉ có `{service="checkout"}`. Theo quy tắc expression Math, các series **có thể được ghép khi tập nhãn một bên là tập con của bên kia**; series không có labels có thể ghép rộng với nhiều series. Điều này có thể hữu ích, nhưng cũng dễ khiến phép chia **không đúng phạm vi mong muốn**.

**Quy tắc an toàn:** Trước khi tính tỷ lệ theo service/cluster, đưa cả tử và mẫu về **cùng tập labels có ý nghĩa**, ví dụ `environment, cluster, service`. Đừng tin vào một phép ghép theo subset labels như một cách khẳng định dữ liệu cùng thực thể.

Nếu trong một RefID có các items sở hữu **tập tên labels không đồng nhất** (một series có cluster, series khác không), tài liệu Grafana cảnh báo hành vi ghép có thể **không được định nghĩa rõ**. Hãy chuẩn hóa labels tại query nguồn.

## 5. Trục thời gian: cùng nhãn chưa chắc tính được

Nếu hai series có cùng `service` nhưng timestamps khác nhau, Math giữa hai **time series** có thể chỉ tính ở những mốc **cùng tồn tại**.

Giả sử:

| Time A | Requests/s A | Time B | Errors/s B |
|---|---:|---|---:|
| 10:00:00 | 100 | 10:00:15 | 2 |
| 10:00:30 | 120 | 10:00:45 | 3 |
| 10:01:00 | 140 | 10:01:15 | 4 |

Hai chuỗi đều về checkout, nhưng **không có timestamp trùng nhau**. Expression `$B / $A` không thể tự tạo một tỷ lệ đáng tin bằng cách lấy hàng đầu A chia hàng đầu B.

### Vì sao timestamps khác nhau?

- Hai data sources trả **query steps** khác nhau.
- Hệ thống thu thập/ghi dữ liệu ở những khoảng khác nhau.
- Một query là range, query kia là instant.
- Query có phép resampling/aggregation khác hoặc time range không đồng nhất.
- Series bị mất mẫu trong một số cửa sổ.

**Không nên giải quyết bằng Join by field chỉ dựa vào Time** nếu hai nguồn có mốc khác nhau. Một phép join exact-time có thể bỏ hết hàng, còn việc làm tròn timestamp tùy tiện có thể ghép sai sự kiện.

## 6. Resample expression: căn chỉnh mốc trước khi Math

**Resample** thay các timestamps của series về một khoảng đều để hai kết quả có thể so sánh. Các lựa chọn thường gồm **Resample to**, **Downsample** và **Upsample**.

~~~text
Query A (requests/s) ──→ Resample C (30s) ─┐
                                           ├─→ Math E: $D / $C
Query B (errors/s)   ──→ Resample D (30s) ─┘
~~~

Trong một cấu hình thực tế, cần kiểm tra:

| Tùy chọn | Câu hỏi |
|---|---|
| **Resample to** | Chọn 30s, 1m hay một khoảng khác có phù hợp scrape/query cadence? |
| **Downsample** | Khi nhiều điểm vào cùng cửa sổ, dùng mean/last/sum theo ngữ nghĩa nào? |
| **Upsample: pad** | Mang giá trị cuối cùng về mốc sau có tạo **ảo giác dữ liệu còn mới** không? |
| **Upsample: backfill** | Dùng giá trị tương lai cho mốc trước có gây sai cách đọc sự cố không? |
| **Upsample: fillna** | Dùng NaN ở các cửa sổ trống có giúp phân biệt thiếu dữ liệu không? |

**Resample không phải “khôi phục dữ liệu đã mất”.** Nếu một hệ thống không ingest suốt 10 phút, điền giá trị cuối có thể khiến dashboard trông bình thường. Lựa chọn pad/backfill/fillna phải được giải thích theo tính chất metric.

Đối với metric requests/s và errors/s, phép chia tại từng cửa sổ chỉ có ý nghĩa khi **cả hai rate đại diện cho các khoảng quan sát có thể so sánh**. Không lấy số lỗi trong 5 phút chia RPS tại một giây chỉ vì cùng có timestamp sau resample.

## 7. Reduce expression: một chuỗi thành một số

**Reduce** áp dụng phép tổng hợp theo các điểm **trong một time series**, trả về **một số cho mỗi series** và giữ các labels nhận diện. Những cách Reduce thường gặp: Last, Mean, Min, Max, Sum, Count, Median.

Ví dụ `A` là chuỗi requests/s của checkout:

~~~text
100, 120, 140  requests/s
~~~

Khi đó:

| Phép Reduce | Kết quả | Ý nghĩa |
|---|---:|---|
| **Last** | 140 | Giá trị cuối cùng trong cửa sổ được query |
| **Mean** | 120 | Trung bình của ba điểm rate |
| **Min** | 100 | Giá trị nhỏ nhất |
| **Max** | 140 | Giá trị lớn nhất |
| **Sum** | 360 | Tổng ba **giá trị rate mẫu**, **không phải** 360 requests |
| **Count** | 3 | Ba điểm dữ liệu hợp lệ theo mode đang dùng |

**Bẫy đơn vị:** Sum của ba giá trị requests/second không tự biến thành tổng số requests trong khoảng thời gian. Muốn tính count request trong cửa sổ, chọn cách tính đúng ở **nguồn**, ví dụ `increase()` với counter Prometheus khi phù hợp, thay vì Reduce Sum bừa bãi.

### Reduce trước hay sau Math?

Hai quy trình không tương đương:

~~~text
A, B (hai chuỗi) → Reduce Last của từng chuỗi → Math lỗi/tổng ở điểm cuối
~~~

~~~text
A, B (hai chuỗi cùng timestamp) → Math lỗi/tổng mỗi điểm → Reduce Mean tỷ lệ qua thời gian
~~~

Quy trình 1 trả tỷ lệ ở **mốc cuối**. Quy trình 2 trả **trung bình tỷ lệ theo các bước thời gian**. Cả hai khác **tỷ lệ tổng của tất cả requests** nếu traffic thay đổi mạnh. Ví dụ:

| Khoảng | Errors | Total | Tỷ lệ |
|---|---:|---:|---:|
| A | 2 | 100 | 2% |
| B | 9 | 900 | 1% |
| **Tổng** | **11** | **1000** | **1,1%** |

Trung bình cộng đơn giản của 2% và 1% là **1,5%**, **khác** tỷ lệ tổng **1,1%**. Vì vậy, hãy tính đúng tử/mẫu theo khoảng rồi chia, hoặc dùng query PromQL/recording rules có ngữ nghĩa phù hợp; không cố định phép Reduce theo thói quen.

### Xử lý null, NaN và Inf trong Reduce

Reduce expression có những mode như **Strict**, **Drop Non-Numeric** và **Replace Non-Numeric** để kiểm soát giá trị không phải số hữu hạn.

- **Strict:** Có giá trị null/NaN/Inf thì kết quả Reduce có thể là NaN, giúp lộ vấn đề dữ liệu.
- **Drop Non-Numeric:** Bỏ các điểm không hợp lệ trước khi tính; cần biết số mẫu còn lại.
- **Replace Non-Numeric:** Thay bằng một giá trị xác định; **không mặc định thay bằng 0** nếu thiếu telemetry có ý nghĩa.

Đừng dùng Drop/Replace để “làm dashboard xanh” khi nguồn đang thiếu dữ liệu. Đối với cảnh báo, hành vi **No Data** và **Error** phải được cấu hình riêng trong alert rule.

## 8. SQL expressions: một dạng tính toán phía server khác với SQL query nguồn

Trong các phiên bản Grafana hỗ trợ, **SQL expressions** cho phép xử lý kết quả của những query đã có với cú pháp **tương tự SQL/MySQL**, trên **Grafana backend**. Bạn có thể tham chiếu `A` và `B` như các bảng, dùng SELECT, JOIN, WHERE, GROUP BY, CTE... theo khả năng và giới hạn engine.

**Không nhầm:**

~~~text
SQL query trên PostgreSQL  → chạy tại PostgreSQL
SQL expression "FROM A"    → chạy tại Grafana server, A là kết quả query có RefID A
Panel Join by field       → chạy trong pipeline transformation của panel
~~~

### Ví dụ ghép dữ liệu sau hai query

Giả định hai backend data source queries đã trả bảng cùng phạm vi:

**Query A — tổng requests/second:**

| environment | cluster | service | total_rps |
|---|---|---|---:|
| staging | stg-a | checkout | 120 |
| staging | stg-a | payment | 40 |
| staging | stg-b | inventory | 0 |

**Query B — HTTP 5xx/second:**

| environment | cluster | service | error_rps |
|---|---|---|---:|
| staging | stg-a | checkout | 3 |
| staging | stg-a | payment | 0.2 |

Một SQL expression minh họa:

~~~sql
SELECT
  A.environment,
  A.cluster,
  A.service,
  A.total_rps,
  B.error_rps,
  CASE
    WHEN A.total_rps > 0 AND B.error_rps IS NOT NULL
      THEN B.error_rps / A.total_rps
    ELSE NULL
  END AS error_ratio
FROM A
LEFT JOIN B
  ON A.environment = B.environment
 AND A.cluster = B.cluster
 AND A.service = B.service;
~~~

Kết quả dự kiến:

| service | total_rps | error_rps | error_ratio |
|---|---:|---:|---:|
| checkout | 120 | 3 | 0.025 |
| payment | 40 | 0.2 | 0.005 |
| inventory | 0 | *null* | *null* |

**Bảng và query là minh họa schema**, không phải dữ liệu sẵn có. Phép JOIN phải dùng **đầy đủ khóa nhận diện** `environment + cluster + service`. Join chỉ theo `service` có thể ghép checkout production với checkout staging.

**Vì sao LEFT JOIN?** Ta giữ danh sách service từ query A (tổng traffic), kể cả khi B chưa có series lỗi; nếu dùng INNER JOIN, inventory có thể biến mất khỏi bảng. Tuy nhiên, **B vắng không chứng minh error_rps = 0**. Cần thiết kế thống kê có dữ liệu đầy đủ trước khi coi nó là số 0.

### Điều kiện và giới hạn riêng của SQL expressions

- Phải dùng **backend data sources tương thích**; **Dashboard data source frontend-only** không hỗ trợ.
- Có thể cần format query A/B thành **tables có cột và kiểu xác định**; xem `SELECT * FROM A LIMIT 10` trước khi JOIN.
- Theo tài liệu Grafana hiện hành, SQL expression có các giới hạn riêng (ví dụ **số input/output cells, timeout, độ dài query**); quản trị viên có thể cấu hình chúng. Vì vậy không nên dùng SQL expression để thay một warehouse ETL với hàng triệu bản ghi.
- Trong phiên bản được tài liệu hiện hành mô tả, SQL expression **chỉ tham chiếu các data-source queries**, **không chain từ một SQL expression khác**, và có giới hạn số SQL expressions trong panel/alert. Cần xác minh phiên bản thực tế khi lên kế hoạch nhiều bước.
- SQL expression chạy trên **kết quả đã lấy về**, nên thường không giúp giảm lượng dữ liệu mà Prometheus/PostgreSQL đã phải trả cho Grafana.

**Cách thử an toàn:** Đầu tiên xem output từng query `A`/`B` trong Table; sau đó thử SQL expression `SELECT * FROM A LIMIT 10`; cuối cùng mới thêm LEFT JOIN và phép chia. Điều này giúp tách lỗi hình dạng nguồn khỏi lỗi cú pháp JOIN.

## 9. Panel transformations: ghép và tính để chuẩn bị visualization

Trong tab **Transformations**, Grafana có nhiều phép biến đổi áp dụng theo **thứ tự từ trên xuống**. Mỗi transformation nhận output của bước trước. Những chức năng liên quan bài này:

| Transformation | Vai trò | Khi nên dùng |
|---|---|---|
| **Join by field** | Ghép các bảng/frames theo field khóa | Muốn một hàng cho mỗi service/time hoặc một bảng dữ liệu có khóa |
| **Join by labels** | Ghép series theo labels thành bảng | Nguồn là các time series có nhãn tương thích |
| **Merge series/tables** | Hợp nhất các frames có cấu trúc phù hợp | Cần gộp dữ liệu có các fields tương thích |
| **Add field from calculation** | Thêm field từ phép toán theo rows/fields | Tính error_ratio hoặc difference sau khi có hai cột số cùng row |
| **Reduce** | Rút nhiều điểm thành các giá trị thống kê | Stat, bảng tóm tắt, phép tính sau Reduce |
| **Organize fields by name** | Đổi tên, ẩn, sắp cột | Bảng cần bố cục rõ ràng sau ghép |
| **Filter fields/data by values** | Bỏ trường hoặc hàng | Tập trung dữ liệu trình bày, không phải giảm query nguồn |

### Cấu hình tạo bảng error ratio bằng transformations

1. Query A và B trả dữ liệu cùng thời điểm/định nghĩa, với khóa rõ ràng.
2. **Join by field** theo một khóa duy nhất phù hợp. Nếu khóa thực gồm environment/cluster/service, chuẩn hóa hoặc tạo khóa ghép tại nguồn khi transformation không hỗ trợ điều kiện join nhiều cột như yêu cầu.
3. Đọc output của Join: có đúng **một hàng mỗi thực thể** không? Một service có bị nhân bản do còn labels `instance`, `route`?
4. Thêm **Add field from calculation → Binary operation**, chia field `error_rps` cho `total_rps`.
5. Đặt tên field tính mới `error_ratio`. Chỉ hiển thị kết quả hợp lệ, không tự điền 0 khi mẫu số 0 hoặc không có tử số.
6. **Organize fields** để giữ Service, Total RPS, Error RPS, Error Ratio; dùng field overrides để định dạng `error_ratio` theo **Percent (0.0–1.0)**.
7. Lưu và reload dashboard, đổi time range và service variable để kiểm tra pipeline vẫn đúng.

### Vì sao Join trước Calculation?

~~~mermaid
flowchart TD
    A["Frame A: service + total_rps"] --> J["Join by field: khóa dịch vụ hợp lệ"]
    B["Frame B: service + error_rps"] --> J
    J --> C["Add field from calculation: error_rps / total_rps"]
    C --> O["Organize fields + unit"]
    O --> T["Table panel"]
~~~

Nếu chưa Join, `total_rps` và `error_rps` có thể nằm ở **hai frames khác nhau**, không tồn tại cùng row để Add field from calculation xử lý. Nếu Join tạo nhiều hàng do khóa không duy nhất, phép chia sẽ chạy trên các cặp ghép sai hoặc trùng, dù biểu đồ không báo lỗi.

### Reduce của transformation khác Reduce của expression

Cùng tên **Reduce**, nhưng:

- **Server-side Reduce expression:** là một **RefID** trong Queries & Expressions, tạo number theo series để bước Math/alerting dùng tiếp.
- **Panel Reduce transformation:** là một **bước xử lý data frame** phục vụ panel, có những mode và lựa chọn field riêng, không tự trở thành biểu thức trong alert rule.

Đừng sao chép một phép Reduce từ panel rồi mặc định Grafana Alerting sẽ dùng đúng output đó. Hãy viết hoặc kiểm thử **query/expressions của alert rule** một cách độc lập.

## 10. So sánh ba cách tính cùng một KPI

Giả sử nguồn đã có counter `http_requests_total` với labels `environment`, `cluster`, `service` và `status`, tại môi trường staging.

### Cách A — Tính hoàn toàn trong PromQL (ưu tiên khi dữ liệu cùng nguồn)

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging"
    }[$__rate_interval]
  )
)
~~~

Kết quả là tỷ số **0–1** khi có cả tử số/mẫu số hợp lệ và cùng labels. Prometheus thực hiện vector matching theo bộ nhãn sau aggregation. Muốn dùng cho **cảnh báo**, cần xây một alert rule có cửa sổ tính và thời gian evaluation rõ, không sao chép nguyên biến dashboard `$__rate_interval` vào nơi không hỗ trợ biến đó.

**Lưu ý:** Query 5xx có thể không trả series cho một service không có 5xx trong khoảng. Phép chia trực tiếp có thể **bỏ service ấy khỏi output**. Cách biến thiếu series thành 0 phải được quyết định theo tính đúng của instrumentation và một biểu thức PromQL được kiểm chứng; không nên dùng fallback 0 hàng loạt.

### Cách B — Prometheus A/B và Grafana server-side Math

Query A: **total requests/s** theo environment/cluster/service. Query B: **5xx requests/s** cũng theo đúng bộ nhãn. Sau đó:

~~~text
Expression C — Math: $B / $A
~~~

Nếu A và B trả time series cùng timestamps, có thể lấy tỷ số theo từng điểm. Nếu là hai query trả number/instant phù hợp, C trả number theo từng tập nhãn. Nếu timestamp lệch, dùng **Resample** hoặc thay logic ở nguồn; nếu labels khác, chuẩn hóa aggregation trước.

**Lợi ích:** Có thể kết hợp số liệu từ **hai backend data sources khác nhau** và dùng kết quả trong một Grafana-managed alert rule, với điều kiện loại dữ liệu/nguồn hỗ trợ.

**Chi phí:** Dữ liệu đã được chuyển từ sources tới Grafana trước khi Math; không mặc định nhẹ hơn phép chia ở Prometheus.

### Cách C — Prometheus/SQL A/B và panel transformations

Query A/B trả bảng có cột numeric và khóa service; panel dùng:

~~~text
Join by field → Add field from calculation (Binary operation)
→ Organize fields → Table
~~~

**Lợi ích:** Có thể dựng một bảng tổng quan đẹp, đổi tên cột, giữ thêm owner/version, sắp xếp và hiển thị nhiều số liệu trong một panel.

**Giới hạn:** Output tính trong panel không tự được alerting engine đánh giá theo lịch. Nó phụ thuộc data frames đã nhận; dữ liệu lớn hoặc cần join phức tạp thì nên xử lý ở nguồn hoặc ở SQL expression nếu tương thích.

### Cùng một giá trị nhưng khác ngữ nghĩa nếu chọn thời gian khác

Nếu Math expression lấy **Last** ở A/B rồi chia, trong khi panel transformation tính **Mean** ở từng bảng rồi chia, hai kết quả có thể khác dù cả hai đều hiện tên “Error ratio”. Hãy ghi chính xác:

~~~text
Metric: lỗi 5xx / tổng requests
Scope: environment + cluster + service
Cửa sổ: 5 phút
Tính toán: rate rồi sum theo nhãn, cuối cùng mới chia
Đơn vị: ratio 0..1, hiển thị dưới dạng percent
~~~

Định nghĩa KPI phải nhất quán giữa dashboard, alert rule, runbook và báo cáo sự cố.

## 11. Ghép dữ liệu nhiều nguồn: không dùng một kiểu Join cho mọi bài

**Prometheus** chuyên metrics, **Loki** chuyên logs, **Tempo** chuyên traces. Mặc dù Grafana cho phép hiển thị cùng dashboard, các kết quả **không tự có chung khóa**.

### Ví dụ bài toán hợp lệ

Dashboard cần ghép:

- Prometheus: `service` và error_ratio trong một cửa sổ.
- Một nguồn SQL inventory: `service`, `environment`, `cluster`, `owner`.

Nếu SQL có một hàng mỗi `(environment,cluster,service)`, có thể ghép tại server bằng SQL expression (nếu nguồn/format phù hợp), hoặc ghép trong panel bằng Join. Nhưng nếu inventory còn có nhiều bản version và rows lịch sử, join phải chọn **bản ghi hiện hành** trước, tránh biến một service thành nhiều hàng.

### Khóa ghép phải có phạm vi

| Cách ghép | Rủi ro |
|---|---|
| Chỉ `service` | Checkout ở staging bị ghép với checkout ở production |
| Chỉ `Time` | Các series cùng timestamp nhưng khác service bị ghép sai |
| `environment, cluster, service` | Đúng hơn khi một service có nhiều triển khai khác nhau |
| `trace_id` | Hợp với điều tra một trace, nhưng cần schema/retention/sampling phù hợp |
| `service + minute` | Có thể gom quá thô khi nguồn có cadence khác hoặc cần p95 chính xác |

Không dùng **row number** hay **vị trí trong bảng** để ghép hai query, vì thứ tự/độ dài kết quả có thể thay đổi sau mỗi lần refresh.

### Loki và Tempo không phải nguồn số mặc định cho Math

Một **log line** hoặc một **trace span JSON** chưa phải number/time series hợp lệ cho Math expression. Muốn tính số lỗi hoặc duration phải:

1. Dùng **LogQL metric query** như `count_over_time`/`rate` (khi có ngữ nghĩa phù hợp), hoặc pipeline đã tổng hợp dữ liệu numeric.
2. Với Tempo, dùng **metrics generator / service graph / span metrics** hoặc output query thuộc format số được data source hỗ trợ nếu cần metrics.
3. Kiểm tra labels, time range, units và sampling; đừng coi số dòng log hoặc số traces được lấy mẫu là tổng số requests toàn hệ thống.

Một data link từ panel metric sang Loki/Tempo **không phải phép join dữ liệu**. Nó chỉ chuyển người xem tới nơi điều tra bằng service/time range/trace ID phù hợp, vẫn chịu quy tắc permission, retention và sampling.

## 12. Cảnh báo: vì sao transformation của panel không đủ?

**Grafana-managed alert rule** được đánh giá theo lịch trên **Grafana server** và chạy **queries/expressions của chính rule**. Một bước **Join by field** hoặc **Add field from calculation** nằm trong panel không tự được tái sử dụng làm điều kiện alert.

### Thiết kế một rule có ý nghĩa

Ví dụ giả định: cảnh báo khi **HTTP 5xx ratio > 5%** trong một giai đoạn liên tục.

1. Query nguồn trả số lỗi/tổng requests theo service/cluster trong time window xác định.
2. Nếu dùng expressions, chuẩn hóa các series và tạo **Math `$B / $A`** (B=errors, A=total).
3. Tạo điều kiện `$C > 0.05` hoặc threshold tương ứng theo UI/phiên bản.
4. Chọn **evaluation interval** và **pending period** phù hợp SLO/độ nhạy của hệ thống.
5. Cấu hình **No Data** và **Error** có chủ đích, không ép về 0% rồi coi như Healthy.
6. Xác minh rule có một alert instance cho mỗi bộ labels mong muốn, ví dụ `{environment,cluster,service}`.
7. Kiểm tra notification routing, nhãn/annotations và data links tới dashboard điều tra.

### Những khác biệt quan trọng với dashboard

| Thành phần | Dashboard panel | Grafana-managed alert rule |
|---|---|---|
| Thời gian | Người xem chọn relative/absolute ranges | Rule dùng các **time ranges/evaluation intervals** đã cấu hình |
| Dashboard variables | Thường dùng `$service`, `$__rate_interval` | **Không giả định hỗ trợ dashboard template variables** trong alert queries |
| Transformations | Pipeline cho visualization | **Không lấy pipeline transformations của panel làm output rule** |
| Expressions | Có thể dùng để trình bày | Có thể chạy server-side theo rule |
| No data/error | Panel hiện trống/lỗi tùy UI | Rule có các trạng thái/chính sách **No Data/Error** cần đặt |
| Lịch chạy | Khi dashboard được tải/refresh | Theo evaluation group, không cần phiên trình duyệt |

Khi Grafana cho phép tạo alert rule từ panel, có thể **sao chép một phần query làm điểm khởi đầu**, nhưng **thay đổi sau đó không tự đồng bộ hai chiều** giữa dashboard và alert rule. Cần review cả hai khi sửa công thức KPI.

### Threshold thuộc về dữ liệu hay hiển thị?

- **Threshold màu của panel:** thay cách thể hiện giá trị, không tự kích hoạt alert rule.
- **Math/Threshold expression trong alert rule:** cung cấp điều kiện logic để rule evaluate.
- **PromQL comparison tại nguồn:** có thể tạo điều kiện nhờ ngữ nghĩa Prometheus, nhưng vẫn cần rule evaluation/pending/no-data policies.

Không coi một ô bảng được tô đỏ là bằng chứng Grafana đã gửi cảnh báo.

## 13. Hiệu năng: server-side không tự có nghĩa “nhanh hơn”

Chọn tầng thực thi ảnh hưởng lượng dữ liệu chuyển qua mạng và chi phí xử lý:

~~~text
Data source query  ── data transfer ──>  Grafana server
          └─ server-side expressions ── data transfer ──> browser
                                                 └─ panel transformations ──> visualization
~~~

### Những câu hỏi cần hỏi trước khi chọn

| Câu hỏi | Hệ quả thiết kế |
|---|---|
| Có thể aggregate/filter đúng ngay ở Prometheus/Loki/SQL không? | Thường nên làm tại nguồn để tránh chuyển lượng dữ liệu thừa |
| Dữ liệu gồm vài series hay hàng triệu rows? | Expressions thích hợp **phép xử lý nhẹ**, không phải ETL quy mô lớn |
| Phải phối hợp hai data sources khác nhau? | Server-side expressions/SQL expressions có thể là lựa chọn nếu dữ liệu tương thích |
| Có cần kết quả trong alerting? | Ưu tiên query hoặc expression trong rule, không dựa vào transformation frontend |
| Chỉ cần reorder/rename/format fields? | Transformations/overrides đơn giản và dễ bảo trì |
| Có nhiều người xem dashboard cùng lúc? | Cần đo số requests, bytes, execution duration và refresh rate |
| Cần truy lại dữ liệu raw khi điều tra? | Giữ các nguồn và RefIDs rõ ràng; không che mất sai lệch input |

### Ví dụ tính hiệu năng

Một panel truy vấn **100.000 điểm** từ Prometheus rồi dùng transformation bỏ 99% fields **vẫn có thể phải tải phần lớn dữ liệu đó**. Di chuyển phép chọn series vào PromQL thường có lợi hơn. Đổi từ transformation sang server Math cũng **không đảm bảo** Prometheus gửi ít điểm hơn; cần kiểm tra query gốc và kết quả thực.

Mặt khác, nếu hai nguồn chỉ trả **mỗi nguồn vài con số**, server Math/Reduce có thể rất phù hợp để ghép trước khi gửi output tới panel. Đừng đưa ra khẳng định về mức tăng tốc khi chưa đo.

### Giới hạn và sai số khi resample/reduce

Resample có thể tạo nhiều điểm hơn đầu vào hoặc làm mượt/mất spikes; Reduce có thể che một giai đoạn lỗi ngắn. SQL expressions có giới hạn cell/timeout; panel transformations có chi phí render/nhớ ở client. Khi so tốc độ, cũng phải kiểm tra **kết quả có còn đúng thống kê** không.

## 14. Dữ liệu nhạy cảm, phân quyền và nguồn sự thật

**Không** sử dụng bất kỳ tầng tính toán nào như một phương pháp thay thế cho **access control**:

- Lọc field ở panel không chứng minh backend chưa gửi thông tin nhạy cảm.
- SQL expression hoặc Math tại Grafana server không tự cấp phép để truy vấn một data source ngoài quyền được cấu hình.
- Một panel có data link sang Loki/Tempo không làm người dùng có quyền đọc logs/traces nếu backend chặn.
- Một dashboard variable chỉ cho phép chọn staging **không ngăn** người có quyền query source đọc production từ Explore.
- Đừng đưa token, session ID, raw request chứa PII, hoặc thông tin nhạy cảm vào series labels, log fields, query link và bảng tổng hợp không cần thiết.

Hãy áp dụng **data minimization** tại nguồn, gắn nhãn/tenant đúng mô hình, sử dụng các chính sách truy cập trong Grafana và backend. Những dữ liệu đã được phục vụ cho một query có thể xuất hiện trong network/Inspect hoặc những nơi người dùng được quyền xem, dù một transformation đã ẩn chúng khỏi biểu đồ.

## 15. Quy trình kiểm tra dữ liệu từng tầng

Khi A/B tính ra kết quả sai, đừng sửa tất cả cùng lúc. Dùng một chuỗi kiểm tra có thứ tự:

1. **Nêu công thức KPI:** tử/mẫu là gì, đơn vị, khóa service, cửa sổ thời gian và xử lý mẫu số 0.
2. **Chạy từng query nguồn trong Explore:** xem raw series, labels, timestamps, khoảng lấy mẫu, unit và missing values.
3. **Xác nhận RefIDs:** A/B/C đúng thành phần; kiểm tra output data frame từng query có đúng format Expression yêu cầu không.
4. **Kiểm tra số học bằng tay:** checkout 3/120 = 2,5%; payment 0,2/40 = 0,5%; inventory không đủ dữ liệu để gán tỷ lệ.
5. **Kiểm tra label alignment:** environment, cluster, service; không match nhầm theo subset hoặc mất nhãn khi aggregation.
6. **Kiểm tra timestamp alignment:** các time series có chung mốc không; Resample có làm thay đổi khoảng đo không?
7. **Thử expression từng bước:** xem output C, rồi các Reduce/Resample/SQL nếu có. Đừng thêm ba bước cùng lúc rồi chỉ nhìn panel cuối.
8. **Nếu dùng transformation, mở Debug transformation:** xem **input và output** sau Join, Calculation, Reduce và Filter.
9. **Kiểm tra visualization:** Unit ratio/percent, decimals, legend, No data, field overrides và data links.
10. **Kiểm tra Query inspector:** request/response, query đã nội suy, step và timing nếu được trình chỉnh sửa cung cấp. Không mặc định inspector biểu diễn toàn bộ quá trình server/client bằng một con số.
11. **Kiểm thử với những case biên:** service thiếu errors series, mẫu số 0, nhãn cluster trùng, timestamp lệch, data source lỗi.
12. **Reload và so dashboard/alert rule:** kết quả có giữ đúng? Nếu đã dùng provisioning, cấu hình có được lưu về nguồn quản lý hay không?

### Bảng kiểm trước/sau

| Bước | Dữ liệu cần xem | Sai lệch thường gặp |
|---|---|---|
| Query nguồn A | Labels, total_rps, timestamp | Metric sai tên, thiếu cluster, sai time range |
| Query nguồn B | Labels, error_rps, timestamp | Series 5xx bị thiếu, status label sai |
| Math expression C | Number/time series per labels | Nhãn không ghép, chia 0, timestamp không giao nhau |
| SQL expression | Columns, data types, join keys | JOIN nhân bản hàng, type là string |
| Join transformation | Rows và fields mới | Khóa không duy nhất, mất các service khi inner join |
| Calculation transformation | error_rps / total_rps | Cột không cùng row, sai unit |
| Field options | Percent (0–1), decimals | 0,025 bị hiển thị 0,025% thay vì 2,5% |
| Alert rule | Evaluation, condition, labels | Rule dùng biến dashboard hoặc thiếu No Data policy |

### Table view và Debug khác nhau thế nào?

Trong các phiên bản editor, **Table view** ở vùng preview có thể thể hiện **raw data** và không bao gồm transformations/formatting; nếu muốn xác minh phép biến đổi, dùng **Debug transformation** để nhìn input/output từng bước và xem Table panel/result khi phù hợp. Không coi một bảng preview duy nhất là bằng chứng mọi tầng đã tính đúng.

## 16. Những lỗi thực tế và hướng xử lý

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| `$B / $A` không tạo kết quả | Labels/timestamps không khớp hoặc dữ liệu không phải number/series | Kiểm tra RefIDs, shape, labels, dùng Resample nếu đúng ngữ nghĩa |
| Các service biến mất khỏi tỷ lệ lỗi | Query B không có 5xx series, inner match bỏ cặp | Kiểm tra numerator và zero semantics; đừng tự coi thiếu=0 |
| Một tỷ lệ được tính giữa staging và production | Khóa chỉ có `service`, thiếu environment/cluster | Chuẩn hóa nhãn/join keys đầy đủ |
| Math cho kết quả khác panel Calculate | Reduce/aggregation khác, thời điểm khác | Viết công thức, so input/output và time range |
| Ratio vượt 100% không hợp lý | Đơn vị numerator/denominator khác hoặc queries không cùng population | Chuẩn hóa metrics, method, window và labels |
| Expression có dữ liệu nhưng panel có nhiều đường trùng | Query nguồn A/B vẫn hiện cùng output C | Hide A/B khỏi visualization nhưng giữ execution cho C |
| Sau khi disable A, expression C lỗi | A là đầu vào bắt buộc của C | Bật lại A; phân biệt Hide với Disable |
| SQL expression báo không hỗ trợ data source | Nguồn frontend-only hoặc query format không tương thích | Dùng backend data source/query type được hỗ trợ |
| SQL expression JOIN nhân số hàng | Khóa không duy nhất, dữ liệu inventory nhiều versions | Tổng hợp và chuẩn hóa khóa trước Join |
| SQL expression bị cắt dữ liệu hoặc timeout | Vượt cell/timeout limits | Giảm dữ liệu tại nguồn; kiểm tra limits/diagnostics |
| Resample khiến service trông không mất dữ liệu | Pad/backfill đã lấp khoảng trống | Chọn mode theo ngữ nghĩa, hiển thị freshness/no data |
| Reduce Sum RPS bị hiểu là tổng requests | Cộng các mẫu rate không phải tích phân counter | Dùng increase/rate đúng định nghĩa tại nguồn |
| Panel Table lọc đẹp nhưng alert không nổ | Transformation không thuộc rule evaluation | Tạo/kiểm thử Grafana-managed alert rule riêng |
| Alert query báo biến không hợp lệ | Sao chép dashboard template variables | Dùng time range/lookback cố định và labels/query của rule |
| Browser chậm vì nhiều transformations | Client xử lý nhiều frames/rows | Aggregate/limit tại nguồn hoặc đưa phép tính phù hợp về server |
| Tooltip/field name đổi sau Join/Reduce | Schema và aliases đã thay | Kiểm tra Inspector/Debug; đặt tên field ổn định |
| Trace link không tìm thấy trace | Sampling, TTL, nhãn/ID sai, thiếu quyền | Kiểm tra trace ID và Tempo bằng nguồn thực |
| Dashboard được lưu nhưng sau deploy mất phép tính | Provisioning/IaC ghi đè UI | Sửa cấu hình nguồn, deploy và readback |

**Trình tự gỡ lỗi nên cố định:** xác minh nguồn → RefID/format → matching labels/timestamps → expression output → transformation output → unit/visualization → alert rule → quyền/hiệu năng.

## 17. Thực hành A: tính tỷ lệ lỗi bằng ba đường đi

**Bối cảnh lab:** Đội SRE cần hiển thị tỷ lệ 5xx của checkout và payment tại staging. Có một Prometheus data source đang chạy với metrics tương ứng, hoặc môi trường thực hành có các bảng numeric giống ví dụ. Nếu không có metric `http_requests_total`, sử dụng tên metric/labels hợp lệ đã kiểm chứng thay vì giả định metric tồn tại.

### Pha A — Xác nhận dữ liệu gốc

1. Trong Explore, xác minh counter requests và labels `environment, cluster, service, status`.
2. Chạy query tổng requests/s theo `(environment,cluster,service)`.
3. Chạy query 5xx requests/s với **cùng bộ labels**.
4. Chọn một time range ngắn, ví dụ 15 phút; ghi scrape interval và step của queries trong Inspect nếu cần.
5. Chọn ít nhất hai service có số liệu thật và kiểm tra phép chia bằng tay.

### Pha B — Tính ngay ở Prometheus

6. Dùng công thức PromQL phần 10, kiểm tra metric và labels.
7. Đặt **Unit = Percent (0.0–1.0)** cho panel và ghi giá trị ở một mốc có thể đối chiếu.
8. Thử một service không có chuỗi 5xx hoặc không có traffic; ghi output thật thay vì tự sửa 0.

### Pha C — Tính bằng Grafana expressions

9. Đặt query A = total RPS, B = 5xx RPS.
10. Trong **Queries & Expressions → Add expression**, chọn **Math** cho C với công thức:

~~~text
$B / $A
~~~

11. Xem kết quả C ở đúng time range; kiểm tra labels và timestamps. Nếu khác mốc, tạo hai **Resample expressions** cùng interval rồi dùng Math trên outputs của chúng, ghi rõ downsample/upsample.
12. Thử **Reduce Last** cho A và B, so tỷ lệ tại thời điểm cuối với tỷ lệ từng điểm; giải thích tại sao không tự đồng nhất Reduce Last và Mean.
13. Hide query A/B khỏi visualization khi cần chỉ hiển thị C; **không disable** chúng nếu C còn tham chiếu.

### Pha D — Tính bằng panel transformations

14. Cho A/B trả **Table/Instant values** với khóa nhận diện phù hợp.
15. Dùng **Join by field** hoặc một bước chuẩn hóa đáng tin để đưa total_rps và error_rps về cùng hàng.
16. Thêm **Add field from calculation → Binary operation**, chia error_rps cho total_rps.
17. Dùng **Organize fields** và overrides để trình bày Service, Total RPS, Error RPS, Error Ratio.
18. Đối chiếu các hàng với kết quả ở pha B/C; nếu khác, tìm nguyên nhân ở missing data, time alignment, join keys hoặc phép Reduce.
19. Dùng **Debug transformation** để ghi số rows/columns trước và sau phép ghép và calculation.

### Pha E — Bàn giao

20. Viết một đoạn quyết định: tại sao panel production này nên dùng query nguồn, server expression hay transformation.
21. Lưu dashboard và reload; kiểm tra variables, unit, links và data source permissions.
22. Nếu có provisioning, ghi thay đổi về nguồn cấu hình của môi trường lab theo quy trình tổ chức, không chỉ lưu trong UI.

### Bằng chứng cần nộp

| Bằng chứng | Tiêu chí PASS |
|---|---|
| Định nghĩa chỉ số | Error/total, cùng population và cùng time window |
| Query nguồn | Nhãn đầy đủ, rate trước sum, unit rõ |
| Math expression | RefID A/B/C, kết quả 0–1 theo service |
| Khớp dữ liệu | Không ghép nhầm environment/cluster, timestamps tương thích |
| Reduce/Resample | Nêu rõ vì sao dùng và hiệu ứng lên output |
| Transformation | Join đúng khóa và Add field from calculation đúng cột |
| Kiểm tra cạnh biên | Missing series, null, denominator 0 được xử lý có chủ đích |
| Định dạng | 0,025 được thể hiện đúng là 2,5% |
| Hiệu năng | Nêu phép tính chạy ở tầng nào, có đo/đánh giá nguồn |
| Reload | Panel và cấu hình không biến đổi ngoài dự kiến |

## 18. Thực hành B: thử Grafana-managed alert và SQL expression

### Phần 1 — Alerting

1. Trong Grafana lab có quyền tạo alert, tạo một **Grafana-managed alert rule** với query nguồn được phép.
2. Tạo Math/Reduce tương ứng với KPI; dùng khoảng thời gian/điều kiện rõ, **không dùng dashboard-only variable**.
3. Đặt threshold **5%** (`0.05` nếu ratio là 0–1), evaluation interval và pending period phù hợp với mục đích học.
4. Xác nhận rule evaluation chạy độc lập khi dashboard đóng.
5. Thử tình huống No Data hoặc lỗi data source trong môi trường an toàn; ghi chính sách xử lý.
6. Kiểm tra rằng việc thêm một **panel transformation** mới không tự thay đổi công thức của rule; khi muốn cập nhật, sửa cả nơi cần thiết theo quy trình.

### Phần 2 — SQL expressions (nếu hỗ trợ)

7. Tạo hai backend queries A và B trả bảng có khóa `environment, cluster, service` cùng các số total/error.
8. Add expression → **SQL**, thử `SELECT * FROM A LIMIT 10` và xem schema.
9. Thử SQL JOIN của phần 8, xác nhận số hàng và giá trị error_ratio.
10. Thử một service không có ở query B và giải thích khác biệt LEFT vs INNER JOIN.
11. Xác minh query không vượt giới hạn engine; nếu không có SQL expression trong phiên bản/plugin lab, **ghi rõ giới hạn** và chỉ hoàn thành phần server Math và transformation.

### Câu hỏi tự đánh giá

1. PromQL tính `rate()` chạy ở Prometheus hay Grafana server-side expression engine?
2. Khác biệt cơ bản giữa một Math expression và Add field from calculation là gì?
3. Hai series cùng service nhưng khác timestamp có chia trực tiếp theo vị trí các hàng không?
4. Trong Math expression, labels khớp exact/subset có thể tạo rủi ro gì?
5. Vì sao `$B / $A` không tự coi thiếu series 5xx là tỷ lệ 0%?
6. Một bảng chứa `duration_ms` ở Loki có dùng trực tiếp như time series cho Math expression không?
7. Reduce Last của request rate trả lời câu hỏi nào? Vì sao Reduce Sum không là tổng requests?
8. Resample pad có thể che giấu mất telemetry như thế nào?
9. SQL expression `FROM A` chạy tại database nguồn hay Grafana backend?
10. Vì sao phải xem khóa `environment+cluster+service` trước khi JOIN?
11. Dùng Join transformation rồi Add field from calculation có bảo đảm dữ liệu được tính trong alert rule không?
12. Vì sao dashboard template variables không được sao chép tùy tiện vào alert rule?
13. Chọn Percent (0–1) hay Percent (0–100) khi giá trị nguồn bằng 0.025?
14. Vì sao query trong data source thường tốt hơn server Math khi tính toán nặng trên cùng nguồn?
15. Lúc nào SQL expression là lựa chọn phù hợp hơn panel Join, và cần kiểm tra giới hạn gì?
16. “Ẩn query A” và “vô hiệu hóa query A” có giống nhau khi expression C cần A không?
17. Khi hai dashboard/alert rules cùng tính tỷ lệ lỗi mà khác nhau, nên so bằng chứng nào?
18. Một data link sang Tempo có thay thế phép join giữa metrics và traces hay không?

## 19. Checklist chọn tầng xử lý cho hệ quan sát

1. **Xác định câu hỏi và công thức:** mỗi giá trị đại diện cho đại lượng/đơn vị/tập quan sát nào?
2. **Ưu tiên xử lý đúng tại nguồn:** PromQL, LogQL, TraceQL hoặc SQL backend khi có khả năng.
3. **Chỉ dùng expressions phù hợp input:** backend data source, number/time series cho Math/Reduce/Resample, SQL expressions cho bảng theo mức hỗ trợ.
4. **Đặt RefIDs rõ:** A/B là nguồn, C/D là các phép tính; không disable dependencies khi còn dùng.
5. **Giữ labels nhất quán:** environment, cluster, service, route/instance khi cần; tránh subset match ngoài ý định.
6. **Giữ timestamps/cửa sổ hợp lệ:** Resample không tự khôi phục mẫu, Reduce có thể đổi định nghĩa số.
7. **Ghép theo khóa đáng tin:** không dùng thứ tự hàng hoặc chỉ tên service khi có nhiều environments.
8. **Phân biệt front-end transforms và server expressions:** hai đường xử lý có ngữ nghĩa và phạm vi khác nhau.
9. **Bảo toàn missing data:** null, No data, Inf/NaN và mẫu số 0 không được tự biến thành healthy.
10. **Thiết kế alert rule độc lập:** condition, evaluation, pending, No Data/Error và labels được test riêng.
11. **Đo hiệu năng theo tầng:** bytes/series từ nguồn, thời gian server expressions và client transformations.
12. **Bảo mật ngay tại nguồn:** ẩn field hoặc dashboard variable không thay thế access control.
13. **Debug trước khi trang trí:** raw query → expression output → transformation input/output → unit/visualization.
14. **Giữ tính nhất quán:** dashboard, alert rule, runbook và recording rules dùng cùng định nghĩa metric.
15. **Kiểm thử nâng cấp/provisioning:** phiên bản Grafana, tính năng SQL expressions, types/frames và cấu hình được lưu về nguồn chuẩn.

**Ghi nhớ:** Chọn **biểu thức phía server** khi cần tạo kết quả numeric/time series từ những queries backend đã có, đặc biệt khi muốn dùng logic tương ứng trong Grafana-managed alerting. Chọn **panel transformations** khi mục đích chính là **ghép/chuẩn bị/định dạng dữ liệu cho visualization**, không phải để thiết kế rule chạy tự động. Và nếu phép tính có thể thực hiện **chính xác, tiết kiệm và rõ ràng tại data source**, thường nên đặt nó ở đó. Dù chọn tầng nào, tính đúng của labels, timestamps, đơn vị và dữ liệu thiếu luôn quan trọng hơn việc panel trông có vẻ đúng.

### Tài liệu tham khảo chính thức

- [Grafana — Write expression queries: Math, Reduce, Resample](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/expression-queries/).
- [Grafana — SQL expressions trên Grafana backend](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/sql-expressions/).
- [Grafana — Transform data: Join, calculation, debug và thứ tự transformations](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Queries and conditions for alert rules](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rules/queries-conditions/).
- [Grafana — Link alert rules to panels](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/link-alert-rules-to-panels/).
- [Grafana — Panel editor overview](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-editor-overview/).
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
