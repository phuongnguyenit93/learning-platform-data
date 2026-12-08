# Phân biệt số dòng được trả về với tổng số sự kiện thực tế

> **Chương:** Hiển thị log  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi học tập:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Trong Grafana Explore, người trực ca chọn `{service_name="checkout"}` và thấy **100 dòng log**. Điều đó có nghĩa checkout chỉ phát sinh 100 sự kiện trong khoảng thời gian đã chọn? **Không nhất thiết.** Query có thể chỉ trả về 100 entries do giới hạn số dòng; bộ lọc nội dung có thể loại những dòng không khớp; log có thể chưa được ingest, đã hết retention, nằm ở tenant khác hoặc bị chia thành nhiều dòng cho cùng một sự kiện. Một request cũng có thể sinh nhiều log records, trong khi một log record có thể chứa stack trace nhiều dòng.

Cần phân biệt bốn con số:

1. **Dòng log/entry được trả về:** các bản ghi xuất hiện trong kết quả truy vấn và visualization.
2. **Số dòng/entry được xử lý:** lượng dữ liệu Loki phải đọc/kiểm tra khi chạy query, có thể lớn hơn nhiều số kết quả hiển thị.
3. **Tổng entries khớp query:** số bản ghi phù hợp với selector, pipeline và time range trong phạm vi dữ liệu Loki còn lưu.
4. **Tổng sự kiện nghiệp vụ/request thực tế:** số hoạt động theo định nghĩa nghiệp vụ; không tự đồng nhất với số log lines.

Bài học hướng dẫn kiểm tra **query limit, direction, dedup, LogQL pipeline, count_over_time, rate, time range, step, labels, tenant và retention**. Người học sẽ tính tay một bộ số liệu, đối chiếu Log query với Metric query, kiểm tra thống kê trong Query inspector, rồi quyết định khi nào nên dùng metrics thay vì đếm log lines.

**Kết quả học tập:** Giải thích tại sao Explore chỉ hiển thị một phần log; phân biệt entries trả về với entries khớp; viết LogQL đếm trong cửa sổ xác định; tránh cộng chồng các cửa sổ thời gian; kiểm tra parser/dedup/line limit; không nhầm log lines với unique requests; bàn giao số liệu đếm có phạm vi, công thức, nguồn và giới hạn rõ ràng.

## 1. Năm khái niệm không được dùng thay thế cho nhau

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Log line / log entry** | Một bản ghi log Loki lưu và trả về; thường có timestamp, labels và nội dung line | Một JSON record ghi `payment timeout` |
| **Số entries được trả về** | Số dòng trong response sau query và giới hạn kết quả | Explore hiển thị 100 dòng |
| **Số entries được xử lý** | Dữ liệu Loki phải quét/đánh giá trong quá trình chạy query | Loki xử lý 80.000 lines để tìm 100 dòng khớp |
| **Tổng entries khớp query** | Tổng bản ghi phù hợp với selector/pipeline trong khoảng truy vấn, nếu phép đếm không bị giới hạn | Metric query đếm 4.250 log entries trong 15 phút |
| **Sự kiện nghiệp vụ** | Hoạt động được định nghĩa theo ứng dụng: một request, payment hay lần đăng nhập | 1.000 requests dù có thể tạo 5.000 log entries |

**Một entry không nhất thiết bằng một event.** Một request có thể tạo log bắt đầu, log hoàn tất, log retry và log lỗi. Nếu log multiline chưa được gom đúng, một exception có thể chiếm nhiều entries. Ngược lại, một JSON line có thể mô tả một batch chứa nhiều items.

### Ví dụ nhanh

Giả sử trong 15 phút:

- 4.250 log entries của checkout khớp selector.
- Grafana Explore chỉ hiển thị 100 entries do **Line limit = 100**.
- Trong số 4.250 entries có 1.000 request IDs khác nhau; một số request phát nhiều logs.
- 12 entries được gửi lặp do retry ở collector (giả định dữ liệu lab chưa khử trùng).

Không thể kết luận “checkout có 100 requests”, “có đúng 4.250 requests”, hay “có 4.262 requests”. Con số 100 là **giới hạn hiển thị/kết quả**, 4.250 là **số log entries đếm theo query**, còn 1.000 là **số request IDs duy nhất trong giả định**. Muốn biết sự kiện nghiệp vụ, phải có định nghĩa và khóa nhận diện phù hợp.

## 2. Đường đi từ log source tới Explore

~~~mermaid
flowchart LR
    A["Ứng dụng / agent"] --> B["Pipeline thu thập, multiline, relabel"]
    B --> C["Loki ingest: tenant, labels, timestamp, line"]
    C --> D["LogQL selector + line filters + parsers"]
    D --> E["Loki query execution"]
    E --> F["Query limit / direction / response"]
    F --> G["Grafana Explore / Logs panel"]
    G --> H["Display / dedup / sort / transformations"]
    D --> M["Metric query: count_over_time / rate"]
    M --> N["Series / time buckets / Stat"]
~~~

Mỗi bước có thể làm số lượng nhìn thấy khác nhau:

1. **Trước ingest:** Agent có thể drop, sample, parse hoặc gộp multiline.
2. **Trong Loki:** Query chỉ đọc tenant, labels và time range phù hợp; dữ liệu ngoài retention không còn truy vấn được.
3. **Trong LogQL:** Selector, line filter, parser và label filter thu hẹp tập entries.
4. **Khi trả response:** Query limit và direction quyết định tập entries trả về.
5. **Trong Grafana:** Dedup, sort, panel transformation hoặc limit hiển thị có thể thay đổi số dòng người xem thấy.
6. **Trong metric query:** count_over_time/rate tổng hợp entries theo cửa sổ; kết quả là số hoặc time series, không còn là danh sách log lines.

**Muốn biết tổng nào, hãy nêu rõ tổng ở bước nào.** “Tổng log trong hệ thống” là phát biểu quá rộng nếu chưa xác định tenant, labels, time range, retention, filter và định nghĩa entry.

## 3. Log query và Metric query trong Loki khác nhau thế nào?

Grafana Loki data source có thể chạy **Log queries** để lấy entries và **Metric queries** để tính toán từ logs.

| Loại query | Kết quả | Ví dụ | Dùng để |
|---|---|---|---|
| **Log query** | Các log entries có timestamp, labels, line | `{service_name="checkout"} |= "error"` | Đọc nội dung, điều tra từng bản ghi |
| **Metric query** | Samples/series từ range aggregation hoặc phép tính LogQL | `sum(count_over_time({service_name="checkout"}[5m]))` | Đếm entries hoặc tính rate theo thời gian |

### Log query không phải báo cáo tổng số

~~~logql
{service_name="checkout"} |= "error"
~~~

Query chỉ yêu cầu Loki trả về **các entries có nội dung chứa `error`** trong time range đã chọn. Kết quả bị ảnh hưởng bởi line limit, direction, selector, pipeline, tenant, retention và quyền truy vấn.

Nếu Explore hiện 100 entries, đó là **100 entries được trả về**, không chứng minh tổng entries khớp chỉ có 100.

### Metric query mới là cách tính số lượng

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}[5m]
  )
)
~~~

Query đếm số **log entries khớp selector** trong cửa sổ 5 phút tại thời điểm đánh giá. Nếu chạy dạng **Instant** ở cuối time range, kết quả là số entries trong **5 phút ngay trước mốc cuối đó**, không phải tổng của toàn bộ time range nếu khoảng đã mở dài hơn 5 phút.

Muốn đếm entries trong 15 phút kết thúc tại 10:15, hãy chạy Instant evaluation tại 10:15 với range selector `[15m]` (nếu giới hạn truy vấn/retention cho phép), hoặc xây query range/bucket rõ ràng. Đừng lấy kết quả một cửa sổ 5 phút rồi gọi là “tổng 15 phút”.

## 4. Query limit: tại sao Explore có thể chỉ hiện một phần?

Log query thường có **limit** số entries được trả về. Grafana Explore cũng có tùy chọn **Max lines/Line limit** tùy phiên bản; Loki API có tham số giới hạn kết quả. Giá trị cụ thể có thể chịu giới hạn bởi cấu hình Loki và giao diện Grafana.

### Ví dụ

Giả sử:

- Tổng entries khớp query trong 30 phút: **12.400**.
- Explore yêu cầu tối đa **200** entries.
- Direction: **Backward**.

Kết quả có thể chỉ gồm **200 entries gần nhất** trong tập khớp, tùy query engine và cấu hình. Nếu đổi direction thành Forward, tập trả về có thể là **những entries sớm nhất**. Cả hai vẫn không đại diện toàn bộ 12.400 entries.

| Thuộc tính | Tác động |
|---|---|
| **Limit** | Giới hạn số entries trả về, không định nghĩa tổng entries đã tồn tại |
| **Direction: Backward** | Ưu tiên đọc từ mới về cũ trong phạm vi query |
| **Direction: Forward** | Ưu tiên đọc từ cũ tới mới |
| **Time range** | Giới hạn dữ liệu có thể được xét |
| **Line filters** | Loại entries không khớp trước khi trả kết quả |
| **Tenant / permissions** | Giới hạn tập dữ liệu người dùng được truy vấn |

### Thử nghiệm để chứng minh limit

1. Chọn query có nhiều entries khớp trong 15 phút.
2. Ghi Line limit đang đặt và Direction.
3. Chạy Log query, ghi số dòng thực sự được hiển thị.
4. Tăng limit trong phạm vi cho phép; xem kết quả có tăng hay không.
5. Chạy Metric query count_over_time ở cùng phạm vi và so số lượng.
6. Nếu Metric query trả 4.250 trong khi Log query chỉ trả 200, ghi **200 returned / 4.250 matching entries** (nếu hai query có selector/pipeline/time range giống hệt).

**Không cần tăng limit tới hàng triệu để đếm.** Trả hàng triệu log lines về trình duyệt vừa tốn tài nguyên vừa không giải quyết đúng bài toán thống kê.

## 5. Direction và sắp xếp có thể làm bạn đọc nhầm thời gian

Explore thường hỗ trợ sắp xếp log theo thời gian:

- **Backward:** các bản ghi mới hơn được ưu tiên.
- **Forward:** các bản ghi cũ hơn được ưu tiên.

Khi kết hợp với limit, hai hướng có thể trả **hai tập entries khác nhau**. Điều này hữu ích khi điều tra log mới nhất hoặc dựng lại chuỗi sự kiện cũ, nhưng không làm thay đổi tổng số entries khớp query.

### Ví dụ

Trong 1 giờ có 10.000 entries chứa `timeout`:

| Direction | Limit | Entries hiển thị | Có chứng minh tổng? |
|---|---:|---|---|
| Backward | 100 | 100 entries mới nhất | Không |
| Forward | 100 | 100 entries cũ nhất | Không |
| Backward | 1.000 | Tối đa 1.000 entries mới nhất | Không |
| Metric query đếm cửa sổ 1h | Không dựa trên log-line display limit | Một số tổng/series theo query | Có thể đếm entries khớp trong phạm vi truy vấn |

**Lưu ý:** Nếu người dùng chuyển time range, đổi direction hoặc line limit mà không ghi lại, screenshot trước/sau không thể so sánh như phép đo tổng.

## 6. Dedup trong Explore không phải xóa bản ghi hay đếm unique events

Grafana Explore có thể cung cấp tùy chọn **Deduplication** để gộp các dòng log giống nhau khi hiển thị, với những chế độ như:

- **Exact:** gộp các lines giống hệt.
- **Numbers:** coi các số thay đổi là tương đương trong một số so sánh.
- **Signature:** gộp theo chữ ký/nội dung được chuẩn hóa theo cơ chế UI.

Tên/chế độ cụ thể tùy phiên bản. Dedup phục vụ **đọc log dễ hơn**, không thay thế phép đếm ở Loki.

### Ví dụ

~~~text
10:00:01 checkout timeout request=abc
10:00:02 checkout timeout request=def
10:00:03 checkout timeout request=ghi
~~~

Nếu nội dung được chuẩn hóa và Dedup gộp các dòng tương tự, UI có thể hiện **một nhóm đại diện** kèm số lượng lặp hoặc một dòng đã gộp. Điều đó không có nghĩa Loki chỉ lưu một entry, cũng không chứng minh chỉ có một request.

### Ba câu hỏi phải tách

1. **Loki đã lưu bao nhiêu entries?** Dùng metric query/nguồn thống kê ingest phù hợp.
2. **Query khớp bao nhiêu entries?** Dùng LogQL metric query với selector/pipeline/time range tương ứng.
3. **Có bao nhiêu nội dung duy nhất hoặc request duy nhất?** Cần định nghĩa khóa sự kiện và phương pháp distinct đáng tin; UI Dedup không tự tạo ra số unique business events.

**Không ghi “Dedup còn 1 dòng nên chỉ có 1 lỗi”** trong báo cáo sự cố. Hãy ghi rõ đó là **một nhóm nội dung lặp trong giao diện** nếu đó là điều đang quan sát.

## 7. Selector và pipeline: đếm đúng tập entries nào?

LogQL có hai nhóm thao tác quan trọng:

1. **Stream selector:** chọn stream theo labels, ví dụ `{environment="staging", service_name="checkout"}`.
2. **Pipeline:** lọc nội dung, parse labels/fields, lọc theo giá trị, định dạng hoặc trích số từ line.

Ví dụ:

~~~logql
{environment="staging", service_name="checkout"}
  |= "timeout"
  | json
  | __error__ = ""
  | level = "error"
~~~

Query này không đếm “mọi events checkout”. Nó đếm/hiển thị **những entries checkout ở staging có nội dung chứa `timeout`, parse JSON thành công và có field level=error**.

### Từng bước thay đổi population

| Thành phần | Ví dụ | Tác động |
|---|---|---|
| Stream selector | `{service_name="checkout"}` | Chọn streams có label tương ứng |
| Line filter | `|= "timeout"` | Chỉ giữ lines có chuỗi timeout |
| Regex line filter | `|~ "5[0-9]{2}"` | Chỉ giữ lines khớp regex |
| Parser | `| json`, `| logfmt`, `| regexp` | Trích fields/labels từ nội dung |
| Label filter sau parse | `| level="error"` | Giữ entries có field/label level đúng |
| Parser error filter | `| __error__=""` | Loại entries có lỗi parse theo điều kiện này |

**Thứ tự pipeline quan trọng.** Parser chạy sau line filter có thể giảm số dòng phải parse; filter sau parser có thể loại entries parse lỗi hoặc không có field cần thiết. Đếm ở bước cuối chỉ là **số entries sống sót qua toàn bộ pipeline**.

### Đếm đúng entries sau pipeline

~~~logql
sum(
  count_over_time(
    {environment="staging", service_name="checkout"}
      |= "timeout"
      | json
      | __error__ = ""
      | level = "error"
    [15m]
  )
)
~~~

Kết quả là tổng entries khớp **cả selector lẫn pipeline** trong cửa sổ 15 phút tại thời điểm evaluation. Nếu bỏ line filter hoặc level filter, số lượng có thể tăng; hai query đang đo **hai population khác nhau**.

## 8. Đếm entries bằng count_over_time

`count_over_time` là range aggregation của LogQL, đếm **số log entries trong range selector** cho từng stream/label set ở mỗi evaluation timestamp.

### Tổng entries checkout trong 5 phút gần nhất

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="staging"}[5m]
  )
)
~~~

- `count_over_time(...[5m])`: đếm entries trong cửa sổ 5 phút.
- `sum(...)`: cộng kết quả từ các streams được chọn thành một tổng.
- Query type **Instant** tại cuối time range: trả số entries trong **5 phút ngay trước evaluation timestamp**.

### Đếm theo service

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging"}[5m]
  )
)
~~~

Kết quả là một series cho mỗi `service_name`, nếu label có trong streams. Nếu cần tách theo `level` nhưng level chỉ là JSON field, cần parse/đưa field vào metric pipeline hoặc thiết kế selector phù hợp; không giả định mọi parsed field là indexed stream label.

### Đếm riêng log error sau parse JSON

~~~logql
sum(
  count_over_time(
    {environment="staging", service_name="checkout"}
      | json
      | __error__ = ""
      | level = "error"
    [5m]
  )
)
~~~

Số đếm chỉ gồm entries JSON parse thành công và `level` bằng `error`. Nếu ứng dụng phát log text thuần hoặc key tên khác, kết quả không bao gồm chúng. Đó là **định nghĩa query**, không phải tổng mọi lỗi nghiệp vụ.

### Không nhầm count_over_time với số requests

Nếu một request tạo 4 entries khớp selector, `count_over_time` có thể cộng 4. Hàm này không tự làm distinct theo JSON field `request_id`. Muốn đếm requests, dùng metric request counter được instrument đúng hoặc một pipeline/nguồn dữ liệu có khả năng đếm **request IDs duy nhất** theo định nghĩa được kiểm chứng.

## 9. rate và count_over_time: số lượng khác tốc độ

| Hàm | Ý nghĩa | Đơn vị minh họa |
|---|---|---|
| `count_over_time(log-range)` | Số entries trong cửa sổ | entries / cửa sổ |
| `rate(log-range)` | Tốc độ entries được ghi nhận trong cửa sổ | entries / second |
| `bytes_over_time(log-range)` | Số bytes log trong cửa sổ | bytes / cửa sổ |
| `bytes_rate(log-range)` | Tốc độ bytes log trong cửa sổ | bytes / second |

### Ví dụ

Giả sử checkout có 300 entries khớp trong 5 phút:

~~~text
count_over_time = 300 entries / 5 minutes
rate ≈ 300 / 300 = 1 entry/second
~~~

Đây là phép tính trực giác cho dữ liệu giả lập. Hàm `rate` của LogQL trả tốc độ dựa trên entries trong range; khi có nhiều streams, cần aggregation như `sum(rate(...))` để có tổng tốc độ.

**Không gắn nhãn “requests/s” cho `rate(log-range)`** nếu mỗi request có thể tạo nhiều log entries. Unit đúng là **log entries/s** (hoặc events/s nếu đã chứng minh một entry bằng một event).

## 10. Range query, Instant query và bước thời gian

LogQL metric query có thể được đánh giá theo **một thời điểm** hoặc **nhiều thời điểm**:

| Chế độ | Cách hiểu | Kết quả |
|---|---|---|
| **Instant** | Tính range aggregation tại một evaluation timestamp | Một số/series cho cửa sổ ngay trước timestamp |
| **Range** | Lặp phép tính tại các timestamps theo query step | Một time series đếm/rate theo thời gian |
| **Log query** | Trả entries trong time range | Danh sách logs, chịu query limit/direction |

### Đếm từng phút

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging"}[1m]
  )
)
~~~

Chạy dưới dạng Range query với step 1 phút, mỗi điểm biểu diễn số entries trong **cửa sổ 1 phút kết thúc ở timestamp đánh giá đó**. Nếu cửa sổ và step đều 1 phút, các cửa sổ có thể được căn tiếp nối theo mốc đánh giá; phải xem timestamps thực và biên cửa sổ để tránh hiểu nhầm ranh giới.

### Bẫy cửa sổ chồng lấp

Nếu query là:

~~~logql
sum(count_over_time({service_name="checkout"}[5m]))
~~~

và Range query đánh giá mỗi **1 phút**, hai điểm liên tiếp đếm các cửa sổ 5 phút chồng nhau 4 phút:

| Timestamp | Window | Số entries |
|---|---|---:|
| 10:05 | 10:00–10:05 | 100 |
| 10:06 | 10:01–10:06 | 120 |
| 10:07 | 10:02–10:07 | 140 |

Không được cộng `100 + 120 + 140 = 360` rồi gọi đó là tổng entries trong 7 phút; nhiều entries có mặt ở nhiều cửa sổ. Mỗi điểm là **rolling count**, không phải bucket count độc lập.

### Cách chọn cho câu hỏi cụ thể

- “Có bao nhiêu log entries trong **15 phút vừa qua**?” → Instant query tại end time, `count_over_time(...[15m])`, tổng hợp đúng.
- “Số entries thay đổi theo **từng phút** thế nào?” → Range query, cửa sổ `[1m]`, step 1m; xác nhận alignment.
- “Hiển thị nội dung logs mới nhất” → Log query, limit/direction được ghi rõ.
- “Tốc độ log đang tăng hay giảm?” → Metric query `rate(...[5m])`, unit entries/s.

## 11. Tính tay một bộ dữ liệu kiểm chứng

Giả sử một tập logs lab đã được định nghĩa: **một entry = một dòng JSON được ingest**, không có multiline splitting, không duplicate và tất cả nằm trong tenant/retention đang truy vấn.

### Dữ liệu theo phút

| Phút | Entries checkout | Entries payment | Tổng |
|---|---:|---:|---:|
| 10:00–10:01 | 20 | 10 | 30 |
| 10:01–10:02 | 25 | 12 | 37 |
| 10:02–10:03 | 35 | 18 | 53 |
| 10:03–10:04 | 40 | 20 | 60 |
| 10:04–10:05 | 30 | 15 | 45 |
| **5 phút** | **150** | **75** | **225** |

Nếu Explore chạy Log query giới hạn 50 dòng, nó có thể chỉ hiển thị **tối đa 50 entries** trong tập khớp, tùy direction. Metric query:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging", service_name=~"checkout|payment"}[5m]
  )
)
~~~

ở một Instant evaluation đúng 10:05 dự kiến cho:

| Service | Expected count |
|---|---:|
| checkout | 150 |
| payment | 75 |
| **Total** | **225** |

### Kiểm tra độc lập

~~~text
Total = 20 + 25 + 35 + 40 + 30
      + 10 + 12 + 18 + 20 + 15
      = 225 log entries

checkout rate trung bình = 150 / 300 = 0.5 entries/s
payment rate trung bình  = 75 / 300 = 0.25 entries/s
overall rate trung bình  = 225 / 300 = 0.75 entries/s
~~~

**Điều kiện của expected:** Bộ dữ liệu được tạo sao cho đúng 225 entries thuộc selector và time range, không có entries ngoài phạm vi, không drop, không duplicate. Trong môi trường thật, phải đối chiếu thời điểm/selector thực tế thay vì mong query trả đúng số giả lập này.

### Nếu có một request tạo nhiều logs

Giả sử 225 entries ở trên thuộc 80 request IDs duy nhất:

| Số liệu | Kết quả | Đơn vị |
|---|---:|---|
| Entries khớp | 225 | log entries |
| Requests duy nhất | 80 | requests |
| Entries trung bình/request | 225/80 = 2,8125 | entries/request |

`count_over_time` cho **225**, không phải 80. Muốn chứng minh 80 requests phải có nguồn/logic distinct request ID đáng tin; không lấy 225 chia một hệ số trung bình rồi gọi là request count.

## 12. Một entry có thể không tương ứng một event: multiline và duplicate

### Multiline logs

Một exception có thể được phát như:

~~~text
2026-12-08T10:02:00Z ERROR payment failed
  at PaymentHandler.process(...)
  at CheckoutService.submit(...)
  caused by: upstream timeout
~~~

Nếu collector **không gom multiline** và gửi từng dòng thành entries riêng, query có thể đếm 4 entries cho một exception. Nếu pipeline gom thành một entry duy nhất, count có thể là 1. Cách nào đúng phụ thuộc định nghĩa “sự kiện” và cấu hình agent/collector **trước khi Loki ingest**.

Không sửa query để trừ một số dòng stack trace cố định; hãy kiểm tra pipeline multiline, parser và schema ingest.

### Duplicate ingestion

Một agent retry gửi lại cùng payload, hai pipeline cùng thu thập một file, hoặc ứng dụng log một event ở hai lớp có thể tạo các entries lặp. Loki query đếm **những entries backend lưu và trả về**, không tự chứng minh tất cả là unique business events.

**Cần kiểm tra:** collector pipeline, source identity, labels, retry behavior, event ID, timestamp và cơ chế HA/dedup cụ thể của hệ đang dùng. Không suy rằng replication nội bộ của Loki mặc nhiên làm count tăng theo số replica; phải phân biệt **replication của storage/ingest** với **duplicate logical writes**.

### Event ID và request ID

Nếu ứng dụng phát `event_id` hoặc `request_id`, có thể dùng nó để **đối chiếu mẫu và tìm duplicate**. Nhưng:

- `count_over_time` vẫn đếm log entries, không phải distinct IDs.
- High-cardinality identifiers thường không nên trở thành **indexed stream labels** của Loki.
- Có thể giữ identifiers trong structured metadata hoặc log body theo schema, rồi truy vấn/điều tra có kiểm soát.
- Nếu cần số unique chính xác trên quy mô lớn, hãy dùng hệ thống aggregation/analytics được thiết kế cho distinct counting, hoặc metric counter được instrument đúng.

## 13. Parser, structured metadata và lỗi parse ảnh hưởng kết quả ra sao?

LogQL hỗ trợ parser như `json`, `logfmt`, `regexp`, `pattern` và pipeline filters. Parser giúp trích field từ log body để lọc/đếm theo ngữ nghĩa, nhưng **parser không tự biến một dòng log thành nhiều business events**.

### Ví dụ JSON

~~~json
{
  "timestamp": "2026-12-08T10:02:00Z",
  "service": "checkout",
  "level": "error",
  "event": "payment_timeout",
  "request_id": "req-demo-123",
  "duration_ms": 820
}
~~~

LogQL:

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}
      | json
      | __error__ = ""
      | level = "error"
    [5m]
  )
)
~~~

Kết quả đếm entries JSON parse thành công, có field level bằng error. Nếu parser gặp dòng không hợp lệ, `__error__` được gắn; filter `__error__=""` loại những entries lỗi parse. Khi đó tổng **nhỏ hơn số dòng selector ban đầu** là có thể đúng theo pipeline.

### Phân biệt stream labels và parsed fields

| Loại dữ liệu | Ví dụ | Tác động |
|---|---|---|
| **Stream label** | `service_name="checkout"` | Có thể dùng selector để chọn streams |
| **Parsed field** | JSON `level="error"` sau `| json` | Có thể dùng pipeline filter sau parse |
| **Structured metadata** | `trace_id`, `request_id` được lưu như metadata theo schema | Hữu ích truy vấn/correlation; không tự đồng nghĩa indexed stream label |
| **Display field** | Tên cột sau transformation trong Grafana | Không nhất thiết tồn tại ở Loki |

Nếu `level` là JSON field mà query dùng selector `{level="error"}`, có thể không tìm đúng dữ liệu vì nó không phải stream label. Ngược lại, dùng `| json | level="error"` khi level đã là stream label có thể là bước parse không cần thiết và tốn chi phí.

### Đếm lỗi parse riêng

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}
      | json
      | __error__ != ""
    [5m]
  )
)
~~~

Truy vấn này giúp đếm entries phát sinh parser error trong pipeline cụ thể, nếu query/phiên bản hỗ trợ cú pháp và parser được chọn. Hãy xác minh trong Explore trước khi dùng làm KPI chất lượng log.

## 14. Nhãn, stream cardinality và tổng số có phạm vi

Một stream Loki được nhận diện bằng **tập labels**. Cùng service có thể có nhiều streams theo cluster, pod, namespace hoặc level. Khi `count_over_time` trả một series cho mỗi stream, muốn có tổng theo service phải aggregation đúng:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging"}[5m]
  )
)
~~~

### Ví dụ

| environment | cluster | service | pod | Count |
|---|---|---|---|---:|
| staging | stg-a | checkout | checkout-1 | 50 |
| staging | stg-a | checkout | checkout-2 | 40 |
| staging | stg-a | payment | payment-1 | 25 |

Kết quả:

| Aggregation | checkout | payment |
|---|---:|---:|
| `sum by (service_name)` | 90 | 25 |
| `sum by (service_name,pod)` | checkout-1=50, checkout-2=40 | payment-1=25 |
| `sum(...)` | 115 toàn bộ | — |

### Mất nhãn có thể làm sai scope

- `sum(...)` bỏ mọi labels và tạo một tổng chung.
- `sum by (service_name)` giữ service nhưng gộp environment/cluster nếu không lọc trước.
- `sum by (environment,cluster,service_name)` giữ phạm vi từng triển khai.
- `sum by (pod)` có thể chia service thành nhiều phần hoặc tạo cardinality lớn.

Không gọi `sum by(service_name)` là “tổng checkout toàn hệ thống” nếu query không xác định rõ environment và tenant.

### High cardinality

Không đưa `request_id`, `trace_id`, `user_id`, URL động hoặc nội dung message thành stream labels một cách tùy tiện. Những label có giá trị gần như duy nhất cho mỗi entry làm tăng số streams/index overhead và có thể khiến query đắt. Giữ identifiers ở log body/structured metadata khi phù hợp, dùng để drill-down, không phải chiều group mặc định cho dashboard tổng quan.

## 15. Time range, timezone, retention và tenant: tổng nào đang được tính?

“Tổng entries trong 24 giờ” chỉ có ý nghĩa khi biết **24 giờ nào**, dữ liệu ở đâu và ai được phép truy vấn.

| Cấu hình | Phạm vi |
|---|---|
| `from=now-15m&to=now` | 15 phút gần thời điểm mở |
| Absolute range | Một khoảng lịch sử cố định |
| Metric query Instant với `[5m]` | 5 phút trước evaluation timestamp |
| Range query với `[5m]` và step 1m | Nhiều cửa sổ 5 phút chồng nhau |

Nếu Log range và Metric Instant không dùng cùng **start/end/evaluation time**, hai kết quả không phải phép đối chiếu trực tiếp.

### Timezone

Loki timestamps là mốc thời gian; Grafana có thể hiển thị theo browser timezone, UTC hoặc timezone dashboard. Một log ở `10:00Z` có thể hiển thị là `17:00` ở UTC+7. Hãy ghi timezone khi đối chiếu thủ công, không dịch timestamp bằng mắt.

### Retention

Loki chỉ trả được dữ liệu còn trong phạm vi lưu trữ/retention và truy vấn được. Nếu hỏi tổng 30 ngày nhưng tenant chỉ còn 7 ngày, query không thể tái tạo 23 ngày đã hết hạn. Một metric counter/recording rule lưu riêng có thể có retention khác log data; khi so sánh phải nêu khác biệt.

### Tenant và quyền

Trong Loki multi-tenant, cùng selector và time range nhưng **tenant khác nhau** có thể trả tổng khác nhau. Grafana datasource/credentials quyết định tenant hoặc header tenant theo cấu hình. Người kiểm thử cần ghi đúng data source UID/tenant scope và không tự sửa header để vượt quyền.

**Không đưa “tổng toàn công ty” ra từ một tenant** nếu chưa xác minh các tenant khác không chứa phần dữ liệu cần tính.

## 16. Grafana Explore: kiểm tra số dòng và thống kê query

Explore có thể hiển thị:

- **Log lines:** entries trả về trong response.
- **Log volume:** biểu đồ tóm tắt số lượng log theo các bucket thời gian, tùy query/UI.
- **Query inspector / stats:** thông tin thực thi query như thời gian, bytes/lines đã xử lý, entries trả về hoặc thống kê backend nếu được cung cấp.
- **Dedup:** cách nhóm nội dung lặp để dễ đọc.

### Không nhầm các số trong Query inspector

Tên trường có thể khác theo phiên bản Loki/Grafana, nhưng thường gặp các khái niệm:

| Thống kê | Ý nghĩa | Không có nghĩa |
|---|---|---|
| **Total entries returned** | Số entries response trả về | Tổng mọi log entries đã ingest |
| **Total lines processed** | Số lines backend đã xử lý khi chạy query | Số request/event duy nhất |
| **Total bytes processed** | Lượng dữ liệu xử lý | Số bytes đang được hiển thị |
| **Execution time** | Thời gian thực thi phần query | Thời gian ingest/độ trễ toàn hệ |
| **Queue time** | Thời gian chờ xử lý trong query path | Thời gian một request nghiệp vụ chờ |
| **Entries displayed** | Số dòng hiện ở UI sau các giới hạn/hiển thị | Tổng entries khớp selector |

Không phải mọi phiên bản hoặc mọi query đều hiển thị đủ các trường này. **Dùng tên và giá trị thật từ inspector**, đừng tạo số giả định để hoàn thiện báo cáo.

### Log volume histogram

Log volume giúp quan sát **phân bố số log theo thời gian** của query hiện tại. Khi đọc:

1. Ghi selector/pipeline và time range đang dùng.
2. Đọc bucket interval/độ rộng thời gian.
3. Xem metric/volume query nếu UI hoặc inspector cung cấp.
4. Phân biệt giá trị mỗi bucket với tổng của toàn range.
5. Nếu các điểm là rolling windows, không cộng chúng như bucket độc lập.

**Một histogram cao không nhất thiết là nhiều business events.** Nó có thể là nhiều log entries, nhiều dòng debug hoặc stack traces lặp.

### Thử một query có limit nhỏ

Đặt Line limit thấp trong Explore để nhìn 20 dòng mới nhất. Sau đó chạy Metric query đếm 15 phút. Nếu Metric query trả số lớn hơn, điều đó có thể chứng minh **display limit đã cắt kết quả**; vẫn phải bảo đảm selector/pipeline/time range tương đương.

## 17. Panel Table và Stat: reducer không tự biến entries thành tổng

Một Logs panel có thể hiện danh sách entries. Khi dùng Table/Transformations, người thiết kế có thể Extract fields từ JSON/logfmt, Filter data by values, Group by một field, Reduce thành một giá trị hoặc Organize fields.

### Ví dụ sai phổ biến

Explore Log query trả 100 entries do Line limit. Panel dùng Reduce → Count và Stat hiện **100**. Người xem ghi “có 100 lỗi trong 15 phút”.

Điều thực sự được chứng minh chỉ là **100 entries trong frame đầu vào** đã được trả về/đếm. Nếu query bị giới hạn, Stat không thể tự khôi phục những entries chưa được trả về.

### Đếm tổng bằng Metric query trước

Thay vì tải hàng chục nghìn log lines rồi Reduce ở panel, dùng:

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="staging"}[15m]
  )
)
~~~

Chọn **Instant query** ở end time phù hợp và dùng Stat để hiển thị số đếm. Đây là phép đếm backend có định nghĩa cửa sổ rõ, thường hiệu quả hơn trả toàn bộ log lines về browser.

### Khi cần Table theo service/level

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging"}
      | json
      | __error__ = ""
      | level = "error"
    [5m]
  )
)
~~~

Kết quả metric data frame có một series cho service; dùng Table/Transformations để trình bày. Đảm bảo label `service_name` thực sự được giữ trong output và không bị field override/rename làm mất danh tính.

## 18. Từ log entries tới business events: khi nào phải dùng metrics?

Nếu câu hỏi là “Có bao nhiêu **HTTP requests**?”, “Có bao nhiêu **payments thành công**?”, “Có bao nhiêu **login attempts**?” hoặc “Có bao nhiêu **orders được tạo**?”, log lines chỉ là proxy nếu instrumentation bảo đảm **một event nghiệp vụ = một entry** và không có duplicate/loss.

### Bảng chọn nguồn

| Câu hỏi | Nguồn nên ưu tiên | Vì sao |
|---|---|---|
| Có bao nhiêu log entries chứa timeout? | Loki `count_over_time` | Đếm bản ghi log khớp selector/pipeline |
| Tốc độ logs/s hiện tại? | Loki `rate` | Đếm entries theo cửa sổ thời gian |
| Có bao nhiêu HTTP requests? | Prometheus request counter/metrics | Được instrument để đo requests, không phụ thuộc số log lines/request |
| Có bao nhiêu payments thành công? | Business event counter/warehouse với định nghĩa event | Cần bảo đảm event uniqueness và status |
| Có bao nhiêu trace IDs được lấy mẫu? | Tempo search/query phù hợp | Traces có thể sampling, không đại diện toàn bộ traffic |
| Có bao nhiêu request IDs duy nhất trong logs? | Analytics/aggregation hỗ trợ distinct hoặc pipeline event-aware | count_over_time không tự distinct theo field |

### Ví dụ request tạo nhiều log lines

~~~text
INFO request_started request_id=req-1
INFO inventory_checked request_id=req-1
WARN retrying_payment request_id=req-1
ERROR payment_timeout request_id=req-1
INFO request_completed request_id=req-1
~~~

Một request sinh **5 log entries**. `count_over_time` với selector checkout có thể đếm 5, trong khi Prometheus `http_requests_total` tăng 1 nếu instrumentation đếm mỗi request đúng một lần.

Nếu query chỉ lọc `|= "ERROR"` thì đếm 1 entry; vẫn không chứng minh có 1 request thất bại nếu có nhiều log lỗi cho cùng request hoặc lỗi không ghi đúng từ khóa. Hãy xác định **event contract** và dùng metric business phù hợp.

### Không đếm unique bằng cách cộng các bucket

Một request ID có thể xuất hiện ở nhiều phút. Nếu dashboard đếm số entries theo phút rồi cộng cả giờ, bạn đang cộng entries (có thể đúng cho tổng log lines), không phải unique request IDs trong giờ. Muốn unique IDs cần phép distinct trên toàn khoảng hoặc một counter/business metric đã instrument đúng.

## 19. Cardinality và chi phí truy vấn: đừng tải tất cả để rồi đếm ở browser

Log query với limit lớn có thể đọc/transfer nhiều dữ liệu, nhất là khi selector rộng và time range dài. Metric query `count_over_time` giúp trả về số/timeseries nhỏ hơn, nhưng query vẫn phải **đọc các log entries trong cửa sổ** để tính toán.

### Giảm chi phí có kiểm soát

1. **Chọn stream labels đủ hẹp:** tenant/environment/service/cluster khi cần.
2. **Dùng line filter rẻ trước parser** khi ngữ nghĩa cho phép, ví dụ `|= "timeout"` trước `| json`.
3. **Giới hạn time range** và chọn cửa sổ phù hợp câu hỏi.
4. **Không group by request_id/trace_id** trên dashboard tổng quan.
5. **Dùng metric query** thay vì trả hàng chục nghìn lines về browser.
6. **Theo dõi Query inspector:** bytes/lines processed, duration, queue time, entries returned nếu có.
7. Khi cần KPI thường xuyên, cân nhắc **recording/metric pipeline** hoặc metrics instrument từ ứng dụng, thay vì lặp query log nặng.

### Filter frontend không giảm tải backend

Ẩn một số rows bằng Grafana transformations sau khi Loki đã trả dữ liệu **không đảm bảo Loki xử lý ít hơn**. Muốn giảm lượng dữ liệu cần query selector/pipeline phù hợp ở Loki, time range nhỏ hơn hoặc một aggregation query.

### Không dùng nhãn high-cardinality để group

Group by `service_name` hoặc `level` thường có cardinality có thể quản lý; group by `request_id`, `trace_id`, `user_id` có thể tạo hàng triệu series. Với dashboard tổng quan, hãy group theo dimensions vận hành ổn định và dùng identifiers chỉ khi drill-down.

## 20. Quy trình kiểm chứng một con số “tổng log”

Trước khi ghi số vào báo cáo incident, thực hiện tuần tự:

1. **Định nghĩa câu hỏi:** tổng entries, entries có level=error, log lines hiển thị hay business requests?
2. **Ghi phạm vi:** tenant, data source UID, environment, cluster, service, time range, timezone.
3. **Ghi query selector:** labels nào được dùng; không dựa vào tên hiển thị.
4. **Ghi pipeline:** line filters, parser, field filters, `__error__`, `unwrap` nếu có.
5. **Ghi Log query limit/direction/dedup:** bao nhiêu lines được trả về, thứ tự nào, UI có gộp không.
6. **Chạy Metric query:** dùng `count_over_time` với cửa sổ đúng; Instant tại end time nếu cần tổng của một cửa sổ.
7. **Nếu cần time series:** ghi step và range selector; xác định các windows có overlap hay gap.
8. **Kiểm tra query stats:** entries returned vs lines processed/bytes processed nếu backend cung cấp.
9. **Tính tay một phần:** đối chiếu một phút hoặc một service với tập dữ liệu nhỏ đã kiểm tra.
10. **Kiểm tra duplicate/multiline:** xem collector, request/event IDs, multiline config và ingest pipeline.
11. **Đối chiếu metric nghiệp vụ:** nếu câu hỏi là requests/payments, so với counter/business source đã instrument.
12. **Ghi giới hạn:** retention, sampling, ingestion delay, permission, tenant coverage.
13. **Lưu bằng chứng:** query, timestamp, expected/observed, inspector stats và kết luận.

### Công thức kết luận nên dùng

> “Trong tenant và time range đã nêu, LogQL selector/pipeline X đếm được N **log entries khớp**. Explore hiển thị M entries do limit L và direction D. Đây là số log records, chưa phải số request IDs duy nhất; số request được đối chiếu riêng với metric Y.”

Cách viết này giúp người đọc hiểu **M, N và business count** là ba số khác nhau.

## 21. Troubleshooting: số dòng và tổng đếm không khớp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Explore hiện 100 dòng nhưng count query là 4.250 | Line limit thấp | So limit và metric count cùng selector/time range |
| Forward và Backward trả các dòng khác nhau | Direction chọn đầu/cuối của tập kết quả | Ghi direction; không coi mỗi tập là tổng |
| Dedup chỉ hiện một nhóm log | UI đang gộp nội dung tương tự | Tắt dedup để xem entries; đếm bằng metric query |
| count_over_time lớn hơn số request | Một request tạo nhiều logs | Đối chiếu request counter/business metric |
| Count thấp hơn log query kỳ vọng | Selector/pipeline quá hẹp, parser lỗi, time range khác | So từng pipeline stage và __error__ |
| Count tăng gấp đôi | Duplicate logical ingestion hoặc query cộng nhiều sources | Kiểm tra collector/source identity, labels, query |
| Count toàn service thấp hơn tổng pods | sum/by/labels hoặc selector chưa bao phủ | Kiểm tra stream labels và aggregation |
| Count staging có cả production | Thiếu selector environment hoặc tenant scope | Thêm selector; xác minh tenant/data source |
| Count mỗi phút cộng lại lớn hơn tổng 1 giờ | Range selector dài hơn query step, windows overlap | Dùng cửa sổ không chồng hoặc Instant toàn range |
| Metric query trả một số, Log query chỉ hiện một phần | Limit response | Có thể là hành vi đúng; ghi returned vs matched |
| Log volume histogram không khớp Stat | Bucket interval, query scope hoặc aggregation khác | Xem query/time range/step của volume |
| Table Stat hiện 100 sau Reduce Count | Frame đầu vào đã bị limit | Đếm bằng LogQL metric query thay vì Reduce returned rows |
| Query stats lines processed rất lớn | Selector rộng hoặc parser đắt | Thu hẹp labels/time range, filter trước parse |
| level="error" trong selector không tìm thấy | level là JSON field chứ không phải stream label | Dùng `| json | level="error"` |
| json làm count giảm | Parser error hoặc key thiếu/khác tên | Kiểm tra __error__, schema và field names |
| No data nhưng ứng dụng vẫn có log | Sai tenant/timezone/labels, retention hoặc quyền | Explore với đúng data source và scope |
| Một exception đếm thành nhiều entries | Multiline chưa được gom ở collector | Kiểm tra pipeline multiline trước ingest |
| count_over_time không đếm request duy nhất | Hàm đếm entries, không distinct IDs | Dùng metric/business event hoặc distinct-capable analytics |
| Range query chart có số đếm quá lớn khi cộng points | Rolling windows overlap | Chỉ đọc mỗi point như một window; không sum các points |
| Count cũ thấp bất thường | Log đã hết retention hoặc ingest trễ | Kiểm tra retention và thời gian ingest |
| Sau khi deploy count đổi | Pipeline labels/parser/collector thay đổi | Đối chiếu version/config ingest và query |

**Thứ tự gỡ lỗi:** xác định “đếm cái gì” → scope/tenant/time → selector → pipeline → query limit/direction → count window/step → dedup/transforms → ingest duplicates/multiline → đối chiếu business metric.

## 22. Bài thực hành: chứng minh 100 dòng không có nghĩa 100 sự kiện

**Bối cảnh:** Dashboard `Checkout logs` cần hiển thị log gần nhất và một Stat tổng entries trong 15 phút. Lab có Loki data source, dữ liệu JSON mẫu hoặc dataset tương đương. Không chạy truy vấn rộng trên production chỉ để làm bài.

### Pha A — Chuẩn bị và định nghĩa

1. Ghi Grafana version, Loki data source UID, tenant/scope (nếu được cung cấp), time range và timezone.
2. Xác minh stream labels thật như `environment`, `service_name`, `cluster`.
3. Chọn một khoảng 15 phút có dữ liệu checkout và kiểm tra log lines trong Explore.
4. Ghi Line limit và Direction; bật/tắt Dedup để thấy khác biệt UI.
5. Xác định mỗi log entry trong dataset lab có tương ứng một request hay không; nếu không, ghi event contract.

### Pha B — Log query và limit

6. Chạy:

~~~logql
{environment="staging", service_name="checkout"} |= "error"
~~~

7. Đặt Line limit thấp (ví dụ 20), ghi số entries hiển thị.
8. Đổi limit lớn hơn trong phạm vi lab; ghi số entries thay đổi.
9. Đổi Backward sang Forward; ghi tập entries mới nhất/cũ nhất.
10. Bật Dedup (nếu UI có) và ghi số dòng/nhóm hiển thị; giải thích đây không phải count backend.

### Pha C — Metric query đếm entries

11. Chạy **Instant query** tại cuối cùng time range:

~~~logql
sum(
  count_over_time(
    {environment="staging", service_name="checkout"} |= "error" [15m]
  )
)
~~~

12. Ghi số đếm và so với Log query cùng selector/pipeline/time range. Nếu Log query limit 20 nhưng count lớn hơn, kết luận rõ returned vs matching.
13. Chạy thêm query đếm theo service hoặc level khi schema hỗ trợ; không giả định level là stream label.
14. Nếu logs JSON, thử parse và filter level=error; ghi số entries bị loại vì parser/filter.

### Pha D — Thử Range và cửa sổ chồng lấp

15. Chạy `count_over_time(...[5m])` dưới dạng Range query với step 1m.
16. Ghi ba evaluation timestamps và cửa sổ 5 phút tương ứng.
17. Chứng minh vì sao không cộng các giá trị rolling count để ra tổng 7/15 phút.
18. Chạy cửa sổ `[1m]`, step 1m trong lab để xem count theo từng phút; đối chiếu một bucket với dữ liệu nhỏ.
19. Thử `rate(...[5m])` và xác định đơn vị là log entries/s, không tự đổi thành requests/s.

### Pha E — Đối chiếu số liệu nghiệp vụ

20. Dùng dữ liệu giả lập: 225 log entries tương ứng 80 request IDs; chứng minh count_over_time đếm entries, không phải 80 requests.
21. Nếu có Prometheus request counter, so số requests với số log entries trong cùng population/time range; ghi rõ khác biệt instrumentation.
22. Nếu có event_id/request_id, kiểm tra mẫu duplicate nhưng không đưa identifier thành high-cardinality stream label.
23. Kiểm tra multiline/duplicate ingest trong cấu hình lab hoặc dataset mô phỏng; không sửa pipeline production.

### Pha F — Bàn giao

24. Tạo Logs panel hiển thị entries gần nhất với limit rõ và Stat panel dùng Metric query đếm trong 15 phút.
25. Đặt tên/description phân biệt “Log entries returned” và “Matching log entries / 15m”; không đặt tên “Requests” nếu chưa chứng minh tương đương.
26. Dùng Query inspector ghi stats thật (nếu được cung cấp) và giải thích lines processed khác entries returned.
27. Lưu dashboard lab, reload và xác minh query/time/limit vẫn đúng.
28. Ghi kết luận PASS/FAIL và giới hạn retention/tenant/ingestion.

### Bằng chứng phải nộp

| Bằng chứng | Tiêu chí PASS |
|---|---|
| Scope | Data source UID, tenant, labels, time range/timezone |
| Log query | Selector/pipeline, limit và direction |
| Returned lines | Số entries thật hiển thị, không gọi là tổng |
| Metric query | count_over_time cùng selector/pipeline/cửa sổ |
| Window/step | Phân biệt Instant, Range và overlap |
| Dedup | Giải thích là cách hiển thị, không phải xóa/count unique |
| Event contract | Nêu rõ một event có thể tạo nhiều log entries |
| Business count | Dùng nguồn metrics/event phù hợp nếu cần request/payment count |
| Query stats | Returned vs processed/bytes nếu inspector cung cấp |
| Missing data | No data/null/retention/tenant được nhận diện |
| Dashboard | Logs panel và Stat count được đặt tên rõ nghĩa |
| Tái hiện | Có query, expected/observed và giới hạn |

## 23. Câu hỏi tự đánh giá

1. Explore hiện 100 dòng khi Line limit = 100 có chứng minh tổng log trong time range là 100 không?
2. Phân biệt **entries returned**, **lines processed** và **entries khớp query**.
3. Vì sao Forward và Backward có thể trả hai tập log khác nhau khi cùng limit?
4. Dedup Exact/Numbers/Signature có làm Loki xóa dữ liệu hoặc đếm unique request IDs không?
5. count_over_time(...[5m]) trả số gì tại một evaluation timestamp?
6. Khác biệt giữa count_over_time và rate về đơn vị?
7. Vì sao Range query [5m] với step 1m tạo các cửa sổ chồng nhau?
8. Làm sao lấy tổng entries trong 15 phút kết thúc tại thời điểm đã chọn?
9. Vì sao sum by(service_name) có thể gộp staging và production?
10. Nếu level là JSON field, tại sao {level="error"} có thể không đúng?
11. __error__="" ảnh hưởng tập entries được đếm ra sao?
12. Vì sao một request có 5 log lines nhưng Prometheus request counter chỉ tăng 1?
13. Khi nào một exception stack trace có thể được đếm thành nhiều entries?
14. Vì sao request_id thường không nên là stream label?
15. Query limit có làm metric query count_over_time tự giới hạn theo cùng số dòng không?
16. Query inspector có thể cho biết những thông tin gì về lines/bytes processed?
17. Vì sao Log volume histogram không tự là số unique business events?
18. Khi Loki đã hết retention, có thể truy vấn lại toàn bộ tổng lịch sử không?
19. Tại sao phải ghi tenant/data source UID khi báo cáo một tổng log?
20. Nếu câu hỏi là số payments thành công, nguồn nào phù hợp hơn log lines?
21. Vì sao Stat Reduce Count trên một frame bị giới hạn không chứng minh tổng entries?
22. Làm sao đối chiếu một phút bằng dữ liệu mẫu mà không tải hàng nghìn logs?
23. Khi nào nên dùng rate(log-range) và cách đặt unit?
24. Vì sao không cộng các điểm rolling count để ra tổng toàn range?

## 24. Checklist trước khi công bố số lượng log

1. **Đặt tên đúng số cần đo:** lines returned, entries matching, log entries/s hay unique business events.
2. **Ghi phạm vi truy vấn:** tenant, data source UID, environment, cluster, service, time range, timezone.
3. **Ghi selector và pipeline:** line filters, parser, field filters, __error__, unwrap.
4. **Ghi limit/direction:** Explore có thể chỉ trả một phần; ghi rõ Forward/Backward và line limit.
5. **Kiểm tra dedup:** số dòng nhóm trên UI không phải số records còn lưu.
6. **Dùng metric query để đếm:** count_over_time cho entries trong window, rate cho entries/s.
7. **Chọn đúng query type:** Instant cho một cửa sổ tại end time, Range cho xu hướng theo step.
8. **Không cộng cửa sổ overlap:** [5m] mỗi 1m là rolling counts.
9. **Aggregation có scope:** giữ environment/cluster/service khi cần, không group by high-cardinality ID.
10. **Định nghĩa event contract:** một request có thể tạo nhiều logs; multiline có thể chia một event thành nhiều entries.
11. **Kiểm tra duplicate và ingestion:** collector retry, nhiều sources, drop, parse và retention.
12. **Đối chiếu metrics nghiệp vụ:** dùng Prometheus/business counter cho request/payment counts.
13. **Đọc Query inspector:** phân biệt entries returned, lines processed, bytes processed và execution time.
14. **Phân biệt No data và zero:** query rỗng, parser error, retention hoặc permission không đồng nghĩa không có lỗi.
15. **Bảo vệ labels/IDs:** không đưa PII/secrets vào dashboard, screenshot hoặc stream labels không phù hợp.
16. **Đo hiệu năng:** thu hẹp selector/time range, filter trước parser, dùng metric query thay vì tải tất cả lines.
17. **Đặt nhãn panel rõ:** “Log entries / 15m” không phải “Requests / 15m” nếu chưa chứng minh tương đương.
18. **Lưu bằng chứng tái hiện:** query, expected/observed, timestamp, inspector stats và giới hạn dữ liệu.

**Ghi nhớ:** Số dòng bạn nhìn thấy trong Grafana là **số entries được trả và hiển thị trong điều kiện query cụ thể**. Muốn biết số log entries khớp trong một cửa sổ, hãy dùng **LogQL metric query như count_over_time** với selector, pipeline, thời gian và aggregation được định nghĩa rõ. Muốn biết số request hay sự kiện nghiệp vụ, cần một **event contract hoặc metric counter** chứng minh cách đếm tương ứng. Đừng để giới hạn dòng, dedup, rolling windows, multiline hay duplicate ingestion biến một con số hiển thị thành kết luận sai về hệ thống.

### Tài liệu tham khảo chính thức

- [Grafana Loki — Log queries và query limits](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Loki — Metric queries: count_over_time, rate, bytes_rate](https://grafana.com/docs/loki/latest/query/metric_queries/).
- [Grafana Loki — LogQL query examples](https://grafana.com/docs/loki/latest/query/query_examples/).
- [Grafana Loki — Labels và cardinality](https://grafana.com/docs/loki/latest/get-started/labels/).
- [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/).
- [Grafana — Explore logs and log volume](https://grafana.com/docs/grafana/latest/visualizations/explore/logs-integration/).
- [Grafana — Explore inspector and query statistics](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/).
- [Grafana Loki — Retention](https://grafana.com/docs/loki/latest/operations/storage/retention/).
