# Định dạng chuỗi thời gian dạng rộng và dạng dài

## 1. Vì sao hình dạng dữ liệu ảnh hưởng đến dashboard?

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học dùng Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; từ đó thiết kế panels, variables, transformations và các liên kết điều tra sự cố. Ở chương **Mô hình dữ liệu**, một kỹ năng quan trọng là nhận ra **chuỗi thời gian đang được biểu diễn theo dạng dài (long) hay dạng rộng (wide)**. Hai cách biểu diễn có thể chứa cùng thông tin đo lường nhưng dẫn tới cách truy vấn, biến đổi và đặt nhãn series khác nhau.

Ví dụ, một dịch vụ có hai thành phần `api` và `worker`. Mỗi phút ta tính độ trễ xử lý **trung bình**, đơn vị mili giây. Kỹ sư muốn vẽ hai đường trên cùng panel và tìm xem thành phần nào chậm hơn. Với dữ liệu dạng dài, mỗi hàng ghi *thời điểm, thành phần, giá trị*. Với dữ liệu dạng rộng, mỗi hàng ghi *thời điểm và một cột cho từng thành phần*. Cả hai đều có thể dẫn đến hai đường trên dashboard, miễn là ta giữ đúng ý nghĩa của timestamp, phép tổng hợp và series.

Sau bài học, bạn sẽ có thể:

- Nhận diện **time field**, **value field**, **dimension/label** trong Grafana data frame và phân biệt với tên cột của bảng nguồn.
- Chuyển đổi đúng giữa long, wide và mô hình nhiều frame (multi-frame); phát hiện mất dữ liệu do **timestamp trùng**, giá trị `null` và lỗi căn chỉnh thời gian.
- Viết truy vấn SQL mẫu trả về long/wide, đồng thời hiểu vì sao Prometheus có thể trả nhiều series theo label mà không cần pivot SQL.
- Dùng **Explore**, panel **Table/Time series** và transformations như **Prepare time series** để kiểm tra dữ liệu trước khi tạo dashboard.
- Lựa chọn cấu trúc phù hợp với số lượng series, khả năng bảo trì và loại câu hỏi vận hành.

**Lưu ý:** tên tab và transformation có thể khác theo phiên bản Grafana hoặc plugin datasource; hãy ưu tiên kiểm tra kết quả cuối trong Explore/Inspect thay vì đoán cấu trúc dựa trên hình ảnh panel.

## 2. Hai cách biểu diễn cùng một tập dữ liệu

Giả sử hệ thống trả về độ trễ trung bình của hai thành phần trong ba phút liên tiếp. Đây là **số liệu minh họa**, không phải dữ liệu đo từ một backend có sẵn. Chúng ta dùng cùng một múi giờ và cùng ranh giới mỗi phút.

### 2.1. Dạng dài (long format)

| time | service | value_ms |
| --- | --- | ---: |
| 10:00 | api | 120 |
| 10:00 | worker | 200 |
| 10:01 | api | 135 |
| 10:02 | api | 150 |
| 10:02 | worker | 245 |

Một hàng thể hiện **một giá trị của một series tại một thời điểm**. `service` là trường định danh series; cặp `(time, service)` xác định điểm quan sát, còn `value_ms` là phép đo. Trong ví dụ trên, không có hàng của `worker` tại 10:01. Điều đó có nghĩa **chưa có mẫu/không có dữ liệu ứng với thời điểm ấy**; chưa đủ cơ sở nói độ trễ bằng 0.

Những trường string/dimension khác như `environment`, `region`, `route` có thể xuất hiện, nhưng cần hiểu chúng tạo ra những tổ hợp nhãn riêng. Dạng dài thường thuận tiện cho bảng sự kiện đã tổng hợp hoặc các câu SQL có nhóm theo dimension.

### 2.2. Dạng rộng (wide format)

| time | api_ms | worker_ms |
| --- | ---: | ---: |
| 10:00 | 120 | 200 |
| 10:01 | 135 | NULL |
| 10:02 | 150 | 245 |

Mỗi hàng tương ứng **một thời điểm chung**; mỗi cột giá trị là một series khác nhau. `NULL` ở 10:01 có ý nghĩa **thiếu giá trị** cho `worker`, không phải 0. Trong Grafana, mỗi trường số có thể trở thành một đường khi dùng visualization **Time series**.

Hai bảng trên truyền tải cùng năm điểm dữ liệu; bảng rộng chỉ thể hiện vị trí thiếu dữ liệu rõ ràng hơn. Không cần phải lưu bảng nguồn theo dạng rộng để vẽ biểu đồ rộng: phần biến đổi có thể diễn ra ở SQL, datasource plugin hoặc lớp DataFrame/transformations của Grafana.

### 2.3. Minh họa hình dạng chuyển đổi

```mermaid
flowchart LR
    A["Long: time | service | value_ms"] -->|Pivot theo service| B["Wide: time | api_ms | worker_ms"]
    B -->|Unpivot cột giá trị| A
    A -->|Nhóm từng service thành frame| C["Multi-frame: api frame + worker frame"]
    C -->|Căn chỉnh theo time| B
```

**Cẩn thận:** “pivot” chỉ là đổi cách sắp xếp sau khi đã xác định rõ **giá trị nào đại diện cho một thời điểm và một series**. Nó không phải phép tự động tính mean, p95 hay tốc độ `rate`. Nếu dữ liệu nguồn có nhiều điểm cho cùng cặp khóa, phải quyết định cách tổng hợp đúng về mặt nghiệp vụ trước khi pivot.

## 3. Grafana DataFrame: dữ liệu có kiểu, không chỉ là bảng

Grafana trao đổi dữ liệu giữa datasource và visualization bằng **data frames**: mỗi frame là tập các **fields** có kiểu dữ liệu, giá trị và metadata; trong một frame, các field thường có cùng số hàng. Những khái niệm sau giúp đọc đúng dữ liệu:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Time field** | Thời điểm của một quan sát; cần kiểu thời gian hợp lệ | `time = 10:02` |
| **Numeric/value field** | Giá trị dùng để vẽ hoặc tính toán | `value_ms = 150` |
| **String/dimension field** | Phân nhóm các hàng trong long format | `service = api` |
| **Field labels** | Metadata định danh series trên field; có thể được tạo từ dimension khi chuyển định dạng | `service=api, environment=prod` |
| **Field name/display name** | Tên hiển thị của một series hoặc cột, có thể cấu hình trong panel | `api_ms` hoặc `Latency · api` |
| **Frame** | Một đơn vị dữ liệu gồm nhiều fields; một response có thể chứa nhiều frame | Frame `api` và frame `worker` |

Dạng dữ liệu **long/wide** là về **hình dạng frame/time series**, không phải cách đặt tên bảng SQL. Một bảng cơ sở dữ liệu có cấu trúc “long” vẫn có thể được truy vấn để trả kết quả wide; ngược lại, cùng một datasource có thể trả nhiều frame.

Có thêm **multi-frame time series**: một series được đặt trong một frame riêng với time/value của nó. Hai series khi đó **không nhất thiết có các timestamp trùng nhau**, phù hợp với dữ liệu lấy mẫu khác tần suất. Điều này khác wide: wide phải có một trục thời gian chung cho các cột giá trị trong cùng frame.

### 3.1. Không đánh đồng “field label” với cột văn bản

Trong SQL dạng dài, `service` là một cột string và giá trị thay đổi giữa các hàng. Khi kết quả được chuẩn hóa thành series, Grafana có thể biểu diễn `service=api` như **label** của field giá trị. Với Prometheus, nhãn `service` vốn đã là thành phần định danh series; plugin Prometheus có thể đưa nó vào field labels ngay từ đầu. Người thiết kế dashboard cần nhìn **Inspect → Data** và tên/labels thực tế của series, thay vì đoán rằng mọi datasource có một cột `service` nhìn thấy được.

Một số SQL plugin nhận cột đặc biệt tên `metric` theo quy ước riêng ở chế độ Time series. Với dữ liệu hiện đại, ưu tiên dùng nhãn/dimension được định nghĩa rõ và kiểm tra kết quả, không dựa vào hành vi cột `metric` để suy đoán chung cho mọi plugin.

## 4. Khi nào dùng dạng dài, khi nào dùng dạng rộng?

| Tiêu chí | Long | Wide | Multi-frame |
| --- | --- | --- | --- |
| Bố cục | `time, dimension, value` trên nhiều hàng | Một `time` chung, nhiều cột numeric | Một frame chứa một series |
| Thêm service/route | Xuất hiện thêm giá trị dimension | Thường cần thêm field/cột | Thêm frame/series |
| Timestamp giữa các series | Có thể lặp lại ở nhiều hàng | Phải căn chỉnh trên trục time chung | Mỗi series có trục time riêng |
| Dữ liệu thưa | Bỏ hàng không có mẫu | Dùng `null` cho ô thiếu | Series không có mẫu ở thời điểm thiếu |
| Truy vấn SQL nhóm theo service | Tự nhiên và dễ mở rộng | Cần pivot/cột hóa các service | Có thể do datasource trả các frames riêng |
| Dùng cho Time series | Có thể cần plugin/Grafana chuyển về series phù hợp | Trực tiếp phù hợp nếu time + các numeric fields hợp lệ | Trực tiếp phù hợp với các frames riêng |
| Số service rất lớn/biến động | Dễ trả hàng nhưng vẫn có nguy cơ quá nhiều series | Có thể tạo quá nhiều cột | Có thể tạo quá nhiều frames |
| Phục vụ bảng tổng hợp có nhiều dimensions | Phù hợp để nhóm/lọc theo dimensions | Dễ so sánh số cố định các series | Thường hợp khi mỗi series cần dữ liệu thời gian riêng |

**Chọn theo mục tiêu hiển thị và nguồn dữ liệu:** với hai hoặc ba chỉ số ổn định cần so sánh song song, wide thường dễ đọc; với số lượng service thay đổi theo truy vấn, long thuận tiện hơn ở lớp SQL rồi chuyển sang series trong Grafana; với Prometheus, hãy giữ labels để phân biệt series mà không bắt buộc pivot thành cột SQL.

Không phải cứ có nhiều field numeric là tốt. Một panel chứa 100 routes có thể khó đọc và tiêu tốn tài nguyên, dù được biểu diễn dưới dạng long hay wide.

## 5. Truy vấn SQL tạo dữ liệu dạng dài

Giả sử PostgreSQL có bảng **minh họa** `request_measurements` với các cột:

| Cột | Kiểu gợi ý | Ý nghĩa |
| --- | --- | --- |
| `recorded_at` | `timestamptz` | Thời điểm quan sát request |
| `service` | `text` | Thành phần xử lý |
| `duration_ms` | `double precision` | Thời lượng xử lý request tính bằng ms |

Muốn tính **trung bình độ trễ theo từng phút và từng service**, trả về kết quả dạng dài trong phạm vi Grafana chọn:

```sql
-- PostgreSQL; giả định datasource hỗ trợ macro $__timeFilter.
SELECT
  date_trunc('minute', recorded_at) AS "time",
  service,
  AVG(duration_ms)::double precision AS "value_ms"
FROM request_measurements
WHERE $__timeFilter(recorded_at)
  AND service IN ('api', 'worker')
GROUP BY 1, 2
ORDER BY 1 ASC, 2 ASC;
```

Kết quả có nhiều hàng cùng `time` vì các service có chung mốc phút. **Sắp theo thời gian tăng dần** rất quan trọng đối với các time series SQL datasource và quá trình chuyển long sang wide. Chọn **Format = Time series** trong editor SQL nếu plugin yêu cầu và quan sát dữ liệu trong Explore/Inspect.

Ở truy vấn trên, `AVG` là phép tổng hợp đã được quyết định: mỗi cặp `(minute, service)` còn một hàng. Nếu service có hàng nghìn request trong phút, đây là **trung bình duration** của chúng, **không phải p95**. Tên panel cần phản ánh chính xác ý nghĩa và đơn vị, chẳng hạn `Average request duration (ms)`.

**Lưu ý thời gian:** `date_trunc('minute', recorded_at)` trên PostgreSQL dùng cách xử lý timezone phù hợp với kiểu dữ liệu và session; hãy xác nhận múi giờ hiển thị ở Grafana, múi giờ của dữ liệu và ranh giới bucket. Timestamp trong datasource phải được diễn giải nhất quán; không tự gán timezone chỉ bằng cách đổi nhãn panel.

## 6. Truy vấn SQL chuyển thành dạng rộng (pivot)

Nếu chỉ có hai service cố định, SQL PostgreSQL có thể trả một cột cho mỗi series:

```sql
WITH minute_service AS (
  SELECT
    date_trunc('minute', recorded_at) AS "time",
    service,
    AVG(duration_ms)::double precision AS avg_duration_ms
  FROM request_measurements
  WHERE $__timeFilter(recorded_at)
    AND service IN ('api', 'worker')
  GROUP BY 1, 2
)
SELECT
  "time",
  MAX(avg_duration_ms) FILTER (WHERE service = 'api') AS "api_ms",
  MAX(avg_duration_ms) FILTER (WHERE service = 'worker') AS "worker_ms"
FROM minute_service
GROUP BY "time"
ORDER BY "time" ASC;
```

Ở đây, CTE `minute_service` đã đảm bảo **tối đa một giá trị cho mỗi cặp (time, service)**. Phép `MAX` trong phần pivot chỉ lấy giá trị duy nhất còn lại, **không có ý nghĩa là muốn lấy độ trễ lớn nhất của các request**. Nếu bỏ phép tổng hợp ban đầu và dùng `MAX` trực tiếp trên raw events, kết quả sẽ đổi thành metric khác.

Ưu điểm của wide SQL là schema đầu ra rõ: `time`, `api_ms`, `worker_ms`. Nhược điểm là muốn thêm service thứ ba phải thay câu SQL hoặc tạo pivot động phức tạp. Với số service lớn/biến động, không nên biến dashboard thành query sinh hàng trăm cột chỉ để vẽ vài series.

**Không cần pivot SQL trong mọi tình huống.** Nhiều Grafana datasource có thể chuẩn hóa kết quả long vào định dạng time series phù hợp cho visualization. Chỉ pivot ở SQL khi có mục đích rõ (schema cố định, tính toán nguồn, chi phí xử lý) hoặc khi plugin/transformations của môi trường yêu cầu.

## 7. Chuyển đổi trong Grafana: Prepare time series và các phép biến đổi khác

Khi query trả về bảng chưa ở hình dạng mà visualization mong muốn, xem **Explore → Table view** hoặc **Panel editor → Inspect/Data**, sau đó đánh giá khả năng dùng **Transformations**. Tùy phiên bản, transformation **Prepare time series** có thể chuyển giữa các định dạng **Wide time series**, **Long time series**, **Multi-frame time series**.

Một quy trình kiểm tra:

1. **Mở kết quả gốc:** xác nhận đâu là field `time`, đâu là numeric field, đâu là dimension. Đừng bắt đầu bằng việc thay màu/legend khi query còn sai.
2. **Kiểm tra khóa series:** với long format mẫu, khóa dự kiến là `(time, service)`; mỗi khóa phải có một giá trị sau các phép tổng hợp cần thiết.
3. **Sắp xếp theo thời gian:** truy vấn SQL trả time tăng dần; kiểm tra format timestamp hợp lệ và timezone.
4. **Chọn Prepare time series nếu có:** thử **Wide** để có trục time dùng chung; thử **Multi-frame** để quan sát từng series độc lập. Quan sát field name và labels sau biến đổi.
5. **Đối chiếu kết quả:** 10:01 phải có `api=135` và `worker=null/missing`; không xuất hiện `worker=0` nếu nguồn không hề trả mẫu đó.
6. **Kiểm tra panel Time series:** đồ thị phải có đúng hai series, không phải mười đường vì ghép nhãn sai. Sau đó đặt unit là mili giây và legend rõ ràng.

Những transformation có mục đích khác:

| Transformation | Mục đích phù hợp | Điều dễ hiểu sai |
| --- | --- | --- |
| **Prepare time series** | Chuyển giữa các hình dạng time series được hỗ trợ | Không tự sửa dữ liệu nguồn có timestamp/khóa trùng hoặc metric sai |
| **Labels to fields** | Đưa labels của series vào các fields/cột để phân tích/hiển thị | Có thể dẫn đến bước merge/join cần kiểm tra căn chỉnh thời gian |
| **Rows to fields** | Chuyển các giá trị ở hàng thành field, hữu ích với bảng/tập số liệu cụ thể | Không đương nhiên là công cụ pivot time series phù hợp cho mọi tập long |
| **Join by field** | Ghép dữ liệu theo khóa như time | Join sai loại/khác độ phân giải có thể tạo null hoặc nhân hàng |
| **Organize fields** | Đổi tên, sắp xếp, ẩn fields | Chỉ giải quyết trình bày; không tự tổng hợp lại dữ liệu |
| **Reduce** | Rút series thành last/mean/max/min hoặc thống kê tương ứng | Mất trục thời gian; không còn là lịch sử từng điểm |

Nếu transformation tên khác hoặc không khả dụng, hãy dùng khả năng đổi shape của **datasource query** hoặc plugin phù hợp. Khi cần tính toán giá trị thực như `rate`, histogram quantile, tỷ lệ lỗi, ưu tiên thực hiện ở backend truy vấn bằng phép toán đúng ngữ nghĩa trước khi biến đổi định dạng.

### 7.1. Điểm tinh tế: time series có thể là nhiều frame

Trong Grafana, hai đường trên Time series không có nghĩa dữ liệu nhất định được gửi lên dưới dạng **một bảng wide**. Một plugin có thể trả **hai frame độc lập** hoặc hai fields có labels. Cần xem **Inspect → Data** và metadata, đặc biệt khi kết hợp nhiều queries hoặc datasources. Dạng biểu đồ hiển thị và cấu trúc frame bên dưới là hai chuyện cần phân biệt.

## 8. Labels trong Prometheus không giống cột dimension SQL

Prometheus lưu chuỗi thời gian theo **metric name + tập labels**. Ví dụ, hai series có thể là:

```text
http_requests_total{service="api",environment="prod",status="200"}
http_requests_total{service="worker",environment="prod",status="200"}
```

Nếu muốn xem request/giây cho mỗi service, dùng truy vấn minh họa (giả định counter và labels tồn tại):

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Kết quả tạo **một series theo từng giá trị label `service`**, tức tương đương ý nghĩa với việc group-by `service` trong bảng long. Grafana Prometheus datasource có thể trả các frames/fields với labels để Time series vẽ các đường; bạn **không cần** chuyển metric trong Prometheus thành bảng SQL wide.

Ở panel, đặt legend bằng label thực có (ví dụ `{{service}}` nếu cách cấu hình legend của datasource hỗ trợ) và dùng biến `$service` khi muốn lọc. Nếu bật multi-select, matcher regex `service=~"$service"` có thể phù hợp hơn `service="$service"`, tùy thiết lập variable và phiên bản.

**Đừng đánh đồng định dạng với toán học:** `rate()` tính tốc độ cho counter và xử lý reset trước khi `sum by`. Các series độ trễ p95 từ histogram không thể cộng/trung bình tùy ý chỉ vì đã đưa về một cột wide. Hãy làm phép tổng hợp histogram ở Prometheus đúng cách trước khi hiển thị.

## 9. Timestamp, độ phân giải, giá trị thiếu và kiểu dữ liệu

Chuyển long ↔ wide thường thất bại hoặc gây sai lệch không phải vì “lệnh pivot”, mà vì dữ liệu chưa có **khóa thời gian và series** rõ ràng.

### 9.1. Timestamp không đồng bộ

Giả sử `api` báo ở 10:00:00 và 10:00:15 còn `worker` báo ở 10:00:05 và 10:00:20. Hai series có thể hợp lệ dù không có mẫu tại cùng một giây. Nếu pivot theo **timestamp chính xác**, bảng wide có thể có bốn hàng và nhiều ô `null`. Nếu cần so sánh theo phút, phải quyết định cách **bucket/aggregate** phù hợp trước khi pivot; không chỉ cắt bỏ giây để ghép bừa mẫu dữ liệu.

Với nguồn metrics theo cửa sổ lấy mẫu, cần phân biệt:

- **Resampling/aggregation:** gom nhiều điểm vào bucket theo quy tắc như mean, sum hoặc last; thay đổi độ phân giải và có thể thay đổi ý nghĩa phép đo.
- **Alignment/join:** đặt các series trên trục thời gian chung; không mặc nhiên tạo thêm giá trị tại thời điểm thiếu.
- **Interpolation/connect null values:** cách vẽ nối qua khoảng trống (nếu được cấu hình) có thể khiến người đọc tưởng có phép đo ở nơi thực ra không có dữ liệu.

### 9.2. Khóa trùng

Đây là bảng dữ liệu **chưa được tổng hợp**:

| time | service | duration_ms |
| --- | --- | ---: |
| 10:00 | api | 100 |
| 10:00 | api | 140 |
| 10:00 | worker | 200 |

Hai hàng `api` cùng 10:00 là hai observations, không phải hai cột tùy ý. Nếu mục tiêu là **độ trễ trung bình mỗi phút**, phải `AVG` chúng để thành 120 trước khi pivot. Nếu mục tiêu là **số request**, cần `COUNT`; nếu muốn **p95**, phải tính phân vị từ đúng dữ liệu/phân phối. Việc lấy `MAX` hay “last” để loại duplicate có thể vô tình tạo một metric khác.

### 9.3. `null` không giống `0`

| Giá trị | Ý nghĩa có thể có | Cách xử lý |
| --- | --- | --- |
| `0` | Một mẫu đo hợp lệ bằng không, ví dụ request/giây thực sự bằng 0 khi đã ghi nhận | Giữ nguyên nếu đo lường xác nhận |
| `NULL` hoặc thiếu hàng | Không có mẫu phù hợp ở thời điểm đó, query hoặc pipeline không trả dữ liệu | Kiểm tra scrape gaps, time range, labels, retention trước khi quyết định điền |
| `NaN` / `+Inf` | Kết quả phép tính không hữu hạn, ví dụ phép chia mẫu số bằng 0 | Kiểm tra ngữ nghĩa truy vấn và data quality |
| Giá trị cũ được giữ lại | Gauge/step hoặc phương pháp fill/last có thể làm biểu đồ liên tục | Ghi rõ quy tắc fill; không coi là phép đo mới |

Trong một tình huống incident, tự thay `null` bằng `0` có thể khiến dashboard báo “không lỗi” trong khi việc thu thập metrics đang ngừng. Với panel có fill hoặc tùy chọn **Connect null values**, cần hiểu đó là **lựa chọn hiển thị**, không phải bằng chứng hệ thống thực sự ổn định trong khoảng trống.

## 10. Không biến dữ liệu logs và traces thô thành time series bằng cách đổi shape

Trong một hệ thống quan sát đầy đủ:

- **Prometheus/metrics** cung cấp những series số theo thời gian; long/wide/multi-frame là các cách tổ chức phù hợp để vẽ chúng.
- **Loki/logs** thường trả các dòng log với timestamp, nội dung và labels; đây là **sự kiện văn bản**, không tự động là một series số. Muốn vẽ log-rate, cần truy vấn tổng hợp số lượng/số dòng mỗi đơn vị thời gian theo LogQL hoặc công cụ tương đương.
- **Tempo/traces** chứa traces/spans có start, end, duration, attributes và quan hệ cha–con; đây là dữ liệu phân tán có cấu trúc, không phải bảng chuỗi thời gian chỉ vì mỗi span có timestamp.

Ví dụ đếm **dòng log** chứa chuỗi `error` theo giây, chia theo nhãn `service_name` (giả định labels và Loki có dữ liệu):

```logql
sum by (service_name) (
  rate({service_name=~"api|worker"} |= "error" [5m])
)
```

Kết quả là chuỗi thời gian numeric có thể vẽ bằng Time series theo service. Nhưng đó là **log lines per second**, không chắc bằng số request thất bại/giây: một request có thể phát nhiều log hoặc không phát log. Query có `[5m]` cố định để minh họa; khi dùng trên dashboard, cân nhắc khoảng đủ mẫu tương ứng tần suất log và resolution thực tế.

Liên kết signals không yêu cầu ép logs, traces và metrics vào cùng một wide table. Grafana thường hiệu quả hơn khi dùng panel metrics để phát hiện bất thường, sau đó **data links/Explore** sang logs hoặc trace ID cụ thể trong Tempo. Những liên kết này cần môi trường có labels/trace ID, quyền truy cập và datasource tương ứng.

## 11. Cardinality, kích thước panel và độ tin cậy của dữ liệu

Dạng long cho phép thêm nhiều giá trị dimension một cách dễ dàng, nhưng điều đó có thể tạo **rất nhiều series** khi render. Wide biến các tổ hợp dimension thành **rất nhiều cột**; multi-frame tạo rất nhiều frames. Cả ba có thể tốn tài nguyên khi số tổ hợp lớn.

Ví dụ bạn có 20 services, 5 regions, 6 status groups và 100 routes đã chuẩn hóa: số tổ hợp lý thuyết là `20 × 5 × 6 × 100 = 60.000`. Không có ý nghĩa đưa 60.000 đường vào một panel chỉ vì query chạy được. Nên lọc theo environment/service quan trọng, giữ top N có ngữ nghĩa, làm dashboard chi tiết riêng cho route hoặc chủ động tổng hợp theo chiều cần thiết.

Tránh dùng `request_id`, `trace_id`, `user_id` hoặc URL chứa ID động làm metric labels vì cardinality tăng quá mạnh. Các ID này hữu ích hơn trong logs/traces và liên kết điều tra. Nếu chuyển long → wide theo nhãn có cardinality cao, nguy cơ phình to số cột/series vẫn còn; phép pivot **không làm giảm cardinality**.

**Kiểm tra chi phí query và panel:** phạm vi thời gian, số series, interval của query, refresh rate và số transformations. Ưu tiên tính toán đúng ở datasource (PromQL/SQL/LogQL) rồi chuyển shape vừa đủ cho visualization. Không sửa vấn đề hiệu năng bằng cách bỏ bừa những series có ý nghĩa vận hành.

## 12. Thực hành tại Grafana: từ dữ liệu dài đến hai đường thời gian

Bài thực hành này dùng bảng dữ liệu minh họa ở phần 2 hoặc datasource SQL thực tế có các cột tương đương. Không cần tạo mới cơ sở dữ liệu nếu môi trường không cho phép; có thể thực hiện bằng cách **đọc kết quả mẫu** và đối chiếu với truy vấn trong Explore.

### Bước 1: Xác định đầu ra mong đợi

Vẽ hai đường **Average request duration (ms)** cho `api` và `worker`, khoảng thời gian bao gồm 10:00–10:02. Tại 10:01, series `worker` không có mẫu. Viết ra các giá trị dự kiến để có chuẩn đối chiếu sau transformations.

### Bước 2: Kiểm tra query trong Explore

Chọn datasource SQL phù hợp và chạy truy vấn **long** ở phần 5, thay bảng/cột bằng tên thực trong môi trường. Nếu datasource yêu cầu chọn **Format = Time series**, bật chế độ đó. Xem **Table view** hoặc **Query inspector** nếu có để nhận diện `time`, `service`, `value_ms`; kiểm tra unit (ms), phạm vi thời gian và số hàng.

Nếu không có SQL datasource, trong Explore chọn Prometheus và thử PromQL ở phần 8 với metrics/labels thực có, rồi quan sát nhiều series được định danh theo `service`. Đây là nhánh thực hành thay thế để học cách biểu diễn series, **không cho ra đúng số latency minh họa**.

### Bước 3: Thêm panel Time series

Tạo dashboard thực hành hoặc bản sao có quyền sửa. Thêm visualization **Time series** với query đã thử. Nếu panel tự nhận được nhiều series, không cần ép chuyển shape bằng tay; nếu nó chỉ hiển thị dữ liệu như bảng hoặc nhận sai series, kiểm tra **Prepare time series** và cấu hình datasource. Chọn legend có service, đặt title và unit `milliseconds (ms)` cho độ trễ.

### Bước 4: Đối chiếu long và wide

Thử query **wide** ở phần 6 trong cùng datasource. Kiểm tra rằng mỗi timestamp có một hàng, tên fields `api_ms`/`worker_ms` đúng, và vẫn có năm điểm đo tương đương. Nếu dùng transformations, mở dữ liệu sau chuyển đổi để kiểm tra số rows/fields và các giá trị `null`.

Không đánh giá bằng việc hai biểu đồ “trông giống nhau” ở mức zoom lớn: cần đọc **mẫu cụ thể** và legend, nhất là vị trí thiếu dữ liệu.

### Bước 5: Thử tác động của dữ liệu thiếu

Quan sát `worker` ở 10:01 trong Table view/Inspect. Thử tùy chọn nối khoảng trống nếu visualization cung cấp, sau đó tắt đi và so sánh. Ghi rõ vì sao hình vẽ có thể liền mạch nhưng **nguồn không hề có mẫu** ở 10:01. Không bật chế độ tự điền 0 nếu chưa có yêu cầu đo lường phù hợp.

### Bước 6: Lưu và đọc lại

Lưu dashboard trong không gian thực hành, tải lại và xác nhận panel vẫn có đúng query, đơn vị, hai series và nhãn. Nếu dashboard được quản lý qua provisioning, cần đi theo quy trình sửa nguồn cấu hình hoặc dùng bản sao có quyền lưu; thay đổi trong editor chưa chắc được giữ sau reload.

## 13. Case study: panel báo độ trễ worker về 0 trong giờ cao điểm

Giả sử trong sự cố thanh toán, dashboard thể hiện `api` đang chậm lên, nhưng `worker` lại giảm về 0 từ 10:01. Đội vận hành ban đầu nghĩ worker đã xử lý nhanh hơn. Khi kiểm tra dữ liệu gốc dạng dài, họ thấy chỉ có ba hàng `api` và hai hàng `worker`; **không có bản ghi worker tại 10:01**. Một phép chuyển dạng rộng hoặc fill value ở panel đã thay khoảng trống thành 0 và làm người xem hiểu sai.

Cách xử lý đúng:

1. Mở **Inspect/Data** và kiểm tra `time, service, value` của query gốc; xác nhận 10:01 không có giá trị worker.
2. Kiểm tra pipeline thu thập: instrumentation của worker, scrape jobs, labels mới, truy vấn lọc, tenant, time range hoặc backend retention.
3. Chỉnh cách biểu diễn để **giữ missing/null** trừ khi có quy tắc fill mang ý nghĩa nghiệp vụ được xác nhận.
4. Dùng logs Loki và traces Tempo để xem worker có đang xử lý, retry hay chờ dependency trong khoảng trống; **không suy từ một điểm thiếu rằng worker bị dừng**.
5. Sau khi sửa nguyên nhân, kiểm tra lại cả dữ liệu nguồn và biểu đồ, bổ sung giám sát cho việc mất series nếu cần.

Một biến thể khác: dữ liệu raw có hai hàng cùng `(10:00, api)`, nhưng phép pivot dùng `MAX` thay vì `AVG` làm giá trị thành 140 thay vì 120. Đây là **sai metric**, không phải lỗi vẽ; phải xác nhận định nghĩa độ trễ rồi sửa phép tổng hợp ở query.

## 14. Sai lầm thường gặp và cách tránh

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Xem long/wide như hai loại metric khác nhau | Đổi ý nghĩa số liệu khi pivot | Giữ nguyên định nghĩa phép đo và đối chiếu từng mẫu |
| Nghĩ một Time series panel luôn nhận một wide table | Khó hiểu fields/labels từ datasource | Kiểm tra DataFrame, field metadata và multi-frame |
| Pivot mà không xử lý khóa `(time, series)` trùng | Mất điểm hoặc lấy nhầm max/last | Tổng hợp đúng nghiệp vụ trước khi pivot |
| Đưa mọi timestamp khác nhau thành cùng một bucket tùy ý | Sai căn chỉnh và làm mờ spike | Quy định độ phân giải và phép tổng hợp |
| Điền `null` bằng `0` không kiểm chứng | Che mất scrape gap hoặc lỗi pipeline | Giữ missing, điều tra nguyên nhân |
| Trung bình các p95 của từng instance | Phân vị tổng hợp sai | Tổng hợp histogram theo đúng loại metric ở backend |
| Dùng transformation chỉ để “chữa” query sai | Biểu đồ nhìn hợp lý nhưng số liệu sai | Kiểm tra truy vấn và đơn vị trước |
| Vẽ quá nhiều series do labels động | Chậm, khó đọc, cardinality cao | Lọc dimension hợp lý, tránh ID động |
| Coi log lines là request errors | Đếm trùng hoặc bỏ sót lỗi | Định nghĩa đúng mẫu số và đo thất bại bằng metric/SLI |
| Quên xem Inspect sau conversion | Bỏ qua field name, metadata và missing data | Đọc lại dữ liệu theo thời điểm/series |

## 15. Checklist và bài tập tự đánh giá

Trước khi dùng một time series panel để ra quyết định vận hành, hãy trả lời:

- [ ] Dữ liệu có **time field** hợp lệ, giá trị numeric và **series key** rõ ràng?
- [ ] Tôi biết series được định danh bằng **string dimension**, **field labels** hay **mỗi field/frame riêng**?
- [ ] Nếu từ long sang wide, mỗi `(time, series)` có **tối đa một giá trị** sau tổng hợp?
- [ ] Tôi đã kiểm tra **timestamp lệch**, timezone, resolution, `null` và giá trị 0?
- [ ] Query có đúng định nghĩa metric (mean, sum, rate, p95...) trước khi chuyển shape?
- [ ] Legend và đơn vị cho phép phân biệt các series mà không đọc mã truy vấn?
- [ ] Tôi đã xem **Explore/Inspect Data** thay vì chỉ nhìn đồ thị?
- [ ] Số series, refresh và transformations ở mức đủ dùng cho mục đích dashboard?

**Bài tập tự làm:** dùng dữ liệu `api` và `worker` của phần 2, (1) viết lại bảng long thành wide, (2) nêu số hàng, số cột và vị trí `null`, (3) bổ sung thêm một điểm `worker=210` tại 10:01 rồi so sánh hai biểu diễn, (4) bổ sung thêm một hàng `api=125` cùng 10:00 và giải thích vì sao cần chọn quy tắc aggregation trước khi pivot, (5) đề xuất cách tổ chức panel khi số service tăng từ 2 lên 200. Cuối cùng, nêu **một tình huống** trong đó transformations giúp hiển thị rõ hơn và **một tình huống** chỉ có sửa phép tính ở datasource mới đảm bảo số liệu đúng.

**Ghi nhớ:** long và wide là **hình dạng biểu diễn**. Điều quyết định một dashboard Grafana có đáng tin hay không là **định nghĩa metric, khóa series, trục thời gian, dữ liệu thiếu và phép tổng hợp**; transformations chỉ hữu ích khi những điều đó được kiểm tra đúng.

