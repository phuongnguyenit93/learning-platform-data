# Dùng XY chart khi cần phân tích quan hệ giữa hai đại lượng

## 1. Mục tiêu bài học và tình huống

Trong chương **Trực quan chuyên biệt** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, nhiều dashboard tập trung vào trục thời gian: request rate biến động ra sao, log lỗi xuất hiện khi nào và traces chậm ở thời điểm nào. Nhưng có những câu hỏi cần đặt **hai đại lượng cạnh nhau** thay vì đặt một đại lượng theo thời gian:

- Khi **lưu lượng request/giây tăng**, độ trễ **p95** có tăng theo không?
- Những service có **CPU sử dụng cao** có đồng thời có **error rate cao** không?
- Các endpoint nhiều request có nhất thiết là các endpoint chậm nhất không?
- Có service nào **ít lưu lượng nhưng rất chậm**, cần điều tra riêng?

Trong Grafana, **XY chart** giúp vẽ quan hệ giữa một trường **X** và một trường **Y** từ dữ liệu có cấu trúc phù hợp. Ở dạng thường gặp là **scatter plot**, mỗi điểm đại diện một đối tượng hoặc một quan sát. Điểm càng sang phải nghĩa X càng lớn; điểm càng lên trên nghĩa Y càng lớn. Điều đó cho phép nhận ra xu hướng, các cụm và **điểm ngoại lệ** mà hai panel Time series riêng biệt khó cho thấy ngay.

Sau bài, người học có thể:

1. Phân biệt **XY chart**, **Time series**, **Heatmap**, **Histogram** và **Table**; chọn XY chart khi câu hỏi là **quan hệ giữa hai biến**.
2. Thiết kế dữ liệu sao cho mỗi hàng có cặp X–Y được **ghép theo đúng khóa và cùng ngữ cảnh đo**.
3. Tạo một XY chart từ bảng SQL hoặc từ hai truy vấn Prometheus đã tổng hợp, ghép theo nhãn chung.
4. Thiết lập trường X/Y, chế độ points/lines, đơn vị, min/max, scale, tooltip và chú giải; hiểu các giới hạn phiên bản/plugin.
5. Phát hiện lỗi do ghép sai thời gian, khác dân số quan sát, khác đơn vị, thiếu dữ liệu, số mẫu thấp hoặc cardinality quá cao.
6. Dùng mối quan hệ quan sát được để mở Explore, logs của Loki, traces của Tempo hoặc panel thời gian nhằm **kiểm chứng giả thuyết**, không nhầm tương quan với nguyên nhân.

**Tình huống xuyên suốt:** đội on-call theo dõi `checkout` và các service liên quan. Một số service có lưu lượng lớn nhưng vẫn nhanh; một service khác ít request nhưng có p95 latency cao. Thay vì chỉ sắp xếp theo latency hoặc traffic, ta muốn **mỗi service là một điểm** với **X = requests/giây** và **Y = p95 latency (ms)**.

> **Điều kiện:** bài sử dụng metric, label và bảng ví dụ. Để chạy trên hệ thống thật, Grafana phải có data source tương thích, quyền truy vấn và dữ liệu đã được instrument/ingest. Những bước SQL, PromQL và UI có thể cần điều chỉnh theo schema, phiên bản Grafana và plugin đang dùng. Không có dữ liệu tại backend thì XY chart không tự sinh ra quan sát.

## 2. XY chart trả lời loại câu hỏi nào?

### 2.1. Khác biệt với Time series

**Time series** thường biểu diễn **X = thời gian**, **Y = một đại lượng**, giúp trả lời “khi nào?”, “tăng trong bao lâu?”. **XY chart** cho phép đặt X là **một đại lượng tùy chọn**, như request rate, CPU%, request count hoặc số kết nối; Y là đại lượng khác như latency, error rate hoặc số lỗi.

| Câu hỏi | Visualization phù hợp | Vì sao |
|---|---|---|
| p95 latency tăng lúc 14:10 hay 14:20? | **Time series** | Cần quan sát theo trục thời gian |
| Service có request rate cao thường có p95 cao không? | **XY chart (points)** | Trục X và Y đều là chỉ số, mỗi điểm là service |
| Phân bố latency theo bucket qua thời gian thay đổi thế nào? | **Heatmap** | Mỗi ô là thời gian × dải latency, màu thể hiện số lượng |
| Latency của từng request phân bố nhiều ở khoảng nào? | **Histogram** | Cần tần suất theo dải giá trị |
| Service nào có p95 cao nhất, kèm chính xác giá trị và nhãn? | **Table/Bar gauge** | Cần bảng xếp hạng và đọc số rõ |
| Trạng thái Ready/NotReady kéo dài bao lâu? | **State timeline** | Dữ liệu là trạng thái rời rạc, không phải hai biến số |

**XY chart không mặc nhiên biểu diễn thời gian trên trục X.** Nếu dữ liệu mang nhiều timestamp, cần quyết định mỗi điểm là một **snapshot tại một mốc**, một **bucket thời gian**, hay một **service trong khoảng đã chọn**. Thiếu quyết định này, một biểu đồ có thể trộn nhiều thời điểm thành đám mây khó diễn giải.

### 2.2. Một điểm cần được định nghĩa rõ

Ví dụ dữ liệu đã được tổng hợp trong cùng một khoảng quan sát:

| service | requests_per_second | p95_latency_ms | request_samples |
|---|---:|---:|---:|
| catalog | 310 | 140 | 18.600 |
| checkout | 185 | 420 | 11.100 |
| payments | 62 | 610 | 3.720 |
| profile | 44 | 220 | 2.640 |
| search | 390 | 175 | 23.400 |

**Đây là dữ liệu minh họa**, không phải metric của một hệ thống đang chạy. Nếu mỗi hàng đại diện một service trong cùng thời điểm và cửa sổ:

- `catalog`: điểm **(310 req/s, 140 ms)**.
- `checkout`: điểm **(185 req/s, 420 ms)**.
- `payments`: điểm **(62 req/s, 610 ms)**.
- `search`: điểm **(390 req/s, 175 ms)**.

Một kết luận hợp lệ là: **trong bộ dữ liệu ví dụ**, `payments` có p95 cao dù request rate thấp. Chưa thể kết luận “lưu lượng thấp làm payments chậm” hoặc “search luôn nhanh” từ một snapshot.

### 2.3. Đọc bốn vùng của biểu đồ

Giả sử một nhóm vận hành **đã chọn** đường tham chiếu **X = 200 req/s** và **Y = 300 ms** để chia không gian:

| Vùng | Cách đọc | Hướng kiểm tra |
|---|---|---|
| X thấp, Y thấp | Ít traffic, độ trễ thấp | Có thể bình thường; vẫn xem error rate và số mẫu |
| X cao, Y thấp | Traffic cao, độ trễ thấp | Có dấu hiệu xử lý tốt ở thời điểm quan sát |
| X thấp, Y cao | Ít traffic nhưng chậm | Xem cold start, dependency, sample count, outliers |
| X cao, Y cao | Traffic cao và chậm | Nghi load saturation; cần kiểm tra CPU, queue, error rate, tracing |

Ngưỡng **200 req/s** và **300 ms** chỉ là ví dụ để luyện đọc, **không phải SLO phổ quát**. Một service xử lý batch và một gateway HTTP có đặc trưng tải khác nhau; không thể dùng một ngưỡng cho mọi service nếu chưa thống nhất mục tiêu.

## 3. Dữ liệu XY đúng phải có cặp X–Y đúng đối tượng

### 3.1. Một hàng, một cặp giá trị

Dạng dữ liệu dễ dùng nhất trong Grafana là một **data frame dạng bảng**, chứa hai field **numeric** làm X và Y, thêm các field khác để phân biệt đối tượng:

~~~text
service    requests_per_second    p95_latency_ms    environment
catalog    310                    140               prod
checkout   185                    420               prod
payments   62                     610               prod
~~~

Ở đây, mỗi hàng cần **cùng population và khoảng tính**. Không được lấy `requests_per_second` của `checkout` ở production nhưng ghép với `p95_latency_ms` của `checkout` ở staging rồi gọi đây là quan hệ tải–độ trễ của một hệ thống.

### 3.2. Khóa ghép quan trọng hơn thứ tự hàng

Giả sử hai query trả về dữ liệu riêng:

| Query A: traffic |  | Query B: latency |  |
|---|---:|---|---:|
| service | req/s | service | p95 ms |
| checkout | 185 | catalog | 140 |
| catalog | 310 | payments | 610 |
| payments | 62 | checkout | 420 |

Nếu ghép **theo vị trí hàng**, ta sẽ tạo những điểm sai: `checkout=(185,140)`, `catalog=(310,610)`, v.v. Phải ghép **theo khóa `service`**, sau khi xác minh cả hai nguồn có cùng môi trường/tenant và khoảng thời gian.

Kết quả đúng:

~~~text
catalog   -> (310, 140)
checkout  -> (185, 420)
payments  -> (62, 610)
~~~

Nếu dữ liệu còn phân theo namespace, cluster hoặc tenant, khóa ghép thường phải là **(environment, cluster, namespace, service)**, không chỉ `service`. Hai service trùng tên ở hai namespace **không** phải một đối tượng.

### 3.3. Cùng thời điểm hay cùng khoảng tính?

Một quan hệ có thể được khảo sát theo nhiều định nghĩa:

1. **Snapshot theo service:** X là request rate 5 phút gần nhất, Y là p95 latency 5 phút gần nhất, mỗi service một điểm.
2. **Các snapshot theo thời gian của một service:** tại từng mốc phút, X là request rate 5 phút và Y là p95 5 phút; mỗi phút một điểm. Khi đó điểm có thể tạo thành đường đi trong không gian X–Y.
3. **Các giai đoạn triển khai:** mỗi điểm là một phiên bản/release với traffic trung bình và latency p95 trong giai đoạn tương ứng.

Ba cách này trả lời **ba câu hỏi khác nhau**. Không nên trộn một snapshot theo service với một dãy snapshot theo phút trong cùng tập điểm mà không phân biệt series/nhãn.

### 3.4. Không tự nội suy giá trị thiếu thành 0

Nếu backend chưa có histogram của `payments`, field p95 có thể là **null**. Điểm `(62, 0)` sẽ khiến người đọc tưởng service xử lý tức thì, dù thực ra **không có phép đo latency**. Khi lọc/gộp, phải phân biệt:

- **0 hợp lệ:** ví dụ request count = 0 trong cửa sổ thật sự được quan sát.
- **Null/No data:** không có phép đo hoặc không truy vấn được.
- **NaN/Inf:** phép tính không xác định, ví dụ mẫu số bằng 0.
- **Stale:** giá trị cuối cũ không còn phản ánh tình trạng hiện tại.

Với XY chart, tốt hơn là **không vẽ điểm chưa có đủ hai tọa độ** và hiển thị số lượng đối tượng bị loại trong ghi chú/query check, thay vì ép chúng về gốc tọa độ.

## 4. Chuẩn bị Grafana và chọn nguồn dữ liệu

1. Đăng nhập Grafana bằng tài khoản có quyền truy vấn và sửa dashboard lab.
2. Kiểm tra **Connections → Data sources**, chọn data source đúng backend/tenant.
3. Dùng **Explore** chạy query X và query Y riêng, xem tên field, labels, đơn vị và thời gian của từng kết quả.
4. Chọn **một time range chung**; ưu tiên khoảng tuyệt đối UTC khi tái hiện sự cố lịch sử.
5. Tạo dashboard lab và thêm visualization **XY chart**. Tên menu có thể khác tùy phiên bản; trong một số bản phát hành, kiểu visualization hoặc tính năng có thể bị giới hạn bởi phiên bản/plugin.

**Cách đi ít lỗi nhất:** nếu có backend SQL, hãy tạo **một query trả một bảng có hai cột numeric X và Y**. Nếu dùng Prometheus trả hai tập instant vectors, cần chuẩn bị bước chuyển labels thành cột và join đúng khóa.

**Không dùng “Save & test” làm bằng chứng dữ liệu đã đúng.** Nó chủ yếu cho thấy kết nối hoạt động; cần kiểm tra query X/Y trong Explore và giá trị cuối ở XY chart.

## 5. Cách 1: Một truy vấn SQL trả cặp số X–Y

Giả sử data source PostgreSQL có bảng sự kiện **minh họa** sau:

~~~sql
-- Dữ liệu nguồn giả định:
-- request_events(
--   event_id bigint,
--   observed_at timestamptz,
--   environment text,
--   service text,
--   status_code integer,
--   duration_ms double precision
-- )
~~~

Ta muốn một điểm mỗi service trong **cùng time range**. Chọn:

- **X:** số request đã ghi nhận trong khoảng chọn.
- **Y:** phân vị p95 duration (ms) trong cùng khoảng.
- **Thông tin phụ:** số sample và HTTP 5xx %.

~~~sql
SELECT
  service,
  COUNT(*)::double precision AS requests_in_range,
  percentile_cont(0.95) WITHIN GROUP (
    ORDER BY duration_ms
  )::double precision AS p95_latency_ms,
  COUNT(*)::bigint AS request_samples,
  (
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0)
  )::double precision AS http_5xx_pct
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
  AND duration_ms IS NOT NULL
GROUP BY service
HAVING COUNT(*) >= 30
ORDER BY requests_in_range DESC, service ASC;
~~~

**Giải thích:**

1. `$__timeFilter(observed_at)` là macro của **Grafana PostgreSQL data source**, được thay bằng điều kiện khoảng thời gian. Câu query không chạy nguyên văn trong psql nếu chưa thay macro.
2. `COUNT(*)` là **số request trong toàn time range được chọn**, **không phải requests/giây**. Vì vậy trục X phải ghi `Requests in selected time range` hoặc thay phép tính nếu thật sự muốn rate.
3. `percentile_cont(0.95)` tính p95 trên **các duration trong tập events đã lọc**, khi đủ dữ liệu; đơn vị **ms** theo giả định của cột.
4. `HAVING COUNT(*) >= 30` loại service quá ít mẫu theo quy ước học tập để giảm điểm dễ gây nhiễu; mức 30 **không bảo đảm** p95 ổn định về thống kê và không phải ngưỡng chung cho production.
5. `http_5xx_pct` được tính trên **các hàng còn lại sau điều kiện `duration_ms IS NOT NULL`**; nếu request không có duration bị bỏ qua, tỷ lệ lỗi này có thể khác tỷ lệ lỗi trên toàn bộ traffic. Phải ghi rõ mẫu số trong báo cáo.
6. `ORDER BY` chỉ sắp hàng của kết quả; **XY chart không dùng số thứ tự hàng làm tọa độ X**.

### 5.1. Điều chỉnh query nếu muốn X là req/s

Một cách khái niệm là:

\[
\text{requests/second} = \frac{\text{số request trong khoảng}}{\text{độ dài khoảng (giây)}}.
\]

Với khoảng tuyệt đối 10 phút, X = 600 requests nghĩa khoảng **1 req/s**. Đừng chia `COUNT(*)` cho thời gian từ event đầu tới event cuối nếu việc phát sinh event rời rạc/gaps làm độ dài ấy không đại diện toàn khoảng yêu cầu. Hãy sử dụng **hai mốc thời gian thật của dashboard** đã được plugin nội suy đúng kiểu/đơn vị, hoặc một query/recording rule backend hỗ trợ rate trực tiếp.

Trong bài thực hành SQL, ta **giữ X = requests_in_range** để có query rõ ràng và không phụ thuộc công thức macro khác phiên bản. Khi so các service, chúng phải cùng **time range**; khi so hai dashboard khác độ dài khoảng, không so trực tiếp số requests trong hai kỳ nếu chưa chuẩn hóa.

### 5.2. Kiểm tra trước khi vẽ

Trước khi chuyển sang XY chart, hiển thị query trên như **Table** và kiểm tra:

- Mỗi service đúng **một hàng**, không bị trộn environment.
- `requests_in_range` và `p95_latency_ms` đều có kiểu **Number**, không phải chuỗi `"420 ms"` hoặc `"100 req"`.
- Không có giá trị p95 âm hoặc ngoài miền có ý nghĩa, không có null/NaN.
- `service` đủ phân biệt điểm, nếu cùng tên service ở nhiều cluster thì bổ sung khóa.
- Tổng số hàng và điều kiện `HAVING` có phù hợp mục đích phân tích không.

Khi dữ liệu dạng bảng đúng, việc cấu hình XY chart sẽ đơn giản hơn nhiều so với cố sửa cặp dữ liệu sai bằng màu sắc hoặc trục.

## 6. Cách 2: Dùng Prometheus để tạo hai đại lượng

Trong hệ observability, một lựa chọn phổ biến hơn SQL là hai biểu thức PromQL đánh giá tại **cùng thời điểm**. Chúng có thể trả về các instant vectors được gắn cùng nhãn service.

### 6.1. Query A — Request rate theo service

~~~promql
sum by (service) (
  rate(
    http_requests_total{environment="prod"}[5m]
  )
)
~~~

Kết quả: **request/giây trung bình theo cửa sổ trượt 5 phút**, một series cho mỗi nhãn `service` (nếu metric và label có sẵn). Query thường phù hợp với chế độ **Instant** khi muốn một điểm cho mỗi service tại thời điểm đánh giá.

### 6.2. Query B — p95 latency theo service

Với **classic Prometheus histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{environment="prod"}[5m]
    )
  )
)
~~~

Kết quả: **p95 latency ước lượng tính bằng giây** của từng service, dựa trên buckets/`le` theo cửa sổ 5 phút. Với native histograms hoặc metric có tên khác, cú pháp/khả năng tính có thể khác; ví dụ trên không áp dụng máy móc.

Nếu cần trục Y theo **mili-giây**, đổi query có chủ đích:

~~~promql
1000 *
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{environment="prod"}[5m]
    )
  )
)
~~~

Với query nhân 1000, Y mới có đơn vị **ms**. Không được chỉ đổi chữ “seconds” thành “milliseconds” mà không xác nhận Grafana đang dùng cơ chế định dạng/scale đúng.

### 6.3. Chuyển hai query thành một bảng X–Y

Hai query Prometheus riêng có thể trả frames/series có labels khác nhau. Để dùng XY chart, cần **một data frame hoặc cấu trúc series mapping hợp lệ** có cặp X/Y theo service:

~~~mermaid
flowchart TD
    A[PromQL A: req/s by service] --> C[Instant result + chuyển label service thành field]
    B[PromQL B: p95 ms by service] --> D[Instant result + chuyển label service thành field]
    C --> E[Join by field: service]
    D --> E
    E --> F[Organize fields:<br/>service, requests_per_second, p95_ms]
    F --> G[XY chart<br/>X = req/s, Y = p95 ms]
~~~

Quy trình gợi ý:

1. Trong **Explore**, chạy Query A và Query B độc lập; kiểm tra mỗi service có giá trị và tên nhãn phù hợp.
2. Trong panel editor, tạo hai query, ưu tiên chế độ **Instant** khi mục tiêu là **mỗi service một điểm**.
3. Dùng transformation như **Labels to fields** (hoặc cách chuyển labels phù hợp dữ liệu plugin trả về) để đưa `service` thành cột.
4. Đổi tên trường số của Query A thành `requests_per_second`; Query B thành `p95_ms` để tránh hai cột `Value` trùng nhau.
5. Dùng **Join by field** theo `service`. Nếu hệ thống có nhiều namespace/tenant, cần ghép theo **toàn bộ khóa phù hợp** hoặc tổng hợp hai query về cùng một phạm vi trước.
6. Dùng **Organize fields by name** hoặc transformation phù hợp để giữ X, Y, service và các trường chú giải.
7. Kiểm tra **Table view** của kết quả cuối: mỗi hàng đúng một service và có cả X, Y, không nhân bản hàng.
8. Chọn XY chart, đặt X/Y theo các trường đã chuẩn hóa.

**Lưu ý về transformations:** thứ tự, tên và khả năng nhận các frame của **Join by field**, **Labels to fields**, **Merge**, **Reduce** thay đổi theo cấu trúc dữ liệu và phiên bản Grafana. Không nhất thiết có một chuỗi transform duy nhất chạy trên mọi nguồn. Nếu join làm nhân bản hàng, trả null hàng loạt hoặc báo thiếu trường, **sửa cấu trúc data frame trước**, không che các dòng lỗi bằng bộ lọc tùy tiện.

### 6.4. Điều kiện khiến phép ghép có thể sai

- `service="checkout"` ở metric A thuộc production nhưng ở histogram B thuộc staging.
- Metric request theo `service`, histogram theo `service_name` và hai nhãn không được map nhất quán.
- Một query có nhiều nhãn `instance`/`pod` chưa tổng hợp, dẫn đến nhiều hàng cho một service và **join một–nhiều**.
- Query A ở **Instant** lúc 03:15, Query B ở mốc khác hoặc tính trung bình toàn 1 giờ.
- Một bên dùng `rate[5m]`, bên kia dùng p95 `rate[30m]` mà dashboard không nói rõ.
- Một metric là req/s, metric kia là lỗi tuyệt đối trong cả time range, rồi bị hiểu nhầm là cùng ngữ nghĩa.

Để tránh các lỗi này, xác định **khóa**, **population**, **timestamp** và **window** như một phần của hợp đồng dữ liệu của XY chart.

## 7. Cấu hình XY chart trong Grafana

### 7.1. Chọn trường X/Y và series mapping

1. Vào dashboard lab, chọn **Add visualization → XY chart** (nếu phiên bản có hỗ trợ).
2. Chọn data source/query đã kiểm tra, hoặc kết quả cuối của transformations.
3. Tìm phần cấu hình **X field / Y field** hoặc **Series mapping** theo giao diện đang dùng.
4. Gắn **X** với `requests_per_second` hoặc `requests_in_range` theo query đã chọn.
5. Gắn **Y** với `p95_ms` hoặc trường duration tương ứng.
6. Nếu Grafana hỗ trợ chế độ **Auto** và **Manual** cho mapping, thử Auto khi data frame đơn giản và chuyển sang Manual khi cần chỉ định rõ field, label hoặc nhiều series.
7. Kiểm tra tooltip của từng điểm: **giá trị X/Y phải khớp dữ liệu bảng**, không bị đảo.

Tên và vị trí các tùy chọn phụ thuộc phiên bản Grafana, plugin và số data frames. Điều quan trọng là **các cặp số đã được map đúng**, không phải dùng bằng được một tên nút.

### 7.2. Points hay Lines?

**Points (scatter)** là lựa chọn tự nhiên khi:

- Mỗi điểm là **một service**, route, host hoặc deployment, không có quan hệ thứ tự bắt buộc giữa các đối tượng.
- Muốn đọc **đám mây điểm**, outliers, cụm, độ phân tán và khả năng có tương quan.

**Lines** chỉ nên cân nhắc khi:

- Các điểm có **thứ tự có ý nghĩa**, ví dụ trình tự thời gian của cùng một service được bảo toàn trong dữ liệu.
- Cần trình bày **quỹ đạo theo thời gian** trong không gian X–Y, và UI/plugin thực sự hỗ trợ nối theo đúng thứ tự mong muốn.

**Không nối các service không có thứ tự thành một đường.** Nếu hàng catalog đứng sau checkout chỉ vì tên alphabet, đường nối hai điểm ấy không chứng minh catalog “diễn tiến” từ checkout.

### 7.3. Point size và color

Một số phiên bản XY chart hỗ trợ tùy chỉnh **kích thước điểm**, **màu theo field/series** hoặc thiết lập tương tự. Có thể dùng:

- **Màu theo environment hoặc nhóm service**, nếu plugin có cách mapping và legend rõ.
- **Kích thước theo request_samples** khi muốn điểm có số quan sát lớn nổi bật, nhưng phải ghi rõ `Size = samples`.
- **Highlight/overrides** cho một service cần điều tra, không làm mờ hoàn toàn các đối tượng còn lại.

Nếu trường kích thước là Number có miền rất rộng, cần cân nhắc chuẩn hóa/min–max để điểm lớn không che điểm nhỏ. **Diện tích hình tròn và bán kính** không cùng tỉ lệ; một điểm đường kính gấp đôi có diện tích gấp bốn lần. Không dùng kích thước hình học để khẳng định chênh lệch định lượng nếu thang mapping không rõ.

**Màu và kích thước là chiều thông tin bổ sung**, không thay thế chính xác tọa độ X/Y. Với nhiều nhóm hoặc quá nhiều điểm chồng nhau, giữ palette ít màu, giảm opacity nếu UI hỗ trợ, giới hạn đối tượng bằng query phù hợp hoặc dùng Table để đọc giá trị cụ thể.

### 7.4. Tooltip, legend, data links

Tooltip nên làm rõ **điểm đó là ai**, không chỉ hiện hai số:

~~~text
Service: checkout
X: 185 req/s (5m window)
Y: 420 ms (p95 over same 5m window)
Environment: prod
Observed at: 2026-12-08T03:15:00Z
~~~

Đây là **tooltip mẫu** dùng để minh họa những trường cần truy vết. Plugin có thể hiển thị các field khác nhau tùy data frame/mapping. Nếu không thể hiện tên service trong tooltip, cân nhắc cung cấp series label, field mô tả, legend hoặc một Table liên kết.

Khi hỗ trợ **data links**, có thể dẫn từ service được chọn tới dashboard/Explore tương ứng, mang theo service và time range. Hãy kiểm tra cơ chế nội suy/encode URL, data source UID, tenant và quyền truy cập; không đưa tokens hoặc dữ liệu nhạy cảm vào đường dẫn.

## 8. Đặt đơn vị và trục X/Y đúng

### 8.1. Hai đại lượng có hai đơn vị khác nhau

Trong ví dụ Prometheus:

- **X = requests/sec**, đơn vị tốc độ. X = 200 nghĩa **khoảng 200 request/giây**, không phải 200 requests trong 5 phút.
- **Y = p95 latency (ms)**, đơn vị thời gian. Y = 400 nghĩa khoảng **0,4 giây**, không phải 400 giây.

Nếu query SQL ở mục 5 được dùng nguyên:

- X phải là **requests trong time range được chọn**, **không** ghi requests/sec.
- Y vẫn là p95 ms.

Trong các phiên bản cho phép cấu hình axis units, đặt từng trục phù hợp; nếu không, ghi rõ trong **Axis label, title, description** để tránh mơ hồ. Đừng hy vọng sửa phép tính sai chỉ bằng cách thay nhãn unit.

### 8.2. Linear và logarithmic axes

**Linear scale** là lựa chọn khởi đầu cho cả hai trục khi các giá trị trong một miền không quá rộng. Ví dụ, sự khác biệt `100 → 200 req/s` và `300 → 400 req/s` đều là **+100 req/s**.

**Logarithmic scale** (nếu phiên bản/chart hỗ trợ cho trục tương ứng) có ích khi giá trị trải qua nhiều bậc độ lớn: 1, 10, 100, 1.000 req/s. Nó nhấn tỷ số hơn chênh lệch tuyệt đối. Lúc đó, khoảng từ 10 tới 100 có thể chiếm không gian tương tự từ 100 tới 1.000.

**Cảnh báo:** log scale không xác định tại 0 và số âm. Nếu X hoặc Y có giá trị bằng 0, null hoặc giá trị âm (ví dụ **delta so baseline**), cần kiểm tra cách Grafana/plugin loại/hiển thị điểm trước khi bật trục log. Không thay một giá trị 0 hợp lệ thành 1 chỉ để vẽ được.

### 8.3. Min/max và nguy cơ tạo tương quan giả

Trục tự động có thể phóng đại khoảng cách rất nhỏ:

| Service | Request rate | p95 latency |
|---|---:|---:|
| A | 100 | 290 ms |
| B | 110 | 300 ms |

Nếu Y-axis bắt đầu tại 289 ms, khác biệt 10 ms trông như rất lớn. Với báo cáo cho nhóm nhiều người, hãy xem **giới hạn trục hiện tại**, chọn min/max theo câu hỏi và nói rõ khi dùng trục cắt. Không phải mọi chỉ số đều bắt buộc bắt đầu từ 0, nhưng **phạm vi trục phải minh bạch**.

Để so các biểu đồ theo ngày/môi trường, giữ **cùng trục, cùng đơn vị và cùng định nghĩa query** nếu mục tiêu là so sánh tuyệt đối. Hai chart tự auto-scale độc lập có thể trông gần giống dù giá trị khác xa.

### 8.4. Thresholds và vùng tham chiếu

Một XY chart có thể cần mốc như `p95 = 300 ms` hoặc `req/s = 200`. Nếu visualization hiện tại cho phép threshold/annotation/reference lines theo trục, hãy dùng đúng tính năng hỗ trợ. Nếu không, có thể đặt mốc trong **description**, dùng panel bổ sung hoặc visualization phù hợp, **không bịa một ngưỡng như series dữ liệu thật**.

Ngưỡng 300 ms chỉ là **ví dụ học tập**; production cần dựa trên SLO, loại service và cách đo p95. Ngưỡng màu/tham chiếu trên visualization **không tự tạo Grafana Alerting rule**.

## 9. Quan hệ không đồng nghĩa quan hệ nhân quả

### 9.1. Tương quan dương, âm hoặc không rõ

Trong scatter plot:

- **Xu hướng lên phải:** X tăng thì Y thường tăng trong tập quan sát; gọi là liên hệ/tương quan dương.
- **Xu hướng xuống phải:** X tăng thì Y thường giảm; tương quan âm.
- **Đám mây rời rạc:** không thấy xu hướng đơn giản; có thể có nhiều nhóm hoặc quan hệ phi tuyến.
- **Hai cụm riêng biệt:** có thể do các service/regions/release có đặc điểm khác nhau.
- **Điểm ngoại lệ:** một service khác hẳn nhóm còn lại; cần kiểm tra dữ liệu trước khi kết luận bất thường.

Những hình dạng này **chỉ mô tả các điểm đang hiển thị**. Chúng không tự chứng minh X gây Y. Một thay đổi về traffic và latency có thể cùng xuất hiện do deploy, cold start, thay đổi caching, dependency bị chậm hoặc traffic mix khác.

### 9.2. Vì sao p95 khó so giữa service khác nhau?

- Một service xử lý truy vấn DB phức tạp, service khác phục vụ cache; cùng p95 300 ms có ý nghĩa vận hành khác nhau.
- Request rate của service A có thể đếm **incoming HTTP requests**, còn service B đếm **RPC attempts** hoặc retries; population khác nhau.
- Histograms có bucket boundaries khác nhau làm sai khác độ chính xác của p95 ước lượng.
- Service chỉ có vài request trong cửa sổ có p95 rất bất ổn.
- Sampling và việc thiếu instrumentation có thể khiến Y không đại diện cho tất cả requests.

Để tăng độ tin cậy, chia nhóm service tương đồng, thêm **sample count** và dùng cùng metric/labels/query windows. XY chart phù hợp **phát hiện điểm cần nghiên cứu**, không phải chấm điểm hiệu năng duy nhất cho mọi loại dịch vụ.

### 9.3. Một hệ số tương quan không nói hết câu chuyện

Nếu có dữ liệu đủ lớn và mục tiêu thống kê rõ, có thể tính **Pearson r** (quan hệ tuyến tính) hoặc **Spearman rho** (quan hệ đơn điệu theo thứ hạng) ngoài Grafana hoặc bằng nguồn/transform phù hợp. Nhưng:

- Một vài điểm ngoại lệ có thể chi phối Pearson r.
- Quan hệ hình chữ U có thể cho r gần 0 dù hai đại lượng liên hệ mạnh theo dạng phi tuyến.
- Nhóm service bị chia theo môi trường có thể tạo xu hướng giả khi gộp.
- **Tương quan không chứng minh nhân quả**, kể cả khi hệ số lớn.

Trong bài này, mục tiêu đầu tiên là **đọc đúng cặp dữ liệu và nhận diện giả thuyết**, chưa phải xây mô hình nhân quả hoặc phân tích hồi quy.

## 10. Dữ liệu theo thời gian: tránh ghép chéo timestamp

Một trường hợp nâng cao là XY chart của **một service qua nhiều thời điểm**, ví dụ mỗi phút có request rate và p95 latency. Giả sử:

| Time (UTC) | Request rate (req/s) | p95 (ms) |
|---|---:|---:|
| 03:00 | 60 | 150 |
| 03:01 | 100 | 180 |
| 03:02 | 220 | 500 |
| 03:03 | 120 | 260 |

Tập điểm là `(60,150)`, `(100,180)`, `(220,500)`, `(120,260)`. Nếu muốn theo dõi **quỹ đạo theo thời gian**, các điểm cần được sắp theo `Time` trước khi kết nối, nếu XY chart hỗ trợ nối trong thứ tự dữ liệu như mong muốn. Vẽ đường nối theo giá trị X tăng dần sẽ làm mất ý nghĩa diễn tiến thời gian.

### 10.1. Join theo thời gian cần cẩn trọng

Nếu hai query Prometheus có **query step** khác nhau (A mỗi phút, B mỗi 30 giây), join exact timestamps có thể bỏ hoặc nhân các điểm. Nếu hai data frames có thời điểm khác nhau vì scrape/evaluation/ingest, ghép “giá trị gần nhất” có thể tạo cặp lệch vài phút và dẫn tới suy luận sai.

Quy trình an toàn:

1. Chọn cùng data source hoặc đảm bảo **đồng hồ và timezone** của các nguồn được chuẩn hóa.
2. Đặt **cùng time range** và **query step/evaluation timestamps** nếu muốn ghép từng điểm.
3. Sử dụng query-side aggregation hoặc transformation có cơ chế join theo thời gian phù hợp; kiểm tra cách nó xử lý timestamps không khớp.
4. Ghi rõ **cửa sổ rate/p95**: cả hai là 5 phút gần nhất hay một bên 30 phút?
5. Dùng Table view để đối chiếu từng cặp thời điểm và giá trị trước khi vẽ.

**Không ghép theo chỉ số dòng** nếu một dãy có 60 mẫu còn dãy kia có 120 mẫu. Cũng không tự điền forward-fill khi chưa biết việc dùng số cũ có làm sai ý nghĩa của quan hệ hay không.

### 10.2. Độ phân giải và số mẫu quan sát

Khi dùng khoảng `Last 7 days`, Grafana có thể tự tăng step để hạn chế số điểm. XY chart có thể bỏ lỡ giai đoạn ngắn p95 tăng. Nếu kết quả khiến bạn ngạc nhiên:

- Thu hẹp time range quanh sự cố.
- So `Min interval`, `Max data points`, query step và cửa sổ `rate[5m]`.
- Kiểm tra retention/downsampling hoặc cardinality limits tại nguồn.
- So kết quả trong **Explore → Table / Time series** để phân biệt thiếu điểm với dữ liệu thực sự không có.

Một đám mây **100 điểm** có thể là 100 service trong một snapshot **hoặc** một service ở 100 timestamps. Phải ghi điều đó trong tiêu đề và description.

## 11. Thực hành xây dựng XY chart đánh giá tải và latency

### 11.1. Điều kiện lab

Chuẩn bị Grafana có khả năng tạo XY chart; một trong hai kiểu nguồn:

- **SQL:** một bảng `request_events` chứa service, timestamp và duration như mục 5.
- **Prometheus:** counter requests và classic histogram latency như mục 6, có các label `service`/`environment` nhất quán.

Không cần truy cập production. Người học có thể sử dụng dữ liệu lab hoặc query SQL được kết nối thực tế; **không giả vờ các số minh họa là dữ liệu đo**. Nếu chỉ có một Prometheus self-scrape không có histogram ứng dụng, có thể nghiên cứu phần chuẩn bị/mapping với nguồn thử phù hợp thay vì khẳng định có p95 của checkout.

### 11.2. Bước 1 — Chốt câu hỏi và phép đo

Ghi định nghĩa:

~~~text
Question: Service nào có load lớn và p95 latency cao?
Population: các service HTTP ở environment=prod (hoặc lab)
Time range: 2026-12-08T03:00:00Z -> 2026-12-08T03:30:00Z
Snapshot method (Prometheus): instant tại cuối khoảng, rate/p95 [5m]
X: requests/second
Y: p95 latency milliseconds
Point identity: service (cần bổ sung cluster/namespace nếu trùng tên)
~~~

Đây là **bộ định nghĩa mẫu**, không khẳng định hệ thống của người học có sự cố lúc thời điểm này. Nếu dùng SQL của mục 5, sửa X thành **request count trong toàn khoảng** và không gọi nó là req/s.

### 11.3. Bước 2 — Kiểm tra X và Y trong Explore

Chạy query A `sum by (service) (rate(...[5m]))` và query B `histogram_quantile(...)` riêng ở mục 6.

Ghi nhận: mỗi query trả bao nhiêu service, có null/NaN không, histogram có `le` đúng không, kết quả `p95` dùng s hay ms. Nếu `up`/scrape thất bại, cần xử lý kết nối/instrumentation trước khi biểu diễn.

### 11.4. Bước 3 — Chuẩn bị Table X–Y

Sử dụng SQL một query hoặc transformations trên hai query instant Prometheus, sau đó xem **Table view**:

| Service | X req/s | Y p95 ms | Có dữ liệu mới? |
|---|---:|---:|---|
| checkout | 185 | 420 | Có |
| payments | 62 | 610 | Có |
| catalog | 310 | 140 | Có |

Các số minh họa giúp hình dung **định dạng kết quả mong đợi**. Kiểm tra không có hàng ghép sai service, tên trường trùng hoặc cặp số ở hai thời điểm khác nhau.

### 11.5. Bước 4 — Chọn visualization và ánh xạ trường

1. Tạo **XY chart** trên dashboard lab.
2. Chọn data frame/table đã chuẩn hóa; chọn **X = requests_per_second**, **Y = p95_ms**.
3. Chọn **Points** thay vì nối Lines, vì mỗi điểm là một service độc lập.
4. Đặt X label `Traffic (requests/sec, 5m)`; Y label `p95 latency (ms, 5m)`.
5. Bắt đầu bằng **Linear** cho hai trục; chỉ thử Log khi có độ chênh nhiều bậc và không có giá trị ≤0 gây vấn đề.
6. Thêm màu/legend/tooltip giúp nhận biết service nếu plugin hỗ trợ, tránh nhồi quá nhiều trường.
7. Đặt tiêu đề `Service load vs p95 latency — snapshot`, ghi time range, backend và giả định trong Description.
8. Lưu dashboard.

### 11.6. Bước 5 — Thử zoom, đối chiếu outlier và drilldown

Chọn điểm `payments` ở vùng **X thấp, Y cao** trong dữ liệu ví dụ. Không vội kết luận:

1. Kiểm tra **số request** và độ mới dữ liệu của service.
2. Mở **Explore → Prometheus** và xem Time series p95, requests/s và error rate theo service.
3. Mở **Explore → Loki** và tìm log ở cùng khoảng UTC, chẳng hạn:

   ~~~logql
   {service_name="payments"} |= "timeout"
   ~~~

4. Nếu logs có `trace_id` và Tempo đã ingest, mở trace tương ứng để đọc spans và dependency chậm; nếu không, có thể dùng TraceQL/search khi backend hỗ trợ.
5. Ghi **giả thuyết có bằng chứng** (ví dụ timeout downstream trùng thời điểm p95 tăng) và những điều chưa đủ dữ liệu để khẳng định.

Không thấy log/traces không chứng minh service bình thường: có thể do logging level, sampling, retention, label sai, quyền backend hoặc không có instrumented tracing.

## 12. XY chart và các liên kết tín hiệu trong observability

Một XY chart chỉ cung cấp **quan hệ trực quan giữa các đại lượng đã tổng hợp**. Muốn trả lời “tại sao một điểm lại nằm ở vị trí đó?”, cần truy ngược:

~~~mermaid
flowchart TD
    A[XY chart: một service<br/>load thấp, p95 cao] --> B[Kiểm tra khóa ghép, units,<br/>time range và sample count]
    B --> C[Explore Prometheus:<br/>p95, RPS, 5xx theo thời gian]
    C --> D[Explore Loki:<br/>logs ERROR / timeout]
    D --> E{Có trace_id hợp lệ?}
    E -->|Có| F[Tempo: tra trace ID]
    E -->|Không| G[Tìm traces theo service/time<br/>nếu Tempo hỗ trợ]
    G --> F
    F --> H[Đối chiếu spans, dependency,<br/>đề xuất nguyên nhân cần kiểm chứng]
~~~

Các tính năng **data links**, **derived fields**, **correlations**, **exemplars** và liên kết từ dashboard sang Explore có thể giúp chuyển ngữ cảnh, nhưng phụ thuộc vào telemetry chứa trace context, đúng data source UID và quyền truy vấn. **XY chart không tự tạo trace**, không thay đổi permissions và không bảo đảm mỗi outlier đều có log/trace đại diện.

**Ví dụ giả thuyết:** khi X tăng, Y cùng tăng, có thể nghi service đang bão hòa CPU, queue hoặc giới hạn kết nối. Muốn kiểm chứng, xem CPU/queue metrics, log timeout và span timing của giai đoạn tương ứng. Có thể p95 tăng vì deployment thay code trong lúc traffic tăng — đây là yếu tố gây nhiễu cần loại trừ.

## 13. Giới hạn, chất lượng dữ liệu và hiệu năng

### 13.1. Cardinality và quá nhiều điểm

Nếu gộp theo `pod`, `route` hay `user_id` mà không giới hạn, query có thể trả hàng nghìn tới hàng triệu điểm. Tập điểm quá dày sẽ chồng lên nhau và làm tốn tài nguyên render, không còn chỉ rõ đối tượng nào cần điều tra.

Giải pháp tùy mục tiêu:

- Group theo service/namespace để giảm số điểm khi phân tích toàn hệ thống.
- Lọc environment, tenant, cluster **ngay tại query backend**.
- Dùng top N một cách có chủ đích; ghi trong title nếu chart chỉ gồm **Top 50**.
- Khi cần xem các điểm dày đặc, cân nhắc **Heatmap/Histogram** hoặc tính density ngoài chart thay vì dùng scatter không phân biệt được.
- Không tự bỏ những service nhỏ nếu mục tiêu là tìm **service ít traffic nhưng chậm**: tiêu chí chọn mẫu sẽ làm bỏ đúng loại outlier cần phát hiện.

### 13.2. Sampling, missingness và thiên lệch

Traces thường có **sampling**; logs có thể được lọc, drop hoặc giới hạn; metrics có thể mất mẫu khi scrape lỗi. Nếu X tính trên **toàn bộ requests** nhưng Y tính trên **chỉ requests được trace sample**, hai đại lượng có populations khác nhau.

Hãy ghi nguồn Y là classic histogram hay duration từ trace sampled. Nếu dùng duration từ logs/traces, phải hiểu tỷ lệ sampling và lý do missing data. Không diễn giải tương quan như đại diện cho toàn hệ thống khi mẫu quan sát đã bị chọn lệch.

### 13.3. Chi phí của joins và transformations

Joining hàng nghìn series trên nhiều labels có thể tăng cardinality hoặc tạo many-to-many rows. Nên:

1. **Aggregrate trước** ở nguồn để mỗi khóa chỉ còn một hàng/series.
2. Lọc môi trường, service và time range ở backend trước khi tải dữ liệu.
3. Dùng transformations để ghép những data frames đã đủ nhỏ và có khóa rõ.
4. Kiểm tra số hàng **trước/sau join** và số lượng giá trị null.
5. Tránh auto-refresh dày với histogram quantile và joins tốn CPU.

Nếu query Prometheus rất đắt, cân nhắc recording rules được quản trị để tính sẵn chỉ số thường dùng; nhưng quyền tạo rule và cách triển khai thuộc quy trình vận hành riêng.

### 13.4. Phân quyền và chia sẻ

Một dashboard có XY chart production không tự bảo đảm mọi Viewer có quyền query các data sources. Data source permissions/RBAC, tenant backend và folder/dashboard permissions đều cần được kiểm tra. Dashboard variables hoặc ẩn field nhạy cảm **không phải ranh giới bảo mật**. Không đưa token, trace IDs có dữ liệu nhạy cảm hoặc URL có secret vào tooltip/data links.

## 14. Chẩn đoán khi XY chart sai hoặc trống

| Dấu hiệu | Khả năng xảy ra | Cách kiểm tra |
|---|---|---|
| XY chart không có điểm dù query A/B đều có kết quả | Hai kết quả chưa thành cặp X–Y trong cùng frame/series mapping | Xem Table view sau transformations, chọn đúng X/Y |
| Đám mây điểm nằm sai vị trí bất ngờ | Ghép theo vị trí hàng thay vì khóa service | Kiểm tra Join by field và đối chiếu với Explore |
| Một service có nhiều điểm dù cần một snapshot | Query là Range hoặc chưa group đúng labels | Chọn Instant/tổng hợp về một hàng mỗi service |
| Một service lặp hàng sau join | Khóa service chưa duy nhất, còn pod/namespace khác nhau | Bổ sung khóa hoặc aggregate trước khi join |
| Y cao gấp 1.000 lần dự kiến | Giây và mili-giây bị nhầm | Đối chiếu metric `_seconds`, nhân 1000 nếu cần và chọn đúng Unit |
| X là 1.200 nhưng được gọi 1.200 req/s | SQL trả request count trong cả khoảng, không phải rate | Đổi nhãn thành requests in selected range hoặc tính rate đúng |
| Nhiều điểm biến mất khi bật Log axis | Giá trị X/Y ≤0 hoặc null không hợp lệ cho log | Kiểm tra raw data, log-scale handling và trục |
| XY chart trông có tương quan rất mạnh chỉ ở 5 service | Mẫu quá nhỏ hoặc bị chọn Top N thiên lệch | Kiểm tra số mẫu, giới hạn query và phân nhóm |
| Không thấy service ít traffic nhưng latency cao | Query đã `topk` theo traffic rồi mới vẽ | Bỏ/đổi tiêu chí topk; phân tích đầy đủ population mong muốn |
| Tooltip không biết điểm thuộc service nào | Field khóa chỉ còn ở nhãn bị mất sau transformation | Giữ service field, mapping/legend hoặc Table kết hợp |
| XY có các điểm từ production và staging ghép chung | Query/filter/join thiếu environment hoặc tenant | Kiểm tra phạm vi và khóa ghép đầy đủ |
| Điểm trùng nhau quá nhiều | Nhiều service có X/Y gần nhau hoặc làm tròn quá sớm | Giữ số gốc, dùng tooltip/point size hoặc chia nhóm |
| Biểu đồ thay hình sau khi đổi time range | Thay sample count, query step, window hoặc aggregation | So query, UTC time range, step và đơn vị |
| Một điểm có Y = 0 nhưng query gốc không có latency | Điền null thành 0 sau join/transform | Giữ missing/loại điểm thiếu, tìm nguyên nhân mất dữ liệu |
| Query A/B có dữ liệu nhưng Viewer xem chart lỗi | Thiếu quyền data source/backend hoặc URL tenant khác | Kiểm tra RBAC, UID, credentials và tenant |

### 14.1. Trình tự kiểm tra bằng Inspect/Query inspector

1. Đọc **X/Y field mapping** của visualization.
2. Mở **Table view** sau transformations và đếm hàng, kiểm tra từng cặp service–X–Y.
3. Xem **Query inspector / Inspect** (tùy phiên bản): biểu thức, request start/end, response fields, số series, thời gian chạy.
4. So X/Y của một service cụ thể với kết quả **Explore** cùng thời điểm và cửa sổ.
5. Kiểm tra **units, axis scale, min/max**, trục có log hay cắt miền không.
6. Tạm tắt transformations không cần trong **lab** để phát hiện bước nào gây nhân đôi/lệch dữ liệu.
7. Chỉ sau đó mới chỉnh màu, tooltip hoặc bố cục.

Không chia sẻ ảnh/query inspector chứa URL nội bộ, credentials hoặc nhãn nhạy cảm ra ngoài phạm vi được phép. Mô tả sự cố có query đã làm sạch và timestamp UTC sẽ hữu ích hơn ảnh scatter không có đơn vị.

## 15. Bài tập áp dụng

### Bài tập A — Chọn visualization

Cho bốn mục tiêu: (1) xem p95 thay đổi theo giờ; (2) xem service traffic lớn có p95 cao không; (3) xem phân bố độ trễ 0–100 ms, 100–500 ms và >500 ms; (4) xem trạng thái pod theo thời gian.

**Gợi ý:** (1) Time series, (2) XY chart, (3) Histogram/Heatmap tùy có cần chiều thời gian hay không, (4) State timeline/Status history.

### Bài tập B — Chọn đúng cặp số

Query A trả:

~~~text
checkout: 150 req/s
catalog:  300 req/s
payments: 75 req/s
~~~

Query B trả theo thứ tự khác:

~~~text
payments: 680 ms
checkout:  360 ms
catalog:   120 ms
~~~

**Hỏi:** viết tọa độ (X,Y) của từng service. Vì sao không được ghép theo vị trí dòng?

**Đáp án:** checkout `(150,360)`; catalog `(300,120)`; payments `(75,680)`. Thứ tự hai query khác nhau; ghép theo vị trí sẽ tạo giá trị cho **sai service**.

### Bài tập C — Đọc outlier và không kết luận nguyên nhân quá sớm

Trong dữ liệu một snapshot, một service có X = 20 req/s và Y = 1.800 ms, trong khi phần lớn service có p95 dưới 300 ms. Nêu ít nhất bốn kiểm tra cần thực hiện trước khi kết luận nó bị quá tải do CPU.

**Gợi ý:** xác minh sample count, histogram buckets và s/ms; time range và scrape health; CPU/queue metrics; logs timeout; Tempo span traces; phân biệt traffic mix và dependency chậm.

### Bài tập D — Hai query có cùng ý nghĩa không?

Query X là `rate(http_requests_total[5m])`, query Y là p95 dựa trên `rate(histogram_bucket[30m])`, cùng đánh giá ở 03:15 UTC.

**Hỏi:** hai query này có bắt buộc sai không? Cần ghi và kiểm chứng điều gì?

**Gợi ý:** không bắt buộc sai nếu phân tích chủ ý các khoảng khác nhau, nhưng không được gọi cả hai là “5 phút hiện tại”. Nếu mục tiêu là mối quan hệ **trong cùng một cửa sổ 5 phút**, phải đổi Y sang `[5m]`. Ghi rõ window ở cả X/Y và kiểm tra data freshness.

### Bài tập E — Đơn vị và trục

Một biểu đồ ghi X = requests/sec nhưng SQL trả `COUNT(*)` trong 30 phút; Y ghi milliseconds nhưng PromQL trả kết quả classic histogram tính theo **seconds**.

**Yêu cầu:** chỉ ra hai lỗi và cách sửa.

**Gợi ý:** đổi X label thành **requests/30 minutes** hoặc chia số request cho đúng độ dài khoảng theo giây. Đổi Y label thành seconds, hoặc nhân query p95 giây với 1000 rồi dùng milliseconds.

### Bài tập F — Vì sao không thấy một service?

Dashboard dùng `topk(10, request_rate)` trước khi ghép với latency; service `payments` có req/s thấp nhưng p95 rất cao và không nằm trong top 10 traffic.

**Hỏi:** được kết luận payments không có latency cao không?

**Gợi ý:** không. Service này **bị loại ngay từ query X**. Bỏ topk hoặc chọn một population phù hợp với mục tiêu tìm outlier; kiểm tra những service thiếu X/Y sau join.

### Bài tập G — Biến thời gian

Một XY chart vẽ **một service qua mỗi phút**, nhưng Query A có step 1 phút, Query B có step 30 giây. Nếu join bằng timestamp và chỉ có một vài điểm khớp, phải làm gì?

**Gợi ý:** đồng bộ time range, query evaluation/step và phạm vi window; kiểm tra join theo time bằng Table view, không ghép các dòng theo vị trí hoặc điền số cũ một cách im lặng.

### Checklist hoàn thành bài

- [ ] Giải thích được vì sao XY chart phù hợp câu hỏi “quan hệ X–Y” hơn Time series.
- [ ] Mỗi điểm có định danh, tọa độ X/Y numeric, cùng population và time/window thích hợp.
- [ ] Dùng được SQL một query trả hai trường số hoặc ghép hai kết quả Prometheus bằng khóa service.
- [ ] Biết chọn Points thay vì Lines khi các điểm không có thứ tự tự nhiên.
- [ ] Ghi đúng đơn vị axes và không nhầm request count với requests/sec hoặc seconds với milliseconds.
- [ ] Nhận biết ảnh hưởng của linear/log scale, min/max, point size và outliers.
- [ ] Phân biệt dữ liệu thiếu với số 0 và kiểm tra số mẫu trước khi tin p95.
- [ ] Không khẳng định quan hệ nhân quả từ một scatter plot.
- [ ] Có thể mở Explore và kiểm chứng một điểm bằng metrics, logs hoặc traces phù hợp.

## 16. Tài liệu tham khảo chính thức

- [Grafana — XY chart visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/xy-chart/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Prometheus — PromQL functions (rate, histogram_quantile)](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).

**Ghi nhớ:** một XY chart hữu ích không chỉ có những điểm đẹp mắt. Mỗi điểm phải là **một cặp giá trị của cùng đối tượng và ngữ cảnh đo**, hai trục phải có **đơn vị và khoảng tính rõ ràng**, cách ghép dữ liệu phải **đúng khóa**, và số điểm được chọn phải đại diện cho câu hỏi nghiên cứu. Dùng XY chart để **phát hiện quan hệ và outliers**, rồi dùng Time series, Explore, Loki và Tempo để kiểm chứng câu chuyện phía sau — không đánh đồng tương quan với nguyên nhân.
