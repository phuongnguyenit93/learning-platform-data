# Thứ tự áp dụng và quan hệ đầu vào, đầu ra giữa các bước

Một panel Grafana có thể truy vấn đúng dữ liệu nhưng vẫn hiển thị kết quả sai nếu chuỗi **Transformations** được sắp không hợp lý. Ví dụ: người trực muốn thấy **hai dịch vụ có tỷ lệ HTTP 5xx cao nhất**. Nếu áp dụng **Limit = 2** trước **Sort by error rate giảm dần**, Grafana có thể giữ hai dịch vụ đầu tiên của dữ liệu thô, rồi chỉ sắp xếp trong hai dịch vụ đó. Khi đổi thứ tự thành **Sort → Limit**, bảng mới chọn được hai dịch vụ có tỷ lệ lỗi cao nhất trong tập đã nhận. Vấn đề không nằm ở màu hay đơn vị, mà ở **đầu ra của bước trước trở thành đầu vào của bước sau**.

Bài học thuộc chương **Biến đổi dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module, Grafana được dùng để thiết kế dashboard truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học còn sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Nội dung này tập trung vào **mô hình pipeline, kiểu dữ liệu đầu vào/đầu ra, sự phụ thuộc về thứ tự và cách kiểm chứng từng bước** trong trình biên tập panel Grafana.

Sau khi học, bạn có thể:

- Diễn giải pipeline transformations như một chuỗi hàm có thứ tự, không phải danh sách các nút chỉnh sửa độc lập.
- Nhận diện đầu vào/đầu ra ở mức **data frame, fields, hàng, labels và timestamps**.
- Chọn đúng thứ tự khi cần **Labels to fields, Join by field, Add field from calculation, Organize fields, Filter, Sort by, Limit, Reduce**.
- Phát hiện khi một bước làm mất field, đổi grain, tăng/giảm số hàng hoặc khiến bước sau không còn dữ liệu thích hợp.
- Phân biệt transformations của panel với **truy vấn ở nguồn**, **Grafana server-side expressions**, **field options** và **alerting**.
- Kiểm tra các tình huống **null, No data, nhiều frames, timestamp không khớp, phép chia cho 0** và sai khác do zoom.
- Thiết kế một bảng sức khỏe dịch vụ có thể tái hiện, cùng bài thực hành đổi thứ tự transformations để quan sát hệ quả.

## 1. Nguyên lý quan trọng nhất: kết quả của bước trước là dữ liệu của bước sau

Transformations của Grafana xử lý những **data frames** nhận được từ query hoặc từ một bước xử lý trước đó. Chúng tạo ra cấu trúc hay giá trị trung gian dùng cho bước kế tiếp và cuối cùng cho visualization.

Giả sử một panel có các transformations được cấu hình theo thứ tự:

```text
Kết quả truy vấn A/B/C
  ↓
T1. Labels to fields
  ↓
T2. Join by field theo service
  ↓
T3. Add field from calculation
  ↓
T4. Organize fields
  ↓
T5. Sort by
  ↓
T6. Limit
  ↓
Table panel + field options
```

Về mặt khái niệm:

\[
D_0=\operatorname{QueryResults}(A,B,C),\qquad
D_i=T_i(D_{i-1}),\qquad
\operatorname{Panel}=\operatorname{Render}(D_n).
\]

Đây là ký pháp giải thích thứ tự, **không phải cú pháp Grafana**. Mỗi `D_i` có thể gồm **một hoặc nhiều data frames**; từng transformation có thể đọc một số frames, kết hợp chúng, trả nhiều frames, đổi field types hoặc làm giảm số hàng. Không phải transformation nào cũng là ánh xạ một bảng đầu vào sang một bảng đầu ra.

```mermaid
flowchart TD
    A["Query A: HTTP requests/s"] --> Q["Các data frames từ query"]
    B["Query B: HTTP 5xx/s"] --> Q
    C["Query C: p95 latency"] --> Q
    Q --> T1["T1: Chuẩn hóa labels thành fields"]
    T1 --> T2["T2: Join theo service"]
    T2 --> T3["T3: Tính error_ratio từ hai cột"]
    T3 --> T4["T4: Chọn/đổi tên các cột"]
    T4 --> T5["T5: Sort giảm dần theo error_ratio"]
    T5 --> T6["T6: Limit Top 2"]
    T6 --> V["Table: hai dịch vụ ưu tiên điều tra"]
```

**Nếu thứ tự các bước thay đổi, cấu trúc và tập giá trị đầu ra có thể thay đổi.** Hai transformations `T_a`, `T_b` nói chung không giao hoán:

\[
T_b(T_a(D))\neq T_a(T_b(D)).
\]

Một vài cặp thao tác có thể cho cùng kết quả với dữ liệu đơn giản; không được mặc định điều đó đúng cho mọi frames.

## 2. Đọc đầu vào và đầu ra ở mức data frame

Grafana không chỉ truyền một bảng Markdown từ query tới panel. Dữ liệu thường đi qua **data frames**, mỗi frame có các **fields** như Time, Value, labels và metadata.

### 2.1. Frame, field, row, series, label

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Data frame** | Một cấu trúc kết quả chứa các fields và các giá trị tương ứng | Frame cho rate của dịch vụ |
| **Field** | Cột có tên, kiểu dữ liệu và có thể có labels/config | `Time`, `Value`, `service` |
| **Row** | Các giá trị ở cùng vị trí trong một frame | `checkout, 120` |
| **Time series** | Một trường giá trị theo thời gian, thường có Time và nhãn | `requests/s` theo `service=checkout` |
| **Labels** | Thuộc tính gắn với series/field | `service`, `environment`, `instance` |
| **Ref ID** | Định danh query trong panel | `A`, `B`, `C` |
| **Transformation** | Bước nhận frames và phát kết quả đã biến đổi | Join, Reduce, Organize |

**Ref ID không phải tên cột.** Query `A` có thể trả nhiều series hoặc fields. Một transform muốn dùng field số của A cần xác định field được trả về, không chỉ suy “`A` là cột số duy nhất”. Những tên mặc định như `Value`, `Value #A` hoặc alias cụ thể có thể khác theo data source và cách format query.

### 2.2. Instant query và range query sinh đầu vào khác nhau

Ví dụ truy vấn Prometheus theo `service`:

```promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
```

Ở chế độ **Instant**, kết quả thường tương ứng một giá trị theo mỗi series tại **thời điểm đánh giá**. Ở chế độ **Range**, kết quả gồm các điểm theo **nhiều timestamps**. Khi muốn Table “một hàng mỗi service ở hiện tại”, Instant hoặc một phép Reduce được chọn rõ ràng thường phù hợp hơn việc đưa mọi điểm thời gian vào Join.

Không xem `Last not null` trên range query là đồng nghĩa với Instant: nó có thể giữ **giá trị cũ nhất gần cuối còn tồn tại trong frame** khi các mẫu mới đã mất. Với bảng vận hành, độ mới telemetry phải được quan sát độc lập.

### 2.3. Mỗi bước có một “hợp đồng đầu vào” riêng

Một transformation có thể cần:

- **Một field số** để tính toán, hoặc hai fields số để chia.
- **Một field khóa** như `service` để join.
- **Một field thời gian** để ghép theo timestamp.
- **Một frame** để sắp xếp hoặc tổ chức cột, thay vì một tập frames chưa ghép.
- **Kiểu dữ liệu xác định**: số để tính, string để làm khóa, time để căn mốc.

Nếu đầu ra trước đó đã xóa field khóa, chuyển số thành string hoặc gộp nhiều hàng thành một hàng, bước tiếp theo có thể **không chạy được, không thấy field trong selector hoặc chạy nhưng sai ý nghĩa**.

## 3. Một ví dụ xuyên suốt: Table sức khỏe dịch vụ

Mục tiêu là tạo bảng có mỗi **service một hàng** và các cột:

```text
service | requests_per_sec | errors_per_sec | error_ratio | p95_latency_seconds
```

Trong ví dụ lab này, tất cả chỉ số đều đo cùng **environment=lab** và cùng cửa sổ tính. Dữ liệu sau đây **giả lập để giải thích pipeline**, không phải số đọc từ hệ thống production.

### 3.1. Các bảng đầu vào đã chuẩn hóa

Query A trả tốc độ tổng request:

| service | requests_per_sec |
| --- | ---: |
| inventory | 80 |
| payment | 30 |
| checkout | 120 |
| catalog | 200 |

Query B trả tốc độ HTTP 5xx:

| service | errors_per_sec |
| --- | ---: |
| inventory | 2 |
| payment | 0.6 |
| checkout | 6 |
| catalog | 0.2 |

Query C trả p95 latency theo giây:

| service | p95_latency_seconds |
| --- | ---: |
| inventory | 0.42 |
| payment | 0.25 |
| checkout | 1.2 |
| catalog | 0.13 |

Trong dữ liệu ví dụ, thứ tự ban đầu cố ý **không theo mức lỗi**. Với mỗi hàng, tỷ lệ lỗi là tốc độ lỗi chia cho tốc độ tổng:

| service | requests/s | errors/s | error_ratio | p95 |
| --- | ---: | ---: | ---: | ---: |
| inventory | 80 | 2 | 2,5% | 420 ms |
| payment | 30 | 0,6 | 2% | 250 ms |
| checkout | 120 | 6 | 5% | 1.200 ms |
| catalog | 200 | 0,2 | 0,1% | 130 ms |

Hai dịch vụ có tỷ lệ lỗi cao nhất là **checkout** và **inventory**. Pipeline cần tạo đúng kết quả này ngay cả khi các queries trả rows theo một thứ tự khác.

### 3.2. Query A: request rate

Giả sử Prometheus có counter `http_requests_total` với labels `service`, `environment` và `status`:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

Kết quả mỗi service có đơn vị **requests/giây**, không phải tổng request tích lũy. `rate` tính trên từng series counter trước, rồi `sum` theo service để không cộng các counter thô có thể reset độc lập.

### 3.3. Query B: HTTP 5xx rate

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

Đơn vị là **HTTP 5xx responses/giây** theo định nghĩa metric. Tốc độ lỗi `0.6` có thể hợp lệ vì `rate` trả **ước lượng tốc độ trung bình**, không phải số nguyên sự kiện trong một giây riêng lẻ.

Nếu service không có series 5xx vì instrumentation chỉ xuất series sau khi từng xuất hiện lỗi, B có thể **thiếu cả hàng**. Không tự kết luận nó bằng 0; cần xác minh semantics nguồn và phép đo. Đây là lý do phải xem **kiểu join** và chính sách null trước khi tính tỷ lệ.

### 3.4. Query C: p95 của classic histogram

Nếu metric `http_request_duration_seconds_bucket` là classic histogram với label `le`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

Kết quả là **p95 ước lượng theo giây**, không phải milliseconds mặc định. Classic histogram phải gộp buckets phù hợp trước khi tính quantile; không lấy trung bình các giá trị p95 của từng pod để suy ra p95 toàn service. Native histogram dùng phương pháp query khác tùy nguồn.

**Điều kiện để so các cột A/B/C:** service ở cùng môi trường/tenant, cùng thời điểm đánh giá và cửa sổ có ngữ nghĩa tương đương; không để một query âm thầm lọc cluster khác hoặc dùng mốc thời gian khác.

## 4. Bản đồ các bước và quan hệ đầu vào–đầu ra

| Bước | Đầu vào cần có | Đầu ra được kỳ vọng | Tác động quan trọng |
| --- | --- | --- | --- |
| **Query A/B/C** | Prometheus metrics và selectors | Nhiều series/frames có labels và values | Định nghĩa số đo và grain nguồn |
| **Labels to fields** (nếu cần) | Fields có labels `service` | `service` thành field/cột cho bảng | Có thể thay số frames/cột; cần kiểm tra merge |
| **Join by field** | Các frames có field khóa `service` | Một bảng kết hợp các chỉ số trên cùng hàng | Có thể giữ/bỏ hàng hoặc nhân hàng nếu khóa sai |
| **Convert field type** (nếu cần) | Field số đang là string | Field Number phù hợp | Có thể tạo null khi chuyển đổi thất bại |
| **Add field from calculation** | Hai field số `errors_per_sec` và `requests_per_sec` | Field `error_ratio = errors / requests` | Phụ thuộc sự tồn tại, kiểu và ý nghĩa của hai fields |
| **Organize fields** | Frame có những cột muốn hiển thị | Chọn/đổi tên/sắp thứ tự các cột | Có thể ẩn hoặc xóa khóa/field bước sau cần |
| **Sort by** | Field `error_ratio` là số | Rows sắp từ lỗi cao đến thấp | Quyết định vị trí hàng, thường không đổi tập hàng |
| **Limit** | Bảng đã sắp xếp | Chỉ giữ N hàng đầu | Làm mất các hàng ngoài N |
| **Field options** | Các fields cuối | Unit, decimals, thresholds, display names | Chủ yếu tác động trình bày, không thay query nguồn |

Không nhất thiết mọi panel cần toàn bộ những bước này. **Ít bước nhất nhưng đúng ngữ nghĩa** thường dễ duy trì hơn một pipeline dài với nhiều transformations bù trừ lẫn nhau.

### 4.1. Vẽ hợp đồng dữ liệu ở các chặng chính

```text
Trước Join (khái niệm):
  Frame A: service, requests_per_sec
  Frame B: service, errors_per_sec
  Frame C: service, p95_latency_seconds

Sau Join:
  Frame J: service, requests_per_sec, errors_per_sec, p95_latency_seconds

Sau Calculation:
  Frame K: service, requests_per_sec, errors_per_sec,
           p95_latency_seconds, error_ratio

Sau Organize:
  Frame O: service, requests_per_sec, errors_per_sec,
           error_ratio, p95_latency_seconds

Sau Sort giảm dần theo error_ratio:
  checkout, inventory, payment, catalog

Sau Limit 2:
  checkout, inventory
```

Đây là **schema mong muốn**, không khẳng định rằng Grafana tự trả đúng các tên fields này. Tên, số frames, kiểu fields và cách labels được biểu diễn phụ thuộc data source, Query Format và các transformations đã chọn. Hãy dùng **Inspect → Data** và trạng thái từng bước để xác nhận.

## 5. Labels to fields phải đi trước một Join cần cột khóa

Prometheus thường trả các series có label metadata như `service="checkout"`, trong khi nhiều thao tác ghép bảng cần thấy một **field tên `service`**. Khi cần, transformation **Labels to fields** giúp biểu diễn labels thành fields phục vụ các bước sau.

### 5.1. Một dữ liệu có thể có nhiều cách biểu diễn

Ví dụ series đầu vào:

```text
metric value: 120
labels: {service="checkout", environment="lab"}
refId: A
```

Đầu ra dạng bảng **có thể** cần đạt:

| service | Value |
| --- | ---: |
| checkout | 120 |

Nếu query B cũng trả `Value`, hai fields cùng tên phải được **phân biệt theo nguồn hoặc đổi tên rõ ràng** trước khi tính `errors/requests`. Có thể dùng alias từ query, cơ chế đặt tên field của datasource hoặc transformations phù hợp; cách làm cụ thể tùy phiên bản.

### 5.2. Không mặc định Labels to fields luôn tạo đúng một frame

Transformation **Labels to fields** có thể hoạt động cùng các bước merge/chuẩn hóa nội bộ theo dạng dữ liệu, tạo nhiều cột hoặc gộp dữ liệu khác với mong đợi. Khi có nhiều query results:

1. Kiểm tra dạng dữ liệu ngay sau Query A/B/C.
2. Bật Labels to fields khi thật sự cần chuyển labels thành field khóa.
3. Xem **có bao nhiêu data frames** và cột nào xuất hiện sau bước này.
4. Xác định field `service` có ổn định, đủ phân biệt và không bị mất không.
5. Nếu các bảng đã đúng định dạng sẵn, **bỏ bước dư thừa** thay vì chuyển rồi lại chuyển ngược.

### 5.3. Đừng chuyển nhãn thành khóa quá rộng

Nếu hai environments đều có service `checkout`, join chỉ theo `service` có thể trộn lab và production. Khi đó cần khóa có ngữ nghĩa `(environment, service)` hoặc giới hạn query về **một environment**. Tùy phiên bản, Join by field có thể không hỗ trợ mọi kiểu khóa phức hợp trực tiếp; có thể chuẩn hóa/ghép khóa tại nguồn hoặc chọn một grain đơn giản có bảo đảm.

## 6. Join by field thay đổi số hàng và cấu trúc bảng

**Join** kết hợp dữ liệu từ những frames khác nhau theo khóa. Đây là một bước hay tạo ra **thay đổi cấu trúc lớn** và là nguyên nhân phổ biến khiến các phép tính ở bước sau sai.

### 6.1. Join theo service, không theo Time, khi muốn một hàng mỗi service

| Mục tiêu | Khóa hợp lý | Hậu quả khi chọn sai |
| --- | --- | --- |
| Bảng hiện tại: mỗi service một hàng | `service` (và phạm vi môi trường đã cố định) | Join theo Time có thể ghép service khác nhau tại một timestamp |
| Bảng theo thời điểm: mỗi timestamp một hàng | `Time` | Join theo service có thể tạo nhiều dòng/khó căn giờ |
| Bảng service × region | Khóa có cả `service` và `region` | Join chỉ theo service có thể trộn các regions |
| Logs theo trace | `trace_id` nếu dữ liệu thực sự có khóa hợp lệ | Ghép theo service sẽ trộn nhiều requests thành một |

Query Prometheus **Instant** thường thuận lợi cho bảng hiện tại. Với **Range**, mỗi service có nhiều điểm theo thời gian; join chỉ theo service dễ tạo nhiều hàng hoặc làm mờ mối quan hệ timestamp. Phải giảm về một giá trị mỗi service theo quy tắc đã chọn, hoặc thiết kế join theo thời gian và grain rõ ràng.

### 6.2. Inner join, outer join và hàng thiếu

Giả sử Query A:

| service | requests_per_sec |
| --- | ---: |
| checkout | 120 |
| inventory | 80 |
| catalog | 200 |

Query B:

| service | errors_per_sec |
| --- | ---: |
| checkout | 6 |
| inventory | 2 |

Với kiểu **inner join** theo `service`, `catalog` có thể biến mất vì không có bản ghi tương ứng trong B:

| service | requests_per_sec | errors_per_sec |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| inventory | 80 | 2 |

Với kiểu **outer join** thích hợp, bạn có thể giữ `catalog` và thấy:

| service | requests_per_sec | errors_per_sec |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| inventory | 80 | 2 |
| catalog | 200 | — |

Ô trống là **thiếu dữ liệu từ query B**, không được tự biến thành `0 errors/s` nếu instrumentation/nguồn chưa chứng minh ý nghĩa đó. Inner join có thể tạo bảng rất “sạch” nhưng bỏ mất đúng dịch vụ đang thiếu telemetry.

### 6.3. Join không đúng grain có thể nhân hàng

Nếu A trả hai rows cho checkout theo `instance`, B chỉ có một row checkout, join theo `service` có thể tạo nhiều hàng checkout hoặc kết quả không mong muốn theo kiểu join. Ví dụ:

```text
A:
  checkout, pod-1, 65 req/s
  checkout, pod-2, 55 req/s
B:
  checkout, 6 errors/s
```

Trước khi join, cần đưa A về **một hàng theo service** bằng `sum by(service)` ở Prometheus hoặc phép tổng hợp được định nghĩa rõ. Chỉ **ẩn cột instance** trong Table không giúp khắc phục việc dữ liệu đã bị nhân hàng.

### 6.4. Join không có nghĩa đã đồng bộ thời gian

Nếu A có rate window 5 phút được đánh giá tại 10:05 nhưng B có giá trị ở 10:03, ghép theo service không làm hai phép đo trở nên đồng thời. Tương tự, nếu một nguồn ingest trễ, join không khôi phục được các mẫu đã thiếu. Trước khi tính tỷ lệ liên nguồn, thống nhất **mốc đánh giá và cửa sổ**.

### 6.5. Khi nào không nên Join trong panel?

Nếu một tỷ lệ lỗi là KPI quan trọng dùng ở nhiều nơi, có thể tính ngay trong PromQL hoặc recording rule rồi để query trả một series `error_ratio`. Cách này giảm các bước cần đồng bộ/ghép ở panel và thuận tiện tái sử dụng trong alerting. Panel transformations phù hợp nhất cho **tổ chức dữ liệu phục vụ hiển thị** hoặc phép tính trình bày đã kiểm tra, không mặc định là tầng tính toán chính cho toàn bộ SLI.

## 7. Add field from calculation phải nhận được các fields đúng kiểu

Sau Join, ta có **hai fields số cùng một hàng**: `requests_per_sec` và `errors_per_sec`. Lúc này **Add field from calculation** có thể tạo một field tính từ hai fields đã tồn tại.

Ví dụ công thức:

\[
\operatorname{error\_ratio}
=\frac{\operatorname{errors\_per\_sec}}
       {\operatorname{requests\_per\_sec}}.
\]

Các values minh họa:

| service | requests_per_sec | errors_per_sec | error_ratio |
| --- | ---: | ---: | ---: |
| inventory | 80 | 2 | 0.025 |
| payment | 30 | 0.6 | 0.020 |
| checkout | 120 | 6 | 0.050 |
| catalog | 200 | 0.2 | 0.001 |

### 7.1. Cần tính sau khi hai cột đã ở cùng một frame

Nếu Add field from calculation được đặt **trước Join**, A và B vẫn có thể ở những frames độc lập; phép chia `errors_per_sec / requests_per_sec` chưa có đủ hai field ở **một hàng có khóa đúng**. Panel có thể không cho chọn một field, tạo nhiều kết quả, hoặc áp phép tính lên field khác dự kiến.

Một chuỗi có thể kiểm thử:

```text
ĐÚNG VỚI BẢNG MẪU:
  Normalize → Join → Add field from calculation → Organize

NGUY HIỂM NẾU CHƯA XÁC MINH:
  Add field from calculation → Join
```

Việc một phiên bản hỗ trợ tính toán across frames trong một số chế độ **không** là căn cứ để bỏ qua điều kiện các Values phải được căn theo khóa và thời gian.

### 7.2. Kiểm tra kiểu Number thay vì String

Trường hợp datasource SQL, CSV hoặc JSON plugin trả `"120"` (string) thay vì `120` (number), phép tính có thể không hoạt động như mong đợi. Khi đó:

1. Xem kiểu field trong Inspect → Data.
2. Nếu được hỗ trợ, dùng **Convert field type** để tạo Number.
3. Kiểm tra những chuỗi không chuyển được, giá trị có dấu phẩy phân cách thập phân và null.
4. Chỉ thêm phép tính sau khi đã xác nhận cả tử và mẫu là số.

Không được dựa vào việc Table **định dạng giống số** để khẳng định field đã có kiểu Number.

### 7.3. Mẫu số bằng 0, null hoặc thiếu field

Với requests/s = 0 và errors/s = 0, tỷ lệ `0/0` **không xác định**. Nếu `requests_per_sec` là null, phép chia cũng không thể kết luận tỷ lệ. Kết quả có thể trở thành NaN, không hữu hạn hoặc null tùy data frames/transform, cần kiểm tra và hiển thị theo chính sách:

| Tình huống | Kết luận hợp lý | Không nên hiển thị |
| --- | --- | --- |
| Requests/s > 0, errors/s = 0 được đo đủ | Error ratio = 0 theo số liệu | “Không có lỗi trong mọi hệ thống khác” |
| Requests/s = 0, errors/s = 0 | Không xác định theo 0/0 | Tự động “0% lỗi” |
| Requests/s > 0, errors/s thiếu | Không đủ thông tin về tử số | Tự động “0% lỗi” |
| Requests/s thiếu hoặc query lỗi | Không đủ thông tin về mẫu số | Tỷ lệ được coi là hợp lệ |

Với **SLI/SLO**, nên tính từ các counter cùng tập sự kiện và cửa sổ ở nguồn, kiểm tra trường hợp thiếu sample, thay vì chỉ dùng No value = `0%` để làm bảng trông tốt.

### 7.4. Đặt tên field tính toán và đơn vị

Đổi tên đầu ra thành `error_ratio` hoặc “5xx ratio”, đặt unit **Percent (0.0–1.0)** nếu công thức trả giá trị `0.05` tương ứng 5%. Min=0, Max=1 thường hợp lý nếu cần Gauge/Bar gauge tỷ lệ. Unit và thresholds là cách **trình bày**, không sửa phép tính A/B đã tạo trước đó.

Nếu query hoặc transformation đã nhân 100, kết quả là `5`, cần dùng kiểu percent 0–100. Không đặt thresholds `5` lên một field còn ở thang 0–1 rồi kết luận cảnh báo không phát sinh.

## 8. Organize fields và Filter fields: sắp xếp đúng lúc để không phá bước sau

**Organize fields** thường dùng để chọn, đổi tên, ẩn và sắp thứ tự fields trong bảng cuối. **Filter fields by name** cho phép giữ/bỏ fields theo tên hoặc điều kiện phù hợp. Cả hai có thể làm thay đổi **schema** mà transformation tiếp theo nhận.

### 8.1. Thứ tự nên làm

```text
Join:
  service, requests_per_sec, errors_per_sec, p95_latency_seconds

Add calculation:
  service, requests_per_sec, errors_per_sec,
  p95_latency_seconds, error_ratio

Organize:
  service, requests_per_sec, errors_per_sec,
  error_ratio, p95_latency_seconds
```

Nếu Organize/Filter loại bỏ `errors_per_sec` trước khi tính `error_ratio`, Add field from calculation không còn đầu vào. Nếu xóa `service` trước Join, không còn khóa ghép. Một phép ẩn field để trình bày **không được đặt trước bước vẫn cần field đó**, trừ khi dùng tính năng giữ field nội bộ riêng và đã kiểm chứng.

### 8.2. Tên field sau đổi có thể làm các bước sau mất tham chiếu

Giả sử phép Calculate đang tham chiếu `requests_per_sec`. Nếu một bước Organize đặt trước nó và đổi tên field thành “Requests/s”, cấu hình tính toán có thể vẫn tìm tên cũ hoặc phải cập nhật lựa chọn field tùy phiên bản. Hãy quyết định **một bộ tên kỹ thuật ổn định** cho các bước tính, rồi đổi sang tên dễ đọc ở cuối.

Tương tự, Field overrides theo tên field có thể ngừng khớp sau khi đổi alias/transform. Chỉ đổi tên cột “p95_latency_seconds” thành “p95 (ms)” **không tự nhân 1000**; unit và giá trị phải được chuyển đổi đúng.

### 8.3. Một số transformations cần đầu vào một frame

**Organize fields by name** trong nhiều ngữ cảnh được thiết kế cho một frame kết quả, và có thể thông báo hoặc không hoạt động như dự định khi panel còn nhiều frames. Nếu panel có các query A/B/C riêng biệt:

1. Xác định trước có thật sự cần **Join/Merge** thành một frame không.
2. Kiểm tra số frames sau Join.
3. Chỉ sau đó mới Organize để đổi tên hoặc ẩn các cột.

Không cố dùng Organize như một phép **Join ẩn**. Nó không tự hiểu quan hệ theo `service`.

### 8.4. Chọn field nào được giữ cho drilldown?

Có thể ẩn field kỹ thuật khỏi Table cuối (ví dụ environment hoặc service ID) nhưng data links vẫn cần thông số định danh. Việc field bị **xóa khỏi kết quả transformation** có thể khiến link không còn giá trị để nội suy. Trước khi bỏ:

- Xác định link dùng biến dashboard `${service}`, field `service` hay label của series.
- Kiểm tra link trên hai hàng hoặc hai services khác nhau.
- Giữ khóa cần thiết đến lúc mọi phép tính và data links đã được kiểm chứng.
- Không đưa dữ liệu nhạy cảm vào fields chỉ để dùng trong link nếu quyền truy cập không phù hợp.

## 9. Sort by → Limit: ví dụ kinh điển về thứ tự không giao hoán

Trở lại dữ liệu đầu ra sau calculation (thứ tự nguồn chưa được sắp):

| Thứ tự ban đầu | service | error_ratio |
| ---: | --- | ---: |
| 1 | inventory | 2,5% |
| 2 | payment | 2% |
| 3 | checkout | 5% |
| 4 | catalog | 0,1% |

**Mục tiêu:** hiển thị **hai dịch vụ có error ratio cao nhất**.

### 9.1. Sai: Limit 2 rồi mới Sort by

1. `Limit = 2` giữ **inventory** và **payment**.
2. `Sort by error_ratio descending` chỉ sắp hai hàng đó.

Kết quả:

| service | 5xx ratio |
| --- | ---: |
| inventory | 2,5% |
| payment | 2% |

**Checkout 5% đã bị loại trước khi sắp xếp**, nên nó không thể tự quay lại ở bước sau. Bảng Top 2 này sai, dù mỗi giá trị vẫn đúng.

### 9.2. Đúng: Sort by rồi mới Limit

1. `Sort by error_ratio descending` sắp toàn bộ bốn hàng.
2. `Limit = 2` giữ hai hàng đầu sau sort.

Kết quả:

| service | 5xx ratio |
| --- | ---: |
| checkout | 5% |
| inventory | 2,5% |

Đây mới là **Top 2** trong tập các hàng đã được truy vấn. Nhưng nếu Prometheus query đã dùng `topk` trước đó, Table chỉ có thể chọn trong **tập đã được backend gửi đến**; Sort/Limit không khôi phục các dịch vụ đã bị loại ở nguồn.

### 9.3. Kiểm tra đúng kiểu và đúng hướng

- `error_ratio` phải là Number chứ không phải chuỗi `"5%"` nếu muốn sort số.
- Chọn **descending** khi muốn cao nhất, **ascending** khi muốn thấp nhất.
- Xác định cách xử lý null/NaN trong thứ tự: một giá trị thiếu không được mặc định đứng đầu như mức lỗi nghiêm trọng nhất nếu chưa có chính sách.
- Tiêu đề panel nên ghi “Top 2 services by measured 5xx ratio” hoặc tiếng Việt tương đương, không gọi là “Tất cả dịch vụ”.

## 10. Reduce, Group by và thứ tự biến đổi làm đổi grain

Một số transformations không chỉ đổi tên fields mà còn **thay số hàng và đơn vị quan sát**. Đặt chúng sai chỗ có thể làm mất khả năng Join hoặc thay ý nghĩa thống kê.

### 10.1. Reduce: nhiều điểm thành một kết quả

Một range query có thể trả:

| Time | service | requests/s |
| --- | --- | ---: |
| 10:00 | checkout | 100 |
| 10:01 | checkout | 120 |
| 10:02 | checkout | 80 |

Giả sử cần “requests/s trung bình theo **những điểm query trả về** trong khoảng”. Một Reduce Mean phù hợp trên chuỗi được chọn có thể cho giá trị `100 req/s`. Nhưng:

- Đây là trung bình các mẫu/điểm **được trả về**, có thể không chính xác là trung bình có trọng số theo thời gian nếu các khoảng đo hoặc query step không đều.
- Reduce Total của ba điểm `100 + 120 + 80 = 300` **không phải 300 requests**, vì mỗi điểm là **requests/giây**.
- Reduce Last not null có thể giữ số cũ nếu cuối range không còn sample; muốn “hiện tại” cần kiểm tra freshness.

**Reduce** có các mode/kiểu đầu ra khác nhau theo phiên bản, chẳng hạn **Series to rows** hoặc **Reduce fields**, nên sau bước này có thể xuất hiện một bảng mới với fields `Field`, `Last`, `Mean`, v.v. Các bước Organize, Join hoặc Calculation cần được đặt theo **schema thực sau Reduce**, không theo schema trước đó.

### 10.2. Reduce trước hay sau Join?

Giả sử hai range queries A và B theo từng service. Có hai thiết kế có thể đúng nếu được định nghĩa rõ:

**Thiết kế 1 — Giảm theo từng service trước, rồi Join theo service**

```text
A range (service × time) → Reduce A theo service
B range (service × time) → Reduce B theo service
→ Join cùng service → Calculate ratio từ hai số đã giảm
```

Thiết kế này cần một cách Reduce/transform thực tế giữ được khóa `service` và tương quan theo service. Nó thường **không tương đương** với tính tỷ lệ theo từng timestamp rồi lấy trung bình.

**Thiết kế 2 — Join theo Time + service, rồi tính ratio theo từng thời điểm, sau đó Reduce**

```text
A range + B range
→ Căn timestamp và service
→ Calculate ratio tại từng mốc
→ Reduce trên chuỗi tỷ lệ
```

Thiết kế 2 trả lời câu hỏi khác. Nó có thể tạo **trung bình các tỷ lệ ở các mốc** chứ không phải tỷ lệ lỗi có trọng số theo tổng traffic. Khi traffic khác nhau giữa các mốc, hai cách cho kết quả rất khác.

### 10.3. Ví dụ sai khi lấy trung bình các tỷ lệ

Trong hai khoảng thời gian:

| Khoảng | Requests | Errors | Error ratio |
| --- | ---: | ---: | ---: |
| Phút 1 | 10 | 1 | 10% |
| Phút 2 | 1.000 | 20 | 2% |

Trung bình đơn giản hai tỷ lệ là:

\[
\frac{10\%+2\%}{2}=6\%.
\]

Nhưng tỷ lệ tính trên **tổng sự kiện** là:

\[
\frac{1+20}{10+1000}
=\frac{21}{1010}
\approx 2.08\%.
\]

Vì vậy, **Mean(error_ratio series)** không luôn bằng **Sum(errors) / Sum(requests)**. Khi định nghĩa SLI toàn kỳ, ưu tiên phép tính từ **các counter/increases hoặc các tổng có cùng phạm vi** ở nguồn thay vì ghép các phép Mean có nghĩa khác.

### 10.4. Group by có thể làm mất cột khóa chi tiết

**Group by** tập hợp các rows theo một hoặc vài fields rồi áp phép tổng hợp lên những fields khác. Ví dụ dữ liệu theo `service + route`:

| service | route | errors_per_sec |
| --- | --- | ---: |
| checkout | /orders | 4 |
| checkout | /payments | 2 |
| inventory | /stock | 1 |

Group by `service` với **Sum errors_per_sec** cho:

| service | errors_per_sec |
| --- | ---: |
| checkout | 6 |
| inventory | 1 |

Sau bước này, field `route` không còn đại diện cho một hàng duy nhất. Một bước sau muốn Join theo route sẽ thiếu khóa hoặc sai grain. **Group trước nếu mục tiêu là service-level; giữ route nếu mục tiêu là route-level.**

### 10.5. Đừng nhầm aggregate có ý nghĩa khác nhau

- **Sum(rate theo pod)** có thể là tổng tốc độ của service nếu các pod đếm request không trùng.
- **Mean(latency p95 theo pod)** không phải p95 toàn service.
- **Count(rows)** sau một phép Limit đếm các hàng đã được giữ, không phải mọi hàng từ nguồn.
- **Reduce Total** của rate series không tự là tổng sự kiện trong time range.
- **Max của gauge trên từng pod rồi cộng** không nhất thiết là đỉnh tổng gauge của cả service tại một thời điểm.

Chọn thứ tự transformations phải bắt đầu từ câu hỏi **“một hàng/series cuối đại diện cho gì?”**, không chỉ từ thao tác có sẵn trong menu.

## 11. Filter và điều kiện áp dụng: sớm hay muộn cho kết quả khác nhau

Các bước **Filter fields by name**, **Filter data by values**, **Filter data by query RefID** hoặc những cơ chế lọc tương đương (tên và tính năng có thể khác theo phiên bản/plugin) có tác động riêng:

- **Lọc fields:** đổi schema, có thể xóa field mà Join/Calculation cần.
- **Lọc rows theo values:** đổi tập đối tượng/quan sát trước hoặc sau phép tính.
- **Lọc theo query Ref ID:** chọn frames từ một tập query results trước khi các transformations khác xử lý.

### 11.1. Lọc theo điều kiện cần tính sau phép tính

Mục tiêu: chỉ hiển thị services có `error_ratio >= 0.02`. Nếu error_ratio chưa tồn tại trước Add field from calculation, Filter data by values **không có field cần lọc**. Một thứ tự thích hợp:

```text
Join → Calculate error_ratio → Filter error_ratio >= 0.02
     → Sort giảm dần → Limit
```

Nếu filter theo `errors_per_sec > 2` **trước calculation**, đây lại là câu hỏi khác: “dịch vụ có tốc độ lỗi vượt 2/s”, không phải “dịch vụ có tỷ lệ lỗi từ 2%”.

### 11.2. Lọc theo một trường trước Join có thể làm đổi tập hàng

Giả sử A có các service checkout/inventory/payment, còn B có mỗi checkout/inventory. Nếu bạn áp dụng một filter chỉ giữ một số frames/rows của A rồi Join kiểu inner:

- Một số services có thể mất trước khi Join.
- Các services còn lại có thể mất tiếp vì B không có đối tượng tương ứng.
- Table cuối thiếu hàng không chứng minh chúng không tồn tại hoặc không có lỗi.

Nếu mục tiêu là bảng đầy đủ các services được kỳ vọng, nên có **nguồn danh mục** hoặc dữ liệu được truy vấn đầy đủ và chọn kiểu Join phù hợp. Một Transformation chỉ giữ “những hàng có lỗi” có thể hữu ích cho bảng ưu tiên, nhưng phải ghi rõ tiêu đề/phạm vi.

### 11.3. Filter by query Ref ID phải được đặt ở đúng chặng

Một panel có Query A/B/C. Nếu mục tiêu là **Join cả ba**, áp Filter by query Ref ID chỉ giữ A **trước Join** có thể loại B/C khỏi pipeline, khiến không còn fields errors/p95.

Ngược lại, khi một panel muốn hiển thị **chỉ Query C**, lọc bớt A/B ở đầu pipeline có thể hợp lý. Đặt filter này sau khi frames đã được Join có thể không còn ý nghĩa giống trước vì kết quả mới không giữ cấu trúc/metadata Ref ID theo cách bạn kỳ vọng.

**Nguyên tắc:** filter theo Ref ID tác động tới **tập kết quả truy vấn**, không phải một phép chọn field “`errors_per_sec`” trong một bảng đã Join. Luôn kiểm tra điều kiện lọc còn khớp với frames tại vị trí áp dụng hay không.

### 11.4. Filter tại nguồn và Filter trong panel khác nhau về chi phí

Ví dụ Query Prometheus:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      service=~"checkout|inventory"
    }[$__rate_interval]
  )
)
```

Chỉ lấy hai services ngay tại **nguồn** có thể giảm lượng series phải truy vấn/truyền về so với lấy mọi services rồi dùng Filter data by values trong panel. Transformations hoạt động trên **kết quả đã nhận**, nên việc ẩn hàng sau query không tự giảm công việc Prometheus đã thực hiện.

Tuy nhiên, đừng lọc tại nguồn quá sớm khiến bạn không còn biết những services nào **bị loại khỏi Top N** hoặc mất telemetry. Mục tiêu dữ liệu và hiệu năng phải được cân bằng, có ghi rõ phạm vi.

## 12. Thời gian cũng là khóa đầu vào

Nhiều sự cố transformation xảy ra vì người tạo nghĩ hai giá trị có cùng `service` thì đủ điều kiện đem chia. Với time series, chúng còn có **timestamp/cửa sổ tính**.

### 12.1. Ví dụ Query A và B không cùng mốc

Query A:

| Time (UTC) | service | requests_per_sec |
| --- | --- | ---: |
| 10:00:00 | checkout | 100 |
| 10:01:00 | checkout | 120 |
| 10:02:00 | checkout | 80 |

Query B:

| Time (UTC) | service | errors_per_sec |
| --- | --- | ---: |
| 10:00:30 | checkout | 5 |
| 10:01:30 | checkout | 6 |
| 10:02:30 | checkout | 2 |

Nếu Join theo **Time** với điều kiện khớp timestamp chính xác, các mốc trên không trùng nhau; kết quả có thể chứa nhiều null hoặc các hàng không ghép được. Nếu Join chỉ theo `service`, có thể có nhiều cặp kết hợp không còn tương ứng cùng thời điểm. Không được tùy ý chia `5/100`, `6/120` rồi coi là tỷ lệ tại một mốc đã thống nhất.

### 12.2. Cần quyết định một trong hai cách

**Cách A — Tính cùng thời điểm tại nguồn:** dùng cùng data source và query range options/step, hoặc tính trực tiếp một PromQL expression có tử và mẫu đánh giá theo cùng timestamp:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

**Cách B — Chuẩn hóa time series trước khi ghép:** khi nguồn/phiên bản hỗ trợ, cần một cơ chế resampling/căn mốc được định nghĩa rõ. Tùy trường hợp, Grafana server-side **Expressions Resample** hoặc bước xử lý dữ liệu phù hợp có thể giúp căn timestamps, nhưng đó là **tầng xử lý khác** với panel transformations và phải kiểm tra dữ liệu đã được căn đúng trước khi tính.

Một phương pháp đơn giản hơn cho bảng tình trạng hiện tại là dùng **Instant query** ở cùng thời điểm đánh giá rồi Join theo service, như ví dụ xuyên suốt.

### 12.3. Query step khác rate window

- **Step:** khoảng cách giữa các lần đánh giá của range query.
- **Rate window:** khoảng lịch sử mà `rate(counter[5m])` hoặc `rate(counter[$__rate_interval])` sử dụng để ước lượng tốc độ.
- **Dashboard time range:** toàn khoảng From/To mà người trực chọn.
- **Ingest/scrape cadence:** nhịp dữ liệu thực đến backend.

Join/Reduce ở panel **không sửa được** một rate window đã quá ngắn so với scrape interval hay một series bị thiếu mẫu. Khi zoom làm `$__rate_interval` hoặc step đổi, số liệu cuối trong Table có thể thay đổi vì **query đầu vào thay đổi**, ngay cả khi không sửa transformations.

### 12.4. “Last” phải được hiểu trong ngữ cảnh thời gian

`Last` thường chọn giá trị cuối của dữ liệu đã trả về. `Last not null` có thể chọn mẫu hợp lệ cuối ở một timestamp cũ. Khi tạo Table “dịch vụ hiện tại”, đặt cột freshness hoặc xem timestamp cuối đủ tin cậy. Nếu từ 10:10 tới 10:20 không có metric, không nên dùng giá trị 10:10 làm “tình trạng 10:20” mà không ghi rõ.

## 13. Transformations trên logs/traces: schema và grain khác metrics

Grafana có thể xử lý bảng từ Loki hoặc một data source trace/tìm kiếm khi dữ liệu được trả thành fields phù hợp. Tuy nhiên, **số dòng log**, **số spans**, **số requests** và **số services** không phải một grain.

### 13.1. LogQL: parse rồi mới tổ chức/đếm

Giả sử Loki chứa log lines JSON cho checkout với các trường `route`, `status`, `duration_ms`, `trace_id`. Query ví dụ:

```logql
{service_name="checkout", environment="lab"}
  | json
  | status >= 500
```

Ý nghĩa cú pháp/filter phụ thuộc kiểu dữ liệu `status` được parse thực tế và LogQL được hỗ trợ. Kết quả có thể là **log entries** chứ không tự trở thành các fields `route/status/duration_ms/trace_id` sẵn trong Table. Trước khi áp Organize/Sort, phải xem schema trong Inspect → Data và dùng bước **Extract fields** hoặc khả năng tương ứng khi cần.

Một chuỗi khái niệm:

```text
Loki logs → Parse/extract các fields có thật
          → Convert status/duration thành Number (nếu cần)
          → Filter status >= 500
          → Organize: Time, route, status, duration_ms, trace_id
          → Sort theo Time
          → Table hoặc log list
```

Nếu bạn **Limit 100** trước Sort theo thời điểm, kết quả có thể là 100 bản ghi theo thứ tự nguồn, **không chắc** là 100 logs mới nhất trong tất cả logs có sẵn. Hơn nữa, Loki có thể áp **line limits và backend filters trước khi data frame tới Grafana**, nên ngay cả Sort → Limit trong panel cũng chỉ chọn từ tập đã được backend trả về.

**Không dùng số rows của Table làm tổng request lỗi** nếu ứng dụng có thể ghi nhiều/mất log cho một request. Muốn đếm log phù hợp, LogQL metric query như `count_over_time` trả **số log lines**, không tự là HTTP error count.

### 13.2. Tempo: tìm trace không có nghĩa tìm được mọi request

Ví dụ TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

Một kết quả tìm traces có thể chứa Trace ID, start time, duration và các attributes khác tùy phiên bản Grafana/Tempo. Transformations có thể giúp lọc/organize một bảng kết quả đã được plugin trả về, nhưng **không tái dựng được** các spans/requests bị sampling hoặc ngoài retention.

**Vấn đề thứ tự:** Filter data by values theo `duration` chỉ có ý nghĩa sau khi field duration đã tồn tại đúng kiểu và đơn vị. Sort theo duration trước khi chuyển Number có thể làm kết quả giống so chuỗi `"900"` và `"1200"`, dẫn tới thứ tự sai. Khi có schema không ổn định, luôn kiểm tra bước parse/type conversion.

### 13.3. Tránh Join bừa metrics với traces/logs

Một metric row theo `service` có thể tổng hợp **hàng nghìn requests**; một log row hay trace row thường là **một sự kiện/trace cụ thể**. Join hai bảng chỉ theo service có thể nhân hàng và khiến người trực tưởng một trace đại diện cho mọi request.

Nếu muốn liên kết tín hiệu, thường dùng **data links/drilldown** để đi từ service metrics sang logs trong cùng thời gian, rồi từ một log có `trace_id` hợp lệ tới Tempo. Chỉ Join trực tiếp khi có **khóa và grain tương thích**, ví dụ một tập bản ghi có cùng trace ID và đủ quyền/semantics.

## 14. Thứ tự transforms và hiệu năng dashboard

Một pipeline đúng ngữ nghĩa vẫn có thể quá tốn tài nguyên nếu số frames/rows rất lớn.

### 14.1. Chi phí thay đổi theo vị trí transform

| Cách làm | Tác động |
| --- | --- |
| Lọc `environment` ngay trong PromQL | Giảm dữ liệu mà backend cần lấy/trả nếu được tối ưu phù hợp |
| Lấy nhiều series rồi Filter trong panel | Backend đã trả dữ liệu; filter chỉ giảm đầu vào các bước sau |
| Group by ở nguồn trước khi truyền | Có thể giảm cardinality và số rows/series được chuyển |
| Join các frames rất lớn trước khi giảm grain | Có thể tạo nhiều kết quả trung gian và làm panel chậm |
| Chọn Limit 10 trước Sort để giảm chi phí | Có thể **sai Top 10**; không đánh đổi ngữ nghĩa cho tốc độ |
| Sort rồi Limit từ tập kết quả đủ | Đúng Top N trong tập đã nhận, nhưng backend vẫn có thể trả nhiều rows |

Khi muốn Top N thật sự ở quy mô lớn, cân nhắc thực hiện sắp xếp/giới hạn ngay trong query ở nguồn, ví dụ PromQL `topk` với expression thích hợp, rồi kiểm tra câu hỏi nghiệp vụ và giới hạn của truy vấn. Một bảng “Top N từ query” không tự chứng minh mọi dịch vụ ở toàn tổ chức đều được đo đầy đủ.

### 14.2. Một số phép tính nên chạy gần nguồn

**Tỷ lệ lỗi**, **request rate**, **các bucket histograms** và **SLO/SLI** thường có lợi khi được định nghĩa ở Prometheus hoặc recording rules nếu tái sử dụng nhiều nơi. Điều này giúp:

- Tránh Join/Calculate lặp ở hàng chục panels.
- Kiểm soát phép tính trước khi chọn Format/Unit.
- Dùng lại cùng công thức cho Grafana-managed alert rules khi nguồn và rule hỗ trợ.
- Kiểm tra bằng query ở Explore và chia sẻ với đồng đội.

Panel transformations thích hợp để **đổi bố cục, trình bày và xử lý nhẹ tại panel**. Việc một trường hiển thị đúng ở Table không đồng nghĩa Grafana-managed alerting sẽ nhìn thấy nó.

### 14.3. Transformations của panel khác server-side expressions

| Tầng | Chạy ở đâu theo khái niệm | Ví dụ | Liên hệ với alerting |
| --- | --- | --- | --- |
| **Data source query** | Backend như Prometheus/Loki/Tempo | PromQL `rate`, LogQL `count_over_time` | Có thể dùng trong alert rule theo khả năng data source/rule |
| **Grafana server-side expressions** | Tầng expression của Grafana khi được hỗ trợ | Math, Reduce, Resample | Có thể dùng trong Grafana-managed alerting theo cấu hình |
| **Panel transformations** | Pipeline dữ liệu/hiển thị của panel | Join, Organize, Filter, Sort, Add field | Không tự trở thành các bước đánh giá alert rule |
| **Field options** | Tầng định dạng field của panel | Unit, Min/Max, No value, thresholds hiển thị | Không tự định nghĩa alert logic |

Đừng nhầm menu **Reduce transformation** trong panel với **Reduce expression** phía alerting chỉ vì tên gần giống. Hai cơ chế có data models và phạm vi thực thi khác nhau. Khi một dashboard và alert khác số, kiểm tra queries, evaluation times, windows và cách reduce ở đúng tầng.

### 14.4. Chú ý số biến thể qua provisioning

Dashboard có thể được triển khai qua JSON/provisioning. Sau nâng cấp Grafana hoặc plugin:

- Query Format/Instant/Range có thể làm frames có schema khác.
- Tên field sau transformation, alias và Ref ID có thể thay.
- Một transformation không còn tìm được field mà nó dự kiến nhận.
- Join/Organize ở phiên bản mới có thể phát sinh thêm/mất cột hoặc thay cách hiển thị.
- Data links có thể mất field khóa nếu biến đổi xóa field đó.

Việc import JSON thành công không bảo đảm **hợp đồng input/output** của từng bước còn đúng. Hãy kiểm tra **Inspect → Data** và một bộ dữ liệu đối chứng sau deployment.

## 15. Quy trình kiểm thử từng bước trong Grafana

Các mục menu như **Edit panel**, **Transformations**, **Inspect → Data**, **Query Inspector** và khả năng tạm ẩn/disable từng transform có thể khác theo phiên bản Grafana. Dùng nguyên tắc sau thay cho việc ghi nhớ vị trí nút.

### 15.1. Trước khi thêm transform

1. **Viết mục tiêu đầu ra**: một hàng mỗi service, có RPS, 5xx ratio và p95.
2. **Xem query A/B/C độc lập** trong Explore hoặc phần inspect query.
3. Ghi **số frames**, tên/kiểu fields, labels, timestamps, số hàng/series của từng query.
4. Xác nhận các nguồn đo cùng environment, time range, service grain và đơn vị.
5. Đối chiếu ít nhất **hai service** và một trường hợp không có dữ liệu.

### 15.2. Sau mỗi transform: so hợp đồng đầu vào/đầu ra

Ghi mẫu bảng kiểm:

| Bước | Số frames trước → sau | Các fields trước → sau | Số hàng trước → sau | Điều cần kiểm chứng |
| --- | --- | --- | --- | --- |
| Labels to fields | … | labels → cột `service` | … | ID/nhãn vẫn đúng |
| Join by field | … | A/B/C → chung một bảng | … | Không nhân/mất hàng ngoài ý định |
| Convert field type | … | string → number | … | Không tạo null ngoài dự kiến |
| Add calculation | … | thêm `error_ratio` | … | 6/120 = 0.05 ở checkout |
| Organize | … | đổi tên/chọn cột | … | Không xóa field cần cho link |
| Sort by | … | cùng fields | … | Checkout đứng trước inventory |
| Limit | … | cùng fields | N → 2 | Chỉ còn Top 2 đúng |

Nếu một bước không cho xem kết quả trung gian trực tiếp, có thể tạm **disable** các bước sau hoặc dùng một bản panel lab riêng trong phạm vi được phép, kiểm tra ở từng chặng; tránh sửa dashboard production đang phục vụ ca trực.

### 15.3. Một bộ dữ liệu đối chứng tốt cần có gì?

Chỉ thử các hàng có đủ dữ liệu dễ bỏ sót lỗi. Nên có tối thiểu:

- Một service **traffic cao, lỗi cao**: checkout.
- Một service **traffic vừa, lỗi trung bình**: inventory.
- Một service **traffic thấp, tỷ lệ khác**: payment.
- Một service **không có dữ liệu ở Query B**: để xem outer/inner join.
- Một service **mẫu số 0**: để kiểm tra 0/0 và null.
- Một trường `requests_per_sec` dạng **string** trong bản test: để kiểm tra Convert type.
- Một mẫu **timestamp lệch** giữa A và B nếu dùng range query.

Đây là dữ liệu thử nghiệm, không phải đề nghị thay đổi bộ đếm hoặc làm mất telemetry production.

## 16. Kịch bản điều tra: Top 2 sai sau khi thêm transformation

**Bối cảnh giả định:** nhóm vận hành có dashboard ưu tiên điều tra các dịch vụ. Người trực yêu cầu chỉ hiện **hai dịch vụ có tỷ lệ HTTP 5xx cao nhất**. Một thành viên đặt Limit = 2 để giảm số hàng trước, sau đó thêm Sort by error_ratio giảm dần.

### Bước 1 — Nhận biết kết quả không hợp lý

Bảng cuối hiện inventory và payment, nhưng dashboard chi tiết checkout đang báo tỷ lệ 5xx = 5%. Nhóm nghi lỗi Prometheus hoặc data lag. Trước khi truy vấn lại quá rộng, cần kiểm tra **thứ tự transforms**.

### Bước 2 — Xem kết quả trước Limit

Query A/B trả đủ bốn dịch vụ; Join và Calculation cho:

```text
inventory: 2.5%
payment:   2.0%
checkout:  5.0%
catalog:   0.1%
```

Phép tính số học đúng. Lỗi xảy ra tại bước **Limit đặt trước Sort**; checkout đã bị loại từ lúc Limit.

### Bước 3 — Đổi thứ tự

Chuyển Sort by error_ratio descending lên trước Limit. Kết quả mới: checkout 5%, inventory 2,5%. Không sửa unit/thresholds để “che” vấn đề vì dữ liệu gốc không sai.

### Bước 4 — Kiểm tra một lỗi khác: service bị mất sau Join

Giả sử catalog không có series trong Query B. Nếu dùng inner join, nó biến mất khỏi bảng. Việc đổi Sort/Limit không khôi phục được catalog; cần xem upstream **Join type, query B và instrumentation**. Cả hai vấn đề cùng biểu hiện “bảng thiếu dịch vụ”, nhưng nguyên nhân ở **hai bước khác nhau**.

### Bước 5 — Drilldown

Từ hàng checkout, mở Explore Prometheus query cùng environment/time range để xác minh RPS và 5xx rate, rồi mở Loki logs của checkout ở khoảng bất thường. Nếu có log/trace ID hợp lệ, mở Tempo để xem request cụ thể. Giữ lựa chọn dịch vụ và thời gian tuyệt đối khi chia sẻ cho ca trực tiếp theo.

### Bước 6 — Kết luận đúng phạm vi

**Đã chứng minh:** pipeline phiên bản cũ chọn sai Top 2 vì Limit được áp trước Sort. **Chưa chứng minh:** checkout có nguyên nhân gốc ở một dependency cụ thể. Phải tiếp tục dùng metrics, logs và traces đúng thời điểm để kiểm tra giả thuyết kỹ thuật.

## 17. Bài thực hành: dựng và kiểm chứng pipeline sáu bước

### Chuẩn bị và phạm vi

Dùng **Grafana lab** với một Prometheus chứa các counter và histogram được instrument phù hợp, hoặc nguồn giả lập tạo được bảng A/B/C như mục 3. Không tác động production, không cố tạo outage để có dữ liệu thiếu. Nếu các metrics ví dụ không có ở môi trường của bạn, thay bằng **metrics thực đã kiểm tra**; nếu dùng dữ liệu mẫu, ghi rõ **SIMULATED** thay vì báo đã kiểm chứng với backend.

Mục tiêu cuối cùng: **Table Top 2 services by HTTP 5xx ratio**, gồm `service`, `requests_per_sec`, `errors_per_sec`, `error_ratio` và `p95_latency_seconds`, với đơn vị và phạm vi nhất quán.

### Phần A — Kiểm tra kết quả queries trước khi transform

1. Tạo panel Table trong Grafana lab và chọn Prometheus data source đúng UID.
2. Thêm Query A tính request rate theo service; chọn **Instant** nếu muốn mỗi service một số tại thời điểm đánh giá.
3. Thêm Query B tính 5xx rate theo service, cùng environment và rate window với A.
4. Thêm Query C tính p95 latency từ classic histogram theo service nếu metric có thật.
5. Trong Inspect → Data hoặc cách xem data query được phiên bản hỗ trợ, ghi tên fields, labels, kiểu dữ liệu, số frames và số rows của từng query. Nếu Query A/B/C trả nhiều timestamps, xác định rõ đang dùng Range và cần Reduce hoặc chỉnh Instant.
6. Kiểm tra hai services bằng Explore; bảo đảm `rate` đang dùng counter phù hợp, có đủ scrape samples và các query không lẫn environment/cluster.

### Phần B — Chuẩn hóa schema và Join

7. Nếu nhãn `service` chỉ nằm trong series labels, dùng **Labels to fields** hoặc một query format thích hợp để có field khóa `service`; kiểm tra **đầu ra thực** trước bước tiếp theo.
8. Phân biệt field Value của A/B/C bằng alias hoặc cơ chế đổi tên được plugin hỗ trợ, tạo các tên ổn định `requests_per_sec`, `errors_per_sec`, `p95_latency_seconds`.
9. Dùng **Join by field** theo `service`. Chọn kiểu join có chủ đích; với lab có cả ba bảng đầy đủ, xác minh mỗi service chỉ có **một hàng**.
10. Giả lập Query B thiếu service `catalog`, quan sát khác nhau giữa inner join và outer join khi tính năng tương ứng được hỗ trợ. Ghi rõ một ô rỗng không tự là lỗi/s = 0.
11. Kiểm tra service có nhiều instance: query rate phải được aggregate về đúng grain service, không chỉ xóa cột instance khỏi Table.

### Phần C — Tính toán và trình bày

12. Dùng **Add field from calculation** sau Join, lấy `errors_per_sec / requests_per_sec`, đặt tên field mới `error_ratio`.
13. Với dữ liệu mẫu, xác minh checkout `6/120 = 0.05`, inventory `2/80 = 0.025`, payment `0.6/30 = 0.02`, catalog `0.2/200 = 0.001`.
14. Nếu field là string, dùng **Convert field type** trước calculation và ghi trường hợp chuyển đổi thất bại.
15. Dùng **Organize fields** sau Calculation để chọn/đổi tên/sắp thứ tự cột; không xóa fields mà các bước sau hoặc data links còn cần.
16. Đặt units: Requests/s và Errors/s là rate, error ratio dùng Percent (0.0–1.0), p95 latency là seconds hoặc hiển thị ms với đổi unit đúng.
17. Kiểm tra hàng có requests/s = 0 hoặc null; error ratio phải được xử lý như một đại lượng không xác định khi không có mẫu số hợp lệ.

### Phần D — Đảo thứ tự để quan sát lỗi

18. Đặt **Limit = 2** trước **Sort by error_ratio descending**. Với đúng thứ tự đầu vào ở ví dụ mục 3, ghi kết quả sai `inventory + payment`.
19. Đổi thành **Sort by error_ratio descending → Limit = 2**, ghi kết quả đúng `checkout + inventory`.
20. Thử **Organize bỏ `errors_per_sec` trước Add Calculation** trong bản lab và quan sát lỗi/chọn field không còn hợp lệ; hoàn nguyên về thứ tự đúng.
21. Thử **Filter data by values `error_ratio >= 0.02`** trước và sau Calculation; mô tả vì sao đặt trước khi field tồn tại không thể biểu diễn cùng điều kiện.
22. Nếu source có range data, thử Reduce Mean **sau** khi tính ratio ở từng thời điểm và so với ratio từ tổng counts/increases trong kỳ; ghi rõ câu hỏi thống kê của mỗi kết quả.

### Phần E — Kiểm tra bối cảnh và hiệu năng

23. Tạo data link từ `service` sang dashboard chi tiết hoặc Explore; xác nhận giá trị service, environment và From/To truyền đúng, không dùng nhầm chữ hiển thị của option.
24. Nếu có Loki, mở log lines của service được chọn và time range tương ứng; nếu có Tempo và trace ID thực, mở trace để xem request cụ thể.
25. Thay time range từ 15 phút sang 6 giờ; ghi rate window nội suy, số hàng, số frames và độ tin cậy của giá trị. Đừng mặc định những khác biệt đều do transformations.
26. Nếu panel chậm, đối chiếu query source, labels cardinality, frames cần Join và số hàng trung gian; tối ưu bằng cách tổng hợp/lọc tại nguồn **mà không đổi câu hỏi Top 2**.
27. Lưu/reload panel; nếu dashboard quản lý bằng provisioning, xác minh lại schemas/Ref IDs/field names trên môi trường lab được phép.

### Phiếu theo dõi từng transformation

| STT | Bước | Input cần có | Output đã xác minh | Trạng thái |
| ---: | --- | --- | --- | --- |
| 0 | A/B/C | Queries cùng time range, môi trường | Frames + labels + values | PASS/FAIL |
| 1 | Labels to fields (nếu cần) | `service` ở labels | Field `service` và field Value | PASS/FAIL/SKIP |
| 2 | Join by field | Khóa `service`, một hàng/khóa | Bảng A/B/C ghép không nhân hàng | PASS/FAIL |
| 3 | Convert type (nếu cần) | Fields số hoặc chuỗi số | Number hợp lệ | PASS/FAIL/SKIP |
| 4 | Add field from calculation | Hai field rates cùng hàng | `error_ratio` đúng số học | PASS/FAIL |
| 5 | Organize | Các fields còn đủ để trình bày | Tên/đơn vị/cột đúng | PASS/FAIL |
| 6 | Sort by | `error_ratio` là Number | Hàng theo ratio giảm dần | PASS/FAIL |
| 7 | Limit | Bảng đã được Sort | Top 2 đúng | PASS/FAIL |
| 8 | Drilldown/Inspect | Hàng và nguồn có ngữ cảnh | Query/link có thể tái hiện | PASS/FAIL |

Đặt `SKIP` khi một bước không cần thiết vì datasource đã cung cấp đúng schema; **không thêm transform chỉ để đủ số bước**.

### Phiếu tổng kết bài lab

| Mục | Kết quả cần ghi |
| --- | --- |
| Grafana version và data source UID | … |
| Thời gian tuyệt đối và timezone | … |
| Query Ref IDs và chế độ Instant/Range | … |
| Calculation window, step, scrape interval | … |
| Grain của mỗi hàng | … |
| Schema sau từng transformation | … |
| Hàng bị mất/nhân sau Join? | Có/Không, nguyên nhân |
| Kết quả `Limit → Sort` | … |
| Kết quả `Sort → Limit` | … |
| Xử lý mẫu số bằng 0 và missing field | … |
| Unit, thresholds, data links | … |
| Query sau nội suy và bằng chứng Explore | … |
| Trạng thái thực thi | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** một người khác có thể đọc bảng input/output ở mỗi bước, tái hiện `error_ratio` và Top 2 đúng, chỉ ra được ít nhất **hai trường hợp đổi thứ tự làm đổi kết quả**, và không nhầm null với 0, rate với count hoặc panel transformation với alert expression.

## 18. Câu hỏi tự kiểm tra

**1. Vì sao “Transformations là chuỗi có thứ tự” quan trọng?**  
Vì bước sau nhận **kết quả đã được thay đổi** từ bước trước. Một field bị xóa, một hàng bị Limit hoặc grain bị Reduce trước đó không thể mặc định được khôi phục ở bước sau.

**2. Khi muốn Top 3 theo error ratio, đặt Sort hay Limit trước?**  
Đặt **Sort theo error_ratio giảm dần trước**, sau đó **Limit = 3**; nếu Limit trước sẽ chỉ sắp xếp trong ba hàng vốn đã bị chọn theo thứ tự đầu vào.

**3. Hai Query A/B đều có labels service nhưng Join báo thiếu field service. Cần xem gì?**  
Kiểm tra **data frames thực**: service có thể là label của series chứ chưa phải field. Dùng query format hoặc Labels to fields phù hợp, rồi kiểm chứng sau chuyển đổi.

**4. Join theo service trên hai queries Range có thể sai vì sao?**  
Vì một service có nhiều timestamps ở mỗi query. Nếu chỉ ghép theo service, các điểm có thể không cùng thời điểm, làm nhân rows hoặc phép chia sai; cần xác định grain time × service, căn mốc hoặc chọn Instant phù hợp.

**5. Query B thiếu catalog; inner join làm catalog biến mất. Có thể kết luận catalog không có lỗi không?**  
Không. Query B thiếu series có thể do instrumentation hoặc dữ liệu. Outer join giúp thấy ô trống nhưng không tự biến nó thành 0 errors/s.

**6. Có nên đặt Organize bỏ errors_per_sec trước khi tính error_ratio không?**  
Không nếu Add field from calculation còn cần field đó. Chỉ đổi tên/ẩn sau khi các bước tính đã dùng xong trường.

**7. Reduce Mean của error ratios theo từng phút có phải tỷ lệ lỗi tổng cả kỳ không?**  
Không nhất thiết. Nếu traffic thay đổi, Mean của các tỷ lệ không bằng tổng lỗi chia tổng request. Phải định nghĩa trọng số và mục tiêu đo đúng.

**8. Vì sao Convert field type có thể cần trước Add field from calculation?**  
Vì dữ liệu có thể được trả thành string. Phép toán số cần Number hợp lệ; chuỗi không chuyển được có thể tạo null hoặc lỗi.

**9. Field options No value đặt thành 0% có sửa được phép chia 0/0 không?**  
Không. Nó chỉ đổi cách hiển thị và có thể che một tỷ lệ không xác định.

**10. Query đã chạy đúng, nhưng panel sau Join bị chậm. Nên điều tra lớp nào?**  
Kiểm tra số frames/rows, cardinality, grain và việc tổng hợp/lọc tại nguồn; Join dữ liệu quá chi tiết có thể tạo nhiều hàng trung gian.

**11. Vì sao một Table sau Sort/Limit vẫn có thể thiếu một service rất lỗi?**  
Vì service có thể đã bị backend query lọc/top-k, bị inner join loại do thiếu series, hoặc bị Filter trước Sort. Phải kiểm tra **tất cả các bước trước**.

**12. Grafana-managed alert có tự đánh giá phép Add field from calculation trong panel không?**  
Không. Alerting dùng queries/expressions được cấu hình cho rule, không tự sao chép pipeline transformations của panel.

**13. Logs Table hiển thị 100 dòng lỗi. Có thể gọi đó là tổng 100 request lỗi không?**  
Không. Có thể có giới hạn dòng và nhiều logs cho một request hoặc log bị thiếu; cần phép đếm/tập sự kiện đáng tin cậy.

**14. Khi nào nên loại bớt một transformation?**  
Khi data source đã trả schema mong muốn hoặc phép tính có thể làm đúng/tái dùng tốt hơn tại nguồn. Pipeline ngắn, có hợp đồng đầu vào/đầu ra rõ thường dễ bảo trì hơn.

## Ghi nhớ

**Thứ tự transformations chính là một phần của ý nghĩa dữ liệu.** Mỗi bước đọc những data frames/fields/rows hiện có và phát ra đầu vào mới cho bước sau; không phải mọi phép biến đổi đều có thể đổi chỗ cho nhau. Với bảng ghép nhiều queries, hãy **chuẩn hóa khóa và kiểu → Join đúng grain → tính khi đủ cột → tổ chức field → Sort rồi mới Limit**. Với time series, còn phải căn đúng timestamps, step và calculation windows. Với dữ liệu thiếu, giữ khác biệt giữa **0, null, No data và lỗi query**. Kiểm tra **kết quả trung gian và schema ở mỗi bước**, đặt tên/unit đúng, rồi dùng Explore, Loki và Tempo để đối chiếu tín hiệu khi điều tra. Một pipeline đúng không chỉ làm panel hiển thị dữ liệu — nó giúp người trực **chứng minh kết quả cuối được hình thành từ những đầu vào nào, theo thứ tự nào và với giới hạn gì**.
